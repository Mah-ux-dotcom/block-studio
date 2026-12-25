"""The Light on Maple Street: a narrated toy-town short (original story).

python film.py <timeline.json> <out dir> [--shots a,b] [--part k/n] [--still 0.5] [--size WxH] [--fps 24]

Every shot is a function (t seconds, u 0..1) that sets the whole scene for one frame, so frames can
be rendered in any order and split over several Blender processes with --part.
"""
import argparse
import json
import math
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from story_kit import *  # noqa: F401,F403,E402
import scene_builder as SB  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("timeline"), ap.add_argument("out")
ap.add_argument("--shots", default=""), ap.add_argument("--part", default="0/1"), ap.add_argument("--still", type=float)
ap.add_argument("--size", default="540x960"), ap.add_argument("--fps", type=int, default=24), ap.add_argument("--samples", type=int, default=10)
ap.add_argument("--threads", type=int, default=0)
a = ap.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else None)
out = Path(a.out)
out.mkdir(parents=True, exist_ok=True)

SB.reset()
scene = bpy.context.scene
K = Look()
rng = random.Random(11)


def ease(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def mix(p, q, k):
    return tuple(x + (y - x) * k for x, y in zip(p, q))


def collect(fn):
    """Objects created by fn(), so a whole set can be hidden together."""
    before = set(bpy.data.objects)
    fn()
    return [o for o in bpy.data.objects if o not in before]


# ================================================================ sets
LAMPS = [(4.5, -2.1 + 12 * k) for k in range(-3, 7) if k] + [(-4.5, 4 + 12 * k) for k in range(-3, 6)]
HERO = (4.5, -2.1)
ROSIE, OMARS = (-4.5, 28.0), [(4.5, 21.9), (4.5, 33.9), (4.5, 45.9)]
WOODS, ROOM = 400.0, 300.0
SPECIAL = {ROSIE: "LampRosie", OMARS[0]: "LampOmar0", OMARS[1]: "LampOmar1", OMARS[2]: "LampOmar2"}


def town():
    p = Parts()
    p.box((0, 30, -0.3), (260, 260, 0.5), K.flat((0.24, 0.58, 0.18), 0.95, "noise", 1.2, 0.35))
    p.box((0, 30, -0.03), (6.4, 260, 0.1), K.flat((0.24, 0.27, 0.36), 0.85, "noise", 2.5, 0.25))
    walk = K.flat((0.70, 0.71, 0.76), 0.9, "noise", 1.6, 0.18)
    for s in (-1, 1):
        p.box((s * 4.3, 30, 0.02), (2.2, 260, 0.2), walk).box((s * 3.28, 30, 0.03), (0.2, 260, 0.24), K.flat((0.86, 0.86, 0.88), 0.9))
    for k in range(-14, 32):
        p.box((0, k * 4.0, 0.03), (0.16, 1.7, 0.02), K.flat((0.95, 0.8, 0.25)))
    for k in range(-3, 7):
        p.box((7.0, k * 12 + 1.4, 0.03), (3.6, 1.5, 0.14), walk).box((-7.0, k * 12 - 1.4, 0.03), (3.6, 1.5, 0.14), walk)
    p.build("Ground")
    walls = [(0.93, 0.78, 0.45), (0.45, 0.62, 0.78), (0.86, 0.50, 0.45), (0.92, 0.90, 0.84), (0.50, 0.68, 0.52), (0.72, 0.58, 0.80), (0.24, 0.26, 0.32)]
    trims = [(0.16, 0.36, 0.62), (0.75, 0.16, 0.18), (0.15, 0.45, 0.35), (0.92, 0.92, 0.9)]
    doors = [(0.15, 0.30, 0.85), (0.8, 0.15, 0.15), (0.10, 0.50, 0.42), (0.95, 0.65, 0.12)]
    for k in range(-3, 7):
        hero = k == 0
        house(K, f"HouseR{k}", (11.8, k * 12, 0), -90, (0.40, 0.66, 0.86) if hero else walls[(k * 3 + 1) % 7], trims[3] if hero else trims[k % 4], doors[1] if hero else doors[(k + 1) % 4], (0.55, 0.22, 0.18) if hero or k % 2 else (0.28, 0.30, 0.38), rng)
        house(K, f"HouseL{k}", (-11.8, k * 12, 0), 90, walls[(k * 2 + 5) % 7], trims[(k + 2) % 4], doors[k % 4], (0.55, 0.24, 0.18) if k % 2 else (0.25, 0.28, 0.36), rng)
    p = Parts()
    for k in range(-3, 7):
        for s in (-1, 1):
            y = k * 12 + 6
            round_tree(K, p, s * 8.6, y + rng.uniform(-0.6, 0.6), rng.uniform(0.85, 1.1), rng)
            pine(K, p, s * rng.uniform(17, 20), y + rng.uniform(-3, 3), rng.uniform(1.2, 1.9))
            pine(K, p, s * rng.uniform(22, 30), y + rng.uniform(-5, 5), rng.uniform(1.4, 2.2))
            for j in range(-2, 3):  # picket fence between gardens
                if abs(j) < 2 or s > 0:
                    p.box((s * 6.0, y + j * 0.9, 0.5), (0.1, 0.62, 0.12), K.flat((0.96, 0.96, 0.94)))
                    for q in (-0.22, 0.22):
                        p.box((s * 5.95, y + j * 0.9 + q, 0.5), (0.08, 0.26, 0.95), K.flat((0.96, 0.96, 0.94)))
    for _ in range(26):
        pine(K, p, rng.uniform(-60, 60), rng.uniform(95, 130), rng.uniform(1.6, 3))
    p.build("Trees")
    for i, (x, y, r, c) in enumerate(((2.1, 12, 180, (0.85, 0.15, 0.15)), (-2.1, 47, 0, (0.15, 0.35, 0.85)), (2.1, 62, 180, (0.95, 0.75, 0.15)), (-2.1, -20, 0, (0.2, 0.6, 0.35)), (2.1, -26, 180, (0.9, 0.9, 0.92)))):
        car(K, f"Car{i}", (x, y, 0), r, c, "Parked")
    for x, y in LAMPS:
        lamp_post(K, f"Lamp{x}{y}", (x, y, 0.1), SPECIAL.get((x, y), "Lamp"))


def woods():
    p = Parts()
    p.box((0, WOODS, -0.25), (160, 160, 0.5), K.flat((0.10, 0.22, 0.13), 0.95, "noise", 0.9, 0.5))
    r = random.Random(5)
    for _ in range(230):
        x, y = r.uniform(-34, 34), WOODS + r.uniform(-30, 44)
        if abs(x) < 2.6 + 0.04 * abs(y - WOODS):
            continue
        pine(K, p, x, y, r.uniform(1.3, 2.4), 0.75)
    for _ in range(40):
        x, y = r.uniform(-9, 9), WOODS + r.uniform(-24, 30)
        if abs(x) > 1.5:
            p.ball((x, y, 0.05), r.uniform(0.2, 0.55), K.flat((0.32, 0.34, 0.38), 0.95), (1, 1.2, 0.7), sub=2)
    p.build("Woods")
    lamp_post(K, "WoodsLamp", (0, WOODS + 46, 1.5), "Hero")


def room():
    x = ROOM
    p = Parts()
    wall, floor = K.flat((0.36, 0.50, 0.72), 0.9), K.flat((0.55, 0.36, 0.22), 0.5, "planks", 1.2, 0.35)
    p.box((x, 0, -0.1), (5.2, 6, 0.2), K.flat((0.52, 0.34, 0.21), 0.6)).box((x, 3.05, 1.6), (5.4, 0.1, 3.4), wall).box((x + 2.65, 0, 1.6), (0.1, 6, 3.4), wall)
    p.box((x, 0, 3.3), (5.4, 6.2, 0.1), K.flat((0.85, 0.87, 0.9)))
    # window wall with a real opening (y -0.9..0.9, z 1.0..2.7)
    p.box((x - 2.65, -1.95, 1.6), (0.1, 2.1, 3.4), wall).box((x - 2.65, 1.98, 1.6), (0.1, 2.16, 3.4), wall)
    p.box((x - 2.65, 0, 0.5), (0.1, 1.8, 1.0), wall).box((x - 2.65, 0, 3.0), (0.1, 1.8, 0.6), wall)
    white = K.flat((0.96, 0.96, 0.95))
    for y in (-0.93, 0.93, 0):
        p.box((x - 2.6, y, 1.85), (0.14, 0.09 if y else 0.05, 1.8), white)
    for z, h in ((0.98, 0.12), (2.72, 0.1), (1.85, 0.05)):
        p.box((x - 2.58, 0, z), (0.22 if h > 0.06 else 0.12, 1.95, h), white)
    for y in (-1.2, 1.2):
        p.box((x - 2.5, y, 1.9), (0.1, 0.42, 2.1), K.flat((0.95, 0.75, 0.25), 0.9))
    for k in range(9):  # floor boards
        p.box((x, -2.7 + k * 0.67, 0.005), (5.2, 0.02, 0.01), K.flat((0.3, 0.18, 0.1)))
    p.cyl((x - 0.7, -0.4, 0.015), 1.25, 0.03, K.flat((0.85, 0.30, 0.25), 0.95), seg=32).cyl((x - 0.7, -0.4, 0.02), 0.85, 0.03, K.flat((0.95, 0.90, 0.80), 0.95), seg=32)
    wood = K.flat((0.62, 0.42, 0.25), 0.5)
    p.box((x + 1.4, 1.9, 0.3), (2.2, 1.5, 0.35), wood, bevel=0.03).box((x + 2.5, 1.9, 0.7), (0.12, 1.6, 1.3), wood, bevel=0.03)
    p.box((x + 1.4, 1.9, 0.55), (2.1, 1.4, 0.25), white, bevel=0.06).box((x + 2.15, 1.9, 0.73), (0.5, 1.0, 0.18), white, bevel=0.07)
    p.box((x - 1.4, 2.7, 0.45), (0.9, 0.6, 0.9), wood, bevel=0.02)
    for k, c in enumerate(((0.8, 0.2, 0.2), (0.2, 0.5, 0.8), (0.95, 0.75, 0.2), (0.3, 0.65, 0.35))):
        p.box((x - 1.7 + k * 0.1, 2.75, 1.05), (0.08, 0.3, 0.32), K.flat(c))
    for y, z, c in ((1.2, 2.2, (0.95, 0.8, 0.3)), (-1.4, 2.0, (0.9, 0.4, 0.4))):
        p.box((x + 2.58, y, z), (0.04, 0.7, 0.9), white).box((x + 2.555, y, z), (0.03, 0.58, 0.78), K.flat(c))
    p.build("Room")
    lamp_post(K, "RoomLamp", (x - 7.5, 0, -2.15), "Hero")
    q = Parts()
    q.box((x - 14, 0, -2.4), (22, 40, 0.3), K.flat((0.24, 0.27, 0.36), 0.85))
    q.build("RoomStreet")
    house(K, "RoomHouse", (x - 17, 1.5, -2.2), 90, (0.93, 0.78, 0.45), (0.16, 0.36, 0.62), (0.8, 0.15, 0.15), (0.3, 0.3, 0.38), rng)


SETS = {"town": collect(town), "woods": collect(woods), "room": collect(room)}
hero_post = lamp_post(K, "HeroLamp", (*HERO, 0.1), "Hero")
SETS["town"].append(hero_post)
p = Parts()  # the open hatch and its cut wires
p.box((0, 0, 0), (0.26, 0.05, 0.42), K.flat((0.03, 0.03, 0.04))).box((0.27, -0.12, 0), (0.05, 0.26, 0.42), K.flat((0.10, 0.12, 0.14), 0.35), (0, 0, 25))
for i, (c, z) in enumerate((((0.9, 0.15, 0.12), 0.09), ((0.95, 0.8, 0.15), 0.0), ((0.2, 0.7, 0.3), -0.09))):
    for s in (-1, 1):
        p.cyl((s * 0.085, -0.05, z + s * 0.012), 0.018, 0.09, K.flat(c, 0.4), (0, 90, s * 14), seg=10).cyl((s * 0.034, -0.05 - 0.012, z + s * 0.012), 0.008, 0.035, K.flat((0.95, 0.6, 0.3), 0.2), (0, 90, s * 14), seg=8)
wires = p.build("Wires", (HERO[0] - 0.17, HERO[1], 1.05), -90)
blanket = Parts().box((ROOM + 0.95, 1.9, 0.86), (1.55, 1.5, 0.48), K.flat((0.20, 0.45, 0.85), 0.9), bevel=0.1).build("Blanket")
ball = Parts().ball((0, 0, 0), 0.24, K.flat((0.95, 0.25, 0.2), 0.3)).ball((0, 0, 0), 0.243, K.flat((1, 1, 1), 0.3), (1.0, 0.28, 1.0)).build("Ball")
van = truck(K, "Truck", (0, 0, 0), 0, (0.90, 0.35, 0.12), "TruckLight")
r_ = random.Random(3)
p = Parts()
for _ in range(420):
    p.box((r_.uniform(-7, 7), r_.uniform(-7, 7), r_.uniform(0, 8)), (0.007, 0.007, r_.uniform(0.3, 0.6)), K.glow("Rain", (0.7, 0.82, 1.0), 0.5))
rain = [p.build("RainA")]
rain.append(link(bpy.data.objects.new("RainB", rain[0].data)))
for o in rain:
    o.visible_shadow = o.visible_diffuse = o.visible_glossy = False

# ================================================================ cast
faces = out / "faces"
faces.mkdir(exist_ok=True)


def bow(K, p, c, U):
    m = K.flat((1.0, 0.80, 0.15), 0.4)
    p.ball(c + Vector((0.22, -0.25, 0.98)) * U, 0.2 * U, m, (1.2, 0.6, 0.9)).ball(c + Vector((-0.12, -0.25, 1.02)) * U, 0.2 * U, m, (1.2, 0.6, 0.9)).ball(c + Vector((0.05, -0.3, 0.98)) * U, 0.1 * U, m)


def cap(K, p, c, U):
    m = K.flat((0.15, 0.45, 0.85), 0.5)
    p.ball(c + Vector((0, 0.05, 0.52)) * U, 0.74 * U, m, (1, 1, 0.72)).box(c + Vector((0, -0.8, 0.5)) * U, (0.95 * U, 0.75 * U, 0.08 * U), m)


def helmet(K, p, c, U):
    m = K.flat((1.0, 0.78, 0.10), 0.3)
    p.ball(c + Vector((0, 0.03, 0.52)) * U, 0.78 * U, m, (1, 1, 0.75)).cyl(c + Vector((0, -0.03, 0.52)) * U, 0.9 * U, 0.08 * U, m)


CURLS, INK = (0.30, 0.16, 0.08), (0.06, 0.045, 0.05)
people = {
    "max": Person(K, faces, "Max", (0.98, 0.80, 0.62), (0.16, 0.62, 0.36), (0.20, 0.30, 0.55), "curly", CURLS, 0.80),
    "rosie": Person(K, faces, "Rosie", (0.52, 0.34, 0.22), (0.62, 0.32, 0.80), (0.95, 0.90, 0.85), "bun", INK, 0.76, "short", extra=bow),
    "omar": Person(K, faces, "Omar", (0.80, 0.58, 0.40), (0.90, 0.30, 0.22), (0.22, 0.24, 0.30), "buzz", INK, 0.80, "short"),
    "tess": Person(K, faces, "Tess", (1.0, 0.84, 0.70), (0.98, 0.55, 0.70), (0.35, 0.60, 0.90), "long", (0.88, 0.62, 0.25), 0.80, "short"),
    "jay": Person(K, faces, "Jay", (0.90, 0.68, 0.50), (0.95, 0.72, 0.15), (0.30, 0.32, 0.36), "buzz", INK, 0.84, "short", extra=cap),
    "worker": Person(K, faces, "Worker", (0.86, 0.62, 0.45), (1.0, 0.45, 0.08), (0.20, 0.25, 0.40), "buzz", INK, 1.05, extra=helmet),
}
U = A.STUD
for name, col, z in (("Max", (0.95, 0.95, 0.92), 3.3), ("Omar", (0.98, 0.95, 0.9), 3.3), ("Worker", (0.9, 1.0, 0.2), 3.0)):  # shirt stripes
    people[name.lower()].add(Parts().box(Vector((0, 0, z)) * U, Vector((2.0, 1.02, 0.22)) * U, K.flat(col, 0.7)).build(name + "_Stripe"), "UpperTorso")
people["max"].add(Parts().box(Vector((0, -0.52, 2.8)) * U, Vector((1.0, 0.05, 0.5)) * U, K.flat((0.12, 0.50, 0.29), 0.7), bevel=0.01).build("Max_Pocket"), "UpperTorso")
max_, rosie, omar, tess, jay, worker = people.values()
dog = Dog(K, (0.93, 0.70, 0.40), (0.62, 0.38, 0.18), (0.15, 0.45, 0.95))

# ================================================================ light, sky, camera
world = scene.world or bpy.data.worlds.new("W")
scene.world = world
world.use_nodes = True
nt = world.node_tree
nt.nodes.clear()
geo, sep, ramp, mixc, bgc, bga, path, ms, wo = (nt.nodes.new(n) for n in ("ShaderNodeTexCoord", "ShaderNodeSeparateXYZ", "ShaderNodeMapRange", "ShaderNodeMix", "ShaderNodeBackground", "ShaderNodeBackground", "ShaderNodeLightPath", "ShaderNodeMixShader", "ShaderNodeOutputWorld"))
mixc.data_type = "RGBA"
nt.links.new(geo.outputs["Generated"], sep.inputs[0])
nt.links.new(sep.outputs[2], ramp.inputs[0])
ramp.inputs[1].default_value, ramp.inputs[2].default_value = 0.0, 0.42
nt.links.new(ramp.outputs[0], mixc.inputs["Factor"])
nt.links.new(mixc.outputs[2], bgc.inputs[0])
nt.links.new(path.outputs["Is Camera Ray"], ms.inputs[0])
nt.links.new(bga.outputs[0], ms.inputs[1])
nt.links.new(bgc.outputs[0], ms.inputs[2])
nt.links.new(ms.outputs[0], wo.inputs[0])


def light(name, kind, size=0.1):
    o = link(bpy.data.objects.new(name, bpy.data.lights.new(name, kind)))
    if kind == "SUN":
        o.data.angle = math.radians(size)
    else:
        o.data.shadow_soft_size = size
    return o


sun, key = light("Sun", "SUN", 1.0), light("Key", "POINT", 0.25)
hero_light = light("HeroLight", "POINT", 0.2)
street = [light(f"Street{i}", "POINT", 0.2) for i in range(5)]
hero_halo = disc("HeroHalo", K.halo("HaloHero"), 1.6)
lamp_halos = {pos: disc(f"Halo{i}", K.halo(f"Halo{i}"), 1.1) for i, pos in enumerate(LAMPS)}
beams = []
for i in range(5):
    me = bpy.data.meshes.new("Beam")
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=False, segments=20, radius1=2.4, radius2=0.25, depth=40)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(K.halo(f"Beam{i}", True))
    b = link(bpy.data.objects.new(f"Beam{i}", me))
    b.visible_shadow = False
    beams.append(b)
