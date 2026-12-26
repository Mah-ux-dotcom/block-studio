"""Bodies with a natural shape: tapered chest and limbs, a neck, hands with fingers, shoes with soles, cloth with folds.

The proportions stay those of a blocky avatar, so every pose, hat and prop still fits. The main characters wear these shapes on
their skeleton; bystanders (Folk) are ten jointed pieces that take the same poses, so a passer-by really walks.
Lengths are in studs: feet at 0, neck at 4, the front toward -Y."""
from __future__ import annotations

import math

import bpy  # type: ignore
from mathutils import Euler, Matrix, Vector  # type: ignore

import anim_logic as A
from story_kit import Parts, lin, link
from story_shapes import outline

U = A.STUD
NECK = 0.13  # how far the head sits above the shoulders
ARM_X = 1.43  # the arms hang close to the chest


# ---------------------------------------------------------------- materials
def cloth(K, srgb, rough=0.85, folds=0.5, worn=0.0):
    """Fabric: soft folds, and a colour that is never perfectly even. worn 0..1: dirty patches."""
    key = ("cloth", tuple(srgb), rough, folds, worn)
    if key in K.mats:
        return K.mats[key]
    m = bpy.data.materials.new("K_" + str(len(K.mats)))
    m.use_nodes = True
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    c = lin(srgb)
    co, big, mix, bump = (nt.nodes.new("ShaderNode" + n) for n in ("TexCoord", "TexNoise", "Mix", "Bump"))
    big.inputs["Scale"].default_value, big.inputs["Detail"].default_value, big.inputs["Distortion"].default_value = 5.5, 1.5, 1.2
    mix.data_type = "RGBA"
    mix.inputs[6].default_value, mix.inputs[7].default_value = (*(x * (0.76 - 0.3 * worn) for x in c), 1), (*(min(1, x * 1.08) for x in c), 1)
    bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = folds, 0.035
    for a, z in ((co.outputs["Object"], big.inputs["Vector"]), (big.outputs[0], mix.inputs["Factor"]), (mix.outputs[2], b.inputs["Base Color"]), (big.outputs[0], bump.inputs["Height"]), (bump.outputs[0], b.inputs["Normal"])):
        nt.links.new(a, z)
    b.inputs["Roughness"].default_value = rough
    K.finish(m, b.outputs[0])
    K.mats[key] = m
    return m


# ---------------------------------------------------------------- shapes
def figure(co):
    """Bends the straight box of a body, and everything worn on it, into a chest with shoulders and a waist."""
    x, y, z = co
    waist = math.exp(-((z - 2.62) / 0.42) ** 2)
    x *= 1 - 0.085 * waist
    y *= 1 - 0.07 * waist
    if z > 3.45:
        side = max(0.0, min(1.0, (abs(x) - 0.40) / 0.62))
        z -= 0.20 * side * side * (3 - 2 * side) * min(1.0, (z - 3.45) / 0.5)
    return Vector((x, y, z))


def shaped(q):
    """Clothes modelled for a straight box, bent to the chest."""
    for v in q.bm.verts:
        v.co = figure(v.co)
    return q


def loft(q, rings, mat, seg=24, square=0.55, bend=None):
    """A closed skin through rings (z, half width, half depth[, x, y]) from the bottom up."""
    bm, made = q.bm, []
    for z, w, d, *c in rings:
        cx, cy = c or (0, 0)
        ring = []
        for k in range(seg):
            x, y = outline((k + 0.5) * math.tau / seg, 1.0, square)
            co = Vector((cx + x * w, cy + y * d, z))
            ring.append(bm.verts.new(bend(co) if bend else co))
        made.append(ring)
    for a, b in zip(made, made[1:]):
        for k in range(seg):
            j = (k + 1) % seg
            bm.faces.new((a[k], a[j], b[j], b[k]))
    bm.faces.new(made[0][::-1]), bm.faces.new(made[-1])
    return q._paint([v for r in made for v in r], mat, Matrix(), True)


