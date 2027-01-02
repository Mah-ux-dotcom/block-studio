"""Medusa (100 Myths #1, Greece). Silent paper-puppet film — voiced separately.

python medusa.py OUT.mp4            the whole film
python medusa.py OUT.jpg --stills   a contact sheet of every shot
"""
from paper_film import cue, run
from paper_kit import *

DUSK = ["#241a34", "#4a3a56", "#caa06a"]
GARDEN = ["#100e18", "#201b2e", "#38304a"]
STONE = "#9a96a2"
GROUND = 1600


def column(c, x, base, h, w=46, col="#d8cdb4"):
    c.drawRect(skia.Rect.MakeXYWH(x - w / 2, base - h, w, h), ink(col))
    for fl in range(3):
        c.drawLine(x - w / 4 + fl * w / 4, base - h + 20, x - w / 4 + fl * w / 4, base - 16, ink(dark(col, 0.12), stroke=3))
    c.drawRect(skia.Rect.MakeXYWH(x - w / 2 - 10, base - h, w + 20, 20), ink(light(col, 0.12)))   # capital
    c.drawRect(skia.Rect.MakeXYWH(x - w / 2 - 10, base - 16, w + 20, 16), ink(dark(col, 0.12)))   # base


def temple(c, base, col="#d8cdb4", n=5, lit=1.0):
    c.drawRect(skia.Rect.MakeXYWH(0, base, W, H - base), ink(dark(col, 0.3)))     # floor
    c.drawRect(skia.Rect.MakeXYWH(0, base, W, 10), ink(col))
    for i in range(n):
        column(c, 90 + i * (W - 180) / (n - 1), base, 620, 46, col)
    c.drawRect(skia.Rect.MakeXYWH(0, base - 700, W, 80), ink(col))                # pediment beam
    c.drawRect(skia.Rect.MakeXYWH(0, base - 700, W, 80), ink(dark(col, 0.2), stroke=4))


def snakehair(c, hx, hy, s, t, col="#3a5e3c"):
    r = random.Random(5)
    for i in range(9):
        ang = -math.pi / 2 + (i - 4) / 4 * 1.25
        L = 80 * s * (0.8 + 0.3 * r.random())
        wob = math.sin(t * 3 + i) * 12 * s
        ex = hx + math.cos(ang) * L + wob * 1.4
        ey = hy + math.sin(ang) * L
        p = skia.Path(); p.moveTo(hx, hy)
        p.quadTo(hx + math.cos(ang) * L * 0.5 + wob, hy + math.sin(ang) * L * 0.5, ex, ey)
        c.drawPath(p, ink(col, stroke=9 * s))
        c.drawCircle(ex, ey, 8 * s, ink(col))
        c.drawCircle(ex + 3 * s, ey - 2 * s, 2.4 * s, ink("#e8d020"))


def statue(c, x, y, s, seed, raised=0.0):
    """a man turned to stone, frozen mid-flinch"""
    folk(c, x, y, s, 0.0, seed, age="adult", skin=STONE, hair="#7a7682", beard=(seed % 2 == 0),
         cloth=mix("#8a8692", "#6e6a78", (seed % 5) / 5), dress="robe", mood="open", trance=1,
         shut=0.2, brow=-0.4, look=(math.sin(seed), -0.2),
         left=(-34, -30 - 40 * raised), right=(40, -30 - 40 * raised))


def medusa(c, x, y, s, t, cursed=True, look=(0.0, 0), mood="flat"):
    hand = folk(c, x, y, s, t, 1, age="adult", girl=True,
                skin="#bcc8ae" if cursed else "#e6c6a0", hair="#3a5e3c" if cursed else "#241814",
                cloth="#5a2a3a", dress="robe", mood=mood, brow=-0.3 if cursed else 0.1,
                trance=0.6 if cursed else 0.0, look=look, elbow=1, left=(-28, 22), right=(34, 22))
    if cursed:
        snakehair(c, x, y - 300 * s, s, t)
        glow(c, x, y - 250 * s, 120 * s, "#c8e86a", 0.3)
    return hand


