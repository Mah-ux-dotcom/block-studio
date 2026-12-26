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

    def test_balloon_never_covers_a_face(self):
        rect = (48, 0, 704, 680)
        for text in ("Hi.", "You kept me waiting.", "I told you a hundred times that we should not have come back here tonight."):
            for at in (200, 400, 600):
                head, mouth = (at, 130), (at, 230)
                box = P.face_box(head, mouth)
                b = P.balloon(rect, text, mouth, head, font_px=30, max_chars=20, faces=[box])
                self.assertEqual(P.covered(b["cx"], b["cy"], b["rx"], b["ry"], [box]), 0, (text, at))
                self.assertGreaterEqual(b["cx"] - b["rx"], rect[0])
                self.assertLessEqual(b["cy"] + b["ry"], rect[1] + rect[3])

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


if __name__ == "__main__":
    unittest.main()
