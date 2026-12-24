"""Ink line art for comic shots from Blender's Line Art (runs inside Blender).

Three Grease Pencil Line Art objects are added to the scene:
  BT_Ink_CastOuter  characters' outer contour (bold)
  BT_Ink_CastInner  characters' creases, material boundaries and intersections (fine)
  BT_Ink_SetFloor   (artist-drawn comics) drawn-on lines: floor joints, brick patches, cracks, cables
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
WEIGHT = {"BT_Ink_CastOuter": 3.0, "BT_Ink_CastInner": 1.6, "BT_Ink_Set": 2.0, "BT_Ink_SetOuter": 2.9, "BT_Ink_SetDetail": 1.3,
          "BT_Ink_SetFloor": 1.5}
GUIDE = 1.7  # mannequin lines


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


def setup_drawn(scene, guides):
    """Line Art for panels whose characters are drawn by the artist: the place in two line weights
    (bold outer contours, fine detail) and one object per mannequin collection in `guides`."""
    empty = bpy.data.collections.get("BT_Cast") or bpy.data.collections.new("BT_Cast")
    place = [_lineart_object(scene, "BT_Ink_SetOuter", empty, True, True, False),
             _lineart_object(scene, "BT_Ink_SetDetail", empty, True, False, True)]
    drawn_on = bpy.data.collections.get("BT_SetLines")  # Kit.lines
    if drawn_on:
        floor = _lineart_object(scene, "BT_Ink_SetFloor", drawn_on, False, False, False)
        floor.modifiers["LineArt"].use_loose = True
        place.append(floor)
    figures = []
    for col in guides:
        obj = _lineart_object(scene, "BT_Guide_" + col.name, col, False, True, False)
        obj.modifiers["LineArt"].use_intersection = True
        obj.modifiers["LineArt"].source_collection = col  # a new mannequin for every panel
        figures.append(obj)
    for o in place + figures:
        o.hide_render = True
    return place, figures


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


def project(scene, cam, pts, scale=1):
    """World points (N x 3) -> pixel positions (N x 2) at `scale` times the render size, and depths (N)."""
    W, H = scene.render.resolution_x * scale, scene.render.resolution_y * scale
    proj = np.array(cam.calc_matrix_camera(bpy.context.evaluated_depsgraph_get(), x=W, y=H), dtype=np.float64)
    v = np.c_[pts, np.ones(len(pts))] @ np.array(cam.matrix_world.inverted(), dtype=np.float64).T
    c = v @ proj.T
    return np.c_[(c[:, 0] / c[:, 3] * 0.5 + 0.5) * W, (1 - (c[:, 1] / c[:, 3] * 0.5 + 0.5)) * H], -v[:, 2]


def draw(scene, cam, objs, mask=None, seed=7, scale=1, extra=()):
    """Ink coverage (H x W, 0..1) of the Line Art strokes seen by `cam`, plus the cast silhouette.
    scale: draw at a multiple of the render size. extra: more world-space polylines (N x 3)."""
    depsgraph = bpy.context.evaluated_depsgraph_get()
    depsgraph.update()
    W, H = scene.render.resolution_x * scale, scene.render.resolution_y * scale
    k = max(W, H) / 1280.0
    proj = np.array(cam.calc_matrix_camera(depsgraph, x=W, y=H), dtype=np.float64)
    view = np.array(cam.matrix_world.inverted(), dtype=np.float64)
    strokes = []
    rng = 0
    for name, lines in [(o.name, _strokes(o, depsgraph)) for o in objs] + [("extra", extra)]:
        base = WEIGHT.get(name, GUIDE) * k * (0.7 if name == "extra" else 1.0)
        for pts in lines:
            v = np.c_[pts, np.ones(len(pts))] @ view.T
            depth = -v[:, 2]
            if (depth <= 0.01).any():
                continue
            c = v @ proj.T
            x = (c[:, 0] / c[:, 3] * 0.5 + 0.5) * W
            y = (1 - (c[:, 1] / c[:, 3] * 0.5 + 0.5)) * H
            near = np.clip(2.2 / np.maximum(depth, 0.3), 0.55, 1.6)   # nearer lines are heavier
            if name == "BT_Ink_SetFloor":  # joints crowd together far away, so they fade out much sooner
                near = np.clip(2.2 / np.maximum(depth, 0.3), 0.08, 1.4)
            rng += 1
            radii = N.stroke_widths(len(x), base * 0.5, seed=seed * 1000 + rng) * near
            strokes.append((np.c_[x, y], radii))
    cov = N.draw_strokes(H, W, strokes)
    if mask is not None:
        cov = np.maximum(cov, N.silhouette(mask, WEIGHT["BT_Ink_CastOuter"] * k))
    return cov, len(strokes)
