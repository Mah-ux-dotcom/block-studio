"""Skeletons of imported characters (pure numpy, tested): what each bone is, and a rig for a mesh with none.

Ready-made characters come with any skeleton: Mixamo, Rigify, VRoid/VRM, Unreal, game rigs, or none at
all (a sculpt, a scan, a Blender base mesh). Everything downstream (shot poses, drawn anatomy lines,
framing on the head) speaks MPFB's bone names, so an import is given those names by what each bone
*is*, found from the skeleton's shape rather than its names:

- the trunk is the chain from the root up to the highest bone; legs and arms are the chains that branch
  off it and end low (legs) or out to the side (arms); chains that start above the arms (hair, ears,
  hats) and short chains (twist and helper bones) are left alone;
- along the trunk: below the legs' branch is the root, then the spine up to the arms' branch, then
  the neck and the head;
- along an arm: a short first bone near the middle is the clavicle, the hand is where the fingers
  branch (or the last bone), and the elbow is the joint halfway along; legs the same with the knee
  and the ankle.

Positions are world space with the character standing on z = 0 and facing -Y.
"""
from __future__ import annotations

import numpy as np

SPINE = ("spine05", "spine04", "spine03", "spine02", "spine01")   # bottom to top, MPFB order
NECK = ("neck01", "neck02", "neck03")


def _children(bones):
    kids = {b["name"]: [] for b in bones}
    for b in bones:
        if b.get("parent") in kids:
            kids[b["parent"]].append(b["name"])
    return kids


def _subtree_size(name, kids, memo):
    if name not in memo:
        memo[name] = 1 + sum(_subtree_size(k, kids, memo) for k in kids[name])
    return memo[name]


def _follow(start, kids, memo):
    """The chain from `start` down its largest subtree to a leaf (a limb, without its twist bones)."""
    chain = [start]
    while kids[chain[-1]]:
        chain.append(max(kids[chain[-1]], key=lambda k: _subtree_size(k, kids, memo)))
    return chain


def _split(chain, by, joint_of, total):
    """Split a chain at the joint nearest half its length from the first bone's head."""
    pts = [joint_of(n) for n in chain]
    cum = [0.0]
    for a, b in zip(pts, pts[1:]):
        cum.append(cum[-1] + float(np.linalg.norm(np.subtract(b, a))))
    if len(chain) < 2:
        return chain, []
    half = total / 2.0
    k = min(range(1, len(chain)), key=lambda i: abs(cum[i] - half))
    return chain[:k], chain[k:]


