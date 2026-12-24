"""Headless entry for kritarunner: take the artist's own layers out of the drawing files.

  kritarunner -s kritarunner_drawings -f main <request.json>

request.json: {"panels": [{"index": 1, "source": "<panel-01.psd|.kra|.png>", "output": "<png>"}]}.
Every layer whose name starts with GUIDE is hidden, the rest is exported with transparency. The source
files are only read, never saved. Writes krita-drawings-result.json next to the request.
"""
import json
import os
import traceback

try:
    from PyQt5.QtGui import QImage
except ImportError:  # pragma: no cover
    from PyQt6.QtGui import QImage


def is_guide(name):
    return name.strip().upper().startswith("GUIDE")


def _has_ink(path):
    img = QImage(path)
    if img.isNull():
        raise ValueError("Krita could not read back " + path)
    small = img.convertToFormat(QImage.Format_Alpha8)
    bits = small.constBits()
    bits.setsize(small.bytesPerLine() * small.height())
    return any(bytes(bits))


def take(panel):
    from krita import InfoObject, Krita
    doc = Krita.instance().openDocument(panel["source"])
    if doc is None:
        raise ValueError("Krita could not open " + panel["source"])
    doc.setBatchmode(True)
    names = [n.name() for n in doc.topLevelNodes()]
    for node in doc.topLevelNodes():
        if is_guide(node.name()):
            node.setVisible(False)
    doc.refreshProjection()
    doc.waitForDone()
    info = InfoObject()
    info.setProperty("compression", 6)
    info.setProperty("alpha", True)
    if not doc.exportImage(panel["output"], info):
        raise RuntimeError("Krita could not export " + panel["output"])
    doc.setModified(False)
    doc.close()
    return {"index": panel["index"], "drawn": _has_ink(panel["output"]), "layers": names}


def main(args):
    with open(args[0], encoding="utf8") as fh:
        req = json.load(fh)
    out = os.path.join(os.path.dirname(os.path.abspath(args[0])), "krita-drawings-result.json")
    try:
        result = {"ok": True, "panels": [take(p) for p in req["panels"]]}
    except Exception as exc:
        result = {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc), "traceback": traceback.format_exc()[-2000:]}
    with open(out, "w", encoding="utf8") as fh:
        json.dump(result, fh, indent=2)
    print("KRITA_DRAWINGS=" + ("ok" if result["ok"] else "failed"))
