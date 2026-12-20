#!/usr/bin/env python3
"""Publish Codex 1's recorded observation without running an inference model."""
import argparse,json,sys
from pathlib import Path
from datetime import datetime,timezone
import httpx
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('event',type=Path,help='Inspection event JSON produced by your inference engine')
parser.add_argument('--evidence',type=Path,help='Optional local JPEG/PNG/WebP/MP4/WebM capture')
parser.add_argument('--url',default='http://127.0.0.1:8787')
parser.add_argument('--credentials',type=Path,default=Path(__file__).resolve().parents[1]/'.runtime/credentials.json')
args=parser.parse_args()
from urllib.parse import urlparse
if urlparse(args.url).hostname not in ['127.0.0.1','localhost']:parser.error('Example publisher is restricted to a local development server')
payload=json.loads(args.event.read_text());creds=json.loads(args.credentials.read_text())['integration']
with httpx.Client(base_url=args.url+'/api/v1') as c:
 r=c.post('/auth/login',json=creds);r.raise_for_status()
 if args.evidence:
  import mimetypes
  with args.evidence.open('rb') as f:
   r=c.post('/evidence',files={'file':(args.evidence.name,f,mimetypes.guess_type(args.evidence)[0] or 'application/octet-stream')},data={'data_source':'recorded'});r.raise_for_status()
  payload['evidence_reference']=r.json()['id']
 r=c.post('/observations',json=payload)
 if r.is_error:print(r.text,file=sys.stderr);raise SystemExit(1)
 print(json.dumps(r.json(),indent=2))
