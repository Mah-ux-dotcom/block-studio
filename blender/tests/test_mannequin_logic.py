import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import mannequin_logic as M  # noqa: E402


class MannequinTests(unittest.TestCase):
    def test_height_and_joined_limbs(self):
        for height, gender, age in ((1.85, "male", 30), (1.6, "female", 20), (1.1, "female", 6)):
            bones, head = M.joints(height, gender, age)
            self.assertAlmostEqual(bones["head"][2][2], height)
            for name, (parent, start, _) in bones.items():
                if name.startswith(("forearm", "hand", "shin", "foot", "spine", "chest", "head")):
                    self.assertEqual(start, bones[parent][2], name)
            self.assertGreater(bones["foot.L"][2][2], 0)

    def test_children_have_bigger_heads(self):
        self.assertGreater(M.joints(1, "male", 5)[1][2], M.joints(1, "male", 30)[1][2])

    def test_poses_only_move_real_bones(self):
        bones = M.joints(1.7)[0]
        for name, turns in M.POSES.items():
            self.assertTrue(set(turns) <= set(bones), name)

    def test_pose_follows_the_line(self):
        self.assertEqual(M.pose_for("Did you see the new kid?", True), "talk")
        self.assertEqual(M.pose_for("Did you see the new kid?", False), "listen")
        self.assertEqual(M.pose_for("Hmm, maybe.", True), "think")
        self.assertEqual(M.pose_for("Run!", True), "run")
        self.assertEqual(M.pose_for(None, True), "relaxed")


if __name__ == "__main__":
    unittest.main()
