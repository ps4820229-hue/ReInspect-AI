"""Administrator workspace: scoped offline configuration, never physical execution."""
import csv, io, math
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, Response
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field, StrictInt, ValidationError, field_validator
from sqlalchemy import select, func, update
from sqlalchemy.exc import IntegrityError
from .db import get_db, now, uid, RUNTIME
from .models import Property, Building, Floor, Robot, Mission, Ticket, Membership, User, Checkpoint, ManagementRecord, AuditLog, Zone
from .admin_models import AdminMapVersion, AdminWorkflow, AdminSetting, MappingSession
from .map_storage import persist as persist_map, export_pair, archive_bytes
from .mapping import import_pair, cell_center, MapFormatError, MAX_IMAGE_BYTES, MAX_METADATA_BYTES
from .security import admin, properties, scope, record
from .services import audit, dump

router = APIRouter(prefix='/api/v1/admin', tags=['Administrator'])
EXECUTION = {'physical_dispatch_enabled': False, 'physical_execution_enabled': False, 'allow_live_connection': False,
             'reason': 'Physical operation is disabled. Configuration and publication update application records only.'}

class Input(BaseModel): model_config = ConfigDict(extra='forbid', allow_inf_nan=False)
class Revision(Input): revision: int = Field(ge=1, strict=True)
class MapPoint(Input):
    id: str | None = Field(default=None, max_length=100)
    name: str = Field(min_length=2, max_length=100)
    col: int = Field(ge=0, strict=True)
    row: int = Field(ge=0, strict=True)
    yaw: float = Field(ge=-math.pi, le=math.pi, strict=True)
    type: Literal['checkpoint', 'station'] = 'checkpoint'
    @field_validator('name')
    @classmethod
    def clean_name(cls, value):
        value = value.strip()
        if len(value) < 2: raise ValueError('Enter a point name')
        return value
class MapUpdate(Revision):
    name: str = Field(min_length=2, max_length=160)
    description: str = Field(default='', max_length=4000)
    points: list[MapPoint] = Field(max_length=500)
    restricted_zones:list['MapZone']|None=Field(default=None,max_length=100)

class GridVertex(Input):
    col:int=Field(ge=0,strict=True)
    row:int=Field(ge=0,strict=True)
class MapZone(Input):
    id:str|None=Field(default=None,max_length=100)
    name:str=Field(min_length=2,max_length=100)
    vertices:list[GridVertex]=Field(min_length=3,max_length=100)

MapUpdate.model_rebuild()

def inside_polygon(point,polygon):
    x,y=point;inside=False
    for i,a in enumerate(polygon):
        b=polygon[(i+1)%len(polygon)]
        cross=(x-a[0])*(b[1]-a[1])-(y-a[1])*(b[0]-a[0])
        if abs(cross)<1e-9 and min(a[0],b[0])<=x<=max(a[0],b[0]) and min(a[1],b[1])<=y<=max(a[1],b[1]):return True
        if (a[1]>y)!=(b[1]>y) and x<(b[0]-a[0])*(y-a[1])/(b[1]-a[1])+a[0]:inside=not inside
    return inside

def validate_zones(m,zones):
    existing={z['id'] for z in m.geometry.get('restricted_zones',[])};result=[];ids=set();names=set()
    def crosses(a,b,c,d):
        def orientation(p,q,r):return (q[0]-p[0])*(r[1]-p[1])-(q[1]-p[1])*(r[0]-p[0])
        def between(p,q,r):return min(p[0],q[0])<=r[0]<=max(p[0],q[0]) and min(p[1],q[1])<=r[1]<=max(p[1],q[1])
        o1,o2,o3,o4=orientation(a,b,c),orientation(a,b,d),orientation(c,d,a),orientation(c,d,b)
        return (o1*o2<0 and o3*o4<0) or any(o==0 and between(p,q,r) for o,p,q,r in [(o1,a,b,c),(o2,a,b,d),(o3,c,d,a),(o4,c,d,b)])
    for z in zones:
        zid=z.id or uid('zone-');name=z.name.strip()
        if z.id and z.id not in existing:raise HTTPException(422,'Unknown restricted-zone identity')
        if len(name)<2 or zid in ids or name.casefold() in names:raise HTTPException(422,'Restricted-zone names and identities must be unique')
        vertices=[(v.col,v.row) for v in z.vertices];world=[]
        if len(set(vertices))!=len(vertices):raise HTTPException(422,'Restricted-zone vertices must be distinct')
        for col,row in vertices:
            try:x,y=cell_center(m.geometry,col,row)
            except MapFormatError as exc:raise HTTPException(422,str(exc)) from exc
            if m.geometry['cells'][row*m.geometry['width']+col]!=0:raise HTTPException(422,'Restricted-zone vertices must use known free cells')
            world.append({'x':x,'y':y})
        if sum(vertices[i][0]*vertices[(i+1)%len(vertices)][1]-vertices[(i+1)%len(vertices)][0]*vertices[i][1] for i in range(len(vertices)))==0:raise HTTPException(422,'Restricted-zone polygon must have a nonzero area')
        for i in range(len(vertices)):
            for j in range(i+1,len(vertices)):
                if j==i+1 or (i==0 and j==len(vertices)-1):continue
                if crosses(vertices[i],vertices[(i+1)%len(vertices)],vertices[j],vertices[(j+1)%len(vertices)]):raise HTTPException(422,'Restricted-zone polygon must not intersect itself')
        result.append({'id':zid,'name':name,'kind':'restricted','vertices':[v.model_dump() for v in z.vertices],'polygon':world,'floor_id':m.floor_id})
        ids.add(zid);names.add(name.casefold())
    return result

