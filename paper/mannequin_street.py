"""Mannequin Street (In This Town #53). Silent paper-puppet film.

python mannequin_street.py OUT.mp4            the whole film
python mannequin_street.py OUT.jpg --stills   a contact sheet of every shot
"""
from paper_film import cue, run
from paper_kit import *

DUSK = ["#2a2e3e", "#3c4254", "#5a5064"]
DAWN = ["#3a3348", "#6a5a66", "#c89a84"]
GROUND = 1600
PORC = "#ece4d6"          # mannequin porcelain


def shopfront(c, x, w, base, seed, lit=0.0, flood=1.0):
    """one shut shop: a dark window, a door, and the floodline stain"""
    r = random.Random(seed)
    top = base - 560
    c.drawRect(skia.Rect.MakeXYWH(x, top, w, 560), ink(mix("#39404e", "#2c313d", r.random())))
    c.drawRect(skia.Rect.MakeXYWH(x, top, w, 20), ink("#4a5160"))        # lintel
    # the display window
    wx, wy, ww, wh = x + 24, top + 70, w - 48, 300
    c.drawRect(skia.Rect.MakeXYWH(wx, wy, ww, wh), ink("#161a24"))
    c.drawRect(skia.Rect.MakeXYWH(wx, wy, ww, wh), ink("#5a6474", stroke=8))
    if lit:
        c.drawRect(skia.Rect.MakeXYWH(wx, wy, ww, wh), ink("#2a2f3e", a=lit))
    # door
    c.drawRect(skia.Rect.MakeXYWH(x + w / 2 - 44, base - 150, 88, 150), ink("#20242e"))
    # the floodline, a brown tide-mark across the whole front
    fy = base - 150 * flood
    c.drawRect(skia.Rect.MakeXYWH(x, fy, w, 6), ink("#6a5238", a=0.7))
    c.drawRect(skia.Rect.MakeXYWH(x, fy, w, 150 * flood), ink("#3a3024", a=0.18))
    return (wx + ww / 2, wy + wh)                                          # centre of the window floor


def manne(c, x, y, s, seed, suit=False, dress=False, skin=PORC, cloth="#6a6f7c",
          hair="#3a3038", look=(0, 0), tache=False, arm=1.0, wet=0.0, raise_=0.0):
    """a mannequin: a person, but still, pale and jointed"""
    folk(c, x, y, s, 0.0, seed, age="adult", girl=dress, skin=skin, hair=hair,
         cloth=cloth, dress="robe" if dress else ("coat" if suit else ""),
         mood="flat", brow=0.0, shut=0.35, trance=1, look=look, elbow=1,
         left=(-24 * arm, 18), right=(26, 18 - 60 * raise_))
    if tache:                                                              # Reggie's felt-tip moustache
        c.drawRect(skia.Rect.MakeXYWH(x - 20 * s, y - 318 * s, 40 * s, 7 * s), ink("#1a1410"))
    if wet:
        c.drawRect(skia.Rect.MakeXYWH(x - 30 * s, y - 300 * s, 60 * s, 300 * s), ink("#3a5a74", a=0.2 * wet))


def street(c, t, lit=0.0, flood=1.0, y=GROUND):
    """the row of nine shut shops"""
    xs = [-40, 230, 500, 770, 1040]
    pts = []
    for i, x in enumerate(xs):
        pts.append(shopfront(c, x, 250, y, 30 + i, lit=lit, flood=flood))
    return pts


# ---------------------------------------------------------------- scenes
def s_street(c, t, T):
    """FRONT CUT of the whole abandoned Mannequin Street at dusk"""
    sky(c, DUSK, 1150)
    stars(c, t, 5, 50, 700); moon(c, 820, 230, 58)
    clouds(c, t, "#3a3346", 300, 4, 3, 0.5)
    skyline(c, 1070, "#262b38", t, 7, 30, 1.1, 0.25)
    wins = street(c, t, lit=0.0, flood=1.0, y=1150)
    cobbles(c, 1150, H, "#232833")
    fog(c, t, 1180, "#2e3442", 0.4, 7, 2, tall=70)
    # a single pale shape stands in the last window
    manne(c, 1150, 1150 - 240, 0.9, 99, dress=True, cloth="#9a5c64", look=(-0.3, 0))
    vignette(c, 0.55)


