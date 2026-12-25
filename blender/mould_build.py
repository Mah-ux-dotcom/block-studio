"""Builds a character by moulding it from basic shapes: no imported body, no assets (runs inside Blender).

mould_person says which shapes, mould_clay fuses them; here they become one skinned mesh with its hair, on a
rig with the bone names of MPFB's default rig, so scenes, fights and comics use it like any other character.
"""
from __future__ import annotations

import math
import time
from pathlib import Path

import bpy  # type: ignore
import bmesh  # type: ignore
import numpy as np

import build_logic as BL
import mould_clay as MC
import mould_person as MP
import mould_clothes as CL
import mpfb_build as MB
from mpfb_build import Stage

DETAIL = {"draft": (.0014, .0050), "standard": (.0012, .0042), "high": (.0011, .0036), "maximum": (.0010, .0032)}
CUT = -.045  # where head and body are joined, in the head's frame
EYE_COLORS_SRGB = {"brown": (.30, .16, .07), "dark brown": (.13, .07, .04), "black": (.05, .04, .04), "blue": (.13, .38, .75), "light blue": (.42, .68, .90),
                   "green": (.16, .48, .24), "hazel": (.42, .32, .12), "amber": (.80, .46, .08), "gold": (.90, .66, .12), "golden": (.90, .66, .12),
                   "yellow": (.90, .78, .15), "grey": (.45, .50, .55), "gray": (.45, .50, .55), "silver": (.66, .70, .76), "red": (.70, .06, .06),
                   "crimson": (.62, .03, .08), "violet": (.44, .20, .70), "purple": (.44, .20, .70), "pink": (.88, .40, .60), "orange": (.90, .42, .08),
                   "teal": (.08, .50, .50), "white": (.86, .88, .92)}


def lin(rgb):
    return np.array(BL.linear_rgba(rgb)[:3])


def mesh_object(name, v, faces, materials, face_material=None, colour=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata(np.asarray(v).tolist(), [], [tuple(f) if f[2:3] != f[3:4] else tuple(f[:3]) for f in np.asarray(faces).tolist()] if isinstance(faces, np.ndarray) else faces)
    for m in materials:
        me.materials.append(m)
    if face_material is not None:
        me.polygons.foreach_set("material_index", np.asarray(face_material, np.int32))
    me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), bool))
    if colour is not None:
        layer = me.color_attributes.new("BT_Color", "FLOAT_COLOR", "POINT")
        layer.data.foreach_set("color", np.concatenate([colour, np.ones((len(colour), 1))], 1).astype(np.float32).ravel())
    me.update()
    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def coloured(mat, tone):
    """The material takes its colour from the moulded skin itself (attribute BT_Color)."""
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    sock = bsdf.inputs["Base Color"]
    for link in list(sock.links):
        nt.links.remove(link)
    sock.default_value = (*tone, 1)
    node = nt.nodes.new("ShaderNodeVertexColor")
    node.layer_name = "BT_Color"
    nt.links.new(node.outputs["Color"], sock)
    return mat


# ---------------------------------------------------------------- rig
def make_rig(person, name):
    arm = bpy.data.armatures.new(name)
    rig = bpy.data.objects.new(name + ".rig", arm)
    bpy.context.scene.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    joints = person.joints()
    for n, (parent, a, b) in joints.items():
        eb = arm.edit_bones.new(n)
        eb.head, eb.tail = a, b
    for n, (parent, _, _) in joints.items():
        arm.edit_bones[n].parent = arm.edit_bones[parent] if parent else None
    bpy.ops.object.mode_set(mode="OBJECT")
    rig.show_in_front = True
    return rig


# how thick the flesh around each bone is: a point belongs to the bone it is relatively closest to
FLESH = {"root": None, "eye": None, "jaw": None, "spine05": .13, "spine04": .125, "spine03": .13, "spine02": .15, "spine01": .11, "neck01": .06, "neck02": .06,
         "neck03": .06, "head": .10, "clavicle": .05, "shoulder01": .06, "upperarm01": .056, "upperarm02": .046, "lowerarm01": .042, "lowerarm02": .034,
         "wrist": .034, "finger": .011, "pelvis": .10, "upperleg01": .092, "upperleg02": .074, "lowerleg01": .056, "lowerleg02": .042, "foot": .044, "toe1-1": .034}