def map_view(m, detail=True):
    geometry = {k: v for k,v in m.geometry.items() if k not in ('base_map_id', 'base_map_revision') and (detail or k!='cells')}
    return {'id':m.id, 'property_id':m.property_id, 'floor_id':m.floor_id, 'name':m.name, 'status':m.status,
            'revision':m.revision, 'map_id':m.map_id, 'map_revision':m.map_revision,
            'description':m.description,'source_version_id':m.source_version_id,'storage_destination':'Managed map storage',
            'archived_from':m.archived_from, **geometry,
            'points':m.points, 'created_at':m.created_at, 'published_at':m.published_at,
            'image_url':f'/api/v1/admin/maps/{m.id}/image', **EXECUTION}

def exact_revision(obj, revision):
    if obj.revision != revision: raise HTTPException(409, 'This record changed. Reload before saving.')

def draft(m):
    if m.status != 'draft': raise HTTPException(409, 'Published maps are immutable. Create a new draft revision.')

def store_map(m):
    try: persist_map(m)
    except OSError as exc: raise HTTPException(503,'Map storage is unavailable. No map changes were saved; retry after storage recovery.') from exc

class MapMetadata(Revision):
    name:str=Field(min_length=2,max_length=160)
    description:str=Field(default='',max_length=4000)

@router.put('/maps/{id}/metadata')
def rename_map(id:str,data:MapMetadata,user=Depends(admin),db=Depends(get_db)):
    m=record(db,AdminMapVersion,id,user);exact_revision(m,data.revision)
    if len(data.name.strip())<2:raise HTTPException(422,'Enter a map name')
    m.name=data.name.strip();m.description=data.description.strip();m.revision+=1;db.flush();store_map(m)
    audit(db,m.property_id,user.id,'admin.map.metadata_updated',m.id);return map_view(m)

@router.get('/maps/{id}/export/{format}')
def export_map(id:str,format:Literal['zip','pgm','yaml'],user=Depends(admin),db=Depends(get_db)):
    m=record(db,AdminMapVersion,id,user)
    pgm,yaml=export_pair(m)
    data={'zip':archive_bytes(m),'pgm':pgm,'yaml':yaml}[format]
    media={'zip':'application/zip','pgm':'image/x-portable-graymap','yaml':'application/yaml'}[format]
    filename={'zip':f'map-{m.map_revision}.zip','pgm':'occupancy.pgm','yaml':'metadata.yaml'}[format]
    return Response(data,media_type=media,headers={'Content-Disposition':f'attachment; filename="{filename}"','Cache-Control':'private,no-store'})

@router.post('/maps/{id}/archive')
def archive_map(id:str,data:Revision,user=Depends(admin),db=Depends(get_db)):
    m=record(db,AdminMapVersion,id,user);exact_revision(m,data.revision);f=record(db,Floor,m.floor_id,user)
    if m.status=='archived':raise HTTPException(409,'Map is already archived')
    if f.map_id==m.map_id and f.map_revision==m.map_revision:raise HTTPException(409,'The active floor revision cannot be archived. Publish another revision first.')
    if db.scalar(select(MappingSession.id).where(MappingSession.map_version_id==m.id,MappingSession.status=='prepared')):raise HTTPException(409,'Discard the prepared mapping session before archiving its map')
    m.archived_from=m.status;m.status='archived';m.revision+=1;db.flush();store_map(m)
    audit(db,m.property_id,user.id,'admin.map.archived',m.id);return map_view(m)

