"""Line-art model sheet of a built character (TECH_GOALS.md goals 1 and 3): flat two-tone cel, Freestyle
ink, the brows and upper lash line in black and a dark iris, front, 3/4 and side, full body and head.
blender --background <Character.blend> --python ink_sheet.py -- <out prefix>   (writes <prefix>-ifront.png, ...)
It changes the materials of the opened file in memory only; nothing is saved."""
import bpy, sys, math
from mathutils import Vector
out = sys.argv[sys.argv.index('--') + 1]
sc = bpy.context.scene
for o in list(sc.objects):
    if o.type in ('CAMERA', 'LIGHT'): bpy.data.objects.remove(o)
meshes = [o for o in sc.objects if o.type == 'MESH' and o.visible_get()]
zs = [(o.matrix_world @ Vector(c)).z for o in meshes for c in o.bound_box]
top, bot = max(zs), min(zs); H = top - bot
# toon material: diffuse -> 2 tones (white / cool grey), emitted flat
m = bpy.data.materials.new('Toon'); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
geo = nt.nodes.new('ShaderNodeNewGeometry'); dot = nt.nodes.new('ShaderNodeVectorMath'); dot.operation = 'DOT_PRODUCT'
LD = Vector((-0.72, -0.5, 0.48)).normalized(); dot.inputs[1].default_value = LD   # a strong side light, as manhwa lights muscle
ramp = nt.nodes.new('ShaderNodeValToRGB'); ramp.color_ramp.interpolation = 'CONSTANT'
ramp.color_ramp.elements[0].color = (0.62, 0.63, 0.68, 1); ramp.color_ramp.elements[1].position = 0.25
ramp.color_ramp.elements[1].color = (1, 1, 1, 1)
nt.links.new(geo.outputs['Normal'], dot.inputs[0]); nt.links.new(dot.outputs['Value'], ramp.inputs[0])
em = nt.nodes.new('ShaderNodeEmission'); o_ = nt.nodes.new('ShaderNodeOutputMaterial')
nt.links.new(ramp.outputs[0], em.inputs[0]); nt.links.new(em.outputs[0], o_.inputs[0])
# the drawn eye: only the upper lash line (the lower lashes would close the eye in ink)
import bmesh
for o in sc.objects:
    if o.type == 'MESH' and 'lash' in o.name.lower():
        bm = bmesh.new(); bm.from_mesh(o.data)
        mw = o.matrix_world
        for side in (1, -1):
            vs = [v for v in bm.verts if (mw @ v.co).x * side > 0]
            if not vs: continue
            zs_ = sorted((mw @ v.co).z for v in vs); mz = zs_[len(zs_) // 2]
            bmesh.ops.delete(bm, geom=[v for v in vs if (mw @ v.co).z < mz - 0.001], context='VERTS')
        bm.to_mesh(o.data); bm.free()
sc.render.engine = 'CYCLES'; sc.cycles.samples = 4; sc.cycles.device = 'CPU'
ink = bpy.data.materials.new('Ink'); ink.use_nodes = True; e2 = ink.node_tree.nodes.new('ShaderNodeEmission')
e2.inputs[0].default_value = (0.03, 0.03, 0.04, 1)
ink.node_tree.links.new(e2.outputs[0], ink.node_tree.nodes['Material Output'].inputs[0])
# eyes: white with a dark iris where the eyeball faces forward (the drawn eye's black)
eye = bpy.data.materials.new('Eye'); eye.use_nodes = True; en = eye.node_tree; en.nodes.clear()
g2 = en.nodes.new('ShaderNodeNewGeometry'); d2 = en.nodes.new('ShaderNodeVectorMath'); d2.operation = 'DOT_PRODUCT'
d2.inputs[1].default_value = (0, -1, 0)
r2 = en.nodes.new('ShaderNodeValToRGB'); r2.color_ramp.interpolation = 'CONSTANT'
r2.color_ramp.elements[0].color = (1, 1, 1, 1); r2.color_ramp.elements[1].position = 0.9
r2.color_ramp.elements[1].color = (0.05, 0.05, 0.06, 1)
e3 = en.nodes.new('ShaderNodeEmission'); o3 = en.nodes.new('ShaderNodeOutputMaterial')
en.links.new(g2.outputs['Normal'], d2.inputs[0]); en.links.new(d2.outputs['Value'], r2.inputs[0])
en.links.new(r2.outputs[0], e3.inputs[0]); en.links.new(e3.outputs[0], o3.inputs[0])
for o in sc.objects:
    if o.type not in ('MESH', 'CURVES', 'CURVE'): continue
    if o.type == 'MESH' and any(k in o.name.lower() for k in ('low-poly', 'high-poly', 'eyeball')):
        o.data.materials.clear(); o.data.materials.append(eye); continue
    dark = any(k in o.name.lower() for k in ('brow', 'lash'))
    mat = ink if dark else m
    if hasattr(o.data, 'materials'):
        o.data.materials.clear(); o.data.materials.append(mat)
        for sl in o.material_slots: sl.link = 'DATA'
sun = bpy.data.objects.new('Sun', bpy.data.lights.new('Sun', 'SUN')); sc.collection.objects.link(sun)
sun.data.energy = 3; sun.rotation_euler = (math.radians(50), 0, math.radians(-35))
sc.world = sc.world or bpy.data.worlds.new('World'); sc.world.use_nodes = True; bg = sc.world.node_tree.nodes.get('Background'); bg.inputs[0].default_value = (1, 1, 1, 1); bg.inputs[1].default_value = 0.0
sc.render.film_transparent = True
sc.render.use_freestyle = True; sc.render.line_thickness_mode = 'ABSOLUTE'; sc.render.line_thickness = 1.6
vl = sc.view_layers[0]; vl.use_freestyle = True
fs = vl.freestyle_settings; fs.crease_angle = math.radians(128)
ls = fs.linesets[0] if fs.linesets else fs.linesets.new('L')
ls.select_by_visibility = True
for f in ('select_silhouette', 'select_border', 'select_crease', 'select_contour', 'select_external_contour'):
    setattr(ls, f, True)
ls.linestyle = ls.linestyle or bpy.data.linestyles.new('Ink'); ls.linestyle.color = (0.05, 0.05, 0.07); ls.linestyle.thickness = 1.6
cam = bpy.data.objects.new('C', bpy.data.cameras.new('C')); sc.collection.objects.link(cam); sc.camera = cam
cam.data.type = 'ORTHO'; sc.render.resolution_y = 1400; sc.view_settings.view_transform = 'Standard'
def _muscle_lines(path):
    """The drawn anatomy lines (muscle_lines.py, the same as in panels) inked over the render."""
    try:
        import numpy as np
        sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__)))
        import muscle_lines as MU
        cov, _sh, n = MU.draw(sc, cam)
    except Exception as e:  # noqa: BLE001 - the sheet still has its contours without them
        print("muscle lines skipped:", e)
        return
    if not n:
        return
    img = bpy.data.images.load(path)
    W_, H_ = img.size
    px = np.array(img.pixels[:], dtype=np.float32).reshape(H_, W_, 4)
    c = np.clip(np.flipud(cov), 0, 1)[..., None]
    px[..., :3] = px[..., :3] * (1 - c) + np.array([0.05, 0.05, 0.07]) * c
    px[..., 3:] = np.maximum(px[..., 3:], c)
    img.pixels = px.ravel().tolist()
    img.save()
    bpy.data.images.remove(img)


def shot(name, yaw, focus, scale, w, pitch=0):
    sc.render.resolution_x = w; cam.data.ortho_scale = scale
    a = math.radians(yaw); p = math.radians(pitch)
    dv = Vector((math.sin(a) * math.cos(p), -math.cos(a) * math.cos(p), math.sin(p)))
    cam.location = focus + dv * 8; cam.rotation_euler = (-dv).to_track_quat('-Z', 'Y').to_euler()
    path = out + '-' + name + '.png'
    sc.render.filepath = path; bpy.ops.render.render(write_still=True)
    _muscle_lines(path)
mid = Vector((0, 0, bot + H / 2))
for n, y in (('ifront', 0), ('iq', 35)): shot(n, y, mid, H * 1.05, 800)
head = Vector((0, 0, top - H / 13))
for n, y in (('ihfront', 0), ('ihq', 30), ('ihside', 90)): shot(n, y, head, H / 4.2, 1000)
chest = Vector((0, 0, top - H * 0.27))
for n, y in (('itorso', 0), ('itorsoq', 35), ('iback', 180)): shot(n, y, chest, H * 0.42, 1000)
