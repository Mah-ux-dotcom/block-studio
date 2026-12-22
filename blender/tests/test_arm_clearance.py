import math
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import rig_logic as RL  # noqa: E402


def rotate(p, pivot, axis, deg):
    """Rodrigues rotation of p about pivot."""
    a = math.radians(deg)
    v = [p[i] - pivot[i] for i in range(3)]
    k = axis
    c, s = math.cos(a), math.sin(a)
    kv = RL._cross(k, v)
    kd = RL._dot(k, v)
    return tuple(pivot[i] + v[i] * c + kv[i] * s + k[i] * kd * (1 - c) for i in range(3))


class SegmentTest(unittest.TestCase):
    def test_crossing_segments(self):
        pa, pb, d = RL.segment_closest((-1, 0, 0), (1, 0, 0), (0, -1, 1), (0, 1, 1))
        self.assertAlmostEqual(d, 1.0)
        self.assertAlmostEqual(pa[0], 0.0)

    def test_parallel_segments(self):
        _, _, d = RL.segment_closest((0, 0, 0), (0, 0, 1), (0.3, 0, 0), (0.3, 0, 1))
        self.assertAlmostEqual(d, 0.3)

    def test_point_segment_clamps(self):
        q, t = RL.point_segment((0, 0, 5), (0, 0, 0), (0, 0, 1))
        self.assertEqual(t, 1.0)


class ClearanceTest(unittest.TestCase):
    def test_forearm_pushed_out_of_head(self):
        """A forearm ending inside the head is swung about the shoulder until it is clear."""
        head = ((0, 0, 1.6), (0, 0, 1.8), 0.11)
        shoulder = (0.2, 0, 1.45)
        elbow = (0.25, -0.25, 1.45)
        hand = (0.02, -0.05, 1.68)                 # fist inside the face
        for _ in range(20):
            depth, pa, pb = RL.penetration((elbow, hand, 0.045), head)
            if depth <= 0.002:
                break
            axis, deg = RL.clearing_turn(shoulder, pa, pb, depth)
            elbow, hand = rotate(elbow, shoulder, axis, deg), rotate(hand, shoulder, axis, deg)
        self.assertLessEqual(RL.penetration((elbow, hand, 0.045), head)[0], 0.002)
        # the elbow stays roughly where the shoulder holds it: the arm turns, it does not stretch
        self.assertAlmostEqual(RL._len(RL._sub(elbow, shoulder)), RL._len(RL._sub((0.25, -0.25, 1.45), shoulder)), 6)

    def test_clear_arm_does_not_move(self):
        depth, pa, pb = RL.penetration(((0.4, 0, 1.0), (0.4, 0, 0.8), 0.04), ((0, 0, 0.9), (0, 0, 1.4), 0.15))
        self.assertLess(depth, 0)


if __name__ == "__main__":
    unittest.main()
