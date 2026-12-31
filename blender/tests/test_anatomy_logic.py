import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import anatomy_logic as A  # noqa: E402

MARKS = {"W": 0.25, "zP": 1.0, "zN": 1.5,
         "upperarm_l": ((0.25, 0.0, 1.45), (0.45, 0.0, 1.20)), "upperarm_r": ((-0.25, 0.0, 1.45), (-0.45, 0.0, 1.20)),
         "thigh_l": ((0.09, 0.0, 1.0), (0.14, 0.0, 0.55)), "thigh_r": ((-0.09, 0.0, 1.0), (-0.14, 0.0, 0.55))}


def torso(points, ny):
    co = np.array(points, dtype=float)
    nrm = np.tile([0.0, ny, 0.0], (len(co), 1))
    return co, nrm, {"torso": np.ones(len(co))}


class AnatomyTest(unittest.TestCase):
    def test_midline_of_the_abs_is_carved_and_the_flank_is_not(self):
        # linea alba at x=0 between Z 0.12 and 0.60 -> z 1.06..1.30; z=1.2 is mid-groove
        co, nrm, w = torso([(0.0, -0.1, 1.22), (0.035, -0.1, 1.22)], -1.0)  # between two rows of abs
        d = A.carve_depths(co, nrm, w, MARKS, "muscular", "male")
        self.assertGreater(d[0], 2 * A.MM)
        self.assertLess(d[1], d[0] / 3)

    def test_front_grooves_skip_the_back(self):
        co, nrm, w = torso([(0.0, 0.1, 1.2)], 1.0)  # same height on the back: the spine groove, not the abs
        front_only = [g for g in A.GROOVES if g[1] == "front"]
        saved, bulges = A.GROOVES[:], A.BULGES[:]
        try:
            A.GROOVES[:], A.BULGES[:] = front_only, []
            self.assertEqual(A.carve_depths(co, nrm, w, MARKS)[0], 0.0)
        finally:
            A.GROOVES[:], A.BULGES[:] = saved, bulges
        self.assertGreater(A.carve_depths(co, nrm, w, MARKS)[0], 0.0)  # the spine

    def test_depth_follows_the_build(self):
        co, nrm, w = torso([(0.0, -0.1, 1.2)], -1.0)
        depth = {b: abs(A.carve_depths(co, nrm, w, MARKS, b, "male")[0]) for b in ("lean", "average", "heavy")}
        self.assertGreater(depth["lean"], depth["average"])
        self.assertGreater(depth["average"], depth["heavy"])
        man = A.carve_depths(co, nrm, w, MARKS, "lean", "male")[0]
        woman = A.carve_depths(co, nrm, w, MARKS, "lean", "female")[0]
        self.assertLess(abs(woman), abs(man))

    def test_men_only_grooves_are_left_off_women(self):
        names = {g[0] for g in A.grooves_for("female")}
        self.assertIn("spine", names)
        self.assertNotIn("abs_1", names)
        self.assertNotIn("pec_lower", names)

    def test_grooves_taper_to_nothing_at_their_ends(self):
        along = np.array([0.0, 0.1, 0.5, 0.9, 1.0])
        t = A._taper(along)
        self.assertEqual(t[0], 0.0)
        self.assertEqual(t[-1], 0.0)
        self.assertEqual(t[2], 1.0)

    def test_limb_angle_is_zero_outside_the_arm_and_grows_toward_the_back(self):
        head, tail = (np.array(p) for p in MARKS["upperarm_l"])
        mid = (head + tail) / 2
        out = np.array([0.8, 0.0, 0.6])  # outward and perpendicular to the bone
        co = np.array([mid + 0.05 * out, mid + np.array([0.0, 0.05, 0.0])])
        ang, t, radius, _ = A._limb_coords(co, head, tail, np.array([1.0, 0, 0]), np.array([0, 1.0, 0]))
        self.assertAlmostEqual(ang[0], 0.0, delta=1)
        self.assertAlmostEqual(ang[1], 90.0, delta=1)
        self.assertAlmostEqual(t[0], 0.5, delta=0.01)
        self.assertAlmostEqual(radius[0], 0.05, delta=0.001)

    def test_both_sides_carve_the_same(self):
        head, tail = (np.array(p) for p in MARKS["thigh_l"])
        p = head + 0.75 * (tail - head) + np.array([0.0, -0.07, 0.0])  # front of the left thigh
        q = p * np.array([-1, 1, 1])  # the same point on the right
        co = np.array([p, q])
        nrm = np.array([[0, -1.0, 0], [0, -1.0, 0]])
        w = {"thigh_l": np.array([1.0, 0.0]), "thigh_r": np.array([0.0, 1.0])}
        d = A.carve_depths(co, nrm, w, MARKS, "muscular", "male")
        self.assertAlmostEqual(d[0], d[1], places=7)

    def test_muscle_bellies_rise_between_the_grooves(self):
        # middle of the second ab block: raised (negative depth), and higher than the groove beside it
        z = 1.0 + 0.437 * 0.5
        co, nrm, w = torso([(0.14 * 0.25, -0.1, z), (0.0, -0.1, z)], -1.0)
        d = A.carve_depths(co, nrm, w, MARKS, "muscular", "male")
        self.assertLess(d[0], 0.0)
        self.assertGreater(d[1], d[0])

    def test_bellies_ease_out_without_an_edge(self):
        r = np.linspace(0, 0.12, 25)
        b = A._bump(r, np.zeros_like(r), 0.03, 0.03)
        self.assertAlmostEqual(float(b[0]), 1.0)
        self.assertTrue(np.all(np.diff(b) < 0))
        self.assertLess(float(b[-1]), 0.01)
        steps = -np.diff(b)
        self.assertLess(steps.max(), 0.2)  # no cliff anywhere

    def test_smoothing_blends_a_spike_into_its_neighbours(self):
        edges = np.array([[0, 1], [1, 2], [2, 3], [3, 4]])
        out = A.smooth_field(np.array([0, 0, 1.0, 0, 0]), edges, iterations=3)
        self.assertLess(out[2], 1.0)
        self.assertGreater(out[1], 0.0)
        self.assertAlmostEqual(out[1], out[3])

    def test_chest_is_a_plate_fullest_above_its_lower_edge(self):
        X = np.full(5, 0.3)
        edge = 0.575
        Z = np.array([edge - 0.06, edge + 0.04, edge + 0.12, edge + 0.25, 1.1])
        h = A.pectoral_plate(X, Z, 0.25, 0.5)
        self.assertEqual(h[0], 0.0)  # below the edge: none
        self.assertGreater(h[1], h[2])  # fullest just above the edge
        self.assertGreater(h[2], h[3])  # thinning toward the collarbone
        self.assertGreater(h[3], 0.0)
        self.assertEqual(h[4], 0.0)  # nothing on the neck
        mid = A.pectoral_plate(np.array([0.0, 0.3]), np.array([0.7, 0.7]), 0.25, 0.5)
        self.assertLess(mid[0], mid[1])  # tapers into the breastbone

    def test_abs_are_one_strap_with_shallow_crossing_lines(self):
        names = {g[0]: g for g in A.GROOVES}
        self.assertLess(names["abs_1"][4], names["linea_alba"][4])
        strap = next(b for b in A.BULGES if b[0] == "rectus_abdominis")
        self.assertGreater(strap[3][1], 3 * strap[3][0])  # long and narrow, the length of the abs

    def test_chest_flatten_pushes_back_only_what_sticks_out(self):
        X = np.full(20, 0.3)
        Z = np.full(20, 0.75)
        co = np.zeros((20, 3))
        co[:, 0] = np.linspace(0.0, 0.3, 20)  # across the chest, one cell after another
        co[:, 1] = -np.linspace(0.10, 0.16, 20)  # forward positions, the outer ones furthest out
        push = A.chest_flatten(co, X, Z, np.ones(20))
        self.assertEqual(push[0], 0.0)
        self.assertGreater(push[-1], push[10])
        man = A.chest_push(co, np.tile([0.0, -1.0, 0.0], (20, 1)), {"torso": np.ones(20)},
                           {"W": 1.0, "zP": 0.0, "zN": 1.0})
        self.assertTrue(np.all(man >= 0))
        woman = A.chest_push(co, np.tile([0.0, -1.0, 0.0], (20, 1)), {"torso": np.ones(20)},
                             {"W": 1.0, "zP": 0.0, "zN": 1.0}, "female")
        self.assertFalse(woman.any())
        self.assertTrue(np.all(A.chest_flatten(co, X, np.full(20, 0.2), np.ones(20)) == 0))  # not the belly

    def test_trapezius_pressed_down_beside_the_neck_only(self):
        up = np.tile([0.0, 0.0, 1.0], (3, 1))
        X = np.array([0.1, 0.45, 0.45])
        Z = np.array([1.05, 1.05, 0.6])
        d = A.trap_lower(X, Z, up, np.ones(3))
        self.assertEqual(d[0], 0.0)  # the neck itself
        self.assertGreater(d[1], 0.0)  # the top of the trapezius
        self.assertEqual(d[2], 0.0)  # not the chest
        side = A.trap_lower(X, Z, np.tile([1.0, 0.0, 0.0], (3, 1)), np.ones(3))
        self.assertFalse(side.any())  # only surfaces facing up


if __name__ == "__main__":
    unittest.main()