def dome(z0, z1, w, d, n=4, up=True, x=0.0):
    """Rings that close a limb with a round end."""
    out = []
    for i in range(1, n + 1):
        a = i / n * math.pi / 2 * 0.96
        out.append((z0 + (z1 - z0) * math.sin(a), w * math.cos(a), d * math.cos(a), x, 0))
    return out if up else out[::-1]


def chest(q, mat, skin):
    loft(q, [(2.38, 0.93, 0.45), (2.42, 0.97, 0.48), *((2.55 + k * 0.17, 1.0, 0.5) for k in range(8)), (3.90, 0.985, 0.485), (3.97, 0.93, 0.44), (4.01, 0.80, 0.36)], mat, 32, 0.42, figure)
    return loft(q, [(3.90, 0.40, 0.36), (4.02, 0.35, 0.33), (4.22, 0.33, 0.31)], skin, 20, 0.85)


def hips(q, mat, band):
    loft(q, [(1.86, 0.62, 0.36), (1.94, 0.86, 0.45), (2.06, 0.94, 0.485), (2.22, 0.95, 0.485), (2.36, 0.93, 0.465)], mat, 32, 0.45)
    return loft(q, [(2.33, 0.945, 0.48), (2.35, 0.955, 0.49), (2.44, 0.95, 0.485), (2.46, 0.93, 0.47)], band, 32, 0.45)


def upper_arm(q, sleeve, skin, short, x=0.0):
    """From the shoulder (0) down to the elbow (-1)."""
    if short:
        loft(q, [(-1.02, 0.36, 0.37, x, 0), (-0.55, 0.385, 0.40, x, 0), (-0.40, 0.39, 0.41, x, 0)], skin)
        return loft(q, [(-0.62, 0.42, 0.44, x, 0), (-0.60, 0.455, 0.475, x, 0), (-0.45, 0.45, 0.47, x, 0), (-0.15, 0.45, 0.47, x, 0), *dome(-0.08, 0.10, 0.44, 0.46, x=x)], sleeve)
    return loft(q, [(-1.02, 0.395, 0.41, x, 0), (-0.75, 0.415, 0.43, x, 0), (-0.40, 0.44, 0.46, x, 0), (-0.12, 0.445, 0.465, x, 0), *dome(-0.08, 0.10, 0.44, 0.46, x=x)], sleeve)


def lower_arm(q, sleeve, skin, short, x=0.0):
    """From the elbow (0) down to the wrist (-0.75)."""
    if short:
        return loft(q, [(-0.80, 0.25, 0.28, x, 0), (-0.60, 0.29, 0.32, x, 0), (-0.25, 0.355, 0.37, x, 0), (0.02, 0.36, 0.37, x, 0)], skin)
    loft(q, [(-0.80, 0.25, 0.28, x, 0), (-0.60, 0.27, 0.30, x, 0)], skin)
    return loft(q, [(-0.74, 0.30, 0.33, x, 0), (-0.72, 0.345, 0.375, x, 0), (-0.60, 0.35, 0.38, x, 0), (-0.58, 0.33, 0.36, x, 0), (-0.25, 0.375, 0.395, x, 0), (0.02, 0.395, 0.41, x, 0)], sleeve)


def hand(q, skin, side, x=0.0):
    """Below the wrist (0): a palm that faces the body, four fingers a little curled, and a thumb in front."""
    inward = -side
    loft(q, [(-0.36, 0.14, 0.29, x, 0), (-0.30, 0.165, 0.315, x, 0), (-0.12, 0.18, 0.31, x, 0), (0.0, 0.19, 0.27, x, 0), (0.08, 0.20, 0.25, x, 0)], skin, 20, 0.6)
    for k in range(4):
        y = -0.225 + k * 0.15
        long = (0.26, 0.31, 0.29, 0.22)[k]
        for a, b, r, dx in ((-0.30, -0.30 - long * 0.55, 0.083, 0.03), (-0.28 - long * 0.5, -0.30 - long, 0.075, 0.10)):
            z = (a + b) / 2
            q.ball((x + inward * dx, y, z), 1, skin, (r * 1.05, r, abs(b - a) / 2 + r * 0.7), 2)
    q.ball((x + inward * 0.07, -0.33, -0.16), 1, skin, (0.092, 0.092, 0.20), 2)
    return q.ball((x + inward * 0.12, -0.375, -0.30), 1, skin, (0.082, 0.082, 0.13), 2)


