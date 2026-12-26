"""Shot planning for story videos (no bpy; unit-tested).

A story is a list of lines, each with a place, a time, who is in it, what they do and how they feel.
This turns lines plus their voice timing into camera shots, and picks the framing of each shot.
"""
from __future__ import annotations

PLACES = ("skyview", "town", "home", "woods", "bedroom", "living_room", "kitchen", "classroom", "hallway", "park", "shop", "cafe", "office", "rooftop", "tower", "belfry", "wall", "portraits", "lab", "ward", "radio", "temple", "heavens", "bakery", "cellar", "ashes")
INDOOR = ("bakery", "cellar", "portraits", "lab", "ward", "radio", "bedroom", "living_room", "kitchen", "classroom", "hallway", "shop", "cafe", "office")
TIMES = ("day", "sunset", "night", "storm", "snow", "fog", "eerie", "red", "ash")
ACTIONS = ("place", "stand", "talk", "walk", "run", "wave", "cheer", "laugh", "sad", "cry", "scared", "angry", "point", "look_up", "hug", "sleep", "jump", "kneel", "hold", "zombie", "ring", "cut", "eat", "push", "give", "sit", "tie", "fall", "throw", "catch")
MOODS = ("smile", "grin", "look", "laugh", "sleep", "peace", "sad", "worried", "cry", "shock", "angry", "zombie")
PROPS = ("ball", "gift", "letter", "phone", "book", "cake", "key", "photo", "spoon", "scissors", "jaw", "fingers", "test0", "test100", "test91", "testF", "testFF", "note", "contract", "lunchbox", "syringe", "cup", "vials", "walkie", "sample", "chair", "board", "raincloud", "light", "halo", "apron", "bread", "plate", "hammer", "wrench", "saw", "shovel", "axe", "torch", "lantern", "magnifier", "camera", "umbrella", "alarm", "handbell", "pencil", "broom", "guitar")
FRAMINGS = ("close", "medium", "wide", "low", "side", "feet", "item")
VARIANTS = ("zombie", "muddy", "headphones", "suit", "grey", "bitten", "hat", "bare", "god", "apron")
EFFECTS = ("souls", "return", "few", "burst", "embers", "fire", "halos", "three", "sunball", "caught", "crack", "dim")
CROWDS = ("people", "kneel", "rise", "notice", "none")  # "Leo:zombie" is Leo, turned

# Who else is around? People have a reason to be in public places; homes, lonely places and monster scenes stay empty.
PUBLIC = {"town": "usual", "home": "usual", "park": "usual", "tower": "usual", "hallway": "usual", "classroom": "usual", "cafe": "usual", "shop": "usual", "office": "usual", "bakery": "usual"}
SQUARES = ("town", "park", "tower")  # where a crowd has room to come together
CLOSED = ("classroom", "hallway", "office", "bakery", "tower", "park")  # nobody there at night or in a storm


def bystanders(line):
    """"none", "few" or "usual": how many people go about their day behind this line."""
    kind = PUBLIC.get(line["place"], "none")
    if line["crowd"] in (True, "none", "kneel", "rise") or line["behind"] or line["fx"] or line["memory"] and line["place"] in CLOSED:
        return "none"
    if line["action"] in ("zombie", "fall") or line["mood"] == "zombie" or line["time"] in ("eerie", "red", "ash", "fog"):
        return "none"
    if line["time"] in ("night", "storm"):
        return "none" if line["place"] in CLOSED else "few"
    return "few" if line["time"] == "snow" else kind


PACES = {"calm": 3.4, "fast": 1.9}  # seconds before a line gets another picture
MAX_SHOT = PACES["calm"]  # a longer line is cut into two framings, so the picture changes every few seconds
TAIL = 2.6      # picture after the last word

