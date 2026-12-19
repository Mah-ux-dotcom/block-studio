"""bpy-free tests for blender/build_logic.py. Run: python -m unittest discover -s blender/tests"""
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import build_logic as BL  # noqa: E402


class BuildLogicTest(unittest.TestCase):
    def test_age_mapping_matches_makehuman_anchor_points(self):
        self.assertAlmostEqual(BL.age_years_to_macro(1), 0.0)
        self.assertAlmostEqual(BL.age_years_to_macro(11), 0.1875)
        self.assertAlmostEqual(BL.age_years_to_macro(25), 0.5)
        self.assertAlmostEqual(BL.age_years_to_macro(90), 1.0)
        self.assertEqual(BL.age_years_to_macro("bad"), 0.5)

    def test_gender_and_race(self):
        # Verified by rendering with MPFB2: gender 0.0 is female, 1.0 is male.
        self.assertEqual(BL.gender_to_macro("female"), 0.0)
        self.assertEqual(BL.gender_to_macro("male"), 1.0)
        for mix in BL.RACE_MIX.values():
            self.assertAlmostEqual(sum(mix), 1.0)
        self.assertAlmostEqual(sum(BL.race_mix("unspecified")), 1.0)

    def test_proportion_targets(self):
        self.assertEqual(BL.proportion_target_files({"shoulderWidth": 0.5}), [])
        files = BL.proportion_target_files({"shoulderWidth": 0.8, "legLength": 0.3})
        self.assertIn(("torso/measure-shoulder-dist-incr.target.gz", 0.6), files)
        self.assertIn(("legs/l-upperleg-scale-vert-decr.target.gz", 0.4), files)

    @unittest.skipUnless(os.environ.get("MPFB_TARGETS_DIR"), "set MPFB_TARGETS_DIR to MPFB2's data/targets to check paths")
    def test_every_proportion_target_exists_in_mpfb(self):
        root = Path(os.environ["MPFB_TARGETS_DIR"])
        for patterns in BL.PROPORTION_TARGETS.values():
            for pattern in patterns:
                for d in ("incr", "decr"):
                    self.assertTrue((root / pattern.format(d=d)).exists(), pattern.format(d=d))

    def test_asset_picking(self):
        hair = ["afro01", "bob02", "long01", "ponytail01", "short02"]
        self.assertEqual(BL.pick_asset(hair, BL.hair_keywords({"length": "long"})), ("long01", True))
        self.assertEqual(BL.pick_asset(hair, BL.hair_keywords({"length": "medium"}))[0], "bob02")
        self.assertEqual(BL.pick_asset(hair, ["mohawk"]), ("afro01", False))
        shorts = ["short01", "short02", "short03", "short04", "long01"]
        self.assertEqual(BL.pick_asset(shorts, BL.hair_keywords({"length": "short", "look": "fringe"}))[0], "short03")
        self.assertEqual(BL.pick_asset(shorts, BL.hair_keywords({"length": "short", "look": "slicked"}))[0], "short04")
        self.assertEqual(BL.pick_asset(shorts, BL.hair_keywords({"length": "short"}))[0], "short01")
        self.assertEqual(BL.pick_asset(shorts, BL.hair_keywords({"length": "short", "look": "strands"}))[0], "short04")

    def test_hair_volume_grows_toward_the_crown(self):
        v = BL.hair_volume_offsets([0.0, 0.3, 0.7, 1.0], "strands")
        self.assertEqual(v[0], 0.0)
        self.assertEqual(v[1], 0.0)
        self.assertLess(v[2], v[3])
        self.assertAlmostEqual(v[3], BL.HAIR_VOLUME["strands"])
        self.assertEqual(BL.pick_asset([], ["x"]), (None, False))
        clothes = ["female_casualsuit01", "male_casualsuit02", "male_worksuit01"]
        self.assertEqual(BL.pick_asset(clothes, ["suit"], "male")[0], "male_casualsuit02")
        self.assertEqual(BL.pick_asset(clothes, ["suit"], "female")[0], "female_casualsuit01")
        self.assertEqual(BL.pick_asset(["low-poly", "high-poly"], [], preferred=["low-poly"]), ("low-poly", True))

    def test_colours_and_skin_keywords(self):
        self.assertEqual(BL.garment_color("red jacket"), BL.CLOTH_COLORS_SRGB["red"])
        self.assertIsNone(BL.garment_color("jacket"))
        self.assertEqual(BL.garment_keywords("black jacket"), ["jacket", "coat"])
        self.assertEqual(BL.skin_keywords({"age": 30, "race": "African", "gender": "male"}), ["young", "african", "_male"])
        r, g, b, a = BL.linear_rgba((1.0, 0.5, 0.0))
        self.assertAlmostEqual(r, 1.0)
        self.assertAlmostEqual(g, 0.214, places=3)

    def test_fallback_outfit_plan(self):
        plan = BL.outfit_plan(["black jacket", "blue trousers"])
        self.assertEqual(plan["top"], BL.CLOTH_COLORS_SRGB["black"])
        self.assertEqual(plan["bottom"], BL.CLOTH_COLORS_SRGB["blue"])
        self.assertEqual((plan["sleeves"], plan["legs"], plan["dress"]), ("long", "long", None))
        self.assertEqual(BL.bone_region("lowerarm01.L", plan), "top")
        self.assertEqual(BL.bone_region("spine05", plan), "bottom")
        self.assertEqual(BL.bone_region("toe1-1.R", plan), "shoes")
        self.assertIsNone(BL.bone_region("neck01", plan))
        tee = BL.outfit_plan(["white t-shirt", "shorts"])
        self.assertEqual(tee["sleeves"], "short")
        self.assertEqual(tee["legs"], "short")
        self.assertIsNone(BL.bone_region("lowerarm01.L", tee))
        self.assertIsNone(BL.bone_region("lowerleg02.R", tee))
        top_only = BL.outfit_plan(["red hoodie"])
        self.assertEqual(top_only["bottom"], BL.DEFAULT_BOTTOM_SRGB)
        dress = BL.outfit_plan(["red dress"])
        self.assertEqual(dress["dress"], BL.CLOTH_COLORS_SRGB["red"])
        self.assertIsNone(dress["bottom"])
        self.assertEqual(BL.outfit_plan(["green scarf"])["unsupported"], ["green scarf"])
        self.assertGreater(BL.hair_keep_from("short"), BL.hair_keep_from("medium"))
        self.assertGreater(BL.hair_keep_from("medium"), BL.hair_keep_from("long"))

    def test_strand_hair_and_eye_settings(self):
        short = BL.strand_params({"length": "short"}, "standard")
        long_ = BL.strand_params({"length": "long", "style": "curly"}, "draft")
        self.assertLess(short["length"][1], long_["length"][0])
        self.assertGreater(long_["points"], short["points"])
        self.assertGreater(long_["curl"], 0)
        self.assertLess(long_["count"], BL.HAIR_STRANDS["long"]["count"])  # draft uses fewer strands
        self.assertEqual(BL.hair_melanin("black"), (1.0, 0.0))
        self.assertIsNone(BL.hair_melanin("blue"))  # dyed colours use a direct colour instead
        self.assertEqual(BL.eye_color({"description": "a boy with green eyes"}), BL.EYE_COLORS_SRGB["green"])
        self.assertEqual(BL.eye_color({}), BL.EYE_COLORS_SRGB["brown"])



