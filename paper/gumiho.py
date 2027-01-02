"""The Fox With Nine Tails — the Gumiho (100 Myths #66, Korea).
Silent paper-puppet film — voiced separately.

python gumiho.py OUT.mp4            the whole film
python gumiho.py OUT.jpg --stills   a contact sheet of every shot
"""
import math
from paper_film import cue, run
from paper_kit import *

NIGHT = ["#120f1a", "#20182c", "#382a44"]
FOREST = ["#0c120e", "#14201a", "#24362a"]
WARM = ["#241812", "#3a261c", "#5a3a28"]
ROOM = ["#1a1220", "#281a2e", "#3a2842"]
FUR = "#d8803a"
GROUND = 1600


def foxtails(c, x, y, s, t, n=9, col=FUR):
    for i in range(n):
        ang = -1.25 + 2.5 * i / (n - 1) + 0.09 * math.sin(t * 2 + i)
        L = 250 * s
        mx, my = x + math.sin(ang) * L * 0.55, y - abs(math.cos(ang)) * L * 0.4 - 30 * s
        tx, ty = x + math.sin(ang) * L, y - abs(math.cos(ang)) * L * 0.72 - 20 * s
        p = skia.Path(); p.moveTo(x, y); p.quadTo(mx, my, tx, ty)
        c.drawPath(p, ink(col, stroke=24 * s))
        c.drawCircle(tx, ty, 15 * s, ink("#f6ece0"))                     # white tip


def fox(c, x, y, s, t, tails=9):
    foxtails(c, x - 40 * s, y - 30 * s, s * 0.8, t, tails)
    c.drawOval(skia.Rect.MakeXYWH(x - 70 * s, y - 50 * s, 140 * s, 70 * s), ink(FUR))  # body
    c.drawCircle(x + 64 * s, y - 56 * s, 34 * s, ink(FUR))               # head
    snout = skia.Path(); snout.moveTo(x + 80 * s, y - 62 * s)
    snout.lineTo(x + 120 * s, y - 50 * s); snout.lineTo(x + 80 * s, y - 40 * s); snout.close()
    c.drawPath(snout, ink("#e8b070"))
    for ex in (-1, 1):                                                   # ears
        ep = skia.Path(); ep.moveTo(x + 52 * s + ex * 14 * s, y - 84 * s)
        ep.lineTo(x + 60 * s + ex * 14 * s, y - 120 * s)
        ep.lineTo(x + 72 * s + ex * 14 * s, y - 86 * s); ep.close()
        c.drawPath(ep, ink(FUR))
    glow(c, x + 78 * s, y - 60 * s, 14 * s, "#ffc24a", 0.6)
    c.drawCircle(x + 78 * s, y - 60 * s, 6 * s, ink("#ffd46a"))          # eye
    for lx in (-40, 0, 40):                                             # legs
        c.drawLine(x + lx * s, y + 18 * s, x + lx * s, y + 54 * s, ink("#b8682e", stroke=10 * s))


def gumiho(c, x, y, s, t, tails=True, ears=False, eyes=False, reach=None, mood="soft", look=(0, 0)):
    if tails:
        foxtails(c, x, y - 130 * s, s, t)
    lh, rh = reach or ((-48, 14), (52, 14))
    folk(c, x, y, s, t, 4, age="adult", girl=1, skin="#ecc9a6", hair="#241a16", hat="",
         cloth="#b2384e", dress="robe", mood=mood, look=look, left=lh, right=rh)
    hx, hy = x, y - 354 * s
    if ears:
        for ex in (-1, 1):
            ep = skia.Path(); ep.moveTo(hx + ex * 30 * s, hy - 44 * s)
            ep.lineTo(hx + ex * 48 * s, hy - 86 * s); ep.lineTo(hx + ex * 58 * s, hy - 40 * s); ep.close()
            c.drawPath(ep, ink(FUR));
            ip = skia.Path(); ip.moveTo(hx + ex * 36 * s, hy - 48 * s)
            ip.lineTo(hx + ex * 46 * s, hy - 72 * s); ip.lineTo(hx + ex * 52 * s, hy - 46 * s); ip.close()
            c.drawPath(ip, ink("#e8b8a0"))
    if eyes:
        for sx in (-1, 1):
            glow(c, hx + sx * 20 * s, hy + 2 * s, 24 * s, "#ffb43a", 0.5)
            c.drawCircle(hx + sx * 20 * s, hy + 2 * s, 12 * s, ink("#1a0e06"))
            c.drawCircle(hx + sx * 20 * s, hy + 2 * s, 6 * s, ink("#ffc24a"))
    return lh, rh


