"""Timing and shot planning for BlockTales Roblox-style animations (no bpy; unit-tested).

Input: the dialogue timeline written by audio.assemble (start/end seconds per line, starting
at 0) and the cast. Output: a beat list (intro, one beat per line, outro) with the camera shot
for each beat and who talks/listens, all on the video's clock (dialogue shifted by the intro).
"""
from __future__ import annotations

import math
import random

INTRO_SECONDS = 3.0
OUTRO_SECONDS = 2.0

# R15-style blocky avatar, in "studs"; one stud = STUD metres so a character is about 1.7 m.
STUD = 0.33
PARTS = {
    # name: (size x, y, z in studs, parent bone, offset of the part centre from the bone head)
    "LowerTorso": ((2.0, 1.0, 0.4), None, (0, 0, 0.2)),
    "UpperTorso": ((2.0, 1.0, 1.6), "LowerTorso", (0, 0, 0.8)),
    "Head": ((1.2, 1.2, 1.2), "UpperTorso", (0, 0, 0.6)),
    "LeftUpperArm": ((1.0, 1.0, 1.0), "UpperTorso", (0, 0, -0.5)),
    "LeftLowerArm": ((1.0, 1.0, 0.75), "LeftUpperArm", (0, 0, -0.375)),
    "LeftHand": ((1.0, 1.0, 0.3), "LeftLowerArm", (0, 0, -0.15)),
    "RightUpperArm": ((1.0, 1.0, 1.0), "UpperTorso", (0, 0, -0.5)),
    "RightLowerArm": ((1.0, 1.0, 0.75), "RightUpperArm", (0, 0, -0.375)),
    "RightHand": ((1.0, 1.0, 0.3), "RightLowerArm", (0, 0, -0.15)),
    "LeftUpperLeg": ((1.0, 1.0, 1.0), "LowerTorso", (0, 0, -0.5)),
    "LeftLowerLeg": ((1.0, 1.0, 0.75), "LeftUpperLeg", (0, 0, -0.375)),
    "LeftFoot": ((1.0, 1.0, 0.25), "LeftLowerLeg", (0, 0, -0.125)),
    "RightUpperLeg": ((1.0, 1.0, 1.0), "LowerTorso", (0, 0, -0.5)),
    "RightLowerLeg": ((1.0, 1.0, 0.75), "RightUpperLeg", (0, 0, -0.375)),
    "RightFoot": ((1.0, 1.0, 0.25), "RightLowerLeg", (0, 0, -0.125)),
}
# bone heads (joint positions) in studs, character facing -Y, left = +X
JOINTS = {
    "LowerTorso": (0, 0, 2.0),
    "UpperTorso": (0, 0, 2.4),
    "Head": (0, 0, 4.0),
    "LeftUpperArm": (1.5, 0, 3.9),
    "LeftLowerArm": (1.5, 0, 2.9),
    "LeftHand": (1.5, 0, 2.15),
    "RightUpperArm": (-1.5, 0, 3.9),
    "RightLowerArm": (-1.5, 0, 2.9),
    "RightHand": (-1.5, 0, 2.15),
    "LeftUpperLeg": (0.5, 0, 2.0),
    "LeftLowerLeg": (0.5, 0, 1.0),
    "LeftFoot": (0.5, 0, 0.25),
    "RightUpperLeg": (-0.5, 0, 2.0),
    "RightLowerLeg": (-0.5, 0, 1.0),
    "RightFoot": (-0.5, 0, 0.25),
}

CLASSIC_SKIN = (0.98, 0.80, 0.16)  # the toy-yellow most blocky avatars wear
SKIN_SRGB = {"fair": (1.0, 0.86, 0.74), "olive": (0.74, 0.58, 0.38), "very light": (1.0, 0.86, 0.74), "light": (0.96, 0.78, 0.64), "medium": (0.80, 0.60, 0.44),
             "tan": (0.72, 0.52, 0.36), "brown": (0.52, 0.35, 0.22), "dark": (0.36, 0.24, 0.15),
             "deep": (0.25, 0.16, 0.10)}
COLORS = {"red": (0.80, 0.15, 0.15), "blue": (0.15, 0.35, 0.80), "black": (0.08, 0.08, 0.09),
          "white": (0.93, 0.93, 0.92), "green": (0.20, 0.55, 0.25), "yellow": (0.95, 0.80, 0.20),
          "brown": (0.40, 0.25, 0.12), "purple": (0.45, 0.20, 0.65), "grey": (0.50, 0.50, 0.52),
          "gray": (0.50, 0.50, 0.52), "pink": (0.95, 0.55, 0.70), "orange": (0.95, 0.50, 0.15)}
