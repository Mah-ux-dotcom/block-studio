"""Moulding clay: basic shapes (cones, capsules, egg shapes) fused into one skin. numpy only, no bpy.

Every shape is a signed distance (negative inside). Shapes melt into each other over a blend distance.
`swell` and `groove` move the surface itself, which is how muscles and folds come from under the skin
instead of being stuck on top of it. Characters face -Y, their left side is +X, metres.
"""
from __future__ import annotations

import numpy as np

FAR = 0.06


def vec(*a):
    return np.array(a, np.float32)


def unit(v):
    return v / max(float(np.linalg.norm(v)), 1e-9)


def segment(p, a, b):
    """(distance to the segment a-b, position along it 0..1)."""
    ab = b - a
    q = p - a
    t = np.clip(q @ ab / max(float(ab @ ab), 1e-12), 0, 1)
    return np.linalg.norm(q - t[..., None] * ab, axis=-1), t


def _cone(p, a):
    d, t = segment(p, a["a"], a["b"])
    return d - (a["ra"] + (a["rb"] - a["ra"]) * t)


def _egg(p, a):
    u = unit(a["b"] - a["a"])
    n = unit(a["n"] - (a["n"] @ u) * u)
    w = np.cross(u, n)
    q = p - (a["a"] + a["b"]) / 2
    local = np.stack([q @ w, q @ n, q @ u], -1)
    r = vec(a["w"], a["d"], np.linalg.norm(a["b"] - a["a"]) / 2)
    k0 = np.linalg.norm(local / r, axis=-1)
    k1 = np.linalg.norm(local / r ** 2, axis=-1)
    return k0 * (k0 - 1) / np.maximum(k1, 1e-9)


SHAPES = {"cone": _cone, "egg": _egg}


class Clay:
    """An ordered list of shapes. mirror=True adds the same shape on the other side of the body."""

    def __init__(self):
        self.ops = []

    def _add(self, op, mirror):
        self.ops.append(op)
        if mirror:
            other = dict(op)
            for key in ("a", "b", "n"):
                if key in op:
                    other[key] = op[key] * vec(-1, 1, 1)
            if "fn" in op:
                fn = op["fn"]
                other["fn"] = lambda p: fn(p * vec(-1, 1, 1))
                lo, hi = op["box"]
                other["box"] = (vec(-hi[0], lo[1], lo[2]), vec(-lo[0], hi[1], hi[2]))
            self.ops.append(other)

    def cone(self, a, b, ra, rb, k=0.02, cut=False, mirror=True):
        self._add(dict(kind="cone", a=vec(*a), b=vec(*b), ra=ra, rb=rb, k=k, cut=cut), mirror)

    def egg(self, a, b, w, d, n=(0, -1, 0), k=0.015, cut=False, mirror=True):
        self._add(dict(kind="egg", a=vec(*a), b=vec(*b), w=w, d=d, n=vec(*n), k=k, cut=cut), mirror)

    def ball(self, c, r, k=0.015, cut=False, mirror=True):
        r = r if hasattr(r, "__len__") else (r, r, r)
        self.egg((c[0], c[1], c[2] - r[2]), (c[0], c[1], c[2] + r[2]), r[0], r[1], k=k, cut=cut, mirror=mirror)

    def groove(self, a, b, width, depth, side=0, mirror=True, taper=0.0):
        """Press a soft furrow into whatever is there (negative depth raises a ridge).

        side -1 (front) or 1 (back): a and b are (x, z), drawn straight onto that side of the body."""
        if side:
            a, b = (a[0], 0, a[1]), (b[0], 0, b[1])
        self._add(dict(kind="press", a=vec(*a), b=vec(*b), width=width, depth=depth, taper=taper, side=side), mirror)

    def swell(self, a, b, width, height, side=0, mirror=True, taper=0.0):
        self.groove(a, b, width, -height, side, mirror, taper)

    def shape(self, fn, box, k=0.002, cut=False, mirror=True):
        self._add(dict(kind="fn", fn=fn, box=(vec(*box[0]), vec(*box[1])), k=k, cut=cut), mirror)

    def moved(self, move):
        """Every point through move(point), e.g. to raise or widen a finished part."""
        for op in self.ops:
            for key in ("a", "b"):
                if key in op:
                    op[key] = vec(*move(op[key]))
        return self


