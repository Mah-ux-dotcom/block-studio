"""Unit tests for the bpy-free asset scanner. Run: python -m unittest discover -s blender/tests"""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import character_engine as ce  # noqa: E402


class AssetScanTest(unittest.TestCase):
    def test_groups_assets_by_category_and_ignores_noise(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "data"
            files = [
                "hair/long01/long01.mhclo",
                "hair/long01/long01.mhmat",
                "hair/short02/short02.mhclo",
                "eyebrows/eyebrow001/eyebrow001.mhclo",
                "targets/armslegs/l-leg-scale-vert-incr.target.gz",
                "rigs/default.mhskel",
                "rigs/game_engine.json",
                "clothes/jacket/notes.json",
                "clothes/jacket/readme.txt",
                "unrelated/thing.mhclo",
            ]
            for rel in files:
                p = root / rel
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text("x")
            result = ce.scan_asset_roots([str(root), str(root), str(Path(tmp) / "missing")])
            cats = result["categories"]
            self.assertEqual(len(result["roots"]), 1)
            self.assertEqual(sorted({i["name"] for i in cats["hair"]}), ["long01", "short02"])
            self.assertEqual([i["name"] for i in cats["eyebrows"]], ["eyebrow001"])
            self.assertEqual([i["name"] for i in cats["targets"]], ["l-leg-scale-vert-incr"])
            self.assertEqual(sorted(i["name"] for i in cats["rigs"]), ["default", "game_engine"])
            self.assertNotIn("clothes", cats)
            self.assertNotIn("unrelated", cats)

    def test_probe_without_bpy_reports_failure_not_success(self):
        result = ce.probe_mpfb()
        self.assertFalse(result["ok"])
        self.assertEqual(result["stage"], "blender_import")


if __name__ == "__main__":
    unittest.main()
