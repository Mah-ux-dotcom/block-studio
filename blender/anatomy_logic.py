"""Muscle definition carved into the mannequin: the grooves an artist draws between muscle groups.

The MakeHuman base body is smooth: its muscle sliders change volume, not definition. Here each groove
(the line between the abs, under the pectorals, the deltoid's edge, the vastus teardrop above the knee...)
is a curve placed from the skeleton, so it follows every height and build. Vertices near a curve are
pushed in along their normal, fading at the curve's ends, and the depth scales with the build: deepest
on lean and muscular men, faint on soft bodies.

Coordinates per region:
  "front"/"back": X = |x| / shoulder half width, Z = 0 at the pelvis joint, 1 at the base of the neck
                  (front faces -Y; a vertex counts by how much it faces that way);
  limbs:          (angle in degrees around the bone, t along it 0..1). Arms measure the angle from the
                  outside of the arm (+ toward the back), legs from the front (+ toward the outside).
Pure numpy so it is tested without Blender.
"""
import math

import numpy as np

MM = 0.001 * 2.5  # depths below are in these units: about 2.5 mm each, tuned on renders
# the pectoral's lower edge (X, Z), from the breastbone rising to the armpit
PEC_EDGE = [(0.02, 0.600), (0.40, 0.585), (0.60, 0.750)]  # level, a corner, then straight up to the armpit
PEC_HEIGHT = 2.6  # the chest plate's height, in MM, before BULGE
PEC_TOP = 0.97  # Z of the collarbone, where the plate has thinned to PEC_THIN of its height
PEC_THIN = 0.9
TRAP_LOWER = 0.034  # metres the top of a man's trapezius is pressed down, between neck and shoulder
SHOULDER_ROUND = 0.045  # metres the top of a man's shoulder cap is pressed in, so it rounds over instead of a shelf
PEC_FLATTEN = 0.6  # share of the chest's forward bulge (past PEC_FLAT_REF) pushed back, men only
PEC_FLAT_CELL = 0.03  # metres the chest's shape is averaged over before flattening
PEC_FLAT_REF = 15  # percentile of the chest's forward positions taken as its plane
# (name, region, points, width m, depth m, who)   who: "all" or "male"
GROOVES = [
    # front torso
    ("linea_alba", "front", [(0, 0.60), (0, 0.38), (0, 0.12)], 0.009, 6.0 * MM, "all"),
    ("sternum", "front", [(0, 0.92), (0, 0.62)], 0.012, 1.5 * MM, "male"),
    ("pec_lower", "front", PEC_EDGE, 0.008, 4.5 * MM, "male"),
    ("abs_1", "front", [(0, 0.49), (0.14, 0.495), (0.24, 0.51)], 0.008, 3.2 * MM, "male"),
    ("abs_2", "front", [(0, 0.385), (0.14, 0.39), (0.23, 0.40)], 0.008, 3.2 * MM, "male"),
    ("abs_3", "front", [(0, 0.28), (0.13, 0.285), (0.21, 0.29)], 0.008, 2.8 * MM, "male"),
    ("abs_4", "front", [(0, 0.175), (0.12, 0.18), (0.18, 0.185)], 0.008, 2.2 * MM, "male"),  # the eighth pair below
    ("semilunaris", "front", [(0.29, 0.56), (0.27, 0.40), (0.24, 0.25), (0.19, 0.12)], 0.010, 5.0 * MM, "male"),
    ("adonis", "front", [(0.45, 0.20), (0.32, 0.10), (0.22, 0.02)], 0.011, 4.0 * MM, "male"),
    ("pec_deltoid", "front", [(0.40, 0.97), (0.50, 0.88), (0.58, 0.76)], 0.014, 4.2 * MM, "male"),
    ("serratus_1", "front", [(0.50, 0.56), (0.56, 0.60)], 0.007, 4.2 * MM, "male"),
    ("serratus_2", "front", [(0.48, 0.48), (0.55, 0.53)], 0.007, 4.2 * MM, "male"),
    ("serratus_3", "front", [(0.46, 0.41), (0.52, 0.45)], 0.007, 4.2 * MM, "male"),
    ("neck_scm", "front", [(0.26, 1.42), (0.18, 1.22), (0.08, 1.03)], 0.009, 4.0 * MM, "all"),
    # back
    ("spine", "back", [(0, 1.15), (0, 0.70), (0, 0.35), (0, 0.0)], 0.012, 7.5 * MM, "all"),
    ("erector", "back", [(0.13, 0.45), (0.12, 0.20), (0.10, 0.0)], 0.014, 3.5 * MM, "male"),
    ("scapula", "back", [(0.22, 0.93), (0.24, 0.75), (0.30, 0.56), (0.40, 0.55), (0.50, 0.62)], 0.013, 6.0 * MM, "all"),
    ("scapula_spine", "back", [(0.22, 0.90), (0.40, 0.94), (0.56, 0.97)], 0.010, 4.5 * MM, "male"),
    ("teres", "back", [(0.30, 0.56), (0.45, 0.66), (0.58, 0.72)], 0.013, 4.0 * MM, "male"),
    ("lat_edge", "back", [(0.50, 0.52), (0.38, 0.36), (0.22, 0.18), (0.12, 0.08)], 0.017, 4.0 * MM, "male"),
    ("trap_lower", "back", [(0.0, 0.45), (0.12, 0.62), (0.22, 0.85)], 0.014, 3.0 * MM, "male"),
    # upper arm: angle from the outside, + toward the back
    ("deltoid", "upperarm", [(-110, 0.18), (-55, 0.33), (0, 0.50), (55, 0.36), (110, 0.20)], 0.013, 4.0 * MM, "all"),
    ("deltoid_front", "upperarm", [(-40, 0.04), (-40, 0.28)], 0.008, 2.5 * MM, "male"),
    ("deltoid_rear", "upperarm", [(45, 0.04), (45, 0.28)], 0.008, 2.5 * MM, "male"),
    ("biceps_outer", "upperarm", [(-20, 0.50), (-25, 0.75), (-30, 0.95)], 0.009, 4.0 * MM, "male"),
    ("biceps_inner", "upperarm", [(180, 0.30), (180, 0.60), (175, 0.90)], 0.010, 4.0 * MM, "male"),
    ("triceps", "upperarm", [(55, 0.52), (70, 0.70), (95, 0.74), (120, 0.70), (135, 0.52)], 0.009, 4.0 * MM, "male"),
    ("triceps_split", "upperarm", [(82, 0.16), (80, 0.34), (82, 0.52)], 0.008, 2.2 * MM, "male"),  # long from lateral head
    # forearm
    ("brachioradialis", "lowerarm", [(-60, 0.05), (-30, 0.35), (0, 0.60)], 0.009, 3.0 * MM, "male"),
    ("flexors", "lowerarm", [(-150, 0.10), (-170, 0.50)], 0.010, 2.5 * MM, "male"),
    # thigh: angle from the front, + toward the outside
    ("teardrop", "thigh", [(-10, 0.55), (-20, 0.75), (-40, 0.88), (-70, 0.90)], 0.010, 5.0 * MM, "all"),
    ("rectus", "thigh", [(25, 0.25), (25, 0.55), (15, 0.85)], 0.010, 4.0 * MM, "male"),
    ("it_band", "thigh", [(85, 0.35), (90, 0.60), (90, 0.88)], 0.012, 3.0 * MM, "male"),
    ("sartorius", "thigh", [(30, 0.02), (0, 0.25), (-50, 0.55), (-95, 0.85)], 0.010, 4.0 * MM, "male"),
    ("hamstrings", "thigh", [(180, 0.35), (180, 0.85)], 0.010, 4.2 * MM, "male"),
    # calf
    ("gastrocnemius", "calf", [(180, 0.08), (180, 0.42)], 0.009, 4.0 * MM, "all"),
    ("gastrocnemius_lower", "calf", [(-120, 0.48), (-150, 0.52), (180, 0.52), (150, 0.44), (120, 0.40)], 0.010, 4.0 * MM, "all"),
    ("tibialis", "calf", [(25, 0.10), (25, 0.65)], 0.009, 2.5 * MM, "male"),
    # glutes and the backs of the legs
    ("glute_fold", "back", [(0.05, -0.27), (0.18, -0.31), (0.32, -0.29), (0.45, -0.21)], 0.010, 6.0 * MM, "all"),
    ("glute_hollow", "back", [(0.52, 0.04), (0.52, -0.08), (0.48, -0.20)], 0.012, 4.5 * MM, "male"),
    ("hamstring_tendon_out", "thigh", [(150, 0.75), (170, 0.95)], 0.009, 4.0 * MM, "male"),
    ("hamstring_tendon_in", "thigh", [(-150, 0.75), (-170, 0.95)], 0.009, 4.0 * MM, "male"),
    ("vastus_lateralis_back", "thigh", [(110, 0.30), (115, 0.80)], 0.010, 3.5 * MM, "male"),
    ("kneecap", "thigh", [(-35, 0.92), (0, 0.97), (35, 0.92)], 0.009, 3.0 * MM, "male"),
    ("achilles_in", "calf", [(-150, 0.70), (-165, 0.90)], 0.008, 3.0 * MM, "all"),
    ("achilles_out", "calf", [(150, 0.70), (165, 0.90)], 0.008, 3.0 * MM, "all"),
]

