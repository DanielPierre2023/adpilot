"""Offline contract tests. No provider, external media, tenant data or real credits."""
import os
import shutil
import subprocess
import tempfile
import unittest
from contextlib import ExitStack, nullcontext
from pathlib import Path
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from adpilot import accounts, config, entitlements as ent, gallery, jobs
from adpilot.api import routes_localization as api, agency_api
from adpilot.store import get_store
from adpilot.video import assemble, local_render as renderer, local_studio as studio, localize as loc, tts


def cue(x, y, start=0, end=2000):
    return loc.Cue(start=start, end=end, source=x, text=y)


class Captions(unittest.TestCase):
    def test_incorrect_offers(self):
        for old, new in [
            ("The price does not include VAT.", "The price includes VAT."),
            ("Prețul nu include TVA.", "Prețul include TVA."),
            ("Der Preis enthält keine Mehrwertsteuer.", "Der Preis enthält Mehrwertsteuer."),
            ("Η τιμή δεν περιλαμβάνει ΦΠΑ.", "Η τιμή περιλαμβάνει ΦΠΑ."),
            ("Prețul este 49 € pe lună.", "Prețul este 59 € pe lună."),
            ("Prețul este 49 € pe lună.", "Prețul este 49 $ pe lună."),
            ("Oferta este valabilă 7 zile.", "Oferta este valabilă 7 zile, cu o reducere de 50%."),
            ("Abonamentul costă 49 € pe lună.", "Abonamentul costă 49 € pe an."),
        ]:
            with self.subTest(new=new):
                self.assertTrue(loc.audit(cue(old, new)))
                self.assertTrue(loc.audit(cue(old, old).model_copy(update={"spoken": new})))
        self.assertFalse(loc.audit(cue("49 € pe lună", "49 EUR lunar")))
        self.assertFalse(loc.audit(cue("49,99 € pe lună", "49.99 EUR per month")))

    def test_roundtrip(self):
        for line in ["Știință și sănătate.", "Ελληνικά", "Grüße", "It’s A & B", "L’été"]:
            for vtt in [True, False]:
                data = loc.subtitles([cue(line, line, 1123, 3123)], vtt)
                c = loc.parse("\ufeff"+data.replace("\n", "\r\n"))[0]
                self.assertEqual((c.start, c.end, c.source), (1123, 3123, line))
        self.assertIn("A\nB", loc.subtitles([cue("A", "B")], bilingual=True))

    def test_reject_bad_inputs(self):
        for bad in ["", "WEBVTT\n", "1\n00:01.400 --> 00:01.000\nA",
                    "00:00.000 --> 00:01.000\nA\n\n00:00.500 --> 00:01.500\nB",
                    "1\n00:00.000 --> 00:01.000\nA\n\nbad", "1\n00:60.000 --> 00:61.000\nA"]:
            with self.assertRaises(ValueError):
                loc.parse(bad)

    def test_clips(self):
        rows = [cue("Question?", "Întrebare?", i*5000, (i+1)*5000) for i in range(15)]
        cuts = loc.candidates(rows)
        self.assertEqual(len(cuts), 3)
        self.assertTrue(all(15000 <= x["end"]-x["start"] <= 30000 for x in cuts))
        self.assertTrue(all(a["end"] <= b["start"] for a, b in zip(cuts, cuts[1:])))
        rows = rows[:3] + [cue("VAT excluded.", "Fără TVA.", 15000, 16000)]
        self.assertEqual(loc.candidates(rows), [])

    def test_bounded_speed(self):
        self.assertEqual(loc.fit(3200, 3000, 430), 1)
        self.assertEqual(loc.fit(1000, 3000), .90)
        self.assertAlmostEqual(loc.fit(3300, 3000), 1.10)
        with self.assertRaises(ValueError):
            loc.fit(3600, 3000, 9999)


