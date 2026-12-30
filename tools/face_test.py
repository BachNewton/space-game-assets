"""run_blender.py face_test.py <out prefix> [species...] [clay] : each head from four sides, and an overlap check in every mouth shape and expression."""
import bpy, sys, os, math, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from face import Head, VISEMES, FACES
from face_species import SPECIES
from mathutils import Vector
from mathutils.bvhtree import BVHTree
a=sys.argv[sys.argv.index('--')+1:]; OUT=a[0]; CLAY='clay' in a; names=[n for n in SPECIES if n in a] or list(SPECIES)
bpy.ops.wm.read_factory_settings(use_empty=True); sc=bpy.context.scene; made={}
def mat(c,r=.6,m=0):
    k=(c,r,m)
    if k not in made:
        x=made[k]=bpy.data.materials.new('m'); x.use_nodes=True; b=x.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value=(*c,1); b.inputs['Roughness'].default_value=r; b.inputs['Metallic'].default_value=m
    return made[k]
SP=.30; COLS=6; objs=[]
VIEWS=[('front',0,{}),('three',32,{}),('side',90,{}),('back',180,{}),('talk',22,VISEMES['aa'])]
def link(p,f,m,at,deg):
    used=sorted({i for q in f for i in q}); ix={i:k for k,i in enumerate(used)}
    me=bpy.data.meshes.new('o'); me.from_pydata([tuple(p[i]) for i in used],[],[tuple(ix[i] for i in q) for q in f]); me.materials.append(m); me.shade_smooth()
    o=bpy.data.objects.new('o',me); sc.collection.objects.link(o); o.location=at; o.rotation_euler=(0,0,math.radians(deg))
tree=lambda q: BVHTree.FromPolygons([Vector(p) for p in q[0]],q[1])
for n,name in enumerate(names):
    s=SPECIES[name]; h=Head(**s['head']); sk=s['skin']; T={}
    M=dict(skin=mat(sk),lips=mat(tuple(c*.80 for c in sk),.5),lids=mat(tuple(c*.93 for c in sk)),ears=mat(sk),mouth=mat((.06,.012,.014),.7),teeth=mat((.8,.78,.72),.35),tongue=mat((.36,.07,.07),.5),eye=mat((.82,.82,.80),.25),iris=mat((.012,.009,.009),.12),
      brow=mat(s['hair'],.7),hair=mat(s['hair'],.7),sign_hair=mat(s['hair'],.6),sign_gold=mat((.75,.45,.13),.3,1),sign_dark=mat((.05,.04,.05),.6),sign_mark=mat((.86,.78,.66),.5),sign_freckle=mat((.80,.62,.46),.6),sign_horn=mat((.42,.34,.27),.45),sign_skin2=mat(tuple(c*.7 for c in sk),.5),sign_skin1=mat(tuple(c*.96 for c in sk)),sign_dark2=mat(s.get('band') or tuple(c*.62 for c in sk)))
    for c,(v,deg,pose) in enumerate(VIEWS):
        nk,nb,z0=h.s['neck'],h.s['neck_back'],-h.s['h']-(.045 if h.s['neck_len']<.095 or name=='oshene' else .018)
        prof=[(nk+.001,z0-.03),(nk+.004,z0),(nk+.009,z0),(nk+.012,z0-.022),(nk+.05,z0-.035),(nk+.075,z0-.055)]; q=np.linspace(0,2*np.pi,48,endpoint=False)
        link(np.concatenate([np.stack([a*np.cos(q),a*.85*np.sin(q)+nb,0*q+b],1) if a>nk+.02 else np.stack([a*np.cos(q),a*np.sin(q)+nb,0*q+b],1) for a,b in prof]),[(i*48+j,(i+1)*48+j,(i+1)*48+(j+1)%48,i*48+(j+1)%48) for i in range(5) for j in range(48)],mat((.05,.065,.08),.8),((n%COLS)*SP,0,-(c+(n//COLS)*len(VIEWS))*.36),deg)
        for k,(p,f) in h.parts(**pose).items():
            p=np.array(p); p[:,2]=np.maximum(p[:,2],z0-.025) if k in('skin','hair','lips') and name!='lorune' else p[:,2]
            link(p,f,mat((.42,.42,.42),.6) if CLAY and k not in('iris','mouth') else M[k],((n%COLS)*SP,0,-(c+(n//COLS)*len(VIEWS))*.36),deg)
    bad=[]; pairs=[('hair','brow'),('hair','ears'),('hair','lids'),('hair','lips'),('brow','lids'),('ears','lids')]
    poses={'rest':{},**VISEMES,**FACES}
    want={('sign_gold','brow'),('sign_dark2','lids'),('sign_dark2','brow')}      # meant to touch
    for u,pose in poses.items():
        P=h.parts(**pose); pr=pairs+[(k,j) for k in P if k.startswith('sign') for j in('brow','lids','lips','ears')]+[]; t={k:tree(q) for k,q in P.items() if any(k in x for x in pr) or k in('teeth','skin')}
        for x,y in pr:
            if x in t and y in t and (x,y) not in want:
                c=len(t[x].overlap(t[y]))
                if c: bad.append(f'{x}+{y} in {u} ({c})')
        c=0
        for p in P['teeth'][0]:                                           # teeth in front of the skin
            hit=t['skin'].ray_cast(Vector((p[0],p[1]-.2,p[2])),Vector((0,1,0)))[0]
            if hit and .0002<hit.y-p[1]<.02: c+=1
        if c: bad.append(f'teeth through skin in {u} ({c})')
    P=h.parts(); tri=sum(len(q)-2 for k in P for q in P[k][1]); print('FACE',name,tri,'triangles | overlaps:','; '.join(bad)[:700] or 'none',flush=True)
rows=len(VIEWS)*((len(names)-1)//COLS+1); cols=min(COLS,len(names)); W=SP*cols; H=.36*rows
w=bpy.data.worlds.new('w'); sc.world=w; w.use_nodes=True; w.node_tree.nodes['Background'].inputs[0].default_value=(.24,.25,.27,1)
for d,e in (((.45,.75,-.6),2.6),((-.8,.4,-.1),.8),((-.2,-.8,-.5),1.3)):
    l=bpy.data.lights.new('l','SUN'); l.energy=e; l.angle=.3; l.use_shadow=True; o=bpy.data.objects.new('l',l); sc.collection.objects.link(o); o.rotation_euler=Vector(d).to_track_quat('-Z','Y').to_euler()
cam=bpy.data.objects.new('c',bpy.data.cameras.new('c')); sc.collection.objects.link(cam); sc.camera=cam; cam.data.type='ORTHO'; cam.data.ortho_scale=max(W,.36*len(VIEWS)); cam.rotation_euler=(math.pi/2,0,0)
sc.render.engine='BLENDER_EEVEE_NEXT'; sc.eevee.taa_render_samples=24; sc.render.resolution_x=int(W*900); sc.render.resolution_y=int(.36*len(VIEWS)*900); sc.view_settings.view_transform='AgX'; sc.view_settings.look='AgX - Medium High Contrast'
for g in range((len(names)-1)//COLS+1):
    cam.location=(SP*(cols-1)/2,-3,-.36*(len(VIEWS)*g+(len(VIEWS)-1)/2)-.01); sc.render.filepath=f'{OUT}_{g}.png'; bpy.ops.render.render(write_still=True)
