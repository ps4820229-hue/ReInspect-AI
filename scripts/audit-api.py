#!/usr/bin/env python3
"""Read-only API/relationship inventory. Does not start the app or its services."""
import json,sys
from pathlib import Path
root=Path(__file__).resolve().parents[1];sys.path.insert(0,str(root/'backend'))
from fastapi.routing import APIRoute
from app.main import app
from app.db import Base
out=root/'verification/ecosystem';out.mkdir(exist_ok=True,parents=True)
def dependencies(dep):
 names=[]
 for d in dep.dependencies:
  names.append(getattr(d.call,'__name__',str(d.call)));names.extend(dependencies(d))
 return sorted(set(names))
rows=[]
for route in app.routes:
 if isinstance(route,APIRoute):
  rows.append({'path':route.path,'methods':sorted(route.methods),'endpoint':route.endpoint.__module__+'.'+route.endpoint.__name__,'dependencies':dependencies(route.dependant),'note':'Static authorization dependency inventory; scope and transition guards are also enforced inside endpoint/service bodies.'})
tables=[]
for t in Base.metadata.sorted_tables:
 tables.append({'table':t.name,'primary_keys':[c.name for c in t.primary_key],'columns':[{'name':c.name,'nullable':c.nullable,'foreign_keys':[str(f.target_fullname) for f in c.foreign_keys]} for c in t.columns]})
(out/'api-endpoints.json').write_text(json.dumps({'count':len(rows),'routes':rows},indent=2)+'\n')
(out/'database-relationships.json').write_text(json.dumps({'count':len(tables),'tables':tables},indent=2)+'\n')
print(json.dumps({'api_routes':len(rows),'tables':len(tables)}))
