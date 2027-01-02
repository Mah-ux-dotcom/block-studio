"""The Scream Before — the Banshee (100 Myths #78, Ireland).
Silent paper-puppet film — voiced separately.

python banshee.py OUT.mp4            the whole film
python banshee.py OUT.jpg --stills   a contact sheet of every shot
"""
import math
from paper_film import cue, run
from paper_kit import *

NIGHT = ["#0c1416", "#142426", "#244042"]
DEEP = ["#080f10", "#101a1a", "#1c2c2c"]
HAIR = "#b4bac2"
GOWN = "#d2d8e0"
GROUND = 1600


def cottage(c, x, base, w, h, lit=True, t=0.0):
    c.drawRect(skia.Rect.MakeXYWH(x - w / 2, base - h, w, h), ink("#d6cebe"))
    rp = skia.Path(); rp.moveTo(x - w / 2 - 22, base - h); rp.lineTo(x, base - h - 78)
    rp.lineTo(x + w / 2 + 22, base - h); rp.close()
    c.drawPath(rp, ink("#6a5636"))                                      # thatch
    c.drawPath(rp, ink("#54442a", stroke=3))
    c.drawRect(skia.Rect.MakeXYWH(x - 26, base - 90, 52, 90), ink("#3a2a1a"))  # door
    if lit:
        c.drawRect(skia.Rect.MakeXYWH(x + w / 4 - 20, base - h + 40, 40, 40), ink("#ecc255", a=0.92))
        glow(c, x + w / 4, base - h + 60, 70, "#ecc255", 0.28)
    c.drawRect(skia.Rect.MakeXYWH(x - w / 4 - 20, base - h + 40, 40, 40), ink("#20262a"))  # dark window


def mound(c, x, base, w, h):
    mp = skia.Path(); mp.moveTo(x - w / 2, base); mp.quadTo(x, base - h, x + w / 2, base); mp.close()
    c.drawPath(mp, ink("#20301e"))
    c.drawPath(mp, ink("#182618", stroke=3))
    c.drawOval(skia.Rect.MakeXYWH(x - 26, base - 46, 52, 56), ink("#0a0e08"))   # dark entrance


def owl(c, x, y, s, t):
    bob = 4 * math.sin(t * 2)
    c.drawOval(skia.Rect.MakeXYWH(x - 36 * s, y - 50 * s + bob, 72 * s, 96 * s), ink("#e6ddcb"))
    for sx in (-1, 1):                                                  # wings
        c.drawOval(skia.Rect.MakeXYWH(x + sx * 30 * s - 12 * s, y - 30 * s + bob, 24 * s, 64 * s),
                   ink("#ccbfa6"))
    hp = skia.Path(); hp.moveTo(x - 30 * s, y - 58 * s + bob)           # heart-shaped face
    hp.quadTo(x - 34 * s, y - 20 * s + bob, x, y - 8 * s + bob)
    hp.quadTo(x + 34 * s, y - 20 * s + bob, x + 30 * s, y - 58 * s + bob)
    hp.quadTo(x, y - 74 * s + bob, x - 30 * s, y - 58 * s + bob); hp.close()
    c.drawPath(hp, ink("#f4efe2"))
    for sx in (-1, 1):
        c.drawCircle(x + sx * 15 * s, y - 42 * s + bob, 13 * s, ink("#1c1712"))
        c.drawCircle(x + sx * 15 * s + 3 * s, y - 45 * s + bob, 4 * s, ink("#e0e0e0"))
    bk = skia.Path(); bk.moveTo(x, y - 34 * s + bob); bk.lineTo(x - 5 * s, y - 22 * s + bob)
    bk.lineTo(x + 5 * s, y - 22 * s + bob); bk.close()
    c.drawPath(bk, ink("#c8a060"))


