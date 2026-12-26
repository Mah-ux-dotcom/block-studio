"""Things worn on the head, shaped for the square heads and the hair (runs inside Blender).

Units are head units: the head is 1.2 wide, its face looks to -Y and its top is at +0.6. Every hat has a hollow; sculpt_hair
presses the hair into it, so nothing pokes through and the hat sits on the head instead of floating above it."""
from __future__ import annotations

import math

import numpy as np
from mathutils import Vector  # type: ignore

from story_kit import Parts
from story_shapes import outline, plate, ring, tube, turned

SQ = 0.45  # as square as the hair and the head
# name: outside profile [(half width, z)] from the brim up, and how far the front is tilted up
SHELLS = {
    "cap": ([(0.745, 0.40), (0.755, 0.55), (0.735, 0.72), (0.66, 0.90), (0.50, 1.02), (0.26, 1.085), (0.0, 1.10)], 0.07),
    "officer": ([(0.745, 0.40), (0.745, 0.62), (0.78, 0.68), (0.92, 0.88), (0.90, 0.97), (0.60, 1.03), (0.0, 1.05)], 0.10),
    "hat": ([(0.745, 0.44), (0.745, 0.66), (0.72, 0.92), (0.66, 1.08), (0.50, 1.16), (0.24, 1.13), (0.0, 1.09)], 0.05),
    "strawhat": ([(0.745, 0.44), (0.735, 0.70), (0.69, 0.90), (0.56, 1.02), (0.30, 1.07), (0.0, 1.08)], 0.05),
    "helmet": ([(0.83, 0.30), (0.81, 0.50), (0.78, 0.72), (0.68, 0.94), (0.48, 1.08), (0.24, 1.14), (0.0, 1.155)], 0.10),
    "hardhat": ([(0.77, 0.42), (0.765, 0.62), (0.72, 0.84), (0.58, 1.02), (0.34, 1.11), (0.0, 1.135)], 0.07),
    "beanie": ([(0.77, 0.36), (0.775, 0.58), (0.75, 0.80), (0.64, 1.00), (0.42, 1.12), (0.18, 1.17), (0.0, 1.18)], 0.10),
}


def press(style, co):
    """Hair points (n, 3) in head units, pressed into the hat."""
    if style in SHELLS:
        shell, shear = SHELLS[style]
        rs, zs = np.array([q[0] for q in shell]) - 0.045, np.array([q[1] for q in shell])
        co = co.copy()
        z = co[:, 2] + shear * co[:, 1]
        r = (np.abs(co[:, 0]) ** (2 / SQ) + np.abs(co[:, 1]) ** (2 / SQ)) ** (SQ / 2)
        inside = z > zs[0] - 0.02
        z = np.where(inside, np.minimum(z, zs[0] + (np.minimum(z, 1.4) - zs[0]) * 0.55), z)  # first flatter, then narrower
        z = np.minimum(z, zs.max() - 0.12)
        limit = np.interp(z, np.maximum.accumulate(zs), rs)
        k = np.where(inside & (r > limit), limit / np.maximum(r, 1e-6), 1.0)
        # just under the brim big hair is squeezed too, and springs back lower down
        under = np.clip((z - (zs[0] - 0.34)) / 0.32, 0, 1)
        soft = np.where(~inside & (r > rs[0]), 1 - under * (1 - rs[0] / np.maximum(r, 1e-6)), 1.0)
        co[:, 0] *= k * soft
        co[:, 1] *= k * soft
        co[:, 2] = z - shear * co[:, 1]
    elif style == "headphones":  # a groove for the band
        co = co.copy()
        r = np.sqrt((co[:, 0] / 0.80) ** 2 + ((co[:, 2] - 0.10) / 0.80) ** 2)
        k = np.where((r > 0.97) & (co[:, 2] > -0.3), 0.97 / np.maximum(r, 1e-6), 1.0)
        co[:, 0] *= k
        co[:, 2] = 0.10 + (co[:, 2] - 0.10) * k
    elif style == "goggles":
        co = co.copy()
        r = (np.abs(co[:, 0]) ** (2 / SQ) + np.abs(co[:, 1]) ** (2 / SQ)) ** (SQ / 2)
        k = np.where((np.abs(co[:, 2] - 0.56) < 0.12) & (r > 0.69), 0.69 / np.maximum(r, 1e-6), 1.0)
        co[:, 0] *= k
        co[:, 1] *= k
    return co


