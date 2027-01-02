"""Why the Bed Stands on Bricks — the Tokoloshe (100 Myths #42, South Africa).
Silent paper-puppet film — voiced separately.

python tokoloshe.py OUT.mp4            the whole film
python tokoloshe.py OUT.jpg --stills   a contact sheet of every shot
"""
import math
from paper_film import cue, run
from paper_kit import *

ROOM = ["#141019", "#201826", "#32283c"]
DEEP = ["#0c0910", "#120f18", "#1d1826"]
FUR = "#463524"
GROUND = 1600


def bricks(c, x, top, base, col="#9a5a42"):
    b = base
    while b > top + 6:
        c.drawRect(skia.Rect.MakeXYWH(x - 26, b - 30, 52, 28), ink(col))
        c.drawRect(skia.Rect.MakeXYWH(x - 26, b - 30, 52, 28), ink(dark(col, 0.2), stroke=2))
        b -= 32


def bed(c, x, base, s, lift=0, blanket="#b2485a"):
    legtop = base - 170 * s - lift
    for lx in (-150, 150):                                              # legs on brick stacks
        if lift > 0:
            bricks(c, x + lx * s, legtop + 120 * s, base)
        c.drawRect(skia.Rect.MakeXYWH(x + lx * s - 10 * s, legtop + 40 * s, 20 * s,
                                      (base - (legtop + 40 * s)) if lift == 0 else 80 * s), ink("#4a3626"))
    c.drawRect(skia.Rect.MakeXYWH(x - 170 * s, legtop, 340 * s, 52 * s), ink("#5a4330"))  # frame
    c.drawRect(skia.Rect.MakeXYWH(x - 170 * s, legtop - 34 * s, 340 * s, 40 * s), ink(blanket))  # blanket
    c.drawRect(skia.Rect.MakeXYWH(x - 166 * s, legtop - 58 * s, 90 * s, 34 * s), ink("#e6ddcb"))  # pillow
    return legtop


def tokoloshe(c, x, y, s, t, faint=0.0, arms_up=False, eyes=True):
    a = 1.0 - faint * 0.72
    col = FUR
    jit = 1.5 * math.sin(t * 8)
    c.drawCircle(x, y - 42 * s, 44 * s, ink(col, a=a))                  # body
    for k in range(18):                                                # fuzzy hair
        ang = k * 6.2832 / 18
        c.drawLine(x + math.cos(ang) * 42 * s, y - 42 * s + math.sin(ang) * 42 * s,
                   x + math.cos(ang) * 54 * s, y - 42 * s + math.sin(ang) * 54 * s,
                   ink(col, a=a, stroke=4 * s))
    c.drawCircle(x + jit, y - 92 * s, 31 * s, ink(col, a=a))            # head
    for sx in (-1, 1):                                                 # ears
        ep = skia.Path(); ep.moveTo(x + sx * 24 * s, y - 108 * s); ep.lineTo(x + sx * 42 * s, y - 136 * s)
        ep.lineTo(x + sx * 30 * s, y - 100 * s); ep.close(); c.drawPath(ep, ink(col, a=a))
    if eyes:
        for sx in (-1, 1):
            glow(c, x + sx * 13 * s + jit, y - 94 * s, 16 * s, "#ffd24a", 0.55 * a)
            c.drawCircle(x + sx * 13 * s + jit, y - 94 * s, 11 * s, ink("#1a1208", a=a))
            c.drawCircle(x + sx * 13 * s + jit, y - 94 * s, 6 * s, ink("#ffe06a", a=a))
    c.drawArc(skia.Rect.MakeXYWH(x - 14 * s + jit, y - 82 * s, 28 * s, 18 * s), 0, 180, False,
              ink("#1a1208", a=a, stroke=3))                            # grin
    for sx in (-1, 1):
        hy2 = y - 150 * s if arms_up else y - 26 * s
        c.drawLine(x + sx * 40 * s, y - 52 * s, x + sx * 60 * s, hy2, ink(col, a=a, stroke=9 * s))
        c.drawCircle(x + sx * 60 * s, hy2, 8 * s, ink(col, a=a))
    for sx in (-1, 1):
        c.drawLine(x + sx * 16 * s, y - 4 * s, x + sx * 16 * s, y + 22 * s, ink(col, a=a, stroke=10 * s))


