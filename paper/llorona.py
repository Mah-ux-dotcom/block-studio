"""The Woman Who Cries by the River — La Llorona (100 Myths #94, Mexico).
Silent paper-puppet film — voiced separately. The dark turn is shown by suggestion, not depiction.

python llorona.py OUT.mp4            the whole film
python llorona.py OUT.jpg --stills   a contact sheet of every shot
"""
import math
from paper_film import cue, run
from paper_kit import *

NIGHT = ["#0c121c", "#16202e", "#283a50"]
DEEP = ["#080c14", "#10161f", "#1c2838"]
WARM = ["#3a2418", "#6a3a24", "#b06a3a"]
DRESS = "#ececee"
BLACKHAIR = "#161320"
GROUND = 1600


def river(c, y0, t, glow_moon=True):
    c.drawRect(skia.Rect.MakeXYWH(0, y0, W, H - y0), ink("#0c1420"))
    if glow_moon:
        for k in range(7):
            ry = y0 + 26 + k * 42; w = 70 - k * 6
            c.drawLine(W * 0.42 - w, ry, W * 0.42 + w, ry,
                       ink("#6a7c9e", a=0.32 - k * 0.035, stroke=5))
    for k in range(5):                                                  # ripples
        ry = y0 + 40 + k * 70 + 8 * math.sin(t * 1.5 + k)
        c.drawArc(skia.Rect.MakeXYWH(120 + k * 180, ry, 160, 30), 200, 140, False,
                  ink("#2a3a52", a=0.5, stroke=3))


def reeds(c, y, n=7, col="#14201c"):
    for k in range(n):
        x = 40 + k * (W / n) + 30 * math.sin(k * 2.1)
        h = 150 + 60 * math.sin(k * 1.7)
        rp = skia.Path(); rp.moveTo(x, y); rp.quadTo(x + 14, y - h * 0.6, x + 4, y - h)
        c.drawPath(rp, ink(col, stroke=6))
        c.drawOval(skia.Rect.MakeXYWH(x - 4, y - h - 22, 12, 30), ink("#2a1f14"))  # cattail


def llorona(c, x, y, s, t, wail=False, look=0.0, reach=False):
    sway = 8 * s * math.sin(t * 1.0)
    hy = y - 300 * s
    glow(c, x, hy + 40 * s, 200 * s, "#c6cdd8", 0.08)
    d = skia.Path(); d.moveTo(x - 42 * s, hy + 44 * s)                  # long white dress to the floor
    d.quadTo(x - 92 * s + sway, y - 110 * s, x - 76 * s, y + 20 * s)
    for k in range(4):
        hx1 = x - 76 * s + sway + k * 50 * s
        d.lineTo(hx1 + 16 * s, y - 6 * s); d.lineTo(hx1 + 38 * s, y + 20 * s)
    d.quadTo(x + 92 * s + sway, y - 110 * s, x + 42 * s, hy + 44 * s); d.close()
    c.drawPath(d, ink(DRESS, a=0.95))
    if reach:                                                          # arms reaching out
        for sx in (-1, 1):
            c.drawLine(x + sx * 40 * s, hy + 60 * s, x + sx * 92 * s, hy + 30 * s,
                       ink(DRESS, a=0.9, stroke=12 * s))
            c.drawCircle(x + sx * 92 * s, hy + 30 * s, 12 * s, ink("#d8d2cc"))
    for side in (-1, 1):                                               # long black hair
        hp = skia.Path(); hp.moveTo(x + side * 34 * s, hy - 26 * s)
        hp.quadTo(x + side * 96 * s + sway, hy + 150 * s, x + side * 58 * s + sway, y - 80 * s)
        hp.quadTo(x + side * 44 * s, y - 40 * s, x + side * 22 * s, y - 70 * s)
        hp.quadTo(x + side * 28 * s, hy + 70 * s, x + side * 34 * s, hy - 26 * s); hp.close()
        c.drawPath(hp, ink(BLACKHAIR, a=0.96))
    c.drawCircle(x, hy, 46 * s, ink("#dadade"))                        # pale face
    cut(c, smooth([(x - 46 * s, hy - 4 * s), (x - 30 * s, hy - 52 * s), (x + 30 * s, hy - 52 * s),
                   (x + 46 * s, hy - 4 * s), (x + 30 * s, hy + 8 * s), (x - 30 * s, hy + 8 * s)]),
        BLACKHAIR)                                                     # hair over brow
    for sx in (-1, 1):                                                 # dark hollow weeping eyes
        ex = x + sx * 17 * s + look * 10 * s
        c.drawOval(skia.Rect.MakeXYWH(ex - 10 * s, hy - 10 * s, 20 * s, 28 * s), ink("#100c16"))
        c.drawLine(ex, hy + 16 * s, ex - 2 * s, hy + 74 * s, ink("#9ad0f0", a=0.5, stroke=3))
    if wail:
        c.drawOval(skia.Rect.MakeXYWH(x - 16 * s, hy + 18 * s, 32 * s, 48 * s), ink("#2a1018"))
    else:
        c.drawArc(skia.Rect.MakeXYWH(x - 20 * s, hy + 36 * s, 40 * s, 30 * s), 200, 140,
                  False, ink("#3a1820", stroke=4))


