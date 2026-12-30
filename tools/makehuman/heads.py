"""Test heads: pictures from front, side and back, and an overlap check in every mouth shape and expression.
    run_blender.py makehuman/heads.py <out prefix> [names...]"""
import bpy, sys, os, math, numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from people import Body, Look, VISEMES, FACE
from mathutils import Vector
from mathutils.bvhtree import BVHTree
a=sys.argv[sys.argv.index('--')+1:]; OUT=a[0]; QUICK='quick' in a; ONLY=[x for x in a[1:] if x!='quick']
base={'nose/nose-scale-horiz-decr':.3,'nose/nose-scale-vert-decr':.2,'nose/nose-hump-decr':.6,'nose/nose-point-up':.4,'mouth/mouth-scale-horiz-incr':.15}
S=dict(
 human=dict(body=dict(gender=.4,muscle=.4),shapes=base,look=dict(eye=1.05,eye_tall=1.9,wide=.7,relief=.7),skin=(.42,.2,.11),hair=(.03,.018,.012),iris=.72,brow=dict(thick=.12),cap=dict(thick=.018)),
 brannoc=dict(body=dict(gender=.9,muscle=.8,weight=.7),shapes={**base,'nose/nose-scale-horiz-incr':.8,'nose/nose-scale-horiz-decr':0,'mouth/mouth-scale-horiz-incr':.8,'neck/neck-scale-horiz-incr':1},look=dict(width=.102,height=.11,jaw=.85,square=3.1,eye=1.,eye_tall=1.6,wide=.6,relief=.75,eye_apart=.01),skin=(.42,.07,.035),hair=(.03,.022,.02),iris=.66,brow=dict(width=1.1,thick=.22,up=1.3,arch=.4,tilt=.25),cap=dict(front=52,thick=.007)),
 oshene=dict(body=dict(gender=.4,muscle=.1,weight=.1),shapes={**base,'nose/nose-scale-horiz-decr':1,'nose/nose-volume-decr':.8,'mouth/mouth-scale-horiz-decr':.7,'neck/neck-scale-vert-incr':1},look=dict(width=.078,height=.15,depth=.1,jaw=.38,crown=1.,square=2.1,eye=1.15,eye_tall=2.3,wide=.7,eye_apart=.007,relief=.6),skin=(.42,.36,.6),hair=(.3,.25,.45),iris=.9,brow=dict(width=.8,thick=.06),cap=None),
 pellin=dict(body=dict(gender=.4,muscle=.2,weight=.65),shapes={**base,'nose/nose-scale-horiz-incr':.6,'nose/nose-scale-horiz-decr':0,'mouth/mouth-scale-horiz-incr':.6,'ears/ear-scale-incr_both':1,'ears/ear-wing-incr_both':1},look=dict(width=.108,height=.115,jaw=.72,crown=.9,square=2.2,eye=1.15,eye_tall=2.2,wide=.7,eye_apart=.009,relief=.6,smile=.6,head=1.25),skin=(.3,.09,.055),hair=(.7,.6,.45),iris=.8,brow=dict(width=.8,thick=.12,up=1.25,arch=.6),cap=dict(thick=.024)))
bpy.ops.wm.read_factory_settings(use_empty=True); sc=bpy.context.scene
def mat(c,r=.6):
    m=bpy.data.materials.new('m'); m.use_nodes=True; b=m.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value=(*c,1); b.inputs['Roughness'].default_value=r; return m
white,black,red=mat((.85,.83,.8),.3),mat((.02,.012,.01),.15),mat((.25,.04,.04))
def link(v,f,m,x,sub=0):
    me=bpy.data.meshes.new('o'); me.from_pydata([tuple(p) for p in v],[],[tuple(int(i) for i in q) for q in f]); me.materials.append(m); me.shade_smooth()
    o=bpy.data.objects.new('o',me); sc.collection.objects.link(o); o.location.x=x
    if sub: s=o.modifiers.new('s','SUBSURF'); s.levels=s.render_levels=sub
