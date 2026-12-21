"""Measure a built character's proportions against the manhwa targets (runs inside Blender).

  blender --background <character.blend> --python measure_character.py -- [body_type] [out.json]

Reads the base mesh in its rest pose (shape keys on, modifiers and pose off), finds the eye line
and chin from the mesh's own landmark groups, and prints proportion_logic's measures and the check
against TECH_GOALS.md goal 1.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import bpy  # type: ignore
import numpy as np

import face_logic as FL  # noqa: E402
import proportion_logic as PL  # noqa: E402

GROUPS = ["body", "head", "jaw", "neck01", "neck02", "neck03", "ears", "scalp", "genitals",
          "shoulder01.L", "shoulder01.R", "upperarm01.L", "upperarm01.R",
          "joint-l-eye", "joint-r-eye", "joint-jaw", "joint-mouth", "joint-neck",
          "joint-l-shoulder", "joint-r-shoulder"]


def base_mesh():
    meshes = [o for o in bpy.data.objects if o.type == "MESH" and o.vertex_groups.get("body") is not None]
    return max(meshes, key=lambda o: len(o.data.vertices)) if meshes else None


def rest_vertices(obj):
    saved = [(m, m.show_viewport) for m in obj.modifiers]
    for m, _ in saved:
        m.show_viewport = False
    try:
        dg = bpy.context.evaluated_depsgraph_get()
        ev = obj.evaluated_get(dg)
        me = ev.to_mesh()
        V = np.empty(len(me.vertices) * 3)
        me.vertices.foreach_get("co", V)
        ev.to_mesh_clear()
    finally:
        for m, vis in saved:
            m.show_viewport = vis
    return V.reshape(-1, 3)


def weights(obj, names):
    idx = {obj.vertex_groups[n].index: n for n in names if obj.vertex_groups.get(n) is not None}
    out = {n: np.zeros(len(obj.data.vertices)) for n in idx.values()}
    for v in obj.data.vertices:
        for ge in v.groups:
            n = idx.get(ge.group)
            if n is not None:
                out[n][v.index] = ge.weight
    return out


def measure(obj, body_type="balanced"):
    V = rest_vertices(obj)
    g = weights(obj, GROUPS)
    c = {j: V[g[j] > 0.5].mean(0) for j in ("joint-l-eye", "joint-r-eye", "joint-jaw", "joint-mouth", "joint-neck")}
    body = g["body"] > 0.5
    face_w = np.clip(g["head"] + g["jaw"] + g["neck03"] + 0.6 * g["neck02"], 0, 1) * body \
        * (1 - np.clip(g.get("ears", 0) + g.get("scalp", 0), 0, 1))
    fr = FL.Frame(c["joint-l-eye"], c["joint-r-eye"], c["joint-jaw"], c["joint-mouth"], c["joint-neck"])
    fr = FL.find_chin(V, face_w, fr)
    shz = None
    if (g["joint-l-shoulder"] > 0.5).any() and (g["joint-r-shoulder"] > 0.5).any():
        shz = float((V[g["joint-l-shoulder"] > 0.5, 2].mean() + V[g["joint-r-shoulder"] > 0.5, 2].mean()) / 2)
    m = PL.measure(V, g, float(fr.eyes[2]), float(fr.chin[2]), shoulder_z=shz)
    return {"measures": m, "check": [{"name": n, "value": v, "range": list(r), "ok": ok}
                                     for n, v, r, ok in PL.check(m, body_type)]}


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    body_type = argv[0] if argv else "balanced"
    obj = base_mesh()
    res = measure(obj, body_type) if obj else {"error": "no base mesh"}
    text = json.dumps(res, indent=1)
    if len(argv) > 1:
        Path(argv[1]).write_text(text)
    print("MEASURE=" + json.dumps(res))


if __name__ == "__main__":
    main()
