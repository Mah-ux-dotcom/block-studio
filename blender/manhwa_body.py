"""The manhwa base proportions on an MPFB body (runs inside Blender, before the rig is added).

TECH_GOALS.md goal 1: every character is built to the same drawn proportions. MPFB makes realistic
people: their heads are small for a drawn figure (nearly 10 heads tall where manhwa men are 8 to
8.5) and the eyes sit above the middle of the head. This stage adds the shape key
"BT_ManhwaProportions": the head sized so the body is the target number of heads tall for its body
type (proportion_logic.AIM), and the eye line moved to the middle of the head.

It runs before the rig, so MPFB places the skeleton on the new shape, and the eyes, teeth, brows
and hair (fitted to the base mesh's helpers) follow it. The head region is found from the mesh's
own landmark cubes (eyes, jaw, skull base), so it works for every character.
"""
from __future__ import annotations

import numpy as np

import face_logic as FL
import head_design as HD
import proportion_logic as PL

JOINTS = ("joint-l-eye", "joint-r-eye", "joint-jaw", "joint-mouth", "joint-neck", "joint-head", "joint-head-2",
          "joint-l-shoulder", "joint-r-shoulder")


def _weights(obj, names):
    idx = {obj.vertex_groups[n].index: n for n in names if obj.vertex_groups.get(n) is not None}
    out = {n: np.zeros(len(obj.data.vertices)) for n in names}
    for v in obj.data.vertices:
        for ge in v.groups:
            n = idx.get(ge.group)
            if n is not None:
                out[n][v.index] = ge.weight
    return out


def _rest(obj):
    import bpy  # type: ignore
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


def head_weight(V, fr, chin_z, crown_z):
    """How much each vertex moves with the head (0..1): all of the head above the chin, fading out
    down the neck, nothing at the shoulders. Helpers and landmark cubes in the head move with it."""
    H = crown_z - chin_z
    a, f, z = fr.local(V)
    w = FL.smoothstep(chin_z - 0.42 * H, chin_z - 0.04 * H, z)
    near = np.abs(a) < 0.95 * H     # the head and neck column, not the shoulders beside it
    return np.where(near, w, 0.0)


def shoulder_fit(basemesh, mp, body, shoulder_z, want, steps=9):
    """Shoulder width to `want` (metres across the deltoids) with MPFB's own shoulder-distance targets:
    their weight is searched (bisection) and kept. Returns the weight (-1..1, + = wider) and width."""
    import os
    root = mp.LocationService.get_mpfb_data("targets")
    keys = []
    for name in ("measure-shoulder-dist-incr", "measure-shoulder-dist-decr"):
        path = os.path.join(root, "torso", name + ".target.gz")
        if not os.path.exists(path):
            return None, None
        keys.append(mp.TargetService.load_target(basemesh, path, weight=0.0, name="BT_" + name))
    incr, decr = keys

    def width(t):
        incr.value, decr.value = max(t, 0.0), max(-t, 0.0)
        V = _rest(basemesh)
        band = body & (V[:, 2] > shoulder_z[0]) & (V[:, 2] < shoulder_z[1])
        return float(np.ptp(V[band, 0])) if band.any() else 0.0

    lo, hi = -1.0, 1.0
    if width(hi) <= want:
        # still too narrow at the broadest shoulder setting (a big build): a wider V-shaped torso too
        path = os.path.join(root, "torso", "torso-vshape-incr.target.gz")
        if os.path.exists(path):
            wide = mp.TargetService.load_target(basemesh, path, weight=0.0, name="BT_torso-vshape-incr")
            a, b = 0.0, 1.0
            for _ in range(steps):
                wide.value = (a + b) / 2
                if width(hi) < want:
                    a = wide.value
                else:
                    b = wide.value
            wide.value = (a + b) / 2
        t = hi
    elif width(lo) >= want:
        # still too broad at the narrowest shoulder setting (a broad imported base): narrow the torso too
        path = os.path.join(root, "torso", "torso-scale-horiz-decr.target.gz")
        if os.path.exists(path):
            narrow = mp.TargetService.load_target(basemesh, path, weight=0.0, name="BT_torso-scale-horiz-decr")
            a, b = 0.0, 1.0
            for _ in range(steps):
                narrow.value = (a + b) / 2
                if width(lo) > want:
                    a = narrow.value
                else:
                    b = narrow.value
            narrow.value = (a + b) / 2
        t = lo
    else:
        for _ in range(steps):
            mid = (lo + hi) / 2
            if width(mid) < want:
                lo = mid
            else:
                hi = mid
        t = (lo + hi) / 2
    return round(t, 3), width(t)


