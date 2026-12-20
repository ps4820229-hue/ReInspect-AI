import asyncio,contextlib,os,json,secrets,hashlib,io,csv,logging,time,re
from pathlib import Path
from datetime import datetime,timezone,timedelta
from contextlib import asynccontextmanager
from collections import defaultdict
from fastapi import FastAPI,Depends,HTTPException,Request,Response,UploadFile,File,Form,WebSocket,WebSocketDisconnect
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.responses import FileResponse,HTMLResponse,RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel,Field,ConfigDict
from sqlalchemy import select,delete,func,or_
from sqlalchemy.orm.exc import StaleDataError
from sqlalchemy.exc import IntegrityError
from PIL import Image,ImageOps,UnidentifiedImageError
from .db import ROOT,RUNTIME,SessionLocal,get_db,now,uid,Base,engine
from .models import *
from .security import *
from .services import *
from .contracts import InspectionEvent,RobotTelemetry,MissionContract,VerificationContract
from .simulation import run_simulator,approve,fail
from .seed import seed
from .workspace import production,validate_production,description as workspace_description

# No setting can turn this artifact into a live robot deployment.
if os.environ.get('ROBOT_MODE','simulation') not in ['simulation','replay','acunav']:
    raise RuntimeError('Unknown robot mode')
if any(os.environ.get(k,'false').lower()!='false' for k in ['PHYSICAL_DISPATCH_ENABLED','ALLOW_LIVE_CONNECTION']):
    raise RuntimeError('This build forbids live connections and physical dispatch')

@asynccontextmanager
async def lifespan(app):
    with SessionLocal() as db:
        if production():validate_production(db)
        else:seed(db)
    task=asyncio.create_task(run_simulator()) if not production() and os.environ.get('REINSPECT_SIMULATOR','true')=='true' and os.environ.get('ROBOT_MODE','simulation')=='simulation' else None
    from .worker_services import run_worker_reminders
    reminders=asyncio.create_task(run_worker_reminders())
    from .scheduling import run_workflow_scheduler
    schedules=asyncio.create_task(run_workflow_scheduler())
    from .camera_api import run_camera_cleanup
    camera_cleanup=asyncio.create_task(run_camera_cleanup())
    from .lidar_viewing import run_lidar_cleanup
    lidar_cleanup=asyncio.create_task(run_lidar_cleanup())
    yield
    lidar_cleanup.cancel()
    with contextlib.suppress(asyncio.CancelledError):await lidar_cleanup
    camera_cleanup.cancel()
    with contextlib.suppress(asyncio.CancelledError):await camera_cleanup
    schedules.cancel()
    with contextlib.suppress(asyncio.CancelledError):await schedules
    from .control_api import runtime as control_runtime
    control_runtime.close()
    reminders.cancel()
    with contextlib.suppress(asyncio.CancelledError):await reminders
    if task:
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError):await task

app=FastAPI(title='ReInspect AI',version='1.0.0',description='Zynk property maintenance and simulation API. No physical robot transport.',lifespan=lifespan,docs_url=None,redoc_url=None,openapi_url='/api/v1/openapi.json')

@app.exception_handler(RequestValidationError)
async def request_validation_error(request:Request,exc:RequestValidationError):
    # Invalid inputs can contain NaN/Infinity, ValueError objects, passwords or
    # one-time invitation secrets. Return useful field errors without echoing
    # any raw input or non-JSON-safe validation context to the caller.
    return JSONResponse(status_code=422,content={'detail':[
        {'type':error.get('type','value_error'),'loc':list(error.get('loc',())),
         'msg':str(error.get('msg','Invalid value'))} for error in exc.errors()]})

from .settings_api import router as settings_router
app.include_router(settings_router)
from .manager_api import router as manager_router
app.include_router(manager_router)
from .resident_access import router as resident_access_router
app.include_router(resident_access_router)
from .resident_api import router as resident_router
app.include_router(resident_router)
from .worker_access import router as worker_access_router
app.include_router(worker_access_router)
from .worker_api import router as worker_router
app.include_router(worker_router)
from .device_telemetry import router as device_telemetry_router
app.include_router(device_telemetry_router)
from .delivery import router as delivery_router
app.include_router(delivery_router)
from .admin_api import router as admin_router
app.include_router(admin_router)
from .ecosystem_api import router as ecosystem_router
app.include_router(ecosystem_router)
from .control_api import router as control_router
app.include_router(control_router)
from .scheduling import router as workflow_schedule_router
app.include_router(workflow_schedule_router)
from .camera_api import router as camera_router
app.include_router(camera_router)
from .camera_v2 import router as camera_v2_router
app.include_router(camera_v2_router)
from .camera_status_v2 import router as camera_status_v2_router
app.include_router(camera_status_v2_router)
from .integration_access_v2 import router as integration_access_v2_router
app.include_router(integration_access_v2_router)
from .hardware_inventory_v2 import router as hardware_inventory_v2_router
app.include_router(hardware_inventory_v2_router)
from .integration_sensors_v2 import router as integration_sensors_v2_router
app.include_router(integration_sensors_v2_router)
from .lidar_viewing import router as lidar_viewing_router
app.include_router(lidar_viewing_router)
from .inspection_maintenance import router as inspection_maintenance_router, inbox_router as scoped_inbox_router
app.include_router(inspection_maintenance_router)
app.include_router(scoped_inbox_router)
from .mapping_v2 import router as mapping_v2_router
app.include_router(mapping_v2_router)
from .map_library_v2 import router as map_library_v2_router
app.include_router(map_library_v2_router)
from .navigation_planning import router as navigation_planning_router
app.include_router(navigation_planning_router)
from .robotics_bridge_v2 import router as robotics_bridge_v2_router
app.include_router(robotics_bridge_v2_router)
from .mapping_artifacts_v2 import router as mapping_artifacts_router
app.include_router(mapping_artifacts_router)
from .admin_delivery_workspace import router as admin_delivery_workspace_router
app.include_router(admin_delivery_workspace_router)
from .passive_ai_v2 import router as passive_ai_v2_router
app.include_router(passive_ai_v2_router)

@app.middleware('http')
async def security_headers(request,call_next):
    if request.method=='POST' and request.url.path.startswith('/api/v1/camera/publisher/sessions/') and request.url.path.endswith('/image'):
        try:camera_content_length=int(request.headers.get('content-length',''))
        except ValueError:return Response('A bounded Content-Length is required for evidence uploads.',411,headers={'Cache-Control':'no-store'})
        if not 0<=camera_content_length<=2*1024*1024+65536:return Response('Evidence upload exceeds the request size limit.',413,headers={'Cache-Control':'no-store'})
    if production() and (request.url.path.startswith('/api/v1/demo/') or request.url.path.startswith('/api/v1/integrations/replay') or (request.method=='POST' and request.url.path.endswith('/approve') and '/missions/' in request.url.path)):
        return Response('Physical execution and development controls are disabled in the production workspace.',status_code=403)
    if request.method not in ['GET','HEAD','OPTIONS']:
        origin=request.headers.get('origin')
        if origin and origin!=str(request.base_url).rstrip('/'):
            return Response('Cross-origin request refused',status_code=403)
    try:res=await call_next(request)
    except StaleDataError:return Response('Record changed. Refresh and retry.',409)
    except IntegrityError:return Response('Conflicting or invalid record. Refresh and retry.',409)
    res.headers['X-Content-Type-Options']='nosniff'
    res.headers['Referrer-Policy']='same-origin'
    res.headers['X-Frame-Options']='DENY'
    res.headers['Content-Security-Policy']="default-src 'self'; img-src 'self' blob: data:; media-src 'self' blob:; style-src 'self' 'unsafe-inline'; script-src 'self'; connect-src 'self'; font-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'"
    if request.url.path.startswith('/api/'):res.headers['Cache-Control']='no-store'
    return res