def shell(q, name, mat, more=None):
    """The hat's body, with a lining so that you never see through it."""
    outside, shear = SHELLS[name]
    lining = [(max(0.0, r - 0.035), z - 0.035 * (r < 0.5)) for r, z in outside]
    turned(q, [*lining[::-1], None, *outside], mat, seg=48, square=SQ, shear=shear)
    return q


def visor(q, mat, z, out=0.56, wide=0.66, droop=0.12, tilt=0.05, thick=0.035, half=0.755):
    """The stiff peak in front of a cap: a curved tongue that grows out of the band."""
    bm, n, m = q.bm, 24, 7
    sheets = []
    for top in (0, 1):
        rows = []
        for i in range(n + 1):
            u = -1 + 2 * i / n
            x = u * wide
            y0 = -half * max(0.0, 1 - (abs(x) / half) ** (2 / SQ)) ** (SQ / 2) + 0.05
            row = []
            for j in range(m + 1):
                v = j / m
                y = y0 + (-(half + out * math.sqrt(max(0.0, 1 - abs(u) ** 2.6))) - y0) * v
                row.append(bm.verts.new((x * (1 - 0.05 * v), y, z - tilt * v - droop * u * u * (0.35 + 0.65 * v) + top * thick * (1 - 0.35 * v))))
            rows.append(row)
        sheets.append(rows)
    for top, rows in enumerate(sheets):
        for i in range(n):
            for j in range(m):
                f = (rows[i][j], rows[i + 1][j], rows[i + 1][j + 1], rows[i][j + 1])
                bm.faces.new(f if top else f[::-1])
    a, b = sheets
    for i in range(n):
        bm.faces.new((a[i][m], a[i + 1][m], b[i + 1][m], b[i][m]))
    q._paint([v for rows in sheets for row in rows for v in row], mat, q._m((0, 0, 0)), True)


def band(q, name, z0, z1, mat, grow=0.012):
    """A ribbon around the hat between two heights."""
    outside, shear = SHELLS[name]
    rs, zs = [r for r, _ in outside], [z for _, z in outside]
    a, b = (float(np.interp(z, zs, rs)) + grow for z in (z0, z1))
    turned(q, [(a - 0.02, z0), (a, z0), None, (b, z1), None, (b - 0.03, z1)], mat, seg=48, square=SQ, shear=shear)


def on_shell(name, side, z, out=0.0):
    """A point on the hat; side in degrees, 0 = front."""
    outside, shear = SHELLS[name]
    r = float(np.interp(z, [q[1] for q in outside], [q[0] for q in outside])) + out
    x, y = outline(math.radians(side - 90), r, SQ)
    return x, y, z - shear * y


def dark(c, k=0.7):
    return tuple(x * k for x in c)


def cap(K, q, shirt, hair):
    main = K.flat(tuple(min(1, x * 0.75 + 0.08) for x in shirt), 0.7)
    trim = K.flat((0.95, 0.94, 0.90) if sum(shirt) < 1.9 else (0.12, 0.13, 0.18), 0.6)
    shell(q, "cap", main)
    visor(q, main, 0.47)
    band(q, "cap", 0.40, 0.445, trim)
    for k in range(6):  # stitched seams up to the button
        a = 30 + 60 * k
        tube(q, [on_shell("cap", a, z, 0.004) for z in (0.45, 0.55, 0.65, 0.75, 0.85, 0.94, 1.02, 1.07, 1.095)], 0.010, main, 6)
    q.ball((0, 0, 1.105), 0.055, trim, (1, 1, 0.55), 2)
    x, y, z = on_shell("cap", 0, 0.68)
    q.box((x, y - 0.005, z), (0.36, 0.03, 0.27), trim, (-6, 0, 0), bevel=0.012)
    q.text("B", (x, y - 0.026, z), 0.27, main, (84, 0, 0))


