"""Prototype preview, run with the bpy module: python show.py <existing output folder>"""
import sys,time,math; sys.path.insert(0,sys.path[0] or "."); import bpy,numpy as np
from mathutils import Vector
import mold,moulded_man as man
S=sys.argv[1]
bpy.ops.wm.read_factory_settings(use_empty=True); sc=bpy.context.scene
def mat(n,c,r=.6):
    m=bpy.data.materials.new(n); m.use_nodes=True; b=[x for x in m.node_tree.nodes if x.type=="BSDF_PRINCIPLED"][0]; b.inputs["Base Color"].default_value=(*c,1); b.inputs["Roughness"].default_value=r; return m
clay=mat("clay",(.62,.40,.30))
def mesh(n,v,f,x=0):
    me=bpy.data.meshes.new(n); me.from_pydata(v.tolist(),[],f.tolist()); me.shade_smooth(); o=bpy.data.objects.new(n,me); sc.collection.objects.link(o); me.materials.append(clay); o.location.x=x
    s=o.modifiers.new("s","SMOOTH"); s.factor=.5; s.iterations=3; return o
t=time.time()
fig=man.figure(); CUT=1.60
v,f=mold.skin(*mold.field(fig,(-.62,-.24,-.02),(.62,.19,CUT),.004)); mesh("body",v,f); n1=len(v)
v,f=mold.skin(*mold.field(fig,(-.12,-.13,CUT-.012),(.12,.13,1.875),.0012)); mesh("head",v,f)
print("moulded in",round(time.time()-t,1),"s",n1,len(v))
def ball(c,r,m,sc_=(1,1,1)):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r,location=c,segments=48,ring_count=24); o=bpy.context.object; o.scale=sc_; o.data.shade_smooth(); o.data.materials.append(m)
for s in(1,-1):
    ball((s*.0315,-.0715,1.736),.0126,mat("w",(.85,.85,.85),.2)); ball((s*.0310,-.0787,1.7362),.0058,mat("i",(.03,.02,.02),.2))
if len(sys.argv)>2:
    with bpy.data.libraries.load(sys.argv[2]) as (a,b): b.objects=a.objects
    for o in b.objects:
        if o and o.type=="MESH" and not o.hide_render: sc.collection.objects.link(o) if o.name not in sc.collection.objects else 0
        elif o and o.type=="ARMATURE": sc.collection.objects.link(o); o.location.x+=1.6
def light(loc,e,size,col=(1,1,1)):
    l=bpy.data.lights.new("l","AREA"); l.energy=e; l.size=size; l.color=col; o=bpy.data.objects.new("l",l); sc.collection.objects.link(o); o.location=loc; o.rotation_euler=(Vector((0,0,1.2))-Vector(loc)).to_track_quat("-Z","Y").to_euler()
light((-2,-2,3),140,.7); light((2.5,-1,1.5),25,2,(.8,.9,1)); light((1,2.5,2.5),120,1)
sc.world=bpy.data.worlds.new("w"); sc.world.use_nodes=True; sc.world.node_tree.nodes["Background"].inputs[0].default_value=(.22,.23,.25,1)
sc.render.engine="CYCLES"; sc.cycles.samples=24; sc.cycles.use_denoising=True; sc.view_settings.view_transform="Standard"
cam=bpy.data.objects.new("c",bpy.data.cameras.new("c")); sc.collection.objects.link(cam); sc.camera=cam
def shot(n,at,ang,d,lens,w,h,z=0):
    at=Vector(at); a=math.radians(ang); cam.location=at+Vector((math.sin(a)*d,-math.cos(a)*d,z)); cam.rotation_euler=(at-cam.location).to_track_quat("-Z","Y").to_euler(); cam.data.lens=lens
    sc.render.resolution_x=w; sc.render.resolution_y=h; sc.render.filepath=f"{S}/{n}.png"; bpy.ops.render.render(write_still=True)
shot("b0",(0,0,.94),0,6,100,420,760); shot("b1",(0,0,.94),35,6,100,420,760); shot("b2",(0,0,.94),180,6,100,420,760)
shot("f0",(0,-.02,1.735),0,1.4,135,420,480); shot("f1",(0,-.02,1.735),38,1.4,135,420,480); shot("f2",(0,-.02,1.735),90,1.4,135,420,480)
