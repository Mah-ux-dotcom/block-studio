import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

try:
    import numpy as np
    import npr_logic as N
except ImportError:  # numpy ships with Blender; plain CI python may not have it
    np = None


def scene(h=120, w=200):
    """A grey-skinned 'character' block lit on its left half, on a mid-grey room."""
    albedo = np.full((h, w, 3), 0.5, dtype=np.float32)
    mask = np.zeros((h, w), dtype=np.float32)
    mask[20:100, 60:140] = 1
    albedo[20:100, 60:140] = (0.8, 0.6, 0.5)
    lit = albedo.copy()
    lit[20:100, 100:140] *= 0.35          # right half of the character in shadow
    return lit, albedo, mask


@unittest.skipIf(np is None, "numpy not installed")
class NprTests(unittest.TestCase):
    def test_blur_keeps_flat_values_and_shape(self):
        a = np.full((30, 40, 3), 0.25, dtype=np.float32)
        b = N.blur(a, 3.0)
        self.assertEqual(b.shape, a.shape)
        self.assertTrue(np.allclose(b, 0.25, atol=1e-5))

    def test_shade_splits_light_and_shadow(self):
        lit, albedo, mask = scene()
        s = N.shade(lit, albedo, mask)
        self.assertGreater(s[60, 70], 0.8)
        self.assertLess(s[60, 130], 0.5)

    def test_manhwa_two_tone_with_warm_shadow(self):
        lit, albedo, mask = scene()
        out = N.manhwa_colour(lit, albedo, mask)
        lightc, shadowc = out[60, 70], out[60, 130]
        self.assertTrue(np.allclose(lightc, albedo[60, 70] * 1.04, atol=0.03))
        # shadow is the same colour multiplied by the warm tint: red keeps more than green and blue
        ratio = shadowc / (albedo[60, 130] * 1.04)
        self.assertGreater(ratio[0], ratio[1])
        self.assertGreater(ratio[2], ratio[1])

    def test_manga_levels(self):
        lit, albedo, mask = scene()
        albedo[20:40, 60:140] = 0.05   # black hair band
        lit[20:40, 60:140] = 0.04
        out = N.manga_levels(lit, albedo, mask, "medium")
        self.assertEqual(out[60, 70], N.WHITE)   # light skin, lit
        self.assertAlmostEqual(float(out[60, 130]), N.HATCH, places=5)  # skin in shadow
        self.assertEqual(out[30, 80], N.BLACK)   # black hair
        levels = np.array([N.BLACK, N.HATCH, N.TONE, N.WHITE], dtype=np.float32)
        self.assertTrue(np.isin(out, levels).all())

    def test_close_up_focus_lines_stay_behind_the_cast(self):
        lit, albedo, mask = scene()
        out = N.manga_levels(lit, albedo, mask, "close", focus=(100, 60))
        bg = mask < 0.5
        self.assertTrue((out[bg] == N.BLACK).any())               # strokes drawn in the room
        self.assertGreater((out[bg] == N.WHITE).mean(), 0.5)       # on mostly white paper
        self.assertEqual(out[60, 70], N.WHITE)                     # the character is untouched

    def test_strokes_taper_and_draw(self):
        w = N.stroke_widths(21, 4.0, seed=1)
        self.assertLess(w[0], w[10])
        self.assertLess(w[-1], w[10])
        cov = N.draw_strokes(60, 100, [(np.array([[10, 30], [90, 30]]), np.array([3.0, 3.0]))])
        self.assertAlmostEqual(float(cov[30, 50]), 1.0)
        self.assertEqual(float(cov[10, 50]), 0.0)
        self.assertEqual(float(cov[30, 2]), 0.0)

    def test_silhouette_outlines_outside_the_mask(self):
        mask = np.zeros((60, 60), dtype=np.float32)
        mask[20:40, 20:40] = 1
        edge = N.silhouette(mask, 3.0)
        self.assertGreater(edge[30, 18], 0.5)    # just outside the edge
        self.assertLess(edge[30, 30], 0.05)      # not inside the figure
        self.assertLess(edge[5, 5], 0.05)        # not far away

    def test_melanin_colours(self):
        dark, light = N.melanin_srgb(0.95), N.melanin_srgb(0.1)
        self.assertLess(sum(dark), sum(light))
        red = N.melanin_srgb(0.4, 1.0)
        self.assertGreater(red[0], red[2] * 2)


class DrawnFigureTest(unittest.TestCase):
    def test_line_art_covers_what_is_inside_it_and_nothing_outside(self):
        a = N.np.zeros((80, 80), dtype=N.np.float32)
        a[20:, 20:22] = a[20:, 58:60] = 1   # a figure cut off by the bottom edge
        a[20:22, 20:38] = a[20:22, 40:60] = 1  # with a 2 px gap in its outline
        inside = N.enclosed(a, gap=3)
        self.assertTrue(inside[50, 40] and inside[79, 40])
        self.assertFalse(inside[50, 8] or inside[8, 40] or inside[50, 72])
        self.assertFalse(N.enclosed(N.np.zeros((20, 20), dtype=N.np.float32)).any())

    def test_joint_lines_follow_the_slab_grid(self):
        lines = N.joint_lines(0, 2.4, 0, 1.2, 0.6, 0.4)
        flat = sorted({round(l[0][1], 3) for l in lines if l[0][1] == l[-1][1]})
        self.assertEqual(flat, [0.4, 0.8])
        def across(y):
            return sorted({round(l[0][0], 3) for l in lines if l[0][0] == l[-1][0] and abs(l[0][1] - y) < 1e-6})
        self.assertEqual(across(0), [0.3, 0.9, 1.5, 2.1])
        self.assertEqual(across(0.4), [0.6, 1.2, 1.8])
        self.assertTrue(all(len(l) >= 3 for l in lines))

    def test_a_figure_cut_off_at_the_side_is_covered_where_the_mannequin_stands(self):
        a = N.np.zeros((80, 80), dtype=N.np.float32)
        a[20:22, :30] = a[20:, 28:30] = 1  # body leaving the panel at the left and the bottom
        body = N.np.zeros((80, 80), dtype=bool)
        body[24:, :26] = True
        inside = N.enclosed(a, gap=3, body=body)
        self.assertTrue(inside[50, 10])
        self.assertFalse(inside[10, 10] or inside[50, 60])
        self.assertTrue(not N.enclosed(a, gap=3, body=N.np.zeros((80, 80), dtype=bool))[50, 10])


if __name__ == "__main__":
    unittest.main()
