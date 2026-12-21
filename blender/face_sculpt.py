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


def apply(basemesh, jaw=None, strength=1.0, neck=None, female=False):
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
    # the neck first: no wider than the head allows (see face_logic.NECK_CAP)
    neck_info = {}
    ng = _weights(basemesh, ["neck01", "neck02", "neck03", "head", "scalp"])
    neck_w = np.clip(ng["neck01"] + ng["neck02"] + 0.7 * ng["neck03"], 0, 1) * body
    hv = V[(ng["head"] > 0.5) & body]
    if len(hv):
        ha, _hf, hz = fr.local(hv)
        crown = hz.max()
        band = np.abs(hz - (fr.eyes[2] + 0.25 * (crown - fr.eyes[2]))) < 0.01 * max(fr.size, 1e-3) * 4
        if band.sum() > 4:
            cap = FL.NECK_CAP.get(neck or "", FL.NECK_CAP["female"] if female else FL.NECK_CAP["default"])
            Dn, neck_info = FL.neck_fit(V, neck_w, fr, (ha[band].max() - ha[band].min()) / 2, cap=cap)
            # a neck still wider than the head: the head grows (a brute's head is not a pinhead); a slim neck never enlarges it
            if neck_info.get("neck_over_head"):
                hw = np.clip(ng["head"] + g["jaw"] + 0.5 * ng["neck03"], 0, 1)
                near = (neck_w > 0.3) & (np.abs(V[:, 2] - fr.chin[2]) < 0.08 * fr.size)
                pivot = V[near].mean(0) if near.any() else fr.chin
                Dh, k = FL.head_scale(V + Dn, hw, pivot, neck_info["neck_over_head"], cap=max(cap, 1.0))
                Dn = Dn + Dh
                neck_info["head_scale"] = round(k, 3)
                neck_info["scaled"] = neck_info.get("scaled") or k > 1.0
            V = V + Dn
    else:
        Dn = np.zeros_like(V)
    D = FL.comic_face(V, E, face_w, protect, fr, strength=strength, body=body, jaw=jaw)
    D = D + (Dn if len(hv) and neck_info.get("scaled") else 0)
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
            "max_cm": round(float(moved.max()) * 100, 2), "face_size_cm": round(fr.size * 100, 1),
            "neck": neck_info}
