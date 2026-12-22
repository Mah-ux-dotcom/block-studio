"""Drawn muscle lines on each character's 3D body (runs inside Blender; the anatomy is muscle_logic.py).

For every character rig in the shot, each anatomy line is placed on its chain of bones and found on
the posed, deformed body by a ray from the bone axis outwards (the first surface it leaves through).
Points the camera can see (facing it, nothing in front: clothes, hair, an arm) are kept, and the
visible runs are drawn as thin tapered ink like the Line Art strokes. Under clothes the body mesh is
masked away, so no muscle line shows through a shirt.

Rigs carry "bt_muscle" (0..1) and "bt_gender" from the build; older builds without them get a
medium line map.
"""
from __future__ import annotations

import bpy  # type: ignore
import numpy as np
from mathutils import Vector  # type: ignore
from mathutils.bvhtree import BVHTree  # type: ignore

import muscle_logic as ML
import npr_logic as N

LINE_WEIGHT = 1.2   # px at 1280 across, before each line's own weight
SAMPLES = 16
REACH = {"torso": 0.62, "clavicle": 0.3, "upperarm": 0.32, "lowerarm": 0.24, "neck": 0.3}  # x torso length
SKIP = ("eyelashes", "eyebrow", "teeth", "tongue", "low-poly", "eye", "BT_")


def _body(rig):
    best = None
    for o in rig.children:
        if o.type != "MESH" or any(s in o.name for s in SKIP) or not o.visible_get():
            continue
        if best is None or len(o.data.vertices) > len(best.data.vertices):
            best = o
    return best


def _frames(rig, bone, side):
    """(front, outer) unit vectors in the bone's local space, from the rest pose: the body's front
    (-Y in the armature) and outer side (+X for .L, -X for .R and centre)."""
    b = rig.data.bones[bone]
    inv = b.matrix_local.to_3x3().inverted()
    front = inv @ Vector((0, -1, 0))
    outer = inv @ Vector((-1 if side == ".R" else 1, 0, 0))
    front.y = 0
    outer.y = 0
    front.normalize()
    outer = outer - front * outer.dot(front)
    outer.normalize()
    return front, outer


def _chain(rig, names, side):
    bones = []
    for n in names:
        full = n + side if (n + side) in rig.pose.bones else n
        if full not in rig.pose.bones:
            return None
        bones.append(full)
    mw = rig.matrix_world
    segs = []
    for b in bones:
        pb = rig.pose.bones[b]
        h, t = mw @ pb.head, mw @ pb.tail
        rot = mw.to_3x3() @ pb.matrix.to_3x3()
        f, o = _frames(rig, b, side)
        segs.append((h, t, (t - h).length, rot, f, o))
    total = sum(s[2] for s in segs)
    return segs, total


def _at(chain, t):
    """(axis point, front, outer) at t (0..1) along a chain, in world space. The axis is the chain's
    straight line (first head to last tail): the spine's bones tilt back and forth, and rays square to
    each bone would jump up and down between them; square to the whole chain they stay level."""
    segs, total = chain
    start, end = segs[0][0], segs[-1][1]
    axis = (end - start).normalized()
    p = start.lerp(end, max(0.0, min(1.0, t)))
    d = max(0.0, min(1.0, t)) * total
    pick = segs[-1]
    for sg in segs:
        if d <= sg[2]:
            pick = sg
            break
        d -= sg[2]
    _h, _t, _ln, rot, f, o = pick
    fw = rot @ f
    fw = (fw - axis * fw.dot(axis)).normalized()
    ow = rot @ o
    ow = (ow - axis * ow.dot(axis) - fw * ow.dot(fw)).normalized()
    return p, fw, ow


def _cast(bvh, inv, origin, d, reach, scale):
    """(local hit, local normal) where a ray from `origin` (world) along `d` leaves the body, or (None, None)."""
    ld = (inv.to_3x3() @ d).normalized()
    hit, n, _i, _dist = bvh.ray_cast(inv @ origin, ld, reach / scale)
    if hit is None or n.dot(ld) <= 0:
        return None, None
    return hit, n


