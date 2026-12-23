"""Roblox-style animated scene, rendered in Blender (runs inside Blender).

blender --background --python roblox_animation.py -- <anim.json> <output_dir>

anim.json:
  {"location": "cafe", "timeOfDay": "day", "quality": "draft|standard|high|maximum",
   "fps": 30, "width": 1920, "height": 1080, "engine": "auto|eevee|cycles", "seed": 7,
   "characters": [{"name": "Mara", "spec": {<CharacterSpec>}}],
   "lines": [{"speaker": "Mara", "text": "...", "start": 0.0, "end": 1.3}],   # dialogue timeline
   "plan": [<StoryBeat>...],      # storyPlan.ts: shots, acting and cuts; planned from the lines when missing
   "intro": 3.0, "outro": 2.0, "frameStep": 1, "stills": false}

Builds blocky avatars (roblox_avatar.py), stands them in a generated location and plays the plan: every
beat has a framing and, for each character, an action (walk, run, sit, cheer...) and a feeling (face).
Renders PNG frames; FFmpeg then muxes them with the dialogue audio (shifted by the intro) and captions.
Writes anim-report.json. "stills" renders one frame per shot instead, as a proof sheet.
"""
from __future__ import annotations

import json
import math
import random
import sys
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import bpy  # type: ignore
from mathutils import Vector  # type: ignore

import anim_logic as A  # noqa: E402
import roblox_avatar as R  # noqa: E402
import scene_builder as SB  # noqa: E402
import set_library as S  # noqa: E402
import set_locations as L  # noqa: E402

U = A.STUD


# ---------------------------------------------------------------- staging
def standable(x, y, bounds, radius=0.42):
    """Room for a blocky avatar: inside the room and no wall, locker or furniture under 2.4 m."""
    if bounds:
        x0, x1, y0, y1 = bounds
        if not (x0 + 0.1 <= x <= x1 - 0.1 and y0 + 0.1 <= y <= y1 - 0.1):
            return False
    for dx, dy in ((0, 0), (radius, 0), (-radius, 0), (0, radius), (0, -radius)):
        if SB.floor_height(x + dx, y + dy, 2.4) > 0.3:
            return False
    return True


def clear_stage(layout, view, bounds):
    """Slide the whole group to the clearest floor in the room: everybody stands free of the furniture,
    with room to walk across the shot and room for the camera in front. Facings stay as they were."""
    if not bounds:
        return layout
    x0, x1, y0, y1 = bounds
    across = Vector((-view.y, view.x, 0))
    cx, cy = sum(p[0] for p in layout) / len(layout), sum(p[1] for p in layout) / len(layout)
    best, best_score = layout, None
    for i in range(13):
        for j in range(13):
            dx, dy = x0 + (x1 - x0) * i / 12 - cx, y0 + (y1 - y0) * j / 12 - cy
            marks = [(x + dx, y + dy, f) for x, y, f in layout]
            free = sum(standable(x, y, bounds) for x, y, _ in marks)
            if free < len(marks) and best_score and best_score[0] == len(marks):
                continue
            mid = Vector((cx + dx, cy + dy, 0))
            walk = sum(standable(mid.x + across.x * k * 0.3, mid.y + across.y * k * 0.3, bounds, 0.3) for k in range(-6, 7))
            front = sum(standable(mid.x + view.x * k * 0.5, mid.y + view.y * k * 0.5, None, 0.2) for k in range(1, 7))
            score = (free, walk + front - 0.6 * math.hypot(dx, dy))
            if best_score is None or score > best_score:
                best, best_score = marks, score
    return best


def close_open_side(bounds):
    """Rooms are built with one side open for the camera; carry floor and ceiling on past it so a low or
    high angle never looks out into nothing."""
    for name, drop in (("Floor", -0.002), ("Ceiling", 0.002)):
        src = bpy.data.objects.get(name)
        if src is None or not src.material_slots:
            continue
        corners = [src.matrix_world @ Vector(c) for c in src.bound_box]
        z = (max(c.z for c in corners) if name == "Floor" else min(c.z for c in corners)) + drop
        me = bpy.data.meshes.new("BT_" + name + "Beyond")
        x, y0, y1 = 14.0, bounds[2] - 9.0, bounds[3]
        me.from_pydata([(-x, y0, z), (x, y0, z), (x, y1, z), (-x, y1, z)], [], [(0, 1, 2, 3)])
        me.materials.append(src.material_slots[0].material)
        bpy.context.scene.collection.objects.link(bpy.data.objects.new("BT_" + name + "Beyond", me))


