"""A person as a list of basic shapes, worked out from the character's description. numpy only, no bpy.

The reference figure is 1.86 m tall and 8 heads high. Body shapes are in its coordinates; the head has
its own frame with the chin at z = 0 (top of the skull 0.232). `Person` places both for a given height.
"""
from __future__ import annotations

import math
import random

import numpy as np

import mould_clay as MC
from mould_clay import Clay, vec

REF_HEIGHT, HEAD = 1.86, 0.232
REF_CHIN = REF_HEIGHT - HEAD


def mix(a, b, t):
    return a + (b - a) * t


def smooth(x, lo, hi):
    t = np.clip((x - lo) / (hi - lo), 0, 1)
    return t * t * (3 - 2 * t)


def traits(spec):
    """Everything the moulding needs, filled in from the spec. spec["look"] holds what the description says
    about the face and body: numbers from -1 (less) to 1 (more), 0 or missing = average."""
    look = spec.get("look") or {}
    fem = {"female": 1.0, "androgynous": 0.5}.get(spec.get("gender"), 0.0)
    age = float(spec.get("age") or 25)
    muscle = float(spec.get("muscle", 0.45))
    weight = float(spec.get("weight", 0.5))
    rng = random.Random(str(spec.get("id") or spec.get("name") or "x"))

    def own():  # what nobody described still differs a little from person to person
        return rng.uniform(-0.3, 0.3)

    t = {"female": fem, "age": age, "muscle": muscle, "weight": weight, "height": float(spec.get("height") or 1.75), "seed": rng.random()}
    for key in ("jaw", "jawWidth", "chinLength", "chinWidth", "chinPoint", "cheekbones", "cheeks", "faceLength", "faceWidth", "eyeSize", "eyeOpen",
                "eyeTilt", "eyeSpacing", "browThickness", "browAngle", "browHeight", "noseLength", "noseWidth", "noseBridge", "noseTip",
                "lipFullness", "mouthWidth", "smile", "earSize"):
        base = own()
        t[key] = max(-1.0, min(1.0, float(look[key]))) if look.get(key) is not None else base * (0.4 if key in ("smile", "browAngle") else 1.0)
    old = max(0.0, (age - 45) / 45)
    t["wrinkles"] = old
    young = max(0.0, min(1.0, (17 - age) / 9))
    t["child"] = young
    t["abs"] = float(look.get("abs", max(0.0, (muscle - 0.35) * 1.5))) * (1 - 0.65 * fem) * (1 - young)
    t["abs"] = max(0.0, min(1.2, t["abs"] * (1 - max(0, weight - 0.6) * 2)))
    prop = spec.get("proportions") or {}
    t["shoulders"] = (float(prop.get("shoulderWidth", 0.5)) - 0.5) * 2
    t["hips"] = (float(prop.get("hipWidth", 0.5)) - 0.5) * 2
    t["legs"] = (float(prop.get("legLength", 0.5)) - 0.5) * 2
    t["waist"] = float(look.get("waist", 0))
    hair = spec.get("hair") or {}
    t["hair"] = {"length": hair.get("length", "short"), "style": hair.get("style", "straight"), "bangs": look.get("bangs"),
                 "part": look.get("part"), "volume": float(look.get("hairVolume", 0))}
    t["facialHair"] = spec.get("facialHair") or "none"
    return t


