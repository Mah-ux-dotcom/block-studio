"""BlockTales MPFB2 character build (runs inside Blender).

Stages, in order (rig is applied BEFORE mesh assets so assets get rigged):
  load_mpfb -> create_human -> macros -> height_fit -> detail_targets -> rig -> comic_face ->
  body_assets (eyes/brows/lashes/teeth/tongue) -> hair -> facial_hair -> clothing ->
  skin -> pose -> subdivision -> lighting -> renders -> exports

Every stage is wrapped: a failure is recorded with its error and the remaining
stages continue where that makes sense. Missing assets are listed, never hidden.

MPFB2 API used (checked against the MPFB2 source and its script_samples):
  HumanService.create_human / add_builtin_rig / add_mhclo_asset / set_character_skin
  HumanObjectProperties.set_value, TargetService.reapply_macro_details / load_target
  AssetService.list_mhclo_assets / find_asset_absolute_path, LocationService.get_mpfb_data
"""
from __future__ import annotations

import importlib
import math
import os
import time
import traceback
from pathlib import Path

import bpy  # type: ignore  (import before bmesh: the bpy module provides it)
import bmesh  # type: ignore
from mathutils import Vector  # type: ignore

import build_logic as BL


class Stage:
    def __init__(self, report, name):
        self.report, self.name = report, name
        self.entry = {"name": name, "status": "running", "details": {}, "missing": []}

    def __enter__(self):
        self.t0 = time.time()
        self.report["stages"].append(self.entry)
        return self.entry

    def __exit__(self, exc_type, exc, tb):
        self.entry["seconds"] = round(time.time() - self.t0, 2)
        if exc is not None:
            self.entry["status"] = "failed"
            self.entry["error"] = f"{exc_type.__name__}: {exc}"
            self.entry["traceback"] = traceback.format_exc()[-3000:]
            return True  # swallow: caller checks status
        if self.entry["status"] == "running":
            self.entry["status"] = "partial" if self.entry["missing"] else "succeeded"
        return False


# ---------------------------------------------------------------- MPFB access
class MPFB:
    def __init__(self):
        import addon_utils  # type: ignore
        names = [m.__name__ for m in addon_utils.modules()]
        candidates = [n for n in names if n == "mpfb" or n.endswith(".mpfb")]
        if not candidates:
            raise RuntimeError("MPFB2 extension is not installed in this Blender (no module named *.mpfb).")
        self.package = candidates[0]
        if not addon_utils.check(self.package)[1]:
            addon_utils.enable(self.package, default_set=True)
        imp = lambda mod, key: getattr(importlib.import_module(self.package + mod), key)
        self.HumanService = imp(".services.humanservice", "HumanService")
        self.TargetService = imp(".services.targetservice", "TargetService")
        self.AssetService = imp(".services.assetservice", "AssetService")
        self.LocationService = imp(".services.locationservice", "LocationService")
        self.HOP = imp(".entities.objectproperties", "HumanObjectProperties")

    def list_assets(self, subdir):
        try:
            return sorted({Path(p).stem: str(p) for p in self.AssetService.list_mhclo_assets(subdir)}.items())
        except Exception:
            return []

    def asset_roots(self, subdir):
        try:
            return list(self.AssetService.get_asset_roots(subdir))
        except Exception:
            return []


# ---------------------------------------------------------------- helpers
def clear_scene():
    if bpy.context.object and bpy.context.object.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for coll in (bpy.data.meshes, bpy.data.armatures, bpy.data.materials, bpy.data.cameras, bpy.data.lights):
        for block in list(coll):
            if block.users == 0:
                coll.remove(block)


def body_bounds(obj):
    """World-space bounds of the evaluated mesh (mask modifiers hide MPFB helper geometry)."""
    bpy.context.view_layer.update()
    deps = bpy.context.evaluated_depsgraph_get()
    ev = obj.evaluated_get(deps)
    mesh = ev.to_mesh()
    try:
        mw = obj.matrix_world
        pts = [mw @ v.co for v in mesh.vertices]
    finally:
        ev.to_mesh_clear()
    if not pts:
        return Vector((0, 0, 0)), Vector((0, 0, 0))
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return lo, hi


def body_height(obj):
    lo, hi = body_bounds(obj)
    return hi.z - lo.z


