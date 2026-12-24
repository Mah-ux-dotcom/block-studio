import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import anatomy as A  # noqa: E402
import face_guide as FG  # noqa: E402
import figure_paint as P  # noqa: E402
import npr_logic as N  # noqa: E402


def ball(size=240, r=80):
    """Passes of a skin-coloured ball lit from the left."""
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    x, y = (xx - size / 2) / r, (size / 2 - yy) / r
    solid = x * x + y * y < 1
    z = np.sqrt(np.clip(1 - x * x - y * y, 0, 1))
    zero = np.zeros((size, size), np.float32)
    return {"id": np.where(solid, P.BODY, 0), "mouth": zero, "scalp": zero, "depth": np.where(solid, 5 - z * 0.1, 100).astype(np.float32),
            "ao": np.ones_like(zero), "normal": np.stack([x, y, z], -1) * solid[..., None], "key": np.clip(-x * 0.7 + z * 0.7, 0, 1) * solid, "rim": zero}


class FigurePaint(unittest.TestCase):
    def test_outline_is_closed_and_heavier_in_shadow(self):
        layers = P.paint(ball(), {}, [])
        ink = layers["ink"]
        row = ink[120]
        left, right = row[:120].sum(), row[120:].sum()
        self.assertGreater(left, 0)
        self.assertGreater(right, left)  # light comes from the left
        self.assertLess(ink[120, 90:110].max(), 0.2)  # no ink in the middle of a smooth form

    def test_two_tones_with_a_hard_edge(self):
        layers = P.paint(ball(), {}, [])
        self.assertGreater(layers["colour"][120, 80].sum(), layers["colour"][120, 190].sum() + 0.5)
        shadow = layers["shadow"][120, 60:180]
        self.assertLess(((shadow > 0.1) & (shadow < 0.9)).sum(), 8)

    def test_eye_takes_the_asked_colour_only_inside_the_eye(self):
        p = ball()
        p["id"][110:131, 100:141] = P.EYE
        a = np.linspace(0, 2 * np.pi, 28, endpoint=False)
        centre = np.array([120.0, 120.0])
        iris = [{"centre": centre, "ring": centre + 14 * np.c_[np.cos(a), np.sin(a)]}]
        c = P.paint(p, {}, iris, (46, 190, 92))["colour"]
        self.assertGreater(c[126, 120, 1], c[126, 120, 0] + 0.2)
        outside = c[134, 120]
        self.assertGreater(outside[0], outside[1])

    def test_strokes_hidden_behind_a_form_are_not_drawn(self):
        depth = np.full((20, 20), 5.0)
        pts = np.array([[5, 5, 5.0], [6, 6, 5.5], [40, 5, 1.0]])
        self.assertEqual(P.visible(pts, depth).tolist(), [True, False, False])
        self.assertEqual(P.runs([1, 1, 0, 1, 1, 1], 3), [(3, 6)])

    def test_muscle_map_is_smooth_and_on_one_side(self):
        for name, (view, weight, _, pts) in A.STROKES.items():
            line = A.dense(pts)
            self.assertLess(np.linalg.norm(np.diff(line, axis=0), axis=1).max(), 0.02, name)
            self.assertGreaterEqual(line[:, 0].min(), -1e-6, name)
            self.assertIn(view, "FB")
            self.assertTrue(0 < weight <= 1)


class SketchFeatures(unittest.TestCase):
    def sketch(self, jaw=70):
        s = lambda *p: (np.array(p, float), np.full(len(p), 1.6))  # noqa: E731
        strokes = []
        for m in (1, -1):
            x = lambda v, m=m: 300 + m * v  # noqa: E731
            strokes += [s((x(30), 230), (x(90), 230)), s((x(28), 192), (x(95), 190)), s((x(8), 312), (x(22), 312)), s((300, 345), (x(40), 345)),
                        s((x(120), 60), (x(125), 230), (x(jaw + 40), 345), (x(jaw), 400), (x(20), 460)), s((300, 460), (x(20), 460)), s((300, 60), (x(120), 60))]
        return N.draw_strokes(520, 600, strokes)

    def test_reads_heights_and_jaw(self):
        ink = self.sketch()
        f = FG.features(ink, {"cx": 300, "top": 60, "chin": 460})
        unit = 230
        self.assertEqual(f["guessed"], [])
        self.assertAlmostEqual(f["nose_z"], (460 - 312) / unit, delta=0.02)
        self.assertAlmostEqual(f["mouth_z"], (460 - 345) / unit, delta=0.02)
        self.assertAlmostEqual(f["brow_z"], (460 - 191) / unit, delta=0.03)
        self.assertAlmostEqual(f["eye_x"], 60 / unit, delta=0.02)
        widths = [w for _, w in sorted(f["jaw"])]
        self.assertEqual(widths, sorted(widths))

    def test_a_wider_jaw_reads_wider(self):
        at = {"cx": 300, "top": 60, "chin": 460}
        self.assertGreater(FG.features(self.sketch(85), at)["jaw"][1][1], FG.features(self.sketch(55), at)["jaw"][1][1])

    def test_missing_features_are_reported(self):
        f = FG.features(np.zeros((520, 600), np.float32), {"cx": 300, "top": 60, "chin": 460})
        self.assertEqual(set(f["guessed"]), {"eyes", "brows", "nose", "mouth", "jaw"})


if __name__ == "__main__":
    unittest.main()
