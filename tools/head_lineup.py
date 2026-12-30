"""run_blender.py head_lineup.py <out folder> <front|side|back|three|clay|talk> : all species in two rows."""
import bpy, sys, os, math, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from head_model import build; from face_species import SPECIES; from mathutils import Vector
OUT,MODE=sys.argv[sys.argv.index('--')+1:][:2]; bpy.ops.wm.read_factory_settings(use_empty=True); sc=bpy.context.scene
names=list(SPECIES); LABEL=dict(human='Human'); DEG=dict(front=0,clay=0,talk=-14,side=90,back=180,three=32)[MODE]
cloth=bpy.data.materials.new('cloth'); cloth.use_nodes=True; b=cloth.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value=(.045,.06,.075,1); b.inputs['Roughness'].default_value=.85
txt=bpy.data.materials.new('t'); txt.use_nodes=True; b=txt.node_tree.nodes['Principled BSDF']; b.inputs['Emission Color'].default_value=(.8,.85,.9,1); b.inputs['Emission Strength'].default_value=.7
for n,name in enumerate(names):
    s=SPECIES[name]['head']; H=s.get('height',.112); nk=s.get('neck',.052); z0=-H-(.045 if name=='oshene' else .02); x=(n%6)*.31; z=-(n//6)*.47
    o=build(name,clay=MODE=='clay',floor=z0-.03); top=z-.17; o.location=(x,0,top-z0); o.rotation_euler=(0,0,math.radians(DEG))
    q=np.linspace(0,2*np.pi,64,endpoint=False); wide=nk/.052*.10
    prof=[(nk+.0015,1,-.03),(nk+.002,1,-.002),(nk+.005,1,.002),(nk+.008,1,-.001),(nk+.011,.98,-.02),(nk+.03,.85,-.03),(nk+wide*.62,.66,-.044),(nk+wide*.95,.6,-.066),(nk+wide*1.05,.58,-.1)]
    v=[p for a,f,c in prof for p in zip(a*np.cos(q),a*f*np.sin(q)+.012,0*q+z0+c)]
    me=bpy.data.meshes.new('c'); me.from_pydata([tuple(map(float,p)) for p in v],[],[(i*64+j,i*64+(j+1)%64,(i+1)*64+(j+1)%64,(i+1)*64+j) for i in range(8) for j in range(64)]); me.materials.append(cloth); me.shade_smooth()
    c=bpy.data.objects.new('c',me); sc.collection.objects.link(c); c.location=o.location; c.rotation_euler=o.rotation_euler
    t=bpy.data.curves.new('t','FONT'); t.body=LABEL.get(name,name.capitalize()); t.size=.024; t.align_x='CENTER'; t.materials.append(txt); to=bpy.data.objects.new('t',t); sc.collection.objects.link(to); to.location=(x,-.3,z-.302); to.rotation_euler=(math.pi/2,0,0)
    tr=o.data.shape_keys.animation_data.nla_tracks
    for a in tr:
        a.mute=MODE!='talk'
        for st in a.strips: st.frame_start+=0; 
    if MODE=='talk':
        a,b2=tr['Mouth_Talk'].strips[0],tr['Blink'].strips[0]; a.repeat=3; b2.repeat=4
        off=(n*7)%40; a.frame_start-=off; a.frame_end-=0; b2.frame_start-=(n*17)%60; a.extrapolation=b2.extrapolation='NOTHING'
    if n<1: bpy.context.view_layer.update(); print('MODEL',name,sum(len(p.vertices)-2 for p in o.data.polygons),len(o.data.shape_keys.key_blocks))
w=bpy.data.worlds.new('w'); sc.world=w; w.use_nodes=True; w.node_tree.nodes['Background'].inputs[0].default_value=(.10,.115,.14,1); w.node_tree.nodes['Background'].inputs[1].default_value=1.3
for d,e,cl in (((.5,.75,-.6),2.6,(1,.95,.88)),((-.8,.4,-.1),.8,(.75,.85,1)),((-.2,-.8,-.5),1.6,(.8,.9,1))):
    l=bpy.data.lights.new('l','SUN'); l.energy=e; l.angle=.25; l.color=cl; o=bpy.data.objects.new('l',l); sc.collection.objects.link(o); o.rotation_euler=Vector(d).to_track_quat('-Z','Y').to_euler()
cam=bpy.data.objects.new('c',bpy.data.cameras.new('c')); sc.collection.objects.link(cam); sc.camera=cam; cam.data.lens=200; cam.location=(.775,-10.9,-.275); cam.rotation_euler=(math.pi/2,0,0); cam.data.sensor_width=36
sc.render.engine='BLENDER_EEVEE_NEXT'; sc.eevee.taa_render_samples=16 if MODE=='talk' else 48; sc.render.resolution_x,sc.render.resolution_y=(1600,900) if MODE=='talk' else (1920,1080)
sc.view_settings.view_transform='AgX'; sc.view_settings.look='AgX - Medium High Contrast'
if MODE=='talk':
    sc.render.fps=24; sc.frame_start,sc.frame_end=1,168; sc.render.filepath=OUT+'/talk/f_'; bpy.ops.render.render(animation=True)
else:
    sc.render.filepath=f'{OUT}/heads_{MODE}.png'; bpy.ops.render.render(write_still=True)
    if MODE=='front':
        for ob in sc.objects: ob.select_set(ob.name=='brannoc_Head')
        bpy.ops.export_scene.gltf(filepath=OUT+'/test_head.glb',use_selection=True,export_animation_mode='NLA_TRACKS',export_morph=True)
