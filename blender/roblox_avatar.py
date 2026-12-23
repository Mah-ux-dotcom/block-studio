"""Blocky story avatars (runs inside Blender): decal faces, rounded plastic hair, printed shirts.

Everything drawn on an avatar is flat geometry just in front of its surface, so it stays crisp at any
size and can be switched per frame. anim_logic decides what shows (face_parts) and how the body moves
(body_pose); this module builds the pieces and keys them.
"""
from __future__ import annotations

import math
import random

import bpy  # type: ignore
import bmesh  # type: ignore
from mathutils import Matrix, Vector  # type: ignore

import anim_logic as A

U = A.STUD
INK, WHITE, RED, TEAR = (0.035, 0.03, 0.03), (1, 1, 1), (0.86, 0.16, 0.2), (0.35, 0.72, 1.0)


def lin(srgb):
    return tuple(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in srgb)


def plastic(name, srgb, rough=0.42, glow=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (*lin(srgb), 1)
    bsdf.inputs["Roughness"].default_value = rough
    if glow:
        bsdf.inputs["Emission Color"].default_value = (*lin(srgb), 1)
        bsdf.inputs["Emission Strength"].default_value = glow
    return mat


def shade(srgb, k):
    return tuple(max(0.0, min(1.0, c * k)) for c in srgb)


def box_mesh(name, size, bevel, segments=4):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * size[0], v.co.y * size[1], v.co.z * size[2]))
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=segments, affect="EDGES", profile=0.5)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    return me


def attach(obj, rig, bone_name):
    """Bone-parent obj to rig's bone without moving it."""
    bone = rig.data.bones[bone_name]
    obj.parent = rig
    obj.parent_type = "BONE"
    obj.parent_bone = bone_name
    obj.matrix_parent_inverse = (rig.matrix_world @ bone.matrix_local @ Matrix.Translation((0, bone.length, 0))).inverted()


# ---------------------------------------------------------------- flat drawing (x right, z up, facing -Y)
def ellipse(cx, cz, rx, rz, a0=0.0, a1=360.0, n=28):
    pts = [(cx + rx * math.cos(math.radians(a0 + (a1 - a0) * i / n)), cz + rz * math.sin(math.radians(a0 + (a1 - a0) * i / n)))
           for i in range(n + (a1 - a0 < 360))]
    return pts


def stroke(points, width):
    """A round-ended line as a polygon outline."""
    r = width / 2
    left, right = [], []
    for i, (x, z) in enumerate(points):
        x0, z0 = points[max(0, i - 1)]
        x1, z1 = points[min(len(points) - 1, i + 1)]
        d = math.hypot(x1 - x0, z1 - z0) or 1
        nx, nz = -(z1 - z0) / d, (x1 - x0) / d
        left.append((x + nx * r, z + nz * r))
        right.append((x - nx * r, z - nz * r))

    def cap(p, q):
        a = math.atan2(p[1] - q[1], p[0] - q[0])
        c = ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)
        return [(c[0] + r * math.cos(a - math.pi * k / 6), c[1] + r * math.sin(a - math.pi * k / 6)) for k in range(1, 6)]
    return left + cap(left[-1], right[-1]) + right[::-1] + cap(right[0], left[0])


def star(cx, cz, r, inner=0.45):
    return [(cx + (r if i % 2 == 0 else r * inner) * math.sin(math.pi * i / 5), cz + (r if i % 2 == 0 else r * inner) * math.cos(math.pi * i / 5))
            for i in range(10)]


