"""The Wife Who Waited: Nang Nak of Phra Khanong, Thailand. Silent paper-puppet film."""
from paper_film import cue, run
from paper_kit import *

SKIN_, HAIR_ = "#dba67a", "#1a1216"


def nak(c, x, y, s, t, ghost=0.0, **k):
    k = {"mood": "smile", "look": (0.4, 0), "cloth": mix("#b5473a", "#9aa8b8", ghost * 0.7), **k}
    return folk(c, x, y, s, t, 31, "adult", girl=True, dress="robe", hat="", hair=HAIR_, skin=mix(SKIN_, "#b9c4c4", ghost), **k)


def mak(c, x, y, s, t, **k):
    k = {"mood": "smile", "look": (0.7, 0), "cloth": "#3f5f86", **k}
    return folk(c, x, y, s, t, 14, "adult", girl=False, beard=False, hat="", hair=HAIR_, skin=SKIN_, **k)


def friend(c, x, y, s, t, seed, **k):
    k = {"mood": "sad", "brow": -0.9, "hat": "", "hair": HAIR_, "skin": ("#c98f66", SKIN_, "#b87e56")[seed % 3], "beard": False, **k}
    return folk(c, x, y, s, t, seed, "adult", **k)


def baby(c, x, y, s, t, ghost=0.0):
    with at(c, x, y, s, turn=8 * math.sin(t * 1.6)):
        cut(c, smooth([(-46, 6), (-30, -26), (40, -20), (62, 8), (40, 32), (-28, 30)]), mix("#e8d8b0", "#a8b8c0", ghost))
        c.drawCircle(-34, 0, 25, ink(mix("#e0b088", "#b4c2c4", ghost)))
        c.drawPath(smooth([(-56, -8), (-42, -27), (-18, -22), (-34, -16)]), ink(HAIR_))
        for q in (-42, -27):
            c.drawPath(smooth([(q - 5, 2), (q, 5), (q + 5, 2)], False), ink("#3a2020", stroke=2.6))


def palm(c, x, y, s, t, col="#2c4a3a", trunk="#4a3a34", seed=0):
    r = random.Random(seed)
    b = r.uniform(-60, 60)
    pts = [(x + b * (k / 6) ** 2 * s, y - 430 * s * k / 6) for k in range(7)]
    for k in range(6):
        limb(c, *pts[k], *pts[k + 1], (19 - 1.6 * k) * s, (17.4 - 1.6 * k) * s, trunk, edge=0.2)
    tx, ty = pts[-1]
    for k in range(9):
        a = -math.pi * (0.02 + 0.96 * k / 8) + 0.05 * math.sin(t * 1.3 + k)
        l = r.uniform(170, 230) * s
        mx_, my_ = tx + math.cos(a) * l * 0.6, ty + math.sin(a) * l * 0.62 - 26 * s
        ex, ey = tx + math.cos(a) * l * 1.1, ty + math.sin(a) * l * 0.5 + 70 * s
        cut(c, smooth([(tx, ty), (mx_, my_ - 17 * s), (ex, ey), (mx_, my_ + 20 * s)]), mix(col, "#7a9a5a", 0.05 * (k % 4)), edge=0.25)
    for k in range(3):
        c.drawCircle(tx + (k - 1) * 17 * s, ty + 12 * s, 12 * s, ink("#6a5030"))


def stilt_house(c, x, y, s, t, lit=1.0, wall="#8a5a3a"):
    """A wooden Thai house on posts; y is the ground, the floor is 260 above."""
    with at(c, x, y, s):
        for px in (-215, -75, 75, 215):
            limb(c, px, 0, px * 0.97, -270, 13, 12, "#4a2f22")
        cut(c, poly([(-290, -262), (290, -262), (290, -288), (-290, -288)]), "#6a4430")
        cut(c, poly([(-215, -288), (215, -288), (195, -520), (-195, -520)]), wall)
        for k in range(-5, 6):
            c.drawLine(k * 38, -288, k * 35, -520, ink(dark(wall, 0.45), 0.6, stroke=4))
        for wx in (-150, 80):
            window(c, wx, -455, 72, 92, lit, t, int(x) + wx, "#3a2218")
        c.drawRect(skia.Rect(-46, -470, 46, -288), ink("#f0a850" if lit else "#1a1420"))
        if lit:
            glow(c, 0, -370, 230, "#ff9f3d", 0.4)
        cut(c, smooth([(-270, -508), (-205, -560), (-120, -680), (0, -835), (120, -680), (205, -560), (270, -508), (150, -530), (-150, -530)]), "#7a3428")
        for k in (-1, 1):
            c.drawPath(smooth([(k * 236, -520), (k * 292, -548), (k * 300, -602)], False), ink("#5a261e", stroke=13))
        c.drawLine(0, -830, 0, -885, ink("#5a261e", stroke=9))
        for k in range(6):
            c.drawLine(262 + k * 15, -270 + k * 46, 312 + k * 15, -270 + k * 46, ink("#5a3a28", stroke=11))
        c.drawLine(255, -285, 345, 0, ink("#4a2f22", stroke=11))
        c.drawLine(310, -285, 400, 0, ink("#4a2f22", stroke=11))


