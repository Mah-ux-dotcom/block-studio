"""Comic looks made from a shot's render passes (numpy only, no bpy, so it is unit-tested).

Inputs are float arrays, top row first, values 0..1 as stored in the PNGs (sRGB):
  lit     H x W x 3  the normal render (lights, shadows, highlights)
  albedo  H x W x 3  every material's own colour, no lighting
  mask    H x W      1 where a character is visible, 0 elsewhere

shade() divides the lighting out of the render, so each style decides itself how light and
shadow look:
  manhwa_colour()  webtoon cel shading: flat colour, one hard shadow tone tinted warm
                   red-brown, a glossy highlight, sharp characters over a soft blurred room
  draw_strokes()   ink line art (from Blender's Line Art strokes) with tapered, weighted lines
  manga_levels()   ink plan for black-and-white pages, as four grey levels the page composer
                   turns into ink at print resolution: 0 solid black, 1/3 hatching,
                   2/3 dot screentone, 1 paper white; close-ups get focus lines behind the cast
"""
from __future__ import annotations

import math

import numpy as np

BLACK, HATCH, TONE, WHITE = 0.0, 1 / 3, 2 / 3, 1.0
# webtoon shadow tint (multiplied into the colour): warm red-brown, like the references
SHADOW_TINT = np.array([0.68, 0.48, 0.52], dtype=np.float32)


def melanin_srgb(melanin, redness=0.0):
    """Approximate display colour of Principled Hair BSDF melanin settings (for flat colour passes)."""
    m = min(max(float(melanin), 0.0), 1.0) ** 0.55
    blonde, black, red = np.array([0.86, 0.7, 0.45]), np.array([0.05, 0.04, 0.035]), np.array([0.62, 0.22, 0.08])
    base = blonde + (black - blonde) * m
    r = min(max(float(redness), 0.0), 1.0) * (1 - m * 0.8)
    return tuple(float(v) for v in base + (red - base) * r)


def luminance(rgb):
    return rgb[..., 0] * 0.2126 + rgb[..., 1] * 0.7152 + rgb[..., 2] * 0.0722


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def _box(a, r, axis):
    if r < 1:
        return a
    pad = [(0, 0)] * a.ndim
    pad[axis] = (r + 1, r)
    c = np.cumsum(np.pad(a, pad, mode="edge"), axis=axis, dtype=np.float64)
    hi = np.take(c, np.arange(2 * r + 1, c.shape[axis]), axis=axis)
    lo = np.take(c, np.arange(0, c.shape[axis] - 2 * r - 1), axis=axis)
    return ((hi - lo) / (2 * r + 1)).astype(np.float32)


def blur(a, sigma):
    """Gaussian-like blur (three box passes per axis); works on H x W or H x W x C."""
    if sigma < 0.5:
        return a.astype(np.float32)
    r = max(1, int(round((math.sqrt(12 * sigma * sigma / 3 + 1) - 1) / 2)))
    out = a.astype(np.float32)
    for axis in (0, 1):
        for _ in range(3):
            out = _box(out, r, axis)
    return out


def shade(lit, albedo, mask=None, sigma=0.8):
    """Light falling on each pixel, ~1.0 for fully lit surfaces, ~0 in shadow, >1 in highlights."""
    lin = lambda c: np.power(np.clip(c, 0, 1), 2.2)  # noqa: E731
    s = luminance(lin(lit)) / np.maximum(luminance(lin(albedo)), 0.002)
    s = blur(np.minimum(s, 4.0), sigma)
    # normalise on reasonably light surfaces only: near-black colours make the ratio unreliable
    a = luminance(albedo)
    ok = a > 0.35  # skin and light cloth; strand hair scatters more light than its flat colour says
    if (ok & (mask > 0.5) if mask is not None else ok).sum() < 200:
        ok = a > 0.15
    sel = ok & (mask > 0.5) if mask is not None else ok
    if sel.sum() < 200:
        sel = ok if ok.sum() >= 200 else np.ones_like(ok)
    pick = s[sel]
    ref = float(np.percentile(pick, 85)) if pick.size else 1.0
    return s / max(ref, 1e-4)


def _scale(shape):
    return max(shape[0], shape[1]) / 1280.0


