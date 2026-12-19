import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import face_logic as FL  # noqa: E402


def grid(n=21, bump=0.0):
    ys, xs = np.mgrid[0:n, 0:n].astype(float)
    z = np.zeros_like(xs)
    if bump:
        z[n // 2, n // 2] = bump
    V = np.c_[xs.ravel(), ys.ravel(), z.ravel()]
    idx = np.arange(n * n).reshape(n, n)
    E = np.r_[np.c_[idx[:, :-1].ravel(), idx[:, 1:].ravel()], np.c_[idx[:-1].ravel(), idx[1:].ravel()]]
    return V, E


def frame():
    # eyes at z 1, chin at z 0 (face size 1), facing -y; jaw pivot behind; neck below and behind
    return FL.Frame((0.3, 0.0, 1.0), (-0.3, 0.0, 1.0), (0.0, -0.1, 0.0), (0.0, 0.6, 0.7), (0.0, 0.8, -0.6))


class Smoothing(unittest.TestCase):
    def test_taubin_removes_a_bump_where_weighted_only(self):
        V, E = grid(bump=1.0)
        on = FL.taubin(V, E, np.ones(len(V)))
        off = FL.taubin(V, E, np.zeros(len(V)))
        c = len(V) // 2
        self.assertLess(on[c, 2], 0.3)
        self.assertEqual(off[c, 2], 1.0)

    def test_taubin_keeps_a_flat_sheet_in_place(self):
        V, E = grid()
        out = FL.taubin(V, E, np.ones(len(V)))
        inner = (V[:, 0] > 2) & (V[:, 0] < 18) & (V[:, 1] > 2) & (V[:, 1] < 18)
        self.assertLess(np.abs(out[inner] - V[inner]).max(), 0.01)
        self.assertEqual(np.abs(out[:, 2]).max(), 0.0)  # flat stays flat


class Landmarks(unittest.TestCase):
    def test_frame_axes_and_size(self):
        fr = frame()
        self.assertTrue(np.allclose(fr.f, [0, -1, 0]))
        self.assertAlmostEqual(fr.size, 1.0)
        a, f, z = fr.local(np.array([[0.5, -0.2, 0.3]]))
        self.assertAlmostEqual(abs(a[0]), 0.5)
        self.assertAlmostEqual(f[0], 0.2)

    def test_jaw_line_runs_from_the_chin_back_and_up_to_the_corner(self):
        fr = frame()
        f, z = FL.jaw_line(fr, np.array([0.0, 0.3, 0.6, 0.9]), (0.6, -0.6, 0.36))
        self.assertAlmostEqual(z[0], 0.0)
        self.assertAlmostEqual(f[2], -0.6)
        self.assertAlmostEqual(z[3], 0.36)   # past the corner: stays at the corner
        self.assertTrue(np.all(np.diff(f[:3]) < 0) and np.all(np.diff(z[:3]) > 0))

    def test_neck_column_measures_a_cylinder_below_the_chin(self):
        fr = frame()
        t = np.linspace(0, 2 * np.pi, 64, endpoint=False)
        ring = np.c_[0.4 * np.cos(t), -(0.5 + 0.3 * np.sin(t)) * -1, np.full_like(t, -0.55)]
        cf, ra, rf = FL.neck_column(ring, fr, np.ones(len(ring), bool))
        self.assertAlmostEqual(ra, 0.4, places=2)
        self.assertAlmostEqual(rf, 0.3, places=2)


class DrawnFace(unittest.TestCase):
    def test_no_face_weight_no_change(self):
        V, E = grid()
        D = FL.comic_face(V, E, np.zeros(len(V)), np.zeros(len(V)), frame())
        self.assertEqual(np.abs(D).max(), 0.0)

    def test_wide_lower_face_is_narrowed_toward_the_chin(self):
        # a box-like lower face: half-width 0.6 all the way down to the chin
        fr = frame()
        zs, as_ = np.meshgrid(np.linspace(0.0, 0.8, 9), np.linspace(-0.6, 0.6, 13))
        V = np.c_[as_.ravel(), np.full(as_.size, -0.05), zs.ravel()]
        E = np.zeros((0, 2), dtype=np.int64)
        D = FL.comic_face(V, E, np.ones(len(V)), np.zeros(len(V)), fr, smooth=0, ledge=0, tuck=0, jaw="sharp")
        corner_low = (np.abs(V[:, 0]) > 0.55) & (V[:, 2] < 0.15)
        self.assertTrue(np.all(np.abs(V[corner_low, 0] + D[corner_low, 0]) < 0.45))   # pulled in near the chin
        mid = np.abs(V[:, 0]) < 0.05
        self.assertLess(np.abs(D[mid]).max(), 1e-9)                                     # the middle stays
