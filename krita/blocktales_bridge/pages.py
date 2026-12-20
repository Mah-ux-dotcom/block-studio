"""Build layered Krita pages from the Blender page composer's layout.json.

Used by the BlockTales Bridge plugin (inside a running Krita) and by kritarunner
(headless, see krita/kritarunner_pages.py). For every page:

  paint layers  Colour / Screentone, Lines (Multiply), Frames  - from the Blender layer renders
  vector layer  Balloons - one editable ellipse + tail path per balloon
  vector layer  Lettering - editable SVG text, one text shape per balloon
  -> page-NN.kra, and page-NN.png exported by Krita itself
"""
import os
from xml.sax.saxutils import escape

from krita import InfoObject, Krita

try:  # Krita 5 ships PyQt5; Krita 6 moves to Qt6
    from PyQt5.QtGui import QImage
except ImportError:  # pragma: no cover
    from PyQt6.QtGui import QImage

DPI = {"manga": 200.0, "manhwa": 150.0}


def _argb(path):
    img = QImage(path)
    if img.isNull():
        raise ValueError("Krita could not read " + path)
    fmt = QImage.Format_ARGB32 if hasattr(QImage, "Format_ARGB32") else QImage.Format.Format_ARGB32
    return img.convertToFormat(fmt)


def _paint_layer(doc, name, path, blending=None):
    img = _argb(path)
    node = doc.createNode(name, "paintlayer")
    bits = img.constBits()
    bits.setsize(img.width() * img.height() * 4)
    node.setPixelData(bytes(bits), 0, 0, img.width(), img.height())  # ARGB32 in memory = BGRA = Krita RGBA U8
    if blending:
        node.setBlendingMode(blending)
    return node


def _svg(page, dpi, body):
    w, h = page["width"], page["height"]
    pt = 72.0 / dpi  # Krita places vector shapes in points; the viewBox keeps pixel coordinates
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="%.3fpt" height="%.3fpt" viewBox="0 0 %d %d">%s</svg>'
            % (w * pt, h * pt, w, h, body))


def _burst(b):
    import math
    import random
    rng = random.Random(b.get("seed", 0))
    n = 16
    pts = []
    for k in range(n * 2):
        a = 2 * math.pi * k / (n * 2)
        f = (1 + 0.22 * rng.uniform(0.7, 1.3)) if k % 2 == 0 else (1 - 0.22 * 0.35)
        pts.append("%.1f %.1f" % (b["cx"] + b["rx"] * f * math.cos(a), b["cy"] + b["ry"] * f * math.sin(a)))
    return "M " + " L ".join(pts) + " Z"


def balloons_svg(page, dpi):
    parts = []
    for b in page.get("balloons", []):
        kind = b.get("kind")
        if kind == "sfx":
            continue  # drawn as lettering
        if kind in ("caption", "thought"):
            r = b.get("radius", 0) if kind == "thought" else 0
            parts.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" rx="%.1f" fill="#ffffff" stroke="#000000" stroke-width="%d"/>'
                         % (b["x"], b["y"], b["w"], b["h"], r, 3 if kind == "thought" else 4))
            continue
        if kind == "chant":
            parts.append('<path d="%s" fill="#ffffff" stroke="#000000" stroke-width="4" stroke-linejoin="miter"/>' % _burst(b))
            continue
        if b.get("tail"):
            (x1, y1), (x2, y2), (tx, ty) = b["tail"]
            # tail first, then the ellipse over its base: one clean outline
            parts.append('<path d="M %.1f %.1f L %.1f %.1f L %.1f %.1f Z" fill="#ffffff" stroke="#000000" stroke-width="4" stroke-linejoin="round"/>'
                         % (x1, y1, tx, ty, x2, y2))
        parts.append('<ellipse cx="%.1f" cy="%.1f" rx="%.1f" ry="%.1f" fill="#ffffff" stroke="#000000" stroke-width="4"/>'
                     % (b["cx"], b["cy"], b["rx"], b["ry"]))
    return _svg(page, dpi, "".join(parts))