def apply(basemesh, spec, mp=None):
    """Adds the BT_ManhwaProportions shape key (and sets MPFB's shoulder targets when `mp` is given).
    Returns a report dict."""
    V = _rest(basemesh)
    if len(V) != len(basemesh.data.vertices):
        return {"skipped": "mesh and evaluated mesh differ"}
    g = _weights(basemesh, list(JOINTS) + ["body", "ears", "scalp", "HelperGeometry", "JointCubes"])
    if any(not (g[j] > 0.5).any() for j in JOINTS[:5]) or not (g["body"] > 0.5).any():
        return {"skipped": "landmark groups missing"}
    body = g["body"] > 0.5
    c = {j: V[g[j] > 0.5].mean(0) for j in JOINTS if (g[j] > 0.5).any()}
    fr = FL.Frame(c["joint-l-eye"], c["joint-r-eye"], c["joint-jaw"], c["joint-mouth"], c["joint-neck"])
    skull = c.get("joint-head", c["joint-mouth"])
    # the face region for finding the chin: body skin above the neck joint, in front, no ears or scalp
    face_w = body * (V[:, 2] > c["joint-neck"][2]) * (1 - np.clip(g["ears"] + g["scalp"], 0, 1))
    fr = FL.find_chin(V, face_w, fr)
    chin_z = float(fr.chin[2])
    head_sel = body & (V[:, 2] > chin_z) & (np.abs(fr.local(V)[0]) < (fr.eyes[2] - chin_z) * 2.0)
    crown_z = float(V[head_sel, 2].max())
    height = float(V[body, 2].max() - V[body, 2].min())
    kind = PL.body_type(spec)
    # the finished height: the character's height with the comic stretch (the legs were lengthened
    # after MPFB's height fit, so the body measured here is taller than asked)
    try:
        import build_logic as BL
        g_ = "female" if (spec or {}).get("gender") == "female" else "male"
        goal_height = float(spec.get("height")) * BL.COMIC_MACROS[g_]["height_scale"]
    except (TypeError, ValueError):
        goal_height = height
    heads = PL.AIM[kind]["heads_tall"]
    report = {}
    # shoulders first, in heads of the finished figure (height / heads)
    if mp is not None and "joint-l-shoulder" in c and "joint-r-shoulder" in c:
        shz = float((c["joint-l-shoulder"][2] + c["joint-r-shoulder"][2]) / 2)
        H_goal = height / heads   # in this body's units; the final scale keeps the ratio
        t, wd = shoulder_fit(basemesh, mp, body, (shz - 0.1 * H_goal, shz + 0.25 * H_goal),
                             PL.AIM_SHOULDERS[kind] * H_goal)
        if t is not None:
            report["shoulder_target"] = t
            report["shoulders_heads"] = round(wd / H_goal, 3)
            V = _rest(basemesh)
    w = head_weight(V, fr, chin_z, crown_z)
    H = crown_z - chin_z
    pivot = np.array([fr.eyes[0], float(skull[1]), chin_z - 0.25 * H])
    D, info = PL.head_fit(V, w, pivot, float(fr.eyes[2]), chin_z, crown_z, height, heads=heads)
    # the designed manhwa face outline: flat cheeks, a high sharp jaw corner, a straight line to a
    # narrow chin (head_design.py), on the resized head
    no_ears = g["ears"] < 0.5
    ear_y = float(V[g["ears"] > 0.5, 1].mean()) if (g["ears"] > 0.5).any() else float(skull[1])
    if (spec or {}).get("headDesign", True) is not False:
        P = V + D
        ci = int(np.argmin(np.linalg.norm(V - fr.chin, axis=1)))
        crown_i = int(np.argmax(np.where(head_sel, V[:, 2], -np.inf)))
        chin1, H1 = float(P[ci, 2]), float(P[crown_i, 2] - P[ci, 2])
        face = (spec or {}).get("face") or {}
        style = HD.jaw_style(spec)
        Do, oinfo = HD.head_outline(P, body & no_ears, chin1, H1, float(fr.eyes[0]), ear_y + D[g["ears"] > 0.5, 1].mean()
                                    if (g["ears"] > 0.5).any() else ear_y, style=style,
                                    face_width=float(face.get("width", HD.FACE_WIDTH)), apply=no_ears.astype(float))
        E0 = np.empty(len(basemesh.data.edges) * 2, dtype=np.int64)
        basemesh.data.edges.foreach_get("vertices", E0)
        E0 = E0.reshape(-1, 2)
        movedo = np.abs(Do[:, 0]) > 1e-7
        nearo = FL.smooth_field(movedo.astype(float), E0, np.ones(len(V), bool), iterations=3) > 0
        Do[:, 0] = FL.smooth_field(Do[:, 0], E0, nearo, iterations=2)
        D = D + Do
        report["head_design"] = oinfo
    # the character's height: the bigger head raised the crown and the long-leg targets added to the
    # height fit, so the whole figure is scaled to its height about the floor (proportions unchanged)
    P = V + D
    bottom = float(V[body, 2].min())
    new_h = float(P[body, 2].max()) - bottom
    if new_h > 0:
        cs = goal_height / new_h
        origin = np.array([0.0, 0.0, bottom])
        P = origin + (P - origin) * cs
        info["height_kept"] = round(cs, 4)
        if "neck" in report:
            report["neck"]["chin_z"] = round(float(bottom + (chin2 - bottom) * cs), 3)
    D = P - V
    keys = basemesh.data.shape_keys
    if keys is None:
        basemesh.shape_key_add(name="Basis", from_mix=False)
        keys = basemesh.data.shape_keys
    basis = keys.key_blocks[0]
    co = np.empty(len(basis.data) * 3)
    basis.data.foreach_get("co", co)
    key = basemesh.shape_key_add(name="BT_ManhwaProportions", from_mix=False)
    key.data.foreach_set("co", (co.reshape(-1, 3) + D).ravel())
    key.value = 1.0
    return {"body_type": kind, "heads_target": heads, "heads_before": round(height / H, 2),
            "eye_line_before": round((crown_z - float(fr.eyes[2])) / H, 3), **report, **info}


