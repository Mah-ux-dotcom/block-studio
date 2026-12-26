"""Toy-town film kit for narrated Roblox-style stories (runs inside Blender).

Everything is made from simple parts joined into few objects, coloured flat and saturated, so a
frame renders in about a second without a GPU. Units are metres; characters are R15 avatars
from roblox_animation.build_avatar posed with clip_logic.
"""
from __future__ import annotations

import math
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import bpy  # type: ignore  # first: it provides bmesh and mathutils
import bmesh  # type: ignore
import numpy as np
from mathutils import Euler, Matrix, Vector  # type: ignore

import anim_logic as A  # noqa: E402
import clip_logic as C  # noqa: E402
import roblox_animation as R  # noqa: E402
from story_face import Face  # noqa: E402

BLUE = (0.10, 0.45, 1.0)
WARM = (1.0, 0.72, 0.32)


def lin(c):
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)


# ---------------------------------------------------------------- materials
class Look:
    """Scene-wide controls every material reads: fog colour/density and window glow."""

    def __init__(self):
        g = bpy.data.node_groups.new("Fog", "ShaderNodeTree")
        g.interface.new_socket("Shader", in_out="INPUT", socket_type="NodeSocketShader")
        g.interface.new_socket("Shader", in_out="OUTPUT", socket_type="NodeSocketShader")
        n, l = g.nodes, g.links
        i, o = n.new("NodeGroupInput"), n.new("NodeGroupOutput")
        cam, path = n.new("ShaderNodeCameraData"), n.new("ShaderNodeLightPath")
        self.density = n.new("ShaderNodeValue")
        mul, exp, inv, only = (n.new("ShaderNodeMath") for _ in range(4))
        mul.operation, exp.operation, inv.operation, only.operation = "MULTIPLY", "EXPONENT", "SUBTRACT", "MULTIPLY"
        self.fog = n.new("ShaderNodeEmission")
        mix = n.new("ShaderNodeMixShader")
        l.new(cam.outputs["View Distance"], mul.inputs[0])
        l.new(self.density.outputs[0], mul.inputs[1])
        l.new(mul.outputs[0], exp.inputs[0])
        inv.inputs[0].default_value = 1
        l.new(exp.outputs[0], inv.inputs[1])
        l.new(inv.outputs[0], only.inputs[0])
        l.new(path.outputs["Is Camera Ray"], only.inputs[1])
        l.new(only.outputs[0], mix.inputs[0])
        l.new(i.outputs[0], mix.inputs[1])
        l.new(self.fog.outputs[0], mix.inputs[2])
        l.new(mix.outputs[0], o.inputs[0])
        self.group = g
        self.mats, self.glows, self.fog_now = {}, {}, None
        self.set_fog((0.5, 0.6, 0.8), 0)

    def set_fog(self, srgb, density):
        """density: fraction lost per metre, e.g. 0.01 light haze, 0.15 thick fog."""
        if self.fog_now == (tuple(srgb), density):
            return
        self.fog_now = (tuple(srgb), density)
        self.fog.inputs[0].default_value = (*lin(srgb), 1)
        self.density.outputs[0].default_value = -density

    def finish(self, mat, shader):
        nt = mat.node_tree
        f = nt.nodes.new("ShaderNodeGroup")
        f.node_tree = self.group
        out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
        nt.links.new(shader, f.inputs[0])
        nt.links.new(f.outputs[0], out.inputs["Surface"])

    def flat(self, srgb, rough=0.6, pattern=None, scale=1.0, amount=0.25):
        """Coloured toy plastic; pattern: None, noise (grass, concrete), planks or brick."""
        key = ("flat", tuple(srgb), rough, pattern, scale, amount)
        if key in self.mats:
            return self.mats[key]
        m = bpy.data.materials.new("K_" + str(len(self.mats)))
        m.use_nodes = True
        nt = m.node_tree
        b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
        c = lin(srgb)
        dark = tuple(x * (1 - amount) for x in c)
        b.inputs["Base Color"].default_value = (*c, 1)
        b.inputs["Roughness"].default_value = rough
        if pattern:
            co = nt.nodes.new("ShaderNodeTexCoord")
            if pattern == "noise":
                t = nt.nodes.new("ShaderNodeTexNoise")
                t.inputs["Scale"].default_value = scale
                t.inputs["Detail"].default_value = 3
                mix = nt.nodes.new("ShaderNodeMix")
                mix.data_type = "RGBA"
                mix.inputs[6].default_value, mix.inputs[7].default_value = (*dark, 1), (*c, 1)
                nt.links.new(co.outputs["Object"], t.inputs["Vector"])
                nt.links.new(t.outputs[0], mix.inputs["Factor"])
                nt.links.new(mix.outputs[2], b.inputs["Base Color"])
            else:
                t = nt.nodes.new("ShaderNodeTexBrick")
                t.inputs["Color1"].default_value, t.inputs["Color2"].default_value = (*c, 1), (*tuple(x * 0.86 for x in c), 1)
                t.inputs["Mortar"].default_value = (*(lin((0.8, 0.76, 0.7)) if pattern == "brick" else dark), 1)
                t.inputs["Scale"].default_value = scale
                t.inputs["Mortar Size"].default_value = 0.02 if pattern == "brick" else 0.012
                if pattern == "planks":
                    t.inputs["Brick Width"].default_value, t.inputs["Row Height"].default_value = 3.0, 0.2
                # walls: run the pattern along whichever horizontal axis the wall uses
                sep, com, add = nt.nodes.new("ShaderNodeSeparateXYZ"), nt.nodes.new("ShaderNodeCombineXYZ"), nt.nodes.new("ShaderNodeMath")
                nt.links.new(co.outputs["Object"], sep.inputs[0])
                nt.links.new(sep.outputs[0], add.inputs[0])
                nt.links.new(sep.outputs[1], add.inputs[1])
                nt.links.new(add.outputs[0], com.inputs[0])
                nt.links.new(sep.outputs[2], com.inputs[1])
                nt.links.new(com.outputs[0], t.inputs["Vector"])
                nt.links.new(t.outputs[0], b.inputs["Base Color"])
        self.finish(m, b.outputs[0])
        self.mats[key] = m
        return m

    def glow(self, name, srgb, strength=1.0):
        """Named emissive material; change it per shot with set_glow."""
        if name in self.mats:
            return self.mats[name]
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        e = nt.nodes.new("ShaderNodeEmission")
        e.name = "Glow"
        self.finish(m, e.outputs[0])
        self.mats[name] = m
        self.set_glow(name, srgb, strength)
        return m

    def set_glow(self, name, srgb, strength):
        if self.glows.get(name) == (tuple(srgb), strength):
            return
        self.glows[name] = (tuple(srgb), strength)
        e = self.mats[name].node_tree.nodes["Glow"]
        e.inputs[0].default_value = (*lin(srgb), 1)
        e.inputs[1].default_value = strength

    def halo(self, name, beam=False):
        """Soft additive glow: a disc that fades to its edge, or a cone that fades along Z."""
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        n, l = nt.nodes, nt.links
        co, e, tr, add = n.new("ShaderNodeTexCoord"), n.new("ShaderNodeEmission"), n.new("ShaderNodeBsdfTransparent"), n.new("ShaderNodeAddShader")
        e.name = "Glow"
        ramp, power, path, only = n.new("ShaderNodeMapRange"), n.new("ShaderNodeMath"), n.new("ShaderNodeLightPath"), n.new("ShaderNodeMath")
        strength = n.new("ShaderNodeValue")
        strength.name = "Strength"
        if beam:
            sep = n.new("ShaderNodeSeparateXYZ")
            l.new(co.outputs["Generated"], sep.inputs[0])
            l.new(sep.outputs[2], ramp.inputs[0])
        else:
            length = n.new("ShaderNodeVectorMath")
            length.operation = "LENGTH"
            l.new(co.outputs["Object"], length.inputs[0])
            l.new(length.outputs["Value"], ramp.inputs[0])
            ramp.inputs[1].default_value, ramp.inputs[2].default_value = 1.0, 0.0
        power.operation, only.operation = "POWER", "MULTIPLY"
        power.inputs[1].default_value = 1.6 if beam else 2.6
        l.new(ramp.outputs[0], power.inputs[0])
        mul = n.new("ShaderNodeMath")
        mul.operation = "MULTIPLY"
        l.new(power.outputs[0], mul.inputs[0])
        l.new(strength.outputs[0], mul.inputs[1])
        l.new(mul.outputs[0], only.inputs[0])
        l.new(path.outputs["Is Camera Ray"], only.inputs[1])
        l.new(only.outputs[0], e.inputs[1])
        l.new(e.outputs[0], add.inputs[0])
        l.new(tr.outputs[0], add.inputs[1])
        l.new(add.outputs[0], next(x for x in n if x.type == "OUTPUT_MATERIAL").inputs["Surface"])
        return m


