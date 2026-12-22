"""The designed manhwa head (TECH_GOALS.md goal 1), pure numpy, tested.

A realistic base head can pass every ratio and still not read as a drawn manhwa face: what makes
the drawn face is its outline. The outline is designed here once, as the front half-width of the
face at each height (shares of the head height H, measured from the chin up), and every head is
warped onto it:

  - a flat cheek plane from the temple down to the cheekbone,
  - a high, sharp jaw corner (about at the mouth, under the ear),
  - a straight line from the jaw corner to a narrow chin (the V of the drawn jaw).

Only the outer part of each slice moves (the eyes, nose and mouth keep their places), only in
front of the ears (the skull behind keeps its shape), and only below the eyes' upper half.
The jaw style and face width are sliders on top of the one design.

The neck gets its drawn structure too: the two tendons (sternocleidomastoid) from behind the ear
down to the notch between the collarbones, and an Adam's apple on men.

Positions: z up, the figure faces -y. All functions return per-vertex offsets.
"""
from __future__ import annotations

import numpy as np

# front outline per jaw style: (height above the chin, half-width), shares of the head height.
# The eye line is at 0.5 (head_fit puts it there). Above OUTLINE_TOP the skull is left alone.
JAWS = {
    # high corner, straight line to a narrow chin: the default manhwa jaw
    "sharp": ((0.0, 0.07), (0.05, 0.1), (0.27, 0.29), (0.4, 0.325), (0.5, 0.335), (0.6, 0.34)),
    # the corner a little lower and wider, a broad flat chin: the big tough guy
    "square": ((0.0, 0.085), (0.04, 0.11), (0.25, 0.31), (0.4, 0.33), (0.5, 0.335), (0.6, 0.34)),
    # a longer, narrower V (head_fit keeps the head size; the face only narrows)
    "long": ((0.0, 0.065), (0.05, 0.09), (0.3, 0.28), (0.4, 0.31), (0.5, 0.32), (0.6, 0.33)),
    # softer: the line from the corner to the chin bows out
    "round": ((0.0, 0.08), (0.05, 0.13), (0.15, 0.24), (0.27, 0.3), (0.4, 0.33), (0.5, 0.34), (0.6, 0.345)),
}
FACE_WIDTH = 0.93    # the default face width on the design (the drawn face is narrower than a real one)
OUTLINE_TOP = 0.66   # the design fades out between 0.6 and this height (the temples keep the skull)
# the skull above the face, per jaw style (all round the head, not only the face): a big man's skull
# is boxy, its sides running straight up and its top flatter, not a dome. Styles not listed keep
# their own skull.
SKULLS = {
    "square": ((0.75, 0.33), (0.85, 0.315), (0.92, 0.265), (0.97, 0.18), (1.0, 0.06)),
}
KEEP_INNER = 0.55    # the inner share of each slice that does not move (eyes, nose, mouth)


def jaw_style(spec):
    """The jaw from the spec: face.jaw if it names one, else words in the description, else sharp."""
    face = (spec or {}).get("face") or {}
    j = str(face.get("jaw") or "").lower()
    if j in JAWS:
        return j
    text = str((spec or {}).get("description") or "").lower()
    for word, style in (("square jaw", "square"), ("round face", "round"), ("soft face", "round"),
                        ("long face", "long")):
        if word in text:
            return style
    return "sharp"


def outline(style="sharp", face_width=1.0):
    """(heights, half-widths) of the designed front outline."""
    pts = np.array(JAWS.get(style, JAWS["sharp"]), float)
    return pts[:, 0], pts[:, 1] * float(face_width)


def _slice_half_width(ax, z, sel, edges):
    """Per band of `edges`, the slice's outer half-width (98th percentile of |x| of `sel`)."""
    out = np.full(len(edges) - 1, np.nan)
    for i in range(len(edges) - 1):
        b = sel & (z >= edges[i]) & (z < edges[i + 1])
        if b.sum() >= 4:
            out[i] = float(np.percentile(ax[b], 98))
    return out


