"""Anatomical drawing mannequins from the MakeHuman base body (MPFB), in matte grey clay.

The same build()/pose() interface as mannequin.py, so scene_builder can use either. The body is MPFB's
human with real anatomy (collarbones, ribcage, knees, calves, hands), shaped per build with its muscle
and proportion sliders and torso targets, skinned to MPFB's game-engine rig. Poses from
mannequin_logic.POSES are written for a rig whose limbs hang straight down and whose feet point forward;
each MPFB bone gets a rest correction C (its own rest direction -> that canonical direction), and a
bone's turn is applied as C_parent^-1 @ turn @ C.
"""
import math
import os
import sys

import bpy  # type: ignore
from mathutils import Matrix, Quaternion, Vector  # type: ignore

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mannequin_logic as M  # noqa: E402
import anatomy_logic as A  # noqa: E402

# grey clay values, one per figure so two fighters read apart
CLAY = [(0.52, 0.51, 0.50), (0.40, 0.41, 0.44), (0.58, 0.55, 0.50), (0.45, 0.43, 0.41), (0.55, 0.55, 0.57), (0.37, 0.37, 0.39)]

# per build: MPFB macros and detail targets (file under data/targets, weight)
SHAPES = {
    "muscular": {"muscle": 1.0, "weight": 0.7, "proportions": 1.0,
                 "targets": [("stomach/stomach-tone-incr", 0.8), ("torso/torso-vshape-incr", 0.75), ("torso/measure-shoulder-dist-incr", 0.55),
                             ("arms/*-upperarm-shoulder-muscle-incr", 0.7), ("arms/*-upperarm-muscle-incr", 1.0),
                             ("arms/*-upperarm-scale-horiz-incr", 0.55), ("arms/*-upperarm-scale-depth-incr", 0.35),
                             ("arms/*-lowerarm-muscle-incr", 1.0), ("arms/*-lowerarm-scale-horiz-incr", 1.0),
                             ("arms/*-lowerarm-scale-depth-incr", 0.8), ("torso/torso-muscle-pectoral-incr", 0.25),
                             ("torso/torso-muscle-dorsi-incr", 0.3), ("hip/hip-scale-horiz-decr", 1.0),
                             ("torso/measure-waist-circ-decr", 0.6), ("neck/measure-neck-circ-incr", 0.15),
                             ("legs/*-lowerleg-muscle-incr", 0.5), ("legs/*-upperleg-muscle-incr", 0.5),
                             ("legs/measure-thigh-circ-decr", 0.6), ("legs/measure-calf-circ-decr", 0.4)]},
    "athletic": {"muscle": 0.9, "weight": 0.6, "proportions": 1.0,
                 "targets": [("stomach/stomach-tone-incr", 0.8), ("torso/torso-vshape-incr", 0.75), ("torso/measure-shoulder-dist-incr", 0.6),
                             ("arms/*-upperarm-shoulder-muscle-incr", 0.8), ("arms/*-upperarm-muscle-incr", 0.7),
                             ("arms/*-upperarm-scale-horiz-incr", 0.5), ("arms/*-lowerarm-scale-horiz-incr", 0.4),
                             ("hip/hip-scale-horiz-decr", 1.0),
                             ("torso/measure-waist-circ-decr", 0.6), ("neck/measure-neck-circ-incr", 0.2),
                             ("legs/*-lowerleg-muscle-incr", 0.5)]},
    "average": {"muscle": 0.7, "weight": 0.55, "proportions": 1.0,
                "targets": [("torso/torso-vshape-incr", 0.75), ("torso/measure-shoulder-dist-incr", 1.0),
                            ("arms/*-upperarm-shoulder-muscle-incr", 0.9), ("arms/*-upperarm-scale-horiz-incr", 0.6),
                            ("hip/hip-scale-horiz-decr", 1.0), ("torso/measure-waist-circ-decr", 0.5)]},
    "skinny": {"muscle": 0.3, "weight": 0.12, "proportions": 1.0,
               "targets": [("torso/torso-vshape-incr", 0.75), ("torso/measure-shoulder-dist-incr", 1.0),
                           ("arms/*-upperarm-shoulder-muscle-incr", 0.6), ("hip/hip-scale-horiz-decr", 0.45),
                           ("torso/measure-waist-circ-decr", 0.4)]},
    "lean": {"muscle": 0.85, "weight": 0.3, "proportions": 1.0,
             "targets": [("stomach/stomach-tone-incr", 0.8), ("torso/torso-vshape-incr", 0.75), ("torso/measure-shoulder-dist-incr", 0.6),
                         ("arms/*-upperarm-shoulder-muscle-incr", 0.9), ("arms/*-upperarm-muscle-incr", 0.6),
                         ("torso/torso-muscle-dorsi-incr", 0.3), ("torso/torso-muscle-pectoral-incr", 0.15),
                         ("hip/hip-scale-horiz-decr", 1.0), ("torso/measure-waist-circ-decr", 0.7)]},
    "bulky": {"muscle": 1.0, "weight": 0.9, "proportions": 1.0,
              "targets": [("stomach/stomach-tone-incr", 0.8), ("torso/torso-vshape-incr", 1.0), ("torso/measure-shoulder-dist-incr", 1.0),
                          ("arms/*-upperarm-shoulder-muscle-incr", 0.75), ("arms/*-upperarm-muscle-incr", 1.0),
                          ("arms/*-upperarm-scale-horiz-incr", 0.7), ("arms/*-upperarm-scale-depth-incr", 0.5),
                          ("arms/*-lowerarm-muscle-incr", 1.0), ("arms/*-lowerarm-scale-horiz-incr", 0.9),
                          ("torso/torso-muscle-dorsi-incr", 0.6),
                          ("hip/hip-scale-horiz-decr", 1.0), ("neck/measure-neck-circ-incr", 0.4),
                          ("legs/*-upperleg-muscle-incr", 0.7), ("legs/*-lowerleg-muscle-incr", 0.6),
                          ("legs/measure-thigh-circ-decr", 0.4), ("legs/measure-calf-circ-decr", 0.3)]},
    "heavy": {"muscle": 0.5, "weight": 1.0, "proportions": 0.8,  # a big, soft body: belly out, hips held for 2:1
              "targets": [("torso/torso-vshape-incr", 1.0), ("torso/measure-shoulder-dist-incr", 1.0),
                          ("arms/*-upperarm-shoulder-muscle-incr", 1.0), ("arms/*-upperarm-scale-horiz-incr", 1.0),
                          ("hip/hip-scale-horiz-decr", 1.0), ("stomach/stomach-pregnant-incr", 0.45),
                          ("stomach/stomach-tone-decr", 0.8), ("neck/neck-double-incr", 0.6),
                          ("legs/*-upperleg-scale-horiz-decr", 0.5)]},
    "slim": {"muscle": 0.5, "weight": 0.35, "proportions": 1.0,
             "targets": [("torso/torso-vshape-incr", 0.75), ("torso/measure-shoulder-dist-incr", 1.0),
                         ("arms/*-upperarm-shoulder-muscle-incr", 0.8), ("arms/*-upperarm-scale-horiz-incr", 0.4),
                         ("hip/hip-scale-horiz-decr", 1.0), ("torso/measure-waist-circ-decr", 0.4)]},
    "curvy": {"muscle": 0.5, "weight": 0.55, "proportions": 1.0,
              "targets": [("torso/measure-waist-circ-decr", 0.6), ("hip/hip-scale-horiz-incr", 0.25)]},
}
FEMALE_SHAPES = {  # women keep an hourglass
    "skinny": {"muscle": 0.3, "weight": 0.12, "proportions": 1.0, "targets": [("torso/measure-waist-circ-decr", 0.3)]},
    "slim": {"muscle": 0.45, "weight": 0.3, "proportions": 1.0, "targets": [("torso/measure-waist-circ-decr", 0.4)]},
    "lean": {"muscle": 0.65, "weight": 0.3, "proportions": 1.0,
             "targets": [("torso/measure-waist-circ-decr", 0.5), ("arms/*-upperarm-muscle-incr", 0.4)]},
    "average": {"muscle": 0.5, "weight": 0.45, "proportions": 1.0, "targets": [("torso/measure-waist-circ-decr", 0.4)]},
    "athletic": {"muscle": 0.7, "weight": 0.42, "proportions": 1.0, "targets": [("torso/measure-waist-circ-decr", 0.5)]},
    "muscular": {"muscle": 0.85, "weight": 0.45, "proportions": 1.0, "targets": [("torso/measure-waist-circ-decr", 0.4)]},
    "bulky": {"muscle": 1.0, "weight": 0.65, "proportions": 1.0,
              "targets": [("torso/measure-shoulder-dist-incr", 0.4), ("arms/*-upperarm-muscle-incr", 0.8),
                          ("arms/*-upperarm-scale-horiz-incr", 0.5), ("legs/*-upperleg-muscle-incr", 0.6)]},
    "heavy": {"muscle": 0.4, "weight": 0.95, "proportions": 0.8,
              "targets": [("stomach/stomach-pregnant-incr", 0.3), ("stomach/stomach-tone-decr", 0.8)]},
}

