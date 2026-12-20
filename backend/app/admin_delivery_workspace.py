"""Administrator delivery preparation using the existing shared workflow store.

No approvals, commissioning changes, dispatch or physical receipt actions.
Manager-only endpoints retain their original authentication requirements.
"""
from fastapi import APIRouter, Depends, HTTPException
from .db import get_db
from .security import admin
from .delivery import deliveries
from .scheduling import ScheduleInput, create, schedules

router=APIRouter(prefix='/api/v2/admin',tags=['Administrator delivery preparation'])

@router.get('/material-deliveries')
def material_deliveries(property_id:str,user=Depends(admin),db=Depends(get_db)):
    return deliveries(property_id,user,db)

@router.get('/workflow-schedules')
def workflow_schedules(property_id:str,user=Depends(admin),db=Depends(get_db)):
    return [s for s in schedules(property_id,user,db) if s['kind']=='material_delivery']

@router.post('/workflow-schedules',status_code=201)
def prepare_material_schedule(data:ScheduleInput,user=Depends(admin),db=Depends(get_db)):
    if data.kind!='material_delivery':
        raise HTTPException(422,'Use Workflows to configure inspection or cleaning schedules')
    return create(data,user,db)
