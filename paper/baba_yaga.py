"""The House on Chicken Legs — Baba Yaga & Vasilisa (100 Myths #75, Russia/Ukraine).
Silent paper-puppet film — voiced separately.

python baba_yaga.py OUT.mp4            the whole film
python baba_yaga.py OUT.jpg --stills   a contact sheet of every shot
"""
import math
from paper_film import cue, run
from paper_kit import *

FOREST = ["#0b120d", "#13211a", "#24362a"]
DEEP = ["#080d0a", "#101813", "#1c2820"]
EMBER = "#ff9a3a"
GROUND = 1600


def skull(c, x, y, r, eyecol=EMBER, glowing=True):
    c.drawCircle(x, y, r, ink("#e6e2d6"))                                # cranium
    c.drawOval(skia.Rect.MakeXYWH(x - r * 0.66, y + r * 0.45, r * 1.32, r * 0.8), ink("#dad6c8"))  # jaw
    tp = skia.Path(); tp.moveTo(x, y + r * 0.02); tp.lineTo(x - r * 0.13, y + r * 0.34)
    tp.lineTo(x + r * 0.13, y + r * 0.34); tp.close()
    c.drawPath(tp, ink("#120b08"))                                       # nose hole
    for i in range(4):
        c.drawRect(skia.Rect.MakeXYWH(x - r * 0.38 + i * r * 0.25, y + r * 0.5, r * 0.17, r * 0.3),
                   ink("#cac6b6"))
    for sx in (-1, 1):                                                   # eye sockets
        if glowing:
            glow(c, x + sx * r * 0.42, y - r * 0.08, r * 0.6, eyecol, 0.55)
        c.drawCircle(x + sx * r * 0.42, y - r * 0.08, r * 0.27, ink("#120b08"))
        if glowing:
            c.drawCircle(x + sx * r * 0.42, y - r * 0.08, r * 0.14, ink(eyecol))


def bonefence(c, base, x0, x1, n=7):
    c.drawLine(x0, base - 48, x1, base - 48, ink("#b6ae9c", stroke=6))   # bone crossbar
    for i in range(n):
        px = x0 + (x1 - x0) * i / (n - 1)
        c.drawRect(skia.Rect.MakeXYWH(px - 6, base - 72, 12, 72), ink("#cac2ae"))
        skull(c, px, base - 94, 20)


def chicken_house(c, x, base, s, t, lit=True):
    legh = 180 * s
    step = 10 * s * math.sin(t * 2)
    for side, sx in enumerate((-1, 1)):
        lx = x + sx * 58 * s
        ly = base + (step if sx > 0 else -step)
        c.drawLine(lx, ly - legh, lx, ly, ink("#7a5a30", stroke=15 * s))  # scaly leg
        c.drawCircle(lx, ly - legh * 0.5, 11 * s, ink("#6a4c28"))         # knee
        for cx2 in (-1, 0, 1):                                            # claws
            c.drawLine(lx, ly, lx + cx2 * 26 * s, ly + 8, ink("#7a5a30", stroke=7 * s))
    hw, hh = 270 * s, 190 * s
    hy = base - legh - hh
    c.drawRect(skia.Rect.MakeXYWH(x - hw / 2, hy, hw, hh), ink("#463628"))
    for by in range(int(hy) + 22, int(hy + hh), 26):
        c.drawLine(x - hw / 2, by, x + hw / 2, by, ink("#352819", stroke=2))
    rp = skia.Path(); rp.moveTo(x - hw / 2 - 22, hy); rp.lineTo(x, hy - 64 * s)
    rp.lineTo(x + hw / 2 + 22, hy); rp.close()
    c.drawPath(rp, ink("#352819"))
    c.drawRect(skia.Rect.MakeXYWH(x - 28 * s, hy + hh - 84 * s, 56 * s, 84 * s), ink("#160c06"))  # door
    if lit:
        for sx in (-1, 1):
            c.drawRect(skia.Rect.MakeXYWH(x + sx * 72 * s - 22 * s, hy + 44 * s, 44 * s, 46 * s),
                       ink(EMBER, a=0.9))
            glow(c, x + sx * 72 * s, hy + 67 * s, 66 * s, EMBER, 0.3)