# the room as drawn: brush size of the flat colour, strength of its ink edges, colour kept (closer = calmer)
ROOM_PAINT = {"extreme": (6.0, 0.25, 0.7), "close": (5.0, 0.35, 0.75), "medium": (4.0, 0.45, 0.85), "wide": (3.0, 0.55, 0.9)}


def flat_paint(img, r):
    """Kuwahara filter: each pixel takes the calmest of its four neighbouring squares, which turns render
    grain and texture into flat patches of colour with crisp edges."""
    n = r + 1
    h, w = img.shape[:2]

    def sums(a):
        a = np.pad(a, ((r, r), (r, r), (0, 0)), mode="edge")
        c = np.cumsum(np.cumsum(a, 0, dtype=np.float64), 1)
        return np.pad(c, ((1, 0), (1, 0), (0, 0)))

    y = luminance(img)[..., None]
    c = sums(np.concatenate([img, y, y * y], axis=2))
    best, low = None, None
    for y0 in (np.arange(h), np.arange(h) + r):
        for x0 in (np.arange(w), np.arange(w) + r):
            q = ((c[y0 + n][:, x0 + n] - c[y0][:, x0 + n] - c[y0 + n][:, x0] + c[y0][:, x0]) / n ** 2).astype(np.float32)
            var = q[..., 4] - q[..., 3] ** 2
            if best is None:
                best, low = q[..., :3], var
            else:
                better = var < low
                best, low = np.where(better[..., None], q[..., :3], best), np.where(better, var, low)
    return best


def painted_room(lit, mask, shot="medium"):
    """The location as a drawn background: flat colour with ink along its edges, instead of a blurred render."""
    k = _scale(mask.shape)
    brush, ink, keep = ROOM_PAINT.get(shot, ROOM_PAINT["wide" if shot == "full" else "medium"])
    m = (blur(mask, 1.5 * k) > 0.02).astype(np.float32)[..., None]
    # behind the cast: the room's own colours carried inwards, so nobody leaves a halo
    fill = blur(lit * (1 - m), 14.0 * k) / np.maximum(blur(1 - m, 14.0 * k), 1e-3)
    room = lit * (1 - m) + fill * m
    r = max(2, int(round(brush * k)))
    room = flat_paint(flat_paint(room, r), r)
    gy, gx = np.gradient(blur(luminance(room), k))
    edge = smoothstep(0.018, 0.06, np.hypot(gx, gy) * k)[..., None] * (1 - m)
    grey = luminance(room)[..., None]
    return np.clip((grey + (room - grey) * keep) * (1 - ink * edge), 0, 1).astype(np.float32)


def manhwa_colour(lit, albedo, mask, threshold=0.5, shot="medium"):
    """Cel-shaded characters (flat colour, tinted two-tone shadow, highlight) over a drawn room."""
    k = _scale(mask.shape)
    s = shade(lit, albedo, mask, 0.8 * k)
    lit_part = smoothstep(threshold - 0.04, threshold + 0.04, s)[..., None]
    base = np.clip(albedo * 1.04, 0, 1)
    col = base * SHADOW_TINT + (base - base * SHADOW_TINT) * lit_part
    deep = smoothstep(0.2, 0.1, s)[..., None]          # contact / occlusion: a second, darker step
    col = col * (1 - 0.28 * deep)
    gloss = (smoothstep(1.25, 1.4, s) * smoothstep(0.45, 0.6, luminance(lit)))[..., None]
    col = col + (np.minimum(base * 1.25 + 0.25, 1.0) - col) * gloss * 0.85
    m = mask[..., None].astype(np.float32)
    room = painted_room(lit, mask, shot)
    glow = blur(np.maximum(luminance(lit) - 0.72, 0)[..., None] * lit, 18.0 * k) * 0.35
    out = room * (1 - m) + col * m + glow * (1 - 0.6 * m)
    return np.clip(out, 0, 1).astype(np.float32)


def focus_lines(h, w, cx, cy, seed=7, count=110, inner=0.16):
    """Radial ink strokes toward (cx, cy) in pixels: thick at the frame edge, tapering inward."""
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    dx, dy = xx - cx, yy - cy
    r = np.hypot(dx, dy)
    rmax = float(np.hypot(max(cx, w - cx), max(cy, h - cy)))
    theta = (np.arctan2(dy, dx) + math.pi) / (2 * math.pi)        # 0..1
    b = np.minimum((theta * count).astype(np.int32), count - 1)
    centre = (np.arange(count) + rng.uniform(0.2, 0.8, count)) / count
    width = rng.uniform(0.18, 0.5, count) / count                  # half width at the edge
    start = rng.uniform(inner, inner + 0.22, count) * rmax
    t = np.clip((r - start[b]) / np.maximum(rmax - start[b], 1.0), 0, 1)
    return (np.abs(theta - centre[b]) < width[b] * t) & (t > 0)


