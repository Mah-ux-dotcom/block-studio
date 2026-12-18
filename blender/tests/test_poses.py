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
