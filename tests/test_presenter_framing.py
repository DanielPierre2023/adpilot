"""Exercise the stand-alone presenter path without a paid submission."""
from contextlib import ExitStack
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from adpilot import entitlements, gallery, jobs
from adpilot.providers import video_router as vr
from adpilot.twin import framing
from adpilot.video import casting, presenter, tts


class PresenterFraming(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)

        def mock(module, name, value=None):
            return stack.enter_context(patch.object(module, name, return_value=value))

        self.engine = vr.WaveSpeedProvider()
        self.context = SimpleNamespace(progress=Mock(), attempt=1)
        self.models = [self.engine.AVATAR_MODEL, self.engine.AVATAR_FALLBACK]
        self.image = b"RIFF1234WEBPprivate image"
        self.receipt = (200, {"code": 200, "data": {"id": "request1"}})
        self.store = Mock()
        self.owned = mock(presenter.pl, "_owned", True)
        self.load = mock(gallery, "load_image", self.image)
        self.synth = mock(tts, "synth", b"speech")
        mock(presenter, "_provider", self.engine)
        mock(presenter, "_seconds_of", 4)
        mock(presenter.pl, "_store", self.store)
        mock(presenter.pl, "_put_meta")
        mock(presenter.pl, "_house_budget_ok", True)
        self.spend = mock(presenter.pl, "_record_spend")
        mock(presenter.pl, "_save")
        mock(entitlements, "reserve", SimpleNamespace(id="reserved", units=1, credits=2))
        mock(jobs, "enqueue", {"id": "job"})
        mock(vr, "house_key", "mock")
        mock(self.engine, "avatar_chain", self.models)
        mock(self.engine, "_upload", "https://media.invalid/example")
        self.send = mock(vr, "_http", self.receipt)
        self.analyze = mock(framing, "analyze", {"private": "do not send"})
        self.hint = mock(framing, "presenter_hint", "Keep hands in frame.")

    def queue(self, note="", cast=None, tier="standard"):
        presenter.start({"id": "doc"}, "tenant", image_id="photo123", script="Bună ziua tuturor!",
                        voice="warm", prompt=note, cast_id=cast, tier=tier)
        _, rid, rec, owner = self.store.put_record.call_args.args
        self.assertEqual(owner, "tenant")
        return dict(rec, id=rid)

    def submit(self, rec):
        with self.assertRaises(jobs.Reschedule):
            presenter._tick(self.context, rec, "tenant")
        return self.send.call_args.kwargs["json_body"]["prompt"]

    def test_owned_upload_is_analyzed_once_across_engine_fallback(self):
        rec = self.queue("  ")
        self.analyze.assert_not_called()
        self.send.side_effect = [vr.ProviderRejected("refused"), self.receipt]
        cue = self.submit(rec)
        self.owned.assert_called_once_with("photo123", "tenant")
        self.analyze.assert_called_once_with(self.image)
        self.hint.assert_called_once_with(self.analyze.return_value)
        self.assertEqual(cue, presenter._direction("Keep hands in frame."))
        self.assertNotIn("do not send", repr(rec))
        self.assertNotIn("private image", cue)
        self.assertEqual(len(self.send.call_args_list), 2)
        for request, model in zip(self.send.call_args_list, self.models):
            self.assertTrue(request.args[1].endswith(model))
            self.assertEqual(request.kwargs["json_body"]["prompt"], cue)
        self.synth.assert_called_once()
        self.spend.assert_called_once()

    def test_poll_retry_uses_the_recorded_direction(self):
        rec = self.queue()
        first = self.submit(rec)
        with patch.object(self.engine, "poll", return_value=vr.PollResult("failed")), \
                self.assertRaises(jobs.Reschedule):
            presenter._tick(self.context, rec, "tenant")
        self.hint.return_value = "Different direction"
        self.assertEqual(self.submit(rec), first)
        self.analyze.assert_called_once()
        self.assertEqual(self.owned.call_count, 2)

    def test_explicit_note_and_preexisting_jobs_stay_unchanged(self):
        note = "Please look to the left. " * 50
        rec = self.queue(note)
        self.assertEqual(self.submit(rec), presenter._direction(note))
        rec = self.queue()
        rec["presenter"].pop("autoFrame", None)
        self.assertEqual(self.submit(rec), presenter._direction(""))
        self.analyze.assert_not_called()

    def test_shared_cast_does_not_run_per_tenant_analysis(self):
        self.owned.return_value = False
        rec = self.queue(cast="cast123")
        with patch.object(casting, "get_house", return_value={"id": "cast123"}), \
                patch.object(casting, "face_ok", return_value=True):
            self.assertEqual(self.submit(rec), presenter._direction(""))
        self.analyze.assert_not_called()

    def test_unowned_upload_stops_before_read_analysis_or_speech(self):
        self.owned.return_value = False
        with self.assertRaises(jobs.PermanentError):
            presenter._tick(self.context, self.queue(), "tenant")
        for call in (self.load, self.analyze, self.synth, self.send, self.spend):
            call.assert_not_called()

    def test_uncertain_frame_or_analyzer_error_keeps_default(self):
        self.hint.return_value = ""
        self.assertEqual(self.submit(self.queue()), presenter._direction(""))
        self.analyze.side_effect = ValueError("private diagnostic")
        with patch.object(presenter._log, "warning") as warn:
            self.assertEqual(self.submit(self.queue()), presenter._direction(""))
        warn.assert_called_once_with("Presenter framing unavailable: %s", "ValueError")
        self.assertNotIn("private diagnostic", str(warn.call_args))

    def test_provider_bound_and_premium_model(self):
        self.models[:] = [self.engine.AVATAR_PREMIUM]
        self.hint.return_value = "Steady. " * 300
        cue = self.submit(self.queue(tier="premium"))
        self.assertLessEqual(len(cue), 1000)
        self.assertTrue(self.send.call_args.args[1].endswith(self.engine.AVATAR_PREMIUM))
