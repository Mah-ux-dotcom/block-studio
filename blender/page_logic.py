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


def cover_crop(img_w, img_h, rect_w, rect_h, focus=None, headroom=0.14):
    """UV window (u0, v0, u1, v1) that fills rect_w x rect_h from the image without stretching.

    focus: optional [(x, y), ...] points (0..1, y from the top), e.g. the visible heads: the
    window slides to keep them in, with head room above, instead of always cropping centred.
    headroom: share of the panel kept above the highest head (more when a balloon goes there).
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
        top = min(max(highest - headroom * span, 0.0), 1.0 - span)
    return (0.0, 1.0 - top - span, 1.0, 1.0 - top)


def image_to_panel(px, py, crop, rect):
    """A point given as 0..1 of the source image (y from the top) -> page pixels inside rect."""
    u0, v0, u1, v1 = crop
    x, y, w, h = rect
    # v in crop is bottom-up (UV); py is top-down
    fx = (px - u0) / (u1 - u0)
    fy = ((1 - py) - v0) / (v1 - v0)
    return x + fx * w, y + (1 - fy) * h


def is_narrator(speaker):
    return str(speaker or "").strip().lower() in {"narrator", "narration", "voiceover", "voice over"}


def head_circle(head, mouth, rect):
    """(x, y, radius) in page pixels around a face. The head point sits on the forehead, so the
    face centre is below it (measured on rendered close-ups), toward the mouth point."""
    dx, dy = (mouth[0] - head[0], mouth[1] - head[1]) if mouth else (0, 0)
    return (head[0] + dx * 0.8, head[1] + dy * 0.8, max(1.35 * math.hypot(dx, dy), rect[3] * 0.07))


def covers(cx, cy, rx, ry, circles):
    """How much a box hides the given heads: the sum of each head's hidden share (0..1 each)."""
    total = 0.0
    for hx, hy, r in circles:
        w = min(cx + rx, hx + r) - max(cx - rx, hx - r)
        h = min(cy + ry, hy + r) - max(cy - ry, hy - r)
        if w > 0 and h > 0:
            total += w * h / (4 * r * r)
    return total


def clearest(rect, cx, cy, rx, ry, pad, circles, near=None, drop=1.0):
    """Keep (cx, cy) when it hides no head; else the spot in the panel that hides least, then
    the one closest to `near` (the speaker) or to the original spot. drop > 1 makes moving down
    cost more than moving sideways (captions belong at the top)."""
    if covers(cx, cy, rx, ry, circles) < 0.02:
        return cx, cy
    x, y, w, h = rect
    x0, x1, y0, y1 = x + rx + pad, x + w - rx - pad, y + ry + pad, y + h - ry - pad
    nx, ny = near or (cx, cy)
    spots = [(cx, cy)] + [(x0 + (x1 - x0) * i / 8, y0 + (y1 - y0) * j / 8) for i in range(9) for j in range(9)
                          if x1 >= x0 and y1 >= y0]
    return min(spots, key=lambda p: (round(covers(p[0], p[1], rx, ry, circles), 1),
                                     math.hypot(p[0] - nx, (p[1] - ny) * drop)))


def caption(rect, text, font_px=34, max_chars=22, upper=False, avoid=()):
    """Narration box in the panel's top-left corner. Same fields as balloon() plus kind
    "caption": a rectangle of half-size rx, ry, never a tail."""
    x, y, w, h = rect
    pad = max(18, font_px * 0.6)
    fit = max(8, int((w - 2 * pad - font_px * 1.4) / (font_px * 0.56)))
    body = text.upper() if upper else text
    for chars in (max_chars, 18, 15, 12, max_chars):  # a narrower box in the corner beats moving onto a body
        lines = wrap(body, min(chars, fit))
        rx = min(w / 2 - pad, max(len(s) for s in lines) * font_px * 0.56 / 2 + font_px * 0.5)
        ry = len(lines) * font_px * 1.22 / 2 + font_px * 0.5
        if covers(x + pad + rx, y + pad + ry, rx, ry, avoid) < 0.02:
            break
    cx, cy = clearest(rect, x + pad + rx, y + pad + ry, rx, ry, pad, avoid, drop=4.0)
    return {"kind": "caption", "cx": cx, "cy": cy, "rx": rx, "ry": ry,
            "lines": lines, "fontPx": font_px, "tail": None}


def balloon(rect, text, mouth=None, head=None, font_px=34, max_chars=16, upper=False, avoid=()):
    """Ellipse balloon near the top of the panel, above the speaker, with a tail toward the mouth.

    mouth/head are page-pixel points (or None when the speaker is off panel: no tail).
    Returns {cx, cy, rx, ry, lines, fontPx, tail: [[x, y] x3] | None}.
    """
    x, y, w, h = rect
    body = text.upper() if upper else text
    lines = wrap(body, max_chars)
    tw = max(len(s) for s in lines) * font_px * 0.58
    th = len(lines) * font_px * 1.22
    rx = min(w * 0.45, tw / 2 * 1.42 + font_px * 0.6)
    ry = min(h * 0.4, th / 2 * 1.42 + font_px * 0.6)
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
    cx, cy = clearest(rect, cx, cy, rx, ry, pad, avoid, head)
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
                for hx, hy, r in avoid:  # stop at the speaker's head, never across the face
                    if head and math.hypot(hx - head[0], hy - head[1]) < r:
                        reach = min(reach, max(font_px * 0.9, math.hypot(hx - ex, hy - ey) - r * 0.9))
                tip = (ex + ux * reach, ey + uy * reach)
                base_half = min(rx, ry) * 0.22
                px, py = -uy, ux
                inner = 0.75 * t  # start the tail inside the ellipse so the fill merges
                bx, by = cx + ux * inner, cy + uy * inner
                tail = [[bx + px * base_half, by + py * base_half], [bx - px * base_half, by - py * base_half], list(tip)]
    return {"cx": cx, "cy": cy, "rx": rx, "ry": ry, "lines": lines, "fontPx": font_px, "tail": tail}
