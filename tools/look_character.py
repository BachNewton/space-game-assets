"""run_blender.py look_character.py <out.png> <char.glb> [more.glb...] : a checking sheet. Per character: head front, three-quarter,
side, back, neck from below, then whole body in Idle, Walk, Sit, Talk and Aim with the mouth open."""
import bpy, sys, math, numpy as np
from mathutils import Vector
a=sys.argv[sys.argv.index('--')+1:]; OUT,files=a[0],a[1:]
SHOTS=[('Idle',0,1,'h'),('Idle',35,1,'h'),('Idle',90,1,'h'),('Idle',180,1,'h'),('Talk',20,20,'n'),('Idle',0,1,'b'),('Walk',60,8,'b'),('Sit',60,999,'b'),('Talk',20,40,'b'),('Aim',60,10,'b')]
W,H=400,520; import os
sheet=np.zeros((H*len(files),W*len(SHOTS),4),np.float32); sheet[...,3]=1; tmp=os.path.dirname(OUT)
for r,f in enumerate(files):
    bpy.ops.wm.read_factory_settings(use_empty=True); sc=bpy.context.scene; sc.render.fps=30
    bpy.ops.import_scene.gltf(filepath=f); rig=next(o for o in bpy.data.objects if o.type=='ARMATURE')
    for o in bpy.data.objects:
        if o.name.startswith(('Collision','Trigger','Icosphere')): o.hide_render=True
    tr={t.name:t for t in rig.animation_data.nla_tracks} if rig.animation_data else {}
    if rig.animation_data: rig.animation_data.action=None
    keys=[o.data.shape_keys for o in bpy.data.objects if o.type=='MESH' and o.data.shape_keys]
    for k in keys:
        if k.animation_data:
            for t in k.animation_data.nla_tracks: t.mute=True
    print('CLIPS',os.path.basename(f),sorted(tr),'morph meshes',len(keys),'tris',sum(len(p.vertices)-2 for o in bpy.data.objects if o.type=='MESH' for p in o.data.polygons))
    w=bpy.data.worlds.new('w'); sc.world=w; w.use_nodes=True; w.node_tree.nodes['Background'].inputs[0].default_value=(.2,.21,.23,1)
    cam=bpy.data.objects.new('c',bpy.data.cameras.new('c')); sc.collection.objects.link(cam); sc.camera=cam; cam.data.lens=85
    turn=bpy.data.objects.new('t',None); sc.collection.objects.link(turn); cam.parent=turn
    for d,e in (((.45,.75,-.6),2.8),((-.8,.4,-.1),.9),((-.2,-.8,-.5),1.4)):
        l=bpy.data.lights.new('l','SUN'); l.energy=e; l.angle=.3; o=bpy.data.objects.new('l',l); sc.collection.objects.link(o); o.rotation_euler=Vector(d).to_track_quat('-Z','Y').to_euler(); o.parent=turn
    sc.render.engine='BLENDER_EEVEE_NEXT'; sc.eevee.taa_render_samples=16; sc.render.resolution_x,sc.render.resolution_y=W,H; sc.view_settings.view_transform='AgX'; sc.view_settings.look='AgX - Medium High Contrast'
    for c,(clip,deg,fr,kind) in enumerate(SHOTS):
        for n,t in tr.items(): t.mute=n!=clip
        fr=min(fr,int(tr[clip].strips[0].frame_end)) if clip in tr else 1
        sc.frame_set(fr)
        for k in keys:
            for b in k.key_blocks[1:]: b.value=1. if (clip in('Talk','Aim') and b.name=='viseme_aa') else 0.
        bpy.context.view_layer.update()
        h=rig.matrix_world@rig.pose.bones['head'].head; turn.rotation_euler=(0,0,math.radians(deg)); top=(rig.matrix_world@rig.data.bones['head'].head_local).z
        if kind=='b': turn.location=(0,0,top*.56); cam.location=(0,-top*2.75,0); cam.rotation_euler=(math.pi/2,0,0)
        else: turn.location=h+Vector((0,0,.09)); cam.location=(0,-1.55,-.35 if kind=='n' else 0); cam.rotation_euler=(math.pi/2+(.22 if kind=='n' else 0),0,0)
        p=os.path.join(tmp,os.path.basename(OUT)+'.part.png'); sc.render.filepath=p; bpy.ops.render.render(write_still=True); im=bpy.data.images.load(p); q=np.empty(W*H*4,np.float32); im.pixels.foreach_get(q); sheet[r*H:(r+1)*H,c*W:(c+1)*W]=q.reshape(H,W,4)[::-1]; bpy.data.images.remove(im); os.remove(p)
im=bpy.data.images.new('s',sheet.shape[1],sheet.shape[0]); im.pixels.foreach_set(sheet[::-1].ravel()); im.filepath_raw=OUT; im.file_format='PNG'; im.save(); print('SHEET OK')