def weights(v, joints, scale, only_head=None):
    """{bone: weights} for points v; at most four bones each."""
    names, W = [], []
    for n, (_, a, b) in joints.items():
        base = n.split(".")[0]
        r = FLESH.get("finger" if base.startswith("finger") else base)
        if r is None:
            continue
        if base == "head":  # the bone starts at the skull's base; the face belongs to it
            a, b = np.array(a) + np.array([0, -.03, .02]), b
        d, _ = MC.segment(np.asarray(v, np.float32), MC.vec(*a), MC.vec(*b))
        rel = np.maximum(d, .001) / (r * scale)
        w = rel ** -7.0
        if n.endswith(".L"):
            w = w * MP.smooth(v[:, 0], -.012, .012)
        elif n.endswith(".R"):
            w = w * MP.smooth(-v[:, 0], -.012, .012)
        names.append(n)
        W.append(w)
    W = np.stack(W, 1)
    if only_head is not None:
        W = W * (1 - only_head[:, None])
        W[:, names.index("head")] += only_head * 1e6
    keep = np.argsort(-W, axis=1)[:, :4]
    top = np.take_along_axis(W, keep, 1)
    top = top / np.maximum(top.sum(1), 1e-12)[:, None]
    return names, keep, top


def bind(obj, rig, v, joints, scale, only_head=None, jaw=None):
    names, keep, top = weights(v, joints, scale, only_head)
    if jaw is not None:
        top = top * (1 - jaw[:, None])
    for i, n in enumerate(names):
        rows, cols = np.nonzero(keep == i)
        w = top[rows, cols]
        use = w > .004
        if not use.any():
            continue
        g = obj.vertex_groups.new(name=n)
        q = np.round(w[use] * 50).astype(int)  # vertices of equal weight are added together: much faster
        rows = rows[use]
        for level in np.unique(q):
            if level:
                g.add(rows[q == level].tolist(), level / 50, "REPLACE")
    if jaw is not None and (jaw > .01).any():
        g = obj.vertex_groups.new(name="jaw")
        q = np.round(jaw * 25).astype(int)
        for level in np.unique(q):
            if level:
                g.add(np.nonzero(q == level)[0].tolist(), level / 25, "REPLACE")
    attach(obj, rig)


def attach(obj, rig, group=None):
    if group:
        obj.vertex_groups.new(name=group).add(list(range(len(obj.data.vertices))), 1.0, "REPLACE")
    obj.parent = rig
    m = obj.modifiers.new("Armature", "ARMATURE")
    m.object = rig


# ---------------------------------------------------------------- head with its hair
def mould_head(person, body_block, h):
    """The head and the hair growing out of it, as one mesh in the head's frame."""
    t = person.t
    lo, hi = np.array([-.112, -.128, CUT - .012]), np.array([.112, .132, .262])
    bald = MC.Block(lo, hi, max(h, .0014)).press(person.neck_in_head_frame()).press(person.head)
    s, chin = person.head_scale, person.chin

    def clear_at(p):
        inside = np.all((p > lo) & (p < hi), axis=1)
        d = np.where(inside, bald.at(p), np.inf)
        below = p[:, 2] < CUT + .05
        if below.any():
            w = p[below] * s + np.array([0, 0, chin])
            d[below] = np.minimum(d[below], body_block.at(w) / s)
        return np.where(np.isinf(d), MC.FAR, d).astype(np.float32)

    grown = MP.hair(t, bald.at, clear_at)
    if grown and grown[0].ops:
        reach = [MC._reach(op) for op in grown[0].ops]
        lo = np.minimum(lo, np.min([a for a, _, _ in reach], 0) - .006)
        hi = np.maximum(hi, np.max([b for _, b, _ in reach], 0) + .006)
    h = max(h, (float(np.prod(hi - lo)) / 3.2e7) ** (1 / 3))  # long hair takes a larger, slightly coarser grid
    block = MC.Block(lo, hi, h).press(person.neck_in_head_frame()).press(person.head)
    x, y, z = block.points()
    skin_f = np.maximum(block.F, CUT - z)
    bare = skin_f.copy()
    hair_f = None
    if grown:
        clay, cap, sides = grown
        at, p = block.window(np.array([-.1, -.12, .03]), np.array([.1, .13, .26]))
        capped = np.full_like(block.F, MC.FAR)
        capped[at] = cap(p, block.F[at])[0]
        locks = block.like(np.full_like(block.F, MC.FAR)).press(clay)
        hair_f = MC.melt(locks.F, capped, .004)
    beard = MP.beard(t, block)
    if beard is not None:
        hair_f = beard if hair_f is None else np.minimum(hair_f, beard)
    if hair_f is not None:
        skin_f = MC.melt(skin_f, hair_f, .0030)
    v, q = MC.skin(block.like(skin_f))
    v = MC.relax(v, q, 2)
    # how much of every point is hair: soft at the roots, so the colour comes out of the scalp
    if hair_f is None:
        share = np.zeros(len(v))
    else:
        share = MP.smooth(block.like(bare).at(v) - block.like(hair_f).at(v), -.0016, .0022)
    # open the neck where the body continues
    faces = ~((v[q][:, :, 2] < CUT + h * .8).all(1) & (share[q].max(1) < .5))
    v, q, used = MC.only(v, q, faces)
    return v, q, share[used], bald


