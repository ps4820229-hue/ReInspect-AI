"""Offline recovered-map intake. Archives are inspected in memory, never extracted.

Library records have no floor or operational map binding. Assignment creates a
new draft through existing storage; publication and localization are separate.
"""
import copy, hashlib, io, json, os, re, shutil, stat, tempfile, unicodedata, zipfile
from pathlib import Path, PurePosixPath
import yaml
from PIL import Image
from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.routing import APIRoute
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field
from typing import Literal
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from .db import RUNTIME, get_db, uid, now
from .models import ManagementRecord, Floor
from .admin_models import AdminMapVersion
from .admin_api import map_view, store_map
from .mapping import import_pair, MapFormatError, UniqueSafeLoader, MAX_IMAGE_BYTES, MAX_METADATA_BYTES
from .security import admin, properties, scope, record
from .services import audit

MAX_UPLOAD=64*1024*1024
MAX_EXPANDED=96*1024*1024
MAX_ENTRIES=200
MAX_MAPS=50
MAX_BATCH_CELLS=20_000_000
KIND='recovered_map_library_v2'

class BoundedImportRoute(APIRoute):
    def get_route_handler(self):
        original=super().get_route_handler()
        async def bounded(request:Request):
            if request.method=='POST':
                try:size=int(request.headers.get('content-length','0'))
                except ValueError:raise HTTPException(400,'Invalid upload size')
                if size<0:raise HTTPException(400,'Invalid upload size')
                if size>MAX_UPLOAD:raise HTTPException(413,'Bulk upload exceeds 64 MiB')
                receive=request._receive;total=0
                async def limited_receive():
                    nonlocal total
                    message=await receive();total+=len(message.get('body',b''))
                    if total>MAX_UPLOAD:raise HTTPException(413,'Bulk upload exceeds 64 MiB')
                    return message
                request._receive=limited_receive
            return await original(request)
        return bounded

router=APIRouter(prefix='/api/v2/admin/map-library',tags=['Recovered map library'],route_class=BoundedImportRoute)

def safe_name(name):
    if not isinstance(name,str) or not name or len(name)>240 or '\\' in name or ':' in name or any(ord(c)<32 or ord(c)==127 for c in name):
        raise MapFormatError('Archive names must be bounded relative paths without drive names or control characters')
    parts=name.split('/')
    if name.startswith('/') or len(parts)>8 or any(p in ('','.','..') for p in parts):raise MapFormatError('Unsafe archive path')
    return str(PurePosixPath(name))

def read_archive(raw):
    result={};seen=set();expanded=0
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            infos=archive.infolist()
            if len(infos)>MAX_ENTRIES:raise MapFormatError('Archive exceeds 200 entries')
            for info in infos:
                name=safe_name(info.filename[:-1] if info.is_dir() else info.filename)
                if info.orig_filename!=info.filename:raise MapFormatError('Invalid archive filename')
                key=unicodedata.normalize('NFC',name).casefold()
                if key in seen:raise MapFormatError('Duplicate or ambiguous archive filenames')
                seen.add(key);mode=info.external_attr>>16;kind=stat.S_IFMT(mode)
                if kind and kind not in ([stat.S_IFDIR] if info.is_dir() else [stat.S_IFREG]):raise MapFormatError('Links and special archive entries are prohibited')
                if info.flag_bits&1 or info.compress_type not in (zipfile.ZIP_STORED,zipfile.ZIP_DEFLATED):raise MapFormatError('Encrypted or unsupported compressed entries are prohibited')
                if info.is_dir():continue
                suffix=PurePosixPath(name).suffix.lower()
                if suffix not in ('.pgm','.yaml','.yml','.md','.txt','.json','.sha256','.csv','.png') and PurePosixPath(name).name not in ('SHA256SUMS','README','LICENSE'):
                    raise MapFormatError('Archive may contain PGM/YAML pairs and optional notes, JSON, checksums or PNG previews only')
                limit=MAX_METADATA_BYTES if suffix in ('.yaml','.yml') else MAX_IMAGE_BYTES if suffix in ('.pgm','.png') else 1024*1024
                expanded+=info.file_size
                if info.file_size<0 or info.file_size>limit or expanded>MAX_EXPANDED:raise MapFormatError('Expanded archive or member exceeds its size limit')
                with archive.open(info) as stream:data=stream.read(limit+1)
                if len(data)!=info.file_size or len(data)>limit:raise MapFormatError('Archive member size mismatch')
                result[name]=data
    except (zipfile.BadZipFile,RuntimeError,NotImplementedError,EOFError) as exc:raise MapFormatError('Invalid, corrupt or unsupported ZIP archive') from exc
    for name,raw in result.items():
        if PurePosixPath(name).name.lower().startswith('sha256sums') or name.lower().endswith('.sha256'):
            try:lines=raw.decode('utf-8').splitlines()
            except UnicodeError as exc:raise MapFormatError('Checksum manifest must be UTF-8 text') from exc
            for line in lines:
                if not line.strip() or line.startswith('#'):continue
                match=re.fullmatch(r'([a-fA-F0-9]{64}) [ *](.+)',line)
                if not match:raise MapFormatError('Invalid SHA-256 checksum manifest')
                target=match[2][2:] if match[2].startswith('./') else match[2]
                target=str(PurePosixPath(name).parent/safe_name(target))
                if target not in result or hashlib.sha256(result[target]).hexdigest()!=match[1].lower():raise MapFormatError('Archive SHA-256 checksum mismatch or missing member')
    return result

