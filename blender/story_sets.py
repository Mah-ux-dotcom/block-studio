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

import clip_logic as C
import set_library as S
import set_locations as L
from anim_logic import STUD
from story_body import Folk
from story_crowd import people
from story_kit import WARM, Look, Parts, car, disc, house, lamp_post, lin, link, pine, round_tree, set_halo
from story_gods import Gods
from story_logic import INDOOR, bystanders
from story_props import bell, wheel
from story_shapes import tube

PULL = 0.17  # metres the bell rope moves up and down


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
    "eerie": ((0.02, 0.05, 0.07), (0.13, 0.27, 0.20), (0.34, 0.55, 0.50), 0.85, (38, -25), (0.66, 0.95, 0.78), 2.2, (0.12, 0.24, 0.19), 0.013),
    "fog": ((0.30, 0.36, 0.48), (0.36, 0.42, 0.54), (0.48, 0.56, 0.74), 0.65, (40, 40), (0.6, 0.7, 1.0), 0.1, (0.36, 0.42, 0.54), 0.085),
    "red": ((0.20, 0.02, 0.05), (1.0, 0.30, 0.12), (0.80, 0.40, 0.42), 0.72, (56, -24), (1, 0.56, 0.36), 2.0, (0.72, 0.18, 0.11), 0.012),
    "ash": ((0.40, 0.41, 0.50), (0.95, 0.72, 0.56), (0.78, 0.78, 0.82), 0.75, (62, -34), (1.0, 0.74, 0.50), 2.6, (0.82, 0.66, 0.57), 0.016),
}
# soft light near the camera so faces read: colour, watts at about 3 m
KEYS = {"day": ((1, 0.95, 0.88), 25), "sunset": ((1, 0.85, 0.68), 50), "night": ((1, 0.86, 0.68), 210), "storm": ((0.74, 0.86, 1), 250), "snow": ((0.9, 0.95, 1), 60), "fog": ((0.78, 0.87, 1), 230), "eerie": ((0.80, 1, 0.86), 200), "red": ((1, 0.80, 0.66), 75), "ash": ((1, 0.95, 0.88), 80)}
DARK = ("night", "storm", "fog", "eerie", "red")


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


