"""Mannequin proportions and poses without bpy (unit-tested). The figure faces -Y, z is up,
x > 0 is its left. Lengths are fractions of the figure's height."""
from __future__ import annotations

import re

# bone: (parent, head joint, tail joint)
BONES = ("pelvis", "spine", "chest", "neck", "head", "upper_arm", "forearm", "hand", "thigh", "shin", "foot")

# world-axis turns in degrees (x: negative swings a limb forward, y: sideways, z: turn), per bone.
# ".R" / ".L" name a side; the figure's right side is -x.
POSES = {
    "relaxed": {"upper_arm.L": (4, -7, 0), "upper_arm.R": (4, 7, 0), "forearm.L": (-14, 0, 0), "forearm.R": (-14, 0, 0),
                "thigh.L": (0, -3, 0), "thigh.R": (0, 3, 0), "head": (3, 0, 0)},
    "talk": {"upper_arm.L": (3, -8, 0), "forearm.L": (-16, 0, 0), "upper_arm.R": (-22, 16, 0), "forearm.R": (-88, 0, -18),
             "hand.R": (-20, 0, 0), "thigh.L": (-4, -4, 0), "thigh.R": (4, 4, 0), "chest": (-3, 0, 5), "head": (-3, 4, 0)},
    "listen": {"upper_arm.L": (5, -6, 0), "upper_arm.R": (5, 6, 0), "forearm.L": (-24, 0, -14), "forearm.R": (-24, 0, 14),
               "thigh.L": (0, -3, 0), "thigh.R": (0, 3, 0), "head": (6, -6, 0)},
    "point": {"upper_arm.R": (-82, 6, -8), "forearm.R": (-6, 0, 0), "upper_arm.L": (10, -14, 0), "forearm.L": (-30, 0, 0),
              "chest": (-4, 0, 10), "thigh.L": (-14, -3, 0), "shin.L": (8, 0, 0), "thigh.R": (12, 4, 0)},
    "think": {"upper_arm.R": (-40, -8, 0), "forearm.R": (-118, 0, 34), "upper_arm.L": (-26, 6, 0), "forearm.L": (-78, 0, -62),
              "head": (10, 6, 0), "thigh.L": (-3, -4, 0), "thigh.R": (4, 4, 0)},
    "shock": {"upper_arm.L": (-34, -34, 0), "upper_arm.R": (-34, 34, 0), "forearm.L": (-104, 0, 0), "forearm.R": (-104, 0, 0),
              "chest": (8, 0, 0), "head": (6, 0, 0), "thigh.L": (-10, -6, 0), "shin.L": (14, 0, 0), "thigh.R": (6, 6, 0)},
    "cheer": {"upper_arm.L": (-10, -148, 0), "upper_arm.R": (-10, 148, 0), "forearm.L": (0, -14, 0), "forearm.R": (0, 14, 0),
              "chest": (-5, 0, 0), "head": (-10, 0, 0), "thigh.L": (-3, -8, 0), "thigh.R": (3, 8, 0)},
    "arms_crossed": {"upper_arm.L": (-22, -2, 0), "upper_arm.R": (-20, 2, 0), "forearm.L": (-76, 0, -66), "forearm.R": (-84, 0, 66),
                     "thigh.L": (-2, -5, 0), "thigh.R": (3, 5, 0), "head": (2, 0, 0)},
    "walk": {"thigh.L": (-26, 0, 0), "shin.L": (12, 0, 0), "thigh.R": (20, 0, 0), "shin.R": (16, 0, 0), "foot.R": (24, 0, 0),
             "upper_arm.L": (22, -5, 0), "forearm.L": (-18, 0, 0), "upper_arm.R": (-22, 5, 0), "forearm.R": (-26, 0, 0), "chest": (4, 0, -6)},
    # fighting and attitude poses (manhwa action panels)
    "punch": {"pelvis": (4, 0, 18), "chest": (10, 0, 34), "head": (-12, 0, -42),  # leans in, hips and shoulders turned
              "upper_arm.R": (-106, 0, -38), "forearm.R": (-4, 0, 0), "hand.R": (0, 0, 0),
              "upper_arm.L": (-62, -14, 0), "forearm.L": (-125, 0, -22),
              "thigh.L": (-32, -6, 0), "shin.L": (28, 0, 0), "thigh.R": (18, 6, 0), "shin.R": (4, 0, 0)},
    "hook": {"pelvis": (0, 0, -12), "chest": (-4, 0, -30), "head": (4, 0, 28),
             "upper_arm.L": (-84, 0, 48), "forearm.L": (0, 92, 0),
             "upper_arm.R": (-55, 14, 0), "forearm.R": (-125, 0, 22),
             "thigh.L": (-22, -6, 0), "shin.L": (18, 0, 0), "thigh.R": (18, 6, 0), "shin.R": (16, 0, 0), "foot.R": (18, 0, 0)},
    "guard": {"chest": (-4, 0, 12), "head": (6, 0, -8),
              "upper_arm.L": (-58, -14, 0), "forearm.L": (-124, 0, -20), "upper_arm.R": (-50, 14, 0), "forearm.R": (-128, 0, 20),
              "thigh.L": (-18, -6, 0), "shin.L": (16, 0, 0), "thigh.R": (14, 6, 0), "shin.R": (12, 0, 0), "foot.R": (14, 0, 0)},
    "hands_in_pockets": {"upper_arm.L": (10, -9, 0), "upper_arm.R": (10, 9, 0), "forearm.L": (-40, 0, -14), "forearm.R": (-40, 0, 14),
                         "hand.L": (0, -20, 0), "hand.R": (0, 20, 0), "chest": (4, 0, 0), "head": (-4, 4, 0),
                         "thigh.L": (0, -6, 0), "thigh.R": (0, 6, 0)},
    "power_stance": {"upper_arm.L": (2, -14, 0), "upper_arm.R": (2, 14, 0), "forearm.L": (-12, 0, 0), "forearm.R": (-12, 0, 0),
                     "thigh.L": (0, -8, 0), "thigh.R": (0, 8, 0), "head": (-2, 0, 0)},
    "confident": {"upper_arm.L": (4, -7, 0), "upper_arm.R": (4, 7, 0), "forearm.L": (-14, 0, 0), "forearm.R": (-14, 0, 0),
                  "chest": (-3, 0, 0), "head": (-7, -6, 8), "thigh.L": (0, -4, 0), "thigh.R": (0, 4, 0)},
    # a relaxed walk away: short stride, one hand down (a phone), the other on a bag strap, hips swaying
    "stroll": {"pelvis": (0, 4, 5), "thigh.L": (-16, 0, 0), "shin.L": (10, 0, 0), "thigh.R": (12, 0, 0), "shin.R": (14, 0, 0),
               "foot.R": (14, 0, 0), "upper_arm.L": (-6, -8, 0), "forearm.L": (-62, 0, 18), "upper_arm.R": (10, 9, 0),
               "forearm.R": (-12, 0, 0), "chest": (2, 0, -6), "head": (4, 0, 4)},
    "run": {"pelvis": (12, 0, 0), "thigh.L": (-74, 0, 0), "shin.L": (72, 0, 0), "thigh.R": (28, 0, 0), "shin.R": (58, 0, 0), "foot.R": (30, 0, 0),
            "upper_arm.L": (42, -8, 0), "forearm.L": (-88, 0, 0), "upper_arm.R": (-46, 8, 0), "forearm.R": (-92, 0, 0), "head": (-12, 0, 0)},
}
FIST_POSES = {"punch", "hook", "guard"}
# which way a figure faces relative to the camera (degrees added to "facing the camera")
VIEWS = {"front": 0, "three_quarter": 35, "three_quarter_left": -35, "profile": 90, "profile_left": 90, "profile_right": -90,
         "back": 180, "back_three_quarter": 150}
