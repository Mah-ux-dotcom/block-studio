"""Build a location, place characters in it and render shots (runs inside Blender).

blender --background --python scene_builder.py -- <scene.json> <output_dir>

scene.json:
  {"preset": "street|park|bedroom|living_room|kitchen|classroom|office|cafe|shop|hallway|alley",
   "timeOfDay": "day|dusk|night", "quality": "standard", "width": 1280, "height": 720,
   "seed": 7, "lineArt": false, "style": "manga|manhwa|null",
   "angles": [0, 45],                       # establishing shots around the location
   "characters": [{"blend": "<built character .blend>", "name": "Mara", "spot": 0, "facing": null}],
   "shots": [{"shot": "wide|medium|close", "target": 0, "yaw": 20, "angle": "eye|low|high"}]}

Locations are generated from a set-dressing kit (procedural materials, furniture, buildings,
street props) with no downloaded assets. Characters are appended from their MPFB build
(.blend: rig, body, clothes, hair) and stood on the floor at the location's character spots.
Writes bg-NN.png (establishing angles), shot-NN.png (character shots), scene.blend and
scene-report.json. With lineArt each shot is split into tone, lines and flat layers; with a
comic style the tone layer is restyled from extra albedo and character-mask passes
(npr_logic.py): webtoon cel shading for manhwa, an ink plan (black / hatching / tone / white)
for manga. The plain render is kept as shot-NN-render.png.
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
from mathutils import Quaternion, Vector  # type: ignore

import lineart as LA  # noqa: E402
import npr_logic as N  # noqa: E402
import manhwa_paint as MP  # noqa: E402
import art_check as AC  # noqa: E402
import face_guide as FG  # noqa: E402
import mannequin as M  # noqa: E402
import pose_logic as PO  # noqa: E402
import set_library as S  # noqa: E402
import set_locations as L  # noqa: E402

SUN = {"day": (55, 3.5, (1.0, 0.97, 0.92)), "dusk": (6, 2.0, (1.0, 0.55, 0.3)), "night": (-10, 0.0, (0.4, 0.5, 1.0))}
SHOT_DISTANCE = {"wide": 4.2, "medium": 2.0, "close": 0.95}
SHOT_LENS = {"wide": 24, "medium": 35, "close": 50}
ANGLE_HEIGHT = {"eye": 0.0, "low": -0.6, "high": 0.9}


def reset():
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)


def sky(time_of_day, interior):
    world = bpy.context.scene.world or bpy.data.worlds.new("BT_World")
    bpy.context.scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    bg = nt.nodes.get("Background")
    elevation = SUN[time_of_day][0]
    try:
        tex = nt.nodes.new("ShaderNodeTexSky")
        if hasattr(tex, "sun_elevation"):
            tex.sun_elevation = math.radians(max(elevation, -5))
        nt.links.new(tex.outputs["Color"], bg.inputs["Color"])
        bg.inputs["Strength"].default_value = 0.02 if time_of_day == "night" else (0.6 if interior else 0.4)
        return "sky_texture"
    except Exception:
        bg.inputs["Color"].default_value = (0.4, 0.55, 0.8, 1)
        return "flat_colour"


def floor_height(x, y, start_z=1.4):
    scene = bpy.context.scene
    depsgraph = bpy.context.evaluated_depsgraph_get()
    hit, loc, *_ = scene.ray_cast(depsgraph, Vector((x, y, start_z)), Vector((0, 0, -1)))
    return loc.z if hit else 0.0


def append_character(blend, name):
    """Append the rig hierarchy (body, clothes, hair) from a character build .blend."""
    with bpy.data.libraries.load(blend, link=False) as (src, dst):
        dst.objects = list(src.objects)
    loaded = [o for o in dst.objects if o is not None]
    rigs = [o for o in loaded if o.type == "ARMATURE"]
    if not rigs:
        for o in loaded:
            bpy.data.objects.remove(o, do_unlink=True)
        raise RuntimeError(f"No rig found in {blend}; build the character first.")
    rig = rigs[0]
    keep = {rig} | set(rig.children_recursive)
    coll = bpy.data.collections.new("Character_" + (name or rig.name))
    bpy.context.scene.collection.children.link(coll)
    for o in loaded:
        if o in keep:
            coll.objects.link(o)
        else:
            bpy.data.objects.remove(o, do_unlink=True)
    return rig, [o for o in keep]


def character_feet_and_head(rig, objs):
    bpy.context.view_layer.update()
    depsgraph = bpy.context.evaluated_depsgraph_get()
    low = None
    for o in objs:
        if o.type != "MESH" or o.hide_render:
            continue
        ev = o.evaluated_get(depsgraph)
        for corner in ev.bound_box:
            z = (ev.matrix_world @ Vector(corner)).z
            low = z if low is None else min(low, z)
    head = rig.pose.bones.get("head")
    head_pos = rig.matrix_world @ head.head if head else rig.matrix_world.translation + Vector((0, 0, 1.6))
    return (low or 0.0), head_pos


def facing_towards(src, dst):
    """Facing angle (degrees, 0 = facing -Y) that turns a character at src toward dst."""
    d = Vector((dst[0] - src[0], dst[1] - src[1]))
    if d.length < 1e-6:
        return 0.0
    return math.degrees(math.atan2(d.x, -d.y))


def spot_is_clear(x, y, radius=0.3):
    for dx, dy in ((0, 0), (radius, 0), (-radius, 0), (0, radius), (0, -radius)):
        if floor_height(x + dx, y + dy) > 0.3:  # hit furniture, not floor
            return False
    return True


def clear_spot(x, y, base_z=None):
    """Nearest point to (x, y) where a character fits without standing in furniture."""
    if spot_is_clear(x, y):
        return x, y
    for r in (0.3, 0.6, 0.9, 1.2, 1.6):
        for k in range(12):
            a = k / 12 * 6.283
            nx, ny = x + r * math.cos(a), y + r * math.sin(a)
            if spot_is_clear(nx, ny):
                return nx, ny
    return x, y


def stage_characters(loc, chars, cam_pos, staging, gap=1.0):
    """Positions and facings: one character faces the camera; two or more talk to each other,
    side by side across the camera's view and turned a little toward it."""
    n = len(chars)
    if n == 0:
        return []
    explicit = [c.get("spot") is not None for c in chars]
    sx, sy, _ = loc.spots[0] if loc.spots else (0.0, 0.0, 0.0)
    if n == 1 or staging != "conversation" or any(explicit):
        out = []
        for i, c in enumerate(chars):
            x, y, f = loc.spots[int(c.get("spot", i)) % len(loc.spots)] if loc.spots else (0, 0, 0)
            x, y = clear_spot(x, y)
            out.append((x, y, facing_towards((x, y), cam_pos)))
        return out
    view = Vector((sx - cam_pos.x, sy - cam_pos.y, 0)).normalized()
    across = Vector((-view.y, view.x, 0))  # left-right as the camera sees it
    centre = Vector((sx, sy, 0))
    out = []
    for i in range(n):
        offset = (i - (n - 1) / 2) * gap
        p = centre + across * offset
        if n > 2:  # a shallow arc so nobody hides behind anyone
            p += view * (abs(offset) * 0.35)
        x, y = clear_spot(p.x, p.y)
        towards_group = facing_towards((x, y), (centre.x, centre.y)) if offset else facing_towards((x, y), cam_pos)
        towards_cam = facing_towards((x, y), cam_pos)
        # blend: mostly toward the other speaker, opened 35 degrees to the camera
        diff = (towards_cam - towards_group + 180) % 360 - 180
        out.append((x, y, towards_group + max(-35, min(35, diff))))
    return out


