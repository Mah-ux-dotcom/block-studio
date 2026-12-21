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


def _morph(a, r, op):
    out = a
    for axis in (0, 1):
        pad = [(0, 0)] * a.ndim
        pad[axis] = (r, r)
        p = np.pad(out, pad, mode="edge")
        n = out.shape[axis]
        acc = np.take(p, np.arange(0, n), axis=axis)
        for i in range(1, 2 * r + 1):
            acc = op(acc, np.take(p, np.arange(i, i + n), axis=axis))
        out = acc
    return out


def close_dark(a, r):
    """Greyscale closing (max then min over a (2r+1)^2 square): removes dark marks thinner than ~2r
    (lashes, brows, pen lines) and keeps the broad light and shade around them."""
    return _morph(_morph(a, r, np.maximum), r, np.minimum).astype(np.float32)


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


def clean_colour(rgb, r=2, eps=0.002, saturation=1.12, contrast=1.06):
    """The finished colour layer: smoothed (guided), a little more saturated and contrasty, as inked
    and coloured webtoon panels are."""
    sm = guided(rgb, r, eps)
    lum = N.luminance(sm)[..., None]
    sm = lum + (sm - lum) * saturation
    sm = (sm - 0.5) * contrast + 0.5
    return np.clip(sm, 0, 1).astype(np.float32)


def components(binary):
    """Connected components (8-neighbour) of a boolean image: (labels, areas) where labels holds, for
    each set pixel, the flat index of its component's root, and areas[i] the size of that component.
    Numpy only: label propagation with pointer jumping (a few dozen passes even for long strokes)."""
    h, w = binary.shape
    big = h * w
    lab = np.where(binary, np.arange(big, dtype=np.int64).reshape(h, w), big)
    flat_b = binary.ravel()
    for _ in range(400):
        prev = lab
        p = np.pad(lab, 1, constant_values=big)
        m = lab.copy()
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                if dy or dx:
                    m = np.minimum(m, p[1 + dy:1 + dy + h, 1 + dx:1 + dx + w])
        m = np.where(binary, m, big)
        f = m.ravel()
        for _ in range(8):  # pointer jumping: follow each label to its own label
            g = f.copy()
            g[flat_b] = f[f[flat_b]]
            if np.array_equal(g, f):
                break
            f = g
        lab = f.reshape(h, w)
        if np.array_equal(lab, prev):
            break
    areas = np.bincount(lab[binary], minlength=big)
    return lab, areas


def drop_small(alpha, min_area, cut=0.35):
    """Remove ink marks smaller than min_area pixels (min_area: a number, or an image of per-pixel
    minimums, e.g. larger on the background than on the characters)."""
    b = alpha > cut
    if not b.any():
        return alpha
    lab, areas = components(b)
    size = np.where(b, areas[np.where(b, lab, 0)], 0)
    # soft fringe pixels belong to the stroke they touch
    keep = gauss((b & (size >= min_area)).astype(np.float32), 0.8) > 0.05
    return (alpha * keep).astype(np.float32)


def ink(rgb, contour=None, strength=1.0, sigma=0.9, k=1.6, threshold=0.016, min_density=0.18, weight=1.25,
        cast=None, min_area=None, scene_lines=None, cast_detail=0.00001, scene_agree=0.15, hair_lines=None,
        skin=None, form_only=True, trust_lines=False):
    """Line art from a painting: dark edges (difference of Gaussians on the luminance), soft-thresholded
    into ink, isolated specks removed. `contour` (0..1 alpha, e.g. Blender's lines) is merged in.
    `cast` (0..1, the characters' mask): outside it, on the background, only clear edges are inked and
    marks must be longer, so stone, plaster and knit textures don't turn into ink specks; the
    characters get a bold outline along the mask's edge where the drawing agrees.
    `form_only` (with `contour`): on the characters a painted edge is inked only where it draws form, as
    a manhwa inker decides: near one of Blender's lines (silhouette, jaw, chin, eyes, folds, limbs) or
    where the drawing itself has a dark pen stroke (lashes, brows, mouth). The edge of a painted shadow
    on a cheek or an arm is left to the colour. `skin` (0..1): hair strand lines stop at the face.
    `trust_lines`: Blender's lines are inked whole wherever they are (the 3D line art is the drawing's
    line art; the painting only adds pen marks), instead of only where the painting has an edge too."""
    lum = N.luminance(rgb)
    h, w = lum.shape
    bg = np.zeros_like(lum) if cast is None else 1.0 - np.clip(gauss(np.clip(cast, 0, 1), 4.0) * 2.0, 0, 1)
    # with the set's own 3D lines the background needs only its strongest painted edges
    thr = threshold * (1.0 + (1.8 if scene_lines is not None else 0.9) * bg)
    # positive on the dark side of an edge: where a pen line goes. Each colour channel counts too, so
    # red hair on a red door or a white shirt on a pale wall still gets its outline
    dog = None
    for ch in (lum, rgb[..., 0], rgb[..., 1], rgb[..., 2]):
        d = gauss(ch, sigma * k) - gauss(ch, sigma)
        dog = d if dog is None else np.maximum(dog, d * 0.8)
    alpha = np.clip((dog - thr) / (thr * 1.5), 0, 1)
    # dark pixels that are already line-like in the drawing (black outlines, pupils) stay ink
    alpha = np.maximum(alpha, N.smoothstep(0.16, 0.06, lum) * (gauss(lum, 2.0) - lum > 0.04))
    # remove specks: keep ink only where some ink is around it (strokes, not noise)
    density = gauss(alpha, 1.5)
    alpha = alpha * N.smoothstep(min_density * 0.5, min_density, density + alpha * 0.25)
    # a little bolder: spread each stroke by a fraction of a pixel, then re-harden its edge
    alpha = np.clip(gauss(alpha, 0.6 * weight) * (1.0 + weight), 0, 1)
    alpha = np.clip(alpha * strength, 0, 1)
    if form_only and contour is not None and cast is not None:
        near_form = np.clip(gauss(np.clip(contour, 0, 1), 2.0) * 5.0, 0, 1)
        pen = N.smoothstep(0.26, 0.14, lum) * N.smoothstep(0.03, 0.08, gauss(lum, 2.5) - lum)
        pen = np.clip(gauss(pen, 0.8) * 2.0, 0, 1)
        alpha = alpha * (bg + (1.0 - bg) * np.maximum(near_form, pen))
    edge = gauss(np.abs(dog), 1.5)
    if contour is not None:
        # Blender's lines only where the drawing has an edge too: where the redraw changed a shape
        # (hair, sleeves) the 3D line would draw a second, wrong outline. The agreement is judged over
        # a stretch of line, not per pixel, so a kept line is whole instead of a row of dashes
        agree = N.smoothstep(threshold * 0.35, threshold * 0.9, edge)
        agree = N.smoothstep(0.3, 0.55, gauss(agree, 3.0))
        if trust_lines:
            agree = 1.0
        alpha = np.maximum(alpha, np.clip(contour, 0, 1) * agree)
    if scene_lines is not None:
        # background ink from the set's 3D line art: clean, continuous, at any distance. Kept per stretch
        # of line where the drawing has some edge (the redraw may have moved or dropped a detail)
        # The redraw follows the line guide but drifts a few pixels, so an edge *near* the line counts
        # (edge spread over ~4 px), and agreement is averaged along a long stretch of line: a wall edge
        # the painting kept is inked whole, a detail it dropped or moved far is left out.
        near = N.smoothstep(threshold * scene_agree * 0.5, threshold * scene_agree * 1.5, gauss(edge, 3.0) * 1.8)
        agree = N.smoothstep(0.15, 0.35, gauss(near, 6.0))
        if trust_lines:
            agree = 1.0
        sl = np.clip(scene_lines, 0, 1) * agree * bg
        alpha = np.maximum(alpha, sl)
    if hair_lines is not None:
        # hair strand lines from the 3D strands: the redraw paints strands as soft colour strokes along the
        # same flow (red on red is no hard edge), so a strand line is inked wherever the painted hair has
        # some texture near it, inside the characters only
        near = N.smoothstep(threshold * 0.05, threshold * 0.25, gauss(edge, 3.0) * 1.8)
        agree = N.smoothstep(0.1, 0.3, gauss(near, 6.0))
        inside = 1.0 - bg if cast is not None else 1.0
        if skin is not None:  # strands stop at the face, they don't cross the cheek
            inside = inside * (1.0 - np.clip(gauss(np.clip(skin, 0, 1), 2.0) * 3.0, 0, 1))
        alpha = np.maximum(alpha, np.clip(hair_lines, 0, 1) * agree * inside)
    if cast is not None:
        # outer contour: the mask's edge, a little heavier than the inner lines (as in webtoon panels)
        m = np.clip(cast, 0, 1)
        rim = np.clip(np.abs(gauss(m, 1.0 * weight) - m) * 4.0, 0, 1) * (gauss(m, 2.0) > 0.08)
        agree = N.smoothstep(threshold * 0.25, threshold * 0.7, gauss(edge, 2.0))
        alpha = np.maximum(alpha, N.smoothstep(0.25, 0.6, rim) * agree)
    if min_area is None:
        n = h * w
        bg_area = 0.0002 if scene_lines is not None else 0.00012
        min_area = max(n * cast_detail, 6.0) * (1.0 - bg) + max(n * bg_area, 60.0) * bg
    alpha = drop_small(alpha, min_area)
    return alpha.astype(np.float32)


