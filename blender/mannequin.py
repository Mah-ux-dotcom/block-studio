"""Plain, poseable mannequins that stand in for characters the artist draws later (runs inside Blender).

A figure is one mesh on an armature, so it can also be re-posed by hand in scene.blend. Blue lines on
the head (centre and eye line) and chest show which way it faces.
"""
from __future__ import annotations

import math

import bpy  # type: ignore
from mathutils import Matrix, Vector  # type: ignore

import mannequin_logic as M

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


def build(name, height=1.7, gender="unspecified", age=25, index=0):
    """(armature, [mesh]) in a collection of their own, standing at the origin and facing -Y."""
    bones, (hw, hd, hh) = M.joints(height, gender, age)
    k = height
    s = Shape()
    f = gender == "female"
    A = {b: Vector(v[1]) for b, v in bones.items()}
    B = {b: Vector(v[2]) for b, v in bones.items()}
    # head: skull and jaw
    c = Vector((0, -0.012 * k, 1.0 * k - hh * 0.40))
    s.ball(c, (hw * 0.62, hd * 0.60, hh * 0.41), "head")
    s.limb(c + Vector((0, -hd * 0.06, 0)), (0, -hd * 0.24 - 0.012 * k, k - hh), [(0, hw * 0.60), (0.35, hw * 0.57), (0.7, hw * 0.43), (0.94, hw * 0.24), (1, hw * 0.12)], "head", flat=0.95)
    s.limb(A["neck"] - Vector((0, 0, 0.02 * k)), B["neck"] + Vector((0, 0, 0.012 * k)), [(0, 0.031 * k), (0.4, 0.026 * k), (1, 0.027 * k)], "neck")
    # torso: rib cage, waist, hips
    sh, hip, wa = abs(A["upper_arm.L"].x), abs(A["thigh.L"].x), (0.056 if f else 0.066) * k
    s.limb(A["chest"] - Vector((0, 0, 0.012 * k)), B["chest"], [(0, wa * 1.08), (0.25, sh * 0.80), (0.62, sh * 0.90), (0.85, sh * 0.80), (0.95, sh * 0.52), (1, sh * 0.25)], "chest", flat=0.62)
    if f:
        for x in (-1, 1):
            s.ball((x * sh * 0.40, -sh * 0.42, A["chest"].z + (B["chest"].z - A["chest"].z) * 0.42), (sh * 0.33, sh * 0.30, sh * 0.32), "chest")
    s.limb(A["spine"] - Vector((0, 0, 0.022 * k)), B["spine"] + Vector((0, 0, 0.022 * k)), [(0, wa * 1.02), (0.5, wa * 0.94), (1, wa * 1.02)], "spine", 1, 0.70)
    s.limb(A["pelvis"] - Vector((0, 0, 0.035 * k)), B["pelvis"], [(0, hip * 0.7), (0.2, hip * 1.45), (0.5, hip * (1.75 if f else 1.6)), (0.85, wa * 1.15), (1, wa)], "pelvis", flat=0.72)
    for side in ("L", "R"):
        g = lambda b: b + "." + side  # noqa: E731,B023
        m = 0.9 if f else 1.0
        s.ball(A[g("upper_arm")], (0.030 * k * m,) * 3, g("upper_arm"), 1)
        s.limb(A[g("upper_arm")], B[g("upper_arm")], [(0, 0.024 * k * m), (0.3, 0.029 * k * m), (0.8, 0.022 * k * m), (1, 0.019 * k * m)], g("upper_arm"))
        s.ball(A[g("forearm")], (0.022 * k * m,) * 3, g("forearm"), 1)
        s.limb(A[g("forearm")], B[g("forearm")], [(0, 0.020 * k * m), (0.25, 0.024 * k * m), (1, 0.014 * k * m)], g("forearm"))
        s.ball(A[g("hand")], (0.0155 * k * m,) * 3, g("hand"), 1)
        h, t = A[g("hand")], B[g("hand")]
        inward = Vector((-1 if side == "L" else 1, 0, 0))
        s.ball(h.lerp(t, 0.30), (0.012 * k, 0.023 * k, 0.030 * k), g("hand"))
        for q in range(4):  # fingers, then the thumb in front
            y = (-0.0165 + q * 0.011) * k
            s.limb(h.lerp(t, 0.45) + Vector((0, y, 0)), h.lerp(t, (0.94, 1.0, 0.98, 0.88)[q]) + Vector((0, y * 1.05, 0)) + inward * 0.006 * k,
                   [(0, 0.0058 * k), (0.9, 0.0048 * k), (1, 0.002 * k)], g("hand"))
        s.limb(h.lerp(t, 0.18) + Vector((0, -0.016 * k, 0)), h.lerp(t, 0.58) + Vector((0, -0.036 * k, 0)) + inward * 0.004 * k,
               [(0, 0.008 * k), (0.9, 0.0055 * k), (1, 0.002 * k)], g("hand"))
        s.ball(A[g("thigh")], (0.043 * k,) * 3, g("thigh"), 1)
        s.limb(A[g("thigh")], B[g("thigh")], [(0, 0.045 * k), (0.25, 0.047 * k), (0.8, 0.032 * k), (1, 0.028 * k)], g("thigh"))
        s.ball(A[g("shin")], (0.030 * k,) * 3, g("shin"), 1)
        s.limb(A[g("shin")] + Vector((0, 0.004 * k, 0)), B[g("shin")], [(0, 0.027 * k), (0.28, 0.033 * k), (0.75, 0.020 * k), (1, 0.017 * k)], g("shin"))
        s.ball(A[g("foot")], (0.020 * k,) * 3, g("foot"), 1)
        x = A[g("foot")].x
        s.limb((x, 0.030 * k, 0.021 * k), (x, -0.112 * k, 0.012 * k), [(0, 0.008 * k), (0.06, 0.019 * k), (0.3, 0.021 * k), (0.68, 0.026 * k), (0.92, 0.019 * k), (1, 0.006 * k)], g("foot"), flat=0.62)
    # guide lines: face centre, eye line, chest centre
    t = 0.0026 * k
    ring = [i * math.tau / 40 for i in range(40)]
    s.loop([(c.x, c.y + hd * 0.607 * math.cos(q), c.z + hh * 0.417 * math.sin(q)) for q in ring], t, "head", 2)
    e = -0.10
    r = math.sqrt(1 - (e / 0.41) ** 2)
    s.loop([(c.x + hw * 0.632 * r * math.cos(q), c.y + hd * 0.612 * r * math.sin(q), c.z + hh * e) for q in ring], t, "head", 2)
    zc = A["chest"].z + (B["chest"].z - A["chest"].z) * 0.60
    s.loop([(sh * 0.905 * math.cos(q), sh * 0.905 * 0.62 * math.sin(q), zc) for q in ring], t, "chest", 2)

    coll = bpy.data.collections.new("Mannequin_" + name)
    bpy.context.scene.collection.children.link(coll)
    me = bpy.data.meshes.new("Mannequin_" + name)
    me.from_pydata(s.v, [], s.f)
    tint = TINTS[index % len(TINTS)]
    for mat in (material("BT_Figure", tint), material("BT_Joint", tuple(q * 0.62 for q in tint)), material("BT_Guide", (0.05, 0.16, 0.85), True)):
        me.materials.append(mat)
    me.polygons.foreach_set("material_index", s.mat)
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    import bmesh  # type: ignore
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    body = bpy.data.objects.new("Mannequin_" + name, me)
    coll.objects.link(body)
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
    for b, ids in s.group.items():
        body.vertex_groups.new(name=b).add(ids, 1.0, "REPLACE")
    body.modifiers.new("Rig", "ARMATURE").object = rig
    body.parent = rig
    return rig, [body]


def pose(rig, name, mirror=False):
    """Put the figure in one of mannequin_logic.POSES; mirror swaps left and right."""
    turns = M.POSES.get(name) or M.POSES["relaxed"]
    for pb in rig.pose.bones:
        key, sx = pb.name, 1
        if mirror:
            key = key[:-1] + ("R" if key.endswith("L") else "L") if key[-2:] in (".L", ".R") else key
            sx = -1
        x, y, z = turns.get(key, (0, 0, 0))
        turn = Matrix.Rotation(math.radians(z * sx), 3, "Z") @ Matrix.Rotation(math.radians(y * sx), 3, "Y") @ Matrix.Rotation(math.radians(x), 3, "X")
        rest = pb.bone.matrix_local.to_3x3()
        pb.matrix_basis = (rest.inverted() @ turn @ rest).to_4x4()
    bpy.context.view_layer.update()
