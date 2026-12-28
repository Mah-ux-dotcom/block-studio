import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

try:
    import numpy as np
    import pose_logic as PL
except ImportError:  # numpy ships with Blender; plain CI python may not have it
    np = None


@unittest.skipIf(np is None, "numpy not installed")
class PoseTests(unittest.TestCase):
    def test_draws_openpose_colours_on_black(self):
        joints = {"neck": (50, 30), "r_shoulder": (40, 30), "l_shoulder": (60, 30), "nose": (50, 20)}
        img = PL.draw(100, 100, [joints], stick=3)
        self.assertEqual(img.shape, (100, 100, 3))
        self.assertTrue((img[90, 90] == 0).all())                     # background black
        self.assertEqual(tuple(img[20, 50]), PL.COLOURS[0])          # the nose joint in OpenPose's red
        self.assertGreater(int(img[30, 45].sum()), 0)                # the shoulder limb drawn

    def test_far_side_of_the_face_is_left_out(self):
        face = PL.face_points(1.7, 0.13, 0.17, 0.22)
        centre = face.pop("centre")
        # camera straight in front (-Y): both eyes seen; camera at the figure's left (+x): its right eye and ear hidden
        front = PL.visible_face(face, centre, (0, -3, centre[2]))
        self.assertTrue({"r_eye", "l_eye", "nose"} <= set(front))
        side = PL.visible_face(face, centre, (3, 0, centre[2]))
        self.assertNotIn("r_eye", side)
        self.assertNotIn("r_ear", side)
        self.assertIn("l_ear", side)

    def test_neck_and_frame(self):
        self.assertEqual(PL.neck_point({"r_shoulder": (0, 0, 1), "l_shoulder": (2, 0, 1)}), (1.0, 0.0, 1.0))
        self.assertIsNone(PL.neck_point({"r_shoulder": (0, 0, 1)}))
        kept = PL.in_frame({"a": (10, 10), "b": (-500, 10), "c": (105, 50)}, 100, 100)
        self.assertEqual(set(kept), {"a", "c"})


if __name__ == "__main__":
    unittest.main()
