"""Workspace separation. Production never seeds or executes simulated hardware."""
import os
from datetime import datetime,timezone
from sqlalchemy import select,func
from .db import now

def production():return os.environ.get('REINSPECT_WORKSPACE','development')=='production'

def validate_production(db):
 from .models import WorkspaceState,SimulationConfig,Robot,Evidence,Mission,Observation,CleaningRecord,Ticket,Verification,Telemetry
 marker=db.get(WorkspaceState,'environment')
 if not marker or marker.value!='production':raise RuntimeError('Production requires a separately bootstrapped production database.')
 if db.scalar(select(func.count()).select_from(SimulationConfig)):raise RuntimeError('Development simulation records are not allowed in production storage.')
 for model in [Robot,Evidence,Mission,CleaningRecord,Ticket,Verification]:
  if db.scalar(select(func.count()).select_from(model).where(model.source=='simulated')):raise RuntimeError('Artificial records found in production storage.')
 for row in list(db.scalars(select(Observation)))+list(db.scalars(select(Telemetry))):
  if row.payload.get('simulation') or row.payload.get('data_source')=='simulated':raise RuntimeError('Artificial inspection found in production storage.')

def description(db,ids):
 from .models import ManagementRecord,Property
 services={k:{'status':'disconnected','last_seen':None} for k in ['fleet','robot','camera','ai','lidar','controller','navigation','battery']}
 services['backend']={'status':'online','checked_at':now()}
 # No polling, sockets or network connections are opened by these configuration records.
 for key in ['fleet','robot','lidar','controller','navigation','battery']:services[key]['detail']='Awaiting telemetry'
 services['camera']['detail']='Camera disconnected';services['ai']['detail']='Awaiting service integration'
 from .device_telemetry import workspace_services
 services.update(workspace_services(db,ids))
 return {'mode':'production' if production() else 'development','synced_at':now(),'services':services,'model_capabilities':[],
         'physical_execution_enabled':False,'setup_required':not any((p.settings or {}).get('configured') for p in db.scalars(select(Property).where(Property.id.in_(ids))))}