# ---------------------------------------------------------------- body
def body(t):
    c = Clay()
    f, w = t["female"], t["weight"]
    m = mix(0.80, 1.16, t["muscle"]) * mix(1, 0.86, f) * mix(1, 0.8, t["child"])
    fat = max(0.0, w - 0.5) * 2
    thin = max(0.0, 0.5 - w) * 2
    sh = 1 + 0.10 * t["shoulders"] - 0.10 * f + 0.04 * (m - 1)
    hp = 1 + 0.08 * t["hips"] + 0.08 * f + 0.10 * fat
    ws = 1 - 0.10 * f - 0.08 * t["waist"] + 0.30 * fat - 0.05 * thin - 0.03 * t["abs"]
    ch = mix(1, 0.93, f) * (1 + 0.10 * fat - 0.04 * thin)
    belly = 0.040 * fat
    # trunk masses, melted into each other
    c.egg((0, .004, 1.20), (0, .014, 1.565), .148 * ch * mix(.96, 1.04, t["muscle"]), .104 * ch, k=.06, mirror=False)
    c.egg((0, -belly * .6, 1.00), (0, .004, 1.32), .119 * ws, .088 * ws ** .5 + belly, k=.07, mirror=False)
    c.egg((0, .010, .885), (0, .012, 1.105), .140 * hp, .098, k=.06, mirror=False)
    c.egg((-.165 * sh, .012, 1.500), (.165 * sh, .012, 1.500), .046, .050, n=(0, -1, 0), k=.05, mirror=False)  # shoulder yoke
    nk = mix(1, .80, f) * mix(.88, 1.0, t["muscle"]) * mix(1, .85, t["child"])
    c.cone((0, .024, 1.48), (0, .014, 1.70), .056 * nk, .050 * nk, k=.035, mirror=False)
    c.egg((.004, .036, 1.64), (.172 * sh, .024, 1.505), .026 * m, .032 * m, k=.045)  # trapezius
    c.egg((.008, -.036, 1.525), (.054 * nk, .020, 1.70), .0085, .0085, k=.026)  # neck muscle to behind the ear
    c.egg((.020, -.046, 1.519), (.150 * sh, -.010, 1.534), .0085, .0085, k=.026)  # collarbone, under the skin
    if f < .75:
        c.egg((.006, -.066, 1.395), (.172 * sh, -.026, 1.478), .062 * m, .036 * m, k=.028)  # chest
        c.groove((0, 1.37), (0, 1.49), .013, .0060 * t["muscle"], side=-1, mirror=False)
        c.groove((.028, 1.367), (.112, 1.388), .013, .0050 * t["muscle"], side=-1)  # lower edge of the chest
    if f > .25:
        b = .050 * mix(1, 1.18, fat) * f * (1 - .8 * t["child"])
        if b > .012:
            c.egg((.074, -.066, 1.330), (.082, -.052, 1.475), b * 1.05, b * 1.05, k=.045)
    c.egg((.080 * sh, .046, 1.10), (.142 * sh, .040, 1.50), .056, .038 * m, n=(.6, 1, 0), k=.055)  # lats
    c.egg((.060, .072, 1.33), (.118 * sh, .064, 1.53), .050, .028 * m, n=(0, 1, 0), k=.045)  # shoulder blade
    c.egg((.032, .062, .99), (.028, .080, 1.42), .027, .025, n=(0, 1, 0), k=.035)  # along the spine
    c.groove((0, 1.03), (0, 1.50), .013, .0065 * mix(.5, 1, t["muscle"]), side=1, mirror=False)
    c.egg((.086 * ws, -.018, 1.02), (.108 * ws, -.006, 1.28), .034, .050, n=(.7, -.7, 0), k=.050)  # side of the waist
    # the stomach is one sheet of muscle; its rows are pressed in from the skin, not laid on top
    a = t["abs"]
    c.egg((0, -.052 * ws ** .5 - belly, .985), (0, -.056, 1.385), .070 * ws, .036, k=.040, mirror=False)
    if a > .05:
        c.groove((0, 1.045), (0, 1.375), .0095, .0068 * a, side=-1, mirror=False, taper=.5)
        for z, wide, deep in ((1.322, .056, .8), (1.262, .060, 1.0), (1.202, .058, 1.0), (1.142, .050, .55)):
            c.groove((.006, z), (wide * ws, z + .010), .0085, .0050 * a * deep, side=-1, taper=.35)
            c.swell((.032 * ws, z - .031), (.034 * ws, z - .027), .023, .0036 * a * deep, side=-1)
        c.groove((.076 * ws, 1.350), (.064 * ws, 1.13), .015, .0070 * a, side=-1, taper=.4)
        c.groove((.108 * ws, 1.075), (.036, .965), .013, .0075 * a, side=-1, taper=.5)  # V line over the hips
        for i in range(4):  # serratus: finger-like dips along the ribs
            c.groove((.108, -.050 + .008 * i, 1.268 + .036 * i), (.146, -.014 + .006 * i, 1.300 + .036 * i), .0085, .0042 * a, taper=.6)
    c.ball((0, -.092 * ws ** .3 - belly * 1.35, 1.108), (.0055, .012, .0075), k=.010, cut=True, mirror=False)  # navel
    # arm, resting a little away from the body
    dx = (sh - 1) * .19 + .012 * (m - 1)
    S, E, W = arm_points(dx)
    c.cone(S, E, .039 * mix(1, .84, f) * (1 + .22 * fat), .033 * mix(1, .84, f), k=.025)
    c.cone(E, W, .032 * mix(1, .85, f), .0225 * mix(1, .84, f), k=.022)

    def along(p, q, s, o=(0, 0, 0)):
        return tuple(p[i] + (q[i] - p[i]) * s + o[i] for i in range(3))

    am = m * mix(1, .84, f)
    c.egg((.148 * sh, .002, 1.532), along(S, E, .60, (.010, -.004, 0)), .058 * am, .055 * am, n=(.8, -.3, .5), k=.028)  # shoulder
    c.egg(along(S, E, .26, (-.005, -.020, 0)), along(S, E, 1.0, (-.004, -.020, 0)), .034 * am, .032 * am, k=.020)  # biceps
    c.egg(along(S, E, .20, (0, .026, 0)), along(S, E, .95, (.004, .020, 0)), .040 * am, .034 * am, n=(0, 1, 0), k=.022)  # triceps
    c.egg(along(S, E, .80, (.013, -.008, 0)), along(E, W, .64, (.012, -.006, 0)), .030 * am, .030 * am, k=.020)
    c.egg(along(E, W, -.03, (-.012, 0, 0)), along(E, W, .72, (-.006, .004, 0)), .031 * am, .029 * am, k=.020)
    hand(c, E, W, mix(1, .88, f) * mix(1, .9, t["child"]))
    # leg
    g = mix(1, 1.05, f) * (1 + .16 * fat - .06 * thin)
    lm = m * mix(1, 1.04, f)
    H, K, A = leg_points(hp)
    x = H[0] - .088
    c.cone(H, K, .073 * g, .045, k=.035)
    c.cone(K, A, .042, .026, k=.022)
    c.egg((.078 * hp, .056, .845), (.084 * hp, .058, 1.045), .080 * g, .058 * mix(1, 1.12, f) * m ** .5, n=(0, 1, 0), k=.035)
    c.groove((0, .86), (0, .985), .010, .012, side=1, mirror=False)
    c.egg((.116 + x, -.014, .97), (.146 + x * .5, -.016, .56), .046 * lm, .052 * lm, n=(.7, -.7, 0), k=.032)
    c.egg((.092 + x, -.036, .96), (.104, -.036, .565), .044 * lm, .043 * lm, k=.030)
    c.egg((.070, -.024, .76), (.077, -.026, .520), .034 * lm, .036 * lm, n=(-.5, -.8, 0), k=.024)
    c.egg((.054 * hp, .012, .95), (.074, .010, .62), .046 * g, .052 * g, k=.032)
    c.egg((.094 + x, .042, .89), (.100, .036, .50), .058 * lm * g ** .5, .046 * lm, n=(0, 1, 0), k=.034)
    if f < .6:
        c.groove((.104 + x, .86), (.124, .60), .012, .0036 * t["muscle"], side=-1, taper=.6)
        c.groove((.078, .74), (.092, .56), .011, .0034 * t["muscle"], side=-1, taper=.6)
    c.ball((.105, -.036, .506), (.027, .020, .032), k=.022)
    c.egg((.082, .034, .50), (.093, .038, .24), .036 * lm, .041 * lm, n=(-.3, 1, 0), k=.028)
    c.egg((.128, .032, .50), (.123, .034, .27), .032 * lm, .037 * lm, n=(.3, 1, 0), k=.028)
    c.egg((.113, -.008, .47), (.112, .008, .16), .023, .022, k=.020)
    foot(c, mix(1, .90, f))
    return c


def arm_points(dx=0.0):
    return (.190 + dx, .012, 1.495), (.330 + dx, .030, 1.245), (.446 + dx, -.030, 1.030)


def leg_points(hp=1.0):
    return (.088 * hp, 0, .93), (.105, -.004, .51), (.112, .030, .085)


FINGERS = ((-.030, .074), (-.010, .084), (.010, .078), (.029, .062))


def hand_points(E, W, s=1.0):
    """Knuckle, middle and tip of each finger (thumb first)."""
    d = MC.unit(vec(*W) - vec(*E))

    def at(along, o=(0, 0, 0)):
        return tuple(vec(*W) + (d * along + vec(*o)) * s)

    out = [(at(.012, (-.004, -.026, 0)), at(.056, (-.014, -.056, 0)), at(.076, (-.018, -.062, -.002)), at(.096, (-.022, -.064, -.006)))]
    for y, ln in FINGERS:
        out.append((at(.084, (0, y, 0)), at(.084 + ln * .48, (.001, y * 1.04, -.003)), at(.084 + ln * .76, (-.004, y * 1.03, -.007)), at(.084 + ln, (-.011, y, -.013))))
    return out