def set_halo(obj, srgb, strength):
    nt = obj.data.materials[0].node_tree
    nt.nodes["Glow"].inputs[0].default_value = (*lin(srgb), 1)
    nt.nodes["Strength"].outputs[0].default_value = strength
    obj.hide_render = strength <= 0.001


# ---------------------------------------------------------------- geometry
def link(obj):
    bpy.context.scene.collection.objects.link(obj)
    return obj


class Parts:
    """Collects boxes, cylinders, balls and prisms, then joins them into one object."""

    def __init__(self):
        self.bm = bmesh.new()
        self.mats = []

    def _paint(self, verts, mat, m, smooth=False):
        if mat not in self.mats:
            self.mats.append(mat)
        k = self.mats.index(mat)
        for v in verts:
            v.co = m @ v.co
        if smooth is None:  # only move them
            return self
        for f in {f for v in verts for f in v.link_faces}:
            f.material_index, f.smooth = k, smooth
        return self

    @staticmethod
    def _m(at, rot=(0, 0, 0), size=(1, 1, 1)):
        return Matrix.Translation(at) @ Euler([math.radians(x) for x in rot]).to_matrix().to_4x4() @ Matrix.Diagonal((*size, 1))

    def box(self, at, size, mat, rot=(0, 0, 0), bevel=0.0):
        r = bmesh.ops.create_cube(self.bm, size=1)
        self._paint(r["verts"], mat, self._m((0, 0, 0), size=size))
        verts = r["verts"]
        if bevel:
            edges = list({e for v in verts for e in v.link_edges})
            b = bmesh.ops.bevel(self.bm, geom=edges, offset=bevel, segments=2, affect="EDGES", profile=0.5)
            faces = set(b["faces"]) | {f for v in b["verts"] for f in v.link_faces}
            verts = list({v for f in faces for v in f.verts})
        return self._paint(verts, mat, self._m(at, rot))

    def cyl(self, at, r, h, mat, rot=(0, 0, 0), r2=None, seg=20):
        v = bmesh.ops.create_cone(self.bm, cap_ends=True, segments=seg, radius1=r, radius2=r if r2 is None else r2, depth=h)["verts"]
        self._paint(v, mat, self._m(at, rot), True)
        for f in {f for x in v for f in x.link_faces}:
            if len(f.verts) > 4:
                f.smooth = False
        return self

    def ball(self, at, r, mat, size=(1, 1, 1), sub=3):
        v = bmesh.ops.create_icosphere(self.bm, subdivisions=sub, radius=r)["verts"]
        return self._paint(v, mat, self._m(at, size=size), True)

    def prism(self, at, size, mat, rot=(0, 0, 0)):
        """Gable roof: ridge along local Y, base centred on `at`."""
        x, y, z = size[0] / 2, size[1] / 2, size[2]
        v = [self.bm.verts.new(p) for p in ((-x, -y, 0), (x, -y, 0), (0, -y, z), (-x, y, 0), (x, y, 0), (0, y, z))]
        for f in ((0, 1, 2), (5, 4, 3), (0, 2, 5, 3), (2, 1, 4, 5), (1, 0, 3, 4)):
            self.bm.faces.new([v[i] for i in f])
        return self._paint(v, mat, self._m(at, rot))

    def text(self, words, at, size, mat, rot=(90, 0, 0)):
        """Flat lettering, centred; the default turn makes it face -Y."""
        cu = bpy.data.curves.new("Words", "FONT")
        cu.body, cu.size, cu.align_x, cu.align_y, cu.extrude, cu.resolution_u = words, size, "CENTER", "CENTER", 0.002, 3
        o = link(bpy.data.objects.new("Words", cu))
        me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        old = set(self.bm.verts)
        self.bm.from_mesh(me)
        self._paint([v for v in self.bm.verts if v not in old], mat, self._m(at, rot))
        bpy.data.objects.remove(o)
        bpy.data.meshes.remove(me)
        return self

    def build(self, name, at=(0, 0, 0), rot=0.0):
        me = bpy.data.meshes.new(name)
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces)
        self.bm.to_mesh(me)
        self.bm.free()
        for m in self.mats:
            me.materials.append(m)
        o = link(bpy.data.objects.new(name, me))
        o.location, o.rotation_euler = at, (0, 0, math.radians(rot))
        return o


