"""Server-managed process lock for the isolated memory adapter, never a device file."""
import fcntl
import os
import threading
from pathlib import Path
from .control import ControlError

class IsolatedProcessGuard:
    def __init__(self,path:Path):self.path=path;self.fd=None;self.lock=threading.RLock()
    def acquire(self):
        with self.lock:
            if self.fd is not None:return
            flags=os.O_CREAT|os.O_RDWR|getattr(os,'O_NOFOLLOW',0)
            fd=os.open(self.path,flags,0o600)
            try:fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError:
                os.close(fd);raise ControlError('Another server process owns the isolated adapter; use the single-worker startup script')
            except Exception:os.close(fd);raise
            self.fd=fd
    def close(self):
        with self.lock:
            if self.fd is not None:
                fcntl.flock(self.fd,fcntl.LOCK_UN);os.close(self.fd);self.fd=None
