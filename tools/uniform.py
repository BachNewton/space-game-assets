"""Cuts clothes for a person of person.py and drapes them as real cloth.

    python tools/run_blender.py tools/uniform.py <folder> tunic|trousers [frames=50] [level=1]  (trousers first: the tunic falls over them)

Reads <folder>/fit.npz (body and base garment, written by person.py) and writes <folder>/<piece>.npz: points before and after draping
at the fine level, the faces of the light mesh, its UVs and bone weights. The light mesh is the fine one's own first points, so
they fit each other exactly and the folds can be baked from one to the other.
"""
import json
import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Vector

FOLDER, PIECE, *REST = sys.argv[sys.argv.index("--") + 1:]
OPT = dict(a.split("=") for a in REST)
FRAMES, LEVEL = int(OPT.get("frames", 50)), int(OPT.get("level", 1))
d = np.load(os.path.join(FOLDER, "fit.npz"), allow_pickle=True)
BONES = list(d["bones"])
CUT = json.loads(str(d["cut"])) if "cut" in d else {}      # how these clothes differ from the officer's: kind, hem, wide, collar, ease
BELT = "kind" not in CUT
ease = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
J = {str(k): np.array(v) for k, v in zip(d["joint_names"], d["joints"])}
WAIST = float(J["spine"][2]) - .015               # where the belt sits
CROTCH = float(J["thigh_L"][2]) - .09


def build(V, F, W=None):
    me = bpy.data.meshes.new("m")
    me.from_pydata([tuple(p) for p in V], [], [tuple(int(i) for i in f if i >= 0) for f in F])
    me.validate()
    ob = bpy.data.objects.new("m", me)
    sc.collection.objects.link(ob)
    if W is not None:
        for k, n in enumerate(BONES):
            g = ob.vertex_groups.new(name=n)
            for i in np.flatnonzero(W[:, k] > .002):
                g.add([int(i)], float(W[i, k]), "REPLACE")
    return ob


ob = build(d["tights"], d["tights_faces"], d["tights_weights"])
me = ob.data
bm = bmesh.new()
bm.from_mesh(me)
dl = bm.verts.layers.deform.active
gi = {n: ob.vertex_groups[n].index for n in BONES}
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)


def cut(z, keep_above):
    geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
    bmesh.ops.bisect_plane(bm, geom=geom, dist=1e-5, plane_co=(0, 0, z), plane_no=(0, 0, 1), clear_inner=keep_above, clear_outer=not keep_above)


def borders():
    """Open edges as ordered rings."""
    es = [e for e in bm.edges if len(e.link_faces) == 1]
    nxt = {}
    for e in es:
        for v in e.verts:
            nxt.setdefault(v, []).append(e)
    rings, seen = [], set()
    for e in es:
        if e in seen:
            continue
        ring, v, cur = [], e.verts[0], e
        while cur and cur not in seen:
            seen.add(cur)
            ring.append(v)
            v = cur.other_vert(v)
            cur = next((q for q in nxt[v] if q not in seen), None)
        rings.append(ring)
    return rings


def grow(ring, steps):
    """New rows of faces on an open ring; steps: functions from (index, old point) to the new point and its weights."""
    last = ring
    for fn in steps:
        row = []
        for i, v in enumerate(ring):
            p, w = fn(i, v)
            n = bm.verts.new(p)
            for g, x in w.items():
                n[dl][gi[g]] = x
            row.append(n)
        for i in range(len(ring)):
            a, b, c, e = last[i], last[(i + 1) % len(ring)], row[(i + 1) % len(ring)], row[i]
            f = bm.faces.new((a, b, c, e))
        last = row
    return last


