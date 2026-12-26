"""Offline Basic-only request and already-paid footage regression tests."""
from contextlib import ExitStack
import json
import os
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from adpilot import gallery, twin
from adpilot.providers import video_router as vr
from adpilot.twin import direction, scripts as ts


FAST = "wavespeed-ai/infinitetalk-fast"
IV = "heygen/avatar-iv"
OMNI = "bytedance/omni-human-2.0"


@patch.dict(os.environ, ADPILOT_LADDER="")
class RomanianBasicFast(unittest.TestCase):
    def setUp(self):
        self.face = dict(imageId="photo", mode="desk", version=1)
        self.scene = dict(lookId="photo", text="„Bine! Alerg mâine. Încep prin Brașov.”",
                          render=dict(videoId="footage", audioId="voice", framing=self.face))
        self.rec = dict(rung="economy", language="ro-RO", createdAt=4, scenes=[self.scene])
        self.twin = dict(status="ready", consent=dict(verifiedAt=2, audioId="reference"),
                         voice=dict(status="ready", voiceId="voice", createdAt=3))

    def test_exact_tier_model_and_language_boundary(self):
        for rung in ("", "economy", "standard", "premium"):
            for model in ("", FAST, IV, OMNI, FAST + "-other"):
                for language in ("ro", "ro-RO", "RO_ro", "rom", "en", "de", "el", "fr"):
                    active = (rung == "economy" and model == FAST
                              and language in ("ro", "ro-RO", "RO_ro"))
                    with self.subTest(rung=rung, language=language, model=model):
                        for fn in (direction.prompt, direction.cache_key):
                            old = fn(self.scene, language, model=model)
                            new = fn(self.scene, language, model=model, rung=rung)
                            self.assertEqual(old != new, active)

    def test_phonetic_context_without_free_text(self):
        def cue(line):
            return direction.prompt(dict(text=line), "ro", model=FAST, rung="economy")
        for line in ("„Primăvara merg. Schimb banda.”", "Bine... Mâine încep prin Arad."):
            brief = cue(line + " CUVÂNT_SECRET")
            self.assertIn("opening silence", brief)
            self.assertIn("fully together", brief)
            self.assertIn("across words", brief)
            self.assertNotIn("SECRET", brief)
            self.assertNotIn("Arad", brief)
        ordinary = cue("Astăzi suntem aici.")
        self.assertNotIn("opening silence", ordinary)
        self.assertNotIn("fully together", ordinary)
        self.assertNotIn("across words", ordinary)
        self.assertNotIn("across words", cue("Încep. Plecăm acum."))

    def test_automatic_manual_and_ambiguous_movement(self):
        hints = dict(cafe="tableware", wide="hip", podcast="microphone", desk="palm facing down",
                     close="outside the crop", default="existing pose")
        self.twin["looks"] = [dict(imageId="photo", prompt="Podcast. PRIVATE NOTE")]
        for mode, hint in hints.items():
            with self.subTest(mode=mode):
                self.face["mode"] = mode
                options = dict(model=FAST, rung="economy")
                auto = direction.prompt(self.scene, "ro", self.twin, **options)
                self.assertIn(hint, auto)
                self.assertNotIn("PRIVATE", auto)
                self.assertLessEqual(len(auto), 1000)
                manual = direction.prompt(dict(self.scene, direction="close"), "ro", self.twin, **options)
                self.assertIn(hints["close"], manual)
                self.assertEqual(direction.cache_key(self.scene, "ro", self.twin, **options),
                                 FAST + "|" + auto)

    def test_paid_generic_takes_remain_free_only_for_exact_old_inputs(self):
        # Pre-change scene hashes include the original voice, movement and framing.
        for mode, old in [("default", "8a7099ee0892da40b94a9d84"), ("cafe", "bbe210047dc58708ed326dd0")]:
            sc = dict(self.scene, direction=mode, render=dict(self.scene["render"], hash=old))
            self.assertNotEqual(old, ts.scene_hash(self.rec, sc, self.twin))
            self.assertEqual(ts.estimate(dict(self.rec, scenes=[sc]), self.twin)["credits"], 0)
            for change in (dict(text="Altfel"), dict(direction="wide"), dict(lookId="other")):
                self.assertFalse(ts._matches(self.rec, dict(sc, **change), self.twin))
            for change in (dict(voice=dict(self.twin["voice"], voiceId="new")),
                           dict(consent=dict(self.twin["consent"], audioId="new")),
                           dict(voice=dict(self.twin["voice"], createdAt=5))):
                self.assertFalse(ts._matches(self.rec, sc, dict(self.twin, **change)))
            for other in (IV, OMNI):
                ladder = json.dumps({"avatar": {"economy": other}})
                with patch.dict(os.environ, ADPILOT_LADDER=ladder):
                    self.assertFalse(ts._matches(self.rec, sc, self.twin))
            sc["render"]["avatarModel"] = FAST
            self.assertFalse(ts._matches(self.rec, sc, self.twin))

    def test_original_other_tier_and_language_hashes(self):
        for rung, language, old in [("standard", "ro-RO", "f178ca246584f82936649840"),
                                    ("premium", "ro-RO", "52877badc7803710bb676127"),
                                    ("economy", "fr", "c84069b53d65f2ccbae6272d")]:
            self.assertEqual(ts.scene_hash(dict(self.rec, rung=rung, language=language),
                                           self.scene, self.twin), old)

    def test_export_requires_a_verified_romanian_fast_take_in_portrait(self):
        for rung in ("economy", "standard", "premium"):
            for model in (None, FAST, IV, OMNI):
                for lang in ("ro-RO", "en"):
                    for aspect in ("9:16", "1:1", "16:9", "4:5"):
                        with self.subTest(rung=rung, model=model, language=lang, aspect=aspect):
                            rec = dict(self.rec, rung=rung, language=lang, aspects=[aspect])
                            sc = dict(self.scene, render=dict(self.scene["render"], avatarModel=model))
                            active = (rung == "economy" and model == FAST
                                      and lang == "ro-RO" and aspect == "9:16")
                            self.assertEqual(ts._basic_export(rec, sc, aspect), active)
                            original = ts._composition(rec)
                            self.assertEqual(ts._composition(dict(rec, scenes=[sc])) != original, active)

    def test_worker_actual_payload_and_server_only_identity(self):
        provider = vr.WaveSpeedProvider()
        ctx = SimpleNamespace(account_id="account", payload={"script_id": "script"},
                              id="job", progress=Mock(), attempt=1)
        self.twin["looks"] = [dict(imageId="photo", framing=self.face)]
        with ExitStack() as stack:
            for module, name, result in [
                (twin, "get", self.twin), (ts, "_provider", provider), (vr, "house_key", "mock"),
                (ts.pl, "_aid", "account"), (ts.pl, "_owned", True), (ts.pl, "_house_budget_ok", True),
                (ts.pl, "_record_spend", None), (ts, "_put", None), (twin, "face_image_id", "photo"),
                (gallery, "load_audio", b"speech"), (gallery, "load_image", b"RIFF1234WEBP"),
            ]:
                stack.enter_context(patch.object(module, name, return_value=result))
            for rung, model, lang in [("economy", FAST, "ro"), ("standard", IV, "ro"),
                                      ("premium", OMNI, "ro"), ("economy", IV, "ro"),
                                      ("standard", FAST, "ro"), ("premium", FAST, "ro"),
                                      ("economy", FAST, "de")]:
                with self.subTest(rung=rung, model=model, language=lang):
                    sc = dict(self.scene, render=dict(audioId="speech", seconds=3.35))
                    if rung == "economy" and model == IV:
                        sc["render"]["avatarModel"] = FAST  # unsent prior intent
                    rec = dict(self.rec, id="script", language=lang, rung=rung, status="rendering",
                               scenes=[sc], render=dict(stage="scene", step="avatar", scene=0))
                    receipt = vr.Submitted("wavespeed", model, "prediction", 4)
                    ladder = json.dumps({"avatar": {rung: model}})
                    with patch.dict(os.environ, ADPILOT_LADDER=ladder), patch.object(ts, "get", return_value=rec), \
                            patch.object(provider, "_upload", side_effect=["photo", "voice"]) as upload, \
                            patch.object(provider, "_submit_json", return_value=receipt) as send, \
                            self.assertRaises(ts.jobs.Reschedule):
                        ts.run_render(ctx)
                    self.assertEqual([call.args[0] for call in upload.call_args_list], [b"RIFF1234WEBP", b"speech"])
                    active = rung == "economy" and model == FAST and lang == "ro"
                    cue = direction.prompt(sc, lang, self.twin, model=model, rung="economy" if active else "")
                    body = provider.twin_avatar_body(model, "photo", "voice", cue, "9:16",
                                                    restrained=direction.restrained(sc, lang, self.twin, model=model))
                    send.assert_called_once_with(model, body, "mock")
                    self.assertEqual(sc["render"].get("avatarModel"), FAST if active else None)
                    self.assertEqual(sc["render"]["pendingHash"], ts.scene_hash(rec, sc, self.twin, avatar_model=model))
                    if active:
                        self.assertEqual(set(body), {"image", "audio", "prompt"})
                        self.assertIn("fully together", body["prompt"])
                        self.assertIn("palm facing down", body["prompt"])
                        self.assertNotIn("Brașov", body["prompt"])
                        sc["render"]["videoId"] = "output"
                        with patch.dict(os.environ, ADPILOT_LADDER=json.dumps({"avatar": {"economy": IV}})):
                            ts._finish_scene(rec, sc, self.twin)
                            self.assertFalse(ts._matches(rec, sc, self.twin))
                        self.assertTrue(ts._matches(rec, sc, self.twin))
                        self.assertNotIn(FAST, json.dumps(ts.public(rec, self.twin)))
                        self.assertIsNone(ts._clean_scenes([sc])[0]["render"])
