"""The Dead Man on the Roof — the draugr Glam (100 Myths #26, Iceland).
Silent paper-puppet film — voiced separately. From Grettir's Saga.

python dead_roof.py OUT.mp4            the whole film
python dead_roof.py OUT.jpg --stills   a contact sheet of every shot
"""
import math
from paper_film import cue, run
from paper_kit import *

COLD = ["#0e1320", "#1a2436", "#32465f"]
DEEP = ["#080b12", "#10151f", "#1c2634"]
SNOW = "#dbe3ee"
CORPSE = "#8a9a9c"
GROUND = 1600


def snowfall(c, t, n=80, seed=4, speed=70):
    for i in range(n):
        bx = (i * 97 + seed * 41) % W
        by = ((i * 53 + seed * 29) + t * speed) % (H + 40)
        rr = 1.4 + (i % 3) * 0.9
        c.drawCircle(bx + 16 * math.sin(t * 0.8 + i), by, rr, ink("#e8eef6", a=0.65))


def turf_house(c, x, base, w, h, lit=True, cracked=0.0):
    c.drawRect(skia.Rect.MakeXYWH(x - w / 2, base - h, w, h), ink("#34322c"))      # stone wall
    for by in range(int(base - h) + 14, int(base), 26):                           # stone courses
        c.drawLine(x - w / 2, by, x + w / 2, by, ink("#26241f", stroke=2))
    rp = skia.Path(); rp.moveTo(x - w / 2 - 18, base - h)
    rp.lineTo(x, base - h - 66); rp.lineTo(x + w / 2 + 18, base - h); rp.close()
    c.drawPath(rp, ink("#38462c"))                                                # turf roof
    sp = skia.Path(); sp.moveTo(x - w / 2 - 18, base - h)
    sp.lineTo(x, base - h - 66); sp.lineTo(x + w / 2 + 18, base - h)
    c.drawPath(sp, ink(SNOW, stroke=7))                                           # snow on ridge
    c.drawRect(skia.Rect.MakeXYWH(x - 26, base - 90, 52, 90), ink("#201810"))     # door
    if lit:
        c.drawRect(skia.Rect.MakeXYWH(x + w / 4 - 16, base - h + 40, 32, 34), ink("#e0b050", a=0.9))
        glow(c, x + w / 4, base - h + 57, 60, "#e0b050", 0.28)
    if cracked:
        c.drawLine(x - 10, base - h, x + 30, base - 30, ink("#120f0a", stroke=5))
        c.drawLine(x + 30, base - 30, x + 12, base, ink("#120f0a", stroke=5))


def cairn(c, x, base, s=1.0):
    for dx, dy, r in [(-32, 0, 27), (30, 0, 25), (0, -2, 30), (-16, -42, 21),
                      (18, -44, 19), (0, -64, 17)]:
        c.drawCircle(x + dx * s, base + dy * s, r * s, ink("#6a665f"))
        c.drawCircle(x + dx * s, base + dy * s, r * s, ink("#484440", stroke=2))


def draugr(c, x, y, s, t, lean=0.0, arms=None, eyes=True):
    lh, rh = (arms or ((-52, 14), (56, 14)))
    folk(c, x, y, s, t, 5, age="adult", skin=CORPSE, hair="#1c2024", hat="",
         cloth="#2a3138", wide=1.2, mood="flat", look=(0, 0), beard=1,
         lean=lean, left=lh, right=rh)
    if eyes:
        hx, hy = x, y - 300 * s
        for sx in (-1, 1):
            glow(c, hx + sx * 22 * s, hy - 2 * s, 28 * s, "#bfe8ff", 0.42)
            c.drawCircle(hx + sx * 22 * s, hy - 2 * s, 12 * s, ink("#0a0e12"))
            c.drawCircle(hx + sx * 22 * s, hy - 2 * s, 6 * s, ink("#e4f6ff"))
    return lh, rh


def s_roof(c, t, T):
    """something was sitting on the roof, kicking the walls with its heels"""
    sky(c, COLD, 1250)
    stars(c, t, 2, 40, 500)
    moon(c, 300, 260, 62); glow(c, 300, 260, 220, "#9ab4d8", 0.18)
    hills(c, 1260, 70, "#141c2a", 7, 90)
    snowfall(c, t)
    base = 1560
    turf_house(c, 560, base, 360, 300, lit=True)
    kick = 26 * math.sin(t * 5)                                          # heels kicking
    draugr(c, 560, base - 300 - 6, 1.25, t, arms=((-46, 90 + kick), (52, 90 - kick)))
    vignette(c, 0.5)


