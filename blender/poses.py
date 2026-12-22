"""Shot poses: what a character is doing in one panel (arms raised, a clap, reaching toward the camera),
put on top of the pose the character was built in and taken off again after the shot.

Directions are in the character's own frame (it faces -Y, its left side is +X, +Z is up) and are aimed
bone by bone, parent first, so they work on any MPFB/MakeHuman rig whatever its proportions. Only the
left side is written; the right side is its mirror unless a pose gives both. No AI and no pose files:
BlockTales' own small pose set, the same for every character.
"""
from __future__ import annotations

import math

# name -> list of (bone, (x, y, z)) in the character's frame; ".L" entries are mirrored to ".R"
SHOT_POSES = {
    "standing": [],
    # both arms up over the head (cheering, chanting, surrender)
    "arms_raised": [("upperarm01.L", (0.38, 0.05, 1.0)), ("lowerarm01.L", (0.22, 0.0, 1.0))],
    # one arm straight up, open hand (hailing, volunteering, "over here")
    "arm_raised": [("upperarm01.R", (-0.22, 0.02, 1.0)), ("lowerarm01.R", (-0.1, -0.04, 1.0)),
                   ("upperarm01.L", (0.28, 0.04, -1.0)), ("lowerarm01.L", (0.12, -0.12, -1.0))],
    # one fist pumped up: the upper arm out and up past the shoulder, the elbow bent, the forearm
    # upright with the fist over it (a chanting crowd mixes this with arms_raised)
    "fist_raised": [("upperarm01.R", (-0.8, -0.15, 0.42)), ("lowerarm01.R", (-0.12, -0.2, 1.0)),
                    ("upperarm01.L", (0.28, 0.04, -1.0)), ("lowerarm01.L", (0.12, -0.12, -1.0))],
    # palms brought together in front of the chest
    "clap": [("upperarm01.L", (0.2, -0.85, -0.45)), ("lowerarm01.L", (-0.8, -0.6, 0.1))],
    # both hands thrust forward, apart (grabbing, closing in on someone)
    "reach": [("upperarm01.L", (0.22, -1.0, 0.1)), ("lowerarm01.L", (-0.3, -1.0, 0.12))],
    # arms folded across the chest
    "arms_crossed": [("upperarm01.L", (0.25, -0.35, -1.0)), ("lowerarm01.L", (-0.9, -0.35, 0.12)),
                     ("upperarm01.R", (-0.25, -0.35, -1.0)), ("lowerarm01.R", (0.9, -0.4, 0.05))],
    # a fighting guard: fists up in front of the face
    "guard": [("upperarm01.L", (0.35, -0.5, -0.8)), ("lowerarm01.L", (-0.35, -0.7, 0.6))],
}


# hands closed into fists in these poses (sides as given in the pose; .L entries mirrored)
FISTS = {"fist_raised": (".R",), "guard": (".L", ".R")}


def mirror(bone, d):
    """The right-side twin of a left-side move (and the other way round)."""
    if bone.endswith(".L"):
        return bone[:-2] + ".R", (-d[0], d[1], d[2])
    if bone.endswith(".R"):
        return bone[:-2] + ".L", (-d[0], d[1], d[2])
    return bone, d


def moves(name):
    """The full list of (bone, direction) for a shot pose, mirrored sides filled in, parents first."""
    given = SHOT_POSES.get(name)
    if given is None:
        raise KeyError(f"Unknown shot pose '{name}'. Known: {', '.join(SHOT_POSES)}")
    out = list(given)
    have = {b for b, _ in given}
    for bone, d in given:
        twin, td = mirror(bone, d)
        if twin not in have:
            out.append((twin, td))
            have.add(twin)
    # upper arms before lower arms, so a forearm is aimed after its parent has moved
    return sorted(out, key=lambda m: (0 if "upper" in m[0] else 1, m[0]))


def save_pose(rig):
    """Every bone's own transform, to put the build pose back after a shot."""
    return {pb.name: pb.matrix_basis.copy() for pb in rig.pose.bones}


def restore_pose(rig, saved):
    for name, m in saved.items():
        pb = rig.pose.bones.get(name)
        if pb is not None:
            pb.matrix_basis = m
    import bpy  # type: ignore
    for o in bpy.data.objects:   # the biceps relax with the arms
        sk = o.data.shape_keys if o.type == "MESH" else None
        for key in ("BT_flex", "BT_fist"):   # the biceps relax and the hands open with the arms
            if sk and sk.key_blocks.get(key):
                sk.key_blocks[key].value = 0.0


SKIP_SMOOTH = ("hair", "brow", "lash", "eye", "teeth", "tongue")


def deform_meshes(rig):
    import bpy  # type: ignore
    out = []
    for o in bpy.data.objects:
        if o.type != "MESH":
            continue
        if any(m.type == "ARMATURE" and m.object == rig for m in o.modifiers):
            out.append(o)
    return out