def thin_out(obj, share, limit=230000):
    """Hair does not need the face's fine grid: fewer points there, every point kept in the skin."""
    n = len(obj.data.vertices)
    g = obj.vertex_groups.new(name="BT_HairShare")
    q = np.round(share * 20).astype(int)
    for level in np.unique(q):
        if level:
            g.add(np.nonzero(q == level)[0].tolist(), level / 20, "REPLACE")
    obj.data.attributes.new("BT_Share", "FLOAT", "POINT").data.foreach_set("value", share.astype(np.float32))
    hairy = float((share > .5).sum())
    if hairy > limit:
        m = obj.modifiers.new("Thin", "DECIMATE")
        m.vertex_group = g.name
        m.vertex_group_factor = 10.0
        m.ratio = (n - hairy + limit) / n
        me = bpy.data.meshes.new_from_object(obj.evaluated_get(bpy.context.evaluated_depsgraph_get()), preserve_all_data_layers=True, depsgraph=bpy.context.evaluated_depsgraph_get())
        obj.modifiers.clear()
        obj.data = me
        me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), bool))
    layer = obj.data.attributes["BT_Share"]
    out = np.empty(len(obj.data.vertices), np.float32)
    layer.data.foreach_get("value", out)
    obj.data.attributes.remove(layer)
    obj.vertex_groups.clear()
    return out


def head_colours(person, v, share, tone, hair_rgb):
    t = person.t
    col = np.tile(tone, (len(v), 1))
    x, y, z = np.abs(v[:, 0]), v[:, 1], v[:, 2]
    front = MP.smooth(-y, .055, .070)
    # lips, blush on cheeks, nose and ears, a little shade around the eyes
    lips = MP.lips_mask(t, v)
    lip = tone * np.array([.86, .52, .50]) if t["female"] > .5 else tone * np.array([.86, .64, .60])
    col += (lip - col) * (lips * (.80 if t["female"] > .5 else .55))[:, None]
    warm = np.exp(-(((x - .040) / .017) ** 2 + ((z - .078) / .013) ** 2)) * front * .30
    warm += np.exp(-((x / .010) ** 2 + ((z - .076) / .009) ** 2)) * front * .22 + MP.smooth(x, .069, .076) * (z > .07) * (z < .14) * .3
    col += (tone * np.array([1.0, .74, .70]) - col) * np.clip(warm, 0, 1)[:, None]
    e = MP.eye(t)
    shade = np.exp(-(((x - e["c"][0]) / .022) ** 2 + ((z - e["c"][2] - .004) / .011) ** 2)) * front * .22
    col += (tone * np.array([.72, .58, .56]) - col) * shade[:, None]
    # hair: darker at the root, a little lighter along the length
    fine = .90 + .16 * np.sin(v[:, 0] * 610 + v[:, 2] * 90) * np.sin(v[:, 1] * 570 + v[:, 2] * 70)
    hair = hair_rgb[None] * fine[:, None]
    return col + (hair - col) * share[:, None]


def strip(points_a, points_b):
    """Quads between two lines of points."""
    n = len(points_a)
    v = np.concatenate([points_a, points_b])
    return v, [(i, i + 1, n + i + 1, n + i) for i in range(n - 1)]


