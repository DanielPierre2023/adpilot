"""One narration per identical spoken line, scoped to a single render."""
import unittest
from unittest.mock import patch

from adpilot.twin import scripts as ts


class SharedTake(unittest.TestCase):
    def setUp(self):
        self.rec = dict(language="ro", renderSeq=3, render={"speechSources": [0]*5},
                        scenes=[dict(text="Bună dimineața! Mă plimb prin Micro 3.", lookId=str(i))
                                for i in range(5)])
        self.first = self.rec["scenes"][0]
        self.first["render"] = dict(takeSeq=3, speechSeconds=3.6, seconds=4., audioId="own")

    def test_cost_and_wording(self):
        estimate = ts.estimate(self.rec, {})
        self.assertEqual(estimate["credits"], 21)
        self.assertEqual([s["speech_source"] for s in estimate["scenes"]], [0]*5)
        self.rec["scenes"][1]["text"] += " Mâine."
        estimate = ts.estimate(self.rec, {})
        self.assertEqual([s["speech_source"] for s in estimate["scenes"]], [0, 1, 0, 0, 0])
        self.assertEqual(estimate["credits"], 22)
        with self.assertRaises(ValueError):
            ts._shared_take(self.rec, 1, "a")

    def test_cached_scene_is_not_a_new_take(self):
        self.first["render"].update(videoId="old", hash=ts.scene_hash(self.rec, self.first, {}))
        self.assertEqual([s["speech_source"] for s in ts.estimate(self.rec, {})["scenes"]],
                         [None, 1, 1, 1, 1])

    def test_owner_generation_and_duration(self):
        with patch.object(ts.pl, "_owned", side_effect=lambda mid, aid: mid=="own" and aid=="a"):
            self.assertIsNone(ts._shared_take(self.rec, 0, "a"))
            self.assertEqual(ts._shared_take(self.rec, 4, "a"), dict(hash=None, audioId="own", seconds=3.6))
            with self.assertRaises(ValueError):
                ts._shared_take(self.rec, 4, "b")
            for changes in [dict(takeSeq=2), dict(audioId=None), dict(speechSeconds=None)]:
                with self.subTest(changes=changes), patch.dict(self.first["render"], changes):
                    with self.assertRaises(ValueError):
                        ts._shared_take(self.rec, 4, "a")

    def test_voice_changes(self):
        twin = dict(voice={"status":"ready"}, consent={"audioId":"source"})
        revision = ts._voice_revision(twin)
        for override in [dict(consent={"audioId":"other"}), dict(voice={"status":"failed"}),
                         dict(voice={"status":"ready", "voiceId":"other", "rung":"premium"})]:
            self.assertNotEqual(revision, ts._voice_revision({**twin, **override}))
