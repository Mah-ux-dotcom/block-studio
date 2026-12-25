"""Places, skies and weather for story videos (runs inside Blender).

Every place gives a mark: characters stand there in a local frame where they face -Y, toward the
camera. World.use(place, time) shows one place and hides the others, so shots can be rendered in
any order.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

import bpy  # type: ignore
import bmesh  # type: ignore
from mathutils import Matrix, Vector  # type: ignore

import set_library as S
import set_locations as L
from story_kit import WARM, Look, Parts, car, disc, house, lamp_post, lin, link, pine, round_tree, set_halo
from story_logic import INDOOR


@dataclass
class Place:
    mark: tuple                    # x, y, z where characters stand
    turn: float = 0.0              # degrees; 0 = they face -Y
    reach: float = 9.0             # how far the camera can back away
    travel: float = 9.0            # free path for walking and running, centred on the mark
    side: int = 0                  # keep the camera on this side (0 = either)
    views: list = field(default_factory=list)  # establishing cameras in world space: (from, to, look, lens)

    def world(self, x, y, z=0.0):
        """Local position (camera side is -Y) to world."""
        return Matrix.Translation(self.mark) @ Matrix.Rotation(math.radians(self.turn), 4, "Z") @ Vector((x, y, z))


LAMPS = [(4.5, -2.1 + 12 * k) for k in range(-3, 7)] + [(-4.5, 4 + 12 * k) for k in range(-3, 6)]

# top of sky, horizon, ambient colour, ambient strength, sun (tilt, turn), sun colour, sun power, fog colour, fog density
SKIES = {
    "day": ((0.20, 0.50, 0.95), (0.80, 0.90, 0.98), (0.62, 0.74, 1.0), 0.70, (48, -28), (1, 0.90, 0.74), 4.6, (0.80, 0.88, 0.95), 0.004),
    "sunset": ((0.33, 0.40, 0.80), (1.0, 0.70, 0.48), (0.62, 0.58, 0.88), 0.62, (54, -24), (1, 0.70, 0.42), 4.6, (1.0, 0.72, 0.55), 0.007),
    "night": ((0.02, 0.03, 0.12), (0.10, 0.14, 0.34), (0.28, 0.37, 0.70), 0.80, (40, 40), (0.55, 0.68, 1.0), 0.35, (0.08, 0.11, 0.26), 0.012),
    "storm": ((0.03, 0.04, 0.09), (0.09, 0.12, 0.20), (0.32, 0.42, 0.66), 0.90, (40, 40), (0.6, 0.72, 1.0), 0.25, (0.09, 0.12, 0.20), 0.022),
    "snow": ((0.55, 0.64, 0.80), (0.84, 0.89, 0.96), (0.72, 0.82, 1.0), 0.95, (50, -30), (0.9, 0.94, 1.0), 1.4, (0.84, 0.89, 0.96), 0.018),
    "fog": ((0.30, 0.36, 0.48), (0.36, 0.42, 0.54), (0.48, 0.56, 0.74), 0.65, (40, 40), (0.6, 0.7, 1.0), 0.1, (0.36, 0.42, 0.54), 0.085),
}
# soft light near the camera so faces read: colour, watts at about 3 m
KEYS = {"day": ((1, 0.95, 0.88), 25), "sunset": ((1, 0.85, 0.68), 50), "night": ((1, 0.86, 0.68), 210), "storm": ((0.74, 0.86, 1), 250), "snow": ((0.9, 0.95, 1), 60), "fog": ((0.78, 0.87, 1), 230)}
DARK = ("night", "storm", "fog")


def hide(o, hidden):
    """Only touch what changes: every write makes Blender rebuild the object for the next frame."""
    if o.hide_render != hidden:
        o.hide_render = hidden


def light(name, kind, size=0.1):
    o = link(bpy.data.objects.new(name, bpy.data.lights.new(name, kind)))
    if kind == "SUN":
        o.data.angle = math.radians(size)
    else:
        o.data.shadow_soft_size = size
    return o


class World:
    def __init__(self, K: Look, places, seed=11):
        self.K, self.rng, self.shown, self.lit, self.grass_now = K, random.Random(seed), None, None, None
        self.sets, self.places, self.halos, self.blocking = {}, {}, [], {}
        self.grass = K.flat((0.24, 0.58, 0.18), 0.95, "noise", 1.2, 0.35)
        self._sky()
        wanted = {"town" if p == "home" else p for p in places}
        for name in sorted(wanted):
            before = set(bpy.data.objects)
            getattr(self, "_" + name, lambda n=name: self._library(n))()
            self.sets[name] = [o for o in bpy.data.objects if o not in before]
        self.key, self.magic = light("Key", "POINT", 0.35), light("Magic", "POINT", 0.4)
        self.street = [light(f"Street{i}", "POINT", 0.2) for i in range(4)] if "town" in wanted else []
        self.magic_halo = disc("MagicHalo", K.halo("MagicHalo"), 1.7)
        self.rain, self.snow = self._fall("Rain", 420), self._fall("Snow", 520)
        self.cam = link(bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam")))
        self.cam.data.sensor_fit, self.cam.data.sensor_height = "VERTICAL", 36
        bpy.context.scene.camera = self.cam

    # ------------------------------------------------------------ places
    def _town(self):
        K, rng = self.K, self.rng
        p = Parts()
        p.box((0, 30, -0.3), (260, 260, 0.5), self.grass)
        p.box((0, 30, -0.03), (6.4, 260, 0.1), K.flat((0.24, 0.27, 0.36), 0.85, "noise", 2.5, 0.25))
        walk = K.flat((0.70, 0.71, 0.76), 0.9, "noise", 1.6, 0.18)
        for s in (-1, 1):
            p.box((s * 4.3, 30, 0.02), (2.2, 260, 0.2), walk).box((s * 3.28, 30, 0.03), (0.2, 260, 0.24), K.flat((0.86, 0.86, 0.88), 0.9))
        for k in range(-14, 32):
            p.box((0, k * 4.0, 0.03), (0.16, 1.7, 0.02), K.flat((0.95, 0.8, 0.25)))
        for k in range(-3, 7):
            p.box((7.0, k * 12 + 1.4, 0.03), (3.6, 1.5, 0.14), walk).box((-7.0, k * 12 - 1.4, 0.03), (3.6, 1.5, 0.14), walk)
        p.build("Ground")
        walls = [(0.93, 0.78, 0.45), (0.45, 0.62, 0.78), (0.86, 0.50, 0.45), (0.92, 0.90, 0.84), (0.50, 0.68, 0.52), (0.72, 0.58, 0.80), (0.40, 0.66, 0.86)]
        trims = [(0.16, 0.36, 0.62), (0.75, 0.16, 0.18), (0.15, 0.45, 0.35), (0.92, 0.92, 0.9)]
        doors = [(0.15, 0.30, 0.85), (0.8, 0.15, 0.15), (0.10, 0.50, 0.42), (0.95, 0.65, 0.12)]
        shift = rng.randrange(7)  # another story, another street
        for k in range(-3, 7):
            house(K, f"HouseR{k}", (11.8, k * 12, 0), -90, walls[(k * 3 + 1 + shift) % 7], trims[(k + shift) % 4], doors[(k + 1 + shift) % 4], (0.55, 0.22, 0.18) if k % 2 else (0.28, 0.30, 0.38), rng)
            house(K, f"HouseL{k}", (-11.8, k * 12, 0), 90, walls[(k * 2 + 5 + shift) % 7], trims[(k + 2) % 4], doors[k % 4], (0.55, 0.24, 0.18) if k % 2 else (0.25, 0.28, 0.36), rng)
        p = Parts()
        fence = K.flat((0.96, 0.96, 0.94))
        for k in range(-3, 7):
            for s in (-1, 1):
                y = k * 12 + 6
                round_tree(K, p, s * 8.6, y + rng.uniform(-0.6, 0.6), rng.uniform(0.85, 1.1), rng)
                pine(K, p, s * rng.uniform(17, 20), y + rng.uniform(-3, 3), rng.uniform(1.2, 1.9))
                pine(K, p, s * rng.uniform(22, 30), y + rng.uniform(-5, 5), rng.uniform(1.4, 2.2))
                for j in range(-2, 3):
                    p.box((s * 6.0, y + j * 0.9, 0.5), (0.1, 0.62, 0.12), fence)
                    for q in (-0.22, 0.22):
                        p.box((s * 5.95, y + j * 0.9 + q, 0.5), (0.08, 0.26, 0.95), fence)
        for _ in range(26):
            pine(K, p, rng.uniform(-60, 60), rng.uniform(95, 130), rng.uniform(1.6, 3))
        p.build("Trees")
        for i, (x, y, r, c) in enumerate(((2.1, 16, 180, (0.85, 0.15, 0.15)), (-2.1, 47, 0, (0.15, 0.35, 0.85)), (2.1, 62, 180, (0.95, 0.75, 0.15)), (-2.1, -22, 0, (0.2, 0.6, 0.35)))):
            car(K, f"Car{i}", (x, y, 0), r, c, "Parked")
        for i, (x, y) in enumerate(LAMPS):
            lamp_post(K, f"Lamp{i}", (x, y, 0.1), "Lamp")
            h = disc(f"LampHalo{i}", K.halo(f"LampHalo{i}"), 1.1)
            h.location = (x, y, 4.45)
            self.halos.append(h)
        self.places["town"] = Place((3.8, -4.6, 0.12), 0, 9, 14, -1, [((-1.5, -27, 15), (-0.3, -20, 13.5), (0.8, 22, 0.5), 30), ((1.4, -13, 1.7), (1.9, -11.4, 1.9), (4.8, 2, 3.0), 28)])
        self.places["home"] = Place((6.5, 1.4, 0.12), -90, 5.6, 2.4, 0, [((-3.6, -3.4, 1.8), (-2.6, -2.6, 1.9), (9.2, 0.4, 3.3), 27), ((2.6, 3.6, 1.4), (3.3, 3.0, 1.45), (8.8, 1.2, 1.8), 30)])

    def _woods(self):
        K, r = self.K, random.Random(5)
        p = Parts()
        p.box((0, 0, -0.25), (160, 160, 0.5), K.flat((0.16, 0.34, 0.17), 0.95, "noise", 0.9, 0.5))
        for _ in range(250):
            x, y = r.uniform(-34, 34), r.uniform(-34, 44)
            if abs(x) > 2.8 + 0.05 * abs(y):
                pine(K, p, x, y, r.uniform(1.3, 2.4), 0.9)
        for _ in range(40):
            x, y = r.uniform(-9, 9), r.uniform(-24, 30)
            if abs(x) > 1.9:
                p.ball((x, y, 0.05), r.uniform(0.2, 0.55), K.flat((0.42, 0.44, 0.48), 0.95), (1, 1.2, 0.7), sub=2)
        p.build("Woods")
        self.places["woods"] = Place((0, 2, 0), 0, 9, 14, 0, [((0.9, -10, 2.2), (0.5, -8.4, 2.2), (0, 8, 3.0), 27), ((-0.8, -3, 0.8), (-0.6, -2, 0.9), (0.3, 10, 4.2), 25)])

    def _bedroom(self):
        K = self.K
        p = Parts()
        wall, white, wood = K.flat((0.36, 0.50, 0.72), 0.9), K.flat((0.96, 0.96, 0.95)), K.flat((0.62, 0.42, 0.25), 0.5)
        p.box((0, 0, -0.1), (5.2, 6, 0.2), K.flat((0.52, 0.34, 0.21), 0.6)).box((0, 3.05, 1.6), (5.4, 0.1, 3.4), wall).box((2.65, 0, 1.6), (0.1, 6, 3.4), wall)
        p.box((0, 0, 3.3), (5.4, 6.2, 0.1), K.flat((0.85, 0.87, 0.9)))
        p.box((-2.65, -1.95, 1.6), (0.1, 2.1, 3.4), wall).box((-2.65, 1.98, 1.6), (0.1, 2.16, 3.4), wall)
        p.box((-2.65, 0, 0.5), (0.1, 1.8, 1.0), wall).box((-2.65, 0, 3.0), (0.1, 1.8, 0.6), wall)
        for y in (-0.93, 0.93, 0):
            p.box((-2.6, y, 1.85), (0.14, 0.09 if y else 0.05, 1.8), white)
        for z, h in ((0.98, 0.12), (2.72, 0.1), (1.85, 0.05)):
            p.box((-2.58, 0, z), (0.22 if h > 0.06 else 0.12, 1.95, h), white)
        for y in (-1.2, 1.2):
            p.box((-2.5, y, 1.9), (0.1, 0.42, 2.1), K.flat((0.95, 0.75, 0.25), 0.9))
        for k in range(9):
            p.box((0, -2.7 + k * 0.67, 0.005), (5.2, 0.02, 0.01), K.flat((0.3, 0.18, 0.1)))
        p.cyl((-0.7, -0.4, 0.015), 1.25, 0.03, K.flat((0.85, 0.30, 0.25), 0.95), seg=32).cyl((-0.7, -0.4, 0.02), 0.85, 0.03, K.flat((0.95, 0.90, 0.80), 0.95), seg=32)
        p.box((1.4, 1.9, 0.3), (2.2, 1.5, 0.35), wood, bevel=0.03).box((2.5, 1.9, 0.7), (0.12, 1.6, 1.3), wood, bevel=0.03)
        p.box((1.4, 1.9, 0.55), (2.1, 1.4, 0.25), white, bevel=0.06).box((2.15, 1.9, 0.73), (0.5, 1.0, 0.18), white, bevel=0.07)
        p.box((0.95, 1.9, 0.86), (1.55, 1.5, 0.48), K.flat((0.20, 0.45, 0.85), 0.9), bevel=0.1)
        p.box((-1.4, 2.7, 0.45), (0.9, 0.6, 0.9), wood, bevel=0.02)
        for k, c in enumerate(((0.8, 0.2, 0.2), (0.2, 0.5, 0.8), (0.95, 0.75, 0.2), (0.3, 0.65, 0.35))):
            p.box((-1.7 + k * 0.1, 2.75, 1.05), (0.08, 0.3, 0.32), K.flat(c))
        for y, z, c in ((1.2, 2.2, (0.95, 0.8, 0.3)), (-1.4, 2.0, (0.9, 0.4, 0.4))):
            p.box((2.58, y, z), (0.04, 0.7, 0.9), white).box((2.555, y, z), (0.03, 0.58, 0.78), K.flat(c))
        p.build("Room")
        p = Parts()
        p.box((-14, 0, -2.4), (22, 60, 0.3), self.grass)
        p.build("RoomGround")
        house(K, "RoomHouse", (-17, 1.5, -2.2), 90, (0.93, 0.78, 0.45), (0.16, 0.36, 0.62), (0.8, 0.15, 0.15), (0.3, 0.3, 0.38), self.rng)
        self.places["bedroom"] = Place((-0.7, -0.3, 0.03), 0, 4.4, 1.2, 0, [((1.5, -3.2, 1.7), (1.2, -2.9, 1.65), (-0.9, 1.2, 1.2), 24), ((1.5, -1.6, 1.6), (1.2, -1.5, 1.6), (-2.6, 0.2, 1.7), 28)])

    def _library(self, name):
        before = set(bpy.data.objects)
        kit = S.Kit(random.Random(7))
        loc = L.LOCATIONS[name](kit, False)
        x, y, _ = loc.spots[0]
        new = [o for o in bpy.data.objects if o not in before]
        window = self.K.glow("Window", (0.55, 0.68, 0.82), 0.45)
        for o in new:
            if o.name.startswith("WindowGlass"):
                o.material_slots[0].material = window
        pos, lens = Vector(loc.camera["pos"]), loc.camera["lens"]
        look = Vector((loc.focus.x, loc.focus.y, 1.15))
        reach = 8.0 if name == "park" else max(2.6, y - pos.y)
        near = pos.lerp(look, 0.12)
        side = Vector((-pos.x * 0.8, pos.y, pos.z))
        self.blocking[name] = self._in_the_way(new, x, y, reach) if name not in ("park", "shop") else []  # shop: they stand in a clear aisle
        self.places[name] = Place((x, y, 0.03), 0, reach, 12 if name == "park" else 2.0, 0, [(pos, near, look, lens), (side, side.lerp(look, 0.12), look, lens)])

    @staticmethod
    def _in_the_way(objs, x, y, reach):
        """Whole pieces of furniture standing between the characters and the camera."""
        bpy.context.view_layer.update()

        def family(o):
            while o.parent:
                o = o.parent
            return o
        hit = set()
        for o in objs:
            if o.type != "MESH":
                continue
            c = [o.matrix_world @ Vector(v) for v in o.bound_box]
            lo, hi = [min(v[i] for v in c) for i in range(3)], [max(v[i] for v in c) for i in range(3)]
            if max(hi[i] - lo[i] for i in range(3)) < 3 and hi[2] > 0.25 and lo[2] < 1.9 and lo[0] < x + 1.1 and hi[0] > x - 1.1 and lo[1] < y + 0.35 and hi[1] > y - reach - 0.5:
                hit.add(family(o))
        return [o for o in objs if family(o) in hit]

    # ------------------------------------------------------------ sky and weather
    def _sky(self):
        scene = bpy.context.scene
        world = scene.world or bpy.data.worlds.new("W")
        scene.world = world
        world.use_nodes = True
        nt = world.node_tree
        nt.nodes.clear()
        co, sep, ramp, mix, seen, amb, path, ms, out = (nt.nodes.new("ShaderNode" + n) for n in ("TexCoord", "SeparateXYZ", "MapRange", "Mix", "Background", "Background", "LightPath", "MixShader", "OutputWorld"))
        mix.data_type = "RGBA"
        ramp.inputs[2].default_value = 0.42
        for a, b in ((co.outputs["Generated"], sep.inputs[0]), (sep.outputs[2], ramp.inputs[0]), (ramp.outputs[0], mix.inputs["Factor"]), (mix.outputs[2], seen.inputs[0]),
                     (path.outputs["Is Camera Ray"], ms.inputs[0]), (amb.outputs[0], ms.inputs[1]), (seen.outputs[0], ms.inputs[2]), (ms.outputs[0], out.inputs[0])):
            nt.links.new(a, b)
        self.sky_mix, self.ambient = mix, amb
        self.sun = light("Sun", "SUN", 1.0)

    def _fall(self, kind, count):
        r = random.Random(3)
        p = Parts()
        m = self.K.glow(kind, (0.7, 0.82, 1.0) if kind == "Rain" else (1, 1, 1), 0.5 if kind == "Rain" else 0.9)
        for _ in range(count):
            at = (r.uniform(-7, 7), r.uniform(-7, 7), r.uniform(0, 8))
            if kind == "Rain":
                p.box(at, (0.007, 0.007, r.uniform(0.3, 0.6)), m)
            else:
                p.ball(at, r.uniform(0.016, 0.034), m, sub=1)
        first = p.build(kind + "A")
        both = [first, link(bpy.data.objects.new(kind + "B", first.data))]
        for o in both:
            o.visible_shadow = o.visible_diffuse = o.visible_glossy = False
        return both

    # ------------------------------------------------------------ per frame
    def use(self, place, time, people=True):
        """Show one place in one light. Call first for every frame. people: keep the space before them clear."""
        shown = "town" if place == "home" else place
        falling = place not in INDOOR and time
        if (shown, people) != self.shown:
            self.shown = (shown, people)
            away = set(self.blocking.get(shown, [])) if people else set()
            for name, objs in self.sets.items():
                for o in objs:
                    hide(o, name != shown or o in away)
        for objs, on in ((self.street, time in DARK and shown == "town"), (self.rain, falling == "storm"), (self.snow, falling == "snow"), ((self.key, self.magic, self.magic_halo), False)):
            if not on:
                for o in objs:
                    hide(o, True)
        indoor = place in INDOOR
        top, low, amb, power, (tilt, turn), sun_col, sun_power, fog, density = SKIES[time]
        self.sky_mix.inputs[6].default_value, self.sky_mix.inputs[7].default_value = (*lin(low), 1), (*lin(top), 1)
        self.ambient.inputs[0].default_value, self.ambient.inputs[1].default_value = (*lin(amb), 1), power * (1.15 if place == "bedroom" else 0.8 if indoor else 1)
        self.sun.rotation_euler = (math.radians(tilt), 0, math.radians(turn))
        self.sun.data.color, self.sun.data.energy, self.sun.hide_render = sun_col, sun_power, False
        if place == "woods" and time == "fog":
            density *= 0.7
        self.K.set_fog(fog, 0 if indoor else density)
        lit = time in DARK
        if "Window" in self.K.mats:
            if indoor:  # seen from inside: the sky
                self.K.set_glow("Window", top if lit else low, 1.6 if lit else 0.95)
            else:
                self.K.set_glow("Window", (1.0, 0.74, 0.36) if lit else (0.55, 0.68, 0.82), 1.1 if lit else 0.45)
        if "Lamp" in self.K.mats:
            self.K.set_glow("Lamp", WARM if lit else (0.75, 0.73, 0.66), 2.4 if lit else 0.35)
            self.K.set_glow("Parked", (0.9, 0.9, 0.85), 0.5)
        for h in self.halos if self.lit != (lit, shown) else ():
            set_halo(h, WARM, 0.55 if lit and shown == "town" else 0)
        if self.lit != (lit, shown):  # material and lamp changes, only when the light changes
            self.lit = (lit, shown)
            self.relight(shown, lit)
        self.colour_grass((0.90, 0.93, 0.98) if time == "snow" else (0.24, 0.58, 0.18))
        if lit and shown == "town":
            at = Vector(self.places[place].mark[:2])
            for o, pos in zip(self.street, sorted(LAMPS, key=lambda q: (Vector(q) - at).length)):
                o.location, o.data.color, o.data.energy, _ = (*pos, 4.45), lin(WARM), 220, hide(o, False)
        return self.places[place]

    def relight(self, shown, lit):
        """Library rooms bring their own lamps, sized for daylight."""
        for o in self.sets[shown]:
            if o.type == "LIGHT":
                if "watts" not in o:
                    o["watts"] = o.data.energy
                o.data.energy = o["watts"] * (0.22 if lit else 0.36)
                o.data.color = (1.0, 0.80, 0.58) if lit else (1.0, 0.95, 0.88)

    def colour_grass(self, srgb):
        if srgb == self.grass_now:
            return
        self.grass_now = srgb
        mix = next(n for n in self.grass.node_tree.nodes if n.type == "MIX")
        c = lin(srgb)
        mix.inputs[6].default_value, mix.inputs[7].default_value = (*tuple(x * 0.65 if srgb[0] < 0.5 else x * 0.88 for x in c), 1), (*c, 1)

    def face_light(self, place, time, x, y, z):
        """Soft light on the characters; x, y, z in the place's local frame."""
        colour, watts = KEYS[time]
        if place in INDOOR:
            colour, watts = ((1, 0.84, 0.64), 120) if time in DARK else ((1, 0.95, 0.88), 150 if place == "bedroom" else 60)
        self.key.location = self.places[place].world(x, y, z)
        self.key.data.color, self.key.data.energy = lin(colour), watts
        hide(self.key, False)

    def glow(self, at, u, colour=(1.0, 0.80, 0.35), power=1.0):
        """A magical glow that grows during the shot."""
        k = min(1.0, 0.25 + u * 1.3)
        self.magic.location, self.magic.data.color, self.magic.data.energy = at, lin(colour), 260 * k * power
        hide(self.magic, False)
        self.magic_halo.location, self.magic_halo.scale = at, (1.5 + 0.7 * k,) * 3
        set_halo(self.magic_halo, colour, 0.9 * k * (0.5 + 0.5 * power))

    def weather(self, place, time, t):
        """After the camera is placed: falling rain or snow in front of it, and lightning."""
        if time == "storm":
            f = max([0.0] + [math.exp(-(t - x) * 9) * (0.6 + 0.4 * math.sin((t - x) * 60)) for x in (0.7, 0.9, 3.1) if t >= x])
            if f > 0.02:
                self.sun.data.color, self.sun.data.energy = (0.8, 0.88, 1.0), 0.3 + 5 * f
                self.ambient.inputs[1].default_value += f
        if place in INDOOR or time not in ("storm", "snow"):
            return
        objs, speed = (self.rain, 15.0) if time == "storm" else (self.snow, 1.3)
        c = self.cam.location
        fwd = self.cam.rotation_euler.to_matrix() @ Vector((0, 0, -1))
        for k, o in enumerate(objs):
            sway = 0.25 * math.sin(t * 0.9) if time == "snow" else 0
            o.location = (c.x + fwd.x * 9.5 + sway, c.y + fwd.y * 9.5, c.z - 5 + 8 * k - (t * speed) % 8)
            o.rotation_euler = (math.radians(8 if time == "storm" else 0), 0, 0)
            hide(o, False)

    def look(self, pos, at, lens):
        self.cam.location = pos
        self.cam.rotation_euler = (Vector(at) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
        self.cam.data.lens = lens
        for o in (self.magic_halo, *self.halos):
            o.rotation_euler = self.cam.rotation_euler