def _section(bvh, inv, p, fw, ow, reach, scale):
    """The body's cross-section around an axis point: (centre world, half width, half depth). The
    bones run near the back of the torso, so the centre is moved to the middle of the section."""
    mw = inv.inverted()
    f, _ = _cast(bvh, inv, p, fw, reach, scale)
    b, _ = _cast(bvh, inv, p, -fw, reach, scale)
    if f is None or b is None:
        return None
    f, b = mw @ f, mw @ b
    c = (f + b) / 2
    half_d = (f - b).length / 2
    l, _ = _cast(bvh, inv, c, ow, reach, scale)
    r, _ = _cast(bvh, inv, c, -ow, reach, scale)
    if l is None or r is None:
        return c, half_d, half_d
    l, r = mw @ l, mw @ r
    c = c + ow * (((l - c).dot(ow) + (r - c).dot(ow)) / 2)
    return c, max((l - r).length / 2, 1e-3), max(half_d, 1e-3)


GROOVE_MIN = 0.003      # how far a groove must sink below its sides, x the section's half size
SEARCH = (-9, -6, -3, 0, 3, 6, 9)   # degrees around the anatomy's angle to look for the groove
SPAN = 4.0              # degrees to each side when measuring how deep a point sits


def _groove(bvh, inv, c, fw, ow, half_d, half_w, a, reach, scale):
    """The deepest groove near angle `a` on the body's section around c: (local hit, local normal,
    depth in world units), depth > 0 where the surface dips below the line joining its two sides."""
    mw = inv.inverted()

    def hit_at(ang):
        d = Vector(ML.direction(tuple(fw * half_d), tuple(ow * half_w), ang))
        h, n = _cast(bvh, inv, c, d, reach, scale)
        return (None, None) if h is None else (h, n)

    best = (None, None, -1e9)
    for off in SEARCH:
        h, n = hit_at(a + off)
        if h is None:
            continue
        h1, _ = hit_at(a + off - SPAN)
        h2, _ = hit_at(a + off + SPAN)
        if h1 is None or h2 is None:
            continue
        hw, mid = mw @ h, (mw @ h1 + mw @ h2) / 2
        nw = (inv.transposed().to_3x3() @ n).normalized()
        depth = (mid - hw).dot(nw)          # > 0: the sides stand above this point (a valley)
        if depth > best[2]:
            best = (h, n, depth)
    return best


