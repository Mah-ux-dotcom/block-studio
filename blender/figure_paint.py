"""Inks and colours the comic figure the way an action manhwa page does. Numpy only, no image generation:
every line and patch comes from the passes figure.py renders of the posed body.

  ink     tapered contours that swell on the shadow side, crease lines, muscle strokes with hatching
  colour  flat colour, one hard shadow edge, a deeper second tone, pale highlight patches, a cold rim light
"""
from __future__ import annotations

import numpy as np

import npr_logic as N
from anatomy import STROKES

BODY, HAIR, CLOTH, SHOE, EYE, TEETH = 1, 2, 3, 4, 5, 6
rgb = lambda *c: np.array(c, dtype=np.float32) / 255  # noqa: E731
#            highlight          light              shadow             deep
TONES = {
    "skin": (rgb(255, 232, 210), rgb(234, 186, 154), rgb(168, 106, 98), rgb(96, 50, 60)),
    "hair": (rgb(120, 134, 168), rgb(34, 36, 48), rgb(18, 18, 26), rgb(9, 9, 14)),
    "cloth": (rgb(112, 120, 146), rgb(62, 66, 84), rgb(30, 31, 43), rgb(14, 14, 21)),
    "belt": (rgb(150, 120, 96), rgb(70, 50, 42), rgb(34, 24, 24), rgb(16, 12, 14)),
    "shoe": (rgb(150, 156, 176), rgb(44, 44, 54), rgb(20, 20, 27), rgb(9, 9, 13)),
    "eye": (rgb(255, 255, 255), rgb(240, 240, 238), rgb(176, 176, 190), rgb(120, 116, 134)),
    "teeth": (rgb(255, 255, 255), rgb(247, 243, 234), rgb(226, 218, 220), rgb(184, 172, 180)),
}
INK = rgb(12, 9, 14)
RIM = rgb(150, 196, 255)


def swell(edge, width, reach=8):
    """Grow each edge pixel to its own pen width: edge H x W bool, width H x W in pixels (diameter)."""
    out = np.zeros(edge.shape, dtype=np.float32)
    w = np.where(edge, width / 2, -99).astype(np.float32)
    r = int(min(reach, np.ceil(max(float(w.max()), 0) + 1)))
    h, wd = edge.shape
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            d = float(np.hypot(dx, dy))
            if d > r:
                continue
            a = w[max(0, -dy):h - max(0, dy), max(0, -dx):wd - max(0, dx)]
            b = out[max(0, dy):h - max(0, -dy), max(0, dx):wd - max(0, -dx)]
            np.maximum(b, np.clip(a - d + 0.6, 0, 1), out=b)
    return out


def edges(p):
    """Where the pen goes: outline of the figure, one form in front of another, and sharp creases."""
    ids, depth, nor = p["id"], p["depth"], p["normal"]
    outer, inner, crease = (np.zeros(ids.shape, bool) for _ in range(3))
    for ax in (0, 1):
        a, b = [slice(None)] * 2, [slice(None)] * 2
        a[ax], b[ax] = slice(None, -1), slice(1, None)
        a, b = tuple(a), tuple(b)
        i, j = ids[a], ids[b]
        gone = (i == 0) != (j == 0)
        d = np.abs(depth[a] - depth[b])
        # how much of the step the slope of the surface explains
        slope = 1 / np.clip(np.minimum(nor[a][..., 2], nor[b][..., 2]), 0.12, 1)
        step = (i > 0) & (j > 0) & (d > 0.006 + 0.0022 * slope * np.minimum(depth[a], depth[b]) / 3)
        other = (i > 0) & (j > 0) & (i != j)
        first = depth[a] <= depth[b]
        for mask, hit in ((outer, gone), (inner, step | other)):
            mask[a] |= hit & first
            mask[b] |= hit & ~first
        sharp = (i == j) & (i > 0) & ((nor[a] * nor[b]).sum(axis=-1) < (0.80 if ax else 0.80))
        crease[a] |= sharp & ~step
    return outer, inner & ~outer, crease & ~outer & ~inner


