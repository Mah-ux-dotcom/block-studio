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


ROOM_BLUR = {"close": 11.0, "medium": 6.0, "wide": 2.5}


def manhwa_colour(lit, albedo, mask, threshold=0.5, shot="medium"):
    """Cel-shaded characters (flat colour, tinted two-tone shadow, highlight) over a blurred room."""
    k = _scale(mask.shape)
    s = shade(lit, albedo, mask, 0.8 * k)
    lit_part = smoothstep(threshold - 0.04, threshold + 0.04, s)[..., None]
    base = np.clip(albedo * 1.04, 0, 1)
    col = base * SHADOW_TINT + (base - base * SHADOW_TINT) * lit_part
    deep = smoothstep(0.2, 0.1, s)[..., None]          # contact / occlusion: a second, darker step
    col = col * (1 - 0.28 * deep)
    gloss = (smoothstep(1.25, 1.4, s) * smoothstep(0.45, 0.6, luminance(lit)))[..., None]
    col = col + (np.minimum(base * 1.25 + 0.25, 1.0) - col) * gloss * 0.85
    # room: soft focus, weighted by the background only so characters don't bleed into it
    m = mask[..., None].astype(np.float32)
    sig = ROOM_BLUR.get(shot, 6.0) * k
    room = blur(lit * (1 - m), sig) / np.maximum(blur(1 - m, sig), 1e-3)
    grey = luminance(room)[..., None]
    room = np.clip(grey + (room - grey) * 1.15, 0, 1)   # a touch more saturated, like painted bgs
    glow = blur(np.maximum(luminance(lit) - 0.72, 0)[..., None] * lit, 18.0 * k) * 0.9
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


def manga_levels(lit, albedo, mask, shot="medium", focus=None, seed=7):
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
    if shot == "close" and focus is not None:
        bgl[:] = WHITE
        bgl[focus_lines(*a.shape, focus[0], focus[1], seed)] = BLACK
    out = clean_levels(out)          # no salt-and-pepper specks from strand hair and noise
    out[bg] = clean_levels(bgl)[bg] if not (shot == "close" and focus is not None) else bgl[bg]
    return out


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


def joint_lines(x0, x1, y0, y1, width, row, offset=0.5, skip=0.0, seed=3, step=0.3):
    """Polylines [(x, y), ...] for the joints between slabs, tiles or boards of width x row, on the same
    grid as Blender's Brick Texture (even rows shifted by `offset`). skip: share of joint pieces the pen
    leaves out. Points every `step`, so a line can get thinner as it runs away from the camera."""
    rng = np.random.default_rng(seed)
    out = []

    def line(ax, ay, bx, by):
        if rng.random() >= skip and math.hypot(bx - ax, by - ay) > 0.02:
            n = max(3, int(math.hypot(bx - ax, by - ay) / step) + 1)
            out.append([(ax + (bx - ax) * t, ay + (by - ay) * t) for t in np.linspace(0, 1, n)])

    def cuts(lo, hi, size, shift=0.0):
        k = math.ceil((lo - shift) / size + 1e-6)
        inner = []
        while k * size + shift < hi - 1e-6:
            inner.append(k * size + shift)
            k += 1
        return inner

    for y in cuts(y0, y1, row):
        x = x0
        while x < x1 - 1e-6:  # uneven lengths, as if ruled by hand
            end = min(x1, x + width * rng.integers(2, 5))
            line(x, y, end, y)
            x = end
    edges = [y0] + cuts(y0, y1, row) + [y1]
    for a, b in zip(edges[:-1], edges[1:]):
        even = math.floor((a + b) / 2 / row) % 2 == 0
        for x in cuts(x0, x1, width, width * (1 - offset) if even and offset else 0.0):
            line(x, a, x, b)
    return out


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


def halve(a):
    """2x2 box average (H x W): a drawing made at twice the size, brought to panel size."""
    return (a[0::2, 0::2] + a[1::2, 0::2] + a[0::2, 1::2] + a[1::2, 1::2]) / 4


def _spread(free, seen):
    """Extend `seen` along each row's unbroken free run."""
    walls = ~free
    walls = np.concatenate([np.ones((free.shape[0], 1), bool), walls], axis=1)
    ids = np.cumsum(walls.ravel()).reshape(walls.shape)[:, 1:]
    hit = np.bincount(ids.ravel(), weights=(seen & free).ravel()) > 0
    return hit[ids] & free


def _open_edge(free, body):
    """Free stretches of one picture edge that are background: a stretch between two drawn lines counts
    as the figure being cut off there when the mannequin (body) stands behind enough of it."""
    out = free.copy()
    ends = np.flatnonzero(np.diff(np.concatenate(([0], free.view(np.int8), [0]))))
    for a, b in zip(ends[0::2], ends[1::2]):
        if body[a:b].mean() > 0.3:
            out[a:b] = False
    return out


def enclosed(alpha, gap=3, body=None):
    """What lies inside drawn outlines (H x W bool), so line art covers the background behind it.
    Reached from an edge = outside, except where the figure itself is cut off by that edge: body is the
    mannequin's mask (H x W bool); without one, only the bottom edge is taken as cut off. gap: openings in the line up to about this many pixels still count as closed."""
    ink = alpha > 0.35
    wall = blur(ink.astype(np.float32), max(gap * 0.6, 0.6)) > 0.12 if gap else ink
    free = ~wall
    seen = np.zeros_like(free)
    if body is None:
        seen[0], seen[:, 0], seen[:, -1] = free[0], free[:, 0], free[:, -1]
    else:
        for at in (np.s_[0], np.s_[-1], np.s_[:, 0], np.s_[:, -1]):
            seen[at] |= _open_edge(np.ascontiguousarray(free[at]), body[at])
    while True:
        new = _spread(free, seen)
        new = _spread(free.T, new.T).T
        if (new == seen).all():
            break
        seen = new
    outside = blur(seen.astype(np.float32), max(gap * 0.6, 0.6)) > 0.02 if gap else seen  # back up to the line itself
    return ~outside & ~ink


def silhouette(mask, width):
    """Outer contour of a mask as ink coverage about `width` pixels thick (bold cast outline)."""
    m = (mask > 0.5).astype(np.float32)
    grown = blur(m, max(width * 0.6, 0.6))
    edge = np.clip((grown - 0.02) * 6, 0, 1) * np.clip((1 - m) + (1 - blur(m, 0.8)) * 2, 0, 1)
    return np.clip(edge, 0, 1)
