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


def background_levels(a, light, s):
    """Ink plan of the set (no characters), drawn lighter so the cast reads first. The level follows each
    surface's own colour, so a wall or a row of lockers is one flat tone even where the light falls off
    across it (a cut on brightness alone left round patches of tone where the light crossed it).
    Only real shadows go one level darker: little light on the surface (shade < 0.25) and dark in the render
    (a ceiling lit only by bounce has a low shade but reads light, so it stays as it is). Lamps and sky stay white.
    a: albedo luminance, light: render luminance, s: shade()."""
    out = np.full(a.shape, WHITE, dtype=np.float32)
    out[a < 0.55] = TONE                              # mid colours
    out[a < 0.2] = HATCH                              # dark colours (black on the cast)
    shadow = (s < 0.25) & (light < 0.3)
    out[shadow] = np.maximum(out[shadow] - 1 / 3, BLACK)
    out[light < 0.05] = BLACK
    out[(a < 0.03) & (light > 0.5)] = WHITE           # emitters: lamps, sky
    return out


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
    bg = mask < 0.5
    bgl = background_levels(a, light, s)
    if shot == "close" and focus is not None:
        bgl[:] = WHITE
        bgl[focus_lines(*a.shape, focus[0], focus[1], seed)] = BLACK
    out = clean_levels(out)          # no salt-and-pepper specks from strand hair and noise
    out[bg] = clean_levels(bgl)[bg] if not (shot == "close" and focus is not None) else bgl[bg]
    return out


def background(lit, albedo, style=None, seed=7, mood="day"):
    """The place alone, for pages where the artist draws the characters: crisp, not softened.
    manga: ink plan; manhwa: cel shading eased toward the painted light; None: the render."""
    if style == "manga":
        return manga_levels(lit, albedo, np.zeros(lit.shape[:2], dtype=np.float32), "medium", None, seed)
    if style != "manhwa":
        return lit
    return painted_background(lit, albedo, mood, seed)


# background shadows lean cool (blue-violet), the way webtoon background painters shade a set
BG_SHADOW = np.array([0.46, 0.51, 0.70], dtype=np.float32)

# colour moods, as a webtoon background painter grades a scene: the light's tint, the shadow's tint, how much the
# picture's edges fall into shadow (vignette), and the sky's top and horizon colours (painted in for a washed-out sky)
MOODS = {
    "day": {"light": (1.00, 0.97, 0.90), "shadow": (0.46, 0.51, 0.70), "vignette": 0.22,
            "sky": ((0.40, 0.60, 0.88), (0.86, 0.92, 0.98))},
    "dusk": {"light": (1.00, 0.80, 0.60), "shadow": (0.46, 0.36, 0.58), "vignette": 0.30,
             "sky": ((0.26, 0.24, 0.52), (0.98, 0.62, 0.40))},
    "night": {"light": (0.80, 0.88, 1.00), "shadow": (0.22, 0.26, 0.46), "vignette": 0.40,
              "sky": ((0.03, 0.05, 0.14), (0.12, 0.17, 0.32))},
    "interior": {"light": (1.00, 0.94, 0.84), "shadow": (0.44, 0.46, 0.62), "vignette": 0.28, "sky": None},
    "dramatic": {"light": (1.00, 0.55, 0.45), "shadow": (0.34, 0.12, 0.16), "vignette": 0.45,
                 "sky": ((0.35, 0.05, 0.06), (0.90, 0.30, 0.20))},
}


def mood_for(time_of_day, interior=False, mood=None):
    """The mood asked for, else the time of day's (rooms by day take the interior one)."""
    if mood in MOODS:
        return mood
    if time_of_day in ("dusk", "night"):
        return time_of_day
    return "interior" if interior else "day"


def painted_sky(h, w, top, horizon, seed=7):
    """A webtoon sky: a smooth gradient with a few soft, flat-bottomed clouds."""
    y = np.linspace(0, 1, h, dtype=np.float32)[:, None, None]
    sky = np.array(top, np.float32) * (1 - y ** 0.8) + np.array(horizon, np.float32) * y ** 0.8
    sky = np.broadcast_to(sky, (h, w, 3)).copy()
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    cloud = np.zeros((h, w), np.float32)
    for _ in range(7):
        cx, cy, r = rng.uniform(0, w), rng.uniform(0.1, 0.6) * h, rng.uniform(0.08, 0.2) * w
        for k in range(5):
            ox, oy, rk = rng.uniform(-1.2, 1.2) * r, rng.uniform(-0.35, 0) * r, r * rng.uniform(0.45, 0.8)
            d = ((xx - cx - ox) / (rk * 1.6)) ** 2 + ((yy - cy - oy) / (rk * 0.35)) ** 2  # long and thin
            cloud = np.maximum(cloud, np.clip(1.6 - d, 0, 1) * (yy < cy + 0.15 * r))
    cloud = smoothstep(0.2, 0.8, blur(cloud, max(1.0, w / 120)))[..., None]
    white = np.array(horizon, np.float32) * 0.25 + 0.75
    return sky * (1 - cloud * 0.6) + white * cloud * 0.6


