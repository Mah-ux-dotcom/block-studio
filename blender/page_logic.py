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


def _to_box(px, py, ux, uy, box):
    """Distance from a point along a direction to a box (0 when it starts inside; inf when it misses)."""
    near, far = 0.0, math.inf
    for p, u, lo, hi in ((px, ux, box[0], box[2]), (py, uy, box[1], box[3])):
        if abs(u) < 1e-9:
            if not lo <= p <= hi:
                return math.inf
            continue
        a, b = sorted(((lo - p) / u, (hi - p) / u))
        near, far = max(near, a), min(far, b)
    return near if near <= far else math.inf


def balloon(rect, text, mouth=None, head=None, font_px=34, max_chars=16, upper=False):
    """Ellipse balloon near the top of the panel, above the speaker, with a tail toward the mouth.

    mouth/head are page-pixel points (or None when the speaker is off panel: no tail).
    Returns {cx, cy, rx, ry, lines, fontPx, tail: [[x, y] x3] | None}.
    """
    x, y, w, h = rect
    body = text.upper() if upper else text
    pad = max(18, font_px * 0.6)
    face = None
    if head and mouth:
        # measured on the MPFB heads: from the head point to the mouth is d; crown about 0.9 d above
        d = max(math.hypot(mouth[0] - head[0], mouth[1] - head[1]), 1.0)
        face = (head[0] - 1.15 * d, head[1] - 0.9 * d, head[0] + 1.15 * d, mouth[1] + 1.2 * d)

    def fit(chars):
        lines = wrap(body, chars)
        tw = max(len(s) for s in lines) * font_px * 0.58
        th = len(lines) * font_px * 1.22
        return lines, min(w * 0.45, tw / 2 * 1.42 + font_px * 0.6), min(h * 0.4, th / 2 * 1.42 + font_px * 0.6)

    def covered(cx, cy, rx, ry):
        """How much of the balloon's box lies over the speaker's head (0..1)."""
        if not face:
            return 0.0
        ox = min(cx + rx, face[2]) - max(cx - rx, face[0])
        oy = min(cy + ry, face[3]) - max(cy - ry, face[1])
        return max(ox, 0) * max(oy, 0) / (4 * rx * ry)

    anchor_x = head[0] if head else x + w * 0.5
    best = None
    longest = max((len(s) for s in body.split()), default=1)
    for chars in sorted({max_chars, *(c for c in (16, 14, 12, 11, 10, 9, 8, 7) if longest <= c < max_chars)}, reverse=True):
        lines, rx, ry = fit(chars)
        lo, hi = x + rx + pad, x + w - rx - pad
        top = y + ry + pad
        spots = [(min(max(anchor_x, lo), hi), top)]                 # above the speaker
        if face:                                                   # or beside the head, roomier side first
            sides = [(face[0] - rx, top), (face[2] + rx, top)]
            sides.sort(key=lambda s: s[0] < head[0] if head[0] < x + w / 2 else s[0] > head[0])
            spots += [(min(max(sx, lo), hi), sy) for sx, sy in sides]
        for order, (cx, cy) in enumerate(spots):
            score = covered(cx, cy, rx, ry)
            score += 0.05 * any(len(t) == 1 for t in lines) * (len(lines) > 1)  # a lone "I" reads badly
            if best is None or score < best[0] - 0.02:
                best = (score, cx, cy, rx, ry, lines)
        if best[0] <= 0.06:  # brushing a strand of hair is fine; a tall thin balloon is not
            break
    _, cx, cy, rx, ry, lines = best
    tail = None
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
                if face:  # stop at the head's edge: a tail over the forehead reads as a mistake
                    reach = min(reach, max(_to_box(ex, ey, ux, uy, face), font_px * 0.9))
                tip = (ex + ux * reach, ey + uy * reach)
                base_half = min(rx, ry) * 0.22
                px, py = -uy, ux
                inner = 0.75 * t  # start the tail inside the ellipse so the fill merges
                bx, by = cx + ux * inner, cy + uy * inner
                tail = [[bx + px * base_half, by + py * base_half], [bx - px * base_half, by - py * base_half], list(tip)]
    return {"cx": cx, "cy": cy, "rx": rx, "ry": ry, "lines": lines, "fontPx": font_px, "tail": tail}