WORDS = (("run", r"\b(run|runs|running|chas\w+|hurry|escape\w*)\b"), ("point", r"\b(look|there|you did|it was you|get out|stop)\b"),
         ("think", r"\b(think|maybe|wonder|hmm+|perhaps|strange|not sure)\b"), ("cheer", r"\b(yes|won|hooray|yay|we did it|finally)\b"))


def pose_for(text, speaking):
    """The pose of a figure while `text` is said: from its words and punctuation; others listen."""
    if not text:
        return "relaxed"
    low = text.lower()
    if not speaking:
        return "shock" if text.rstrip().endswith(("!!", "?!", "!?")) else "listen"
    for name, pattern in WORDS:
        if re.search(pattern, low):
            return name
    return "shock" if text.rstrip().endswith("!") else "talk"


# body builds: shoulder half-width, waist half-width (fractions of height), limb thickness, head height
# "legs" (men only): hip and thigh width, set so a man's upper body (across the shoulders) is twice as wide as
# his lower body (across the hips and thighs): UPPER_TO_LOWER, checked in Blender by blender/tests/measure_mannequin.py
BUILDS = {"average": {"sh": 1.10, "sh_female": 1.0, "waist": 1.0, "limb": 1.0, "head": 1.0, "chest_depth": 1.0, "neck": 1.0, "legs": 0.78},
          "athletic": {"sh": 1.18, "waist": 0.96, "limb": 1.15, "head": 0.97, "chest_depth": 1.06, "neck": 1.15, "legs": 0.82},
          # manhwa heavyweight: broad shoulders over a narrow waist (V shape), thick arms, legs and neck, a smaller head
          "muscular": {"sh": 1.30, "waist": 0.94, "limb": 1.42, "head": 0.93, "chest_depth": 1.10, "neck": 1.35, "legs": 0.86},
          # curvy: narrow waist, full hips and thighs (female leads)
          "curvy": {"sh": 1.0, "waist": 0.90, "limb": 1.02, "head": 0.98, "chest_depth": 1.0, "neck": 0.95, "hip": 1.10},
          "slim": {"sh": 0.95, "waist": 0.92, "limb": 0.88, "head": 1.0, "chest_depth": 0.94, "neck": 0.92},
          # skinny: thin limbs and a narrow frame; lean: defined muscle with little fat; bulky: heavyweight muscle
          # and mass; heavy: a big, soft body
          "skinny": {"sh": 1.0, "waist": 0.88, "limb": 0.78, "head": 1.0, "chest_depth": 0.88, "neck": 0.88, "legs": 0.74},
          "lean": {"sh": 1.14, "waist": 0.92, "limb": 1.05, "head": 0.97, "chest_depth": 1.0, "neck": 1.05, "legs": 0.78},
          "bulky": {"sh": 1.38, "waist": 1.02, "limb": 1.6, "head": 0.92, "chest_depth": 1.18, "neck": 1.5, "legs": 0.92},
          "heavy": {"sh": 1.2, "waist": 1.25, "limb": 1.3, "head": 0.98, "chest_depth": 1.25, "neck": 1.3, "legs": 0.95}}
