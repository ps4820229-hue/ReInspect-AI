"""Camera-independent fan-out for an EXISTING acquisition/inference service.

No device APIs, models, network listeners or background tasks start on import.
The acquisition owner calls publish_redacted() AFTER applying privacy policy.
Inference consumes its own original frame path; stopping viewers cannot stop it.
"""
from __future__ import annotations
from dataclasses import dataclass
import asyncio
import time
from typing import Any, Callable


@dataclass(frozen=True)
class RedactedFrame:
    image: Any
    captured_at_ms: float
    sequence: int
    policy_revision: str
    privacy_applied: bool
    # Optional verified detections must already use the redacted image coordinates.
    detections: tuple = ()


class SharedFrameHub:
    """Latest-frame-only fan-out: bounded memory and no historical replay.

    This is called on the owning asyncio loop. Use loop.call_soon_threadsafe
    when the existing acquisition callback runs on another thread. Do not call
    inference.start/stop or capture.open/release from viewer lifecycle methods.
    """
    def __init__(self, *, max_age_ms: float = 1500, clock_ms: Callable[[], float] | None = None):
        self.max_age_ms = max_age_ms
        self.clock_ms = clock_ms or (lambda: time.time() * 1000)
        self._viewers: dict[str, asyncio.Queue] = {}
        self._last_sequence = -1
        self._policy_revision: str | None = None

    @property
    def transmitting(self) -> bool:
        return bool(self._viewers)

    @property
    def viewer_count(self) -> int:
        return len(self._viewers)

    def set_policy(self, revision: str | None) -> None:
        """A changed/unavailable policy flushes queued frames immediately."""
        if revision != self._policy_revision:
            for queue in self._viewers.values():
                while not queue.empty():
                    queue.get_nowait()
        self._policy_revision = revision

    def subscribe(self, session_id: str) -> asyncio.Queue:
        if session_id in self._viewers:
            return self._viewers[session_id]
        queue = asyncio.Queue(maxsize=1)
        self._viewers[session_id] = queue
        return queue

    def unsubscribe(self, session_id: str) -> None:
        queue = self._viewers.pop(session_id, None)
        if queue:
            while not queue.empty():
                queue.get_nowait()

    def publish_redacted(self, frame: RedactedFrame) -> bool:
        age = self.clock_ms() - frame.captured_at_ms
        if (not frame.privacy_applied or not self._policy_revision
                or frame.policy_revision != self._policy_revision
                or age < -250 or age > self.max_age_ms
                or frame.sequence <= self._last_sequence):
            return False
        self._last_sequence = frame.sequence
        # Do not retain a frame when nobody has explicitly requested viewing.
        for queue in self._viewers.values():
            if queue.full():
                queue.get_nowait()
            queue.put_nowait(frame)
        return True

    async def next_frame(self, session_id: str, timeout: float = 2) -> RedactedFrame:
        if session_id not in self._viewers:
            raise PermissionError('Viewing session is no longer active')
        queue = self._viewers[session_id]
        deadline = time.monotonic() + timeout
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError('No fresh privacy-processed frame available')
            frame = await asyncio.wait_for(queue.get(), remaining)
            age = self.clock_ms() - frame.captured_at_ms
            if (session_id in self._viewers and frame.privacy_applied
                    and frame.policy_revision == self._policy_revision
                    and -250 <= age <= self.max_age_ms):
                return frame
            if session_id not in self._viewers:
                raise PermissionError('Viewing session is no longer active')