def clean_background(rgb, cast, r=3, eps=0.0015):
    """Clear the background's painted texture (stone grain, brush noise) while keeping it sharp: a small
    radius and a low eps flatten grain inside areas but leave every drawn edge and line, so a wide shot
    reads as clean line art rather than a blurred photo. The characters (cast) keep clean_colour alone."""
    if cast is None:
        return rgb
    flat = guided(rgb, r, eps)
    bg = 1.0 - np.clip(gauss(np.clip(cast, 0, 1), 3.0) * 1.6, 0, 1)
    return (rgb * (1 - bg[..., None]) + flat * bg[..., None]).astype(np.float32)


def lift_blacks(rgb, cast, floor=0.13):
    """Manhwa colourists paint black clothes and hair as a dark grey (with the shading darker still),
    never as pure black: then the ink lines on them, folds, seams, the arm against the torso, stay
    visible. Inside the characters the darkest values are lifted to `floor`; lighter colours barely
    move. Lines are a separate layer drawn on top, so they stay pure black."""
    if cast is None:
        return rgb
    m = np.clip(gauss(np.clip(cast, 0, 1), 1.5), 0, 1)[..., None]
    knee = np.clip(1.0 - rgb / (2.0 * floor), 0, 1) ** 2   # 1 at black, 0 from twice the floor up
    lifted = rgb + floor * knee
    return (rgb * (1 - m) + lifted * m).astype(np.float32)


def restore_colour(rgb, albedo, cast, skin=None):
    """Colour lock for the characters: where the redraw lost a design colour (blue jeans come back grey),
    put the 3D design's hue back at the drawing's own brightness. Only restores missing colour: where the
    redraw is already colourful (a red the prompt asked for over a brown 3D wig) it is left alone."""
    if albedo is None or cast is None:
        return rgb
    m = np.clip(gauss(np.clip(cast, 0, 1), 1.5), 0, 1)
    m = N.smoothstep(0.6, 0.9, m)
    if skin is not None:
        m = m * (1 - np.clip(gauss(np.clip(skin, 0, 1), 2.0) * 1.5, 0, 1))
    al = np.stack([gauss(albedo[..., c], 2.0) for c in range(3)], -1)

    def sat(a):
        mx, mn = a.max(-1), a.min(-1)
        return (mx - mn) / np.maximum(mx, 1e-3)
    sa, sr = sat(al), sat(rgb)
    need = N.smoothstep(0.2, 0.32, sa) * N.smoothstep(0.55, 0.3, sr / np.maximum(sa, 1e-3)) * m
    if need.max() < 0.05:
        return rgb
    L = N.luminance(rgb)[..., None]
    La = np.maximum(N.luminance(al)[..., None], 0.02)
    tinted = np.clip(al * (L / La), 0, 1)
    w = gauss(need, 1.5)[..., None]
    return np.clip(rgb * (1 - w) + tinted * w, 0, 1).astype(np.float32)


def stains(rgb, ref, cast=None):
    """0..1 where the redraw has a yellow-green stain that the 3D render (`ref`, same size) has no
    reason for: SD 1.5 VAEs leave lime blotches on white shirts and hands. Judged on chroma, so a
    darker or lighter redraw of the same colour is not a stain."""
    def chroma(a):
        return a / np.maximum(a.sum(-1, keepdims=True), 1e-3)
    c, r = chroma(gauss(rgb, 1.0)), chroma(gauss(ref, 3.0))
    # more green and less blue than the render, with green at least level with red (lime, yellow-green)
    greener = (c[..., 1] - r[..., 1]) + 0.5 * (r[..., 2] - c[..., 2])
    # a stain is yellow-green: green clearly above blue (a navy or grey that is just less blue than the
    # render is the drawing's own colour, not a stain)
    lime = (N.smoothstep(0.035, 0.07, greener) * (rgb[..., 1] >= rgb[..., 0] * 0.75)
            * (rgb[..., 1] > rgb[..., 2] * 1.15 + 0.03))
    s = N.smoothstep(0.3, 0.6, gauss(lime.astype(np.float32), 2.0))
    if cast is not None:
        s = s * np.clip(gauss(np.clip(cast, 0, 1), 3.0) * 2.0, 0, 1)
    return s.astype(np.float32)


def fill(rgb, hole, sigma=10.0):
    """Paint over `hole` (0..1) with the colour around it (normalised blur of the rest)."""
    keep = 1.0 - np.clip(hole, 0, 1)
    num = np.stack([gauss(rgb[..., c] * keep, sigma) for c in range(3)], -1)
    den = gauss(keep, sigma)[..., None]
    filled = num / np.maximum(den, 1e-3)
    a = np.clip(gauss(hole, 1.5) * 1.5, 0, 1)[..., None]
    return np.clip(rgb * (1 - a) + filled * a, 0, 1).astype(np.float32)