def tree(v,f): return BVHTree.FromPolygons([Vector(p) for p in v],[tuple(int(i) for i in q) for q in f])
def pick(f,keep): return [q for q in f if keep[list(q)].any()]
def egg(c,h,n=24):
    V=[c+h*np.array([math.sin(p)*math.cos(t),math.sin(p)*math.sin(t),math.cos(p)]) for p in np.linspace(.01,math.pi-.01,n) for t in np.linspace(0,2*math.pi,n,endpoint=False)]
    return np.array(V),[(i*n+j,i*n+(j+1)%n,(i+1)*n+(j+1)%n,(i+1)*n+j) for i in range(n-1) for j in range(n)]
units=sorted({f[:-7] for f in os.listdir(os.path.join(FACE,'faceunits'))}); X=0; Z=0
for name,s in S.items():
    if ONLY and name not in ONLY: continue
    b=Body(**s['body'])
    for n,k in s['shapes'].items(): b.shape(n,k)
    L=Look(b,**s['look']); v=L.vertices(); body=[f for f,g in zip(b.faces,b.face_group) if g=='body']
    skin=mat(s['skin'],.62); hm=mat(s['hair'],.65); link(v,body,skin,X,1)
    G={k:v[b.group[f'helper-{k}-eye']] for k in 'lr'}; eyes=[((g.max(0)+g.min(0))/2,np.ptp(g,axis=0)/2*.985) for g in G.values()]
    for c,h in eyes:
        V,F=egg(c,h,40); link(V,F,white,X); R=s['iris']*h[2]; P=[(0,0)]+[(R*k/8*math.cos(q*math.pi/24),R*k/8*math.sin(q*math.pi/24)) for k in range(1,9) for q in range(48)]
        link([(c[0]+p,c[1]-h[1]*1.012*math.sqrt(max(0,1-(p/h[0])**2-(q/h[2])**2)),c[2]+q) for p,q in P],[(0,1+i,1+(i+1)%48) for i in range(48)]+[(1+k*48+i,1+(k+1)*48+i,1+(k+1)*48+(i+1)%48,1+k*48+(i+1)%48) for k in range(7) for i in range(48)],black,X)
    brows=[L.brow(k,**s['brow']) for k in 'lr']
    for p,f,_ in brows: link(p,f,hm,X,1)
    inner=[f for f,g in zip(b.faces,b.face_group) if g in('helper-upper-teeth','helper-lower-teeth')]; tongue=[f for f,g in zip(b.faces,b.face_group) if g=='helper-tongue']
    link(v,inner,white,X); link(v,tongue,red,X)
    hair=L.hair(**s['cap']) if s['cap'] else None
    if hair: link(*hair,hm,X,1)
    lift=0
    if not X: Z=eyes[0][0][2]
    lift=Z-eyes[0][0][2]
    for o in sc.objects:
        if abs(o.location.x-X)<.01: o.location.z=lift
    # ---- overlap check
    bad={}; near=v[:,2]>L.mouth[2]-.2; lipz=np.linalg.norm(v-(L.warp(L.mouth[None])[0]),axis=1)<.07; ears=[f for f in body if L.lobe[f].all()]
    if hair:
        ht=tree(*hair); n=len(ht.overlap(tree(v,ears)));  bad['hair through ears']=n if n else 0
        d=min(ht.find_nearest(Vector(p))[3] for q,_,_ in brows for p in q); bad['hair closer than 6 mm to brows']=0 if d>.006 else f'{d*1000:.1f} mm'
        bald=[p for f in hair[1] for p in [0]]; 
    lid=np.zeros(len(v),bool)
    for c,h in eyes: lid|=(np.linalg.norm((v-c)/h,axis=1)<1.7)&(v[:,1]<c[1]-.45*h[1])
    nrm=np.zeros_like(v)
    for f in body:
        k=np.cross(v[f[1]]-v[f[0]],v[f[2]]-v[f[0]]); nrm[f]+=k
    out=np.zeros(len(v),bool)
    for c,h in eyes: out|=(((v-c)/h**2*nrm).sum(1)>.5*np.linalg.norm((v-c)/h**2,axis=1)*np.linalg.norm(nrm,axis=1))&(np.linalg.norm((v-c)/h,axis=1)<1.7)
    lidv=np.where(lid&out)[0]; toothv=sorted({i for f in inner for i in f})
    for u in ([] if QUICK else ['rest']+['viseme_'+q for q in VISEMES]+units):
        w=v if u=='rest' else v+L.delta(u); y=[]
        skinf=tree(w,pick(body,lipz)); t=0
        for i in toothv:
            p=w[i]; loc,nor,_,_=skinf.ray_cast(Vector((p[0],p[1]-.2,p[2])),Vector((0,1,0)))
            if loc and nor.y<-.2 and .0003<loc.y-p[1]<.012: t=max(t,1000*(loc.y-p[1]))
        if t: y.append(f'teeth {t:.1f} mm in front of lip')
        deep=max((1-np.linalg.norm((w[lidv]-c)/h,axis=1)).max()*h[2] for c,h in eyes)*1000
        if deep>.4: y.append(f'lid {deep:.1f} mm inside eye')
        sk=tree(w,pick(body,near&~lipz)); m=0
        for p,_,tie in brows:
            for i,(q,(f,k)) in enumerate(zip(p,tie)):
                if i%5 in(1,2,3):
                    q2=q+((w[f]-v[f])*k[:,None]).sum(0); loc,nor,_,dist=sk.find_nearest(Vector(q2)); m=max(m,-1000*(Vector(q2)-loc).dot(nor))
                    if hair and i%5==3 and ht.find_nearest(Vector(q2))[3]<.002: y.append('brow in hair'); break
        if m>.3: y.append(f'brow sinks {m:.1f} mm')
        if y: bad[u]=', '.join(dict.fromkeys(y))
    print('HEAD',name,'| problems:',{k:q for k,q in bad.items() if q} or 'none')
    X+=.42
