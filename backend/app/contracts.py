"""Version 1 public contracts. No camera/model training implementation."""
from datetime import datetime
from enum import Enum
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, AwareDatetime, model_validator

class Contract(BaseModel):
    model_config = ConfigDict(extra='forbid', allow_inf_nan=False)

class Source(str, Enum):
    SIMULATED = 'simulated'
    RECORDED = 'recorded'
    PHYSICAL = 'physical'

class Pose(Contract):
    x: float
    y: float
    yaw: float
    frame_id: Literal['map'] = 'map'

class Point(Contract):
    x: float
    y: float

class DetectionBox(Contract):
    """Normalised coordinates in the original, unrotated captured image."""
    label: str = Field(min_length=1, max_length=100)
    x: float = Field(ge=0, le=1)
    y: float = Field(ge=0, le=1)
    width: float = Field(gt=0, le=1)
    height: float = Field(gt=0, le=1)
    confidence: float | None = Field(default=None, ge=0, le=1)

    @model_validator(mode='after')
    def within_image(self):
        if self.x+self.width>1.000000001 or self.y+self.height>1.000000001:
            raise ValueError('Bounding box must fit the original image')
        return self

class CameraServiceManifest(Contract):
    """Declared by Codex 1; this schema does not certify or connect a model."""
    schema_version: Literal['1.0'] = '1.0'
    service_id: str = Field(min_length=1, max_length=100)
    model_version: str = Field(min_length=1, max_length=150)
    emitted_at: AwareDatetime
    supported_classes: list[str] = Field(min_length=1, max_length=500)
    supported_orientations: list[Literal['FORWARD','FLOOR','LEFT_WALL','RIGHT_WALL','UPPER_WALL']]
    provides_bounding_boxes: bool
    provides_depth: bool
    calibration_id: str | None = None

class InspectionEvent(Contract):
    observation_mode: Literal['active','passive'] = 'active'
    schema_version: Literal['1.0'] = '1.0'
    event_id: str = Field(min_length=3, max_length=100)
    robot_id: str
    mission_id: str | None = None
    inspection_session_id: str
    timestamp: AwareDatetime
    property_id: str
    map_id: str
    map_revision: str
    checkpoint_id: str
    detection_category: Literal['corridor_obstruction','garbage','plastic_bottle','cardboard_box','suspected_wall_crack','suspected_water_accumulation','suspected_moisture_damage','floor_damage']
    object_class: str | None = None
    present: bool | None = None
    confidence: float | None = Field(default=None, ge=0, le=1)
    evidence_reference: str | None = None
    robot_pose: Pose | None = None
    object_coordinates: Point | None = None
    distance_m: float | None = Field(default=None, ge=0)
    camera_orientation: Literal['FORWARD','FLOOR','LEFT_WALL','RIGHT_WALL','UPPER_WALL']
    model_version: str | None = None
    bounding_boxes: list[DetectionBox] = Field(default_factory=list, max_length=100)
    calibration_status: Literal['verified','unverified','unknown'] = 'unknown'
    calibration_id: str | None = None
    visibility_quality: Literal['good','poor','unknown'] = 'unknown'
    viewpoint_match: bool | None = None
    data_source: Source
    simulation: bool

    @model_validator(mode='after')
    def source_consistent(self):
        if self.present is False and self.bounding_boxes:
            raise ValueError('Absent detections cannot carry positive bounding boxes')
        if self.simulation != (self.data_source == Source.SIMULATED):
            raise ValueError('simulation must agree with data_source')
        return self

class RobotTelemetry(Contract):
    schema_version: Literal['1.0'] = '1.0'
    robot_id: str
    timestamp: AwareDatetime | None
    property_id: str
    map_id: str | None
    map_revision: str | None
    pose: Pose | None
    battery_percent: float | None = Field(ge=0, le=100)
    charging: bool | None
    connection: Literal['online','offline','stale']
    operational_status: str
    current_mission_id: str | None
    capabilities: list[str]
    data_source: Source
    simulation: bool