class FaceDesign(unittest.TestCase):
    def test_traits_pick_face_targets(self):
        t = dict(BL.face_targets({"face": {"jaw": "square", "eyes": "narrow", "nose": "hooked"}}))
        self.assertIn("head/head-square.target.gz", t)
        self.assertIn("eyes/l-eye-height2-decr.target.gz", t)
        self.assertIn("eyes/r-eye-height2-decr.target.gz", t)
        self.assertIn("nose/nose-hump-incr.target.gz", t)

    def test_a_named_jaw_replaces_the_default_v_jaw(self):
        plain = [r for r, _ in BL.sculpt_targets({"sculpt": "manhwa"})]
        square = [r for r, _ in BL.sculpt_targets({"sculpt": "manhwa", "face": {"jaw": "square"}})]
        self.assertIn("chin/chin-triangle.target.gz", plain)
        self.assertNotIn("chin/chin-triangle.target.gz", square)
        self.assertIn("legs/l-upperleg-scale-vert-incr.target.gz", square)  # the figure stays

    def test_every_character_gets_its_own_small_variety(self):
        a, b = BL.face_targets({"id": "jake"}), BL.face_targets({"id": "giant"})
        self.assertTrue(a and b)
        self.assertNotEqual(a, b)
        self.assertEqual(a, BL.face_targets({"id": "jake"}))  # stable for the same character
        self.assertEqual(BL.face_targets({"id": "jake", "faceVariety": 0}), [])
        self.assertTrue(all(w <= 0.35 for _, w in a))

    def test_merge_loads_a_target_once(self):
        m = BL.merge_targets([("a", 0.6), ("b", 0.2), ("a", 0.7)])
        self.assertEqual(m, [("a", 1.0), ("b", 0.2)])