# feelings that earn focus lines behind a close-up; a calm face gets clean paper, a low one a quiet tone
DRAMATIC = {"anger", "shock", "intimidating", "frustration"}
LOW = {"sadness", "disappointment", "exhaustion", "holding_back"}


def manga_levels(lit, albedo, mask, shot="medium", focus=None, seed=7, feeling=None):
    """Ink plan: black for dark colours (hair, dark clothes) with white sheen where light hits,
    hatching in shadow, dot tone on mid colours, paper white for light lit surfaces.
    focus: (x, y) in pixels for close-up focus lines (behind the characters)."""
    k = _scale(mask.shape)
    s = shade(lit, albedo, mask, 0.8 * k)
    a = luminance(albedo)
    light = luminance(lit)
    out = np.full(a.shape, WHITE, dtype=np.float32)
    out[a < 0.55] = TONE
    shadow = s < 0.5
    out[shadow] = HATCH
    out[shadow & (a < 0.55) & (s < 0.28)] = BLACK
    dark = a < 0.2
    out[dark] = BLACK
    out[dark & (light > np.maximum(a * 3.0, 0.42))] = WHITE        # sheen on black hair / leather
    # background (no characters): drawn lighter so the cast reads first
    bg = mask < 0.5
    bgl = np.full(a.shape, WHITE, dtype=np.float32)
    bgl[light < 0.45] = TONE
    bgl[light < 0.22] = HATCH
    bgl[light < 0.07] = BLACK
    paper = shot in ("close", "extreme") and focus is not None
    if paper:
        bgl[:] = WHITE
        if feeling in DRAMATIC:
            bgl[focus_lines(*a.shape, focus[0], focus[1], seed)] = BLACK
        elif feeling in LOW:
            bgl[: int(a.shape[0] * 0.45)] = TONE
    out = clean_levels(out)          # no salt-and-pepper specks from strand hair and noise
    out[bg] = clean_levels(bgl)[bg] if not paper else bgl[bg]
    return out


def mask_box(mask, min_share=0.0015):
    """Box of a character mask as fractions (x0, y0, x1, y1) from the top-left; None when hardly visible."""
    m = mask > 0.5
    if m.mean() < min_share:
        return None
    ys, xs = np.where(m.any(axis=1))[0], np.where(m.any(axis=0))[0]
    h, w = m.shape
    return [round(float(v), 4) for v in (xs[0] / w, ys[0] / h, (xs[-1] + 1) / w, (ys[-1] + 1) / h)]


def pen_lines(y, k):
    """Drawn lines of a picture as ink coverage: places darker than their surroundings, a little widened."""
    fine = smoothstep(0.02, 0.08, blur(y, 2.4 * k) - y)
    broad = smoothstep(0.05, 0.14, blur(y, 5.0 * k) - y)
    return np.clip(blur(np.maximum(fine, broad), 0.8 * k) * 1.7, 0, 1)


def _widen(a, r):
    """Grow bright areas by r pixels (a max filter, per axis)."""
    out = a
    for axis in (0, 1):
        base = out
        for d in range(1, int(r) + 1):
            for s in (d, -d):
                moved = np.roll(base, s, axis)
                edge = [slice(None)] * base.ndim
                edge[axis] = slice(0, d) if s > 0 else slice(-d, None)
                moved[tuple(edge)] = 0
                out = np.maximum(out, moved)
    return out


def weighted_lines(y, mask, k, contour=1.0, inner=0.75):
    """Pen lines with weight. The drawing's own lines, never a traced outline: those along the figure's
    silhouette swell, most on the shadow side, and lines inside the form stay thin."""
    lines = pen_lines(y, k)
    m = np.clip(mask, 0, 1).astype(np.float32)
    near = blur(m, 7.0 * k)
    rim = smoothstep(0.93, 0.72, near) * (m > 0.05)          # a band along the silhouette
    level = blur(y * m, 9.0 * k) / np.maximum(blur(m, 9.0 * k), 0.05)
    shadow = smoothstep(0.75, 0.3, level)
    thin, thick = _widen(lines, max(1, round(1.2 * k))), _widen(lines, max(1, round(2.6 * k)))
    swell = np.clip(rim * contour * (0.45 + 0.55 * shadow), 0, 1)
    heavy = np.where(shadow > 0.5, thick, thin)
    return np.clip(lines * (inner + (1 - inner) * rim) + (heavy - lines) * swell, 0, 1)


