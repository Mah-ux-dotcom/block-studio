"""Measure the clay mannequins in Blender (needs bpy, so it is not part of the unittest run):

    blender -b --python blender/tests/measure_mannequin.py

For each build it poses the figure relaxed and measures the upper body (across the shoulders, deltoids
included) and the lower body (the widest point across the hips and thighs, arms left out). A man must
come out at mannequin_logic.UPPER_TO_LOWER (2 : 1) within 0.1; women are listed for information."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import bpy  # type: ignore  # noqa: E402
import numpy as np  # noqa: E402

import mannequin as MQ  # noqa: E402
import mannequin_logic as ML  # noqa: E402


def measure(build, gender, height):
    rig, objs = MQ.build("measure", height, gender, 25, 0, build)
    MQ.pose(rig, "relaxed")
    body = objs[0]
    dg = bpy.context.evaluated_depsgraph_get()
    me = body.evaluated_get(dg).to_mesh()
    v = np.array([tuple(x.co) for x in me.vertices])
    names = {vg.index: vg.name for vg in body.vertex_groups}
    arm = np.array([bool(x.groups) and names[max(x.groups, key=lambda e: e.weight).group].split(".")[0]
                    in ("upper_arm", "forearm", "hand") for x in body.data.vertices])
    bones, _ = ML.joints(height, gender, 25, build)
    zs, zh, top = bones["upper_arm.L"][1][2], bones["thigh.L"][1][2], bones["pelvis"][2][2]
    band = (v[:, 2] > zs - 0.05 * height) & (v[:, 2] < zs + 0.01 * height)
    upper = float(np.ptp(v[band, 0]))
    spans = []
    for z in np.linspace(zh - 0.08 * height, top, 14):
        sel = (~arm) & (abs(v[:, 2] - z) < 0.006 * height)
        if sel.sum() > 10:
            spans.append(np.ptp(v[sel, 0]))
    lower = float(max(spans))
    body.evaluated_get(dg).to_mesh_clear()
    for o in objs + [rig]:
        bpy.data.objects.remove(o)
    return upper, lower


failed = []
for build, gender, height in (("muscular", "male", 1.9), ("athletic", "male", 1.85), ("average", "male", 1.8),
                              ("curvy", "female", 1.68), ("average", "female", 1.65)):
    upper, lower = measure(build, gender, height)
    ratio = upper / lower
    ok = gender != "male" or abs(ratio - ML.UPPER_TO_LOWER) <= 0.1
    print(f"{build:9s} {gender:6s} upper {upper:.3f} m  lower {lower:.3f} m  = {ratio:.2f} : 1  {'ok' if ok else 'FAIL'}")
    if not ok:
        failed.append(build)
print("MEASURE=" + ("failed: " + ", ".join(failed) if failed else "ok"))
sys.exit(1 if failed else 0)