BULGE = 2.8  # bellies' heights below are scaled by this (tuned on renders)
GROOVE = 2.0  # grooves' depths are scaled by this
GROOVE_WIDTH = 0.9  # and their widths by this
BULGE_SPREAD = 1.25  # bellies are widened by this so they overlap and blend
SMOOTH_PASSES = 2  # surface relaxation of the whole carve (smooth_field)
# muscle bellies, raised between the grooves: (name, region, centre, (across, along) radii m, height m, who)
# across/along: X and Z for the torso; around the bone and along it for limbs. A soft rise (_bump).
BULGES = [
    ("rectus_abdominis", "front", (0.13, 0.36), (0.026, 0.120), 2.2 * MM, "male"),  # one strap down each side
    ("abs_upper", "front", (0.14, 0.545), (0.022, 0.020), 1.4 * MM, "male"),  # the blocks rise gently on it
    ("abs_mid", "front", (0.14, 0.437), (0.022, 0.020), 1.6 * MM, "male"),
    ("abs_low", "front", (0.135, 0.333), (0.021, 0.020), 1.6 * MM, "male"),
    ("abs_lowest", "front", (0.125, 0.228), (0.020, 0.022), 1.5 * MM, "male"),
    ("abs_eighth", "front", (0.11, 0.115), (0.018, 0.028), 1.0 * MM, "male"),
    ("oblique", "front", (0.40, 0.30), (0.030, 0.060), 3.5 * MM, "male"),
    ("trapezius", "back", (0.15, 1.05), (0.040, 0.040), 3.6 * MM, "male"),
    ("infraspinatus", "back", (0.36, 0.78), (0.045, 0.045), 6.5 * MM, "male"),
    ("teres_major", "back", (0.46, 0.62), (0.028, 0.024), 5.5 * MM, "male"),
    ("latissimus", "back", (0.38, 0.42), (0.050, 0.085), 6.5 * MM, "male"),
    ("erector", "back", (0.065, 0.18), (0.022, 0.070), 6.0 * MM, "all"),
    ("deltoid", "upperarm", (0, 0.24), (0.040, 0.060), 3.0 * MM, "all"),
    ("biceps", "upperarm", (-90, 0.62), (0.032, 0.052), 6.0 * MM, "male"),
    ("triceps_long", "upperarm", (112, 0.42), (0.032, 0.080), 6.2 * MM, "male"),  # the inner back, the biggest head
    ("triceps_lateral", "upperarm", (52, 0.40), (0.026, 0.065), 5.0 * MM, "male"),  # the outer back, under the deltoid
    ("triceps_medial", "upperarm", (100, 0.66), (0.030, 0.030), 1.6 * MM, "male"),  # fills in above the tendon
    ("brachioradialis", "lowerarm", (-40, 0.18), (0.028, 0.060), 4.2 * MM, "male"),
    ("rectus_femoris", "thigh", (0, 0.45), (0.030, 0.100), 4.0 * MM, "male"),
    ("vastus_lateralis", "thigh", (55, 0.60), (0.035, 0.090), 2.2 * MM, "male"),
    ("vastus_medialis", "thigh", (-40, 0.80), (0.030, 0.045), 4.5 * MM, "all"),
    ("biceps_femoris", "thigh", (150, 0.50), (0.030, 0.090), 4.2 * MM, "male"),
    ("semitendinosus", "thigh", (-155, 0.50), (0.030, 0.090), 4.2 * MM, "male"),
    ("gastrocnemius_inner", "calf", (-155, 0.28), (0.025, 0.070), 4.0 * MM, "all"),
    ("gastrocnemius_outer", "calf", (155, 0.25), (0.022, 0.060), 3.3 * MM, "all"),
    ("serratus_1", "front", (0.53, 0.585), (0.012, 0.010), 3.6 * MM, "male"),
    ("serratus_2", "front", (0.515, 0.505), (0.012, 0.010), 3.6 * MM, "male"),
    ("serratus_3", "front", (0.495, 0.43), (0.012, 0.010), 3.6 * MM, "male"),
    ("oblique_upper", "front", (0.44, 0.40), (0.025, 0.040), 2.0 * MM, "male"),
    ("sternocleidomastoid", "front", (0.18, 1.22), (0.012, 0.050), 2.5 * MM, "male"),
    ("trapezius_slope", "back", (0.30, 1.00), (0.050, 0.030), 3.0 * MM, "male"),
    ("rhomboid", "back", (0.12, 0.80), (0.025, 0.050), 3.5 * MM, "male"),
    ("gluteus", "back", (0.22, -0.06), (0.060, 0.065), 3.4 * MM, "all"),
    ("gluteus_medius", "back", (0.45, 0.08), (0.030, 0.035), 3.0 * MM, "male"),
    ("forearm_flexors", "lowerarm", (-150, 0.24), (0.027, 0.065), 4.0 * MM, "male"),
    ("forearm_extensors", "lowerarm", (50, 0.22), (0.024, 0.065), 3.8 * MM, "male"),
    ("adductors", "thigh", (-110, 0.25), (0.035, 0.080), 3.2 * MM, "male"),
    ("tibialis", "calf", (25, 0.30), (0.015, 0.080), 2.0 * MM, "male"),
    ("soleus_inner", "calf", (-120, 0.60), (0.015, 0.050), 3.0 * MM, "male"),
    ("soleus_outer", "calf", (120, 0.60), (0.015, 0.050), 3.0 * MM, "male"),
]

