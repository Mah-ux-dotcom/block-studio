"""Drawn anatomy for any character (pure Python, tested): where a manhwa artist puts muscle lines.

The 3D body (MPFB) is smooth: its muscles are soft bulges with no separations, so its renders and
cavity passes show almost no definition. An artist draws the separations from anatomy knowledge:
the pec's lower edge, the deltoid's V, the biceps/triceps split, the forearm's two masses, the ab
grid, the serratus, the shoulder blades and the spine groove on a back. This module holds those
lines as anatomy, placed on the body by its bones, so they fit any body, pose and camera:

  each line is a list of (t, angle) points on a bone chain: t runs along the chain (0 at its start,
  1 at its end) and the angle goes around it (0 = the body's front, 90 = the outer side, 180 = the
  back, -90 = the inner side). muscle_lines.py casts a ray from the chain's axis at that angle to find
  the body surface, so the lines sit on the actual 3D form, and draws the parts the camera sees.

Each line has `min_muscle`: a lean body shows the clavicles and the pec line only, a hulking one the
full map. `weight` scales the line width; `shadow` (0..1) says how much cel shadow the separation
casts on its far side from the light.
"""
from __future__ import annotations

import math

# chains: (bones, rest "front" is the body's front; side bones get .L / .R)
CHAINS = {
    "torso": ("spine05", "spine04", "spine03", "spine02", "spine01"),
    "clavicle": ("clavicle", "shoulder01"),
    "upperarm": ("upperarm01", "upperarm02"),
    "lowerarm": ("lowerarm01", "lowerarm02"),
    "neck": ("neck01", "neck02", "neck03"),
}

# side: "both" lines are drawn on .L and .R (angles mirrored by the outer side), "centre" once
LINES = [
    # torso: t 0 = top of the pelvis, 1 = base of the neck
    {"name": "pec_lower", "chain": "torso", "side": "both", "min_muscle": 0.35, "weight": 1.0, "shadow": 1.0,
     "pts": [(0.63, 3), (0.60, 15), (0.61, 28), (0.66, 40), (0.74, 50)]},
    {"name": "sternum", "chain": "torso", "side": "centre", "min_muscle": 0.55, "weight": 0.7, "shadow": 0.3,
     "pts": [(0.68, 0), (0.80, 0), (0.88, 0)]},
    {"name": "linea_alba", "chain": "torso", "side": "centre", "min_muscle": 0.6, "weight": 0.7, "shadow": 0.25,
     "pts": [(0.24, 0), (0.38, 0), (0.50, 0), (0.60, 0)]},
    {"name": "abs_1", "chain": "torso", "side": "both", "min_muscle": 0.62, "weight": 0.65, "shadow": 0.6,
     "pts": [(0.55, 2), (0.54, 10), (0.555, 18)]},
    {"name": "abs_2", "chain": "torso", "side": "both", "min_muscle": 0.62, "weight": 0.65, "shadow": 0.6,
     "pts": [(0.45, 2), (0.445, 10), (0.455, 17)]},
    {"name": "abs_3", "chain": "torso", "side": "both", "min_muscle": 0.7, "weight": 0.6, "shadow": 0.5,
     "pts": [(0.355, 2), (0.35, 9), (0.36, 15)]},
    {"name": "abs_outer", "chain": "torso", "side": "both", "min_muscle": 0.62, "weight": 0.8, "shadow": 0.8,
     "pts": [(0.60, 24), (0.50, 21), (0.40, 18), (0.30, 14), (0.20, 8)]},
    {"name": "oblique_v", "chain": "torso", "side": "both", "min_muscle": 0.55, "weight": 0.85, "shadow": 0.7,
     "pts": [(0.22, 40), (0.15, 26), (0.08, 12), (0.03, 6)]},
    {"name": "serratus_1", "chain": "torso", "side": "both", "min_muscle": 0.72, "weight": 0.55, "shadow": 0.5,
     "pts": [(0.62, 58), (0.59, 50)]},
    {"name": "serratus_2", "chain": "torso", "side": "both", "min_muscle": 0.72, "weight": 0.55, "shadow": 0.5,
     "pts": [(0.56, 60), (0.53, 51)]},
    {"name": "serratus_3", "chain": "torso", "side": "both", "min_muscle": 0.78, "weight": 0.5, "shadow": 0.4,
     "pts": [(0.50, 62), (0.47, 53)]},
    # back
    {"name": "spine_groove", "chain": "torso", "side": "centre", "min_muscle": 0.4, "weight": 0.75, "shadow": 0.6,
     "pts": [(0.12, 180), (0.35, 180), (0.6, 180), (0.85, 180)]},
    {"name": "scapula", "chain": "torso", "side": "both", "min_muscle": 0.45, "weight": 0.9, "shadow": 0.9,
     "pts": [(0.88, 150), (0.80, 160), (0.70, 162), (0.62, 152), (0.66, 132)]},
    {"name": "lat", "chain": "torso", "side": "both", "min_muscle": 0.6, "weight": 0.85, "shadow": 0.8,
     "pts": [(0.68, 122), (0.55, 130), (0.42, 145), (0.30, 160)]},
    {"name": "trap_lower", "chain": "torso", "side": "both", "min_muscle": 0.65, "weight": 0.7, "shadow": 0.6,
     "pts": [(0.92, 140), (0.78, 168), (0.64, 178)]},
    {"name": "erector", "chain": "torso", "side": "both", "min_muscle": 0.7, "weight": 0.6, "shadow": 0.5,
     "pts": [(0.08, 166), (0.25, 164), (0.42, 166)]},
    # shoulders and arms
    {"name": "clavicle", "chain": "clavicle", "side": "both", "min_muscle": 0.0, "weight": 0.75, "shadow": 0.4,
     "pts": [(0.1, -15), (0.4, -5), (0.75, 5)]},
    {"name": "deltoid_front", "chain": "upperarm", "side": "both", "min_muscle": 0.35, "weight": 0.95, "shadow": 0.9,
     "pts": [(0.0, -20), (0.12, 0), (0.25, 25), (0.36, 55), (0.42, 80)]},
    {"name": "deltoid_back", "chain": "upperarm", "side": "both", "min_muscle": 0.45, "weight": 0.9, "shadow": 0.9,
     "pts": [(0.0, 200), (0.12, 180), (0.25, 150), (0.36, 115), (0.42, 90)]},
    {"name": "bicep_split", "chain": "upperarm", "side": "both", "min_muscle": 0.5, "weight": 0.8, "shadow": 0.7,
     "pts": [(0.46, 75), (0.62, 70), (0.80, 62), (0.92, 50)]},
    {"name": "tricep_split", "chain": "upperarm", "side": "both", "min_muscle": 0.55, "weight": 0.7, "shadow": 0.6,
     "pts": [(0.45, 115), (0.62, 125), (0.80, 145)]},
    {"name": "bicep_inner", "chain": "upperarm", "side": "both", "min_muscle": 0.7, "weight": 0.6, "shadow": 0.4,
     "pts": [(0.55, -40), (0.72, -35), (0.88, -15)]},
    {"name": "forearm_brachio", "chain": "lowerarm", "side": "both", "min_muscle": 0.45, "weight": 0.8, "shadow": 0.8,
     "pts": [(0.02, 40), (0.2, 25), (0.42, 8), (0.62, -8)]},
    {"name": "forearm_extensor", "chain": "lowerarm", "side": "both", "min_muscle": 0.55, "weight": 0.65, "shadow": 0.5,
     "pts": [(0.05, 120), (0.3, 140), (0.58, 160)]},
    # neck: the sternocleidomastoid from behind the ear to the collarbone notch
    {"name": "neck_scm", "chain": "neck", "side": "both", "min_muscle": 0.45, "weight": 0.7, "shadow": 0.6,
     "pts": [(0.95, 95), (0.6, 60), (0.25, 30), (0.0, 12)]},
]


