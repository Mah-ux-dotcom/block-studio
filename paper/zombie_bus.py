"""Zombie School Bus (In This Town #12). Silent paper-puppet film.

python zombie_bus.py OUT.mp4            the whole film
python zombie_bus.py OUT.jpg --stills   a contact sheet of every shot
"""
from paper_film import cue, run
from paper_kit import *

DAWN = ["#2a2440", "#5a4a58", "#c88a66"]
WOODS = ["#10180f", "#1c2a18", "#38462a"]
GROUND = 1600
BONE = "#e6ded0"


def wheel(c, x, y, r, spin):
    c.drawCircle(x, y, r, ink("#161414")); c.drawCircle(x, y, r * 0.5, ink("#39353a"))
    for k in range(5):
        a = spin + k * TAU / 5
        c.drawLine(x, y, x + math.cos(a) * r * 0.5, y + math.sin(a) * r * 0.5, ink("#201c22", stroke=5))


def driver(c, x, y, s, t, sag=0.0, look=(0.6, 0), wheel=True):
    """Mr. Tumble at the wheel: drives perfectly well for a dead man"""
    lh, rh = folk(c, x, y, s, 0.0, 12, age="adult", skin=BONE, hair="#3a3630", hat="cap",
                  cloth="#4a4a56", mood="flat", brow=-0.1 - 0.3 * sag, shut=0.4 + 0.3 * sag, trance=0.4,
                  look=look, elbow=1, left=(-34, -40 + 70 * sag), right=(40, -40 + 70 * sag))
    if wheel:                                                              # the wheel his bone hands grip
        cx, cy = (lh[0] + rh[0]) / 2, (lh[1] + rh[1]) / 2
        c.drawCircle(cx, cy, 78 * s, ink("#2a2630"))
        c.drawCircle(cx, cy, 78 * s, ink("#48444e", stroke=14 * s))
        c.drawCircle(cx, cy, 20 * s, ink("#39353a"))
        c.drawCircle(lh[0], lh[1], 15 * s, ink(BONE)); c.drawCircle(rh[0], rh[1], 15 * s, ink(BONE))
    return lh, rh


def bus(c, x, base, s, t, roll=0.0, stop=False):
    """a yellow school bus, side on; kids' heads in the windows, Mr. Tumble up front"""
    w, h = 760 * s, 300 * s
    top = base - h
    c.drawRect(skia.Rect.MakeXYWH(x, top, w, h), ink("#f0b63a"))              # body
    c.drawRect(skia.Rect.MakeXYWH(x, top, w, h), ink("#c8922a", stroke=6))
    c.drawRect(skia.Rect.MakeXYWH(x, base - 70 * s, w, 22 * s), ink("#c23a2a"))  # red stripe
    # windows with children
    for i in range(5):
        wx = x + (30 + i * 140) * s
        c.drawRect(skia.Rect.MakeXYWH(wx, top + 36 * s, 110 * s, 110 * s), ink("#1a2636"))
        c.drawRect(skia.Rect.MakeXYWH(wx, top + 36 * s, 110 * s, 110 * s), ink("#caa23a", stroke=5))
        c.drawCircle(wx + 55 * s, top + 120 * s, 32 * s,
                     ink(["#c89a74", "#9a6a4a", "#d8b48a", "#8a5a38", "#c89a74"][i]))   # a head
    # windscreen and the driver
    c.drawRect(skia.Rect.MakeXYWH(x + w - 150 * s, top + 30 * s, 130 * s, 120 * s), ink("#20303f"))
    driver(c, x + w - 86 * s, top + 220 * s, 0.6 * s, t, sag=1.0 if stop else 0.0, wheel=False)
    wheel(c, x + 150 * s, base, 56 * s, roll)
    wheel(c, x + w - 150 * s, base, 56 * s, roll)
    # headlamp
    c.drawCircle(x + w - 10 * s, base - 120 * s, 14 * s, ink("#fff0b0" if not stop else "#8a8060"))


def zombie(c, x, y, s, t, seed):
    folk(c, x, y, s, t, 200 + seed, age="adult", skin=mix("#8a9a7a", "#6a7a66", (seed % 5) / 5),
         hair=mix("#2a2a22", "#3a3028", (seed % 3) / 3), cloth=mix("#3a4236", "#2a2e26", (seed % 4) / 4),
         mood="open", trance=1, shut=0, brow=-0.4, look=(math.sin(seed), 0),
         left=(-44, -30), right=(48, -30), phase=walk(t * 120 + seed * 30, 150), stride=120)


# ---------------------------------------------------------------- scenes
def s_town(c, t, T):
    """FRONT CUT of the whole town at dawn; the bus on its round that never stops"""
    sky(c, DAWN, 1150)
    stars(c, t, 5, 20, 400); glow(c, 170, 300, 360, "#ffb86a", 0.4)        # dawn sun
    skyline(c, 1080, "#2a2238", t, 7, 34, 1.2, 0.3)
    r = random.Random(6)
    for i, x in enumerate((-40, 240, 520, 800, 1080)):
        house(c, x, 1150, 250, r.choice([380, 440]), "#4a3f52", "#2e2640", 60 + i, t, 0.6)
    # the school, with a little bell-gable, at the end of the street
    house(c, 760, 1150, 300, 520, "#5a4a44", "#6a2a26", 99, t, 0.8, front=True)
    cobbles(c, 1150, H, "#2a2430")
    bus(c, lerp(-820, 300, ramp(t, 0.1, 0.95)), 1150, 1.0, t, roll=t * 6)
    vignette(c, 0.5)


