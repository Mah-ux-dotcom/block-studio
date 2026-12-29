"""The Girl Who Rented the Moon (In This Town #77). Silent paper-puppet film.

python moon_rent.py OUT.mp4            the whole film
python moon_rent.py OUT.jpg --stills   a contact sheet of every shot
"""
from paper_film import cue, run
from paper_kit import *

SEA = ["#0a1230", "#162048", "#2c3a6a"]
WARM = ["#1a1636", "#3a2e52", "#c89a6a"]
GROUND = 1600


def moongirl(c, x, y, s, t, reach=1.0, hand=None):
    """Lumen: the moon, let down on a rope — a small, very well-mannered glow"""
    glow(c, x, y - 150 * s, 420 * s, "#ffe9a6", 0.55)
    glow(c, x, y - 150 * s, 240 * s, "#fff6d8", 0.5)
    return folk(c, x, y, s, t, 77, age="child", skin="#fdebb4", hair="#f3d475",
                cloth="#f7e39c", girl=True, mood="smile", brow=0.1,
                look=(0.2, 0.1), elbow=1, left=(-22, 20), right=(26, 20))


def tide(c, x, y, s, t, rage=1.0):
    """Queen Tide of the sea, risen up the high street, fishes in her hair"""
    folk(c, x, y, s, t, 78, age="adult", girl=True, skin="#9fd6cc", hair="#1e5a66",
         cloth="#1a6a76", dress="robe", wide=1.2, mood="open" if rage > 0.5 else "flat",
         brow=-0.8 * rage, look=(-0.6, -0.1), elbow=1,
         left=(-40, 10 - 40 * rage), right=(46, 10 - 40 * rage))
    r = random.Random(3)
    for i in range(6):                                                   # fishes in her hair
        fx = x + (r.uniform(-70, 70)) * s; fy = y - (320 + r.uniform(-30, 40)) * s
        c.save(); c.translate(fx, fy); c.rotate(r.uniform(-30, 30))
        c.drawOval(skia.Rect.MakeXYWH(-16 * s, -8 * s, 32 * s, 16 * s), ink("#6fb0b8"))
        tp = skia.Path(); tp.moveTo(16 * s, 0); tp.lineTo(28 * s, -10 * s); tp.lineTo(28 * s, 10 * s); tp.close()
        c.drawPath(tp, ink("#6fb0b8")); c.restore()


def seawater(c, y, t, a=1.0):
    """water rising up the frame"""
    p = skia.Path(); p.moveTo(0, y)
    for x in range(0, W + 40, 40):
        p.lineTo(x, y + 14 * math.sin(x * 0.02 + t * 2))
    p.lineTo(W, H); p.lineTo(0, H); p.close()
    c.drawPath(p, ink(shader=linear((0, y - 30), (0, H), ["#3a6a8a", "#16304e", "#0a1a30"]), a=a))
    for k in range(14):
        c.drawCircle((k * 90) % W, y + 8 * math.sin(k + t * 2), 7, ink("#bfe0ff", a=0.4 * a))


# ---------------------------------------------------------------- scenes
def s_town(c, t, T):
    """FRONT CUT of the seaside town at night, the moon high, the rental office aglow"""
    sky(c, SEA, 1180)
    stars(c, t, 5, 150, 760); moon(c, 830, 250, 86)
    glow(c, 830, 250, 320, "#cfd8ff", 0.25)
    skyline(c, 1090, "#101a3a", t, 7, 30, 1.2, 0.3)
    r = random.Random(9)
    for i, x in enumerate((-30, 250, 530, 810, 1090)):
        house(c, x, 1180, 250, r.choice([420, 500]), "#20305a", "#152046", 40 + i, t,
              0.45 if i != 2 else 0.9)
    # the rental office in the middle, a glowing crescent sign
    c.drawRect(skia.Rect.MakeXYWH(560, 820, 190, 60), ink("#2a2446"))
    moon(c, 655, 850, 26); glow(c, 655, 850, 120, "#ffe9a6", 0.5)
    water(c, 1330, H, t, top="#16244a", low="#070e22", shine="#9fb6e8", n=50, moon_x=830)
    vignette(c, 0.55)