# ---------------------------------------------------------------- light
SKIES = {"day": ((0.98, 0.80, 0.62), (0.42, 0.66, 0.95), (0.13, 0.36, 0.82), 0.62), "dusk": ((1.0, 0.56, 0.34), (0.62, 0.40, 0.62), (0.16, 0.16, 0.42), 0.55),
         "night": ((0.10, 0.12, 0.26), (0.04, 0.06, 0.17), (0.015, 0.02, 0.07), 0.9)}


def toy_sky(tod):
    """A painted sky: warm at the horizon, deep above. It lights the shadows softly and blue."""
    horizon, middle, zenith, strength = SKIES[tod]
    world = bpy.context.scene.world
    nt = world.node_tree
    nt.nodes.clear()
    out, bg = nt.nodes.new("ShaderNodeOutputWorld"), nt.nodes.new("ShaderNodeBackground")
    coord, sep, ramp = nt.nodes.new("ShaderNodeTexCoord"), nt.nodes.new("ShaderNodeSeparateXYZ"), nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (*R.lin(horizon), 1)
    ramp.color_ramp.elements[1].color = (*R.lin(zenith), 1)
    ramp.color_ramp.elements[1].position = 0.75
    ramp.color_ramp.elements.new(0.22).color = (*R.lin(middle), 1)
    nt.links.new(coord.outputs["Generated"], sep.inputs[0])
    nt.links.new(sep.outputs["Z"], ramp.inputs[0])
    nt.links.new(ramp.outputs[0], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = strength
    nt.links.new(bg.outputs[0], out.inputs["Surface"])


# ---------------------------------------------------------------- acting
OFFSTAGE = Vector((0, 0, -60))
SPEED = {"walk": 1.5, "run": 3.4}  # metres a second for an adult


def lane(mark, across, length, bounds):
    """How far (0..length) somebody can travel through `mark` along +-across without hitting the set."""
    for share in (1.0, 0.7, 0.45, 0.25):
        half = length * share / 2
        if all(standable(mark.x + across.x * half * k / 4, mark.y + across.y * half * k / 4, bounds, 0.3) for k in range(-4, 5)):
            return length * share
    return 0.0


def stage_beats(plan, cast, view, bounds):
    """Where everybody is in each beat. Every beat is its own setup (the cut hides the move): walkers cross
    in front of the camera through their marks, everybody else stands on them."""
    across = Vector((-view.y, view.x, 0))
    setups = []
    for b in plan:
        length = b["end"] - b["start"]
        paces = [0.0 if a.get("hidden") else SPEED.get(a["action"], 0.0) * c["scale"] for a, c in zip(b["acts"], cast)]
        pace = max(paces) if paces else 0.0
        way = across * b["side"]
        # people on the move go one behind the other, close enough to share the frame
        lead = cast[min(b.get("subject") or 0, len(cast) - 1)]["mark"]
        reach = lane(lead, way, pace * length, bounds) if pace else 0.0
        places, behind = [], 0
        hugging = [n for n, a in enumerate(b["acts"]) if a["action"] == "hug" and not a.get("hidden")]
        for n, (a, c, p) in enumerate(zip(b["acts"], cast, paces)):
            if a.get("hidden"):
                places.append((OFFSTAGE, OFFSTAGE, 0.0))
            elif p:
                behind += n != b["subject"]
                here = lead - way * (1.15 * behind if n != b["subject"] else 0.0)
                places.append((here - way * reach / 2, here + way * reach / 2, math.degrees(math.atan2(way.x, -way.y))))
            elif len(hugging) == 2 and n in hugging:  # chest to chest, side on to the camera
                other = cast[next(k for k in hugging if k != n)]["mark"]
                out = across if (c["mark"] - other).dot(across) > 0 else -across
                here = (c["mark"] + other) / 2 + out * U * 0.85
                face = view * 0.2 - out
                places.append((here, here, math.degrees(math.atan2(face.x, -face.y))))
            else:
                places.append((c["mark"], c["mark"], c["facing"]))
        setups.append({"places": places, "travel": way * reach})
    return setups


def act_frame(plan, setups, cast, t):
    """Pose the whole cast at time t."""
    i = next((k for k, b in enumerate(plan) if b["start"] <= t < b["end"]), len(plan) - 1)
    b, setup = plan[i], setups[i]
    k = (t - b["start"]) / max(1e-6, b["end"] - b["start"])
    since = t - (b["speech"][0] if b.get("speech") else b["start"])
    for n, c in enumerate(cast):
        a, (p0, p1, facing) = b["acts"][n], setup["places"][n]
        speaking = b.get("speaker") == n and b["speech"][0] <= t < b["speech"][1]
        body = A.body_pose(a["action"], a["emotion"], t, max(0.0, since), n * 1.3)
        R.pose(c["avatar"], body, p0.lerp(p1, min(1.0, k)), facing, c["scale"])
        R.show(c["avatar"], A.face_parts(a["emotion"], speaking, t, n * 5 + 1) | ({"held"} if a["action"] == "hold" else set()), c["shown"])


def constant_interpolation(obj):
    ad = obj.animation_data
    if not ad or not ad.action:
        return
    try:
        curves = ad.action.fcurves
    except AttributeError:  # Blender 5 layered actions
        curves = [fc for layer in ad.action.layers for strip in layer.strips
                  for bag in strip.channelbags for fc in bag.fcurves]
    for fc in curves:
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR"


# ---------------------------------------------------------------- cameras
def clamp_to(bounds, p):
    if not bounds:
        return p
    x0, x1, y0, y1 = bounds
    return Vector((min(max(p.x, x0), x1), min(max(p.y, y0 - 2.0), y1), p.z))


def story_camera(b, setup, cast, view, loc, bounds, vertical):
    """(from, to, look from, look to, lens) for one beat. `view` points from the cast to the main camera.
    The camera travels with whoever is moving; otherwise it creeps in."""
    here = [n for n, a in enumerate(b["acts"]) if not a.get("hidden")] or [0]
    middle_of = [(p0 + p1) / 2 for p0, p1, _ in setup["places"]]
    sit = lambda n: U * 1.5 * cast[n]["scale"] if b["acts"][n]["action"] == "sit" else 0.0
    heads = [middle_of[n] + Vector((0, 0, c["head"] - sit(n))) for n, c in enumerate(cast)]
    s = min(b.get("subject") or 0, len(cast) - 1)
    size, travel, side = cast[s]["scale"], setup["travel"], b["side"]
    across = Vector((-view.y, view.x, 0))
    if b["shot"] in ("establishing", "wide", "two_shot"):
        seen = [heads[n] for n in here]
        middle = sum(seen, Vector()) / len(seen)
        spread = max((abs((h - middle).dot(across)) for h in seen), default=0.0)
        frame = 0.42 if vertical else 1.35      # visible width at one metre, 50 mm
        need = (2 * spread + 1.7) / frame
        reach = need if b["shot"] == "two_shot" else max(need * 1.2, 5.4)
        look = middle + Vector((0, 0, -0.42 * size))
        turn = view * 1.0 + across * side * (0.15 if b["shot"] == "two_shot" else 0.55)
        want = look + turn.normalized() * reach + Vector((0, 0, 0.0 if b["shot"] == "two_shot" else 0.7))
        start, lens = clamp_to(bounds, want), 50
        lens *= max(0.36, min(1.0, (start - look).length / max(0.1, (want - look).length)))
        return start, start.lerp(look, 0.06), look, look, lens
    head = heads[s]
    moving = travel.length > 0.2
    ahead = travel.normalized() if moving else view
    if b["shot"] == "track":
        look, way, reach = head + Vector((0, 0, -0.55 * size)), view + across * side * 0.12, 4.3 * size
        if len(here) > 1:  # walking together: both in the picture
            seen = [heads[n] for n in here]
            look = sum(seen, Vector()) / len(seen) + Vector((0, 0, -0.5 * size))
            reach = max(reach, (max(abs((h - look).dot(across)) for h in seen) * 2 + 1.0) / (0.42 if vertical else 1.35))
    elif b["shot"] == "full":
        look, way, reach = head + Vector((0, 0, -0.62 * size)), ahead + view * (0.55 if moving else 0) + across * side * 0.45, 4.4 * size
    elif b["shot"] == "over" and len(here) > 1:
        other = heads[next(n for n in here if n != s)]
        gap = other - head
        gap.z = 0
        look, way = head + Vector((0, 0, -0.12)), gap.normalized() + view * 0.75
        reach = gap.length + 0.9
    elif b["shot"] == "face":
        look, way, reach = head + Vector((0, 0, -0.10 * size)), ahead * 0.9 + view * 0.6 + across * side * 0.22, 1.9 * size
    else:
        look, way, reach = head + Vector((0, 0, -0.22 * size)), ahead * 0.9 + view * 0.6 + across * side * 0.45, 2.7 * size
    lift = {"low": -0.30, "high": 0.42}.get(b.get("angle"), 0.02) * reach
    if b["shot"] == "full" and b.get("angle") == "low":
        lift = -0.13 * reach
    want = look + way.normalized() * reach + Vector((0, 0, lift))
    want.z = max(want.z, middle_of[s].z + 0.22)
    if bounds and b.get("angle") == "high":
        want.z = min(want.z, 2.45)
    start = clamp_to(bounds, want)
    lens = 50 * max(0.4, min(1.0, (start - look).length / max(0.1, (want - look).length)))
    if not vertical:
        lens *= 0.9
    if moving:
        return start - travel / 2, start + travel / 2, look - travel / 2, look + travel / 2, lens
    return start, start.lerp(look, 0.09 if b["shot"] == "face" else 0.05), look, look, lens


def key_camera(cam, frame, pos, target, lens):
    cam.location = pos
    cam.rotation_euler = (target - pos).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = lens
    cam.keyframe_insert("location", frame=frame)
    cam.keyframe_insert("rotation_euler", frame=frame)
    cam.data.keyframe_insert("lens", frame=frame)


# ---------------------------------------------------------------- render setup
def software_gpu():
    """No real graphics card: OpenGL is emulated on the processor, where EEVEE takes far longer than Cycles."""
    try:
        import gpu  # type: ignore
        if hasattr(gpu, "init"):
            gpu.init()
        name = (gpu.platform.renderer_get() + " " + gpu.platform.vendor_get()).lower()
    except Exception:
        return False
    return any(k in name for k in ("llvmpipe", "softpipe", "swrast", "swiftshader", "software"))


def choose_engine(scene, wanted, quality):
    samples = {"draft": 8, "standard": 24, "high": 64, "maximum": 128}.get(quality, 24)
    if wanted == "eevee" or (wanted == "auto" and not software_gpu()):
        for engine in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
            try:
                scene.render.engine = engine
                scene.eevee.taa_render_samples = {"draft": 16, "standard": 32, "high": 64, "maximum": 128}.get(quality, 32)
                return engine
            except Exception:
                continue
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.render.use_persistent_data = True  # keep the unchanged set in memory between frames
    scene.cycles.max_bounces, scene.cycles.diffuse_bounces, scene.cycles.glossy_bounces = 4, 2, 2
    scene.cycles.caustics_reflective = scene.cycles.caustics_refractive = False
    return "CYCLES"


def main():
    args = sys.argv[sys.argv.index("--") + 1:]
    cfg = json.loads(Path(args[0]).read_text(encoding="utf8"))
    out = Path(args[1])
    frames_dir = out / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)
    report = {"status": "running", "errors": [], "warnings": []}
    try:
        SB.reset()
        preset = L.ALIASES.get(cfg.get("location", "street"), cfg.get("location", "street"))
        if preset not in L.LOCATIONS:
            raise ValueError(f"Unknown location '{preset}'. Available: {', '.join(L.LOCATIONS)}")
        tod = cfg.get("timeOfDay", "day") if cfg.get("timeOfDay") in SB.SUN else "day"
        kit = S.Kit(random.Random(int(cfg.get("seed", 7))))
        loc = L.LOCATIONS[preset](kit, tod == "night")
        elev, strength, color = SB.SUN[tod]
        if cfg.get("look", "golden") == "golden" and tod == "day":
            elev, color = 24, (1.0, 0.86, 0.68)  # low warm sun, long shadows: the story-video look
        if strength > 0:
            sun = bpy.data.objects.new("BT_Sun", bpy.data.lights.new("BT_Sun", "SUN"))
            sun.data.energy, sun.data.color = strength * (1.4 if loc.interior else 1.0), color
            bpy.context.scene.collection.objects.link(sun)
            sun.rotation_euler = (math.radians(90 - elev), 0, math.radians(35 if not loc.interior else 160))
        SB.sky(tod, loc.interior)
        if not loc.interior and cfg.get("look", "golden") == "golden":
            toy_sky(tod)
            if tod == "day":
                sun.data.energy, sun.data.angle = 3.3, math.radians(1.2)
        if cfg.get("look", "golden") == "golden" and loc.interior:
            # indoors, the warm look comes from the room's own lamps
            for light in bpy.data.lights:
                if light.type in ("POINT", "AREA", "SPOT"):
                    light.color = (light.color[0], light.color[1] * 0.94, light.color[2] * 0.84)
        scene = bpy.context.scene
        fps = int(cfg.get("fps", 30))
        scene.render.fps = fps
        intro, outro = float(cfg.get("intro", A.INTRO_SECONDS)), float(cfg.get("outro", A.OUTRO_SECONDS))
        chars = cfg.get("characters", []) or []
        if not chars:
            raise ValueError("No characters given.")
        names = [c["name"] for c in chars]
        vertical = bool(cfg.get("vertical"))
        plan = cfg.get("plan") or A.plan_from_lines(cfg.get("lines", []) or [], names, intro, outro, 2.6 if vertical else None)
        total = A.duration(plan)
        frames = max(1, int(round(total * fps)))
        scene.frame_start, scene.frame_end = 1, frames
        # stage: marks side by side across the main camera's view, as far apart as the room allows
        cam_pos = Vector(loc.camera.get("pos", (0, -8, 1.7)))
        bounds = SB.room_bounds() if loc.interior else None
        layout = None
        for gap in (1.7, 1.45, 1.25):
            layout = SB.stage_characters(loc, [{} for _ in chars], cam_pos, "conversation", gap=gap)
            if all(standable(x, y, bounds) for x, y, _ in layout):
                break
        centre = [sum(p[k] for p in layout) / len(layout) for k in (0, 1)]
        view = Vector((cam_pos.x - centre[0], cam_pos.y - centre[1], 0))
        view = view.normalized() if view.length > 1e-6 else Vector((0, -1, 0))
        layout = clear_stage(layout, view, bounds)
        cast = []
        to_camera = math.degrees(math.atan2(view.x, -view.y))
        for i, c in enumerate(chars):
            look = A.avatar_look(c.get("spec") or {})
            x, y, facing = layout[i]
            # turned towards each other, but never so far that the audience loses the face
            aside = (facing - to_camera + 180) % 360 - 180
            facing = to_camera + max(-28.0, min(28.0, aside))
            cast.append({"mark": Vector((x, y, SB.floor_height(x, y))), "facing": facing, "look": look, "scale": look["scale"],
                         "head": (A.JOINTS["Head"][2] + 0.6) * U * look["scale"], "shown": {}, "name": c["name"]})
        setups = stage_beats(plan, cast, view, bounds)  # reads the empty set, so before the avatars exist
        if bounds:
            close_open_side(bounds)
            # rooms are lit from above and behind the cast: a soft light from the camera side shows the faces
            fill = bpy.data.objects.new("BT_Fill", bpy.data.lights.new("BT_Fill", "AREA"))
            fill.data.energy, fill.data.size, fill.data.color = 110 if tod == "night" else 70, 2.5, (1.0, 0.95, 0.88)
            fill.data.use_shadow = False
            stage = sum((c["mark"] for c in cast), Vector()) / len(cast) + Vector((0, 0, 1.1))
            fill.location = stage + view * 4.2 + Vector((0, 0, 0.9))
            fill.rotation_euler = (stage - fill.location).to_track_quat("-Z", "Y").to_euler()
            bpy.context.scene.collection.objects.link(fill)
        for i, c in enumerate(cast):
            c["avatar"] = R.build_avatar(c["name"], c["look"], i)
        # acting, keyed per frame
        step = max(1, int(cfg.get("frameStep", 1)))
        for f in range(1, frames + 1, step):
            scene.frame_set(f)
            act_frame(plan, setups, cast, (f - 1) / fps)
        for c in cast:
            constant_interpolation(c["avatar"]["rig"])
        # one camera, cut on beat boundaries; focus follows what the shot is about
        cam = bpy.data.objects.new("BT_AnimCam", bpy.data.cameras.new("BT_AnimCam"))
        focus = bpy.data.objects.new("BT_Focus", None)
        for o in (cam, focus):
            scene.collection.objects.link(o)
        scene.camera = cam
        cam.data.dof.use_dof = True
        cam.data.dof.aperture_fstop = 5.6
        cam.data.dof.focus_object = focus
        rigs = {c["avatar"]["rig"].name for c in cast}
        shots = []
        for b, setup in zip(plan, setups):
            f0 = int(round(b["start"] * fps)) + 1
            f1 = max(f0, int(round(b["end"] * fps)))
            p0, p1, look0, look1, lens = story_camera(b, setup, cast, view, loc, bounds, vertical)
            fixed = SB.unblock_camera(scene, look0, p0, lambda o: o.name in rigs or (o.parent is not None and o.parent.name in rigs) or o.name.startswith("BT_"), ())
            if fixed is not p0:
                p0, p1 = fixed, fixed + (p1 - p0)
                report["warnings"].append(f"camera moved for a clear view at frame {f0}")
            for f, pos, look in ((f0, p0, look0), (f1, p1, look1)):
                key_camera(cam, f, pos, look, lens)
                focus.location = look
                focus.keyframe_insert("location", frame=f)
            shots.append({"from": f0, "to": f1, "shot": b["shot"], "subject": names[b["subject"]] if b.get("subject") is not None else None,
                          "acting": [f"{a['action']}/{a['emotion']}" for a in b["acts"]], "text": b["text"]})
        constant_interpolation(cam)
        constant_interpolation(focus)
        engine = choose_engine(scene, cfg.get("engine", "auto"), cfg.get("quality", "standard"))
        scene.render.resolution_x = int(cfg.get("width", 1920))
        scene.render.resolution_y = int(cfg.get("height", 1080))
        scene.render.image_settings.file_format = "PNG"
        scene.render.filepath = str(frames_dir / "frame_")
        scene.render.use_file_extension = True
        scene.render.use_overwrite = not cfg.get("resume")  # resume: keep the frames that are already there
        # flat, saturated toy colour: the plain display transform keeps yellow yellow, AgX washes it out
        scene.view_settings.view_transform = "Standard"
        scene.view_settings.exposure = float(cfg.get("exposure", (0.05 if tod == "night" else 0.0) if loc.interior else 0.0))
        try:
            scene.view_settings.look = "Medium High Contrast"
        except TypeError:
            pass
        bpy.ops.wm.save_as_mainfile(filepath=str(out / "animation.blend"), copy=True)
        if cfg.get("stills"):  # proof sheet: one frame from the middle of each shot
            choose_engine(scene, "cycles", "draft")
            for k, shot in enumerate(shots):
                scene.frame_set((shot["from"] + shot["to"]) // 2)
                scene.render.filepath = str(out / f"still_{k:02d}.png")
                bpy.ops.render.render(write_still=True)
        elif cfg.get("render", True):
            try:
                bpy.ops.render.render(animation=True)
            except Exception as exc:  # EEVEE needs a GPU context; fall back to Cycles
                if engine == "CYCLES":
                    raise
                report["warnings"].append(f"{engine} could not render here ({exc}); rendered with Cycles instead.")
                engine = choose_engine(scene, "cycles", cfg.get("quality", "standard"))
                bpy.ops.render.render(animation=True)
        report.update({"status": "succeeded", "engine": engine, "fps": fps, "frames": frames, "duration": total,
                       "audioOffset": intro, "framesDir": str(frames_dir), "framePattern": "frame_%04d.png",
                       "blend": str(out / "animation.blend"), "location": preset, "timeOfDay": tod, "shots": shots,
                       "cast": [{"name": n, "look": {k: v for k, v in c["look"].items()}} for n, c in zip(names, cast)]})
    except Exception as exc:
        report["status"] = "failed"
        report["errors"].append(f"{type(exc).__name__}: {exc}")
        report["traceback"] = traceback.format_exc()[-3000:]
    (out / "anim-report.json").write_text(json.dumps(report, indent=2), encoding="utf8")
    print("ANIM_STATUS=" + report["status"])


if __name__ == "__main__":
    main()