# how deep the definition goes per build (men; women take half)
DEFINITION = {"skinny": 0.3, "slim": 0.4, "lean": 1.0, "average": 0.45, "athletic": 0.85, "muscular": 1.0,
              "bulky": 0.85, "heavy": 0.12, "curvy": 0.2}
FEMALE_FACTOR = 0.5
TORSO_BONES = ("pelvis", "spine_01", "spine_02", "spine_03", "clavicle_l", "clavicle_r", "neck_01")
LIMB_BONES = {"upperarm": "upperarm", "lowerarm": "lowerarm", "thigh": "thigh", "calf": "calf"}


def definition(build, gender):
    d = DEFINITION.get(build, 0.45)
    return d * (FEMALE_FACTOR if gender == "female" else 1.0)


def grooves_for(gender):
    return [g for g in GROOVES if g[5] == "all" or gender != "female"]


def bulges_for(gender):
    return [b for b in BULGES if b[5] == "all" or gender != "female"]


def _bump(dx, dy, rx, ry):
    """A muscle belly's profile: highest in the middle and easing out with no edge, so neighbouring
    bellies flow into each other and into the body (BULGE_SPREAD widens them to overlap)."""
    r2 = (dx / (rx * BULGE_SPREAD)) ** 2 + (dy / (ry * BULGE_SPREAD)) ** 2
    return np.exp(-r2)


