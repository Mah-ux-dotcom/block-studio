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


DARK_LIT = np.array([0.15, 0.15, 0.175], np.float32)   # added to black albedo in the light
DARK_SHADOW = 0.42                                    # its shadow: a clear step darker


FORM_TONE = 0.85      # light above this share of full light is lit; between it and the shadow line,
                      # a light "form" tone that turns the masses (pecs, delts, lats, the ab column)
FORM_STRENGTH = 0.38  # how far the form tone goes from lit toward the shadow colour


def manhwa_colour(lit, albedo, mask, threshold=0.5, shot="medium"):
    """Cel-shaded characters (flat colour, a light form tone, a tinted shadow, highlight) over a
    blurred room. Three steps rather than two: a two-tone cut throws away the roundness of muscles
    and leaves blotches where the shadow line follows small dents; the light is smoothed so the steps
    follow the big forms, and the form tone shows how each mass turns away from the light."""
    k = _scale(mask.shape)
    s = shade(lit, albedo, mask, 2.2 * k)
    lit_part = smoothstep(threshold - 0.03, threshold + 0.03, s)[..., None]
    full = smoothstep(FORM_TONE - 0.04, FORM_TONE + 0.04, s)[..., None]
    # black and near-black materials (clothes, hair, leather) are painted as a dark cool grey in the
    # light with a hard, much darker shadow step, as manhwa colourists do: a flat black hides the form,
    # and the artist then has a featureless blob to draw over
    dark = smoothstep(0.25, 0.05, luminance(albedo))[..., None]
    base = np.clip(albedo * 1.04 + DARK_LIT * dark, 0, 1)
    mul = SHADOW_TINT * (1 - dark) + DARK_SHADOW * dark
    shadow = base * mul
    form = base * (1 - (1 - SHADOW_TINT) * FORM_STRENGTH) * (1 - dark) + base * dark
    col = shadow + (form - shadow) * lit_part
    col = col + (base - col) * full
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


def line_distance_weight(depth):
    """Ink weight factor by distance from the camera (metres). Manhwa line art keeps a near-constant
    weight on the page: a figure across the room is still drawn with a firm line (0.85 of the base),
    a face in close-up only a little heavier (up to 1.35). Shapes stay readable at any distance."""
    import numpy as np
    return np.clip((3.0 / np.maximum(depth, 0.3)) ** 0.3, 0.85, 1.35)


def keep_detail_stroke(x, y, width, height, min_frac=0.018):
    """Level of detail for a character's inner lines (creases, material edges): keep a stroke only if it is
    long enough on screen (min_frac of the frame's long side). Body-shaping lines (sleeve hems, collar,
    belt, the arm against the torso) are long at any distance and stay; a distant face's eye and lip
    strokes are a few pixels long and drop out, so they never smear into specks. In a close-up the same
    face lines are long and are kept."""
    import numpy as np
    x, y = np.asarray(x, float), np.asarray(y, float)
    if len(x) < 2:
        return False
    length = float(np.hypot(np.diff(x), np.diff(y)).sum())
    return length >= min_frac * max(width, height)


# ---------------------------------------------------------------- the sketch layer
# What an artist draws first, before inking: the figure's construction (a head circle, the spine's
# line of action, the shoulder and hip lines, the limbs as lines with joint dots) and loose, light
# pencil lines over the 3D line art. It goes under the ink as its own layer, so characters and fights
# are drawn over it in Krita or Clip Studio and the 3D lines can be switched off.

SKETCH_COLOUR = (0.27, 0.45, 0.8)   # the blue pencil artists sketch in (it drops out when inking)

# the figure's construction from MPFB-named bones (rig_logic gives imports the same names): chains of
# joints, drawn as one line each
FIGURE_CHAINS = (
    ("root", "spine05", "spine04", "spine03", "spine02", "spine01", "neck01", "head"),   # line of action
    ("clavicle.L", "upperarm01.L", "lowerarm01.L", "wrist.L"),
    ("clavicle.R", "upperarm01.R", "lowerarm01.R", "wrist.R"),
    ("upperleg01.L", "lowerleg01.L", "foot.L"),
    ("upperleg01.R", "lowerleg01.R", "foot.R"),
)
FIGURE_BARS = (("upperarm01.L", "upperarm01.R"), ("upperleg01.L", "upperleg01.R"))   # shoulder, hip lines