@router.get('/workspace')
def workspace(property_id:str|None=None,user=Depends(admin), db=Depends(get_db)):
    assigned = properties(db,user)
    if property_id: scope(db,user,property_id)
    ids = [property_id] if property_id else assigned
    def rows(model): return list(db.scalars(select(model).where(model.property_id.in_(ids))))
    members=rows(Membership); users={u.id:u for u in db.scalars(select(User).where(User.id.in_([m.user_id for m in members])))}
    people=[{'id':u.id,'name':u.name,'username':u.username,'role':u.role,'active':u.active,
             'property_ids':sorted({m.property_id for m in members if m.user_id==u.id})} for u in users.values()]
    floors=rows(Floor); robots=rows(Robot); missions=rows(Mission); tickets=rows(Ticket)
    return {'properties':[{'id':p.id,'name':p.name} for p in db.scalars(select(Property).where(Property.id.in_(assigned)))],
            'buildings':[dump(b) for b in rows(Building)],'floors':[dump(f) for f in floors],
            'robots':[{**dump(r),'execution':EXECUTION} for r in robots], 'missions':[dump(m) for m in missions],
            'memberships':people,'users':people,
            'counts':{'properties':len(ids),'floors':len(floors),'robots':len(robots),'missions':len(missions),
                      'work_orders':len(tickets),'users':len(people),'maps':db.scalar(select(func.count()).select_from(AdminMapVersion).where(AdminMapVersion.property_id.in_(ids))),
                      'published_maps':db.scalar(select(func.count()).select_from(AdminMapVersion).where(AdminMapVersion.property_id.in_(ids),AdminMapVersion.status=='published')),
                      'workflows':db.scalar(select(func.count()).select_from(AdminWorkflow).where(AdminWorkflow.property_id.in_(ids)))},
            'execution':EXECUTION, 'physical_dispatch_enabled':False}

@router.get('/maps')
def maps(user=Depends(admin), db=Depends(get_db)):
    return [map_view(m,False) for m in db.scalars(select(AdminMapVersion).where(AdminMapVersion.property_id.in_(properties(db,user))).order_by(AdminMapVersion.created_at.desc()))]

@router.post('/maps/import',status_code=201)
def import_map(property_id:str=Form(...),floor_id:str=Form(...),name:str=Form(...),description:str=Form(''),image:UploadFile=File(...),yaml_file:UploadFile=File(...),user=Depends(admin),db=Depends(get_db)):
    scope(db,user,property_id); floor=record(db,Floor,floor_id,user)
    if floor.property_id!=property_id: raise HTTPException(422,'Floor and property do not match')
    if not 2 <= len(name.strip()) <= 160: raise HTTPException(422,'Map name must have 2–160 characters')
    if len(description)>4000: raise HTTPException(422,'Description exceeds 4000 characters')
    if not (yaml_file.filename or '').lower().endswith(('.yaml','.yml')): raise HTTPException(422,'Provide YAML metadata')
    raw=image.file.read(MAX_IMAGE_BYTES+1); metadata=yaml_file.file.read(MAX_METADATA_BYTES+1)
    if len(raw)>MAX_IMAGE_BYTES or len(metadata)>MAX_METADATA_BYTES: raise HTTPException(413,'Map exceeds the 8 MB PGM / 16 KB YAML limit')
    try: geometry,png=import_pair(raw,metadata,image.filename or '')
    except MapFormatError as exc: raise HTTPException(422,str(exc)) from exc
    geometry.update(base_map_id=floor.map_id,base_map_revision=floor.map_revision)
    folder=RUNTIME/'maps';folder.mkdir(exist_ok=True);filename=uid('admin-map-')+'.png'; (folder/filename).write_bytes(png)
    m=AdminMapVersion(property_id=property_id,floor_id=floor_id,map_id=floor.map_id,map_revision=uid('rev-'),name=name.strip(),description=description.strip(),geometry=geometry,points=[],image_filename=filename,created_by=user.id)
    db.add(m);db.flush();store_map(m);audit(db,property_id,user.id,'admin.map.imported',m.id,{'floor_id':floor_id,'width':geometry['width'],'height':geometry['height']})
    return map_view(m)

@router.get('/maps/{id}')
def get_map(id:str,user=Depends(admin),db=Depends(get_db)): return map_view(record(db,AdminMapVersion,id,user))

@router.get('/maps/{id}/image')
def image_map(id:str,user=Depends(admin),db=Depends(get_db)):
    m=record(db,AdminMapVersion,id,user); path=RUNTIME/'maps'/Path(m.image_filename).name
    if not path.is_file(): raise HTTPException(404,'Map image is unavailable')
    return FileResponse(path,media_type='image/png',headers={'Cache-Control':'private,no-store'})

