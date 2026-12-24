"""The comic figure: a real, posable body for manga and manhwa (runs inside Blender).

  body()      MakeHuman's muscle body with a heroic build, an expression, teeth, eyes and shoes
  carve()     muscle map cut into the surface (anatomy.py)
  fit_head()  bends the head to the proportions of the artist's face sketch (face_guide.features)
  pose()      stance, twist and real fists
  trousers()  cut from the body and dropped with a cloth simulation, so the folds belong to the pose
  hair()      swept clumps from a centre part, like the sketch
"""
from __future__ import annotations

import math
import os
import random

import bpy  # type: ignore
import numpy as np
from mathutils import Matrix, Vector  # type: ignore
from mathutils.bvhtree import BVHTree  # type: ignore

import anatomy as A
import mpfb_build as B

BUILD = {"torso/torso-vshape-incr": 1, "torso/torso-muscle-dorsi-incr": 1, "torso/torso-muscle-pectoral-incr": 1,
         "torso/measure-shoulder-dist-incr": 1, "torso/measure-waist-circ-decr": 0.35, "head/head-scale-horiz-decr": 0.45,
         "head/head-scale-depth-decr": 0.45, "head/head-scale-vert-decr": 0.3, "neck/neck-scale-horiz-incr": 0.5,
         "neck/neck-scale-depth-incr": 0.4, "legs/upperlegs-height-incr": 0.5, "legs/lowerlegs-height-incr": 0.5,
         "nose/nose-scale-vert-incr": 0.2, "nose/nose-point-width-decr": 0.5, "chin/chin-prominent-incr": 0.35}
for _s in "lr":
    BUILD.update({f"arms/{_s}-upperarm-shoulder-muscle-incr": 1, f"arms/{_s}-upperarm-muscle-incr": 1, f"arms/{_s}-lowerarm-muscle-incr": 1,
                  f"legs/{_s}-upperleg-muscle-incr": 0.7, f"legs/{_s}-lowerleg-muscle-incr": 0.7, f"hands/{_s}-hand-scale-incr": 0.6})
FACES = {
    "calm": {"eyebrows-left-down": 0.3, "eyebrows-right-down": 0.3},
    "glare": {"eyebrows-left-down": 0.9, "eyebrows-right-down": 0.9, "eyebrows-left-extern-up": 0.35, "eyebrows-right-extern-up": 0.35, "nose-compression": 0.3},
}
FACES["grit"] = {**FACES["glare"], "mouth-parling": 1.0, "mouth-part-later": 0.55, "mouth-retraction": 0.35}
FACES["shout"] = {**FACES["glare"], "mouth-open": 0.35, "mouth-upward-retraction": 0.8, "mouth-depression-retraction": 0.5}

# world directions of the bones (the figure faces -Y, its left is +X); turn: degrees about (x, y, z)
POSES = {
    "guard": {"turn": {"spine04": (6, 0, 7), "spine03": (6, 0, 7), "spine02": (4, 0, 8), "neck01": (4, 0, -8), "head": (4, 0, -14)},
              "aim": {"clavicle.L": (1, -0.35, 0.05), "clavicle.R": (-1, 0.25, 0.12),
                      "upperarm01.L": (0.42, -0.62, -0.85), "lowerarm01.L": (-0.12, -0.72, 0.72),
                      "upperarm01.R": (-0.62, -0.12, -0.80), "lowerarm01.R": (0.34, -0.72, 0.62),
                      "upperleg01.L": (0.26, -0.50, -0.85), "lowerleg01.L": (0.05, 0.24, -1), "foot.L": (0.15, -0.9, -0.5),
                      "upperleg01.R": (-0.36, 0.10, -0.92), "lowerleg01.R": (-0.14, 0.42, -0.90), "foot.R": (-0.62, -0.7, -0.5)},
              "fists": "LR"},
    "stand": {"turn": {"spine02": (2, 0, 4), "head": (5, 0, -10)},
              "aim": {"upperarm01.L": (0.36, 0.06, -1), "lowerarm01.L": (0.16, -0.28, -1), "upperarm01.R": (-0.36, 0.10, -1),
                      "lowerarm01.R": (-0.16, -0.22, -1), "upperleg01.L": (0.16, -0.08, -1), "lowerleg01.L": (0.08, 0.05, -1),
                      "upperleg01.R": (-0.18, 0.05, -1), "lowerleg01.R": (-0.08, 0.12, -1)}, "fists": "LR"},
}


def coords(me, what="co"):
    a = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get(what, a)
    return a.reshape(-1, 3)


def put(me, co):
    me.vertices.foreach_set("co", np.ascontiguousarray(co).ravel())
    me.update()


def body(expression="grit", shoes="shoes03"):
    B.clear_scene()
    mp = B.MPFB()
    human = mp.HumanService.create_human()
    for k, v in dict(gender=1, age=0.5, muscle=1, weight=0.55, proportions=1, height=0.72, african=0, asian=0.5, caucasian=0.5).items():
        mp.HOP.set_value(k, float(v), entity_reference=human)
    mp.TargetService.reapply_macro_details(human)
    root = mp.LocationService.get_mpfb_data("targets")
    files = {**BUILD, **{"expression/units/caucasian/" + k: v for k, v in FACES[expression].items()}}
    for rel, weight in files.items():
        mp.TargetService.load_target(human, os.path.join(root, *rel.split("/")) + ".target.gz", weight=weight)
    rig = mp.HumanService.add_builtin_rig(human, "default")
    parts = {}
    for kind, folder, name, ext in (("Proxymeshes", "proxymeshes", "male_muscle_13290", ".proxy"), ("Eyes", "eyes", "high-poly", ".mhclo"),
                                    ("Teeth", "teeth", "teeth_base", ".mhclo"), ("Clothes", "clothes", shoes, ".mhclo")):
        path = next((os.path.join(r, name, name + ext) for r in mp.asset_roots(folder) if os.path.exists(os.path.join(r, name, name + ext))), None)
        if path is None:
            raise RuntimeError(f"The figure needs MakeHuman's '{name}' ({folder}). Install the MakeHuman system asset pack in MPFB2.")
        parts[kind] = mp.HumanService.add_mhclo_asset(path, human, asset_type=kind, subdiv_levels=1)
    human.hide_render = human.hide_viewport = True
    for kind, name in (("Proxymeshes", "FG_Body"), ("Eyes", "FG_Eyes"), ("Teeth", "FG_Teeth"), ("Clothes", "FG_Shoes")):
        parts[kind].name = name
    return rig, [bpy.data.objects[n] for n in ("FG_Body", "FG_Eyes", "FG_Teeth", "FG_Shoes")]


