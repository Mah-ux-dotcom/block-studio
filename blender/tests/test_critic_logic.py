import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import critic_logic as C  # noqa: E402


def cel_panel(seed=0, lo=0.0, hi=1.0, size=256):
    """A synthetic cel panel: flat blocks of colour, a dark solid, and thin ink lines."""
    r = np.random.default_rng(seed)
    img = np.ones((size, size, 3), np.float32) * 0.95
    for _ in range(6):
        y, x = r.integers(0, size - 60, 2)
        img[y:y + 60, x:x + 60] = r.uniform(0.3, 0.9, 3)
    img[: size // 5, : size // 3] = 0.02
    for k in range(10, size, 37):
        img[k:k + 2, :] = 0.0
    return lo + img * (hi - lo)


class Critic(unittest.TestCase):
    def setUp(self):
        self.prof = C.profile([C.stats(cel_panel(s)) for s in range(5)])

    def test_measures_in_range(self):
        s = C.stats(cel_panel())
        self.assertEqual(set(s), set(C.MEASURES))
        for v in s.values():
            self.assertGreaterEqual(v, 0.0)
        self.assertGreater(s["ink"], 0.0)
        self.assertGreater(s["solid"], 0.0)

    def test_reference_like_panel_scores_high(self):
        j = C.judge(C.stats(cel_panel(2)), self.prof)
        self.assertGreaterEqual(j["score"], 85)

    def test_washed_out_panel_flagged(self):
        j = C.judge(C.stats(cel_panel(2, lo=0.35, hi=0.85)), self.prof)
        self.assertLess(j["score"], 85)
        self.assertTrue(any("contrast" in n for n in j["notes"]))
        self.assertLess(j["off"]["contrast"], 0)

    def test_tone_fix_restores_contrast_and_keeps_masked(self):
        grey = cel_panel(2, lo=0.35, hi=0.85)
        keep = np.zeros(grey.shape[:2], np.float32)
        keep[100:140, 100:140] = 1
        out, info = C.tone_fix(grey, self.prof, keep=keep)
        self.assertTrue(info["applied"])
        self.assertGreater(C.stats(out)["contrast"], C.stats(grey)["contrast"] + 0.1)
        np.testing.assert_allclose(out[100:140, 100:140], grey[100:140, 100:140], atol=1e-6)
        better = C.judge(C.stats(out), self.prof)["score"]
        self.assertGreater(better, C.judge(C.stats(grey), self.prof)["score"])

    def test_tone_fix_leaves_good_panel(self):
        _, info = C.tone_fix(cel_panel(2), self.prof)
        self.assertFalse(info["applied"])

    def test_wide_shots_judged_loosely_on_ink(self):
        s = dict(C.stats(cel_panel(2)))
        s["ink"] = self.prof["ink"]["min"] * 0.6
        self.assertGreaterEqual(C.judge(s, self.prof, "wide")["score"], C.judge(s, self.prof, "close")["score"])

    def test_default_profile_ships(self):
        p = C.load_profile(Path(__file__).resolve().parents[1] / "critic_profiles" / "manhwa-default.json")
        self.assertIsNotNone(p)
        for m in C.MEASURES:
            self.assertIn("mean", p[m])
        self.assertIsNone(C.load_profile("/no/such/profile.json"))


if __name__ == "__main__":
    unittest.main()
