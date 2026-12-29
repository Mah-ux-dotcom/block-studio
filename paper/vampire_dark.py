"""The Vampire Who Was Afraid of the Dark (In This Town). Silent paper-puppet film.

python vampire_dark.py OUT.mp4            the whole film
python vampire_dark.py OUT.jpg --stills   two pictures of every shot
"""
from paper_film import cue, run
from paper_kit import *

NIGHT = ["#070a22", "#141a44", "#2a2a5a"]
GROUND = 1620
PALE = "#e4e8ee"          # vampire skin


def vtown(c, t, lit=0.45, y=1180, scroll=0.0):
    """a row of tall night houses"""
    c.save(); c.translate(-scroll, 0)
    r = random.Random(11)
    x, i = -320, 0
    while x < W + 320:
        w, h = r.choice([240, 280, 320]), r.choice([480, 560, 640])
        house(c, x, y, w, h, r.choice(["#2f3560", "#39335e", "#2a3a5a"]),
              r.choice(["#191a38", "#241c3a"]), 11 + i, t, lit)
        x += w + 24; i += 1
    c.restore()


def lamppost(c, x, base, s=1.0, on=1.0, t=0.0):
    """an iron street-lamp on a post"""
    c.drawRect(skia.Rect.MakeXYWH(x - 5 * s, base - 150 * s, 10 * s, 150 * s), ink("#14121c"))
    lantern(c, x, base - 150 * s, t, 0.7 * s, on=on, swing=2)


def bridge(c, y):
    """a stone bridge with a railing and arch"""
    c.drawRect(skia.Rect.MakeXYWH(0, y, W, H - y), ink("#2a2740"))
    c.drawRect(skia.Rect.MakeXYWH(0, y, W, 20), ink("#3a3654"))
    for x in range(40, W, 110):                                   # railing posts
        c.drawRect(skia.Rect.MakeXYWH(x, y - 70, 16, 70), ink("#232036"))
    c.drawRect(skia.Rect.MakeXYWH(0, y - 72, W, 14), ink("#2e2b46"))


def hollow(c, x, y, s, t, mouth=0.0, eyes=1.0):
    """The Hollow: a shape darker than the night, with pale eyes and, when it opens, a throat of nothing"""
    body = skia.Path()
    body.moveTo(x - 230 * s, y + 360 * s)
    body.quadTo(x - 300 * s, y - 220 * s, x, y - 340 * s)
    body.quadTo(x + 300 * s, y - 220 * s, x + 230 * s, y + 360 * s)
    body.quadTo(x, y + 300 * s, x - 230 * s, y + 360 * s)
    body.close()
    c.drawPath(body, ink("#05060f"))
    c.drawPath(body, ink("#1a1430", stroke=6, blur=18))
    # reaching arms
    for sdir in (-1, 1):
        a = skia.Path(); a.moveTo(x + sdir * 150 * s, y - 40 * s)
        a.quadTo(x + sdir * 360 * s, y + 40 * s + 30 * math.sin(t * 2 + sdir), x + sdir * 330 * s, y + 230 * s)
        a.quadTo(x + sdir * 300 * s, y + 70 * s, x + sdir * 150 * s, y + 60 * s); a.close()
        c.drawPath(a, ink("#05060f"))
    if eyes:
        for sx in (-1, 1):
            c.drawOval(skia.Rect.MakeXYWH(x + sx * 70 * s - 22 * s, y - 150 * s, 44 * s, 26 * s), ink("#cfe0ff", a=eyes))
            c.drawCircle(x + sx * 70 * s, y - 137 * s, 7 * s, ink("#0a0a16"))
    if mouth > 0:                                                  # the throat opens, light can go in
        m = skia.Path()
        m.addOval(skia.Rect.MakeXYWH(x - 70 * s * mouth, y - 60 * s, 140 * s * mouth, 170 * s * mouth))
        c.drawPath(m, ink(shader=radial(x, y + 20 * s, 110 * s * mouth, ["#ffce6a", "#6a3a10", "#05060f"])))


