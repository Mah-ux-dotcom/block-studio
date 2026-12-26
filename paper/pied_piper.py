"""The Pied Piper of Hamelin as a paper-puppet film. Silent and without text: the voice is recorded over it.

python pied_piper.py OUT.mp4            the whole film
python pied_piper.py OUT.jpg --stills   two pictures of every shot
"""
import multiprocessing
import subprocess
import sys
from pathlib import Path

from paper_kit import *

FPS = 30


def quad(c, src_w, src_h, pts):
    """Lay flat drawing (0..src_w, 0..src_h) onto four corners: a wall seen at an angle."""
    m = skia.Matrix()
    m.setPolyToPoly([skia.Point(0, 0), skia.Point(src_w, 0), skia.Point(src_w, src_h), skia.Point(0, src_h)], [skia.Point(*p) for p in pts])
    c.concat(m)


def alley(c, t, zoom=1.0, on=1.0):
    vx, vy = 540, 930
    sky(c, ["#0d1030", "#2a2a60", "#4a3f70"], 1200)
    stars(c, t, 4, 70, 700)
    moon(c, 690, 330, 58)
    clouds(c, t, "#2c2b58", 460, 3, 9, 0.5)
    with at(c, W / 2, vy, zoom):
        c.translate(-W / 2, -vy)
        house(c, 395, 1090, 290, 330, seed=12, t=t, wall="#6f6a80", roof="#3a3354", lit=0.15, beam="#241c2c")
        c.save()
        quad(c, 1000, 700, [(395, 1085), (685, 1085), (1700, 2050), (-620, 2050)])
        cobbles(c, 0, 700, "#57546e", 4, 0, 1000)
        c.restore()
        for side in (0, 1):
            c.save()
            if side == 0:
                quad(c, 1500, 900, [(-500, -620), (405, 610), (405, 1090), (-500, 1990)])
            else:
                quad(c, 1500, 900, [(675, 610), (1580, -620), (1580, 1990), (675, 1090)])
            c.drawRect(skia.Rect(0, 0, 1500, 900), ink("#5b566c"))
            for k in range(3):
                house(c, 20 + 490 * k, 900, 440, 690, seed=31 + k + side * 9, t=t, wall=["#8a8296", "#7f7a90", "#92889a"][k], roof="#352c48", lit=0.12, beam="#241c2c")
            c.drawRect(skia.Rect(0, -400, 1500, 900), ink(shader=linear((0, 0), (1500, 0), [("#05040f", 0.75 - 0.6 * side), ("#05040f", 0.15 + 0.6 * side)])))
            c.restore()
        lantern(c, 250, 760, t, 1.15, on)
        glow(c, 300, 1340, 520, "#ffa23c", 0.2 * on)


def s_alley(c, t, T):
    alley(c, t, 1 + 0.07 * t / T)
    k = ramp(t, 3.2, T)
    c.saveLayer(None, ink("#000000", 0.82 * k))
    with at(c, 470, 1560, 1.0 + 0.55 * k, 1.25 + 0.55 * k):  # only a shadow comes, nobody casts it
        piper(c, 0, 0, 1, t, phase=t * 2.4, pose="stand", flat="#04030a")
    c.restore()
    leaves(c, t, 4, 8, y0=1350)
    fog(c, t, 1500, "#7f86c0", 0.13)


def s_town(c, t, T):
    cam = (30 - 60 * t / T, 0, 1 + 0.12 * ease(t / T))
    sky(c, ["#33245e", "#b0567a", "#f3a45e", "#ffd896"], 1050)
    with layer(c, cam, 0.15):
        glow(c, 760, 860, 520, "#ffd9a0", 0.7)
        c.drawCircle(760, 860, 95, ink("#fff0c4"))
        clouds(c, t, "#d8708a", 420, 6, 3, 0.55)
    with layer(c, cam, 0.35):
        hills(c, 890, 55, "#8a5a8a", 5)
        hills(c, 960, 40, "#6a4a7c", 8)
    with layer(c, cam, 0.7):
        birds(c, t, 250, 560, 8)
        skyline(c, 1120, "#8a5f74", t, 3, 15, 1.1, 0.45)
        steeple(c, 330, 1130, 1.0, "#a3788a", "#46506e")
        steeple(c, 690, 1140, 0.85, "#96708a", "#5a4468")
        wall = "#6d5670"
        cut(c, poly([(-300, 1085), (1400, 1085), (1400, 1260), (-300, 1260)]), wall)
        for x in range(-300, 1400, 46):
            c.drawRect(skia.Rect(x, 1062, x + 26, 1090), ink(wall))
        for x in (90, 540, 960):
            cut(c, poly([(x - 60, 1000), (x + 60, 1000), (x + 60, 1262), (x - 60, 1262)]), light(wall, 0.08), vertical=False)
            cut(c, poly([(x - 78, 1004), (x, 890), (x + 78, 1004)]), "#6d3040")
    with layer(c, cam, 1):
        hills(c, 1275, 10, "#4c5a48", 2)
        pines(c, 1300, "#2f4a48", 5, 13, (0.6, 1.1), t)
        water(c, 1330, 2300, t, "#c97a6c", "#2b1f4c", 3, "#ffe2b0", 80, 760)
        bx = 260 + t * 26
        with at(c, bx, 1500 + 5 * math.sin(t * 1.5), 1, turn=1.5 * math.sin(t * 1.3)):
            c.drawLine(10, -10, 10, -210, ink("#2a1a24", stroke=8))
            cut(c, smooth([(18, -205), (110, -130), (18, -45)]), "#e8d2b0")
            folk(c, -48, -6, 0.42, t, 41, "adult", right=(60, 40))
            cut(c, smooth([(-120, -30), (0, -12), (130, -38), (86, 22), (-80, 22)]), "#6a3d2c")
        reeds(c, 1960, t, "#241a38", 6, 50, (120, 330))