def strokes(scene, cam, depsgraph, project, W, H, k, keep=None):
    """Muscle-line strokes for every visible character: [(points N x 2 px, radii N, shadow 0..1)]."""
    eye = cam.matrix_world.translation.copy()
    out = []
    for rig in scene.objects:
        if rig.type != "ARMATURE" or not rig.visible_get():
            continue
        body = _body(rig)
        if body is None:
            continue
        torso = _chain(rig, ML.CHAINS["torso"], "")
        if torso is None:
            continue
        T = torso[1]
        bvh = BVHTree.FromObject(body, depsgraph)
        mw = body.matrix_world
        inv = mw.inverted()
        nrm = inv.transposed().to_3x3()
        scale = max(mw.to_scale()[0], 1e-6)
        muscle = rig.get("bt_muscle", 0.6)
        gender = rig.get("bt_gender", "male")
        for line in ML.lines_for(muscle, gender):
            for side in ML.sides(line):
                chain = _chain(rig, ML.CHAINS[line["chain"]], side)
                if chain is None:
                    continue
                reach = REACH[line["chain"]] * T
                pts = ML.resample(line["pts"], SAMPLES)
                world, seen = [], []
                for t, a in pts:
                    fr = _at(chain, t)
                    if fr is None:
                        world.append(None)
                        seen.append(False)
                        continue
                    p, fw, ow = fr
                    sec = _section(bvh, inv, p, fw, ow, reach, scale)
                    if sec is None:
                        world.append(None)
                        seen.append(False)
                        continue
                    c, half_w, half_d = sec
                    # elliptical angle: the angle reads as a share of the cross-section's width and
                    # depth, so a line at 20 degrees sits a fifth of the way out on a narrow or wide body.
                    # The anatomy only says roughly where a separation is: the line goes where this body
                    # actually has a groove near there, and nowhere if it has none (no line drawn on
                    # a smooth surface).
                    hit, n, depth = _groove(bvh, inv, c, fw, ow, half_d, half_w, a, reach, scale)
                    if hit is None or depth < GROOVE_MIN * max(half_w, half_d):
                        world.append(None)
                        seen.append(False)
                        continue
                    hw = mw @ hit
                    nw = (nrm @ n).normalized()
                    view = eye - hw
                    dd = view.length
                    ok = nw.dot(view) > 0.08 * dd
                    if ok:
                        r = scene.ray_cast(depsgraph, eye, (hw - eye).normalized(), distance=max(dd - 0.004, 0.0))
                        ok = not r[0]
                    world.append(hw)
                    seen.append(ok)
                for run in ML.runs(seen, 3):
                    arr = np.array([tuple(world[i]) for i in run], dtype=np.float64)
                    if len(arr) >= 3:  # a pen line, not the mesh's facets: light smoothing
                        sm = arr.copy()
                        sm[1:-1] = (arr[:-2] + arr[1:-1] * 2 + arr[2:]) / 4
                        arr = sm
                    x, y, okp = project(arr)
                    if not okp.all():
                        continue
                    if float(np.hypot(np.ptp(x), np.ptp(y))) < max(W, H) * 0.03:
                        continue  # a tick, not a muscle edge: it would read as a mark drawn on the skin
                    depth = np.array([(Vector(tuple(p)) - eye).length for p in arr])
                    base = LINE_WEIGHT * k * 0.5 * line["weight"] * float(np.mean(N.line_distance_weight(depth)))
                    radii = np.array(ML.taper(len(x), base, ends=0.2), dtype=np.float32)
                    out.append((np.c_[x, y], radii, float(line["shadow"])))
                    if keep is not None:
                        keep.append({"group": "muscles", "name": line["name"] + side, "pts": np.round(np.c_[x, y], 2).tolist(),
                                     "w": round(float(np.mean(radii)) * 2, 2)})
    return out


def draw(scene, cam, keep=None):
    """(line coverage H x W, shadow-caster coverage H x W, stroke count) of the muscle lines."""
    depsgraph = bpy.context.evaluated_depsgraph_get()
    W, H = scene.render.resolution_x, scene.render.resolution_y
    k = max(W, H) / 1280.0
    proj = np.array(cam.calc_matrix_camera(depsgraph, x=W, y=H), dtype=np.float64)
    view = np.array(cam.matrix_world.inverted(), dtype=np.float64)

    def project(pts):
        v = np.c_[pts, np.ones(len(pts))] @ view.T
        ok = -v[:, 2] > 0.01
        c = v @ proj.T
        w4 = np.where(np.abs(c[:, 3]) < 1e-9, 1e-9, c[:, 3])
        return (c[:, 0] / w4 * 0.5 + 0.5) * W, (1 - (c[:, 1] / w4 * 0.5 + 0.5)) * H, ok

    st = strokes(scene, cam, depsgraph, project, W, H, k, keep=keep)
    cov = N.draw_strokes(H, W, [(p, r) for p, r, _s in st]) if st else np.zeros((H, W), np.float32)
    sh = N.draw_strokes(H, W, [(p, r * 1.0) for p, r, s in st if s >= 0.5]) if st else np.zeros((H, W), np.float32)
    return cov, sh, len(st)