@router.put('/maps/{id}')
def update_map(id:str,data:MapUpdate,user=Depends(admin),db=Depends(get_db)):
    m=record(db,AdminMapVersion,id,user);draft(m);exact_revision(m,data.revision)
    zones=validate_zones(m,data.restricted_zones) if data.restricted_zones is not None else m.geometry.get('restricted_zones',[])
    points=[];seen=set();names=set();cells=set();existing={p['id'] for p in m.points}
    for point in data.points:
        pid=point.id or uid('point-')
        if point.id and point.id not in existing: raise HTTPException(422,'Unknown point identity; omit id for a new point')
        if pid in seen or point.name.casefold() in names or (point.col,point.row) in cells: raise HTTPException(422,'Point identities, names and cells must be unique')
        try: x,y=cell_center(m.geometry,point.col,point.row)
        except MapFormatError as exc: raise HTTPException(422,str(exc)) from exc
        if m.geometry['cells'][point.row*m.geometry['width']+point.col]!=0: raise HTTPException(422,'Choose a known free cell; walls and unknown cells are unavailable')
        if any(inside_polygon((point.col,point.row),[(v['col'],v['row']) for v in z['vertices']]) for z in zones):raise HTTPException(422,'Stations and checkpoints cannot be placed inside a restricted zone')
        points.append({**point.model_dump(),'id':pid,'x':x,'y':y});seen.add(pid);names.add(point.name.casefold());cells.add((point.col,point.row))
    # Typed waypoint geometry has one owner; an older generic editor must not
    # silently erase or relocate a newer annotation. Use its versioned editor.
    by_id={p['id']:p for p in points}
    for a in m.geometry.get('annotations',[]):
        if a.get('point_id'):
            p=by_id.get(a['point_id'])
            if not p or any(p[k]!=a[k] for k in ('name','col','row','yaw')):
                raise HTTPException(409,'Typed waypoint changed. Reload and edit it in map annotations.')
    typed_forbidden=[a for a in m.geometry.get('annotations',[]) if a['kind'] in ('restricted','no_entry')]
    for p in points:
        if any(inside_polygon((p['col'],p['row']),[(v['col'],v['row']) for v in a['vertices']]) for a in typed_forbidden):
            raise HTTPException(422,'Stations and checkpoints cannot be placed inside a configured restricted or no-entry area')
    m.name=data.name.strip()
    if len(m.name)<2: raise HTTPException(422,'Enter a map name')
    m.points=points;m.description=data.description.strip();m.geometry={**m.geometry,'restricted_zones':zones}
    # Force a version increment even for an unchanged form, preserving optimistic semantics.
    m.revision+=1;db.flush();store_map(m);audit(db,m.property_id,user.id,'admin.map.draft_saved',m.id,{'point_count':len(points),'revision':m.revision})
    return map_view(m)

@router.post('/maps/{id}/restore',status_code=201)
@router.post('/maps/{id}/clone',status_code=201)
def clone_map(id:str,data:Revision,user=Depends(admin),db=Depends(get_db)):
    old=record(db,AdminMapVersion,id,user);exact_revision(old,data.revision); floor=record(db,Floor,old.floor_id,user)
    geometry={**old.geometry,'base_map_id':floor.map_id,'base_map_revision':floor.map_revision}
    geometry['restricted_zones']=[{**{k:v for k,v in z.items() if k!='zone_id'},'id':uid('zone-')} for z in old.geometry.get('restricted_zones',[])]
    points=[{k:v for k,v in p.items() if k!='checkpoint_id'} for p in old.points]
    point_ids={}
    for p in points:
        old_id=p['id'];p['id']=uid('point-');point_ids[old_id]=p['id']
    geometry['annotations']=[{**a,'map_revision':None,'point_id':point_ids.get(a.get('point_id'))} if a.get('point_id') else dict(a) for a in old.geometry.get('annotations',[])]
    m=AdminMapVersion(property_id=old.property_id,floor_id=old.floor_id,map_id=floor.map_id,map_revision=uid('rev-'),name=old.name,description=old.description,source_version_id=old.id,geometry=geometry,points=points,image_filename=old.image_filename,created_by=user.id)
    db.add(m);db.flush()
    m.geometry={**m.geometry,'annotations':[{**a,'map_version_id':m.id,'map_revision':m.map_revision} for a in m.geometry.get('annotations',[])]}
    db.flush();store_map(m);audit(db,m.property_id,user.id,'admin.map.cloned',m.id,{'from_version':old.id});return map_view(m)

