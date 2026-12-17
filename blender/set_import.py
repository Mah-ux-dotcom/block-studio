"""Imported backgrounds (runs inside Blender).

  blender --background --python set_import.py -- install <source> <set_dir> <options.json>

<source> is a downloaded file (.blend, .glb, .gltf, .fbx, .obj, .usd*, .dae), a .zip of one (as
Sketchfab, Poly Haven and most asset sites deliver them) or a folder. The model is copied into
<set_dir>, imported, measured and written as <set_dir>/set.json:
  {"name", "model", "scale", "offset", "floor", "focus", "spots", "camera": {"pos", "lens"},
   "interior", "objects", "triangles", "lights", "preview"}
The scale turns the model's units into metres and the offset puts the floor at z = 0 with the open
floor around the origin, so scene_builder can stage characters and cameras as in a generated location.
Options: {"name", "scale" (metres per unit), "interior" (true/false), "keepLights" (default true),
"focus": [x, y] in metres after scaling, "camera": {"pos": [x, y, z], "lens": 24}}.
"""
from __future__ import annotations

import json
import math
import os
import shutil
import sys
import traceback
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import bpy  # type: ignore
from mathutils import Vector  # type: ignore

import set_import_logic as SL  # noqa: E402

ROOT_NAME = "BT_SetRoot"


def _new_objects(before):
    return [o for o in bpy.data.objects if o.name not in before]


def import_model(path, keep_lights=True):
    """Import a model file; returns the new objects (cameras removed)."""
    before = {o.name for o in bpy.data.objects}
    ext = os.path.splitext(path)[1].lower()
    if ext == ".blend":
        with bpy.data.libraries.load(path, link=False) as (src, dst):
            dst.objects = list(src.objects)
        coll = bpy.data.collections.new("BT_Set")
        bpy.context.scene.collection.children.link(coll)
        for o in dst.objects:
            if o is not None:
                coll.objects.link(o)
    elif ext in (".glb", ".gltf"):
        bpy.ops.import_scene.gltf(filepath=path)
    elif ext == ".fbx":
        bpy.ops.import_scene.fbx(filepath=path)
    elif ext == ".obj":
        bpy.ops.wm.obj_import(filepath=path)
    elif ext in (".usd", ".usda", ".usdc", ".usdz"):
        bpy.ops.wm.usd_import(filepath=path)
    elif ext == ".dae":
        bpy.ops.wm.collada_import(filepath=path)
    else:
        raise ValueError("Cannot import " + ext + " files; use .blend, .glb/.gltf, .fbx, .obj, .usd or .dae.")
    objs = _new_objects(before)
    for o in list(objs):
        if o.type == "CAMERA" or (o.type == "LIGHT" and not keep_lights):
            bpy.data.objects.remove(o, do_unlink=True)
    objs = _new_objects(before)
    if not any(o.type == "MESH" for o in objs):
        raise RuntimeError("The imported file has no meshes.")
    return objs


def _bounds(objs):
    bpy.context.view_layer.update()
    lo, hi = Vector((1e18,) * 3), Vector((-1e18,) * 3)
    for o in objs:
        if o.type != "MESH":
            continue
        for c in o.bound_box:
            p = o.matrix_world @ Vector(c)
            lo = Vector(map(min, lo, p))
            hi = Vector(map(max, hi, p))
    return lo, hi


def root_objects(objs, scale, offset):
    """Parent the import to one empty that scales it to metres and moves the floor to z = 0."""
    root = bpy.data.objects.new(ROOT_NAME, None)
    bpy.context.scene.collection.objects.link(root)
    names = {o.name for o in objs}
    for o in objs:
        if o.parent is None or o.parent.name not in names:
            mw = o.matrix_world.copy()
            o.parent = root
            o.matrix_world = mw
    root.scale = (scale, scale, scale)
    root.location = Vector(offset)
    bpy.context.view_layer.update()
    return root


def _ray(origin, direction, dist=1e6):
    scene = bpy.context.scene
    dg = bpy.context.evaluated_depsgraph_get()
    hit, loc, normal, *_ = scene.ray_cast(dg, Vector(origin), Vector(direction), distance=dist)
    return (loc, normal) if hit else (None, None)