def disc(name, mat, radius):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_circle(bm, cap_ends=True, segments=32, radius=1)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    o = link(bpy.data.objects.new(name, me))
    o.scale = (radius,) * 3
    o.visible_shadow = False
    return o


# ---------------------------------------------------------------- town
def house(K, name, at, rot, wall, trim, door, roof, rng):
    """Two storeys, front on local -Y, porch, shutters, flower boxes."""
    p = Parts()
    w = K.flat(wall, 0.7, "planks", 1.0, 0.3)
    white, glass = K.flat((0.95, 0.95, 0.93)), K.glow("Window", (0.55, 0.66, 0.78), 0.5)
    t, d, r, stone = K.flat(trim), K.flat(door, 0.3), K.flat(roof, 0.8, "noise", 6), K.flat((0.55, 0.36, 0.28), 0.8, "brick", 2.2)
    p.box((0, 0, 0.2), (7.4, 6.4, 0.4), stone).box((0, 0, 3.2), (7, 6, 5.6), w)
    p.prism((0, 0, 6.0), (7.8, 6.9, 2.4), r).prism((0, 0, 5.9), (7.0, 6.02, 2.1), w)
    p.box((2.2, 1.2, 7.8), (0.8, 0.8, 1.9), stone)
    for x, z in ((-2.1, 4.5), (2.1, 4.5), (2.1, 1.9)):
        p.box((x, -3.0, z), (1.6, 0.16, 1.7), white).box((x, -3.06, z), (1.3, 0.12, 1.4), glass)
        p.box((x, -3.13, z), (0.08, 0.06, 1.4), white).box((x, -3.13, z), (1.3, 0.06, 0.08), white)
        for s in (-1, 1):
            p.box((x + s * 1.07, -3.05, z), (0.5, 0.1, 1.7), t)
        p.box((x, -3.2, z - 1.0), (1.6, 0.4, 0.28), K.flat((0.42, 0.26, 0.16)))
        for i in range(6):
            p.ball((x - 0.65 + i * 0.26, -3.22, z - 0.8), 0.12, K.flat(rng.choice(((0.9, 0.2, 0.3), (1, 0.8, 0.2), (0.7, 0.3, 0.8), (1, 1, 1)))), sub=1)
    p.box((-1.4, -3.02, 1.55), (1.5, 0.12, 2.5), white).box((-1.4, -3.09, 1.5), (1.2, 0.12, 2.3), d).ball((-1.0, -3.2, 1.45), 0.07, K.flat((1, 0.8, 0.2), 0.2), sub=2)
    p.box((-1.4, -3.9, 0.2), (3.0, 1.9, 0.4), K.flat((0.6, 0.42, 0.28), 0.7, "planks", 1.5)).box((-1.4, -3.9, 3.05), (3.2, 2.0, 0.2), white)
    p.box((-1.4, -5.05, 0.1), (1.6, 0.5, 0.2), stone)
    for s in (-1, 1):
        p.box((-1.4 + s * 1.4, -4.7, 1.7), (0.2, 0.2, 2.6), white)
    return p.build(name, at, rot)


def round_tree(K, p, x, y, s, rng):
    g = K.flat(rng.choice(((0.25, 0.62, 0.18), (0.33, 0.68, 0.2), (0.2, 0.55, 0.2))), 0.9, "noise", 9, 0.35)
    p.cyl((x, y, 1.3 * s), 0.24 * s, 2.6 * s, K.flat((0.42, 0.26, 0.15), 0.9), r2=0.17 * s, seg=10)
    for dx, dy, dz, r in ((0, 0, 3.5, 1.3), (0.9, 0.2, 3.1, 0.95), (-0.9, -0.2, 3.2, 1.0), (0.1, 0.8, 3.1, 0.9), (0.1, -0.8, 3.0, 0.9)):
        p.ball((x + dx * s, y + dy * s, dz * s), r * s, g)


def pine(K, p, x, y, s, shade=1.0):
    g = K.flat((0.10 * shade, 0.36 * shade, 0.20 * shade), 0.9, "noise", 7, 0.35)
    p.cyl((x, y, 0.8 * s), 0.22 * s, 1.6 * s, K.flat((0.33 * shade, 0.21 * shade, 0.13 * shade), 0.9), seg=8)
    for k, (z, r) in enumerate(((2.1, 1.5), (3.2, 1.15), (4.2, 0.8))):
        p.cyl((x, y, z * s), r * s, 1.7 * s, g, r2=0.05, seg=12, rot=(0, 0, k * 13))


def car(K, name, at, rot, colour, lights="Headlight"):
    p = Parts()
    c, black, glass = K.flat(colour, 0.25), K.flat((0.06, 0.06, 0.07), 0.6), K.flat((0.16, 0.2, 0.26), 0.1)
    p.box((0, 0, 0.75), (1.9, 4.2, 0.7), c, bevel=0.12).box((0, 0.35, 1.35), (1.65, 2.3, 0.7), glass, bevel=0.1).box((0, 0.35, 1.72), (1.6, 2.0, 0.1), c, bevel=0.04)
    p.box((0, -2.12, 0.5), (1.95, 0.2, 0.22), black).box((0, 2.12, 0.5), (1.95, 0.2, 0.22), black)
    for s in (-1, 1):
        p.box((s * 0.65, -2.12, 0.86), (0.42, 0.08, 0.26), K.glow(lights, (1, 0.95, 0.75), 2)).box((s * 0.7, 2.12, 0.86), (0.3, 0.08, 0.2), K.flat((0.8, 0.05, 0.05), 0.3))
        for y in (-1.3, 1.3):
            p.cyl((s * 0.9, y, 0.4), 0.4, 0.3, black, (0, 90, 0)).cyl((s * 1.0, y, 0.4), 0.2, 0.14, K.flat((0.75, 0.75, 0.78), 0.3), (0, 90, 0))
    return p.build(name, at, rot)


