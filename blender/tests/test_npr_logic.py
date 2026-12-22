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


if __name__ == "__main__":
    unittest.main()


class FormPassTest(unittest.TestCase):
    """Shadows drawn from the form pass (the figure in plain grey under the shot's light)."""

    def body(self, groove=True):
        h, w = 160, 120
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        nx, ny = (xx - 60) / 45.0, (yy - 80) / 70.0
        mask = ((nx ** 2 + ny ** 2) <= 1).astype(np.float32)
        nz = np.sqrt(np.clip(1 - nx ** 2 - ny ** 2, 0, 1))
        light = np.clip(0.75 * nz - 0.65 * nx, 0.05, None) * 3.0      # sun from the left, > 1.0
        if groove:                                                    # a dip down the middle (linea alba)
            light *= 1 - 0.25 * np.exp(-((xx - 52) / 2.5) ** 2) * (np.abs(yy - 80) < 40)
        return mask, np.dstack([light] * 3)

    def test_clay_light_ignores_colour(self):
        mask, clay = self.body(groove=False)
        black = np.full(mask.shape + (3,), 0.03, np.float32)
        a = N.form_shadows(black, black, mask, clay=clay)[..., 3]
        b = N.form_shadows(np.ones_like(black), np.ones_like(black), mask, clay=clay)[..., 3]
        self.assertTrue(np.allclose(a, b))                 # same form, same shadows, any albedo
        right, left = a[60:100, 85:100].mean(), a[60:100, 20:35].mean()
        self.assertGreater(right, left + 0.2)              # shadow on the side away from the sun

    def test_accents_follow_grooves_not_the_outline(self):
        mask, clay = self.body()
        fine = N.shade_clay(clay, mask, 0.0)
        acc = N.form_accents(fine, mask)
        self.assertGreater(acc[60:100, 50:55].mean(), 0.5)  # the groove is drawn
        self.assertLess(acc[60:100, 30:42].mean(), 0.1)     # the smooth form beside it is not
        edge = (mask > 0) & (N.blur(mask, 2.0) < 0.9)
        self.assertLess(acc[edge].mean(), 0.05)             # the silhouette is left to the outline
        plain = N.shade_clay(self.body(groove=False)[1], mask, 0.0)
        smooth = N.form_accents(plain, mask)
        # a smooth form gets no muscle in the light (no template); past the terminator it gets the
        # core shadow, the darkest band before reflected light, as drawn on any round form
        self.assertLess(smooth[plain > 0.5].max(), 0.5)
        self.assertGreater(smooth[(plain < 0.3) & (mask > 0)].mean(), 0.1)