cam = link(bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam")))
scene.camera = cam
cam.data.dof.use_dof = False


def look(pos, at, lens=35, roll=0.0, shake=0.0, t=0.0):
    pos, at = Vector(pos), Vector(at)
    if shake:
        at = at + Vector((math.sin(t * 9.1), math.sin(t * 7.3 + 1), math.sin(t * 11.7 + 2))) * shake
    cam.location = pos
    cam.rotation_euler = (at - pos).to_track_quat("-Z", "Y").to_euler()
    cam.rotation_euler.rotate_axis("Z", math.radians(roll))
    cam.data.lens = lens
    cam.data.sensor_fit, cam.data.sensor_height = "VERTICAL", 36


def sky(top, low, ambient, power, sun_dir=(50, 35), sun_col=(1, 0.86, 0.68), sun_power=0.0, fog=(None, 0.0)):
    mixc.inputs[6].default_value, mixc.inputs[7].default_value = (*lin(low), 1), (*lin(top), 1)
    bga.inputs[0].default_value, bga.inputs[1].default_value = (*lin(ambient), 1), power
    sun.rotation_euler = (math.radians(sun_dir[0]), 0, math.radians(sun_dir[1]))
    sun.data.color, sun.data.energy = sun_col, sun_power
    sun.hide_render = sun_power <= 0
    K.set_fog(fog[0] or low, fog[1])


SKIES = {
    "day": lambda: sky((0.20, 0.50, 0.95), (0.80, 0.90, 0.98), (0.62, 0.74, 1.0), 0.70, (48, -28), (1, 0.90, 0.74), 4.6, ((0.80, 0.88, 0.95), 0.004)),
    "gold": lambda: sky((0.33, 0.48, 0.85), (1.0, 0.80, 0.50), (0.62, 0.62, 0.90), 0.60, (54, -24), (1, 0.74, 0.44), 5.0, ((1.0, 0.78, 0.55), 0.007)),
    "dusk": lambda: sky((0.16, 0.16, 0.45), (0.98, 0.52, 0.50), (0.48, 0.44, 0.78), 0.75, (70, -60), (1, 0.55, 0.45), 0.8, ((0.62, 0.38, 0.55), 0.008)),
    "night": lambda: sky((0.02, 0.03, 0.12), (0.10, 0.14, 0.34), (0.28, 0.37, 0.70), 0.80, (40, 40), (0.55, 0.68, 1.0), 0.35, ((0.08, 0.11, 0.26), 0.012)),
    "fog": lambda: sky((0.30, 0.36, 0.48), (0.36, 0.42, 0.54), (0.48, 0.56, 0.74), 0.65, (40, 40), (0.6, 0.7, 1.0), 0.1, ((0.36, 0.42, 0.54), 0.085)),
    "storm": lambda: sky((0.03, 0.04, 0.09), (0.09, 0.12, 0.20), (0.32, 0.42, 0.66), 0.90, (40, 40), (0.6, 0.72, 1.0), 0.25, ((0.09, 0.12, 0.20), 0.022)),
    "dark": lambda: sky((0.010, 0.014, 0.035), (0.03, 0.045, 0.09), (0.22, 0.32, 0.60), 0.70, (40, 40), (0.5, 0.65, 1.0), 0.18, ((0.02, 0.03, 0.07), 0.035)),
}


def reset(where, when, lamps=1.0, windows=None):
    for name, objs in SETS.items():
        for o in objs:
            o.hide_render = name != where
    for x in people.values():
        x.show(False)
        x.pose({})
    dog.show(False)
    for o in (ball, van, wires, blanket, key, hero_light, hero_halo, *street, *rain, *beams):
        o.hide_render = True
    SKIES[when]()
    day = when in ("day", "gold")
    lit = 0 if day else lamps
    K.set_glow("Window", (0.55, 0.68, 0.82) if day else (1.0, 0.74, 0.36), 0.45 if day else (1.1 * lamps if windows is None else windows))
    K.set_glow("Parked", (0.9, 0.9, 0.85), 0.5)
    for pos in LAMPS:
        lamp(pos, WARM, lit, where == "town", when)
    hero(WARM, lit, where)


def lamp(pos, colour, power, shown=True, when=""):
    if pos in SPECIAL:
        K.set_glow(SPECIAL[pos], colour if power else (0.75, 0.73, 0.66), 2.6 * power + 0.35 * (power == 0))
    elif colour == WARM:
        K.set_glow("Lamp", WARM if power else (0.75, 0.73, 0.66), 2.6 * power + (0.35 if power == 0 and when in ("day", "gold") else 0))
    h = lamp_halos[pos]
    h.location = (*pos, 4.45)
    set_halo(h, colour, 0.55 * power if shown else 0)


def hero(colour, power, where="town", halo=None):
    base = {"town": Vector((*HERO, 4.45)), "woods": Vector((0, WOODS + 46, 5.85)), "room": Vector((ROOM - 7.5, 0, 2.2))}[where]
    K.set_glow("Hero", colour if power else (0.55, 0.54, 0.50), 2.8 * power + (0.3 if not power else 0))
    hero_light.location, hero_light.data.color = base, lin(colour)
    hero_light.data.energy, hero_light.hide_render = 330 * power, power <= 0
    hero_halo.location, hero_halo.scale = base, (1.7,) * 3
    set_halo(hero_halo, colour, (0.6 * power) if halo is None else halo)


def street_lights(near, colour=WARM, power=260):
    """Real light from the lamps closest to the action."""
    for o, pos in zip(street, sorted(LAMPS, key=lambda q: (Vector(q) - Vector(near)).length)):
        o.location, o.data.color, o.data.energy, o.hide_render = (*pos, 4.45), lin(colour), power, False


def spot(at, colour, power, size=0.4):
    key.location, key.data.color, key.data.energy, key.data.shadow_soft_size, key.hide_render = at, lin(colour), power, size, False


def raining(t, slant=8):
    c = cam.location
    fwd = cam.rotation_euler.to_matrix() @ Vector((0, 0, -1))
    for k, o in enumerate(rain):
        o.location = (c.x + fwd.x * 9.5, c.y + fwd.y * 9.5, c.z - 5 + 8 * k - (t * 15) % 8)
        o.rotation_euler = (math.radians(slant), 0, 0)
        o.hide_render = False


def lightning(t, times):
    f = max([0.0] + [math.exp(-(t - x) * 9) * (0.6 + 0.4 * math.sin((t - x) * 60)) for x in times if t >= x])
    if f > 0.02:
        sun.hide_render = False
        sun.data.color, sun.data.energy = (0.8, 0.88, 1.0), 0.3 + 6 * f
        bga.inputs[1].default_value += 1.2 * f
        for i in (6, 7):
            c = mixc.inputs[i].default_value
            mixc.inputs[i].default_value = [min(1, c[j] + f * 0.55 * (0.8, 0.88, 1.0, 0)[j]) for j in range(4)]


def finish():
    """Glow discs always face the camera."""
    q = cam.rotation_euler
    for o in (hero_halo, *lamp_halos.values()):
        o.rotation_euler = q


def stand(t, k=0.0):
    return C.idle((t / 2.4 + k) % 1)


def kneel():
    p = {"root": (0, 0, -0.98), "UpperTorso": C.lean(10)}
    for s in ("Left", "Right"):
        p[s + "UpperLeg"], p[s + "LowerLeg"], p[s + "Foot"] = C.limb(s, 4), C.knee(88), (30, 0, 0)
        p[s + "UpperArm"], p[s + "LowerArm"] = C.limb(s, 58, -10 if s == "Left" else -10), C.elbow(42)
    return p


# ================================================================ shots: (line, share of the line, function)
def aerial(t, u):
    reset("town", "dusk")
    street_lights((0, 10))
    look((-1.5 + 1.2 * u, -27 + 9 * u, 15 - 1.5 * u), (0.8, 22, 0.5), 30)


def under_lamp(t, u):
    reset("town", "dusk")
    street_lights((4, 10))
    y = -7.4 + 1.3 * t
    spot((3.2, 0.2, 2.6), (1, 0.8, 0.55), 160)
    rosie.at(3.9, y, 0.12, 180).pose(C.walk(t / 0.8 % 1)), omar.at(5.0, y - 0.3, 0.12, 180).pose(C.walk((t / 0.8 + 0.4) % 1))
    rosie.face("laugh"), omar.face("smile")
    look((2.0, 1.6, 1.0), (4.4, -4.0, 2.35), 28)


def turns_blue(t, u):
    reset("town", "night")
    k = ease((u - 0.60) / 0.12)
    street_lights((4, 14), power=120)
    hero(mix(WARM, BLUE, k), 1.0 + 0.9 * k * (0.9 + 0.1 * math.sin(t * 22)), halo=0.55 + 0.65 * k)
    look((1.9 + 0.3 * u, -6.6 + 0.8 * u, 3.0), (4.5, -2.1, 4.25), 48)


def rosie_ball(t, u):
    reset("town", "night")
    street_lights((-3, 24)), lamp(ROSIE, WARM, 1)
    spot((-1.8, 21.0, 3.0), (1, 0.85, 0.65), 260)
    x = -5.6 + 5.2 * u
    rosie.at(x, 25.2, 0.12 if x < -3.2 else 0.03, 90).pose(C.run(t / 0.55 % 1)).face("grin")
    ball.hide_render = False
    ball.location, ball.rotation_euler = (x + 1.9 + 0.3 * u, 24.9, 0.27 + abs(math.sin(t * 5.5)) * 0.4), (0, t * 7, 0)
    look((0.2 + 0.4 * u, 19.6, 1.0), (-3.9 + 4.7 * u, 25.2, 1.0), 31)


def truck_comes(t, u):
    reset("town", "night")
    van.hide_render = False
    van.location, van.rotation_euler = (1.1, 58 - 20 * u, 0), (0, 0, 0)
    K.set_glow("TruckLight", (1, 0.95, 0.8), 9)
    spot((1.1, 53.4 - 20 * u, 1.2), (1, 0.93, 0.8), 500, 0.2)
    rosie.at(0.1, 25.2, 0.03, 180).pose(stand(t), LeftUpperArm=C.limb("Left", 10, 35), RightUpperArm=C.limb("Right", 10, 35)).face("shock")
    street_lights((0, 34), power=160)
    look((-0.7, 22.0, 1.0), (0.7, 36, 1.5), 32, shake=0.03, t=t)


def truck_stops(t, u):
    reset("town", "night")
    y = 31.6 + 4.5 * (1 - ease(u / 0.45))
    van.hide_render = False
    van.location, van.rotation_euler = (0.4, y, 0), (math.radians(-1.6 * math.exp(-((u - 0.42) / 0.12) ** 2)), 0, 0)
    K.set_glow("TruckLight", (1, 0.95, 0.8), 5)
    f = 0.55 + 0.45 * math.sin(t * 13)
    lamp(ROSIE, BLUE, 1.6)
    set_halo(lamp_halos[ROSIE], BLUE, 1.0 + 0.5 * f)
    street_lights((3, 25), power=60)
    street[0].location, street[0].data.color, street[0].data.energy = (*ROSIE, 4.45), lin(BLUE), 900 + 700 * f
    spot((0.9, 22.4, 2.2), (0.6, 0.78, 1), 300)
    rosie.at(0.1, 25.9, 0.03, 40).pose(stand(t), LeftUpperArm=C.limb("Left", 60, 25), RightUpperArm=C.limb("Right", 60, 25), LeftLowerArm=C.elbow(60), RightLowerArm=C.elbow(60)).face("shock")
    ball.hide_render, ball.location = False, (1.3, 24.6, 0.27)
    look((2.0 - 0.3 * u, 21.4 + 0.4 * u, 1.05), (-0.75, 27.2, 1.75), 26, roll=-4)


def omar_lost(t, u):
    reset("town", "fog", windows=0.0)
    spot((3.2, 15.8, 2.4), (0.75, 0.85, 1), 230)
    lean_ = C.lean(3, 38 * math.sin(t * 2.0))
    omar.at(4.1, 19.2, 0.12, 0).pose(stand(t), UpperTorso=C.lean(2, 12 * math.sin(t * 2.0)), Head=lean_, LeftUpperArm=C.limb("Left", 30, 4), RightUpperArm=C.limb("Right", 30, 4), LeftLowerArm=C.elbow(85), RightLowerArm=C.elbow(85)).face("worried")
    look((3.5 + 0.3 * u, 15.6 + 0.3 * u, 1.05), (4.15, 19.2, 1.2), 34)


def omar_led(t, u):
    reset("town", "fog", windows=0.0)
    for i, pos in enumerate(OMARS):
        k = ease((u - 0.06 - 0.24 * i) / 0.07)
        lamp(pos, mix((0.3, 0.3, 0.32), BLUE, k), 1.8 * k)
        set_halo(lamp_halos[pos], BLUE, 1.5 * k * (1 + 0.9 * i))
        lamp_halos[pos].scale = (1.6 + i * 0.9,) * 3
        street[i].location, street[i].data.color, street[i].data.energy, street[i].hide_render = (*pos, 4.45), lin(BLUE), 900 * k, k <= 0
    spot((2.4, 15 + 1.45 * t, 3), (0.6, 0.75, 1), 45)
    omar.at(4.05, 18.6 + 1.45 * t, 0.12, 180).pose(C.walk(t / 0.8 % 1)).face("smile")
    look((2.7, 14.6 + 1.2 * t, 1.75), (4.4, 30 + 1.2 * t, 2.7), 30)


def max_looks_up(t, u):
    reset("town", "gold")
    max_.at(3.6, -3.4, 0.12, 165).pose(stand(t), Head=C.lean(-20, 0), UpperTorso=C.lean(-4)).face("look")
    look((2.9 + 0.35 * u, 0.2, 0.75 + 0.1 * u), (4.1, -3.0, 2.2), 27)


def max_light(t, u):
    reset("town", "dusk")
    street_lights((4, 14), power=150)
    f = 0.75 + 0.25 * (math.sin(t * 17) * math.sin(t * 5.3) > -0.2)
    hero(WARM, 0.55 * f)
    look((2.6, -5.4 + 0.5 * u, 3.7), (4.5, -2.1, 4.4), 52)


def kids_laugh(t, u):
    reset("town", "gold")
    point = dict(RightUpperArm=C.limb("Right", 100 + 4 * math.sin(t * 9), 6), RightLowerArm=C.elbow(4))
    b = 5 * math.sin(t * 13)
    jay.at(3.5, -4.9, 0.12, 178).pose(stand(t), UpperTorso=C.lean(-5 + b * 0.6), Head=C.lean(-8 + b), **point).face("laugh")
    tess.at(4.75, -5.2, 0.12, 190).pose(stand(t, 0.4), UpperTorso=C.lean(6 - b * 0.6), Head=C.lean(-b), LeftUpperArm=C.limb("Left", 40, 4), LeftLowerArm=C.elbow(95)).face("laugh")
    look((3.1 + 0.2 * u, -1.4, 1.25), (4.15, -5.0, 1.2), 34, roll=3)


def max_shrug(t, u):
    reset("town", "gold")
    k = C._bump(u, 0.1, 0.3, 0.45, 0.65)
    max_.at(4.0, -4.4, 0.12, 25).pose(stand(t), Head=C.lean(4 + 14 * ease((u - 0.55) / 0.3), -14 * k), LeftUpperArm=C.limb("Left", 16 * k, 6 + 26 * k), RightUpperArm=C.limb("Right", 16 * k, 6 + 26 * k), LeftLowerArm=C.elbow(10 + 60 * k), RightLowerArm=C.elbow(10 + 60 * k)).face("look" if u < 0.55 else "sad")
    look((4.75 - 0.2 * u, -7.0 + 0.35 * u, 1.35), (4.0, -4.4, 1.17), 42)


def room_wave(t, u):
    reset("room", "night")
    hero(WARM, 0.9, "room")
    spot((ROOM + 0.6, -1.9, 2.5), (1.0, 0.76, 0.48), 110)
    k = ease(u / 0.12)
    max_.at(ROOM - 1.75, 0.12, 0, -90).pose(stand(t), RightUpperArm=C.limb("Right", 0, 140 * k), RightLowerArm=(0, 26 * k * math.sin(t * 9), 0), Head=C.lean(-4, 10)).face("smile")
    dog.at(ROOM - 1.2, -0.95, 0.02, -70).run(t * 1.1, 0)
    dog.items["tail"].rotation_euler.z = 0.6 * math.sin(t * 16)
    look((ROOM + 1.5 - 0.35 * u, -1.55 + 0.2 * u, 1.55), (ROOM - 2.6, 0.18, 1.45), 30)


def storm(t, u):
    reset("town", "storm")
    street_lights((4, 5), power=200)
    look((-2.2 + 0.3 * u, -13 + 1.2 * u, 2.2), (6.0, 1.5, 3.3), 27, roll=2, shake=0.03, t=t)
    lightning(t, (0.35, 0.55, 1.6)), raining(t, 14)


def dog_runs(t, u):
    reset("town", "storm")
    hero(WARM, 0.8)
    spot((7.7, 1.4, 2.3), (1, 0.75, 0.4), 130)
    k = ease(min(1, u * 1.1))
    x, y = 8.4 - 6.4 * k, 1.4 - 1.6 * k * k
    dog.at(x, y, 0.42 if x > 6.9 else 0.14 if x > 3.2 else 0.03, -90 + 12 * k).run(t * 2.6, 50)
    if u > 0.45:
        max_.at(8.3, 1.4, 0.42, -90).pose(stand(t), LeftUpperArm=C.limb("Left", 85, 8), RightUpperArm=C.limb("Right", 30, 20)).face("shock")
    look((1.0, -2.6 + 0.4 * u, 0.62), (6.3 - 2.6 * k, 0.9, 0.95 - 0.35 * k), 28, shake=0.02, t=t)
    lightning(t, (1.2,)), raining(t)


def max_runs(t, u):
    reset("town", "storm")
    y = 3 + 4.6 * t
    street_lights((3, y), power=240)
    max_.at(0.3, y, 0.03, 180).pose(C.run(t / 0.52 % 1)).face("worried")
    spot((-1.0, y + 3.2, 2.4), (0.75, 0.86, 1), 230)
    look((-0.8, y + 3.7, 0.85), (0.45, y, 1.1), 30, roll=-3, shake=0.05, t=t)
    lightning(t, (0.5,)), raining(t)


def max_woods(t, u):
    reset("woods", "storm", 0)
    y = WOODS + 14 - 4.4 * t
    max_.at(0.3, y, 0, 0).pose(C.run(t / 0.52 % 1)).face("worried")
    spot((-1.6, y + 3.0, 3.2), (0.65, 0.8, 1), 330)
    look((-1.0, y + 4.6, 1.7), (0.3, y - 4, 1.0), 26, shake=0.06, t=t)
    lightning(t, (0.7, 0.85)), raining(t)


def blackout(t, u):
    reset("town", "storm")
    street_lights((0, 10), power=0)
    alive = 0
    for i, pos in enumerate(sorted(LAMPS, key=lambda q: -q[1])):
        on = u < 0.30 + 0.028 * i
        alive += on
        set_halo(lamp_halos[pos], WARM, 0.8 if on else 0)
    share = alive / len(LAMPS)
    K.set_glow("Lamp", WARM, 2.6 * share)
    for n in SPECIAL.values():
        K.set_glow(n, WARM, 2.6 * share)
    K.set_glow("Window", (1.0, 0.74, 0.36), 1.1 if u < 0.42 else 0.0)
    hero(WARM, 1.0 if u < 0.80 else 0.0)
    for o, pos in zip(street, sorted(LAMPS, key=lambda q: abs(q[1] - 6))):
        o.data.energy = 260 * share
    look((-1.5 + 0.6 * u, -27 + 3 * u, 14.5), (0.8, 20, 0.5), 30)
    lightning(t, (0.75,)), raining(t)


def goes_black(t, u):
    reset("town", "storm", 0.0)
    on = 1.0 if u < 0.38 or 0.45 < u < 0.52 else 0.0
    hero(WARM, 0.9 * on)
    look((2.3, -5.8 + 0.4 * u, 3.3), (4.5, -2.1, 4.3), 46)
    raining(t)


DEN = WOODS + 6.0


def found_him(t, u):
    reset("woods", "dark", 0)
    spot((2.3, DEN - 2.6, 3.2), (0.55, 0.70, 1), 330)
    max_.at(0, DEN, 0, 15).pose(kneel(), Head=C.lean(2, 45 * math.sin(t * 1.7))).face("worried")
    dog.at(-0.06, DEN - 0.55, 0.0, 95).run(0, 0)
    dog.items["tail"].rotation_euler.z = 0.5 * math.sin(t * 14)
    look((1.5 - 0.5 * u, DEN - 4.4 + 0.3 * u, 1.15), (0, DEN, 1.0), 27)
    raining(t)


def please(t, u):
    reset("woods", "dark", 0)
    spot((1.2, DEN - 2.4, 1.9), (0.62, 0.76, 1), 190)
    max_.at(0, DEN, 0, 8).pose(kneel(), Head=C.lean(12 + 2 * math.sin(t * 2), 6)).face("cry")
    dog.at(-0.04, DEN - 0.52, 0.02, 95).run(0, 0)
    dog.items["head"].rotation_euler = (0, 0, -0.5)
    look((0.55, DEN - 2.55 + 0.35 * u, 1.05), (0, DEN, 0.98), 34)
    raining(t)


def far_light(t, u):
    reset("woods", "dark", 0)
    k = ease((u - 0.45) / 0.12)
    hero(BLUE, 1.5 * k, "woods", halo=2.2 * k)
    hero_light.data.energy = 9000 * k
    hero_halo.scale = (2.6,) * 3
    max_.at(0.2, DEN, 0, 178 if u > 0.72 else 150).pose(kneel(), Head=C.lean(-3, 0)).face("look")
    dog.at(0.85, DEN + 0.25, 0.0, 180).run(0, 0)
    spot((-1.5, DEN - 3, 2.8), (0.5, 0.65, 1), 130)
    look((-0.5, DEN - 4.6 + 0.5 * u, 1.75), (0.1, DEN + 12, 2.1), 28)
    raining(t)


def is_blue(t, u):
    reset("town", "dark", 0.0)
    p = 1.6 + 1.2 * ease(u * 1.5)
    hero(BLUE, p + 0.1 * math.sin(t * 30), halo=1.3 + 1.2 * u)
    hero_halo.scale = (1.8 + 0.8 * u,) * 3
    look((2.7 - 0.2 * u, -5.0 - 0.3 * u, 3.7), (4.5, -2.1, 4.35), 50)
    raining(t)


def beams_on(k, t):
    for i, b in enumerate(beams):
        ang = (i - 2) * 0.085 + 0.012 * math.sin(t * 1.3 + i)
        src = Vector((0, WOODS + 46, 5.85))
        d = Vector((math.sin(ang), -math.cos(ang), -0.095)).normalized()
        b.rotation_euler = (-d).to_track_quat("Z", "Y").to_euler()
        b.location = src + d * 20
        set_halo(b, BLUE, (0.30 + 0.06 * math.sin(t * 2 + i * 2)) * k)


def through_trees(t, u):
    reset("woods", "dark", 0)
    k = ease(u / 0.75)
    hero(BLUE, 1 + 2 * k, "woods", halo=2 + 3 * k)
    hero_halo.scale = (2.6 + 4 * k,) * 3
    hero_light.data.energy = 9000 + 42000 * k
    beams_on(k, t)
    max_.at(0.1, DEN - 0.6, 0, 178).pose(stand(t), LeftUpperArm=C.limb("Left", 0, 10)).face("look")
    spot((-1.6, DEN - 4, 3.2), (0.5, 0.68, 1), 50 + 170 * k)
    dog.at(0.95, DEN - 0.5, 0, 175).run(0, 0)
    dog.items["tail"].rotation_euler.z = 0.6 * math.sin(t * 15)
    look((0.35, DEN - 6.2 + 0.9 * u, 1.35), (0.1, DEN + 14, 3.1), 27)


def walk_out(t, u):
    reset("woods", "dark", 0)
    hero(BLUE, 3, "woods", halo=3.5)
    hero_halo.scale = (5.5,) * 3
    hero_light.data.energy = 60000
    beams_on(0.9, t)
    y = DEN + 1.5 + 1.7 * t
    max_.at(0.2, y, 0, 180).pose(C.walk(t / 0.75 % 1)).face("grin")
    dog.at(1.05, y + 0.5, 0, 180).run(t * 1.9, 32)
    spot((-1.4, y + 3.0, 2.4), (0.55, 0.76, 1), 420)
    look((-1.5, y + 4.0, 1.0), (0.45, y, 1.0), 30)


def home(t, u):
    reset("town", "night", 0.0)
    f = 2.0 + 0.1 * math.sin(t * 6)
    hero(BLUE, f, halo=1.5)
    hero_halo.scale = (2.3,) * 3
    hero_light.data.energy = 1500
    k = min(1, u / 0.72)
    y = -9.4 + 4.6 * k
    walking = k < 1
    max_.at(3.8, y, 0.12, 172).pose(C.walk(t / 0.75 % 1) if walking else stand(t), **({} if walking else {"Head": C.lean(-22)})).face("smile")
    dog.at(4.75, y + 0.45, 0.12, 180).run(t * 1.9, 32 if walking else 0)
    spot((2.2, -11.0, 3.0), (0.6, 0.76, 1), 190)
    look((2.0, -13.4 + 1.4 * u, 1.55), (4.6, -2.6, 2.35), 27)


def worker_comes(t, u):
    reset("town", "day")
    wires.hide_render = False
    k = min(1, u / 0.6)
    worker.at(2.0 + 1.25 * k, -4.6 + 1.5 * k, 0.03 if k < 0.8 else 0.12, 135).pose(C.walk(t / 0.8 % 1) if k < 1 else stand(t), **({} if k < 1 else {"Head": C.lean(-24)})).face("smile")
    look((0.9, -8.6 + 0.6 * u, 1.35), (4.2, -2.4, 2.35), 28)


def worker_shocked(t, u):
    reset("town", "day")
    k = ease(u / 0.25)
    worker.at(3.45, -3.6, 0.12, 25).pose(stand(t), Head=C.lean(4, 12 * math.sin(t * 5) * k), RightUpperArm=C.limb("Right", 40 * k, 120 * k), RightLowerArm=(0, -75 * k, 0)).face("shock")
    look((4.4, -6.7 + 0.2 * u, 1.75), (3.5, -3.6, 1.6), 36)


def cut_wires(t, u):
    reset("town", "day")
    wires.hide_render = False
    look((HERO[0] - 1.45 + 0.35 * u, HERO[1] - 0.45, 1.2), (HERO[0] - 0.17, HERO[1] - 0.02, 1.05), 60)


def hug(t, u):
    reset("town", "day")
    k = ease(u / 0.35)
    s = 2 * math.sin(t * 2.4)
    arms = {q + "UpperArm": (-(84 * k), 0, (-34 if q == "Left" else 34) * k) for q in ("Left", "Right")}
    arms.update({q + "LowerArm": (0, 0, (-45 if q == "Left" else 45) * k) for q in ("Left", "Right")})
    max_.at(HERO[0] - 0.42, HERO[1] - 0.06, 0.12, 90).pose(stand(t), UpperTorso=C.lean(3, s), Head=C.lean(2, -38 * k), **arms).face("peace" if u > 0.25 else "smile")
    dog.at(3.2, -3.1, 0.12, 140).run(0, 0)
    dog.items["tail"].rotation_euler.z = 0.6 * math.sin(t * 15)
    look((2.6 + 0.2 * u, -5.2 + 0.2 * u, 1.05), (4.15, -2.2, 1.35), 32)


def walks_off(t, u):
    reset("town", "gold")
    y = 0.4 + 1.25 * t
    turn = ease((u - 0.45) / 0.12)
    wave = C.wave(0.2 + 0.6 * ((t * 0.6) % 1))
    p = C.walk(t / 0.8 % 1) if turn < 0.5 else {**stand(t), "RightUpperArm": wave["RightUpperArm"], "RightLowerArm": wave["RightLowerArm"], "Head": C.lean(-12)}
    stop = 0.4 + 1.25 * min(t, 0.5 * t / max(u, 1e-3))
    max_.at(4.0, min(y, stop), 0.12, 180 * (1 - turn) + 14 * turn).pose(p).face("smile")
    dog.at(4.9, min(y, stop) + 0.6, 0.12, 180 - 40 * turn).run(t * 1.8, 32 if turn < 0.5 else 0)
    look((3.3, -5.6, 3.1), (4.35, 3.0, 1.35), 32)  # over the light's own shoulder


def i_know(t, u):
    reset("town", "gold")
    hero(WARM, 0.0)
    look((2.5 + 0.35 * u, -5.2 + 0.6 * u, 3.75), (4.5, -2.1, 4.35), 48)


def never_broken(t, u):
    reset("town", "night", 1.0)
    street_lights((-3, 14), power=130)
    k = ease((u - 0.25) / 0.45)
    hero(mix(WARM, BLUE, k), 0.6 + 0.8 * k, halo=0.5 + 0.6 * k)
    look((1.2 - 0.7 * u, -8.4 - 0.8 * u, 3.0), (6.4, -1.4, 3.9), 31)


def asleep(t, u):
    reset("room", "night", 1.0)
    hero(BLUE, 1.2 + 0.12 * math.sin(t * 1.8), "room", halo=1.2)
    hero_light.data.energy = 1500
    spot((ROOM - 2.2, 0.0, 2.1), (0.45, 0.70, 1.0), 420, 0.5)
    blanket.hide_render = False
    max_.at(ROOM + 0.72, 1.9, 0.94, 0).pose({}, LeftUpperArm=C.limb("Left", 0, 4), Head=C.lean(28)).face("peace")
    max_.rig.rotation_euler = (math.radians(-90), 0, math.radians(-90))
    dog.at(ROOM + 1.0, 2.3, 0.98 + 0.008 * math.sin(t * 2.4), -40).run(0, 0)
    for n in ("fl", "fr", "bl", "br"):
        dog.items[n].hide_render = True
    look((ROOM + 0.05 - 1.6 * ease(u), 1.0 - 0.7 * ease(u), 2.35), (ROOM + 1.62, 1.78, 0.98), 34)  # what the light sees


SHOTS = [(1, .5, aerial), (1, .5, under_lamp), (2, 1, turns_blue), (3, 1, rosie_ball), (4, .38, truck_comes), (4, .62, truck_stops), (5, 1, omar_lost), (6, 1, omar_led),
         (7, .52, max_looks_up), (7, .48, max_light), (8, 1, kids_laugh), (9, 1, max_shrug), (10, 1, room_wave), (11, 1, storm), (12, 1, dog_runs), (13, .5, max_runs), (13, .5, max_woods),
         (14, 1, blackout), (15, 1, goes_black), (16, 1, found_him), (17, 1, please), (18, 1, far_light), (19, 1, is_blue), (20, 1, through_trees), (21, .5, walk_out), (21, .5, home),
         (22, 1, worker_comes), (23, .42, worker_shocked), (23, .58, cut_wires), (24, 1, hug), (25, 1, walks_off), (26, 1, i_know), (27, 1, never_broken), (28, 1, asleep)]

# ================================================================ render
scene.render.engine = "CYCLES"
cy = scene.cycles
cy.device, cy.samples, cy.use_denoising = "CPU", a.samples, True
cy.use_adaptive_sampling = False
cy.max_bounces, cy.diffuse_bounces, cy.glossy_bounces, cy.transmission_bounces, cy.transparent_max_bounces = 2, 1, 1, 0, 12
cy.caustics_reflective = cy.caustics_refractive = False
cy.sample_clamp_indirect = 3
cy.denoising_quality, cy.denoising_prefilter = "FAST", "FAST"
scene.render.use_persistent_data = True
if a.threads:
    scene.render.threads_mode, scene.render.threads = "FIXED", a.threads
w, h = (int(x) for x in a.size.split("x"))
scene.render.resolution_x, scene.render.resolution_y = w, h
scene.view_settings.view_transform = "Standard"
scene.view_settings.look = "None"
scene.render.image_settings.file_format = "JPEG"
scene.render.image_settings.quality = 95

lines = json.loads(Path(a.timeline).read_text())
wanted = [s for s in a.shots.split(",") if s]
part, parts = (int(x) for x in a.part.split("/"))
edit, frame = [], 0
for line, share, fn in SHOTS:
    q = lines[line - 1]
    before = sum(s for l, s, f in SHOTS[:len(edit)] if l == line)
    f0 = round((q["shotStart"] + (q["shotEnd"] - q["shotStart"]) * before) * a.fps)
    f1 = round((q["shotStart"] + (q["shotEnd"] - q["shotStart"]) * (before + share)) * a.fps)
    edit.append((fn, f0, f1))
(out / "edit.json").write_text(json.dumps([{"shot": f.__name__, "from": x, "to": y} for f, x, y in edit]))
for n, (fn, f0, f1) in enumerate(edit):
    if wanted and fn.__name__ not in wanted:
        continue
    frames = [f0 + int((f1 - f0) * a.still)] if a.still is not None else range(f0, f1)
    for f in frames:
        if a.still is None and f % parts != part:
            continue
        target = out / (f"still_{n:02d}_{fn.__name__}.jpg" if a.still is not None else f"f{f:05d}.jpg")
        if a.still is None and target.exists():
            continue
        t = (f - f0) / a.fps
        fn(t, t * a.fps / max(1, f1 - f0))
        finish()
        scene.render.filepath = str(target)
        bpy.ops.render.render(write_still=True)
print("FILM_DONE")
