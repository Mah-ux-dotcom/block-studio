"""Muscle map of the comic figure: where one muscle meets the next (runs inside Blender for sculpt()).

The map is written once on a reference body, as pen strokes seen from the front (F) or the back (B), in
metres, for the left half. Every stroke is pinned to the skin (triangle + position in it), so it follows
any build and any pose. The same strokes carve the surface, which gives the shadows their shape, and are
inked later as the crease lines.  weight: how heavy the crease is, 0..1.
"""
from __future__ import annotations

import numpy as np

# (view, weight, hatch, points)   hatch: short pen strokes along the crease, on its lower/outer side
STROKES = {
    "sternum": ("F", 0.55, 0, [(0, 1.625), (0, 1.55), (0, 1.47)]),
    "pec": ("F", 1.0, 1, [(0.008, 1.468), (0.045, 1.452), (0.1, 1.452), (0.16, 1.47), (0.22, 1.505), (0.275, 1.552)]),
    "pec_delt": ("F", 0.8, 1, [(0.29, 1.565), (0.272, 1.6), (0.243, 1.633), (0.2, 1.655)]),
    "clavicle": ("F", 0.6, 0, [(0.022, 1.65), (0.07, 1.664), (0.14, 1.672), (0.21, 1.668)]),
    "alba": ("F", 0.75, 0, [(0, 1.452), (0, 1.36), (0, 1.27), (0, 1.17)]),
    "abs1": ("F", 0.7, 0, [(0.008, 1.398), (0.035, 1.392), (0.066, 1.4)]),
    "abs2": ("F", 0.7, 0, [(0.008, 1.34), (0.036, 1.335), (0.07, 1.341)]),
    "abs3": ("F", 0.6, 0, [(0.008, 1.28), (0.036, 1.276), (0.07, 1.281)]),
    "rectus": ("F", 0.75, 1, [(0.07, 1.44), (0.077, 1.38), (0.08, 1.31), (0.076, 1.23), (0.056, 1.15)]),
    "rib1": ("F", 0.55, 1, [(0.098, 1.42), (0.125, 1.408), (0.152, 1.424)]),
    "rib2": ("F", 0.5, 1, [(0.094, 1.384), (0.12, 1.371), (0.144, 1.386)]),
    "rib3": ("F", 0.45, 1, [(0.092, 1.346), (0.114, 1.334), (0.134, 1.347)]),
    "groin": ("F", 0.8, 1, [(0.158, 1.225), (0.132, 1.186), (0.095, 1.145), (0.055, 1.1)]),
    "neck": ("F", 0.7, 0, [(0.016, 1.655), (0.034, 1.695), (0.05, 1.74)]),
    "trap_front": ("F", 0.45, 0, [(0.052, 1.695), (0.085, 1.682), (0.13, 1.682)]),
    "delt_front": ("F", 0.85, 1, [(0.29, 1.565), (0.33, 1.538), (0.368, 1.518), (0.402, 1.52)]),
    "biceps_out": ("F", 0.7, 1, [(0.402, 1.512), (0.428, 1.468), (0.452, 1.428)]),
    "biceps_in": ("F", 0.7, 1, [(0.325, 1.5), (0.362, 1.458), (0.402, 1.42), (0.43, 1.402)]),
    "elbow": ("F", 0.55, 0, [(0.436, 1.41), (0.455, 1.395), (0.478, 1.4)]),
    "fore_out": ("F", 0.6, 1, [(0.478, 1.42), (0.508, 1.378), (0.545, 1.33), (0.575, 1.3)]),
    "fore_in": ("F", 0.45, 0, [(0.462, 1.372), (0.5, 1.338), (0.545, 1.302)]),
    "spine": ("B", 1.0, 1, [(0, 1.72), (0, 1.6), (0, 1.45), (0, 1.3), (0, 1.18)]),
    "trap": ("B", 0.8, 1, [(0.012, 1.355), (0.042, 1.43), (0.08, 1.5), (0.125, 1.555)]),
    "scapula": ("B", 0.85, 1, [(0.098, 1.505), (0.086, 1.55), (0.1, 1.605), (0.15, 1.632)]),
    "teres": ("B", 0.85, 1, [(0.1, 1.505), (0.155, 1.505), (0.215, 1.527), (0.268, 1.555)]),
    "infra": ("B", 0.6, 1, [(0.13, 1.56), (0.195, 1.575), (0.255, 1.585)]),
    "rear_delt": ("B", 0.9, 1, [(0.17, 1.635), (0.225, 1.612), (0.275, 1.58), (0.33, 1.545), (0.37, 1.525), (0.405, 1.53)]),
    "lat": ("B", 0.9, 1, [(0.195, 1.43), (0.15, 1.36), (0.098, 1.285), (0.04, 1.205)]),
    "lat_rib1": ("B", 0.45, 1, [(0.15, 1.45), (0.115, 1.425), (0.08, 1.418)]),
    "lat_rib2": ("B", 0.4, 1, [(0.128, 1.395), (0.095, 1.37), (0.062, 1.365)]),
    "erector": ("B", 0.7, 1, [(0.05, 1.33), (0.054, 1.26), (0.045, 1.185)]),
    "triceps": ("B", 0.8, 1, [(0.352, 1.5), (0.392, 1.455), (0.418, 1.428), (0.442, 1.44), (0.438, 1.478), (0.418, 1.512)]),
    "tri_split": ("B", 0.55, 0, [(0.35, 1.545), (0.388, 1.5), (0.415, 1.46)]),
    "fore_back": ("B", 0.6, 1, [(0.47, 1.41), (0.51, 1.37), (0.555, 1.322), (0.59, 1.29)]),
}
# muscle bellies: (view, x, z, radius, height) — pushed out so the forms are round between the creases
BELLIES = [
    ("F", 0.13, 1.535, 0.085, 0.012), ("F", 0.33, 1.6, 0.06, 0.014), ("F", 0.385, 1.475, 0.042, 0.013), ("F", 0.52, 1.385, 0.045, 0.010),
    ("F", 0.037, 1.425, 0.024, 0.007), ("F", 0.038, 1.367, 0.024, 0.008), ("F", 0.038, 1.308, 0.024, 0.007), ("F", 0.036, 1.23, 0.04, 0.004),
    ("F", 0.125, 1.39, 0.018, 0.005), ("F", 0.12, 1.352, 0.018, 0.005), ("F", 0.115, 1.25, 0.045, 0.006),
    ("B", 0.05, 1.6, 0.05, 0.008), ("B", 0.17, 1.55, 0.045, 0.012), ("B", 0.15, 1.455, 0.06, 0.014), ("B", 0.33, 1.585, 0.05, 0.014),
    ("B", 0.03, 1.25, 0.03, 0.007), ("B", 0.385, 1.49, 0.035, 0.012), ("B", 0.075, 1.69, 0.045, 0.012), ("B", 0.52, 1.395, 0.04, 0.008),
]


