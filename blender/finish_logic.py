"""Comic finishing of a redrawn panel (numpy only, tested): clean ink and cel colour as separate layers.

The AI redraw is one flat picture. Artists colour in layers: flats (one colour per area), a shadow
layer (Multiply), highlights (Screen) and the line art on top. This splits a panel that way:
  ink(rgb)          crisp lines from the drawing (difference of Gaussians, thresholded, specks removed),
                    plus Blender's character contour so the outer line weight stays even
  cel(rgb, ink)     flats from a small palette (k-means), a hard shadow where an area is darker than
                    its own lit colour, and highlights on its brightest spots
Arrays are float32 0..1, (h, w, 3) or (h, w).
"""
from __future__ import annotations

import math

import numpy as np

import npr_logic as N


def gauss(a, sigma):
    """True Gaussian blur (separable kernel): fine line widths need exact small sigmas, which the
    box-pass blur in npr_logic rounds to the same size."""
    if sigma <= 0:
        return a.astype(np.float32)
    r = max(1, int(math.ceil(3 * sigma)))
    x = np.arange(-r, r + 1, dtype=np.float32)
    k = np.exp(-x * x / (2 * sigma * sigma))
    k /= k.sum()
    out = a.astype(np.float32)
    for axis in (0, 1):
        pad = [(0, 0)] * out.ndim
        pad[axis] = (r, r)
        p = np.pad(out, pad, mode="edge")
        acc = np.zeros_like(out)
        n = out.shape[axis]
        for i, w in enumerate(k):
            acc += w * np.take(p, np.arange(i, i + n), axis=axis)
        out = acc
    return out


def box_mean(a, r):
    """Mean over a (2r+1)^2 box, edges clamped (cumulative sums: fast at any radius)."""
    p = np.pad(a, ((r + 1, r), (r + 1, r)) + ((0, 0),) * (a.ndim - 2), mode="edge").astype(np.float64)
    c = p.cumsum(0).cumsum(1)
    n = 2 * r + 1
    s = c[n:, n:] - c[:-n, n:] - c[n:, :-n] + c[:-n, :-n]
    return (s / (n * n)).astype(np.float32)


def guided(rgb, r=4, eps=0.004):
    """Edge-preserving smoothing (guided filter, guide = luminance): flattens painterly noise and
    streaks inside areas, keeps the edges and the drawing's own shading."""
    I = N.luminance(rgb)
    mI, vI = box_mean(I, r), box_mean(I * I, r) - box_mean(I, r) ** 2
    out = np.empty_like(rgb)
    for c in range(3):
        p = rgb[..., c]
        mp, cov = box_mean(p, r), box_mean(I * p, r) - mI * box_mean(p, r)
        a = cov / (vI + eps)
        b = mp - a * mI
        out[..., c] = box_mean(a, r) * I + box_mean(b, r)
    return np.clip(out, 0, 1)


def clean_colour(rgb, r=4, eps=0.004, saturation=1.12, contrast=1.06):
    """The finished colour layer: smoothed (guided), a little more saturated and contrasty, as inked
    and coloured webtoon panels are."""
    sm = guided(rgb, r, eps)
    lum = N.luminance(sm)[..., None]
    sm = lum + (sm - lum) * saturation
    sm = (sm - 0.5) * contrast + 0.5
    return np.clip(sm, 0, 1).astype(np.float32)


def ink(rgb, contour=None, strength=1.0, sigma=0.9, k=1.6, threshold=0.016, min_density=0.18, weight=1.25):
    """Line art from a painting: dark edges (difference of Gaussians on the luminance), soft-thresholded
    into ink, isolated specks removed. `contour` (0..1 alpha, e.g. Blender's lines) is merged in."""
    lum = N.luminance(rgb)
    # positive on the dark side of an edge: where a pen line goes. Each colour channel counts too, so
    # red hair on a red door or a white shirt on a pale wall still gets its outline
    dog = None
    for ch in (lum, rgb[..., 0], rgb[..., 1], rgb[..., 2]):
        d = gauss(ch, sigma * k) - gauss(ch, sigma)
        dog = d if dog is None else np.maximum(dog, d * 0.8)
    alpha = np.clip((dog - threshold) / (threshold * 1.5), 0, 1)
    # dark pixels that are already line-like in the drawing (black outlines, pupils) stay ink
    alpha = np.maximum(alpha, N.smoothstep(0.16, 0.06, lum) * (gauss(lum, 2.0) - lum > 0.02))
    # remove specks: keep ink only where some ink is around it (strokes, not noise)
    density = gauss(alpha, 1.5)
    alpha = alpha * N.smoothstep(min_density * 0.5, min_density, density + alpha * 0.25)
    # a little bolder: spread each stroke by a fraction of a pixel, then re-harden its edge
    alpha = np.clip(gauss(alpha, 0.6 * weight) * (1.0 + weight), 0, 1)
    alpha = np.clip(alpha * strength, 0, 1)
    if contour is not None:
        # Blender's lines only where the drawing has an edge too: where the redraw changed a shape
        # (hair, sleeves) the 3D line would draw a second, wrong outline
        edge = gauss(np.abs(dog), 1.5)
        agree = N.smoothstep(threshold * 0.35, threshold * 0.9, edge)
        alpha = np.maximum(alpha, np.clip(contour, 0, 1) * agree)
    return alpha.astype(np.float32)