def s_jumpon(c, t, T):
    """you jump on while it rolls; miss, and you run with the zombies"""
    sky(c, DAWN, 1150); glow(c, 170, 300, 300, "#ffb86a", 0.35)
    r = random.Random(6)
    for i, x in enumerate((-40, 300, 640, 980)):
        house(c, x, 1150, 260, 420, "#4a3f52", "#2e2640", 60 + i, t, 0.6)
    cobbles(c, 1150, H, "#2a2430")
    bus(c, 230, 1150, 1.0, t, roll=t * 6)
    # a child running to leap aboard, parcel-bag flying
    folk(c, 170, GROUND, 1.35, t, 1, age="child", skin="#c89a74", hair="#1c140e",
         cloth="#9a6a3a", mood="open", brow=-0.3, look=(0.8, -0.2),
         left=(-30, -60), right=(46, -40), phase=walk(t * 340, 150), stride=170)
    # two zombies shuffling after, left behind
    zombie(c, 60, GROUND, 1.2, t, 2); zombie(c, 150, GROUND + 20, 1.1, t, 5)
    vignette(c, 0.5)


def s_inside(c, t, T):
    """inside: Mr. Tumble drives, the children in their seats"""
    sky(c, WOODS, 600)
    c.drawRect(skia.Rect.MakeXYWH(0, 0, W, 1200), ink("#d8a838"))           # bus interior wall
    c.drawRect(skia.Rect.MakeXYWH(0, 0, W, 1200), ink("#b8882a", stroke=0))
    # windows along the top, trees rushing past
    for i in range(4):
        wx = 40 + i * 270
        c.drawRect(skia.Rect.MakeXYWH(wx, 120, 220, 220), ink("#16220f"))
        for k in range(3):
            tx = (wx + (t * 300 + k * 90) % 260)
            pine(c, tx, 330, 0.5, "#2a3a1e")
        c.drawRect(skia.Rect.MakeXYWH(wx, 120, 220, 220), ink("#8a6a22", stroke=8))
    cobbles(c, 1300, H, "#7a5a1e")                                          # the aisle floor
    # the seats, with children
    for i, (sx, sk, sskin, cl) in enumerate([(300, 1, "#c89a74", "#9a6a3a"),
                                             (560, 2, "#9a6a4a", "#5a7a8a"),
                                             (820, 4, "#d8b48a", "#8a4a5a")]):
        c.drawRect(skia.Rect.MakeXYWH(sx - 60, 1180, 120, 160), ink("#3a6a4a"))   # seat
        folk(c, sx, 1340, 1.0, t, sk, age="child", skin=sskin, hair="#1c140e",
             cloth=cl, mood="smile", look=(-0.3, 0), left=(-20, 20), right=(22, 20))
    # Mr. Tumble up front, at the wheel
    driver(c, 160, 1360, 1.55, t, look=(0.7, 0))
    vignette(c, 0.5)


def s_taunt(c, t, T):
    """Ezra says it to his face; the bus goes quiet; Mr. Tumble looks at his hands"""
    sky(c, WOODS, 600)
    c.drawRect(skia.Rect.MakeXYWH(0, 0, W, 1200), ink("#c89a30"))
    c.drawRect(skia.Rect.MakeXYWH(40, 120, 300, 220), ink("#16220f"))
    c.drawRect(skia.Rect.MakeXYWH(40, 120, 300, 220), ink("#8a6a22", stroke=8))
    cobbles(c, 1300, H, "#7a5a1e")
    # Mr. Tumble turning to look at his own bone hands on the wheel
    look = ramp(t, cue(1, T * 0.4), cue(1, T * 0.4) + 0.5)
    driver(c, 320, 1360, 1.7, t, sag=0.4 * look, look=(lerp(0.7, -0.2, look), 0.2 + 0.4 * look))
    # Ezra, leaning up the aisle, grinning then shrinking back
    folk(c, 820, 1420, 1.4, t, 7, age="child", skin="#c8a07a", hair="#2a1c14",
         cloth="#6a3a4a", mood="smile" if look < 0.3 else "open", brow=-0.2 + 0.4 * look,
         look=(-0.8, 0), lean=lerp(-8, 6, look), left=(-26, 18), right=(40, -10))
    vignette(c, 0.55)