def validate_pairs(files):
    # A recovered export contains both provenance originals and import-ready copies.
    # Validate the entire ZIP/checksums first, then import only its portable/ pairs.
    if any(n.startswith('portable/') and n.lower().endswith(('.yaml','.yml')) for n in files):
        files={n:data for n,data in files.items() if n.startswith('portable/') and n.lower().endswith(('.pgm','.yaml','.yml'))}
    metadata=[n for n in files if PurePosixPath(n).suffix.lower() in ('.yaml','.yml')]
    if not metadata or len(metadata)>MAX_MAPS:raise MapFormatError('Provide between 1 and 50 YAML/PGM map pairs')
    pairs=[];used=set();cells=0
    for name in metadata:
        raw=files[name]
        if len(raw)>MAX_METADATA_BYTES:raise MapFormatError('YAML metadata exceeds 16 KiB')
        try:value=yaml.load(raw.decode('utf-8'),Loader=UniqueSafeLoader)
        except (ValueError,UnicodeError,yaml.YAMLError,RecursionError) as exc:raise MapFormatError('Invalid plain ROS map YAML') from exc
        if not isinstance(value,dict) or not isinstance(value.get('image'),str):raise MapFormatError('YAML must name its supplied PGM image')
        ref=value['image'];ref=ref[2:] if ref.startswith('./') else ref
        ref=safe_name(ref);image_name=str(PurePosixPath(name).parent/ref)
        if image_name not in files or not image_name.lower().endswith('.pgm'):raise MapFormatError('A YAML image reference has no matching PGM in its archive directory')
        # Only the validated in-memory member is used. Never resolve the YAML reference on disk.
        normalized={**value,'image':PurePosixPath(image_name).name}
        geometry,png=import_pair(files[image_name],yaml.safe_dump(normalized,sort_keys=False).encode(),PurePosixPath(image_name).name)
        cells+=geometry['width']*geometry['height']
        if cells>MAX_BATCH_CELLS:raise MapFormatError('Batch exceeds 20 million cells; split the upload')
        digest=hashlib.sha256(json.dumps(geometry,sort_keys=True,separators=(',',':'),allow_nan=False).encode()+b'\0'+png).hexdigest()
        thumb=io.BytesIO()
        with Image.open(io.BytesIO(png)) as image:
            image.thumbnail((320,240),Image.Resampling.NEAREST);image.save(thumb,format='PNG')
        pairs.append({'name':PurePosixPath(name).stem[:160],'metadata_name':name,'image_name':image_name,'geometry':geometry,'png':png,'thumbnail':thumb.getvalue(),'map_hash':digest,'pgm_sha256':hashlib.sha256(files[image_name]).hexdigest(),'yaml_sha256':hashlib.sha256(raw).hexdigest(),'raw_image':files[image_name],'raw_yaml':raw})
        used.add(image_name)
    if any(n.lower().endswith('.pgm') and n not in used for n in files):raise MapFormatError('An uploaded PGM has no matching YAML metadata')
    return pairs

