"""Mannequin proportions and poses without bpy (unit-tested). The figure faces -Y, z is up,
x > 0 is its left. Lengths are fractions of the figure's height."""
from __future__ import annotations

import re

# bone: (parent, head joint, tail joint)
BONES = ("pelvis", "spine", "chest", "neck", "head", "upper_arm", "forearm", "hand", "thigh", "shin", "foot")

# world-axis turns in degrees (x: negative swings a limb forward, y: sideways, z: turn), per bone; an optional
# fourth value twists the bone about its own length first (a thigh turned out for crossed legs).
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
    # --- dramatic and everyday poses from manhwa panels -----------------------------------------------------
    # standing square, arms hanging a little away from the body, fists (seen from behind: a man facing a crowd)
    "fists_down": {"upper_arm.L": (2, -12, 0), "upper_arm.R": (2, 12, 0), "forearm.L": (-12, 0, 0), "forearm.R": (-12, 0, 0),
                   "thigh.L": (0, -5, 0), "thigh.R": (0, 5, 0)},
    # the same, head bowed and shoulders rounded (brooding, from behind)
    "brood": {"chest": (8, 0, 0), "neck": (14, 0, 0), "head": (22, 0, 0), "upper_arm.L": (-4, -12, 0), "upper_arm.R": (-4, 12, 0),
              "forearm.L": (-14, 0, 0), "forearm.R": (-14, 0, 0), "thigh.L": (0, -5, 0), "thigh.R": (0, 5, 0)},
    # bowed and looking down over the right shoulder
    "brood_turn": {"chest": (6, 0, -8), "neck": (12, 0, -14), "head": (22, -6, -26), "upper_arm.L": (6, -10, 0), "upper_arm.R": (-8, 10, 0),
                   "forearm.L": (-10, 0, 0), "forearm.R": (-22, 0, 0), "thigh.L": (0, -4, 0), "thigh.R": (-4, 4, 0)},
    # staggering: bent forward at the waist, head thrown back, arms hanging limp, one knee forward
    "stagger": {"spine": (34, 0, 0), "chest": (36, 0, -6), "neck": (-34, 0, 0), "head": (-46, 0, 8),
                "upper_arm.L": (-66, -6, 0), "upper_arm.R": (-70, 6, 0), "forearm.L": (-10, 0, 0), "forearm.R": (-6, 0, 0),
                "thigh.L": (-38, -4, 0), "shin.L": (44, 0, 0), "thigh.R": (22, 4, 0), "shin.R": (30, 0, 0)},
    # chin raised, the face turned up and aside (a close-up)
    "chin_up": {"neck": (-4, 0, 6), "head": (-11, 4, 18), "upper_arm.L": (4, -7, 0), "upper_arm.R": (4, 7, 0),
                "forearm.L": (-14, 0, 0), "forearm.R": (-14, 0, 0)},
    # laughing: head thrown far back
    "laugh": {"chest": (-6, 0, 0), "neck": (-10, 0, 6), "head": (-22, 8, 14), "upper_arm.L": (4, -10, 0), "upper_arm.R": (4, 10, 0),
              "forearm.L": (-20, 0, 0), "forearm.R": (-20, 0, 0)},
    # holding an umbrella (or a strap, a torch) at shoulder height in the right hand
    "hold_umbrella": {"upper_arm.R": (-20, 20, 0), "forearm.R": (-128, 0, 0), "hand.R": (10, 0, 0),
                      "upper_arm.L": (3, -6, 0), "forearm.L": (-10, 0, 0), "thigh.L": (0, -3, 0), "thigh.R": (0, 3, 0), "head": (6, 0, 10)},
    # hanging from an overhead bar by the right hand, legs dangling
    "hang": {"upper_arm.R": (-172, 6, 0), "forearm.R": (-8, 0, 0), "chest": (-4, 0, 10), "head": (-6, 0, -10),
             "upper_arm.L": (-10, -14, 0), "forearm.L": (-30, 0, 0),
             "thigh.L": (-34, -6, 0), "shin.L": (44, 0, 0), "thigh.R": (-12, 6, 0), "shin.R": (26, 0, 0), "foot.L": (30, 0, 0), "foot.R": (24, 0, 0)},
    # slumped in an armchair: forearms on the armrests, head hanging to one side
    "sit_slump": {"thigh.L": (-84, -8, 0), "thigh.R": (-84, 8, 0), "shin.L": (84, 0, 0), "shin.R": (84, 0, 0),
                  "spine": (-12, 0, 0), "chest": (10, 8, 0), "neck": (10, 0, 0), "head": (20, 10, 0),
                  "upper_arm.L": (8, -14, 0), "upper_arm.R": (8, 14, 0), "forearm.L": (-66, 0, -8), "forearm.R": (-66, 0, 8)},
    # standing tall, looking down at someone
    "look_down": {"upper_arm.L": (4, -6, 0), "upper_arm.R": (4, 6, 0), "forearm.L": (-12, 0, 0), "forearm.R": (-12, 0, 0),
                  "neck": (8, 0, 0), "head": (16, 0, 0), "thigh.L": (0, -3, 0), "thigh.R": (0, 3, 0)},
    # sitting on the edge of a bed, right knee up with the forearm on it, reaching aside with the left hand
    "sit_reach": {"thigh.L": (-80, -10, 0), "shin.L": (78, 0, 0), "thigh.R": (-112, 8, 0), "shin.R": (120, 0, 0),
                  "spine": (-6, 0, 0), "chest": (12, -12, 22), "head": (2, 0, 34),
                  "upper_arm.L": (-24, -52, 0), "forearm.L": (-12, 0, 0), "upper_arm.R": (-34, 12, 0), "forearm.R": (-84, 0, 26)},
    # eating from the right hand
    "eat": {"upper_arm.R": (-36, 22, 0), "forearm.R": (-138, 0, 12), "hand.R": (-20, 0, 0), "head": (-4, 0, 0),
            "upper_arm.L": (4, -10, 0), "forearm.L": (-16, 0, 0)},
    # strolling with both hands behind the head
    "hands_behind_head": {"upper_arm.L": (22, -128, 0), "upper_arm.R": (22, 128, 0), "forearm.L": (30, -122, 0), "forearm.R": (30, 122, 0),
                          "head": (6, 0, 0), "thigh.L": (-16, 0, 0), "shin.L": (10, 0, 0), "thigh.R": (12, 0, 0), "shin.R": (14, 0, 0)},
    # strolling, hands clasped at the chest (gloves, a cuff)
    "hand_on_chest": {"upper_arm.L": (-18, -4, 0), "upper_arm.R": (-22, 4, 0), "forearm.L": (-124, 0, -58), "forearm.R": (-116, 0, 62),
                      "head": (6, 0, 0), "chest": (2, 0, 0), "thigh.L": (-14, 0, 0), "shin.L": (8, 0, 0), "thigh.R": (10, 0, 0), "shin.R": (14, 0, 0)},
    # strolling, the left hand pushing back the hair
    "hand_in_hair": {"upper_arm.L": (-6, -124, 0), "forearm.L": (16, -146, 0), "upper_arm.R": (6, 8, 0), "forearm.R": (-14, 0, 0),
                     "head": (4, -8, 0), "thigh.L": (-14, 0, 0), "shin.L": (8, 0, 0), "thigh.R": (10, 0, 0), "shin.R": (14, 0, 0)},
    # walking toward the camera, both hands together at the chest (lighting a cigarette, fixing a cuff)
    "cuff": {"upper_arm.L": (-26, -6, 0), "upper_arm.R": (-26, 6, 0), "forearm.L": (-112, 0, -52), "forearm.R": (-112, 0, 52),
             "head": (12, 0, -10), "chest": (2, 0, 6), "thigh.L": (-22, 0, 0), "shin.L": (10, 0, 0), "thigh.R": (16, 0, 0), "shin.R": (16, 0, 0), "foot.R": (16, 0, 0)},
    # standing loose with the weight on the left leg, looking down (a low-angle hero shot)
    "loose_stand": {"pelvis": (0, -4, 0), "thigh.L": (0, 1, 0), "thigh.R": (-8, 9, 0), "shin.R": (10, 0, 0),
                    "chest": (0, 4, -4), "neck": (6, 0, 0), "head": (12, -4, 6),
                    "upper_arm.L": (2, -10, 0), "upper_arm.R": (4, 12, 0), "forearm.L": (-18, 0, 0), "forearm.R": (-10, 0, 0)},
    # sitting cross-legged, hands resting on the knees
    "lotus": {"thigh.L": (-86, 0, 50), "thigh.R": (-86, 0, -50), "shin.L": (0, 80, 26), "shin.R": (0, -80, -26),
              "foot.L": (0, 0, -75), "foot.R": (0, 0, 75), "upper_arm.L": (-14, -16, 0), "upper_arm.R": (-14, 16, 0),
              "forearm.L": (-46, -24, 0), "forearm.R": (-46, 24, 0), "hand.L": (-40, -20, 0), "hand.R": (-40, 20, 0),
              "spine": (-2, 0, 0), "head": (4, 0, 0)},
    # fight: lunging and smashing down with the right fist, the left arm thrown back
    "smash_down": {"spine": (20, 0, 0), "chest": (24, 0, -24), "head": (-28, 0, 16),
                   "upper_arm.R": (-54, 12, 0), "forearm.R": (-8, 0, 0), "upper_arm.L": (58, -40, 0), "forearm.L": (-70, 0, 0),
                   "thigh.L": (-62, -12, 0), "shin.L": (70, 0, 0), "thigh.R": (30, 14, 0), "shin.R": (24, 0, 0)},
    # fight: slammed head first, limbs flung (tilt the whole body with characters[].tilt)
    "slammed": {"upper_arm.L": (-40, -84, 0), "upper_arm.R": (-30, 84, 0), "forearm.L": (-50, 0, 0), "forearm.R": (-34, 0, 0),
                "thigh.L": (-44, -14, 0), "shin.L": (66, 0, 0), "thigh.R": (12, 16, 0), "shin.R": (40, 0, 0), "head": (-20, 0, 0)},
    # fight: driving a knee up, one hand grabbing high, the other cocked
    "knee_up": {"thigh.R": (-118, 6, 0), "shin.R": (112, 0, 0), "thigh.L": (14, -6, 0), "shin.L": (20, 0, 0), "foot.L": (30, 0, 0),
                "spine": (10, 0, 0), "chest": (12, 0, 24), "head": (-16, 0, -10),
                "upper_arm.L": (-150, -24, 0), "forearm.L": (-40, 0, 0), "upper_arm.R": (-24, 40, 0), "forearm.R": (-112, 0, 0)},
    # fight: flipped over in the air, knees bent (tilt the whole body upside down with characters[].tilt)
    "flipped": {"thigh.L": (-60, -10, 0), "shin.L": (70, 0, 0), "thigh.R": (-30, 10, 0), "shin.R": (90, 0, 0),
                "upper_arm.L": (-60, -50, 0), "forearm.L": (-40, 0, 0), "upper_arm.R": (-90, 60, 0), "forearm.R": (-20, 0, 0),
                "chest": (14, 0, 10), "head": (24, 0, 0)},
}
FIST_POSES = {"punch", "hook", "guard", "fists_down", "brood", "brood_turn", "smash_down", "knee_up"}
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