def hollow(p, k):
    """How strongly the surface folds inward (a valley), from the way its normals turn towards each other."""
    n = np.where((p["id"] == CLOTH)[..., None], N.blur(p["normal"], 3.4 * k), N.blur(p["normal"], 1.6 * k))
    same = p["id"]
    nx, ny = n[..., 0], n[..., 1]
    div = np.zeros(same.shape, dtype=np.float32)
    div[:, 1:-1] += (nx[:, 2:] - nx[:, :-2]) / 2
    div[1:-1] += (ny[:-2] - ny[2:]) / 2
    solid = N.blur((same > 0).astype(np.float32), 3 * k) > 0.96
    return np.where(solid, -div * k, 0)


def visible(pts, depth, slack=0.02):
    """Which points of a projected stroke the camera really sees."""
    h, w = depth.shape
    x, y = np.rint(pts[:, 0]).astype(int), np.rint(pts[:, 1]).astype(int)
    ok = (x >= 1) & (x < w - 1) & (y >= 1) & (y < h - 1)
    see = np.zeros(len(pts), bool)
    see[ok] = pts[ok, 2] < depth[y[ok], x[ok]] + slack
    return see


def runs(mask, least):
    out, start = [], None
    for i, v in enumerate(list(mask) + [False]):
        if v and start is None:
            start = i
        elif not v and start is not None:
            if i - start >= least:
                out.append((start, i))
            start = None
    return out


def muscle_strokes(p, lines, k, seed=5):
    """The muscle map as pen strokes: pressed in the middle, lifted at the ends, with short hatching."""
    rng = np.random.default_rng(seed)
    heavy, fine = [], []
    lit = N.blur(p["key"], 5 * k)
    h, w = lit.shape
    for name, pts in lines.items():
        base = name.split(".")[0]
        if base not in STROKES or len(pts) < 3:
            continue
        _, weight, hatch, _ = STROKES[base]
        see = visible(pts, p["depth"], 0.012)
        xi, yi = (np.clip(np.rint(pts[:, a]).astype(int), 0, n - 1) for a, n in ((0, w), (1, h)))
        see &= p["id"][yi, xi] == BODY
        for a, b in runs(see, 4):
            q = pts[a:b, :2]
            size = float(np.median(np.linalg.norm(np.diff(q, axis=0), axis=1))) / 0.004  # pixels per metre here
            if size < 60 * k:  # seen almost edge-on
                continue
            x, y = np.clip(q[:, 0].astype(int), 0, w - 1), np.clip(q[:, 1].astype(int), 0, h - 1)
            shade = 1 - np.clip(lit[y, x] / 0.6, 0, 1)
            wid = N.stroke_widths(len(q), 1.55 * k * weight, seed=rng.integers(1 << 30), taper=0.42)
            wid = wid * (0.45 + 0.75 * shade)
            t = np.linspace(0, 1, len(q))
            wid *= np.clip(np.minimum(t, 1 - t) * 7, 0.12, 1)
            heavy.append((q, wid))
            if not hatch:
                continue
            tan = np.gradient(q, axis=0)
            tan /= np.maximum(np.linalg.norm(tan, axis=1, keepdims=True), 1e-6)
            nrm = np.c_[-tan[:, 1], tan[:, 0]]
            # hatch towards the darker side of the crease
            probe = q + nrm * 9 * k
            probe2 = q - nrm * 9 * k
            get = lambda r: lit[np.clip(r[:, 1].astype(int), 0, h - 1), np.clip(r[:, 0].astype(int), 0, w - 1)].mean()  # noqa: E731
            side = 1 if get(probe) < get(probe2) else -1
            along = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]
            if along[-1] < 40 * k:
                continue
            u = along[-1] * rng.uniform(0.25, 0.4)
            stop = along[-1] * rng.uniform(0.6, 0.85)
            while u < stop:
                i = min(int(np.searchsorted(along, u)), len(q) - 1)
                f = np.sin(np.pi * (u / along[-1]))
                ln = (5 + 13 * f * rng.uniform(0.6, 1.1)) * k
                d = nrm[i] * side * 0.55 + tan[i] * 0.85
                s = q[i] + d * 0.5 * k
                m = s + d * ln * 0.5 + tan[i] * ln * 0.06
                fine.append((np.array([s, m, s + d * ln]), np.array([0.85, 0.6, 0.12]) * k))
                u += rng.uniform(8.0, 13.0) * k
    return heavy, fine


