"""Shot poses: what a character is doing in one panel (arms raised, a clap, reaching toward the camera),
put on top of the pose the character was built in and taken off again after the shot.

Directions are in the character's own frame (it faces -Y, its left side is +X, +Z is up) and are aimed
bone by bone, parent first, so they work on any MPFB/MakeHuman rig whatever its proportions. Only the
left side is written; the right side is its mirror unless a pose gives both. No AI and no pose files:
BlockTales' own small pose set, the same for every character.
"""
from __future__ import annotations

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


def apply_pose(rig, name):
    """Put a shot pose on a rig standing anywhere, turned any way. Returns bones moved."""
    import mpfb_build as MB  # bpy-only helpers (aim_bone works in world directions)
    import bpy  # type: ignore
    from mathutils import Vector  # type: ignore
    bpy.context.view_layer.update()  # a rig just moved or turned has a stale matrix_world until the update
    turn = rig.matrix_world.to_3x3().normalized()
    done = 0
    for bone, d in moves(name):
        if MB.aim_bone(rig, bone, tuple(turn @ Vector(d))) is not None:
            done += 1
    return done
