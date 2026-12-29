"""Set-dressing kit for BlockTales backgrounds (runs inside Blender).

Builds rooms, buildings, furniture and street props from simple shared meshes with
procedural materials (wood grain, brick, tiles, fabric, glass), so a location can be
generated from a name such as "classroom" or "cafe" with no downloaded assets.

Everything is placed in metres; characters face -Y; +Z is up. Each location function
returns a Location with a focus point, character spots and a default camera.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

import bpy  # type: ignore
import bmesh  # type: ignore
from mathutils import Euler, Vector  # type: ignore


# ---------------------------------------------------------------- materials
class Materials:
    def __init__(self):
        self.cache = {}

    def _new(self, name):
        mat = bpy.data.materials.new(name)
        mat.use_nodes = True
        nt = mat.node_tree
        bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
        return mat, nt, bsdf

    def get(self, key):
        if key in self.cache:
            return self.cache[key]
        kind, _, arg = key.partition(":")
        maker = getattr(self, "_" + kind)
        mat = maker(arg) if arg else maker()
        self.cache[key] = mat
        return mat

    @staticmethod
    def rgb(hex_or_tuple):
        if isinstance(hex_or_tuple, tuple):
            return hex_or_tuple
        h = hex_or_tuple.lstrip("#")
        srgb = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
        return tuple(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in srgb)

    def _plain(self, hexcol, rough=0.6, metal=0.0):
        mat, nt, bsdf = self._new("plain_" + hexcol)
        bsdf.inputs["Base Color"].default_value = (*self.rgb(hexcol), 1)
        bsdf.inputs["Roughness"].default_value = rough
        bsdf.inputs["Metallic"].default_value = metal
        return mat

    def _paint(self, hexcol):
        return self._plain(hexcol, 0.55)

    def _plastic(self, hexcol):
        return self._plain(hexcol, 0.35)

    def _metal(self, hexcol="#9a9ea3"):
        return self._plain(hexcol, 0.3, 1.0)

    def _fabric(self, hexcol):
        mat, nt, bsdf = self._new("fabric_" + hexcol)
        bsdf.inputs["Base Color"].default_value = (*self.rgb(hexcol), 1)
        bsdf.inputs["Roughness"].default_value = 0.95
        if "Sheen Weight" in bsdf.inputs:
            bsdf.inputs["Sheen Weight"].default_value = 0.4
        self._bump(nt, bsdf, "noise", 600, 0.15)
        return mat

    def _wood(self, hexcol="#8a5a32"):
        mat, nt, bsdf = self._new("wood_" + hexcol)
        base = self.rgb(hexcol)
        coord = nt.nodes.new("ShaderNodeNewGeometry")
        mapping = nt.nodes.new("ShaderNodeMapping")
        mapping.inputs["Scale"].default_value = (1.0, 8.0, 1.0)
        wave = nt.nodes.new("ShaderNodeTexWave")
        wave.wave_type = "RINGS"
        wave.inputs["Scale"].default_value = 3.0
        wave.inputs["Distortion"].default_value = 8.0
        wave.inputs["Detail"].default_value = 3.0
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.inputs[6].default_value = (*base, 1)
        mix.inputs[7].default_value = (base[0] * 0.55, base[1] * 0.5, base[2] * 0.45, 1)
        nt.links.new(coord.outputs["Position"], mapping.inputs["Vector"])
        nt.links.new(mapping.outputs["Vector"], wave.inputs["Vector"])
        nt.links.new(wave.outputs["Fac"], mix.inputs["Factor"])
        nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
        bsdf.inputs["Roughness"].default_value = 0.45
        return mat

    def _floorboards(self, hexcol="#a0703f"):
        mat, nt, bsdf = self._new("boards_" + hexcol)
        base = self.rgb(hexcol)
        brick = nt.nodes.new("ShaderNodeTexBrick")
        brick.inputs["Scale"].default_value = 1.0
        brick.inputs["Brick Width"].default_value = 1.2
        brick.inputs["Row Height"].default_value = 0.15
        brick.inputs["Mortar Size"].default_value = 0.004
        brick.inputs["Color1"].default_value = (*base, 1)
        brick.inputs["Color2"].default_value = (base[0] * 0.8, base[1] * 0.75, base[2] * 0.7, 1)
        brick.inputs["Mortar"].default_value = (base[0] * 0.35, base[1] * 0.3, base[2] * 0.25, 1)
        nt.links.new(self._planar(nt), brick.inputs["Vector"])
        nt.links.new(brick.outputs["Color"], bsdf.inputs["Base Color"])
        bsdf.inputs["Roughness"].default_value = 0.35
        return mat

    def _tiles(self, hexcol="#d8d4cc"):
        mat, nt, bsdf = self._new("tiles_" + hexcol)
        base = self.rgb(hexcol)
        brick = nt.nodes.new("ShaderNodeTexBrick")
        brick.offset = 0.0
        brick.inputs["Scale"].default_value = 1.0
        brick.inputs["Brick Width"].default_value = 0.4
        brick.inputs["Row Height"].default_value = 0.4
        brick.inputs["Mortar Size"].default_value = 0.004
        brick.inputs["Color1"].default_value = (*base, 1)
        brick.inputs["Color2"].default_value = (base[0] * 0.93, base[1] * 0.93, base[2] * 0.93, 1)
        brick.inputs["Mortar"].default_value = (base[0] * 0.5, base[1] * 0.5, base[2] * 0.5, 1)
        nt.links.new(self._planar(nt), brick.inputs["Vector"])
        nt.links.new(brick.outputs["Color"], bsdf.inputs["Base Color"])
        bsdf.inputs["Roughness"].default_value = 0.2
        return mat

    def _brick(self, hexcol="#8c4a32"):
        mat, nt, bsdf = self._new("brick_" + hexcol)
        base = self.rgb(hexcol)
        brick = nt.nodes.new("ShaderNodeTexBrick")
        brick.inputs["Scale"].default_value = 1.0
        brick.inputs["Brick Width"].default_value = 0.25
        brick.inputs["Row Height"].default_value = 0.075
        brick.inputs["Mortar Size"].default_value = 0.008
        brick.inputs["Color1"].default_value = (*base, 1)
        brick.inputs["Color2"].default_value = (base[0] * 0.75, base[1] * 0.8, base[2] * 0.8, 1)
        brick.inputs["Mortar"].default_value = (0.35, 0.33, 0.3, 1)
        nt.links.new(self._planar(nt), brick.inputs["Vector"])
        nt.links.new(brick.outputs["Color"], bsdf.inputs["Base Color"])
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.3
        nt.links.new(brick.outputs["Fac"], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
        bsdf.inputs["Roughness"].default_value = 0.85
        return mat

    def _plaster(self, hexcol="#e8e2d6"):
        mat, nt, bsdf = self._new("plaster_" + hexcol)
        bsdf.inputs["Base Color"].default_value = (*self.rgb(hexcol), 1)
        bsdf.inputs["Roughness"].default_value = 0.9
        self._bump(nt, bsdf, "noise", 40, 0.05)
        return mat

    def _concrete(self, hexcol="#8f8c86"):
        mat, nt, bsdf = self._new("concrete_" + hexcol)
        base = self.rgb(hexcol)
        noise = nt.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 8.0
        geo = nt.nodes.new("ShaderNodeNewGeometry")
        nt.links.new(geo.outputs["Position"], noise.inputs["Vector"])
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.inputs[6].default_value = (*base, 1)
        mix.inputs[7].default_value = (base[0] * 0.8, base[1] * 0.8, base[2] * 0.8, 1)
        nt.links.new(noise.outputs["Fac"], mix.inputs["Factor"])
        nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
        bsdf.inputs["Roughness"].default_value = 0.9
        return mat

    def _vinyl(self, hexcol="#2c2f33"):
        """Speckled transit flooring: a dark base with fine light flecks."""
        mat, nt, bsdf = self._new("vinyl_" + hexcol)
        base = self.rgb(hexcol)
        vor = nt.nodes.new("ShaderNodeTexVoronoi")
        vor.inputs["Scale"].default_value = 140.0
        geo = nt.nodes.new("ShaderNodeNewGeometry")
        nt.links.new(geo.outputs["Position"], vor.inputs["Vector"])
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[1].position = 0.06, 0.1
        ramp.color_ramp.elements[0].color = (0.32, 0.35, 0.38, 1)
        ramp.color_ramp.elements[1].color = (*base, 1)
        nt.links.new(vor.outputs["Distance"], ramp.inputs["Fac"])
        nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
        bsdf.inputs["Roughness"].default_value = 0.6
        return mat

    def _asphalt(self):
        mat = self._concrete("#2b2b2d")
        mat.name = "asphalt"
        return mat

    def _grass(self):
        mat, nt, bsdf = self._new("grass")
        noise = nt.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 30.0
        geo = nt.nodes.new("ShaderNodeNewGeometry")
        nt.links.new(geo.outputs["Position"], noise.inputs["Vector"])
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.inputs[6].default_value = (0.05, 0.16, 0.03, 1)
        mix.inputs[7].default_value = (0.12, 0.25, 0.05, 1)
        nt.links.new(noise.outputs["Fac"], mix.inputs["Factor"])
        nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
        bsdf.inputs["Roughness"].default_value = 0.95
        return mat

    def _glass(self):
        mat, nt, bsdf = self._new("glass")
        bsdf.inputs["Base Color"].default_value = (0.8, 0.9, 0.95, 1)
        bsdf.inputs["Roughness"].default_value = 0.02
        bsdf.inputs["Transmission Weight"].default_value = 1.0
        bsdf.inputs["IOR"].default_value = 1.45
        return mat

    def _glow(self, hexcol="#fff2d0"):
        mat, nt, bsdf = self._new("glow_" + hexcol)
        bsdf.inputs["Base Color"].default_value = (*self.rgb(hexcol), 1)
        bsdf.inputs["Emission Color"].default_value = (*self.rgb(hexcol), 1)
        bsdf.inputs["Emission Strength"].default_value = 6.0
        return mat

    def _screen(self, hexcol="#3a6ea8"):
        mat, nt, bsdf = self._new("screen_" + hexcol)
        bsdf.inputs["Base Color"].default_value = (0.02, 0.02, 0.02, 1)
        bsdf.inputs["Emission Color"].default_value = (*self.rgb(hexcol), 1)
        bsdf.inputs["Emission Strength"].default_value = 1.5
        bsdf.inputs["Roughness"].default_value = 0.1
        return mat

    def _leaves(self):
        mat, nt, bsdf = self._new("leaves")
        noise = nt.nodes.new("ShaderNodeTexVoronoi")
        noise.inputs["Scale"].default_value = 25.0
        geo = nt.nodes.new("ShaderNodeNewGeometry")
        nt.links.new(geo.outputs["Position"], noise.inputs["Vector"])
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.inputs[6].default_value = (0.03, 0.14, 0.02, 1)
        mix.inputs[7].default_value = (0.10, 0.30, 0.05, 1)
        nt.links.new(noise.outputs["Distance"], mix.inputs["Factor"])
        nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
        self._bump(nt, bsdf, "voronoi", 25, 0.6)
        return mat

    def _chalkboard(self):
        mat, nt, bsdf = self._new("chalkboard")
        bsdf.inputs["Base Color"].default_value = (0.03, 0.07, 0.05, 1)
        bsdf.inputs["Roughness"].default_value = 0.9
        self._bump(nt, bsdf, "noise", 200, 0.05)
        return mat

    def _planar(self, nt):
        """World-space texture coordinates that work on floors and walls alike.

        Upward-facing faces use (x, y); walls use (x + y, z), so bricks and tiles run
        horizontally on any wall instead of smearing into stripes.
        """
        geo = nt.nodes.new("ShaderNodeNewGeometry")
        pos = nt.nodes.new("ShaderNodeSeparateXYZ")
        nrm = nt.nodes.new("ShaderNodeSeparateXYZ")
        nt.links.new(geo.outputs["Position"], pos.inputs[0])
        nt.links.new(geo.outputs["Normal"], nrm.inputs[0])
        absz = nt.nodes.new("ShaderNodeMath")
        absz.operation = "ABSOLUTE"
        nt.links.new(nrm.outputs["Z"], absz.inputs[0])
        flat = nt.nodes.new("ShaderNodeMath")
        flat.operation = "GREATER_THAN"
        flat.inputs[1].default_value = 0.5
        nt.links.new(absz.outputs[0], flat.inputs[0])
        floor = nt.nodes.new("ShaderNodeCombineXYZ")
        nt.links.new(pos.outputs["X"], floor.inputs["X"])
        nt.links.new(pos.outputs["Y"], floor.inputs["Y"])
        along = nt.nodes.new("ShaderNodeMath")
        along.operation = "ADD"
        nt.links.new(pos.outputs["X"], along.inputs[0])
        nt.links.new(pos.outputs["Y"], along.inputs[1])
        wall = nt.nodes.new("ShaderNodeCombineXYZ")
        nt.links.new(along.outputs[0], wall.inputs["X"])
        nt.links.new(pos.outputs["Z"], wall.inputs["Y"])
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "VECTOR"
        nt.links.new(flat.outputs[0], mix.inputs["Factor"])
        nt.links.new(wall.outputs[0], mix.inputs[4])
        nt.links.new(floor.outputs[0], mix.inputs[5])
        return mix.outputs[1]

    def _bump(self, nt, bsdf, kind, scale, strength):
        tex = nt.nodes.new("ShaderNodeTexNoise" if kind == "noise" else "ShaderNodeTexVoronoi")
        tex.inputs["Scale"].default_value = scale
        geo = nt.nodes.new("ShaderNodeNewGeometry")  # world-space metres, independent of object scale
        nt.links.new(geo.outputs["Position"], tex.inputs["Vector"])
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = strength
        out = tex.outputs["Fac"] if kind == "noise" else tex.outputs["Distance"]
        nt.links.new(out, bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])


# ---------------------------------------------------------------- geometry kit
def _unit_cube(bevel):
    me = bpy.data.meshes.new("kit_cube_bevel" if bevel else "kit_cube")
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    if bevel:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=0.04, segments=2, affect="EDGES", profile=0.5)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = bevel
    return me


def _unit_cylinder():
    me = bpy.data.meshes.new("kit_cyl")
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=24, radius1=0.5, radius2=0.5, depth=1.0)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = len(p.vertices) == 4
    return me


def _unit_sphere():
    me = bpy.data.meshes.new("kit_sphere")
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=3, radius=0.5)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    return me


class Kit:
    """Places shared unit meshes with per-object materials; groups use parent empties."""

    def __init__(self, rng=None):
        self.m = Materials()
        self.rng = rng or random.Random(7)
        self.meshes = {"cube": _unit_cube(False), "rcube": _unit_cube(True),
                       "cyl": _unit_cylinder(), "sphere": _unit_sphere()}
        for me in self.meshes.values():
            me.materials.append(None)  # one slot; each object links its own material
        self.coll = bpy.context.scene.collection
        self.count = 0

    def _obj(self, shape, name, loc, size, mat, parent=None, rot=(0, 0, 0)):
        obj = bpy.data.objects.new(name, self.meshes[shape])
        self.coll.objects.link(obj)
        obj.location = loc
        obj.scale = size
        obj.rotation_euler = Euler([math.radians(r) for r in rot])
        obj.material_slots[0].link = "OBJECT"
        obj.material_slots[0].material = self.m.get(mat) if isinstance(mat, str) else mat
        if parent is not None:
            obj.parent = parent
        self.count += 1
        return obj

    def box(self, name, loc, size, mat, parent=None, rot=(0, 0, 0), round_edges=False):
        return self._obj("rcube" if round_edges else "cube", name, loc, size, mat, parent, rot)

    def cyl(self, name, loc, radius, depth, mat, parent=None, rot=(0, 0, 0)):
        return self._obj("cyl", name, loc, (radius * 2, radius * 2, depth), mat, parent, rot)

    def ball(self, name, loc, size, mat, parent=None):
        if not isinstance(size, (tuple, list)):
            size = (size, size, size)
        return self._obj("sphere", name, loc, size, mat, parent)

    def group(self, name, loc, rot_z=0.0, parent=None):
        empty = bpy.data.objects.new(name, None)
        self.coll.objects.link(empty)
        empty.location = loc
        empty.rotation_euler = (0, 0, math.radians(rot_z))
        if parent is not None:
            empty.parent = parent
        return empty

    def light(self, name, kind, loc, energy, color=(1, 0.95, 0.85), size=1.0, rot=(0, 0, 0)):
        data = bpy.data.lights.new(name, kind)
        data.energy = energy
        data.color = color
        if kind == "AREA":
            data.size = size
        elif kind in ("POINT", "SPOT"):
            data.shadow_soft_size = size
        obj = bpy.data.objects.new(name, data)
        self.coll.objects.link(obj)
        obj.location = loc
        obj.rotation_euler = Euler([math.radians(r) for r in rot])
        return obj


# ---------------------------------------------------------------- furniture
def chair(k, loc, rot=0, wood="#7a4b2a", seat=None):
    g = k.group("Chair", loc, rot)
    for x in (-0.19, 0.19):
        for y in (-0.19, 0.19):
            k.box("ChairLeg", (x, y, 0.22), (0.035, 0.035, 0.44), "wood:" + wood, g)
    k.box("ChairSeat", (0, 0, 0.46), (0.44, 0.44, 0.04), ("fabric:" + seat) if seat else "wood:" + wood, g, round_edges=True)
    k.box("ChairBack", (0, 0.2, 0.72), (0.44, 0.035, 0.42), "wood:" + wood, g, round_edges=True)
    return g


def table(k, loc, w=1.4, d=0.8, h=0.75, rot=0, wood="#8a5a32", round_top=False):
    g = k.group("Table", loc, rot)
    if round_top:
        k.cyl("TableTop", (0, 0, h), w / 2, 0.04, "wood:" + wood, g)
        k.cyl("TableStem", (0, 0, h / 2), 0.04, h, "metal:#2a2a2a", g)
        k.cyl("TableFoot", (0, 0, 0.015), 0.22, 0.03, "metal:#2a2a2a", g)
        return g
    k.box("TableTop", (0, 0, h), (w, d, 0.045), "wood:" + wood, g, round_edges=True)
    for x in (-w / 2 + 0.06, w / 2 - 0.06):
        for y in (-d / 2 + 0.06, d / 2 - 0.06):
            k.box("TableLeg", (x, y, h / 2), (0.05, 0.05, h), "wood:" + wood, g)
    return g


def desk_with_computer(k, loc, rot=0, screen="#4a7cc0"):
    g = k.group("Desk", loc, rot)
    k.box("DeskTop", (0, 0, 0.74), (1.4, 0.7, 0.04), "plastic:#d9d6cf", g)
    for x in (-0.66, 0.66):
        k.box("DeskSide", (x, 0, 0.37), (0.04, 0.66, 0.74), "metal:#5b5e63", g)
    k.box("MonitorStand", (0, 0.18, 0.82), (0.05, 0.05, 0.14), "metal:#222222", g)
    k.box("Monitor", (0, 0.18, 1.0), (0.6, 0.03, 0.36), "plastic:#151515", g)
    k.box("Screen", (0, 0.162, 1.0), (0.56, 0.005, 0.32), "screen:" + screen, g)
    k.box("Keyboard", (0, -0.1, 0.77), (0.42, 0.14, 0.02), "plastic:#2b2b2b", g)
    k.box("Mouse", (0.3, -0.1, 0.77), (0.06, 0.1, 0.03), "plastic:#2b2b2b", g, round_edges=True)
    return g


def office_chair(k, loc, rot=0, color="#2d3440"):
    g = k.group("OfficeChair", loc, rot)
    k.cyl("Base", (0, 0, 0.05), 0.3, 0.04, "metal:#222222", g)
    k.cyl("Stem", (0, 0, 0.25), 0.03, 0.4, "metal:#444444", g)
    k.box("Seat", (0, 0, 0.48), (0.5, 0.48, 0.08), "fabric:" + color, g, round_edges=True)
    k.box("Back", (0, 0.24, 0.8), (0.46, 0.06, 0.55), "fabric:" + color, g, round_edges=True)
    return g


def bed(k, loc, rot=0, sheet="#c9d3e0", blanket="#5a6f99", wood="#6b4226"):
    g = k.group("Bed", loc, rot)
    k.box("BedFrame", (0, 0, 0.18), (1.5, 2.05, 0.3), "wood:" + wood, g, round_edges=True)
    k.box("Headboard", (0, 1.02, 0.6), (1.55, 0.06, 1.0), "wood:" + wood, g, round_edges=True)
    k.box("Mattress", (0, 0, 0.42), (1.42, 1.98, 0.2), "fabric:" + sheet, g, round_edges=True)
    k.box("Blanket", (0, -0.3, 0.54), (1.46, 1.35, 0.06), "fabric:" + blanket, g, round_edges=True)
    for x in (-0.36, 0.36):
        k.box("Pillow", (x, 0.75, 0.58), (0.6, 0.36, 0.14), "fabric:#f2f0ea", g, round_edges=True)
    return g


def nightstand(k, loc, rot=0, wood="#6b4226"):
    g = k.group("Nightstand", loc, rot)
    k.box("Body", (0, 0, 0.28), (0.45, 0.4, 0.56), "wood:" + wood, g, round_edges=True)
    k.box("Drawer", (0, -0.205, 0.38), (0.38, 0.01, 0.16), "wood:#8a5a32", g)
    k.cyl("LampBase", (0, 0.05, 0.6), 0.06, 0.06, "plastic:#e8e2d6", g)
    k.cyl("LampStem", (0, 0.05, 0.75), 0.012, 0.26, "metal:#c9a45c", g)
    k.cyl("LampShade", (0, 0.05, 0.92), 0.13, 0.16, "glow:#fff0c8", g)
    return g


def wardrobe(k, loc, rot=0, wood="#7b5434"):
    g = k.group("Wardrobe", loc, rot)
    k.box("Body", (0, 0, 1.0), (1.2, 0.6, 2.0), "wood:" + wood, g, round_edges=True)
    k.box("Split", (0, -0.302, 1.0), (0.01, 0.01, 1.9), "plain:#2a1c10", g)
    for x in (-0.06, 0.06):
        k.box("Handle", (x, -0.32, 1.05), (0.02, 0.02, 0.22), "metal:#c9a45c", g)
    return g


def bookshelf(k, loc, rot=0, w=1.0, h=1.9, wood="#7b5434"):
    g = k.group("Bookshelf", loc, rot)
    k.box("Back", (0, 0.15, h / 2), (w, 0.02, h), "wood:" + wood, g)
    for x in (-w / 2, w / 2):
        k.box("Side", (x, 0, h / 2), (0.03, 0.32, h), "wood:" + wood, g)
    shelves = 5
    colors = ["#8c2f2f", "#2f4f8c", "#d0b14a", "#3c7a3c", "#e8e2d6", "#5a3a6e", "#c96a2c", "#222222"]
    for i in range(shelves + 1):
        z = 0.03 + i * (h - 0.06) / shelves
        k.box("Shelf", (0, 0, z), (w, 0.32, 0.025), "wood:" + wood, g)
        if i == shelves:
            break
        x = -w / 2 + 0.05
        while x < w / 2 - 0.08:
            bw = k.rng.uniform(0.025, 0.05)
            bh = k.rng.uniform(0.2, 0.3)
            if k.rng.random() < 0.85:
                k.box("Book", (x + bw / 2, 0.0, z + bh / 2 + 0.013), (bw, 0.22, bh), "paint:" + k.rng.choice(colors), g)
            x += bw + 0.004
    return g


def sofa(k, loc, rot=0, color="#5d6b7a", w=2.1):
    g = k.group("Sofa", loc, rot)
    k.box("Base", (0, 0, 0.22), (w, 0.9, 0.3), "fabric:" + color, g, round_edges=True)
    k.box("Back", (0, 0.38, 0.62), (w, 0.2, 0.6), "fabric:" + color, g, round_edges=True)
    for x in (-w / 2 + 0.1, w / 2 - 0.1):
        k.box("Arm", (x, 0, 0.48), (0.2, 0.9, 0.36), "fabric:" + color, g, round_edges=True)
    n = 3 if w > 1.6 else 1
    cw = (w - 0.4) / n
    for i in range(n):
        x = -w / 2 + 0.2 + cw * (i + 0.5)
        k.box("Cushion", (x, -0.05, 0.43), (cw - 0.02, 0.7, 0.14), "fabric:" + color, g, round_edges=True)
    k.box("Pillow", (-w / 2 + 0.45, 0.22, 0.65), (0.4, 0.14, 0.38), "fabric:#d9a441", g, round_edges=True)
    return g


def tv_unit(k, loc, rot=0):
    g = k.group("TVUnit", loc, rot)
    k.box("Cabinet", (0, 0, 0.25), (1.8, 0.45, 0.5), "wood:#3d2b1f", g, round_edges=True)
    k.box("TV", (0, 0.05, 1.0), (1.3, 0.05, 0.75), "plastic:#111111", g)
    k.box("TVScreen", (0, 0.024, 1.0), (1.24, 0.005, 0.69), "screen:#28456e", g)
    k.box("TVStand", (0, 0.05, 0.56), (0.3, 0.2, 0.04), "metal:#222222", g)
    return g


def rug(k, loc, w, d, color="#9c4a3a", rot=0):
    return k.box("Rug", (loc[0], loc[1], 0.006), (w, d, 0.012), "fabric:" + color, rot=(0, 0, rot))


def plant(k, loc, h=1.0):
    g = k.group("Plant", loc)
    k.cyl("Pot", (0, 0, 0.18), 0.18, 0.36, "plain:#b5651d", g)
    k.cyl("Soil", (0, 0, 0.355), 0.16, 0.01, "plain:#3b2a1a", g)
    for i in range(7):
        a = i / 7 * 6.283
        k.ball("Leaf", (0.12 * math.cos(a), 0.12 * math.sin(a), 0.4 + h * k.rng.uniform(0.35, 0.65)),
               (0.25, 0.25, 0.4 * h), "leaves", g)
    return g


def floor_lamp(k, loc):
    g = k.group("FloorLamp", loc)
    k.cyl("Base", (0, 0, 0.02), 0.16, 0.04, "metal:#222222", g)
    k.cyl("Pole", (0, 0, 0.8), 0.015, 1.6, "metal:#222222", g)
    k.cyl("Shade", (0, 0, 1.6), 0.2, 0.25, "glow:#fff0c8", g)
    return g


def frame(k, loc, w, h, rot=0, color=None):
    g = k.group("Picture", loc, rot)
    k.box("Frame", (0, 0, 0), (w, 0.03, h), "plain:#2a2a2a", g)
    k.box("Art", (0, -0.016, 0), (w - 0.06, 0.005, h - 0.06),
          "paint:" + (color or k.rng.choice(["#c96a2c", "#2f6f8c", "#d0b14a", "#7a3c6e", "#3c7a5a"])), g)
    return g


def counter(k, loc, w, rot=0, top="#e6e1d8", body="#3d4a5c", h=0.92):
    g = k.group("Counter", loc, rot)
    k.box("Cabinets", (0, 0, (h - 0.04) / 2), (w, 0.6, h - 0.04), "paint:" + body, g)
    k.box("Worktop", (0, -0.01, h - 0.02), (w + 0.02, 0.64, 0.04), "plain:" + top, g)
    n = max(1, int(w / 0.6))
    for i in range(n):
        x = -w / 2 + w / n * (i + 0.5)
        k.box("Door", (x, -0.302, (h - 0.04) / 2), (w / n - 0.02, 0.005, h - 0.12), "paint:" + body, g)
        k.box("Handle", (x, -0.31, h - 0.2), (0.12, 0.015, 0.015), "metal:#c0c0c0", g)
    return g


def upper_cabinets(k, loc, w, rot=0, body="#e8e2d6"):
    g = k.group("UpperCabinets", loc, rot)
    k.box("Body", (0, 0, 0.35), (w, 0.35, 0.7), "paint:" + body, g, round_edges=True)
    return g


def fridge(k, loc, rot=0):
    g = k.group("Fridge", loc, rot)
    k.box("Body", (0, 0, 0.9), (0.7, 0.68, 1.8), "plastic:#e9ecef", g, round_edges=True)
    k.box("Split", (0, -0.342, 1.2), (0.68, 0.006, 0.01), "plain:#888888", g)
    k.box("Handle", (0.28, -0.36, 1.45), (0.03, 0.03, 0.4), "metal:#a0a0a0", g)
    k.box("Handle2", (0.28, -0.36, 0.85), (0.03, 0.03, 0.3), "metal:#a0a0a0", g)
    return g


def stove(k, loc, rot=0):
    g = k.group("Stove", loc, rot)
    k.box("Body", (0, 0, 0.45), (0.6, 0.6, 0.9), "metal:#c8c8c8", g)
    k.box("Oven", (0, -0.302, 0.4), (0.5, 0.01, 0.4), "plain:#111111", g)
    for x in (-0.14, 0.14):
        for y in (-0.12, 0.12):
            k.cyl("Burner", (x, y, 0.905), 0.08, 0.01, "plain:#111111", g)
    return g


def sink(k, loc, rot=0):
    g = k.group("Sink", loc, rot)
    k.box("Basin", (0, -0.02, 0.9), (0.6, 0.42, 0.03), "metal:#b8bcc0", g)
    k.cyl("Tap", (0, 0.18, 1.02), 0.015, 0.22, "metal:#d0d0d0", g)
    k.box("Spout", (0, 0.11, 1.12), (0.03, 0.16, 0.03), "metal:#d0d0d0", g)
    return g


def blackboard(k, loc, w=3.6, rot=0):
    g = k.group("Blackboard", loc, rot)
    k.box("Frame", (0, 0, 0), (w + 0.1, 0.04, 1.3), "wood:#6b4226", g)
    k.box("Board", (0, -0.022, 0), (w, 0.005, 1.2), "chalkboard", g)
    k.box("Ledge", (0, -0.06, -0.62), (w, 0.08, 0.025), "wood:#6b4226", g)
    for i in range(6):  # chalk marks
        k.box("Chalk", (-w / 2 + 0.5 + i * 0.4, -0.026, 0.25 - (i % 3) * 0.2), (0.3, 0.002, 0.015), "plain:#e8e8e8", g)
    return g


def school_desk(k, loc, rot=0):
    g = k.group("SchoolDesk", loc, rot)
    k.box("Top", (0, 0, 0.72), (0.7, 0.5, 0.03), "wood:#b88a55", g, round_edges=True)
    for x in (-0.3, 0.3):
        k.box("Leg", (x, 0, 0.36), (0.04, 0.45, 0.72), "metal:#4b5563", g)
    k.box("Book", (0.1, -0.05, 0.75), (0.22, 0.3, 0.025), "paint:" + k.rng.choice(["#8c2f2f", "#2f4f8c", "#3c7a3c"]), g)
    chair(k, (0, 0.45, 0), 0, wood="#b88a55").parent = g
    return g


def lockers(k, loc, n=6, rot=0, color="#3b6ea5"):
    g = k.group("Lockers", loc, rot)
    for i in range(n):
        x = (i - (n - 1) / 2) * 0.42
        k.box("Locker", (x, 0, 0.95), (0.4, 0.45, 1.9), "metal:" + color, g)
        for z in (1.6, 1.5, 1.4):
            k.box("Vent", (x, -0.227, z), (0.25, 0.005, 0.02), "plain:#1e2a38", g)
        k.box("Handle", (x + 0.14, -0.235, 1.0), (0.02, 0.02, 0.12), "metal:#cfd3d6", g)
    return g


def shelf_unit(k, loc, w=2.0, rot=0):
    """Shop shelving with product boxes and bottles."""
    g = k.group("ShopShelf", loc, rot)
    k.box("Back", (0, 0, 0.8), (w, 0.04, 1.6), "paint:#e6e6e6", g)
    palette = ["#e63946", "#f1c453", "#2a9d8f", "#264653", "#f4a261", "#8ecae6", "#6a4c93"]
    for z in (0.08, 0.5, 0.92, 1.34):
        k.box("Shelf", (0, -0.2, z), (w, 0.42, 0.03), "metal:#bfc5cc", g)
        x = -w / 2 + 0.06
        while x < w / 2 - 0.1:
            c = k.rng.choice(palette)
            if k.rng.random() < 0.5:
                bw, bh = k.rng.uniform(0.12, 0.2), k.rng.uniform(0.15, 0.3)
                k.box("Product", (x + bw / 2, -0.2, z + bh / 2 + 0.015), (bw, 0.25, bh), "plastic:" + c, g)
            else:
                bw, bh = 0.08, k.rng.uniform(0.2, 0.3)
                k.cyl("Bottle", (x + bw / 2, -0.2, z + bh / 2 + 0.015), 0.035, bh, "plastic:" + c, g)
            x += bw + 0.02
    return g


def espresso_machine(k, loc, rot=0):
    g = k.group("Espresso", loc, rot)
    k.box("Body", (0, 0, 0.22), (0.6, 0.45, 0.44), "metal:#c0c4c8", g, round_edges=True)
    k.box("Top", (0, 0, 0.46), (0.6, 0.45, 0.04), "plain:#1a1a1a", g)
    for x in (-0.15, 0.15):
        k.cyl("Group", (x, -0.25, 0.25), 0.04, 0.08, "metal:#888888", g)
        k.cyl("Cup", (x, -0.25, 0.06), 0.04, 0.08, "plain:#f5f5f5", g)
    return g


def car(k, loc, rot=0, color="#a83232"):
    g = k.group("Car", loc, rot)
    k.box("Body", (0, 0, 0.55), (1.8, 4.2, 0.6), "plastic:" + color, g, round_edges=True)
    k.box("Cabin", (0, 0.2, 1.05), (1.6, 2.2, 0.5), "plastic:" + color, g, round_edges=True)
    k.box("Windows", (0, 0.2, 1.06), (1.62, 2.1, 0.4), "glass", g)
    for x in (-0.85, 0.85):
        for y in (-1.35, 1.35):
            k.cyl("Wheel", (x, y, 0.33), 0.33, 0.24, "plain:#111111", g, rot=(0, 90, 0))
    for x in (-0.6, 0.6):
        k.box("Headlight", (x, -2.1, 0.62), (0.3, 0.02, 0.12), "glow:#fffbe8", g)
        k.box("Taillight", (x, 2.1, 0.62), (0.3, 0.02, 0.1), "glow:#ff2a2a", g)
    return g


def tree(k, loc, h=None):
    h = h or k.rng.uniform(3.5, 6.0)
    g = k.group("Tree", loc)
    k.cyl("Trunk", (0, 0, h / 2), 0.15, h, "wood:#4a3320", g)
    for i in range(5):
        a = k.rng.uniform(0, 6.283)
        r = k.rng.uniform(0.3, 0.8)
        k.ball("Crown", (r * math.cos(a), r * math.sin(a), h + k.rng.uniform(-0.4, 0.6)),
               k.rng.uniform(1.6, 2.4), "leaves", g)
    return g


def bench(k, loc, rot=0):
    g = k.group("Bench", loc, rot)
    for y in (-0.15, 0.0, 0.15):
        k.box("Slat", (0, y, 0.45), (1.8, 0.12, 0.04), "wood:#8a5a32", g)
    for y in (0.24, 0.36):
        k.box("BackSlat", (0, y, y * 2.1), (1.8, 0.03, 0.1), "wood:#8a5a32", g, rot=(-15, 0, 0))
    for x in (-0.8, 0.8):
        k.box("Frame", (x, 0.05, 0.3), (0.05, 0.5, 0.6), "metal:#2a2a2a", g)
    return g


def street_lamp(k, loc, night):
    g = k.group("StreetLamp", loc)
    k.cyl("Pole", (0, 0, 2.6), 0.07, 5.2, "metal:#2a2d30", g)
    k.box("Arm", (0, -0.5, 5.2), (0.08, 1.0, 0.08), "metal:#2a2d30", g)
    k.box("Head", (0, -0.95, 5.12), (0.3, 0.5, 0.12), "glow:#fff2d0" if night else "plastic:#dddddd", g)
    if night:
        light = k.light("StreetLight", "POINT", (0, 0, 0), 400, (1.0, 0.8, 0.55), 0.3)
        light.parent = g
        light.location = (0, -0.95, 4.9)
    return g


def hydrant(k, loc):
    g = k.group("Hydrant", loc)
    k.cyl("Body", (0, 0, 0.35), 0.12, 0.7, "paint:#c1272d", g)
    k.ball("Cap", (0, 0, 0.72), 0.24, "paint:#c1272d", g)
    return g


def bin_(k, loc):
    g = k.group("Bin", loc)
    k.cyl("Body", (0, 0, 0.45), 0.25, 0.9, "metal:#3b4a3b", g)
    k.cyl("Lid", (0, 0, 0.92), 0.27, 0.05, "metal:#2a332a", g)
    return g


# ---------------------------------------------------------------- alleys and warehouses
def beam(k, name, a, b, w, h, mat, parent=None):
    """A straight box member from a to b (world points), w wide and h deep, e.g. a truss chord or a rail."""
    a, b = Vector(a), Vector(b)
    d = b - a
    obj = k.box(name, tuple((a + b) / 2), (w, d.length, h), mat, parent)
    obj.rotation_euler = d.to_track_quat("Y", "Z").to_euler()
    return obj


def cable(k, a, b, sag=0.35, n=6, mat="plain:#151515", r=0.012):
    """A sagging overhead cable from a to b."""
    a, b = Vector(a), Vector(b)
    pts = [a.lerp(b, i / n) - Vector((0, 0, sag * 4 * (i / n) * (1 - i / n))) for i in range(n + 1)]
    for p, q in zip(pts, pts[1:]):
        d = q - p
        c = k.cyl("Cable", tuple((p + q) / 2), r, d.length, mat)
        c.rotation_euler = d.to_track_quat("Z", "Y").to_euler()


def dumpster(k, loc, rot=0, color="#2f5d3a"):
    g = k.group("Dumpster", loc, rot)
    k.box("DumpsterBody", (0, 0, 0.62), (1.9, 1.05, 1.1), "paint:" + color, g)
    k.box("DumpsterRim", (0, 0, 1.18), (1.98, 1.12, 0.06), "metal:#3a3f3a", g)
    k.box("DumpsterLid", (-0.48, 0.06, 1.24), (0.96, 1.12, 0.04), "plastic:#1d2b20", g, rot=(-8, 0, 0))
    k.box("DumpsterLid", (0.48, -0.25, 1.42), (0.96, 0.05, 1.0), "plastic:#1d2b20", g, rot=(-62, 0, 0))
    for x in (-0.8, 0.8):
        k.box("DumpsterRib", (x, -0.54, 0.62), (0.08, 0.04, 1.1), "metal:#24402b", g)
        k.cyl("Caster", (x, -0.35, 0.06), 0.06, 0.08, "plain:#111111", g, rot=(0, 90, 0))
    k.box("DumpsterLabel", (0, -0.53, 0.8), (0.6, 0.01, 0.22), "paint:#e9e2c8", g)
    return g


def trash_bags(k, loc, n=4):
    for i in range(n):
        x, y = loc[0] + k.rng.uniform(-0.45, 0.45), loc[1] + k.rng.uniform(-0.3, 0.3)
        r = k.rng.uniform(0.22, 0.32)
        k.ball("TrashBag", (x, y, loc[2] + r * 0.8), (r, r * 0.95, r * 0.85), "plastic:" + k.rng.choice(["#18191b", "#23262a", "#2b3440"]))


def crate(k, loc, size=0.6, rot=0, wood="#9a7346"):
    g = k.group("Crate", loc, rot)
    k.box("CrateBox", (0, 0, size / 2), (size, size, size), "wood:" + wood, g)
    for z in (0.08, size - 0.08):  # slats proud of the faces: they ink as planks
        k.box("CrateSlat", (0, 0, z), (size + 0.02, size + 0.02, 0.1), "wood:#7a5634", g)
    for x in (-1, 1):
        k.box("CrateSlat", (x * (size / 2 - 0.05), 0, size / 2), (0.1, size + 0.02, size - 0.2), "wood:#7a5634", g)
    return g


def cardboard_stack(k, loc, rot=0):
    g = k.group("Boxes", loc, rot)
    z = 0.0
    for i in range(k.rng.randint(2, 4)):
        w, d, h = k.rng.uniform(0.4, 0.6), k.rng.uniform(0.35, 0.5), k.rng.uniform(0.25, 0.4)
        k.box("Cardboard", (k.rng.uniform(-0.05, 0.05), k.rng.uniform(-0.05, 0.05), z + h / 2), (w, d, h), "plain:#b88c5a", g,
              rot=(0, 0, k.rng.uniform(-12, 12)))
        k.box("Tape", (0, 0, z + h + 0.002), (0.06, d * 0.98, 0.004), "plain:#d9c79a", g)
        z += h
    return g


def pallet(k, loc, rot=0, wood="#b08a5a"):
    g = k.group("Pallet", loc, rot)
    for y in (-0.5, 0.0, 0.5):
        k.box("PalletBlock", (0, y, 0.06), (1.2, 0.1, 0.1), "wood:" + wood, g)
    for x in range(7):
        k.box("PalletBoard", (-0.54 + x * 0.18, 0, 0.13), (0.12, 1.1, 0.025), "wood:" + wood, g)
    return g


def oil_drum(k, loc, color="#2f5fa0"):
    g = k.group("Drum", loc)
    k.cyl("DrumBody", (0, 0, 0.44), 0.29, 0.88, "paint:" + color, g)
    for z in (0.3, 0.6):
        k.cyl("DrumRing", (0, 0, z), 0.3, 0.03, "metal:#4a4f55", g)
    k.cyl("DrumLid", (0, 0, 0.885), 0.27, 0.01, "metal:#6a6f75", g)
    return g


def ac_unit(k, loc, rot=0):
    g = k.group("AC", loc, rot)
    k.box("ACBody", (0, -0.25, 0), (0.85, 0.5, 0.6), "plastic:#d9dad6", g)
    k.cyl("ACFan", (-0.12, -0.505, 0), 0.2, 0.01, "plain:#3a3d40", g, rot=(90, 0, 0))
    for z in (-0.15, -0.05, 0.05, 0.15):
        k.box("ACGrille", (-0.12, -0.512, z), (0.42, 0.006, 0.012), "plain:#888c90", g)
    for x in (-0.3, 0.3):
        k.box("ACBracket", (x, -0.25, -0.33), (0.04, 0.5, 0.04), "metal:#555a5f", g)
    return g


def fire_escape(k, x_wall, y0, length, floors, side, floor_h=3.2, color="#2b2f33"):
    """Metal landings, railings and stairs on a wall facing the alley (side=+1: wall at x_wall faces +X)."""
    m = "metal:" + color
    depth = 1.1
    xo = x_wall + side * depth / 2
    for f in range(1, floors):
        z = f * floor_h
        k.box("EscapeLanding", (xo, y0 + length / 2, z), (depth, length, 0.05), m)
        for zz in (0.5, 1.0):
            k.box("EscapeRail", (x_wall + side * depth, y0 + length / 2, z + zz), (0.04, length, 0.04), m)
        for i in range(int(length / 0.6) + 1):
            k.box("EscapePost", (x_wall + side * depth, y0 + i * length / int(length / 0.6), z + 0.5), (0.025, 0.025, 1.0), m)
        for y in (y0, y0 + length):
            k.box("EscapeRail", (xo, y, z + 1.0), (depth, 0.04, 0.04), m)
        if f < floors - 1:  # a flight up to the next landing
            beam(k, "EscapeStair", (xo, y0 + 0.3, z), (xo, y0 + length - 0.4, z + floor_h), depth * 0.7, 0.05, m)
            beam(k, "EscapeStairRail", (x_wall + side * (depth - 0.08), y0 + 0.3, z + 0.9), (x_wall + side * (depth - 0.08), y0 + length - 0.4, z + floor_h + 0.9), 0.04, 0.04, m)
    k.box("EscapeLadder", (x_wall + side * (depth - 0.2), y0 + 0.3, floor_h * 0.6), (0.4, 0.04, floor_h * 0.8), m)


def back_door(k, x_wall, y, side, night, color="#5a2f24", lamp=True):
    """A service door on a wall facing the alley, with its frame, step, small canopy and lamp."""
    face = x_wall + side * 0.02
    k.box("BackDoorFrame", (face, y, 1.12), (0.08, 1.15, 2.3), "metal:#3a3d40")
    k.box("BackDoor", (face + side * 0.03, y, 1.08), (0.05, 0.95, 2.15), "paint:" + color)
    k.box("BackDoorBar", (face + side * 0.07, y, 1.05), (0.04, 0.7, 0.05), "metal:#b8bcc0")
    k.box("Step", (x_wall + side * 0.3, y, 0.07), (0.6, 1.3, 0.14), "concrete:#8a877f")
    k.box("Canopy", (x_wall + side * 0.4, y, 2.55), (0.8, 1.4, 0.06), "metal:#3a3d40", rot=(0, side * -8, 0))
    if lamp:
        k.box("WallLamp", (x_wall + side * 0.12, y, 2.38), (0.18, 0.24, 0.12), "metal:#202326")
        k.box("WallLampGlow", (x_wall + side * 0.12, y, 2.31), (0.15, 0.2, 0.02), "glow:#ffd9a0")
        k.light("DoorLight", "SPOT", (x_wall + side * 0.25, y, 2.28), 260 if night else 90, (1.0, 0.78, 0.5), 0.15,
                rot=(0, side * -25, 0)).data.spot_size = math.radians(120)


def drainpipe(k, x, y, h, side):
    k.cyl("Drainpipe", (x + side * 0.1, y, h / 2), 0.05, h, "metal:#6b6f72")
    for z in range(1, int(h), 2):
        k.box("PipeClamp", (x + side * 0.06, y, z), (0.1, 0.12, 0.03), "metal:#4a4e52")


def alley_wall(k, x_wall, y0, y1, floors, side, facade, night, floor_h=3.2):
    """A tall back wall of a building along the alley with windows, sills, lintels and a roof edge."""
    h = floors * floor_h + 0.6
    length = y1 - y0
    k.box("AlleyBuilding", (x_wall - side * 4, (y0 + y1) / 2, h / 2), (8, length, h), facade)
    k.box("Coping", (x_wall + side * 0.05, (y0 + y1) / 2, h + 0.08), (0.3, length, 0.16), "concrete:#9c968c")
    for f in range(1, floors):
        z = f * floor_h + 1.4
        k.box("Ledge", (x_wall + side * 0.04, (y0 + y1) / 2, f * floor_h), (0.1, length, 0.08), "concrete:#a8a296")
        y = y0 + 1.4
        while y < y1 - 1.0:
            lit = night and k.rng.random() < 0.35
            k.box("AlleyWindow", (x_wall + side * 0.01, y, z), (0.04, 0.95, 1.35), "glow:#ffcf8a" if lit else "glass")
            k.box("AlleyWindowBack", (x_wall - side * 0.2, y, z), (0.03, 0.95, 1.35), "glow:#ffcf8a" if lit else "paint:#1f242b")
            k.box("Sill", (x_wall + side * 0.07, y, z - 0.72), (0.14, 1.15, 0.07), "concrete:#bcb6aa")
            k.box("Lintel", (x_wall + side * 0.03, y, z + 0.73), (0.06, 1.15, 0.1), "concrete:#bcb6aa")
            k.box("Mullion", (x_wall + side * 0.03, y, z), (0.03, 0.04, 1.35), "paint:#e8e4da")
            y += k.rng.choice((2.2, 2.6, 3.0))
    return h


def corrugated_wall(k, a, b, h, color="#7f8c93", rib=0.32, base_h=1.2, gaps=()):
    """Steel cladding from a to b (x, y): a concrete plinth, sheet with vertical ribs, and openings
    gaps=[(offset, width, bottom, top)] left open (light comes in)."""
    a3, b3 = Vector((*a, 0)), Vector((*b, 0))
    d = (b3 - a3)
    L = d.length
    u = d.normalized()
    n = Vector((-u.y, u.x, 0))  # inward normal for walls listed anticlockwise
    ang = math.degrees(math.atan2(u.y, u.x))
    wall_with_openings(k, "Cladding", a, b, h, [(o, w, bt, tp) for o, w, bt, tp in gaps], "metal:" + color, 0.06)
    c = a3 + d / 2
    k.box("Plinth", (c.x + n.x * 0.08, c.y + n.y * 0.08, base_h / 2), (L, 0.2, base_h), "concrete:#8e8a83", rot=(0, 0, ang))
    i = 0.0
    while i < L:
        if not any(o - w / 2 - 0.05 < i < o + w / 2 + 0.05 for o, w, _, _ in gaps):
            p = a3 + u * i + n * 0.04
            k.box("Rib", (p.x, p.y, (base_h + h) / 2), (0.05, 0.05, h - base_h), "metal:" + color, rot=(0, 0, ang))
        i += rib


def steel_column(k, loc, h, color="#33506e"):
    g = k.group("Column", loc)
    for dx in (-0.14, 0.14):
        k.box("ColumnFlange", (dx, 0, h / 2), (0.03, 0.3, h), "metal:" + color, g)
    k.box("ColumnWeb", (0, 0, h / 2), (0.28, 0.025, h), "metal:" + color, g)
    k.box("ColumnBase", (0, 0, 0.02), (0.5, 0.5, 0.04), "metal:#2a2d30", g)
    k.box("ColumnGuard", (0, 0, 0.6), (0.4, 0.4, 1.2), "paint:#e3b505", g)  # safety paint at the foot
    for z in (0.3, 0.9):
        k.box("GuardStripe", (0, 0, z), (0.41, 0.41, 0.15), "paint:#1b1b1b", g)
    return g


def roof_truss(k, x0, x1, y, h, depth=1.3, color="#4a5560"):
    m = "metal:" + color
    top, bot = h, h - depth
    beam(k, "TrussTop", (x0, y, top), (x1, y, top), 0.14, 0.18, m)
    beam(k, "TrussBottom", (x0, y, bot), (x1, y, bot), 0.12, 0.14, m)
    n = max(4, int((x1 - x0) / 1.6))
    for i in range(n + 1):
        x = x0 + (x1 - x0) * i / n
        beam(k, "TrussPost", (x, y, bot), (x, y, top), 0.07, 0.07, m)
        if i < n:
            xn = x0 + (x1 - x0) * (i + 1) / n
            a, b = ((x, y, bot), (xn, y, top)) if i % 2 == 0 else ((x, y, top), (xn, y, bot))
            beam(k, "TrussDiagonal", a, b, 0.06, 0.06, m)


def pallet_rack(k, loc, bays=3, levels=3, rot=0, frame="#d8681d", beam_col="#1f4e8c"):
    """Warehouse racking: uprights, orange beams, pallets with boxes and wrapped loads."""
    g = k.group("Rack", loc, rot)
    bw, d, lh = 2.7, 1.1, 1.6
    for b in range(bays + 1):
        x = (b - bays / 2) * bw
        for y in (-d / 2, d / 2):
            k.box("RackUpright", (x, y, levels * lh / 2 + 0.3), (0.09, 0.09, levels * lh + 0.6), "metal:" + beam_col, g)
        for z in range(1, levels * 4):
            k.box("RackBrace", (x, 0, z * lh / 4), (0.03, d, 0.03), "metal:" + beam_col, g, rot=(25 if z % 2 else -25, 0, 0))
    for lv in range(levels):
        z = 0.12 + lv * lh
        for b in range(bays):
            x = (b - (bays - 1) / 2) * bw
            if lv:
                for y in (-d / 2, d / 2):
                    k.box("RackBeam", (x, y, z), (bw - 0.09, 0.06, 0.13), "metal:" + frame, g)
            for px in (-0.65, 0.65):
                if k.rng.random() < 0.12:
                    continue
                pz = z + (0.07 if lv else -0.12)
                k.box("RackPallet", (x + px, 0, pz + 0.07), (1.15, 1.0, 0.14), "wood:#b08a5a", g)
                load_h = k.rng.uniform(0.7, 1.25)
                if k.rng.random() < 0.45:  # stretch-wrapped load
                    k.box("WrappedLoad", (x + px, 0, pz + 0.14 + load_h / 2), (1.1, 0.95, load_h), "plastic:#cfd6d9", g, round_edges=True)
                else:
                    cols = int(k.rng.choice((2, 3)))
                    rows = int(load_h // 0.4) or 1
                    for r_ in range(rows):
                        for c_ in range(cols):
                            k.box("RackBox", (x + px - 0.55 + (c_ + 0.5) * 1.1 / cols, 0, pz + 0.14 + 0.2 + r_ * 0.4),
                                  (1.1 / cols - 0.03, 0.92, 0.38), "plain:" + k.rng.choice(["#b88c5a", "#a87d4f", "#c49a68"]), g)
    return g


def hanging_lamp(k, loc, night, energy=None, cord=1.5):
    x, y, z = loc
    k.cyl("LampCord", (x, y, z + cord / 2), 0.008, cord, "plain:#111111")
    k.cyl("LampShade", (x, y, z), 0.32, 0.22, "metal:#2f5a4a")
    k.cyl("LampShadeTop", (x, y, z + 0.14), 0.12, 0.1, "metal:#2f5a4a")
    k.cyl("LampBulb", (x, y, z - 0.1), 0.12, 0.03, "glow:#fff0cc")
    lamp = k.light("HangingLight", "SPOT", (x, y, z - 0.13), energy or (900 if night else 500), (1.0, 0.9, 0.72), 0.15)
    lamp.data.spot_size = math.radians(110)
    lamp.data.spot_blend = 0.6
    return lamp


def roller_door(k, a, b, w, h, color="#9aa3a8"):
    """A ribbed roller shutter set into a wall from a to b at its middle."""
    a3, b3 = Vector((*a, 0)), Vector((*b, 0))
    u = (b3 - a3).normalized()
    n = Vector((-u.y, u.x, 0))
    ang = math.degrees(math.atan2(u.y, u.x))
    c = (a3 + b3) / 2 + n * 0.1
    k.box("ShutterBox", (c.x, c.y, h + 0.25), (w + 0.4, 0.45, 0.5), "metal:#5c646a", rot=(0, 0, ang))
    for i in range(int(h / 0.12)):
        k.box("ShutterSlat", (c.x, c.y, 0.06 + i * 0.12), (w, 0.05, 0.1), "metal:" + color, rot=(0, 0, ang))
    for s in (-1, 1):
        p = c + u * s * (w / 2 + 0.08)
        k.box("ShutterGuide", (p.x, p.y, h / 2), (0.12, 0.14, h), "metal:#3d4448", rot=(0, 0, ang))



def bus_seat(k, loc, rot=0, fabric="#4f5f73", frame="#1c1f22"):
    """A pair of forward-facing bus seats on a pedestal: padded seat and back, grab handle, frame."""
    g = k.group("BusSeat", loc, rot)
    for x in (-0.23, 0.23):
        k.box("SeatCushion", (x, 0.0, 0.46), (0.42, 0.42, 0.1), "fabric:" + fabric, g, round_edges=True)
        k.box("SeatBack", (x, 0.22, 0.78), (0.42, 0.08, 0.6), "fabric:" + fabric, g, round_edges=True, rot=(-8, 0, 0))
        k.box("SeatShell", (x, 0.27, 0.74), (0.43, 0.03, 0.66), "plastic:#2a2e33", g, round_edges=True, rot=(-8, 0, 0))
    k.box("SeatFrame", (0, 0.02, 0.38), (0.9, 0.36, 0.05), "metal:" + frame, g)
    k.box("SeatPedestal", (0.32, 0.0, 0.18), (0.06, 0.3, 0.36), "metal:" + frame, g)
    k.cyl("SeatGrab", (0, 0.29, 1.14), 0.016, 0.84, "metal:#c8ccd0", g, rot=(0, 90, 0))
    return g


def bus_pole(k, loc, h, color="#d9a521"):
    g = k.group("BusPole", loc)
    k.cyl("Pole", (0, 0, h / 2), 0.02, h, "plastic:" + color, g)
    k.cyl("PoleFoot", (0, 0, 0.05), 0.045, 0.1, "plastic:#1a1a1a", g)
    k.cyl("PoleCap", (0, 0, h - 0.04), 0.035, 0.08, "plastic:#1a1a1a", g)
    k.box("StopButton", (0, -0.025, 1.35), (0.06, 0.03, 0.09), "plastic:#c1272d", g, round_edges=True)
    return g


# ---------------------------------------------------------------- room shell
def wall_with_openings(k, name, start, end, height, openings, mat, thickness=0.15):
    """Wall from start to end (x,y) with openings [(centre_offset, width, bottom, top)].

    Builds solid pieces around each opening; returns the wall direction unit vector.
    """
    a, b = Vector((*start, 0)), Vector((*end, 0))
    length = (b - a).length
    direction = (b - a).normalized()
    angle = math.degrees(math.atan2(direction.y, direction.x))
    openings = sorted(openings, key=lambda o: o[0])

    def piece(u0, u1, z0, z1):
        if u1 - u0 < 0.01 or z1 - z0 < 0.01:
            return
        centre = a + direction * ((u0 + u1) / 2)
        k.box(name, (centre.x, centre.y, (z0 + z1) / 2), (u1 - u0, thickness, z1 - z0), mat, rot=(0, 0, angle))

    u = 0.0
    for off, w, bottom, top in openings:
        u0, u1 = off - w / 2, off + w / 2
        piece(u, u0, 0, height)
        piece(u0, u1, 0, bottom)
        piece(u0, u1, top, height)
        u = u1
    piece(u, length, 0, height)
    return a, direction, angle


def window_in_wall(k, a, direction, angle, off, w, bottom, top, frame_col="#f2f2f2", thickness=0.15):
    c = a + direction * off
    z = (bottom + top) / 2
    k.box("WindowGlass", (c.x, c.y, z), (w, 0.02, top - bottom), "glass", rot=(0, 0, angle))
    for dz in (bottom, top):
        k.box("WindowFrame", (c.x, c.y, dz), (w + 0.08, thickness + 0.04, 0.06), "paint:" + frame_col, rot=(0, 0, angle))
    for du in (-w / 2, 0, w / 2):
        p = c + direction * du
        k.box("WindowFrame", (p.x, p.y, z), (0.05, thickness + 0.04, top - bottom), "paint:" + frame_col, rot=(0, 0, angle))


def door_in_wall(k, a, direction, angle, off, w=0.9, h=2.1, color="#7b5434", open_door=False):
    c = a + direction * off
    for du in (-w / 2 - 0.04, w / 2 + 0.04):
        p = c + direction * du
        k.box("DoorFrame", (p.x, p.y, h / 2), (0.08, 0.2, h), "paint:#efefef", rot=(0, 0, angle))
    k.box("DoorFrame", (c.x, c.y, h + 0.04), (w + 0.16, 0.2, 0.08), "paint:#efefef", rot=(0, 0, angle))
    if not open_door:
        k.box("Door", (c.x, c.y, h / 2), (w, 0.05, h), "wood:" + color, rot=(0, 0, angle))
        p = c + direction * (w / 2 - 0.1)
        k.ball("DoorKnob", (p.x, p.y - 0.05, 1.0), 0.06, "metal:#c9a45c")


@dataclass
class Location:
    name: str
    focus: Vector
    spots: list = field(default_factory=list)  # (x, y, facing_degrees) where characters can stand
    camera: dict = field(default_factory=dict)  # default "pos" and "lens"
    interior: bool = False
    notes: list = field(default_factory=list)


def room_shell(k, w, d, h=2.8, floor="floorboards", wall="plaster:#e8e2d6", windows_back=0, window_left=0,
               door_right=True, ceiling_lights=1, night=False, front_open=True):
    """Box room centred on the origin, floor at z=0. The front wall (-Y) is left open for the camera."""
    k.box("Floor", (0, 0, -0.05), (w + 0.3, d + 0.3, 0.1), floor)
    k.box("Ceiling", (0, 0, h + 0.05), (w + 0.3, d + 0.3, 0.1), "plaster:#f4f1ea")
    opens = []
    for i in range(windows_back):
        off = w / (windows_back + 1) * (i + 1)
        opens.append((off, 1.4, 0.9, 2.2))
    a, dirv, ang = wall_with_openings(k, "WallBack", (-w / 2, d / 2), (w / 2, d / 2), h, opens, wall)
    for off, ww, b, t in opens:
        window_in_wall(k, a, dirv, ang, off, ww, b, t)
    lopen = [(d / (window_left + 1) * (i + 1), 1.4, 0.9, 2.2) for i in range(window_left)]
    a, dirv, ang = wall_with_openings(k, "WallLeft", (-w / 2, -d / 2), (-w / 2, d / 2), h, lopen, wall)
    for off, ww, b, t in lopen:
        window_in_wall(k, a, dirv, ang, off, ww, b, t)
    ropen = [(d * 0.7, 0.9, 2.1, h)] if door_right else []
    a, dirv, ang = wall_with_openings(k, "WallRight", (w / 2, -d / 2), (w / 2, d / 2), h, [(o, ww, 0, t) for o, ww, t, _ in ropen], wall)
    if door_right:
        door_in_wall(k, a, dirv, ang, d * 0.7)
    if not front_open:
        wall_with_openings(k, "WallFront", (-w / 2, -d / 2), (w / 2, -d / 2), h, [], wall)
    for x0, y0, x1, y1 in ((-w / 2, d / 2 - 0.08, w / 2, d / 2 - 0.08), (-w / 2 + 0.08, -d / 2, -w / 2 + 0.08, d / 2)):
        c = Vector(((x0 + x1) / 2, (y0 + y1) / 2, 0.05))
        k.box("Baseboard", c, (abs(x1 - x0) + 0.02, abs(y1 - y0) + 0.02, 0.1), "paint:#f7f7f2")
    # lights: visible fixtures plus area lights; warmer and stronger at night
    xs = [(-w / 4, 0), (w / 4, 0)] if ceiling_lights >= 2 else [(0, 0)]
    if ceiling_lights >= 4:
        xs = [(x, y) for x in (-w / 4, w / 4) for y in (-d / 4, d / 4)]
    for x, y in xs:
        k.cyl("CeilingFixture", (x, y, h - 0.03), 0.25, 0.05, "glow:#fff4dc")
        k.light("CeilingLight", "AREA", (x, y, h - 0.08), (220 if night else 90) * max(1.0, w * d / 20 / len(xs)),
                (1.0, 0.86, 0.66) if night else (1.0, 0.96, 0.9), 1.2)
    return h