def temple(c, x, y, s, t, lit=1.0):
    with at(c, x, y, s):
        cut(c, poly([(-330, 0), (-330, -60), (330, -60), (330, 0)]), "#d8d0c0")
        cut(c, poly([(-250, -60), (-250, -340), (250, -340), (250, -60)]), "#efe6d2")
        for px in (-215, -120, 120, 215):
            cut(c, poly([(px - 17, -60), (px - 14, -340), (px + 14, -340), (px + 17, -60)]), "#d9a53e", vertical=False)
        c.drawRect(skia.Rect(-62, -290, 62, -60), ink("#ffbe5a" if lit else "#3a1c18"))
        if lit:
            glow(c, 0, -180, 520, "#ffb03a", 0.7)
        for k, (w, h, col) in enumerate(((340, 0, "#a83a2c"), (270, 95, "#2f6f4a"), (195, 190, "#a83a2c"))):
            b = -330 - h
            cut(c, smooth([(-w, b), (-w * 0.55, b - 70), (0, b - 230), (w * 0.55, b - 70), (w, b), (w * 0.4, b - 22), (-w * 0.4, b - 22)]), col)
            for q in (-1, 1):
                c.drawPath(smooth([(q * w * 0.94, b - 4), (q * (w + 34), b - 26), (q * (w + 38), b - 84)], False), ink("#e2b04a", stroke=11))
        cut(c, poly([(-9, -735), (0, -865), (9, -735)]), "#e2b04a")


def canal(c, t, cam, night_=True, moon_x=790):
    sky(c, ["#0a1030", "#23305c", "#4a5078"] if night_ else ["#5a88a8", "#e0b88a", "#f6d49a"], 1200)
    if night_:
        stars(c, t, 5, 90, 750)
    with layer(c, cam, 0.15):
        if night_:
            moon(c, moon_x, 320, 82)
        clouds(c, t, "#28305a" if night_ else "#f0c8a0", 430, 5, 6, 0.6)
    with layer(c, cam, 0.5):
        hills(c, 1090, 26, "#1f3a44" if night_ else "#6f9070", 3)
        r = random.Random(4)
        for i in range(9):
            palm(c, -100 + i * 160 + r.uniform(-40, 40), 1150, r.uniform(0.6, 1.0), t, "#183440" if night_ else "#4f7a52", "#1c2838" if night_ else "#6a5540", i)


def boat(c, x, y, s, t):
    with at(c, x, y + 5 * math.sin(t * 1.6), s, turn=1.4 * math.sin(t * 1.3)):
        cut(c, smooth([(-330, -58), (-200, -16), (200, -16), (330, -58), (240, 34), (-240, 34)]), "#5a3826")
        c.drawPath(smooth([(-318, -52), (-200, -14), (200, -14), (318, -52)], False), ink("#8a5a38", stroke=9))


