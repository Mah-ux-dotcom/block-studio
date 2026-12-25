"""Sculpt the megalodon as one continuous skin and save it as shark.npz.

The body is an implicit surface (nose at x=0, tail toward +x, z up, metres), so
the lips, cheeks, gums and fins flow into each other with no seams. The mouth is
modelled slightly open; film.py opens it by bending the skin round the hinge.

Needs numpy, scipy and scikit-image:  python shark.py shark.npz
"""
import math
import sys
from multiprocessing import Pool

import numpy as np
from scipy.spatial import cKDTree
from skimage.measure import marching_cubes

from profile_curves import CORNER, JAW_C, JAW_R, MID, arch, bot, lips, prof, skin_y, top, wid

def smax(a, b, k):
    h = np.clip(.5 + .5 * (a - b) / k, 0, 1)
    return b + (a - b) * h + k * h * (1 - h)


def smin(a, b, k):
    return -smax(-a, -b, k)


def ell(*pr):
    k0 = np.sqrt(sum((p / r) ** 2 for p, r in pr))
    k1 = np.sqrt(sum((p / r ** 2) ** 2 for p, r in pr)) + 1e-6
    return k0 * (k0 - 1) / k1


# name, root (front of base), chord, span, sweep, tip chord, direction, thickness, hollow of trailing edge
FINS = [
    ("dorsal", (5.5, 0, 1.30), 2.7, 2.45, 2.0, .16, (0, 0, 1), .17, .40),
    ("dorsal2", (11.5, 0, .55), .60, .55, .55, .25, (0, 0, 1), .05, .3),
    ("anal", (11.9, 0, -.40), .60, .55, .60, .25, (0, 0, -1), .05, .3),
    ("tailup", (14.0, 0, .0), 1.75, 3.25, 2.5, .13, (0, 0, 1), .15, .62),
    ("taildn", (14.0, 0, .0), 1.65, 2.75, 1.75, .13, (0, 0, -1), .15, .62),
    ("pec", (4.35, 1.05, -.80), 2.25, 3.9, 2.35, .16, (0, 1, -.40), .19, .32),
    ("pelvic", (9.1, .55, -.75), 1.0, .95, .85, .25, (0, 1, -.75), .07, .3),
]


def fin(x, y, z, spec):
    _, root, chord, span, sweep, tip, d, thick, hollow = spec
    d = np.array(d, float)
    d /= np.linalg.norm(d)
    sy, sz = -d[2], d[1]
    py, pz = y - root[1], z - root[2]
    u = (py * d[1] + pz * d[2]) / span
    n = py * sy + pz * sz
    uc = np.clip(u, 0, 1)
    c = chord * ((1 - tip) * (1 - uc) ** .95 + tip * np.sqrt(np.clip(1 - uc ** 5, .03, 1)))
    c = c * (1 - hollow * .5 * np.sin(math.pi * uc ** .8))
    q = (x - root[0] - sweep * uc ** 1.35) / c
    qc = np.clip(q, 0, 1)
    foil = 2.6 * (np.sqrt(qc + 1e-4) * .74 - .30 * qc - .40 * qc ** 2 + .0 * qc) * .9
    th = (thick * (1 - uc) ** .8 + .022) * np.clip(foil, 0, 1.2) + .016
    return np.maximum.reduce([np.abs(n) - th, -q * c, (q - 1) * c, (u - 1) * span, (-u - .12) * span])