# mannequin_logic bone -> MPFB game-engine bones (a turn shared over several bones is split evenly)
MAP = {"pelvis": ["pelvis"], "spine": ["spine_01"], "chest": ["spine_02", "spine_03"], "neck": ["neck_01"], "head": ["head"]}
for _s, _m in (("L", "l"), ("R", "r")):
    MAP.update({f"upper_arm.{_s}": [f"upperarm_{_m}"], f"forearm.{_s}": [f"lowerarm_{_m}"], f"hand.{_s}": [f"hand_{_m}"],
                f"thigh.{_s}": [f"thigh_{_m}"], f"shin.{_s}": [f"calf_{_m}"], f"foot.{_s}": [f"foot_{_m}"]})
DOWN, UP, FWD = Vector((0, 0, -1)), Vector((0, 0, 1)), Vector((0, -0.97, -0.25)).normalized()
CANON = {"upperarm": DOWN, "lowerarm": DOWN, "hand": DOWN, "thigh": DOWN, "calf": DOWN, "foot": FWD,
         "pelvis": UP, "spine": UP, "neck": UP, "head": UP}
FINGERS = ("index", "middle", "ring", "pinky")
CLAVICLE_DROP = 12.0  # degrees
HEAD_SCALE = {"male": 0.925, "female": 0.965}  # about 8 heads tall, women 7.9
PRESERVE_VOLUME = False
JOINT_SMOOTH = 1.0  # corrective smooth strength at the joints
MALE_NECK = [("neck/measure-neck-height-decr", 0.2), ("neck/neck-scale-horiz-incr", 0.35),  # short and thick, as drawn
             ("head/head-scale-vert-incr", 0.9), ("head/head-scale-horiz-incr", 0.8), ("head/head-scale-depth-incr", 0.7)]  # a larger head