# ---------------------------------------------------------------- scenes
def s_city(c, t, T):
    """FRONT CUT of the whole vampire town at night, lamps burning along the river"""
    sky(c, NIGHT, 1250)
    stars(c, t, 5, 110, 760)
    moon(c, 840, 230, 70)
    clouds(c, t, "#20203f", 320, 4, 3, 0.5)
    birds(c, t, 300, 360, 5, "#0a0a18", 2, 40)                    # bats
    vtown(c, t, 0.5, y=1150)
    bridge(c, 1330)
    water(c, 1420, H, t, top="#141a3a", low="#070a1e", shine="#5a6aa8", n=50, moon_x=840)
    for i, lx in enumerate((150, 430, 700, 980)):                 # lamps along the bridge
        lamppost(c, lx, 1330, 1.0, on=ramp(t, 0.4 + i * 0.3, 1.0 + i * 0.3), t=t)
    vignette(c, 0.6)


def s_coffin(c, t, T):
    """Edgar lies in his coffin holding a candle; Sable leans in the doorway, smirking"""
    sky(c, ["#1a1230", "#2a1d3a", "#3a2a44"], 1250)
    c.drawRect(skia.Rect.MakeXYWH(0, 0, W, 1300), ink("#241a2e"))  # crypt wall
    for wy in range(130, 1300, 150):
        c.drawLine(0, wy, W, wy, ink("#1a1322", stroke=3))
    door(c, 820, 1260, 180, 360, "#2a1f30", swing=0.5, inside="#120c1a")
    # Sable in the doorway
    folk(c, 905, GROUND, 1.45, t, 21, age="adult", girl=True, skin=PALE, hair="#1c1620",
         cloth="#3a2048", dress="robe", mood="smile", brow=-0.2, look=(-0.7, 0.1),
         left=(-26, 20), right=(30, 24))
    # the coffin, tilted up, Edgar inside with a candle
    c.save(); c.translate(360, 1180); c.rotate(-8)
    cof = skia.Path(); cof.moveTo(-150, -360); cof.lineTo(150, -360); cof.lineTo(120, 200)
    cof.lineTo(-120, 200); cof.close()
    c.drawPath(cof, ink("#3a2a1e")); c.drawPath(cof, ink("#2a1c12", stroke=10))
    c.restore()
    hand = folk(c, 360, 1360, 1.4, t, 20, age="adult", beard=False, skin=PALE, hair="#141018",
                cloth="#20283e", wide=0.5, mood="flat", brow=0.3, look=(0.3, -0.2), elbow=1,
                left=(-28, 18), right=(44, -14))[1]
    candle(c, hand[0] + 4, hand[1], 0.9)                           # the candle he clutches, lighting his face
    glow(c, hand[0] + 4, hand[1] - 30, 180, "#ffcf7a", 0.35)
    vignette(c, 0.6)


def s_bridge(c, t, T):
    """Kadie holds the lamp for Finch; Edgar leans toward the light"""
    sky(c, NIGHT, 1250); stars(c, t, 5, 90, 820); moon(c, 820, 240, 60)
    vtown(c, t, 0.4, y=1120, scroll=20)
    bridge(c, 1330)
    lamppost(c, 180, 1330, 1.0, on=1, t=t)
    # Finch up a short ladder, lighting a lamp
    c.drawRect(skia.Rect.MakeXYWH(300, 1150, 14, 180), ink("#2a2032"))
    folk(c, 330, 1330, 1.35, t, 22, age="adult", skin=PALE, hair="#2a2230", beard=True,
         cloth="#394a6a", dress="coat", mood="flat", look=(-0.3, -0.6), elbow=1,
         left=(-20, -40), right=(-40, -120))
    # Kadie, holding the lamp up
    kh = folk(c, 620, GROUND, 1.4, t, 23, girl=True, skin="#f0d2b4", hair="#3a2420",
              cloth="#a8505e", mood="smile", look=(0.4, -0.2), elbow=1,
              left=(-28, 24), right=(44, -86))[1]
    lantern(c, kh[0], kh[1], t, 0.9, on=1)
    glow(c, kh[0], kh[1], 260, "#ffcf7a", 0.4)
    # Edgar, leaning toward the light, listening
    folk(c, 850, GROUND, 1.4, t, 20, age="adult", beard=False, skin=PALE, hair="#141018",
         cloth="#20283e", mood="flat", brow=0.2, lean=-10, look=(-0.8, 0),
         left=(-34, 26), right=(30, 24))
    vignette(c, 0.55)


