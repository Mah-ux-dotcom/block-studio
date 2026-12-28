"""Build a location, place characters in it and render shots (runs inside Blender).

blender --background --python scene_builder.py -- <scene.json> <output_dir>

scene.json:
  {"preset": "street|park|bedroom|living_room|kitchen|classroom|office|cafe|shop|hallway",
   "timeOfDay": "day|dusk|night", "quality": "standard", "width": 1280, "height": 720,
   "seed": 7, "lineArt": false, "style": "manga|manhwa|null",
   "angles": [0, 45],                       # establishing shots around the location
   "characters": [{"blend": "<built character .blend>", "name": "Mara", "spot": 0, "facing": null}],
   "shots": [{"shot": "wide|medium|close", "target": 0, "yaw": 20, "angle": "eye|low|high"}]}  # yaw: not for close-ups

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
from mathutils import Vector  # type: ignore

import lineart as LA  # noqa: E402
import mannequin as MQ  # noqa: E402
import mannequin_logic as ML  # noqa: E402
import npr_logic as N  # noqa: E402
import pose_logic as PL  # noqa: E402
import set_library as S  # noqa: E402
import set_locations as L  # noqa: E402
import shot_logic as SL  # noqa: E402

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


def comic_key_light(scene, target, cam_loc, side=1.0):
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
        objs = LA.setup(scene, [p["rig"].users_collection[0] for p in placed])
        cov, n = LA.draw(scene, cam, objs, mask, seed=i)
        report.setdefault("lineArt", []).append({"shot": i, "strokes": n})
    except Exception as exc:  # Line Art unavailable: fall back to the cast silhouette only
        report["warnings"].append(f"Shot {i}: Line Art failed ({exc}); only character outlines were inked.")
        cov = N.silhouette(mask, 2.6 * max(mask.shape) / 1280)
    ink = N.np.zeros(cov.shape + (4,), dtype=N.np.float32)
    ink[..., 3] = cov
    write_png(files["lines"], ink)
    return files


def drawing_layers(scene, cam, base, placed, target, style, report, i, seed):
    """Layers for an artist who draws the characters: the finished background and its ink lines without
    any figure, and the mannequins alone (cut where the set hides them)."""
    files = {"tone": str(base) + "-tone.png", "lines": str(base) + "-lines.png", "flat": str(base) + "-flat.png",
             "render": str(base) + "-render.png", "mannequin": str(base) + "-mannequin.png"}
    figures = [o for p in placed for o in p["objs"]]
    objs = LA.setup(scene, [p["rig"].users_collection[0] for p in placed])
    for o in figures:
        o.hide_render = o.hide_viewport = True
    scene.render.film_transparent = False
    scene.render.image_settings.color_mode = "RGB"
    scene.render.filepath = files["render"]
    bpy.ops.render.render(write_still=True)
    passes = render_passes(scene, base, figures)
    files["albedo"], files["mask"] = passes["albedo"], passes["mask"]
    lit, albedo = read_png(files["render"])[..., :3], read_png(files["albedo"])[..., :3]
    art = N.background(lit, albedo, style, seed)
    write_png(files["tone"], art)
    cov, n = LA.draw(scene, cam, objs[2:], None, seed=i)
    report.setdefault("lineArt", []).append({"shot": i, "strokes": n})
    ink = N.np.zeros(cov.shape + (4,), dtype=N.np.float32)
    ink[..., 3] = cov
    write_png(files["lines"], ink)
    # the figures alone, in their own light; the set only cuts them
    for o in figures:
        o.hide_render = o.hide_viewport = False
    others = [o for o in bpy.data.objects if o.type in {"MESH", "CURVE", "CURVES", "FONT"} and o not in figures and not o.hide_render]
    lights = [o for o in bpy.data.objects if o.type == "LIGHT" and not o.hide_render]
    key = bpy.data.objects.get("BT_FigureKey") or bpy.data.objects.new("BT_FigureKey", bpy.data.lights.new("BT_FigureKey", "SUN"))
    if key.name not in scene.collection.objects:
        scene.collection.objects.link(key)
    key.data.energy, key.data.use_shadow = 2.6, False
    key.rotation_euler = (cam.matrix_world.to_3x3() @ Vector((-0.55, 0.75, 0.6))).to_track_quat("Z", "Y").to_euler()
    old_world, saved = scene.world, (scene.view_settings.view_transform, scene.view_settings.look, scene.view_settings.exposure)
    fill = bpy.data.worlds.get("BT_FigureFill") or bpy.data.worlds.new("BT_FigureFill")
    fill.use_nodes = True
    next(n_ for n_ in fill.node_tree.nodes if n_.type == "BACKGROUND").inputs["Color"].default_value = (0.42, 0.42, 0.46, 1)
    try:
        for o in others:
            o.is_holdout = True
        for o in lights:
            o.hide_render = True
        key.hide_render = False
        scene.world = fill
        scene.view_settings.view_transform, scene.view_settings.exposure = "Standard", 0.0
        try:
            scene.view_settings.look = "None"
        except TypeError:
            pass
        scene.render.film_transparent = True
        scene.render.image_settings.color_mode = "RGBA"
        scene.render.filepath = files["mannequin"]
        bpy.ops.render.render(write_still=True)
    finally:
        for o in others:
            o.is_holdout = False
        for o in lights:
            o.hide_render = False
        key.hide_render = True
        scene.world = old_world
        scene.view_settings.view_transform, scene.view_settings.look, scene.view_settings.exposure = saved
        scene.render.film_transparent = False
        scene.render.image_settings.color_mode = "RGB"
    fig = read_png(files["mannequin"])
    edge = N.silhouette(fig[..., 3], 2.2 * max(cov.shape) / 1280)[..., None]
    a = N.np.maximum(fig[..., 3:4], edge)
    fig = N.np.dstack([fig[..., :3] * (1 - edge) + N.np.array([0.10, 0.14, 0.32], dtype=N.np.float32) * edge, a])
    write_png(files["mannequin"], fig)
    rgb = art if art.ndim == 3 else N.np.dstack([art] * 3)
    rgb = rgb * (1 - ink[..., 3:4])
    write_png(files["flat"], rgb * (1 - a) + fig[..., :3] * a)
    try:  # per figure: where it shows and its pose, for the AI to draw the character there
        files["figures"] = figure_layers(scene, cam, base, placed)
    except Exception as exc:  # the drawing layers above are still good
        report.setdefault("warnings", []).append(f"Shot {i}: figure masks and poses failed ({exc}).")
    return files


def figure_layers(scene, cam, base, placed):
    """For the AI character pass: per figure, a mask of where it shows (cut by the set and by the
    other figures) and its pose as an OpenPose picture, both the size of the shot."""
    from bpy_extras.object_utils import world_to_camera_view  # type: ignore
    W, H = scene.render.resolution_x, scene.render.resolution_y
    mats = {sl.material for o in bpy.data.objects if o.type in {"MESH", "CURVES", "CURVE"} and not o.hide_render
            for sl in o.material_slots if sl.material}
    saved = (scene.cycles.samples, scene.cycles.use_denoising, scene.world, scene.render.film_transparent,
             scene.view_settings.view_transform, scene.view_settings.look, scene.view_settings.exposure)
    out = []
    try:
        scene.cycles.samples, scene.cycles.use_denoising, scene.world = 4, False, None
        scene.render.film_transparent = False
        scene.view_settings.view_transform, scene.view_settings.exposure = "Standard", 0.0
        try:
            scene.view_settings.look = "None"
        except TypeError:
            pass
        for k, p in enumerate(placed):
            own = {sl.material for o in p["objs"] for sl in o.material_slots if sl.material}
            undo = swap_emission(mats, lambda m, own=own: (1, 1, 1, 1) if m in own else (0, 0, 0, 1))
            mask = f"{base}-figure-{k + 1}-mask.png"
            try:
                scene.render.filepath = mask
                bpy.ops.render.render(write_still=True)
            finally:
                restore_materials(undo)
            m = read_png(mask)[..., 0] > 0.5
            cover = float(m.mean())
            ys, xs = N.np.nonzero(m)
            box = [int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1] if len(xs) else None
            # the pose: bone joints, and the face from the head bone (eyes and ears only where seen)
            rig = p["rig"]
            world = {}
            for name, bone in PL.BONE_JOINTS.items():
                pb = rig.pose.bones.get(bone)
                if pb:
                    world[name] = rig.matrix_world @ pb.head
            hb = rig.pose.bones.get("head")
            if hb and p.get("dims"):
                height, hw, hd, hh = p["dims"]
                move = rig.matrix_world @ hb.matrix @ hb.bone.matrix_local.inverted()
                face = {n: move @ Vector(v) for n, v in PL.face_points(height, hw, hd, hh).items()}
                centre = face.pop("centre")
                world.update(PL.visible_face(face, centre, cam.location))
            neck = PL.neck_point(world)
            if neck is not None:
                world["neck"] = Vector(neck)
            joints = {}
            for name, v in world.items():
                c = world_to_camera_view(scene, cam, Vector(v))
                if c.z > 0:
                    joints[name] = (c.x * W, (1 - c.y) * H)
            joints = PL.in_frame(joints, W, H)
            pose = f"{base}-figure-{k + 1}-pose.png"
            write_png(pose, N.np.asarray(PL.draw(H, W, [joints]), dtype=N.np.float32) / 255.0)
            out.append({"name": p["name"], "mask": mask, "pose": pose, "coverage": round(cover, 4), "box": box,
                        "joints": {n: [round(x, 1), round(y, 1)] for n, (x, y) in joints.items()}})
    finally:
        (scene.cycles.samples, scene.cycles.use_denoising, scene.world, scene.render.film_transparent,
         scene.view_settings.view_transform, scene.view_settings.look, scene.view_settings.exposure) = saved
    return out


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
        v = world_to_camera_view(scene, cam, p["head"] + Vector((0, 0, 0.12)))  # head bone root is at the neck
        mouth = world_to_camera_view(scene, cam, p["head"] + Vector((0, 0, 0.03)))
        visible = v.z > 0 and -0.05 <= v.x <= 1.05 and -0.05 <= v.y <= 1.05
        out.append({"name": p["name"], "x": round(v.x, 4), "y": round(1 - v.y, 4),
                    "mouthX": round(mouth.x, 4), "mouthY": round(1 - mouth.y, 4), "visible": bool(visible)})
    return out


def aim(cam, target):
    cam.rotation_euler = (target - Vector(cam.location)).to_track_quat("-Z", "Y").to_euler()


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
        mannequins = cfg.get("figures") == "mannequin"  # stand-ins: the artist draws the characters
        report["figures"] = "mannequin" if mannequins else "character"
        for i, ch in enumerate(chars):
            try:
                if mannequins:
                    rig, objs = MQ.build(ch.get("name") or f"Character {i + 1}", float(ch.get("height") or 1.7),
                                         ch.get("gender") or "unspecified", float(ch.get("age") or 25), i)
                    MQ.pose(rig, ch.get("pose") or "relaxed")
                else:
                    rig, objs = append_character(ch["blend"], ch.get("name"))
            except Exception as exc:
                report["warnings"].append(f"Character {ch.get('name') or i}: {exc}")
                continue
            x, y, facing = layout[i]
            if ch.get("facing") is not None:
                facing = float(ch["facing"])
            rig.location = (0, 0, 0)
            low, _ = character_feet_and_head(rig, objs)
            floor = floor_height(x, y)
            rig.location = (x, y, floor - low)
            rig.rotation_euler = (0, 0, math.radians(facing))
            _, head = character_feet_and_head(rig, objs)
            dims = None
            if mannequins:
                hgt = float(ch.get("height") or 1.7)
                dims = (hgt, *ML.joints(hgt, ch.get("gender") or "unspecified", float(ch.get("age") or 25))[1])
            placed.append({"rig": rig, "head": head, "facing": facing, "name": ch.get("name") or f"Character {i + 1}",
                           "objs": objs, "pose": ch.get("pose"), "floor": floor, "dims": dims})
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
        bounds = room_bounds() if loc.interior else None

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
            if mannequins:  # act the shot's line, unless a pose was asked for
                said = shot.get("line") or {}
                for p in placed:
                    want = (shot.get("poses") or {}).get(p["name"]) or p["pose"] or ML.pose_for(said.get("text"), said.get("speaker") == p["name"])
                    right = Vector((math.cos(math.radians(p["facing"])), math.sin(math.radians(p["facing"])), 0))
                    MQ.pose(p["rig"], want, mirror=right.dot(cam_pos - p["rig"].location) > 0)  # gesture on the open side
                    low, _ = character_feet_and_head(p["rig"], p["objs"])
                    p["rig"].location.z += p["floor"] - low
                    _, p["head"] = character_feet_and_head(p["rig"], p["objs"])
            if placed:
                tgt = placed[int(shot.get("target", 0) or 0) % len(placed)]
                if kind == "close":
                    target = tgt["head"] + Vector((0, 0, 0.02))
                elif kind == "medium":
                    target = tgt["head"] + Vector((0, 0, -0.2))  # head about a third down the frame, also in 16:9
                else:
                    target = tgt["head"] + Vector((0, 0, -0.7))
                if mannequins and kind != "wide":  # room above the head for hair and the balloon
                    target = target + Vector((0, 0, 0.17 if kind == "close" else 0.30))
                facing = tgt["facing"]
                # two-shot: frame the midpoint of everyone for wide shots with several characters
                if kind == "wide" and len(placed) > 1 and shot.get("target") is None:
                    target = sum((p["head"] for p in placed), Vector()) / len(placed) + Vector((0, 0, -0.6))
            else:
                target, facing = loc.focus, 0.0
            # shoot from the location's open side (where the default camera is), swung by the shot's yaw;
            # close-ups: in front of the character's face, turned a little toward that open side
            base_dir = facing_towards((target.x, target.y), cam_pos)
            if placed and kind == "close":  # three-quarter view of the face (shot_logic)
                yaw = math.radians(SL.close_up_yaw(facing, base_dir))
            else:
                yaw = math.radians(base_dir + float(shot.get("yaw", 15)))
            dist = SHOT_DISTANCE[kind] * (1.45 if mannequins and kind == "close" else 1.0)
            front = Vector((math.sin(yaw), -math.cos(yaw), 0))
            cam.location = clamp(target + front * dist + Vector((0, 0, ANGLE_HEIGHT.get(shot.get("angle", "eye"), 0.0))))
            if placed:
                # poles, trees and walls must not hide the faces: swing the camera until they are clear
                cast_names = {o.name for p in placed for o in p["objs"]} | {p["rig"].name for p in placed}
                heads = [p["head"] for p in placed] if kind == "wide" else []
                moved = unblock_camera(scene, target, cam.location.copy(), lambda o: o.name in cast_names, heads)
                if (moved - cam.location).length > 1e-4:
                    cam.location = clamp(moved)
                    report.setdefault("warnings", []).append(f"shot {i}: camera moved for a clear view")
            cam.data.lens = SHOT_LENS[kind]
            aim(cam, target)
            if style and placed and not mannequins:
                comic_key_light(scene, target, cam.location, 1.0 if i % 2 else -1.0)
            path = out / f"shot-{i:02d}.png"
            entry = {"file": str(path), "shot": kind, "target": shot.get("target", 0),
                     "heads": head_positions(scene, cam, placed)}
            if shot.get("line"):
                entry["line"] = shot["line"]
            if mannequins and placed:
                entry.update(drawing_layers(scene, cam, out / f"shot-{i:02d}", placed, target, style, report, i,
                                            int(cfg.get("seed", 7)) + i))
                entry["file"] = entry["flat"]
                if style:
                    entry["style"] = style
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