def bake_subdivision(obj, levels):
    bpy.context.view_layer.objects.active = obj
    if obj.data.shape_keys:
        bpy.ops.object.shape_key_remove(all=True, apply_mix=True)
    for m in [m for m in obj.modifiers if m.type == "SUBSURF"]:
        obj.modifiers.remove(m)
    m = obj.modifiers.new("Fine", "SUBSURF")
    m.levels = levels
    bpy.ops.object.modifier_move_to_index(modifier=m.name, index=0)
    bpy.ops.object.modifier_apply(modifier=m.name)


def free_torso(obj, rig):
    """The back muscle is tied to the upper arm in the stock weights, so it stretches like a web when the arm
    lifts. Hand everything that is not really arm back to the chest."""
    co = coords(obj.data)
    names = {g.index: g.name for g in obj.vertex_groups}
    spine = obj.vertex_groups["spine02"]
    moves = []
    for s in "LR":
        a, b = (np.array(rig.data.bones[n + "." + s].head_local) for n in ("upperarm01", "lowerarm01"))
        d = (b - a) / np.linalg.norm(b - a)
        off = (co - a) - ((co - a) @ d)[:, None] * d
        far = ease(0.052, 0.090, np.linalg.norm(off, axis=1)) * (off[:, 2] < 0) * (np.abs(co[:, 0]) < abs(b[0]) - 0.04)
        for v in np.where(far > 0)[0]:
            for g in obj.data.vertices[v].groups:
                if names[g.group].endswith("." + s) and names[g.group][:-2].startswith(("upperarm", "lowerarm")):
                    moves.append((int(v), g.group, g.weight, float(far[v])))
    for v, g, w, f in moves:
        obj.vertex_groups[g].add([v], w * (1 - f), "REPLACE")
        spine.add([v], w * f, "ADD")


def carve(obj, rig):
    free_torso(obj, rig)
    bake_subdivision(obj, 2)
    me = obj.data
    co, no = coords(me), coords(me, "normal")
    tree = BVHTree.FromPolygons([tuple(c) for c in co], [tuple(p.vertices) for p in me.polygons])
    new, pins = A.sculpt(co, no, tree)
    put(me, new)
    # pins become (vertex indices, weights), so they can be found again on the posed skin
    out = {}
    for name, hits in pins.items():
        rows = []
        for face, p in hits:
            vs = list(me.polygons[face].vertices)
            w = 1 / (np.linalg.norm(co[vs] - p, axis=1) + 1e-5) ** 2
            rows.append((vs, (w / w.sum())))
        out[name] = rows
    return out