def palette(rgb, k=14, iters=8, seed=3, sample=40000):
    """k colours that cover the picture (k-means on a sample), sorted dark to light."""
    flat = rgb.reshape(-1, rgb.shape[-1])
    rng = np.random.default_rng(seed)
    pick = flat[rng.choice(len(flat), size=min(sample, len(flat)), replace=False)]
    centres = pick[rng.choice(len(pick), size=k, replace=False)].copy()
    for _ in range(iters):
        lab = ((pick[:, None, :] - centres[None]) ** 2).sum(-1).argmin(1)
        for c in range(k):
            sel = pick[lab == c]
            if len(sel):
                centres[c] = sel.mean(0)
    return centres[np.argsort(N.luminance(centres))]


def assign(rgb, centres, chunk=200000):
    flat = rgb.reshape(-1, rgb.shape[-1])
    out = np.empty(len(flat), dtype=np.int32)
    for i in range(0, len(flat), chunk):
        out[i:i + chunk] = ((flat[i:i + chunk, None, :] - centres[None]) ** 2).sum(-1).argmin(1)
    return out.reshape(rgb.shape[:2])


def cel(rgb, line_alpha=None, k=14, shadow_tint=(0.80, 0.70, 0.86), shadow_cut=0.82, highlight_cut=0.92,
        smooth=1.4, detail=0.35):
    """Flats, shadow (multiply colour + alpha) and highlight (alpha) layers, and their composite.
    Areas are found on a smoothed picture by hue/colour (k-means), each area's lit colour is its 70th
    percentile; pixels clearly darker than that become shadow, the brightest become highlight.
    `detail` keeps that much of the drawing's own shading in the composite."""
    soft = np.stack([N.blur(rgb[..., c], smooth) for c in range(3)], -1)
    # colour areas: chroma counts more than brightness, so light and shade of one colour share an area
    lum = N.luminance(soft)[..., None]
    chroma = soft / np.maximum(lum, 0.05) * 0.5
    feat = np.concatenate([chroma, lum * 0.6], -1)
    centres = palette(feat, k)
    lab = assign(feat, centres)
    flats = np.zeros_like(rgb)
    shadow = np.zeros(rgb.shape[:2], np.float32)
    highlight = np.zeros(rgb.shape[:2], np.float32)
    L = N.luminance(soft)
    for c in range(len(centres)):
        sel = lab == c
        if not sel.any():
            continue
        lit = np.percentile(L[sel], 70)
        body = soft[sel & (L >= lit * 0.92)] if (sel & (L >= lit * 0.92)).any() else soft[sel]
        flats[sel] = np.median(body, axis=0)
        shadow[sel] = N.smoothstep(lit * shadow_cut, lit * shadow_cut * 0.94, L[sel])
        top = np.percentile(L[sel], 97)
        highlight[sel] = N.smoothstep(max(highlight_cut, top - 0.02), max(highlight_cut, top) + 0.01, L[sel])
    # clean edges: areas and shadow shapes are smoothed, then re-hardened, so the cuts read as drawn
    shadow = N.smoothstep(0.35, 0.65, N.blur(shadow, 1.2))
    highlight = N.smoothstep(0.4, 0.7, N.blur(highlight, 0.8))
    tint = np.array(shadow_tint, np.float32)
    colour = flats * (1 - shadow[..., None] * (1 - tint))
    colour = colour + (1 - colour) * highlight[..., None] * 0.85
    colour = colour * (1 - detail) + rgb * detail
    return {"flats": flats.astype(np.float32), "shadow": shadow.astype(np.float32), "highlight": highlight.astype(np.float32),
            "colour": np.clip(colour, 0, 1).astype(np.float32), "shadowTint": list(shadow_tint)}


def composite(colour, line_alpha, ink_colour=(0.10, 0.07, 0.07)):
    """Lines over colour (as a page shows them)."""
    a = line_alpha[..., None]
    return np.clip(colour * (1 - a) + np.array(ink_colour, np.float32) * a, 0, 1).astype(np.float32)
