import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import finish_logic as F  # noqa: E402
import npr_logic as N  # noqa: E402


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


class SkinAndSpecks(unittest.TestCase):
    def test_components_and_drop_small(self):
        a = np.zeros((40, 60), np.float32)
        a[5:7, 5:55] = 1.0      # a long stroke (100 px)
        a[20:22, 20:22] = 1.0   # a speck (4 px)
        a[30:32, 40:43] = 1.0   # another speck
        lab, areas = F.components(a > 0.5)
        self.assertEqual(sorted(areas[areas > 0].tolist()), [4, 6, 100])
        out = F.drop_small(a, 20)
        self.assertGreater(out[6, 30], 0.9)
        self.assertEqual(out[21, 21], 0.0)
        self.assertEqual(out[31, 41], 0.0)

    def test_background_specks_dropped_cast_kept(self):
        rng = np.random.default_rng(1)
        rgb = np.full((120, 120, 3), 0.8, np.float32)
        for _ in range(60):  # stone texture: small dark flecks all over
            y, x = rng.integers(2, 118, 2)
            rgb[y:y + 2, x:x + 2] = 0.55
        rgb[30:90, 50:70] = 0.35  # a character
        cast = np.zeros((120, 120), np.float32)
        cast[30:90, 50:70] = 1.0
        a = F.ink(rgb, cast=cast)
        bg = np.ones((120, 120), bool)
        bg[20:100, 40:80] = False
        self.assertLess((a[bg] > 0.5).mean(), 0.002)
        self.assertGreater(a[60, 49:52].max(), 0.6)  # the character's outline

    def test_skin_like(self):
        cols = {"lit": (217, 165, 140), "shadow": (154, 94, 82), "red_hair": (200, 40, 30),
                "white_shirt": (240, 238, 235), "black_hair": (25, 22, 24), "blue": (40, 60, 160)}
        v = {k: float(F.skin_like(np.array(c, np.float32)[None, None] / 255)[0, 0]) for k, c in cols.items()}
        self.assertGreater(v["lit"], 0.8)
        self.assertGreater(v["shadow"], 0.5)
        for k in ("red_hair", "white_shirt", "black_hair", "blue"):
            self.assertLess(v[k], 0.1, k)
        # an over-saturated drawn hand is skin only inside a skin mask
        hand = np.array([237, 85, 66], np.float32)[None, None] / 255
        self.assertLess(float(F.skin_like(hand)[0, 0]), 0.5)
        self.assertGreater(float(F.skin_like(hand, lenient=True)[0, 0]), 0.8)
        for red in ((200, 40, 30), (230, 30, 20)):
            self.assertLess(float(F.skin_like(np.array(red, np.float32)[None, None] / 255, lenient=True)[0, 0]), 0.2)

    def test_skin_cel_matches_reference(self):
        # an orange-ish, over-lit face with soft shading -> the reference tan with a hard cel shadow
        h, w = 60, 80
        grad = np.linspace(1.0, 0.55, w, dtype=np.float32)[None, :, None]
        rgb = np.broadcast_to(np.array([0.92, 0.6, 0.42], np.float32) * grad, (h, w, 3)).copy()
        skin = np.ones((h, w), np.float32)
        out, wgt = F.skin_cel(rgb, skin, (0.85, 0.65, 0.55))
        self.assertGreater(wgt[30, 40], 0.9)
        lit, shade = out[30, 5], out[30, 70]
        self.assertTrue(np.allclose(lit, [0.85, 0.65, 0.55], atol=0.08), lit)
        ratio = shade / lit
        self.assertTrue(np.allclose(ratio, F.SKIN_SHADOW, atol=0.08), ratio)
        # the shadow edge is hard: a few pixels from lit to shadow
        row = N.luminance(out[30])
        steps = np.abs(np.diff(row))
        self.assertGreater(steps.max(), 0.04)