def hand(c, E, W, s):
    d = MC.unit(vec(*W) - vec(*E))
    P = lambda along, o=(0, 0, 0): tuple(vec(*W) + (d * along + vec(*o)) * s)
    c.egg(P(-.012), P(.108), .041 * s, .0165 * s, n=(.8, 0, .45), k=.016)
    c.egg(P(.004, (-.006, -.020, 0)), P(.062, (-.013, -.040, 0)), .015 * s, .014 * s, n=(.8, 0, .45), k=.014)  # ball of the thumb
    for i, (a, b, m, e) in enumerate(hand_points(E, W, s)):
        r = (.0125, .0108, .0098, .0082) if i == 0 else tuple(x * (1.0 if i < 4 else .88) for x in (.0098, .0092, .0084, .0070))
        c.cone(a, b, r[0] * s, r[1] * s, k=.009)
        c.cone(b, m, r[1] * s, r[2] * s, k=.004)
        c.cone(m, e, r[2] * s, r[3] * s, k=.003)


def foot(c, s):
    c.ball((.112, .030, .085), (.033, .030, .026), k=.020)
    c.ball((.112, .056, .037), (.028, .032, .035), k=.022)
    c.cone((.112, .020, .070), (.121, -.112 * s, .025), .031, .018, k=.028)
    c.egg((.112, .060, .022), (.125, -.146 * s, .018), .039, .018, n=(0, 0, 1), k=.018)
    for j in range(5):
        c.cone((.099 + .0135 * j, (-.122 + .003 * j * j) * s, .017), (.098 + .0148 * j, (-.168 + .0035 * j * j) * s, .012), .0118 - .0009 * j, .0093 - .0008 * j, k=.007)


# ---------------------------------------------------------------- head
def eye(t):
    """Where the left eye is, how large, and the two curves of its opening."""
    f = t["female"]
    size = 1 + .15 * t["eyeSize"] + .07 * f + .16 * t["child"]
    R = .0156 * size ** .5
    x = .0312 + .0028 * t["eyeSpacing"]
    z = .1065 - .006 * t["child"]
    W = .0182 * size
    up = .0076 * size * (1 + .42 * t["eyeOpen"]) * mix(1, 1.18, f)
    low = .0038 * size * (1 + .30 * t["eyeOpen"])
    tilt = math.radians(5 + 8 * t["eyeTilt"])
    return {"c": (x, -.0800 + R, z), "R": R, "W": W, "up": up, "low": low, "tilt": tilt}


def lid_curve(e, s, upper):
    """Height of the lid edge at s = -1 (inner corner) .. 1 (outer corner)."""
    if upper:
        return e["up"] * np.maximum(1 - np.abs((s + .12) / np.where(s > -.12, 1.12, .88)) ** 2.3, 0)
    return -e["low"] * np.maximum(1 - np.abs((s - .15) / np.where(s > .15, .85, 1.15)) ** 2.4, 0)


def on_lid(e, s, v, lift=0.0):
    """Point on the left lid's sphere at opening position (s, v)."""
    u, ct, st = s * e["W"], math.cos(e["tilt"]), math.sin(e["tilt"])
    dx, dz = u * ct - v * st, u * st + v * ct
    r = e["R"] + LID + lift
    return np.stack([e["c"][0] + dx, e["c"][1] - np.sqrt(np.maximum(r * r - dx * dx - dz * dz, 1e-8)), e["c"][2] + dz], -1)


LID = .0016


NOSE_BACK = -.066


def face_shape(t):
    f = t["female"]
    kid = t["child"]
    jw = 1 + .13 * t["jawWidth"] + .05 * t["jaw"] - .10 * f - .02 * kid + .06 * max(0, t["cheeks"])
    fw = 1 + .06 * t["faceWidth"] - .03 * f + .05 * kid
    chin = -.0045 * t["chinLength"] + .003 * f + .008 * kid
    return jw, fw, chin


