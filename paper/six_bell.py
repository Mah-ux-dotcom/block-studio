"""The Six O'Clock Bell (In This Town). Silent paper-puppet film; the voice is recorded over it.

python six_bell.py OUT.mp4            the whole film
python six_bell.py OUT.jpg --stills   two pictures of every shot
"""
from paper_film import cue, run
from paper_kit import *

DUSK = ["#1a1640", "#3a2a60", "#9a4a5a", "#d89a5a"]
NIGHT = ["#090c28", "#171d4a", "#343a66"]
GROUND = 1660


# ---------------------------------------------------------------- town pieces
def townrow(c, t, lit=0.55, scroll=0.0, y=1230, seed=7):
    """a row of walled-town houses behind the street"""
    c.save(); c.translate(-scroll, 0)
    r = random.Random(seed)
    x, i = -320, 0
    while x < W + 320:
        w, h = r.choice([250, 290, 330]), r.choice([430, 520, 580])
        house(c, x, y, w, h, r.choice(["#d9c39a", "#c7b38a", "#b8a890", "#cbb38c"]),
              r.choice(["#6a4a38", "#5a3f4a", "#49426a"]), 20 + i, t, lit)
        x += w + 22; i += 1
    c.restore()


def wall(c, y=1500, col="#241f33"):
    """the town wall, with crenellations along the top"""
    c.drawRect(skia.Rect(0, y, W, H), ink(col))
    c.drawRect(skia.Rect.MakeXYWH(0, y, W, 26), ink(light(col, 0.15)))
    for x in range(-20, W + 40, 120):
        c.drawRect(skia.Rect.MakeXYWH(x, y - 34, 70, 34), ink(col))
        c.drawRect(skia.Rect.MakeXYWH(x, y - 34, 70, 10), ink(light(col, 0.12)))


def tower(c, x, base, s=1.0, lit=1.0, bell=1.0, swing=0.0):
    """a stone bell-tower with an arched belfry and a hanging bell"""
    w, h = 150 * s, 520 * s
    stone, edge = "#5a5466", "#6d6678"
    c.drawRect(skia.Rect.MakeXYWH(x - w / 2, base - h, w, h), ink(stone))
    c.drawRect(skia.Rect.MakeXYWH(x - w / 2, base - h, 16 * s, h), ink(edge))
    for by in range(int(base - h + 40), int(base), 54):          # courses
        c.drawLine(x - w / 2, by, x + w / 2, by, ink(dark(stone, 0.3), stroke=2))
    # belfry arch
    top = base - h
    arch = skia.Path(); arch.moveTo(x - w / 2 + 20, top + 150); arch.lineTo(x - w / 2 + 20, top + 70)
    arch.quadTo(x, top + 6, x + w / 2 - 20, top + 70); arch.lineTo(x + w / 2 - 20, top + 150); arch.close()
    c.drawPath(arch, ink("#140f1e"))
    # the bell inside, on a beam
    c.drawLine(x - 54 * s, top + 60, x + 54 * s, top + 60, ink("#2a1c12", stroke=10 * s))
    bx = x + swing
    b = skia.Path(); b.moveTo(bx - 40 * s, top + 70); b.quadTo(bx - 46 * s, top + 150, bx - 30 * s, top + 168)
    b.lineTo(bx + 30 * s, top + 168); b.quadTo(bx + 46 * s, top + 150, bx + 40 * s, top + 70); b.close()
    c.drawPath(b, ink(mix("#caa23c", "#8a6a20", 1 - bell)))
    c.drawCircle(bx, top + 180, 9 * s, ink("#6a4a18"))
    # a little roof
    rf = skia.Path(); rf.moveTo(x - w / 2 - 18, top + 4); rf.lineTo(x, top - 92 * s); rf.lineTo(x + w / 2 + 18, top + 4); rf.close()
    c.drawPath(rf, ink("#4a3348"))


def phones(c, hx, hy, s=1.0, on=1.0, col="#26262e"):
    """headphones over a head centred at (hx, hy): a band and two ear-cups"""
    band = skia.Path(); band.moveTo(hx - 46 * s, hy + 6); band.quadTo(hx, hy - 62 * s, hx + 46 * s, hy + 6)
    c.drawPath(band, ink(col, stroke=13 * s))
    for sx in (-1, 1):
        c.drawCircle(hx + sx * 46 * s, hy + 18 * s, 15 * s, ink(col))
        c.drawCircle(hx + sx * 46 * s, hy + 18 * s, 7 * s, ink(light(col, 0.25) if on else dark(col)))


def dusk_sky(c, t, k=0.0, moony=1.0):
    """dusk fading toward night as k goes 0->1"""
    sky(c, [mix(a, b, k) for a, b in zip(DUSK, NIGHT + ["#343a66"])][:3] or DUSK, 1200)
    if k > 0.3:
        stars(c, t, 5, int(90 * k), 760)
    moon(c, 820, 250, 70 * moony)


