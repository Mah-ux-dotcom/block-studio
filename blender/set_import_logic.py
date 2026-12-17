"""Decisions for imported backgrounds (bpy-free, tested).

Imported scenes come from anywhere (Sketchfab, BlenderKit, Poly Haven, CGTrader, a modeller's .blend)
in any unit and with the floor anywhere. These helpers pick the model file in a download, the unit
scale, the floor level from ray hits, and the camera from clear distances measured in Blender.
"""
from __future__ import annotations

import math
import os
import re

MODEL_PRIORITY = (".blend", ".glb", ".gltf", ".fbx", ".obj", ".usdz", ".usdc", ".usda", ".usd", ".dae")


def main_model(paths):
    """The file to import from a download: the best format, then the biggest file of it.
    Skips Blender's backup files (.blend1) and anything inside __MACOSX."""
    best = None
    for p in paths:
        low = p.lower().replace("\\", "/")
        if "__macosx/" in low:
            continue
        ext = os.path.splitext(low)[1]
        if ext not in MODEL_PRIORITY:
            continue
        rank = MODEL_PRIORITY.index(ext)
        size = os.path.getsize(p) if os.path.exists(p) else 0
        key = (rank, -size)
        if best is None or key < best[0]:
            best = (key, p)
    return best[1] if best else None


def unit_scale(dims, declared=None):
    """Metres per model unit. Rooms are 2-60 m and towns a few hundred: a model whose largest side
    is thousands of units was made in millimetres, hundreds-plus in centimetres; tiny ones in decimetres
    or as a miniature (scaled to a 10 m room)."""
    if declared:
        return float(declared)
    m = max(dims) if dims else 0.0
    if m <= 0:
        return 1.0
    if m > 4000:
        return 0.001
    if m > 400:
        return 0.01
    if m < 0.6:
        return 10.0 / m
    return 1.0


def floor_level(heights, step=0.05):
    """Floor height from downward ray hits on a grid: the height most rays hit (the main floor; tables,
    beds and beams hit higher, a few holes, outside strips or stairs lower). Ties go to the lower one."""
    hs = sorted(h for h in heights if h is not None and math.isfinite(h))
    if not hs:
        return 0.0
    bins = {}
    for h in hs:
        bins.setdefault(round(h / step), []).append(h)
    key = max(sorted(bins), key=lambda k: len(bins[k]) + len(bins.get(k + 1, [])))
    group = bins[key] + bins.get(key + 1, [])
    return sum(group) / len(group)


def pick_focus(points, centre, max_reach=10.0):
    """The most open floor point: points are (x, y, z, [clear distances at head height]); the one with the
    longest clear views (capped at max_reach), a little toward the model centre on ties. Returns (x, y, z)."""
    if not points:
        return centre[0], centre[1], 0.0
    def score(p):
        open_ = sum(min(d, max_reach) for d in p[3]) / max(1, len(p[3]))
        return open_ - 0.02 * math.hypot(p[0] - centre[0], p[1] - centre[1])
    best = max(points, key=score)
    return best[0], best[1], best[2]


def pick_camera(clear, ideal=5.0):
    """clear: {yaw_degrees: clear distance in metres from the focus}. The direction whose clear
    distance is closest to `ideal` (never past it), ties toward yaw 0 (the model's front, -Y)."""
    if not clear:
        return 0.0, ideal
    def score(item):
        yaw, d = item
        return (-min(d, ideal), abs(((yaw + 180) % 360) - 180))
    yaw, d = min(clear.items(), key=score)
    return yaw, max(1.6, min(d, ideal) - 0.3)


def spots_near(walkable, focus, n=4, gap=0.9):
    """Character spots: the focus first, then walkable points about `gap` apart around it."""
    out = [focus]
    for p in sorted(walkable, key=lambda p: (p[0] - focus[0]) ** 2 + (p[1] - focus[1]) ** 2):
        if len(out) >= n:
            break
        if all((p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2 >= gap * gap for q in out):
            out.append(p)
    return out


def slug(text):
    s = re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")
    return s[:48] or "set"