# poses where one hand has its own shape, by the pose's side (R/L); mirror swaps them
POSE_HANDS = {"point": {"R": "point"}, "hold_umbrella": {"R": "fist"}, "hang": {"R": "fist"}, "cuff": {"L": "fist"},
              "brood_turn": {"L": "relaxed"}, "smash_down": {"L": "relaxed"}, "slammed": {}, "knee_up": {"L": "pocket"}}
SHARP_JAW_BUILDS = ("lean", "athletic", "muscular", "bulky")  # the manhwa lead's jaw by default
# hand shapes: per finger, the curl (degrees) of its three joints, knuckle first; the share of the rest pose's finger
# fan to close; the finger joint the thumb closes toward and how far, and its joint curls. A relaxed hand curls in a cascade, index least
# and pinky most; a fist rolls the fingers into the palm with the thumb wrapped across them.
HANDS = {
    "relaxed": {"close": 1.0, "index": (14, 24, 16), "middle": (20, 30, 20), "ring": (26, 36, 24), "pinky": (32, 42, 28),
                "thumb_to": "index_03", "thumb_close": 0.5, "thumb": (0, 14, 12)},
    "fist": {"close": 1.0, "index": (84, 104, 72), "middle": (90, 106, 74), "ring": (94, 108, 76), "pinky": (98, 110, 78),
             "thumb_to": "index_01", "thumb_close": 0.5, "thumb": (0, 55, 58)},
    # pointing: the index finger straight, the rest rolled in, the thumb over them
    "point": {"close": 1.0, "index": (0, 6, 4), "middle": (88, 104, 72), "ring": (94, 108, 76), "pinky": (98, 110, 78),
              "thumb_to": "middle_02", "thumb_close": 0.6, "thumb": (0, 40, 30)},
    "pocket": {"close": 1.0, "index": (44, 56, 40), "middle": (48, 58, 42), "ring": (52, 60, 44), "pinky": (56, 62, 46),
               "thumb_to": "index_02", "thumb_close": 0.6, "thumb": (0, 24, 20)},
}
TOE_SMOOTH = 14  # smoothing passes that melt the toes together
TOE_PUFF = 0.007  # metres the toe area is pushed back out
MAX_TIP = 55.0  # degrees a raised foot may tip onto its toes
SHRUG = 0.4  # collarbone lift per degree the arm is raised past 50

_mpfb = None


def mpfb():
    global _mpfb
    if _mpfb is None:
        import mpfb_build as MB
        _mpfb = MB.MPFB()
    return _mpfb


def available():
    try:
        mpfb()
        return True
    except Exception:
        return False


def material(name, colour):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (*colour, 1)
    b.inputs["Roughness"].default_value = 0.62
    for key in ("Specular IOR Level", "Specular"):
        if key in b.inputs:
            b.inputs[key].default_value = 0.25
            break
    return m