def text_svg(page, dpi, font_family):
    parts = []
    for b in page.get("balloons", []):
        if b.get("kind") == "sfx":
            parts.append('<text text-anchor="middle" transform="rotate(%.1f %.1f %.1f)" font-family="%s" font-size="%.1f" font-weight="900" '
                         'fill="#000000" stroke="#ffffff" stroke-width="%.1f" paint-order="stroke"><tspan x="%.1f" y="%.1f">%s</tspan></text>'
                         % (b["angle"], b["cx"], b["cy"], escape(font_family), b["size"], b["size"] * 0.12, b["cx"], b["cy"] + b["size"] * 0.35,
                            escape(b["text"])))
            continue
        size = b.get("fontPx", 32)
        lines = b.get("lines") or []
        top = b["cy"] - (len(lines) - 1) * size * 1.15 / 2 + size * 0.35
        spans = "".join('<tspan x="%.1f" y="%.1f">%s</tspan>' % (b["cx"], top + i * size * 1.15, escape(t)) for i, t in enumerate(lines))
        parts.append('<text text-anchor="middle" font-family="%s" font-size="%.1f" font-weight="bold" fill="#000000">%s</text>'
                     % (escape(font_family), size, spans))
    return _svg(page, dpi, "".join(parts))


def _settle(doc, seconds=3.0):
    """Vector layers render through Krita's event loop; a script that holds the loop
    (kritarunner) must let it run, or saving waits forever for the shape layers."""
    import time
    try:
        from PyQt5.QtWidgets import QApplication
    except ImportError:  # pragma: no cover
        from PyQt6.QtWidgets import QApplication
    end = time.time() + seconds
    while time.time() < end:
        QApplication.processEvents()
        time.sleep(0.02)
    doc.refreshProjection()
    end = time.time() + 1.0
    while time.time() < end:
        QApplication.processEvents()
        time.sleep(0.02)
    doc.waitForDone()


def _filter(name, **props):
    flt = Krita.instance().filter(name)
    if flt is None:
        raise RuntimeError("Krita has no filter " + name)
    cfg = flt.configuration()
    for k, v in props.items():
        cfg.setProperty(k, v)
    flt.setConfiguration(cfg)
    return flt


def _apply(doc, node, name, **props):
    """Run one of Krita's filters on a paint layer (destructive, on that layer only)."""
    _filter(name, **props).apply(node, 0, 0, doc.width(), doc.height())  # returns nothing in Krita 5.2
    doc.waitForDone()


def _levels(black_in=0.0, white_in=1.0, gamma=1.0, black_out=0.0, white_out=1.0):
    """Krita 5 levels settings: "in-black;in-white;gamma;out-black;out-white", 0..1."""
    return {"mode": "lightness", "lightness": "%g;%g;%g;%g;%g" % (black_in, white_in, gamma, black_out, white_out)}


def _filter_layer(doc, name, filter_name, **props):
    """A Krita filter layer: non-destructive, adjustable later in Krita (Layer Properties)."""
    from krita import Selection
    sel = Selection()
    sel.select(0, 0, doc.width(), doc.height(), 255)
    return doc.createFilterLayer(name, _filter(filter_name, **props), sel)


def light_svg(page, dpi):
    """Per panel: a warm light falling from the top-left and a cool shade toward the bottom,
    as painted in manhwa. Vector gradients, editable in Krita."""
    defs, body = [], []
    for i, panel in enumerate(page.get("panels", [])):
        x, y, w, h = panel["rect"]
        defs.append('<linearGradient id="l%d" x1="0" y1="0" x2="1" y2="1">'
                    '<stop offset="0" stop-color="#fff1d6" stop-opacity="0.85"/>'
                    '<stop offset="0.55" stop-color="#ffe2b8" stop-opacity="0"/>'
                    '<stop offset="1" stop-color="#3a2b5c" stop-opacity="0.55"/></linearGradient>' % i)
        body.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="url(#l%d)"/>' % (x, y, w, h, i))
    return _svg(page, dpi, "<defs>%s</defs>%s" % ("".join(defs), "".join(body)))