def painted_background(lit, albedo, mood="day", seed=7):
    """A webtoon background: each surface in its own flat colour, lit parts warm and clean, one cool shadow
    tone where the light does not reach (a second, darker step in corners), the render's light fall-off kept
    underneath, graded to the scene's mood (light and shadow tint, a vignette into shadow), a painted sky
    where the render's sky is washed out, and a soft bloom around lamps and windows."""
    m = MOODS.get(mood, MOODS["day"])
    k = _scale(lit.shape[:2])
    h, w = lit.shape[:2]
    s = shade(lit, albedo, None, 1.2 * k)
    base = np.clip(albedo * 1.02, 0, 1)
    lit_part = smoothstep(0.34, 0.46, s)[..., None]
    shadow = base * np.array(m["shadow"], np.float32)
    light = np.clip(base * np.array(m["light"], np.float32) * 1.06, 0, 1)
    cel = shadow + (light - shadow) * lit_part
    deep = smoothstep(0.16, 0.06, s)[..., None]                    # contact and corner shadow: one darker step
    cel = cel * (1 - 0.35 * deep)
    soft = np.clip(s, 0.0, 1.5)[..., None]                        # keep the painted fall-off of the light
    out = cel * (0.80 + 0.20 * soft)
    out = out * 0.85 + lit * 0.15
    out = np.clip((out - 0.5) * 1.12 + 0.5, 0, 1)                  # a little more contrast: crisp, not grey
    sky = smoothstep(0.03, 0.0, luminance(albedo))[..., None]    # sky and lamps have no surface colour
    emit = lit
    out = out * (1 - sky) + emit * sky
    if m["sky"] is not None:  # the open sky (pure white in the colour pass, above the ground) is painted in
        open_sky = blur(((albedo.min(axis=-1) > 0.985) & (luminance(lit) > 0.45)).astype(np.float32), 1.0 * k)
        top_rows = smoothstep(0.95, 0.55, np.linspace(0, 1, h, dtype=np.float32))[:, None]
        open_sky = (open_sky * top_rows)[..., None]
        out = out * (1 - open_sky) + painted_sky(h, w, *m["sky"], seed=seed) * open_sky
        sky = np.maximum(sky, open_sky)
    glow = blur(np.maximum(luminance(lit) - 0.72, 0)[..., None] * lit * (1 - sky * 0.7), 22.0 * k) * 1.1
    out = out + glow * np.array(m["light"], np.float32)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    r = np.hypot((xx - w / 2) / (w / 2), (yy - h * 0.45) / (h / 2))
    vig = (smoothstep(0.55, 1.35, r) * m["vignette"])[..., None]
    out = out * (1 - vig) + out * np.array(m["shadow"], np.float32) * 0.6 * vig
    return np.clip(out, 0, 1).astype(np.float32)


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


CEL_TONES = ((0.50, 0.29, 0.25), (0.78, 0.55, 0.45), (0.95, 0.80, 0.69))  # shadow, mid, light: skin, as a manhwa colourist flats it
CEL_EDGES = (0.42, 0.80)  # where a figure's light splits, as shares of its own brightness range


def cel_figure(rgb, alpha, tones=CEL_TONES, edges=CEL_EDGES, soft=0.015):
    """A figure's soft render turned into hard cel bands (shadow / mid / light), the way a manhwa
    colourist flats and shades a body. Brightness is measured against the figure's own range,
    so a dim or bright shot still gets all three bands; the split is antialiased over `soft`."""
    lum = blur(luminance(rgb), 1.2)
    inside = alpha > 0.5
    if not inside.any():
        return rgb
    lo, hi = np.percentile(lum[inside], 2), np.percentile(lum[inside], 98)
    t = np.clip((lum - lo) / max(hi - lo, 1e-4), 0.0, 1.0)
    dark, mid, light = (np.array(c, dtype=np.float32) for c in tones)
    a = smoothstep(edges[0] - soft, edges[0] + soft, t)[..., None]
    b = smoothstep(edges[1] - soft, edges[1] + soft, t)[..., None]
    out = dark * (1 - a) + mid * a
    return (out * (1 - b) + light * b).astype(np.float32)