def shape_for(build, gender):
    f = gender == "female"
    build = M.build_name(build)
    if os.environ.get("BT_MQ_SHAPE"):  # tuning: a whole shape as JSON
        import json
        return json.loads(os.environ["BT_MQ_SHAPE"])
    return (FEMALE_SHAPES.get(build) if f else None) or SHAPES.get(build) or SHAPES["average"]


CAVITY = 0.62  # how dark the creases between muscles go (0: none)
RIDGE = 0.22  # how much lighter ridges and darker valleys get from surface curvature
RIDGE_RANGE = 0.06  # the curvature (around 0.5, flat) that gives the full RIDGE
CAVITY_DISTANCE = 0.12  # metres: the size of the creases that darken (muscle separations, not whole limbs)


def anatomy_shading(mat, colour):
    """Clay that shows the anatomy: local ambient occlusion darkens the creases between muscle groups
    (deltoid and biceps, the pectoral line, abs, the spine and shoulder blades) the way an artist's form
    shadows do, so the figure reads like a drawing reference and not a smooth doll."""
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.only_local = True
    ao.samples = 8
    ao.inputs["Distance"].default_value = CAVITY_DISTANCE
    curve = nt.nodes.new("ShaderNodeMath")
    curve.operation = "POWER"
    curve.inputs[1].default_value = 2.4
    nt.links.new(ao.outputs["AO"], curve.inputs[0])
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.inputs["A"].default_value = (*[c * (1 - CAVITY) for c in colour], 1)
    mix.inputs["B"].default_value = (*colour, 1)
    nt.links.new(curve.outputs[0], mix.inputs["Factor"])
    # ridges catch the light and valleys darken: Cycles' surface curvature (0.5 on a flat surface)
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    lift = nt.nodes.new("ShaderNodeMapRange")
    lift.inputs["From Min"].default_value, lift.inputs["From Max"].default_value = 0.5 - RIDGE_RANGE, 0.5 + RIDGE_RANGE
    lift.inputs["To Min"].default_value, lift.inputs["To Max"].default_value = 1.0 - RIDGE, 1.0 + RIDGE
    nt.links.new(geo.outputs["Pointiness"], lift.inputs["Value"])
    tint = nt.nodes.new("ShaderNodeVectorMath")
    tint.operation = "SCALE"
    nt.links.new(mix.outputs["Result"], tint.inputs[0])
    nt.links.new(lift.outputs["Result"], tint.inputs["Scale"])
    nt.links.new(tint.outputs["Vector"], bsdf.inputs["Base Color"])
    return mat


def _height_of(obj):
    dg = bpy.context.evaluated_depsgraph_get()
    me = obj.evaluated_get(dg).to_mesh()
    zs = [v.co.z for v in me.vertices]
    obj.evaluated_get(dg).to_mesh_clear()
    return max(zs) - min(zs)


