"""Acting for one shot: expression, gaze, head angle and body pose (runs inside Blender).

The build file holds a neutral character. Here the face is moulded with MPFB's own face units
(whole-face muscle groups, each side separately where wanted), brows and lashes are carried along,
the eyes turn, and the body is posed bone by bone. Everything can be undone, so one character can act
differently in every shot of a scene. The catalogue is src/lib/characters/acting.json.
"""
from __future__ import annotations

import gzip
import json
import math
import os
from pathlib import Path

import bpy  # type: ignore
import numpy as np
from mathutils import Matrix, Vector  # type: ignore
from mathutils.kdtree import KDTree  # type: ignore

CATALOGUE = json.loads((Path(__file__).resolve().parent.parent / "src" / "lib" / "characters" / "acting.json").read_text(encoding="utf8"))
KEY = "BT_Expression"
SPINE = ("spine05", "spine04", "spine03", "spine02", "spine01")
NECK = ("neck01", "neck02", "neck03", "head")


def unit_files(units):
    """{'eyebrows-down': w} -> [(MPFB unit file, w)]; paired units exist once per side."""
    out = []
    for name, w in (units or {}).items():
        part, _, rest = name.partition("-")
        if part in ("eyebrows", "eye") or name in ("nose-dilatation", "nose-elevation"):
            out += [(f"{part}-{side}-{rest}", float(w)) for side in ("left", "right")]
        else:
            out.append((name, float(w)))
    return out


def merged(expression, override=None):
    """Catalogue entry (or {}) with a shot's own units on top."""
    base = dict(CATALOGUE["expressions"].get(expression or "", {}))
    return {**base, **{k: v for k, v in (override or {}).items() if v is not None}}


def _targets_root():
    for key in ("bl_ext.user_default.mpfb", "bl_ext.blender_org.mpfb", "mpfb"):
        try:
            mod = __import__(key + ".services.locationservice", fromlist=["LocationService"])
            return mod.LocationService.get_mpfb_data("targets")
        except Exception:
            continue
    return None


def _read_unit(root, name, count):
    path = os.path.join(root, "expression", "units", "caucasian", name + ".target.gz")
    if not os.path.exists(path):
        return None
    off = np.zeros((count, 3), dtype=np.float32)
    with gzip.open(path, "rt") as fh:
        for line in fh:
            p = line.split()
            if len(p) == 4 and not line.startswith("#") and int(p[0]) < count:
                x, y, z = float(p[1]), float(p[2]), float(p[3])
                off[int(p[0])] = (x, -z, y)  # MakeHuman is Y-up
    return off


def _coords(data):
    buf = np.empty(len(data) * 3, dtype=np.float32)
    data.foreach_get("co", buf)
    return buf.reshape(-1, 3)