def setup_lines(scene, thickness):
    scene.render.use_freestyle = True
    scene.render.line_thickness_mode = "ABSOLUTE"
    scene.render.line_thickness = thickness
    layer = scene.view_layers[0]
    layer.use_freestyle = True
    settings = layer.freestyle_settings
    if not settings.linesets:
        settings.linesets.new("BT_Lines")
    ls = settings.linesets[0]
    ls.select_by_visibility = True
    ls.select_by_edge_types = True
    ls.select_silhouette = ls.select_border = ls.select_crease = True
    style = ls.linestyle
    style.color = (0.0, 0.0, 0.0)
    style.thickness = thickness
    style.thickness_position = "CENTER"
    try:  # ink-like weight: thicker near the camera, varying with stroke direction, tapered ends
        if not style.thickness_modifiers:
            near = style.thickness_modifiers.new("BT_Near", "DISTANCE_FROM_CAMERA")
            near.range_min, near.range_max = 0.8, 9.0
            near.value_min, near.value_max = 1.6, 0.6
            near.mapping, near.blend = "LINEAR", "MULTIPLY"
            pen = style.thickness_modifiers.new("BT_Pen", "CALLIGRAPHY")
            pen.orientation = math.radians(60)
            pen.thickness_min, pen.thickness_max = thickness * 0.5, thickness * 1.6
            pen.blend, pen.influence = "MULTIPLY", 0.35
            taper = style.thickness_modifiers.new("BT_Taper", "ALONG_STROKE")
            taper.mapping, taper.blend, taper.value_min, taper.value_max = "CURVE", "MULTIPLY", 0.0, 1.0
            pts = taper.curve.curves[0].points
            pts[0].location, pts[1].location = (0.0, 0.25), (1.0, 0.25)
            pts.new(0.15, 1.0)
            pts.new(0.85, 1.0)
            taper.curve.update()
    except Exception as exc:  # line weight is a refinement; plain lines still work
        print("line weight modifiers skipped:", exc)


def holdout_material():
    mat = bpy.data.materials.new("BT_LineHoldout")
    mat.use_nodes = True
    nt = mat.node_tree
    out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
    for n in list(nt.nodes):
        if n.name != out.name:
            nt.nodes.remove(n)
    nt.links.new(nt.nodes.new("ShaderNodeHoldout").outputs[0], out.inputs["Surface"])
    return mat


def render_layers(scene, base, hold):
    """tone (colour, no lines), lines (transparent, lines only) and flat (lines over colour)."""
    files = {}
    layer = scene.view_layers[0]
    scene.render.use_freestyle = False
    scene.render.film_transparent = False
    scene.render.filepath = files.setdefault("tone", str(base) + "-tone.png")
    bpy.ops.render.render(write_still=True)
    scene.render.use_freestyle = True
    scene.render.film_transparent = True
    layer.material_override = hold
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.filepath = files.setdefault("lines", str(base) + "-lines.png")
    bpy.ops.render.render(write_still=True)
    layer.material_override = None
    scene.render.film_transparent = False
    scene.render.image_settings.color_mode = "RGB"
    scene.render.filepath = files.setdefault("flat", str(base) + "-flat.png")
    bpy.ops.render.render(write_still=True)
    return files


def surface_colour(mat):
    """(linked socket or None, RGBA) for a material's own colour, read from its shader."""
    if not mat.use_nodes or not mat.node_tree:
        return None, tuple(mat.diffuse_color)
    out = next((n for n in mat.node_tree.nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output), None) \
        or next((n for n in mat.node_tree.nodes if n.type == "OUTPUT_MATERIAL"), None)
    if out is None or not out.inputs["Surface"].links:
        return None, tuple(mat.diffuse_color)
    node, seen = out.inputs["Surface"].links[0].from_node, 0
    while node.type == "MIX_SHADER" and seen < 6:  # follow the most opaque branch
        nxt = node.inputs[2].links or node.inputs[1].links
        if not nxt:
            break
        node, seen = nxt[0].from_node, seen + 1
    if node.type == "BSDF_HAIR_PRINCIPLED" and getattr(node, "parametrization", "") == "MELANIN":
        r, g, b = N.melanin_srgb(node.inputs["Melanin"].default_value, node.inputs["Melanin Redness"].default_value)
        return None, (r ** 2.2, g ** 2.2, b ** 2.2, 1.0)
    for key in ("Base Color", "Color"):
        sock = node.inputs.get(key)
        if sock is not None:
            if sock.links:
                return sock.links[0].from_socket, tuple(sock.default_value)
            return None, tuple(sock.default_value)
    return None, tuple(mat.diffuse_color)


def swap_emission(materials, colour_for):
    """Point each material's output at an emission of colour_for(mat) -> socket|RGBA; returns undo."""
    undo = []
    for mat in materials:
        if not mat.use_nodes or not mat.node_tree:
            continue
        nt = mat.node_tree
        out = next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output), None) \
            or next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"), None)
        if out is None:
            continue
        old = out.inputs["Surface"].links[0].from_socket if out.inputs["Surface"].links else None
        old_vol = out.inputs["Volume"].links[0].from_socket if out.inputs["Volume"].links else None
        if old_vol is not None:
            nt.links.remove(out.inputs["Volume"].links[0])
        em = nt.nodes.new("ShaderNodeEmission")
        c = colour_for(mat)
        if isinstance(c, tuple):
            em.inputs["Color"].default_value = c
        else:
            nt.links.new(c, em.inputs["Color"])
        nt.links.new(em.outputs[0], out.inputs["Surface"])
        undo.append((nt, out, em, old, old_vol))
    return undo


def restore_materials(undo):
    for nt, out, em, old, old_vol in undo:
        nt.nodes.remove(em)
        if old is not None:
            nt.links.new(old, out.inputs["Surface"])
        if old_vol is not None:
            nt.links.new(old_vol, out.inputs["Volume"])


def read_png(path):
    img = bpy.data.images.load(str(path))
    w, h = img.size
    buf = N.np.empty(w * h * 4, dtype=N.np.float32)
    img.pixels.foreach_get(buf)
    bpy.data.images.remove(img)
    return buf.reshape(h, w, 4)[::-1]


def write_png(path, arr):
    h, w = arr.shape[:2]
    if arr.ndim == 2:
        arr = N.np.dstack([arr, arr, arr, N.np.ones_like(arr)])
    elif arr.shape[2] == 3:
        arr = N.np.dstack([arr, N.np.ones((h, w), dtype=N.np.float32)])
    img = bpy.data.images.new("BT_Out", w, h, alpha=True)
    img.pixels.foreach_set(N.np.ascontiguousarray(arr[::-1], dtype=N.np.float32).ravel())
    img.filepath_raw = str(path)
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)


def comic_key_light(scene, target, cam_loc, side=1.0, bounds=None):
    """A strong side key (and a cool rim from behind) for comic shots, so light and shadow split
    cleanly across faces the way inked and cel-shaded art draws them."""
    key = bpy.data.objects.get("BT_ComicKey")
    if key is None:
        # the room's own lights become fill: dimmed, so the key decides where shadows fall
        for light in [o for o in bpy.data.objects if o.type == "LIGHT"]:
            light.data.energy *= 0.45
        if scene.world and scene.world.use_nodes:
            for node in scene.world.node_tree.nodes:
                if node.type == "BACKGROUND":
                    node.inputs["Strength"].default_value *= 0.5
        key = bpy.data.objects.new("BT_ComicKey", bpy.data.lights.new("BT_ComicKey", "AREA"))
        key.data.energy, key.data.size, key.data.color = 420.0, 0.5, (1.0, 0.95, 0.88)
        scene.collection.objects.link(key)
        rim = bpy.data.objects.new("BT_ComicRim", bpy.data.lights.new("BT_ComicRim", "AREA"))
        rim.data.energy, rim.data.size, rim.data.color = 90.0, 0.4, (0.75, 0.85, 1.0)
        scene.collection.objects.link(rim)
    rim = bpy.data.objects["BT_ComicRim"]
    to_cam = Vector((cam_loc.x - target.x, cam_loc.y - target.y, 0))
    if to_cam.length < 1e-4:
        to_cam = Vector((0, -1, 0))
    to_cam.normalize()
    a = math.radians(70 * side)
    side_dir = Vector((to_cam.x * math.cos(a) - to_cam.y * math.sin(a), to_cam.x * math.sin(a) + to_cam.y * math.cos(a), 0))
    key.location = target + side_dir * 2.2 + Vector((0, 0, 1.1))
    full = (key.location - target).length
    if bounds:  # a lamp behind the wall of a narrow place lights nothing
        x0, x1, y0, y1 = bounds
        key.location.x, key.location.y = min(max(key.location.x, x0), x1), min(max(key.location.y, y0 - 2.0), y1)
    key.data.energy = 420.0 * ((key.location - target).length / full) ** 2
    rim.location = target - to_cam * 1.8 - side_dir * 0.6 + Vector((0, 0, 0.9))
    for light in (key, rim):
        light.rotation_euler = (target - light.location).to_track_quat("-Z", "Y").to_euler()


