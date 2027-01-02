"""Line art from a finished picture (numpy + scipy; no bpy): the inks an inker would trace over it.

Two kinds of stroke, as an inker sees them:
- lines already drawn: thin strokes darker than what is around them (a crease, a contour, a vein);
- edges where the light turns: a hard step between light and shadow (a muscle's edge, a fold).
Both are kept only on the subject (where the picture is not near-black or empty), small specks are dropped,
and the result is black ink on transparent, ready to colour under. Tuned on a back-view manhwa panel.
"""
import numpy as np
from scipy import ndimage as nd

INK_DARK = 0.035     # how much darker than its surroundings (over ~3 px) a pixel must be to be a drawn line
INK_EDGE = 0.22      # how hard a light-to-shadow step must be to be inked
INK_SPECK = 25       # strokes of fewer pixels than this (at 1000 px tall; scales with size) are dropped
# for a soft 3D render (smooth shading, no drawn lines): fainter grooves count as lines, only hard steps as edges
SOFT = {"dark": 0.015, "edge": 1.0}
INK_SUBJECT = 0.08   # the subject: where the picture, blurred, is brighter than this (a black backdrop is not inked)


def luminance(rgb):
    return rgb[..., 0] * 0.2126 + rgb[..., 1] * 0.7152 + rgb[..., 2] * 0.0722


def extract_ink(rgb, subject=None, dark=INK_DARK, edge=INK_EDGE, speck=INK_SPECK):
    """Ink coverage (0..1, the picture's size) for an RGB picture in 0..1.
    subject: optional mask of where to ink; by default, everything not near-black (so a dark backdrop stays empty,
    while a lit set is inked too)."""
    h, w = rgb.shape[:2]
    k = max(h, w) / 1672.0  # the tuning panel's size
    L = nd.gaussian_filter(luminance(rgb.astype(np.float32)), 1.0 * k)
    lines = (L - nd.gaussian_filter(L, 3.0 * k)) < -dark
    gx, gy = nd.sobel(L, 1), nd.sobel(L, 0)
    edges = np.hypot(gx, gy) > edge
    if subject is None:
        subject = nd.gaussian_filter(L, 6.0 * k) > INK_SUBJECT
    subject = nd.binary_dilation(subject, iterations=max(1, int(round(4 * k))))
    ink = (lines | edges) & subject
    lab, n = nd.label(ink)
    if n:
        sizes = nd.sum(ink, lab, range(1, n + 1))
        ink = np.isin(lab, 1 + np.flatnonzero(sizes > speck * (max(h, w) / 1000.0) ** 2))
    return nd.gaussian_filter(ink.astype(np.float32), 0.5 * k).clip(0, 1) * ink.max(initial=0)


def smooth_strokes(coverage, k=1.0):
    """Even, clean stroke edges (a jagged or small source gives ragged lines): blur, re-cut, antialias."""
    c = nd.gaussian_filter(coverage.astype(np.float32), 1.1 * k)
    c = np.clip((c - 0.28) / 0.18, 0, 1)
    return c


def ink_drawing(rgb, lift=0.5):
    """Line art from a finished drawing (a manhwa panel): the darks lifted (gamma `lift`) so lines in black hair,
    dark cloth and gloves show, the whole picture inked (a smooth backdrop has no lines to find), strokes smoothed."""
    k = max(rgb.shape[:2]) / 1672.0
    cov = extract_ink(np.clip(rgb, 0, 1) ** lift, subject=np.ones(rgb.shape[:2], bool))
    return smooth_strokes(cov, max(k, 0.5))


def ink_layer(coverage):
    """Black ink on transparent (RGBA 0..1)."""
    out = np.zeros(coverage.shape + (4,), np.float32)
    out[..., 3] = coverage
    return out


def ink_on_paper(coverage):
    """Black ink on white paper (RGB 0..1): the page to colour."""
    v = 1.0 - coverage
    return np.dstack([v, v, v]).astype(np.float32)
