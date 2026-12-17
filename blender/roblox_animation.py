"""Roblox-style animated scene, rendered in Blender (runs inside Blender).

blender --background --python roblox_animation.py -- <anim.json> <output_dir>

anim.json:
  {"location": "cafe", "timeOfDay": "day", "quality": "draft|standard|high|maximum",
   "fps": 30, "width": 1920, "height": 1080, "engine": "auto|eevee|cycles", "seed": 7,
   "characters": [{"name": "Mara", "spec": {<CharacterSpec>}}],
   "lines": [{"speaker": "Mara", "text": "...", "start": 0.0, "end": 1.3}],   # dialogue timeline
   "intro": 3.0, "outro": 2.0, "frameStep": 1}

Builds blocky R15-style avatars (15 rigid parts on a bone rig, coloured from each character's
spec, procedural face with blinking eyes and a talking mouth), stands them in a generated
location, animates a walk-in, idle breathing, talking (mouth, head, hand gestures) and
listening, cuts the camera per line (establishing, close-ups over the listener's shoulder,
two-shots, closing wide), and renders PNG frames. FFmpeg then muxes the frames with the
dialogue audio (shifted by the intro) and subtitles. Writes anim-report.json.
"""
from __future__ import annotations

import json
import math
import random
import sys
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import bpy  # type: ignore
import bmesh  # type: ignore
from mathutils import Matrix, Vector  # type: ignore

import anim_logic as A  # noqa: E402
import scene_builder as SB  # noqa: E402
import set_library as S  # noqa: E402
import set_locations as L  # noqa: E402

U = A.STUD


# ---------------------------------------------------------------- avatar
def rounded_box(name, size, bevel=0.06):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * size[0], v.co.y * size[1], v.co.z * size[2]))
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=min(size) * bevel, segments=3, affect="EDGES", profile=0.5)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    return me


def plastic(name, srgb, rough=0.45):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (*_lin(srgb), 1)
    bsdf.inputs["Roughness"].default_value = rough
    return mat


def _lin(srgb):
    return tuple(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in srgb)


