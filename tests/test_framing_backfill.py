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


def page(**kwargs):
    return dict({"current": 0, "pending": 0, "neutral": 0, "blocked": 0, "unverified": 0, "cursor": None},
                **kwargs)


class CoverageTests(unittest.TestCase):
    def setUp(self):
        from unittest.mock import Mock
        self.db = Mock(backend_key="local")
        self.enterContext(patch.object(backfill, "_store", return_value=self.db))
        self.enterContext(patch.object(backfill.framing, "profile", side_effect=AssertionError("unexpected analysis")))
        self.db._client = httpx.Client(transport=httpx.MockTransport(self.reject_read))
        self.addCleanup(self.db._mutation.assert_not_called)

    def reject_read(self, request):
        self.fail("coverage must not read any photo")

    def test_paged_counts_include_neutral_but_no_identifiers(self):
        from unittest.mock import call
        self.db._query.side_effect = [page(current=3.0, neutral=1, cursor="internal", unverified=1),
                                     page(current=2, neutral=1, accountId="private")]
        self.assertEqual(backfill.coverage(), {"status": "complete", "current": 5, "neutral": 2, "pending": 0,
                                               "blocked": 0, "unverified": 1})
        self.assertEqual(self.db._query.call_args_list, [
            call("framing:coverage", {"cursor": None}), call("framing:coverage", {"cursor": "internal"})])

    def test_pending_on_final_page(self):
        self.db._query.side_effect = [page(current=4, cursor="next"), page(pending=1)]
        self.assertEqual(backfill.coverage()["status"], "pending")

    def test_blocked_never_counts_as_complete(self):
        self.db._query.return_value = page(current=10, blocked=1)
        self.assertEqual(backfill.coverage()["status"], "blocked")

    def test_no_verified_images_is_distinct_from_complete(self):
        self.db._query.return_value = page(unverified=5)
        self.assertEqual(backfill.coverage()["status"], "empty")

    def test_time_budget_cannot_certify_a_partial_report(self):
        self.db._query.return_value = page(current=3, cursor="next")
        with patch.object(backfill.time, "monotonic", side_effect=[100, 101, 106]):
            self.assertEqual(backfill.coverage(), {"status": "partial"})
        self.db._query.assert_called_once()

    def test_invalid_page_and_cursor_do_not_leak_or_pass(self):
        for bad in (page(cursor="loop"), page(neutral=2, current=1), page(blocked=-1),
                    page(pending=0.1), page(current=True), {"current": 5}, None):
            with self.subTest(page=bad), patch.object(backfill._log, "warning"):
                self.db._client = httpx.Client(transport=httpx.MockTransport(self.reject_read))
                self.db._query.return_value = bad
                self.assertEqual(backfill.coverage(), {"status": "unavailable"})

    def test_missing_auth_does_not_send_request(self):
        self.db.backend_key = ""
        self.assertEqual(backfill.coverage(), {"status": "unavailable"})
        self.db._query.assert_not_called()

    def test_no_sensitive_error_details(self):
        self.db._query.side_effect = RuntimeError("private content")
        with patch.object(backfill._log, "warning") as warn:
            self.assertEqual(backfill.coverage(), {"status": "unavailable"})
        warn.assert_called_once_with("Framing coverage unavailable (%s)", "RuntimeError")


class ScheduleTests(unittest.TestCase):
    def test_regular_idle_ticks_and_periodic_busy_fallback_after_response(self):
        from unittest.mock import Mock
        for result, minute, expected in [({"ran": 0}, 19, True), ({"ran": 1}, 19, False),
                                         ({"skipped": 1}, 19, False), ({"ran": 3}, 20, True)]:
            background = Mock()
            with self.subTest(minute=minute, result=result), patch.object(backfill, "run_idle") as run:
                backfill.schedule(background, result, minute*60 + 12)
                run.assert_not_called()
                if expected:
                    background.add_task.assert_called_once_with(backfill._after_jobs)
                    with patch.object(backfill.time, "time", return_value=2000):
                        background.add_task.call_args.args[0]()
                    run.assert_called_once_with(2025)
                else:
                    background.add_task.assert_not_called()