def s_kitchen(c, t, T):
    cam = (-10 + 40 * t / T, 130, 1.12 + 0.08 * t / T)
    c.drawPaint(ink("#1c120e"))
    with layer(c, cam, 1):
        c.drawRect(skia.Rect(-300, 0, 1400, 1400), ink(shader=linear((0, 0), (0, 1400), ["#8f6d4a", "#c29a68"])))
        for x in (-60, 330, 760, 1120):
            c.drawRect(skia.Rect(x, 0, x + 34, 1400), ink("#46291a"))
        for y in (250, 1370):
            c.drawRect(skia.Rect(-300, y, 1400, y + 38), ink("#3c2216"))
        c.drawRect(skia.Rect(-300, 1400, 1400, 2300), ink(shader=linear((0, 1400), (0, 1950), ["#6a4630", "#2c1a12"])))
        for i in range(8):
            c.drawLine(540 + (i - 3.5) * 170, 1408, 540 + (i - 3.5) * 420, 2100, ink("#2a170f", stroke=5))
        c.drawRect(skia.Rect(430, 470, 690, 760), ink("#0f1738"))
        c.save()
        c.clipRect(skia.Rect(430, 470, 690, 760))
        stars(c, t, 2, 160, 800)
        c.restore()
        c.drawRect(skia.Rect(430, 470, 690, 760), ink("#3a2013", stroke=26))
        c.drawLine(560, 470, 560, 760, ink("#3a2013", stroke=12))
        c.drawLine(430, 610, 690, 610, ink("#3a2013", stroke=12))
        for sx, n in ((60, 0), (800, 3)):  # shelves
            c.drawRect(skia.Rect(sx, 860, sx + 270, 882), ink("#3a2013"))
            for k in range(3):
                x = sx + 48 + k * 84
                if (k + n) % 2:
                    c.drawCircle(x, 822, 38, ink("#d8cdb4"))
                    c.drawCircle(x, 822, 24, ink("#b7a98c"))
                else:
                    cut(c, smooth([(x - 24, 860), (x - 34, 815), (x - 14, 780), (x + 14, 780), (x + 34, 815), (x + 24, 860)]), "#8a4a34")
        rat(c, 40 + (t * 150) % 360, 860, 0.62, t, seed=4)
        rat(c, 1060 - (t * 120) % 330, 860, 0.6, t, way=-1, seed=6)
        # mother up on a stool with her broom
        jump = -abs(math.sin(t * 5)) * 16
        c.drawRect(skia.Rect(770, 1290, 950, 1314), ink("#4a2a1a"))
        for x in (790, 920):
            c.drawLine(x, 1310, x + (x - 855) * 0.2, 1520, ink("#4a2a1a", stroke=18))
        shadow(c, 855, 1525, 140)
        a = 0.5 * math.sin(t * 7)
        hx, hy = 855 - 66, 1290 - 268 + jump
        with at(c, hx, hy, 1, turn=-28 + 22 * a):
            c.drawLine(0, 180, 0, -230, ink("#8a5a30", stroke=14))
            cut(c, poly([(-22, 175), (22, 175), (58, 300), (-58, 300)]), "#c79a48")
        folk(c, 855, 1290 + jump, 1.0, t, 23, "adult", mood="open", brow=-1, wide=1, look=(-0.7, 0.8), girl=True, hat="coif", cloth="#8a3f4a", left=(-34, 42), right=(70, -50 + 25 * a))
        # table
        c.drawRect(skia.Rect(-60, 1330, 640, 1372), ink(shader=linear((0, 1330), (0, 1372), ["#a06a3c", "#6a3f22"])))
        for x in (30, 540):
            c.drawRect(skia.Rect(x, 1370, x + 38, 1700), ink("#5a351e"))
        cut(c, smooth([(60, 1332), (66, 1270), (150, 1238), (240, 1268), (250, 1332)]), "#c98a42")
        for k in range(3):
            c.drawLine(108 + k * 40, 1262, 124 + k * 40, 1300, ink("#7a4a1e", stroke=6))
        cut(c, poly([(320, 1332), (320, 1266), (470, 1300), (470, 1332)]), "#e2b64e")
        for x, y, q in ((350, 1300, 9), (400, 1314, 8), (440, 1318, 5)):
            c.drawCircle(x, y, q, ink("#a87a24"))
        rat(c, 160, 1262, 0.8, t, 0, seed=1, look=1)
        rat(c, 420, 1300, 0.75, t, 0, -1, seed=2)
        rat(c, -80 + (t * 260) % 800, 1332, 0.85, t, seed=3)
        candle(c, 575, 1326, t, 0.9, 620)
        # cradle
        rock = 7 * math.sin(t * 2.4)
        with at(c, 330, 1800, 1.12, turn=rock):
            cut(c, smooth([(-175, -150), (-190, -270), (-120, -300), (-70, -150)]), "#7a4a2a")
            c.save()
            c.clipRect(skia.Rect(-300, -400, 300, -60))
            folk(c, -88, 14, 1.12, t, 3, "child", hat="coif", mood="open", wide=1, look=(0.9, -0.2), brow=-1, cloth="#e8dfca", girl=False)
            c.restore()
            cut(c, smooth([(-60, -150), (60, -190), (190, -140), (180, -90), (-150, -90)]), "#a8505e")
            cut(c, poly([(-190, -140), (200, -140), (165, 0), (-155, 0)]), "#8a5430")
            for x in (-100, 0, 100):
                c.drawLine(x, -130, x * 0.9, -8, ink("#5a3219", stroke=5))
            c.drawPath(smooth([(-190, 2), (0, 44), (200, 2)], False), ink("#5a3219", stroke=20))
            rat(c, 120, -140, 0.95, t, 0, -1, seed=8, look=0.6)
        r = random.Random(3)
        for i in range(9):
            way = r.choice((-1, 1))
            x = (r.uniform(0, 1500) + t * r.uniform(230, 380)) % 1500 - 200
            rat(c, x if way > 0 else W - x, r.uniform(1560, 1900), r.uniform(0.9, 1.35), t, 1, way, r.choice(["#4a4250", "#5a4a40", "#38323e"]), i)
    tint(c, "#8a78a0", 0.55)
    glow(c, 575, 1200, 760, "#ff9f3d", 0.4)


def s_gate(c, t, T):
    cam = (0, 0, 1.03 + 0.07 * t / T)
    sky(c, ["#7f8fb8", "#e2b79a", "#f6d9a4"], 1200)
    with layer(c, cam, 0.4):
        glow(c, 540, 900, 700, "#fff0c0", 0.75)
        hills(c, 1010, 50, "#9a98a8", 4)
        pines(c, 1090, "#75808a", 9, 18, (0.7, 1.2), t)
    with layer(c, cam, 1):
        c.save()
        quad(c, 1000, 700, [(400, 1060), (680, 1060), (1900, 2100), (-820, 2100)])
        cobbles(c, 0, 700, "#a08a78", 4, 0, 1000)
        c.restore()
        k = clamp(t / (T * 0.86))
        s = lerp(0.5, 1.42, k)
        y = lerp(1150, 1690, k)
        x = lerp(500, 560, k) + 10 * math.sin(t * 3)
        c.save()
        with at(c, x, y, s, -0.9 * s):
            c.drawPath(smooth([(-40, 0), (40, 0), (70, -350), (60, -640), (0, -760), (-60, -640), (-70, -350)]), ink("#2a1a2a", 0.28, blur=16))
        c.restore()

        def gate():
            g = skia.Path()
            g.addRect(skia.Rect(-400, 260, 1500, 1330))
            hole = skia.Path()
            hole.addRoundRect(skia.Rect(270, 640, 810, 1800), 270, 270)
            g = skia.Op(g, hole, skia.kDifference_PathOp)
            cut(c, g, "#8c7c80", lit=0.1, shade=0.4)
            c.save()
            c.clipPath(g, True)
            r = random.Random(4)
            for j, yy in enumerate(range(270, 1340, 62)):
                for xx in range(-380 + (j % 2) * 60, 1500, 122):
                    if r.random() < 0.55:
                        c.drawRoundRect(skia.Rect(xx, yy, xx + 112, yy + 52), 9, 9, ink(mix("#8c7c80", r.choice(["#5a4a5a", "#b8a498"]), 0.35), 0.6))
            c.restore()
            for i in range(13):
                a = math.pi + math.pi * i / 12
                with at(c, 540 + 302 * math.cos(a), 910 + 302 * math.sin(a), 1, turn=math.degrees(a) + 90):
                    cut(c, poly([(-36, -34), (36, -34), (31, 32), (-31, 32)]), "#a5948c")
            for xx in range(-400, 1500, 110):
                c.drawRect(skia.Rect(xx, 205, xx + 66, 264), ink("#80717a"))
            for i, xx in enumerate((130, 950)):
                cut(c, poly([(xx - 52, 420), (xx + 52, 420), (xx + 48 + 7 * math.sin(t * 2 + i), 740), (xx + 7 * math.sin(t * 2 + i), 690), (xx - 48 + 7 * math.sin(t * 2 + i), 740)]), ["#a8322e", "#31508a"][i])

        def stranger():
            piper(c, x, y, s, t, phase=t * 4.2 if k < 1 else None, pose="stand", smile=0.3)

        if y < 1335:
            stranger()
            gate()
        else:
            gate()
            stranger()
        shadow(c, 130, 1750, 90)
        folk(c, 130, 1750, 1.12, t, 21, "adult", mood="flat", brow=1, look=(0.8, -0.3), girl=False, hat="cap")
        shadow(c, 965, 1720, 90)
        folk(c, 965, 1720, 1.1, t, 24, "adult", way=-1, mood="open", brow=-1, look=(0.8, -0.3), girl=True, hat="hood", right=(0, 40))
        folk(c, 850, 1800, 1.15, t, 4, way=-1, mood="open", wide=0.7, look=(0.7, -0.6), hat="", left=(-20, 60))
    for i in range(3):
        rat(c, (t * 260 + i * 420) % 1500 - 200, 1850 + i * 24, 1.1, t, seed=i)
    fog(c, t, 1150, "#ffe9c8", 0.22)