def pectoral_plate(X, Z, W, L):
    """The chest as artists draw it: one broad plate per side, not a mound. It is thin at the collarbone,
    fullest just above its lower edge, and turns under along that edge (a firm, rounded line rising to
    the armpit); it tapers into the breastbone and under the shoulder. Returns heights 0..1."""
    xs = np.array([p[0] for p in PEC_EDGE])
    zs = np.array([p[1] for p in PEC_EDGE])
    edge = np.interp(X, xs, zs)
    above = (Z - edge) * L  # metres above the lower edge
    span = np.maximum((PEC_TOP - edge) * L, 1e-3)
    rise = np.clip((above + 0.003) / 0.012, 0.0, 1.0)  # a tight, angular turn-under
    rise = rise * rise * (3 - 2 * rise)
    thin = 1.0 - (1.0 - PEC_THIN) * np.clip(above / span, 0.0, 1.0)
    inner = np.clip((X - 0.005) / 0.05, 0.0, 1.0)  # the two plates meet over the breastbone
    outer = np.clip((0.64 - X) / 0.12, 0.0, 1.0)
    side = inner * inner * (3 - 2 * inner) * outer * outer * (3 - 2 * outer)
    top = np.clip((PEC_TOP + 0.05 - Z) / 0.08, 0.0, 1.0)
    return rise * thin * side * top


