import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
try:
    import numpy as np
    import manhwa_paint as MP
except ImportError:  # numpy ships with Blender, not with every system Python
    np = None


@unittest.skipIf(np is None, "numpy not installed")
class PaintTest(unittest.TestCase):
    def scene(self, **extra):
        h, w = 160, 128
        flat = lambda v: np.full((h, w), v, dtype=np.float32)  # noqa: E731
        sun = flat(0)
        sun[:, :64] = 1
        solid = flat(1)
        solid[:40] = 0
        return {"albedo": np.full((h, w, 3), 0.5, dtype=np.float32), "sun": sun, "ao": flat(1), "near": flat(1), "solid": solid, **extra}

    def test_shade_is_darker_and_cooler_than_light(self):
        for mood in MP.MOODS:
            out = MP.paint(**self.scene(), mood=mood)
            lit, shade = out[120, 20], out[120, 110]
            self.assertGreater(lit.sum(), shade.sum() * 1.15, mood)
        day = MP.paint(**self.scene())
        self.assertGreater(day[120, 110, 2] / day[120, 110, 0], day[120, 20, 2] / day[120, 20, 0])

    def test_sky_is_painted_only_where_nothing_stands(self):
        out = MP.paint(**self.scene())
        self.assertGreater(out[10, 60, 2], 0.8)
        self.assertLess(out[120, 110, 2], 0.8)

    def test_far_things_are_paler_and_values_stay_in_range(self):
        near, far = MP.paint(**self.scene()), MP.paint(**self.scene(near=np.full((160, 128), 0.2, dtype=np.float32)))
        self.assertGreater(far[120, 110].sum(), near[120, 110].sum())
        self.assertTrue(near.min() >= 0 and near.max() <= 1)

    def test_a_lamp_lights_the_night(self):
        lamp = np.zeros((160, 128, 3), dtype=np.float32)
        lamp[100:140, 90:] = (1, 0.8, 0.5)
        dark, lit = MP.paint(**self.scene(), mood="night"), MP.paint(**self.scene(lamp=lamp), mood="night")
        self.assertGreater(lit[120, 110].sum(), dark[120, 110].sum() * 1.2)

    def test_lines_are_darker_than_the_paint_under_them(self):
        art = np.full((60, 60, 3), 0.6, dtype=np.float32)
        one = np.ones((60, 60), dtype=np.float32)
        self.assertLess(MP.ink_colour(art, one, one).max(), 0.35)


if __name__ == "__main__":
    unittest.main()
