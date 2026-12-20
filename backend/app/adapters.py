"""Offline adapters: intentionally no socket, ROS or HTTP robot client imports."""
from datetime import datetime,timezone
from typing import Protocol
import json, math
from .geometry import world_to_pixel,pixel_to_world

class FleetAdapter(Protocol):
    def normalize(self,payload:dict)->dict: ...
    def dispatch(self,mission:dict): ...

class MockAdapter:
    def normalize(self,payload):return {**payload,'simulation':True,'data_source':'simulated'}
    def dispatch(self,mission):return {'admitted':True,'simulation':True,'mission_id':mission['id']}

class AcuNavOfflineAdapter:
    """Decode saved SSE envelopes only. The audit is not a runtime certification."""
    def __init__(self):
        self.connection='offline'
        self.last_timestamp=None
        self.capabilities=[]
    def dispatch(self,mission):
        raise PermissionError('Physical dispatch is disabled in this build')
    def connect(self,*args,**kwargs):
        raise PermissionError('Live robot connections are disabled in this build')
    def normalize(self,payload):
        if set(payload)<{'kind','msg'} or 'kind' not in payload or 'msg' not in payload:
            raise ValueError('Native saved SSE requires kind and msg, not ORBIT type/data')
        kind,msg=payload['kind'],payload['msg']
        if not isinstance(msg,dict):raise ValueError('Saved SSE msg must be an object')
        if kind=='connection_status':
            self.connection='online' if msg.get('state')=='connected' and msg.get('ros_verified') is True else 'offline'
        # Preserve native payload; absent telemetry stays null. Do not invent a battery topic.
        pose=msg.get('pose') if kind=='robot_pose' else None
        if pose is not None and (not isinstance(pose,dict) or not all(isinstance(pose.get(k),(int,float)) and math.isfinite(pose[k]) for k in ['x','y','yaw'])):
            raise ValueError('Invalid saved pose')
        timestamp=msg.get('timestamp')
        stale=True
        if timestamp:
            try:
                age=(datetime.now(timezone.utc)-datetime.fromisoformat(timestamp.replace('Z','+00:00'))).total_seconds()
                stale=not (-1<=age<=5)
            except (ValueError,TypeError):pass
        return {'kind':kind,'native_payload':msg,'pose':None if stale else pose,'battery_percent':None,'charging':None,'connection':'stale' if stale and self.connection=='online' else self.connection,'timestamp':timestamp,'data_source':'recorded','simulation':False,'capabilities':self.capabilities,'command_completion':False}

class RecordedReplayAdapter(AcuNavOfflineAdapter):
    def replay(self,path):
        with open(path) as f:
            for line in f:
                if line.strip():yield self.normalize(json.loads(line))

def create_adapter(mode):
    if mode=='simulation':return MockAdapter()
    if mode=='replay':return RecordedReplayAdapter()
    if mode=='acunav':return AcuNavOfflineAdapter()
    raise ValueError('Unknown adapter mode')