def render_passes(scene, base, char_objs):
    """Albedo (each material's own colour, unlit) and character-mask renders for comic styles."""
    mats = {s.material for o in bpy.data.objects if o.type in {"MESH", "CURVES", "CURVE"}
            for s in o.material_slots if s.material}
    cast = {s.material for o in char_objs for s in o.material_slots if s.material}
    saved = (scene.cycles.samples, scene.cycles.use_denoising, scene.render.use_freestyle, scene.world,
             scene.view_settings.view_transform, scene.view_settings.look, scene.view_settings.exposure)
    files = {}
    try:
        scene.cycles.samples, scene.cycles.use_denoising, scene.render.use_freestyle = 8, False, False
        scene.view_settings.view_transform, scene.view_settings.exposure = "Standard", 0.0
        try:
            scene.view_settings.look = "None"
        except TypeError:
            pass
        undo = swap_emission(mats, lambda m: (surface_colour(m)[0] or surface_colour(m)[1]))
        try:
            scene.render.filepath = files.setdefault("albedo", str(base) + "-albedo.png")
            bpy.ops.render.render(write_still=True)
        finally:
            restore_materials(undo)
        scene.world = None
        undo = swap_emission(mats, lambda m: (1, 1, 1, 1) if m in cast else (0, 0, 0, 1))
        try:
            scene.render.filepath = files.setdefault("mask", str(base) + "-mask.png")
            bpy.ops.render.render(write_still=True)
        finally:
            restore_materials(undo)
    finally:
        (scene.cycles.samples, scene.cycles.use_denoising, scene.render.use_freestyle, scene.world,
         scene.view_settings.view_transform, scene.view_settings.look, scene.view_settings.exposure) = saved
    return files


def soften_textures():
    """Painted backgrounds hint at bricks and slabs instead of printing them: pull the texture colours together."""
    for mat in bpy.data.materials:
        if not mat.use_nodes or mat.get("bt_soft"):
            continue
        mat["bt_soft"] = True
        for n in mat.node_tree.nodes:
            if n.type == "TEX_BRICK":
                first = tuple(n.inputs["Color1"].default_value)
                for key, keep in (("Color2", 0.55), ("Mortar", 0.3)):
                    c = n.inputs[key].default_value
                    n.inputs[key].default_value = tuple(a + (b - a) * keep for a, b in zip(first, c))


def comic_sun(loc):
    """The way sunlight travels over the floor (x, y per metre of height), the same in every panel of a
    location: from the side of its default camera. Steeper outdoors, so it reaches between buildings."""
    pos = Vector(loc.camera.get("pos", (0, -8, 1.7)))
    to_cam = Vector((pos.x - loc.focus.x, pos.y - loc.focus.y, 0)).normalized()
    a = math.radians(70)
    side = Vector((to_cam.x * math.cos(a) - to_cam.y * math.sin(a), to_cam.x * math.sin(a) + to_cam.y * math.cos(a), 0))
    return -side * (0.5 if loc.interior else 0.3)


def swap_materials(materials, new):
    """Put another material in every slot that holds one of `materials`; returns undo."""
    undo = []
    for o in bpy.data.objects:
        for s in o.material_slots:
            if s.material in materials:
                undo.append((s, s.material))
                s.material = new
    return undo


def paint_passes(scene, base, away, mood, interior):
    """The plain pictures manhwa_paint builds on: flat colour, one hard sun, corners and distance,
    self-lit surfaces and (dusk, night) the light of the location's lamps."""
    np, layer = N.np, bpy.context.view_layer
    soften_textures()
    view = scene.view_settings
    saved = (scene.cycles.samples, scene.cycles.use_denoising, scene.world, view.view_transform, view.look, view.exposure,
             scene.render.film_transparent, scene.render.image_settings.color_mode, scene.cycles.diffuse_bounces)
    lights = [(o, o.hide_render) for o in bpy.data.objects if o.type == "LIGHT"]
    open_up = [(o, o.visible_shadow) for o in bpy.data.objects
               if interior and o.name.split(".")[0] in ("Ceiling", "CeilingFixture", "WallBack", "WallLeft", "WallRight",
                                                        "WallFront", "WindowGlass")]
    mats = {s.material for o in bpy.data.objects if o.type in {"MESH", "CURVES", "CURVE"} for s in o.material_slots if s.material}
    made, out = [], {}

    def material(name, build):
        mat = bpy.data.materials.new(name)
        mat.use_nodes = True
        mat.node_tree.nodes.clear()
        end = mat.node_tree.nodes.new("ShaderNodeOutputMaterial")
        mat.node_tree.links.new(build(mat.node_tree).outputs[0], end.inputs["Surface"])
        made.append(mat)
        return mat

    def clay(nt):
        n = nt.nodes.new("ShaderNodeBsdfDiffuse")
        n.inputs["Color"].default_value = (1, 1, 1, 1)
        return n

    def geometry(nt):  # red: nearness, green: how open the corner is
        ao, cam = nt.nodes.new("ShaderNodeAmbientOcclusion"), nt.nodes.new("ShaderNodeCameraData")
        ao.samples = 8
        ao.inputs["Distance"].default_value = 0.8
        fall, both, em = (nt.nodes.new(t) for t in ("ShaderNodeMath", "ShaderNodeCombineColor", "ShaderNodeEmission"))
        scaled = nt.nodes.new("ShaderNodeMath")
        scaled.operation, scaled.inputs[1].default_value = "MULTIPLY", -1 / 18
        fall.operation = "EXPONENT"
        nt.links.new(cam.outputs["View Distance"], scaled.inputs[0])
        nt.links.new(scaled.outputs[0], fall.inputs[0])
        nt.links.new(fall.outputs[0], both.inputs[0])
        nt.links.new(ao.outputs["AO"], both.inputs[1])
        nt.links.new(both.outputs[0], em.inputs["Color"])
        return em

    def shoot(name, samples, transform="Raw", denoise=False):
        scene.cycles.samples, scene.cycles.use_denoising, view.view_transform = samples, denoise, transform
        scene.render.filepath = str(base) + f"-{name}.png"
        bpy.ops.render.render(write_still=True)
        out[name] = read_png(scene.render.filepath).copy()
        if name != "albedo":
            Path(scene.render.filepath).unlink(missing_ok=True)

    sun = bpy.data.objects.new("BT_PaintSun", bpy.data.lights.new("BT_PaintSun", "SUN"))
    try:
        try:
            view.look = "None"
        except TypeError:
            pass
        view.exposure, scene.world = 0.0, None
        scene.render.film_transparent, scene.render.image_settings.color_mode = True, "RGBA"
        for o, _ in lights:
            o.hide_render = True
        glass = lambda m: m.name.split(".")[0].startswith("glass")  # noqa: E731
        wet = {m for m in mats if m.name.startswith("water")}  # keeps its own mirror surface: it reflects the flat colours
        sky_world = bpy.data.worlds.new("BT_PaintSky")
        sky_world.use_nodes = True
        sky_world.node_tree.nodes["Background"].inputs["Color"].default_value = (*(c ** 2.2 for c in np.mean(MP.MOODS[mood]["sky"], axis=0)), 1)
        for m in wet:
            surface = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs
            surface["Metallic"].default_value, surface["Base Color"].default_value = 1.0, (0.9, 0.9, 0.9, 1)
        scene.world = sky_world
        undo = swap_emission(mats - wet, lambda m: (0.30, 0.47, 0.62, 1) if glass(m) else (surface_colour(m)[0] or surface_colour(m)[1]))
        try:
            shoot("albedo", 8, "Standard")
        finally:
            restore_materials(undo)
            scene.world = None
            bpy.data.worlds.remove(sky_world)
        glowing = {m for m in mats if m.name.startswith(("glow", "screen"))}
        if glowing or wet:  # red: self-lit, green: water
            undo = swap_emission(mats, lambda m: (1, 0, 0, 1) if m in glowing else (0, 1, 0, 1) if m in wet else (0, 0, 0, 1))
            try:
                shoot("glow", 6)
            finally:
                restore_materials(undo)
        if wet:  # what the water mirrors: white where that is open sky
            undo = swap_emission(mats - wet, lambda m: (0, 0, 0, 1))
            scene.world = bpy.data.worlds.new("BT_White")
            scene.world.use_nodes = True
            scene.world.node_tree.nodes["Background"].inputs["Color"].default_value = (1, 1, 1, 1)
            try:
                shoot("skyglass", 6)
            finally:
                restore_materials(undo)
                bpy.data.worlds.remove(scene.world)
                scene.world = None
        layer.material_override = material("BT_Geometry", geometry)
        shoot("geometry", 12)
        layer.material_override = material("BT_Clay", clay)
        if mood != "day":
            lamps = [o for o, hidden in lights if not hidden and not o.name.startswith(("BT_", "Sun", "Moon"))
                     and o.data.type != "SUN" and o.data.color[0] >= o.data.color[2]]
            for o in lamps:
                o.hide_render = False
            if lamps:
                shoot("lamp", 24, denoise=True)
            for o in lamps:
                o.hide_render = True
        scene.collection.objects.link(sun)
        sun.data.energy, sun.data.angle = 25.0, 0.004
        sun.rotation_euler = Vector((away.x, away.y, -1)).to_track_quat("-Z", "Y").to_euler()
        for o, _ in open_up:
            o.visible_shadow = False
        scene.cycles.diffuse_bounces = 0
        swapped = []
        if wet:  # keep the mirror, so the reflected walls carry their own light and shadow
            layer.material_override = None
            swapped = swap_materials(mats - wet, made[-1])
        try:
            shoot("sun", 8)
        finally:
            for slot, mat in swapped:
                slot.material = mat
    finally:
        layer.material_override = None
        for o, was in open_up:
            o.visible_shadow = was
        for o, was in lights:
            o.hide_render = was
        bpy.data.objects.remove(sun)
        for mat in made:
            bpy.data.materials.remove(mat)
        (scene.cycles.samples, scene.cycles.use_denoising, scene.world, view.view_transform, view.look, view.exposure,
         scene.render.film_transparent, scene.render.image_settings.color_mode, scene.cycles.diffuse_bounces) = saved
    k = max(out["sun"].shape[:2]) / 1280
    return {"albedo": out["albedo"][..., :3], "sun": out["sun"][..., 0], "solid": out["sun"][..., 3],
            "near": out["geometry"][..., 0], "ao": N.smoothstep(0.25, 0.95, N.blur(out["geometry"][..., 1], 1.6 * k)),
            "glow": out["glow"][..., 0] if glowing else None, "water": out["glow"][..., 1] if wet else None,
            "mirror_sky": out["skyglass"][..., 0] if wet else None,
            "lamp": out["lamp"][..., :3] / max(float(np.percentile(out["lamp"][..., :3].max(axis=2), 97)), 1e-3) if "lamp" in out else None}


