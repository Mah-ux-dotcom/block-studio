"""Turn Blender actions on an R15 rig into Roblox animation clips (runs inside Blender).

blender --background --python roblox_export.py -- <export.json> <output_dir>

export.json:
  {"source": "",              # .blend with your own R15 rig and actions; empty = starter pack
   "clips": ["Walk"],         # optional: only these (action names, or starter clip names)
   "preview": true,           # starter pack: contact sheet of every clip
   "check": false}            # also write where Blender puts every body part (for tests)

Writes clips.json (joint transforms in Roblox's axes, one entry per clip), export-report.json
and, for the starter pack, starter-pack.blend: edit its actions and export that file again.

An animation is the change of each joint from the rig's rest pose, so any R15 proportions work.
The rig's own left/right and up decide the axes; which way it faces in Blender does not matter.
"""
from __future__ import annotations

import json
import math
import sys
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import bpy  # type: ignore
from mathutils import Euler, Matrix, Vector  # type: ignore

import anim_logic as A  # noqa: E402
import clip_logic as C  # noqa: E402


# ---------------------------------------------------------------- rig -> Roblox
def missing_bones(rig):
    return [b for b in C.R15_PARENTS if b not in rig.data.bones]


def find_rig():
    rigs = [o for o in bpy.data.objects if o.type == "ARMATURE"]
    if not rigs:
        raise ValueError("The file has no armature. Import or build an R15 rig first.")
    best = min(rigs, key=lambda o: len(missing_bones(o)))
    gone = missing_bones(best)
    if gone:
        raise ValueError(f"Armature '{best.name}' is not an R15 rig: missing bones {', '.join(gone[:6])}"
                         f"{' ...' if len(gone) > 6 else ''}. Bones must have Roblox's R15 part names.")
    return best


def snap(v):
    """Nearest armature axis, as a unit vector."""
    i = max(range(3), key=lambda k: abs(v[k]))
    out = Vector((0, 0, 0))
    out[i] = math.copysign(1.0, v[i])
    return out


class Converter:
    """Joint transforms of one rig in Roblox's axes (X right, Y up, Z back) and studs."""

    def __init__(self, rig):
        self.rig = rig
        self.rest = {b: rig.data.bones[b].matrix_local.copy() for b in C.R15_PARENTS}
        self.joint = {b: m.translation.copy() for b, m in self.rest.items()}
        j = self.joint
        up = snap(j["Head"] - j["LowerTorso"])
        right = snap(j["RightUpperArm"] - j["LeftUpperArm"])
        if abs(up.dot(right)) > 0.5:
            raise ValueError("Could not tell the rig's up and left/right apart from its rest pose.")
        self.basis = Matrix((right, up, right.cross(up))).to_4x4()
        self.back = self.basis.inverted()
        leg = (j["LeftUpperLeg"] - j["LeftFoot"]).length
        self.studs = (A.JOINTS["LeftUpperLeg"][2] - A.JOINTS["LeftFoot"][2]) / max(leg, 1e-6)

    def deltas(self):
        """Posed-from-rest transform of every part, in armature space."""
        pb = self.rig.pose.bones
        return {b: pb[b].matrix @ self.rest[b].inverted() for b in C.R15_PARENTS}

    def sample(self):
        """{part: (x, y, z, qx, qy, qz, qw)}: Pose.CFrame of every joint on the current frame."""
        d = self.deltas()
        root = Matrix.Identity(4)
        if "HumanoidRootPart" in self.rig.pose.bones:
            root = self.rig.pose.bones["HumanoidRootPart"].matrix @ self.rig.data.bones["HumanoidRootPart"].matrix_local.inverted()
        out = {}
        for b, parent in C.R15_PARENTS.items():
            rel = d.get(parent, root).inverted() @ d[b]
            m = self.basis @ Matrix.Translation(-self.joint[b]) @ rel @ Matrix.Translation(self.joint[b]) @ self.back
            loc, q, _ = m.decompose()
            loc = loc * self.studs
            out[b] = (loc.x, loc.y, loc.z, q.x, q.y, q.z, q.w)
        return out


# ---------------------------------------------------------------- actions
def assign(rig, action):
    ad = rig.animation_data or rig.animation_data_create()
    ad.use_nla = False
    ad.action = action
    slots = getattr(ad, "action_suitable_slots", None)
    if slots and ad.action_slot is None:
        ad.action_slot = slots[0]
    for pb in rig.pose.bones:  # channels the action doesn't key must not keep the last clip's pose
        pb.matrix_basis = Matrix.Identity(4)


def curves_of(action):
    try:
        return list(action.fcurves)
    except AttributeError:  # Blender 5: layered actions
        return [fc for layer in action.layers for strip in layer.strips for bag in strip.channelbags for fc in bag.fcurves]


