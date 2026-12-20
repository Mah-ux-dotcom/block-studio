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


def head_focus(heads):
    """Focus points for cover_crop from visible heads: each head's centre and the top of its hair
    (about 1.5 x centre-to-mouth above the centre), so a close-up keeps the whole head in the panel."""
    pts = []
    for hd in heads or []:
        if not hd.get("visible"):
            continue
        x, y = hd["x"], hd["y"]
        pts.append((x, y))
        if hd.get("mouthY") is not None and 0 <= x <= 1:
            pts.append((x, max(0.0, y - 1.5 * (hd["mouthY"] - y))))
    return pts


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
        top = min(max(highest - 0.06 * span, 0.0), 1.0 - span)
    return (0.0, 1.0 - top - span, 1.0, 1.0 - top)


def image_to_panel(px, py, crop, rect):
    """A point given as 0..1 of the source image (y from the top) -> page pixels inside rect."""
    u0, v0, u1, v1 = crop
    x, y, w, h = rect
    # v in crop is bottom-up (UV); py is top-down
    fx = (px - u0) / (u1 - u0)
    fy = ((1 - py) - v0) / (v1 - v0)
    return x + fx * w, y + (1 - fy) * h


def balloon(rect, text, mouth=None, head=None, font_px=34, max_chars=16, upper=False):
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
    if mouth and head:
        # the tail stops at the edge of the face (a circle round the head), never across it
        hr = max(math.hypot(mouth[0] - head[0], mouth[1] - head[1]) * 1.9, font_px * 1.2)
        vx, vy = cx - head[0], cy - head[1]
        vl = math.hypot(vx, vy) or 1.0
        # a balloon over the face itself (a tight close-up) gets no tail rather than one across the face
        mouth = (head[0] + vx / vl * hr, head[1] + vy / vl * hr) if vl > hr + min(rx, ry) * 0.5 else None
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
                reach = min(room * (0.9 if head else 0.55), font_px * 4.5)
                tip = (ex + ux * reach, ey + uy * reach)
                base_half = min(rx, ry) * 0.22
                px, py = -uy, ux
                inner = 0.75 * t  # start the tail inside the ellipse so the fill merges
                bx, by = cx + ux * inner, cy + uy * inner
                tail = [[bx + px * base_half, by + py * base_half], [bx - px * base_half, by - py * base_half], list(tip)]
    return {"cx": cx, "cy": cy, "rx": rx, "ry": ry, "lines": lines, "fontPx": font_px, "tail": tail}


def text_size(lines, font_px):
    """Width and height a block of lettering takes."""
    return max(len(t) for t in lines) * font_px * 0.58, len(lines) * font_px * 1.22


def caption_box(rect, text, font_px=28, max_chars=24, corner="top-left"):
    """A narration box: a rectangle tucked into a panel corner (manhwa captions sit top-left).
    Returns {x, y, w, h, cx, cy, lines, fontPx}."""
    x, y, w, h = rect
    lines = wrap(text, max_chars)
    tw, th = text_size(lines, font_px)
    pad = font_px * 0.55
    bw, bh = min(w * 0.9, tw + 2 * pad), th + 2 * pad
    m = max(14, font_px * 0.5)
    bx = x + m if "left" in corner else x + w - m - bw
    by = y + m if "top" in corner else y + h - m - bh
    return {"x": bx, "y": by, "w": bw, "h": bh, "cx": bx + bw / 2, "cy": by + bh / 2, "lines": lines, "fontPx": font_px}


def thought_box(rect, text, font_px=28, max_chars=20, head=None, avoid=()):
    """A thought: a soft-cornered box with no tail, beside the thinker's head (or the top of the panel),
    clear of the face and of boxes already placed (avoid: [(x, y, w, h)])."""
    x, y, w, h = rect
    lines = wrap(text, max_chars)
    tw, th = text_size(lines, font_px)
    pad = font_px * 0.7
    bw, bh = min(w * 0.8, tw + 2 * pad), th + 2 * pad
    m = max(16, font_px * 0.6)
    cands = []
    if head:
        for side in (1, -1):
            cands.append((head[0] + side * (font_px * 4 + bw / 2) - bw / 2, head[1] - bh - font_px * 2))
            cands.append((head[0] + side * (font_px * 4 + bw / 2) - bw / 2, head[1] - bh / 2))
    cands += [(x + (w - bw) / 2, y + m), (x + w - m - bw, y + m), (x + m, y + m), (x + (w - bw) / 2, y + h - m - bh)]

    def ok(c):
        bx, by = c
        if bx < x + m * 0.5 or by < y + m * 0.5 or bx + bw > x + w - m * 0.5 or by + bh > y + h - m * 0.5:
            return False
        if head and abs(bx + bw / 2 - head[0]) < bw / 2 + font_px * 2 and abs(by + bh / 2 - head[1]) < bh / 2 + font_px * 2.5:
            return False
        return all(bx + bw < ax or ax + aw < bx or by + bh < ay or ay + ah < by for ax, ay, aw, ah in avoid)

    bx, by = next((c for c in cands if ok(c)), cands[-4 if head else 0])
    bx = min(max(bx, x + m * 0.5), x + w - m * 0.5 - bw)
    by = min(max(by, y + m * 0.5), y + h - m * 0.5 - bh)
    return {"x": bx, "y": by, "w": bw, "h": bh, "cx": bx + bw / 2, "cy": by + bh / 2, "lines": lines, "fontPx": font_px,
            "radius": min(bw, bh) * 0.28}


