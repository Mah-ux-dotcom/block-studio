import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import drawing_check as DC  # noqa: E402


def figure(h=120, w=80):
    yy, xx = np.mgrid[0:h, 0:w]
    mask = (((xx - 40) / 22.0) ** 2 + ((yy - 60) / 45.0) ** 2 <= 1).astype(np.float32)
    # a lit sphere-ish body: darker toward its right side
    shade = np.clip((xx - 25) / 40.0, 0, 1) * mask
    render = np.dstack([1 - 0.6 * shade] * 3)
    return mask, render, shade


class DrawingCheckTest(unittest.TestCase):
    def test_good_drawing_passes(self):
        mask, render, shade = figure()
        lines = DC.edge(mask).astype(np.float32)
        shadows = (shade > 0.5).astype(np.float32) * 0.5 + ((shade > 0.3) & (shade <= 0.5)) * 0.2
        r = DC.check(render, mask, lines, shadows.astype(np.float32))
        self.assertTrue(r["ok"], r)

    def test_bare_outline_fails_for_lost_form(self):
        mask, render, _ = figure()
        r = DC.check(render, mask, DC.edge(mask).astype(np.float32), np.zeros_like(mask))
        self.assertFalse(r["ok"])
        self.assertIn("form lost", r["why"])

    def test_shading_in_the_wrong_place_fails(self):
        mask, render, shade = figure()
        wrong = ((1 - shade) * mask > 0.6).astype(np.float32) * 0.5   # shadow on the lit side
        r = DC.check(render, mask, DC.edge(mask).astype(np.float32), wrong)
        self.assertIn("does not follow", r["why"])

    def test_broken_outline_fails(self):
        mask, render, shade = figure()
        lines = DC.edge(mask).astype(np.float32)
        lines[:60] = 0
        r = DC.check(render, mask, lines, (shade > 0.5).astype(np.float32) * 0.5)
        self.assertIn("outline broken", r["why"])


if __name__ == "__main__":
    unittest.main()
