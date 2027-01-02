"""The Monster in the Maze — the Minotaur (100 Myths #5, Greece/Crete).
Silent paper-puppet film — voiced separately.

python minotaur.py OUT.mp4            the whole film
python minotaur.py OUT.jpg --stills   a contact sheet of every shot
"""
import math
from paper_film import cue, run
from paper_kit import *

NIGHT = ["#14111d", "#241d30", "#3a2f48"]
DEEP = ["#0c0a10", "#16121c", "#221a26"]
STONE = "#2c2620"
FLOOR = "#171410"
TORCHCOL = "#ff8a3a"
GROUND = 1600


def labyrinth(c, cx, cy, r, col="#3a322a", a=0.4, n=7):
    """the iconic squared-spiral maze motif, as a faint wall texture"""
    for i in range(n):
        rr = r * (1 - i / (n + 1))
        c.drawRect(skia.Rect.MakeXYWH(cx - rr, cy - rr + i * 6, 2 * rr, 2 * rr),
                   ink(col, a=a, stroke=7))


def torch(c, x, y, t, s=1.0):
    c.drawRect(skia.Rect.MakeXYWH(x - 5 * s, y, 10 * s, 96 * s), ink("#3a2a1a"))
    fl = 1 + 0.13 * math.sin(t * 9 + x)
    glow(c, x, y - 12 * s, 96 * s * fl, TORCHCOL, 0.34)
    p = skia.Path(); p.moveTo(x - 17 * s, y)
    p.quadTo(x - 11 * s, y - 42 * s * fl, x, y - 66 * s * fl)
    p.quadTo(x + 11 * s, y - 42 * s * fl, x + 17 * s, y); p.close()
    c.drawPath(p, ink("#ffb04a"))
    p2 = skia.Path(); p2.moveTo(x - 8 * s, y - 6 * s)
    p2.quadTo(x, y - 36 * s * fl, x + 8 * s, y - 6 * s); p2.close()
    c.drawPath(p2, ink("#ffe39a"))


def bullhead(c, x, y, s, glowing=True):
    for sx in (-1, 1):                                                  # ears
        c.drawOval(skia.Rect.MakeXYWH(x + sx * 80 * s - 18 * s, y - 14 * s, 36 * s, 56 * s),
                   ink("#5a3f2a"))
    c.drawCircle(x, y, 82 * s, ink("#6e4e34"))                          # head
    c.drawOval(skia.Rect.MakeXYWH(x - 52 * s, y + 16 * s, 104 * s, 78 * s), ink("#c6a074"))  # muzzle
    for sx in (-1, 1):
        c.drawCircle(x + sx * 25 * s, y + 52 * s, 8 * s, ink("#2a1c12"))   # nostrils
    for sx in (-1, 1):                                                  # horns
        hp = skia.Path(); hp.moveTo(x + sx * 60 * s, y - 44 * s)
        hp.quadTo(x + sx * 146 * s, y - 66 * s, x + sx * 130 * s, y - 152 * s)
        c.drawPath(hp, ink("#e6dcc4", stroke=21 * s))
        c.drawCircle(x + sx * 130 * s, y - 152 * s, 11 * s, ink("#e6dcc4"))
    ec = "#ffb43a" if glowing else "#2a1c12"
    for sx in (-1, 1):
        if glowing:
            glow(c, x + sx * 34 * s, y - 6 * s, 42 * s, TORCHCOL, 0.3)
        c.drawCircle(x + sx * 34 * s, y - 6 * s, 14 * s, ink("#100a06"))
        c.drawCircle(x + sx * 34 * s, y - 6 * s, 9 * s, ink(ec))


def minotaur(c, x, y, s, t, raise_arms=False):
    """man's body, bull's head"""
    if raise_arms:
        lh, rh = (-70, -96), (74, -96)
    else:
        lh, rh = (-52, 18), (56, 18)
    folk(c, x, y, s, t, 7, age="adult", skin="#8a6442", hair="#6e4e34", hat="",
         cloth="#453323", wide=1.35, mood="flat", look=(0, 0), left=lh, right=rh)
    c.drawCircle(x, y - 300 * s, 96 * s, ink("#3a2a1a"))                 # mask the human head
    bullhead(c, x, y - 300 * s, s * 0.95, glowing=True)