def merge(parts):
    V, F, n = [], [], 0
    for v, f in parts:
        V.append(np.asarray(v))
        F += [tuple(i + n for i in face) for face in f]
        n += len(v)
    return np.concatenate(V), F


def both_sides(parts):
    return parts + [(np.asarray(v) * np.array([-1, 1, 1]), [tuple(reversed(f)) for f in faces]) for v, faces in parts]


def lashes(t):
    e = MP.eye(t)
    f = t["female"]
    s = np.linspace(-1, 1, 40)
    edge = MP.lid_curve(e, s, True)
    thick = (.0011 + .0008 * f) * (.35 + .65 * MP.smooth(s, -1, .2)) * (1 - .35 * MP.smooth(s, .8, 1))
    wing = np.where(s > .7, (s - .7) / .3, 0) * (.0008 + .0016 * f)
    parts = [strip(MP.on_lid(e, s, edge - .0004, .0004), MP.on_lid(e, s * (1 + .05 * (s > 0)), edge + thick + wing, .0007))]
    low = MP.lid_curve(e, s, False)
    parts.append(strip(MP.on_lid(e, s[14:], low[14:] - .0004, .0003), MP.on_lid(e, s[14:], low[14:] + .0001, .0003)))
    count = int(6 + 9 * f)
    for i in range(count):  # single hairs toward the outer corner
        s0 = -.35 + 1.3 * i / (count - 1)
        top = float(MP.lid_curve(e, np.array(min(s0, .995)), True)) + .0009
        ln = (.0018 + .0030 * f) * (.55 + .45 * i / (count - 1))
        a, b = (MP.on_lid(e, np.array([s0 + d]), np.array([top]), .0005) for d in (-.030, .030))
        c = MP.on_lid(e, np.array([s0 + .10 + .10 * i / count]), np.array([top + ln * .55]), .0008 + ln * .8)
        parts.append((np.concatenate([a, b, c]), [(0, 1, 2)]))
    return merge(both_sides(parts))


def brows(t, bald):
    """Brow hairs lying on the skin, following the brow bone."""
    f = t["female"]
    e = MP.eye(t)
    x0, x1 = .0105 - .001 * f, .0505
    z0 = .1288 + .0022 * t["browHeight"] + .0014 * f
    thick = .0042 * (1 + .45 * t["browThickness"]) * (1 - .32 * f)
    slope = .0065 + .0050 * t["browAngle"] - .0015 * f
    parts = []
    count = 46
    for i in range(count):
        s = i / (count - 1)
        x = x0 + (x1 - x0) * s
        arch = slope * math.sin(min(1.0, s / .68) * math.pi / 2) - .0105 * max(0, s - .68) ** 1.25
        w = thick * (1 - .75 * s ** 2.2) * (.72 + .28 * min(1, s * 6))
        ln = .0090 * (1 - .35 * s)
        for lane in (-1, 0, 1):
            zc = z0 + arch + lane * w * .33
            tilt = (1.15 - 1.05 * min(1, s * 2.2)) - .25 * lane - .35 * s
            mid, d = np.array([x, zc]), np.array([math.cos(tilt), math.sin(tilt)])
            side = np.array([-d[1], d[0]]) * w * .30
            pts = [mid - d * ln * .4 + side * .4, mid - d * ln * .4 - side * .4, mid - side, mid + d * ln * .6, mid + side]
            parts.append((on_face(bald, np.array(pts), .0005 + .0002 * (lane + 1)), [(0, 1, 2, 3, 4)]))
    return merge(both_sides(parts))


def on_face(block, xz, lift):
    """Points straight in front of the face moved onto its skin."""
    y = np.full(len(xz), -.105)
    for _ in range(24):
        p = np.stack([xz[:, 0], y, xz[:, 1]], 1)
        y = y + np.maximum(block.at(p) - lift, -.002) * .8
    return np.stack([xz[:, 0], y, xz[:, 1]], 1)