class Input(BaseModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False)
class Login(Input):
    email:str=Field(min_length=3,max_length=200)
    password:str=Field(min_length=1,max_length=200)
    application:str|None=Field(default=None,pattern='^(admin|manager|resident|worker|integration)$')
login_attempts=defaultdict(list)

@app.get('/api/v1/health')
def health():return {'status':'ok','mode':os.environ.get('ROBOT_MODE','simulation'),'physical_dispatch_enabled':False,'allow_live_connection':False,'version':'1.0.0'}

@app.post('/api/v1/auth/login')
def login(data:Login,request:Request,response:Response,db=Depends(get_db)):
    identifier=data.email.strip().lower()
    if re.fullmatch(r'[+\d\s()-]+',identifier):identifier=re.sub(r'[\s()-]','',identifier)
    key=(request.client.host if request.client else 'local',identifier)
    login_attempts[key]=[t for t in login_attempts[key] if time.monotonic()-t<60]
    if len(login_attempts[key])>=10:raise HTTPException(429,'Too many attempts. Try again in a minute.')
    u=db.scalar(select(User).where(or_(User.username==identifier,User.email==identifier,User.mobile==identifier),User.active==True))
    if not u or not verify_password(data.password,u.password_hash):
        login_attempts[key].append(time.monotonic());raise HTTPException(401,'Username, email, mobile number or password is incorrect')
    header_application=request.headers.get('x-reinspect-application')
    if data.application and header_application and data.application!=header_application:raise HTTPException(422,'Application identity mismatch')
    application=data.application or header_application
    if application and application!=u.role:raise HTTPException(403,'Use a '+application+' account for this application')
    token=secrets.token_urlsafe(40)
    db.add(Session(user_id=u.id,token_hash=token_hash(token),expires_at=(datetime.now(timezone.utc)+timedelta(hours=12)).isoformat()))
    # Browser applications use role-scoped sessionStorage bearer tokens.
    # Preserve explicit cookie clients without changing another application's cookie.
    if not application:response.set_cookie(COOKIE,token,httponly=True,samesite='strict',max_age=43200,secure=request.url.scheme=='https')
    return {'token':token,'user':public_user(db,u)}

def public_user(db,u):
    memberships=[]
    for m in db.scalars(select(Membership).where(Membership.user_id==u.id)):
        p=db.get(Property,m.property_id);unit=db.get(Unit,m.unit_id) if m.unit_id else None
        memberships.append({'property_id':p.id,'property_name':p.name,'unit':unit.name if unit else None,'unit_id':m.unit_id,'id':m.id,'state':membership_state(m,u.role),'access_policy':m.access_policy,'access_granted':membership_access(m,u.role),'membership_type':m.membership_type,'expires_at':m.expires_at,'contact_verified_at':m.contact_verified_at,'contact_method':m.contact_method,'rejection_reason':m.rejection_reason})
    return {'id':u.id,'username':u.username,'name':u.name,'email':u.email,'mobile':u.mobile,'role':u.role,'active':u.active,'memberships':memberships,'preferences':u.preferences}

@app.get('/api/v1/auth/me')
def me(user=Depends(current_user),db=Depends(get_db)):return public_user(db,user)

@app.post('/api/v1/auth/logout')
def logout(request:Request,response:Response,user=Depends(current_user),db=Depends(get_db)):
    token=request_token(request)
    db.execute(delete(Session).where(Session.token_hash==token_hash(token)))
    if not request.headers.get('authorization'):response.delete_cookie(COOKIE)
    return {'ok':True}

class Preferences(Input):
    notifications:bool=True
    theme:str=Field(default='light',pattern='^(light|dark)$')
@app.put('/api/v1/auth/preferences')
def preferences(data:Preferences,user=Depends(current_user),db=Depends(get_db)):
    user.preferences={**(user.preferences or {}),**data.model_dump()};
    if properties(db,user):audit(db,properties(db,user)[0],user.id,'user.preferences',user.id)
    return user.preferences

@app.get('/api/v1/config')
def config(user=Depends(current_user),db=Depends(get_db)):
    ids=properties(db,user)
    full=user.role in ['manager','integration']
    return {'properties':[dump(x) for x in db.scalars(select(Property).where(Property.id.in_(ids)))],
     'buildings':[dump(x) for x in db.scalars(select(Building).where(Building.property_id.in_(ids)))],
     'floors':[dump(x) for x in db.scalars(select(Floor).where(Floor.property_id.in_(ids)))],
     'checkpoints':[{k:v for k,v in dump(x).items() if full or k in ['id','name','floor_id','property_id','active']} for x in db.scalars(select(Checkpoint).where(Checkpoint.property_id.in_(ids),Checkpoint.access_scope=='shared'))],
     'units':[dump(x) for x in db.scalars(select(Unit).where(Unit.property_id.in_(ids)))] if full else [],'categories':CATEGORIES[:8],'mode':'production' if production() else 'simulation','physical_dispatch_enabled':False,'allow_live_connection':False}

@app.get('/api/v1/manager/snapshot')
def snapshot(user=Depends(manager),db=Depends(get_db)):
    ids=properties(db,user)
    result={}
    for key,model in [('complaints',Complaint),('technicians',Technician),('missions',Mission),('observations',Observation),('verifications',Verification),('zones',Zone),('schedules',CleaningSchedule),('cleaning_records',CleaningRecord),('ticket_history',TicketHistory),('mission_events',MissionEvent),('assignments',Assignment),('audit_logs',AuditLog),('evidence',Evidence),('capabilities',Capability),('telemetry_history',Telemetry)]:
        result[key]=[dump(x) for x in db.scalars(select(model).where(model.property_id.in_(ids)).order_by(model.created_at.desc()))]
    result['tickets']=[ticket_dump(db,t) for t in db.scalars(select(Ticket).where(Ticket.property_id.in_(ids)).order_by(Ticket.updated_at.desc()))]
    result['robots']=[robot_dump(db,r) for r in db.scalars(select(Robot).where(Robot.property_id.in_(ids)))]
    result['simulation']=[dump(x) for x in db.scalars(select(SimulationConfig).where(SimulationConfig.property_id.in_(ids)))]
    result['users']=[public_user(db,u) for u in db.scalars(select(User).join(Membership,Membership.user_id==User.id).where(Membership.property_id.in_(ids))).unique()]
    result['analytics']=analytics_data(db,ids)
    result['config']=config(user,db)
    result['server_time']=now()
    result['workspace']=workspace_description(db,ids)
    from .manager_api import operations_data
    result['operations']=operations_data(db,ids)
    if production():validate_production(db)
    return result

def telemetry_contract(db,r):
    row=robot_dump(db,r)
    # The isolated memory controller is a recorded software source, never hardware.
    # Retain the original inventory source while preserving the frozen public enum.
    if r.source=='isolated_control_fixture':row['data_source']='recorded';row['simulation']=False
    return RobotTelemetry(**{key:row[key] for key in RobotTelemetry.model_fields if key in row}).model_dump(mode='json')

def mission_contract(m):
    row={**dump(m),'data_source':m.source,'simulation':m.source=='simulated'}
    return MissionContract(**{key:row[key] for key in MissionContract.model_fields if key in row}).model_dump(mode='json')