# ------------------------------------------------------------------ head
def ease(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def head_marks(obj, eyes):
    """Where the features are on the 3D head at rest."""
    co, e = coords(obj.data), coords(eyes.data)
    right = e[e[:, 0] > 0]
    eye = (right.min(axis=0) + right.max(axis=0)) / 2
    front = co[(np.abs(co[:, 0]) < 0.004) & (co[:, 2] > eye[2] - 0.17) & (co[:, 2] < eye[2]) & (co[:, 1] < eye[1] + 0.03)]
    low = front[front[:, 1] < eye[1] + 0.012]
    return {"eye": eye, "chin": float(low[:, 2].min()), "radius": float((right.max(axis=0) - right.min(axis=0))[2] / 2)}


def fit_head(parts, f, marks):
    """Bends the head so its eye line, brows, nose, mouth and jaw sit where the sketch has them."""
    eye, chin = marks["eye"], marks["chin"]
    unit = eye[2] - chin
    co = coords(parts[0].data)
    have = {"brow_z": 1.16, "nose_z": 0.63, "mouth_z": 0.385}  # the plain head, in the same shares
    want = [(-0.6, -0.6), (0.0, 0.0)] + sorted((have[k], float(np.clip(f[k], have[k] - 0.1, have[k] + 0.1))) for k in have) + [(2.0, 2.0)]
    want.insert(4, (1.0, 1.0))
    want.sort()
    src, dst = zip(*want)
    face = co[(co[:, 1] < eye[1] + 0.055) & (co[:, 2] > chin - 0.01)]
    levels, ratio = [], []
    for z, half in sorted(f["jaw"]):
        ring = face[np.abs((face[:, 2] - chin) / unit - z) < 0.03]
        if len(ring):
            levels.append(z)
            ratio.append(np.clip(half * unit / max(np.abs(ring[:, 0]).max(), 1e-3), 0.72, 1.1))
    grow = float(np.clip(f["eye_half"] * unit / 0.0125, 1.0, 1.32))

    def bend(p, ball=False):
        p = p.copy()
        z = (p[:, 2] - chin) / unit
        here = ease(-0.35, -0.02, z) * (1 - ease(1.3, 1.6, z)) * (1 - ease(eye[1] + 0.045, eye[1] + 0.105, p[:, 1]))
        if levels:
            s = np.interp(z, levels + [levels[-1] + 0.35], ratio + [1.0])
            outer = ease(0.12, 0.42, np.abs(p[:, 0]) / unit)
            p[:, 0] *= 1 + (s - 1) * here * outer
        p[:, 2] += (np.interp(z, src, dst) - z) * unit * here
        for side in (1, -1):
            c = np.array([eye[0] * side, eye[1], eye[2]])
            d = np.hypot(p[:, 0] - c[0], p[:, 2] - c[2])
            near = (1.0 if ball else np.exp(-(d / 0.021) ** 2) * (p[:, 1] < eye[1] + 0.02)) * (p[:, 0] * side > 0)
            k = (grow - 1) * near
            p[:, 0] += (p[:, 0] - c[0]) * k
            p[:, 2] += (p[:, 2] - c[2]) * k * 1.15
        return p

    for o in parts[:3]:
        put(o.data, bend(coords(o.data), ball=o.name == "FG_Eyes"))
    return grow


def mark_regions(obj, f, marks, pins):
    """Notes on the skin which part is scalp and which is the inside of the mouth, and pins the brows
    where the sketch has them. Done on the fitted head at rest."""
    co = coords(obj.data)
    eye, chin = marks["eye"], marks["chin"]
    unit = eye[2] - chin
    y0, y1 = eye[1] - 0.02, float(co[co[:, 2] > eye[2]][:, 1].max())
    line = np.interp((co[:, 1] - y0) / (y1 - y0), [0, 0.12, 0.3, 0.42, 0.6, 0.8, 1], [0.074, 0.074, 0.055, 0.012, 0.012, -0.03, -0.045])
    line = line + 0.0022 * np.sin(co[:, 0] * 900) + 0.0016 * np.sin(co[:, 0] * 2100 + 1)  # a drawn hairline is never ruled
    r = np.zeros((len(co), 4), dtype=np.float32)
    r[:, 1] = ease(-0.002, 0.002, co[:, 2] - eye[2] - line) * (co[:, 2] > chin)
    mz = chin + unit * float(np.clip(f["mouth_z"], 0.30, 0.48))
    lips = co[(np.abs(co[:, 0]) < 0.006) & (np.abs(co[:, 2] - mz) < 0.02)]
    if len(lips):
        ly = float(lips[:, 1].min())
    tree = BVHTree.FromPolygons([tuple(c) for c in co], [tuple(p.vertices) for p in obj.data.polygons])
    r[(co[:, 2] > chin - 0.03) | (np.abs(co[:, 0]) > 0.62), 0] = 0.4  # head and hands: no hatching there
    if len(lips):
        for v in np.where((np.abs(co[:, 0]) < 0.04) & (np.abs(co[:, 2] - mz) < 0.04) & (co[:, 1] > ly + 0.004) & (co[:, 1] < ly + 0.09))[0]:
            hit = tree.ray_cast(Vector((co[v][0], ly - 0.2, co[v][2])), Vector((0, 1, 0)))[0]
            if hit is None or co[v][1] - hit.y > 0.004:
                r[v, 0] = 1
    obj.data.attributes.new("fg_region", "FLOAT_COLOR", "POINT").data.foreach_set("color", r.ravel())
    bz = eye[2] + (float(np.clip(f["brow_z"], 1.1, 1.24)) - 1) * unit
    ex, eh = eye[0], max(f["eye_half"] * unit, 0.012)
    pts = [(ex - eh * 0.95, bz - 0.0045), (ex - eh * 0.2, bz + 0.0005), (ex + eh * 0.65, bz + 0.004), (ex + eh * 1.35, bz - 0.0005)]
    nz = chin + unit * float(np.clip(f["nose_z"], 0.55, 0.72))
    nh = float(np.clip(f["nose_half"] * unit, 0.011, 0.016))
    drawn = {"brow": pts,
             "nostril": [(nh * 0.25, nz - 0.0015), (nh * 0.55, nz + 0.0005), (nh * 0.9, nz + 0.0005)],
             "wing": [(nh * 1.0, nz + 0.011), (nh * 1.22, nz + 0.006), (nh * 1.08, nz + 0.001)],
             "laugh": [(nh * 1.5, nz - 0.001), (nh * 1.9, nz - 0.010)],
             "underlip": [(0.0, mz - 0.0235), (0.006, mz - 0.0232), (0.0095, mz - 0.0222)],
             "undereye": [(ex - eh * 0.75, eye[2] - 0.0125), (ex - eh * 0.1, eye[2] - 0.0155), (ex + eh * 0.55, eye[2] - 0.0135)],
             "crease": [(ex - eh * 0.75, eye[2] + 0.0075), (ex, eye[2] + 0.0115), (ex + eh * 1.05, eye[2] + 0.0085)]}
    for name, line_ in drawn.items():
        for side in (1, -1):
            rows = []
            for face, p in A.pin(tree, "F", A.dense(line_, 0.0015), side):
                vs = list(obj.data.polygons[face].vertices)
                w = 1 / (np.linalg.norm(co[vs] - p, axis=1) + 1e-5) ** 2
                rows.append((vs, w / w.sum()))
            pins[f"{name}.{'L' if side > 0 else 'R'}"] = rows


def mark_gums(teeth, clench=False):
    """Teeth are small separate shells; the gums and tongue are the big ones."""
    me = teeth.data
    home = list(range(len(me.vertices)))

    def find(i):
        while home[i] != i:
            home[i] = home[home[i]]
            i = home[i]
        return i

    for e in me.edges:
        home[find(e.vertices[0])] = find(e.vertices[1])
    roots = np.array([find(i) for i in range(len(home))])
    co = coords(me)
    r = np.zeros((len(co), 4), dtype=np.float32)
    row = []
    for root in np.unique(roots):
        own = roots == root
        if np.ptp(co[own], axis=0).max() > 0.02:
            r[own, 1] = 1
        else:
            row.append((float(co[own, 2].min() + co[own, 2].max()) / 2, own))
    if clench and len(row) > 3:  # bite: the lower row sits behind the gums, so bring it forward and show more of it
        front = [z for z, own in row if np.abs(co[own, 0]).max() < 0.018]
        middle = float(np.mean(front)) if front else float(np.mean([z for z, _ in row]))
        for z, own in row:
            side = co[own, 0].mean()
            co[own, 0] = side + (co[own, 0] - side) * 1.08  # close the gaps
            if z < middle + (0.006 if abs(side) > 0.019 else 0) and z < middle + 0.35 * abs(side):
                top = co[own, 2].max()
                co[own, 2] = top + (co[own, 2] - top) * 1.6
                co[own, 1] -= 0.0065
        put(me, co)
    me.attributes.new("fg_region", "FLOAT_COLOR", "POINT").data.foreach_set("color", r.ravel())


# ------------------------------------------------------------------ pose
def turn_bone(rig, name, degrees):
    pb = rig.pose.bones[name]
    bpy.context.view_layer.update()
    rot = Matrix.Rotation(math.radians(degrees[2]), 4, "Z") @ Matrix.Rotation(math.radians(degrees[1]), 4, "Y") @ Matrix.Rotation(math.radians(degrees[0]), 4, "X")
    h = pb.head.copy()
    pb.matrix = Matrix.Translation(h) @ rot @ Matrix.Translation(-h) @ pb.matrix
    bpy.context.view_layer.update()


def spin(rig, name, axis, degrees):
    pb = rig.pose.bones[name]
    bpy.context.view_layer.update()
    h = pb.head.copy()
    pb.matrix = Matrix.Translation(h) @ Matrix.Rotation(math.radians(degrees), 4, axis) @ Matrix.Translation(-h) @ pb.matrix
    bpy.context.view_layer.update()


def fist(rig, s):
    pb = rig.pose.bones
    bpy.context.view_layer.update()
    across = (pb[f"finger5-1.{s}"].head - pb[f"finger2-1.{s}"].head).normalized()
    along = (pb[f"finger3-1.{s}"].tail - pb[f"finger3-1.{s}"].head).normalized()
    palm = across.cross(along).normalized()
    # the fingertips already lean a little toward the palm
    lean = (pb[f"finger3-3.{s}"].tail - pb[f"finger3-3.{s}"].head).normalized() - along
    sign = 1 if palm.dot(lean) > 0 else -1
    for f in "2345":
        own = (pb[f"finger{f}-1.{s}"].tail - pb[f"finger{f}-1.{s}"].head).normalized()
        axis = (own.cross(palm) * 0.7 + across * 0.3).normalized()  # each finger folds in its own plane
        for j, deg in (("1", 80), ("2", 95), ("3", 45)):
            spin(rig, f"finger{f}-{j}.{s}", axis, sign * deg)
    palm = palm * sign
    # the thumb folds over the front of the curled fingers: aim each joint at a point, not along a guess
    bpy.context.view_layer.update()
    turn = rig.matrix_world.to_3x3()
    mid = lambda f, j: (pb[f"finger{f}-{j}.{s}"].head + pb[f"finger{f}-{j}.{s}"].tail) / 2  # noqa: E731
    size = (pb[f"finger2-1.{s}"].tail - pb[f"finger2-1.{s}"].head).length
    goals = (mid("2", "2") - across * size * 0.55 + palm * size * 0.10 - along * size * 0.55,
             mid("2", "2") + palm * size * 0.42 - along * size * 0.25 - across * size * 0.1,
             mid("3", "2") + palm * size * 0.42 - along * size * 0.1)
    for j, goal in zip("123", goals):
        bpy.context.view_layer.update()
        B.aim_bone(rig, f"finger1-{j}.{s}", turn @ (goal - pb[f"finger1-{j}.{s}"].head))


def pose(rig, name, parts):
    """Keys the rest pose at frame 1 and the pose at frame 24, for the cloth to follow."""
    p = POSES[name]
    scene = bpy.context.scene

    def key(frame):
        for pb in rig.pose.bones:
            pb.keyframe_insert("rotation_quaternion", frame=frame)
            pb.keyframe_insert("location", frame=frame)
        rig.keyframe_insert("location", frame=frame)

    for pb in rig.pose.bones:
        pb.rotation_mode = "QUATERNION"
    scene.frame_set(1)
    key(1)
    for bone, deg in p["turn"].items():
        turn_bone(rig, bone, deg)
    for bone, direction in p["aim"].items():
        B.aim_bone(rig, bone, direction)
    for s in p.get("fists", ""):
        fist(rig, s)
    # stand on the ground
    shoes = parts[3].evaluated_get(bpy.context.evaluated_depsgraph_get())
    rig.location.z -= min((shoes.matrix_world @ v.co).z for v in shoes.data.vertices)
    key(24)
    for o in parts:
        for m in o.modifiers:
            if m.type == "ARMATURE":
                m.use_deform_preserve_volume = True
    # skin slides back to its own shape at the armpits and elbows instead of stretching like a web
    relax = parts[0].modifiers.new("Relax", "CORRECTIVE_SMOOTH")
    relax.factor, relax.iterations, relax.use_only_smooth = 0.6, 60, False
    scene.frame_set(24)


# ------------------------------------------------------------------ clothes
def trousers(rig, body_obj, waist=1.185, settle=14):
    """Straight-cut trousers: the body's own legs, widened, then dropped as cloth while the figure takes its pose."""
    scene = bpy.context.scene
    scene.frame_set(1)
    me = body_obj.data
    co = coords(me)
    # a lighter copy of the lower body
    keep = [p for p in me.polygons if all(-0.035 < co[v][2] < waist and not (co[v][2] < 0.05 and co[v][1] < -0.075) for v in p.vertices) and all(abs(co[v][0]) < 0.40 for v in p.vertices)]
    used = sorted({v for p in keep for v in p.vertices})
    index = {v: i for i, v in enumerate(used)}
    cloth_me = bpy.data.meshes.new("FG_Trousers")
    p0 = co[used].copy()
    cloth_me.from_pydata([tuple(c) for c in p0], [], [tuple(index[v] for v in p.vertices) for p in keep])
    obj = bpy.data.objects.new("FG_Trousers", cloth_me)
    scene.collection.objects.link(obj)
    for g in body_obj.vertex_groups:
        obj.vertex_groups.new(name=g.name)
    for v in used:
        for g in me.vertices[v].groups:
            obj.vertex_groups[g.group].add([index[v]], g.weight, "REPLACE")
    bpy.context.view_layer.objects.active = obj
    dec = obj.modifiers.new("Light", "DECIMATE")
    dec.ratio = min(1.0, 15000 / max(len(keep) * 2, 1))
    bpy.ops.object.modifier_apply(modifier=dec.name)
    c = coords(obj.data)
    count = {}
    for p in obj.data.polygons:
        for e in p.edge_keys:
            count[e] = count.get(e, 0) + 1
    rim = np.array(sorted({v for e, n in count.items() if n == 1 for v in e}))
    c[rim, 2] = np.where(c[rim, 2] > 0.6, waist, np.maximum(c[rim, 2], -0.03) * 0.15 - 0.025)
    bones = rig.data.bones
    fold = np.zeros((len(c), 3))  # leg (+1 / -1), way down it, angle round it
    for s, sg in (("L", 1), ("R", -1)):
        hip, knee, foot = (np.array(bones[n + "." + s].head_local) for n in ("upperleg01", "lowerleg01", "foot"))
        mine = c[:, 0] * sg > 0
        z = c[:, 2]
        t = np.where(z > knee[2], (hip[2] - z) / (hip[2] - knee[2]), 1 + (knee[2] - z) / (knee[2] - foot[2]))
        axis = np.where((z > knee[2])[:, None], hip + (knee - hip) * np.clip(t, 0, 1)[:, None], knee + (foot - knee) * np.clip(t - 1, 0, 1.2)[:, None])
        off = c - axis
        off[:, 2] = 0
        r = np.linalg.norm(off, axis=1)
        want = np.interp(t, [-0.1, 0.25, 0.7, 1.0, 1.5, 2.1], [0.0, 0.0, 0.106, 0.094, 0.086, 0.088])
        new = np.maximum(r + np.interp(t, [-0.3, 0.1, 0.4, 2], [0.007, 0.012, 0.02, 0.02]), want)
        fold[mine] = np.c_[np.full(mine.sum(), sg), t[mine], np.arctan2(off[mine, 0] * sg, -off[mine, 1])]
        k = np.where(mine, new / np.maximum(r, 1e-4), 1.0)
        c = np.where(mine[:, None], axis + off * k[:, None] + np.c_[np.zeros((len(c), 2)), c[:, 2] - axis[:, 2]], c)
    put(obj.data, c)
    pin = obj.vertex_groups.new(name="PinWaist")
    top = c[:, 2].max()
    for i, z in enumerate(c[:, 2]):
        w = float(np.clip((z - (top - 0.10)) / 0.07, 0, 1))
        if w > 0:
            pin.add([i], w, "REPLACE")
    arm = obj.modifiers.new("Armature", "ARMATURE")
    arm.object = rig
    arm.use_deform_preserve_volume = True
    obj.parent = rig
    region = obj.data.attributes.new("fg_region", "FLOAT_COLOR", "POINT")
    band = np.zeros((len(c), 4), dtype=np.float32)
    band[:, 1] = np.clip((c[:, 2] - (top - 0.036)) / 0.06 + 0.5, 0, 1)
    region.data.foreach_set("color", band.ravel())
    cloth = obj.modifiers.new("Cloth", "CLOTH")
    st = cloth.settings
    st.quality, st.mass, st.air_damping = 7, 0.35, 1.5
    st.tension_stiffness = st.compression_stiffness = 18
    st.shear_stiffness, st.bending_stiffness = 6, 0.6
    st.vertex_group_mass = "PinWaist"
    cloth.collision_settings.collision_quality = 3
    cloth.collision_settings.distance_min = 0.006
    cloth.collision_settings.use_self_collision = False
    # the simple body is enough to hold the cloth up
    holder = body_obj.copy()
    holder.data = body_obj.data.copy()
    holder.name = "FG_Holder"
    scene.collection.objects.link(holder)
    bpy.context.view_layer.objects.active = holder
    d = holder.modifiers.new("Light", "DECIMATE")
    d.ratio = 0.06
    bpy.ops.object.modifier_move_to_index(modifier=d.name, index=0)
    bpy.ops.object.modifier_apply(modifier=d.name)
    holder.modifiers.new("Collision", "COLLISION")
    holder.collision.thickness_outer = 0.006
    holder.hide_render = True
    end = 24 + settle
    cloth.point_cache.frame_start, cloth.point_cache.frame_end = 1, end
    for f in range(1, end + 1):
        scene.frame_set(f)
    note = obj.data.attributes.new("fold", "FLOAT_VECTOR", "POINT")
    note.data.foreach_set("vector", fold.astype(np.float32).ravel())
    iron = obj.modifiers.new("Iron", "SMOOTH")  # takes out the mesh's own facets, keeps the drape
    iron.factor, iron.iterations = 0.5, 24
    smooth = obj.modifiers.new("Round", "SUBSURF")
    smooth.levels = smooth.render_levels = 2
    freeze(obj)
    bpy.data.objects.remove(holder)
    return obj, press_folds(obj)


# zone down the leg (0 hip, 1 knee, 2 ankle): how many folds, how steep they run, how long, how deep
FOLDS = ((0.02, 0.35, 7, 0.55, 1.3, 1.0), (0.8, 1.2, 7, 0.22, 1.5, 1.0), (1.35, 1.6, 4, 0.30, 1.2, 0.7), (1.7, 2.0, 6, 0.10, 1.9, 1.0))


def press_folds(obj, seed=6, depth=0.021):
    """Hard-edged folds pressed into the cloth where trousers bunch: hip, knee, shin and hem. Each is a ridge
    with one steep side, so the light breaks on it along a sharp edge. -> the same folds as pen lines, in world points."""
    me = obj.data
    co, no = coords(me), coords(me, "normal")
    v = np.empty(len(me.vertices) * 3, dtype=np.float32)
    me.attributes["fold"].data.foreach_get("vector", v)
    leg, down, ang = v.reshape(-1, 3).T
    rng = np.random.default_rng(seed)
    push = np.zeros(len(co))
    lines, keys = {}, np.c_[down * 3.2, np.cos(ang), np.sin(ang)]
    for sg in (1, -1):
        mine = np.where(leg * sg > 0.5)[0]
        for lo, hi, n, slope, length, deep in FOLDS:
            for i in range(n):
                t0 = lo + (hi - lo) * (i + rng.uniform(0.2, 0.8)) / n
                a0 = rng.uniform(-np.pi, np.pi)
                m = slope * rng.choice([-1, 1]) * rng.uniform(0.6, 1.2)
                half = length * rng.uniform(0.6, 1.0)
                da = (ang[mine] - a0 + np.pi) % (2 * np.pi) - np.pi
                d = (down[mine] - t0 - m * da - 0.05 * np.sin(da * 2)) / (width := rng.uniform(0.075, 0.115))
                fade = np.clip(1 - np.abs(da) / half, 0, 1) ** 0.7
                wide = 0.25 + 0.75 * fade
                d = d / wide
                push[mine] += deep * fade * np.where(d < 0, np.exp(-(d / 1.25) ** 2), np.exp(-(d / 0.42) ** 2)) * (d > -4) * (d < 4)
                # the pen follows the foot of the steep side
                a = np.linspace(-half, half, 40) * 0.8
                t = t0 + m * a + 0.05 * np.sin(a * 2) + width * 0.45
                if t.max() < 2.0 and t.min() > 0.05:
                    want = np.c_[t * 3.2, np.cos(a0 + a), np.sin(a0 + a)]
                    lines[f"fold.{len(lines)}"] = mine[((keys[mine][None] - want[:, None]) ** 2).sum(axis=2).argmin(axis=1)]
    push = np.clip(push, 0, 1.7) * np.clip((down + 0.02) / 0.12, 0, 1)
    new = co + no * (push * depth)[:, None]
    put(me, new)
    out = {}
    for name, vs in lines.items():
        p = new[vs]
        for _ in range(6):  # from vertex to vertex would be a zigzag
            p[1:-1] = (p[:-2] + 2 * p[1:-1] + p[2:]) / 4
        out[name] = p
    return out


def settle(rig, parts, pins):
    """Fix the posed figure in place (every later render is then quick). -> the drawn strokes as world points."""
    skin = parts[0]
    masks = [m for m in skin.modifiers if m.type == "MASK" and m.show_viewport]
    for m in masks:  # skin hidden under the shoes still counts, or the vertex numbers would shift
        m.show_viewport = False
    ev = skin.evaluated_get(bpy.context.evaluated_depsgraph_get())
    m = np.array(skin.matrix_world)
    co = coords(ev.to_mesh()) @ m[:3, :3].T + m[:3, 3]
    ev.to_mesh_clear()
    for k in masks:
        k.show_viewport = True
    lines = {name: np.array([w @ co[vs] for vs, w in rows]) for name, rows in pins.items() if rows}
    for o in [*parts, bpy.data.objects["FG_Hair"]]:
        freeze(o)
    return lines


def freeze(obj):
    """Keep the shape the modifiers give at this frame, in world space."""
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(obj.evaluated_get(dg), depsgraph=dg)
    me.transform(obj.matrix_world)
    obj.modifiers.clear()
    obj.animation_data_clear()
    obj.parent = None
    obj.matrix_world = Matrix.Identity(4)
    obj.data = me
    for p in me.polygons:
        p.use_smooth = True


# ------------------------------------------------------------------ hair
def hair(body_obj, rig, seed=4):
    """Clumps swept up from the hairline and out from a centre part, short at the sides. Built at rest, on the head bone."""
    rng = random.Random(seed)
    co = coords(body_obj.data)
    head = co[co[:, 2] > 1.80]
    top, cy = float(head[:, 2].max()), float((head[:, 1].min() + 0.012 + head[:, 1].max()) / 2)
    tree = BVHTree.FromPolygons([tuple(c) for c in co], [tuple(p.vertices) for p in body_obj.data.polygons])
    centre = Vector((0, cy, top - 0.085))
    verts, faces, notes = [], [], []

    def scalp(d):
        hit, n, *_ = tree.ray_cast(centre + d.normalized() * 0.3, -d.normalized())
        return (hit, n) if hit is not None else (centre + d.normalized() * 0.09, d.normalized())

    def clump(path, width, thick):
        """A tapered lock along the points, flat side out."""
        base, seg = len(verts), 10
        n = len(path)
        for i, p in enumerate(path):
            t = i / (n - 1)
            ahead = (path[min(i + 1, n - 1)] - path[max(i - 1, 0)]).normalized()
            out = (p - centre)
            out = (out - ahead * out.dot(ahead)).normalized()
            side = ahead.cross(out).normalized()
            w = width * (0.55 + 0.45 * math.sin(math.pi * min(t * 1.5, 0.5) + 0.0)) * (1 - max(0.0, (t - 0.35) / 0.65) ** 1.6)
            h = thick * (1 - 0.8 * t)
            for k in range(seg):
                a = math.tau * k / seg
                ridge = 1 + 0.25 * math.cos(3 * a)
                verts.append(p + side * (w * math.cos(a)) + out * (h * math.sin(a) * ridge))
                notes.append((t, 0.5 + 0.5 * math.cos(a), 0, 1))  # along the lock, across it
        for i in range(n - 1):
            for k in range(seg):
                a, b = base + i * seg + k, base + i * seg + (k + 1) % seg
                faces.append((a, b, b + seg, a + seg))
        faces.append(tuple(reversed(range(base, base + seg))))
        faces.append(tuple(range(base + (n - 1) * seg, base + n * seg)))

    def lock(az, el, sweep, length, lift, width, thick, droop=0.0, rise=0.35):
        """az: 0 front, 90 the figure's left; el: up from the horizon. sweep: direction the lock runs in."""
        a, e = math.radians(az), math.radians(el)
        root, n = scalp(Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e))))
        run = Vector(sweep)
        run = (run - n * run.dot(n)).normalized()
        path, p, d = [root - n * 0.006], root + n * 0.004, (n * (0.6 + lift * 20) + run * 0.6 + Vector((0, 0, rise))).normalized()
        steps = 11
        for i in range(steps):
            path.append(p.copy())
            near, nn = scalp(p - centre)
            high = (p - near).dot(nn)
            goal = lift * math.sin(math.pi * min(1, (i + 2) / steps * 0.9))
            d = (d * 0.55 + run * 0.5 + nn * ((goal - high) * 16) + Vector((0, 0, -droop))).normalized()
            p = p + d * (length / steps)
            near, nn = scalp(p - centre)
            if (p - near).dot(nn) < 0.003:
                p = near + nn * 0.003
        clump(path, width, thick)

    j = lambda a: rng.uniform(-a, a)  # noqa: E731
    for sg in (1, -1):
        # crown and top: locks lifted off a centre part, running out and back, thin enough to show the layers
        for row, (el, n) in enumerate(((39, 8), (47, 9), (56, 9), (66, 7), (78, 4))):
            for i in range(n):
                az = sg * (4 + i * (100 / n) + j(4))
                lock(az, el + j(4), (sg * (0.8 + j(0.25)), 0.55 + j(0.3), 0.1), 0.088 + j(0.024), 0.024 - row * 0.002 + j(0.006),
                     0.0095 + j(0.0025), 0.0055)
        for i in range(8):  # behind, falling into the short nape
            lock(sg * (98 + i * 11 + j(4)), 50 + j(6), (sg * 0.35, 0.7, -0.6), 0.08 + j(0.012), 0.013, 0.011, 0.006)
            lock(sg * (100 + i * 11 + j(4)), 30 + j(5), (sg * 0.15, 0.3, -1), 0.056 + j(0.01), 0.008, 0.010, 0.005)
        for i in range(5):  # temples: hair resting over the short sides
            lock(sg * (42 + i * 11 + j(3)), 32 + j(3), (sg * 0.35, 0.55, -0.7), 0.058 + j(0.012), 0.011, 0.0085, 0.0045)
        # fringe: lifted at the root, falling to the temples as in the sketch
        lock(sg * 5, 39, (sg * 1.0, -0.10, -0.15), 0.112, 0.031, 0.0085, 0.0055, droop=0.15, rise=1.0)
        lock(sg * 9, 37, (sg * 1.0, -0.15, -0.30), 0.108, 0.027, 0.0075, 0.005, droop=0.18, rise=0.9)
        lock(sg * 14, 36, (sg * 1.0, -0.05, -0.45), 0.098, 0.022, 0.0075, 0.005, droop=0.2, rise=0.8)
        lock(sg * 21, 35, (sg * 0.85, 0.1, -0.6), 0.085, 0.018, 0.0075, 0.005, droop=0.18, rise=0.6)
        lock(sg * 30, 34, (sg * 0.7, 0.3, -0.7), 0.07, 0.014, 0.0075, 0.005, droop=0.16, rise=0.5)
        lock(sg * 8, 37, (sg * 0.55, -0.3, -0.9), 0.074, 0.017, 0.0036, 0.0025, droop=0.3, rise=0.6)  # loose strands
        lock(sg * 12, 36, (sg * 0.8, -0.3, -0.8), 0.082, 0.018, 0.0030, 0.002, droop=0.28, rise=0.6)
    me = bpy.data.meshes.new("FG_Hair")
    me.from_pydata([tuple(v) for v in verts], [], faces)
    me.attributes.new("fg_region", "FLOAT_COLOR", "POINT").data.foreach_set("color", np.array(notes, dtype=np.float32).ravel())
    obj = bpy.data.objects.new("FG_Hair", me)
    bpy.context.scene.collection.objects.link(obj)
    me.shade_smooth()
    g = obj.vertex_groups.new(name="head")
    g.add(list(range(len(verts))), 1.0, "REPLACE")
    m = obj.modifiers.new("Armature", "ARMATURE")
    m.object = rig
    obj.parent = rig
    return obj