def rounded_rect_points(x, y, w, h, r, n=6):
    pts = []
    for cx, cy, a0 in ((x + w - r, y + r, -90), (x + w - r, y + h - r, 0), (x + r, y + h - r, 90), (x + r, y + r, 180)):
        for k in range(n + 1):
            a = math.radians(a0 + 90 * k / n)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def burst_points(cx, cy, rx, ry, spikes=16, depth=0.22, seed=0):
    """A shout balloon: a jagged burst round an ellipse (points alternate out and in)."""
    import random
    rng = random.Random(seed)
    pts = []
    for k in range(spikes * 2):
        a = 2 * math.pi * k / (spikes * 2)
        f = (1 + depth * rng.uniform(0.7, 1.3)) if k % 2 == 0 else (1 - depth * 0.35)
        pts.append((cx + rx * f * math.cos(a), cy + ry * f * math.sin(a)))
    return pts


def chant_balloons(rect, text, font_px=30, count=3, seed=0, avoid=()):
    """A crowd shouting: the same short line in several burst balloons spread along the top of the panel."""
    import random
    rng = random.Random(seed)
    x, y, w, h = rect
    lines = wrap(text.upper(), 12)
    tw, th = text_size(lines, font_px)
    rx, ry = tw / 2 * 1.35 + font_px * 0.5, th / 2 * 1.4 + font_px * 0.5
    out = []
    n = max(1, min(count, int(w // (2.4 * rx)) or 1))
    for k in range(n):
        cx = x + w * (k + 0.5) / n + rng.uniform(-0.08, 0.08) * w / n
        cy = y + ry * 1.35 + (h * 0.07 if k % 2 else 0) + rng.uniform(0, h * 0.04)
        cx = min(max(cx, x + rx * 1.25), x + w - rx * 1.25)
        cy = min(cy, y + h - ry * 1.3)
        out.append({"cx": cx, "cy": cy, "rx": rx, "ry": ry, "lines": lines, "fontPx": font_px, "seed": seed + k})
    return out


def sfx_layout(rect, text, avoid=(), focus=None):
    """Sound-effect lettering: big, bold, tilted, across the open part of the panel (not on the faces).
    Returns {cx, cy, size, angle (degrees), text}."""
    x, y, w, h = rect
    word = text.strip().strip("*").upper()
    size = min(w * 1.3 / max(3, len(word)), h * 0.22)
    cands = [(x + w * 0.5, y + h * 0.72), (x + w * 0.3, y + h * 0.55), (x + w * 0.7, y + h * 0.55), (x + w * 0.5, y + h * 0.3)]
    faces = [f for f in (focus or [])]

    def clear(c):
        return all(math.hypot(c[0] - fx, c[1] - fy) > size * 1.4 for fx, fy in faces) and \
            all(not (ax - size < c[0] < ax + aw + size and ay - size * 0.6 < c[1] < ay + ah + size * 0.6) for ax, ay, aw, ah in avoid)

    def room(c):  # distance to the nearest face; boxes count as faces here
        d = [math.hypot(c[0] - fx, c[1] - fy) for fx, fy in faces] or [1e9]
        return min(d) - (1e6 if any(ax - size < c[0] < ax + aw + size and ay - size * 0.6 < c[1] < ay + ah + size * 0.6
                                    for ax, ay, aw, ah in avoid) else 0)

    cands += [(x + w * 0.5, y + h * 0.88), (x + w * 0.25, y + h * 0.85), (x + w * 0.75, y + h * 0.85)]
    cx, cy = next((c for c in cands if clear(c)), None) or max(cands, key=room)
    return {"cx": cx, "cy": cy, "size": size, "angle": -8.0 if len(word) % 2 else 7.0, "text": word}


def speed_lines(rect, focus=None, count=90, clear=0.42, seed=0):
    """Manga focus lines for a fast-motion panel: thin black wedges from the frame edge toward a focus
    point, stopping short of it so the middle stays readable. Returns triangles [[x, y] x3]."""
    import random
    rng = random.Random(seed)
    x, y, w, h = rect
    fx, fy = focus or (x + w / 2, y + h / 2)
    reach = math.hypot(w, h) * 0.75
    tris = []
    for k in range(count):
        a = 2 * math.pi * (k + rng.uniform(-0.4, 0.4)) / count
        ux, uy = math.cos(a), math.sin(a)
        # where the ray leaves the panel
        ts = [t for t in ((x - fx) / ux if ux < 0 else (x + w - fx) / ux if ux > 0 else None,
                          (y - fy) / uy if uy < 0 else (y + h - fy) / uy if uy > 0 else None) if t is not None and t > 0]
        edge = min(ts) if ts else reach
        inner = edge * rng.uniform(clear, clear + 0.3)
        half = rng.uniform(1.5, 5.0) * (w / 800)
        px, py = -uy, ux
        ex, ey = fx + ux * edge, fy + uy * edge
        tris.append([[ex + px * half, ey + py * half], [ex - px * half, ey - py * half], [fx + ux * inner, fy + uy * inner]])
    return tris


def simplify(points, tol=0.75):
    """Ramer-Douglas-Peucker: the fewest points (x, y) that keep a line within `tol` px of its shape,
    so a traced stroke becomes a light, editable vector path."""
    pts = [tuple(p) for p in points]
    if len(pts) < 3:
        return pts
    keep = [False] * len(pts)
    keep[0] = keep[-1] = True
    stack = [(0, len(pts) - 1)]
    while stack:
        a, b = stack.pop()
        (ax, ay), (bx, by) = pts[a], pts[b]
        dx, dy = bx - ax, by - ay
        n = math.hypot(dx, dy)
        far, at = -1.0, -1
        for i in range(a + 1, b):
            px, py = pts[i]
            d = abs(dy * (px - ax) - dx * (py - ay)) / n if n > 1e-9 else math.hypot(px - ax, py - ay)
            if d > far:
                far, at = d, i
        if far > tol and at > 0:
            keep[at] = True
            stack += [(a, at), (at, b)]
    return [p for p, k in zip(pts, keep) if k]


def clip_polyline(pts, box):
    """The parts of a polyline inside box (x0, y0, x1, y1), cut exactly at its edges (Liang-Barsky
    per segment): a list of polylines. Points far off the page (a line passing near the camera
    projects to huge coordinates) never reach the vector file."""
    x0, y0, x1, y1 = box
    runs, cur = [], []
    for (ax, ay), (bx, by) in zip(pts[:-1], pts[1:]):
        dx, dy = bx - ax, by - ay
        t0, t1, ok = 0.0, 1.0, True
        for p_, q_ in ((-dx, ax - x0), (dx, x1 - ax), (-dy, ay - y0), (dy, y1 - ay)):
            if abs(p_) < 1e-12:
                if q_ < 0:
                    ok = False
                    break
                continue
            r = q_ / p_
            if p_ < 0:
                t0 = max(t0, r)
            else:
                t1 = min(t1, r)
            if t0 > t1:
                ok = False
                break
        if not ok:
            if len(cur) >= 2:
                runs.append(cur)
            cur = []
            continue
        a = (ax + t0 * dx, ay + t0 * dy)
        b = (ax + t1 * dx, ay + t1 * dy)
        if cur and (abs(cur[-1][0] - a[0]) > 1e-6 or abs(cur[-1][1] - a[1]) > 1e-6):
            if len(cur) >= 2:
                runs.append(cur)
            cur = []
        if not cur:
            cur = [a]
        cur.append(b)
        if t1 < 1.0:  # leaves the box here
            runs.append(cur)
            cur = []
    if len(cur) >= 2:
        runs.append(cur)
    return runs


def strokes_to_page(strokes, img_w, img_h, crop, rect, tol=0.75):
    """Blender line-art strokes (image pixels, y down: [{"pts": [[x, y], ...], "w": px, "group": str}])
    placed like the panel's art: through the same crop into the panel rect (page pixels), widths
    scaled with it, cut to the panel (plus a hair of margin) and simplified."""
    u0, v0, u1, v1 = crop
    scale = rect[2] / max(1e-6, img_w * (u1 - u0))
    x, y, w, h = rect
    out = []
    for s in strokes:
        pts = [image_to_panel(px / img_w, py / img_h, crop, rect) for px, py in s["pts"]]
        for run in clip_polyline(pts, (x - 8, y - 8, x + w + 8, y + h + 8)):
            run = simplify(run, tol)
            if len(run) >= 2:
                out.append({"pts": run, "w": round(max(0.4, s.get("w", 1.5) * scale), 2), "group": s.get("group", "lines")})
    return out


def lines_svg_body(panels):
    """SVG elements for the page's vector line art: per panel a clip to its frame and one group per
    stroke kind (characters' outline / inner lines / set / hair), strokes of one width sharing a path
    with a round pen, so an artist can move points and change widths in Krita.
    panels: [{"index": n, "rect": [x, y, w, h], "strokes": [...from strokes_to_page]}]"""
    defs, body = [], []
    for p in panels:
        x, y, w, h = p["rect"]
        cid = "panel%s" % p["index"]
        defs.append('<clipPath id="%s"><rect x="%.1f" y="%.1f" width="%.1f" height="%.1f"/></clipPath>' % (cid, x, y, w, h))
        # strokes of one kind and width (to 0.5 px) share a path of many sub-paths: every point stays
        # editable, and Krita stays quick (it slows badly with thousands of separate shapes)
        buckets = {}
        for s in p["strokes"]:
            w_ = max(0.5, round(s["w"] * 2) / 2)
            buckets.setdefault((s["group"], w_), []).append("M " + " L ".join("%.1f %.1f" % (px, py) for px, py in s["pts"]))
        groups = {}
        for (g, w_), ds in sorted(buckets.items()):
            groups.setdefault(g, []).append(
                '<path d="%s" fill="none" stroke="#000000" stroke-width="%.1f" stroke-linecap="round" stroke-linejoin="round"/>'
                % (" ".join(ds), w_))
        inner = "".join('<g id="panel%s-%s">%s</g>' % (p["index"], g, "".join(v)) for g, v in sorted(groups.items()))
        body.append('<g id="panel%s-lines" clip-path="url(#%s)">%s</g>' % (p["index"], cid, inner))
    return "<defs>%s</defs>%s" % ("".join(defs), "".join(body))


def vanishing_to_page(points, crop, rect):
    """A shot's vanishing points (0..1 of the image, y from the top; may lie far outside it) placed on the
    page like the panel art: [{"axis", "x", "y"}] in page pixels."""
    out = []
    for p in points or []:
        px, py = image_to_panel(float(p["x"]), float(p["y"]), crop, rect)
        out.append({"axis": p.get("axis", "?"), "x": round(px, 2), "y": round(py, 2)})
    return out


GUIDE_COLOUR = {"x": "#c83c3c", "y": "#3ca03c", "z": "#3c5ad2"}


def perspective_guides_svg_body(panels, rays=14):
    """Perspective guide lines for drawing by hand (Clip Studio has no scriptable perspective ruler):
    per panel, lines fanning out from each vanishing point across the panel, clipped to its frame and
    coloured per axis (x red, y green, verticals blue). panels: [{"index", "rect", "vanishing"}]."""
    import math
    defs, body = [], []
    for p in panels:
        vps = p.get("vanishing") or []
        if not vps:
            continue
        x, y, w, h = p["rect"]
        cid = "guides%s" % p["index"]
        defs.append('<clipPath id="%s"><rect x="%.1f" y="%.1f" width="%.1f" height="%.1f"/></clipPath>' % (cid, x, y, w, h))
        corners = [(x, y), (x + w, y), (x, y + h), (x + w, y + h)]
        for v in vps:
            vx, vy = float(v["x"]), float(v["y"])
            angs = [math.atan2(cy - vy, cx - vx) for cx, cy in corners]
            lo, hi = min(angs), max(angs)
            if hi - lo > math.pi:  # the panel straddles the -pi/pi seam: go the short way round
                angs = [a + 2 * math.pi if a < 0 else a for a in angs]
                lo, hi = min(angs), max(angs)
            far = 4 * (w + h) + math.hypot(vx - x, vy - y)
            seg = []
            for k in range(rays + 1):
                a = lo + (hi - lo) * k / rays
                seg.append("M%.1f %.1fL%.1f %.1f" % (vx, vy, vx + far * math.cos(a), vy + far * math.sin(a)))
            body.append('<path clip-path="url(#%s)" d="%s" stroke="%s" stroke-width="1" stroke-opacity="0.6" fill="none"/>'
                        % (cid, "".join(seg), GUIDE_COLOUR.get(v.get("axis"), "#777777")))
    if not body:
        return ""
    return "<defs>%s</defs>%s" % ("".join(defs), "".join(body))
