"""Per-scene performance controls must not alter existing render keys or speech."""
import unittest
from adpilot.twin import scripts as ts


class TestPerformance(unittest.TestCase):
    def setUp(self):
        self.rec = {"language": "ro", "aspects": ["9:16"], "rung": "premium"}
        self.scene = {"id": "sc12345678", "text": "Bună! Micro 3.", "look_id": "look1"}

    def test_roundtrip(self):
        for mode in ("close", "wide", "podcast"):
            scenes = ts._clean_scenes([dict(self.scene, direction=mode)])
            visible = ts.public(dict(self.rec, scenes=scenes))["scenes"][0]
            self.assertEqual(visible["direction"], mode)
            self.assertEqual(visible["look_id"], "look1")
            self.assertEqual(ts._clean_scenes([self.scene], keep=scenes)[0]["direction"], mode)
            reset = ts._clean_scenes([dict(self.scene, direction="default")], keep=scenes)
            self.assertNotIn("direction", reset[0])

    def test_cache(self):
        original = ts._clean_scenes([self.scene])[0]
        key = ts.scene_hash(self.rec, original, None)
        self.assertEqual(key, ts.scene_hash(self.rec, dict(original, direction="default"), None))
        original["render"] = {"videoId": "saved", "hash": key}
        self.assertTrue(ts.public(dict(self.rec, scenes=[original]))["scenes"][0]["current"])
        changed = ts._clean_scenes([dict(self.scene, direction="close")], keep=[original])
        self.assertFalse(ts.public(dict(self.rec, scenes=changed))["scenes"][0]["current"])
        self.assertEqual(ts.spoken_text(self.rec, original), ts.spoken_text(self.rec, changed[0]))

    def test_prompts(self):
        self.assertIn("hands at rest", ts._talk_prompt({}, "ro"))
        for mode, word in (("wide", "open-palm"), ("close", "close-up"), ("podcast", "nod")):
            prompt = ts._talk_prompt(dict(direction=mode), "ro-RO")
            self.assertIn("Romanian", prompt)
            self.assertIn(word, prompt)
            self.assertIn("mouth visible", prompt)
            self.assertNotIn("hands at rest", prompt)
            self.assertNotIn("Romanian", ts._talk_prompt(dict(direction=mode), "de"))
            self.assertLess(len(prompt), 1000)
        for invalid in ["do something else", {}, [], None]:
            with self.assertRaises(ValueError):
                ts._clean_scenes([dict(self.scene, direction=invalid)])

    def test_api(self):
        from adpilot.api.routes_twin import SceneBody
        self.assertEqual(SceneBody(**self.scene, direction="wide").direction, "wide")
        with self.assertRaises(ValueError):
            SceneBody(**self.scene, direction="arbitrary")

    def test_district_speech(self):
        for name in ("MICRO 3", "Micro 3", "Micro trei", "micro 3"):
            sc = {"text": f"Prin {name}!"}
            self.assertEqual(ts.spoken_text(self.rec, sc), "Prin micro trei!")
            self.assertEqual(ts.spoken_text({"language":"en"}, sc), f"Prin {name}!")
            self.assertEqual(sc["text"], f"Prin {name}!")
        for suffix in ("30", "3,5", "3.1", "3-lea", "3/4", "3B", "3:45"):
            self.assertEqual(ts.spoken_text(self.rec, {"text":"Micro " + suffix}), "mi-cro " + suffix)
        for word in ("micro.ro", "a@micro", "/micro", "microfon"):
            self.assertEqual(ts.spoken_text(self.rec, {"text":word + " 3"}), word + " 3")

    def test_restrained_direction(self):
        for mode, cue in (("wide", "one hand"), ("podcast", "both hands"), ("close", "chin level")):
            scene = dict(self.scene, direction=mode)
            self.assertIn(cue, ts._talk_prompt(scene, "ro-RO"))
            self.assertNotIn(cue, ts._talk_prompt(scene, "de"))
