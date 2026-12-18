"""The panel critic: measures a finished panel the way an editor looks at it, and compares it with
target reference panels (any style, any series), so weak panels are caught before the artist sees them.

No AI: plain image measurements (numpy only), the same for every panel, character and style.
  ink        share of the panel covered by dark, thin line strokes (line art density)
  solid      share covered by large dark areas (spotted blacks, black hair, night)
  contrast   spread of light values (5th to 95th percentile)
  sharpness  strength of fine detail relative to the panel's contrast (soft, smeary panels score low)
  flatness   share of the panel in clean flat colour (cel shading reads flat; noise and smears don't)
  saturation mean colour strength
A reference profile is the mean and spread of each measure over a folder of target panels. A panel is
judged by how far each measure sits outside the references' range, with a plain-language note for each.
Wide shots are judged more loosely on line density and detail (the references are mostly close and
medium shots).
"""
from __future__ import annotations

import math

import numpy as np

MEASURES = ("ink", "solid", "contrast", "sharpness", "flatness", "saturation")
# what a low / high value means to an artist
NOTES = {
    "ink": ("too few lines: shapes are carried by colour alone", "too many lines: busy, scratchy ink"),
    "solid": ("no solid blacks: the panel lacks weight", "too much solid black: heavy, muddy darks"),
    "contrast": ("low contrast: washed-out, grey values", "harsh contrast: blown lights or crushed darks"),
    "sharpness": ("soft or blurry: smeared detail, painterly mush", "over-sharp: noisy, gritty detail"),
    "flatness": ("noisy colour: not clean flat cel shading", "too flat: no shading or form"),
    "saturation": ("dull colour", "over-saturated colour"),
}
# wide shots: line density and detail naturally drop with distance; judged less strictly
LOOSE = {"wide": {"ink": 0.5, "sharpness": 0.6, "solid": 0.5}}


def luminance(rgb):
    return (0.2126 * rgb[..., 0] + 0.7152 * rgb[..., 1] + 0.0722 * rgb[..., 2]).astype(np.float32)


def box(a, r):
    """Mean over a (2r+1)^2 window (summed-area table), edges clamped."""
    if r <= 0:
        return a.astype(np.float32)
    p = np.pad(a.astype(np.float64), r, mode="edge")
    s = np.pad(p.cumsum(0).cumsum(1), ((1, 0), (1, 0)))
    n = 2 * r + 1
    h, w = a.shape
    out = s[n:n + h, n:n + w] - s[:h, n:n + w] - s[n:n + h, :w] + s[:h, :w]
    return (out / (n * n)).astype(np.float32)


def normalise(rgb, long_side=768):
    """Same scale for every panel: measures depend on resolution (line widths, detail)."""
    h, w = rgb.shape[:2]
    f = long_side / max(h, w)
    if abs(f - 1) < 0.02:
        return rgb.astype(np.float32)
    nh, nw = max(8, int(round(h * f))), max(8, int(round(w * f)))
    ys = (np.arange(nh) + 0.5) / f - 0.5
    xs = (np.arange(nw) + 0.5) / f - 0.5
    if f < 1:  # shrink: average the source pixels each output pixel covers (no aliasing)
        k = int(math.ceil(1 / f / 2))
        src = np.stack([box(rgb[..., c], k) for c in range(3)], -1)
    else:
        src = rgb
    yi = np.clip(np.round(ys).astype(int), 0, h - 1)
    xi = np.clip(np.round(xs).astype(int), 0, w - 1)
    return src[yi][:, xi].astype(np.float32)


def stats(rgb):
    """The six measures of one panel (rgb 0..1, any size)."""
    rgb = normalise(np.clip(rgb[..., :3], 0, 1))
    L = luminance(rgb)
    local = box(L, 3)
    dark = L < 0.22
    # thin strokes: dark pixels clearly darker than their neighbourhood; solids: dark and dark around
    line = dark & (local - L > 0.08)
    solid = dark & (box(dark.astype(np.float32), 4) > 0.85)
    p5, p95 = np.percentile(L, [5, 95])
    contrast = float(p95 - p5)
    lap = np.abs(4 * L - np.roll(L, 1, 0) - np.roll(L, -1, 0) - np.roll(L, 1, 1) - np.roll(L, -1, 1))
    sharp = float(np.percentile(lap, 99) / max(contrast, 0.05))
    var = box(L * L, 2) - box(L, 2) ** 2
    flat = float((np.sqrt(np.maximum(var, 0)) < 0.012).mean())
    mx, mn = rgb.max(-1), rgb.min(-1)
    sat = float(((mx - mn) / np.maximum(mx, 1e-3))[mx > 0.08].mean()) if (mx > 0.08).any() else 0.0
    return {"ink": float(line.mean()), "solid": float(solid.mean()), "contrast": contrast,
            "sharpness": sharp, "flatness": flat, "saturation": sat}


