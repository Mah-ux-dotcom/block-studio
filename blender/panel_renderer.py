"""Render manga/manhwa panel layers from a built character .blend (runs inside Blender).

blender --background <character.blend> --python panel_renderer.py -- <panels.json> <output_dir>

panels.json: {"quality": "standard", "width": 1200, "height": 900,
              "panels": [{"shot": "close|medium|wide", "yaw": 0, "angle": "eye|low|high"}]}

Per panel it writes three PNG layers, ready to stack in Clip Studio Paint / Krita:
  panel-NN-lines.png  Freestyle line art on transparency
  panel-NN-tone.png   flat grey shading (tone base) on white
  panel-NN-flat.png   lines composited over tone (preview)
and panels.json with the list of files. Stage results go into panel-report.json.
"""
from __future__ import annotations

import json
import math
import sys
import traceback
from pathlib import Path

import bpy  # type: ignore
from mathutils import Vector  # type: ignore

SHOTS = {  # fraction of body height framed, vertical focus point (0 = feet, 1 = top of head)
    "wide": (1.25, 0.5), "medium": (0.62, 0.72), "close": (0.24, 0.92),
}
ANGLES = {"eye": 0.0, "low": -0.35, "high": 0.45}  # camera height offset as fraction of framed size


def character_bounds():
    pts = []
    deps = bpy.context.evaluated_depsgraph_get()
    for obj in bpy.context.scene.objects:
        if obj.type != "MESH" or obj.name.startswith("BT_") or obj.hide_render:
            continue
        ev = obj.evaluated_get(deps)
        mesh = ev.to_mesh()
        pts += [obj.matrix_world @ v.co for v in mesh.vertices]
        ev.to_mesh_clear()
    if not pts:
        raise RuntimeError("No character mesh found in the .blend file.")
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return lo, hi


def flat_material(name, rgb, holdout=False):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
    for n in list(nt.nodes):
        if n.name != out.name:
            nt.nodes.remove(n)
    if holdout:
        shader = nt.nodes.new("ShaderNodeHoldout")
        nt.links.new(shader.outputs[0], out.inputs["Surface"])
    else:
        shader = nt.nodes.new("ShaderNodeBsdfDiffuse")
        shader.inputs["Color"].default_value = (*rgb, 1)
        nt.links.new(shader.outputs[0], out.inputs["Surface"])
    return mat


def paper_white_world(world):
    """White paper behind the figure for camera rays, but only dim ambient light on it,
    so the scene's key/fill lights shape the tone layer."""
    world.use_nodes = True
    nt = world.node_tree
    out = next(n for n in nt.nodes if n.type == "OUTPUT_WORLD")
    for n in list(nt.nodes):
        if n.name != out.name:
            nt.nodes.remove(n)
    paper = nt.nodes.new("ShaderNodeBackground")
    paper.inputs["Color"].default_value = (1, 1, 1, 1)
    paper.inputs["Strength"].default_value = 1.0
    ambient = nt.nodes.new("ShaderNodeBackground")
    ambient.inputs["Color"].default_value = (1, 1, 1, 1)
    ambient.inputs["Strength"].default_value = 0.12
    path = nt.nodes.new("ShaderNodeLightPath")
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(path.outputs["Is Camera Ray"], mix.inputs["Fac"])
    nt.links.new(ambient.outputs[0], mix.inputs[1])
    nt.links.new(paper.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])


def setup_freestyle(scene, thickness):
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


