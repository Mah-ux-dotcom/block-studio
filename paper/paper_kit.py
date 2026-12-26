"""Flat paper-puppet drawings for 2D legend videos: people, piper, rats, houses, weather and light.

Everything is drawn on a 1080x1920 page, y pointing down. People stand with their feet on (x, y).
"""
import math
import random

import numpy as np
import skia

W, H = 1080, 1920
TAU = math.tau


# ---------- small helpers ----------
def rgb(hexa, a=1.0):
    n = int(hexa.lstrip("#"), 16)
    return skia.Color4f((n >> 16 & 255) / 255, (n >> 8 & 255) / 255, (n & 255) / 255, a)


def mix(a, b, k, alpha=1.0):
    p, q = rgb(a), rgb(b)
    return "#%02x%02x%02x" % tuple(round(255 * (getattr(p, f) * (1 - k) + getattr(q, f) * k)) for f in ("fR", "fG", "fB"))


def dark(c, k=0.3):
    return mix(c, "#06040c", k)


def light(c, k=0.3):
    return mix(c, "#fff4d8", k)


def clamp(v, a=0.0, b=1.0):
    return max(a, min(b, v))


def ease(v):
    v = clamp(v)
    return v * v * (3 - 2 * v)


def ramp(t, a, b):
    return ease((t - a) / (b - a)) if b > a else float(t >= a)


def lerp(a, b, k):
    return a + (b - a) * k


def linear(p, q, stops):
    cols = [rgb(s) if isinstance(s, str) else rgb(*s) for s in stops]
    return skia.GradientShader.MakeLinear([p, q], [c.toColor() for c in cols])


def radial(x, y, r, stops, pos=None):
    cols = [rgb(s) if isinstance(s, str) else rgb(*s) for s in stops]
    return skia.GradientShader.MakeRadial((x, y), max(r, 0.1), [c.toColor() for c in cols], pos)


def ink(col=None, a=1.0, shader=None, stroke=0, blur=0, mode=None):
    p = skia.Paint(AntiAlias=True)
    if col:
        p.setColor4f(rgb(col, a))
    if shader:
        p.setShader(shader)
        p.setAlphaf(a)
    if stroke:
        p.setStyle(skia.Paint.kStroke_Style)
        p.setStrokeWidth(stroke)
        p.setStrokeCap(skia.Paint.kRound_Cap)
        p.setStrokeJoin(skia.Paint.kRound_Join)
    if blur:
        p.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, blur))
    if mode:
        p.setBlendMode(mode)
    return p


def poly(pts, close=True):
    p = skia.Path()
    p.moveTo(*pts[0])
    for q in pts[1:]:
        p.lineTo(*q)
    if close:
        p.close()
    return p


def smooth(pts, close=True):
    """A soft outline through the points."""
    p, n = skia.Path(), len(pts)
    get = (lambda i: pts[i % n]) if close else (lambda i: pts[max(0, min(n - 1, i))])
    p.moveTo(*pts[0])
    for i in range(n if close else n - 1):
        a, b, c, d = get(i - 1), get(i), get(i + 1), get(i + 2)
        p.cubicTo(b[0] + (c[0] - a[0]) / 6, b[1] + (c[1] - a[1]) / 6, c[0] - (d[0] - b[0]) / 6, c[1] - (d[1] - b[1]) / 6, *c)
    if close:
        p.close()
    return p


def cut(c, path, col, lit=0.12, shade=0.22, edge=0.45, a=1.0, vertical=True):
    """One piece of paper: lit on one side, darker on the other, with a thin cut edge."""
    if sum(int(col[i:i + 2], 16) for i in (1, 3, 5)) < 90:  # a silhouette stays one flat shape
        c.drawPath(path, ink(col, a))
        return
    b = path.getBounds()
    ends = ((b.left(), b.top()), (b.left(), b.bottom())) if vertical else ((b.left(), b.top()), (b.right(), b.top()))
    c.drawPath(path, ink(shader=linear(*ends, [light(col, lit), dark(col, shade)]), a=a))
    if edge:
        c.drawPath(path, ink(dark(col, 0.7), edge * a, stroke=2.4))


def limb(c, ax, ay, bx, by, wa, wb, col, **k):
    d = math.hypot(bx - ax, by - ay) or 1
    nx, ny = -(by - ay) / d, (bx - ax) / d
    p = skia.Path()
    p.moveTo(ax + nx * wa, ay + ny * wa)
    p.lineTo(bx + nx * wb, by + ny * wb)
    p.arcTo(wb, wb, 0, skia.Path.kSmall_ArcSize, skia.PathDirection.kCCW, bx - nx * wb, by - ny * wb)
    p.lineTo(ax - nx * wa, ay - ny * wa)
    p.arcTo(wa, wa, 0, skia.Path.kSmall_ArcSize, skia.PathDirection.kCCW, ax + nx * wa, ay + ny * wa)
    p.close()
    cut(c, p, col, **k)


def joint(ax, ay, bx, by, l1, l2, bend):
    """Where the elbow or knee goes; also the hand or foot, pulled in if it is out of reach."""
    dx, dy = bx - ax, by - ay
    d = math.hypot(dx, dy) or 0.01
    r = clamp(d, abs(l1 - l2) + 1, l1 + l2 - 0.5)
    bx, by = ax + dx / d * r, ay + dy / d * r
    a = math.acos(clamp((l1 * l1 + r * r - l2 * l2) / (2 * l1 * r), -1, 1)) * bend + math.atan2(dy, dx)
    return ax + math.cos(a) * l1, ay + math.sin(a) * l1, bx, by


class at:
    """with at(c, x, y, s): draw in a moved, scaled, turned place."""

    def __init__(self, c, x=0, y=0, sx=1, sy=None, turn=0):
        self.c, self.v = c, (x, y, sx, abs(sx) if sy is None else sy, turn)

    def __enter__(self):
        x, y, sx, sy, r = self.v
        self.c.save()
        self.c.translate(x, y)
        if r:
            self.c.rotate(r)
        self.c.scale(sx, sy)
        return self.c

    def __exit__(self, *_):
        self.c.restore()


class layer(at):
    """A layer of the scene: `depth` 1 moves with the camera, 0 stays still like the far sky."""

    def __init__(self, c, cam, depth=1.0):
        x, y, z = cam
        z = 1 + (z - 1) * (0.35 + 0.65 * depth)
        super().__init__(c, W / 2 - x * depth * z, H / 2 - y * depth * z, z)

    def __enter__(self):
        super().__enter__()
        self.c.translate(-W / 2, -H / 2)
        return self.c


# ---------- light and weather ----------
def walk(travelled, stride):
    """The `phase` of a walk after so many pixels, one step every `stride` pixels."""
    return math.pi * travelled / stride


def step(phase, stride, lift):
    """One foot, from under the body: while it is down it moves back exactly as fast as the body moves on, so it never slides."""
    u = (phase / TAU) % 1
    if u < 0.5:
        return stride * (0.5 - 2 * u), 0.0
    v = 2 * u - 1
    return stride * (ease(v) - 0.5), -lift * math.sin(math.pi * v)


_lands = {}


def land(pts, x):
    """How high the ground smooth(pts) is at x, so that feet stand on it."""
    key = tuple(pts)
    if key not in _lands:
        m = skia.PathMeasure(smooth(pts, False), False)
        n = m.getLength()
        _lands[key] = sorted((q.fX, q.fY) for q in (m.getPosTan(n * i / 400)[0] for i in range(401)))
    row = _lands[key]
    for (ax, ay), (bx, by) in zip(row, row[1:]):
        if ax <= x <= bx:
            return lerp(ay, by, (x - ax) / max(1e-6, bx - ax))
    return row[0][1] if x < row[0][0] else row[-1][1]


def glow(c, x, y, r, col="#ffb648", a=0.6):
    c.drawCircle(x, y, r, ink(shader=radial(x, y, r, [(col, a), (col, a * 0.35), (col, 0)], [0, 0.35, 1]), mode=skia.BlendMode.kScreen))


def tint(c, col, a=1.0, mode=skia.BlendMode.kMultiply):
    c.drawRect(skia.Rect(-600, -600, W + 600, H + 600), ink(col, a, mode=mode))


def vignette(c, a=0.75):
    c.drawRect(skia.Rect(0, 0, W, H), ink(shader=radial(W / 2, H * 0.47, 1240, [("#000000", 0), ("#000000", 0.05), ("#000000", a)], [0, 0.45, 1])))


def sky(c, stops, y1=H):
    c.drawRect(skia.Rect(-600, -600, W + 600, H + 600), ink(shader=linear((0, 0), (0, y1), stops)))


def stars(c, t, seed=1, n=110, bottom=900):
    r = random.Random(seed)
    for _ in range(n):
        x, y, s, f = r.uniform(-60, W + 60), r.uniform(-40, bottom), r.uniform(1, 3.2), r.uniform(0, TAU)
        c.drawCircle(x, y, s, ink("#e9e6ff", (0.45 + 0.35 * math.sin(t * 1.7 + f)) * (1 - y / bottom * 0.7)))