def head(t):
    c = Clay()
    one = dict(mirror=False)
    f = t["female"]
    jw, fw, chin = face_shape(t)
    c.ball((0, .016, .150), (.0735, .090, .081), k=.03, **one)
    c.ball((0, -.026, .140), (.0630 * fw, .0575, .073), k=.03, **one)
    lower_face(c, t)
    cb = t["cheekbones"]
    c.egg((.030, -.0605, .076), (.0590 * fw, -.024, .096), .0125, .0100 + .0020 * cb, k=.030)
    # brow, eye sockets
    bz = .1290 + .0020 * t["browHeight"]
    c.cone((.009, -.0785, bz - .0015), (.047, -.0575, bz + .004), .0058 - .0014 * f, .0062 - .0014 * f, k=.022)
    e = eye(t)
    ex, ey, ez = e["c"]
    c.ball((ex, -.0925, ez + .001), (.0195, .0165, .0115), k=.018, cut=True)
    # nose
    ln, wd, br, tip = t["noseLength"], t["noseWidth"], t["noseBridge"], t["noseTip"]
    small = 1 - .12 * f - .20 * t["child"]
    base_z = .0745 - .0042 * ln + .004 * t["child"]
    tip_z = base_z + .0010 + .0030 * tip
    tip_y = -.0835 - .0200 * small * (1 + .10 * ln)
    ridge = -.0855 - .0020 * br - .0008 * (1 - f)
    top_z = .1250
    wide = (1 + .16 * wd) * small

    def nose(p):
        """One solid from brow to tip: its front edge and width change with height."""
        s = np.clip((p[..., 2] - base_z) / (top_z - base_z), -.3, 1.15)
        k = np.clip(s, 0, 1)
        front = tip_y + (ridge - tip_y) * k ** .92 - .0022 * br * np.sin(np.pi * k) + .010 * np.clip(-s, 0, 1)
        half = wide * (.0060 + .0062 * np.exp(-(k / .20) ** 2) - .0006 * np.sin(np.pi * k)) + .0035 * np.clip(s - .85, 0, 1)
        deep = NOSE_BACK - front
        q = ((np.abs(p[..., 0]) / half) ** 1.7 + (np.abs(NOSE_BACK - p[..., 1]) / deep) ** 1.7) ** (1 / 1.7)
        d = (q - 1) * np.minimum(half, deep) * .85
        floor = base_z - .0035 + (tip_z - base_z) * np.clip((NOSE_BACK - .014 - p[..., 1]) / .022, 0, 1)
        g = np.maximum(.004 - np.abs(d - (floor - p[..., 2])), 0) / .004
        return np.maximum(np.maximum(d, floor - p[..., 2]), p[..., 2] - top_z) + g ** 3 * .004 / 6

    c.shape(nose, ((-.018, -.115, base_z - .008), (.018, NOSE_BACK + .004, top_z + .002)), k=.009, mirror=False)
    c.ball((0, tip_y + .0058, tip_z + .0004), (.0064 * wide, .0062, .0056), k=.007, **one)
    wing = .0092 * wide
    c.ball((wing, -.0855, base_z - .0002), (.0046 * (1 + .10 * wd), .0082, .0050), k=.006)
    c.ball((wing * .56, -.0915, base_z - .0050), (.0024, .0042, .0018), k=.002, cut=True)
    # mouth
    mw = .0205 * (1 + .16 * t["mouthWidth"]) * mix(1, .90, f)
    full = 1 + .38 * t["lipFullness"] + .22 * f
    mz, smile = .0470 + chin * .4, .0022 * t["smile"]
    c.ball((0, -.0700, mz + .002), (.0220, .0160, .0170), k=.022, **one)
    c.egg((-.003, -.0862, mz + .0036 * full), (mw * .95, -.0760, mz + .0008 + smile), .0046 * full, .0056, n=(0, -1, .3), k=.005)
    c.egg((-.009, -.0852, mz - .0046 * full), (mw * .82, -.0765, mz - .0016 + smile * .7), .0056 * full, .0062, n=(0, -1, -.3), k=.005)
    c.groove((0, -.0905, mz), (mw * .5, -.0872, mz - .0003), .0017, .0040)
    c.groove((mw * .5, -.0872, mz - .0003), (mw * .98, -.0790, mz + .0004 + smile), .0016, .0030, taper=.5)
    c.groove((0, -.0885, mz + .0095), (0, -.0870, base_z - .008), .0030, .0016, **one)
    c.groove((-.008, -.0850, mz - .0140), (.008, -.0850, mz - .0140), .0060, .0026, **one)
    if t["wrinkles"] > .02:
        d = .0030 * t["wrinkles"]
        c.groove((.0150, -.0830, base_z - .001), (.0290, -.0700, mz + .002), .0032, d)
        for i in range(3):
            c.groove((-.034, .158 + .011 * i), (.034, .158 + .011 * i), .0022, d * .55, side=-1, mirror=False, taper=.6)
        c.groove((ex - .010, -.080, ez - .0125), (ex + .012, -.076, ez - .0115), .0026, d * .8)
    # lids: a shell over the eyeball with the opening cut out of it
    c.ball((ex, ey, ez), e["R"] + LID, k=.0075)
    ct, st = math.cos(e["tilt"]), math.sin(e["tilt"])

    def opening(p):
        u, v = p[..., 0] - ex, p[..., 2] - ez
        s, v = (u * ct + v * st) / e["W"], -u * st + v * ct
        d = np.maximum(v - lid_curve(e, s, True), lid_curve(e, s, False) - v) * .85
        d = np.maximum(d, (np.abs(s) - 1) * e["W"])
        return np.maximum(d, p[..., 1] - ey)

    c.shape(opening, ((ex - e["W"], -.10, ez - .014), (ex + e["W"], ey, ez + .017)), k=.0010, cut=True)
    for s0, s1 in ((-.75, -.1), (-.1, .55), (.55, 1.05)):  # fold above the lid
        a, b = (on_lid(e, np.array(s), lid_curve(e, np.array(min(s, .98)), True) + .0036, .001) for s in (s0, s1))
        c.groove(a, b, .0017, .0011)
    # ear
    es = 1 + .12 * t["earSize"]
    c.egg((.0715 * fw, .014, .080), (.0785 * fw, .027, .080 + .057 * es), .0165 * es, .0062, n=(1, -.45, 0), k=.007)
    c.egg((.0775 * fw, .0115, .093), (.0845 * fw, .0220, .093 + .034 * es), .0098, .0050, n=(1, -.45, 0), k=.003, cut=True)
    c.egg((.0735 * fw, .0075, .096), (.0755 * fw, .0100, .108), .0040, .0040, k=.003)
    return c


def curve(points, steps=400, blur=.0035):
    """Smooth line through (height, value) points, as a function."""
    z, v = np.array(points, float).T
    grid = np.linspace(z[0] - .03, z[-1] + .03, steps)
    raw = np.interp(grid, z, v)
    w = np.exp(-(np.arange(-40, 41) * (grid[1] - grid[0]) / blur) ** 2)
    line = np.convolve(np.pad(raw, 40, mode="edge"), w / w.sum(), mode="valid")
    return lambda x: np.interp(x, grid, line).astype(np.float32)


def lower_face(c, t):
    """Brow to chin and round to the ears as one form: how far forward, how wide and how square it is at
    every height, and the line of the jaw underneath."""
    f = t["female"]
    jw, fw, chin = face_shape(t)
    sharp, cheeks, bones = t["jaw"], t["cheeks"], t["cheekbones"]
    point = min(.75, t["chinPoint"] * .6 + .30 * f) - .3 * t["child"] + .35 * min(0, t["jaw"]) - .25 * max(0, cheeks)
    cw = 1 + .20 * t["chinWidth"] - .20 * point
    back = -.006
    front = curve([(chin - .002, -.0775), (.010 + chin * .7, -.0815), (.020, -.0805), (.031, -.0778), (.046, -.0825), (.062, -.0822), (.075, -.0800),
                   (.100, -.0775), (.120, -.0812), (.135, -.0805), (.165, -.0600)])
    wide = curve([(chin - .002, .0150 * cw), (.008 + chin * .7, .0215 * cw), (.018, .0300 * jw * cw ** .5), (.030, .0400 * jw),
                  (.042, .0462 * jw), (.062, (.0530 + .0026 * cheeks - .0014 * max(0, bones - cheeks)) * jw ** .5 * fw),
                  (.082, (.0580 + .0012 * bones + .0014 * max(0, cheeks)) * fw), (.100, .0615 * fw), (.128, .0625 * fw), (.165, .0480)], blur=.0070)
    square = curve([(chin, 2.0 + .5 * max(0, t["chinWidth"])), (.030, 2.05 + .15 * sharp), (.060, 1.95), (.095, 2.15), (.140, 2.2)])
    edge = .009 - .0045 * sharp

    def face(p):
        z = p[..., 2]
        w, deep, n = wide(z), back - front(z), square(z)
        y = p[..., 1] - back
        deep = np.where(y < 0, deep, .062)
        w = w * (1 - .34 * smooth(y, .0, .050))
        q = ((np.abs(p[..., 0]) / w) ** n + (np.abs(y) / deep) ** n) ** (1 / n)
        d = (q - 1) * np.minimum(w, deep) * .85
        run = np.clip((p[..., 1] + .079) / .072, 0, 1.6)  # from the chin back to the corner of the jaw
        floor = chin - .0015 + (.0300 - .004 * sharp) * run ** 1.15 + .055 * np.maximum(run - 1, 0) - 2.2 * np.maximum(np.abs(p[..., 0]) - w * .55, 0) * .06
        under = floor - z
        g = np.maximum(edge - np.abs(d - under), 0) / edge
        return np.maximum(np.maximum(d, under) + g ** 3 * edge / 6, z - .168)

    c.shape(face, ((-.075, -.095, -.014), (.075, .058, .170)), k=.028, mirror=False)


