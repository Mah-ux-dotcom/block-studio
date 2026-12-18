"""Shaping an MPFB character onto an imported body (runs inside Blender; called by mpfb_build).

The numbers and rules are in base_fit_logic. This file reads the import and the MPFB mesh and writes the
fitted shape as a shape key ("BT_BaseFit"), so the character keeps MPFB's rig, face and helpers.
"""
from __future__ import annotations

import numpy as np

import bpy  # type: ignore
from mathutils.bvhtree import BVHTree  # type: ignore
from mathutils.kdtree import KDTree  # type: ignore

import base_fit_logic as FL
import set_import
import set_import_logic as SL


def model_file(path):
    """The model inside what was given: a file, a folder, or a .zip (extracted once, next to it)."""
    import zipfile
    from pathlib import Path
    p = Path(path)
    if p.is_file() and p.suffix.lower() == ".zip":
        folder = p.with_suffix(".files")
        if not folder.exists():
            folder.mkdir(parents=True)
            with zipfile.ZipFile(p) as z:
                for m in z.namelist():
                    if not str((folder / m).resolve()).startswith(str(folder.resolve())):
                        raise ValueError("Unsafe path in zip: " + m)
                z.extractall(folder)
        p = folder
    if p.is_dir():
        found = SL.main_model([str(x) for x in p.rglob("*") if x.is_file()])
        if not found:
            raise RuntimeError("No model file in " + str(path) + ".")
        return found
    return str(p)


class ImportedBody:
    """The imported model's surface: oriented points (feet at z = 0, facing -Y, height 1) and its
    triangles, for sections and nearest-surface queries at any scale."""

    def __init__(self, path, turn=None):
        objs = set_import.import_model(model_file(path), keep_lights=False)
        dg = bpy.context.evaluated_depsgraph_get()
        verts, tris, base = [], [], 0
        for o in objs:
            if o.type != "MESH" or o.hide_render or not o.visible_get():  # bone shapes, hidden helpers
                continue
            ev = o.evaluated_get(dg)
            me = ev.to_mesh()
            me.calc_loop_triangles()
            n = len(me.vertices)
            co = np.empty(n * 3, np.float32)
            me.vertices.foreach_get("co", co)
            co = co.reshape(n, 3)
            mw = np.array(o.matrix_world, np.float32)
            co = co @ mw[:3, :3].T + mw[:3, 3]
            t = np.empty(len(me.loop_triangles) * 3, np.int64)
            me.loop_triangles.foreach_get("vertices", t)
            verts.append(co)
            tris.append(t.reshape(-1, 3) + base)
            base += n
            ev.to_mesh_clear()
        for o in objs:
            bpy.data.objects.remove(o, do_unlink=True)
        if not verts:
            raise RuntimeError("The base model has no visible meshes.")
        pts = np.concatenate(verts)
        tris = np.concatenate(tris)
        # loose vertices (not on any face) are junk in many downloads: keep only the surface
        used = np.unique(tris)
        remap = np.full(len(pts), -1, np.int64)
        remap[used] = np.arange(len(used))
        pts, tris = pts[used], remap[tris]
        keep = FL.main_body(pts, tris)
        if keep is not None:
            remap = np.full(len(pts), -1, np.int64)
            remap[keep] = np.arange(len(keep))
            tris = remap[tris]
            tris = tris[(tris >= 0).all(1)]
            pts = pts[keep]
        self.tris = tris
        samples = FL.surface_samples(pts, tris)
        both, self.info = FL.orient(np.concatenate([pts, samples]), height=1.0, turn=turn)
        self.points, self.samples = both[:len(pts)], both[len(pts):]
        self.sections = FL.sections(self.samples, 1.0)
        self._tree = None
        self._scale = None

    def tree(self, height):
        if self._tree is None or abs(self._scale - height) > 1e-6:
            p = (self.points * height).tolist()
            self._tree = BVHTree.FromPolygons(p, self.tris.tolist(), all_triangles=True)
            self._scale = height
        return self._tree


def _with_modifiers_off(obj, kinds=("MASK", "SUBSURF")):
    saved = [(m, m.show_viewport) for m in obj.modifiers if m.type in kinds]
    for m, _ in saved:
        m.show_viewport = False
    return saved


def _restore(saved):
    for m, s in saved:
        m.show_viewport = s


def body_points(basemesh):
    """The MPFB body as it is now (shape keys mixed), every vertex in index order, plus vertex normals
    and the 'body' vertex mask (helpers are not body)."""
    saved = _with_modifiers_off(basemesh)
    try:
        bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get()
        ev = basemesh.evaluated_get(dg)
        me = ev.to_mesh()
        n = len(me.vertices)
        co = np.empty(n * 3, np.float32)
        me.vertices.foreach_get("co", co)
        nor = np.empty(n * 3, np.float32)
        me.vertex_normals.foreach_get("vector", nor)
        ev.to_mesh_clear()
    finally:
        _restore(saved)
    mw = np.array(basemesh.matrix_world, np.float32)
    co = co.reshape(n, 3) @ mw[:3, :3].T + mw[:3, 3]
    nor = nor.reshape(n, 3) @ mw[:3, :3].T
    nor /= np.maximum(np.linalg.norm(nor, axis=1, keepdims=True), 1e-9)
    body = np.zeros(n, bool)
    g = basemesh.vertex_groups.get("body")
    if g is not None:
        gi = g.index
        for v in basemesh.data.vertices:
            if any(x.group == gi and x.weight > 0.5 for x in v.groups):
                body[v.index] = True
    else:
        body[:] = True
    return co, nor, body


