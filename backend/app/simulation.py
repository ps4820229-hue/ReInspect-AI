import asyncio,math,logging
from datetime import datetime
from zoneinfo import ZoneInfo,ZoneInfoNotFoundError
from sqlalchemy import select,delete
from .db import SessionLocal,now,uid
from .models import *
from .geometry import route_between,sample_route,walkable
from .services import mission_event,transition,ingest,capabilities,robot_dump
from .contracts import InspectionEvent
from .seed import simulated_evidence
log=logging.getLogger(__name__)

def fail(db,m,r,reason):
    m.status='FAILED';m.failure_reason=reason;m.completed_at=now();r.status='available'
    mission_event(db,m,'failed',reason)
    if m.ticket_id:
        t=db.get(Ticket,m.ticket_id)
        if t.status=='VERIFYING':transition(db,t,'AWAITING_VERIFICATION',None,'Reinspection mission failed: '+reason)
    if m.type in ['cleaning','recovery_cleaning']:
        for cp in m.checkpoint_ids:db.add(CleaningRecord(property_id=m.property_id,mission_id=m.id,checkpoint_id=cp,status='missed',source='simulated'))

def approve(db,m,user_id):
    from fastapi import HTTPException
    if m.source!='simulated':raise HTTPException(403,'Only simulation mission dispatch is implemented')
    if m.status!='PENDING_APPROVAL':raise HTTPException(409,'Mission is not awaiting approval')
    r=db.get(Robot,m.robot_id)
    from .control_api import assert_no_manual_control
    assert_no_manual_control(r.id)
    if r.source!='simulated':raise HTTPException(409,'Recorded telemetry cannot admit a simulation mission; restore virtual telemetry first')
    if m.type not in capabilities(db,r.id):raise HTTPException(409,'Robot does not support this capability')
    for cp_id in m.checkpoint_ids:
        cp=db.get(Checkpoint,cp_id)
        if not cp or cp.access_scope!='shared' or not cp.active or cp.x is None or cp.y is None:raise HTTPException(403,'Private or inactive locations cannot receive missions')
    floor=db.get(Floor,r.floor_id)
    if floor.map_id!=m.map_id or floor.map_revision!=m.map_revision:raise HTTPException(409,'Mission map revision changed')
    mapping=db.scalar(select(ManagementRecord).where(ManagementRecord.kind=='map',ManagementRecord.subject_id==floor.id,ManagementRecord.property_id==r.property_id))
    if mapping and mapping.payload.get('source')=='admin_publication':raise HTTPException(409,'The fixture simulator cannot navigate an imported property map')
    if r.connection!='online' or r.last_seen is None or (datetime.fromisoformat(now())-datetime.fromisoformat(r.last_seen)).total_seconds()>5:raise HTTPException(409,'Robot telemetry is unavailable or stale')
    if r.battery is None or r.battery<15:raise HTTPException(409,'Robot battery does not permit a simulated mission')
    if m.type=='reinspection':
        t=db.get(Ticket,m.ticket_id)
        if not t or t.status!='AWAITING_VERIFICATION':raise HTTPException(409,'Repair must be reported complete before reinspection')
        if db.scalar(select(Mission.id).where(Mission.ticket_id==t.id,Mission.type=='reinspection',Mission.status.in_(['QUEUED','RUNNING']))):raise HTTPException(409,'A reinspection is already active')
        transition(db,t,'VERIFYING',user_id,'Manager approved checkpoint reinspection')
    m.approved_by=user_id;m.status='QUEUED'
    mission_event(db,m,'approved','Manager approved the predefined simulation mission')