def pose_actions(rig):
    """Actions that move this rig's R15 bones."""
    out = []
    for act in bpy.data.actions:
        if any(f'pose.bones["{b}"]' in fc.data_path for fc in curves_of(act) for b in C.R15_PARENTS):
            out.append(act)
    return sorted(out, key=lambda a: a.name)


def starter_pack(names):
    """The blocky avatar with one editable action per starter clip."""
    import roblox_animation as R
    import scene_builder as SB
    SB.reset()
    bpy.context.scene.render.fps = C.FPS
    rig, face = R.build_avatar("Avatar", A.avatar_look({"clothing": ["blue hoodie", "grey trousers"]}), 0)
    face.node_tree.nodes["Smile"].outputs[0].default_value = 0.85
    rest = {b: rig.data.bones[b].matrix_local.to_3x3() for b in C.R15_PARENTS}
    for name in names:
        seconds, loop, priority, pose, markers = C.STARTER_CLIPS[name]
        act = bpy.data.actions.new(name)
        act.use_fake_user = True
        frames = int(round(seconds * C.FPS))
        assign(rig, act)
        for f in range(frames + 1):
            p = pose(f / frames)
            for b in C.R15_PARENTS:
                turn = Euler([math.radians(x) for x in p.get(b, (0, 0, 0))]).to_matrix()
                pb = rig.pose.bones[b]
                pb.rotation_euler = (rest[b].inverted() @ turn @ rest[b]).to_euler("XYZ")
                pb.keyframe_insert("rotation_euler", frame=f)
            hips = rig.pose.bones["LowerTorso"]
            hips.location = rest["LowerTorso"].inverted() @ (Vector(p.get("root", (0, 0, 0))) * A.STUD)
            hips.keyframe_insert("location", frame=f)
        act.use_frame_range = True
        act.frame_start, act.frame_end = 0, frames
        act.use_cyclic = loop
        act["priority"] = priority
        for marker, at in markers.items():
            act.pose_markers.new(marker).frame = int(round(at * C.FPS))
    return rig


def export_clip(rig, conv, action, fps, check):
    scene = bpy.context.scene
    assign(rig, action)
    start, end = (int(round(x)) for x in action.frame_range)
    if end <= start:
        raise ValueError(f"Action '{action.name}' has a single frame.")
    if (end - start) / fps > 60:
        raise ValueError(f"Action '{action.name}' is longer than 60 seconds.")
    poses, seen = [], []
    for f in range(start, end + 1):
        scene.frame_set(f)
        poses.append(conv.sample())
        if check:
            d = conv.deltas()
            parts = {}
            for b, offset in ((b, A.PARTS[b][2]) for b in C.R15_PARENTS):
                centre = (Vector(A.JOINTS[b]) + Vector(offset)) * A.STUD
                parts[b] = list(conv.basis @ (d[b] @ centre) * conv.studs)
            seen.append({"t": (f - start) / fps, "parts": parts})
    markers = {}
    for m in action.pose_markers:
        if start <= m.frame <= end:
            markers.setdefault(m.frame - start, []).append(m.name)
    priority = str(action.get("priority", "")) or C.guess_priority(action.name)
    if priority not in C.PRIORITIES:
        raise ValueError(f"Action '{action.name}' has priority '{priority}'. Use one of: {', '.join(C.PRIORITIES)}.")
    keys = [{"t": round(i / fps, 5), **({"markers": markers[i]} if i in markers else {}),
             "poses": {b: [round(x, 5) + 0.0 for x in v] for b, v in poses[i].items()}}
            for i in C.reduce_keys(poses, markers)]
    clip = {"name": action.name, "loop": bool(action.use_cyclic), "priority": priority,
            "length": round((end - start) / fps, 5), "frames": end - start + 1, "keys": keys}
    return clip, seen