def _reach(op):
    if op["kind"] == "fn":
        return op["box"][0], op["box"][1], op["k"]
    lo, hi = np.minimum(op["a"], op["b"]), np.maximum(op["a"], op["b"])
    if op["kind"] == "press":
        return lo, hi, op["width"] * 2.4
    r = max(op["ra"], op["rb"]) if op["kind"] == "cone" else max(op["w"], op["d"])
    return lo - r, hi + r, op["k"] * 1.5


class Block:
    """A grid of distances the shapes are pressed into."""

    def __init__(self, lo, hi, h):
        self.h = float(h)
        self.axes = [np.arange(lo[i], hi[i] + h, h, dtype=np.float32) for i in range(3)]
        self.F = np.full([len(a) for a in self.axes], FAR, np.float32)

    def window(self, lo, hi, margin=0.0):
        cut = []
        for i, ax in enumerate(self.axes):
            i0, i1 = np.searchsorted(ax, lo[i] - margin), np.searchsorted(ax, hi[i] + margin)
            if i1 <= i0:
                return None, None
            cut.append(slice(int(i0), int(i1)))
        return tuple(cut), np.stack(np.meshgrid(*[ax[s] for ax, s in zip(self.axes, cut)], indexing="ij"), -1)

    def press(self, clay):
        for op in clay.ops:
            lo, hi, margin = _reach(op)
            if op.get("side"):  # through the whole front or back half
                lo, hi = lo - vec(0, 1 if op["side"] < 0 else 0, 0), hi + vec(0, 1 if op["side"] > 0 else 0, 0)
                at, p = self.window(lo - vec(1, 0, 1) * margin, hi + vec(1, 0, 1) * margin)
            else:
                at, p = self.window(lo, hi, margin + 2 * self.h)
            if at is None:
                continue
            f = self.F[at]
            if op["kind"] == "press":
                fade = 1.0
                if op["side"]:
                    fade = np.clip(p[..., 1] * op["side"] / 0.02, 0, 1)
                    p = p * vec(1, 0, 1)
                d, t = segment(p, op["a"], op["b"])
                strength = 1 - op["taper"] * np.abs(2 * t - 1) ** 2
                self.F[at] = f + op["depth"] * fade * strength * np.exp(-(d / op["width"]) ** 2)
                continue
            d = op["fn"](p) if op["kind"] == "fn" else SHAPES[op["kind"]](p, op)
            k = op["k"]
            if op.get("cut"):
                g = np.maximum(k - np.abs(f + d), 0) / k
                self.F[at] = np.maximum(f, -d) + g ** 3 * k / 6
            else:
                g = np.maximum(k - np.abs(f - d), 0) / k
                self.F[at] = np.minimum(f, d) - g ** 3 * k / 6
        return self

    def points(self):
        return np.meshgrid(*self.axes, indexing="ij", sparse=True)

    def like(self, F):
        other = object.__new__(Block)
        other.h, other.axes, other.F = self.h, self.axes, F
        return other

    def at(self, pts):
        """Distance at any points (between grid points)."""
        q = (np.asarray(pts, np.float32) - np.array([a[0] for a in self.axes], np.float32)) / self.h
        q = np.clip(q, 0, np.array(self.F.shape) - 1.001)
        i = q.astype(int)
        f = q - i
        out = np.zeros(len(q), np.float32)
        for c in np.ndindex(2, 2, 2):
            w = np.prod(np.where(np.array(c), f, 1 - f), axis=1)
            out += w * self.F[tuple((i + np.array(c)).T)]
        return out


def melt(f, g, k):
    """Union of two fields with their seam melted over k."""
    b = np.maximum(k - np.abs(f - g), 0) / k
    return np.minimum(f, g) - b ** 3 * k / 6


