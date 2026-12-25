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

    def test_numeric_indexes_stale_cache_and_language(self):
        self.rec["render"]["speechSources"][0] = 0.0
        self.assertIsNone(ts._shared_take(self.rec, 0, "a"))
        for bad in (None, .5, "0", True, float("inf")):
            self.rec["render"]["speechSources"][0] = bad
            with self.assertRaises(ValueError):
                ts._shared_take(self.rec, 0, "a")
        self.first["render"]["seconds"] = 17
        self.assertEqual([s["seconds"] for s in ts.estimate(self.rec, {})["scenes"]], [3]*5)
        self.rec["language"] = "fr"
        self.assertEqual([s["speech_source"] for s in ts.estimate(self.rec, {})["scenes"]], list(range(5)))

    def test_composition_and_consent(self):
        self.rec["createdAt"] = 5
        self.first["render"].update(videoId="clip", hash=ts.scene_hash(self.rec, self.first, {}, legacy=True))
        self.assertTrue(ts._matches(self.rec, self.first, {}))
        self.assertFalse(ts._matches(self.rec, self.first, {"consent": {"verifiedAt": 6}}))
        self.assertFalse(ts._matches(self.rec, dict(self.first, direction="close"), {}))
        old = ts._composition(self.rec)
        self.assertEqual(old, ts._composition(dict(self.rec, title="same footage")))
        self.assertNotEqual(old, ts._composition(dict(self.rec, captionStyle="off")))
        self.assertNotEqual(old, ts._composition(dict(self.rec, scenes=self.rec["scenes"][::-1])))
        with patch.object(ts.pl, "_owned", side_effect=lambda mid, aid: mid in {"own", "clip"}):
            self.assertTrue(ts._current(self.rec, self.first, {}, "a"))
            self.first["render"]["brollId"] = "another"
            self.assertFalse(ts._current(self.rec, self.first, {}, "a"))

    def test_listing_does_not_query_each_saved_asset(self):
        self.first["render"].update(videoId="clip", hash=ts.scene_hash(self.rec, self.first, {}))
        with patch.object(ts.pl, "_owned", side_effect=AssertionError("unexpected gallery lookup")):
            public = ts.public(self.rec, {}, aid="a")
        self.assertTrue(public["scenes"][0]["current"])
        self.assertEqual(public["estimate"]["scenes"][0]["credits"], 0)
