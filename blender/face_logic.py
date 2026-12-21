"""Drawn-face sculpt: reshape a realistic head into the manhwa face's planes (pure numpy, bpy-free).

The target faces are drawn with few, clean planes: a smooth face without the folds and bumps of a
real one, flat cheeks running from the cheekbone straight down to the jaw corner below the ear, and
a sharp jaw: the underside of the jaw is a near-horizontal ledge from the chin back to the corner,
so a clean line separates face and neck from most angles (Line Art draws it as a contour).

`comic_face` returns per-vertex offsets for a MakeHuman/MPFB base mesh; it works for any head: every
measure is a share of the head's own size, found from landmarks (eyes, chin, jaw pivot, neck).
Frame: z up, the face looks along `forward` (MPFB: -y).
"""
from __future__ import annotations

import numpy as np


def smoothstep(e0, e1, x):
    t = np.clip((np.asarray(x, np.float64) - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def neighbours(n, edges):
    """(src, dst) arrays of directed edges and each vertex's degree, for Laplacian smoothing."""
    e = np.asarray(edges, np.int64)
    src = np.concatenate([e[:, 0], e[:, 1]])
    dst = np.concatenate([e[:, 1], e[:, 0]])
    deg = np.bincount(src, minlength=n).astype(np.float64)
    return src, dst, deg


def taubin(V, edges, weight, iterations=12, lam=0.5, mu=-0.53):
    """Smooth the surface where `weight` > 0 without shrinking it (Taubin lambda/mu): folds, bumps
    and small dents go, the overall form stays. Returns new positions."""
    V = np.asarray(V, np.float64).copy()
    src, dst, deg = neighbours(len(V), edges)
    w = np.clip(np.asarray(weight, np.float64), 0, 1)[:, None]
    has = deg > 0
    for _ in range(iterations):
        for k in (lam, mu):
            avg = np.zeros_like(V)
            np.add.at(avg, src, V[dst])
            avg[has] /= deg[has, None]
            lap = np.where(has[:, None], avg - V, 0.0)
            V = V + k * w * lap
    return V


def smooth_field(x, edges, where, iterations=10):
    """A per-vertex value averaged with its mesh neighbours (only where `where`), so a displacement
    made band by band or region by region has no steps."""
    x = np.asarray(x, np.float64).copy()
    src, dst, deg = neighbours(len(x), edges)
    m = np.asarray(where, bool) & (deg > 0)
    for _ in range(iterations):
        acc = np.zeros_like(x)
        np.add.at(acc, src, x[dst])
        avg = np.where(deg > 0, acc / np.maximum(deg, 1), x)
        x = np.where(m, 0.5 * x + 0.5 * avg, x)
    return x


class Frame:
    """Head landmarks and a local frame: a (to the head's left/right), f (forward), z (up)."""

    def __init__(self, eye_l, eye_r, chin, pivot, neck, forward=(0.0, -1.0, 0.0)):
        self.eye_l, self.eye_r = np.asarray(eye_l, float), np.asarray(eye_r, float)
        self.eyes = (self.eye_l + self.eye_r) / 2
        self.chin, self.pivot, self.neck = np.asarray(chin, float), np.asarray(pivot, float), np.asarray(neck, float)
        f = np.asarray(forward, float)
        f[2] = 0
        self.f = f / np.linalg.norm(f)
        self.z = np.array([0.0, 0.0, 1.0])
        self.a = np.cross(self.f, self.z)
        self.size = float(self.eyes[2] - self.chin[2])  # eye line to chin: the face's measure
        self.centre = np.array([self.eyes[0], self.eyes[1], 0.0])

    def local(self, V):
        d = np.asarray(V, float) - self.centre
        return d @ self.a, d @ self.f, np.asarray(V, float)[:, 2]

    def world(self, da, df, dz):
        return np.outer(da, self.a) + np.outer(df, self.f) + np.outer(dz, self.z)


def jaw_line(fr, a, corner):
    """The jaw edge for lateral offsets `a`: from the chin (a = 0) to the jaw corner below the ear.
    corner: (half-width, f, z) of the corner in the head frame. Returns (f, z) along the edge."""
    _, chin_f, chin_z = fr.local(fr.chin[None])
    wg, cf, cz = corner
    t = np.clip(np.abs(a) / max(wg, 1e-6), 0, 1)
    f = chin_f[0] + (cf - chin_f[0]) * t ** 1.6   # the chin stays in front, the line sweeps back to the ear
    z = chin_z[0] + (cz - chin_z[0]) * t ** 1.2
    return f, z


def neck_column(V, fr, mask):
    """The neck as an ellipse (centre f, half-width, half-depth) measured on a slice well below the
    chin: skin outside it is the jaw's underside, inside it is throat and neck."""
    a, f, z = fr.local(V)
    s = fr.size
    _, _, chin_z = fr.local(fr.chin[None])
    sl = mask & (np.abs(z - (chin_z[0] - 0.55 * s)) < 0.06 * s) & (np.abs(a) < 0.9 * s)
    if sl.sum() < 8:
        return 0.0, 0.45 * s, 0.45 * s
    fa, ff = a[sl], f[sl]
    return float((ff.max() + ff.min()) / 2), float(np.abs(fa).max()), float((ff.max() - ff.min()) / 2)


# neck width cap: the neck's widest half-width at most this share of the head's (the cranium at the
# temples). Drawn brutes have a thick neck about as wide as the head, sloping into the traps; a neck
# wider than the head reads as a cone and makes the head look small.
NECK_CAP = {"thick": 0.95, "long": 0.65, "default": 0.7, "female": 0.62}


def neck_fit(V, neck_w, fr, head_half, cap=0.8, bins=16, floor=0.5):
    """Offsets (N x 3) that narrow a neck wider than `cap` x the head's half-width `head_half`. `neck_w`
    (0..1 per vertex): how much each vertex is neck (the rig's neck groups; their blend into the
    shoulders keeps the traps' slope). Each height band of the neck is measured and scaled toward its
    centre, sideways fully and front-to-back by half (a thick neck still looks thick from the side).
    Returns (offsets, info)."""
    V = np.asarray(V, float)
    a, f, z = fr.local(V)
    w = np.clip(np.asarray(neck_w, float), 0, 1)
    sel = w > 0.5
    D = np.zeros_like(V)
    if sel.sum() < 20 or head_half <= 0:
        return D, {"skipped": "no neck"}
    zs = z[sel]
    lo, hi = float(zs.min()), float(zs.max())
    edges = np.linspace(lo, hi, bins + 1)
    mids = (edges[:-1] + edges[1:]) / 2
    scale = np.ones(bins)
    centre_a = np.zeros(bins)
    centre_f = np.zeros(bins)
    want = cap * head_half
    widest = 0.0
    for i in range(bins):
        b = sel & (z >= edges[i]) & (z <= edges[i + 1])
        if b.sum() < 4:
            continue
        ca = (a[b].max() + a[b].min()) / 2
        half = (a[b].max() - a[b].min()) / 2
        widest = max(widest, half)
        centre_a[i], centre_f[i] = ca, (f[b].max() + f[b].min()) / 2
        scale[i] = float(np.clip(want / max(half, 1e-6), floor, 1.0))
    # the neck's own width: the middle of the column (its base flares into the traps on every body)
    halves = [(a[sel & (z >= edges[i]) & (z <= edges[i + 1])].max() - a[sel & (z >= edges[i]) & (z <= edges[i + 1])].min()) / 2
              for i in range(bins // 3, bins) if (sel & (z >= edges[i]) & (z <= edges[i + 1])).sum() >= 4]
    widest = float(np.median(halves)) if halves else widest
    if scale.min() >= 0.999:
        return D, {"neck_over_head": round(widest / head_half, 3), "scaled": False}
    # smooth along the neck so the bands don't ripple
    k = np.array([0.25, 0.5, 0.25])
    scale = np.convolve(np.pad(scale, 1, mode="edge"), k, mode="valid")
    sv = np.interp(z, mids, scale)
    cav = np.interp(z, mids, centre_a)
    cfv = np.interp(z, mids, centre_f)
    s_a = 1 - w * (1 - sv)
    s_f = 1 - w * (1 - sv) * 0.5
    da = (a - cav) * (s_a - 1)
    df = (f - cfv) * (s_f - 1)
    D = fr.world(da, df, np.zeros_like(da))
    return D, {"neck_over_head": round(widest / head_half, 3), "scaled": True, "min_scale": round(float(scale.min()), 3)}


def head_scale(V, head_w, pivot, neck_over_head, cap=0.8, most=1.14):
    """Offsets that enlarge the head (around `pivot`, the top of the neck) when the neck is much wider
    than the head allows: on a huge body the 3D head reads as a pinhead, while a drawn brute's head is
    about as wide as his neck. Grows by the square root of the excess, at most `most`. `head_w` (0..1
    per vertex) is how much each vertex moves with the head. Returns (offsets, factor)."""
    V = np.asarray(V, float)
    excess = float(neck_over_head) / max(cap, 1e-6)
    k = float(np.clip(np.sqrt(max(excess, 1.0)), 1.0, most))
    w = np.clip(np.asarray(head_w, float), 0, 1)[:, None]
    return (V - np.asarray(pivot, float)) * (k - 1.0) * w, k


# the jaw's shape per face design (shares of the face size): chin half-width, corner height above the
# chin, how far the cheeks are flattened (round faces keep their fullness)
JAW_SHAPES = {"sharp": {"chin": 0.16, "corner": 0.16, "cheek": 1.0},
              "square": {"chin": 0.3, "corner": 0.13, "cheek": 0.8},
              "long": {"chin": 0.17, "corner": 0.22, "cheek": 1.0},
              "round": {"chin": 0.26, "corner": 0.26, "cheek": 0.35}}
DEFAULT_JAW = {"chin": 0.17, "corner": 0.18, "cheek": 0.9}


def comic_face(V, edges, face_w, protect, fr, strength=1.0, smooth=30, ledge=1.0, body=None, jaw=None, tuck=1.0, info=None):
    """Offsets (N x 3) that turn the head into the drawn face's planes.
    face_w: 0..1 per vertex, the face and jaw skin (not ears, scalp, eyes or helper geometry);
    protect: 0..1, features kept crisp from smoothing (eyelids, lips); body: the skin (for measures);
    jaw: the face design's jaw ("sharp", "square", "long", "round"; default a sharp manhwa jaw).
    Steps: smooth the face; narrow the lower face onto straight planes from the cheekbone to the jaw
    corner (below the ear) and on to the chin; tuck the top of the neck in under the jaw and raise the
    skin under the jaw onto a ledge, so the jaw's edge is sharp over the neck. `strength` scales it all."""
    V = np.asarray(V, np.float64)
    fw = np.clip(np.asarray(face_w, np.float64), 0, 1)
    body = np.ones(len(V), bool) if body is None else np.asarray(body, bool)
    if fw.max() <= 0 or fr.size <= 0:
        return np.zeros_like(V)
    shape = JAW_SHAPES.get(jaw or "", DEFAULT_JAW)
    S = taubin(V, edges, np.clip(fw * (1 - np.clip(protect, 0, 1)), 0, 1), iterations=smooth)
    a, f, z = fr.local(S)
    s = fr.size
    _, chin_f, chin_z = fr.local(fr.chin[None])
    _, piv_f, _ = fr.local(fr.pivot[None])
    side = np.abs(a)
    # the jaw corner: under the jaw pivot (by the ear)
    cz = chin_z[0] + shape["corner"] * s
    cf = piv_f[0] - 0.05 * s
    cheek_z = fr.eyes[2] - 0.3 * s
    ring = body & (fw > 0.5) & (np.abs(z - cheek_z) < 0.05 * s) & (f > cf)
    wc = float(np.percentile(side[ring], 98)) if ring.sum() > 4 else 0.6 * s
    wg = 0.9 * wc  # the corner sits a little inside the cheekbone: the plane slopes in
    wchin = shape["chin"] * s
    # the outline's half-width by height: cheekbone -> corner -> chin, straight lines
    t = np.clip((cheek_z - z) / max(cheek_z - cz, 1e-6), 0, 1)
    upper = wc + (wg - wc) * t
    t2 = np.clip((cz - z) / max(cz - chin_z[0], 1e-6), 0, 1)
    limit = np.where(z < cz, wg + (wchin - wg) * t2, upper)
    # the outline follows the target exactly: per height band, the face's widest point is scaled to
    # the limit (narrowed where the real face is fuller, filled out where the drawn corner sticks out
    # further than a soft real jaw), lateral skin most, the middle of the face least
    region = body & (fw > 0.5) & (f > cf - 0.3 * s) & (z < cheek_z + 0.05 * s) & (z > chin_z[0] - 0.15 * s)
    lo_z, hi_z = chin_z[0] - 0.15 * s, cheek_z + 0.05 * s
    nb = 32
    bins = np.clip(((z - lo_z) / (hi_z - lo_z) * nb).astype(int), 0, nb - 1)
    bandmax = np.zeros(nb)
    np.maximum.at(bandmax, bins[region], side[region])
    for i in range(nb):                       # fill empty bands from their neighbours
        if bandmax[i] <= 0:
            nz = np.nonzero(bandmax)[0]
            bandmax[i] = bandmax[nz[np.argmin(np.abs(nz - i))]] if len(nz) else 1.0
    bandmax = np.convolve(np.pad(bandmax, 2, mode="edge"), np.ones(5) / 5, mode="valid")
    bm = np.maximum(bandmax[bins], 1e-6)
    # narrowing is free, filling out is capped: pushing a soft jaw out to the drawn corner bulges it
    k = np.clip(limit / bm, 0.6, 1.12)
    k = 1 + (k - 1) * np.where(k < 1, shape["cheek"], 1.0)      # round faces keep their fullness
    lateral = smoothstep(0.25, 0.85, side / bm)
    fade_up = smoothstep(cheek_z + 0.15 * s, cheek_z, z)               # nothing above the cheekbone
    front = smoothstep(cf - 0.3 * s, cf + 0.05 * s, f)                  # the face, not the back of the head
    low = smoothstep(chin_z[0] - 0.15 * s, chin_z[0] - 0.04 * s, z)     # down to the chin's underside
    scale = 1 + (k - 1) * (0.35 + 0.65 * lateral)
    da = np.sign(a) * side * (scale - 1) * fade_up * front * low * fw
    da = smooth_field(da, edges, fw > 0.05, iterations=12)   # one smooth plane, no steps between bands
    # the neck: its top is tucked in under the jaw (narrower than the jaw corner), fading down
    ncf, nra, nrf = neck_column(S, fr, body)
    jf, jz = jaw_line(fr, a, (wg, cf, cz))
    top = chin_z[0] - 0.05 * s
    band = smoothstep(top - 0.55 * s, top - 0.1 * s, z) * (z < top + 0.25 * s) * body * (f > ncf - nrf)
    ta = min(1.0, 0.8 * wg / max(nra, 1e-6))
    pull_a = np.where(side > ta * nra, (ta * nra - side) * np.sign(a) * (side > 0), 0.0)
    over_neck = (z < jz - 0.03 * s) & (fw < 0.5)                         # neck skin, not the face
    # a thick neck (wider than the jaw: heavy, muscular builds) stays thick; elsewhere the tuck is
    # capped so it shapes the jaw's corner rather than pinching the neck
    thick = float(np.clip((1.25 - nra / max(wg, 1e-6)) / 0.45, 0, 1))
    pull_a = np.clip(pull_a, -0.1 * s, 0.1 * s)
    da = da + pull_a * band * over_neck * tuck * thick
    # the ledge: the jaw's underside is a level shelf from the chin back to the throat, which is set
    # back to the neck's front, so side and low views show a clean horizontal jawline over the neck
    neck_front = ncf + 0.8 * nrf
    shelf = jz - 0.02 * s
    depth = np.clip((f - neck_front) / max(jf.max() - neck_front, 1e-6), 0, 1) if np.ndim(jf) else 0
    reach = 0.15 * s + 0.6 * s * depth                                   # deeper under the chin
    under = (z < shelf) & (z > shelf - reach) & (f < jf + 0.03 * s) & (f > neck_front) \
        & (side < wg * 1.05) & body
    lift = smoothstep(shelf - reach, shelf - 0.5 * reach, z) * smoothstep(neck_front, neck_front + 0.12 * s, f)
    dz = np.where(under, (shelf - z) * lift, 0.0) * ledge
    # the throat below the shelf steps back to the neck's front
    throat = body & (fw < 0.9) & (z < shelf - 0.05 * s) & (z > shelf - 0.9 * s) & (f > neck_front) & ~under
    df = np.where(throat, np.maximum(neck_front - f, -0.15 * s) * 0.8 * smoothstep(shelf - 0.9 * s, shelf - 0.4 * s, z), 0.0) * ledge
    if info is not None:
        info.update(chin_f=float(chin_f[0]), chin_z=float(chin_z[0]), cf=float(cf), cz=float(cz), wc=wc, wg=wg,
                    neck=(ncf, nra, nrf), neck_front=float(neck_front), under=int(under.sum()),
                    throat=int(throat.sum()), s=s)
    D = (S - V) + fr.world(da, df, dz)
    return D * strength


def find_chin(V, face_w, fr):
    """The chin: the lowest face-skin point near the middle, in front (the jaw joint only roughly
    marks it); the face size is re-measured from it."""
    a, f, z = fr.local(V)
    chin_f = fr.local(fr.chin[None])[1][0]
    cand = (np.asarray(face_w) > 0.5) & (np.abs(a) < 0.08 * fr.size) & (f > chin_f - 0.15 * fr.size)
    if cand.any():
        fr.chin = np.asarray(V)[cand][np.argmin(np.asarray(V)[cand][:, 2])]
        fr.size = float(fr.eyes[2] - fr.chin[2])
    return fr