class DeviceHealthTelemetry(Contract):
    """A passive, independently measured device health report; never a command."""
    schema_version: Literal['1.0'] = '1.0'
    event_id: str = Field(min_length=3, max_length=100, pattern=r'^[A-Za-z0-9_.:-]+$')
    robot_id: str = Field(min_length=1, max_length=100)
    device_id: str = Field(min_length=1, max_length=100, pattern=r'^[A-Za-z0-9_.:-]+$')
    property_id: str = Field(min_length=1, max_length=100)
    map_id: str | None = Field(default=None, max_length=100)
    map_revision: str | None = Field(default=None, max_length=40)
    heartbeat_at: AwareDatetime
    data_source: Literal['physical', 'recorded']
    lidar_connected: bool | None = Field(default=None, strict=True)
    lidar_scan_hz: float | None = Field(default=None, ge=0, strict=True)
    lidar_last_scan_at: AwareDatetime | None = None
    camera_connected: bool | None = Field(default=None, strict=True)
    camera_fps: float | None = Field(default=None, ge=0, strict=True)
    camera_last_frame_at: AwareDatetime | None = None
    ai_service_health: Literal['healthy', 'degraded', 'unhealthy', 'starting', 'stopped'] | None = None
    ai_inference_latency_ms: float | None = Field(default=None, ge=0, strict=True)
    ai_inspection_fps: float | None = Field(default=None, ge=0, le=240, strict=True)
    ai_last_inference_at: AwareDatetime | None = None
    arduino_connected: bool | None = Field(default=None, strict=True)
    jetson_cpu_percent: float | None = Field(default=None, ge=0, le=100, strict=True)
    jetson_gpu_percent: float | None = Field(default=None, ge=0, le=100, strict=True)
    memory_percent: float | None = Field(default=None, ge=0, le=100, strict=True)
    temperature_c: float | None = Field(default=None, ge=-100, le=200, strict=True)
    battery_percent: float | None = Field(default=None, ge=0, le=100, strict=True)
    battery_voltage_v: float | None = Field(default=None, ge=0, strict=True)
    battery_current_a: float | None = Field(default=None, strict=True)
    battery_charging: bool | None = Field(default=None, strict=True)
    battery_measured_at: AwareDatetime | None = None
    localization_state: Literal['localized', 'localizing', 'lost', 'unavailable'] | None = None
    localization_at: AwareDatetime | None = None

    @model_validator(mode='after')
    def coherent_health(self):
        if bool(self.map_id) != bool(self.map_revision):
            raise ValueError('map_id and map_revision must both be supplied or both be null')
        for field in ['lidar_last_scan_at','camera_last_frame_at','ai_last_inference_at','battery_measured_at','localization_at']:
            value=getattr(self,field)
            if value and (value-self.heartbeat_at).total_seconds()>30:
                raise ValueError(field+' cannot be later than heartbeat_at plus clock tolerance')
        if self.lidar_connected is False and self.lidar_scan_hz not in (None,0):
            raise ValueError('Disconnected LiDAR cannot report a positive scan frequency')
        if self.camera_connected is False and self.camera_fps not in (None,0):
            raise ValueError('Disconnected camera cannot report a positive frame rate')
        return self

class MissionContract(Contract):
    schema_version: Literal['1.0'] = '1.0'
    id: str
    property_id: str
    robot_id: str
    map_id: str
    map_revision: str
    checkpoint_ids: list[str] = Field(min_length=1, max_length=30)
    type: Literal['inspection','reinspection','cleaning','recovery_cleaning','material_delivery']
    status: Literal['PENDING_APPROVAL','QUEUED','RUNNING','COMPLETED','FAILED','CANCELLED']
    priority: Literal['low','normal','high','urgent']
    ticket_id: str | None = None
    approved_by: str | None = None
    data_source: Source
    simulation: bool

class Outcome(str, Enum):
    RESOLVED = 'RESOLVED'
    STILL_PRESENT = 'STILL_PRESENT'
    UNCERTAIN = 'UNCERTAIN'
    VIEWPOINT_MISMATCH = 'VIEWPOINT_MISMATCH'
    CAMERA_UNAVAILABLE = 'CAMERA_UNAVAILABLE'
    INSUFFICIENT_EVIDENCE = 'INSUFFICIENT_EVIDENCE'

class VerificationContract(Contract):
    id: str
    ticket_id: str
    original_evidence_id: str | None
    current_evidence_id: str | None
    outcome: Outcome
    reasons: list[str]
    observation_id: str | None
    manager_decision: Literal['pending','confirmed','disputed']
    created_at: AwareDatetime
    simulation: bool
