import json,sys
from pathlib import Path
import httpx
root=Path(__file__).resolve().parents[1]
if input('Remove the fictional workflow records? Type RESET ZYNK DEMO: ')!='RESET ZYNK DEMO':raise SystemExit('Cancelled')
credentials=json.loads((root/'.runtime/credentials.json').read_text())['manager']
with httpx.Client(base_url='http://127.0.0.1:8787/api/v1') as client:
 r=client.post('/auth/login',json=credentials);r.raise_for_status()
 r=client.post('/demo/reset',json={'confirmation':'RESET ZYNK DEMO'});r.raise_for_status()
 print('Demo workflow reset. Accounts and configuration retained.')