def officer(K, q, shirt, hair):
    navy, black, gold = K.flat((0.08, 0.12, 0.30), 0.6), K.flat((0.03, 0.03, 0.05), 0.12), K.flat((1, 0.78, 0.24), 0.2)
    shell(q, "officer", navy)
    band(q, "officer", 0.42, 0.61, black, 0.014)
    band(q, "officer", 0.585, 0.62, gold, 0.022)
    visor(q, black, 0.50, 0.36, 0.60, 0.10, 0.12, 0.03)
    x, y, z = on_shell("officer", 0, 0.80, 0.02)
    star = [(math.sin(k * math.pi / 5) * (0.17 if k % 2 == 0 else 0.08), math.cos(k * math.pi / 5) * (0.17 if k % 2 == 0 else 0.08)) for k in range(10)]
    plate(q, star, 0.05, gold, (x, y, z), (18, 0, 0))
    q.ball((x, y - 0.03, z), 0.055, navy, (1, 0.5, 1), 2)


def brim(q, name, mat, z, wide, curl, shear=0.05, thick=0.035):
    seg = 56
    n = 7
    rows = []
    for top in (1, 0):
        for j in range(n + 1):
            v = j / n
            r = 0.70 + (wide - 0.70) * v
            row = []
            for k in range(seg):
                a = (k + 0.5) * math.tau / seg
                x, y = outline(a, r, SQ + (0.92 - SQ) * v)
                row.append(q.bm.verts.new((x, y, z - shear * y + curl * v * v * abs(math.cos(a)) ** 2 - 0.05 * v * abs(math.sin(a)) + top * thick)))
            rows.append(row)
    for i in range(n):
        for k in range(seg):
            j = (k + 1) % seg
            q.bm.faces.new((rows[i][k], rows[i][j], rows[i + 1][j], rows[i + 1][k]))
            q.bm.faces.new((rows[n + 1 + i][k], rows[n + 2 + i][k], rows[n + 2 + i][j], rows[n + 1 + i][j]))
    for k in range(seg):
        j = (k + 1) % seg
        q.bm.faces.new((rows[n][k], rows[n][j], rows[2 * n + 1][j], rows[2 * n + 1][k]))
    q._paint([v for row in rows for v in row], mat, q._m((0, 0, 0)), True)


def round_hat(K, q, shirt, hair):
    felt, ribbon = K.flat((0.42, 0.28, 0.18), 0.85), K.flat((0.85, 0.30, 0.24), 0.6)
    shell(q, "hat", felt)
    brim(q, "hat", felt, 0.44, 1.20, 0.13)
    band(q, "hat", 0.48, 0.66, ribbon)
    x, y, z = on_shell("hat", 62, 0.57, 0.02)
    q.box((x, y, z), (0.05, 0.20, 0.17), ribbon, bevel=0.015)


def strawhat(K, q, shirt, hair):
    straw, ribbon = K.flat((0.93, 0.78, 0.45), 0.9), K.flat(shirt, 0.6)
    shell(q, "strawhat", straw)
    brim(q, "strawhat", straw, 0.44, 1.34, 0.05)
    band(q, "strawhat", 0.48, 0.64, ribbon)
    for k, z in enumerate((0.72, 0.80, 0.88)):  # woven rows
        band(q, "strawhat", z, z + 0.02, K.flat((0.80, 0.63, 0.32), 0.9), 0.006)


def helmet(K, q, shirt, hair):
    green, strap = K.flat((0.30, 0.36, 0.22), 0.75), K.flat((0.20, 0.17, 0.12), 0.8)
    shell(q, "helmet", green)
    turned(q, [(0.80, 0.34), (0.90, 0.30), (0.905, 0.27), (0.82, 0.29)], green, seg=48, square=0.55, shear=0.10)  # rolled rim
    band(q, "helmet", 0.40, 0.48, strap)
    for s in (-1, 1):
        q.box((s * 0.635, -0.10, -0.13), (0.035, 0.12, 0.92), strap)
    q.box((0, -0.10, -0.605), (1.30, 0.13, 0.035), strap)


def hardhat(K, q, shirt, hair):
    yellow, white = K.flat((1.0, 0.74, 0.06), 0.3), K.flat((0.95, 0.95, 0.95), 0.4)
    shell(q, "hardhat", yellow)
    turned(q, [(0.75, 0.45), (0.84, 0.42), (0.845, 0.39), (0.75, 0.40)], yellow, seg=48, square=0.5, shear=0.07)
    visor(q, yellow, 0.43, 0.26, 0.60, 0.06, 0.04)
    for a in (0, 180):  # the ridge over the top
        tube(q, [on_shell("hardhat", a, z, 0.0) for z in (0.52, 0.62, 0.74, 0.84, 0.94, 1.02, 1.08, 1.11, 1.135)], 0.055, yellow, 10)
    for s in (-0.27, 0.27):
        tube(q, [(s, y, z) for y, z in ((-0.72, 0.62), (-0.66, 0.84), (-0.50, 0.99), (-0.25, 1.07), (0.0, 1.10), (0.25, 1.05), (0.50, 0.93), (0.66, 0.75), (0.72, 0.55))], 0.035, yellow, 8)
    x, y, z = on_shell("hardhat", 0, 0.64, 0.045)
    q.box((x, y, z), (0.26, 0.02, 0.15), white, (-5, 0, 0), bevel=0.01)