HAIR = {"black": (0.05, 0.04, 0.04), "brown": (0.30, 0.17, 0.08), "blonde": (0.90, 0.75, 0.40),
        "blond": (0.90, 0.75, 0.40), "red": (0.65, 0.18, 0.06), "ginger": (0.80, 0.38, 0.12),
        "white": (0.92, 0.92, 0.90), "silver": (0.78, 0.78, 0.80), "grey": (0.55, 0.55, 0.55),
        "gray": (0.55, 0.55, 0.55), "blue": (0.15, 0.30, 0.75), "pink": (0.95, 0.50, 0.70),
        "purple": (0.50, 0.25, 0.70)}
TOPS = {"jacket", "coat", "hoodie", "shirt", "t-shirt", "tshirt", "sweater", "top", "blouse", "suit", "dress"}
BOTTOMS = {"trousers", "pants", "jeans", "shorts", "skirt", "suit"}


def avatar_look(spec: dict) -> dict:
    """Body colours for a blocky avatar from a CharacterSpec (skin, top, bottom, hair, sleeves)."""
    spec = spec or {}
    tone = spec.get("skinTone", "medium")
    # nobody asked for a skin tone: the classic avatar colour
    unsaid = tone == "medium" and "skin" not in str(spec.get("description", "")).lower() and spec.get("race", "unspecified") == "unspecified"
    look = {"skin": CLASSIC_SKIN if unsaid else SKIN_SRGB.get(tone, SKIN_SRGB["medium"]),
            "top": (0.85, 0.85, 0.85), "bottom": (0.10, 0.17, 0.36), "shoes": (0.94, 0.94, 0.93),
            "hair": HAIR.get((spec.get("hair") or {}).get("color", "black"), HAIR["black"]),
            "hair_length": (spec.get("hair") or {}).get("length", "short"),
            "hair_style": "buzz" if any(w in str(spec.get("description", "")).lower() for w in ("buzz cut", "crew cut", "shaved sides"))
            else (spec.get("hair") or {}).get("style", "straight"),
            "female": spec.get("gender") == "female", "print": "plain",
            "scale": body_scale(spec), "sleeves": "long", "legs": "long", "dress": False}
    for item in spec.get("clothing") or []:
        words = str(item).lower().split()
        if not words:
            continue
        garment = words[-1]
        color = COLORS.get(words[0]) if len(words) > 1 else None
        if garment in TOPS:
            look["top"] = color or look["top"]
            look["print"] = "hoodie" if garment in ("hoodie", "sweater") else "jacket" if garment in ("jacket", "coat", "suit") else "badge"
            if garment in ("t-shirt", "tshirt", "top", "blouse"):
                look["sleeves"] = "short"
            if garment == "dress":
                look["dress"] = True
                look["bottom"] = color or look["top"]
        if garment in BOTTOMS and garment != "suit":
            look["bottom"] = color or look["bottom"]
            if garment == "shorts":
                look["legs"] = "short"
            if garment == "skirt":
                look["dress"] = True
    return look


def body_scale(spec):
    """Children are visibly smaller than adults; height nudges the rest."""
    age, height = float(spec.get("age", 25) or 25), float(spec.get("height", 1.7) or 1.7)
    child = 0.68 + 0.32 * max(0.0, min(1.0, (age - 5) / 11))
    return round(child * max(0.9, min(1.12, height / 1.7)), 3)


# ---------------------------------------------------------------- acting (story plans)
def swing(t, hz, phase=0.0):
    return math.sin(t * 2 * math.pi * hz + phase)


