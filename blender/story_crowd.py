"""Clothes, and a whole town of different people (runs inside Blender).

Bystanders are two light meshes each, body and head, but everyone gets their own skin, hair, face, mood, clothes, hat, build
and way of standing. Lengths are in studs, like the characters: feet at 0, neck at 4, the front toward -Y."""
from __future__ import annotations

import math
import random

import bpy  # type: ignore
from mathutils import Matrix, Vector  # type: ignore

import anim_logic as A
from story_face import Face, traits
from story_hats import SHELLS, wear
from story_kit import Parts, link, sculpt_hair
from story_shapes import absorb, plate, tube, turned

U = A.STUD
OUTFITS = ("plain", "stripes", "hoodie", "jacket", "overalls", "number", "star", "shirt", "vest")
SKINS = ((0.98, 0.84, 0.72), (0.95, 0.76, 0.60), (0.89, 0.69, 0.53), (0.78, 0.55, 0.38), (0.63, 0.42, 0.28), (0.48, 0.30, 0.20), (0.35, 0.22, 0.15))
TOPS = ((0.85, 0.25, 0.20), (0.20, 0.45, 0.80), (0.95, 0.72, 0.18), (0.25, 0.60, 0.36), (0.58, 0.34, 0.72), (0.92, 0.92, 0.90), (0.95, 0.52, 0.18), (0.92, 0.45, 0.62), (0.16, 0.62, 0.64), (0.22, 0.24, 0.32), (0.62, 0.78, 0.92), (0.55, 0.20, 0.26))
LEGS = ((0.20, 0.30, 0.50), (0.12, 0.14, 0.22), (0.62, 0.52, 0.38), (0.34, 0.36, 0.40), (0.42, 0.27, 0.18), (0.45, 0.60, 0.78), (0.90, 0.88, 0.82), (0.30, 0.36, 0.24))
HAIRS = ((0.08, 0.06, 0.07), (0.20, 0.11, 0.06), (0.36, 0.20, 0.10), (0.55, 0.30, 0.13), (0.85, 0.64, 0.28), (0.64, 0.22, 0.10), (0.78, 0.78, 0.80))
SHOES = ((0.95, 0.95, 0.95), (0.10, 0.10, 0.12), (0.45, 0.28, 0.16), (0.85, 0.20, 0.20), (0.20, 0.40, 0.80))
IRIS = ((0.42, 0.24, 0.10), (0.20, 0.42, 0.70), (0.22, 0.50, 0.28), (0.45, 0.30, 0.14), (0.15, 0.10, 0.08), (0.40, 0.46, 0.52))
MOODS = ("smile", "look", "grin", "laugh", "worried", "look", "smile", "shock", "sad", "peace", "angry", "smile")
STYLES = ("short", "long", "curly", "bob", "buzz", "ponytail", "spiky", "afro", "bun", "short", "bald")
HATS = (None, None, "cap", None, "glasses", None, "beanie", None, None, "strawhat", "headphones", None, "hat", None, "beard", None, None, "bow", "glasses", None, "hardhat", "moustache", None, None)
POSES = ("stand", "walk", "hips", "wave", "stand", "phone", "crossed", "walk", "cheer", "pockets")


def contrast(c):
    return (0.95, 0.94, 0.90) if 0.3 * c[0] + 0.6 * c[1] + 0.1 * c[2] < 0.6 else (0.16, 0.19, 0.30)


