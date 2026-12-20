"""Command-correlated private map artifacts; no publication or robot transport."""
import hashlib,json,math,os,re,shutil,tempfile
from datetime import datetime,timezone,timedelta
from pathlib import Path
from typing import Literal
from fastapi import APIRouter,Depends,File,Form,HTTPException,UploadFile,Request
from fastapi.responses import FileResponse
from fastapi.routing import APIRoute
from pydantic import AwareDatetime,BaseModel,ConfigDict,Field,ValidationError
from sqlalchemy import update
from .db import RUNTIME,get_db,now,uid
from .models import ManagementRecord,Robot,Floor,User
from .admin_models import AdminMapVersion
from .admin_api import store_map
from .mapping import import_pair,MapFormatError,MAX_IMAGE_BYTES,MAX_METADATA_BYTES
from .integration_access_v2 import integration_device
from .security import integrator,admin,record,properties
from .services import audit
from .robotics_bridge_v2 import COMMAND,timestamp

MAX_BODY=9*1024*1024
KIND='mapping_artifact_transfer_v2'
class ArtifactRoute(APIRoute):
 def get_route_handler(self):
  handler=super().get_route_handler()
  async def bounded(request:Request):
   if request.method=='POST':
    try:size=int(request.headers.get('content-length','0'))
    except ValueError:raise HTTPException(400,'Invalid upload size')
    if not 0<=size<=MAX_BODY:raise HTTPException(413,'Artifact request exceeds 9 MiB')
    receive=request._receive;total=0
    async def limited():
     nonlocal total
     message=await receive();total+=len(message.get('body',b''))
     if total>MAX_BODY:raise HTTPException(413,'Artifact request exceeds 9 MiB')
     return message
    request._receive=limited
   return await handler(request)
  return bounded
router=APIRouter(prefix='/api/v2',tags=['Protected saved map artifacts'],route_class=ArtifactRoute)
class ArtifactMetadata(BaseModel):
 model_config=ConfigDict(extra='forbid',allow_inf_nan=False)
 schema_version:Literal['2.0']
 property_id:str=Field(min_length=1,max_length=100)
 floor_id:str=Field(min_length=1,max_length=100)
 robot_id:str=Field(min_length=1,max_length=100)
 device_id:str=Field(min_length=1,max_length=100)
 mapping_session_id:str=Field(min_length=1,max_length=160)
 remote_request_id:str=Field(pattern=r'^[a-f0-9]{32}$')
 map_name:str=Field(pattern=r'^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$')
 saved_at:AwareDatetime
 frame_id:Literal['map']
 width:int=Field(strict=True,ge=1,le=8192)
 height:int=Field(strict=True,ge=1,le=8192)
 resolution:float=Field(gt=0,le=100,strict=True)
 origin:list[float]=Field(min_length=3,max_length=3)
 pgm_sha256:str=Field(pattern=r'^[a-f0-9]{64}$')
 yaml_sha256:str=Field(pattern=r'^[a-f0-9]{64}$')

def identity(request_id):return 'MAPART-'+hashlib.sha256(request_id.encode()).hexdigest()[:40]
def command(db,request_id,user):
 row=record(db,ManagementRecord,request_id,user)
 if row.kind!=COMMAND or row.payload.get('operation')!='save':raise HTTPException(409,'Artifacts require an existing save command')
 return row

def authorize(db,row,data,user):
 p=row.payload;binding=integration_device(db,user,data.property_id,data.robot_id,data.device_id,'mapping_telemetry')
 if row.property_id!=data.property_id or any(p.get(k)!=getattr(data,k) for k in ['property_id','floor_id','robot_id','device_id']):raise HTTPException(403,'Artifact scope differs from immutable save request')
 if p['integration_user_id']!=user.id or p['binding_id']!=binding.id:raise HTTPException(403,'Save request belongs to another publisher')
 robot=db.get(Robot,data.robot_id);floor=db.get(Floor,data.floor_id)
 if not robot or robot.floor_id!=data.floor_id or not floor or floor.property_id!=data.property_id:raise HTTPException(409,'Robot floor binding changed')
 owner=db.get(User,p['requested_by'])
 if not owner or not owner.active or owner.role!='admin' or data.property_id not in properties(db,owner):raise HTTPException(403,'Original administrator authority was revoked')
 if p['status']!='SUCCEEDED' or p.get('remote_request_id')!=data.remote_request_id or p.get('receipt',{}).get('state')!='SUCCEEDED' or p['receipt'].get('ok') is not True:raise HTTPException(409,'Wait for the actual correlated successful Jetson save receipt')
 if not p.get('mapping_session_id') or data.mapping_session_id!=p['mapping_session_id']:raise HTTPException(409,'Save must pin the original mapping session; create a fresh confirmed save after deployment')
 if data.map_name!=p.get('map_name'):raise HTTPException(409,'Map name differs from confirmed save')
 if data.saved_at>datetime.now(timezone.utc)+timedelta(seconds=5) or data.saved_at<timestamp(p['created_at'])-timedelta(seconds=5):raise HTTPException(422,'Saved timestamp is future dated or predates the save request')
 return robot,floor

