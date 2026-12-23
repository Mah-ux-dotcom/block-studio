"""Draws the moments run.ts exported, in Blender: a look at framing, poses, faces and set, NOT at Roblox's own
lighting.  blender --background --python view.py -- <out.txt> <folder> [height=480]"""
import math
import sys
import bpy  # type: ignore
from mathutils import Matrix, Vector  # type: ignore

src, folder, *rest = sys.argv[sys.argv.index("--") + 1:]
height = int(rest[0]) if rest else 480
FLIP = Matrix(((-1, 0, 0), (0, 0, 1), (0, 1, 0)))  # Roblox (y up, facing -z) to Blender (z up, facing -y)
nums = lambda s: [float(v) for v in s.split(",")]


def matrix(c):
    m = (FLIP @ Matrix((c[3:6], c[6:9], c[9:12]))).to_4x4()
    m.translation = FLIP @ Vector(c[:3])
    return m


def material(rgb, glow, cache={}):
    key = (*[round(v, 3) for v in rgb], glow)
    if key not in cache:
        m = bpy.data.materials.new("m")
        m.use_nodes = True
        b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        b.inputs["Base Color"].default_value = (*[v ** 2.2 for v in rgb], 1)
        b.inputs["Roughness"].default_value = 0.6
        cache[key] = m
    return cache[key]


def mesh(verts, faces, mat, world):
    me = bpy.data.meshes.new("p")
    me.from_pydata(verts, [], faces)
    me.materials.append(mat)
    o = bpy.data.objects.new("p", me)
    o.matrix_world = world
    bpy.context.scene.collection.objects.link(o)
    return o


def capsule(w, h, n=8):
    r, out = min(w, h) / 2, []
    for cx, cy, a0 in ((w / 2 - r, h / 2 - r, 0), (r - w / 2, h / 2 - r, 90), (r - w / 2, r - h / 2, 180), (w / 2 - r, r - h / 2, 270)):
        out += [(cx + r * math.cos(math.radians(a0 + 90 * k / n)), cy + r * math.sin(math.radians(a0 + 90 * k / n))) for k in range(n + 1)]
    return out


frames, cur = [], None
for raw in open(src, encoding="utf8"):
    f = raw.rstrip("\n").split("|")
    if f[0] == "FRAME":
        cur = {"t": f[1], "cam": nums(f[2]), "fov": float(f[3]), "text": f[4], "parts": []}
        frames.append(cur)
    elif f[0] == "P" and cur:
        cur["parts"].append((f[1], nums(f[2]), nums(f[3]), nums(f[4]), f[5] == "true", []))
    elif f[0] == "M" and cur:
        cur["parts"][-1][5].append(f)

BOX = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
for i, fr in enumerate(frames):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    material.__defaults__[0].clear()
    sc = bpy.context.scene
    for shape, cf, size, rgb, glow, marks in fr["parts"]:
        x, y, z = (s / 2 for s in size)
        world, mat = matrix(cf), material(rgb, glow)
        if shape == "ball":
            v, fc, n, m = [], [], 16, 9
            for a in range(m + 1):
                for b in range(n):
                    p, q = math.pi * a / m, 2 * math.pi * b / n
                    v.append((x * math.sin(p) * math.cos(q), y * math.cos(p), z * math.sin(p) * math.sin(q)))
            fc = [(a * n + b, a * n + (b + 1) % n, (a + 1) * n + (b + 1) % n, (a + 1) * n + b) for a in range(m) for b in range(n)]
            for poly in mesh(v, fc, mat, world).data.polygons:
                poly.use_smooth = True
        elif shape == "wedge":
            mesh([(-x, -y, -z), (x, -y, -z), (-x, -y, z), (x, -y, z), (-x, y, z), (x, y, z)], [(0, 1, 3, 2), (2, 3, 5, 4), (0, 4, 5, 1), (0, 2, 4), (1, 5, 3)], mat, world)
        else:
            mesh([(a, b, c) for a in (-x, x) for b in (-y, y) for c in (-z, z)], BOX, mat, world)
        for k, (_, px, py, w, h, rot, mc, text, rounded, cut, cw, ch) in enumerate(marks):
            px, py, w, h, rot, cw, ch = map(float, (px, py, w, h, rot, cw, ch))
            if text:
                pts = [((w if j % 2 == 0 else w * 0.45) / 2 * math.sin(math.pi * j / 5), -(w if j % 2 == 0 else w * 0.45) / 2 * math.cos(math.pi * j / 5)) for j in range(10)]
            else:
                pts = capsule(w, h) if rounded == "true" else [(w / 2, h / 2), (-w / 2, h / 2), (-w / 2, -h / 2), (w / 2, -h / 2)]
            if cut:
                pts = [(a, max(0, b) if cut == "bottom" else min(0, b)) for a, b in pts]
                if cut == "top":
                    py += 0
            r = math.radians(rot)
            pts = [(px + a * math.cos(r) - b * math.sin(r), py + a * math.sin(r) + b * math.cos(r)) for a, b in pts]
            # the canvas of a front face: its x runs towards the part's -X, seen from the front
            mesh([((0.5 - a / cw) * size[0], (0.5 - b / ch) * size[1], -z - 0.004 * (k + 1)) for a, b in pts], [tuple(range(len(pts)))], material(nums(mc), False), world)
    cam = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    m = matrix(fr["cam"])
    cam.matrix_world = Matrix.Translation(m.translation) @ (FLIP @ Matrix((fr["cam"][3:6], fr["cam"][6:9], fr["cam"][9:12]))).to_4x4()
    cam.data.sensor_fit, cam.data.angle = "VERTICAL", math.radians(fr["fov"])
    cam.data.clip_end = 1000
    sun = bpy.data.objects.new("s", bpy.data.lights.new("s", "SUN"))
    sun.data.energy, sun.rotation_euler = 3, (math.radians(50), 0, math.radians(35))
    sc.collection.objects.link(sun)
    sc.world = bpy.data.worlds.new("w")
    sc.world.use_nodes = True
    sc.world.node_tree.nodes["Background"].inputs[0].default_value = (0.35, 0.6, 1, 1)
    sc.world.node_tree.nodes["Background"].inputs[1].default_value = 0.8
    sc.render.engine, sc.cycles.samples, sc.cycles.use_denoising = "CYCLES", 4, True
    sc.view_settings.view_transform = "Standard"
    sc.render.resolution_x, sc.render.resolution_y = height * 9 // 16, height
    sc.render.filepath = f"{folder}/play_{i:02d}.png"
    bpy.ops.render.render(write_still=True)
    print("VIEW", i, fr["t"], fr["text"], len(fr["parts"]), flush=True)