def clean_deform(rig):
    """Bend joints the way a figure drawing would: no pinched elbows, no wrung-towel forearms, no
    collapsing shoulders. On every skin and clothing mesh the skeleton moves:
    - plain linear skinning: dual quaternions were tried and balloon the shoulder into a wing when an
      arm goes overhead (tested 2026-12-22 on MPFB and imported bodies), so they stay off;
    - a corrective smooth, bound in the rest pose, irons out the dents and lumps bending leaves,
      without blurring the character's own shape (it only smooths what the pose changed).
    Done once per character; any shot pose then uses it."""
    import bpy  # type: ignore
    meshes = deform_meshes(rig)

    def ready(o):
        cs = o.modifiers.get("BT_CleanBend")
        skip = any(k in o.name.lower() for k in SKIP_SMOOTH) or len(o.data.vertices) < 200
        return skip or (cs is not None and cs.is_bind)

    # every mesh is checked, not a flag on the rig: a mesh copied in a scene (crowds, render passes)
    # keeps the modifier but loses its rest-pose binding
    if rig.get("bt_clean_deform") == 2 and all(ready(o) for o in meshes):
        return 0
    keep = rig.data.pose_position
    rig.data.pose_position = "REST"
    bpy.context.view_layer.update()
    done = 0
    for o in meshes:
        arm = next(m for m in o.modifiers if m.type == "ARMATURE" and m.object == rig)
        arm.use_deform_preserve_volume = False
        if any(k in o.name.lower() for k in SKIP_SMOOTH) or len(o.data.vertices) < 200:
            continue
        cs = o.modifiers.get("BT_CleanBend") or o.modifiers.new("BT_CleanBend", "CORRECTIVE_SMOOTH")
        cs.smooth_type = "LENGTH_WEIGHTED"
        cs.iterations = 10
        cs.factor = 0.5
        cs.rest_source = "BIND"
        cs.use_pin_boundary = True
        # straight after the skeleton, before subdivision or anything else
        idx = list(o.modifiers).index(arm) + 1
        with bpy.context.temp_override(object=o, active_object=o):
            bpy.ops.object.modifier_move_to_index(modifier=cs.name, index=idx)
            if cs.is_bind:
                bpy.ops.object.correctivesmooth_bind(modifier=cs.name)   # unbind
            bpy.ops.object.correctivesmooth_bind(modifier=cs.name)
        done += 1
    rig.data.pose_position = keep
    rig["bt_clean_deform"] = 2
    bpy.context.view_layer.update()
    return done


# body parts as capsules: name -> (vertex groups, bone whose head starts it, bone whose head ends it)
def shown_vertices(o):
    """Indices of the vertices a Mask modifier leaves visible (MPFB meshes carry hidden helper
    geometry, e.g. skirt and tights helpers weighted to the arms), or None when nothing is masked."""
    keep = None
    for m in o.modifiers:
        if m.type != "MASK" or not m.show_render or m.mode != "VERTEX_GROUP" or not m.vertex_group:
            continue
        vg = o.vertex_groups.get(m.vertex_group)
        if vg is None:
            continue
        inside = {v.index for v in o.data.vertices for g in v.groups if g.group == vg.index and g.weight > m.threshold}
        sel = inside if not m.invert_vertex_group else {v.index for v in o.data.vertices} - inside
        keep = sel if keep is None else keep & sel
    return keep


def _part_groups(name, side=""):
    n = name.lower()
    if n.startswith("head") or n.startswith("jaw") or n.startswith("eye") or n.startswith("special"):
        return "head"
    if n.startswith("neck"):
        return "neck"
    if n.startswith("spine") or n.startswith("breast") or n.startswith("pectoral"):
        return "torso"
    for part, keys in (("upper", ("upperarm",)), ("fore", ("lowerarm",)),
                       ("hand", ("wrist", "finger", "metacarpal", "thumb"))):
        if any(n.startswith(k) for k in keys):
            return part + (".L" if n.endswith(".l") else ".R" if n.endswith(".r") else "")
    return None


def _bone_head(rig, name, rest):
    b = rig.data.bones.get(name) if rest else rig.pose.bones.get(name)
    if b is None:
        return None
    return (b.head_local if rest else b.head).copy()


def _segments(rig, rest, hand_reach):
    """Armature-space segments of the body parts, at rest or as posed."""
    from mathutils import Vector  # type: ignore
    H = lambda n: _bone_head(rig, n, rest)  # noqa: E731
    spines = sorted([b.name for b in rig.data.bones if b.name.startswith("spine")])
    seg = {}
    if "head" in rig.data.bones:
        b = rig.data.bones["head"] if rest else rig.pose.bones["head"]
        t = (b.tail_local if rest else b.tail).copy()
        seg["head"] = (H("head"), t)
    if spines and H("neck01") is not None:
        seg["torso"] = (H(spines[-1]), H("neck01"))
        if H("head") is not None:
            seg["neck"] = (H("neck01"), H("head"))
    for s in (".L", ".R"):
        sh, el, wr = H("upperarm01" + s), H("lowerarm01" + s), H("wrist" + s)
        if sh is None or el is None or wr is None:
            continue
        seg["upper" + s] = (sh, el)
        seg["fore" + s] = (el, wr)
        reach = hand_reach.get(s, 0.0)
        rb = rig.data.bones["wrist" + s]
        d = (rb.head_local - rig.data.bones["lowerarm01" + s].head_local).normalized()   # rest forearm line
        if not rest:   # carried by the wrist's pose
            d = (rig.pose.bones["wrist" + s].matrix.to_3x3() @ rb.matrix_local.to_3x3().inverted() @ d).normalized()
        seg["hand" + s] = (wr, wr + d * reach)
    return seg