def maria(c, x, y, s, t, mood="warm", look=(0, 0), **kw):
    folk(c, x, y, s, t, 22, age="adult", girl=1, skin="#c68a56", hair="#1c1410", hat="",
         cloth="#d86a7a", dress="robe", mood=mood, look=look, **kw)
    # long hair past the shoulders
    for side in (-1, 1):
        hp = skia.Path(); hp.moveTo(x + side * 30 * s, y - 360 * s)
        hp.quadTo(x + side * 56 * s, y - 250 * s, x + side * 40 * s, y - 210 * s)
        hp.quadTo(x + side * 24 * s, y - 300 * s, x + side * 30 * s, y - 360 * s); hp.close()
        c.drawPath(hp, ink("#1c1410"))


def s_river(c, t, T):
    """if you hear a woman crying by the river at night... go home"""
    sky(c, NIGHT, 1180)
    moon(c, 760, 230, 58); glow(c, 760, 230, 210, "#aeb8c8", 0.16)
    hills(c, 1200, 70, "#0a1016", 6, 90)
    river(c, 1320, t)
    reeds(c, 1320, 7)
    llorona(c, 430, 1320, 1.4, t, look=0.2)                            # distant weeping figure
    fog(c, t, 1360, "#10161f", 0.4, 5, 7, tall=1)
    vignette(c, 0.55)


def s_llorona(c, t, T):
    """they call her La Llorona. the crying woman. every child knows her"""
    sky(c, DEEP, 1260)
    river(c, 1300, t)
    reeds(c, 1300, 6)
    llorona(c, 540, GROUND, 1.9, t, look=0.0)
    vignette(c, 0.55)


def s_maria(c, t, T):
    """her name was Maria — the most beautiful girl. she married a rich man. two children"""
    sky(c, WARM, 1260)
    # an adobe village, warm evening
    for hx, w in ((200, 240), (900, 260)):
        c.drawRect(skia.Rect.MakeXYWH(hx - w / 2, 1000, w, 260), ink("#b07a4a"))
        rp = skia.Path(); rp.moveTo(hx - w / 2 - 14, 1000); rp.lineTo(hx, 930)
        rp.lineTo(hx + w / 2 + 14, 1000); rp.close(); c.drawPath(rp, ink("#7a4a2a"))
    glow(c, 540, 700, 300, "#e8a85a", 0.14)
    maria(c, 430, GROUND, 1.5, t, mood="smile", look=(0.3, 0))
    folk(c, 680, GROUND, 1.55, t, 40, age="adult", skin="#a06a40", hair="#20180f",
         hat="", cloth="#3a2a5a", beard=1, mood="smile", look=(-0.3, 0))      # rich husband
    for i, cx in enumerate((520, 600)):
        folk(c, cx, GROUND, 0.9, t, 70 + i, age="child", skin="#c68a56", hair="#1c1410",
             hat="", cloth="#d89a5a", mood="smile", look=(0, 0.2))
    vignette(c, 0.5)


def s_betray(c, t, T):
    """then one day he came back with another woman. he didn't even look at her"""
    sky(c, DEEP, 1260)
    glow(c, 760, 760, 240, "#c89a6a", 0.08)
    # the husband with another woman, turned away; the children between
    folk(c, 760, GROUND, 1.5, t, 40, age="adult", skin="#a06a40", hair="#20180f",
         hat="", cloth="#3a2a5a", beard=1, mood="flat", look=(0.4, 0))
    folk(c, 900, GROUND, 1.5, t, 33, age="adult", girl=1, skin="#caa070", hair="#2a1c12",
         hat="", cloth="#8a5a7a", dress="robe", mood="flat", look=(-0.4, 0))
    for i, cx in enumerate((640, 560)):
        folk(c, cx, GROUND, 0.85, t, 70 + i, age="child", skin="#c68a56", hair="#1c1410",
             hat="", cloth="#c89a5a", mood="flat", look=(0.4, 0))
    # Maria apart, to the side, unseen and breaking
    maria(c, 230, GROUND, 1.45, t, mood="sad", look=(0.6, 0))
    tint(c, "#0c1016", 0.2)
    vignette(c, 0.58)