weights = lambda v: {n: v[dl][gi[n]] for n in BONES if gi[n] in v[dl]}
if PIECE == "tunic":
    cut(WAIST - .055, True)
    cut(float(J["neck"][2]) - .012, False)
    rings = borders()
    hem = [r for r in rings if max(v.co.z for v in r) < WAIST][0]
    neck = min((r for r in rings if r is not hem), key=lambda r: abs(np.mean([v.co.x for v in r])))
    cx, cy = np.mean([v.co.x for v in hem]), np.mean([v.co.y for v in hem])
    HEM = float(J["thigh_L"][2]) - CUT.get("hem", .235)
    n = 9

    def skirt(k):
        t = k / n

        def f(i, v):
            q = v.co
            a = math.atan2((q.y - cy) / .115, (q.x - cx) / .165)
            wide = CUT.get("wide", 1.0) if not BELT else 1.0
            r = Vector(((.205 + .046 * t) * wide * math.cos(a), (.152 + .036 * t) * wide * math.sin(a), 0))
            p = Vector((q.x - cx, q.y - cy, 0)).lerp(r, ease(0, .55, t))
            z = q.z + (HEM - q.z) * t
            s = ease(-.07, .07, q.x)
            leg = .75 * ease(0, .8, t)
            w = {"hips": 1 - leg, "thigh_L": leg * s, "thigh_R": leg * (1 - s)}
            return Vector((cx + p.x, cy + p.y, z)), w
        return f
    grow(hem, [skirt(k) for k in range(1, n + 1)])
    c = sum((v.co for v in neck), Vector()) / len(neck)
    throat = d["body"][(np.abs(d["body"][:, 2] - c.z - .035) < .012) & (np.abs(d["body"][:, 0]) < .09)]
    slim = float(np.clip((throat[:, 0].max() - throat[:, 0].min()) / 2 + .013, .050, .070)) if len(throat) else .070
    print("throat", slim)

    def collar(k):
        def f(i, v):
            q = v.co
            out_ = Vector((q.x - c.x, q.y - c.y, 0)).normalized()
            front = max(0, -out_.y)
            up = (CUT.get("collar", .052) - .018 * front ** 6) * k / 4
            w = {"neck": .55, "chest": .45} if k > 2 else {"neck": .35, "chest": .65}
            flat_ = Vector((q.x - c.x, q.y - c.y, 0))
            want = flat_.normalized() * (slim + .010 * abs(out_.y))
            return Vector((c.x, c.y, 0)) + flat_.lerp(want, min(1, k / 2.5)) + Vector((0, 0, q.z + (c.z + .004 - q.z) * .55 * k / 4 + up)), w
        return f
    grow(neck, [collar(k) for k in range(1, 5)])
else:
    cut(CROTCH + .10, False)
    cut(.082, True)
    for v in bm.verts:                           # straight legs that fall over the shoe
        s = "L" if v.co.x > 0 else "R"
        hip, knee, foot = J[f"thigh_{s}"], J[f"shin_{s}"], J[f"foot_{s}"]
        z = v.co.z
        axis = knee + (foot - knee) * np.clip((knee[2] - z) / (knee[2] - foot[2]), 0, 1) if z < knee[2] else hip + (knee - hip) * (hip[2] - z) / (hip[2] - knee[2])
        k = float(ease(hip[2] - .16, knee[2] - .02, z))
        k = float(1 - ease(knee[2] - .05, hip[2] - .16, z))
        off = Vector((v.co.x - axis[0], v.co.y - axis[1] - (.012 if z < knee[2] else 0), 0))
        want = max(off.length, .080 - .002 * float(ease(foot[2], knee[2], z)) if z < knee[2] else .080)
        if off.length > 1e-4:
            new = off.normalized() * (off.length + (want - off.length) * k)
            v.co.x, v.co.y = axis[0] + new.x, axis[1] + (.012 if z < knee[2] else 0) * k + new.y
    for r in borders():
        if max(v.co.z for v in r) < .2:
            m = sum((v.co for v in r), Vector()) / len(r)
            grow(r, [lambda i, v, k=k: (Vector((m.x + (v.co.x - m.x) * (1 + .02 * k), m.y + (v.co.y - m.y) * (1 + .03 * k), v.co.z - (.012 + (.010 if v.co.y > m.y else -.006)) * k)), weights(v)) for k in (1, 2)])
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
bm.normal_update()
up = [f for f in bm.faces if f.calc_center_median().z > J["chest"][2] - .05 and abs(f.calc_center_median().x) < .12] if PIECE == "tunic" else bm.faces[:]
if sum(f.normal.dot(Vector((0, -1 if f.calc_center_median().y < 0 else 1, 0))) for f in up) < 0:
    bmesh.ops.reverse_faces(bm, faces=bm.faces)
    bm.normal_update()