def outfit(K, q, style, top, legs, number=7):
    """Details on the front and back of the upper body. The body itself is a plain box in the colour of the top."""
    f, second = K.flat, contrast(top)
    s, t, b = f(second, 0.75), f(top, 0.8), f(tuple(x * 0.72 for x in top), 0.8)
    if style == "stripes":
        for z in (3.62, 3.18, 2.74):
            q.box((0, 0, z), (2.01, 1.02, 0.20), s)
    elif style == "hoodie":
        tube(q, [(-0.72, -0.30, 3.98), (-0.66, 0.36, 4.06), (0.0, 0.62, 4.08), (0.66, 0.36, 4.06), (0.72, -0.30, 3.98)], [0.13, 0.20, 0.25, 0.20, 0.13], t, 12)
        q.box((0, 0.56, 3.72), (1.15, 0.22, 0.62), t, (-8, 0, 0), bevel=0.09)
        plate(q, [(-0.42, 3.02), (0.42, 3.02), (0.66, 2.62), (0.66, 2.46), (-0.66, 2.46), (-0.66, 2.62)], 0.09, b, (0, -0.52, 0))
        for x in (-0.17, 0.17):
            tube(q, [(x, -0.52, 3.98), (x * 1.1, -0.54, 3.7), (x * 1.05, -0.53, 3.40)], 0.030, s, 8), q.ball((x * 1.05, -0.53, 3.36), 0.05, s, sub=2)
    elif style == "jacket":
        q.box((0, -0.500, 3.24), (0.74, 0.03, 1.52), s)
        for x in (-1, 1):
            plate(q, [(x * 0.30, 2.40), (x * 1.00, 2.40), (x * 1.00, 3.99), (x * 0.42, 3.99)], 0.075, t, (0, -0.515, 0))
            plate(q, [(x * 0.40, 4.02), (x * 0.76, 4.02), (x * 0.66, 3.52), (x * 0.30, 3.30)], 0.05, b, (0, -0.565, 0))
            q.box((x * 0.70, -0.555, 2.74), (0.34, 0.03, 0.06), b)
    elif style == "overalls":
        d = f(tuple(x * 0.9 for x in legs), 0.85)
        q.box((0, 0, 2.62), (2.03, 1.04, 0.44), d).box((0, -0.515, 3.10), (1.16, 0.07, 0.74), d, bevel=0.02).box((0, -0.555, 3.14), (0.52, 0.03, 0.34), f(tuple(x * 0.7 for x in legs), 0.85))
        for x in (-0.46, 0.46):
            q.box((x, -0.515, 3.70), (0.20, 0.06, 0.64), d).box((x, 0, 4.005), (0.20, 1.08, 0.04), d).box((x, 0.52, 3.40), (0.20, 0.05, 1.25), d).cyl((x, -0.565, 3.38), 0.075, 0.04, f((1, 0.80, 0.3), 0.25), (90, 0, 0), seg=16)
    elif style == "number":
        q.text(str(number), (0, -0.503, 3.24), 1.15, s)
        q.box((0, 0, 3.94), (2.01, 1.02, 0.10), s).box((0, 0, 2.46), (2.01, 1.02, 0.10), s)
    elif style == "star":
        plate(q, [(math.sin(k * math.pi / 5) * (0.46 if k % 2 == 0 else 0.20), 3.26 + math.cos(k * math.pi / 5) * (0.46 if k % 2 == 0 else 0.20)) for k in range(10)], 0.03, s, (0, -0.505, 0))
    elif style == "shirt":  # collar and buttons
        for x in (-1, 1):
            plate(q, [(0.0, 3.86), (x * 0.20, 3.60), (x * 0.50, 3.84), (x * 0.46, 4.02), (0.0, 4.02)], 0.06, s if sum(top) < 2.3 else b, (0, -0.52, 0))
        q.box((0, -0.500, 3.05), (0.20, 0.025, 1.26), b)
        for z in (3.45, 3.12, 2.79):
            q.cyl((0, -0.520, z), 0.045, 0.025, s, (90, 0, 0), seg=14)
        q.box((0.52, -0.503, 3.36), (0.40, 0.03, 0.40), b)
    elif style == "vest":
        white = f((0.94, 0.94, 0.92), 0.8)
        q.box((0, 0, 3.985), (1.0, 1.02, 0.05), white)
        plate(q, [(-0.44, 4.0), (0.44, 4.0), (0.0, 3.25)], 0.03, white, (0, -0.50, 0))
        plate(q, [(-0.10, 3.94), (0.10, 3.94), (0.06, 3.80), (0.12, 3.36), (0.0, 3.26), (-0.12, 3.36), (-0.06, 3.80)], 0.05, f((0.75, 0.15, 0.18), 0.6), (0, -0.52, 0))
        for z in (3.02, 2.78, 2.54):
            q.cyl((0, -0.505, z), 0.05, 0.03, f((1, 0.80, 0.3), 0.25), (90, 0, 0), seg=14)
    return q


def scaled(q):
    return q._paint(list(q.bm.verts), q.mats[0], Matrix.Scale(U, 4), None)


def _limb(q, joint, turn, pieces):
    """Boxes hanging from a joint: [(from, to, width, mat)] measured down the limb, turned (forward, out) in degrees."""
    m = Matrix.Translation(joint) @ Matrix.Rotation(math.radians(-turn[0]), 4, "X") @ Matrix.Rotation(math.radians(turn[1]), 4, "Y")
    for a, b, w, mat in pieces:
        old = set(q.bm.verts)
        q.box((0, 0, -(a + b) / 2), (w, w, b - a), mat, bevel=0.05)
        q._paint([v for v in q.bm.verts if v not in old], mat, m, None)
    return m @ Vector((0, 0, -pieces[-1][1]))


