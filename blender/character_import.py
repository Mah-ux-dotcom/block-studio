"""Ready-made characters from a library, used as they are (runs inside Blender).

The main way to get a character: one already built, by an artist or a tool, kept in a library. That
is the bases folder (<data>/characters/bases), a Blender asset library (a .blend whose collections or
objects are marked as assets: the Human Base Meshes bundle, a studio's own cast), or a file anywhere
(.blend, .glb/.gltf, .fbx, .obj, .dae, .usd*). The model's own mesh, materials and skeleton are kept;
nothing is sculpted. It is only made to fit the pipeline:

- one character: the armature with the meshes it moves (stray lights, cameras, floors, props dropped);
- standing on the floor, centred, facing -Y, at the spec's height when one is given;
- its bones given MPFB's names by what they are (rig_logic.roles), so shot poses, the drawn anatomy
  lines and head framing work on it; a mesh with no skeleton gets one (rig_logic.template_bones) with
  automatic skin weights;
- arms brought down from a T- or A-pose into a relaxed stance (the shot poses start from there).

It is saved the way an MPFB build is (exports/<Name>.blend and the stage report), so scenes, panels and
model sheets take it the same way, and a line-art model sheet is rendered for review.

A file or library entry is named as "<path>" or "<path.blend>#<asset name>".
"""
from __future__ import annotations

import json
import math
import os
import runpy
import sys
import time
import traceback
from pathlib import Path

import bpy  # type: ignore
import numpy as np
from mathutils import Matrix, Vector  # type: ignore

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import rig_logic as RL  # noqa: E402

MODEL_EXT = (".blend", ".glb", ".gltf", ".fbx", ".obj", ".dae", ".usd", ".usda", ".usdc", ".usdz")


class Stage:
    def __init__(self, report, name):
        self.report, self.name = report, name
        self.entry = {"name": name, "status": "running", "details": {}, "missing": []}

    def __enter__(self):
        self.t0 = time.time()
        self.report["stages"].append(self.entry)
        return self.entry

    def __exit__(self, exc_type, exc, tb):
        self.entry["seconds"] = round(time.time() - self.t0, 2)
        if exc is not None:
            self.entry["status"] = "failed"
            self.entry["error"] = f"{exc_type.__name__}: {exc}"
            self.entry["traceback"] = traceback.format_exc()[-3000:]
            return True
        if self.entry["status"] == "running":
            self.entry["status"] = "partial" if self.entry["missing"] else "succeeded"
        return False


def split_source(source):
    """("path", "asset name" or None) from "path" or "path.blend#Asset"."""
    s = str(source)
    if "#" in s and s.split("#", 1)[0].lower().endswith(".blend"):
        p, a = s.split("#", 1)
        return p, (a or None)
    return s, None


def resolve_file(path):
    """A model file from a file, or the largest model inside a folder (a downloaded pack)."""
    if os.path.isdir(path):
        found = []
        for root, _d, files in os.walk(path):
            for f in files:
                if f.lower().endswith(MODEL_EXT):
                    found.append(os.path.join(root, f))
        if not found:
            raise RuntimeError(f"no model file in {path}")
        # prefer a .blend, then glb/fbx; the biggest of the kind (packs often add small props)
        rank = {".blend": 0, ".glb": 1, ".gltf": 1, ".fbx": 2}
        found.sort(key=lambda f: (rank.get(os.path.splitext(f)[1].lower(), 3), -os.path.getsize(f)))
        return found[0]
    if not os.path.exists(path):
        raise RuntimeError(f"no file at {path}")
    return path