class Studio(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.tmp = Path(stack.enter_context(tempfile.TemporaryDirectory()))
        stack.enter_context(patch.dict(os.environ, ADPILOT_STORE="json", ADPILOT_DATA_DIR=str(self.tmp),
                                     ADPILOT_GALLERY_DIR=str(self.tmp/"gallery"), ADPILOT_OUT_DIR=str(self.tmp)))
        stack.enter_context(patch.object(config, "_settings", None))
        self.aid = "test-a"
        self.actor = {"id": "test-editor", "role": "owner"}
        self.acct = {"id": self.aid, "plan": "creator"}
        self.app = FastAPI()
        self.app.include_router(api.router)
        self.app.dependency_overrides[api.access] = lambda: (self.aid, self.actor, self.acct)
        self.client = TestClient(self.app)
        stack.enter_context(patch.object(api, "rate_limit"))
        self.video = gallery.save_video(b"placeholder for ownership checks", self.aid)[0]
        get_store().put_record(studio.UPLOADS, self.video, {"brand":"demo", "videoId":self.video}, self.aid)
        self.track = studio.Version(title="Demo", target="en", language="ro", video=self.video,
                                    rights=True, approved=True, cues=[cue("Bună!", "Hello!")])
        self.base = "/localization/demo"

    def test_draft_is_not_exportable(self):
        self.track.approved = False
        key = self.save()
        self.assertEqual(self.client.get(self.base+"/versions/"+key+"/subtitles").status_code, 422)
        self.assertEqual(studio.versions(self.aid, "demo", True), [])
        self.assertEqual(self.client.get("/localization/other/versions/"+key).status_code, 404)
        with self.assertRaises(LookupError):
            studio.read("test-b", "demo", key)
        with self.assertRaises(LookupError):
            studio.save("test-b", "test-editor", "demo", self.track)

    def save(self):
        response = self.client.post(self.base+"/versions", json=self.track.model_dump())
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()["id"]

    def test_snapshot_and_gate(self):
        original = self.save()
        self.track.cues[0].text = "Hello! 50% off"
        self.assertEqual(self.client.post(self.base+"/versions", json=self.track.model_dump()).status_code, 422)
        self.assertEqual(self.client.get(self.base+"/versions/"+original+"/subtitles?format=vtt").json()["data"],
                         "WEBVTT\n\n1\n00:00:00.000 --> 00:00:02.000\nHello!\n\n")
        self.assertEqual(self.client.post(self.base+"/versions/"+original+"/render",
                         json={"reviewed": True, "dub": True}).status_code, 422)
        self.assertEqual(self.client.post(self.base+"/versions/"+original+"/render",
                         json={"reviewed": False}).status_code, 422)
        with self.assertRaises(agency_api.ApiError):
            agency_api.list_localizations({"scopes":[]}, "demo")

    def test_empty_translation_fails_closed(self):
        with patch.object(api, "metered", return_value=nullcontext(None)):
            r = self.client.post(self.base+"/translate", json=dict(language="ro", target="en",
                                 lines=["Bună!"], confirmed=True))
            self.assertEqual(r.status_code, 503)

    def test_reuse_and_credit_limits(self):
        line = self.track.cues[0]
        with (patch.object(tts, "available", return_value=True),
              patch.object(accounts, "get_or_create", return_value=self.acct),
              patch.object(ent, "reserve", return_value=type("R", (), {"id":"reservation"})()) as reserve,
              patch.object(ent, "commit") as commit, patch.object(ent, "release") as release,
              patch.object(tts, "synth", return_value=b"stock") as synth,
              patch.object(renderer, "measure", return_value=1700)):
            with self.assertRaises(ValueError):
                studio.speech(self.aid, "demo", self.track, line, 0)
            reserve.assert_not_called()
            for _ in range(2):
                result = studio.speech(self.aid, "demo", self.track, line, 1)
                self.assertEqual(result["ms"], 1700)
            reserve.assert_called_once()
            synth.assert_called_once()
            commit.assert_called_once()
            self.track.voice = "deep"
            self.assertIsNone(studio.take(self.aid, "demo", self.track, line))
            synth.return_value = None
            with self.assertRaises(ValueError):
                studio.speech(self.aid, "demo", self.track, line, 1)
            release.assert_called_once()

    @unittest.skipUnless(shutil.which("ffmpeg"), "system ffmpeg needed for fixture")
    def test_export_job(self):
        ff = shutil.which("ffmpeg")
        src = self.tmp/"src.mp4"
        subprocess.run([ff, "-loglevel", "error", "-f", "lavfi", "-i", "color=navy:s=320x240:r=30:d=3",
                        "-c:v", "libx264", str(src)], check=True)
        with patch.object(assemble, "ffmpeg_exe", return_value=ff), patch.object(ent, "require_active"):
            up = self.client.post(self.base+"/upload", content=src.read_bytes(),
                                  headers={"content-type":"video/mp4","x-media-rights":"confirmed"})
            self.assertEqual(up.status_code, 200, up.text)
            self.track.video = up.json()["id"]
            key = self.save()
            route = self.base+"/versions/"+key+"/render"
            with patch.object(tts, "synth", side_effect=AssertionError("paid call")) as paid:
                resp = self.client.post(route, json={"reviewed":True})
                self.assertEqual(resp.status_code, 202, resp.text)
                job = jobs.run_one(jobs.get(resp.json()["job_id"], self.aid))
                self.assertEqual(job["status"], "succeeded", job)
                self.assertEqual(job["result"]["duration_ms"], 3000)
                data = gallery.load_video(job["result"]["video_id"])
                self.assertEqual(data[4:8], b"ftyp")
                paid.assert_not_called()
