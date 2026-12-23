import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import anim_logic as A  # noqa: E402


class StoryActing(unittest.TestCase):
    def test_legs_and_arms_swing_opposite(self):
        for action in ("walk", "run"):
            for k in range(20):
                p = A.body_pose(action, "calm", k / 24, k / 24)
                self.assertAlmostEqual(p["ll"], -p["rl"])
                self.assertLessEqual(p["ll"] * p["la"], 0.0)
        reach = lambda a: max(A.body_pose(a, "calm", k / 48, 0)["ll"] for k in range(48))
        self.assertGreater(reach("run"), reach("walk"))

    def test_startle_is_a_hop_that_lands(self):
        self.assertGreater(A.body_pose("startle", "shock", 1.0, 0.17)["up"], 0.5)
        self.assertEqual(A.body_pose("startle", "shock", 2.0, 1.0)["up"], 0.0)

    def test_every_feeling_has_one_pair_of_eyes_and_one_mouth(self):
        for emotion in A.FACES:
            for k in range(60):
                parts = A.face_parts(emotion, k % 2 == 0, k / 12, 3)
                self.assertEqual(sum(p.startswith("eyes_") for p in parts), 1)
                self.assertEqual(sum(p.startswith("mouth_") for p in parts), 1)
        self.assertIn("tears", A.face_parts("cry", False, 0.5))
        still = {frozenset(p for p in A.face_parts("calm", False, k / 12) if p.startswith("mouth")) for k in range(60)}
        self.assertEqual(len(still), 1)  # no talking, no mouth movement

    def test_children_are_smaller_and_unsaid_skin_is_classic(self):
        self.assertLess(A.body_scale({"age": 8, "height": 1.7}), A.body_scale({"age": 30, "height": 1.7}))
        self.assertEqual(A.avatar_look({"skinTone": "medium", "description": "a boy"})["skin"], A.CLASSIC_SKIN)
        self.assertEqual(A.avatar_look({"skinTone": "medium", "description": "a boy with medium skin"})["skin"], A.SKIN_SRGB["medium"])
        self.assertEqual(A.avatar_look({"skinTone": "fair"})["skin"], A.SKIN_SRGB["fair"])


if __name__ == "__main__":
    unittest.main()
