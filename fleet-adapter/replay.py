#!/usr/bin/env python3
"""Decode a local saved SSE JSONL file. No network connection is created."""
import argparse,sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
from app.adapters import RecordedReplayAdapter
p=argparse.ArgumentParser(description=__doc__);p.add_argument('file',type=Path);args=p.parse_args()
for event in RecordedReplayAdapter().replay(args.file):print(json.dumps(event))