def entry(db,id,user):
    row=record(db,ManagementRecord,id,user)
    if row.kind!=KIND or row.payload.get('deleted_at'):raise HTTPException(404,'Recovered map not found')
    return row

def deletion_blocked(db,row,drafts=None,records=None):
    p=row.payload
    if p.get('assignments'):return 'Assigned maps cannot be deleted. Preserve their floor drafts and history.'
    # Assignment history is authoritative; also guard older or externally linked
    # records that predate that history. Never remove the source behind a draft.
    if drafts is None:drafts=db.scalars(select(AdminMapVersion).where(AdminMapVersion.property_id==row.property_id))
    for draft in drafts:
        if p['map_hash'] in (draft.description or ''):return 'This map is referenced by a floor map version and cannot be deleted.'
    def references(value):
        if isinstance(value,dict):return any(references(v) for v in value.values())
        if isinstance(value,list):return any(references(v) for v in value)
        return isinstance(value,str) and value in (row.id,p['map_hash'])
    if records is None:records=db.scalars(select(ManagementRecord).where(ManagementRecord.property_id==row.property_id,ManagementRecord.kind!=KIND))
    for other in records:
        if other.subject_id==row.id or references(other.payload):return 'This map is referenced by another workspace record and cannot be deleted.'
    return None

def view(row,detail=False):
    p=row.payload;g=p['geometry']
    return {'id':row.id,'property_id':row.property_id,'name':p['name'],'status':'deleted' if p.get('deleted_at') else 'assigned' if p['assignments'] else 'unassigned','floor_id':None,
            'revision':p['revision'],'map_hash':p['map_hash'],'pgm_sha256':p['pgm_sha256'],'yaml_sha256':p['yaml_sha256'],
            'source_image':p['source_image'],'source_metadata':p['source_metadata'],'assignments':p['assignments'],'created_at':row.created_at,
            'thumbnail_url':f'/api/v2/admin/map-library/{row.id}/image?thumbnail=true','image_url':f'/api/v2/admin/map-library/{row.id}/image',
            **{k:v for k,v in g.items() if detail or k!='cells'},'physical_dispatch_enabled':False,'localization_activated':False}

@router.get('')
def library(property_id:str,user=Depends(admin),db=Depends(get_db)):
    scope(db,user,property_id)
    rows=db.scalars(select(ManagementRecord).where(ManagementRecord.kind==KIND,ManagementRecord.property_id==property_id).order_by(ManagementRecord.created_at.desc(),ManagementRecord.id))
    drafts=list(db.scalars(select(AdminMapVersion).where(AdminMapVersion.property_id==property_id)))
    records=list(db.scalars(select(ManagementRecord).where(ManagementRecord.property_id==property_id,ManagementRecord.kind!=KIND)))
    maps=[]
    for row in rows:
        if row.payload.get('deleted_at'):continue
        blocked=deletion_blocked(db,row,drafts,records)
        maps.append({**view(row),'can_delete':not blocked,'deletion_blocked_reason':blocked})
    return {'schema_version':'2.0','maps':maps,'limits':{'maps_per_upload':MAX_MAPS,'upload_mib':64,'expanded_mib':96,'pgm_mib':8,'yaml_kib':16,'cells_per_map':1_000_000},'physical_dispatch_enabled':False}

