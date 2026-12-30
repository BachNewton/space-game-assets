import bpy, sys, os, math, numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from people import Body, Look, ease
from mathutils import Vector
OUT=sys.argv[-1]
bpy.ops.wm.read_factory_settings(use_empty=True); sc=bpy.context.scene
def mat(n,c,r=.6):
    m=bpy.data.materials.new(n); m.use_nodes=True; b=m.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value=(*c,1); b.inputs['Roughness'].default_value=r; return m
skin,white,iris,lip=mat('skin',(.42,.2,.11),.62),mat('white',(.85,.83,.8),.3),mat('iris',(.02,.012,.01),.15),mat('lip',(.33,.12,.08),.55)
mouth=mat('mouth',(.09,.015,.015),.7)

from mathutils.bvhtree import BVHTree
def link(n,v,f,m,x,sub=0):
    me=bpy.data.meshes.new(n); me.from_pydata([tuple(p) for p in v],[],f)
    for q in (m if isinstance(m,list) else [m]): me.materials.append(q)
    me.shade_smooth(); o=bpy.data.objects.new(n,me); sc.collection.objects.link(o); o.location.x=x
    if sub: s=o.modifiers.new('s','SUBSURF'); s.levels=s.render_levels=sub
    return o
def make(spec,x,face):
    b=Body(**spec['body'])
    for n,a in spec['shapes'].items(): b.shape(n,a)
    L=Look(b,**spec['look']); v=L.warp(b.v+sum(b.delta(n)*a for n,a in face.items())) if face else L.vertices()
    rest=L.vertices()
    link('b',v,[f for f,g in zip(b.faces,b.face_group) if g=='body'],spec['skin'],x,1)
    for s in 'lr':
        g=b.group[f'helper-{s}-eye']; c=rest[g].mean(0); h=[np.ptp(rest[g][:,i])/2*.985 for i in range(3)]; r=h[2]
        c=(rest[g].max(0)+rest[g].min(0))/2
        bpy.ops.mesh.primitive_uv_sphere_add(segments=48,ring_count=48,radius=1,location=Vector(c)+Vector((x,0,0)),rotation=(math.pi/2,0,0)); e=bpy.context.object; e.scale=(h[0],h[2],h[1])
        e.data.materials.append(white); e.data.shade_smooth(); R=spec['iris']*h[2]; V=[(0,0)]+[(R*k/8*math.cos(q*math.pi/24),R*k/8*math.sin(q*math.pi/24)) for k in range(1,9) for q in range(48)]
        pts=[(c[0]+p,c[1]-h[1]*1.012*math.sqrt(max(0,1-(p/h[0])**2-(q/h[2])**2)),c[2]+q) for p,q in V]
        F=[(0,1+i,1+(i+1)%48) for i in range(48)]+[(1+k*48+i,1+(k+1)*48+i,1+(k+1)*48+(i+1)%48,1+k*48+(i+1)%48) for k in range(7) for i in range(48)]
        link('iris',pts,F,iris,x)
        # brow: a soft tapered bar laid on the skin
        t=BVHTree.FromPolygons([Vector(p) for p in v],[f for f,h in zip(b.faces,b.face_group) if h=='body'])
        sg=1 if s=='l' else -1; ring=[]; bw=spec['brow']
        for i in range(9):
            u=i/8; px=c[0]+sg*(u-.5)*r*2.1*bw[0]; pz=c[2]+r*bw[2]+r*(.35*math.sin(u*math.pi)*bw[3]+bw[4]*(u-.5)); th=r*bw[1]*(1-.55*u**2)*(1 if 0<i<8 else .45)
            hit=t.ray_cast(Vector((px,c[1]-.2,pz)),Vector((0,1,0)))[0]; y=hit.y if hit else c[1]-r
            ring.append([(px,y+.004,pz-th),(px,y-.0035,pz-th*.6),(px,y-.0045,pz),(px,y-.0035,pz+th*.6),(px,y+.004,pz+th)])
        V=[p for q in ring for p in q]; F=[(i*5+j,i*5+j+1,i*5+j+6,i*5+j+5) for i in range(8) for j in range(4)]+[tuple(range(5)),tuple(range(40,45))]
        link('brow',V,F,spec['hair'],x,1)
    for g in ('helper-upper-teeth','helper-lower-teeth','helper-tongue'): link(g,v,[f for f,h in zip(b.faces,b.face_group) if h==g],white if 'teeth' in g else mouth,x)
    if 'hairdo' in spec:
        hv,hf=L.hair(**spec['hairdo']); o=link('hair',hv,hf,spec['hair'],x,1)
    return rest[b.group['helper-l-eye']].mean(0)