def decal(name, layers, scale, depth, mats):
    """layers: (material key, polygon) back to front, in units of `scale` metres, in front of y = depth."""
    me = bpy.data.meshes.new(name)
    keys = []
    verts, faces, slots = [], [], []
    for k, (key, poly) in enumerate(layers):
        if key not in keys:
            keys.append(key)
        area = sum(poly[i - 1][0] * poly[i][1] - poly[i][0] * poly[i - 1][1] for i in range(len(poly)))
        poly = poly if area > 0 else poly[::-1]  # counter-clockwise seen from -Y, so normals face out
        base = len(verts)
        verts += [(x * scale, depth - 0.0015 * (k + 1), z * scale) for x, z in poly]
        faces.append(tuple(range(base, len(verts))))
        slots.append(keys.index(key))
    me.from_pydata(verts, [], faces)
    for key in keys:
        me.materials.append(mats[key])
    for p, s in zip(me.polygons, slots):
        p.material_index = s
    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def face_layers():
    """Every face decal, in head heights from the centre of the face."""
    ex, ez = 0.19, 0.06
    both = lambda f: [layer for s in (-1, 1) for layer in f(s)]
    arc = lambda cx, cz, rx, rz, a0, a1, w: stroke(ellipse(cx, cz, rx, rz, a0, a1, 14), w)
    open_smile = [("ink", ellipse(0, -0.13, 0.15, 0.17, 180, 360)), ("red", ellipse(0, -0.255, 0.085, 0.045)), ("white", [(-0.115, -0.13), (0.115, -0.13), (0.10, -0.165), (-0.10, -0.165)])]
    return {
        "eyes_dot": both(lambda s: [("ink", ellipse(s * ex, ez, 0.052, 0.088)), ("white", ellipse(s * ex + 0.016, ez + 0.035, 0.018, 0.024))]),
        "eyes_wide": both(lambda s: [("ink", ellipse(s * ex, ez + 0.01, 0.098, 0.115)), ("white", ellipse(s * ex, ez + 0.01, 0.08, 0.097)), ("ink", ellipse(s * ex, ez + 0.01, 0.026, 0.032))]),
        "eyes_joy": both(lambda s: [("ink", arc(s * ex, ez - 0.03, 0.075, 0.085, 15, 165, 0.032))]),
        "eyes_shut": both(lambda s: [("ink", arc(s * ex, ez + 0.03, 0.075, 0.05, 200, 340, 0.03))]),
        "brows_up": both(lambda s: [("ink", arc(s * ex, 0.2, 0.08, 0.05, 30, 150, 0.026))]),
        "brows_worried": both(lambda s: [("ink", stroke([(s * 0.10, 0.25), (s * 0.18, 0.23), (s * 0.27, 0.185)], 0.03))]),
        "brows_angry": both(lambda s: [("ink", stroke([(s * 0.08, 0.15), (s * 0.18, 0.19), (s * 0.28, 0.24)], 0.042))]),
        "mouth_smile": [("ink", arc(0, -0.12, 0.13, 0.09, 200, 340, 0.028))],
        "mouth_grin": [("ink", ellipse(0, -0.13, 0.165, 0.135, 180, 360)), ("white", ellipse(0, -0.143, 0.14, 0.10, 180, 360))],
        "mouth_laugh": open_smile,
        "mouth_talk": [("ink", ellipse(0, -0.19, 0.08, 0.055)), ("red", ellipse(0, -0.215, 0.045, 0.022))],
        "mouth_o": [("ink", ellipse(0, -0.21, 0.052, 0.068))],
        "mouth_gasp": [("ink", ellipse(0, -0.21, 0.08, 0.10)), ("red", ellipse(0, -0.26, 0.05, 0.035))],
        "mouth_frown": [("ink", arc(0, -0.27, 0.11, 0.08, 25, 155, 0.028))],
        "mouth_wobble": [("ink", stroke([(-0.13, -0.22), (-0.08, -0.19), (-0.03, -0.22), (0.03, -0.19), (0.08, -0.22), (0.13, -0.19)], 0.028))],
        "mouth_wail": [("ink", ellipse(0, -0.29, 0.13, 0.13, 0, 180)), ("red", ellipse(0, -0.27, 0.07, 0.035))],
        "tears": both(lambda s: [("tear", stroke([(s * ex, -0.0), (s * ex, -0.17), (s * (ex + 0.01), -0.33)], 0.045))]),
        "sweat": [("tear", ellipse(0.31, 0.19, 0.026, 0.042))],
    }


