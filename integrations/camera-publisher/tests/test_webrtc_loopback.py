"""Real local WebRTC negotiation using clearly synthetic test-only frames.

No device acquisition, camera permission, remote ICE server or AI model.
Run with optional media dependencies; ordinary backend CI may skip this test.
"""
import asyncio
import time

import unittest

try:
    import av
    from aiortc import RTCPeerConnection, RTCConfiguration, RTCSessionDescription
except ImportError:
    raise unittest.SkipTest('Install requirements-webrtc.txt for the optional real media test')
from aiortc_peer import peer_factory
from shared_pipeline import SharedFrameHub, RedactedFrame


def check_real_webrtc_two_viewers_share_one_source_and_stop_independently():
    async def check():
        hub = SharedFrameHub()
        hub.set_policy('isolated-test-privacy-v1')
        factory = peer_factory(hub)
        receivers, publishers, received = [], [], [asyncio.Event(), asyncio.Event()]
        tasks = []
        producing = True
        acquisition_count = 0
        source_frames = []

        async def produce():
            nonlocal acquisition_count
            while producing:
                acquisition_count += 1
                # This test pattern never enters a production API or dashboard.
                frame = av.VideoFrame(640, 480, 'yuv420p')
                source_frames.append(frame)
                if len(source_frames) > 30:
                    source_frames.pop(0)
                for index, plane in enumerate(frame.planes):
                    plane.update(bytes([32 if index == 0 else 128]) * plane.buffer_size)
                hub.publish_redacted(RedactedFrame(frame, time.time() * 1000,
                    acquisition_count, 'isolated-test-privacy-v1', True))
                await asyncio.sleep(1 / 15)

        async def consume(track, index):
            while True:
                frame = await track.recv()
                assert (frame.width, frame.height) == (640, 480)
                received[index].set()

        producer = asyncio.create_task(produce())
        try:
            for index in range(2):
                receiver = RTCPeerConnection(RTCConfiguration(iceServers=[]))
                receivers.append(receiver)

                @receiver.on('track')
                def on_track(track, index=index):
                    assert track.kind == 'video'
                    tasks.append(asyncio.create_task(consume(track, index)))

                receiver.addTransceiver('video', direction='recvonly')
                await receiver.setLocalDescription(await receiver.createOffer())
                publisher, answer = await factory(receiver.localDescription.sdp, 'viewer-' + str(index))
                publishers.append(publisher)
                assert 'm=audio' not in answer and 'm=application' not in answer
                await receiver.setRemoteDescription(RTCSessionDescription(sdp=answer, type='answer'))
            await asyncio.wait_for(asyncio.gather(*(event.wait() for event in received)), 12)
            assert hub.viewer_count == 2
            for receiver in receivers:
                stats = await receiver.getStats()
                assert any(getattr(row, 'packetsReceived', 0) > 0 for row in stats.values())
            await publishers[0].close()
            hub.unsubscribe('viewer-0')
            assert hub.viewer_count == 1
            received[1].clear()
            await asyncio.wait_for(received[1].wait(), 3)
            before = acquisition_count
            await publishers[1].close()
            hub.unsubscribe('viewer-1')
            assert hub.viewer_count == 0 and not hub.transmitting
            await asyncio.sleep(.15)
            assert acquisition_count > before, 'Stopping video must not stop the existing source'
            assert all(frame.pts is None and frame.time_base is None for frame in source_frames)
        finally:
            producing = False
            await asyncio.gather(*(peer.close() for peer in publishers + receivers))
            for task in tasks + [producer]:
                task.cancel()
            await asyncio.gather(*tasks, producer, return_exceptions=True)
    asyncio.run(check())


class WebRTCLoopbackTest(unittest.TestCase):
    def test_real_webrtc_two_viewers_share_one_source_and_stop_independently(self):
        check_real_webrtc_two_viewers_share_one_source_and_stop_independently()