def comic_layers(scene, cam, base, placed, report, i):
    """Colour render, albedo and mask passes, and Line Art ink for one comic shot."""
    files = {}
    scene.render.use_freestyle = False
    scene.render.film_transparent = False
    scene.render.image_settings.color_mode = "RGB"
    scene.render.filepath = files.setdefault("tone", str(base) + "-tone.png")
    bpy.ops.render.render(write_still=True)
    files.update(render_passes(scene, base, [o for p in placed for o in p["objs"]]))
    files["lines"] = str(base) + "-lines.png"
    files["flat"] = str(base) + "-flat.png"
    mask = N.luminance(read_png(files["mask"])[..., :3])
    try:
        objs = LA.setup(scene, [p["rig"].users_collection[0] for p in placed if p["rig"]])
        cov, n = LA.draw(scene, cam, objs, mask, seed=i)
        report.setdefault("lineArt", []).append({"shot": i, "strokes": n})
    except Exception as exc:  # Line Art unavailable: fall back to the cast silhouette only
        report["warnings"].append(f"Shot {i}: Line Art failed ({exc}); only character outlines were inked.")
        cov = N.silhouette(mask, 2.6 * max(mask.shape) / 1280)
    ink = N.np.zeros(cov.shape + (4,), dtype=N.np.float32)
    ink[..., 3] = cov
    write_png(files["lines"], ink)
    return files


# ---------------------------------------------------------------- clear view
def _blocked(scene, depsgraph, target, pos, is_cast):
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
            if obj is not None and is_cast(obj):
                step = (loc - origin).length + 0.02
                origin = origin + direction * step
                left -= step
                continue
            return True
    return False


def unblock_camera(scene, target, pos, is_cast, also=()):
    """Swing the camera around the target (and then pull it in) until nothing in the set
    (is_cast(obj) is True for characters, which never count) hides the subject (and the other points in `also`, e.g. every head in a two-shot).
    Returns the new position, or the original if no clear view is found."""
    depsgraph = bpy.context.evaluated_depsgraph_get()
    def blocked(cand):
        return any(_blocked(scene, depsgraph, t, cand, is_cast) for t in (target, *also))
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


def stylize(layers, passes, style, shot_kind, heads, seed):
    """Replace the shot's tone layer with the comic look; mask manhwa lines to the cast."""
    import shutil
    tone = Path(layers["tone"])
    plain = tone.with_name(tone.name.replace("-tone.png", "-render.png"))
    shutil.copyfile(tone, plain)
    lit = read_png(plain)[..., :3]
    albedo = read_png(passes["albedo"])[..., :3]
    mask = N.luminance(read_png(passes["mask"])[..., :3])
    h, w = mask.shape
    if style == "manhwa":
        art = N.manhwa_colour(lit, albedo, mask, shot=shot_kind)
    else:
        vis = [hd for hd in heads if hd.get("visible")]
        focus = (vis[0]["x"] * w, vis[0]["y"] * h) if vis else (w / 2, h * 0.4)
        art = N.manga_levels(lit, albedo, mask, shot_kind, focus, seed)
    write_png(tone, art)
    lines = read_png(layers["lines"]) if layers.get("lines") else None
    if lines is not None and (style == "manhwa" or shot_kind == "close"):
        lines[..., 3] *= N.line_mask(mask, 3.0 * max(h, w) / 1280)  # backgrounds stay soft / clean
        write_png(layers["lines"], lines)
    if lines is not None:  # preview: lines over the styled art
        rgb = art if art.ndim == 3 else N.np.dstack([art] * 3)
        a = lines[..., 3:4]
        write_png(layers["flat"], rgb * (1 - a) + lines[..., :3] * a)
    else:
        write_png(layers["flat"], art)
    return {"render": str(plain), **passes}


def room_bounds():
    floor = bpy.data.objects.get("Floor")
    if floor is None:
        return None
    bpy.context.view_layer.update()  # matrix_world is stale until the view layer updates
    xs = [(floor.matrix_world @ Vector(c)).x for c in floor.bound_box]
    ys = [(floor.matrix_world @ Vector(c)).y for c in floor.bound_box]
    return min(xs) + 0.35, max(xs) - 0.35, min(ys) + 0.35, max(ys) - 0.35


def head_positions(scene, cam, placed):
    """Where each character's head is in the frame: x, y from the top-left (0..1), for balloon tails."""
    from bpy_extras.object_utils import world_to_camera_view  # type: ignore
    scene.view_layers[0].update()
    out = []
    for p in placed:
        # head bone root is at the neck; a mannequin's points leave room for the hair the artist adds
        top, low = (0.13 * p["height"], 0.05 * p["height"]) if p.get("height") else (0.12, 0.03)
        v = world_to_camera_view(scene, cam, p["head"] + Vector((0, 0, top)))
        mouth = world_to_camera_view(scene, cam, p["head"] + Vector((0, 0, low)))
        visible = v.z > 0 and -0.05 <= v.x <= 1.05 and -0.05 <= v.y <= 1.05
        out.append({"name": p["name"], "x": round(v.x, 4), "y": round(1 - v.y, 4),
                    "mouthX": round(mouth.x, 4), "mouthY": round(1 - mouth.y, 4), "visible": bool(visible)})
    return out