def eyeballs(person, rig, iris):
    t = person.t
    e = MP.eye(t)
    s = person.head_scale
    R = e["R"] * s
    mat = MB.eye_material(R, iris)
    ramp = next(n for n in mat.node_tree.nodes if n.type == "VALTORGB").color_ramp
    grow = 1.02 + .08 * t["eyeSize"] + .06 * t["female"]
    for el in ramp.elements[1:]:
        el.position = min(.9, el.position * grow)
    shine = bpy.data.materials.new("BT_EyeShine")
    shine.use_nodes = True
    nt = shine.node_tree
    nt.nodes.clear()
    em, o = nt.nodes.new("ShaderNodeEmission"), nt.nodes.new("ShaderNodeOutputMaterial")
    em.inputs["Strength"].default_value = 1.0
    nt.links.new(em.outputs[0], o.inputs["Surface"])
    made = []
    for side, g in (("l", 1), ("r", -1)):
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=40, v_segments=24, radius=R)
        # a small highlight, always upper left, as comics draw it
        for cx, cz, r in ((-.24, .26, .115), (.20, -.20, .055)):
            ring = []
            for k in range(14):
                a = k / 14 * 2 * math.pi
                px, pz = (cx + r * math.cos(a)) * R, (cz + r * 1.15 * math.sin(a)) * R
                ring.append(bm.verts.new((px, -math.sqrt(max(R * R * 1.006 - px * px - pz * pz, 0)), pz)))
            face = bm.faces.new(ring)
            face.material_index = 1
        me = bpy.data.meshes.new(f"BT_Eye_{side}")
        bm.to_mesh(me)
        bm.free()
        me.materials.append(mat)
        me.materials.append(shine)
        me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), bool))
        obj = bpy.data.objects.new(f"BT_Eye_{side}", me)
        bpy.context.scene.collection.objects.link(obj)
        c = person.from_head(np.array([e["c"][0] * g, e["c"][1], e["c"][2]]))
        obj.location = c
        obj.parent, obj.parent_type, obj.parent_bone = rig, "BONE", "head"
        bpy.context.view_layer.update()
        obj.matrix_world = __import__("mathutils").Matrix.Translation(c)
        made.append(obj)
    return made


