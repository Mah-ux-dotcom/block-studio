"""Apply the drawn-face sculpt (face_logic.comic_face) to an MPFB base mesh as a shape key (runs in Blender).

Landmarks come from the base mesh's own joint groups (eyes, jaw tip, jaw pivot, neck), so it works for
every character MPFB makes; the result is the shape key "BT_ComicFace" (value 1), on top of the
macro and detail targets, before the rig and the assets are fitted.
"""
from __future__ import annotations

import numpy as np

import face_logic as FL

FACE_GROUPS = ("head", "jaw", "neck03", "neck02")
PROTECT_GROUPS = ("orbicularis03.L", "orbicularis03.R", "orbicularis04.L", "orbicularis04.R", "eye.L", "eye.R")


def _weights(obj, names):
    idx = {obj.vertex_groups[n].index: n for n in names if obj.vertex_groups.get(n) is not None}
    out = {n: np.zeros(len(obj.data.vertices)) for n in names}
    for v in obj.data.vertices:
        for ge in v.groups:
            n = idx.get(ge.group)
            if n is not None:
                out[n][v.index] = ge.weight
    return out


def apply(basemesh, jaw=None, strength=1.0):
    """Adds the BT_ComicFace shape key. Returns a report dict."""
    import bpy  # type: ignore
    saved = [(m, m.show_viewport) for m in basemesh.modifiers]
    for m, _ in saved:
        m.show_viewport = False
    try:
        dg = bpy.context.evaluated_depsgraph_get()
        ev = basemesh.evaluated_get(dg)
        me = ev.to_mesh()
        V = np.empty(len(me.vertices) * 3)
        me.vertices.foreach_get("co", V)
        V = V.reshape(-1, 3)
        E = np.empty(len(me.edges) * 2, dtype=np.int64)
        me.edges.foreach_get("vertices", E)
        E = E.reshape(-1, 2)
        ev.to_mesh_clear()
    finally:
        for m, vis in saved:
            m.show_viewport = vis
    if len(V) != len(basemesh.data.vertices):
        return {"skipped": "mesh and evaluated mesh differ"}
    joints = ["joint-l-eye", "joint-r-eye", "joint-jaw", "joint-mouth", "joint-neck"]
    g = _weights(basemesh, list(FACE_GROUPS) + list(PROTECT_GROUPS) + ["body", "ears", "scalp", "lips"] + joints)
    if any(not (g[j] > 0.5).any() for j in joints) or not (g["body"] > 0.5).any():
        return {"skipped": "landmark groups missing"}
    body = g["body"] > 0.5
    face_w = np.clip(g["head"] + g["jaw"] + g["neck03"] + 0.6 * g["neck02"], 0, 1) * body \
        * (1 - np.clip(g["ears"] + g["scalp"], 0, 1))
    protect = np.clip(0.8 * g["lips"] + sum(g[n] for n in PROTECT_GROUPS), 0, 1)
    c = {j: V[g[j] > 0.5].mean(0) for j in joints}
    fr = FL.Frame(c["joint-l-eye"], c["joint-r-eye"], c["joint-jaw"], c["joint-mouth"], c["joint-neck"])
    fr = FL.find_chin(V, face_w, fr)
    D = FL.comic_face(V, E, face_w, protect, fr, strength=strength, body=body, jaw=jaw)
    keys = basemesh.data.shape_keys
    if keys is None:
        basemesh.shape_key_add(name="Basis", from_mix=False)
        keys = basemesh.data.shape_keys
    basis = keys.key_blocks[0]
    co = np.empty(len(basis.data) * 3)
    basis.data.foreach_get("co", co)
    key = basemesh.shape_key_add(name="BT_ComicFace", from_mix=False)
    key.data.foreach_set("co", (co.reshape(-1, 3) + D).ravel())
    key.value = 1.0
    moved = np.linalg.norm(D, axis=1)
    return {"jaw": jaw or "default", "strength": strength, "vertices_moved": int((moved > 0.001).sum()),
            "max_cm": round(float(moved.max()) * 100, 2), "face_size_cm": round(fr.size * 100, 1)}
