"""Headless entry for kritarunner: one layered Krita file per redrawn panel.

  kritarunner -s kritarunner_redraw -f main <request.json>

request.json: {"panels": [{"index": 1, "render": "<Blender colour png>", "lines": "<Blender lines png|null>",
"redraw": "<AI redraw png>", "kra": "<out .kra>", "finish": {ink, colour, flats, shadow, highlight, raw} | absent}]}.
Layers, bottom to top: Blender render, Blender lines (Multiply, hidden), Redraw (AI); with finishing also
Flats (hidden), Colour (the cleaned colour the pages use), Shadow (Multiply, hidden), Highlight (Screen,
hidden) and Ink (Multiply, on top). Keeping the Blender layers lets you compare, mask or paint back
details, and the Krita AI Diffusion plugin can refine any area of the Redraw layer.
Writes krita-redraw-result.json next to the request ({ok, panels | error}).
"""
import json
import os
import sys
import traceback

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "blocktales_bridge"))


def stack(panel):
    from krita import Krita
    import pages as P
    try:
        from PyQt5.QtCore import Qt
        from PyQt5.QtGui import QImage
    except ImportError:  # pragma: no cover
        from PyQt6.QtCore import Qt
        from PyQt6.QtGui import QImage
    fin = panel.get("finish") or {}
    if fin:
        panel = dict(panel, redraw=fin.get("raw") or panel["redraw"], flats=fin.get("flats"), colour=fin.get("colour"),
                     shadow=fin.get("shadow"), highlight=fin.get("highlight"), ink=fin.get("ink"))
    top = QImage(panel["redraw"])
    if top.isNull():
        raise ValueError("Krita could not read " + panel["redraw"])
    w, h = top.width(), top.height()
    doc = Krita.instance().createDocument(w, h, "panel-%02d" % panel["index"], "RGBA", "U8", "", 150.0)
    doc.setBatchmode(True)
    root = doc.rootNode()
    below = None
    layers = []
    stack_layers = [("Blender render", "render", None, True), ("Blender lines", "lines", "multiply", False),
                    ("Redraw (AI)", "redraw", None, not fin)]
    if fin:
        stack_layers += [("Flats", "flats", None, False), ("Colour", "colour", None, True),
                         ("Shadow", "shadow", "multiply", False), ("Highlight", "highlight", "screen", False),
                         ("Ink", "ink", "multiply", True)]
    for name, key, blend, visible in stack_layers:
        src = panel.get(key)
        if not src or not os.path.exists(src):
            continue
        img = QImage(src)
        if img.width() != w or img.height() != h:
            img = img.scaled(w, h, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
        img = img.convertToFormat(QImage.Format_ARGB32)
        node = doc.createNode(name, "paintlayer")
        bits = img.constBits()
        bits.setsize(w * h * 4)
        node.setPixelData(bytes(bits), 0, 0, w, h)
        if blend:
            node.setBlendingMode(blend)
        node.setVisible(visible)
        root.addChildNode(node, below)
        below = node
        layers.append(name)
    # the characters' flats filled by Krita's own Colorize Mask from Blender's line art and seed strokes
    # (hidden: Colour shows the finished panel; show Flats (Krita Colorize) to paint on clean flats)
    lines_src = panel.get("linesFull") or panel.get("lines")
    if fin.get("flatSeeds") and fin.get("flatColours") and lines_src and os.path.exists(lines_src) \
            and os.path.exists(fin["flatSeeds"]):
        try:
            import flats as FL
            res = FL.colorize(lines_src, fin["flatSeeds"], fin["flatColours"], size=(w, h))
            if res:
                flat_px, seed_px, _, _ = res
                for name, data in (("Flat seeds (Colorize keystrokes)", seed_px), ("Flats (Krita Colorize)", flat_px)):
                    node = doc.createNode(name, "paintlayer")
                    node.setPixelData(data, 0, 0, w, h)
                    node.setVisible(False)
                    root.addChildNode(node, below)
                    below = node
                    layers.append(name)
        except Exception as exc:  # the panel file stands without them
            print("BT: krita flats skipped: %s" % exc)
    P._settle(doc, 0.5)
    if not doc.saveAs(panel["kra"]):
        raise RuntimeError("Krita could not save " + panel["kra"])
    doc.close()
    return {"index": panel["index"], "kra": panel["kra"], "layers": layers}


def main(args):
    with open(args[0], encoding="utf8") as fh:
        req = json.load(fh)
    out = os.path.join(os.path.dirname(os.path.abspath(args[0])), "krita-redraw-result.json")
    try:
        result = {"ok": True, "panels": [stack(p) for p in req["panels"]]}
    except Exception as exc:
        result = {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc), "traceback": traceback.format_exc()[-2000:]}
    with open(out, "w", encoding="utf8") as fh:
        json.dump(result, fh, indent=2)
    print("KRITA_REDRAW=" + ("ok" if result["ok"] else "failed"))