def heart(c, x, y, r, col="#c8384a", a=1.0):
    p = skia.Path(); p.moveTo(x, y + r * 0.9)
    p.cubicTo(x - r * 1.4, y - r * 0.4, x - r * 0.4, y - r * 1.1, x, y - r * 0.3)
    p.cubicTo(x + r * 0.4, y - r * 1.1, x + r * 1.4, y - r * 0.4, x, y + r * 0.9); p.close()
    c.drawPath(p, ink(col, a=a))


def tallies(c, x0, y0, groups, per_row, col="#caa078"):
    for g in range(groups):
        r, cc = divmod(g, per_row)
        bx = x0 + cc * 50; by = y0 + r * 46
        for k in range(4):
            c.drawLine(bx + k * 9, by, bx + k * 9, by + 28, ink(col, a=0.7, stroke=3))
        c.drawLine(bx - 3, by + 22, bx + 32, by + 4, ink(col, a=0.7, stroke=3))


def s_hearts(c, t, T):
    """she only needs a hundred hearts — and you're number ninety-nine"""
    sky(c, NIGHT, 1250)
    for i in range(22):                                                  # hearts drifting up
        hx = (i * 101 + 40) % W
        hy = (i * 150 + t * 40) % 1250
        heart(c, hx, hy, 12, "#8a2838", a=0.5)
    cobbles(c, 1250, H, "#140f1a")
    glow(c, 560, 1000, 320, "#b83a4a", 0.14)
    lh, rh = gumiho(c, 560, GROUND, 1.8, t, eyes=True, look=(0.2, 0),
                    reach=((-46, 10), (56, -40)))
    heart(c, rh[0] + 20, rh[1] - 10, 30, "#d8384a")                      # a heart in her hand
    heart(c, rh[0] + 20, rh[1] - 10, 30, "#ff6a7a", a=0.3)
    vignette(c, 0.55)


def s_fox(c, t, T):
    """a fox that lives a thousand years becomes a Gumiho — she has nine tails"""
    sky(c, FOREST, 1250)
    moon(c, 560, 300, 90); glow(c, 560, 300, 320, "#cfd8e0", 0.25)
    for i in range(7):
        pine(c, (i * 173 + 60) % W, 1180 + (i % 3) * 20, 1.6, "#0e1712", 0.0)
    cobbles(c, 1250, H, "#101a13")
    glow(c, 500, 1360, 240, "#ffc24a", 0.12)
    fox(c, 470, 1470, 2.3, t)                                            # a large, clear nine-tailed fox
    vignette(c, 0.55)


def s_anyone(c, t, T):
    """she can look like anyone — usually, someone very beautiful, walking alone"""
    sky(c, NIGHT, 1250)
    moon(c, 840, 250, 58); glow(c, 840, 250, 200, "#cfd8e0", 0.18)
    for i in range(6):
        pine(c, (i * 197 + 120) % W, 1160 + (i % 2) * 30, 1.5, "#0d1410", 0.0)
    cobbles(c, 1250, H, "#120f18")
    # a lone beautiful woman on the path — tails only as a faint shadow
    foxtails(c, 540, GROUND - 150, 1.0, t, col="#2a2230")               # shadow-tails
    folk(c, 540, GROUND, 1.6, t, 4, age="adult", girl=1, skin="#ecc9a6", hair="#241a16",
         hat="", cloth="#b2384e", dress="robe", mood="soft", look=(-0.4, 0),
         stride=0.5, phase=t * 3, left=(-40, 14), right=(46, 16))
    vignette(c, 0.55)


def s_wish(c, t, T):
    """and she has one wish — she wants to be human"""
    sky(c, NIGHT, 1250)
    moon(c, 540, 280, 110)
    glow(c, 540, 280, 300, "#e8e0d0", 0.2)
    # a human silhouette she longs for, faint within the moon
    folk(c, 540, 430, 0.5, t, 9, age="adult", girl=1, skin="#d8cabc", hair="#b0a598",
         hat="", cloth="#c8bcae", dress="robe", mood="soft", look=(0, 0))
    cobbles(c, 1250, H, "#120f18")
    gumiho(c, 540, GROUND, 1.7, t, eyes=True, mood="sad", look=(0, -0.4),
           reach=((-40, -60), (44, -60)))                               # reaching up to the moon
    vignette(c, 0.55)


def s_marry(c, t, T):
    """in some stories she marries a man — and for a thousand days, he mustn't find out"""
    sky(c, WARM, 1250)
    c.drawRect(skia.Rect.MakeXYWH(0, 1250, W, H - 1250), ink("#2a1c14"))
    glow(c, 540, 700, 260, "#ffcf7a", 0.14)
    tallies(c, 120, 900, 3, 10, "#caa078")                              # the days, beginning to mount
    # the couple, hand in hand
    folk(c, 400, GROUND, 1.5, t, 2, age="adult", skin="#c69a70", hair="#241a14", beard=1,
         hat="", cloth="#5a4030", mood="smile", look=(0.5, 0), left=(-40, 14), right=(62, 2))
    gumiho(c, 700, GROUND, 1.5, t, mood="smile", look=(-0.5, 0),
           reach=((-60, 2), (48, 14)))
    vignette(c, 0.5)


