"""Authenticated pull-based camera signaling client; no device access.

An existing AI service constructs CameraPublisher, supplies heartbeat metadata
and SharedFrameHub frames, and runs run(). No microphone or inference is owned.
"""
from __future__ import annotations
import asyncio
import json
import time
from urllib.parse import urlparse, quote
from urllib.request import Request


class CameraAPI:
    def __init__(self, origin, bearer_token):
        parsed = urlparse(origin)
        if (parsed.scheme not in ('https', 'http') or not parsed.hostname
                or parsed.username or parsed.password or parsed.query or parsed.fragment
                or parsed.path not in ('', '/')):
            raise ValueError('Use an explicit HTTP(S) application origin without credentials/path')
        if parsed.scheme != 'https' and parsed.hostname not in ('127.0.0.1', 'localhost', '::1'):
            raise ValueError('Remote camera signaling requires HTTPS')
        self.origin = origin.rstrip('/')
        self._token = bearer_token

    async def _send(self, method, path, body=None, content_type='application/json'):
        if not path.startswith('/api/v1/camera/'):
            raise ValueError('Camera client is restricted to its API namespace')
        def send():
            request = Request(self.origin + path, data=body, method=method,
                headers={'Authorization': 'Bearer ' + self._token, 'Content-Type': content_type})
            # Never redirect bearer credentials away from the configured origin.
            from urllib.request import build_opener, HTTPRedirectHandler
            class NoRedirect(HTTPRedirectHandler):
                def redirect_request(self, req, fp, code, msg, headers, newurl):
                    return None
            with build_opener(NoRedirect).open(request, timeout=4) as response:
                data = response.read(1024 * 1024 + 1)
                if len(data) > 1024 * 1024:
                    raise ValueError('Oversized camera API response')
                return json.loads(data)
        return await asyncio.to_thread(send)

    async def request(self, method, path, payload=None):
        return await self._send(method, path,
            None if payload is None else json.dumps(payload).encode())

    async def upload_evidence(self, session_id, request_id, *, image_bytes,
                              frame_id, captured_at, content_type='image/jpeg'):
        """One explicit request's redacted image; never a recording/upload loop.

        Supply the exact requested frame from an existing bounded evidence cache.
        No raw/unredacted frame is acquired here. The server revalidates authority.
        """
        if content_type not in ('image/jpeg', 'image/png') or not 0 < len(image_bytes) <= 2 * 1024 * 1024:
            raise ValueError('Evidence must be a JPEG/PNG no larger than 2 MiB')
        import uuid
        boundary = 'reinspect-' + uuid.uuid4().hex
        parts = []
        for name, value in [('frame_id', frame_id), ('captured_at', captured_at)]:
            value = str(value)
            if any(character in value for character in ['\r', '\n']):
                raise ValueError('Invalid evidence form field')
            parts.append(('--' + boundary + '\r\nContent-Disposition: form-data; name="'
                + name + '"\r\n\r\n' + value + '\r\n').encode())
        parts.extend([('--' + boundary + '\r\nContent-Disposition: form-data; name="file"; '
            'filename="evidence"\r\nContent-Type: ' + content_type + '\r\n\r\n').encode(),
            image_bytes, ('\r\n--' + boundary + '--\r\n').encode()])
        return await self._send('POST', '/api/v1/camera/publisher/sessions/' + component(session_id)
            + '/evidence/' + component(request_id) + '/image', b''.join(parts),
            'multipart/form-data; boundary=' + boundary)


def component(value):
    return quote(value, safe='')