def s_out(c, t, T):
    """the lamps go out one street at a time; Finch runs, waving"""
    sky(c, NIGHT, 1250); stars(c, t, 5, 80, 900); moon(c, 820, 240, 56)
    vtown(c, t, 0.3, y=1120)
    cobbles(c, 1330, H, "#1a1830")
    # a row of lamps, snuffing left to right
    for i, lx in enumerate((160, 420, 680, 940)):
        off = ramp(t, cue(1, 0.8 + i * 0.7), cue(1, 0.8 + i * 0.7) + 0.4)
        lamppost(c, lx, 1330, 1.0, on=1 - off, t=t)
        if off > 0.2 and off < 0.9:
            smoke(c, lx, 1185, t, "#6a6a86", 0.4)
    # Finch running toward us, waving
    folk(c, 560, GROUND, 1.5, t, 22, age="adult", skin=PALE, hair="#2a2230", beard=True,
         cloth="#394a6a", dress="coat", mood="open", brow=-0.5, look=(0.6, 0),
         left=(-30, -70), right=(40, -60), phase=walk(t * 300, 150), stride=150)
    vignette(c, 0.6)


def s_hollow(c, t, T):
    """the Hollow rises; Sable flies at it and is swallowed; Mortis too"""
    sky(c, ["#0a0618", "#1a0e26", "#2a1630"], 1250)
    stars(c, t, 5, 40, 700); moon(c, 180, 260, 64)
    cobbles(c, 1360, H, "#140f22")
    hollow(c, 600, 980, 1.25, t, eyes=1)
    # Sable flying in (shrinks as she is swallowed)
    s1 = ramp(t, cue(1, T * 0.32), cue(1, T * 0.32) + 0.8)
    if s1 < 0.95:
        folk(c, lerp(120, 560, s1), lerp(GROUND, 1000, s1), lerp(1.3, 0.3, s1), t, 21,
             age="adult", girl=True, skin=PALE, hair="#1c1620", cloth="#3a2048", dress="robe",
             mood="open", look=(0.8, -0.3), left=(-50, -30), right=(60, -40))
    # Mortis charging in
    s2 = ramp(t, cue(2, T * 0.62), cue(2, T * 0.62) + 0.8)
    if s2 < 0.95:
        folk(c, lerp(1020, 640, s2), lerp(GROUND, 1010, s2), lerp(1.4, 0.3, s2), t, 24,
             age="adult", skin=PALE, hair="#d8d2dc", beard=True, cloth="#2a2038", dress="robe",
             mood="open", brow=-0.5, look=(-0.8, -0.3), left=(-60, -30), right=(50, -40))
    tint(c, "#2a1030", 0.3)
    vignette(c, 0.7)


def s_wait(c, t, T):
    """Edgar studies it: it always breathes in before it moves"""
    sky(c, ["#0a0618", "#1a0e26", "#2a1630"], 1250)
    moon(c, 820, 240, 56)
    breath = 0.5 + 0.5 * math.sin(t * 1.3)                         # the Hollow breathing in
    hollow(c, 760, 900, 0.9 + 0.08 * breath, t, eyes=1)
    cobbles(c, 1360, H, "#140f22")
    # Edgar close, narrowing his eyes, holding the lamp low
    eh = folk(c, 330, GROUND, 1.8, t, 20, age="adult", beard=False, skin=PALE, hair="#141018",
              cloth="#20283e", mood="flat", brow=-0.6, shut=0.2, look=(0.8, -0.1), elbow=1,
              left=(-30, 30), right=(44, 10))[1]
    lantern(c, eh[0], eh[1], t, 0.9, on=1)
    glow(c, eh[0], eh[1], 220, "#ffcf7a", 0.35)
    vignette(c, 0.6)


