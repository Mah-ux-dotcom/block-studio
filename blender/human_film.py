"""Animated scene with human characters: anime, semi-realistic or realistic (runs inside Blender).

blender --background --python human_film.py -- <film.json> <output_dir>

film.json:
  {"style": "anime|semi|realistic", "location": "street", "timeOfDay": "day", "quality": "draft|standard|high|maximum",
   "fps": 24, "width": 1920, "height": 1080, "engine": "auto|eevee|cycles", "seed": 7,
   "characters": [{"name": "Kai", "blend": "<character build>.blend"}],
   "lines": [{"speaker": "Kai", "text": "...", "start": 0.0, "end": 1.3}],
   "intro": 2.5, "outro": 1.5, "entrance": "walk|run|none", "fight": {"seconds": 9, "winner": 0} | null}

The built characters walk or run in, speak their lines, and fight. film_logic.py decides what
happens when; this file bends the real character rigs to it (two-bone limbs, planted feet, blows aimed
at the opponent's body), films it and renders PNG frames plus an effects track (sfx.wav).
Anime: cel shading, ink outlines, poses held on twos, impact stars and speed lines.
Writes film-report.json.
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
from mathutils import Matrix, Quaternion, Vector  # type: ignore

import anim_logic as A  # noqa: E402
import film_logic as F  # noqa: E402
import scene_builder as SB  # noqa: E402
import set_library as S  # noqa: E402
import set_locations as L  # noqa: E402

UP = Vector((0, 0, 1))
SPINE = ("spine05", "spine04", "spine03", "spine02", "spine01")
NECK = ("neck01", "neck02", "neck03", "head")


def rot(axis, deg):
    return Matrix.Rotation(math.radians(deg), 3, axis)


def lean_turn(lean, turn):
    """Lean forward (toward -Y) and turn left, in the character's frame."""
    return rot("X", lean) @ rot("Z", turn)


def between(a, b, u):
    return a.to_quaternion().slerp(b.to_quaternion(), u).to_matrix()


def f_curves(id_block):
    ad = id_block.animation_data
    if not ad or not ad.action:
        return []
    if hasattr(ad.action, "layers") and len(ad.action.layers):  # Blender 4.4+
        return [fc for layer in ad.action.layers for strip in layer.strips for bag in strip.channelbags for fc in bag.fcurves]
    return list(ad.action.fcurves)


def set_interpolation(id_block, kind):
    for fc in f_curves(id_block):
        for kp in fc.keyframe_points:
            kp.interpolation = kind


