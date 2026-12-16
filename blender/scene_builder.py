"""Build and render a simple staged environment (runs inside Blender).

blender --background --python scene_builder.py -- <scene.json> <output_dir>

scene.json: {"preset": "street|room|park", "timeOfDay": "day|dusk|night",
             "angles": [0, 45, 90], "quality": "standard", "width": 1280, "height": 720,
             "seed": 7, "lineArt": false}

These are blockout environments built from primitives: good for layout, camera
angles, lighting reference and manga backgrounds; not finished set dressing.
Writes bg-NN.png per angle, scene.blend, and scene-report.json.
"""
from __future__ import annotations

import json
import math
import random
import sys
import traceback
from pathlib import Path

import bpy  # type: ignore
from mathutils import Vector  # type: ignore


def reset():
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)


def material(name, rgb, rough=0.7, emission=None):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (*rgb, 1)
    bsdf.inputs["Roughness"].default_value = rough
    if emission:
        bsdf.inputs["Emission Color"].default_value = (*emission[0], 1)
        bsdf.inputs["Emission Strength"].default_value = emission[1]
    return mat


def box(name, loc, size, mat):
    bpy.ops.mesh.primitive_cube_add(location=loc)
    obj = bpy.context.object
    obj.name = name
    obj.scale = (size[0] / 2, size[1] / 2, size[2] / 2)
    obj.data.materials.append(mat)
    return obj


def cylinder(name, loc, radius, depth, mat):
    bpy.ops.mesh.primitive_cylinder_add(radius=radius, depth=depth, location=loc, vertices=16)
    obj = bpy.context.object
    obj.name = name
    obj.data.materials.append(mat)
    return obj


def sphere(name, loc, radius, mat):
    bpy.ops.mesh.primitive_ico_sphere_add(radius=radius, location=loc, subdivisions=2)
    obj = bpy.context.object
    obj.name = name
    obj.data.materials.append(mat)
    bpy.ops.object.shade_smooth()
    return obj


