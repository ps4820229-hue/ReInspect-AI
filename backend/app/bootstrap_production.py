"""Provision a separate, empty manager workspace, preserving existing authentication."""
import argparse,json,sqlite3
from pathlib import Path
from sqlalchemy import select,func
from .db import SessionLocal
from .models import User,Role,Property,Membership,WorkspaceState
from .workspace import production,validate_production

def bootstrap(source_runtime):
 if not production():raise RuntimeError('Set REINSPECT_WORKSPACE=production.')
 with SessionLocal() as db:
  if db.get(WorkspaceState,'environment'):
   validate_production(db);return
  if db.scalar(select(func.count()).select_from(User)):raise RuntimeError('Refusing to repurpose an existing unmarked database.')
  source=Path(source_runtime).resolve()/'reinspect.db'
  if not source.is_file():raise RuntimeError('Existing manager authentication database is required; no default credentials are created.')
  with sqlite3.connect('file:'+str(source)+'?mode=ro',uri=True) as old:
   columns={row[1] for row in old.execute('PRAGMA table_info(users)')}
   username='username' if 'username' in columns else 'NULL'
   rows=old.execute("SELECT id,email,name,password_hash,active,preferences,"+username+" FROM users WHERE role='manager' AND active=1").fetchall()
  if not rows:raise RuntimeError('No active manager identity available.')
  for role in ['admin','manager','resident','integration','worker']:
   if not db.get(Role,role):db.add(Role(id=role,name=role.capitalize()))
  db.flush();p=Property(id='property-workspace',name='Property workspace',settings={'configured':False,'time_zone':'Asia/Kolkata','address':'','property_type':'Residential','workspace':'production'});db.add(p);db.flush()
  for id,email,name,password_hash,active,prefs,username in rows:
   db.add(User(id=id,email=email,username=username,name=name,password_hash=password_hash,active=bool(active),role='manager',preferences=json.loads(prefs) if isinstance(prefs,str) else prefs));db.flush();db.add(Membership(property_id=p.id,user_id=id))
  db.add(WorkspaceState(id='environment',value='production'));db.commit();validate_production(db)
 print('Clean production manager workspace ready. Existing manager login retained. No operational records or resident accounts copied.')
if __name__=='__main__':
 parser=argparse.ArgumentParser();parser.add_argument('--source-runtime',required=True);bootstrap(parser.parse_args().source_runtime)