def roles(bones, height):
    """{bone name: MPFB name} for an imported skeleton, and a report. bones: [{name, parent, head, tail}]."""
    if not bones:
        return {}, {"error": "no bones"}
    H = float(height) if height else 1.0
    by = {b["name"]: b for b in bones}
    kids = _children(bones)
    # a bone's end is where its children start (glTF and FBX skeletons are joints: their tails are
    # guessed by the importer and often point anywhere); a leaf keeps its own tail
    ends = {}
    for b in bones:
        ks = kids[b["name"]]
        if ks:
            heads = np.array([by[k]["head"] for k in ks], float)
            ends[b["name"]] = heads[np.argmax(np.linalg.norm(heads - np.asarray(b["head"], float), axis=1))] \
                if len(ks) > 1 and max(len(kids[k]) for k in ks) == 0 else heads.mean(0)
        else:
            ends[b["name"]] = np.asarray(b["tail"], float)
    head_of = lambda n: np.asarray(by[n]["head"], float)
    tail_of = lambda n: ends[n]
    memo = {}
    roots = [b["name"] for b in bones if b.get("parent") not in by]
    root = max(roots, key=lambda r: _subtree_size(r, kids, memo))
    # the trunk: root to the highest bone near the middle
    def path_to(target):
        p = [target]
        while by[p[-1]].get("parent") in by:
            p.append(by[p[-1]]["parent"])
        return p[::-1]
    central = [b["name"] for b in bones if abs(tail_of(b["name"])[0]) < 0.08 * H and abs(head_of(b["name"])[0]) < 0.08 * H]
    under_root = [n for n in central if path_to(n)[0] == root]
    if not under_root:
        return {}, {"error": "no central trunk"}
    top = max(under_root, key=lambda n: (tail_of(n)[2], head_of(n)[2]))
    trunk = path_to(top)
    on_trunk = set(trunk)
    # limbs: chains branching off the trunk
    limbs = []
    for t in trunk:
        for k in kids[t]:
            if k in on_trunk:
                continue
            chain = _follow(k, kids, memo)
            end = tail_of(chain[-1])
            start = head_of(chain[0])
            reach = float(np.linalg.norm(end - start))
            if reach < 0.15 * H:
                continue                                   # twist, helper, breast or jiggle bones
            if start[2] > 0.88 * H:
                continue                                   # hair, ears, hats
            kind = "leg" if end[2] < 0.25 * H else ("arm" if abs(end[0]) > 0.12 * H or end[2] < 0.7 * H else None)
            if kind is None:
                continue
            side = ".L" if np.mean([head_of(n)[0] + tail_of(n)[0] for n in chain]) > 0 else ".R"
            limbs.append({"kind": kind, "side": side, "chain": chain, "branch": t})
    out = {}
    report = {"trunk": len(trunk), "limbs": []}
    # keep one arm and one leg per side: the longest
    picked = {}
    for lb in limbs:
        key = (lb["kind"], lb["side"])
        length = len(lb["chain"]) + float(np.linalg.norm(tail_of(lb["chain"][-1]) - head_of(lb["chain"][0]))) / H
        if key not in picked or length > picked[key][0]:
            picked[key] = (length, lb)
    limbs = [v[1] for v in picked.values()]
    arm_branch = [trunk.index(lb["branch"]) for lb in limbs if lb["kind"] == "arm"]
    leg_branch = [trunk.index(lb["branch"]) for lb in limbs if lb["kind"] == "leg"]
    a_i = max(arm_branch) if arm_branch else int(len(trunk) * 0.7)
    l_i = min(leg_branch) if leg_branch else 0
    # trunk names: root (where the legs leave), spine up to the arms' branch, neck, head
    out[trunk[l_i]] = "root"
    spine = trunk[l_i + 1:a_i + 1]
    if len(spine) == 0 and a_i > l_i:
        spine = [trunk[a_i]]
    names = _spread(SPINE, len(spine))
    for n, m in zip(spine, names):
        out[n] = m
    rest = trunk[a_i + 1:]
    if rest:
        out[rest[-1]] = "head"
        for n, m in zip(rest[:-1], NECK):
            out[n] = m
    # limbs
    for lb in limbs:
        ch, s = list(lb["chain"]), lb["side"]
        if lb["kind"] == "arm":
            first = ch[0]
            if len(ch) >= 3 and abs(head_of(first)[0]) < 0.08 * H and \
                    float(np.linalg.norm(tail_of(first) - head_of(first))) < 0.14 * H:
                out[first] = "clavicle" + s
                ch = ch[1:]
            # the hand: where the fingers branch; with no fingers, the last bone when there are three
            # or more (upper arm, forearm, hand), else none (the forearm is the last bone)
            hand_i = next((i for i, n in enumerate(ch) if len(kids[n]) >= 3 and i > 0), None)
            if hand_i is None:
                hand_i = len(ch) - 1 if len(ch) >= 3 else len(ch)
            arm = ch[:hand_i]
            if hand_i < len(ch):
                out[ch[hand_i]] = "wrist" + s
            end = head_of(ch[hand_i]) if hand_i < len(ch) else tail_of(ch[-1])
            total = float(np.linalg.norm(end - head_of(arm[0]))) if arm else 0.0
            up, low = _split(arm, by, head_of, total) if len(arm) > 1 else (arm, [])
            for n, m in zip(up, ("upperarm01", "upperarm02")):
                out[n] = m + s
            for n, m in zip(low, ("lowerarm01", "lowerarm02")):
                out[n] = m + s
        else:
            # the ankle: the first joint near the floor; the foot runs from there
            ank = next((i for i, n in enumerate(ch) if head_of(n)[2] < 0.12 * H and i > 0), len(ch) - 1)
            leg = ch[:ank]
            out[ch[ank]] = "foot" + s
            if ank + 1 < len(ch):
                out[ch[ank + 1]] = "toe1-1" + s
            total = float(np.linalg.norm(head_of(ch[ank]) - head_of(leg[0]))) if leg else 0.0
            # a short first bone that runs sideways from the pelvis is the hip, not the thigh
            if len(leg) >= 3 and float(np.linalg.norm(tail_of(leg[0]) - head_of(leg[0]))) < 0.08 * H:
                out[leg[0]] = "pelvis" + s
                leg = leg[1:]
                total = float(np.linalg.norm(head_of(ch[ank]) - head_of(leg[0])))
            up, low = _split(leg, by, head_of, total) if len(leg) > 1 else (leg, [])
            for n, m in zip(up, ("upperleg01", "upperleg02")):
                out[n] = m + s
            for n, m in zip(low, ("lowerleg01", "lowerleg02")):
                out[n] = m + s
        report["limbs"].append(lb["kind"] + s)
    report["mapped"] = len(out)
    report["complete"] = all(r in out.values() for r in
                             ("head", "upperarm01.L", "upperarm01.R", "lowerarm01.L", "lowerarm01.R",
                              "upperleg01.L", "upperleg01.R"))
    return out, report