def s_home(c, t, T):
    cam = (-25 + 50 * t / T, 0, 1.03 + 0.05 * t / T)
    canal(c, t, cam, False)
    with layer(c, cam, 1):
        hills(c, 1230, 8, "#5a7a4a", 3, low="#3a4a30")
        stilt_house(c, 830, 1300, 1.0, t, 0)
        for i, (x, q) in enumerate(((130, 1), (290, 1), (450, 1))):  # they know, and they do not say it
            friend(c, x, 1330, 1.05, t, 40 + i * 3, girl=i == 1, look=(0.8, 0.4), wide=0.6, mood="flat" if i != 1 else "open", right=(8, -26) if i == 1 else None)
        water(c, 1340, 2300, t, "#b98a6a", "#28404a", 3, "#ffe6c0", 80, 700)
        x = lerp(120, 560, ease(t / T))
        boat(c, x, 1590, 1.05, t)
        st = 40 * math.sin(t * 2.2)
        hand = mak(c, x + 60, 1570, 1.35, t, right=(66 + st * 0.4, 30), left=(30 + st * 0.4, 52), look=(0.9, -0.1))[1]
        c.drawLine(hand[0] - 40, hand[1] - 190, hand[0] + 70 - st, hand[1] + 330, ink("#7a5530", stroke=12))
        cut(c, smooth([(x - 190, 1545), (x - 180, 1480), (x - 110, 1470), (x - 80, 1545)]), "#a88a58")
        boat_front = smooth([(x - 340, 1532), (x - 200, 1580), (x + 210, 1580), (x + 346, 1532), (x + 250, 1628), (x - 250, 1628)])
        cut(c, boat_front, "#5a3826")
        reeds(c, 1960, t, "#22382c", 6, 40, (120, 300))


def s_door(c, t, T):
    cam = (0, -30, 1.05 + 0.13 * ease(t / T))
    canal(c, t, cam, False)
    with layer(c, cam, 1):
        hills(c, 1300, 8, "#5a7a4a", 3, low="#2c3a28")
        palm(c, 60, 1480, 1.6, t, "#3f6a48", "#5a4838", 3)
        stilt_house(c, 540, 1660, 1.75, t, 1)
        nx, ny = 520, 1172
        nak(c, nx, ny, 1.35, t, 0.12, look=(-0.6 + 0.2 * math.sin(t), 0.5), left=(-6, 94), right=(-36, 92))
        baby(c, nx - 2, ny - 1.35 * 208, 1.25, t, 0.1)
        x = lerp(-160, 215, ramp(t, -0.5, T * 0.5))
        shadow(c, x, 1760, 90, 0.3)
        going = t < T * 0.5
        mak(c, x, 1760, 1.5, t, phase=walk(x, 92), stride=92, rest=ramp(t, T * 0.5 - 0.25, T * 0.5 + 0.2), raised=ramp(t, T * 0.5 - 0.2, T * 0.5 + 0.35), look=(0.8, -0.7), mood="laugh" if not going else "smile", right=(62, -66 - 10 * math.sin(t * 7)), left=(-62, -60 - 10 * math.sin(t * 7)))
        # only we can see it: her feet do not touch the floor, and the plants near her are dying
        c.drawOval(skia.Rect(nx - 74, ny - 4, nx + 74, ny + 10), ink("#0c0a18", 0.5, blur=8))
    tint(c, "#ffd8a8", 0.25)


def s_warn(c, t, T):
    cam = (0, 20, 1.08 + 0.08 * t / T)
    canal(c, t, cam, True)
    with layer(c, cam, 1):
        hills(c, 1240, 8, "#2a4440", 3, low="#0e1a1e")
        stilt_house(c, 860, 1270, 0.6, t, 1)
        nak(c, 742, 1118, 0.5, t, 0.8, mood="flat", look=(-0.9, 0.3))  # listening
        mad = ramp(t, cue(2, T * 0.45), cue(2, T * 0.45) + 0.7)
        fx = lerp(520, 640, mad)
        for i, x in enumerate((130, 330)):
            shadow(c, x, 1720 - i * 30, 90, 0.4)
            g = 20 * math.sin(t * 5 + i)
            friend(c, x, 1720 - i * 30, 1.5, t, 41 + i * 5, girl=False, cloth=("#a8643a", "#5a7a4a")[i], mood="talk" if (int(t * 0.9) + i) % 2 else "sad", look=(0.8, 0), right=(74, 10 + g), wide=0.6)
        shadow(c, fx + 120, 1720, 90, 0.4)
        mak(c, fx + 120, 1720, 1.55, t, way=-1, mood="open" if mad > 0.5 else "flat", brow=1.2 * mad, look=(0.8, 0), right=(lerp(20, 78, mad), lerp(120, -28 + 14 * math.sin(t * 15), mad)), lean=6 * mad)
        fire(c, 470, 1810, 0.55, t, 620)
        for k in (-1, 1):
            limb(c, 470 - 70 * k, 1826, 470 + 60 * k, 1800, 12, 10, "#3a2418")


