"""Character flats with Krita's own Colorize Mask (the lazy-fill tool artists use for flatting).

Blender's finishing pass (blender/finish_logic.flat_seeds) scribbles a seed stroke of each flat colour
well inside its region of the characters, and a background seed outside them, into one seed map
(colour i at (i + 1) * 16, background 255). Here Krita's Colorize Mask fills every area up to Blender's
line art from those seeds. The fill is baked into a paint layer (a live Colorize Mask stalls headless
saving in Krita 5.2); the seeds go in as a hidden layer of their own, so the artist can redo the fill in
Krita: add a Colorize Mask to the line art and paint over the seed layer.

Plain Python and Qt only (Krita's bundled Python has no numpy).
"""
from __future__ import annotations

import time

SEED_STEP = 16
SEED_BACKGROUND = 255


def _qt():
    try:
        from PyQt5.QtGui import QImage
    except ImportError:  # pragma: no cover
        from PyQt6.QtGui import QImage
    return QImage


def _gray_bytes(img, w, h):
    """An image's first channel as w*h bytes (tight rows)."""
    QImage = _qt()
    g = img.convertToFormat(QImage.Format_Grayscale8)
    bits = g.constBits()
    bpl = g.bytesPerLine()
    bits.setsize(bpl * h)
    raw = bytes(bits)
    if bpl == w:
        return raw
    return b"".join(raw[y * bpl:y * bpl + w] for y in range(h))


def seed_masks(seed_bytes, n_colours):
    """Per seed colour (and the background, last) a w*h byte mask: 255 on its seed, 0 elsewhere."""
    out = []
    for i in list(range(1, n_colours + 1)) + [None]:
        target = SEED_BACKGROUND if i is None else i * SEED_STEP
        table = bytearray(256)
        for v in range(256):  # tolerate a little rounding in the 8-bit seed map
            if abs(v - target) <= 3:
                table[v] = 255
        out.append(seed_bytes.translate(bytes(table)))
    return out


def _clear_outside(flats, seed, w, h):
    """Transparent outside the characters: where the fill is the background key (white) and over the
    background seed (which also drops the set's own lines there)."""
    QImage = _qt()
    try:
        from PyQt5.QtCore import Qt
        from PyQt5.QtGui import qRgb
    except ImportError:  # pragma: no cover
        from PyQt6.QtCore import Qt
        from PyQt6.QtGui import qRgb
    img = QImage(flats, w, h, QImage.Format_ARGB32).copy()
    white = img.createMaskFromColor(qRgb(255, 255, 255), Qt.MaskOutColor)  # 1 = keep (not white)
    keep_white = _gray_bytes(white.convertToFormat(QImage.Format_Grayscale8), w, h)
    table = bytearray(range(256))
    table = bytes(0 if abs(v - SEED_BACKGROUND) <= 3 else 255 for v in range(256))
    keep_seed = seed.translate(table)
    keep = (int.from_bytes(keep_white, "big") & int.from_bytes(keep_seed, "big")).to_bytes(w * h, "big")
    alpha = QImage(keep, w, h, w, QImage.Format_Grayscale8)
    img.setAlphaChannel(alpha)
    img = img.convertToFormat(QImage.Format_ARGB32)
    bits = img.constBits()
    bits.setsize(w * h * 4)
    return bytes(bits)


def colorize(lines_path, seeds_path, colours, size=None, wait_s=90.0, log=None):
    """Krita's Colorize Mask over Blender's line art from the seed map. colours: [[r, g, b]] (0..255).
    Returns (flats BGRA bytes, seeds BGRA bytes, w, h), or None when there is nothing to fill."""
    from krita import Krita, ManagedColor
    QImage = _qt()
    lines = QImage(lines_path)
    seeds_img = QImage(seeds_path)
    if lines.isNull() or seeds_img.isNull() or not colours:
        return None
    w, h = size or (lines.width(), lines.height())
    if (lines.width(), lines.height()) != (w, h):
        lines = lines.scaled(w, h)
    if (seeds_img.width(), seeds_img.height()) != (w, h):
        seeds_img = seeds_img.scaled(w, h)
    lines = lines.convertToFormat(QImage.Format_ARGB32)
    lb = lines.constBits()
    lb.setsize(w * h * 4)
    seed = _gray_bytes(seeds_img, w, h)
    masks = seed_masks(seed, len(colours))

    doc = Krita.instance().createDocument(w, h, "flats", "RGBA", "U8", "", 150.0)
    doc.setBatchmode(True)
    lay = doc.createNode("Lines", "paintlayer")
    doc.rootNode().addChildNode(lay, None)
    lay.setPixelData(bytes(lb), 0, 0, w, h)
    mask = doc.createColorizeMask("Flats")
    lay.addChildNode(mask, None)

    def managed(rgb):
        c = ManagedColor("RGBA", "U8", "")
        c.setComponents([rgb[2] / 255.0, rgb[1] / 255.0, rgb[0] / 255.0, 1.0])  # BGRA
        return c

    keys = [managed(c) for c in colours] + [managed((255, 255, 255))]
    mask.initializeKeyStrokeColors(keys, len(keys) - 1)  # the last one fills as transparent
    for key, m in zip(keys, masks):
        mask.setKeyStrokePixelData(m, key, 0, 0, w, h)
    mask.setEditKeyStrokes(False)
    start = time.time()
    mask.updateMask(True)
    # the fill runs as a background job: wait until the picture stops changing
    last, same = None, 0
    while time.time() - start < wait_s:
        time.sleep(0.5)
        doc.waitForDone()
        doc.refreshProjection()
        cur = bytes(doc.pixelData(0, 0, w, h))
        same = same + 1 if cur == last else 0
        last = cur
        if same >= 3:
            break
    mask.remove()
    doc.waitForDone()
    doc.close()
    last = _clear_outside(last, seed, w, h)
    if log:
        log("colorize: %d colours, %.1f s" % (len(colours), time.time() - start))
    # the seeds as a picture of their own (each in its colour), for redoing the fill by hand: the seed
    # map as an indexed image whose colour table turns each seed value into its colour
    seed_img = QImage(seed, w, h, w, QImage.Format_Indexed8)
    table = [0] * 256
    for i, (r, g, b) in enumerate(colours):
        for v in range((i + 1) * SEED_STEP - 3, (i + 1) * SEED_STEP + 4):
            if 0 <= v < 256:
                table[v] = (255 << 24) | (r << 16) | (g << 8) | b
    seed_img.setColorTable(table)
    argb = seed_img.convertToFormat(QImage.Format_ARGB32)
    sb = argb.constBits()
    sb.setsize(w * h * 4)
    return last, bytes(sb), w, h