def measure(objs, opts):
    """Scale, offset, floor, open floor, focus, interior, camera (all in metres after scaling)."""
    lo, hi = _bounds(objs)
    scale = SL.unit_scale(list(hi - lo), opts.get("scale"))
    centre = (lo + hi) / 2
    # first pass: scale around the origin, centre in x/y, bottom at z=0
    root_objects(objs, scale, (-centre.x * scale, -centre.y * scale, -lo.z * scale))
    lo, hi = _bounds(objs)
    size = hi - lo
    n = 28
    floor_hits, points = [], []
    for i in range(n):
        for j in range(n):
            x = lo.x + size.x * (0.04 + 0.92 * i / (n - 1))
            y = lo.y + size.y * (0.04 + 0.92 * j / (n - 1))
            under, _ = _ray((x, y, lo.z - 1.0), (0, 0, 1))  # from below: is there any floor here
            if under is None:
                continue
            down, normal = _ray((x, y, under.z + 2.0), (0, 0, -1), 3.0)  # from inside the storey
            if down is not None and normal.z > 0.7:
                floor_hits.append(down.z)
                points.append((x, y, down.z))
    candidates = []
    for x, y, z in points:
        up, _ = _ray((x, y, z + 0.05), (0, 0, 1), 2.0)  # 2 m of headroom: not under a table or bed
        if up is not None:
            continue
        head = Vector((x, y, z + 1.5))
        reach = []
        for k in range(8):
            a = k * math.pi / 4
            hit, _ = _ray(head, Vector((math.cos(a), math.sin(a), 0)), 12.0)
            reach.append((hit - head).length if hit is not None else 12.0)
        candidates.append((x, y, z, reach))
    if opts.get("focus"):
        fx, fy = opts["focus"]
        floor = SL.floor_level([c[2] for c in candidates if math.hypot(c[0] - fx, c[1] - fy) < 1.5] or floor_hits)
    else:
        fx, fy, floor = SL.pick_focus(candidates, (0.0, 0.0))
    walkable = [(x, y) for x, y, z, _ in candidates if abs(z - floor) <= 0.12]
    ceiling, _ = _ray((fx, fy, floor + 0.1), (0, 0, 1), 40.0)
    interior = bool(opts["interior"]) if opts.get("interior") is not None else ceiling is not None
    head = Vector((fx, fy, floor + 1.5))
    clear = {}
    for k in range(16):
        yaw = k * 22.5
        d = math.radians(yaw)
        direction = Vector((math.sin(d), -math.cos(d), 0.04))
        hit, _ = _ray(head, direction.normalized(), 12.0)
        reach = (hit - head).length if hit is not None else 12.0
        clear[yaw] = reach
    yaw, dist = SL.pick_camera(clear, 5.5 if interior else 8.0)
    d = math.radians(yaw)
    cam = opts.get("camera") or {"pos": [fx + math.sin(d) * dist, fy - math.cos(d) * dist, floor + 1.55],
                                 "lens": 20 if interior else 28}
    # second pass: floor to z = 0 and the focus to the origin, as generated locations have it
    root = bpy.data.objects[ROOT_NAME]
    shift = Vector((-fx, -fy, -floor))
    root.location += shift
    bpy.context.view_layer.update()
    spots = SL.spots_near([(x - fx, y - fy) for x, y in walkable], (0.0, 0.0))
    cam = {"pos": [cam["pos"][0] - fx, cam["pos"][1] - fy, cam["pos"][2] - floor], "lens": cam.get("lens", 24)}
    return {"scale": scale, "offset": list(root.location), "floor": 0.0, "focus": [0.0, 0.0, 1.2],
            "spots": [[round(x, 3), round(y, 3), 0] for x, y in spots], "camera": cam, "interior": interior,
            "walkable": len(walkable), "size": [round(v, 2) for v in size], "yawClear": clear}


def load_set(set_json, night):
    """Import an installed set into the scene; returns a set_library.Location."""
    import set_library as S
    cfg = json.loads(Path(set_json).read_text(encoding="utf8"))
    model = str(Path(set_json).parent / cfg["model"])
    objs = import_model(model, cfg.get("keepLights", True))
    root_objects(objs, cfg["scale"], cfg["offset"])
    if cfg.get("interior"):
        _interior_light(night, cfg)
    return S.Location(cfg.get("name", "set"), Vector(cfg.get("focus", [0, 0, 1.2])),
                      [tuple(s) for s in cfg.get("spots") or [(0, 0, 0)]], cfg["camera"], bool(cfg.get("interior")),
                      ["Imported set: " + cfg.get("name", "")])


