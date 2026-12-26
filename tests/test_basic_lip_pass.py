"""The local correction is optional, post-render, and isolated from paid decisions."""
import hashlib
import io
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from unittest.mock import Mock

import numpy as np

from adpilot.twin import basic_lips as bl, scripts, basic_contacts
from adpilot.video.captions import Word

FAST = "wavespeed-ai/infinitetalk-fast"
FLAG = "ADPILOT_BASIC_LIP_CORRECTION"


class BasicBoundary(unittest.TestCase):
    def test_only_new_verified_basic_compositions_change(self):
        for tier in ("economy", "standard", "premium"):
            for model in (None, FAST, "heygen/avatar-iv", "bytedance/omni-human-2.0"):
                for lang in ("ro", "ro-RO", "rom", "en"):
                    scene = dict(text="Mâine", render=dict(avatarModel=model, videoId="v", audioId="a"))
                    rec = dict(rung=tier, language=lang, scenes=[scene], aspects=["1:1", "9:16"])
                    with patch.dict(os.environ, {FLAG: ""}):
                        before = scripts._composition(rec)
                        shot = scripts.scene_hash(rec, scene, {}, avatar_model=model)
                        self.assertFalse(scripts._basic_lip_pass(rec, scene))
                    with patch.dict(os.environ, {FLAG: "1"}):
                        eligible = tier == "economy" and model == FAST and lang in ("ro", "ro-RO")
                        self.assertEqual(scripts._basic_lip_pass(rec, scene), eligible)
                        self.assertEqual(before != scripts._composition(rec), eligible)
                        self.assertEqual(shot, scripts.scene_hash(rec, scene, {}, avatar_model=model))

    def test_missing_reference_speech_or_worker_is_a_free_noop(self):
        args = ["clip.mp4", "voice.wav", [Word("Mâine", .3, .7)], 0., np.zeros(110), "ro"]
        with patch.object(bl.framing, "available", return_value=True), \
                patch.object(bl.basic_contacts, "plan") as plan:
            for i, bad in [(2, []), (2, [Word("Mâine", .04, .5)]), (3, -1.),
                           (4, np.ones(110)*300), (4, np.zeros(2))]:
                test = args.copy()
                test[i] = bad
                self.assertEqual(bl.correct(*test), args[0])
            with patch.object(bl.framing, "available", return_value=False):
                self.assertEqual(bl.correct(*args), args[0])
            plan.assert_not_called()
        cue = basic_contacts.Contact(0, "m", .28, .36)
        with patch.object(bl.framing, "available", return_value=True), \
                patch.object(bl.basic_contacts, "plan", return_value=[cue]), \
                patch.object(bl, "probe_dims", return_value=(400,544)):
            for exc in (OSError(), ValueError(), subprocess.TimeoutExpired("ffmpeg", .1)):
                with patch.object(bl, "_transcode", side_effect=exc):
                    self.assertEqual(bl.correct(*args), args[0])

    def test_refuse_shifted_clock_resize_and_unexpected_colors(self):
        lines = b"".join((f"[Parsed_showinfo_0 @ A] n: {i} pts_time:{i/25} fmt:yuv420p s:400x544 i:P \n"
                          "[Parsed_showinfo_0 @ A] color_range:tv color_space:bt709 "
                          "color_primaries:bt709 color_trc:bt709\n").encode() for i in range(10))
        self.assertTrue(bl._valid_clock(io.BytesIO(lines), 400, 544, 10))
        for a,b in [(b"0.08",b"0.11"),(b"400x544",b"400x400"),(b"bt709",b"bt601"),
                    (b"i:P",b"i:T"), (b"420p",b"444p")]:
            self.assertFalse(bl._valid_clock(io.BytesIO(lines.replace(a,b,1)),400,544,10))
        self.assertFalse(bl._valid_clock(io.BytesIO(lines),400,544,12))

    def test_temporary_file_failure_is_retryable_and_does_not_accumulate(self):
        def partial(video, output, *args):
            output.write_bytes(b"partial")
            raise OSError()

        with tempfile.TemporaryDirectory() as d, \
                patch.object(bl.framing, "available", return_value=True), \
                patch.object(bl.basic_contacts, "plan", return_value=[basic_contacts.Contact(0,"m",.3,.36)]), \
                patch.object(bl, "probe_dims", return_value=(400,544)), \
                patch.object(bl.shutil, "disk_usage", return_value=Mock(free=2**31)), \
                patch.object(bl, "_transcode", side_effect=partial) as encode:
            p = Path(d)/"input.mp4"
            p.write_bytes(b"original")
            retry = Mock()
            args = (str(p), "x", [Word("Masa",.3,.7)], 0., np.zeros(80), "ro")
            self.assertEqual(bl.correct(*args, deferred=retry), str(p))
            retry.assert_called_once_with()
            self.assertEqual([p], list(Path(d).iterdir()))
            retry.reset_mock()
            encode.side_effect = bl._NoReference()
            self.assertEqual(bl.correct(*args, deferred=retry), str(p))
            retry.assert_not_called()
            self.assertEqual([p], list(Path(d).iterdir()))
            with patch.object(bl.shutil, "disk_usage", return_value=Mock(free=1024)):
                self.assertEqual(bl.correct(*args, deferred=retry), str(p))
            retry.assert_called_once_with()
            self.assertEqual(encode.call_count, 2)
            self.assertEqual(p.read_bytes(), b"original")


