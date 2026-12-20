"""Compose finished manga pages / manhwa strips in Blender (runs inside Blender).

blender --background --python page_composer.py -- <pages.json> <output_dir>

pages.json:
  {"mode": "manga|manhwa", "title": "...", "fontPath": "<optional .ttf/.otf>",
   "panels": [{"tone": "...png", "lines": "...png|null", "flat": "...png", "shot": "close",
               "heads": [{"name", "x", "y", "mouthX", "mouthY", "visible"}],
               "line": {"speaker": "Mara", "text": "..."}}]}

Each page is a flat scene seen by an orthographic camera: panel art on image planes
(manga: black-and-white screentone made from the tone render, in the shader; manhwa: full
colour), the line art on its own planes, panel frames, speech balloons with tails toward
the speaker's mouth, and lettering. Every layer is rendered separately with transparency,
then all together:

  <out>/page-NN/colour.png   manhwa colour or manga screentone, on white
  <out>/page-NN/lines.png    line art (transparent)
  <out>/page-NN/frames.png   panel borders (transparent)
  <out>/page-NN/balloons.png balloon shapes (transparent)
  <out>/page-NN/text.png     lettering (transparent)
  <out>/page-NN.png          the finished page
  <out>/layout.json          panel rects, crops, balloons, text: used for the Clip Studio PSD
                             and the Krita document (editable balloons and text)
"""
from __future__ import annotations

import json
import math
import sys
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import bpy  # type: ignore
import bmesh  # type: ignore
import page_logic as P  # noqa: E402

PX = 0.01  # Blender units per pixel


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def to3(x, y, z=0.0):
    return (x * PX, -y * PX, z)


def emission(name, color, alpha=1.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*color, 1)
    if alpha >= 1.0:
        nt.links.new(em.outputs[0], out.inputs["Surface"])
    else:
        tr = nt.nodes.new("ShaderNodeBsdfTransparent")
        mix = nt.nodes.new("ShaderNodeMixShader")
        mix.inputs[0].default_value = alpha
        nt.links.new(tr.outputs[0], mix.inputs[1])
        nt.links.new(em.outputs[0], mix.inputs[2])
        nt.links.new(mix.outputs[0], out.inputs["Surface"])
    return mat


def collection(name):
    col = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(col)
    return col


def quad(name, x, y, w, h, z, mat, col, uv=None):
    me = bpy.data.meshes.new(name)
    verts = [to3(x, y + h, z), to3(x + w, y + h, z), to3(x + w, y, z), to3(x, y, z)]
    me.from_pydata(verts, [], [(0, 1, 2, 3)])
    if uv:
        u0, v0, u1, v1 = uv
        layer = me.uv_layers.new(name="UV")
        for loop, (u, v) in zip(layer.data, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]):
            loop.uv = (u, v)
    me.materials.append(mat)
    obj = bpy.data.objects.new(name, me)
    col.objects.link(obj)
    return obj


def polygon(name, points, z, mat, col):
    me = bpy.data.meshes.new(name)
    me.from_pydata([to3(px, py, z) for px, py in points], [], [tuple(range(len(points)))])
    me.materials.append(mat)
    obj = bpy.data.objects.new(name, me)
    col.objects.link(obj)
    return obj


def ellipse_points(cx, cy, rx, ry, n=72):
    import math
    return [(cx + rx * math.cos(2 * math.pi * k / n), cy + ry * math.sin(2 * math.pi * k / n)) for k in range(n)]


def grow(points, cx, cy, d):
    """Points pushed outward from (cx, cy) by d pixels (outline shapes)."""
    import math
    out = []
    for px, py in points:
        vx, vy = px - cx, py - cy
        L = math.hypot(vx, vy) or 1.0
        out.append((px + vx / L * d, py + vy / L * d))
    return out


def image(path):
    img = bpy.data.images.load(str(path), check_existing=True)
    img.alpha_mode = "STRAIGHT"
    return img