def build(name, height=1.7, gender="unspecified", age=25, index=0, build="average", jaw=None, fists=False):
    """(armature, [body]) in a collection of their own, standing at the origin and facing -Y."""
    mp = mpfb()
    for o in list(bpy.context.selected_objects):
        o.select_set(False)
    body = mp.HumanService.create_human()
    sh = shape_for(build, gender)
    macros = {"gender": 0.0 if gender == "female" else 1.0, "age": 0.5 if age >= 25 else max(0.19, 0.19 + (age - 1) / 24 * 0.31),
              "muscle": sh["muscle"], "weight": sh["weight"], "proportions": sh["proportions"],
              "african": 1 / 3, "asian": 1 / 3, "caucasian": 1 / 3}
    for key, value in macros.items():
        mp.HOP.set_value(key, float(value), entity_reference=body)
    mp.TargetService.reapply_macro_details(body)
    root = mp.LocationService.get_mpfb_data("targets")
    targets = list(sh["targets"])
    if gender != "female":  # a manhwa man's neck and head: a short, thick neck under a larger head
        neck = MALE_NECK
        if os.environ.get("BT_NECK"):  # tuning: the neck targets as JSON
            import json
            neck = json.loads(os.environ["BT_NECK"])
        targets += [tuple(t) for t in neck]
        targets += [("breast/nipple-size-decr", 0.8), ("breast/nipple-point-decr", 1.0)]  # flat on the chest plate
    if jaw == "sharp" or (jaw is None and M.build_name(build) in SHARP_JAW_BUILDS and gender != "female"):
        targets += [("chin/chin-prognathism-incr", 0.8), ("chin/chin-prominent-incr", 0.7), ("chin/chin-bones-incr", 1.0),
                    ("chin/chin-height-incr", 0.3), ("chin/chin-width-decr", 0.25), ("head/head-invertedtriangular", 0.5),
                    ("head/head-fat-decr", 0.8), ("cheek/*-cheek-bones-incr", 0.5), ("cheek/*-cheek-volume-decr", 0.5),
                    ("neck/neck-double-decr", 1.0), ("neck/neck-scale-depth-decr", 0.5)]
    for rel, w in targets:  # "*-" stands for both sides: l- and r-
        for one in ([rel.replace("*-", "l-"), rel.replace("*-", "r-")] if "*-" in rel else [rel]):
            path = os.path.join(root, *one.split("/")) + ".target.gz"
            if os.path.exists(path):
                mp.TargetService.load_target(body, path, weight=w)
    lo, hi = 0.0, 1.0
    for _ in range(8):  # bisection on the height slider
        mid = (lo + hi) / 2
        mp.HOP.set_value("height", mid, entity_reference=body)
        mp.TargetService.reapply_macro_details(body)
        lo, hi = (mid, hi) if _height_of(body) < height else (lo, mid)
    rig = mp.HumanService.add_builtin_rig(body, "game_engine")
    coll = bpy.data.collections.new("Mannequin_" + name)
    bpy.context.scene.collection.children.link(coll)
    for o in (rig, body):
        for c in list(o.users_collection):
            c.objects.unlink(o)
        coll.objects.link(o)
    rig.name, rig.data.name = "Rig_" + name, "Rig_" + name
    body.name = "Mannequin_" + name
    body.data.materials.clear()
    body.data.materials.append(anatomy_shading(material("BT_Figure", CLAY[index % len(CLAY)]), CLAY[index % len(CLAY)]))
    for p in body.data.polygons:
        p.material_index = 0
    body.data.polygons.foreach_set("use_smooth", [True] * len(body.data.polygons))
    keep = body.vertex_groups.get("body")  # MPFB shows only the "body" group: add the eyeballs, as clay
    if keep is not None:
        eyes = {body.vertex_groups[g].index for g in ("helper-l-eye", "helper-r-eye") if g in body.vertex_groups}
        ids = [v.index for v in body.data.vertices if any(e.group in eyes and e.weight > 0.5 for e in v.groups)]
        if ids:
            keep.add(ids, 1.0, "REPLACE")
    carve_anatomy(body, rig, M.build_name(build), gender)
    natural_joints(body, rig)
    simple_feet(body)
    sub = body.modifiers.new("Smooth", "SUBSURF")
    sub.levels, sub.render_levels = 1, 1
    rig["bt_fists"] = bool(fists)
    rig["bt_head"] = HEAD_SCALE["female" if gender == "female" else "male"]
    rig["bt_rest"] = {pb.name: list(_rest_fix(pb)) for pb in rig.pose.bones}
    return rig, [body]


def carve_anatomy(body, rig, build, gender):
    """Muscle definition (anatomy_logic): grooves between the muscle groups and the bellies between them,
    carved along the normals of the rest-pose body (refined first), before the joint smoothing is bound,
    so they hold in every pose. BT_ANATOMY scales the depth for tuning (0 turns it off)."""
    import numpy as np
    scale = float(os.environ.get("BT_ANATOMY", "1"))
    if scale <= 0:
        return
    refine_body(body)
    rig.data.pose_position = "REST"
    shown = [(m, m.show_viewport) for m in body.modifiers]
    for m, _ in shown:
        m.show_viewport = False
    bpy.context.view_layer.update()
    ev = body.evaluated_get(bpy.context.evaluated_depsgraph_get())
    me = ev.to_mesh()
    n = len(me.vertices)
    co = np.empty(n * 3)
    nrm = np.empty(n * 3)
    me.vertices.foreach_get("co", co)
    me.vertex_normals.foreach_get("vector", nrm)
    ev.to_mesh_clear()
    for m, v in shown:
        m.show_viewport = v
    rig.data.pose_position = "POSE"
    if n != len(body.data.vertices):
        return
    co, nrm = co.reshape(n, 3), nrm.reshape(n, 3)
    to_body = body.matrix_world.inverted() @ rig.matrix_world
    bones = rig.data.bones

    def at(name, end="head"):
        b = bones[name]
        return np.array(to_body @ (b.head_local if end == "head" else b.tail_local))

    marks = {"W": abs(at("upperarm_l")[0]), "zP": at("pelvis")[2], "zN": at("clavicle_l")[2]}
    for side in ("l", "r"):
        for region in ("upperarm", "lowerarm", "thigh", "calf"):
            marks[f"{region}_{side}"] = (at(f"{region}_{side}"), at(f"{region}_{side}", "tail"))
    groups = {g.name: g.index for g in body.vertex_groups}
    wanted = {gi: name for name, gi in groups.items()}
    weights = {}
    keep = groups.get("body")
    inside = np.zeros(n)
    for v in body.data.vertices:
        for e in v.groups:
            name = wanted.get(e.group)
            if name is None:
                continue
            if e.group == keep:
                inside[v.index] = 1.0
            elif name in A.TORSO_BONES:
                weights.setdefault("torso", np.zeros(n))[v.index] += e.weight
            elif name.split("_")[0] in A.LIMB_BONES:
                weights.setdefault(name, np.zeros(n))[v.index] += e.weight
    if keep is None:
        inside[:] = 1.0
    weights = {k: np.clip(w, 0, 1) * inside for k, w in weights.items()}
    depth = A.carve_depths(co, nrm, weights, marks, build, gender) * scale
    edges = np.empty(len(body.data.edges) * 2, dtype=np.int64)
    body.data.edges.foreach_get("vertices", edges)
    depth = A.smooth_field(depth, edges.reshape(-1, 2))
    if not depth.any():
        return
    back = A.smooth_field(A.chest_push(co, nrm, weights, marks, gender) * scale, edges.reshape(-1, 2))
    co = co - nrm * depth[:, None]
    co[:, 1] += back  # the chest flattened straight back, keeping its small forms
    body.data.vertices.foreach_set("co", co.ravel())
    body.data.update()


