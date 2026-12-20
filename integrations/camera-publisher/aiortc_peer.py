"""Optional video-only, non-trickle WebRTC answer adapter.

No default STUN/TURN service is contacted. Supply reviewed deployment ICE
servers explicitly if needed. No RTSP, MJPEG or unauthenticated media endpoint.
"""
from aiortc import RTCPeerConnection, RTCSessionDescription, RTCConfiguration
from webrtc_track import SharedPipelineVideoTrack


def peer_factory(hub, *, ice_servers=None):
    async def create(offer_sdp, session_id):
        peer = RTCPeerConnection(RTCConfiguration(iceServers=ice_servers or []))
        try:
            # Reject audio and data channels rather than silently negotiate them.
            media = [line for line in offer_sdp.splitlines() if line.startswith('m=')]
            if len(media) != 1 or not media[0].startswith('m=video '):
                raise ValueError('Exactly one video media section is required')
            await peer.setRemoteDescription(RTCSessionDescription(sdp=offer_sdp, type='offer'))
            peer.addTrack(SharedPipelineVideoTrack(hub, session_id))
            await peer.setLocalDescription(await peer.createAnswer())
            return peer, peer.localDescription.sdp
        except BaseException:
            hub.unsubscribe(session_id)
            await peer.close()
            raise
    return create
