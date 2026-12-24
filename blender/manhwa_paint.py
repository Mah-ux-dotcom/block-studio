"""Paints a comic background the way webtoon backgrounds are coloured (numpy only, no Blender).

Built up like an artist's layers, never from a realistic render:
  flat local colour -> one crisp, violet-tinted shadow tone -> soft bounce light and corner shading
  -> pale haze with distance -> painted sky with clouds -> sunlight glow.
All colours are sRGB 0..1. Inputs are H x W (or H x W x 3) float arrays from scene_builder.paint_passes.
"""
from __future__ import annotations

import numpy as np

from npr_logic import blur, luminance, smoothstep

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


def painted_sky(h, w, mood, seed=5):
    m = MOODS[mood]
    y = np.linspace(0, 1, h, dtype=np.float32)[:, None, None]
    top, low = (np.array(c, dtype=np.float32) for c in m["sky"])
    sky = np.broadcast_to(_lerp(top, low, smoothstep(0.0, 0.42, y)), (h, w, 3)).copy()
    puff = fbm(h, w, h * 0.13, seed, 5, 1.7)
    body = smoothstep(0.53, 0.57, puff)[..., None]          # crisp painted edge
    inner = smoothstep(0.58, 0.68, np.roll(puff, int(h * 0.015), 0))[..., None]
    lit, shaded = (np.array(c, dtype=np.float32) for c in m["cloud"])
    return _lerp(sky, _lerp(shaded, lit, inner), body * 0.92)


def paint(albedo, sun, ao, near, solid, glow=None, lamp=None, figures=None, mood="day", seed=5):
    """albedo: flat local colours. sun: 0..1 crisp direct light. ao: 1 open .. 0 tucked-in corner.
    near: 1 at the camera .. 0 far away. solid: 0 where the sky shows. glow: self-lit surfaces.
    lamp: H x W x 3 light from the location's own lamps. figures: the drawn characters' shadows."""
    m = MOODS.get(mood, MOODS["day"])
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
    # corners: a second, soft violet tone
    tuck = np.clip(1 - ao, 0, 1)[..., None]
    out = out * (1 - tuck * np.array([0.56, 0.58, 0.40], dtype=np.float32))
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
    out = _lerp(painted_sky(h, w, mood, seed), out, solid[..., None])
    # bloom: bright sky and lamps breathe over the edges next to them
    bright = np.maximum(luminance(out) - 0.87, 0)[..., None] * out * 1.6
    if glow is not None:
        bright = bright + glow[..., None] * col("glow") * 0.55
    if m["lamp"] < 1:
        bright = bright + (1 - solid[..., None]) * col("glow") * 0.12
    out = 1 - (1 - np.clip(out, 0, 1)) * (1 - np.clip(blur(bright, 22 * k), 0, 1))
    # a gentle painter's contrast curve, and richer colour in the mid tones
    out = _lerp(out, smoothstep(0.0, 1.0, out), 0.35)
    grey = luminance(out)[..., None]
    return np.clip(grey + (out - grey) * 1.12, 0, 1).astype(np.float32)


def ink_colour(art, solid, near):
    """Colour for the background lines: a deep, violet version of the paint under them, paler far away."""
    soft = blur(art, max(1.0, max(art.shape[:2]) / 1280.0 * 3))
    ink = soft * np.array([0.30, 0.27, 0.36], dtype=np.float32) + np.array([0.02, 0.01, 0.05], dtype=np.float32)
    return _lerp(ink, soft * 0.72, ((1 - near) ** 1.3 * 0.7 * solid)[..., None]).astype(np.float32)