def _warp(cov, amp, scale, seed):
    """The coverage moved by a smooth random field (a hand's wobble), in pixels."""
    h, w = cov.shape
    rng = np.random.default_rng(seed)
    gh, gw = max(2, int(h / scale) + 2), max(2, int(w / scale) + 2)
    fields = []
    for _ in range(2):
        g = rng.normal(0, amp, (gh, gw)).astype(np.float32)
        yy = np.linspace(0, gh - 1.001, h)
        xx = np.linspace(0, gw - 1.001, w)
        y0, x0 = yy.astype(int), xx.astype(int)
        fy, fx = (yy - y0)[:, None], (xx - x0)[None, :]
        f = (g[y0][:, x0] * (1 - fy) * (1 - fx) + g[y0 + 1][:, x0] * fy * (1 - fx) +
             g[y0][:, x0 + 1] * (1 - fy) * fx + g[y0 + 1][:, x0 + 1] * fy * fx)
        fields.append(f)
    yy, xx = np.mgrid[0:h, 0:w]
    sy = np.clip(np.round(yy + fields[0]).astype(int), 0, h - 1)
    sx = np.clip(np.round(xx + fields[1]).astype(int), 0, w - 1)
    return cov[sy, sx]


def pencil(lines_cov, seed=7, k=1.0):
    """Loose pencil lines from the ink coverage: two light passes, each wobbled a little differently,
    so they read as searched-for lines rather than a copy of the ink. Returns coverage 0..1."""
    cov = np.asarray(lines_cov, np.float32)
    thin = blur(cov, 0.6 * k) * 0.9
    a = _warp(thin, 1.4 * k, 90 * k, seed)
    b = _warp(thin, 1.8 * k, 60 * k, seed + 1)
    return np.clip(np.maximum(a * 0.7, b * 0.5), 0, 1)


def construction(figures, h, w, k=1.0):
    """The figures' construction lines. figures: [{"joints": {bone: (x, y)} in pixels, "head": (x, y,
    radius) or None}]. Returns coverage 0..1."""
    strokes = []
    r = 1.1 * k
    for fig in figures:
        J = fig.get("joints") or {}
        for chain in FIGURE_CHAINS:
            pts = [J[n] for n in chain if n in J]
            if len(pts) >= 2:
                strokes.append((np.array(pts, np.float32), np.full(len(pts), r, np.float32)))
        for a, b in FIGURE_BARS:
            if a in J and b in J:
                strokes.append((np.array([J[a], J[b]], np.float32), np.full(2, r, np.float32)))
        for n in ("upperarm01.L", "upperarm01.R", "lowerarm01.L", "lowerarm01.R", "lowerleg01.L", "lowerleg01.R",
                  "upperleg01.L", "upperleg01.R"):
            if n in J:   # joint dots: shoulders, elbows, hips, knees
                x, y = J[n]
                strokes.append((np.array([[x, y], [x + 0.01, y]], np.float32), np.full(2, 3.0 * k, np.float32)))
        hd = fig.get("head")
        if hd:
            cx, cy, rad = hd
            t = np.linspace(0, 2 * np.pi, 48)
            circle = np.c_[cx + rad * np.cos(t), cy + rad * 1.15 * np.sin(t)]
            strokes.append((circle.astype(np.float32), np.full(len(circle), r, np.float32)))
            # the face's centre line and eye line
            strokes.append((np.array([[cx, cy - rad * 1.15], [cx, cy + rad * 1.15]], np.float32), np.full(2, 0.7 * k, np.float32)))
            strokes.append((np.array([[cx - rad, cy], [cx + rad, cy]], np.float32), np.full(2, 0.7 * k, np.float32)))
    return draw_strokes(h, w, strokes) if strokes else np.zeros((h, w), np.float32)


def sketch_layer(lines_cov, figures, seed=7, k=1.0):
    """RGBA sketch: blue pencil over the 3D lines plus the figures' construction (stronger)."""
    h, w = np.asarray(lines_cov).shape
    cov = np.maximum(pencil(lines_cov, seed, k) * 0.55, construction(figures, h, w, k) * 0.85)
    out = np.zeros((h, w, 4), np.float32)
    out[..., :3] = SKETCH_COLOUR
    out[..., 3] = cov
    return out


def split_lines(lines_rgba, mask, grow_px):
    """(character lines, background lines) from the full line art and the characters' mask."""
    lines_rgba = np.asarray(lines_rgba, np.float32)
    near = line_mask(mask, grow_px)
    ch = lines_rgba.copy()
    bg = lines_rgba.copy()
    ch[..., 3] *= near
    bg[..., 3] *= 1 - near
    return ch, bg