def s_jacket(c, t, T):
    """Tariku, on his round, sees a mannequin wearing his lost blue jacket"""
    sky(c, DUSK, 1150); moon(c, 820, 230, 50)
    street(c, t, lit=0.0, flood=1.0, y=1150)
    cobbles(c, 1150, H, "#232833")
    # a mannequin in the near window, in Tariku's blue jacket
    c.drawRect(skia.Rect.MakeXYWH(150, 520, 300, 320), ink("#141822"))
    c.drawRect(skia.Rect.MakeXYWH(150, 520, 300, 320), ink("#5a6474", stroke=8))
    manne(c, 300, 840, 0.95, 50, cloth="#3a6aa8", look=(0.4, 0))           # blue jacket
    # Tariku below, a parcel under one arm, staring up
    ph = folk(c, 760, GROUND, 1.45, t, 1, age="child", skin="#8a5a38", hair="#1c140e",
              cloth="#7a8a4a", mood="flat", brow=-0.2, look=(-0.8, -0.3), elbow=1,
              left=(-30, 10), right=(34, 8))[0]
    c.drawRect(skia.Rect.MakeXYWH(ph[0] - 42, ph[1] - 24, 80, 54), ink("#9a7a4a"))  # the parcel
    c.drawRect(skia.Rect.MakeXYWH(ph[0] - 42, ph[1] - 4, 80, 6), ink("#6a5230"))
    vignette(c, 0.5)


def s_photos(c, t, T):
    """Ulla photographs; Reggie draws a moustache on Mr. Dapper"""
    sky(c, DUSK, 1150); moon(c, 180, 240, 48)
    c.drawRect(skia.Rect.MakeXYWH(0, 0, W, 1200), ink("#2a2f3c"))          # inside the shop
    c.drawRect(skia.Rect.MakeXYWH(60, 240, 520, 620), ink("#12161f"))      # the big window
    c.drawRect(skia.Rect.MakeXYWH(60, 240, 520, 620), ink("#4a5262", stroke=10))
    cobbles(c, 1200, H, "#20242e")
    # Mr. Dapper, the tall one in the suit, with a fresh felt-tip moustache
    manne(c, 320, 1180, 1.35, 55, suit=True, cloth="#2e3550", hair="#201a22",
          look=(0.3, 0), tache=(t > cue(1, T * 0.4)))
    # Reggie, reaching up with the marker
    rh = folk(c, 540, GROUND, 1.35, t, 2, age="adult", skin="#c89a74", hair="#2a1c14",
              cloth="#8a4a3a", mood="smile", look=(-0.7, -0.2), elbow=1,
              left=(-24, 20), right=(-46, -118))[1]
    c.drawRect(skia.Rect.MakeXYWH(rh[0] - 4, rh[1] - 6, 8, 40), ink("#1a1410"))  # the marker
    # Ulla, camera to her eye
    uh = folk(c, 860, GROUND, 1.4, t, 3, girl=True, skin="#e2c6a4", hair="#3a2a20",
              cloth="#5a6a8a", mood="flat", look=(-0.8, 0), elbow=1,
              left=(-28, -58), right=(30, -58))[1]
    c.drawRect(skia.Rect.MakeXYWH(uh[0] - 44, uh[1] - 34, 90, 64), ink("#20242c"))   # camera body
    c.drawCircle(uh[0] + 24, uh[1] - 2, 20, ink("#44506a"))                          # lens
    if (t * 2) % 2 < 0.3:
        c.drawRect(skia.Rect.MakeXYWH(0, 0, W, H), ink("#ffffff", a=0.3))            # flash
    vignette(c, 0.5)


def s_series(c, t, T):
    """the forty photos, laid in order: the Window Lady creeps toward the glass"""
    sky(c, ["#1c2029", "#262b36", "#343a46"], H)
    c.drawRect(skia.Rect.MakeXYWH(0, 980, W, H - 980), ink("#3a3630"))     # a table
    cols = 4
    for i in range(8):
        col, row = i % cols, i // cols
        px = 110 + col * 230; py = 360 + row * 360
        c.save(); c.translate(px, py); c.rotate(math.sin(i * 1.7) * 3)
        c.drawRect(skia.Rect.MakeXYWH(-96, -120, 192, 240), ink("#d8cfbe"))    # photo paper
        c.drawRect(skia.Rect.MakeXYWH(-80, -104, 160, 180), ink("#10131a"))    # the window, in shot
        near = i / 7.0                                                          # 0 far .. 1 at the glass
        manne(c, 0, lerp(50, 74, near), lerp(0.18, 0.34, near), 70 + i,
              dress=True, cloth="#9a5c64", look=(0, 0))
        c.restore()
    vignette(c, 0.5)