def palace(c, base):
    c.drawRect(skia.Rect.MakeXYWH(120, base - 150, W - 240, 150), ink("#2a2636"))  # block
    for i in range(6):                                                  # columns
        cx = 210 + i * 132
        c.drawRect(skia.Rect.MakeXYWH(cx - 14, base - 150, 28, 150), ink("#3a3650"))
    pd = skia.Path(); pd.moveTo(110, base - 150); pd.lineTo(W / 2, base - 250)
    pd.lineTo(W - 110, base - 150); pd.close()
    c.drawPath(pd, ink("#322e44"))
    for i in range(7):                                                  # lit windows
        c.drawRect(skia.Rect.MakeXYWH(168 + i * 120, base - 96, 20, 40), ink("#caa24a", a=0.8))


def corridor(c, base, t):
    """two stone walls receding to a dark vanishing point"""
    sky(c, DEEP, base)
    vx, vy = W / 2, base - 360
    for side in (-1, 1):
        wp = skia.Path(); x0 = W / 2 + side * W / 2
        wp.moveTo(x0, base - 560); wp.lineTo(vx + side * 150, vy)
        wp.lineTo(vx + side * 150, base); wp.lineTo(x0, base); wp.close()
        c.drawPath(wp, ink(dark(STONE, 0.1 * side + 0.1)))
    c.drawRect(skia.Rect.MakeXYWH(0, base, W, H - base), ink(FLOOR))     # floor
    for i in range(5):                                                  # floor seams to vanishing pt
        fy = base + i * (H - base) / 5
        c.drawLine(0, fy, W, fy, ink("#0c0a08", stroke=2))


def s_maze(c, t, T):
    """under the palace, a maze — and something breathing in it"""
    sky(c, NIGHT, 780)
    stars(c, t, 3, 70, 700)
    moon(c, 820, 230, 64); glow(c, 820, 230, 230, "#9aa8d8", 0.18)
    palace(c, 760)
    c.drawRect(skia.Rect.MakeXYWH(0, 760, W, H - 760), ink(DEEP[0]))     # underground
    labyrinth(c, 540, 1180, 430, a=0.33)
    pulse = 0.18 + 0.1 * math.sin(t * 2.2)                               # "breathing"
    for sx in (488, 592):                                               # eyes in the dark
        glow(c, sx, 1180, 60, TORCHCOL, pulse)
        c.drawCircle(sx, 1180, 15, ink("#100a06")); c.drawCircle(sx, 1180, 9, ink("#ffaa3a"))
    fog(c, t, 1300, "#1a1622", 0.5, 5, 9, tall=1)
    vignette(c, 0.5)


def s_reveal(c, t, T):
    """body of a man, head of a bull — the Minotaur"""
    sky(c, DEEP, 1250)
    labyrinth(c, 540, 760, 500, a=0.4)
    cobbles(c, 1250, H, FLOOR)
    torch(c, 150, 940, t); torch(c, 930, 940, t)
    glow(c, 540, 1060, 300, TORCHCOL, 0.16)
    minotaur(c, 540, GROUND, 2.2, t)
    vignette(c, 0.5)


def s_king(c, t, T):
    """the king was ashamed of it — so he hid it, and fed it"""
    sky(c, NIGHT, 1150)
    torch(c, 140, 560, t)
    c.drawRect(skia.Rect.MakeXYWH(0, 1150, W, 60), ink("#2a2433"))       # ledge
    c.drawRect(skia.Rect.MakeXYWH(0, 1210, W, H - 1210), ink(DEEP[0]))   # pit below
    labyrinth(c, 540, 1500, 380, a=0.25)
    for sx in (500, 580):                                               # eyes waiting in the pit
        c.drawCircle(sx, 1470, 12, ink("#100a06")); c.drawCircle(sx, 1470, 7, ink("#ffaa3a"))
    lh, rh = folk(c, 600, 1150, 1.7, t, 4, age="adult", skin="#caa07a",
                  hair="#3a2a1a", cloth="#6a2030", hat="#caa23a", beard=1,
                  mood="flat", look=(-0.4, 0.2), left=(-40, 10), right=(70, -40))
    for k in range(5):                                                   # tossing food down
        fy = 1230 + ((t * 300 + k * 70) % 260)
        c.drawCircle(rh[0] + 30 + k * 4, fy, 7, ink("#c8a060", a=0.85))
    vignette(c, 0.5)


