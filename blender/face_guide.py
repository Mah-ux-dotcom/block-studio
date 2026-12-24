"""Puts the artist's own front-view face drawing on a mannequin's head (numpy only, no Blender).

The drawing is not redrawn or changed: every line keeps its shape and weight and is only bent round the
head, turned and foreshortened with it.
  read()     ink coverage from a scan or export (dark lines on white, or on transparent)
  measure()  where the face is in the picture: centre line, chin and top of the hair
  shell()    a grid of points on the head for the picture to sit on
  warp()     the picture as this camera sees it
"""
from __future__ import annotations

import numpy as np

from npr_logic import blur, luminance, smoothstep

GRID = 56
UP = 4  # enlarge the drawing before bending it, so its lines stay crisp in a close-up


def read(rgba):
    return np.clip((1 - luminance(rgba[..., :3])) * rgba[..., 3], 0, 1).astype(np.float32)


def measure(ink):
    """{"cx", "top", "chin"} in pixels."""
    rows, cols = np.where(ink.max(axis=1) > 0.4)[0], np.where(ink.max(axis=0) > 0.4)[0]
    if len(rows) < 20 or len(cols) < 20:
        raise ValueError("the face drawing has no dark lines on a light background")
    y0, y1, x0, x1 = rows[0], rows[-1] + 1, cols[0], cols[-1] + 1
    if (y1 - y0) > 2.6 * (x1 - x0):
        raise ValueError("the drawing is much taller than a head: use a picture of the head alone")
    # the face is the most mirror-like about its own centre line
    step = max(1, (x1 - x0) // 200)
    small = blur(ink[y0:y1, x0:x1], 2.0 * step)[::step, ::step]
    w = small.shape[1]
    best, cx = -1.0, w / 2
    for c in np.arange(w * 0.35, w * 0.65, 0.5):
        reach = int(min(c, w - 1 - c))
        d = np.arange(1, reach)
        left, right = small[:, np.round(c - d).astype(int)], small[:, np.round(c + d).astype(int)]
        s = float((left * right).sum() / np.sqrt((left ** 2).sum() * (right ** 2).sum() + 1e-9)) * (reach / (w / 2)) ** 0.5
        if s > best:
            best, cx = s, c
    cx = x0 + cx * step
    band = max(3, int((x1 - x0) * 0.05))  # the chin crosses the centre line; the neck and collar mostly do not
    middle = np.where(ink[y0:y1, int(cx) - band:int(cx) + band].max(axis=1) > 0.4)[0]
    return {"cx": float(cx), "top": float(y0), "chin": float(y0 + middle[-1])}


def prepare(ink, at):
    """Crop to the head and enlarge. -> (lines, filled head shape, origin x, origin y) in enlarged pixels."""
    tall = at["chin"] - at["top"]
    y0, y1 = max(0, int(at["top"] - tall * 0.05)), min(ink.shape[0], int(at["chin"] + tall * 0.06))
    x0, x1 = max(0, int(at["cx"] - tall * 0.75)), min(ink.shape[1], int(at["cx"] + tall * 0.75))
    part = ink[y0:y1, x0:x1]
    h, w = part.shape
    fill = np.zeros_like(part)
    left, right = np.full(h, np.nan), np.full(h, np.nan)
    for r in range(h):
        on = np.where(part[r] > 0.4)[0]
        if len(on) > 1:
            left[r], right[r] = on[0], on[-1]
    good = np.where(~np.isnan(left))[0]
    left, right = np.interp(np.arange(h), good, left[good]), np.interp(np.arange(h), good, right[good])
    reach = max(2, int(tall * 0.07))  # bridge the gaps between hair, temple and ear

    def slide(a, pick):
        return np.array([pick(a[max(0, r - reach):r + reach + 1]) for r in range(h)])

    left, right = slide(slide(left, np.min), np.max), slide(slide(right, np.max), np.min)
    for r in range(good[0], good[-1] + 1):
        fill[r, int(left[r]):int(right[r]) + 1] = 1
    fill = smoothstep(0.4, 0.6, blur(fill, max(1.0, tall * 0.008)))
    gy, gx = (np.arange(h * UP) + 0.5) / UP - 0.5, (np.arange(w * UP) + 0.5) / UP - 0.5

    def bigger(a):
        yi, xi = np.clip(np.floor(gy).astype(int), 0, h - 2), np.clip(np.floor(gx).astype(int), 0, w - 2)
        fy, fx = np.clip(gy - yi, 0, 1)[:, None], np.clip(gx - xi, 0, 1)[None]
        top = a[np.ix_(yi, xi)] * (1 - fx) + a[np.ix_(yi, xi + 1)] * fx
        low = a[np.ix_(yi + 1, xi)] * (1 - fx) + a[np.ix_(yi + 1, xi + 1)] * fx
        return (top * (1 - fy) + low * fy).astype(np.float32)

    lines = smoothstep(0.2, 0.72, blur(bigger(part), UP * 0.45))
    return lines.astype(np.float32), bigger(fill), x0, y0


def shell(lines, at, x0, y0, half, turn=0.0):
    """Grid of (toward the picture's right, forward, up) points on the head, in metres from its centre.
    half: the head's half width, depth and height. turn: degrees the head is turned from the camera; the
    relief gets shallower as it turns, so the far jaw line stays in sight as an artist would draw it."""
    h, w = lines.shape
    per_metre = (at["chin"] - at["top"]) / (half[2] * 2.1)  # the hair stands a little above the skull
    u, v = np.linspace(0, w - 1, GRID), np.linspace(0, h - 1, GRID)
    x = (u / UP + x0 - at["cx"]) / per_metre
    z = (at["chin"] - (v / UP + y0)) / per_metre - half[2]
    X, Z = np.meshgrid(x, z)
    r = np.sqrt((X / (half[0] * 1.05)) ** 2 + (Z / (half[2] * 1.15)) ** 2)
    front = half[1] * 0.7 * np.maximum(1 - r ** 2, 0)
    back = -half[1] * 0.7 * np.maximum(r - 1, 0) * 1.6  # ears and hair wrap round the sides
    steepest = 1.4 * half[1] / (half[0] * 1.05)
    relief = min(1.0, 0.85 / (np.tan(np.radians(max(turn, 1.0))) * steepest))
    return np.dstack([X, (front + back) * relief, Z])


def warp(lines, fill, screen, depth, H, W):
    """screen: GRID x GRID x 2 pixel positions of the shell; depth: distance from the camera.
    -> (line coverage, head shape) H x W. Parts turned away from the camera are left out."""
    out, shape = np.zeros((H, W), dtype=np.float32), np.zeros((H, W), dtype=np.float32)
    zbuf = np.full((H, W), np.inf, dtype=np.float32)
    th, tw = lines.shape
    n = screen.shape[0]
    us, vs = np.linspace(0, tw - 1, n), np.linspace(0, th - 1, n)
    for r in range(n - 1):
        for c in range(n - 1):
            for tri in (((r, c), (r, c + 1), (r + 1, c)), ((r + 1, c + 1), (r + 1, c), (r, c + 1))):
                p = np.array([screen[t] for t in tri])
                area = (p[1, 0] - p[0, 0]) * (p[2, 1] - p[0, 1]) - (p[2, 0] - p[0, 0]) * (p[1, 1] - p[0, 1])
                if area <= 1e-6:
                    continue
                ax, ay = np.maximum(np.floor(p.min(axis=0)).astype(int), 0)
                bx, by = min(int(np.ceil(p[:, 0].max())) + 1, W), min(int(np.ceil(p[:, 1].max())) + 1, H)
                if ax >= bx or ay >= by:
                    continue
                yy, xx = np.mgrid[ay:by, ax:bx]
                b1 = ((xx - p[0, 0]) * (p[2, 1] - p[0, 1]) - (p[2, 0] - p[0, 0]) * (yy - p[0, 1])) / area
                b2 = ((p[1, 0] - p[0, 0]) * (yy - p[0, 1]) - (xx - p[0, 0]) * (p[1, 1] - p[0, 1])) / area
                b0 = 1 - b1 - b2
                z = b0 * depth[tri[0]] + b1 * depth[tri[1]] + b2 * depth[tri[2]]
                inside = (b0 >= -1e-4) & (b1 >= -1e-4) & (b2 >= -1e-4) & (z <= zbuf[ay:by, ax:bx] + 1e-5)
                if not inside.any():
                    continue
                u = b0 * us[tri[0][1]] + b1 * us[tri[1][1]] + b2 * us[tri[2][1]]
                v = b0 * vs[tri[0][0]] + b1 * vs[tri[1][0]] + b2 * vs[tri[2][0]]
                u0, v0 = np.clip(u.astype(int), 0, tw - 2), np.clip(v.astype(int), 0, th - 2)
                fu, fv = np.clip(u - u0, 0, 1), np.clip(v - v0, 0, 1)
                for tex, dst in ((lines, out), (fill, shape)):
                    s = (tex[v0, u0] * (1 - fu) + tex[v0, u0 + 1] * fu) * (1 - fv) + (tex[v0 + 1, u0] * (1 - fu) + tex[v0 + 1, u0 + 1] * fu) * fv
                    dst[ay:by, ax:bx][inside] = s[inside]
                zbuf[ay:by, ax:bx][inside] = z[inside]
    return out, shape


def shrink(tex, times):
    """Average down by a whole number, so small heads do not get broken lines."""
    if times < 2:
        return tex
    h, w = (tex.shape[0] // times) * times, (tex.shape[1] // times) * times
    return tex[:h, :w].reshape(h // times, times, w // times, times).mean(axis=(1, 3))


def features(ink, at):
    """Reads the proportions of a front-view head sketch. Heights are measured up from the chin and widths out
    from the centre line, both as shares of the distance eye line -> chin.  A feature that cannot be found
    keeps the usual adult proportion and is listed in "guessed"."""
    tall = at["chin"] - at["top"]
    h, w = ink.shape
    dx = np.abs(np.arange(w) - at["cx"]) / tall
    down = (np.arange(h) - at["top"]) / tall
    out, guessed = {}, []

    def band(y0, y1, x0, x1):
        part = ink * ((down >= y0) & (down < y1))[:, None] * ((dx >= x0) & (dx < x1))[None]
        return part if part.sum() > 0.00002 * tall * tall else None

    def centre(part, axis):
        line = part.sum(axis=1 if axis == 0 else 0)
        return float((line * (down if axis == 0 else dx)).sum() / line.sum())

    def edge(part, share):
        line = np.cumsum(part.sum(axis=0)[np.argsort(dx)])
        return float(np.sort(dx)[np.searchsorted(line, line[-1] * share)])

    eye = band(0.40, 0.52, 0.06, 0.25)
    out["eye_z"], out["eye_x"] = (centre(eye, 0), centre(eye, 1)) if eye is not None else (0.45, 0.15)
    out["eye_half"] = (edge(eye, 0.98) - edge(eye, 0.02)) / 2 if eye is not None else 0.065
    brow = band(0.32, out["eye_z"] - 0.055, 0.05, 0.27)
    out["brow_z"] = centre(brow, 0) if brow is not None else out["eye_z"] - 0.09
    nose = band(0.57, 0.67, 0.0, 0.08)
    out["nose_z"], out["nose_half"] = (centre(nose, 0), edge(nose, 0.97)) if nose is not None else (0.63, 0.055)
    mouth = band(0.68, 0.83, 0.0, 0.13)
    out["mouth_z"], out["mouth_half"] = (centre(mouth, 0), edge(mouth, 0.985)) if mouth is not None else (0.735, 0.1)
    for name, part in (("eyes", eye), ("brows", brow), ("nose", nose), ("mouth", mouth)):
        if part is None:
            guessed.append(name)
    # jaw: the first line met going out from the centre, below the mouth and beside it
    jaw = []
    for y, start in ((out["mouth_z"] - 0.06, 0.17), (out["mouth_z"], 0.16), (out["mouth_z"] + 0.09, 0.06), (0.93, 0.03), (0.97, 0.02)):
        part = band(y - 0.008, y + 0.008, start, 0.36)
        if part is not None:
            cols = np.where(part.max(axis=0) > 0.4)[0]
            left, right = dx[cols[cols < at["cx"]]], dx[cols[cols > at["cx"]]]
            if len(left) and len(right):
                jaw.append((y, float((left.min() + right.min()) / 2)))
    unit = 1 - out["eye_z"]
    up = lambda y: (1 - y) / unit  # noqa: E731
    res = {k: up(out[k]) for k in ("eye_z", "brow_z", "nose_z", "mouth_z")}
    res.update({k: out[k] / unit for k in ("eye_x", "eye_half", "nose_half", "mouth_half")})
    res["jaw"] = [(up(y), x / unit) for y, x in jaw]
    if len(jaw) < 3:
        guessed.append("jaw")
    res["guessed"] = guessed
    return res
