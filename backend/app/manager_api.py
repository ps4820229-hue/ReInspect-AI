"""Manager-only configuration and operational extensions. No hardware I/O."""
import csv,io,json,math,re,secrets
from datetime import datetime,timezone,timedelta
from pathlib import Path
import yaml
from fastapi import APIRouter,Depends,HTTPException,UploadFile,File,Form,Response
from fastapi.responses import FileResponse
from pydantic import BaseModel,ConfigDict,Field,AwareDatetime
from sqlalchemy import select,func
from PIL import Image,UnidentifiedImageError
from .db import get_db,now,uid,RUNTIME
from .models import ManagementRecord,Property,Ticket,Technician,Unit,Floor,Checkpoint,Observation,User,Mission,TicketHistory,Complaint
from .security import manager,properties,scope,record,token_hash
from .services import audit,dump,ticket_dump,transition
from .workspace import production,validate_production
router=APIRouter(prefix='/api/v1/manager')

def operations_data(db,ids):
 out={k:{} for k in ['ticket','technician','map','connection','equipment','mission']};out['invitations']=[]
 for r in db.scalars(select(ManagementRecord).where(ManagementRecord.property_id.in_(ids))):
  if r.kind=='invitation':out['invitations'].append({'id':r.id,'property_id':r.property_id,**r.payload})
  elif r.kind in out:out[r.kind][r.property_id+':'+r.subject_id if r.kind=='connection' else r.subject_id]={'id':r.id,'property_id':r.property_id,'updated_at':r.updated_at,**r.payload}
 return out

def save(db,pid,kind,subject,payload,user):
 scope(db,user,pid);r=db.scalar(select(ManagementRecord).where(ManagementRecord.property_id==pid,ManagementRecord.kind==kind,ManagementRecord.subject_id==subject))
 if not r:r=ManagementRecord(property_id=pid,kind=kind,subject_id=subject,payload={});db.add(r)
 r.payload=payload;r.updated_at=now();db.flush();audit(db,pid,user.id,'manager.'+kind,subject,{'fields':list(payload)});return {'ok':True,'id':r.id,**payload}
class Input(BaseModel):model_config=ConfigDict(extra='forbid',allow_inf_nan=False)
@router.get('/operations')
def operations(user=Depends(manager),db=Depends(get_db)):return operations_data(db,properties(db,user))
class TicketDetails(Input):
 due_at:AwareDatetime|None=None
 escalation_at:AwareDatetime|None=None
 instructions:str=Field(default='',max_length=4000)
 internal_note:str=Field(default='',max_length=4000)
 technician_id:str|None=None
 priority:str=Field(default='normal',pattern='^(low|normal|high|urgent)$')
@router.put('/tickets/{id}/details')
def details(id:str,data:TicketDetails,user=Depends(manager),db=Depends(get_db)):
 t=record(db,Ticket,id,user);previous_tech=t.technician_id;previous_priority=t.priority;old=operations_data(db,[t.property_id])['ticket'].get(id,{})
 notes=old.get('internal_notes',[])
 if data.internal_note.strip():notes=notes+[{'text':data.internal_note.strip(),'actor_id':user.id,'at':now(),'visibility':'manager_only'}]
 if data.technician_id and data.technician_id!=t.technician_id:
  if t.status in ['AWAITING_VERIFICATION','VERIFYING','VERIFIED','HUMAN_REVIEW','CLOSED','REJECTED']:raise HTTPException(409,'Review or reopen the work order before reassigning it')
  tech=record(db,Technician,data.technician_id,user)
  from .worker_services import validate_assignment
  validate_assignment(db,tech,t.property_id)
  from .worker_services import assignment_created
  assignment_created(db,t,tech,user.id,'Manager entered assignment on behalf of technician')
  if t.status in ['REPORTED','UNDER_REVIEW','REOPENED','IN_PROGRESS']:transition(db,t,'ASSIGNED',user.id,'Manager assigned maintenance work')
 t.priority=data.priority;t.updated_at=now()
 values={'due_at':data.due_at.isoformat() if data.due_at else None,'escalation_at':data.escalation_at.isoformat() if data.escalation_at else None,'instructions':data.instructions,'internal_notes':notes,'update_source':'manager_on_behalf'}
 result=save(db,t.property_id,'ticket',id,values,user)
 if t.technician_id and previous_tech==t.technician_id:
  from .worker_services import notify
  tech=db.get(Technician,t.technician_id)
  if tech.user_id:
   if previous_priority!=t.priority:notify(db,t.property_id,tech.user_id,'Priority changed','The priority of '+t.id+' is now '+t.priority+'.',t.id,'priority:'+uid())
   if old.get('instructions','')!=data.instructions:notify(db,t.property_id,tech.user_id,'Manager instructions updated','Review the updated instructions for '+t.id+'.',t.id,'instructions:'+uid())
   if old.get('due_at')!=values['due_at'] and values['due_at']:notify(db,t.property_id,tech.user_id,'Deadline updated','The recorded deadline for '+t.id+' has changed. Review the work order.',t.id,'deadline:'+uid())
 return result
