#!/usr/bin/env python3
"""Keep the backend bounded by the supervisor process, including SIGKILL recovery.

Linux PR_SET_PDEATHSIG belongs to the *creating thread*, so it must not be used
for a backend launched by a short-lived HTTP setup thread. This small guardian
watches the supervisor process instead and forwards shutdown to its only child.
"""
import os
import signal
import subprocess
import sys
import threading

if len(sys.argv) < 3:
    raise SystemExit(2)
parent = int(sys.argv[1])
if os.getppid() != parent:
    raise SystemExit(1)
stopping = threading.Event()
signal.signal(signal.SIGTERM, lambda *_: stopping.set())
signal.signal(signal.SIGINT, lambda *_: stopping.set())
child = subprocess.Popen(sys.argv[2:])
while child.poll() is None and not stopping.wait(.2):
    if os.getppid() != parent:
        stopping.set()
if child.poll() is None:
    child.terminate()
    try:
        child.wait(timeout=9)
    except subprocess.TimeoutExpired:
        child.kill()
        child.wait(timeout=2)
raise SystemExit(child.returncode or 0)
