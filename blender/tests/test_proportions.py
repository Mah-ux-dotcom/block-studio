import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import proportion_logic as PL  # noqa: E402


class BodyTypeTest(unittest.TestCase):
    def test_words(self):
        self.assertEqual(PL.body_type({"description": "a lean athletic man"}), "lean")
        self.assertEqual(PL.body_type({"description": "a hulking muscular bald man"}), "big")
        self.assertEqual(PL.body_type({"description": "a man with short hair"}), "balanced")
        self.assertEqual(PL.body_type({"description": "a lean man", "bodyType": "big"}), "big")
        self.assertEqual(PL.body_type({"weight": 0.8, "muscle": 1.0}), "big")


class HeadFitTest(unittest.TestCase):
    def test_head_sized_and_eye_line_centred(self):
        # a column body 2.0 tall; a head from chin 1.8 to crown 2.0 with eyes at 1.91 (eye line 0.45)
        zs = np.linspace(0.0, 2.0, 201)
        V = np.c_[np.zeros_like(zs), np.zeros_like(zs), zs]
        chin, crown, eye = 1.8, 2.0, 1.91
        w = np.clip((zs - 1.7) / 0.1, 0, 1)
        pivot = np.array([0.0, 0.0, 1.75])
        D, info = PL.head_fit(V, w, pivot, eye, chin, crown, 2.0, heads=8.0)
        P = V + D
        i_eye, i_chin, i_crown = 191, 180, 200
        H = P[i_crown, 2] - P[i_chin, 2]
        self.assertAlmostEqual((P[i_crown, 2] - P[i_eye, 2]) / H, 0.5, places=2)
        self.assertAlmostEqual((P[:, 2].max() - P[:, 2].min()) / H, 8.0, delta=0.1)
        self.assertGreater(info["head_scale"], 1.0)

    def test_bounded(self):
        zs = np.linspace(0.0, 2.0, 21)
        V = np.c_[np.zeros_like(zs), np.zeros_like(zs), zs]
        _D, info = PL.head_fit(V, np.ones(21), np.zeros(3), 1.9, 1.8, 2.0, 2.0, heads=2.0)
        self.assertLessEqual(info["head_scale"], 1.35)


class MeasureTest(unittest.TestCase):
    def test_check_ranges(self):
        rows = PL.check({"heads_tall": 8.2, "eye_line": 0.45}, "balanced")
        d = {n: ok for n, _v, _r, ok in rows}
        self.assertTrue(d["heads_tall"])
        self.assertFalse(d["eye_line"])

    def test_shoulder_span(self):
        V = np.array([[-0.3, 0, 1.6], [0.3, 0, 1.6], [-0.6, 0, 1.2], [0.6, 0, 1.2]])
        self.assertAlmostEqual(PL.shoulder_span(V, np.ones(4, bool), 1.6, 0.25), 0.6)


if __name__ == "__main__":
    unittest.main()


class NeckShapeTest(unittest.TestCase):
    def test_wide_neck_narrowed_and_traps_lowered(self):
        H = 0.25
        chin = 1.75
        pts = []
        for z in np.linspace(chin - 0.7 * H, chin - 0.02, 30):
            # a column twice too wide, with trap-like points high up beside it
            for x in (-0.12, -0.08, 0.08, 0.12):
                pts.append((x, 0.0, z))
        pts.append((0.2, 0.0, chin - 0.2 * H))   # trap point well above the slope
        V = np.array(pts)
        D, info = PL.neck_shape(V, head_half=0.09, chin_z=chin, H=H, shoulder_z=chin - 0.7 * H,
                                shoulder_half=0.3, neck_ratio=0.6, trap_top=0.45)
        P = V + D
        upper = (V[:, 2] > chin - 0.3 * H) & (np.abs(V[:, 0]) <= 0.12)
        self.assertLess(np.abs(P[upper, 0]).max(), 0.12)
        self.assertLess(P[-1, 2], V[-1, 2])
        self.assertGreater(info["traps_lowered_cm"], 0)


class JawSpanTest(unittest.TestCase):
    def test_only_the_face_in_front_of_the_ears(self):
        H, chin = 0.25, 1.75
        z = chin + PL.JAW_PROBE * H
        V = np.array([(-0.06, -0.05, z), (0.06, -0.05, z), (-0.2, 0.05, z), (0.2, 0.05, z)])
        sel = np.ones(4, bool)
        self.assertAlmostEqual(PL.jaw_span(V, sel, chin, H, front_y=0.0), 0.12)
        self.assertAlmostEqual(PL.jaw_span(V, sel, chin, H), 0.4)