def s_gone(c, t, T):
    cam = (-40 + 80 * t / T, 0, 1.05)
    canal(c, t, cam, True, 560)
    with layer(c, cam, 1):
        hills(c, 1300, 8, "#20383c", 3, low="#0a1418")
        for i, x in enumerate((150, 545, 940)):
            stilt_house(c, x, 1400, 0.72, t, 1 if t < 0.7 + i * (T - 1.6) / 2 else 0, "#5a4038")
        water(c, 1480, 2300, t, "#22345c", "#060a1a", 3, "#a8bce8", 80, 560)
        x = lerp(-120, 900, t / T)
        for k in range(5):  # her long hair and white mist, passing over the water
            c.drawOval(skia.Rect(x - 230 - k * 60, 1440 + 14 * math.sin(t * 3 + k), x - 20 - k * 30, 1560), ink("#c0d4e0", 0.13, blur=22))
        c.saveLayer(None, ink("#000000", 0.92))
        nak(c, x, 1540 + 8 * math.sin(t * 2.4), 1.35, t, 1, mood="flat", look=(0.9, 0), trance=1, right=(76, 10), left=(50, 30), lean=10)
        c.restore()
    fog(c, t, 1560, "#a8bcd8", 0.25)


def limes(c, x, y, r=17):
    c.drawCircle(x, y, r, ink(shader=radial(x - 5, y - 6, r * 1.4, ["#c8e05a", "#5a8a2a"])))


def kitchen(c, t, T, arm=0.0, drop=0.0):
    """The house cut open: she cooks above, the ground is far below."""
    canal(c, t, (0, 0, 1.0), True, 930)
    hills(c, 1500, 10, "#2c3c34", 3, low="#0c1412")
    for x in (60, 1010):
        limb(c, x, 1660, x, 905, 26, 24, "#3f281e")
    c.drawRect(skia.Rect(-40, 210, 1120, 880), ink(shader=radial(430, 720, 900, ["#c08a52", "#5a3828", "#2a1a18"])))
    for x in range(-20, 1120, 74):
        c.drawLine(x, 210, x, 880, ink("#3a2218", 0.6, stroke=5))
    cut(c, poly([(-60, 220), (540, -60), (1140, 220), (1140, 150), (540, -130), (-60, 150)]), "#5a2c22")
    for x0, x1 in ((-60, 652), (694, 1140)):  # the floor has a gap
        cut(c, poly([(x0, 876), (x1, 876), (x1, 916), (x0, 916)]), "#6a4430")
    # clay stove and pot
    cut(c, smooth([(90, 876), (80, 770), (280, 770), (270, 876)]), "#8a4a34")
    c.drawPath(smooth([(130, 876), (140, 820), (220, 820), (230, 876)]), ink("#ffb03a"))
    glow(c, 180, 820, 430, "#ff9a3a", 0.6)
    cut(c, smooth([(95, 770), (75, 700), (180, 680), (285, 700), (265, 770)]), "#3a3034")
    smoke(c, 180, 690, t, "#e0d4c8", 0.4)
    for i, x in enumerate((840, 900, 960)):
        cut(c, smooth([(x - 26, 420), (x - 34, 370), (x, 345), (x + 34, 370), (x + 26, 420)]), CLOTH[i])
    c.drawRect(skia.Rect(780, 420, 1040, 438), ink("#4a2c1e"))


def s_lime(c, t, T):
    fall_at = cue(1, T * 0.5) + 0.7
    v = t - fall_at
    y = 850 if v < 0 else 850 + 900 * v * v
    k = ramp(v, 0.2, 1.2)
    with layer(c, (0, 330 * k, 1.12 - 0.12 * k), 1):
        kitchen(c, t, T)
        pound = abs(math.sin(t * 6)) if v < -0.6 else 0
        nak(c, 470, 876, 1.75, t, 0.15, look=(0.5, 0.7) if v < 0 else (0.8, 1), mood="smile" if v < 0 else "flat", right=(52, 84 - 26 * pound), left=(30, 112))
        cut(c, smooth([(500, 876), (490, 800), (610, 800), (600, 876)]), "#8a8078")
        rx = lerp(615, 673, ramp(t, T * 0.34, fall_at))
        limes(c, rx, min(y, 1640) if v > 0 else 860)
        limes(c, 570, 790)
        limes(c, 545, 786)
    fog(c, t * 1.6, 1600, "#a8c0b0", 0.2 * k)


