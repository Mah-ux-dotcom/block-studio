"""Fitting a character onto an imported body (pure numpy, testable without Blender).

A downloaded model (Sketchfab, CGTrader, BlenderKit, a sculpt, anything humanoid) is the clay: our
rigged MPFB character is shaped onto it, so it keeps its skeleton, poses, face rig, clothes fitting and
the masks the comic finishing needs, but takes the imported body's build. Three steps:
  1. orient   the import stands on z = 0, centred, facing -Y like MPFB, scaled to the character's height
  2. macros   MPFB's muscle and weight are searched so its torso and limb sections match the import's
  3. wrap     each body vertex moves onto the import's nearest surface (within a limit, only where the
              surfaces face the same way, so an arm never snaps onto a torso), weighted per body part,
              and the move is smoothed over the mesh so no lumps or tears appear
The same rules for every body: nothing here knows a particular character.
"""
from __future__ import annotations

import numpy as np

# section heights as a share of body height (feet at 0): torso slices measure the run through the body's
# centre; leg slices measure one leg (the largest run on one side)
TORSO = {"neck": 0.845, "chest": 0.73, "belly": 0.64, "waist": 0.6, "hip": 0.52}
LEGS = {"thigh": 0.42, "knee": 0.28, "calf": 0.19}
BIN = 0.006  # section sampling, as a share of height

# how much of the import each body part takes (MPFB vertex-group name prefixes; first match wins).
# Face, hands and feet keep MPFB's shape: their topology carries the face rig, fingers and shoes.
PART_WEIGHT = (
    ("helper", 0.0), ("joint", 0.0), ("eye", 0.0), ("tongue", 0.0), ("teeth", 0.0), ("jaw", 0.0),
    ("oris", 0.0), ("levator", 0.0), ("risorius", 0.0), ("orbicularis", 0.0), ("oculi", 0.0),
    ("lips", 0.0), ("special", 0.0), ("ears", 0.0),
    ("finger", 0.0), ("metacarpal", 0.0), ("fingernails", 0.0), ("wrist", 0.3),
    ("toe", 0.0), ("toenails", 0.0), ("foot", 0.2),
    ("head", 0.0), ("scalp", 0.0), ("neck", 0.9),
    ("spine", 1.0), ("pelvis", 1.0), ("breast", 1.0), ("nipple", 1.0), ("clavicle", 1.0), ("shoulder", 1.0),
    ("upperarm", 1.0), ("lowerarm", 0.9), ("upperleg", 1.0), ("lowerleg", 1.0), ("genital", 0.6),
)


def part_weight(group_name, part_weights=PART_WEIGHT):
    n = group_name.lower()
    for prefix, w in part_weights:
        if n.startswith(prefix):
            return w
    return None


def vertex_weights(groups_of_vertex, overrides=None):
    """Per-vertex weight from its bone groups: [(group name, bone weight)] per vertex. A vertex shared by
    the shoulder and the neck blends. `overrides` {prefix: weight} (e.g. {"head": 0.6} to take the
    import's skull shape too) go first."""
    table = tuple((k.lower(), float(v)) for k, v in (overrides or {}).items()) + PART_WEIGHT
    out = np.zeros(len(groups_of_vertex), np.float32)
    for i, gs in enumerate(groups_of_vertex):
        tot = acc = 0.0
        for name, w in gs:
            pw = part_weight(name, table)
            if pw is None or w <= 0:
                continue
            acc += pw * w
            tot += w
        out[i] = acc / tot if tot > 0 else 0.0
    return out


def surface_samples(points, tris, n=60000, seed=0):
    """Points spread evenly over a mesh's surface (area-weighted), so a low-poly download measures as
    well as a dense sculpt."""
    p = np.asarray(points, np.float64)
    t = np.asarray(tris, np.int64)
    if len(t) == 0:
        return p.astype(np.float32)
    a, b, c = p[t[:, 0]], p[t[:, 1]], p[t[:, 2]]
    area = 0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1)
    if area.sum() <= 0:
        return p.astype(np.float32)
    r = np.random.default_rng(seed)
    pick = r.choice(len(t), size=n, p=area / area.sum())
    u, v = r.random(n), r.random(n)
    flip = u + v > 1
    u[flip], v[flip] = 1 - u[flip], 1 - v[flip]
    out = a[pick] + u[:, None] * (b[pick] - a[pick]) + v[:, None] * (c[pick] - a[pick])
    return out.astype(np.float32)


def components(points, tris):
    """Connected parts of a mesh: a label per vertex (union-find over triangle edges). Vertices at the
    same place count as one (importers split vertices at hard edges and UV seams)."""
    p = np.asarray(points, np.float64)
    q = np.round((p - p.min(0)) / max(float(np.ptp(p, 0).max()), 1e-9) * 2e5).astype(np.int64)
    _, weld = np.unique(q, axis=0, return_inverse=True)
    weld = weld.ravel()
    n = int(weld.max()) + 1
    parent = np.arange(n)

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a
    for a, b, c in weld[np.asarray(tris)]:
        for x, y in ((a, b), (b, c)):
            rx, ry = find(x), find(y)
            if rx != ry:
                parent[rx] = ry
    roots = np.array([find(i) for i in range(n)])
    return roots[weld]


