"""The megalodon short, half real and half cartoon: film.py with a big amber eye, bolder colours and brighter water.

python film.py shark.npz <out dir> <width> <height> <samples> <frames: 1,2,3 or start:end:step>
LOOK=clay|skin renders still views of the model instead of the film.
"""
import math
import os
import sys
import time

import bpy
import numpy as np
from mathutils import Matrix, Vector

NPZ, OUT, W, H, SPP, FR = sys.argv[-6], sys.argv[-5], int(sys.argv[-4]), int(sys.argv[-3]), int(sys.argv[-2]), sys.argv[-1]
LOOK = os.environ.get("LOOK", "")
FPS, L = 24, 16.0
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from profile_curves import HINGE, MID, SHUT  # noqa: E402

bpy.ops.wm.read_factory_settings(use_empty=True)
SC = bpy.context.scene
DATA = np.load(NPZ)


def link(o):
    SC.collection.objects.link(o)
    return o


def mesh(name, v, f, smooth=True):
    v, f = np.asarray(v, np.float32), np.asarray(f, np.int32)
    m = bpy.data.meshes.new(name)
    m.vertices.add(len(v))
    m.vertices.foreach_set("co", v.ravel())
    m.loops.add(f.size)
    m.loops.foreach_set("vertex_index", f.ravel())
    m.polygons.add(len(f))
    m.polygons.foreach_set("loop_start", np.arange(0, f.size, f.shape[1], dtype=np.int32))
    m.update(calc_edges=True)
    m.polygons.foreach_set("use_smooth", np.full(len(f), smooth))
    return link(bpy.data.objects.new(name, m))


def attr(o, name, kind, values):
    a = o.data.attributes.new(name, kind, "POINT")
    a.data.foreach_set({"FLOAT": "value", "FLOAT_VECTOR": "vector", "FLOAT_COLOR": "color"}[kind], np.asarray(values, np.float32).ravel())


def smooth(x, a=0., b=1.):
    x = np.clip((x - a) / (b - a), 0, 1)
    return x * x * (3 - 2 * x)


def ease(x, a=0., b=1.):
    return float(smooth(x, a, b))


def lin(c):
    return tuple(x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in c)


# ------------------------------------------------------------------ node helper
class N:
    def __init__(self, t):
        self.t = t

    def __call__(self, kind, _in=None, **k):
        n = self.t.nodes.new("ShaderNode" + kind)
        for a, b in k.items():
            setattr(n, a, b)
        for a, b in (_in or {}).items():
            if isinstance(b, bpy.types.NodeSocket):
                self.t.links.new(b, n.inputs[a])
            else:
                n.inputs[a].default_value = b
        return n

    def m(self, op, a, b=0., c=None):
        return self("Math", {0: a, 1: b, **({2: c} if c is not None else {})}, operation=op).outputs[0]

    def ramp(self, x, a, b, lo=0., hi=1.):
        return self("MapRange", {0: x, 1: a, 2: b, 3: lo, 4: hi}, interpolation_type="SMOOTHSTEP").outputs[0]

    def mix(self, f, a, b, blend="MIX"):
        return self("Mix", {"Factor": f, 6: a, 7: b}, data_type="RGBA", blend_type=blend).outputs[2]

    def noise(self, v, scale, detail=3, rough=.55, **k):
        return self("TexNoise", {"Vector": v, "Scale": scale, "Detail": detail, "Roughness": rough}, **k).outputs[0]


# ------------------------------------------------------------------ the water
SUN = Vector((.30, .42, 1)).normalized()
TIME = []


def clock(n, k=1.):
    v = n.t.nodes.new("ShaderNodeValue")
    TIME.append((v, k))
    return v.outputs[0]


def water_colour(n, d):
    """what open water looks like in direction d: near black below, blue-green level, bright toward the sun"""
    z = n("SeparateXYZ", {0: d}).outputs[2]
    e = n("ValToRGB", {0: n("MapRange", {0: z, 1: -1., 2: 1.}).outputs[0]})
    cr = e.color_ramp
    cr.interpolation = "B_SPLINE"
    cr.elements[0].position, cr.elements[0].color = .10, (.002, .020, .050, 1)
    cr.elements[1].position, cr.elements[1].color = 1., (.09, .42, .52, 1)
    for p, c in ((.36, (.003, .042, .095)), (.52, (.006, .115, .200)), (.68, (.018, .230, .330)), (.84, (.040, .290, .400))):
        cr.elements.new(p).color = (*c, 1)
    sx = SUN.orthogonal().normalized()
    sy = SUN.cross(sx)
    dot = [n("VectorMath", {0: d, 1: tuple(q)}, operation="DOT_PRODUCT").outputs["Value"] for q in (SUN, sx, sy)]
    ang = n.m("ARCTAN2", dot[1], dot[2])
    ring = n("CombineXYZ", {0: n.m("COSINE", ang), 1: n.m("SINE", ang), 2: clock(n, .10)}).outputs[0]
    shafts = n.ramp(n.noise(ring, 5.5, 3, .6), .40, .68)
    up = n.m("MAXIMUM", dot[0], 0)
    glow = n.m("MULTIPLY", n.m("POWER", up, 5), n.m("MULTIPLY_ADD", shafts, .20, .03))
    core = n.m("MULTIPLY", n.m("POWER", up, 90), .95)
    g = n.m("ADD", glow, core)
    return n.mix(1., e.outputs[0], n("CombineColor", {0: n.m("MULTIPLY", g, .55), 1: g, 2: n.m("MULTIPLY", g, 1.02)}).outputs[0], "ADD")


