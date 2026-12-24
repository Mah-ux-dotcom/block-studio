"""Draws a character's full figure from the artist's rough face sketch: Blender side of character.figure.

  blender --background --python figure_builder.py -- config.json out_dir

config: {"name", "face": sketch file or null, "pose": "guard|stand", "expression": "calm|glare|grit|shout",
         "eyes": [r, g, b], "views": ["full", "head", "back"], "scale": 1.0}
Per view: a coloured picture, the line art alone, and a layered PSD (ink, colour, flat colour, backdrop).
No image generation: the sketch is measured, a 3D body is bent to it, and rules draw the ink and colour.
"""
from __future__ import annotations

import json
import math
import sys
import tempfile
import time
import traceback
import struct
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bpy  # type: ignore  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Vector  # type: ignore  # noqa: E402

import face_guide as FG  # noqa: E402
import figure as F  # noqa: E402
import figure_paint as P  # noqa: E402
import psd_writer  # noqa: E402

# the plain adult proportions, used when there is no sketch or a feature cannot be read
PLAIN = {"eye_z": 1.0, "brow_z": 1.16, "nose_z": 0.63, "mouth_z": 0.385, "eye_x": 0.27, "eye_half": 0.1, "nose_half": 0.11, "mouth_half": 0.18,
         "jaw": [], "guessed": []}
# view: (turn round the figure, distance, camera height above target, lens, picture size)
VIEWS = {"full": (-22, 8.2, -0.2, 88, (1820, 2660)), "back": (165, 8.0, -0.2, 88, (1820, 2660)), "head": (4, 2.0, -0.42, 125, (1200, 1200))}


def read_picture(path):
    img = bpy.data.images.load(str(path))
    a = np.empty(img.size[0] * img.size[1] * 4, dtype=np.float32)
    img.pixels.foreach_get(a)
    a = a.reshape(img.size[1], img.size[0], 4)[::-1].copy()
    bpy.data.images.remove(img)
    return a


def bytes_of(a):
    return (np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8)


def write_png(path, a):
    a = bytes_of(a)
    h, w, n = a.shape
    raw = np.concatenate([np.zeros((h, 1), np.uint8), a.reshape(h, w * n)], axis=1).tobytes()
    chunk = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))  # noqa: E731
    head = struct.pack(">IIBBBBB", w, h, 8, {3: 2, 4: 6}[n], 0, 0, 0)
    Path(path).write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", head) + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b""))


def build(sketch, pose, expression):
    rig, parts = F.body(expression)
    marks = F.head_marks(parts[0], parts[1])
    pins = F.carve(parts[0], rig)
    grow = F.fit_head(parts, sketch, marks)
    F.mark_regions(parts[0], sketch, marks, pins)
    F.mark_gums(parts[2], expression == "grit")
    F.hair(parts[0], rig)
    F.pose(rig, pose, parts)
    _, folds = F.trousers(rig, parts[0])
    return rig, {**F.settle(rig, parts, pins), **folds}, grow


def draw(view, rig, strokes, grow, eyes, scale, out, folder):
    az, distance, height, lens, size = VIEWS[view]
    size = tuple(int(round(s * scale)) for s in size)
    head = rig.matrix_world @ rig.pose.bones["head"].head
    target = head + Vector((0, -0.04, 0.035)) if view == "head" else Vector((head.x * 0.4, head.y * 0.4, 1.0)) if view == "full" else Vector((0, 0, 1.04))
    cam = F.camera(target, az, distance, height, lens)
    r = math.radians(az)
    turned = lambda x, y, z: (x * math.cos(r) - y * math.sin(r), x * math.sin(r) + y * math.cos(r), z)  # noqa: E731
    p = F.passes(cam, size, turned(0.58, 0.72, -0.72), turned(-0.8, -0.75, -0.25), folder)
    lines = {n: F.on_paper(cam, size, q) for n, q in strokes.items()}
    iris = F.irises(cam, size, bpy.data.objects["FG_Eyes"], rig, 0.0062 * grow)
    span = F.on_paper(cam, size, [head, head + Vector((0, 0, 0.2))])
    layers = P.paint(p, lines, iris, eyes, abs(float(span[0, 1] - span[1, 1])))
    back = P.backdrop(size[1], size[0])
    done = P.finish(layers, back)
    files = {k: str(out / f"{view}-{k}.{e}") for k, e in (("colour", "png"), ("lines", "png"), ("layers", "psd"))}
    write_png(files["colour"], done)
    write_png(files["lines"], P.line_art(layers))
    a = layers["alpha"][..., None]
    ink = np.concatenate([np.broadcast_to(P.INK, a.shape[:2] + (3,)), layers["ink"][..., None]], axis=2)
    sheet = [("Backdrop", np.concatenate([back, np.ones_like(a)], axis=2)), ("Flat colour", np.concatenate([layers["flat"], a], axis=2)),
             ("Light and shadow", np.concatenate([layers["colour"], a], axis=2)), ("Line art", ink)]
    psd_writer.write_psd(files["layers"], size[0], size[1], [{"name": n, "rgba": bytes_of(x)} for n, x in sheet], bytes_of(done))
    return files


def main():
    args = sys.argv[sys.argv.index("--") + 1:]
    cfg, out = json.loads(Path(args[0]).read_text(encoding="utf8")), Path(args[1])
    out.mkdir(parents=True, exist_ok=True)
    began = time.time()
    report = {"status": "running", "views": {}, "warnings": [], "errors": []}
    try:
        sketch = dict(PLAIN)
        if cfg.get("face"):
            ink = FG.read(read_picture(cfg["face"]))
            sketch = FG.features(ink, FG.measure(ink))
            if sketch["guessed"]:
                report["warnings"].append("Could not find these in the sketch, so usual proportions were used: " + ", ".join(sketch["guessed"]) + ".")
        report["measured"] = sketch
        pose = cfg.get("pose") if cfg.get("pose") in F.POSES else "guard"
        expression = cfg.get("expression") if cfg.get("expression") in F.FACES else "grit"
        eyes = tuple(int(c) for c in cfg.get("eyes") or (46, 190, 92))
        views = [v for v in cfg.get("views") or list(VIEWS) if v in VIEWS]
        # the back is clearest standing, with the arms down
        for stance, wanted in ((pose, [v for v in views if v != "back"]), ("stand", [v for v in views if v == "back"])):
            if not wanted:
                continue
            rig, strokes, grow = build(sketch, stance, expression)
            for view in wanted:
                with tempfile.TemporaryDirectory(dir=out) as folder:
                    report["views"][view] = draw(view, rig, strokes, grow, eyes, float(cfg.get("scale") or 1), out, folder)
        report.update({"status": "succeeded", "pose": pose, "expression": expression, "seconds": round(time.time() - began)})
    except Exception as exc:
        report["status"] = "failed"
        report["errors"].append(f"{type(exc).__name__}: {exc}")
        report["traceback"] = traceback.format_exc()[-3000:]
    (out / "figure-report.json").write_text(json.dumps(report, indent=2), encoding="utf8")
    print("FIGURE_STATUS=" + report["status"])


if __name__ == "__main__":
    main()