def _interior_light(night, cfg):
    """Imported rooms rarely bring usable lights: a soft ceiling light over the open floor."""
    data = bpy.data.lights.new("BT_SetFill", "AREA")
    data.shape, data.size = "DISK", 2.5
    data.energy = 450 if night else 700
    data.color = (1.0, 0.82, 0.6) if night else (1.0, 0.96, 0.9)
    obj = bpy.data.objects.new("BT_SetFill", data)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = (0, 0, 2.6)


def _render_preview(info, out):
    scene = bpy.context.scene
    cam = bpy.data.objects.new("BT_PreviewCam", bpy.data.cameras.new("BT_PreviewCam"))
    scene.collection.objects.link(cam)
    scene.camera = cam
    cam.location = info["camera"]["pos"]
    cam.data.lens = info["camera"]["lens"]
    d = Vector(info["focus"]) - cam.location
    cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    if info["interior"]:
        _interior_light(False, info)
    world = scene.world or bpy.data.worlds.new("BT_World")
    scene.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.8
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 16
    scene.cycles.use_denoising = True
    scene.render.resolution_x, scene.render.resolution_y = 640, 360
    scene.render.filepath = str(out)
    bpy.ops.render.render(write_still=True)


def install(source, set_dir, opts):
    set_dir = Path(set_dir)
    files_dir = set_dir / "files"
    if files_dir.exists():
        shutil.rmtree(files_dir)
    files_dir.mkdir(parents=True)
    src = Path(source)
    if src.is_dir():
        shutil.copytree(src, files_dir, dirs_exist_ok=True)
    elif src.suffix.lower() == ".zip":
        with zipfile.ZipFile(src) as z:
            for m in z.namelist():  # no paths outside the set folder
                target = (files_dir / m).resolve()
                if not str(target).startswith(str(files_dir.resolve())):
                    raise ValueError("Unsafe path in zip: " + m)
            z.extractall(files_dir)
        for inner in list(files_dir.rglob("*.zip")):  # Sketchfab-style zip inside a zip
            with zipfile.ZipFile(inner) as z:
                z.extractall(inner.parent)
    else:
        shutil.copy2(src, files_dir / src.name)
    every = [str(p) for p in files_dir.rglob("*") if p.is_file()]
    model = SL.main_model(every)
    if not model:
        raise RuntimeError("No model file found (looked for " + ", ".join(SL.MODEL_PRIORITY) + ").")
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    objs = import_model(model, opts.get("keepLights", True))
    info = measure(objs, opts)
    dg = bpy.context.evaluated_depsgraph_get()
    tris = 0
    for o in objs:
        if o.type == "MESH":
            tris += sum(len(p.vertices) - 2 for p in o.evaluated_get(dg).data.polygons)
    info.update({"name": opts.get("name") or Path(model).stem, "model": os.path.relpath(model, set_dir).replace("\\", "/"),
                 "objects": len(objs), "triangles": tris, "lights": sum(1 for o in objs if o.type == "LIGHT"),
                 "keepLights": opts.get("keepLights", True), "aliases": opts.get("aliases", []),
                 "source": opts.get("sourceLabel") or str(source)})
    preview = set_dir / "preview.png"
    try:
        _render_preview(info, preview)
        info["preview"] = "preview.png"
    except Exception as exc:  # the set still works without a preview
        info["previewError"] = str(exc)
    (set_dir / "set.json").write_text(json.dumps(info, indent=2), encoding="utf8")
    return info


def main():
    args = sys.argv[sys.argv.index("--") + 1:]
    cmd = args[0]
    result_path = Path(args[2]) / "set-install-result.json"
    try:
        if cmd != "install":
            raise ValueError("Unknown command " + cmd)
        opts = json.loads(Path(args[3]).read_text(encoding="utf8")) if len(args) > 3 else {}
        info = install(args[1], args[2], opts)
        result = {"ok": True, "set": info}
    except Exception as exc:
        result = {"ok": False, "error": f"{type(exc).__name__}: {exc}", "traceback": traceback.format_exc()[-3000:]}
    Path(args[2]).mkdir(parents=True, exist_ok=True)
    result_path.write_text(json.dumps(result, indent=2), encoding="utf8")
    print("SET_STATUS=" + ("ok" if result["ok"] else "failed"))


if __name__ == "__main__":
    main()