# ---------------------------------------------------------------- placing
class Person:
    """The description turned into measurements: where the head sits and how large everything is."""

    def __init__(self, spec):
        self.t = t = traits(spec)
        h = t["height"]
        # shorter people and children have larger heads for their height
        self.head_scale = min(1.08, (h / REF_HEIGHT) ** .45) * (1 + .03 * t["child"]) * mix(1, .965, t["female"])
        self.chin = h - HEAD * self.head_scale
        self.scale = self.chin / REF_CHIN
        # legs longer or shorter: everything below the hips is stretched, the trunk makes up for it
        self.leg = 1 + .05 * t["legs"]
        self.body = body(t)
        self.stretch(self.body)
        self.head = head(t)

    def z(self, z):
        """Reference height to this person's height."""
        hip = .93
        low = z * self.leg if z < hip else hip * self.leg + (z - hip) * (REF_CHIN - hip * self.leg) / (REF_CHIN - hip)
        return low * self.scale

    def world(self, p):
        return (p[0] * self.scale, p[1] * self.scale, self.z(p[2]))

    def stretch(self, clay):
        for op in clay.ops:
            for key in ("a", "b"):
                y = op[key][1]
                op[key] = vec(*self.world(op[key]))
                op[key][1] = y * self.scale
            for key in ("ra", "rb", "w", "d", "k", "width", "depth"):
                if key in op:
                    op[key] = op[key] * self.scale

    def neck_in_head_frame(self):
        """The body's shapes around the neck, seen from the head's own frame."""
        out = Clay()
        s = self.head_scale
        for op in self.body.ops:
            if op["b"][2] < self.chin - .24 and op["a"][2] < self.chin - .24:
                continue
            new = dict(op)
            for key in ("a", "b"):
                new[key] = (op[key] - vec(0, 0, self.chin)) / s
            for key in ("ra", "rb", "w", "d", "k", "width", "depth"):
                if key in op:
                    new[key] = op[key] / s
            out.ops.append(new)
        return out

    def from_head(self, v):
        return np.asarray(v) * self.head_scale + np.array([0, 0, self.chin])

    def joints(self):
        """Bone name -> (parent, head, tail) in metres, with the names of MPFB's default rig."""
        t = self.t
        f = t["female"]
        m = mix(0.80, 1.16, t["muscle"]) * mix(1, 0.86, f) * mix(1, 0.8, t["child"])
        sh = 1 + 0.10 * t["shoulders"] - 0.10 * f + 0.04 * (m - 1)
        hp = 1 + 0.08 * t["hips"] + 0.08 * f + 0.10 * max(0.0, t["weight"] - .5) * 2
        S, E, W = arm_points((sh - 1) * .19 + .012 * (m - 1))
        H, K, A = leg_points(hp)
        w = self.world
        head = lambda *p: tuple(self.from_head(vec(*p)))
        mid = lambda a, b, s: tuple(a[i] + (b[i] - a[i]) * s for i in range(3))
        J = {"root": (None, w((0, .06, .985)), w((0, .005, .990)))}
        spine = [(0, .012, .990), (0, .030, 1.080), (0, .030, 1.150), (0, .032, 1.225), (0, .040, 1.375), (0, .030, 1.530)]
        up = "root"
        for i, n in enumerate(("spine05", "spine04", "spine03", "spine02", "spine01")):
            J[n] = (up, w(spine[i]), w(spine[i + 1]))
            up = n
        neck = [w((0, .030, 1.530)), w((0, .024, 1.580)), head(0, .020, -.012), head(0, .012, .042), head(0, .010, .200)]
        for i, n in enumerate(("neck01", "neck02", "neck03", "head")):
            J[n] = (up, neck[i], neck[i + 1])
            up = n
        J["jaw"] = ("head", head(0, -.004, .066), head(0, -.074, .006))
        for side, g in (("L", 1), ("R", -1)):
            q = lambda p: (p[0] * g, p[1], p[2])
            add = lambda n, parent, a, b: J.__setitem__(f"{n}.{side}", (parent if parent in ("root", "spine01", "head") else f"{parent}.{side}", q(a), q(b)))
            e = eye(t)["c"]
            add("eye", "head", head(*e), head(e[0], e[1] - .02, e[2]))
            add("clavicle", "spine01", w((.020, .004, 1.515)), w((.100 * sh, .010, 1.530)))
            add("shoulder01", "clavicle", w((.100 * sh, .010, 1.530)), w(S))
            add("upperarm01", "shoulder01", w(S), w(mid(S, E, .4)))
            add("upperarm02", "upperarm01", w(mid(S, E, .4)), w(E))
            add("lowerarm01", "upperarm02", w(E), w(mid(E, W, .5)))
            add("lowerarm02", "lowerarm01", w(mid(E, W, .5)), w(W))
            d = MC.unit(vec(*W) - vec(*E))
            add("wrist", "lowerarm02", w(W), w(tuple(vec(*W) + d * .05)))
            s = mix(1, .88, f) * mix(1, .9, t["child"])
            for i, pts in enumerate(hand_points(E, W, s)):
                for j in range(3):
                    add(f"finger{i + 1}-{j + 1}", "wrist" if j == 0 else f"finger{i + 1}-{j}", w(pts[j]), w(pts[j + 1]))
            add("pelvis", "root", w((0, .005, .985)), w(H))
            add("upperleg01", "pelvis", w(H), w(mid(H, K, .3)))
            add("upperleg02", "upperleg01", w(mid(H, K, .3)), w(K))
            add("lowerleg01", "upperleg02", w(K), w(mid(K, A, .5)))
            add("lowerleg02", "lowerleg01", w(mid(K, A, .5)), w(A))
            add("foot", "lowerleg02", w(A), w((.120, -.100, .030)))
            add("toe1-1", "foot", w((.120, -.100, .022)), w((.122, -.168, .014)))
        return J


# ---------------------------------------------------------------- hair
CROWN = np.array([.004, .058, .222])  # where hair turns, in the head frame
SKULL = np.array([0, .014, .148])


def hairline(p, t):
    """Metres above the hairline (negative: bare skin) for points on the head."""
    d = p - SKULL
    az = np.degrees(np.arctan2(np.abs(d[..., 0]), -d[..., 1]))  # 0 = forehead, 90 = ear, 180 = nape
    back = .012 * t["wrinkles"] * (1 - t["female"])
    line = np.interp(az, [0, 12, 30, 48, 62, 74, 88, 100, 118, 140, 180],
                     [.1890 + back, .1895 + back, .1925 + back * 1.6, .1800 + back, .1500, .1200, .1130, .1250, .0850, .0560, .0460])
    return p[..., 2] - line