# ---------------------------------------------------------------- scenes
def s_city(c, t, T):
    """FRONT CUT of the whole town at dusk; lamps flicker on window by window"""
    sky(c, ["#2a1a46", "#7a3a5c", "#d0864a", "#f2c66e"], 1250)    # warm dusk
    clouds(c, t, "#d08a74", 300, 5, 3, 0.45, speed=6)
    moon(c, 890, 220, 52)
    townrow(c, t, lit=0.7, y=1250)                                # the town, bases on the horizon
    tower(c, 300, 1250, 1.45, bell=1)                             # bell-tower rising above the roofs
    cobbles(c, 1250, H, "#39354a")
    for i, lx in enumerate((170, 560, 940)):                      # street lamps warming up
        lantern(c, lx, 1210, t, 0.95, on=ramp(t, 1.0 + i * 0.5, 1.6 + i * 0.5))
    vignette(c, 0.42)


def s_lock(c, t, T):
    """Kojo turns the key in the kitchen door; through the window Mina lays the table"""
    dusk_sky(c, t, 0.45)
    townrow(c, t, 0.4, y=1180)
    wall(c, 1420)
    # the house front
    house(c, 150, 1180, 520, 620, "#cbb38c", "#5a3f4a", 3, t, 0.9, front=True)
    window(c, 300, 1230, 150, 150, lit=1.0, frame="#3a2418")
    # Mina inside, setting spoons (background, contextual)
    folk(c, 375, 1420, 0.7, t, 31, mood="smile", girl=True, hair="#2a1c1c", look=(-0.3, 0.3),
         left=(-30, 40 + 8 * math.sin(t * 3)), right=(34, 44))
    door(c, 540, 1250, 150, 300, "#5b3522", swing=0.2)
    # Kojo at the door, hand on the key
    hand = folk(c, 760, GROUND, 1.7, t, 1, age="adult", beard=False, hair="#2a1c1c", dress="coat",
                cloth="#3a567a", mood="flat", brow=-0.3, look=(-0.7, 0.2),
                left=(-40, 30), right=(lerp(-66, -78, 0.5 + 0.5 * math.sin(t * 4)), 40))[1]
    phones(c, 760, GROUND - 300, 1.0, on=0)                        # headphones round his neck/head
    c.drawCircle(hand[0], hand[1], 7, ink("#d8c24a"))             # the key
    c.drawLine(hand[0], hand[1], hand[0] - 2, hand[1] + 20, ink("#d8c24a", stroke=5))
    vignette(c)


def s_bell(c, t, T):
    """Mr. Bram pulls the bell-rope; townsfolk cross the square"""
    sky(c, ["#1a1438", "#3a2a56", "#7a4a5c"], 1200)
    stars(c, t, 5, 40, 700)
    moon(c, 870, 240, 48)
    townrow(c, t, 0.45, y=1120)
    wall(c, 1440)
    cobbles(c, 1440, H, "#34303f")
    # the tower, big on the left, the bell swinging
    tower(c, 360, 1500, 1.5, bell=1, swing=12 * math.sin(t * 5))
    beam = 1500 - 520 * 1.5 + 60
    pull = (math.sin(t * 2.6) + 1) / 2                             # 0..1, hauling down
    lh, rh = folk(c, 360, GROUND, 1.5, t, 2, age="adult", hair="#cfc7bd", beard=True, dress="coat",
                  cloth="#4a4050", mood="open", look=(0.3, -0.5), elbow=1,
                  left=(-16, lerp(-150, -64, pull)), right=(16, lerp(-150, -64, pull)))
    grip = ((lh[0] + rh[0]) / 2, (lh[1] + rh[1]) / 2)
    c.drawLine(360 + 12 * math.sin(t * 5), beam, grip[0], grip[1], ink("#9a7a4a", stroke=10))  # rope into his hands
    # townsfolk crossing the square (background, real walk)
    for i in range(4):
        gx = (i * 320 + t * 70) % (W + 320) - 160
        folk(c, gx, GROUND + 50, 0.95, t, 40 + i, "adult", way=1, mood="flat",
             phase=walk(gx, 118) + i, stride=118, look=(0.4, 0.1), cloth=CLOTH[i % len(CLOTH)])
    vignette(c)


