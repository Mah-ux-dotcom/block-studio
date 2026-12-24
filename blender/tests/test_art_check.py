import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
try:
    import numpy as np
    import art_check as AC
    import manhwa_paint as MP
except ImportError:  # numpy ships with Blender, not with every system Python
    np = None


def picture(level=0.5, h=200, w=160):
    ramp = np.linspace(0.05, 0.95, w, dtype=np.float32)[None, :, None]
    return np.clip(np.broadcast_to(ramp, (h, w, 3)) * level * 2, 0, 1).astype(np.float32).copy()


@unittest.skipIf(np is None, "numpy not installed")
class ExaminerTest(unittest.TestCase):
    ink = property(lambda self: np.zeros((200, 160), dtype=np.float32))
    heads = [{"x": 0.5, "y": 0.4, "r": 0.06, "ry": 0.07, "front": True}]

    def test_each_genre_ends_near_its_own_brightness(self):
        for genre in MP.LOOKS:
            look = {"genre": genre, "tension": 0.5}
            for start in (0.25, 0.4, 0.6):
                _, _, r = AC.refine(picture(start), self.ink, self.heads, look, "day")
                self.assertLess(abs(r["measures"]["mean"] - MP.goals(look, "day")["mean"]), 0.08, (genre, start))

    def test_what_it_cannot_fix_is_reported(self):
        blank = np.ones((200, 160, 3), dtype=np.float32)  # an empty white sheet can never have contrast
        _, _, r = AC.refine(blank, self.ink, self.heads, {"genre": "action", "tension": 0.9}, "day")
        self.assertTrue(any("flat" in w for w in r["left"]))

    def test_a_correction_never_makes_the_score_worse(self):
        look = {"genre": "action", "tension": 0.9}
        art = picture(0.9)
        once = MP.grade(art, look)
        zone = AC.head_zone((200, 160), self.heads)
        done, ink, _ = AC.refine(art, self.ink, self.heads, look, "day")
        self.assertLessEqual(AC.score(AC.measure(done, ink, zone), look, "day"), AC.score(AC.measure(once, self.ink, zone), look, "day"))

    def test_tension_darkens_action_but_not_romance(self):
        mean = lambda g, t: MP.goals({"genre": g, "tension": t}, "day")["mean"]  # noqa: E731
        self.assertLess(mean("action", 1), mean("action", 0))
        self.assertEqual(mean("romance", 1), mean("romance", 0))

    def test_a_busy_wall_behind_a_face_is_calmed(self):
        art = picture(0.6)
        art[::3] *= 0.4
        zone = AC.head_zone((200, 160), self.heads)
        look = {"genre": "slice_of_life", "tension": 0.2}
        before = AC.measure(MP.grade(art, look), self.ink, zone)["busy"]
        self.assertLess(AC.refine(art, self.ink, self.heads, look, "day")[2]["measures"]["busy"], before)

    def test_framing_problems_are_named(self):
        good = {"x": 0.4, "y": 0.3, "r": 0.05, "ry": 0.06, "front": True}
        self.assertEqual(AC.frame_cost([good], {0}), (0.0, []))
        self.assertIn("a head was cut by the edge", AC.frame_cost([good, {**good, "x": 0.01}], {0})[1])
        self.assertIn("two heads overlapped", AC.frame_cost([good, {**good, "x": 0.43}], {0})[1])
        self.assertIn("the top of the head was cut", AC.frame_cost([{**good, "y": 0.04}], {0})[1])

    def test_manga_gets_more_black_for_horror_than_romance(self):
        base = picture(0.5)[..., 0]
        plan = lambda g: np.round(base ** g * 3) / 3  # noqa: E731
        dark = AC.refine_ink(plan, {"genre": "horror", "tension": 0.8}, "day")[0].mean()
        self.assertLess(dark + 0.2, AC.refine_ink(plan, {"genre": "romance", "tension": 0.2}, "day")[0].mean())


if __name__ == "__main__":
    unittest.main()
