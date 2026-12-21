import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import face_logic as FL  # noqa: E402
import finish_logic as F  # noqa: E402
import muscle_logic as ML  # noqa: E402


class MuscleLinesTest(unittest.TestCase):
    def test_more_lines_for_more_muscle(self):
        lean, hulk = ML.lines_for(0.3), ML.lines_for(1.0)
        self.assertLess(len(lean), len(hulk))
        self.assertIn("clavicle", [l["name"] for l in lean])
        self.assertIn("abs_1", [l["name"] for l in hulk])
        self.assertNotIn("abs_1", [l["name"] for l in ML.lines_for(0.7, "female")])

    def test_every_line_on_a_known_chain(self):
        for ln in ML.LINES:
            self.assertIn(ln["chain"], ML.CHAINS)
            self.assertGreaterEqual(len(ln["pts"]), 2)
            for t, _a in ln["pts"]:
                self.assertTrue(0.0 <= t <= 1.0)

    def test_sides(self):
        self.assertEqual(ML.sides({"side": "centre"}), ("",))
        self.assertEqual(ML.sides({"side": "both"}), (".L", ".R"))

    def test_resample_keeps_ends(self):
        r = ML.resample([(0.0, 0.0), (1.0, 90.0)], 5)
        self.assertEqual(len(r), 5)
        self.assertAlmostEqual(r[0][0], 0.0)
        self.assertAlmostEqual(r[-1][1], 90.0)

    def test_direction(self):
        d = ML.direction((0, -1, 0), (1, 0, 0), 90)
        self.assertAlmostEqual(d[0], 1.0)
        d = ML.direction((0, -1, 0), (1, 0, 0), 0)
        self.assertAlmostEqual(d[1], -1.0)

    def test_runs_and_taper(self):
        self.assertEqual(ML.runs([1, 1, 1, 0, 1, 1, 0, 1, 1, 1, 1], 3), [[0, 1, 2], [7, 8, 9, 10]])
        t = ML.taper(9, 2.0)
        self.assertLess(t[0], t[4])
        self.assertAlmostEqual(t[4], 2.0)


class MuscleShadeTest(unittest.TestCase):
    def test_shift(self):
        a = np.zeros((5, 5), np.float32)
        a[2, 2] = 1
        self.assertEqual(F.shift(a, 1, -1)[3, 1], 1)
        self.assertEqual(F.shift(a, -2, 2)[0, 4], 1)

    def test_wedge_on_light_side(self):
        h, w = 80, 80
        rgb = np.full((h, w, 3), 0.85, np.float32)
        skin = np.ones((h, w), np.float32)
        line = np.zeros((h, w), np.float32)
        line[20:60, 40] = 1
        out, wedge = F.muscle_shade(rgb, line, skin, np.array([0.0, -1.0]), reach=6)
        # light from the left: the shadow lies left of the line, not right
        self.assertGreater(wedge[40, 36], 0.5)
        self.assertLess(wedge[40, 46], 0.1)
        self.assertLess(out[40, 36, 0], rgb[40, 36, 0])


class NeckTest(unittest.TestCase):
    def frame(self):
        return FL.Frame((0.03, 0, 0.1), (-0.03, 0, 0.1), (0, -0.05, 0.0), (0, 0, 0.05), (0, 0, -0.1))

    def test_wide_neck_is_narrowed(self):
        fr = self.frame()
        ang = np.linspace(0, 2 * np.pi, 24, endpoint=False)
        V = np.array([[0.12 * np.cos(t), 0.06 * np.sin(t), z] for z in np.linspace(-0.12, -0.02, 8) for t in ang])
        D, info = FL.neck_fit(V, np.ones(len(V)), fr, head_half=0.08, cap=0.8)
        self.assertTrue(info["scaled"])
        self.assertLess(np.abs((V + D)[:, 0]).max(), 0.12 * 0.95)

    def test_thin_neck_untouched(self):
        fr = self.frame()
        ang = np.linspace(0, 2 * np.pi, 24, endpoint=False)
        V = np.array([[0.04 * np.cos(t), 0.04 * np.sin(t), z] for z in np.linspace(-0.12, -0.02, 8) for t in ang])
        D, info = FL.neck_fit(V, np.ones(len(V)), fr, head_half=0.08, cap=0.8)
        self.assertFalse(info["scaled"])
        self.assertEqual(np.abs(D).max(), 0)

    def test_head_scale_bounded(self):
        V = np.array([[0.0, 0.0, 0.2], [0.1, 0.0, 0.1]])
        D, k = FL.head_scale(V, np.ones(2), (0, 0, 0), neck_over_head=3.0, cap=0.8)
        self.assertAlmostEqual(k, 1.14)
        D, k = FL.head_scale(V, np.ones(2), (0, 0, 0), neck_over_head=0.7, cap=0.8)
        self.assertEqual(k, 1.0)
        self.assertEqual(np.abs(D).max(), 0)


if __name__ == "__main__":
    unittest.main()