def s_arm(c, t, T):
    k = ramp(t, 0.5, cue(3, T * 0.55) - 0.4)
    back = ramp(t, cue(3, T * 0.72) + 0.45, T - 0.2)
    grab = ramp(t, cue(3, T * 0.58), cue(3, T * 0.58) + 0.4)
    with layer(c, (0, 330 * min(1, 0.3 + 0.7 * k) * (1 - 0.55 * back), 1.0), 1):
        kitchen(c, t, T)
        reach = k * (1 - back)
        hy = lerp(905, 1618, reach)
        hand = nak(c, 520, 876, 1.75, t, 0.35 + 0.4 * k, look=(0.7, 1), mood="flat", brow=0.3, right=(66, 112), left=(-14, 156))[1]
        limes(c, 673, 1640 if back == 0 else hy + 22)
        pts = [hand] + [(673 + 13 * math.sin(t * 3 + i * 1.1) * reach, lerp(max(hand[1] + 30, 800), hy, i / 9)) for i in range(10)]
        c.drawPath(smooth(pts, False), ink("#5a5a5a", stroke=36))
        c.drawPath(smooth(pts, False), ink("#c4b49c", stroke=29))
        fingers(c, 673 + 13 * math.sin(t * 3 + 9.9) * reach, hy - 8, 90, "#c4b49c", 0.9 - 0.5 * grab, 0.2 + 0.9 * grab, t, 1.35)
        # he is standing under the house
        shadow(c, 260, 1668, 90, 0.4)
        mak(c, 260, 1668, 1.35, t, look=(0.8, -0.1 + 0.2 * reach), mood="open" if k > 0.3 else "smile", wide=k, brow=-1 * k, lean=-5 * k, left=(-22, 152), right=(26, 150))


def s_saw(c, t, T):
    sky(c, ["#0a0e22", "#1c2238", "#3a2a30"])
    glow(c, 860, 500, 700, "#ff9a3a", 0.35)
    with at(c, 540 + 3 * math.sin(t * 40), 2360, 1):
        mak(c, 0, 0, 4.6 + 0.35 * t / T, t, look=(0.5 + 0.1 * math.sin(t * 20), -0.4), wide=1, mood="open", brow=-1.6, shut=0)


def s_run(c, t, T):
    cam = (0, 0, 1.04)
    canal(c, t, cam, True, 860)
    near = ramp(t, 0, T)
    with layer(c, cam, 1):
        hills(c, 1330, 10, "#24403c", 3, low="#0a1416")
        temple(c, lerp(1420, 800, near), 1420, 0.95, t, 1)
        for i in range(6):
            palm(c, (i * 330 - t * 430) % 1980 - 350, 1500, 1.35, t, "#16302e", "#1c2430", i)
        c.save()  # the path rushes back under him
        c.translate(-430 * t, 0)
        cobbles(c, 1610, 2300, "#4d5148", 5, 430 * t - 260, 430 * T + W + 300)
        c.restore()
        mx = lerp(420, 640, near)
        # she comes, longer than any woman
        nx, ny = lerp(-260, 270, ease(near * 1.05)), 1430 + 30 * math.sin(t * 3)
        for k in range(9):
            pts = [(nx + 10, ny - 350 + k * 5), (nx - 150, ny - 380 + k * 24 + 26 * math.sin(t * 5 + k)), (nx - 330, ny - 300 + k * 40 + 50 * math.sin(t * 4 + k * 0.7)), (nx - 520, ny - 270 + k * 52 + 70 * math.sin(t * 3.6 + k))]
            c.drawPath(smooth(pts, False), ink(mix(HAIR_, "#3a4a5a", 0.08 * k), stroke=30 - 2 * k))
        for k in range(4):
            c.drawOval(skia.Rect(nx - 330 - k * 70, ny - 150, nx - 20 - k * 40, ny + 60), ink("#c0d8e4", 0.13, blur=26))
        nak(c, nx, ny, 1.75, t, 1, mood="open", trance=1, look=(1, 0), right=(82, -10 + 16 * math.sin(t * 6)), left=(78, 14 + 16 * math.sin(t * 6 + 1)), lean=24)
        shadow(c, mx, 1720, 90, 0.4)
        mak(c, mx, 1720, 1.5, t, phase=walk(430 * t + mx, 172), stride=172, mood="open", wide=1, brow=-1.4, lean=12, look=(-0.7, -0.3))
    leaves(c, t, 4, 14, "#3a5a3a", 1000, 1700, -520)
    fog(c, t, 1480, "#a8bcd8", 0.14)