def s_stop(c, t, T):
    """the bus stops — it never stops — and out of the woods come the hungry ones"""
    sky(c, ["#141c12", "#26321e", "#4a5236"], 1100)
    for i in range(7):                                                      # the woods
        pine(c, 60 + i * 170, 1120, 1.6 + 0.3 * (i % 2), "#1a2614", sway=math.sin(t + i))
    cobbles(c, 1120, H, "#201c16")
    bus(c, 300, 1120, 1.05, t, roll=0, stop=True)
    # zombies closing in from both sides
    r = random.Random(4)
    for i in range(9):
        zx = (i / 8.0) * W + 20 * math.sin(t + i)
        zombie(c, zx, 1360 + (i % 3) * 60, r.uniform(0.9, 1.3), t, i)
    tint(c, "#14200f", 0.2); vignette(c, 0.6)


def s_clara(c, t, T):
    """little Clara climbs onto his knee: 'Please, sir. You've never once made me late.'"""
    sky(c, WOODS, 600)
    c.drawRect(skia.Rect.MakeXYWH(0, 0, W, 1200), ink("#c89a30"))
    c.drawRect(skia.Rect.MakeXYWH(40, 120, 300, 220), ink("#16220f"))
    c.drawRect(skia.Rect.MakeXYWH(40, 120, 300, 220), ink("#8a6a22", stroke=8))
    cobbles(c, 1300, H, "#7a5a1e")
    # Mr. Tumble, sitting very sad
    driver(c, 360, 1420, 1.8, t, sag=0.8, look=(-0.1, 0.4))
    # Clara, small, standing right up at his knee, hand raised
    folk(c, 560, 1480, 1.1, t, 3, age="child", girl=True, skin="#d8b48a", hair="#2a1c14",
         cloth="#b86a7a", mood="flat", brow=0.2, look=(-0.8, -0.2), elbow=1,
         left=(-22, -20), right=(30, -34))
    # Ezra panicking behind
    folk(c, 860, 1440, 1.3, t, 7, age="child", skin="#c8a07a", hair="#2a1c14",
         cloth="#6a3a4a", mood="open", brow=-0.5, look=(-0.7, 0), left=(-28, -50), right=(42, -50))
    vignette(c, 0.55)


def s_drive(c, t, T):
    """he sets his cap straight, the engine roars, and he drives them right to the school steps"""
    sky(c, ["#2e2642", "#6a4a58", "#e0a060"], 1100)
    glow(c, 900, 360, 360, "#ffd08a", 0.4)
    for i in range(6):
        pine(c, 40 + i * 150, 1080, 1.2, "#2a3a1e", sway=math.sin(t + i))
    # the river, crossed by a little bridge
    water(c, 1080, 1230, t, top="#3a5a7a", low="#16304a", shine="#bfe0ff", n=40)
    cobbles(c, 1230, H, "#3a3030")
    # the school steps at right
    for k in range(4):
        c.drawRect(skia.Rect.MakeXYWH(900 - k * 10, 1130 + k * 26, 220 + k * 20, 26), ink("#5a4a44"))
    bus(c, lerp(-200, 240, ramp(t, 0.1, 0.9)), 1150, 1.0, t, roll=t * 14)
    vignette(c, 0.45)


def s_logbook(c, t, T):
    """Inspector Hobb reads the logbook — nine years, no absences — and stamps him fit"""
    sky(c, ["#2a2440", "#43384e", "#6a5a5a"], 1250)
    c.drawRect(skia.Rect.MakeXYWH(0, 0, W, 1240), ink("#363048"))
    glow(c, 540, 560, 420, "#e8c078", 0.22)
    cobbles(c, 1240, H, "#241e30")
    c.drawRect(skia.Rect.MakeXYWH(140, 1180, 800, 40), ink("#4a3a3a"))      # the desk
    # the open logbook
    c.save(); c.translate(430, 1150); c.rotate(-4)
    c.drawRect(skia.Rect.MakeXYWH(-130, -60, 260, 100), ink("#e4dcc8"))
    c.drawLine(0, -60, 0, 40, ink("#9a8f78", stroke=4))
    for ly in (-40, -16, 8):
        c.drawLine(-110, ly, -16, ly, ink("#8a8070", stroke=3)); c.drawLine(18, ly, 112, ly, ink("#8a8070", stroke=3))
    c.restore()
    # Inspector Hobb, stamping it
    press = ramp(t, cue(1, T * 0.5), cue(1, T * 0.5) + 0.3)
    hh = folk(c, 740, GROUND, 1.5, t, 11, age="adult", skin="#c89a74", hair="#2a2026", beard=True,
              cloth="#3a4a5a", dress="coat", mood="smile", brow=-0.1, look=(-0.8, 0.3), elbow=1,
              left=(-28, 22), right=(-54, lerp(-24, 26, press)))[1]
    c.drawRect(skia.Rect.MakeXYWH(hh[0] - 14, hh[1] - 6, 28, 42), ink("#2a2230"))  # the stamp
    vignette(c, 0.5)


FILM = [(s_town, 6), (s_jumpon, 6), (s_inside, 6), (s_taunt, 5), (s_stop, 6),
        (s_clara, 6), (s_drive, 6), (s_logbook, 5)]
BLACK = {0: (0.8, 0), 4: (0.3, 0), 7: (0, 0.7)}

if __name__ == "__main__":
    run(FILM, BLACK, __file__)
