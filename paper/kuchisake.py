"""Am I Pretty? The slit-mouthed woman, Japan, 1979. Silent paper-puppet film."""
from paper_film import cue, run
from paper_kit import *

HAIR_ = "#17131c"
COAT = "#a8343a"
KID = "#f2d2b2"


def kid(c, x, y, s, t, seed=3, **k):
    k = {"mood": "flat", "hat": "school", "hat_col": "#f0c23a", "cloth": "#3f6f9a", "girl": False, **k}
    return folk(c, x, y, s, t, seed, "child", hair=HAIR_, skin=KID, dress="coat", **k)


def satchel(c, x, y, s, col="#b5302e"):
    cut(c, smooth([(x - 30 * s, y - 40 * s), (x + 24 * s, y - 40 * s), (x + 28 * s, y + 34 * s), (x - 34 * s, y + 34 * s)]), col)


def lady(c, x, y, s, t, flat=None, way=1, phase=None, arms=None, wind=1.0, scissor=0.0, head=0.0, stride=120, rest=0.0):
    """Tall, in a red coat, long black hair, and a mask."""
    f = flat or HAIR_
    red = flat or COAT
    with at(c, x, y, way * s, s):
        for k in (-1, 1):
            fx, fy = (k * 16, 0) if phase is None else step(phase + (0 if k > 0 else math.pi), stride / s, 20)
            fx, fy = lerp(fx, k * 16, rest), fy * (1 - rest)
            limb(c, k * 14, -230, fx, fy - 14, 15, 9, flat or "#e6d0c4")
            cut(c, smooth([(fx - 13, fy - 20), (fx + 8, fy - 24), (fx + 34, fy - 2), (fx - 12, fy + 2)]), flat or "#7a1a24")
        w = wind * 26 * math.sin(t * 1.6)
        hy = -590
        for k in range(7):  # hair behind
            a = -62 + k * 20
            c.drawPath(smooth([(a * 0.7, hy - 40), (a * 1.25, hy + 90), (a * 1.3 + w * 0.5, hy + 220), (a * 1.35 + w, hy + 330 + 12 * (k % 3))], False), ink(f, stroke=34))
        body = smooth([(-62, -500), (0, -516), (62, -500), (72, -360), (62, -330), (104 + w * 0.3, -150), (-104 + w * 0.3, -150), (-62, -330), (-72, -360)])
        cut(c, body, red, lit=0.08, shade=0.45)
        if not flat:
            c.drawLine(4, -500, 8, -152, ink("#4a1218", stroke=4))
            for k in range(4):
                c.drawCircle(18, -460 + k * 62, 6, ink("#2a0c12"))
            c.drawPath(smooth([(-64, -345), (0, -335), (64, -345)], False), ink("#4a1218", stroke=15))
        for k in (-1, 1):
            tx, ty = (arms or {}).get(k, (k * 84, -262))
            ex, ey, hx, hy2 = joint(k * 58, -482, tx, ty, 122, 122, -k)
            limb(c, k * 58, -482, ex, ey, 20, 17, flat or dark(red, 0.16))
            limb(c, ex, ey, hx, hy2, 17, 13, flat or dark(red, 0.1))
            ang = math.degrees(math.atan2(hy2 - ey, hx - ex))
            hold = k == 1 and scissor
            if hold:  # the hand grips the shears instead of hanging open
                px, py = hx + math.cos(math.radians(ang)) * 10 * scissor, hy2 + math.sin(math.radians(ang)) * 10 * scissor
                scissors(c, px, py, scissor, ang, t)
                fingers(c, hx, hy2, ang, flat or "#efe0d6", 0.25, 0.85, 0, 0.85)
            else:
                fingers(c, hx, hy2, ang, flat or "#efe0d6", 0.6, 0.1, 0, 0.85)
        limb(c, 0, -500, 0, -545, 14, 13, flat or "#dccabe")
        with at(c, 0, hy, 1, turn=head):
            cut(c, smooth([(-46, -34), (-26, -66), (26, -66), (46, -34), (38, 18), (0, 52), (-38, 18)]), flat or "#f2e6de", shade=0.12)
            if not flat:
                for k in (-1, 1):
                    c.drawPath(smooth([(k * 19 - 12, -10), (k * 19, -18), (k * 19 + 12, -10), (k * 19, -5)]), ink("#ffffff"))
                    c.drawCircle(k * 19, -11, 6, ink("#1a0c12"))
                    c.drawPath(smooth([(k * 19 - 14, -9), (k * 19, -20), (k * 19 + 14, -10)], False), ink("#1a1016", stroke=4))
                    c.drawLine(k * 34, 2, k * 45, -8, ink("#c8d4d8", stroke=2.5))
                cut(c, smooth([(-35, 2), (0, -5), (35, 2), (31, 32), (0, 46), (-31, 32)]), "#eef4f6", shade=0.14)
                for k in range(2):
                    c.drawLine(-24, 14 + k * 11, 24, 14 + k * 11, ink("#c2ced2", stroke=2.4))
            cut(c, smooth([(-60, 60), (-58, -40), (-34, -84), (0, -94), (34, -84), (58, -40), (60, 60), (42, 20), (40, -24), (4, -58), (-40, -24), (-42, 20)]), f, lit=0.12)