def main_body(points, tris, keep_share=0.15):
    """Vertex indices of the figure without stray parts far from it (a ground plane, a prop lying away,
    scattered junk): parts whose bounding box doesn't overlap the largest part's (grown by 15% of its
    height) are dropped. None when nothing needs dropping."""
    p = np.asarray(points)
    lab = components(p, tris)
    ids, counts = np.unique(lab, return_counts=True)
    if len(ids) == 1:
        return None
    big = ids[np.argmax(counts)]
    m = lab == big
    lo, hi = p[m].min(0), p[m].max(0)
    pad = keep_share * (hi[2] - lo[2])
    lo, hi = lo - pad, hi + pad
    keep = np.zeros(len(p), bool)
    for i in ids:
        s = lab == i
        a, b = p[s].min(0), p[s].max(0)
        if (a <= hi).all() and (b >= lo).all():
            keep |= s
    return None if keep.all() else np.flatnonzero(keep)


def orient(points, height=None, turn=None):
    """Feet on z = 0, the body's vertical axis through x = y = 0, facing -Y, optionally scaled to
    `height`. A model lying along another axis is stood up (its longest axis becomes z). The facing is
    read from the feet (toes point forward of the ankles) unless `turn` (degrees about z) is given.
    Returns (points, info)."""
    p = np.asarray(points, np.float64).copy()
    ext = p.max(0) - p.min(0)
    # z is up (Blender's importers convert Y-up files). Only a model clearly lying down is stood up: a
    # T-pose is wider than it is tall, so "longest axis" would be wrong
    up = 2 if ext[2] >= 0.6 * ext.max() else int(np.argmax(ext[:2]))
    if up != 2:  # stand it up: its longest axis becomes z (right-handed swap)
        order = {0: [1, 2, 0], 1: [2, 0, 1]}[up]
        p = p[:, order]
    p[:, 2] -= p[:, 2].min()
    h = float(p[:, 2].max())
    if h <= 0:
        raise ValueError("The imported model is flat.")
    if height:
        p *= float(height) / h
        h = float(height)
    p[:, :2] -= body_centre(p, h)
    if turn is None:
        toes = p[p[:, 2] < 0.025 * h]
        ankle = p[(p[:, 2] > 0.05 * h) & (p[:, 2] < 0.08 * h)]
        turn = 0.0
        if len(toes) > 10 and len(ankle) > 10:
            forward = np.median(toes[:, 1]) - np.median(ankle[:, 1])
            if forward > 0.004 * h:  # toes toward +Y: the model faces +Y, turn it round
                turn = 180.0
    if turn:
        a = np.radians(turn)
        rot = np.array([[np.cos(a), -np.sin(a), 0], [np.sin(a), np.cos(a), 0], [0, 0, 1]])
        p = p @ rot.T
    return p.astype(np.float32), {"height": round(h, 4), "stood_up": up != 2, "turn": float(turn)}


def body_centre(points, height=None):
    """x, y of the body's vertical axis: the middle of the torso's outline at waist and hip height
    (not a mean or median of vertices: dense hands, fingers or a weapon held at the side would pull it)."""
    p = np.asarray(points, np.float64)
    z0 = float(p[:, 2].min())
    h = float(height or (p[:, 2].max() - z0))
    cx = float(np.median(p[:, 0]))
    xs, ys = [], []
    for f in (0.52, 0.6, 0.66):
        s = p[np.abs(p[:, 2] - z0 - f * h) < 0.01 * h]
        if len(s) < 6:
            continue
        runs = _runs(s[:, 0] - cx, BIN * h)
        r = next((r for r in runs if r[0] <= 0 < r[1]), None)
        if r is None:
            continue
        inside = s[(s[:, 0] - cx >= r[0]) & (s[:, 0] - cx < r[1])]
        xs.append(cx + (r[0] + r[1]) / 2)
        ys.append((inside[:, 1].min() + inside[:, 1].max()) / 2)
    if not xs:
        return np.median(p[:, :2], 0)
    return np.array([np.mean(xs), np.mean(ys)])


def _runs(xs, step):
    """Occupied runs along one axis: [(start, end)] of bins with points."""
    if len(xs) == 0:
        return []
    b = np.unique(np.floor(np.asarray(xs) / step).astype(int))
    runs, s = [], b[0]
    for a, n in zip(b[:-1], b[1:]):
        if n - a > 1:
            runs.append((s, a))
            s = n
    runs.append((s, b[-1]))
    return [(s * step, (e + 1) * step) for s, e in runs]