def body_pose(action, emotion, t, since, phase=0.0):
    """Blocky body language at time t, `since` seconds into the line. Limbs move as whole blocks, wide and
    simple, the way avatars do. Returns degrees and studs: la/ra/ll/rl = arms and legs raised forward,
    las/ras = arms raised sideways, lean = torso forward, nod = head down, turn = head left, up = studs."""
    p = dict(la=0.0, ra=0.0, ll=0.0, rl=0.0, las=3.0, ras=3.0, lean=0.0, nod=0.0, turn=0.0, up=0.0)
    breath = swing(t, 0.3, phase)
    p["la"], p["ra"] = 3 * breath, -3 * breath
    if action in ("walk", "run"):
        hz, amp = (1.9, 40) if action == "walk" else (2.9, 66)
        s = swing(t, hz, phase)
        p.update(ll=amp * s, rl=-amp * s, la=-amp * 1.05 * s, ra=amp * 1.05 * s, lean=2 if action == "walk" else 11,
                 up=0.14 * abs(swing(t, hz, phase + math.pi / 2)))
    elif action == "sit":
        p.update(ll=90, rl=90, la=16 + 4 * breath, ra=16 - 4 * breath, up=-1.5)
    elif action == "talk":
        g = 0.5 + 0.5 * swing(t, 0.8, phase)
        p.update(ra=10 + 34 * g, la=6 + 18 * (1 - g), ras=10 + 12 * g, las=8, nod=3 * swing(t, 1.6, phase))
    elif action == "wave":
        p.update(ra=170, ras=16 + 20 * swing(t, 2.2))
    elif action in ("cheer", "jump"):
        hop = abs(swing(t, 1.5))
        p.update(la=165 + 10 * swing(t, 3), ra=165 - 10 * swing(t, 3), las=12, ras=12, up=(0.7 if action == "cheer" else 1.3) * hop)
    elif action == "hug":
        p.update(la=74 + 3 * swing(t, 0.8, phase), ra=74 + 3 * swing(t, 0.8, phase), las=-7, ras=-7, lean=5, up=0.05 * abs(swing(t, 0.8)))
    elif action == "point":
        p.update(ra=88 + 3 * swing(t, 1.2), lean=4)
    elif action == "hold":
        p.update(la=64 + 2 * breath, ra=64 + 2 * breath, nod=12)
    elif action == "look_around":
        p.update(turn=38 * swing(t, 0.45, phase), la=6, ra=-6)
    elif action == "cry":
        p.update(nod=14 + 2 * swing(t, 3.2), lean=8 + 1.5 * swing(t, 3.2), la=22, ra=22)
    elif action == "startle":
        k = max(0.0, 1 - since / 0.35)
        p.update(la=30, ra=30, las=28, ras=28, lean=-7, up=0.9 * math.sin(math.pi * min(1.0, since / 0.35)) if k else 0.0)
    if emotion == "laugh" and action not in ("walk", "run"):
        p["nod"], p["up"] = -9 + 4 * swing(t, 3.4), p["up"] + 0.07 * abs(swing(t, 3.4))
    elif emotion == "sad" and action in ("idle", "talk", "walk"):
        p["nod"] += 13
    elif emotion == "scared":
        p["turn"] += 1.6 * swing(t, 9)
        p["las"] = p["ras"] = max(p["las"], 9)
    return p


# (eyes, resting mouth, talking mouth, brows, extras) for each feeling
FACES = {
    "calm": ("dot", "smile", "talk", None, ()), "happy": ("dot", "grin", "laugh", None, ()),
    "laugh": ("joy", "laugh", "grin", None, ()), "shock": ("wide", "o", "gasp", "up", ("sweat",)),
    "scared": ("wide", "wobble", "o", "worried", ("sweat",)), "sad": ("dot", "frown", "talk", "worried", ()),
    "cry": ("shut", "wail", "wobble", "worried", ("tears",)), "angry": ("dot", "frown", "talk", "angry", ()),
}


def face_parts(emotion, speaking, t, seed=0):
    """The face decals showing at time t."""
    eyes, rest, talk, brows, extras = FACES.get(emotion, FACES["calm"])
    if eyes == "dot" and blink(t, seed):
        eyes = "shut"
    mouth = (talk if mouth_open(t, seed) > 0.45 else rest) if speaking else rest
    return {"eyes_" + eyes, "mouth_" + mouth, *(["brows_" + brows] if brows else []), *extras}


def beat_at(plan, t):
    for b in plan:
        if b["start"] <= t < b["end"]:
            return b
    return plan[-1]


def plan_beats(lines, cast, intro=INTRO_SECONDS, outro=OUTRO_SECONDS, seed=3, max_shot=None):
    """Beats on the video clock. Each beat: start, end, shot, subject, speaker, text.

    Shots: an establishing wide while the cast walks in, then per line a close-up of the
    speaker (from the listener's side), with a two-shot every third line and whenever the
    speaker changes after a long line, and a closing wide.
    """
    rng = random.Random(seed)
    names = [c for c in cast]
    beats = [{"start": 0.0, "end": intro, "shot": "establishing", "subject": None, "speaker": None, "text": ""}]
    t = intro
    previous = None
    for i, line in enumerate(lines):
        start = intro + float(line["start"])
        end = intro + float(line["end"])
        # hold the cut through the pause before the next line
        nxt = intro + float(lines[i + 1]["start"]) if i + 1 < len(lines) else end + 0.4
        speaker = line.get("speaker")
        subject = names.index(speaker) if speaker in names else 0
        if len(names) > 1 and (i % 3 == 2 or (previous is not None and previous != speaker and end - start > 3.5)):
            shot = "two_shot"
        else:
            shot = "close"
        beats.append({"start": max(t, start - 0.15), "end": nxt, "shot": shot, "subject": subject,
                      "speaker": subject if speaker in names else None, "text": line.get("text", ""),
                      "speech": (start, end),
                      "angle": rng.choice((-1, 1)) * rng.uniform(8, 18)})
        t = nxt
        previous = speaker
    if max_shot and len(names) > 1:
        beats = split_long_beats(beats, len(names), max_shot)
    last = beats[-1]["end"]
    beats.append({"start": last, "end": last + outro, "shot": "wide", "subject": None, "speaker": None, "text": ""})
    return beats