def edge_hatching(p, dark, k, seed=11):
    """Rows of fine ticks where light turns into shadow on the skin: the pen's half tone."""
    rng = np.random.default_rng(seed)
    soft = N.blur(dark, 3.5 * k)
    gy, gx = np.gradient(soft)
    mag = np.hypot(gx, gy)
    ok = (np.abs(soft - 0.5) < 0.10) & (mag > 0.035 / k) & (N.blur(((p["id"] == BODY) & (p["scalp"] < 0.5) & (p["mouth"] < 0.2)).astype(np.float32), 5 * k) > 0.97)
    ok &= N.blur((p["depth"] < 50).astype(np.float32), 8 * k) > 0.98
    ok &= N.blur(p["ao"], 6 * k) > 0.8  # the armpit and other hollows are dark enough already
    ys, xs = np.where(ok)
    out = []
    if not len(ys):
        return out
    patchy = N.blur(rng.random(dark.shape).astype(np.float32), 26 * k)
    patchy = (patchy - patchy.mean()) / max(float(patchy.std()), 1e-6)
    taken = set()
    for i in rng.permutation(len(ys)):
        y, x = ys[i], xs[i]
        cell = (int(y / (5.2 * k)), int(x / (5.2 * k)))
        if cell in taken or patchy[y, x] < 0.75:
            continue
        taken.add(cell)
        d = -np.array([gx[y, x], gy[y, x]]) / mag[y, x]  # out of the shadow, into the light
        d = d * 0.85 + np.array([d[1], -d[0]]) * 0.5
        ln = rng.uniform(8, 20) * k * min(1.0, (patchy[y, x] - 0.5))
        s = np.array([x, y], dtype=float) - d * 2 * k
        out.append((np.array([s, s + d * ln * 0.5, s + d * ln]), np.array([0.8, 0.5, 0.1]) * k))
    return out


def polygon(shape, ring):
    """Soft mask of a convex ring of pixels."""
    h, w = shape
    out = np.zeros(shape, dtype=np.float32)
    x0, x1 = int(max(ring[:, 0].min() - 3, 0)), int(min(ring[:, 0].max() + 4, w))
    y0, y1 = int(max(ring[:, 1].min() - 3, 0)), int(min(ring[:, 1].max() + 4, h))
    if x0 >= x1 or y0 >= y1:
        return out
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    c = ring.mean(axis=0)
    inside = np.full(yy.shape, 99.0, dtype=np.float32)
    for a, b in zip(ring, np.roll(ring, -1, axis=0)):
        e = b - a
        n = np.array([-e[1], e[0]]) / max(np.linalg.norm(e), 1e-6)
        if (c - a) @ n < 0:
            n = -n
        inside = np.minimum(inside, (xx - a[0]) * n[0] + (yy - a[1]) * n[1])
    out[y0:y1, x0:x1] = np.clip(inside + 0.5, 0, 1)
    return out