class TechnicianProfile(Input):
 specialisation:str=Field(default='',max_length=160)
 email:str=Field(default='',max_length=200)
 phone:str=Field(default='',max_length=40)
@router.put('/technicians/{id}/profile')
def tech_profile(id:str,data:TechnicianProfile,user=Depends(manager),db=Depends(get_db)):
 t=record(db,Technician,id,user);return save(db,t.property_id,'technician',id,data.model_dump(),user)
class Invitation(Input):
 property_id:str
 name:str=Field(min_length=2,max_length=100)
 email:str=Field(pattern=r'^[^\s@]+@[^\s@]+\.[^\s@]+$',max_length=200)
 unit_id:str
@router.post('/invitations',status_code=201)
def invite(data:Invitation,user=Depends(manager),db=Depends(get_db)):
 scope(db,user,data.property_id);unit=record(db,Unit,data.unit_id,user)
 if unit.property_id!=data.property_id:raise HTTPException(422,'Apartment property mismatch')
 for r in db.scalars(select(ManagementRecord).where(ManagementRecord.property_id==data.property_id,ManagementRecord.kind=='invitation')):
  if r.payload.get('email')==data.email.lower() and r.payload.get('status')=='pending_delivery':raise HTTPException(409,'A pending invitation already exists')
 return save(db,data.property_id,'invitation',uid('invite-'),{**data.model_dump(),'email':data.email.lower(),'status':'pending_delivery','delivery_available':False,'requested_at':now()},user)
class Connection(Input):
 property_id:str
 service:str=Field(pattern='^(fleet|camera|ai|lidar|controller|navigation|battery)$')
 label:str=Field(default='',max_length=150)
 endpoint:str=Field(default='',max_length=300)
 model_version:str=Field(default='',max_length=150)
 notes:str=Field(default='',max_length=2000)
@router.put('/connections')
def connection(data:Connection,user=Depends(manager),db=Depends(get_db)):
 from urllib.parse import urlsplit
 if data.endpoint:
  parsed=urlsplit(data.endpoint)
  if parsed.scheme not in ['http','https'] or not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment:raise HTTPException(422,'Use a plain HTTP(S) service URL without credentials, tokens or query parameters')
 return save(db,data.property_id,'connection',data.service,{**data.model_dump(),'connection_enabled':False},user)
class CheckpointInput(Input):
 floor_id:str
 name:str=Field(min_length=2,max_length=100)
 x:float;y:float;yaw:float=0

def writable_legacy_geometry(db,floor):
 mapping=operations_data(db,[floor.property_id])['map'].get(floor.id)
 if mapping and mapping.get('source')=='admin_publication':
  raise HTTPException(403,'Published map geometry is controlled by an administrator. Request a new map revision.')