class Stains(unittest.TestCase):
    def test_lime_blotch_on_white_shirt_is_painted_out(self):
        ref = np.full((60, 60, 3), 0.97, np.float32)           # the 3D render: a white shirt
        rgb = ref.copy()
        rgb[20:35, 20:35] = (0.98, 1.0, 0.71)                  # the redraw's lime blotch
        rgb[45:55, 5:15] = 0.6                                 # a grey fold: not a stain
        st = F.stains(rgb, ref)
        self.assertGreater(st[27, 27], 0.9)
        self.assertLess(st[50, 10], 0.1)
        out = F.fill(rgb, st)
        self.assertLess(abs(out[27, 27, 1] - out[27, 27, 2]), 0.08)

    def test_dark_jeans_are_not_a_stain(self):
        ref = np.full((40, 40, 3), (0.1, 0.22, 0.6), np.float32)   # bright blue jeans in the render
        rgb = np.full((40, 40, 3), (0.1, 0.14, 0.19), np.float32)  # drawn as dark navy
        self.assertLess(F.stains(rgb, ref).max(), 0.05)


class CleanRound4(unittest.TestCase):
    def test_colour_lock_restores_lost_jeans_blue_only(self):
        albedo = np.zeros((40, 40, 3), np.float32)
        albedo[:, :20] = (0.15, 0.25, 0.6)        # blue jeans in the 3D design
        albedo[:, 20:] = (0.4, 0.25, 0.15)        # a brown 3D wig ...
        rgb = np.zeros_like(albedo)
        rgb[:, :20] = (0.45, 0.45, 0.47)          # ... the redraw lost the blue
        rgb[:, 20:] = (0.8, 0.15, 0.1)            # ... and drew the red hair the prompt asked for
        cast = np.ones((40, 40), np.float32)
        out = F.restore_colour(rgb, albedo, cast)
        self.assertGreater(out[20, 8, 2] - out[20, 8, 0], 0.15)          # blue again
        self.assertAlmostEqual(float(N.luminance(out[20:21, 8:9])[0, 0]), float(N.luminance(rgb[20:21, 8:9])[0, 0]), delta=0.06)
        self.assertTrue(np.allclose(out[20, 32], rgb[20, 32], atol=0.02))  # red hair untouched

    def test_background_flattened_characters_kept(self):
        rng = np.random.default_rng(0)
        rgb = np.clip(0.6 + rng.normal(0, 0.06, (60, 60, 3)), 0, 1).astype(np.float32)
        cast = np.zeros((60, 60), np.float32)
        cast[20:40, 20:40] = 1
        out = F.clean_background(rgb, cast)
        self.assertLess(out[:10, :10].std(), rgb[:10, :10].std() * 0.5)
        self.assertTrue(np.allclose(out[28:32, 28:32], rgb[28:32, 28:32], atol=1e-4))

    def test_background_stays_sharp(self):
        """Clearing texture must not blur: a thin drawn detail line in the background survives."""
        rng = np.random.default_rng(1)
        rgb = np.clip(0.65 + rng.normal(0, 0.03, (60, 60, 3)), 0, 1).astype(np.float32)
        rgb[:, 30:32] = 0.35                      # a 2 px painted detail line
        cast = np.zeros((60, 60), np.float32)
        out = F.clean_background(F.clean_colour(rgb, saturation=1.0, contrast=1.0), cast)
        contrast = out[:, 26:28].mean() - out[:, 30:32].mean()
        self.assertGreater(contrast, 0.22)        # was ~0.3 in the input: the line keeps most of its contrast
        self.assertLess(out[5:25, 2:20].std(), rgb[5:25, 2:20].std())  # and the grain is still reduced

    def test_black_clothes_lifted_so_lines_show(self):
        rgb = np.zeros((40, 40, 3), np.float32)
        rgb[:, 20:] = 0.6
        cast = np.zeros((40, 40), np.float32)
        cast[:, :30] = 1
        out = F.lift_blacks(rgb, cast)
        self.assertGreater(out[20, 5].min(), 0.1)                          # black jacket -> dark grey
        self.assertTrue(np.allclose(out[20, 25], 0.6, atol=1e-3))          # mid colours untouched
        self.assertTrue(np.allclose(out[20, 38], rgb[20, 38]))             # background untouched

    def test_close_ups_ink_bolder_and_cleaner(self):
        wc, dc = F.shot_ink("close")
        ww, dw = F.shot_ink("wide")
        self.assertGreater(wc, ww)
        self.assertGreater(dc, dw)
        self.assertEqual(F.shot_ink(None), F.shot_ink("medium"))

    def test_black_material_keeps_its_form(self):
        alb = np.full((40, 40, 3), 0.02, np.float32)          # a black sweater
        lit = alb.copy(); lit[:, 20:] *= 0.3                   # right half turned away from the light
        mask = np.ones((40, 40), np.float32)
        out = N.manhwa_colour(lit * 10, alb, mask)
        lit_side, shadow_side = out[20, 5].mean(), out[20, 35].mean()
        self.assertGreater(lit_side, 0.1)                      # painted dark grey, not flat black
        self.assertGreater(lit_side - shadow_side, 0.05)       # and a visible shadow step

    def test_hair_strands_inked_over_soft_painted_strands(self):
        rng = np.random.default_rng(3)
        rgb = np.zeros((60, 60, 3), np.float32)
        rgb[...] = (0.75, 0.15, 0.1)                                   # red hair...
        rgb[:, ::6] = (0.62, 0.12, 0.08)                               # ...with soft painted strands
        rgb += rng.normal(0, 0.01, rgb.shape).astype(np.float32)
        cast = np.ones((60, 60), np.float32)
        strands = np.zeros((60, 60), np.float32)
        strands[10:50, 30] = 1                                         # one 3D strand line
        without = F.ink(rgb, cast=cast)
        with_h = F.ink(rgb, cast=cast, hair_lines=strands)
        self.assertGreater(with_h[30, 30], 0.6)
        self.assertGreater(with_h[30, 30], without[30, 30] + 0.3)

    def test_scene_lines_ink_the_background(self):
        rgb = np.full((80, 80, 3), 0.7, np.float32)
        rgb[:, 40:] = 0.55                        # a soft painted wall edge
        lines = np.zeros((80, 80), np.float32)
        lines[:, 39:41] = 1                       # the 3D line on that edge
        lines[10:12, 5:30] = 1                    # a 3D line the drawing dropped
        a = F.ink(rgb, cast=np.zeros((80, 80), np.float32), scene_lines=lines)
        self.assertGreater(a[40, 39:42].max(), 0.6)
        self.assertLess(a[11, 15], 0.3)


