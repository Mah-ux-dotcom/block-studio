import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
try:
    import numpy as np
    import face_guide as FG
except ImportError:  # numpy ships with Blender, not with every system Python
    np = None


def drawing(cx=130, top=30, chin=230):
    """An egg outline with two eyes and a mouth, on a sheet with plenty of empty paper."""
    yy, xx = np.mgrid[0:400, 0:400].astype(np.float32)
    mid, tall = (top + chin) / 2, (chin - top) / 2
    ink = np.abs(np.hypot((xx - cx) / (tall * 0.65), (yy - mid) / tall) - 1) < 0.02
    for ex in (-28, 28):
        ink |= (np.abs(xx - cx - ex) < 14) & (np.abs(yy - mid) < 2)
    ink |= (np.abs(xx - cx) < 16) & (np.abs(yy - mid - 55) < 2)
    page = np.ones((400, 400, 4), dtype=np.float32)
    page[ink, :3] = 0
    return page


@unittest.skipIf(np is None, "numpy not installed")
class FaceGuideTest(unittest.TestCase):
    half = (0.08, 0.1, 0.12)

    def place(self, turn):
        ink = FG.read(drawing())
        at = FG.measure(ink)
        lines, fill, x0, y0 = FG.prepare(ink, at)
        g = FG.shell(lines, at, x0, y0, self.half, turn)
        a = np.radians(turn)
        x, d = g[..., 0] * np.cos(a) + g[..., 1] * np.sin(a), 2 + g[..., 0] * np.sin(a) - g[..., 1] * np.cos(a)
        screen = np.dstack([150 + x * 900, 150 - g[..., 2] * 900])
        return FG.warp(lines, fill, screen, d, 300, 300)

    def test_finds_the_face_anywhere_on_the_sheet(self):
        at = FG.measure(FG.read(drawing(cx=240, top=100, chin=300)))
        self.assertLess(abs(at["cx"] - 240), 4)
        self.assertLess(abs(at["top"] - 100), 6)
        self.assertLess(abs(at["chin"] - 300), 6)

    def test_front_view_keeps_the_drawing(self):
        cov, shape = self.place(0)
        rows = np.where(cov.max(axis=1) > 0.5)[0]
        self.assertLess(abs((rows[-1] - 150) - 0.12 * 900), 6)  # chin at the bottom of the head
        match = []
        for move in (-1, 0, 1):  # the centre line is found to within a pixel
            soft = FG.blur(np.roll(cov, move, 1), 1.5)[:, 1:]
            match.append(np.corrcoef(soft.ravel(), soft[:, ::-1].ravel())[0, 1])
        self.assertGreater(max(match), 0.97)
        self.assertGreater(shape[150, 150], 0.9)
        self.assertEqual(shape[5, 5], 0)

    def test_turning_narrows_the_face_and_keeps_both_edges(self):
        wide, turned = (np.ptp(np.where(self.place(t)[0].max(axis=0) > 0.5)[0]) for t in (0, 45))
        self.assertLess(turned, wide * 0.95)
        self.assertGreater(turned, wide * 0.5)

    def test_an_empty_sheet_is_refused(self):
        with self.assertRaises(ValueError):
            FG.measure(np.zeros((200, 200), dtype=np.float32))


if __name__ == "__main__":
    unittest.main()