def moon(c, x, y, r):
    glow(c, x, y, r * 4.5, "#8fa0ff", 0.42)
    c.drawCircle(x, y, r, ink(shader=radial(x - r * 0.3, y - r * 0.3, r * 1.5, ["#fbf4dc", "#cfc7bd"])))
    for dx, dy, s in ((-0.3, -0.2, 0.2), (0.28, 0.22, 0.26), (0.1, -0.5, 0.12), (-0.25, 0.45, 0.14)):
        c.drawCircle(x + dx * r, y + dy * r, s * r, ink("#a9a1a4", 0.4))


def cloud(c, x, y, s, col, a=0.8):
    p = skia.Path()
    for dx, dy, r in ((-150, 0, 42), (-85, -30, 62), (0, -52, 80), (88, -26, 64), (155, 0, 40)):
        p.addCircle(x + dx * s, y + dy * s, r * s)
    p.addRoundRect(skia.Rect(x - 195 * s, y - 28 * s, x + 198 * s, y + 42 * s), 35 * s, 35 * s)
    c.drawPath(skia.Simplify(p) or p, ink(shader=linear((0, y - 130 * s), (0, y + 45 * s), [light(col, 0.12), (col, 0.55)]), a=a))


def clouds(c, t, col, y=330, n=5, seed=3, a=0.6, speed=9):
    r = random.Random(seed)
    for i in range(n):
        x = (r.uniform(0, 1700) + t * speed * r.uniform(0.6, 1.5)) % 1700 - 300
        cloud(c, x, y + r.uniform(-190, 190), r.uniform(0.7, 1.7), col, a)


def fog(c, t, y, col="#aab4d8", a=0.25, n=6, seed=5, tall=150):
    r = random.Random(seed)
    for i in range(n):
        x = (r.uniform(0, 1900) + t * r.uniform(12, 34)) % 1900 - 400
        w = r.uniform(380, 700)
        c.drawOval(skia.Rect(x - w, y - tall + r.uniform(-50, 50), x + w, y + tall), ink(col, a * r.uniform(0.4, 1), blur=55))


def specks(c, t, seed=8, n=40, col="#ffd58a", a=0.6, rise=22):
    """Dust or sparks drifting in the light."""
    r = random.Random(seed)
    for _ in range(n):
        f = r.uniform(0, TAU)
        x = r.uniform(0, W) + 26 * math.sin(t * 0.7 + f)
        y = (r.uniform(0, H) - t * r.uniform(0.4, 1.4) * rise) % H
        c.drawCircle(x, y, r.uniform(1.2, 3.4), ink(col, a * (0.5 + 0.5 * math.sin(t * 2 + f)), mode=skia.BlendMode.kScreen))


def leaves(c, t, seed=4, n=9, col="#7a4a2a", y0=1100, y1=1750, speed=190):
    r = random.Random(seed)
    for _ in range(n):
        f = r.uniform(0, TAU)
        x = (r.uniform(0, 1500) + t * speed * r.uniform(0.6, 1.3)) % 1500 - 200
        y = r.uniform(y0, y1) + 40 * math.sin(t * 2.2 + f)
        with at(c, x, y, r.uniform(0.7, 1.3), turn=math.degrees(t * 3 + f)):
            cut(c, smooth([(-15, 0), (0, -8), (16, 0), (0, 8)]), mix(col, "#c07a30", r.random() * 0.6))


def birds(c, t, x, y, n=7, col="#1a1526", seed=2, speed=60):
    r = random.Random(seed)
    for _ in range(n):
        f = r.uniform(0, TAU)
        bx, by, s = x + r.uniform(-170, 170) + t * speed, y + r.uniform(-70, 70) - t * 8, r.uniform(0.7, 1.2)
        w = 11 * math.sin(t * 11 + f)
        c.drawPath(smooth([(bx - 22 * s, by - w), (bx - 8 * s, by - 5), (bx, by), (bx + 8 * s, by - 5), (bx + 22 * s, by - w)], False), ink(col, stroke=4 * s))


def melody(c, x, y, t, col="#ffd36b", a=0.8, reach=620, up=260, n=4, way=1):
    """The tune itself: glowing ribbons that curl out of the pipe."""
    for k in range(n):
        pts = []
        for i in range(26):
            u = i / 25
            pts.append((x + way * reach * u, y - up * u * (0.5 + 0.35 * k) + (18 + 95 * u) * math.sin(u * 7 - t * 3.4 + k * 1.5)))
        path = smooth(pts, False)
        sh = linear((x, y), (x + way * reach, y), [(col, a), (col, a * 0.7), (col, 0)])
        c.drawPath(path, ink(shader=sh, stroke=17, blur=10, a=0.55, mode=skia.BlendMode.kScreen))
        c.drawPath(path, ink(shader=sh, stroke=4.5, mode=skia.BlendMode.kScreen))
    r = random.Random(11)
    for _ in range(16):
        u = (r.random() + t * r.uniform(0.18, 0.4)) % 1
        px, py = x + way * reach * u, y - up * u * r.uniform(0.3, 1.6) + 70 * u * math.sin(t * 3 + r.uniform(0, 6))
        c.drawCircle(px, py, r.uniform(3, 7), ink("#fff0b8", a * math.sin(u * math.pi), mode=skia.BlendMode.kScreen))


# ---------- land and buildings ----------
def hills(c, y, amp, col, seed=1, step=170, low=None):
    r = random.Random(seed)
    pts = [(x, y + r.uniform(-amp, amp)) for x in range(-700, W + 900, step)]
    p = smooth(pts, False)
    p.lineTo(W + 900, H + 700)
    p.lineTo(-700, H + 700)
    p.close()
    c.drawPath(p, ink(shader=linear((0, y - amp), (0, y + 420), [col, low or dark(col, 0.35)])))


def pine(c, x, y, s, col, sway=0.0):
    limb(c, x, y, x, y - 40 * s, 7 * s, 6 * s, dark(col, 0.35))
    for i, w in enumerate((58, 46, 32)):
        b = y - (24 + i * 44) * s
        dx = sway * (i + 1) * 3 * s
        cut(c, poly([(x - w * s + dx, b), (x + dx * 1.6, b - 84 * s), (x + w * s + dx, b), (x + dx, b - 9 * s)]), mix(col, "#ffffff", 0.03 * i), edge=0.25)


def pines(c, y, col, seed=1, n=16, s=(0.8, 1.7), t=0, x0=-300, x1=W + 300):
    r = random.Random(seed)
    for x in sorted(r.uniform(x0, x1) for _ in range(n)):
        pine(c, x, y + r.uniform(-12, 22), r.uniform(*s), col, math.sin(t * 1.2 + x) * 0.7)


def reeds(c, y, t, col="#1b2b3c", seed=6, n=46, tall=(50, 150), x0=-300, x1=W + 300):
    r = random.Random(seed)
    for _ in range(n):
        x, h, l = r.uniform(x0, x1), r.uniform(*tall), r.uniform(-28, 28)
        tip = l + 9 * math.sin(t * 1.6 + x * 0.01)
        c.drawPath(poly([(x - 5, y), (x + tip * 0.45 - 3, y - h * 0.6), (x + tip, y - h), (x + tip * 0.45 + 4, y - h * 0.6), (x + 5, y)]), ink(mix(col, "#5a7390", r.random() * 0.35)))


def window(c, x, y, w, h, lit=1.0, t=0, seed=0, frame="#3a2418"):
    warm = 0.88 + 0.12 * math.sin(t * 5 + seed) * math.sin(t * 3.1 + seed * 2)
    box = skia.Rect(x, y, x + w, y + h)
    if lit:
        c.drawRect(box, ink(shader=linear((x, y), (x, y + h), ["#ffd98a", "#e08a35"]), a=warm))
        glow(c, x + w / 2, y + h / 2, w * 2.0, "#ff9d3c", 0.28 * warm)
    else:
        c.drawRect(box, ink("#141a2e"))
    c.drawRect(box, ink(frame, stroke=max(4, w * 0.1)))
    c.drawLine(x + w / 2, y, x + w / 2, y + h, ink(frame, stroke=max(2.5, w * 0.05)))
    c.drawLine(x, y + h * 0.45, x + w, y + h * 0.45, ink(frame, stroke=max(2.5, w * 0.05)))


def door(c, x, y, w, h, col="#5b3522", swing=0.0, inside="#2a1408"):
    """A door standing on y; `swing` 0 shut, 1 wide open with light behind it."""
    arch = skia.Path()
    arch.addRoundRect(skia.Rect(x, y - h, x + w, y + 40), w * 0.42, w * 0.42)
    c.save()
    c.clipRect(skia.Rect(x - 30, y - h - 30, x + w + 30, y))
    c.drawPath(arch, ink(shader=linear((0, y - h), (0, y), ["#ffcf7c", "#a4551f"]) if swing > 0.02 else None, col=None if swing > 0.02 else inside))
    c.save()
    c.clipPath(arch, True)
    with at(c, x, y, 1 - 0.8 * swing, 1):
        cut(c, poly([(0, -h - 5), (w, -h - 5 - 40 * swing), (w, 45 * swing), (0, 0)]), dark(col, 0.25 * swing), edge=0.8)
        for i in range(1, 4):
            c.drawLine(w * i / 4, -h, w * i / 4, 0, ink(dark(col, 0.6), stroke=3))
        c.drawCircle(w * 0.84, -h * 0.45, w * 0.045, ink("#c9a050"))
    c.restore()
    c.drawPath(arch, ink("#2c1b13", stroke=12))
    c.restore()