# ---------------------------------------------------------------- preview
def contact_sheet(rig, clips, out, columns=6, size=(150, 200)):
    """One row per clip, rendered with Cycles (works without a GPU)."""
    import numpy as np
    import roblox_animation as R
    scene = bpy.context.scene
    R.choose_engine(scene, "cycles", "draft")
    scene.render.resolution_x, scene.render.resolution_y = size
    scene.render.image_settings.file_format = "PNG"
    world = scene.world or bpy.data.worlds.new("Preview")
    scene.world = world
    world.use_nodes = True
    bg = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs[0].default_value, bg.inputs[1].default_value = (0.75, 0.82, 0.9, 1), 0.7
    sun = bpy.data.objects.new("PreviewSun", bpy.data.lights.new("PreviewSun", "SUN"))
    sun.data.energy = 3
    sun.rotation_euler = (math.radians(45), 0, math.radians(35))
    cam = bpy.data.objects.new("PreviewCam", bpy.data.cameras.new("PreviewCam"))
    ground = bpy.data.objects.new("PreviewGround", bpy.data.meshes.new("PreviewGround"))
    ground.data.from_pydata([(-9, -9, 0), (9, -9, 0), (9, 9, 0), (-9, 9, 0)], [], [(0, 1, 2, 3)])
    for o in (sun, cam, ground):
        scene.collection.objects.link(o)
    target = Vector((0, 0, 0.93))
    cam.location = target + Vector((3.2, -3.4, 0.6))
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = 50
    scene.camera = cam
    w, h = size
    sheet = np.ones((h * len(clips), w * columns, 4), dtype=np.float32)
    tile = out / "tile.png"
    for r, clip in enumerate(clips):
        action = bpy.data.actions[clip["name"]]
        assign(rig, action)
        start, end = action.frame_range
        for c in range(columns):
            scene.frame_set(int(round(start + (end - start) * c / (columns if clip["loop"] else columns - 1))))
            scene.render.filepath = str(tile)
            bpy.ops.render.render(write_still=True)
            img = bpy.data.images.load(str(tile))
            px = np.empty(w * h * 4, dtype=np.float32)
            img.pixels.foreach_get(px)
            bpy.data.images.remove(img)
            row = len(clips) - 1 - r  # Blender images start at the bottom
            sheet[row * h:(row + 1) * h, c * w:(c + 1) * w] = px.reshape(h, w, 4)
    tile.unlink()
    img = bpy.data.images.new("Sheet", w * columns, h * len(clips))
    img.pixels.foreach_set(sheet.ravel())
    img.filepath_raw = str(out / "preview.png")
    img.file_format = "PNG"
    img.save()
    return str(out / "preview.png")


def main():
    args = sys.argv[sys.argv.index("--") + 1:]
    cfg = json.loads(Path(args[0]).read_text(encoding="utf8"))
    out = Path(args[1])
    out.mkdir(parents=True, exist_ok=True)
    report = {"status": "running", "errors": [], "warnings": []}
    try:
        wanted = [str(c) for c in cfg.get("clips") or []]
        source = str(cfg.get("source") or "")
        if source:
            bpy.ops.wm.open_mainfile(filepath=source)
            rig = find_rig()
            actions = pose_actions(rig)
        else:
            rig = starter_pack([n for n in C.STARTER_CLIPS if not wanted or n in wanted])
            actions = pose_actions(rig)
        have = [a.name for a in actions]
        unknown = [n for n in wanted if n not in (have if source else C.STARTER_CLIPS)]
        if unknown:
            raise ValueError(f"No clip named {', '.join(unknown)}. Available: {', '.join(have if source else C.STARTER_CLIPS) or 'none'}.")
        actions = [a for a in actions if not wanted or a.name in wanted]
        if not actions:
            raise ValueError("The file has no actions that move the rig's R15 bones.")
        scene = bpy.context.scene
        fps = scene.render.fps / scene.render.fps_base
        conv = Converter(rig)
        clips, check = [], {}
        for act in actions:
            clip, seen = export_clip(rig, conv, act, fps, cfg.get("check"))
            clips.append(clip)
            check[act.name] = seen
            if any(fc.data_path in ("location", "rotation_euler", "rotation_quaternion") for fc in curves_of(act)):
                report["warnings"].append(f"{act.name}: movement of the whole rig object is not exported; in a game the "
                                          "character is moved by its Humanoid. Key the LowerTorso bone for body motion.")
        (out / "clips.json").write_text(json.dumps({"fps": fps, "clips": clips}), encoding="utf8")
        if cfg.get("check"):
            (out / "check.json").write_text(json.dumps(check), encoding="utf8")
        if not source:
            assign(rig, actions[0])
            bpy.ops.wm.save_as_mainfile(filepath=str(out / "starter-pack.blend"), copy=True)
            report["blend"] = str(out / "starter-pack.blend")
            if cfg.get("preview", True):
                report["preview"] = contact_sheet(rig, clips, out)
        report.update({"status": "succeeded", "rig": rig.name,
                       "clips": [{k: v for k, v in c.items() if k != "keys"} | {"keys": len(c["keys"])} for c in clips]})
    except Exception as exc:
        report["status"] = "failed"
        report["errors"].append(f"{type(exc).__name__}: {exc}")
        report["traceback"] = traceback.format_exc()[-3000:]
    (out / "export-report.json").write_text(json.dumps(report, indent=2), encoding="utf8")
    print("EXPORT_STATUS=" + report["status"])


if __name__ == "__main__":
    main()
