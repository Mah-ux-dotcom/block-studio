"""The Last Vampire in America: Mercy Brown, Exeter, Rhode Island, 1892. Silent paper-puppet film."""
from paper_film import cue, run
from paper_kit import *

BLACKS = ("#2e3140", "#3a3038", "#2c3a3a", "#43352c", "#353048")
PALE = "#e9d3c0"


def man(c, x, y, s, t, seed, **k):
    k = {"age": "adult", "girl": False, "dress": "coat", "skin": PALE, "hat": "wide", "hat_col": "#2a2430", "cloth": BLACKS[seed % 5], "mood": "sad", "brow": -0.8, **k}
    return folk(c, x, y, s, t, seed, **k)


def woman(c, x, y, s, t, seed, **k):
    k = {"age": "adult", "girl": True, "dress": "robe", "skin": PALE, "hat": "hood", "hat_col": "#5a4650", "cloth": BLACKS[(seed + 2) % 5], "mood": "sad", "brow": -0.9, **k}
    return folk(c, x, y, s, t, seed, **k)


def night(c, t, cam):
    sky(c, ["#080b22", "#1b2350", "#3c4478"], 1300)
    stars(c, t, 5, 90, 800)
    with layer(c, cam, 0.15):
        moon(c, 800, 330, 80)
        clouds(c, t, "#262c58", 450, 5, 6, 0.6)
    with layer(c, cam, 0.5):
        hills(c, 1080, 45, "#5c6a9c", 4, low="#39426e")
        pines(c, 1120, "#25305a", 6, 16, (0.7, 1.4), t)


def yard(c, t, cam, seed=2):
    """The graveyard on Chestnut Hill, deep in snow."""
    night(c, t, cam)
    with layer(c, cam, 0.8):
        bare_tree(c, 110, 1290, 1.5, "#14162e", seed, t)
        bare_tree(c, 1010, 1270, 1.2, "#14162e", seed + 3, t)
        hills(c, 1260, 16, "#aab6de", 7, low="#6f7bb0")
        for i, x in enumerate((60, 250, 430, 640, 830, 1020)):
            tombstone(c, x, 1310 + (i % 2) * 34, 0.75, "#6a7092", i % 3 == 1, True, (i * 37) % 9 - 4)


def dig(c, x, y, s, t, seed, way=1):
    """A man with a shovel, and the earth he throws."""
    u = (t * 0.62 + seed * 0.37) % 1
    k = math.sin(u * TAU)
    a, b = man(c, x, y, s, t, seed, way=way, lean=10 + 10 * k, look=(0.5, 0.9), left=(30, 60 + 26 * k), right=(74, 96 + 34 * k))
    dx, dy = b[0] - a[0], b[1] - a[1]
    d = math.hypot(dx, dy) or 1
    ex, ey = b[0] + dx / d * 120 * s, b[1] + dy / d * 120 * s
    c.drawLine(a[0] - dx * 0.4, a[1] - dy * 0.4, ex, ey, ink("#7a5230", stroke=12 * s))
    with at(c, ex, ey, s, turn=math.degrees(math.atan2(dy, dx)) - 90):
        cut(c, smooth([(-24, -8), (24, -8), (25, 38), (0, 62), (-25, 38)]), "#8b90a4")
    if u > 0.45:
        v = (u - 0.45) / 0.55
        r = random.Random(seed)
        for _ in range(9):
            c.drawCircle(ex + way * (60 + r.uniform(0, 170)) * v, ey - 330 * v * r.uniform(0.6, 1.1) + 420 * v * v, r.uniform(5, 13), ink("#3b2a26", 1 - v * 0.5))


def s_dig(c, t, T):
    cam = (-20 + 40 * t / T, 0, 1.02 + 0.09 * t / T)
    yard(c, t, cam)
    with layer(c, cam, 1):
        hills(c, 1420, 10, "#c6d0f0", 3, low="#5b659a")
        tombstone(c, 540, 1500, 1.5, "#8a90b0", 0)
        c.drawPath(smooth([(250, 1590), (400, 1540), (700, 1540), (850, 1595), (700, 1660), (380, 1660)]), ink("#120d18"))
        c.drawPath(smooth([(860, 1640), (930, 1540), (1010, 1530), (1090, 1640)]), ink("#3b2a2a"))
        man(c, 115, 1560, 1.05, t, 5, look=(0.9, 0.5), right=(62, 20), hat_col="#3a2a26")
        lantern(c, 178, 1395, t, 0.75)
        dig(c, 330, 1650, 1.25, t, 1)
        dig(c, 780, 1660, 1.25, t, 7, -1)
        c.drawPath(smooth([(-100, 1700), (300, 1668), (760, 1672), (1200, 1700), (1200, 2300), (-100, 2300)]), ink(shader=linear((0, 1660), (0, 2000), ["#9aa6d4", "#2a3060"])))
    snow(c, t)


