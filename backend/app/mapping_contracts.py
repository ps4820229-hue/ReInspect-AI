"""Codex 1 read-only mapping envelopes. These schemas grant no device authority."""
import math
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, AwareDatetime, StrictFloat, field_validator, model_validator

class Strict(BaseModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False)
class MapGrid(Strict):
    width:int=Field(ge=1,le=8192,strict=True)
    height:int=Field(ge=1,le=8192,strict=True)
    resolution:float=Field(gt=0,le=100,strict=True)
    origin:tuple[StrictFloat,StrictFloat,StrictFloat]
    negate:Literal[0,1]
    occupied_thresh:float=Field(ge=0,le=1,strict=True)
    free_thresh:float=Field(ge=0,le=1,strict=True)
    cells:list[Literal[-1,0,100]]=Field(max_length=1_000_000)
    @field_validator('cells',mode='before')
    @classmethod
    def integer_cells(cls,value):
        if isinstance(value,list) and any(type(v) is not int for v in value):raise ValueError('Occupancy cells must be integer -1, 0 or 100')
        return value
    @field_validator('negate',mode='before')
    @classmethod
    def integer_negate(cls,value):
        if type(value) is not int:raise ValueError('Negate must be integer 0 or 1')
        return value
    @model_validator(mode='after')
    def size_and_thresholds(self):
        if self.width*self.height>1_000_000 or len(self.cells)!=self.width*self.height:raise ValueError('Cells must exactly match supported dimensions')
        if not self.free_thresh<self.occupied_thresh:raise ValueError('Free threshold must be below occupied threshold')
        return self
class ScanData(Strict):
    sensor_origin:tuple[StrictFloat,StrictFloat,StrictFloat]
    angle_min:float=Field(strict=True)
    angle_max:float=Field(strict=True)
    angle_increment:float=Field(gt=0,strict=True)
    range_min:float=Field(ge=0,strict=True)
    range_max:float=Field(gt=0,strict=True)
    ranges:list[StrictFloat|None]=Field(min_length=1,max_length=20000)
    @model_validator(mode='after')
    def range_and_angles(self):
        if not -math.pi<=self.sensor_origin[2]<=math.pi:raise ValueError('Sensor origin yaw must be radians in [-pi,pi]')
        if self.angle_max<self.angle_min or self.range_max<=self.range_min:raise ValueError('Invalid scan range or angle limits')
        if any(r is not None and not self.range_min<=r<=self.range_max for r in self.ranges):raise ValueError('Out-of-range or unavailable returns must be null')
        if abs((self.angle_max-self.angle_min)/self.angle_increment-(len(self.ranges)-1))>0.51:raise ValueError('Scan count must match angular sampling')
        return self
class PoseData(Strict):
    x:float=Field(strict=True)
    y:float=Field(strict=True)
    yaw:float=Field(ge=-math.pi,le=math.pi,strict=True)
    localization:Literal['localized','unlocalized','lost','unknown']
class Envelope(Strict):
    schema_version:Literal['1.0']='1.0'
    property_id:str=Field(min_length=1,max_length=100)
    floor_id:str=Field(min_length=1,max_length=100)
    map_id:str=Field(min_length=1,max_length=100)
    map_revision:str=Field(min_length=1,max_length=40)
    frame_id:Literal['map']='map'
    source:Literal['physical','recorded','unknown']='unknown'
    captured_at:AwareDatetime|None=None
    received_at:AwareDatetime|None=None
    freshness:Literal['fresh','stale','unknown']='unknown'
    age_seconds:float|None=Field(default=None,ge=0,strict=True)
    connected:bool|None=Field(default=None,strict=True)
    physical_dispatch_enabled:Literal[False]=False
    allow_live_connection:Literal[False]=False
    @model_validator(mode='after')
    def provenance(self):
        if self.source=='unknown' and (self.freshness!='unknown' or self.data is not None):raise ValueError('Unknown source cannot claim a measurement or freshness')
        if self.freshness!='unknown' and (not self.captured_at or not self.received_at or self.age_seconds is None or self.data is None):raise ValueError('Known freshness requires measurement timestamps and age')
        if self.captured_at and self.received_at and (self.captured_at-self.received_at).total_seconds()>5:raise ValueError('Capture cannot be later than receive time beyond clock tolerance')
        if self.freshness=='fresh' and (self.connected is not True or self.age_seconds is None or self.age_seconds>15):raise ValueError('A fresh stream requires a connected source and age at most 15 seconds')
        return self