BUILD_ALIASES = {"thin": "skinny", "scrawny": "skinny", "slender": "slim", "wiry": "lean", "toned": "lean", "fit": "athletic",
                 "ripped": "muscular", "buff": "muscular", "brawny": "bulky", "hulking": "bulky", "massive": "bulky",
                 "bodybuilder": "bulky", "stocky": "heavy", "chubby": "heavy", "fat": "heavy", "big": "heavy",
                 "hourglass": "curvy"}


# a man's upper body is twice as wide as his lower body: chest (with the lats) : hips = 2 : 1
UPPER_TO_LOWER = 2.0
CHEST_WIDEN, PELVIS_NARROW = 1.25, 0.80  # tuned so every male build measures UPPER_TO_LOWER (test in blender)


def build_name(name):
    """A known build name for any name or alias ("ripped" -> muscular); unknown -> average."""
    n = str(name or "average").strip().lower()
    n = BUILD_ALIASES.get(n, n)
    return n if n in BUILDS else "average"


def build_of(name):
    return BUILDS[build_name(name)]


def facing_for(view, towards_camera):
    """The facing (degrees) for a view name relative to the camera, or None for an unknown view."""
    if view not in VIEWS:
        return None
    return (towards_camera + VIEWS[view] + 180) % 360 - 180


def joints(height, gender="unspecified", age=25, build="average"):
    """{bone: (parent or None, head xyz, tail xyz)} in metres, and the head's (width, depth, height)."""
    b = build_of(build)
    child = min(1.0, max(0.0, (13 - age) / 9)) if age < 13 else 0.0  # bigger head, shorter legs
    head_h = (0.132 + 0.055 * child) * b["head"]
    hip = 0.505 - 0.05 * child
    chin = 1.0 - head_h
    neck = chin - 0.03
    f = gender == "female"
    sh = ((0.098 if f else 0.105) - 0.01 * child) * (b.get("sh_female", b["sh"]) if f else b["sh"])
    hx = 0.056 if f else 0.050 * b.get("legs", 1.0)
    waist = hip + (neck - hip) * 0.30
    chest = hip + (neck - hip) * 0.46
    zs = neck - 0.022
    arm = (zs - 0.375) * (1 - 0.06 * child)
    k = height
    p = lambda x, y, z: (x * k, y * k, z * k)  # noqa: E731
    out = {"pelvis": (None, p(0, 0, hip), p(0, 0, waist)), "spine": ("pelvis", p(0, 0, waist), p(0, 0, chest)),
           "chest": ("spine", p(0, 0, chest), p(0, 0, neck)), "neck": ("chest", p(0, 0, neck), p(0, -0.004, chin + 0.012)),
           "head": ("neck", p(0, -0.004, chin + 0.012), p(0, -0.004, 1.0))}
    for s, side in ((1, "L"), (-1, "R")):
        out["upper_arm." + side] = ("chest", p(s * sh, 0, zs), p(s * sh, 0, zs - arm * 0.42))
        out["forearm." + side] = ("upper_arm." + side, p(s * sh, 0, zs - arm * 0.42), p(s * sh, 0, zs - arm * 0.77))
        out["hand." + side] = ("forearm." + side, p(s * sh, 0, zs - arm * 0.77), p(s * sh, 0, zs - arm))
        out["thigh." + side] = ("pelvis", p(s * hx, 0, hip), p(s * hx, 0, hip * 0.54))
        out["shin." + side] = ("thigh." + side, p(s * hx, 0, hip * 0.54), p(s * hx, 0.004, 0.042))
        out["foot." + side] = ("shin." + side, p(s * hx, 0.004, 0.042), p(s * hx, -0.105, 0.014))
    return out, (0.60 * head_h * k, 0.74 * head_h * k, head_h * k)