def s_rent(c, t, T):
    """Sia empties her sock of coins; Mr. Orrery stamps the form; Hob waits, nervous"""
    sky(c, WARM, 1200)
    c.drawRect(skia.Rect.MakeXYWH(0, 0, W, 1240), ink("#2e2746"))         # office wall
    glow(c, 540, 500, 420, "#e8c078", 0.25)
    cobbles(c, 1240, H, "#241e34")
    c.drawRect(skia.Rect.MakeXYWH(120, 1180, 840, 40), ink("#4a3a5a"))    # the counter
    c.drawRect(skia.Rect.MakeXYWH(120, 1180, 840, 10), ink("#5c4a6c"))
    # the form and a scatter of coins on the counter
    c.drawRect(skia.Rect.MakeXYWH(300, 1150, 120, 34), ink("#e8e0cc"))
    for k in range(7):
        c.drawCircle(470 + k * 20, 1168, 10, ink("#e8c25a")); c.drawCircle(470 + k * 20, 1168, 10, ink("#b8902a", stroke=2))
    # Mr. Orrery behind the counter, bringing the stamp down onto the form
    press = ramp(t, cue(1, T * 0.5), cue(1, T * 0.5) + 0.3)
    oh = folk(c, 760, 1180, 1.4, t, 79, age="adult", skin="#d8b48a", hair="#3a2a2a", beard=True,
              cloth="#3a3a5a", dress="coat", mood="flat", brow=-0.2, look=(-0.7, 0.3), elbow=1,
              left=(-26, 24), right=(-52, lerp(-20, 30, press)))[1]
    c.drawRect(skia.Rect.MakeXYWH(oh[0] - 14, oh[1] - 6, 28, 40), ink("#2a2230"))  # the stamp, coming down
    c.drawRect(skia.Rect.MakeXYWH(oh[0] - 10, oh[1] + 30, 20, 10), ink("#1a1620"))
    # Sia, holding the empty sock out
    folk(c, 330, GROUND, 1.4, t, 70, age="child", girl=True, skin="#c08a5a", hair="#2a1a14",
         cloth="#8a5a8a", mood="flat", brow=0.1, look=(0.7, 0), elbow=1,
         left=(-26, 20), right=(38, -6))
    # Hob behind her, hands in pockets, nervous
    folk(c, 180, GROUND, 1.3, t, 71, age="child", skin="#c08a5a", hair="#1c140e",
         cloth="#4a6a5a", mood="flat", brow=-0.3, look=(0.5, 0.1), left=(-18, 36), right=(20, 36))
    vignette(c, 0.5)


def s_lower(c, t, T):
    """they let the moon down on a rope; Lumen settles on the roof"""
    sky(c, SEA, 1250); stars(c, t, 5, 140, 900)
    drop = ramp(t, 0.2, 0.9)
    my = lerp(-180, 980, drop)
    c.drawLine(650, -40, 650, my - 150, ink("#9a8f6a", stroke=5))         # the rope
    # the roof
    c.drawRect(skia.Rect.MakeXYWH(0, 1120, W, H - 1120), ink("#2a2338"))
    c.save(); tp = skia.Path(); tp.moveTo(0, 1120); tp.lineTo(540, 980); tp.lineTo(1080, 1120); tp.close()
    c.drawPath(tp, ink("#352c44")); c.restore()
    moongirl(c, 650, my, 0.85, t)
    # Sia and Hob on the roof, reaching up
    folk(c, 330, 1300, 1.25, t, 70, age="child", girl=True, skin="#c08a5a", hair="#2a1a14",
         cloth="#8a5a8a", mood="smile", look=(0.7, -0.4), elbow=1, left=(-24, -40), right=(34, -60))
    folk(c, 900, 1300, 1.2, t, 71, age="child", skin="#c08a5a", hair="#1c140e",
         cloth="#4a6a5a", mood="open", look=(-0.7, -0.4), elbow=1, left=(-30, -60), right=(28, -40))
    vignette(c, 0.5)


def s_cards(c, t, T):
    """Hob and Lumen play cards on the roof by her light; Hob laughs out loud"""
    sky(c, SEA, 1250); stars(c, t, 5, 120, 900); moon(c, 180, 240, 40)
    c.drawRect(skia.Rect.MakeXYWH(0, 1150, W, H - 1150), ink("#2a2338"))
    moongirl(c, 720, 1480, 0.8, t)
    glow(c, 540, 1300, 520, "#ffe3a0", 0.3)
    # the cards laid between them
    for k, cx in enumerate((470, 520, 570)):
        c.save(); c.translate(cx, 1420); c.rotate((k - 1) * 10)
        c.drawRect(skia.Rect.MakeXYWH(-24, -34, 48, 68), ink("#f0ead8")); c.restore()
    # Hob, laughing, holding a fan of cards
    hh = folk(c, 330, GROUND, 1.4, t, 71, age="child", skin="#c08a5a", hair="#1c140e",
              cloth="#4a6a5a", mood="smile", brow=0.3, look=(0.8, 0.1), elbow=1,
              left=(-26, 18), right=(40, -6))[1]
    for k in range(3):
        c.save(); c.translate(hh[0], hh[1]); c.rotate(-20 + k * 20)
        c.drawRect(skia.Rect.MakeXYWH(-16, -50, 32, 50), ink("#f0ead8")); c.restore()
    vignette(c, 0.5)


def s_tide(c, t, T):
    """without the moon the sea forgets; Queen Tide comes up the high street in a rage"""
    sky(c, ["#0a1024", "#121a3a", "#20305a"], 1100)
    r = random.Random(9)
    for i, x in enumerate((-30, 250, 530, 810, 1090)):
        house(c, x, 1100, 250, r.choice([420, 500]), "#1a2a50", "#101a3c", 40 + i, t, 0.4)
    rise = ramp(t, cue(1, T * 0.2), cue(1, T * 0.8))
    tide(c, 600, 1180, 1.9, t, rage=1.0)
    seawater(c, lerp(1360, 1180, rise), t, a=0.9)
    tint(c, "#0a2030", 0.2 * rise)
    vignette(c, 0.6)