def verification_contract(v):
    row={**dump(v),'simulation':v.source=='simulated'}
    return VerificationContract(**{key:row[key] for key in VerificationContract.model_fields if key in row}).model_dump(mode='json')

@app.get('/api/v1/robots',response_model=list[RobotTelemetry])
def robots(user=Depends(manager),db=Depends(get_db)):return [telemetry_contract(db,r) for r in db.scalars(select(Robot).where(Robot.property_id.in_(properties(db,user))))]
@app.get('/api/v1/missions',response_model=list[MissionContract])
def missions(user=Depends(manager),db=Depends(get_db)):return [mission_contract(m) for m in db.scalars(select(Mission).where(Mission.property_id.in_(properties(db,user))))]
@app.get('/api/v1/tickets')
def tickets(user=Depends(manager),db=Depends(get_db)):return [ticket_dump(db,t) for t in db.scalars(select(Ticket).where(Ticket.property_id.in_(properties(db,user))))]
@app.get('/api/v1/verifications',response_model=list[VerificationContract])
def verifications(user=Depends(manager),db=Depends(get_db)):return [verification_contract(v) for v in db.scalars(select(Verification).where(Verification.property_id.in_(properties(db,user))))]

class ComplaintCreate(Input):
    property_id:str
    checkpoint_id:str
    category:str
    description:str=Field(min_length=8,max_length=4000)
    evidence_id:str|None=None
    idempotency_key:str|None=Field(default=None,min_length=8,max_length=80)
@app.post('/api/v1/complaints',status_code=201)
def create_complaint(data:ComplaintCreate,user=Depends(resident),db=Depends(get_db)):
    scope(db,user,data.property_id)
    cp=record(db,Checkpoint,data.checkpoint_id,user)
    if cp.property_id!=data.property_id or not cp.active or cp.access_scope!='shared':raise HTTPException(422,'Invalid location')
    if data.category not in CATEGORIES[:8]:raise HTTPException(422,'Unknown category')
    ev=evidence_for(db,data.evidence_id,data.property_id)
    if ev and ev.owner_id!=user.id:raise HTTPException(403,'Use your own uploaded photograph')
    id='RQ-'+hashlib.sha256((user.id+data.idempotency_key).encode()).hexdigest()[:16] if data.idempotency_key else uid('RQ-')
    existing=db.get(Complaint,id)
    if existing:
        if (existing.description,existing.category,existing.checkpoint_id,existing.evidence_id)!=(data.description.strip(),data.category,data.checkpoint_id,data.evidence_id):raise HTTPException(409,'Request key reused with different content')
        return complaint_view(db,existing)
    t,_=get_or_create_ticket(db,data.property_id,cp.id,data.category,'resident',user.id)
    c=Complaint(id=id,property_id=data.property_id,resident_id=user.id,ticket_id=t.id,category=data.category,checkpoint_id=cp.id,description=data.description.strip(),evidence_id=data.evidence_id,status='new')
    db.add(c);db.flush()
    db.add(Notification(property_id=c.property_id,user_id=user.id,complaint_id=c.id,message='Your request has been received. The property manager will review it.'))
    from .worker_services import notify_managers
    notify_managers(db,c.property_id,'Resident complaint submitted','A new resident request is ready for management review.',t.id,'complaint-created:'+c.id)
    audit(db,c.property_id,user.id,'complaint.created',c.id,{'ticket_id':t.id})
    return complaint_view(db,c)

def complaint_view(db,c):
    t=db.get(Ticket,c.ticket_id);cp=db.get(Checkpoint,c.checkpoint_id)
    history=list(db.scalars(select(TicketHistory).where(TicketHistory.ticket_id==t.id).order_by(TicketHistory.created_at)))
    # No resident names, technician records, raw evidence IDs, mission or robot telemetry leak.
    return {'id':c.id,'category':c.category,'description':c.description,'created_at':c.created_at,'location':cp.name,'checkpoint_id':c.checkpoint_id,'status':'REJECTED' if c.status=='rejected' else t.status,'complaint_status':c.status,'rejection_reason':c.rejection_reason,'evidence_id':c.evidence_id,'resolution_summary':t.resolution_notes if t.status=='CLOSED' else None,'timeline':[{'status':h.to_status,'timestamp':h.created_at,'message':h.to_status.replace('_',' ').capitalize()} for h in history], 'feedback':[{'rating':f.rating,'comment':f.comment,'created_at':f.created_at} for f in db.scalars(select(Feedback).where(Feedback.complaint_id==c.id,Feedback.user_id==c.resident_id))]}

@app.get('/api/v1/complaints')
def complaints(user=Depends(current_user),db=Depends(get_db)):
    if user.role=='resident':return [complaint_view(db,c) for c in db.scalars(select(Complaint).where(Complaint.resident_id==user.id,Complaint.property_id.in_(properties(db,user))).order_by(Complaint.created_at.desc()))]
    if user.role!='manager':raise HTTPException(403,'Human account required')
    return [dump(c) for c in db.scalars(select(Complaint).where(Complaint.property_id.in_(properties(db,user))))]

@app.get('/api/v1/complaints/{id}')
def complaint_detail(id:str,user=Depends(current_user),db=Depends(get_db)):
    c=record(db,Complaint,id,user)
    if user.role=='resident' and c.resident_id!=user.id:raise HTTPException(404,'Request not found')
    if user.role not in ['resident','manager']:raise HTTPException(403,'Human account required')
    return complaint_view(db,c)

class ComplaintReview(Input):
    action:str=Field(pattern='^(review|reject|link|notify)$')
    reason:str=Field(min_length=3,max_length=1000)
    ticket_id:str|None=None
@app.post('/api/v1/complaints/{id}/review')
def complaint_review(id:str,data:ComplaintReview,user=Depends(manager),db=Depends(get_db)):
    c=record(db,Complaint,id,user);old=db.get(Ticket,c.ticket_id)
    if c.status=='withdrawn':raise HTTPException(409,'This resident has withdrawn the request')
    if data.action=='link':
        target=record(db,Ticket,data.ticket_id,user)
        if target.property_id!=c.property_id or target.status in ['CLOSED','REJECTED'] or (c.scope=='private_unit' and target.checkpoint_id!=c.checkpoint_id) or (c.scope=='shared' and db.get(Checkpoint,target.checkpoint_id).access_scope!='shared'):raise HTTPException(409,'Link to an active ticket in the same property')
        c.ticket_id=target.id
        # Preserve old ticket history, but reject an orphan duplicate to avoid false open counts.
        db.flush()
        if old.id!=target.id and not db.scalar(select(Complaint.id).where(Complaint.ticket_id==old.id)) and old.status in ['REPORTED','UNDER_REVIEW']:
            transition(db,old,'REJECTED',user.id,'Merged duplicate into '+target.id)
    elif data.action=='reject':
        if old.status not in ['REPORTED','UNDER_REVIEW']:raise HTTPException(409,'A request already in maintenance must be resolved through its work order')
        c.status='rejected';c.rejection_reason=data.reason
        remaining=db.scalar(select(Complaint.id).where(Complaint.ticket_id==old.id,Complaint.id!=c.id,Complaint.status!='rejected'))
        if not remaining and old.status in ['REPORTED','UNDER_REVIEW']:transition(db,old,'REJECTED',user.id,data.reason)
    elif data.action=='review':
        if old.status not in ['REPORTED','UNDER_REVIEW']:raise HTTPException(409,'This request is already being handled through its work order')
        c.status='reviewed'
        if data.action=='review' and old.status=='REPORTED':transition(db,old,'UNDER_REVIEW',user.id,'Manager reviewed resident request')
    from .resident_api import notify_event
    msg=ResidentMessage(id=uid('MSG-'),property_id=c.property_id,user_id=c.resident_id,actor_id=user.id,complaint_id=c.id,kind='manager_response',text=data.reason,attachment_ids=[])
    db.add(msg);notify_event(db,c.property_id,c.resident_id,'Manager response',data.reason,c.id,'message:'+msg.id)
    audit(db,c.property_id,user.id,'complaint.'+data.action,c.id,{'reason':data.reason})
    return {'ok':True}