def deepen_lines(y, mask, k, contour=1.0, inner=0.8):
    """How much to darken each pixel (0..1) so a drawing reads as inked. Inside the form every line is
    deepened by its own contrast, so tapers and hairlines survive; only silhouette lines gain width."""
    k = max(k, 0.6)                                          # small panels still have lines to find
    detail = np.maximum(blur(y, 2.4 * k) - y, 0) / np.maximum(y, 0.08)
    own = np.clip(1.5 * inner * detail, 0, 0.85)
    m = np.clip(mask, 0, 1).astype(np.float32)
    rim = smoothstep(0.9, 0.62, blur(m, 5.0 * k)) * (m > 0.05)
    level = blur(y * m, 9.0 * k) / np.maximum(blur(m, 9.0 * k), 0.05)
    shadow = smoothstep(0.75, 0.3, level)
    edge = rim * contour * (0.35 + 0.5 * shadow) * smoothstep(0.02, 0.10, blur(y, 3.5 * k) - y)
    return np.maximum(own, np.clip(edge, 0, 1))


def ink_manhwa(rgb, mask, ink=None):
    """Webtoon inks on a redrawn panel. The cast: pen lines deepened (deepen_lines) and near-blacks (hair,
    dark cloth) made solid between their strands, while mid tones keep their hue. The room: calmer colour, so the cast leads.
    ink: the art direction's settings (artDirections.json)."""
    ink = {"line": 1.0, "black": 0.07, "room": 0.62, "saturation": 1.0, "contour": 1.0, "inner": 0.8, **(ink or {})}
    black, knee = ink["black"], ink["black"] + 0.12
    k = _scale(mask.shape)
    y = luminance(rgb)
    t = np.clip((y - black) / (knee - black), 0, 1)
    target = np.where(y < knee, knee * t * t * (3 - 2 * t), y)
    strands = smoothstep(0.004, 0.02, np.abs(y - blur(y, 3.0 * k))) * 0.8          # strands and folds stay readable in blacks
    target = target + (y - target) * strands
    gain = np.where(y > 1e-4, target / np.maximum(y, 1e-4), 0)
    # dark but coloured areas (brown or red hair, navy cloth) keep their hue instead of turning black
    top = blur(rgb.max(axis=2), 2.0 * k)
    hue = smoothstep(0.35, 0.65, (top - blur(rgb.min(axis=2), 2.0 * k)) / np.maximum(top, 0.05)) * smoothstep(0.06, 0.14, top) * smoothstep(0.4, 0.25, y)
    gain = gain + (np.maximum(gain, 1.25) - gain) * hue
    cast = np.clip(rgb * gain[..., None], 0, 1) * (1 - ink["line"] * (0.92 - 0.5 * hue) * deepen_lines(y, mask, k, ink["contour"], ink["inner"]))[..., None]
    own = luminance(cast)[..., None]
    cast = np.clip(own + (cast - own) * ink["saturation"], 0, 1)
    grey = y[..., None]
    room = np.clip(grey + (rgb - grey) * ink["room"], 0, 1)
    m = np.clip(mask, 0, 1)[..., None]
    return (room * (1 - m) + cast * m).astype(np.float32)