def styles(h):
    """How the words for a hairstyle turn into growth: lift from the scalp, bend, gravity, clump size."""
    base = {"flow": "crown", "lift": .16, "wave": 0.0, "curl": 0.0, "gravity": 1.0, "clump": .0078, "count": 420, "spread": .10, "tie": None, "cap": .0042}
    base.update({
        "messy": {"lift": .30, "spread": .42, "gravity": .60, "clump": .0085, "count": 400},
        "spiky": {"lift": .80, "spread": .26, "gravity": .10, "clump": .0098, "count": 300},
        "slicked": {"flow": "back", "lift": .05, "spread": .05, "gravity": .15, "clump": .0070},
        "side": {"flow": "part", "lift": .24, "gravity": .8},
        "middle": {"flow": "middle", "lift": .24, "gravity": .8},
        "undercut": {"flow": "part", "lift": .36, "gravity": .5, "sides": .012},
        "mohawk": {"flow": "up", "lift": 1.0, "gravity": 0.0, "sides": .006, "strip": .022, "spread": .16},
        "wavy": {"wave": .010, "lift": .28, "gravity": .8, "clump": .0088},
        "curly": {"curl": .011, "lift": .55, "gravity": .5, "clump": .0072, "spread": .5, "count": 480},
        "afro": {"curl": .009, "lift": 1.0, "gravity": 0.0, "clump": .0095, "spread": .5, "count": 700},
        "ponytail": {"flow": "tie", "tie": (0, .108, .176), "lift": .04, "spread": .04, "gravity": .0},
        "bun": {"flow": "tie", "tie": (0, .098, .206), "lift": .04, "spread": .04, "gravity": .0},
        "braided": {"flow": "tie", "tie": (0, .092, .080), "lift": .04, "spread": .05, "gravity": .0},
        "locs": {"lift": .24, "gravity": 1.1, "clump": .0062, "count": 230, "spread": .22, "even": True},
        "buzz": {"cap": .0030, "count": 0},
    }.get(h["style"], {}))
    if h["length"] != "short" and base["gravity"] > .2:  # long hair is heavy
        base["gravity"], base["lift"] = max(1.0, base["gravity"]), base["lift"] * .6
    base["lift"] *= 1 + .5 * h["volume"]
    base["cap"] *= 1 + .5 * max(0, h["volume"])
    return base


def hair(t, skin_at, clear_at):
    """(shapes, cap) for the hair, or None. Each lock starts inside the skull and grows out through the skin.

    skin_at(points): distance to the bald head; clear_at(points): distance to head and body, for hair to lie on."""
    h = t["hair"]
    if h["length"] == "bald":
        return None
    st = styles(h)
    rng = np.random.default_rng(int(t["seed"] * 1e9))
    clay = Clay()
    fem = t["female"]
    long = {"short": .068, "medium": .185, "long": .42}.get(h["length"], .068)
    if h["style"] in ("spiky", "messy") and h["length"] == "short":
        long *= 1.05
    if h["style"] == "afro":
        long = {"short": .035, "medium": .070, "long": .105}[h["length"]]
    if long > .1 and not st["curl"] and h["style"] != "locs":  # long hair falls in larger, fewer locks
        st["clump"], st["count"] = st["clump"] * 1.45, int(st["count"] * .62)
    part = {"left": .026, "right": -.026, "middle": 0.0}.get(h["part"], 0.0 if st["flow"] == "middle" else .026)
    n = st["count"]
    if n:
        # evenly spread directions, kept where hair grows
        i = np.arange(n * 3) + .5
        cz, a = 1 - 2 * i / (n * 3), np.pi * (1 + 5 ** .5) * i
        d = np.stack([np.sqrt(1 - cz * cz) * np.cos(a), np.sqrt(1 - cz * cz) * np.sin(a), cz], 1)
        d = d + rng.normal(0, .02, d.shape)
        d /= np.linalg.norm(d, axis=1)[:, None]
        r0 = np.full(len(d), .13)
        for _ in range(14):  # out from the middle to the skin
            r0 = r0 - .8 * skin_at(SKULL + d * r0[:, None])
        root = SKULL + d * r0[:, None]
        above = hairline(root, t)
        ok = (above > .002) & (root[:, 2] > .035)
        if st.get("strip"):
            ok &= np.abs(root[:, 0]) < st["strip"]
        root, above, d = root[ok], above[ok], d[ok]
        locks = trace(root, d, above, long, st, t, part, rng, clear_at)
        for pts, rad in locks:
            for k in range(len(pts) - 1):
                clay.cone(pts[k], pts[k + 1], rad[k], rad[k + 1], k=.0006, mirror=False)
    tail(clay, st, h, long, rng, clear_at, fem)
    side = st.get("sides")

    def cap(p, f):
        """Hair lying on the scalp: thins out to nothing at the hairline, so there is no edge."""
        above = hairline(p, t) + .0016 * np.sin(p[..., 0] * 610 + 1.7 * np.sin(p[..., 2] * 230)) * np.sin(p[..., 1] * 480 + p[..., 2] * 390)
        thick = st["cap"] * smooth(above, -.001, .020)
        return f - thick + .0045 * (1 - smooth(above, -.003, .010)), above

    return clay, cap, side