def s_days(c, t, T):
    """nine hundred and ninety-nine days go by — she cooks, she laughs, she loves him"""
    sky(c, WARM, 1250)
    c.drawRect(skia.Rect.MakeXYWH(0, 1250, W, H - 1250), ink("#2a1c14"))
    tallies(c, 80, 300, 40, 10, "#b89068")                             # a wall of days
    # a cooking pot over a small fire
    c.drawOval(skia.Rect.MakeXYWH(300, GROUND - 30, 150, 80), ink("#2a2622"))
    for k in range(4):
        fx = 330 + k * 30; fh = 26 + 14 * math.sin(t * 6 + k)
        fp = skia.Path(); fp.moveTo(fx - 8, GROUND + 30)
        fp.quadTo(fx, GROUND + 30 - fh, fx + 8, GROUND + 30); fp.close()
        c.drawPath(fp, ink("#ff9a3a", a=0.9))
    smoke(c, 375, GROUND - 40, t, "#c8b89a", 0.3, 1.0)
    gumiho(c, 620, GROUND, 1.5, t, mood="smile", look=(-0.5, 0.2),
           reach=((-70, -20), (40, 16)))
    glow(c, 620, 900, 150, "#ffcf7a", 0.12)
    vignette(c, 0.5)


def s_last(c, t, T):
    """on the last night, he tells someone. or he looks. they always look"""
    sky(c, ROOM, 1250)
    c.drawRect(skia.Rect.MakeXYWH(0, 1250, W, H - 1250), ink("#171020"))
    # Gumiho asleep, her true tails showing in the dark
    foxtails(c, 560, 1360, 1.1, t)
    c.drawOval(skia.Rect.MakeXYWH(300, 1360, 520, 90), ink("#3a2a44"))   # bedroll
    folk(c, 520, 1430, 1.2, t, 4, age="adult", girl=1, skin="#ecc9a6", hair="#241a16",
         hat="", cloth="#b2384e", dress="robe", mood="shut", shut=1, look=(0, 0),
         left=(-80, -10), right=(80, -10), lean=1.3)
    # the man, raising a lamp, seeing
    folk(c, 840, GROUND, 1.4, t, 2, age="adult", skin="#c69a70", hair="#241a14", beard=1,
         hat="", cloth="#4a4038", mood="fear", brow=1, look=(-0.7, 0.2),
         left=(-40, 10), right=(-70, -130))
    c.drawLine(780, GROUND - 260, 700, GROUND - 320, ink("#2a2018", stroke=4))
    c.drawRoundRect(skia.Rect.MakeXYWH(666, GROUND - 360, 60, 74), 12, 12, ink("#f4d89a", a=0.95))
    glow(c, 696, GROUND - 320, 200, "#ffcf7a", 0.3)
    vignette(c, 0.58)


def s_oneday(c, t, T):
    """one more day — that's all she needed"""
    sky(c, NIGHT, 1250)
    moon(c, 300, 260, 60); glow(c, 300, 260, 200, "#cfd8e0", 0.16)
    cobbles(c, 1250, H, "#120f18")
    glow(c, 620, 1000, 260, "#b83a4a", 0.12)
    # Gumiho turning away, tails full out, one tear
    gumiho(c, 620, GROUND, 1.75, t, ears=True, eyes=True, mood="sad", look=(0.5, 0.2),
           reach=((-50, 16), (40, 16)))
    c.drawCircle(620 - 44, GROUND - 344, 6, ink("#bfe0ff"))              # a tear
    vignette(c, 0.58)


def s_question(c, t, T):
    """so who's the monster — the fox who tried, or the man who couldn't wait"""
    sky(c, NIGHT, 1300)
    moon(c, 540, 300, 80); glow(c, 540, 300, 280, "#cfd8e0", 0.2)
    cobbles(c, 1300, H, "#120f18")
    foxtails(c, 540, GROUND - 160, 1.1, t)
    # half-human, half-fox — looking straight out
    gumiho(c, 540, GROUND, 1.9, t, tails=False, ears=True, eyes=True, mood="flat",
           look=(0, 0), reach=((-48, 14), (52, 14)))
    vignette(c, 0.6)


FILM = [(s_hearts, 6.9), (s_fox, 8.8), (s_anyone, 7.1), (s_wish, 5.0), (s_marry, 6.8),
        (s_days, 7.5), (s_last, 7.1), (s_oneday, 3.4), (s_question, 7.7)]
BLACK = {0: (0.9, 0), 8: (0, 1.0)}

if __name__ == "__main__":
    run(FILM, BLACK, __file__)
