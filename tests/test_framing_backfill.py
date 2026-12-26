"""Unmetered cron backfill. No service credentials, model or network needed."""
import os
import time
import unittest
from unittest.mock import patch

import httpx

from adpilot.twin import backfill


class BackfillTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, ADPILOT_ENV="production", ADPILOT_BACKEND_KEY="test"))
        self.enterContext(patch.object(backfill, "_next_check", 0.0))
        self.runtime = self.enterContext(patch.object(backfill.framing, "available", return_value=True))
        self.profile = self.enterContext(patch.object(backfill.framing, "profile"))
        self.profile.return_value = {"version": 1, "imageId": "image0001", "mode": "default",
                                     "boxes": ["must not be persisted"]}
        self.store = self.enterContext(patch.object(backfill, "_store"))
        self.db = self.store.return_value
        self.db.backend_key = "test"
        self.db._site_url.return_value = "https://internal.invalid"
        self.claim = {"wait": 0, "ticket": {"generation": 1, "slot": -1, "id": "row",
                                            "revision": 1.0, "imageId": "image0001"}}
        self.db._mutation.return_value = self.claim
        self.requests = []
        self.response = httpx.Response(200, content=b"test image")

        def serve(request):
            self.requests.append(request)
            return self.response

        self.db._client = httpx.Client(transport=httpx.MockTransport(serve))
        self.addCleanup(self.db._client.close)
        self.deadline = time.time() + 25

    def test_only_staging_or_production_and_enough_time(self):
        for env in ({"ADPILOT_ENV": "dev"}, {"ADPILOT_BACKEND_KEY": ""}):
            with patch.dict(os.environ, env):
                backfill.run_idle(self.deadline)
        backfill.run_idle(time.time() + 20)
        self.runtime.return_value = False
        backfill.run_idle(self.deadline)
        self.store.assert_not_called()

    def test_staging_uses_internal_media_and_only_coarse_fields(self):
        with patch.dict(os.environ, ADPILOT_STAGE="staging"):
            backfill.run_idle(self.deadline)
        self.assertEqual(len(self.requests), 1)
        self.assertEqual(str(self.requests[0].url), "https://internal.invalid/getImage?id=image0001")
        self.assertEqual(self.requests[0].headers["x-adpilot-key"], "test")
        self.profile.assert_called_once_with("image0001", b"test image")
        self.assertEqual(self.db._mutation.call_count, 2)
        self.db._mutation.assert_called_with("framing:finish", {
            "ticket": self.claim["ticket"],
            "result": {"version": 1, "imageId": "image0001", "mode": "default"},
        })

    def test_completed_pass_honors_cooldown(self):
        self.db._mutation.return_value = {"ticket": None, "wait": 3600}
        backfill.run_idle(self.deadline)
        backfill.run_idle(self.deadline)
        self.db._mutation.assert_called_once_with("framing:claim")
        self.assertFalse(self.requests)

    def test_does_not_follow_redirect_or_expose_key(self):
        self.response = httpx.Response(302, headers={"Location": "https://other.invalid"})
        backfill.run_idle(self.deadline)
        self.assertEqual(len(self.requests), 1)
        self.profile.assert_not_called()
        self.assertIsNone(self.db._mutation.call_args.args[1]["result"])

    def test_does_not_decode_oversize_or_infer_after_deadline(self):
        with patch.object(backfill.framing, "_MAX_BYTES", 3):
            backfill.run_idle(self.deadline)
        self.profile.assert_not_called()
        self.assertIsNone(self.db._mutation.call_args.args[1]["result"])

    def test_wrong_image_not_committed(self):
        self.profile.return_value = {"version": 1, "imageId": "wrong0001", "mode": "wide"}
        backfill.run_idle(self.deadline)
        self.assertIsNone(self.db._mutation.call_args.args[1]["result"])

    def test_failure_does_not_fail_cron_or_log_payload(self):
        self.db._mutation.side_effect = RuntimeError("sensitive image or credentials")
        with patch.object(backfill._log, "warning") as warn:
            backfill.run_idle(self.deadline)
        warn.assert_called_once_with("Framing backfill deferred (%s)", "RuntimeError")
        self.assertNotIn("sensitive", str(warn.call_args))
        self.assertFalse(self.requests)