def body_capsules(rig):
    """Radius of each body part, measured from the character's own rest mesh (cached on the rig)."""
    import json
    from mathutils import Vector  # type: ignore
    import rig_logic as RL
    if rig.get("bt_capsules5"):
        return json.loads(rig["bt_capsules5"])
    inv = rig.matrix_world.inverted()
    pts = {}
    for o in deform_meshes(rig):
        if any(k in o.name.lower() for k in SKIP_SMOOTH[:3]):
            continue
        # only groups that move with a bone: MPFB meshes also carry helper groups ("body", "Mid",
        # "joint-...") at full weight, which would otherwise win every vertex
        bones = rig.data.bones
        names = {vg.index: _part_groups(vg.name) for vg in o.vertex_groups if vg.name in bones}
        M = inv @ o.matrix_world
        shown = shown_vertices(o)
        co = _rest_coords(o)   # the character's own shape: MPFB keeps the body in shape keys
        for v in o.data.vertices:
            if shown is not None and v.index not in shown:
                continue
            gs = [g for g in v.groups if g.group in names]
            if not gs:
                continue
            g = max(gs, key=lambda x: x.weight)
            part = names.get(g.group)
            if part and g.weight > 0.5:
                pts.setdefault(part, []).append(M @ Vector(tuple(co[v.index])))
    # how far the hand reaches past the wrist
    reach = {}
    for s in (".L", ".R"):
        el, wr = _bone_head(rig, "lowerarm01" + s, True), _bone_head(rig, "wrist" + s, True)
        if el is None or wr is None or not pts.get("hand" + s):
            continue
        d = (wr - el).normalized()
        reach[s] = max(0.0, max((p - wr).dot(d) for p in pts["hand" + s]))
    seg = _segments(rig, True, reach)
    radii = {}
    for part, (a, b) in seg.items():
        P = pts.get(part)
        if not P or len(P) < 8:
            continue
        ds = sorted((p - Vector(RL.point_segment(tuple(p), tuple(a), tuple(b))[0])).length for p in P)
        radii[part] = ds[len(ds) // 2]
    # the torso's real front surface by height (2 cm bands): a chest is wider than it is deep, so
    # the round capsule above overstates its depth
    front = {}
    for q in pts.get("torso", []):
        b = int(round(q.z / 0.02))
        front[b] = min(front.get(b, q.y), q.y)
    out = {"radii": radii, "reach": reach, "front": {str(b): round(y, 4) for b, y in front.items()}}
    rig["bt_capsules5"] = json.dumps(out)
    return out


ARM_VS_BODY = (("fore", "head"), ("hand", "head"), ("upper", "head"), ("fore", "neck"), ("hand", "neck"),
               ("fore", "torso"), ("hand", "torso"))


def clear_arms(rig, shrink=0.9, steps=24, skip=()):
    """Swing each arm about its shoulder until its forearm and hand stay out of the head, neck and
    torso (and the upper arm out of the head). Overlap already there in the rest pose (a big arm
    resting on a big chest) is allowed. Returns the degrees turned per side."""
    import bpy  # type: ignore
    from mathutils import Matrix, Vector  # type: ignore
    import rig_logic as RL
    caps = body_capsules(rig)
    R, reach = caps["radii"], {k: v for k, v in caps["reach"].items()}
    rest = _segments(rig, True, reach)
    fwd = tuple(rig.matrix_world.inverted().to_3x3() @ (rig.matrix_world.to_3x3() @ Vector((0, -1, 0))))
    turned = {}
    for s in (".L", ".R"):
        pb = rig.pose.bones.get("upperarm01" + s)
        if pb is None:
            continue
        pairs = [(a + s, b) for a, b in ARM_VS_BODY if a + s in R and b in R and a + s in rest and b in rest
                 and b not in skip]
        base = {}
        for a, b in pairs:
            base[(a, b)] = max(0.0, RL.penetration((tuple(rest[a][0]), tuple(rest[a][1]), R[a] * shrink),
                                                   (tuple(rest[b][0]), tuple(rest[b][1]), R[b] * shrink))[0])
        total = 0.0
        for _ in range(steps):
            bpy.context.view_layer.update()
            seg = _segments(rig, False, reach)
            worst = None
            for a, b in pairs:
                d, pa, pc = RL.penetration((tuple(seg[a][0]), tuple(seg[a][1]), R[a] * shrink),
                                           (tuple(seg[b][0]), tuple(seg[b][1]), R[b] * shrink))
                d -= base[(a, b)]
                if d > 0.004 and (worst is None or d > worst[0]):
                    worst = (d, pa, pc)
            if worst is None:
                break
            axis, deg = RL.clearing_turn(tuple(pb.head), worst[1], worst[2], worst[0], fallback=fwd)
            if axis is None or deg < 0.05:
                break
            h = pb.head.copy()
            rot = Matrix.Rotation(math.radians(deg), 4, Vector(axis))
            pb.matrix = Matrix.Translation(h) @ rot @ Matrix.Translation(-h) @ pb.matrix
            total += deg
        if total:
            turned[s] = round(total, 1)
    bpy.context.view_layer.update()
    return turned


# --- the shoulder girdle and the arm's own muscles respond to the pose -----------------------------
# An arm is not a hinge on the side of the torso. Raising it past about 30 degrees rotates the shoulder
# blade and lifts the collarbone (roughly one degree of girdle for every two of the arm, the
# "scapulohumeral rhythm"); reaching forward or across slides the shoulder blade forward around the
# ribs (protraction), pulling the arms back draws it in. Bending the elbow shortens and thickens the
# biceps. These are applied for every pose, from the pose's own arm directions.

def girdle_turns(d):
    """(elevation, protraction) in degrees of the collarbone for an upper-arm direction d in the
    character's frame (x out to its side, -y forward, z up), for the .L side. Pure maths."""
    dx, dy, dz = d
    n = (dx * dx + dy * dy + dz * dz) ** 0.5 or 1.0
    dx, dy, dz = dx / n, dy / n, dz / n
    raise_deg = math.degrees(math.acos(max(-1.0, min(1.0, -dz))))     # 0 hanging down, 180 straight up
    elevation = min(32.0, max(0.0, raise_deg - 30.0) / 3.0)
    forward = max(0.0, -dy)
    across = max(0.0, -dx)                                             # pointing toward the other side
    protraction = min(22.0, 14.0 * forward + 18.0 * across) - min(10.0, 10.0 * max(0.0, dy))
    return elevation, protraction


def _turn_about(pb, axis, deg):
    """Rotate a pose bone about its head, around an armature-space axis."""
    from mathutils import Matrix, Vector  # type: ignore
    if abs(deg) < 0.05 or Vector(axis).length < 1e-6:
        return
    h = pb.head.copy()
    pb.matrix = Matrix.Translation(h) @ Matrix.Rotation(math.radians(deg), 4, Vector(axis).normalized()) \
        @ Matrix.Translation(-h) @ pb.matrix


GIRDLE_SHARE = {"clavicle": 0.35, "shoulder01": 0.65}   # where the girdle's turn happens, by bone


def move_girdle(rig, side, d, share=None):
    """Turn the shoulder girdle for the arm direction d (character frame, .L-side numbers mirrored
    for .R). Most of the lift happens at its outer end (the shoulder blade rotating up, `shoulder01`
    on MPFB rigs), the rest at the collarbone's root, so the arm's pivot rises without hunching the
    trapezius. A rig with only a collarbone turns it alone. Returns (elevation, protraction)."""
    import bpy  # type: ignore
    from mathutils import Vector  # type: ignore
    share = dict(share or GIRDLE_SHARE)
    bones = [(rig.pose.bones.get(n + side), w) for n, w in share.items()]
    bones = [(pb, w) for pb, w in bones if pb is not None]
    if not bones:
        return None
    total = sum(w for _pb, w in bones)
    sx = 1.0 if side == ".L" else -1.0
    elev, prot = girdle_turns((d[0] * sx, d[1], d[2]))
    up, fwd = Vector((0, 0, 1)), Vector((0, -1, 0))
    for pb, w in bones:   # root first: the collarbone, then the shoulder blade on it
        bpy.context.view_layer.update()
        c = (pb.tail - pb.head).normalized()             # armature space = character frame
        _turn_about(pb, c.cross(up), elev * w / total)
        bpy.context.view_layer.update()
        c = (pb.tail - pb.head).normalized()
        _turn_about(pb, c.cross(fwd), prot * w / total)
    bpy.context.view_layer.update()
    return round(elev, 1), round(prot, 1)


def palm_turn(rig, side):
    """Turn the forearm's twist so the palm faces the way a raised or reaching arm holds it: the
    thumb side up/forward rather than the rest pose's palm-forward twist carried up with the arm.
    Uses the forearm twist bone (lowerarm02) where the rig has one."""
    import bpy  # type: ignore
    from mathutils import Vector  # type: ignore
    tw = rig.pose.bones.get("lowerarm02" + side)
    index, pinky = rig.pose.bones.get("finger2-1" + side), rig.pose.bones.get("finger5-1" + side)
    up = rig.pose.bones.get("upperarm01" + side)
    if tw is None or index is None or pinky is None or up is None:
        return None
    bpy.context.view_layer.update()
    arm = (up.tail - up.head).normalized()
    if arm.z < 0.2:                                            # only for arms raised above the shoulder
        return None
    axis = (tw.tail - tw.head).normalized()
    # wanted: the knuckle line (index -> little finger) pointing back, away from the face's view, so
    # the palm faces inward toward the head and the thumb side faces forward
    want = Vector((0, 1, 0))
    want = (want - axis * want.dot(axis))
    if want.length < 1e-4:
        return None
    want.normalize()

    def misaim():
        k = pinky.head - index.head
        k = (k - axis * k.dot(axis)).normalized()
        return k.angle(want)

    base = tw.matrix.copy()
    best = (misaim(), 0)
    for deg in range(-90, 91, 10):
        tw.matrix = base
        _turn_about(tw, axis, deg)
        bpy.context.view_layer.update()
        best = min(best, (misaim(), deg))
    tw.matrix = base
    _turn_about(tw, axis, best[1] * 0.8)
    bpy.context.view_layer.update()
    return best[1]


def make_fist(rig, side):
    """Close a hand into a fist: every finger curled hard at all three knuckles (more toward the
    little finger), the thumb laid across the index finger. The curl direction is the one the
    build's relaxed hand already uses. A rig without finger bones keeps its hand as it is."""
    import mpfb_build as MB
    pbs = [rig.pose.bones.get(f"finger{f}-{j}{side}") for f in (2, 3, 4, 5) for j in (1, 2, 3)]
    if any(pb is None for pb in pbs):
        return None
    mid = rig.pose.bones[f"finger3-2{side}"]
    e = mid.matrix_basis.to_euler("XYZ").x
    sign = 1.0 if e >= 0 else -1.0
    target = {1: 72, 2: 95, 3: 62}
    for f in (2, 3, 4, 5):
        for j in (1, 2, 3):
            pb = rig.pose.bones[f"finger{f}-{j}{side}"]
            now = math.degrees(pb.matrix_basis.to_euler("XYZ").x)
            MB._turn_local(rig, pb, "X", sign * (target[j] + (f - 2) * 3) - now)
    thumb = MB.tuck_thumb(rig, side, share=0.95, limit=60)
    return {"curl_sign": sign, "thumb": thumb}


FIST_KNUCKLE = 0.45   # the knuckle line, as a share of the hand's reach past the wrist
FIST_CURL = 3.3       # radians the fingers roll through, tip to knuckle (about 190 degrees)


def mesh_fist(rig, sides):
    """Close the hands of a rig that has no finger bones (skeletons made for bare models): past the
    knuckle line the hand mesh rolls up around an axis on the palm side, the fingers wrapping into a
    fist, written into one shape key (BT_fist) at rest so it moves with the wrist. The palm is taken
    to face the body's middle in the rest pose (down when the arm is straight out to the side)."""
    import bpy  # type: ignore
    import numpy as np
    from mathutils import Vector  # type: ignore
    caps = body_capsules(rig)
    done = {}
    for o in deform_meshes(rig):
        if any(k in o.name.lower() for k in SKIP_SMOOTH) or len(o.data.vertices) < 200:
            continue
        kb = o.data.shape_keys.key_blocks.get("BT_fist") if o.data.shape_keys else None
        if not sides:
            if kb is not None:
                kb.value = 0.0
            continue
        co = _rest_coords(o)
        M = o.matrix_world.inverted() @ rig.matrix_world
        M3, Mt = np.array(M.to_3x3(), np.float32), np.array(M.translation, np.float32)
        shown = shown_vertices(o)
        disp = np.zeros_like(co)
        for sd in sides:
            reach = caps["reach"].get(sd, 0.0)
            if reach <= 0 or "wrist" + sd not in rig.data.bones:
                continue
            groups = {vg.index for vg in o.vertex_groups if vg.name in rig.data.bones and _part_groups(vg.name) == "hand" + sd}
            idx = []
            for v in o.data.vertices:
                if shown is not None and v.index not in shown:
                    continue
                gs = [g for g in v.groups if g.group in groups and g.weight > 0.5]
                if gs:
                    idx.append(v.index)
            if not idx:
                continue
            idx = np.array(idx)
            wr = rig.data.bones["wrist" + sd].head_local
            el = rig.data.bones["lowerarm01" + sd].head_local
            fa = (wr - el).normalized()
            # the hand's own axes (in mesh space): longest = along the fingers, thinnest = through
            # the palm. The rest hand is rarely in line with the forearm, or its palm square to it.
            Wm = M3 @ np.array(wr, np.float32) + Mt
            Hp = co[idx]
            C = Hp - Hp.mean(0)
            _w, V = np.linalg.eigh(C.T @ C)
            fam = M3 @ np.array(fa, np.float32)
            a = V[:, 2] * (1.0 if V[:, 2] @ fam >= 0 else -1.0)
            nn = V[:, 0]
            mid = Vector((-wr.x, 0, 0))                 # the palm faces the body's middle at rest
            guess = mid - fa * mid.dot(fa)
            guess = guess if guess.length > 0.2 * mid.length and mid.length > 1e-4 else Vector((0, 0, -1))
            if nn @ (M3 @ np.array(guess, np.float32)) < 0:
                nn = -nn
            span = (Hp - Wm) @ a
            reach = float(span.max())
            K = Wm + a * (FIST_KNUCKLE * reach) + nn * float(((Hp - Wm) @ nn).mean())
            L = reach * (1 - FIST_KNUCKLE)
            rho = L / FIST_CURL
            P = co[idx] - K
            sa, y = P @ a, P @ nn
            lat = P - np.outer(sa, a) - np.outer(y, nn)
            on = sa > 0
            phi = np.clip(sa / rho, 0, FIST_CURL)
            extra = np.maximum(sa - rho * FIST_CURL, 0)            # anything past the tip carries on
            r = np.maximum(rho - y, rho * 0.15)
            lat = lat * (1 - 0.45 * np.clip(phi / 1.5, 0, 1))[:, None]   # the fingers close together
            new = lat + np.outer(rho - r * np.cos(phi), nn) + np.outer(r * np.sin(phi), a)
            tan = np.outer(np.cos(phi), a) + np.outer(np.sin(phi), nn)
            new += tan * extra[:, None]
            d = np.where(on[:, None], new - P, 0.0)
            disp[idx] += d
            done[sd] = int(on.sum())
        if not done:
            if kb is not None:
                kb.value = 0.0
            continue
        if not o.data.shape_keys:
            o.shape_key_add(name="Basis", from_mix=False)
        if kb is None:
            kb = o.shape_key_add(name="BT_fist", from_mix=False)
        basis = np.empty(len(co) * 3, np.float32)
        o.data.shape_keys.reference_key.data.foreach_get("co", basis)
        kb.data.foreach_set("co", (basis.reshape(-1, 3) + disp).ravel())
        kb.value = 1.0
        o.data.update()
    bpy.context.view_layer.update()
    return done


def _rest_coords(o):
    """Mesh-space rest coordinates with the mesh's active shape keys mixed in (N x 3)."""
    import numpy as np
    n = len(o.data.vertices)
    co = np.empty(n * 3, np.float32)
    o.data.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    sk = o.data.shape_keys
    if sk is None:
        return co
    basis = np.empty(n * 3, np.float32)
    sk.reference_key.data.foreach_get("co", basis)
    basis = basis.reshape(-1, 3)
    out = basis.copy()
    for kb in sk.key_blocks:
        if kb == sk.reference_key or kb.mute or kb.value == 0 or kb.name in ("BT_flex", "BT_fist"):
            continue
        k = np.empty(n * 3, np.float32)
        kb.data.foreach_get("co", k)
        out += kb.value * (k.reshape(-1, 3) - basis)
    return out


def arm_raise(rig, side):
    """0 for an arm at the side or held out, rising to 1 as the upper arm goes overhead."""
    pb = rig.pose.bones.get("upperarm01" + side)
    if pb is None:
        return 0.0
    d = (pb.tail - pb.head).normalized()          # armature space = the character's frame
    deg = math.degrees(math.acos(max(-1.0, min(1.0, -d.z))))
    return max(0.0, min(1.0, (deg - 75.0) / 75.0))


CHEST_HOLD = 0.75   # how much of the arm's pull on the chest wall is taken off with an arm overhead


def chest_hold(rig, o, co, raise_by_side):
    """Rest-space offsets (N x 3) that keep the chest wall with the ribcage when an arm goes up.
    Skin on the side of the chest is partly weighted to the upper arm, so a raised arm drags the
    ribs up and out (the chest widens, the armpit fills in). For those vertices the arm's share is
    eased off by CHEST_HOLD x how far the arm is raised, and the offset that lands each vertex there
    after the skeleton moves is solved from the skinning matrices (the deform is linear in the rest
    position, so it is exact)."""
    import numpy as np
    from mathutils import Matrix, Vector  # type: ignore
    disp = np.zeros_like(co)
    if not any(v > 0 for v in raise_by_side.values()):
        return disp
    bones = rig.data.bones
    G = o.matrix_world.inverted() @ rig.matrix_world
    Gi = G.inverted()
    skin = {}
    for vg in o.vertex_groups:
        if vg.name in bones:
            pb = rig.pose.bones[vg.name]
            skin[vg.index] = (vg.name, G @ pb.matrix @ bones[vg.name].matrix_local.inverted() @ Gi)
    for v in o.data.vertices:
        gs = [(g.group, g.weight) for g in v.groups if g.group in skin and g.weight > 0]
        if not gs:
            continue
        top = max(gs, key=lambda x: x[1])
        if not skin[top[0]][0].startswith("spine"):
            continue
        tot = sum(w for _g, w in gs)
        arm, rest = {}, {}
        for gi, w in gs:
            name = skin[gi][0]
            side = name[-2:]
            if name.startswith(("upperarm01", "upperarm02")) and raise_by_side.get(side, 0) > 0:
                arm[gi] = (w / tot, side)
            else:
                rest[gi] = w / tot
        if not arm or not rest:
            continue
        new = dict(rest)
        moved = 0.0
        for gi, (w, side) in arm.items():
            keep = w * (1 - CHEST_HOLD * raise_by_side[side])
            new[gi] = keep
            moved += w - keep
        rs = sum(rest.values())
        for gi in rest:
            new[gi] += moved * rest[gi] / rs
        old = {gi: w for gi, (w, _s) in arm.items()}
        old.update(rest)
        A = sum((skin[gi][1] * w for gi, w in old.items()), Matrix.Diagonal((0, 0, 0, 0)))
        B = sum((skin[gi][1] * w for gi, w in new.items()), Matrix.Diagonal((0, 0, 0, 0)))
        x = Vector(tuple(co[v.index]))
        want = B @ x
        now = A @ x
        try:
            d = A.to_3x3().inverted() @ (want - now)
        except ValueError:
            continue
        disp[v.index] = tuple(d)
    return disp


def flex_arms(rig):
    """Bend the elbow, the biceps bunches up: a pose-driven bulge on the side the forearm folds to,
    peaking a little past the middle of the upper arm, as big as the bend and the build's muscle.
    Written into one shape key, BT_flex, rebuilt for every pose (0 when the arms are straight)."""
    import bpy  # type: ignore
    import numpy as np
    from mathutils import Vector  # type: ignore
    muscle = float(rig.get("bt_muscle", 0.5))
    bpy.context.view_layer.update()
    sides = {}
    for s in (".L", ".R"):
        up, lo = rig.pose.bones.get("upperarm01" + s), rig.pose.bones.get("lowerarm01" + s)
        wr = rig.pose.bones.get("wrist" + s)
        if not (up and lo and wr):
            continue
        u = (lo.head - up.head).normalized()
        f = (wr.head - lo.head).normalized()
        bend = math.degrees(u.angle(f))
        amount = max(0.0, min(1.0, (bend - 15.0) / 95.0))
        if amount <= 0:
            continue
        # the fold direction, in the upper arm's rest frame (armature space)
        rb = rig.data.bones["upperarm01" + s]
        R = up.matrix.to_3x3() @ rb.matrix_local.to_3x3().inverted()
        fr = R.inverted() @ f
        ua = (rig.data.bones["lowerarm01" + s].head_local - rb.head_local)
        fr = fr - ua.normalized() * fr.dot(ua.normalized())
        if fr.length < 1e-4:
            continue
        sides[s] = (amount, rb.head_local.copy(), rig.data.bones["lowerarm01" + s].head_local.copy(), fr.normalized())
    raised = {s: arm_raise(rig, s) for s in (".L", ".R")}
    done = {}
    for o in deform_meshes(rig):
        if any(k in o.name.lower() for k in SKIP_SMOOTH) or len(o.data.vertices) < 200:
            continue
        kb = o.data.shape_keys.key_blocks.get("BT_flex") if o.data.shape_keys else None
        if not sides and not any(raised.values()):
            if kb is not None:
                kb.value = 0.0
            continue
        co = _rest_coords(o)
        M = (o.matrix_world.inverted() @ rig.matrix_world)
        M3 = np.array(M.to_3x3(), np.float32)
        Mt = np.array(M.translation, np.float32)
        disp = np.zeros_like(co)
        for s, (amount, sh, el, fold) in sides.items():
            names = {vg.index for vg in o.vertex_groups if vg.name in ("upperarm01" + s, "upperarm02" + s)}
            if not names:
                continue
            w = np.zeros(len(co), np.float32)
            for v in o.data.vertices:
                for g in v.groups:
                    if g.group in names:
                        w[v.index] += g.weight
            idx = np.nonzero(w > 0.05)[0]
            if not len(idx):
                continue
            a = M3 @ np.array(sh, np.float32) + Mt
            b = M3 @ np.array(el, np.float32) + Mt
            fd = M3 @ np.array(fold, np.float32)
            fd /= np.linalg.norm(fd) or 1
            ab = b - a
            L2 = float(ab @ ab) or 1e-6
            P = co[idx]
            t = np.clip(((P - a) @ ab) / L2, 0, 1)
            axis_pt = a + t[:, None] * ab
            r = P - axis_pt
            rl = np.linalg.norm(r, axis=1)
            rh = r / np.maximum(rl, 1e-6)[:, None]
            facing = np.clip(rh @ fd, 0, 1) ** 1.5
            along = np.exp(-((t - 0.6) / 0.2) ** 2)
            k = (0.1 + 0.16 * muscle) * amount
            disp[idx] += rh * (rl * k * along * facing * np.minimum(w[idx], 1.0))[:, None]
            done[s] = round(amount, 2)
        if any(raised.values()):
            disp += chest_hold(rig, o, co, raised)
            done["chest_hold"] = {k: round(v, 2) for k, v in raised.items() if v}
        if not o.data.shape_keys:
            o.shape_key_add(name="Basis", from_mix=False)
        if kb is None:
            kb = o.shape_key_add(name="BT_flex", from_mix=False)
        basis = np.empty(len(co) * 3, np.float32)
        o.data.shape_keys.reference_key.data.foreach_get("co", basis)
        kb.data.foreach_set("co", (basis.reshape(-1, 3) + disp).ravel())
        kb.value = 1.0
        o.data.update()
    bpy.context.view_layer.update()
    return done


def two_bone(S, T, lu, lf, pole):
    """Elbow and wrist for a shoulder S reaching for T with upper arm lu and forearm lf, the elbow
    bending toward `pole`; a target out of reach is brought in along the line (pure math)."""
    def sub(a, b): return tuple(x - y for x, y in zip(a, b))
    def add(a, b): return tuple(x + y for x, y in zip(a, b))
    def mul(a, k): return tuple(x * k for x in a)
    def dot(a, b): return sum(x * y for x, y in zip(a, b))
    d = sub(T, S)
    n = math.sqrt(dot(d, d)) or 1e-9
    dist = min(max(n, abs(lu - lf) + 1e-3), (lu + lf) * 0.999)
    ax = mul(d, 1 / n)
    a = (lu * lu + dist * dist - lf * lf) / (2 * dist)          # along the shoulder-wrist line
    h = math.sqrt(max(lu * lu - a * a, 0.0))                    # out toward the pole
    p = sub(pole, mul(ax, dot(pole, ax)))
    pl = math.sqrt(dot(p, p))
    p = mul(p, 1 / pl) if pl > 1e-5 else (0.0, 0.0, -1.0)
    return add(add(S, mul(ax, a)), mul(p, h)), add(S, mul(ax, dist))


def reach_to(rig, side, target, pole, turn):
    """Two-bone reach: aim the upper arm and forearm of `side` so the wrist lands on `target`
    (armature space), the elbow bending toward `pole` (a direction). Returns the elbow position."""
    import mpfb_build as MB
    from mathutils import Vector  # type: ignore
    rb = rig.data.bones
    up, lo, wr = rb["upperarm01" + side], rb["lowerarm01" + side], rb["wrist" + side]
    lu, lf = (lo.head_local - up.head_local).length, (wr.head_local - lo.head_local).length
    S = rig.pose.bones["upperarm01" + side].head.copy()
    e, w = two_bone(tuple(S), tuple(target), lu, lf, tuple(pole))
    E, W = Vector(e), Vector(w)
    MB.aim_bone(rig, "upperarm01" + side, tuple(turn @ (E - S)))
    MB.aim_bone(rig, "lowerarm01" + side, tuple(turn @ (W - rig.pose.bones["lowerarm01" + side].head)))
    return E


def fold_arms(rig, turn):
    """Arms crossed on this character's own chest: each forearm lies across the front of the torso,
    the wrist tucked in by the opposite arm, the elbows out at the sides. Placed from the torso's
    measured size, so a slim lead and a giant with a deep chest both fold their arms onto the body
    rather than holding their hands out in front (what fixed pose directions plus clearance did)."""
    from mathutils import Matrix, Vector  # type: ignore
    caps = body_capsules(rig)
    R = caps["radii"]
    seg = _segments(rig, False, caps["reach"])
    if "torso" not in seg or "torso" not in R:
        return None
    lo_t, hi_t = seg["torso"]
    r_t = R["torso"]
    fwd = Vector((0, -1, 0))
    out = {}
    for k, s in enumerate((".R", ".L")):            # the right forearm under, the left over it
        if "upperarm01" + s not in rig.pose.bones or "wrist" + s not in rig.pose.bones:
            continue
        S = rig.pose.bones["upperarm01" + s].head
        side = 1.0 if S.x > 0 else -1.0
        r_f = R.get("fore" + s, r_t * 0.25)
        lu = (rig.data.bones["lowerarm01" + s].head_local - rig.data.bones["upperarm01" + s].head_local).length
        z = S.z - lu * (0.78 + 0.08 * k)            # the forearms cross at the lower chest, one above the other
        t = max(0.0, min(1.0, (z - lo_t.z) / max(hi_t.z - lo_t.z, 1e-4)))
        axis = lo_t.lerp(hi_t, t)
        fr = caps.get("front", {})
        near = [fr[b] for b in (str(int(round(z / 0.02)) + j) for j in (-1, 0, 1)) if b in fr]
        front = min(near) if near else axis.y - r_t  # the chest's measured front at that height
        wrist = Vector((axis.x - side * r_t * 0.55, front - r_f * (1.05 + 0.9 * k), z))
        out[s] = tuple(round(c, 3) for c in reach_to(rig, s, wrist, Vector((side * 1.0, 0.25, -0.6)) + fwd * 0.2, turn))
    # each hand wraps around the other arm: the wrist turns the hand toward the opposite upper arm
    # (just behind its front), at most as far as a wrist bends, instead of sticking out flat
    import mpfb_build as MB
    pb = rig.pose.bones
    for s, o in ((".R", ".L"), (".L", ".R")):
        if s not in out or "wrist" + s not in pb or "upperarm01" + o not in pb:
            continue
        bpy_update(rig)
        sh, el = pb["upperarm01" + o].head, pb["lowerarm01" + o].head
        grip = sh.lerp(el, 0.65) + Vector((0, R.get("upper" + o, 0.05) * 0.3, 0))
        w = pb["wrist" + s].head
        f = (w - pb["lowerarm01" + s].head).normalized()
        d = (grip - w).normalized()
        lim = math.radians(70)
        ang = f.angle(d) if d.length > 0 else 0.0
        if ang > lim:
            axis = f.cross(d).normalized()
            d = (Matrix.Rotation(lim, 3, axis) @ f).normalized()
        MB.aim_bone(rig, "wrist" + s, tuple(turn @ d))
    return out


def bpy_update(rig):
    import bpy  # type: ignore
    bpy.context.view_layer.update()


SOLVED = {"arms_crossed": fold_arms}   # poses placed from the body itself after the direction table


def apply_pose(rig, name):
    """Put a shot pose on a rig standing anywhere, turned any way. Returns bones moved.
    The body bends cleanly (clean_deform) and the arms are kept out of the head and body (clear_arms)."""
    import mpfb_build as MB  # bpy-only helpers (aim_bone works in world directions)
    import bpy  # type: ignore
    from mathutils import Vector  # type: ignore
    clean_deform(rig)
    bpy.context.view_layer.update()  # a rig just moved or turned has a stale matrix_world until the update
    turn = rig.matrix_world.to_3x3().normalized()
    mv = moves(name)
    girdle = {}
    for bone, d in mv:   # the shoulder girdle first, from where each upper arm is going
        if bone.startswith("upperarm01"):
            girdle[bone[-2:]] = move_girdle(rig, bone[-2:], d)
    done = 0
    for bone, d in mv:   # then the arm, aimed exactly where the pose says
        if MB.aim_bone(rig, bone, tuple(turn @ Vector(d))) is not None:
            done += 1
    info = {"girdle": girdle}
    if name in SOLVED and done:
        try:
            info["solved"] = SOLVED[name](rig, turn)
        except Exception as e:
            print(name, "solver skipped:", e)
    if done:
        for s in (".L", ".R"):
            try:
                info.setdefault("palm", {})[s] = palm_turn(rig, s)
            except Exception as e:
                print("palm turn skipped:", e)
        boneless = []
        for t in FISTS.get(name, ()):
            try:
                info.setdefault("fist", {})[t] = make_fist(rig, t) is not None
                if not info["fist"][t]:
                    boneless.append(t)
            except Exception as e:
                print("fist skipped:", e)
        try:   # hands without finger bones close as a mesh (and open again in other poses)
            fm = mesh_fist(rig, boneless)
            if fm:
                info["mesh_fist"] = fm
        except Exception as e:
            print("mesh fist skipped:", e)
        try:
            # a pose solved against the body's measured surface is not pushed off the torso again
            info["clearance"] = clear_arms(rig, skip=("torso",) if info.get("solved") else ())
        except Exception as e:  # never lose a shot over the check
            print("arm clearance skipped:", e)
    try:
        info["flex"] = flex_arms(rig)
    except Exception as e:
        print("arm flex skipped:", e)
    rig["bt_last_pose"] = str(info)
    return done