FINISH_STEPS = {
    "manhwa": ["Lines tinted dark brown (levels + colour balance)",
               "Glow layer: brights blurred, Screen 45%",
               "Light layer: warm key / cool shade per panel, Overlay 55%",
               "Colour grade filter layer (saturation +14)",
               "Warm balance filter layer (colour balance)",
               "Sharpen filter layer (unsharp mask)"],
    "manga": ["Ink crisp filter layer (levels: true black, paper white)",
              "Sharpen filter layer (unsharp mask)"],
}


def finish_page(doc, root, nodes, page, dpi):
    """Krita's finishing pass over the Blender layers, with Krita's own filters and layers.
    Everything added is a separate layer (or a filter layer) so it can be tuned or deleted."""
    mode = page.get("mode", "manga")
    base, lines = nodes.get("colour"), nodes.get("lines")
    top = base
    # panels already redrawn and finished (krita.redraw) are coloured art: a light touch, or the grade
    # stacks on the finishing and blows out whites and colours. The layers stay, to turn up by hand.
    panels = page.get("panels") or []
    drawn = bool(panels) and all(p.get("drawn") for p in panels)
    k = {"glow": 0.18, "light": 0.22, "sat": 3, "sharpen": False} if drawn else {"glow": 0.45, "light": 0.55, "sat": 14, "sharpen": True}
    if mode == "manhwa" and base is not None:
        if lines is not None:
            # manhwa line colour: very dark warm brown instead of flat black
            _apply(doc, lines, "levels", **_levels(black_out=0.15))
            _apply(doc, lines, "colorbalance", cyan_red_shadows=14, yellow_green_shadows=-4, magenta_blue_shadows=-10,
                   preserve_luminosity=False)
        glow = base.duplicate()
        glow.setName("Glow")
        root.addChildNode(glow, top)
        _apply(doc, glow, "levels", **_levels(black_in=0.69))
        r = max(4, int(round(min(doc.width(), doc.height()) * 0.02)))
        _apply(doc, glow, "gaussian blur", horizRadius=r, vertRadius=r)
        glow.setBlendingMode("screen")
        glow.setOpacity(int(255 * k["glow"]))
        top = glow
        if page.get("panels"):
            light = doc.createVectorLayer("Light")
            root.addChildNode(light, top)
            light.addShapesFromSvg(light_svg(page, dpi))
            light.setBlendingMode("overlay")
            light.setOpacity(int(255 * k["light"]))
            top = light
        for name, flt, props in (("Colour grade", "hsvadjustment", {"type": 1, "s": k["sat"], "h": 0, "v": 0}),
                                 ("Warm balance", "colorbalance", {"cyan_red_midtones": 6, "magenta_blue_midtones": -8,
                                                                   "magenta_blue_highlights": -6, "preserve_luminosity": True}),
                                 ("Sharpen", "unsharp", {"amount": 0.35, "halfSize": 1, "lightnessOnly": True})):
            layer = _filter_layer(doc, name, flt, **props)
            root.addChildNode(layer, top)
            if name == "Sharpen" and not k["sharpen"]:
                layer.setVisible(False)
            top = layer
    elif base is not None:
        for name, flt, props in (("Ink crisp", "levels", _levels(0.09, 0.91)),
                                 ("Sharpen", "unsharp", {"amount": 0.4, "halfSize": 1, "lightnessOnly": True})):
            layer = _filter_layer(doc, name, flt, **props)
            root.addChildNode(layer, top)
            top = layer
    doc.waitForDone()
    steps = list(FINISH_STEPS.get(mode, []))
    if drawn and mode == "manhwa":
        steps = [st.replace("Screen 45%", "Screen 18%").replace("Overlay 55%", "Overlay 22%").replace("saturation +14", "saturation +3")
                 .replace("Sharpen filter layer (unsharp mask)", "Sharpen filter layer (hidden)") for st in steps]
        steps.append("light touch: the panels are redrawn and finished art")
    return top, steps