# ---------------------------------------------------------------- scenes
def s_stone(c, t, T):
    """FRONT CUT: a garden of stone men, and a shape moving among them"""
    sky(c, GARDEN, 1200)
    stars(c, t, 5, 30, 500); moon(c, 840, 250, 58)
    fog(c, t, 1180, "#2a2440", 0.4, 7, 2, tall=70)
    for i, (sx, ss) in enumerate([(170, 1.0), (430, 1.15), (900, 1.05), (1010, 0.9)]):
        statue(c, sx, GROUND, ss, 10 + i, raised=0.8)
    cobbles(c, 1200, H, "#1a1626")
    # Medusa between them, half in shadow
    medusa(c, 640, GROUND, 1.25, t, look=(-0.4, 0), mood="flat")
    vignette(c, 0.6)


def s_how(c, t, T):
    """nobody tells you how she got that way"""
    sky(c, GARDEN, 1250)
    moon(c, 540, 300, 80); glow(c, 540, 300, 300, "#8a96c8", 0.2)
    fog(c, t, 1100, "#241f36", 0.5, 8, 4, tall=120)
    for i, sx in enumerate((120, 380, 700, 960)):
        statue(c, sx, GROUND + (i % 2) * 40, 0.9, 20 + i, raised=0.6)
    cobbles(c, 1250, H, "#161320")
    vignette(c, 0.65)


def s_temple(c, t, T):
    """once a beautiful young priestess in Athena's temple"""
    sky(c, DUSK, 1150)
    temple(c, 1150, "#e0d4ba", 5, 1.0)
    glow(c, 540, 700, 420, "#ffdca0", 0.3)
    candle(c, 300, 1150, 1.2); glow(c, 300, 980, 260, "#ffcf7a", 0.3)   # the temple flame
    # young Medusa, tending the flame
    medusa(c, 600, GROUND, 1.5, t, cursed=False, look=(-0.6, 0.1), mood="smile")
    vignette(c, 0.45)


def s_wronged(c, t, T):
    """the sea god hurt her; Athena punished HER, not him"""
    sky(c, ["#101c34", "#1e3350", "#3a5a6a"], 1150)
    temple(c, 1150, "#b8b0a0", 5, 0.6)
    # the sea god, a towering wave-figure looming at the left
    folk(c, 180, 1150, 2.1, t, 9, age="adult", skin="#8fc8c0", hair="#1e5a66", beard=True,
         cloth="#1a6a76", dress="robe", wide=1.2, mood="flat", brow=-0.6, look=(0.7, 0),
         left=(-40, -20), right=(50, -20))
    glow(c, 180, 900, 300, "#3a6a8a", 0.25)
    # Athena, tall with helmet and spear, pointing the blame at Medusa
    folk(c, 900, GROUND, 1.6, t, 3, age="adult", girl=True, skin="#e0c49a", hair="#3a2a20",
         hat="cap", cloth="#b8962a", dress="robe", mood="flat", brow=-0.7, look=(-0.8, 0),
         elbow=1, left=(-30, 20), right=(-50, 10))
    c.drawLine(820, 1420, 900, 1160, ink("#c8a84a", stroke=7))          # her spear
    # Medusa, kneeling, wronged
    medusa(c, 600, GROUND + 40, 1.2, t, cursed=False, look=(0.3, 0.4), mood="flat")
    vignette(c, 0.55)


def s_curse(c, t, T):
    """her hair became snakes; her eyes, a curse; alone in a garden of stone"""
    sky(c, GARDEN, 1200)
    moon(c, 840, 240, 54)
    for i, sx in enumerate((160, 980)):
        statue(c, sx, GROUND, 1.0, 30 + i, raised=0.7)
    cobbles(c, 1200, H, "#181422")
    medusa(c, 560, GROUND, 1.9, t, look=(0.1, -0.1), mood="open")       # full reveal, snakes out
    glow(c, 560, 1250, 420, "#9ad05a", 0.18)
    vignette(c, 0.55)


def s_perseus(c, t, T):
    """then came Perseus, winged sandals, a shield like a mirror"""
    sky(c, ["#1a1630", "#322a4a", "#6a5a6a"], 1250)
    for i, sx in enumerate((140, 940)):
        statue(c, sx, GROUND, 0.9, 40 + i, raised=0.5)
    cobbles(c, 1250, H, "#1c1828")
    # Perseus, sword in hand, round mirror-shield on the other arm
    sh = folk(c, 560, GROUND, 1.6, t, 7, age="adult", skin="#c89a6a", hair="#2a1c14",
              cloth="#8a3a3a", dress="coat", mood="flat", brow=-0.3, look=(0.4, 0), elbow=1,
              left=(-40, 10), right=(46, -4))
    c.drawCircle(sh[0][0], sh[0][1], 58, ink("#cfd8e8")); c.drawCircle(sh[0][0], sh[0][1], 58, ink("#8a98b0", stroke=8))  # shield
    c.drawLine(sh[1][0], sh[1][1], sh[1][0] + 20, sh[1][1] - 150, ink("#d8dce8", stroke=9))   # sword
    # winged sandals
    for fx in (sh[1][0] - 150, sh[1][0] - 80):
        c.drawPath(_wing(fx, GROUND - 10), ink("#eae4d0"))
    vignette(c, 0.5)