# framings that suit an action, best first; the planner avoids repeating the previous one
SUITS = {
    "talk": ("medium", "close", "side"), "walk": ("medium", "low", "wide"), "run": ("low", "medium", "wide"),
    "cry": ("close", "medium"), "sad": ("close", "medium", "wide"), "scared": ("close", "low", "medium"),
    "angry": ("close", "low", "medium"), "laugh": ("medium", "close"), "sleep": ("medium", "close"),
    "cheer": ("low", "medium", "wide"), "jump": ("low", "wide"), "look_up": ("low", "medium"),
    "hug": ("medium", "side"), "wave": ("medium", "low"), "hold": ("medium", "close"), "kneel": ("medium", "wide"),
    "zombie": ("low", "medium", "close"), "ring": ("medium", "low"), "cut": ("medium", "close"), "eat": ("medium", "close"), "push": ("medium", "side"), "give": ("medium",), "sit": ("medium", "close"), "tie": ("medium",), "fall": ("medium",), "throw": ("low", "medium"), "catch": ("medium",),
    "point": ("medium", "low"), "stand": ("medium", "close", "low"), "place": ("wide", "medium"),
}

# wings show the rank of an angel or god: {rank: (size, own light, design, three colours, gem)}. Each rank has a
# different kind of wing, not a recoloured one.
RANKS = {
    1: (1.15, 0.0, "cloud", ((0.97, 0.95, 0.93), (0.98, 0.84, 0.80), (0.74, 0.62, 0.72)), (1, 1, 1)),
    2: (1.32, 0.15, "butterfly", ((0.10, 0.55, 0.62), (0.98, 0.45, 0.55), (1.0, 0.85, 0.45)), (1, 1, 1)),
    3: (1.12, 0.25, "moon", ((0.78, 0.74, 0.98), (0.55, 0.45, 0.90), (0.95, 0.94, 1.0)), (1.0, 0.92, 0.55)),
    4: (1.05, 0.35, "ice", ((0.16, 0.42, 0.90), (0.36, 0.76, 1.0), (0.86, 0.98, 1.0)), (0.55, 0.92, 1.0)),
    5: (1.10, 0.10, "sword", ((0.80, 0.84, 0.90), (1.0, 0.98, 0.94), (0.42, 0.08, 0.10)), (0.95, 0.10, 0.16)),
    6: (1.42, 0.45, "star", ((0.42, 0.62, 1.0), (1.0, 0.97, 0.88), (1.0, 0.80, 0.30)), (1.0, 0.88, 0.45)),
}
TYRANT = (1.0, 0.55, "dragon", ((0.62, 0.04, 0.03), (1.0, 0.30, 0.04), (1.0, 0.76, 0.20)), (1.0, 0.6, 0.2))  # rank 6 of a cruel god


def wing_places(rank):
    """[(side, tilt, size)] of every wing: as many as the rank; an odd one stands alone on the left,
    or over the head at rank 3."""
    upper, middle, lower = [(s, 20, 1.05) for s in (1, -1)], [(s, -16, 1.0) for s in (1, -1)], [(s, -58, 0.92) for s in (1, -1)]
    if rank < 4:  # no crowding: they stand up
        middle, upper = [(s, 0, k) for s, _, k in middle], [(s, 24, 1.0) for s in (1, -1)]
    return {0: [], 1: middle[:1], 2: middle, 3: middle + [(1, 88, 0.95)], 4: upper + lower, 5: upper + lower + middle[:1], 6: upper + middle + lower}[max(0, min(6, rank))]


def quoted(text):
    """Is this line (or part of it) somebody's spoken words?"""
    return any(q in text for q in "“”\"")