def window(c, x, y, w, h):
    c.drawRect(skia.Rect.MakeXYWH(x - w / 2, y - h / 2, w, h), ink("#2a3450", a=0.9))
    c.drawLine(x, y - h / 2, x, y + h / 2, ink("#14101a", stroke=5))
    c.drawLine(x - w / 2, y, x + w / 2, y, ink("#14101a", stroke=5))
    glow(c, x, y, w, "#4a5a80", 0.2)


def sleeper(c, x, base, s, awake=True):
    """a person lying under a blanket, head on the pillow"""
    c.drawRoundRect(skia.Rect.MakeXYWH(x - 30 * s, base - 150 * s, 300 * s, 70 * s), 30 * s, 30 * s,
                    ink("#b2485a"))                                     # blanket mound (body)
    c.drawCircle(x - 30 * s, base - 150 * s, 40 * s, ink("#caa078"))    # head on pillow
    cut(c, smooth([(x - 66 * s, base - 160 * s), (x - 30 * s, base - 196 * s), (x + 6 * s, base - 160 * s),
                   (x + 2 * s, base - 140 * s), (x - 62 * s, base - 140 * s)]), "#2a1c12")  # hair
    for sx in (-1, 1):
        ex = x - 30 * s + sx * 14 * s
        if awake:
            c.drawCircle(ex, base - 152 * s, 9 * s, ink("#f4efe6"))
            c.drawCircle(ex + 2 * s, base - 152 * s, 5 * s, ink("#1a1208"))
        else:
            c.drawLine(ex - 8 * s, base - 152 * s, ex + 8 * s, base - 152 * s, ink("#3a2a1e", stroke=3))


def s_bed(c, t, T):
    """in some houses, the bed stands on bricks. do you know why?"""
    sky(c, ROOM, 1250)
    window(c, 840, 560, 220, 300)
    c.drawRect(skia.Rect.MakeXYWH(0, 1250, W, H - 1250), ink("#100c16"))
    bed(c, 520, GROUND, 1.5, lift=120)
    for sx in (-1, 1):                                                  # small eyes in the dark beneath
        glow(c, 520 + sx * 14, 1560, 12, "#ffd24a", 0.4)
        c.drawCircle(520 + sx * 14, 1560, 6, ink("#ffe06a"))
    vignette(c, 0.55)


def s_short(c, t, T):
    """because he's short"""
    sky(c, DEEP, 1250)
    c.drawRect(skia.Rect.MakeXYWH(0, 1250, W, H - 1250), ink("#100c16"))
    # a single bed leg on a tall brick stack
    bricks(c, 640, 1200, GROUND)
    c.drawRect(skia.Rect.MakeXYWH(630, 1100, 20, 110), ink("#4a3626"))
    c.drawRect(skia.Rect.MakeXYWH(460, 1060, 360, 44), ink("#5a4330"))  # bed edge above
    # Tokoloshe looking up, arms raised, unable to reach
    tokoloshe(c, 420, GROUND, 1.5, t, arms_up=True)
    vignette(c, 0.55)


def s_reveal(c, t, T):
    """the Tokoloshe — a small, hairy thing. as tall as your knee"""
    sky(c, DEEP, 1250)
    c.drawRect(skia.Rect.MakeXYWH(0, 1250, W, H - 1250), ink("#100c16"))
    glow(c, 560, 1450, 200, "#ffd24a", 0.1)
    # a person's lower legs for scale
    for lx in (740, 820):
        c.drawRect(skia.Rect.MakeXYWH(lx - 18, 1120, 36, 480), ink("#3a4a42"))
        c.drawOval(skia.Rect.MakeXYWH(lx - 24, 1580, 54, 26), ink("#2a1c14"))
    tokoloshe(c, 460, GROUND, 2.0, t)                                   # knee-high
    vignette(c, 0.55)


def s_jealous(c, t, T):
    """a jealous person can send him — he can drink water and become invisible"""
    sky(c, DEEP, 1250)
    c.drawRect(skia.Rect.MakeXYWH(0, 1250, W, H - 1250), ink("#100c16"))
    # the jealous sender
    folk(c, 260, GROUND, 1.5, t, 15, age="adult", skin="#8a5a38", hair="#1a1410", hat="",
         cloth="#3a4a42", mood="flat", brow=1, look=(0.6, 0), left=(-40, 10), right=(66, -30))
    c.drawLine(326, GROUND - 240, 470, GROUND - 230, ink("#8a5a38", stroke=9))   # pointing
    # a bowl of water, the Tokoloshe drinking and fading
    c.drawOval(skia.Rect.MakeXYWH(600, GROUND - 16, 90, 30), ink("#2a3450"))
    tokoloshe(c, 700, GROUND, 1.6, t, faint=0.5)                        # half-invisible
    for k in range(4):
        c.drawCircle(760 + k * 20, GROUND - 120, 5 - k, ink("#8aa0c0", a=0.4))
    vignette(c, 0.55)


