"""Fresh Romanian voice preparation. All waveforms and provider receipts are local fixtures."""
from contextlib import ExitStack
import io
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
import wave

import numpy as np

from adpilot import entitlements, gallery, twin
from adpilot.providers import video_router as vr
from adpilot.twin import romanian as ro, scripts as ts
from adpilot.video import assemble, fetch, presenter


def wav(samples, rate=24000):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setparams((1 if samples.ndim == 1 else samples.shape[1], 2, rate, 0, "NONE", "NONE"))
        w.writeframes(samples.astype("<i2").tobytes())
    return buf.getvalue()


def stereo():
    # Match the provider's 44.1 kHz stereo format and fractional final 10 ms bin.
    samples = np.zeros((148862, 2))
    t = np.arange(285*441)/44100
    samples[25*441:310*441, 0] = 9000 * np.sin(2*np.pi*400*t)
    samples[100*441:135*441] = 0
    return wav(samples, 44100)


class VoicePreparation(unittest.TestCase):
    def test_stereo_playback_rate_margins_and_internal_pause(self):
        take, duration = ro.prepare_turbo_wav(stereo())
        self.assertEqual(duration, 3.35)
        with wave.open(io.BytesIO(take), "rb") as f:
            self.assertEqual((f.getframerate(), f.getnchannels(), f.getsampwidth()), (24000, 1, 2))
            x = np.frombuffer(f.readframes(f.getnframes()), "<i2")
        self.assertEqual(len(x), 80400)
        self.assertFalse(x[24000:31000].any())
        self.assertGreater(x.max(), 4000)
        self.assertEqual(ro.prepare_turbo_wav(take), (take, duration))

    def test_quiet_first_word_and_partial_last_bin_survive(self):
        for size in (2*24000+23, 16*24000+23):
            samples = np.zeros(size)
            samples[100:4900:2] = 32
            samples[16000:-12000:2] = 18000
            samples[-23::2] = 42
            data = wav(samples)
            self.assertEqual(ro.prepare_turbo_wav(data), (data, size/24000))

    def test_reject_silence_click_dc_truncation_wrong_container(self):
        bad = stereo()[:-200]
        repaired_size = bad[:4] + (len(bad)-8).to_bytes(4, "little") + bad[8:]
        for data in (b"RIFF1234WAVE", b"RIFF", bad, repaired_size, wav(np.zeros(24000)),
                     wav(np.arange(10000), rate=1000),
                     wav(np.full(24000, 240)), wav(np.r_[0, 10000, np.zeros(24000)])):
            with self.subTest(length=len(data)), self.assertRaises(ro.Rejected):
                ro.prepare_turbo_wav(data)


class VoiceWorker(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.mock = lambda obj, method, **kw: stack.enter_context(patch.object(obj, method, **kw))
        self.ctx = SimpleNamespace(account_id="a", payload={"script_id": "s"}, id="j", progress=Mock(), attempt=1)
        self.scene = dict(text="Mă plimb.", render={"hash": None})
        sub = vr.Submitted("wavespeed", "heygen/voice/turbo", "voice", 0).to_dict()
        self.rec = dict(language="ro-RO", rung="standard", scenes=[self.scene], status="rendering",
                        renderSeq=1, render=dict(stage="scene", step="speech_poll", sub=sub))
        self.provider = Mock()
        self.provider.poll.return_value = vr.PollResult("done", url="https://media.invalid/take.wav")
        self.provider.submit_twin_avatar.return_value = vr.Submitted("wavespeed", "heygen/avatar-iv", "avatar", 4)
        for obj, method, result in [
            (ts, "get", self.rec), (ts, "_provider", self.provider), (ts, "_put", None),
            (ts, "_settle", 0), (ts.pl, "_aid", "a"), (ts.pl, "_owned", True),
            (ts.pl, "_house_budget_ok", True), (ts.pl, "_record_spend", None),
            (twin, "get", {"status": "ready"}), (twin, "face_image_id", "photo"),
            (gallery, "load_image", b"RIFF1234WEBP"), (vr, "house_key", "mock"),
        ]:
            self.mock(obj, method, return_value=result)
        self.download = self.mock(fetch, "fetch_media", return_value=stereo())
        self.saved = self.mock(gallery, "save_audio", return_value=("take", ""))
        self.mock(gallery, "load_audio", side_effect=lambda _: self.saved.call_args.args[0])
        self.probe = self.mock(presenter, "_seconds_of", return_value=3.38)

    def test_store_upload_share_and_assemble_one_take(self):
        with self.assertRaises(ts.jobs.Reschedule):
            ts.run_render(self.ctx)
        self.probe.assert_not_called()
        take = self.saved.call_args.args[0]
        self.assertEqual(take, ro.prepare_turbo_wav(self.download.return_value)[0])
        self.assertEqual(self.provider.submit_twin_avatar.call_args.args[3], take)
        self.assertEqual(self.scene["render"]["speechSeconds"], 3.35)
        self.rec["scenes"].append({"text": self.scene["text"]})
        self.rec["render"]["speechSources"] = [0, 0]
        shared = ts._shared_take(self.rec, 1, "a")
        self.assertEqual((shared["audioId"], shared["seconds"]), ("take", 3.35))
        self.rec["scenes"][1]["render"] = shared
        self.mock(entitlements, "plan_of", return_value="free")
        self.mock(entitlements, "plan", return_value={})
        self.mock(gallery, "load_video", return_value=b"movie")
        self.mock(ro, "scene_trim", return_value=0)

        def inspect(spot, *args, **kwargs):
            self.assertEqual([Path(s.voiceover_path).read_bytes() for s in spot.scenes], [take, take])
            raise StopIteration

        self.mock(assemble, "assemble", side_effect=inspect)
        with self.assertRaises(StopIteration):
            ts._assemble_all(self.rec, {}, "a", self.ctx)
        self.saved.assert_called_once()
        self.provider.submit_twin_avatar.assert_called_once()

    def test_bad_wave_stops_before_storage_and_avatar(self):
        self.rec["language"] = "ro"
        self.download.return_value = b"RIFF1234WAVE"
        with self.assertRaises(ts.jobs.PermanentError):
            ts.run_render(self.ctx)
        self.assertEqual(self.rec["status"], "failed")
        self.saved.assert_not_called()
        self.provider.submit_twin_avatar.assert_not_called()

    def test_hd_other_languages_and_non_wav_keep_original_bytes(self):
        for lang, model, audio in [("de", "heygen/voice/turbo", stereo()),
                                   ("ro", "minimax/speech-2.8-hd", stereo()),
                                   ("ro", "heygen/voice/turbo", b"ID3stream")]:
            with self.subTest(lang=lang, model=model):
                self.rec["language"] = lang
                self.rec["render"].update(step="speech_poll", sub=vr.Submitted("wavespeed", model, "voice", 0).to_dict())
                self.download.return_value = audio
                with self.assertRaises(ts.jobs.Reschedule):
                    ts.run_render(self.ctx)
                self.assertEqual(self.saved.call_args.args[0], audio)
                self.assertEqual(self.scene["render"]["speechSeconds"], 3.38)