@router.post('/import',status_code=201)
def bulk_import(property_id:str=Form(...),files:list[UploadFile]=File(...),user=Depends(admin),db=Depends(get_db)):
    scope(db,user,property_id)
    if not files or len(files)>MAX_ENTRIES:raise HTTPException(422,'Provide a ZIP or multiple PGM/YAML files')
    members={};total=0
    try:
        for upload in files:
            name=safe_name(upload.filename or '')
            data=upload.file.read(MAX_UPLOAD+1);total+=len(data)
            if total>MAX_UPLOAD:raise HTTPException(413,'Bulk upload exceeds 64 MiB')
            if name.lower().endswith('.zip'):
                if len(files)!=1:raise MapFormatError('Upload one map ZIP at a time, or select multiple PGM/YAML files')
                members=read_archive(data)
            else:
                if PurePosixPath(name).suffix.lower() not in ('.pgm','.yaml','.yml'):raise MapFormatError('Loose uploads must be PGM or YAML files')
                if any(unicodedata.normalize('NFC',n).casefold()==unicodedata.normalize('NFC',name).casefold() for n in members):raise MapFormatError('Duplicate upload filenames; use separate directories in a ZIP')
                members[name]=data
        pairs=validate_pairs(members)
    except MapFormatError as exc:raise HTTPException(422,str(exc)) from exc
    results=[];new=0
    try:
        with db.begin_nested():
            for pair in pairs:
                identity='LIB-'+hashlib.sha256((property_id+'\0'+pair['map_hash']).encode()).hexdigest()[:40]
                old=db.get(ManagementRecord,identity)
                if old:
                    results.append({'source_metadata':pair['metadata_name'],'duplicate':True,'previously_deleted':bool(old.payload.get('deleted_at')),'map':view(old)});continue
                key=uid('map-');payload={'name':pair['name'],'revision':1,'map_hash':pair['map_hash'],'pgm_sha256':pair['pgm_sha256'],'yaml_sha256':pair['yaml_sha256'],
                    'geometry':pair['geometry'],'source_image':pair['image_name'],'source_metadata':pair['metadata_name'],'storage_key':key,'assignments':[],'created_by':user.id}
                row=ManagementRecord(id=identity,property_id=property_id,kind=KIND,subject_id=identity,payload=payload);db.add(row);db.flush()
                parent=RUNTIME/'map-library';parent.mkdir(exist_ok=True)
                temporary=Path(tempfile.mkdtemp(prefix='.pending-',dir=parent))
                try:
                    for filename,data in [('source.pgm',pair['raw_image']),('source.yaml',pair['raw_yaml']),('preview.png',pair['png']),('thumbnail.png',pair['thumbnail'])]:
                        with (temporary/filename).open('xb') as stream:stream.write(data);stream.flush();os.fsync(stream.fileno())
                    temporary.rename(parent/key)
                finally:
                    if temporary.exists():shutil.rmtree(temporary)
                results.append({'source_metadata':pair['metadata_name'],'duplicate':False,'map':view(row)});new+=1
            audit(db,property_id,user.id,'admin.maps.bulk_imported',property_id,{'new_maps':new,'duplicates':len(results)-new,'assigned_or_published':False})
    except IntegrityError as exc:raise HTTPException(409,'Map library changed during import. Retry; existing map hashes will be skipped.') from exc
    except OSError as exc:raise HTTPException(503,'Map storage is unavailable; no library records were committed') from exc
    return {'schema_version':'2.0','imported':new,'duplicates':len(results)-new,'previously_deleted_duplicates':sum(bool(r.get('previously_deleted')) for r in results),'results':results,'physical_dispatch_enabled':False,'localization_activated':False}

class DeleteMap(BaseModel):
    model_config=ConfigDict(extra='forbid')
    revision:int=Field(ge=1,strict=True)
    confirm_name:str=Field(min_length=1,max_length=160)
    confirm_delete:Literal[True]