# ---------------------------------------------------------------- hair
def hair_blobs(look, rng):
    """Smooth rounded lumps (centre, radii) in head heights from the head's centre; -y is the face."""
    length, style = look["hair_length"], look.get("hair_style", "straight")
    if length == "bald":
        return []
    cap = [((0, 0.05, 0.27), (0.57, 0.56, 0.36)), ((0, 0.24, 0.08), (0.55, 0.40, 0.44))]
    if style == "buzz":
        return []  # a close crop is a shell over the head, see build_avatar
    tufts = [((s * 0.50, -0.06, 0.18), (0.10, 0.24, 0.20)) for s in (-1, 1)]
    if length == "short" and not look.get("female"):
        size = 0.17 if style != "curly" else 0.2
        fringe = [((x, -0.40 + abs(x) * 0.12, 0.41 + rng.uniform(-0.02, 0.05)), (size, size * 0.95, size * 0.8)) for x in (-0.4, -0.2, 0.0, 0.2, 0.4)]
        crown = [((rng.uniform(-0.35, 0.35), rng.uniform(-0.2, 0.35), 0.54 + rng.uniform(-0.03, 0.04)), (0.23, 0.23, 0.15)) for _ in range(7 if style != "curly" else 12)]
        return cap + tufts + fringe + crown
    drop = {"short": 0.55, "medium": 0.95, "long": 1.55}[length]
    bangs = [((-0.2, -0.40, 0.39), (0.38, 0.17, 0.17)), ((0.28, -0.38, 0.40), (0.30, 0.17, 0.15))]
    back = [((0, 0.42, 0.32 - drop / 2), (0.54, 0.22, drop / 2 + 0.12))]
    sides = [((s * 0.55, 0.06, 0.26 - drop * 0.34), (0.13, 0.36, drop * 0.36 + 0.1)) for s in (-1, 1)]
    if style == "ponytail":
        back = [((0, 0.62, 0.12), (0.17, 0.17, 0.2)), ((0, 0.72, -0.25), (0.15, 0.15, 0.42))]
        sides = tufts
    return cap + bangs + back + sides


def blob_object(name, blobs, scale, centre, mat):
    bm = bmesh.new()
    for c, r in blobs:
        geo = bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=14, radius=1.0)
        for v in geo["verts"]:
            v.co = Vector((v.co.x * r[0] + c[0], v.co.y * r[1] + c[1], v.co.z * r[2] + c[2])) * scale
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    me.materials.append(mat)
    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = centre
    return obj


# ---------------------------------------------------------------- build
def shirt_print(look, mats, rng):
    """Flat artwork for the chest, in studs from the torso's centre."""
    neck = [("dark", ellipse(0, 0.80, 0.42, 0.26, 180, 360))]
    kind = look.get("print", "plain")
    if kind == "hoodie":
        return neck + [("dark", [(-0.5, -0.62), (0.5, -0.62), (0.36, -0.12), (-0.36, -0.12)]),
                       ("white", stroke([(-0.16, 0.56), (-0.17, 0.12)], 0.05)), ("white", stroke([(0.16, 0.56), (0.17, 0.16)], 0.05))]
    if kind == "jacket":
        return [("white", [(-0.17, 0.8), (0.17, 0.8), (0.0, 0.2)]), ("dark", stroke([(0, 0.2), (0, -0.78)], 0.05)),
                ("dark", [(-0.8, -0.35), (-0.35, -0.35), (-0.35, -0.42), (-0.8, -0.42)]), ("dark", [(0.35, -0.35), (0.8, -0.35), (0.8, -0.42), (0.35, -0.42)])]
    if kind == "badge":
        art = ("star", "heart", "stripes", "bolt")[look.get("art", 0) % 4]
        if art == "stripes":
            return [("print", [(-0.96, z - 0.09), (0.96, z - 0.09), (0.96, z + 0.09), (-0.96, z + 0.09)]) for z in (-0.5, -0.12, 0.26)] + neck
        if art == "heart":
            pts = [(0.024 * 16 * math.sin(a) ** 3, 0.024 * (13 * math.cos(a) - 5 * math.cos(2 * a) - 2 * math.cos(3 * a) - math.cos(4 * a)) - 0.05) for a in (2 * math.pi * i / 40 for i in range(40))]
            return neck + [("print", pts)]
        if art == "bolt":
            return neck + [("print", [(0.12, 0.42), (-0.26, -0.08), (-0.02, -0.08), (-0.14, -0.52), (0.28, 0.06), (0.04, 0.06)])]
        return neck + [("dark", star(0, -0.05, 0.47)), ("print", star(0, -0.05, 0.40))]
    return neck