N=round(X/.42); w=bpy.data.worlds.new('w'); sc.world=w; w.use_nodes=True; w.node_tree.nodes['Background'].inputs[0].default_value=(.2,.21,.23,1)
mid=.42*(N-1)/2
for loc,p,q in (((-1.5,-2.5,Z+1.3),130,1.2),((3.6,-2.2,Z+.4),60,1.5),((mid,2.6,Z+1.2),150,1.5)):
    l=bpy.data.lights.new('l','AREA'); l.energy=p; l.size=q; o=bpy.data.objects.new('l',l); o.location=loc; sc.collection.objects.link(o); o.rotation_euler=(Vector((mid,0,Z))-Vector(loc)).to_track_quat('-Z','Y').to_euler()
cam=bpy.data.objects.new('c',bpy.data.cameras.new('c')); sc.collection.objects.link(cam); sc.camera=cam; cam.data.type='ORTHO'; cam.data.ortho_scale=.42*N
sc.render.engine='BLENDER_EEVEE_NEXT'; sc.eevee.taa_render_samples=24; sc.render.resolution_x=400*N; sc.render.resolution_y=440; sc.view_settings.view_transform='AgX'
objs=[o for o in sc.objects if o.type=='MESH']
for n,deg in (('front',0),('three',32),('side',90),('back',180)):      # turn each head on the spot
    for o in objs:
        x=round(o.get('x0',o.location.x),4); o['x0']=x; o.rotation_euler=(0,0,math.radians(deg)); piv=Vector((0,.02,0)); r=piv.copy(); r.rotate(o.rotation_euler); o.location=Vector((x,0,o.location.z))+piv-r
    cam.location=(mid,-3,Z-.02); cam.rotation_euler=(math.pi/2,0,0); sc.render.filepath=f'{OUT}_{n}.png'; bpy.ops.render.render(write_still=True)