def _log(msg):
    if os.environ.get("BLOCKTALES_KRITA_DEBUG"):
        print("BT:", msg, flush=True)


def compose_page(page, out_dir, font_family="Comic Neue, Comic Sans MS, sans-serif", finish=True):
    mode = page.get("mode", "manga")
    dpi = DPI.get(mode, 150.0)
    n = int(page.get("index", 1))
    name = "page-%02d" % n
    app = Krita.instance()
    doc = app.createDocument(page["width"], page["height"], name, "RGBA", "U8", "", dpi)
    doc.setBatchmode(True)
    _log("doc created")
    root = doc.rootNode()
    files = page["files"]
    below = None
    nodes = {}
    for layer_name, key, blending in (("Screentone" if mode == "manga" else "Colour", "colour", None),
                                      ("Lines", "lines", "multiply"), ("Frames", "frames", None)):
        if files.get(key) and os.path.exists(files[key]):
            node = _paint_layer(doc, layer_name, files[key], blending)
            root.addChildNode(node, below)
            _log("layer " + layer_name)
            below = node
            nodes[key] = node
    finished = []
    if finish and nodes.get("colour") is not None:
        # finishing layers sit between the colour and the line art
        top, finished = finish_page(doc, root, nodes, page, dpi)
        _log("finished: %d steps" % len(finished))
    if files.get("linesSvg") and os.path.exists(files["linesSvg"]):
        # Blender's line art as editable vector strokes (move points, change widths, delete a stray
        # line); hidden at first, as the Lines layer already shows the same lines: show it and hide
        # Lines to work on the vectors
        try:
            with open(files["linesSvg"]) as fh:
                raw = fh.read()
            body = raw[raw.index(">", raw.index("<svg")) + 1:raw.rindex("</svg>")]
            vec = doc.createVectorLayer("Line art (vector)")
            root.addChildNode(vec, below)
            vec.addShapesFromSvg(_svg(page, dpi, body))
            vec.setVisible(False)
            below = vec
            _log("vector lines")
        except Exception as exc:  # the raster lines still hold
            _log("vector lines skipped: %s" % exc)
    balloons = doc.createVectorLayer("Balloons")
    root.addChildNode(balloons, below)
    balloons.addShapesFromSvg(balloons_svg(page, dpi))
    _log("balloons")
    text = doc.createVectorLayer("Lettering")
    root.addChildNode(text, balloons)
    text.addShapesFromSvg(text_svg(page, dpi, font_family))
    _log("text")
    # vector shapes render through the event loop: allow time for the line-art strokes
    _settle(doc, 3.0 + min(30.0, float(page.get("vectorStrokes") or 0) / 200.0))
    _log("projection")
    os.makedirs(out_dir, exist_ok=True)
    kra = os.path.join(out_dir, name + ".kra")
    png = os.path.join(out_dir, name + ".png")
    if not doc.saveAs(kra):
        raise RuntimeError("Krita could not save " + kra)
    _log("saved")
    info = InfoObject()
    info.setProperty("compression", 6)
    info.setProperty("alpha", False)
    if not doc.exportImage(png, info):
        raise RuntimeError("Krita could not export " + png)
    doc.close()
    rulers = 0
    try:
        # each panel's perspective rulers (vanishing points from its Blender camera), local to its frame
        try:
            from . import assistants
        except ImportError:  # loaded as a top-level module by kritarunner_pages
            import assistants
        rulers = assistants.add_to_kra(kra, page.get("panels", []))
        _log("perspective rulers: %d" % rulers)
    except Exception as exc:  # the page stands without them
        _log("perspective rulers skipped: %s" % exc)
    return {"kra": kra, "png": png, "balloons": len(page.get("balloons", [])), "finish": finished, "rulers": rulers}


def compose_pages(layout, out_dir, font_family=None, finish=True):
    """layout: the page composer's layout.json (dict). Returns one result per page."""
    results = []
    for page in layout.get("pages", []):
        results.append(compose_page(page, out_dir, font_family or "Comic Neue, Comic Sans MS, sans-serif", finish))
    return results
