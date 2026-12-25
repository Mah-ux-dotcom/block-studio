"""Tests for blender/film_logic.py (choreography, acting, shots, limbs)."""
import math
import os
import sys
import tempfile
import unittest
import wave
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import film_logic as F  # noqa: E402


class FilmLogicTest(unittest.TestCase):
    def test_every_fight_is_well_formed(self):
        for style in F.STYLES:
            for seed in range(25):
                for winner in (0, 1):
                    c = F.choreograph(9, style, seed, winner)
                    for tr in c["tracks"]:
                        times = [k["t"] for k in tr]
                        self.assertEqual(times, sorted(times))
                        self.assertTrue(all(abs(k["x"]) < 4 for k in tr), (style, seed))
                    blows = [e for e in c["events"] if e["kind"] != "fall"]
                    self.assertGreaterEqual(len(blows), 3)
                    self.assertEqual((blows[-1]["by"], blows[-1]["last"]), (winner, True))
                    # the loser ends on the floor, the winner on their feet
                    self.assertLess(F.sample(c["tracks"][1 - winner], c["end"])[0]["pelvis"][2], -0.8)
                    self.assertGreater(F.sample(c["tracks"][winner], c["end"])[0]["pelvis"][2], -0.1)

    def test_fighters_are_in_reach_at_contact_and_never_overlap(self):
        for style in F.STYLES:
            for seed in range(25):
                c = F.choreograph(10, style, seed)
                a, b = c["tracks"]
                for e in c["events"]:
                    if e["kind"] in ("hit", "block"):
                        gap = F.sample(b, e["t"])[1] - F.sample(a, e["t"])[1]
                        self.assertAlmostEqual(gap, F.ATTACKS[e["move"]][0], delta=0.03)
                for i in range(int(c["end"] * 30)):
                    self.assertGreater(F.sample(b, i / 30)[1] - F.sample(a, i / 30)[1], 0.5)

    def test_style_changes_the_timing(self):
        def freeze(style):
            return sum(e["until"] - e["t"] for e in F.choreograph(9, style, 3)["events"])
        self.assertGreater(freeze("anime"), freeze("semi"))
        self.assertEqual(freeze("realistic"), 0)

    def test_planted_feet_match_the_stride(self):
        for run, duty in ((False, 0.6), (True, 0.36)):
            a, b = F.walk(0.02, run)["fl"][1], F.walk(0.02 + duty / 3, run)["fl"][1]
            self.assertAlmostEqual((a - b) / (duty / 3), F.stride(run), places=5)

    def test_shots_cover_the_film_without_gaps(self):
        c = F.choreograph(9, "anime", 5, start=4)
        shots = F.plan_shots(c["end"], 4, c["events"], [{"who": 0, "start": 1, "end": 3}], "anime")
        self.assertEqual((shots[0]["from"], shots[-1]["to"]), (0, c["end"]))
        for a, b in zip(shots, shots[1:]):
            self.assertAlmostEqual(a["to"], b["from"])
        for e in c["events"]:  # no cut while a blow is travelling
            if e["kind"] != "fall":
                self.assertFalse(any(e["from"] + 1e-3 < s["from"] < e["until"] for s in shots))

    def test_two_bone_keeps_lengths_and_bends_toward_the_pole(self):
        mid, end = F.two_bone((0, 0, 1), (0, 0, 0.3), 0.5, 0.4, (0, -1, 0))
        self.assertAlmostEqual(math.dist((0, 0, 1), mid), 0.5)
        self.assertAlmostEqual(math.dist(mid, end), 0.4)
        self.assertLess(mid[1], 0)
        self.assertAlmostEqual(math.dist((0, 0, 1), F.two_bone((0, 0, 1), (9, 0, 1), 0.5, 0.4, (0, 0, -1))[1]), 0.8991)

    def test_sound_has_the_film_length(self):
        try:
            import numpy  # noqa: F401
        except ImportError:
            self.skipTest("numpy not installed")
        c = F.choreograph(6, "anime", 2)
        path = os.path.join(tempfile.mkdtemp(), "s.wav")
        self.assertTrue(F.sound(c["events"], c["end"], "anime", path))
        with wave.open(path) as fh:
            self.assertAlmostEqual(fh.getnframes() / fh.getframerate(), c["end"], delta=0.01)
        self.assertFalse(F.sound([], 5, "anime", path))


if __name__ == "__main__":
    unittest.main()