class Actor:
    """One placed character. rig: armature; objs: everything that belongs to them."""

    def __init__(self, rig, objs):
        self.rig = rig
        self.objs = objs
        self.basis = {b.name: b.matrix_basis.copy() for b in rig.pose.bones}
        self.body = next((o for o in objs if o.type == "MESH" and o.data.shape_keys and len(o.data.vertices) > 13000), None)
        self.warnings = []
        self.eyes = [o for o in objs if o.name.startswith("BT_Eye_")]
        self.eye_rest = {o.name: o.matrix_basis.copy() for o in self.eyes}
        self.root = _targets_root()
        self.followers = []
        self.lowest_rest = self.lowest()
        if self.body is not None:
            self._prepare_face()

    # ---- face
    def _prepare_face(self):
        keys = self.body.data.shape_keys.key_blocks
        base = _coords(keys[0].data)
        rest = base.copy()
        for k in keys[1:]:
            if abs(k.value) > 1e-4 and not k.mute:
                rest += (_coords(k.data) - _coords(k.relative_key.data)) * k.value
        self.base = base
        sx = self.body.vertex_groups.get("body")
        in_body = [v.index for v in self.body.data.vertices if sx is None or any(g.group == sx.index for g in v.groups)]
        self.mid = float(np.median(rest[in_body, 0]))
        top = float(rest[in_body, 2].max())
        height = top - float(rest[in_body, 2].min())
        self.side = np.clip((rest[:, 0] - self.mid) / (height * 0.006) * 0.5 + 0.5, 0, 1)  # 1 = own left
        self.scale = height / 16.5                                                      # MakeHuman units (dm) at this height
        tree = KDTree(len(in_body))
        for i in in_body:
            if rest[i, 2] > top - height * 0.18:
                tree.insert(Vector(rest[i]), i)
        tree.balance()
        # brows, lashes: assets skinned like the body, or strands parented to the head bone
        inv = self.body.matrix_world.inverted()
        for o in self.objs:
            n = o.name.lower()
            if o is self.body or not any(w in n for w in ("brow", "lash")):
                continue
            if o.type == "MESH":
                pts = [Vector(v.co) for v in o.data.vertices]
                if o.data.shape_keys is None:
                    o.shape_key_add(name="Basis", from_mix=False)
                near = np.array([tree.find(p)[1] for p in pts])
                self.followers.append(("mesh", o, near, np.array([tuple(p) for p in pts], dtype=np.float32), None))
            elif o.type == "CURVES":
                attr = o.data.attributes["position"].data
                buf = np.empty(len(attr) * 3, dtype=np.float32)
                attr.foreach_get("vector", buf)
                buf = buf.reshape(-1, 3)
                to_body = inv @ o.matrix_world
                near = np.empty(len(buf), dtype=np.int64)
                for c in o.data.curves:  # a strand moves as one, by its root
                    s, e = c.first_point_index, c.first_point_index + c.points_length
                    near[s:e] = tree.find(to_body @ Vector(buf[s]))[1]
                self.followers.append(("curves", o, near, buf.copy(), np.array(to_body.inverted().to_3x3(), dtype=np.float32)))

    def express(self, expression=None, override=None):
        """Mould the face; returns the entry used (head and gaze still to apply)."""
        entry = merged(expression, override)
        if expression and expression not in CATALOGUE["expressions"]:
            self.warnings.append(f"unknown expression '{expression}'")
        if self.body is None or self.root is None:
            if entry.get("units"):
                self.warnings.append("expression skipped: no MPFB face or MPFB is not installed")
            return entry
        count = len(self.base)
        delta = np.zeros((count, 3), dtype=np.float32)
        for group, weight in (("units", None), ("left", self.side), ("right", 1 - self.side)):
            for name, w in unit_files(entry.get(group)):
                off = _read_unit(self.root, name, count)
                if off is None:
                    self.warnings.append("face unit missing: " + name)
                    continue
                delta += off * w * (1.0 if weight is None else weight[:, None])
        delta *= self.scale
        self._set_key(self.body, self.base + delta)
        for kind, o, near, rest, back in self.followers:
            move = delta[near]
            if kind == "mesh":
                self._set_key(o, rest + move)
            else:
                pts = rest + move @ back.T
                o.data.attributes["position"].data.foreach_set("vector", pts.astype(np.float32).ravel())
                o.data.update_tag()
        return entry

    @staticmethod
    def _set_key(o, coords):
        kb = o.data.shape_keys.key_blocks.get(KEY)
        if kb is None:
            kb = o.shape_key_add(name=KEY, from_mix=False)
            kb.slider_max = 1.0
        kb.data.foreach_set("co", coords.astype(np.float32).ravel())
        kb.value = 1.0
        o.data.update_tag()

    # ---- body
    def _turn(self, bone, rot):
        """Rotate a pose bone (and all below it) about its head; rot is in the rig's own space."""
        pb = self.rig.pose.bones.get(bone)
        if pb is None:
            return
        h = pb.head.copy()
        pb.matrix = Matrix.Translation(h) @ rot.to_4x4() @ Matrix.Translation(-h) @ pb.matrix
        bpy.context.view_layer.update()

    def _aim(self, bone, direction):
        pb = self.rig.pose.bones.get(bone)
        if pb is None:
            self.warnings.append("bone missing: " + bone)
            return
        self._turn(bone, (pb.tail - pb.head).normalized().rotation_difference(direction.normalized()).to_matrix())

    @staticmethod
    def _euler(angles, share=1.0):
        """[forward / chin down, turn to own left, tilt to own left] in degrees -> rotation (facing -Y)."""
        p, y, r = (math.radians(float(a)) * share for a in angles)
        return Matrix.Rotation(y, 3, "Z") @ Matrix.Rotation(p, 3, "X") @ Matrix.Rotation(r, 3, "Y")

    def _curl(self, amount):
        """Close the hands: each finger keeps bending the way it already bends."""
        for side in ("L", "R"):
            for f in range(1, 6):
                bones = [self.rig.pose.bones.get(f"finger{f}-{j}.{side}") for j in (1, 2, 3)]
                if any(b is None for b in bones):
                    continue
                a, c = bones[0].tail - bones[0].head, bones[2].tail - bones[2].head
                axis = a.cross(c)
                if axis.length < 1e-9:
                    continue
                axis.normalize()
                for b, deg in zip(bones, (18, 28, 35) if f == 1 else (62, 80, 55)):
                    self._turn(b.name, Matrix.Rotation(math.radians(deg * amount), 3, axis))

    def pose(self, name=None, head=(0, 0, 0), gaze=(0, 0)):
        for b in self.rig.pose.bones:
            b.matrix_basis = self.basis[b.name]
        bpy.context.view_layer.update()
        entry = CATALOGUE["poses"].get(name or "", {})
        if name and not entry:
            self.warnings.append(f"unknown pose '{name}'")
        spine = entry.get("spine", (0, 0, 0))
        chest = self._euler(spine)
        if any(spine):
            for b in SPINE:
                self._turn(b, self._euler(spine, 1 / len(SPINE)))
        for bone, d in entry.get("bones", []):
            v = Vector(d)
            self._aim(bone, v if "leg" in bone else chest @ v)
        if name:  # feet flat again, whatever the shin does
            for side in ("L", "R"):
                self._level_foot(side)
        if entry.get("curl"):
            self._curl(float(entry["curl"]))
        angles = [a + b for a, b in zip(entry.get("head", (0, 0, 0)), head or (0, 0, 0))]
        if any(angles):
            for b in NECK:
                self._turn(b, self._euler(angles, 1 / len(NECK)))
        self._gaze(gaze or (0, 0))
        return entry

    def _level_foot(self, side):
        pb = self.rig.pose.bones.get("foot." + side)
        if pb is None:
            return
        rest = self.rig.data.bones["foot." + side]
        want = (rest.tail_local - rest.head_local)
        now = pb.tail - pb.head
        flat = Vector((now.x, now.y, 0))
        if flat.length < 1e-5:
            return
        run = Vector((want.x, want.y, 0)).length
        self._aim("foot." + side, flat.normalized() * run + Vector((0, 0, want.z)))

    def _gaze(self, gaze):
        rot = self._euler((gaze[1], gaze[0], 0))
        head = self.rig.pose.bones.get("head")
        if head is not None:  # turn within the head, not the world
            rest = self.rig.data.bones["head"].matrix_local.to_3x3()
            h = head.matrix.to_3x3() @ rest.inverted()
            rot = h @ rot @ h.inverted()
        for side in ("L", "R"):
            self._turn("eye." + side, rot)
        for o in self.eyes:
            o.matrix_basis = self.eye_rest[o.name]
            bpy.context.view_layer.update()
            w = o.matrix_world.copy()
            r = self.rig.matrix_world.to_3x3().normalized()
            turn = (r @ rot @ r.inverted()).to_4x4()
            o.matrix_world = Matrix.Translation(w.translation) @ turn @ Matrix.Translation(-w.translation) @ w

    def lowest(self):
        """Lowest foot joint in the rig's space, for putting the feet back on the floor."""
        pts = [p for b in self.rig.pose.bones if b.name.startswith(("foot", "toe")) for p in (b.head.z, b.tail.z)]
        return min(pts) if pts else 0.0

    def act(self, expression=None, pose=None, head=None, gaze=None, face=None):
        """Everything for one shot; returns what was applied."""
        entry = self.express(expression, face)
        tilt = head if head is not None else entry.get("head", (0, 0, 0))
        look = gaze if gaze is not None else entry.get("gaze", (0, 0))
        self.pose(pose, tilt, look)
        bpy.context.view_layer.update()
        return {"expression": expression, "pose": pose, "head": list(tilt), "gaze": list(look)}
