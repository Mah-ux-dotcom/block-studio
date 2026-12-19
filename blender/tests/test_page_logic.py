"""bpy-free tests for blender/page_logic.py. Run: python -m unittest discover -s blender/tests"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import page_logic as P  # noqa: E402


def inside(r, outer):
    x, y, w, h = r
    return x >= 0 and y >= 0 and x + w <= outer[0] and y + h <= outer[1]


class PageLogicTest(unittest.TestCase):
    def test_manga_rows_and_right_to_left_order(self):
        panels = [{"shot": "wide"}, {"shot": "close"}, {"shot": "close"}, {"shot": "medium"}, {"shot": "wide"}]
        self.assertEqual(P.manga_rows(panels), [[0], [1, 2], [3], [4]])
        pages = P.manga_pages(panels)
        self.assertEqual(len(pages), 2)
        rects = {p["index"]: p["rect"] for p in pages[0]["panels"]}
        self.assertGreater(rects[1][0], rects[2][0])  # first of the pair is on the right
        self.assertEqual(rects[1][1], rects[2][1])
        for p in pages[0]["panels"]:
            self.assertTrue(inside(p["rect"], P.MANGA_PAGE))
        # no overlaps
        rs = list(rects.values())
        for i, a in enumerate(rs):
            for b in rs[i + 1:]:
                self.assertFalse(a[0] < b[0] + b[2] and b[0] < a[0] + a[2] and a[1] < b[1] + b[3] and b[1] < a[1] + a[3])

    def test_rows_are_shared_evenly_between_pages(self):
        panels = [{"shot": "wide"}, {"shot": "close"}, {"shot": "close"}, {"shot": "wide"}, {"shot": "close"}]
        pages = P.manga_pages(panels)  # 4 rows -> 2 + 2, not 3 + 1
        self.assertEqual([len({p["rect"][1] for p in pg["panels"]}) for pg in pages], [2, 2])
        last = pages[-1]["panels"][-1]["rect"]
        self.assertGreater(last[1] + last[3], P.MANGA_PAGE[1] * 0.85)  # the page is filled

    def test_manhwa_strip_is_one_column_and_splits_when_tall(self):
        strips = P.manhwa_strips([{"shot": "wide"}, {"shot": "close"}])
        self.assertEqual(len(strips), 1)
        a, b = (p["rect"] for p in strips[0]["panels"])
        self.assertEqual(a[2], P.MANHWA_WIDTH)
        self.assertLess(b[2], P.MANHWA_WIDTH)
        self.assertGreater(b[1], a[1] + a[3])
        many = P.manhwa_strips([{"shot": "medium"}] * 30)
        self.assertGreater(len(many), 1)
        self.assertTrue(all(s["height"] <= P.MANHWA_MAX_HEIGHT for s in many))

    def test_wrap_and_crop(self):
        self.assertEqual(P.wrap("Did you see the new kid?", 12), ["Did you see", "the new kid?"])
        u0, v0, u1, v1 = P.cover_crop(1000, 750, 500, 750)  # tall slot from a wide image
        self.assertEqual((v0, v1), (0.0, 1.0))
        self.assertAlmostEqual((u1 - u0) * 1000 / 750, 500 / 750)
        x, y = P.image_to_panel(0.5, 0.5, (0.25, 0, 0.75, 1), (100, 200, 400, 600))
        self.assertEqual((x, y), (300, 500))

    def test_balloon_stays_in_panel_and_tail_points_at_mouth(self):
        rect = (100, 100, 600, 500)
        b = P.balloon(rect, "Want to get coffee tomorrow?", mouth=(450, 420), head=(450, 380), font_px=30)
        self.assertGreaterEqual(b["cx"] - b["rx"], rect[0])
        self.assertLessEqual(b["cx"] + b["rx"], rect[0] + rect[2])
        self.assertGreaterEqual(b["cy"] - b["ry"], rect[1])
        self.assertIsNotNone(b["tail"])
        tip = b["tail"][2]
        self.assertGreater(tip[1], b["cy"] + b["ry"] - 1)   # below the balloon
        self.assertLess(tip[1], 420)                        # but not on the mouth
        self.assertIsNone(P.balloon(rect, "Hello", None, None)["tail"])
        self.assertEqual(P.balloon(rect, "hi there", None, None, upper=True)["lines"], ["HI THERE"])


class Lettering(unittest.TestCase):
    rect = (0, 0, 800, 1000)

    def test_tail_stops_at_the_face(self):
        import math
        head, mouth = (400, 500), (405, 540)
        b = P.balloon(self.rect, "Hello there", mouth, head, font_px=30)
        tip = b["tail"][2]
        self.assertGreater(math.hypot(tip[0] - head[0], tip[1] - head[1]), 40 * 1.8)

    def test_balloon_over_a_close_up_face_has_no_tail(self):
        b = P.balloon(self.rect, "Hi", (400, 300), (400, 120), font_px=30)
        self.assertIsNone(b["tail"])

    def test_caption_in_the_corner(self):
        c = P.caption_box(self.rect, "Korea -- Maximum Security Division")
        self.assertLess(c["x"], 40)
        self.assertLess(c["y"], 40)

    def test_thought_box_clear_of_face_and_caption(self):
        cap = P.caption_box(self.rect, "Later.")
        t = P.thought_box(self.rect, "...Nothing.", head=(400, 500), avoid=[(cap["x"], cap["y"], cap["w"], cap["h"])])
        self.assertFalse(t["y"] < 500 < t["y"] + t["h"] and t["x"] < 400 < t["x"] + t["w"])
        self.assertTrue(t["x"] > cap["x"] + cap["w"] or t["y"] > cap["y"] + cap["h"])

    def test_chant_and_sfx_and_speed_lines(self):
        ch = P.chant_balloons(self.rect, "Jake!", count=3)
        self.assertEqual(len(ch), 3)
        self.assertEqual(ch[0]["lines"], ["JAKE!"])
        fx = P.sfx_layout(self.rect, "*CLAP*", focus=[(400, 300)])
        self.assertEqual(fx["text"], "CLAP")
        self.assertGreater(abs(fx["cy"] - 300), fx["size"])
        tris = P.speed_lines(self.rect)
        self.assertTrue(all(-6 <= p[0] <= 806 and -6 <= p[1] <= 1006 for t in tris for p in t))


if __name__ == "__main__":
    unittest.main()


class HeadRoom(unittest.TestCase):
    def test_close_up_keeps_the_whole_head(self):
        # Mara's close-up: head centre 0.35, mouth 0.485 (hair top ~0.15) on a 1080x1350 render,
        # into a 704x760 strip slot
        heads = [{"x": 0.5, "y": 0.354, "mouthY": 0.485, "visible": True}, {"x": 2.9, "y": -0.1, "visible": False}]
        pts = P.head_focus(heads)
        u0, v0, u1, v1 = P.cover_crop(1080, 1350, 704, 760, pts)
        top = 1.0 - v1  # from the image top
        self.assertLess(top, 0.354 - 1.5 * (0.485 - 0.354))
        self.assertGreater(1.0 - v0, 0.485)  # the mouth (and chin) still in


class VectorLines(unittest.TestCase):
    def test_simplify_keeps_the_shape_with_fewer_points(self):
        line = [(x, 0.0) for x in range(50)] + [(49.0, y) for y in range(1, 30)]
        s = P.simplify(line, 0.5)
        self.assertEqual(s, [(0, 0.0), (49, 0.0), (49.0, 29)])

    def test_clip_cuts_at_the_box_and_drops_far_points(self):
        runs = P.clip_polyline([(-1e5, 5.0), (5.0, 5.0), (5.0, 1e6)], (0, 0, 10, 10))
        self.assertEqual(runs, [[(0.0, 5.0), (5.0, 5.0), (5.0, 10.0)]])
        self.assertEqual(P.clip_polyline([(20, 20), (30, 30)], (0, 0, 10, 10)), [])
        # leaving and coming back makes two runs
        self.assertEqual(len(P.clip_polyline([(1, 1), (20, 1), (20, 5), (1, 5)], (0, 0, 10, 10))), 2)

    def test_strokes_follow_the_panel_crop_and_scale(self):
        strokes = [{"pts": [[0, 0], [100, 100]], "w": 2.0, "group": "set"},
                   {"pts": [[0, 0], [10, 0]], "w": 2.0, "group": "set"}]
        # the crop keeps the right half of a 200 x 100 image; the panel is 300 x 300 at (50, 60)
        out = P.strokes_to_page([{"pts": [[100, 0], [200, 100]], "w": 2.0, "group": "set"}], 200, 100,
                                (0.5, 0.0, 1.0, 1.0), (50, 60, 300, 300))
        self.assertEqual(out[0]["pts"], [(50.0, 60.0), (350.0, 360.0)])
        self.assertAlmostEqual(out[0]["w"], 6.0)   # 100 image px -> 300 page px
        # a stroke in the cropped-away half is gone
        self.assertEqual(P.strokes_to_page(strokes[1:], 200, 100, (0.5, 0.0, 1.0, 1.0), (50, 60, 300, 300)), [])

    def test_svg_merges_strokes_by_kind_and_width_and_clips_each_panel(self):
        st = [{"pts": [(0, 0), (5, 5)], "w": 2.1, "group": "set"}, {"pts": [(1, 1), (6, 6)], "w": 1.9, "group": "set"},
              {"pts": [(2, 2), (7, 7)], "w": 4.0, "group": "characters-outline"}]
        body = P.lines_svg_body([{"index": 3, "rect": [0, 0, 10, 10], "strokes": st}])
        self.assertEqual(body.count("<path"), 2)
        self.assertIn('clip-path="url(#panel3)"', body)
        self.assertIn('id="panel3-characters-outline"', body)
