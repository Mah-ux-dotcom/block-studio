"""bpy-free tests for blender/clip_logic.py. Run: python -m unittest discover -s blender/tests"""
import math
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import clip_logic as C  # noqa: E402


def turn_y(deg):
    a = math.radians(deg) / 2
    return {"Head": (0, 0, 0, 0, math.sin(a), 0, math.cos(a))}


class ClipLogicTest(unittest.TestCase):
    def test_loops_end_where_they_start(self):
        for name, (_, loop, _, pose, _) in C.STARTER_CLIPS.items():
            if not loop:
                continue
            a, b = pose(0.0), pose(1.0)
            for bone in a:
                for x, y in zip(a[bone], b[bone]):
                    self.assertAlmostEqual(x, y, 6, f"{name} {bone}")

    def test_knees_and_elbows_only_bend_the_human_way(self):
        for name, (_, _, _, pose, _) in C.STARTER_CLIPS.items():
            for k in range(41):
                p = pose(k / 40)
                for side in ("Left", "Right"):
                    self.assertGreaterEqual(p.get(side + "LowerLeg", (0,))[0], -1e-9, name)
                    self.assertLessEqual(p.get(side + "LowerArm", (0,))[0], 1e-9, name)

    def test_poses_only_use_r15_parts(self):
        for name, (_, _, priority, pose, _) in C.STARTER_CLIPS.items():
            self.assertLessEqual(set(pose(0.3)) - {"root"}, set(C.R15_PARENTS), name)
            self.assertIn(priority, C.PRIORITIES)

    def test_steady_motion_needs_two_keys_and_a_corner_three(self):
        steady = [turn_y(2 * k) for k in range(11)]
        self.assertEqual(C.reduce_keys(steady), [0, 10])
        corner = [turn_y(4 * min(k, 10 - k)) for k in range(11)]
        self.assertEqual(C.reduce_keys(corner), [0, 5, 10])
        self.assertEqual(C.reduce_keys(steady, keep=[3]), [0, 3, 10])

    def test_priority_from_the_action_name(self):
        self.assertEqual(C.guess_priority("Hero_Idle"), "Idle")
        self.assertEqual(C.guess_priority("SprintFast"), "Movement")
        self.assertEqual(C.guess_priority("SwordSlash"), "Action")


if __name__ == "__main__":
    unittest.main()
