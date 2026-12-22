"""Build a location, place characters in it and render shots (runs inside Blender).

blender --background --python scene_builder.py -- <scene.json> <output_dir>

scene.json:
  {"preset": "street|park|bedroom|living_room|kitchen|classroom|office|cafe|shop|hallway",
   "timeOfDay": "day|dusk|night", "quality": "standard", "width": 1280, "height": 720,
   "seed": 7, "lineArt": false, "style": "manga|manhwa|null",
   "angles": [0, 45],                       # establishing shots around the location
   "characters": [{"blend": "<built character .blend>", "name": "Mara", "spot": 0, "facing": null}],
   "crowd": [{"blend": "<built extra .blend>", "name": "Inmate"}],   # extras: guards, inmates, onlookers
   "shots": [{"shot": "wide|full|medium|close", "target": 0, "yaw": 20, "angle": "eye|low|high",
              "poses": [{"target": 0, "pose": "clap"}],                 # poses.SHOT_POSES, this shot only
              "crowd": [{"source": 0, "count": 10, "pose": "cheer"}]}]}  # extras in this shot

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
import npr_logic as N  # noqa: E402
import set_library as S  # noqa: E402
import set_locations as L  # noqa: E402
import set_import as SI  # noqa: E402
import poses as PZ  # noqa: E402

SUN = {"day": (55, 3.5, (1.0, 0.97, 0.92)), "dusk": (6, 2.0, (1.0, 0.55, 0.3)), "night": (-10, 0.0, (0.4, 0.5, 1.0))}
SHOT_DISTANCE = {"wide": 4.2, "full": 3.2, "medium": 2.0, "close": 0.95}
SHOT_LENS = {"wide": 24, "full": 35, "medium": 35, "close": 50}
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
    if n == 2 and len(loc.spots) >= 2:
        # a location's first two spots are its talking pair (a cell, a booth): use their spacing and line
        a, b = Vector(loc.spots[0][:2] + (0,)), Vector(loc.spots[1][:2] + (0,))
        if 0.8 <= (b - a).length <= 3.0:
            centre, gap = (a + b) / 2, min(max((b - a).length, 0.9), 1.4)
            line = (b - a).normalized()
            across = line if line.dot(across) >= 0 else -line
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


FORM_FILL = 0.3   # the set's own lamps in the form pass, against the camera-placed comic key


def swap_clay(materials, grey=0.8):
    """Point each material's output at a plain grey diffuse (same undo as swap_emission): the scene's
    light on the bare form, whatever colour the surface is."""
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
        d = nt.nodes.new("ShaderNodeBsdfDiffuse")
        d.inputs["Color"].default_value = (grey, grey, grey, 1)
        nt.links.new(d.outputs[0], out.inputs["Surface"])
        undo.append((nt, out, d, old, old_vol))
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


def key_side(placed, shot, target, cam_loc, i):
    """Which side of the camera the comic key goes: the side the target character faces toward, so
    the face and the front of the body are in the light (in a 3/4 view a key on the far side would
    leave the whole visible figure in shadow). Straight-on shots alternate from shot to shot."""
    k = shot.get("target", 0)
    p = placed[k] if isinstance(k, int) and 0 <= k < len(placed) else (placed[0] if placed else None)
    if p is not None and p.get("rig") is not None:
        f = p["rig"].matrix_world.to_3x3() @ Vector((0, -1, 0))      # the rig's forward
        to_cam = Vector((cam_loc.x - target.x, cam_loc.y - target.y, 0))
        if f.length > 1e-6 and to_cam.length > 1e-6:
            f.z = 0
            c = to_cam.normalized().cross(f.normalized()).z
            if abs(c) > 0.2:
                return 1.0 if c > 0 else -1.0
    return 1.0 if i % 2 else -1.0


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


ID_COLOURS = [(1, 0, 0, 1), (0, 1, 0, 1), (0, 0, 1, 1), (1, 1, 0, 1), (1, 0, 1, 1), (0, 1, 1, 1)]


def render_passes(scene, base, char_objs, placed=None):
    """Albedo (each material's own colour, unlit) and character-mask renders for comic styles; with
    `placed`, also one mask per character (an ID render: each character's materials in its own colour),
    so each character has a selection of their own in Krita and Clip Studio."""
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
        # form: the characters in plain grey under the shot's lamps, without the sky dome. Their 3D
        # shading with no colour in it, so a black shirt or dark skin turns from the light like any
        # other surface (colour divided by albedo breaks down on dark materials). The sky is left out
        # because shadow in a drawing follows the key light's direction (the terminator and cast
        # shadows); ambient sky light from every side only adds soft gradients that thresholds would
        # cut into contour bands.
        # Written as float EXR: daylight is far brighter than 1.0 and an 8-bit file clips every lit
        # surface to white, which flattens the form. stylize() turns it into the normalised -form.png.
        # The comic key (placed from the camera) decides the drawn shadows; the set's own lamps
        # (a world-fixed sun) become fill, so a figure turned away from the sun is not drawn as one
        # flat shadow shape.
        undo = swap_clay(cast)
        fmt = (scene.render.image_settings.file_format, scene.render.image_settings.color_depth)
        fill = [(o.data, o.data.energy) for o in scene.objects
                if o.type == "LIGHT" and not o.name.startswith("BT_Comic") and bpy.data.objects.get("BT_ComicKey")]
        for light, e in fill:
            light.energy = e * FORM_FILL
        try:
            scene.cycles.samples, scene.cycles.use_denoising = 32, True   # the accents read fine detail
            scene.render.image_settings.file_format = "OPEN_EXR"
            scene.render.image_settings.color_depth = "16"
            scene.render.filepath = files.setdefault("form", str(base) + "-form.exr")
            bpy.ops.render.render(write_still=True)
        finally:
            restore_materials(undo)
            scene.cycles.samples, scene.cycles.use_denoising = 8, False
            for light, e in fill:
                light.energy = e
            scene.render.image_settings.file_format = fmt[0]
            if fmt[0] == "PNG":
                scene.render.image_settings.color_depth = fmt[1]
        undo = swap_emission(mats, lambda m: (1, 1, 1, 1) if m in cast else (0, 0, 0, 1))
        try:
            scene.render.filepath = files.setdefault("mask", str(base) + "-mask.png")
            bpy.ops.render.render(write_still=True)
        finally:
            restore_materials(undo)
        if placed and len(placed) <= len(ID_COLOURS):
            owner, skin = {}, set()
            for k, p in enumerate(placed):
                meshes = [o for o in p["objs"] if o.type == "MESH"]
                body = max(meshes, key=lambda o: len(o.data.vertices), default=None)
                for o in p["objs"]:
                    for sl in o.material_slots:
                        if sl.material and sl.material not in owner:
                            owner[sl.material] = k
                            if "skin" in sl.material.name.lower():
                                skin.add(sl.material)
                if body is not None and not any(owner.get(m) == k for m in skin) and body.material_slots:
                    skin.add(body.material_slots[0].material)  # MPFB skins are the body's first material

            def id_colour(m):
                if m not in owner:
                    return (0, 0, 0, 1)
                c = ID_COLOURS[owner[m]]
                return (c[0] * 0.25, c[1] * 0.25, c[2] * 0.25, 1) if m in skin else c
            undo = swap_emission(mats, id_colour)
            try:
                ids_path = str(base) + "-ids.png"
                scene.render.filepath = ids_path
                bpy.ops.render.render(write_still=True)
            finally:
                restore_materials(undo)
            # hair pass: each character's hair (scalp cards, length shell, strands) white, all else black
            hair_mats = {sl.material for p in placed for o in p["objs"] if o.name.startswith("BT_Hair")
                         for sl in o.material_slots if sl.material}
            hair_px = None
            if hair_mats:
                undo = swap_emission(mats, lambda m: (1, 1, 1, 1) if m in hair_mats else (0, 0, 0, 1))
                try:
                    hair_path = str(base) + "-hair.png"
                    scene.render.filepath = hair_path
                    bpy.ops.render.render(write_still=True)
                finally:
                    restore_materials(undo)
                hair_px = read_png(hair_path)[..., :3].max(-1) > 0.5
            ids = read_png(ids_path)[..., :3]
            peak = ids.max(-1)
            hue = ids / N.np.maximum(peak, 1e-4)[..., None]
            on = peak > 0.12
            dim = peak < 0.8  # skin (the full ID colour reads 1.0, a quarter reads ~0.25-0.54)
            files["masks"] = []
            for k, p in enumerate(placed):
                col = N.np.array(ID_COLOURS[k][:3], dtype=N.np.float32)
                m = (N.np.abs(hue - col).sum(-1) < 0.5) & on
                # skin pixels are whole: every neighbour is on this character and none is the full ID
                # colour (that drops the dim anti-aliased fringes of hair strands)
                pad_on = N.np.pad(m, 1)
                pad_full = N.np.pad(m & ~dim, 1)
                h, w = m.shape
                inside = N.np.ones_like(m)
                near_full = N.np.zeros_like(m)
                for dy in range(3):
                    for dx in range(3):
                        inside &= pad_on[dy:dy + h, dx:dx + w]
                        near_full |= pad_full[dy:dy + h, dx:dx + w]
                sk = m & dim & inside & ~near_full
                path, spath = str(base) + f"-mask-{k + 1}.png", str(base) + f"-skin-{k + 1}.png"
                for f, a in ((path, m), (spath, sk)):
                    a = a.astype(N.np.float32)
                    write_png(f, N.np.dstack([a, a, a]))
                entry = {"name": p["name"], "file": path, "skin": spath, "coverage": round(float(m.mean()), 4)}
                if hair_px is not None and (hair_px & m).any():
                    hpath = str(base) + f"-hair-{k + 1}.png"
                    a = (hair_px & m & ~sk).astype(N.np.float32)
                    write_png(hpath, N.np.dstack([a, a, a]))
                    entry["hair"] = hpath
                files["masks"].append(entry)
    finally:
        (scene.cycles.samples, scene.cycles.use_denoising, scene.render.use_freestyle, scene.world,
         scene.view_settings.view_transform, scene.view_settings.look, scene.view_settings.exposure) = saved
    return files


def comic_layers(scene, cam, base, placed, report, i, cast_all=None):
    """Colour render, albedo and mask passes, and Line Art ink for one comic shot."""
    import time
    t0 = time.perf_counter()
    files = {}
    scene.render.use_freestyle = False
    scene.render.film_transparent = False
    scene.render.image_settings.color_mode = "RGB"
    scene.render.filepath = files.setdefault("tone", str(base) + "-tone.png")
    bpy.ops.render.render(write_still=True)
    t1 = time.perf_counter()
    files.update(render_passes(scene, base, [o for p in placed for o in p["objs"]], placed))
    t2 = time.perf_counter()
    files["lines"] = str(base) + "-lines.png"
    files["flat"] = str(base) + "-flat.png"
    mask = N.luminance(read_png(files["mask"])[..., :3])
    try:
        objs = LA.setup(scene, [p["rig"].users_collection[0] for p in (cast_all or placed)])
        vec = []
        cov, n, hair_cov = LA.draw(scene, cam, objs, mask, seed=i, keep=vec)
        # drawn anatomy: muscle separations placed on the 3D body by its bones (the mesh itself is smooth)
        try:
            import muscle_lines as MU
            mus, mus_shadow, mn = MU.draw(scene, cam, keep=vec)
            if mn:
                ml = N.np.zeros(mus.shape + (4,), dtype=N.np.float32)
                ml[..., 0] = mus_shadow   # red: the separations that cast a cel shadow
                ml[..., 3] = mus
                files["muscleLines"] = str(base) + "-muscles.png"
                write_png(files["muscleLines"], ml)
                cov = N.np.maximum(cov, mus)
            report.setdefault("muscleLines", []).append({"shot": i, "strokes": mn})
        except Exception as exc:  # a refinement: the outline and creases still carry the figure
            report["warnings"].append(f"Shot {i}: muscle lines skipped ({exc}).")
        if vec:  # the same strokes as editable vectors (placed on the page later, like the panel art)
            files["strokes"] = str(base) + "-strokes.json"
            with open(files["strokes"], "w") as fh:
                json.dump({"width": scene.render.resolution_x, "height": scene.render.resolution_y, "strokes": vec}, fh)
        report.setdefault("lineArt", []).append({"shot": i, "strokes": n})
        if hair_cov.max() > 0:
            hl = N.np.zeros(hair_cov.shape + (4,), dtype=N.np.float32)
            hl[..., 3] = hair_cov
            files["hairLines"] = str(base) + "-hairlines.png"
            write_png(files["hairLines"], hl)
    except Exception as exc:  # Line Art unavailable: fall back to the cast silhouette only
        report["warnings"].append(f"Shot {i}: Line Art failed ({exc}); only character outlines were inked.")
        cov = N.silhouette(mask, 2.6 * max(mask.shape) / 1280)
    ink = N.np.zeros(cov.shape + (4,), dtype=N.np.float32)
    ink[..., 3] = cov
    write_png(files["lines"], ink)
    report.setdefault("timings", []).append({"shot": i, "colour_s": round(t1 - t0, 1), "passes_s": round(t2 - t1, 1),
                                             "lines_s": round(time.perf_counter() - t2, 1)})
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


def fit_figure(objs, yaw_dir, lens, w, h, margin=1.12):
    """(target, distance) that frames a posed figure head to feet and hand to hand, seen from the
    horizontal direction yaw_dir: its evaluated bounds are measured across and up the view."""
    dg = bpy.context.evaluated_depsgraph_get()
    pts = []
    for o in objs:
        if o.type != "MESH" or not o.visible_get():
            continue
        ev = o.evaluated_get(dg)
        pts += [ev.matrix_world @ Vector(c) for c in ev.bound_box]
    if not pts:
        return None, SHOT_DISTANCE["full"]
    side = Vector((math.cos(yaw_dir), math.sin(yaw_dir), 0))      # across the view
    xs = [p.dot(side) for p in pts]
    zs = [p.z for p in pts]
    c = sum(pts, Vector()) / len(pts)
    target = c - side * c.dot(side) + side * ((max(xs) + min(xs)) / 2)
    target.z = (max(zs) + min(zs)) / 2
    half_w, half_h = (max(xs) - min(xs)) / 2, (max(zs) - min(zs)) / 2
    sensor = 36.0                                        # Blender fits the sensor to the longer side
    fov_long = 2 * math.atan(sensor / 2 / lens)
    aspect = w / h
    fov_w = fov_long if aspect >= 1 else 2 * math.atan(math.tan(fov_long / 2) * aspect)
    fov_h = fov_long if aspect < 1 else 2 * math.atan(math.tan(fov_long / 2) / aspect)
    depth = max((p - c).length for p in pts) * 0.5       # the figure's own depth toward the camera
    dist = max(half_w / math.tan(fov_w / 2), half_h / math.tan(fov_h / 2)) * margin + depth
    return target, dist


def stylize(layers, passes, style, shot_kind, heads, seed, figures=None):
    """Replace the shot's tone layer with the comic look; write the line layers (all, characters, set)
    and the sketch layer."""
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
    extra = {}
    if lines is not None:
        # the full line art (characters and set) stays the Lines layer; the same lines split for the
        # artist: the characters (drawn over in Krita / Clip Studio) and the set (kept as inked)
        k = max(h, w) / 1280
        ch, bg = N.split_lines(lines, mask, 3.0 * k)
        base = str(layers["lines"])[: -len("-lines.png")]
        extra["linesCharacters"], extra["linesBackground"] = base + "-lines-characters.png", base + "-lines-background.png"
        write_png(extra["linesCharacters"], ch)
        write_png(extra["linesBackground"], bg)
        # the sketch layer: blue pencil over the 3D lines and each figure's construction
        extra["sketch"] = base + "-sketch.png"
        write_png(extra["sketch"], N.sketch_layer(lines[..., 3], figures or [], seed=seed, k=k))
        # the characters' 3D form as drawn shadow shapes, and the drawing they make with the lines:
        # without them a smooth body's anatomy (chest, shoulders, ribcage, back) is lost in the drawing
        extra["shadowsCharacters"] = base + "-shadows-characters.png"
        clay = read_png(passes["form"])[..., :3] if passes.get("form") else None   # linear light
        sh = N.form_shadows(lit, albedo, mask, k, clay=clay)
        if clay is not None:  # the form as a viewable grey picture (light / the figure's 85th pct)
            s = N.np.clip(N.shade_clay(clay, mask, 0.0), 0, 1) ** (1 / 2.2)
            extra["form"] = base + "-form.png"
            write_png(extra["form"], N.np.dstack([s, s, s]))
            Path(passes["form"]).unlink(missing_ok=True)
        write_png(extra["shadowsCharacters"], sh)
        extra["drawing"] = base + "-drawing.png"
        write_png(extra["drawing"], N.drawing_preview(sh, ch))
    if lines is not None:  # preview: lines over the styled art
        rgb = art if art.ndim == 3 else N.np.dstack([art] * 3)
        a = lines[..., 3:4]
        write_png(layers["flat"], rgb * (1 - a) + lines[..., :3] * a)
    else:
        write_png(layers["flat"], art)
    return {"render": str(plain), **passes, **extra}


def room_bounds():
    floor = bpy.data.objects.get("Floor")
    if floor is None:
        return None
    bpy.context.view_layer.update()  # matrix_world is stale until the view layer updates
    xs = [(floor.matrix_world @ Vector(c)).x for c in floor.bound_box]
    ys = [(floor.matrix_world @ Vector(c)).y for c in floor.bound_box]
    return min(xs) + 0.35, max(xs) - 0.35, min(ys) + 0.35, max(ys) - 0.35


def figure_points(scene, cam, placed):
    """Each character's joints in the frame, in pixels (for the sketch layer's construction lines):
    {"joints": {bone: (x, y)}, "head": (x, y, radius)}. Bones are MPFB-named (imports are renamed)."""
    from bpy_extras.object_utils import world_to_camera_view  # type: ignore
    W, H = scene.render.resolution_x, scene.render.resolution_y
    scene.view_layers[0].update()
    names = {n for chain in N.FIGURE_CHAINS for n in chain}
    out = []

    def px(p):
        v = world_to_camera_view(scene, cam, p)
        return (float(v.x * W), float((1 - v.y) * H)) if v.z > 0 else None
    for p in placed:
        rig = p["rig"]
        mw = rig.matrix_world
        joints = {}
        for n in names:
            pb = rig.pose.bones.get(n)
            if pb is None:
                continue
            q = px(mw @ pb.head)
            if q is not None:
                joints[n] = q
        hb = rig.pose.bones.get("head")
        head = None
        if hb is not None:
            a, b = mw @ hb.head, mw @ hb.tail
            c = a + (b - a) * 0.55
            pc, pt = px(c), px(b)
            if pc and pt:
                head = (pc[0], pc[1], max(4.0, ((pc[0] - pt[0]) ** 2 + (pc[1] - pt[1]) ** 2) ** 0.5))
        out.append({"joints": joints, "head": head})
    return out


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



def vanishing_points(scene, cam, limit=12.0):
    """Where the set's three axes vanish in the frame (x, y from the top-left, 0..1 of the image; may lie
    far outside it): the perspective rulers for drawing over the panel. An axis nearly parallel to the
    image plane has no usable point (its lines stay parallel) and is left out."""
    from bpy_extras.object_utils import world_to_camera_view  # type: ignore
    scene.view_layers[0].update()
    rot = cam.matrix_world.to_3x3()
    inv = rot.inverted()
    out = []
    for axis, d in (("x", Vector((1, 0, 0))), ("y", Vector((0, 1, 0))), ("z", Vector((0, 0, 1)))):
        dc = inv @ d
        if abs(dc.z) < 0.03:      # parallel to the picture: no vanishing point
            continue
        if dc.z > 0:              # the camera looks down its -Z: take the direction in front of it
            d = -d
        v = world_to_camera_view(scene, cam, cam.matrix_world.translation + d * 1e4)
        if abs(v.x - 0.5) > limit or abs(v.y - 0.5) > limit:
            continue
        out.append({"axis": axis, "x": round(v.x, 4), "y": round(1 - v.y, 4)})
    return out


# ---------------------------------------------------------------- crowds (extras)
CROWD_POSES = {"cheer": ("arms_raised", "fist_raised", "arms_raised", "standing")}


def crowd_spots(loc, placed, need, seed=7):
    """Where extras stand: the location's crowd spots, else a loose ring round the focus facing it.
    Spots within 1.3 m of a principal character are left free."""
    taken = [(p["rig"].location.x, p["rig"].location.y) for p in placed]
    spots = [tuple(c) for c in (getattr(loc, "crowd", None) or [])]
    if len(spots) < need:
        rng = random.Random(seed)
        fx, fy = loc.focus.x, loc.focus.y
        tries = 0
        while len(spots) < need and tries < need * 40:
            tries += 1
            a, r = rng.uniform(0, 2 * math.pi), rng.uniform(2.5, 7.5)
            x, y = fx + r * math.cos(a), fy + r * math.sin(a)
            if spot_is_clear(x, y) and all((x - u) ** 2 + (y - v) ** 2 > 0.7 for u, v, _ in spots):
                spots.append((x, y, facing_towards((x, y), (fx, fy))))
    return [s for s in spots if all((s[0] - u) ** 2 + (s[1] - v) ** 2 > 1.69 for u, v in taken)]


def _variant(mat, k):
    """A copy of a clothing material, a little lighter or darker, so extras are not clones."""
    if mat is None or not mat.use_nodes:
        return mat
    v = mat.copy()
    f = (0.72, 1.0, 1.25, 0.85)[k % 4]
    for n in v.node_tree.nodes:
        if n.type == "BSDF_PRINCIPLED" and not n.inputs["Base Color"].is_linked:
            c = n.inputs["Base Color"].default_value
            n.inputs["Base Color"].default_value = (min(1, c[0] * f), min(1, c[1] * f), min(1, c[2] * f), c[3])
    return v


def make_extras(src, count, coll_name, seed):
    """`count` light copies of an appended build (shared meshes, no subdivision): their own rig so each
    can be posed, scaled a little, clothes shaded a little differently, some without hair."""
    rig, objs = append_character(src["blend"], coll_name)
    coll = rig.users_collection[0]
    rng = random.Random(seed)
    rig.location = (0, 0, 0)
    low, _ = character_feet_and_head(rig, objs)
    rig.location = (0, 0, -500)  # parked below the set until a shot places it (never under a floor ray)
    for o in objs:
        for m in [m for m in o.modifiers if m.type == "SUBSURF"]:
            o.modifiers.remove(m)
    variants = {}
    copies = []
    for k in range(count):
        if k == 0:
            r2, o2 = rig, [o for o in objs]
        else:
            r2 = rig.copy()
            coll.objects.link(r2)
            o2 = [r2]
            remap = {rig: r2}
            for o in objs:
                if o is rig:
                    continue
                c = o.copy()
                coll.objects.link(c)
                remap[o] = c
                o2.append(c)
            for o, c in remap.items():
                if o is rig:
                    continue
                c.parent = remap.get(o.parent, r2)
                for m in c.modifiers:
                    if m.type == "ARMATURE":
                        m.object = r2
        for o in o2:
            if o.name.startswith(("BT_Outfit", "BT_Skirt")):
                for sl in o.material_slots:
                    if sl.material:
                        key = (sl.material.name, k % 4)
                        if key not in variants:
                            variants[key] = _variant(sl.material, k)
                        sl.link = "OBJECT"
                        sl.material = variants[key]
            if o.name.startswith("BT_Hair") and rng.random() < 0.25:
                set_shown(o, False)
                o["bt_bald"] = True
        copies.append({"rig": r2, "objs": o2, "scale": rng.uniform(0.94, 1.06), "turn": rng.uniform(-12, 12),
                       "low": low, "pose": None, "rest": PZ.save_pose(r2)})
    return copies


def set_shown(o, on):
    """Show or hide an object everywhere a shot looks: the render, the viewport (strand-hair ink reads
    it) and Line Art (which draws hidden objects otherwise, leaving ghost lines)."""
    o.hide_render = not on
    o.hide_viewport = not on
    try:
        o.lineart.usage = "INHERIT" if on else "EXCLUDE"
    except AttributeError:
        pass


def show_extra(c, on):
    for o in c["objs"]:
        if o.get("bt_bald"):
            continue
        set_shown(o, on)


def pose_extra(c, name, cache):
    """Pose an extra by copying bone transforms worked out once per pose on another copy of the same build."""
    if c["pose"] == name:
        return
    key = (id(c["src"]), name)
    if key not in cache:
        rig = c["rig"]
        PZ.restore_pose(rig, c["rest"])
        if name != "standing":
            PZ.apply_pose(rig, name)
        cache[key] = PZ.save_pose(rig)
    PZ.restore_pose(c["rig"], cache[key])
    c["pose"] = name


def stage_crowd(shot, pools, spots, cache, report, i):
    """Show and place this shot's extras at the crowd spots; hide the rest."""
    used = 0
    shown = set()
    for want in shot.get("crowd") or []:
        pool = pools.get(int(want.get("source", 0) or 0)) or []
        n = min(int(want.get("count") or len(pool)), len(pool), max(0, len(spots) - used))
        pose = str(want.get("pose") or "standing")
        for k in range(n):
            c = pool[k]
            x, y, face = spots[used]
            used += 1
            s = c["scale"]
            c["rig"].scale = (s, s, s)
            c["rig"].location = (0, 0, -500)
            bpy.context.view_layer.update()
            c["rig"].location = (x, y, floor_height(x, y) - c["low"] * s)
            c["rig"].rotation_euler = (0, 0, math.radians(face + c["turn"]))
            mix = CROWD_POSES.get(pose)
            name = mix[k % len(mix)] if mix else pose
            if name not in PZ.SHOT_POSES:
                name = "standing"
            pose_extra(c, name, cache)
            shown.add(id(c))
        if n < int(want.get("count") or 0):
            report["warnings"].append(f"shot {i}: {n} of {want.get('count')} extras fit the location's crowd spots")
    for pool in pools.values():
        for c in pool:
            show_extra(c, id(c) in shown)
    return used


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
        imported = cfg.get("set")  # an installed set.json: a downloaded background instead of a generated one
        if not imported and preset not in L.LOCATIONS:
            raise ValueError(f"Unknown location '{preset}'. Available: {', '.join(L.LOCATIONS)}")
        tod = cfg.get("timeOfDay", "day") if cfg.get("timeOfDay") in SUN else "day"
        night = tod == "night"
        if imported:
            loc = SI.load_set(imported, night)
            count = len(bpy.data.objects)
        else:
            kit = S.Kit(random.Random(int(cfg.get("seed", 7))))
            loc = L.LOCATIONS[preset](kit, night)
            count = kit.count
        report.update({"location": preset, "timeOfDay": tod, "objects": count, "notes": loc.notes,
                       "imported": bool(imported)})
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
        for i, ch in enumerate(chars):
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
            # out of the way while the floor is measured: a character just loaded stands at the origin, and
            # the ray would land on its own head when its spot is near the middle of the set
            rig.location = (0, 0, -500)
            bpy.context.view_layer.update()
            rig.location = (x, y, floor_height(x, y) - low)
            rig.rotation_euler = (0, 0, math.radians(facing))
            _, head = character_feet_and_head(rig, objs)
            placed.append({"rig": rig, "head": head, "facing": facing, "name": ch.get("name") or f"Character {i + 1}",
                           "objs": objs})
            report["characters"].append({"name": ch.get("name"), "at": [round(x, 2), round(y, 2)], "facing": facing})

        # extras: as many copies of each crowd build as the busiest shot asks for, hidden until a shot shows them
        pools, crowd_cache = {}, {}
        sources = cfg.get("crowd", []) or []
        if sources:
            need = {}
            for shot in cfg.get("shots", []) or []:
                for want in shot.get("crowd") or []:
                    k = int(want.get("source", 0) or 0)
                    # no number written ("packed inmates"): as many as the location has room for
                    need[k] = max(need.get(k, 0), int(want.get("count") or 0) or max(40, len(getattr(loc, "crowd", None) or [])))
            spots = crowd_spots(loc, placed, sum(need.values()), int(cfg.get("seed", 7)))
            for k, n in need.items():
                if k >= len(sources):
                    continue
                try:
                    pool = make_extras(sources[k], min(n, len(spots)), "Crowd_" + str(sources[k].get("name") or k),
                                       int(cfg.get("seed", 7)) + k)
                except Exception as exc:
                    report["warnings"].append(f"Crowd {sources[k].get('name') or k}: {exc}")
                    continue
                for c in pool:
                    c["src"] = sources[k]
                    show_extra(c, False)
                pools[k] = pool
            report["crowd"] = {str(sources[k].get("name") or k): len(v) for k, v in pools.items()}
        else:
            spots = []

        scene = bpy.context.scene
        scene.render.engine = "CYCLES"
        scene.cycles.device = "CPU"
        # the colour render is cel-shaded afterwards, so draft/standard need few samples once
        # denoised (12 vs 24 measured identical to the eye, half the time); high/maximum keep more
        scene.cycles.samples = {"draft": 12, "standard": 32, "high": 160, "maximum": 300}.get(cfg.get("quality"), 32)
        scene.cycles.use_denoising = True
        if cfg.get("quality") in ("draft", "standard", None):
            scene.cycles.max_bounces, scene.cycles.diffuse_bounces, scene.cycles.glossy_bounces = 6, 2, 2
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
        bounds = room_bounds() if loc.interior and not imported else None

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
        extra_names = {o.name for pool in pools.values() for c in pool for o in c["objs"]}
        for i, shot in enumerate(cfg.get("shots", []) or [], start=1):
            kind = shot.get("shot", "medium") if shot.get("shot") in SHOT_DISTANCE else "medium"
            # characters the panel leaves out ("where Jake should be"): hidden for this shot only
            hidden = {int(t) % len(placed) for t in (shot.get("hide") or []) if placed}
            if placed and shot.get("pov") is not None:
                hidden.add(int(shot["pov"]) % len(placed))  # through someone's eyes: their own head is not in view
            present = [p for t, p in enumerate(placed) if t not in hidden]
            for t in hidden:
                for o in placed[t]["objs"]:
                    set_shown(o, False)
            turned = []
            if placed and shot.get("pov") is not None:
                # through someone's eyes: the one they look at faces them squarely, for this shot only
                viewer = placed[int(shot["pov"]) % len(placed)]["rig"]
                subj = placed[int(shot.get("target", 0) or 0) % len(placed)]["rig"]
                if subj is not viewer:
                    turned.append((subj, subj.rotation_euler.copy()))
                    subj.rotation_euler = (0, 0, math.radians(facing_towards((subj.location.x, subj.location.y),
                                                                             (viewer.location.x, viewer.location.y))))
            posed = []
            for want in shot.get("poses") or []:
                name = str(want.get("pose") or "")
                if name not in PZ.SHOT_POSES or not placed:
                    continue
                who = range(len(placed)) if want.get("target") in (None, "all") else [int(want["target"]) % len(placed)]
                for t in who:
                    rig = placed[t]["rig"]
                    posed.append((rig, PZ.save_pose(rig)))
                    PZ.apply_pose(rig, name)
            if placed:
                tgt = placed[int(shot.get("target", 0) or 0) % len(placed)]
                if kind == "close":
                    target = tgt["head"] + Vector((0, 0, 0.02))
                elif kind == "medium":
                    target = tgt["head"] + Vector((0, 0, -0.2))  # head about a third down the frame, also in 16:9
                elif kind == "full":   # head to feet, raised arms included: the figure fills the frame
                    target = Vector((tgt["head"].x, tgt["head"].y, tgt["head"].z * 0.55))
                else:
                    target = tgt["head"] + Vector((0, 0, -0.7))
                facing = tgt["facing"]
                # two-shot: frame the midpoint of everyone for wide shots with several characters
                if kind in ("wide", "medium") and len(placed) > 1 and shot.get("target") is None:
                    # a medium on two people ("Jake and the Leader face each other") is a two-shot too
                    target = sum((p["head"] for p in placed), Vector()) / len(placed) + Vector((0, 0, -0.6 if kind == "wide" else -0.3))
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
            if kind == "full" and placed:
                # fit the posed figure, raised and outstretched arms included, in both directions
                fit_t, dist = fit_figure(tgt["objs"], yaw_dir=yaw, lens=SHOT_LENS["full"],
                                         w=scene.render.resolution_x, h=scene.render.resolution_y)
                target = fit_t or target
            if kind == "medium" and placed and len(placed) > 1 and shot.get("target") is None:
                dist *= 1.45  # room for both
            front = Vector((math.sin(yaw), -math.cos(yaw), 0))
            cam.location = clamp(target + front * dist + Vector((0, 0, ANGLE_HEIGHT.get(shot.get("angle", "eye"), 0.0))))
            angle = shot.get("angle", "eye")
            if placed and angle == "overhead":  # steeply down on the target (about 55 degrees), from in front so
                # the face, arms and pose still read; straight down a figure is only a head and shoulders
                fy = math.radians(facing + float(shot.get("yaw", 15)))   # in front of their face, not behind
                face_front = Vector((math.sin(fy), -math.cos(fy), 0))
                cam.location = clamp(target + face_front * (dist * 0.6) + Vector((0, 0, dist * 0.85 + 0.3)))
            elif placed and angle == "worm":  # from the floor, looking up
                low = target + front * (dist * 0.85)
                cam.location = clamp(Vector((low.x, low.y, floor_height(low.x, low.y) + 0.22)))
            pov = shot.get("pov")
            if placed and pov is not None and 0 <= int(pov) < len(placed) and int(pov) != int(shot.get("target", 0) or 0):
                # through a character's eyes: from just in front of their face, toward the target
                eyes = placed[int(pov)]["head"] + Vector((0, 0, -0.06))
                look = (target - eyes).normalized()
                cam.location = eyes + look * 0.18
                # not too near: hands reaching at the viewer are drawn big, not grotesque (the viewer is hidden,
                # so the camera may sit back in their head)
                near = 1.5 - (target - cam.location).length
                if near > 0:
                    cam.location = cam.location - look * min(near, 0.6)
                if angle in ("low", "worm"):
                    target = target + Vector((0, 0, -0.35))  # the hands and chest closing in
            # a panel on the place itself (an empty corridor, a crowd, the building): the location's own camera
            on_place = shot.get("frame") == "location" or not placed
            if on_place:
                target = loc.focus
                cam.location = base.copy()
                reach = (target - cam.location).length
                if angle in ("low", "worm"):  # looking up at the place, from nearer: the buildings tower over the frame
                    near = cam.location + (target - cam.location) * 0.3
                    cam.location = Vector((near.x, near.y, floor_height(near.x, near.y) + (0.35 if angle == "worm" else 0.8)))
                    target = target + Vector((0, 0, reach * 0.08))
                elif angle in ("high", "overhead") and cam.location.z < target.z + reach * 0.3:
                    cam.location = cam.location + Vector((0, 0, reach * 0.5))
            if placed and not on_place and pov is None and angle not in ("overhead", "worm"):
                # poles, trees and walls must not hide the faces: swing the camera until they are clear
                cast_names = {o.name for p in placed for o in p["objs"]} | {p["rig"].name for p in placed} | extra_names
                heads = [p["head"] for p in placed] if kind == "wide" else []
                moved = unblock_camera(scene, target, cam.location.copy(), lambda o: o.name in cast_names, heads)
                if (moved - cam.location).length > 1e-4:
                    cam.location = clamp(moved)
                    report.setdefault("warnings", []).append(f"shot {i}: camera moved for a clear view")
            cam.data.lens = loc.camera.get("lens", 24) if on_place else (24 if pov is not None else 20 if angle == "worm" else SHOT_LENS[kind])
            aim(cam, target)
            if pools:  # extras fill the spots the camera sees best first
                bpy.context.view_layer.update()
                fwd = (target - cam.location)
                fwd.z = 0
                fwd = fwd.normalized() if fwd.length > 1e-6 else Vector((0, 1, 0))

                def seen(sp):
                    d = Vector((sp[0] - cam.location.x, sp[1] - cam.location.y, 0))
                    return (1 - fwd.dot(d.normalized())) if d.length > 0.5 else 9.0
                stage_crowd(shot, pools, sorted(spots, key=seen), crowd_cache, report, i)
            if style and placed and not on_place:
                comic_key_light(scene, target, cam.location, key_side(placed, shot, target, cam.location, i))
            path = out / f"shot-{i:02d}.png"
            entry = {"file": str(path), "shot": kind, "target": shot.get("target", 0),
                     "heads": head_positions(scene, cam, present), "vanishing": vanishing_points(scene, cam)}
            if shot.get("line"):
                entry["line"] = shot["line"]
            if shot.get("mood"):
                entry["mood"] = shot["mood"]
            for key in ("caption", "sfx", "motion", "pov"):
                if shot.get(key) is not None:
                    entry[key] = shot[key]
            if line_art:  # separate layers for pages, Krita and Clip Studio: tone, lines, and lines-over-tone
                if style:
                    layers = comic_layers(scene, cam, out / f"shot-{i:02d}", present, report, i, cast_all=placed)
                else:
                    layers = render_layers(scene, out / f"shot-{i:02d}", hold)
                if style:
                    try:
                        passes = {"albedo": layers.pop("albedo"), "mask": layers.pop("mask"), "form": layers.pop("form", None)}
                        entry.update(stylize(layers, passes, style, kind, entry["heads"],
                                             int(cfg.get("seed", 7)) + i, figures=figure_points(scene, cam, present)))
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
            for rig, saved_pose in reversed(posed):
                PZ.restore_pose(rig, saved_pose)
            for t in hidden:
                for o in placed[t]["objs"]:
                    set_shown(o, True)
            for rig, rot in turned:
                rig.rotation_euler = rot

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
