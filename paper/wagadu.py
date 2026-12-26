"""The Snake That Made It Rain Gold: Bida and the fall of Wagadu, a Soninke legend. Silent paper-puppet film."""
from paper_film import cue, run
from paper_kit import *

DARK_ = ("#6b4228", "#7d4e30", "#5a3622", "#8a5a38")
HAIR_ = "#17100f"
ROBES = ("#e8e0cc", "#3a5f96", "#c98a2e", "#8a3a34", "#4f7a5a", "#6a4a86")


def person(c, x, y, s, t, seed, **k):
    girl = k.pop("girl", bool(seed % 2))
    k = {"girl": girl, "dress": "robe", "hat": "turban", "hat_col": ROBES[(seed + 2) % 6], "cloth": ROBES[seed % 6], "beard": not girl and seed % 3 == 0, **k}
    return folk(c, x, y, s, t, seed, "adult", hair=HAIR_, skin=DARK_[seed % 4], **k)


def sia(c, x, y, s, t, **k):
    hand = folk(c, x, y, s, t, 4, "adult", girl=True, dress="robe", hat="", hair=HAIR_, skin="#7d4e30", cloth="#f0e6d0", **{"mood": "sad", "brow": -0.8, **k})
    hy = y - s * (128 + 178 + 48)
    c.drawPath(smooth([(x - 50 * s, hy - 14 * s), (x, hy - 42 * s), (x + 50 * s, hy - 14 * s)], False), ink("#f0c04a", stroke=10 * s))
    c.drawCircle(x + 5 * s, hy - 36 * s, 8 * s, ink("#d0402e"))
    for q in (-1, 1):
        c.drawCircle(x + q * 51 * s, hy + 30 * s, 9 * s, ink("#f0c04a"))
    c.drawPath(smooth([(x - 26 * s, y - 296 * s), (x + 3 * s, y - 268 * s), (x + 30 * s, y - 296 * s)], False), ink("#f0c04a", stroke=9 * s))
    return hand


def lover(c, x, y, s, t, **k):
    k = {"mood": "flat", "brow": 0.8, "look": (0.7, 0), **k}
    return folk(c, x, y, s, t, 9, "adult", girl=False, beard=False, hat="turban", hat_col="#e8e0cc", cloth="#2f5f86", hair=HAIR_, skin="#5a3622", **k)


def sword(c, x, y, s, turn, shine=0.0):
    with at(c, x, y, s, turn=turn):
        cut(c, smooth([(-13, -14), (-12, -200), (0, -262), (12, -200), (13, -14)]), "#c8d0d8", vertical=False)
        c.drawLine(0, -20, 0, -235, ink("#8a94a4", stroke=4))
        cut(c, poly([(-42, -16), (42, -16), (42, 0), (-42, 0)]), "#d0a040")
        limb(c, 0, 2, 0, 52, 9, 9, "#5a3018")
        if shine:
            glow(c, 0, -150, 170, "#fff2c0", shine)