def s_broke(c, t, T):
    """something in her broke. she did something terrible, at the river"""
    sky(c, DEEP, 1240)
    river(c, 1180, t, glow_moon=False)
    reeds(c, 1180, 6, "#0c1410")
    # Maria's dark anguished silhouette at the water's edge, head bowed
    folk(c, 560, 1180, 1.7, t, 22, age="adult", girl=1, skin="#1a1620", hair="#100c16",
         hat="", cloth="#14101a", dress="robe", mood="flat", look=(0, 0.4),
         left=(-30, -90), right=(40, -90), flat="#14101a")
    # two small fading lights sinking into the river (the children, by suggestion)
    for i, cx in enumerate((470, 650)):
        fade = max(0.0, 0.5 - t * 0.12 - i * 0.05)
        glow(c, cx, 1320 + i * 30, 50, "#e8d2a0", 0.3 * (0.4 + fade))
        c.drawCircle(cx, 1320 + i * 30, 9, ink("#e8d2a0", a=0.3 + fade))
    tint(c, "#070a10", 0.3)
    vignette(c, 0.6)


def s_ran(c, t, T):
    """one second later, she understood. she ran along the water, screaming"""
    sky(c, DEEP, 1220)
    moon(c, 300, 230, 52); glow(c, 300, 230, 180, "#aeb8c8", 0.12)
    river(c, 1260, t)
    reeds(c, 1260, 6)
    run_t = (t * 0.5) % 1
    llorona(c, 380 + 360 * run_t, GROUND, 1.7, t, wail=True, look=0.5, reach=True)
    for k in range(4):                                                 # motion streaks behind
        c.drawLine(300 + 360 * run_t - k * 40, GROUND - 200, 340 + 360 * run_t - k * 40,
                   GROUND - 200, ink("#c6cdd8", a=0.3 - k * 0.06, stroke=4))
    vignette(c, 0.58)


def s_hijos(c, t, T):
    """Ay, mis hijos! Oh, my children!"""
    sky(c, DEEP, 1220)
    river(c, 1200, t)
    reeds(c, 1200, 5)
    # reaching down into the water, wailing
    llorona(c, 540, 1200, 2.0, t, wail=True, look=0.0, reach=True)
    glow(c, 540, 900, 180, "#c6cdd8", 0.1)
    vignette(c, 0.6)


def s_searching(c, t, T):
    """she's still looking for them, in her long white dress. in the dark, she can't see well"""
    sky(c, DEEP, 1240)
    moon(c, 780, 240, 56); glow(c, 780, 240, 200, "#aeb8c8", 0.14)
    river(c, 1280, t)
    reeds(c, 1280, 6)
    fog(c, t, 1300, "#10161f", 0.45, 6, 7, tall=1)
    llorona(c, 430 + 40 * math.sin(t * 0.6), GROUND, 1.7, t, look=0.4)
    vignette(c, 0.58)


def s_close(c, t, T):
    """any child will do. and when she sounds far away... she's close"""
    sky(c, DEEP, 1240)
    river(c, 1280, t)
    reeds(c, 1280, 6)
    # a small child alone in the dark, foreground
    folk(c, 300, GROUND, 1.0, t, 71, age="child", skin="#2a241c", hair="#161009",
         hat="", cloth="#22201a", mood="flat", look=(0.6, 0), flat="#22201a")
    # La Llorona right behind, reaching, wailing
    llorona(c, 720, GROUND, 1.9, t, wail=True, look=-0.5, reach=True)
    fog(c, t, 1320, "#10161f", 0.4, 5, 7, tall=1)
    vignette(c, 0.64)


FILM = [(s_river, 5.1), (s_llorona, 8.9), (s_maria, 11.1), (s_betray, 7.8), (s_broke, 5.5),
        (s_ran, 7.1), (s_hijos, 4.3), (s_searching, 8.2), (s_close, 6.4)]
BLACK = {0: (0.9, 0), 4: (0.6, 0.6), 8: (0, 1.1)}

if __name__ == "__main__":
    run(FILM, BLACK, __file__)