def sew(obj, height, near):
    """Close the ring between head and body, so the figure is one skin."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    # the body's ring around the neck and the head's: closed, level, and going round the middle
    links = {}
    for e in bm.edges:
        if e.is_boundary and all(abs(v.co.z - height) < near for v in e.verts):
            for v in e.verts:
                links.setdefault(v, []).append(e)
    rings, seen = [], set()
    for start in links:
        if start in seen:
            continue
        ring, todo = set(), [start]
        while todo:
            v = todo.pop()
            if v in seen:
                continue
            seen.add(v)
            ring.add(v)
            todo += [w for e in links[v] for w in e.verts if w not in seen]
        xs = [v.co.x for v in ring]
        if min(xs) < -.02 and max(xs) > .02 and all(len(links[v]) == 2 for v in ring):
            faces = {f for v in ring for f in v.link_faces}
            if all(f.material_index == 0 for f in faces):  # skin, not hair or beard
                above = sum(f.calc_center_median().z for f in faces) / len(faces) > sum(v.co.z for v in ring) / len(ring)
                rings.append((above, len(ring), ring))
    # one edge has the head above it, the other the body below it
    rings = [max((r for r in rings if r[0] is side), key=lambda r: r[1])[2] for side in (True, False) if any(r[0] is side for r in rings)]
    edges = list({e for ring in rings for v in ring for e in links[v]})
    done = False
    if len(rings) == 2:
        try:
            res = bmesh.ops.bridge_loops(bm, edges=edges)
            for f in res["faces"]:
                f.smooth = True
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
            seam = [v for v in bm.verts if abs(v.co.z - height) < near * 1.6]
            for _ in range(14):
                bmesh.ops.smooth_vert(bm, verts=seam, factor=.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
            done = bool(res["faces"])
        except RuntimeError:
            pass
        bm.to_mesh(obj.data)
    left = 0 if done else len(links)
    bm.free()
    return done, left


# ---------------------------------------------------------------- build
def build(spec, output_dir, options=None):
    options = options or {}
    quality = options.get("quality", "standard")
    fine, coarse = DETAIL.get(quality, DETAIL["standard"])
    out = Path(output_dir)
    (out / "renders").mkdir(parents=True, exist_ok=True)
    (out / "exports").mkdir(parents=True, exist_ok=True)
    report = {"version": 3, "mode": "build", "maker": "mould", "character_id": spec.get("id"), "name": spec.get("name"), "blender_version": bpy.app.version_string,
              "options": {"quality": quality, "pose": options.get("pose", "relaxed")}, "stages": [], "outputs": {"renders": {}, "exports": {}}}
    options = {**options, "rig": "default", "light": .42}
    if options.get("renders") is None:
        options["renders"] = ["full_body", "three_quarter", "portrait", "face_front", "face_34", "face_side", "clay"]
    if options.get("exports") is None:
        options.pop("exports", None)
    person = rig = body = None
    tone = lin(BL.SKIN_TONES_SRGB.get(spec.get("skinTone", "medium"), BL.SKIN_TONES_SRGB["medium"]))
    hair_srgb = BL.HAIR_COLORS_SRGB.get((spec.get("hair") or {}).get("color"), BL.HAIR_COLORS_SRGB["brown"])
    parts = {}

    with Stage(report, "shapes") as st:
        MB.clear_scene()
        person = MP.Person(spec)
        st["details"] = {"body": len(person.body.ops), "head": len(person.head.ops), "height": round(person.t["height"], 3)}

    with Stage(report, "mould_body") as st:
        t0 = time.time()
        sc = person.scale
        block = MC.Block((-.66 * sc, -.26 * sc, -.030), (.66 * sc, .22 * sc, person.chin + .02), coarse).press(person.body)
        parts["block"] = block
        st["details"] = {"seconds": round(time.time() - t0, 1)}

    with Stage(report, "mould_head_and_hair") as st:
        t0 = time.time()
        hv, hq, share, bald = mould_head(person, parts["block"], fine)
        colours = head_colours(person, hv, share, tone, lin(hair_srgb))
        parts.update(hv=hv, hq=hq, share=share, bald=bald, hc=colours)
        st["details"] = {"vertices": len(hv), "hair_share": round(float((share > .5).mean()), 2), "seconds": round(time.time() - t0, 1)}

    with Stage(report, "clothing") as st:
        t0 = time.time()
        plan = CL.wardrobe(spec, person.t)
        parts["clothes"] = CL.sew_clothes(person, parts["block"], plan)
        st["details"] = {"garments": [g["name"] for g in parts["clothes"]], "seconds": round(time.time() - t0, 1)}
        for item in plan["unknown"]:
            st["missing"].append(f"Clothes: does not know how to make '{item}' yet.")

    with Stage(report, "one_skin") as st:
        cut = person.chin + CUT * person.head_scale
        block = parts["block"]
        z = block.points()[2]
        # where hair or a beard hangs over the neck its edge is not a plain ring: there the body runs on
        # a little way up inside the neck of the head instead of being stitched to it
        look = person.t["hair"]
        overlap = .016 if person.t["facialHair"] == "beard" or look["length"] in ("medium", "long") and look["style"] not in ("bun", "afro") else 0
        cut += overlap
        bv, bq = MC.skin(block.like(np.maximum(block.F + (.0020 * MP.smooth(z, cut - overlap - .006, cut - overlap * .4) if overlap else 0), z - cut)))
        bv = MC.relax(bv, bq, 3)
        keep = ~(bv[bq][:, :, 2] > cut - coarse * .8).all(1)
        # skin that is well under cloth is not needed and must not poke through
        for g in parts["clothes"]:
            if g["hides"]:
                keep &= ~((g["block"].at(bv)[bq] < -.0045) & (bv[bq][:, :, 2] < cut - .035)).all(1)
        bv, bq, _ = MC.only(bv, bq, keep)
        hw = person.from_head(parts["hv"])
        v = np.concatenate([bv, hw])
        q = np.concatenate([bq, parts["hq"] + len(bv)])
        share = np.concatenate([np.zeros(len(bv)), parts["share"]])
        colour = np.concatenate([body_colours(person, bv, tone), parts["hc"]])
        skin_mat = coloured(MB.procedural_skin("BT_Skin_" + str(spec.get("name", "character")), (.5, .5, .5)), tone)
        next(n for n in skin_mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Roughness"].default_value = .56
        hair_mat = coloured(hair_material((spec.get("hair") or {}).get("style") == "buzz"), lin(hair_srgb))
        is_hair = share[q].mean(1) > .5
        body = mesh_object("Human", v, q, [skin_mat, hair_mat], is_hair.astype(np.int32), colour)
        parts["share"] = thin_out(body, share)
        joined, open_edges = sew(body, cut, coarse * 3) if not overlap and not any(g["hides"] == "neck" for g in parts["clothes"]) else (False, 0)
        st["details"] = {"vertices": len(body.data.vertices), "neck_joined": joined, "neck_overlaps": bool(overlap), "open_edges": open_edges}
        parts["nb"] = len(bv)

    with Stage(report, "rig") as st:
        rig = make_rig(person, "Human")
        joints = person.joints()
        n = len(body.data.vertices)
        v = np.empty(n * 3)
        body.data.vertices.foreach_get("co", v)
        v = v.reshape(-1, 3)
        head_pts = (v - np.array([0, 0, person.chin])) / person.head_scale
        only_head = np.maximum(MP.smooth(head_pts[:, 2], .010, .045), parts["share"] > .5)
        jaw = MP.jaw_mask(person.t, head_pts) * (parts["share"] < .5)
        bind(body, rig, v, joints, person.scale, only_head.astype(float), jaw)
        for g in parts["clothes"]:
            gv, gq = g["mesh"]
            obj = mesh_object(g["name"], gv, gq, [MB.fabric_material(g["name"], g["rgb"], g["kind"])])
            bind(obj, rig, gv, joints, person.scale)
        st["details"] = {"bones": len(joints)}

    with Stage(report, "eyes_brows_lashes") as st:
        look = spec.get("look") or {}
        iris = EYE_COLORS_SRGB.get(str(look.get("eyeColor") or "").lower(), EYE_COLORS_SRGB["dark brown" if spec.get("race") in ("East Asian", "African", "South Asian") else "brown"])
        eyeballs(person, rig, iris)
        dark = np.minimum(lin(hair_srgb) * .30, .10) if (spec.get("hair") or {}).get("color") not in ("white", "silver", "blonde", "blond", "grey", "gray") else lin(hair_srgb) * .42
        for name, (pv, pf), rgb in (("BT_Lashes", lashes(person.t), (.012, .009, .009)), ("BT_Brows", brows(person.t, parts["bald"]), dark)):
            m = bpy.data.materials.new(name)
            m.use_nodes = True
            m.use_backface_culling = False
            b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
            b.inputs["Base Color"].default_value = (*[float(c) for c in rgb], 1)
            b.inputs["Roughness"].default_value = .8
            obj = mesh_object(name, person.from_head(pv), pf, [m])
            attach(obj, rig, "head")
        st["details"] = {"eyes": look.get("eyeColor") or "by default"}
        if look.get("eyeColor") and str(look["eyeColor"]).lower() not in EYE_COLORS_SRGB:
            st["missing"].append(f"Eye colour '{look['eyeColor']}' is unknown; used brown.")

    if any(s["status"] == "failed" for s in report["stages"]) or rig is None:
        report["status"] = "failed"
        return report
    MB.present(report, spec, options, out, body, rig, quality)
    statuses = [s["status"] for s in report["stages"]]
    report["status"] = "failed" if "failed" in statuses else "partial" if "partial" in statuses else "succeeded"
    return report


def hair_material(cropped=False):
    mat = bpy.data.materials.new("BT_Hair")
    mat.use_nodes = True
    b = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Roughness"].default_value = .85 if cropped else .55
    if cropped:  # stubble: fine points instead of locks
        nt = mat.node_tree
        dots, bump = nt.nodes.new("ShaderNodeTexNoise"), nt.nodes.new("ShaderNodeBump")
        dots.inputs["Scale"].default_value = 650.0
        bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = .5, .001
        where = nt.nodes.new("ShaderNodeTexCoord")
        nt.links.new(where.outputs["Object"], dots.inputs["Vector"])
        nt.links.new(dots.outputs[0], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    return mat


def body_colours(person, v, tone):
    """Skin with a little more blood in the hands, elbows, knees and feet."""
    col = np.tile(tone, (len(v), 1))
    warm = np.zeros(len(v))
    J = person.joints()
    for n, r, k in (("lowerarm01", .045, .22), ("finger2-1", .055, .28), ("lowerleg01", .055, .20), ("toe1-1", .06, .22)):
        for side in "LR":
            warm = np.maximum(warm, k * np.exp(-(np.linalg.norm(v - np.array(J[f"{n}.{side}"][1]), axis=1) / (r * person.scale)) ** 2))
    return col + (tone * np.array([1.0, .72, .66]) - col) * warm[:, None]