# ---------------------------------------------------------------- characters
class Actor:
    """Poses one MPFB character (its default rig). Rotations are worked out here, not by the
    dependency graph, so a frame costs almost nothing."""

    def __init__(self, ch):
        self.rig, self.objs = SB.append_character(ch["blend"], ch.get("name"))
        self.name = ch["name"]
        rig = self.rig
        rig.animation_data_clear()
        need = ("root", "upperarm01.L", "lowerarm01.L", "wrist.L", "upperleg01.L", "lowerleg01.L", "foot.L", "head", *SPINE)
        missing = [b for b in need if b not in rig.data.bones]
        if missing:
            raise RuntimeError(f"{self.name}: this rig cannot be animated (no bone {missing[0]}). Build the character with the default rig.")
        rig.location = (0, 0, 0)
        rig.rotation_mode = "XYZ"
        # whatever the rig's own turn and scale: use bones in the character's own upright frame
        frame = rig.matrix_world.to_3x3()
        self.scale = frame.col[0].length
        turn = frame.normalized()
        self.to_rig = turn.inverted()
        self.rest = {b.name: turn @ b.matrix_local.to_3x3() for b in rig.data.bones}
        self.at = {b.name: frame @ b.head_local for b in rig.data.bones}
        self.order = [b.name for b in rig.data.bones]  # parents come first
        self.order.sort(key=lambda n: len(rig.data.bones[n].parent_recursive))
        self.parent = {b.name: b.parent.name if b.parent else None for b in rig.data.bones}
        low, _ = SB.character_feet_and_head(rig, self.objs)
        self.sole = low
        self.base_rotation = turn
        at = self.at
        self.hip = at["root"].z - low
        self.leg = (at["lowerleg01.L"] - at["upperleg01.L"]).length + (at["foot.L"] - at["lowerleg01.L"]).length
        self.arm = (at["lowerarm01.L"] - at["upperarm01.L"]).length + (at["wrist.L"] - at["lowerarm01.L"]).length
        self.ankle = at["foot.L"].z - low
        self.fist = {side: self._fist(side) for side in "LR"}
        self.keyed = set()
        for pb in rig.pose.bones:
            pb.rotation_mode = "QUATERNION"
            pb.matrix_basis.identity()
            for con in list(pb.constraints):
                pb.constraints.remove(con)

    def _fist(self, side):
        """Finger bones and the axis that closes them toward the palm."""
        fingers = [n for n in self.order if n.startswith("finger") and n.endswith("." + side)]
        index, little = self.at.get(f"finger2-1.{side}"), self.at.get(f"finger5-1.{side}")
        if index is None or little is None:
            return {}
        axis = (little - index).normalized() * (1 if side == "L" else -1)
        # the thumb folds over the fingers, about the hand's long axis
        long = (index - self.at[f"wrist.{side}"]).normalized()
        thumb = long * (1 if side == "L" else -1)
        return {n: thumb if n.startswith("finger1") else axis for n in fingers}

    def solve(self, p, others=None, mouth=0.0, fist=1.0):
        """Body rotations and joint places for a pose, in the character's frame, feet at z = 0."""
        turn, place = {}, {}
        hips, chest = lean_turn(*p["hips"]), lean_turn(*p["chest"])
        head = lean_turn(p["head"][0] + p["chest"][0] * 0.25, p["head"][1])
        low = Vector((0, 0, self.sole))
        px, py, pz = p["pelvis"]
        place["root"] = Vector((px * self.hip, -py * self.hip, self.hip * (1 + pz)))
        wanted = {"root": hips}
        for i, n in enumerate(SPINE):
            wanted[n] = between(hips, chest, (i + 1) / len(SPINE))
        for i, n in enumerate(NECK):
            wanted[n] = between(chest, head, (i + 1) / len(NECK))
        if mouth and "jaw" in self.rest:
            wanted["jaw"] = head @ rot("X", 12 * mouth)

        def run(names):
            for n in names:
                par = self.parent[n]
                if par is None:
                    turn[n] = wanted.get(n, hips)
                    place.setdefault(n, self.at[n] - low)
                else:
                    turn[n] = wanted.get(n, turn[par])
                    place[n] = place[par] + turn[par] @ (self.at[n] - self.at[par])

        run(self.order)
        joints = {"head": place["head"] + turn["head"] @ Vector((0, -0.07, 0.05)), "body": place["spine02"] + turn["spine02"] @ Vector((0, -0.1, 0.0))}
        if others is None:
            return joints
        shoulders = (place["upperarm01.L"] + place["upperarm01.R"]) / 2
        aim = p["aim"]
        goal = others["body"].lerp(others["head"], aim[4]) if others.get("head") is not None else None
        for i, (side, key) in enumerate((("L", "hl"), ("R", "hr"))):
            sg = 1 if side == "L" else -1
            sh = place[f"upperarm01.{side}"]
            x, y, z = p[key]
            target = shoulders + Vector((x, -y, z)) * self.arm
            if goal is not None and aim[i] > 0:  # the wrist stops a hand's length short of the target
                target = target.lerp(goal - (goal - sh).normalized() * 0.1, aim[i])
            a = (self.at[f"lowerarm01.{side}"] - self.at[f"upperarm01.{side}"]).length
            b = (self.at[f"wrist.{side}"] - self.at[f"lowerarm01.{side}"]).length
            mid, end = F.two_bone(sh, target, a, b, chest @ Vector((0.55 * sg, 0.35, -0.75)))
            self._limb(wanted, turn, f"upperarm01.{side}", f"lowerarm01.{side}", f"wrist.{side}", sh, Vector(mid), Vector(end))
            for n, axis in self.fist[side].items():
                joint = int(n.split("-")[1][0])
                bend = (34, 22, 30) if n.startswith("finger1") else (72, 95, 60)
                wanted[n] = ("curl", axis, bend[min(joint, 3) - 1] * (0.2 + 0.8 * fist))
        for i, (side, key, pitch) in enumerate((("L", "fl", "pl"), ("R", "fr", "pr"))):
            hip = place[f"upperleg01.{side}"]
            x, y, z = p[key]
            tilt = p[pitch][0]
            lift = max(0.0, math.sin(math.radians(tilt))) * 0.13 if z < 0.2 else 0.0  # up on the ball of the foot
            target = Vector((x * self.leg, -y * self.leg, z * self.leg + self.ankle + lift))
            if goal is not None and aim[i + 2] > 0:
                target = target.lerp(goal - (goal - hip).normalized() * 0.1, aim[i + 2])
            a = (self.at[f"lowerleg01.{side}"] - self.at[f"upperleg01.{side}"]).length
            b = (self.at[f"foot.{side}"] - self.at[f"lowerleg01.{side}"]).length
            mid, end = F.two_bone(hip, target, a, b, hips @ Vector((0.12 if side == "L" else -0.12, -1, 0.15)))
            self._limb(wanted, turn, f"upperleg01.{side}", f"lowerleg01.{side}", f"foot.{side}", hip, Vector(mid), Vector(end))
            shin = wanted[f"lowerleg01.{side}"]
            if z < 0.2 and p["pelvis"][2] > -0.5:
                wanted[f"foot.{side}"] = rot("Z", p["hips"][1] * 0.6 + (8 if side == "L" else -8)) @ rot("X", tilt)
            else:
                wanted[f"foot.{side}"] = shin @ rot("X", tilt)
        # second pass with the limbs, and each finger curled on top of the joint before it
        turn.clear()
        keep_root = place["root"]
        place.clear()
        place["root"] = keep_root
        for n in self.order:
            w = wanted.get(n)
            if isinstance(w, tuple):
                par = self.parent[n]
                wanted[n] = turn[par] @ Matrix.Rotation(math.radians(w[2]), 3, w[1])
            run([n])
        joints.update({"turn": turn, "place": place, "limbs": [place["wrist.L"] + turn["wrist.L"] @ Vector((0.05, -0.05, 0)),
                       place["wrist.R"] + turn["wrist.R"] @ Vector((-0.05, -0.05, 0)), place["foot.L"].copy(), place["foot.R"].copy()]})
        return joints

    def _limb(self, wanted, turn, upper, lower, end_bone, root, mid, end):
        par = turn[self.parent[upper]]
        r0 = par @ (self.at[lower] - self.at[upper])
        d1 = r0.rotation_difference(mid - root).to_matrix() @ par
        r1 = d1 @ (self.at[end_bone] - self.at[lower])
        wanted[upper] = d1
        wanted[lower] = r1.rotation_difference(end - mid).to_matrix() @ d1

    def key(self, frame, solved, ground, facing):
        rig = self.rig
        spin = rot("Z", facing)
        rig.location = ground - spin @ Vector((0, 0, self.sole))
        rig.rotation_euler = (spin @ self.base_rotation).to_euler("XYZ")
        rig.keyframe_insert("location", frame=frame)
        rig.keyframe_insert("rotation_euler", frame=frame)
        turn = solved["turn"]
        for n in self.order:
            par = self.parent[n]
            local = (turn[par].inverted() @ turn[n]) if par else turn[n]
            rest = self.rest[n]
            q = (rest.inverted() @ local @ rest).to_quaternion()
            if n not in self.keyed and abs(q.w) > 0.99999:
                continue
            pb = rig.pose.bones[n]
            if n in self.keyed and pb.rotation_quaternion.dot(q) < 0:
                q.negate()  # the short way round between keys
            if n not in self.keyed and frame > 1:
                pb.rotation_quaternion = Quaternion()
                pb.keyframe_insert("rotation_quaternion", frame=1)
            self.keyed.add(n)
            pb.rotation_quaternion = q
            pb.keyframe_insert("rotation_quaternion", frame=frame)
        root = rig.pose.bones["root"]
        move = solved["place"]["root"] - (self.at["root"] - Vector((0, 0, self.sole)))
        root.location = self.rest["root"].inverted() @ move / self.scale
        root.keyframe_insert("location", frame=frame)


