"""Checks a character drawing against the colour render of the same shot (pure numpy; a CLI with PIL).

For each shot the pipeline writes the colour render (`-render.png`), the characters' mask, their lines
and their form shadows. A drawing that keeps the character has:

- outline: the figure's edge inked almost all the way round (share of mask-edge pixels with a line
  within a few pixels);
- form: shading inside the figure, not a bare outline (share of the figure with form shadow);
- agreement: that shading where the 3D body turns from the light and not where it faces it
  (correlation, inside the figure, of the drawing's shadow with the darkness of the form pass: the
  figure rendered in plain grey under the shot's light). Compared with the bare form, not the colour
  render, because a black shirt or dark skin is dark colour, not shadow. Without a form pass, the
  colour render is used.

python3 drawing_check.py <shot folder> [prefix]  -> a table, and drawing-check.json in the folder
"""
from __future__ import annotations

import json
import os
import sys

import numpy as np

LIMITS = {"outline": 0.8, "form_min": 0.12, "form_max": 0.8, "agreement": 0.45}


def _dilate(b, r):
    """Binary dilation by a square of half-size r (pure numpy)."""
    out = b.copy()
    r = int(max(1, round(r)))
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            out |= np.roll(np.roll(b, dy, 0), dx, 1)
    return out


def edge(mask):
    m = mask > 0.5
    inner = m & np.roll(m, 1, 0) & np.roll(m, -1, 0) & np.roll(m, 1, 1) & np.roll(m, -1, 1)
    return m & ~inner


def luminance(rgb):
    return rgb[..., 0] * 0.2126 + rgb[..., 1] * 0.7152 + rgb[..., 2] * 0.0722


def check(render_rgb, mask, lines_a, shadows_a, k=1.0):
    """Scores for one shot (arrays H x W; rgb H x W x 3, all 0..1). render_rgb: the form pass, or the
    colour render when there is none."""
    m = mask > 0.5
    area = int(m.sum())
    if area < 200:
        return {"figure_px": area, "ok": None, "why": "no character in the frame"}
    e = edge(mask)
    # the frame border is not an outline the drawing could ink
    e[:2, :] = e[-2:, :] = False
    e[:, :2] = e[:, -2:] = False
    near = _dilate(lines_a > 0.25, 3.0 * k)
    outline = float((near & e).sum() / max(e.sum(), 1))
    form = float(((shadows_a > 0.05) & m).sum() / area)
    dark = 1.0 - luminance(render_rgb)
    a, b = dark[m], shadows_a[m]
    agreement = float(np.corrcoef(a, b)[0, 1]) if a.std() > 1e-4 and b.std() > 1e-4 else 0.0
    why = []
    if outline < LIMITS["outline"]:
        why.append("outline broken")
    if form < LIMITS["form_min"]:
        why.append("form lost (bare outline)")
    if form > LIMITS["form_max"]:
        why.append("figure drowned in shadow")
    if agreement < LIMITS["agreement"]:
        why.append("shading does not follow the 3D form")
    return {"figure_px": area, "outline": round(outline, 3), "form": round(form, 3),
            "agreement": round(agreement, 3), "ok": not why, "why": ", ".join(why)}


def _load(path, alpha=False):
    from PIL import Image
    im = np.asarray(Image.open(path).convert("RGBA"), np.float32) / 255.0
    return im[..., 3] if alpha else im[..., :3]


def check_folder(folder, prefix="shot-"):
    out = {}
    names = sorted({f.split("-render.png")[0] for f in os.listdir(folder) if f.endswith("-render.png") and f.startswith(prefix)})
    for n in names:
        p = os.path.join(folder, n)
        need = [p + s for s in ("-render.png", "-mask.png", "-lines-characters.png", "-shadows-characters.png")]
        if not all(os.path.exists(x) for x in need):
            continue
        form = p + "-form.png"
        render = _load(form if os.path.exists(form) else need[0])
        mask = luminance(_load(need[1]))
        k = max(mask.shape) / 1280.0
        out[n] = check(render, mask, _load(need[2], True), _load(need[3], True), k)
    with open(os.path.join(folder, "drawing-check.json"), "w") as fh:
        json.dump(out, fh, indent=1)
    return out


if __name__ == "__main__":
    res = check_folder(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "shot-")
    for n, r in res.items():
        print(n, r)