def s_family(c, t, T):
    """The family portrait: one by one, they go."""
    cam = (0, 0, 1.0 + 0.1 * t / T)
    with layer(c, cam, 1):
        c.drawRect(skia.Rect(-300, -300, 1400, 2300), ink(shader=linear((0, 0), (0, 1700), ["#3d3340", "#5a4648"])))
        for x in range(-280, 1400, 62):
            c.drawLine(x, -300, x, 1450, ink("#2c2430", 0.55, stroke=12))
            for y in range(-200, 1450, 110):
                c.drawCircle(x + 31, y + (x // 62 % 2) * 55, 7, ink("#7a5f58", 0.4))
        c.drawRect(skia.Rect(80, 340, 1000, 1190), ink("#0a070c", 0.5, blur=20))
        cut(c, poly([(70, 320), (1010, 320), (1010, 1170), (70, 1170)]), "#8a6632")
        c.drawRect(skia.Rect(112, 362, 968, 1128), ink(shader=radial(540, 700, 620, ["#b9a27c", "#6d5a48"])))
        c.save()
        c.clipRect(skia.Rect(112, 362, 968, 1128))
        d = cue(2, 1.3) + 0.4
        gone = [0, ramp(t, d, d + 0.7), ramp(t, d + 0.8, d + 1.5), ramp(t, d + 1.6, d + 2.4), 0]
        cast = [(man, 250, 4, {"hat": "", "hair": "#6d5140"}), (woman, 420, 1, {"hat": "", "hair": "#5a3420"}), (woman, 575, 3, {"hat": "", "hair": "#8c4a24", "cloth": "#5a4a6a"}), (woman, 725, 6, {"hat": "", "hair": "#2a1c1c", "cloth": "#7a3a44"}), (man, 870, 8, {"hat": "", "hair": "#5a3420", "beard": False})]
        for (who, x, seed, k), g in zip(cast, gone):
            c.saveLayer(None, ink("#000000", 1 - 0.93 * g))
            who(c, 540 + (x - 560) * 1.12, 1330 if x != 575 else 1370, 1.5, t, seed, mood="flat", brow=-0.4, look=(0.2, 0), **k)
            c.restore()
        c.drawRect(skia.Rect(112, 362, 968, 1128), ink("#a07a48", 0.2))
        c.restore()
        c.drawRect(skia.Rect(112, 362, 968, 1128), ink("#4a3218", stroke=9))
        c.drawRect(skia.Rect(-300, 1440, 1400, 1490), ink("#6a4630"))
        c.drawRect(skia.Rect(-300, 1486, 1400, 2300), ink(shader=linear((0, 1486), (0, 1950), ["#4a3022", "#1a100c"])))
        for i, x in enumerate((250, 420, 575, 725, 870)):
            g = gone[i]
            if g < 0.9:
                candle(c, x, 1440, t + i, 0.9, 330)
            else:
                with at(c, x, 1440, 0.9):
                    cut(c, poly([(-13, 0), (-13, -82), (13, -78), (13, 0)]), "#cfc4aa")
                    cut(c, smooth([(-36, -2), (0, 9), (36, -2), (28, 10), (-28, 10)]), "#8a6a35")
                smoke(c, x, 1360, t + i, "#c9c2d0", 0.5, 0.5)
    tint(c, "#8c88b8", 0.3)


def s_sick(c, t, T):
    cam = (15 - 30 * t / T, 60, 1.08 + 0.08 * t / T)
    with layer(c, cam, 1):
        c.drawRect(skia.Rect(-300, -300, 1400, 1430), ink(shader=linear((0, 0), (0, 1430), ["#3c3a4e", "#66586a"])))
        for x in range(-280, 1400, 120):
            c.drawLine(x, -300, x, 1430, ink("#332f42", stroke=5))
        c.save()
        box = skia.Rect(380, 420, 720, 830)
        c.clipRect(box)
        c.drawRect(box, ink(shader=linear((0, 420), (0, 830), ["#101638", "#3e4a80"])))
        for i, x in enumerate((420, 520, 620)):  # three graves out there in the snow
            g = ramp(t, cue(i, 0.5 + i * 1.5), cue(i, 0.5 + i * 1.5) + 0.8)
            if g:
                c.saveLayer(None, ink("#000000", g))
                tombstone(c, x + 30, 806, 0.62, "#9aa2c4", i == 1)
                c.restore()
        c.drawRect(skia.Rect(380, 800, 720, 830), ink("#cdd8f4"))
        snow(c, t, 130, 5, 90)
        c.restore()
        c.drawRect(box, ink("#2a2028", stroke=24))
        c.drawLine(550, 420, 550, 830, ink("#2a2028", stroke=11))
        c.drawLine(380, 610, 720, 610, ink("#2a2028", stroke=11))
        c.drawRect(skia.Rect(-300, 1430, 1400, 2300), ink(shader=linear((0, 1430), (0, 1950), ["#4c3a38", "#171014"])))
        cough = max(0, math.sin(t * 9)) * (1 if (t % 3) > 1.7 else 0)
        # father keeps watch
        man(c, 880, 1600, 1.35, t, 4, way=-1, hat="", hair="#7a6a60", look=(0.8, 0.5), right=(40, 84), left=(24, 148))
        # the bed
        cut(c, poly([(40, 1090), (110, 1090), (110, 1690), (40, 1690)]), "#5a3826")
        cut(c, smooth([(120, 1330), (130, 1250), (330, 1240), (360, 1340)]), "#ece6da")
        with at(c, 545, 1425 - 9 * cough, 1, turn=-76 + 9 * cough):
            folk(c, 0, 178, 1.28, t, 8, age="adult", girl=False, dress="robe", hat="", hair="#5a3420", beard=False, cloth="#e6e0d4", skin="#dfd2c8", mood="open" if cough > 0.2 else "sad", brow=-1, shut=1 if cough > 0.2 else 0.45, look=(0.3, -0.2))
        cut(c, smooth([(300, 1390), (420, 1345), (700, 1330), (790, 1385), (800, 1560), (300, 1560)]), "#6d5a80")
        for k in range(4):
            c.drawPath(smooth([(360 + k * 110, 1372), (380 + k * 110, 1450), (365 + k * 110, 1555)], False), ink("#4a3c5c", 0.7, stroke=6))
        cut(c, poly([(90, 1540), (820, 1540), (820, 1620), (90, 1620)]), "#5a3826")
        cut(c, poly([(790, 1290), (840, 1290), (840, 1700), (790, 1700)]), "#5a3826")
        cut(c, poly([(-60, 1420), (30, 1420), (30, 1700), (-60, 1700)]), "#4a2c1e")
        candle(c, -10, 1420, t, 1, 560)
    tint(c, "#a0a0d0", 0.35)
    glow(c, 60, 1330, 620, "#ff9f3d", 0.3)


def s_whisper(c, t, T):
    with layer(c, (0, 40, 1.06 + 0.08 * t / T), 1):
        c.drawRect(skia.Rect(-300, -300, 1400, 1450), ink(shader=radial(540, 1100, 1000, ["#a87848", "#3c2620", "#1a1216"])))
        for y in range(-240, 1450, 118):
            c.drawLine(-300, y, 1400, y, ink("#2a1814", 0.7, stroke=6))
        # what they are afraid of, on the wall behind them
        k = ramp(t, 0.8, T * 0.8)
        c.saveLayer(None, ink("#000000", 0.75 * k))
        with at(c, 560, 1330, 1.0 + 0.22 * k):
            sh = "#0b070b"
            c.drawPath(smooth([(-210, 200), (-250, -260), (-170, -520), (-80, -590), (0, -760), (80, -590), (170, -520), (250, -260), (210, 200)]), ink(sh, blur=6))
            for q in (-1, 1):
                w = 14 * math.sin(t * 3)
                c.drawPath(smooth([(q * 170, -470), (q * 370, -560 + w), (q * 430, -420 + w)], False), ink(sh, stroke=62, blur=5))
                for j in range(4):
                    c.drawLine(q * 430, -420 + w, q * (400 + j * 38), -280 + w - j * 14, ink(sh, stroke=15, blur=3))
                c.drawCircle(q * 34, -640, 11, ink("#d8542a", 0.9))
        c.restore()
        c.drawRect(skia.Rect(-300, 1450, 1400, 2300), ink("#24160f"))
        man(c, 160, 1680, 1.45, t, 2, look=(0.9, -0.1), mood="talk", right=(66, 10), skin=PALE)
        woman(c, 920, 1690, 1.4, t, 5, way=-1, look=(0.8, -0.1), mood="open", right=(10, -22), left=(-10, 40), wide=0.6)
        man(c, 745, 1650, 1.3, t, 9, way=-1, look=(0.8, 0), mood="flat")
        woman(c, 340, 1650, 1.25, t, 11, look=(0.8, 0.2), mood="sad", wide=0.5)
        cut(c, poly([(330, 1500), (790, 1500), (820, 1548), (300, 1548)]), "#7a4c2c")
        cut(c, poly([(380, 1548), (740, 1548), (720, 1960), (400, 1960)]), "#4a2c1c")
        candle(c, 560, 1512, t, 1.3, 800)


def coffin(c, x, y, s, inside, turn=0):
    with at(c, x, y, s, turn=turn):
        p = [(-95, -150), (95, -150), (160, 60), (105, 620), (-105, 620), (-160, 60)]
        c.drawPath(poly([(a * 1.16, b * 1.05 - 10) for a, b in p]), ink("#080509", 0.6, blur=14))
        cut(c, poly([(a * 1.13, 235 + (b - 235) * 1.05) for a, b in p]), "#6a4630")
        c.drawPath(poly(p), ink(shader=linear((0, -150), (0, 620), inside)))
        c.drawPath(poly(p), ink("#2a1812", stroke=7))


def earth(c, t):
    c.drawRect(skia.Rect(-300, -300, 1400, 2300), ink(shader=radial(540, 960, 1300, ["#4a3634", "#1d1418"])))
    r = random.Random(8)
    for _ in range(170):
        x, y, q = r.uniform(-100, 1180), r.uniform(-100, 2020), r.uniform(5, 26)
        c.drawOval(skia.Rect(x, y, x + q * 1.5, y + q), ink(r.choice(["#5d4642", "#2a1c20", "#6f5a58"]), 0.55))


def s_bones(c, t, T):
    with layer(c, (0, 60 * t / T, 1.0 + 0.07 * t / T), 1):
        earth(c, t)
        for i, x in enumerate((285, 795)):
            coffin(c, x, 720, 1.4, ["#3c2c30", "#1c1216"], 2 - i * 4)
            bones(c, x, 740, 1.25, 2 - i * 4)
            o = ramp(t, 0.2 + i * 0.7, 1.1 + i * 0.7)  # the lid slides away
            if o < 1:
                with at(c, x + (-1 if i == 0 else 1) * 800 * o, 720, 1.4, turn=(1 - 2 * i) * -20 * o):
                    p = [(-108, -165), (108, -165), (176, 60), (118, 640), (-118, 640), (-176, 60)]
                    cut(c, poly(p), "#6a4630")
                    c.drawLine(0, -90, 0, 330, ink("#4a2e1e", stroke=16))
                    c.drawLine(-62, 40, 62, 40, ink("#4a2e1e", stroke=16))
        sway = 120 * math.sin(t * 0.9)
    glow(c, 540 + sway, 900, 950, "#ffb45a", 0.5)
    snow(c, t, 40, 3, 60, 0.6)


def s_mercy(c, t, T):
    with layer(c, (0, -130 * ease(t / T), 1.02 + 0.3 * ease(t / T)), 1):
        earth(c, t)
        coffin(c, 540, 640, 1.9, ["#6a5a70", "#3a2c40"])
        x, y, s = 540, 640, 1.9
        with at(c, x, y, s):
            hair = "#2a1a1c"
            cut(c, smooth([(-70, -60), (-46, -122), (0, -138), (46, -122), (70, -60), (84, 70), (92, 190), (50, 160), (-50, 160), (-92, 190), (-84, 70)]), hair)
            cut(c, smooth([(-62, 96), (-24, 66), (24, 66), (62, 96), (96, 330), (112, 600), (-112, 600), (-96, 330)]), "#e8e6f2", shade=0.3)
            for k in (-1, 0, 1):
                c.drawPath(smooth([(k * 30, 330), (k * 44, 450), (k * 62, 598)], False), ink("#a9a6c4", 0.6, stroke=5))
            limb(c, 0, 40, 0, 84, 15, 17, "#cfc4c8")
            cut(c, smooth([(-47, -52), (-28, -98), (28, -98), (47, -52), (38, 8), (0, 42), (-38, 8)]), "#e6d8d8", lit=0.25, shade=0.1)
            cut(c, smooth([(-56, -34), (-50, -102), (0, -122), (50, -102), (56, -34), (30, -78), (0, -92), (-30, -78)]), hair)
            for k in (-1, 1):
                c.drawPath(smooth([(k * 20 - 12, -30), (k * 20, -24), (k * 20 + 12, -30)], False), ink("#3a2228", stroke=4))
                c.drawCircle(k * 28, -8, 11, ink("#d8807c", 0.35))
                c.drawPath(smooth([(k * 10, -50), (k * 22, -56), (k * 34, -50)], False), ink("#4a3034", stroke=3.5))
            c.drawPath(smooth([(-2, -20), (5, -6), (-3, -4)], False), ink("#b09aa0", stroke=2.6))
            c.drawPath(smooth([(-13, 14), (0, 10), (13, 14), (0, 21)]), ink("#a83c44"))
            for q, col in ((-1, "#dcd8e8"), (1, "#e4e0ee")):  # hands folded
                limb(c, q * 62, 118, q * 66, 210, 17, 14, col)
                limb(c, q * 66, 210, q * -8, 246, 14, 11, col)
                fingers(c, q * -8, 246, 180 if q > 0 else 0, "#e6d8d8", 0.5, 0.1, 0, 0.62)
            beat = max(0, math.sin(t * 4.4)) ** 6 * ramp(t, T * 0.5, T * 0.65)
            c.drawCircle(20, 150, 24, ink("#c0202c", 0.7 * beat, blur=9))
            glow(c, 20, 150, 130, "#ff3040", 0.95 * beat)
        r = random.Random(4)
        for _ in range(36):  # frost
            fx, fy = r.uniform(230, 850), r.uniform(370, 1800)
            c.drawCircle(fx, fy, r.uniform(2, 6), ink("#eaf4ff", 0.35 + 0.35 * math.sin(t * 2 + fx)))
    glow(c, 540, 620, 900, "#a8c0ff", 0.24)
    snow(c, t, 45, 6, 60, 0.7)


def s_burn(c, t, T):
    cutaway = cue(1, T * 0.56) - 0.2
    if t < cutaway:
        cam = (0, 0, 1.03 + 0.08 * t / cutaway)
        yard(c, t, cam, 5)
        with layer(c, cam, 1):
            hills(c, 1400, 10, "#b4bfe4", 3, low="#4a5488")
            man(c, 130, 1590, 1.3, t, 1, look=(0.8, 0.5), skin=PALE)
            man(c, 950, 1600, 1.3, t, 7, way=-1, look=(0.8, 0.5), mood="flat")
            woman(c, 290, 1540, 1.1, t, 3, look=(0.8, 0.4), left=(-6, 20), right=(6, -24))
            man(c, 800, 1540, 1.12, t, 14, way=-1, look=(0.8, 0.4))
            cut(c, smooth([(330, 1690), (350, 1590), (450, 1545), (640, 1545), (740, 1600), (760, 1690), (540, 1720)]), "#5a5a74")
            c.drawPath(smooth([(360, 1600), (450, 1553), (640, 1553), (730, 1604)], False), ink("#dfe8fb", 0.8, stroke=10))
            c.drawPath(smooth([(540, 1552), (505, 1520), (518, 1492), (540, 1504), (562, 1492), (575, 1520)]), ink("#6a1420"))
            fire(c, 540, 1560, 1.25, t, 900)
        snow(c, t, 70)
        return
    v = t - cutaway
    with layer(c, (0, 0, 1.05 + 0.08 * v / (T - cutaway)), 1):
        c.drawRect(skia.Rect(-300, -300, 1400, 2300), ink(shader=radial(330, 900, 1300, ["#7a5a5a", "#30283c", "#15111e"])))
        up = ramp(t, cue(2, cutaway + 0.4), cue(2, cutaway + 0.4) + 1.0)
        hand = folk(c, 540, 2230, 4.3, t, 8, age="adult", girl=False, dress="robe", hat="", hair="#5a3420", beard=False, cloth="#d8d2c8", skin="#dccfc6", mood="flat", brow=-1, shut=1 if up > 0.85 else 0.35, look=(0.1, 0.7), elbow=0, left=(-10, 160), right=(lerp(20, -14, up), lerp(60, -13, up)))[1]
        with at(c, hand[0] - 30, hand[1] - 10, 1.7, turn=-34 * up):
            cut(c, smooth([(-52, -48), (52, -48), (44, 34), (0, 46), (-44, 34)]), "#8a7a60")
            c.drawOval(skia.Rect(-52, -60, 52, -36), ink("#2a2228"))
            c.drawOval(skia.Rect(-42, -56, 42, -40), ink("#77707c"))
        smoke(c, hand[0] - 40, hand[1] - 100, t, "#b8b0c0", 0.35, 0.8)
    glow(c, 160, 1000, 900, "#ff9f3d", 0.35)


def s_after(c, t, T):
    cam = (-30 + 60 * t / T, 0, 1.16 - 0.12 * ease(t / T))
    sky(c, ["#7f8fb4", "#b9c0d4", "#e6dcd6"], 1300)
    with layer(c, cam, 0.2):
        clouds(c, t, "#dfe3ee", 420, 6, 4, 0.7)
    with layer(c, cam, 0.5):
        hills(c, 1060, 45, "#c3cbe0", 4, low="#a6b0d0")
        pines(c, 1110, "#66769a", 6, 18, (0.7, 1.4), t)
    with layer(c, cam, 0.9):
        bare_tree(c, 90, 1330, 1.8, "#3c3a52", 5, t)
        hills(c, 1290, 14, "#e6ebf6", 7, low="#c0c9e0")
        birds(c, t, 100, 700, 5, "#2a2a40")
    with layer(c, cam, 1):
        for i, x in enumerate((170, 355, 540, 725)):
            new = i == 3
            tombstone(c, x, 1560, 1.35, "#7f86a0" if not new else "#a9aec2", 0, not new, (-3, 2, -1, 0)[i])
        cut(c, smooth([(630, 1572), (665, 1540), (785, 1540), (825, 1572), (805, 1610), (655, 1610)]), "#6a5048")
        for x in (540,):  # someone left flowers for Mercy
            for k in range(5):
                a = -1.2 + k * 0.6
                c.drawLine(x, 1590, x + 34 * a, 1548 - 9 * (2 - abs(k - 2)), ink("#4a6a4a", stroke=5))
                c.drawCircle(x + 34 * a, 1545 - 9 * (2 - abs(k - 2)), 11, ink("#c0404a"))
        shadow(c, 960, 1665, 90, 0.25)
        man(c, 960, 1665, 1.35, t, 4, way=-1, look=(0.7, 0.7), hat="wide", lean=5, left=(20, 84), right=(6, 86), hair="#7a6a60")
    snow(c, t, 70, 3, 80, 0.9)


def s_scared(c, t, T):
    c.drawPaint(ink("#07060f"))
    with layer(c, (0, 0, 1.0 + 0.16 * ease(t / T)), 1):
        glow(c, 540, 1050, 900, "#ff9a3a", 0.35)
        r = random.Random(3)
        for row in range(3):
            for i in range(5 - row % 2):
                x = 120 + i * 210 + (row % 2) * 105 + r.uniform(-20, 20)
                y = 1330 + row * 230
                who = man if (i + row) % 2 else woman
                who(c, x, y, 1.2 + row * 0.2, t, row * 5 + i, wide=1, mood=["open", "sad", "flat"][(i + row) % 3], look=(0.7 * math.sin(t * 1.6 + i * 0.4), -0.1), brow=-1, skin=PALE)
        lantern(c, 540, 1440, t, 1.3)
    c.drawRect(skia.Rect(0, 0, W, H), ink("#04030a", 0.96 * ramp(t, T - 1.5, T - 0.4)))


FILM = [(s_dig, 8), (s_family, 6), (s_sick, 8), (s_whisper, 5), (s_bones, 5), (s_mercy, 6), (s_burn, 8), (s_after, 10), (s_scared, 6)]
BLACK = {0: (0.5, 0), 7: (0.4, 0.4), 8: (0.3, 0.3)}

if __name__ == "__main__":
    run(FILM, BLACK, __file__)
