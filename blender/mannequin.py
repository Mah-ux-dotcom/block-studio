"""Plain, poseable mannequins that stand in for characters the artist draws later (runs inside Blender).

The body is sculpted like clay: every part (skull, jaw, neck, chest, arms, hands, legs) is a chain of
metaballs, and Blender's metaballs melt into each other where they meet, so the shoulders flow into the
chest and the neck into the head as one smooth surface, with soft fillets at every joint instead of
separate tubes pushed together. The surface is turned into one mesh on an armature whose skin weights fall
off smoothly from each bone, so joints bend like soft clay; it can be re-posed by hand in scene.blend.
Arms and legs are modelled a little spread (so they do not melt into the body or each other); pose()
takes that into account. Blue lines on the head (centre and eye line) and chest show which way it faces.
"""
from __future__ import annotations

import math

import bpy  # type: ignore
import numpy as np
from mathutils import Matrix, Quaternion, Vector  # type: ignore

import mannequin_logic as M

ARM_SPREAD, LEG_SPREAD = 50.0, 7.0  # degrees the rest pose holds the limbs away from the body
CHAIN, SINGLE = 0.7145, 0.575  # metaball surface radius / element radius: in a dense chain, and alone
TINTS = [(0.62, 0.72, 0.86), (0.90, 0.70, 0.60), (0.66, 0.82, 0.68), (0.80, 0.70, 0.88), (0.90, 0.82, 0.56), (0.62, 0.82, 0.84)]


def material(name, colour, emit=False):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (*colour, 1)
    b.inputs["Roughness"].default_value = 0.75
    if emit:
        b.inputs["Base Color"].default_value = (0, 0, 0, 1)
        b.inputs["Emission Color"].default_value = (*colour, 1)
        b.inputs["Emission Strength"].default_value = 1.0
    return m


class Shape:
    """Rings of points joined into closed tubes, each tied to one bone."""

    def __init__(self):
        self.v, self.f, self.mat, self.group = [], [], [], {}

    def tube(self, rings, bone, mat, closed=False):
        base, n = len(self.v), len(rings[0])
        for r in rings:
            self.v += r
        self.group.setdefault(bone, []).extend(range(base, len(self.v)))
        for a in range(len(rings) - (0 if closed else 1)):
            b = (a + 1) % len(rings)
            for i in range(n):
                j = (i + 1) % n
                self.f.append((base + a * n + i, base + a * n + j, base + b * n + j, base + b * n + i))
                self.mat.append(mat)
        if not closed:
            for r in (0, len(rings) - 1):
                self.f.append(tuple(base + r * n + i for i in range(n)))
                self.mat.append(mat)

    def limb(self, a, b, profile, bone, mat=0, flat=1.0):
        """profile: [(t along a-b, radius)]; flat squashes it front to back."""
        a, b = Vector(a), Vector(b)
        d = (b - a).normalized()
        side = Vector((1, 0, 0)) if abs(d.x) < 0.9 else Vector((0, 1, 0))
        side = (side - d * side.dot(d)).normalized()
        front = d.cross(side)
        self.tube([[tuple(a.lerp(b, t) + side * r * math.cos(q) + front * r * flat * math.sin(q))
                    for q in (i * math.tau / 20 for i in range(20))] for t, r in profile], bone, mat)

    def ball(self, c, size, bone, mat=0, power=1.0):
        c, rings = Vector(c), []
        for k in range(13):
            a = -math.pi / 2 + math.pi * (0.02 + 0.96 * k / 12)
            r = math.cos(a) ** power
            rings.append([tuple(c + Vector((size[0] * r * math.cos(q), size[1] * r * math.sin(q), size[2] * math.sin(a))))
                          for q in (i * math.tau / 24 for i in range(24))])
        self.tube(rings, bone, mat)

    def loop(self, points, thick, bone, mat):
        n, rings = len(points), []
        for k, p in enumerate(points):
            p, d = Vector(p), (Vector(points[(k + 1) % n]) - Vector(points[k - 1])).normalized()
            u = d.orthogonal().normalized()
            w = d.cross(u)
            rings.append([tuple(p + u * thick * math.cos(q) + w * thick * math.sin(q)) for q in (i * math.tau / 6 for i in range(6))])
        self.tube(rings, bone, mat, True)