def s_deal(c, t, T):
    cam = (0, 0, 1.02 + 0.08 * t / T)
    with layer(c, cam, 1):
        c.drawRect(skia.Rect(-300, -200, 1400, 1500), ink(shader=linear((0, 0), (0, 1500), ["#3c1f28", "#7a3f38"])))
        for x in range(-280, 1400, 190):
            c.drawRect(skia.Rect(x, 1010, x + 170, 1440), ink("#4a2a1e"))
            c.drawRect(skia.Rect(x + 18, 1034, x + 152, 1420), ink("#5c3726"))
        c.drawRect(skia.Rect(-300, 985, 1400, 1012), ink("#2f1a12"))
        for x in (330, 560):
            p = skia.Path()
            p.addRoundRect(skia.Rect(x, 350, x + 180, 940), 90, 90)
            c.drawPath(p, ink(shader=linear((0, 350), (0, 940), ["#f6c878", "#e98e55"])))
            c.save()
            c.clipPath(p, True)
            skyline(c, 900, "#a8607a", t, x, 6, 0.55, 0, x - 60, x + 240)
            for k in range(-6, 14):
                c.drawLine(x + k * 45, 340, x + k * 45 + 260, 950, ink("#4a2a2a", 0.7, stroke=4))
                c.drawLine(x + k * 45, 340, x + k * 45 - 260, 950, ink("#4a2a2a", 0.7, stroke=4))
            c.restore()
            c.drawPath(p, ink("#2f1a12", stroke=20))
        for x, col in ((130, "#31508a"), (930, "#a8322e")):
            w = 5 * math.sin(t + x)
            cut(c, poly([(x - 80, 300), (x + 80, 300), (x + 80 + w, 830), (x + w, 760), (x - 80 + w, 830)]), col)
            c.drawCircle(x, 520, 46, ink("#d6a549"))
            c.drawCircle(x, 520, 26, ink(col))
        c.drawRect(skia.Rect(-300, 1440, 1400, 2300), ink(shader=linear((0, 1440), (0, 2000), ["#5a3a30", "#1c1012"])))
        c.save()
        c.clipRect(skia.Rect(-300, 1440, 1400, 2300))
        for x in (330, 560):
            c.drawPath(poly([(x, 1440), (x + 180, 1440), (x + 40, 1960), (x - 220, 1960)]), ink("#ffb060", 0.17, blur=12))
        c.restore()
        deal = ramp(t, T * 0.72, T * 0.8)
        talk = T * 0.18 < t < T * 0.66
        shake = 5 * math.sin(t * 40) * (T * 0.62 < t < T * 0.78)
        shadow(c, 760, 1660, 170)
        shake2 = 7 * math.sin(t * 14) * deal * (t < T * 0.97)
        lean = 9 + 7 * ramp(t, 0.8, T * 0.4)
        wave = 30 * math.sin(t * 2.5) * (1 - deal)
        piper(c, 770, 1660, 1.36, t, way=-1, pose="reach", hand=(lerp(120, 116, deal), lerp(60 + wave, 222 + shake2 * 0.7, deal)), lean=lean, smile=0.4 + 0.6 * deal, eyes=0.5 * deal)
        laugh = T * 0.62 < t < T * 0.78
        cut(c, smooth([(60, 1665), (70, 1150), (110, 1050), (330, 1050), (360, 1150), (360, 1665)]), "#4a2418")
        folk(c, 225, 1670 + shake * 0.5, 1.42, t, 40, "adult", mood="laugh" if laugh or deal > 0.5 else ("flat" if talk else "talk"), belly=52, hat="mayor", cloth="#7a2f4a", hair="#8d8078", girl=False, look=(0.9, -0.5),
             brow=0.4 if not laugh else -0.6, right=(lerp(60, 166, deal), lerp(100, -14 + shake2, deal)), left=(-30, 66))
        # desk with papers and an uninvited guest
        cut(c, poly([(-60, 1520), (470, 1520), (450, 1900), (-60, 1900)]), "#5b321f")
        c.drawRect(skia.Rect(-60, 1490, 495, 1530), ink("#7a4a2c"))
        cut(c, poly([(60, 1490), (200, 1490), (220, 1474), (84, 1474)]), "#e8d9b0")
        rat(c, 330, 1492, 0.95, t, 0, seed=5, look=0.8 * math.sin(t) ** 2)
        candle(c, 30, 1490, t, 1, 460)
        for i in range(3):
            rat(c, 1300 - (t * 210 + i * 480) % 1500, 1770 + i * 45, 1.2, t, way=-1, seed=i)
    tint(c, "#c8a0b8", 0.35)
    specks(c, t, col="#ffd9a0", a=0.35)


def s_pipe(c, t, T):
    k = ramp(t, 0.2, 1.4)
    sky(c, ["#0c0a24", "#2c1b4c", "#4a2c58"])
    stars(c, t, 7, 90, 1300)
    with layer(c, (0, 0, 1 + 0.1 * t / T), 0.4):
        moon(c, 540, 560, 330)
    clouds(c, t, "#2a2150", 900, 5, 6, 0.7, 26)
    with at(c, 540, 830 + 90 * (1 - k), 1.12 + 0.07 * t / T, turn=2.5 * math.sin(t * 2.2)):
        piper_face(c, 0, 0, 1, t, play=True, eyes=0.35 + 0.65 * ramp(t, 1.5, 3), shut=1 - ramp(t, 0.9, 1.5))
    melody(c, 570, 1640, t, a=k, reach=680, up=900, n=4)
    melody(c, 570, 1640, t + 2, a=k, reach=680, up=760, n=4, way=-1)


def ratpack(c, t, n, x0, x1, y0, y1, seed=1, speed=0, s=(0.8, 1.25), way=1):
    r = random.Random(seed)
    items = sorted((r.uniform(y0, y1), r.uniform(x0, x1), i) for i in range(n))
    for y, x, i in items:
        q = random.Random(i)
        dx = 26 * math.sin(t * 1.3 + i)
        z = lerp(s[0], s[1], (y - y0) / max(1, y1 - y0))
        rat(c, x + dx + speed * t, y, z, t, 1, way, q.choice(["#4a4250", "#5a4a40", "#38323e", "#6a5a58"]), i)


def night_street(c, t, scroll, seed=0, lit=0.4, swing=0.0):
    sky(c, ["#0d1036", "#28285e", "#5a4a78"], 1200)
    stars(c, t, 5, 90, 700)
    moon(c, 800, 270, 72)
    c.save()
    c.translate(-scroll * 0.25, 0)
    skyline(c, 1030, "#3a355e", t, 6, 34, 1.15, 0.3, -300, 3000)
    c.restore()
    c.save()
    c.translate(-scroll, 0)
    r = random.Random(seed)
    x, i = -420, 0
    while x < 3400:
        w, h = r.choice([290, 330, 370]), r.choice([400, 460, 560])
        if x - scroll < W + 100 and x + w - scroll > -100:
            house(c, x, 1380, w, h, r.choice(["#d9c39a", "#c08a6a", "#b8b09a", "#caa878"]), r.choice(["#8a3b2a", "#5a3f5a", "#3f5468"]), 60 + i, t, lit, swing=swing)
        x += w + 40
        i += 1
    c.restore()


