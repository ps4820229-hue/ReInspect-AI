"""Additive, boot-bound camera correlation metadata. No media or device access."""
import asyncio
import time
from datetime import datetime
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import Field, StrictBool, model_validator
from sqlalchemy import update
from .camera_contracts import CameraInput, CameraFrame
from .camera_api import (viewer, integrator, get_db, owned, publisher_session,
    item, fresh, date, FRAME_TTL, now, policy)
from .models import ManagementRecord, Robot

router=APIRouter(prefix='/api/v2/camera',tags=['Camera metadata v2'])
HISTORY_LIMIT=90

class CameraCorrelatedFrame(CameraFrame):
    """The actual outgoing RTP timestamp, never input PTS or an inferred origin."""
    rtp_timestamp: int=Field(ge=0,le=4294967295,strict=True)
    clock_synchronized: StrictBool=Field(json_schema_extra={"const":True})
    publisher_sequence: int=Field(ge=0,le=9007199254740991,strict=True)
    @model_validator(mode="after")
    def qualified_clock(self):
        if not self.clock_synchronized:raise ValueError("UTC capture correlation requires a synchronized clock")
        return self

class CameraFrameBatch(CameraInput):
    schema_version: Literal['2.0']='2.0'
    publisher_instance_id: str=Field(min_length=1,max_length=100)
    frames: list[CameraCorrelatedFrame]=Field(min_length=1,max_length=30)
    @model_validator(mode='after')
    def unique(self):
        if len({f.publisher_sequence for f in self.frames})!=len(self.frames) or len({f.rtp_timestamp for f in self.frames})!=len(self.frames) or len({f.captured_at for f in self.frames})!=len(self.frames):
            raise ValueError('A batch must contain unique publisher sequences, capture timestamps and RTP timestamps')
        return self

class CameraMetadataEntry(CameraCorrelatedFrame):
    publisher_instance_id: str
    cursor: int=Field(ge=1)
    received_at: datetime

class CameraFrameHistory(CameraInput):
    schema_version: Literal['2.0']='2.0'
    status: Literal['active','closed']
    frames: list[CameraMetadataEntry]=Field(max_length=HISTORY_LIMIT)
    session_id: str|None=None
    publisher_instance_id: str|None=None
    cursor: int|None=Field(default=None,ge=0)
    poll_interval_ms: Literal[250]|None=None
    long_poll_max_wait_ms: Literal[750]|None=None
    max_age_ms: Literal[3000]|None=None
    retention_frames: Literal[90]|None=None
    reason: str|None=None

class CameraFrameReceipt(CameraInput):
    schema_version: Literal['2.0']='2.0'
    status: Literal['accepted']='accepted'
    session_id: str
    cursor: int=Field(ge=0)
    retention_frames: Literal[90]=90

def append_history(db,row,frames,instance):
    """CAS recomputes the bounded ring after every race, without reviving a stop."""
    for _ in range(3):
        before=row.payload
        if before.get('status')!='active':raise HTTPException(409,'Viewing session is closed')
        bound=before.get('metadata_publisher_instance_id')
        if bound and bound!=instance:raise HTTPException(409,'Publisher instance changed; start a new viewing session')
        history=[f for f in before.get('frame_history',[]) if fresh(f.get('captured_at'),FRAME_TTL)]
        highest=before.get('metadata_publisher_sequence',-1)
        cursor=before.get('metadata_cursor',0)
        for frame in frames:
            seq=frame.get('publisher_sequence')
            duplicate=next((f for f in history if f['frame_id']==frame['frame_id'] or date(f['captured_at'])==date(frame['captured_at']) or f['rtp_timestamp']==frame['rtp_timestamp'] or (seq is not None and f.get('publisher_sequence')==seq)),None)
            comparable={k:v for k,v in duplicate.items() if k not in ['cursor','received_at','publisher_instance_id']} if duplicate else None
            if duplicate:
                if comparable!=frame:raise HTTPException(409,'Conflicting frame identity, capture timestamp, RTP timestamp or sequence')
                continue
            if seq is not None and seq<highest-HISTORY_LIMIT:raise HTTPException(409,'Metadata sequence is outside the reorder window')
            if seq is not None:highest=max(highest,seq)
            cursor+=1
            history.append({**frame,'publisher_instance_id':instance,'cursor':cursor,'received_at':now()})
        history=history[-HISTORY_LIMIT:]
        latest=max(history,key=lambda f:date(f['captured_at'])) if history else before.get('frame')
        after={**before,'frame_history':history,'metadata_cursor':cursor,'metadata_publisher_instance_id':instance,'metadata_publisher_sequence':highest}
        if latest and (not before.get('frame') or date(latest['captured_at'])>=date(before['frame']['captured_at'])):
            after['frame']={k:v for k,v in latest.items() if k not in ['cursor','received_at','publisher_instance_id','publisher_sequence']}
        result=db.execute(update(ManagementRecord).where(ManagementRecord.id==row.id,ManagementRecord.payload==before).values(payload=after,updated_at=now()).execution_options(synchronize_session=False))
        db.expire(row)
        if result.rowcount==1:return cursor
    raise HTTPException(409,'Viewing session changed. Retry the request')

