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

    def test_two_shots_never_repeat(self):
        lines = [{"speaker": s, "text": "x", "start": i * 2.0, "end": i * 2.0 + 1.5}
                 for i, s in enumerate(["Narrator", "Narrator", "Mara", "Kai", "Narrator", "Mara", "Kai", "Narrator"])]
        shots = [b["shot"] for b in A.plan_beats(lines, ["Kai", "Mara"], intro=0.3)]
        self.assertFalse(any(a == b == "two_shot" for a, b in zip(shots, shots[1:])))
        self.assertGreaterEqual(shots.count("two_shot"), 2)

    def test_mood_matches_whole_words(self):
        self.assertEqual(A.mood("Reds rule the school."), A.mood("Reds rule the town."))
        self.assertGreater(A.mood("That is cool.")[0], 0.5)

    def test_opening_voice_over_plays_over_the_walk_in(self):
        lines = [{"speaker": "Narrator", "text": "In this world, color is rank.", "start": 0.0, "end": 4.0},
                 {"speaker": "Narrator", "text": "Grey serves.", "start": 4.4, "end": 6.0}]
        beats = A.plan_beats(lines, ["Mara", "Kai"], intro=0.3)
        self.assertEqual([b["shot"] for b in beats], ["establishing", "close", "wide"])
        self.assertTrue(all(b["speaker"] is None for b in beats))
        self.assertEqual(beats[0]["start"], 0.0)  # one unbroken opening shot
        self.assertAlmostEqual(A.walk_in_end(lines, 0.3), 4.3)
        self.assertEqual(A.walk_in_end(LINES, 3.0), 3.0)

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


class PacingAndMoodTest(unittest.TestCase):
    def test_long_lines_are_cut_into_short_shots(self):
        lines = [{"speaker": "Mara", "text": "This is a very long line that goes on and on for a while.", "start": 0.0, "end": 7.5}]
        beats = A.plan_beats(lines, ["Mara", "Kai"], max_shot=2.6)
        middle = beats[1:-1]
        self.assertGreaterEqual(len(middle), 3)
        self.assertTrue(all(b["end"] - b["start"] <= 2.6 * 1.3 for b in middle))
        # speaker close-up, then the listener's reaction
        self.assertEqual((middle[0]["shot"], middle[0]["subject"]), ("close", 0))
        self.assertEqual((middle[1]["shot"], middle[1]["subject"]), ("close", 1))
        # the voice still belongs to the speaker in every piece, and the pieces are contiguous
        self.assertTrue(all(b["speaker"] == 0 for b in middle))
        for a, b in zip(middle, middle[1:]):
            self.assertAlmostEqual(a["end"], b["start"])

    def test_short_lines_and_single_cast_are_not_split(self):
        self.assertEqual(len(A.plan_beats(LINES, ["Mara", "Kai"], max_shot=2.6)), len(A.plan_beats(LINES, ["Mara", "Kai"])))
        long = [{"speaker": "Mara", "text": "x", "start": 0.0, "end": 9.0}]
        self.assertEqual(len(A.plan_beats(long, ["Mara"], max_shot=2.6)), 3)

    def test_mood_from_words(self):
        self.assertGreater(A.mood("Yeah, that's awesome!")[0], 0.5)
        self.assertLess(A.mood("I'm sorry, I miss her.")[0], 0)
        self.assertGreater(A.mood("Did you see the new kid?")[1], 0.5)
        self.assertEqual(A.mood(""), (0.15, 0.0))

    def test_expression_eases_in_and_listeners_mirror_softly(self):
        beats = [{"start": 0.0, "end": 2.0, "text": "Awesome!", "speaker": 0, "shot": "close", "subject": 0}]
        s0, _ = A.expression(beats, 0, 0.0)
        s_speaker, _ = A.expression(beats, 0, 1.0)
        s_listener, _ = A.expression(beats, 1, 1.0)
        self.assertAlmostEqual(s0, 0.15)
        self.assertAlmostEqual(s_speaker, 0.85)
        self.assertLess(s_listener, s_speaker)
        self.assertEqual(A.expression(beats, 0, 5.0), (0.15, 0.0))