def s_night(c, t, T):
    """at night he comes in. he moves your things. he scares the children"""
    sky(c, DEEP, 1250)
    window(c, 180, 560, 200, 280)
    c.drawRect(skia.Rect.MakeXYWH(0, 1250, W, H - 1250), ink("#100c16"))
    # a knocked-over stool
    c.drawRect(skia.Rect.MakeXYWH(300, GROUND - 20, 80, 20), ink("#4a3626"))
    c.drawLine(310, GROUND, 300, GROUND - 60, ink("#4a3626", stroke=8))
    c.drawLine(370, GROUND, 380, GROUND - 60, ink("#4a3626", stroke=8))
    # children cowering under a blanket
    c.drawRoundRect(skia.Rect.MakeXYWH(700, GROUND - 120, 300, 130), 40, 40, ink("#6a4a5a"))
    for kx in (760, 840):
        c.drawCircle(kx, GROUND - 120, 34, ink("#caa078"))
        for sx in (-1, 1):
            c.drawCircle(kx + sx * 12, GROUND - 124, 7, ink("#f4efe6"))
            c.drawCircle(kx + sx * 12, GROUND - 124, 4, ink("#1a1208"))
    tokoloshe(c, 460, GROUND, 1.7, t, arms_up=True)
    vignette(c, 0.58)


def s_chest(c, t, T):
    """sometimes you wake up, and you can't move, and something is sitting on your chest"""
    sky(c, DEEP, 1250)
    window(c, 880, 520, 200, 280)
    c.drawRect(skia.Rect.MakeXYWH(0, 1250, W, H - 1250), ink("#0e0a14"))
    legtop = bed(c, 560, GROUND, 1.5, lift=0)
    sleeper(c, 430, legtop + 34, 1.5, awake=True)
    # the Tokoloshe squatting on the sleeper's chest
    tokoloshe(c, 600, legtop - 4, 1.35, t)
    glow(c, 600, legtop - 90, 120, "#ffd24a", 0.12)
    vignette(c, 0.6)


def s_lift(c, t, T):
    """so people lift their beds. high enough that he can't reach"""
    sky(c, ROOM, 1250)
    window(c, 860, 520, 200, 280)
    c.drawRect(skia.Rect.MakeXYWH(0, 1250, W, H - 1250), ink("#100c16"))
    bed(c, 560, GROUND, 1.5, lift=220)
    tokoloshe(c, 560, GROUND, 1.4, t, arms_up=True)                     # reaching up in vain
    vignette(c, 0.55)


def s_hate(c, t, T):
    """some say he only comes when somebody hates you"""
    sky(c, DEEP, 1250)
    c.drawRect(skia.Rect.MakeXYWH(0, 1250, W, H - 1250), ink("#0e0a14"))
    # a resentful shadow figure, the creature emerging from it
    folk(c, 760, GROUND, 1.9, t, 15, age="adult", skin="#2a2228", hair="#14101a", hat="",
         cloth="#181420", mood="flat", brow=1, look=(-0.6, 0), flat="#181420")
    glow(c, 760, GROUND - 360, 160, "#aa2a3a", 0.16)
    tokoloshe(c, 420, GROUND, 1.7, t)
    vignette(c, 0.58)


def s_who(c, t, T):
    """so tonight, listen carefully. and ask yourself — who did you make angry?"""
    sky(c, DEEP, 1250)
    c.drawRect(skia.Rect.MakeXYWH(0, 1250, W, H - 1250), ink("#0c0812"))
    # under the bed, two glowing eyes and a grin, peering out
    legtop = bed(c, 540, GROUND, 1.5, lift=120)
    tokoloshe(c, 540, GROUND + 8, 1.0, t)
    glow(c, 540, GROUND - 90, 150, "#ffd24a", 0.14)
    vignette(c, 0.62)


FILM = [(s_bed, 6.5), (s_short, 2.7), (s_reveal, 7.3), (s_jealous, 7.4), (s_night, 5.3),
        (s_chest, 7.4), (s_lift, 6.3), (s_hate, 4.8), (s_who, 9.7)]
BLACK = {0: (0.9, 0), 8: (0, 1.0)}

if __name__ == "__main__":
    run(FILM, BLACK, __file__)
