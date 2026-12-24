"""Paints a comic background the way webtoon backgrounds are coloured (numpy only, no Blender).

Built up like an artist's layers, never from a realistic render:
  flat local colour -> one crisp, violet-tinted shadow tone -> soft bounce light and corner shading
  -> pale haze with distance -> painted sky with clouds -> sunlight glow.
All colours are sRGB 0..1. Inputs are H x W (or H x W x 3) float arrays from scene_builder.paint_passes.
"""
from __future__ import annotations

import numpy as np

from npr_logic import blur, focus_lines, luminance, smoothstep

# lit / shade: multiply the local colour. haze, sky (top, horizon), cloud (lit, shaded): painted colours.
MOODS = {
    "day": {"lit": (1.30, 1.21, 1.05), "shade": (0.70, 0.71, 0.93), "haze": (0.83, 0.90, 0.99), "far": 0.72,
            "sky": ((0.36, 0.62, 0.93), (0.84, 0.94, 1.0)), "cloud": ((1.0, 1.0, 1.0), (0.80, 0.88, 0.98)),
            "glow": (1.0, 0.95, 0.82), "lamp": 0.0},
    "dusk": {"lit": (1.18, 0.93, 0.74), "shade": (0.60, 0.48, 0.70), "haze": (0.98, 0.74, 0.62), "far": 0.55,
             "sky": ((0.45, 0.42, 0.74), (1.0, 0.75, 0.52)), "cloud": ((1.0, 0.80, 0.66), (0.76, 0.55, 0.72)),
             "glow": (1.0, 0.72, 0.42), "lamp": 0.6},
    "night": {"lit": (0.50, 0.60, 0.92), "shade": (0.30, 0.34, 0.60), "haze": (0.20, 0.25, 0.47), "far": 0.5,
              "sky": ((0.05, 0.08, 0.22), (0.19, 0.25, 0.48)), "cloud": ((0.24, 0.30, 0.52), (0.15, 0.19, 0.39)),
              "glow": (1.0, 0.80, 0.50), "lamp": 1.0},
}