if __name__ == "__main__":
    unittest.main()


class ComicSculptAndStrandsTest(unittest.TestCase):
    def test_sculpt_only_for_comic_styles(self):
        self.assertEqual(BL.sculpt_targets({}), [])
        self.assertEqual(BL.sculpt_targets({"sculpt": "none"}), [])
        male = BL.sculpt_targets({"sculpt": "manhwa"})
        self.assertTrue(male)
        self.assertTrue(all(rel.endswith(".target.gz") and 0 < w <= 1 for rel, w in male))
        self.assertTrue(any("chin" in rel for rel, _ in male))

    def test_sculpt_strength_scales_and_zero_disables(self):
        full = dict(BL.sculpt_targets({"sculpt": "manga"}))
        half = dict(BL.sculpt_targets({"sculpt": "manga", "sculptStrength": 0.5}))
        for rel, w in half.items():
            self.assertLessEqual(w, full[rel])
        self.assertEqual(BL.sculpt_targets({"sculpt": "manga", "sculptStrength": 0}), [])

    def test_female_sculpt_differs(self):
        self.assertNotEqual(BL.sculpt_targets({"sculpt": "manhwa", "gender": "female"}),
                            BL.sculpt_targets({"sculpt": "manhwa", "gender": "male"}))

    def test_strands_are_dense_and_clumped_into_locks(self):
        for length in ("short", "medium", "long"):
            p = BL.strand_params({"length": length}, "standard")
            self.assertGreaterEqual(p["count"], 20000)
            self.assertGreater(p["locks"], 50)
            self.assertTrue(0 < p["clump"] <= 1)
        self.assertLess(BL.strand_params({"length": "long"}, "draft")["count"],
                        BL.strand_params({"length": "long"}, "standard")["count"])


class ComicRedHair(unittest.TestCase):
    def test_red_and_ginger_hair_are_clear_direct_colours(self):
        for name in ("red", "ginger"):
            self.assertIsNone(BL.hair_melanin(name))          # not the auburn melanin model
            r, g, b = BL.HAIR_COLORS_SRGB[name]
            self.assertGreater(r, 0.55)
            self.assertGreater(r - max(g, b), 0.4)
        # comic red is a deep crimson, not neon orange-red: green and blue sit close together
        r, g, b = BL.HAIR_COLORS_SRGB["red"]
        self.assertLess(abs(g - b), 0.05)
        self.assertIsNotNone(BL.hair_melanin("brown"))         # natural colours keep melanin