def _wing(x, y):
    p = skia.Path(); p.moveTo(x, y); p.quadTo(x - 40, y - 30, x - 70, y - 6); p.quadTo(x - 36, y + 6, x, y); p.close()
    return p


def s_reflect(c, t, T):
    """he never looked at her — only at her reflection"""
    sky(c, ["#161226", "#2a2340", "#4a3e5a"], 1250)
    cobbles(c, 1250, H, "#171320")
    # Medusa at the right, turned away slightly
    medusa(c, 840, GROUND, 1.5, t, look=(-0.7, 0), mood="open")
    # Perseus, face turned AWAY, holding the mirror up to see her safely
    sh = folk(c, 360, GROUND, 1.55, t, 7, age="adult", skin="#c89a6a", hair="#2a1c14",
              cloth="#8a3a3a", dress="coat", mood="flat", brow=-0.4, look=(-0.9, 0), elbow=1,
              left=(-42, -40), right=(46, 0))
    # the mirror-shield, with a tiny Medusa reflected inside it
    mx, my = sh[0][0], sh[0][1] - 20
    c.drawCircle(mx, my, 70, ink("#d4ddec")); c.drawCircle(mx, my, 70, ink("#8a98b0", stroke=8))
    c.save(); p = skia.Path(); p.addCircle(mx, my, 62); c.clipPath(p, doAntiAlias=True)
    medusa(c, mx, my + 120, 0.34, t, look=(0, -0.2), mood="open")
    c.restore()
    vignette(c, 0.5)


def s_swing(c, t, T):
    """one swing — and it was over"""
    sky(c, ["#20101c", "#3a1a26", "#6a2a34"], 1250)
    sw = ramp(t, cue(1, T * 0.45), cue(1, T * 0.45) + 0.25)
    cobbles(c, 1250, H, "#1a0e14")
    # Perseus mid-swing
    folk(c, 420, GROUND, 1.6, t, 7, age="adult", skin="#c89a6a", hair="#2a1c14",
         cloth="#8a3a3a", dress="coat", mood="open", brow=-0.6, look=(0.6, 0),
         elbow=1, left=(-40, -50), right=(lerp(40, 70, sw), lerp(-60, 30, sw)))
    # the stroke of the blade as a bright arc
    arc = skia.Path(); arc.addArc(skia.Rect.MakeXYWH(470, 1150, 260, 260), -60 + 120 * sw, 60)
    c.drawPath(arc, ink("#f0eae0", stroke=10, blur=4))
    glow(c, 720, 1280, 260, "#d85a4a", 0.3 * sw)
    tint(c, "#4a1016", 0.25 * sw)
    vignette(c, 0.6)


def s_eyes(c, t, T):
    """even after, her eyes still worked — be careful which monster you laugh at"""
    sky(c, GARDEN, 1250)
    moon(c, 540, 300, 70); glow(c, 540, 300, 300, "#9aa8d8", 0.2)
    cobbles(c, 1250, H, "#151220")
    # one last close gaze — her eyes, still glowing, held in frame
    glow(c, 540, 820, 360, "#9ad05a", 0.25)
    medusa(c, 540, GROUND + 260, 2.6, t, look=(0.0, -0.05), mood="flat")
    for sx in (470, 610):                                              # the eyes, still burning
        c.drawCircle(sx, 560, 30, ink("#0a0a10")); c.drawCircle(sx, 560, 20, ink("#c8e86a"))
        c.drawCircle(sx, 560, 9, ink("#0a0a10"))
    vignette(c, 0.55)


FILM = [(s_stone, 5), (s_how, 4), (s_temple, 6), (s_wronged, 7), (s_curse, 6),
        (s_perseus, 6), (s_reflect, 6), (s_swing, 5), (s_eyes, 6)]
BLACK = {0: (0.8, 0), 1: (0, 0.4), 2: (0.4, 0), 8: (0, 0.8)}

if __name__ == "__main__":
    run(FILM, BLACK, __file__)