@router.post('/maps/{id}/publish')
def publish_map(id:str,data:Revision,user=Depends(admin),db=Depends(get_db)):
    m=record(db,AdminMapVersion,id,user);draft(m);exact_revision(m,data.revision);floor=record(db,Floor,m.floor_id,user)
    if floor.property_id!=m.property_id: raise HTTPException(422,'Map floor and property do not match')
    if not m.points: raise HTTPException(422,'Save at least one checkpoint or station before publication')
    if db.scalar(select(Mission.id).where(Mission.map_id==floor.map_id,Mission.status.in_(['QUEUED','RUNNING']))):
        raise HTTPException(409,'Finish or cancel queued or running mission requests on this floor before publication. Historical and pending requests are preserved.')
    # Compare-and-swap the current floor version; two drafts cannot silently overwrite each other.
    updated=db.execute(update(Floor).where(Floor.id==m.floor_id,Floor.property_id==m.property_id,
        Floor.map_id==m.geometry['base_map_id'],Floor.map_revision==m.geometry['base_map_revision']).values(map_id=m.map_id,map_revision=m.map_revision))
    if updated.rowcount!=1: raise HTTPException(409,'The published floor changed. Clone the current map into a new draft.')
    # Existing inventory poses have no map revision column. Clear only these unbound
    # cached coordinates rather than relabel an old pose as this new map revision.
    # Immutable telemetry readings remain available as historical evidence.
    db.execute(update(Robot).where(Robot.floor_id==m.floor_id,Robot.property_id==m.property_id).values(x=None,y=None,yaw=None))
    for cp in db.scalars(select(Checkpoint).where(Checkpoint.floor_id==m.floor_id,Checkpoint.property_id==m.property_id,Checkpoint.access_scope=='shared')):
        cp.active=False  # Coordinates and historical references remain immutable.
    points=[];published_point_ids={}
    for point in m.points:
        cp=Checkpoint(id=uid('cp-'),property_id=m.property_id,floor_id=m.floor_id,name=point['name'],x=point['x'],y=point['y'],yaw=point['yaw'],active=True,access_scope='shared')
        db.add(cp);points.append({**point,'id':cp.id,'checkpoint_id':cp.id});published_point_ids[point['id']]=cp.id
    m.points=points;m.status='published';m.published_by=user.id;m.published_at=now()
    zones=[]
    for zone in m.geometry.get('restricted_zones',[]):
        z=Zone(id=uid('zone-'),property_id=m.property_id,floor_id=m.floor_id,name=zone['name'],kind='restricted',polygon=zone['polygon']);db.add(z)
        db.add(ManagementRecord(property_id=m.property_id,kind='map_zone',subject_id=z.id,payload={'admin_version_id':m.id,'map_id':m.map_id,'map_revision':m.map_revision,'floor_id':m.floor_id}))
        zones.append({**zone,'id':z.id,'zone_id':z.id})
    m.geometry={**m.geometry,'restricted_zones':zones,'annotations':[{**a,'point_id':published_point_ids.get(a.get('point_id'))} if a.get('point_id') else a for a in m.geometry.get('annotations',[])]}
    payload={k:v for k,v in m.geometry.items() if k not in ('cells','base_map_id','base_map_revision')}
    payload.update(filename=m.image_filename,map_id=m.map_id,map_revision=m.map_revision,source='admin_publication',admin_version_id=m.id,original_filename='Administrator published floor',image_url=f'/api/v1/manager/floors/{m.floor_id}/map/image')
    r=db.scalar(select(ManagementRecord).where(ManagementRecord.property_id==m.property_id,ManagementRecord.kind=='map',ManagementRecord.subject_id==m.floor_id))
    if not r:r=ManagementRecord(property_id=m.property_id,kind='map',subject_id=m.floor_id);db.add(r)
    r.payload=payload;r.updated_at=now();db.flush();store_map(m)
    from .worker_services import notify_managers
    notify_managers(db,m.property_id,'Floor map published',f'A new map revision for {floor.name} is available in the shared property map. Existing workflow requests require their own revision validation.',None,'map-published:'+m.map_revision)
    audit(db,m.property_id,user.id,'admin.map.published',m.id,{'floor_id':m.floor_id,'map_id':m.map_id,'map_revision':m.map_revision,'point_ids':[p['id'] for p in points],'physical_dispatch_enabled':False})
    return map_view(m)

class WorkflowInput(Input):
    property_id:str
    floor_id:str
    name:str=Field(min_length=2,max_length=160)
    map_id:str=Field(min_length=1,max_length=100)
    map_revision:str=Field(min_length=1,max_length=40)
    checkpoint_ids:list[str]=Field(min_length=1,max_length=100)
    kind:Literal['inspection','cleaning','material_delivery']
class WorkflowUpdate(WorkflowInput,Revision): pass

def workflow_view(w): return {**dump(w),'physical_dispatch_enabled':False,'valid':w.status=='validated'}