class SelectiveInkAndHair(unittest.TestCase):
    def test_painted_shadow_edge_left_to_colour_but_form_line_inked(self):
        # skin with a painted cel shadow on its right half (a shading edge, no Blender line there)
        # and a jaw edge at the bottom that Blender's line art draws
        rgb = np.full((80, 80, 3), (0.85, 0.65, 0.55), np.float32)
        rgb[:60, 45:] = (0.6, 0.4, 0.36)
        rgb[60:] = (0.9, 0.9, 0.9)
        cast = np.ones((80, 80), np.float32)
        contour = np.zeros((80, 80), np.float32)
        contour[59:61, :] = 1
        a = F.ink(rgb, contour, cast=cast)
        self.assertLess(a[30, 40:50].max(), 0.3)       # the shadow's edge is not a line
        self.assertGreater(a[59:62, 20].max(), 0.6)   # the jaw is

    def test_pen_strokes_kept_without_a_3d_line(self):
        rgb = np.full((60, 60, 3), (0.85, 0.65, 0.55), np.float32)
        rgb[30:32, 15:45] = 0.05                       # a drawn mouth line
        a = F.ink(rgb, np.zeros((60, 60), np.float32), cast=np.ones((60, 60), np.float32))
        self.assertGreater(a[30, 30], 0.6)

    def test_strand_lines_stop_at_the_face(self):
        rgb = np.full((60, 60, 3), (0.62, 0.13, 0.12), np.float32)
        rgb[:, ::6] = (0.5, 0.1, 0.1)
        cast = np.ones((60, 60), np.float32)
        skin = np.zeros((60, 60), np.float32)
        skin[30:, :] = 1
        strands = np.zeros((60, 60), np.float32)
        strands[5:55, 20] = 1
        a = F.ink(rgb, cast=cast, hair_lines=strands, skin=skin)
        self.assertGreater(a[12, 20], 0.5)
        self.assertLess(a[45, 20], 0.2)

    def test_hair_recoloured_in_its_design_colour_with_cel_shadow(self):
        rgb = np.full((60, 60, 3), (0.95, 0.25, 0.05), np.float32)   # neon orange-red from the redraw
        rgb[:, 40:] *= 0.6                                             # its shaded side
        hair = np.ones((60, 60), np.float32)
        design = (0.62, 0.13, 0.12)
        out, w = F.hair_cel(rgb, hair, design)
        lit, shade = out[30, 10], out[30, 50]
        self.assertLess(abs(float(F.hue(lit[None])[0]) - float(F.hue(np.array([design], np.float32))[0])), 6.0)
        self.assertLess(lit[1], 0.25)                                  # the design's crimson, not neon orange
        self.assertLess(shade.sum(), lit.sum() * 0.75)                 # a clear shadow tone
        self.assertGreater(w.mean(), 0.9)

    def test_black_hair_painted_cool_dark_grey(self):
        rgb = np.full((40, 40, 3), 0.03, np.float32)
        out, _ = F.hair_cel(rgb, np.ones((40, 40), np.float32), (0.03, 0.03, 0.03))
        px = out[20, 20]
        self.assertGreater(px.mean(), 0.1)
        self.assertGreater(px[2], px[0])                              # cool, not brown

    def test_hair_tone_from_albedo(self):
        alb = np.zeros((20, 20, 3), np.float32); alb[:10] = (0.6, 0.1, 0.1)
        hair = np.zeros((20, 20), np.float32); hair[:10] = 1
        self.assertAlmostEqual(F.hair_tone(alb, hair)[0], 0.6, places=3)
        self.assertIsNone(F.hair_tone(alb, np.zeros((20, 20), np.float32)))