class ReadOnlyMap(Envelope):
    kind:Literal['map']='map'
    data:MapGrid|None=None
class ReadOnlyScan(Envelope):
    kind:Literal['scan']='scan'
    data:ScanData|None=None
class ReadOnlyPose(Envelope):
    kind:Literal['pose']='pose'
    data:PoseData|None=None

class MappingFootprint(Strict):
    robot_id:str=Field(min_length=1,max_length=100)
    frame_id:Literal['base_link']='base_link'
    verified:Literal[True]
    vertices:list[tuple[StrictFloat,StrictFloat]]=Field(min_length=3,max_length=64)
    @field_validator('verified',mode='before')
    @classmethod
    def strict_verification(cls,value):
        if value is not True:raise ValueError('Verified must be boolean true')
        return value
    @field_validator('vertices')
    @classmethod
    def dimensions(cls,value):
        if any(abs(n)>20 for point in value for n in point):raise ValueError('Footprint dimensions exceed supported bounds')
        if len(set(value))!=len(value):raise ValueError('Footprint vertices must be distinct')
        if sum(value[i][0]*value[(i+1)%len(value)][1]-value[(i+1)%len(value)][0]*value[i][1] for i in range(len(value)))==0:raise ValueError('Footprint must have nonzero area')
        return value

class FrameAlignmentProof(Strict):
    evidence_id:str=Field(min_length=1,max_length=120)
    transform_captured_at:AwareDatetime
    map_frame:Literal['map']='map'
    odom_frame:str=Field(min_length=1,max_length=120)
    base_frame:Literal['base_link']='base_link'
    sensor_frame:str=Field(min_length=1,max_length=120)

class MappingSnapshot(Strict):
    schema_version:Literal['1.0']='1.0'
    source:Literal['not_configured','physical','recorded']='not_configured'
    connection:Literal['disconnected','connected']='disconnected'
    property_id:str|None=None
    floor_id:str|None=None
    map_id:str|None=None
    map_revision:str|None=None
    robot_id:str|None=None
    map:ReadOnlyMap|None=None
    scan:ReadOnlyScan|None=None
    pose:ReadOnlyPose|None=None
    footprint:MappingFootprint|None=None
    frame_alignment:Literal['unknown','verified','invalid']='unknown'
    frame_alignment_proof:FrameAlignmentProof|None=None
    scan_frequency_hz:float|None=Field(default=None,ge=0,le=1000,strict=True)
    odometry_health:Literal['unknown','healthy','degraded','unavailable']='unknown'
    localization:Literal['localized','unlocalized','lost','unknown']='unknown'
    freshness:dict[str,Literal['fresh','stale','unknown']]
    capabilities:dict[str,bool]
    required_ros_interfaces:dict[str,str]
    ros_topic_names_verified:bool=False
    physical_dispatch_enabled:Literal[False]=False
    physical_execution_enabled:Literal[False]=False
    allow_live_connection:Literal[False]=False
    reason:str
    @model_validator(mode='after')
    def bindings(self):
        if self.source=='not_configured' and (any(v is not None for v in (self.robot_id,self.map,self.scan,self.pose,self.footprint,self.frame_alignment_proof)) or self.frame_alignment!='unknown' or self.connection!='disconnected' or any(self.capabilities.values())):raise ValueError('An unconfigured provider cannot claim measurements or enabled capabilities')
        if self.frame_alignment=='verified' and (not self.frame_alignment_proof or not self.robot_id or any(not getattr(self,k) for k in ('property_id','floor_id','map_id','map_revision'))):raise ValueError('Verified alignment requires robot, scope, revision and transform proof')
        for envelope in (self.map,self.scan,self.pose):
            if envelope and (envelope.source!=self.source or any(getattr(envelope,k)!=getattr(self,k) for k in ('property_id','floor_id','map_id','map_revision'))):raise ValueError('Telemetry must match snapshot scope, revision and provenance')
        if self.footprint and self.footprint.robot_id!=self.robot_id:raise ValueError('Footprint belongs to another robot')
        return self
