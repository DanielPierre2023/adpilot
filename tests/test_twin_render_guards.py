"""Reservation and cache decisions must survive a new render and worker resumes."""
from contextlib import ExitStack
from io import BytesIO
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import wave

from adpilot import entitlements, gallery, twin
from adpilot.twin import scripts as ts


class RenderGuards(unittest.TestCase):
    def setUp(self):
        self.twin = dict(status="ready", voice=dict(status="ready", rung="economy", createdAt=200),
                         consent=dict(audioId="voice", verifiedAt=50))
        self.rec = dict(id="script", language="ro", status="ready", createdAt=50, rung="economy",
                        render={"startedAt": 100}, scenes=[])

    def queue(self):
        with ExitStack() as stack:
            for module, name, result in [
                (twin, "_key", "mock"), (twin, "face_image_id", "portrait"),
                (ts.pl, "_owned", True), (ts.pl, "_house_budget_ok", True),
                (entitlements, "reserve", SimpleNamespace(id="reserved")),
                (ts, "_provider", SimpleNamespace(cost_usd=lambda *_: .2)),
                (ts, "_put", None), (ts, "_wake_render", None),
                (ts.jobs, "enqueue", {"id": "job"}),
            ]:
                stack.enter_context(patch.object(module, name, return_value=result))
            return ts.start_render("account", self.rec, self.twin)

    def test_legacy_age_does_not_reset_on_queue_or_retry(self):
        scene = dict(id="s", lookId="portrait", text="Bună dimineața! Mă plimb prin Micro 3.")
        self.rec["scenes"] = [scene]
        scene["render"] = dict(videoId="old", audioId="old-voice",
                               hash=ts.scene_hash(self.rec, scene, self.twin, legacy=True))
        self.assertFalse(ts._matches(self.rec, scene, self.twin))
        for _ in range(2):
            queued = self.queue()
            self.assertFalse(queued["estimate"]["scenes"][0]["reused"])
            saved = self.rec["scenes"][0]
            self.assertFalse(ts._matches(self.rec, saved, self.twin))
            self.assertTrue(ts._matches(self.rec, saved, dict(self.twin, voice={"createdAt": 90})))
            self.rec.update(status="failed")

    def test_only_reserved_cutaway_can_run_and_only_if_it_fits(self):
        self.rec["scenes"] = [dict(id=str(n), text="Bună " * n, broll="Peisaj") for n in (16, 20)]
        result = self.queue()
        self.assertEqual([x["seconds"] for x in result["estimate"]["scenes"]], [6, 8])
        for sc in self.rec["scenes"]:
            sc["render"] = dict(audioId="take", videoId="padded", seconds=8.)
        with patch.object(ts.pl, "_owned", return_value=True), patch.object(gallery, "load_audio") as read:
            self.assertFalse(ts._broll_eligible(self.rec, 0, "account"))
            read.assert_not_called()
            for duration, fits in [(6.5, False), (7, True), (8, True)]:
                buf = BytesIO()
                with wave.open(buf, "wb") as stream:
                    stream.setparams((1, 2, 8000, 0, "NONE", "PCM"))
                    stream.writeframes(bytes(int(16000 * duration)))
                read.return_value = buf.getvalue()
                self.assertEqual(ts._broll_eligible(self.rec, 1, "account"), fits)
            with patch.dict(self.rec["reservations"], broll=None):
                self.assertFalse(ts._broll_eligible(self.rec, 1, "account"))
            self.rec["render"]["used"] = {"broll": 1}
            self.assertFalse(ts._broll_eligible(self.rec, 1, "account"))
            self.assertEqual(read.call_count, 3)

    def test_worker_preserves_the_saved_look_format_and_narration(self):
        from unittest.mock import Mock
        from adpilot.providers import video_router as vr

        provider = Mock()
        provider.submit_twin_avatar.return_value.to_dict.return_value = {"mock": True}
        ctx = SimpleNamespace(account_id="account", payload={"script_id": "script"},
                              id="job", progress=Mock(), attempt=1)
        self.rec.update(status="rendering", scenes=[dict(text="Bună", lookId="portrait",
                                                         render=dict(audioId="speech", seconds=3.6))])
        with ExitStack() as stack:
            for module, name, result in [
                (ts, "get", self.rec), (twin, "get", self.twin),
                (ts, "_provider", provider), (vr, "house_key", "mock"),
                (ts.pl, "_aid", "account"), (ts.pl, "_owned", True),
                (ts.pl, "_house_budget_ok", True), (ts.pl, "_record_spend", None),
                (twin, "face_image_id", "portrait"), (gallery, "load_audio", b"speech"),
                (ts, "_put", None),
            ]:
                stack.enter_context(patch.object(module, name, return_value=result))
            for image, mime in [(b"RIFF1234WEBP", "image/webp"), (bytes.fromhex("ffd8ff"), "image/jpeg"),
                                (bytes.fromhex("89504e47"), "image/png")]:
                self.rec["render"] = dict(stage="scene", step="avatar", scene=0)
                with patch.object(gallery, "load_image", return_value=image), self.assertRaises(ts.jobs.Reschedule):
                    ts.run_render(ctx)
                self.assertEqual(provider.submit_twin_avatar.call_args.args[1:4], (image, mime, b"speech"))
            self.assertEqual(provider.submit_twin_avatar.call_count, 3)
