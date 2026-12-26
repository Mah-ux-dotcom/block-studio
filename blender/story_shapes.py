"""Curved shapes on top of story_kit.Parts: turned (lathe) bodies, bent tubes and cut-out plates (runs inside Blender)."""
from __future__ import annotations

import math

from mathutils import Vector  # type: ignore

from story_kit import Parts


def outline(a, r, square=1.0):
    """Point at angle a of a circle (square 1) or a rounded square (0.45, like the heads)."""
    c, s = math.cos(a), math.sin(a)
    return math.copysign(abs(c) ** square, c) * r, math.copysign(abs(s) ** square, s) * r


def turned(p: Parts, profile, mat, at=(0, 0, 0), rot=(0, 0, 0), seg=40, square=1.0, size=(1, 1, 1), shear=0.0):
    """Spin a profile [(radius, z), ...] around Z. None in the profile makes a sharp edge. shear lifts the front (-Y)."""
    bm, runs, run = p.bm, [], []
    for q in profile:
        if q is None:
            runs.append(run)
            run = [run[-1]]
        else:
            run.append(q)
    runs.append(run)
    made = []
    for run in runs:
        rings = []
        for r, z in run:
            if r < 1e-5:
                ring = [bm.verts.new((0, 0, z))]
            else:
                ring = []
                for k in range(seg):
                    x, y = outline((k + 0.5) * math.tau / seg, r, square)
                    ring.append(bm.verts.new((x, y, z - shear * y)))
            rings.append(ring)
            made += ring
        for a, b in zip(rings, rings[1:]):
            for k in range(seg):
                q = (k + 1) % seg
                if len(a) == 1 and len(b) == 1:
                    continue
                face = (a[0], b[q], b[k]) if len(a) == 1 else (a[k], a[q], b[0]) if len(b) == 1 else (a[k], a[q], b[q], b[k])
                bm.faces.new(face)
    p._paint(made, mat, p._m(at, rot, size), True)
    return p


def tube(p: Parts, points, r, mat, sides=10, closed=False, at=(0, 0, 0), rot=(0, 0, 0)):
    """A round bar along points; r is one radius or one per point."""
    pts = [Vector(q) for q in points]
    n = len(pts)
    radii = list(r) if isinstance(r, (list, tuple)) else [r] * n
    if 3 <= n <= 9:  # a few points make a soft curve through all of them
        fine, wide, legs = [], [], n if closed else n - 1
        for i in range(legs):
            a, b, c, d = (pts[(i + k) % n] if closed else pts[max(0, min(n - 1, i + k))] for k in (-1, 0, 1, 2))
            for k in range(4):
                t = k / 4
                fine.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
                wide.append(radii[i] + (radii[(i + 1) % n] - radii[i]) * t)
        if not closed:
            fine.append(pts[-1]), wide.append(radii[-1])
        pts, radii, n = fine, wide, len(fine)
    bm, rings = p.bm, []
    normal = None
    for i, q in enumerate(pts):
        a, b = (pts[(i - 1) % n], pts[(i + 1) % n]) if closed else (pts[max(0, i - 1)], pts[min(n - 1, i + 1)])
        ahead = (b - a).normalized()
        if normal is None:
            normal = ahead.cross(Vector((0.31, 0.2, 0.93))).normalized()
        normal = (normal - ahead * normal.dot(ahead)).normalized()
        other = ahead.cross(normal)
        rings.append([bm.verts.new(q + (normal * math.cos(k * math.tau / sides) + other * math.sin(k * math.tau / sides)) * radii[i]) for k in range(sides)])
    for i in range(n if closed else n - 1):
        a, b = rings[i], rings[(i + 1) % n]
        off = 0
        if closed and i == n - 1:  # the frame may arrive turned: join each point to its nearest one
            off = min(range(sides), key=lambda o: (a[0].co - b[o].co).length)
        for k in range(sides):
            q = (k + 1) % sides
            bm.faces.new((a[k], a[q], b[(q + off) % sides], b[(k + off) % sides]))
    if not closed:
        bm.faces.new(rings[0][::-1]), bm.faces.new(rings[-1])
    p._paint([v for ring in rings for v in ring], mat, p._m(at, rot), True)
    return p


def ring(p, at, radius, r, mat, rot=(0, 0, 0), size=(1, 1), seg=28, square=1.0):
    """A torus lying in its local XY plane."""
    pts = [(*(c * s for c, s in zip(outline(k * math.tau / seg, radius, square), size)), 0) for k in range(seg)]
    return tube(p, pts, r, mat, 8, True, at, rot)


def arc(centre, radius, a0, a1, n=12, plane="xz"):
    """Points of an arc in degrees; plane xz faces the viewer."""
    out = []
    for i in range(n + 1):
        a = math.radians(a0 + (a1 - a0) * i / n)
        u, v = math.cos(a) * radius, math.sin(a) * radius
        out.append((centre[0] + u, centre[1], centre[2] + v) if plane == "xz" else (centre[0] + u, centre[1] + v, centre[2]) if plane == "xy" else (centre[0], centre[1] + u, centre[2] + v))
    return out


def plate(p: Parts, shape, thick, mat, at=(0, 0, 0), rot=(0, 0, 0), edge=1.0):
    """Cut-out sheet: shape [(x, z), ...] seen from the front (-Y). edge < 1 thins it toward the outline, like a blade."""
    bm = p.bm
    cx, cz = sum(q[0] for q in shape) / len(shape), sum(q[1] for q in shape) / len(shape)
    h = thick / 2
    if edge >= 1:
        front, back = ([bm.verts.new((x, y, z)) for x, z in shape] for y in (-h, h))
        bm.faces.new(front), bm.faces.new(back[::-1])
        for i in range(len(shape)):
            j = (i + 1) % len(shape)
            bm.faces.new((front[i], back[i], back[j], front[j]))
        made = front + back
    else:
        rim = [bm.verts.new((x, 0, z)) for x, z in shape]
        front, back = ([bm.verts.new((cx + (x - cx) * edge, y, cz + (z - cz) * edge)) for x, z in shape] for y in (-h, h))
        bm.faces.new(front), bm.faces.new(back[::-1])
        for i in range(len(shape)):
            j = (i + 1) % len(shape)
            bm.faces.new((front[i], rim[i], rim[j], front[j])), bm.faces.new((rim[i], back[i], back[j], rim[j]))
        made = rim + front + back
    return p._paint(made, mat, p._m(at, rot))


def absorb(p: Parts, obj, remove=True):
    """Melt an existing object (in its own coordinates) into the parts."""
    import bpy  # type: ignore

    old = set(p.bm.faces)
    p.bm.from_mesh(obj.data)
    slots = []
    for m in obj.data.materials:
        if m not in p.mats:
            p.mats.append(m)
        slots.append(p.mats.index(m))
    for f in p.bm.faces:
        if f not in old and slots:
            f.material_index = slots[min(f.material_index, len(slots) - 1)]
    if remove:
        me = obj.data
        bpy.data.objects.remove(obj)
        if not me.users:
            bpy.data.meshes.remove(me)
    return p


__all__ = ["outline", "turned", "tube", "ring", "arc", "plate", "absorb"]