def s_glam(c, t, T):
    """a shepherd named Glam died in the snow at Christmas"""
    sky(c, COLD, 1300)
    stars(c, t, 7, 50, 560)
    c.drawCircle(300, 250, 10, ink("#ffe8a0")); glow(c, 300, 250, 60, "#ffe8a0", 0.4)  # christmas star
    hills(c, 1250, 120, "#e4ecf4", 6, 120)                               # snow field
    hills(c, 1340, 70, "#c4d0de", 5, 90)
    # distant church
    c.drawRect(skia.Rect.MakeXYWH(820, 1120, 90, 120), ink("#2a2e38"))
    cp = skia.Path(); cp.moveTo(815, 1120); cp.lineTo(865, 1060); cp.lineTo(915, 1120); cp.close()
    c.drawPath(cp, ink("#22262e"))
    c.drawLine(865, 1060, 865, 1030, ink("#2a2e38", stroke=5))
    c.drawLine(852, 1044, 878, 1044, ink("#2a2e38", stroke=5))           # cross
    snowfall(c, t, n=60)
    # Glam, pale, collapsing in the snow with his crook
    lh, rh = draugr(c, 430, GROUND + 40, 1.5, t, lean=0.4,
                    arms=((-60, 20), (54, -10)), eyes=False)
    c.drawLine(rh[0], rh[1], rh[0] + 20, rh[1] + 230, ink("#5a4a32", stroke=7))  # shepherd's crook
    vignette(c, 0.5)


def s_bury(c, t, T):
    """too heavy to move — so they buried him where he lay"""
    sky(c, COLD, 1300)
    hills(c, 1300, 80, "#dbe6f0", 6, 110)
    snowfall(c, t, n=55)
    # two villagers standing over the body, looking down, somber
    folk(c, 300, 1500, 1.15, t, 11, age="adult", skin="#caa078", hair="#3a2a1a",
         hat="", cloth="#5a4a38", mood="flat", look=(0.3, 0.6), left=(-42, 20), right=(50, 20))
    folk(c, 820, 1500, 1.15, t, 12, age="adult", skin="#b89068", hair="#2a1c12",
         hat="", cloth="#4a5a42", mood="flat", look=(-0.3, 0.6), left=(-50, 20), right=(42, 20))
    cairn(c, 560, 1486, 0.72)                                            # grave cairn rising behind
    # the heavy wrapped body, dark against the snow, in front
    by = 1576
    sh = skia.Path(); sh.moveTo(332, by)
    sh.quadTo(332, by - 48, 404, by - 46); sh.lineTo(724, by - 32)
    sh.quadTo(766, by - 28, 764, by); sh.quadTo(766, by + 28, 724, by + 32)
    sh.lineTo(404, by + 46); sh.quadTo(332, by + 48, 332, by); sh.close()
    c.drawPath(sh, ink("#2c2a25")); c.drawPath(sh, ink("#47433b", stroke=3))
    c.drawCircle(398, by, 42, ink("#35322a"))                           # head end
    for bx in (500, 590, 680):
        c.drawLine(bx, by - 42, bx, by + 42, ink("#171510", stroke=5))  # rope bindings
    vignette(c, 0.5)


def s_return(c, t, T):
    """he didn't stay there"""
    sky(c, DEEP, 1300)
    moon(c, 760, 300, 64); glow(c, 760, 300, 220, "#9ab4d8", 0.18)
    hills(c, 1260, 80, "#0f1622", 6, 100)
    snowfall(c, t, n=50)
    cairn(c, 360, GROUND + 60, 1.0)                                      # the empty grave
    rise = 40 * (0.5 + 0.5 * math.sin(t * 0.8))
    draugr(c, 620, GROUND + 80 - rise, 1.7, t, lean=0.1)                 # rising from it
    fog(c, t, 1420, "#141c26", 0.5, 4, 5, tall=1)
    vignette(c, 0.55)


def s_haunt(c, t, T):
    """night after night he came back, breaking houses and riding the roofs"""
    sky(c, DEEP, 1250)
    moon(c, 300, 230, 58); glow(c, 300, 230, 200, "#9ab4d8", 0.16)
    hills(c, 1270, 70, "#0d141f", 6, 90)
    snowfall(c, t, n=60)
    turf_house(c, 230, 1580, 260, 220, lit=False, cracked=1)
    turf_house(c, 820, 1580, 260, 220, lit=True)
    base = 1580
    sway = 30 * math.sin(t * 2)
    draugr(c, 230 + sway, base - 220 - 4, 1.3, t, lean=0.15,             # riding the roof
           arms=((-60, -40), (60, 60)))
    for i in range(2):                                                    # villagers cowering in the lit door
        folk(c, 806 + i * 28, 1578, 0.5, t, 30 + i, age="child", skin="#caa078",
             hair="#2a1c12", hat="", cloth="#5a4a58", mood="sad", look=(-0.6, 0))
    vignette(c, 0.55)