def _spread(names, n):
    """n names out of an ordered tuple, always keeping the first and the last."""
    if n <= 0:
        return []
    if n >= len(names):
        return list(names) + [names[-1] + "_%d" % i for i in range(n - len(names))]
    if n == 1:
        return [names[0]]
    idx = np.round(np.linspace(0, len(names) - 1, n)).astype(int)
    return [names[i] for i in idx]


# ---------------------------------------------------------------- a rig for a mesh with none

def _slice(V, z, band):
    return V[np.abs(V[:, 2] - z) < band]


def _torso_edge(xs, gap):
    """|x| where the middle cluster of a slice ends (the first gap wider than `gap`)."""
    xs = np.sort(np.abs(xs))
    if len(xs) == 0:
        return None
    d = np.diff(xs)
    k = np.nonzero(d > gap)[0]
    return float(xs[k[0]]) if len(k) else float(xs[-1])


def template_joints(V):
    """Joint positions of a standing humanoid mesh (feet on z = 0, facing -Y, arms out or down).
    Returns {joint: (x, y, z)} for the right-hand (+x, .L) side and the middle; mirror for .R."""
    V = np.asarray(V, float)
    h = float(V[:, 2].max() - V[:, 2].min())
    z0 = float(V[:, 2].min())
    V = V - np.array([0, 0, z0])
    band = 0.01 * h

    def centre_y(z, half_w=0.09):
        """Middle of the body front to back at height z (the hands and arms left out)."""
        sl = _slice(V, z, band)
        sl = sl[np.abs(sl[:, 0]) < half_w * h] if len(sl) else sl
        if len(sl) < 8:
            return None
        return float((np.percentile(sl[:, 1], 3) + np.percentile(sl[:, 1], 97)) / 2)

    def width(z):
        sl = _slice(V, z, band)
        return float(np.ptp(sl[:, 0])) if len(sl) >= 8 else None

    # the head's width near the crown, then down to where slices stop being head-width: the chin
    # (a slim neck narrows below it, a giant's traps widen below it)
    hw = [w for w in (width(f * h) for f in (0.93, 0.945, 0.96)) if w]
    head_w = float(np.median(hw)) if hw else 0.08 * h
    chin = 0.87 * h
    for z in np.arange(0.93 * h, 0.8 * h, -0.005 * h):
        w = width(z)
        if w is None:
            continue
        if w < 0.85 * head_w or w > 1.5 * head_w:
            chin = float(z)
            break
    neck_z = chin - 0.02 * h
    yc = centre_y(0.62 * h) or 0.0
    y_chest = centre_y(chin - 0.12 * h) or yc
    y_head = centre_y(chin + 0.05 * h, 0.06) or y_chest
    # shoulders: the joint sits inside the deltoid, a set drop below the chin
    sh_z = chin - 0.065 * h
    s = _slice(V, chin - 0.085 * h, band)          # across the deltoids, below the slope of the traps
    edge = _torso_edge(s[s[:, 0] > 0, 0], 0.012 * h) if len(s) else None
    sh_x = float(np.clip((edge if edge else 0.11 * h) * 0.8, 0.08 * h, 0.15 * h))
    shoulder = np.array([sh_x, y_chest, sh_z])
    # the hand: the farthest point out on the +x side above the knees
    # (out past the torso, above the thighs; reaching out counts double reaching down, so a hand held
    # out sideways and a hand hanging by the hip are both found, and a stray thigh point is not)
    side = V[(V[:, 0] > sh_x * 1.5) & (V[:, 2] > 0.4 * h)]
    score = (side[:, 0] - sh_x) + 0.5 * np.maximum(0.0, shoulder[2] - side[:, 2]) if len(side) else None
    tip = side[np.argmax(score)] if len(side) else shoulder + [0.3 * h, 0, -0.3 * h]
    arm = tip - shoulder
    L = float(np.linalg.norm(arm)) or 0.3 * h
    wrist = shoulder + arm * max(0.0, (L - 0.1 * h)) / L
    elbow = (shoulder + wrist) / 2 + np.array([0, 0.012 * h, 0])
    # legs: the middle of the +x leg at shin height
    s = _slice(V, 0.25 * h, band)
    lx = float(np.median(s[s[:, 0] > 0, 0])) if (s[:, 0] > 0).any() else 0.06 * h
    ly = float(np.median(s[s[:, 0] > 0, 1])) if (s[:, 0] > 0).any() else yc
    return {
        "hips": (0.0, yc, 0.53 * h), "spine_base": (0.0, yc, 0.56 * h), "chest": (0.0, y_chest, 0.72 * h),
        "neck": (0.0, y_chest, neck_z - 0.04 * h), "head": (0.0, y_head, neck_z + 0.01 * h), "top": (0.0, y_head, h),
        "clavicle": (0.02 * h, y_chest, shoulder[2] + 0.01 * h), "shoulder": tuple(shoulder), "elbow": tuple(elbow),
        "wrist": tuple(wrist), "hand": tuple(tip),
        "hip": (lx, ly, 0.5 * h), "knee": (lx, ly - 0.01 * h, 0.28 * h), "ankle": (lx, ly + 0.01 * h, 0.045 * h),
        "toe": (lx, ly - 0.09 * h, 0.01 * h), "_height": h, "_floor": z0,
    }