def house(c, x, y, w, h, wall="#d9c39a", roof="#8a3b2a", seed=0, t=0, lit=0.6, beam="#3f281c", swing=0.0, front=True):
    """A timber-framed town house standing on y."""
    r = random.Random(seed)
    floors = max(2, round(h / 190))
    fh = h / floors
    for f in range(floors):
        out = f * 13
        x0, x1, y1 = x - out, x + w + out, y - f * fh
        y0 = y1 - fh
        cut(c, poly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)]), wall if f else mix(wall, "#8d8378", 0.45), lit=0.05, shade=0.2)
        c.drawRect(skia.Rect(x0 - 5, y1 - 13, x1 + 5, y1 + (6 if f else 0)), ink(beam))
        n = max(2, round(w / 118))
        for i in range(n + 1):
            bx = lerp(x0 + 6, x1 - 6, i / n)
            c.drawLine(bx, y0, bx, y1, ink(beam, stroke=11))
        for i in range(n):
            a, b = lerp(x0 + 6, x1 - 6, i / n), lerp(x0 + 6, x1 - 6, (i + 1) / n)
            if f == 0 and front and i == n // 2:
                door(c, a + 14, y, b - a - 28, fh * 0.82, r.choice(["#5b3522", "#3e4f3a", "#6b2f2a"]), swing)
            elif (r.random() < 0.72 and f) or (f == 0 and n > 2):
                ww, wh = (b - a) * 0.52, fh * 0.44
                window(c, (a + b - ww) / 2, y0 + fh * 0.24, ww, wh, r.random() < lit, t, seed + i + f * 7, beam)
            else:
                c.drawLine(a, y1, b, y0, ink(beam, stroke=9))
                if r.random() < 0.6:
                    c.drawLine(b, y1, a, y0, ink(beam, stroke=9))
    top, o = y - h, floors * 13 + 16
    peak = w * r.uniform(0.62, 0.85)
    tri = [(x - o, top + 8), (x + w / 2, top - peak), (x + w + o, top + 8)]
    cut(c, poly([(x - o + 22, top + 4), (x + w / 2, top - peak + 24), (x + w + o - 22, top + 4)]), wall, shade=0.3)
    c.drawLine(x + w / 2, top - peak + 20, x + w / 2, top, ink(beam, stroke=9))
    c.drawLine(x + w * 0.2, top - peak * 0.33, x + w * 0.8, top - peak * 0.33, ink(beam, stroke=9))
    window(c, x + w / 2 - w * 0.1, top - peak * 0.28, w * 0.2, peak * 0.2, r.random() < lit, t, seed + 50, beam)
    c.drawPath(poly(tri, False), ink(roof, stroke=26))
    c.drawPath(poly(tri, False), ink(light(roof, 0.25), 0.5, stroke=5))


def smoke(c, x, y, t, col="#8a86a8", a=0.35, s=1.0):
    for i in range(7):
        u = (t * 0.16 + i / 7) % 1
        c.drawCircle(x + (60 * u + 16 * math.sin(u * 6 + t)) * s, y - 230 * u * s, (10 + 40 * u) * s, ink(col, a * (1 - u), blur=9))


def skyline(c, y, col, t=0, seed=1, n=17, s=1.0, lit=0.5, x0=-250, x1=W + 250):
    """The whole town seen from afar: roofs, two church towers, town wall."""
    r = random.Random(seed)
    for row in range(3):
        rc = mix(col, "#0c0a18", 0.18 * row)
        by = y - (2 - row) * 46 * s
        for i in range(n):
            x = lerp(x0, x1, (i + r.uniform(0.1, 0.9)) / n)
            w, h = r.uniform(70, 118) * s, r.uniform(80, 165) * s
            p = poly([(x - w / 2, by + 90 * s), (x - w / 2, by - h * 0.5), (x, by - h * 0.5 - w * 0.75), (x + w / 2, by - h * 0.5), (x + w / 2, by + 90 * s)])
            cut(c, p, rc, lit=0.1, shade=0.3, edge=0.5)
            for k in range(2):
                if r.random() < lit:
                    wx, wy = x + r.choice([-0.24, 0.1]) * w, by - h * 0.42 + k * 42 * s
                    c.drawRect(skia.Rect(wx, wy, wx + 12 * s, wy + 18 * s), ink("#ffbe5c", 0.75 + 0.2 * math.sin(t * 3 + x)))
                    glow(c, wx + 6 * s, wy + 9 * s, 34 * s, "#ff9d3c", 0.3)
            if r.random() < 0.16 and row < 2:
                smoke(c, x + w * 0.2, by - h * 0.5 - w * 0.5, t + x, s=0.7 * s)


def steeple(c, x, y, s, col, roof):
    cut(c, poly([(x - 42 * s, y), (x - 42 * s, y - 300 * s), (x + 42 * s, y - 300 * s), (x + 42 * s, y)]), col, vertical=False)
    cut(c, poly([(x - 56 * s, y - 296 * s), (x - 26 * s, y - 400 * s), (x, y - 590 * s), (x + 26 * s, y - 400 * s), (x + 56 * s, y - 296 * s)]), roof, vertical=False)
    c.drawLine(x, y - 585 * s, x, y - 640 * s, ink(roof, stroke=5 * s))
    c.drawLine(x - 14 * s, y - 620 * s, x + 14 * s, y - 620 * s, ink(roof, stroke=5 * s))
    for k in (-1, 1):
        c.drawRoundRect(skia.Rect(x + k * 18 * s - 8 * s, y - 270 * s, x + k * 18 * s + 8 * s, y - 215 * s), 8 * s, 8 * s, ink("#17131f"))


def cobbles(c, y0, y1, col="#4b4658", seed=2, x0=-700, x1=W + 700):
    c.drawRect(skia.Rect(x0, y0, x1, y1), ink(shader=linear((0, y0), (0, y1), [col, dark(col, 0.55)])))
    r, y = random.Random(seed), y0 + 12
    while y < y1:
        k = (y - y0) / (y1 - y0)
        w = 44 + 95 * k
        x = x0 + r.uniform(0, w)
        while x < x1:
            ww = w * r.uniform(0.7, 1.2)
            if r.random() < 0.7:
                c.drawRoundRect(skia.Rect(x, y, x + ww * 0.88, y + w * 0.26), w * 0.12, w * 0.12, ink(mix(col, r.choice(["#8d86a0", "#1c1826", "#6d6478"]), 0.4), 0.42))
            x += ww
        y += w * 0.33


def water(c, y0, y1, t, top="#28407a", low="#0a1030", seed=3, shine="#b9c8ff", n=70, moon_x=None):
    c.drawRect(skia.Rect(-700, y0, W + 700, y1), ink(shader=linear((0, y0), (0, y1), [top, low])))
    r = random.Random(seed)
    for _ in range(n):
        k = r.random() ** 1.5
        y = lerp(y0 + 8, y1, k)
        x = (r.uniform(0, 2100) + t * (18 + 60 * k)) % 2100 - 500
        w = (30 + 130 * k) * (0.75 + 0.25 * math.sin(t * 1.5 + x * 0.02))
        c.drawLine(x - w, y, x + w, y, ink(shine, 0.07 + 0.13 * r.random(), stroke=2 + 5 * k))
    if moon_x is not None:
        for i in range(22):
            y = lerp(y0 + 12, y1 - 120, (i / 22) ** 1.3)
            w = (26 + i * 5) * (0.6 + 0.4 * math.sin(t * 2.3 + i * 1.9))
            c.drawLine(moon_x - w, y, moon_x + w, y, ink("#f3ecd4", 0.5 - i * 0.017, stroke=5))


def ripple(c, x, y, u, s=1.0, col="#cfe0ff"):
    if 0 < u < 1:
        for k in (0, 0.25):
            v = clamp(u - k)
            c.drawOval(skia.Rect(x - 95 * v * s, y - 22 * v * s, x + 95 * v * s, y + 22 * v * s), ink(col, 0.6 * (1 - u), stroke=3.5))


def splash(c, x, y, u, s=1.0, col="#d6e6ff"):
    if 0 < u < 1:
        for k in range(9):
            a = -math.pi * (0.15 + 0.7 * k / 8)
            v = (150 + 50 * (k % 3)) * s
            c.drawCircle(x + math.cos(a) * v * u, y + math.sin(a) * v * u * 1.5 + 260 * s * u * u, (8 - 6 * u) * s, ink(col, 0.9 * (1 - u)))
        ripple(c, x, y, u, s, col)


def shadow(c, x, y, w, a=0.4):
    c.drawOval(skia.Rect(x - w, y - w * 0.13, x + w, y + w * 0.15), ink("#04030a", a, blur=7))


