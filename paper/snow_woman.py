"""The Snow Woman's Secret — Yuki-onna (100 Myths #53, Japan).
Silent paper-puppet film — voiced separately. After Lafcadio Hearn's Kwaidan.

python snow_woman.py OUT.mp4            the whole film
python snow_woman.py OUT.jpg --stills   a contact sheet of every shot
"""
import math
from paper_film import cue, run
from paper_kit import *

COLD = ["#10161f", "#1c2838", "#3a5066"]
STORM = ["#1a2230", "#2c3a4c", "#5a6e82"]
WARM = ["#241a14", "#3a2a1e", "#5a4230"]
NIGHTROOM = ["#141620", "#20232f", "#32384a"]
SNOW = "#e6eef6"
GROUND = 1600


def snow(c, t, n=70, seed=5, speed=70):
    for i in range(n):
        bx = (i * 101 + seed * 37) % W
        by = ((i * 57 + seed * 23) + t * speed) % (H + 40)
        c.drawCircle(bx + 14 * math.sin(t * 0.7 + i), by, 1.4 + (i % 3) * 0.8, ink(SNOW, a=0.6))


def yuki(c, x, y, s, t, look=(0, 0), reach=None, cold=1.0, mood="flat", shut=None):
    lh, rh = reach or ((-48, 14), (52, 14))
    if cold:
        glow(c, x, y - 320 * s, 150 * s, "#bfe0ff", 0.12 * cold)
    folk(c, x, y, s, t, 6, age="adult", girl=1, skin="#e2eaf2", hair="#141420", hat="",
         cloth="#eef3f9", dress="robe", mood=mood, look=look, shut=shut, left=lh, right=rh)
    return lh, rh


def frozen_man(c, x, y, s, t):
    glow(c, x, y - 300 * s, 150 * s, "#cfeaff", 0.28)
    folk(c, x, y, s, t, 11, age="adult", skin="#bfe0ea", hair="#9ab4c2", hat="",
         cloth="#86a4b2", beard=1, mood="flat", look=(0.3, -0.1),
         left=(-64, -26), right=(64, -26))
    for ix in (-70, -24, 28, 72):                                       # icicles
        p = skia.Path(); p.moveTo(x + ix * s - 6, y - 150 * s)
        p.lineTo(x + ix * s + 6, y - 150 * s); p.lineTo(x + ix * s, y - 96 * s); p.close()
        c.drawPath(p, ink("#dff2ff", a=0.85))


def hearth(c, x, base, t, fire=True):
    c.drawRect(skia.Rect.MakeXYWH(x - 54, 180, 108, base - 380), ink("#241c15"))   # chimney
    c.drawRect(skia.Rect.MakeXYWH(x - 96, base - 210, 192, 210), ink("#2c2118"))   # hearth stone
    c.drawRect(skia.Rect.MakeXYWH(x - 62, base - 156, 124, 156), ink("#100a06"))   # opening
    if fire:
        for k in range(5):
            fx = x - 42 + k * 21; fh = 42 + 22 * math.sin(t * 6 + k)
            fp = skia.Path(); fp.moveTo(fx - 11, base - 10)
            fp.quadTo(fx, base - 10 - fh, fx + 11, base - 10); fp.close()
            c.drawPath(fp, ink("#ffc25a" if k % 2 else "#ff8a3a", a=0.92))
        glow(c, x, base - 70, 170, "#ff8a3a", 0.32)


def paper_lamp(c, x, y, t, s=1.0):
    sway = 3 * math.sin(t * 1.5)
    c.drawLine(x, y - 120 * s, x + sway, y, ink("#2a2018", stroke=3))
    c.drawRoundRect(skia.Rect.MakeXYWH(x + sway - 34 * s, y, 68 * s, 86 * s), 14 * s, 14 * s,
                    ink("#f4d89a", a=0.95))
    for ry in range(1, 3):
        c.drawLine(x + sway - 34 * s, y + ry * 28 * s, x + sway + 34 * s, y + ry * 28 * s,
                   ink("#caa868", stroke=2))
    glow(c, x + sway, y + 40 * s, 150 * s, "#ffcf7a", 0.3)


def kids(c, base, xs, t):
    cols = ["#b85a4a", "#4a6a8a", "#6a8a5a", "#8a6a9a"]
    for i, kx in enumerate(xs):
        folk(c, kx, base, 0.62, t + i, 40 + i, age="child", girl=i % 2,
             skin="#e8c49a", hair="#2a1c14", hat="", cloth=cols[i % 4],
             mood="shut", shut=1, look=(0, 0.2))


