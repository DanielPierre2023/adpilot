"""A retry may resume a provider job, but must never repeat an uncertain POST."""
from contextlib import ExitStack, contextmanager
from copy import deepcopy
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from adpilot import gallery, twin
from adpilot.providers import catalog, video_router as vr
from adpilot.twin import scripts as ts


class WorkerStopped(BaseException):
    """Simulate a worker disappearing without running its exception handler."""


class SubmissionSafety(unittest.TestCase):
    kinds = ("speech", "avatar", "broll")

    @contextmanager
    def worker(self, kind):
        self.ctx = SimpleNamespace(account_id="account", payload={"script_id": "script", "sequence": 2},
                                   id="job", progress=Mock(), attempt=1)
        scene = dict(text="Bună ziua!", lookId="portrait", broll="Peisaj",
                     render=dict(audioId="speech", seconds=8, videoId="video"))
        self.saved = dict(id="script", jobId="job", renderSeq=2, status="rendering", language="ro",
                          rung="standard", scenes=[scene],
                          render=dict(stage="scene", scene=0, step=kind, used={}, usd=0.0))
        self.provider = Mock()
        self.provider.cost_usd.return_value = .25
        self.provider.poll.return_value = vr.PollResult("pending")
        self.receipt = vr.Submitted("wavespeed", "model", "prediction", 8)

        def persist(rec, sid, aid):
            self.saved = deepcopy(rec)

        with ExitStack() as stack:
            def mock(obj, name, **kwargs):
                return stack.enter_context(patch.object(obj, name, **kwargs))

            mock(ts, "get", side_effect=lambda *args: deepcopy(self.saved))
            self.write = mock(ts, "_put", side_effect=persist)
            self.settle = mock(ts, "_settle", return_value=0)
            for obj, name, result in [
                (ts, "_provider", self.provider), (vr, "house_key", "mock"),
                (twin, "get", dict(status="ready")), (twin, "face_image_id", "portrait"),
                (twin, "speech_cost_usd", .25), (ts, "_matches", False),
                (ts, "spoken_text", scene["text"]), (ts, "_broll_eligible", True),
                (ts.pl, "_aid", "account"), (ts.pl, "_owned", True), (ts.pl, "_house_budget_ok", True),
                (catalog, "usd", .25), (catalog, "pick", SimpleNamespace(id="model", max_s=30)),
                (gallery, "load_audio", b"speech"), (gallery, "load_image", bytes.fromhex("ffd8ff")),
                (ts, "scene_hash", "hash"), (ts, "_owned_scene", True),
                (ts, "_assemble_all", {}), (ts, "_composition", "composition"),
            ]:
                mock(obj, name, return_value=result)
            self.spend = mock(ts.pl, "_record_spend")
            speech = mock(twin, "submit_speech")
            request = dict(speech=speech, avatar=self.provider.submit_twin_avatar, broll=self.provider.submit)[kind]
            request.return_value = self.receipt
            yield request

    def test_lost_response_or_worker_never_replays_a_paid_request(self):
        for kind in self.kinds:
            for failure in (TimeoutError, WorkerStopped):
                with self.subTest(kind=kind, failure=failure), self.worker(kind) as request:
                    steps_at_dispatch = []

                    def lost(*args):
                        steps_at_dispatch.append(self.saved["render"]["step"])
                        raise failure("private provider details")

                    request.side_effect = lost
                    expected = WorkerStopped if failure is WorkerStopped else ts.jobs.PermanentError
                    with self.assertRaises(expected):
                        ts.run_render(self.ctx)
                    self.assertEqual(steps_at_dispatch, [kind + "_submitting"])
                    for self.ctx.attempt in (2, 3, 4):
                        with self.assertRaises(ts.jobs.PermanentError):
                            ts.run_render(self.ctx)
                    self.assertEqual(self.saved["status"], "failed")
                    self.assertIn("Check its status", self.saved["error"])
                    self.assertNotIn("private provider details", self.saved["error"])
                    self.assertFalse(self.saved["render"]["used"])
                    self.assertEqual(self.saved["render"]["usd"], 0)
                    self.assertEqual(self.settle.call_count, 1)
                    self.assertFalse(self.settle.call_args.kwargs["ok"])
                    self.spend.assert_not_called()
                    request.assert_called_once()

    def test_accepted_jobs_resume_by_reference_and_account_once(self):
        failures = {"none": ts.jobs.Reschedule, "receipt_write": OSError,
                    "spend": WorkerStopped, "progress": WorkerStopped}
        for kind in self.kinds:
            for failure, expected in failures.items():
                with self.subTest(kind=kind, failure=failure), self.worker(kind) as request:
                    if failure == "receipt_write":
                        persist = self.write.side_effect

                        def transient(*args):
                            if self.write.call_count == 2:
                                raise OSError("transient store failure")
                            persist(*args)

                        self.write.side_effect = transient
                    if failure == "spend":
                        self.spend.side_effect = WorkerStopped
                    if failure == "progress":
                        self.ctx.progress.side_effect = WorkerStopped
                    with self.assertRaises(expected):
                        ts.run_render(self.ctx)
                    self.ctx.progress.side_effect = None
                    self.ctx.attempt = 2
                    with self.assertRaises(ts.jobs.Reschedule):
                        ts.run_render(self.ctx)
                    self.provider.poll.assert_called_once_with(self.receipt, "mock")
                    request.assert_called_once()
                    self.spend.assert_called_once_with("account", .25)
                    self.assertEqual(self.saved["render"]["used"], {kind: 1})
                    self.assertEqual(self.saved["render"]["usd"], .25)
                    self.settle.assert_not_called()

    def test_outage_after_acceptance_leaves_a_durable_stop(self):
        with self.worker("speech") as request:
            persist = self.write.side_effect

            def outage(*args):
                self.write.side_effect = OSError("store unavailable")
                return self.receipt

            request.side_effect = outage
            with self.assertRaises(OSError):
                ts.run_render(self.ctx)
            self.write.side_effect = persist
            self.ctx.attempt = 2
            with self.assertRaisesRegex(ts.jobs.PermanentError, "Check its status"):
                ts.run_render(self.ctx)
            request.assert_called_once()
            self.spend.assert_called_once_with("account", .25)
            self.assertEqual(self.saved["status"], "failed")

    def test_write_failure_before_dispatch_allows_safe_retry(self):
        with self.worker("avatar") as request:
            persist = self.write.side_effect

            def transient(*args):
                if self.write.call_count == 1:
                    raise OSError("store unavailable")
                persist(*args)

            self.write.side_effect = transient
            with self.assertRaises(OSError):
                ts.run_render(self.ctx)
            request.assert_not_called()
            self.assertEqual(self.saved["render"]["step"], "avatar")
            self.ctx.attempt = 2
            with self.assertRaises(ts.jobs.Reschedule):
                ts.run_render(self.ctx)
            request.assert_called_once()
            self.spend.assert_called_once()

    def test_known_rejection_skips_only_optional_cutaways(self):
        for kind in self.kinds:
            with self.subTest(kind=kind), self.worker(kind) as request:
                request.side_effect = vr.ProviderRejected("refused")
                if kind == "broll":
                    self.assertEqual(ts.run_render(self.ctx)["status"], "ready")
                    self.assertEqual(self.saved["scenes"][0]["render"]["hash"], "hash")
                else:
                    with self.assertRaisesRegex(ts.jobs.PermanentError, "engine refused"):
                        ts.run_render(self.ctx)
                    self.assertEqual(self.saved["status"], "failed")
                self.assertEqual(self.settle.call_args.kwargs["ok"], kind == "broll")
                request.assert_called_once()
                self.spend.assert_not_called()
