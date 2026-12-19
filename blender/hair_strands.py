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


def _group_points(basemesh, name, min_weight=0.5):
    """World positions (rest pose, masks off) of a basemesh vertex group, e.g. helper eyelashes."""
    vg = basemesh.vertex_groups.get(name)
    if vg is None:
        return []
    masks = [m for m in basemesh.modifiers if m.type == "MASK"]
    for m in masks:
        m.show_viewport = False
    bpy.context.view_layer.update()
    depsgraph = bpy.context.evaluated_depsgraph_get()
    ev = basemesh.evaluated_get(depsgraph)
    me = ev.to_mesh()
    try:
        if len(me.vertices) != len(basemesh.data.vertices):
            return []
        return [ev.matrix_world @ me.vertices[v.index].co for v in basemesh.data.vertices
                if any(g.group == vg.index and g.weight > min_weight for g in v.groups)]
    finally:
        ev.to_mesh_clear()
        for m in masks:
            m.show_viewport = True


def _parent_to_head(obj, rig):
    head = rig.data.bones.get("head") if rig else None
    if head is None:
        return False
    bpy.context.view_layer.update()
    world = obj.matrix_world.copy()
    obj.parent = rig
    obj.parent_type = "BONE"
    obj.parent_bone = "head"
    bpy.context.view_layer.update()
    obj.matrix_world = world
    return True


def _curves_object(name, paths, radii, material, basemesh):
    curves = bpy.data.hair_curves.new(name)
    curves.add_curves([len(pth) for pth in paths])
    curves.position_data.foreach_set("vector", [c for pth in paths for q in pth for c in q])
    rad = curves.attributes.get("radius") or curves.attributes.new("radius", "FLOAT", "POINT")
    rad.data.foreach_set("value", radii)
    curves.materials.append(material)
    obj = bpy.data.objects.new(name, curves)
    for coll in basemesh.users_collection:
        coll.objects.link(obj)
    return obj


def eye_centres(basemesh):
    """{side: (centre, radius)} of the eyes from MPFB's eye helper geometry."""
    out = {}
    for side in ("l", "r"):
        pts = _group_points(basemesh, f"helper-{side}-eye")
        if pts:
            c = sum(pts, Vector()) / len(pts)
            out[side] = (c, max((q - c).length for q in pts))
    return out