def scissors(c, x, y, s, turn, t, flat=None):
    o = 9 + 9 * math.sin(t * 7)
    with at(c, x, y, s, turn=turn):
        for k in (-1, 1):
            with at(c, 40, 0, 1, turn=k * o):
                cut(c, poly([(-4, -7), (150, -3), (172, 0), (150, 6), (-4, 7)]), flat or "#c8d0da", vertical=True)
                c.drawOval(skia.Rect(-62, k * 6 - 17, -14, k * 6 + 17), ink(flat or "#2a2a34", stroke=9))
                c.drawLine(-16, k * 4, 0, 0, ink(flat or "#2a2a34", stroke=9))
        c.drawCircle(40, 0, 5, ink("#5a6070"))


def face(c, x, y, s, t, mask=1.0, open_=0.0, look=(0, 0), tilt=0.0, puzzled=0.0, eyes=1.0):
    """Her face up close. `mask` 1 on, 0 taken off; `open_` how wide the smile goes."""
    skin = "#f0e4dc"
    w = 16 * math.sin(t * 1.4)
    with at(c, x, y, s, turn=tilt):
        for k in range(15):
            a = -330 + k * 47
            c.drawPath(smooth([(a * 0.62, -250), (a * 0.95, 0), (a * 1.05 + w * 0.4, 330), (a * 1.12 + w, 760)], False), ink(mix(HAIR_, "#3a3444", 0.07 * (k % 4)), stroke=74))
        cut(c, smooth([(-430, 900), (-360, 610), (-120, 500), (120, 500), (360, 610), (430, 900), (430, 1500), (-430, 1500)]), COAT, shade=0.5)
        cut(c, poly([(-200, 520), (-20, 760), (-150, 800), (-270, 580)]), dark(COAT, 0.2))
        cut(c, poly([(200, 520), (20, 760), (150, 800), (270, 580)]), dark(COAT, 0.2))
        limb(c, 0, 540, 0, 260, 74, 66, dark(skin, 0.28))
        f = smooth([(-196, -110), (-150, -250), (0, -290), (150, -250), (196, -110), (188, 70), (128, 238), (40, 326), (-40, 326), (-128, 238), (-188, 70)])
        cut(c, f, skin, lit=0.12, shade=0.2, edge=0.25)
        for k in (-1, 1):
            c.drawCircle(k * 122, 96, 48, ink("#d87a7a", 0.2, blur=14))
            ex, ey = k * 84, -20
            h = 33 * eyes
            e = smooth([(ex - k * 56, ey + 10), (ex - k * 10, ey - h), (ex + k * 58, ey - 12), (ex + k * 6, ey + h * 0.62)])
            c.drawPath(e, ink("#fffaf6"))
            c.save()
            c.clipPath(e, True)
            c.drawCircle(ex + look[0] * 20, ey - 3 + look[1] * 12, 24, ink("#3a1a1e"))
            c.drawCircle(ex + look[0] * 20, ey - 3 + look[1] * 12, 11, ink("#0a0408"))
            c.drawCircle(ex + look[0] * 20 + 8, ey - 12 + look[1] * 12, 6, ink("#ffffff"))
            c.restore()
            c.drawPath(smooth([(ex - k * 58, ey + 12), (ex - k * 10, ey - h - 3), (ex + k * 70, ey - 20)], False), ink("#140c12", stroke=12))
            c.drawPath(smooth([(ex - k * 52, ey - 66 + (24 * puzzled if k > 0 else 0)), (ex, ey - 88 - (22 * puzzled if k > 0 else 0)), (ex + k * 62, ey - 72)], False), ink("#241820", stroke=11))
        c.drawPath(smooth([(-6, 34), (12, 78), (-10, 88)], False), ink(dark(skin, 0.35), stroke=6))
        # the mouth
        W_ = lerp(50, 166, open_)
        up = 74 * open_
        if open_ < 0.05:
            c.drawPath(smooth([(-46, 172), (-16, 160), (0, 166), (16, 160), (46, 172), (0, 196)]), ink("#b02a34"))
        else:
            gape = 14 + 46 * open_
            m = smooth([(-W_, 172 - up), (-W_ * 0.5, 176 - up * 0.1), (0, 174), (W_ * 0.5, 176 - up * 0.1), (W_, 172 - up), (W_ * 0.58, 190 + gape * 0.6), (0, 190 + gape), (-W_ * 0.58, 190 + gape * 0.6)])
            c.drawPath(m, ink("#5a0c16"))
            c.save()
            c.clipPath(m, True)
            for j in range(-11, 12):
                hh = 25
                yb = 176 - up * 0.55 * (abs(j) / 11) ** 2
                c.drawPath(poly([(j * 15 - 6.5, yb - 34), (j * 15 + 6.5, yb - 34), (j * 15 + 5, yb + hh), (j * 15 - 5, yb + hh)]), ink("#f4ead6"))
            c.restore()
            c.drawPath(m, ink("#a81c28", stroke=11))
            for k in (-1, 1):
                for j in range(3):  # old stitches
                    qx, qy = k * (W_ - 20 - j * 27), 166 - up + j * 17
                    c.drawLine(qx - 8, qy - 17, qx + 8, qy + 13, ink("#7a1a24", 0.8, stroke=4))
        if mask > 0.01:
            off = 1 - mask
            with at(c, 0, 420 * off, 1, turn=18 * off):
                for k in (-1, 1):
                    c.drawPath(smooth([(k * 128, 72), (k * 168, 34), (k * 196, -14)], False), ink("#dfe8ea", mask, stroke=8))
                cut(c, smooth([(-142, 66), (0, 34), (142, 66), (130, 206), (0, 268), (-130, 206)]), "#edf4f6", shade=0.18)
                for k in range(3):
                    c.drawPath(smooth([(-112, 104 + k * 36), (0, 92 + k * 40), (112, 104 + k * 36)], False), ink("#bccace", stroke=5))
        cut(c, smooth([(-226, 260), (-214, -120), (-130, -306), (0, -342), (130, -306), (214, -120), (226, 260), (176, 120), (172, -90), (20, -226), (-172, -90), (-176, 120)]), HAIR_, lit=0.14, shade=0.2)


