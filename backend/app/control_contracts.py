"""Versioned isolated control and future read-only hardware-status contract schemas.

The hardware status schema is a handoff contract only: no ingest transport exists.
"""
from datetime import datetime
from typing import Literal
from pydantic import BaseModel,ConfigDict,Field,AwareDatetime,field_validator
class Input(BaseModel):model_config=ConfigDict(extra='forbid',allow_inf_nan=False)
class ControlGrant(Input):
    enabled:bool=Field(strict=True)
    expires_at:datetime
class IsolatedCommissioning(Input):
    evidence_reference:str=Field(min_length=8,max_length=200)
    controller_watchdog_verified:Literal[True]
    communication_loss_stop_verified:Literal[True]
    fixture_only:Literal[True]
    @field_validator('controller_watchdog_verified','communication_loss_stop_verified','fixture_only',mode='before')
    @classmethod
    def actual_true(cls,value):
        if value is not True:raise ValueError('Explicit boolean true is required')
        return value
class ControlCommand(Input):
    sequence:int=Field(ge=1,strict=True)
    hold_generation:int=Field(ge=0,strict=True)
    sent_at_ms:float=Field(ge=0,strict=True)
    hold_enabled:bool=Field(strict=True)
    linear_mps:float=Field(ge=-.2,le=.2,strict=True)
    angular_rps:float=Field(ge=-.5,le=.5,strict=True)
class ControlStop(Input):
    reason:Literal['browser_stop','key_release','hold_released','focus_loss','visibility_loss','connection_loss','exit_manual','pointer_release','component_unmount']='browser_stop'
    release:bool=Field(default=False,strict=True)
class IsolatedControlState(Input):
    id:str
    robot_id:str
    owner_id:str
    active:bool
    last_sequence:int=Field(ge=0)
    hold_generation:int=Field(ge=0)
    expires_in_seconds:float=Field(ge=0)
    reason:str
    linear_mps:float
    angular_rps:float
    stop_reason:str
    adapter:Literal['isolated_memory_only']
    physical_command_output_enabled:Literal[False]
    physical_emergency_stop:Literal['unknown']
    server_watchdog_ms:Literal[650]
    controller_watchdog_ms:Literal[250]
class HardwareControlStatus(Input):
    schema_version:Literal['1.0']='1.0'
    event_id:str=Field(min_length=1,max_length=100)
    event_type:Literal['controller.readiness','controller.connection_lost','controller.watchdog_stop','physical_estop.changed','operational_mode.changed','commissioning.changed']
    robot_id:str=Field(min_length=1,max_length=100)
    device_id:str=Field(min_length=1,max_length=100)
    property_id:str=Field(min_length=1,max_length=100)
    captured_at:AwareDatetime
    sequence:int=Field(ge=0,strict=True)
    source:Literal['physical','recorded']
    controller_connected:bool|None=Field(default=None,strict=True)
    controller_watchdog_healthy:bool|None=Field(default=None,strict=True)
    communication_watchdog_healthy:bool|None=Field(default=None,strict=True)
    physical_emergency_stop:Literal['engaged','released','unknown']='unknown'
    commissioning_status:Literal['unknown','blocked','verified']='unknown'
    commissioning_evidence_id:str|None=Field(default=None,max_length=100)
    operational_mode:Literal['manual','autonomous','idle','unknown']='unknown'
    linear_mps:float|None=Field(default=None,strict=True)
    angular_rps:float|None=Field(default=None,strict=True)
    physical_command_output_enabled:Literal[False]=False
    allow_live_connection:Literal[False]=False
