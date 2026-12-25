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
                "thigh.L": (-3, -3, 0), "thigh.R": (3, 4, 0), "head": (3, 0, 0)},
    "talk": {"upper_arm.L": (3, -8, 0), "forearm.L": (-16, 0, 0), "upper_arm.R": (-22, 16, 0), "forearm.R": (-88, 0, -18),
             "hand.R": (-20, 0, 0), "thigh.L": (-4, -4, 0), "thigh.R": (4, 4, 0), "chest": (-3, 0, 5), "head": (-3, 4, 0)},
    "listen": {"upper_arm.L": (5, -6, 0), "upper_arm.R": (5, 6, 0), "forearm.L": (-24, 0, -14), "forearm.R": (-24, 0, 14),
               "thigh.L": (-2, -3, 0), "thigh.R": (3, 4, 0), "head": (6, -6, 0)},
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
    "run": {"pelvis": (12, 0, 0), "thigh.L": (-74, 0, 0), "shin.L": (72, 0, 0), "thigh.R": (28, 0, 0), "shin.R": (58, 0, 0), "foot.R": (30, 0, 0),
            "upper_arm.L": (42, -8, 0), "forearm.L": (-88, 0, 0), "upper_arm.R": (-46, 8, 0), "forearm.R": (-92, 0, 0), "head": (-12, 0, 0)},
}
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


def joints(height, gender="unspecified", age=25):
    """{bone: (parent or None, head xyz, tail xyz)} in metres, and the head's (width, depth, height)."""
    child = min(1.0, max(0.0, (13 - age) / 9)) if age < 13 else 0.0  # bigger head, shorter legs
    head_h = 0.132 + 0.055 * child
    hip = 0.505 - 0.05 * child
    chin = 1.0 - head_h
    neck = chin - 0.03
    f = gender == "female"
    sh = (0.098 if f else 0.105) - 0.01 * child
    hx = 0.056 if f else 0.050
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