def field(x, y, z):
    ay = np.abs(y)
    t, b, w = prof(top, x), prof(bot, x), prof(wid, x)
    h = np.where(z > 0, t, b)
    # flat-sided back, rounder belly
    e = np.where(z > 0, 1 + .10 * np.clip(z / t, 0, 1) * np.clip(x / 3, 0, 1), 1)
    body = ell((ay * e, w), (z, h))
    body = np.maximum(body, -x - .0)
    body = np.maximum(body, x - 15.0)
    # keel on the tail stalk
    body = smin(body, ell((x - 13.6, 1.5), (ay, .62), (z, .10)), .10)
    head = x < 7.6
    if head.any():
        m = MID(x)
        gap = np.where(x < CORNER, lips(x), (CORNER - x) * .9)
        upper = smax(body, m + gap - z, .16 * np.clip(x / .6, .1, 1) * np.clip((CORNER + .3 - x), .15, 1))
        yy = float(skin_y(np.array([JAW_C]))[0])
        E = ell((np.minimum(x - JAW_C, 0), JAW_R), (ay, yy * 1.0))
        E = np.where(x < JAW_C, E, -1.0)
        lower = smax(smax(body, E, .16), z - (m - gap), .07)
        solid = smin(upper, lower, .05)
        cavity = smin(ell((x - 2.75, 1.42), (ay, .86), (z + .50, .36)), ell((x - 4.6, 2.3), (ay, .62), (z + .55, .46)), .25)
        solid = smax(solid, -cavity, .06)
        # low brow, eye socket, nostril
        solid = smin(solid, ell((x - 1.68, .60), (ay - EYE[1] + .17, .15), (z - EYE[2] - .13, .10)), .26)
        solid = smax(solid, -ell((x - EYE[0], .128), (ay - EYE[1] - .06, .15), (z - EYE[2], .112)), .03)
        solid = smax(solid, -ell((x - .50 - .5 * (ay - .36), .035), (ay - .36, .12), (z + .13, .07)), .03)
        # crease running back from the mouth corner
        cx, cz = x - 2.95, z + .66 + .25 * (x - 2.95)
        solid = solid + .045 * np.exp(-(cz / .035) ** 2) * np.exp(-(cx / .30) ** 2) * (ay > .6)
        # gills: each flap lies over the next one, like roof tiles
        g = (x - 3.62 - .22 * (z + .15) ** 2 + .10 * z) / .26
        k = np.floor(g)
        fr = g - k
        tall = np.clip((.98 - .05 * k - np.abs(z + .12)) / .30, 0, 1)
        on = ((k >= 0) & (k < 5) & (ay > .5)) * tall * tall * (3 - 2 * tall)
        near = np.clip(np.round(g), 0, 4)
        slit = np.clip((.98 - .05 * near - np.abs(z + .12)) / .30, 0, 1) * (ay > .5)
        solid = solid + slit * .085 * np.exp(-((g - near) / .11) ** 2) - on * (k < 4) * .030 * fr
        body = np.where(head, solid, body)
    out = body
    for s in FINS:
        f = fin(x, ay if s[1][1] else y, z, s)
        out = smin(out, f, .22 if s[0] in ("pec", "dorsal") else .14)
    return out


EYE = (1.60, 0.0, .335)
_w = float(prof(wid, np.array([EYE[0]]))[0] * math.sqrt(1 - (EYE[2] / float(prof(top, np.array([EYE[0]]))[0])) ** 2))
EYE = (EYE[0], _w - .075, EYE[2])


def axis(*parts):
    """grid lines that are close together where the detail is"""
    out = [np.arange(a, b, s) for a, b, s in parts]
    return np.concatenate(out + [[parts[-1][1]]]).astype(np.float32)


def slab(axes):
    x, y, z = np.meshgrid(*[a.astype(float) for a in axes], indexing="ij")
    v = field(x, y, z)
    if axes[0][0] < 2.9:
        # gums sit along the arch
        gx, gy = arch(.13)
        near = (z < .1) & (z > -1.1) & (np.abs(y) < 1.4)
        p = np.c_[x[near], y[near], z[near]]
        for up in (1, -1):
            t = cKDTree(np.c_[gx, gy, MID(gx) + up * (lips(gx) + .012)])
            d = t.query(p, distance_upper_bound=.4)[0]
            d = np.where(np.isfinite(d), d, .4) - .052
            v[near] = smin(v[near], d, .035)
    return v.astype(np.float32)


def sculpt():
    ax = axis((-.06, 5.6, .017), (5.6, 13.6, .032), (13.6, 18.4, .030))
    ay = axis((-5.2, -1.75, .032), (-1.75, 1.75, .021), (1.75, 5.2, .032))
    az = axis((-3.0, -1.7, .028), (-1.7, 1.8, .020), (1.8, 4.0, .040))
    with Pool() as pool:
        vol = np.concatenate(pool.map(slab, [(ax[i:i + 24], ay, az) for i in range(0, len(ax), 24)], 1))
    print("GRID", vol.shape, flush=True)
    v, f, _, _ = marching_cubes(vol, 0.0)
    v = np.c_[tuple(np.interp(v[:, k], np.arange(len(a)), a) for k, a in enumerate((ax, ay, az)))]
    return v, f


def biggest(v, f):
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    n = len(v)
    e = np.r_[f[:, :2], f[:, 1:]]
    lab = connected_components(coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), (n, n)), False)[1]
    keep = lab == np.bincount(lab).argmax()
    idx = np.cumsum(keep) - 1
    return v[keep], idx[f[keep[f[:, 0]]]]