def sections(points, height=None):
    """Width (x) and depth (y) of the body at the TORSO and LEGS heights, as shares of height. The torso
    width is the run through the centre (arms hanging alongside are left out), a leg's is the widest
    run on the left side."""
    p = np.asarray(points, np.float64)
    h = float(height or p[:, 2].max())
    step = BIN * h
    out = {}
    for name, f in list(TORSO.items()) + list(LEGS.items()):
        s = p[np.abs(p[:, 2] - f * h) < 0.008 * h]
        if name in LEGS:
            s = s[s[:, 0] > 0]
        if len(s) < 6:
            out[name] = (0.0, 0.0)
            continue
        runs = _runs(s[:, 0], step)
        if name in LEGS:
            pick = max(runs, key=lambda r: ((s[:, 0] >= r[0]) & (s[:, 0] < r[1])).sum())
        else:
            pick = next((r for r in runs if r[0] <= 0 < r[1]), min(runs, key=lambda r: min(abs(r[0]), abs(r[1]))))
        inside = s[(s[:, 0] >= pick[0]) & (s[:, 0] < pick[1])]
        if pick[1] - pick[0] > 0.4 * h:  # the slice runs into arms held out (T-pose): not a body width
            out[name] = (0.0, 0.0)
            continue
        out[name] = (float(pick[1] - pick[0]) / h, float(np.ptp(inside[:, 1])) / h if len(inside) else 0.0)
    return out


def section_error(a, b):
    """Mean relative difference of two sections() results (the import is b)."""
    errs = []
    for k, (w, d) in b.items():
        if w <= 0 or d <= 0 or k not in a:
            continue
        aw, ad = a[k]
        errs += [abs(aw - w) / w, abs(ad - d) / d]
    return float(np.mean(errs)) if errs else 1.0


def best_macros(measure, grid=(0.0, 0.25, 0.5, 0.75, 1.0), refine=2, muscle_range=(0.0, 1.0)):
    """Search (muscle, weight) to minimise measure(muscle, weight) -> error: a coarse grid, then finer
    grids around the best. A body's sections can't tell muscle from fat, so the character's description
    bounds the muscle (`muscle_range`: a "hulking muscular" giant is never fitted as a fat man).
    Returns (muscle, weight, error)."""
    lo_m, hi_m = muscle_range
    best = None
    span = (grid[1] - grid[0]) if len(grid) > 1 else 0.25
    mgrid = sorted({min(hi_m, max(lo_m, g)) for g in grid})
    cands = [(m, w) for m in mgrid for w in grid]
    for r in range(refine + 1):
        for m, w in cands:
            e = measure(m, w)
            if best is None or e < best[2]:
                best = (m, w, e)
        span /= 2
        m0, w0 = best[0], best[1]
        vals = lambda c, a=0.0, b=1.0: sorted({min(b, max(a, c + k * span)) for k in (-1, 0, 1)})
        cands = [(m, w) for m in vals(m0, lo_m, hi_m) for w in vals(w0)]
    return best


def wrap_moves(verts, normals, near, near_normals, weights, limit, agree=0.35):
    """Per-vertex move onto the import: near - verts where the import is within `limit` and its surface
    faces the same way (normals' dot > agree), times the part weight. Returns (moves, used mask)."""
    v = np.asarray(verts, np.float32)
    d = np.asarray(near, np.float32) - v
    dist = np.linalg.norm(d, axis=1)
    dot = (np.asarray(normals, np.float32) * np.asarray(near_normals, np.float32)).sum(1)
    used = (dist < limit) & (dot > agree) & (np.asarray(weights) > 0)
    # moves fade out toward the limit so the edge of the fitted area doesn't step
    fade = np.clip(1.5 - 1.5 * dist / limit, 0, 1)
    moves = d * (np.asarray(weights, np.float32) * fade * used)[:, None]
    return moves.astype(np.float32), used


def smooth_moves(moves, edges, n_verts, iterations=6, keep=0.5):
    """Laplacian smoothing of the move field over the mesh edges: neighbours agree, so the fitted surface
    has no lumps where the import is noisy and no step where fitting stops. `keep` is how much of
    its own move a vertex keeps each pass."""
    m = np.asarray(moves, np.float32).copy()
    e = np.asarray(edges, np.int64)
    if len(e) == 0:
        return m
    deg = np.bincount(e.ravel(), minlength=n_verts).astype(np.float32)
    deg[deg == 0] = 1
    for _ in range(iterations):
        acc = np.zeros_like(m)
        np.add.at(acc, e[:, 0], m[e[:, 1]])
        np.add.at(acc, e[:, 1], m[e[:, 0]])
        m = keep * m + (1 - keep) * acc / deg[:, None]
    return m


def muscle_range(described, spread=0.2):
    """The muscle values a fit may use, around what the description says (0..1)."""
    d = float(min(1.0, max(0.0, described)))
    return (max(0.0, d - spread), min(1.0, d + spread))


PARTS = (("arms", ("upperarm", "lowerarm", "shoulder", "clavicle")), ("legs", ("upperleg", "lowerleg")),
         ("torso", ("spine", "pelvis", "breast", "neck")))


def part_of(group_name):
    n = group_name.lower()
    for part, prefixes in PARTS:
        if any(n.startswith(p) for p in prefixes):
            return part
    return None