def tick(db,dt=.2):
    config=db.scalar(select(SimulationConfig))
    if not config:return
    for r in db.scalars(select(Robot).where(Robot.source=='simulated')):
        active=db.scalar(select(Mission).where(Mission.robot_id==r.id,Mission.status=='RUNNING'))
        floor=db.get(Floor,r.floor_id)
        mapping=db.scalar(select(ManagementRecord).where(ManagementRecord.kind=='map',ManagementRecord.subject_id==floor.id,ManagementRecord.property_id==r.property_id))
        if mapping and mapping.payload.get('source')=='admin_publication':
            if active:fail(db,active,r,'Fixture geometry is unavailable on the administrator-published map')
            r.connection='offline';r.status='unavailable';r.charging=False
            continue
        if active and (active.map_id,active.map_revision)!=(floor.map_id,floor.map_revision):
            fail(db,active,r,'Map changed during the virtual mission');r.x=None;r.y=None;r.yaw=None
            continue
        if config.scenario=='offline':
            r.connection='offline';r.status='unavailable';r.charging=False
            if active:fail(db,active,r,'Simulated connection interruption; mission not replayed');r.status='unavailable'
            continue
        r.connection='online';r.last_seen=now();r.camera_available=config.scenario!='camera_unavailable'
        if r.status=='unavailable':r.status='available'
        if not active:
            pending=list(db.scalars(select(Mission).where(Mission.robot_id==r.id,Mission.status=='QUEUED')))
            pending.sort(key=lambda m:({'urgent':0,'high':1,'normal':2,'low':3}.get(m.priority,2),m.created_at))
            if pending:
                active=pending[0]
                if active.type not in capabilities(db,r.id):fail(db,active,r,'Capability disabled before admission');continue
                if r.battery is None or r.battery<15:fail(db,active,r,'Insufficient simulated battery');continue
                floor=db.get(Floor,r.floor_id)
                if (active.map_id,active.map_revision)!=(floor.map_id,floor.map_revision):fail(db,active,r,'Map changed before admission');continue
                points=[[r.x,r.y]]
                try:
                    for cp in active.checkpoint_ids:
                        checkpoint=db.get(Checkpoint,cp)
                        if not checkpoint or not checkpoint.active or checkpoint.access_scope!='shared' or checkpoint.x is None or checkpoint.y is None or checkpoint.floor_id!=r.floor_id:raise ValueError('Checkpoint unavailable')
                        points+=route_between(tuple(points[-1]),cp)[1:]
                except ValueError as exc:fail(db,active,r,str(exc));continue
                if len(points)==1:points.append(points[0][:])
                active.route=points;active.progress=0;active.status='RUNNING';active.started_at=now()
                r.status='inspecting' if active.type in ['inspection','reinspection'] else 'cleaning';r.charging=False
                mission_event(db,active,'started','Virtual route admitted on the walkable waypoint graph')
            else:
                r.charging=None not in (r.x,r.y) and math.dist((r.x,r.y),(4,11))<.1
                if r.charging:r.battery=min(100,(r.battery or 0)+.015*dt)
                continue
        if config.scenario in ['blocked','failure']:
            fail(db,active,r,'Simulated blocked route' if config.scenario=='blocked' else 'Simulated navigation failure');continue
        length=sum(math.dist(a,b) for a,b in zip(active.route,active.route[1:]))
        active.progress=min(1,active.progress+dt*config.speed/max(length,.01))
        x,y,yaw=sample_route(active.route,length*active.progress)
        if not walkable(x,y):fail(db,active,r,'Simulation route left walkable space');continue
        r.x=x;r.y=y;r.yaw=yaw;r.battery=max(0,(r.battery or 0)-dt*.04)
        for cp_id in active.checkpoint_ids:
            cp=db.get(Checkpoint,cp_id)
            if math.dist((x,y),(cp.x,cp.y))<.6 and not db.scalar(select(MissionEvent.id).where(MissionEvent.mission_id==active.id,MissionEvent.kind=='checkpoint_arrival',MissionEvent.message==cp_id)):
                mission_event(db,active,'checkpoint_arrival',cp_id)
        if active.progress>=1:
            active.status='COMPLETED';active.completed_at=now();r.status='available'
            mission_event(db,active,'completed','Virtual mission completed; physical movement has not occurred')
            db.flush()
            if active.type in ['inspection','reinspection']:
                for cp_id in active.checkpoint_ids:
                    cp=db.get(Checkpoint,cp_id)
                    # Fixtures belong to the demo producer, never the ingestion service.
                    ev=None if config.scenario=='camera_unavailable' else simulated_evidence(db,r.property_id,config.obstacle_present)
                    t=db.get(Ticket,active.ticket_id) if active.ticket_id else None
                    category=t.category if t and t.category in ['corridor_obstruction','garbage','plastic_bottle','cardboard_box','suspected_wall_crack','suspected_water_accumulation','suspected_moisture_damage','floor_damage'] else 'corridor_obstruction'
                    e=InspectionEvent(event_id=uid('demo-'),robot_id=r.id,mission_id=active.id,inspection_session_id=active.id,timestamp=now(),property_id=r.property_id,map_id=active.map_id,map_revision=active.map_revision,checkpoint_id=cp_id,detection_category=category,object_class='cardboard box' if category=='corridor_obstruction' else category,present=config.obstacle_present if ev else None,confidence=.45 if config.scenario=='uncertain' else .96 if ev else None,evidence_reference=ev.id if ev else None,robot_pose={'x':cp.x,'y':cp.y,'yaw':cp.yaw},object_coordinates={'x':cp.x+.7,'y':cp.y+.4} if config.obstacle_present else None,distance_m=None,camera_orientation='FORWARD',model_version='simulation-fixture-v1 (no model)',calibration_status='verified',calibration_id='virtual-camera-v1',visibility_quality='good' if ev else 'unknown',viewpoint_match=config.scenario!='viewpoint_mismatch',data_source='simulated',simulation=True)
                    ingest(db,e)
            else:
                for cp in active.checkpoint_ids:db.add(CleaningRecord(property_id=r.property_id,mission_id=active.id,checkpoint_id=cp,status='visited_simulated',source='simulated'))
                mission_event(db,active,'coverage','Checkpoint visit recorded; physical cleaning and area coverage unverified')
        # Bounded persisted history (one sample per second, only while moving).
        if int(datetime.fromisoformat(now()).timestamp()*5)%5==0:
            db.add(Telemetry(property_id=r.property_id,robot_id=r.id,payload=robot_dump(db,r)))
            old=list(db.scalars(select(Telemetry.id).where(Telemetry.robot_id==r.id).order_by(Telemetry.created_at.desc()).offset(1000)))
            if old:db.execute(delete(Telemetry).where(Telemetry.id.in_(old)))
    # Schedules create intents once per local day. Every run still needs manager approval.
    for schedule in db.scalars(select(CleaningSchedule).where(CleaningSchedule.enabled==True)):
        property_record=db.get(Property,schedule.property_id)
        settings=property_record.settings or {}
        try:zone_info=ZoneInfo(settings.get('time_zone',settings.get('timezone','Asia/Kolkata')))
        except (ZoneInfoNotFoundError,ValueError):zone_info=ZoneInfo('Asia/Kolkata')
        local=datetime.fromisoformat(now()).astimezone(zone_info)
        if schedule.last_queued_date==local.date().isoformat() or local.strftime('%H:%M')<schedule.time_of_day:continue
        zone=db.get(Zone,schedule.zone_id);r=db.scalar(select(Robot).where(Robot.property_id==schedule.property_id,Robot.floor_id==zone.floor_id))
        cps=list(db.scalars(select(Checkpoint.id).where(Checkpoint.floor_id==zone.floor_id,Checkpoint.active==True,Checkpoint.access_scope=='shared')))
        if not r or not cps or 'cleaning' not in capabilities(db,r.id):continue
        floor=db.get(Floor,r.floor_id)
        m=Mission(id=uid('MS-'),property_id=r.property_id,robot_id=r.id,type='cleaning',status='PENDING_APPROVAL',priority='low',checkpoint_ids=cps,map_id=floor.map_id,map_revision=floor.map_revision,source='simulated')
        db.add(m);db.flush();mission_event(db,m,'scheduled',schedule.name+' · manager approval required')
        schedule.last_queued_date=local.date().isoformat()

async def run_simulator():
    while True:
        try:
            with SessionLocal() as db:
                tick(db);db.commit()
        except asyncio.CancelledError:raise
        except Exception:log.exception('Simulator tick failed; transaction rolled back')
        await asyncio.sleep(.2)