def truck(K, name, at, rot, colour, lights):
    p = Parts()
    c, black, glass, white = K.flat(colour, 0.25), K.flat((0.06, 0.06, 0.07), 0.6), K.flat((0.16, 0.2, 0.26), 0.1), K.flat((0.94, 0.94, 0.92), 0.4)
    p.box((0, -2.3, 1.45), (2.3, 1.9, 2.1), c, bevel=0.15).box((0, -3.22, 1.85), (1.95, 0.12, 0.85), glass)
    p.box((0, 1.1, 1.9), (2.5, 4.7, 2.9), white, bevel=0.08).box((0, 0, 0.5), (2.2, 6.6, 0.3), black)
    p.box((0, -3.3, 0.55), (2.35, 0.25, 0.35), K.flat((0.7, 0.7, 0.72), 0.3)).box((0, -3.26, 1.1), (1.0, 0.1, 0.4), black)
    for s in (-1, 1):
        p.cyl((s * 0.85, -3.28, 1.1), 0.23, 0.12, K.glow(lights, (1, 0.95, 0.75), 6), (90, 0, 0))
        for y in (-2.3, 0.2, 2.4):
            p.cyl((s * 1.05, y, 0.5), 0.5, 0.35, black, (0, 90, 0))
    return p.build(name, at, rot)


def lamp_post(K, name, at, glow, rot=0.0):
    """Old-style street lantern; the glass uses the named glow material. Light sits at z = 4.35."""
    p = Parts()
    iron = K.flat((0.10, 0.12, 0.14), 0.35)
    p.cyl((0, 0, 0.18), 0.34, 0.36, iron, r2=0.24).cyl((0, 0, 0.5), 0.2, 0.3, iron, r2=0.13).cyl((0, 0, 2.1), 0.09, 3.6, iron)
    p.cyl((0, 0, 3.55), 0.2, 0.08, iron).box((0, 0, 3.4), (0.9, 0.07, 0.07), iron).ball((0.45, 0, 3.4), 0.07, iron, sub=2).ball((-0.45, 0, 3.4), 0.07, iron, sub=2)
    p.cyl((0, 0, 3.92), 0.16, 0.14, iron, r2=0.3).cyl((0, 0, 4.35), 0.27, 0.75, K.glow(glow, WARM, 3), r2=0.4, seg=6)
    for k in range(6):
        a = math.radians(60 * k)
        p.box((math.cos(a) * 0.345, math.sin(a) * 0.345, 4.35), (0.045, 0.045, 0.8), iron, (0, 0, 60 * k))
    p.cyl((0, 0, 4.88), 0.52, 0.35, iron, r2=0.12, seg=6).ball((0, 0, 5.12), 0.1, iron, sub=2)
    return p.build(name, at, rot)


# ---------------------------------------------------------------- faces and people
MOODS = ("smile", "grin", "look", "laugh", "sleep", "peace", "sad", "worried", "cry", "shock", "angry", "zombie")