def workflow_errors(db,w):
    f=db.get(Floor,w.floor_id); errors=[]
    if not f or f.property_id!=w.property_id: return ['Floor and property do not match']
    m=db.scalar(select(AdminMapVersion).where(AdminMapVersion.property_id==w.property_id,AdminMapVersion.floor_id==w.floor_id,AdminMapVersion.map_id==w.map_id,AdminMapVersion.map_revision==w.map_revision,AdminMapVersion.status=='published'))
    if not m or f.map_id!=w.map_id or f.map_revision!=w.map_revision: errors.append('Use the current published floor map revision')
    allowed={p['checkpoint_id'] for p in m.points} if m else set()
    if len(set(w.checkpoint_ids))!=len(w.checkpoint_ids): errors.append('A checkpoint occurs more than once')
    for pid in w.checkpoint_ids:
        cp=db.get(Checkpoint,pid)
        if pid not in allowed or not cp or not cp.active or cp.access_scope!='shared' or cp.floor_id!=w.floor_id or cp.property_id!=w.property_id: errors.append('Checkpoint is not active on this published floor: '+pid)
    return errors

@router.get('/workflows')
def workflows(user=Depends(admin),db=Depends(get_db)):
    result=[]
    for w in db.scalars(select(AdminWorkflow).where(AdminWorkflow.property_id.in_(properties(db,user))).order_by(AdminWorkflow.created_at.desc())):
        errors=workflow_errors(db,w)
        result.append({**workflow_view(w),'valid':not errors and w.status=='validated','errors':errors if errors else w.errors})
    return result

@router.post('/workflows',status_code=201)
def create_workflow(data:WorkflowInput,user=Depends(admin),db=Depends(get_db)):
    scope(db,user,data.property_id);f=record(db,Floor,data.floor_id,user)
    if f.property_id!=data.property_id:raise HTTPException(422,'Floor and property do not match')
    w=AdminWorkflow(**data.model_dump(),created_by=user.id);db.add(w);db.flush();audit(db,w.property_id,user.id,'admin.workflow.created',w.id);return workflow_view(w)

@router.put('/workflows/{id}')
def edit_workflow(id:str,data:WorkflowUpdate,user=Depends(admin),db=Depends(get_db)):
    w=record(db,AdminWorkflow,id,user);exact_revision(w,data.revision)
    if data.property_id!=w.property_id:raise HTTPException(422,'Workflow property cannot change')
    f=record(db,Floor,data.floor_id,user)
    if f.property_id!=w.property_id:raise HTTPException(422,'Floor and property do not match')
    for k,v in data.model_dump(exclude={'revision'}).items():setattr(w,k,v)
    w.status='draft';w.validated_at=None;w.errors=[];w.revision+=1;db.flush();audit(db,w.property_id,user.id,'admin.workflow.updated',w.id);return workflow_view(w)

@router.post('/workflows/{id}/validate')
def validate_workflow(id:str,data:Revision,user=Depends(admin),db=Depends(get_db)):
    w=record(db,AdminWorkflow,id,user);exact_revision(w,data.revision);w.errors=workflow_errors(db,w);w.status='draft' if w.errors else 'validated';w.validated_at=now();w.revision+=1;db.flush()
    audit(db,w.property_id,user.id,'admin.workflow.validated',w.id,{'valid':not w.errors,'physical_dispatch_enabled':False});return workflow_view(w)

class ConnectionValues(Input):
    label:str=Field(default='',max_length=150)
    endpoint:str=Field(default='',max_length=300)
    @field_validator('endpoint')
    @classmethod
    def endpoint_url(cls,value):
        if value:
            p=urlsplit(value)
            if p.scheme not in ('http','https') or not p.hostname or p.username or p.password or p.query or p.fragment:raise ValueError('Use a plain HTTP(S) URL without credentials, query or fragment')
        return value
class WorkspaceValues(Input):
    display_name:str=Field(min_length=2,max_length=160)
    language:Literal['en','ta']='en'
    time_zone:str=Field(default='Asia/Kolkata',max_length=80)
    @field_validator('time_zone')
    @classmethod
    def time_zone_valid(cls,value):
        try:ZoneInfo(value)
        except (ZoneInfoNotFoundError,ValueError):raise ValueError('Use an IANA time zone')
        return value
class SecurityValues(Input):
    session_hours:int=Field(default=12,ge=1,le=24,strict=True)
    require_contact_verification:Literal[True]=True
class FleetValues(Input):
    default_priority:Literal['low','normal','high','urgent']='normal'
    battery_threshold:int=Field(default=20,ge=10,le=100,strict=True)