def find_principled(mat):
    if not mat or not mat.use_nodes:
        return []
    return [n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"]


def tint_material(mat, srgb):
    """Set base colour; if it is driven by a texture, multiply the texture by the colour."""
    done = 0
    rgba = BL.linear_rgba(srgb)
    for node in find_principled(mat):
        sock = node.inputs.get("Base Color")
        if sock is None:
            continue
        if sock.is_linked:
            tree = mat.node_tree
            link = sock.links[0]
            mix = tree.nodes.new("ShaderNodeMix")
            mix.data_type = "RGBA"
            mix.blend_type = "MULTIPLY"
            mix.inputs["Factor"].default_value = 1.0
            tree.links.new(link.from_socket, mix.inputs[6])
            mix.inputs[7].default_value = rgba
            tree.links.remove(link)
            tree.links.new(mix.outputs[2], sock)
        else:
            sock.default_value = rgba
        done += 1
    return done


def tint_object(obj, srgb):
    n = 0
    for slot in obj.material_slots:
        if slot.material:
            n += tint_material(slot.material, srgb)
    return n


def procedural_skin(name, srgb):
    """Principled skin: tone, subsurface, pore bump and subtle colour variation."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    tone = BL.linear_rgba(srgb)
    bsdf.inputs["Roughness"].default_value = 0.45
    for key, value in (("Subsurface Weight", 0.12), ("Subsurface Scale", 0.01)):
        if key in bsdf.inputs:
            bsdf.inputs[key].default_value = value
    if "Subsurface Radius" in bsdf.inputs:
        bsdf.inputs["Subsurface Radius"].default_value = (1.0, 0.35, 0.2)
    coord = nt.nodes.new("ShaderNodeTexCoord")
    var = nt.nodes.new("ShaderNodeTexNoise")
    var.inputs["Scale"].default_value = 6.0
    ramp = nt.nodes.new("ShaderNodeMix")
    ramp.data_type = "RGBA"
    ramp.inputs["Factor"].default_value = 0.12
    ramp.inputs[6].default_value = tone
    ramp.inputs[7].default_value = (tone[0] * 1.1, tone[1] * 0.85, tone[2] * 0.85, 1)
    nt.links.new(coord.outputs["Object"], var.inputs["Vector"])
    nt.links.new(var.outputs["Fac"], ramp.inputs["Factor"])
    nt.links.new(ramp.outputs[2], bsdf.inputs["Base Color"])
    pores = nt.nodes.new("ShaderNodeTexNoise")
    pores.inputs["Scale"].default_value = 900.0
    pores.inputs["Detail"].default_value = 4.0
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.08
    bump.inputs["Distance"].default_value = 0.0005
    nt.links.new(coord.outputs["Object"], pores.inputs["Vector"])
    nt.links.new(pores.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def aim_bone(rig, bone_name, world_direction):
    """Rotate a pose bone so it points along a world direction.

    Works from whatever rest pose the rig has (MPFB's basemesh rests in an A-pose),
    so poses are described as target directions, not hard-coded axis angles.
    Returns the angle turned in degrees, or None if the bone is missing.
    """
    from mathutils import Matrix  # type: ignore
    pb = rig.pose.bones.get(bone_name)
    if pb is None:
        return None
    bpy.context.view_layer.update()
    to_arm = rig.matrix_world.inverted().to_3x3()
    want = (to_arm @ Vector(world_direction)).normalized()
    current = (pb.tail - pb.head).normalized()
    rot = current.rotation_difference(want)
    head = pb.head.copy()
    pb.matrix = Matrix.Translation(head) @ rot.to_matrix().to_4x4() @ Matrix.Translation(-head) @ pb.matrix
    bpy.context.view_layer.update()
    return round(math.degrees(rot.angle), 1)


def _turn_local(rig, pb, axis, degrees):
    """Rotate a pose bone about one of its own axes ('X' bend, 'Y' twist) around its head."""
    from mathutils import Matrix  # type: ignore
    bpy.context.view_layer.update()  # pb.matrix is stale right after an assignment until the pose updates
    pb.matrix = pb.matrix @ Matrix.Rotation(math.radians(degrees), 4, axis)
    bpy.context.view_layer.update()


def _dir(rig, pb):
    return (rig.matrix_world @ pb.tail - rig.matrix_world @ pb.head).normalized()


def close_fingers(rig, side, keep=0.3):
    """Bring the fingers together: a rest pose spreads them like a star, which reads as a claw once curled.
    Each finger's base turns about its own spread axis (Z) toward the middle finger until only `keep` of
    its spread is left. The direction is measured, so any rig orientation works."""
    mid = rig.pose.bones.get(f"finger3-1.{side}")
    if mid is None:
        return {}
    out = {}
    for f in (2, 4, 5):
        pb = rig.pose.bones.get(f"finger{f}-1.{side}")
        if pb is None:
            continue
        spread = math.degrees(_dir(rig, pb).angle(_dir(rig, mid)))
        if spread < 2:
            continue
        _turn_local(rig, pb, "Z", 3)
        sign = -1 if math.degrees(_dir(rig, pb).angle(_dir(rig, mid))) > spread else 1
        _turn_local(rig, pb, "Z", -3)
        turn = sign * min(spread * (1 - keep), 20)
        _turn_local(rig, pb, "Z", turn)
        out[f] = round(turn, 1)
    return out


def tuck_thumb(rig, side, share=0.65, limit=40):
    """Rest the thumb along the side of the index finger instead of hooking out from the palm: a small
    search over the thumb's first two joints (bend X, spread Z) for the turn that brings its tip nearest
    the index finger's middle knuckle, applied part way (`share`) so the hand stays loose rather than
    pinching. Returns the turns and the tip's distance to that knuckle before and after, in hand widths."""
    tip = rig.pose.bones.get(f"finger1-3.{side}")
    knuckle = rig.pose.bones.get(f"finger2-2.{side}")
    index, pinky = rig.pose.bones.get(f"finger2-1.{side}"), rig.pose.bones.get(f"finger5-1.{side}")
    joints = [pb for pb in (rig.pose.bones.get(f"finger1-{j}.{side}") for j in (1, 2)) if pb is not None]
    if not (tip and knuckle and joints and index and pinky):
        return None
    w = rig.matrix_world
    width = max(((w @ pinky.head) - (w @ index.head)).length, 1e-4)

    def gap():
        return ((w @ tip.tail) - (w @ knuckle.head)).length / width

    before = gap()
    turns = []
    for pb in joints:  # base joint first, then the next with the base already placed
        start = pb.matrix.copy()
        best = (gap(), 0, 0)
        for x in range(-limit, limit + 1, 5):
            for z in range(-limit, limit + 1, 5):
                pb.matrix = start
                _turn_local(rig, pb, "X", x)
                _turn_local(rig, pb, "Z", z)
                best = min(best, (gap(), x, z))
        pb.matrix = start
        _turn_local(rig, pb, "X", best[1] * share)
        _turn_local(rig, pb, "Z", best[2] * share)
        turns.append((round(best[1] * share, 1), round(best[2] * share, 1)))
    return {"turns": turns, "gap_before": round(before, 2), "gap_after": round(gap(), 2)}


def relax_hands(rig, side):
    """A natural, relaxed hand for any MPFB/MakeHuman rig: the palm turned toward the body (thumb forward,
    knuckles front to back), fingers gently curled, more toward the little finger. The rest pose has flat,
    spread hands with palms forward, which the AI redraw turns into stiff, splayed hands. Directions are
    measured on the rig, not assumed. Returns what was done, or None if the hand bones are missing."""
    wrist = rig.pose.bones.get(f"wrist.{side}")
    index, pinky = rig.pose.bones.get(f"finger2-1.{side}"), rig.pose.bones.get(f"finger5-1.{side}")
    if not (wrist and index and pinky):
        return None
    to_world = rig.matrix_world
    back = Vector((0, 1, 0))  # the character faces -Y: the knuckle line index -> little finger points back

    def misaim():
        k = to_world @ pinky.head - to_world @ index.head
        axis = (to_world @ wrist.tail - to_world @ wrist.head).normalized()
        k = (k - axis * k.dot(axis)).normalized()
        b = (back - axis * back.dot(axis)).normalized()
        return k.angle(b)

    base = wrist.matrix.copy()
    best = (misaim(), 0)
    for deg in range(-40, 41, 5):  # the arms' pose already holds the palm near the body: only correct it
        wrist.matrix = base
        _turn_local(rig, wrist, "Y", deg)
        best = min(best, (misaim(), deg))
    wrist.matrix = base
    twist = best[1] * 0.5  # half way: the arm pose is close already, a full turn reads as stiff
    _turn_local(rig, wrist, "Y", twist)
    # curl: the sign that brings the index fingertip toward the body's centre line (palm side, palm inward)
    tip = rig.pose.bones.get(f"finger2-3.{side}")
    centre_x = (to_world @ rig.pose.bones[0].head).x
    def inward():
        return abs((to_world @ tip.tail).x - centre_x)
    before = inward()
    _turn_local(rig, index, "X", 15)
    sign = 1 if inward() < before else -1
    _turn_local(rig, index, "X", -15)
    closed = close_fingers(rig, side)
    curled = 0
    for f in (2, 3, 4, 5):  # an even rest curl that deepens a little toward the little finger
        for j, a in ((1, 8), (2, 20), (3, 12)):
            pb = rig.pose.bones.get(f"finger{f}-{j}.{side}")
            if pb is not None:
                _turn_local(rig, pb, "X", sign * (a + (f - 2) * 4))
                curled += 1
    thumb = tuck_thumb(rig, side)
    return {"twist_degrees": round(twist, 1), "curl_sign": sign, "joints_curled": curled,
            "spread_closed": closed, "thumb": thumb}


# Target world directions per bone, applied parent -> child. Character faces -Y,
# its left side is +X. These are BlockTales' own poses, not MPFB pose files.
POSES = {
    "relaxed": [("upperarm01.L", (0.28, 0.04, -1)), ("upperarm01.R", (-0.28, 0.04, -1)),
                ("lowerarm01.L", (0.12, -0.12, -1)), ("lowerarm01.R", (-0.12, -0.12, -1))],
    "walking": [("upperarm01.L", (0.22, 0.32, -1)), ("upperarm01.R", (-0.22, -0.32, -1)),
                ("lowerarm01.L", (0.12, 0.05, -1)), ("lowerarm01.R", (-0.12, -0.55, -1)),
                ("upperleg01.L", (0.04, -0.42, -1)), ("upperleg01.R", (-0.04, 0.32, -1)),
                ("lowerleg01.L", (0.03, -0.12, -1)), ("lowerleg01.R", (-0.03, 0.75, -1))],
    "a_pose": [],
}


def set_quality(scene, quality):
    q = BL.QUALITY.get(quality, BL.QUALITY["standard"])
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = q["samples"]
    scene.cycles.use_denoising = True
    scene.render.resolution_x, scene.render.resolution_y = q["resolution"]
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = False
    scene.render.image_settings.file_format = "PNG"
    return q


def add_light(name, kind, location, energy, size=2.0, color=(1, 1, 1)):
    data = bpy.data.lights.new(name, kind)
    data.energy = energy
    data.color = color
    if kind == "AREA":
        data.size = size
    obj = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = location
    direction = Vector((0, 0, 1.0)) - Vector(location)
    obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    return obj


def make_camera(name, target, distance, yaw_deg, height, lens=50):
    cam = bpy.data.objects.new(name, bpy.data.cameras.new(name))
    bpy.context.scene.collection.objects.link(cam)
    cam.data.lens = lens
    yaw = math.radians(yaw_deg)
    cam.location = (target.x + distance * math.sin(yaw), target.y - distance * math.cos(yaw), height)
    cam.rotation_euler = (target - Vector(cam.location)).to_track_quat("-Z", "Y").to_euler()
    return cam


def flat_material(name, srgb):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = find_principled(mat)[0]
    bsdf.inputs["Base Color"].default_value = BL.linear_rgba(srgb)
    bsdf.inputs["Roughness"].default_value = 0.8
    return mat


def wireframe_material():
    mat = bpy.data.materials.new("BT_Wireframe")
    mat.use_nodes = True
    nt = mat.node_tree
    out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
    for n in list(nt.nodes):
        if n.name != out.name:
            nt.nodes.remove(n)
    wire = nt.nodes.new("ShaderNodeWireframe")
    wire.use_pixel_size = True
    wire.inputs["Size"].default_value = 1.0
    base = nt.nodes.new("ShaderNodeBsdfDiffuse")
    base.inputs["Color"].default_value = (0.8, 0.8, 0.8, 1)
    line = nt.nodes.new("ShaderNodeEmission")
    line.inputs["Color"].default_value = (0.02, 0.05, 0.12, 1)
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(wire.outputs["Fac"], mix.inputs["Fac"])
    nt.links.new(base.outputs["BSDF"], mix.inputs[1])
    nt.links.new(line.outputs["Emission"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    return mat


def character_objects(root):
    out = [root]
    for child in root.children_recursive:
        out.append(child)
    return out


def procedural_eyes(basemesh, rig, iris_srgb):
    """Eyeballs (sclera, iris, pupil) in MPFB's eye helper positions, parented to the head bone."""
    mask = [m for m in basemesh.modifiers if m.type == "MASK"]
    for m in mask:
        m.show_viewport = False
    bpy.context.view_layer.update()
    depsgraph = bpy.context.evaluated_depsgraph_get()
    ev = basemesh.evaluated_get(depsgraph)
    me = ev.to_mesh()
    made = []
    try:
        for side in ("l", "r"):
            vg = basemesh.vertex_groups.get(f"helper-{side}-eye")
            if vg is None:
                continue
            idx = [v.index for v in basemesh.data.vertices if any(g.group == vg.index and g.weight > 0.5 for g in v.groups)]
            if not idx or len(me.vertices) != len(basemesh.data.vertices):
                continue
            pts = [ev.matrix_world @ me.vertices[i].co for i in idx]
            centre = sum(pts, Vector()) / len(pts)
            radius = max((p - centre).length for p in pts) * 0.9
            mesh = bpy.data.meshes.new(f"BT_Eye_{side}")
            bm = bmesh.new()
            bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=16, radius=radius)
            bm.to_mesh(mesh)
            bm.free()
            for poly in mesh.polygons:
                poly.use_smooth = True
            mesh.materials.append(eye_material(radius, iris_srgb))
            obj = bpy.data.objects.new(f"BT_Eye_{side}", mesh)
            for coll in basemesh.users_collection:
                coll.objects.link(obj)
            obj.location = centre
            head = rig.data.bones.get("head") if rig else None
            if head is not None:
                bpy.context.view_layer.update()
                world = obj.matrix_world.copy()
                obj.parent = rig
                obj.parent_type = "BONE"
                obj.parent_bone = "head"
                bpy.context.view_layer.update()
                obj.matrix_world = world
            made.append(obj.name)
    finally:
        ev.to_mesh_clear()
        for m in mask:
            m.show_viewport = True
    return made


def eye_material(radius, iris_srgb):
    """Sclera/iris/pupil from the distance to the eye's forward (-Y) axis, in object space."""
    mat = bpy.data.materials.new("BT_Eye")
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Roughness"].default_value = 0.05
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 1.0
    coord = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(coord.outputs["Object"], sep.inputs[0])
    comb = nt.nodes.new("ShaderNodeCombineXYZ")
    nt.links.new(sep.outputs["X"], comb.inputs["X"])
    nt.links.new(sep.outputs["Z"], comb.inputs["Z"])
    dist = nt.nodes.new("ShaderNodeVectorMath")
    dist.operation = "LENGTH"
    nt.links.new(comb.outputs[0], dist.inputs[0])
    front = nt.nodes.new("ShaderNodeMath")
    front.operation = "LESS_THAN"  # only the front half (y < 0) gets an iris
    front.inputs[1].default_value = 0.0
    nt.links.new(sep.outputs["Y"], front.inputs[0])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    els = ramp.color_ramp.elements
    els[0].position, els[0].color = 0.0, (0.01, 0.01, 0.01, 1)
    els[1].position, els[1].color = 0.62, (0.93, 0.92, 0.9, 1)
    iris = els.new(0.22)
    iris.color = BL.linear_rgba(iris_srgb)
    ring = els.new(0.58)
    ring.color = tuple(c * 0.4 for c in BL.linear_rgba(iris_srgb)[:3]) + (1,)
    ramp.color_ramp.interpolation = "CONSTANT"
    scale = nt.nodes.new("ShaderNodeMath")
    scale.operation = "DIVIDE"
    scale.inputs[1].default_value = radius
    nt.links.new(dist.outputs["Value"], scale.inputs[0])
    sel = nt.nodes.new("ShaderNodeMix")
    sel.data_type = "FLOAT"
    sel.inputs[2].default_value = 1.0  # back half: sclera
    nt.links.new(front.outputs[0], sel.inputs["Factor"])
    nt.links.new(scale.outputs[0], sel.inputs[3])
    nt.links.new(sel.outputs[0], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    return mat


# ------------------------------------------------ fallback clothes and hair
def fabric_material(name, srgb, kind="cloth"):
    """Principled fabric (weave bump) or hair (strand-like wave bump) material."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = BL.linear_rgba(srgb)
    bsdf.inputs["Roughness"].default_value = 0.85 if kind == "cloth" else 0.45
    if kind == "shoe":
        bsdf.inputs["Roughness"].default_value = 0.35
    coord = nt.nodes.new("ShaderNodeTexCoord")
    if kind == "hair":
        tex = nt.nodes.new("ShaderNodeTexWave")
        tex.wave_type = "BANDS"
        tex.bands_direction = "Z"
        tex.inputs["Scale"].default_value = 60.0
        tex.inputs["Distortion"].default_value = 6.0
        strength = 0.35
    else:
        tex = nt.nodes.new("ShaderNodeTexNoise")
        tex.inputs["Scale"].default_value = 400.0 if kind == "cloth" else 120.0
        strength = 0.15
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = strength
    bump.inputs["Distance"].default_value = 0.001
    nt.links.new(coord.outputs["Object"], tex.inputs["Vector"])
    nt.links.new(tex.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def extract_helper(basemesh, rig, group, name, region_of, thickness):
    """Copy the rigged basemesh, keep only one vertex group, and give each face a region.

    region_of(vertex_world_co, dominant_bone) returns a region name or None. A face keeps
    the majority region of its vertices; faces whose majority is None are removed (cutting
    whole faces keeps hems and necklines along the mesh's edge rings instead of zig-zags).
    The copy keeps the basemesh's parent, Armature modifier and bone weights, so it follows
    the rig and poses with the body. Returns (object, {region: face_count}) or (None, {}).
    """
    if group not in basemesh.vertex_groups:
        return None, {}
    obj = basemesh.copy()
    obj.data = basemesh.data.copy()
    obj.name = obj.data.name = name
    for coll in basemesh.users_collection:
        coll.objects.link(obj)
    if obj.data.shape_keys:
        with bpy.context.temp_override(object=obj, active_object=obj, selected_objects=[obj],
                                       selected_editable_objects=[obj]):
            bpy.ops.object.shape_key_remove(all=True, apply_mix=True)
    for mod in list(obj.modifiers):
        if mod.type != "ARMATURE":
            obj.modifiers.remove(mod)
    bones = set(rig.data.bones.keys()) if rig else set()
    gi = obj.vertex_groups[group].index
    bone_index = {vg.index: vg.name for vg in obj.vertex_groups if vg.name in bones}
    mw = obj.matrix_world
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    dl = bm.verts.layers.deform.active
    region = {}
    for v in bm.verts:
        d = v[dl]
        if gi not in d or d[gi] < 0.5:
            continue
        best = max(((bone_index[k], w) for k, w in d.items() if k in bone_index), key=lambda x: x[1], default=(None, 0))[0]
        region[v] = region_of(mw @ v.co, best)
    face_region = {}
    for f in bm.faces:
        if not all(v in region for v in f.verts):
            continue
        votes = {}
        for v in f.verts:
            votes[region[v]] = votes.get(region[v], 0) + 1
        top = max(votes.values())
        winners = sorted((k for k in votes if votes[k] == top), key=lambda k: (k is None, str(k)))
        if winners[0] is not None:
            face_region[f] = winners[0]
    names = sorted(set(face_region.values()))
    counts = {}
    for f, r in face_region.items():
        f.material_index = names.index(r)
        counts[r] = counts.get(r, 0) + 1
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f not in face_region], context="FACES")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    # Material slots must exist before the mesh is written back: clearing slots afterwards
    # resets every face's material index.
    obj.data.materials.clear()
    for _ in names:
        obj.data.materials.append(None)
    bm.to_mesh(obj.data)
    bm.free()
    if not obj.data.polygons:
        bpy.data.objects.remove(obj)
        return None, {}
    for poly in obj.data.polygons:
        poly.use_smooth = True
    disp = obj.modifiers.new("BT_Offset", "DISPLACE")
    disp.strength = thickness
    disp.mid_level = 0.0
    solid = obj.modifiers.new("BT_Thickness", "SOLIDIFY")
    solid.thickness = thickness
    solid.offset = 1.0
    obj["bt_regions"] = names
    return obj, counts


def set_region_materials(obj, materials):
    for i, region in enumerate(obj["bt_regions"]):
        obj.data.materials[i] = materials[region]


# ---------------------------------------------------------------- pipeline
def build(spec: dict, output_dir: str, options: dict | None = None) -> dict:
    options = options or {}
    quality = options.get("quality", "standard")
    rig_name = options.get("rig", "default")
    pose_name = options.get("pose", "relaxed")
    skin_mode = options.get("skin", "procedural")  # "procedural" or "mpfb"
    renders = options.get("renders", ["full_body", "three_quarter", "portrait", "clay", "wireframe"])
    exports = options.get("exports", ["blend", "glb", "fbx", "obj"])
    out = Path(output_dir)
    (out / "renders").mkdir(parents=True, exist_ok=True)
    (out / "exports").mkdir(parents=True, exist_ok=True)
    report = {"version": 2, "mode": "build", "character_id": spec.get("id"), "name": spec.get("name"),
              "blender_version": bpy.app.version_string, "options": {"quality": quality, "rig": rig_name,
              "pose": pose_name, "skin": skin_mode}, "stages": [], "outputs": {"renders": {}, "exports": {}}}

    def finish(status=None):
        statuses = [s["status"] for s in report["stages"]]
        report["status"] = status or ("failed" if "failed" in statuses else
                                      "partial" if "partial" in statuses else "succeeded")
        return report

    mp = basemesh = rig = None

    with Stage(report, "load_mpfb") as st:
        mp = MPFB()
        st["details"] = {"package": mp.package}
    if mp is None:
        return finish("failed")

    with Stage(report, "create_human") as st:
        clear_scene()
        basemesh = mp.HumanService.create_human()
        st["details"] = {"object": basemesh.name, "vertices": len(basemesh.data.vertices)}
    if basemesh is None:
        return finish("failed")

    with Stage(report, "macros") as st:
        african, asian, caucasian = BL.race_mix(spec.get("race"))
        macros = {"gender": BL.gender_to_macro(spec.get("gender")), "age": BL.age_years_to_macro(spec.get("age", 25)),
                  "muscle": BL.clamp01(spec.get("muscle", 0.5)), "weight": BL.clamp01(spec.get("weight", 0.5)),
                  "proportions": 0.5, "african": african, "asian": asian, "caucasian": caucasian}
        comic = BL.COMIC_MACROS.get("female" if spec.get("gender") == "female" else "male") \
            if spec.get("sculpt") in ("manhwa", "manga", "comic") else None
        if comic:  # idealised comic proportions: MPFB's "proportions" macro at 1 is its idealised body
            macros["muscle"] = max(macros["muscle"], comic["muscle"])
            macros["weight"] = min(macros["weight"], comic["weight"])
            macros["proportions"] = 1.0
            # drawn body types (TECH_GOALS.md goal 1): big is muscle, not fat; lean stays light
            import proportion_logic as PL
            kind = PL.body_type(spec)
            macros["weight"] = min(macros["weight"], BL.BODY_WEIGHT_CAP[kind])
            if kind == "big":
                macros["muscle"] = max(macros["muscle"], 0.95)
        for key, value in macros.items():
            mp.HOP.set_value(key, float(value), entity_reference=basemesh)
        mp.TargetService.reapply_macro_details(basemesh)
        st["details"] = {k: round(v, 3) for k, v in macros.items()}

    beyond = 1.0
    with Stage(report, "height_fit") as st:
        target = float(spec.get("height", 1.7))
        if spec.get("sculpt") in ("manhwa", "manga", "comic") and not spec.get("heightExact"):
            target *= BL.COMIC_MACROS["female" if spec.get("gender") == "female" else "male"]["height_scale"]
        lo, hi, value = 0.0, 1.0, 0.5
        measured = []
        for _ in range(9):  # bisection on MPFB's height macro
            value = (lo + hi) / 2
            mp.HOP.set_value("height", value, entity_reference=basemesh)
            mp.TargetService.reapply_macro_details(basemesh)
            h = body_height(basemesh)
            measured.append(round(h, 3))
            if h < target:
                lo = value
            else:
                hi = value
        final = body_height(basemesh)
        st["details"] = {"target_m": target, "achieved_m": round(final, 3), "height_macro": round(value, 4)}
        if final < target - 0.03:
            # taller than MPFB's slider reaches (a 7 ft giant): the whole figure is scaled up at the end
            beyond = target / max(final, 0.5)
            st["details"]["scaled_up"] = round(beyond, 3)
        elif abs(final - target) > 0.03:
            st["missing"].append(f"Height {target} m is outside what MPFB's height slider reaches for this body; got {final:.2f} m.")

    # an imported body (any humanoid model) as the clay: MPFB's build is matched to it, then the body is
    # shaped onto it after rigging (see base_fit_logic)
    imported = None
    base = spec.get("base")
    if isinstance(base, str):
        base = {"file": base}
    if base and base.get("file"):
        with Stage(report, "base_model") as st:
            import base_fit
            imported = base_fit.ImportedBody(base["file"], turn=base.get("turn"))
            m, w, err = base_fit.fit_macros(mp, basemesh, imported, muscle=macros["muscle"])
            if spec.get("sculpt") in ("manhwa", "manga", "comic"):
                # the imported base's bulk is kept as muscle: no fat past the body type's cap
                import proportion_logic as PL
                cap = BL.BODY_WEIGHT_CAP[PL.body_type(spec)]
                if w > cap:
                    m = min(1.0, m + (w - cap) * 0.5)
                    w = cap
                    mp.HOP.set_value("muscle", float(m), entity_reference=basemesh)
                    mp.HOP.set_value("weight", float(w), entity_reference=basemesh)
                    mp.TargetService.reapply_macro_details(basemesh)
            # the height changes MPFB's proportions: fit at the target height, then put the height back
            lo, hi = 0.0, 1.0
            for _ in range(9):
                value = (lo + hi) / 2
                mp.HOP.set_value("height", value, entity_reference=basemesh)
                mp.TargetService.reapply_macro_details(basemesh)
                if body_height(basemesh) < target / beyond:
                    lo = value
                else:
                    hi = value
            st["details"] = {"file": os.path.basename(base["file"]), **imported.info, "muscle": round(m, 3),
                             "weight": round(w, 3), "section_error": round(err, 3),
                             "sections": {k: [round(a, 3), round(b, 3)] for k, (a, b) in imported.sections.items()}}

    with Stage(report, "detail_targets") as st:
        root = mp.LocationService.get_mpfb_data("targets")
        applied = []
        sculpt = BL.sculpt_targets(spec)
        face = BL.face_targets(spec)
        for rel, weight in BL.merge_targets(BL.proportion_target_files(spec.get("proportions", {})) + sculpt + face):
            path = os.path.join(root, *rel.split("/"))
            if not os.path.exists(path):
                st["missing"].append("target " + rel)
                continue
            mp.TargetService.load_target(basemesh, path, weight=weight)
            applied.append({"target": rel, "weight": weight})
        st["details"] = {"applied": applied, "sculpt": spec.get("sculpt") or "none", "face": spec.get("face") or {},
                         "face_targets": len(face)}

    with Stage(report, "manhwa_proportions") as st:
        # the drawn figure's head size and eye line (TECH_GOALS.md goal 1), before the rig so the
        # skeleton and the fitted eyes, teeth and hair follow the new shape
        if spec.get("sculpt") in ("manhwa", "manga", "comic") and options.get("manhwaProportions", True) is not False:
            import manhwa_body
            st["details"] = manhwa_body.apply(basemesh, spec, mp=mp)
        else:
            st["status"] = "skipped"

    with Stage(report, "rig") as st:
        rig = mp.HumanService.add_builtin_rig(basemesh, rig_name)
        if rig is None:
            raise RuntimeError(f"Built-in rig '{rig_name}' was not found.")
        # how much anatomy the drawn line art shows (muscle_lines.py reads these in the scene)
        rig["bt_muscle"] = float(macros["muscle"] if not (base and base.get("file")) else m)
        rig["bt_gender"] = "female" if spec.get("gender") == "female" else "male"
        st["details"] = {"rig": rig.name, "bones": len(rig.data.bones), "note": "Rig added before mesh assets."}

    with Stage(report, "comic_face") as st:
        # the drawn face's planes: smooth face, flat cheeks, a sharp jaw edge over a tucked neck
        # (after the rig: its skin weights mark the head and jaw; the assets are fitted after this)
        if spec.get("sculpt") in ("manhwa", "manga", "comic") and options.get("comicFace", True) is not False:
            import face_sculpt
            st["details"] = face_sculpt.apply(basemesh, jaw=(spec.get("face") or {}).get("jaw"),
                                              strength=float(spec.get("faceSculpt", 1.0)),
                                              neck=(spec.get("face") or {}).get("neck"),
                                              female=spec.get("gender") == "female")
        else:
            st["status"] = "skipped"

    if imported is not None:
        with Stage(report, "base_fit") as st:
            import base_fit
            parts = dict(base.get("parts") or {})
            keys = basemesh.data.shape_keys
            if keys is not None and keys.key_blocks.get("BT_ManhwaProportions") is not None:
                # the neck and traps were set to the body type's proportions: the import must not
                # pull them back to its own (often a thick realistic neck); the user's parts go first
                parts = {"neck": 0.0, "clavicle": 0.25, **parts}
            st["details"] = base_fit.wrap(basemesh, imported, limit_share=float(base.get("limit", 0.06)),
                                          overrides=parts or None)

    if spec.get("sculpt") in ("manhwa", "manga", "comic") and options.get("manhwaProportions", True) is not False:
        with Stage(report, "manhwa_neck") as st:
            # the neck and traps by body type, after the fit to an imported base (which would pull
            # them back to the import's own) and before the clothes are fitted over them
            import manhwa_body
            st["details"] = manhwa_body.neck_pass(basemesh, spec)
        with Stage(report, "muscle_form") as st:
            # the anatomy's masses and separations carved into the body, by its bones and muscle
            if rig is not None and options.get("muscleForm", True) is not False:
                import muscle_form
                st["details"] = muscle_form.apply(basemesh, rig, float(rig.get("bt_muscle", 0.5)),
                                                  gender=rig.get("bt_gender", "male"))
            else:
                st["status"] = "skipped"

    gender = spec.get("gender", "unspecified")
    added_assets = []

    def add_asset(stage, subdir, asset_type, keywords, preferred=None, color=None, required=True, exact_only=False):
        assets = dict(mp.list_assets(subdir))
        name, exact = BL.pick_asset(assets.keys(), keywords, gender, preferred)
        if name is None:
            if required:
                stage["missing"].append(f"{asset_type}: no '{subdir}' assets installed")
            return None
        if exact_only and keywords and not exact:
            return None  # caller builds a procedural fallback instead of a wrong asset
        if keywords and not exact:
            stage["missing"].append(f"{asset_type}: nothing matched {keywords}; used closest '{name}'")
        obj = mp.HumanService.add_mhclo_asset(assets[name], basemesh, asset_type=asset_type,
                                              subdiv_levels=BL.QUALITY.get(quality, BL.QUALITY["standard"])["subdiv"][0])
        tinted = tint_object(obj, color) if (obj is not None and color) else 0
        added_assets.append({"type": asset_type, "asset": name, "object": obj.name if obj else None, "tinted_nodes": tinted})
        return obj

    with Stage(report, "body_assets") as st:
        for subdir, atype, pref in (("eyes", "Eyes", ["low-poly", "high-poly"]), ("eyebrows", "Eyebrows", ["eyebrow001"]),
                                    ("eyelashes", "Eyelashes", ["eyelashes01"]), ("teeth", "Teeth", ["teeth_base"]),
                                    ("tongue", "Tongue", ["tongue01"])):
            obj = add_asset(st, subdir, atype, [], pref)
            if subdir == "eyes" and obj is None and options.get("fallbackEyes", True):
                made = procedural_eyes(basemesh, rig, BL.eye_color(spec))
                if made:
                    added_assets.append({"type": "Eyes", "asset": "procedural eyeballs", "objects": made})
                    st["missing"].append("Eyes: procedural eyeballs used (no eye asset installed).")
        st["details"] = {"asset_roots": mp.asset_roots("eyes")}

    with Stage(report, "hair") as st:
        hair = spec.get("hair", {}) or {}
        if hair.get("length") == "bald":
            st["status"] = "skipped"
            st["details"] = {"reason": "Spec says bald."}
        else:
            color = BL.HAIR_COLORS_SRGB.get(hair.get("color"), BL.HAIR_COLORS_SRGB["brown"])
            obj = add_asset(st, "hair", "Hair", BL.hair_keywords(hair), color=color, exact_only=True)
            details = {"wanted": hair}
            if obj is not None:
                # an installed hair mesh is hair to every later step (hair masks, hair lines, drawn hair)
                if not obj.name.startswith("BT_Hair"):
                    obj.name = "BT_Hair_" + obj.name
                details["asset"] = obj.name
                if obj.type == "MESH" and len(obj.data.vertices):
                    zs = [v.co.z for v in obj.data.vertices]
                    lo, hi = min(zs), max(zs)
                    pushes = BL.hair_volume_offsets([(z - lo) / max(hi - lo, 1e-6) for z in zs], hair.get("look"))
                    for v, d in zip(obj.data.vertices, pushes):
                        v.co += v.normal * d
                    obj.data.update()
                    details["volume_cm"] = round(max(pushes) * 100, 1)
            if obj is None:
                head_bone = rig.data.bones.get("head") if rig else None
                lo, hi = body_bounds(basemesh)
                base_z = (rig.matrix_world @ head_bone.head_local).z if head_bone else hi.z - 0.25
                cut = base_z + BL.hair_keep_from(hair.get("length", "short")) * (hi.z - base_z)
                length = hair.get("length", "short")
                face_y = (rig.matrix_world @ head_bone.head_local).y - 0.04 if head_bone else -1e9
                brow_z = base_z + 0.8 * (hi.z - base_z)

                def keep_hair(co):
                    # below the cut: removed; in front of the face below the brow: removed (no fringe over the eyes)
                    return co.z >= cut and not (co.y < face_y and co.z < brow_z)

                hair_mat = fabric_material("BT_Hair", color, "hair")
                strands_wanted = options.get("hairStrands", True)
                cap_thickness = 0.0008 if strands_wanted else (0.007 if length == "short" else 0.01)
                obj, counts = extract_helper(basemesh, rig, "scalp", "BT_Hair",
                                             lambda co, bone: "hair", cap_thickness)
                shell = None
                if obj is not None and length in ("medium", "long"):
                    shell, _ = extract_helper(basemesh, rig, "helper-hair", "BT_HairLength",
                                              lambda co, bone: "hair" if keep_hair(co) else None, 0.006)
                    if shell is not None:
                        set_region_materials(shell, {"hair": hair_mat})
                if obj is None:
                    st["missing"].append("Hair: no matching asset and no helper-hair group on this basemesh.")
                else:
                    set_region_materials(obj, {"hair": hair_mat})
                    added_assets.append({"type": "Hair", "asset": "procedural (MPFB scalp + helper-hair geometry)",
                                         "object": obj.name, "length": hair.get("length", "short")})
                    details["fallback"] = ("No installed hair asset matched; shaped hair from MPFB's "
                                           "scalp and helper-hair geometry. Install MakeHuman hair for strand-style meshes.")
                    if strands_wanted:
                        import hair_strands
                        # dark scalp underlay so gaps between strands read as hair, not skin
                        set_region_materials(obj, {"hair": fabric_material("BT_HairScalp",
                                                                           tuple(c * 0.55 for c in color), "hair")})
                        if spec.get("sculpt") in ("manhwa", "manga", "comic") and hair.get("bangs") is None:
                            hair = dict(hair, bangs=True)  # comic heads: fringe over the forehead
                        strands, info = hair_strands.grow(obj, basemesh, rig, hair, color, quality)
                        if shell is not None:
                            shell.hide_render = True  # kept for game exports; strands replace it in renders
                        details["strands"] = info
                        details["note"] = ("Strand hair (Blender hair curves) renders in Cycles; .glb/.fbx/.obj "
                                           "exports carry the mesh hair cap instead.")
                    st["missing"].append("Hair: procedural fallback used (no matching hair asset installed).")
            st["details"] = details

    with Stage(report, "brows_lashes") as st:
        if not options.get("hairStrands", True):
            st["status"] = "skipped"
        else:
            import hair_strands
            hair = spec.get("hair", {}) or {}
            brow_srgb = BL.HAIR_COLORS_SRGB.get(hair.get("color"), BL.HAIR_COLORS_SRGB["brown"])
            if hair.get("length") == "bald":
                brow_srgb = (0.12, 0.08, 0.05)
            face = spec.get("face") or {}
            made, info = hair_strands.grow_brows_and_lashes(
                basemesh, rig, brow_srgb, hair.get("color"), quality,
                stern=spec.get("gender") != "female" and spec.get("sculpt") in ("manhwa", "manga", "comic"),
                brows=face.get("brows"), brow_weight=face.get("browWeight"))
            st["details"] = info
            if made:
                added_assets.append({"type": "BrowsLashes", "asset": "procedural strands", "objects": [o.name for o in made]})
                # strand brows replace the installed brow cards, or the face shows two sets of brows; the
                # installed lash cards stay (thin strand lashes catch the light and read pale), so the
                # strand lashes go when lash cards are there
                dropped = []
                has_lash_cards = any(a.get("type") == "Eyelashes" and a.get("object") in bpy.data.objects for a in added_assets)
                for a in added_assets:
                    if a.get("type") == "Eyebrows" and (info or {}).get("brow_strands") and a.get("object") in bpy.data.objects:
                        bpy.data.objects.remove(bpy.data.objects[a["object"]], do_unlink=True)
                        dropped.append(a["object"])
                        a["replaced_by"] = "procedural strands"
                for o in list(made):
                    if has_lash_cards and o.name.startswith("BT_Lashes") and o.name in bpy.data.objects:
                        dropped.append(o.name)
                        bpy.data.objects.remove(o, do_unlink=True)
                for a in added_assets:
                    if a.get("type") == "BrowsLashes":
                        a["objects"] = [n for n in a["objects"] if n not in dropped]
                if dropped:
                    info = dict(info or {}, dropped=dropped)
                    st["details"] = info

    with Stage(report, "facial_hair") as st:
        fh = spec.get("facialHair", "none")
        if fh in (None, "none"):
            st["status"] = "skipped"
        else:
            pool = dict(mp.list_assets("hair") + mp.list_assets("proxymeshes"))
            words = ["beard"] if fh == "beard" else ["moustache", "mustache"]
            hits = [n for n in pool if any(w in n.lower() for w in words)]
            if hits:
                obj = mp.HumanService.add_mhclo_asset(pool[hits[0]], basemesh, asset_type="Hair")
                if obj is not None:
                    tint_object(obj, BL.HAIR_COLORS_SRGB.get((spec.get("hair") or {}).get("color")) or (0.1, 0.07, 0.05))
                added_assets.append({"type": "FacialHair", "asset": hits[0]})
            else:
                st["missing"].append(f"{fh}: no facial-hair asset installed (MakeHuman system assets do not include one).")

    with Stage(report, "clothing") as st:
        unmatched = []
        for item in spec.get("clothing", []) or []:
            if add_asset(st, "clothes", "Clothes", BL.garment_keywords(item), color=BL.garment_color(item),
                         exact_only=True, required=False) is None:
                unmatched.append(item)
        details = {"items": spec.get("clothing", []) or [], "from_assets": len(spec.get("clothing", []) or []) - len(unmatched)}
        if not spec.get("clothing"):
            details["note"] = "No clothing in spec."
        if unmatched:
            plan = BL.outfit_plan(unmatched)
            for item in plan["unsupported"]:
                st["missing"].append(f"Clothes: '{item}' has no matching asset and no procedural fallback.")
            mats = {"top": plan["top"], "bottom": plan["bottom"], "shoes": plan["shoes"]}
            mats = {k: fabric_material("BT_Cloth_" + k, v, "shoe" if k == "shoes" else "cloth")
                    for k, v in mats.items() if v}
            made = []
            neck = rig.data.bones.get("neck01") if rig else None
            collar_z = (rig.matrix_world @ neck.head_local).z + 0.015 if neck else -1e9

            hip = rig.data.bones.get("upperleg01.L") if rig else None
            spine = rig.data.bones.get("spine04") if rig else None
            waist_z = None
            if hip and spine:  # a level waistline between the hip joint and the lower spine
                waist_z = ((rig.matrix_world @ hip.head_local).z + (rig.matrix_world @ spine.head_local).z) / 2

            def outfit_region(co, bone):
                if plan["top"] and bone and bone.startswith("neck") and co.z < collar_z:
                    return "top"  # a low collar instead of a ragged cut at the neck
                region = BL.bone_region(bone, plan)
                if (waist_z is not None and region in ("top", "bottom") and plan["top"] and plan["bottom"]
                        and not bone.startswith(("upperarm", "lowerarm", "wrist", "shoulder", "clavicle"))):
                    return "top" if co.z >= waist_z else "bottom"
                return region

            if plan["top"] or plan["bottom"]:
                obj, counts = extract_helper(basemesh, rig, "helper-tights", "BT_Outfit",
                                             outfit_region, 0.005)
                if obj is not None:
                    set_region_materials(obj, mats)
                    made.append({"object": obj.name, "faces": counts})
            if plan["dress"]:
                obj, counts = extract_helper(basemesh, rig, "helper-skirt", "BT_Skirt",
                                             lambda co, bone: "skirt", 0.008)
                if obj is not None:
                    set_region_materials(obj, {"skirt": fabric_material("BT_Cloth_skirt", plan["dress"])})
                    made.append({"object": obj.name, "faces": counts})
            for m in made:
                added_assets.append({"type": "Clothes", "asset": "procedural (MPFB helper geometry)", "object": m["object"]})
            if made:
                st["missing"].append("Clothes: procedural fallback used for " + ", ".join(unmatched) +
                                     " (no matching clothes asset installed).")
            details["fallback"] = {"for": unmatched, "objects": made,
                                   "note": "Shaped from MPFB's helper-tights/helper-skirt geometry; install "
                                           "MakeHuman clothes for real garments."}
        st["details"] = details

    with Stage(report, "skin") as st:
        tone = BL.SKIN_TONES_SRGB.get(spec.get("skinTone", "medium"), BL.SKIN_TONES_SRGB["medium"])
        used = None
        if skin_mode == "mpfb":
            skins = {}
            for root in mp.asset_roots("skins"):
                for p in Path(root).rglob("*.mhmat"):
                    skins[p.stem] = str(p)
            name, exact = BL.pick_asset(skins.keys(), BL.skin_keywords(spec), gender)
            if name:
                mp.HumanService.set_character_skin(skins[name], basemesh, skin_type="ENHANCED_SSS")
                used = {"mpfb_skin": name, "exact": exact}
            else:
                st["missing"].append("No .mhmat skins installed; used procedural skin instead.")
        if used is None:
            mat = procedural_skin("BT_Skin_" + str(spec.get("name", "character")), tone)
            basemesh.data.materials.clear()
            basemesh.data.materials.append(mat)
            used = {"procedural": True, "tone": spec.get("skinTone", "medium")}
        st["details"] = used

    with Stage(report, "pose") as st:
        moves = POSES.get(pose_name)
        if moves is None:
            raise RuntimeError(f"Unknown pose '{pose_name}'. Implemented: {', '.join(POSES)}")
        applied = []
        for bone, direction in moves:
            angle = aim_bone(rig, bone, direction)
            if angle is None:
                st["missing"].append(f"bone {bone} not in rig '{rig_name}'")
            else:
                applied.append({"bone": bone, "turned_degrees": angle})
        hands = {}
        if pose_name != "a_pose":
            for side in ("L", "R"):
                hands[side] = relax_hands(rig, side)
                if hands[side] is None:
                    st["missing"].append(f"hand bones ({side}) not in rig '{rig_name}': hands left as modelled")
        st["details"] = {"pose": pose_name, "applied": applied, "hands": hands}

    with Stage(report, "subdivision") as st:
        viewport, render = BL.QUALITY.get(quality, BL.QUALITY["standard"])["subdiv"]
        mod = next((m for m in basemesh.modifiers if m.type == "SUBSURF"), None)
        if mod is None and render > 0:
            mod = basemesh.modifiers.new("BT_Subdivision", "SUBSURF")
        if mod is not None:
            mod.levels, mod.render_levels = viewport, render
        for o in bpy.data.objects:
            if o.type == "MESH" and o.name.startswith(("BT_Outfit", "BT_Skirt", "BT_Hair")) and render > 0:
                sub = o.modifiers.new("BT_Subdivision", "SUBSURF")
                sub.levels, sub.render_levels = min(viewport, 1), min(render, 1)
        st["details"] = {"levels": viewport, "render_levels": render}

    scene = bpy.context.scene
    if beyond > 1.01 and rig is not None:
        with Stage(report, "scale_beyond_slider") as st:
            rig.scale = tuple(v * beyond for v in rig.scale)
            bpy.context.view_layer.update()
            st["details"] = {"factor": round(beyond, 3), "height_m": round(body_height(basemesh), 3)}

    with Stage(report, "lighting") as st:
        q = set_quality(scene, quality)
        lo, hi = body_bounds(basemesh)
        height = max(hi.z - lo.z, 0.5)
        add_light("BT_Key", "AREA", (-1.6, -2.4, height * 1.3), 450 * height, size=2.0)
        add_light("BT_Fill", "AREA", (2.0, -2.0, height * 0.8), 150 * height, size=3.0)
        add_light("BT_Rim", "AREA", (0.6, 2.5, height * 1.4), 300 * height, size=1.5)
        world = scene.world or bpy.data.worlds.new("BT_World")
        scene.world = world
        world.use_nodes = True
        bg = world.node_tree.nodes.get("Background")
        if bg:
            bg.inputs["Color"].default_value = (0.05, 0.055, 0.06, 1)
            bg.inputs["Strength"].default_value = 0.6
        bpy.ops.mesh.primitive_plane_add(size=12, location=(0, 0, lo.z))
        bpy.context.object.name = "BT_Ground"
        bpy.context.object.data.materials.append(flat_material("BT_Ground", (0.18, 0.18, 0.19)))
        st["details"] = {"engine": "CYCLES (CPU)", "samples": q["samples"], "resolution": q["resolution"]}

    with Stage(report, "renders") as st:
        lo, hi = body_bounds(basemesh)
        height = hi.z - lo.z
        center = Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z + height * 0.5))
        head = Vector((center.x, center.y, hi.z - height * 0.07))
        dist = height * 1.75
        shots = {
            "full_body": ("BT_Cam_Full", center, dist, 0, center.z, 50),
            "three_quarter": ("BT_Cam_34", center, dist, 35, center.z + height * 0.05, 50),
            "portrait": ("BT_Cam_Portrait", head, height * 0.55, 15, head.z, 85),
        }
        clay = flat_material("BT_Clay", (0.7, 0.7, 0.7))
        wire = wireframe_material()
        views = {"full_body": None, "three_quarter": None, "portrait": None, "clay": clay, "wireframe": wire}
        for view in renders:
            if view not in views:
                st["missing"].append("unknown render view " + view)
                continue
            cam_key = view if view in shots else "full_body"
            name, target, d, yaw, z, lens = shots[cam_key]
            cam = bpy.data.objects.get(name) or make_camera(name, target, d, yaw, z, lens)
            scene.camera = cam
            scene.view_layers[0].material_override = views[view]
            path = out / "renders" / f"{view}.png"
            scene.render.filepath = str(path)
            bpy.ops.render.render(write_still=True)
            report["outputs"]["renders"][view] = str(path)
        scene.view_layers[0].material_override = None
        st["details"] = {"count": len(report["outputs"]["renders"])}

    with Stage(report, "exports") as st:
        objs = character_objects(rig or basemesh)
        bpy.ops.object.select_all(action="DESELECT")
        for o in objs:
            o.select_set(True)
        bpy.context.view_layer.objects.active = rig or basemesh
        base = out / "exports" / (str(spec.get("name") or "character").replace(" ", "_") or "character")
        for fmt in exports:
            try:
                if fmt == "blend":
                    path = str(base) + ".blend"
                    bpy.ops.wm.save_as_mainfile(filepath=path, copy=True)
                elif fmt == "glb":
                    path = str(base) + ".glb"
                    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True)
                elif fmt == "fbx":
                    path = str(base) + ".fbx"
                    bpy.ops.export_scene.fbx(filepath=path, use_selection=True, add_leaf_bones=False, bake_anim=False)
                elif fmt == "obj":
                    path = str(base) + ".obj"
                    bpy.ops.wm.obj_export(filepath=path, export_selected_objects=True)
                else:
                    st["missing"].append("unknown export format " + fmt)
                    continue
                if os.path.exists(path) and os.path.getsize(path) > 0:
                    report["outputs"]["exports"][fmt] = path
                else:
                    st["missing"].append(f"{fmt}: exporter ran but wrote no file")
            except Exception as exc:  # one failed format must not hide the others
                st["missing"].append(f"{fmt}: {type(exc).__name__}: {exc}")
        st["details"] = {"objects": [o.name for o in objs]}

    report["assets"] = added_assets
    return finish()
