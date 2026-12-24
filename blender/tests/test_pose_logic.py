import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pose_logic as P  # noqa: E402


class PoseLogicTest(unittest.TestCase):
    def test_every_pose_has_all_18_points_inside_the_body_height(self):
        for pose in P.POSES:
            pts = P.skeleton(1.8, pose)
            self.assertEqual(tuple(pts), P.JOINTS)
            self.assertTrue(all(0 <= p[2] <= 1.8 for p in pts.values()))

    def test_facing_zero_looks_toward_minus_y_with_the_right_hand_at_minus_x(self):
        pts = P.place(P.skeleton(1.7), 2, 3, 0, 0)
        self.assertLess(pts["nose"][1], pts["neck"][1])
        self.assertLess(pts["r_shoulder"][0], pts["l_shoulder"][0])
        turned = P.place(P.skeleton(1.7), 0, 0, 0, 90)  # now looks toward +X
        self.assertGreater(turned["nose"][0], turned["neck"][0])

    def test_the_far_ear_and_a_turned_away_face_are_hidden(self):
        self.assertEqual(P.hidden(0, 0, 0, 0, -3), set())
        self.assertEqual(P.hidden(0, 0, 0, 3, -3), {"r_ear"})   # camera on the character's left
        self.assertEqual(P.hidden(0, 0, 0, -3, -3), {"l_ear"})
        self.assertIn("nose", P.hidden(0, 0, 0, 0, 3))


if __name__ == "__main__":
    unittest.main()
