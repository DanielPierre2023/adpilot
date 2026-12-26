"""Private CPU framing and the server-side binding between a scene and its actual photo."""
import io
import os
import subprocess
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from PIL import Image

from adpilot import gallery
from adpilot.video import pipeline
from adpilot.twin import direction, framing, scripts


def record(mode="desk", image="ref"):
    return {"version": framing.VERSION, "mode": mode, "imageId": image}


class Framing(unittest.TestCase):
    @unittest.skipUnless(framing.available(), "requires the Linux CPU runtime")
    def test_isolated_worker_accepts_only_stills_and_never_prompts_from_no_subject(self):
        for fmt in ("WEBP", "PNG", "JPEG"):
            stream = io.BytesIO()
            Image.new("RGB", (192, 256)).save(stream, fmt)
            self.assertEqual(framing.profile("ref", stream.getvalue()), record("default"))
        self.assertEqual(framing.profile("ref", b"broken"), record("default"))
        self.assertIsNone(framing.analyze(b"x" * (framing._MAX_BYTES + 1)))

    def test_worker_outage_releases_slot_without_marking_analyzed_or_inheriting_credentials(self):
        with patch.dict(os.environ, VERY_PRIVATE="secret"), patch.object(framing, "available", return_value=True), \
                patch.object(subprocess, "run", side_effect=[
                    subprocess.TimeoutExpired("worker", 12), OSError(), SimpleNamespace(stdout=b"not json"),
                    SimpleNamespace(stdout=b'{"mode":"outside-list"}'),
                    SimpleNamespace(stdout=b'{"mode":"desk","face":[0,0,1,1],"props":["tablet"]}'),
                ]) as runner:
            for _ in range(4):
                self.assertIsNone(framing.profile("ref", b"image"))
            self.assertEqual(framing.profile("ref", b"image"), record())
            self.assertNotIn("VERY_PRIVATE", runner.call_args.kwargs["env"])
            self.assertEqual(runner.call_args.kwargs["input"], b"image")
            self.assertNotIn("image", runner.call_args.args[0])

    def test_no_access_to_foreign_media(self):
        target = {"framing": record()}
        with patch.object(pipeline, "_owned", return_value=False), patch.object(gallery, "load_image") as read, \
                patch.object(framing, "analyze") as analyze:
            framing.attach(target, "other", "ref")
            self.assertNotIn("framing", target)
            read.assert_not_called()
            analyze.assert_not_called()

    def test_manual_wins_and_user_cannot_inject_metadata(self):
        scene = scripts._clean_scenes([{"text": "Bună", "direction": "wide",
                                        "render": {"framing": record()}}])[0]
        self.assertIsNone(scene["render"])
        scene["render"] = {}
        with patch.object(framing, "analyze") as run:
            framing.pin(scene, {"portraitId": "ref"}, "ref", b"pixels")
            run.assert_not_called()
            self.assertEqual(scene["render"], {})
        scene["render"]["framing"] = record()
        self.assertEqual(direction.mode(scene, {"portraitId": "ref"}), "wide")

    def test_automatic_hints_use_current_ready_image_only(self):
        for cached in (None, record(image="old"), dict(record(), version=0), record("bad")):
            scene = {"lookId": "ref", "render": {}}
            look = {"imageId": "ref", "prompt": "podcast", "framing": cached}
            twin = {"portraitId": "different", "looks": [look]}
            with patch.object(framing, "analyze", return_value={"mode": "close"}) as analyze:
                framing.pin(scene, twin, "ref", b"pixels")
                analyze.assert_called_once_with(b"pixels")
            self.assertEqual(scene["render"]["framing"], record("close"))
            self.assertEqual(direction.mode(scene, twin), "close")
            self.assertIsNone(direction.pinned(dict(scene, lookId="another"), twin))
            look["status"] = "failed"
            with patch.object(framing, "analyze") as analyze:
                framing.pin(dict(scene, render={}), twin, "ref", b"pixels")
                analyze.assert_not_called()

    def test_no_rebilling_as_background_profile_arrives_or_changes(self):
        for language in ("ro-RO", "en", "de", "el", "fr"):
            for rung in ("standard", "premium"):
                rec = dict(rung=rung, language=language)
                scene = dict(text="Bună", render={"videoId": "paid"})
                twin = {"portraitId": "ref"}
                with patch.object(framing, "analyze") as run:
                    scene["render"]["hash"] = scripts.scene_hash(rec, scene, twin)
                    twin["framing"] = dict(record("cafe"), landmarks="private")
                    self.assertTrue(scripts._matches(rec, scene, twin))
                    new = dict(scene, render={})
                    framing.pin(new, twin, "ref", b"pixels")
                    self.assertEqual(new["render"]["framing"], record("cafe"))
                    self.assertIn("cup", direction.prompt(new, language, twin))
                    new["render"].update(hash=scripts.scene_hash(rec, new, twin), videoId="new")
                    self.assertNotEqual(scene["render"]["hash"], new["render"]["hash"])
                    twin["framing"] = record("wide")
                    self.assertTrue(scripts._matches(rec, new, twin))
                    run.assert_not_called()

    def test_ambiguous_frame_keeps_pose_and_ignores_label(self):
        scene = {"lookId": "ref", "render": {"framing": record("default")}}
        twin = {"looks": [{"imageId": "ref", "prompt": "podcast private text"}]}
        for language in ("ro", "en"):
            for model in ("heygen/avatar-iv", "bytedance/omni-human-2.0"):
                cue = direction.prompt(scene, language, twin, model=model)
                self.assertIn("existing pose", cue)
                self.assertNotIn("private", cue)
                self.assertNotIn("microphone", cue)
                self.assertNotIn("gesture", cue)

    def test_deploy_probe_needs_successful_isolated_worker(self):
        with patch.object(framing, "_run", return_value=None) as run:
            self.assertFalse(framing.healthy())
            run.assert_called_once_with(b"", "--check")
        if framing.available():
            self.assertTrue(framing.healthy())