def lantern(c, x, y, t, s=1.0, on=1.0, swing=5):
    fl = on * (0.85 + 0.15 * math.sin(t * 9) * math.sin(t * 5.3))
    with at(c, x, y, s, turn=swing * math.sin(t * 1.7)):
        c.drawLine(0, 0, 0, 62, ink("#15111a", stroke=5))
        cut(c, poly([(-34, 78), (0, 48), (34, 78)]), "#241c26")
        if on > 0.02:
            c.drawRect(skia.Rect(-24, 78, 24, 146), ink(shader=radial(0, 116, 46, [("#fff2b8", 1), ("#f39a34", 1)]), a=0.4 + 0.6 * fl))
        else:
            c.drawRect(skia.Rect(-24, 78, 24, 146), ink("#1c2032"))
        for k in (-26, 0, 26):
            c.drawLine(k, 78, k, 146, ink("#19131c", stroke=5))
        cut(c, poly([(-34, 146), (34, 146), (24, 160), (-24, 160)]), "#241c26")
        if on > 0.02:
            glow(c, 0, 112, 420, "#ffa23c", 0.62 * fl)


def candle(c, x, y, t, s=1.0, reach=520):
    with at(c, x, y, s):
        cut(c, poly([(-13, 0), (-13, -82), (13, -78), (13, 0)]), "#efe3c4")
        cut(c, smooth([(-36, -2), (0, 9), (36, -2), (28, 10), (-28, 10)]), "#8a6a35")
        k = 4 * math.sin(t * 8) + 2 * math.sin(t * 13)
        c.drawPath(smooth([(-9, -92), (k * 0.5 - 4, -118), (k, -140), (k * 0.5 + 6, -114), (9, -92), (0, -84)]), ink("#ffd36b"))
        c.drawPath(smooth([(-4, -92), (k * 0.4, -116), (4, -92), (0, -87)]), ink("#fff8dc"))
        glow(c, 0, -110, reach * (1 + 0.03 * math.sin(t * 9)), "#ff9f3d", 0.66)


# ---------- the cast ----------
def rat(c, x, y, s, t, run=1.0, way=1, col="#4a4250", seed=0, look=0.0):
    """A rat with its feet on y. `run` 0 sits and sniffs."""
    f = seed * 1.7
    hop = abs(math.sin(t * 13 + f)) * 7 * run
    with at(c, x, y - hop * s, way * s, s):
        tail = [(-44, -18), (-70, -14 - 8 * math.sin(t * 7 + f)), (-96, -22 + 12 * math.sin(t * 7 + f + 1)), (-126, -20 + 16 * math.sin(t * 7 + f + 2))]
        c.drawPath(smooth(tail, False), ink("#a8717a", stroke=5))
        for k, lx in enumerate((-30, -16, 20, 32)):
            sw = 15 * math.sin(t * 26 + f + k * 2.1) * run
            c.drawLine(lx, -11, lx + sw, 1 + hop, ink(dark(col, 0.4), stroke=6))
        up = -10 * (1 - run) * (0.6 + 0.4 * math.sin(t * 2 + f)) - 14 * look
        body = smooth([(-50, -20), (-36, -46), (-2, -54 + up * 0.3), (28, -44 + up), (52, -36 + up), (72, -20 + up), (54, -12 + up), (24, -6), (-32, -5)])
        cut(c, body, col, lit=0.22, shade=0.35)
        c.drawCircle(27, -50 + up, 13, ink(light(col, 0.14)))
        c.drawCircle(28, -49 + up, 7.5, ink("#b98288"))
        c.drawCircle(50, -32 + up, 4.6, ink("#140d14"))
        c.drawCircle(51.4, -33.4 + up, 1.8, ink("#ffd9a0"))
        c.drawCircle(72, -20 + up + math.sin(t * 17 + f), 4, ink("#d98f98"))
        for k in (-7, 0, 7):
            c.drawLine(64, -21 + up, 88, -23 + up + k, ink("#d8ccd6", 0.5, stroke=1.4))


SKIN = ("#f0c8a0", "#e6b48a", "#f4d3b4", "#d9a378", "#c98f66")
HAIR = ("#5a3420", "#c98a3a", "#2a1c1c", "#8c4a24", "#e0b45c", "#6d5140")
CLOTH = ("#b5473a", "#3f6f86", "#c9973b", "#5f7d4a", "#8a5080", "#cf7b4a", "#476a9a", "#a8505e")


def eye(c, x, y, r, look=(0, 0), shut=0.0, trance=0.0, wide=0.0, t=0):
    if shut > 0.8:
        c.drawPath(smooth([(x - r, y), (x, y + r * 0.45), (x + r, y)], False), ink("#2a1820", stroke=max(2.5, r * 0.3)))
        return
    ry = r * (1.18 + 0.25 * wide) * (1 - shut)
    c.drawOval(skia.Rect(x - r, y - ry, x + r, y + ry), ink(mix("#fffaf0", "#c9ffe6", trance)))
    if trance > 0.5:
        glow(c, x, y, r * 3.2, "#7dffc4", 0.55 * trance)
        c.drawCircle(x, y, r * 0.34, ink("#39b98a"))
    else:
        p = r * (0.56 - 0.18 * wide)
        px, py = x + look[0] * r * 0.4, y + look[1] * r * 0.4
        c.drawCircle(px, py, p, ink("#20131a"))
        c.drawCircle(px + p * 0.35, py - p * 0.35, p * 0.32, ink("#ffffff"))


def mouth(c, x, y, w, kind, t=0):
    lip = "#4a1a1c"
    if kind == "talk":
        o = abs(math.sin(t * 9) * math.sin(t * 5.3 + 1))
        kind, h = "open", 4 + 17 * o
    else:
        h = {"open": 17, "laugh": 16 + 6 * math.sin(t * 16)}.get(kind, 0)
    if kind in ("open", "laugh"):
        top = 0 if kind == "laugh" else -h * 0.5
        ww = w * (1.25 if kind == "laugh" else 0.8)
        c.drawPath(smooth([(x - ww, y + top), (x, y + top - (0 if kind == "laugh" else 4)), (x + ww, y + top), (x + ww * 0.55, y + h), (x, y + h * 1.25), (x - ww * 0.55, y + h)]), ink(lip))
        c.drawOval(skia.Rect(x - ww * 0.45, y + h * 0.55, x + ww * 0.45, y + h * 1.2), ink("#b5474c"))
    else:
        d = {"smile": 0.42, "sad": -0.4, "flat": 0.02}.get(kind, 0.1) * w
        c.drawPath(smooth([(x - w, y - d * 0.5), (x, y + d * 0.7), (x + w, y - d * 0.5)], False), ink(lip, stroke=max(3, w * 0.22)))