def trace(root, d, above, long, st, t, part, rng, clear_at):
    """Grow every lock step by step: along the scalp in its style's direction, then down, resting on
    whatever is below."""
    N = len(root)
    if not N:
        return []
    eps = .003

    def out(p):
        g = np.stack([clear_at(p + np.eye(3)[i] * eps) - clear_at(p - np.eye(3)[i] * eps) for i in range(3)], 1)
        return g / np.maximum(np.linalg.norm(g, axis=1), 1e-6)[:, None]

    normal = d.copy()
    flow = st["flow"]
    front = smooth(-root[:, 1], .02, .07) * smooth(root[:, 2], .14, .19)
    if flow == "crown" and long > .1:
        flow = "part"  # longer hair falls to both sides of the face
    if flow == "back":
        want = np.tile([0, 1.0, -.15], (N, 1))
    elif flow in ("part", "middle"):
        side = np.where(root[:, 0] > part, 1.0, -1.0)
        want = np.stack([side * 1.0, .25 - .55 * front, -.35 + 0 * side], 1)
    elif flow == "tie":
        want = np.array(st["tie"]) - root
    elif flow == "up":
        want = np.tile([0, .25, 1.0], (N, 1))
    else:
        want = root - CROWN
        want[:, 2] -= .02
    want = want / np.maximum(np.linalg.norm(want, axis=1), 1e-6)[:, None]
    # neighbours lean the same way, so hair falls in groups
    wild = np.stack([np.sin(root @ rng.normal(0, 55, 3) + rng.uniform(0, 6)) + .6 * np.sin(root @ rng.normal(0, 110, 3) + rng.uniform(0, 6)) for _ in range(3)], 1)
    want += st["spread"] * (.75 * wild + rng.normal(0, .35, want.shape))
    length = long * rng.uniform(.82, 1.12, N)
    bangs = t["hair"]["bangs"]
    if flow in ("crown", "part", "middle") and long < .3 or bangs:
        # hair over the forehead stops around the brows (or above them)
        reach = {"none": .030, "short": .040, "long": .075}.get(str(bangs), .056)
        length = np.where(front > .4, np.minimum(length, reach * rng.uniform(.85, 1.15, N)), length)
    if st.get("sides"):
        low = root[:, 2] < .168
        length = np.where(low, .006, length)
    if long < .1:  # short hair gets shorter toward the neck and ears
        length *= .45 + .55 * smooth(root[:, 2], .07, .17)
    if flow == "tie":
        length = np.linalg.norm(np.array(st["tie"]) - root, axis=1) * 1.05
    steps = 9 if long < .1 else 13 if long < .3 else 20
    ds = length / steps
    p = root - normal * .005
    pts = [p.copy()]
    v = normal * (.35 + st["lift"]) + want * .6
    phase, turn = rng.uniform(0, 6.28, N), rng.choice([-1, 1], N)
    lift = .003 + .010 * st["lift"] * rng.uniform(.5, 1.2, N)
    if long < .1 and flow != "up":  # close to the head at the sides
        lift = lift * (.35 + .65 * smooth(root[:, 2], .12, .19))
    fringe = bangs not in (None, "none") and long > .1
    if fringe:
        cut = front > .55
        length = np.where(cut, np.minimum(length, reach * 1.05), length) if flow != "tie" else np.where(cut, reach * rng.uniform(.9, 1.1, N), length)
        want[cut] = np.array([0, -.45, -1.0]) + rng.normal(0, .12, (int(cut.sum()), 3))
        ds = length / steps
    for k in range(1, steps + 1):
        s = k / steps
        n = out(p)
        if flow == "tie":
            pull = np.array(st["tie"]) - p
            pull /= np.maximum(np.linalg.norm(pull, axis=1), 1e-6)[:, None]
            want = np.where(cut[:, None], want, pull) if fringe else pull
        if flow == "back":  # over the crown and down the back of the head, not out behind it
            over = smooth(p[:, 1], .030, .085)
            want = np.stack([-.25 * np.sign(p[:, 0]) * over * smooth(np.abs(p[:, 0]), .02, .06), 1 - over, -.15 - over], 1)
        along = want - n * np.sum(want * n, 1)[:, None] * (1 if st["lift"] < .8 else .3)
        fall = np.array([0, 0, -1.0]) * (np.where(cut, 1.0, st["gravity"])[:, None] if fringe else st["gravity"]) * (1.9 * min(1, s * 3) if long > .1 else .9 * s)
        v = v * .55 + (along * (1 - .6 * s * min(1, st["gravity"])) + n * st["lift"] * (1 - s) * .9 + fall) * .45
        v /= np.maximum(np.linalg.norm(v, axis=1), 1e-6)[:, None]
        step = v * ds[:, None]
        if st["wave"]:
            step += np.cross(v, n) * (st["wave"] * np.cos(phase * .3 + s * long * 62) * .55)[:, None]
        if st["curl"]:
            b = np.cross(v, n)
            a = phase + turn * s * (9 + long * 60)
            step += (b * np.cos(a)[:, None] + n * np.sin(a)[:, None]) * st["curl"] * .62
        # long hair falls beside the neck, in front of or behind the shoulders, not out over them
        hang = smooth(.12 - p[:, 2], 0, .10) * np.maximum(np.abs(p[:, 0]) - .074, 0)
        step[:, 0] -= np.sign(p[:, 0]) * np.minimum(hang * .8, .022)
        step[:, 1] += np.where(p[:, 1] > -.01, 1, -1) * np.minimum(hang, .010)
        if long > .1:  # nothing hangs in front of the eyes: it is combed to the sides of the face
            face = smooth(-p[:, 1], .035, .065) * smooth(.172 - p[:, 2], 0, .02) * smooth(p[:, 2], -.06, -.02) * np.maximum(.062 - np.abs(p[:, 0]), 0)
            if fringe:
                face = np.where(cut, 0, face)
            step[:, 0] += np.where(p[:, 0] > part * .5, 1, -1) * np.minimum(face, .014)
            step[:, 1] += np.minimum(face, .014) * .5
        p = p + step
        low = clear_at(p)
        need = lift * min(1.0, k / 3) + (.004 if long > .1 else .002)
        push = np.maximum(need - low, 0)
        p = p + out(p) * np.minimum(push, .02)[:, None]
        pts.append(p.copy())
    P = np.stack(pts, 1)
    for _ in range(4 if long > .1 else 1):  # no kinks
        P[:, 2:-1] = P[:, 2:-1] * .5 + (P[:, 1:-2] + P[:, 3:]) * .25
    s = np.linspace(0, 1, steps + 1)
    out_locks = []
    for i in range(N):
        w = st["clump"] * rng.uniform(.75, 1.2) * (.55 + .45 * smooth(above[i], .0, .03))
        if st.get("even"):
            shape = np.minimum(1, .5 + s * 3) * np.where(s > .93, .7, 1)
        elif st["curl"]:
            shape = np.interp(s, [0, .2, .8, 1], [.6, 1, .85, .35])
        else:
            shape = np.interp(s, [0, .18, .55, .85, 1], [.55, 1, .85, .42, .06])
        if st.get("even"):
            out_locks.append((P[i], w * shape))
            continue
        # a lock is a flat bundle of strands that meet at the tip
        run = np.gradient(P[i], axis=0)
        across = np.cross(run, normal[i])
        across /= np.maximum(np.linalg.norm(across, axis=1), 1e-6)[:, None]
        for o, thin in ((-1.15, .50), (-.42, .60), (.42, .62), (1.15, .48)):
            end = 1 - .10 * abs(o) * rng.uniform(.3, 1.6)
            slim = np.where(s <= end, np.interp(s / end, s, shape), .04)
            line = P[i] + across * (o * w * shape * .92)[:, None] - normal[i] * (abs(o) * w * .18)
            last = max(2, int(np.ceil(end * (len(s) - 1))) + 1)
            out_locks.append((line[:last], np.maximum(w * thin * slim[:last], .0009 if long < .1 else .0014)))
    return out_locks


