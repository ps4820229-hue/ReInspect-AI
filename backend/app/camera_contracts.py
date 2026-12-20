"""Video-only, inbound Jetson publisher contracts. No camera/device APIs."""
from datetime import datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, StrictBool, model_validator

class CameraInput(BaseModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False)

class CameraPolicy(CameraInput):
    enabled: StrictBool=False
    evidence_enabled: StrictBool=False
    overlay_enabled: StrictBool=False
    privacy_revision: str=Field(min_length=1,max_length=100)
    publisher_user_id: str=Field(min_length=1,max_length=100)
    device_id: str=Field(min_length=1,max_length=100)
    revision: int=Field(ge=0,strict=True)

class CameraGrant(CameraInput):
    enabled: StrictBool
    evidence_allowed: StrictBool=False
    expires_at: datetime

class CameraDetection(CameraInput):
    label: str=Field(min_length=1,max_length=80)
    confidence: float=Field(ge=0,le=1,strict=True)
    x: float=Field(ge=0,le=1,strict=True)
    y: float=Field(ge=0,le=1,strict=True)
    width: float=Field(gt=0,le=1,strict=True)
    height: float=Field(gt=0,le=1,strict=True)
    @model_validator(mode='after')
    def in_frame(self):
        if self.x+self.width>1 or self.y+self.height>1:raise ValueError('Detection must fit within the frame')
        return self

class CameraFrame(CameraInput):
    frame_id: str=Field(min_length=1,max_length=100)
    captured_at: datetime
    rtp_timestamp: int|None=Field(default=None,ge=0,le=4294967295,strict=True)
    width: int=Field(ge=1,le=640,strict=True)
    height: int=Field(ge=1,le=480,strict=True)
    fps: float|None=Field(default=None,ge=0,le=15,strict=True)
    latency_ms: float|None=Field(default=None,ge=0,le=10000,strict=True)
    clock_synchronized: StrictBool=False
    detections: list[CameraDetection]=Field(default_factory=list,max_length=100)

class CameraPublisherHeartbeat(CameraInput):
    device_id: str=Field(min_length=1,max_length=100)
    publisher_instance_id: str=Field(min_length=1,max_length=100)
    policy_revision: int=Field(ge=1,strict=True)
    privacy_revision: str=Field(min_length=1,max_length=100)
    camera_connected: StrictBool
    privacy_enforced: StrictBool
    authorized_inspection: StrictBool
    frame: CameraFrame|None=None

class CameraSDP(CameraInput):
    sdp: str=Field(min_length=20,max_length=65536)

class CameraEvidenceRequest(CameraInput):
    captured_at: datetime

class CameraEvidenceReceipt(CameraInput):
    evidence_request_id: str=Field(min_length=1,max_length=100)
    status: Literal['captured','failed']
    captured_at: datetime|None=None
    frame_id: str|None=Field(default=None,max_length=100)
    sha256: str|None=Field(default=None,pattern='^[0-9a-f]{64}$')
    failure_reason: str|None=Field(default=None,max_length=200)
