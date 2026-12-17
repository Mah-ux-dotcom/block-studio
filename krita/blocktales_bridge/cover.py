"""Finished cover / thumbnail for a Roblox story video, made in Krita.

Used headless by kritarunner (krita/kritarunner_cover.py). From one rendered frame:
  Frame       the Blender frame, scaled to the cover size
  Glow        brights blurred, Screen
  Vignette    vector radial gradient, Multiply (editable)
  Colour grade / Warm balance / Sharpen   Krita filter layers (adjustable)
  Title       editable vector text: big white words with a heavy black outline
-> cover.kra and cover.png (exported by Krita).
"""
import os
from xml.sax.saxutils import escape

from krita import InfoObject, Krita

import pages as P

try:
    from PyQt5.QtCore import Qt
    from PyQt5.QtGui import QImage
except ImportError:  # pragma: no cover
    from PyQt6.QtCore import Qt
    from PyQt6.QtGui import QImage


def wrap_title(text, max_chars=14):
    """Upper-case title broken into short lines (at most 3) for a vertical cover."""
    words = (text or "").upper().split()
    lines, cur = [], ""
    for w in words:
        if cur and len(cur) + 1 + len(w) > max_chars:
            lines.append(cur)
            cur = w
        else:
            cur = (cur + " " + w).strip()
    if cur:
        lines.append(cur)
    if len(lines) > 3:
        lines = lines[:3]
        lines[-1] = lines[-1].rstrip(".,!?") + "…"
    return lines


def title_svg(width, height, dpi, lines, font_family):
    size = width * 0.105
    top = height * 0.12
    def block(extra):
        spans = "".join('<tspan x="%.1f" y="%.1f">%s</tspan>' % (width / 2, top + i * size * 1.08, escape(t))
                        for i, t in enumerate(lines))
        return ('<text text-anchor="middle" font-family="%s" font-size="%.1f" font-weight="900" %s>%s</text>'
                % (escape(font_family), size, extra, spans))
    stroke = max(6.0, size * 0.16)
    body = block('fill="#000000" stroke="#000000" stroke-width="%.1f" stroke-linejoin="round"' % stroke) + block('fill="#ffffff"')
    return P._svg({"width": width, "height": height}, dpi, body)


def vignette_svg(width, height, dpi):
    body = ('<defs><radialGradient id="v" cx="0.5" cy="0.48" r="0.75">'
            '<stop offset="0.45" stop-color="#000000" stop-opacity="0"/>'
            '<stop offset="1" stop-color="#1a0d05" stop-opacity="0.85"/></radialGradient></defs>'
            '<rect x="0" y="0" width="%d" height="%d" fill="url(#v)"/>' % (width, height))
    return P._svg({"width": width, "height": height}, dpi, body)


def make_cover(frame, title, out_dir, width=1080, height=1920, font_family="Arial Black, Arial, sans-serif"):
    dpi = 150.0
    img = QImage(frame)
    if img.isNull():
        raise ValueError("Krita could not read " + frame)
    img = img.scaled(width, height, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
    img = img.copy((img.width() - width) // 2, (img.height() - height) // 2, width, height)
    img = img.convertToFormat(QImage.Format_ARGB32)
    app = Krita.instance()
    doc = app.createDocument(width, height, "cover", "RGBA", "U8", "", dpi)
    doc.setBatchmode(True)
    root = doc.rootNode()
    base = doc.createNode("Frame", "paintlayer")
    bits = img.constBits()
    bits.setsize(width * height * 4)
    base.setPixelData(bytes(bits), 0, 0, width, height)
    root.addChildNode(base, None)
    glow = base.duplicate()
    glow.setName("Glow")
    root.addChildNode(glow, base)
    P._apply(doc, glow, "levels", **P._levels(black_in=0.62))
    r = int(width * 0.025)
    P._apply(doc, glow, "gaussian blur", horizRadius=r, vertRadius=r)
    glow.setBlendingMode("screen")
    glow.setOpacity(int(255 * 0.5))
    vig = doc.createVectorLayer("Vignette")
    root.addChildNode(vig, glow)
    vig.addShapesFromSvg(vignette_svg(width, height, dpi))
    vig.setBlendingMode("multiply")
    vig.setOpacity(int(255 * 0.7))
    top = vig
    for name, flt, props in (("Colour grade", "hsvadjustment", {"type": 1, "s": 18, "h": 0, "v": 2}),
                             ("Warm balance", "colorbalance", {"cyan_red_midtones": 8, "magenta_blue_midtones": -10,
                                                               "magenta_blue_highlights": -8, "preserve_luminosity": True}),
                             ("Sharpen", "unsharp", {"amount": 0.4, "halfSize": 1, "lightnessOnly": True})):
        layer = P._filter_layer(doc, name, flt, **props)
        root.addChildNode(layer, top)
        top = layer
    lines = wrap_title(title)
    if lines:
        text = doc.createVectorLayer("Title")
        root.addChildNode(text, top)
        text.addShapesFromSvg(title_svg(width, height, dpi, lines, font_family))
    P._settle(doc)
    os.makedirs(out_dir, exist_ok=True)
    kra, png = os.path.join(out_dir, "cover.kra"), os.path.join(out_dir, "cover.png")
    if not doc.saveAs(kra):
        raise RuntimeError("Krita could not save " + kra)
    info = InfoObject()
    info.setProperty("compression", 6)
    info.setProperty("alpha", False)
    if not doc.exportImage(png, info):
        raise RuntimeError("Krita could not export " + png)
    doc.close()
    return {"kra": kra, "png": png, "title": lines,
            "layers": ["Frame", "Glow", "Vignette", "Colour grade", "Warm balance", "Sharpen"] + (["Title"] if lines else [])}
