import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import base_fit_logic as FL  # noqa: E402


def figure(width=0.2, depth=0.12, height=1.8, toes=-1, hands=True, n=240):
    """A crude standing figure: an elliptic torso column on two leg columns, feet pointing toward
    `toes` (y sign), optional dense hand blobs at the sides."""
    pts = []
    for z in np.linspace(0.47, 0.85, 40) * height:
        for a in np.linspace(0, 2 * np.pi, n, endpoint=False):
            pts.append((width / 2 * np.cos(a), depth / 2 * np.sin(a), z))
    for sx in (-1, 1):
        for z in np.linspace(0.06, 0.47, 30) * height:
            for a in np.linspace(0, 2 * np.pi, 60, endpoint=False):
                pts.append((sx * 0.05 + 0.035 * np.cos(a), 0.035 * np.sin(a), z))
        for t in np.linspace(0, 0.12, 15):  # foot
            for zz in (0.0, 0.02):
                pts.append((sx * 0.05, toes * t, zz))
        for z in np.linspace(0.055, 0.075, 4) * height:  # ankle ring
            for a in np.linspace(0, 2 * np.pi, 12, endpoint=False):
                pts.append((sx * 0.05 + 0.03 * np.cos(a), 0.03 * np.sin(a), z))
        if hands:  # dense hands hanging in front of the hips
            r = np.random.default_rng(1)
            for _ in range(800):
                pts.append((sx * (width / 2 + 0.06) + r.normal(0, 0.01), -0.08 + r.normal(0, 0.01), 0.5 * height + r.normal(0, 0.02)))
    pts.append((0, 0, height))
    return np.array(pts, np.float32)


class Orient(unittest.TestCase):
    def test_turns_a_model_facing_plus_y(self):
        p, info = FL.orient(figure(toes=1), height=1.0)
        self.assertEqual(info["turn"], 180.0)
        self.assertAlmostEqual(float(p[:, 2].max()), 1.0, places=4)

    def test_keeps_a_model_facing_minus_y(self):
        _, info = FL.orient(figure(toes=-1))
        self.assertEqual(info["turn"], 0.0)

    def test_t_pose_is_not_laid_down(self):
        f = figure()
        arms = np.array([(x, 0, 0.82 * 1.8) for x in np.linspace(-1.0, 1.0, 400)], np.float32)
        _, info = FL.orient(np.concatenate([f, arms]))
        self.assertFalse(info["stood_up"])

    def test_centre_ignores_dense_hands(self):
        f = figure() + np.array([0.3, -0.2, 0], np.float32)
        c = FL.body_centre(f)
        self.assertAlmostEqual(float(c[0]), 0.3, delta=0.01)
        self.assertAlmostEqual(float(c[1]), -0.2, delta=0.01)


class Sections(unittest.TestCase):
    def test_torso_width_and_depth(self):
        s = FL.sections(figure(width=0.36, depth=0.2), 1.8)
        w, d = s["waist"]
        self.assertAlmostEqual(w * 1.8, 0.36, delta=0.03)
        self.assertAlmostEqual(d * 1.8, 0.2, delta=0.03)

    def test_bulkier_body_measures_bigger_and_error_shrinks(self):
        thin, big = FL.sections(figure(width=0.3), 1.8), FL.sections(figure(width=0.45), 1.8)
        self.assertGreater(big["chest"][0], thin["chest"][0])
        self.assertLess(FL.section_error(big, big), FL.section_error(thin, big))

    def test_best_macros_finds_the_minimum(self):
        m, w, e = FL.best_macros(lambda m, w: (m - 0.8) ** 2 + (w - 0.3) ** 2)
        self.assertAlmostEqual(m, 0.8, delta=0.07)
        self.assertAlmostEqual(w, 0.3, delta=0.07)


class MuscleFromDescription(unittest.TestCase):
    def test_description_bounds_the_muscle(self):
        # sections alone prefer a fat body (low muscle, high weight); the description says hulking muscular
        m, w, _ = FL.best_macros(lambda m, w: (m - 0.05) ** 2 + (w - 0.95) ** 2, muscle_range=FL.muscle_range(1.0))
        self.assertGreaterEqual(m, 0.8)
        self.assertEqual(FL.muscle_range(0.5), (0.3, 0.7))

    def test_parts(self):
        self.assertEqual(FL.part_of("upperarm01.L"), "arms")
        self.assertEqual(FL.part_of("spine03"), "torso")
        self.assertEqual(FL.part_of("lowerleg02.R"), "legs")
        self.assertIsNone(FL.part_of("head"))


class Mesh(unittest.TestCase):
    def quad(self, off):
        p = np.array([(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)], np.float32) + np.array(off, np.float32)
        return p, np.array([(0, 1, 2), (0, 2, 3)])

    def test_main_body_drops_far_parts_and_welds_split_vertices(self):
        a, ta = self.quad((0, 0, 0))
        a2, ta2 = self.quad((0, 0, 0))  # same place, split vertices: one part
        b, tb = self.quad((50, 50, 0))  # far away junk
        pts = np.concatenate([a, a2, b])
        tris = np.concatenate([ta, ta2 + 4, tb + 8])
        keep = FL.main_body(pts, tris)
        self.assertEqual(sorted(keep.tolist()), list(range(8)))

    def test_surface_samples_lie_on_the_surface(self):
        p, t = self.quad((0, 0, 2))
        s = FL.surface_samples(p, t, n=500)
        self.assertEqual(len(s), 500)
        self.assertTrue(np.allclose(s[:, 2], 2))
        self.assertTrue(((s[:, :2] >= 0) & (s[:, :2] <= 1)).all())


class Wrap(unittest.TestCase):
    def test_weights_by_part(self):
        w = FL.vertex_weights([[("spine03", 1.0)], [("head", 1.0)], [("finger2-1.L", 1.0)],
                               [("neck01", 0.5), ("head", 0.5)], []])
        self.assertEqual(w[0], 1.0)
        self.assertEqual(w[1], 0.0)
        self.assertEqual(w[2], 0.0)
        self.assertAlmostEqual(float(w[3]), 0.45)
        self.assertEqual(w[4], 0.0)
        self.assertEqual(FL.vertex_weights([[("head", 1.0)]], {"head": 0.6})[0], np.float32(0.6))

    def test_moves_only_where_close_and_facing_the_same_way(self):
        v = np.zeros((4, 3), np.float32)
        n = np.tile(np.array([0, 0, 1], np.float32), (4, 1))
        near = np.array([(0, 0, 0.02), (0, 0, 0.5), (0, 0, 0.02), (0, 0, 0.02)], np.float32)
        nn = np.array([(0, 0, 1), (0, 0, 1), (0, 0, -1), (0, 0, 1)], np.float32)
        moves, used = FL.wrap_moves(v, n, near, nn, np.array([1, 1, 1, 0], np.float32), limit=0.1)
        self.assertEqual(used.tolist(), [True, False, False, False])
        self.assertGreater(moves[0, 2], 0.015)
        self.assertTrue(np.allclose(moves[1:], 0))

    def test_smoothing_spreads_and_softens_a_spike(self):
        n = 5
        edges = np.array([(i, i + 1) for i in range(n - 1)])
        m = np.zeros((n, 3), np.float32)
        m[2, 2] = 1.0
        s = FL.smooth_moves(m, edges, n, iterations=3)
        self.assertLess(s[2, 2], 1.0)
        self.assertGreater(s[1, 2], 0.0)


if __name__ == "__main__":
    unittest.main()