def folk(c, x, y, s, t, seed=0, age="child", phase=None, way=1, mood="smile", look=(0.3, 0), brow=0.0, trance=0.0, shut=None,
         left=None, right=None, dance=0.0, hat=None, cloth=None, girl=None, hair=None, skin=None, wide=0.0, flat=None, back=False, lean=0.0, belly=0.0, dress="tunic", mask=False, hat_col=None, beard=True, stride=None, rest=0.0, raised=1.0, elbow=None):
    """A person. `dress` is tunic, coat (1700s to today) or robe (to the ankles); returns both hands' places on the page.
    `phase` is the walk (None stands): use walk(pixels travelled, stride) and give the same `stride`, or the feet slide; `left`/`right` are hand places from the shoulder.
    `rest` 0..1 brings a walk to a stand and `raised` 0..1 moves the hands to `left`/`right`, so that nothing snaps.
    `elbow` 0 keeps the elbow low during the whole move, 1 underneath a raised hand; left out, it follows the hand."""
    r = random.Random(seed * 77 + 5)
    cloth, skin, hair = cloth or r.choice(CLOTH), skin or r.choice(SKIN), hair or r.choice(HAIR)
    rg = r.random() < 0.5
    girl = rg if girl is None else girl
    legs, body, head = {"child": (62, 96, 54), "adult": (128, 178, 56)}[age]
    f = r.uniform(0, TAU)
    bob = 2.2 * math.sin(t * 2.3 + f)
    if phase is not None:
        bob = lerp(4 - abs(math.sin(phase)) * 7 - abs(math.sin(phase)) * 26 * dance, bob, rest)
    pace = (stride / s) if stride else legs * 0.6
    if shut is None:
        shut = 1.0 if (t + f) % 3.4 < 0.12 and trance < 0.5 else 0.0
    if flat:
        cloth = skin = hair = flat
    hands = {}
    lo = dark(mix(cloth, "#4a3426", 0.6), 0.2) if not flat else flat
    lean = lean + (7 * math.sin(phase) * dance * (1 - rest) if phase is not None else 0)
    tilt = math.radians(lean)
    with at(c, x, y, way * s, s, turn=way * lean):
        hip, sh = -legs + bob, -legs - body + bob
        for k in (0, 1):
            sx = (-1 if k else 1) * (15 if age == "child" else 20)
            if phase is None:
                fx, fy = sx, 0
            else:
                fx, fy = step(phase + k * math.pi, pace, legs * (0.2 + 0.3 * dance))
                fx, fy = lerp(fx + sx * 0.3, sx, rest), fy * (1 - rest)
            if tilt:  # the body leans, the feet stay flat on the ground
                fx, fy = fx * math.cos(tilt) + fy * math.sin(tilt), fy * math.cos(tilt) - fx * math.sin(tilt)
            bone = legs * (0.505 if phase is None else lerp(0.53, 0.505, rest))
            kx, ky, fx, fy = joint(sx * 0.7, hip, fx, fy, bone, bone, -1)
            limb(c, sx * 0.7, hip, kx, ky, 13, 11, lo)
            limb(c, kx, ky, fx, fy - 6, 11, 9, lo)
            cut(c, smooth([(fx - 14, fy - 15), (fx + 6, fy - 17), (fx + 27, fy - 5), (fx + 25, fy + 1), (fx - 14, fy + 1)]), flat or "#3a251c")
        w0, w1 = (25, 47) if age == "child" else (40 + belly * 0.5, 66 + belly)
        low = hip + (legs * 0.78 if dress == "robe" else 16 if not girl else legs * 0.45)
        sway = 5 * math.sin(t * 1.4 + 1) if phase is None else lerp(5 * math.sin(phase + 1), 5 * math.sin(t * 1.4 + 1), rest)

        def arm(side, target):
            ax, ay = side * (w0 - 3), sh + 16
            n = 46 if age == "child" else 82
            if target is None or raised < 1:
                sw = -math.cos((phase or 0) + (0 if side > 0 else math.pi)) * n * clamp(pace / legs, 0.25, 0.7) * (1 - rest) if phase is not None else 0
                sw += 6 * math.sin(t * 1.5 + side) * (rest if phase is not None else 1)
                hang = (side * n * 0.26 + sw, n * 1.92 - abs(sw) * 0.4)
                target = hang if target is None else (lerp(hang[0], target[0], raised), lerp(hang[1], target[1], raised))
            # a low hand has its elbow out, a raised one has it underneath; in between it turns over, it never jumps
            up = ramp(-target[1], -n * 0.85, -n * 0.45) * ramp(target[0] * side, -n * 0.2, n * 0.1)
            up = up if elbow is None else elbow
            ex, ey, hx, hy = joint(ax, ay, ax + target[0], ay + target[1], n, n, -side)
            ux, uy, _, _ = joint(ax, ay, ax + target[0], ay + target[1], n, n, side)
            ex, ey = lerp(ex, ux, up), lerp(ey, uy, up)
            limb(c, ax, ay, ex, ey, 13, 12, dark(cloth, 0.14) if not flat else flat)
            limb(c, ex, ey, hx, hy, 12, 10, dark(cloth, 0.08) if not flat else flat)
            c.drawCircle(hx, hy, 11.5, ink(skin))
            hands[side] = (x + way * s * (hx * math.cos(tilt) - hy * math.sin(tilt)), y + s * (hx * math.sin(tilt) + hy * math.cos(tilt)))

        arm(-1, left)
        tunic = smooth([(-w0, sh + 6), (0, sh - 4), (w0, sh + 6), (w1 * 0.86 + belly * 0.4, lerp(sh, low, 0.6)), (w1 + sway, low), (0, low + 7), (-w1 + sway, low), (-w1 * 0.86, lerp(sh, low, 0.6))])
        cut(c, tunic, cloth, lit=0.14, shade=0.3)
        if not flat:
            c.save()
            c.clipPath(tunic, True)
            c.drawRect(skia.Rect(-120, sh - 20, -w0 * 0.3, low + 20), ink("#06040c", 0.13))
            by = lerp(sh, low, 0.62)
            if dress == "tunic":
                c.drawRect(skia.Rect(-140, by, 140, by + 12), ink("#3a2418"))
            elif dress == "coat" and not back:
                c.drawPath(poly([(-w0 * 0.42, sh - 6), (w0 * 0.62, sh - 6), (w0 * 0.12, sh + (low - sh) * 0.34)]), ink("#e8e0d0"))
                c.drawLine(w0 * 0.12, sh + (low - sh) * 0.34, w0 * 0.12, low + 10, ink(dark(cloth, 0.6), stroke=3.5))
                for k in range(3):
                    c.drawCircle(w0 * 0.12 + 9, sh + (low - sh) * (0.46 + k * 0.17), 3.6, ink("#d6b46a"))
            elif dress == "robe":
                c.drawRect(skia.Rect(-140, low - 13, 140, low - 4), ink(light(cloth, 0.45), 0.8))
                c.drawPath(smooth([(-w0 * 0.6, sh), (4, sh + 30), (w0 * 0.7, sh)], False), ink(light(cloth, 0.45), 0.8, stroke=7))
            if girl and dress == "tunic" and not back:
                c.drawPath(smooth([(-w0 * 0.55, by + 8), (w0 * 0.75, by + 8), (w1 * 0.6, low + 4), (-w1 * 0.4, low + 4)]), ink("#ece0c6", 0.92))
            c.restore()
        # head
        hy = sh - head * 0.86
        c.drawRect(skia.Rect(-10, sh - 14, 12, sh + 9), ink(dark(skin, 0.22) if not flat else flat))
        long = girl and hat != "hood"
        if long:
            cut(c, smooth([(-head * 0.98, hy - 12), (0, hy - head * 1.1), (head * 0.98, hy - 12), (head * 0.92, hy + head * 1.05), (head * 0.4, hy + head * 0.9), (-head * 0.5, hy + head * 0.95), (-head * 1.02, hy + head * 1.05)]), dark(hair, 0.15) if not flat else flat)
        face = smooth([(-head * 0.86, hy - 8), (-head * 0.5, hy - head * 0.86), (head * 0.5, hy - head * 0.86), (head * 0.88, hy - 6), (head * 0.68, hy + head * 0.66), (0, hy + head * 0.93), (-head * 0.66, hy + head * 0.66)])
        cut(c, face, skin if not back else hair, lit=0.18, shade=0.16)
        if not flat and not back:
            dx = head * 0.13
            for k in (-1, 1):
                ex = dx + k * head * 0.36
                eye(c, ex, hy + 2, head * 0.17, look, shut, trance, wide, t)
                b = -brow * k * 7
                c.drawLine(ex - head * 0.19, hy - head * 0.33 - b, ex + head * 0.19, hy - head * 0.33 + b, ink(dark(hair, 0.3), stroke=5))
                c.drawCircle(dx + k * head * 0.52, hy + head * 0.36, head * 0.13, ink("#e0705a", 0.28))
            c.drawPath(smooth([(dx + 1, hy + 7), (dx + 9, hy + 20), (dx - 1, hy + 21)], False), ink(dark(skin, 0.4), stroke=3.4))
            mouth(c, dx, hy + head * 0.52, head * 0.26, mood, t)
            if age == "adult" and not girl and beard:
                cut(c, smooth([(-head * 0.62, hy + head * 0.34), (dx, hy + head * 0.72), (head * 0.82, hy + head * 0.34), (head * 0.6, hy + head * 0.95), (dx, hy + head * 1.35), (-head * 0.5, hy + head * 0.95)]), hair)
                mouth(c, dx, hy + head * 0.6, head * 0.22, mood if mood != "flat" else "sad", t)
        if not back:
            fringe = [(-head * 0.94, hy + 6), (-head * 0.9, hy - head * 0.6), (-head * 0.3, hy - head * 1.08), (head * 0.45, hy - head * 1.02), (head * 0.94, hy - head * 0.5), (head * 0.92, hy - 4), (head * 0.7, hy - head * 0.36), (head * 0.3, hy - head * 0.52), (-head * 0.15, hy - head * 0.42), (-head * 0.62, hy - head * 0.3)]
            cut(c, smooth(fringe), hair, lit=0.2, shade=0.1)
        if mask and not flat and not back:
            mx = head * 0.13
            for k in (-1, 1):
                c.drawLine(mx + k * head * 0.5, hy + head * 0.3, k * head * 0.84, hy + head * 0.02, ink("#dfe6ea", stroke=3.5))
            cut(c, smooth([(mx - head * 0.54, hy + head * 0.2), (mx, hy + head * 0.12), (mx + head * 0.54, hy + head * 0.2), (mx + head * 0.44, hy + head * 0.74), (mx, hy + head * 0.88), (mx - head * 0.48, hy + head * 0.74)]), "#eef3f5", shade=0.12)
        top = hy - head * 0.78
        kind = hat if hat is not None else r.choice(["cap", "", "hood", "", "coif"])
        hc = flat or (hat_col or r.choice(CLOTH))
        if kind == "cap":
            cut(c, smooth([(-head * 0.98, top + 14), (-head * 0.6, top - head * 0.55), (head * 0.3, top - head * 0.6), (head * 0.98, top + 12), (0, top + 4)]), hc)
            c.drawPath(smooth([(-head, top + 14), (0, top + 3), (head, top + 12)], False), ink(dark(hc, 0.3), stroke=12))
        elif kind == "hood":
            for_hood = smooth([(-head * 0.98, hy + 10), (-head * 0.95, hy - head * 0.72), (-head * 0.2, hy - head * 1.2), (head * 0.6, hy - head * 1.08), (head * 1.02, hy - head * 0.3), (head * 0.84, hy - head * 0.28), (head * 0.3, hy - head * 0.66), (-head * 0.4, hy - head * 0.62), (-head * 0.72, hy + 4)])
            cut(c, for_hood, hc)
        elif kind == "coif":
            cut(c, smooth([(-head * 0.98, hy + 4), (-head * 0.8, hy - head * 0.85), (0, hy - head * 1.18), (head * 0.8, hy - head * 0.85), (head * 0.98, hy - 6), (head * 0.6, hy - head * 0.5), (0, hy - head * 0.62), (-head * 0.62, hy - head * 0.44)]), flat or "#e8dfca")
        elif kind in ("wide", "tricorn", "school"):
            h0, br = {"wide": (0.62, 1.5), "tricorn": (0.42, 1.42), "school": (0.55, 1.2)}[kind]
            cut(c, smooth([(-head * 0.8, top + 10), (-head * 0.68, top - head * h0), (head * 0.6, top - head * h0), (head * 0.8, top + 10)]), hc)
            lift = 26 if kind == "tricorn" else 0
            cut(c, smooth([(-head * br, top + 4 - lift), (-head * 0.6, top - 2), (0, top - 8 + lift * 0.2), (head * 0.6, top - 2), (head * br, top + 4 - lift), (head * 0.6, top + 17), (0, top + 15), (-head * 0.6, top + 17)]), dark(hc, 0.15))
        elif kind == "turban":
            cut(c, smooth([(-head * 0.98, top + 16), (-head * 1.02, top - head * 0.35), (0, top - head * 0.75), (head * 1.02, top - head * 0.35), (head * 0.98, top + 14), (0, top + 6)]), hc)
            for k in (0, 1, 2):
                c.drawPath(smooth([(-head * 0.95, top + 8 - k * 14), (0, top - 6 - k * 17), (head * 0.95, top - 4 - k * 14)], False), ink(dark(hc, 0.3), 0.6, stroke=3))
        elif kind == "mayor":
            cut(c, smooth([(-head * 1.35, top + 6), (-head * 1.15, top - head * 0.6), (0, top - head * 0.95), (head * 1.2, top - head * 0.55), (head * 1.35, top + 8), (0, top - 4)]), "#5c1f38")
            c.drawPath(smooth([(-head * 1.1, top + 12), (0, top), (head * 1.1, top + 12)], False), ink("#cfa04a", stroke=15))
            c.drawPath(smooth([(head * 0.9, top - 10), (head * 1.5, top - 60), (head * 1.7, top - 118 + 5 * math.sin(t * 3))], False), ink("#e9dfc8", stroke=13))
        if belly and not flat:
            c.drawPath(smooth([(-w0 * 0.7, sh + 6), (6, sh + 62), (w0 * 0.8, sh + 6)], False), ink("#e2b04f", stroke=9))
            c.drawCircle(6, sh + 68, 15, ink("#f0c566"))
        arm(1, right)
    return hands.get(-1), hands.get(1)