def s_tribute(c, t, T):
    """seven boys, seven girls — sent from Athens, into the dark"""
    sky(c, NIGHT, 1250)
    cobbles(c, 1250, H, "#181622")
    c.drawRect(skia.Rect.MakeXYWH(760, 760, 240, 500), ink(DEEP[0]))     # dark doorway
    c.drawRect(skia.Rect.MakeXYWH(744, 744, 272, 20), ink("#2a2433"))
    glow(c, 880, 1010, 140, "#000000", 0.0)
    advance = (t * 40) % 80
    for i in range(7):                                                   # the line of youths
        x = 180 + i * 96 + advance
        s = 0.85 - i * 0.05
        girl = i % 2
        folk(c, x, GROUND - i * 4, s, t + i, 10 + i, age="child", girl=girl,
             skin="#caa07a" if i % 3 else "#9a7450", hair="#2a1c12",
             cloth="#3a4a6a" if not girl else None,
             dress="#6a4a5a" if girl else None,
             mood="sad", look=(0.6, 0), stride=0.6, phase=t * 2 + i)
    vignette(c, 0.5)


def s_theseus(c, t, T):
    """then a prince named Theseus said: send me"""
    sky(c, NIGHT, 1250)
    stars(c, t, 5, 50, 500)
    moon(c, 300, 250, 58); glow(c, 300, 250, 200, "#9aa8d8", 0.16)
    cobbles(c, 1250, H, "#181622")
    for i in range(3):                                                   # the others, behind
        folk(c, 760 + i * 80, GROUND + 30, 0.72, t + i, 20 + i, age="child",
             girl=i % 2, skin="#b89068", hair="#2a1c12", cloth="#3a4a6a",
             dress="#6a4a5a" if i % 2 else None, mood="sad", look=(-0.4, 0))
    lh, rh = folk(c, 420, GROUND, 1.7, t, 2, age="adult", skin="#c6a078",
                  hair="#2a1c12", cloth="#8a3a2a", mood="brave", brow=1,
                  look=(0.5, 0), left=(-46, 14), right=(52, -56))
    c.drawLine(rh[0], rh[1], rh[0] + 14, rh[1] - 150, ink("#d8d8e0", stroke=9))  # raised sword
    c.drawLine(rh[0] - 12, rh[1], rh[0] + 12, rh[1], ink("#6a5a3a", stroke=8))   # guard
    vignette(c, 0.5)


def s_string(c, t, T):
    """the king's own daughter gave him a ball of string"""
    sky(c, NIGHT, 1250)
    torch(c, 880, 700, t)
    cobbles(c, 1250, H, "#181622")
    door(c, 150, 1000, 220, 380, "#2a2030", swing=0.2, inside="#0c0a10")  # the maze door
    bx, by = 430, 1180
    c.drawLine(310, 1070, bx, by, ink("#d8c89a", stroke=4))             # string tied to door
    # Ariadne hands the ball of string
    lh, rh = folk(c, 760, GROUND, 1.6, t, 3, girl=1, age="adult", skin="#caa07a",
                  hair="#2a1c12", dress="#6a3a5a", mood="soft",
                  look=(-0.6, 0.1), left=(-60, -30), right=(40, 10))
    # Theseus receives
    lh2, rh2 = folk(c, 470, GROUND, 1.6, t, 2, age="adult", skin="#c6a078",
                    hair="#2a1c12", cloth="#8a3a2a", mood="flat",
                    look=(0.6, 0), left=(-40, 10), right=(58, -26))
    c.drawCircle(bx, by, 34, ink("#e6d6a6")); c.drawCircle(bx, by, 34, ink("#b8a070", stroke=3))
    for a in range(5):
        c.drawArc(skia.Rect.MakeXYWH(bx - 26, by - 26, 52, 52), a * 70 + t * 30, 120,
                  False, ink("#b8a070", stroke=2))
    vignette(c, 0.5)


