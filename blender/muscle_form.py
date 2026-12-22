"""Muscle forms sculpted into the 3D body (TECH_GOALS.md goal 1): the masses and separations a manhwa
artist draws, so the body shades and inks with its anatomy instead of as a smooth mannequin.

The anatomy is muscle_logic's: each separation line is (t, angle) points on a bone chain (t along the
chain, angle round it: 0 the front, 90 the outer side, 180 the back). Here every body vertex gets
its own (t, angle) on its chain, so the lines become grooves cut into the surface and the masses
(pecs, deltoids, biceps, triceps, forearms, lats, traps) become bulges, all by the bones, so they fit
any build. Their depth follows the body's muscle (a lean body gets a light pec line and clavicles,
a big one the full map).

`sculpt` is pure numpy (tested); `apply` reads the rig and the mesh inside Blender and adds the
BT_MuscleForm shape key.
"""
from __future__ import annotations

import math

import numpy as np

import muscle_logic as ML

# masses: (name, chain, t, angle, half-length in t, half-width in degrees, strength); side chains
# get them on both sides, torso masses with a non-zero angle are mirrored
MASSES = (
    ("pec", "torso", 0.72, 24, 0.1, 24, 1.0),
    ("lat", "torso", 0.6, 112, 0.16, 22, 0.7),
    ("trap", "clavicle", 0.35, 120, 0.3, 45, 0.9),
    ("deltoid", "upperarm", 0.12, 90, 0.14, 75, 1.2),
    ("biceps", "upperarm", 0.6, 15, 0.2, 45, 1.0),
    ("triceps", "upperarm", 0.45, 160, 0.22, 45, 0.8),
    ("forearm", "lowerarm", 0.22, 55, 0.18, 60, 0.8),
)
GROOVE = 0.008   # m, a separation's depth on a 1.8 m body at full muscle
WIDTH = 0.014     # m, its half-width
MASS = 0.016      # m, a mass's height


def chain_coords(P, a, b, front, outer, bins=24):
    """Each point's place on a chain from a to b: (t, angle in degrees, radius m, radial unit vector).
    The angle is elliptical (the section's own width and depth), measured from the section's middle
    (the spine runs near the back of the torso)."""
    P = np.asarray(P, float)
    a, b = np.asarray(a, float), np.asarray(b, float)
    L = float(np.linalg.norm(b - a))
    ax = (b - a) / max(L, 1e-9)
    fw = np.asarray(front, float) - ax * float(np.dot(front, ax))
    fw /= max(np.linalg.norm(fw), 1e-9)
    ow = np.asarray(outer, float) - ax * float(np.dot(outer, ax)) - fw * float(np.dot(outer, fw))
    if np.linalg.norm(ow) < 0.3:          # the outer side runs along the chain (a clavicle): use up
        up = np.array([0.0, 0.0, 1.0])
        ow = up - ax * float(ax @ up) - fw * float(fw @ up)
    ow /= max(np.linalg.norm(ow), 1e-9)
    t = ((P - a) @ ax) / max(L, 1e-9)
    rel = P - a - np.outer(t * L, ax)
    xf, xo = rel @ fw, rel @ ow
    edges = np.linspace(t.min() - 1e-6, t.max() + 1e-6, bins + 1) if len(t) else np.array([0, 1])
    cf = np.zeros(bins)
    co = np.zeros(bins)
    hf = np.full(bins, np.nan)
    ho = np.full(bins, np.nan)
    for i in range(bins):
        m = (t >= edges[i]) & (t < edges[i + 1])
        if m.sum() >= 6:
            lo, hi = np.percentile(xf[m], [3, 97])
            cf[i], hf[i] = (lo + hi) / 2, max((hi - lo) / 2, 1e-4)
            lo, hi = np.percentile(xo[m], [3, 97])
            co[i], ho[i] = (lo + hi) / 2, max((hi - lo) / 2, 1e-4)
    mids = (edges[:-1] + edges[1:]) / 2
    ok = ~np.isnan(hf)
    if ok.sum() == 0:
        return t, np.zeros_like(t), np.full_like(t, 0.05), np.zeros_like(P)
    f = lambda arr: np.interp(t, mids[ok], arr[ok])
    yf, yo = xf - f(cf), xo - f(co)
    ang = np.degrees(np.arctan2(yo / f(ho), yf / f(hf)))
    radius = (f(ho) + f(hf)) / 2
    rad = np.outer(yf, fw) + np.outer(yo, ow)
    rad /= np.maximum(np.linalg.norm(rad, axis=1, keepdims=True), 1e-9)
    return t, ang, radius, rad


def _wrap(d):
    return (d + 180.0) % 360.0 - 180.0


def _line_dist(t, ang, radius, L, pts, n=40):
    """Distance (m) of each point to a (t, angle) polyline on the surface."""
    s = ML.resample(pts, n)
    best = np.full(len(t), np.inf)
    for ts, a_s in s:
        dt = (t - ts) * L
        da = np.radians(_wrap(ang - a_s)) * radius
        best = np.minimum(best, np.hypot(dt, da))
    return best


def strength(muscle):
    """0 for a soft body, 1 at full muscle."""
    return float(np.clip((float(muscle) - 0.3) / 0.7, 0.0, 1.0))