def thigh(q, mat):
    return loft(q, [(-1.02, 0.41, 0.425), (-0.7, 0.44, 0.455), (-0.3, 0.468, 0.48), (-0.05, 0.47, 0.485), *dome(-0.02, 0.10, 0.46, 0.47)], mat, 24, 0.5)


def shin(q, mat, skin, short):
    if short:
        loft(q, [(-0.82, 0.25, 0.27), (-0.35, 0.33, 0.35), (-0.10, 0.34, 0.36)], skin)
        return loft(q, [(-0.22, 0.44, 0.455), (-0.20, 0.46, 0.475), (0.02, 0.42, 0.435)], mat, 24, 0.5)
    return loft(q, [(-0.82, 0.38, 0.41), (-0.80, 0.415, 0.445), (-0.70, 0.41, 0.44), (-0.68, 0.39, 0.42), (-0.35, 0.40, 0.42), (0.02, 0.41, 0.425)], mat, 24, 0.5)


def shoe(q, mat, sole):
    """Below the ankle (0): the ground is at -0.25."""
    loft(q, [(-0.25, 0.40, 0.55, 0, -0.10), (-0.24, 0.43, 0.585, 0, -0.10), (-0.13, 0.43, 0.585, 0, -0.10), (-0.12, 0.41, 0.565, 0, -0.10)], sole, 24, 0.7)
    return loft(q, [(-0.14, 0.41, 0.56, 0, -0.10), (0.00, 0.395, 0.53, 0, -0.08), (0.10, 0.37, 0.44, 0, 0.0), (0.22, 0.345, 0.37, 0, 0.04), (0.28, 0.32, 0.34, 0, 0.05)], mat, 24, 0.72)


def features(q, skin, centre, size=1.0):
    """What stands out from a head besides hair: ears and a nose."""
    for s in (-1, 1):
        q.ball(centre + Vector((s * 0.605, 0.04, -0.10)) * size, 1, skin, tuple(k * size for k in (0.065, 0.12, 0.17)), 2)
    q.ball(centre + Vector((0, -0.605, -0.145)) * size, 1, skin, tuple(k * size for k in (0.062, 0.062, 0.052)), 2)
    return q


def dark(c, k=0.55):
    return tuple(x * k for x in c)


def mesh(q, name, centre=(0, 0, 0)):
    """Mesh in metres around centre (studs)."""
    for v in q.bm.verts:
        v.co = (v.co - Vector(centre)) * U
    o = q.build(name)
    me = o.data
    bpy.data.objects.remove(o)
    return me


