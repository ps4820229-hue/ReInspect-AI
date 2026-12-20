#!/usr/bin/env python3
"""Optional fictional activity generator; submits real requests through the API."""
import json
from pathlib import Path
import httpx
root=Path(__file__).resolve().parents[1]
credentials=json.loads((root/'.runtime/credentials.json').read_text())
scenarios=[('resident','garbage','common','A few empty paper cups have been left in the Common Area. Please arrange collection.','demo-common-garbage-v1'),('resident2','floor_damage','corridor-b','A small damaged floor tile near Corridor B needs a maintenance review.','demo-corridor-floor-v1')]
for role,category,checkpoint,description,key in scenarios:
 with httpx.Client(base_url='http://127.0.0.1:8787/api/v1') as client:
  r=client.post('/auth/login',json=credentials[role]);r.raise_for_status()
  r=client.post('/complaints',json={'property_id':'zynk-campus','category':category,'checkpoint_id':checkpoint,'description':description,'idempotency_key':key});r.raise_for_status()
print('Two fictional resident requests submitted. No robot mission was created or dispatched.')