class BasicRepair(unittest.TestCase):
    def test_approve_coherent_window_only_with_a_vowel_to_release_into(self):
        def hit(gap=4., opening=85.):
            return bl.Lip(np.array([80.,80.]), np.eye(2), np.array([0.,.5]), 40.,90.,gap,opening)
        weights = {7:.5,8:1.,9:1.,10:0.}
        ref = hit(1.6,42.)
        donor = np.full((240,160),128,np.uint8)
        donor[80,67:94] = 50
        for changes, expected in [({}, True), ({8:None}, False), ({9:ref}, False),
                                  ({10:ref}, False), ({10:None}, False),
                                  ({10:hit(2.4)}, False), ({8:hit(4.,44.)}, False)]:
            frames = {i:np.full_like(donor,128) for i in weights}
            tracks = {i:hit() for i in weights} | changes
            self.assertEqual(bl._repair(frames,tracks,donor,ref,160,weights), expected)
            self.assertEqual([i for i in frames if (frames[i]!=128).any()], [7,8,9] if expected else [])
        self.assertTrue((donor[80,67:94] == 50).all())

    def test_early_closure_and_partial_lighting_failure_are_atomic(self):
        ref = bl.Lip(np.zeros(2), np.eye(2), np.zeros(2), 42., 72., 1.65, 40.)
        opened = bl.Lip(np.zeros(2), np.eye(2), np.zeros(2), 42., 80., 4., 81.)
        donor = np.zeros((240,160),np.uint8)
        frames = {i:donor.copy() for i in range(4)}
        tracks = {i:opened for i in frames}
        weights = {0:.94,1:1.,2:1.,3:0.}
        with patch.object(bl, "_restore") as restore:
            self.assertFalse(bl._repair(frames,tracks | {0:ref},donor,ref,160,weights))
            restore.assert_not_called()
        def bad(frame, *args):
            frame[:] = 1
            if args[0] is tracks[1] and args[-1] == 1.:
                raise ValueError()
        with patch.object(bl, "_restore", side_effect=bad):
            self.assertFalse(bl._repair(frames,tracks,donor,ref,160,weights))
        self.assertFalse(any(np.any(f) for f in frames.values()))

    def test_multiple_batches_and_trim_do_not_duplicate_or_drop_frames(self):
        cue = basic_contacts.Contact(0,"m",3.42,3.50)
        group = bl._weights(cue, .12)
        self.assertIn(89,group)
        self.assertIn(90,group)
        raw = np.repeat(np.arange(201,dtype=np.uint8),160*160*3//2).tobytes()
        out = io.BytesIO()
        with patch.object(bl,"_batch",return_value=("ref",0)) as run:
            n, count, sha = bl._process(io.BytesIO(raw),out,[group],160,160)
        self.assertEqual(run.call_count,2)
        self.assertEqual(set(run.call_args.args[0]),set(group))
        self.assertEqual((n,count,sha),(0,201,hashlib.sha256(raw).hexdigest()))
        self.assertEqual(out.getvalue(),raw)

    def test_lossless_transcode_keeps_every_non_target_pixel(self):
        width = height = 160
        with tempfile.TemporaryDirectory() as d:
            clip = Path(d)/"input.mp4"
            out = Path(d)/"edit.mp4"
            exe = bl.ffmpeg_exe()
            raw = np.random.default_rng(42).integers(18,230,(15,240,160),dtype=np.uint8)
            subprocess.run([exe, "-nostdin","-v","error","-f","rawvideo","-s","160x160","-framerate",
                            "25","-pix_fmt","yuv420p","-i","-","-vf",
                            "setparams=range=tv:colorspace=bt709:color_primaries=bt709:color_trc=bt709",
                            "-c:v","libx264","-qp","0",str(clip)],check=True,input=raw.tobytes(),timeout=30)
            def edit(frames,*_):
                frames[5] = frames[5].copy()
                frames[5][60,60] = 91
                return ("ref",1)
            with patch.object(bl,"_batch",side_effect=edit):
                self.assertTrue(bl._transcode(clip,out,width,height,[{5:1.,6:1.}]))
            raw[5,60,60] = 91
            self.assertEqual(subprocess.check_output([exe,"-nostdin","-v","error","-i",str(out),
                             "-f","rawvideo","-pix_fmt","yuv420p","-"],timeout=30), raw.tobytes())