def import_file(path, asset=None):
    """Import a model into the empty scene. Returns the new objects."""
    before = set(bpy.data.objects)
    ext = os.path.splitext(path)[1].lower()
    if ext == ".blend":
        with bpy.data.libraries.load(path, link=False, assets_only=asset is None and _has_assets(path)) as (src, dst):
            if asset:
                if asset in src.collections:
                    dst.collections = [asset]
                elif asset in src.objects:
                    dst.objects = [asset]
                else:
                    raise RuntimeError(f"no asset named '{asset}' in {os.path.basename(path)}")
            elif src.collections:
                dst.collections = list(src.collections)
            else:
                dst.objects = list(src.objects)
        for c in [c for c in (dst.collections or []) if c is not None]:
            if not c.users or c.name not in bpy.context.scene.collection.children:
                bpy.context.scene.collection.children.link(c)
        for o in [o for o in (dst.objects or []) if o is not None]:
            bpy.context.scene.collection.objects.link(o)
        if not asset and dst.collections:
            # several collections: keep the one holding an armature (the character), else all
            cols = [c for c in dst.collections if c is not None]
            with_rig = [c for c in cols if any(o.type == "ARMATURE" for o in c.all_objects)]
            for c in cols:
                if with_rig and c not in with_rig[:1]:
                    bpy.context.scene.collection.children.unlink(c)
    elif ext in (".glb", ".gltf"):
        bpy.ops.import_scene.gltf(filepath=path)
    elif ext == ".fbx":
        bpy.ops.import_scene.fbx(filepath=path, automatic_bone_orientation=True)
    elif ext == ".obj":
        bpy.ops.wm.obj_import(filepath=path)
    elif ext == ".dae":
        bpy.ops.wm.collada_import(filepath=path)
    elif ext in (".usd", ".usda", ".usdc", ".usdz"):
        bpy.ops.wm.usd_import(filepath=path)
    else:
        raise RuntimeError(f"unsupported model type {ext}")
    bpy.context.view_layer.update()
    return [o for o in bpy.data.objects if o not in before and o.name in bpy.context.scene.objects]


def _has_assets(path):
    try:
        with bpy.data.libraries.load(path, assets_only=True) as (src, _dst):
            return bool(src.collections or src.objects)
    except Exception:
        return False


def pick_character(objs):
    """(armature or None, meshes): the character among the imported objects."""
    rigs = [o for o in objs if o.type == "ARMATURE"]

    def moved_by(rig):
        out = []
        for o in objs:
            if o.type != "MESH":
                continue
            if o.parent == rig or any(m.type == "ARMATURE" and m.object == rig for m in o.modifiers):
                out.append(o)
        return out
    if rigs:
        rig = max(rigs, key=lambda r: (len(moved_by(r)), sum(len(m.data.vertices) for m in moved_by(r))))
        meshes = moved_by(rig)
        if meshes:
            return rig, meshes
    meshes = [o for o in objs if o.type == "MESH" and len(o.data.vertices) > 50]
    if not meshes:
        raise RuntimeError("the file holds no mesh")
    # an unrigged model: the biggest mesh and those overlapping it (clothes, hair, eyes)
    big = max(meshes, key=lambda m: len(m.data.vertices))
    bb = _bounds([big])
    keep = [m for m in meshes if _overlap(_bounds([m]), bb)]
    return None, keep


def _bounds(objs):
    pts = []
    for o in objs:
        pts += [o.matrix_world @ Vector(c) for c in o.bound_box]
    a = np.array([[p.x, p.y, p.z] for p in pts])
    return a.min(0), a.max(0)


def _overlap(a, b):
    return bool(np.all(a[0] <= b[1]) and np.all(b[0] <= a[1]))


def _select(objs, active=None):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = active or objs[0]


def bake_transforms(rig, meshes):
    """Every object's transform put into its data (identity objects), so bone and mesh positions are
    world positions. Meshes keep their armature modifier."""
    objs = ([rig] if rig else []) + meshes
    for o in meshes:
        if o.parent is not None:
            mw = o.matrix_world.copy()
            o.parent = None
            o.matrix_world = mw
    if rig is not None and rig.parent is not None:
        mw = rig.matrix_world.copy()
        rig.parent = None
        rig.matrix_world = mw
    for o in objs:
        if o.data.users > 1:
            o.data = o.data.copy()
    _select(objs, rig or meshes[0])
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    if rig is not None:
        for m in meshes:
            m.parent = rig
            m.matrix_parent_inverse = Matrix.Identity(4)


