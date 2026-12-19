"""Ink line art for comic shots from Blender's Line Art (runs inside Blender).

Three Grease Pencil Line Art objects are added to the scene:
  BT_Ink_CastOuter  characters' outer contour (bold)
  BT_Ink_CastInner  characters' creases, material boundaries and intersections (fine)
  BT_Ink_Set        the location: contours, creases, material boundaries, intersections (medium)
Line Art finds the edges with correct occlusion for the shot camera. The strokes are read back
and drawn as tapered, weighted ink by npr_logic.draw_strokes, so the result does not depend on a
GPU (Grease Pencil itself only draws with one). The Line Art objects stay in scene.blend, so the
lines can be edited or baked in Blender. A bold silhouette from the character mask is added,
which also outlines strand hair (Line Art only sees meshes).
"""
from __future__ import annotations

import math

import bpy  # type: ignore
import numpy as np

import npr_logic as N

# line weights in pixels at 1280 px across, scaled with the image
WEIGHT = {"BT_Ink_CastOuter": 2.2, "BT_Ink_CastInner": 1.1, "BT_Ink_Set": 1.4}
HAIR_WEIGHT = 0.9  # strand flow lines: finer than the outline


def _lineart_object(scene, name, collection, invert, contour, detail):
    obj = bpy.data.objects.get(name)
    if obj is None:
        gp = bpy.data.grease_pencils.new(name)
        gp.layers.new("Lines")
        obj = bpy.data.objects.new(name, gp)
        scene.collection.objects.link(obj)
        mat = bpy.data.materials.new(name + "_Ink")
        bpy.data.materials.create_gpencil_data(mat)
        mat.grease_pencil.color = (0, 0, 0, 1)
        gp.materials.append(mat)
        m = obj.modifiers.new("LineArt", "LINEART")
        m.source_type = "COLLECTION"
        m.source_collection = collection
        m.use_invert_collection = invert
        m.target_layer = "Lines"
        m.target_material = mat
        m.use_contour = contour
        for flag in ("use_crease", "use_material", "use_intersection", "use_edge_mark"):
            setattr(m, flag, detail)
        m.use_loose = False
        m.crease_threshold = math.radians(120)
        m.use_back_face_culling = False
        m.radius = 0.002
        m.show_render = False  # computed on demand by draw(), not during every colour render
        if hasattr(m, "use_cache"):
            m.use_cache = False
        if hasattr(m, "smooth_tolerance"):
            m.smooth_tolerance = 0.1
    return obj


def setup(scene, cast_collections):
    """Add (once) the three Line Art objects; cast_collections hold the characters."""
    cast = bpy.data.collections.get("BT_Cast")
    if cast is None:
        cast = bpy.data.collections.new("BT_Cast")
        scene.collection.children.link(cast)
        for c in cast_collections:
            if c.name not in cast.children:
                cast.children.link(c)
    objs = [_lineart_object(scene, "BT_Ink_CastOuter", cast, False, True, False),
            _lineart_object(scene, "BT_Ink_CastInner", cast, False, False, True),
            _lineart_object(scene, "BT_Ink_Set", cast, True, True, True)]
    for o in objs:  # never in the colour render; their strokes are drawn by draw()
        o.hide_render = True
    return objs


def _strokes(obj, depsgraph):
    """[(N x 3 world points)] from the evaluated Line Art object."""
    ev = obj.evaluated_get(depsgraph)
    out = []
    mw = np.array(ev.matrix_world, dtype=np.float64)
    for layer in ev.data.layers:
        frame = layer.current_frame() if hasattr(layer, "current_frame") else (layer.frames[0] if layer.frames else None)
        if frame is None or frame.drawing is None:
            continue
        dr = frame.drawing
        try:  # fast path: whole attribute arrays
            npts = len(dr.attributes["position"].data)
            pos = np.empty(npts * 3, dtype=np.float32)
            dr.attributes["position"].data.foreach_get("vector", pos)
            pos = pos.reshape(-1, 3)
            offs = np.empty(len(dr.strokes) + 1, dtype=np.int32)
            dr.curve_offsets.foreach_get("value", offs)
            chunks = [pos[offs[i]:offs[i + 1]] for i in range(len(offs) - 1)]
        except Exception:
            chunks = [np.array([tuple(p.position) for p in st.points], dtype=np.float32) for st in dr.strokes]
        for c in chunks:
            if len(c) >= 2:
                h = np.c_[c, np.ones(len(c))] @ mw.T
                out.append(h[:, :3])
    return out


