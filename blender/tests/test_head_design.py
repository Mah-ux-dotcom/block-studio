import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import head_design as HD  # noqa: E402


def _head(H=0.25, chin=1.75, half=0.4):
    """A box-like face: every slice as wide as `half` heads, points across it, all in front (y<0)."""
    pts = []
    for h in np.linspace(0.0, 0.62, 32):
        for r in np.linspace(-1, 1, 11):
            pts.append((r * half * H, -0.05, chin + h * H))
    return np.array(pts)


class JawStyleTest(unittest.TestCase):
    def test_from_spec(self):
        self.assertEqual(HD.jaw_style({"face": {"jaw": "square"}}), "square")
        self.assertEqual(HD.jaw_style({"description": "a man with a round face"}), "round")
        self.assertEqual(HD.jaw_style({}), "sharp")


class HeadOutlineTest(unittest.TestCase):
    def test_box_face_becomes_the_designed_v(self):
        H, chin = 0.25, 1.75
        V = _head(H, chin)
        sel = np.ones(len(V), bool)
        D, info = HD.head_outline(V, sel, chin, H, 0.0, ear_y=0.0, style="sharp")
        P = V + D
        hs, ws = HD.outline("sharp")
        for h in (0.02, 0.15, 0.27, 0.45):
            row = np.abs((V[:, 2] - chin) / H - h) < 0.012
            got = np.abs(P[row, 0]).max() / H
            self.assertAlmostEqual(got, float(np.interp(h, hs, ws)), delta=0.03)
        # the centre line (nose, mouth) does not move
        mid = np.abs(V[:, 0]) < 1e-9
        self.assertTrue(np.allclose(D[mid], 0))

    def test_behind_the_ears_untouched(self):
        H, chin = 0.25, 1.75
        V = _head(H, chin)
        V[:, 1] = 0.2      # all behind the ears
        D, _ = HD.head_outline(V, np.ones(len(V), bool), chin, H, 0.0, ear_y=0.0)
        self.assertTrue(np.allclose(D, 0))


class NeckDetailTest(unittest.TestCase):
    def test_tendons_and_apple_push_out(self):
        H, chin = 0.25, 1.75
        pts = []
        for z in np.linspace(chin - 0.5 * H, chin, 25):
            for a in np.linspace(0, 2 * np.pi, 36, endpoint=False):
                pts.append((0.06 * np.cos(a), 0.06 * np.sin(a), z))
        V = np.array(pts)
        D, info = HD.neck_detail(V, np.ones(len(V)), chin, H, 0.0, 0.0, ear_y=0.0, neck_half=0.06,
                                 notch_z=chin - 0.5 * H)
        out = (D[:, :2] * V[:, :2]).sum(1)
        self.assertGreaterEqual(out.min(), -1e-12)   # only outward
        self.assertGreater(info["most_cm"], 0.2)
        front = (np.abs(V[:, 0]) < 0.01) & (V[:, 1] < 0) & (np.abs(V[:, 2] - (chin - 0.22 * H)) < 0.01)
        self.assertGreater(np.linalg.norm(D[front], axis=1).max(), 0.0015)   # the Adam's apple


if __name__ == "__main__":
    unittest.main()