def template_bones(J):
    """[(name, head, tail, parent)] of an MPFB-named rig on template joints (J from template_joints)."""
    def mirror(p, s):
        return (p[0] * (1 if s == ".L" else -1), p[1], p[2])
    out = [("root", J["hips"], J["spine_base"], None)]
    zs = np.linspace(J["spine_base"][2], J["neck"][2], 6)
    prev = "root"
    for i, name in enumerate(SPINE):
        ys = np.linspace(J["spine_base"][1], J["neck"][1], 6)
        out.append((name, (0.0, float(ys[i]), zs[i]), (0.0, float(ys[i + 1]), zs[i + 1]), prev))
        prev = name
    out.append(("neck01", J["neck"], J["head"], "spine01"))
    out.append(("head", J["head"], J["top"], "neck01"))
    for s in (".L", ".R"):
        out += [
            ("clavicle" + s, mirror(J["clavicle"], s), mirror(J["shoulder"], s), "spine01"),
            ("upperarm01" + s, mirror(J["shoulder"], s), mirror(J["elbow"], s), "clavicle" + s),
            ("lowerarm01" + s, mirror(J["elbow"], s), mirror(J["wrist"], s), "upperarm01" + s),
            ("wrist" + s, mirror(J["wrist"], s), mirror(J["hand"], s), "lowerarm01" + s),
            ("upperleg01" + s, mirror(J["hip"], s), mirror(J["knee"], s), "root"),
            ("lowerleg01" + s, mirror(J["knee"], s), mirror(J["ankle"], s), "upperleg01" + s),
            ("foot" + s, mirror(J["ankle"], s), mirror(J["toe"], s), "lowerleg01" + s),
        ]
    return out


