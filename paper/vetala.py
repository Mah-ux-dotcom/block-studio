"""The Corpse That Told Stories — the Vetala (100 Myths #68, India).
Silent paper-puppet film — voiced separately. From the Baital Pachisi / King Vikram.

python vetala.py OUT.mp4            the whole film
python vetala.py OUT.jpg --stills   a contact sheet of every shot
"""
import math
from paper_film import cue, run
from paper_kit import *

NIGHT = ["#120f16", "#201826", "#362a40"]
DEEP = ["#0b0910", "#12101a", "#1e1a28"]
CORPSE = "#9a9a90"
SPIRIT = "#aef0c0"
GROUND = 1600


def deadtree(c, x, base, s=1.0, col="#17120e"):
    c.drawLine(x, base, x, base - 210 * s, ink(col, stroke=24 * s))

    def branch(bx, by, ang, ln, w):
        ex = bx + math.sin(ang) * ln; ey = by - abs(math.cos(ang)) * ln
        c.drawLine(bx, by, ex, ey, ink(col, stroke=max(3, w)))
        if w > 5:
            branch(ex, ey, ang - 0.55, ln * 0.72, w * 0.62)
            branch(ex, ey, ang + 0.5, ln * 0.72, w * 0.62)
    branch(x, base - 210 * s, -0.35, 130 * s, 15 * s)
    branch(x, base - 210 * s, 0.4, 130 * s, 15 * s)
    branch(x, base - 170 * s, -0.8, 96 * s, 11 * s)
    branch(x, base - 180 * s, 0.85, 96 * s, 11 * s)


def crown(c, hx, hy, s, col="#e8c24a"):
    by = hy - 28 * s
    c.drawRect(skia.Rect.MakeXYWH(hx - 34 * s, by, 68 * s, 16 * s), ink(col))
    for k in range(3):
        px = hx - 26 * s + k * 26 * s
        tp = skia.Path(); tp.moveTo(px - 10 * s, by); tp.lineTo(px, by - 20 * s)
        tp.lineTo(px + 10 * s, by); tp.close()
        c.drawPath(tp, ink(col))
        c.drawCircle(px, by - 22 * s, 4 * s, ink("#d8384a"))


def vikram(c, x, y, s, t, lean=0.22, look=(0.4, 0), reach=None, mood="flat",
           stride=None, phase=None, brow=0.0):
    lh, rh = reach or ((-46, 20), (54, 20))
    folk(c, x, y, s, t, 3, age="adult", skin="#8a5a36", hair="#161009", hat="",
         cloth="#6a2a38", beard=1, wide=0.4, mood=mood, look=look, lean=lean,
         brow=brow, stride=stride, phase=phase, left=lh, right=rh)
    crown(c, x, y - 354 * s, s)
    return lh, rh


def corpse_on_back(c, kx, ky, s, t, awake=True):
    """a limp body slung over the king's shoulders, its head lolling by his face"""
    sh = ky - 300 * s
    for lx in (-96, -68):                                              # legs dangling on the far side
        c.drawLine(kx + lx * s, sh - 10 * s, kx + lx * s - 10 * s, sh + 150 * s,
                   ink(CORPSE, stroke=14 * s))
        c.drawOval(skia.Rect.MakeXYWH(kx + lx * s - 26 * s, sh + 146 * s, 30 * s, 16 * s), ink("#8a8a80"))
    c.drawRoundRect(skia.Rect.MakeXYWH(kx - 70 * s, sh - 34 * s, 230 * s, 56 * s),
                    28 * s, 28 * s, ink(CORPSE))                        # body slung across shoulders
    hgx, hgy = kx + 104 * s, sh - 2 * s                                # head lolling by his face
    c.drawLine(hgx - 4 * s, hgy + 34 * s, hgx + 12 * s, hgy + 150 * s, ink(CORPSE, stroke=13 * s))  # arm
    c.drawCircle(hgx + 14 * s, hgy + 156 * s, 12 * s, ink("#8a8a80"))
    c.drawCircle(hgx, hgy, 46 * s, ink("#aaaaa0"))                     # head
    cut(c, smooth([(hgx - 44 * s, hgy - 6 * s), (hgx, hgy - 50 * s), (hgx + 44 * s, hgy - 6 * s),
                   (hgx + 40 * s, hgy + 14 * s), (hgx - 40 * s, hgy + 14 * s)]), "#1e1e1a")  # hair on top
    if awake:
        for sx in (-1, 1):
            glow(c, hgx + sx * 17 * s, hgy + 2 * s, 26 * s, SPIRIT, 0.6)
            c.drawCircle(hgx + sx * 17 * s, hgy + 2 * s, 12 * s, ink("#0a0e0a"))
            c.drawCircle(hgx + sx * 17 * s, hgy + 2 * s, 6 * s, ink("#ccffd8"))
        c.drawArc(skia.Rect.MakeXYWH(hgx - 24 * s, hgy + 18 * s, 48 * s, 26 * s), 180, 180,
                  False, ink("#3a1a1a", stroke=5))                     # a thin grin
    else:
        for sx in (-1, 1):
            c.drawLine(hgx + sx * 17 * s - 9 * s, hgy + 2 * s, hgx + sx * 17 * s + 9 * s, hgy + 2 * s,
                       ink("#2a2a26", stroke=5))                       # closed eyes


