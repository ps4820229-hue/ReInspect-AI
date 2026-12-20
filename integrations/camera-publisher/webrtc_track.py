"""Optional aiortc bridge for Codex 1's already privacy-processed frames.

Requires requirements-webrtc.txt. Importing it never opens the USB camera.
Pass a SharedFrameHub and an authorized session ID; publish image objects that
are av.VideoFrame instances. Their acquisition remains the AI service's job.
"""
import asyncio
from fractions import Fraction
import time
from av import VideoFrame
from aiortc import VideoStreamTrack
from aiortc.mediastreams import MediaStreamError


class SharedPipelineVideoTrack(VideoStreamTrack):
    kind = 'video'

    def __init__(self, hub, session_id, *, width=640, height=480, fps=15):
        super().__init__()
        if (width, height, fps) != (640, 480, 15):
            raise ValueError('Only the default measured-profile negotiation is implemented')
        self.hub, self.session_id = hub, session_id
        self.width, self.height, self.fps = width, height, fps
        self._start = time.monotonic()
        self._last_send = 0.0
        hub.subscribe(session_id)

    async def recv(self):
        if self.readyState != 'live':
            raise MediaStreamError
        delay = 1 / self.fps - (time.monotonic() - self._last_send)
        if delay > 0:
            await asyncio.sleep(delay)
        try:
            item = await self.hub.next_frame(self.session_id)
        except (TimeoutError, PermissionError, asyncio.TimeoutError):
            self.stop()
            raise MediaStreamError
        # Reformat creates a viewer frame, leaving the inference image untouched.
        converted = item.image.reformat(width=self.width, height=self.height, format='yuv420p')
        # PyAV may return the original object when no conversion is needed.
        # Copy planes before assigning per-peer media timestamps.
        frame = VideoFrame(width=self.width, height=self.height, format='yuv420p')
        for destination, source in zip(frame.planes, converted.planes):
            destination.update(bytes(source))
        frame.pts = int((time.monotonic() - self._start) * 90000)
        frame.time_base = Fraction(1, 90000)
        self._last_send = time.monotonic()
        return frame

    def stop(self):
        self.hub.unsubscribe(self.session_id)
        super().stop()