def s_rats(c, t, T):
    scroll = 90 * t
    night_street(c, t, scroll, 2, 0.35, 0.35)
    c.save()
    c.translate(-scroll, 0)
    cobbles(c, 1375, 2100, "#5a5674", 3, -300, 2400)
    c.restore()
    tint(c, "#7a80c0", 0.5)
    gather = ramp(t, 0, 3)
    for i in range(9):  # pouring out of the doors
        u = (t * 0.55 + i / 9) % 1
        rat(c, (i * 173 + 100) % 1200 - scroll * 0.4 + u * 120, lerp(1385, 1500, u), 0.6 + 0.3 * u, t, seed=i)
    ratpack(c, t, 34, -700 + 420 * gather, 900 * gather + 60, 1480, 1620, 3)
    px = 700 + 20 * math.sin(t)
    shadow(c, px, 1650, 150)
    mx, my = piper(c, px, 1650, 1.45, t, phase=t * 3.6, pose="play", eyes=0.6)
    melody(c, mx, my, t, reach=420, up=340)
    melody(c, mx, my, t + 1, a=0.55, reach=900, up=-560, n=3, way=-1)
    ratpack(c, t, 42, -900 + 560 * gather, 1000 * gather + 40, 1690, 1890, 4, 0, (1.15, 1.7))
    glow(c, px, 1300, 620, "#ffcf6a", 0.16)


def s_river(c, t, T):
    cam = (-20 + 40 * t / T, 0, 1.03 + 0.06 * t / T)
    sky(c, ["#0a0d2e", "#25265c", "#4a4478"], 1000)
    stars(c, t, 8, 110, 800)
    with layer(c, cam, 0.15):
        moon(c, 760, 380, 90)
        clouds(c, t, "#2a2a58", 520, 4, 4, 0.5)
    with layer(c, cam, 0.5):
        hills(c, 900, 45, "#2c2c5c", 6)
        skyline(c, 1000, "#33305a", t, 9, 12, 0.7, 0.5, -300, 520)
        steeple(c, 180, 1000, 0.55, "#3c3866", "#29304e")
        pines(c, 1010, "#20264a", 12, 12, (0.7, 1.1), t, 560, 1400)
    with layer(c, cam, 1):
        water(c, 1000, 2300, t, "#34508a", "#080c26", 3, "#c4d2ff", 95, 760)
        bank = smooth([(-500, 1190), (120, 1205), (360, 1240), (520, 1330), (430, 1420), (100, 1480), (-500, 1500)])
        cut(c, bank, "#4a4a5c", lit=0.12, shade=0.45)
        piper_x = 330
        shadow(c, piper_x, 1312, 120, 0.5)
        mx, my = piper(c, piper_x, 1310, 1.18, t, pose="play", eyes=0.7)
        melody(c, mx, my, t, reach=640, up=170)
        r = random.Random(5)
        for i in range(30):  # run, leap, gone
            u = (t * 0.42 + i / 30 + r.uniform(0, 0.02)) % 1
            lane = r.uniform(-1, 1)
            z = 0.95 + 0.25 * lane
            ex = 470 + r.uniform(-30, 60)
            if u < 0.55:
                rat(c, lerp(-260, ex, u / 0.55), 1350 + 65 * lane, z, t, seed=i)
            elif u < 0.68:
                v = (u - 0.55) / 0.13
                with at(c, ex + 190 * v, 1350 + 65 * lane - 150 * math.sin(v * math.pi) + 110 * v, 1, turn=-35 + 90 * v):
                    rat(c, 0, 0, z, t, seed=i)
            else:
                v = (u - 0.68) / 0.32
                sx, sy = ex + 200 + 60 * v, 1460 + 65 * lane
                splash(c, sx, sy, v * 1.6, 1.1)
        for i in range(12):  # heads going down the river
            u = (t * 0.1 + i / 12) % 1
            x, y = lerp(660, 1250, u), 1500 + 260 * ((i * 0.37) % 1) + 7 * math.sin(t * 3 + i)
            c.save()
            c.clipRect(skia.Rect(x - 100, y - 90, x + 100, y - 12 + 26 * u))
            rat(c, x, y + 26 * u, 1, t, 0, seed=i)
            c.restore()
            ripple(c, x, y - 10, (t * 0.8 + i * 0.3) % 1, 0.7)
        reeds(c, 1960, t, "#10122e", 6, 54, (130, 360))
    fog(c, t, 1060, "#8f9cdc", 0.2)


def coin(c, x, y, r, spin):
    k = max(0.12, abs(math.cos(spin)))
    c.drawOval(skia.Rect(x - r * k, y - r, x + r * k, y + r), ink("#b8842c"))
    c.drawOval(skia.Rect(x - r * k * 0.8, y - r * 0.82, x + r * k * 0.8, y + r * 0.82), ink("#f6cf62"))


def s_cheat(c, t, T):
    cam = (0, 0, 1.02 + 0.06 * t / T)
    sky(c, ["#4f8fc4", "#a9d2dc", "#f4e6be"], 1200)
    with layer(c, cam, 0.2):
        clouds(c, t, "#eef2ee", 330, 5, 3, 0.8)
    with layer(c, cam, 0.8):
        birds(c, t, 100, 480, 6, "#33415a")
        steeple(c, 560, 1250, 1.25, "#c8b498", "#5a7a86")
        for i, (x, w, h) in enumerate(((-150, 330, 470), (225, 300, 420), (640, 320, 480), (985, 340, 420))):
            house(c, x, 1330, w, h, ["#ead9ae", "#d6a07c", "#dcd3b8", "#e0bd86"][i], ["#a8452f", "#7a4a5a", "#4f6f80", "#a8452f"][i], 80 + i, t, 0, "#5a3a26")
    with layer(c, cam, 1):
        cobbles(c, 1325, 2300, "#b3a08c", 6)
        pts = [(-40, 640), (250, 740), (540, 765), (830, 740), (1120, 640)]
        c.drawPath(smooth(pts, False), ink("#5a3a26", stroke=5))
        for i in range(15):
            u = i / 14
            x, y = lerp(-40, 1120, u), 640 + 125 * (1 - (2 * u - 1) ** 2)
            w = 8 * math.sin(t * 4 + i)
            cut(c, poly([(x - 30, y), (x + 30, y), (x + w, y + 64)]), CLOTH[i % 8])
        cheer = 1 - ramp(t, T * 0.45, T * 0.55)
        for i, (x, y) in enumerate(((60, 1420), (185, 1395), (440, 1400), (570, 1390), (690, 1405), (1010, 1410))):
            up = -52 - 20 * math.sin(t * 9 + i * 2) if cheer > 0.5 else None
            hop = abs(math.sin(t * 6 + i)) * 16 * cheer
            shadow(c, x, y, 60, 0.25)
            folk(c, x, y - hop, 0.82, t, 60 + i, "adult" if i % 3 else "child", way=1 if x < 540 else -1, mood="laugh" if cheer > 0.5 else "flat", brow=0 if cheer > 0.5 else -0.8, look=(0.8, -0.1),
                 left=(-45, up) if up else None, right=(45, up) if up else None)
        for k in range(3):  # town hall steps
            cut(c, poly([(-300, 1555 + k * 62), (392 + k * 60, 1555 + k * 62), (392 + k * 60, 1620 + k * 62), (-300, 1620 + k * 62)]), mix("#c8bca8", "#8a7d78", k * 0.25))
        flick = T * 0.55
        away = ramp(t, T * 0.72, T * 0.78)
        wag = 26 * math.sin(t * 11) * away
        folk(c, 215, 1560, 1.42, t, 40, "adult", mood="talk" if t < flick or away > 0.3 else "smile", belly=52, hat="mayor", cloth="#7a2f4a", hair="#8d8078", girl=False, look=(0.9, -0.3), brow=0.9,
             right=(lerp(95, 125, away), lerp(20, -45, away) + wag), left=(-22, 60))
        with at(c, 128, 1370, 1):  # the full purse stays with him
            cut(c, smooth([(-52, 26), (-44, -26), (-14, -52), (14, -52), (46, -26), (54, 28), (0, 46)]), "#a87838")
            c.drawLine(-18, -50, 18, -50, ink("#5a3219", stroke=9))
        shadow(c, 800, 1760, 170, 0.35)
        piper(c, 810, 1760, 1.42, t, way=-1, pose="reach", hand=(150, 58), lean=5 + 4 * away, smile=0.1)
        v = t - flick
        if v > 0:
            x = 400 + 210 * min(v, 1.3)
            y = 1330 - 420 * v + 620 * v * v
            y = y if y < 1760 else 1760 - abs(math.sin((v - 0.95) * 9)) * 46 * max(0, 1 - (v - 0.95) * 0.9)
            coin(c, x if y < 1760 else 673, min(y, 1760), 26, v * 13 if v < 2.0 else 0.4)
    tint(c, "#ffe9c0", 0.3)