def holyman(c, x, y, s, t, look=(0, 0), reach=None, mood="flat"):
    lh, rh = reach or ((-44, 14), (48, 14))
    folk(c, x, y, s, t, 16, age="adult", skin="#9a6a42", hair="#20242a", hat="",
         cloth="#caa24a", dress="robe", beard=1, mood=mood, look=look, left=lh, right=rh)
    # a topknot
    c.drawCircle(x, y - 354 * s - 40 * s, 14 * s, ink("#20242a"))
    # forehead ash marks
    for k in (-1, 0, 1):
        c.drawLine(x + k * 10 * s, y - 354 * s - 18 * s, x + k * 10 * s, y - 354 * s - 2 * s,
                   ink("#d8d0c0", stroke=3))
    return lh, rh


def forestnight(c, floor=1260, moon_x=820):
    sky(c, NIGHT, floor)
    c.drawArc(skia.Rect.MakeXYWH(moon_x - 56, 200, 112, 112), 60, 250, False, ink("#d8dce4", stroke=16))
    glow(c, moon_x, 256, 180, "#aab4c8", 0.14)
    deadtree(c, 150, floor, 1.5)
    deadtree(c, 980, floor, 1.3)
    cobbles(c, floor, H, "#100d14")


def s_carry(c, t, T):
    """the king carried a dead body on his back — and it started talking"""
    forestnight(c, 1260, 300)
    fog(c, t, 1340, "#14101c", 0.4, 5, 7, tall=1)
    step = 12 * math.sin(t * 3)
    kx = 560
    corpse_on_back(c, kx, GROUND + step, 1.7, t, awake=True)
    vikram(c, kx, GROUND, 1.7, t, lean=0.26, look=(0.4, 0.1), stride=0.5,
           reach=((-40, 30), (70, -10)))
    vignette(c, 0.55)


def s_favour(c, t, T):
    """a holy man asked King Vikram for a favour — bring the body, and don't say a word"""
    forestnight(c, 1260, 300)
    deadtree(c, 820, 1260, 1.7, "#120e0a")                              # the old tree
    # a corpse hanging from the old tree
    c.drawLine(820, 1070, 820, 1180, ink("#3a332a", stroke=4))
    c.drawOval(skia.Rect.MakeXYWH(790, 1170, 60, 150), ink(CORPSE))
    c.drawCircle(820, 1180, 30, ink("#a6a69c"))
    holyman(c, 300, GROUND, 1.5, t, look=(0.5, 0), reach=((-40, 14), (70, -30)))
    c.drawLine(374, GROUND - 230, 520, GROUND - 260, ink("#9a6a42", stroke=9))  # gesturing toward tree
    vikram(c, 640, GROUND, 1.45, t, lean=0.05, look=(-0.5, 0),
           reach=((-40, 14), (48, 14)))
    vignette(c, 0.55)


def s_vetala(c, t, T):
    """but there was a spirit in it — a Vetala. let me tell you a story"""
    sky(c, DEEP, 1260)
    glow(c, 500, 900, 240, SPIRIT, 0.12)
    cobbles(c, 1260, H, "#0e0b12")
    kx = 560
    corpse_on_back(c, kx, GROUND, 1.9, t, awake=True)
    vikram(c, kx, GROUND, 1.9, t, lean=0.1, look=(0.3, 0.2), mood="flat",
           reach=((-42, 20), (52, 20)))
    # little spirit wisps near the corpse head
    for k in range(4):
        wy = GROUND - 560 - k * 24 + 8 * math.sin(t * 3 + k)
        c.drawCircle(440 + 10 * math.sin(t * 2 + k), wy, 6 - k, ink(SPIRIT, a=0.5))
    vignette(c, 0.58)


def s_question(c, t, T):
    """at the end of every story, there was a question"""
    sky(c, DEEP, 1260)
    cobbles(c, 1260, H, "#0e0b12")
    # a glowing question mark in the air
    glow(c, 560, 560, 200, SPIRIT, 0.18)
    qp = skia.Path(); qp.moveTo(520, 500); qp.quadTo(520, 440, 570, 440)
    qp.quadTo(620, 440, 620, 490); qp.quadTo(620, 530, 575, 552); qp.lineTo(575, 585)
    c.drawPath(qp, ink("#cdefd4", stroke=16))
    c.drawCircle(575, 620, 11, ink("#cdefd4"))
    kx = 560
    corpse_on_back(c, kx, GROUND, 1.7, t, awake=True)
    vikram(c, kx, GROUND, 1.7, t, lean=0.08, look=(0, -0.3), mood="flat",
           reach=((-42, 20), (52, 20)))
    vignette(c, 0.58)