@router.post('/checkpoints',status_code=201)
def checkpoint(data:CheckpointInput,user=Depends(manager),db=Depends(get_db)):
 floor=record(db,Floor,data.floor_id,user)
 writable_legacy_geometry(db,floor)
 mapping=operations_data(db,[floor.property_id])['map'].get(floor.id)
 if not mapping:raise HTTPException(409,'Configure the occupancy map first')
 cp=Checkpoint(property_id=floor.property_id,**data.model_dump());db.add(cp);db.flush();audit(db,floor.property_id,user.id,'checkpoint.created',cp.id);return dump(cp)
@router.post('/floors/{id}/map')
def import_map(id:str,image:UploadFile=File(...),metadata:UploadFile=File(...),user=Depends(manager),db=Depends(get_db)):
 floor=record(db,Floor,id,user)
 writable_legacy_geometry(db,floor)
 if db.scalar(select(Mission.id).where(Mission.map_id==floor.map_id,Mission.status.in_(['PENDING_APPROVAL','QUEUED','RUNNING']))):raise HTTPException(409,'Cancel pending or active mission requests before replacing this map')
 raw=image.file.read(20*1024*1024+1);meta=metadata.file.read(16*1024+1)
 if len(raw)>20*1024*1024 or len(meta)>16*1024:raise HTTPException(413,'Map files exceed the 20 MB image / 16 KB metadata limit')
 try:
  values=yaml.safe_load(meta.decode('utf8'))
  if not isinstance(values,dict):raise ValueError()
  resolution=float(values['resolution']);origin=[float(v) for v in values['origin']]
  if resolution<=0 or not math.isfinite(resolution) or len(origin)!=3 or not all(math.isfinite(x) for x in origin):raise ValueError()
  negate=int(values.get('negate',0));occupied=float(values.get('occupied_thresh',.65));free=float(values.get('free_thresh',.196))
  if negate not in [0,1] or not 0<=free<occupied<=1:raise ValueError()
  im=Image.open(io.BytesIO(raw))
  if im.format not in ['PPM','PNG'] or im.width*im.height>16_000_000:raise ValueError()
  im.load();im=im.convert('L');width,height=im.size
 except (ValueError,TypeError,KeyError,UnicodeError,OverflowError,yaml.YAMLError,OSError,Image.DecompressionBombError):raise HTTPException(422,'Provide a valid PGM/PNG and ROS YAML with finite resolution, origin [x,y,yaw] and thresholds')
 folder=RUNTIME/'maps';folder.mkdir(exist_ok=True);filename=uid('map-')+'.png';out=io.BytesIO();im.save(out,format='PNG');(folder/filename).write_bytes(out.getvalue())
 # YAML image references are never resolved or fetched: only the attached image is used.
 revision=uid('rev-');floor.map_revision=revision
 result=save(db,floor.property_id,'map',id,{'filename':filename,'width':width,'height':height,'resolution':resolution,'origin':origin,'negate':negate,'occupied_thresh':occupied,'free_thresh':free,'map_id':floor.map_id,'map_revision':revision,'source':'manager_upload','original_filename':Path(image.filename or 'map.pgm').name},user)
 return {k:v for k,v in result.items() if k!='filename'}
@router.get('/floors/{id}/map/image')
def map_image(id:str,user=Depends(manager),db=Depends(get_db)):
 floor=record(db,Floor,id,user);mapping=operations_data(db,[floor.property_id])['map'].get(id)
 if not mapping:raise HTTPException(404,'No occupancy map configured')
 path=RUNTIME/'maps'/Path(mapping['filename']).name
 if not path.is_file():raise HTTPException(404,'Map image unavailable')
 return FileResponse(path,media_type='image/png',headers={'Cache-Control':'private,no-store'})

