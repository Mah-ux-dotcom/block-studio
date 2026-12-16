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


def balloons_svg(page, dpi):
    parts = []
    for b in page.get("balloons", []):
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


def _log(msg):
    if os.environ.get("BLOCKTALES_KRITA_DEBUG"):
        print("BT:", msg, flush=True)


def compose_page(page, out_dir, font_family="Comic Neue, Comic Sans MS, sans-serif"):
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
    for layer_name, key, blending in (("Screentone" if mode == "manga" else "Colour", "colour", None),
                                      ("Lines", "lines", "multiply"), ("Frames", "frames", None)):
        if files.get(key) and os.path.exists(files[key]):
            node = _paint_layer(doc, layer_name, files[key], blending)
            root.addChildNode(node, below)
            _log("layer " + layer_name)
            below = node
    balloons = doc.createVectorLayer("Balloons")
    root.addChildNode(balloons, below)
    balloons.addShapesFromSvg(balloons_svg(page, dpi))
    _log("balloons")
    text = doc.createVectorLayer("Lettering")
    root.addChildNode(text, balloons)
    text.addShapesFromSvg(text_svg(page, dpi, font_family))
    _log("text")
    _settle(doc)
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
    return {"kra": kra, "png": png, "balloons": len(page.get("balloons", []))}


def compose_pages(layout, out_dir, font_family=None):
    """layout: the page composer's layout.json (dict). Returns one result per page."""
    results = []
    for page in layout.get("pages", []):
        results.append(compose_page(page, out_dir, font_family or "Comic Neue, Comic Sans MS, sans-serif"))
    return results