def mesh_points(meshes):
    dg = bpy.context.evaluated_depsgraph_get()
    pts = []
    for o in meshes:
        ev = o.evaluated_get(dg)
        me = ev.to_mesh()
        a = np.empty(len(me.vertices) * 3)
        me.vertices.foreach_get("co", a)
        a = a.reshape(-1, 3)
        mw = np.array(ev.matrix_world)
        pts.append(a @ mw[:3, :3].T + mw[:3, 3])
        ev.to_mesh_clear()
    return np.concatenate(pts) if pts else np.zeros((0, 3))


def transform_all(rig, meshes, M):
    """Apply a world matrix to the character (and bake it in)."""
    for o in ([rig] if rig else []) + meshes:
        if o.parent is None:
            o.matrix_world = M @ o.matrix_world
    bpy.context.view_layer.update()
    bake_transforms(rig, meshes)


def bone_table(rig):
    return [{"name": b.name, "parent": b.parent.name if b.parent else None,
             "head": tuple(rig.matrix_world @ b.head_local), "tail": tuple(rig.matrix_world @ b.tail_local)}
            for b in rig.data.bones]


def facing_turn(rig, meshes, height):
    """Degrees about Z that turn the character to face -Y: from its feet (toes point forward), else
    from its face (the nose is the front-most point of the head)."""
    if rig is not None:
        roles, _ = RL.roles(bone_table(rig), height)
        feet = [n for n, r in roles.items() if r.startswith("foot")]
        if feet:
            def toe(n):   # where the foot's child starts (imported tails are guesses), else its tail
                b = rig.data.bones[n]
                return (b.children[0].head_local if b.children else b.tail_local) - b.head_local
            d = sum((toe(n) for n in feet), Vector())
            d.z = 0
            if d.length > 1e-6:
                return math.degrees(math.atan2(d.x, -d.y))
    # no skeleton: the feet. Toes reach forward of the ankles, so the floor-level points sit in front
    # of the ankle-height points
    P = mesh_points(meshes)
    y = RL.toe_direction(P)
    if y is not None and y > 0:
        return 180.0
    return 0.0


def rename_bones(rig, meshes, roles):
    """Give the bones their MPFB names (vertex groups follow) and keep the original names on the rig."""
    taken = set(b.name for b in rig.data.bones)
    renamed = {}
    for old, new in roles.items():
        if old == new or old not in rig.data.bones:
            continue
        if new in taken and new not in roles:
            # an unrelated bone already has the name: move it aside first
            rig.data.bones[new].name = new + "_orig"
        rig.data.bones[old].name = new
        renamed[old] = new
        taken.add(new)
        for m in meshes:
            vg = m.vertex_groups.get(old)
            if vg is not None and m.vertex_groups.get(new) is None:
                vg.name = new
    rig["bt_bone_names"] = json.dumps(renamed)
    return renamed


