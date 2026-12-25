import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
try:
    import numpy as np
    import mould_clay as MC
    import mould_clothes as CL
    import mould_person as MP
except ImportError:
    np = None

MAN = {"id": "a", "gender": "male", "age": 28, "muscle": .8, "height": 1.84, "look": {"abs": 1, "shirtless": True}, "hair": {"length": "short", "style": "messy"}}


@unittest.skipIf(np is None, "needs numpy")
class Mould(unittest.TestCase):
    def edges(self, q):
        e = np.sort(np.concatenate([q[:, [0, 1]], q[:, [1, 2]], q[:, [2, 3]], q[:, [3, 0]]]), 1)
        return np.unique(e, axis=0, return_counts=True)[1]

    def test_shapes_fuse_into_one_closed_skin(self):
        c = MC.Clay()
        c.ball((0, 0, 0), .05, mirror=False)
        c.cone((.03, 0, 0), (.10, 0, 0), .02, .01, k=.02)
        v, q = MC.skin(MC.Block((-.14, -.08, -.08), (.14, .08, .08), .004).press(c))
        self.assertTrue((self.edges(q) == 2).all())
        self.assertAlmostEqual(v[:, 0].max(), .11, delta=.004)
        self.assertAlmostEqual(v[:, 0].max(), -v[:, 0].min(), delta=.002)

    def test_abs_are_pressed_into_the_stomach(self):
        def depth(a):
            p = MP.Person({**MAN, "look": {"abs": a}})
            b = MC.Block((-.10, -.20, p.z(1.18)), (.10, .02, p.z(1.33)), .004).press(p.body)
            v, _ = MC.skin(b)
            front = lambda x: v[(np.abs(v[:, 0] - x) < .004) & (np.abs(v[:, 2] - p.z(1.235)) < .004), 1].min()
            return front(0) - front(.032 * p.scale)
        self.assertGreater(depth(1.0), depth(0.0) + .002)

    def test_words_change_the_face(self):
        def width(look, z):
            p = MP.Person({**MAN, "look": look})
            b = MC.Block((-.10, -.12, -.03), (.10, .10, .24), .003).press(p.head)
            v, _ = MC.skin(b)
            return v[(np.abs(v[:, 2] - z) < .003) & (v[:, 1] < -.01), 0].max()
        self.assertGreater(width({"jawWidth": 1}, .035), width({"jawWidth": -1}, .035) + .006)
        sizes = [MP.eye(MP.traits({**MAN, "look": {"eyeOpen": k}}))["up"] for k in (-1, 0, 1)]
        self.assertTrue(sizes[0] < sizes[1] < sizes[2])

    def test_hair_starts_inside_the_skull_and_spares_the_face(self):
        for style, length in (("messy", "short"), ("straight", "long"), ("ponytail", "long"), ("curly", "medium")):
            p = MP.Person({**MAN, "hair": {"length": length, "style": style}})
            b = MC.Block((-.11, -.125, -.05), (.11, .13, .26), .003).press(p.neck_in_head_frame()).press(p.head)
            clay, _, _ = MP.hair(p.t, b.at, b.at)
            ends = np.array([op["b"] for op in clay.ops if op["kind"] == "cone"])
            starts = np.array([op["a"] for op in clay.ops if op["kind"] == "cone"])
            self.assertLess(float(b.at(starts).min()), -.001, style)
            in_eyes = (np.abs(ends[:, 0]) < .045) & (ends[:, 1] < -.07) & (np.abs(ends[:, 2] - .106) < .012)
            self.assertLess(in_eyes.mean(), .01, style)
        self.assertIsNone(MP.hair(MP.traits({**MAN, "hair": {"length": "bald"}}), None, None))

    def test_rig_has_the_bones_the_films_need(self):
        J = MP.Person(MAN).joints()
        for n in ("root", "spine05", "spine01", "neck01", "head", "jaw", "upperarm01.L", "lowerarm01.R", "wrist.L", "finger5-3.R", "upperleg01.L", "lowerleg01.R", "foot.L"):
            self.assertIn(n, J)
        for n, (parent, a, b) in J.items():
            self.assertTrue(parent is None or parent in J, n)
            self.assertGreater(np.linalg.norm(np.subtract(a, b)), .004, n)

    def test_height_is_the_height_asked_for(self):
        for h in (1.55, 1.95):
            p = MP.Person({**MAN, "height": h})
            self.assertAlmostEqual(p.chin + MP.HEAD * p.head_scale, h, places=5)

    def test_nobody_goes_without_clothes(self):
        plan = lambda **k: CL.wardrobe({"clothing": [], **k}, MP.traits(k))
        self.assertTrue(plan(gender="male", age=30, look={"shirtless": True})["bottom"])
        self.assertIsNone(plan(gender="male", age=30, look={"shirtless": True})["top"])
        for who in ({"gender": "female", "age": 30}, {"gender": "male", "age": 15}, {"gender": "androgynous", "age": 25}):
            self.assertTrue(plan(**who, look={"shirtless": True})["top"], who)
        self.assertEqual(plan(gender="male", age=30, clothing=["red cape"])["unknown"], ["red cape"])


if __name__ == "__main__":
    unittest.main()