FOG = []


def finish_material(name, build, thin=1., veil=None):
    """a surface seen through water: it loses red first, then fades into the water colour behind it"""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    t = m.node_tree
    t.nodes.clear()
    n = N(t)
    b = n("BsdfPrincipled")
    col = build(n, b)
    dist = n("CameraData").outputs["View Distance"]
    k = t.nodes.new("ShaderNodeValue")
    FOG.append((k, thin))
    loss = [n.m("EXPONENT", n.m("MULTIPLY", dist, q)) for q in (-.075, -.012, -.006)]
    col = n.mix(1., col, n("CombineColor", {0: loss[0], 1: loss[1], 2: loss[2]}).outputs[0], "MULTIPLY")
    t.links.new(col, b.inputs["Base Color"])
    fac = n.m("SUBTRACT", 1, n.m("EXPONENT", n.m("MULTIPLY", dist, k.outputs[0])))
    fac = n.m("MULTIPLY", fac, n("LightPath").outputs["Is Camera Ray"])
    d = n("VectorMath", {0: n("NewGeometry").outputs["Incoming"], 1: (-1, -1, -1)}, operation="MULTIPLY").outputs[0]
    n("OutputMaterial", {0: n("MixShader", {0: fac, 1: b.outputs[0], 2: n("Emission", {0: water_colour(n, d), 1: veil(n) if veil else 1.}).outputs[0]}).outputs[0]})
    m.cycles.emission_sampling = "NONE"
    return m


# ------------------------------------------------------------------ skin
def skin(n, b):
    p = n("Attribute", attribute_name="rest").outputs["Vector"]
    a = n("SeparateColor", {0: n("Attribute", attribute_name="paint").outputs["Color"]}).outputs
    c = n("SeparateColor", {0: n("Attribute", attribute_name="paint2").outputs["Color"]}).outputs
    long = n("VectorMath", {0: p, 1: (.35, 1, 1)}, operation="MULTIPLY").outputs[0]
    big, mid, fine = n.noise(long, .9, 5, .6), n.noise(long, 5., 6, .68), n.noise(p, 34, 4, .7)
    # the back/belly border is sharp but ragged
    edge = n.m("ADD", a[0], n.m("ADD", n.m("MULTIPLY_ADD", n.noise(long, 2.6, 7, .66), .20, -.10), n.m("MULTIPLY_ADD", big, .16, -.08)))
    back = n.ramp(edge, .465, .535)
    e = n("ValToRGB", {0: n.m("ADD", n.m("MULTIPLY", big, .55), n.m("MULTIPLY", mid, .45))}).outputs[0]
    cr = e.node.color_ramp
    cr.elements[0].position, cr.elements[0].color = .30, (.030, .058, .088, 1)
    cr.elements[1].position, cr.elements[1].color = .72, (.105, .175, .235, 1)
    e2 = n("ValToRGB", {0: n.m("ADD", n.m("MULTIPLY", mid, .7), n.m("MULTIPLY", big, .3))}).outputs[0]
    cr = e2.node.color_ramp
    cr.elements[0].position, cr.elements[0].color = .25, (.56, .56, .52, 1)
    cr.elements[1].position, cr.elements[1].color = .65, (.78, .77, .71, 1)
    col = n.mix(back, e2, e)
    # small nicks and pale flecks
    v = n("TexVoronoi", {"Vector": n("VectorMath", {0: p, 1: (.6, 1.5, 1.5)}, operation="MULTIPLY").outputs[0], "Scale": 3.1})
    fleck = n.m("MULTIPLY", n.ramp(v.outputs["Distance"], .10, .04), n.ramp(n.noise(p, .8, 2), .50, .62))
    col = n.mix(n.m("MULTIPLY", fleck, .12), col, (.33, .34, .33, 1))
    col = n.mix(n.m("MULTIPLY", a[1], n.ramp(n.noise(p, 9, 4), .30, .55, .35, .9)), col, (.40, .385, .37, 1))
    # sensing pores on the snout
    q = n("TexVoronoi", {"Vector": p, "Scale": 27.}).outputs["Distance"]
    pore = n.m("MULTIPLY", n.ramp(q, .22, .10), n.m("MULTIPLY", c[1], n.ramp(n.noise(p, 3.5, 2), .42, .62)))
    col = n.mix(n.m("MULTIPLY", pore, .45), col, (.02, .02, .02, 1))
    # gums and mouth
    flesh = n.mix(n.ramp(mid, .35, .65), (.45, .050, .060, 1), (.72, .17, .17, 1))
    col = n.mix(a[2], col, flesh)
    dark = n.m("SUBTRACT", 1, c[0])
    col = n.mix(1., col, n("CombineColor", {0: dark, 1: dark, 2: dark}).outputs[0], "MULTIPLY")
    n.t.links.new(n.m("ADD", n.m("MULTIPLY_ADD", mid, .25, .40), n.m("MULTIPLY", a[2], -.22)), b.inputs["Roughness"])
    b.inputs["Specular IOR Level"].default_value = .32
    h = n.m("ADD", n.m("MULTIPLY", mid, .55), n.m("MULTIPLY", fine, .16))
    h = n.m("SUBTRACT", h, n.m("MULTIPLY", pore, .35))
    n.t.links.new(n("Bump", {"Height": h, "Strength": .40, "Distance": .05}).outputs[0], b.inputs["Normal"])
    return col