def banshee(c, x, y, s, t, scream=False, tears=True, look=0.0):
    sway = 9 * s * math.sin(t * 1.1)
    hy = y - 300 * s
    glow(c, x, hy + 40 * s, 200 * s, "#aeb8c4", 0.1)                    # pale aura
    # flowing gown down to a wispy hem
    gown = skia.Path(); gown.moveTo(x - 50 * s, hy + 44 * s)
    gown.quadTo(x - 96 * s + sway, y - 120 * s, x - 70 * s + sway, y + 30 * s)
    for k in range(5):                                                  # ragged wisps
        hx1 = x - 70 * s + sway + k * 36 * s
        gown.lineTo(hx1 + 10 * s, y - 20 * s - 14 * s * (k % 2))
        gown.lineTo(hx1 + 26 * s, y + 30 * s)
    gown.quadTo(x + 96 * s + sway, y - 120 * s, x + 50 * s, hy + 44 * s)
    gown.close()
    c.drawPath(gown, ink(GOWN, a=0.92))
    for side in (-1, 1):                                               # long grey hair streaming down
        hp = skia.Path(); hp.moveTo(x + side * 34 * s, hy - 26 * s)
        hp.quadTo(x + side * 104 * s + sway, hy + 160 * s, x + side * 64 * s + sway, y - 30 * s)
        hp.quadTo(x + side * 48 * s, y + 10 * s, x + side * 20 * s, y - 20 * s)
        hp.quadTo(x + side * 26 * s, hy + 80 * s, x + side * 34 * s, hy - 26 * s); hp.close()
        c.drawPath(hp, ink(HAIR, a=0.95))
    c.drawCircle(x, hy, 46 * s, ink("#e6e8ec"))                        # face
    cut(c, smooth([(x - 46 * s, hy - 6 * s), (x - 30 * s, hy - 52 * s), (x + 30 * s, hy - 52 * s),
                   (x + 46 * s, hy - 6 * s), (x + 30 * s, hy + 6 * s), (x - 30 * s, hy + 6 * s)]),
        HAIR)                                                          # hair over the brow
    for sx in (-1, 1):                                                 # red weeping eyes
        ex = x + sx * 17 * s + look * 10 * s
        glow(c, ex, hy + 2 * s, 20 * s, "#ff4a4a", 0.4)
        c.drawCircle(ex, hy + 2 * s, 11 * s, ink("#2a0a0a"))
        c.drawCircle(ex, hy + 2 * s, 6 * s, ink("#ff5a5a"))
        if tears:
            c.drawLine(ex, hy + 12 * s, ex - 2 * s, hy + 70 * s, ink("#9ad0f0", a=0.55, stroke=3))
    if scream:
        c.drawOval(skia.Rect.MakeXYWH(x - 18 * s, hy + 18 * s, 36 * s, 52 * s), ink("#2a1212"))
    else:
        c.drawArc(skia.Rect.MakeXYWH(x - 20 * s, hy + 34 * s, 40 * s, 30 * s), 200, 140,
                  False, ink("#3a1a1a", stroke=4))


def screams(c, x, y, t, n=4):
    for k in range(n):
        r = 60 + k * 70 + (t * 120) % 70
        c.drawArc(skia.Rect.MakeXYWH(x - r, y - r, 2 * r, 2 * r), 300, 120, False,
                  ink("#c8d4e0", a=0.4 * (1 - k / n), stroke=4))


def ancestors(c, base, t, n=5):
    for i in range(n):
        gx = 260 + i * 130; s = 0.9 - i * 0.12
        a = 1.0 - i * 0.16
        folk(c, gx, base - i * 10, s, t, 50 + i, age="adult", skin="#c8a078", hair="#8a8480",
             hat="", cloth="#4a5a50", beard=i % 2, mood="flat", look=(0, 0), flat="#3a4a44")


def s_warning(c, t, T):
    """in Ireland, some families get a warning — it sounds like a woman screaming"""
    sky(c, NIGHT, 1300)
    moon(c, 300, 250, 56); glow(c, 300, 250, 200, "#aeb8c4", 0.16)
    hills(c, 1320, 90, "#0e1a18", 6, 110)
    cottage(c, 620, 1560, 300, 240, lit=True, t=t)
    screams(c, 520, 1420, t)
    fog(c, t, 1480, "#14201e", 0.4, 5, 7, tall=1)
    vignette(c, 0.55)


def s_banshee(c, t, T):
    """she's called the Banshee — the woman of the fairy mound"""
    sky(c, NIGHT, 1300)
    moon(c, 780, 240, 64); glow(c, 780, 240, 220, "#aeb8c4", 0.18)
    hills(c, 1320, 80, "#0e1a18", 7, 100)
    mound(c, 300, GROUND + 30, 320, 200)
    banshee(c, 640, GROUND, 1.7, t, look=-0.3)
    fog(c, t, 1440, "#14201e", 0.35, 5, 6, tall=1)
    vignette(c, 0.55)


def s_window(c, t, T):
    """she stands outside the window, with long grey hair, and red eyes from crying"""
    sky(c, DEEP, 1300)
    # the cottage wall and a lit window she stands beside
    c.drawRect(skia.Rect.MakeXYWH(0, 300, 380, H - 300), ink("#cfc7b6"))
    c.drawRect(skia.Rect.MakeXYWH(120, 900, 200, 260), ink("#ecc255", a=0.85))
    c.drawLine(220, 900, 220, 1160, ink("#8a6a3a", stroke=6))
    c.drawLine(120, 1030, 320, 1030, ink("#8a6a3a", stroke=6))
    glow(c, 220, 1030, 160, "#ecc255", 0.18)
    banshee(c, 700, GROUND, 1.9, t, look=-0.5)
    vignette(c, 0.55)