def art_material(name, tone_path, mode, page_w, page_h, cell=7.0, ink=False, drawn=False):
    """Manhwa: the colour art as is. Manga: B/W at page resolution. With ink=True the art is an
    ink plan from scene_builder (grey levels: 0 solid black, 1/3 hatching, 2/3 dot tone, 1 paper);
    otherwise screentone steps are cut from the render's brightness."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = image(tone_path)
    tex.interpolation = "Cubic"
    nt.links.new(em.outputs[0], out.inputs["Surface"])
    if mode != "manga":
        nt.links.new(tex.outputs["Color"], em.inputs["Color"])
        return mat
    if drawn:
        # a redrawn manga panel already has its inks and tones: keep it, in grey
        bw = nt.nodes.new("ShaderNodeRGBToBW")
        nt.links.new(tex.outputs["Color"], bw.inputs[0])
        nt.links.new(bw.outputs[0], em.inputs["Color"])
        return mat
    tex.image.colorspace_settings.name = "Non-Color" if ink else "sRGB"

    def m(op, a, b=None, clamp=False):
        n = nt.nodes.new("ShaderNodeMath")
        n.operation = op
        n.use_clamp = clamp
        for i, v in enumerate((a, b)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                nt.links.new(v, n.inputs[i])
        return n.outputs[0]

    bw = nt.nodes.new("ShaderNodeRGBToBW")
    nt.links.new(tex.outputs["Color"], bw.inputs[0])
    coord = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(coord.outputs["Window"], sep.inputs[0])
    px = m("MULTIPLY", sep.outputs["X"], float(page_w))
    py = m("MULTIPLY", sep.outputs["Y"], float(page_h))
    u = m("DIVIDE", m("ADD", px, py), cell * 1.4142)     # 45 degree screen, like printed tone
    v = m("DIVIDE", m("SUBTRACT", px, py), cell * 1.4142)
    fu = m("SUBTRACT", m("FRACT", u), 0.5)
    fv = m("SUBTRACT", m("FRACT", v), 0.5)
    dist = m("SQRT", m("ADD", m("MULTIPLY", fu, fu), m("MULTIPLY", fv, fv)))
    if ink:
        g = bw.outputs[0]
        black = m("LESS_THAN", g, 1 / 6)
        hatch_zone = m("MULTIPLY", m("SUBTRACT", 1.0, black), m("LESS_THAN", g, 0.5))
        tone_zone = m("MULTIPLY", m("GREATER_THAN", g, 0.5), m("LESS_THAN", g, 5 / 6))
        # hatching: parallel 45 degree pen strokes; tone: ~22% dots on the same screen
        strokes = m("LESS_THAN", m("FRACT", m("DIVIDE", m("SUBTRACT", px, py), cell * 1.3)), 0.34)
        dots = m("LESS_THAN", dist, 0.265)
        ink_amt = m("ADD", m("ADD", black, m("MULTIPLY", hatch_zone, strokes)), m("MULTIPLY", tone_zone, dots), clamp=True)
        paper = m("SUBTRACT", 1.0, ink_amt)
        comb = nt.nodes.new("ShaderNodeCombineColor")
        for k in range(3):
            nt.links.new(paper, comb.inputs[k])
        nt.links.new(comb.outputs[0], em.inputs["Color"])
        return mat
    # linear -> perceptual brightness, then levels: paper white above 0.8, solid black below 0.1
    light = m("POWER", bw.outputs[0], 1 / 2.2)
    level = m("DIVIDE", m("SUBTRACT", light, 0.1), 0.7, clamp=True)
    dark = m("SUBTRACT", 1.0, level)
    # stepped tones like cut screentone: paper, 20%, 40%, solid black
    stepped = m("ADD", m("ADD", m("MULTIPLY", m("GREATER_THAN", dark, 0.38), 0.2),
                         m("MULTIPLY", m("GREATER_THAN", dark, 0.62), 0.2)),
                m("MULTIPLY", m("GREATER_THAN", dark, 0.86), 0.6))
    radius = m("SQRT", m("DIVIDE", stepped, 3.14159))
    ink = m("LESS_THAN", dist, radius)
    paper = m("SUBTRACT", 1.0, ink)
    comb = nt.nodes.new("ShaderNodeCombineColor")
    for k in range(3):
        nt.links.new(paper, comb.inputs[k])
    nt.links.new(comb.outputs[0], em.inputs["Color"])
    return mat


def lines_material(name, lines_path):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (0, 0, 0, 1)
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = image(lines_path)
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(tex.outputs["Alpha"], mix.inputs[0])
    nt.links.new(tr.outputs[0], mix.inputs[1])
    nt.links.new(em.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    return mat


def text_object(name, lines, cx, cy, font_px, font, z, mat, col, bold=0.0, angle=0.0):
    curve = bpy.data.curves.new(name, "FONT")
    curve.offset = bold * font_px * PX * 0.05  # thicker strokes (shouts, sound effects)
    curve.body = "\n".join(lines)
    curve.align_x = "CENTER"
    curve.align_y = "CENTER"
    curve.size = font_px * PX
    curve.space_line = 1.05
    if font:
        curve.font = font
    curve.materials.append(mat)
    obj = bpy.data.objects.new(name, curve)
    obj.location = to3(cx, cy, z)
    obj.rotation_euler = (0, 0, math.radians(angle))
    col.objects.link(obj)
    return obj


def sfx_text(name, fx, font, ink, paper, col):
    """Sound-effect lettering: heavy letters with a thick white outline round black ink."""
    size = fx["size"]
    # fx["angle"] is clockwise on the page (as in SVG); Blender turns counter-clockwise seen from the camera
    text_object(name + "Outline", [fx["text"]], fx["cx"], fx["cy"], size, font, 0.085, paper, col, bold=2.6, angle=-fx["angle"])
    text_object(name, [fx["text"]], fx["cx"], fx["cy"], size, font, 0.09, ink, col, bold=0.9, angle=-fx["angle"])


def render(scene, path, show, transparent):
    for col in scene.collection.children:
        col.hide_render = col.name not in show
    scene.render.film_transparent = transparent
    scene.render.image_settings.color_mode = "RGBA" if transparent else "RGB"
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    return str(path)


def load_rgba(path, w, h):
    """PNG -> uint8 (H, W, 4), top row first."""
    import numpy as np
    img = bpy.data.images.load(str(path))
    if tuple(img.size) != (w, h):
        raise ValueError(f"{path} is {tuple(img.size)}, expected {(w, h)}")
    buf = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(buf)
    bpy.data.images.remove(img)
    return (np.clip(buf.reshape(h, w, 4)[::-1], 0, 1) * 255 + 0.5).astype(np.uint8)


def compose_page(cfg, page, n, out, font_path=None):
    reset()
    # load the font after the reset: read_factory_settings frees every datablock, a font loaded before
    # it would be a dangling reference ("StructRNA of type VectorFont has been removed")
    font = bpy.data.fonts.load(font_path, check_existing=True) if font_path else None
    scene = bpy.context.scene
    mode = cfg.get("mode", "manga")
    W, H = page["width"], page["height"]
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    # panels sit on whole pixels: a box filter keeps their edges exact (the default 1.5 px Gaussian
    # with a few samples left a dotted seam along every panel border); 16+ samples smooth the lettering
    scene.cycles.samples = max(16, int(cfg.get("samples", 6)))
    scene.cycles.pixel_filter_type = "BOX"
    scene.cycles.filter_width = 1.0
    scene.cycles.use_denoising = False
    scene.render.resolution_x, scene.render.resolution_y = W, H
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    world = bpy.data.worlds.new("Page")
    world.color = (1, 1, 1)
    scene.world = world
    cam = bpy.data.objects.new("PageCam", bpy.data.cameras.new("PageCam"))
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = max(W, H) * PX
    cam.location = (W * PX / 2, -H * PX / 2, 10)
    scene.collection.objects.link(cam)
    scene.camera = cam

    art, lines_col, frames, balloons, text = (collection(n_) for n_ in ("Art", "Lines", "Frames", "Balloons", "Text"))
    white, black = emission("White", (1, 1, 1)), emission("Black", (0, 0, 0))
    # a little bigger than the frame: an exact fit leaves a grey seam of world on the image border
    quad("Paper", -8, -8, W + 16, H + 16, 0.0, white, art)
    border = 6 if mode == "manga" else 0
    layout = {"index": n, "width": W, "height": H, "mode": mode, "readingOrder": page.get("readingOrder"), "panels": [], "balloons": []}
    font_px = 34 if mode == "manga" else 30
    vector_panels = []
    for k, slot in enumerate(page["panels"]):
        panel = cfg["panels"][slot["index"]]
        x, y, w, h = slot["rect"]
        src = panel.get("tone") if mode == "manga" else (panel.get("tone") if panel.get("lines") else panel.get("flat"))
        src = src or panel.get("flat")
        redrawn = bool(panel.get("redraw"))
        if redrawn:  # krita.redraw: the AI-redrawn panel replaces the 3D art
            src = panel["redraw"]
        img = image(src)
        focus = P.head_focus(panel.get("heads"))
        crop = P.cover_crop(img.size[0], img.size[1], w, h, focus)
        quad(f"Panel{k}", x, y, w, h, 0.01, art_material(f"Art{k}", src, mode, W, H, ink=panel.get("style") == "manga" and not redrawn,
                                                         drawn=redrawn), art, crop)
        if panel.get("lines") and (not redrawn or panel.get("redrawKeepLines")):
            quad(f"Lines{k}", x, y, w, h, 0.02, lines_material(f"LinesMat{k}", panel["lines"]), lines_col, crop)
        if panel.get("strokes") and Path(panel["strokes"]).exists():
            # Blender's line art as editable vectors, placed exactly like the panel art
            try:
                data = json.loads(Path(panel["strokes"]).read_text())
                vector_panels.append({"index": slot["index"], "rect": [x, y, w, h], "strokes": P.strokes_to_page(
                    data["strokes"], data["width"], data["height"], crop, (x, y, w, h))})
            except Exception as exc:  # the raster lines still hold
                layout.setdefault("warnings", []).append(f"panel {slot['index']}: vector lines skipped ({exc})")
        if panel.get("motion"):  # a fast-motion panel: focus lines rushing in from the frame edges
            for j, tri in enumerate(P.speed_lines((x, y, w, h), seed=k)):
                polygon(f"Speed{k}_{j}", tri, 0.025, black, lines_col)
        if border:
            for bx, by, bw, bh in ((x - border, y - border, w + 2 * border, border), (x - border, y + h, w + 2 * border, border),
                                   (x - border, y, border, h), (x + w, y, border, h)):
                quad(f"Frame{k}", bx, by, bw, bh, 0.03, black, frames)
        layout["panels"].append({"index": slot["index"], "rect": [x, y, w, h], "crop": crop, "source": src, "drawn": redrawn, "lines": panel.get("lines") if (not redrawn or panel.get("redrawKeepLines")) else None,
                                 "style": panel.get("style"),
                                 # the panel camera's vanishing points on the page: Krita's perspective rulers
                                 "vanishing": P.vanishing_to_page(panel.get("vanishing"), crop, (x, y, w, h))})
        boxes = []
        if panel.get("caption"):  # narration: a box in the top-left corner
            c = P.caption_box((x, y, w, h), panel["caption"], font_px=int(font_px * 0.85), max_chars=26)
            boxes.append((c["x"], c["y"], c["w"], c["h"]))
            quad(f"CaptionLine{k}", c["x"] - 3, c["y"] - 3, c["w"] + 6, c["h"] + 6, 0.04, black, balloons)
            quad(f"Caption{k}", c["x"], c["y"], c["w"], c["h"], 0.06, white, balloons)
            text_object(f"CaptionText{k}", c["lines"], c["cx"], c["cy"], c["fontPx"], font, 0.08, black, text)
            layout["balloons"].append({**c, "kind": "caption", "panel": slot["index"]})
        heads_px = [P.image_to_panel(hd["x"], hd["y"], crop, (x, y, w, h)) for hd in panel.get("heads") or [] if hd.get("visible")]
        line = panel.get("line")
        if line and line.get("text") and line.get("kind") == "chant":  # a crowd shouting: burst balloons
            for j, b in enumerate(P.chant_balloons((x, y, w, h), line["text"], font_px=font_px, count=3, seed=k * 7, avoid=boxes)):
                pts = P.burst_points(b["cx"], b["cy"], b["rx"], b["ry"], seed=b["seed"])
                polygon(f"ChantLine{k}_{j}", grow(pts, b["cx"], b["cy"], 4), 0.04, black, balloons)
                polygon(f"Chant{k}_{j}", pts, 0.06, white, balloons)
                text_object(f"ChantText{k}_{j}", b["lines"], b["cx"], b["cy"], font_px, font, 0.08, black, text, bold=0.6)
                layout["balloons"].append({**b, "kind": "chant", "panel": slot["index"]})
            line = None
        if panel.get("sfx"):  # sound effects: big tilted letters, white with a black outline, off the faces
            fx = P.sfx_layout((x, y, w, h), panel["sfx"], avoid=boxes, focus=heads_px)
            sfx_text(f"Sfx{k}", fx, font, black, white, text)
            layout["balloons"].append({**fx, "kind": "sfx", "panel": slot["index"]})
        if not line or not line.get("text"):
            continue
        head = mouth = None
        for hd in panel.get("heads") or []:
            if hd.get("name") == line.get("speaker") and hd.get("visible"):
                head = P.image_to_panel(hd["x"], hd["y"], crop, (x, y, w, h))
                mouth = P.image_to_panel(hd.get("mouthX", hd["x"]), hd.get("mouthY", hd["y"]), crop, (x, y, w, h))
        if head and not (x <= head[0] <= x + w and y <= head[1] <= y + h):
            head = mouth = None  # cropped out of the panel
        if line.get("kind") == "thought":  # a thought: a soft box, no tail
            b = P.thought_box((x, y, w, h), line["text"], font_px=font_px, max_chars=20, head=head, avoid=boxes)
            b.update({"speaker": line.get("speaker"), "panel": slot["index"], "kind": "thought"})
            layout["balloons"].append(b)
            pts = P.rounded_rect_points(b["x"], b["y"], b["w"], b["h"], b["radius"])
            polygon(f"ThoughtLine{k}", grow(pts, b["cx"], b["cy"], 3), 0.04, black, balloons)
            polygon(f"Thought{k}", pts, 0.06, white, balloons)
            text_object(f"Text{k}", b["lines"], b["cx"], b["cy"], font_px, font, 0.08, black, text)
            continue
        b = P.balloon((x, y, w, h), line["text"], mouth, head, font_px=font_px,
                      max_chars=14 if mode == "manga" else 20, upper=(mode == "manga"))
        b["speaker"] = line.get("speaker")
        b["panel"] = slot["index"]
        layout["balloons"].append(b)
        pts = ellipse_points(b["cx"], b["cy"], b["rx"], b["ry"])
        outline = 4
        polygon(f"BalloonLine{k}", grow(pts, b["cx"], b["cy"], outline), 0.04, black, balloons)
        polygon(f"Balloon{k}", pts, 0.06, white, balloons)
        if b["tail"]:
            t = b["tail"]
            cxm, cym = sum(p[0] for p in t) / 3, sum(p[1] for p in t) / 3
            polygon(f"TailLine{k}", grow(t, cxm, cym, outline * 1.6), 0.05, black, balloons)
            polygon(f"Tail{k}", t, 0.07, white, balloons)
        text_object(f"Text{k}", b["lines"], b["cx"], b["cy"], font_px, font, 0.08, black, text)

    d = out / f"page-{n:02d}"
    d.mkdir(parents=True, exist_ok=True)
    files = {
        "colour": render(scene, d / "colour.png", {"Art"}, False),
        "lines": render(scene, d / "lines.png", {"Lines"}, True),
        "frames": render(scene, d / "frames.png", {"Frames"}, True),
        "balloons": render(scene, d / "balloons.png", {"Balloons"}, True),
        "text": render(scene, d / "text.png", {"Text"}, True),
        "page": render(scene, out / f"page-{n:02d}.png", {"Art", "Lines", "Frames", "Balloons", "Text"}, False),
    }
    if vector_panels:
        svg = d / "lines.svg"
        svg.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d">%s</svg>'
                       % (W, H, W, H, P.lines_svg_body(vector_panels)))
        files["linesSvg"] = str(svg)
        layout["vectorStrokes"] = sum(len(p["strokes"]) for p in vector_panels)
    guides = P.perspective_guides_svg_body(layout["panels"])
    if guides:  # each panel's perspective from its camera, as guide lines (Clip Studio, any app)
        gpath = d / "perspective.svg"
        gpath.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d">%s</svg>'
                         % (W, H, W, H, guides))
        files["perspectiveSvg"] = str(gpath)
    layout["files"] = files
    # the same layers as one layered PSD (opens in Clip Studio Paint with names and blend modes)
    try:
        import psd_writer
        names = [("Screentone" if mode == "manga" else "Colour", "colour", "norm"), ("Lines", "lines", "mul "),
                 ("Frames", "frames", "norm"), ("Balloons", "balloons", "norm"), ("Lettering", "text", "norm")]
        layers = [{"name": nm, "rgba": load_rgba(files[key], W, H), "blend": blend} for nm, key, blend in names]
        psd = out / f"page-{n:02d}.psd"
        psd_writer.write_psd(str(psd), W, H, layers, load_rgba(files["page"], W, H))
        files["psd"] = str(psd)
    except Exception as exc:  # the PNG layers are still there
        layout["psdError"] = f"{type(exc).__name__}: {exc}"
    return layout


def main():
    args = sys.argv[sys.argv.index("--") + 1:]
    cfg = json.loads(Path(args[0]).read_text(encoding="utf8"))
    out = Path(args[1])
    out.mkdir(parents=True, exist_ok=True)
    report = {"status": "running", "errors": [], "warnings": [], "pages": []}
    try:
        panels = cfg.get("panels") or []
        if not panels:
            raise ValueError("No panels to compose.")
        mode = cfg.get("mode", "manga")
        pages = P.manhwa_strips(panels) if mode == "manhwa" else P.manga_pages(panels)
        for n, page in enumerate(pages, start=1):
            font = None
            if cfg.get("fontPath") and Path(cfg["fontPath"]).exists():
                font = cfg["fontPath"]
            elif cfg.get("fontPath") and n == 1:
                report["warnings"].append(f"Font not found: {cfg['fontPath']}; used Blender's built-in font.")
            report["pages"].append(compose_page(cfg, page, n, out, font))
            if font is None and n == 1 and not cfg.get("fontPath"):
                report["warnings"].append("No lettering font set; used Blender's built-in font. Set a comic font in Settings for production lettering.")
        report["status"] = "succeeded"
    except Exception as exc:
        report["status"] = "failed"
        report["errors"].append(f"{type(exc).__name__}: {exc}")
        report["traceback"] = traceback.format_exc()[-3000:]
    (out / "layout.json").write_text(json.dumps(report, indent=2), encoding="utf8")
    print("PAGES_STATUS=" + report["status"])


if __name__ == "__main__":
    main()