# the creator's own skin mix ("FINAL RENDERING"): base #CBA693; light #EBCBB2 at 78% over it; shadow
# #AA6C5D at 70% over it. Kept as multipliers on the base so the same mix fits every skin tone:
# light = base x SKIN_LIGHT, cel shadow = base x SKIN_SHADOW, deep shadow (under the jaw, inside the
# hair) = base x SKIN_DEEP.
SKIN_LIGHT = (1.123, 1.174, 1.164)
SKIN_SHADOW = (0.886, 0.755, 0.743)
SKIN_DEEP = (0.64, 0.50, 0.53)


def skin_like(rgb, lenient=False):
    """0..1: how much a pixel looks like skin in a drawing (warm hue, moderate saturation, not dark);
    leaves out white shirts, eye whites, black hair and saturated red hair."""
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    mx, mn = np.maximum(np.maximum(r, g), b), np.minimum(np.minimum(r, g), b)
    sat = (mx - mn) / np.maximum(mx, 1e-4)
    warm = N.smoothstep(-0.02, 0.03, r - g) * N.smoothstep(-0.05, 0.02, g - b)
    # hue between red and yellow-orange: g sits between b and r, not hugging r (yellow) or b (red)
    pos = (g - b) / np.maximum(r - b, 1e-4)
    if lenient:  # deep inside a skin mask: over-saturated red-orange hands and faces count too
        hue = N.smoothstep(0.05, 0.09, pos) * N.smoothstep(0.95, 0.8, pos)
        return (warm * hue * N.smoothstep(0.06, 0.14, sat) * N.smoothstep(0.92, 0.84, sat)
                * N.smoothstep(0.2, 0.3, mx)).astype(np.float32)
    hue = N.smoothstep(0.05, 0.2, pos) * N.smoothstep(0.95, 0.8, pos)
    return (warm * hue * N.smoothstep(0.06, 0.14, sat) * N.smoothstep(0.88, 0.72, sat)
            * N.smoothstep(0.14, 0.24, mx)).astype(np.float32)


def skin_cel(rgb, skin, lit, cut=0.8, deep=0.52, detail=0.08, body=None, high=1.06, light=None):
    """Recolour a character's skin in the reference manhwa style: the lit colour, a hard reddish-brown
    cel shadow where the drawing is darker than the lit level (x cut), a deeper shadow below `deep`.
    `skin` (0..1) is where the character's skin is (Blender's skin mask); only skin-coloured pixels in
    it change, so eyes, lips, brows and hair over the face keep the drawing's colour. The lit colour
    follows the panel's light level (a night panel stays dark), not its hue. `body` (the character's whole
    mask): where the drawing paints skin over 3D hair or clothes (a forehead under 3D bangs), bright
    skin-coloured pixels near the skin count too. Returns (rgb, weight)."""
    # open the mask first: thin fringes (anti-aliased hair strands over the face) are not skin
    sk = np.clip(skin, 0, 1)
    core = (gauss(sk, 1.2) > 0.85).astype(np.float32)
    # ...and close thin gaps (3D bang strips cut stripes out of the forehead the drawing paints as skin)
    core = np.maximum(core, (gauss(core, 4.0) > 0.5).astype(np.float32))
    region = np.clip(gauss(core, 2.0) * 1.6, 0, 1)
    # strict skin colour around the skin; deep inside it, and on a thin rim just outside (drawn hands are a
    # little bigger than the 3D ones), over-saturated red-orange skin counts too
    wgt = np.maximum(region * skin_like(rgb), np.clip(gauss(core, 3.0) * 3.0, 0, 1) * skin_like(rgb, lenient=True))
    sel = wgt > 0.5
    if sel.sum() < 30:
        return rgb, np.zeros(rgb.shape[:2], np.float32)
    L = N.luminance(rgb)
    # where the light falls: from Blender's light pass of the 3D form when given (`light`, the tone
    # render: clean, large shadow shapes that follow the sculpted jaw, cheeks and muscles), else from the
    # drawing itself (whose painterly smudges turn into blotchy shadow patches)
    src = L
    if light is not None and np.shape(light)[:2] == rgb.shape[:2]:
        src = N.luminance(np.asarray(light, np.float32)[..., :3])
    # the light and shade of the face, without its drawn features: lashes, brows and lines would
    # otherwise leave shadow blotches around the eyes
    r = max(2, int(round(math.sqrt(float(sel.sum())) * 0.012)))
    Ls = gauss(close_dark(src, r), 1.6)
    top = float(np.percentile(Ls[sel], 80))
    if body is not None:
        near = gauss(core, 14.0) > 0.08
        extra = near * np.clip(body, 0, 1) * skin_like(rgb) * N.smoothstep(0.62, 0.72, Ls / max(top, 1e-3))
        wgt = np.maximum(wgt, extra)
    lit = np.array(lit, np.float32)
    # normal light gives the reference colour itself; only a clearly darker panel (night) dims it
    level = float(np.clip(top / max(float(N.luminance(lit[None])[0]), 1e-3) / 0.8, 0.5, 1.0))
    base = np.clip(lit * level, 0, 1)
    ratio = Ls / max(top, 1e-3)
    shade = N.smoothstep(cut + 0.025, cut - 0.025, ratio)
    darker = N.smoothstep(deep + 0.03, deep - 0.03, ratio)
    # cel edges are drawn shapes: smooth the shadow shape a little, then re-harden it
    # shadow shapes as a colourist paints them: a few large, rounded shapes, no specks or slivers
    shade = N.smoothstep(0.4, 0.6, gauss(shade, 1.2 + r * 0.5))
    darker = N.smoothstep(0.45, 0.6, gauss(darker * shade, 1.2 + r * 0.6))
    # the light tier: the brightest planes (forehead, nose bridge, cheekbones) as one soft-edged shape
    light = N.smoothstep(high - 0.02, high + 0.03, ratio) * (1 - shade)
    light = N.smoothstep(0.4, 0.65, gauss(light, 1.5 + r * 0.6))
    base = base[None, None, :] * (1 + light[..., None] * (np.array(SKIN_LIGHT, np.float32) - 1))
    col = base * (1 - shade[..., None] * (1 - np.array(SKIN_SHADOW, np.float32)))
    col = col * (1 - darker[..., None] * (1 - np.array(SKIN_DEEP, np.float32) / np.array(SKIN_SHADOW, np.float32)))
    # a touch of the drawing's own small shading (nose, lips), clipped so it can't bring the noise back
    fine = np.clip(L / np.maximum(gauss(L, 2.5), 1e-3), 1 - detail, 1 + detail)
    col = np.clip(col * fine[..., None], 0, 1)
    wgt = N.smoothstep(0.25, 0.75, gauss(wgt, 0.8))
    out = rgb * (1 - wgt[..., None]) + col * wgt[..., None]
    return out.astype(np.float32), wgt.astype(np.float32)


def shift(a, dy, dx):
    """`a` moved by whole pixels (dy down, dx right), edges filled with zeros."""
    h, w = a.shape
    out = np.zeros_like(a)
    dy, dx = int(round(dy)), int(round(dx))
    ys, yd = (slice(0, h - dy), slice(dy, h)) if dy >= 0 else (slice(-dy, h), slice(0, h + dy))
    xs, xd = (slice(0, w - dx), slice(dx, w)) if dx >= 0 else (slice(-dx, w), slice(0, w + dx))
    out[yd, xd] = a[ys, xs]
    return out