def _curve_arrays(cv):
    """(positions N x 3, offsets n+1) of a Curves datablock, in its object's local space."""
    npts = len(cv.points)
    pos = np.empty(npts * 3, dtype=np.float32)
    try:
        cv.position_data.foreach_get("vector", pos)
    except Exception:
        cv.attributes["position"].data.foreach_get("vector", pos)
    offs = np.empty(len(cv.curves) + 1, dtype=np.int32)
    cv.curve_offset_data.foreach_get("value", offs)
    return pos.reshape(-1, 3), offs


def _spread(points, count, rng):
    """Indices of `count` points spread evenly (farthest-point sampling): strand lines cover the whole
    head instead of bunching where the random roots happen to cluster."""
    first = int(rng.integers(len(points)))
    chosen = [first]
    dist = np.linalg.norm(points - points[first], axis=1)
    while len(chosen) < count:
        nxt = int(np.argmax(dist))
        chosen.append(nxt)
        dist = np.minimum(dist, np.linalg.norm(points - points[nxt], axis=1))
    return np.array(chosen)


def hair_strokes(scene, cam, depsgraph, project, W, H, k, seed=7):
    """Ink for strand hair, which Line Art cannot see (it reads meshes only): a selection of the actual
    3D strands, drawn as thin tapered lines so the hair has its flow lines like a drawn manhwa head
    instead of a flat painted mass. Strands are hidden where the face, body or clothes are in front
    (a ray cast from the camera per point). The count follows the head's size on screen: a close-up
    gets dozens of flowing strands, a far figure a handful of clump lines."""
    from mathutils import Vector  # type: ignore
    eye = cam.matrix_world.translation.copy()
    out = []
    rng = np.random.default_rng(seed)
    for obj in scene.objects:
        if obj.type != "CURVES" or not obj.name.startswith("BT_HairStrands") or not obj.visible_get():
            continue
        ev = obj.evaluated_get(depsgraph)
        pos, offs = _curve_arrays(ev.data)
        if len(offs) < 2:
            continue
        mw = np.array(ev.matrix_world, dtype=np.float64)
        world = np.c_[pos, np.ones(len(pos))] @ mw.T
        world = world[:, :3]
        roots = world[offs[:-1]]
        centre = roots.mean(0) - np.array([0, 0, 0.05])
        rx, ry, ok = project(roots)
        if not ok.any():
            continue
        head_px = float(np.hypot(np.ptp(rx[ok]), np.ptp(ry[ok])))
        want = int(np.clip(head_px / 5.0, 5, 45))
        to_cam = np.array(eye) - roots
        to_cam /= np.maximum(np.linalg.norm(to_cam, axis=1, keepdims=True), 1e-6)
        out_dir = roots - centre
        out_dir /= np.maximum(np.linalg.norm(out_dir, axis=1, keepdims=True), 1e-6)
        facing = np.nonzero((out_dir * to_cam).sum(1) > -0.15)[0]
        if len(facing) == 0:
            continue
        pick = _spread(roots[facing], min(want, len(facing)), rng)
        pick = facing[pick]
        for c in sorted(pick):
            pts = world[offs[c]:offs[c + 1]]
            vis = []
            for p in pts:
                pv = Vector(p)
                d = pv - eye
                dist = d.length
                d.normalize()
                origin, seen = eye.copy(), True
                for _ in range(4):  # look through the hair cap and hair shell meshes
                    hit, loc, _n, _i, hobj, _m = scene.ray_cast(depsgraph, origin, d, distance=max(dist - (origin - eye).length - 0.01, 0.0))
                    if not hit:
                        break
                    if hobj is not None and hobj.name.startswith("BT_Hair"):
                        origin = loc + d * 0.002
                        continue
                    seen = False
                    break
                vis.append(seen)
            vis = np.array(vis)
            # split into visible runs
            run = []
            for i, v in enumerate(vis):
                if v:
                    run.append(i)
                if (not v or i == len(vis) - 1) and len(run) >= 3:
                    seg = pts[run]
                    x, y, okp = project(seg)
                    if okp.all() and N.keep_detail_stroke(x, y, W, H, min_frac=0.015):
                        out.append((np.c_[x, y], N.stroke_widths(len(x), HAIR_WEIGHT * k * 0.5, seed=seed + c)))
                if not v:
                    run = []
    return out