@router.post('/publisher/sessions/{session_id}/frames',response_model=CameraFrameReceipt)
def publisher_frames(session_id:str,data:CameraFrameBatch,user=Depends(integrator),db=Depends(get_db)):
    row,robot,p=publisher_session(db,session_id,user)
    if not row.payload.get('answer_sdp'):raise HTTPException(409,'A negotiated video session is required')
    pub=item(db,robot,'camera_publisher')
    if not pub or pub.payload.get('publisher_instance_id')!=data.publisher_instance_id:raise HTTPException(409,'Publisher boot does not match the active camera lease')
    for frame in data.frames:
        if not fresh(frame.captured_at,FRAME_TTL):raise HTTPException(422,'Capture timestamps must be current, timezone-aware and clock-synchronized')
    cursor=append_history(db,row,[f.model_dump(mode='json') for f in data.frames],data.publisher_instance_id)
    return {'schema_version':'2.0','status':'accepted','session_id':session_id,'cursor':cursor,'retention_frames':HISTORY_LIMIT}

@router.get('/sessions/{session_id}/frames',response_model=CameraFrameHistory,response_model_exclude_none=True)
async def metadata_history(session_id:str,response:Response,after:int=Query(default=0,ge=0,le=9007199254740991),wait_ms:int=Query(default=0,ge=0,le=750),user=Depends(viewer),db=Depends(get_db)):
    deadline=time.monotonic()+wait_ms/1000
    row=owned(db,session_id,user);response.headers['Cache-Control']='no-store'
    while wait_ms and row.payload.get('status')=='active' and row.payload.get('metadata_cursor',0)<=after and time.monotonic()<deadline:
        await asyncio.sleep(min(.025,max(0,deadline-time.monotonic())))
        db.expire_all()
        row=owned(db,session_id,user)
    if row.payload['status']!='active':return {'schema_version':'2.0','status':'closed','reason':row.payload.get('close_reason'),'frames':[]}
    robot=db.get(Robot,row.payload['robot_id']);pub=item(db,robot,'camera_publisher');instance=pub.payload.get('publisher_instance_id') if pub else None
    history=row.payload.get('frame_history',[])
    frames=[f for f in history if f.get('publisher_instance_id')==instance and f['cursor']>after and fresh(f.get('captured_at'),FRAME_TTL)]
    if not policy(db,robot).get('overlay_enabled'):frames=[{**f,'detections':[]} for f in frames]
    frames=[{**f,'latency_ms':f.get('latency_ms') if f.get('clock_synchronized') else None} for f in frames]
    return {'schema_version':'2.0','status':'active','session_id':session_id,'publisher_instance_id':instance,'cursor':row.payload.get('metadata_cursor',0),'poll_interval_ms':250,'long_poll_max_wait_ms':750,'max_age_ms':FRAME_TTL*1000,'retention_frames':HISTORY_LIMIT,'frames':frames}