def split_long_beats(beats, cast_size, max_shot=2.6):
    """Short-video pacing: a line shot longer than max_shot seconds is cut into pieces that
    alternate speaker close-up, listener reaction close-up and two-shot (the voice carries on)."""
    out = []
    for b in beats:
        length = b["end"] - b["start"]
        if b["shot"] == "establishing" or b.get("speech") is None or length <= max_shot * 1.3:
            out.append(b)
            continue
        pieces = max(2, int(round(length / max_shot)))
        step = length / pieces
        listener = ((b["subject"] or 0) + 1) % cast_size
        cycle = [("close", b["subject"]), ("close", listener), ("two_shot", b["subject"])]
        for k in range(pieces):
            shot, subject = cycle[k % len(cycle)] if b["shot"] == "close" else (("two_shot", b["subject"]) if k % 2 == 0 else ("close", b["subject"]))
            piece = dict(b, start=b["start"] + k * step, end=b["start"] + (k + 1) * step, shot=shot, subject=subject)
            if k:
                piece["angle"] = -b.get("angle", 10)
            out.append(piece)
    return out


def plan_from_lines(lines, cast, intro=INTRO_SECONDS, outro=OUTRO_SECONDS, max_shot=None):
    """A story plan (see storyPlan.ts) from the older dialogue beats, for calls that bring no plan."""
    out = []
    for k, b in enumerate(plan_beats(lines, cast, intro, outro, max_shot=max_shot)):
        smile = mood(b["text"])[0] if b["text"] else 0.15
        feeling = "happy" if smile > 0.4 else "sad" if smile < -0.4 else "calm"
        still = "walk" if b["shot"] == "establishing" else "idle"
        out.append({"start": b["start"], "end": b["end"], "shot": b["shot"], "subject": b["subject"] or 0, "speaker": b["speaker"],
                    "speech": list(b["speech"]) if b.get("speech") else None, "text": b["text"], "side": -1 if k % 2 else 1, "angle": "eye",
                    "acts": [{"action": "talk" if b["speaker"] == i else still, "emotion": feeling} for i in range(len(cast))]})
    return out


def duration(beats):
    return beats[-1]["end"] if beats else 0.0


def talking(beats, index, t):
    """Is character `index` talking at time t (seconds)?"""
    return any(b["speaker"] == index and b.get("speech", (b["start"], b["end"]))[0] <= t < b.get("speech", (b["start"], b["end"]))[1]
               for b in beats)


def mouth_open(t, seed=0):
    """Mouth openness 0..1 while talking: syllable-like flaps around 7 Hz."""
    v = 0.5 + 0.5 * math.sin(t * 2 * math.pi * 7.0 + seed) * math.sin(t * 2 * math.pi * 1.3 + seed * 2)
    return max(0.0, min(1.0, v * 1.4))


def blink(t, seed=0):
    """1 while the eyes are closed (about 0.12 s every 3-5 s)."""
    period = 3.0 + (seed % 7) * 0.3
    return 1.0 if (t + seed * 0.37) % period < 0.12 else 0.0


def shift_srt_seconds(entries, offset):
    """Shift timeline entries (start/end seconds) by offset for the final video's subtitles."""
    return [dict(e, start=float(e["start"]) + offset, end=float(e["end"]) + offset) for e in entries]


HAPPY = ("yeah", "yes", "great", "love", "haha", "lol", "awesome", "cool", "thanks", "nice", "fun", "best", "happy", "yay")
SAD = ("sorry", "sad", "cry", "miss", "lost", "alone", "no one", "hurt", "afraid", "scared")


def mood(text):
    """(smile -1..1, brows -1..1) for a line: happy words or '!' smile, '?' lifts the brows,
    sad words frown."""
    t = (text or "").lower()
    smile, brows = 0.15, 0.0
    if any(w in t for w in HAPPY) or t.rstrip().endswith("!"):
        smile, brows = 0.85, 0.3
    if any(w in t for w in SAD):
        smile, brows = -0.7, -0.4
    if t.rstrip().endswith("?"):
        brows = max(brows, 0.65)
    return smile, brows


def expression(beats, index, t):
    """(smile, brows) for character `index` at time t: the speaker shows the line's mood,
    listeners mirror it more softly; eased in over 0.25 s at each beat."""
    for b in beats:
        if b["start"] <= t < b["end"] and b.get("text"):
            smile, brows = mood(b["text"])
            if b.get("speaker") != index:
                smile, brows = smile * 0.6, brows * 0.5
            k = min(1.0, (t - b["start"]) / 0.25)
            return 0.15 + (smile - 0.15) * k, brows * k
    return 0.15, 0.0