class FeedbackCreate(Input):
    rating:int=Field(ge=1,le=5)
    comment:str=Field(default='',max_length=2000)
@app.post('/api/v1/complaints/{id}/feedback')
def feedback(id:str,data:FeedbackCreate,user=Depends(resident),db=Depends(get_db)):
    c=record(db,Complaint,id,user)
    if c.resident_id!=user.id:raise HTTPException(404,'Request not found')
    if db.get(Ticket,c.ticket_id).status!='CLOSED':raise HTTPException(409,'Feedback is available after resolution')
    f=Feedback(property_id=c.property_id,complaint_id=c.id,user_id=user.id,**data.model_dump());db.add(f)
    return {'ok':True}
class Reason(Input):
    reason:str=Field(min_length=3,max_length=2000)
@app.post('/api/v1/complaints/{id}/request-review')
def request_review(id:str,data:Reason,user=Depends(resident),db=Depends(get_db)):
    c=record(db,Complaint,id,user)
    if c.resident_id!=user.id:raise HTTPException(404,'Request not found')
    t=db.get(Ticket,c.ticket_id)
    if t.status not in ['CLOSED','VERIFIED','REJECTED'] and c.status!='rejected':raise HTTPException(409,'Another review is available only after resolution or rejection')
    if t.status in ['CLOSED','VERIFIED']:transition(db,t,'REOPENED',user.id,'Resident requested another review')
    db.add(TicketHistory(property_id=t.property_id,ticket_id=t.id,actor_id=user.id,from_status=t.status,to_status=t.status,reason='Resident review request: '+data.reason))
    audit(db,c.property_id,user.id,'complaint.review_requested',c.id,{'reason':data.reason})
    return {'ok':True}

@app.post('/api/v1/evidence',status_code=201)
def upload_evidence(file:UploadFile=File(...),data_source:str=Form('recorded'),property_id:str|None=Form(None),user=Depends(current_user),db=Depends(get_db)):
    if user.role not in ['manager','resident','worker','integration']:raise HTTPException(403,'Upload permission required')
    if data_source!='recorded':raise HTTPException(422,'User uploads must be labelled recorded')
    ids=properties(db,user)
    if not ids:raise HTTPException(403,'An approved property membership is required')
    selected_property=property_id or ids[0];scope(db,user,selected_property)
    data=file.file.read(15*1024*1024+1)
    if len(data)>15*1024*1024:raise HTTPException(413,'File is larger than 15 MB')
    media=file.content_type or ''
    if media.startswith('image/'):
        try:
            im=Image.open(io.BytesIO(data))
            if im.format not in ['JPEG','PNG','WEBP']:raise ValueError('Unsupported image format')
            im.verify()
            if im.width*im.height>30_000_000:raise ValueError('Image too large')
            im=ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert('RGB');out=io.BytesIO();im.save(out,format='JPEG',quality=90);data=out.getvalue();media='image/jpeg';ext='.jpg'
        except (UnidentifiedImageError,ValueError,OSError,Image.DecompressionBombError):raise HTTPException(422,'Use a valid JPEG, PNG or WebP photograph')
    elif user.role in ['manager','integration'] and media in ['video/mp4','video/webm']:
        valid=(media=='video/mp4' and len(data)>12 and data[4:8]==b'ftyp') or (media=='video/webm' and data[:4]==bytes.fromhex('1a45dfa3'))
        if not valid:raise HTTPException(422,'Invalid video container')
        ext='.mp4' if media=='video/mp4' else '.webm'
    else:raise HTTPException(422,'Unsupported file type')
    id=uid('EV-');filename=id+ext;folder=RUNTIME/'evidence';folder.mkdir(exist_ok=True)
    (folder/filename).write_bytes(data)
    ev=Evidence(id=id,property_id=selected_property,owner_id=user.id,filename=filename,media_type=media,sha256=hashlib.sha256(data).hexdigest(),source=data_source,size=len(data));db.add(ev);db.flush()
    audit(db,ev.property_id,user.id,'evidence.uploaded',id,{'source':data_source,'media_type':media})
    return {'id':id,'source':ev.source,'media_type':media,'sha256':ev.sha256}

@app.get('/api/v1/evidence/{id}/file')
def evidence_file(id:str,user=Depends(current_user),db=Depends(get_db)):
    ev=record(db,Evidence,id,user)
    if user.role in ['resident','worker'] and ev.owner_id!=user.id:raise HTTPException(404,'Evidence not found')
    path=RUNTIME/'evidence'/ev.filename
    if not path.is_file():raise HTTPException(404,'Capture file unavailable')
    return FileResponse(path,media_type=ev.media_type,headers={'Cache-Control':'private, no-store'})

class MissionCreate(Input):
    property_id:str
    robot_id:str
    checkpoint_ids:list[str]=Field(min_length=1,max_length=30)
    type:str=Field(pattern='^(inspection|reinspection|cleaning|recovery_cleaning)$')
    priority:str=Field(default='normal',pattern='^(low|normal|high|urgent)$')
    ticket_id:str|None=None
@app.post('/api/v1/missions',status_code=201)
def create_mission(data:MissionCreate,user=Depends(manager),db=Depends(get_db)):
    if production():raise HTTPException(409,'Physical mission planning awaits registered hardware, map commissioning and execution authorisation.')
    r=record(db,Robot,data.robot_id,user)
    if r.property_id!=data.property_id:raise HTTPException(422,'Property mismatch')
    if data.type not in capabilities(db,r.id):raise HTTPException(409,'Unsupported robot capability')
    if len(set(data.checkpoint_ids))!=len(data.checkpoint_ids):raise HTTPException(422,'Duplicate checkpoints')
    for cp_id in data.checkpoint_ids:
        cp=record(db,Checkpoint,cp_id,user)
        if cp.floor_id!=r.floor_id or not cp.active or cp.access_scope!='shared' or cp.x is None or cp.y is None:raise HTTPException(422,'Checkpoint unavailable on this robot floor')
    ticket=record(db,Ticket,data.ticket_id,user) if data.ticket_id else None
    if ticket and (ticket.property_id!=data.property_id or data.checkpoint_ids!=[ticket.checkpoint_id]):raise HTTPException(422,'Ticket mission must use its issue checkpoint')
    if data.type=='reinspection' and (not ticket or ticket.status!='AWAITING_VERIFICATION'):raise HTTPException(409,'Reinspection requires a completed repair')
    if data.type in ['inspection','reinspection'] and ticket and ticket.category not in InspectionEvent.model_fields['detection_category'].annotation.__args__:raise HTTPException(409,'This category requires a human inspection; the demo has no validated detector for it')
    floor=db.get(Floor,r.floor_id)
    m=Mission(id=uid('MS-'),**data.model_dump(),map_id=floor.map_id,map_revision=floor.map_revision,source='simulated')
    db.add(m);db.flush();mission_event(db,m,'requested','Manager created a predefined '+m.type+' intent')
    audit(db,m.property_id,user.id,'mission.created',m.id)
    return dump(m)
