"""No-I/O manual-control state machine. This module has no hardware transport factory.

Both watchdogs run without browser traffic; all velocity values are memory-only.
The independent controller deadline is deliberately shorter than the server lease.
"""
from dataclasses import dataclass
import math
import threading
import time
from typing import Callable

SERVER_TIMEOUT = .65
CONTROLLER_TIMEOUT = .25
MAX_COMMAND_AGE = .5
LEASE_SECONDS = 60.0

class ControlError(Exception):
    def __init__(self, detail, status=409): self.detail, self.status = detail, status

@dataclass
class Lease:
    id: str
    robot_id: str
    owner_id: str
    expires: float
    last_received: float
    seq: int = 0
    generation: int = 0
    reason: str = 'acquired_stopped'
    active: bool = True
    auth_session_id: str | None = None

class MemoryOnlyController:
    """Independent fail-closed controller stand-in; never accepts an address or port."""
    def __init__(self, clock=time.monotonic, threaded=False):
        self.clock=clock; self.linear=0.; self.angular=0.; self.deadline=0.
        self.reason='stopped'; self.lock=threading.RLock(); self.closed=threading.Event()
        self.thread=None
        if threaded:
            self.thread=threading.Thread(target=self._watch, daemon=True, name='reinspect-memory-controller-watchdog'); self.thread.start()
    def _watch(self):
        while not self.closed.wait(.025): self.tick()
    def tick(self):
        with self.lock:
            if self.deadline and self.clock()>=self.deadline: self.stop('controller_watchdog')
    def command(self, linear, angular, deadline):
        with self.lock:
            self.linear=linear; self.angular=angular
            self.deadline=min(deadline,self.clock()+CONTROLLER_TIMEOUT); self.reason='memory_only_command'
            self.tick()
    def stop(self, reason):
        with self.lock: self.linear=0.;self.angular=0.;self.deadline=0.;self.reason=reason
    def snapshot(self):
        self.tick()
        with self.lock:return {'linear_mps':self.linear,'angular_rps':self.angular,'stop_reason':self.reason}
    def close(self):
        self.stop('controller_shutdown');self.closed.set()
        if self.thread and self.thread is not threading.current_thread():self.thread.join(timeout=1)

