"""Blender script: build the MPFB mannequins in the relaxed pose and measure upper : lower body width.
upper = across the deltoids at shoulder height; lower = the widest point across hips and thighs (arms and
hands left out). Men should come out at mannequin_logic.UPPER_TO_LOWER (2 : 1) within 0.12.
Run: blender -b --python blender/tests/measure_mpfb_mannequin.py"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import bpy  # type: ignore  # noqa: E402
import numpy as np  # noqa: E402

import mannequin_logic as ML  # noqa: E402
import mannequin_mpfb as MQ  # noqa: E402

ARM = ("upperarm", "lowerarm", "hand", "thumb", "index", "middle", "ring", "pinky")


def measure(build, gender, height):
    rig, objs = MQ.build("m", height, gender, 25, 0, build)
    MQ.pose(rig, "relaxed")
    body = objs[0]
    for m in body.modifiers:  # the rig only: subsurf and the helper mask change the vertex count
        m.show_viewport = m.type == "ARMATURE"
    dg = bpy.context.evaluated_depsgraph_get()
    ev = body.evaluated_get(dg)
    me = ev.to_mesh()
    v = np.array([tuple(x.co) for x in me.vertices])
    ev.to_mesh_clear()
    names = {g.index: g.name for g in body.vertex_groups}
    arm = np.zeros(len(body.data.vertices), bool)
    visible = np.zeros(len(body.data.vertices), bool)
    for i, x in enumerate(body.data.vertices):
        w = {names[e.group]: e.weight for e in x.groups}
        visible[i] = w.get("body", 0) > 0.5
        deform = {k: val for k, val in w.items() if k.split("_")[0] in ARM or k in rig.data.bones}
        if deform:
            best = max(deform, key=deform.get)
            arm[i] = best.split("_")[0] in ARM
    if len(v) != len(arm):
        raise RuntimeError("vertex count mismatch")
    bones = rig.data.bones
    zs = (rig.matrix_world @ bones["upperarm_l"].head_local).z
    zt = (rig.matrix_world @ bones["thigh_l"].head_local).z
    band = visible & (v[:, 2] > zs - 0.06 * height) & (v[:, 2] < zs + 0.01 * height)
    upper = np.ptp(v[band, 0])
    low = visible & ~arm
    lower = max(np.ptp(v[low & (abs(v[:, 2] - z) < 0.006 * height), 0])
                for z in np.linspace(zt - 0.10 * height, zt + 0.06 * height, 16)
                if (low & (abs(v[:, 2] - z) < 0.006 * height)).sum() > 10)
    for o in objs + [rig]:
        bpy.data.objects.remove(o)
    return upper, lower


if __name__ == "__main__":
    fails = 0
    import os as _os
    only = _os.environ.get("BT_BUILDS")
    cases = [(b, "male", 1.85) for b in ("skinny", "slim", "lean", "average", "athletic", "muscular", "bulky", "heavy")]
    cases += [(b, "female", 1.66) for b in ("skinny", "slim", "lean", "average", "athletic", "muscular", "bulky", "heavy", "curvy")]
    for build, gender, h in [c for c in cases if not only or c[0] in only.split(",")]:
        upper, lower = measure(build, gender, h)
        ratio = upper / lower
        ok = gender != "male" or abs(ratio - ML.UPPER_TO_LOWER) <= 0.12
        fails += not ok
        print(f"MEASURE {build:9s} {gender:6s} upper {upper:.3f} m  lower {lower:.3f} m  = {ratio:.2f} : 1  {'ok' if ok else 'FAIL'}")
    print("MEASURE=" + ("ok" if not fails else "fail"))