def report_rows(db,user,start=None,end=None,building=None,floor=None,category=None,property_id=None):
 if property_id:scope(db,user,property_id)
 if production():validate_production(db)
 rows=[ticket_dump(db,t) for t in db.scalars(select(Ticket).where(Ticket.property_id.in_(properties(db,user))))]
 for value in [start,end]:
  if value:
   try:datetime.strptime(value,'%Y-%m-%d')
   except ValueError:raise HTTPException(422,'Dates must use YYYY-MM-DD')
 if start and end and start>end:raise HTTPException(422,'Start date must precede end date')
 return [r for r in rows if (not property_id or r['property_id']==property_id) and (not start or r['created_at'][:10]>=start) and (not end or r['created_at'][:10]<=end) and (not building or r['building_id']==building) and (not floor or r['floor_id']==floor) and (not category or r['category']==category)]
@router.get('/reports/{format}')
def reports(format:str,start:str|None=None,end:str|None=None,building:str|None=None,floor:str|None=None,category:str|None=None,property_id:str|None=None,user=Depends(manager),db=Depends(get_db)):
 rows=report_rows(db,user,start,end,building,floor,category,property_id);ids=properties(db,user);ops=operations_data(db,ids);hist=list(db.scalars(select(TicketHistory).where(TicketHistory.property_id.in_(ids))))
 response=[];resolved=[];sla=[]
 for t in rows:
  first=next((h for h in sorted(hist,key=lambda h:h.created_at) if h.ticket_id==t['id'] and h.to_status!='REPORTED'),None)
  if first:response.append((datetime.fromisoformat(first.created_at)-datetime.fromisoformat(t['created_at'])).total_seconds()/60)
  due=ops['ticket'].get(t['id'],{}).get('due_at')
  if t['status']=='CLOSED':
   closures=[h.created_at for h in hist if h.ticket_id==t['id'] and h.to_status=='CLOSED']
   closed_at=max(closures,key=datetime.fromisoformat) if closures else t['updated_at']
   resolved.append((datetime.fromisoformat(closed_at)-datetime.fromisoformat(t['created_at'])).total_seconds()/60)
   if due:sla.append(datetime.fromisoformat(closed_at)<=datetime.fromisoformat(due))
 summary={'complaint_volume':db.scalar(select(func.count()).select_from(Complaint).where(Complaint.ticket_id.in_([t['id'] for t in rows]))),'average_response_minutes':round(sum(response)/len(response),1) if response else None,'average_resolution_minutes':round(sum(resolved)/len(resolved),1) if resolved else None,'sla_compliance_percent':round(100*sum(sla)/len(sla),1) if sla else None,'unresolved':sum(t['status'] not in ['CLOSED','REJECTED'] for t in rows),'reopened_issues':len({h.ticket_id for h in hist if h.to_status=='REOPENED' and h.ticket_id in {t['id'] for t in rows}}),'robot_uptime_percent':None}
 if format=='json':return {'tickets':rows,'summary':summary,'calculation_notes':{'response':'Minutes to first recorded status action','resolution':'Minutes from report to manager-confirmed closure','sla':'Closed work orders completed on or before their stored due date; excludes records without due dates','uptime':'N/A until genuine heartbeat history is connected'}}
 columns=['id','title','location','status','priority','created_at','updated_at','source']
 if format=='csv':
  out=io.StringIO();writer=csv.writer(out);writer.writerow(columns)
  for row in rows:writer.writerow([("'"+str(row[k]) if str(row[k]).startswith(('=','+','-','@','\t','\n','\r')) else row[k]) for k in columns])
  return Response(out.getvalue(),media_type='text/csv',headers={'Content-Disposition':'attachment; filename="property-work-orders.csv"'})
 if format=='pdf':
  from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,Table,TableStyle
  from reportlab.lib.styles import getSampleStyleSheet
  from reportlab.lib import colors
  from xml.sax.saxutils import escape
  out=io.BytesIO();styles=getSampleStyleSheet();story=[Paragraph('ReInspect | Property operations report',styles['Title']),Paragraph(escape('Generated '+now()[:19]+' UTC'),styles['Normal']),Spacer(1,16)]
  for k,v in summary.items():story.append(Paragraph(escape(k.replace('_',' ').capitalize()+': '+('N/A' if v is None else str(v))),styles['Normal']))
  story.append(Spacer(1,20));data=[['Work order','Location','Status','Priority']]+[[Paragraph(escape(str(t[k])),styles['Normal']) for k in ['id','location','status','priority']] for t in rows]
  table=Table(data,colWidths=[150,150,120,65],repeatRows=1);table.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#111315')),('TEXTCOLOR',(0,0),(-1,0),colors.white),('VALIGN',(0,0),(-1,-1),'TOP'),('BOTTOMPADDING',(0,0),(-1,-1),10),('TOPPADDING',(0,0),(-1,-1),10),('LINEBELOW',(0,0),(-1,-1),.5,colors.HexColor('#E5E7EB'))]));story.append(table)
  if not rows:story.append(Paragraph('No genuine stored work orders match the selected filters.',styles['Normal']))
  SimpleDocTemplate(out,rightMargin=36,leftMargin=36,title='ReInspect property report').build(story)
  return Response(out.getvalue(),media_type='application/pdf',headers={'Content-Disposition':'attachment; filename="property-operations.pdf"'})
 raise HTTPException(404,'Choose json, csv or pdf')