def smooth_weights(m, iterations=6, keep=0.5):
    """Even out automatic skin weights: Blender's automatic weights on a dense sculpt change abruptly
    between neighbouring vertices (the armpit tears, the shoulder dents when an arm goes up). Each
    pass mixes every vertex's weights with its neighbours', then each vertex's weights sum to 1."""
    import numpy as np
    me = m.data
    n, G = len(me.vertices), len(m.vertex_groups)
    if not n or not G:
        return 0
    W = np.zeros((n, G), np.float32)
    for v in me.vertices:
        for g in v.groups:
            W[v.index, g.group] = g.weight
    E = np.zeros(len(me.edges) * 2, np.int64)
    me.edges.foreach_get("vertices", E)
    E = E.reshape(-1, 2)
    deg = np.bincount(E.ravel(), minlength=n).astype(np.float32)
    deg[deg == 0] = 1
    for _ in range(iterations):
        S = np.zeros_like(W)
        np.add.at(S, E[:, 0], W[E[:, 1]])
        np.add.at(S, E[:, 1], W[E[:, 0]])
        W = keep * W + (1 - keep) * S / deg[:, None]
    tot = W.sum(1, keepdims=True)
    W = np.where(tot > 1e-6, W / np.maximum(tot, 1e-6), W)
    for gi, vg in enumerate(m.vertex_groups):
        col = W[:, gi]
        on = np.nonzero(col > 0.002)[0]
        off = np.nonzero(col <= 0.002)[0]
        if len(off):
            vg.remove(off.tolist())
        for vi in on.tolist():
            vg.add([vi], float(col[vi]), "REPLACE")
    return iterations


def limit_arm_weights(m, rig):
    """Arms never move the middle of the body: automatic weights on a broad chest often hand the
    pecs, traps and neck to the arms, and raising an arm then lifts half the chest like a lid.
    Arm weights are taken off vertices nearer the middle than 3/4 of the shoulder joint's reach."""
    inv = m.matrix_world.inverted() @ rig.matrix_world
    sh = {s: (inv @ rig.data.bones["upperarm01" + s].head_local).x for s in (".L", ".R")
          if "upperarm01" + s in rig.data.bones}
    arm_keys = ("clavicle", "upperarm", "lowerarm", "wrist")
    groups = {vg.index: vg for vg in m.vertex_groups if vg.name.startswith(arm_keys)}
    cut = 0
    for v in m.data.vertices:
        for g in v.groups:
            vg = groups.get(g.group)
            if vg is None:
                continue
            side = ".L" if vg.name.endswith(".L") else ".R"
            limit = 0.75 * abs(sh.get(side, 0.0))
            if vg.name.startswith("clavicle"):
                limit *= 0.4
            if abs(v.co.x) < limit:
                vg.remove([v.index])
                cut += 1
    return cut


def auto_rig(meshes, name):
    """A skeleton for a mesh with none (template joints, automatic weights)."""
    P = mesh_points(meshes)
    J = RL.template_joints(P)
    arm = bpy.data.armatures.new(name + ".rig")
    rig = bpy.data.objects.new(name + ".rig", arm)
    bpy.context.scene.collection.objects.link(rig)
    _select([rig], rig)
    bpy.ops.object.mode_set(mode="EDIT")
    made = {}
    for bname, head, tail, parent in RL.template_bones(J):
        eb = arm.edit_bones.new(bname)
        eb.head, eb.tail = Vector(head), Vector(tail)
        if parent:
            eb.parent = made[parent]
        made[bname] = eb
    bpy.ops.object.mode_set(mode="OBJECT")
    weights = "automatic"
    for m in meshes:
        _select([m, rig], rig)
        try:
            bpy.ops.object.parent_set(type="ARMATURE_AUTO")
            ok = any(len(v.groups) for v in m.data.vertices[: min(500, len(m.data.vertices))])
        except Exception:
            ok = False
        if not ok:
            weights = "envelope (automatic weights failed: the mesh may have holes or loose parts)"
            for vg in list(m.vertex_groups):
                m.vertex_groups.remove(vg)
            _select([m, rig], rig)
            bpy.ops.object.parent_set(type="ARMATURE_ENVELOPE")
        limit_arm_weights(m, rig)
        smooth_weights(m)
    return rig, {"joints": {k: [round(float(c), 3) for c in v] for k, v in J.items() if not k.startswith("_")},
                 "weights": weights}