def refine_body(body):
    """Bake the build into the mesh and subdivide it once for real (weights and UVs carried over), so the
    muscle grooves are carved on four times the vertices and stay crisp."""
    if body.data.shape_keys is not None:
        with bpy.context.temp_override(object=body, active_object=body, selected_objects=[body]):
            bpy.ops.object.shape_key_remove(all=True, apply_mix=True)
    sub = body.modifiers.new("Refine", "SUBSURF")
    sub.levels = sub.render_levels = 1
    sub.uv_smooth = "PRESERVE_BOUNDARIES"
    with bpy.context.temp_override(object=body, active_object=body, selected_objects=[body]):
        bpy.ops.object.modifier_move_to_index(modifier=sub.name, index=0)
        bpy.ops.object.modifier_apply(modifier=sub.name)


def natural_joints(body, rig):
    """Joints that bend like flesh: volume-preserving skinning (no thin, twisted elbows and wrists) and a
    corrective smooth bound in the rest pose, which relaxes pinches and bulges at shoulders, elbows,
    hips and knees and keeps the sculpted shape everywhere else."""
    arm = next((m for m in body.modifiers if m.type == "ARMATURE"), None)
    if arm is None:
        return
    arm.use_deform_preserve_volume = PRESERVE_VOLUME
    cs = body.modifiers.new("Joints", "CORRECTIVE_SMOOTH")
    cs.factor, cs.iterations, cs.scale = JOINT_SMOOTH, 10, 1.0
    cs.smooth_type = "LENGTH_WEIGHTED"
    cs.use_pin_boundary = True
    cs.rest_source = "BIND"
    stack = list(body.modifiers)
    with bpy.context.temp_override(object=body, active_object=body):
        bpy.ops.object.modifier_move_to_index(modifier=cs.name, index=stack.index(arm) + 1)
        rig.data.pose_position = "REST"
        bpy.context.view_layer.update()
        bpy.ops.object.correctivesmooth_bind(modifier=cs.name)
        rig.data.pose_position = "POSE"


def simple_feet(body):
    """Toes melted into one rounded front, like a drawing mannequin's foot: a strong smooth
    limited to the vertices the toe bones move."""
    toes = [body.vertex_groups[g].index for g in ("ball_l", "ball_r") if g in body.vertex_groups]
    if not toes:
        return
    vg = body.vertex_groups.new(name="bt_toes")
    for value in (0.25, 0.5, 0.75, 1.0):  # weights in four steps: one call per step
        ids = [v.index for v in body.data.vertices
               if value - 0.25 < max([e.weight for e in v.groups if e.group in toes] or [0]) <= value]
        if ids:
            vg.add(ids, value, "REPLACE")
    sm = body.modifiers.new("Feet", "SMOOTH")  # plain averaging fills the valleys between the toes
    sm.vertex_group = vg.name
    sm.factor, sm.iterations = 1.0, TOE_SMOOTH
    puff = body.modifiers.new("FeetVolume", "DISPLACE")  # smoothing thins the front: give it back its volume
    puff.vertex_group, puff.direction, puff.mid_level, puff.strength = vg.name, "NORMAL", 0.0, TOE_PUFF
    arm = next((m for m in body.modifiers if m.type == "MASK"), None)
    if arm is not None:
        with bpy.context.temp_override(object=body, active_object=body):
            bpy.ops.object.modifier_move_to_index(modifier=sm.name, index=list(body.modifiers).index(arm))
            bpy.ops.object.modifier_move_to_index(modifier=puff.name, index=list(body.modifiers).index(arm))