def s_noharm(c, t, T):
    """she doesn't hurt anyone. she doesn't want anything"""
    sky(c, DEEP, 1300)
    moon(c, 540, 280, 70); glow(c, 540, 280, 240, "#aeb8c4", 0.16)
    hills(c, 1340, 70, "#0d1716", 5, 100)
    banshee(c, 540, GROUND, 1.8, t)                                    # empty open hands, still
    vignette(c, 0.55)


def s_sad(c, t, T):
    """she's just sad — because somebody in that house is going to die"""
    sky(c, DEEP, 1300)
    cottage(c, 760, 1560, 300, 240, lit=True, t=t)
    # a small figure in the lit window
    folk(c, 836, 1430, 0.5, t, 9, age="adult", skin="#caa078", hair="#3a2a1a", hat="",
         cloth="#5a4a38", mood="flat", look=(-0.4, 0))
    banshee(c, 340, GROUND, 1.8, t, scream=False, look=0.4)
    vignette(c, 0.58)


def s_families(c, t, T):
    """they say she follows the old Irish families — the ones with an O, or a Mac"""
    sky(c, DEEP, 1300)
    hills(c, 1360, 60, "#0d1716", 5, 100)
    # a line of the family's generations
    ancestors(c, GROUND, t, 5)
    banshee(c, 860, GROUND - 20, 1.3, t, look=-0.4)
    tint(c, "#0c1514", 0.25)
    vignette(c, 0.55)


def s_centuries(c, t, T):
    """she's been crying for the same family for hundreds of years"""
    sky(c, DEEP, 1300)
    moon(c, 540, 280, 60); glow(c, 540, 280, 220, "#aeb8c4", 0.14)
    # ancestors receding into the past, fading
    for i in range(6):
        gx = 540 + (i - 2.5) * 150; s = 0.8 - i * 0.07; a = 0.8 - i * 0.12
        folk(c, gx, 1500 - i * 12, s, t, 60 + i, age="adult", skin="#b89474",
             hair="#8a8480", hat="", cloth="#44524c", beard=i % 2, mood="flat",
             look=(0, 0), flat=mix("#44524c", "#101a18", i * 0.14))
    banshee(c, 540, GROUND + 40, 1.7, t, tears=True)
    vignette(c, 0.58)


def s_owl(c, t, T):
    """some people think it's only a barn owl"""
    sky(c, NIGHT, 1300)
    moon(c, 760, 240, 70); glow(c, 760, 240, 240, "#cfd8e0", 0.2)
    for i in range(4):
        pine(c, (i * 260 + 80) % W, 1200 + (i % 2) * 30, 1.4, "#0c1614", 0.0)
    # a bare branch with a barn owl
    c.drawLine(120, 900, 700, 960, ink("#1a1510", stroke=16))
    owl(c, 440, 900, 1.5, t)
    cobbles(c, 1300, H, "#0c1212")
    vignette(c, 0.55)


def s_count(c, t, T):
    """so if you hear it tonight... count who's home"""
    sky(c, DEEP, 1300)
    moon(c, 300, 250, 56); glow(c, 300, 250, 190, "#aeb8c4", 0.14)
    hills(c, 1330, 80, "#0d1716", 6, 100)
    cottage(c, 640, 1560, 320, 250, lit=True, t=t)
    # silhouettes in the windows
    folk(c, 700, 1432, 0.42, t, 9, age="adult", skin="#3a3228", hair="#2a241c", hat="",
         cloth="#2a2620", mood="flat", look=(0, 0), flat="#2a2620")
    banshee(c, 300, GROUND, 1.6, t, scream=True, look=0.5)
    screams(c, 360, 1260, t, 3)
    fog(c, t, 1480, "#14201e", 0.4, 5, 7, tall=1)
    vignette(c, 0.6)


FILM = [(s_warning, 6.3), (s_banshee, 4.8), (s_window, 6.8), (s_noharm, 3.9), (s_sad, 6.3),
        (s_families, 8.3), (s_centuries, 9.9), (s_owl, 3.5), (s_count, 4.1)]
BLACK = {0: (0.9, 0), 8: (0, 1.0)}

if __name__ == "__main__":
    run(FILM, BLACK, __file__)