def clean(story):
    """Validated copy of a story; unknown values fall back to safe ones instead of failing the render."""
    cast = [dict(c) for c in story.get("cast", [])][:12]
    known = {c["name"]: c for c in cast}
    names = set(known)
    for raw in story.get("lines", []):  # changed versions of a character are extra members of the cast
        for n in [*(raw.get("who") or []), *(raw.get("behind") or []), *([raw["host"]] if raw.get("host") else [])]:
            base, _, variant = str(n).rpartition(":")
            if n not in names and base in known and variant in VARIANTS:
                cast.append({**known[base], "name": n, "variant": variant})
                names.add(n)
    lines = []
    for raw in story.get("lines", []):
        who = [n for n in dict.fromkeys(raw.get("who") or []) if n in names][:3]
        action = raw.get("action") if raw.get("action") in ACTIONS else "stand"
        pet = bool(raw.get("pet")) and bool(story.get("pet"))
        if not who and not pet:
            action = "place"
        lines.append({
            "text": str(raw.get("text", "")), "who": who, "action": action, "pet": pet,
            "place": raw.get("place") if raw.get("place") in PLACES else "town",
            "time": raw.get("time") if raw.get("time") in TIMES else "day",
            "mood": raw.get("mood") if raw.get("mood") in MOODS else "look",
            "prop": raw.get("prop") if raw.get("prop") in PROPS else None,
            "glow": bool(raw.get("glow")), "memory": bool(raw.get("memory")),
            "behind": [n for n in raw.get("behind") or [] if n in names and n not in who][:3], "crowd": raw["crowd"] if raw.get("crowd") in CROWDS else bool(raw.get("crowd")), "fx": [x for x in raw.get("fx") or [] if x in EFFECTS], "drive": bool(raw.get("drive")), "drop": bool(raw.get("drop")),
            "say": raw.get("say") if raw.get("say") in names or raw.get("say") == "none" else None, "host": raw.get("host") if raw.get("host") in names and raw.get("host") not in who else None,
            "framing": raw.get("framing") if raw.get("framing") in FRAMINGS else None, "view": int(raw.get("view") or 0), "sound": str(raw.get("sound") or ""),
        })
    if not lines:
        raise ValueError("The story has no lines.")
    return {"cast": cast, "pet": story.get("pet") or None, "lines": lines, "pace": story.get("pace") if story.get("pace") in PACES else "calm", "narrator": story.get("narrator") or ("Me" if "Me" in known else None)}


def plan_shots(lines, cues, tail=TAIL, max_shot=MAX_SHOT):
    """[{line, start, end, framing, side, part}] covering 0 .. last word + tail without gaps.
    cues: one {start, end} per line in seconds of the voice track."""
    if len(lines) != len(cues):
        raise ValueError(f"{len(lines)} lines but {len(cues)} voice timings")
    shots, previous = [], None
    for i, line in enumerate(lines):
        start = 0.0 if i == 0 else max(shots[-1]["start"] + 0.2, cues[i]["start"] - 0.06)
        end = cues[i + 1]["start"] - 0.06 if i + 1 < len(cues) else cues[i]["end"] + tail
        end = max(end, start + 0.4)
        if shots:
            shots[-1]["end"] = start
        spoken = cues[i]["end"] - start
        if line["action"] == "run":  # a chase is cut faster
            max_shot_here = min(max_shot, 1.7)
        else:
            max_shot_here = max_shot
        parts = 1 if spoken <= max_shot_here else min(3, 1 + int(spoken // max_shot_here))
        if line["action"] == "place":  # the first look at a whole town is one long flight
            parts = 1 if line["place"] == "skyview" and spoken < 4.5 else min(parts, 2)
        if line["action"] == "sleep" and line["place"] == "bedroom":  # one bed after the other
            parts = max(1, len(line["who"]))
        window = "three" in line.get("fx", ())  # the lights come on one by one in the window: no cut, and nobody in front of it
        if window:
            parts = 1
        for k in range(parts):
            options = [f for f in SUITS[line["action"]] if f != previous] or list(SUITS[line["action"]])
            # the first line of a new place shows more of it
            if k == 0 and options and (i == 0 or lines[i - 1]["place"] != line["place"]) and "wide" in options:
                framing = "wide"
            else:
                framing = options[(i + k) % len(options)] if line["action"] in ("stand", "walk") else options[0]
            framing = line.get("framing") or framing if k == 0 else framing
            previous = framing
            a = start + (cues[i]["end"] - start) * k / parts if k else start
            b = start + (cues[i]["end"] - start) * (k + 1) / parts if k + 1 < parts else end
            shots.append({"line": i, "part": k, "start": a, "end": b, "framing": framing, "side": 1 if window or (i + k) % 2 else -1})
    return shots


def frame_ranges(shots, fps):
    """First and one-past-last frame of every shot; together they cover every frame exactly once."""
    out = []
    for s in shots:
        a = round(s["start"] * fps)
        out.append([a, max(a + 1, round(s["end"] * fps))])
    for a, b in zip(out, out[1:]):
        a[1] = b[0] = max(b[0], a[0] + 1)
        b[1] = max(b[1], b[0] + 1)
    return out


def tone(line):
    """Music colour of a line: warm, sad or tense."""
    if line["mood"] in ("cry", "sad", "peace") or line["memory"]:
        return "sad"
    if line["mood"] in ("shock", "worried", "angry", "zombie") or line["time"] in ("storm", "fog", "eerie") or line["action"] == "scared":
        return "tense"
    return "warm"