def main():
    args = sys.argv[sys.argv.index("--") + 1:]
    config = json.loads(Path(args[0]).read_text(encoding="utf8"))
    out = Path(args[1])
    out.mkdir(parents=True, exist_ok=True)
    report = {"status": "running", "panels": [], "errors": []}
    try:
        scene = bpy.context.scene
        quality = config.get("quality", "standard")
        samples = {"draft": 8, "standard": 24, "high": 64, "maximum": 128}.get(quality, 24)
        scene.render.engine = "CYCLES"
        scene.cycles.device = "CPU"
        scene.cycles.samples = samples
        scene.cycles.use_denoising = True
        scene.render.resolution_x = int(config.get("width", 1200))
        scene.render.resolution_y = int(config.get("height", 900))
        scene.render.resolution_percentage = 100
        scene.view_settings.view_transform = "Standard"
        ground = bpy.data.objects.get("BT_Ground")
        if ground:
            ground.hide_render = True
        lo, hi = character_bounds()
        height = hi.z - lo.z
        center_xy = Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, 0))
        thickness = max(1.0, scene.render.resolution_y / 600)
        setup_freestyle(scene, thickness)
        tone = flat_material("BT_Tone", (0.8, 0.8, 0.8))
        hold = flat_material("BT_LineHoldout", (0, 0, 0), holdout=True)
        world = scene.world or bpy.data.worlds.new("BT_World")
        scene.world = world
        for obj in scene.objects:  # studio lights from the character build are for colour renders
            if obj.type == "LIGHT":
                obj.hide_render = True
        sun = bpy.data.objects.new("BT_PanelSun", bpy.data.lights.new("BT_PanelSun", "SUN"))
        sun.data.energy = float(config.get("sunStrength", 2.2))
        sun.data.angle = math.radians(8)
        scene.collection.objects.link(sun)
        cam = bpy.data.objects.new("BT_PanelCam", bpy.data.cameras.new("BT_PanelCam"))
        scene.collection.objects.link(cam)
        scene.camera = cam
        aspect = scene.render.resolution_x / scene.render.resolution_y
        for i, panel in enumerate(config.get("panels", []), start=1):
            frac, focus = SHOTS.get(panel.get("shot", "medium"), SHOTS["medium"])
            framed = height * frac
            target = Vector((center_xy.x, center_xy.y, lo.z + height * focus))
            if panel.get("shot") == "wide":
                target.z = lo.z + height * 0.5
            cam.data.lens = 50
            fov = 2 * math.atan(36 / 2 / cam.data.lens)  # sensor width 36mm (horizontal fit)
            vfov = fov if aspect < 1 else 2 * math.atan(math.tan(fov / 2) / aspect)
            dist = (framed / 2) / math.tan(vfov / 2) * 1.08
            yaw = math.radians(float(panel.get("yaw", 0)))
            z = target.z + framed * ANGLES.get(panel.get("angle", "eye"), 0.0)
            cam.location = (target.x + dist * math.sin(yaw), target.y - dist * math.cos(yaw), z)
            cam.rotation_euler = (target - Vector(cam.location)).to_track_quat("-Z", "Y").to_euler()
            # key light from camera-left and above, so shading reads the same in every panel
            sun.rotation_euler = (math.radians(50), 0, yaw - math.radians(40))
            base = out / f"panel-{i:02d}"
            # tone layer: flat grey on white, no lines
            scene.render.use_freestyle = False
            scene.render.film_transparent = False
            scene.view_layers[0].material_override = tone
            paper_white_world(world)
            scene.render.filepath = str(base) + "-tone.png"
            bpy.ops.render.render(write_still=True)
            # line layer: freestyle only, everything else held out to transparency
            scene.render.use_freestyle = True
            scene.render.film_transparent = True
            scene.view_layers[0].material_override = hold
            scene.render.image_settings.color_mode = "RGBA"
            scene.render.filepath = str(base) + "-lines.png"
            bpy.ops.render.render(write_still=True)
            # preview: lines over tone
            scene.render.film_transparent = False
            scene.view_layers[0].material_override = tone
            scene.render.image_settings.color_mode = "RGB"
            scene.render.filepath = str(base) + "-flat.png"
            bpy.ops.render.render(write_still=True)
            report["panels"].append({"index": i, "panel": panel, "lines": str(base) + "-lines.png",
                                     "tone": str(base) + "-tone.png", "flat": str(base) + "-flat.png"})
        scene.view_layers[0].material_override = None
        report["status"] = "succeeded" if report["panels"] else "failed"
        if not report["panels"]:
            report["errors"].append("No panels were requested.")
    except Exception as exc:
        report["status"] = "failed"
        report["errors"].append(f"{type(exc).__name__}: {exc}")
        report["traceback"] = traceback.format_exc()[-3000:]
    (out / "panels.json").write_text(json.dumps(report, indent=2), encoding="utf8")
    print("PANEL_STATUS=" + report["status"])


if __name__ == "__main__":
    main()