def profile(all_stats):
    """Target range from reference panels: mean and spread per measure (spread never below a floor, so a
    handful of similar references doesn't make the range impossibly narrow)."""
    out = {}
    for m in MEASURES:
        v = np.array([s[m] for s in all_stats], np.float64)
        mean = float(v.mean())
        sd = float(max(v.std(), abs(mean) * 0.15, 1e-3))
        out[m] = {"mean": round(mean, 5), "sd": round(sd, 5), "min": round(float(v.min()), 5), "max": round(float(v.max()), 5)}
    out["count"] = len(all_stats)
    return out


def judge(s, prof, shot=None, tolerance=1.6):
    """Score 0..100 and notes: each measure more than `tolerance` spreads outside the references' range
    (widened to their min..max) costs points. Returns {"score", "notes", "off": {measure: z}}."""
    loose = LOOSE.get(shot or "", {})
    off, notes, penalty = {}, [], 0.0
    for m in MEASURES:
        p = prof.get(m)
        if not p:
            continue
        lo = min(p["mean"] - tolerance * p["sd"], p["min"])
        hi = max(p["mean"] + tolerance * p["sd"], p["max"])
        v = s[m]
        if m in loose and v < lo:
            lo = lo * loose[m]
        z = (lo - v) / p["sd"] if v < lo else (v - hi) / p["sd"] if v > hi else 0.0
        if z > 0:
            off[m] = round(-z if v < lo else z, 2)
            notes.append(NOTES[m][0 if v < lo else 1] + f" ({m} {v:.3f}, references {p['min']:.3f}-{p['max']:.3f})")
            penalty += min(25.0, 8.0 + 6.0 * z)
    return {"score": int(round(max(0.0, 100.0 - penalty))), "notes": notes, "off": off}


def tone_fix(rgb, prof, keep=None, strength=1.0):
    """Levels toward the references' value range when a panel is washed out: the panel's 5th..95th
    percentile is stretched toward paper white and ink black, as far as the references' contrast asks.
    `keep` (0..1 mask, e.g. skin) is left untouched so the chosen skin tones stay exact. Deterministic,
    same rule for every panel. Returns (rgb, info)."""
    p = prof.get("contrast") if prof else None
    rgb = np.asarray(rgb, np.float32)
    L = luminance(np.clip(rgb, 0, 1))
    lo, hi = (float(x) for x in np.percentile(L, [5, 95]))
    if not p or hi - lo < 0.05:
        return rgb, {"applied": False}
    want = p["mean"] - 0.5 * p["sd"]  # aim inside the range, not at its edge
    have = hi - lo
    if have >= want:
        return rgb, {"applied": False, "contrast": round(have, 3)}
    # new end points: whites go first (references sit near paper white), then darks deepen
    nhi = min(1.0, hi + (want - have))
    nlo = max(0.0, lo - max(0.0, want - (nhi - lo)))
    t = (rgb - lo) / (hi - lo)
    out = np.where(t > 1, rgb + (nhi - hi), np.where(t < 0, rgb * (nlo / max(lo, 1e-3)), nlo + t * (nhi - nlo)))
    w = np.float32(strength)
    if keep is not None:
        w = w * (1.0 - np.clip(keep, 0, 1))[..., None]
    out = np.clip(rgb + (out - rgb) * w, 0, 1).astype(np.float32)
    return out, {"applied": True, "from": [round(lo, 3), round(hi, 3)], "to": [round(nlo, 3), round(nhi, 3)]}


def load_profile(path):
    import json
    from pathlib import Path
    try:
        d = json.loads(Path(path).read_text(encoding="utf8"))
        return d.get("measures", d)
    except (OSError, ValueError):
        return None