def lamp_post(c, x, y, t, on=1.0):
    limb(c, x, y, x, y - 830, 15, 11, "#2a2c3c")
    c.drawPath(smooth([(x, y - 820), (x + 70, y - 850), (x + 130, y - 830)], False), ink("#2a2c3c", stroke=11))
    cut(c, smooth([(x + 92, y - 826), (x + 172, y - 826), (x + 156, y - 800), (x + 108, y - 800)]), "#3a3c50")
    if on:
        c.drawPath(poly([(x + 100, y - 800), (x + 164, y - 800), (x + 360, y + 30), (x - 110, y + 30)]), ink(shader=linear((0, y - 800), (0, y + 30), [("#ffe9a8", 0.42 * on), ("#ffe9a8", 0.05 * on)])))
        c.drawOval(skia.Rect(x - 110, y - 20, x + 360, y + 74), ink("#ffe9a8", 0.2 * on, blur=9))
        glow(c, x + 132, y - 800, 260, "#ffe2a0", 0.9 * on)


def street(c, t, cam, on=1.0, day=False):
    sky(c, ["#f0a868", "#f6cf9a", "#f9e6c4"] if day else ["#0b0d26", "#26285a", "#6a4a78"], 1250)
    if not day:
        stars(c, t, 5, 60, 600)
        with layer(c, cam, 0.15):
            moon(c, 250, 330, 66)
    with layer(c, cam, 0.6):
        r = random.Random(3)
        for i in range(7):  # houses with tiled roofs
            x = -260 + i * 235
            h = r.choice((300, 360, 420))
            wall = ("#d8c4a4", "#b8c0c0", "#e0b896", "#c0b0a8")[i % 4] if day else ("#3c3a58", "#343a56", "#443a56", "#3a3450")[i % 4]
            cut(c, poly([(x, 1330), (x, 1330 - h), (x + 215, 1330 - h), (x + 215, 1330)]), wall)
            cut(c, poly([(x - 30, 1330 - h + 10), (x + 38, 1330 - h - 88), (x + 178, 1330 - h - 88), (x + 245, 1330 - h + 10)]), "#5a6a80" if day else "#22243c")
            for k in range(2):
                for j in range(2):
                    if h > 310 or j == 0:
                        window(c, x + 28 + k * 92, 1330 - h + 36 + j * 140, 68, 74, (r.random() < 0.4) and not day, t, i + k, "#3a3440")
        for x in (150, 760):
            limb(c, x, 1350, x, 330, 14, 10, "#4a4048" if day else "#181a2c")
            for y in (380, 450):
                c.drawLine(x - 85, y, x + 85, y, ink("#4a4048" if day else "#181a2c", stroke=11))
        for y in (378, 392, 448, 462):
            c.drawPath(smooth([(-600, y - 30), (-230, y + 34), (150, y), (455, y + 48), (760, y), (1200, y + 48), (1500, y)], False), ink("#4a4048" if day else "#14162a", stroke=4))
    with layer(c, cam, 1):
        wall = "#b0a898" if day else "#3a3c58"
        cut(c, poly([(-300, 1420), (-300, 1220), (1400, 1220), (1400, 1420)]), wall)
        for x in range(-300, 1400, 130):
            c.drawLine(x, 1240, x, 1420, ink(dark(wall, 0.35), 0.6, stroke=4))
        c.drawRect(skia.Rect(-300, 1205, 1400, 1236), ink(dark(wall, 0.25)))
        c.drawRect(skia.Rect(-300, 1420, 1400, 2300), ink(shader=linear((0, 1420), (0, 1960), ["#8a8480", "#5a5658"] if day else ["#33344e", "#10111e"])))
        c.drawRect(skia.Rect(-300, 1452, 1400, 1462), ink("#e8e4d8", 0.4 if day else 0.18))


