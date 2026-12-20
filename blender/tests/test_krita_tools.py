"""bpy-free, Krita-free tests for the Krita drawing aids: perspective rulers (vanishing points placed on
the page and written into a .kra) and the seed strokes for Krita's Colorize Mask flats.
Run: python -m unittest discover -s blender/tests"""
import importlib.util
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "blender"))
import finish_logic as F  # noqa: E402
import page_logic as P  # noqa: E402

_spec = importlib.util.spec_from_file_location("bt_assistants", ROOT / "krita" / "blocktales_bridge" / "assistants.py")
A = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(A)


class VanishingTest(unittest.TestCase):
    def test_points_follow_the_panel_crop(self):
        rect = (100, 200, 400, 500)
        full = (0.0, 0.0, 1.0, 1.0)
        out = P.vanishing_to_page([{"axis": "x", "x": 0.5, "y": 0.5}, {"axis": "z", "x": 0.5, "y": 3.0}], full, rect)
        self.assertEqual(out[0], {"axis": "x", "x": 300.0, "y": 450.0})
        self.assertAlmostEqual(out[1]["y"], 200 + 3.0 * 500)  # far below the panel: verticals converge downward
        self.assertEqual(P.vanishing_to_page(None, full, rect), [])


class GuidesTest(unittest.TestCase):
    def test_guides_fan_across_each_panel(self):
        body = P.perspective_guides_svg_body([{"index": 1, "rect": [0, 0, 400, 500],
                                               "vanishing": [{"axis": "x", "x": -900, "y": 200}]},
                                              {"index": 2, "rect": [0, 600, 400, 500]}])
        self.assertIn('clipPath id="guides1"', body)
        self.assertNotIn("guides2", body)
        self.assertEqual(body.count("M-900.0 200.0"), 15)
        self.assertEqual(P.perspective_guides_svg_body([{"index": 3, "rect": [0, 0, 5, 5]}]), "")


class AssistantsTest(unittest.TestCase):
    PANELS = [{"rect": [10, 10, 180, 100], "vanishing": [{"axis": "x", "x": -300, "y": 40}, {"axis": "z", "x": 100, "y": 900}]},
              {"rect": [10, 130, 180, 100], "vanishing": [{"axis": "y", "x": 95, "y": 160}]},
              {"rect": [10, 250, 180, 100]}]

    def test_one_local_ruler_per_axis_with_unique_handles(self):
        items = A.page_assistants(self.PANELS)
        self.assertEqual(len(items), 3)
        ids = []
        for _, xml in items:
            self.assertIn('type="vanishing point"', xml)
            self.assertIn('<isLocal value="1"/>', xml)
            ids += [int(t.split('"')[0]) for t in xml.split('<handle id="')[1:]]
        self.assertEqual(len(ids), 9)
        self.assertEqual(len(set(ids)), 9)
        self.assertIn('x="10.000" y="130.000"', items[2][1])  # the second panel's corner bounds its ruler

    def test_written_into_the_kra(self):
        with tempfile.TemporaryDirectory() as d:
            kra = Path(d) / "p.kra"
            with zipfile.ZipFile(kra, "w") as z:
                z.writestr("mimetype", "application/x-krita", compress_type=zipfile.ZIP_STORED)
                z.writestr("maindoc.xml", '<?xml version="1.0"?><DOC><IMAGE width="200" name="page-01" height="400">'
                                          '<layers/></IMAGE></DOC>')
            self.assertEqual(A.add_to_kra(str(kra), self.PANELS), 3)
            with zipfile.ZipFile(kra) as z:
                names = z.namelist()
                self.assertEqual(names[0], "mimetype")
                self.assertEqual(z.getinfo("mimetype").compress_type, zipfile.ZIP_STORED)
                self.assertIn("page-01/assistants/vanishing point2.assistant", names)
                main = z.read("maindoc.xml").decode()
                self.assertIn('<assistant type="vanishing point" filename="vanishing point0.assistant"/>', main)
                self.assertLess(main.index("<assistants>"), main.index("</IMAGE>"))
            self.assertEqual(A.add_to_kra(str(kra), [{"rect": [0, 0, 5, 5]}]), 0)


class FlatSeedsTest(unittest.TestCase):
    def test_a_seed_inside_each_colour_and_background_outside(self):
        h, w = 80, 120
        albedo = np.zeros((h, w, 3), np.float32)
        albedo[:, :60] = (0.8, 0.6, 0.5)   # skin
        albedo[:, 60:] = (0.1, 0.1, 0.1)   # shirt
        cast = np.zeros((h, w), np.float32)
        cast[10:70, 10:110] = 1
        lines = np.zeros((h, w), np.float32)
        lines[:, 60] = 1                    # the line between them
        seed, colours = F.flat_seeds(albedo, cast, lines)
        self.assertEqual(len(colours), 2)
        values = {int(v) for v in np.unique(seed)}
        self.assertEqual(values, {0, F.SEED_STEP, 2 * F.SEED_STEP, F.SEED_BACKGROUND})
        skin = colours.index([204, 153, 128]) + 1
        self.assertEqual(seed[40, 30], skin * F.SEED_STEP)          # deep inside the skin
        self.assertEqual(seed[40, 60], 0)                             # never on the line
        self.assertEqual(seed[11, 30], 0)                             # inset from the edge
        self.assertEqual(seed[5, 5], F.SEED_BACKGROUND)              # outside the characters

    def test_nothing_to_seed_without_characters(self):
        seed, colours = F.flat_seeds(np.zeros((20, 20, 3)), np.zeros((20, 20)), np.zeros((20, 20)))
        self.assertEqual(colours, [])


if __name__ == "__main__":
    unittest.main()
