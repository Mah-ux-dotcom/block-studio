import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import rig_logic as RL  # noqa: E402


def _skeleton(names):
    """A T-posed 1.8 m humanoid; `names` renames the bones (any naming scheme works)."""
    B = []

    def add(n, parent, head, tail):
        B.append({"name": names.get(n, n), "parent": names.get(parent, parent) if parent else None,
                  "head": head, "tail": tail})
    add("Hips", None, (0, 0, 0.95), (0, 0, 1.05))
    add("Spine", "Hips", (0, 0, 1.05), (0, 0, 1.2))
    add("Spine1", "Spine", (0, 0, 1.2), (0, 0, 1.35))
    add("Spine2", "Spine1", (0, 0, 1.35), (0, 0, 1.48))
    add("Neck", "Spine2", (0, 0, 1.48), (0, 0, 1.58))
    add("Head", "Neck", (0, 0, 1.58), (0, 0, 1.8))
    add("Ponytail", "Head", (0, 0.1, 1.7), (0, 0.15, 1.4))
    for s, x in (("Left", 1), ("Right", -1)):
        add(s + "Shoulder", "Spine2", (0.04 * x, 0, 1.45), (0.17 * x, 0, 1.45))
        add(s + "Arm", s + "Shoulder", (0.17 * x, 0, 1.45), (0.45 * x, 0, 1.45))
        add(s + "ArmTwist", s + "Arm", (0.3 * x, 0, 1.45), (0.35 * x, 0, 1.45))
        add(s + "ForeArm", s + "Arm", (0.45 * x, 0, 1.45), (0.7 * x, 0, 1.45))
        add(s + "Hand", s + "ForeArm", (0.7 * x, 0, 1.45), (0.78 * x, 0, 1.45))
        for f in ("Thumb", "Index", "Middle", "Ring"):
            add(s + "Hand" + f, s + "Hand", (0.78 * x, 0, 1.45), (0.85 * x, 0, 1.45))
        add(s + "UpLeg", "Hips", (0.1 * x, 0, 0.92), (0.1 * x, 0, 0.5))
        add(s + "Leg", s + "UpLeg", (0.1 * x, 0, 0.5), (0.1 * x, 0, 0.09))
        add(s + "Foot", s + "Leg", (0.1 * x, 0, 0.09), (0.1 * x, -0.12, 0.02))
        add(s + "ToeBase", s + "Foot", (0.1 * x, -0.12, 0.02), (0.1 * x, -0.18, 0.02))
    return B


class RolesTest(unittest.TestCase):
    def check(self, names):
        bones = _skeleton(names)
        roles, info = RL.roles(bones, 1.8)
        inv = {v: k for k, v in roles.items()}
        self.assertTrue(info["complete"], info)
        n = lambda k: names.get(k, k)
        self.assertEqual(roles[n("Head")], "head")
        self.assertEqual(roles[n("Neck")], "neck01")
        self.assertEqual(roles[n("Hips")], "root")
        self.assertEqual(roles[n("LeftShoulder")], "clavicle.L")
        self.assertEqual(roles[n("LeftArm")], "upperarm01.L")
        self.assertEqual(roles[n("RightForeArm")], "lowerarm01.R")
        self.assertEqual(roles[n("LeftHand")], "wrist.L")
        self.assertEqual(roles[n("RightUpLeg")], "upperleg01.R")
        self.assertEqual(roles[n("LeftLeg")], "lowerleg01.L")
        self.assertEqual(roles[n("LeftFoot")], "foot.L")
        self.assertIn("spine05", inv)
        self.assertIn("spine01", inv)
        self.assertNotIn(n("Ponytail"), roles)
        self.assertNotIn(n("LeftArmTwist"), roles)

    def test_by_shape_not_names(self):
        self.check({})
        # the same skeleton under meaningless names is read the same way
        bones = _skeleton({})
        scramble = {b["name"]: "joint_%02d" % i for i, b in enumerate(bones)}
        self.check(scramble)

    def test_joint_skeletons_with_guessed_tails(self):
        # glTF joints: the importer's tails point anywhere; the children's heads say where bones go
        bones = _skeleton({})
        for b in bones:
            b["tail"] = (b["head"][0], b["head"][1] + 0.05, b["head"][2])
        roles, info = RL.roles(bones, 1.8)
        self.assertTrue(info["complete"], info)
        self.assertEqual(roles["LeftArm"], "upperarm01.L")


class TemplateTest(unittest.TestCase):
    def test_joints_on_a_figure(self):
        rng = np.random.default_rng(1)
        pts = []
        # a crude figure 1.8 m tall: legs, torso, neck, head, arms out to the side
        for x in (-0.1, 0.1):
            pts.append(np.c_[rng.normal(x, 0.04, 2000), rng.normal(0, 0.04, 2000), rng.uniform(0, 0.9, 2000)])
        pts.append(np.c_[rng.uniform(-0.17, 0.17, 4000), rng.normal(0, 0.08, 4000), rng.uniform(0.9, 1.45, 4000)])
        pts.append(np.c_[rng.normal(0, 0.04, 500), rng.normal(0, 0.04, 500), rng.uniform(1.45, 1.57, 500)])
        pts.append(np.c_[rng.normal(0, 0.08, 1500), rng.normal(0, 0.09, 1500), rng.uniform(1.57, 1.8, 1500)])
        for s in (-1, 1):
            pts.append(np.c_[s * rng.uniform(0.17, 0.8, 1500), rng.normal(0, 0.03, 1500), rng.normal(1.4, 0.03, 1500)])
        J = RL.template_joints(np.concatenate(pts))
        self.assertAlmostEqual(J["_height"], 1.8, delta=0.15)
        self.assertGreater(J["hand"][0], 0.65)
        self.assertGreater(J["neck"][2], 1.35)
        self.assertLess(J["neck"][2], 1.62)
        names = [b[0] for b in RL.template_bones(J)]
        for n in ("head", "upperarm01.R", "lowerleg01.L", "spine05", "spine01"):
            self.assertIn(n, names)

    def test_toes_point_forward(self):
        rng = np.random.default_rng(2)
        body = np.c_[rng.normal(0, 0.1, 3000), rng.normal(0, 0.05, 3000), rng.uniform(0.1, 1.8, 3000)]
        foot = np.c_[rng.normal(0, 0.05, 800), rng.uniform(-0.18, 0.05, 800), rng.uniform(0, 0.03, 800)]
        ankle = np.c_[rng.normal(0, 0.04, 300), rng.uniform(-0.03, 0.03, 300), rng.uniform(0.09, 0.14, 300)]
        V = np.concatenate([body, foot, ankle])
        self.assertLess(RL.toe_direction(V), 0)
        V[:, 1] *= -1
        self.assertGreater(RL.toe_direction(V), 0)


if __name__ == "__main__":
    unittest.main()
