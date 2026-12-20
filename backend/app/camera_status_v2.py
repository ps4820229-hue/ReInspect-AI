"""Additive camera health/authorization projection; legacy API stays frozen."""
from fastapi import APIRouter,Depends
from .db import get_db
from .models import User
from .security import properties,record
from .models import Robot
from .camera_api import status as legacy_status,viewer,policy,own_grant,item,fresh,date,at,PUBLISHER_TTL,eligibility
from .device_telemetry import robot_device_health

router=APIRouter(prefix='/api/v2/camera',tags=['Camera health and viewing authorization'])

@router.get('/robots/{robot_id}/status')
def status(robot_id:str,user=Depends(viewer),db=Depends(get_db)):
    result=legacy_status(robot_id,user,db)
    robot=record(db,Robot,robot_id,user);p=policy(db,robot);g=own_grant(db,robot,user);pub=item(db,robot,'camera_publisher')
    reports=[r for r in robot_device_health(db,robot.id) if r.get('data_source')=='physical' and (not p.get('device_id') or r.get('device_id')==p['device_id'])]
    report=next((r for r in reports if r.get('connection')=='online'),reports[0] if reports else None)
    hardware=report.get('component_status',{}).get('camera','unknown') if report else 'unknown'
    hardware_at=report.get('received_at') if report else None
    publisher_user=db.get(User,p.get('publisher_user_id',''))
    if hardware in ('unknown','stale') and publisher_user and publisher_user.active and publisher_user.role=='integration' and robot.property_id in properties(db,publisher_user) and pub and pub.payload.get('publisher_user_id')==publisher_user.id and fresh(pub.payload.get('received_at'),PUBLISHER_TTL) and pub.payload.get('device_id')==p.get('device_id'):
        hardware='online' if pub.payload.get('camera_connected') else 'offline';hardware_at=pub.payload.get('received_at')
    permission=('not_granted' if not g else 'revoked' if not g.get('enabled') else 'expired' if not date(g.get('expires_at')) or date(g['expires_at'])<=at() else 'approved')
    online=result['connection_status']=='online';permission_reason=eligibility(db,robot,user)
    result['reason']=permission_reason or (None if online else 'Camera publisher unavailable — live viewing unavailable')
    return {**result,'schema_version':'2.0','hardware_status':hardware,'hardware_reported_at':hardware_at,'viewing_authorization':permission,'publisher_ready':online,
        'viewing_status':('Viewing permission expired' if permission=='expired' else 'Viewing permission revoked' if permission=='revoked' else 'Viewing permission required' if permission=='not_granted' else permission_reason or ('Ready for on-demand viewing' if online else 'Camera publisher unavailable'))}