def street(rng, night):
    box("Road", (0, 0, -0.05), (8, 80, 0.1), material("Asphalt", (0.05, 0.05, 0.055), 0.9))
    for side in (-1, 1):
        box(f"Sidewalk{side}", (side * 6, 0, 0.05), (4, 80, 0.3), material("Concrete", (0.35, 0.34, 0.32)))
        y = -36.0
        while y < 36:
            depth = rng.uniform(6, 12)
            h = rng.uniform(6, 22)
            shade = rng.uniform(0.25, 0.6)
            bx = side * (11 + rng.uniform(0, 1.5))
            box(f"Building{side}_{int(y)}", (bx, y + depth / 2, h / 2),
                    (6, depth - 0.6, h), material(f"Facade{int(shade * 100)}", (shade, shade * 0.95, shade * 0.9)))
            for floor in range(1, int(h // 3)):
                for k in range(int(depth // 2.5)):
                    lit = night and rng.random() < 0.45
                    wm = material("WindowLit" if lit else "Window", (0.05, 0.07, 0.09), 0.1,
                                  emission=((1.0, 0.75, 0.4), 4.0) if lit else None)
                    box("Window", (bx - side * 3.02, y + 1.2 + k * 2.5, floor * 3),
                        (0.08, 1.2, 1.4), wm)
            y += depth
        for k in range(-4, 5):
            cylinder("LampPost", (side * 4.4, k * 9, 2.5), 0.08, 5, material("Metal", (0.1, 0.1, 0.1), 0.4))
            lamp = sphere("LampHead", (side * 4.4, k * 9, 5.1), 0.25,
                          material("LampGlow", (1, 1, 1), emission=((1.0, 0.8, 0.5), 25.0 if night else 0.0)))
            if night:
                light = bpy.data.lights.new("StreetLight", "POINT")
                light.energy = 300
                light.color = (1.0, 0.8, 0.55)
                lo = bpy.data.objects.new("StreetLight", light)
                bpy.context.scene.collection.objects.link(lo)
                lo.location = (side * 4.4, k * 9, 4.8)
    return Vector((0, -2, 1.6))


def room(rng, night):
    floor = material("Floor", (0.35, 0.22, 0.12), 0.5)
    wall = material("Wall", (0.78, 0.76, 0.7))
    box("Floor", (0, 0, -0.05), (8, 8, 0.1), floor)
    box("WallBack", (0, 4, 1.5), (8, 0.2, 3), wall)
    box("WallLeft", (-4, 0, 1.5), (0.2, 8, 3), wall)
    box("WallRightLow", (4, 0, 0.5), (0.2, 8, 1), wall)
    box("WallRightHigh", (4, 0, 2.75), (0.2, 8, 0.5), wall)
    box("WallRightA", (4, -3, 1.75), (0.2, 2, 1.5), wall)
    box("WallRightB", (4, 3, 1.75), (0.2, 2, 1.5), wall)
    wood = material("Wood", (0.3, 0.17, 0.08), 0.6)
    box("TableTop", (0, 1, 0.75), (1.8, 1, 0.06), wood)
    for dx in (-0.8, 0.8):
        for dy in (0.6, 1.4):
            box("TableLeg", (dx, dy, 0.37), (0.06, 0.06, 0.74), wood)
    box("Bed", (-2.6, 2.6, 0.3), (2, 2.6, 0.6), material("Sheets", (0.55, 0.6, 0.7)))
    box("Shelf", (2.5, 3.7, 1.0), (2, 0.4, 2), wood)
    box("Ceiling", (0, 0, 3.05), (8.2, 8.2, 0.1), wall)
    if True:  # interior fill; through-window daylight comes from the sun
        light = bpy.data.lights.new("CeilingLamp", "AREA")
        light.size = 2.5
        light.energy = 250 if night else 120
        light.color = (1.0, 0.85, 0.6) if night else (0.95, 0.97, 1.0)
        lo = bpy.data.objects.new("CeilingLamp", light)
        bpy.context.scene.collection.objects.link(lo)
        lo.location = (0, 0, 2.9)
    return Vector((0, 0, 1.4))


def park(rng, night):
    box("Grass", (0, 0, -0.05), (80, 80, 0.1), material("Grass", (0.12, 0.3, 0.08), 0.9))
    box("Path", (0, 0, 0.0), (3, 80, 0.06), material("Gravel", (0.45, 0.4, 0.33), 0.9))
    bark, leaves = material("Bark", (0.2, 0.12, 0.06)), material("Leaves", (0.1, 0.32, 0.08))
    for i in range(28):
        x = rng.choice((-1, 1)) * rng.uniform(4, 30)
        y = rng.uniform(-35, 35)
        h = rng.uniform(3, 6)
        cylinder("Trunk", (x, y, h / 2), 0.2, h, bark)
        sphere("Crown", (x, y, h + 0.8), rng.uniform(1.4, 2.4), leaves)
    wood = material("BenchWood", (0.35, 0.2, 0.1))
    for y in (-6, 6):
        box("Bench", (2.4, y, 0.45), (0.6, 2, 0.08), wood)
        box("BenchBack", (2.7, y, 0.8), (0.08, 2, 0.6), wood)
    return Vector((0, 0, 1.6))


PRESETS = {"street": street, "room": room, "park": park}
SUN = {"day": (55, 3.5, (1.0, 0.97, 0.92)), "dusk": (6, 2.0, (1.0, 0.55, 0.3)), "night": (-10, 0.0, (0.4, 0.5, 1.0))}


def sky(time_of_day):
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
        bg.inputs["Strength"].default_value = 0.02 if time_of_day == "night" else 0.4
        return "sky_texture"
    except Exception:
        bg.inputs["Color"].default_value = (0.4, 0.55, 0.8, 1)
        return "flat_colour"


def main():
    args = sys.argv[sys.argv.index("--") + 1:]
    cfg = json.loads(Path(args[0]).read_text(encoding="utf8"))
    out = Path(args[1])
    out.mkdir(parents=True, exist_ok=True)
    report = {"status": "running", "renders": [], "errors": []}
    try:
        reset()
        preset = cfg.get("preset", "street")
        if preset not in PRESETS:
            raise ValueError(f"Unknown preset '{preset}'. Available: {', '.join(PRESETS)}")
        tod = cfg.get("timeOfDay", "day") if cfg.get("timeOfDay") in SUN else "day"
        rng = random.Random(int(cfg.get("seed", 7)))
        focus = PRESETS[preset](rng, tod == "night")
        elev, strength, color = SUN[tod]
        if strength > 0:
            sun = bpy.data.objects.new("BT_Sun", bpy.data.lights.new("BT_Sun", "SUN"))
            sun.data.energy, sun.data.color = strength, color
            bpy.context.scene.collection.objects.link(sun)
            sun.rotation_euler = (math.radians(90 - elev), 0, math.radians(35))
        report["sky"] = sky(tod)
        scene = bpy.context.scene
        scene.render.engine = "CYCLES"
        scene.cycles.device = "CPU"
        scene.cycles.samples = {"draft": 16, "standard": 48, "high": 128, "maximum": 256}.get(cfg.get("quality"), 48)
        scene.cycles.use_denoising = True
        scene.render.resolution_x = int(cfg.get("width", 1280))
        scene.render.resolution_y = int(cfg.get("height", 720))
        if cfg.get("lineArt"):
            scene.render.use_freestyle = True
            scene.render.line_thickness = 1.2
        cam = bpy.data.objects.new("BT_Cam", bpy.data.cameras.new("BT_Cam"))
        scene.collection.objects.link(cam)
        scene.camera = cam
        cam.data.lens = 24 if preset == "room" else 28
        radius = 3.6 if preset == "room" else 9.0
        for i, yaw in enumerate(cfg.get("angles", [0, 45, 90]), start=1):
            a = math.radians(float(yaw))
            cam.location = (focus.x + radius * math.sin(a), focus.y - radius * math.cos(a), focus.z)
            if preset == "room":
                cam.location = (focus.x + 3.2 * math.sin(a), focus.y - 3.2 * math.cos(a), 1.6)
            cam.rotation_euler = (focus - Vector(cam.location) + Vector((0, 0, 0.3))).to_track_quat("-Z", "Y").to_euler()
            path = out / f"bg-{i:02d}.png"
            scene.render.filepath = str(path)
            bpy.ops.render.render(write_still=True)
            report["renders"].append(str(path))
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
