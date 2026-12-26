"""Comic page layout without bpy: manga pages, manhwa strips, speech balloons. Unit-tested.

Coordinates are pixels from the page's top-left corner. A panel dict needs "shot"
(wide|medium|close|establishing), optional "heads" ([{name, x, y, mouthX, mouthY, visible}],
0..1 within the panel's source image) and optional "line" ({speaker, text}).
"""
from __future__ import annotations

import math

MANGA_PAGE = (1654, 2339)        # A4 portrait at 200 dpi
MANGA_MARGIN = 110
MANGA_GUTTER_X = 30
MANGA_GUTTER_Y = 44
MANHWA_WIDTH = 800
MANHWA_GAP = 150
MANHWA_MAX_HEIGHT = 12000
MANHWA_HEIGHTS = {"establishing": 620, "wide": 560, "medium": 760, "close": 680}
WIDE = {"wide", "establishing"}


def manga_rows(panels):
    """Group panels into rows: wide shots get a whole row, other shots pair up."""
    rows, pending = [], []
    for i, p in enumerate(panels):
        if p.get("shot") in WIDE:
            if pending:
                rows.append(pending)
                pending = []
            rows.append([i])
        else:
            pending.append(i)
            if len(pending) == 2:
                rows.append(pending)
                pending = []
    if pending:
        rows.append(pending)
    return rows


def manga_pages(panels, size=MANGA_PAGE, margin=MANGA_MARGIN, rows_per_page=3):
    """Pages of panel rects. Reading order is right to left, top to bottom."""
    W, H = size
    rows = manga_rows(panels)
    # share rows evenly between pages (3 + 1 becomes 2 + 2) so no page is left nearly empty
    n_pages = max(1, math.ceil(len(rows) / rows_per_page))
    per, extra = divmod(len(rows), n_pages)
    chunks, at = [], 0
    for k in range(n_pages):
        take = per + (1 if k < extra else 0)
        chunks.append((at, rows[at:at + take]))
        at += take
    pages = []
    for start, chunk in chunks:
        weights = [1.15 if len(r) == 1 and panels[r[0]].get("shot") in WIDE else 1.0 for r in chunk]
        avail = H - 2 * margin - (len(chunk) - 1) * MANGA_GUTTER_Y
        y = margin
        rects = []
        for k, (row, wgt) in enumerate(zip(chunk, weights)):
            h = int(avail * wgt / sum(weights))
            inner = W - 2 * margin
            if len(row) == 1:
                rects.append({"index": row[0], "rect": [margin, y, inner, h]})
            else:
                split = 0.56 if (start + k) % 2 == 0 else 0.44   # alternate wide/narrow for rhythm
                first_w = int((inner - MANGA_GUTTER_X) * split)
                second_w = inner - MANGA_GUTTER_X - first_w
                # right to left: the first panel of the pair sits on the right
                rects.append({"index": row[0], "rect": [margin + second_w + MANGA_GUTTER_X, y, first_w, h]})
                rects.append({"index": row[1], "rect": [margin, y, second_w, h]})
            y += h + MANGA_GUTTER_Y
        pages.append({"width": W, "height": H, "panels": rects, "readingOrder": "rtl"})
    return pages


def manhwa_strips(panels, width=MANHWA_WIDTH, gap=MANHWA_GAP, max_height=MANHWA_MAX_HEIGHT):
    """Vertical scroll strips: one panel per beat, full width for wides, inset for closer shots."""
    strips, rects, y = [], [], gap
    for i, p in enumerate(panels):
        shot = p.get("shot") or "medium"
        h = MANHWA_HEIGHTS.get(shot, 640)
        inset = 0 if shot in WIDE else 48
        if rects and y + h + gap > max_height:
            strips.append({"width": width, "height": y, "panels": rects, "readingOrder": "ttb"})
            rects, y = [], gap
        rects.append({"index": i, "rect": [inset, y, width - 2 * inset, h]})
        y += h + gap
    if rects:
        strips.append({"width": width, "height": y, "panels": rects, "readingOrder": "ttb"})
    return strips


def wrap(text, max_chars):
    words, lines, cur = text.split(), [], ""
    for w in words:
        if cur and len(cur) + 1 + len(w) > max_chars:
            lines.append(cur)
            cur = w
        else:
            cur = (cur + " " + w).strip()
    if cur:
        lines.append(cur)
    return lines or [""]


def cover_crop(img_w, img_h, rect_w, rect_h, focus=None):
    """UV window (u0, v0, u1, v1) that fills rect_w x rect_h from the image without stretching.

    focus: optional [(x, y), ...] points (0..1, y from the top), e.g. the visible heads: the
    window slides to keep them in, with head room above, instead of always cropping centred.
    """
    ia, ra = img_w / img_h, rect_w / rect_h
    pts = [(x, y) for x, y in (focus or []) if 0 <= x <= 1 and 0 <= y <= 1]
    if ia > ra:
        span = ra / ia
        u0 = 0.5 - span / 2
        if pts:
            xs = [x for x, _ in pts]
            mid = (min(xs) + max(xs)) / 2
            u0 = min(max(mid - span / 2, 0.0), 1.0 - span)
        return (u0, 0.0, u0 + span, 1.0)
    span = ia / ra
    top = 0.5 - span / 2  # top edge, measured from the image top
    if pts:
        highest = min(y for _, y in pts)
        top = min(max(highest - 0.14 * span, 0.0), 1.0 - span)
    return (0.0, 1.0 - top - span, 1.0, 1.0 - top)