class Clay:
    """Shape API of Shape (limb, ball) that records metaball elements: (centre, radius, size, rotation, bone)."""

    def __init__(self):
        self.el = []

    def limb(self, a, b, profile, bone, mat=0, flat=1.0):
        a, b = Vector(a), Vector(b)
        L = (b - a).length
        if L < 1e-6:
            return
        d = (b - a).normalized()
        side = Vector((1, 0, 0)) if abs(d.x) < 0.9 else Vector((0, 1, 0))
        side = (side - d * side.dot(d)).normalized()
        front = d.cross(side)
        q = Matrix((side, front, d)).transposed().to_quaternion()
        ts, rs = [p[0] for p in profile], [p[1] for p in profile]
        t = 0.0
        while True:
            rad = float(np.interp(t, ts, rs))
            self.el.append((a.lerp(b, t), rad / CHAIN, (1.0, flat, 1.0), q, bone))
            if t >= 1.0:
                break
            t = min(1.0, t + max(0.25 * rad / CHAIN, 0.002) / L)

    def ball(self, c, size, bone, mat=0, power=1.0):
        big = max(size)
        if mat == 1:  # joint balls: a soft swelling only, the chains already meet there
            big, size = big * 0.82, tuple(x * 0.82 for x in size)
        self.el.append((Vector(c), big / SINGLE, tuple(x / big for x in size), Quaternion(), bone))

    def spread(self, bones, pivot, rot):
        """Turn the elements of these bones about pivot (the rest pose holds the limbs out)."""
        for i, (c, rad, size, q, bone) in enumerate(self.el):
            if bone in bones:
                self.el[i] = (pivot + rot @ (c - pivot), rad, size, rot.to_quaternion() @ q, bone)

    def mesh(self, name, resolution):
        mb = bpy.data.metaballs.new(name)
        mb.resolution = mb.render_resolution = resolution
        mb.threshold = 0.6
        obj = bpy.data.objects.new(name + "_clay", mb)
        bpy.context.scene.collection.objects.link(obj)
        for c, rad, size, q, _ in self.el:
            round_ = all(abs(x - 1.0) < 1e-3 for x in size)
            e = mb.elements.new(type="BALL" if round_ else "ELLIPSOID")
            e.co, e.radius, e.stiffness = c, rad, 2.0
            if not round_:
                e.size_x, e.size_y, e.size_z = size
                e.rotation = q
        me = bpy.data.meshes.new_from_object(obj.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        me.name = name
        bpy.data.objects.remove(obj)
        bpy.data.metaballs.remove(mb)
        return me

    def weights(self, verts, k):
        """{bone: weights per vertex}: a vertex belongs to the bones whose clay it is made of: the share each
        bone's metaballs add to the field there (the same field that shapes the surface), so a ribcage stays
        with the chest when an arm moves, and the fillet where two parts melt together bends smoothly."""
        bones = sorted({e[4] for e in self.el})
        field = np.zeros((len(bones), len(verts)), dtype=np.float64)
        near = np.full((len(bones), len(verts)), 1e9, dtype=np.float32)
        index = {b: i for i, b in enumerate(bones)}
        for c, rad, size, q, bone in self.el:
            m = np.array(q.to_matrix(), dtype=np.float64)
            local = (verts - np.array(c, dtype=np.float64)) @ m  # into the element's axes
            local /= np.array(size, dtype=np.float64)
            r2 = (local ** 2).sum(axis=1) / (rad * rad)
            field[index[bone]] += np.clip(1 - r2, 0, None) ** 3
            np.minimum(near[index[bone]], np.sqrt(r2) * rad - rad * SINGLE, out=near[index[bone]])
        w = field ** 2
        lost = w.sum(axis=0) < 1e-9  # outside every field (should not happen on the surface): nearest clay
        w[:, lost] = np.exp(-(near[:, lost] - near[:, lost].min(axis=0)) / (0.011 * k))
        w /= w.sum(axis=0)
        w[w < 0.03] = 0
        w /= w.sum(axis=0)
        return {b: w[bi] for bi, b in enumerate(bones)}


def limb_rest(side, leg=False):
    """Rotation from a hanging limb to the spread rest pose (about the world Y axis)."""
    angle = (LEG_SPREAD if leg else ARM_SPREAD) * (-1 if side == "L" else 1)
    return Matrix.Rotation(math.radians(angle), 3, "Y")


def build(name, height=1.7, gender="unspecified", age=25, index=0, build="average", jaw=None, fists=False):
    """(armature, [mesh]) in a collection of their own, standing at the origin and facing -Y.
    build: average | athletic | muscular | slim (mannequin_logic.BUILDS); jaw "sharp": an angular V jaw."""
    bones, (hw, hd, hh) = M.joints(height, gender, age, build)
    bd = M.build_of(build)
    sharp = jaw == "sharp" or (jaw is None and build == "muscular")
    k = height
    s = Clay()
    gd = Shape()  # guide lines stay thin crisp rings on top of the clay
    f = gender == "female"
    A = {b: Vector(v[1]) for b, v in bones.items()}
    B = {b: Vector(v[2]) for b, v in bones.items()}
    # head: skull and jaw
    c = Vector((0, -0.012 * k, 1.0 * k - hh * 0.40))
    s.ball(c, (hw * 0.62, hd * 0.60, hh * 0.41), "head")
    jaw_profile = ([(0, hw * 0.62), (0.40, hw * 0.61), (0.68, hw * 0.52), (0.90, hw * 0.24), (1, hw * 0.07)] if sharp
                   else [(0, hw * 0.60), (0.35, hw * 0.57), (0.7, hw * 0.43), (0.94, hw * 0.24), (1, hw * 0.12)])
    s.limb(c + Vector((0, -hd * 0.06, 0)), (0, -hd * 0.27 - 0.012 * k, k - hh * 1.02), jaw_profile, "head", flat=0.95)
    # a face in clay: brow ridge, nose and chin melt into the skull, so the head shows where it looks
    fy = c.y - hd * 0.56  # the front of the face
    s.ball((0, fy + hd * 0.08, c.z + hh * 0.06), (hw * 0.34, hd * 0.08, hh * 0.05), "head")  # brow
    s.limb((0, fy + hd * 0.03, c.z - hh * 0.02), (0, fy - hd * 0.09, c.z - hh * 0.17), [(0, hw * 0.06), (0.8, hw * 0.07), (1, hw * 0.045)], "head", flat=1.2)  # nose
    s.ball((0, c.y - hd * 0.24 - 0.012 * k, k - hh * 0.96), (hw * (0.16 if sharp else 0.19), hd * 0.09, hh * 0.06), "head")  # chin
    nk = bd["neck"]
    s.limb(A["neck"] - Vector((0, 0, 0.02 * k)), B["neck"] + Vector((0, 0, 0.012 * k)), [(0, 0.031 * k * nk), (0.4, 0.026 * k * nk), (1, 0.027 * k * min(nk, 1.2))], "neck")
    if nk > 1.3:  # trapezius: a slope from the neck to the shoulders
        for side in (1, -1):
            s.limb(A["neck"] + Vector((0, 0.004 * k, 0.004 * k)), Vector((side * abs(A["upper_arm.L"].x) * 0.82, 0.006 * k, A["upper_arm.L"].z + 0.012 * k)),
                   [(0, 0.030 * k * nk * 0.8), (0.6, 0.026 * k * nk * 0.75), (1, 0.016 * k * nk)], "chest", flat=0.7)
    # torso: rib cage, waist, hips
    sh, hip, wa = abs(A["upper_arm.L"].x), abs(A["thigh.L"].x), (0.056 if f else 0.066) * k * bd["waist"]
    cd = 0.62 * bd["chest_depth"] / max(1.0, bd["sh"] ** 0.6)  # broad shoulders without a barrel chest
    v = bd["sh"] > 1.1  # a V: narrow at the waist, widest across the lats and shoulders
    # men: the chest (with the lats) is twice as wide as the hips, 2:1 upper to lower body (mannequin_logic.UPPER_TO_LOWER)
    cw, pw = (1.0, 1.0) if f else (M.CHEST_WIDEN, M.PELVIS_NARROW)
    s.limb(A["chest"] + Vector((0, 0, 0.01 * k)), B["chest"] - Vector((0, 0, 0.012 * k)),
           [(0, wa * 0.92), (0.3, sh * (0.62 if v else 0.70) * cw), (0.62, sh * (0.86 if v else 0.78) * cw), (0.85, sh * (0.80 if v else 0.72) * cw), (1, sh * 0.42)], "chest", flat=cd * 0.95)
    if bd["sh"] > 1.1:  # pectorals and lats: the V reads from the front and from behind
        zc = A["chest"].z + (B["chest"].z - A["chest"].z) * 0.58
        for side in (1, -1):
            ch = B["chest"].z - A["chest"].z
            s.ball((side * sh * 0.36, -sh * cd * 0.42, zc + ch * 0.10), (sh * 0.30, sh * 0.07, ch * 0.13), "chest", power=0.6)
            s.ball((side * sh * 0.50, sh * cd * 0.22, zc), (sh * 0.24, sh * 0.10, ch * 0.30), "chest")
    s.limb(A["spine"], B["spine"], [(0, wa * (0.94 if f else 0.98)), (0.5, wa * (0.90 if f else 0.94)), (1, wa * (0.94 if f else 0.98))], "spine", 1, 0.70)
    # shoulder girdle: collarbones out to round deltoids, so the arms grow out of the body
    zs = A["upper_arm.L"].z
    for sx in (1, -1):
        s.limb((sx * 0.02 * k, -0.01 * k, zs + 0.004 * k), (sx * sh * 0.92, 0.0, zs + 0.004 * k), [(0, 0.030 * k * nk ** 0.5), (0.6, 0.030 * k * bd["limb"] ** 0.5), (1, 0.028 * k * bd["limb"])], "chest", flat=0.85)
    hp = 1.0 if bd["sh"] <= 1.1 else 0.88  # a V shape: narrow hips under broad shoulders
    s.limb(A["pelvis"] - Vector((0, 0, 0.035 * k)), B["pelvis"], [(0, hip * 0.6 * pw), (0.2, hip * 1.25 * hp * pw), (0.5, hip * (1.36 if f else 1.32) * hp * pw * bd.get("hip", 1.0) ** 0.5), (0.85, wa * 1.0), (1, wa * 0.92)], "pelvis", flat=0.72)
    for side in ("L", "R"):
        g = lambda b: b + "." + side  # noqa: E731,B023
        m = (0.9 if f else 1.0) * bd["limb"]
        s.ball(A[g("upper_arm")] + Vector(((1 if side == "L" else -1) * 0.006 * k, 0, -0.012 * k)), (0.031 * k * m, 0.033 * k * m, 0.036 * k * m), g("upper_arm"))  # deltoid
        s.limb(A[g("upper_arm")], B[g("upper_arm")], [(0, 0.024 * k * m), (0.3, 0.029 * k * m), (0.8, 0.022 * k * m), (1, 0.019 * k * m)], g("upper_arm"))
        s.ball(A[g("forearm")], (0.022 * k * m,) * 3, g("forearm"), 1)
        s.limb(A[g("forearm")], B[g("forearm")], [(0, 0.020 * k * m), (0.25, 0.024 * k * m), (1, 0.014 * k * m)], g("forearm"))
        s.ball(A[g("hand")], (0.0155 * k * m,) * 3, g("hand"), 1)
        h, t = A[g("hand")], B[g("hand")]
        inward = Vector((-1 if side == "L" else 1, 0, 0))
        if fists:  # a closed fist: knuckles rolled forward, thumb across the front
            s.ball(h.lerp(t, 0.42), (0.016 * k * m, 0.026 * k * m, 0.036 * k * m), g("hand"), power=0.7)
            s.limb(h.lerp(t, 0.30) + Vector((0, -0.020 * k, 0)), h.lerp(t, 0.55) + Vector((0, -0.022 * k, 0)) + inward * 0.012 * k,
                   [(0, 0.008 * k * m), (1, 0.006 * k * m)], g("hand"))
        else:
            s.ball(h.lerp(t, 0.30), (0.012 * k * m, 0.024 * k * m, 0.030 * k * m), g("hand"))
            # fingers together as one soft paddle (clay hands; the artist draws the fingers)
            s.limb(h.lerp(t, 0.42), h.lerp(t, 0.97) + inward * 0.006 * k, [(0, 0.0085 * k * m), (0.7, 0.0075 * k * m), (1, 0.0045 * k * m)], g("hand"), flat=2.5)
            s.limb(h.lerp(t, 0.18) + Vector((0, -0.016 * k, 0)), h.lerp(t, 0.58) + Vector((0, -0.036 * k, 0)) + inward * 0.004 * k,
                   [(0, 0.0075 * k * m), (0.9, 0.0058 * k * m), (1, 0.004 * k * m)], g("hand"))
        lg = (1 + (bd["limb"] - 1) * 0.55) * (1.0 if f else bd.get("legs", 1.0))  # legs thicken less than arms; 2:1 for men
        s.ball(A[g("thigh")], (0.043 * k * lg,) * 3, g("thigh"), 1)
        s.limb(A[g("thigh")], B[g("thigh")], [(0, 0.045 * k * lg), (0.25, 0.047 * k * lg), (0.8, 0.032 * k * lg), (1, 0.028 * k * lg)], g("thigh"))
        s.ball(A[g("shin")], (0.030 * k * lg,) * 3, g("shin"), 1)
        s.limb(A[g("shin")] + Vector((0, 0.004 * k, 0)), B[g("shin")], [(0, 0.027 * k * lg), (0.28, 0.033 * k * lg), (0.75, 0.020 * k * lg), (1, 0.017 * k * lg)], g("shin"))
        s.ball(A[g("foot")], (0.020 * k,) * 3, g("foot"), 1)
        sx = 1 if side == "L" else -1  # glutes: the back of the hips is round, not a tube end
        gx, gy = (0.75, 0.035) if f else (0.62, 0.022)  # men: flatter, closer together
        s.ball((sx * hip * gx, gy * k, A["pelvis"].z - 0.01 * k), (hip * (0.68 if f else 0.66) * bd.get("hip", 1.0), 0.045 * k * (1.0 if f else 0.72), 0.055 * k), "pelvis")
        x = A[g("foot")].x
        s.limb((x, 0.030 * k, 0.021 * k), (x, -0.112 * k, 0.012 * k), [(0, 0.008 * k), (0.06, 0.019 * k), (0.3, 0.021 * k), (0.68, 0.026 * k), (0.92, 0.019 * k), (1, 0.006 * k)], g("foot"), flat=0.62)
    # guide lines: face centre, eye line, chest centre
    t = 0.0026 * k
    ring = [i * math.tau / 40 for i in range(40)]
    gd.loop([(c.x, c.y + hd * 0.603 * math.cos(q), c.z + hh * 0.412 * math.sin(q)) for q in ring], t, "head", 2)
    e = -0.10
    r = math.sqrt(1 - (e / 0.41) ** 2)
    gd.loop([(c.x + hw * 0.628 * r * math.cos(q), c.y + hd * 0.608 * r * math.sin(q), c.z + hh * e) for q in ring], t, "head", 2)
    zc = A["chest"].z + (B["chest"].z - A["chest"].z) * 0.60
    # rest pose: arms and legs spread, so the clay of a hand does not melt into a thigh
    for side in ("L", "R"):
        s.spread({b + "." + side for b in ("upper_arm", "forearm", "hand")}, A["upper_arm." + side], limb_rest(side))
        s.spread({b + "." + side for b in ("thigh", "shin", "foot")}, A["thigh." + side], limb_rest(side, True))
    for b, (parent, head, tail) in list(bones.items()):
        if b[-2:] in (".L", ".R"):
            leg = b.split(".")[0] in ("thigh", "shin", "foot")
            pivot = A[("thigh." if leg else "upper_arm.") + b[-1]]
            rot = limb_rest(b[-1], leg)
            bones[b] = (parent, tuple(pivot + rot @ (Vector(head) - pivot)), tuple(pivot + rot @ (Vector(tail) - pivot)))

    coll = bpy.data.collections.new("Mannequin_" + name)
    bpy.context.scene.collection.children.link(coll)
    me = s.mesh("Mannequin_" + name, 0.0048 * k)
    tint = TINTS[index % len(TINTS)]
    me.materials.append(material("BT_Figure", tint))
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    body = bpy.data.objects.new("Mannequin_" + name, me)
    coll.objects.link(body)
    gme = bpy.data.meshes.new("Guides_" + name)
    gme.from_pydata(gd.v, [], gd.f)
    gme.materials.append(material("BT_Guide", (0.05, 0.16, 0.85), True))
    guides = bpy.data.objects.new("Guides_" + name, gme)
    coll.objects.link(guides)
    arm = bpy.data.armatures.new("Rig_" + name)
    rig = bpy.data.objects.new("Rig_" + name, arm)
    coll.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    for b, (parent, head, tail) in bones.items():
        eb = arm.edit_bones.new(b)
        eb.head, eb.tail = head, tail
        if parent:
            eb.parent = arm.edit_bones[parent]
    bpy.ops.object.mode_set(mode="OBJECT")
    verts = np.empty(len(me.vertices) * 3, dtype=np.float32)
    me.vertices.foreach_get("co", verts)
    for b, w in s.weights(verts.reshape(-1, 3), k).items():
        vg = body.vertex_groups.new(name=b)
        for value in np.unique(np.round(w[w > 0], 2)):  # one call per weight level, not per vertex
            vg.add(np.nonzero(np.round(w, 2) == value)[0].tolist(), float(value), "REPLACE")
    for b, ids in gd.group.items():
        guides.vertex_groups.new(name=b).add(ids, 1.0, "REPLACE")
    for o in (body, guides):
        o.modifiers.new("Rig", "ARMATURE").object = rig
        o.parent = rig
    return rig, [body, guides]


def pose(rig, name, mirror=False):
    """Put the figure in one of mannequin_logic.POSES; mirror swaps left and right."""
    turns = M.POSES.get(name) or M.POSES["relaxed"]
    for pb in rig.pose.bones:
        key, sx = pb.name, 1
        if mirror:
            key = key[:-1] + ("R" if key.endswith("L") else "L") if key[-2:] in (".L", ".R") else key
            sx = -1
        x, y, z, *tw = turns.get(key, (0, 0, 0))
        turn = (Matrix.Rotation(math.radians(z * sx), 3, "Z") @ Matrix.Rotation(math.radians(y * sx), 3, "Y") @ Matrix.Rotation(math.radians(x), 3, "X")
                @ Matrix.Rotation(math.radians((tw[0] if tw else 0) * sx), 3, "Z"))  # twist about the bone first
        part = pb.name.split(".")[0]
        if pb.name[-2:] in (".L", ".R") and part in ("upper_arm", "forearm", "hand", "thigh", "shin", "foot"):
            c = limb_rest(pb.name[-1], part in ("thigh", "shin", "foot")).inverted()  # undo the spread rest pose
            turn = turn @ c if part in ("upper_arm", "thigh") else c.inverted() @ turn @ c
        rest = pb.bone.matrix_local.to_3x3()
        pb.matrix_basis = (rest.inverted() @ turn @ rest).to_4x4()
    bpy.context.view_layer.update()
