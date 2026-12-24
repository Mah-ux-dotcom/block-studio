"""A plain posing mannequin, like an artist's jointed figure (runs inside Blender).

It is only a drawing guide. The camera never sees it in a finished panel: it is drawn as light lines
on its own layer, and it casts the figure's shadow into the place so the drawn character stands in it.
"""
from __future__ import annotations

import math

import bpy  # type: ignore
from mathutils import Vector  # type: ignore

import pose_logic as PO

SEG = 44


def _loft(name, a, b, side, rings, cap=True):
    """A rounded form from a to b. rings: (t along the axis, half width toward `side`, half depth, shift
    toward the depth axis), in metres."""
    a, b = Vector(a), Vector(b)
    axis = (b - a).normalized()
    side = (Vector(side) - axis * Vector(side).dot(axis))
    side = side.normalized() if side.length > 1e-5 else axis.orthogonal().normalized()
    depth = axis.cross(side).normalized()
    verts, faces = [], []
    for t, w, d, s in rings:
        c = a + (b - a) * t + depth * s
        for k in range(SEG):
            q = 2 * math.pi * k / SEG
            verts.append(c + side * (w * math.cos(q)) + depth * (d * math.sin(q)))
    for r in range(len(rings) - 1):
        for k in range(SEG):
            n = (k + 1) % SEG
            faces.append((r * SEG + k, r * SEG + n, (r + 1) * SEG + n, (r + 1) * SEG + k))
    if cap:
        faces.append(tuple(reversed(range(SEG))))
        faces.append(tuple(range((len(rings) - 1) * SEG, len(rings) * SEG)))
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.shade_smooth()
    return bpy.data.objects.new(name, me)


def _round(profile, n=24):
    """Smooth, closed-ended rings through (t, width, depth, shift) control points."""
    out = []
    for i in range(n + 1):
        t = 0.5 - 0.5 * math.cos(math.pi * i / n)
        k = max(j for j in range(len(profile)) if profile[j][0] <= t + 1e-9)
        k = min(k, len(profile) - 2)
        p, q = profile[k], profile[k + 1]
        u = (t - p[0]) / (q[0] - p[0])
        u = u * u * (3 - 2 * u)
        w, d, s = (p[j] + (q[j] - p[j]) * u for j in (1, 2, 3))
        end = math.sqrt(max(0.0, 1 - (1 - min(t, 1 - t) / 0.09) ** 2)) if min(t, 1 - t) < 0.09 else 1.0
        out.append((t, max(w * end, 1e-4), max(d * end, 1e-4), s))
    return out


