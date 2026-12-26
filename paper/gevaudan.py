"""The Beast That Was Real: Gevaudan, France, 1764 to 1767. Silent paper-puppet film."""
from paper_film import cue, run
from paper_kit import *

FUR = "#4a2f28"


def beast(c, x, y, s, t, way=1, run_=1.0, flat=None, snarl=0.0, low=0.0, phase=None, stride=150):
    """Too big for a wolf, reddish, with a black stripe down its back. Feet on y."""
    col = flat or FUR
    ph = t * 9.5 if phase is None else phase
    if phase is not None:
        run_ = 0.3
    hop = -abs(math.sin(ph)) * 26 * run_
    with at(c, x, y, way * s, s):
        by = -190 + hop + 46 * low
        for far in (1, 0):
            for hx, base in ((-120, 0.0), (108, 2.2)):
                q = ph + base + far * 0.7
                fx = hx + (math.cos(q) * 105 * run_ if run_ else (-18 if far else 14))
                fy = -max(0, math.sin(q)) * 62 * run_
                if phase is not None:  # a prowl: each paw stays where it is put
                    fx, fy = step(phase + (math.pi if far else 0) + (0.6 * math.pi if hx > 0 else 0), stride / s, 34)
                    fx += hx
                kx, ky, fx, fy = joint(hx, by + 26, fx, fy - 8, 108, 104, -1 if hx > 0 else 1)
                lc = col if flat else dark(col, 0.42 if far else 0.18)
                limb(c, hx, by + 22, kx, ky, 38 if hx < 0 else 31, 18, lc)
                limb(c, kx, ky, fx, fy, 17, 12, lc)
                cut(c, smooth([(fx - 14, fy - 9), (fx + 14, fy - 11), (fx + 36, fy + 3), (fx + 32, fy + 10), (fx - 14, fy + 10)]), lc)
                if not flat:
                    for k in range(3):
                        c.drawLine(fx + 18 + k * 7, fy + 6, fx + 27 + k * 7, fy + 12, ink("#e8dcc0", stroke=4))
        w = 16 * math.sin(t * 4)
        cut(c, smooth([(-140, by - 26), (-215, by - 10 + w), (-292, by + 44 + w), (-318, by + 96 + w), (-262, by + 66 + w), (-196, by + 36), (-138, by + 14)]), col)
        body = smooth([(-178, by + 8), (-150, by - 52), (-40, by - 58), (70, by - 98), (142, by - 82), (166, by - 20), (120, by + 58), (20, by + 34), (-80, by + 36), (-150, by + 58)])
        cut(c, body, col, lit=0.14, shade=0.4)
        if not flat:
            c.save()
            c.clipPath(body, True)
            for k in range(8):
                c.drawLine(-120 + k * 34, by + 60, -104 + k * 34, by + 6, ink("#2a1816", 0.35, stroke=7))
            c.restore()
        for k in range(14):  # the bristling stripe
            u = k / 13
            bx, tp = lerp(-150, 130, u), by - 48 - 44 * u ** 1.6
            c.drawPath(poly([(bx - 16, tp + 14), (bx - 16, tp - 26 - 13 * math.sin(k * 2.1 + t * 3)), (bx + 18, tp + 10)]), ink(flat or "#170d10"))
        hx, hy = 190, by - 78 + 30 * low + 6 * math.sin(ph) * run_
        limb(c, 118, by - 34, hx - 18, hy + 6, 60, 44, col)
        jaw = 26 * snarl
        cut(c, smooth([(hx + 4, hy + 26), (hx + 60, hy + 34 + jaw * 0.6), (hx + 128, hy + 28 + jaw), (hx + 110, hy + 48 + jaw), (hx + 30, hy + 54 + jaw * 0.4), (hx - 24, hy + 36)]), dark(col, 0.25) if not flat else flat)
        if snarl > 0.1 and not flat:
            c.drawPath(poly([(hx + 20, hy + 20), (hx + 130, hy + 14), (hx + 122, hy + 30 + jaw), (hx + 30, hy + 38)]), ink("#5a1218"))
        cut(c, smooth([(hx - 48, hy + 24), (hx - 40, hy - 36), (hx + 4, hy - 56), (hx + 46, hy - 34), (hx + 104, hy - 12), (hx + 146, hy + 2), (hx + 140, hy + 22), (hx + 60, hy + 30), (hx, hy + 38)]), col)
        for q in (0, 1):
            ex = hx - 22 + q * 36
            cut(c, poly([(ex - 15, hy - 34), (ex - 10, hy - 92 + 8 * q), (ex + 22, hy - 42)]), dark(col, 0.2) if not flat else flat)
        if not flat:
            c.drawCircle(hx + 142, hy + 5, 11, ink("#150c10"))
            for k in range(6):
                c.drawPath(poly([(hx + 58 + k * 14, hy + 25), (hx + 64 + k * 14, hy + 25 + 13 + 7 * (k == 4)), (hx + 70 + k * 14, hy + 24)]), ink("#f2e8cc"))
            c.drawPath(smooth([(hx + 32, hy - 14), (hx + 46, hy - 24), (hx + 60, hy - 12), (hx + 46, hy - 8)]), ink("#ffc03a"))
            glow(c, hx + 46, hy - 15, 60, "#ff9a1e", 0.8)
        else:
            c.drawCircle(hx + 44, hy - 14, 6, ink("#ffc03a"))
            glow(c, hx + 44, hy - 14, 46, "#ff9a1e", 0.9)