def relax_arms(rig):
    """Bring the upper arms down to a relaxed stance (pose, not rest: the build's own pose)."""
    done = {}
    for s in (".L", ".R"):
        pb = rig.pose.bones.get("upperarm01" + s)
        if pb is None:
            continue
        b = pb.bone
        cur = ((b.children[0].head_local if b.children else b.tail_local) - b.head_local).normalized()
        want = Vector(RL.relaxed_arm(s))
        angle = math.degrees(cur.angle(want))
        if angle < 8:
            continue
        rot = cur.rotation_difference(want)               # in armature space
        M = b.matrix_local.to_3x3()
        local = M.inverted() @ rot.to_matrix() @ M       # to the bone's own space
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = local.to_quaternion()
        done[s] = round(angle, 1)
        # the forearm hangs with it, with a slight bend
        lo = rig.pose.bones.get("lowerarm01" + s)
        if lo is not None:
            lo.rotation_mode = "QUATERNION"
    bpy.context.view_layer.update()
    return done


def give_materials(meshes, colour=(0.62, 0.45, 0.36, 1.0)):
    """A plain skin material for meshes with none (scans and sculpts often come bare): the comic
    passes (flat colour, character masks) swap materials per render, and a bare mesh would render
    from the world's light alone, noisy, and its outline would be traced from that noise."""
    made = []
    for m in meshes:
        if any(sl.material for sl in m.material_slots):
            continue
        mat = bpy.data.materials.get("BT_Skin") or bpy.data.materials.new("BT_Skin")
        mat.use_nodes = True
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        if bsdf is not None:
            bsdf.inputs["Base Color"].default_value = colour
            bsdf.inputs["Roughness"].default_value = 0.6
        mat.diffuse_color = colour
        m.data.materials.append(mat)
        made.append(m.name)
    return made


def ground_and_centre(rig, meshes):
    P = mesh_points(meshes)
    c = np.array([(P[:, 0].min() + P[:, 0].max()) / 2, (P[:, 1].min() + P[:, 1].max()) / 2, P[:, 2].min()])
    transform_all(rig, meshes, Matrix.Translation(Vector((-c[0], -c[1], -c[2]))))
    P = mesh_points(meshes)
    return float(P[:, 2].max() - P[:, 2].min())