def tail(clay, st, h, long, rng, clear_at, fem):
    """What happens beyond the tie: ponytail, bun or braid."""
    if not st["tie"]:
        return
    tie = np.array(st["tie"])
    if h["style"] == "bun":
        for i in range(26):
            a, tilt = i * 2.4, rng.uniform(-.5, .5)
            c = tie + np.array([0, .016, .012])
            ring = [c + .024 * np.array([math.cos(a + q), .75 * math.sin(a + q) * math.cos(tilt) + .2, math.sin(a + q) * math.sin(tilt) + .75 * math.sin(a + q)]) for q in np.linspace(0, 2.6, 7)]
            for q in range(6):
                clay.cone(ring[q], ring[q + 1], .0095, .0095, k=.003, mirror=False)
        clay.ball(tuple(c), .027, k=.008, mirror=False)
        return
    size = {"short": .10, "medium": .24, "long": .42}[h["length"]]
    steps = 16

    def fall(start, first, wide):
        p, v, pts = start.copy(), first / np.linalg.norm(first), [start.copy()]
        for k in range(steps):
            v = v * .72 + np.array([0, .10, -1.0]) * .28
            v /= np.linalg.norm(v)
            p = p + v * size / steps
            gap = float(clear_at(p[None])[0])
            if gap < wide:
                p = p + np.array([0, min(wide - gap, .02), 0])
            pts.append(p.copy())
        return pts

    if h["style"] == "braided":
        mid = fall(tie, np.array([0, .6, -.8]), .020)
        for strand in range(3):
            off = strand * 2 * math.pi / 3
            path = []
            for k in range(steps * 3 + 1):
                s = k / (steps * 3)
                x = s * steps
                i = min(int(x), steps - 1)
                c = mid[i] + (mid[i + 1] - mid[i]) * (x - i)
                a = off + s * size * 95
                path.append((c + np.array([.0115 * math.sin(a), .0055 * math.sin(2 * a), 0]) * (1 - .55 * s), .0105 * (1 - .6 * s)))
            for (p0, r0), (p1, r1) in zip(path, path[1:]):
                clay.cone(p0, p1, r0, r1, k=.0015, mirror=False)
        return
    clay.ball(tuple(tie + np.array([0, .004, 0])), .015, k=.006, mirror=False)
    for i in range(46):
        a, q = rng.uniform(0, 6.28), rng.uniform(0, 1) ** .5
        off = np.array([math.cos(a), 0, math.sin(a)]) * q
        path = fall(tie + off * .009 + np.array([0, .006, 0]), np.array([off[0] * .5, 1.0, .25 + off[2] * .4]), .010 + .012 * rng.uniform())
        w = .0085 * rng.uniform(.8, 1.15)
        end = int(steps * rng.uniform(.75, 1.0))
        for k in range(end):
            s = k / end
            clay.cone(path[k] + off * .012 * math.sin(math.pi * min(1, s * 1.1)), path[k + 1] + off * .012 * math.sin(math.pi * min(1, (k + 1) / end * 1.1)),
                      w * (1 - s ** 2.5) + .0006, w * (1 - ((k + 1) / end) ** 2.5) + .0006, k=.002, mirror=False)


# ---------------------------------------------------------------- areas of the face
def mouth(t):
    _, _, chin = face_shape(t)
    f = t["female"]
    return {"z": .0470 + chin * .4, "w": .0205 * (1 + .16 * t["mouthWidth"]) * mix(1, .90, f), "full": (1 + .30 * t["lipFullness"] + .14 * f) * (1 + .22 * min(0, t["mouthWidth"])), "smile": .0022 * t["smile"]}


def lips_mask(t, v):
    m = mouth(t)
    s = np.clip(np.abs(v[:, 0]) / m["w"], 0, 1.4)
    z = v[:, 2] - m["z"] - m["smile"] * s ** 2
    bow = .0082 * m["full"] * np.maximum(1 - s ** 2.1, 0) * (1 - .16 * np.exp(-(s / .13) ** 2))
    low = .0100 * m["full"] * np.maximum(1 - s ** 2.4, 0) ** .8
    inside = np.minimum(bow - z, z + low)
    return smooth(inside, -.0006, .0010) * smooth(-v[:, 1], .064, .070) * (s < 1.02)


def jaw_mask(t, v):
    """How much a point moves with the jaw: chin and lower lip fully, fading out toward the ears."""
    m = mouth(t)
    return smooth(m["z"] - v[:, 2], -.0004, .0016) * smooth(v[:, 2], -.030, -.004) * smooth(-v[:, 1], .012, .062) * .96


def beard(t, block):
    """Beard or moustache as a field: hair thickening on the skin, or None."""
    kind = t["facialHair"]
    if kind == "none":
        return None
    m = mouth(t)
    x, y, z = block.points()
    ax = np.abs(x)
    lip = np.maximum(ax / (m["w"] * 1.05), 0) ** 2 + ((z - m["z"] + .001) / (.0125 * m["full"])) ** 2
    noise = .5 + .5 * np.sin(ax * 760 + z * 90) * np.sin(y * 640 + z * 120)
    # moustache: from under the nose out past the corners of the mouth, narrowing and drooping
    along = ax / (m["w"] * 1.15)
    roof = .0715 - .0085 * along ** 2
    tash = smooth(-y, .055, .068) * smooth(roof - z, 0, .0035) * smooth(z - m["z"], .001 - .008 * along, .006 - .008 * along) * smooth(-along, -1.12, -.80) * smooth(lip, .95, 1.30)
    area = tash
    if kind in ("beard", "goatee"):
        top = np.interp(np.clip(-y, -.02, .09), [-.02, .0, .03, .055, .07, .09], [.118, .110, .078, .058, .050, .048]).astype(np.float32)
        under = .030 * np.clip((y + .079) / .072, 0, 1.6) ** 1.15  # it ends under the jaw and leaves the neck bare
        low = smooth(top - z, .0, .010) * smooth(z - under, -.011, -.004) * smooth(-y, -.020, -.004) * smooth(lip, 1.0, 1.35)
        if kind == "goatee":  # only round the mouth and on the chin
            low = low * smooth(-ax, -m["w"] * 1.30, -m["w"] * 1.02) * smooth(-y, .030, .045)
        area = np.maximum(tash, low)
        thick = .0026 + .0042 * smooth(-z, -.030, .000) * smooth(-y, .03, .07)
    else:
        thick = .0032
    # true distance to the skin: the field itself is flatter near the chin and would let the beard run out into a spike
    slope = np.sqrt(sum(g * g for g in np.gradient(block.F, block.h)))
    F = block.F / np.clip(slope, .15, 1.0)
    return (F - area * (thick + .0012 * noise) + .0012 * (1 - area) + (area < .02) * .01).astype(np.float32)
