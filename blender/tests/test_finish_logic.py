import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import finish_logic as F  # noqa: E402


def panel():
    """A light background with a red disc outlined in dark ink, and a shadowed half."""
    h, w = 120, 120
    y, x = np.mgrid[0:h, 0:w]
    rgb = np.full((h, w, 3), 0.9, np.float32)
    r = np.hypot(x - 60, y - 60)
    disc = r < 35
    rgb[disc] = (0.85, 0.15, 0.15)
    rgb[disc & (x > 70)] = (0.55, 0.08, 0.1)  # shade side
    rgb[(r >= 35) & (r < 37)] = (0.05, 0.05, 0.05)  # outline
    return rgb, r


class FinishLogic(unittest.TestCase):
    def test_gauss_keeps_mean_and_smooths(self):
        a = np.zeros((21, 21), np.float32)
        a[10, 10] = 1
        g = F.gauss(a, 1.0)
        self.assertAlmostEqual(float(g.sum()), 1.0, places=4)
        self.assertGreater(g[10, 10], g[10, 12])
        self.assertFalse(np.allclose(F.gauss(a, 0.9), F.gauss(a, 1.44)))  # small sigmas differ (box blur rounded them)

    def test_ink_follows_the_outline_not_flat_areas(self):
        rgb, r = panel()
        a = F.ink(rgb)
        self.assertGreater(a[(r > 34) & (r < 38)].mean(), 0.6)
        self.assertLess(a[r < 20].mean(), 0.05)
        self.assertLess(a[r > 50].mean(), 0.05)

    def test_blender_lines_only_where_the_drawing_has_an_edge(self):
        rgb, r = panel()
        contour = np.zeros(r.shape, np.float32)
        contour[(r > 34) & (r < 38)] = 1  # agrees with the drawing
        contour[10:12, 10:110] = 1  # a line where the drawing is flat: dropped
        a = F.ink(rgb, contour)
        self.assertGreater(a[(r > 34) & (r < 38)].mean(), 0.8)
        self.assertLess(a[10:12, 20:100].mean(), 0.2)

    def test_clean_colour_keeps_levels_and_edges(self):
        rgb, r = panel()
        noisy = np.clip(rgb + np.random.default_rng(1).normal(0, 0.04, rgb.shape).astype(np.float32), 0, 1)
        c = F.clean_colour(noisy, saturation=1.0, contrast=1.0)
        lit = (r < 20) & (np.mgrid[0:120, 0:120][1] < 62)
        self.assertLess(c[lit].std(axis=0).mean(), noisy[lit].std(axis=0).mean() * 0.6)  # smoother
        self.assertAlmostEqual(float(c[lit, 0].mean()), 0.85, delta=0.05)  # same colour
        self.assertLess(float(c[(r > 35.5) & (r < 36.5)].mean()), 0.35)  # the outline survives

    def test_cel_layers(self):
        rgb, r = panel()
        cel = F.cel(rgb, k=6)
        self.assertEqual(cel["flats"].shape, rgb.shape)
        self.assertGreater(cel["shadow"][(r < 30) & (np.mgrid[0:120, 0:120][1] > 75)].mean(), 0.5)
        self.assertLess(cel["shadow"][(r < 30) & (np.mgrid[0:120, 0:120][1] < 50)].mean(), 0.3)
        out = F.composite(cel["colour"], np.ones(r.shape, np.float32))
        self.assertTrue(np.allclose(out, (0.10, 0.07, 0.07), atol=1e-5))


if __name__ == "__main__":
    unittest.main()