def lines_for(muscle, gender="male"):
    """The lines a body shows at this muscle level (0..1). Women's bodies keep the line map lighter
    (no ab grid or serratus unless very muscular)."""
    m = float(muscle if muscle is not None else 0.5)
    if gender == "female":
        m -= 0.15
    return [ln for ln in LINES if m >= ln["min_muscle"]]


def sides(line):
    """Side suffixes a line is drawn on: ("",) for centre lines, (".L", ".R") otherwise."""
    return ("",) if line.get("side") == "centre" else (".L", ".R")


def resample(pts, n):
    """`n` (t, angle) points evenly spaced along a polyline of (t, angle) points (angles in degrees;
    one degree of angle counts as 1/180 of the chain's length, so both shape the spacing)."""
    if len(pts) < 2 or n < 2:
        return list(pts)
    seg = []
    for (t0, a0), (t1, a1) in zip(pts, pts[1:]):
        seg.append(math.hypot(t1 - t0, (a1 - a0) / 180.0))
    total = sum(seg) or 1.0
    out = []
    for i in range(n):
        d = total * i / (n - 1)
        j = 0
        while j < len(seg) - 1 and d > seg[j]:
            d -= seg[j]
            j += 1
        f = 0.0 if seg[j] == 0 else min(max(d / seg[j], 0.0), 1.0)
        (t0, a0), (t1, a1) = pts[j], pts[j + 1]
        out.append((t0 + (t1 - t0) * f, a0 + (a1 - a0) * f))
    return out


def direction(front, outer, angle_deg):
    """Unit direction around a chain's axis: `front` and `outer` are perpendicular unit vectors
    (3-tuples); angle 0 is front, 90 the outer side."""
    a = math.radians(angle_deg)
    v = [front[i] * math.cos(a) + outer[i] * math.sin(a) for i in range(3)]
    n = math.sqrt(sum(c * c for c in v)) or 1.0
    return tuple(c / n for c in v)


def runs(flags, min_len=3):
    """Index runs (lists) where flags are true, at least `min_len` long."""
    out, cur = [], []
    for i, f in enumerate(flags):
        if f:
            cur.append(i)
        elif cur:
            if len(cur) >= min_len:
                out.append(cur)
            cur = []
    if len(cur) >= min_len:
        out.append(cur)
    return out


def taper(n, base, ends=0.25):
    """Pen pressure along a drawn line of n points: thin at both ends, full in the middle."""
    if n <= 1:
        return [base] * n
    out = []
    for i in range(n):
        u = i / (n - 1)
        p = min(u, 1 - u) * 2  # 0 at the ends, 1 in the middle
        out.append(base * (ends + (1 - ends) * min(1.0, p * 1.6)))
    return out