def build(name, height, pose, at, facing, build_type="male"):
    """Returns (collection, objects, face guide lines, skull). Lines are world-space polylines on the head: the centre
    line and the eye line, each point with its outward normal. skull: the head's centre, axes and half sizes."""
    H = height
    J = {j: Vector(PO.to_world(p, *at, facing)) for j, p in PO.skeleton(H, pose).items()}
    right = Vector(PO.to_world((1, 0, 0), 0, 0, 0, facing))
    fwd = Vector(PO.to_world((0, 1, 0), 0, 0, 0, facing))
    woman = build_type == "female"
    sh, hp = (0.92, 1.1) if woman else (1.06, 0.96)
    limb = 0.9 if woman else 1.04
    objs = []

    def add(part, a, b, side, profile, scale=1.0):
        rings = [(t, w * H * scale, d * H * scale, s * H) for t, w, d, s in _round(profile)]
        objs.append(_loft(f"{name}_{part}", a, b, side, rings))

    up = (J["neck"] - J["waist"]).normalized()
    # torso: ribcage and pelvis as two masses, with the waist between them
    add("ribcage", J["waist"] + up * 0.015 * H, J["neck"] - up * 0.005 * H, right,
        [(0, 0.066, 0.05, 0), (0.35, 0.083 * sh, 0.062, 0), (0.7, 0.094 * sh, 0.066, 0), (0.9, 0.082 * sh, 0.05, 0), (1, 0.03, 0.035, 0)])
    hips = (J["r_hip"] + J["l_hip"]) / 2
    add("waist", hips + up * 0.03 * H, J["waist"] + up * 0.06 * H, right, [(0, 0.066 * hp, 0.05, 0), (0.5, 0.058, 0.046, 0), (1, 0.064, 0.048, 0)])
    add("pelvis", hips - up * 0.05 * H, hips + up * 0.075 * H, right, [(0, 0.06, 0.05, 0), (0.4, 0.09 * hp, 0.062, 0), (1, 0.068 * hp, 0.052, 0)])
    add("neck", J["neck"] - up * 0.03 * H, J["head"] - up * 0.03 * H, right, [(0, 0.034, 0.034, 0), (1, 0.029, 0.031, 0)], limb)
    for s, sg in (("r", 1), ("l", -1)):
        out = right * sg
        S, E, W = J[f"{s}_shoulder"], J[f"{s}_elbow"], J[f"{s}_wrist"]
        S = S + out * (0.004 * H * (1 if not woman else -2))
        add(f"{s}_upper_arm", S + (S - E).normalized() * 0.025 * H, E, fwd, [(0, 0.03, 0.03, 0), (0.25, 0.033, 0.031, 0), (0.6, 0.027, 0.026, 0), (1, 0.021, 0.021, 0)], limb)
        add(f"{s}_forearm", E - (W - E).normalized() * 0.012 * H, W, out, [(0, 0.021, 0.021, 0), (0.3, 0.026, 0.024, 0), (1, 0.014, 0.012, 0)], limb)
        # hand: a mitten and a thumb, carrying on from the forearm
        d = (W - E).normalized()
        palm = d.cross(right).normalized() if abs(d.dot(right)) < 0.9 else fwd
        add(f"{s}_hand", W - d * 0.004 * H, W + d * 0.1 * H, palm.cross(d), [(0, 0.014, 0.011, 0), (0.4, 0.024, 0.012, 0), (1, 0.016, 0.007, 0)], limb)
        inner = palm.cross(d).normalized()
        inner = inner if inner.dot(-out + fwd) > 0 else -inner
        add(f"{s}_thumb", W + d * 0.018 * H + inner * 0.012 * H, W + d * 0.06 * H + inner * 0.036 * H, palm, [(0, 0.009, 0.009, 0), (1, 0.006, 0.006, 0)], limb)
        P0, K, A = J[f"{s}_hip"], J[f"{s}_knee"], J[f"{s}_ankle"]
        add(f"{s}_thigh", P0 + (P0 - K).normalized() * 0.03 * H, K, out, [(0, 0.046 * hp, 0.05, 0), (0.25, 0.05 * hp, 0.052, 0), (1, 0.029, 0.03, 0)], limb)
        add(f"{s}_shin", K - (A - K).normalized() * 0.015 * H, A, out, [(0, 0.028, 0.029, 0), (0.32, 0.033, 0.035, 0), (1, 0.017, 0.019, 0)], limb)
        tip = (A - K).normalized()
        toe = (fwd - tip * fwd.dot(tip)).normalized()
        toe = (toe + fwd).normalized() if A.z - at[2] < 0.06 * H else toe
        heel = A + tip * 0.022 * H - toe * 0.035 * H
        add(f"{s}_foot", heel, heel + toe * 0.145 * H, out, [(0, 0.021, 0.022, 0), (0.3, 0.024, 0.024, 0), (0.75, 0.031, 0.013, 0), (1, 0.022, 0.009, 0)])
    # head: an egg that narrows to the chin, with the face's centre line and eye line
    tilt = (J["head"] - J["neck"]).normalized().lerp(Vector((0, 0, 1)), 0.6).normalized()
    c = J["head"] + fwd * 0.006 * H
    half = Vector((0.047, 0.056, 0.07)) * H

    def skin(theta, phi):  # theta: around from the face, phi: up
        x, y, z = math.sin(theta) * math.cos(phi), math.cos(theta) * math.cos(phi), math.sin(phi)
        low = max(0.0, -z)
        w = 1 - 0.38 * low ** 1.4
        return c + right * (x * half.x * w) + fwd * (y * half.y * (1 - 0.18 * low) + 0.012 * H * low) + tilt * (z * half.z)

    rows = 20
    verts = [skin(2 * math.pi * k / SEG, -math.pi / 2 + math.pi * r / rows) for r in range(rows + 1) for k in range(SEG)]
    faces = [(r * SEG + k, r * SEG + (k + 1) % SEG, (r + 1) * SEG + (k + 1) % SEG, (r + 1) * SEG + k) for r in range(rows) for k in range(SEG)]
    me = bpy.data.meshes.new(f"{name}_head")
    me.from_pydata(verts, [], faces)
    me.validate()
    me.shade_smooth()
    objs.append(bpy.data.objects.new(f"{name}_head", me))
    lines = []
    for pts in ([(0.0, p) for p in _span(-1.35, 1.35)], [(t, -0.05) for t in _span(-1.5, 1.5)]):
        lines.append([(skin(t, p), (skin(t, p) - c).normalized()) for t, p in pts])

    mat = bpy.data.materials.get("BT_Mannequin") or bpy.data.materials.new("BT_Mannequin")
    col = bpy.data.collections.new(f"BT_Mannequin_{name}")
    bpy.context.scene.collection.children.link(col)
    for o in objs:
        o.data.materials.append(mat)
        col.objects.link(o)
        # never in the picture; scene_builder.floor_shadow draws one clean shadow per figure
        o.visible_camera = o.visible_glossy = o.visible_transmission = o.visible_shadow = o.visible_diffuse = False
    return col, objs, lines, {"c": c, "right": right, "fwd": fwd, "up": tilt, "half": tuple(half), "obj": objs[-1]}


def _span(a, b, n=24):
    return [a + (b - a) * i / n for i in range(n + 1)]


def remove(col):
    for o in list(col.objects):
        me = o.data
        bpy.data.objects.remove(o)
        bpy.data.meshes.remove(me)
    bpy.data.collections.remove(col)