# ------------------------------------------------------------------ camera passes for the painter
IDS = {"FG_Body": 1, "FG_Hair": 2, "FG_Trousers": 3, "FG_Shoes": 4, "FG_Eyes": 5, "FG_Teeth": 6}


def _emit(name, build):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    end = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(build(nt), end.inputs["Surface"])
    return mat


def _combine(nt, *sockets):
    c, em = nt.nodes.new("ShaderNodeCombineColor"), nt.nodes.new("ShaderNodeEmission")
    for i, s in enumerate(sockets):
        if isinstance(s, (int, float)):
            c.inputs[i].default_value = s
        else:
            nt.links.new(s, c.inputs[i])
    nt.links.new(c.outputs[0], em.inputs["Color"])
    return em.outputs[0]


def passes(cam, size, key, rim, folder):
    """What the painter needs to know about every pixel. key, rim: directions the two lights travel in."""
    scene, layer = bpy.context.scene, bpy.context.view_layer
    scene.camera = cam
    scene.render.engine = "CYCLES"
    scene.render.resolution_x, scene.render.resolution_y = size
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = True
    scene.view_settings.view_transform = "Raw"
    scene.render.image_settings.file_format = "OPEN_EXR"
    scene.render.image_settings.color_mode, scene.render.image_settings.color_depth = "RGBA", "32"
    scene.cycles.diffuse_bounces = 0
    scene.world = None
    figure = [bpy.data.objects[n] for n in IDS]

    def shoot(name, samples, sharp, denoise=False):
        scene.cycles.samples, scene.cycles.use_denoising = samples, denoise
        scene.cycles.pixel_filter_type = "BOX" if sharp else "BLACKMAN_HARRIS"
        scene.cycles.filter_width = 0.01 if sharp else 1.5
        path = os.path.join(folder, f"pass-{name}.exr")
        scene.render.filepath = path
        scene.render.use_persistent_data = True
        bpy.ops.render.render(write_still=True)
        img = bpy.data.images.load(path)
        img.colorspace_settings.name = "Non-Color"
        a = np.empty(size[0] * size[1] * 4, dtype=np.float32)
        img.pixels.foreach_get(a)
        bpy.data.images.remove(img)
        os.unlink(path)
        return a.reshape(size[1], size[0], 4)[::-1].copy()

    for o in figure:
        def ident(nt, n=IDS[o.name]):
            at = nt.nodes.new("ShaderNodeAttribute")
            at.attribute_name = "fg_region"
            sep = nt.nodes.new("ShaderNodeSeparateColor")
            nt.links.new(at.outputs["Color"], sep.inputs[0])
            return _combine(nt, n / 10, sep.outputs[0], sep.outputs[1])
        o.data.materials.clear()
        o.data.materials.append(_emit("fg_id_" + o.name, ident))
    ids = shoot("id", 1, True)

    def geometry(nt):
        ao, cd = nt.nodes.new("ShaderNodeAmbientOcclusion"), nt.nodes.new("ShaderNodeCameraData")
        ao.samples, ao.inputs["Distance"].default_value = 6, 0.10
        return _combine(nt, cd.outputs["View Distance"], ao.outputs["AO"], 0)

    def normal(nt):
        g, t = nt.nodes.new("ShaderNodeNewGeometry"), nt.nodes.new("ShaderNodeVectorTransform")
        t.vector_type, t.convert_from, t.convert_to = "NORMAL", "WORLD", "CAMERA"
        add, sep = nt.nodes.new("ShaderNodeVectorMath"), nt.nodes.new("ShaderNodeSeparateXYZ")
        add.inputs[1].default_value = (2, 2, 2)
        nt.links.new(g.outputs["Normal"], t.inputs[0])
        nt.links.new(t.outputs[0], add.inputs[0])
        nt.links.new(add.outputs[0], sep.inputs[0])
        return _combine(nt, *sep.outputs)

    layer.material_override = _emit("fg_normal", normal)
    nor = (shoot("normal", 1, True)[..., :3] - 2) * np.array([1, 1, -1], dtype=np.float32)  # z towards the viewer
    layer.material_override = _emit("fg_geo", geometry)
    geo = shoot("geo", 4, True)

    def clay(nt):
        n = nt.nodes.new("ShaderNodeBsdfDiffuse")
        n.inputs["Color"].default_value = (1, 1, 1, 1)
        return n.outputs[0]

    layer.material_override = _emit("fg_clay", clay)
    lights = {}
    for name, way in (("key", key), ("rim", rim)):
        sun = bpy.data.objects.new("fg_" + name, bpy.data.lights.new("fg_" + name, "SUN"))
        scene.collection.objects.link(sun)
        sun.data.energy, sun.data.angle = math.pi, 0.0
        sun.rotation_euler = Vector(way).to_track_quat("-Z", "Y").to_euler()
        lights[name] = shoot(name, 4, False)[..., 0]
        bpy.data.objects.remove(sun)
    layer.material_override = None
    solid = ids[..., 3] > 0.5
    return {"id": np.where(solid, np.rint(ids[..., 0] * 10), 0).astype(np.int32), "mouth": ids[..., 1] * solid, "scalp": ids[..., 2] * solid,
            "depth": np.where(solid, geo[..., 0], 100.0).astype(np.float32), "ao": np.where(solid, geo[..., 1], 1.0).astype(np.float32),
            "normal": nor * solid[..., None], "key": lights["key"], "rim": lights["rim"]}