def s_smile(c, t, T):
    k = ramp(t, 1.4, T * 0.8)
    top, low = mix("#5a86a8", "#07050f", k), mix("#e0c69a", "#2a0f22", k)
    sky(c, [top, low])
    glow(c, 540, 900, 900, "#7a2030", 0.35 * k)
    with at(c, 540, 860, 1.12 + 0.24 * ease(t / T), turn=5 * ramp(t, T * 0.5, T)):
        piper_face(c, 0, 0, 1, t, smile=0.02 + 0.98 * k, eyes=k, dim=0.3 * k, look=(0, 0.6 * (1 - ramp(t, 0.8, 1.6))), shut=1.0 if 1.0 < t < 1.12 else 0)
    c.drawRect(skia.Rect(0, 0, W, H), ink("#05030a", 0.22 * k))


def s_church(c, t, T):
    cam = (-25 + 50 * t / T, 0, 1.04)
    sky(c, ["#2a3a6e", "#a8708a", "#f0b48a"], 1300)
    stars(c, t, 3, 40, 420)
    with layer(c, cam, 0.25):
        clouds(c, t, "#b87a94", 420, 5, 8, 0.5)
        birds(c, t, 100, 420, 6)
    with layer(c, cam, 0.8):
        skyline(c, 1290, "#6a5478", t, 12, 15, 1.0, 0.12)
        stone = "#8a7a8c"
        cut(c, poly([(395, 1420), (395, 330), (685, 330), (685, 1420)]), stone, vertical=False)
        cut(c, poly([(375, 334), (540, -120), (705, 334)]), "#3f5468", vertical=False)
        cut(c, poly([(60, 1420), (60, 960), (230, 790), (850, 790), (1020, 960), (1020, 1420)]), stone)
        cut(c, poly([(25, 972), (220, 772), (860, 772), (1055, 972)]), "#4a3f58")
        with at(c, 540, 400, 1, turn=17 * math.sin(t * 3.4)):  # the bell
            c.drawCircle(0, 0, 10, ink("#2a1c1c"))
            c.drawPath(smooth([(-22, 8), (22, 8), (36, 74), (56, 98), (-56, 98), (-36, 74)]), ink("#d09a3e"))
            c.drawCircle(-9 * math.sin(t * 3.4), 106, 12, ink("#7a5422"))
        c.drawRoundRect(skia.Rect(462, 370, 618, 560), 70, 70, ink("#1d1730", stroke=16))
        for i, x in enumerate((165, 305, 775, 915)):
            p = skia.Path()
            p.addRoundRect(skia.Rect(x - 45, 1010, x + 45, 1290), 45, 45)
            c.save()
            c.clipPath(p, True)
            r = random.Random(i)
            for yy in range(1000, 1300, 34):
                for xx in range(x - 48, x + 50, 32):
                    c.drawRect(skia.Rect(xx, yy, xx + 32, yy + 34), ink(r.choice(["#f0b440", "#d8503a", "#4a7ac0", "#5aa070", "#f0d890"]), 0.9 + 0.1 * math.sin(t * 4 + xx)))
                    c.drawRect(skia.Rect(xx, yy, xx + 32, yy + 34), ink("#241a2c", stroke=4))
            for q in range(2):  # heads bent in prayer inside
                c.drawCircle(x - 20 + q * 40, 1262 + 4 * math.sin(t * 1.3 + q + i), 21, ink("#2a1830", 0.75))
                c.drawRect(skia.Rect(x - 45 + q * 42, 1276, x + 3 + q * 42, 1300), ink("#2a1830", 0.75))
            c.restore()
            c.drawPath(p, ink("#3a2f42", stroke=12))
            glow(c, x, 1150, 230, "#ffb45a", 0.42)
        door(c, 465, 1420, 150, 270, "#4a2a1e")
        c.drawCircle(540, 900, 60, ink("#f0c060"))
        for k in range(8):
            a = k * TAU / 8 + 0.2
            c.drawLine(540, 900, 540 + 60 * math.cos(a), 900 + 60 * math.sin(a), ink("#3a2f42", stroke=6))
        c.drawCircle(540, 900, 60, ink("#3a2f42", stroke=12))
    with layer(c, cam, 1):
        cobbles(c, 1415, 2300, "#6a6078", 6)
        x = lerp(-230, 760, ease(t / (T * 0.72)))
        go = t < T * 0.68
        play = t > T * 0.7
        shadow(c, x, 1720, 160)
        if play:
            mx, my = piper(c, x, 1720, 1.5, t, pose="play", coat="hunter", eyes=0.8)
            melody(c, mx, my, t, a=ramp(t, T * 0.7, T * 0.85), reach=500, up=420)
            melody(c, mx, my, t + 1, a=ramp(t, T * 0.7, T * 0.85), reach=900, up=620, way=-1)
        else:
            piper(c, x, 1720, 1.5, t, phase=t * 3.4 if go else None, pose="stand", coat="hunter", eyes=0.4)
    fog(c, t, 1420, "#e8b8b0", 0.16)


def s_doors(c, t, T):
    cam = (0, 0, 1.03 + 0.08 * t / T)
    sky(c, ["#4a4a80", "#d08a90"], 1000)
    with layer(c, cam, 1):
        c.drawRect(skia.Rect(-300, 760, 1400, 1430), ink("#3a2a3c"))
        for i, x in enumerate((-105, 372, 850)):
            o = ramp(t, 0.35 + i * 0.45, 1.25 + i * 0.45)
            house(c, x - 60, 1430, 440, 760, ["#c0a078", "#a87860", "#b8a890"][i], ["#7a3a34", "#4a4a68", "#6a3a4a"][i], [104, 109, 113][i], t, 0.0)
            dx, dw, dh = x + 60, 210, 400
            door(c, dx, 1432, dw, dh, ["#6b2f2a", "#3e4f3a", "#4a3a5a"][i], o)
            if o > 0.3:
                glow(c, dx + dw / 2, 1260, 330, "#ffb45a", 0.45 * o)
        cobbles(c, 1428, 2300, "#6d6078", 8)
        for i, x in enumerate((-105, 372, 850)):
            for j in range(3):
                w = t - (0.95 + i * 0.45 + j * 0.8)
                if w <= 0:
                    continue
                k = ease(w / 2.2)
                cx = x + 165 + (j - 1) * 105 * k
                cy = lerp(1440, 1560 + 95 * j, k)
                s = lerp(1.05, 1.5 + 0.14 * j, k)
                shadow(c, cx, cy, 60 * s)
                folk(c, cx, cy, s, t, 100 + i * 5 + j * 3, phase=w * 5 if k < 0.98 else t * 5 + j, dance=0.35, trance=1, mood="smile", hat=["", "cap", "coif"][(i + j) % 3])
    melody(c, -20, 1050, t, a=0.8, reach=1150, up=120, n=4)
    tint(c, "#9a90c8", 0.4)


def ridge(x):
    return 1330 - 0.36 * x + 34 * math.sin(x / 170)