def beanie(K, q, shirt, hair):
    wool, trim = K.flat(tuple(min(1, 0.15 + 0.75 * x) for x in (shirt[2], shirt[0], shirt[1])), 0.95), K.flat((0.95, 0.93, 0.88), 0.95)
    shell(q, "beanie", wool)
    turned(q, [(0.76, 0.37), (0.815, 0.38), (0.835, 0.48), (0.815, 0.59), (0.76, 0.60)], trim, seg=48, square=SQ, shear=0.10)
    for k in range(20):  # knitted ribs
        a = 9 + 18 * k
        tube(q, [on_shell("beanie", a, z, -0.004) for z in (0.60, 0.70, 0.80, 0.90, 1.00, 1.08, 1.14)], 0.022, wool, 6)
    q.ball((0, 0.02, 1.27), 0.19, trim, sub=3)
    for k in range(60):  # a fluffy bobble
        a, z = k * 2.4, 1 - 2 * (k + 0.5) / 60
        r = math.sqrt(1 - z * z)
        q.ball((math.cos(a) * r * 0.17, 0.02 + math.sin(a) * r * 0.17, 1.27 + z * 0.17), 0.05, trim, sub=1)


def headphones(K, q, shirt, hair):
    m, pad, colour = K.flat((0.10, 0.11, 0.14), 0.3), K.flat((0.16, 0.16, 0.19), 0.9), K.flat((0.95, 0.25, 0.2), 0.35)
    band_ = [(math.cos(math.radians(a)) * 0.815, 0.02, 0.10 + math.sin(math.radians(a)) * 0.80) for a in range(0, 181, 9)]
    for dy in (-0.05, 0.0, 0.05):
        tube(q, [(x, y + dy, z) for x, y, z in band_], 0.045, m, 8)
    tube(q, [(x * 0.96, y, 0.10 + (z - 0.10) * 0.955) for x, y, z in band_[5:-5]], 0.075, pad, 8)
    for s in (-1, 1):
        side = (0, 90 * s, 0)
        q.box((s * 0.815, 0.02, 0.06), (0.06, 0.13, 0.30), m, bevel=0.02)
        turned(q, [(0.0, 0.0), (0.27, 0.0), (0.31, 0.05), (0.27, 0.11), (0.0, 0.11)], pad, (s * 0.60, 0.02, -0.06), side, 28)
        turned(q, [(0.29, 0.10), (0.29, 0.17), (0.24, 0.23), None, (0.0, 0.23)], m, (s * 0.60, 0.02, -0.06), side, 28)
        turned(q, [(0.17, 0.225), (0.17, 0.25), None, (0.0, 0.25)], colour, (s * 0.60, 0.02, -0.06), side, 28)


def goggles(K, q, shirt, hair):
    strap, brass, glass = K.flat((0.32, 0.20, 0.12), 0.8), K.flat((0.80, 0.58, 0.22), 0.25), K.flat((0.55, 0.85, 0.95), 0.05)
    turned(q, [(0.69, 0.50), (0.725, 0.50), None, (0.725, 0.63), None, (0.69, 0.63)], strap, seg=48, square=SQ)
    for s in (-1, 1):
        turned(q, [(0.0, 0.0), (0.24, 0.0), (0.235, 0.10), (0.21, 0.14), None, (0.17, 0.14), None, (0.17, 0.10)], brass, (s * 0.26, -0.70, 0.565), (90, 0, 0), 28)
        turned(q, [(0.17, 0.10), (0.10, 0.125), (0.0, 0.13)], glass, (s * 0.26, -0.70, 0.565), (90, 0, 0), 28)
    q.box((0, -0.78, 0.565), (0.12, 0.05, 0.07), brass, bevel=0.015)