def baba(c, x, y, s, t, reach=None, look=(0, 0)):
    lh, rh = reach or ((-54, 14), (58, 14))
    folk(c, x, y, s, t, 9, age="adult", skin="#a6b398", hair="#cac6bc", hat="",
         cloth="#241f1b", wide=1.12, mood="flat", look=look, lean=0.18, left=lh, right=rh)
    hx, hy = x, y - 354 * s                                              # head overlay (folk head center)
    nose = skia.Path(); nose.moveTo(hx + 4 * s, hy - 2 * s)
    nose.quadTo(hx + 30 * s, hy + 12 * s, hx + 8 * s, hy + 26 * s)
    nose.quadTo(hx - 2 * s, hy + 20 * s, hx + 4 * s, hy - 2 * s); nose.close()
    c.drawPath(nose, ink("#95a286"))                                    # hooked nose
    c.drawOval(skia.Rect.MakeXYWH(hx - 38 * s, hy + 26 * s, 76 * s, 26 * s), ink("#160d0a"))  # mouth
    for i in range(6):                                                  # iron teeth
        c.drawRect(skia.Rect.MakeXYWH(hx - 34 * s + i * 13 * s, hy + 27 * s, 8 * s, 15 * s),
                   ink("#b4bac2"))
    return lh, rh


def little_doll(c, x, y, s, glow_on=True):
    if glow_on:
        glow(c, x, y - 10 * s, 36 * s, "#ffe09a", 0.5)
    c.drawOval(skia.Rect.MakeXYWH(x - 9 * s, y - 4 * s, 18 * s, 30 * s), ink("#c85a4a"))  # body
    c.drawCircle(x, y - 12 * s, 9 * s, ink("#e8c49a"))                   # head
    c.drawArc(skia.Rect.MakeXYWH(x - 9 * s, y - 20 * s, 18 * s, 18 * s), 200, 140, False,
              ink("#e8b050", stroke=3 * s))                             # kerchief


def pines(c, base, seed, n, col):
    for i in range(n):
        px = (i * 131 + seed * 47) % W
        pine(c, px, base + (i % 3) * 20, 1.4 + (i % 3) * 0.4, col, 0.0)


def s_fence(c, t, T):
    """the fence is made of bones, the house has chicken legs"""
    sky(c, FOREST, 1300)
    moon(c, 300, 250, 58); glow(c, 300, 250, 210, "#aeb9a0", 0.16)
    pines(c, 1120, 3, 7, "#0e1712")
    chicken_house(c, 560, 1320, 1.12, t)
    cobbles(c, 1360, H, "#101a13")
    bonefence(c, 1420, 80, W - 80, 8)
    fog(c, t, 1440, "#14201a", 0.4, 5, 7, tall=1)
    vignette(c, 0.55)


def s_sent(c, t, T):
    """her stepmother sent her into the forest at night"""
    sky(c, FOREST, 1250)
    stars(c, t, 5, 30, 520)
    moon(c, 780, 240, 52); glow(c, 780, 240, 180, "#aeb9a0", 0.14)
    pines(c, 1150, 7, 8, "#0c140f")
    cobbles(c, 1250, H, "#0f1811")
    # stepmother, pointing her away into the dark
    folk(c, 830, GROUND, 1.5, t, 14, age="adult", girl=1, skin="#caa078", hair="#3a2a2a",
         hat="", dress="#5a3a4a", mood="flat", look=(-0.6, 0), left=(-40, 10), right=(-70, -40))
    c.drawLine(760, GROUND - 230, 610, GROUND - 260, ink("#caa078", stroke=10))   # pointing arm
    # Vasilisa, small, heading into the woods with a bundle
    lh, rh = folk(c, 420, GROUND + 20, 1.2, t, 8, age="child", girl=1, skin="#e0b38a",
                  hair="#6a4a2a", hat="hood", hat_col="#c86a4a", dress="#6a7a5a",
                  mood="sad", look=(-0.5, 0.1), stride=0.5, phase=t * 3,
                  left=(-36, 14), right=(44, 20))
    vignette(c, 0.55)