def muscle_shade(rgb, casters, skin, light_dir, reach=None, strength=1.0):
    """Hard cel shadow planes along drawn muscle separations, as in the reference manhwa: the muscle
    mass on the light's side of a separation turns away from the light where it meets the next mass,
    so a wedge of shadow lies along the line on that side, widest mid-line and tapering at its ends.
    `casters` (0..1): the separation lines that cast one (muscle_lines.py's red channel); `light_dir`
    (dy, dx) points toward the light. Only skin that is lit changes (shadowed skin is already dark).
    Returns (rgb, wedge mask)."""
    sk = np.clip(skin, 0, 1)
    sel = sk > 0.5
    if casters is None or sel.sum() < 100 or float(casters.max()) <= 0:
        return rgb, np.zeros(rgb.shape[:2], np.float32)
    if reach is None:
        reach = max(3.0, math.sqrt(float(sel.sum())) * 0.018)
    c = np.clip(casters, 0, 1)
    n = max(2, int(round(reach)))
    band = np.zeros_like(c)
    for j in range(1, n + 1):
        f = (1.0 - j / (n + 1.0)) ** 0.6
        band = np.maximum(band, shift(c, light_dir[0] * j, light_dir[1] * j) * f)
    # a drawn shape: smooth, then a hard edge; the wedge narrows where the line thins at its ends
    band = N.smoothstep(0.32, 0.5, gauss(band, max(1.0, reach * 0.25)))
    L = N.luminance(rgb)
    top = float(np.percentile(L[sel], 75))
    lit = N.smoothstep(top * 0.8, top * 0.9, L)
    wedge = band * sk * lit * float(strength)
    ratio = np.array(SKIN_SHADOW, np.float32)
    out = rgb * (1 - wedge[..., None] * (1 - ratio))
    return out.astype(np.float32), wedge.astype(np.float32)


# hair in the reference manhwa style: the design colour lit, one hard shadow tone (darker, a little cooler
# and richer), a deep tone in the darkest folds, and a soft sheen band. Multipliers on the lit colour, so
# they fit any hair colour; black hair gets a lifted dark grey so its shapes and lines stay readable.
HAIR_SHADOW = (0.60, 0.52, 0.62)
HAIR_DEEP = (0.40, 0.33, 0.42)
HAIR_FLOOR = 0.11
HAIR_BLACK = (0.15, 0.16, 0.21)
HAIR_SHEEN = (0.55, 0.60, 0.72)
HAIR_INK = (0.055, 0.055, 0.07)  # drawn black hair: near black, as the target manhwa ink it


def hue(rgb):
    """Hue in degrees (0..360) of an (..., 3) array."""
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    return (np.degrees(np.arctan2(math.sqrt(3) * (g - b), 2 * r - g - b)) % 360.0).astype(np.float32)


def hair_tone(albedo, hair):
    """The design hair colour: the median of Blender's flat-colour render over the hair mask (None if
    the mask is too small to tell)."""
    if albedo is None or hair is None:
        return None
    sel = np.clip(hair, 0, 1) > 0.5
    if sel.sum() < 30:
        return None
    return [float(v) for v in np.median(albedo[sel], axis=0)]


def hair_cel(rgb, hair, lit, cut=0.72, deep=0.48, sheen=1.22, detail=0.16, body=None, skin=None, keep_light=0.6):
    """Recolour a character's hair as cel shading in its design colour `lit` (from Blender, not from
    the redraw, which tends to push a red to neon orange). Where it is shaded follows the drawing:
    pixels clearly darker than the hair's lit level get the shadow tone, the darkest folds the deep
    tone, the brightest strands a sheen. Only hair-coloured pixels change, so skin, eyes and a hand
    in front of the hair keep the drawing's colour; near the 3D hair (`body`: the character's mask)
    hair-coloured strands the drawing adds count too. Returns (rgb, weight)."""
    hm = np.clip(hair, 0, 1)
    core = (gauss(hm, 1.0) > 0.6).astype(np.float32)
    if core.sum() < 30:
        return rgb, np.zeros(rgb.shape[:2], np.float32)
    lit = np.maximum(np.array(lit, np.float32), 0.0)
    Llit = float(N.luminance(lit[None])[0])
    sat_lit = float((lit.max() - lit.min()) / max(lit.max(), 1e-3))
    L = N.luminance(rgb)
    if sat_lit > 0.2:
        # coloured hair: the pixel's hue is near the design's (the redraw shifts a crimson toward orange,
        # so ~35 degrees count) and it is clearly coloured (skin and white shirts are not)
        dh = np.abs(hue(rgb) - float(hue(lit[None])[0]))
        dh = np.minimum(dh, 360.0 - dh)
        mx = rgb.max(-1)
        sat = (mx - rgb.min(-1)) / np.maximum(mx, 1e-3)
        like = (N.smoothstep(40.0, 28.0, dh) * N.smoothstep(sat_lit * 0.35, sat_lit * 0.55, sat)
                * N.smoothstep(0.03, 0.08, mx))
        # skin painted over the hair's edge (a forehead under bangs) is far less saturated than the hair
        like = like * (1.0 - skin_like(rgb) * N.smoothstep(sat_lit * 0.8, sat_lit * 0.55, sat))
    else:
        # black, grey, white or blond-grey hair: anything that is not skin
        like = 1.0 - skin_like(rgb)
    region = np.clip(gauss(core, 1.5) * 1.5, 0, 1)
    wgt = region * like
    if body is not None:
        near = (gauss(core, 10.0) > 0.06) * np.clip(body, 0, 1)
        wgt = np.maximum(wgt, near * like * (sat_lit > 0.2))
    if skin is not None:
        wgt = wgt * (1.0 - np.clip(gauss(np.clip(skin, 0, 1), 2.0) * 3.0, 0, 1))
    sel = wgt > 0.5
    if sel.sum() < 30:
        return rgb, np.zeros(rgb.shape[:2], np.float32)
    Ls = gauss(L, 1.4)
    top = float(np.percentile(Ls[sel], 75))
    ratio = Ls / max(top, 1e-3)
    shade = N.smoothstep(0.4, 0.6, gauss(N.smoothstep(cut + 0.03, cut - 0.03, ratio), 1.2))
    darker = N.smoothstep(0.4, 0.6, gauss(N.smoothstep(deep + 0.04, deep - 0.04, ratio), 1.4))
    shine = N.smoothstep(0.4, 0.6, gauss(N.smoothstep(sheen - 0.04, sheen + 0.04, ratio), 1.0))
    # the panel's light level (a night scene keeps dark hair), never brighter than the design
    level = float(np.clip(top / max(Llit, 1e-3), 0.55, 1.3)) if Llit > 0.05 else 1.0
    base = np.clip(lit * level, 0, 1)
    dark_hair = N.smoothstep(0.12, 0.04, Llit)
    # black hair is painted as a cool dark grey-blue, with the shadow darker still and a clear cool sheen
    base = base + HAIR_FLOOR * np.clip(1.0 - base / (2 * HAIR_FLOOR), 0, 1) ** 2
    base = base * (1 - dark_hair) + np.array(HAIR_BLACK, np.float32) * dark_hair
    col = base * (1 - shade[..., None] * (1 - np.array(HAIR_SHADOW, np.float32)))
    col = col * (1 - darker[..., None] * (1 - np.array(HAIR_DEEP, np.float32) / np.array(HAIR_SHADOW, np.float32)))
    sheen_col = np.array(HAIR_SHEEN, np.float32) * dark_hair + 1.0 * (1 - dark_hair)
    col = col + (sheen_col - col) * shine[..., None] * (0.28 + 0.2 * dark_hair)
    # the drawing's strand texture, clipped so it reads as strands, not noise
    fine = np.clip(L / np.maximum(gauss(L, 2.0), 1e-3), 1 - detail, 1 + detail)
    col = np.clip(col * fine[..., None], 0, 1)
    # coloured hair: the drawing's own light and strands, recoloured to the design, blended over the cel
    k = keep_light * (1.0 - dark_hair)
    if k > 0:
        tone = base * np.clip(gauss(L, 0.7) / max(top, 1e-3), 0.25, 1.35)[..., None]
        col = np.clip(col * (1 - k) + tone * k, 0, 1)
    wgt = N.smoothstep(0.3, 0.7, gauss(wgt, 0.8))
    out = rgb * (1 - wgt[..., None]) + col * wgt[..., None]
    return out.astype(np.float32), wgt.astype(np.float32)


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


