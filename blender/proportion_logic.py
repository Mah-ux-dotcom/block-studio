"""Measure a character's proportions against the manhwa targets in TECH_GOALS.md (pure numpy, tested).

Input: the rest-pose body vertices (z up, the figure faces -y) and the base mesh's vertex-group
weights by name (MPFB: head, jaw, neck01..03, upperarm01.L, genitals, body, ...). Every measure is
a share of the figure's own head, so it works for any height and build.
"""
from __future__ import annotations

import numpy as np

# targets by body type: (low, high); see TECH_GOALS.md goal 1. Shoulders in head heights: the classic
# ideal male is about 2, a heroic build about 2.3 to 2.5
TARGETS = {
    "balanced": {"heads_tall": (8.0, 8.5), "eye_line": (0.48, 0.52), "face_below_eyes": (0.48, 0.52),
                 "neck_over_head": (0.55, 0.75), "shoulders_heads": (2.0, 2.3), "crotch_share": (0.0, 0.5)},
    "lean": {"heads_tall": (8.0, 8.5), "eye_line": (0.48, 0.52), "face_below_eyes": (0.48, 0.52),
             "neck_over_head": (0.55, 0.7), "shoulders_heads": (1.9, 2.1), "crotch_share": (0.0, 0.5)},
    "big": {"heads_tall": (7.75, 8.0), "eye_line": (0.48, 0.52), "face_below_eyes": (0.48, 0.52),
            "neck_over_head": (0.55, 1.0), "shoulders_heads": (2.4, 2.8), "crotch_share": (0.0, 0.5)},
}
# where inside each range the fit aims
AIM = {"lean": {"heads_tall": 8.35}, "balanced": {"heads_tall": 8.2}, "big": {"heads_tall": 7.9}}
# (shoulders: AIM_SHOULDERS below)

LEAN_WORDS = ("lean", "slim", "slender", "wiry", "skinny", "lanky")
BIG_WORDS = ("hulking", "massive", "huge", "giant", "enormous", "colossal", "stocky", "burly", "big", "heavy",
             "heavyset", "bulky", "brawny")


def body_type(spec):
    """"lean", "balanced" or "big": spec["bodyType"] when set, else from the description's words, else
    from the build numbers (weight 0.7 or more with muscle 0.9 or more is big)."""
    spec = spec or {}
    bt = str(spec.get("bodyType") or "").lower()
    if bt in TARGETS:
        return bt
    import re
    words = set(re.findall(r"[a-z]+", str(spec.get("description") or "").lower()))
    if words & set(BIG_WORDS):
        return "big"
    if words & set(LEAN_WORDS):
        return "lean"
    if float(spec.get("weight", 0.5)) >= 0.7 and float(spec.get("muscle", 0.5)) >= 0.9:
        return "big"
    return "balanced"


def _w(groups, *names):
    out = None
    for n in names:
        g = groups.get(n)
        if g is None:
            continue
        out = np.asarray(g, float) if out is None else out + np.asarray(g, float)
    return out


def _span_x(V, sel):
    return float(np.ptp(V[sel, 0])) if sel.any() else 0.0


def shoulder_span(V, body, shoulder_z, H):
    """Width across the deltoids: the body's widest point in a band around the shoulder joints
    (a little below them and up to the top of the shoulder; lower down the A-pose arms flare out)."""
    band = body & (V[:, 2] > shoulder_z - 0.1 * H) & (V[:, 2] < shoulder_z + 0.25 * H)
    return _span_x(V, band)


AIM_SHOULDERS = {"lean": 2.0, "balanced": 2.15, "big": 2.6}


