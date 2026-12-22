"""Does a character stay the same character in every pose? Measures its posed 3D body per shot pose:
height (standing), shoulder breadth, chest width and depth, upper-arm girth, and how far each strays
from the standing pose. A pose system that reshapes the body (a chest that swells or caves when an
arm goes up, arms that thin out) shows up here as drift.

blender --background <Character.blend> --python identity_check.py -- <out.json> [pose,pose,...]
"""
import ast
import json
import os
import sys

import bpy  # type: ignore
import numpy as np
from mathutils import Vector  # type: ignore

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import poses as PZ  # noqa: E402

DRIFT_LIMIT = 0.08   # 8 %: more than this between poses reads as a different body


def body_mesh(rig):
    ms = [o for o in PZ.deform_meshes(rig) if not any(k in o.name.lower() for k in PZ.SKIP_SMOOTH)]
    return max(ms, key=lambda o: len(o.data.vertices)) if ms else None


def posed(o, bones):
    """The posed mesh as evaluated (all modifiers on): positions in world space, and for each vertex
    its strongest bone group name (MPFB's helper groups ignored). Read from the evaluated mesh
    itself, so modifiers that drop or add vertices cannot misalign anything."""
    dg = bpy.context.evaluated_depsgraph_get()
    ev = o.evaluated_get(dg)
    me = ev.to_mesh()
    n = len(me.vertices)
    co = np.empty(n * 3, np.float32)
    me.vertices.foreach_get("co", co)
    names = {vg.index: vg.name for vg in o.vertex_groups if vg.name in bones}
    owner = []
    for v in me.vertices:
        gs = [g for g in v.groups if g.group in names and g.weight > 0.5]
        owner.append(names[max(gs, key=lambda x: x.weight).group] if gs else "")
    ev.to_mesh_clear()
    M = np.array(o.matrix_world, np.float32)
    return co.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3], np.array(owner)


def pick(owner, prefixes):
    return np.nonzero([bool(w) and w.startswith(prefixes) for w in owner])[0]


def measure(rig, body):
    P, owner = posed(body, rig.data.bones)
    chest_idx = pick(owner, ("spine01", "spine02", "spine03"))
    arm_idx = {s: pick(owner, ("upperarm01" + s, "upperarm02" + s)) for s in (".L", ".R")}
    bones = rig.pose.bones
    mw = rig.matrix_world
    sh = [mw @ bones["upperarm01" + s].head for s in (".L", ".R") if "upperarm01" + s in bones]
    out = {"shoulder_breadth": round((sh[0] - sh[1]).length, 4) if len(sh) == 2 else None}
    C = P[chest_idx]
    if len(C):
        # chest width / depth across the body's own axes (the rig's x and y)
        R = np.array(mw.to_3x3().normalized(), np.float32)
        L = C @ R            # world -> rig axes (rows are world vectors)
        out["chest_width"] = round(float(np.percentile(L[:, 0], 98) - np.percentile(L[:, 0], 2)), 4)
        out["chest_depth"] = round(float(np.percentile(L[:, 1], 98) - np.percentile(L[:, 1], 2)), 4)
    for s, idx in arm_idx.items():
        if not len(idx) or "upperarm01" + s not in bones:
            continue
        a = np.array(mw @ bones["upperarm01" + s].head, np.float32)
        b = np.array(mw @ bones["lowerarm01" + s].head, np.float32)
        ab = b - a
        t = np.clip(((P[idx] - a) @ ab) / float(ab @ ab), 0, 1)
        r = np.linalg.norm(P[idx] - (a + t[:, None] * ab), axis=1)
        out["arm_girth" + s] = round(float(np.median(r)) * 2, 4)
    return out


def main():
    args = sys.argv[sys.argv.index("--") + 1:]
    out_path = args[0]
    names = args[1].split(",") if len(args) > 1 else list(PZ.SHOT_POSES)
    rig = next(o for o in bpy.context.scene.objects if o.type == "ARMATURE")
    body = body_mesh(rig)
    saved = PZ.save_pose(rig)
    rows, info = {}, {}
    for n in names:
        PZ.restore_pose(rig, saved)
        PZ.apply_pose(rig, n)
        bpy.context.view_layer.update()
        rows[n] = measure(rig, body)
        info[n] = ast.literal_eval(rig.get("bt_last_pose", "{}"))
    P, _ = posed(body, rig.data.bones)
    base = rows.get("standing") or next(iter(rows.values()))
    drift = {}
    for n, r in rows.items():
        d = {k: round(abs(v - base[k]) / base[k], 3) for k, v in r.items() if v and base.get(k)}
        drift[n] = d
    # what a real body does is not drift: a bent elbow flexes the biceps (girth grows), and
    # shoulders lifted by the girdle sit a little closer together. Those are listed, not counted.
    expected = {}
    for n, d in drift.items():
        flex = (info.get(n) or {}).get("flex") or {}
        lift = max([g[0] for g in ((info.get(n) or {}).get("girdle") or {}).values() if g] or [0])
        for k in list(d):
            if (k.startswith("arm_girth") and flex.get(k[-2:], 0) > 0.1) or (k == "shoulder_breadth" and lift > 10):
                expected.setdefault(n, {})[k] = d[k]
    counted = [(v, n, k) for n, d in drift.items() for k, v in d.items() if k not in expected.get(n, {})]
    worst = max(counted) if counted else (0, "", "")
    res = {"character": rig.name, "height": round(float(P[:, 2].max() - P[:, 2].min()), 3),
           "poses": rows, "drift": drift, "expected_anatomy": expected,
           "worst_drift": {"pose": worst[1], "measure": worst[2], "share": worst[0]},
           "consistent": worst[0] <= DRIFT_LIMIT}
    with open(out_path, "w") as fh:
        json.dump(res, fh, indent=1)
    print("IDENTITY", json.dumps({k: res[k] for k in ("character", "height", "worst_drift", "consistent")}))


main()