def _arm(q, side, upper, lower, sleeve, skin, short, w=0.74):
    """An arm bent at the elbow; upper and lower are (forward, out toward its own side)."""
    j = Vector((side * 1.36, 0, 3.90))
    elbow = _limb(q, j, (upper[0], -side * upper[1]), [(-0.08, 1.0, w, sleeve)])
    q.ball(elbow, w * 0.52, skin if short else sleeve, sub=2)
    _limb(q, elbow, (lower[0], -side * lower[1]), [(0.0, 0.55, w * 0.97, skin if short else sleeve), (0.55, 0.88, w * 0.95, skin)])


def body(K, name, look, pose, zombie=False):
    f, q = K.flat, Parts()
    pattern = ("noise", 3, 0.35) if zombie else ()
    top, legs, skin, shoe = f(look["top"], 0.8, *pattern), f(look["legs"], 0.85, *pattern), f(look["skin"], 0.6), f(look["shoes"], 0.5)
    stride = 17 if pose == "walk" else 0
    dress = look["outfit"] == "dress"
    for s in (-1, 1):
        low = skin if look["shorts"] or dress else legs
        _limb(q, (s * 0.5, 0, 2.0), (s * stride, 0), [(0.0, 1.0, 0.97, legs if not dress else skin), (0.98, 1.74, 0.955, low), (1.72, 2.0, 1.0, shoe)])
    q.box((0, 0, 2.2), (1.98, 0.98, 0.42), legs if not dress else top, bevel=0.04).box((0, 0, 3.2), (1.98, 0.98, 1.6), top, bevel=0.05)
    if dress:
        turned(q, [(1.0, 2.55), (1.10, 2.2), (1.36, 1.25), None, (1.28, 1.25)], top, seg=32, square=0.62, size=(1, 0.72, 1))
        q.box((0, 0, 2.5), (2.02, 1.02, 0.18), f(contrast(look["top"]), 0.6))
    else:
        outfit(K, q, look["outfit"], look["top"], look["legs"], look["number"])
    arms = {"stand": ((4, 5), (12, 3)), "walk": None, "hips": ((-18, 42), (22, -52)), "crossed": ((38, 6), (92, -68)), "pockets": ((-10, 10), (22, -6)), "cheer": ((165, 22), (172, 10))}
    for s in (-1, 1):
        if zombie:
            a, b = (74 + 9 * s, 3), (84 + 14 * s, 2)
        elif pose == "walk":
            a, b = (-s * 24, 5), (-s * 24 + 22, 2)
        elif pose == "wave":
            a, b = ((20, 125), (0, 165)) if s < 0 else ((4, 6), (14, 3))
        elif pose == "phone":
            a, b = ((30, 8), (112, -14)) if s < 0 else ((4, 6), (14, 3))
        else:
            a, b = arms.get(pose, arms["stand"])
        _arm(q, s, a, b, top, skin, look["short"])
    if pose == "phone" and not zombie:
        q.box((-1.10, -1.16, 3.42), (0.42, 0.07, 0.82), f((0.07, 0.07, 0.10), 0.2), (-22, 0, 0), bevel=0.02)
    if look["bag"]:
        c = f(look["bag"], 0.7)
        q.box((0, 0.80, 3.15), (1.30, 0.62, 1.35), c, bevel=0.14).box((0, 1.12, 2.90), (0.90, 0.16, 0.62), c, bevel=0.05)
        for x in (-0.62, 0.62):
            q.box((x, 0, 4.0), (0.20, 1.08, 0.05), c).box((x, -0.52, 3.42), (0.20, 0.06, 1.14), c)
    o = scaled(q).build(name)
    o.hide_render = True
    return o


HAIR_MESHES = {}