@app.post('/api/v1/missions/{id}/approve')
def approve_mission(id:str,user=Depends(manager),db=Depends(get_db)):
    m=record(db,Mission,id,user);approve(db,m,user.id);audit(db,m.property_id,user.id,'mission.approved',m.id);return dump(m)
@app.post('/api/v1/missions/{id}/cancel')
def cancel_mission(id:str,data:Reason,user=Depends(manager),db=Depends(get_db)):
    m=record(db,Mission,id,user)
    if m.type=='material_delivery':
        from .delivery import Delivery,emit
        delivery=db.scalar(select(Delivery).where(Delivery.mission_id==m.id))
        if not delivery:raise HTTPException(409,'Delivery mission correlation is missing')
        if delivery.status not in ['AWAITING_DISPATCH','ON_HOLD'] or m.status not in ['PENDING_APPROVAL','QUEUED']:raise HTTPException(409,'An active physical cargo journey requires an authorised fleet cancellation and safe handoff')
        support=db.get(SupportRequest,delivery.support_request_id);support.status='CANCELLED';emit(db,delivery,'CANCELLED',user.id,'mission_cancelled',data.reason)
    if m.status not in ['PENDING_APPROVAL','QUEUED','RUNNING']:raise HTTPException(409,'Mission is already terminal')
    if m.status=='RUNNING':fail(db,m,db.get(Robot,m.robot_id),data.reason)
    elif m.ticket_id and m.type=='reinspection':
        t=db.get(Ticket,m.ticket_id)
        if t.status=='VERIFYING':transition(db,t,'AWAITING_VERIFICATION',user.id,'Reinspection cancelled')
    m.status='CANCELLED';m.failure_reason=data.reason;m.completed_at=now();mission_event(db,m,'cancelled',data.reason)
    audit(db,m.property_id,user.id,'mission.cancelled',m.id,{'reason':data.reason});return dump(m)

class TicketUpdate(Input):
    status:str
    reason:str=Field(min_length=3,max_length=2000)
    revision:int
    technician_id:str|None=None
    evidence_id:str|None=None
    priority:str|None=Field(default=None,pattern='^(low|normal|high|urgent)$')
@app.post('/api/v1/tickets/{id}/transition')
def update_ticket(id:str,data:TicketUpdate,user=Depends(manager),db=Depends(get_db)):
    t=record(db,Ticket,id,user)
    if t.revision!=data.revision:raise HTTPException(409,'Ticket changed. Refresh before saving.')
    if data.status in ['VERIFYING','VERIFIED']:raise HTTPException(403,'This state is controlled by the verified inspection workflow')
    ev=evidence_for(db,data.evidence_id,t.property_id)
    if data.status=='CLOSED':
        v=db.scalar(select(Verification).where(Verification.ticket_id==t.id).order_by(Verification.created_at.desc()))
        if not v or v.outcome!='RESOLVED' or t.status!='VERIFIED':raise HTTPException(409,'A resolved verification is required before closure')
        v.manager_decision='confirmed';v.manager_id=user.id;v.decision_at=now();t.resolution_notes=data.reason
    if data.status=='ASSIGNED':
        tech=record(db,Technician,data.technician_id,user)
        from .worker_services import validate_assignment
        validate_assignment(db,tech,t.property_id)
        from .worker_services import assignment_created
        assignment_created(db,t,tech,user.id)
    if data.status=='AWAITING_VERIFICATION' and t.status in ['ASSIGNED','IN_PROGRESS','REOPENED']:
        if not t.technician_id:raise HTTPException(409,'Assign a technician before recording completion')
        assignment=db.scalar(select(Assignment).where(Assignment.ticket_id==t.id).order_by(Assignment.created_at.desc()))
        if assignment:assignment.completed_at=now();assignment.notes=data.reason;assignment.evidence_id=ev.id if ev else None
        t.resolution_notes=data.reason
    if data.status=='HUMAN_REVIEW' and t.status=='VERIFIED':
        v=db.scalar(select(Verification).where(Verification.ticket_id==t.id).order_by(Verification.created_at.desc()))
        if v:v.manager_decision='disputed';v.manager_id=user.id;v.decision_at=now()
    if data.priority:t.priority=data.priority
    transition(db,t,data.status,user.id,data.reason,data.evidence_id);db.flush()
    return ticket_dump(db,t)

@app.post('/api/v1/observations',status_code=201)
def observations(data:InspectionEvent,user=Depends(integrator),db=Depends(get_db)):
    if production():
        if data.simulation or data.data_source.value!='recorded':raise HTTPException(403,'Only traceable recorded evidence is accepted; physical integration is not authorised.')
        raise HTTPException(409,'Register the deployed model and its supported classes before production ingestion.')
    scope(db,user,data.property_id);obs,created=ingest(db,data,user.id)
    return {'id':obs.id,'ticket_id':obs.ticket_id,'created':created}
class ObservationReview(Input):
    decision:str=Field(pattern='^(accepted|dismissed|needs_review)$')
    reason:str=Field(min_length=3,max_length=2000)
@app.post('/api/v1/observations/{id}/review')
def observation_review(id:str,data:ObservationReview,user=Depends(manager),db=Depends(get_db)):
    o=record(db,Observation,id,user);o.review=data.decision;audit(db,o.property_id,user.id,'observation.reviewed',o.id,data.model_dump());return dump(o)

@app.get('/api/v1/notifications')
def notifications(user=Depends(current_user),db=Depends(get_db)):return [dump(n) for n in db.scalars(select(Notification).where(Notification.user_id==user.id,Notification.deleted_at==None,Notification.property_id.in_(properties(db,user))).order_by(Notification.created_at.desc()))]
@app.post('/api/v1/notifications/{id}/read')
def read_notification(id:str,user=Depends(current_user),db=Depends(get_db)):
    n=record(db,Notification,id,user)
    if n.user_id!=user.id:raise HTTPException(404,'Notification not found')
    n.read=True;return {'ok':True}

class TechnicianCreate(Input):
    property_id:str
    name:str=Field(min_length=2,max_length=100)
    department:str=Field(min_length=2,max_length=100)
    available:bool=True
@app.post('/api/v1/technicians',status_code=201)
def add_technician(data:TechnicianCreate,user=Depends(manager),db=Depends(get_db)):
    scope(db,user,data.property_id);t=Technician(**data.model_dump());db.add(t);db.flush();audit(db,t.property_id,user.id,'technician.created',t.id);return dump(t)
class Availability(Input):
    available:bool
@app.put('/api/v1/technicians/{id}')
def technician_available(id:str,data:Availability,user=Depends(manager),db=Depends(get_db)):
    t=record(db,Technician,id,user)
    if t.user_id:
        from .worker_services import working
        if data.available and working(db,t.id):raise HTTPException(409,'An active worker task prevents available status')
        t.availability='available' if data.available else 'off_duty'
    t.available=data.available;audit(db,t.property_id,user.id,'technician.availability',t.id,data.model_dump());return dump(t)
class ScheduleCreate(Input):
    property_id:str
    zone_id:str
    name:str=Field(min_length=3,max_length=120)
    time_of_day:str=Field(pattern='^([01][0-9]|2[0-3]):[0-5][0-9]$')
    enabled:bool=True
@app.post('/api/v1/cleaning/schedules',status_code=201)
def add_schedule(data:ScheduleCreate,user=Depends(manager),db=Depends(get_db)):
    z=record(db,Zone,data.zone_id,user)
    if z.property_id!=data.property_id or z.kind!='cleaning':raise HTTPException(422,'Choose a cleaning zone')
    s=CleaningSchedule(**data.model_dump());db.add(s);db.flush();audit(db,s.property_id,user.id,'schedule.created',s.id);return dump(s)
