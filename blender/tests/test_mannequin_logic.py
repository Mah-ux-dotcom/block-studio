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


    def test_views_turn_relative_to_the_camera(self):
        self.assertEqual(M.facing_for("front", 20), 20)
        self.assertEqual(M.facing_for("back", 20), -160)
        self.assertEqual(M.facing_for("profile", 0), 90)
        self.assertIsNone(M.facing_for("upside_down", 0))

    def test_fight_poses_exist_and_close_the_fists(self):
        for name in ("punch", "hook", "guard", "hands_in_pockets", "power_stance", "confident", "stroll"):
            self.assertIn(name, M.POSES)
        self.assertTrue({"punch", "hook", "guard"} <= M.FIST_POSES)

    def test_men_are_built_two_to_one(self):
        # shoulders out, hips and legs in: a muscular man is much broader at the top than an average one
        avg, mus = M.joints(1.8, "male", 25, "average")[0], M.joints(1.8, "male", 25, "muscular")[0]
        self.assertGreater(mus["upper_arm.L"][1][0], avg["upper_arm.L"][1][0])
        for build in ("average", "athletic", "muscular"):
            j = M.joints(1.8, "male", 25, build)[0]
            self.assertGreater(j["upper_arm.L"][1][0] / j["thigh.L"][1][0], 2.8)
        self.assertEqual(M.UPPER_TO_LOWER, 2.0)

    def test_women_keep_their_own_shoulders(self):
        self.assertAlmostEqual(M.joints(1.65, "female", 25, "average")[0]["upper_arm.L"][1][0], 0.098 * 1.65)


class StandingPoseSymmetryTest(unittest.TestCase):
    def test_standing_poses_are_mirror_exact(self):
        # left and right joints of a standing figure bend the same way: x equal, y and z mirrored
        for name in ("relaxed", "listen", "hands_in_pockets", "confident", "power_stance"):
            pose = M.POSES[name]
            for bone, (x, y, z, *tw) in pose.items():
                if bone.endswith(".L"):
                    self.assertEqual(pose.get(bone[:-1] + "R"), (x, -y, -z, *[-t for t in tw]), f"{name}: {bone}")


if __name__ == "__main__":
    unittest.main()