def sculpt(P, chains, member, muscle=1.0, gender="male", scale=1.0):
    """Offsets (N x 3) carving the anatomy into a body. P: world positions; chains: {key: (a, b, front,
    outer)} with keys like "torso", "upperarm.L"; member: per vertex its chain key or "" (not sculpted);
    scale: the body's height / 1.8 m. Returns (offsets, info)."""
    P = np.asarray(P, float)
    member = np.asarray(member)
    k = strength(muscle)
    D = np.zeros_like(P)
    info = {"strength": round(k, 2), "grooves": 0, "masses": 0}
    if k <= 0:
        return D, info
    lines = ML.lines_for(muscle, gender)
    for key, (a, b, front, outer) in chains.items():
        sel = member == key
        if sel.sum() < 20:
            continue
        name = key.split(".")[0]
        side = key[len(name):]
        t, ang, radius, rad = chain_coords(P[sel], a, b, front, outer)
        L = float(np.linalg.norm(np.asarray(b) - np.asarray(a)))
        push = np.zeros(sel.sum())
        for ln in lines:
            if ln["chain"] != name:
                continue
            variants = [ln["pts"]]
            if name == "torso" and ln["side"] == "both":
                variants = [ln["pts"], [(tt, -aa) for tt, aa in ln["pts"]]]
            for pts in variants:
                d = _line_dist(t, ang, radius, L, pts)
                w = WIDTH * scale
                push -= GROOVE * scale * k * ln["weight"] * np.exp(-(d / w) ** 2)
                info["grooves"] += 1
        for mname, chain, tm, am, dt, da, st in MASSES:
            if chain != name:
                continue
            for a_ in ([am, -am] if (name == "torso" and am) else [am]):
                g = np.exp(-((t - tm) / dt) ** 2 - (_wrap(ang - a_) / da) ** 2)
                push += MASS * scale * k * st * g
                info["masses"] += 1
        D[sel] += rad * push[:, None]
        del side
    info["most_cm"] = round(float(np.linalg.norm(D, axis=1).max()) * 100, 2)
    return D, info


# --- inside Blender -------------------------------------------------------------------------------

CHAIN_GROUPS = {k: v for k, v in ML.CHAINS.items() if k != "neck"}


def apply(basemesh, rig, muscle, gender="male"):
    """Adds the BT_MuscleForm shape key to the base mesh from its rig's rest bones. Returns a report."""
    from mathutils import Vector  # type: ignore
    import manhwa_body as MB
    import face_logic as FL

    if strength(muscle) <= 0:
        return {"skipped": "soft body", "muscle": muscle}
    V = MB._rest(basemesh)
    if len(V) != len(basemesh.data.vertices):
        return {"skipped": "mesh and evaluated mesh differ"}
    mw = np.array(basemesh.matrix_world)
    Pw = V @ mw[:3, :3].T + mw[:3, 3]
    rmw = rig.matrix_world
    front = np.array(rmw.to_3x3() @ Vector((0, -1, 0)))
    xdir = np.array(rmw.to_3x3() @ Vector((1, 0, 0)))
    chains = {}
    names = []
    for cname, bones in CHAIN_GROUPS.items():
        for side in ((".L", ".R") if cname != "torso" else ("",)):
            full = [b + side for b in bones]
            if not all(f in rig.data.bones for f in full):
                continue
            a = np.array(rmw @ rig.data.bones[full[0]].head_local)
            b = np.array(rmw @ rig.data.bones[full[-1]].tail_local)
            outer = xdir * (-1 if side == ".R" else 1)
            chains[cname + side] = (a, b, front, outer)
            names.append((cname + side, full))
    groups = sorted({g for _, f in names for g in f} | {"body"})
    W = MB._weights(basemesh, groups)
    body = W["body"] > 0.5
    score = np.stack([sum(W[g] for g in f) for _, f in names], axis=1)
    best = score.argmax(axis=1)
    member = np.where(body & (score.max(axis=1) > 0.4), np.array([k for k, _ in names])[best], "")
    height = float(Pw[body, 2].max() - Pw[body, 2].min())
    D, info = sculpt(Pw, chains, member, muscle=muscle, gender=gender, scale=height / 1.8)
    # one smooth surface: a few rounds of neighbour averaging over the moved region
    E = np.empty(len(basemesh.data.edges) * 2, dtype=np.int64)
    basemesh.data.edges.foreach_get("vertices", E)
    E = E.reshape(-1, 2)
    moved = np.linalg.norm(D, axis=1) > 1e-7
    for ax_ in range(3):
        D[:, ax_] = FL.smooth_field(D[:, ax_], E, moved, iterations=3)
    Dl = D @ np.linalg.inv(mw[:3, :3]).T
    keys = basemesh.data.shape_keys
    if keys is None:
        basemesh.shape_key_add(name="Basis", from_mix=False)
        keys = basemesh.data.shape_keys
    basis = keys.key_blocks[0]
    co = np.empty(len(basis.data) * 3)
    basis.data.foreach_get("co", co)
    key = basemesh.shape_key_add(name="BT_MuscleForm", from_mix=False)
    key.data.foreach_set("co", (co.reshape(-1, 3) + Dl).ravel())
    key.value = 1.0
    basemesh.data.update()
    info["muscle"] = round(float(muscle), 2)
    info["vertices"] = int(moved.sum())
    return info