def face_image(mood):
    """Decal for the front of the head, drawn like classic Roblox faces. Only needs numpy, which Blender ships."""
    import numpy as np
    name = "face_" + mood
    if name in bpy.data.images:
        return bpy.data.images[name]
    n = 1024
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
    px = np.zeros((n, n, 4), np.float32)
    ink, white, tongue, tear = (0.086, 0.063, 0.07, 1), (1, 1, 1, 1), (0.9, 0.27, 0.31, 1), (0.47, 0.78, 1, 0.92)

    def fill(mask, colour):
        px[mask] = colour

    def oval(x, y, rx, ry):
        return ((xx - x) / rx) ** 2 + ((yy - y) / ry) ** 2 <= 1

    def line(points, w=26):
        for (x0, y0), (x1, y1) in zip(points, points[1:]):
            dx, dy = x1 - x0, y1 - y0
            k = np.clip(((xx - x0) * dx + (yy - y0) * dy) / max(dx * dx + dy * dy, 1e-6), 0, 1)
            fill((xx - x0 - k * dx) ** 2 + (yy - y0 - k * dy) ** 2 <= (w / 2) ** 2, ink)

    def arc(cx, cy, rx, ry, a0, a1, w=26):
        line([(cx + rx * math.cos(math.radians(a)), cy + ry * math.sin(math.radians(a))) for a in range(a0, a1 + 1, 10)], w)

    def eye(x, y=440, rx=52, ry=88):
        fill(oval(x, y, rx, ry), ink)
        fill(oval(x - rx * 0.1, y - ry * 0.41, rx * 0.45, ry * 0.31), white)

    def open_mouth(top, bottom):
        fill(oval(512, (top + bottom) / 2, 160, (bottom - top) / 2) & (yy > (top + bottom) / 2), ink)
        fill(oval(512, bottom - 52, 92, 52) & (yy > bottom - 43), tongue)

    left, right = 330, 694
    if mood in ("smile", "grin", "look"):
        eye(left), eye(right)
        line([(left - 70, 290), (left, 268), (left + 60, 285)], 20), line([(right - 60, 285), (right, 268), (right + 70, 290)], 20)
        if mood == "smile":
            arc(512, 600, 150, 95, 20, 160)
        elif mood == "look":
            arc(512, 640, 80, 30, 20, 160)
        else:
            open_mouth(520, 790)
            fill((abs(xx - 512) < 132) & (yy > 655) & (yy < 683), white)
    elif mood in ("laugh", "sleep", "peace"):
        for x in (left, right):
            arc(x, 470 if mood == "laugh" else 420, 75, 65, *((190, 350) if mood == "laugh" else (10, 170)))
        if mood == "laugh":
            open_mouth(480, 800)
        else:
            arc(512, 620, 95, 55, 20, 160)
    elif mood in ("sad", "worried", "cry"):
        eye(left, 455), eye(right, 455)
        line([(left - 85, 325), (left + 60, 262)], 24), line([(right + 85, 325), (right - 60, 262)], 24)
        if mood == "worried":
            fill(oval(512, 705, 50, 45), ink)
        else:
            arc(512, 760, 110, 70, 205, 335)
        if mood == "cry":
            for x in (left, right):
                fill((abs(xx - x) < 26) & (yy > 560) & (yy < 780), tear)
                fill(oval(x, 780, 26, 26), tear)
    elif mood == "shock":
        for x in (left, right):
            fill(oval(x, 442, 100, 100), ink), fill(oval(x, 442, 84, 84), white), fill(oval(x, 442, 30, 30), ink)
        line([(left - 75, 290), (left + 50, 250)], 24), line([(right + 75, 290), (right - 50, 250)], 24)
        fill(oval(512, 707, 64, 82), ink)
    elif mood == "angry":
        eye(left, 460), eye(right, 460)
        line([(left - 85, 285), (left + 80, 372)], 34), line([(right + 85, 285), (right - 80, 372)], 34)
        arc(512, 745, 120, 55, 205, 335)
    elif mood.startswith("zombie"):  # one eye wide, one half shut, a crooked open mouth
        ring = (0.20, 0.27, 0.15, 1)
        for x, y, k in ((left, 430, 1.0), (right, 452, 0.78)):
            fill(oval(x, y, 122 * k, 122 * k), ring), fill(oval(x, y, 92 * k, 92 * k), (0.98, 0.97, 0.80, 1)), fill(oval(x + 8, y + 10, 24, 24), ink)
        fill((abs(xx - right) < 105) & (yy > 345) & (yy < 425), ring)
        line([(left - 100, 262), (left + 90, 300)], 26), line([(right - 80, 318), (right + 100, 330)], 26)
        if mood == "zombie_smile":
            arc(512, 600, 150, 95, 20, 160)
        if mood == "zombie_cry":
            for x, y, q in ((left - 10, 625, 40), (left - 40, 720, 30), (left + 22, 800, 36), (left - 14, 890, 26), (right, 615, 38), (right + 34, 705, 34), (right - 18, 800, 30), (right + 14, 890, 24)):
                fill(oval(x, y, q, q), (0.86, 0.80, 0.66, 1))
        mouth = (((xx - 512) / 175) ** 2 + ((yy - 690 - (xx - 512) * 0.12) / (88 if mood == "zombie" else 40)) ** 2) <= 1
        if mood == "zombie_smile":
            mouth &= False
        fill(mouth, ink)
        for x, up in ((420, 1), (500, 0), (575, 1), (628, 0)):
            y = 690 + (x - 512) * 0.12
            fill(mouth & (abs(xx - x) < 27) & ((yy < y - 28) if up else (yy > y + 30)), (0.93, 0.90, 0.70, 1))
        if mood == "zombie":
            line([(735, 560), (790, 640)], 14), line([(745, 625), (790, 580)], 14)
    # average 2x2 pixels for smooth edges (colour weighted by alpha), bottom row first as Blender wants
    a = px[..., 3:]
    small = np.concatenate([px[..., :3] * a, a], 2).reshape(n // 2, 2, n // 2, 2, 4).mean((1, 3))
    small[..., :3] /= np.maximum(small[..., 3:], 1e-6)
    small[small[..., 3] == 0, :3] = ink[:3]
    img = bpy.data.images.new(name, n // 2, n // 2, alpha=True)
    img.pixels.foreach_set(small[::-1].astype(np.float32).ravel())
    img.pack()
    return img


HAIR = ("curly", "short", "spiky", "long", "ponytail", "buzz", "bun", "afro", "bob", "bald")


def lock(points, radii, sides=10):
    """One lump-free tapered strand through points: vertices and faces of a rounded tube."""
    pts = [Vector(p) for p in points]
    n = 12
    path = []
    for i in range(n + 1):  # quadratic curve through start, control and end
        t = i / n
        a, b, c = pts[0], pts[1], pts[2]
        path.append(((1 - t) ** 2 * a + 2 * t * (1 - t) * b + t * t * c, radii[0] + (radii[1] - radii[0]) * t ** 1.4))
    verts, faces = [], []
    for i, (at, r) in enumerate(path):
        ahead = (path[min(i + 1, n)][0] - path[max(i - 1, 0)][0]).normalized()
        x = ahead.cross(Vector((0.31, 0.2, 0.93))).normalized()
        y = ahead.cross(x)
        verts += [at + (x * math.cos(k * math.tau / sides) + y * math.sin(k * math.tau / sides)) * r for k in range(sides)]
    for i in range(n):
        for k in range(sides):
            q = (k + 1) % sides
            faces.append((i * sides + k, i * sides + q, (i + 1) * sides + q, (i + 1) * sides + k))
    faces += [tuple(range(sides))[::-1], tuple(range(n * sides, (n + 1) * sides))]
    return verts, faces


def hair_shape(style):
    """(cap, locks) in head units: the head is 1.2 wide, its face looks to -Y and its top is at +0.6.
    cap: (centre, radii, lowest z of the front edge, squareness: 1 round, 0.4 nearly a box); locks: (start, control, end, thick, thin)."""
    r = random.Random(7)
    crown = (0.05, 0.12, 0.72)
    locks = []

    def fringe(n, z, sweep, thick=0.17, thin=0.05, wide=0.56):
        for i in range(n):
            x = -wide + 2 * wide * i / (n - 1)
            locks.append(((x * 0.45 - sweep * 0.25, -0.05, 0.76), (x * 0.95 - sweep * 0.1, -0.62, 0.78), (x + sweep * 0.16, -0.66, z + 0.05 * math.sin(i * 2.1)), thick, thin))

    def around(n, a0, a1, z, out=0.68, thick=0.2, thin=0.08, bulge=0.12):
        for i in range(n):
            a = math.radians(a0 + (a1 - a0) * i / (n - 1))  # 0 = right side, 90 = back
            x, y = math.cos(a), math.sin(a)
            locks.append(((x * 0.32, y * 0.32 + 0.05, 0.74), (x * (out + bulge), y * (out + bulge) + 0.04, 0.6), (x * out, y * out + 0.04, z + 0.05 * math.sin(i * 1.7)), thick, thin))

    if style == "curly":  # thick tousled waves
        fringe(5, 0.34, 0.9, 0.2, 0.09)
        around(11, -20, 200, 0.02, 0.66, 0.22, 0.12)
        for i in range(12):
            a = i * 2.4
            d = 0.12 + 0.045 * i
            x, y = math.cos(a) * d, math.sin(a) * d + 0.05
            locks.append(((x * 0.6, y * 0.6, 0.72), (x * 1.1 + 0.12, y * 1.1, 1.06), (x * 1.5 + 0.2 * math.cos(a + 1.2), y * 1.35 + 0.2 * math.sin(a + 1.2), 0.74), 0.19, 0.09))
    elif style == "short":  # neat, swept to one side
        fringe(6, 0.42, 1.3, 0.17, 0.06)
        around(11, -15, 195, 0.08, 0.63, 0.17, 0.09, 0.08)
        for i in range(6):
            x = -0.42 + i * 0.16
            locks.append(((x - 0.12, 0.35, 0.74), (x, 0.0, 0.98), (x + 0.24, -0.45, 0.78), 0.17, 0.08))
    elif style == "spiky":
        fringe(6, 0.4, 0.5, 0.16, 0.02)
        around(11, -15, 195, 0.1, 0.72, 0.18, 0.02, 0.05)
        for i in range(15):
            a, d = i * 2.4, 0.09 + 0.032 * i
            x, y = math.cos(a) * d, math.sin(a) * d + 0.05
            locks.append(((x * 0.9, y * 0.9, 0.68), (x * 1.15, y * 1.15, 0.92), (x * 1.55, y * 1.45, 1.16 - 0.35 * d), 0.17, 0.015))
    elif style in ("long", "ponytail", "bob"):
        fringe(7, 0.36, 1.1, 0.17, 0.05)
        low = {"long": -1.0, "ponytail": 0.0, "bob": -0.5}[style]
        around(13, -14, 194, low, 0.64, 0.2, 0.12 if style == "long" else 0.1, 0.14)
        for s in (-1, 1):  # hangs beside the face, so the length shows from the front
            for k in range(2 if style != "ponytail" else 1):
                y = -0.46 + 0.24 * k
                locks.append(((s * 0.36, y * 0.6, 0.72), (s * 0.94, y, 0.62), (s * (0.70 + 0.03 * k), y, (low if style != "ponytail" else -0.35) + 0.06), 0.18, 0.08))
        if style != "ponytail":  # a second layer, turned under at the ends
            around(9, 5, 175, low - 0.06, 0.52, 0.22, 0.13, 0.12)
        else:
            for i in range(6):
                x = -0.14 + 0.056 * i
                locks.append(((x * 0.4, 0.45, 0.78), (0.35 + x * 2.2, 1.15, 1.35), (0.78 + x * 1.8, 0.75 + 0.03 * (i % 2), -0.7), 0.17, 0.05))
    elif style == "bun":
        fringe(6, 0.44, 0.0, 0.15, 0.05)
        around(11, -14, 194, 0.05, 0.62, 0.17, 0.08, 0.07)
        for s in (-1, 1):  # each bun is a coil
            for i in range(7):
                a, b = i * math.tau / 7, (i + 1.6) * math.tau / 7
                c = Vector((s * 0.46, 0.12, 0.95))
                locks.append((c + Vector((math.cos(a) * 0.17, math.sin(a) * 0.17, -0.1)), c + Vector((math.cos((a + b) / 2) * 0.26, math.sin((a + b) / 2) * 0.26, 0.12)), c + Vector((math.cos(b) * 0.05, math.sin(b) * 0.05, 0.2)), 0.13, 0.09))
    elif style == "buzz":
        return ((0, 0.03, 0.16), (0.645, 0.645, 0.5), 0.38, 0.45), []
    elif style == "afro":
        return ((0, 0.12, 0.36), (0.88, 0.84, 0.74), 0.4, 0.75), []
    return ((0, 0.04, 0.2), (0.67, 0.68, 0.56 if style in ("curly", "short", "spiky", "bun", "ponytail") else 0.6), 0.46, 0.45), locks


def sculpt_hair(name, style, material, centre, U, hat=None, light=0.35):
    """One sculpted, smooth hair piece like the ones in the Roblox shop: strands melted into a single surface."""
    if style == "bald":
        return None
    from story_hats import press  # it needs this module first
    (at, size, front, square), locks = hair_shape(style)
    verts, faces = [], []
    cap = bmesh.new()
    bmesh.ops.create_icosphere(cap, subdivisions=5, radius=1.0)
    for v in cap.verts:  # squarish, because the head is
        v.co = Vector([math.copysign(abs(c) ** square, c) * k + o for c, k, o in zip(v.co, size, at)])
        if v.co.y < -0.2 and v.co.z < front:  # the face stays free: this part sinks into the head
            v.co = Vector((max(-0.5, min(0.5, v.co.x)), max(v.co.y, -0.45), v.co.z))
    cap.verts.index_update()
    verts += [tuple(v.co) for v in cap.verts]
    faces += [tuple(v.index for v in f.verts) for f in cap.faces]
    cap.free()
    for a, b, c, thick, thin in locks:
        vs, fs = lock((a, b, c), (thick, thin))
        k = len(verts)
        verts += [tuple(v) for v in vs]
        faces += [tuple(i + k for i in f) for f in fs]
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(Vector(v) * U + centre) for v in verts], [], faces)
    o = link(bpy.data.objects.new(name, me))
    m = o.modifiers.new("melt", "REMESH")
    m.mode, m.voxel_size, m.use_smooth_shade = "VOXEL", 0.035 * U, True
    m = o.modifiers.new("soften", "SMOOTH")
    m.factor, m.iterations = 0.5, 2
    m = o.modifiers.new("lighten", "DECIMATE")
    m.ratio = light
    done = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    o.modifiers.clear()
    o.data = done
    bpy.data.meshes.remove(me)
    if hat:
        co = np.empty(len(done.vertices) * 3, np.float32)
        done.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3)
        co = press(hat, (co - np.array(centre)) / U) * U + np.array(centre)
        done.vertices.foreach_set("co", co.astype(np.float32).ravel())
        done.update()
    done.materials.clear()
    done.materials.append(material)
    for f in done.polygons:
        f.use_smooth = True
    return o