def safe_filename(value,suffixes):
 if not value or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,119}',value) or '..' in value or Path(value).suffix.lower() not in suffixes:raise HTTPException(422,'Use a portable filename without paths')
 return value

def file_root():
 root=RUNTIME/'mapping-artifacts';root.mkdir(mode=0o700,exist_ok=True);return root

def persist_originals(key,pgm,yaml,png):
 root=file_root();destination=root/key
 expected={'source.pgm':pgm,'source.yaml':yaml,'preview.png':png}
 if destination.exists():
  if any(not (destination/n).is_file() or (destination/n).is_symlink() or (destination/n).read_bytes()!=v for n,v in expected.items()):raise HTTPException(503,'Immutable original artifact storage conflict')
  return
 temporary=Path(tempfile.mkdtemp(prefix='.pending-',dir=root))
 try:
  for name,value in expected.items():
   fd=os.open(temporary/name,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
   with os.fdopen(fd,'wb') as f:f.write(value);f.flush();os.fsync(f.fileno())
  temporary.rename(destination)
 finally:
  if temporary.exists():shutil.rmtree(temporary)

def response(db,row,created=False):
 p=row.payload;m=db.get(AdminMapVersion,p['map_version_id'])
 if not m:raise HTTPException(503,'Registered artifact map is unavailable')
 return {'schema_version':'2.0','available':True,'created':created,'artifact_id':row.id,'save_request_id':row.subject_id,'map_version_id':m.id,'map_revision':m.map_revision,'map_status':m.status,'registered_as':'private_draft','metadata':p['metadata'],'source_image':p['source_image'],'source_metadata':p['source_metadata'],'sha256_verified':True,'duplicate_content':p['duplicate_content'],'review_url':'/admin/maps?map='+m.id,'original_downloads':{k:f'/api/v2/admin/robotics-bridge/{p["metadata"]["robot_id"]}/requests/{row.subject_id}/artifacts/{k}' for k in ['pgm','yaml']},'published':m.status=='published','localization_activated':False,'physical_dispatch_enabled':False}

@router.post('/integrations/robotics-bridge/requests/{request_id}/artifacts',status_code=201)
def upload(request_id:str,metadata:str=Form(...,max_length=16384),image:UploadFile=File(...),yaml_file:UploadFile=File(...),user=Depends(integrator),db=Depends(get_db)):
 try:data=ArtifactMetadata.model_validate_json(metadata)
 except (ValidationError,ValueError):raise HTTPException(422,'Invalid artifact metadata; follow ArtifactMetadata schema')
 row=command(db,request_id,user);robot,floor=authorize(db,row,data,user)
 image_name=safe_filename(image.filename,{'.pgm'});yaml_name=safe_filename(yaml_file.filename,{'.yaml','.yml'})
 raw=image.file.read(MAX_IMAGE_BYTES+1);yaml=yaml_file.file.read(MAX_METADATA_BYTES+1)
 if len(raw)>MAX_IMAGE_BYTES or len(yaml)>MAX_METADATA_BYTES:raise HTTPException(413,'Artifact exceeds 8 MiB PGM / 16 KiB YAML limit')
 if hashlib.sha256(raw).hexdigest()!=data.pgm_sha256 or hashlib.sha256(yaml).hexdigest()!=data.yaml_sha256:raise HTTPException(422,'Original artifact SHA-256 mismatch')
 try:geometry,png=import_pair(raw,yaml,image_name)
 except MapFormatError as e:raise HTTPException(422,str(e))
 if any(geometry[k]!=getattr(data,k) for k in ['width','height','resolution','origin','frame_id']):raise HTTPException(422,'Declared geometry differs from original PGM/YAML metadata')
 manifest={'metadata':data.model_dump(mode='json'),'source_image':image_name,'source_metadata':yaml_name}
 digest=hashlib.sha256(json.dumps(manifest,sort_keys=True,separators=(',',':')).encode()).hexdigest()
 # Reserve the registered robot row to serialize competing uploads before storage/DB changes.
 db.execute(update(Robot).where(Robot.id==robot.id).values(name=Robot.name))
 old=db.get(ManagementRecord,identity(request_id))
 if old:
  if old.payload['manifest_sha256']!=digest:raise HTTPException(409,'Save request already has different immutable artifacts')
  return response(db,old)
 key=hashlib.sha256((data.property_id+'\0'+data.floor_id+'\0'+data.pgm_sha256+'\0'+data.yaml_sha256).encode()).hexdigest()
 map_id='JM-'+key[:40];m=db.get(AdminMapVersion,map_id);duplicate=m is not None
 try:
  persist_originals(key,raw,yaml,png)
  if not m:
   cache=RUNTIME/'maps';cache.mkdir(exist_ok=True);filename='jetson-'+key+'.png';dest=cache/filename
   if dest.exists() and dest.read_bytes()!=png:raise HTTPException(503,'Map preview storage conflict')
   tmp=cache/(uid('.pending-')+'.png')
   try:
    fd=os.open(tmp,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,'wb') as f:f.write(png);f.flush();os.fsync(f.fileno())
    os.replace(tmp,dest)
   finally:
    if tmp.exists():tmp.unlink()
   geometry.update(base_map_id=floor.map_id,base_map_revision=floor.map_revision)
   m=AdminMapVersion(id=map_id,property_id=data.property_id,floor_id=data.floor_id,map_id=floor.map_id,map_revision=uid('rev-'),name=data.map_name,description='Genuine Jetson save '+request_id+'; originals SHA-256 verified. Review before publication.',geometry=geometry,points=[],image_filename=filename,created_by=row.payload['requested_by'])
   db.add(m);db.flush();store_map(m)
  receipt=ManagementRecord(id=identity(request_id),property_id=data.property_id,kind=KIND,subject_id=request_id,payload={**manifest,'manifest_sha256':digest,'storage_key':key,'map_version_id':m.id,'duplicate_content':duplicate,'received_at':now()})
  db.add(receipt);db.flush();audit(db,data.property_id,user.id,'mapping.artifacts_registered',receipt.id,{'save_request_id':request_id,'map_version_id':m.id,'pgm_sha256':data.pgm_sha256,'yaml_sha256':data.yaml_sha256,'published':False})
 except OSError:raise HTTPException(503,'Artifact storage unavailable; no successful registration acknowledged')
 return response(db,receipt,not duplicate)

@router.get('/integrations/robotics-bridge/requests/{request_id}/artifacts')
def status(request_id:str,user=Depends(integrator),db=Depends(get_db)):
 row=command(db,request_id,user);p=row.payload
 integration_device(db,user,row.property_id,p['robot_id'],p['device_id'],'mapping_telemetry')
 if p['integration_user_id']!=user.id:raise HTTPException(403,'Save belongs to another publisher')
 item=db.get(ManagementRecord,identity(request_id))
 return response(db,item) if item else {'schema_version':'2.0','available':False,'save_request_id':request_id,'save_status':p['status'],'physical_dispatch_enabled':False}

@router.get('/admin/robotics-bridge/{robot_id}/requests/{request_id}/artifacts')
def admin_status(robot_id:str,request_id:str,user=Depends(admin),db=Depends(get_db)):
 row=command(db,request_id,user)
 if row.payload['robot_id']!=robot_id:raise HTTPException(404,'Save request not found')
 item=db.get(ManagementRecord,identity(request_id))
 return response(db,item) if item else {'schema_version':'2.0','available':False,'save_request_id':request_id,'save_status':row.payload['status'],'physical_dispatch_enabled':False}

@router.get('/admin/robotics-bridge/{robot_id}/requests/{request_id}/artifacts/{kind}')
def download(robot_id:str,request_id:str,kind:Literal['pgm','yaml'],user=Depends(admin),db=Depends(get_db)):
 row=command(db,request_id,user)
 if row.payload['robot_id']!=robot_id:raise HTTPException(404,'Save request not found')
 item=record(db,ManagementRecord,identity(request_id),user);p=item.payload
 if not re.fullmatch(r'[a-f0-9]{64}',p['storage_key']):raise HTTPException(503,'Invalid immutable artifact storage reference')
 path=file_root()/p['storage_key']/('source.pgm' if kind=='pgm' else 'source.yaml')
 if not path.is_file() or path.is_symlink() or hashlib.sha256(path.read_bytes()).hexdigest()!=p['metadata'][kind+'_sha256']:raise HTTPException(503,'Original artifact integrity verification failed')
 return FileResponse(path,media_type='application/octet-stream',filename=p['source_image' if kind=='pgm' else 'source_metadata'],headers={'Cache-Control':'private,no-store','X-Content-Type-Options':'nosniff'})
