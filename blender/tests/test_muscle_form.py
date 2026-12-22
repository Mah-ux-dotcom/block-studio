import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import muscle_form as MF  # noqa: E402


def _arm(n_t=30, n_a=36, r=0.05, L=0.3):
    """A cylinder along -z (an upper arm hanging down), front -y, outer +x."""
    pts = []
    for t in np.linspace(0, 1, n_t):
        for a in np.linspace(-np.pi, np.pi, n_a, endpoint=False):
            pts.append((r * np.sin(a), -r * np.cos(a), -t * L))
    return np.array(pts)


class ChainCoordsTest(unittest.TestCase):
    def test_front_is_zero_outer_is_ninety(self):
        P = _arm()
        t, ang, radius, rad = MF.chain_coords(P, (0, 0, 0), (0, 0, -0.3), (0, -1, 0), (1, 0, 0))
        front = (np.abs(P[:, 0]) < 1e-6) & (P[:, 1] < 0)
        outer = (P[:, 0] > 0.0499)
        self.assertLess(np.abs(ang[front]).max(), 2)
        self.assertLess(np.abs(ang[outer] - 90).max(), 3)
        self.assertAlmostEqual(float(np.median(radius)), 0.05, delta=0.005)


class SculptTest(unittest.TestCase):
    def test_deltoid_bulges_and_soft_body_untouched(self):
        P = _arm()
        chains = {"upperarm.L": ((0, 0, 0), (0, 0, -0.3), (0, -1, 0), (1, 0, 0))}
        member = np.array(["upperarm.L"] * len(P))
        D, info = MF.sculpt(P, chains, member, muscle=1.0)
        self.assertGreater(info["masses"], 0)
        out = (D[:, :2] * P[:, :2]).sum(1) / 0.05
        top_outer = (P[:, 2] > -0.06) & (P[:, 0] > 0.045)
        self.assertGreater(out[top_outer].max(), 0.004)          # the deltoid
        D0, info0 = MF.sculpt(P, chains, member, muscle=0.2)
        self.assertTrue(np.allclose(D0, 0))


if __name__ == "__main__":
    unittest.main()