_BODY_TRIS = {}


def _body_tris(basemesh, body):
    key = basemesh.name
    if key not in _BODY_TRIS:
        me = basemesh.data
        me.calc_loop_triangles()
        t = np.empty(len(me.loop_triangles) * 3, np.int64)
        me.loop_triangles.foreach_get("vertices", t)
        t = t.reshape(-1, 3)
        _BODY_TRIS[key] = t[body[t].all(1)]
    return _BODY_TRIS[key]


def mpfb_sections(basemesh):
    co, _, body = body_points(basemesh)
    samples = FL.surface_samples(co, _body_tris(basemesh, body), n=30000)
    p, _ = FL.orient(samples, height=1.0, turn=0.0)
    return FL.sections(p, 1.0)


def fit_macros(mp, basemesh, imported, muscle=None):
    """MPFB muscle and weight that best match the import's sections (muscle kept near the description's,
    `muscle`, when given). Returns (muscle, weight, error)."""
    def measure(m, w):
        mp.HOP.set_value("muscle", float(m), entity_reference=basemesh)
        mp.HOP.set_value("weight", float(w), entity_reference=basemesh)
        mp.TargetService.reapply_macro_details(basemesh)
        return FL.section_error(mpfb_sections(basemesh), imported.sections)
    m, w, e = FL.best_macros(measure, muscle_range=FL.muscle_range(muscle) if muscle is not None else (0.0, 1.0))
    measure(m, w)
    return m, w, e


def wrap(basemesh, imported, limit_share=0.06, overrides=None):
    """Move the body onto the import's surface, as a shape key. Returns a report."""
    co, nor, body = body_points(basemesh)
    bodypts = co[body]
    zmin = float(bodypts[:, 2].min())
    h = float(bodypts[:, 2].max()) - zmin
    centre = FL.body_centre(bodypts, h)
    tree = imported.tree(h)
    offset = np.array([centre[0], centre[1], zmin], np.float32)
    local = co - offset
    near = np.zeros_like(co)
    near_n = np.zeros_like(co)
    for i in np.flatnonzero(body):
        loc, n, _, _ = tree.find_nearest(local[i].tolist())
        if loc is not None:
            near[i] = loc
            near_n[i] = n
    near += offset
    # imports often come with flipped normals: judge the model as a whole
    dots = (nor[body] * near_n[body]).sum(1)
    flipped = bool(np.median(dots) < 0)
    if flipped:
        near_n = -near_n
    groups = [[(basemesh.vertex_groups[g.group].name, g.weight) for g in v.groups] for v in basemesh.data.vertices]
    weights = FL.vertex_weights(groups, overrides) * body
    limit = limit_share * h
    moves, used = FL.wrap_moves(co, nor, near, near_n, weights, limit)
    e = np.empty(len(basemesh.data.edges) * 2, np.int64)
    basemesh.data.edges.foreach_get("vertices", e)
    moves = FL.smooth_moves(moves, e.reshape(-1, 2), len(co)) * body[:, None]
    # MPFB's helper geometry (tights, skirt, eyes, teeth...) follows the body vertex it sits on, so the
    # clothes fitted to it later fit the new body (eyes and teeth sit on the unchanged head)
    rest = np.flatnonzero(~body)
    if len(rest):
        kd = KDTree(int(body.sum()))
        idx = np.flatnonzero(body)
        for k, i in enumerate(idx):
            kd.insert(co[i].tolist(), k)
        kd.balance()
        for i in rest:
            _, k, _ = kd.find(co[i].tolist())
            moves[i] = moves[idx[k]]
    before = float(np.linalg.norm(near[used] - co[used], axis=1).mean()) if used.any() else 0.0
    after = float(np.linalg.norm(near[used] - (co[used] + moves[used]), axis=1).mean()) if used.any() else 0.0
    # world moves to the mesh's local space, added to the basis as one relative shape key
    inv = np.linalg.inv(np.array(basemesh.matrix_world, np.float32)[:3, :3])
    local_moves = moves @ inv.T
    if basemesh.data.shape_keys is None:
        basemesh.shape_key_add(name="Basis", from_mix=False)
    basis = basemesh.data.shape_keys.reference_key
    b = np.empty(len(co) * 3, np.float32)
    basis.data.foreach_get("co", b)
    key = basemesh.data.shape_keys.key_blocks.get("BT_BaseFit") or basemesh.shape_key_add(name="BT_BaseFit", from_mix=False)
    key.data.foreach_set("co", (b.reshape(-1, 3) + local_moves).ravel())
    key.value = 1.0
    basemesh.data.update()
    parts = {}
    for v in basemesh.data.vertices:
        if not body[v.index] or not v.groups:
            continue
        named = [(x.weight, FL.part_of(basemesh.vertex_groups[x.group].name)) for x in v.groups]
        named = [t for t in named if t[1]]
        part = max(named)[1] if named else None
        if part:
            a = parts.setdefault(part, [0, 0])
            a[0] += 1
            a[1] += int(used[v.index])
    return {"fitted_by_part": {k: round(b / max(1, a), 2) for k, (a, b) in parts.items()},
            "vertices_fitted": int(used.sum()), "share_of_body": round(float(used.sum()) / max(1, int(body.sum())), 3),
            "gap_before_cm": round(before * 100, 2), "gap_after_cm": round(after * 100, 2),
            "limit_cm": round(limit * 100, 1), "normals_flipped": flipped}
