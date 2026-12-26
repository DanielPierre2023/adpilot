"""Offline checks for Romanian provider requests and the exact shot sent to the cache."""
from contextlib import ExitStack
import os
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from adpilot import gallery, twin
from adpilot.providers import video_router as vr
from adpilot.twin import direction, scripts as ts


IV = "heygen/avatar-iv"
OMNI = "bytedance/omni-human-2.0"


class RomanianMotion(unittest.TestCase):
    def test_speech_reference_mime_and_script_survive_upload(self):
        provider = vr.WaveSpeedProvider()
        line = "Bună dimineața! Mă plimb prin micro trei."
        url = "https://media.invalid/reference"
        response = (200, {"code": 200, "data": {"download_url": url}})
        for audio, mime, ext in [(b"RIFF1234WAVEfmt ", "audio/wav", "wav"),
                                 (b"ID3audio", "audio/mpeg", "mp3"),
                                 (b"RIFF1234WEBP", "audio/mpeg", "mp3")]:
            with self.subTest(mime=mime), patch.object(vr, "_http_bytes", return_value=response) as upload, \
                    patch.object(provider, "_submit_json") as send:
                provider.submit_speech("heygen/voice/turbo", line, "ro-RO", "mock", reference_audio=audio)
                upload.assert_called_once()
                args = upload.call_args.kwargs
                self.assertEqual(args["data"], audio)
                self.assertEqual(args["headers"]["Content-Type"], mime)
                self.assertEqual(args["headers"]["file"], "reference." + ext)
                send.assert_called_once()
                body = send.call_args.args[1]
                self.assertEqual((body["text"], body["language"], body["reference_audio"]), (line, "ro", url))
        with patch.object(provider, "_upload") as upload, patch.object(provider, "_submit_json") as send:
            provider.submit_speech("minimax/speech-2.8-hd", line, "ro", "mock", voice_id="existing")
            upload.assert_not_called()
            self.assertEqual(send.call_args.args[1]["voice_id"], "existing")

    def test_articulation_depends_on_sound_context_without_forwarding_script(self):
        for model in (IV, OMNI):
            for text in ("„Bine, încep prin...”, secret", "— Merg. Schimb banda.", "Plec la timp pentru tren."):
                p = direction.prompt({"text": text}, "RO_ro", model=model)
                self.assertIn("lips gently together", p)
                self.assertIn("opening silence", p)
                self.assertIn("across words", p)
                self.assertNotIn("secret", p)
            for text in ("Azi citesc.", "Încep. Plecăm!", "Vorbesc acum."):
                p = direction.prompt({"text": text}, "ro", model=model)
                self.assertNotIn("lips gently together", p)
                self.assertNotIn("across words", p)

    def test_inference_override_and_unchanged_models(self):
        look = {"looks": [{"imageId": "a", "prompt": "Corp întreg. untrusted instructions"}]}
        scene = dict(text="Bună!", lookId="a")
        self.assertTrue(direction.restrained(scene, "ro", look, model=IV))
        self.assertNotIn("untrusted", direction.prompt(scene, "ro", look, model=IV))
        self.assertFalse(direction.restrained(dict(scene, direction="close"), "ro", look, model=IV))
        self.assertFalse(direction.restrained(scene, "ro", look, model=OMNI))
        for lang, model in (("en", IV), ("de", OMNI), ("ro", "wavespeed-ai/infinitetalk-fast")):
            for mode in ("default", *direction.DIRECTIONS):
                sc = dict(scene, direction=mode)
                original = direction.prompt(sc, lang, look)
                self.assertEqual(original, direction.prompt(sc, lang, look, model=model))
                self.assertEqual(original, direction.cache_key(sc, lang, look, model=model))
                self.assertFalse(direction.restrained(sc, lang, look, model=model))
        provider = vr.WaveSpeedProvider()
        for model, expected in ((IV, "medium"), ("heygen/avatar-6/turbo", "medium"), (OMNI, None)):
            body = provider.twin_avatar_body(model, "pic", "voice", "cue", "9:16", restrained=model != IV)
            self.assertEqual(body.get("expressiveness"), expected)

    @patch.dict(os.environ, ADPILOT_LADDER="")
    def test_worker_requests_keep_one_recording_and_pin_the_sent_performance(self):
        provider = vr.WaveSpeedProvider()
        ctx = SimpleNamespace(account_id="account", payload={"script_id": "script"},
                              id="job", progress=Mock(), attempt=1)
        presenter = dict(status="ready")
        with ExitStack() as stack:
            for module, name, result in [
                (twin, "get", presenter), (ts, "_provider", provider), (vr, "house_key", "mock"),
                (ts.pl, "_aid", "account"), (ts.pl, "_owned", True), (ts.pl, "_house_budget_ok", True),
                (ts.pl, "_record_spend", None), (ts, "_put", None), (twin, "face_image_id", "portrait"),
                (gallery, "load_audio", b"speech"), (gallery, "load_image", b"RIFF1234WEBP"),
            ]:
                stack.enter_context(patch.object(module, name, return_value=result))
            for rung, model in (("standard", IV), ("premium", OMNI)):
                for mode in ("desk", "cafe", "wide", "close", "podcast"):
                    with self.subTest(model=model, mode=mode):
                        scene = dict(text="Mă plimb prin parc.", direction=mode, lookId="portrait",
                                     render=dict(audioId="speech", seconds=3.6))
                        rec = dict(id="script", language="ro-RO", rung=rung, status="rendering",
                                   scenes=[scene], render=dict(stage="scene", step="avatar", scene=0))
                        receipt = vr.Submitted("wavespeed", model, "prediction", 4)
                        with patch.object(ts, "get", return_value=rec), \
                                patch.object(provider, "_upload", side_effect=["photo", "voice"]) as upload, \
                                patch.object(provider, "_submit_json", return_value=receipt) as send, \
                                self.assertRaises(ts.jobs.Reschedule):
                            ts.run_render(ctx)
                        self.assertEqual(upload.call_args.args[0], b"speech")
                        send.assert_called_once()
                        self.assertEqual(send.call_args.args[0], model)
                        body = send.call_args.args[1]
                        self.assertEqual((body["image"], body["audio"]), ("photo", "voice"))
                        cue = direction.prompt(scene, rec["language"], presenter, model=model)
                        self.assertEqual(body["prompt"], cue)
                        self.assertLessEqual(len(cue), 1000)
                        self.assertNotIn("parc", cue)
                        self.assertIn("mouth visible", cue)
                        if model == IV:
                            self.assertEqual(body["expressiveness"], "medium" if mode == "close" else "low")
                            self.assertEqual(body["aspect_ratio"], "9:16")
                        else:
                            self.assertNotIn("expressiveness", body)
                            self.assertIn("short unstressed syllables", cue)
                        sent = ts.scene_hash(rec, scene, presenter)
                        self.assertEqual(scene["render"]["pendingHash"], sent)
                        scene["render"]["videoId"] = "output"
                        other = IV if model == OMNI else OMNI
                        changed = '{"avatar":{"' + rung + '":"' + other + '"}}'
                        with patch.dict(os.environ, ADPILOT_LADDER=changed):
                            ts._finish_scene(rec, scene, presenter)
                            self.assertEqual(scene["render"]["hash"], sent)
                            self.assertNotIn("pendingHash", scene["render"])
                            self.assertFalse(ts._matches(rec, scene, presenter))
                        self.assertTrue(ts._matches(rec, scene, presenter))

    def test_automatic_choices_use_the_reviewed_directions_for_all_ten_combinations(self):
        for model in (IV, OMNI):
            for mode in ("desk", "cafe", "wide", "close", "podcast"):
                with self.subTest(model=model, mode=mode):
                    text = "Bună dimineața! Mă plimb prin Micro 3."
                    scene = dict(text=text, lookId="selected", render={
                        "framing": {"version": 1, "imageId": "selected", "mode": mode}})
                    manual = dict(text=text, direction=mode)
                    brief = direction.prompt(scene, "ro-RO", model=model)
                    self.assertEqual(brief, direction.prompt(manual, "ro-RO", model=model))
                    self.assertEqual(brief, direction.prompt(dict(scene, text=(text+" ")*3), "ro-RO", model=model))
                    self.assertIn("across words", brief)
                    self.assertNotIn("Micro", brief)
                    self.assertNotIn("opening silence", direction.prompt(dict(scene, text="Acum."), "ro", model=model))
                    self.assertIn(brief, direction.cache_key(scene, "ro-RO", model=model))
                    self.assertIn("Preserve identity", brief)
                    self.assertEqual(direction.restrained(scene, "ro", model=model),
                                     model == IV and mode != "close")