def s_hill(c, t, T):
    sky(c, ["#3a2560", "#c0486a", "#ff9a50", "#ffe09a"], 1400)
    with layer(c, (0, 0, 1 + 0.08 * t / T), 0.3):
        glow(c, 640, 960, 820, "#ffe8a8", 0.8)
        c.drawCircle(640, 960 - 6 * t, 300, ink(shader=linear((0, 660), (0, 1260), ["#fff6cc", "#ffc060"])))
        clouds(c, t, "#e0607a", 520, 6, 5, 0.6, 16)
        birds(c, t, 160, 560, 8, "#2a1530")
        hills(c, 1240, 60, "#a0486a", 5)
        pines(c, 1290, "#7a3a62", 3, 16, (0.6, 1.0), t)
    ink_ = "#1d0f26"
    p = smooth([(x, ridge(x)) for x in range(-300, W + 400, 60)], False)
    p.lineTo(W + 400, 2300)
    p.lineTo(-300, 2300)
    p.close()
    c.drawPath(p, ink(shader=linear((0, 950), (0, 1900), ["#34183a", "#0e0716"])))
    r = random.Random(9)
    for x in range(-250, 1400, 17):
        y = ridge(x)
        h = r.uniform(10, 34)
        c.drawLine(x, y + 5, x + 6 * math.sin(t * 2 + x) + 4, y - h, ink(ink_, stroke=4))
    px = 520 + 33 * t
    mx, my = piper(c, px, ridge(px) + 6, 0.98, t, phase=t * 3.6, pose="play", flat=ink_)
    melody(c, mx, my, t, reach=420, up=200)
    melody(c, mx, my, t + 1, a=0.7, reach=900, up=-330, n=3, way=-1)
    for i in range(20):
        q = random.Random(i + 3)
        x = px - 150 - i * 88 + 10 * math.sin(t * 2 + i)
        if x > -150:
            folk(c, x, ridge(x) + 5, q.uniform(0.62, 0.92), t, 200 + i, phase=t * 6.5 + i * 1.3, dance=1.0, flat=ink_, hat=q.choice(["", "cap", "", "hood"]),
                 left=(-40, -44 + 18 * math.sin(t * 6 + i)), right=(42, -40 + 18 * math.sin(t * 6 + i + 2)))
    r = random.Random(2)
    for i in range(24):
        x = i * 52 - 60
        c.drawPath(smooth([(x, 1960), (x + r.uniform(-20, 20) + 8 * math.sin(t * 1.5 + i), 1960 - r.uniform(90, 250))], False), ink("#07030c", stroke=9))


def mountain(c, t, gap, inside=1.0, shake=0.0):
    """The rock face; `gap` is how far it stands open."""
    c.save()
    c.translate(shake * 7 * math.sin(t * 47), shake * 5 * math.sin(t * 39))
    r = random.Random(6)
    crag = [(-300, 1500), (-260, 1010), (-120, 900), (-60, 760), (60, 690), (110, 560), (215, 520), (270, 390), (365, 350), (420, 235), (520, 250), (575, 150), (660, 262), (735, 285), (790, 420), (890, 470), (930, 610), (1040, 660), (1090, 800), (1220, 900), (1290, 1040), (1400, 1500)]
    rock = poly(crag)
    c.drawPath(rock, ink(shader=linear((0, 150), (0, 1500), ["#6a6496", "#24203e"])))
    c.save()
    c.clipPath(rock, True)
    for i in range(1, len(crag) - 1):  # the shadow side of every spur
        x, y = crag[i]
        if crag[i][1] < crag[i + 1][1] or i % 3 == 0:
            c.drawPath(poly([(x, y), (x + 95 + 20 * (i % 3), y + 260), (x + 30, y + 560), (x - 40, y + 230)]), ink("#1c1836", 0.34))
        else:
            c.drawPath(poly([(x, y), (x + 40, y + 190), (x - 20, y + 420), (x - 75, y + 170)]), ink("#8d86b8", 0.2))
    c.restore()
    for _ in range(34):
        x, y, w = r.uniform(-60, 1140), r.uniform(520, 1420), r.uniform(50, 150)
        if y > 220 + abs(x - 560) * 0.95 + 90:
            pts = [(x, y), (x + w, y - w * 0.4), (x + w * 1.4, y + w * 0.3), (x + w * 0.5, y + w * 0.62)]
            c.drawPath(poly(pts), ink(r.choice(["#6c6898", "#35305a", "#453f6e"]), 0.5))
    if gap > 0.001:
        w = 250 * gap
        zig = [(0, 0), (0.3, -1), (0.1, 1), (0.6, -0.7), (0.8, 0.9), (1.0, -0.4), (1.0, 0.0)]
        top, base = 1420 - 830 * min(1, gap * 2.2), 1436
        left = [(545 - w * (0.12 + 0.88 * (i / 6) ** 0.6) + 24 * z * min(1, gap * 4), lerp(top, base, i / 6)) for i, (_, z) in enumerate(zig)]
        right = [(565 + w * (0.12 + 0.88 * (i / 6) ** 0.6) + 24 * z * min(1, gap * 4), lerp(top, base, i / 6)) for i, (_, z) in enumerate(zig)]
        mouth_ = poly(left + right[::-1])
        c.drawPath(mouth_, ink(shader=radial(555, 1300, 900, ["#fffbe0", "#ffce62", "#d0661e"]), a=1))
        c.save()
        c.clipPath(mouth_, True)
        for i in range(9):
            a = -math.pi * (0.08 + 0.84 * i / 8) + 0.05 * math.sin(t + i)
            c.drawPath(poly([(555, 1400), (555 + 1200 * math.cos(a - 0.05), 1400 + 1200 * math.sin(a - 0.05)), (555 + 1200 * math.cos(a + 0.05), 1400 + 1200 * math.sin(a + 0.05))]), ink("#fff6c8", 0.3))
        c.restore()
        c.drawPath(mouth_, ink("#17112a", stroke=13))
        glow(c, 555, 1220, 1000 * min(1, 0.35 + gap), "#ffbe4a", 0.75 * min(1, gap * 2.5) * inside)
    c.restore()


def moor(c, t):
    sky(c, ["#1a1a48", "#4a3a78", "#a86a80"], 1400)
    stars(c, t, 6, 70, 700)
    clouds(c, t, "#3a3268", 380, 5, 4, 0.6)
    pines(c, 1300, "#2c2850", 4, 16, (0.9, 1.6), t)


def ground(c, t):
    hills(c, 1425, 8, "#4a4668", 5, low="#0d0b1c")


def s_open(c, t, T):
    gap = ramp(t, 0.9, T * 0.95)
    with layer(c, (0, 0, 1 + 0.05 * t / T), 1):
        moor(c, t)
        mountain(c, t, gap, 1, ramp(t, 0.5, 0.9) * (1 - ramp(t, T * 0.85, T)))
        ground(c, t)
        c.drawPath(poly([(545 - 260 * gap, 1440), (565 + 260 * gap, 1440), (900 * gap + 560, 2200), (560 - 900 * gap, 2200)]), ink("#ffbe4a", 0.33 * gap, blur=26))
        r = random.Random(5)
        for i in range(16):  # falling stones
            v = t - 0.8 - i * 0.17
            if v > 0:
                x, y = r.uniform(330, 780), r.uniform(600, 900) + 520 * v * v
                if y < 1470:
                    with at(c, x, y, r.uniform(0.5, 1.3), turn=v * 200):
                        cut(c, poly([(-18, -12), (12, -18), (20, 8), (-6, 17)]), "#4a4470")
        shadow(c, 560, 1560, 130)
        with at(c, 560, 1560, 1.05):
            up = ramp(t, 0.1, 0.8)
            piper(c, 0, 0, 1, t, pose="reach", hand=(lerp(60, 120, up), lerp(200, -190, up)), coat="hunter")
        for i in range(13):
            x = (i * 137 + 40) % 1000 + 40
            y = 1640 + (i % 4) * 62
            if abs(x - 560) > 60 or y > 1700:
                shadow(c, x, y, 60)
                folk(c, x, y, 1.0 + (y - 1640) / 500, t, 100 + i * 3, phase=t * 5 + i, dance=0.3, back=True, hat=["", "cap", ""][i % 3])


