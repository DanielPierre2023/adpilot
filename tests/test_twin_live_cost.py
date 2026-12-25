import unittest
from unittest.mock import patch

from adpilot.providers import catalog
from adpilot.providers.video_router import WaveSpeedProvider


class TestLiveCost(unittest.TestCase):
    @patch.dict("os.environ", {"ADPILOT_LADDER": "{}"})
    def test_bill_started_seconds_per_request(self):
        for tier, duration, cost in [("standard", 3.01, .18), ("standard", 4, .18),
                                     ("standard", 4.001, .225), ("complex", 3.3, .40),
                                     ("complex", 4, .40), ("complex", 4.001, .50),
                                     ("simple", 3.5, .0525)]:
            self.assertEqual(catalog.usd("avatar", tier, duration), cost)
        durations = [3.5, 3.3, 3.567, 3.6, 3.6]
        self.assertAlmostEqual(sum(catalog.usd("avatar","standard",s) for s in durations), .90)

    def test_restrained_only_on_supported_provider(self):
        p = WaveSpeedProvider()
        with patch.object(p, "_upload", side_effect=["photo", "voice"]*3), \
                patch.object(p, "_submit_json") as post:
            for model, restrained, expected in [("heygen/avatar-iv", False, "medium"),
                                                ("heygen/avatar-iv", True, "low"),
                                                ("bytedance/omni-human-2.0", True, None)]:
                p.submit_twin_avatar(model, b"photo", "image/png", b"speech", "test",
                                     "9:16", "dummy", restrained=restrained)
                body = post.call_args.args[1]
                self.assertEqual(body.get("expressiveness"), expected)
                self.assertEqual(body["audio"], "voice")
                self.assertEqual(body["prompt"], "test")
