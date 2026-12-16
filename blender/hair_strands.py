"""Procedural strand hair for MPFB characters (runs inside Blender).

Grows Blender hair curves from the basemesh's scalp, follows the head (pushed out of an
ellipsoid fitted to the head vertices), bends with gravity and flows toward the back.
The curves are parented to the rig's head bone so they follow poses. Rendered with the
Principled Hair BSDF in Cycles. Game exports (.glb/.fbx/.obj) do not carry hair curves;
the mesh hair cap is kept for those.
"""
from __future__ import annotations

import math
import random

import bpy  # type: ignore
from mathutils import Vector  # type: ignore
from mathutils.bvhtree import BVHTree  # type: ignore

import build_logic as BL


def _head_ellipsoid(basemesh, rig):
    """Centre and radii of the head, from vertices weighted mostly to the head bone."""
    vg = basemesh.vertex_groups.get("head")
    pts = []
    if vg is not None:
        gi = vg.index
        mw = basemesh.matrix_world
        for v in basemesh.data.vertices:
            for g in v.groups:
                if g.group == gi and g.weight > 0.6:
                    pts.append(mw @ v.co)
                    break
    if len(pts) < 50:
        raise RuntimeError("Could not find head vertices for hair placement.")
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    top = hi.z
    radii = Vector(((hi.x - lo.x) / 2 * 0.98, (hi.y - lo.y) / 2 * 0.98, (top - lo.z) * 0.42))
    centre = Vector(((hi.x + lo.x) / 2, (hi.y + lo.y) / 2, top - radii.z))
    return centre, radii


def _push_out(p, centre, radii, margin):
    d = p - centre
    q = Vector((d.x / (radii.x + margin), d.y / (radii.y + margin), d.z / (radii.z + margin)))
    n = q.length
    if n < 1.0 and n > 1e-6:
        return centre + d * (1.0 / n)
    return p


def _ellipsoid_normal(p, centre, radii):
    d = p - centre
    return Vector((d.x / radii.x ** 2, d.y / radii.y ** 2, d.z / radii.z ** 2)).normalized()


def _on_layer(p, centre, radii, offset):
    """Move p along the ray from the centre so it sits `offset` metres outside the ellipsoid."""
    d = p - centre
    n = math.sqrt((d.x / radii.x) ** 2 + (d.y / radii.y) ** 2 + (d.z / radii.z) ** 2)
    if n < 1e-6:
        return p
    surface = centre + d / n
    return surface + (surface - centre).normalized() * offset


def _scalp_samples(cap, count, rng):
    """Area-weighted random points and normals on the cap mesh (world space, rest pose)."""
    me = cap.data
    me.calc_loop_triangles()
    mw = cap.matrix_world
    nm = mw.to_3x3().inverted().transposed()
    tris = []
    total = 0.0
    for t in me.loop_triangles:
        a, b, c = (mw @ me.vertices[i].co for i in t.vertices)
        area = ((b - a).cross(c - a)).length / 2
        if area <= 0:
            continue
        total += area
        tris.append((total, a, b, c, (nm @ t.normal).normalized()))
    if not tris:
        return []
    cumulative = [t[0] for t in tris]
    out = []
    import bisect
    for _ in range(count):
        k = bisect.bisect_left(cumulative, rng.random() * total)
        _, a, b, c, n = tris[min(k, len(tris) - 1)]
        u, v = rng.random(), rng.random()
        if u + v > 1:
            u, v = 1 - u, 1 - v
        out.append((a + (b - a) * u + (c - a) * v, n))
    return out


def hair_material(name, srgb, melanin=None):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    for node in list(nt.nodes):
        if node.type != "OUTPUT_MATERIAL":
            nt.nodes.remove(node)
    out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
    hair = nt.nodes.new("ShaderNodeBsdfHairPrincipled")
    if melanin is not None:
        hair.parametrization = "MELANIN"
        hair.inputs["Melanin"].default_value = melanin[0]
        hair.inputs["Melanin Redness"].default_value = melanin[1]
    else:
        hair.parametrization = "COLOR"
        r, g, b = BL.hair_bsdf_color(srgb)
        hair.inputs["Color"].default_value = (r, g, b, 1)
    hair.inputs["Roughness"].default_value = 0.32
    hair.inputs["Radial Roughness"].default_value = 0.4
    hair.inputs["Random Roughness"].default_value = 0.2
    if "Random Color" in hair.inputs:
        hair.inputs["Random Color"].default_value = 0.15
    nt.links.new(hair.outputs[0], out.inputs["Surface"])
    return mat