def s_inside(c, t, T):
    shut = ramp(t, T * 0.66, T * 0.82)
    gap = 1 - shut
    with layer(c, (0, 0, 1.05 + 0.1 * ramp(t, T * 0.75, T)), 1):
        moor(c, t)
        mountain(c, t, gap if gap > 0.004 else 0, 1, 1.0 if 0 < shut < 1 else 0)
        ground(c, t)
        if gap > 0:
            c.drawPath(poly([(545 - 260 * gap, 1440), (565 + 260 * gap, 1440), (900 * gap + 560, 2200), (560 - 900 * gap, 2200)]), ink("#ffbe4a", 0.33 * gap, blur=26))
        people = []
        for i in range(17):
            x0 = (i * 137 + 40) % 1000 + 40
            y0 = 1610 + (i % 5) * 62
            k = clamp((t - i * 0.12) / (T * 0.4))
            people.append((lerp(y0, 1432, k), lerp(x0, 555 + (i % 3 - 1) * 60, k ** 0.8), k, i))
        for y, x, k, i in sorted(people):
            if k < 1:
                s = lerp(1.05 + (y - 1600) / 600, 0.5, k)
                c.saveLayer(None, ink("#000000", 1 - ramp(k, 0.86, 1)))
                shadow(c, x, y, 55 * s)
                folk(c, x, y, s, t, 100 + i * 3, phase=t * 6 + i, dance=0.5, back=True, hat=["", "cap", ""][i % 3])
                c.restore()
        if shut < 0.8:
            if t < T * 0.5:
                piper(c, 730, 1470, 0.78, t, way=-1, pose="play", coat="hunter", eyes=1)
            elif t < T * 0.66:  # the last one in
                k = ramp(t, T * 0.5, T * 0.65)
                c.saveLayer(None, ink("#000000", 1 - ramp(k, 0.75, 1)))
                piper(c, lerp(730, 560, k), 1465, lerp(0.78, 0.62, k), t, way=-1, phase=t * 4, pose="stand", coat="hunter", eyes=1)
                c.restore()
        # one small shoe is left behind
        drop = clamp((t - 2.7) / 0.35)
        if drop > 0:
            with at(c, 610, 1660 - 70 * (1 - drop) ** 2, 1.7, turn=-8 - 50 * (1 - drop)):
                shadow(c, 4, 4, 38)
                cut(c, smooth([(-26, 2), (-26, -34), (-4, -36), (2, -16), (32, -12), (38, 3)]), "#b5473a")
                c.drawPath(smooth([(-24, -34), (-14, -37), (-4, -36)], False), ink("#e8dfca", stroke=6))
        tint(c, "#5a5c9c", 0.5 * shut)
    fog(c, t, 1560, "#8f96d0", 0.24 * shut)


def s_two(c, t, T):
    first, second = ramp(t, T * 0.24, T * 0.32), ramp(t, T * 0.58, T * 0.66)
    x = lerp(0, -175, first) + lerp(0, 360, second)
    cam = (x, 90 * first, 1.0 + 0.36 * first)
    moor(c, t)
    with layer(c, cam, 0.55):
        mountain(c, t, 0)
    with layer(c, cam, 1):
        ground(c, t)
        for i, gx in enumerate((-10, 1090)):  # the parents come up the hill with lamps
            folk(c, gx, 1470, 0.8, t, 60 + i * 3, "adult", way=1 if i == 0 else -1, mood="sad", brow=-1, look=(0.7, 0.2), right=(70, 30), girl=bool(i))
            lantern(c, gx + (62 if i == 0 else -62), 1290, t, 0.5)
        c.drawPath(smooth([(180, 1700), (250, 1610), (420, 1600), (500, 1690), (450, 1740), (220, 1740)]), ink("#3a3658"))
        # the blind child tells, and cannot point
        shadow(c, 350, 1690, 90)
        nod = 5 * math.sin(t * 2)
        c.drawLine(258, 1395, 236, 1700, ink("#8a6a42", stroke=11))
        folk(c, 350, 1690, 1.75, t, 11, shut=1, mood="talk" if first > 0.5 and second < 0.5 else "sad", hat="", hair="#c98a3a", cloth="#3f6f86", girl=False, brow=-0.8, left=(-45, 26), right=(52, 24 + nod))
        # the silent child points, and cannot tell
        shadow(c, 745, 1700, 90)
        p = ramp(t, T * 0.66, T * 0.74)
        folk(c, 745, 1700, 1.75, t, 12, way=1, mood="flat", hat="", hair="#3a2420", cloth="#b5473a", girl=True, brow=-1, wide=0.4 * second, look=(-0.4 - 0.5 * p, -0.5 * p),
             left=(lerp(-14, -66, p), lerp(88, -58, p)), right=(lerp(12, -14, second), lerp(88, -26, second)))
    tint(c, "#7a80c0", 0.42)
    glow(c, 540, 1300, 900, "#ffb870", 0.13)
    fog(c, t, 1720, "#8f96d0", 0.22)


def s_book(c, t, T):
    cam = (0, 0, 1.0 + 0.16 * ease(t / T))
    c.drawPaint(ink("#120a08"))
    with layer(c, cam, 1):
        c.drawRect(skia.Rect(-300, -200, 1400, 2300), ink(shader=linear((0, 0), (0, 2000), ["#3a2016", "#6a3f26"])))
        for x in range(-280, 1400, 230):
            c.drawLine(x, -200, x + 20, 2300, ink("#2a150d", stroke=6))
        with at(c, 540, 930, 1, turn=-3):
            c.drawRoundRect(skia.Rect(-478, -590, 478, 610), 22, 22, ink("#0a0504", 0.6, blur=22))
            cut(c, poly([(-468, -588), (468, -588), (468, 592), (-468, 592)]), "#5c2620")
            for k in (-1, 1):
                page_ = skia.Path()
                page_.moveTo(0, -535)
                page_.quadTo(k * 160, -590, k * 440, -555)
                page_.lineTo(k * 440, 555)
                page_.quadTo(k * 160, 520, 0, 572)
                page_.close()
                c.drawPath(page_, ink(shader=linear((0, 0), (k * 440, 0), ["#b99a68", "#ecd9aa"])))
                c.drawPath(page_, ink("#5a3a1e", 0.6, stroke=4))
            r = random.Random(5)
            for _ in range(26):
                c.drawCircle(r.uniform(-420, 420), r.uniform(-520, 520), r.uniform(8, 40), ink("#9a7440", 0.11, blur=5))
            # old writing, a line at a time (only strokes, no real words)
            done = clamp(t / (T * 0.72)) * 26
            qx, qy = 60, -480
            for n in range(26):
                col, row = (0, n) if n < 13 else (1, n - 13)
                x0, y = (-405 if col == 0 else 40), -478 + row * 56
                part = clamp(done - n)
                if part <= 0 or (col == 1 and row > 8):
                    continue
                q = random.Random(n)
                x, end = x0, x0 + 355 * part * (0.6 if row in (6, 12) else 1)
                if n == 0:
                    cut(c, poly([(x0, y - 34), (x0 + 74, y - 34), (x0 + 74, y + 74), (x0, y + 74)]), "#a8322e")
                    c.drawPath(smooth([(x0 + 18, y + 54), (x0 + 22, y - 12), (x0 + 58, y + 8), (x0 + 24, y + 26)], False), ink("#f0c25a", stroke=9))
                if row < 2 and col == 0:
                    x += 88
                while x < end:
                    w = q.uniform(16, 52)
                    pts = [(x + w * i / 6, y + q.uniform(-13, 9)) for i in range(7)]
                    c.drawPath(smooth(pts, False), ink("#8a2a1e" if q.random() < 0.08 else "#3a2214", 0.85, stroke=4.5))
                    x += w + 13
                qx, qy = min(x, end), y
            # the painting: the Piper and the children, and not one rat
            show = ramp(t, T * 0.5, T * 0.68)
            if show > 0:
                c.saveLayer(None, ink("#000000", show))
                box = skia.Rect(38, 60, 412, 492)
                c.drawRect(box, ink(shader=linear((0, 60), (0, 492), ["#3f6f86", "#d8b46a"])))
                c.save()
                c.clipRect(box)
                c.drawPath(smooth([(20, 430), (150, 350), (300, 330), (440, 250), (460, 520), (20, 520)]), ink("#5f7d4a"))
                piper(c, 330, 388, 0.42, t, phase=t * 3, pose="play")
                for i in range(6):
                    folk(c, 66 + i * 38, 470 - i * 14 - (i % 2) * 14, 0.5, t, 100 + i * 3, phase=t * 5 + i, dance=0.6)
                c.restore()
                c.drawRect(box, ink("#c8963a", stroke=12))
                c.drawRect(box, ink("#5a3a1e", stroke=3))
                c.restore()
            if done < 22:  # quill
                j = 5 * math.sin(t * 19)
                with at(c, qx + 6, qy + j, 1, turn=28):
                    c.drawPath(smooth([(0, 0), (9, -60), (40, -260), (16, -340), (-30, -250), (-9, -60)]), ink("#e9e0cc"))
                    c.drawPath(smooth([(0, 0), (4, -150), (12, -330)], False), ink("#8a7a62", stroke=5))
                    for m in range(9):
                        c.drawLine(4 + m, -90 - m * 26, 26 + m, -112 - m * 26, ink("#a89a80", 0.7, stroke=2.5))
        cut(c, smooth([(120, 1760), (130, 1650), (170, 1620), (230, 1620), (270, 1650), (280, 1760)]), "#2a2438")
        c.drawOval(skia.Rect(158, 1610, 242, 1634), ink("#0a0810"))
        candle(c, 900, 1720, t, 1.9, 700)
    tint(c, "#b08a78", 0.38)
    glow(c, 880, 1500, 1050, "#ff9f3d", 0.34)
    specks(c, t, a=0.4)


