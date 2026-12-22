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
    # one fist punched up (a chanting crowd mixes this with arms_raised)
    "fist_raised": [("upperarm01.R", (-0.25, 0.0, 1.0)), ("lowerarm01.R", (-0.08, -0.05, 1.0)),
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
    - the skeleton keeps volume at the joints (dual quaternions);
    - a corrective smooth, bound in the rest pose, irons out the dents and lumps bending leaves,
      without blurring the character's own shape (it only smooths what the pose changed).
    Done once per character; any shot pose then uses it."""
    import bpy  # type: ignore
    if rig.get("bt_clean_deform"):
        return 0
    meshes = deform_meshes(rig)
    keep = rig.data.pose_position
    rig.data.pose_position = "REST"
    bpy.context.view_layer.update()
    done = 0
    for o in meshes:
        arm = next(m for m in o.modifiers if m.type == "ARMATURE" and m.object == rig)
        arm.use_deform_preserve_volume = True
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
    rig["bt_clean_deform"] = 1
    bpy.context.view_layer.update()
    return done


# body parts as capsules: name -> (vertex groups, bone whose head starts it, bone whose head ends it)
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
    if rig.get("bt_capsules"):
        return json.loads(rig["bt_capsules"])
    inv = rig.matrix_world.inverted()
    pts = {}
    for o in deform_meshes(rig):
        if any(k in o.name.lower() for k in SKIP_SMOOTH[:3]):
            continue
        names = {vg.index: _part_groups(vg.name) for vg in o.vertex_groups}
        M = inv @ o.matrix_world
        for v in o.data.vertices:
            if not v.groups:
                continue
            g = max(v.groups, key=lambda x: x.weight)
            part = names.get(g.group)
            if part and g.weight > 0.5:
                pts.setdefault(part, []).append(M @ v.co)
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
    out = {"radii": radii, "reach": reach}
    rig["bt_capsules"] = json.dumps(out)
    return out


ARM_VS_BODY = (("fore", "head"), ("hand", "head"), ("upper", "head"), ("fore", "neck"), ("hand", "neck"),
               ("fore", "torso"), ("hand", "torso"))


def clear_arms(rig, shrink=0.9, steps=24):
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
        pairs = [(a + s, b) for a, b in ARM_VS_BODY if a + s in R and b in R and a + s in rest and b in rest]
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


def apply_pose(rig, name):
    """Put a shot pose on a rig standing anywhere, turned any way. Returns bones moved.
    The body bends cleanly (clean_deform) and the arms are kept out of the head and body (clear_arms)."""
    import mpfb_build as MB  # bpy-only helpers (aim_bone works in world directions)
    import bpy  # type: ignore
    from mathutils import Vector  # type: ignore
    clean_deform(rig)
    bpy.context.view_layer.update()  # a rig just moved or turned has a stale matrix_world until the update
    turn = rig.matrix_world.to_3x3().normalized()
    done = 0
    for bone, d in moves(name):
        if MB.aim_bone(rig, bone, tuple(turn @ Vector(d))) is not None:
            done += 1
    if done:
        try:
            rig["bt_last_clearance"] = str(clear_arms(rig))
        except Exception as e:  # never lose a shot over the check
            print("arm clearance skipped:", e)
    return done