class RetentionValues(Input):
    audit_retention_days:int=Field(default=365,ge=30,le=3650,strict=True)
    evidence_retention_days:int=Field(default=90,ge=1,le=3650,strict=True)
SETTING_MODELS={'connection':ConnectionValues,'workspace':WorkspaceValues,'security':SecurityValues,'fleet_defaults':FleetValues,'log_retention':RetentionValues}
class SettingUpdate(Input):
    property_id:str
    revision:int=Field(ge=0,strict=True)
    values:dict

def setting_groups(db,p):
    stored={s.group:s for s in db.scalars(select(AdminSetting).where(AdminSetting.property_id==p.id))}
    defaults={'connection':{'label':'','endpoint':''},'workspace':{'display_name':p.name,'language':'en','time_zone':'Asia/Kolkata'},'security':{'session_hours':12,'require_contact_verification':True},'fleet_defaults':{'default_priority':'normal','battery_threshold':20},'log_retention':{'audit_retention_days':365,'evidence_retention_days':90}}
    return {group:{'revision':stored[group].revision if group in stored else 0,'values':stored[group].values if group in stored else values} for group,values in defaults.items()}

@router.get('/settings')
def settings(property_id:str,user=Depends(admin),db=Depends(get_db)):
    scope(db,user,property_id);p=db.get(Property,property_id)
    return {'property_id':p.id,'groups':setting_groups(db,p),'connection_enabled':False,**EXECUTION,
            'policy_status':'Saved configuration; connection, session duration and retention execution require deployment integration. No automatic deletion.'}

@router.put('/settings/{group}')
def save_setting(group:str,data:SettingUpdate,user=Depends(admin),db=Depends(get_db)):
    scope(db,user,data.property_id)
    if group not in SETTING_MODELS:raise HTTPException(404,'Settings group not found')
    try:values=SETTING_MODELS[group].model_validate(data.values).model_dump()
    except ValidationError as exc:raise HTTPException(422,[{'loc':list(e['loc']),'msg':e['msg']} for e in exc.errors()]) from exc
    s=db.scalar(select(AdminSetting).where(AdminSetting.property_id==data.property_id,AdminSetting.group==group))
    if s:exact_revision(s,data.revision);s.values=values;s.updated_at=now();s.revision+=1
    else:
        if data.revision!=0:raise HTTPException(409,'Settings changed. Reload before saving.')
        s=AdminSetting(property_id=data.property_id,group=group,values=values);db.add(s)
    db.flush();audit(db,s.property_id,user.id,'admin.settings.saved',s.id,{'group':group,'revision':s.revision})
    return {'property_id':s.property_id,'group':group,'revision':s.revision,'values':s.values,'connection_enabled':False,**EXECUTION}

@router.get('/reports/{format}')
def reports(format:str,property_id:str,user=Depends(admin),db=Depends(get_db)):
    scope(db,user,property_id)
    events=list(db.scalars(select(AuditLog).where(AuditLog.property_id==property_id).order_by(AuditLog.created_at.desc()).limit(1000)))
    rows=[{'timestamp':e.created_at,'action':e.action,'entity_id':e.entity_id} for e in events]
    if format=='json':return {'property_id':property_id,'rows':rows,'limit':1000,'physical_dispatch_enabled':False}
    if format!='csv':raise HTTPException(404,'Choose json or csv')
    out=io.StringIO();w=csv.DictWriter(out,fieldnames=['timestamp','action','entity_id']);w.writeheader()
    # Audit metadata contains no account contact or resident evidence. Neutralize spreadsheet formulas.
    for row in rows:w.writerow({k:("'"+v if str(v).startswith(('=','+','-','@','\t','\r')) else v) for k,v in row.items()})
    return Response(out.getvalue(),media_type='text/csv',headers={'Content-Disposition':'attachment; filename="reinspect-admin-audit.csv"'})

@router.get('/mapping/status')
def mapping_status(user=Depends(admin),db=Depends(get_db)):
    return {'schema_version':'1.0','source':'not_configured','connection':'disconnected','map':None,'scan':None,'pose':None,'robot_id':None,'footprint':None,
            'property_id':None,'floor_id':None,'map_id':None,'map_revision':None,'frame_alignment_proof':None,
            'freshness':{'map':'unknown','scan':'unknown','pose':'unknown'},'localization':'unknown',
            'capabilities':MAPPING_CAPABILITIES,'scan_frequency_hz':None,'odometry_health':'unknown','frame_alignment':'unknown',
            'required_ros_interfaces':{'scan':'sensor_msgs/msg/LaserScan','map':'nav_msgs/msg/OccupancyGrid','odom':'nav_msgs/msg/Odometry','tf':'tf2_msgs/msg/TFMessage','tf_static':'tf2_msgs/msg/TFMessage'},
            'ros_topic_names_verified':False,**EXECUTION}