def tooth_mat(n, b):
    u = n("Attribute", attribute_name="along").outputs["Fac"]
    p = n("Attribute", attribute_name="rest").outputs["Vector"]
    b.inputs["Roughness"].default_value = .30
    b.inputs["Subsurface Weight"].default_value = .0
    col = n.mix(n.ramp(n.m("ADD", u, n.m("MULTIPLY_ADD", n.noise(p, 9, 4), .5, -.25)), .05, .55), (.66, .56, .40, 1), (.92, .90, .82, 1))
    return n.mix(n.ramp(u, .20, .06), col, (.26, .075, .065, 1))


def flat(c, rough=.5, spec=.5):
    def f(n, b):
        b.inputs["Roughness"].default_value = rough
        b.inputs["Specular IOR Level"].default_value = spec
        return n("RGB").outputs[0] if c is None else n.mix(0., (*lin(c), 1), (0, 0, 0, 1))
    return f


def throat(n):
    """the water inside the mouth is in shadow, so it must not glow like open water"""
    a, c = (n("SeparateColor", {0: n("Attribute", attribute_name=q).outputs["Color"]}).outputs for q in ("paint", "paint2"))
    return n.m("SUBTRACT", 1, n.m("MULTIPLY", n.m("MULTIPLY", a[2], c[0]), .92))


SKIN = finish_material("Skin", skin, veil=throat)
TOOTH = finish_material("Tooth", tooth_mat)
def eye_mat(n, b):
    p = n("SeparateXYZ", {0: n("Attribute", attribute_name="rest").outputs["Vector"]}).outputs
    dx, dz = n.m("SUBTRACT", p[0], float(DATA["eye"][0])), n.m("SUBTRACT", p[2], float(DATA["eye"][2]))
    r = n.m("SQRT", n.m("ADD", n.m("POWER", dx, 2), n.m("POWER", dz, 2)))
    slit = n.m("SQRT", n.m("ADD", n.m("POWER", n.m("MULTIPLY", dx, 2.6), 2), n.m("POWER", dz, 2)))
    col = n.mix(n.ramp(r, .05, .135), (1., .62, .06, 1), (.85, .16, .01, 1))
    col = n.mix(n.ramp(r, .135, .155), col, (.012, .012, .016, 1))
    col = n.mix(n.ramp(slit, .115, .095), col, (.004, .004, .006, 1))
    b.inputs["Roughness"].default_value = .06
    n.t.links.new(col, b.inputs["Emission Color"])
    b.inputs["Emission Strength"].default_value = .55
    return col


EYE = finish_material("Eye", eye_mat, veil=lambda n: .30)

SCARS = [((.55, .30), (1.35, .52), .016, 1), ((.9, .10), (1.5, .16), .012, 1), ((2.2, .75), (3.2, .15), .020, 1), ((2.35, .85), (3.35, .28), .014, 1), ((5.2, .9), (7.0, .30), .026, 1),
         ((5.5, 1.0), (7.3, .45), .018, 1), ((5.7, .5), (6.9, .05), .014, 1), ((8.4, .2), (9.6, .75), .02, 1), ((1.1, .2), (2.4, .7), .016, -1), ((6.2, .7), (7.8, .0), .024, -1)]