def build_avatar(name, look, index):
    """An armature with 15 rigid parts bone-parented to it and its decals.
    Returns {"rig", "faces": {part: object}, "props": {name: object}}."""
    seed = sum(ord(c) * (i + 3) for i, c in enumerate(name))
    rng = random.Random(seed)
    look = dict(look, art=seed)  # the same shirt as in Roblox Studio (robloxAvatar.ts)
    arm = bpy.data.armatures.new(name + "_Rig")
    rig = bpy.data.objects.new(name, arm)
    bpy.context.scene.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    for bone, joint in A.JOINTS.items():
        eb = arm.edit_bones.new(bone)
        head = Vector(joint) * U
        length = max(A.PARTS[bone][0][2], 0.3) * U
        eb.head, eb.tail, eb.roll = head, head + Vector((0, 0, length if bone in ("LowerTorso", "UpperTorso", "Head") else -length)), 0.0
    for bone, (_, parent, _) in A.PARTS.items():
        if parent:
            arm.edit_bones[bone].parent = arm.edit_bones[parent]
    bpy.ops.object.mode_set(mode="OBJECT")
    for pb in rig.pose.bones:
        pb.rotation_mode = "XYZ"
    top = look["top"]
    light_top = sum(top) / 3 > 0.55
    colours = {"skin": look["skin"], "top": top, "bottom": look["bottom"], "shoes": look["shoes"], "hair": look["hair"],
               "dark": shade(top, 0.62), "cuff": shade(top, 0.8), "sole": (0.1, 0.1, 0.12), "print": (0.88, 0.2, 0.24) if light_top else (0.98, 0.82, 0.2),
               "ink": INK, "white": WHITE, "red": RED}
    mats = {k: plastic(f"{name}_{k}", c, 0.3 if k == "hair" else 0.45) for k, c in colours.items()}
    mats["tear"] = plastic(name + "_tear", TEAR, 0.1, 0.5)
    long_sleeve, long_leg = look["sleeves"] == "long", look["legs"] == "long"
    colour = {"LowerTorso": "bottom", "UpperTorso": "top", "Head": "skin", "Foot": "shoes", "Hand": "skin", "UpperArm": "top",
              "LowerArm": "top" if long_sleeve else "skin", "UpperLeg": "bottom", "LowerLeg": "bottom" if long_leg else "skin"}

    def add(obj, bone):
        attach(obj, rig, bone)
        return obj

    def block(part, dims, centre, mat, bone, bevel):
        me = box_mesh(f"{name}_{part}", dims, bevel)
        me.materials.append(mats[mat])
        obj = bpy.data.objects.new(f"{name}_{part}", me)
        bpy.context.scene.collection.objects.link(obj)
        obj.location = centre
        return add(obj, bone)

    for bone, (size, _, offset) in A.PARTS.items():
        kind = bone.replace("Left", "").replace("Right", "")
        centre = (Vector(A.JOINTS[bone]) + Vector(offset)) * U
        dims = Vector(size) * U
        if kind == "Head":
            block(bone, dims, centre, "skin", bone, dims.x * 0.24)
        else:  # blocks sit flush so a limb reads as one piece, with a hair of width between limbs
            block(bone, Vector((dims.x * 0.985, dims.y * 0.985, dims.z * 1.01)), centre, colour[kind], bone, 0.012)
    wide = 1.012 * U
    for side in (-1, 1):
        s = "Left" if side > 0 else "Right"
        cuff = 2.3 if long_sleeve else 3.0
        block(s + "Cuff", (wide, wide, 0.14 * U), Vector((side * 1.5, 0, cuff)) * U, "cuff", s + ("LowerArm" if long_sleeve else "UpperArm"), 0.004)
        block(s + "Sole", (wide, wide, 0.07 * U), Vector((side * 0.5, 0, 0.035)) * U, "sole", s + "Foot", 0.004)
        block(s + "Stripe", (wide, wide, 0.05 * U), Vector((side * 0.5, 0, 0.21)) * U, "red", s + "Foot", 0.004)
        laces = [("ink", stroke([(-0.2, z), (0.2, z)], 0.025)) for z in (-0.02, 0.05)]
        shoe = decal(f"{name}_{s}Laces", laces, U, -0.507 * U, mats)
        shoe.location = Vector((side * 0.5, 0, 0.1)) * U
        add(shoe, s + "Foot")
    chest = decal(name + "_Print", shirt_print(look, mats, rng), U, -0.4935 * U, mats)
    chest.location = Vector((0, 0, 3.2)) * U
    add(chest, "UpperTorso")
    if look["dress"]:
        me = bpy.data.meshes.new(name + "_Skirt")
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, segments=32, radius1=1.35 * U, radius2=1.05 * U, depth=1.3 * U)
        bm.to_mesh(me)
        bm.free()
        me.materials.append(mats["bottom"])
        skirt = bpy.data.objects.new(name + "_Skirt", me)
        bpy.context.scene.collection.objects.link(skirt)
        skirt.location, skirt.scale = Vector((0, 0, 1.75)) * U, (1.0, 0.6, 1.0)
        add(skirt, "LowerTorso")
    size = A.PARTS["Head"][0][2] * U
    centre = (Vector(A.JOINTS["Head"]) + Vector(A.PARTS["Head"][2])) * U
    if look["hair_length"] != "bald":  # a close shell: the whole haircut when buzzed, else the base under the curls
        shell = Vector((1.045, 1.02, 0.46)) * size
        block("Crop", shell, centre + Vector((0, 0.045 * size, 0.30 * size)), "hair", "Head", shell.z * 0.46)
    blobs = hair_blobs(look, rng)
    if blobs:
        add(blob_object(name + "_HairBlobs", blobs, size, centre, mats["hair"]), "Head")
        if look.get("female"):
            bow = [((0.30 + s * 0.13, -0.18, 0.62), (0.13, 0.06, 0.09)) for s in (-1, 1)] + [((0.30, -0.19, 0.62), (0.05, 0.06, 0.05))]
            mats["bow"] = plastic(name + "_bow", (0.95, 0.25, 0.6), 0.3)
            add(blob_object(name + "_Bow", bow, size, centre, mats["bow"]), "Head")
    faces = {}
    for part, layers in face_layers().items():
        obj = decal(f"{name}_{part}", layers, size, -size / 2, mats)
        obj.location = centre
        faces[part] = add(obj, "Head")
    # something to hold: a small glowing box between the hands
    mats["gift"] = plastic(name + "_gift", (1.0, 0.85, 0.3), 0.3, 2.0)
    me = box_mesh(name + "_Held", (1.1 * U, 0.8 * U, 0.8 * U), 0.02)
    me.materials.append(mats["gift"])
    held = bpy.data.objects.new(name + "_Held", me)
    bpy.context.scene.collection.objects.link(held)
    held.location = Vector((0, -2.05, 3.1)) * U
    add(held, "UpperTorso")
    return {"rig": rig, "faces": faces, "props": {"held": held}}