# ---------------------------------------------------------------- looks
def tree_output(mat):
    nt = mat.node_tree
    return next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output),
                next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"), None))


def cel(mat, light, soft):
    """Two flat tones and a thin rim, from the material's own colour and its angle to the key light."""
    nt, (sock, rgba) = mat.node_tree, SB.surface_colour(mat)
    out = tree_output(mat)
    if out is None:
        return False
    N, link = nt.nodes, nt.links

    def math_node(op, a, b=0.0):
        n = N.new("ShaderNodeMath")
        n.operation = op
        for i, v in enumerate((a, b)):
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                link.new(v, n.inputs[i])
        return n.outputs[0]

    geo = N.new("ShaderNodeNewGeometry")
    dot = N.new("ShaderNodeVectorMath")
    dot.operation = "DOT_PRODUCT"
    link.new(geo.outputs["Normal"], dot.inputs[0])
    dot.inputs[1].default_value = light
    lit = dot.outputs["Value"]
    ramp = N.new("ShaderNodeMapRange")
    ramp.interpolation_type = "SMOOTHSTEP"
    edge = 0.08
    ramp.inputs["From Min"].default_value, ramp.inputs["From Max"].default_value = edge - soft, edge + soft
    link.new(lit, ramp.inputs["Value"])

    def tinted(mult):
        n = N.new("ShaderNodeVectorMath")
        n.operation = "MULTIPLY"
        if sock is not None:
            link.new(sock, n.inputs[0])
        else:
            n.inputs[0].default_value = rgba[:3]
        n.inputs[1].default_value = mult
        return n.outputs[0]

    mix = N.new("ShaderNodeVectorMath")
    mix.operation = "ADD"
    bright, dark = N.new("ShaderNodeVectorMath"), N.new("ShaderNodeVectorMath")
    for n, col, fac in ((bright, tinted((1.12, 1.1, 1.06)), ramp.outputs[0]), (dark, tinted((0.5, 0.42, 0.56)), math_node("SUBTRACT", 1.0, ramp.outputs[0]))):
        n.operation = "SCALE"
        link.new(col, n.inputs[0])
        link.new(fac, n.inputs["Scale"])
        link.new(n.outputs[0], mix.inputs[0 if n is bright else 1])
    facing = N.new("ShaderNodeLayerWeight")
    facing.inputs["Blend"].default_value = 0.5
    rim = math_node("MULTIPLY", math_node("MULTIPLY", math_node("GREATER_THAN", facing.outputs["Facing"], 0.86), ramp.outputs[0]), 0.35)
    glow = N.new("ShaderNodeMath")
    glow.operation = "ADD"
    glow.inputs[0].default_value = 1.0
    link.new(rim, glow.inputs[1])
    em = N.new("ShaderNodeEmission")
    link.new(mix.outputs[0], em.inputs["Color"])
    link.new(glow.outputs[0], em.inputs["Strength"])
    for old in list(out.inputs["Surface"].links):
        link.remove(old)
    link.new(em.outputs[0], out.inputs["Surface"])
    return True