def heads_in_frame(scene, cam, placed):
    """Every head as {x, y, r, ry, front}: centre and half size as shares of the frame, y down."""
    from bpy_extras.object_utils import world_to_camera_view  # type: ignore
    scene.view_layers[0].update()
    out = []
    side = cam.matrix_world.to_quaternion() @ Vector((1, 0, 0))
    ratio = scene.render.resolution_x / scene.render.resolution_y
    for p in placed:
        tall = p.get("height") or 1.7
        middle = p["head"] + Vector((0, 0, 0.075 * tall))
        a, b = world_to_camera_view(scene, cam, middle), world_to_camera_view(scene, cam, middle + side * 0.06 * tall)
        r = math.hypot(b.x - a.x, (b.y - a.y) / ratio)
        out.append({"x": a.x, "y": 1 - a.y, "r": r, "ry": r * ratio * 1.25, "front": a.z > 0})
    return out


def examine_framing(scene, cam, target, placed, main, tilt, clamp, is_cast):
    """Try small camera moves and keep the one that shows the cast best: nobody cut by the edge, no
    overlapping heads, nothing in front of a face. Returns what was wrong with the first framing."""
    start = cam.location.copy()
    rel = start - target
    graph = bpy.context.evaluated_depsgraph_get()
    best = first = None
    for k in (1.0, 1.12, 0.9, 1.25):
        for deg in (0, 8, -8, 15, -15, 22, -22, 30, -30):
            a = math.radians(deg)
            spot = clamp(target + Vector((rel.x * math.cos(a) - rel.y * math.sin(a), rel.x * math.sin(a) + rel.y * math.cos(a), rel.z)) * k)
            cam.location = spot
            aim(cam, target, tilt)
            heads = heads_in_frame(scene, cam, placed)
            cost, why = AC.frame_cost(heads, main)
            seen = [p["head"] + Vector((0, 0, 0.1)) for i, p in enumerate(placed) if i in main]
            if any(_blocked(scene, graph, t, spot, is_cast) for t in seen):
                cost, why = cost + 5, why + ["something stood in front of a face"]
            cost += abs(deg) / 45 + abs(k - 1) * 2
            first = first if first is not None else (cost, why)
            if best is None or cost < best[0] - 1e-6:
                best = (cost, spot, why)
    cam.location = best[1]
    aim(cam, target, tilt)
    return sorted(set(first[1]) - set(best[2])), sorted(set(best[2]))


def load_face(ch, report):
    """The artist's own front-view face for this character, ready to put on the mannequin; or None."""
    if not ch.get("face"):
        return None
    try:
        ink = FG.read(read_png(ch["face"]))
        at = FG.measure(ink)
        lines, fill, x0, y0 = FG.prepare(ink, at)
        return {"lines": lines, "fill": fill, "at": at, "x0": x0, "y0": y0}
    except Exception as exc:  # a plain mannequin is better than no page
        report["warnings"].append(f"The face drawing of {ch.get('name')} could not be used: {exc}. Its mannequin has a plain head.")
        return None


FACE_TURN = 62  # degrees off the front beyond which a front drawing would look squashed


def face_layer(scene, cam, p, scale, report, i):
    """(line coverage, head shape) of the artist's face on this mannequin, or None for a plain head."""
    art = p.get("drawing")
    if not art:
        return None
    np, s = N.np, p["skull"]
    to_cam = (cam.matrix_world.translation - s["c"]).normalized()
    flat = to_cam - s["up"] * to_cam.dot(s["up"])
    turn = math.degrees(flat.angle(s["fwd"])) if flat.length > 1e-4 else 90
    if turn > FACE_TURN:
        report["warnings"].append(f"shot {i}: {p['name']} is turned {turn:.0f} degrees away, too far for a front-view face; the head is plain there.")
        return None
    grid = FG.shell(art["lines"], art["at"], art["x0"], art["y0"], s["half"], turn)
    # the picture's right is the figure's left
    axes = np.array([-s["right"], s["fwd"], s["up"]], dtype=np.float64)
    pts = grid.reshape(-1, 3) @ axes + np.array(s["c"])
    screen, depth = LA.project(scene, cam, pts, scale)
    if (depth <= 0.05).any():
        return None
    screen, depth = screen.reshape(grid.shape[:2] + (2,)), depth.reshape(grid.shape[:2])
    across = float(np.ptp(screen[..., 0]))
    times = max(1, int(art["lines"].shape[1] / max(across, 1)))
    H, W = scene.render.resolution_y * scale, scene.render.resolution_x * scale
    return FG.warp(FG.shrink(art["lines"], times), FG.shrink(art["fill"], times), screen, depth, H, W)


def figure_light(scene, base, placed, sun):
    """The mannequins alone, as plain clay lit from the sun's side, but low enough to shape the front: (light 0..1, coverage 0..1)."""
    layer, np = bpy.context.view_layer, N.np
    mine = {o for p in placed for o in p["objs"]}
    others = [o for o in bpy.data.objects if o not in mine and o.type in {"MESH", "CURVE", "CURVES"} and not o.is_holdout]
    shadows = [(o, o.visible_shadow) for o in others]
    lights = [(o, o.hide_render) for o in bpy.data.objects if o.type == "LIGHT"]
    saved = (scene.cycles.samples, scene.cycles.use_denoising, scene.world, scene.view_settings.view_transform, scene.view_settings.exposure,
             scene.render.film_transparent, scene.render.image_settings.color_mode, scene.cycles.diffuse_bounces)
    clay = bpy.data.materials.new("BT_FigureClay")
    lamp = bpy.data.objects.new("BT_FigureSun", bpy.data.lights.new("BT_FigureSun", "SUN"))
    scene.collection.objects.link(lamp)
    try:
        for o, _ in lights:
            o.hide_render = True
        for o in others:
            o.is_holdout, o.visible_shadow = True, False
        for o in mine:
            o.visible_camera = o.visible_shadow = True
        lamp.data.energy, lamp.data.angle = 4.0, 0.02
        ahead = scene.camera.matrix_world.to_quaternion() @ Vector((0, 0, -1))
        side = Vector((sun.x, sun.y, 0)).normalized() + Vector((ahead.x, ahead.y, 0)).normalized() * 0.6
        lamp.rotation_euler = Vector((side.x, side.y, -0.9)).to_track_quat("-Z", "Y").to_euler()
        layer.material_override = clay
        scene.cycles.samples, scene.cycles.use_denoising, scene.world, scene.cycles.diffuse_bounces = 12, False, None, 0
        scene.view_settings.view_transform, scene.view_settings.exposure = "Raw", 0.0
        scene.render.film_transparent, scene.render.image_settings.color_mode = True, "RGBA"
        scene.render.filepath = str(base) + "-clay.png"
        bpy.ops.render.render(write_still=True)
        px = read_png(scene.render.filepath).copy()
        Path(scene.render.filepath).unlink(missing_ok=True)
    finally:
        layer.material_override = None
        for o, was in lights:
            o.hide_render = was
        for o, was in shadows:
            o.is_holdout, o.visible_shadow = False, was
        for o in mine:
            o.visible_camera = o.visible_shadow = False
        bpy.data.objects.remove(lamp)
        bpy.data.materials.remove(clay)
        (scene.cycles.samples, scene.cycles.use_denoising, scene.world, scene.view_settings.view_transform, scene.view_settings.exposure,
         scene.render.film_transparent, scene.render.image_settings.color_mode, scene.cycles.diffuse_bounces) = saved
    there = np.clip(px[..., 3], 0, 1)
    size = max(there.shape) / 1280  # an even edge between light and shade, without render grain
    even = N.blur(px[..., 0] * there, 3 * size) / np.maximum(N.blur(there, 3 * size), 0.05)
    return N.smoothstep(0.2, 0.27, even), there


GUIDE_COLOURS = [(96, 176, 255), (255, 150, 130), (120, 205, 140), (200, 150, 240), (240, 190, 90), (110, 200, 210)]
FACE_COLOUR = (70, 78, 96)
PLACE_COLOUR = (158, 172, 190)  # the place in the drawing file: light, so new ink reads on top