def neck_pass(basemesh, spec):
    """Adds the BT_ManhwaNeck shape key: the neck column, the traps' slope and the neck's drawn
    structure, by body type. Runs after the rig and the fit to an imported base. Returns a report."""
    V = _rest(basemesh)
    if len(V) != len(basemesh.data.vertices):
        return {"skipped": "mesh and evaluated mesh differ"}
    g = _weights(basemesh, list(JOINTS) + ["body", "ears", "scalp"])
    if any(not (g[j] > 0.5).any() for j in JOINTS[:5]) or not (g["body"] > 0.5).any():
        return {"skipped": "landmark groups missing"}
    body = g["body"] > 0.5
    no_ears = g["ears"] < 0.5
    c = {j: V[g[j] > 0.5].mean(0) for j in JOINTS if (g[j] > 0.5).any()}
    fr = FL.Frame(c["joint-l-eye"], c["joint-r-eye"], c["joint-jaw"], c["joint-mouth"], c["joint-neck"])
    face_w = body * (V[:, 2] > c["joint-neck"][2]) * (1 - np.clip(g["ears"] + g["scalp"], 0, 1))
    fr = FL.find_chin(V, face_w, fr)
    chin_z = float(fr.chin[2])
    head_sel = body & (V[:, 2] > chin_z) & (np.abs(fr.local(V)[0]) < (fr.eyes[2] - chin_z) * 2.0)
    kind = PL.body_type(spec)
    # the neck in proportion to the body: a column of the body type's width, the traps sloping down
    # from it to the shoulders (after any fit to an imported base, which would otherwise pull the neck and traps back to the import's own)
    D = np.zeros_like(V)
    P = V
    report = {}
    if "joint-l-shoulder" in c and "joint-r-shoulder" in c:
        chin2 = float(fr.chin[2])
        crown2 = float(P[head_sel, 2].max())
        H2 = crown2 - chin2
        front_y = float(P[g["ears"] > 0.5, 1].mean()) if (g["ears"] > 0.5).any() else None
        jaw_half = PL.jaw_span(P, body & (P[:, 2] > chin2) & (g["ears"] < 0.5), chin2, H2, front_y) / 2 \
            or 0.25 * H2
        shz = float((c["joint-l-shoulder"][2] + c["joint-r-shoulder"][2]) / 2)
        sh_half = PL.shoulder_span(P, body, shz, H2) / 2
        ratio, depth, trap_top = PL.AIM_NECK[kind]
        if ((spec or {}).get("face") or {}).get("neck") == "thick":
            ratio += 0.05
        elif ((spec or {}).get("face") or {}).get("neck") == "long":
            trap_top += 0.08
        Dn, ninfo = PL.neck_shape(P, jaw_half, chin2, H2, shz, sh_half, neck_ratio=ratio, trap_top=trap_top,
                                  centre_x=float(fr.eyes[0]), depth=depth, skin=body)
        E = np.empty(len(basemesh.data.edges) * 2, dtype=np.int64)
        basemesh.data.edges.foreach_get("vertices", E)
        E = E.reshape(-1, 2)
        moved = np.linalg.norm(Dn, axis=1) > 1e-6
        near = FL.smooth_field(moved.astype(float), E, np.ones(len(V), bool), iterations=6) > 0
        for ax_ in range(3):   # one smooth surface: no steps between slices or at the trap line
            Dn[:, ax_] = FL.smooth_field(Dn[:, ax_], E, near, iterations=15)
        D = D + Dn
        Q = V + D
        # the neck's drawn structure: the tendons and (men) the Adam's apple
        if (spec or {}).get("headDesign", True) is not False:
            cs_ = (np.abs(Q[:, 2] - (chin2 - 0.25 * H2)) < 0.04 * H2) & body & \
                (np.abs(Q[:, 0] - fr.eyes[0]) < jaw_half)
            if cs_.sum() > 4:
                cy = float((Q[cs_, 1].max() + Q[cs_, 1].min()) / 2)
                nh = float(np.ptp(Q[cs_, 0])) / 2
                region = body & no_ears & (Q[:, 2] < chin2 + 0.12 * H2) & (Q[:, 2] > shz) & \
                    (np.abs(Q[:, 0] - fr.eyes[0]) < nh * 1.6)
                Dd, dinfo = HD.neck_detail(Q, region.astype(float), chin2, H2, float(fr.eyes[0]), cy,
                                           float(Q[g["ears"] > 0.5, 1].mean()) if (g["ears"] > 0.5).any() else cy,
                                           nh, shz + 0.12 * H2, male=(spec or {}).get("gender") != "female",
                                           strength=1.2 if kind == "big" else 1.0)
                for ax_ in range(2):
                    Dd[:, ax_] = FL.smooth_field(Dd[:, ax_], E, region, iterations=3)
                D = D + Dd
                Q = V + D
                ninfo["detail"] = dinfo
        sl = body & (np.abs(Q[:, 2] - (chin2 - PL.NECK_PROBE * H2)) < 0.012 * H2)
        if sl.any():
            ninfo["neck_over_jaw"] = round(float(np.ptp(Q[sl, 0])) / (2 * jaw_half), 3)
            ninfo["neck_depth"] = round(float(np.ptp(Q[sl, 1]) / np.ptp(Q[sl, 0])), 3)
        report = ninfo
    if not report:
        return {"skipped": "no shoulder joints"}
    keys = basemesh.data.shape_keys
    if keys is None:
        basemesh.shape_key_add(name="Basis", from_mix=False)
        keys = basemesh.data.shape_keys
    basis = keys.key_blocks[0]
    co = np.empty(len(basis.data) * 3)
    basis.data.foreach_get("co", co)
    key = basemesh.shape_key_add(name="BT_ManhwaNeck", from_mix=False)   # _rest() is in local space
    key.data.foreach_set("co", (co.reshape(-1, 3) + D).ravel())
    key.value = 1.0
    basemesh.data.update()
    report["body_type"] = kind
    return report