def ink_redraw(rgb, room, mask, core=None, ink=None):
    """Ink plan (see manga_levels) from a redrawn colour panel. The cast: pen lines and dark areas solid
    black, deep shadow hatched, mid tones dotted, lit skin and light cloth paper white. Everything
    outside the cast mask is `room`, Blender's own ink plan of the location. core: the exact 3D outline;
    between it and the (grown) mask only solid ink counts, so hair can stray without a halo of tone."""
    ink = {"line": 1.0, "black": 0.27, "tone": 0.66, "hatch": 0.44, "contour": 1.0, "inner": 0.9, **(ink or {})}
    k = _scale(mask.shape)
    y = luminance(rgb)
    inside = mask > 0.5
    ref = float(np.percentile(y[inside], 88)) if inside.sum() > 200 else 1.0
    v = np.clip(y / max(ref, 0.35), 0, 1)
    flat = blur(v, 2.2 * k)                                   # tone areas without pen lines and noise
    plan = np.full(v.shape, WHITE, dtype=np.float32)
    plan[flat < ink["tone"]] = TONE
    plan[flat < ink["hatch"]] = HATCH
    plan = clean_levels(plan, 1.6 * k)
    local = blur(v, 5.0 * k)
    plan[(weighted_lines(v, mask, k, ink["contour"], ink["inner"]) > 1 - 0.5 * ink["line"]) & (v < 0.85)] = BLACK         # pen lines: darker than what is around them
    dark = v < ink["black"]
    plan[dark] = BLACK
    plan[(blur(dark.astype(np.float32), 3.0 * k) > 0.45) & (v - local > 0.05)] = WHITE   # sheen in black hair
    if core is not None:
        inside = inside & ((core > 0.5) | (plan == BLACK))
    return np.where(inside, plan, room).astype(np.float32)


def clean_levels(levels, sigma=1.2):
    """Smooth an ink plan and snap it back to the four levels: removes isolated specks."""
    v = np.round(blur(levels, sigma) * 3) / 3
    return np.clip(v, 0, 1).astype(np.float32)


def line_mask(mask, grow_px):
    """Character coverage grown by a few pixels, for keeping outlines on the cast only."""
    return np.clip(blur(mask.astype(np.float32), max(grow_px, 0.6)) * 4.0, 0, 1)


def stroke_widths(n, base, seed=0, taper=0.18, wobble=0.12):
    """Pen pressure along a stroke of n points: thin at both ends, full in the middle, a slight wobble."""
    if n < 2:
        return np.full(n, base * 0.6, dtype=np.float32)
    t = np.linspace(0.0, 1.0, n)
    ends = np.minimum(t, 1 - t) / max(taper, 1e-3)
    profile = 0.35 + 0.65 * np.clip(ends, 0, 1) ** 0.7
    rng = np.random.default_rng(seed)
    wob = 1 + wobble * np.sin(t * math.pi * rng.uniform(1, 3) + rng.uniform(0, 6.28))
    return (base * profile * wob).astype(np.float32)


def draw_strokes(h, w, strokes, aa=0.75):
    """Rasterise ink strokes: each is (points N x 2 in pixels, radii N). Returns coverage H x W in 0..1."""
    cov = np.zeros((h, w), dtype=np.float32)
    for pts, rad in strokes:
        pts = np.asarray(pts, dtype=np.float32)
        rad = np.asarray(rad, dtype=np.float32)
        for i in range(len(pts) - 1):
            (x0, y0), (x1, y1) = pts[i], pts[i + 1]
            r0, r1 = float(rad[i]), float(rad[i + 1])
            rm = max(r0, r1) + aa + 1
            bx0, bx1 = int(max(min(x0, x1) - rm, 0)), int(min(max(x0, x1) + rm + 1, w))
            by0, by1 = int(max(min(y0, y1) - rm, 0)), int(min(max(y0, y1) + rm + 1, h))
            if bx0 >= bx1 or by0 >= by1:
                continue
            yy, xx = np.mgrid[by0:by1, bx0:bx1].astype(np.float32)
            dx, dy = x1 - x0, y1 - y0
            ll = dx * dx + dy * dy
            t = np.clip(((xx - x0) * dx + (yy - y0) * dy) / ll, 0, 1) if ll > 1e-6 else np.zeros_like(xx)
            d = np.hypot(xx - (x0 + t * dx), yy - (y0 + t * dy))
            r = r0 + (r1 - r0) * t
            c = np.clip((r + aa * 0.5 - d) / aa, 0, 1)
            np.maximum(cov[by0:by1, bx0:bx1], c, out=cov[by0:by1, bx0:bx1])
    return cov


def silhouette(mask, width):
    """Outer contour of a mask as ink coverage about `width` pixels thick (bold cast outline)."""
    m = (mask > 0.5).astype(np.float32)
    grown = blur(m, max(width * 0.6, 0.6))
    edge = np.clip((grown - 0.02) * 6, 0, 1) * np.clip((1 - m) + (1 - blur(m, 0.8)) * 2, 0, 1)
    return np.clip(edge, 0, 1)