def pose_mannequins(placed, poses):
    """Stand a fresh mannequin, in this panel's pose, on every character's mark."""
    for p in placed:
        if p.get("col"):
            M.remove(p["col"])
        pose = poses.get(p["name"], "relaxed")
        p["pose"] = pose if pose in PO.POSES else "relaxed"
        p["col"], p["objs"], p["face"], p["skull"] = M.build(p["name"], p["height"], p["pose"], p["at"], p["facing"], p["build"])
        p["head"] = Vector(PO.to_world(PO.head_base(p["height"], p["pose"]), *p["at"], p["facing"]))
    bpy.context.view_layer.update()


def body_mask(scene, cam, placed, size=96):
    """Coarse picture (white = a mannequin is there), for covering the background behind line art."""
    from bpy_extras.object_utils import world_to_camera_view  # type: ignore
    W, H = scene.render.resolution_x, scene.render.resolution_y
    w, h = (size, max(1, round(size * H / W))) if W >= H else (max(1, round(size * W / H)), size)
    m = N.np.zeros((h + 2, w + 2), dtype=N.np.float32)
    for p in placed:
        for o in p["objs"]:
            for v in o.data.vertices:
                q = world_to_camera_view(scene, cam, o.matrix_world @ v.co)
                x, y = int(q.x * w + 1), int((1 - q.y) * h + 1)
                if q.z > 0 and 0 <= x < w + 2 and 0 <= y < h + 2:
                    m[y, x] = 1
    return (N.blur(m, 1.0) > 0.12).astype(N.np.float32)[1:-1, 1:-1]


def floor_shadow(scene, cam, placed, size=360, sun=None):
    """Coverage (h x w, 0..1) of the figures' shadows on the floor, falling away from the key light at a
    steep comic angle. Points hidden behind furniture are left out. Mannequins must be hidden."""
    from bpy_extras.object_utils import world_to_camera_view  # type: ignore
    key = bpy.data.objects.get("BT_ComicKey")
    W, H = scene.render.resolution_x, scene.render.resolution_y
    w, h = (size, max(1, round(size * H / W))) if W >= H else (max(1, round(size * W / H)), size)
    m = N.np.zeros((h, w), dtype=N.np.float32)
    graph = bpy.context.evaluated_depsgraph_get()
    eye = cam.matrix_world.translation
    for p in placed:
        x0, y0, z0 = p["at"]
        away = Vector((x0 - key.location.x, y0 - key.location.y, 0)) if key else Vector((0.5, 1, 0))
        away = sun if sun is not None else away.normalized() * 0.5  # metres of shadow for each metre of height
        for o in p["objs"]:
            for v in o.data.vertices:
                c = o.matrix_world @ v.co
                spot = Vector((c.x, c.y, z0 + 0.01)) + away * max(0.0, c.z - z0)
                q = world_to_camera_view(scene, cam, spot)
                x, y = int(q.x * w), int((1 - q.y) * h)
                if q.z <= 0 or not (0 <= x < w and 0 <= y < h) or m[y, x]:
                    continue
                ray = spot - eye
                hit, loc, *_ = scene.ray_cast(graph, eye, ray.normalized(), distance=ray.length - 0.05)
                if not hit:
                    m[y, x] = 1
    return N.smoothstep(0.1, 0.3, N.blur(m, 1.6))