def s_throw(c, t, T):
    """Edgar hurls the lamp down its throat; light pours in"""
    sky(c, ["#0a0618", "#1a0e26", "#2a1630"], 1250)
    thr = ramp(t, cue(1, T * 0.45), cue(1, T * 0.45) + 0.5)
    hollow(c, 680, 900, 1.15, t, mouth=thr, eyes=1 - thr)
    cobbles(c, 1360, H, "#140f22")
    # the lamp flying from Edgar's hand into the mouth
    lx = lerp(360, 680, thr); ly = lerp(GROUND - 120, 900, thr)
    folk(c, 300, GROUND, 1.6, t, 20, age="adult", beard=False, skin=PALE, hair="#141018",
         cloth="#20283e", mood="open", brow=-0.4, look=(0.9, -0.3),
         left=(-30, 20), right=(lerp(40, 70, thr), lerp(-60, -90, thr)))
    if thr < 0.98:
        lantern(c, lx, ly, t, 0.9, on=1)
    glow(c, lx, ly, 200 + 300 * thr, "#ffd27a", 0.5)
    vignette(c, 0.6)


def s_burst(c, t, T):
    """the Hollow bursts like a bubble; out tumble Sable, Mortis and forty lamps"""
    sky(c, ["#14102a", "#26204a", "#3a3a66"], 1250)
    stars(c, t, 5, 80, 820); moon(c, 820, 240, 60)
    pop = ramp(t, cue(1, 1.0), cue(1, 1.0) + 0.5)
    # shards of the Hollow flying out
    r = random.Random(7)
    for i in range(16):
        a = r.uniform(0, TAU); d = 120 + 500 * pop
        sx, sy = 600 + math.cos(a) * d, 900 + math.sin(a) * d * 0.7
        c.drawCircle(sx, sy, 20 * (1 - pop), ink("#0a0a18", a=1 - pop))
    cobbles(c, 1360, H, "#2a2644")
    # the two tumble out, upright and well; lamps everywhere
    folk(c, 430, GROUND, 1.35, t, 21, age="adult", girl=True, skin=PALE, hair="#1c1620",
         cloth="#3a2048", dress="robe", mood="smile", look=(0.3, 0), left=(-28, 24), right=(32, 22))
    folk(c, 720, GROUND, 1.4, t, 24, age="adult", skin=PALE, hair="#d8d2dc", beard=True,
         cloth="#2a2038", dress="robe", mood="smile", look=(-0.3, 0), left=(-28, 24), right=(32, 22))
    for i, lx in enumerate((170, 560, 900)):
        lamppost(c, lx, 1360, 1.0, on=pop, t=t)
    glow(c, 600, 1000, 700, "#ffd27a", 0.2 * pop)
    vignette(c, 0.5)


def s_end(c, t, T):
    """being scared is just paying attention; Mortis reads by candlelight"""
    sky(c, ["#160f28", "#241a38", "#342a48"], 1250)
    c.drawRect(skia.Rect.MakeXYWH(0, 0, W, 1320), ink("#221a2c"))  # cosy crypt
    for wy in range(140, 1320, 150):
        c.drawLine(0, wy, W, wy, ink("#18121f", stroke=3))
    cobbles(c, 1320, H, "#1c1730")
    # a chair and Mortis reading, a candle beside him
    c.drawRect(skia.Rect.MakeXYWH(640, 1180, 160, 160), ink("#3a2a3e"))   # chair seat
    c.drawRect(skia.Rect.MakeXYWH(640, 980, 24, 360), ink("#2e2232"))     # chair back
    candle(c, 300, 1320, 1.1)
    glow(c, 300, 1150, 300, "#ffcf7a", 0.3)
    hand = folk(c, 720, 1340, 1.5, t, 24, age="adult", skin=PALE, hair="#d8d2dc", beard=True,
                cloth="#2a2038", dress="robe", mood="smile", shut=0.2, look=(-0.4, 0.3), elbow=1,
                left=(-44, 36), right=(40, 36))[1]
    c.save(); c.translate(690, 1360); c.rotate(-10)               # the open book
    c.drawRect(skia.Rect.MakeXYWH(-70, -40, 140, 90), ink("#d8cdb8"))
    c.drawLine(0, -40, 0, 50, ink("#9a8f78", stroke=4))
    c.restore()
    vignette(c, 0.55)


FILM = [(s_city, 6), (s_coffin, 6), (s_bridge, 6), (s_out, 5), (s_hollow, 6),
        (s_wait, 5), (s_throw, 5), (s_burst, 6), (s_end, 5)]
BLACK = {0: (0.8, 0), 4: (0.4, 0), 8: (0, 0.6)}

if __name__ == "__main__":
    run(FILM, BLACK, __file__)