def wear_body(K, name, skin, top, bottom, shoes, sleeves="long", legs="long"):
    """Swap the plain boxes of an avatar made by build_avatar for these shapes."""
    s, t, b, w = K.flat(skin, 0.5), cloth(K, top), cloth(K, bottom, 0.9), K.flat(shoes, 0.45)
    sole = K.flat((0.93, 0.93, 0.90) if sum(shoes) < 2.4 else (0.55, 0.57, 0.62), 0.7)
    short, bare = sleeves == "short", legs != "long"
    J = A.JOINTS
    made = {"UpperTorso": chest(Parts(), t, s), "LowerTorso": hips(Parts(), b, cloth(K, dark(bottom), 0.7))}
    at = {"UpperTorso": (0, 0, 0), "LowerTorso": (0, 0, 0)}
    for side, k in (("Left", 1), ("Right", -1)):
        dx = k * (ARM_X - 1.5)
        made.update({side + "UpperArm": upper_arm(Parts(), t, s, short, dx), side + "LowerArm": lower_arm(Parts(), t, s, short, dx), side + "Hand": hand(Parts(), s, k, dx),
                     side + "UpperLeg": thigh(Parts(), b), side + "LowerLeg": shin(Parts(), b, s, bare), side + "Foot": shoe(Parts(), w, sole)})
        at.update({side + n: J[side + n] for n in ("UpperArm", "LowerArm", "Hand", "UpperLeg", "LowerLeg", "Foot")})
    for bone, q in made.items():
        o = bpy.data.objects[f"{name}_{bone}"]
        o.data = mesh(q, f"{name}_{bone}", Vector(J[bone]) + Vector(A.PARTS[bone][2]) - Vector(at[bone]))
    joints = []  # round elbows, knees and shoulders, so that a bent limb stays in one piece
    for side, k in (("Left", 1), ("Right", -1)):
        for bone, up, mat, r in (("LowerArm", "UpperArm", s if short else t, 0.375 if short else 0.405), ("LowerLeg", "UpperLeg", b, 0.425)):
            j = Vector(J[side + bone]) + Vector((k * (ARM_X - 1.5) if bone == "LowerArm" else 0, 0, 0))
            q = Parts().ball(j * U, r * U, mat, (0.98, 1.03, 1.0), 3)
            joints.append((q.build(f"{name}_{side}{bone}Joint"), side + up))
    return joints


# ---------------------------------------------------------------- bystanders
JOINT = {"Head": ("Body", (0, 0, 4.0 + NECK)), "LeftUpperArm": ("Body", (ARM_X, 0, 3.86)), "RightUpperArm": ("Body", (-ARM_X, 0, 3.86)), "LeftLowerArm": ("LeftUpperArm", (0, 0, -1.0)), "RightLowerArm": ("RightUpperArm", (0, 0, -1.0)),
         "LeftUpperLeg": ("Body", (0.5, 0, 2.0)), "RightUpperLeg": ("Body", (-0.5, 0, 2.0)), "LeftLowerLeg": ("LeftUpperLeg", (0, 0, -1.0)), "RightLowerLeg": ("RightUpperLeg", (0, 0, -1.0))}


class Folk:
    """Somebody in the background. meshes: {piece: mesh}; copies share them, so a second town costs little."""

    def __init__(self, name, meshes, size, luck):
        self.items, (wide, tall) = {}, size
        self.size, self.luck = tall, luck
        for piece in ("Body", *JOINT):
            o = link(bpy.data.objects.new(f"{name}_{piece}", meshes[piece]))
            if piece != "Body":
                parent, at = JOINT[piece]
                o.parent, o.location = self.items[parent], Vector(at) * U
            o.hide_render = True
            self.items[piece] = o
        self.root = self.items["Body"]
        self.root.scale = (wide, wide, tall)
        self.items["Head"].scale = (1, 1, wide / tall)
        self.shown = False

    def show(self, on=True):
        if self.shown != on:
            self.shown = on
            for o in self.items.values():
                o.hide_render = not on

    def at(self, x, y, z, heading, pose, look=(0.0, 0.0), lean=(0.0, 0.0)):
        """heading: 0 faces -Y; pose: {bone: degrees}, as for the main characters; look: head (down, sideways)."""
        self.show()
        root = pose.get("root", (0, 0, 0))
        self.root.location = (x, y, z + root[2] * U * self.size)
        self.root.rotation_euler = (math.radians(lean[0]), math.radians(lean[1]), math.radians(heading))
        for piece in JOINT:
            a = pose.get(piece, (0, 0, 0))
            if piece == "Head":
                a = (a[0] + look[0], a[1], a[2] + look[1])
            self.items[piece].rotation_euler = [math.radians(v) for v in a]
        return self


__all__ = ["NECK", "ARM_X", "cloth", "figure", "shaped", "loft", "chest", "hips", "features", "dark", "mesh", "wear_body", "upper_arm", "lower_arm", "hand", "thigh", "shin", "shoe", "Folk", "Euler"]