def soften(F, cells, times=1):
    """Blur a field: cloth that spans hollows instead of following every muscle."""
    for _ in range(times):
        for axis in range(3):
            pad = [(0, 0)] * 3
            pad[axis] = (cells + 1, cells)
            c = np.cumsum(np.pad(F, pad, mode="edge"), axis=axis, dtype=np.float64)
            n = F.shape[axis]
            hi = np.take(c, np.arange(2 * cells + 1, 2 * cells + 1 + n), axis=axis)
            lo = np.take(c, np.arange(0, n), axis=axis)
            F = ((hi - lo) / (2 * cells + 1)).astype(np.float32)
    return F


def skin(block):
    """The surface as (vertices, quads): one vertex per cell the surface passes through."""
    F, h = block.F, block.h
    S = F < 0
    part = [slice(None, -1), slice(1, None)]
    corners = list(np.ndindex(2, 2, 2))
    n = sum(S[part[i], part[j], part[k]].astype(np.int8) for i, j, k in corners)
    cell = (n > 0) & (n < 8)
    I = np.argwhere(cell)
    if not len(I):
        return np.zeros((0, 3), np.float32), np.zeros((0, 4), int)
    index = np.full(cell.shape, -1, np.int32)
    index[cell] = np.arange(len(I))
    pos, count = np.zeros((len(I), 3)), np.zeros(len(I))
    for x in corners:
        for d in range(3):
            if x[d]:
                continue
            y = list(x)
            y[d] = 1
            fa, fb = F[tuple((I + x).T)], F[tuple((I + y).T)]
            m = (fa < 0) != (fb < 0)
            q = np.tile(np.array(x, float), (len(I), 1))
            q[:, d] += np.where(m, fa / np.where(m, fa - fb, 1), 0)
            pos[m] += q[m]
            count[m] += 1
    v = (I + pos / count[:, None]) * h + np.array([a[0] for a in block.axes])
    quads = []
    for d in range(3):
        a, b = [slice(None)] * 3, [slice(None)] * 3
        a[d], b[d] = part
        E = np.argwhere(S[tuple(a)] != S[tuple(b)])
        o = [(d + 1) % 3, (d + 2) % 3]
        inside = np.all([(E[:, x] > 0) & (E[:, x] < S.shape[x] - 1) for x in o], axis=0)
        E = E[inside]
        Q = []
        for i, j in ((1, 1), (0, 1), (0, 0), (1, 0)):
            e = E.copy()
            e[:, o[0]] -= i
            e[:, o[1]] -= j
            Q.append(index[tuple(e.T)])
        Q = np.stack(Q, 1)
        flip = ~S[tuple(E.T)]
        Q[flip] = Q[flip][:, ::-1]
        quads.append(Q)
    return v.astype(np.float32), np.concatenate(quads)


def relax(v, quads, times=2, amount=0.5, keep=None):
    """Even out the grid pattern without changing the form."""
    e = np.concatenate([quads[:, [0, 1]], quads[:, [1, 2]], quads[:, [2, 3]], quads[:, [3, 0]]])
    a, b = np.concatenate([e[:, 0], e[:, 1]]), np.concatenate([e[:, 1], e[:, 0]])
    count = np.maximum(np.bincount(a, minlength=len(v)), 1)[:, None]
    v = v.astype(np.float64)
    for step in range(times * 2):  # out and back in (Taubin), so nothing shrinks
        mean = np.stack([np.bincount(a, weights=v[b, i], minlength=len(v)) for i in range(3)], 1) / count
        move = (mean - v) * (amount if step % 2 == 0 else -amount * 1.04)
        if keep is not None:
            move[keep] = 0
        v += move
    return v.astype(np.float32)


def only(v, quads, faces):
    """The given faces and just the vertices they use, plus the old vertex numbers."""
    q = quads[faces]
    used = np.unique(q)
    where = np.full(len(v), -1, int)
    where[used] = np.arange(len(used))
    return v[used], where[q], used