def s_meet(c, t, T):
    cam = (0, 0, 1.0 + 0.12 * ease(t / T))
    street(c, t, cam)
    with layer(c, cam, 1):
        fl = 1 if (t * 3 % 7) > 0.5 else 0.45
        lamp_post(c, 640, 1560, t, fl)
        x = lerp(1240, 770, ease(t / (T * 0.6)))
        shadow(c, x, 1600, 100, 0.5)
        lady(c, x, 1600, 1.3, t, way=-1, phase=walk(1240 - x, 105), stride=105, rest=ramp(t, T * 0.6 - 0.7, T * 0.6), head=0 if t < T * 0.7 else 12 * ramp(t, T * 0.7, T * 0.8))
        kx = lerp(-60, 300, ease(t / (T * 0.45)))
        shadow(c, kx, 1690, 70, 0.4)
        satchel(c, kx - 40, 1690 - 175, 1.4)
        kid(c, kx, 1690, 1.6, t, phase=walk(kx, 62), stride=62, rest=ramp(t, T * 0.45 - 0.6, T * 0.45), raised=ramp(t, T * 0.45 - 0.4, T * 0.45 + 0.2), look=(0.9, -0.8), mood="flat" if t < T * 0.6 else "open", wide=ramp(t, T * 0.5, T * 0.6), left=(24, 48), right=(26, 44))
    fog(c, t, 1560, "#8a90c8", 0.17)