def relax(v, f, rounds=14):
    """soften grid steps without shrinking (Taubin); the head gets less, to keep its detail"""
    from scipy.sparse import coo_matrix
    n = len(v)
    e = np.r_[f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]]
    a = coo_matrix((np.ones(len(e) * 2), (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), (n, n)).tocsr()
    a.data[:] = 1
    deg = np.asarray(a.sum(1)).ravel()
    fins = np.clip((np.maximum(v[:, 0] - 5.6, np.abs(v[:, 1]) - 1.8)) / .3, 0, 1)[:, None]
    for i in range(rounds):
        amount = 1 if i < 3 else fins
        for s in (.5, -.52):
            v = v + s * amount * ((a @ v) / deg[:, None] - v)
    return v


def teeth():
    """broad, flat, saw-edged triangles; the rows behind lean back into the gum"""
    r = np.random.default_rng(4)
    V, F, W = [], [], []
    nv = 0
    for upper in (True, False):
        for row in range(3):
            gx, gy = arch(.13 + .085 * row)
            s = np.r_[0, np.cumsum(np.hypot(np.diff(gx), np.diff(gy)))]
            count = 25 if upper else 23
            for k in range(count):
                q = (k + .5 + (.5 if row == 1 else 0)) / count
                if q >= .985:
                    continue
                side = abs(q - .5) * 2
                at = s[-1] * (q + r.normal(0, .0022))
                px, py = np.interp(at, s, gx), np.interp(at, s, gy)
                tx, ty = np.interp(at + .02, s, gx) - np.interp(at - .02, s, gx), np.interp(at + .02, s, gy) - np.interp(at - .02, s, gy)
                tan = np.array([tx, ty, 0]) / math.hypot(tx, ty)
                out = np.array([tan[1], -tan[0], 0.])
                if out @ np.array([px - 2.3, py, 0]) < 0:
                    out = -out
                big = (.34 if upper else .27) * (1 - .68 * side ** 1.9) * r.uniform(.88, 1.10)
                half = min(big * (.50 if upper else .36), s[-1] / count * .60)
                up = np.array([0, 0, -1. if upper else 1.])
                lean = [.05, -.75, -1.5][row] + r.normal(0, .07)
                axis_ = up + out * lean
                axis_ /= np.linalg.norm(axis_)
                face = np.cross(tan, axis_)
                face *= np.sign(face @ out) or 1
                roll = r.normal(0, .05) + (.16 * np.sign(q - .5) * side)
                base = np.array([px, py, MID(px) + (1 if upper else -1) * (lips(px) + .03)]) - out * .01
                n, m = 22, 12
                ring = []
                for a in range(n):
                    u = a / (n - 1)
                    # shoulders at the root, then nearly straight edges to the point
                    hw = half * ((1 - u) ** .92 * .93 + .07 * math.exp(-(u / .10) ** 2)) + .0015
                    hw *= 1 + (.028 if a % 2 else -.028) * (u < .95)
                    th = half * .34 * (1 - u) ** .8 + .002
                    for b in range(m):
                        w = b * math.tau / m
                        cx, cy = math.cos(w), math.sin(w)
                        th2 = th * (1.0 if cy < 0 else .45)
                        c = base + axis_ * big * (u - .10) + tan * (hw * cx + roll * big * u) + face * (th2 * cy * (1 - .55 * abs(cx)) - .10 * big * u * u)
                        ring.append(c)
                V.append(np.array(ring))
                for a in range(n - 1):
                    for b in range(m):
                        i, j = a * m + b, a * m + (b + 1) % m
                        F += [(nv + i, nv + j, nv + j + m), (nv + i, nv + j + m, nv + i + m)]
                W.append(np.c_[np.full(n * m, px), np.full(n * m, 0. if upper else 1.), np.repeat(np.arange(n) / (n - 1), m)])
                nv += n * m
    return np.concatenate(V), np.array(F), np.concatenate(W)


if __name__ == "__main__":
    v, f = biggest(*sculpt())
    v = relax(v, f)
    tv, tf, tw = teeth()
    print("SKIN", len(v), len(f), "TEETH", len(tv), flush=True)
    np.savez(sys.argv[1], v=v.astype(np.float32), f=f.astype(np.int32), tv=tv.astype(np.float32), tf=tf.astype(np.int32), tw=tw.astype(np.float32), eye=np.array(EYE))