gap = CUT.get("ease", .010) if PIECE == "tunic" else .004
for v, p in [(v, v.co + v.normal * gap) for v in bm.verts]:
    v.co = p
bm.to_mesh(me)
bm.free()
me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))

# ---- UVs on the light mesh: sleeves, front and back are cloth pieces of their own, sewn at the sides like a real tunic
def subdivide(levels):
    m = ob.modifiers.new("s", "SUBSURF")
    m.levels = m.render_levels = levels
    m.boundary_smooth = "PRESERVE_CORNERS"
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.modifier_apply(modifier="s")


subdivide(1)
nl = len(me.vertices)
W = np.zeros((nl, len(BONES)))
for v in me.vertices:
    for g in v.groups:
        W[v.index, g.group] = g.weight
W[W < .01] = 0
top4 = np.argsort(-W, 1)[:, :4]
keep = np.zeros_like(W)
np.put_along_axis(keep, top4, np.take_along_axis(W, top4, 1), 1)
W = keep / keep.sum(1, keepdims=True)
P = np.array([v.co for v in me.vertices])
faces = [tuple(p.vertices) for p in me.polygons]
arm = W[:, [BONES.index(b) for b in BONES if b.startswith(("upper_arm", "forearm", "hand"))]].sum(1)
part = []
for p in me.polygons:
    a = arm[list(p.vertices)].mean()
    c = p.center
    if PIECE == "tunic" and a > .5:
        part.append(1 if c.x > 0 else 2)
    elif PIECE == "tunic":
        part.append(3 if p.normal.y < 0 else 4)
    else:
        part.append((1 if c.x > 0 else 2) + (0 if p.normal.y < 0 else 2))
edge = {}
for p, k in zip(me.polygons, part):
    for e in p.edge_keys:
        edge.setdefault(tuple(sorted(e)), []).append((k, p.center.copy(), p.normal.copy()))
seam = {e for e, ks in edge.items() if len({k for k, *_ in ks}) > 1}
if PIECE == "tunic":                             # each sleeve is one piece with its seam underneath
    for s, t in (("L", 1), ("R", 2)):
        a, b = Vector(J["upper_arm_" + s]), Vector(J["hand_" + s])
        for e, ks in edge.items():
            if len(ks) == 2 and all(k == t for k, *_ in ks):
                n0, n1 = ks[0][2], ks[1][2]
                ax = (Vector(J["forearm_" + s]) - a if ks[0][1].z > J["forearm_" + s][2] else b - Vector(J["forearm_" + s])).normalized()
                down = (Vector((-1 if s == "L" else 1, 0, -.6)) - ax * ax.dot(Vector((-1 if s == "L" else 1, 0, -.6)))).normalized()
                side = ax.cross(down)
                if n0.dot(down) > .3 and n1.dot(down) > .3 and (n0.dot(side) > 0) != (n1.dot(side) > 0):
                    seam.add(e)
for e in me.edges:
    e.use_seam = tuple(sorted(e.vertices)) in seam
bpy.ops.object.select_all(action="DESELECT")
ob.select_set(True)
bpy.context.view_layer.objects.active = ob
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.uv.unwrap(method="ANGLE_BASED", margin=.004)
bpy.ops.uv.average_islands_scale()
bpy.ops.uv.pack_islands(margin=.004, rotate=True)
bpy.ops.object.mode_set(mode="OBJECT")
uv = np.empty(len(me.loops) * 2)
me.uv_layers.active.data.foreach_get("uv", uv)
print("UV range", uv.min(), uv.max(), "light faces", len(faces), "seams", len(seam))