DRAW_SHADOW = (0.10, 0.10, 0.14)   # ink grey of the drawn shadow shapes
# edges on the form pass (lamps only; light / the figure's 85th percentile): the shadow side sits
# near 0.05-0.15, the lit side 0.3-1, so the terminator is about 0.2 and the turning tone below 0.4
CLAY_SHADOW = 0.2
CLAY_TONE = 0.4


def shade_clay(clay, mask, sigma=0.8):
    """Light on each pixel from the form pass (the figure rendered in plain grey, linear float light,
    unclipped): ~1.0 fully lit, ~0 in shadow. Independent of the surface colour, unlike shade()."""
    s = luminance(np.maximum(clay, 0))
    s = blur(s, sigma) if sigma > 0 else s
    sel = mask > 0.5
    pick = s[sel] if sel.sum() >= 200 else s.ravel()
    ref = float(np.percentile(pick, 85)) if pick.size else 1.0
    return s / max(ref, 1e-4)


ACCENT_SPAN = 10.0     # px at 1280: the neighbourhood a form accent is darker than
ACCENT_DIP = (0.02, 0.06)   # how much darker than its neighbourhood (share of full light)


def form_accents(s, mask, k=1.0):
    """Where the bare form dips below the light around it: the groove under a pec, between the ab
    blocks and along the linea alba, the split between deltoid and biceps, the serratus, the edge
    of a shoulder blade. A local high-pass of the form light, kept off the silhouette (where any
    surface turns away and the outline already speaks), smoothed and cut again so the accents come
    out as clean drawn shapes rather than grain. 0..1."""
    m = np.clip(mask, 0, 1)
    around = blur(s * m, ACCENT_SPAN * k) / np.maximum(blur(m, ACCENT_SPAN * k), 1e-3)
    acc = smoothstep(-ACCENT_DIP[0], -ACCENT_DIP[1], s - around)
    acc = acc * (blur(m, 4.0 * k) > 0.97)
    return smoothstep(0.35, 0.65, blur(acc, 1.5 * k))


def form_shadows(lit, albedo, mask, k=1.0, threshold=None, form=None, clay=None):
    """The characters' 3D form as drawn shadow shapes (RGBA, only inside the characters' mask):
    - the shadow side of each mass (mid grey), from the light direction;
    - the turning "form tone" between light and shadow (light grey);
    - with `clay` (the form pass: the figures in plain grey under the shot's light, linear float),
      form accents (form_accents): darker where the surface dips, in the light and, as core shadow,
      in the shadow. This is the anatomy a smooth body has no edges for, read from the 3D form itself,
      so it follows the pose, the camera and the character's own build (a slim clothed lead gets few,
      soft accents; a heavily muscled one gets the pecs, ab blocks and deltoids).
    Without `clay` the light is read from the colour render divided by the albedo (wrong on dark
    materials) and there are no accents."""
    m = np.clip(mask, 0, 1)
    if clay is None:
        threshold = 0.5 if threshold is None else threshold
        form = FORM_TONE if form is None else form
        s = shade(lit, albedo, mask, 2.2 * k)
        acc = np.zeros_like(s)
    else:
        threshold = CLAY_SHADOW if threshold is None else threshold
        form = CLAY_TONE if form is None else form
        fine = shade_clay(clay, mask, 1.2 * k)
        s = blur(fine, 2.2 * k)
        acc = form_accents(fine, mask, k)
    shadow = smoothstep(threshold + 0.03, threshold - 0.03, s)
    tone = np.clip(smoothstep(form + 0.04, form - 0.04, s) - shadow, 0, 1)
    a = (0.5 * shadow + 0.2 * tone + acc * (0.34 * (1 - shadow) + 0.22 * shadow)) * m
    out = np.zeros(mask.shape + (4,), np.float32)
    out[..., 0], out[..., 1], out[..., 2] = DRAW_SHADOW
    out[..., 3] = np.minimum(a, 0.72)
    return out


def drawing_preview(shadows, lines):
    """Paper, the form shadows, then the character lines: the drawn character as an artist sees it."""
    h, w = shadows.shape[:2]
    out = np.ones((h, w, 3), np.float32)
    for layer in (shadows, lines):
        a = layer[..., 3:4]
        out = out * (1 - a) + layer[..., :3] * a
    return out