def ink_material():
    mat = bpy.data.materials.get("BT_Ink")
    if mat:
        return mat
    mat = bpy.data.materials.new("BT_Ink")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out, mix = nt.nodes.new("ShaderNodeOutputMaterial"), nt.nodes.new("ShaderNodeMixShader")
    geo, clear, em = nt.nodes.new("ShaderNodeNewGeometry"), nt.nodes.new("ShaderNodeBsdfTransparent"), nt.nodes.new("ShaderNodeEmission")
    path = nt.nodes.new("ShaderNodeLightPath")
    em.inputs["Color"].default_value = (0.012, 0.008, 0.015, 1)
    # seen only by the camera, and only from behind: the ink never shades the character
    hide = nt.nodes.new("ShaderNodeMath")
    hide.operation = "MAXIMUM"
    inv = nt.nodes.new("ShaderNodeMath")
    inv.operation = "SUBTRACT"
    inv.inputs[0].default_value = 1.0
    nt.links.new(path.outputs["Is Camera Ray"], inv.inputs[1])
    nt.links.new(geo.outputs["Backfacing"], hide.inputs[0])
    nt.links.new(inv.outputs[0], hide.inputs[1])
    nt.links.new(hide.outputs[0], mix.inputs[0])
    nt.links.new(em.outputs[0], mix.inputs[1])
    nt.links.new(clear.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    mat.use_backface_culling = True
    return mat


def outline(obj, width):
    """An inverted hull: a slightly larger copy of the surface, drawn only where it peeks out behind."""
    obj.data.materials.append(ink_material())
    m = obj.modifiers.new("BT_Outline", "SOLIDIFY")
    m.thickness, m.offset = width, 1.0
    m.use_flip_normals = True
    m.use_rim = False
    m.material_offset = len(obj.data.materials) - 1


def hair_mass(actor, width):
    """Anime hair: the strands give way to one inked, clumped shape grown out of the scalp cap."""
    cap = next((o for o in actor.objs if o.type == "MESH" and o.name.startswith("BT_HairLength")), None)
    scalp = next((o for o in actor.objs if o.type == "MESH" and o.name.startswith("BT_Hair") and o is not cap), None)
    if scalp is None:
        return
    strands = next((o for o in actor.objs if o.type == "CURVES" and o.name.startswith("BT_HairStrands")), None)
    colour = SB.surface_colour(strands.data.materials[0])[1] if strands and strands.data.materials and strands.data.materials[0] else None
    if strands:
        strands.hide_render = True
    rng = random.Random(len(actor.name) * 7 + 3)
    me = scalp.data
    pts = [v.co.copy() for v in me.vertices]
    normals = [v.normal.copy() for v in me.vertices]
    if not pts:
        return
    # spikes: cones rooted on the scalp, leaning up, back and out, all in one mesh on the head bone
    head = actor.at["head"]
    chosen, gap = [], 0.03
    order = list(range(len(pts)))
    rng.shuffle(order)
    for i in order:
        if all((pts[i] - pts[j]).length > gap for j in chosen):
            chosen.append(i)
    top = max(p.z for p in pts)
    verts, faces = [], []
    for i in chosen:
        co, no = pts[i], normals[i]
        front = max(0.0, -no.y)
        lean = Vector((no.x * 0.9, no.y * 0.8 + 0.35 * (1 - front), 0.2 + 0.5 * max(0, no.z) - 0.7 * front))
        d = (no * 0.55 + lean).normalized()
        long = rng.uniform(0.05, 0.085) * (0.75 if co.z < top - 0.12 else 1.15)
        r = 0.021
        a = d.orthogonal().normalized()
        b = d.cross(a)
        base = len(verts)
        root = co - no * 0.012
        bend = Vector((0, 0.012, -0.018))
        for ring, (k, w) in enumerate(((0.0, 1.0), (0.4, 0.85), (0.75, 0.45))):
            for s in range(6):
                t = s / 6 * 2 * math.pi
                verts.append(root + d * long * k + bend * k * k + (a * math.cos(t) + b * math.sin(t) * 0.7) * r * w)
        verts.append(root + d * long + bend)
        for ring in range(2):
            for s in range(6):
                q = (s + 1) % 6
                faces.append((base + ring * 6 + s, base + ring * 6 + q, base + ring * 6 + 6 + q, base + ring * 6 + 6 + s))
        for s in range(6):
            faces.append((base + 12 + s, base + 12 + (s + 1) % 6, base + 18))
    mesh = bpy.data.meshes.new("BT_AnimeHair")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    for poly in mesh.polygons:
        poly.use_smooth = True
    obj = bpy.data.objects.new("BT_AnimeHair", mesh)
    bpy.context.scene.collection.objects.link(obj)
    mat = bpy.data.materials.new("BT_AnimeHair")
    mat.use_nodes = True
    if colour is None:
        _, colour = SB.surface_colour(scalp.data.materials[0]) if scalp.data.materials else (None, (0.05, 0.04, 0.05, 1))
    # strand colours are for fine translucent fibres; a solid shape needs them a little lighter
    colour = tuple(min(0.9, c * 1.25 + 0.008) for c in colour[:3]) + (1.0,)
    next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Base Color"].default_value = colour
    mesh.materials.append(mat)
    for old in [s for s in scalp.material_slots]:
        old.material = mat
    obj.matrix_world = scalp.matrix_world.copy()
    keep = obj.matrix_world.copy()
    group = obj.vertex_groups.new(name="head")
    group.add(list(range(len(verts))), 1.0, "REPLACE")
    arm = obj.modifiers.new("Armature", "ARMATURE")
    arm.object = actor.rig
    obj.parent = actor.rig
    obj.matrix_world = keep
    actor.objs.append(obj)
    return head


def apply_look(style, actors, light):
    if style == "realistic":
        return
    soft = 0.03 if style == "anime" else 0.45
    width = 0.0032 if style == "anime" else 0.0014
    done = set()
    for a in actors:
        if style == "anime":
            hair_mass(a, width)
        for o in a.objs:
            if o.type not in ("MESH", "CURVES") or o.hide_render:
                continue
            for slot in o.material_slots:
                m = slot.material
                if m and m.use_nodes and m.name not in done and (style == "anime" or o.type == "MESH" and "Eye" not in o.name):
                    done.add(m.name)
                    if style == "anime":
                        cel(m, light, soft)
            if o.type == "MESH" and "Eye" not in o.name:
                outline(o, width / a.scale)


# ---------------------------------------------------------------- effects
def emission(name, rgb, strength=1.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out, em = nt.nodes.new("ShaderNodeOutputMaterial"), nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*rgb, 1)
    em.inputs["Strength"].default_value = strength
    nt.links.new(em.outputs[0], out.inputs["Surface"])
    return mat


def show_between(obj, f0, f1):
    for f, hidden in ((0, True), (f0, False), (f1, True)):
        obj.hide_render = obj.hide_viewport = hidden
        obj.keyframe_insert("hide_render", frame=f)
        obj.keyframe_insert("hide_viewport", frame=f)
    set_interpolation(obj, "CONSTANT")


def flat_mesh(name, polys, mat):
    verts, faces = [], []
    for poly in polys:
        faces.append(tuple(range(len(verts), len(verts) + len(poly))))
        verts += [(x, y, 0) for x, y in poly]
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.materials.append(mat)
    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def impact(events, places, cam_at, fps, style, seed):
    """A spiky star at each contact, turned to the camera and in front of the bodies."""
    white, warm = emission("BT_Star", (1, 1, 1), 1.6), emission("BT_StarEdge", (1.0, 0.55, 0.08), 1.3)
    rng = random.Random(seed)
    for e, at in zip(events, places):
        if e["kind"] not in ("hit", "block") or at is None:
            continue
        size = (0.12 if e["kind"] == "hit" else 0.075) * (0.7 + 0.5 * e["power"])
        f0 = int(round(e["t"] * fps)) + 1
        to_cam = (cam_at(f0) - at).normalized()
        for k, (mat, scale) in enumerate(((warm, 1.25), (white, 0.85))):
            n = 11
            pts = []
            for i in range(n * 2):
                r = size * scale * (rng.uniform(0.75, 1.25) if i % 2 == 0 else 0.36)
                t = i / (n * 2) * 2 * math.pi
                pts.append((r * math.cos(t), r * math.sin(t)))
            star = flat_mesh("BT_Impact", [[(0, 0), pts[i], pts[(i + 1) % len(pts)]] for i in range(len(pts))], mat)
            star.location = at + to_cam * (0.25 + 0.01 * k)
            star.rotation_euler = to_cam.to_track_quat("Z", "Y").to_euler()
            show_between(star, f0, f0 + max(2, round(fps * (0.09 if style == "anime" else 0.05))))


def speed_lines(cam, scene, spans, fps, seed):
    """Dark streaks from the edges of the frame toward its middle while a blow travels."""
    w, h = scene.render.resolution_x, scene.render.resolution_y
    half_w = 0.5 * 36 / 50 if w >= h else 0.5 * 36 / 50 * w / h  # at 1 m for a 50 mm lens; scaled with the lens below
    half_h = half_w * h / w
    mat = emission("BT_Speed", (0.97, 0.97, 1.0), 1.2)
    rng = random.Random(seed)
    for f0, f1 in spans:
        for part, f in enumerate(range(f0, f1, 2)):  # redrawn every two frames, like hand-drawn lines
            polys = []
            for _ in range(46):
                t = rng.uniform(0, 2 * math.pi)
                c, s = math.cos(t), math.sin(t)
                inner, wide = rng.uniform(0.78, 1.05), rng.uniform(0.004, 0.018)
                polys.append([(half_w * inner * c, half_h * inner * s), (half_w * 1.6 * math.cos(t - wide), half_h * 1.6 * math.sin(t - wide)),
                              (half_w * 1.6 * math.cos(t + wide), half_h * 1.6 * math.sin(t + wide))])
            o = flat_mesh("BT_SpeedLines", polys, mat)
            o.parent = cam
            o.location = (0, 0, -0.35 * cam["lens_at"][str(f)] / 50 if str(f) in cam["lens_at"] else -0.35)
            o.scale = (0.35, 0.35, 1)
            show_between(o, f, min(f + 2, f1))


# ---------------------------------------------------------------- stage and camera
def find_stage(loc, cam_pos, half, bounds):
    """Open ground: the middle and direction of the line the characters move on."""
    focus = Vector((loc.spots[0][0], loc.spots[0][1], 0)) if loc.spots else Vector((loc.focus.x, loc.focus.y, 0))
    view = Vector((focus.x - cam_pos.x, focus.y - cam_pos.y, 0)).normalized()
    best = None
    for swing in (0, 20, -20, 40, -40, 65, -65, 90):
        across = rot("Z", swing) @ Vector((-view.y, view.x, 0))
        for dx in (0, 0.7, -0.7, 1.4, -1.4, 2.4, -2.4, 3.4, -3.4):
            for dy in (0, -0.7, 0.7, -1.5, 1.5, -2.5, 2.5, -4, -5.5):
                mid = focus + Vector((-view.y, view.x, 0)) * dx + view * dy
                bad = 0
                for k in range(-6, 7):
                    for side in (-0.4, 0.4):
                        p = mid + across * (half * k / 6) + Vector((-across.y, across.x, 0)) * side
                        inside = not bounds or (bounds[0] <= p.x <= bounds[1] and bounds[2] <= p.y <= bounds[3])
                        if not inside or SB.floor_height(p.x, p.y) > 0.3:
                            bad += 1
                cost = bad * 10 + abs(swing) / 40 + (abs(dx) + abs(dy)) / 3
                if best is not None and cost >= best[0]:
                    continue
                out = Vector((-across.y, across.x, 0))
                out = out if out.dot(view) < 0 else -out
                deps = bpy.context.evaluated_depsgraph_get()
                for k in (-1, -0.5, 0, 0.5, 1):  # posts and trees between the camera's side and the characters
                    for deg in (-25, 0, 25):
                        ray = rot("Z", deg) @ out
                        if bpy.context.scene.ray_cast(deps, mid + across * (half * k) + UP * 1.2, ray, distance=4.0)[0]:
                            cost += 1.5
                if best is None or cost < best[0]:
                    best = (cost, bad, mid, across)
        if best[0] < 1.5:
            break
    _, bad, mid, across = best
    mid = Vector((mid.x, mid.y, min(0.3, SB.floor_height(mid.x, mid.y))))
    return mid, across, bad


def clear_shot(scene, f0, f1, points, is_cast, hidden):
    """Take small things (posts, trunks, lamps) that still stand in the way out of this shot, as a film crew
    would. points: [(frame, camera, [what must be seen])]. Walls and furniture stay."""
    deps = bpy.context.evaluated_depsgraph_get()
    small = [(o, o.matrix_world @ (sum((Vector(c) for c in o.bound_box), Vector()) / 8)) for o in scene.objects
             if o.type == "MESH" and not is_cast(o) and max(o.dimensions.x, o.dimensions.y) < 1.3 and not o.name.startswith("BT_")]
    for _, eye, subjects in points:
        near = min((s - eye).length for s in subjects)
        look = (sum(subjects, Vector()) / len(subjects) - eye).normalized()
        for o, c in small:  # close to the lens it would fill the frame, even beside the characters
            flat = Vector((c.x - eye.x, c.y - eye.y, 0))
            if flat.length < near * 0.85 and flat.length > 1e-3 and flat.normalized().dot(Vector((look.x, look.y, 0)).normalized()) > 0.72:
                hidden.setdefault(o.name, set()).add((f0, f1))
        for s in subjects:
            origin, left = s.copy(), (eye - s).length
            d = (eye - s).normalized()
            while left > 0.05:
                hit, at, _n, _i, obj, _m = scene.ray_cast(deps, origin, d, distance=left)
                if not hit:
                    break
                size = obj.dimensions
                if not is_cast(obj) and max(size.x, size.y) < 1.3:
                    where = obj.matrix_world @ (sum((Vector(c) for c in obj.bound_box), Vector()) / 8)
                    for o in scene.objects:  # with what it carries: a tree's crown, a lamp's head
                        if o.type != "MESH" or is_cast(o) or max(o.dimensions.x, o.dimensions.y) > 4:
                            continue
                        c = o.matrix_world @ (sum((Vector(q) for q in o.bound_box), Vector()) / 8)
                        if o == obj or (Vector((c.x - where.x, c.y - where.y)).length < 1.4 and c.z - o.dimensions.z / 2 > 1.4 and c.z > where.z):
                            hidden.setdefault(o.name, set()).add((f0, f1))
                step = (at - origin).length + 0.03
                origin = origin + d * step
                left -= step


def frame_width(lens, w, h):
    return 36 / lens if w >= h else 36 / lens * w / h


def camera_for(shot, xs, heads, stage, w, h, toward, t):
    """(position, target, lens, roll) of the camera at one moment of a shot."""
    mid, across = stage
    out = Vector((-across.y, across.x, 0))
    if out.dot(toward) < 0:
        out = -out
    kind, who, side = shot["shot"], shot["subject"], shot["side"]
    u = (t - shot["from"]) / max(0.1, shot["to"] - shot["from"])
    centre = mid + across * (sum(xs) / len(xs))
    spread = max(xs) - min(xs)
    tall = sum(p.z for p in heads) / len(heads)
    low = min(p.z for p in heads)

    def back(lens, need_w, need_h):
        fw = frame_width(lens, w, h)
        return max(need_w / fw, need_h / (fw * h / w))

    def swing(deg):
        return rot("Z", deg) @ out

    if kind == "talk":
        head = heads[who]
        facing = across * (1 if xs[who] <= min(xs) and len(xs) > 1 else -1) if len(xs) > 1 else out
        d = (out + facing * 0.75).normalized()
        dist = back(50, 0.75, 0.95) * (1 - 0.06 * u)
        return head + d * dist + Vector((0, 0, 0.02)), head + Vector((0, 0, -0.06)), 50, 0
    if kind == "low":
        d = swing(side * (28 - 8 * u))
        dist = back(28, spread + 1.5, 2.5)
        return centre + d * dist + Vector((0, 0, 0.45)), centre + Vector((0, 0, 1.12)), 28, side * 6
    if kind == "over":
        s = 1 if xs[who] <= min(xs) else -1
        d = (across * -s * 0.9 + out * 0.65).normalized()
        dist = spread / 2 + back(35, 1.5, 1.75)
        return centre + d * dist + Vector((0, 0, 1.55)), centre + across * s * 0.15 + Vector((0, 0, 1.2)), 35, 0
    if kind == "close":
        d = swing(side * 22)
        dist = back(40, spread + 0.75, 1.15) * (1 - 0.1 * u)
        return centre + d * dist + Vector((0, 0, 1.25)), centre + Vector((0, 0, max(1.0, low * 0.5 + tall * 0.5 - 0.15))), 40, -side * 8
    if kind == "winner":
        head = heads[who]
        dist = back(35, 1.4, 2.0) * (1 - 0.08 * u)
        front = across * (1 if xs[who] <= min(xs) else -1)
        return mid + across * xs[who] + (out + front * 0.7).normalized() * dist + Vector((0, 0, 0.5)), Vector((head.x, head.y, head.z - 0.5)), 35, 0
    lens, room = (32, 2.2) if kind == "wide" else (35, 1.35)
    d = swing(side * (10 - 12 * u))
    dist = back(lens, spread + room, 2.15)
    return centre + d * dist + Vector((0, 0, 1.3)), centre + Vector((0, 0, 0.98)), lens, 0


def choose_engine(scene, wanted, quality):
    samples = {"draft": 10, "standard": 32, "high": 96, "maximum": 200}.get(quality, 32)
    if wanted != "cycles":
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
    scene.cycles.max_bounces = 4
    scene.render.use_persistent_data = True
    return "CYCLES"


def make_film(cfg, out, report):
    style = cfg.get("style") if cfg.get("style") in F.STYLES else "anime"
    SB.reset()
    preset = L.ALIASES.get(cfg.get("location", "street"), cfg.get("location", "street"))
    if preset not in L.LOCATIONS:
        raise ValueError(f"Unknown location '{preset}'. Available: {', '.join(L.LOCATIONS)}")
    tod = cfg.get("timeOfDay", "day") if cfg.get("timeOfDay") in SB.SUN else "day"
    seed = int(cfg.get("seed", 7))
    loc = L.LOCATIONS[preset](S.Kit(random.Random(seed)), tod == "night")
    scene = bpy.context.scene
    fps = int(cfg.get("fps", 24))
    scene.render.fps = fps
    w, h = int(cfg.get("width", 1920)), int(cfg.get("height", 1080))
    scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = w, h, 100

    chars = cfg.get("characters") or []
    if not chars:
        raise ValueError("No characters given.")
    names = [c["name"] for c in chars]
    fight = cfg.get("fight") or None
    if fight and len(chars) != 2:
        raise ValueError(f"A fight needs exactly two characters, got {len(chars)}.")

    # ---- what happens when
    entrance = cfg.get("entrance", "walk")
    intro = float(cfg.get("intro", 2.5))
    lines = [{"who": names.index(l["speaker"]) if l["speaker"] in names else 0, "text": l["text"],
              "start": intro + l["start"], "end": intro + l["end"]} for l in cfg.get("lines") or []]
    talk_end = max([l["end"] for l in lines], default=intro)
    fight_start, moves = None, {"events": [], "end": talk_end + float(cfg.get("outro", 1.5))}
    if fight:
        fight_start = talk_end + (0.5 if lines else 0.0)
        moves = F.choreograph(float(fight.get("seconds", 9)), style, seed, int(fight.get("winner", 0)), fight_start)
    total = moves["end"] + (float(cfg.get("outro", 1.5)) if fight else 0)
    frames = max(1, int(round(total * fps)))
    scene.frame_start, scene.frame_end = 1, frames

    # ---- where
    bounds = SB.room_bounds() if loc.interior else None
    cam_pos = Vector(loc.camera.get("pos", (0, -8, 1.7)))
    n = len(chars)
    marks = [-F.GAP / 2, F.GAP / 2] if n == 2 else [(i - (n - 1) / 2) * 0.95 for i in range(n)]
    travel = 0.0 if entrance == "none" else min(intro - 0.3, 2.2) * (1.25 if entrance == "walk" else 3.0)
    half = 2.7 if fight else 1.4
    mid, across, blocked = find_stage(loc, cam_pos, half, bounds)
    if blocked:
        report["warnings"].append(f"{preset} is crowded: furniture may be in the way. A street or park gives characters more room to move.")
    toward = Vector((cam_pos.x - mid.x, cam_pos.y - mid.y, 0))
    actors = [Actor(c) for c in chars]
    line_facing = SB.facing_towards((0, 0), (across.x, across.y))
    to_cam = SB.facing_towards((0, 0), (toward.x, toward.y))

    def rest_facing(i):
        if n == 2:  # toward each other
            return line_facing + (0 if i == 0 else 180)
        if n == 1:
            return to_cam
        back = line_facing + (0 if marks[i] <= 0 else 180)
        return back + max(-70, min(70, (to_cam - back + 180) % 360 - 180))

    def acting(i, t):
        """(pose, x, air, facing) of character i at time t."""
        if fight and t >= fight_start:
            p, x, air = F.sample(moves["tracks"][i], t)
            return p, x, air, rest_facing(i)
        speaking = any(l["who"] == i and l["start"] <= t < l["end"] for l in lines)
        standing = F.talk(t, i * 1.7) if speaking else F.idle(t, i * 1.7)
        arrive = intro - 0.3
        if fight and fight_start - t < 0.45:
            return F.blend(standing, F.GUARD, F.ease("smooth", 1 - (fight_start - t) / 0.45)), marks[i], 0.0, rest_facing(i)
        if travel <= 0 or t >= arrive:
            return standing, marks[i], 0.0, rest_facing(i)
        run = entrance == "run"
        speed = travel / min(arrive, 2.2)
        left = (arrive - t) * speed
        side = -1 if marks[i] < 0 or (marks[i] == 0) else 1
        p = F.walk(left / (F.stride(run) * actors[i].leg) * -1 + i * 0.3, run)
        settle = F.ease("smooth", min(1.0, (arrive - t) / 0.35))
        way = line_facing + (0 if side < 0 else 180)
        turn = (rest_facing(i) - way + 180) % 360 - 180
        return F.blend(standing, p, settle), marks[i] + side * left, 0.0, way + turn * (1 - settle)

    # ---- pose every character; anime holds poses on twos, blows are always drawn on ones
    pose_every = max(1, round(fps / F.TIMING[style]["pose_fps"]))
    busy = [(int((e["from"]) * fps), int(e["until"] * fps) + 3) for e in moves["events"]]
    tracks = []
    stage = (mid, across)
    limbs_at = {}
    impact_frames = {int(round(e["t"] * fps)) + 1: k for k, e in enumerate(moves["events"])}
    for f in range(1, frames + 1):
        t = (f - 1) / fps
        now = [acting(i, t) for i in range(n)]
        tracks.append(now)
        held = pose_every > 1 and (f - 1) % pose_every and not any(a <= f <= b for a, b in busy)
        if held:
            continue
        world = []
        for a, (p, x, air, facing) in zip(actors, now):
            ground = mid + across * x + Vector((0, 0, air))
            world.append((ground, rot("Z", facing), a.solve(p)))
        for i, (a, (p, x, air, facing)) in enumerate(zip(actors, now)):
            ground, spin, _ = world[i]
            others = {}
            if fight and n == 2:
                og, ospin, oj = world[1 - i]
                others = {k: spin.inverted() @ (og + ospin @ oj[k] - ground) for k in ("head", "body")}
            mouth = 0.0
            if any(l["who"] == i and l["start"] <= t < l["end"] for l in lines):
                mouth = A.mouth_open(t, i)
            fist = 1.0 if fight and t >= fight_start - 0.3 else (0.75 if entrance == "run" and t < intro else 0.25)
            solved = a.solve(p, others, mouth, fist)
            a.key(f, solved, ground, facing)
            if f in impact_frames:
                limbs_at[(impact_frames[f], i)] = [ground + spin @ q for q in solved["limbs"]]
    for a in actors:
        set_interpolation(a.rig, "CONSTANT" if pose_every > 1 else "LINEAR")

    # ---- light, look
    engine = choose_engine(scene, cfg.get("engine", "auto"), cfg.get("quality", "standard"))
    elev, strength, colour = SB.SUN[tod]
    out_dir = Vector((-across.y, across.x, 0)) * (1 if Vector((-across.y, across.x, 0)).dot(toward) > 0 else -1)
    key_dir = (out_dir * 0.75 + across * 0.55 + UP * 0.75).normalized()  # from the camera's side, so faces are lit
    sun = bpy.data.objects.new("BT_Sun", bpy.data.lights.new("BT_Sun", "SUN"))
    scene.collection.objects.link(sun)
    sun.data.energy = {"day": strength, "dusk": 2.4, "night": 0.5}[tod]
    sun.data.color = colour if tod != "night" else (0.55, 0.66, 1.0)
    sun.data.angle = math.radians(1.5)
    sun.rotation_euler = key_dir.to_track_quat("Z", "Y").to_euler()
    SB.sky(tod, loc.interior)
    if not loc.interior and tod == "day":
        scene.view_settings.exposure = -1.9
    if tod == "night" or loc.interior:  # a soft lamp on the characters' side
        lamp = bpy.data.objects.new("BT_FilmKey", bpy.data.lights.new("BT_FilmKey", "AREA"))
        lamp.data.energy, lamp.data.size = (170 if tod == "night" else 120), 2.5
        lamp.data.color = (0.8, 0.87, 1.0) if tod == "night" else (1.0, 0.95, 0.88)
        scene.collection.objects.link(lamp)
        lamp.visible_camera = lamp.visible_glossy = False
        lamp.location = mid + out_dir * 3 + across * 1.6 + UP * 2.6
        lamp.rotation_euler = (lamp.location - mid - UP).to_track_quat("Z", "Y").to_euler()
    apply_look(style, actors, key_dir)
    if style == "anime":
        scene.view_settings.view_transform = "Standard"  # flat colours stay the colours that were chosen
        scene.view_settings.exposure = 0.0
        if not loc.interior and tod == "day":  # Standard clips sooner than AgX: dim the set, not the cel colours
            sun.data.energy *= 0.32
            bg = scene.world.node_tree.nodes.get("Background")
            if bg:
                bg.inputs["Strength"].default_value *= 0.3
    else:
        for name in ("AgX - Medium High Contrast", "AgX - Punchy"):
            try:
                scene.view_settings.look = name
                break
            except TypeError:
                continue
    if style == "realistic":
        scene.render.use_motion_blur = True
        scene.render.motion_blur_shutter = 0.5

    # ---- camera
    cam = bpy.data.objects.new("BT_FilmCam", bpy.data.cameras.new("BT_FilmCam"))
    scene.collection.objects.link(cam)
    scene.camera = cam
    cast = {o.name for a in actors for o in a.objs} | {a.rig.name for a in actors}
    shots = F.plan_shots(total, fight_start, moves["events"], lines, style, seed)
    lens_at = {}
    where, hidden = {}, {}

    def heads_at(k):
        res = []
        for a, (p, x, air, facing) in zip(actors, tracks[k]):
            res.append(mid + across * x + Vector((0, 0, air)) + rot("Z", facing) @ a.solve(p)["head"])
        return res

    head_track = [heads_at(k) for k in range(frames)]
    for sh in shots:
        f0, f1 = int(round(sh["from"] * fps)) + 1, min(frames, int(round(sh["to"] * fps)))
        span = list(range(f0, f1 + 1))
        if not span:
            continue
        # follow the action smoothly: average what the actors do over a short window
        reach = max(1, round(fps * 0.35))
        fixed, seen = None, []
        for f in span:
            window = range(max(f0, f - reach), min(f1, f + reach) + 1)
            xs = [sum(tracks[k - 1][i][1] for k in window) / len(window) for i in range(n)]
            hd = [sum((head_track[k - 1][i] for k in window), Vector()) / len(window) for i in range(n)]
            pos, target, lens, roll = camera_for(sh, xs, hd, stage, w, h, toward, (f - 1) / fps)
            if fixed is None:  # clear the view once per shot, then keep that offset
                scene.frame_set(f)
                clear = pos
                if bounds:  # stay in the room (the front wall is open)
                    clear = Vector((min(max(pos.x, bounds[0]), bounds[1]), min(max(pos.y, bounds[2] - 2.5), bounds[3]), pos.z))
                clear = SB.unblock_camera(scene, target, clear, lambda o: o.name in cast, hd)
                fixed = clear - pos
            pos = pos + fixed
            sx, sy = F.shake(moves["events"], (f - 1) / fps, style)
            q = (target - pos).to_track_quat("-Z", "Y") @ Quaternion((0, 0, 1), math.radians(roll if style == "anime" else roll * 0.3))
            cam.rotation_mode = "QUATERNION"
            cam.location = pos + q @ Vector((sx, sy, 0))
            cam.rotation_quaternion = q
            cam.data.lens = lens
            cam.keyframe_insert("location", frame=f)
            cam.keyframe_insert("rotation_quaternion", frame=f)
            cam.data.keyframe_insert("lens", frame=f)
            lens_at[str(f)] = lens
            where[f] = cam.location.copy()
            if (f - f0) % max(1, round(fps / 4)) == 0:
                seen.append((f, where[f], [q + UP * dz for q in hd for dz in (0.05, -0.4, -0.9)]))
        clear_shot(scene, f0, f1, seen, lambda o: o.name in cast, hidden)
    for name, spans in hidden.items():
        o = bpy.data.objects[name]
        for f in sorted({1} | {f for a, b in spans for f in (a, b + 1)}):
            o.hide_render = any(a <= f <= b for a, b in spans)
            o.keyframe_insert("hide_render", frame=f)
        set_interpolation(o, "CONSTANT")
    set_interpolation(cam, "CONSTANT")  # a key on every frame; cuts must not blend
    set_interpolation(cam.data, "CONSTANT")
    cam["lens_at"] = lens_at
    if style == "realistic":  # constant keys have no in-between for blur: use straight lines inside each shot
        set_interpolation(cam, "LINEAR")
        cuts = {int(round(s["to"] * fps)) for s in shots}
        for fc in f_curves(cam):
            for kp in fc.keyframe_points:
                if int(kp.co[0]) in cuts:
                    kp.interpolation = "CONSTANT"

    # ---- effects
    misses = []
    if fight:
        places = []
        for k, e in enumerate(moves["events"]):
            hit = limbs_at.get((k, e["by"]))
            goal = head_track[min(frames, int(round(e["t"] * fps)) + 1) - 1][e["on"]]
            places.append(hit[e["limb"]] if hit else None)
            if hit and e["kind"] == "hit":
                height = F.ATTACKS[e["move"]][1]
                if height == 1.0:
                    misses.append((hit[e["limb"]] - goal).length)
        report["contact"] = [round(m, 3) for m in misses]
        if style != "realistic":
            impact(moves["events"], places, lambda f: where.get(f, cam.location), fps, style, seed)
        if style == "anime":
            speed_lines(cam, scene, [(int(e["t"] * fps) - 1, int(e["until"] * fps) + 2) for e in moves["events"]
                                     if e["kind"] == "hit" and (e["last"] or e["power"] >= 1.0)], fps, seed)
    sfx = out / "sfx.wav"
    try:
        made = F.sound(moves["events"], frames / fps, style, sfx, seed)
    except ImportError:
        made = False
        report["warnings"].append("No sound effects: this Blender has no numpy.")

    # ---- render
    frames_dir = out / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.filepath = str(frames_dir / "frame_")
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "film.blend"), copy=True)
    only = cfg.get("only")  # a few frames, for checking
    if cfg.get("render", True):
        if only:
            for f in only:
                scene.frame_set(min(frames, int(f)))
                scene.render.filepath = str(frames_dir / f"frame_{min(frames, int(f)):04d}.png")
                bpy.ops.render.render(write_still=True)
        else:
            bpy.ops.render.render(animation=True)
    report.update({"status": "succeeded", "style": style, "engine": engine, "blender": bpy.app.version_string, "fps": fps,
                   "frames": frames, "duration": frames / fps, "audioOffset": intro, "framesDir": str(frames_dir),
                   "sfx": str(sfx) if made else None, "blend": str(out / "film.blend"), "location": preset, "shots": shots,
                   "events": moves["events"]})


def main():
    args = sys.argv[sys.argv.index("--") + 1:]
    cfg = json.loads(Path(args[0]).read_text(encoding="utf8"))
    out = Path(args[1])
    out.mkdir(parents=True, exist_ok=True)
    report = {"status": "running", "errors": [], "warnings": []}
    try:
        make_film(cfg, out, report)
    except Exception as exc:
        report["status"] = "failed"
        report["errors"].append(f"{type(exc).__name__}: {exc}")
        report["traceback"] = traceback.format_exc()[-3000:]
    (out / "film-report.json").write_text(json.dumps(report, indent=2), encoding="utf8")
    print("FILM_STATUS=" + report["status"])


if __name__ == "__main__":
    main()