base={'nose/nose-scale-horiz-decr':.3,'nose/nose-scale-vert-decr':.2,'nose/nose-hump-decr':.6,'nose/nose-point-up':.4,'mouth/mouth-scale-horiz-incr':.15,'chin/chin-cleft-decr':.5}
human=dict(body=dict(gender=.4,muscle=.4,weight=.5),shapes=base,look=dict(),hairdo=dict(front=50,side=2,thick=.02),skin=skin,hair=mat('h',(.03,.018,.012)),iris=.5,brow=(1,.13,1.5,1,-.1))
bran=dict(body=dict(gender=.9,muscle=.8,weight=.7),shapes={**base,'nose/nose-scale-horiz-incr':.8,'nose/nose-scale-horiz-decr':0,'mouth/mouth-scale-horiz-incr':.8,'neck/neck-scale-horiz-incr':1},look=dict(width=.102,height=.11,jaw=.85,crown=.95,square=3.1,eye=1.2,eye_tall=1.5,wide=.3,eye_apart=.01,relief=.95),skin=mat('red',(.42,.07,.035)),hair=mat('h2',(.03,.022,.02)),iris=.42,brow=(1.25,.24,1.3,.4,.25),hairdo=dict(front=60,side=25,back=-15,thick=.006))
osh=dict(body=dict(gender=.4,muscle=.1,weight=.1),shapes={**base,'nose/nose-scale-horiz-decr':1,'nose/nose-volume-decr':.8,'mouth/mouth-scale-horiz-decr':.7,'neck/neck-scale-vert-incr':1},look=dict(width=.078,height=.15,depth=.1,jaw=.38,crown=1.0,square=2.1,eye=1.5,eye_tall=1.9,wide=.6,eye_apart=.007,relief=.6),skin=mat('lil',(.42,.36,.6)),hair=mat('h3',(.3,.25,.45)),iris=.66,brow=(.8,.06,1.5,1,-.1))
pel=dict(body=dict(gender=.4,muscle=.2,weight=.65),shapes={**base,'nose/nose-scale-horiz-incr':.6,'nose/nose-scale-horiz-decr':0,'mouth/mouth-scale-horiz-incr':.6,'ears/ear-scale-incr_both':1,'ears/ear-wing-incr_both':1},look=dict(width=.108,height=.108,jaw=.72,crown=.9,square=2.2,eye=1.45,eye_tall=2.0,eye_apart=.009,relief=.6,smile=.6,head=1.3),skin=mat('ter',(.3,.09,.055)),hair=mat('h4',(.7,.6,.45)),iris=.58,brow=(.9,.12,1.45,1,-.1),hairdo=dict(front=48,side=15,thick=.03))
i=0; Z=0
for spec in (human,bran,osh,pel):
    for face in ({},{'viseme_aa':1}):
        ec=make(spec,i*.4,face); Z=Z or ec[2]; i+=1
w=bpy.data.worlds.new('w'); sc.world=w; w.use_nodes=True; w.node_tree.nodes['Background'].inputs[0].default_value=(.2,.21,.23,1); w.node_tree.nodes['Background'].inputs[1].default_value=.9
for loc,p,s in (((-1.5,-2.5,Z+1.3),110,1.2),((4.5,-2.2,Z+.4),80,1.5),((1,2,Z+1),80,1)):
    l=bpy.data.lights.new('l','AREA'); l.energy=p; l.size=s; o=bpy.data.objects.new('l',l); o.location=loc; sc.collection.objects.link(o); o.rotation_euler=(Vector((1.4,0,Z))-Vector(loc)).to_track_quat('-Z','Y').to_euler()
cam=bpy.data.objects.new('c',bpy.data.cameras.new('c')); sc.collection.objects.link(cam); sc.camera=cam; cam.data.type='ORTHO'; cam.data.ortho_scale=.4*4.2
sc.render.engine='BLENDER_EEVEE_NEXT'; sc.render.resolution_x=2000; sc.render.resolution_y=640; sc.view_settings.view_transform='AgX'
for n in (0,1):
    c=Vector((.4*(1.5+4*n),0,Z-.01)); cam.location=c+Vector((-1.1,-3,.05)); cam.rotation_euler=(c-cam.location).to_track_quat('-Z','Y').to_euler(); sc.render.filepath=OUT+f'_{n}.png'; bpy.ops.render.render(write_still=True)
