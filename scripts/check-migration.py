#!/usr/bin/env python3
"""Verify an upgrade on a disposable, consistent SQLite backup; never alters source."""
import argparse,json,os,sqlite3,subprocess,sys
from pathlib import Path
p=argparse.ArgumentParser(description=__doc__);p.add_argument('source',type=Path);p.add_argument('copy',type=Path);a=p.parse_args()
source=a.source.resolve();target=a.copy.resolve()
if not source.is_file() or source==target or target.exists():p.error('Source must exist and disposable destination must not exist')
target.parent.mkdir(parents=True,exist_ok=True)
def quote(s):return '"'+s.replace('"','""')+'"'
with sqlite3.connect('file:'+str(source)+'?mode=ro',uri=True) as src,sqlite3.connect(target) as dst:src.backup(dst)
with sqlite3.connect(target) as d:
 tables=[r[0] for r in d.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' AND name!='alembic_version'")]
 before={t:([r[1] for r in d.execute('PRAGMA table_info('+quote(t)+')')],list(d.execute('SELECT * FROM '+quote(t)))) for t in tables}
env={**os.environ,'DATABASE_URL':'sqlite:///'+str(target),'REINSPECT_RUNTIME':str(target.parent)}
subprocess.run([sys.executable,'-m','alembic','-c','backend/alembic.ini','upgrade','head'],env=env,check=True,cwd=Path(__file__).resolve().parents[1])
with sqlite3.connect(target) as d:
 for table,(cols,rows) in before.items():
  after=list(d.execute('SELECT '+','.join(map(quote,cols))+' FROM '+quote(table)))
  if table=='roles':assert all(row in after for row in rows),(table,'An existing role changed')
  elif table=='memberships' and 'state' in cols:
   changed=[];index=cols.index('state');key=cols.index('id');old_by={row[key]:row for row in rows}
   assert len(rows)==len(after),(table,'Membership row count changed')
   for row in after:
    old=old_by[row[key]]
    if row!=old:
     assert old[index]=='active' and row[index] in ['pending_contact','pending_approval'] and all(row[i]==old[i] for i in range(len(cols)) if i!=index),(table,'Unexpected membership change')
     changed.append({'id':row[key],'from':old[index],'to':row[index]})
  else:assert sorted(map(repr,rows))==sorted(map(repr,after)),(table,'Existing data changed')
 assert not list(d.execute('PRAGMA foreign_key_check'))
 result={'revision':d.execute('SELECT version_num FROM alembic_version').fetchone()[0],'preserved_tables':len(before),'preserved_rows':sum(len(rows) for cols,rows in before.values()),'foreign_key_errors':[],'source_unchanged':True,'intentional_access_policy_state_changes':changed if 'changed' in locals() else []}
print(json.dumps(result,indent=2))