def draw(scene, cam, objs, mask=None, seed=7, keep=None):
    """Ink coverage (H x W, 0..1) of the Line Art strokes seen by `cam`, plus the cast silhouette; also
    returns the stroke count and the hair strands' coverage alone (the finishing pass inks those more
    readily, since a painted strand is a soft colour stroke, not a hard edge).
    `keep` (a list) collects every stroke as {"group", "pts" (image px, y down), "w" (px)}: the vector
    line art an artist edits in Krita."""
    depsgraph = bpy.context.evaluated_depsgraph_get()
    depsgraph.update()
    W, H = scene.render.resolution_x, scene.render.resolution_y
    k = max(W, H) / 1280.0
    proj = np.array(cam.calc_matrix_camera(depsgraph, x=W, y=H), dtype=np.float64)
    view = np.array(cam.matrix_world.inverted(), dtype=np.float64)
    strokes = []
    rng = 0
    dropped = 0
    for obj in objs:
        base = WEIGHT.get(obj.name, 1.2) * k
        inner = obj.name == "BT_Ink_CastInner"
        setting = obj.name == "BT_Ink_Set"
        for pts in _strokes(obj, depsgraph):
            v = np.c_[pts, np.ones(len(pts))] @ view.T
            depth = -v[:, 2]
            if (depth <= 0.01).any():
                continue
            c = v @ proj.T
            x = (c[:, 0] / c[:, 3] * 0.5 + 0.5) * W
            y = (1 - (c[:, 1] / c[:, 3] * 0.5 + 0.5)) * H
            if (inner and not N.keep_detail_stroke(x, y, W, H)) or \
                    (setting and not N.keep_detail_stroke(x, y, W, H, min_frac=0.012)):
                dropped += 1   # a far character's tiny face/fold detail: the shaping lines carry it
                continue
            near = N.line_distance_weight(depth)
            rng += 1
            radii = N.stroke_widths(len(x), base * 0.5, seed=seed * 1000 + rng) * near
            strokes.append((np.c_[x, y], radii))
            if keep is not None:
                group = {"BT_Ink_CastOuter": "characters-outline", "BT_Ink_CastInner": "characters-inner",
                         "BT_Ink_Set": "set"}.get(obj.name, "lines")
                keep.append({"group": group, "pts": np.round(np.c_[x, y], 2).tolist(), "w": round(float(np.mean(radii)) * 2, 2)})
    def project(pts):
        v = np.c_[pts, np.ones(len(pts))] @ view.T
        ok = -v[:, 2] > 0.01
        c = v @ proj.T
        w4 = np.where(np.abs(c[:, 3]) < 1e-9, 1e-9, c[:, 3])
        return (c[:, 0] / w4 * 0.5 + 0.5) * W, (1 - (c[:, 1] / w4 * 0.5 + 0.5)) * H, ok
    try:
        hair = hair_strokes(scene, cam, depsgraph, project, W, H, k, seed=seed)
    except Exception as exc:  # strand ink is a refinement: the outline still holds the hair's shape
        print("hair strand ink skipped:", exc)
        hair = []
    strokes += hair
    if keep is not None:
        for pts, radii in hair:
            keep.append({"group": "hair", "pts": np.round(np.asarray(pts), 2).tolist(),
                         "w": round(float(np.mean(radii)) * 2, 2)})
    cov = N.draw_strokes(H, W, strokes)
    hair_cov = N.draw_strokes(H, W, hair) if hair else np.zeros((H, W), np.float32)
    if mask is not None:
        cov = np.maximum(cov, N.silhouette(mask, WEIGHT["BT_Ink_CastOuter"] * k))
    return cov, len(strokes), hair_cov