class Enabled(Input):
    enabled:bool
@app.put('/api/v1/cleaning/schedules/{id}')
def schedule_enabled(id:str,data:Enabled,user=Depends(manager),db=Depends(get_db)):
    s=record(db,CleaningSchedule,id,user);s.enabled=data.enabled;audit(db,s.property_id,user.id,'schedule.updated',s.id,data.model_dump());return dump(s)
class CapabilityUpdate(Input):
    enabled:bool
@app.put('/api/v1/capabilities/{id}')
def capability_update(id:str,data:CapabilityUpdate,user=Depends(manager),db=Depends(get_db)):
    c=record(db,Capability,id,user);c.enabled=data.enabled;audit(db,c.property_id,user.id,'capability.updated',c.id,data.model_dump());return dump(c)
class PropertyUpdate(Input):
    name:str=Field(min_length=2,max_length=160)
    address:str=Field(max_length=300)
@app.put('/api/v1/properties/{id}')
def property_update(id:str,data:PropertyUpdate,user=Depends(manager),db=Depends(get_db)):
    scope(db,user,id);p=db.get(Property,id);p.name=data.name;p.settings={**p.settings,'address':data.address};audit(db,id,user.id,'property.updated',id);return dump(p)
class NamedConfig(Input):
    property_id:str
    name:str=Field(min_length=2,max_length=100)
    parent_id:str|None=None
@app.post('/api/v1/config/{kind}',status_code=201)
def add_config(kind:str,data:NamedConfig,user=Depends(manager),db=Depends(get_db)):
    scope(db,user,data.property_id)
    if kind=='buildings':obj=Building(property_id=data.property_id,name=data.name)
    elif kind=='floors':
        parent=record(db,Building,data.parent_id,user)
        if parent.property_id!=data.property_id:raise HTTPException(422,'Parent property mismatch')
        obj=Floor(property_id=data.property_id,building_id=parent.id,name=data.name,map_id=uid('map-'),map_revision='1')
    elif kind=='units':
        parent=record(db,Floor,data.parent_id,user)
        if parent.property_id!=data.property_id:raise HTTPException(422,'Parent property mismatch')
        obj=Unit(property_id=data.property_id,floor_id=parent.id,name=data.name)
    else:raise HTTPException(404,'Unsupported configuration type')
    db.add(obj);db.flush();audit(db,data.property_id,user.id,'config.created',obj.id,{'kind':kind});return dump(obj)
class CheckpointUpdate(Input):
    name:str=Field(min_length=2,max_length=100)
    active:bool
@app.put('/api/v1/checkpoints/{id}')
def checkpoint_update(id:str,data:CheckpointUpdate,user=Depends(manager),db=Depends(get_db)):
    cp=record(db,Checkpoint,id,user)
    from .manager_api import writable_legacy_geometry
    writable_legacy_geometry(db,db.get(Floor,cp.floor_id))
    if not data.active:
        if any(id in m.checkpoint_ids for m in db.scalars(select(Mission).where(Mission.property_id==cp.property_id,Mission.status.in_(['PENDING_APPROVAL','QUEUED','RUNNING'])))):raise HTTPException(409,'Checkpoint is used by a pending or active mission')
    if cp.access_scope!='shared':raise HTTPException(403,'Private units cannot be configured as navigation checkpoints')
    cp.name=data.name;cp.active=data.active;audit(db,cp.property_id,user.id,'checkpoint.updated',cp.id);return dump(cp)
class UserCreate(Input):
    property_id:str
    name:str=Field(min_length=2,max_length=100)
    email:str=Field(min_length=5,max_length=200,pattern=r'^[^\s@]+@[^\s@]+\.[^\s@]+$')
    role:str=Field(pattern='^(manager|resident)$')
    unit_id:str|None=None
@app.post('/api/v1/users',status_code=201)
def add_user(data:UserCreate,user=Depends(manager),db=Depends(get_db)):
    scope(db,user,data.property_id)
    if data.role=='resident':
        unit=record(db,Unit,data.unit_id,user)
        if unit.property_id!=data.property_id:raise HTTPException(422,'Unit property mismatch')
    if db.scalar(select(User.id).where(User.email==data.email.lower())):raise HTTPException(409,'Email already exists')
    password=secrets.token_urlsafe(15);u=User(name=data.name,email=data.email.lower(),role=data.role,password_hash=hash_password(password));db.add(u);db.flush()
    db.add(Membership(user_id=u.id,property_id=data.property_id,unit_id=data.unit_id if data.role=='resident' else None,state='pending_contact' if data.role=='resident' else 'active'));db.flush();audit(db,data.property_id,user.id,'user.created',u.id)
    return {'user':public_user(db,u),'temporary_password':password}
class UserActive(Input):
    active:bool
@app.put('/api/v1/users/{id}/active')
def user_active(id:str,data:UserActive,user=Depends(manager),db=Depends(get_db)):
    target=db.get(User,id)
    # This operation changes the global identity, including pending memberships.
    # Effective access alone cannot establish ownership of a shared account.
    target_properties=set(db.scalars(select(Membership.property_id).where(Membership.user_id==id))) if target else set()
    manager_properties=set(properties(db,user))
    if not target or not target_properties & manager_properties:raise HTTPException(404,'User not found')
    if id==user.id:raise HTTPException(409,'Cannot deactivate your own account')
    if production():
        if target.role!='resident':raise HTTPException(403,'Resident access management cannot alter service or manager accounts')
        if not target_properties.issubset(manager_properties):raise HTTPException(409,'This account spans other properties; central access administration is required')
    target.active=data.active
    if not data.active:db.execute(delete(Session).where(Session.user_id==id))
    audit(db,properties(db,user)[0],user.id,'user.active',id,data.model_dump());return {'ok':True}

class SimUpdate(Input):
    obstacle_present:bool
    scenario:str=Field(pattern='^(normal|blocked|offline|failure|camera_unavailable|uncertain|viewpoint_mismatch)$')
    speed:float=Field(default=4,ge=.5,le=10)
@app.put('/api/v1/demo/scenario')
def sim_update(data:SimUpdate,user=Depends(manager),db=Depends(get_db)):
    c=db.scalar(select(SimulationConfig).where(SimulationConfig.property_id.in_(properties(db,user))))
    for k,v in data.model_dump().items():setattr(c,k,v)
    audit(db,c.property_id,user.id,'simulation.scenario',c.id,data.model_dump());return dump(c)
class Reset(Input):
    confirmation:str
@app.post('/api/v1/demo/reset')
def demo_reset(data:Reset,user=Depends(manager),db=Depends(get_db)):
    if data.confirmation!='RESET ZYNK DEMO':raise HTTPException(422,'Type RESET ZYNK DEMO')
    ids=properties(db,user)
    if ids!=['zynk-campus']:raise HTTPException(403,'Reset is restricted to the fictional seeded property')
    from .delivery import Delivery,DeliveryEvent
    for model in [DeliveryEvent,Delivery]:db.execute(delete(model).where(model.property_id=='zynk-campus'))
    for model in [ReinspectionRequest,SupportRequest,WorkerUpdate,Feedback,Notification,Verification,Observation,TicketHistory,Assignment,Complaint,CleaningRecord,MissionEvent,Telemetry,Mission,Ticket,AuditLog]:db.execute(delete(model).where(model.property_id=='zynk-campus'))
    # Preserve accounts/configuration/uploads; reset demonstration workflow and virtual robot.
    c=db.scalar(select(SimulationConfig).where(SimulationConfig.property_id=='zynk-campus'));c.obstacle_present=True;c.scenario='normal';c.speed=4
    for r in db.scalars(select(Robot).where(Robot.property_id=='zynk-campus')):r.x=4;r.y=11;r.yaw=0;r.battery=94;r.connection='online';r.status='available';r.last_seen=now();r.charging=True
    for s in db.scalars(select(CleaningSchedule).where(CleaningSchedule.property_id=='zynk-campus')):s.enabled=False;s.last_queued_date=None
    audit(db,'zynk-campus',user.id,'demo.reset','zynk-campus')
    return {'ok':True,'preserved':'Accounts, configuration and uploaded evidence retained'}