def s_turn(c, t, T):
    """on the sixth ring Mina drops her spoon and slumps; Dad tips the same way"""
    sky(c, ["#2a1d2e", "#3a2a3a", "#5a4048"], 1200)
    # kitchen interior
    c.drawRect(skia.Rect(0, 0, W, 1250), ink("#3b2a22"))
    for wy in range(120, 1250, 160):
        c.drawLine(0, wy, W, wy, ink("#2e2019", stroke=3))
    c.drawRect(skia.Rect.MakeXYWH(140, 1250, 800, 60), ink("#5a3f2c"))     # table
    candle(c, 250, 1250, 1.0)
    gone = ramp(t, cue(1, T * 0.45), cue(1, T * 0.45) + 1.1)       # the slump
    # Mina
    folk(c, 430, 1250, 1.9, t, 31, mood="flat" if gone < 0.5 else "shut", girl=True, hair="#2a1c1c",
         brow=-0.6 * gone, shut=gone, lean=18 * gone, look=(0, 0.2 + 0.3 * gone),
         left=(-36, 30), right=(40, 40 - 20 * gone))
    # Dad behind, tipping the same way
    folk(c, 720, 1250, 2.0, t, 32, age="adult", mood="flat", hair="#3a2420", beard=True,
         brow=-0.6 * gone, shut=gone, lean=20 * gone, look=(-0.3, 0.2))
    vignette(c, 0.8)


def s_roof(c, t, T):
    """Kojo and Tasha on the rooftop, headphones on; the square sways below"""
    dusk_sky(c, t, 1.0)
    clouds(c, t, "#3a3a60", 260, 4, 3, 0.4)
    # the swaying crowd far below
    for i in range(6):
        sx = 90 + i * 170
        folk(c, sx, 1780, 0.8, t, 50 + i, "adult", mood="shut", shut=1, trance=1,
             lean=12 * math.sin(t * 1.4 + i), look=(0, 0.4))
    fog(c, t, 1780, "#6a6a98", 0.3)
    # the rooftop: a flat ridge they sit on, with the slopes falling away either side
    roof = skia.Path(); roof.moveTo(0, 1620); roof.lineTo(250, 1560); roof.lineTo(830, 1560)
    roof.lineTo(W, 1630); roof.lineTo(W, H); roof.lineTo(0, H); roof.close()
    c.drawPath(roof, ink("#44364e"))
    c.drawPath(smooth([(0, 1620), (250, 1560), (830, 1560), (W, 1630)], False), ink("#2a2032", stroke=10))
    for rx in range(40, W, 70):                                    # roof tiles
        c.drawLine(rx, 1600, rx, H, ink("#3a2e44", stroke=2))
    # the two of them, sitting on the ridge, headphones on
    for i, (px, seed, hair, cloth) in enumerate([(360, 1, "#2a1c1c", "#3a567a"), (690, 3, "#4a2a1a", "#a8505e")]):
        folk(c, px, 1560, 1.45, t, seed, age="adult" if i == 0 else "child", beard=False,
             hair=hair, cloth=cloth, mood="smile", look=(0.2, -0.2), lean=-4,
             left=(-38, -4), right=(38, -6))
        phones(c, px, 1560 - 285, 1.0, on=1)
    vignette(c)


def s_chase(c, t, T):
    """Officer Pell lurches after them; the two run flat out across the roofs"""
    sky(c, NIGHT, 1200); stars(c, t, 5, 80, 900); moon(c, 820, 230, 70)
    skyline(c, 1040, "#242046", t, 6, 30, 1.2, 0.25)
    # rooftops
    c.drawPath(smooth([(-50, 1560), (300, 1470), (700, 1540), (1130, 1460), (1130, H), (-50, H)], False),
               ink("#3a2e46"))
    run_ph = lambda off: walk(t * 520 + off, 150)
    # Kojo and Tasha running
    for i, (px, seed, hair) in enumerate([(540, 1, "#2a1c1c"), (660, 3, "#4a2a1a")]):
        folk(c, px, 1520, 1.45, t, seed, age="adult" if i == 0 else "child", beard=False, hair=hair,
             cloth="#3a567a" if i == 0 else "#a8505e", mood="open", brow=-0.4, look=(0.8, 0),
             phase=run_ph(i * 1.6), stride=150)
        phones(c, px, 1520 - 290, 1.0, on=1)
    # Officer Pell lurching behind, arms out
    folk(c, 250, 1545, 1.5, t, 7, age="adult", mood="open", trance=1, shut=0, hair="#1c1c22",
         cloth="#2a3550", dress="coat", look=(0.9, 0.1), elbow=0, brow=-0.5,
         left=(70, -20), right=(78, -10), phase=walk(t * 300, 150), stride=150)
    vignette(c, 0.85)