def head(K, name, look, mood, zombie=False):
    """The head turns around its own origin, the neck."""
    f, q = K.flat, Parts()
    centre = Vector((0, 0, 0.6 * U))
    q.box((0, 0, 0.6), (1.2, 1.2, 1.2), f(look["skin"], 0.55), bevel=0.16)
    scaled(q)
    hat = look["hat"]
    if look["hair"] != "bald":
        key = (look["hair"], hat if hat in SHELLS or hat in ("headphones", "goggles") else None)
        if key not in HAIR_MESHES or HAIR_MESHES[key].name not in bpy.data.meshes:
            o = sculpt_hair("CrowdHair", key[0], f((0.1, 0.1, 0.1)), centre, U, key[1], light=0.14)
            HAIR_MESHES[key] = o.data
            o.data.use_fake_user = True
            bpy.data.objects.remove(o)
        me = HAIR_MESHES[key]
        me.materials.clear(), me.materials.append(f(look["hair_colour"], 0.5))
        o = link(bpy.data.objects.new("CrowdHair", me))
        absorb(q, o, True)
    face = Face(K, name, look["skin"], look["iris"], U, centre, lambda a, b, k: tuple(x + (y - x) * k for x, y in zip(a, b)), zombie, looks=look["face"])
    face.show(mood, alive=False)
    absorb(q, face.obj)
    if hat:
        w = wear(K, hat, look["top"], look["hair_colour"])
        w._paint(list(w.bm.verts), w.mats[0], Matrix.Translation(centre) @ Matrix.Scale(U, 4), None)
        absorb(q, w.build("CrowdHat"))
    o = q.build(name)
    o.hide_render = True
    return o


def looks(count, seed=21, zombie=False):
    """How each of the count people looks: every list is dealt out like shuffled cards, so neighbours never match."""
    r = random.Random(seed)

    def deal(cards):
        hand = []
        while len(hand) < count:
            some = list(cards)
            r.shuffle(some)
            hand += some
        return hand
    dealt = {n: deal(c) for n, c in dict(skin=SKINS, top=TOPS, legs=LEGS, hair=STYLES, hair_colour=HAIRS, shoes=SHOES, iris=IRIS, hat=HATS, mood=MOODS, pose=POSES, outfit=(*OUTFITS, *OUTFITS, "dress", "dress"), build=("adult", "adult", "teen", "adult", "kid", "adult", "big")).items()}
    out = []
    for i in range(count):
        c = {n: v[i] for n, v in dealt.items()}
        c.update(face=traits(r, 1.6), number=r.randrange(1, 99), short=r.random() < 0.4, shorts=r.random() < 0.22, bag=r.choice(TOPS) if r.random() < 0.16 and c["outfit"] not in ("hoodie",) else None)
        if c["build"] == "kid":
            c["hat"] = c["hat"] if c["hat"] not in ("beard", "moustache", "hat", "hardhat") else "cap"
        elif c["hair_colour"] == HAIRS[-1]:  # grey hair: an old face
            c["mood"] = c["mood"] if c["mood"] != "shock" else "smile"
        if c["hair"] in ("long", "bob", "ponytail", "bun") and c["hat"] in ("beard", "moustache"):
            c["hat"] = "glasses"
        if c["hat"] == "bow" and c["hair"] in ("buzz", "bald", "spiky"):
            c["hat"] = None
        if c["outfit"] == "dress" and (c["hair"] not in ("long", "bob", "ponytail", "bun", "afro", "curly") or c["hat"] in ("beard", "moustache", "hardhat")):
            c["outfit"] = "shirt"
        if c["hair"] == "bald" and c["hat"] is None:
            c["hat"] = "beard"
        if zombie:
            c["skin"] = tuple(a * 0.25 + b * 0.75 for a, b in zip(c["skin"], (0.44, 0.66, 0.34)))
            c["top"], c["legs"] = (tuple(x * 0.55 + 0.06 for x in c[n]) for n in ("top", "legs"))
            c["hat"] = c["hat"] if c["hat"] in ("cap", "glasses", "hardhat", "beard") else None
            c["mood"], c["bag"], c["shoes"] = ("angry", "shock", "look")[i % 3], None, (0.28, 0.20, 0.14)
        out.append(c)
    return out


def people(K, count, seed=21, zombie=False):
    """[(body, head, size)]: count different people."""
    size = {"adult": (1.0, 1.0), "teen": (0.90, 0.92), "kid": (0.76, 0.76), "big": (1.13, 1.02)}
    return [(body(K, f"Folk{seed}_{i}", c, c["pose"], zombie), head(K, f"FolkHead{seed}_{i}", c, c["mood"], zombie), size[c["build"]]) for i, c in enumerate(looks(count, seed, zombie))]


__all__ = ["OUTFITS", "contrast", "outfit", "people", "looks", "scaled"]