def analytics_data(db,ids):
    if production():validate_production(db)
    ts=list(db.scalars(select(Ticket).where(Ticket.property_id.in_(ids))));ms=list(db.scalars(select(Mission).where(Mission.property_id.in_(ids))));vs=list(db.scalars(select(Verification).where(Verification.property_id.in_(ids))))
    cs=list(db.scalars(select(Complaint).where(Complaint.property_id.in_(ids))))
    robots=list(db.scalars(select(Robot).where(Robot.property_id.in_(ids))))
    histories=list(db.scalars(select(TicketHistory).where(TicketHistory.property_id.in_(ids))))
    def group(values):
        out={}
        for x in values:out[x]=out.get(x,0)+1
        return [{'name':k,'value':v} for k,v in out.items()]
    response=[];resolution=[]
    for t in ts:
        first=next((h for h in sorted(histories,key=lambda h:h.created_at) if h.ticket_id==t.id and h.to_status not in ['REPORTED']),None)
        if first:response.append((datetime.fromisoformat(first.created_at)-datetime.fromisoformat(t.created_at)).total_seconds()/60)
        if t.status=='CLOSED':resolution.append((datetime.fromisoformat(t.updated_at)-datetime.fromisoformat(t.created_at)).total_seconds()/60)
    terminal=[m for m in ms if m.status in ['COMPLETED','FAILED','CANCELLED']]
    locs=group([db.get(Checkpoint,t.checkpoint_id).name for t in ts])
    records=list(db.scalars(select(CleaningRecord).where(CleaningRecord.property_id.in_(ids))))
    return {'active_robots':sum(r.connection=='online' and r.status!='unavailable' for r in robots),'available_robots':sum(r.connection=='online' and r.status=='available' for r in robots),'open_issues':sum(t.status not in ['CLOSED','REJECTED'] for t in ts),'pending_complaints':sum(c.status=='new' for c in cs),'awaiting_verification':sum(t.status in ['AWAITING_VERIFICATION','VERIFYING','VERIFIED','HUMAN_REVIEW'] for t in ts),'completed_inspections':sum(m.status=='COMPLETED' and m.type in ['inspection','reinspection'] for m in ms),'by_category':group([t.category for t in ts]),'by_floor':group([db.get(Floor,db.get(Checkpoint,t.checkpoint_id).floor_id).name for t in ts]),'verification_outcomes':group([v.outcome for v in vs]),'inspection_activity':group([m.created_at[:10] for m in ms if m.type in ['inspection','reinspection']]),'reopened_tickets':len({h.ticket_id for h in histories if h.to_status=='REOPENED'}),'recurring_locations':[l for l in locs if l['value']>1],'average_response_minutes':round(sum(response)/len(response),2) if response else None,'average_resolution_minutes':round(sum(resolution)/len(resolution),2) if resolution else None,'mission_success_rate':round(100*sum(m.status=='COMPLETED' for m in terminal)/len(terminal),1) if terminal else None,'cleaning_area_coverage_percent':None,'simulated_cleaning_checkpoint_visits':sum(r.status=='visited_simulated' for r in records),'missed_cleaning_checkpoints':sum(r.status=='missed' for r in records),'physical_cleaning_verified':False}

@app.get('/api/v1/analytics')
def analytics(user=Depends(manager),db=Depends(get_db)):return analytics_data(db,properties(db,user))
@app.get('/api/v1/reports/{format}')
def report(format:str,user=Depends(manager),db=Depends(get_db)):
    if production():
        from .manager_api import reports
        return reports(format,user=user,db=db)
    ts=[ticket_dump(db,t) for t in db.scalars(select(Ticket).where(Ticket.property_id.in_(properties(db,user))))]
    if format=='csv':
        stream=io.StringIO();writer=csv.writer(stream);writer.writerow(['Ticket','Category','Location','Status','Priority','Created','Updated','Source'])
        def cell(s):
            s=str(s or '');return "'"+s if s.startswith(('=','+','-','@','\t','\r','\n')) else s
        for t in ts:writer.writerow([cell(t[k]) for k in ['id','category','location','status','priority','created_at','updated_at','source']])
        return Response(stream.getvalue(),media_type='text/csv',headers={'Content-Disposition':'attachment; filename="reinspect-tickets.csv"'})
    if format=='pdf':
        from reportlab.pdfgen import canvas
        from reportlab.lib.pagesizes import A4
        stream=io.BytesIO();c=canvas.Canvas(stream,pagesize=A4);c.setTitle('ReInspect AI property report')
        def heading():
            c.setFillColorRGB(.05,.16,.22);c.rect(0,754,595,88,fill=1,stroke=0);c.setFillColorRGB(1,1,1);c.setFont('Helvetica-Bold',22);c.drawString(34,798,'ReInspect AI');c.setFont('Helvetica',11);c.drawString(34,775,'Zynk Campus | SIMULATION | '+now()[:19]);c.setFillColorRGB(.1,.16,.2)
        heading();y=722
        a=analytics_data(db,properties(db,user));c.setFont('Helvetica',11)
        for key in ['open_issues','completed_inspections','reopened_tickets','mission_success_rate','average_response_minutes','average_resolution_minutes']:
            c.drawString(34,y,key.replace('_',' ').capitalize()+': '+str(a[key]));y-=21
        y-=20
        for t in ts:
            if y<70:c.showPage();heading();y=720
            c.setFont('Helvetica-Bold',10);c.drawString(34,y,t['id']+' | '+t['status']);y-=16;c.setFont('Helvetica',10);c.drawString(34,y,(t['title']+' | '+t['location']+' | '+t['source'])[:96]);y-=28
        c.setFont('Helvetica',9);c.drawString(34,35,'Simulated records only. Physical cleaning and hardware capabilities unverified.');c.save()
        return Response(stream.getvalue(),media_type='application/pdf',headers={'Content-Disposition':'attachment; filename="reinspect-report.pdf"'})
    raise HTTPException(404,'Choose csv or pdf')

class ReplayRestore(Input):
    robot_id:str='AMR-01'