def s_walk(c, t, T):
    """he walked in. left, right, left. the breathing got louder"""
    corridor(c, 1150, t)
    torch(c, 120, 820, t); torch(c, 960, 820, t)
    pulse = 0.2 + 0.12 * math.sin(t * 3)                                 # breathing ahead
    for sx in (512, 568):
        glow(c, sx, 840, 46, TORCHCOL, pulse)
        c.drawCircle(sx, 840, 11, ink("#100a06")); c.drawCircle(sx, 840, 6, ink("#ffaa3a"))
    travelled = t * 40
    foot = math.sin(t * 4)
    lh, rh = folk(c, 540 + 30 * math.sin(t * 1.5), GROUND - 40, 1.5, t, 2, age="adult",
                  skin="#c6a078", hair="#2a1c12", cloth="#8a3a2a", mood="tense",
                  look=(0, 0.2), stride=0.7, phase=t * 4,
                  left=(-40, 14), right=(50, -40))
    c.drawLine(rh[0], rh[1], rh[0] + 10, rh[1] - 130, ink("#d8d8e0", stroke=8))   # sword
    c.drawLine(540, GROUND, 540 + 200, GROUND + 180, ink("#d8c89a", stroke=3))    # string trailing
    vignette(c, 0.55)


def s_fight(c, t, T):
    """he fought it with everything he had"""
    sky(c, DEEP, 1250)
    tint(c, "#3a1410", 0.3)
    labyrinth(c, 540, 760, 500, a=0.3)
    cobbles(c, 1250, H, FLOOR)
    torch(c, 130, 880, t); torch(c, 950, 880, t)
    glow(c, 540, 1100, 360, TORCHCOL, 0.2)
    minotaur(c, 680, GROUND + 20, 2.0, t, raise_arms=True)
    lh, rh = folk(c, 360, GROUND, 1.6, t, 2, age="adult", skin="#c6a078",
                  hair="#2a1c12", cloth="#8a3a2a", mood="brave", brow=1,
                  lean=0.25, look=(0.7, 0), left=(-40, 10), right=(70, -30))
    sw = skia.Path(); sw.moveTo(rh[0], rh[1]); sw.lineTo(rh[0] + 190, rh[1] - 40)
    c.drawPath(sw, ink("#e8e8f0", stroke=10))                            # thrusting sword
    c.drawCircle(rh[0] + 190, rh[1] - 40, 6, ink("#fff0b0"))
    for k in range(5):                                                   # clash sparks
        a = k * 1.3 + t * 5
        c.drawCircle(rh[0] + 190 + 30 * math.cos(a), rh[1] - 40 + 30 * math.sin(a),
                     4, ink("#ffd46a", a=0.8))
    vignette(c, 0.55)


def s_out(c, t, T):
    """the hardest part was never the monster — it was getting out"""
    corridor(c, 1150, t)
    glow(c, 540, 700, 260, "#ffd98a", 0.5)                              # daylight at the exit
    c.drawRect(skia.Rect.MakeXYWH(440, 500, 200, 320), ink("#ffe6a6", a=0.85))  # bright doorway
    for i in range(6):                                                   # the string leading out
        c.drawLine(540 - 120 + i * 6, GROUND + 140 - i * 180,
                   540 - 90 + i * 6, GROUND - 40 - i * 180, ink("#d8c89a", stroke=3))
    lh, rh = folk(c, 540, GROUND - 60, 1.4, t, 2, age="adult", skin="#c6a078",
                  hair="#2a1c12", cloth="#8a3a2a", mood="relief",
                  look=(0, -0.2), stride=0.6, phase=t * 3,
                  left=(-40, 10), right=(46, 16))
    c.drawCircle(rh[0], rh[1], 22, ink("#e6d6a6"))                       # still holding the string ball
    vignette(c, 0.5)


FILM = [(s_maze, 6.6), (s_reveal, 9.3), (s_king, 6.0), (s_tribute, 6.9), (s_theseus, 4.0),
        (s_string, 8.3), (s_walk, 8.1), (s_fight, 6.5), (s_out, 6.8)]
BLACK = {0: (0.9, 0), 8: (0, 0.9)}

if __name__ == "__main__":
    run(FILM, BLACK, __file__)
