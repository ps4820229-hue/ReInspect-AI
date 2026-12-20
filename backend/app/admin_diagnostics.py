"""Administrator-only read projection of existing authenticated health reports.

No publisher payload, authentication interface, commissioning state or hardware
connection is changed by this presentation endpoint.
"""
from fastapi import APIRouter, Depends
from .db import get_db, now
from .device_telemetry import robot_device_health
from .models import Robot
from .security import admin, record

router = APIRouter()

@router.get('/robots/{robot_id}/diagnostics')
def robot_diagnostics(robot_id: str, user=Depends(admin), db=Depends(get_db)):
    robot = record(db, Robot, robot_id, user)
    return {
        'robot_id': robot.id,
        'property_id': robot.property_id,
        'evaluated_at': now(),
        'devices': robot_device_health(db, robot.id),
        # No existing ingested field establishes these facts. Explicit nulls
        # prevent inventory flags or old poses from being mistaken for proof.
        'encoder_feedback_available': None,
        'jetson_network_latency_ms': None,
        'hardware_commissioning_status': 'unverified',
        'physical_execution_enabled': False,
    }
