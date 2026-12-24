import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pose_logic as P  # noqa: E402


class PoseLogicTest(unittest.TestCase):
    def test_every_pose_keeps_the_same_proportions(self):
        want = P.limb_lengths(P.skeleton(1.8))
        for pose in P.POSES:
            pts = P.skeleton(1.8, pose)
            self.assertEqual(tuple(pts), P.JOINTS)
            for a, b in zip(P.limb_lengths(pts), want):
                self.assertAlmostEqual(a, b, places=6, msg=pose)

    def test_facing_zero_looks_toward_minus_y_with_the_right_hand_at_minus_x(self):
        self.assertAlmostEqual(P.to_world((0, 1, 0), 0, 0, 0, 0)[1], -1)
        self.assertAlmostEqual(P.to_world((1, 0, 0), 0, 0, 0, 0)[0], -1)
        self.assertAlmostEqual(P.to_world((0, 1, 0), 0, 0, 0, 90)[0], 1)  # turned: looks toward +X

    def test_the_aim_point_follows_a_leaning_body(self):
        self.assertEqual(P.head_base(1.7, "relaxed")[1], 0)
        self.assertGreater(P.head_base(1.7, "run")[1], 0.1)


if __name__ == "__main__":
    unittest.main()