# Ink per camera distance, as a manhwa artist inks: a close-up gets a bolder, confident line and no
# short scratchy hatch marks (strokes smaller than cast_detail of the panel are dropped); a wide shot
# keeps a firm line and the small shaping marks a figure needs at that size.
# Weights are kept light: the reference panels draw a fine, even line and let the colour carry the rest.
SHOT_INK = {"close": {"weight": 1.1, "cast_detail": 0.00004},
            "medium": {"weight": 1.0, "cast_detail": 0.00002},
            "wide": {"weight": 0.95, "cast_detail": 0.00001}}


def shot_ink(shot, base_weight=0.85):
    """(weight, cast_detail) for a shot kind ("close", "medium", "wide"; anything else: medium)."""
    o = SHOT_INK.get(shot or "medium", SHOT_INK["medium"])
    return base_weight * o["weight"], o["cast_detail"]


# Art rules from the target manhwa (round 16): spotted blacks, form shading on figures, depth on sets.
# Each is the same rule for every panel; strengths are shares, not per-character numbers.

def spot_blacks(rgb, albedo, cast, light=None, skin=None, dark=0.16, share=0.8, min_area=0.0015, solid=0.32,
                soften=0.015, min_lit=0.005):
    """Spotted blacks: manhwa artists fill the shadow side of black hair and black clothes with solid
    black (a hint of the material's hue), and keep only the clearly lit planes as dark grey shapes. Where
    the design colour (Blender's flat-colour render) is dark, the darker `share` of that area becomes
    solid, and only lit planes bigger than `min_lit` of the panel stay grey. The light is read from `light` (Blender's shaded render: clean 3D form, so the shapes follow
    the body) or else the drawing, smoothed (`soften` of the panel size) so the blacks are a few big,
    simple shapes; specks are dropped. Skin is never filled, however dark.
    Returns (rgb, solid mask)."""
    if albedo is None or cast is None:
        return rgb, np.zeros(rgb.shape[:2], np.float32)
    on = np.clip(cast, 0, 1) > 0.5
    material = (N.luminance(albedo) < dark) & on
    if skin is not None:
        material &= gauss(np.clip(skin, 0, 1), 2.0) < 0.2
    if material.sum() < 50:
        return rgb, np.zeros(rgb.shape[:2], np.float32)
    src = light if light is not None and light.shape[:2] == rgb.shape[:2] else rgb
    lum = N.luminance(gauss(src, max(1.5, soften * min(rgb.shape[:2]))))
    cut = float(np.percentile(lum[material], share * 100))
    m = (material & (lum <= cut)).astype(np.float32)
    m = gauss(m, max(1.5, 0.006 * min(rgb.shape[:2]))) > 0.5  # round, simple shapes
    area = max(12, int(min_area * m.size))
    m = drop_small(m.astype(np.float32), area) > 0.5
    # only big lit planes stay grey (a shoulder, the chest facing the light); small lit holes are filled
    lit = drop_small((material & ~m).astype(np.float32), max(area, int(min_lit * m.size))) > 0.5
    m = gauss((material & ~lit).astype(np.float32), 0.7) * material
    fill = rgb * solid  # near black, keeps a trace of the hue (blue-black hair, warm black cloth)
    out = rgb * (1 - m[..., None]) + fill * m[..., None]
    return out.astype(np.float32), m.astype(np.float32)


def form_shading(rgb, cast, skin=None, rim=0.14, fall=0.07, tint=(0.86, 0.85, 0.95)):
    """Volume on figures as a colourist airbrushes it: a soft, slightly cool shade around the inside of
    each figure's silhouette (forms turn away from the light at their edges) and a gentle fall-off
    toward the feet. Skin gets half, so its chosen tones stay close."""
    if cast is None:
        return rgb
    c = np.clip(cast, 0, 1)
    if c.max() < 0.5:
        return rgb
    ys, xs = np.nonzero(c > 0.5)
    size = max(ys.max() - ys.min(), xs.max() - xs.min(), 8)
    inner = np.clip(gauss(c, max(1.5, size * 0.025)), 0, 1)
    edge = (1 - N.smoothstep(0.5, 0.97, inner)) * c
    t = np.clip((np.arange(rgb.shape[0], dtype=np.float32) - ys.min()) / max(1, ys.max() - ys.min()), 0, 1)
    shade = rim * edge + fall * t[:, None] * c
    if skin is not None:
        shade = shade * (1 - 0.5 * np.clip(skin, 0, 1))
    mul = 1 - shade[..., None] * (1 - np.array(tint, np.float32))
    mul = mul - shade[..., None] * 0.35
    return np.clip(rgb * mul, 0, 1).astype(np.float32)


def set_depth(rgb, cast=None, top=0.1, corner=0.06):
    """Depth on the set as the target backgrounds have it: a gradient that deepens toward the top of the
    panel (skies and ceilings darken away from the horizon) and soft corners that hold the eye in the
    panel. Figures are left alone."""
    h, w = rgb.shape[:2]
    y = np.linspace(0, 1, h, dtype=np.float32)[:, None]
    x = np.linspace(-1, 1, w, dtype=np.float32)[None, :]
    yy = np.linspace(-1, 1, h, dtype=np.float32)[:, None]
    mul = (1 - top * (1 - y) ** 2) * (1 - corner * np.clip((x * x + yy * yy - 0.6) / 1.4, 0, 1))
    if cast is not None:
        m = np.clip(gauss(np.clip(cast, 0, 1), 1.5), 0, 1)
        mul = mul * (1 - m) + m
    return np.clip(rgb * mul[..., None], 0, 1).astype(np.float32)


# Drawn hair (round 16): the 3D hair only gives the shape. Inside it, hair is drawn as a manhwa artist
# draws it: strands flow from the crown, shadow clumps end in points, a glossy band of streaks rings
# the skull on the lit side, and a few fine strand lines go on the ink layer.

def _sample(a, y, x):
    h, w = a.shape[:2]
    return a[np.clip(np.rint(y).astype(np.int64), 0, h - 1), np.clip(np.rint(x).astype(np.int64), 0, w - 1)]