def on_paper(cam, size, points):
    """World points -> pixels (x, y from the top) and distance from the camera."""
    from bpy_extras.object_utils import world_to_camera_view  # type: ignore
    out = []
    for p in points:
        v = world_to_camera_view(bpy.context.scene, cam, Vector(p))
        out.append((v.x * size[0], (1 - v.y) * size[1], (Vector(p) - cam.matrix_world.translation).length))
    return np.array(out, dtype=np.float64)


def irises(cam, size, eyes_obj, rig, radius):
    """Each iris as a ring of pixels, on the front of its eyeball, looking where the head looks."""
    dg = bpy.context.evaluated_depsgraph_get()
    ev = eyes_obj.evaluated_get(dg)
    co = coords(ev.to_mesh()) @ np.array(eyes_obj.matrix_world)[:3, :3].T + np.array(eyes_obj.matrix_world)[:3, 3]
    ev.to_mesh_clear()
    pb = rig.pose.bones["head"]
    spin_ = (rig.matrix_world @ pb.matrix @ pb.bone.matrix_local.inverted()).to_3x3()
    # the head is lowered, the look is not
    ahead, right, up = (np.array(spin_ @ Vector(v).normalized()) for v in ((0, -1, 0.10), (1, 0, 0), (0, 0.10, 1)))
    mid = co.mean(axis=0)
    out = []
    for s in (1, -1):
        ball = co[((co - mid) @ right) * s > 0]
        c = (ball.max(axis=0) + ball.min(axis=0)) / 2
        front = c + ahead * float(((ball - c) @ ahead).max()) * 0.97
        ring = [front + (right * math.cos(a) + up * math.sin(a)) * radius for a in np.linspace(0, math.tau, 28, endpoint=False)]
        p = on_paper(cam, size, [front, *ring])
        out.append({"centre": p[0, :2], "ring": p[1:, :2]})
    return out


def camera(target, az, distance, height, lens):
    cam = bpy.data.objects.new("FG_Camera", bpy.data.cameras.new("FG_Camera"))
    bpy.context.scene.collection.objects.link(cam)
    r = math.radians(az)
    t = Vector(target)
    cam.location = t + Vector((distance * math.sin(r), -distance * math.cos(r), height))
    cam.rotation_euler = (t - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = lens
    cam.data.sensor_fit = "VERTICAL"
    bpy.context.view_layer.update()
    return cam
