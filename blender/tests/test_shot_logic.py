import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import shot_logic as SL  # noqa: E402


class ShotLogicTests(unittest.TestCase):
    def test_close_up_sees_the_face_in_three_quarter_view(self):
        # the hallway run: Mara faced -51.8 and Kai 58.2, the main camera straight ahead (about 0)
        for facing in (-51.8, 58.2, 120.0, -170.0):
            for cam in (-4.0, 0.0, 4.0):
                yaw = SL.close_up_yaw(facing, cam)
                self.assertLessEqual(abs(SL.wrap(yaw - facing)), SL.CLOSE_TURN + 1e-9)

    def test_turns_toward_the_open_side(self):
        self.assertAlmostEqual(SL.close_up_yaw(-51.8, 0.0), -26.8)
        self.assertAlmostEqual(SL.close_up_yaw(58.2, 0.0), 33.2)

    def test_face_already_toward_the_camera_is_shot_from_the_camera_side(self):
        self.assertAlmostEqual(SL.close_up_yaw(10.0, 0.0), 0.0)

    def test_wraps_around(self):
        self.assertAlmostEqual(SL.close_up_yaw(170.0, -170.0), -170.0)
        self.assertAlmostEqual(SL.close_up_yaw(170.0, -140.0), -165.0)
        self.assertAlmostEqual(SL.wrap(190.0), -170.0)


    def test_orbit_camera_behind_and_above(self):
        # the bus panel: straight behind a figure walking toward +Y (facing 180), looking down 50 degrees
        pos, aim, lens, roll = SL.orbit_camera({"yaw": 180, "pitch": 50, "distance": 1.0, "lens": 40, "aim": 0.6}, (0, -1), 0.0, 1.7, 180)
        self.assertAlmostEqual(aim[2], 1.02)
        self.assertAlmostEqual(pos[0], 0.0, places=6)
        self.assertLess(pos[1], -1.0)              # behind her (she walks toward +Y)
        self.assertGreater(pos[2], 1.7)            # above her head
        self.assertEqual((lens, roll), (40.0, 0.0))

    def test_orbit_camera_named_aim_and_profile(self):
        pos, aim, _, _ = SL.orbit_camera({"yaw": 90, "distance": 2.0, "aim": "head"}, (0, 0), 0.0, 2.0, 0)
        self.assertAlmostEqual(aim[2], 1.86)
        self.assertAlmostEqual(pos[0], 2.0)       # a figure facing -Y has its left side at +X
        self.assertAlmostEqual(pos[1], 0.0, places=6)

    def test_orbit_offset_slides_the_aim_to_the_frame_right(self):
        # a camera at -Y looking +Y has +X on its right
        _, aim, _, _ = SL.orbit_camera({"yaw": -90, "distance": 3, "offset": [0.5, 0.1]}, (0, 0), 0.0, 1.8, 90)
        self.assertAlmostEqual(aim[0], 0.5)
        self.assertAlmostEqual(aim[1], 0.0, places=6)

if __name__ == "__main__":
    unittest.main()