def hair_flow(shape, crown, up, radius, fall=0.8):
    """Unit flow vectors (dy, dx) per pixel: away from the crown, bending downward (away from `up`, the
    head's up direction in the image) the further the hair is from the crown, as hair falls."""
    h, w = shape
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    dy, dx = yy - crown[0], xx - crown[1]
    d = np.sqrt(dy * dy + dx * dx) + 1e-3
    dy, dx = dy / d, dx / d
    g = np.clip(d / max(radius, 1.0) - 0.6, 0, 2.0)[..., None] * fall
    v = np.stack([dy, dx], -1) - np.array(up, np.float32)[None, None] * g
    v /= np.linalg.norm(v, axis=-1, keepdims=True) + 1e-6
    return v.astype(np.float32), d


def lic(flow, noise, length):
    """Line-integral convolution: the noise averaged along the flow, both ways: strand texture."""
    h, w = noise.shape
    y0, x0 = np.mgrid[0:h, 0:w].astype(np.float32)
    acc = noise.astype(np.float32).copy()
    n = 1
    for sign in (1.0, -1.0):
        y, x = y0.copy(), x0.copy()
        for _ in range(int(length)):
            v = _sample(flow, y, x)
            y += sign * v[..., 0]
            x += sign * v[..., 1]
            acc += _sample(noise, y, x)
            n += 1
    return acc / n


def light_direction(light, mask):
    """Where the light comes from in the image, as a unit (dy, dx): the brightness-weighted centre of the
    figure against its plain centre (Blender's render is lit consistently; noise averages out). Falls back
    to upper left."""
    if light is None or mask is None:
        return np.array([-0.7, -0.7], np.float32) / np.float32(math.sqrt(0.98))
    m = np.clip(mask, 0, 1)
    if m.sum() < 50:
        return np.array([-0.7, -0.7], np.float32) / np.float32(math.sqrt(0.98))
    L = N.luminance(light) * m
    ys, xs = np.mgrid[0:m.shape[0], 0:m.shape[1]].astype(np.float32)
    c = np.array([(ys * m).sum() / m.sum(), (xs * m).sum() / m.sum()])
    b = np.array([(ys * L).sum() / max(L.sum(), 1e-6), (xs * L).sum() / max(L.sum(), 1e-6)])
    d = b - c
    n = float(np.linalg.norm(d))
    if n < 0.5:
        return np.array([-1.0, 0.0], np.float32)
    return (d / n).astype(np.float32)


def stroke(canvas, pts, width):
    """A tapered stroke along points (y, x): thin at both ends, `width` px at the middle; soft edge."""
    n = len(pts)
    if n < 3:
        return
    h, w = canvas.shape
    for i, (y, x) in enumerate(pts):
        t = i / (n - 1)
        r = max(0.35, width * 0.5 * math.sin(math.pi * t) ** 0.7)
        y0, y1 = max(0, int(y - r - 1)), min(h, int(y + r + 2))
        x0, x1 = max(0, int(x - r - 1)), min(w, int(x + r + 2))
        if y0 >= y1 or x0 >= x1:
            continue
        yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
        d = np.sqrt((yy - y) ** 2 + (xx - x) ** 2)
        canvas[y0:y1, x0:x1] = np.maximum(canvas[y0:y1, x0:x1], np.clip(r + 0.5 - d, 0, 1))


def strands(region, flow, dist, radius, rng, count, width, reach=(0.15, 0.5)):
    """`count` strand lines traced along the flow inside the hair, from seeds away from the crown, each
    of a different length (`reach`, shares of the head size) and width, so they read as drawn strands,
    not stripes."""
    out = np.zeros(region.shape, np.float32)
    inside = region > 0.5
    ys, xs = np.nonzero(inside & (dist > radius * 0.35))
    if len(ys) == 0:
        return out
    pick = rng.choice(len(ys), size=min(count, len(ys)), replace=False)
    step = max(1.0, radius / 60.0)
    for k in pick:
        line = []
        half = radius * rng.uniform(*reach) / 2
        for sign in (-1.0, 1.0):
            y, x = float(ys[k]), float(xs[k])
            part = []
            for _ in range(int(half / step)):
                v = flow[int(np.clip(round(y), 0, flow.shape[0] - 1)), int(np.clip(round(x), 0, flow.shape[1] - 1))]
                y += sign * step * float(v[0])
                x += sign * step * float(v[1])
                iy, ix = int(round(y)), int(round(x))
                if not (0 <= iy < region.shape[0] and 0 <= ix < region.shape[1]) or region[iy, ix] < 0.5:
                    break
                part.append((y, x))
            line = part[::-1] + [(float(ys[k]), float(xs[k]))] + line if sign < 0 else line + part
        stroke(out, line, width * rng.uniform(0.6, 1.4))
    return out


def wedge(canvas, pts, width):
    """A lock of hair along points (y, x): `width` px at the root, tapering to a sharp point."""
    n = len(pts)
    if n < 2:
        return
    h, w = canvas.shape
    for i, (y, x) in enumerate(pts):
        t = i / (n - 1)
        r = max(0.3, width * 0.5 * (1 - t) ** 0.85)
        y0, y1 = max(0, int(y - r - 1)), min(h, int(y + r + 2))
        x0, x1 = max(0, int(x - r - 1)), min(w, int(x + r + 2))
        if y0 >= y1 or x0 >= x1:
            continue
        yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
        d = np.sqrt((yy - y) ** 2 + (xx - x) ** 2)
        canvas[y0:y1, x0:x1] = np.maximum(canvas[y0:y1, x0:x1], np.clip(r + 0.5 - d, 0, 1))


def hair_locks(region, flow, radius, rng, reach=(0.14, 0.42), root=(0.07, 0.15), stray=0.18, skin=None,
               over_skin=0.12, head=None, up=None, low=0.35):
    """The hair's outline as an artist draws it: pointed locks grow out of the shape wherever the hair
    flows outward (the tips, and bangs falling over the forehead), each following the flow and ending
    in a point; a share are thin stray strands. Over skin (`skin` mask) a lock runs at most `over_skin`
    of the head size, so bangs touch the forehead but never cover the eyes. Returns the locks' alpha."""
    out = np.zeros(region.shape, np.float32)
    soft = gauss(np.clip(region, 0, 1), 2.0)
    edge = (region > 0.5) & (soft < 0.8)
    ys, xs = np.nonzero(edge)
    if len(ys) == 0:
        return out
    gy, gx = np.gradient(soft)
    gap = max(2.0, radius / 9.0)
    order = rng.permutation(len(ys))
    taken = []
    for k in order:
        y, x = float(ys[k]), float(xs[k])
        if any((y - a) ** 2 + (x - b) ** 2 < gap * gap for a, b in taken):
            continue
        taken.append((y, x))
        o = -np.array([gy[ys[k], xs[k]], gx[ys[k], xs[k]]], np.float32)
        on = float(np.linalg.norm(o))
        if on < 1e-6:
            continue
        o /= on
        v = flow[ys[k], xs[k]]
        out_ward = float(v[0] * o[0] + v[1] * o[1])
        if out_ward < 0.15:
            continue
        thin = rng.random() < stray
        length = radius * rng.uniform(*reach) * (0.6 + 0.6 * out_ward) * (1.3 if thin else 1.0)
        if head is not None and up is not None and (y - head[0]) * up[0] + (x - head[1]) * up[1] < 0:
            length *= low  # rooted below the eyes (beside the ears, at the nape): short tips, not hanging locks
        width = radius * (0.022 if thin else rng.uniform(*root))
        py, px = y - o[0] * radius * 0.06, x - o[1] * radius * 0.06
        pts = [(py, px)]
        step = max(0.8, radius / 80.0)
        bend = rng.uniform(-0.25, 0.25)
        on_skin = 0.0
        for _ in range(int(length / step)):
            vy, vx = flow[int(np.clip(round(py), 0, flow.shape[0] - 1)), int(np.clip(round(px), 0, flow.shape[1] - 1))]
            vy, vx = vy - bend * vx, vx + bend * vy  # a slight curl, different per lock
            nrm = math.hypot(vy, vx) + 1e-6
            py += step * vy / nrm
            px += step * vx / nrm
            if not (0 <= py < region.shape[0] - 1 and 0 <= px < region.shape[1] - 1):
                break
            if skin is not None and skin[int(py), int(px)] > 0.5:
                on_skin += step
                if on_skin > over_skin * radius:
                    break
            pts.append((py, px))
        wedge(out, pts, width)
    return out