def s_again(c, t, T):
    dying = 1 - ramp(t, T * 0.72, T * 0.86)
    blink = dying * (0.55 + 0.45 * math.sin(t * 31)) if 0.05 < dying < 0.95 else dying
    alley(c, t, 1.05 + 0.3 * ease(t / T), blink)
    leaves(c, t, 8, 9, y0=1300)
    k = ramp(t, T * 0.5, T * 0.72)
    melody(c, 540, 1010, t, a=0.8 * k, reach=560, up=-460, n=3)
    melody(c, 540, 1010, t + 1, a=0.8 * k, reach=560, up=-460, n=3, way=-1)
    e = ramp(t, T * 0.84, T * 0.95)
    if e:  # far down the lane, two eyes
        for x in (524, 556):
            c.drawOval(skia.Rect(x - 8, 1000, x + 8, 1000 + 10 * e), ink("#ffcf5a", e))
            glow(c, x, 1005, 70, "#ffab2e", 0.9 * e)
    c.drawRect(skia.Rect(0, 0, W, H), ink("#04030c", 0.5 * (1 - dying)))


def s_end(c, t, T):
    c.drawPaint(ink("#020106"))
    k = ramp(t, 0.35, 0.9)
    off = 1 - ramp(t, T - 1.0, T - 0.8)
    c.saveLayer(None, ink("#000000", 0.92 * k * off))
    with at(c, 540, 900, 1.35 + 0.5 * ease(t / T) , turn=-4):
        piper_face(c, 0, 0, 1, t, smile=ramp(t, 0.9, 2.2), eyes=1, dim=1)
    c.restore()
    c.drawRect(skia.Rect(0, 0, W, H), ink(shader=radial(540, 960, 900, [("#020106", 0), ("#020106", 0.35), ("#020106", 1)])))


# shot, seconds
FILM = [(s_alley, 8.5), (s_town, 5.0), (s_kitchen, 7.0), (s_gate, 7.0), (s_deal, 8.5), (s_pipe, 5.0), (s_rats, 8.0), (s_river, 5.5), (s_cheat, 9.0), (s_smile, 6.0),
        (s_church, 8.0), (s_doors, 5.5), (s_hill, 8.0), (s_open, 4.5), (s_inside, 7.0), (s_two, 15.5), (s_book, 13.0), (s_again, 12.5), (s_end, 4.5)]
BLACK = {0: (0.7, 0), 9: (0, 0.35), 14: (0, 0.5), 15: (0.5, 0.4), 16: (0.5, 0.4), 17: (0.5, 0.0)}  # fades from and to black


def frame(c, i, t, n):
    shot, T = FILM[i]
    c.save()
    c.clear(0xFF000000)
    shot(c, t, T)
    c.restore()
    finish(c, n)
    a, b = BLACK.get(i, (0, 0))
    k = max(1 - t / a if a else 0, (t - (T - b)) / b if b else 0, 0)
    if k > 0:
        c.drawRect(skia.Rect(0, 0, W, H), ink("#000000", ease(k)))


def spans():
    out, n = [], 0
    for i, (_, T) in enumerate(FILM):
        k = round(T * FPS)
        out.append((i, n, k))
        n += k
    return out


def render(job):
    path, i, start, count, a, b = job
    surface = skia.Surface(W, H)
    c = surface.getCanvas()
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", "-threads", "1", "-pix_fmt", "yuv420p", path], stdin=subprocess.PIPE)
    for k in range(a, b):
        frame(c, i, k / FPS, start + k)
        p.stdin.write(surface.makeImageSnapshot().toarray(colorType=skia.kBGRA_8888_ColorType).tobytes())
    p.stdin.close()
    if p.wait():
        raise RuntimeError(f"ffmpeg failed on {path}")
    return path


def main():
    out = Path(sys.argv[1]).resolve()
    if "--stills" in sys.argv:
        at_ = [float(v) for v in sys.argv[sys.argv.index("--stills") + 1:]] or [0.3, 0.85]
        s = skia.Surface(W, H)
        big = skia.Surface(270 * len(FILM) // 2 + 270, 480 * len(at_) * 2)
        for i, n, k in spans():
            for j, u in enumerate(at_):
                frame(s.getCanvas(), i, FILM[i][1] * u, n)
                x, y = i % 10 * 270, (i // 10 * len(at_) + j) * 480
                big.getCanvas().drawImageRect(s.makeImageSnapshot(), skia.Rect(x, y, x + 270, y + 480), skia.SamplingOptions(skia.FilterMode.kLinear, skia.MipmapMode.kLinear))
        big.makeImageSnapshot().save(str(out), skia.kJPEG)
        return
    tmp = out.parent / (out.stem + "_parts")
    tmp.mkdir(parents=True, exist_ok=True)
    jobs = [(str(tmp / f"{i:02d}_{a:04d}.mp4"), i, n, k, a, min(k, a + 60)) for i, n, k in spans() for a in range(0, k, 60)]
    with multiprocessing.get_context("spawn").Pool(multiprocessing.cpu_count()) as pool:
        for done, _ in enumerate(pool.imap_unordered(render, jobs), 1):
            print(f"{done}/{len(jobs)}", flush=True)
    (tmp / "list.txt").write_text("".join(f"file '{j[0]}'\n" for j in jobs))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(tmp / "list.txt"), "-c", "copy", "-movflags", "+faststart", str(out)], check=True)


if __name__ == "__main__":
    main()