def head_outline(V, sel, chin_z, H, centre_x, ear_y, style="sharp", face_width=1.0, keep=1.0, apply=None):
    """Offsets (N x 3) that warp the face onto the designed outline.
    V: positions; sel: the head's skin vertices without the ears (bool); chin_z, H: the chin's height
    and the head's height (`apply`: which vertices move, default `sel`; helpers that sit on the skin
    should move with it); centre_x: the face's centre line; ear_y: the ears' depth (only what is in
    front of the ears is the face). `keep` (0..1) scales the whole change (1 = the design).
    Returns (offsets, info)."""
    V = np.asarray(V, float)
    x = V[:, 0] - centre_x
    ax = np.abs(x)
    h = (V[:, 2] - chin_z) / H                    # height above the chin in heads
    hs, ws = outline(style, face_width)
    # the slices: from just below the chin to the top of the design
    edges = np.linspace(-0.02, OUTLINE_TOP, 35)
    front = sel & (V[:, 1] < ear_y + 0.05 * H)
    cur = _slice_half_width(ax / H, h, front, edges)
    mids = (edges[:-1] + edges[1:]) / 2
    ok = ~np.isnan(cur)
    if ok.sum() < 3:
        return np.zeros_like(V), {"skipped": "no face slices"}
    # smooth the measured outline a little (single stray vertices are not the outline)
    cur_s = np.interp(mids, mids[ok], cur[ok])
    cur_s = np.convolve(np.pad(cur_s, 1, mode="edge"), np.ones(3) / 3, mode="valid")
    new = _remap(ax, h, H, mids, cur_s, hs, ws)
    # where it applies: the face (in front of the ears, fading out behind them), from under the chin
    # to the top of the design (fading out above the cheekbones)
    depth_w = np.clip((ear_y + 0.08 * H - V[:, 1]) / (0.12 * H), 0, 1)
    up_w = np.clip((OUTLINE_TOP - h) / (OUTLINE_TOP - 0.6), 0, 1)
    down_w = np.clip((h + 0.1) / 0.1, 0, 1)
    w = (sel if apply is None else apply) * depth_w * up_w * down_w * float(keep)
    D = np.zeros_like(V)
    D[:, 0] = np.sign(x) * (new - ax) * w
    # the skull above, all round the head, for the styles that design it
    if style in SKULLS:
        top = (sel if apply is None else apply)
        sk = np.array(((0.6, float(np.interp(0.6, hs, ws))),) + SKULLS[style], float)
        e2 = np.linspace(0.56, 1.0, 23)
        cur2 = _slice_half_width(ax / H, h, sel, e2)
        m2 = (e2[:-1] + e2[1:]) / 2
        ok2 = ~np.isnan(cur2)
        if ok2.sum() >= 3:
            c2 = np.interp(m2, m2[ok2], cur2[ok2])
            c2 = np.convolve(np.pad(c2, 1, mode="edge"), np.ones(3) / 3, mode="valid")
            new2 = _remap(ax, h, H, m2, c2, sk[:, 0], sk[:, 1])
            w2 = top * np.clip((h - 0.6) / (OUTLINE_TOP - 0.6), 0, 1) * (h < 1.02) * float(keep)
            D[:, 0] += np.sign(x) * (new2 - ax) * w2
    # (the underside of the jaw is in the same slices, so it follows the new edge)
    info = {"style": style, "face_width": face_width,
            "jaw_corner_half_width": round(float(np.interp(0.27, hs, ws)), 3),
            "chin_half_width": round(float(ws[0]), 3),
            "most_moved_cm": round(float(np.abs(D[:, 0]).max()) * 100, 2)}
    return D, info


def _remap(ax, h, H, mids, cur, hs, ws):
    """New |x| per vertex: each slice's outer part moved so its edge lands on the design (hs, ws), its
    inner part (the features) kept."""
    c = np.interp(h, mids, cur) * H               # the current outer half-width at each vertex height
    t = np.interp(h, hs, ws) * H                  # the designed one
    r0 = np.minimum(KEEP_INNER, 0.8 * t / np.maximum(c, 1e-9))
    inner = r0 * c
    r = ax / np.maximum(c, 1e-9)
    return np.where(r <= r0, ax, inner + (ax - inner) * (t - inner) / np.maximum(c - inner, 1e-9))


def _seg_dist(P, a, b):
    """Distance of points P to the segment a-b, and the position along it (0..1)."""
    ab = b - a
    t = np.clip(((P - a) @ ab) / max(float(ab @ ab), 1e-12), 0, 1)
    return np.linalg.norm(P - (a + t[:, None] * ab), axis=1), t


def neck_detail(V, sel, chin_z, H, centre_x, centre_y, ear_y, neck_half, notch_z, male=True, strength=1.0):
    """Offsets (N x 3): the neck's drawn structure, pushed out from the neck's axis.
    The tendons run from behind each ear (under the skull) to either side of the notch between the
    collarbones; the Adam's apple sits on the front of the throat about a quarter of a head under
    the chin (men). `sel`: the body skin of the neck region (bool). Returns (offsets, info)."""
    V = np.asarray(V, float)
    D = np.zeros_like(V)
    radial = V[:, :2] - np.array([centre_x, centre_y])
    rn = np.linalg.norm(radial, axis=1, keepdims=True)
    out2 = radial / np.maximum(rn, 1e-9)
    bump = np.zeros(len(V))
    tendons = []
    for s in (-1.0, 1.0):
        top = np.array([centre_x + s * neck_half * 0.95, ear_y + 0.02 * H, chin_z + 0.05 * H])
        low = np.array([centre_x + s * 0.06 * H, centre_y - neck_half * 0.95, notch_z])
        d, t = _seg_dist(V, top, low)
        # a ridge: strongest in its middle, thinning to its ends; wider low where it meets the notch
        sigma = (0.045 + 0.02 * t) * H
        amp = 0.022 * H * np.sin(np.pi * np.clip(t * 0.9 + 0.08, 0, 1)) ** 0.7
        bump = np.maximum(bump, amp * np.exp(-(d / sigma) ** 2))
        tendons.append([top.round(3).tolist(), low.round(3).tolist()])
    if male:
        apple = np.array([centre_x, centre_y - neck_half * 1.02, chin_z - 0.22 * H])
        d = np.linalg.norm((V - apple) * np.array([1.0, 1.0, 0.7]), axis=1)
        bump = np.maximum(bump, 0.008 * H * np.exp(-(d / (0.04 * H)) ** 2))
    bump *= sel * float(strength)
    D[:, :2] = out2 * bump[:, None]
    return D, {"tendons": tendons, "adams_apple": bool(male), "most_cm": round(float(bump.max()) * 100, 2)}