def s_plea(c, t, T):
    """Sia pleads, water at her chin; Widow Ash wades out in her nightdress"""
    sky(c, ["#0e1430", "#1a2448", "#2a3a62"], 1150)
    tide(c, 820, 1150, 1.7, t, rage=0.3)
    # Sia, small, water near her chin
    folk(c, 330, GROUND, 1.4, t, 70, age="child", girl=True, skin="#c08a5a", hair="#2a1a14",
         cloth="#8a5a8a", mood="open", brow=-0.4, look=(0.7, -0.2), elbow=1,
         left=(-28, -20), right=(38, -20))
    # Widow Ash wading in, nightdress pale
    folk(c, 560, GROUND - 40, 1.5, t, 72, age="adult", girl=True, skin="#d8bfa6", hair="#d6d0c8",
         cloth="#e6e0d6", dress="robe", mood="flat", brow=-0.2, look=(0.5, 0), elbow=1,
         left=(-30, -30), right=(44, -30))
    seawater(c, 1180, t, a=0.9)
    vignette(c, 0.55)


def s_calm(c, t, T):
    """Queen Tide sees Hob holding the moon's hand; the anger — and the water — go out of her"""
    sky(c, ["#141a3a", "#2a3358", "#4a5a84"], 1200)
    fall = ramp(t, cue(1, T * 0.3), cue(1, T * 0.8))
    tide(c, 840, 1200, 1.7 - 0.2 * fall, t, rage=1 - fall)
    # Hob holding Lumen's hand, centre
    moongirl(c, 560, 1480, 0.7, t)
    folk(c, 380, GROUND, 1.35, t, 71, age="child", skin="#c08a5a", hair="#1c140e",
         cloth="#4a6a5a", mood="smile", look=(0.6, 0), elbow=1, left=(-24, 20), right=(44, 40))
    seawater(c, lerp(1180, 1420, fall), t, a=0.9 * (1 - 0.3 * fall))
    glow(c, 560, 1300, 460, "#ffe3a0", 0.25)
    vignette(c, 0.5)


def s_war(c, t, T):
    """Hob at the war; a bit of extra light, out of its proper place, over his tent"""
    sky(c, ["#0c1024", "#161c36", "#2a2f44"], 1250)
    stars(c, t, 5, 200, 1000); moon(c, 220, 260, 44)
    hills(c, 1150, 90, "#141828", 3)
    cobbles(c, 1420, H, "#171420")
    # a soldier's tent
    tp = skia.Path(); tp.moveTo(540, 1420); tp.lineTo(760, 1250); tp.lineTo(980, 1420); tp.close()
    c.drawPath(tp, ink("#4a4436")); c.drawLine(760, 1250, 760, 1420, ink("#2e2a20", stroke=5))
    # the extra moonlight, hanging just above the tent, where no light should be
    glow(c, 760, 1060, 240, "#ffe9a6", 0.5); moon(c, 760, 1060, 28)
    # Hob, looking up
    folk(c, 760, 1420, 1.1, t, 71, age="adult", skin="#c08a5a", hair="#1c140e",
         cloth="#5a5a44", dress="coat", mood="flat", look=(0, -0.7), left=(-22, 30), right=(24, 30))
    vignette(c, 0.6)


def s_home(c, t, T):
    """when Hob walks home at last, she lights the whole road"""
    sky(c, ["#161a3a", "#2e3058", "#6a5a7a"], 1200)
    moon(c, 820, 230, 70); glow(c, 820, 230, 420, "#ffe9a6", 0.4)
    skyline(c, 1120, "#1a1e40", t, 7, 30, 1.0, 0.3)
    # the road home, lit all the way down
    rp = skia.Path(); rp.moveTo(420, 1200); rp.lineTo(660, 1200); rp.lineTo(W, H); rp.lineTo(80, H); rp.close()
    c.drawPath(rp, ink(shader=linear((0, 1200), (0, H), ["#6a5a3a", "#b89a5a", "#e8cf8a"])))
    glow(c, 540, 1500, 700, "#ffe9a6", 0.3)
    # Hob walking home
    folk(c, 540, 1560, 1.5, t, 71, age="adult", skin="#c08a5a", hair="#1c140e",
         cloth="#5a5a44", dress="coat", mood="smile", brow=0.2, look=(0, -0.2),
         phase=walk(t * 220, 150), stride=150, left=(-24, 20), right=(26, 20))
    vignette(c, 0.45)


FILM = [(s_town, 6), (s_rent, 6), (s_lower, 6), (s_cards, 5), (s_tide, 6),
        (s_plea, 5), (s_calm, 5), (s_war, 5), (s_home, 6)]
BLACK = {0: (0.8, 0), 4: (0.3, 0), 8: (0, 0.7)}

if __name__ == "__main__":
    run(FILM, BLACK, __file__)
