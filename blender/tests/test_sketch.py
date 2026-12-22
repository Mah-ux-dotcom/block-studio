import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import npr_logic as N  # noqa: E402


class SketchTest(unittest.TestCase):
    def setUp(self):
        self.cov = np.zeros((200, 200), np.float32)
        self.cov[50:52, 20:180] = 1
        self.fig = [{"joints": {"root": (100, 150), "spine01": (100, 90), "head": (100, 60),
                                "upperarm01.L": (80, 85), "upperarm01.R": (120, 85), "lowerarm01.L": (70, 110)},
                     "head": (100, 45, 12)}]

    def test_construction_draws_the_figure(self):
        c = N.construction(self.fig, 200, 200)
        self.assertGreater(c[120, 100], 0.5)        # the line of action through the torso
        self.assertGreater(c[85, 100], 0.5)         # the shoulder line
        self.assertGreater(c[45, 88], 0.5)          # the head circle (its left edge)
        self.assertEqual(c[190, 10], 0)

    def test_pencil_follows_the_lines_loosely(self):
        p = N.pencil(self.cov, seed=3)
        self.assertGreater(p[45:58, 30:170].mean(), 0.05)   # near the ink line
        self.assertLess(p[100:, :].max(), 0.05)             # nowhere else
        self.assertFalse(np.allclose(p, N.pencil(self.cov, seed=4)))   # each sketch its own wobble

    def test_sketch_layer_is_blue_pencil(self):
        s = N.sketch_layer(self.cov, self.fig)
        self.assertEqual(s.shape, (200, 200, 4))
        self.assertTrue(np.allclose(s[..., :3], N.SKETCH_COLOUR))
        self.assertGreater(s[..., 3].max(), 0.5)


class SplitLinesTest(unittest.TestCase):
    def test_lines_split_by_the_characters_mask(self):
        lines = np.zeros((100, 100, 4), np.float32)
        lines[10, :, 3] = 1          # a line crossing the frame
        mask = np.zeros((100, 100), np.float32)
        mask[:, :40] = 1             # a character on the left
        ch, bg = N.split_lines(lines, mask, 2)
        self.assertGreater(ch[10, 10, 3], 0.9)
        self.assertLess(ch[10, 90, 3], 0.05)
        self.assertGreater(bg[10, 90, 3], 0.9)
        self.assertLess(bg[10, 10, 3], 0.05)


if __name__ == "__main__":
    unittest.main()
