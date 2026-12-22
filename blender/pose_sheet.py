"""Pose sheet of a built character: every shot pose (poses.SHOT_POSES), front and 3/4, in line art,
to check the body deforms cleanly in each (shoulders, elbows, armpits) before it goes into panels.

blender --background <Character.blend> --python pose_sheet.py -- <out.png> [pose,pose,...]
"""
import math
import os
import sys

import bpy  # type: ignore
from mathutils import Vector  # type: ignore

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import poses as PZ  # noqa: E402

args = sys.argv[sys.argv.index("--") + 1:]
out = args[0]
names = args[1].split(",") if len(args) > 1 else [n for n in PZ.SHOT_POSES]
sc = bpy.context.scene
rig = next(o for o in sc.objects if o.type == "ARMATURE")
for o in list(sc.objects):
    if o.type in ("CAMERA", "LIGHT"):
        bpy.data.objects.remove(o)
sc.render.engine = "BLENDER_WORKBENCH"
sc.display.shading.light = "STUDIO"
sc.display.shading.color_type = "SINGLE"
sc.display.shading.single_color = (0.85, 0.85, 0.87)
sc.render.film_transparent = False
sc.world = sc.world or bpy.data.worlds.new("W")
sc.world.color = (1, 1, 1)
sc.render.use_freestyle = True
sc.render.line_thickness_mode = "ABSOLUTE"
sc.render.line_thickness = 1.3
vl = sc.view_layers[0]
vl.use_freestyle = True
fs = vl.freestyle_settings
ls = fs.linesets[0] if fs.linesets else fs.linesets.new("L")
ls.linestyle = ls.linestyle or bpy.data.linestyles.new("Ink")
ls.linestyle.color = (0.05, 0.05, 0.07)
cam = bpy.data.objects.new("C", bpy.data.cameras.new("C"))
sc.collection.objects.link(cam)
sc.camera = cam
cam.data.type = "ORTHO"
sc.render.resolution_x, sc.render.resolution_y = 420, 560
meshes = [o for o in sc.objects if o.type == "MESH" and o.visible_get()]
saved = PZ.save_pose(rig)
tiles = []
for name in names:
    PZ.restore_pose(rig, saved)
    PZ.apply_pose(rig, name)
    print("POSE", name, rig.get("bt_last_pose"))
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    zs = []
    for o in meshes:
        ev = o.evaluated_get(dg)
        zs += [(ev.matrix_world @ Vector(c)).z for c in ev.bound_box]
    top, bot = max(zs), min(zs)
    H = top - bot
    cam.data.ortho_scale = H * 1.15
    for yaw in (0, 35, 90):
        a = math.radians(yaw)
        focus = Vector((0, 0, bot + H / 2))
        cam.location = focus + Vector((math.sin(a) * 10, -math.cos(a) * 10, 0))
        cam.rotation_euler = (math.radians(90), 0, a)
        p = out + f".{name}.{yaw}.png"
        sc.render.filepath = p
        bpy.ops.render.render(write_still=True)
        tiles.append((name, yaw, p))
# one sheet
import numpy as np  # noqa: E402
imgs = []
for _n, _y, p in tiles:
    im = bpy.data.images.load(p)
    a = np.array(im.pixels[:], dtype=np.float32).reshape(im.size[1], im.size[0], 4)
    imgs.append(a)
    bpy.data.images.remove(im)
    os.remove(p)
views = 3
rows = len(imgs) // views
h, w = imgs[0].shape[:2]
sheet = np.ones((h * rows, w * views, 4), np.float32)
for i, a in enumerate(imgs):
    r, c = divmod(i, views)
    y0 = (rows - 1 - r) * h            # Blender images start at the bottom row
    sheet[y0:y0 + h, c * w:(c + 1) * w] = a
img = bpy.data.images.new("sheet", w * views, h * rows, alpha=True)
img.pixels = sheet.ravel().tolist()
img.filepath_raw = out
img.file_format = "PNG"
img.save()
print("POSE_SHEET", out, [t[0] for t in tiles[::3]])