def s_masks(c, t, T):
    cam = (-30 + 60 * t / T, 0, 1.03)
    street(c, t, cam, day=True)
    with layer(c, cam, 1):
        r = random.Random(5)
        ppl = []
        for i in range(12):
            way = 1 if i % 2 else -1
            sp = r.uniform(70, 125)
            x = (r.uniform(0, 1500) + way * t * sp) % 1500 - 210
            ppl.append((1500 + (i * 53) % 260, x, way, i, t * sp))
        for y, x, way, i, sp in sorted(ppl):
            s = 1.0 + (y - 1500) / 520
            shadow(c, x, y, 62 * s, 0.22)
            if i % 4 == 3:
                kid(c, x, y, s * 1.1, t, i, way=way, phase=walk(sp, 56) + i, stride=56, mask=i != 7, mood="smile")
            else:
                folk(c, x, y, s, t, 70 + i, "adult", way=way, phase=walk(sp, 84) + i, stride=84, mask=i % 5 != 0, dress="coat", hair=(HAIR_, "#2c2024", "#6d6a70")[i % 3], skin=("#f2d2b2", "#eac6a4")[i % 2], hat="", beard=False, cloth=("#4a5a78", "#7a7468", "#5a4a58", "#3f5f5a", "#a0705a")[i % 5])
    leaves(c, t, 4, 10, "#f0a8b8", 700, 1700, 120)


def close_bg(c, t, warm=0.0):
    sky(c, ["#0a0a1e", mix("#22244e", "#4a1420", warm), mix("#4a3a62", "#7a1a24", warm)])
    for i, (x, y, r) in enumerate(((160, 420, 70), (900, 300, 90), (980, 780, 60), (90, 930, 55), (820, 1100, 50))):
        c.drawCircle(x + 6 * math.sin(t + i), y, r, ink("#ffd890" if i % 2 else "#e88a8a", 0.16, blur=12))


def s_off(c, t, T):
    a = cue(1, T * 0.38)
    k = ramp(t, a + 0.35, a + 1.4)
    b = cue(2, T * 0.62)
    close_bg(c, t, ramp(t, b, b + 0.8))
    g = ramp(t, b + 0.1, b + 1.5)
    face(c, 540, 760, 1.1 + 0.22 * ease(t / T), t, mask=1 - k, open_=g, eyes=1 + 0.3 * g)
    if 0.02 < ramp(t, a - 0.7, a + 0.3) and k < 1:  # her hand pulls it down
        up = ramp(t, a - 0.7, a + 0.3)
        hx, hy = 820 - 60 * up, 1650 - 640 * up + 620 * k
        limb(c, 1080, 1960, hx + 60, hy + 90, 74, 58, dark(COAT, 0.1))
        fingers(c, hx + 40, hy + 50, 215, "#efe2da", 0.8, 0.15, t, 3.6)


def s_now(c, t, T):
    close_bg(c, t, 1)
    face(c, 540, 740, 1.6 + 0.35 * t / T, t, mask=0, open_=1, tilt=11 * ramp(t, 0.2, 0.9), eyes=1.35)
    c.drawRect(skia.Rect(0, 0, W, H), ink("#5a0810", 0.14 + 0.08 * math.sin(t * 9)))


def s_choice(c, t, T):
    c.drawPaint(ink("#12060c"))
    glow(c, 540, 760, 1000, "#a8202c", 0.75)
    with layer(c, (0, 0, 1 + 0.09 * t / T), 1):
        lady(c, 540, 1690, 1.95, t, flat="#0c0408", arms={-1: (-200, -440 + 14 * math.sin(t * 2)), 1: (128, -430 + 14 * math.sin(t * 2 + 1))}, scissor=1.15)
        for k in (-1, 1):
            c.drawPath(smooth([(540 + k * 37 - 20, 520), (540 + k * 37, 508), (540 + k * 37 + 20, 520), (540 + k * 37, 528)]), ink("#ffe8d8"))
        o = ramp(t, cue(1, T * 0.5), cue(1, T * 0.5) + 1.2)
        if o:
            m = smooth([(540 - 80 * o, 566 - 26 * o), (540, 590), (540 + 80 * o, 566 - 26 * o), (540, 612 + 10 * o)])
            c.drawPath(m, ink("#e0303c"))
        kid(c, 540, 1800, 1.7, t, back=True, hat="school", left=(-34, 60), right=(34, 60))
        satchel(c, 540, 1800 - 1.7 * 100, 1.8)


def s_name(c, t, T):
    on = 1 if math.sin(t * 13) + math.sin(t * 5.3) > -0.9 else 0.12
    cam = (0, 0, 1.12 - 0.08 * t / T)
    street(c, t, cam)
    with layer(c, cam, 1):
        lamp_post(c, 400, 1560, t, on)
        lady(c, 535, 1580, 1.45, t, wind=2.4, scissor=0.9, arms={1: (96, -250)})
    c.drawRect(skia.Rect(0, 0, W, H), ink("#04040e", 0.55 * (1 - on)))
    leaves(c, t, 8, 12, "#8a4a4a", 1000, 1750, 260)