def s_yvonne(c, t, T):
    """Old Yvonne: 'I carried them upstairs, one by one. They kept me company for thirty years.'"""
    sky(c, ["#241d2c", "#352a38", "#4a3a42"], 1150); moon(c, 840, 250, 50)
    street(c, t, lit=0.0, flood=1.0, y=1150)
    cobbles(c, 1150, H, "#221c26")
    glow(c, 300, 1250, 320, "#e8b06a", 0.3)
    lantern(c, 300, 1250, t, 1.1, on=1)                                    # her lantern on the ground
    # Yvonne, old, one hand raised in warning
    folk(c, 560, GROUND, 1.5, t, 4, girl=True, skin="#d8bfa6", hair="#d6d0c8",
         cloth="#4a4654", dress="robe", mood="flat", brow=-0.5, look=(0.6, -0.1), elbow=1,
         left=(-28, 24), right=(44, -74))
    # a memory of her carrying a mannequin, faint behind her
    c.save()
    folk(c, 860, GROUND, 1.3, 0.0, 5, girl=True, skin="#d8bfa6", hair="#d6d0c8",
         cloth="#4a4654", dress="robe", mood="smile", look=(-0.4, 0), elbow=1,
         left=(-40, -30), right=(40, -40))
    manne(c, 900, GROUND - 180, 0.7, 6, cloth="#7a6a5a", look=(0, 0.3))
    c.drawRect(skia.Rect.MakeXYWH(0, 0, W, H), ink("#241d2c", a=0.4))       # push the memory back
    c.restore()
    vignette(c, 0.55)


def s_flood(c, t, T):
    """the dam goes; the water comes round the corner like a wall"""
    sky(c, ["#1a2230", "#26303e", "#38424e"], 1050)
    street(c, t, lit=0.0, flood=1.0, y=1050)
    wall = ramp(t, cue(1, T * 0.3), cue(1, T * 0.7))
    # the running figures, mid-flight
    for i, (sx, sk, hair, cl) in enumerate([(430, 1, "#1c140e", "#7a8a4a"),
                                            (600, 2, "#2a1c14", "#8a4a3a"),
                                            (770, 3, "#3a2a20", "#5a6a8a")]):
        folk(c, sx, 1400, 1.35, t, sk, age="child" if i == 0 else "adult",
             skin="#c89a74", hair=hair, cloth=cl, mood="open", brow=-0.5, look=(-0.8, -0.1),
             left=(-34, -50), right=(46, -40), phase=walk(t * 340 + i, 150), stride=160)
    # the wall of water sweeping in from the right
    wx = lerp(W + 300, 300, wall)
    wp = skia.Path(); wp.moveTo(wx, H); wp.lineTo(wx, 500)
    wp.quadTo(wx + 180, 300, wx + 360, 560); wp.lineTo(W + 400, H); wp.close()
    c.drawPath(wp, ink(shader=linear((wx, 400), (wx, H), ["#6a8ab0", "#28405c", "#101c2c"])))
    for k in range(10):                                                    # foam
        c.drawCircle(wx + random.Random(k).uniform(-20, 120), 520 + k * 120, 30, ink("#cfe0ff", a=0.5))
    tint(c, "#14202e", 0.25 * wall)
    vignette(c, 0.6)


