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
    yc = float(np.median(_slice(V, 0.6 * h, band)[:, 1])) if len(_slice(V, 0.6 * h, band)) else 0.0
    # the neck: the narrowest middle slice between the shoulders and the head
    best, neck_z = None, 0.84 * h
    for z in np.linspace(0.78 * h, 0.9 * h, 13):
        s = _slice(V, z, band)
        if len(s) < 8:
            continue
        w = _torso_edge(s[:, 0], 0.02 * h)
        if w is not None and (best is None or w < best):
            best, neck_z = w, z
    # shoulders: the torso's edge a little below the neck
    s = _slice(V, neck_z - 0.06 * h, band)
    edge = _torso_edge(s[s[:, 0] > 0, 0], 0.012 * h) if len(s) else None
    sh_x = min(edge if edge else 0.11 * h, 0.13 * h) * 0.82
    shoulder = np.array([sh_x, yc, neck_z - 0.045 * h])
    # the hand: the farthest point out on the +x side above the knees
    side = V[(V[:, 0] > 0) & (V[:, 2] > 0.3 * h)]
    tip = side[np.argmax(side[:, 0] ** 2 + (side[:, 2] - shoulder[2]) ** 2 * (side[:, 0] > sh_x * 1.5))] \
        if len(side) else shoulder + [0.3 * h, 0, -0.3 * h]
    arm = tip - shoulder
    L = float(np.linalg.norm(arm)) or 0.3 * h
    wrist = shoulder + arm * max(0.0, (L - 0.1 * h)) / L
    elbow = (shoulder + wrist) / 2 + np.array([0, 0.012 * h, 0])
    # legs: the middle of the +x leg at shin height
    s = _slice(V, 0.25 * h, band)
    lx = float(np.median(s[s[:, 0] > 0, 0])) if (s[:, 0] > 0).any() else 0.06 * h
    ly = float(np.median(s[s[:, 0] > 0, 1])) if (s[:, 0] > 0).any() else yc
    return {
        "hips": (0.0, yc, 0.53 * h), "spine_base": (0.0, yc, 0.56 * h), "chest": (0.0, yc, 0.72 * h),
        "neck": (0.0, yc, neck_z - 0.03 * h), "head": (0.0, yc, neck_z + 0.03 * h), "top": (0.0, yc, h),
        "clavicle": (0.02 * h, yc, shoulder[2] + 0.01 * h), "shoulder": tuple(shoulder), "elbow": tuple(elbow),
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
        out.append((name, (0.0, J["hips"][1], zs[i]), (0.0, J["hips"][1], zs[i + 1]), prev))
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
