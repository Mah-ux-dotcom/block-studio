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
                 "neck_over_jaw": (0.7, 0.82), "shoulders_heads": (2.3, 2.6), "crotch_share": (0.0, 0.5)},
    "lean": {"heads_tall": (8.0, 8.5), "eye_line": (0.48, 0.52), "face_below_eyes": (0.48, 0.52),
             "neck_over_jaw": (0.66, 0.78), "shoulders_heads": (2.2, 2.4), "crotch_share": (0.0, 0.5)},
    "big": {"heads_tall": (7.75, 8.0), "eye_line": (0.48, 0.52), "face_below_eyes": (0.48, 0.52),
            "neck_over_jaw": (0.74, 0.88), "shoulders_heads": (2.6, 3.0), "crotch_share": (0.0, 0.5)},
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


NECK_PROBE = 0.12  # where the neck is measured: this share of a head below the chin (just under the jaw)
JAW_PROBE = 0.26   # where the jaw is measured: this share of a head above the chin (the jaw corners)
# per body type: the neck column's width (share of the JAW's width: the neck always sits inside the
# jaw line, so the jaw reads in front and side views), its depth front to back (share of its width),
# and how far below the chin the traps start their slope to the shoulders (share of a head)
AIM_NECK = {"lean": (0.72, 1.05, 0.32), "balanced": (0.76, 1.05, 0.3), "big": (0.8, 1.0, 0.27)}
AIM_SHOULDERS = {"lean": 2.3, "balanced": 2.45, "big": 2.8}


def jaw_span(V, head_sel, chin_z, H, front_y=None):
    """Width across the jaw corners: the head's x-span (no ears) about a quarter of a head above the chin,
    only in front of `front_y` (the ears' depth: the face, not the skull and nape behind it)."""
    band = head_sel & (np.abs(V[:, 2] - (chin_z + JAW_PROBE * H)) < 0.03 * H)
    if front_y is not None:
        band &= V[:, 1] < front_y
    return _span_x(V, band)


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
    # neck: its width just under the jaw, against the jaw's width (and the head's, for reference)
    ears = _w(groups, "ears")
    front_y = float(V[ears > 0.5, 1].mean()) if ears is not None and (ears > 0.5).any() else None
    jaw_w = jaw_span(V, body & (V[:, 2] > chin_z) & ((ears < 0.5) if ears is not None else True), chin_z, H,
                     front_y)
    out["jaw_width"] = jaw_w / H
    sl = body & (np.abs(V[:, 2] - (chin_z - NECK_PROBE * H)) < 0.012 * H)
    if sl.any() and head_w > 0 and jaw_w > 0:
        out["neck_over_head"] = _span_x(V, sl) / head_w
        out["neck_over_jaw"] = _span_x(V, sl) / jaw_w
        out["neck_depth"] = float(np.ptp(V[sl, 1])) / _span_x(V, sl)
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


