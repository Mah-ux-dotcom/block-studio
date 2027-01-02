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

    def test_background_is_one_tone_per_surface_through_a_light_falloff(self):
        # a mid-blue wall lit from one end: the light falls off smoothly across it
        h, w = 60, 200
        albedo = np.full((h, w, 3), (0.25, 0.42, 0.62), dtype=np.float32)
        fall = np.linspace(1.0, 0.55, w, dtype=np.float32)[None, :, None]
        lit = np.clip(albedo * 1.5 * fall, 0, 1)
        out = N.background(lit, albedo, "manga")
        self.assertTrue(np.allclose(out, N.TONE))
        # a light ceiling that only gets bounce light stays white; a dark corner in real shadow goes darker
        a = np.full((h, w), 0.95, dtype=np.float32)
        lev = N.background_levels(a, np.full((h, w), 0.6, dtype=np.float32), np.full((h, w), 0.1, dtype=np.float32))
        self.assertTrue(np.allclose(lev, N.WHITE))
        lev = N.background_levels(a, np.full((h, w), 0.2, dtype=np.float32), np.full((h, w), 0.1, dtype=np.float32))
        self.assertTrue(np.allclose(lev, N.TONE))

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


def test_cel_figure_makes_three_hard_bands():
    import numpy as np
    from npr_logic import cel_figure, CEL_TONES
    ramp = np.tile(np.linspace(0.1, 0.9, 200, dtype=np.float32), (40, 1))
    rgb = np.dstack([ramp] * 3)
    out = cel_figure(rgb, np.ones((40, 200), np.float32))
    levels = np.unique(np.round(out[20, 10:190:5, 0], 2))
    assert all(np.isclose(levels, c[0], atol=0.006).any() for c in CEL_TONES)
    assert len(levels) <= 5  # three tones, at most a pixel of antialiasing between them


def test_mood_for_picks_time_of_day_interior_or_the_asked_mood():
    from npr_logic import mood_for
    assert mood_for("day") == "day" and mood_for("day", interior=True) == "interior"
    assert mood_for("night", interior=True) == "night" and mood_for("day", mood="dramatic") == "dramatic"
    assert mood_for("day", mood="nonsense") == "day"


def test_painted_background_paints_a_white_sky_blue_and_darkens_the_edges():
    import numpy as np
    from npr_logic import painted_background
    h, w = 120, 80
    lit = np.full((h, w, 3), 0.55, np.float32)
    albedo = np.full((h, w, 3), 0.5, np.float32)
    lit[:40], albedo[:40] = 0.85, 1.0  # a washed-out sky over the ground
    out = painted_background(lit, albedo, "day")
    sky = out[5:30, 30:50]
    assert sky[..., 2].mean() > sky[..., 0].mean() + 0.1  # blue, not white
    ground = out[60:110]
    assert ground[:, :6].mean() < ground[:, 35:45].mean()  # vignette: the edges fall darker
    night = painted_background(lit, albedo, "night")
    assert night[60:110].mean() < ground.mean()