def dense(points, step=0.004):
    """A smooth curve (Catmull-Rom) through the points, about `step` metres apart."""
    p = np.array(points, dtype=np.float64)
    q = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    out = []
    for i in range(1, len(q) - 2):
        a, b, c, d = q[i - 1:i + 3]
        n = max(2, int(np.linalg.norm(c - b) / step))
        for t in np.linspace(0, 1, n, endpoint=False):
            out.append(0.5 * ((2 * b) + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    out.append(p[-1])
    return np.array(out)


def pin(tree, view, pts, side):
    """Pins (face index, position) where strokes drawn from the front or back land on the skin."""
    from mathutils import Vector  # type: ignore
    out = []
    for x, z in pts:
        y, d = (-3.0, 1.0) if view == "F" else (3.0, -1.0)
        hit, _, face, _ = tree.ray_cast(Vector((x * side, y, z)), Vector((0, d, 0)))
        if hit is not None:
            out.append((face, np.array(hit)))
    return out


def sculpt(co, no, tree, amount=1.0):
    """Carve the creases and round the bellies. co, no: vertex positions and normals (N x 3).
    -> (new positions, {stroke name.side: [(face, point)]})."""
    from mathutils.kdtree import KDTree  # type: ignore
    pins, points, weights = {}, [], []
    for name, (view, weight, _, pts) in STROKES.items():
        for side in ((1,) if pts[0][0] == 0 and pts[-1][0] == 0 else (1, -1)):
            hits = pin(tree, view, dense(pts), side)
            if len(hits) < 3:
                continue
            pins[f"{name}.{'L' if side > 0 else 'R'}"] = hits
            n = len(hits)
            for i, (_, p) in enumerate(hits):
                points.append(p)
                weights.append(weight * min(1.0, 0.35 + 2.6 * min(i, n - 1 - i) / n))
    kd = KDTree(len(points))
    for i, p in enumerate(points):
        kd.insert(p, i)
    kd.balance()
    push = np.zeros(len(co))
    for v in range(len(co)):
        _, i, d = kd.find(co[v])
        if d < 0.05:
            push[v] = weights[i] * (-0.0085 * np.exp(-(d / 0.0075) ** 2) + 0.0035 * np.exp(-((d - 0.021) / 0.012) ** 2))
    for view, x, z, r, h in BELLIES:
        for side in (1, -1):
            hits = pin(tree, view, [(x, z)], side)
            if hits:
                d = np.linalg.norm(co - hits[0][1], axis=1)
                push += h * np.exp(-(d / r) ** 2) * (d < r * 3)
    return co + no * (push * amount)[:, None], pins