def chest_flatten(co, X, Z, front):
    """How far (metres) to push the chest back so it sits flatter in profile: the part of it forward of
    its own plane (the PEC_FLAT_REF percentile of its forward positions) goes back by PEC_FLATTEN."""
    def ease(v):
        v = np.clip(v, 0.0, 1.0)
        return v * v * (3 - 2 * v)
    mask = ease((0.66 - X) / 0.12) * ease((Z - 0.50) / 0.10) * ease((1.0 - Z) / 0.10) * front
    out = np.zeros(len(co))
    core = mask > 0.5
    if core.sum() < 10:
        return out
    f = -co[:, 1]  # forward: the figure faces -Y
    ref = np.percentile(f[core], PEC_FLAT_REF)
    # the chest's broad shape: forward positions averaged over PEC_FLAT_CELL, so small forms (the
    # nipples) ride along instead of being pressed flat
    c = PEC_FLAT_CELL
    x, z = co[:, 0], co[:, 2]
    x0, z0 = x[core].min() - c, z[core].min() - c
    nx = int((x[core].max() - x0) / c) + 3
    nz = int((z[core].max() - z0) / c) + 3
    ix = np.clip(((x[core] - x0) / c).astype(int), 0, nx - 1)
    iz = np.clip(((z[core] - z0) / c).astype(int), 0, nz - 1)
    total = np.zeros((nx, nz))
    count = np.zeros((nx, nz))
    np.add.at(total, (ix, iz), f[core])
    np.add.at(count, (ix, iz), 1)
    grid = np.where(count > 0, total / np.maximum(count, 1), ref)
    gx = np.clip((x - x0) / c - 0.5, 0, nx - 1.001)
    gz = np.clip((z - z0) / c - 0.5, 0, nz - 1.001)
    i0, j0 = gx.astype(int), gz.astype(int)
    i1, j1 = np.minimum(i0 + 1, nx - 1), np.minimum(j0 + 1, nz - 1)
    u, v = gx - i0, gz - j0
    broad = (grid[i0, j0] * (1 - u) * (1 - v) + grid[i1, j0] * u * (1 - v)
             + grid[i0, j1] * (1 - u) * v + grid[i1, j1] * u * v)
    out = PEC_FLATTEN * np.maximum(broad - ref, 0.0) * mask
    return out


def chest_push(co, normals, region_weights, marks, gender="male"):
    """How far (metres) to move each vertex straight back (+Y) so a man's chest sits flatter in profile.
    Straight back rather than along the normal, so the nipples and other small forms keep their shape."""
    if gender == "female":
        return np.zeros(len(co))
    W, zP, zN = marks["W"], marks["zP"], marks["zN"]
    X = np.abs(co[:, 0]) / W
    Z = (co[:, 2] - zP) / (zN - zP)
    front = np.clip((0.3 - normals[:, 1]) / 0.6, 0.0, 1.0)
    torso = region_weights.get("torso", np.zeros(len(co)))
    return chest_flatten(co, X, Z, torso * front)


def trap_lower(X, Z, normals, torso):
    """How far (metres) to press the top of the trapezius in, so the neck stands longer and the shoulder
    line reads instead of one slope from ear to shoulder. Only surfaces facing up, beside the neck."""
    def ease(v):
        v = np.clip(v, 0.0, 1.0)
        return v * v * (3 - 2 * v)
    up = np.clip((normals[:, 2] - 0.2) / 0.4, 0.0, 1.0)
    side = ease((X - 0.24) / 0.10) * (0.6 + 0.4 * ease((X - 0.45) / 0.35)) * ease((1.05 - X) / 0.12)  # deeper toward the shoulder: a slope
    height = ease((Z - 0.90) / 0.10)
    return TRAP_LOWER * up * side * height * torso


