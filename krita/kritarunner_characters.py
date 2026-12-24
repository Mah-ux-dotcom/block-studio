"""Headless entry for kritarunner: put the drawn characters on the panel backgrounds.

  kritarunner -s kritarunner_characters -f main <request.json>

request.json: {"panels": [{"index", "width", "height", "mode": "manga|manhwa", "background", "lines",
"characters": [{"name", "image": "<cut-out png>", "rect": {"x","y","w","h"}}], "layer", "flat", "kra"}]}.
Layers, bottom to top: Background, Background lines (Multiply), then for each character (farthest
first) a white edge (manga) and the character itself, so every figure can be moved, repainted or
hidden on its own. Krita also exports the characters alone (transparent, "layer") and the finished
panel ("flat"). Writes krita-characters-result.json next to the request.
"""
import json
import os
import sys
import traceback

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "blocktales_bridge"))

try:
    from PyQt5.QtCore import QRectF
    from PyQt5.QtGui import QColor, QImage, QPainter
except ImportError:  # pragma: no cover
    from PyQt6.QtCore import QRectF
    from PyQt6.QtGui import QColor, QImage, QPainter


def _placed(path, rect, w, h, grey):
    """The cut-out scaled into its place on a transparent panel-sized picture."""
    src = QImage(path)
    if src.isNull():
        raise ValueError("Krita could not read " + path)
    src = src.convertToFormat(QImage.Format_ARGB32)
    out = QImage(w, h, QImage.Format_ARGB32)
    out.fill(0)
    painter = QPainter(out)
    painter.setRenderHint(QPainter.SmoothPixmapTransform, True)
    painter.drawImage(QRectF(rect["x"], rect["y"], rect["w"], rect["h"]), src, QRectF(src.rect()))
    painter.end()
    if grey:  # manga is black and white: drop any colour the model left in
        alpha = out.convertToFormat(QImage.Format_Alpha8)
        out = out.convertToFormat(QImage.Format_RGB32).convertToFormat(QImage.Format_Grayscale8).convertToFormat(QImage.Format_ARGB32)
        out.setAlphaChannel(alpha)
    return out


def _edge(img, px):
    """White outline that lifts a figure off a busy black-and-white background."""
    import math
    white = QImage(img.size(), QImage.Format_ARGB32)
    white.fill(QColor(255, 255, 255))
    white.setAlphaChannel(img.convertToFormat(QImage.Format_Alpha8))
    out = QImage(img.size(), QImage.Format_ARGB32)
    out.fill(0)
    painter = QPainter(out)
    for k in range(16):
        a = 2 * math.pi * k / 16
        painter.drawImage(int(round(px * math.cos(a))), int(round(px * math.sin(a))), white)
    painter.end()
    return out


def _layer(doc, name, img, below, blending=None):
    img = img.convertToFormat(QImage.Format_ARGB32)
    node = doc.createNode(name, "paintlayer")
    bits = img.constBits()
    bits.setsize(img.width() * img.height() * 4)
    node.setPixelData(bytes(bits), 0, 0, img.width(), img.height())
    if blending:
        node.setBlendingMode(blending)
    doc.rootNode().addChildNode(node, below)
    return node


def _export(doc, path, alpha):
    from krita import InfoObject
    info = InfoObject()
    info.setProperty("compression", 6)
    info.setProperty("alpha", alpha)
    doc.refreshProjection()
    doc.waitForDone()
    if not doc.exportImage(path, info):
        raise RuntimeError("Krita could not export " + path)


def compose(panel):
    from krita import Krita
    w, h = int(panel["width"]), int(panel["height"])
    doc = Krita.instance().createDocument(w, h, "panel-%02d" % panel["index"], "RGBA", "U8", "", 150.0)
    doc.setBatchmode(True)
    for node in doc.topLevelNodes():
        node.remove()  # Krita's own white Background layer: the characters are exported on nothing
    manga = panel.get("mode") == "manga"
    scenery = [_layer(doc, "Background", QImage(panel["background"]), None)]
    if panel.get("lines") and os.path.exists(panel["lines"]):
        scenery.append(_layer(doc, "Background lines", QImage(panel["lines"]), scenery[-1], "multiply"))
    below = scenery[-1]
    names = []
    for ch in panel["characters"]:
        img = _placed(ch["image"], ch["rect"], w, h, manga)
        if manga:
            below = _layer(doc, ch["name"] + " edge", _edge(img, max(3, round(max(w, h) / 320.0))), below)
        below = _layer(doc, ch["name"], img, below)
        names.append(ch["name"])
    for node in scenery:
        node.setVisible(False)
    _export(doc, panel["layer"], True)
    for node in scenery:
        node.setVisible(True)
    _export(doc, panel["flat"], False)
    if not doc.saveAs(panel["kra"]):
        raise RuntimeError("Krita could not save " + panel["kra"])
    doc.close()
    return {"index": panel["index"], "kra": panel["kra"], "characters": names}


def main(args):
    with open(args[0], encoding="utf8") as fh:
        req = json.load(fh)
    out = os.path.join(os.path.dirname(os.path.abspath(args[0])), "krita-characters-result.json")
    try:
        result = {"ok": True, "panels": [compose(p) for p in req["panels"]]}
    except Exception as exc:
        result = {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc), "traceback": traceback.format_exc()[-2000:]}
    with open(out, "w", encoding="utf8") as fh:
        json.dump(result, fh, indent=2)
    print("KRITA_CHARACTERS=" + ("ok" if result["ok"] else "failed"))
