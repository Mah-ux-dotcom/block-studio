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

    def test_the_room_is_flat_colour_with_crisp_edges(self):
        rng = np.random.default_rng(1)
        lit = np.full((120, 200, 3), 0.7, dtype=np.float32)
        lit[:, 100:] = 0.3
        lit += rng.normal(0, 0.03, lit.shape).astype(np.float32)
        mask = np.zeros((120, 200), dtype=np.float32)
        mask[40:80, 20:50] = 1
        lit[40:80, 20:50] = (1, 0, 0)
        out = N.painted_room(lit, mask, "close")
        self.assertLess(out[5:35, 5:90].std(), lit[5:35, 5:90].std() * 0.7)   # grain gone
        self.assertGreater(out[20, 90, 0] - out[20, 110, 0], 0.3)              # the edge is still sharp
        around = out[34:38, 25:45]
        self.assertLess(float(np.abs(around[..., 0] - around[..., 1]).max()), 0.1)  # nobody's colour leaks into the wall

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
        out = N.manga_levels(lit, albedo, mask, "close", focus=(100, 60), feeling="anger")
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

    def test_mask_box(self):
        mask = np.zeros((100, 200), dtype=np.float32)
        self.assertIsNone(N.mask_box(mask))
        mask[20:60, 50:100] = 1
        self.assertEqual(N.mask_box(mask), [0.25, 0.2, 0.5, 0.6])

    def redrawn(self):
        """Light skin with a thin pen line, black hair, brown hair; an orange room on the right."""
        rgb = np.full((120, 200, 3), (0.9, 0.78, 0.7), dtype=np.float32)
        rgb[60:62, 10:90] = 0.35
        rgb[:30, :50] = 0.05
        rgb[:30, 50:100] = (0.22, 0.12, 0.06)
        rgb[:, 100:] = (0.8, 0.4, 0.2)
        mask = np.zeros((120, 200), dtype=np.float32)
        mask[:, :100] = 1
        return rgb, mask

    def test_manhwa_ink_deepens_lines_and_keeps_colour(self):
        rgb, mask = self.redrawn()
        out = N.ink_manhwa(rgb, mask)
        self.assertLess(out[60, 50].max(), rgb[60, 50].max() * 0.8)   # the pen line is clearly deeper, not a black blot
        np.testing.assert_allclose(out[100, 50], rgb[100, 50], atol=0.03)   # skin is untouched
        self.assertLess(out[10, 20].max(), 0.03)                      # black hair is solid
        self.assertGreater(out[10, 75, 0], out[10, 75, 2] * 2)        # brown hair is still brown
        self.assertGreater(out[10, 75, 0], 0.15)
        self.assertLess(np.ptp(out[60, 180]), np.ptp(rgb[60, 180]))   # the room is calmer

    def test_silhouette_lines_are_heavier_than_inner_lines(self):
        y = np.full((1280, 400), 0.8, dtype=np.float32)
        mask = np.zeros_like(y); mask[:, 100:300] = 1
        y[:, 103:105] = 0.1; y[:, 199:201] = 0.1; y[:, 296:298] = 0.1
        y[:, 230:296] *= 0.45                                       # shadow on the right
        w = N.weighted_lines(y, mask, 1.0)[640]
        self.assertGreater(w[90:125].sum(), w[185:215].sum())       # contour over inner line
        self.assertEqual(w[:90].max(), 0)                           # nothing invented outside
        self.assertEqual(w[140:180].max(), 0)                       # nor where nothing was drawn

    def test_manga_ink_plan_from_a_redraw(self):
        rgb, mask = self.redrawn()
        room = np.full(mask.shape, N.TONE, dtype=np.float32)
        out = N.ink_redraw(rgb, room, mask)
        self.assertEqual(out[100, 50], N.WHITE)
        self.assertEqual(out[60, 50], N.BLACK)
        self.assertEqual(out[10, 20], N.BLACK)
        self.assertTrue((out[:, 100:] == np.float32(N.TONE)).all())   # the room stays Blender's
        self.assertTrue(np.isin(out, np.array([N.BLACK, N.HATCH, N.TONE, N.WHITE], dtype=np.float32)).all())

    def test_manga_redraw_has_no_tone_halo(self):
        rgb, mask = self.redrawn()
        core = np.zeros_like(mask)
        core[:, :70] = 1                                             # the 3D outline ends before the grown mask
        rgb[80:, 70:100] = 0.45                                      # leftover room colour in between
        out = N.ink_redraw(rgb, np.full(mask.shape, N.WHITE, dtype=np.float32), mask, core)
        self.assertEqual(out[105, 85], N.WHITE)

    def test_melanin_colours(self):
        dark, light = N.melanin_srgb(0.95), N.melanin_srgb(0.1)
        self.assertLess(sum(dark), sum(light))
        red = N.melanin_srgb(0.4, 1.0)
        self.assertGreater(red[0], red[2] * 2)


if __name__ == "__main__":
    unittest.main()