def beast_face(c, x, y, s, t, open_=1.0, snarl=0.0):
    br = 6 * math.sin(t * 2.3)
    with at(c, x, y, s):
        r = random.Random(3)
        for k in range(46):  # mane
            a = math.pi * (0.92 + 1.16 * k / 45) + r.uniform(-0.05, 0.05)
            l = r.uniform(400, 520) + br
            c.drawPath(poly([(math.cos(a - 0.09) * 260, math.sin(a - 0.09) * 260 + 60), (math.cos(a) * l, math.sin(a) * l + 60), (math.cos(a + 0.09) * 260, math.sin(a + 0.09) * 260 + 60)]), ink(mix("#2a1614", "#5a3428", r.random())))
        for k in (-1, 1):
            cut(c, poly([(k * 110, -180), (k * 250, -430 + br), (k * 285, -110)]), "#3a211d")
            c.drawPath(poly([(k * 150, -190), (k * 238, -360 + br), (k * 252, -140)]), ink("#150a0c"))
        cut(c, smooth([(-270, -60), (-180, -230), (0, -270), (180, -230), (270, -60), (230, 130), (150, 300), (0, 360), (-150, 300), (-230, 130)]), FUR, lit=0.05, shade=0.45)
        for j in range(5):
            c.drawPath(poly([(-32 + j * 3, -250 + j * 60), (0, -190 + j * 60), (32 - j * 3, -250 + j * 60)]), ink("#150c10", 0.75))
        gape = 90 * snarl
        cut(c, smooth([(-110, 250), (110, 250), (86, 350 + gape), (0, 392 + gape), (-86, 350 + gape)]), "#2e1a18")
        if snarl > 0.05:
            c.drawPath(smooth([(-116, 226), (116, 226), (84, 320 + gape), (0, 352 + gape), (-84, 320 + gape)]), ink("#4a0e16"))
        cut(c, smooth([(-92, 10), (92, 10), (134, 170), (112, 250), (0, 276), (-112, 250), (-134, 170)]), "#5c3b30", lit=0.1, shade=0.3)
        for k in range(-4, 5):
            big = 58 if abs(k) == 3 else 30
            yy = 262 - abs(k) * 5
            c.drawPath(poly([(k * 26 - 12, yy), (k * 26, yy + big * (0.5 + 0.5 * snarl)), (k * 26 + 12, yy)]), ink("#efe4c6"))
        cut(c, smooth([(-52, 112), (0, 96), (52, 112), (26, 158), (0, 170), (-26, 158)]), "#160d11")
        for k in (-1, 1):
            c.drawOval(skia.Rect(k * 130 - 74, -96, k * 130 + 74, 34), ink("#120809", 0.8, blur=12))
            h = 34 * open_
            if h > 2:
                e = smooth([(k * 130 - 56, -26 + k * 8), (k * 130, -30 - h), (k * 130 + 56, -26 - k * 8), (k * 130, -26 + h * 0.8)])
                c.drawPath(e, ink("#ffc23a"))
                c.save()
                c.clipPath(e, True)
                c.drawCircle(k * 130 + 8 * math.sin(t), -30, 15, ink("#0c0506"))
                c.restore()
                glow(c, k * 130, -30, 230, "#ff8a1e", 0.6 * open_)
            c.drawPath(smooth([(k * 52, -52), (k * 130, -96 + 18 * snarl), (k * 206, -120)], False), ink("#170c0e", stroke=26))


