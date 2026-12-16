"""bpy-free tests for blender/anim_logic.py. Run: python -m unittest discover -s blender/tests"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import anim_logic as A  # noqa: E402

LINES = [{"speaker": "Mara", "text": "Did you see the new kid?", "start": 0.0, "end": 1.3},
         {"speaker": "Kai", "text": "Yeah, he sits next to me.", "start": 1.7, "end": 3.03},
         {"speaker": "Kai", "text": "Want to get coffee tomorrow?", "start": 3.43, "end": 4.87}]


class AnimLogicTest(unittest.TestCase):
    def test_look_follows_the_spec(self):
        mara = A.avatar_look({"skinTone": "light", "hair": {"length": "long", "color": "red"},
                              "clothing": ["blue jeans", "white t-shirt"]})
        self.assertEqual(mara["top"], A.COLORS["white"])
        self.assertEqual(mara["bottom"], A.COLORS["blue"])
        self.assertEqual(mara["sleeves"], "short")
        self.assertEqual(mara["hair"], A.HAIR["red"])
        self.assertEqual(mara["hair_length"], "long")
        dress = A.avatar_look({"clothing": ["red dress"]})
        self.assertTrue(dress["dress"])
        self.assertEqual(dress["bottom"], A.COLORS["red"])
        shorts = A.avatar_look({"clothing": ["shorts"]})
        self.assertEqual(shorts["legs"], "short")
        self.assertEqual(A.avatar_look({})["hair_length"], "short")

    def test_beats_cover_the_clip_without_gaps(self):
        beats = A.plan_beats(LINES, ["Mara", "Kai"], intro=3.0, outro=2.0)
        self.assertEqual(beats[0]["shot"], "establishing")
        self.assertEqual(beats[-1]["shot"], "wide")
        for a, b in zip(beats, beats[1:]):
            self.assertAlmostEqual(a["end"], b["start"], places=6)
            self.assertGreater(b["end"], b["start"])
        self.assertEqual([b["subject"] for b in beats[1:-1]], [0, 1, 1])
        self.assertEqual(beats[3]["shot"], "two_shot")  # every third line
        self.assertAlmostEqual(A.duration(beats), 3.0 + 4.87 + 0.4 + 2.0, places=6)

    def test_mouths_move_only_while_the_line_is_spoken(self):
        beats = A.plan_beats(LINES, ["Mara", "Kai"], intro=3.0, outro=2.0)
        self.assertTrue(A.talking(beats, 0, 3.5))
        self.assertFalse(A.talking(beats, 1, 3.5))
        self.assertFalse(A.talking(beats, 0, 4.5))   # the pause after Mara's line
        self.assertTrue(A.talking(beats, 1, 5.0))
        self.assertFalse(A.talking(beats, 0, 1.0))   # nobody talks during the walk-in
        for t in (0.0, 0.3, 1.7, 2.9):
            self.assertTrue(0.0 <= A.mouth_open(t, 3) <= 1.0)

    def test_blinks_are_short_and_periodic(self):
        closed = sum(A.blink(i / 100, 1) for i in range(1000))  # 10 seconds
        self.assertGreater(closed, 10)
        self.assertLess(closed, 60)

    def test_unknown_speaker_is_not_attributed(self):
        beats = A.plan_beats([{"speaker": "Narrator", "text": "Later.", "start": 0, "end": 1}], ["Mara"])
        self.assertIsNone(beats[1]["speaker"])

    def test_rig_is_about_five_studs_tall(self):
        top = A.JOINTS["Head"][2] + A.PARTS["Head"][2][2] + A.PARTS["Head"][0][2] / 2
        self.assertGreater(top, 4.8)
        self.assertLess(top, 6.0)
        for bone, (_, parent, _) in A.PARTS.items():
            self.assertIn(bone, A.JOINTS)
            if parent:
                self.assertIn(parent, A.PARTS)


if __name__ == "__main__":
    unittest.main()