def smooth_field(values, edges, iterations=SMOOTH_PASSES, keep=0.5):
    """Relax a per-vertex field over the mesh surface: each pass moves every value toward the mean of its
    neighbours, like smoothing clay with a thumb, so carved forms blend into the body around them.
    edges: (m, 2) vertex indices."""
    v = np.asarray(values, dtype=float).copy()
    if len(edges) == 0 or iterations <= 0:
        return v
    a, b = edges[:, 0], edges[:, 1]
    count = np.bincount(a, minlength=len(v)) + np.bincount(b, minlength=len(v))
    count = np.maximum(count, 1)
    for _ in range(iterations):
        total = np.bincount(a, weights=v[b], minlength=len(v)) + np.bincount(b, weights=v[a], minlength=len(v))
        v = keep * v + (1 - keep) * total / count
    return v


def _seg_distance(px, py, ax, ay, bx, by):
    """Distance from points (px, py) to segments a-b (all arrays), and where along the segment (0..1)."""
    dx, dy = bx - ax, by - ay
    ll = dx * dx + dy * dy
    u = np.clip(((px - ax) * dx + (py - ay) * dy) / np.maximum(ll, 1e-12), 0.0, 1.0)
    qx, qy = ax + u * dx - px, ay + u * dy - py
    return np.sqrt(qx * qx + qy * qy), u


def _polyline(px, py, pts_x, pts_y):
    """Distance to a polyline whose points may differ per vertex (arrays of shape (n,) per point), and the
    position along it (0 at the first point, 1 at the last) for tapering the ends."""
    lengths = [np.hypot(pts_x[i + 1] - pts_x[i], pts_y[i + 1] - pts_y[i]) for i in range(len(pts_x) - 1)]
    total = np.maximum(sum(lengths), 1e-9)
    best = np.full(px.shape, np.inf)
    along = np.zeros(px.shape)
    run = np.zeros(px.shape)
    for i, seg_len in enumerate(lengths):
        d, u = _seg_distance(px, py, pts_x[i], pts_y[i], pts_x[i + 1], pts_y[i + 1])
        closer = d < best
        best = np.where(closer, d, best)
        along = np.where(closer, (run + u * seg_len) / total, along)
        run = run + seg_len
    return best, along


def _taper(along):
    """Full depth in the middle, easing to nothing over the last fifth at each end."""
    edge = np.clip(np.minimum(along, 1.0 - along) / 0.2, 0.0, 1.0)
    return edge * edge * (3 - 2 * edge)


def _limb_coords(co, head, tail, ref, back):
    """(angle in degrees, t along the bone, radius) of each vertex around a bone. `ref` is the direction
    of angle 0 and `back` the one angles grow toward."""
    axis = tail - head
    length = float(np.linalg.norm(axis))
    a = axis / length
    rel = co - head
    t = rel @ a / length
    radial = rel - np.outer(rel @ a, a)
    radius = np.linalg.norm(radial, axis=1)
    r0 = ref - (ref @ a) * a
    r0 /= np.linalg.norm(r0)
    r1 = np.cross(a, r0)
    if r1 @ back < 0:
        r1 = -r1
    ang = np.degrees(np.arctan2(radial @ r1, radial @ r0))
    return ang, t, radius, length


