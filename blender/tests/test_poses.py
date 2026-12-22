import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import poses as PZ  # noqa: E402


class Poses(unittest.TestCase):
    def test_left_moves_are_mirrored_and_parents_go_first(self):
        m = dict(PZ.moves("arms_raised"))
        self.assertEqual(m["upperarm01.R"], (-m["upperarm01.L"][0],) + m["upperarm01.L"][1:])
        order = [b for b, _ in PZ.moves("clap")]
        self.assertLess(order.index("upperarm01.L"), order.index("lowerarm01.L"))

    def test_both_sides_given_are_kept(self):
        m = dict(PZ.moves("fist_raised"))
        self.assertGreater(m["upperarm01.R"][2], 0)   # the raised fist
        self.assertLess(m["upperarm01.L"][2], 0)      # the other arm hangs

    def test_unknown_pose(self):
        with self.assertRaises(KeyError):
            PZ.moves("moonwalk")
        self.assertEqual(PZ.moves("standing"), [])


if __name__ == "__main__":
    unittest.main()


class GirdleTest(unittest.TestCase):
    """The collarbone follows the arm: still for a hanging arm, lifted for a raised one, forward for a reach."""

    def test_hanging_arm_leaves_the_girdle(self):
        import poses as PZ
        e, p = PZ.girdle_turns((0.2, 0.0, -1.0))
        self.assertEqual(e, 0.0)
        self.assertAlmostEqual(p, 0.0, places=3)

    def test_raised_arm_lifts_the_shoulder(self):
        import poses as PZ
        side, _ = PZ.girdle_turns((1.0, 0.0, 0.0))
        up, _ = PZ.girdle_turns((0.3, 0.0, 1.0))
        self.assertGreater(side, 15)          # arm out to the side: 90 deg, a third past 30
        self.assertGreater(up, side)          # overhead lifts more
        self.assertLessEqual(up, 32)

    def test_reach_and_cross_protract(self):
        import poses as PZ
        _, reach = PZ.girdle_turns((0.2, -1.0, 0.1))
        _, cross = PZ.girdle_turns((-0.8, -0.6, -0.2))
        _, back = PZ.girdle_turns((0.2, 0.8, -0.6))
        self.assertGreater(reach, 10)
        self.assertGreater(cross, reach)
        self.assertLess(back, 0)


class TwoBoneTest(unittest.TestCase):
    def test_reaches_with_lengths_kept_and_bends_to_pole(self):
        import math
        S, T = (0.0, 0.0, 1.5), (0.1, -0.3, 1.2)
        e, w = PZ.two_bone(S, T, 0.3, 0.28, (1.0, 0.0, 0.0))
        dist = lambda a, b: math.dist(a, b)  # noqa: E731
        self.assertAlmostEqual(dist(S, e), 0.3, places=4)
        self.assertAlmostEqual(dist(e, w), 0.28, places=4)
        self.assertAlmostEqual(dist(w, T), 0.0, places=4)
        mid = tuple((a + b) / 2 for a, b in zip(S, T))
        self.assertGreater(e[0], mid[0])                   # the elbow went toward the pole (+x)

    def test_out_of_reach_is_brought_in(self):
        import math
        e, w = PZ.two_bone((0, 0, 0), (2.0, 0, 0), 0.3, 0.3, (0, 0, -1))
        self.assertLess(math.dist((0, 0, 0), w), 0.6)
        self.assertAlmostEqual(w[1], 0.0, places=6)