def paint(p, lines, iris, eye_colour=(46, 190, 92), head_px=200.0):
    """-> {"ink": H x W coverage, "colour": H x W x 3, "alpha": H x W, "flat": H x W x 3, "shadow": H x W}"""
    ids = p["id"]
    h, w = ids.shape
    k = max(h, w) / 2000
    solid = ids > 0
    scalp = (ids == BODY) & (p["scalp"] > 0.5)
    mouth = ((ids == BODY) & (p["mouth"] > 0.7)) | ((ids == TEETH) & (p["scalp"] > 0.5))
    # a sliver of gum or gap between teeth reads as dirt: only a real opening stays dark
    opening = mouth | (ids == TEETH)
    sliver = mouth & (N.blur(mouth.astype(np.float32), max(head_px * 0.014, 1.0)) < 0.62) & (N.blur((ids == TEETH).astype(np.float32), max(head_px * 0.014, 1.0)) > 0.25)
    # so do bits of the inner lip that poke through between the teeth
    around = N.blur(opening.astype(np.float32), max(head_px * 0.012, 1.0))
    sliver |= (ids == BODY) & ~opening & (around > 0.55)
    opening |= sliver
    mouth = mouth & ~sliver
    ids = np.where(sliver, TEETH, ids)
    skin = (ids == BODY) & ~scalp & ~mouth
    belt = (ids == CLOTH) & (p["scalp"] > 0.5)
    what = [("skin", skin), ("hair", (ids == HAIR) | scalp), ("cloth", (ids == CLOTH) & ~belt), ("belt", belt), ("shoe", ids == SHOE),
            ("eye", ids == EYE), ("teeth", (ids == TEETH) & ~mouth)]

    broad = ids == CLOTH  # cloth is lit in bigger, calmer shapes than skin
    key, ao, nor = np.where(broad, N.blur(p["key"], 2.6 * k), N.blur(p["key"], max(1.0 * k, head_px * 0.004))), N.blur(p["ao"], 2.0 * k), p["normal"]
    soft = 0.022
    dark = 1 - N.smoothstep(0.30 - soft, 0.30 + soft, key * (0.55 + 0.45 * N.smoothstep(0.2, 0.75, ao)))
    deep = dark * np.maximum(1 - N.smoothstep(0.46, 0.60, ao), 0)
    glint = N.smoothstep(0.80, 0.83, key) * N.smoothstep(0.62, 0.8, ao)
    rim = N.smoothstep(0.30, 0.36, N.blur(p["rim"], 0.8 * k)) * dark * (1 - N.smoothstep(0.34, 0.46, N.blur(nor[..., 2], 2.5 * k)))

    colour = np.zeros((h, w, 3), dtype=np.float32)
    flat = np.zeros_like(colour)
    for name, m in what:
        if not m.any():
            continue
        hi, light, shadow, deepest = TONES[name]
        d, g, dd = dark[m][:, None], glint[m][:, None], deep[m][:, None]
        if name == "hair":  # a broken band of light across the locks
            along, across = p["mouth"], p["scalp"]
            jag = 0.10 * np.sin(across * 23) + 0.05 * np.sin(across * 61 + 1)
            band = np.exp(-((along - 0.36 - jag) / 0.075) ** 2) * (ids == HAIR)
            fine = 0.5 + 0.5 * np.sin(across * 70)
            g = (N.smoothstep(0.40, 0.55, band * (0.5 + 0.5 * fine)) * (0.95 - dark * 0.55) * np.clip(nor[..., 1] + 0.75, 0, 1))[m][:, None]
        if name == "cloth":
            g = g * 0.75
        c = light + (hi - light) * g * (0.75 if name == "skin" else 1.0)
        if name == "skin":  # the light side warms gently towards the edge of the shadow
            warm = np.clip((0.62 - key[m]) / 0.32, 0, 1)[:, None]
            c = c + (rgb(214, 142, 116) - c) * warm * 0.55
        c = c + (shadow - c) * d
        c = c + (deepest - c) * dd * 0.8
        c = c + (RIM - c) * rim[m][:, None] * (0.5 if name == "skin" else 0.5 if name != "hair" else 0.4)
        if name == "skin":  # shadow brightens a little on its far side: light thrown back from the room
            back = np.clip(1 - nor[m][:, 2:3], 0, 1) ** 2 * d * (1 - dd)
            c = c + (rgb(196, 120, 110) - c) * back * 0.35
        colour[m], flat[m] = c, light
    colour[mouth] = flat[mouth] = rgb(52, 12, 20)

    # ---- eyes
    eye = ids == EYE
    pupils = []
    for one in iris:
        ring, c = np.asarray(one["ring"]), np.asarray(one["centre"])
        r = float(np.linalg.norm(ring - c, axis=1).max())
        if r < 1.2:
            continue
        base = rgb(*eye_colour)
        cov = polygon((h, w), ring) * eye
        yy = np.repeat((np.arange(h, dtype=np.float32)[:, None] - c[1]) / r, w, axis=1)
        fade = np.clip(0.5 + 0.6 * yy, 0, 1)[..., None]
        tint = base * 0.40 * (1 - fade) + np.minimum(base * 1.35 + 0.08, 1) * fade
        inner = polygon((h, w), c + (ring - c) * 0.80) * eye
        colour += (base * 0.22 - colour) * cov[..., None]
        colour += (tint - colour) * inner[..., None]
        pupil = polygon((h, w), c + (ring - c) * 0.36) * eye
        colour += (INK - colour) * pupil[..., None]
        pupils.append((c + np.array([-0.36, -0.12]) * r, r * 0.20))
    lid = np.zeros_like(eye)
    drop = max(1, int(round(head_px * 0.012)))
    lid[drop:] = eye[drop:] & ~eye[:-drop]
    colour[lid] *= 0.62  # the upper lid's shadow on the eye

    # ---- ink
    outer, inner, crease = edges(p)
    shade = N.blur(dark, 7 * k)
    rng = np.random.default_rng(3)
    press = N.blur(rng.random((h, w)).astype(np.float32), 22 * k)
    press = np.clip((press - press.mean()) / max(float(press.std()), 1e-6) * 0.2 + 1, 0.5, 1.5)
    head = np.isin(ids, (HAIR, EYE, TEETH)) | scalp | ((ids == BODY) & (p["mouth"] > 0.2))
    width = (2.7 + 3.0 * shade) * k * press
    near_mouth = N.blur(((ids == TEETH) | mouth).astype(np.float32), max(head_px * 0.006, 0.8)) > 0.05
    near_eye = N.blur(eye.astype(np.float32), max(head_px * 0.006, 0.8)) > 0.05
    small = head_px < 320  # a small head keeps its eyes and teeth clear of ink; only the lid and lip lines stay
    # inside the mouth the pen only leaves hairlines, or the bite fills with black
    within = opening & (N.blur(opening.astype(np.float32), max(head_px * 0.006, 0.8)) > 0.9)
    patched = opening & (N.blur(sliver.astype(np.float32), max(head_px * 0.006, 0.8)) > 0.02)
    hair = inner & within & ~patched
    inner = inner & ~within & ~patched
    ink = swell(outer, np.where(head, np.maximum(width * 0.6, head_px * (0.006 + 0.005 * shade)), width))
    ink = np.maximum(ink, swell(inner, np.where(head, np.maximum((1.0 + 1.0 * shade) * k, head_px * (0.0038 + 0.0032 * shade)), (1.5 + 2.1 * shade) * k) * press * np.where(near_mouth, 0.45, np.where(near_eye, 0.6, 1.0)) * np.where(small & (near_eye | near_mouth), 0.0, 1.0)))
    ink = np.maximum(ink, swell(crease & (ids != BODY) & (ids != TEETH) & (ids != EYE), (0.7 + 0.7 * shade) * k * press))
    ink = N.smoothstep(0.12, 0.66, N.blur(ink, 0.8))  # rounds the pixel steps off
    strand = np.abs(((p["scalp"] * 5.0) % 1.0) - 0.5) * 2  # pen strands along the locks, open at the highlight
    reach = np.clip(np.abs(p["mouth"] - 0.38) * 3.2 - 0.25, 0, 1)
    ink = np.maximum(ink, N.smoothstep(0.80, 0.95, strand * (0.62 + 0.38 * reach)) * (ids == HAIR) * (p["scalp"] > 0.06) * 0.9)
    valley = hollow(p, k)
    by_eye = N.blur(eye.astype(np.float32), head_px * 0.03) > 0.03
    fold = np.where(skin & ~by_eye, N.smoothstep(0.075, 0.120, valley), 0)
    ink = np.maximum(ink, fold * 0.92)
    cloth_lines = []
    for name, pts in lines.items():
        if name.startswith("fold."):
            for a, b in runs(visible(pts, p["depth"], 0.02), 8):
                t = np.linspace(0, 1, b - a)
                cloth_lines.append((pts[a:b, :2], 2.1 * k * np.sin(np.pi * t ** 0.7) ** 0.8 + 0.15 * k))
    ink = np.maximum(ink, N.draw_strokes(h, w, cloth_lines) * (ids == CLOTH) * ~belt)
    upper = np.zeros_like(eye)
    upper[:-1] = eye[1:] & ~eye[:-1] & (ids[:-1] != HAIR)
    ink = np.maximum(ink, swell(upper, np.full((h, w), max(head_px * 0.013, 1.0), np.float32)) * (ids != HAIR))
    if not small:
        ink = np.maximum(ink, swell(hair, np.full((h, w), max(head_px * 0.0022, 0.9), np.float32)) * opening * 0.6)
    if small and mouth.any():
        lip = np.zeros_like(eye)
        inside = (ids == TEETH) | mouth
        lip[:-1] = inside[1:] & ~inside[:-1]
        ink = np.maximum(ink, swell(lip, np.full((h, w), 1.5 * k + 0.4, np.float32)) * ~inside)
    heavy, fine = muscle_strokes(p, lines, k)
    ink = np.maximum(ink, N.draw_strokes(h, w, heavy + fine) * solid)
    ink = np.maximum(ink, N.draw_strokes(h, w, edge_hatching(p, dark, k)) * skin * 0.85)
    brows = []
    for side in "LR":
        pts = lines.get("brow." + side)
        if pts is None or len(pts) < 4:
            continue
        see = visible(pts, p["depth"], 0.03)
        for a, b in runs(see, 3):
            t = np.linspace(0, 1, len(pts))[a:b]
            brows.append((pts[a:b, :2], head_px * 0.0155 * np.interp(t, [0, 0.12, 0.6, 1], [0.75, 1, 0.8, 0.1])))
    for name, size in (("nostril", 0.0065), ("wing", 0.0045), ("laugh", 0.003), ("underlip", 0.004), ("undereye", 0.0022), ("crease", 0.0045)):
        for side in "LR":
            pts = lines.get(f"{name}.{side}")
            if pts is None or len(pts) < 4:
                continue
            for a, b in runs(visible(pts, p["depth"], 0.012), 3):
                brows.append((pts[a:b, :2], head_px * size * np.sin(np.linspace(0.25, np.pi - 0.1, b - a))))
    ink = np.maximum(ink, N.draw_strokes(h, w, brows) * (ids == BODY))
    glow = N.draw_strokes(h, w, [(np.array([c, c + 0.01]), np.array([r, r])) for c, r in pupils]) * eye
    ink = ink * (1 - glow)
    colour = colour + (1 - colour) * glow[..., None]
    alpha = np.clip(N.blur(solid.astype(np.float32), 0.7 * k), 0, 1)
    return {"ink": ink, "colour": np.clip(colour, 0, 1), "alpha": np.maximum(alpha * solid, ink), "flat": flat, "shadow": dark * solid}