def paint(v, no):
    x, y, z = v.T
    ay = np.abs(y)
    line = np.interp(x, [0, .5, 1.6, 2.7, 3.6, 5, 8, 11, 14], [.02, .0, .06, -.12, .10, -.22, -.30, -.12, -.1])
    back = .5 + (z - line) * .85 + no[:, 2] * .05
    # fins: dark above, pale below, black tips under the front pair
    pec = smooth(ay, 1.45, 2.15) * smooth(-z, .55, .85) * (x > 4) * (x < 9)
    back = back + pec * (.5 + no[:, 2] * .9 + .5 * smooth(ay, 4.1, 4.7) - back)
    back = np.where((x > 14.0) | (z > 1.62), .9, back)
    back = np.where((x > 9) & (x < 13) & (z < -.95), .5 + .3 * no[:, 2], back)
    scar = np.zeros(len(v))
    for a, b, w, s in SCARS:
        a, b = np.array(a), np.array(b)
        d = b - a
        t = np.clip(((x - a[0]) * d[0] + (z - a[1]) * d[1]) / (d @ d), 0, 1)
        wob = .018 * np.sin(t * 9 + a[0] * 7)
        r = np.hypot(x - a[0] - t * d[0], z - a[1] - t * d[1] + wob)
        scar = np.maximum(scar, np.exp(-(r / w) ** 2) * np.sin(np.pi * np.clip(t, .02, .98)) ** .4 * (y * s > .2) * (ay < 1.84))
    # inside of the mouth: anything behind the line of the lips
    from profile_curves import arch, skin_y
    gx, gy = arch(.075)
    half = np.interp(x, gx[len(gx) // 2:], gy[len(gy) // 2:], left=0, right=0)
    half = np.where(x > 2.55, .80 * np.asarray(skin_y(np.clip(x, 0, 15))), half)
    inside = (x > 1.12) & (x < 7.6) & (ay < half) & (np.abs(z - MID(x)) < .95) * np.where(x < 1.5, z > MID(x) - .20, True)
    r = np.sqrt((y / prof("wid", x)) ** 2 + (z / np.where(z > 0, prof("top", x), prof("bot", x))) ** 2)
    deep = smooth(1 - r, .03, .07)
    red = inside * np.where(x > 2.55, deep, np.maximum(deep, smooth(.20 - np.abs(z - MID(x)), 0, .05)))
    red = red * np.where(x > 1.5, smooth(1 - r, .02, .06), 1)
    dark = inside * smooth(1 - r, .08, .2) * smooth(x, 1.9, 3.6) * .97
    gill = np.zeros(len(v))
    g = (x - 3.62 - .22 * (z + .15) ** 2 + .10 * z) / .26
    for k in range(5):
        gill = np.maximum(gill, np.exp(-((g - k) / .10) ** 2) * smooth(.98 - .05 * k - np.abs(z + .12), 0, .25) * (ay > .5) * (ay < 1.84))
    dark = np.maximum(dark, gill * .80)
    nos = np.exp(-(((x - .50) / .06) ** 2 + ((z + .13) / .07) ** 2)) * (ay > .24) * (ay < .56)
    dark = np.maximum(dark, nos * .85)
    e = DATA["eye"]
    r = np.sqrt((x - e[0]) ** 2 + (z - e[2]) ** 2) * (1 + 9. * (ay < .5))
    dark = np.maximum(dark, .75 * smooth(.25 - r, 0, .06))
    dark = np.maximum(dark, .58 * pec * smooth(no[:, 2], .1, .6))
    pores = smooth(1.5 - x, 0, .5) * (1 - red)
    one = np.ones(len(v))
    return np.c_[back, scar, red, one], np.c_[dark, pores, 0 * one, one]


_CURVES = {}


def prof(name, x):
    import profile_curves as pc
    return pc.prof(getattr(pc, name), x)


V0 = DATA["v"].astype(np.float64)
shark = mesh("Shark", V0, DATA["f"][:, ::-1])
no = np.empty(len(V0) * 3, np.float32)
shark.data.vertices.foreach_get("normal", no)
no = no.reshape(-1, 3)
if (no * (V0 * [0, 1, 1])).sum() < 0:
    shark.data.flip_normals()
    no = -no
p1, p2 = paint(V0, no)


def soften(values, rounds):
    """blur paint along the skin so its edges don't show the mesh"""
    from scipy.sparse import coo_matrix
    f, k = DATA["f"], len(V0)
    a = coo_matrix((np.ones(f.size), (f.ravel(), np.roll(f, 1, 1).ravel())), (k, k)).tocsr()
    a = a + a.T
    deg = np.asarray(a.sum(1)).ravel()
    for _ in range(rounds):
        values = .5 * values + .5 * (a @ values) / deg
    return values


p1[:, 2] = soften(p1[:, 2], 10)
p2[:, 0] = soften(p2[:, 0], 3)
attr(shark, "rest", "FLOAT_VECTOR", V0)
attr(shark, "paint", "FLOAT_COLOR", p1)
attr(shark, "paint2", "FLOAT_COLOR", p2)
shark.data.materials.append(SKIN)
T0 = DATA["tv"].astype(np.float64)
teeth = mesh("Teeth", T0, DATA["tf"])
attr(teeth, "along", "FLOAT", DATA["tw"][:, 2])
attr(teeth, "rest", "FLOAT_VECTOR", T0)
teeth.data.materials.append(TOOTH)


def ball(c, r, seg=40, ring=24):
    v, f = [], []
    for j in range(ring + 1):
        for i in range(seg):
            a, b = j * math.pi / ring, i * math.tau / seg
            v.append((c[0] + r * math.sin(a) * math.cos(b), c[1] + r * math.cos(a), c[2] + r * math.sin(a) * math.sin(b)))
    for j in range(ring):
        for i in range(seg):
            f.append((j * seg + i, j * seg + (i + 1) % seg, (j + 1) * seg + (i + 1) % seg, (j + 1) * seg + i))
    return np.array(v), np.array(f)


E0, ef = ball(DATA["eye"] + [0, -.062, 0], .185)
E1, _ = ball((DATA["eye"] + [0, -.062, 0]) * [1, -1, 1], .185)
E0 = np.r_[E0, E1]
eyes = mesh("Eyes", E0, np.r_[ef, ef + len(E1)])
eyes.data.materials.append(EYE)
attr(eyes, "rest", "FLOAT_VECTOR", E0)


# ------------------------------------------------------------------ movement
def jaw_weight(x, z):
    """0 = head, 1 = lower jaw; the skin between them stretches near the hinge"""
    band = .02 + .55 * smooth(x, 1.9, 3.3)
    below = smooth(MID(x) - z, -band, band)
    return below * (1 - smooth(x, 2.5, 5.0))


def snout(x):
    return smooth(4.4 - x, 0, 2.8)


SKINW = (jaw_weight(V0[:, 0], V0[:, 2]), snout(V0[:, 0]), None)
_tx = DATA["tw"][:, 0].astype(float)
TEETHW = (DATA["tw"][:, 1] * (1 - smooth(_tx, 2.5, 5.0)), snout(_tx), 1 - DATA["tw"][:, 1])
EYEW = (np.zeros(len(E0)), snout(np.full(len(E0), DATA["eye"][0])), np.zeros(len(E0)))
_lip = np.exp(-((V0[:, 2] - MID(V0[:, 0])) / .17) ** 2) * (V0[:, 2] > MID(V0[:, 0])) * smooth(V0[:, 0], .7, 1.1) * (1 - smooth(V0[:, 0], 2.0, 2.7))
SKINW = (SKINW[0], SKINW[1], _lip)


def turn(c, w, about, a):
    """rotate in the x-z plane by angle a*w; positive drops the chin"""
    x, z = c[:, 0] - about[0], c[:, 2] - about[1]
    s, k = np.sin(a * w), np.cos(a * w)
    c[:, 0] = about[0] + x * k - z * s
    c[:, 2] = about[1] + z * k + x * s


def pose(phase, gape=0., amp=1., bend=0., lift=None):
    """bend the resting shape: jaw, snout, then the swimming wave that grows toward the tail"""
    lift = gape * .36 if lift is None else lift
    for o, v, (jaw, nose, lip) in ((shark, V0, SKINW), (teeth, T0, TEETHW), (eyes, E0, EYEW)):
        c = v.copy()
        push = lip * max(0., gape) * .16      # the upper jaw slides forward and down as it bites
        c[:, 2] -= push
        c[:, 0] -= push * .55
        turn(c, jaw, HINGE, gape - SHUT)
        turn(c, nose, (4.2, 0.), -lift)
        wide = np.clip(np.abs(v[:, 1]) - 1.5, 0, 4)
        c[:, 2] += .030 * wide ** 2 * math.sin(phase * .5)
        s = c[:, 0] / L
        a = amp * (.05 * (1 - s) + .95 * np.clip(s - .22, 0, 2) ** 1.8)
        k = 4.6
        dy = a * np.sin(phase - k * s) * 1.6 + bend * .02 * (c[:, 0] - 5) ** 2 * np.where(c[:, 0] > 5, 1, .6)
        da = np.gradient(np.array([.05 * (1 - q) + .95 * max(q - .22, 0) ** 1.8 for q in np.linspace(0, 1.2, 200)]), 1.2 / 199)
        slope = (amp * np.interp(s, np.linspace(0, 1.2, 200), da) * np.sin(phase - k * s) - a * k * np.cos(phase - k * s)) * 1.6 / L
        slope += bend * .04 * (c[:, 0] - 5) * np.where(c[:, 0] > 5, 1, .6)
        q = np.arctan(slope)
        y0 = c[:, 1].copy()
        c[:, 1] = y0 * np.cos(q) + dy
        c[:, 0] -= y0 * np.sin(q)
        o.data.vertices.foreach_set("co", c.astype(np.float32).ravel())
        o.data.update()


ROOT = link(bpy.data.objects.new("Root", None))
for o in (shark, teeth, eyes):
    o.parent = ROOT


def aim(o, p, q, roll=0.):
    o.location = p
    o.rotation_euler = ((Vector(q) - Vector(p)).to_track_quat("-Z", "Y").to_matrix().to_4x4() @ Matrix.Rotation(math.radians(roll), 4, "Z")).to_euler()


CAM = link(bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam")))
SC.camera = CAM
CAM.data.sensor_fit, CAM.data.sensor_height, CAM.data.clip_start, CAM.data.clip_end = "VERTICAL", 36, .02, 500

# ------------------------------------------------------------------ light
w = bpy.data.worlds.new("Water")
SC.world = w
w.use_nodes = True
w.node_tree.nodes.clear()
n = N(w.node_tree)
d = n("TexCoord").outputs["Generated"]
see = n("Background", {0: water_colour(n, d), 1: 1.})
z = n("SeparateXYZ", {0: d}).outputs[2]
amb = n("Background", {0: n.mix(n.ramp(z, -.7, .9), (.010, .040, .052, 1), (.26, .56, .62, 1)), 1: 1.05})
n("OutputWorld", {0: n("MixShader", {0: n("LightPath").outputs["Is Camera Ray"], 1: amb.outputs[0], 2: see.outputs[0]}).outputs[0]})
sun = link(bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN")))
sun.data.energy, sun.data.color, sun.data.angle = 6.0, (.60, .95, 1.), math.radians(.45)
sun.rotation_euler = SUN.to_track_quat("Z", "Y").to_euler()

# the lamp on the underwater camera: it only reaches a few metres, and brings back the true colours
lamp = link(bpy.data.objects.new("Lamp", bpy.data.lights.new("Lamp", "POINT")))
lamp.data.color, lamp.data.shadow_soft_size = (1., .86, .70), .12
lamp.parent, lamp.location = CAM, (.55, .75, .15)

# ripples on the surface focus the sun into moving nets of light: a filter only light passes through
gobo = mesh("Ripples", [(-80, -80, 30), (80, -80, 30), (80, 80, 30), (-80, 80, 30)], [(0, 1, 2, 3)])
gm = bpy.data.materials.new("Ripples")
gm.use_nodes = True
gm.node_tree.nodes.clear()
n = N(gm.node_tree)
p = n("NewGeometry").outputs["Position"]
t = clock(n, .55)
warp = n("TexNoise", {"Vector": p, "Scale": .45, "Detail": 2, "W": t}, noise_dimensions="4D").outputs["Color"]
p = n("VectorMath", {0: p, 1: n("VectorMath", {0: warp, 1: (1.9, 1.9, 0)}, operation="MULTIPLY").outputs[0]}, operation="ADD").outputs[0]
net = None
for sc, k in ((1.0, 1.), (1.7, -1.4)):
    q = n("TexVoronoi", {"Vector": p, "Scale": sc, "W": n.m("MULTIPLY", t, k)}, voronoi_dimensions="4D", feature="F1").outputs["Distance"]
    q = n.m("POWER", q, 2.4)
    net = q if net is None else n.m("ADD", n.m("MULTIPLY", n.m("MULTIPLY", net, q), 3.0), n.m("MULTIPLY", n.m("MINIMUM", net, q), 1.5))
f = n.m("MINIMUM", n.m("MULTIPLY_ADD", n.m("POWER", net, 1.5), .60, .07), 1.)
n("OutputMaterial", {0: n("BsdfTransparent", {0: n("CombineColor", {0: f, 1: f, 2: f}).outputs[0]}).outputs[0]})
gobo.data.materials.append(gm)
gobo.visible_camera = gobo.visible_diffuse = gobo.visible_glossy = False


def additive(name, colour, build):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.node_tree.nodes.clear()
    n = N(m.node_tree)
    e = n("Emission", {0: (*colour, 1), 1: n.m("MULTIPLY", build(n), n("LightPath").outputs["Is Camera Ray"])})
    n("OutputMaterial", {0: n("AddShader", {0: e.outputs[0], 1: n("BsdfTransparent").outputs[0]}).outputs[0]})
    m.cycles.emission_sampling = "NONE"
    return m


r = np.random.default_rng(7)
SNOW, bub = [], None
bv, bf = ball((0, 0, 0), 1., 10, 6)
snow = mesh("Snow", bv, bf)
snow.data.materials.append(additive("Snow", (.30, .62, .66), lambda n: n.m("MULTIPLY", n("ObjectInfo").outputs["Random"], .30)))
SNOW = [(snow if k == 0 else link(bpy.data.objects.new("Snow", snow.data)), r.uniform((-1, 0, -1), 1), r.uniform(.25, 1.) ** 2) for k in range(420)]
bv, bf = ball((0, 0, 0), 1., 24, 14)
bub = mesh("Bubble", bv, bf)


def bubble_mat(n):
    edge = n.m("POWER", n("LayerWeight", {"Blend": .5}).outputs["Facing"], 2.2)
    top_ = n.ramp(n("SeparateXYZ", {0: n("NewGeometry").outputs["Normal"]}).outputs[2], .2, 1.)
    return n.m("MULTIPLY", n.m("ADD", n.m("MULTIPLY", edge, .6), .06), n.m("ADD", top_, .25))


bub.data.materials.append(additive("Bubble", (.42, .85, .90), bubble_mat))
BUB = [bub] + [link(bpy.data.objects.new("Bubble", bub.data)) for _ in range(259)]
for o in [q[0] for q in SNOW] + BUB:
    o.visible_shadow = o.visible_diffuse = o.visible_glossy = False


# ------------------------------------------------------------------ the diver, always seen small and against the light
def diver():
    suit = finish_material("Suit", flat((.10, .13, .20), .55))
    tank = finish_material("Tank", flat((.98, .50, .10), .35))
    root = link(bpy.data.objects.new("Diver", None))
    parts = {}

    def limb(name, pts, rad, mat, squash=1., n_=20):
        pts, rad = np.array(pts, float), np.array(rad, float)
        s = np.linspace(0, len(pts) - 1, 9 * (len(pts) - 1) + 1)
        from scipy.interpolate import PchipInterpolator as P
        k = np.arange(len(pts))
        c, rr = P(k, pts)(s), P(k, rad)(s)
        rr = rr * np.sqrt(np.clip(np.minimum(s / .25, (len(pts) - 1 - s) / .25), .0, 1) * .98 + .02)
        d = np.gradient(c, axis=0)
        d /= np.linalg.norm(d, axis=1)[:, None]
        u = np.cross(d, [0, 0, 1.])
        u /= np.linalg.norm(u, axis=1)[:, None] + 1e-9
        v = np.cross(u, d)
        a = np.arange(n_) * math.tau / n_
        ring = c[:, None] + rr[:, None, None] * (u[:, None] * np.cos(a)[None, :, None] + v[:, None] * np.sin(a)[None, :, None] * squash)
        f = [(i * n_ + j, i * n_ + (j + 1) % n_, (i + 1) * n_ + (j + 1) % n_, (i + 1) * n_ + j) for i in range(len(s) - 1) for j in range(n_)]
        o = mesh(name, ring.reshape(-1, 3), f)
        o.data.materials.append(mat)
        o.parent = root
        parts[name] = o
        return o
    limb("torso", [(0, .05, 0), (0, -.18, .01), (0, -.45, .02), (0, -.60, .03)], [.13, .135, .175, .10], suit, .72)
    limb("head", [(0, -.60, .03), (0, -.72, .05), (0, -.84, .05), (0, -.92, .03)], [.06, .10, .115, .06], suit)
    limb("mask", [(-.08, -.90, .02), (0, -.93, .02), (.08, -.90, .02)], [.045, .055, .045], tank)
    limb("bottle", [(0, -.02, .19), (0, -.30, .20), (0, -.56, .19)], [.085, .09, .07], tank)
    limb("hose", [(.03, -.56, .20), (.16, -.72, .13), (.10, -.90, -.03)], [.013, .013, .013], suit)
    for s in (-1, 1):
        limb(f"arm{s}", [(s * .17, -.50, .0), (s * .27, -.36, -.13), (s * .17, -.50, -.30), (s * .05, -.62, -.31)], [.055, .05, .042, .035], suit)
        hip = link(bpy.data.objects.new(f"hip{s}", None))
        hip.parent, hip.location = root, (s * .085, .02, 0)
        for q in (limb(f"leg{s}", [(0, 0, 0), (0, .24, -.02), (0, .46, -.04), (0, .70, .0), (0, .88, .02)], [.095, .085, .06, .058, .035], suit),
                  limb(f"fin{s}", [(0, .84, .02), (s * .02, 1.0, .0), (s * .03, 1.22, -.03), (s * .03, 1.42, -.08)], [.05, .085, .115, .09], suit, .10)):
            q.parent = hip
        parts[f"hip{s}"] = hip
    return root, parts


DIV, DP = diver()

rd = SC.render
rd.engine = "CYCLES"
cy = SC.cycles
cy.device, cy.samples, cy.use_denoising, cy.use_adaptive_sampling = "CPU", SPP, True, False
cy.max_bounces, cy.diffuse_bounces, cy.glossy_bounces, cy.transmission_bounces, cy.transparent_max_bounces = 3, 2, 1, 0, 20
cy.sample_clamp_indirect = 4
rd.resolution_x, rd.resolution_y, rd.fps = W, H, FPS
rd.image_settings.file_format, rd.image_settings.quality = "JPEG", 96
SC.view_settings.view_transform = "AgX"
SC.view_settings.look = "AgX - Medium High Contrast"
SC.view_settings.exposure = .62
if os.environ.get("THREADS"):
    rd.threads_mode, rd.threads = "FIXED", int(os.environ["THREADS"])
os.makedirs(OUT, exist_ok=True)

# ------------------------------------------------------------------ the film
CUTS = [(0, 4.8), (4.8, 8.6), (8.6, 12.0)]
FROTH = np.random.default_rng(3).uniform((0, 0, 0, 0, 0), (1, 1, math.tau, 1, math.tau), (240, 5)).tolist()
SHAKE = [(1.3, .0), (2.9, 1.7), (.7, 4.1), (3.7, 2.2)]


def drift(t, k):
    return sum(math.sin(t * a * (1 + .13 * k) + b + k * 1.9) / (1 + j) for j, (a, b) in enumerate(SHAKE)) * .5


def shot(t0):
    i = next((k for k, (a, b) in enumerate(CUTS) if t0 < b), len(CUTS) - 1)
    t = t0 - CUTS[i][0]
    return i, t, t / (CUTS[i][1] - CUTS[i][0])


def place(at, heading, pitch=0., roll=0.):
    ROOT.location = at
    ROOT.rotation_euler = [math.radians(a) for a in (roll, pitch, heading)]


def stage(t0):
    """put everything where it is at time t0 and return the bubbles and the water's thickness"""
    i, t, u = shot(t0)
    lamp.data.energy = (0, 110, 420)[i]
    bubbles, fog = [], -.045
    CAM.data.dof.use_dof = True
    if i == 0:      # from below: a diver against the light, and something far too big slides over them
        DIV.location = (.10 * drift(t, 1), 1.2 - .20 * t, 6.2 + .10 * math.sin(t * 1.3))
        DIV.rotation_euler = [math.radians(a) for a in (-6 + 3 * math.sin(t), 5 * math.sin(t * .8), 14)]
        place((-11.5 + 4.6 * t, 6.2 - .25 * t, 11.4 - .22 * t), 184, 2, 8 * math.sin(t * .7))
        pose(2.1 * t0, .05, .95)
        aim(CAM, (.25 * drift(t, 0), -5.2 + .25 * t, -.6), (.12 * drift(t, 2), 2.6 + .1 * t, 7.1), 2 * drift(t * .6, 3))
        CAM.data.lens, CAM.data.dof.focus_distance, CAM.data.dof.aperture_fstop = 24, 9.5, 4
        fog = -.026
        for b in range(3):
            born = b * 1.75 + .2
            for k in range(46):
                a = t - born - .010 * k
                if a > 0:
                    h = (k * .618) % 1
                    s = .010 + .034 * ((k * 7) % 11 / 11) ** 2
                    spread = .06 + .16 * a ** .7
                    bubbles.append(((DIV.location.x + .2 + spread * math.sin(k * 2.4 + a * 2) * h, DIV.location.y - .9 + .2 * a + spread * math.cos(k * 2.4) * h, DIV.location.z + .1 + a * (.75 + 5 * s) + .1 * h), s * (1 + .2 * a)))
    elif i == 1:    # it glides past close enough to touch
        DIV.location = (0, 0, -90)
        place((3.3 - 3.75 * t, 3.15 - .05 * t, .10 + .05 * t), 4, -1.5, -4 + 2 * math.sin(t))
        pose(2.1 * t0 + .6, .13 + .035 * math.sin(t * 1.7), .55)
        aim(CAM, (.03 * drift(t, 0), -2.15, -.42 + .03 * drift(t, 1)), (-.35 + .10 * drift(t, 2) + .9 * ease(u, .1, .9), 3, .10 + .05 * drift(t, 4)), 2.2 * drift(t * .7, 3))
        CAM.data.lens, CAM.data.dof.focus_distance, CAM.data.dof.aperture_fstop = 23, 3.7, 4
        fog = -.045
    else:           # it turns and comes for us
        DIV.location = (0, 0, -90)
        k = u ** 1.45
        ny = 18.5 - 23.5 * k
        sway = 1 - ease(k, .3, .9)
        place((.75 * math.sin(t * 1.5 + .4) * sway, ny, -1.5 + 1.32 * ease(k, 0, .8) - .62 * ease(u, .90, 1.)), 90 + 9 * math.sin(t * 1.5 + 1.6) * sway, 3 - 8 * ease(k, .2, .9), 9 * math.sin(t * 1.4) * sway)
        pose(4.6 * t0, .08 + .74 * ease(u, .56, .84) - .25 * ease(u, .965, 1.), 1.05 * (1 - .5 * k))
        s = .5 + 2.4 * ease(u, .6, 1.)
        aim(CAM, (.05 * s * drift(t * 1.6, 0), -3.2 - .6 * k, -.95 + .04 * s * drift(t * 1.6, 1)), (.10 * s * drift(t * 1.5, 2), 6, -.62 + 1.5 * ease(u, .55, .95) + .08 * s * drift(t * 1.5, 4)), 1.8 * s * drift(t, 3))
        CAM.data.lens, CAM.data.dof.focus_distance, CAM.data.dof.aperture_fstop = 27, max(.7, ny + 3.9), 4
        fog = -.060 + .015 * k
        near = max(.45, ny + 1.1 - CAM.location.y)
        lamp.data.energy = min(420, 26 * near ** 2 + 5)      # the camera stops down as it gets close
        for h, g, a, big, wob in FROTH:     # water torn into froth along the head
            on = ease(u, .60 + .25 * h, .75 + .25 * h)
            if on > 0:
                far = .85 + .42 * min(3, 6.5 * g) + 1.3 * h ** 2
                bubbles.append(((ROOT.location.x + far * math.cos(a) + .08 * math.sin(t * 5 + wob), ny + .5 + 6.5 * g, ROOT.location.z + far * math.sin(a) + .08 * math.cos(t * 4 + wob)), on * (.005 + .034 * big ** 5)))
    return bubbles, fog


def dress(t0, bubbles, fog):
    for v, k in TIME:
        v.outputs[0].default_value = t0 * k + 3
    for v, k in FOG:
        v.outputs[0].default_value = fog * k
    for s in (-1, 1):
        DP[f"hip{s}"].rotation_euler = (math.radians(4 + 19 * math.sin(t0 * 3.6 + (0 if s > 0 else math.pi))), 0, 0)
    bpy.context.view_layer.update()
    m = CAM.matrix_world
    for o, p, s in SNOW:
        y = .7 + 11 * p[1] ** 1.3
        x = (p[0] + .02 * t0 * (1 + s) + 1) % 2 - 1
        z = (p[2] - .015 * t0 * (1 + s) + .01 * math.sin(t0 + s * 9) + 1) % 2 - 1
        o.location = m @ Vector((x * y * .48, z * y * .80, -y))
        o.scale = (.0013 * (.5 + s) * (1 + .30 * y),) * 3
    for k, o in enumerate(BUB):
        o.hide_render = k >= len(bubbles)
        if k < len(bubbles):
            (o.location, q) = bubbles[k][0], bubbles[k][1]
            o.scale = (q, q, q * .72)


def shoot(path):
    a = time.time()
    rd.filepath = os.path.abspath(path)
    bpy.ops.render.render(write_still=True)
    print("FRAME", path, round(time.time() - a, 1), flush=True)


if LOOK:
    views = {"side": ((2.2, -7.5, .3), (2.4, 0, 0), 35, 0.), "head": ((-2.2, -4.2, -.1), (1.7, 0, -.1), 45, .12), "bite": ((-3.6, -1.9, -.7), (1.6, 0, -.25), 45, .80), "under": ((-2.6, -2.6, -2.6), (1.7, 0, -.35), 45, .45), "all": ((-7, -19, 1.5), (8, 0, .2), 38, .06), "front": ((-5, 0, -.5), (2, 0, -.3), 40, .82)}
    DIV.location = (0, 0, -90)
    if LOOK == "clay":
        g = bpy.data.materials.new("Clay")
        g.use_nodes = True
        shark.data.materials[0] = g
    for name in FR.split(","):
        p, q, lens, gape = views[name]
        pose(1., gape, .3)
        aim(CAM, p, q)
        CAM.data.lens = lens
        dress(1., [], -.012)
        for o, _, _ in SNOW:
            o.hide_render = True
        shoot(f"{OUT}/{LOOK}_{name}.jpg")
    sys.exit()

for f in ([int(x) for x in FR.split(",")] if ":" not in FR else range(*[int(x) for x in FR.split(":")])):
    path = f"{OUT}/f{f:05d}.jpg"
    if ":" in FR and os.path.exists(path):
        continue
    dress(f / FPS, *stage(f / FPS))
    shoot(path)