def mud_tower(c, x, y, w, h, col, t=0, lit=0):
    """Mud-brick with wooden beams poking out, as in the old towns of the Sahel."""
    p = smooth([(x - w * 0.54, y + 6), (x - w * 0.47, y - h * 0.55), (x - w * 0.36, y - h), (x, y - h - w * 0.24), (x + w * 0.36, y - h), (x + w * 0.47, y - h * 0.55), (x + w * 0.54, y + 6)])
    cut(c, p, col, lit=0.14, shade=0.34)
    for j in range(max(1, int(h // 105))):
        for i in range(-1, 2):
            bx, by = x + i * w * 0.24, y - 78 - j * 100
            limb(c, bx, by, bx + 24, by - 4, 5, 4, "#4a2c1a", edge=0)
    c.drawRoundRect(skia.Rect(x - w * 0.1, y - w * 0.52, x + w * 0.1, y + 20), w * 0.1, w * 0.1, ink("#ffb84a" if lit else "#3a2014"))


def city(c, y, t, col="#c98a4e", seed=2, n=9, s=1.0, x0=-160, x1=W + 160, lit=0):
    r = random.Random(seed)
    for row in range(2):
        for i in range(n):
            x = lerp(x0, x1, (i + r.uniform(0.2, 0.8)) / n)
            mud_tower(c, x, y - (1 - row) * 60 * s, r.uniform(100, 170) * s, r.uniform(110, 330 if row == 0 else 190) * s, mix(col, "#5a3040" if row == 0 else "#e0a868", 0.24), t, lit and r.random() < 0.6)


def acacia(c, x, y, s, t, col="#4a6a34", trunk="#4a3222"):
    limb(c, x, y, x + 8 * s, y - 150 * s, 13 * s, 9 * s, trunk)
    for k in (-1, 0, 1):
        limb(c, x + 8 * s, y - 145 * s, x + (8 + k * 82) * s, y - 240 * s, 8 * s, 4 * s, trunk, edge=0)
    w = 6 * math.sin(t)
    for dx, dy, q in ((-95, -236, 1), (85, -248, 0.95), (0, -272, 1.15)):
        cut(c, smooth([(x + (dx - 95 * q) * s + w, y + (dy + 12) * s), (x + (dx - 45 * q) * s + w, y + (dy - 32) * s), (x + (dx + 40 * q) * s + w, y + (dy - 34) * s), (x + (dx + 95 * q) * s + w, y + (dy + 12) * s), (x + dx * s + w, y + (dy + 22) * s)]), col, edge=0.2)


def snake_head(c, x, y, s, t, turn=0, open_=0.0, eyes=1.0, dead=False):
    """Bida's head, side on, looking right."""
    col = "#23262e"
    with at(c, x, y, s, turn=turn):
        if not dead and (t * 1.4) % 2 < 0.9:
            q = 14 * math.sin(t * 22)
            c.drawPath(smooth([(150, 26), (230, 30 + q), (290, 14 + q)], False), ink("#d0303a", stroke=7))
            c.drawPath(smooth([(230, 30 + q), (286, 46 + q)], False), ink("#d0303a", stroke=6))
        j = 74 * open_
        cut(c, smooth([(-110, 34), (0, 52), (130, 40 + j), (172, 36 + j), (150, 64 + j), (20, 86 + j * 0.6), (-110, 72)]), "#3c4048")
        if open_ > 0.05:
            c.drawPath(smooth([(-60, 34), (150, 20), (150, 42 + j), (0, 58 + j * 0.2)]), ink("#7a1a26"))
            for k in (0, 1):
                c.drawPath(poly([(118 + k * 24, 22), (128 + k * 24, 22 + 52 * min(1, open_ + 0.3)), (138 + k * 24, 22)]), ink("#f6ecd0"))
        cut(c, smooth([(-150, 46), (-150, -46), (-60, -88), (50, -76), (150, -26), (184, 8), (168, 34), (60, 42), (-60, 50)]), col, lit=0.2, shade=0.35)
        for k in range(5):
            c.drawPath(poly([(-118 + k * 36, -62), (-98 + k * 36, -84), (-78 + k * 36, -60), (-98 + k * 36, -38)]), ink("#c8942e", 0.75))
        c.drawCircle(156, -4, 6, ink("#0a0a0e"))
        c.drawOval(skia.Rect(38, -52, 92, -12), ink(mix("#5a5a5a", "#ffc830", eyes)))
        c.drawOval(skia.Rect(60, -52, 71, -12), ink("#120808"))
        c.drawPath(smooth([(26, -48), (66, -66), (106, -34)], False), ink("#0e1016", stroke=13))
        if eyes:
            glow(c, 65, -32, 130, "#ffa81e", 0.8 * eyes)


def snake_body(c, pts, w0, w1):
    """A thick, patterned body along the points."""
    dense = []
    for i in range(len(pts) - 1):
        a, b, d, e = pts[max(0, i - 1)], pts[i], pts[i + 1], pts[min(len(pts) - 1, i + 2)]
        for k in range(12):
            u = k / 12
            dense.append(tuple(0.5 * (2 * b[q] + (d[q] - a[q]) * u + (2 * a[q] - 5 * b[q] + 4 * d[q] - e[q]) * u * u + (3 * b[q] - a[q] - 3 * d[q] + e[q]) * u ** 3) for q in (0, 1)))
    dense.append(pts[-1])
    n = len(dense)
    for i, (x, y) in enumerate(dense):
        c.drawCircle(x, y, lerp(w0, w1, i / n) + 4, ink("#08090e"))
    for i, (x, y) in enumerate(dense):
        c.drawCircle(x, y, lerp(w0, w1, i / n), ink("#23262e"))
    for i, (x, y) in enumerate(dense):
        c.drawCircle(x - 0.25 * lerp(w0, w1, i / n), y - 0.3 * lerp(w0, w1, i / n), lerp(w0, w1, i / n) * 0.52, ink("#3a404c"))
    for i in range(3, n - 2, 6):
        (x, y), (x2, y2), w = dense[i], dense[i + 1], lerp(w0, w1, i / n)
        with at(c, x, y, w / 50, turn=math.degrees(math.atan2(y2 - y, x2 - x))):
            c.drawPath(poly([(-34, 0), (0, -34), (34, 0), (0, 34)]), ink("#c8942e", 0.85))
            c.drawPath(poly([(-17, 0), (0, -17), (17, 0), (0, 17)]), ink("#23262e"))


def well(c, x, y, s, front=True):
    with at(c, x, y, s):
        if not front:
            c.drawOval(skia.Rect(-250, -170, 250, -60), ink("#6a4a34"))
            c.drawOval(skia.Rect(-212, -156, 212, -76), ink("#060308"))
            return
        p = skia.Path()
        p.moveTo(-250, -116)
        p.cubicTo(-200, -42, 200, -42, 250, -116)
        p.lineTo(236, 40)
        p.cubicTo(180, 110, -180, 110, -236, 40)
        p.close()
        cut(c, p, "#a87848")
        c.save()
        c.clipPath(p, True)
        for j in range(4):
            for i in range(-4, 5):
                xx = i * 74 + (j % 2) * 37
                c.drawRoundRect(skia.Rect(xx - 34, -84 + j * 44 + 26 * (1 - (xx / 260) ** 2), xx + 34, -48 + j * 44 + 26 * (1 - (xx / 260) ** 2)), 10, 10, ink("#5a3824", 0.35))
        c.restore()
        c.drawPath(smooth([(-250, -116), (-130, -72), (0, -60), (130, -72), (250, -116)], False), ink("#d0a068", stroke=15))


def dusk(c, t, cam, night_=False):
    sky(c, ["#10122e", "#33305e", "#7a4a62"] if night_ else ["#7a3a5a", "#d8694a", "#f8b85a", "#ffe09a"], 1250)
    if night_:
        stars(c, t, 5, 120, 850)
    with layer(c, cam, 0.15):
        if night_:
            moon(c, 830, 320, 78)
        else:
            glow(c, 620, 900, 620, "#ffe8a0", 0.8)
            c.drawCircle(620, 900, 130, ink("#fff2c4"))
        clouds(c, t, "#3a3058" if night_ else "#c85a5a", 470, 4, 6, 0.55)


def s_parade(c, t, T):
    cam = (-25 + 50 * t / T, 0, 1.03 + 0.05 * t / T)
    dusk(c, t, cam)
    with layer(c, cam, 0.5):
        hills(c, 1080, 30, "#c87a4a", 3, low="#a05a3a")
        city(c, 1180, t, "#c0763f", 5, 10, 1.15, lit=1)
    with layer(c, cam, 0.9):
        acacia(c, 60, 1370, 1.5, t)
        acacia(c, 1010, 1350, 1.2, t)
        hills(c, 1330, 12, "#d8944e", 4, low="#7a4226")
    with layer(c, cam, 1):
        go = 84 * t
        for i in range(9):
            x = -480 + i * 170 + go
            if i == 4:
                continue
            y = 1590 + (i % 2) * 60
            shadow(c, x, y, 85, 0.3)
            hand = person(c, x, y, 1.35, t, 20 + i, phase=walk(go, 66) + i * 2, stride=66, mood="flat" if i % 2 else "sad", brow=-0.5, right=(52, 10))[1]
            if i % 2 == 0:
                c.drawLine(hand[0], hand[1] + 120, hand[0] + 8, hand[1] - 260, ink("#5a3824", stroke=10))
                fire(c, hand[0] + 9, hand[1] - 250, 0.38, t + i, 260)
        x = -480 + 4 * 170 + go
        shadow(c, x, 1630, 85, 0.3)
        sia(c, x, 1630, 1.45, t, phase=walk(go, 66), stride=66, look=(0.6, 0.6))
    specks(c, t, a=0.5)


def s_bida(c, t, T):
    k = ease((t - 1.0) / (T * 0.55))
    cam = (0, 60 * (1 - k), 1.0 + 0.08 * t / T)
    dusk(c, t, cam, True)
    with layer(c, cam, 0.5):
        hills(c, 1130, 30, "#3a2f56", 3)
        city(c, 1190, t, "#4a3a58", 5, 10, 0.8, lit=1)
    with layer(c, cam, 1):
        hills(c, 1330, 12, "#5a4458", 4, low="#1c1220")
        well(c, 540, 1660, 1.5, False)
        if k > 0:
            w = 60 * math.sin(t * 1.2)
            top = lerp(1560, 560, k)
            c.save()
            c.clipRect(skia.Rect(-500, -500, 1600, 1545))
            snake_body(c, [(540, 1760), (560 + w * 0.4, lerp(1700, 1330, k)), (430 - w, lerp(1640, 1040, k)), (610 + w, lerp(1600, 760, k)), (520 + w * 0.6, top)], 124, 78)
            snake_head(c, 560 + w * 0.6, top - 10, 1.5, t, turn=8 * math.sin(t * 1.1), open_=ramp(t, T * 0.65, T * 0.75))
            c.restore()
        well(c, 540, 1660, 1.5, True)
        for q in range(6):  # gold spilled around the well
            c.drawOval(skia.Rect(150 + q * 150, 1810 + (q % 3) * 24, 190 + q * 150, 1826 + (q % 3) * 24), ink("#f0c04a"))
    fog(c, t, 1600, "#a890c0", 0.2)


def nugget(c, x, y, s, turn=0):
    with at(c, x, y, s, turn=turn):
        cut(c, poly([(-15, 4), (-8, -13), (9, -12), (16, 3), (4, 14), (-9, 12)]), "#f4c23c", lit=0.4, edge=0.3)


def s_gold(c, t, T):
    cam = (0, 0, 1.03 + 0.05 * t / T)
    sky(c, ["#3a4a6a", "#8a8a88", "#e8c878"], 1200)
    with layer(c, cam, 0.15):
        clouds(c, t, "#4a5470", 300, 8, 4, 0.9)
        glow(c, 540, 900, 800, "#ffd870", 0.6)
    with layer(c, cam, 0.5):
        hills(c, 1070, 30, "#7a9a4a", 3)
        city(c, 1190, t, "#d8984e", 5, 9, 1.25)
    with layer(c, cam, 1):
        hills(c, 1310, 12, "#8aa64a", 4, low="#4a5a24")
        r = random.Random(3)
        for i in range(34):  # tall millet
            x = r.uniform(-80, 1160)
            h = r.uniform(120, 210)
            w = 8 * math.sin(t * 1.5 + x)
            c.drawPath(smooth([(x, 1420), (x + w * 0.4, 1420 - h * 0.6), (x + w, 1420 - h)], False), ink("#5a7a30", stroke=7))
            limb(c, x + w, 1420 - h, x + w * 1.3, 1420 - h - 44, 10, 7, "#d8a848", edge=0.2)
        for i, (x, y) in enumerate(((120, 1610), (330, 1690), (560, 1600), (770, 1700), (970, 1620))):
            hop = abs(math.sin(t * 5 + i)) * 24
            shadow(c, x, y, 85, 0.3)
            person(c, x, y - hop, 1.35, t, 30 + i, mood="laugh", look=(0, -0.9), left=(-52, -58 - 16 * math.sin(t * 6 + i)), right=(52, -58 - 16 * math.sin(t * 6 + i + 1)), beard=False)
        for i in range(60):
            v = r.uniform(420, 720)
            y = (r.uniform(0, 1900) + t * v) % 1900
            nugget(c, r.uniform(-60, 1140), y, r.uniform(0.7, 1.7), t * 200 * (1 if i % 2 else -1) + i * 30)
        for i in range(70):
            nugget(c, r.uniform(-60, 1140), r.uniform(1720, 1900), r.uniform(0.7, 1.4), i * 40)
    rain(c, t, 90, 3, 0.3, "#e8f0ff")


def s_sia(c, t, T):
    cam = (0, 0, 1.0 + 0.09 * ease(t / T))
    c.drawPaint(ink("#1c0e14"))
    with layer(c, cam, 1):
        c.drawRect(skia.Rect(-300, -300, 1400, 2300), ink(shader=radial(540, 760, 1100, ["#d8864a", "#7a3a34", "#2a141c"])))
        for q in (-1, 1):
            for k in range(3):
                x = 540 + q * (360 + k * 105)
                w = 9 * math.sin(t + k)
                cut(c, smooth([(x - 66, -100), (x + 66, -100), (x + 60 + w, 700), (x + 74 + w, 1960), (x - 74 + w, 1960), (x - 60 + w, 700)]), ("#8a2f34", "#6a2430", "#4a1a26")[k], vertical=False)
        for i in range(10):
            a = i / 9
            c.drawCircle(lerp(180, 900, a), 330 + 90 * math.sin(a * math.pi), 9, ink("#f0c04a"))
        s = 3.5
        x, y = 540, 2020
        sia(c, x, y, s, t, look=(0.5 * math.sin(t * 0.8), 0.3), left=(6, 158), right=(-6, 158), shut=1 if 3.2 < t < 3.35 else 0)
        for q in range(8):
            a = math.pi * (0.1 + 0.8 * q / 7)
            c.drawCircle(x + 6 + 128 * math.cos(a), y - 1015 + 108 * math.sin(a), 15, ink("#f4c84e" if q % 2 else "#d0402e"))
        tear = ramp(t, T * 0.55, T * 0.95)
        if tear:
            c.drawOval(skia.Rect(x + 95, 822 + 60 * tear, x + 109, 846 + 60 * tear), ink("#bfe4ff", 0.95))
    candle(c, 90, 1780, t, 1.6, 600)
    candle(c, 990, 1780, t + 1, 1.6, 600)


def s_hide(c, t, T):
    cam = (0, 0, 1.03 + 0.07 * t / T)
    dusk(c, t, cam, True)
    with layer(c, cam, 0.5):
        hills(c, 1110, 30, "#3a2f56", 3)
        city(c, 1180, t, "#4a3a58", 5, 10, 0.7, lit=1)
    with layer(c, cam, 1):
        hills(c, 1330, 12, "#5a4458", 4, low="#1c1220")
        acacia(c, 970, 1470, 1.9, t, "#24303a", "#1c1826")
        well(c, 770, 1560, 0.95, False)
        glow(c, 770, 1430, 240, "#ffb02e", 0.25 + 0.2 * math.sin(t * 1.5))
        well(c, 770, 1560, 0.95, True)
        r = random.Random(3)
        st = math.sin(t * 5.5)
        shadow(c, 300, 1760, 130, 0.5)
        near, far = lover(c, 300, 1760, 1.6, t, look=(0.8 if (t % 2.6) > 1.7 else 0.4, 0.8 if (t % 2.6) < 1.7 else -0.2), left=(30, 92), right=(54 + 24 * st, 42 - 13 * st), lean=6)
        sword(c, near[0] + 26, near[1] - 12, 1.05, 62, 0.35 + 0.3 * st)
        cut(c, smooth([(far[0] - 34, far[1] + 4), (far[0] + 8, far[1] - 18), (far[0] + 38, far[1] - 4), (far[0] + 4, far[1] + 20)]), "#7a7a84")
        c.drawCircle(near[0], near[1], 19, ink("#5a3622"))
        c.drawCircle(far[0], far[1] + 4, 17, ink("#5a3622"))
        if st > 0.75:
            for k in range(7):
                c.drawCircle(far[0] + 40 + 40 * math.cos(k) * r.uniform(0.6, 1.6), far[1] + 40 * math.sin(k) * r.uniform(0.6, 1.6), 5, ink("#fff0b0"))
        for i in range(26):
            x = r.uniform(-60, 620)
            h = r.uniform(120, 300)
            c.drawPath(poly([(x - 9, 1900), (x + 12 * math.sin(t * 1.4 + x), 1900 - h), (x + 9, 1900)]), ink("#120c1a"))


def s_strike(c, t, T):
    # up, back; up, back; and the third time
    a, b, d = cue(2, T * 0.28 + 0.2) - 0.2, cue(4, T * 0.55 + 0.2) - 0.2, cue(4, T * 0.8, end=True) - 0.35
    up = math.sin(math.pi * clamp(t / a)) if t < a else math.sin(math.pi * clamp((t - a) / (b - a))) if t < b else ramp(t, b, d)
    hit = t - d
    cam = (10 * math.sin(t * 60) * max(0, 1 - hit / 0.35) if hit > 0 else 0, 0, 1.04 + 0.05 * t / T)
    dusk(c, t, cam, True)
    with layer(c, cam, 0.5):
        hills(c, 1110, 30, "#3a2f56", 3)
        city(c, 1180, t, "#4a3a58", 5, 10, 0.7, lit=1)
    with layer(c, cam, 1):
        hills(c, 1330, 12, "#5a4458", 4, low="#1c1220")
        shadow(c, 985, 1640, 90, 0.4)
        sia(c, 985, 1640, 1.3, t, way=-1, look=(0.8, -0.6 * up), mood="open" if up > 0.5 else "sad", wide=up, left=(10, 20), right=(-10, 20))
        well(c, 520, 1720, 1.15, False)
        hi = 1.0 if t > b else (0.62 if t < a else 0.8)
        top = lerp(1640, 860, up * hi)
        w = 24 * math.sin(t * 1.6)
        c.save()
        c.clipRect(skia.Rect(-500, -900, 1600, 1632))
        if up > 0.02:
            snake_body(c, [(520, 1800), (540 + w, lerp(1700, 1420, up * hi)), (460 - w, lerp(1670, 1160, up * hi)), (530, top + 30)], 96, 66)
            if hit < 0:
                snake_head(c, 560, top, 1.15, t, turn=-4, open_=ramp(t, b + 0.3, d))
        c.restore()
        well(c, 520, 1720, 1.15, True)
        j = ramp(t, d - 0.45, d + 0.1)
        g = ramp(j, 0, 0.3)
        if j <= 0:
            shadow(c, 130, 1790, 110, 0.5)
            hand = lover(c, 130, 1790, 1.45, t, look=(0.8, -0.7), right=(62, 40), left=(20, 70), lean=6)[1]
            sword(c, hand[0], hand[1], 0.95, 24, 0.3)
        else:
            x, y = lerp(130, 330, j), lerp(1790, 1300, math.sin(j * math.pi * 0.62))
            hand = lover(c, x, y, 1.45, t, look=(0.9, -0.2), mood="open", brow=1.4, right=(lerp(62, 76, g), lerp(lerp(40, -50, g), 20, j)), left=(lerp(20, 60, g), lerp(lerp(70, -40, g), 30, j)), lean=lerp(6, 14, g))[1]
            sword(c, hand[0], hand[1], lerp(0.95, 1.15, g), lerp(lerp(24, -40, g), 105, j), 0.3 + 0.5 * g)
        if hit > 0:
            snake_head(c, 560 + 330 * hit, 860 - 620 * hit, 1.25, t, turn=-70 * hit, open_=1)
            q = max(0, 1 - hit / 0.4)
            c.drawPath(smooth([(330, 760), (620, 860), (830, 1130), (640, 930)]), ink("#fff6d8", 0.9 * q))
            c.drawRect(skia.Rect(-300, -300, 1400, 2300), ink("#fff2c8", 0.55 * max(0, 1 - hit / 0.16)))


def s_curse(c, t, T):
    sky(c, ["#1a0e22", "#6a1f2e", "#d0582e"], 1700)
    clouds(c, t, "#4a1a2a", 420, 6, 4, 0.8, 40)
    clouds(c, t, "#2a1020", 1200, 6, 9, 0.7, 60)
    k = t / T
    r = random.Random(4)
    for i in range(34):
        u = (r.random() + t * 0.35) % 1
        nugget(c, 420 - 700 * u + r.uniform(-60, 60), 900 + 700 * u * r.uniform(0.3, 1.3), 1.4 * (1 - 0.6 * u), i * 40 + t * 200)
    sp = 0.5 + 0.5 * math.sin(t * 11) * math.sin(t * 4.3)
    snake_head(c, 470 + 60 * math.sin(t * 1.2), 840 + 30 * math.sin(t * 1.7), 2.6 + 0.5 * k, t, turn=-10 + 5 * math.sin(t), open_=0.35 + 0.6 * sp, eyes=1)
    with layer(c, (0, 0, 1), 1):
        city(c, 1990, t, "#5a2f30", 5, 11, 0.9)
    if int(t * 2.2) % 3 == 1 and (t * 2.2) % 1 < 0.22:
        c.drawRect(skia.Rect(0, 0, W, H), ink("#ffd8b0", 0.35))


def dunes(c, t, cam, sun=True):
    sky(c, ["#c87a4a", "#eab46a", "#f8dc9c"], 1250)
    with layer(c, cam, 0.15):
        glow(c, 700, 640, 700, "#fff0b8", 0.8)
        c.drawCircle(700, 640, 88, ink("#fff6d4"))
    with layer(c, cam, 0.4):
        hills(c, 1040, 60, "#e0a35c", 3, 260, "#c8823e")


def camel(c, x, y, s, t, seed=0, travelled=0.0, stride=110):
    ph = walk(travelled, stride) + seed
    with at(c, x, y, s):
        for far in (1, 0):
            for hx, b in ((-72, 0), (72, 1.6)):
                fx, fy = step(ph + b + far * math.pi, stride / s, 22)
                fx += hx
                kx, ky, fx, fy = joint(hx, -190, fx, fy, 98, 98, -1)
                limb(c, hx, -190, kx, ky, 17, 10, dark("#a8743c", 0.3 if far else 0.05))
                limb(c, kx, ky, fx, fy, 10, 8, dark("#a8743c", 0.3 if far else 0.05))
        cut(c, smooth([(-118, -180), (-104, -246), (-40, -262), (0, -318), (44, -262), (104, -250), (116, -190), (40, -164), (-60, -164)]), "#b9834a")
        n = 5 * math.sin(ph)
        c.drawPath(smooth([(98, -222), (156, -206), (176, -282 + n), (182, -340 + n)], False), ink("#b9834a", stroke=33))
        cut(c, smooth([(164, -372 + n), (204, -372 + n), (254, -344 + n), (246, -326 + n), (194, -326 + n), (166, -340 + n)]), "#b9834a")
        c.drawCircle(202, -354 + n, 4.5, ink("#1c1010"))
        cut(c, smooth([(-62, -262), (0, -330), (62, -262), (52, -196), (-52, -196)]), ROBES[(seed + 3) % 6])
        cut(c, smooth([(-92, -232), (-52, -258), (-34, -180), (-88, -174)]), "#7a4a2c")


def s_sand(c, t, T):
    cam = (-20 + 40 * t / T, 0, 1.03)
    dunes(c, t, cam)
    k = ease(t / T)
    with layer(c, cam, 0.8):
        city(c, 1260 + 150 * k, t, "#c08850", 5, 9, 1.2)
        hills(c, 1260 - 20 * k, 40, "#e2a860", 9, 230, "#c07c3c")
    with layer(c, cam, 1):
        hills(c, 1450, 30, "#d8964c", 12, 260, "#8a4e26")
        go = 70 * t
        for i in range(3):
            x = -60 + i * 430 + go
            shadow(c, x, 1610, 160, 0.25)
            camel(c, x, 1610, 1.45, t, i, go)
        for i in range(3):
            x = 150 + i * 430 + go - 230
            shadow(c, x, 1790, 80, 0.25)
            person(c, x, 1790, 1.05, t, 50 + i, phase=walk(go, 56) + i * 2, stride=56, mood="sad", brow=-1, look=(0.4, 0.6), lean=8)
    r = random.Random(2)
    for i in range(60):  # blowing sand
        y = r.uniform(700, 1900)
        x = (r.uniform(0, 1500) + t * r.uniform(500, 1100)) % 1500 - 200
        c.drawLine(x, y, x + r.uniform(40, 130), y - 6, ink("#ffe6b0", 0.4, stroke=3))
    fog(c, t * 6, 1300, "#f0c888", 0.35, 6)


def s_alone(c, t, T):
    cam = (0, 0, 1.22 - 0.2 * ease(t / T))
    sky(c, ["#3a2350", "#b0485a", "#f0904a", "#ffd88a"], 1350)
    stars(c, t, 6, 40, 500)
    with layer(c, cam, 0.15):
        glow(c, 540, 1000, 800, "#ffdf90", 0.8)
        c.drawCircle(540, 1000 + 12 * t, 200, ink("#fff0c0"))
    with layer(c, cam, 0.5):
        for x, w, h, q in ((150, 130, 150, -7), (330, 90, 80, 5), (860, 140, 170, 9), (1010, 90, 70, -4)):
            with at(c, x, 1240, 1, turn=q):
                mud_tower(c, 0, 0, w, h, "#6a3a3c")
        hills(c, 1200, 40, "#a0503c", 3, 250, "#6a3030")
    with layer(c, cam, 1):
        p = smooth([(-400, 1640), (100, 1530), (540, 1440), (980, 1540), (1500, 1660)], False)
        p.lineTo(1500, 2400)
        p.lineTo(-400, 2400)
        p.close()
        c.drawPath(p, ink(shader=linear((0, 1440), (0, 1950), ["#7a3a34", "#2a1420"])))
        sia(c, 595, 1462, 1.25, t, way=1, mood="sad", look=(-0.7, 0.1), left=(-54, 58), right=(18, 156))
        lover(c, 470, 1462, 1.25, t, mood="flat", brow=-0.8, look=(0.8, 0.1), right=(54, 58), left=(-16, 156))
        shadow(c, 330, 1712, 130, 0.35)
        sword(c, 250, 1700, 0.95, 83)
    specks(c, t, 8, 50, "#ffe0a0", 0.6, -14)


FILM = [(s_parade, 6), (s_bida, 7), (s_gold, 7), (s_sia, 6), (s_hide, 7), (s_strike, 8), (s_curse, 6), (s_sand, 4), (s_alone, 7)]
BLACK = {0: (0.5, 0), 6: (0, 0.2), 8: (0.3, 0.8)}

if __name__ == "__main__":
    run(FILM, BLACK, __file__)