PIED = ("#a8322e", "#d39b35", "#2f6f73", "#6b3d74", "#5f7a3c", "#c8653a", "#31508a")


def patches(c, path, colours, x0, y0, x1, y1, size=44, shift=0.0):
    """The coat of many colours: diamonds sewn together, cut to the coat."""
    c.save()
    c.clipPath(path, True)
    i0 = 0
    for j, y in enumerate(range(int(y0) - size, int(y1) + size * 2, int(size * 0.92))):
        for i, x in enumerate(range(int(x0) - size * 2, int(x1) + size * 2, size)):
            col = colours[(i * 3 + j * 5 + (i * j) % 3) % len(colours)]
            cx = x + (size / 2 if j % 2 else 0) + shift * (y - y0) * 0.1
            d = poly([(cx, y - size * 0.96), (cx + size / 2, y), (cx, y + size * 0.96), (cx - size / 2, y)])
            c.drawPath(d, ink(col))
            c.drawPath(d, ink("#1c1018", 0.55, stroke=2.4))
    c.drawRect(skia.Rect(x0 - 200, y0 - 200, x1 + 200, y1 + 200), ink(shader=linear((x0, 0), (x1, 0), [("#05030a", 0.62), ("#05030a", 0.12), ("#ffe6b0", 0.06)])))
    c.drawRect(skia.Rect(x0 - 200, y0 - 200, x1 + 200, y1 + 200), ink(shader=linear((0, y0), (0, y1), [("#05030a", 0), ("#05030a", 0.5)])))
    c.restore()
    c.drawPath(path, ink("#140c14", 0.8, stroke=3))


def fingers(c, x, y, aim, col, spread=1.0, curl=0.0, t=0, s=1.0):
    """A long thin hand; `aim` in degrees."""
    with at(c, x, y, s, turn=aim):
        cut(c, smooth([(-6, -9), (14, -10), (20, 0), (14, 10), (-6, 8)]), col)
        for k in range(4):
            a = (k - 1.5) * 0.23 * spread
            l = (34, 42, 40, 30)[k]
            m = (18 + math.cos(a) * l * 0.55, (k - 1.5) * 5 + math.sin(a) * l * 0.55)
            e = (m[0] + math.cos(a + curl) * l * 0.62, m[1] + math.sin(a + curl) * l * 0.62 + 1.5 * math.sin(t * 9 + k * 2))
            c.drawPath(poly([(16, (k - 1.5) * 5), m, e], False), ink(dark(col, 0.42), stroke=8.5))
            c.drawPath(poly([(16, (k - 1.5) * 5), m, e], False), ink(col, stroke=6))


def piper(c, x, y, s, t, way=1, phase=None, pose="play", coat="pied", eyes=0.0, flat=None, lean=0.0, hand=None, smile=0.0, blow=1.0, stride=None, rest=0.0, lift=1.0):
    """The Piper, side on and far too tall. `phase` and `stride` as for folk. pose: play, stand, reach (`hand` = place from the shoulder).
    `rest` 0..1 brings a walk to a stand, `lift` 0..1 brings the pipe up to the mouth."""
    pale = flat or "#cfc4b2"
    leg = flat or ("#2a2030" if coat == "pied" else "#1b241c")
    bob = 3 * math.sin(t * 1.8) if phase is None else lerp(6 - abs(math.sin(phase)) * 11, 3 * math.sin(t * 1.8), rest)
    sway = math.sin(t * 2.1) * 12 + (0 if phase is None else math.sin(phase * 2) * 15 * (1 - rest))
    with at(c, x, y, way * s, s):
        hx, hy = -6, -322 + bob
        sx, sy = 16 + lean * 2.2, -560 + bob + abs(lean) * 0.9
        for k in (1, 0):
            if phase is None:
                fx, fy = 30 - 62 * k, 0
            else:
                fx, fy = step(phase + k * math.pi, stride / s if stride else 190, 46)
                fx, fy = lerp(fx + 6, 30 - 62 * k, rest), fy * (1 - rest)
            kx, ky, fx, fy = joint(hx + 6, hy, fx, fy - 12, 163, 163, -1)
            col = leg if (flat or not k) else dark(leg, 0.3)
            limb(c, hx + 6, hy, kx, ky, 19, 13, col)
            limb(c, kx, ky, fx, fy, 13, 9, col)
            shoe = smooth([(fx - 17, fy - 9), (fx + 4, fy - 13), (fx + 44, fy - 1), (fx + 74, fy - 18), (fx + 60, fy + 7), (fx + 28, fy + 13), (fx - 17, fy + 13)])
            cut(c, shoe, flat or ("#7a2f28" if coat == "pied" else "#2b1b14"))
        mx, my = sx + 42 + lean * 0.5, sy - 42
        px, py = mx + 128, my + 74 + 3 * math.sin(t * 6)
        low = (-22 + sway * 0.3, 262)
        far, near_ = (sx + 50 + sway * 0.4, sy + 262), (sx + low[0], sy + low[1])
        p0, p1 = (near_[0] - 6, near_[1] - 24), (near_[0] + 26, near_[1] + 130)

        def arm(near, target):
            ax, ay = sx + (6 if near else 16), sy + 22
            ex, ey, bx, by = joint(ax, ay, target[0], target[1], 128, 128, 1)
            col = flat or ((PIED[0] if near else PIED[3]) if coat == "pied" else ("#33513a" if near else "#223829"))
            limb(c, ax, ay, ex, ey, 21, 16, col)
            limb(c, ex, ey, bx, by, 17, 13, flat or dark(col, 0.12))
            cut(c, smooth([(bx - 15, by - 13), (bx + 7, by - 16), (bx + 9, by + 13), (bx - 13, by + 17)]), flat or ("#d39b35" if coat == "pied" else "#7a2f28"))
            fingers(c, bx, by, math.degrees(math.atan2(by - ey, bx - ex)) + (12 if pose == "play" else 0), pale, 0.7 if pose == "play" else 1.0, 0.75 if pose == "play" else 0.2, t if pose == "play" else 0, 0.92)

        if pose == "play":
            arm(False, (lerp(far[0], px - 34, lift), lerp(far[1], py - 6, lift)))
        else:
            arm(False, far)
        # coat with long tails
        k = sway
        shape = smooth([(sx - 30, sy + 2), (sx + 8, sy - 10), (sx + 40, sy + 12), (sx + 46, sy + 95), (hx + 34, hy - 28), (hx + 62 + k * 0.3, hy + 96), (hx + 40 + k * 0.6, hy + 172), (hx + 4 + k * 0.4, hy + 108), (hx - 40 + k, hy + 208), (hx - 74 + k * 0.8, hy + 120), (hx - 40, hy - 34), (sx - 52, sy + 90)])
        if flat:
            c.drawPath(shape, ink(flat))
        else:
            patches(c, shape, PIED if coat == "pied" else ("#2f4c36", "#28412f", "#375a40"), sx - 90, sy, sx + 70, hy + 200, 46)
            c.drawPath(smooth([(hx - 44, hy - 36), (hx - 2, hy - 22), (hx + 38, hy - 30)], False), ink("#2a1812", stroke=15))
            c.drawCircle(hx + 24, hy - 25, 9, ink("#d6a549"))
        # neck, head, collar
        limb(c, sx + 6, sy + 6, sx + 15, sy - 34, 14, 12, flat or dark(pale, 0.25))
        with at(c, sx + 18, sy - 64, 1, turn=5 * math.sin(t * 1.9) + (5 * lift if pose == "play" else 0) + lean * 0.35):
            skull = smooth([(-32, -36), (4, -50), (30, -36), (31, -15), (62, 9), (33, 13), (33, 27), (20, 52), (2, 50), (-17, 24), (-34, 2)])
            cut(c, skull, pale, lit=0.18, shade=0.3)
            if not flat:
                c.drawPath(smooth([(3, 12), (12, 30), (8, 46), (-8, 26)]), ink("#3a2a35", 0.4))
                c.drawCircle(16, -8, 11.5, ink("#241824", 0.92))
                c.drawCircle(18, -8, 4.2 + 1.6 * eyes, ink(mix("#d9cfae", "#ffc23c", eyes)))
                if eyes:
                    glow(c, 18, -8, 64, "#ffb02e", 0.8 * eyes)
                if pose != "play":
                    c.drawPath(smooth([(33, 24), (20, 27 + 3 * smile), (4 - 8 * smile, 25 - 13 * smile)], False), ink("#3b161c", stroke=4))
            hc = flat or ("#372447" if coat == "pied" else "#b32a25")
            for dx in (-25, -34):
                c.drawPath(smooth([(dx, -30), (dx - 10, 4), (dx - 4 + sway * 0.3, 44)], False), ink(flat or "#241820", stroke=12))
            crown = smooth([(-38, -34), (-32, -78), (-56, -124), (-90 + sway * 0.4, -150), (-34, -136), (14, -96), (36, -36)])
            cut(c, crown, hc)
            cut(c, smooth([(-78, -22), (-40, -44), (30, -46), (84, -20), (36, -29), (-30, -26)]), dark(hc, 0.12) if not flat else flat)
            c.drawPath(smooth([(-38, -43), (0, -47), (34, -43)], False), ink(flat or "#d39b35", stroke=9))
            fea = [(-20, -50), (-56, -92), (-112 - sway * 0.5, -108), (-164 - sway, -88 + sway * 0.4)]
            c.drawPath(smooth(fea, False), ink(flat or ("#c8453a" if coat == "pied" else "#e8dcc0"), stroke=15))
            c.drawPath(smooth(fea, False), ink("#1c1018", 0.0 if flat else 0.5, stroke=2.5))
        cut(c, poly([(sx - 36, sy + 12), (sx - 10, sy - 14), (sx + 8, sy + 26), (sx + 24, sy - 12), (sx + 46, sy + 16), (sx + 16, sy + 42), (sx - 14, sy + 38)]), flat or ("#2f6f73" if coat == "pied" else "#7a2f28"))
        if pose == "play":
            pipe(c, lerp(p0[0], mx, lift), lerp(p0[1], my, lift), lerp(p1[0], px, lift), lerp(p1[1], py, lift), flat)
            arm(True, (lerp(near_[0], px - 72, lift), lerp(near_[1], py - 30, lift)))
        else:
            if pose == "stand" or hand is None:
                hand = low
            if pose == "stand":
                pipe(c, *p0, *p1, flat)
            arm(True, (sx + hand[0], sy + hand[1]))
    return x + way * s * px, y + s * py