# ---------------------------------------------------------------- per-frame keys
def pose(avatar, p, position, facing, scale):
    """Apply an anim_logic.body_pose at a place and heading, keyed on the current frame."""
    rig, r = avatar["rig"], math.radians
    rig.location = (position[0], position[1], position[2] + p["up"] * U * scale)
    rig.rotation_euler = (0, 0, r(facing))
    rig.scale = (scale, scale, scale)
    turns = {"UpperTorso": (r(p["lean"]), 0, 0), "Head": (r(p["nod"]), r(p["turn"]), 0),
             "LeftUpperArm": (-r(p["la"]), 0, -r(p["las"])), "RightUpperArm": (-r(p["ra"]), 0, r(p["ras"])),
             "LeftUpperLeg": (-r(p["ll"]), 0, 0), "RightUpperLeg": (-r(p["rl"]), 0, 0)}
    rig.keyframe_insert("location")
    rig.keyframe_insert("rotation_euler")
    for bone, rot in turns.items():
        rig.pose.bones[bone].rotation_euler = rot
        rig.pose.bones[bone].keyframe_insert("rotation_euler")


def show(avatar, visible, state):
    """Key decal and prop visibility, only where it changes. state remembers what is showing."""
    for name, obj in [*avatar["faces"].items(), *avatar["props"].items()]:
        on = name in visible
        if state.get(name) != on:
            obj.hide_render = obj.hide_viewport = not on
            obj.keyframe_insert("hide_render")
            obj.keyframe_insert("hide_viewport")
            state[name] = on