def villager(c, x, y, s, t, seed, **k):
    return folk(c, x, y, s, t, seed, **{"age": "adult", "dress": "coat", "hat": "wide", "hat_col": "#4a382c", "mood": "sad", "brow": -0.9, **k})


def stone_house(c, x, y, w, h, t, seed=1, lit=0.6, snowy=False, wall="#8d857e"):
    r = random.Random(seed)
    p = poly([(x, y), (x, y - h), (x + w, y - h), (x + w, y)])
    cut(c, p, wall)
    c.save()
    c.clipPath(p, True)
    for j in range(int(h // 34) + 1):
        for i in range(int(w // 62) + 2):
            if r.random() < 0.6:
                xx, yy = x + i * 62 - (j % 2) * 31, y - h + j * 34
                c.drawRoundRect(skia.Rect(xx, yy, xx + 56, yy + 28), 9, 9, ink(mix(wall, r.choice(["#5a5458", "#b8ada0"]), 0.4), 0.7))
    c.restore()
    door(c, x + w * 0.4, y, w * 0.23, h * 0.66, "#4a3424")
    for k in (0.12, 0.74):
        window(c, x + w * k, y - h * 0.68, w * 0.15, h * 0.28, r.random() < lit, t, seed)
    roof = smooth([(x - 34, y - h + 16), (x + w * 0.2, y - h - w * 0.3), (x + w * 0.5, y - h - w * 0.4), (x + w * 0.8, y - h - w * 0.3), (x + w + 34, y - h + 16), (x + w / 2, y - h + 5)])
    cut(c, roof, "#dfe6f5" if snowy else "#7a5a38")
    if not snowy:
        for k in range(9):
            c.drawLine(x - 14 + k * (w + 28) / 8, y - h + 10, x + w * (0.22 + 0.07 * k), y - h - w * 0.28, ink("#4a3420", 0.5, stroke=4))
    cut(c, poly([(x + w * 0.72, y - h - w * 0.2), (x + w * 0.72, y - h - w * 0.5), (x + w * 0.84, y - h - w * 0.5), (x + w * 0.84, y - h - w * 0.16)]), wall)
    smoke(c, x + w * 0.78, y - h - w * 0.5, t + seed, s=0.9)


def sheep(c, x, y, s, t, way=1, seed=0, look=0.0):
    f = seed * 1.9
    with at(c, x, y, way * s, s):
        for lx in (-30, -14, 16, 30):
            c.drawLine(lx, -34, lx, 0, ink("#2c2428", stroke=9))
        p = skia.Path()
        for dx, dy, r in ((-36, -56, 27), (-12, -72, 30), (16, -72, 30), (38, -56, 26), (0, -46, 34)):
            p.addCircle(dx, dy, r)
        cut(c, skia.Simplify(p) or p, "#e6dfd0", shade=0.25)
        d = lerp(26 + 5 * math.sin(t * 3 + f), -22, look)
        cut(c, smooth([(48, -84 + d), (74, -88 + d), (96, -62 + d), (86, -46 + d), (56, -52 + d)]), "#3a3034")
        c.drawCircle(76, -70 + d, 4, ink("#fff6e0"))
        c.drawPath(smooth([(50, -82 + d), (32, -80 + d), (42, -70 + d)]), ink("#3a3034"))


def musket(c, ax, ay, bx, by, s=1.0):
    limb(c, ax, ay, bx, by, 9 * s, 4.5 * s, "#6a4428")
    c.drawLine(lerp(ax, bx, 0.35), lerp(ay, by, 0.35) - 5 * s, bx, by - 3 * s, ink("#aab0c0", stroke=5 * s))


def hillsides(c, t, cam, tones, trees="#2c4048", seed=4):
    for d, y, a, k in ((0.3, 940, 80, 0), (0.5, 1070, 60, 1), (0.75, 1200, 45, 2)):
        with layer(c, cam, d):
            hills(c, y, a, tones[k], seed + k)
            pines(c, y + 40, mix(trees, tones[k], 0.55 - 0.2 * k), seed + k, 14, (0.5 + 0.2 * k, 1.0 + 0.3 * k), t)


def s_ridge(c, t, T):
    cam = (0, 0, 1.0 + 0.12 * t / T)
    sky(c, ["#0c0f2a", "#3a2a56", "#a04a4a", "#e08a4a"], 1250)
    stars(c, t, 3, 70, 600)
    with layer(c, cam, 0.25):
        c.drawCircle(560, 760, 250, ink(shader=radial(560, 720, 280, ["#ffe2a4", "#e8904e"])))
        glow(c, 560, 760, 700, "#ff9a50", 0.5)
        clouds(c, t, "#6a3450", 560, 5, 5, 0.6)
    with layer(c, cam, 0.7):
        ridge = [(-300, 1200), (100, 1110), (420, 1000), (640, 985), (840, 1050), (1400, 1240)]
        p = smooth(ridge, False)
        p.lineTo(1400, 2300)
        p.lineTo(-300, 2300)
        p.close()
        c.drawPath(p, ink("#160c1c"))
        x = lerp(40, 590, ramp(t, -0.6, T * 0.75))
        a, b = land(ridge, x - 115), land(ridge, x + 115)
        with at(c, x, (a + b) / 2 + 9, 1, turn=math.degrees(math.atan2(b - a, 230))):
            beast(c, 0, 0, 1.0, t, flat="#160c1c", phase=walk(x, 135), stride=135)
        pines(c, 1350, "#0f0815", 6, 18, (1.0, 1.7), t)
    fog(c, t, 1420, "#c07a70", 0.18)


def s_village(c, t, T):
    cam = (-30 + 60 * t / T, 0, 1.04)
    sky(c, ["#6f8fb0", "#d8c8a8", "#f0c890"], 1100)
    with layer(c, cam, 0.15):
        clouds(c, t, "#f0e0cc", 380, 5, 3, 0.7)
    hillsides(c, t, cam, ("#8fa0a0", "#74906c", "#5d7c4e"))
    with layer(c, cam, 0.9):
        birds(c, t, 200, 560, 5)
        stone_house(c, 40, 1330, 330, 190, t, 3)
        stone_house(c, 700, 1350, 360, 200, t, 8)
        steeple(c, 520, 1330, 0.75, "#a39a90", "#5a5a68")
    with layer(c, cam, 1):
        hills(c, 1380, 12, "#5a7a42", 5, low="#24381f")
        fear = ramp(t, T * 0.45, T * 0.6)
        for i, (x, y) in enumerate(((250, 1500), (400, 1560), (150, 1610), (560, 1500), (330, 1690), (520, 1640))):
            shadow(c, x, y, 60, 0.25)
            sheep(c, x, y, 1.15 + (y - 1500) / 600, t, 1 if i % 2 or fear > 0.4 else -1, i, fear)
        hand = folk(c, 760, 1620, 1.5, t, 14, girl=True, cloth="#a8505e", hat="hood", hat_col="#e8dfca", mood="smile" if fear < 0.3 else "open", wide=fear, look=(0.3 + 0.6 * fear, 0), right=(40, 24))[1]
        c.drawLine(hand[0], hand[1] - 150, hand[0] + 8, 1625, ink("#7a5530", stroke=10))
        k = 14 * fear * math.sin(t * 17)
        r = random.Random(2)
        for i in range(46):  # something is in the long grass
            x = 860 + r.uniform(-40, 330)
            h = r.uniform(110, 260)
            y = 1690 + r.uniform(-60, 90)
            c.drawPath(poly([(x - 8, y), (x + k * 2 + r.uniform(-20, 20), y - h), (x + 8, y)]), ink(mix("#2c4426", "#58723c", r.random())))
        if fear > 0.3:
            for q in (0, 1):
                c.drawOval(skia.Rect(960 + q * 48, 1555, 978 + q * 48, 1555 + 13 * fear), ink("#ffc03a"))
                glow(c, 969 + q * 48, 1561, 60, "#ff8a1e", fear)


def s_crosses(c, t, T):
    cam = (0, -40 + 80 * t / T, 1.2 - 0.17 * ease(t / T))
    sky(c, ["#2c2c4c", "#7a4a5c", "#c87a5a"], 1150)
    with layer(c, cam, 0.15):
        clouds(c, t, "#5a3c54", 430, 7, 5, 0.7)
    hillsides(c, t, cam, ("#6a4a60", "#533c54", "#40304a"), "#241c38")
    with layer(c, cam, 1):
        birds(c, t, 250, 620, 9, "#140d1c", 2, 40)
        hills(c, 1270, 25, "#4a3a4c", 5, low="#150e1a")
        r = random.Random(6)
        spots = sorted((r.uniform(1290, 1880), r.uniform(-60, 1140)) for _ in range(70))
        for i, (y, x) in enumerate(spots):
            g = ramp(t, 0.25 + (i * 7 % 70) * T * 0.0085, 0.6 + (i * 7 % 70) * T * 0.0085)
            if g > 0 and not (300 < x < 800 and y > 1640):
                z = 0.45 + (y - 1290) / 700
                tombstone(c, x, y + 20 * (1 - g), z * g, "#8a7a80", 1, False, r.uniform(-8, 8))
        c.drawLine(330, 1760, 640, 1690, ink("#7a5530", stroke=14))
        cut(c, smooth([(560, 1740), (640, 1700), (760, 1730), (790, 1780), (680, 1770), (590, 1790)]), "#a83a3c")
    fog(c, t, 1500, "#c08a90", 0.2)


def s_witness(c, t, T):
    with layer(c, (0, 30, 1.05 + 0.08 * t / T), 1):
        c.drawRect(skia.Rect(-300, -300, 1400, 1480), ink(shader=radial(180, 1250, 1300, ["#c88a50", "#5a3828", "#1e1418"])))
        r = random.Random(4)
        for j in range(28):
            for i in range(11):
                if r.random() < 0.5:
                    x, y = -80 + i * 124 + (j % 2) * 60, -100 + j * 58
                    c.drawRoundRect(skia.Rect(x, y, x + 112, y + 48), 14, 14, ink("#2a1814", 0.3))
        k = ramp(t, 0.8, 2.6)
        fl = 1 + 0.03 * math.sin(t * 8)
        c.saveLayer(None, ink("#000000", 0.82 * k))
        beast(c, 470, 1010, 1.38 * fl, 0.2 + t * 0.25, flat="#120a0e", run_=0.5, snarl=0.8)
        c.restore()
        c.drawRect(skia.Rect(-300, 1480, 1400, 2300), ink("#2a1a14"))
        cut(c, poly([(-80, 1570), (-80, 1130), (10, 1060), (240, 1060), (330, 1130), (330, 1570)]), "#6a605c")
        c.drawPath(smooth([(0, 1570), (0, 1270), (120, 1200), (250, 1270), (250, 1570)]), ink("#140b0c"))
        fire(c, 125, 1560, 1.1, t, 900)
        g = 26 * math.sin(t * 3)
        villager(c, 560, 1740, 1.55, t, 22, girl=False, hat="", mood="talk", wide=0.9, look=(0.6, -0.4), left=(-74, -30 + g), right=(78, -34 - g), cloth="#5a6a7a")
        villager(c, 850, 1780, 1.5, t, 27, way=-1, girl=True, hat="hood", hat_col="#e0d6c0", mood="open", wide=0.8, look=(0.7, -0.3), right=(0, -20), left=(-12, 40))
        folk(c, 1000, 1830, 1.5, t, 9, way=-1, mood="open", wide=1, look=(0.8, -0.6), brow=-1, hat="")


def s_king(c, t, T):
    cam = (0, 0, 1.03 + 0.06 * t / T)
    sky(c, ["#5a88b4", "#bcd4d4", "#f2e2b8"], 1150)
    with layer(c, cam, 0.15):
        clouds(c, t, "#f4f0e6", 360, 5, 7, 0.8)
    hillsides(c, t, cam, ("#9ab0a8", "#7c9c70", "#648850"))
    with layer(c, cam, 1):
        hills(c, 1330, 10, "#b0986c", 5, low="#5a4630")
        won = ramp(t, cue(2, T * 0.55), cue(2, T * 0.55) + 0.6)
        for i in range(6):
            halt = cue(2, T * 0.5) - 0.4
            x = lerp(-900, 20, ramp(t, -0.4, halt)) + i * 175
            still = ramp(t, halt - 0.25, halt + 0.2)
            cheer = ramp(won, 0.3, 0.9)
            y = 1440 + (i % 2) * 34
            shadow(c, x, y, 70, 0.25)
            up = -60 - 20 * math.sin(t * 8 + i)
            hand = folk(c, x, y, 1.12, t, 50 + i, "adult", girl=False, dress="coat", cloth="#31508a" if i != 3 else "#a8322e", hat="tricorn", hat_col="#241f2c", phase=walk(x - i * 175, 118) + i * math.pi, stride=118, rest=still,
                        mood="laugh" if won > 0.5 else "flat", brow=0.5, look=(0.7, 0), right=(lerp(26, 46, cheer), lerp(20, up, cheer)))[1]
            musket(c, hand[0] - 14, hand[1] + 70, hand[0] + 30, hand[1] - 190)
        c.drawLine(930, 1470, 930, 900, ink("#7a5530", stroke=12))  # the king's banner
        w = [16 * math.sin(t * 4 + k) for k in range(4)]
        cut(c, smooth([(930, 905), (1010, 895 + w[0]), (1090, 912 + w[1]), (1090, 1062 + w[2]), (1010, 1050 + w[3]), (930, 1060)]), "#eee4cc")
        for k, (fx, fy) in enumerate(((965, 950), (1030, 955), (998, 1012))):
            c.drawPath(smooth([(fx, fy - 20), (fx + 9, fy), (fx + 18, fy - 6), (fx + 8, fy + 15), (fx - 8, fy + 15), (fx - 18, fy - 6), (fx - 9, fy)]), ink("#c9973b"))
        if won > 0:  # an ordinary big wolf, on a pole between two men
            y = 1650 + 60 * (1 - won)
            c.saveLayer(None, ink("#000000", won))
            for i, x in enumerate((250, 830)):
                shadow(c, x, 1800, 90, 0.3)
                villager(c, x, 1800, 1.45, t, 40 + i, girl=False, mood="laugh", brow=0.3, way=1 if i == 0 else -1, look=(0.8, -0.2), right=(20, -6), left=(-20, 60))
            c.drawLine(170, 1470, 910, 1470, ink("#6a4428", stroke=17))
            with at(c, 540, 1480 + 5 * math.sin(t * 2), 1.0):
                g = "#77747e"
                for lx in (-100, -70, 70, 100):
                    c.drawLine(lx * 0.6, 0, lx, 90, ink(dark(g, 0.3), stroke=17))
                cut(c, smooth([(-150, 90), (-60, 72), (70, 74), (150, 92), (120, 148), (0, 164), (-120, 146)]), g)
                cut(c, smooth([(130, 96), (176, 112), (190, 170), (208, 228), (184, 232), (150, 180), (118, 140)]), g)
                cut(c, smooth([(-140, 96), (-190, 150), (-196, 226), (-170, 176), (-126, 134)]), g)
            c.restore()


def s_eyes(c, t, T):
    c.drawPaint(ink("#05040c"))
    o = ramp(t, 0.5, 0.9)
    if 1.9 < t < 2.05:
        o = 0.05
    snow(c, t, 60, 4, 90, 0.5)
    c.saveLayer(None, ink("#000000", 0.25 + 0.75 * ramp(t, 0.7, 2.2)))
    beast_face(c, 540, 900, 1.25 + 0.25 * t / T, t, o, 0.9 * ramp(t, 1.3, 2.2))
    c.restore()
    c.drawRect(skia.Rect(0, 0, W, H), ink(shader=radial(540, 900, 950, [("#05040c", 0), ("#05040c", 0.3), ("#05040c", 1)])))


def forest(c, t, cam, day=False):
    if day:
        sky(c, ["#8aa4b8", "#e8d8b0", "#f6e8c0"], 1300)
    else:
        sky(c, ["#1a2a3c", "#3c5a5c", "#7a8c70"], 1300)
    for d, y, col, n, w in ((0.25, 1180, "#6f8a88" if day else "#38525a", 13, 22), (0.5, 1270, "#4f6a60" if day else "#25404a", 9, 34), (0.85, 1360, "#3a4a3c" if day else "#142a32", 5, 60)):
        with layer(c, cam, d):
            r = random.Random(int(y))
            for i in range(n):
                x = -200 + (i + r.uniform(0.2, 0.8)) * 1480 / n
                if d > 0.8 and 330 < x < 800:
                    continue
                limb(c, x, y + 40, x + r.uniform(-16, 16), -200, w, w * 0.7, col, edge=0.2)
                for k in range(3):
                    yy = r.uniform(200, 900)
                    q = r.choice((-1, 1))
                    limb(c, x, yy, x + q * w * 4, yy - w * 3, w * 0.35, w * 0.12, col, edge=0)
            hills(c, y, 16, col, int(y), low=dark(col, 0.4))
        fog(c, t, y - 60, "#fff2d0" if day else "#9ab8b0", 0.17, 4, int(y))


def s_shot(c, t, T):
    fire_at = cue(2, T * 0.8, end=True) - 0.25
    v = t - fire_at
    kick = max(0, 1 - v / 0.4) if v > 0 else 0
    cam = (12 * kick * math.sin(t * 60), 0, 1.02 + 0.12 * ease(t / T))
    forest(c, t, cam)
    with layer(c, cam, 1):
        hills(c, 1440, 10, "#2c4038", 5, low="#0c1614")
        come = ramp(t, cue(1, T * 0.45) - 0.4, fire_at - 0.1)
        if come > 0:
            z = lerp(0.35, 0.95, come)
            x, y = lerp(1240, 985, come), lerp(1370, 1600, come)
            fall = ramp(v, 0.05, 0.6) if v > 0 else 0
            c.saveLayer(None, ink("#000000", min(1, come * 4)))
            with at(c, x, y, 1, turn=-14 * fall):
                shadow(c, 0, 0, 200 * z, 0.45)
                beast(c, 0, 0, z, t if v < 0 else fire_at, way=-1, run_=0.45 * (1 - fall), snarl=ramp(come, 0.7, 1), low=0.5 + 0.9 * fall)
            c.restore()
        # Jean Chastel waits on a fallen tree
        limb(c, -80, 1700, 330, 1690, 58, 50, "#4a3a2c")
        aim = ramp(t, cue(1, T * 0.55, end=True) - 0.2, cue(1, T * 0.55, end=True) + 0.5)
        hand = villager(c, 215, 1770, 1.55, t, 33, girl=False, hat="wide", hat_col="#3a2c24", cloth="#6a4a34", hair="#8d8078", mood="flat", brow=0.8, look=(0.9, 0), left=(lerp(20, 60, aim), lerp(100, 24, aim)), right=(lerp(40, 88, aim), lerp(90, 18, aim)))
        l, q = hand
        ang = math.atan2(q[1] - l[1], q[0] - l[0]) if aim > 0.3 else -0.9
        ang = lerp(-0.95, 0.12, aim)
        bx, by = q[0] + math.cos(ang) * 215, q[1] + math.sin(ang) * 215
        musket(c, q[0] - math.cos(ang) * 120, q[1] - math.sin(ang) * 120, bx, by, 1.6)
        if 0 < v < 0.18:
            c.drawPath(poly([(bx, by - 22), (bx + 190, by - 60), (bx + 130, by - 8), (bx + 240, by + 20), (bx + 120, by + 32), (bx + 150, by + 88), (bx, by + 22)]), ink("#fff0b0"))
            glow(c, bx + 60, by, 900, "#ffd070", 1)
        if v > 0:
            for i in range(9):
                c.drawCircle(bx + 60 + i * 22 * (1 + v), by - 40 * v - 14 * math.sin(i), (30 + 46 * v) * (1 - i * 0.05), ink("#d8d4d0", 0.4 * max(0, 1 - v / 2.2), blur=12))


def s_quiet(c, t, T):
    cam = (0, 0, 1.05 + 0.03 * t / T)
    forest(c, t, cam, True)
    with layer(c, cam, 1):
        hills(c, 1440, 10, "#6a8450", 5, low="#2c3c24")
        birds(c, t, 200, 700, 8, "#2a3a3a", 3, 150)
        for i, x in enumerate((260, 480, 720)):
            sheep(c, x, 1600 + i * 40, 1.3, t, 1 if i != 1 else -1, i)
    glow(c, 540, 500, 1000, "#fff0c0", 0.5)


def s_what(c, t, T):
    k = ramp(t, T * 0.7, T * 0.92)
    sky(c, ["#07060f", "#1c1424", "#3a1f24"])
    c.save()
    c.translate(0, 0)
    beast_face(c, 540, 880, 1.15 + 0.2 * ease(t / T), t, 1 - k, 0.35 + 0.3 * math.sin(t * 1.3))
    c.restore()
    glow(c, 540, 1480, 760, "#c8703a", 0.55 * (1 - k))
    for i in range(3):  # each guess slides across it like a paper shadow
        g0, g1 = cue(i + 1, 1.2 + i * 1.5) - 0.1, cue(i + 1, 2.6 + i * 1.5, end=True) + 0.25
        a = ramp(t, g0, g0 + 0.35) * (1 - ramp(t, g1, g1 + 0.35))
        if a > 0:
            c.saveLayer(None, ink("#000000", 0.92 * a))
            y = 1560
            if i == 0:
                beast(c, 520, y, 1.1, t, flat="#08050a", run_=0.4)
            elif i == 1:
                for j in range(3):
                    beast(c, 250 + j * 280, y + j * 30, 0.62, t + j, flat="#08050a", run_=0.4)
            else:
                beast(c, 520, y, 0.95, t, flat="#08050a", run_=0.4)
                for j in range(10):
                    c.drawLine(120 + j * 92, y - 420, 120 + j * 92, y + 30, ink("#08050a", stroke=15))
                c.drawLine(110, y - 415, 960, y - 415, ink("#08050a", stroke=20))
            c.restore()
    c.drawRect(skia.Rect(0, 0, W, H), ink("#030208", 0.97 * ramp(t, T * 0.86, T * 0.97)))


FILM = [(s_ridge, 6), (s_village, 5), (s_crosses, 5), (s_witness, 7), (s_king, 8), (s_eyes, 3), (s_shot, 10), (s_quiet, 2.5), (s_what, 8.5)]
BLACK = {0: (0.5, 0), 4: (0, 0.2), 7: (0.2, 0.2)}

if __name__ == "__main__":
    run(FILM, BLACK, __file__)