class World(Gods):
    def __init__(self, K: Look, places, seed=11, star=None):
        self.star, self.reels, self.curtains, self.cures, self.bars, self.doorway = star, [], [], [], [], []
        self.K, self.rng, self.shown, self.lit, self.grass_now = K, random.Random(seed), None, None, None
        self.sets, self.places, self.halos, self.blocking, self.horde, self.folk, self.kids, self.desks = {}, {}, [], {}, [], [], [], {}
        self.grass = K.flat((0.24, 0.58, 0.18), 0.95, "noise", 1.2, 0.35)
        self._sky()
        wanted = {"town" if p == "home" else p for p in places}
        for name in sorted(wanted):
            before = set(bpy.data.objects)
            getattr(self, "_" + name, lambda n=name: self._library(n))()
            self.sets[name] = [o for o in bpy.data.objects if o not in before]
        self._stars()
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
        self.door_colour = doors[(1 + shift) % 4]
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
        q, red = Parts(), self.K.flat(self.door_colour, 0.3)  # the front door of that house, standing open
        q.box((8.64, 1.4, 1.5), (0.06, 1.2, 2.3), self.K.glow("Doorway", (1.0, 0.62, 0.28), 0.9)).box((8.08, 2.0, 1.5), (1.15, 0.08, 2.3), red, bevel=0.02).ball((7.62, 1.92, 1.45), 0.06, self.K.flat((1, 0.8, 0.2), 0.2), sub=2)
        self.doorway.append(q.build("Doorway"))
        self.places["home"] = Place((6.5, 1.4, 0.12), -90, 5.6, 2.4, 0, [((-3.6, -3.4, 1.8), (-2.6, -2.6, 1.9), (9.2, 0.4, 3.3), 27), ((2.6, 3.6, 1.4), (3.3, 3.0, 1.45), (8.8, 1.2, 1.8), 30)])

    def _skyview(self):
        """The whole town from the air: an avenue with traffic, side streets, blocks of houses, shops, people, and the clock
        tower on the square at the end."""
        K, rng, p = self.K, random.Random(self.rng.randrange(99)), Parts()
        road, walk = K.flat((0.24, 0.27, 0.36), 0.85, "noise", 2.5, 0.25), K.flat((0.70, 0.71, 0.76), 0.9, "noise", 1.6, 0.18)
        white, yellow = K.flat((0.94, 0.94, 0.94)), K.flat((0.95, 0.8, 0.25))
        p.box((0, 60, -0.3), (520, 520, 0.5), self.grass)
        for x, w in ((0, 9.6), (-52, 6.4), (52, 6.4)):
            p.box((x, 40, 0.0), (w + 5.2, 250, 0.08), walk).box((x, 40, 0.03), (w, 250, 0.1), road)
            for k in range(-20, 40):
                p.box((x, k * 4.0, 0.09), (0.18, 1.8, 0.02), yellow)
        for y in (-8, 40, 88):
            p.box((0, y, 0.02), (230, 11.6, 0.09), walk).box((0, y, 0.05), (230, 6.4, 0.1), road)
            for s in (-1, 1):
                for i in range(6):
                    p.box((-3.9 + i * 1.55, y + s * 4.4, 0.12), (0.8, 2.0, 0.02), white)
        p.cyl((0, 128, 0.06), 19, 0.2, walk, seg=48)
        p.build("Ground")
        walls = [(0.93, 0.78, 0.45), (0.45, 0.62, 0.78), (0.86, 0.50, 0.45), (0.92, 0.90, 0.84), (0.50, 0.68, 0.52), (0.72, 0.58, 0.80), (0.95, 0.66, 0.42)]
        roofs = [(0.62, 0.22, 0.17), (0.27, 0.30, 0.40), (0.50, 0.26, 0.20), (0.22, 0.42, 0.44)]
        kinds = [house(K, f"SkyHouse{i}", (0, 0, -60), 0, w, (0.92, 0.92, 0.9) if i % 2 else (0.16, 0.36, 0.62), ((0.15, 0.30, 0.85), (0.8, 0.15, 0.15), (0.10, 0.50, 0.42))[i % 3], roofs[i % 4], rng) for i, w in enumerate(walls)]

        def copy(o, at, turn, k=1.0):
            c = link(bpy.data.objects.new(o.name, o.data))
            c.location, c.rotation_euler, c.scale = at, (0, 0, math.radians(turn)), (k, k, k)
            return c
        shops = [self._corner_shop(f"SkyShop{i}", c, a) for i, (c, a) in enumerate((((0.72, 0.30, 0.24), (0.12, 0.52, 0.30)), ((0.90, 0.84, 0.70), (0.85, 0.20, 0.18)), ((0.42, 0.55, 0.72), (0.95, 0.70, 0.15))))]
        n = 0
        for x, turn in ((14.2, -90), (-14.2, 90), (39, 90), (-39, -90), (64.5, -90), (-64.5, 90), (90, 90), (-90, -90)):
            for y in [-46, -34, -22, *range(4, 34, 12), *range(52, 82, 12), *range(100, 125, 12)]:
                n += 1
                if abs(x) < 20 and y in (4, 28, 52):
                    copy(shops[n % 3], (x, y, 0), turn)
                elif not (abs(x) < 20 and y > 99):
                    copy(kinds[(n * 3 + rng.randrange(3)) % 7], (x, y + rng.uniform(-0.6, 0.6), 0), turn)
        q = Parts()
        round_tree(K, q, 0, 0, 1.0, rng)
        tree = q.build("SkyTree", (0, 0, -60))
        q = Parts()
        pine(K, q, 0, 0, 1.0)
        fir = q.build("SkyPine", (0, 0, -60))
        for x in (7.9, -7.9, 26, -26, 47, -47, 77, -77):
            for y in range(-50, 124, 12):
                if min(abs(y - c) for c in (-8, 40, 88)) > 6.5:
                    copy(tree, (x + rng.uniform(-0.3, 0.3) * (abs(x) > 8), y + 6 if abs(x) > 8 else y - 2 if min(abs(y - 2 - c) for c in (-8, 40, 88)) > 6.5 else y, 0), rng.uniform(0, 360), rng.uniform(0.7, 0.95) if abs(x) < 8 else rng.uniform(0.9, 1.4))
        for _ in range(230):
            y = rng.uniform(-60, 230)
            x = rng.uniform(-170, 170) if y > 152 else rng.choice((-1, 1)) * rng.uniform(102, 170)
            copy(fir, (x, y, 0), rng.uniform(0, 360), rng.uniform(1.7, 3.2))
        lamp = lamp_post(K, "SkyLamp", (0, 0, -60), "Lamp")
        for y in range(-44, 120, 16):
            for s in (-1, 1):
                if min(abs(y + 4 * s - c) for c in (-8, 40, 88)) > 6:
                    copy(lamp or bpy.data.objects["SkyLamp"], (s * 5.9, y + 4 * s, 0.1), 0)
        # the clock tower on the square
        stone, trim, p = K.flat((0.58, 0.55, 0.56), 0.9, "brick", 0.8), K.flat((0.74, 0.71, 0.68), 0.8), Parts()
        p.box((0, 128, 11), (8, 8, 22), stone).box((0, 128, 0.8), (9.4, 9.4, 1.6), trim).box((0, 128, 22.3), (9.4, 9.4, 0.7), trim).box((0, 128, 14.5), (8.5, 8.5, 0.5), trim)
        for sx in (-1, 1):
            for sy in (-1, 1):
                p.box((sx * 3.4, 128 + sy * 3.4, 25.2), (1.3, 1.3, 5.6), stone)
        p.box((0, 128, 28.1), (9.4, 9.4, 0.7), trim).cyl((0, 128, 32), 7.0, 7.2, K.flat((0.42, 0.18, 0.20), 0.8), (0, 0, 45), r2=0.08, seg=4)
        self._clock(p, (0, 123.9, 18.4), 2.7)
        p.build("SkyTower")
        self._bell_mesh("SkyBell", 2.1).location = (0, 128, 27.6)
        # traffic: [object, lane x or None, street y or None, direction, speed, start]
        paints = ((0.85, 0.15, 0.15), (0.15, 0.35, 0.85), (0.95, 0.75, 0.15), (0.2, 0.6, 0.35), (0.92, 0.92, 0.94), (0.55, 0.25, 0.65), (0.95, 0.50, 0.15))
        models = [car(K, f"SkyCar{i}", (0, 0, -60), 0, c, "Parked") for i, c in enumerate(paints)] + [self._bus("SkyBus")]
        self.traffic = []
        for lane, way in ((2.4, 1), (-2.4, -1)):  # they drive on the right
            at = -58.0 + (4 if way > 0 else 0)
            while at < 112:
                i = 7 if len(self.traffic) in (3, 15) else rng.randrange(7)
                self.traffic.append((copy(models[i], (0, 0, 0), 180 if way > 0 else 0), lane, None, way, 6.6 if way > 0 else 7.4, at))
                at += rng.uniform(7.5, 11.5) + (4 if i == 7 else 0)
        for x in (52, -52):
            for k in range(5):
                self.traffic.append((copy(models[rng.randrange(7)], (0, 0, 0), 180 if k % 2 else 0), x + (1.6 if k % 2 else -1.6), None, 1 if k % 2 else -1, 7.0, -50 + k * 34 + rng.uniform(-6, 6)))
        self.places["skyview"] = Place((0, 0, 0), 0, 9, 0, 0, [
            ((-3.2, -62, 29), (-1.6, -47, 25.5), (0.6, 34, -1.0), 27),
            ((26, -30, 21), (19, -20, 19), (-5, 46, 0), 27),
            ((-1.2, -36, 11.5), (0.2, -20, 10.5), (0.4, 60, 6.5), 28)])

    def live(self, t):
        """Traffic and people of the town from above, t seconds in. Returns where the people are."""
        for o, lane, _, way, speed, start in self.traffic:
            o.location = (lane, -60 + (start + 60 + way * speed * t) % 178, 0.08)
        out, r = [], random.Random(8)
        for k in range(110):
            s, way, speed = r.choice((-1, 1)), r.choice((-1, 1)), 1.3
            x = s * (r.uniform(6.6, 7.3) if k % 5 else r.uniform(9, 11))
            out.append((x, -50 + (r.uniform(0, 150) + way * speed * t) % 150, 0.1, 180 if way > 0 else 0))
        return out

    def _corner_shop(self, name, wall, awning):
        K, p = self.K, Parts()
        white, cloth = K.flat((0.95, 0.95, 0.93)), K.flat(awning)
        p.box((0, 0, 2.6), (9, 7, 5.2), K.flat(wall, 0.85, "brick", 1.6)).box((0, 0, 5.3), (9.5, 7.5, 0.35), K.flat((0.60, 0.61, 0.65), 0.9)).box((2.4, 1.4, 6.0), (1.6, 1.4, 1.2), K.flat((0.6, 0.62, 0.66)))
        p.box((-1.2, -3.5, 1.7), (5.2, 0.16, 2.3), K.glow("Window", (0.55, 0.66, 0.78), 0.5)).box((3.0, -3.5, 1.4), (1.4, 0.16, 2.6), cloth)
        for i in range(9):
            p.box((-4.0 + i, -4.3, 3.25), (1.0, 1.9, 0.12), cloth if i % 2 else white, (24, 0, 0))
        p.box((0, -3.6, 4.5), (4.6, 0.2, 0.8), cloth)
        return p.build(name, (0, 0, -60))

    def _bus(self, name):
        K, p = self.K, Parts()
        y, black, glass = K.flat((0.98, 0.72, 0.08), 0.35), K.flat((0.06, 0.06, 0.07), 0.6), K.flat((0.16, 0.2, 0.26), 0.1)
        p.box((0, 0.6, 1.75), (2.4, 8.0, 2.5), y, bevel=0.15).box((0, -4.1, 1.15), (2.2, 1.7, 1.2), y, bevel=0.12).box((0, 0.6, 3.02), (2.1, 7.6, 0.12), K.flat((0.95, 0.95, 0.93)))
        p.box((0, -3.44, 2.2), (2.0, 0.1, 0.9), glass)
        for s in (-1, 1):
            p.box((s * 1.2, 0.6, 1.2), (0.06, 7.9, 0.14), black)
            for k in range(6):
                p.box((s * 1.2, -2.5 + k * 1.2, 2.2), (0.06, 0.9, 0.75), glass)
            for q in (-3.6, 3.0):
                p.cyl((s * 1.05, q, 0.5), 0.5, 0.35, black, (0, 90, 0))
        return p.build(name, (0, 0, -60))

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

    def _stars(self):
        """Stars and a moon that travel with the camera."""
        r, p = random.Random(9), Parts()
        m = self.K.glow("Star", (0.95, 0.97, 1.0), 1.6)
        for _ in range(260):
            a, up = r.uniform(0, math.tau), r.uniform(0.08, 1.35)
            p.ball((90 * math.cos(up) * math.cos(a), 90 * math.cos(up) * math.sin(a), 90 * math.sin(up)), r.uniform(0.10, 0.26), m, sub=1)
        p.ball((-26, 80, 40), 5.0, self.K.glow("Moon", (0.98, 0.96, 0.84), 1.15), sub=4)
        self.stars = p.build("Stars")
        self.stars.visible_shadow = self.stars.visible_diffuse = self.stars.visible_glossy = False
        self.stars.hide_render = True
        p, m = Parts(), self.K.glow("Cloud", (1, 1, 1), 0.95)
        for k in range(15):
            a, up, wide = k / 15 * math.tau + r.uniform(-0.12, 0.12), r.uniform(0.17, 0.62), r.uniform(0.75, 1.35)
            at, along = Vector((math.cos(up) * math.cos(a), math.cos(up) * math.sin(a), math.sin(up))) * 88, Vector((-math.sin(a), math.cos(a), 0))
            for j in range(9):
                x = r.uniform(-1, 1)
                p.ball(at + along * x * 8.5 * wide + Vector((0, 0, r.uniform(0, 1.5) * (1 - abs(x)))), 1, m, tuple(q * wide * (1.25 - 0.75 * abs(x)) for q in (2.6, 2.6, 1.25)), 3)
        self.clouds = p.build("Clouds")
        self.clouds.visible_shadow = self.clouds.visible_diffuse = self.clouds.visible_glossy = False
        self.clouds.hide_render = True

    def make_people(self, count, kids=0):
        """Bystanders: a town of different people, used again and again in a big crowd. kids: pupils for the school."""
        if count:
            self.folk = self._pool(people(self.K, min(count, 40)), count)
        if kids:
            self.kids = self._pool(people(self.K, kids, 57, ages=("kid", "teen", "kid")), kids)

    def make_horde(self, count):
        """Crowd of zombies who were all somebody else once; copies share their meshes, so hundreds cost little."""
        self.horde += self._pool(people(self.K, min(count, 16), 33, True), count - len(self.horde))

    @staticmethod
    def _pool(kinds, count):
        """[(somebody, luck)]"""
        out, r, order = [], random.Random(21), []
        while len(out) < count:
            if not order:  # everybody once, then again in another order
                order = list(kinds)
                r.shuffle(order) if out else None
            meshes, (wide, tall), habit = order.pop()
            k = r.uniform(0.95, 1.04)
            f = Folk(f"Folk{len(out)}", meshes, (k * wide, k * tall), r.random())
            f.habit = habit
            out.append((f, f.luck))
        return out

    def crowd(self, spots, t, lift, who=None, bow=0.0, speed=0.0):
        """Many people at once. spots: [(x, y, z, heading)]; lift 0 = heads hanging, 1 = heads up and staring; speed: they walk."""
        who = self.horde if who is None else who
        for (f, luck), (x, y, z, turn) in zip(who, spots):
            up = max(0.0, min(1.0, lift * 1.7 - luck * 0.7))
            pace = speed[0] if isinstance(speed, tuple) else speed
            if who is self.horde:
                pose = C.walk((t / 1.6 + luck * 7) % 1) if pace else C.idle((t / 2.4 + luck) % 1)
                pose.update({s + b: v for k, s in enumerate(("Left", "Right")) for b, v in (("UpperArm", C.limb(s, 72 + 14 * luck * k + 7 * math.sin(t * 1.9 + k * 2 + luck * 9), 3)), ("LowerArm", C.elbow(12)))})
                lean = (4 + 3 * math.sin(t * 1.3 + luck * 7), 4 * math.sin(t * 2.1 + luck * 20))
            else:
                pose = C.walk((t * pace / (1.25 * f.size) + luck) % 1) if pace else C.idle((t / 2.8 + luck) % 1)
                lean = (bow, 0)
            f.at(x, y, z, turn + (14 * (luck - 0.5) if not pace else 0), pose, (38 - 42 * up if lift < 0.6 else 0, (luck - 0.5) * 34), lean)
        for f, _ in who[len(spots):]:
            f.show(False)

    def _skyline(self, y0, y1, base, seed):
        """Far houses and flats with lit windows, for places high up."""
        r, p = random.Random(seed), Parts()
        glass = self.K.glow("Window", (1, 0.74, 0.36), 1.0)
        for i in range(34):
            x, y, w, h = -52 + i * 3.2 + r.uniform(-1, 1), r.uniform(y0, y1), r.uniform(3.5, 6), r.uniform(5, 13)
            c = r.choice(((0.42, 0.33, 0.40), (0.34, 0.38, 0.52), (0.50, 0.38, 0.34), (0.36, 0.44, 0.46)))
            p.box((x, y, base + h / 2), (w, 5, h), self.K.flat(c, 0.9)).prism((x, y, base + h), (w + 0.5, 5.4, 1.6), self.K.flat((0.30, 0.18, 0.20), 0.9))
            for a in range(int(w // 1.3)):
                for b in range(int(h // 1.9)):
                    if r.random() < 0.55:
                        p.box((x - w / 2 + 0.8 + a * 1.25, y - 2.52, base + 1.2 + b * 1.9), (0.6, 0.06, 0.85), glass)
        p.build("Skyline")

    def _clock(self, p, at, r):
        """Clock face on local -Y showing six o'clock."""
        x, y, z = at
        p.cyl((x, y, z), r * 1.12, 0.2, self.K.flat((0.75, 0.56, 0.2), 0.3), (90, 0, 0), seg=40).cyl((x, y - 0.08, z), r, 0.14, self.K.glow("Clock", (1.0, 0.93, 0.72), 0.9), (90, 0, 0), seg=40)
        ink = self.K.flat((0.08, 0.07, 0.08), 0.5)
        for k in range(12):
            a = k * math.tau / 12
            p.box((x + math.sin(a) * r * 0.82, y - 0.17, z + math.cos(a) * r * 0.82), (r * 0.07, 0.03, r * (0.22 if k % 3 == 0 else 0.12)), ink, (0, math.degrees(a), 0))
        p.box((x, y - 0.19, z + r * 0.36), (r * 0.08, 0.03, r * 0.8), ink).box((x, y - 0.19, z - r * 0.25), (r * 0.12, 0.03, r * 0.56), ink).cyl((x, y - 0.2, z), r * 0.1, 0.05, ink, (90, 0, 0))

    def _bell_mesh(self, name, k):
        """A bell hanging from its beam, clapper included."""
        p, clapper = bell(self.K, k)
        c, o = clapper.build(name + "Clapper"), p.build(name)
        c.parent = o
        return o

    def _tower(self):
        K, rng, p = self.K, self.rng, Parts()
        stone, trim = K.flat((0.58, 0.55, 0.56), 0.9, "brick", 1.3), K.flat((0.74, 0.71, 0.68), 0.8)
        p.box((0, 30, -0.3), (220, 220, 0.6), self.grass).box((0, -6, 0.0), (4.2, 26, 0.06), K.flat((0.66, 0.62, 0.58), 0.95, "brick", 1.0))
        p.box((0, 9, 5.5), (5, 5, 11), stone).box((0, 9, 0.4), (5.6, 5.6, 0.8), trim).box((0, 9, 11.1), (5.7, 5.7, 0.4), trim).box((0, 9, 7.2), (5.3, 5.3, 0.25), trim)
        for sx in (-1, 1):
            for sy in (-1, 1):
                p.box((sx * 2.1, 9 + sy * 2.1, 12.7), (0.8, 0.8, 3.0), stone)
        p.box((0, 9, 14.3), (5.7, 5.7, 0.4), trim).cyl((0, 9, 16.3), 4.1, 3.6, K.flat((0.42, 0.18, 0.20), 0.8), (0, 0, 45), r2=0.05, seg=4)
        p.box((0, 6.42, 1.7), (1.7, 0.2, 2.6), trim).box((0, 6.36, 1.6), (1.35, 0.2, 2.35), K.flat((0.36, 0.22, 0.14), 0.7, "planks", 2))
        self._clock(p, (0, 6.42, 9.2), 1.45)
        p.build("Tower")
        b = self._bell_mesh("TowerBell", 1.15)
        b.location = (0, 9, 14.0)
        for i, (x, y, turn) in enumerate(((-13, 6, 35), (13.5, 8, -35), (-16, 22, 30), (17, 24, -30))):
            house(K, f"TownHouse{i}", (x, y, 0), turn, ((0.93, 0.78, 0.45), (0.45, 0.62, 0.78), (0.86, 0.5, 0.45), (0.5, 0.68, 0.52))[i], (0.92, 0.92, 0.9), (0.15, 0.3, 0.85), (0.35, 0.25, 0.3), rng)
        t = Parts()
        for x, y in ((-6, 9), (6.2, 10), (-8, 16), (8.5, 17), (-5, -7), (5.6, -9)):
            round_tree(K, t, x, y, rng.uniform(0.9, 1.15), rng)
        for _ in range(40):
            pine(K, t, rng.uniform(-50, 50), rng.uniform(34, 70), rng.uniform(1.5, 2.8))
        t.build("Trees")
        self.places["to_tower"] = Place((0, -7, 0.03), 180, 8, 14, 0, [])
        self.places["tower"] = Place((0, -1, 0.03), 0, 8, 14, 0, [((1.6, -11, 1.3), (1.1, -9.2, 1.5), (0, 9, 7.6), 25), ((0.7, -2.6, 7.4), (0.35, -0.6, 8.4), (0, 6.4, 9.2), 33)])

    def _belfry(self):
        """The bell in its timber frame: the rope runs from the big wheel over a pulley and down to the ringer."""
        K, p = self.K, Parts()
        stone, wood, iron = K.flat((0.58, 0.55, 0.56), 0.9, "brick", 1.3), K.flat((0.45, 0.30, 0.19), 0.7, "planks", 1.4), K.flat((0.17, 0.17, 0.20), 0.45)
        p.box((0, 0, -0.15), (7.4, 7.4, 0.3), wood)
        for sx in (-1, 1):
            p.box((sx * 3.3, 3.3, 2.9), (0.9, 0.9, 6.1), stone).box((sx * 3.5, 0, 0.35), (0.4, 7, 0.7), stone)
        p.box((0, 3.5, 0.35), (7, 0.4, 0.7), stone).box((0, 0, 6.15), (8, 8, 0.4), wood)
        for y in (-0.85, 3.3):
            p.box((0, y, 5.82), (7.6, 0.3, 0.36), wood)
        by, bz, k, wx, wr = 1.7, 4.5, 1.5, 1.42, 0.92  # bell, wheel
        for sx in (-1, 1):  # the frame it swings in: two beams on posts, with braces
            x = sx * 1.98
            p.box((x, 1.7, bz - 0.24), (0.24, 3.6, 0.26), wood, bevel=0.02).box((x, 1.7, bz - 0.07), (0.20, 0.34, 0.10), iron, bevel=0.02)
            for y in (0.0, 3.4):
                p.box((x, y, 5.05), (0.22, 0.22, 1.9), wood, bevel=0.02)
            for y, a in ((0.42, -40), (2.98, 40)):
                p.box((x, y, 4.72), (0.12, 0.12, 0.95), wood, (a, 0, 0))
        self.rope_at = rx, ry = 0.46, -0.85
        top = bz + wr
        p.box((rx, ry, top + 0.12), (0.05, 0.12, 0.40), iron)
        for dx in (-0.05, 0.05):
            p.cyl((rx + dx, ry + 0.09, top - 0.09), 0.14, 0.02, wood, (0, 90, 0), seg=28)
        p.cyl((rx, ry + 0.09, top - 0.09), 0.10, 0.10, iron, (0, 90, 0), seg=24).cyl((rx, ry + 0.09, top - 0.09), 0.025, 0.22, iron, (0, 90, 0), seg=12)
        hemp = K.flat((0.86, 0.76, 0.56), 0.95)
        tube(p, [(wx, by, top), (wx + (rx - wx) * 0.5, by + (ry + 0.09 - by) * 0.5, top - 0.02), (rx, ry + 0.09, top + 0.02), (rx, ry + 0.03, top + 0.0), (rx, ry, top - 0.10)], 0.032, hemp, 10)
        p.build("Belfry")
        self.bell = self._bell_mesh("Bell", k)
        self.bell.location = (0, by, bz)
        q = Parts()
        wheel(q, K, wx, wr)
        w = q.build("BellWheel")
        w.parent = self.bell
        self.clapper = next(c for c in self.bell.children if "Clapper" in c.name)
        cut = self.rope_cut = 0.95
        q = Parts()
        q.cyl((0, 0, (cut + top) / 2), 0.032, top - cut, hemp, seg=12)
        self.ropetop = q.build("RopeTop", (rx, ry, 0))
        q = Parts()  # the woolly grip that every bell rope has: the only part whose movement shows
        colours = [K.flat(c, 0.95) for c in ((0.80, 0.14, 0.16), (0.95, 0.94, 0.90), (0.16, 0.30, 0.70))]
        for i in range(12):
            q.cyl((0, 0, 1.36 + 0.055 * i), 0.052 - 0.012 * (i in (0, 11)), 0.056, colours[i % 3], seg=14)
        self.sally = q.build("Sally", (rx, ry, 0))
        q = Parts()
        tube(q, [(0, 0, cut), (0.004, 0, 0.7), (0, 0, 0.30), (0.03, -0.01, 0.09), (0.15, -0.05, 0.035), (0.26, 0.03, 0.03), (0.20, 0.15, 0.03), (0.06, 0.13, 0.03)], 0.032, hemp, 10)
        self.ropeend = q.build("RopeEnd", (rx, ry, 0))
        o = light("BellLight", "POINT", 0.3)
        o.location, o.data.energy, o.data.color = (-1.7, -1.6, 1.4), 650, (1.0, 0.80, 0.55)
        self._skyline(26, 60, -13, 4)
        self.places["belfry"] = Place((0, -0.35, 0.0), 0, 5.4, 0, 0, [((1.5, -4.4, 0.9), (0.9, -3.8, 1.1), (0.2, 1.4, 3.5), 24), ((-1.6, -3.6, 1.6), (-1.2, -2.9, 1.8), (0.2, 1.5, 3.7), 27)])

    def ring(self, action, t, u):
        """Move the bell, its wheel and its rope for this moment."""
        if "belfry" not in self.sets:
            return
        k = {"ring": 24.0}.get(action, 1.5)
        self.bell.rotation_euler = (math.radians(k * math.sin(t * 6.6)), 0, 0)
        self.clapper.rotation_euler = (math.radians(-k * 0.75 * math.sin(t * 6.6 - 0.9)), 0, 0)
        self.sally.location.z = -PULL * math.sin(t * 6.6) if action == "ring" else 0.0
        fallen = max(0.0, u - 0.42) if action == "cut" else 0.0
        up = min(0.45, fallen * 4)  # the cut rope jumps up
        self.ropetop.scale.z = 1 - up / (5.42 - self.rope_cut)
        self.ropetop.location.z = 5.42 * (1 - self.ropetop.scale.z)
        if action == "cut":
            self.sally.location.z = up
        self.ropeend.location.z = -0.02 * min(1.0, 14 * fallen ** 2)
        self.ropeend.rotation_euler = (math.radians(min(84, 900 * fallen ** 2)), 0, math.radians(35 * min(1.0, 30 * fallen)))

    def _rooftop(self):
        K, p = self.K, Parts()
        brick, cap = K.flat((0.55, 0.30, 0.25), 0.9, "brick", 1.6), K.flat((0.78, 0.76, 0.74), 0.8)
        p.box((0, 0, -0.2), (13, 11, 0.4), K.flat((0.36, 0.38, 0.45), 0.95, "noise", 2, 0.25)).box((0, 5.4, 0.4), (13, 0.35, 0.9), brick).box((0, 5.4, 0.9), (13.2, 0.55, 0.14), cap)
        for s in (-1, 1):
            p.box((s * 6.4, 0, 0.4), (0.35, 11, 0.9), brick).box((s * 6.4, 0, 0.9), (0.55, 11.2, 0.14), cap)
        p.box((-3.6, 3.7, 1.2), (1.3, 1.1, 2.4), brick).box((-3.6, 3.7, 2.45), (1.6, 1.4, 0.2), cap).cyl((-3.8, 3.7, 2.8), 0.2, 0.5, K.flat((0.5, 0.25, 0.2))).cyl((-3.3, 3.7, 2.8), 0.2, 0.5, K.flat((0.5, 0.25, 0.2)))
        tank = K.flat((0.55, 0.38, 0.26), 0.8, "planks", 2)
        p.cyl((4.0, 3.6, 2.6), 1.15, 1.9, tank).cyl((4.0, 3.6, 3.9), 1.3, 0.8, K.flat((0.32, 0.34, 0.40)), r2=0.05)
        for x in (3.3, 4.7):
            for y in (2.9, 4.3):
                p.box((x, y, 0.85), (0.14, 0.14, 1.7), K.flat((0.25, 0.22, 0.22)))
        iron = K.flat((0.2, 0.2, 0.24), 0.5)
        p.cyl((1.3, 5.0, 1.9), 0.04, 2.6, iron)
        for z in (2.5, 2.8, 3.1):
            p.box((1.3, 5.0, z), (1.0 - (z - 2.5), 0.05, 0.05), iron)
        # the bell tower, in the distance
        p.box((-5, 34, 0), (4.5, 4.5, 22), K.flat((0.36, 0.33, 0.40), 0.9)).cyl((-5, 34, 13), 4.0, 4, K.flat((0.26, 0.12, 0.16), 0.9), (0, 0, 45), r2=0.05, seg=4)
        self._clock(p, (-5, 31.6, 7.4), 1.5)
        p.build("Roof")
        self._skyline(18, 48, -11, 6)
        self.places["rooftop"] = Place((0, 0, 0), 0, 8, 3, 0, [((1.2, -5.4, 1.5), (0.7, -4.5, 1.7), (-0.8, 20, 3.4), 28)])

    def _wall(self):
        K, r, p = self.K, random.Random(12), Parts()
        stone, dark = K.flat((0.46, 0.46, 0.48), 0.95, "brick", 0.8), K.flat((0.30, 0.20, 0.13), 0.8, "planks", 1.2)
        p.box((0, 30, -0.3), (240, 240, 0.6), K.flat((0.20, 0.30, 0.17), 0.95, "noise", 0.8, 0.45))
        for s in (-1, 1):
            p.box((s * 26, 6, 3.5), (47, 1.5, 7), stone)
        p.box((0, 6, 6.2), (6, 1.5, 1.6), stone).box((0, 6, 2.7), (5, 0.5, 5.4), dark)
        for z in (1.0, 2.7, 4.4):
            p.box((0, 5.7, z), (5, 0.12, 0.25), K.flat((0.18, 0.18, 0.2), 0.4))
        for k in range(-26, 27):
            p.box((k * 1.8, 6, 7.35), (0.95, 1.6, 0.8), stone)
        for x in (-4, 4):
            p.cyl((x, 5.0, 2.9), 0.05, 0.9, dark, (20, 0, 0)).ball((x, 4.85, 3.45), 0.2, K.glow("Torch", (1.0, 0.55, 0.15), 5), (0.7, 0.7, 1.4), 2)
        for _ in range(70):
            x, y = r.uniform(-60, 60), r.uniform(50, 95)
            pine(K, p, x, y, r.uniform(1.6, 3.0), 0.9)
        p.build("Wall")
        for x in (-4, 4):
            o = light("TorchLight", "POINT", 0.2)
            o.location, o.data.energy, o.data.color = (x, 4.3, 3.6), 260, (1.0, 0.55, 0.22)
        self.make_horde(300)
        self.places["wall"] = Place((0, 0, 0), 0, 9, 6, 0, [((0, -1.0, 8.9), (0, 5.2, 11.0), (0, 24, 0.3), 27), ((0.3, 10.6, 1.25), (0.1, 12.6, 1.35), (0, 26, 1.75), 32)])

    def field(self):
        """Where the horde stands: a wide field outside the gate, in untidy rows."""
        r = random.Random(33)
        return [(r.uniform(-1, 1) * (3.0 + row * 1.05) + r.uniform(-0.3, 0.3), 15.2 + row * 1.5 + r.uniform(-0.5, 0.5), 0.0, 0) for row in range(24) for _ in range(6 + row)][:300]

    def _room(self, p, w, d, h, wall, floor, skirting=(0.9, 0.88, 0.84)):
        """Three walls, floor and ceiling; the camera side is open. The back wall stands at y = d."""
        K = self.K
        p.box((0, d / 2 - 2.6, -0.1), (w, d + 5.2, 0.2), floor).box((0, d + 0.06, h / 2), (w + 0.2, 0.12, h), wall).box((0, d / 2 - 2.6, h + 0.06), (w, d + 5.2, 0.12), K.flat((0.82, 0.82, 0.84)))
        for s in (-1, 1):
            p.box((s * (w / 2 + 0.06), d / 2 - 2.6, h / 2), (0.12, d + 5.2, h), wall).box((s * (w / 2 - 0.02), d / 2 - 2.6, 0.08), (0.05, d + 5.2, 0.16), K.flat(skirting))
        p.box((0, d - 0.02, 0.08), (w, 0.05, 0.16), K.flat(skirting))

    def _lamp(self, name, at, watts, colour=(1.0, 0.86, 0.66)):
        """Room lamp sized for this room (relight scales library lamps down, so allow for that)."""
        o = light(name, "POINT", 0.3)
        o.location, o.data.energy, o.data.color = at, watts, colour
        return o

    def _portraits(self):
        """The principal's office: a wall of framed top students, each labelled TEACHER."""
        K, r, p = self.K, random.Random(8), Parts()
        dark, gold = K.flat((0.33, 0.20, 0.13), 0.5, "planks", 1.4), K.flat((0.85, 0.65, 0.25), 0.3)
        self._room(p, 7.0, 2.6, 4.2, K.flat((0.20, 0.34, 0.30), 0.8), K.flat((0.36, 0.22, 0.14), 0.5, "planks", 1.2), (0.33, 0.20, 0.13))
        p.box((0, 2.55, 0.55), (7, 0.08, 1.1), dark).box((0, 2.5, 1.12), (7, 0.12, 0.07), gold)
        ink = K.flat((0.08, 0.06, 0.05), 0.6)
        skins, hairs = ((0.95, 0.78, 0.62), (0.48, 0.30, 0.20), (0.78, 0.55, 0.38), (0.35, 0.22, 0.15)), ((0.1, 0.08, 0.07), (0.4, 0.2, 0.1), (0.8, 0.6, 0.25), (0.6, 0.2, 0.1))

        def frame(x, z, k, skin, hair, shirt, back):
            y = 2.5
            p.box((x, y, z), (0.62 * k, 0.06, 0.78 * k), gold, bevel=0.012).box((x, y - 0.03, z + 0.05 * k), (0.52 * k, 0.03, 0.58 * k), K.flat(back))
            p.box((x, y - 0.06, z - 0.13 * k), (0.34 * k, 0.05, 0.2 * k), K.flat(shirt), bevel=0.01).box((x, y - 0.075, z + 0.07 * k), (0.2 * k, 0.07, 0.2 * k), K.flat(skin), bevel=0.02)
            p.box((x, y - 0.07, z + 0.18 * k), (0.23 * k, 0.09, 0.08 * k), K.flat(hair, 0.4), bevel=0.02)
            for s in (-1, 1):
                p.ball((x + s * 0.045 * k, y - 0.113, z + 0.085 * k), 0.014 * k, ink, (1, 0.4, 1.7), 2).box((x + s * 0.105 * k, y - 0.06, z + 0.09 * k), (0.03 * k, 0.09, 0.2 * k), K.flat(hair, 0.4))
            p.box((x, y - 0.115, z + 0.02 * k), (0.06 * k, 0.006, 0.01 * k), ink)
            p.box((x, y - 0.035, z - 0.31 * k), (0.46 * k, 0.03, 0.11 * k), K.flat((0.96, 0.90, 0.70), 0.5)).text("TEACHER", (x, y - 0.054, z - 0.312 * k), 0.095 * k, ink)
        star = self.star or {}
        for row in range(3):
            for col in range(7):
                if row == 1 and col == 3:
                    frame(0, 2.32, 1.25, star.get("skin", skins[0]), star.get("hair", hairs[2]), star.get("top", (0.9, 0.4, 0.5)), (0.75, 0.88, 0.95))
                    continue
                shift = 0 if row != 1 else 0.10 * (1 if col > 3 else -1)
                frame(-2.52 + col * 0.84 + shift, 3.42 - row * 1.08, 1.0, r.choice(skins), r.choice(hairs), (r.uniform(0.2, 0.9), r.uniform(0.2, 0.7), r.uniform(0.2, 0.8)), (0.62, 0.56, 0.44))
        # the desk between him and whoever he called in
        p.box((0, -0.35, 0.72), (1.9, 0.7, 0.07), dark, bevel=0.015).box((0, -0.25, 0.35), (1.7, 0.42, 0.7), dark).box((0, -0.70, 0.74), (1.92, 0.02, 0.05), gold)
        p.build("Portraits")
        cloth = K.flat((0.42, 0.07, 0.10), 0.85)
        for s in (-1, 1):  # curtains hide the photographs until the story gets to them
            q = Parts()
            for k in range(15):
                q.box((s * (0.12 + k * 0.245), 2.18 + 0.05 * (k % 2), 1.98), (0.27, 0.1, 3.9), cloth, bevel=0.03)
            o = q.build("Curtain")
            self.curtains.append((o, s))
        self._lamp("OfficeLamp", (0, -0.9, 3.2), 260), self._lamp("OfficeWarm", (-2.4, -1.4, 1.6), 90, (1.0, 0.6, 0.3))
        self.places["portraits"] = Place((0, 0.35, 0.0), 0, 4.6, 1.0, 0, [((0.4, -3.6, 1.7), (0.2, -2.5, 1.95), (0, 2.5, 2.3), 26), ((-2.5, 0.3, 2.25), (-1.75, 0.3, 2.28), (-1.9, 2.5, 2.25), 34), ((0.5, 0.0, 2.2), (0.05, 1.05, 2.3), (0, 2.5, 2.3), 42)])

    def _lab(self):
        K, r, p = self.K, random.Random(4), Parts()
        white, steel = K.flat((0.88, 0.91, 0.93), 0.5), K.flat((0.55, 0.60, 0.66), 0.35)
        self._room(p, 7.0, 2.8, 3.3, K.flat((0.62, 0.76, 0.78), 0.8), K.flat((0.70, 0.74, 0.76), 0.5, "brick", 0.6))
        p.box((-1.9, 2.35, 0.45), (3.0, 0.8, 0.9), white, bevel=0.02).box((-1.9, 2.3, 0.93), (3.1, 0.95, 0.06), steel)
        for i, (x, c) in enumerate(((-3.1, (0.3, 0.9, 0.5)), (-2.7, (0.3, 0.7, 1.0)), (-2.3, (1.0, 0.5, 0.8)), (-0.75, (1.0, 0.8, 0.3)))):
            p.cyl((x, 2.3, 1.08), 0.13, 0.24, K.glow(f"Flask{i}", c, 1.3), r2=0.05).cyl((x, 2.3, 1.27), 0.045, 0.16, white)
        p.box((-1.5, 2.3, 0.99), (0.3, 0.36, 0.07), steel).box((-1.5, 2.42, 1.2), (0.08, 0.08, 0.45), steel).cyl((-1.5, 2.22, 1.34), 0.055, 0.32, K.flat((0.15, 0.17, 0.2), 0.3), (28, 0, 0))
        for z in (1.9, 2.4):
            p.box((-1.9, 2.62, z), (2.9, 0.35, 0.05), steel)
            for k in range(11):
                p.cyl((-3.2 + k * 0.26, 2.62, z + 0.14), 0.07, 0.2, K.flat(r.choice(((0.85, 0.3, 0.25), (0.25, 0.5, 0.8), (0.95, 0.8, 0.3), (0.4, 0.7, 0.45), (0.92, 0.92, 0.9))), 0.4))
        # the finished cure: a tall rack of glowing vials, right of the bench
        glow = K.glow("Cure", (0.35, 1.0, 0.65), 1.7)
        p.box((1.75, 2.62, 1.45), (2.9, 0.35, 2.9), K.flat((0.30, 0.36, 0.42), 0.5))
        q = Parts()
        for row in range(7):
            p.box((1.75, 2.42, 0.26 + row * 0.40), (2.8, 0.2, 0.03), steel)
            for k in range(20):
                x = 0.44 + k * 0.138
                q.cyl((x, 2.41, 0.40 + row * 0.40), 0.042, 0.2, glow, seg=10).cyl((x, 2.41, 0.52 + row * 0.40), 0.046, 0.05, white, seg=10)
        p.build("Lab")
        self.cures.append(q.build("Cures"))
        self._lamp("LabLamp", (0, -0.2, 3.0), 330, (0.95, 0.98, 1.0))
        self.places["lab"] = Place((-1.0, -0.1, 0.0), 0, 4.6, 1.0, 0, [((-0.6, -3.3, 1.6), (-0.9, -2.5, 1.6), (-1.6, 2.3, 1.3), 27), ((3.0, -0.3, 1.0), (1.2, -1.6, 1.6), (1.75, 2.5, 1.5), 27)])

    def _ward(self):
        K, p = self.K, Parts()
        iron, sheet = K.flat((0.20, 0.23, 0.27), 0.35), K.flat((0.85, 0.89, 0.92), 0.9)
        self._room(p, 6.0, 2.8, 3.1, K.flat((0.55, 0.66, 0.60), 0.9), K.flat((0.52, 0.56, 0.55), 0.7, "brick", 0.7))
        p.box((-1.6, 1.75, 0.42), (1.2, 2.1, 0.14), sheet, bevel=0.04).box((-1.6, 2.45, 0.56), (0.8, 0.45, 0.16), K.flat((0.97, 0.97, 0.98)), bevel=0.06).box((-1.6, 2.76, 0.8), (1.25, 0.06, 0.9), iron)
        for x in (-2.1, -1.1):
            for y in (0.8, 2.7):
                p.box((x, y, 0.18), (0.06, 0.06, 0.36), iron)
        p.box((1.5, 2.72, 2.0), (1.2, 0.08, 0.8), K.glow("Window", (0.5, 0.6, 0.8), 0.5))
        for k in range(5):
            p.cyl((1.02 + k * 0.24, 2.66, 2.0), 0.022, 0.85, iron, seg=8)
        p.box((2.3, 2.5, 0.4), (0.6, 0.5, 0.8), K.flat((0.75, 0.78, 0.8)), bevel=0.02)
        p.build("Ward")
        b = Parts()  # the bars between him and the camera, only up in the picture that shows him locked in
        for x in [k * 0.36 + 0.18 for k in range(-8, 8)]:
            b.cyl((x, -0.75, 1.5), 0.026, 3.0, iron, seg=10)
        b.box((0, -0.75, 0.75), (5.8, 0.05, 0.07), iron).box((0, -0.75, 2.75), (5.8, 0.07, 0.1), iron)
        self.bars.append(b.build("Bars"))
        self._lamp("WardLamp", (0.3, 0.6, 2.8), 250, (0.85, 0.95, 1.0))
        self.places["ward"] = Place((0, 0.6, 0.0), 0, 4.4, 0.6, 0, [((1.6, -3.0, 1.5), (1.2, -2.3, 1.5), (-0.4, 2, 1.0), 25)])

    def _radio(self):
        """A radio station nobody has visited for a year; the tape still turns."""
        K, r, p = self.K, random.Random(3), Parts()
        wood, black, steel = K.flat((0.36, 0.24, 0.16), 0.7, "planks", 1.5), K.flat((0.09, 0.09, 0.11), 0.4), K.flat((0.58, 0.60, 0.64), 0.35)
        self._room(p, 5.6, 2.4, 3.0, K.flat((0.42, 0.36, 0.33), 0.95, "noise", 3, 0.3), wood)
        p.box((0, 1.5, 0.78), (3.0, 1.1, 0.08), wood, bevel=0.01)
        for s in (-1, 1):
            p.box((s * 1.4, 1.5, 0.37), (0.1, 1.0, 0.74), wood)
        # tape recorder
        p.box((0.55, 1.6, 1.02), (1.15, 0.5, 0.42), steel, (0, 0, 0), bevel=0.03).box((0.55, 1.34, 0.9), (0.9, 0.02, 0.1), black)
        for k in range(5):
            p.box((0.2 + k * 0.17, 1.33, 0.9), (0.1, 0.03, 0.06), K.flat((0.85, 0.85, 0.82)))
        p.ball((1.02, 1.33, 1.17), 0.028, K.glow("OnAir", (1.0, 0.12, 0.08), 5), sub=2)
        # microphone
        p.cyl((-0.45, 1.25, 0.84), 0.14, 0.05, black).cyl((-0.45, 1.25, 1.0), 0.018, 0.34, steel).cyl((-0.45, 1.2, 1.25), 0.085, 0.24, steel, (12, 0, 0)).ball((-0.45, 1.175, 1.37), 0.09, black, sub=3).ball((-0.45, 1.12, 1.15), 0.02, K.glow("OnAir", (1, 0.1, 0.1), 5), sub=2)
        # a framed picture on the desk
        p.box((-1.05, 1.45, 1.04), (0.34, 0.04, 0.42), K.flat((0.8, 0.62, 0.25), 0.3), (-8, 0, 0)).box((-1.05, 1.42, 1.05), (0.27, 0.02, 0.34), K.flat((0.65, 0.78, 0.85)), (-8, 0, 0))
        p.box((-1.05, 1.395, 0.96), (0.18, 0.02, 0.11), K.flat((0.25, 0.55, 0.55)), (-8, 0, 0)).box((-1.05, 1.40, 1.07), (0.11, 0.03, 0.11), K.flat((0.78, 0.55, 0.38)), (-8, 0, 0)).box((-1.05, 1.40, 1.135), (0.14, 0.055, 0.05), K.flat((0.55, 0.2, 0.1)), (-8, 0, 0), bevel=0.012).box((-1.115, 1.40, 1.07), (0.03, 0.05, 0.15), K.flat((0.55, 0.2, 0.1)), (-8, 0, 0)).box((-0.985, 1.40, 1.07), (0.03, 0.05, 0.15), K.flat((0.55, 0.2, 0.1)), (-8, 0, 0)).ball((-1.075, 1.381, 1.08), 0.009, black, (1, 0.5, 1.6), 2).ball((-1.025, 1.381, 1.08), 0.009, black, (1, 0.5, 1.6), 2).box((-1.05, 1.383, 1.045), (0.035, 0.008, 0.006), black, (-8, 0, 0))
        # empty chair, pushed back; boarded window; sign; cobwebs and dust
        p.box((0.1, 0.35, 0.45), (0.5, 0.5, 0.07), K.flat((0.45, 0.18, 0.15)), (0, 0, 24), bevel=0.02).box((0.2, 0.12, 0.8), (0.5, 0.06, 0.62), K.flat((0.45, 0.18, 0.15)), (0, 0, 24), bevel=0.02).cyl((0.1, 0.35, 0.22), 0.03, 0.44, black).cyl((0.1, 0.35, 0.03), 0.24, 0.05, black)
        p.box((-1.4, 2.36, 1.95), (1.3, 0.06, 0.95), K.glow("Window", (0.4, 0.5, 0.75), 0.6))
        for z, a in ((1.7, 6), (2.05, -8), (2.3, 4)):
            p.box((-1.4, 2.3, z), (1.6, 0.05, 0.16), wood, (0, a, 0))
        p.box((1.2, 2.35, 2.25), (1.3, 0.07, 0.42), black).text("ON AIR", (1.2, 2.30, 2.25), 0.3, K.glow("OnAir", (1, 0.1, 0.1), 5))
        web = K.flat((0.75, 0.75, 0.78), 0.9)
        for cx, cz, s in ((-2.75, 2.95, 1), (2.75, 2.95, -1)):
            for k in range(6):
                a = math.radians(6 + k * 15.5)
                p.cyl((cx + s * math.cos(a) * 0.45, 2.2, cz - math.sin(a) * 0.45), 0.004, 0.9, web, (0, s * (90 + math.degrees(a)), 0), seg=5)
            for q in (0.3, 0.55, 0.8):
                for k in range(5):
                    a, b = math.radians(6 + k * 15.5), math.radians(21.5 + k * 15.5)
                    A, B = Vector((cx + s * math.cos(a) * q, 2.2, cz - math.sin(a) * q)), Vector((cx + s * math.cos(b) * q, 2.2, cz - math.sin(b) * q))
                    p.cyl((A + B) / 2, 0.004, (B - A).length, web, (0, math.degrees(math.atan2((B - A).x, (B - A).z)), 0), seg=5)
        for _ in range(26):  # papers on the floor
            p.box((r.uniform(-2.3, 2.3), r.uniform(-1.6, 1.0), 0.012 + r.random() * 0.01), (0.2, 0.28, 0.004), K.flat((0.80, 0.76, 0.66), 0.9), (0, 0, r.uniform(0, 180)))
        p.build("Radio")
        for x in (0.28, 0.82):
            q = Parts()
            q.cyl((0, 0, 0), 0.19, 0.03, steel, (90, 0, 0)).cyl((0, -0.02, 0), 0.12, 0.03, K.flat((0.30, 0.17, 0.10), 0.4), (90, 0, 0))
            for k in range(3):
                a = k * math.tau / 3
                q.cyl((math.cos(a) * 0.13, -0.022, math.sin(a) * 0.13), 0.04, 0.04, black, (90, 0, 0))
            o = q.build("Reel")
            o.location = (x, 1.32, 1.30)
            self.reels.append(o)
        self._lamp("RadioLamp", (1.0, 0.0, 2.4), 150, (1.0, 0.72, 0.45)), self._lamp("RadioMoon", (-1.6, 1.4, 2.2), 120, (0.5, 0.65, 1.0))
        self.places["radio"] = Place((-0.2, -0.5, 0.0), 0, 4.2, 0.6, 0, [((0.7, -3.6, 1.7), (0.4, -2.5, 1.6), (0, 1.8, 1.2), 26), ((1.0, 0.1, 1.55), (0.7, 0.25, 1.45), (0.5, 1.5, 1.15), 34), ((-0.1, 0.15, 1.3), (-0.3, 0.3, 1.3), (-0.45, 1.3, 1.22), 40), ((-0.7, 0.4, 1.25), (-0.95, 0.65, 1.15), (-1.05, 1.45, 1.04), 40)])

    def reveal(self, k):
        """k 0..1: how far the office curtains are open."""
        for o, s in self.curtains:
            o.location.x = s * 3.2 * k

    def traffic_jam(self, line):
        """Parked cars make room: the street is for traffic, unless somebody runs along it or drives off."""
        parked = line["place"] in ("town", "home") and bystanders(line) != "none" and line["action"] != "run" and not line["drive"]
        for i in range(4):
            o = bpy.data.objects.get(f"Car{i}")
            if o and self.shown[0] == "town":
                hide(o, parked)

    def drive(self, t):
        """The red car (its back is toward the camera) drives off down the street."""
        car = bpy.data.objects.get("Car0")
        if car:
            car.location.y = -8 + 5 * t + 2.2 * t * t if t >= 0 else 16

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
        for o in new:  # an aisle in the middle, so that the class frames whoever stands in front of it
            if o.name.startswith("SchoolDesk"):
                o.location.x = {0.5: 1.0, -1.1: -1.0, 2.1: 2.3}.get(round(o.location.x, 1), o.location.x)
        bpy.context.view_layer.update()
        self.desks[name] = {(round(o.location.x, 1), round(o.location.y, 1)): list(o.children_recursive) for o in new if o.name.startswith("SchoolDesk")}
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
        for objs, on in ((self.street, time in DARK and shown == "town"), (self.rain, falling == "storm"), (self.snow, falling in ("snow", "ash")), ((self.key, self.magic, self.magic_halo), False)):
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
        elif place == "skyview":  # seen from far away
            density *= 0.35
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
        for o in (self.stars,):
            hide(o, indoor or time not in ("night", "eerie"))
            o.location = self.cam.location
        hide(self.clouds, indoor or time not in ("day", "sunset", "snow"))
        if not self.clouds.hide_render:
            self.K.set_glow("Cloud", (1.0, 0.86, 0.78) if time == "sunset" else (0.97, 0.98, 1.0), 0.95)
        self.colour_grass((0.90, 0.93, 0.98) if time == "snow" else (0.24, 0.58, 0.18))
        if lit and shown == "town":
            at = Vector(self.places[place].mark[:2])
            for o, pos in zip(self.street, sorted(LAMPS, key=lambda q: (Vector(q) - at).length)):
                o.location, o.data.color, o.data.energy, _ = (*pos, 4.45), lin(WARM), 220, hide(o, False)
        return self.places[place]

    def relight(self, shown, lit):
        """Library rooms bring their own lamps, sized for daylight."""
        for o in self.sets[shown]:
            if o.type == "LIGHT" and "keep" not in o:
                if "watts" not in o:
                    o["watts"] = o.data.energy
                o.data.energy = o["watts"] * (0.22 if lit else 0.36) * (1.9 if shown == "classroom" else 1.0)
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
        if place == "home" and time not in DARK:  # they stand in the shade of the porch
            watts *= 9 if time == "day" else 1.6
        if place == "woods" and time in ("day", "sunset"):  # in the shade of the trees
            watts *= 4
        if place in INDOOR:
            colour, watts = ((1, 0.84, 0.64), 190 if place == "bedroom" else 120) if time in DARK else ((1, 0.95, 0.88), 150 if place == "bedroom" else 60)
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
        if place in INDOOR or time not in ("storm", "snow", "ash"):
            return
        objs, speed = (self.rain, 15.0) if time == "storm" else (self.snow, 1.3)
        c = self.cam.location
        fwd = self.cam.rotation_euler.to_matrix() @ Vector((0, 0, -1))
        for k, o in enumerate(objs):
            sway = 0.25 * math.sin(t * 0.9) if time != "storm" else 0
            o.location = (c.x + fwd.x * 9.5 + sway, c.y + fwd.y * 9.5, c.z - 5 + 8 * k - (t * speed) % 8)
            o.rotation_euler = (math.radians(8 if time == "storm" else 0), 0, 0)
            hide(o, False)

    def look(self, pos, at, lens):
        self.cam.location = pos
        self.cam.rotation_euler = (Vector(at) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
        self.cam.data.lens = lens
        self.stars.location = self.clouds.location = pos
        for o in (self.magic_halo, *self.halos):
            o.rotation_euler = self.cam.rotation_euler