# ---- drape
subdivide(LEVEL)
start = np.array([v.co for v in me.vertices])
print("light points moved by smoothing", np.abs(start[:nl] - P).max().round(4), "fine points", len(start))
z, x = start[:, 2], np.abs(start[:, 0])
grp = {g.name: np.zeros(len(start)) for g in ob.vertex_groups}
for v in me.vertices:
    for g in v.groups:
        grp[ob.vertex_groups[g.group].name][v.index] = g.weight
ARM = sum(grp[b] for b in BONES if b.startswith(("upper_arm", "forearm", "hand")))
pin, loose = np.zeros(len(start)), np.zeros(len(start))
if PIECE == "tunic":
    body_ = ARM < .5
    pin = np.where(body_, np.exp(-((z - WAIST) / .012) ** 2) * (.9 if BELT else .0), 0)
    pin = np.maximum(pin, np.where(body_, ease(J["neck"][2] - .055, J["neck"][2] - .02, z) * (x < .11), 0))
    for s in "LR":
        h = np.linalg.norm(start - J["hand_" + s], axis=1)
        pin = np.maximum(pin, .55 * ease(.085, .05, h) * (ARM > .5))
    loose = np.where(body_, .30 * ease(WAIST + .30, WAIST + .02, z) * (z > WAIST), 1.0 * ease(.55, .95, ARM))
else:
    pin = ease(CROTCH + .05, CROTCH + .09, z)
    loose = ease(CROTCH - .10, .05, z)
for name, a in (("pin", pin), ("loose", loose)):
    g = ob.vertex_groups.new(name=name)
    for i in np.flatnonzero(a > .003):
        g.add([int(i)], float(a[i]), "REPLACE")
body = build(d["body"], d["body_faces"])
c = body.modifiers.new("c", "COLLISION")
body.collision.thickness_outer, body.collision.cloth_friction = .003, 12
if PIECE == "tunic":                             # the skirt falls over the draped trousers
    q = np.load(os.path.join(FOLDER, "trousers.npz"))
    under = build(q["end"][:int(q["faces"].max()) + 1], q["faces"])
    under.modifiers.new("c", "COLLISION")
    under.collision.thickness_outer, under.collision.cloth_friction = .005, 8
m = ob.modifiers.new("cloth", "CLOTH")
s = m.settings
s.quality, s.mass, s.air_damping = 7, .28, 2
s.tension_stiffness = s.compression_stiffness = 22
s.shear_stiffness, s.bending_stiffness = 6, 9 if PIECE == "tunic" else 7
s.tension_damping = s.compression_damping = s.shear_damping = 12
s.bending_damping = 2
s.vertex_group_mass, s.pin_stiffness = "pin", 1
s.vertex_group_shrink = "loose"
s.shrink_min, s.shrink_max = 0.0, -.055 if PIECE == "tunic" else -.030
m.collision_settings.collision_quality, m.collision_settings.distance_min = 3, .003
m.collision_settings.use_self_collision = False
m.point_cache.frame_start, m.point_cache.frame_end = 1, FRAMES
sc.frame_end = FRAMES
for f in range(1, FRAMES + 1):
    sc.frame_set(f)
dg = bpy.context.evaluated_depsgraph_get()
end = np.array([v.co for v in ob.evaluated_get(dg).data.vertices])
print("draped: moved", np.linalg.norm(end - start, axis=1).mean().round(4), "most", np.linalg.norm(end - start, axis=1).max().round(3), "lowest", end[:, 2].min().round(3))
F = np.full((len(faces), 4), -1)
for i, f in enumerate(faces):
    F[i, :len(f)] = f
fine = np.array([tuple(p.vertices) for p in me.polygons])
np.savez(os.path.join(FOLDER, PIECE + ".npz"), start=start, end=end, fine=fine, faces=F, uv=uv.reshape(-1, 2), weights=W, waist=WAIST)
