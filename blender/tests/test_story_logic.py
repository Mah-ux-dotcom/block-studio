import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import story_logic as G  # noqa: E402


def line(**k):
    return {"text": "x", "who": ["Leo"], "place": "town", "time": "day", "action": "stand", "mood": "look", **k}


def story(*lines):
    return G.clean({"cast": [{"name": "Leo"}, {"name": "Mia"}], "pet": {"name": "Rex"}, "lines": list(lines)})


def cues(*lengths, gap=0.35):
    t, out = 0.0, []
    for d in lengths:
        out.append({"start": t, "end": t + d})
        t += d + gap
    return out


class StoryLogic(unittest.TestCase):
    def test_clean_replaces_unknown_values(self):
        s = story(line(place="moon", time="noonish", action="teleport", mood="odd", prop="sword", who=["Leo", "Nobody", "Leo"]))
        x = s["lines"][0]
        self.assertEqual((x["place"], x["time"], x["action"], x["mood"], x["prop"], x["who"]), ("town", "day", "stand", "look", None, ["Leo"]))

    def test_nobody_in_shot_shows_the_place(self):
        self.assertEqual(story(line(who=[], action="run"))["lines"][0]["action"], "place")
        self.assertEqual(story(line(who=[], action="run", pet=True))["lines"][0]["action"], "run")

    def test_empty_story_is_refused(self):
        with self.assertRaises(ValueError):
            G.clean({"lines": []})

    def test_shots_cover_the_voice_without_gaps(self):
        s = story(line(), line(action="run"), line(place="woods", action="cry"), line(who=[]))
        c = cues(2.0, 8.0, 3.0, 5.0)
        shots = G.plan_shots(s["lines"], c)
        self.assertEqual(shots[0]["start"], 0)
        self.assertAlmostEqual(shots[-1]["end"], c[-1]["end"] + G.TAIL)
        for a, b in zip(shots, shots[1:]):
            self.assertAlmostEqual(a["end"], b["start"])
        self.assertEqual([x["line"] for x in shots], [0, 1, 1, 1, 2, 3, 3])
        # every line is on screen when its first word is heard
        for i, q in enumerate(c):
            first = next(x for x in shots if x["line"] == i)
            self.assertLessEqual(first["start"], q["start"] + 1e-6)

    def test_new_place_opens_wide_and_framing_changes(self):
        s = story(line(), line(action="cry"), line(place="woods", action="walk"), line(place="woods", action="walk"), line(place="woods", action="walk"))
        f = [x["framing"] for x in G.plan_shots(s["lines"], cues(2, 2, 2, 2, 2))]
        self.assertEqual(f[2], "wide")
        self.assertTrue(all(a != b for a, b in zip(f, f[1:])))

    def test_frames_are_covered_once(self):
        s = story(*[line() for _ in range(9)])
        for fps in (12, 24, 30):
            r = G.frame_ranges(G.plan_shots(s["lines"], cues(*[0.3, 4.1, 0.2, 2.77, 1.01, 9.3, 0.5, 0.05, 3.3])), fps)
            self.assertEqual(r[0][0], 0)
            for a, b in zip(r, r[1:]):
                self.assertEqual(a[1], b[0])
            self.assertTrue(all(b > a for a, b in r))

    def test_line_and_cue_counts_must_match(self):
        with self.assertRaises(ValueError):
            G.plan_shots(story(line())["lines"], cues(1, 2))

    def test_every_action_has_framings(self):
        self.assertEqual(set(G.SUITS), set(G.ACTIONS))
        self.assertTrue(all(f in G.FRAMINGS for v in G.SUITS.values() for f in v))

    def test_music_follows_the_mood(self):
        s = story(line(mood="cry"), line(time="storm"), line(mood="grin"))["lines"]
        self.assertEqual([G.tone(x) for x in s], ["sad", "tense", "warm"])

    def test_changed_versions_join_the_cast(self):
        s = story(line(who=["Leo:zombie", "Mia", "Leo:dragon"], behind=["Mia:zombie", "Mia"], action="zombie"), line(framing="feet"), line(framing="nonsense"))
        self.assertEqual(s["lines"][0]["who"], ["Leo:zombie", "Mia"])
        self.assertEqual(s["lines"][0]["behind"], ["Mia:zombie"])
        self.assertEqual({c["name"]: c.get("variant") for c in s["cast"]}, {"Leo": None, "Mia": None, "Leo:zombie": "zombie", "Mia:zombie": "zombie"})
        self.assertEqual([x["framing"] for x in s["lines"]], [None, "feet", None])
        self.assertEqual(G.plan_shots(s["lines"], cues(1, 1, 1))[1]["framing"], "feet")


    def test_a_chase_is_cut_faster(self):
        s = story(line(action="run"), line(action="walk"))
        shots = G.plan_shots(s["lines"], cues(2.5, 2.5))
        self.assertEqual([x["line"] for x in shots], [0, 0, 1])

    def test_vocabulary_matches_the_app(self):
        """Every place, action and prop the page offers must be known here, or it would silently become something else."""
        import re
        text = (Path(__file__).resolve().parents[2] / "src/lib/story/storyPlan.ts").read_text(encoding="utf8")
        for name, known in (("PLACES", G.PLACES), ("TIMES", G.TIMES), ("ACTIONS", G.ACTIONS), ("MOODS", G.MOODS), ("PROPS", G.PROPS)):
            body = re.search(r"export const " + name + r" = \{(.*?)\} as const", text).group(1)
            self.assertEqual(set(re.findall(r"(\w+): \"", body)), set(known), name)


class Pace(unittest.TestCase):
    def test_fast_stories_change_the_picture_sooner_and_the_town_flight_stays_whole(self):
        base = {"text": "x", "who": ["A"], "action": "stand", "place": "park"}
        story = G.clean({"cast": [{"name": "A"}], "pace": "fast", "lines": [{"text": "In this town", "place": "skyview"}, base, base]})
        cues = [{"start": 0.3, "end": 3.4}, {"start": 3.7, "end": 6.7}, {"start": 7.0, "end": 8.0}]
        calm, fast = (G.plan_shots(story["lines"], cues, max_shot=G.PACES[p]) for p in ("calm", "fast"))
        self.assertEqual(story["pace"], "fast")
        self.assertGreater(len(fast), len(calm))
        self.assertEqual([s["line"] for s in fast].count(0), 1)
        self.assertEqual(G.clean({"cast": [], "lines": [{"text": "x"}]})["pace"], "calm")

    def test_bystanders_only_where_people_would_be(self):
        def around(**k):
            return G.bystanders(G.clean({"cast": [{"name": "A"}], "lines": [{"text": "x", "who": ["A"], **k}]})["lines"][0])
        self.assertEqual([around(place=p) for p in ("town", "hallway", "bedroom", "belfry", "woods")], ["usual", "usual", "none", "none", "none"])
        self.assertEqual([around(place="town", time=t) for t in ("night", "snow", "eerie")], ["few", "few", "none"])
        self.assertEqual(around(place="classroom", time="night"), "none")
        self.assertEqual([around(place="town", crowd=c) for c in ("none", True, "notice", "people")], ["none", "none", "usual", "usual"])


if __name__ == "__main__":
    unittest.main()
