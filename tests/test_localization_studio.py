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

    def test_offer_qualifications_and_unit_binding(self):
        self.assertFalse(loc.audit(cue("49 € fără TVA", "€49 χωρίς ΦΠΑ")))
        self.assertFalse(loc.audit(cue("7 zile", "7 ημέρες")))
        self.assertFalse(loc.audit(cue("Fără TVA", "VAT excluded")))
        for old, new in [("49 € și 10%", "10 € and 49%"), ("Doar azi", "Today"),
                         ("Μόνο σήμερα", "Today"), ("Până vineri", "Friday"),
                         ("χωρίς ΦΠΑ", "VAT included"), ("7 ημέρες", "7")]:
            with self.subTest(old=old):
                self.assertTrue(loc.audit(cue(old, new)))

    def test_dense_transcript_checks_each_line_once_per_search(self):
        rows = [cue("Question?", "Întrebare?", i*500, (i+1)*500) for i in range(300)]
        with patch.object(loc, "audit", wraps=loc.audit) as check:
            self.assertEqual(len(loc.candidates(rows)), 3)
            self.assertEqual(check.call_count, len(rows))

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
        # A complete cut including the translated VAT qualifier is safe.
        self.assertEqual([(c["first"], c["last"]) for c in loc.candidates(rows)], [(0, 3)])
        rows[-1].end = 47000  # Qualifier no longer fits, so the shorter cut must disappear.
        self.assertEqual(loc.candidates(rows), [])
        rows[-1].end = 16000
        rows[-1].text = "Cu TVA."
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

    def test_strict_http_and_stored_clip_selection(self):
        data = {"reviewed": True, "clip": 0.0}
        self.assertEqual(studio.stored_options(data).clip, 0)
        with self.assertRaises(ValueError):
            studio.Output.model_validate(data)
        for clip in [0.5, True, 3.0, -1.0, "0"]:
            with self.assertRaises(ValueError):
                studio.stored_options(dict(data, clip=clip))

    def test_no_local_only_upload_when_remote_unavailable(self):
        from adpilot.video import remix
        with (patch.object(gallery, "_requires_remote", return_value=True),
              patch.object(gallery, "_save_durable", return_value=None),
              patch.object(remix, "probe_seconds", return_value=2)):
            up = self.client.post(self.base+"/upload", content=b"0000ftypisom"+bytes(2000),
                                  headers={"content-type":"video/mp4","x-media-rights":"confirmed"})
            self.assertEqual(up.status_code, 503)

    def test_access_revoked_before_export(self):
        from adpilot import users
        key = self.save()
        job_id = self.client.post(self.base+"/versions/"+key+"/render", json={"reviewed":True}).json()["job_id"]
        with patch.object(users, "get_user_by_id", return_value=None), patch.object(gallery, "load_video") as read:
            self.assertEqual(jobs.run_one(jobs.get(job_id, self.aid))["status"], "failed")
            read.assert_not_called()

    def test_empty_translation_fails_closed(self):
        with patch.object(api, "metered", return_value=nullcontext(None)):
            r = self.client.post(self.base+"/translate", json=dict(language="ro", target="en",
                                 lines=["Bună!"], confirmed=True))
            self.assertEqual(r.status_code, 503)

    def test_reuse_and_credit_limits(self):
        line = self.track.cues[0]
        with (patch.object(tts, "_ws_ready", return_value=True),
              patch.object(accounts, "get_or_create", return_value=self.acct),
              patch.object(ent, "reserve", return_value=type("R", (), {"id":"reservation"})()) as reserve,
              patch.object(ent, "commit") as commit, patch.object(ent, "release") as release,
              patch.object(tts, "_ws_synth", return_value=b"stock") as synth,
              patch.object(renderer, "measure", return_value=1700)):
            with self.assertRaises(ValueError):
                studio.speech(self.aid, "demo", self.track, line, 0)
            reserve.assert_not_called()
            for _ in range(2):
                result = studio.speech(self.aid, "demo", self.track, line, 2)
                self.assertEqual(result["ms"], 1700)
            reserve.assert_called_once()
            synth.assert_called_once()
            commit.assert_called_once()
            self.track.voice = "deep"
            self.assertIsNone(studio.take(self.aid, "demo", self.track, line))
            synth.return_value = None
            with self.assertRaises(ValueError):
                studio.speech(self.aid, "demo", self.track, line, 2)
            release.assert_called_once()

    @unittest.skipUnless(shutil.which("ffmpeg"), "system ffmpeg needed for fixture")
    def test_export_job(self):
        ff = shutil.which("ffmpeg")
        src = self.tmp/"src.mp4"
        subprocess.run([ff, "-loglevel", "error", "-f", "lavfi", "-i", "color=navy:s=320x240:r=30:d=3",
                        "-c:v", "libx264", str(src)], check=True)
        from adpilot import users
        with (patch.object(assemble, "ffmpeg_exe", return_value=ff),
              patch.object(users, "get_user_by_id", return_value=dict(self.actor, accountId=self.aid)),
              patch.object(ent, "require_active", return_value=self.acct)):
            up = self.client.post(self.base+"/upload", content=src.read_bytes(),
                                  headers={"content-type":"video/mp4","x-media-rights":"confirmed"})
            self.assertEqual(up.status_code, 200, up.text)
            self.track.video = up.json()["id"]
            key = self.save()
            route = self.base+"/versions/"+key+"/render"
            with patch.object(tts, "_ws_synth", side_effect=AssertionError("paid call")) as paid:
                resp = self.client.post(route, json={"reviewed":True})
                self.assertEqual(resp.status_code, 202, resp.text)
                job = jobs.run_one(jobs.get(resp.json()["job_id"], self.aid))
                self.assertEqual(job["status"], "succeeded", job)
                self.assertEqual(job["result"]["duration_ms"], 3000)
                data = gallery.load_video(job["result"]["video_id"])
                self.assertEqual(data[4:8], b"ftyp")
                paid.assert_not_called()

    def test_agent_has_no_generation_or_publishing_permissions(self):
        from adpilot.agent import actions, skills
        self.assertEqual(actions.FOR_SKILL["localize"], ("localization_studio",))
        self.assertEqual(actions.estimate("localization_studio"), 0)
        self.assertIn("localize", [s.id for s in skills.for_plan("creator")])
        with self.assertRaises(ValueError):
            actions.parse_args("localization_studio", {"publish": True})

    def test_access_guard(self):
        from adpilot.api import deps

        self.app.dependency_overrides.clear()
        self.app.dependency_overrides[deps.current_user] = lambda: {"id":"viewer", "role":"viewer"}
        self.assertEqual(self.client.get(self.base+"/versions").status_code, 403)

    def test_stock_job_rechecks_permissions_and_reuses_takes(self):
        from adpilot import users
        key = self.save()
        url = self.base+"/versions/"+key+"/voice/0"
        self.assertEqual(self.client.post(url, json=dict(confirmed=True, credits=0)).status_code, 409)

        def order():
            return self.client.post(url, json=dict(confirmed=True, credits=2)).json()

        actor = dict(self.actor, accountId=self.aid)
        with (patch.object(users, "get_user_by_id", return_value=actor) as user,
              patch.object(ent, "require_active", return_value=self.acct),
              patch.object(tts, "_ws_ready", return_value=True),
              patch.object(accounts, "get_or_create", return_value=self.acct),
              patch.object(ent, "reserve", return_value=type("R", (), {"id":"reservation"})()) as reserve,
              patch.object(ent, "commit") as commit,
              patch.object(tts, "_ws_synth", return_value=b"stock") as synth,
              patch.object(renderer, "measure", return_value=1700)):
            first = order()
            user.return_value = None
            self.assertEqual(jobs.run_one(jobs.get(first["job_id"], self.aid))["status"], "failed")
            reserve.assert_not_called()
            user.return_value = actor
            new = order()
            used = jobs.run_one(jobs.get(new["job_id"], self.aid))
            self.assertEqual(used["status"], "succeeded", used)
            self.assertEqual(order()["ms"], 1700)
            self.assertEqual(self.client.get(url).content, b"stock")
            reserve.assert_called_once()
            synth.assert_called_once()
            commit.assert_called_once()

    @unittest.skipUnless(shutil.which("ffmpeg"), "system ffmpeg needed for fixture")
    def test_compose_narration_at_offset(self):
        ff = shutil.which("ffmpeg")
        src = self.tmp/"src.mp4"
        subprocess.run([ff, "-loglevel", "error", "-f", "lavfi", "-i", "color=navy:s=320x240:r=30:d=4",
                        "-c:v", "libx264", str(src)], check=True)
        audio = subprocess.check_output([ff, "-loglevel", "error", "-f", "lavfi", "-i",
                                         "sine=frequency=250:duration=1.02", "-f", "wav", "pipe:1"])
        with patch.object(assemble, "ffmpeg_exe", return_value=ff):
            cues = [cue("Salut.", "Hello.", 1000, 2000), cue("Mulțumesc.", "Thanks.", 2400, 3400)]
            clip = renderer.compose(src.read_bytes(), cues, "en", "1:1", 1000, 3400, [audio, audio])
            data = self.tmp/"output.mp4"
            data.write_bytes(clip)
            self.assertTrue(assemble.has_audio(str(data)))
            self.assertAlmostEqual(assemble.probe_duration(str(data)), 2.4, delta=.05)
            self.assertEqual(assemble.probe_dims(str(data)), (720, 720))