def grow(cap, basemesh, rig, hair: dict, srgb, quality="standard", seed=11):
    """Create the strand-hair object. Returns (object, details).

    Thousands of strands grow from the scalp. Guide strands are grown first; every other
    strand is pulled toward its nearest guide along its length, so strands gather into
    locks with pointed tips (how drawn manhwa/manga hair reads). Roots are thick enough to
    hide the scalp and taper to fine tips. With hair["bangs"] the fringe falls over the
    forehead down to the eyebrows instead of sweeping to the temples."""
    from mathutils.kdtree import KDTree  # type: ignore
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

    eyes = eye_centres(basemesh)
    brow_z = (max(c.z + r * 1.6 for c, r in eyes.values()) if eyes else centre.z - radii.z * 0.25)
    bangs = bool(hair.get("bangs")) and hair.get("length", "short") != "bald"
    front = [r for r, _ in roots if r.y < centre.y - radii.y * 0.5]
    hairline_z = min(r.z for r in front) if front else centre.z
    face_plane = centre.y - radii.y * 0.2
    layer_lo, layer_hi = params["layer"]
    hug_floor = centre.z - radii.z * 0.35  # below this, long hair falls freely

    def path(root, normal, length, layer, phase):
        seg = length / (npts - 1)
        side = 1.0 if root.x >= centre.x else -1.0
        fringe = root.y < centre.y - radii.y * 0.55
        flow = (back * 0.8 + Vector((side * 0.3, 0, 0)) + down * 0.3).normalized()
        if fringe:  # fringe: part to the sides toward the ears, or fall forward as bangs
            flow = ((Vector((side * 0.35, -0.6, 0)) + down * 1.0) if bangs
                    else (back * 0.6 + Vector((side * 1.0, 0, 0)))).normalized()
        tangent = (flow - normal * flow.dot(normal)).normalized()
        d = (normal * params["lift"] + tangent * params["flow"]).normalized()
        p = root
        pts = []
        for k in range(npts):
            t = k / (npts - 1)
            q = p
            if params["curl"]:
                ang = phase + t * params["curl_turns"] * 6.283
                q = q + (tangent.cross(normal) * math.cos(ang) + normal * math.sin(ang)) * params["curl"] * t
            pts.append(q)
            d = (d + down * params["gravity"] * seg * 6).normalized()
            p = p + d * seg
            loc, nrm = surface(p)
            if loc is None:
                continue
            out_dist = (p - loc).dot(nrm)
            if p.z > hug_floor:
                p = loc + nrm * (layer * min(1.0, 0.3 + t * 2))
                d = (d - nrm * d.dot(nrm)).normalized()
                if p.y < face_plane and p.z < hairline_z + 0.02:
                    if bangs and fringe and p.z > brow_z:
                        d = (d + down * 0.5).normalized()      # bangs keep falling to the brows
                    elif bangs and fringe:
                        d = Vector((side, 0.2, -0.2)).normalized()  # tips flick aside at brow level
                        p = Vector((p.x, p.y, max(p.z, brow_z - 0.004)))
                    else:
                        d = Vector((side, 0.7, 0.0)).normalized()  # round to the temples
            else:
                if out_dist < layer:
                    p = loc + nrm * layer
                if p.y < face_plane and abs(p.x - centre.x) < radii.x * 1.15:
                    p = Vector((p.x, face_plane, p.z))
        return pts

    # guides: one per lock
    n_guides = min(params["locks"], len(roots))
    guide_roots = rng.sample(roots, n_guides)
    guides = []
    tree = KDTree(n_guides)
    for gi, (root, normal) in enumerate(guide_roots):
        length = rng.uniform(lo_len, hi_len)
        guides.append(path(root, normal, length, rng.uniform(layer_lo, layer_hi) * 1.3, rng.uniform(0, 6.283)))
        tree.insert(root, gi)
    tree.balance()
    clump = params["clump"]
    paths, radius_vals = [], []
    for root, normal in roots:
        own = path(root, normal, rng.uniform(lo_len, hi_len), rng.uniform(layer_lo, layer_hi), rng.uniform(0, 6.283))
        _, gi, _ = tree.find(root)
        g = guides[gi]
        offset = root - g[0]
        pts = []
        for k, q in enumerate(own):
            t = k / (npts - 1)
            w = clump * t ** 0.6
            target = g[k] + offset * (1 - w)
            pts.append(q * (1 - w) + target * w)
            radius_vals.append(params["root_radius"] * (1 - 0.92 * t ** 1.2))
        paths.append(pts)
    obj = _curves_object("BT_HairStrands", paths, radius_vals,
                         hair_material("BT_HairStrands", srgb, BL.hair_melanin(hair.get("color"))), basemesh)
    parented = _parent_to_head(obj, rig)
    return obj, {"strands": len(roots), "locks": n_guides, "points_per_strand": npts, "length_m": [lo_len, hi_len],
                 "style": hair.get("style", "straight"), "bangs": bangs,
                 "parented_to": "head bone" if parented else "none"}