def s_wait(c, t, T):
    """then Grettir waited for him, in the dark, under a cloak"""
    sky(c, DEEP, 1250)
    c.drawRect(skia.Rect.MakeXYWH(0, 1250, W, H - 1250), ink("#120f0c"))  # dim interior floor
    c.drawRect(skia.Rect.MakeXYWH(120, 760, 80, 490), ink("#1a1510"))     # doorway
    glow(c, 160, 1000, 120, "#3a4a6a", 0.2)                               # cold light from door
    candle(c, 880, 1250, t, 1.1)
    # Grettir, hunched under a cloak, waiting — only a faint watchful face
    cloak = skia.Path()
    cx, cy = 540, GROUND
    cloak.moveTo(cx - 140, cy); cloak.quadTo(cx, cy - 360, cx + 140, cy)
    cloak.lineTo(cx + 150, cy + 20); cloak.lineTo(cx - 150, cy + 20); cloak.close()
    c.drawPath(cloak, ink("#24282e"))
    c.drawCircle(cx, cy - 250, 52, ink("#1a1d22"))                        # hood shadow
    for sx in (-1, 1):                                                    # watchful eyes
        c.drawCircle(cx + sx * 16, cy - 252, 6, ink("#cdd8e4"))
    vignette(c, 0.6)


def s_fight(c, t, T):
    """they fought until the house was falling down — and Grettir saw his eyes"""
    sky(c, DEEP, 1250)
    # broken wall with moon breaking through
    c.drawRect(skia.Rect.MakeXYWH(0, 760, W, 30), ink("#1a1510"))
    for k in range(6):                                                    # falling beams
        a = k * 1.1
        x0 = 120 + k * 150
        c.drawLine(x0, 780, x0 + 40 * math.sin(t + a), 1040 + 30 * k % 120,
                   ink("#2a2018", stroke=12))
    moon(c, 820, 360, 70); glow(c, 820, 360, 260, "#cfe0ff", 0.3)        # moon came out
    c.drawRect(skia.Rect.MakeXYWH(0, 1250, W, H - 1250), ink("#100d0a"))
    shake = 12 * math.sin(t * 9)
    # Grettir grappling the draugr
    draugr(c, 660 + shake, GROUND + 20, 1.8, t, lean=-0.3,
           arms=((-90, -60), (80, -40)))
    folk(c, 400 - shake, GROUND, 1.7, t, 2, age="adult", skin="#caa078",
         hair="#6a4a2a", hat="", cloth="#7a3a2a", beard=1, mood="brave", brow=1,
         lean=0.35, look=(0.7, -0.1), left=(90, -70), right=(70, -50))
    vignette(c, 0.55)


def s_curse(c, t, T):
    """Glam cursed him: you will always see these eyes"""
    sky(c, DEEP, 1300)
    moon(c, 540, 300, 66); glow(c, 540, 300, 260, "#cfe0ff", 0.26)
    hills(c, 1300, 60, "#0d141f", 5, 90)
    # Glam fallen, eyes blazing up out of the dark
    glow(c, 440, 1340, 300, "#bfe8ff", 0.2)
    for sx in (396, 484):
        glow(c, sx, 1320, 46, "#bfe8ff", 0.5)
        c.drawCircle(sx, 1320, 17, ink("#0a0e12")); c.drawCircle(sx, 1320, 9, ink("#e4f6ff"))
    # Grettir recoiling
    folk(c, 760, GROUND, 1.6, t, 2, age="adult", skin="#c2a078", hair="#6a4a2a",
         hat="", cloth="#7a3a2a", beard=1, mood="fear", brow=1, lean=0.4,
         look=(-0.7, 0.2), left=(-70, -30), right=(-40, -60))
    vignette(c, 0.6)


def s_afraid(c, t, T):
    """the strongest man in Iceland was afraid of the dark, until the day he died"""
    sky(c, DEEP, 1400)
    # pairs of glowing eyes floating in the black around him
    for i, (ex, ey) in enumerate([(200, 520), (880, 620), (300, 980), (800, 1020), (540, 420)]):
        fl = 0.3 + 0.25 * math.sin(t * 1.5 + i)
        for sx in (-1, 1):
            glow(c, ex + sx * 20, ey, 22, "#bfe8ff", fl)
            c.drawCircle(ex + sx * 20, ey, 9, ink("#0a0e12"))
            c.drawCircle(ex + sx * 20, ey, 5, ink("#dff4ff"))
    candle(c, 300, GROUND, t, 1.0)
    # Grettir, alone, hunched, watching the dark
    folk(c, 560, GROUND, 1.7, t, 2, age="adult", skin="#bfa078", hair="#6a4a2a",
         hat="", cloth="#5a4a42", beard=1, mood="sad", brow=1, lean=0.1,
         look=(-0.4, -0.2), left=(-46, 20), right=(50, 10))
    vignette(c, 0.62)


FILM = [(s_roof, 6.7), (s_glam, 7.1), (s_bury, 7.0), (s_return, 2.4), (s_haunt, 6.3),
        (s_wait, 6.6), (s_fight, 8.8), (s_curse, 6.7), (s_afraid, 7.5)]
BLACK = {0: (0.9, 0), 8: (0, 1.0)}

if __name__ == "__main__":
    run(FILM, BLACK, __file__)