def pipe(c, ax, ay, bx, by, flat=None):
    limb(c, ax, ay, bx, by, 6, 9, flat or "#c79a55")
    if not flat:
        for k in range(1, 7):
            u = 0.25 + k * 0.1
            c.drawCircle(lerp(ax, bx, u), lerp(ay, by, u), 3.2, ink("#2a1810"))
        for u in (0.12, 0.93):
            c.drawCircle(lerp(ax, bx, u), lerp(ay, by, u), 9.5, ink("#8a3b2a"))


def piper_face(c, x, y, s, t, smile=0.2, eyes=0.5, play=False, coat="pied", look=(0, 0), shut=0.0, turn=0.0, dim=0.0):
    """The Piper up close, looking at us."""
    pale = mix("#cfc2ae", "#4b4860", dim * 0.6)
    hc = "#372447" if coat == "pied" else "#a32723"
    br = 6 * math.sin(t * 1.7)
    with at(c, x, y, s, turn=turn):
        coatp = smooth([(-480, 900), (-420, 520 + br), (-210, 370 + br), (0, 420), (210, 370 + br), (420, 520 + br), (480, 1400), (-480, 1400)])
        patches(c, coatp, PIED if coat == "pied" else ("#2f4c36", "#28412f", "#375a40"), -480, 340, 480, 1400, 110)
        limb(c, 0, 440, 0, 200, 78, 66, dark(pale, 0.42))
        for i in range(9):
            a = -1 + i / 4
            cut(c, poly([(a * 150 - 45, 330 + 40 * (1 - a * a)), (a * 150 + 45, 330 + 40 * (1 - a * a)), (a * 270, 480 + 60 * (1 - a * a) + br)]), (PIED[i % 7] if coat == "pied" else ("#7a2f28", "#5c241f")[i % 2]))
        for k in (-1, 1):
            for j in range(4):
                q = 6 * math.sin(t * 1.5 + j)
                c.drawPath(smooth([(k * (150 + j * 11), -140), (k * (192 + j * 14), 40), (k * (168 + j * 17) + q, 240 + j * 12)], False), ink(mix("#241820", "#4a3548", j * 0.2), stroke=22))
        face = smooth([(-168, -160), (-90, -250), (90, -250), (168, -160), (163, -20), (132, 90), (104, 200), (44, 296), (0, 312), (-44, 296), (-104, 200), (-132, 90), (-163, -20)])
        cut(c, face, pale, lit=0.1, shade=0.35)
        c.save()
        c.clipPath(face, True)
        for k in (-1, 1):
            c.drawPath(smooth([(k * 172, 0), (k * 112, 62), (k * 62, 190), (k * 96, 252), (k * 180, 160)]), ink("#2c2030", 0.42, blur=9))
        c.drawRect(skia.Rect(-220, -270, -30, 330), ink(shader=linear((-200, 0), (-20, 0), [("#100818", 0.55), ("#100818", 0)])))
        c.drawRect(skia.Rect(-220, -270, 220, -40), ink(shader=linear((0, -215), (0, -40), [("#0a0612", 0.95), ("#0a0612", 0)])))
        c.restore()
        for k in (-1, 1):
            ex, ey = k * 74, -48
            c.drawOval(skia.Rect(ex - 58, ey - 46, ex + 58, ey + 46), ink("#1b101c", 0.86, blur=7))
            if shut < 0.9:
                h = 25 * (1 - shut)
                almond = smooth([(ex - 43, ey + 4), (ex, ey - h), (ex + 43, ey - 2 * k), (ex, ey + h * 0.86)])
                c.drawPath(almond, ink(mix("#d8ceb4", "#ffdf8a", eyes)))
                c.save()
                c.clipPath(almond, True)
                ix, iy = ex + look[0] * 15, ey + look[1] * 8
                c.drawCircle(ix, iy, 20, ink(mix("#7a6a3a", "#ff9d1e", eyes)))
                c.drawOval(skia.Rect(ix - 5, iy - 18, ix + 5, iy + 18), ink("#0b0509"))
                c.drawCircle(ix + 7, iy - 8, 4.5, ink("#fff8e0"))
                c.restore()
                if eyes:
                    glow(c, ex, ey, 190, "#ff9d1e", 0.55 * eyes)
            c.drawPath(smooth([(ex - 45, ey + 4), (ex, ey - 27 * (1 - shut) + 6 * shut), (ex + 45, ey - 2)], False), ink("#170c16", stroke=9))
            c.drawPath(smooth([(ex - 38, ey + 37), (ex, ey + 48), (ex + 38, ey + 34)], False), ink("#50384a", 0.7, stroke=5))
            c.drawPath(smooth([(ex - k * 48, ey - 38 + 12 * smile), (ex + k * 5, ey - 62), (ex + k * 62, ey - 58 - 16 * smile)], False), ink("#1d121c", stroke=15))
        cut(c, smooth([(-18, -42), (18, -42), (26, 60), (43, 116), (14, 138), (0, 144), (-14, 138), (-43, 116), (-26, 60)]), pale, lit=0.24, shade=0.24, edge=0.22)
        for k in (-1, 1):
            c.drawOval(skia.Rect(k * 19 - 9, 121, k * 19 + 9, 133), ink("#2c1820"))
        if play:
            puff = 5 * math.sin(t * 7)
            for k in (-1, 1):
                c.drawCircle(k * 72, 186, 38 + puff, ink(light(pale, 0.15), 0.6, blur=10))
            c.drawOval(skia.Rect(-26, 186, 26, 212), ink("#3b161c"))
            limb(c, 0, 200, 16, 740, 25, 37, "#c79a55")
            for j in range(6):
                c.drawCircle(3 + j * 2, 350 + j * 52, 10, ink("#2a1810"))
            for j, yy in enumerate((222, 690)):
                c.drawRoundRect(skia.Rect(-37 + j * 12, yy, 40 + j * 12, yy + 24), 9, 9, ink("#8a3b2a"))
            for k in (-1, 1):
                for j in range(4):
                    lift = 17 * max(0, math.sin(t * (6 + j) + j * 2 + k))
                    fy = 380 + j * 47 + (112 if k > 0 else 0)
                    pts = [(k * 235, fy + 70), (k * 128, fy - 22 - lift), (k * 6 + 8, fy - lift)]
                    c.drawPath(smooth(pts, False), ink(dark(pale, 0.6), stroke=37))
                    c.drawPath(smooth(pts, False), ink(mix(pale, "#8d7a86", 0.08 * j), stroke=30))
                    c.drawCircle(k * 20 + 8, fy - lift - 3, 8, ink("#efe6d6", 0.7))
        else:
            w, up = 56 + 44 * smile, 40 * smile
            lip = smooth([(-w, 206 - up), (-w * 0.5, 219), (0, 224), (w * 0.5, 219), (w, 206 - up)], False)
            if smile > 0.5:
                o = (smile - 0.5) * 2
                gap = smooth([(-w, 206 - up), (-w * 0.5, 212), (0, 216), (w * 0.5, 212), (w, 206 - up), (w * 0.5, 221 + 24 * o), (0, 227 + 27 * o), (-w * 0.5, 221 + 24 * o)])
                c.drawPath(gap, ink("#e6d9b8"))
                c.save()
                c.clipPath(gap, True)
                for j in range(-8, 9):
                    c.drawLine(j * 16, 170, j * 15, 270, ink("#4a2a28", 0.8, stroke=3))
                c.restore()
                c.drawPath(gap, ink("#2c1016", stroke=7))
            else:
                c.drawPath(lip, ink("#3b161c", stroke=9))
            for k in (-1, 1):
                c.drawPath(smooth([(k * w, 178 - up), (k * (w + 8), 200 - up), (k * (w + 1), 222 - up)], False), ink("#50384a", 0.7, stroke=6))
        crown = smooth([(-196, -190), (-178, -370), (-120, -500), (60, -600), (210, -640 + br), (150, -480), (190, -330), (196, -190)])
        cut(c, crown, hc, lit=0.1, shade=0.4)
        c.drawPath(smooth([(-190, -222), (0, -262), (190, -222)], False), ink("#c08c30", stroke=40))
        fea = [(-170, -250), (-270, -420), (-390, -500 + br * 2), (-520, -470 + br * 3)]
        c.drawPath(smooth(fea, False), ink("#c8453a" if coat == "pied" else "#e8dcc0", stroke=48))
        c.drawPath(smooth(fea, False), ink("#24121a", 0.7, stroke=5))
        cut(c, smooth([(-440, -120 + br), (-250, -212), (0, -240), (250, -212), (440, -120 - br), (250, -158), (0, -176), (-250, -158)]), dark(hc, 0.18), lit=0.12)