def neck_shape(V, head_half, chin_z, H, shoulder_z, shoulder_half, neck_ratio=0.6, trap_top=0.45,
               lower=0.3, centre_x=0.0, centre_y=None, depth=None, min_slope=0.3, skin=None):
    """Offsets (N x 3) that give the neck the body type's proportions (TECH_GOALS.md goal 1):
      the column from the chin down to the top of the traps is set (narrowed or widened) to `neck_ratio` of `head_half`
      (pass the jaw's half-width) sideways, and front to back to `depth` times its new width (or by
      0.6 of the sideways change), and the traps above a straight slope from
      the neck (`trap_top` heads below the chin) out to the shoulder point are lowered onto it (keeping
      `lower` of their height above it). The face above the chin is not touched.
    `skin`: which vertices are the body's skin (bool); only they are measured (MPFB's hidden helper
      geometry around the neck would read as a wider neck), all of them move.
    Returns (offsets, info)."""
    V = np.asarray(V, float)
    skin = np.ones(len(V), bool) if skin is None else np.asarray(skin, bool)
    x = V[:, 0] - centre_x
    z = V[:, 2]
    ax = np.abs(x)
    want = neck_ratio * head_half
    z_t = chin_z - trap_top * H
    D = np.zeros_like(V)
    if centre_y is None:
        sl = skin & (np.abs(z - (chin_z - 0.2 * H)) < 0.02 * H) & (ax < head_half)
        centre_y = float((V[sl, 1].max() + V[sl, 1].min()) / 2) if sl.any() else 0.0
    # 1. the column: per slice, its half-width scaled toward `want`
    fade_top = np.clip((chin_z - z) / (0.08 * H), 0, 1)            # nothing at the chin and above
    zone = (z < chin_z) & (z > shoulder_z - 0.05 * H)
    bins = np.linspace(shoulder_z - 0.05 * H, chin_z, 25)
    scale = np.ones(len(bins) - 1)
    dscale = np.ones(len(bins) - 1)
    yc = np.full(len(bins) - 1, centre_y)
    for i in range(len(bins) - 1):
        b = skin & zone & (z >= bins[i]) & (z < bins[i + 1]) & (ax < max(want * 3.0, head_half * 1.2))
        if b.sum() < 4:
            continue
        half = float(np.percentile(ax[b], 97))
        # a thin neck widens (a stalk under a drawn jaw reads wrong too), a thick one narrows
        scale[i] = float(np.clip(want / max(half, 1e-6), 0.3, 1.3))
        if depth is not None:
            # the column's own front-to-back extent near the centre line (not the traps beside it)
            inner = b & (ax < want * 1.2)
            if inner.sum() >= 4:
                lo, hi = np.percentile(V[inner, 1], [3, 97])
                yc[i] = (lo + hi) / 2
                dscale[i] = float(np.clip(depth * 2 * want / max(hi - lo, 1e-6), 0.3, 1.2))
    mids = (bins[:-1] + bins[1:]) / 2

    def sm(a):
        return np.convolve(np.pad(a, 2, mode="edge"), np.ones(5) / 5, mode="valid")
    scale = sm(scale)
    sv = np.interp(z, mids, scale)
    # the column ends where the traps begin: below z_t only the inner part (the neck) narrows
    col = zone * fade_top * np.where(z >= z_t, 1.0, np.clip(1 - (z_t - z) / (0.15 * H), 0, 1))
    k = 1 - (1 - sv) * col
    D[:, 0] = x * (k - 1)
    if depth is None:
        D[:, 1] = (V[:, 1] - centre_y) * ((1 - (1 - sv) * 0.6 * col) - 1)
    else:
        dv = np.interp(z, mids, sm(dscale))
        yv = np.interp(z, mids, sm(yc))
        D[:, 1] = (V[:, 1] - yv) * (-(1 - dv) * col)
    # 2. the traps: the slope from the neck's side at z_t to the top of the shoulder (the body's own
    # surface over the deltoid, so the shoulders keep their height and don't droop)
    end_x = 0.8 * shoulder_half
    top_band = skin & (np.abs(ax - end_x) < 0.04 * H) & (z < chin_z - 0.25 * H) & (z > shoulder_z - 0.3 * H)
    end_z = float(z[top_band].max()) if top_band.any() else shoulder_z
    run = max(end_x - want, 1e-6)
    # the traps slope down to the shoulder (a drawn trap line falls about 1 in 3), never flat
    end_z = min(end_z, z_t - 0.05 * H, z_t - min_slope * run)
    t = np.clip((ax - want) / run, 0, 1)
    slope = z_t - t * (z_t - end_z)
    above = (z > slope) & (ax > want * 0.9) & (ax < end_x) & (z < chin_z) & (z > shoulder_z - 0.1 * H)
    side_fade = np.clip((ax - want * 0.9) / (0.15 * H), 0, 1) * np.clip((end_x - ax) / (0.1 * H), 0, 1)
    dz = np.where(above, (slope - z) * (1 - lower) * side_fade, 0.0)
    D[:, 2] = dz
    return D, {"neck_ratio": neck_ratio, "column_min_scale": round(float(scale.min()), 3),
               "depth_min_scale": round(float(dscale.min()), 3),
               "traps_lowered_cm": round(float(-dz.min()) * 100, 1)}