def _ellipse(nt, sep, cx, cz, rx, rz, rz_scale=None):
    """Node mask: 1 inside the ellipse ((x-cx)/rx)^2 + ((z-cz)/rz)^2 < 1 on the head's front."""
    def math_node(op, a=None, b=None):
        n = nt.nodes.new("ShaderNodeMath")
        n.operation = op
        for i, v in enumerate((a, b)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                nt.links.new(v, n.inputs[i])
        return n.outputs[0]
    dx = math_node("DIVIDE", math_node("SUBTRACT", sep.outputs["X"], cx), rx)
    rz_sock = rz if rz_scale is None else math_node("MULTIPLY", rz, rz_scale)
    dz = math_node("DIVIDE", math_node("SUBTRACT", sep.outputs["Z"], cz), rz_sock)
    d = math_node("ADD", math_node("POWER", dx, 2.0), math_node("POWER", dz, 2.0))
    return math_node("LESS_THAN", d, 1.0)


def face_material(name, skin, w, h):
    """Skin with drawn eyes, brows and a mouth on the -Y face; 'Mouth' and 'Blink' values animate."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Roughness"].default_value = 0.5
    coord = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(coord.outputs["Object"], sep.inputs[0])
    mouth = nt.nodes.new("ShaderNodeValue")
    mouth.name = mouth.label = "Mouth"
    blink = nt.nodes.new("ShaderNodeValue")
    blink.name = blink.label = "Blink"
    smile = nt.nodes.new("ShaderNodeValue")  # -1 frown .. 0 flat .. 1 grin
    smile.name = smile.label = "Smile"
    brow = nt.nodes.new("ShaderNodeValue")   # -1 knitted .. 1 raised
    brow.name = brow.label = "Brows"

    def mnode(op, a, b):
        n = nt.nodes.new("ShaderNodeMath")
        n.operation = op
        for i, v in enumerate((a, b)):
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                nt.links.new(v, n.inputs[i])
        return n.outputs[0]

    open_eye = mnode("SUBTRACT", 1.0, mnode("MULTIPLY", blink.outputs[0], 0.85))
    eyes = mnode("MAXIMUM", _ellipse(nt, sep, 0.2 * w, 0.06 * h, 0.075 * w, 0.11 * h, open_eye),
                 _ellipse(nt, sep, -0.2 * w, 0.06 * h, 0.075 * w, 0.11 * h, open_eye))
    shine = mnode("MAXIMUM", _ellipse(nt, sep, 0.18 * w, 0.1 * h, 0.025 * w, 0.035 * h, open_eye),
                  _ellipse(nt, sep, -0.22 * w, 0.1 * h, 0.025 * w, 0.035 * h, open_eye))
    brow_z = mnode("ADD", 0.24 * h, mnode("MULTIPLY", brow.outputs[0], 0.05 * h))
    brows = mnode("MAXIMUM", _ellipse(nt, sep, 0.2 * w, brow_z, 0.1 * w, 0.022 * h),
                  _ellipse(nt, sep, -0.2 * w, brow_z, 0.1 * w, 0.022 * h))
    mouth_h = mnode("ADD", 0.025 * h, mnode("MULTIPLY", mouth.outputs[0], 0.08 * h))
    talk_mask = _ellipse(nt, sep, 0.0, -0.22 * h, 0.15 * w, mouth_h)
    # smile: a crescent (lower rim of an ellipse); frown: the upper rim, lower on the face
    grin = mnode("MULTIPLY", _ellipse(nt, sep, 0.0, -0.2 * h, 0.2 * w, 0.1 * h),
                 mnode("SUBTRACT", 1.0, _ellipse(nt, sep, 0.0, -0.165 * h, 0.22 * w, 0.1 * h)))
    frown = mnode("MULTIPLY", _ellipse(nt, sep, 0.0, -0.32 * h, 0.17 * w, 0.08 * h),
                  mnode("SUBTRACT", 1.0, _ellipse(nt, sep, 0.0, -0.35 * h, 0.19 * w, 0.08 * h)))
    happy = mnode("GREATER_THAN", smile.outputs[0], 0.4)
    sad = mnode("LESS_THAN", smile.outputs[0], -0.4)
    flat = mnode("MULTIPLY", mnode("SUBTRACT", 1.0, happy), mnode("SUBTRACT", 1.0, sad))
    resting = mnode("MAXIMUM", mnode("MAXIMUM", mnode("MULTIPLY", grin, happy), mnode("MULTIPLY", frown, sad)),
                    mnode("MULTIPLY", _ellipse(nt, sep, 0.0, -0.22 * h, 0.15 * w, 0.025 * h), flat))
    talking = mnode("GREATER_THAN", mouth.outputs[0], 0.02)
    mouth_mask = mnode("MAXIMUM", mnode("MULTIPLY", talk_mask, talking),
                       mnode("MULTIPLY", resting, mnode("SUBTRACT", 1.0, talking)))
    front = mnode("LESS_THAN", sep.outputs["Y"], -0.2 * w)
    dark = mnode("MULTIPLY", mnode("MAXIMUM", mnode("MAXIMUM", eyes, brows), mouth_mask), front)
    white = mnode("MULTIPLY", shine, front)
    mix1 = nt.nodes.new("ShaderNodeMix")
    mix1.data_type = "RGBA"
    mix1.inputs[6].default_value = (*_lin(skin), 1)
    mix1.inputs[7].default_value = (0.03, 0.025, 0.025, 1)
    nt.links.new(dark, mix1.inputs["Factor"])
    mix2 = nt.nodes.new("ShaderNodeMix")
    mix2.data_type = "RGBA"
    nt.links.new(mix1.outputs[2], mix2.inputs[6])
    mix2.inputs[7].default_value = (1, 1, 1, 1)
    nt.links.new(white, mix2.inputs["Factor"])
    nt.links.new(mix2.outputs[2], bsdf.inputs["Base Color"])
    return mat


def build_avatar(name, look, index):
    """Armature with the 15 R15-style parts bone-parented to it. Returns (rig, face_material)."""
    arm_data = bpy.data.armatures.new(name + "_Rig")
    rig = bpy.data.objects.new(name, arm_data)
    bpy.context.scene.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    for bone, joint in A.JOINTS.items():
        eb = arm_data.edit_bones.new(bone)
        head = Vector(joint) * U
        down = bone not in ("LowerTorso", "UpperTorso", "Head")
        size = A.PARTS[bone][0]
        length = max(size[2], 0.3) * U
        eb.head = head
        eb.tail = head + Vector((0, 0, -length if down else length))
        eb.roll = 0.0
    for bone, (_, parent, _) in A.PARTS.items():
        if parent:
            arm_data.edit_bones[bone].parent = arm_data.edit_bones[parent]
    bpy.ops.object.mode_set(mode="OBJECT")
    for pb in rig.pose.bones:
        pb.rotation_mode = "XYZ"
    skin, top, bottom, shoes = look["skin"], look["top"], look["bottom"], look["shoes"]
    mats = {"skin": plastic(name + "_Skin", skin), "top": plastic(name + "_Top", top, 0.7),
            "bottom": plastic(name + "_Bottom", bottom, 0.75), "shoes": plastic(name + "_Shoes", shoes, 0.35),
            "hair": plastic(name + "_Hair", look["hair"], 0.55)}
    head_size = A.PARTS["Head"][0]
    face = face_material(name + "_Face", skin, head_size[0] * U, head_size[2] * U)
    colour = {
        "LowerTorso": "bottom", "UpperTorso": "top", "Head": None,
        "LeftUpperArm": "top", "RightUpperArm": "top",
        "LeftLowerArm": "top" if look["sleeves"] == "long" else "skin",
        "RightLowerArm": "top" if look["sleeves"] == "long" else "skin",
        "LeftHand": "skin", "RightHand": "skin",
        "LeftUpperLeg": "bottom", "RightUpperLeg": "bottom",
        "LeftLowerLeg": "bottom" if look["legs"] == "long" else "skin",
        "RightLowerLeg": "bottom" if look["legs"] == "long" else "skin",
        "LeftFoot": "shoes", "RightFoot": "shoes",
    }
    for bone, (size, _, offset) in A.PARTS.items():
        world = (Vector(A.JOINTS[bone]) + Vector(offset)) * U
        dims = Vector(size) * U * (0.98 if bone != "Head" else 1.0)
        me = rounded_box(name + "_" + bone, dims, 0.12 if bone == "Head" else 0.06)
        me.materials.append(face if bone == "Head" else mats[colour[bone]])
        obj = bpy.data.objects.new(name + "_" + bone, me)
        bpy.context.scene.collection.objects.link(obj)
        obj.location = world
        attach(obj, rig, bone)
    # hair: a cap with a fringe, longer at the back for medium/long hair
    hl = look["hair_length"]
    if hl != "bald":
        hw, hd, hh = head_size[0] * U, head_size[1] * U, head_size[2] * U
        head_c = (Vector(A.JOINTS["Head"]) + Vector(A.PARTS["Head"][2])) * U
        pieces = [((hw * 1.08, hd * 1.08, hh * 0.38), (0, 0.0, hh * 0.36)),         # crown
                  ((hw * 1.08, hd * 0.3, hh * 0.75), (0, hd * 0.42, hh * 0.08)),     # back
                  ((hw * 0.95, hd * 0.12, hh * 0.16), (0, -hd * 0.5, hh * 0.3))]     # fringe
        if hl in ("medium", "long"):
            drop = hh * (0.9 if hl == "medium" else 1.9)
            pieces.append(((hw * 1.1, hd * 0.3, drop), (0, hd * 0.45, hh * 0.3 - drop / 2)))
            for side in (-1, 1):
                side_h = min(drop * 0.75, hh * 0.8)
                pieces.append(((hw * 0.14, hd * 0.9, side_h), (side * hw * 0.53, hd * 0.05, hh * 0.3 - side_h / 2)))
        for k, (dims, off) in enumerate(pieces):
            me = rounded_box(f"{name}_Hair{k}", Vector(dims), 0.25)
            me.materials.append(mats["hair"])
            obj = bpy.data.objects.new(f"{name}_Hair{k}", me)
            bpy.context.scene.collection.objects.link(obj)
            obj.location = head_c + Vector(off)
            attach(obj, rig, "Head")
    if look["dress"]:
        me = bpy.data.meshes.new(name + "_Skirt")
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, segments=24, radius1=1.35 * U, radius2=1.05 * U, depth=1.3 * U)
        bm.to_mesh(me)
        bm.free()
        me.materials.append(mats["bottom"])
        obj = bpy.data.objects.new(name + "_Skirt", me)
        bpy.context.scene.collection.objects.link(obj)
        obj.location = Vector((0, 0, 1.75)) * U
        obj.scale = (1.0, 0.6, 1.0)
        attach(obj, rig, "LowerTorso")
    return rig, face


def attach(obj, rig, bone_name):
    """Bone-parent obj to rig's bone without moving it."""
    bone = rig.data.bones[bone_name]
    obj.parent = rig
    obj.parent_type = "BONE"
    obj.parent_bone = bone_name
    obj.matrix_parent_inverse = (rig.matrix_world @ bone.matrix_local @ Matrix.Translation((0, bone.length, 0))).inverted()


# ---------------------------------------------------------------- staging
def standable(x, y, bounds, radius=0.42):
    """Room for a blocky avatar: inside the room and no wall, locker or furniture under 2.4 m."""
    if bounds:
        x0, x1, y0, y1 = bounds
        if not (x0 + 0.1 <= x <= x1 - 0.1 and y0 + 0.1 <= y <= y1 - 0.1):
            return False
    for dx, dy in ((0, 0), (radius, 0), (-radius, 0), (0, radius), (0, -radius)):
        if SB.floor_height(x + dx, y + dy, 2.4) > 0.3:
            return False
    return True


def entrance(mark, cam_pos, side, bounds):
    """Where a character walks in from: the side first, else from deeper in the room, with a clear path."""
    view = Vector((mark.x - cam_pos.x, mark.y - cam_pos.y, 0))
    view = view.normalized() if view.length > 1e-6 else Vector((0, 1, 0))
    across = Vector((-view.y, view.x, 0))
    candidates = [across * side * 2.6, across * side * 1.8 + view * 1.5, view * 3.5 + across * side * 0.4,
                  view * 2.2, across * -side * 2.6, view * 1.2]
    for off in candidates:
        p = mark + off
        path_ok = all(standable(mark.x + off.x * k / 6, mark.y + off.y * k / 6, bounds, 0.3) for k in range(1, 7))
        if path_ok:
            return Vector((p.x, p.y, mark.z))
    return mark.copy()  # nowhere to walk from: already in place


# ---------------------------------------------------------------- acting
def ease(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def pose_character(rig, face, t, idx, beats, walk, mark, facing_end, partner, fps, rng_seed):
    """Set the pose for time t (seconds) and keyframe it on the current frame."""
    pb = rig.pose.bones
    start, arrive = walk["start"], walk["t1"]
    walking = t < arrive
    k = ease(t / arrive) if arrive > 0 else 1.0
    pos = start.lerp(mark, k)
    dirv = (mark - start)
    walk_facing = math.degrees(math.atan2(dirv.x, -dirv.y)) if dirv.length > 1e-3 else facing_end
    turn = ease((t - arrive) / 0.5)
    facing = walk_facing + ((facing_end - walk_facing + 180) % 360 - 180) * (turn if not walking else 0.0)
    rig.location = (pos.x, pos.y, mark.z)
    rig.rotation_euler = (0, 0, math.radians(facing))
    for b in pb:
        b.rotation_euler = (0, 0, 0)
    speaking = A.talking(beats, idx, t)
    breath = math.sin(t * 2 * math.pi * 0.3 + idx) * math.radians(1.5)
    pb["UpperTorso"].rotation_euler.x = breath
    if walking and k < 0.995:
        cycle = t * 2 * math.pi * 1.7
        swing = math.radians(32) * math.sin(cycle) * min(1.0, (1 - k) * 6)
        pb["LeftUpperLeg"].rotation_euler.x = swing
        pb["RightUpperLeg"].rotation_euler.x = -swing
        pb["LeftLowerLeg"].rotation_euler.x = -abs(swing) * 0.6
        pb["RightLowerLeg"].rotation_euler.x = -abs(swing) * 0.6
        pb["LeftUpperArm"].rotation_euler.x = -swing * 0.8
        pb["RightUpperArm"].rotation_euler.x = swing * 0.8
        rig.location.z = mark.z + abs(math.sin(cycle)) * 0.03
    else:
        sway = math.sin(t * 2 * math.pi * 0.25 + idx * 2) * math.radians(2.5)
        pb["LeftUpperArm"].rotation_euler.z = math.radians(-3) + sway * 0.3
        pb["RightUpperArm"].rotation_euler.z = math.radians(3) - sway * 0.3
    # head: look at the partner, nod while talking or listening
    if partner is not None and not walking:
        to = partner - pos
        want = math.degrees(math.atan2(to.x, -to.y))
        diff = (want - facing + 180) % 360 - 180
        # the head bone points up: a turn is about its Y only (no roll); small, so heads stay square
        # on the shoulders the way Roblox avatars look; the body does most of the turning
        pb["Head"].rotation_euler.y = math.radians(max(-12, min(12, diff * 0.4)))
    if speaking:
        pb["Head"].rotation_euler.x = math.radians(1.5) * math.sin(t * 2 * math.pi * 1.6 + idx)
        g = 0.5 + 0.5 * math.sin(t * 2 * math.pi * 0.45 + idx * 1.7)  # slow hand gestures
        arm = "Right" if idx % 2 == 0 else "Left"
        pb[arm + "UpperArm"].rotation_euler.x = -math.radians(10 + 30 * g)
        pb[arm + "LowerArm"].rotation_euler.x = -math.radians(20 + 45 * g)
    elif not walking:
        nod = max(0.0, math.sin(t * 2 * math.pi * 0.35 + idx * 3)) ** 8
        pb["Head"].rotation_euler.x = math.radians(3) * nod
    face.node_tree.nodes["Mouth"].outputs[0].default_value = A.mouth_open(t, rng_seed) if speaking else 0.0
    face.node_tree.nodes["Blink"].outputs[0].default_value = A.blink(t, rng_seed)
    smile_v, brow_v = A.expression(beats, idx, t)
    face.node_tree.nodes["Smile"].outputs[0].default_value = smile_v
    face.node_tree.nodes["Brows"].outputs[0].default_value = brow_v
    rig.keyframe_insert("location")
    rig.keyframe_insert("rotation_euler")
    for name in ("UpperTorso", "Head", "LeftUpperArm", "RightUpperArm", "LeftLowerArm", "RightLowerArm",
                 "LeftUpperLeg", "RightUpperLeg", "LeftLowerLeg", "RightLowerLeg"):
        pb[name].keyframe_insert("rotation_euler")
    face.node_tree.nodes["Mouth"].outputs[0].keyframe_insert("default_value")
    face.node_tree.nodes["Blink"].outputs[0].keyframe_insert("default_value")
    face.node_tree.nodes["Smile"].outputs[0].keyframe_insert("default_value")
    face.node_tree.nodes["Brows"].outputs[0].keyframe_insert("default_value")


def constant_interpolation(obj):
    ad = obj.animation_data
    if not ad or not ad.action:
        return
    try:
        curves = ad.action.fcurves
    except AttributeError:  # Blender 5 layered actions
        curves = [fc for layer in ad.action.layers for strip in layer.strips
                  for bag in strip.channelbags for fc in bag.fcurves]
    for fc in curves:
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR"


# ---------------------------------------------------------------- cameras
def shot_camera(beat, marks, heads, loc, bounds, vertical=False):
    """(start position, end position, target, lens) for a beat; end is a slow push-in.
    Vertical (9:16) frames are narrow, so wides and two-shots use wider lenses."""
    start, end, target, lens = _shot_camera(beat, marks, heads, loc, bounds)
    if vertical:
        lens = {"establishing": lens * 0.7, "wide": lens * 0.7}.get(beat["shot"], 22 if beat["shot"] == "two_shot" else 36)
    return start, end, target, lens


def _shot_camera(beat, marks, heads, loc, bounds):
    centre = sum(heads, Vector()) / len(heads) if heads else loc.focus
    def clamp(p):
        if not bounds:
            return p
        x0, x1, y0, y1 = bounds
        return Vector((min(max(p.x, x0), x1), min(max(p.y, y0 - 2.0), y1), p.z))
    if beat["shot"] in ("establishing", "wide"):
        base = Vector(loc.camera.get("pos", (0, -8, 1.7)))
        if beat["shot"] == "wide":
            rel = base - centre
            a = math.radians(18)
            base = centre + Vector((rel.x * math.cos(a) - rel.y * math.sin(a), rel.x * math.sin(a) + rel.y * math.cos(a), rel.z))
        target = centre + Vector((0, 0, -0.3))
        start = clamp(base)
        return start, clamp(start.lerp(target, 0.08)), target, loc.camera.get("lens", 24)
    if beat["shot"] == "two_shot" or len(heads) < 2:
        cam_dir = (Vector(loc.camera.get("pos", (0, -8, 1.7))) - centre)
        cam_dir.z = 0
        cam_dir.normalize()
        target = centre + Vector((0, 0, -0.25))
        start = clamp(target + cam_dir * 3.4 + Vector((0, 0, 0.15)))
        return start, clamp(start.lerp(target, 0.07)), target, 35
    # close-up: in front of the speaker, on the camera's side of the pair, with the listener's
    # shoulder at the frame edge
    s = beat["subject"] or 0
    subject = heads[s]
    listener = heads[(s + 1) % len(heads)]
    to_listener = listener - subject
    to_listener.z = 0
    to_listener.normalize()
    cam_side = Vector(loc.camera.get("pos", (0, -8, 1.7))) - centre
    cam_side.z = 0
    cam_side.normalize()
    # look direction from the camera to the subject: mostly from the listener's side, opened toward the main camera
    d = (to_listener * 1.0 + cam_side).normalized()
    start = clamp(subject + d * 2.3 + Vector((0, 0, -0.05)))
    target = subject + Vector((0, 0, -0.18))
    return start, clamp(start.lerp(target, 0.08)), target, 45


def _blocked(scene, depsgraph, target, pos, skip):
    """True when set geometry (not a character) sits between the shot target and the camera.
    Rays leave from the target and from points beside and below it, so a pole beside the
    line of sight also counts."""
    view = pos - target
    dist = view.length
    if dist < 1e-3:
        return False
    side = view.cross(Vector((0, 0, 1)))
    side = side.normalized() * 0.35 if side.length > 1e-6 else Vector()
    for off in (Vector(), side, -side, Vector((0, 0, -0.6))):
        origin = target + off
        ray = pos - origin
        left = ray.length
        direction = ray.normalized()
        while left > 0.05:
            hit, loc, _n, _i, obj, _m = scene.ray_cast(depsgraph, origin, direction, distance=left)
            if not hit:
                break
            if obj is not None and (obj.name in skip or (obj.parent and obj.parent.name in skip)):
                step = (loc - origin).length + 0.02
                origin = origin + direction * step
                left -= step
                continue
            return True
    return False


def unblock_camera(scene, target, pos, skip, also=()):
    """Swing the camera around the target (and then pull it in) until nothing in the set
    hides the subject (and the other points in `also`, e.g. every head in a two-shot).
    Returns the new position, or the original if no clear view is found."""
    depsgraph = bpy.context.evaluated_depsgraph_get()
    def blocked(cand):
        return any(_blocked(scene, depsgraph, t, cand, skip) for t in (target, *also))
    if not blocked(pos):
        return pos
    rel = pos - target
    for deg in (15, -15, 30, -30, 45, -45, 65, -65, 90, -90):
        a = math.radians(deg)
        cand = target + Vector((rel.x * math.cos(a) - rel.y * math.sin(a),
                                rel.x * math.sin(a) + rel.y * math.cos(a), rel.z))
        if not blocked(cand):
            return cand
    for k in (0.75, 0.55, 0.4):
        cand = target + rel * k
        if not blocked(cand):
            return cand
    return pos


def key_camera(cam, frame, pos, target, lens):
    cam.location = pos
    cam.rotation_euler = (target - pos).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = lens
    cam.keyframe_insert("location", frame=frame)
    cam.keyframe_insert("rotation_euler", frame=frame)
    cam.data.keyframe_insert("lens", frame=frame)


# ---------------------------------------------------------------- render setup
def choose_engine(scene, wanted, quality):
    samples = {"draft": 8, "standard": 24, "high": 64, "maximum": 128}.get(quality, 24)
    if wanted in ("auto", "eevee"):
        for engine in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
            try:
                scene.render.engine = engine
                scene.eevee.taa_render_samples = {"draft": 16, "standard": 32, "high": 64, "maximum": 128}.get(quality, 32)
                return engine
            except Exception:
                continue
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    return "CYCLES"


def main():
    args = sys.argv[sys.argv.index("--") + 1:]
    cfg = json.loads(Path(args[0]).read_text(encoding="utf8"))
    out = Path(args[1])
    frames_dir = out / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)
    report = {"status": "running", "errors": [], "warnings": []}
    try:
        SB.reset()
        preset = L.ALIASES.get(cfg.get("location", "street"), cfg.get("location", "street"))
        if preset not in L.LOCATIONS:
            raise ValueError(f"Unknown location '{preset}'. Available: {', '.join(L.LOCATIONS)}")
        tod = cfg.get("timeOfDay", "day") if cfg.get("timeOfDay") in SB.SUN else "day"
        kit = S.Kit(random.Random(int(cfg.get("seed", 7))))
        loc = L.LOCATIONS[preset](kit, tod == "night")
        elev, strength, color = SB.SUN[tod]
        if cfg.get("look", "golden") == "golden" and tod == "day":
            elev, color = 24, (1.0, 0.86, 0.68)  # low warm sun, long shadows: the story-video look
        if strength > 0:
            sun = bpy.data.objects.new("BT_Sun", bpy.data.lights.new("BT_Sun", "SUN"))
            sun.data.energy, sun.data.color = strength * (1.4 if loc.interior else 1.0), color
            bpy.context.scene.collection.objects.link(sun)
            sun.rotation_euler = (math.radians(90 - elev), 0, math.radians(35 if not loc.interior else 160))
        SB.sky(tod, loc.interior)
        if cfg.get("look", "golden") == "golden" and loc.interior:
            # indoors, the warm look comes from the room's own lamps
            for light in bpy.data.lights:
                if light.type in ("POINT", "AREA", "SPOT"):
                    light.color = (light.color[0], light.color[1] * 0.88, light.color[2] * 0.7)
        scene = bpy.context.scene
        fps = int(cfg.get("fps", 30))
        scene.render.fps = fps
        intro, outro = float(cfg.get("intro", A.INTRO_SECONDS)), float(cfg.get("outro", A.OUTRO_SECONDS))
        chars = cfg.get("characters", []) or []
        if not chars:
            raise ValueError("No characters given.")
        names = [c["name"] for c in chars]
        beats = A.plan_beats(cfg.get("lines", []) or [], names, intro, outro,
                             max_shot=float(cfg.get("maxShot", 2.6 if cfg.get("vertical") else 0)) or None)
        vertical = bool(cfg.get("vertical"))
        total = A.duration(beats)
        frames = max(1, int(round(total * fps)))
        scene.frame_start, scene.frame_end = 1, frames
        # stage: marks where they talk, entrances from the side (or from deeper in the room when
        # the sides are walls or furniture, e.g. a narrow hallway)
        cam_pos = Vector(loc.camera.get("pos", (0, -8, 1.7)))
        bounds = SB.room_bounds() if loc.interior else None
        layout = None
        for gap in (2.1, 1.6, 1.25):
            layout = SB.stage_characters(loc, [{} for _ in chars], cam_pos, "conversation", gap=gap)
            if all(standable(x, y, bounds) for x, y, _ in layout):
                break
        cast = []
        for i, c in enumerate(chars):
            look = A.avatar_look(c.get("spec") or {})
            rig, face = build_avatar(c["name"], look, i)
            x, y, facing = layout[i]
            mark = Vector((x, y, SB.floor_height(x, y)))
            start = entrance(mark, cam_pos, -1 if i % 2 == 0 else 1, bounds)
            cast.append({"rig": rig, "face": face, "mark": mark, "facing": facing, "look": look,
                         "walk": {"start": start, "t1": max(0.8, intro - 0.6 - 0.3 * i)}})
        heads = [c["mark"] + Vector((0, 0, (A.JOINTS["Head"][2] + 0.6) * U)) for c in cast]
        # acting, keyed per frame
        step = max(1, int(cfg.get("frameStep", 1)))
        for f in range(1, frames + 1, step):
            scene.frame_set(f)
            t = (f - 1) / fps
            for i, c in enumerate(cast):
                partner = heads[(i + 1) % len(cast)] if len(cast) > 1 else None
                pose_character(c["rig"], c["face"], t, i, beats, c["walk"], c["mark"], c["facing"], partner, fps, i * 5 + 1)
        # cameras: one camera, cut on beat boundaries, slow push-in within a beat
        cam = bpy.data.objects.new("BT_AnimCam", bpy.data.cameras.new("BT_AnimCam"))
        scene.collection.objects.link(cam)
        scene.camera = cam
        cam.data.dof.use_dof = True
        cam.data.dof.aperture_fstop = 2.8
        shots = []
        skip = {c["rig"].name for c in cast} | {"BT_AnimCam"}
        for b in beats:
            f0 = int(round(b["start"] * fps)) + 1
            f1 = max(f0, int(round(b["end"] * fps)))
            p0, p1, target, lens = shot_camera(b, [c["mark"] for c in cast], heads, loc, bounds, vertical)
            fixed = unblock_camera(scene, target, p0, skip, heads if b["shot"] != "close" else ())
            if fixed is not p0:
                p1 = fixed + (p1 - p0)
                p0 = fixed
                report["warnings"].append(f"camera moved for a clear view at frame {f0}")
            key_camera(cam, f0, p0, target, lens)
            key_camera(cam, f1, p1, target, lens)
            shots.append({"from": f0, "to": f1, "shot": b["shot"], "subject": names[b["subject"]] if b.get("subject") is not None else None, "text": b["text"]})
        # focus on the subject: an empty that follows the shot target
        focus = bpy.data.objects.new("BT_Focus", None)
        scene.collection.objects.link(focus)
        cam.data.dof.focus_object = focus
        for b in beats:
            f0 = int(round(b["start"] * fps)) + 1
            _, _, target, _ = shot_camera(b, None, heads, loc, bounds, vertical)
            focus.location = target
            focus.keyframe_insert("location", frame=f0)
        constant_interpolation(cam)
        engine = choose_engine(scene, cfg.get("engine", "auto"), cfg.get("quality", "standard"))
        scene.render.resolution_x = int(cfg.get("width", 1920))
        scene.render.resolution_y = int(cfg.get("height", 1080))
        scene.render.image_settings.file_format = "PNG"
        scene.render.filepath = str(frames_dir / "frame_")
        scene.render.use_file_extension = True
        if loc.interior is False and tod == "day":
            scene.view_settings.exposure = -1.0
        for look_name in ("AgX - Punchy", "AgX - Medium High Contrast"):  # saturated, contrasty colour
            try:
                scene.view_settings.look = look_name
                break
            except TypeError:
                continue
        bpy.ops.wm.save_as_mainfile(filepath=str(out / "animation.blend"), copy=True)
        if cfg.get("render", True):
            try:
                bpy.ops.render.render(animation=True)
            except Exception as exc:  # EEVEE needs a GPU context; fall back to Cycles
                if engine == "CYCLES":
                    raise
                report["warnings"].append(f"{engine} could not render here ({exc}); rendered with Cycles instead.")
                engine = choose_engine(scene, "cycles", cfg.get("quality", "standard"))
                bpy.ops.render.render(animation=True)
        report.update({"status": "succeeded", "engine": engine, "fps": fps, "frames": frames, "duration": total,
                       "audioOffset": intro, "framesDir": str(frames_dir), "framePattern": "frame_%04d.png",
                       "blend": str(out / "animation.blend"), "location": preset, "timeOfDay": tod, "shots": shots,
                       "cast": [{"name": n, "look": {k: v for k, v in c["look"].items()}} for n, c in zip(names, cast)]})
    except Exception as exc:
        report["status"] = "failed"
        report["errors"].append(f"{type(exc).__name__}: {exc}")
        report["traceback"] = traceback.format_exc()[-3000:]
    (out / "anim-report.json").write_text(json.dumps(report, indent=2), encoding="utf8")
    print("ANIM_STATUS=" + report["status"])


if __name__ == "__main__":
    main()