def s_cut(c, t, T):
    """Kojo saws the bell-rope at the tower top; the bell falls silent"""
    sky(c, NIGHT, 1200); stars(c, t, 5, 90, 1000); moon(c, 840, 250, 72)
    cut = ramp(t, cue(1, T * 0.5), cue(1, T * 0.5) + 0.6)
    # the tower fills the left; belfry and bell high in frame
    tower(c, 330, H + 300, 2.0, bell=cut, swing=5 * (1 - ramp(t, 0, T)))
    beam = (H + 300) - 520 * 2.0 + 120
    # a stone ledge Kojo stands on, so he is not floating
    c.drawRect(skia.Rect.MakeXYWH(470, 1360, 420, 40), ink("#4a4456"))
    c.drawRect(skia.Rect.MakeXYWH(470, 1360, 420, 10), ink("#5c5668"))
    saw = 40 * math.sin(t * 10)
    rh = folk(c, 660, 1360, 1.45, t, 1, age="adult", beard=False, hair="#2a1c1c", dress="coat",
              cloth="#3a567a", mood="open", brow=-0.4, look=(-0.8, -0.2), elbow=1,
              left=(-30, -8), right=(-62, -58 + saw * 0.3))[1]
    phones(c, 660, 1360 - 288, 1.0, on=1)
    c.drawLine(330, beam, rh[0] + 16, rh[1], ink("#9a7a4a", stroke=10))        # rope up to his hands
    c.drawLine(330, beam + 40, 330, beam + 80 + 300 * cut, ink("#9a7a4a", stroke=10))  # cut end dropping
    c.drawLine(rh[0] + 6, rh[1] - 16, rh[0] + 30, rh[1] + 8, ink("#cfd3da", stroke=5))  # the blade
    vignette(c)


def s_stars(c, t, T):
    """townsfolk blink up at real stars; Mina hugs Kojo; Old Greta stays pale"""
    sky(c, NIGHT, 1200); stars(c, t, 5, 150, 1100); moon(c, 820, 250, 72)
    townrow(c, t, 0.5, y=1200)
    wall(c, 1430); cobbles(c, 1430, H, "#30304a")
    # the crowd, waking, looking up
    for i in range(5):
        gx = 120 + i * 190
        folk(c, gx, GROUND + 40, 1.0, t, 60 + i, "adult", mood="smile", look=(0, -0.7),
             left=(-30, 10), right=(34, 8))
    # Mina hugging Kojo
    folk(c, 430, GROUND, 1.6, t, 1, age="adult", beard=False, hair="#2a1c1c", cloth="#3a567a",
         mood="smile", look=(-0.3, 0), left=(-30, 30), right=(36, 30))
    folk(c, 520, GROUND + 10, 1.1, t, 31, girl=True, hair="#2a1c1c", mood="smile", look=(-0.6, -0.2),
         lean=8, left=(-40, -10), right=(44, -12))
    # Old Greta, apart, pale and still
    folk(c, 920, GROUND + 20, 1.5, t, 9, age="adult", girl=True, dress="robe", hat="", hair="#d8d2cc",
         skin="#d8cfc8", mood="flat", brow=-0.8, look=(0.2, 0.1), left=(-24, 40), right=(28, 40))
    vignette(c)


def s_reveal(c, t, T):
    """beyond the wall: thousands of real ones lift their heads; Greta speaks"""
    sky(c, ["#20121c", "#4a1e28", "#8a3a3e"], 1300)
    moon(c, 540, 270, 104)
    hills(c, 1040, 120, "#2a1016", 2)
    # the mass of real zombies, pale in the moonlight, heads lifting together
    r = random.Random(4)
    lift = ramp(t, cue(1, T * 0.4), cue(1, T * 0.4) + 1.4)
    for i in range(50):
        zx = r.uniform(-40, W + 40); zy = r.uniform(980, 1300); zs = r.uniform(0.55, 1.0)
        folk(c, zx, zy, zs, t, 200 + i, "adult", mood="open", trance=1, shut=0,
             flat=mix("#9a94a6", "#726a80", r.random()), look=(0, -0.85 * lift), lean=0, brow=-0.4)
    tint(c, "#7a2a30", 0.22)
    fog(c, t, 1300, "#5a3038", 0.3)
    # the wall, and Greta in the foreground, pale
    wall(c, 1400, "#140d16")
    folk(c, 540, GROUND + 120, 2.3, t, 9, age="adult", girl=True, dress="robe", hat="", hair="#d8d2cc",
         skin="#ddd4cd", mood="talk" if t > cue(1, T * 0.4) else "flat", brow=-0.9, look=(0.1, -0.2),
         left=(-30, 30), right=(34, 30))
    vignette(c, 0.5)


FILM = [(s_city, 6), (s_lock, 6), (s_bell, 6), (s_turn, 5), (s_roof, 6),
        (s_chase, 6), (s_cut, 5), (s_stars, 6), (s_reveal, 7)]
BLACK = {0: (0.8, 0), 8: (0, 0.6)}

if __name__ == "__main__":
    run(FILM, BLACK, __file__)