def s_breath(c, t, T):
    """she breathed on the old man, and he turned to ice — then she looked at the boy"""
    sky(c, COLD, 1250)
    c.drawRect(skia.Rect.MakeXYWH(0, 1250, W, H - 1250), ink("#0e141c"))   # hut floor
    c.drawLine(0, 1250, W, 1250, ink("#26303e", stroke=4))
    snow(c, t, n=30)
    frozen_man(c, 330, GROUND, 1.5, t)
    lh, rh = yuki(c, 560, GROUND - 30, 1.7, t, look=(0.4, 0), reach=((-70, -30), (30, -40)))
    for k in range(6):                                                    # icy breath toward him
        bx = rh[0] - 20 - k * 26; by = rh[1] - 120 + 10 * math.sin(t * 3 + k)
        c.drawCircle(bx, by, 9 - k, ink("#dff2ff", a=0.5))
    # the boy, cowering in the corner
    folk(c, 940, GROUND, 1.1, t, 2, age="adult", skin="#caa078", hair="#2a1c14",
         hat="", cloth="#5a4a38", mood="fear", brow=1, lean=0.3, look=(-0.7, 0),
         left=(-40, -30), right=(-10, -50))
    vignette(c, 0.55)


def s_hut(c, t, T):
    """two woodcutters hiding from a snowstorm — the door blew open, a woman in white"""
    sky(c, STORM, 1250)
    snow(c, t, n=110, speed=120)
    # the hut, door blown open
    c.drawRect(skia.Rect.MakeXYWH(60, 760, W - 120, 520), ink("#241a12"))
    c.drawRect(skia.Rect.MakeXYWH(60, 760, W - 120, 20), ink("#160f0a"))
    c.drawRect(skia.Rect.MakeXYWH(700, 820, 300, 460), ink("#0a1018"))    # open doorway to storm
    c.drawRect(skia.Rect.MakeXYWH(690, 804, 30, 476), ink("#160f0a"))     # flung door
    glow(c, 850, 1050, 200, "#9ab4d0", 0.25)
    c.drawRect(skia.Rect.MakeXYWH(0, 1250, W, H - 1250), ink("#15100a"))
    candle(c, 180, 1250, t, 1.1)
    # the woman in white in the doorway
    yuki(c, 850, GROUND - 10, 1.6, t, look=(-0.4, 0), reach=((-50, 20), (54, 20)))
    # two woodcutters huddled
    folk(c, 330, GROUND, 1.2, t, 11, age="adult", skin="#caa078", hair="#8a8480", beard=1,
         hat="", cloth="#5a4a38", mood="fear", look=(0.6, 0), left=(-40, 20), right=(50, 10))
    folk(c, 480, GROUND, 1.15, t, 2, age="adult", skin="#c8a078", hair="#2a1c14",
         hat="", cloth="#4a5040", mood="fear", brow=1, look=(0.6, 0.1))
    vignette(c, 0.55)


def s_spare(c, t, T):
    """you're young, she said — I'll let you live. but if you ever tell, I'll know"""
    sky(c, COLD, 1300)
    snow(c, t, n=50)
    glow(c, 540, 1000, 300, "#bfe0ff", 0.12)
    # Yuki-onna leaning close, a hand raised near her lips
    yuki(c, 420, GROUND, 1.7, t, look=(0.6, 0.1), reach=((-40, 10), (18, -150)))
    # the boy, frozen in fear, listening
    folk(c, 760, GROUND, 1.25, t, 2, age="adult", skin="#caa078", hair="#2a1c14",
         hat="", cloth="#5a4a38", mood="fear", brow=1, look=(-0.6, 0),
         left=(-40, 16), right=(44, 16))
    vignette(c, 0.58)


def s_yuki(c, t, T):
    """years went by — the boy met a girl called Yuki, they married, ten children"""
    sky(c, WARM, 1250)
    c.drawRect(skia.Rect.MakeXYWH(0, 1250, W, H - 1250), ink("#2a1f16"))
    paper_lamp(c, 540, 300, t, 1.2)
    # the grown man and Yuki, together
    folk(c, 380, GROUND, 1.5, t, 2, age="adult", skin="#c69a70", hair="#2a1c14", beard=1,
         hat="", cloth="#6a4a32", mood="smile", look=(0.5, 0), left=(-40, 14), right=(60, 0))
    yuki(c, 700, GROUND, 1.5, t, look=(-0.5, 0), cold=0.4, mood="smile",
         reach=((-60, 0), (50, 14)))
    kids(c, GROUND + 26, [520, 560, 600], t)
    vignette(c, 0.5)


def s_ageless(c, t, T):
    """and somehow, she never got older"""
    sky(c, WARM, 1250)
    c.drawRect(skia.Rect.MakeXYWH(0, 1250, W, H - 1250), ink("#2a1f16"))
    paper_lamp(c, 760, 300, t, 1.1)
    # the man, visibly older and greyer
    folk(c, 360, GROUND, 1.5, t, 2, age="adult", skin="#be9068", hair="#b0aaa2", beard=1,
         hat="", cloth="#5a4a38", mood="flat", look=(0.5, 0), left=(-42, 14), right=(52, 12))
    # Yuki, unchanged, serene, young
    yuki(c, 700, GROUND, 1.5, t, look=(-0.4, 0), cold=0.5, mood="soft",
         reach=((-50, 12), (48, 12)))
    glow(c, 700, GROUND - 300, 150, "#bfe0ff", 0.12)
    vignette(c, 0.52)