def s_rule(c, t, T):
    """know the answer and stay silent, your head explodes — speak, and I fly back"""
    sky(c, DEEP, 1300)
    cobbles(c, 1300, H, "#0e0b12")
    # left: the king's head under threat, cracks of light
    kx = 360
    vikram(c, kx, GROUND, 1.6, t, lean=0, look=(0.4, 0), mood="fear", brow=1)
    hx, hy = kx, GROUND - 354 * 1.6
    glow(c, hx, hy, 80, "#ff6a4a", 0.25 + 0.15 * math.sin(t * 6))
    for a in (0.3, 1.2, 2.1, 3.0, 3.9, 4.8):
        c.drawLine(hx, hy, hx + 70 * math.sin(a), hy - 70 * math.cos(a), ink("#ff8a5a", a=0.7, stroke=3))
    # right: the Vetala streaking toward the tree
    deadtree(c, 940, GROUND + 40, 1.3, "#120e0a")
    for k in range(6):
        c.drawCircle(640 + k * 48, GROUND - 420 - k * 12, 12 - k, ink(SPIRIT, a=0.6))
    vignette(c, 0.58)


def s_whoosh(c, t, T):
    """he knew the answer. so he spoke — and whoosh, back to the tree"""
    forestnight(c, 1260, 300)
    deadtree(c, 840, 1260, 1.8, "#120e0a")
    # the spirit streaking back to the tree as a motion trail
    for k in range(10):
        px = 520 + k * 34; py = GROUND - 360 - k * 30
        c.drawCircle(px, py, 16 - k, ink(SPIRIT, a=0.6 * (1 - k / 12)))
    glow(c, 840, 1020, 140, SPIRIT, 0.2)
    # the king left reaching, empty-backed
    vikram(c, 380, GROUND, 1.6, t, lean=0.1, look=(0.6, -0.2), mood="flat",
           reach=((-40, 10), (80, -80)))
    vignette(c, 0.55)


def s_again(c, t, T):
    """again. and again. more than twenty times"""
    forestnight(c, 1260, 300)
    deadtree(c, 880, 1260, 1.7, "#120e0a")
    # tally of the many trips, scratched in the dark
    for g in range(5):
        bx = 120 + g * 80; by = 700
        for k in range(4):
            c.drawLine(bx + k * 10, by, bx + k * 10, by + 34, ink("#8a7a6a", a=0.6, stroke=3))
        c.drawLine(bx - 4, by + 26, bx + 38, by + 6, ink("#8a7a6a", a=0.6, stroke=3))
    step = 12 * math.sin(t * 3)
    kx = 520
    corpse_on_back(c, kx, GROUND + step, 1.55, t, awake=False)          # trudging back with it again
    vikram(c, kx, GROUND, 1.55, t, lean=0.28, look=(0.5, 0.1), stride=0.5, mood="sad",
           reach=((-38, 28), (66, -6)))
    vignette(c, 0.55)


def s_silent(c, t, T):
    """finally, he didn't know. he was silent"""
    sky(c, DEEP, 1260)
    cobbles(c, 1260, H, "#0e0b12")
    glow(c, 500, 900, 200, SPIRIT, 0.1)
    kx = 560
    corpse_on_back(c, kx, GROUND, 1.8, t, awake=True)
    vikram(c, kx, GROUND, 1.8, t, lean=0.05, look=(0.2, 0), mood="flat",
           reach=((-42, 20), (52, 20)))
    c.drawLine(kx - 4, GROUND - 318 * 1.8, kx + 16, GROUND - 318 * 1.8, ink("#3a2420", stroke=4))  # sealed lips
    vignette(c, 0.6)


def s_warn(c, t, T):
    """good, said the ghost. now listen — that holy man is going to kill you"""
    sky(c, DEEP, 1260)
    cobbles(c, 1260, H, "#0e0b12")
    # the holy man looming in the background, a blade behind his back
    holyman(c, 300, GROUND - 40, 1.2, t, look=(0.6, 0), mood="flat",
            reach=((-40, 14), (60, 30)))
    c.drawLine(352, GROUND - 60, 352, GROUND - 160, ink("#c8ccd4", stroke=6))   # hidden knife
    tint(c, "#0c0a12", 0.35)
    kx = 720
    corpse_on_back(c, kx, GROUND, 1.75, t, awake=True)
    vikram(c, kx, GROUND, 1.75, t, lean=0.08, look=(-0.6, 0), mood="fear", brow=1,
           reach=((-42, 20), (52, 20)))
    # the whisper, drifting to his ear
    for k in range(4):
        c.drawCircle(kx - 120 - k * 20, GROUND - 560 + k * 8, 6 - k, ink(SPIRIT, a=0.6))
    vignette(c, 0.6)


FILM = [(s_carry, 5.2), (s_favour, 7.3), (s_vetala, 10.3), (s_question, 4.1), (s_rule, 10.4),
        (s_whoosh, 9.1), (s_again, 6.7), (s_silent, 4.0), (s_warn, 8.6)]
BLACK = {0: (0.9, 0), 8: (0, 1.0)}

if __name__ == "__main__":
    run(FILM, BLACK, __file__)