def _flex(pb):
    """How far a bone is bent from its parent (degrees), about the bone's own X axis."""
    bpy.context.view_layer.update()
    m, pm = pb.matrix.to_3x3(), pb.parent.matrix.to_3x3()
    c, p, ax = m @ Vector((0, 1, 0)), pm @ Vector((0, 1, 0)), m @ Vector((1, 0, 0))
    return math.degrees(math.atan2(p.cross(c).dot(ax), p.dot(c)))


def _bend_to(pb, degrees):
    """Bend a finger joint to an absolute angle from its parent (the rest pose's own tilt does not count)."""
    before = _flex(pb)
    pb.matrix_basis = pb.matrix_basis @ Matrix.Rotation(math.radians(10), 4, "X")
    sign = 1.0 if _flex(pb) > before else -1.0  # +X curls toward the palm on both hands; measure the bend that way
    pb.matrix_basis = pb.matrix_basis @ Matrix.Rotation(math.radians(degrees - before * sign - 10), 4, "X")


def _spread(rig, pb):
    """Signed angle (radians, about the bone's own Z) between this knuckle and the middle finger's."""
    side = pb.name.rsplit("_", 1)[1]
    mid = rig.data.bones.get(f"middle_01_{side}")
    if mid is None or pb.name.startswith("middle"):
        return 0.0
    m = pb.bone.matrix_local.to_3x3()
    z = m.col[2].normalized()
    d = (pb.bone.tail_local - pb.bone.head_local)
    t = (mid.tail_local - mid.head_local)
    d = (d - z * d.dot(z)).normalized()
    t = (t - z * t.dot(z)).normalized()
    ang = d.angle(t, 0.0)
    return ang if d.cross(t).dot(z) < 0 else -ang


def _rest_fix(pb):
    """Quaternion taking this bone's rest direction to the canonical one the poses assume."""
    kind = pb.name.split("_")[0]
    if kind == "clavicle":  # collarbones dropped a little: sloped shoulders, not a flat shelf
        return Quaternion((0, 1, 0), math.radians(CLAVICLE_DROP * (1 if pb.name.endswith("_l") else -1)))
    want = CANON.get(kind)
    if want is None:
        return Quaternion()
    have = (pb.bone.tail_local - pb.bone.head_local).normalized()
    return have.rotation_difference(want)


def _fix(rig, bone_name):
    q = rig.get("bt_rest", {}).get(bone_name) if bone_name else None
    return Quaternion(q).to_matrix() if q else Matrix.Identity(3)