def s_door(c, t, T):
    """the door opened — an old woman, with iron teeth: I smell a girl"""
    sky(c, DEEP, 1250)
    pines(c, 1150, 11, 6, "#0a120d")
    cobbles(c, 1250, H, "#0e1710")
    c.drawRect(skia.Rect.MakeXYWH(120, 720, 300, 560), ink("#160c06"))  # open doorway
    c.drawRect(skia.Rect.MakeXYWH(104, 704, 332, 22), ink("#2a1c12"))
    glow(c, 270, 1000, 200, EMBER, 0.22)
    baba(c, 270, GROUND - 10, 1.9, t, look=(0.4, 0), reach=((-60, -30), (66, 10)))
    # Vasilisa small, before her
    folk(c, 800, GROUND, 1.2, t, 8, age="child", girl=1, skin="#e0b38a", hair="#6a4a2a",
         hat="hood", hat_col="#c86a4a", dress="#6a7a5a", mood="fear", brow=1,
         look=(-0.7, 0), left=(-34, 16), right=(40, 16))
    vignette(c, 0.6)


def s_tasks(c, t, T):
    """clean, cook, sort this mountain of seeds — if you fail, I'll eat you"""
    sky(c, DEEP, 1250)
    glow(c, 540, 1050, 300, EMBER, 0.12)
    cobbles(c, 1250, H, "#120b08")
    candle(c, 90, 1250, t, 1.1)
    # the mountain of seeds
    mp = skia.Path(); mp.moveTo(360, GROUND + 40); mp.lineTo(540, GROUND - 170)
    mp.lineTo(720, GROUND + 40); mp.close()
    c.drawPath(mp, ink("#6a5230"))
    for i in range(90):
        sx = 380 + (i * 53 % 320); sy = GROUND + 30 - (i * 37 % 190) * (1 - abs(sx - 540) / 200)
        c.drawCircle(sx, sy, 3, ink("#caa85a" if i % 2 else "#8a6a3a"))
    baba(c, 840, GROUND, 1.8, t, look=(-0.6, 0), reach=((-70, -50), (40, 20)))
    folk(c, 230, GROUND + 30, 1.0, t, 8, age="child", girl=1, skin="#e0b38a", hair="#6a4a2a",
         hat="hood", hat_col="#c86a4a", dress="#6a7a5a", mood="sad", look=(0.6, 0.2))
    vignette(c, 0.6)


def s_doll(c, t, T):
    """but Vasilisa had a little doll — a gift from her mother, before she died"""
    sky(c, DEEP, 1300)
    glow(c, 300, 500, 260, "#9ab0d0", 0.14)                             # faint mother's memory
    folk(c, 300, 760, 1.4, t, 20, age="adult", girl=1, skin="#caa078", hair="#6a4a3a",
         hat="", dress="#4a5a6a", mood="soft", look=(0.4, 0.4), back=False)
    tint(c, "#0c1016", 0.35)                                            # she is a memory, washed out
    cobbles(c, 1250, H, "#0e1510")
    candle(c, 900, 1250, t, 1.0)
    # Vasilisa cupping the doll close
    lh, rh = folk(c, 560, GROUND, 1.5, t, 8, age="child", girl=1, skin="#e0b38a",
                  hair="#6a4a2a", hat="hood", hat_col="#c86a4a", dress="#6a7a5a",
                  mood="soft", look=(0, 0.3), left=(-30, -30), right=(30, -30))
    little_doll(c, 560, GROUND - 230, 1.6)
    vignette(c, 0.58)


def s_night(c, t, T):
    """and at night, the doll did the work"""
    sky(c, DEEP, 1300)
    cobbles(c, 1250, H, "#0e1510")
    # two sorted heaps, clean-swept floor
    for hx, col in ((360, "#caa85a"), (760, "#8a6a3a")):
        hp = skia.Path(); hp.moveTo(hx - 90, GROUND + 30); hp.lineTo(hx, GROUND - 80)
        hp.lineTo(hx + 90, GROUND + 30); hp.close()
        c.drawPath(hp, ink(col))
        for i in range(30):
            c.drawCircle(hx - 70 + (i * 37 % 140), GROUND + 20 - (i * 29 % 90), 3, ink(light(col, 0.1)))
    glow(c, 560, GROUND - 120, 120, "#ffe09a", 0.4)
    little_doll(c, 560, GROUND - 80, 2.0)                               # the doll, busy and bright
    for k in range(6):                                                  # seeds flying to their piles
        a = k * 1.1 + t * 4
        c.drawCircle(560 + 120 * math.cos(a), GROUND - 140 + 40 * math.sin(a), 3,
                     ink("#e8c46a", a=0.8))
    vignette(c, 0.58)


