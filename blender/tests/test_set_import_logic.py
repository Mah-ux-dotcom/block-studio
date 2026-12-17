import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import set_import_logic as SL  # noqa: E402


class SetImportLogic(unittest.TestCase):
    def test_main_model_prefers_blend_then_glb_and_skips_junk(self):
        with tempfile.TemporaryDirectory() as d:
            paths = []
            for name, size in (("scene.gltf", 10), ("scene.bin", 99), ("room.fbx", 50), ("__MACOSX/._room.blend", 5), ("room.blend1", 9)):
                p = os.path.join(d, name)
                os.makedirs(os.path.dirname(p), exist_ok=True)
                with open(p, "wb") as fh:
                    fh.write(b"x" * size)
                paths.append(p)
            self.assertTrue(SL.main_model(paths).endswith("scene.gltf"))
            self.assertIsNone(SL.main_model([os.path.join(d, "scene.bin")]))

    def test_unit_scale(self):
        self.assertEqual(SL.unit_scale([12, 8, 3]), 1.0)
        self.assertEqual(SL.unit_scale([1200, 800, 300]), 0.01)
        self.assertEqual(SL.unit_scale([12000, 8000, 3000]), 0.001)
        self.assertAlmostEqual(SL.unit_scale([0.2, 0.1, 0.05]), 50.0)
        self.assertEqual(SL.unit_scale([1200, 800, 300], declared=0.0254), 0.0254)

    def test_floor_is_the_most_hit_height(self):
        hits = [0.0] * 30 + [0.75] * 8 + [-0.9] * 12 + [0.45] * 3
        self.assertAlmostEqual(SL.floor_level(hits), 0.0, places=2)
        self.assertEqual(SL.floor_level([]), 0.0)

    def test_focus_is_the_most_open_point(self):
        pts = [(5, 0, 0, [1, 1, 1, 1]), (0, 0, 0, [8, 8, 8, 8]), (1, 0, 0.5, [3, 3, 3, 3])]
        self.assertEqual(SL.pick_focus(pts, (0, 0)), (0, 0, 0))

    def test_camera_and_spots(self):
        yaw, dist = SL.pick_camera({0: 2.0, 90: 7.0, 180: 6.0}, ideal=5.5)
        self.assertEqual(yaw, 90)
        self.assertAlmostEqual(dist, 5.2)
        spots = SL.spots_near([(0.2, 0), (1.0, 0), (-1.0, 0), (0, 1.1), (5, 5)], (0, 0), n=4)
        self.assertEqual(spots[0], (0, 0))
        self.assertEqual(len(spots), 4)
        self.assertNotIn((0.2, 0), spots)


if __name__ == "__main__":
    unittest.main()