def pose(rig, name, mirror=False):
    """Put the figure in one of mannequin_logic.POSES; mirror swaps left and right."""
    turns = M.POSES.get(name) or M.POSES["relaxed"]
    want = {}
    for key, bones in MAP.items():
        src, sx = key, 1
        if mirror:
            sx = -1
            if key[-2:] in (".L", ".R"):
                src = key[:-1] + ("R" if key.endswith("L") else "L")
        x, y, z, *tw = turns.get(src, (0, 0, 0))
        n = len(bones)
        turn = (Matrix.Rotation(math.radians(z * sx / n), 3, "Z") @ Matrix.Rotation(math.radians(y * sx / n), 3, "Y")
                @ Matrix.Rotation(math.radians(x / n), 3, "X")
                @ Matrix.Rotation(math.radians((tw[0] if tw else 0) * sx / n), 3, "Z"))  # twist about the bone first
        for b in bones:
            want[b] = turn
    for side, sign in (("l", 1), ("r", -1)):  # the shoulder girdle follows a raised or reaching arm
        arm = want.get(f"upperarm_{side}")
        if arm is None:
            continue
        d = arm @ Vector((0, 0, -1))
        lift = min(max((math.degrees(math.acos(max(-1.0, min(1.0, -d.z)))) - 50) * SHRUG, 0), 32)
        reach = min(max(-d.y, 0) * 14, 14)  # forward reach: the collarbone comes forward a little
        clav = Matrix.Rotation(math.radians(-lift * sign), 3, "Y") @ Matrix.Rotation(math.radians(-reach * sign), 3, "Z")
        want[f"clavicle_{side}"] = clav
        want[f"upperarm_{side}"] = clav.inverted() @ arm  # the arm still points where the pose says
    for pb in rig.pose.bones:
        parent = pb.parent.name if pb.parent else None
        delta = _fix(rig, parent).inverted() @ want.get(pb.name, Matrix.Identity(3)) @ _fix(rig, pb.name)
        rest = pb.bone.matrix_local.to_3x3()
        pb.matrix_basis = (rest.inverted() @ delta @ rest).to_4x4()
    head = rig.pose.bones.get("head")
    if head is not None:  # manhwa proportions: a smaller head on the same body
        head.matrix_basis = head.matrix_basis @ Matrix.Scale(float(rig.get("bt_head", 1.0)), 4)
    fists = rig.get("bt_fists", False) or name in M.FIST_POSES
    pocket = name == "hands_in_pockets"  # fingers tucked away
    default = HANDS["fist" if fists else "pocket" if pocket else "relaxed"]
    if os.environ.get("BT_HAND"):  # tuning: a whole hand shape as JSON
        import json
        default = json.loads(os.environ["BT_HAND"])
    hands = {"l": default, "r": default}
    for side, shape in POSE_HANDS.get(name, {}).items():
        hands[{"R": "l", "L": "r"}[side] if mirror else side.lower()] = HANDS[shape]
    joint = {"01": 0, "02": 1, "03": 2}
    for pb in rig.pose.bones:  # fingers together (no fan), then curled into the hand shape
        part = pb.name.split("_")
        if len(part) < 3 or part[1] not in joint:
            continue
        hand = hands.get(part[2], default)
        if part[0] in FINGERS:
            if part[1] == "01":
                pb.matrix_basis = pb.matrix_basis @ Matrix.Rotation(-_spread(rig, pb) * hand["close"], 4, "Z")
            _bend_to(pb, hand[part[0]][joint[part[1]]])
        elif part[0] == "thumb":
            if part[1] == "01":  # close the thumb: aim it part of the way at a joint of the fingers
                bpy.context.view_layer.update()
                d = (pb.matrix.to_3x3() @ Vector((0, 1, 0))).normalized()
                to = (rig.pose.bones[f"{hand['thumb_to']}_{part[2]}"].matrix.to_translation() - pb.matrix.to_translation()).normalized()
                _turn_about_head(pb, Quaternion().slerp(d.rotation_difference(to), hand["thumb_close"]))
                pb.matrix_basis = pb.matrix_basis @ Matrix.Rotation(math.radians(hand["thumb"][0]), 4, "X")
            else:
                _bend_to(pb, hand["thumb"][joint[part[1]]])
    bpy.context.view_layer.update()
    plant_feet(rig)


def _turn_about_head(pb, q):
    """Rotate a posed bone (armature space) by quaternion q about its own head."""
    head = pb.matrix.to_translation()
    pb.matrix = Matrix.Translation(head) @ q.to_matrix().to_4x4() @ Matrix.Translation(-head) @ pb.matrix
    bpy.context.view_layer.update()


def _set_pitch(pb, pitch):
    """Point a posed bone along its current heading, tilted `pitch` radians below horizontal."""
    d = (pb.matrix.to_3x3() @ Vector((0, 1, 0))).normalized()
    h = Vector((d.x, d.y, 0))
    if h.length < 1e-4:
        return
    h.normalize()
    target = h * math.cos(pitch) - Vector((0, 0, 1)) * math.sin(pitch)
    _turn_about_head(pb, d.rotation_difference(target))


def plant_feet(rig):
    """Feet on the floor: the lower foot flat, a raised foot tipped until its toes touch the floor with the
    toes bent back flat (a fighter's rear heel up). Pose tables don't know where the floor is."""
    feet = []
    for side in ("l", "r"):
        foot, ball = rig.pose.bones.get(f"foot_{side}"), rig.pose.bones.get(f"ball_{side}")
        if foot is None or ball is None:
            return
        fr = foot.bone.tail_local - foot.bone.head_local
        br = ball.bone.tail_local - ball.bone.head_local
        feet.append((foot, ball, math.asin(max(-1, min(1, -fr.z / fr.length))), math.asin(max(-1, min(1, -br.z / br.length))),
                     foot.bone.head_local.z, fr.length + br.length))
    for foot, ball, fp, bp, _, _ in feet:  # level both
        _set_pitch(foot, fp)
        _set_pitch(ball, bp)
    floor = min(foot.matrix.to_translation().z - h0 for foot, _, _, _, h0, _ in feet)
    for foot, ball, fp, bp, h0, length in feet:
        drop = foot.matrix.to_translation().z - h0 - floor
        if drop > 0.01:  # this foot is off the floor: tip it toward the toes, toes back flat
            tip = math.asin(min(drop / (length * 0.85), math.sin(math.radians(MAX_TIP))))
            _set_pitch(foot, fp + tip)
            _set_pitch(ball, bp)