class RobotRegistration(Input):
 property_id:str
 floor_id:str
 name:str=Field(min_length=2,max_length=100)
 identifier:str=Field(min_length=2,max_length=80,pattern=r'^[A-Za-z0-9_-]+$')
 image_evidence_id:str|None=None
@router.post('/robots',status_code=201)
def register_robot(data:RobotRegistration,user=Depends(manager),db=Depends(get_db)):
 from .models import Robot,Capability,Evidence
 floor=record(db,Floor,data.floor_id,user)
 if floor.property_id!=data.property_id:raise HTTPException(422,'Property mismatch')
 if db.get(Robot,data.identifier):raise HTTPException(409,'Robot identifier already exists')
 if data.image_evidence_id:
  ev=record(db,Evidence,data.image_evidence_id,user)
  if ev.property_id!=data.property_id:raise HTTPException(422,'Equipment photo property mismatch')
 r=Robot(id=data.identifier,property_id=data.property_id,floor_id=floor.id,name=data.name,source='physical',status='unavailable',connection='offline',battery=None,x=None,y=None,yaw=None,charging=None,last_seen=None,camera_available=False,requirements='Read-only inventory. Telemetry and execution are not commissioned.');db.add(r);db.flush()
 for name in ['inspection','reinspection']:db.add(Capability(property_id=r.property_id,robot_id=r.id,name=name,enabled=True,physical_verified=False))
 save(db,r.property_id,'equipment',r.id,{'image_evidence_id':data.image_evidence_id,'registration_source':'manager','hardware_declared':True},user)
 return dump(r)
class MissionIntent(Input):
 property_id:str;robot_id:str
 checkpoint_ids:list[str]=Field(min_length=1,max_length=30)
 type:str=Field(pattern='^(inspection|reinspection|cleaning|recovery_cleaning)$')
 priority:str=Field(default='normal',pattern='^(low|normal|high|urgent)$')
 ticket_id:str|None=None
 scheduled_at:AwareDatetime|None=None