def grow(cap, basemesh, rig, hair: dict, srgb, quality="standard", seed=11):
    """Create the strand-hair object. Returns (object, details)."""
    params = BL.strand_params(hair, quality)
    rng = random.Random(seed)
    centre, radii = _head_ellipsoid(basemesh, rig)
    roots = _scalp_samples(cap, params["count"], rng)
    if not roots:
        raise RuntimeError("Hair cap has no faces to grow strands from.")
    npts = params["points"]
    lo_len, hi_len = params["length"]
    back = Vector((0, 1, 0))  # MPFB characters face -Y
    down = Vector((0, 0, -1))
    # clumps: strands near each other share a small offset, which reads as locks of hair
    clumps = [(p, Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1))) * 0.006)
              for p, _ in rng.sample(roots, min(300, len(roots)))]
    depsgraph = bpy.context.evaluated_depsgraph_get()
    bvh = BVHTree.FromObject(basemesh, depsgraph)
    mw = basemesh.matrix_world
    mwi = mw.inverted()
    nmat = mw.to_3x3().inverted().transposed()

    def surface(point):
        """Nearest point and outward normal on the body surface (world space)."""
        loc, nrm, _, _ = bvh.find_nearest(mwi @ point)
        if loc is None:
            return None, None
        return mw @ loc, (nmat @ nrm).normalized()

    front = [r for r, _ in roots if r.y < centre.y - radii.y * 0.5]
    hairline_z = min(r.z for r in front) if front else centre.z
    face_plane = centre.y - radii.y * 0.2
    positions = []
    radius_vals = []
    layer_lo, layer_hi = params["layer"]
    hug_floor = centre.z - radii.z * 0.35  # below this, long hair falls freely
    for root, normal in roots:
        length = rng.uniform(lo_len, hi_len)
        seg = length / (npts - 1)
        side = 1.0 if root.x >= centre.x else -1.0
        # flow: back over the crown, down-and-back at the sides, sideways at the fringe
        flow = (back * 0.8 + Vector((side * 0.3, 0, 0)) + down * 0.3).normalized()
        if root.y < centre.y - radii.y * 0.55:  # fringe: part to the sides, toward the ears
            flow = (back * 0.6 + Vector((side * 1.0, 0, 0))).normalized()
        tangent = (flow - normal * flow.dot(normal)).normalized()
        d = (normal * params["lift"] + tangent * params["flow"]).normalized()
        nearest = min(clumps, key=lambda c: (c[0] - root).length_squared)[1]
        layer = rng.uniform(layer_lo, layer_hi)
        p = root
        phase = rng.uniform(0, 6.283)
        for k in range(npts):
            t = k / (npts - 1)
            q = p + nearest * t
            if params["curl"]:
                ang = phase + t * params["curl_turns"] * 6.283
                q = q + (tangent.cross(normal) * math.cos(ang) + normal * math.sin(ang)) * params["curl"] * t
            positions.extend(q)
            radius_vals.append(0.0004 * (1 - 0.7 * t))
            # step: bend toward gravity; above the hug line stay on a layer just off the head
            d = (d + down * params["gravity"] * seg * 6).normalized()
            p = p + d * seg
            loc, nrm = surface(p)
            if loc is None:
                continue
            out_dist = (p - loc).dot(nrm)
            if p.z > hug_floor:
                p = loc + nrm * (layer * min(1.0, 0.3 + t * 2))
                d = (d - nrm * d.dot(nrm)).normalized()  # keep the direction along the head
                if p.y < face_plane and p.z < hairline_z + 0.02:
                    # at the forehead: go round to the temples instead of down over the face
                    d = Vector((side, 0.7, 0.0)).normalized()
            else:
                if out_dist < layer:
                    p = loc + nrm * layer
                # nothing hangs in front of the face: keep falling hair behind the ear plane
                if p.y < face_plane and abs(p.x - centre.x) < radii.x * 1.15:
                    p = Vector((p.x, face_plane, p.z))
    curves = bpy.data.hair_curves.new("BT_HairStrands")
    curves.add_curves([npts] * len(roots))
    curves.position_data.foreach_set("vector", positions)
    rad = curves.attributes.get("radius") or curves.attributes.new("radius", "FLOAT", "POINT")
    rad.data.foreach_set("value", radius_vals)
    curves.materials.append(hair_material("BT_HairStrands", srgb, BL.hair_melanin(hair.get("color"))))
    obj = bpy.data.objects.new("BT_HairStrands", curves)
    for coll in basemesh.users_collection:
        coll.objects.link(obj)
    head = rig.data.bones.get("head") if rig else None
    if head is not None:
        bpy.context.view_layer.update()
        world = obj.matrix_world.copy()
        obj.parent = rig
        obj.parent_type = "BONE"
        obj.parent_bone = "head"
        bpy.context.view_layer.update()
        obj.matrix_world = world
    return obj, {"strands": len(roots), "points_per_strand": npts, "length_m": [lo_len, hi_len],
                 "style": hair.get("style", "straight"), "parented_to": "head bone" if head else "none"}