class CreatorSkinMix(unittest.TestCase):
    def test_light_tier_on_the_brightest_planes(self):
        # brightest fifth of the face gets the creator's light (#EBCBB2 at 78% over the base)
        h, w = 60, 100
        grad = np.concatenate([np.full(15, 1.25), np.linspace(1.0, 0.55, w - 15)]).astype(np.float32)[None, :, None]
        rgb = np.broadcast_to(np.array([0.8, 0.6, 0.48], np.float32) * grad, (h, w, 3)).copy()
        rgb = np.clip(rgb, 0, 1)
        out, _ = F.skin_cel(rgb, np.ones((h, w), np.float32), (0.796, 0.651, 0.576))
        lit = out[30, 4] / np.array((0.796, 0.651, 0.576))
        self.assertTrue(np.allclose(lit, F.SKIN_LIGHT, atol=0.08), lit)
        mid = out[30, 40] / np.array((0.796, 0.651, 0.576))
        self.assertTrue(np.allclose(mid, 1.0, atol=0.08), mid)


class ArtRules(unittest.TestCase):
    def scene(self):
        h, w = 120, 100
        rgb = np.full((h, w, 3), 0.8, np.float32)
        cast = np.zeros((h, w), np.float32)
        cast[20:110, 30:70] = 1
        albedo = np.full((h, w, 3), 0.7, np.float32)
        albedo[20:70, 30:70] = 0.05          # a black shirt
        rgb[20:70, 30:70] = 0.25
        light = np.full((h, w, 3), 0.6, np.float32)
        light[20:70, 30:37] = 0.9            # lit from the left (a lit plane, ~a sixth of the shirt)
        light[20:70, 37:70] = 0.2
        skin = np.zeros((h, w), np.float32)
        skin[70:110, 30:70] = 1
        albedo[70:110, 30:70] = 0.1          # very dark skin: never filled
        return rgb, cast, albedo, light, skin

    def test_spot_blacks_fill_the_shadow_side_of_dark_designs_only(self):
        rgb, cast, albedo, light, skin = self.scene()
        out, m = F.spot_blacks(rgb, albedo, cast, light=light, skin=skin)
        self.assertGreater(m[40:60, 52:68].mean(), 0.9)       # shadow side: solid
        self.assertLess(m[40:60, 30:34].mean(), 0.1)          # lit side kept
        self.assertEqual(float(m[80:105, 35:65].max()), 0.0)  # skin untouched
        self.assertEqual(float(m[:, :25].max()), 0.0)         # background untouched
        self.assertLess(out[50, 60].mean(), 0.1)

    def test_spot_blacks_without_design_colour_does_nothing(self):
        rgb, cast, _, _, _ = self.scene()
        out, m = F.spot_blacks(rgb, None, cast)
        self.assertTrue(np.array_equal(out, rgb))
        self.assertEqual(float(m.max()), 0.0)

    def test_form_shading_darkens_figure_edges_not_the_set(self):
        rgb, cast, _, _, _ = self.scene()
        out = F.form_shading(rgb, cast)
        self.assertLess(out[60, 31].mean(), out[60, 50].mean())
        self.assertTrue(np.allclose(out[:, :20], rgb[:, :20]))
        self.assertLess((out[105, 50] / rgb[105, 50]).mean(), (out[25, 50] / rgb[25, 50]).mean())  # falls off downward

    def test_set_depth_deepens_the_top_and_leaves_figures(self):
        rgb, cast, _, _, _ = self.scene()
        out = F.set_depth(rgb, cast)
        self.assertLess(out[0, 10].mean(), out[110, 10].mean())
        self.assertTrue(np.allclose(out[60, 50], rgb[60, 50], atol=1e-4))