class BuildingCreate(Input):
    property_id:str
    name:str=Field(min_length=2,max_length=160)
class FloorCreate(BuildingCreate):
    building_id:str

@router.post('/buildings',status_code=201)
def create_building(data:BuildingCreate,user=Depends(admin),db=Depends(get_db)):
    scope(db,user,data.property_id)
    if len(data.name.strip())<2:raise HTTPException(422,'Enter a building name')
    b=Building(property_id=data.property_id,name=data.name.strip());db.add(b);db.flush();audit(db,b.property_id,user.id,'admin.building.created',b.id);return dump(b)

@router.post('/floors',status_code=201)
def create_floor(data:FloorCreate,user=Depends(admin),db=Depends(get_db)):
    scope(db,user,data.property_id);b=record(db,Building,data.building_id,user)
    if b.property_id!=data.property_id:raise HTTPException(422,'Building and property do not match')
    if not 2<=len(data.name.strip())<=100:raise HTTPException(422,'Enter a floor name of 2–100 characters')
    f=Floor(property_id=data.property_id,building_id=b.id,name=data.name.strip(),map_id=uid('map-'),map_revision='1');db.add(f);db.flush();audit(db,f.property_id,user.id,'admin.floor.created',f.id);return dump(f)

# This deployment deliberately has no hardware-capable mapping transport.
# Capabilities are server declarations, never inferred from a configured URL.
MAPPING_CAPABILITIES={name:False for name in ('start','finish','resume','set_initial_pose','live_map','live_scan','live_pose','odometry','session_data')}

class MappingSessionCreate(Input):
    property_id:str
    floor_id:str
    robot_id:str|None=None
    map_version_id:str|None=None

def session_view(s):
    return {**dump(s),'adapter':'not_configured','mapping_started_at':None,'mapping_duration_seconds':None,'capabilities':MAPPING_CAPABILITIES,**EXECUTION}

@router.get('/mapping/sessions')
def mapping_sessions(user=Depends(admin),db=Depends(get_db)):
    return [session_view(s) for s in db.scalars(select(MappingSession).where(MappingSession.property_id.in_(properties(db,user))).order_by(MappingSession.created_at.desc()))]

@router.post('/mapping/sessions',status_code=201)
def prepare_mapping_session(data:MappingSessionCreate,user=Depends(admin),db=Depends(get_db)):
    scope(db,user,data.property_id);f=record(db,Floor,data.floor_id,user)
    if f.property_id!=data.property_id:raise HTTPException(422,'Floor and property do not match')
    if data.robot_id:
        r=record(db,Robot,data.robot_id,user)
        if r.property_id!=data.property_id or r.floor_id!=data.floor_id:raise HTTPException(422,'Robot must be registered on the selected floor')
    if data.map_version_id:
        m=record(db,AdminMapVersion,data.map_version_id,user)
        if m.floor_id!=f.id or m.property_id!=f.property_id or m.status=='archived':raise HTTPException(422,'Choose an available map on the selected floor')
    if db.scalar(select(MappingSession.id).where(MappingSession.floor_id==f.id,MappingSession.status=='prepared')):raise HTTPException(409,'This floor already has a prepared session. Load or discard it first.')
    s=MappingSession(**data.model_dump(),status='prepared',created_by=user.id);db.add(s)
    try:db.flush()
    except IntegrityError as exc:
        db.rollback();raise HTTPException(409,'A mapping session was prepared concurrently. Reload the floor session.') from exc
    audit(db,s.property_id,user.id,'admin.mapping.prepared',s.id,{'robot_id':s.robot_id,'floor_id':s.floor_id,'hardware_started':False});return session_view(s)

@router.post('/mapping/sessions/{id}/{action}')
def mapping_session_action(id:str,action:Literal['start','finish','resume','discard','set_initial_pose'],data:Revision,user=Depends(admin),db=Depends(get_db)):
    s=record(db,MappingSession,id,user);exact_revision(s,data.revision)
    if action!='discard':raise HTTPException(409,'The configured adapter does not support this operation. Physical mapping and pose commands remain disabled.')
    if s.status!='prepared':raise HTTPException(409,'Only a prepared session can be discarded')
    s.status='discarded';s.updated_at=now();s.revision+=1;db.flush()
    audit(db,s.property_id,user.id,'admin.mapping.discarded',s.id);return session_view(s)

# Additive administrator presentation endpoint; existing integration contracts
# and manager device-health authorization remain unchanged.
from .admin_diagnostics import router as diagnostics_router
router.include_router(diagnostics_router)