def s_school(c, t, T):
    cam = (-20 + 40 * t / T, 0, 1.04)
    street(c, t, cam, day=True)
    with layer(c, cam, 1):
        go = t * 62 - 400
        for i in range(8):
            x = 1010 - i * 118 + go
            y = 1620 + (i % 2) * 74
            shadow(c, x, y, 66, 0.25)
            satchel(c, x - 36, y - 158, 1.25, "#b5302e" if i % 2 else "#22242c")
            kid(c, x, y, 1.4, t, 20 + i, phase=walk(go, 44) + i * 2, stride=44, girl=bool(i % 2), mood=["sad", "flat", "open"][i % 3], look=(0.8 * math.sin(t * 1.4 + i), 0), brow=-1, wide=0.6, cloth=["#3f6f9a", "#c0586a", "#5a8a5a", "#d09a4a"][i % 4],
                right=(44, 30) if i else None, left=(-44, 30))
        x = 1010 + go - 95
        shadow(c, x, 1640, 90, 0.25)
        folk(c, x, 1640, 1.55, t, 77, "adult", girl=True, dress="coat", hat="", hair=HAIR_, skin="#f2d2b2", cloth="#5a6a8a", phase=walk(go, 62), stride=62, mood="talk", brow=-0.7, look=(-0.6, 0.2))
    if t > T * 0.45:  # behind them, far down the road
        c.saveLayer(None, ink("#000000", ramp(t, T * 0.45, T * 0.7)))
        lady(c, 120, 1436, 0.55, t, wind=1.6)
        c.restore()


def s_average(c, t, T):
    k = ramp(t, cue(1, T * 0.35) + 0.9, cue(1, T * 0.35) + 1.9)
    close_bg(c, t, 1 - k)
    face(c, 540, 760, 1.15, t, mask=0, open_=1 - 0.72 * k, tilt=-13 * k, look=(0.75 * k * math.sin(t * 2.6), -0.6 * k), puzzled=k, eyes=1.25 - 0.25 * k)
    for i in range(3):  # she is thinking about it
        if k > 0.5:
            u = (t * 1.6) % 4
            if u > i:
                c.drawCircle(790 + i * 62, 330 - i * 26, 17 + 3 * i, ink("#fff2e0", 0.9))
    kid(c, 215, 2010, 2.9, t, back=True, hat="school")


def s_flee(c, t, T):
    cam = (0, 0, 1.03)
    street(c, t, cam)
    with layer(c, cam, 1):
        lamp_post(c, 150, 1500, t, 1 if t < T * 0.62 else 0)
        lady(c, 285, 1510, 0.95, t, head=14, wind=1.5)
        go = cue(1, T * 0.35)  # two careful steps back, and then...
        dash = max(0, t - go + 0.1)
        far = 70 * clamp(t / go) + 620 * dash ** 1.25
        x, s = 420 + far, 1.35 + 0.0009 * far
        y = 1600 + 0.2 * far
        shadow(c, x, y, 60 * s, 0.4)
        satchel(c, x - 24 * s, y - 108 * s, 0.9 * s)
        kid(c, x, y, s, t, phase=walk(far, 118 if dash else 40), stride=118 if dash else 40, lean=15 * min(1, dash * 4), mood="open", wide=1, brow=-1.4, look=(-0.7, 0))
    k = ramp(t, T * 0.62, T * 0.68)
    c.drawRect(skia.Rect(0, 0, W, H), ink("#03030a", 0.9 * k))
    if t > T * 0.74:  # and then right in front of us
        c.saveLayer(None, ink("#000000", ramp(t, T * 0.74, T * 0.79) * (1 - ramp(t, T * 0.92, T * 0.97))))
        close_bg(c, t, 1)
        face(c, 540, 740, 1.7 + 0.4 * (t - T * 0.74), t, mask=0, open_=1, eyes=1.45)
        c.restore()


FILM = [(s_meet, 7), (s_masks, 8), (s_off, 7), (s_now, 2), (s_choice, 8), (s_name, 4), (s_school, 8), (s_average, 7), (s_flee, 5)]
BLACK = {0: (0.5, 0), 8: (0, 0.2)}

if __name__ == "__main__":
    run(FILM, BLACK, __file__)