def grow_brows_and_lashes(basemesh, rig, srgb, hair_color=None, quality="standard", stern=False, seed=5, brows=None, brow_weight=None):
    """Eyebrows (short strands lying on the brow ridge, thick at the inner end) and upper
    eyelashes (from MPFB's eyelash helper line), as hair curves on the head bone.
    `brows` is the face design's brow shape: straight / arched / angled (angled is the stern look);
    `brow_weight` thick / thin sets the band's width and strand count.
    Returns ([objects], details)."""
    rng = random.Random(seed)
    eyes = eye_centres(basemesh)
    if not eyes:
        return [], {"skipped": "no eye helper geometry"}
    depsgraph = bpy.context.evaluated_depsgraph_get()
    bvh = BVHTree.FromObject(basemesh, depsgraph)
    mw = basemesh.matrix_world
    mwi = mw.inverted()
    nmat = mw.to_3x3().inverted().transposed()

    def surface(point):
        loc, nrm, _, _ = bvh.find_nearest(mwi @ point)
        return (mw @ loc, (nmat @ nrm).normalized()) if loc is not None else (None, None)

    mid_x = sum(c.x for c, _ in eyes.values()) / len(eyes)
    per_brow = int({"draft": 260, "standard": 420, "high": 600, "maximum": 800}.get(quality, 420))
    shape = brows  # `brows` names the brow object further down
    band = {"thick": 1.6, "thin": 0.55}.get(brow_weight, 1.0)
    per_brow = int(per_brow * {"thick": 1.5, "thin": 0.6}.get(brow_weight, 1.0))
    if shape == "angled":
        stern = True
    arch_k = {"straight": 0.04, "arched": 0.5}.get(shape, 0.12 if stern else 0.35)
    tilt_k = 0.0 if shape in ("straight", "arched") else (0.25 if stern else 0.0)
    brow_paths, brow_radii = [], []
    for side, (c, r) in eyes.items():
        outward = 1.0 if c.x > mid_x else -1.0
        for _ in range(per_brow):
            u = rng.random()                          # 0 inner end .. 1 outer tail
            x = c.x + outward * (-0.75 + 2.1 * u) * r
            arch = math.sin(min(u, 0.85) / 0.85 * math.pi * 0.75) * r * arch_k
            tilt = (tilt_k - u * tilt_k) * r  # stern: inner end low, angled down
            z = c.z + r * 1.45 + arch - tilt + rng.uniform(-0.18, 0.18) * band * r * (1.0 - 0.6 * u)
            root, nrm = surface(Vector((x, c.y - r * 2.0, z)))
            if root is None:
                continue
            along = Vector((outward, 0, 0.35 - 0.5 * u)).normalized()
            along = (along - nrm * along.dot(nrm)).normalized()
            length = r * rng.uniform(0.35, 0.6)
            pts = [root + nrm * 0.0004 + along * length * t + nrm * 0.0008 * t for t in (0.0, 0.5, 1.0)]
            brow_paths.append(pts)
            thick = 0.00022 * (1.25 - 0.7 * u)
            brow_radii += [thick, thick * 0.7, thick * 0.2]
    lash_paths, lash_radii = [], []
    for side, (c, r) in eyes.items():
        # MPFB has two eyelash helper rings; the upper lash line is the one sitting higher
        rings = [g for g in (_group_points(basemesh, f"helper-{side}-eyelashes-{n}") for n in (1, 2)) if g]
        if not rings:
            continue
        line = max(rings, key=lambda g: sum(q.z for q in g) / len(g))
        mean_z = sum(q.z for q in line) / len(line)
        line = [q for q in line if q.z >= mean_z - r * 0.15]
        for q in line:
            for _ in range(3):
                outv = (q - c).normalized()
                tip = (outv + Vector((0, -0.6, 0.6))).normalized()
                length = r * rng.uniform(0.22, 0.32)
                base = q + Vector((rng.uniform(-1, 1), 0, rng.uniform(-1, 1))) * r * 0.05
                lash_paths.append([base, base + tip * length * 0.5, base + (tip + Vector((0, 0, 0.4))).normalized() * length])
                lash_radii += [0.00018, 0.00012, 0.00003]
    made = []
    colour = BL.hair_melanin(hair_color)
    if brow_paths:
        brows = _curves_object("BT_Brows", brow_paths, brow_radii, hair_material("BT_Brows", srgb, colour), basemesh)
        _parent_to_head(brows, rig)
        made.append(brows)
    if lash_paths:
        lashes = _curves_object("BT_Lashes", lash_paths, lash_radii,
                                hair_material("BT_Lashes", (0.03, 0.025, 0.02), (1.0, 0.0)), basemesh)
        _parent_to_head(lashes, rig)
        made.append(lashes)
    return made, {"brow_strands": len(brow_paths), "lashes": len(lash_paths), "stern": stern, "brows": shape or "default",
                  "brow_weight": brow_weight or "default"}