def forelocks(region, head, up, span, radius, rng, count, skin=None, width=(0.06, 0.09), reach=(0.18, 0.27)):
    """Locks that fall from the hairline over the forehead (`count` of them), as the design's loose
    strands. The hairline is where the hair's edge has skin just below it (`skin` mask); each lock
    falls down the face with a slight curve and ends in a point a share (`reach`) of the face's
    length below the hairline: about a third of the face is the forehead, so they stop above the
    brows and the eyes stay clear. Without a skin mask nothing is drawn."""
    out = np.zeros(region.shape, np.float32)
    if count <= 0 or skin is None:
        return out
    up = np.asarray(up, np.float32)
    side = np.array([-up[1], up[0]], np.float32)
    soft = gauss(np.clip(region, 0, 1), 1.5)
    ys, xs = np.nonzero((soft > 0.45) & (soft < 0.85))
    if len(ys) == 0:
        return out
    across = (ys - head[0]) * side[0] + (xs - head[1]) * side[1]
    probe = max(2.0, radius * 0.08)
    by = np.clip(np.round(ys - up[0] * probe).astype(int), 0, region.shape[0] - 1)
    bx = np.clip(np.round(xs - up[1] * probe).astype(int), 0, region.shape[1] - 1)
    idx = np.nonzero((np.abs(across) < radius * 0.45) & (skin[by, bx] > 0.5))[0]
    if len(idx) == 0:
        return out
    idx = idx[np.argsort(across[idx])]
    picks = [idx[min(len(idx) - 1, int((k + rng.uniform(0.2, 0.8)) * len(idx) / count))] for k in range(count)]
    step = max(0.8, radius / 80.0)
    for k in picks:
        y, x = float(ys[k]), float(xs[k])
        # the face's length below this point of the hairline: skin straight down to the chin
        face, fy, fx = 0.0, y - up[0] * probe, x - up[1] * probe
        while face < radius * 2.5:
            iy, ix = int(round(fy)), int(round(fx))
            if not (0 <= iy < region.shape[0] and 0 <= ix < region.shape[1]) or skin[iy, ix] < 0.5:
                break
            face += step
            fy -= up[0] * step
            fx -= up[1] * step
        if face < span * 0.5:  # not a forehead (an ear, the neck, a sliver of skin)
            continue
        length = face * rng.uniform(*reach) + radius * 0.08
        y, x = y + up[0] * radius * 0.08, x + up[1] * radius * 0.08  # rooted inside the hair
        lean = rng.uniform(-0.45, 0.45)
        curl = rng.uniform(-0.6, 0.6)
        pts = [(y, x)]
        n = int(length / step)
        for i in range(n):
            t = i / max(n - 1, 1)
            d = -up + side * (lean + curl * t)
            d /= np.linalg.norm(d) + 1e-6
            y += step * d[0]
            x += step * d[1]
            if not (0 <= y < region.shape[0] - 1 and 0 <= x < region.shape[1] - 1):
                break
            pts.append((y, x))
        wedge(out, pts, radius * rng.uniform(*width))
    return out


# How the drawn hair treats each look (see the character spec's hair.look): forelocks over the forehead,
# how long the outline locks reach, and how many are thin stray strands.
HAIR_LOOK_DRAW = {
    "strands": {"forelocks": 3, "stray": 0.18, "reach": (0.14, 0.42)},
    "fringe": {"forelocks": 7, "stray": 0.12, "reach": (0.14, 0.42)},
    "slicked": {"forelocks": 0, "stray": 0.1, "reach": (0.08, 0.25)},
    "messy": {"forelocks": 2, "stray": 0.35, "reach": (0.18, 0.5)},
}