def build(spec, output_dir, options=None):
    options = options or {}
    out = Path(output_dir)
    (out / "renders").mkdir(parents=True, exist_ok=True)
    (out / "exports").mkdir(parents=True, exist_ok=True)
    name = str(spec.get("name") or "character").replace(" ", "_") or "character"
    base = spec.get("base")
    if isinstance(base, str):
        base = {"file": base}
    report = {"version": 2, "mode": "import", "character_id": spec.get("id"), "name": spec.get("name"),
              "blender_version": bpy.app.version_string, "stages": [], "outputs": {"renders": {}, "exports": {}}}
    rig = None
    meshes = []
    with Stage(report, "import") as st:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        path, asset = split_source(base.get("file"))
        path = resolve_file(path)
        objs = import_file(path, asset)
        rig, meshes = pick_character(objs)
        if rig is not None:
            # the bind pose, not an animation's first frame (glTF and FBX files often carry a walk cycle)
            rig.animation_data_clear()
            for pb in rig.pose.bones:
                pb.location = (0, 0, 0)
                pb.rotation_quaternion = (1, 0, 0, 0)
                pb.rotation_euler = (0, 0, 0)
                pb.scale = (1, 1, 1)
        for m in meshes:
            if m.data.shape_keys is not None:
                m.animation_data_clear()
        # world transforms into the data while the parents (often a Y-up empty) are still there
        bake_transforms(rig, meshes)
        keep = set(meshes) | ({rig} if rig else set())
        dropped = [o.name for o in objs if o not in keep]
        for o in objs:
            if o not in keep:
                bpy.data.objects.remove(o, do_unlink=True)
        for m in meshes:
            m.hide_render = m.hide_viewport = False
            m.hide_set(False)
        bare = give_materials(meshes)
        st["details"] = {"file": os.path.basename(path), "asset": asset, "rig": rig.name if rig else None,
                         "meshes": [m.name for m in meshes], "dropped": dropped,
                         "given_skin_material": bare}
    if not meshes:
        report["status"] = "failed"
        return report

    with Stage(report, "fit") as st:
        P = mesh_points(meshes)
        ext = P.max(0) - P.min(0)
        if ext[1] > 1.5 * ext[2] and ext[1] >= ext[0] * 0.8:
            # lying along Y: a Y-up file read without its up axis
            transform_all(rig, meshes, Matrix.Rotation(math.radians(90), 4, "X"))
            st["details"]["stood_up"] = True
        h = ground_and_centre(rig, meshes)
        turn = base.get("turn")
        turn = float(turn) if turn is not None else facing_turn(rig, meshes, h)
        if abs(turn) > 1:
            transform_all(rig, meshes, Matrix.Rotation(math.radians(-turn), 4, "Z"))
            h = ground_and_centre(rig, meshes)
        want = spec.get("height")
        try:
            want = float(want) if want else None
        except (TypeError, ValueError):
            want = None
        if want and want > 0.3 and h > 0:
            transform_all(rig, meshes, Matrix.Scale(want / h, 4))
            h = ground_and_centre(rig, meshes)
        st["details"].update({"height_m": round(h, 3), "turned_degrees": round(turn, 1), "scaled_to": want})

    with Stage(report, "skeleton") as st:
        if rig is None:
            rig, info = auto_rig(meshes, name)
            st["details"] = {"made": True, **info}
            st["missing"].append("The model had no skeleton: one was made (check the shoulders and hips "
                                 "in a posed shot).")
            roles = {b.name: b.name for b in rig.data.bones}
        else:
            roles, info = RL.roles(bone_table(rig), h)
            renamed = rename_bones(rig, meshes, roles)
            st["details"] = {"made": False, "bones": len(rig.data.bones), "renamed": len(renamed), **info}
            if not info.get("complete"):
                st["missing"].append("Not every limb was recognised: shot poses may leave some limbs as built.")
        rig.name = name + ".rig"
        rig["bt_muscle"] = float(spec.get("muscle", 0.5) or 0.5)
        rig["bt_gender"] = "female" if spec.get("gender") == "female" else "male"
        rig["bt_source"] = str(base.get("file"))

    with Stage(report, "pose") as st:
        if options.get("pose", "relaxed") == "relaxed":
            st["details"] = {"arms_lowered_degrees": relax_arms(rig)}
        else:
            st["status"] = "skipped"

    with Stage(report, "exports") as st:
        path = str(out / "exports" / (name + ".blend"))
        bpy.ops.wm.save_as_mainfile(filepath=path, copy=True)
        report["outputs"]["exports"]["blend"] = path
        for fmt in options.get("exports", ["blend", "glb"]):
            if fmt == "glb":
                _select([rig] + meshes, rig)
                p = str(out / "exports" / (name + ".glb"))
                bpy.ops.export_scene.gltf(filepath=p, export_format="GLB", use_selection=True)
                report["outputs"]["exports"]["glb"] = p
        st["details"] = {"objects": [rig.name] + [m.name for m in meshes]}

    with Stage(report, "model_sheet") as st:
        # the line-art model sheet (front, 3/4, side, head, torso) for review
        prefix = str(out / "renders" / name)
        argv = sys.argv
        try:
            sys.argv = ["blender", "--", prefix]
            runpy.run_path(os.path.join(HERE, "ink_sheet.py"), run_name="__main__")
        finally:
            sys.argv = argv
        for f in sorted(os.listdir(out / "renders")):
            if f.startswith(name + "-") and f.endswith(".png"):
                report["outputs"]["renders"][f[len(name) + 1:-4]] = str(out / "renders" / f)
    statuses = [s["status"] for s in report["stages"]]
    report["status"] = "failed" if "failed" in statuses[:4] else ("partial" if "partial" in statuses or
                                                                  "failed" in statuses else "succeeded")
    return report
