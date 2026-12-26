"""Offline Basic mouth registration and same-take YUV tests. No face assets."""
from dataclasses import replace
import json
import subprocess
import unittest
from unittest.mock import patch

import numpy as np

from adpilot.twin import basic_lips as lips, framing


W, H = 192, 160


def _seam_image(sigma=1., *, center=(96, 90), angle=0., offset=0., width=50.):
    """Thin or broad dark stripe and four synthetic landmarks, with optional tilt."""
    u, v = np.cos(angle), np.sin(angle)
    axis = np.array([[u, v], [-v, u]])
    pts = np.array([[-.5, -1.], [.5, -1.], [0., -.5], [0., 0.]]) * width @ axis + center
    y, x = np.mgrid[:H, :W]
    dx = (x-center[0])*u + (y-center[1])*v
    dy = (y-center[1])*u - (x-center[0])*v
    shade = (abs(dx) < 17) * np.exp(-.5*((dy-offset)/sigma)**2)
    return np.rint(165 - 105*shade).astype(np.uint8), pts


def _packed(opened=False, exposure=(0, 0, 0), **kwargs):
    luma, pts = _seam_image(2.4 if opened else 1., **kwargs)
    y, x = np.mgrid[:H//2, :W//2]
    cx, cy = pts[3]/2
    stripe = ((abs(y-cy) <= 2) & (abs(x-cx) <= 5)) if opened else 0
    planes = [luma.astype(int), np.full(x.shape, 107) + 13*stripe,
              np.full(x.shape, 152) - 19*stripe]
    flat = np.concatenate([(p+e).ravel() for p, e in zip(planes, exposure)])
    return flat.astype(np.uint8).reshape(H*3//2, W), pts


class BasicLipShape(unittest.TestCase):
    def test_seam_discriminates_width_at_equal_depth(self):
        y = np.arange(-11, 12)
        a = lips._seam(170. - 90*np.exp(-.5*(y-2.)**2))
        b = lips._seam(170. - 90*np.exp(-.5*((y-2.)/2.4)**2))
        self.assertAlmostEqual(a[0], 2., places=2)
        self.assertAlmostEqual(b[0], 2., places=2)
        self.assertAlmostEqual(a[2], b[2], delta=.15)
        self.assertLess(a[1], 2.45)
        self.assertGreater(b[1], a[1]+1.)
        self.assertIsNone(lips._seam(np.full(23, 85.)))
        self.assertIsNone(lips._seam(np.linspace(45., 185., 23)))

    def test_locate_tracks_tilt_and_refines_the_center(self):
        for tilt in (0., -.16, .21):
            with self.subTest(angle=tilt):
                frame, pts = _seam_image(angle=tilt, offset=2.)
                ref = lips._locate(frame, pts)
                self.assertIsNotNone(ref)
                self.assertTrue(lips._donor(ref))
                self.assertAlmostEqual(ref.width, 50.)
                np.testing.assert_allclose(ref.nose, [0., .5], atol=1e-6)
                np.testing.assert_allclose(ref.axis[0], [np.cos(tilt), np.sin(tilt)], atol=1e-6)
                np.testing.assert_allclose(ref.center, pts[3] + 2*ref.axis[1], atol=.2)
                broad = lips._locate(*_seam_image(2.4, angle=tilt))
                self.assertTrue(lips._compatible(ref, broad))
                self.assertGreater(broad.gap, ref.gap+.5)
                self.assertGreater(broad.opening, ref.opening)
                self.assertFalse(lips._donor(broad))

    def test_blank_displaced_and_inconsistent_shadows(self):
        frame, pts = _seam_image()
        self.assertIsNone(lips._locate(np.full_like(frame, 130), pts))
        self.assertIsNone(lips._locate(*_seam_image(offset=8.)))
        frame[:, :90] = np.roll(frame[:, :90], 6, axis=0)
        self.assertIsNone(lips._locate(frame, pts))
        frame[:, :90] = 170
        self.assertIsNone(lips._locate(frame, pts))

    def test_missing_nonfinite_reversed_and_invalid_points(self):
        frame, pts = _seam_image()
        for bad in (None, [], pts[:3], pts.T, pts[[1, 0, 2, 3]], np.zeros((4, 2))):
            self.assertIsNone(lips._locate(frame, bad))
        for value in (float("nan"), float("inf"), -float("inf")):
            for i in range(4):
                bad = pts.copy()
                bad[i, 0] = value
                self.assertIsNone(lips._locate(frame, bad))
        for change in (dict(width=23), dict(width=70), dict(angle=.55),
                       dict(center=(20, 90)), dict(center=(172, 90)), dict(center=(96, 145))):
            self.assertIsNone(lips._locate(*_seam_image(**change)))
        for dx, dy in ((17, 0), (0, 20), (0, -20)):
            bad = pts.copy()
            bad[2] += [dx, dy]
            self.assertIsNone(lips._locate(frame, bad))

    def test_outside_eyes_and_refined_patch_overflow(self):
        # The coarse lip landmark fits in both images. Missing eyes or a
        # refined crop extending below the last row must still cause a skip.
        # A refined y of 130 still fits in luma, but rounding makes the
        # chroma patch end at row 80, one past the last legal sample.
        for center, offset in [((96, 34), 0.), ((96, 126), 6.), ((96, 126), 4.)]:
            with self.subTest(center=center):
                self.assertIsNone(lips._locate(*_seam_image(center=center, offset=offset)))

    def test_donor_contrast_and_pose_changes(self):
        ref = lips._locate(*_seam_image())
        self.assertFalse(lips._donor(None))
        self.assertFalse(lips._compatible(ref, None))
        for attrs in [dict(depth=45.), dict(gap=.8), dict(gap=3.), dict(opening=90.)]:
            self.assertFalse(lips._donor(replace(ref, **attrs)))
        for attrs in [dict(depth=39.), dict(width=38.), dict(width=65.),
                      dict(nose=ref.nose+[.21, 0.]), dict(nose=ref.nose+[0., -.21])]:
            self.assertFalse(lips._compatible(ref, replace(ref, **attrs)))
        tilted = lips._locate(*_seam_image(angle=.36))
        self.assertIsNotNone(tilted)
        self.assertFalse(lips._compatible(ref, tilted))

    def test_reference_requires_stable_opening_frames_and_owns_copy(self):
        ref = lips._locate(*_seam_image())
        broad = lips._locate(*_seam_image(2.4))
        slim = lips._locate(*_seam_image(.9))
        frames = {k: np.full((H*3//2, W), k, np.uint8) for k in range(4)}
        for rejected in ([None, ref, broad, slim], [ref, None, None, ref],
                         [ref, replace(ref, center=ref.center+[6, 0]), None],
                         [ref, replace(ref, nose=ref.nose+[0., .22]), None]):
            self.assertIsNone(lips._reference(frames, dict(enumerate(rejected))))
        donor, chosen = lips._reference(frames, {0: ref, 1: broad, 2: slim})
        self.assertIs(chosen, slim)
        np.testing.assert_array_equal(donor, frames[2])
        self.assertFalse(np.shares_memory(donor, frames[2]))


class BasicLipRestoration(unittest.TestCase):
    def test_yuv_locality_exposure_compensation_and_feathering(self):
        donor, donor_pts = _packed(exposure=(16, 8, -8))
        ref = lips._locate(donor[:H], donor_pts)
        untouched = donor.copy()
        for angle in (0., .15):
            with self.subTest(angle=angle):
                original, pts = _packed(True, center=(106, 98), angle=angle)
                at = lips._locate(original[:H], pts)
                fixed, half, zero = (original.copy() for _ in range(3))
                for frame, weight in ((fixed, 1.), (half, .5), (zero, 0.)):
                    lips._restore(frame, at, donor, ref, H, weight)
                np.testing.assert_array_equal(zero, original)
                np.testing.assert_array_equal(donor, untouched)
                np.testing.assert_allclose(half, (original.astype(float)+fixed)/2, atol=1.)
                for k, (src, dst) in enumerate(zip(lips._planes(original, H), lips._planes(fixed, H))):
                    step = 1 if k == 0 else 2
                    yy, xx = np.indices(src.shape)
                    dx = xx*step + (step-1)/2 - at.center[0]
                    dy = yy*step + (step-1)/2 - at.center[1]
                    across = dx*np.cos(angle) + dy*np.sin(angle)
                    down = dy*np.cos(angle) - dx*np.sin(angle)
                    # Verify every sample outside a tight rotated lip ellipse.
                    outside = (across/23.)**2 + (down/10.5)**2 >= 1
                    np.testing.assert_array_equal(src[outside], dst[outside])
                    self.assertGreater(np.count_nonzero(src != dst), 10)
                y, u, v = lips._planes(fixed, H)
                self.assertAlmostEqual(int(y[98, 106]), 60, delta=2)
                self.assertEqual(int(u[49, 53]), 107)
                self.assertEqual(int(v[49, 53]), 152)
                self.assertTrue(lips._donor(lips._locate(y, pts)))

    def test_incompatible_luma_and_chroma(self):
        original, pts = _packed(True)
        at = lips._locate(original[:H], pts)
        for exposure in [(48, 0, 0), (-48, 0, 0), (0, 26, 0), (0, 0, -26)]:
            with self.subTest(exposure=exposure):
                donor, refpts = _packed(exposure=exposure)
                ref = lips._locate(donor[:H], refpts)
                saved = donor.copy()
                with self.assertRaises(ValueError):
                    lips._restore(original.copy(), at, donor, ref, H, 1.)
                np.testing.assert_array_equal(saved, donor)


class BasicLipTracking(unittest.TestCase):
    def test_track_sends_only_luma_in_bounded_batches(self):
        frame, pts = _packed()
        reply = [pts.tolist(), None] + [None]*62
        with patch.object(framing, "_run", side_effect=[json.dumps(reply).encode(), b"[null]"]) as run:
            hits = lips._track([frame]*65, H)
        self.assertEqual(len(hits), 65)
        self.assertTrue(lips._donor(hits[0]))
        self.assertTrue(all(hit is None for hit in hits[1:]))
        self.assertEqual(run.call_count, 2)
        for call, count in zip(run.call_args_list, [64, 1]):
            data, *args = call.args
            self.assertEqual(args, ["--lip-points", str(W), str(H), str(count)])
            self.assertTrue(data == frame[:H].tobytes()*count)

    def test_no_model_child_failure_and_invalid_results(self):
        frame, _ = _packed()
        with patch.object(framing, "available", return_value=False), \
                patch.object(framing.subprocess, "run") as child, self.assertRaises(ValueError):
            lips._track([frame], H)
        child.assert_not_called()
        for failure in (OSError(), subprocess.TimeoutExpired("framing", 12)):
            with patch.object(framing, "available", return_value=True), \
                    patch.object(framing.subprocess, "run", side_effect=failure), self.assertRaises(ValueError):
                lips._track([frame], H)
        for result in (b"", b"?", b"{}", b"null", b"[]", b"[null, null]"):
            with patch.object(framing, "_run", return_value=result), self.assertRaises(ValueError):
                lips._track([frame], H)
