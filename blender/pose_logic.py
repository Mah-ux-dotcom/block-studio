"""Mannequin poses for comic panels (bpy-free, tested).

In manga / manhwa jobs the artist draws the characters. Blender makes the place and stands a plain
mannequin on each character's mark, posed for the line being said, as a light guide to draw over.
A pose is a set of joints; limb lengths are always the same, so every pose has the same proportions.
"""
from __future__ import annotations

import math

JOINTS = ("head", "neck", "waist", "r_shoulder", "r_elbow", "r_wrist", "l_shoulder", "l_elbow", "l_wrist",
          "r_hip", "r_knee", "r_ankle", "l_hip", "l_knee", "l_ankle")

# (right, forward, up) as a share of body height, for someone standing relaxed
_BASE = {
    "head": (0.0, 0.012, 0.925), "neck": (0.0, 0.0, 0.83), "waist": (0.0, 0.0, 0.62),
    "r_shoulder": (0.108, 0.0, 0.81), "l_shoulder": (-0.108, 0.0, 0.81),
    "r_elbow": (0.135, -0.01, 0.64), "l_elbow": (-0.135, -0.01, 0.64),
    "r_wrist": (0.14, 0.03, 0.485), "l_wrist": (-0.14, 0.03, 0.485),
    "r_hip": (0.052, 0.0, 0.51), "l_hip": (-0.052, 0.0, 0.51),
    "r_knee": (0.062, 0.012, 0.28), "l_knee": (-0.062, 0.012, 0.28),
    "r_ankle": (0.068, -0.01, 0.045), "l_ankle": (-0.068, -0.01, 0.045),
}
_CHANGES = {
    "relaxed": {},
    "talk": {"r_elbow": (0.155, 0.03, 0.65), "r_wrist": (0.2, 0.16, 0.72)},
    "point": {"r_elbow": (0.12, 0.14, 0.77), "r_wrist": (0.09, 0.29, 0.79)},
    "crossed": {"r_elbow": (0.15, 0.05, 0.655), "r_wrist": (0.0, 0.115, 0.7),
                "l_elbow": (-0.15, 0.05, 0.655), "l_wrist": (0.0, 0.14, 0.675)},
    "pockets": {"r_elbow": (0.18, -0.05, 0.655), "r_wrist": (0.1, 0.03, 0.53),
                "l_elbow": (-0.18, -0.05, 0.655), "l_wrist": (-0.1, 0.03, 0.53)},
    "hips": {"r_elbow": (0.23, -0.03, 0.69), "r_wrist": (0.105, 0.02, 0.585),
             "l_elbow": (-0.23, -0.03, 0.69), "l_wrist": (-0.105, 0.02, 0.585)},
    "think": {"r_elbow": (0.1, 0.09, 0.665), "r_wrist": (0.03, 0.1, 0.82),
              "l_elbow": (-0.15, 0.05, 0.655), "l_wrist": (0.0, 0.12, 0.66)},
    "shocked": {"r_elbow": (0.17, 0.05, 0.66), "r_wrist": (0.13, 0.15, 0.79),
                "l_elbow": (-0.17, 0.05, 0.66), "l_wrist": (-0.13, 0.15, 0.79)},
    "walk": {"r_elbow": (0.135, -0.07, 0.66), "r_wrist": (0.14, -0.06, 0.5),
             "l_elbow": (-0.135, 0.05, 0.65), "l_wrist": (-0.13, 0.15, 0.53),
             "r_knee": (0.058, 0.1, 0.29), "r_ankle": (0.06, 0.13, 0.05),
             "l_knee": (-0.058, -0.03, 0.29), "l_ankle": (-0.06, -0.16, 0.09)},
    "run": {"r_elbow": (0.15, -0.14, 0.72), "r_wrist": (0.13, -0.04, 0.6),
            "l_elbow": (-0.15, 0.1, 0.7), "l_wrist": (-0.1, 0.2, 0.8),
            "r_knee": (0.058, 0.19, 0.4), "r_ankle": (0.06, 0.13, 0.2),
            "l_knee": (-0.058, -0.07, 0.29), "l_ankle": (-0.06, -0.26, 0.17)},
}
_LEAN = {"run": 14.0, "walk": 3.0, "point": 4.0, "shocked": -5.0}  # degrees the upper body tips forward
_UPPER = ("head", "neck", "waist", "r_shoulder", "r_elbow", "r_wrist", "l_shoulder", "l_elbow", "l_wrist")
_LIMBS = [(f"{s}_shoulder", f"{s}_elbow", f"{s}_wrist") for s in "rl"] + [(f"{s}_hip", f"{s}_knee", f"{s}_ankle") for s in "rl"]
POSES = tuple(_CHANGES)
NECK = 0.845  # height of the point cameras and balloons treat as the head's base


def limb_lengths(points):
    return [math.dist(points[p], points[q]) for a, b, c in _LIMBS for p, q in ((a, b), (b, c))]


def skeleton(height=1.7, pose="relaxed"):
    """{joint: (right, forward, up)} in metres, standing at the origin."""
    pts = {**_BASE, **_CHANGES.get(pose, {})}
    lengths = iter(limb_lengths(_BASE))
    for a, b, c in _LIMBS:  # keep each limb's direction, give it the standing figure's length
        old_b = pts[b]
        for p, q, src in ((a, b, pts[a]), (b, c, old_b)):
            want, d = next(lengths), math.dist(src, pts[q]) or 1.0
            pts[q] = tuple(pts[p][i] + (pts[q][i] - src[i]) * want / d for i in range(3))
    lean = math.radians(_LEAN.get(pose, 0.0))
    if lean:
        z0 = _BASE["r_hip"][2]
        for j in _UPPER:
            r, f, u = pts[j]
            pts[j] = (r, f * math.cos(lean) + (u - z0) * math.sin(lean), z0 + (u - z0) * math.cos(lean) - f * math.sin(lean))
    return {j: tuple(v * height for v in pts[j]) for j in JOINTS}


def to_world(point, x, y, z, facing):
    """A (right, forward, up) point in world space. Facing 0 looks toward -Y, as on the stage."""
    a = math.radians(facing)
    r, f, u = point
    return (x - r * math.cos(a) + f * math.sin(a), y - r * math.sin(a) - f * math.cos(a), z + u)


def head_base(height, pose):
    """Where cameras aim and balloon tails start from: the base of the head, following the lean."""
    lean = math.radians(_LEAN.get(pose, 0.0))
    z0 = _BASE["r_hip"][2]
    return (0.0, (NECK - z0) * math.sin(lean) * height, (z0 + (NECK - z0) * math.cos(lean)) * height)