@router.post('/mission-intents',status_code=201)
def mission_intent(data:MissionIntent,user=Depends(manager),db=Depends(get_db)):
 from .models import Robot,Capability,MissionEvent
 r=record(db,Robot,data.robot_id,user);f=db.get(Floor,r.floor_id)
 if r.property_id!=data.property_id:raise HTTPException(422,'Property mismatch')
 if data.type in ['cleaning','recovery_cleaning'] and not db.scalar(select(Capability).where(Capability.robot_id==r.id,Capability.name==data.type,Capability.enabled==True,Capability.physical_verified==True)):raise HTTPException(409,'Verified cleaning hardware is required')
 if len(data.checkpoint_ids)!=len(set(data.checkpoint_ids)):raise HTTPException(422,'Duplicate checkpoints')
 for id in data.checkpoint_ids:
  cp=record(db,Checkpoint,id,user)
  if cp.floor_id!=f.id or not cp.active or cp.access_scope!='shared' or cp.x is None or cp.y is None:raise HTTPException(422,'Use active checkpoints on the robot floor')
 if not operations_data(db,[r.property_id])['map'].get(f.id):raise HTTPException(409,'A configured occupancy map is required')
 if data.ticket_id:
  t=record(db,Ticket,data.ticket_id,user)
  if t.property_id!=r.property_id or data.checkpoint_ids!=[t.checkpoint_id]:raise HTTPException(422,'Issue checkpoint mismatch')
  if data.type=='reinspection' and t.status!='AWAITING_VERIFICATION':raise HTTPException(409,'Submit completed repair before requesting reinspection')
 elif data.type=='reinspection':raise HTTPException(422,'Reinspection must reference a work order')
 m=Mission(id=uid('MS-'),property_id=r.property_id,robot_id=r.id,ticket_id=data.ticket_id,type=data.type,priority=data.priority,checkpoint_ids=data.checkpoint_ids,map_id=f.map_id,map_revision=f.map_revision,source='physical',status='PENDING_APPROVAL',progress=0,route=[]);db.add(m);db.flush();db.add(MissionEvent(property_id=r.property_id,mission_id=m.id,kind='requested',message='Manager recorded a mission request; physical execution remains disabled'))
 save(db,r.property_id,'mission',m.id,{'requested_by':user.id,'scheduled_at':data.scheduled_at.isoformat() if data.scheduled_at else None,'execution_authorised':False},user);return dump(m)
class ObservationLink(Input):
 ticket_id:str|None=None
 reason:str=Field(min_length=3,max_length=2000)
@router.post('/observations/{id}/link')
def link_observation(id:str,data:ObservationLink,user=Depends(manager),db=Depends(get_db)):
 from .services import get_or_create_ticket
 o=record(db,Observation,id,user)
 if data.ticket_id:
  t=record(db,Ticket,data.ticket_id,user)
  if t.property_id!=o.property_id or t.checkpoint_id!=o.checkpoint_id or t.status in ['CLOSED','REJECTED']:raise HTTPException(422,'Choose an active work order for this observation location')
 else:t,_=get_or_create_ticket(db,o.property_id,o.checkpoint_id,o.category,o.payload.get('data_source','recorded'),user.id)
 o.ticket_id=t.id;audit(db,o.property_id,user.id,'observation.linked',o.id,{'ticket_id':t.id,'reason':data.reason});return {'ticket_id':t.id}

class MapPoint(Input):
 x:float;y:float
class MapFeature(Input):
 floor_id:str
 name:str=Field(min_length=2,max_length=100)
 kind:str=Field(pattern='^(dock|restricted|cleaning)$')
 points:list[MapPoint]=Field(min_length=1,max_length=100)
@router.post('/map-features',status_code=201)
def map_feature(data:MapFeature,user=Depends(manager),db=Depends(get_db)):
 from .models import Zone
 floor=record(db,Floor,data.floor_id,user)
 writable_legacy_geometry(db,floor)
 if not operations_data(db,[floor.property_id])['map'].get(floor.id):raise HTTPException(409,'Configure an occupancy map first')
 if (data.kind=='dock' and len(data.points)!=1) or (data.kind!='dock' and len(data.points)<3):raise HTTPException(422,'A dock needs one coordinate; a zone needs at least three boundary points')
 z=Zone(property_id=floor.property_id,floor_id=floor.id,name=data.name,kind=data.kind,polygon=[p.model_dump() for p in data.points]);db.add(z);db.flush();audit(db,z.property_id,user.id,'map.feature_created',z.id,{'kind':z.kind});return dump(z)
