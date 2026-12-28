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


if __name__ == "__main__":
    unittest.main()