def hair_draw(rgb, region, lit, head, mouth, light_dir=None, seed=0, shadow=0.42, ring=(0.28, 0.72),
              density=1.0, locks=True, skin=None, look=None):
    """Repaint a character's hair `region` (0..1) in its design colour `lit`, drawn: the head is read
    as a sphere lit from `light_dir` (dy, dx; see light_direction) and from above, the shadow edge
    is broken along the strands into pointed clumps, a glossy band of streaks rings the skull on the
    lit side, and tapered strands follow the flow: on dark hair they are painted as light streaks (as
    manhwa paints black hair), on lighter hair they are ink lines (returned as an ink alpha, for the
    Lines layer).
    `head` and `mouth` are (y, x) pixels: they give the crown, the head's up direction and its size,
    for any head angle. Returns (rgb, strand ink alpha)."""
    reg = np.clip(region, 0, 1)
    if reg.max() < 0.5 or head is None or mouth is None:
        return rgb, np.zeros(rgb.shape[:2], np.float32)
    hy, hx = head
    my, mx = mouth
    up = np.array([hy - my, hx - mx], np.float32)
    span = float(np.linalg.norm(up))
    if span < 2:
        return rgb, np.zeros(rgb.shape[:2], np.float32)
    up /= span
    radius = span * 1.45
    crown = (hy + up[0] * radius * 0.75, hx + up[1] * radius * 0.75)
    ys, xs = np.nonzero(reg > 0.5)
    if len(ys) < 20:
        return rgb, np.zeros(rgb.shape[:2], np.float32)
    pad = int(radius * 0.5) + 4  # room for locks growing out of the shape
    y0, y1 = max(0, ys.min() - pad), min(rgb.shape[0], ys.max() + pad + 1)
    x0, x1 = max(0, xs.min() - pad), min(rgb.shape[1], xs.max() + pad + 1)
    sub = (slice(y0, y1), slice(x0, x1))
    r = reg[sub]
    flow, dist = hair_flow(r.shape, (crown[0] - y0, crown[1] - x0), up, radius)
    rng = np.random.default_rng(seed)
    shape = r
    how = HAIR_LOOK_DRAW.get(look or "", {"forelocks": 0, "stray": 0.18, "reach": (0.14, 0.42)})
    # hair that ends around the ears is short: its low edge gets short tips; hair hanging well past the
    # chin line keeps full locks all the way down
    lowest = float(((ys - hy) * up[0] + (xs - hx) * up[1]).min())
    low = 1.0 if lowest < -span * 0.6 else 0.35
    if locks:
        sk = None if skin is None else skin[sub]
        r = np.maximum(r, hair_locks(r, flow, radius, rng, reach=how["reach"], stray=how["stray"], skin=sk,
                                       head=(hy - y0, hx - x0), up=up, low=low))
        r = np.maximum(r, forelocks(shape, (hy - y0, hx - x0), up, span, radius, rng, how["forelocks"], skin=sk))
    grain = max(1.0, radius / 30.0)
    noise = gauss(rng.random(r.shape).astype(np.float32), grain * 0.6)
    noise = (noise - noise.mean()) / (noise.std() + 1e-6)
    tex = lic(flow, noise, max(6, radius * 0.45))
    tex = (tex - tex.mean()) / (tex.std() + 1e-6)
    # sphere light: the hair's outward direction from the head centre against the light and the up
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    ny, nx = (yy - hy) / radius, (xx - hx) / radius
    nl = np.sqrt(ny * ny + nx * nx) + 1e-6
    ny, nx = ny / np.maximum(nl, 1.0), nx / np.maximum(nl, 1.0)
    ld = np.array([-0.7, -0.7], np.float32) if light_dir is None else np.asarray(light_dir, np.float32)
    lum = 0.5 + 0.45 * (ny * ld[0] + nx * ld[1]) + 0.3 * (ny * up[0] + nx * up[1])
    lum = np.clip(lum, 0, 1)
    t = lum + 0.2 * tex
    sh = N.smoothstep(shadow + 0.03, shadow - 0.03, t)
    deep = N.smoothstep(shadow * 0.5 + 0.03, shadow * 0.5 - 0.03, t)
    d = dist / radius
    band = N.smoothstep(ring[0], ring[0] + 0.07, d) * N.smoothstep(ring[1], ring[1] - 0.07, d)
    shine = band * N.smoothstep(0.5, 0.7, lum) * N.smoothstep(0.2, 0.9, tex)
    shine = N.smoothstep(0.3, 0.5, shine)
    lit = np.maximum(np.array(lit, np.float32), 0.0)
    Llit = float(N.luminance(lit[None])[0])
    dark_hair = N.smoothstep(0.12, 0.04, Llit)
    # the panel's light level, as the drawing shows it (grey hair reads light grey in daylight)
    seen = N.luminance(rgb[sub])[shape > 0.5]
    level = float(np.clip(np.percentile(seen, 75) / max(Llit, 1e-3), 0.55, 1.7)) if Llit > 0.05 and len(seen) else 1.0
    lit = np.clip(lit * level, 0, 1)
    base = lit + HAIR_FLOOR * np.clip(1.0 - lit / (2 * HAIR_FLOOR), 0, 1) ** 2
    base = base * (1 - dark_hair) + np.array(HAIR_INK, np.float32) * dark_hair
    col = np.broadcast_to(base, r.shape + (3,)).astype(np.float32)
    col = col * (1 - sh[..., None] * (1 - np.array(HAIR_SHADOW, np.float32)))
    col = col * (1 - deep[..., None] * (1 - np.array(HAIR_DEEP, np.float32) / np.array(HAIR_SHADOW, np.float32)))
    sheen_col = np.array(HAIR_SHEEN, np.float32) * dark_hair + np.minimum(1.0, base * 1.45 + 0.12) * (1 - dark_hair)
    col = col + (sheen_col - col) * (shine * 0.85)[..., None]
    inner = N.smoothstep(0.5, 0.95, gauss(r, max(1.0, grain)))
    area = float((r > 0.5).sum()) / (radius * radius)
    # fewer strands on small heads: at a distance hair reads as a shape, not as strands
    count = int(max(2, 22 * area * density * min(1.0, radius / 80.0)))
    lines = strands(r * inner, flow, dist, radius, rng, count, width=max(1.0, radius / 70.0)) * inner
    if dark_hair > 0.5:  # light streaks in the colour, brightest where the light falls
        streak = lines * (0.35 + 0.5 * N.smoothstep(0.35, 0.75, lum))
        col = col + (sheen_col - col) * (streak * 0.7)[..., None]
        lines = lines * 0
    # the locks' outline on the Lines layer, where they leave the 3D shape (its own outline is inked already)
    gy, gx = np.gradient(gauss(r, 0.7))
    rim = np.clip(np.hypot(gy, gx) * 2.2, 0, 1) * (1 - N.smoothstep(0.3, 0.7, gauss(shape, 1.0)))
    out = rgb.copy()
    w = r[..., None]
    out[sub] = rgb[sub] * (1 - w) + col * w
    ink = np.zeros(rgb.shape[:2], np.float32)
    ink[sub] = np.maximum(lines * 0.9, rim)
    return out.astype(np.float32), ink


# ---------------------------------------------------------------- flats seeds (for Krita's Colorize Mask)
SEED_STEP = 16      # seed map values: colour i -> (i + 1) * 16, background -> 255 (robust to 8-bit rounding)
SEED_BACKGROUND = 255


def _erode(m, r):
    m = m.copy()
    for _ in range(int(r)):
        e = m.copy()
        e[1:, :] &= m[:-1, :]
        e[:-1, :] &= m[1:, :]
        e[:, 1:] &= m[:, :-1]
        e[:, :-1] &= m[:, 1:]
        e[0, :] = e[-1, :] = False
        e[:, 0] = e[:, -1] = False
        m = e
    return m


def flat_seeds(albedo, cast, lines, max_colours=14, inset=5, min_share=0.0006, levels=6):
    """Seeds for Krita's Colorize Mask, as an artist scribbles them: a stroke of each flat colour well
    inside its region of the characters (albedo: HxWx3 0..1, one colour per material; cast, lines: HxW
    0..1). Returns (seed map HxW uint8: colour i at (i + 1) * SEED_STEP, background SEED_BACKGROUND,
    else 0; [[r, g, b] 0..255 per colour])."""
    a8 = np.clip(np.asarray(albedo, np.float32)[..., :3] * 255 + 0.5, 0, 255).astype(np.int32)
    inside = np.asarray(cast) > 0.5
    free = inside & ~(np.asarray(lines) > 0.35)
    q = a8 * levels // 256
    key = q[..., 0] * levels * levels + q[..., 1] * levels + q[..., 2]
    area = max(1, int(inside.sum()))
    seed = np.zeros(inside.shape, np.uint8)
    colours = []
    if free.any():
        vals, counts = np.unique(key[free], return_counts=True)
        for i in np.argsort(-counts):
            if len(colours) >= max_colours or counts[i] < min_share * area:
                break
            region = free & (key == vals[i])
            # small features (eyes, brows, lips) get a thin inset so their seed survives
            core = _erode(region, inset if counts[i] > 0.02 * area else 2)
            if core.sum() < 6:
                continue
            colours.append([int(c) for c in np.median(a8[region], axis=0)])
            seed[core] = len(colours) * SEED_STEP
    seed[_erode(~inside, 3)] = SEED_BACKGROUND
    return seed, colours