def s_lamplight(c, t, T):
    """one night he looked at her, in the lamplight — you remind me of something strange"""
    sky(c, NIGHTROOM, 1250)
    c.drawRect(skia.Rect.MakeXYWH(0, 1250, W, H - 1250), ink("#181a24"))
    paper_lamp(c, 540, 280, t, 1.3)
    # faint memory of the snow woman, in his mind
    glow(c, 540, 560, 150, "#bfe0ff", 0.12)
    yuki(c, 540, 760, 0.7, t, cold=0.0, look=(0, 0))
    tint(c, "#141620", 0.45)
    # the man, peering at her by the lamp
    folk(c, 360, GROUND, 1.45, t, 2, age="adult", skin="#be9068", hair="#b0aaa2", beard=1,
         hat="", cloth="#4a4038", mood="flat", brow=1, look=(0.6, 0),
         left=(-40, 14), right=(54, 6))
    yuki(c, 720, GROUND, 1.45, t, look=(-0.4, 0.1), cold=0.35, mood="flat",
         reach=((-46, 14), (44, 14)))
    vignette(c, 0.58)


def s_tells(c, t, T):
    """and he told her"""
    sky(c, NIGHTROOM, 1250)
    c.drawRect(skia.Rect.MakeXYWH(0, 1250, W, H - 1250), ink("#181a24"))
    paper_lamp(c, 540, 280, t, 1.2)
    # him speaking
    folk(c, 380, GROUND, 1.45, t, 2, age="adult", skin="#be9068", hair="#b0aaa2", beard=1,
         hat="", cloth="#4a4038", mood="talk", look=(0.5, 0), left=(-40, 10), right=(64, -30))
    # her stillness beginning to change
    yuki(c, 720, GROUND, 1.45, t, look=(-0.5, 0), cold=0.5, mood="flat",
         reach=((-46, 14), (44, 14)))
    glow(c, 720, GROUND - 300, 140, "#bfe0ff", 0.14)
    vignette(c, 0.58)


def s_reveal(c, t, T):
    """that was me, she said — and I promised to kill you. but look at our children"""
    sky(c, NIGHTROOM, 1250)
    c.drawRect(skia.Rect.MakeXYWH(0, 1250, W, H - 1250), ink("#171922"))
    snow(c, t, n=24)
    # the sleeping children she looks toward
    kids(c, GROUND + 20, [300, 344, 388], t)
    # Yuki, revealed — colder now, pale glow, sewing set down
    glow(c, 720, GROUND - 300, 200, "#cfeaff", 0.26)
    yuki(c, 720, GROUND, 1.6, t, look=(-0.6, 0.1), cold=1.0, mood="sad",
         reach=((-54, 20), (40, 20)))
    c.drawRect(skia.Rect.MakeXYWH(660, GROUND - 10, 54, 30), ink("#8a7a5a"))   # sewing set aside
    vignette(c, 0.6)


def s_mist(c, t, T):
    """she turned into white mist, and went out through the chimney"""
    sky(c, NIGHTROOM, 1250)
    c.drawRect(skia.Rect.MakeXYWH(0, 1250, W, H - 1250), ink("#171922"))
    hearth(c, 760, 1250, t, fire=False)
    # the man, alone, reaching after her
    folk(c, 360, GROUND, 1.45, t, 2, age="adult", skin="#be9068", hair="#b0aaa2", beard=1,
         hat="", cloth="#4a4038", mood="sad", look=(0.6, -0.3), left=(-40, 10), right=(70, -90))
    # Yuki dissolving into mist, rising to the chimney
    for k in range(9):
        my = GROUND - 60 - k * 150; ma = 0.5 * (1 - k / 9)
        mw = 70 - k * 4
        c.drawOval(skia.Rect.MakeXYWH(760 - mw + 14 * math.sin(t * 2 + k), my - 30, mw * 2, 60),
                   ink("#dcecf8", a=ma))
    glow(c, 760, 900, 160, "#bfe0ff", 0.2)
    vignette(c, 0.6)


FILM = [(s_breath, 6.8), (s_hut, 9.4), (s_spare, 6.7), (s_yuki, 9.7), (s_ageless, 3.7),
        (s_lamplight, 6.3), (s_tells, 1.8), (s_reveal, 8.5), (s_mist, 4.7)]
BLACK = {0: (0.9, 0), 8: (0, 1.0)}

if __name__ == "__main__":
    run(FILM, BLACK, __file__)