class DrawnHair(unittest.TestCase):
    def head(self, h=160, w=160):
        hair = np.zeros((h, w), np.float32)
        yy, xx = np.mgrid[0:h, 0:w]
        hair[((yy - 70) ** 2 + (xx - 80) ** 2 < 45 ** 2) & (yy < 75)] = 1  # a cap of hair
        rgb = np.full((h, w, 3), 0.6, np.float32)
        return rgb, hair, (80.0, 80.0), (110.0, 80.0)  # head centre and mouth (y, x)

    def test_forelocks_fall_over_the_forehead_and_stop_above_the_brows(self):
        h = w = 160
        yy, xx = np.mgrid[0:h, 0:w]
        hair = (((yy - 70) ** 2 + (xx - 80) ** 2 < 45 ** 2) & (yy < 52)).astype(np.float32)  # high hairline
        skin = (((yy - 80) ** 2 + (xx - 80) ** 2 < 40 ** 2) & (yy >= 52)).astype(np.float32)
        up = np.array([-1.0, 0.0], np.float32)
        rng = np.random.default_rng(3)
        locks = F.forelocks(hair, (80.0, 80.0), up, 30.0, 43.5, rng, 3, skin=skin)
        self.assertGreater(float((locks[54:76] > 0.5).sum()), 15)     # down over the forehead
        self.assertEqual(float((locks[76:] > 0.1).sum()), 0.0)        # a third of the face: above the brows
        self.assertEqual(float(F.forelocks(hair, (80.0, 80.0), up, 30.0, 43.5, rng, 0, skin=skin).sum()), 0.0)

    def test_hair_looks_change_the_drawing(self):
        rgb, hair, head, mouth = self.head()
        hair[(np.mgrid[0:160, 0:160][0] > 55)] = 0
        a, _ = F.hair_draw(rgb, hair, (0.05, 0.05, 0.06), head, mouth, seed=1, look="fringe")
        b, _ = F.hair_draw(rgb, hair, (0.05, 0.05, 0.06), head, mouth, seed=1, look="slicked")
        dark = lambda im: float((im[56:78].mean(-1) < 0.3).sum())
        self.assertGreater(dark(a), dark(b))

    def test_flow_runs_away_from_the_crown_and_falls(self):
        flow, d = F.hair_flow((100, 100), (10.0, 50.0), np.array([-1.0, 0.0], np.float32), 30.0)
        self.assertGreater(flow[60, 50, 0], 0.9)       # below the crown: downward
        self.assertGreater(flow[12, 80, 1], 0)         # right of the crown: rightward
        self.assertTrue(np.allclose(np.linalg.norm(flow, axis=-1)[d > 2], 1, atol=1e-3))

    def test_lic_smooths_along_the_flow_only(self):
        flow = np.zeros((60, 60, 2), np.float32)
        flow[..., 0] = 1  # vertical flow
        noise = np.random.default_rng(0).random((60, 60)).astype(np.float32)
        t = F.lic(flow, noise, 10)
        along = np.abs(np.diff(t[10:50, 30])).mean()
        across = np.abs(np.diff(t[30, 10:50])).mean()
        self.assertLess(along, across * 0.5)

    def test_light_direction_points_to_the_lit_side(self):
        m = np.zeros((50, 50), np.float32)
        m[10:40, 10:40] = 1
        light = np.zeros((50, 50, 3), np.float32)
        light[:, :25] = 0.9
        light[:, 25:] = 0.2
        d = F.light_direction(light, m)
        self.assertLess(d[1], -0.9)

    def test_dark_hair_repainted_with_light_streaks_and_no_ink(self):
        rgb, hair, head, mouth = self.head()
        out, ink = F.hair_draw(rgb, hair, (0.03, 0.03, 0.04), head, mouth, light_dir=(-0.7, -0.7), seed=1)
        sel = hair > 0.5
        self.assertLess(out[sel].mean(), 0.3)                       # dark hair
        self.assertGreater(np.percentile(N.luminance(out)[sel], 99), N.luminance(out)[sel].mean() + 0.1)  # streaks
        far = F.gauss(hair, 30) < 0.001
        self.assertTrue(np.allclose(out[far], 0.6))  # away from the hair untouched
        self.assertEqual(float(ink[sel & (F.gauss(hair, 2) > 0.99)].max()), 0.0)  # no ink lines inside dark hair

    def test_light_hair_gets_ink_strands_and_is_deterministic(self):
        rgb, hair, head, mouth = self.head()
        a, ink = F.hair_draw(rgb, hair, (0.8, 0.6, 0.3), head, mouth, seed=4)
        b, ink2 = F.hair_draw(rgb, hair, (0.8, 0.6, 0.3), head, mouth, seed=4)
        self.assertGreater(float(ink.max()), 0.5)
        self.assertTrue(np.array_equal(a, b) and np.array_equal(ink, ink2))
        self.assertEqual(float(ink[F.gauss(hair, 30) < 0.001].max()), 0.0)  # ink only on the hair and its locks

    def test_locks_grow_past_the_shape_with_points_and_stop_on_skin(self):
        rgb, hair, head, mouth = self.head()
        skin = np.zeros_like(hair)
        skin[75:, :] = 1  # the face below the hairline
        out, _ = F.hair_draw(rgb, hair, (0.03, 0.03, 0.04), head, mouth, seed=2, skin=skin)
        dark = N.luminance(out) < 0.3
        grown = dark & (hair < 0.5)
        self.assertGreater(int(grown.sum()), 30)               # locks beyond the 3D outline
        self.assertFalse(dark[75 + int(0.2 * 30 * 1.45) + 4:, :].any())  # bangs stop short over the face
        _, ink = F.hair_draw(rgb, hair, (0.03, 0.03, 0.04), head, mouth, seed=2, locks=False)
        plain = N.luminance(F.hair_draw(rgb, hair, (0.03, 0.03, 0.04), head, mouth, seed=2, locks=False)[0]) < 0.3
        self.assertFalse((plain & (F.gauss(hair, 1) < 0.01)).any())

    def test_no_head_no_change(self):
        rgb, hair, _, _ = self.head()
        out, ink = F.hair_draw(rgb, hair, (0.1, 0.1, 0.1), None, None)
        self.assertTrue(np.array_equal(out, rgb))


if __name__ == "__main__":
    unittest.main()