def carve_depths(co, normals, region_weights, marks, build="muscular", gender="male"):
    """How far (metres) to push each vertex in along its normal: grooves in, muscle bellies out (negative).

    co, normals: (n, 3) arrays in the rest pose, the figure at the origin facing -Y.
    region_weights: {"torso": (n,), "upperarm_l": (n,), "lowerarm_l": ..., "thigh_r": ..., "calf_r": ...}
    marks: {"W": shoulder half width, "zP": pelvis joint height, "zN": neck base height,
            "upperarm_l": (head, tail), ... for each limb bone}."""
    n = len(co)
    depth = np.zeros(n)
    k = definition(build, gender)
    if k <= 0:
        return depth
    W, zP, zN = marks["W"], marks["zP"], marks["zN"]
    L = zN - zP
    X = np.abs(co[:, 0]) / W
    Z = (co[:, 2] - zP) / L
    ny = normals[:, 1]
    facing = {"front": np.clip((0.3 - ny) / 0.6, 0.0, 1.0), "back": np.clip((ny + 0.3) / 0.6, 0.0, 1.0)}
    torso = region_weights.get("torso", np.zeros(n))
    # the hips belong to the thighs as much as the pelvis: below the waist the thighs count as torso too
    hips = np.clip((0.15 - Z) / 0.15, 0.0, 1.0)
    thighs = sum((w for k, w in region_weights.items() if k.startswith("thigh")), np.zeros(n))
    torso = np.clip(torso + thighs * hips, 0.0, 1.0)
    limbs = {}
    for side, sx in (("l", 1.0), ("r", -1.0)):
        out = np.array([sx, 0.0, 0.0])
        for region in ("upperarm", "lowerarm", "thigh", "calf"):
            key = f"{region}_{side}"
            if key not in marks or key not in region_weights:
                continue
            head, tail = (np.asarray(p, dtype=float) for p in marks[key])
            if region in ("upperarm", "lowerarm"):  # angle 0 on the outside of the arm, + toward the back
                ref, back = out, np.array([0.0, 1.0, 0.0])
            else:  # angle 0 at the front of the leg, + toward the outside
                ref, back = np.array([0.0, -1.0, 0.0]), out
            limbs.setdefault(region, []).append((key, _limb_coords(co, head, tail, ref, back)))
    for _name, region, pts, width, gdepth, _who in grooves_for(gender):
        if region in ("front", "back"):
            w = torso * facing[region]
            sel = w > 0.01
            if not sel.any():
                continue
            px, py = X[sel] * W, Z[sel] * L
            pts_x = [np.full(px.shape, p[0] * W) for p in pts]
            pts_y = [np.full(px.shape, p[1] * L) for p in pts]
            d, along = _polyline(px, py, pts_x, pts_y)
            g = GROOVE * gdepth * np.exp(-(d / (width * GROOVE_WIDTH)) ** 2) * _taper(along) * w[sel]
            depth[sel] = np.maximum(depth[sel], g)
            continue
        for key, (ang, t, radius, length) in limbs.get(region, []):
            w = region_weights[key]
            sel = w > 0.01
            if not sel.any():
                continue
            a, tt, rr = ang[sel], t[sel], np.maximum(radius[sel], 0.01)
            mid = sum(p[0] for p in pts) / len(pts)
            a = mid + (a - mid + 180.0) % 360.0 - 180.0  # unwrap the angle next to this groove
            px, py = np.radians(a) * rr, tt * length
            pts_x = [np.radians(p[0]) * rr for p in pts]
            pts_y = [np.full(px.shape, p[1] * length) for p in pts]
            d, along = _polyline(px, py, pts_x, pts_y)
            g = GROOVE * gdepth * np.exp(-(d / (width * GROOVE_WIDTH)) ** 2) * _taper(along) * w[sel]
            depth[sel] = np.maximum(depth[sel], g)
    bump = np.zeros(n)
    if gender != "female":  # women's chests are left to the body's own shape
        w = torso * facing["front"]
        sel = w > 0.01
        bump[sel] += BULGE * PEC_HEIGHT * MM * pectoral_plate(X[sel], Z[sel], W, L) * w[sel]
    for _name, region, centre, (rx, ry), height, _who in bulges_for(gender):
        if region in ("front", "back"):
            w = torso * facing[region]
            sel = w > 0.01
            if sel.any():
                bump[sel] += BULGE * height * _bump((X[sel] - centre[0]) * W, (Z[sel] - centre[1]) * L, rx, ry) * w[sel]
            continue
        for key, (ang, t, radius, length) in limbs.get(region, []):
            w = region_weights[key]
            sel = w > 0.01
            if not sel.any():
                continue
            da = (ang[sel] - centre[0] + 180.0) % 360.0 - 180.0
            around = np.radians(da) * np.maximum(radius[sel], 0.01)
            bump[sel] += BULGE * height * _bump(around, (t[sel] - centre[1]) * length, rx, ry) * w[sel]
    lower = trap_lower(X, Z, normals, torso) if gender != "female" else 0.0
    if gender != "female":  # the top of the shoulder cap rounds over into the arm
        up = np.clip((normals[:, 2] - 0.5) / 0.35, 0.0, 1.0)  # the top only, so the shoulders keep their width
        for key, (ang, t, radius, length) in limbs.get("upperarm", []):
            top = np.clip((0.32 - t) / 0.18, 0.0, 1.0)
            top = top * top * (3 - 2 * top)
            lower = lower + SHOULDER_ROUND * min(k, 1.0) * up * top * region_weights[key]  # as muscled as the build
    return (depth - bump) * k + lower