def measure(V, groups, eye_z, chin_z, shoulder_z=None):
    """Proportions of a rest-pose body. `eye_z` and `chin_z`: heights of the eye line and the chin tip
    (face_logic.Frame / find_chin give them). Returns a dict of measures (shares of the head)."""
    V = np.asarray(V, float)
    body = _w(groups, "body")
    body = body > 0.5 if body is not None else np.ones(len(V), bool)
    head = _w(groups, "head", "jaw")
    head_sel = body & (head > 0.5) if head is not None else body
    crown = float(V[head_sel, 2].max())
    H = crown - chin_z
    top, bottom = float(V[body, 2].max()), float(V[body, 2].min())
    out = {"head_height": H, "height": top - bottom, "heads_tall": (top - bottom) / H,
           "eye_line": (crown - eye_z) / H, "face_below_eyes": (eye_z - chin_z) / H}
    # head width at the temples (above the ears)
    band = head_sel & (np.abs(V[:, 2] - (eye_z + 0.25 * (crown - eye_z))) < 0.04 * H)
    head_w = _span_x(V, band)
    out["head_width"] = head_w / H
    # neck: the middle of the column (its base flares into the traps)
    neck = _w(groups, "neck01", "neck02", "neck03")
    if neck is not None and head_w > 0:
        ns = body & (neck > 0.5)
        if ns.any():
            z0, z1 = V[ns, 2].min(), V[ns, 2].max()
            mid = ns & (np.abs(V[:, 2] - (z0 + 0.6 * (z1 - z0))) < 0.05 * H)
            out["neck_over_head"] = _span_x(V, mid) / head_w
    # shoulders: across the deltoids, at the shoulder joints' height
    if shoulder_z is not None:
        out["shoulders_heads"] = shoulder_span(V, body, shoulder_z, H) / H
    # crotch: the lowest body point on the centre plane above the knees (between the legs there is none)
    span = top - bottom
    centre = body & (np.abs(V[:, 0]) < 0.004 * span) & (V[:, 2] > bottom + 0.3 * span)
    if centre.any():
        out["crotch_share"] = (float(V[centre, 2].min()) - bottom) / span
    return {k: round(float(v), 4) for k, v in out.items()}


def check(measures, body_type="balanced"):
    """[(name, value, (low, high), ok)] for every target the measures have."""
    rows = []
    for k, (lo, hi) in TARGETS.get(body_type, TARGETS["balanced"]).items():
        if k in measures:
            v = measures[k]
            rows.append((k, v, (lo, hi), lo <= v <= hi))
    return rows


def head_fit(V, head_w, pivot, eye_z, chin_z, crown_z, height, heads=8.2, eye_line=0.5, most=1.35):
    """Offsets (N x 3) that give a figure the manhwa head: sized so the body is `heads` heads tall, and
    with the eye line at `eye_line` of the head (the cranium above the eyes and the face below them
    are stretched or shortened in height, meeting at the eye line). `head_w` (0..1 per vertex): how
    much each vertex moves with the head (the neck blends); `pivot`: the top of the neck, which stays.
    Returns (offsets, info)."""
    V = np.asarray(V, float)
    w = np.clip(np.asarray(head_w, float), 0, 1)
    H = crown_z - chin_z
    if H <= 0 or height <= 0:
        return np.zeros_like(V), {"skipped": "no head"}
    # 1. the eye line: piecewise vertical scale about the eyes, total head height kept
    up, low = crown_z - eye_z, eye_z - chin_z
    a = (eye_line * H) / max(up, 1e-6)
    b = ((1 - eye_line) * H) / max(low, 1e-6)
    dz = V[:, 2] - eye_z
    z1 = eye_z + np.where(dz >= 0, dz * a, dz * b)
    P = V.copy()
    P[:, 2] = V[:, 2] + (z1 - V[:, 2]) * w
    # 2. size: the head grows (or shrinks) about the neck top so the figure is `heads` heads tall. The
    # crown rises with it, so solve k * H * heads = height + (k - 1) * (crown - pivot_z) for k
    rise = crown_z - float(pivot[2])
    k = (height - rise) / max(H * heads - rise, 1e-6)
    k = float(np.clip(k, 1 / most, most))
    P = P + (P - np.asarray(pivot, float)) * (k - 1.0) * w[:, None]
    return P - V, {"head_scale": round(k, 3), "eye_stretch": [round(float(a), 3), round(float(b), 3)]}