def toe_direction(V):
    """Mean y of the floor-level points minus that of the ankle-height points (negative: the feet point
    to -Y), or None when the feet cannot be told apart."""
    V = np.asarray(V, float)
    z0, h = float(V[:, 2].min()), float(np.ptp(V[:, 2]))
    if h <= 0:
        return None
    floor = V[V[:, 2] < z0 + 0.02 * h]
    ankle = V[(V[:, 2] > z0 + 0.05 * h) & (V[:, 2] < z0 + 0.08 * h)]
    if len(floor) < 5 or len(ankle) < 5:
        return None
    # the forward reach of the toes, against the heel's backward reach
    f_lo, f_hi = np.percentile(floor[:, 1], [2, 98])
    a_lo, a_hi = np.percentile(ankle[:, 1], [2, 98])
    front, back = a_lo - f_lo, f_hi - a_hi        # toes beyond the ankle towards -Y, heel towards +Y
    if abs(front - back) < 0.005 * h:
        return None
    return float(back - front)


def relaxed_arm(side, spread=0.33):
    """The direction an upper arm hangs in a relaxed stance (down, a little out): .L is +x."""
    v = np.array([spread * (1 if side == ".L" else -1), 0.04, -1.0])
    return v / np.linalg.norm(v)


# --- keeping posed arms out of the body -------------------------------------------------------
# Body parts are capsules (a segment and a radius) measured from the character's own mesh, so a
# broad giant and a slim fighter get their own clearances. Pure maths here; poses.py does the posing.

def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _len(a):
    return _dot(a, a) ** 0.5


def _clamp01(t):
    return 0.0 if t < 0 else 1.0 if t > 1 else t


def point_segment(p, a, b):
    """The point of segment a-b closest to p, and its parameter t."""
    ab = _sub(b, a)
    L = _dot(ab, ab)
    t = 0.0 if L < 1e-12 else _clamp01(_dot(_sub(p, a), ab) / L)
    return (a[0] + ab[0] * t, a[1] + ab[1] * t, a[2] + ab[2] * t), t


def segment_closest(a0, a1, b0, b1):
    """Closest points of two segments: (point on a, point on b, distance)."""
    d1, d2, r = _sub(a1, a0), _sub(b1, b0), _sub(a0, b0)
    a, e, f = _dot(d1, d1), _dot(d2, d2), _dot(d2, r)
    if a < 1e-12 and e < 1e-12:
        s = t = 0.0
    elif a < 1e-12:
        s, t = 0.0, _clamp01(f / e)
    else:
        c = _dot(d1, r)
        if e < 1e-12:
            t, s = 0.0, _clamp01(-c / a)
        else:
            b = _dot(d1, d2)
            den = a * e - b * b
            s = _clamp01((b * f - c * e) / den) if den > 1e-12 else 0.0
            t = (b * s + f) / e
            if t < 0:
                t, s = 0.0, _clamp01(-c / a)
            elif t > 1:
                t, s = 1.0, _clamp01((b - c) / a)
    pa = (a0[0] + d1[0] * s, a0[1] + d1[1] * s, a0[2] + d1[2] * s)
    pb = (b0[0] + d2[0] * t, b0[1] + d2[1] * t, b0[2] + d2[2] * t)
    return pa, pb, _len(_sub(pa, pb))


def penetration(cap_a, cap_b, slack=0.0):
    """How deep two capsules (a0, a1, r) overlap (<= 0: clear), with the closest points."""
    pa, pb, d = segment_closest(cap_a[0], cap_a[1], cap_b[0], cap_b[1])
    return cap_a[2] + cap_b[2] - slack - d, pa, pb


def clearing_turn(pivot, pa, pb, depth, fallback=(0.0, -1.0, 0.0), margin=1.15, cap_deg=15.0):
    """The turn about `pivot` (axis, degrees) that moves point pa (on the arm) away from pb (on the
    body) by `depth`. When pa is right on pb's line the push goes along `fallback` (in front)."""
    import math
    n = _sub(pa, pb)
    if _len(n) < 1e-6:
        n = fallback
    ln = _len(n)
    n = (n[0] / ln, n[1] / ln, n[2] / ln)
    lever = _sub(pa, pivot)
    arm = _len(lever)
    if arm < 1e-6:
        return None, 0.0
    axis = _cross(lever, n)
    if _len(axis) < 1e-6:                      # pushing straight along the arm: swing forward instead
        axis = _cross(lever, fallback)
        if _len(axis) < 1e-6:
            return None, 0.0
    la = _len(axis)
    axis = (axis[0] / la, axis[1] / la, axis[2] / la)
    deg = min(cap_deg, math.degrees(depth * margin / arm))
    return axis, deg