class Person:
    def __init__(self, K, name, skin, top, bottom, hair, hair_colour, size=1.0, sleeves="long", shoes=(0.95, 0.95, 0.95), extra=None, legs="long", zombie=False, eye=(0.36, 0.20, 0.10), live=False, cruel=False, head_size=1.0, looks=None):
        self.zombie = zombie
        look = {"skin": skin, "top": top, "bottom": bottom, "shoes": shoes, "hair": hair_colour, "hair_length": "bald", "sleeves": sleeves, "legs": legs, "dress": False}
        self.rig, _ = R.build_avatar(name, look, 0)
        self.name, U = name, A.STUD
        self.fresh = True
        self.parts = [o for o in bpy.data.objects if o.parent == self.rig]
        for o in self.parts:
            for m in o.data.materials:
                if m and m.name.startswith(name) and "Face" not in m.name and not m.get("kit"):
                    m["kit"] = True
                    K.finish(m, next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED").outputs[0])
        head = bpy.data.objects[name + "_Head"]
        self.features, self.halo, self.wings = None, None, []
        if live:  # an animated face instead of the painted one
            head.data.materials[0] = K.flat(skin, 0.5)
        else:
            self.mat = self._face(K, skin)
            head.data.materials[0] = self.mat
        centre = Vector((0, 0, (A.JOINTS["Head"][2] + 0.6) * U))
        hm, on_head = K.flat(hair_colour, 0.45), None
        if extra:
            from story_hats import wear
            if callable(extra):  # something made for one film
                worn = Parts()
                extra(K, worn, centre, U)
                extra = None
            else:
                worn = wear(K, extra, top, hair_colour)
                worn._paint(list(worn.bm.verts), worn.mats[0], Matrix.Translation(centre) @ Matrix.Scale(U, 4), None)
            on_head = worn.build(name + "_Extra")
            on_head.visible_shadow = extra not in ("cap", "officer", "hat", "strawhat", "helmet", "hardhat", "goggles")  # a brim must not darken the face
        piece = sculpt_hair(name + "_Hair", hair, hm, centre, U, extra)
        self.rest = {b: self.rig.data.bones[b].matrix_local.to_3x3() for b in C.R15_PARENTS}
        self.rig.scale = (size,) * 3
        self.size = size
        for o in (piece, on_head):
            if o:
                self.add(o, "Head")
        if live:
            self.features = Face(K, name, skin, eye, U, centre, lambda a, b, k: tuple(x + (y - x) * k for x, y in zip(a, b)), zombie, cruel=cruel, looks=looks)
            self.add(self.features.obj, "Head")
            for side in ("Left", "Right"):  # round joints, so that bent arms and legs stay in one piece
                for bone, up, r in (("LowerArm", "UpperArm", 0.485), ("LowerLeg", "UpperLeg", 0.485), ("UpperArm", "UpperArm", 0.47)):
                    j = Vector(A.JOINTS[side + bone]) * U
                    q = Parts()
                    q.cyl(j, r * U, 0.93 * U, bpy.data.objects[f"{name}_{side}{up}"].data.materials[0], (0, 90, 0), seg=28)
                    self.add(q.build(f"{name}_{side}{bone}Joint"), side + up)
            self.rig.pose.bones["Head"].scale = (head_size,) * 3
        self.mood = None
        self.face("smile")
        self.show(False)

    def add(self, obj, bone):
        """Attach something modelled in rest-pose, full-size coordinates to a body part."""
        scale = self.rig.scale.copy()
        self.rig.scale = (1, 1, 1)
        bpy.context.view_layer.update()
        R.attach(obj, self.rig, bone)
        self.rig.scale = scale
        self.parts.append(obj)
        self.fresh = True
        return obj

    def _face(self, K, skin):
        m = bpy.data.materials.new(self.name + "_Decal")
        m.use_nodes = True
        nt = m.node_tree
        b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
        co, sep, com = (nt.nodes.new(x) for x in ("ShaderNodeTexCoord", "ShaderNodeSeparateXYZ", "ShaderNodeCombineXYZ"))
        self.tex = nt.nodes.new("ShaderNodeTexImage")
        self.tex.extension = "CLIP"
        w = 1.2 * A.STUD
        nt.links.new(co.outputs["Object"], sep.inputs[0])
        for i, s in ((0, 0), (1, 2)):
            r = nt.nodes.new("ShaderNodeMapRange")
            r.clamp = False
            r.inputs[1].default_value, r.inputs[2].default_value = -w * 0.5, w * 0.5
            nt.links.new(sep.outputs[s], r.inputs[0])
            nt.links.new(r.outputs[0], com.inputs[i])
        nt.links.new(com.outputs[0], self.tex.inputs[0])
        front, mul, mix = nt.nodes.new("ShaderNodeMath"), nt.nodes.new("ShaderNodeMath"), nt.nodes.new("ShaderNodeMix")
        front.operation, mul.operation, mix.data_type = "LESS_THAN", "MULTIPLY", "RGBA"
        front.inputs[1].default_value = -w * 0.3
        nt.links.new(sep.outputs[1], front.inputs[0])
        nt.links.new(front.outputs[0], mul.inputs[0])
        nt.links.new(self.tex.outputs[1], mul.inputs[1])
        nt.links.new(mul.outputs[0], mix.inputs["Factor"])
        mix.inputs[6].default_value = (*lin(skin), 1)
        nt.links.new(self.tex.outputs[0], mix.inputs[7])
        nt.links.new(mix.outputs[2], b.inputs["Base Color"])
        b.inputs["Roughness"].default_value = 0.5
        K.finish(m, b.outputs[0])
        return m

    def face(self, mood, **now):
        """now: t, since, voice, look of story_face.Face.show; the painted face ignores them."""
        if self.features:
            self.features.show(mood, **now)
            return
        if self.zombie:
            mood = {"cry": "zombie_cry", "smile": "zombie_smile", "grin": "zombie_smile", "laugh": "zombie_smile"}.get(mood, "zombie")
        if mood != self.mood:
            self.tex.image = face_image(mood)
            self.mood = mood

    def show(self, on=True):
        if self.rig.hide_render != (not on) or self.fresh:  # writes make Blender rebuild the object
            self.fresh = False
            self.rig.hide_render = not on
            for o in self.parts:
                o.hide_render = not on

    def at(self, x, y, z=0.0, heading=0.0):
        """heading in degrees: 0 faces -Y, 90 faces +X, 180 faces +Y, -90 faces -X."""
        self.rig.location = (x, y, z)
        self.rig.rotation_euler = (0, 0, math.radians(heading))
        self.show()
        return self

    def chest(self, p):
        """Rest-pose coordinates (metres, size 1) to world, as the upper body moves in pose p."""
        turn = lambda b: Euler([math.radians(x) for x in p.get(b, (0, 0, 0))]).to_matrix().to_4x4()
        a, b = (Vector(A.JOINTS[k]) * A.STUD for k in ("LowerTorso", "UpperTorso"))
        world = Matrix.Translation(self.rig.location) @ self.rig.rotation_euler.to_matrix().to_4x4() @ Matrix.Scale(self.size, 4)
        return world @ Matrix.Translation(a + Vector(p.get("root", (0, 0, 0))) * A.STUD) @ turn("LowerTorso") @ Matrix.Translation(b - a) @ turn("UpperTorso") @ Matrix.Translation(-b)

    @staticmethod
    def reach(side, to):
        """({bone: turn} that brings a hand to a point in rest-pose coordinates, the point it really gets to)."""
        shoulder = Vector(A.JOINTS[side + "UpperArm"]) * A.STUD
        up, low = 1.0 * A.STUD, 0.88 * A.STUD  # shoulder to elbow, elbow to the palm
        way = Vector(to) - shoulder
        far = max(0.45 * A.STUD, min(way.length, (up + low) * 0.995))
        way = way.normalized() * far
        bend = math.pi - math.acos(max(-1.0, min(1.0, (up * up + low * low - far * far) / (2 * up * low))))
        rest = Vector((0, 0, -up)) + Euler((-bend, 0, 0)).to_matrix() @ Vector((0, 0, -low))
        turn = rest.rotation_difference(way).to_euler("XYZ")
        return {side + "UpperArm": tuple(math.degrees(x) for x in turn), side + "LowerArm": (-math.degrees(bend), 0, 0)}, shoulder + way

    def pose(self, p, **over):
        """p: {bone: (rx, ry, rz)} in the avatar's axes (clip_logic); keyword bones replace entries."""
        p = {**p, **over}
        for b in C.R15_PARENTS:
            turn = Euler([math.radians(x) for x in p.get(b, (0, 0, 0))]).to_matrix()
            self.rig.pose.bones[b].rotation_euler = (self.rest[b].inverted() @ turn @ self.rest[b]).to_euler("XYZ")
        self.rig.pose.bones["LowerTorso"].location = self.rest["LowerTorso"].inverted() @ (Vector(p.get("root", (0, 0, 0))) * A.STUD)
        return self


class Dog:
    """Blocky puppy, about knee high, facing -Y."""

    def __init__(self, K, fur, patch, collar):
        f, d, c, ink = K.flat(fur, 0.7), K.flat(patch, 0.7), K.flat(collar, 0.4), K.flat((0.04, 0.03, 0.03), 0.2)
        self.root = link(bpy.data.objects.new("DogRoot", None))
        self.items = {}

        def part(name, p, at):
            o = p.build("Dog_" + name)
            o.parent = self.root
            o.location = at
            self.items[name] = o
        part("body", Parts().box((0, 0, 0), (0.30, 0.62, 0.28), f, bevel=0.04).box((0, 0.12, 0.03), (0.31, 0.24, 0.24), d, bevel=0.02).box((0, -0.27, 0.05), (0.32, 0.07, 0.30), c, bevel=0.02), (0, 0, 0.38))
        h = Parts().box((0, -0.08, 0.1), (0.32, 0.30, 0.30), f, bevel=0.05).box((0, -0.28, 0.04), (0.17, 0.16, 0.14), K.flat((1, 0.97, 0.92), 0.7), bevel=0.03).box((0, -0.365, 0.09), (0.09, 0.04, 0.06), ink, bevel=0.01)
        for s in (-1, 1):
            h.box((s * 0.18, -0.04, 0.12), (0.06, 0.15, 0.24), d, bevel=0.02).ball((s * 0.085, -0.235, 0.15), 0.035, ink, sub=2).ball((s * 0.075, -0.265, 0.165), 0.011, K.flat((1, 1, 1)), sub=1)
        part("head", h, (0, -0.3, 0.55))
        for n, x, y in (("fl", 0.1, -0.22), ("fr", -0.1, -0.22), ("bl", 0.1, 0.22), ("br", -0.1, 0.22)):
            part(n, Parts().box((0, 0, -0.13), (0.1, 0.1, 0.28), f, bevel=0.02).box((0, -0.01, -0.25), (0.11, 0.13, 0.06), K.flat((1, 0.97, 0.92), 0.7), bevel=0.02), (x, y, 0.28))
        part("tail", Parts().box((0, 0.1, 0.06), (0.07, 0.26, 0.07), d, (35, 0, 0), bevel=0.02), (0, 0.3, 0.45))
        self.show(False)

    def show(self, on=True):
        for o in self.items.values():
            if o.hide_render != (not on):
                o.hide_render = not on

    def at(self, x, y, z=0.0, heading=0.0):
        self.root.location, self.root.rotation_euler = (x, y, z), (0, 0, math.radians(heading))
        self.show()
        return self

    def run(self, u, amount=45):
        s = math.sin(2 * math.pi * u) * math.radians(amount)
        for n, k in (("fl", 1), ("fr", 0.8), ("bl", -1), ("br", -0.8)):
            self.items[n].rotation_euler = (s * k, 0, 0)
        self.items["tail"].rotation_euler = (0, 0, math.radians(28) * math.sin(5 * math.pi * u))
        self.items["head"].rotation_euler = (0.06 * math.sin(4 * math.pi * u), 0, 0)
        self.root.location.z += abs(math.sin(2 * math.pi * u)) * 0.07 * amount / 45
        return self

    def gallop(self, u):
        """Flat out: front legs together, back legs together, the body rocking and leaving the ground."""
        turn = 2 * math.pi * u
        front, back = math.sin(turn), math.sin(turn + 2.4)
        for n, k in (("fl", front), ("fr", math.sin(turn - 0.35)), ("bl", back), ("br", math.sin(turn + 2.05))):
            self.items[n].rotation_euler = (math.radians(62) * k, 0, 0)
        self.root.rotation_euler.x = math.radians(9) * math.cos(turn + 0.4)
        self.root.location.z += 0.03 + 0.10 * max(0.0, math.sin(turn + 1.1))
        self.items["head"].rotation_euler = (math.radians(-8) - math.radians(8) * math.cos(turn + 0.4), 0, 0)
        self.items["tail"].rotation_euler = (math.radians(25), 0, math.radians(18) * math.sin(turn * 0.5))
        return self


__all__ = [n for n in dir() if not n.startswith("__")]
random.seed(7)