class ControlRuntime:
    def __init__(self, clock=time.monotonic, wall=time.time, threaded=False, authorization:Callable|None=None,on_close:Callable|None=None):
        self.clock=clock;self.wall=wall;self.threaded=threaded;self.authorization=authorization;self.on_close=on_close
        self.leases={};self.controllers={};self.lock=threading.RLock();self.closed=threading.Event();self.thread=None
    def start(self):
        with self.lock:
            if self.closed.is_set():
                self.closed=threading.Event();self.thread=None;self.leases={};self.controllers={}
            if self.threaded and not self.thread:
                self.thread=threading.Thread(target=self._watch,daemon=True,name='reinspect-control-server-watchdog');self.thread.start()
    def _watch(self):
        while not self.closed.wait(.05):self.tick()
    def tick(self):
        with self.lock:
            for lease in list(self.leases.values()):
                if not lease.active:continue
                reason=None
                if self.clock()>=lease.expires:reason='session_expired'
                elif self.clock()-lease.last_received>=SERVER_TIMEOUT:reason='communication_timeout'
                elif self.authorization:
                    try:reason=self.authorization(lease.robot_id,lease.owner_id,lease.auth_session_id)
                    except Exception:reason='authorization_unavailable'
                if reason:self._stop(lease,reason,release=True)
    def acquire(self, robot_id, owner_id, lease_id, auth_session_id=None):
        self.start()
        with self.lock:
            self.tick()
            if self.owner(robot_id):raise ControlError('Robot is already controlled by another session')
            t=self.clock();lease=Lease(lease_id,robot_id,owner_id,t+LEASE_SECONDS,t,auth_session_id=auth_session_id)
            self.leases[lease_id]=lease
            if robot_id not in self.controllers:self.controllers[robot_id]=MemoryOnlyController(self.clock,self.threaded)
            self.controllers[robot_id].stop('acquired_stopped')
            return self.view(lease)
    def owner(self,robot_id):
        return next((l for l in self.leases.values() if l.active and l.robot_id==robot_id),None)
    def _lease(self,session_id,owner_id):
        self.tick();lease=self.leases.get(session_id)
        if not lease or lease.owner_id!=owner_id:raise ControlError('Control session not found',404)
        if not lease.active:raise ControlError('Control session ended: '+lease.reason)
        return lease
    def _stop(self,lease,reason,release=False):
        self.controllers[lease.robot_id].stop(reason);lease.reason=reason;lease.generation+=1
        if release:lease.active=False
    def stop(self,session_id,owner_id,reason='browser_stop',release=False):
        with self.lock:
            # Repeated owner stops are safe, including an already expired session.
            lease=self.leases.get(session_id)
            if not lease or lease.owner_id!=owner_id:raise ControlError('Control session not found',404)
            self._stop(lease,reason,release);return self.view(lease)
    def command(self,session_id,owner_id,seq,sent_at_ms,hold_enabled,linear,angular,generation):
        with self.lock:
            lease=self._lease(session_id,owner_id)
            def reject(reason):
                self._stop(lease,reason);raise ControlError(reason)
            if generation!=lease.generation:reject('stale_hold_generation')
            if not isinstance(seq,int) or isinstance(seq,bool) or seq<=lease.seq:reject('stale_sequence')
            if not math.isfinite(sent_at_ms) or not 0<=self.wall()-sent_at_ms/1000<=MAX_COMMAND_AGE:reject('stale_timestamp')
            if not all(math.isfinite(v) for v in (linear,angular)) or abs(linear)>.2 or abs(angular)>.5:reject('speed_limit_exceeded')
            # Every accepted packet advances sequence, including a stopped heartbeat.
            lease.seq=seq;lease.last_received=self.clock()
            if not hold_enabled:
                self.controllers[lease.robot_id].stop('hold_released');lease.reason='hold_released';return self.view(lease)
            if linear and angular:reject('combined_direction_not_supported')
            self.controllers[lease.robot_id].command(linear,angular,lease.expires)
            lease.reason='memory_only_command' if linear or angular else 'stopped_heartbeat'
            return self.view(lease)
    def view(self,lease):
        controller=self.controllers[lease.robot_id]
        return {'id':lease.id,'robot_id':lease.robot_id,'owner_id':lease.owner_id,'active':lease.active,'last_sequence':lease.seq,'hold_generation':lease.generation,
                'expires_in_seconds':max(0.,lease.expires-self.clock()),'reason':lease.reason,**controller.snapshot(),
                'adapter':'isolated_memory_only','physical_command_output_enabled':False,'physical_emergency_stop':'unknown',
                'server_watchdog_ms':int(SERVER_TIMEOUT*1000),'controller_watchdog_ms':int(CONTROLLER_TIMEOUT*1000)}
    def status(self,robot_id,owner_id):
        with self.lock:
            self.tick();lease=self.owner(robot_id)
            # Another owner sees occupancy, never another user's lease handle.
            if lease and lease.owner_id==owner_id:return self.view(lease)
            return {'active':bool(lease),'owned_by_current_operator':False,'linear_mps':0. if not lease else None,
                    'angular_rps':0. if not lease else None,'physical_command_output_enabled':False,'physical_emergency_stop':'unknown'}
    def close(self):
        self.closed.set()
        with self.lock:
            for lease in self.leases.values():self._stop(lease,'server_shutdown',release=True)
            for controller in self.controllers.values():controller.close()
        if self.thread and self.thread is not threading.current_thread():self.thread.join(timeout=1)
        if self.on_close:self.on_close()