@app.post('/api/v1/integrations/replay')
def replay_telemetry(file:UploadFile=File(...),robot_id:str=Form('AMR-01'),user=Depends(manager),db=Depends(get_db)):
    from .adapters import AcuNavOfflineAdapter
    r=record(db,Robot,robot_id,user)
    if db.scalar(select(Mission.id).where(Mission.robot_id==r.id,Mission.status.in_(['QUEUED','RUNNING']))):raise HTTPException(409,'Finish or cancel virtual missions before replay')
    raw=file.file.read(512*1024+1)
    if len(raw)>512*1024:raise HTTPException(413,'Replay file exceeds 512 KB')
    try:
        envelopes=[json.loads(line) for line in raw.decode().splitlines() if line.strip()]
        if not envelopes or len(envelopes)>1000:raise ValueError('Use 1 to 1000 JSONL envelopes')
        adapter=AcuNavOfflineAdapter();rows=[adapter.normalize(e) for e in envelopes]
    except (ValueError,TypeError,KeyError) as exc:raise HTTPException(422,'Invalid saved SSE recording: '+str(exc))
    for row in rows:db.add(Telemetry(property_id=r.property_id,robot_id=r.id,payload={**row,'robot_id':r.id}))
    last=rows[-1];pose=last['pose'];floor=db.get(Floor,r.floor_id)
    if last['native_payload'].get('map_id')!=floor.map_id or last['native_payload'].get('map_revision')!=floor.map_revision:pose=None
    r.x=pose['x'] if pose else None;r.y=pose['y'] if pose else None;r.yaw=pose['yaw'] if pose else None
    r.battery=None;r.charging=None;r.camera_available=False;r.connection=last['connection'];r.last_seen=last['timestamp'];r.status='recorded replay';r.source='recorded'
    audit(db,r.property_id,user.id,'telemetry.replayed',r.id,{'envelopes':len(rows),'source':'recorded'})
    return {'robot_id':r.id,'envelopes':len(rows),'connection':r.connection,'source':'recorded','live_connection':False}
@app.post('/api/v1/integrations/replay/restore')
def restore_simulation(data:ReplayRestore,user=Depends(manager),db=Depends(get_db)):
    r=record(db,Robot,data.robot_id,user)
    if r.source!='recorded':raise HTTPException(409,'No recorded replay is active')
    r.source='simulated';r.x=4;r.y=11;r.yaw=0;r.battery=94;r.charging=True;r.camera_available=True;r.connection='online';r.last_seen=now();r.status='available'
    db.execute(delete(Telemetry).where(Telemetry.robot_id==r.id))
    audit(db,r.property_id,user.id,'simulation.restored',r.id)
    return {'ok':True}

@app.websocket('/api/v1/ws')
async def websocket(ws:WebSocket):
    origin=ws.headers.get('origin')
    expected=('https' if ws.url.scheme=='wss' else 'http')+'://'+ws.headers.get('host','')
    if origin and origin!=expected:await ws.close(code=4403);return
    await ws.accept()
    try:
        auth=await asyncio.wait_for(ws.receive_json(),timeout=5)
        token=auth.get('token','') if isinstance(auth,dict) else ''
        with SessionLocal() as db:
            u=find_user(db,token)
            if not u or u.role not in ['manager','resident','worker'] or (u.role in ['resident','worker'] and not properties(db,u)):await ws.close(code=4401);return
            user_id=u.id;role=u.role
        await ws.send_json({'type':'ready','role':role})
        previous=None
        while True:
            with SessionLocal() as db:
                u=find_user(db,token)
                if not u or (u.role in ['resident','worker'] and not properties(db,u)):await ws.close(code=4401);return
                if role=='manager':
                    ids=properties(db,u)
                    data=[telemetry_contract(db,r) for r in db.scalars(select(Robot).where(Robot.property_id.in_(ids)))]
                    await ws.send_json({'type':'telemetry','data':data})
                    key=str([(db.scalar(select(func.max(model.created_at)).where(model.property_id.in_(ids))),db.scalar(select(func.count()).select_from(model).where(model.property_id.in_(ids)))) for model in [MissionEvent,TicketHistory,Complaint,Observation,AuditLog]])
                elif role=='worker':
                    tech=db.scalar(select(Technician).where(Technician.user_id==user_id))
                    key=str([(n.id,n.read,n.deleted_at) for n in db.scalars(select(Notification).where(Notification.user_id==user_id))])+str([(a.id,a.state,a.revision,db.get(Ticket,a.ticket_id).revision) for a in db.scalars(select(Assignment).where(Assignment.technician_id==tech.id))]) if tech else ''
                else:
                    key=str([(n.id,n.read) for n in db.scalars(select(Notification).where(Notification.user_id==user_id))])+str([(c.id,c.status,c.ticket_id) for c in db.scalars(select(Complaint).where(Complaint.resident_id==user_id))])
                if key!=previous:
                    await ws.send_json({'type':'changed','resource':'property' if role=='manager' else 'requests','at':now()});previous=key
            await asyncio.sleep(.5)
    except (WebSocketDisconnect,asyncio.TimeoutError,RuntimeError):pass

@app.get('/api/v1/docs',response_class=HTMLResponse)
def api_docs():
    paths=app.openapi()['paths']
    rows=''.join('<tr><td>'+method.upper()+'</td><td>'+path+'</td><td>'+op.get('summary','')+'</td></tr>' for path,v in paths.items() for method,op in v.items())
    return '<!doctype html><html><head><title>ReInspect API</title><meta name="viewport" content="width=device-width"><style>body{font:16px system-ui;margin:40px;max-width:1100px;color:#18313b}table{border-collapse:collapse;width:100%}td{padding:12px;border-bottom:1px solid #d9e2e6}a{color:#087e72}</style></head><body><h1>ReInspect AI API v1</h1><p>Offline API reference. Authenticate with POST /api/v1/auth/login; use the returned bearer token. Manager, resident and integration permissions are enforced by the server.</p><p><a href="/api/v1/openapi.json">Download OpenAPI 3.1 specification</a></p><table>'+rows+'</table></body></html>'

@app.get('/')
def index():return RedirectResponse('/manager/')
# Optional isolated frontend directory lets QA review builds without changing the live release.
FRONTEND_ROOT=Path(os.environ.get('REINSPECT_FRONTEND_ROOT',ROOT)).resolve()
# Serve built apps from one origin. Fallback supports direct React Router navigation.
for application in ['admin','manager','resident','worker']:
    dist=FRONTEND_ROOT/(application+'-app')/'dist'
    if (dist/'assets').exists():app.mount('/'+application+'/assets',StaticFiles(directory=dist/'assets'),name=application+'-assets')

@app.get('/{application}/{rest:path}',include_in_schema=False)
def frontend(application:str,rest:str):
    if application not in ['admin','manager','resident','worker']:raise HTTPException(404,'Not found')
    root=(FRONTEND_ROOT/(application+'-app')/'dist').resolve();candidate=(root/rest).resolve()
    if not candidate.is_relative_to(root):raise HTTPException(404,'Not found')
    if candidate.is_file():return FileResponse(candidate,headers={'Cache-Control':'no-cache'})
    index=root/'index.html'
    if not index.exists():raise HTTPException(503,'Frontend not built. Run ./scripts/setup.sh')
    return FileResponse(index,headers={'Cache-Control':'no-cache'})

# Security declarations are part of the generated, offline OpenAPI contract.
from fastapi.openapi.utils import get_openapi

def application_openapi():
    if app.openapi_schema:return app.openapi_schema
    schema=get_openapi(title=app.title,version=app.version,description=app.description,routes=app.routes)
    schema.setdefault('components',{}).setdefault('securitySchemes',{}).update({'sessionBearer':{'type':'http','scheme':'bearer','description':'Opaque 12-hour local session token from /auth/login'},'sessionCookie':{'type':'apiKey','in':'cookie','name':COOKIE}})
    for path,operations in schema['paths'].items():
        if path not in ['/api/v1/health','/api/v1/auth/login','/api/v1/docs'] and not path.startswith(('/api/v1/resident/auth/','/api/v1/worker/auth/')):
            for operation in operations.values():
                if isinstance(operation,dict):operation['security']=[{'sessionBearer':[]},{'sessionCookie':[]}]
    app.openapi_schema=schema
    return schema
app.openapi=application_openapi