def s_roof(c, t, T):
    """they wake on the roof, all in a row, dry, coats tucked under their heads"""
    sky(c, DAWN, 1250)
    stars(c, t, 5, 20, 400); sun = glow(c, 880, 320, 460, "#ffcf8a", 0.4)
    c.drawRect(skia.Rect.MakeXYWH(0, 1150, W, H - 1150), ink("#4a4048"))   # the rooftop
    c.drawRect(skia.Rect.MakeXYWH(0, 1150, W, 18), ink("#5c525a"))
    # the empty street far below, windows dark and bare
    for i in range(5):
        c.drawRect(skia.Rect.MakeXYWH(40 + i * 210, 1040, 150, 90), ink("#161a22"))
    # the three, lying in a row, coats under their heads
    for i, (sx, sk, hair) in enumerate([(300, 1, "#1c140e"), (560, 2, "#2a1c14"), (820, 3, "#3a2a20")]):
        c.save(); c.translate(sx, 1230); c.rotate(-90)                     # laid down
        folk(c, 0, 0, 1.15, 0.0, sk, age="child" if i == 0 else "adult", skin="#c89a74",
             hair=hair, cloth=["#7a8a4a", "#8a4a3a", "#5a6a8a"][i], mood="flat", shut=0.7,
             look=(0, 0), left=(-24, 18), right=(26, 18))
        c.restore()
        c.drawRect(skia.Rect.MakeXYWH(sx - 70, 1150, 90, 30), ink("#6a5a4a"))   # the folded coat pillow
    vignette(c, 0.5)


def s_lady(c, t, T):
    """upstairs, the Window Lady at the banister, one arm missing, still wet"""
    sky(c, DAWN, 1250)
    c.drawRect(skia.Rect.MakeXYWH(0, 0, W, 1300), ink("#3a3340"))          # the landing wall
    c.drawRect(skia.Rect.MakeXYWH(120, 1180, W - 240, 24), ink("#5a4a3e"))  # banister rail
    for x in range(160, W - 160, 90):
        c.drawRect(skia.Rect.MakeXYWH(x, 1180, 16, 240), ink("#463a30"))   # balusters
    cobbles(c, 1420, H, "#241e28")
    glow(c, 560, 700, 500, "#e8b884", 0.25)
    # the Window Lady, one arm gone, water still running off her
    manne(c, 560, 1180, 1.7, 99, dress=True, cloth="#9a5c64", hair="#2a2026",
          look=(0.1, -0.2), arm=0.0, wet=1.0)
    for k in range(6):                                                     # drips
        c.drawCircle(470, 1000 + ((t * 200 + k * 60) % 380), 5, ink("#9ac0e0", a=0.6))
    vignette(c, 0.5)


def s_sew(c, t, T):
    """Yvonne sews her a new sleeve, with roses"""
    sky(c, DAWN, 1250)
    c.drawRect(skia.Rect.MakeXYWH(0, 0, W, 1300), ink("#473a44"))
    cobbles(c, 1300, H, "#2a222c")
    glow(c, 540, 900, 520, "#f0c088", 0.3)
    # the Window Lady, seated calm, a new rose sleeve on the missing arm
    manne(c, 420, 1320, 1.45, 99, dress=True, cloth="#9a5c64", hair="#2a2026", look=(0.4, 0), arm=0.0)
    c.save(); c.translate(300, 1140)                                       # the new sleeve, roses on it
    c.drawRect(skia.Rect.MakeXYWH(-26, 0, 52, 150), ink("#b86a72"))
    for ry in (30, 70, 110):
        c.drawCircle(0, ry, 11, ink("#e88a94")); c.drawCircle(0, ry, 5, ink("#f6c6cc"))
    c.restore()
    # Yvonne, needle in hand, leaning in
    yh = folk(c, 720, GROUND, 1.45, t, 4, girl=True, skin="#d8bfa6", hair="#d6d0c8",
              cloth="#4a4654", dress="robe", mood="smile", look=(-0.8, 0.1), lean=-8, elbow=1,
              left=(-28, 22), right=(-40, -10))[1]
    c.drawLine(yh[0], yh[1], yh[0] - 30, yh[1] - 20, ink("#d8d0c0", stroke=3))  # the thread
    vignette(c, 0.5)


FILM = [(s_street, 6), (s_jacket, 6), (s_photos, 6), (s_series, 5), (s_yvonne, 5),
        (s_flood, 6), (s_roof, 6), (s_lady, 6), (s_sew, 5)]
BLACK = {0: (0.8, 0), 5: (0, 0.5), 6: (0.5, 0), 8: (0, 0.7)}

if __name__ == "__main__":
    run(FILM, BLACK, __file__)