def drawn_layers(scene, cam, base, placed, style, kind, report, i, loc, tod, look=None, heads=()):
    """A panel whose characters the artist draws: the finished background (tone + weighted line art,
    with the figures' shadows in it) and the layered drawing file with the posed mannequins."""
    import psd_writer
    np = N.np
    files = {}
    scene.render.film_transparent = False
    scene.render.image_settings.color_mode = "RGB"
    nobody = np.zeros((scene.render.resolution_y, scene.render.resolution_x), dtype=np.float32)
    sun = None
    if style == "manhwa":
        sun = comic_sun(loc)
        paint = paint_passes(scene, base, sun, tod, loc.interior)
    else:
        scene.render.filepath = str(base) + "-render.png"
        bpy.ops.render.render(write_still=True)
        files["render"] = scene.render.filepath
        passes = render_passes(scene, base, [])
        lit, albedo = read_png(files["render"])[..., :3], read_png(passes["albedo"])[..., :3]
        art, seen = AC.refine_ink(lambda g: N.manga_levels(np.clip(lit, 0, 1) ** g, albedo, nobody, "medium"), look, tod)
        shown = [p for p in heads if p["front"] and 0 < p["x"] < 1 and 0 < p["y"] < 1]
        if shown and MP.impact_lines(look, kind):
            hh, ww = nobody.shape
            art = np.where(N.focus_lines(hh, ww, shown[0]["x"] * ww, shown[0]["y"] * hh, i, 130, 0.42), np.float32(0), art)
            seen["added"] = "speed lines"
        report.setdefault("examined", []).append({"shot": i, **seen})
    # line art at twice the panel's size: that is the size the artist draws at
    place, figures = LA.setup_drawn(scene, [p["col"] for p in placed])
    for p in placed:
        p["col"].hide_viewport = True
    lines2, n = LA.draw(scene, cam, place, None, seed=i, scale=2)
    bpy.context.view_layer.update()
    small = floor_shadow(scene, cam, placed, sun=sun)
    ph, pw = nobody.shape
    shadow = small[np.ix_(np.arange(ph) * small.shape[0] // ph, np.arange(pw) * small.shape[1] // pw)]
    shadow = N.blur(shadow, max(1.0, max(ph, pw) / 500))
    if style == "manhwa":
        art = MP.paint(**paint, figures=shadow, mood=tod, look=look)
        ink_rgb = MP.ink_colour(art, paint["solid"], paint["near"])
        shown = [p for p in heads if p["front"] and 0 < p["x"] < 1 and 0 < p["y"] < 1]
        focus = (sum(p["x"] for p in shown) / len(shown), sum(p["y"] for p in shown) / len(shown)) if shown else (0.5, 0.45)
        flat_ink = N.halve(lines2)
        art, line_alpha, seen = AC.refine(art, flat_ink, shown, look, tod, focus)
        # lines follow the grade: always clearly darker than the paint they sit on
        ink_rgb = np.minimum(ink_rgb, N.blur(art, max(1.0, max(ph, pw) / 500)) * 0.5)
        if MP.impact_lines(look, kind):
            art = MP.add_impact(art, focus, seed=i)
            line_alpha = line_alpha * 0.6
            seen["added"] = "speed lines"
        report.setdefault("examined", []).append({"shot": i, **seen})
    else:  # dot tone, like the rest of the ink plan
        art = np.where((shadow > 0.5) & (art > 2 / 3), np.float32(2 / 3), art)
    files["tone"] = str(base) + "-tone.png"
    write_png(files["tone"], art)
    for p in placed:
        p["col"].hide_viewport = False
    guides, faces = [], []
    eye = np.array(cam.matrix_world.translation)
    for p, obj in zip(placed, figures):
        face = []
        for line in p["face"]:  # only the side of the head that the camera sees
            run = []
            for pt, normal in line + [(None, None)]:
                if pt is not None and float(np.dot(np.array(normal), eye - np.array(pt))) > 0:
                    run.append(tuple(pt))
                else:
                    if len(run) > 1:
                        face.append(np.array(run))
                    run = []
        mine = face_layer(scene, cam, p, 2, report, i)
        if mine:  # the artist's face replaces the plain head and its guide lines
            p["skull"]["obj"].hide_viewport = True
            bpy.context.view_layer.update()
            face = []
        cov = LA.draw(scene, cam, [obj], None, seed=i, scale=2, extra=face)[0]
        if mine:
            p["skull"]["obj"].hide_viewport = False
            cov = cov * (1 - mine[1])
        guides.append(cov)
        faces.append(mine)
    report.setdefault("lineArt", []).append({"shot": i, "strokes": n})
    ink = np.zeros(nobody.shape + (4,), dtype=np.float32)
    ink[..., 3] = N.halve(lines2)
    if style == "manhwa":  # coloured lines, as in webtoon backgrounds
        ink[..., :3], ink[..., 3] = ink_rgb, line_alpha
    files["lines"] = str(base) + "-lines.png"
    write_png(files["lines"], ink)

    files["figures"] = str(base) + "-figures.png"
    write_png(files["figures"], body_mask(scene, cam, placed))
    rgb = art if art.ndim == 3 else np.dstack([art] * 3)
    files["flat"] = str(base) + "-flat.png"
    write_png(files["flat"], rgb * (1 - ink[..., 3:4]) + ink[..., :3] * ink[..., 3:4])

    def layer(cov, colour):
        out = np.zeros(cov.shape + (4,), dtype=np.uint8)
        out[..., :3] = colour
        out[..., 3] = (np.clip(cov, 0, 1) * 255 + 0.5).astype(np.uint8)
        return out

    H, W = lines2.shape
    paper = np.full((H, W, 4), 255, dtype=np.uint8)
    colour = np.full((H, W, 4), 255, dtype=np.uint8)
    colour[..., :3] = (np.clip(rgb, 0, 1) * 255 + 0.5).astype(np.uint8).repeat(2, 0).repeat(2, 1)
    empty = np.zeros((H, W, 4), dtype=np.uint8)
    behind = np.ones_like(lines2)  # the place steps back behind the artist's face
    for f in faces:
        if f:
            behind = behind * (1 - 0.8 * f[1])
    layers = [{"name": "GUIDE Paper", "rgba": paper}, {"name": "GUIDE Background colour", "rgba": colour, "hidden": True},
              {"name": "GUIDE Background lines", "rgba": layer(lines2 * behind, PLACE_COLOUR)}]
    for k, (p, cov) in enumerate(zip(placed, guides)):
        layers.append({"name": "GUIDE Mannequin " + p["name"], "rgba": layer(cov, GUIDE_COLOURS[k % len(GUIDE_COLOURS)])})
        if faces[k]:
            layers.append({"name": "GUIDE Face " + p["name"], "rgba": layer(faces[k][0], FACE_COLOUR)})
    layers += [{"name": "Colour", "rgba": empty}, {"name": "Line art", "rgba": empty}]
    view = np.full((H, W, 3), 255, dtype=np.float32)
    for ly in layers[2:-2]:
        al = ly["rgba"][..., 3:4].astype(np.float32) / 255
        view = view * (1 - al) + ly["rgba"][..., :3] * al
    view = (view + 0.5).astype(np.uint8)
    files["drawing"] = str(base) + "-draw.psd"
    psd_writer.write_psd(files["drawing"], W, H, layers, view)
    files["guide"] = str(base) + "-guide.png"
    write_png(files["guide"], view.astype(np.float32) / 255)
    files["preview"] = str(base) + "-preview.png"
    write_png(files["preview"], stand_in(scene, base, placed, guides, faces, rgb * (1 - ink[..., 3:4]) + ink[..., :3] * ink[..., 3:4],
                                         comic_sun(loc), look, tod, style))
    return files


def stand_in(scene, base, placed, guides, faces, panel, sun, look, tod, style):
    """The panel with the plain mannequins standing in it, to judge the scene before anything is drawn."""
    np = N.np
    light, there = figure_light(scene, base, placed, sun)
    head = np.zeros_like(there)
    for f in faces:
        if f:
            head = np.maximum(head, N.halve(f[1]))
    # the drawn head is wider than the clay one: carry the light on into the hair and ears
    near = N.blur(there, 12)
    spread = N.blur(light * there, 12) / np.maximum(near, 1e-3)
    light = np.where(there > 0.5, light, np.clip(spread, 0, 1))
    there = np.maximum(there, head)
    if style == "manhwa":
        m = MP.MOODS[tod]
        grey = MP.TIME_LEVEL[tod]
        lit = (0.78 + 0.08 * np.array(m["lit"], dtype=np.float32)) * grey   # near-white paper with a breath of the scene's colour
        shade = (0.52 + 0.12 * np.array(m["shade"], dtype=np.float32)) * grey
        lit, shade = np.clip(lit, 0, 0.97), np.clip(shade, 0, 0.8)
    else:
        lit, shade = np.ones(3, dtype=np.float32), np.full(3, 0.8, dtype=np.float32)
    out = panel * (1 - there[..., None]) + (shade + (lit - shade) * light[..., None]) * there[..., None]
    for cov, f in zip(guides, faces):
        out = out * (1 - 0.75 * N.halve(cov)[..., None])
        if f:
            out = out * (1 - 0.94 * N.halve(f[0])[..., None])
    return np.clip(out, 0, 1).astype(np.float32)


def aim(cam, target, tilt=0.0):
    """Look at the target; tilt rolls the camera (degrees) for tense panels."""
    turn = (target - Vector(cam.location)).to_track_quat("-Z", "Y")
    if tilt:
        turn = turn @ Quaternion((0, 0, 1), math.radians(tilt))
    cam.rotation_euler = turn.to_euler()


def main():
    args = sys.argv[sys.argv.index("--") + 1:]
    cfg = json.loads(Path(args[0]).read_text(encoding="utf8"))
    out = Path(args[1])
    out.mkdir(parents=True, exist_ok=True)
    report = {"status": "running", "renders": [], "shots": [], "characters": [], "errors": [], "warnings": []}
    try:
        reset()
        preset = L.ALIASES.get(cfg.get("preset", "street"), cfg.get("preset", "street"))
        if preset not in L.LOCATIONS:
            raise ValueError(f"Unknown location '{preset}'. Available: {', '.join(L.LOCATIONS)}")
        tod = cfg.get("timeOfDay", "day") if cfg.get("timeOfDay") in SUN else "day"
        night = tod == "night"
        kit = S.Kit(random.Random(int(cfg.get("seed", 7))))
        loc = L.LOCATIONS[preset](kit, night)
        report.update({"location": preset, "timeOfDay": tod, "objects": kit.count, "notes": loc.notes})
        elev, strength, color = SUN[tod]
        if strength > 0:
            sun = bpy.data.objects.new("BT_Sun", bpy.data.lights.new("BT_Sun", "SUN"))
            sun.data.energy, sun.data.color = strength * (1.4 if loc.interior else 1.0), color
            sun.data.angle = math.radians(2)
            bpy.context.scene.collection.objects.link(sun)
            sun.rotation_euler = (math.radians(90 - elev), 0, math.radians(35 if not loc.interior else 160))
        elif not loc.interior:
            moon = bpy.data.objects.new("BT_Moon", bpy.data.lights.new("BT_Moon", "SUN"))
            moon.data.energy, moon.data.color = 0.15, (0.6, 0.7, 1.0)
            bpy.context.scene.collection.objects.link(moon)
            moon.rotation_euler = (math.radians(50), 0, math.radians(-30))
        report["sky"] = sky(tod, loc.interior)

        # characters: staged at the location's spots, on clear floor, facing the camera or each other
        chars = cfg.get("characters", []) or []
        cam_pos = Vector(loc.camera.get("pos", (0, -8, 1.7)))
        layout = stage_characters(loc, chars, cam_pos, cfg.get("staging", "conversation"))
        report["staging"] = cfg.get("staging", "conversation") if len(chars) > 1 else "single"
        placed = []
        drawn = bool(cfg.get("drawnCast"))  # manga / manhwa: the artist draws the characters
        for i, ch in enumerate(chars):
            if drawn:
                x, y, facing = layout[i]
                facing = float(ch["facing"]) if ch.get("facing") is not None else facing
                height = float(ch.get("height") or 1.7)
                z = floor_height(x, y)
                placed.append({"rig": None, "head": Vector((x, y, z + PO.NECK * height)), "facing": facing, "objs": [],
                               "name": ch.get("name") or f"Character {i + 1}", "at": (x, y, z), "height": height,
                               "build": ch.get("gender") or "male", "drawing": load_face(ch, report)})
                report["characters"].append({"name": ch.get("name"), "at": [round(x, 2), round(y, 2)], "facing": facing})
                continue
            try:
                rig, objs = append_character(ch["blend"], ch.get("name"))
            except Exception as exc:
                report["warnings"].append(f"Character {ch.get('name') or i}: {exc}")
                continue
            x, y, facing = layout[i]
            if ch.get("facing") is not None:
                facing = float(ch["facing"])
            rig.location = (0, 0, 0)
            low, _ = character_feet_and_head(rig, objs)
            rig.location = (x, y, floor_height(x, y) - low)
            rig.rotation_euler = (0, 0, math.radians(facing))
            _, head = character_feet_and_head(rig, objs)
            placed.append({"rig": rig, "head": head, "facing": facing, "name": ch.get("name") or f"Character {i + 1}",
                           "objs": objs})
            report["characters"].append({"name": ch.get("name"), "at": [round(x, 2), round(y, 2)], "facing": facing})

        scene = bpy.context.scene
        scene.render.engine = "CYCLES"
        scene.cycles.device = "CPU"
        scene.cycles.samples = {"draft": 24, "standard": 64, "high": 160, "maximum": 300}.get(cfg.get("quality"), 64)
        scene.cycles.use_denoising = True
        # exteriors in daylight are much brighter than rooms; keep them out of the white
        scene.view_settings.exposure = -1.0 if (not loc.interior and tod == "day") else 0.0
        scene.render.resolution_x = int(cfg.get("width", 1280))
        scene.render.resolution_y = int(cfg.get("height", 720))
        line_art = bool(cfg.get("lineArt"))
        style = cfg.get("style") if cfg.get("style") in ("manga", "manhwa") else None
        if style:
            line_art = True
            report["style"] = style
        hold = None
        if line_art and not style:  # plain line art: Freestyle; comic styles ink with Line Art below
            setup_lines(scene, max(1.0, scene.render.resolution_y / 600))
            hold = holdout_material()
        cam = bpy.data.objects.new("BT_Cam", bpy.data.cameras.new("BT_Cam"))
        scene.collection.objects.link(cam)
        scene.camera = cam
        bounds = room_bounds() if loc.interior or loc.enclosed else None

        def clamp(p):
            if not bounds:
                return p
            x0, x1, y0, y1 = bounds
            return Vector((min(max(p.x, x0), x1), min(max(p.y, y0 - 2.0), y1), p.z))  # front (-Y) is open

        # establishing shots: the default camera, swung around the focus by each angle
        base = Vector(loc.camera.get("pos", (0, -8, 1.7)))
        for i, yaw in enumerate(cfg.get("angles", [0]) or [], start=1):
            a = math.radians(float(yaw))
            rel = base - loc.focus
            rel = Vector((rel.x * math.cos(a) - rel.y * math.sin(a), rel.x * math.sin(a) + rel.y * math.cos(a), rel.z))
            cam.location = clamp(loc.focus + rel)
            cam.data.lens = loc.camera.get("lens", 24)
            aim(cam, loc.focus)
            path = out / f"bg-{i:02d}.png"
            scene.render.filepath = str(path)
            bpy.ops.render.render(write_still=True)
            report["renders"].append(str(path))

        # character shots
        for i, shot in enumerate(cfg.get("shots", []) or [], start=1):
            kind = shot.get("shot", "medium") if shot.get("shot") in SHOT_DISTANCE else "medium"
            if drawn and placed:
                pose_mannequins(placed, shot.get("poses") or {})
            if placed:
                tgt = placed[int(shot.get("target", 0) or 0) % len(placed)]
                if kind == "close":
                    target = tgt["head"] + Vector((0, 0, 0.02))
                elif kind == "medium":
                    target = tgt["head"] + Vector((0, 0, -0.2))  # head about a third down the frame, also in 16:9
                else:
                    target = tgt["head"] + Vector((0, 0, -0.7))
                facing = tgt["facing"]
                # two-shot: frame the midpoint of everyone for wide shots with several characters
                if kind == "wide" and len(placed) > 1 and shot.get("target") is None:
                    target = sum((p["head"] for p in placed), Vector()) / len(placed) + Vector((0, 0, -0.6))
            else:
                target, facing = loc.focus, 0.0
            # shoot from the location's open side (where the default camera is), swung by the shot's yaw;
            # for singles and close-ups, lean toward the character's face
            base_dir = facing_towards((target.x, target.y), cam_pos)
            if placed and kind == "close":
                diff = (facing - base_dir + 180) % 360 - 180
                base_dir += diff * 0.6
            yaw = math.radians(base_dir + float(shot.get("yaw", 15)))
            dist = SHOT_DISTANCE[kind]
            front = Vector((math.sin(yaw), -math.cos(yaw), 0))
            cam.location = clamp(target + front * dist + Vector((0, 0, ANGLE_HEIGHT.get(shot.get("angle", "eye"), 0.0) * (0.55 if drawn and kind == "close" else 1.0))))
            if placed:
                # poles, trees and walls must not hide the faces: swing the camera until they are clear
                cast_names = {o.name for p in placed for o in p["objs"]} | {p["rig"].name for p in placed if p["rig"]}
                heads = [p["head"] for p in placed] if kind == "wide" else []
                moved = unblock_camera(scene, target, cam.location.copy(), lambda o: o.name in cast_names, heads)
                if (moved - cam.location).length > 1e-4:
                    cam.location = clamp(moved)
                    report.setdefault("warnings", []).append(f"shot {i}: camera moved for a clear view")
            cam.data.lens = SHOT_LENS[kind]
            tilt = max(-15.0, min(15.0, float(shot.get("tilt") or 0)))
            aim(cam, target, tilt)
            if drawn and placed:
                main = set(range(len(placed))) if kind == "wide" else {placed.index(tgt)}
                fixed, left = examine_framing(scene, cam, target, placed, main, tilt, clamp, lambda o: o.name in cast_names)
                if fixed or left:
                    report.setdefault("framing", []).append({"shot": i, "fixed": fixed, "left": left})
            if style and placed:  # drawn comics keep one light side: the artist shades to match it
                comic_key_light(scene, target, cam.location, 1.0 if drawn or i % 2 else -1.0, bounds)
            path = out / f"shot-{i:02d}.png"
            entry = {"file": str(path), "shot": kind, "target": shot.get("target", 0),
                     "heads": head_positions(scene, cam, placed)}
            if drawn and placed:
                entry["cast"] = [{"name": p["name"], "pose": p["pose"]} for p in placed]
            if shot.get("line"):
                entry["line"] = shot["line"]
            if drawn and style:
                entry.update(drawn_layers(scene, cam, out / f"shot-{i:02d}", placed, style, kind, report, i, loc, tod, shot.get("look"), heads_in_frame(scene, cam, placed)))
                entry.update({"style": style, "file": entry["flat"]})
            elif line_art:  # separate layers for pages, Krita and Clip Studio: tone, lines, and lines-over-tone
                if style:
                    layers = comic_layers(scene, cam, out / f"shot-{i:02d}", placed, report, i)
                else:
                    layers = render_layers(scene, out / f"shot-{i:02d}", hold)
                if style:
                    try:
                        passes = {"albedo": layers.pop("albedo"), "mask": layers.pop("mask")}
                        entry.update(stylize(layers, passes, style, kind, entry["heads"],
                                             int(cfg.get("seed", 7)) + i))
                        entry["style"] = style
                    except Exception as exc:  # keep the plain layers rather than lose the shot
                        report["warnings"].append(f"Shot {i}: {style} styling failed ({exc}); kept the plain render.")
                entry.update(layers)
                entry["file"] = layers["flat"]
            else:
                scene.render.filepath = str(path)
                bpy.ops.render.render(write_still=True)
                entry.update({"tone": str(path), "flat": str(path), "lines": None})
            report["shots"].append(entry)

        bpy.ops.wm.save_as_mainfile(filepath=str(out / "scene.blend"), copy=True)
        report["blend"] = str(out / "scene.blend")
        report["status"] = "succeeded"
    except Exception as exc:
        report["status"] = "failed"
        report["errors"].append(f"{type(exc).__name__}: {exc}")
        report["traceback"] = traceback.format_exc()[-3000:]
    (out / "scene-report.json").write_text(json.dumps(report, indent=2), encoding="utf8")
    print("SCENE_STATUS=" + report["status"])


if __name__ == "__main__":
    main()
