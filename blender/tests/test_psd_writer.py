"""Tests for blender/psd_writer.py (needs numpy; psd-tools optional for a full read-back)."""
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
try:
    import numpy as np
    import psd_writer as W
except ImportError:  # numpy missing
    np = None


@unittest.skipIf(np is None, "numpy not installed")
class PsdWriterTest(unittest.TestCase):
    def test_packbits_round_trip(self):
        rng = np.random.default_rng(1)
        rows = [b"", b"\x00", b"\x01\x02", b"\x05" * 300, bytes(rng.integers(0, 3, 999, dtype=np.uint8)),
                b"\x00\x00\x01\x01\x01" * 50 + bytes(range(200))]
        for row in rows:
            self.assertEqual(W.unpackbits(W.packbits(row), len(row)), row)
        self.assertLess(len(W.packbits(b"\xff" * 1000)), 20)

    def test_layers_crop_and_read_back(self):
        h, w = 40, 60
        base = np.full((h, w, 4), 255, np.uint8)
        ink = np.zeros((h, w, 4), np.uint8)
        ink[10:20, 5:30] = (0, 0, 0, 255)
        empty = np.zeros((h, w, 4), np.uint8)
        self.assertEqual(W.bbox(ink), (10, 5, 20, 30))
        self.assertIsNone(W.bbox(empty))
        path = os.path.join(tempfile.mkdtemp(), "t.psd")
        W.write_psd(path, w, h, [{"name": "Colour", "rgba": base}, {"name": "Lines", "rgba": ink, "blend": "mul "},
                                 {"name": "Lettering é", "rgba": empty, "hidden": True}], base)
        data = Path(path).read_bytes()
        self.assertEqual(data[:4], b"8BPS")
        try:
            from psd_tools import PSDImage
        except ImportError:
            return
        psd = PSDImage.open(path)
        self.assertEqual((psd.width, psd.height), (w, h))
        names = [layer.name for layer in psd]
        self.assertEqual(names, ["Colour", "Lines", "Lettering é"])
        self.assertEqual(psd[1].bbox, (5, 10, 30, 20))
        self.assertEqual(str(psd[1].blend_mode).split(".")[-1], "MULTIPLY")
        self.assertFalse(psd[2].visible)
        lines = np.asarray(psd[1].topil())
        self.assertEqual(lines.shape[:2], (10, 25))
        self.assertTrue((lines[:, :, 3] == 255).all())


if __name__ == "__main__":
    unittest.main()
