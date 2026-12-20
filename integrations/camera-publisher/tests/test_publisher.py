import unittest
from publisher import CameraAPI, CameraPublisher
from shared_pipeline import SharedFrameHub


class Peer:
    def __init__(self): self.closed = False
    async def close(self): self.closed = True


class API:
    def __init__(self):
        self.calls = []
        self.demand = dict(lease_seconds=15, policy_revision=1, privacy_revision='privacy-1',
                           transmission_required=False, sessions=[])
    async def request(self, method, path, payload=None):
        self.calls.append((method, path, payload))
        return self.demand if path.endswith('/demand') else {}


class PublisherTests(unittest.IsolatedAsyncioTestCase):
    def setup_publisher(self):
        api, hub = API(), SharedFrameHub()
        async def factory(offer, session_id):
            hub.subscribe(session_id)
            return Peer(), 'answer'
        heartbeat = dict(policy_revision=1, privacy_revision='privacy-1',
                         privacy_enforced=True, camera_connected=True, authorized_inspection=True)
        return CameraPublisher(api, 'robot-1', hub, lambda: heartbeat, factory), api, hub, heartbeat

    async def test_zero_viewers_creates_no_peer(self):
        publisher, api, hub, heartbeat = self.setup_publisher()
        await publisher.reconcile_once()
        self.assertEqual(publisher.peers, {})
        self.assertFalse(hub.transmitting)

    async def test_first_and_last_viewer_lifecycle(self):
        publisher, api, hub, heartbeat = self.setup_publisher()
        api.demand.update(transmission_required=True, sessions=[dict(id='a', offer_sdp='offer')])
        await publisher.reconcile_once()
        peer = publisher.peers['a']
        self.assertTrue(hub.transmitting)
        api.demand.update(transmission_required=False, sessions=[])
        await publisher.reconcile_once()
        self.assertTrue(peer.closed)
        self.assertFalse(hub.transmitting)
        self.assertTrue(heartbeat['authorized_inspection'])

    async def test_privacy_failure_closes_peer(self):
        publisher, api, hub, heartbeat = self.setup_publisher()
        api.demand.update(transmission_required=True, sessions=[dict(id='a', offer_sdp='offer')])
        await publisher.reconcile_once()
        peer = publisher.peers['a']
        heartbeat['privacy_enforced'] = False
        await publisher.reconcile_once()
        self.assertTrue(peer.closed)
        self.assertFalse(hub.transmitting)

    async def test_unbounded_lease_rejected(self):
        publisher, api, hub, heartbeat = self.setup_publisher()
        api.demand['lease_seconds'] = 3600
        with self.assertRaises(ValueError):
            await publisher.reconcile_once()
        self.assertFalse(hub.transmitting)

    async def test_delayed_demand_cannot_extend_an_expired_transmission_lease(self):
        from unittest.mock import patch
        publisher, api, hub, heartbeat = self.setup_publisher()
        api.demand.update(transmission_required=True, sessions=[dict(id='a', offer_sdp='offer')])
        with patch('publisher.time.monotonic', side_effect=[100.0, 116.0]):
            with self.assertRaises(ValueError):
                await publisher.reconcile_once()
        self.assertFalse(hub.transmitting)
        self.assertEqual(publisher.peers, {})

    async def test_watchdog_closes_without_successful_poll(self):
        publisher, api, hub, heartbeat = self.setup_publisher()
        api.demand.update(transmission_required=True, sessions=[dict(id='a', offer_sdp='offer')])
        await publisher.reconcile_once()
        peer = publisher.peers['a']
        publisher._lease_deadline = 0
        import asyncio
        guard = asyncio.create_task(publisher.watchdog())
        await asyncio.sleep(.02)
        publisher._stopping = True
        await guard
        self.assertTrue(peer.closed)
        self.assertFalse(hub.transmitting)

    def test_remote_cleartext_and_credential_origins_rejected(self):
        for origin in ['http://jetson.local', 'https://user:pass@example.com',
                       'https://example.com/path', 'file:///tmp/server']:
            with self.assertRaises(ValueError):
                CameraAPI(origin, 'secret')
        CameraAPI('http://127.0.0.1:8790', 'secret')
        CameraAPI('https://reinspect.example', 'secret')


class EvidenceUploadTests(unittest.IsolatedAsyncioTestCase):
    async def test_upload_is_explicit_bounded_and_scoped(self):
        api = CameraAPI('http://127.0.0.1:8790', 'not-a-real-token')
        calls = []
        async def send(method, path, body, content_type):
            calls.append((method, path, body, content_type))
            return {'image_available': True}
        api._send = send
        result = await api.upload_evidence('session/a', 'evidence/b', image_bytes=b'image-fixture',
            frame_id='frame-1', captured_at='2026-12-20T10:00:00+00:00')
        self.assertTrue(result['image_available'])
        self.assertEqual(calls[0][0], 'POST')
        self.assertIn('session%2Fa/evidence/evidence%2Fb/image', calls[0][1])
        self.assertIn(b'name="frame_id"', calls[0][2])
        self.assertIn(b'image-fixture', calls[0][2])
        with self.assertRaises(ValueError):
            await api.upload_evidence('s', 'e', image_bytes=b'x' * (2 * 1024 * 1024 + 1),
                frame_id='f', captured_at='now')
        with self.assertRaises(ValueError):
            await api.upload_evidence('s', 'e', image_bytes=b'x', frame_id='f\r\nbad', captured_at='now')
        self.assertEqual(len(calls), 1)