def s_skull(c, t, T):
    """Baba Yaga gave her a light — a skull with burning eyes"""
    sky(c, DEEP, 1250)
    pines(c, 1150, 4, 6, "#0a120d")
    cobbles(c, 1250, H, "#0e1510")
    glow(c, 560, 1080, 240, EMBER, 0.2)
    baba(c, 300, GROUND, 1.8, t, look=(0.5, 0), reach=((-50, 10), (80, -120)))
    # the skull lantern on a staff, handed across
    sx_, sy_ = 560, GROUND - 300
    c.drawLine(470, GROUND - 260, sx_, sy_ + 40, ink("#5a4a32", stroke=7))  # staff
    skull(c, sx_, sy_, 46, eyecol="#ff5a2a")
    glow(c, sx_, sy_, 150, "#ff5a2a", 0.4)
    folk(c, 820, GROUND, 1.3, t, 8, age="child", girl=1, skin="#e0b38a", hair="#6a4a2a",
         hat="hood", hat_col="#c86a4a", dress="#6a7a5a", mood="flat", look=(-0.6, -0.1),
         left=(-36, 16), right=(-70, -40))
    vignette(c, 0.58)


def s_home(c, t, T):
    """she took it home — it looked at the stepmother"""
    sky(c, DEEP, 1250)
    house(c, 300, 1250, 420, 360, "#3a3330", "#241c18", 5, t, lit=0)
    cobbles(c, 1250, H, "#14100c")
    # Vasilisa holding up the skull lantern
    folk(c, 760, GROUND, 1.3, t, 8, age="child", girl=1, skin="#e0b38a", hair="#6a4a2a",
         hat="hood", hat_col="#c86a4a", dress="#6a7a5a", mood="flat", look=(-0.6, 0),
         left=(-40, 10), right=(-74, -120))
    sx_, sy_ = 640, GROUND - 320
    c.drawLine(690, GROUND - 260, sx_, sy_, ink("#5a4a32", stroke=7))
    skull(c, sx_, sy_, 44, eyecol="#ff4a1a")
    # the glare reaching the stepmother
    beam = skia.Path(); beam.moveTo(sx_ - 20, sy_); beam.lineTo(360, 1120)
    beam.lineTo(360, 1320); beam.lineTo(sx_ - 6, sy_ + 30); beam.close()
    c.drawPath(beam, ink("#ff6a2a", a=0.22))
    folk(c, 360, GROUND, 1.4, t, 14, age="adult", girl=1, skin="#d8a070", hair="#3a2a2a",
         hat="", dress="#5a3a4a", mood="fear", brow=1, lean=0.3, look=(0.7, 0),
         left=(-60, -40), right=(-30, -60))
    glow(c, 360, 1300, 160, "#ff6a2a", 0.3)
    vignette(c, 0.58)


def s_ash(c, t, T):
    """and in the morning, there was only ash"""
    sky(c, ["#2a2630", "#4a4052", "#caa07a"], 1250)                     # cold dawn
    house(c, 300, 1250, 420, 360, "#4a4340", "#2c2420", 5, t, lit=0)
    cobbles(c, 1250, H, "#3a322c")
    # a pile of ash where she stood
    ap = skia.Path(); ap.moveTo(280, GROUND + 40); ap.quadTo(380, GROUND - 60, 480, GROUND + 40)
    ap.close(); c.drawPath(ap, ink("#8a847e"))
    for i in range(24):
        c.drawCircle(300 + (i * 41 % 170), GROUND + 30 - (i * 23 % 70), 3, ink("#a49e96", a=0.7))
    smoke(c, 380, GROUND - 30, t, "#9a948c", 0.4, 1.4)
    # the skull lantern resting beside it, eyes dim now
    c.drawLine(640, GROUND - 120, 660, GROUND + 20, ink("#5a4a32", stroke=7))
    skull(c, 640, GROUND - 150, 40, glowing=False)
    folk(c, 840, GROUND, 1.3, t, 8, age="child", girl=1, skin="#e0b38a", hair="#6a4a2a",
         hat="hood", hat_col="#c86a4a", dress="#6a7a5a", mood="flat", look=(-0.6, 0.1))
    vignette(c, 0.5)


FILM = [(s_fence, 7.5), (s_sent, 9.5), (s_door, 7.9), (s_tasks, 8.8), (s_doll, 7.1),
        (s_night, 3.8), (s_skull, 7.0), (s_home, 4.9), (s_ash, 3.7)]
BLACK = {0: (0.9, 0), 8: (0, 0.9)}

if __name__ == "__main__":
    run(FILM, BLACK, __file__)