def snow(c, t, n=90, seed=3, speed=120, a=0.8, y1=H):
    r = random.Random(seed)
    for _ in range(n):
        z, f = r.uniform(0.35, 1), r.uniform(0, TAU)
        x = (r.uniform(0, W + 200) - t * 34 * z + 24 * math.sin(t + f)) % (W + 200) - 100
        y = (r.uniform(0, y1) + t * speed * z) % y1
        c.drawCircle(x, y, 1.5 + 4.6 * z, ink("#eef3ff", a * z))


def rain(c, t, n=110, seed=3, a=0.3, col="#c8d6ff"):
    r = random.Random(seed)
    for _ in range(n):
        z = r.uniform(0.4, 1)
        x, y = (r.uniform(0, W + 300) - t * 200 * z) % (W + 300) - 100, (r.uniform(0, H + 200) + t * 1500 * z) % (H + 200) - 100
        c.drawLine(x, y, x - 9 * z, y + 62 * z, ink(col, a * z, stroke=2.6 * z))


def bare_tree(c, x, y, s, col="#1c1826", seed=1, t=0.0):
    r = random.Random(seed)

    def grow(ax, ay, ang, ln, w, d):
        a = ang + 0.012 * math.sin(t * 1.4 + d) * (6 - d)
        bx, by = ax + math.cos(a) * ln, ay + math.sin(a) * ln
        limb(c, ax, ay, bx, by, w, w * 0.68, col, edge=0)
        if d:
            for k in (-1, 1):
                grow(bx, by, a + k * r.uniform(0.25, 0.62), ln * r.uniform(0.62, 0.82), w * 0.64, d - 1)

    grow(x, y, -math.pi / 2, 170 * s, 23 * s, 5)


def tombstone(c, x, y, s, col="#8a8fa4", kind=0, snowy=True, lean=0):
    with at(c, x, y, s, turn=lean):
        if kind == 1:
            cut(c, poly([(-13, 0), (-13, -92), (-48, -92), (-48, -118), (-13, -118), (-13, -160), (13, -160), (13, -118), (48, -118), (48, -92), (13, -92), (13, 0)]), col)
            top = [(-48, -119), (48, -119)]
        else:
            p = skia.Path()
            p.addRoundRect(skia.Rect(-52, -138, 52, 60), 46, 46)
            c.save()
            c.clipRect(skia.Rect(-80, -160, 80, 0))
            cut(c, p, col)
            c.restore()
            for k in range(3):
                c.drawLine(-28 + 5 * k, -88 + k * 21, 28 - 5 * k, -88 + k * 21, ink(dark(col, 0.45), 0.7, stroke=4))
            top = [(-38, -128), (0, -141), (38, -128)]
        if snowy:
            c.drawPath(smooth(top, False), ink("#eef3ff", stroke=15))
            c.drawOval(skia.Rect(-74, -11, 74, 13), ink("#dfe8fb"))


def bones(c, x, y, s, turn=0, col="#e4dcc6"):
    """A skeleton lying down, head at the top."""
    with at(c, x, y, s, turn=turn):
        for k in (-1, 1):
            limb(c, k * 34, 75, k * 54, 190, 8, 7, col)
            limb(c, k * 54, 190, k * 22, 262, 7, 6, col)
            limb(c, k * 20, 262, k * 26, 400, 11, 9, col)
            limb(c, k * 26, 400, k * 24, 520, 9, 7, col)
        limb(c, 0, 40, 0, 250, 8, 8, col)
        for i in range(6):
            w = 46 - abs(i - 2) * 5
            c.drawPath(smooth([(-w, 104 + i * 21), (-w * 0.7, 84 + i * 21), (0, 80 + i * 21), (w * 0.7, 84 + i * 21), (w, 104 + i * 21)], False), ink(dark(col, 0.12), stroke=8))
        cut(c, smooth([(-42, 258), (0, 240), (42, 258), (26, 290), (0, 280), (-26, 290)]), col)
        cut(c, smooth([(-44, -22), (-34, -62), (0, -76), (34, -62), (44, -22), (28, 10), (22, 36), (-22, 36), (-28, 10)]), col)
        for k in (-1, 1):
            c.drawOval(skia.Rect(k * 18 - 12, -30, k * 18 + 12, -2), ink("#231a22"))
        c.drawPath(poly([(-6, 12), (0, 0), (6, 12)]), ink("#231a22"))
        for k in range(-2, 3):
            c.drawLine(k * 8, 22, k * 8, 35, ink("#4a3a3a", stroke=2.4))


def fire(c, x, y, s, t, reach=600):
    for k, (col, w) in enumerate((("#d8481e", 1.0), ("#f49a2c", 0.7), ("#ffe48a", 0.38))):
        h = 190 * s * w * (1 + 0.12 * math.sin(t * 11 + k))
        q = [20 * s * w * math.sin(t * 9 + k * 2 + j) for j in range(3)]
        c.drawPath(smooth([(x - 74 * s * w, y), (x - 66 * s * w, y - h * 0.42), (x - 26 * s * w + q[0], y - h * 0.62), (x + q[1], y - h), (x + 28 * s * w + q[2], y - h * 0.58), (x + 68 * s * w, y - h * 0.4), (x + 74 * s * w, y)]), ink(col))
    glow(c, x, y - 70 * s, reach * (1 + 0.04 * math.sin(t * 10)), "#ff9a3a", 0.7)
    r = random.Random(4)
    for i in range(14):
        u = (t * r.uniform(0.3, 0.7) + i / 14) % 1
        c.drawCircle(x + 60 * s * math.sin(u * 7 + i), y - 60 * s - 460 * s * u, 4 * (1 - u) + 1, ink("#ffc86a", 1 - u, mode=skia.BlendMode.kScreen))


# ---------- finish ----------
_grain = {}


def finish(c, n, a=0.05, dark_edges=0.75):
    """Paper grain, dark corners."""
    vignette(c, dark_edges)
    if not _grain:
        r = np.random.default_rng(4)
        for k in range(4):
            g = np.clip(r.normal(128, 46, (H // 2, W // 2)), 0, 255).astype(np.uint8)
            _grain[k] = skia.Image.fromarray(np.dstack([g, g, g, np.full_like(g, 255)]).copy())
    p = skia.Paint(BlendMode=skia.BlendMode.kOverlay, Alphaf=a * 2)
    c.drawImageRect(_grain[(n // 3) % 4], skia.Rect(0, 0, W, H), skia.SamplingOptions(skia.FilterMode.kLinear), p)