def fbm(h, w, cell, seed, octaves=4, stretch=1.0):
    """Smooth random field 0..1 with features about `cell` pixels wide (times stretch across)."""
    rng = np.random.default_rng(seed)
    out, amp, total = np.zeros((h, w), dtype=np.float32), 1.0, 0.0
    for _ in range(octaves):
        cx, cy = max(cell * stretch, 2.0), max(cell, 2.0)
        gh, gw = int(h / cy) + 3, int(w / cx) + 3
        g = rng.random((gh, gw)).astype(np.float32)
        y, x = np.arange(h) / cy, np.arange(w) / cx
        y0, x0 = y.astype(int), x.astype(int)
        fy, fx = (y - y0)[:, None], (x - x0)[None]
        fy, fx = fy * fy * (3 - 2 * fy), fx * fx * (3 - 2 * fx)
        a, b = g[np.ix_(y0, x0)], g[np.ix_(y0, x0 + 1)]
        c, d = g[np.ix_(y0 + 1, x0)], g[np.ix_(y0 + 1, x0 + 1)]
        out += amp * ((a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy).astype(np.float32)
        total, amp, cell = total + amp, amp * 0.5, cell * 0.5
    return out / total


def _lerp(a, b, t):
    return a + (b - a) * t


def painted_sky(h, w, mood, seed=5, look=None):
    m = MOODS[mood]
    y = np.linspace(0, 1, h, dtype=np.float32)[:, None, None]
    top, low = (np.array(c, dtype=np.float32) for c in m["sky"])
    sky = np.broadcast_to(_lerp(top, low, smoothstep(0.0, 0.42, y)), (h, w, 3)).copy()
    puff = fbm(h, w, h * 0.13, seed, 5, 1.7)
    body = smoothstep(0.53, 0.57, puff)[..., None]          # crisp painted edge
    inner = smoothstep(0.58, 0.68, np.roll(puff, int(h * 0.015), 0))[..., None]
    lit, shaded = (np.array(c, dtype=np.float32) for c in m["cloud"])
    out = _lerp(sky, _lerp(shaded, lit, inner), body * 0.92)
    mult = np.array(LOOKS[genre_of(look)]["sky"], dtype=np.float32)
    return (out * (1 + (mult - 1) * (0.65 + 0.5 * heat(look)))).astype(np.float32) if look else out


def pooled(out, water, mirror_sky, m, mood, seed, look=None):
    """Rain water lying in a hole. `out` already holds the painted mirror image of the walls (upside down, in
    the right place); this adds the reflected sky, the murky bottom showing through near the viewer, a slight
    ripple, a dark wet shore and the damp stone round it."""
    h, w = out.shape[:2]
    k = max(h, w) / 1280.0
    wet = np.clip(water, 0, 1)
    solid = np.clip(blur(wet, 0.8 * k) * 2 - 1, 0, 1)
    yy, xx = np.mgrid[0:h, 0:w]
    n = fbm(h, w, 5 * k, seed + 9, 2, 7.0) - 0.5
    tx = np.clip(xx + n * 9 * k, 0, w - 1).astype(int)
    ok = wet[yy, tx] > 0.9
    pull = np.array(LOOKS[genre_of(look)]["sky"], dtype=np.float32) if look else 1.0
    sky = (np.array(m["sky"][0], dtype=np.float32) * 0.45 + np.array(m["sky"][1], dtype=np.float32) * 0.55) * pull
    seen = np.where(ok[..., None], out[yy, tx], out)
    up = np.where(ok, mirror_sky[yy, tx], mirror_sky)[..., None]
    # dark painted walls still carry a sheen of daylight on wet surfaces
    seen = _lerp(seen * 1.15, sky * 1.15, np.maximum(np.clip(up, 0, 1), 0.42 * smoothstep(-0.2, 0.25, n)[..., None]))
    rows = np.where(wet.max(axis=1) > 0.5)[0]
    low = np.zeros((h, 1, 1), dtype=np.float32)
    if len(rows):  # looking down more steeply at the near side: less mirror, more muddy bottom
        low = np.clip((np.arange(h, dtype=np.float32) - rows[0]) / max(rows[-1] - rows[0], h * 0.05), 0, 1)[:, None, None]
    mud = np.array([0.20, 0.175, 0.15], dtype=np.float32) * np.array(m["shade"], dtype=np.float32) * 1.3
    seen = _lerp(seen * 0.92, mud, 0.08 + 0.30 * low)
    deep = blur(wet, 5 * k)
    seen = seen * (0.55 + 0.45 * smoothstep(0.55, 0.95, deep))[..., None]      # shore: the bank's own dark reflection
    glint = smoothstep(0.17, 0.27, blur(fbm(h, w, 4.0 * k, seed + 12, 2, 9.0), 0.8 * k) - 0.5) * smoothstep(0.72, 0.9, deep)
    seen = _lerp(seen, np.minimum(sky * 1.4, 1), 0.7 * glint[..., None])
    damp = np.clip(blur(wet, 11 * k) * 1.5, 0, 1) * (1 - wet)
    out = out * (1 - 0.45 * damp[..., None])
    return _lerp(out, seen, np.maximum(solid, wet * 0.5)[..., None]).astype(np.float32)


def paint(albedo, sun, ao, near, solid, glow=None, lamp=None, figures=None, mood="day", seed=5, look=None, water=None, mirror_sky=None):
    """albedo: flat local colours. sun: 0..1 crisp direct light. ao: 1 open .. 0 tucked-in corner.
    near: 1 at the camera .. 0 far away. solid: 0 where the sky shows. glow: self-lit surfaces.
    lamp: H x W x 3 light from the location's own lamps. figures: the drawn characters' shadows.
    water: standing water; there albedo and sun hold what it mirrors, mirror_sky where that is sky. look: {genre, emotion, tension}."""
    m = dict(MOODS.get(mood, MOODS["day"]))
    if look:
        m["lit"], m["shade"] = tinted("lit", m, look), tinted("shade", m, look)
        m["far"] = min(m["far"] * LOOKS[genre_of(look)]["haze"], 0.85)
    h, w = albedo.shape[:2]
    k = max(h, w) / 1280.0
    col = lambda name: np.array(m[name], dtype=np.float32)  # noqa: E731
    # local colour: lifted out of black, texture softened, a little brushy variation
    base = np.clip(albedo, 0, 1) ** 0.78
    wash = fbm(h, w, 150 * k, seed, 3, 1.6)[..., None] - 0.5
    grey = luminance(base)[..., None]
    base = np.clip(grey + (base - grey) * 0.92 + wash * np.array([0.10, 0.07, 0.04], dtype=np.float32), 0.03, 1)
    # light: one hard edge, wobbling slightly like a brush edge
    light = sun if figures is None else sun * (1 - figures)
    n1, n2 = fbm(h, w, 26 * k, seed + 1, 2) - 0.5, fbm(h, w, 26 * k, seed + 2, 2) - 0.5
    yy, xx = np.mgrid[0:h, 0:w]
    light = blur(light, 1.2 * k)
    light = light[np.clip(yy + n1 * 7 * k, 0, h - 1).astype(int), np.clip(xx + n2 * 7 * k, 0, w - 1).astype(int)]
    light = blur(smoothstep(0.3, 0.7, blur(light, 1.0 * k)), 0.8 * k)[..., None]
    shade = col("shade") * base
    bounce = blur(light[..., 0], 70 * k)[..., None]          # sunlit surfaces warm the shade near them
    shade = shade * (1 + bounce * np.array([0.50, 0.36, 0.18], dtype=np.float32))
    y = np.linspace(0, 1, h, dtype=np.float32)[:, None, None]
    shade = shade * _lerp(1.08, 0.92, y)
    if figures is not None:                                   # contact shadow, also inside the shade
        shade = shade * (1 - 0.22 * figures[..., None])
    lit = base * col("lit")
    lit = np.where(lit > 0.7, 0.7 + 0.24 * (1 - np.exp(-(lit - 0.7) / 0.24)), lit)  # pale walls keep some paint in the light
    out = _lerp(shade, lit, light)
    if water is not None:
        ao = 1 - (1 - ao) * (1 - np.clip(water, 0, 1))
    # corners: a second, soft violet tone
    tuck = np.clip(1 - ao, 0, 1)[..., None]
    out = out * (1 - tuck * np.array([0.56, 0.58, 0.40], dtype=np.float32))
    if water is not None:
        out = pooled(out, water, mirror_sky if mirror_sky is not None else np.zeros((h, w), dtype=np.float32), m, mood, seed, look)
    if lamp is not None and m["lamp"]:
        lamp = blur(lamp, 3.0 * k)
        level = luminance(lamp)[..., None]
        level = level / max(float(np.percentile(level, 99)), 1e-3)
        hue = lamp / np.maximum(lamp.max(axis=2, keepdims=True), 1e-3)
        pool = 0.25 * smoothstep(0.15, 0.20, level) + 0.4 * smoothstep(0.34, 0.42, level) + 0.35 * smoothstep(0.2, 0.9, level)
        out = out + np.clip(base * 1.05 * hue - out * 0.5, 0, 1) * np.clip(pool, 0, 1) * m["lamp"] * 0.8
    far = ((1 - near) ** 1.25 * m["far"])[..., None]
    out = _lerp(out, col("haze"), far)
    if glow is not None:
        out = _lerp(out, np.clip(albedo * 0.55 + 0.5, 0, 1), np.clip(glow, 0, 1)[..., None])
    out = _lerp(painted_sky(h, w, mood, seed, look), out, solid[..., None])
    # bloom: bright sky and lamps breathe over the edges next to them
    bright = np.maximum(luminance(out) - 0.87, 0)[..., None] * out * 1.6
    if glow is not None:
        bright = bright + glow[..., None] * col("glow") * 0.55
    if m["lamp"] < 1:
        bright = bright + (1 - solid[..., None]) * col("glow") * 0.12
    out = 1 - (1 - np.clip(out, 0, 1)) * (1 - np.clip(blur(bright, 22 * k), 0, 1))
    return np.clip(out, 0, 1).astype(np.float32)


# What each genre looks like. lit / shade / sky multiply the mood's colours; contrast, vignette and saturation
# grade the result; mean, spread, black and busy are what art_check holds the finished panel to.
LOOKS = {
    "action": {"lit": (1.06, 0.98, 0.88), "shade": (0.58, 0.60, 0.74), "sky": (0.46, 0.50, 0.62), "haze": 0.55, "contrast": 0.66,
               "vignette": 0.55, "saturation": 1.06, "mean": 0.27, "spread": 0.50, "black": 0.24, "busy": 0.050},
    "horror": {"lit": (0.74, 0.84, 0.78), "shade": (0.44, 0.54, 0.54), "sky": (0.48, 0.58, 0.56), "haze": 0.9, "contrast": 0.55,
               "vignette": 0.8, "saturation": 0.6, "mean": 0.20, "spread": 0.38, "black": 0.34, "busy": 0.040},
    "mystery": {"lit": (0.90, 0.92, 1.0), "shade": (0.54, 0.58, 0.74), "sky": (0.62, 0.68, 0.80), "haze": 1.1, "contrast": 0.5,
                "vignette": 0.6, "saturation": 0.74, "mean": 0.28, "spread": 0.45, "black": 0.26, "busy": 0.045},
    "romance": {"lit": (1.05, 1.0, 1.0), "shade": (1.12, 0.98, 1.04), "sky": (1.04, 0.95, 1.0), "haze": 1.3, "contrast": 0.1,
                "vignette": 0.0, "saturation": 0.92, "mean": 0.64, "spread": 0.35, "black": 0.03, "busy": 0.035},
    "comedy": {"lit": (1.06, 1.04, 1.0), "shade": (1.08, 1.04, 1.0), "sky": (1.0, 1.0, 1.0), "haze": 0.9, "contrast": 0.3,
               "vignette": 0.0, "saturation": 1.22, "mean": 0.60, "spread": 0.45, "black": 0.05, "busy": 0.045},
    "slice_of_life": {"lit": (1.0, 1.0, 1.0), "shade": (1.0, 1.0, 1.0), "sky": (1.0, 1.0, 1.0), "haze": 1.0, "contrast": 0.3,
                      "vignette": 0.05, "saturation": 1.04, "mean": 0.54, "spread": 0.45, "black": 0.06, "busy": 0.045},
    "fantasy": {"lit": (1.06, 1.02, 1.04), "shade": (0.84, 0.80, 1.10), "sky": (0.92, 0.86, 1.08), "haze": 1.25, "contrast": 0.42,
                "vignette": 0.3, "saturation": 1.22, "mean": 0.44, "spread": 0.5, "black": 0.12, "busy": 0.045},
    "drama": {"lit": (1.0, 0.98, 0.96), "shade": (0.84, 0.84, 0.92), "sky": (0.88, 0.90, 0.95), "haze": 1.0, "contrast": 0.42,
              "vignette": 0.3, "saturation": 0.96, "mean": 0.42, "spread": 0.5, "black": 0.12, "busy": 0.045},
}
TIME_LEVEL = {"day": 1.0, "dusk": 0.88, "night": 0.66}


def genre_of(look):
    g = (look or {}).get("genre")
    return g if g in LOOKS else "drama"


def heat(look):
    return float(np.clip((look or {}).get("tension", 0.5) or 0, 0, 1))


def goals(look, mood):
    """What the finished panel should measure: tense moments go darker and harder, quiet ones ease off."""
    g, t = LOOKS[genre_of(look)], heat(look)
    dark = g["vignette"] >= 0.3
    return {"name": genre_of(look).replace("_", " ") + (" at " + mood if mood != "day" else ""),
            "mean": g["mean"] * TIME_LEVEL.get(mood, 1.0) * ((1.14 - 0.34 * t) if dark else 1.0),
            "spread": g["spread"] * (0.75 if mood == "night" else 1.0), "black": g["black"] * (1.6 if mood == "night" else 1.0),
            "busy": g["busy"]}


def tinted(name, m, look):
    """A mood colour, pulled toward the genre; the pull grows with the tension."""
    mult = np.array(LOOKS[genre_of(look)][name], dtype=np.float32)
    return np.array(m[name], dtype=np.float32) * (1 + (mult - 1) * (0.65 + 0.5 * heat(look)))


def grade(art, look, mood="day", focus=(0.5, 0.45), gamma=1.0, contrast=0.0):
    """The last pass over the painted picture: value, contrast, colour strength, and light gathered round `focus`."""
    g, t = LOOKS[genre_of(look)], heat(look)
    h, w = art.shape[:2]
    lum = np.maximum(luminance(art), 1e-4)[..., None]
    level = lum ** gamma * (1 - 0.45 * max(0.0, 1 - 1 / gamma))  # darkening also brings down pure white
    amount = float(np.clip(g["contrast"] * (0.7 + 0.5 * t) + contrast, 0, 0.95))
    pivot = goals(look, mood)["mean"]
    bent = np.where(level < pivot, pivot * (np.clip(level / pivot, 0, 1) ** 1.7), 1 - (1 - pivot) * (np.clip((1 - level) / (1 - pivot), 0, 1) ** 1.5))
    level = _lerp(level, bent, amount)
    if g["vignette"]:
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        d = np.hypot((xx / w - focus[0]) / 0.75, (yy / h - focus[1]) / 0.85)
        level = level * (1 - g["vignette"] * (0.6 + 0.6 * t) * smoothstep(0.35, 1.05, d))[..., None]
    out = art * (level / lum)
    grey = luminance(out)[..., None]
    out = grey + (out - grey) * g["saturation"]
    over = np.maximum(out - 1, 0).sum(axis=2, keepdims=True) / 3  # a colour that is too strong fades to white, not to neon
    return np.clip(out + over, 0, 1).astype(np.float32)


IMPACT = ("threat", "anger", "shock", "reveal", "defiance")


def impact_lines(look, kind):
    """Speed lines belong to the hottest close-ups of physical genres only."""
    return kind == "close" and heat(look) >= 0.86 and genre_of(look) in ("action", "fantasy", "horror") and (look or {}).get("emotion") in IMPACT


def add_impact(art, focus, seed=7):
    """Streaks rushing at the face: dark wedges with a few bright ones between them."""
    h, w = art.shape[:2]
    cx, cy = focus[0] * w, focus[1] * h
    k = max(h, w) / 1280
    dark = blur(focus_lines(h, w, cx, cy, seed, 120, 0.42).astype(np.float32), 0.8 * k)[..., None]
    light = blur(focus_lines(h, w, cx, cy, seed + 1, 40, 0.55).astype(np.float32), 0.8 * k)[..., None] * (1 - dark)
    out = art * (1 - 0.62 * dark)
    return np.clip(out + (1 - out) * light * 0.3, 0, 1).astype(np.float32)


def ink_colour(art, solid, near):
    """Colour for the background lines: a deep, violet version of the paint under them, paler far away."""
    soft = blur(art, max(1.0, max(art.shape[:2]) / 1280.0 * 3))
    ink = soft * np.array([0.30, 0.27, 0.36], dtype=np.float32) + np.array([0.02, 0.01, 0.05], dtype=np.float32)
    return _lerp(ink, soft * 0.72, ((1 - near) ** 1.3 * 0.7 * solid)[..., None]).astype(np.float32)