def moustache(K, q, shirt, hair):
    m = K.flat(tuple(x * 0.85 for x in hair), 0.75)  # the colour of their hair
    for s in (-1, 1):
        tube(q, [(s * 0.0, -0.635, -0.215), (s * 0.09, -0.655, -0.205), (s * 0.18, -0.65, -0.225), (s * 0.26, -0.635, -0.245), (s * 0.325, -0.62, -0.215)], [0.050, 0.068, 0.060, 0.040, 0.012], m, 10)


def beard(K, q, shirt, hair):
    m = K.flat(tuple(x * 0.85 for x in hair), 0.85)
    moustache(K, q, shirt, hair)
    for s in (-1, 1):
        q.box((s * 0.60, -0.28, -0.26), (0.06, 0.60, 0.62), m, bevel=0.025)
        plate(q, [(s * 0.625, -0.02), (s * 0.55, -0.10), (s * 0.45, -0.24), (s * 0.34, -0.44), (0.0, -0.50), (0.0, -0.66), (s * 0.50, -0.66), (s * 0.625, -0.56)], 0.07, m, (0, -0.602, 0))
    q.box((0, -0.34, -0.62), (1.20, 0.58, 0.09), m, bevel=0.03)


def glasses(K, q, shirt, hair):
    m = K.flat((0.08, 0.08, 0.1), 0.3)
    for s in (-1, 1):
        ring(q, (s * 0.245, -0.665, 0.03), 0.215, 0.024, m, (90, 0, 0), seg=36)
        q.box((s * 0.545, -0.655, 0.06), (0.17, 0.03, 0.045), m, bevel=0.01).box((s * 0.625, -0.34, 0.06), (0.03, 0.64, 0.045), m, bevel=0.008)
    tube(q, [(-0.045, -0.665, 0.06), (0, -0.675, 0.085), (0.045, -0.665, 0.06)], 0.022, m, 8)


def clown(K, q, shirt, hair):
    q.ball((0, -0.68, -0.165), 0.11, K.flat((0.95, 0.12, 0.1), 0.25))


def bow(K, q, shirt, hair):
    """A ribbon tied on the side of the hair."""
    m, d = K.flat((1.0, 0.45, 0.62), 0.5), K.flat((0.85, 0.28, 0.46), 0.5)
    at, turn = Vector((0.36, -0.42, 0.74)), 28
    for s in (-1, 1):
        plate(q, [(0.0, 0.05), (s * 0.18, 0.17), (s * 0.30, 0.15), (s * 0.31, 0.0), (s * 0.30, -0.15), (s * 0.18, -0.17), (0.0, -0.05)], 0.17, m, at, (-20, turn, 0), 0.72)
        plate(q, [(s * 0.02, 0.0), (s * 0.12, -0.02), (s * 0.24, -0.27), (s * 0.14, -0.25), (s * 0.08, -0.29)], 0.03, d, at + Vector((0, 0.02, 0)), (-20, turn, 0))
    q.box(at + Vector((0, -0.03, 0)), (0.13, 0.19, 0.15), d, (-20, turn, 0), bevel=0.035)


def sun_crown(K, q, shirt, hair):
    """Rays of gold standing around the head."""
    m = K.flat((1.0, 0.76, 0.22), 0.2)
    tube(q, [(math.cos(math.radians(a)) * 0.95, 0.30, 0.12 + math.sin(math.radians(a)) * 0.95) for a in range(-26, 208, 9)], 0.07, m)
    for k in range(13):
        a = -24 + 228 * k / 12
        n = 0.66 if k % 2 == 0 else 0.38
        plate(q, [(-0.09, 0.96), (0.09, 0.96), (0.0, 0.96 + n)], 0.09, m, (0, 0.30, 0.12), (0, 90 - a, 0))


WORN = {"cap": cap, "officer": officer, "hat": round_hat, "strawhat": strawhat, "helmet": helmet, "hardhat": hardhat, "beanie": beanie, "headphones": headphones,
        "goggles": goggles, "moustache": moustache, "beard": beard, "glasses": glasses, "clown": clown, "bow": bow, "sun": sun_crown}


def wear(K, style, shirt, hair):
    """Parts of one worn thing in head units, or None."""
    if style not in WORN:
        return None
    q = Parts()
    WORN[style](K, q, shirt, hair)
    return q


__all__ = ["WORN", "SHELLS", "press", "wear"]
