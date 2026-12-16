"""BlockTales Bridge for Krita (UNTESTED: written against the Krita 5 Python API docs).

While Krita is open, polls a bridge folder for <id>.request.json files written by
BlockTales Studio and answers each with <id>.done.json:
  {"action": "compose", "output": ".../panel-01.kra",
   "layers": [{"name": "Tone", "path": "...png"}, {"name": "Lines", "path": "...png"}]}
  {"action": "pages", "layout": ".../layout.json", "output": "<dir>"}   (see pages.py)
Layers are stacked bottom -> top; layers named "Lines" use Multiply blending.
Bridge folder: env BLOCKTALES_KRITA_BRIDGE, else the path in bridge_dir.txt next to this file.
"""
import json
import os
import traceback

from krita import Extension, Krita

try:  # Krita 5 ships PyQt5; Krita 6 moves to Qt6
    from PyQt5.QtCore import QTimer
    from PyQt5.QtGui import QImage
except ImportError:  # pragma: no cover
    from PyQt6.QtCore import QTimer
    from PyQt6.QtGui import QImage


def bridge_dir():
    env = os.environ.get("BLOCKTALES_KRITA_BRIDGE")
    if env:
        return env
    cfg = os.path.join(os.path.dirname(__file__), "bridge_dir.txt")
    if os.path.exists(cfg):
        with open(cfg, encoding="utf8") as fh:
            return fh.read().strip()
    return ""


def argb32(image):
    fmt = QImage.Format_ARGB32 if hasattr(QImage, "Format_ARGB32") else QImage.Format.Format_ARGB32
    return image.convertToFormat(fmt)


def compose(request):
    layers = request.get("layers") or []
    if not layers:
        raise ValueError("No layers in request.")
    images = []
    for layer in layers:
        img = QImage(layer["path"])
        if img.isNull():
            raise ValueError("Krita could not read " + layer["path"])
        images.append((layer.get("name", "Layer"), argb32(img)))
    width = max(i.width() for _, i in images)
    height = max(i.height() for _, i in images)
    app = Krita.instance()
    doc = app.createDocument(width, height, os.path.basename(request["output"]), "RGBA", "U8", "", 300.0)
    doc.setBatchmode(True)
    root = doc.rootNode()
    below = None
    for name, img in images:
        node = doc.createNode(name, "paintlayer")
        bits = img.constBits()
        bits.setsize(img.width() * img.height() * 4)
        node.setPixelData(bytes(bits), 0, 0, img.width(), img.height())  # ARGB32 in memory = BGRA = Krita RGBA U8
        if name.lower() == "lines":
            node.setBlendingMode("multiply")
        root.addChildNode(node, below)
        below = node
    doc.refreshProjection()
    os.makedirs(os.path.dirname(request["output"]), exist_ok=True)
    if not doc.saveAs(request["output"]):
        raise RuntimeError("Krita could not save " + request["output"])
    doc.close()
    return request["output"]


class BlockTalesBridge(Extension):
    def __init__(self, parent):
        super().__init__(parent)
        self.timer = None

    def setup(self):
        self.timer = QTimer()
        self.timer.timeout.connect(self.poll)
        self.timer.start(1000)

    def createActions(self, window):
        pass

    def poll(self):
        folder = bridge_dir()
        if not folder or not os.path.isdir(folder):
            return
        for name in sorted(os.listdir(folder)):
            if not name.endswith(".request.json"):
                continue
            req_path = os.path.join(folder, name)
            done_path = req_path.replace(".request.json", ".done.json")
            try:
                with open(req_path, encoding="utf8") as fh:
                    request = json.load(fh)
                os.remove(req_path)
                if request.get("action") == "compose":
                    result = {"ok": True, "output": compose(request)}
                elif request.get("action") == "pages":
                    from . import pages
                    with open(request["layout"], encoding="utf8") as fh:
                        layout = json.load(fh)
                    result = {"ok": True, "pages": pages.compose_pages(layout, request["output"], request.get("fontFamily"))}
                else:
                    raise ValueError("Unsupported action: " + str(request.get("action")))
            except Exception as exc:  # report every failure back to BlockTales
                result = {"ok": False, "error": f"{type(exc).__name__}: {exc}", "traceback": traceback.format_exc()[-2000:]}
            with open(done_path, "w", encoding="utf8") as fh:
                json.dump(result, fh)
