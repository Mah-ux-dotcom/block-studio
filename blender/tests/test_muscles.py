import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import muscle_logic as ML  # noqa: E402


class MuscleLinesTest(unittest.TestCase):
    def test_more_lines_for_more_muscle(self):
        lean, hulk = ML.lines_for(0.3), ML.lines_for(1.0)
        self.assertLess(len(lean), len(hulk))
        self.assertIn("clavicle", [l["name"] for l in lean])
        self.assertIn("abs_1", [l["name"] for l in hulk])
        self.assertNotIn("abs_1", [l["name"] for l in ML.lines_for(0.7, "female")])

    def test_every_line_on_a_known_chain(self):
        for ln in ML.LINES:
            self.assertIn(ln["chain"], ML.CHAINS)
            self.assertGreaterEqual(len(ln["pts"]), 2)
            for t, _a in ln["pts"]:
                self.assertTrue(0.0 <= t <= 1.0)

    def test_sides(self):
        self.assertEqual(ML.sides({"side": "centre"}), ("",))
        self.assertEqual(ML.sides({"side": "both"}), (".L", ".R"))

    def test_resample_keeps_ends(self):
        r = ML.resample([(0.0, 0.0), (1.0, 90.0)], 5)
        self.assertEqual(len(r), 5)
        self.assertAlmostEqual(r[0][0], 0.0)
        self.assertAlmostEqual(r[-1][1], 90.0)

    def test_direction(self):
        d = ML.direction((0, -1, 0), (1, 0, 0), 90)
        self.assertAlmostEqual(d[0], 1.0)
        d = ML.direction((0, -1, 0), (1, 0, 0), 0)
        self.assertAlmostEqual(d[1], -1.0)

    def test_runs_and_taper(self):
        self.assertEqual(ML.runs([1, 1, 1, 0, 1, 1, 0, 1, 1, 1, 1], 3), [[0, 1, 2], [7, 8, 9, 10]])
        t = ML.taper(9, 2.0)
        self.assertLess(t[0], t[4])
        self.assertAlmostEqual(t[4], 2.0)


if __name__ == "__main__":
    unittest.main()