def backdrop(h, w, seed=2):
    """A dark studio with a shaft of light and brushed smoke, so pale skin stands out."""
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    k = max(h, w) / 2000
    u, v = xx / w, yy / h
    smoke = N.blur(rng.random((h, w)).astype(np.float32), 60 * k)
    smoke = (smoke - smoke.min()) / max(float(np.ptp(smoke)), 1e-6)
    shaft = np.clip(1 - np.abs(u - 0.62 + (v - 0.4) * 0.30) / 0.42, 0, 1) ** 1.6
    level = 0.05 + 0.26 * shaft * (0.55 + 0.75 * smoke) * np.clip(1.15 - v * 0.65, 0, 1)
    cool, warm = rgb(120, 140, 190), rgb(190, 120, 120)
    tint = cool + (warm - cool) * np.clip(v * 1.1 - 0.25, 0, 1)[..., None] * 0.55
    return np.clip(level[..., None] * tint * 1.9, 0, 1)


def finish(layers, back):
    """Figure over its backdrop."""
    a = layers["alpha"][..., None]
    pic = back * (1 - a) + layers["colour"] * a
    return pic + (INK - pic) * layers["ink"][..., None]


def line_art(layers):
    """Only the drawing: ink on white paper."""
    return np.repeat(1 - layers["ink"][..., None], 3, axis=2)