@router.delete('/{id}')
def delete_map(id:str,data:DeleteMap,user=Depends(admin),db=Depends(get_db)):
    row=entry(db,id,user);p=row.payload
    if p['revision']!=data.revision:raise HTTPException(409,'Library record changed; reload before deletion')
    if data.confirm_name!=p['name']:raise HTTPException(422,'Enter the exact map name to confirm deletion')
    blocked=deletion_blocked(db,row)
    if blocked:raise HTTPException(409,blocked)
    timestamp=now()
    after={**p,'revision':p['revision']+1,'deleted_at':timestamp,'deleted_by':user.id}
    changed=db.execute(update(ManagementRecord).where(ManagementRecord.id==row.id,ManagementRecord.payload==p).values(payload=after,updated_at=timestamp).execution_options(synchronize_session=False))
    if changed.rowcount!=1:raise HTTPException(409,'Library record changed; reload before deletion')
    audit(db,row.property_id,user.id,'admin.map_library.deleted',row.id,{'map_hash':p['map_hash'],'previous_revision':p['revision'],'revision':after['revision'],'retained_for_recovery':True})
    return {'id':row.id,'deleted':True,'revision':after['revision'],'source_retained_for_recovery':True,'physical_dispatch_enabled':False,'localization_activated':False}

@router.get('/{id}')
def detail(id:str,user=Depends(admin),db=Depends(get_db)):return view(entry(db,id,user),True)

@router.get('/{id}/image')
def image(id:str,thumbnail:bool=False,user=Depends(admin),db=Depends(get_db)):
    row=entry(db,id,user);key=row.payload['storage_key']
    if not re.fullmatch(r'map-[a-f0-9]{16}',key):raise HTTPException(503,'Map storage reference is invalid')
    path=RUNTIME/'map-library'/key/('thumbnail.png' if thumbnail else 'preview.png')
    if not path.is_file():raise HTTPException(404,'Map preview is unavailable')
    return FileResponse(path,media_type='image/png',headers={'Cache-Control':'private,no-store','X-Content-Type-Options':'nosniff'})

class Assignment(BaseModel):
    model_config=ConfigDict(extra='forbid')
    revision:int=Field(ge=1,strict=True)
    floor_id:str=Field(min_length=1,max_length=100)
    confirm_assignment:Literal[True]

@router.post('/{id}/assign',status_code=201)
def assign(id:str,data:Assignment,user=Depends(admin),db=Depends(get_db)):
    row=entry(db,id,user);p=row.payload
    if p['revision']!=data.revision:raise HTTPException(409,'Library record changed; reload before assignment')
    floor=record(db,Floor,data.floor_id,user)
    if floor.property_id!=row.property_id:raise HTTPException(422,'Select a floor within this map library property')
    if any(a['floor_id']==floor.id for a in p['assignments']):raise HTTPException(409,'This map already has a draft assignment on that floor')
    g=copy.deepcopy(p['geometry']);g.update(base_map_id=floor.map_id,base_map_revision=floor.map_revision)
    source=RUNTIME/'map-library'/p['storage_key']/'preview.png'
    if not source.is_file():raise HTTPException(503,'Recovered map image is unavailable')
    folder=RUNTIME/'maps';folder.mkdir(exist_ok=True);filename=uid('admin-map-')+'.png'
    m=AdminMapVersion(property_id=row.property_id,floor_id=floor.id,map_id=floor.map_id,map_revision=uid('rev-'),name=p['name'],description='Recovered map; explicit draft assignment. Map SHA-256: '+p['map_hash'],geometry=g,points=[],image_filename=filename,created_by=user.id)
    try:
        (folder/filename).write_bytes(source.read_bytes());db.add(m);db.flush();store_map(m)
    except OSError as exc:raise HTTPException(503,'Map storage is unavailable; assignment was not committed') from exc
    after={**p,'revision':p['revision']+1,'assignments':[*p['assignments'],{'floor_id':floor.id,'map_version_id':m.id,'assigned_at':now(),'assigned_by':user.id}]}
    changed=db.execute(update(ManagementRecord).where(ManagementRecord.id==row.id,ManagementRecord.payload==p).values(payload=after,updated_at=now()).execution_options(synchronize_session=False))
    if changed.rowcount!=1:raise HTTPException(409,'Library record changed; reload before assignment')
    db.refresh(row)
    audit(db,row.property_id,user.id,'admin.map_library.assigned',row.id,{'floor_id':floor.id,'map_version_id':m.id,'published':False,'localization_activated':False})
    return {'map':map_view(m),'library_map':view(row),'published':False,'localization_activated':False}