class CameraPublisher:
    """Lease-controlled peer orchestrator; closes media without touching AI.

    peer_factory(offer_sdp, session_id) must return (peer, answer_sdp).
    evidence_handler(request) optionally returns a CameraEvidenceReceipt dict.
    heartbeat_provider() returns current, truthful CameraPublisherHeartbeat.
    """
    def __init__(self, api, robot_id, hub, heartbeat_provider, peer_factory,
                 evidence_handler=None):
        self.api, self.robot_id, self.hub = api, robot_id, hub
        self.heartbeat_provider, self.peer_factory = heartbeat_provider, peer_factory
        self.evidence_handler = evidence_handler
        self.peers = {}
        self._lease_deadline = 0.0
        self._stopping = False
        self._evidence_seen = set()

    @property
    def prefix(self):
        return '/api/v1/camera/publisher/robots/' + component(self.robot_id)

    async def close_media(self):
        peers, self.peers = self.peers, {}
        for session_id, peer in peers.items():
            self.hub.unsubscribe(session_id)
            await peer.close()

    async def watchdog(self):
        while not self._stopping:
            if time.monotonic() >= self._lease_deadline:
                await self.close_media()
            await asyncio.sleep(.25)

    async def reconcile_once(self):
        heartbeat = self.heartbeat_provider()
        await self.api.request('POST', self.prefix + '/heartbeat', heartbeat)
        demand_started = time.monotonic()
        demand = await self.api.request('GET', self.prefix + '/demand')
        # Never extend the lease beyond the backend maximum, even if malformed.
        lease = demand.get('lease_seconds', 0)
        if not isinstance(lease, (int, float)) or isinstance(lease, bool) or not 0 < lease <= 15:
            raise ValueError('Invalid bounded transmission lease')
        # Account for time spent receiving the response: a delayed response
        # must not grant a fresh transmission window after its lease elapsed.
        self._lease_deadline = demand_started + lease
        if time.monotonic() >= self._lease_deadline:
            await self.close_media()
            raise ValueError('Transmission demand expired in transit')
        revision = demand.get('privacy_revision')
        self.hub.set_policy(revision)
        eligible = (demand.get('transmission_required') is True
                    and heartbeat.get('privacy_enforced') is True
                    and heartbeat.get('camera_connected') is True
                    and heartbeat.get('authorized_inspection') is True
                    and heartbeat.get('privacy_revision') == revision
                    and heartbeat.get('policy_revision') == demand.get('policy_revision'))
        requested = demand.get('sessions', []) if eligible else []
        ids = {item['id'] for item in requested}
        for session_id in list(self.peers):
            if session_id not in ids:
                self.hub.unsubscribe(session_id)
                await self.peers.pop(session_id).close()
        for item in requested:
            session_id = item['id']
            if session_id not in self.peers and item.get('offer_sdp'):
                # Negotiation itself must fit the remaining demand lease.
                remaining = self._lease_deadline - time.monotonic()
                if remaining <= 0:
                    break
                peer, answer = await asyncio.wait_for(
                    self.peer_factory(item['offer_sdp'], session_id), min(8, remaining))
                if time.monotonic() >= self._lease_deadline:
                    await peer.close()
                    break
                self.peers[session_id] = peer
                await self.api.request('POST', '/api/v1/camera/publisher/sessions/'
                    + component(session_id) + '/answer', {'sdp': answer})
            for request in item.get('evidence_requests', []):
                request_id = request.get('id')
                if request_id in self._evidence_seen:
                    continue
                if self.evidence_handler:
                    receipt = await self.evidence_handler(request)
                    # A successful upload already acknowledges the request.
                    if receipt is None:
                        self._evidence_seen.add(request_id)
                        continue
                else:
                    receipt = {'evidence_request_id': request_id, 'status': 'failed',
                               'failure_reason': 'Secure local evidence capture adapter is not configured'}
                await self.api.request('POST', '/api/v1/camera/publisher/sessions/'
                    + component(session_id) + '/evidence-receipt', receipt)
                self._evidence_seen.add(request_id)
        if not ids:
            self._evidence_seen.clear()

    async def run(self):
        guard = asyncio.create_task(self.watchdog())
        try:
            while not self._stopping:
                try:
                    await self.reconcile_once()
                except Exception:
                    # Authentication, revocation, network and policy failure all
                    # fail closed. Caller may log a redacted error category only.
                    self._lease_deadline = 0
                    await self.close_media()
                await asyncio.sleep(2)
        finally:
            self._stopping = True
            guard.cancel()
            await asyncio.gather(guard, return_exceptions=True)
            await self.close_media()

    def stop(self):
        self._stopping = True