def image_to_panel(px, py, crop, rect):
    """A point given as 0..1 of the source image (y from the top) -> page pixels inside rect."""
    u0, v0, u1, v1 = crop
    x, y, w, h = rect
    # v in crop is bottom-up (UV); py is top-down
    fx = (px - u0) / (u1 - u0)
    fy = ((1 - py) - v0) / (v1 - v0)
    return x + fx * w, y + (1 - fy) * h


def face_box(head, mouth):
    """Brows to chin and cheek to cheek (x0, y0, x1, y1), from the forehead and mouth points."""
    d = max(6.0, math.hypot(mouth[0] - head[0], mouth[1] - head[1]))
    return (min(head[0], mouth[0]) - 1.45 * d, head[1] - 0.2 * d, max(head[0], mouth[0]) + 1.45 * d, mouth[1] + 1.1 * d)


def balloon_size(body, max_chars, font_px, w, h):
    lines = wrap(body, max_chars)
    tw = max(len(s) for s in lines) * font_px * 0.58
    th = len(lines) * font_px * 1.22
    return lines, min(w * 0.45, tw / 2 * 1.42 + font_px * 0.6), min(h * 0.4, th / 2 * 1.42 + font_px * 0.6)


def covered(cx, cy, rx, ry, boxes):
    """How much of the faces a balloon hides, in square pixels (its outline taken as a box)."""
    return sum(max(0.0, min(cx + rx, b[2]) - max(cx - rx, b[0])) * max(0.0, min(cy + ry, b[3]) - max(cy - ry, b[1])) for b in boxes)


def balloon(rect, text, mouth=None, head=None, font_px=34, max_chars=16, upper=False, faces=()):
    """Ellipse balloon near the top of the panel, above the speaker, with a tail toward the mouth.

    mouth/head are page-pixel points (or None when the speaker is off panel: no tail).
    Returns {cx, cy, rx, ry, lines, fontPx, tail: [[x, y] x3] | None}.
    """
    x, y, w, h = rect
    body = text.upper() if upper else text
    lines, rx, ry = balloon_size(body, max_chars, font_px, w, h)
    pad = max(18, font_px * 0.6)
    anchor_x = head[0] if head else x + w * 0.5
    cx = min(max(anchor_x, x + rx + pad), x + w - rx - pad)
    cy = y + ry + pad
    tail = None
    if head and head[1] - (cy + ry) < font_px * 0.8:
        # head too close to the top: put the balloon beside the head, on the roomier side
        side = 1 if head[0] < x + w / 2 else -1
        cx = min(max(head[0] + side * (rx + font_px * 3.2), x + rx + pad), x + w - rx - pad)
        cy = min(max(head[1] - ry * 0.4, y + ry + pad), y + h - ry - pad)
    if covered(cx, cy, rx, ry, faces):
        # never over a face: try every place in the panel, and narrower balloons, and take the clear one nearest the speaker
        near = head or (x + w / 2, y)
        best = None
        for chars in sorted({max_chars, 14, 11, 8} & set(range(1, max_chars + 1)), reverse=True):
            ls, a, b = balloon_size(body, chars, font_px, w, h)
            for i in range(13):
                for j in range(13):
                    px = x + a + pad + max(0.0, w - 2 * (a + pad)) * i / 12
                    py = y + b + pad + max(0.0, h - 2 * (b + pad)) * j / 12
                    cost = covered(px, py, a, b, faces) * 10 + math.hypot(px - near[0], py - near[1]) + (max_chars - chars) * 4 + (60 if py > near[1] else 0)
                    if best is None or cost < best[0]:
                        best = (cost, px, py, a, b, ls)
        _, cx, cy, rx, ry, lines = best
    if mouth:
        dx, dy = mouth[0] - cx, mouth[1] - cy
        dist = math.hypot(dx, dy)
        if dist > 1:
            ux, uy = dx / dist, dy / dist
            # the ellipse edge in that direction
            t = 1.0 / math.sqrt((ux / rx) ** 2 + (uy / ry) ** 2)
            ex, ey = cx + ux * t, cy + uy * t
            room = dist - t
            if room > font_px * 0.6:
                reach = min(room * 0.55, font_px * 4.5)
                tip = (ex + ux * reach, ey + uy * reach)
                base_half = min(rx, ry) * 0.22
                px, py = -uy, ux
                inner = 0.75 * t  # start the tail inside the ellipse so the fill merges
                bx, by = cx + ux * inner, cy + uy * inner
                tail = [[bx + px * base_half, by + py * base_half], [bx - px * base_half, by - py * base_half], list(tip)]
    return {"cx": cx, "cy": cy, "rx": rx, "ry": ry, "lines": lines, "fontPx": font_px, "tail": tail}
