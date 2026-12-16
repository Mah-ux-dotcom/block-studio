"""Build a location, place characters in it and render shots (runs inside Blender).

blender --background --python scene_builder.py -- <scene.json> <output_dir>

scene.json:
  {"preset": "street|park|bedroom|living_room|kitchen|classroom|office|cafe|shop|hallway",
   "timeOfDay": "day|dusk|night", "quality": "standard", "width": 1280, "height": 720,
   "seed": 7, "lineArt": false,
   "angles": [0, 45],                       # establishing shots around the location
   "characters": [{"blend": "<built character .blend>", "name": "Mara", "spot": 0, "facing": null}],
   "shots": [{"shot": "wide|medium|close", "target": 0, "yaw": 20, "angle": "eye|low|high"}]}

Locations are generated from a set-dressing kit (procedural materials, furniture, buildings,
street props) with no downloaded assets. Characters are appended from their MPFB build
(.blend: rig, body, clothes, hair) and stood on the floor at the location's character spots.
Writes bg-NN.png (establishing angles), shot-NN.png (character shots), scene.blend and
scene-report.json.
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
    ls.linestyle.color = (0.0, 0.0, 0.0)
    ls.linestyle.thickness = thickness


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
            rig.location = (x, y, floor_height(x, y) - low)
            rig.rotation_euler = (0, 0, math.radians(facing))
            _, head = character_feet_and_head(rig, objs)
            placed.append({"rig": rig, "head": head, "facing": facing, "name": ch.get("name") or f"Character {i + 1}"})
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
        hold = None
        if line_art:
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
            if placed:
                tgt = placed[int(shot.get("target", 0) or 0) % len(placed)]
                if kind == "close":
                    target = tgt["head"] + Vector((0, 0, 0.02))
                elif kind == "medium":
                    target = tgt["head"] + Vector((0, 0, -0.35))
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
            cam.location = clamp(target + front * dist + Vector((0, 0, ANGLE_HEIGHT.get(shot.get("angle", "eye"), 0.0))))
            cam.data.lens = SHOT_LENS[kind]
            aim(cam, target)
            path = out / f"shot-{i:02d}.png"
            entry = {"file": str(path), "shot": kind, "target": shot.get("target", 0),
                     "heads": head_positions(scene, cam, placed)}
            if shot.get("line"):
                entry["line"] = shot["line"]
            if line_art:  # separate layers for pages, Krita and Clip Studio: tone, lines, and lines-over-tone
                layers = render_layers(scene, out / f"shot-{i:02d}", hold)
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
