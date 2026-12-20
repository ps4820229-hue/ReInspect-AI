import asyncio
import unittest
from shared_pipeline import RedactedFrame, SharedFrameHub


class SharedPipelineTests(unittest.IsolatedAsyncioTestCase):
    def hub(self):
        hub = SharedFrameHub(clock_ms=lambda: 10000)
        hub.set_policy('policy-1')
        return hub

    def frame(self, sequence=1, **changes):
        values = dict(image=object(), captured_at_ms=10000, sequence=sequence,
                      policy_revision='policy-1', privacy_applied=True)
        values.update(changes)
        return RedactedFrame(**values)

    async def test_no_subscribers_retains_no_frame(self):
        hub = self.hub()
        self.assertFalse(hub.transmitting)
        self.assertTrue(hub.publish_redacted(self.frame()))
        queue = hub.subscribe('new')
        self.assertTrue(queue.empty())

    async def test_shared_latest_frame_and_last_viewer_stop(self):
        hub = self.hub()
        a, b = hub.subscribe('a'), hub.subscribe('b')
        first, second = self.frame(), self.frame(2)
        hub.publish_redacted(first)
        hub.publish_redacted(second)
        self.assertEqual(a.qsize(), 1)
        self.assertIs(await hub.next_frame('a'), second)
        self.assertIs(await hub.next_frame('b'), second)
        hub.unsubscribe('a')
        self.assertTrue(hub.transmitting)
        hub.unsubscribe('b')
        self.assertFalse(hub.transmitting)
        # Acquisition/inference ownership is deliberately absent from this hub.

    async def test_privacy_staleness_replay_fail_closed(self):
        hub = self.hub()
        queue = hub.subscribe('a')
        for changes in [dict(privacy_applied=False), dict(policy_revision='old'),
                        dict(captured_at_ms=7000), dict(captured_at_ms=11000)]:
            self.assertFalse(hub.publish_redacted(self.frame(**changes)))
        self.assertTrue(queue.empty())
        self.assertTrue(hub.publish_redacted(self.frame()))
        self.assertFalse(hub.publish_redacted(self.frame()))
        hub.set_policy('policy-2')
        self.assertTrue(queue.empty())

    async def test_stale_during_queue_wait_cannot_be_returned(self):
        tick = [10000]
        hub = SharedFrameHub(clock_ms=lambda: tick[0])
        hub.set_policy('policy-1')
        hub.subscribe('a')
        hub.publish_redacted(self.frame())
        tick[0] = 14000
        with self.assertRaises(asyncio.TimeoutError):
            await hub.next_frame('a', timeout=.01)

    async def test_revoked_session_cannot_receive(self):
        hub = self.hub()
        hub.subscribe('a')
        hub.publish_redacted(self.frame())
        hub.unsubscribe('a')
        with self.assertRaises(PermissionError):
            await hub.next_frame('a')


if __name__ == '__main__':
    unittest.main()