def s_shrine(c, t, T):
    cam = (0, 0, 1.02 + 0.1 * ease(t / T))
    with layer(c, cam, 1):
        c.drawRect(skia.Rect(-300, -300, 1400, 2300), ink(shader=radial(540, 800, 1200, ["#c0563a", "#6a2430", "#240f1c"])))
        for i in range(9):  # dresses, brought by strangers
            x = -30 + i * 140
            w = 7 * math.sin(t * 1.3 + i)
            col = ("#e2738a", "#e8c25a", "#5aa0a8", "#c84a4a", "#9a6ab8", "#f0e0d0", "#58a070", "#e08a4a", "#d8609a")[i]
            c.drawLine(x, 190, x, 236, ink("#d9a53e", stroke=5))
            cut(c, smooth([(x - 42, 240), (x, 228), (x + 42, 240), (x + 32, 340), (x + 62 + w, 540), (x + w, 556), (x - 62 + w, 540), (x - 32, 340)]), col)
            c.drawPath(smooth([(x - 33, 342), (x, 350), (x + 33, 342)], False), ink("#f0c860", stroke=8))
        c.drawRect(skia.Rect(-300, 176, 1400, 196), ink("#d9a53e"))
        cut(c, poly([(170, 1320), (170, 760), (300, 640), (780, 640), (910, 760), (910, 1320)]), "#d9a53e")
        cut(c, poly([(215, 1320), (215, 790), (320, 690), (760, 690), (865, 790), (865, 1320)]), "#7a2028")
        # the golden statue, with the baby
        nak(c, 540, 1350, 1.95, 0.6, 0, cloth="#e0508a", mood="smile", look=(0, 0), shut=0, left=(-6, 94), right=(-36, 92))
        c.save()
        baby(c, 540, 1350 - 1.95 * 205, 1.6, 0)
        c.restore()
        for k in range(12):
            a = math.pi * (0.12 + 0.76 * k / 11)
            c.drawCircle(540 + 118 * math.cos(a), 1060 + 128 * math.sin(a), 16, ink("#f0a830" if k % 2 else "#fff2d0"))
        cut(c, poly([(-80, 1330), (1160, 1330), (1160, 1390), (-80, 1390)]), "#a8322e")
        cut(c, poly([(-80, 1390), (1160, 1390), (1160, 1960), (-80, 1960)]), "#6a1c24")
        candle(c, 110, 1332, t, 1.0, 420)
        candle(c, 970, 1332, t + 2, 1.0, 420)
        for k in range(5):  # incense
            c.drawLine(300 + k * 9, 1332, 292 + k * 13, 1240, ink("#c87a4a", stroke=4))
            c.drawCircle(292 + k * 13, 1240, 4, ink("#ff8a3a"))
        smoke(c, 316, 1236, t, "#e8dcd8", 0.4, 0.8)
        # toys for the baby
        cut(c, smooth([(720, 1332), (716, 1272), (752, 1236), (792, 1272), (788, 1332)]), "#b07a4a")
        c.drawCircle(754, 1220, 32, ink("#b07a4a"))
        for q in (-1, 1):
            c.drawCircle(754 + q * 25, 1194, 13, ink("#8a5a34"))
            c.drawCircle(754 + q * 11, 1216, 4.5, ink("#1c1014"))
        cut(c, poly([(820, 1326), (820, 1290), (850, 1290), (862, 1262), (900, 1262), (904, 1326)]), "#3a7ac0")
        for q in (838, 886):
            c.drawCircle(q, 1328, 13, ink("#20202c"))
        c.drawCircle(676, 1312, 21, ink("#e8b03a"))
        # someone praying, and someone else behind them
        g = ramp(t, T * 0.5, T * 0.85)
        c.saveLayer(None, ink("#000000", 0.75 * g))
        nak(c, 860, 1990, 2.0, t, 1, mood="smile", look=(-0.5, 0.2), left=(-18, 156), right=(18, 156))
        c.restore()
        friend(c, 420, 2030, 1.9, t, 47, girl=True, back=True, cloth="#4a6a9a", left=(26, 6), right=(-26, 6))
    specks(c, t, a=0.5)


FILM = [(s_home, 8), (s_door, 9), (s_warn, 8), (s_gone, 4), (s_lime, 8), (s_arm, 7), (s_saw, 2), (s_run, 7), (s_shrine, 9)]
BLACK = {0: (0.5, 0), 3: (0.2, 0.3), 7: (0, 0.3), 8: (0.4, 0.7)}

if __name__ == "__main__":
    run(FILM, BLACK, __file__)
