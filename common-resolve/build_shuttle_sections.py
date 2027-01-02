"""Takes the Good Errand apart where it was built, so that a game can break it.

    python tools/run_blender.py --shape common-resolve/build_shuttle_sections.py [out=<folder>]

Writes damage/good_errand_sections.glb and .json. The outside is the very same geometry as in good_errand.glb, which build_shuttle.py makes, under the same names, so
swapping the two can't be seen. Below each Section_nn_<what>:
    Section_nn_Hull       its outside, moving parts included
    Section_nn_Lights     all that shines on it
    Section_nn_Inside     torn edges, frames and pipes. Show it when a neighbor is gone, and with Hurt
    Section_nn_Hurt       scorched, dented, holed. In place of Hull and Lights
Section_01_Cabin is the core. What the crew needs to get home hangs below it and stays in every state: the legs and the whole interior.
"""
import json
import math
import os
import random
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

HERE = os.environ.get("SHUTTLE_HOME") or os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_shuttle as S  # noqa: E402

kit, V, X, Y, Z, T3, root = S.kit, S.V, S.X, S.Y, S.Z, S.T3, S.root
CUT = 2.05                                       # where the tail leaves the cabin's roof
TORN = kit.add(kit.material("Torn metal", (.20, .19, .18), .9, .5))
EMBER = kit.add(kit.material("Ember", (1, .22, .03), 0, .6, 3.0))
rnd = random.Random(11)
ID = dict(Cabin="Section_01_Cabin", Collar="Section_02_Collar", Petal_Port="Section_03_Petal_Port", Petal_Starboard="Section_04_Petal_Starboard", Petals_Top="Section_05_Petals_Top",
          Engine_Port="Section_06_Engine_Port", Engine_Starboard="Section_07_Engine_Starboard", Tail="Section_08_Tail", Ramp="Section_09_Ramp")
KG = dict(Cabin=14600, Collar=1900, Petal_Port=520, Petal_Starboard=520, Petals_Top=460, Engine_Port=2700, Engine_Starboard=2700, Tail=3900, Ramp=700)
STRONG = dict(Cabin=1, Collar=.8, Petal_Port=.6, Petal_Starboard=.6, Petals_Top=.5, Engine_Port=.5, Engine_Starboard=.5, Tail=.4, Ramp=.4)
SIDE = dict(Cabin="core", Collar="bow", Petal_Port="port", Petal_Starboard="starboard", Petals_Top="bow", Engine_Port="stern", Engine_Starboard="stern", Tail="stern", Ramp="stern")
where = {"DockingCollar": "Collar", "CollarFrame": "Collar", "ChinPods": "Collar", "Beam_01": "Collar", "TractorEmitter": "Collar", "Tractor_01": "Collar", "Port_01": "Collar",
         "Petal_01_Plate": "Petal_Port", "Petal_01_Arm": "Petal_Port", "Petal_02_Plate": "Petal_Starboard", "Petal_02_Arm": "Petal_Starboard",
         "Petal_03_Plate": "Petals_Top", "Petal_03_Arm": "Petals_Top", "Petal_04_Plate": "Petals_Top", "Petal_04_Arm": "Petals_Top",
         "Engine_P": "Engine_Port", "EngineLight_01": "Engine_Port", "Main_01": "Engine_Port", "Engine_S": "Engine_Starboard", "EngineLight_02": "Engine_Starboard", "Main_02": "Engine_Starboard",
         "FieldCoils": "Tail", "FieldCore": "Tail", "TailUnder": "Tail", "FTL_01": "Tail", **{f"FTLCell_{k:02d}": "Tail" for k in range(1, 9)}, "Ramp": "Ramp", "Ramp_Hinge": "Ramp"}
ALWAYS = ("Inside", "Gear_")                     # stay whatever happens to the cabin
SHINES = ("EngineLight", "FTLCell", "FieldCore", "RunningLight", "Lamp_", "TractorEmitter")
kids = {o.name: o for o in root.children}


# ---------------------------------------------------------------- what lies on the line between two sections is shared out
def split(ob, test, name, plane=None):
    """Moves the pieces of a mesh whose middle passes the test into an object of their own. With a plane, pieces are cut there first."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    if plane:
        S.cut(bm, [plane], lambda f: S.outer(f).z > S.UNDER - .05)
        take = {f for f in bm.faces if test(S.outer(f))}
    else:
        take, left = set(), set(bm.faces)
        while left:
            f = left.pop()
            part, todo = {f}, [f]
            while todo:
                for e in todo.pop().edges:
                    for g in e.link_faces:
                        if g in left:
                            left.discard(g)
                            part.add(g)
                            todo.append(g)
            if test(sum((S.outer(f) for f in part), V()) / len(part)):
                take |= part
    bm.faces.index_update()
    ids = {f.index for f in take}
    other = bm.copy()
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.index in ids], context="FACES")
    bmesh.ops.delete(other, geom=[f for f in other.faces if f.index not in ids], context="FACES")
    new = bpy.data.objects.new(name, ob.data.copy())
    other.to_mesh(new.data)
    bm.to_mesh(ob.data)
    bm.free()
    other.free()
    bpy.context.scene.collection.objects.link(new)
    new.parent = ob.parent
    kids[name] = new


tail_ = lambda c: c.y > CUT and c.z > S.UNDER - .02     # noqa: E731
for n in ("Hull", "HullUnder"):
    split(kids[n], tail_, n + "_Tail", ((0, CUT, 0), (0, 1, 0)))
split(kids["HullFittings"], tail_, "HullFittings_Tail")
chin_ = lambda c: c.y < -4.4 and c.z < -1.3     # noqa: E731
for n in ("Thrusters", "RunningLights", "ShieldEmitters"):
    if n in kids and kids[n].type == "MESH":
        split(kids[n], lambda c: tail_(c), n + "_Tail")
        split(kids[n], lambda c: abs(c.x) > 1.2 and c.z > 1.05 and c.y > .5, n + "_Engines")
        split(kids[n + "_Engines"], lambda c: c.x < 0, n + "_Engine_S")
        where |= {n + "_Engines": "Engine_Port", n + "_Engine_S": "Engine_Starboard"}
where |= {n: "Tail" for n in kids if n.endswith("_Tail")}


def section_of(ob):
    n = ob.name
    if n in where:
        return where[n]
    if n.startswith("Collision_"):
        for k, s in (("Collision_Collar", "Collar"), ("Collision_Chin", "Collar"), ("Collision_Coils", "Tail")):
            if n.startswith(k):
                return s
        if n.startswith("Collision_Engine"):
            return "Engine_Port" if sum(v.co.x for v in ob.data.vertices) > 0 else "Engine_Starboard"
        if n.startswith("Collision_Roof") and min(v.co.y for v in ob.data.vertices) > CUT:
            return "Tail"
        return "Cabin"
    p = ob.matrix_local.translation
    if n.startswith(("RunningLight_", "RCS_")):
        if abs(p.x) > 1.2 and p.z > 1.05 and p.y > .5:
            return "Engine_Port" if p.x > 0 else "Engine_Starboard"
        if p.y > CUT and p.z > S.UNDER:
            return "Tail"
    return "Cabin"


mine = {s: [o for o in kids.values() if section_of(o) == s] for s in ID}


# ---------------------------------------------------------------- what a break lays bare
def teeth(b, pts, out, long):
    """Torn sheet metal along a line: shreds of uneven width, missing in places, bent by chance."""
    for p, q in zip(pts, pts[1:]):
        n = max(1, round((q - p).length / (long * .5)))
        for i in range(n):
            if rnd.random() < .35:
                continue
            a, c = p.lerp(q, i / n), p.lerp(q, (i + rnd.uniform(.6, 1)) / n)
            o = (out((a + c) / 2) if callable(out) else V(out)).normalized()
            side = o.cross(c - a).normalized()
            L = long * min(1, .25 + .35 * rnd.expovariate(1))
            m = (a + c) / 2 + o * L * .5 + side * rnd.gauss(0, .2) * L
            e = (a + c) / 2 + o * L + side * rnd.gauss(0, .5) * L + (c - a) * rnd.uniform(-.3, .3)
            vs = [b.verts.new(v) for v in (a, c, m + (c - a) * .34, m - (c - a) * .30, e)]
            for f in ((0, 1, 2, 3), (3, 2, 4)):
                b.faces.new([vs[k] for k in f]).material_index = TORN


def stump(b, p, d, r, mat, back=.3):
    """A pipe or strut that ends where it was torn."""
    p, d = V(p), V(d).normalized()
    e = p + d * rnd.uniform(.02, .14)
    S.rod(b, p - d * back, e, r, r, mat, 14)
    u = d.orthogonal().normalized()
    w = d.cross(u)
    teeth(b, [e + (u * math.cos(t) + w * math.sin(t)) * r * .96 for t in np.linspace(0, math.tau, 9)], d, r * 2.2)
    if r > .02 and rnd.random() < .7:
        for _ in range(3):
            a, v = e, d * .10 + V([rnd.uniform(-.05, .05) for _ in range(3)])
            for _ in range(3):
                c = a + v
                S.rod(b, a, c, .006, .006, rnd.choice((S.DARK, kit.BLUE)), 6)
                a, v = c, v * .8 + V([rnd.uniform(-.04, .04) for _ in range(3)])


def wall(b, y, face, grow=-.05):
    """The bulkhead where the tail was torn from the roof: a plate with ribs and everything that ran through it."""
    half = [p for p in S.section(CUT) if p.z >= S.UNDER + .02]
    line = [V((p.x, y, p.z)) for p in half]
    mid = V((0, y, (S.UNDER + line[-1].z) / 2))
    ring = [V((-p.x, p.y, p.z)) for p in reversed(line) if p.x > 1e-4] + line[1:] if line[0].x < 1e-4 else [V((-p.x, p.y, p.z)) for p in line] + [p for p in reversed(line) if p.x > 1e-4]
    small = [mid + (p - mid) * (1 + grow / max(.2, (p - mid).length)) for p in ring]
    f = b.faces.new([b.verts.new(p) for p in small])
    f.material_index = S.DARK
    f.normal_update()
    if f.normal.y * face < 0:
        f.normal_flip()
    d = V((0, face, 0))
    S.sweep(b, [p + d * .012 for p in small + small[:1]], .030, S.STEEL, 10)
    top = line[-1].z
    for x in (-.5, 0, .5):
        S.box(b, (x, y + face * .025, (S.UNDER + top) / 2), (.05, .05, top - S.UNDER - .14), S.STEEL, .006)
    for x, z, r, m in ((-.27, .30, .075, S.BRONZE), (.27, .30, .075, S.BRONZE), (-.25, .62, .040, S.STEEL), (.22, .66, .05, S.STEEL), (.33, .55, .024, kit.BLUE), (-.68, .28, .03, S.STEEL), (.68, .26, .035, kit.BLUE)):
        stump(b, (x, y + face * .02, S.UNDER + z), d, r, m, .05)
    teeth(b, [p + (p - mid).normalized() * .04 for p in ring + ring[:1]], d, .22)


def inside(s):
    b = kit.bm_() if hasattr(kit, "bm_") else S.bm_()
    if s in ("Cabin", "Tail"):
        wall(b, CUT + (-.03 if s == "Cabin" else .03), 1 if s == "Cabin" else -1)
    if s == "Cabin":
        for k in range(10):                      # round the hole that the collar leaves
            a = math.tau * (k + .3) / 10
            stump(b, S.AXIS @ V((1.06 * math.cos(a), 1.06 * math.sin(a), 5.32)), -Y, .022 if k % 3 else .04, (S.STEEL, S.BRONZE, S.STEEL)[k % 3], .12)
        teeth(b, [S.AXIS @ V((1.165 * math.cos(a), 1.165 * math.sin(a), 5.52)) for a in np.linspace(0, math.tau, 41)], -Y, .16)
        S.revolve(b, [(.845, 5.29), (1.15, 5.29)], S.DARK, S.AXIS, 64, closed=False, exact=True)
        for sx in (1, -1):                       # the engines' saddles
            for y in (.62, 1.95):
                stump(b, (sx * 1.36, y, 1.0), (sx * .15, 0, 1), .085, S.STEEL, .1)
                stump(b, (sx * 1.25, y + .14, 1.0), (sx * .1, 0, 1), .03, S.BRONZE, .1)
    if s == "Collar":
        S.revolve(b, [(.845, 5.40), (1.15, 5.45)], S.DARK, S.AXIS, 64, closed=False, exact=True)
        for k in range(10):
            a = math.tau * (k + .3) / 10
            stump(b, S.AXIS @ V((1.02 * math.cos(a), 1.02 * math.sin(a), 5.42)), Y, .022 if k % 3 else .04, (S.STEEL, S.BRONZE, S.STEEL)[k % 3], .02)
    if s.startswith("Engine"):
        sx = 1 if s.endswith("Port") else -1
        for y in (.62, 1.95):
            stump(b, (sx * 1.36, y, .90), (0, 0, -1), .085, S.STEEL, .1)
            stump(b, (sx * 1.25, y + .14, .90), (0, 0, -1), .03, S.BRONZE, .1)
    if s == "Ramp":
        for sx in (1, -1):
            for x in (.50, .94):
                stump(b, S.AX + V((sx * x, 0, -.035)), (sx * (1 if x > .7 else -1), 0, 0), .028, S.STEEL, .02)
    if s.startswith("Petal"):
        for n in {"Petal_Port": (1,), "Petal_Starboard": (2,), "Petals_Top": (3, 4)}[s]:
            d = S.ARMS[f"Petal_{n:02d}"]
            f_ = S.f_side(d["s"])
            for k in (-1, 1):
                stump(b, f_ @ (d["hub"] + d["axis"] * .24 * k), f_.to_3x3() @ (d["axis"] * k), .036, S.STEEL, .02)
    return b


# ---------------------------------------------------------------- what a hit does
HITS = {"Cabin": [((2.25, 1.35, -.35), .42), ((-2.05, -2.75, .55), .34), ((.45, .6, 2.15), .36), ((-1.9, 1.7, -1.0), .30), ((.9, -3.3, 1.45), .24)], "Collar": [((.95, -5.9, .05), .30), ((-1.05, -5.7, -1.3), .30)],
        "Engine_Port": [((1.85, .9, 1.5), .30), ((1.45, 2.3, 1.84), .26)], "Engine_Starboard": [((-1.80, 1.5, 1.6), .32), ((-1.45, .2, 1.55), .22)],
        "Tail": [((.6, 2.8, 2.1), .38), ((-.60, 4.1, 2.35), .40), ((.3, 4.3, 1.1), .30)], "Ramp": [((.45, 2.75, -.2), .34)]}


def dark(m):
    """A material of the whole craft that also takes soot: each corner's color darkens it."""
    i = S.kit.MATS.index(m)
    if i in BLACK:
        return BLACK[i]
    n = m.copy()
    n.name = m.name + " burnt"
    nt = n.node_tree
    p = nt.nodes.get("Principled BSDF")
    if p and not p.inputs["Emission Strength"].default_value:
        a, x = nt.nodes.new("ShaderNodeVertexColor"), nt.nodes.new("ShaderNodeMix")
        a.layer_name, x.data_type, x.blend_type = "Tone", "RGBA", "MULTIPLY"
        x.inputs["Factor"].default_value = 1
        nt.links.new(a.outputs["Color"], x.inputs[7])
        old = p.inputs["Base Color"].links
        if old:
            nt.links.new(old[0].from_socket, x.inputs[6])
        else:
            x.inputs[6].default_value = p.inputs["Base Color"].default_value
        nt.links.new(x.outputs[2], p.inputs["Base Color"])
    BLACK[i] = n
    return n


BLACK = {}


def hurt(obs, holes, name, at, frame=Matrix()):
    """The same surfaces after the hits: dented, holed, with torn lips and soot."""
    bm = bmesh.new()
    mats = []
    for o in obs:
        me = o.data.copy()
        me.transform(frame.inverted() @ o.matrix_world)
        k, old = len(mats), len(bm.faces)
        bm.from_mesh(me)
        bm.faces.ensure_lookup_table()
        for f in bm.faces[old:]:
            f.material_index += k
        mats += list(o.data.materials)
    holes = [(V(p), r, [(rnd.uniform(0, math.tau), rnd.randint(2, 7), rnd.uniform(.06, .18)) for _ in range(4)]) for p, r in holes]
    for size in (.5, .24, .11):
        es = [e for e in bm.edges if e.calc_length() > size and any(min((v.co - p).length for v in e.verts) < r * 1.5 + e.calc_length() * .5 for p, r, _ in holes)]
        if es:
            bmesh.ops.subdivide_edges(bm, edges=es, cuts=1)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    tone = bm.verts.layers.float_color.new("Tone")

    def reach(c, h):
        p, r, w = h
        d = c - p
        a = math.atan2(d.y * .8 + d.x * .3, d.z + d.x * .2)
        return d.length / (r * (1 + sum(k * math.sin(n * a + o) for o, n, k in w)))
    before = {e for e in bm.edges if len(e.link_faces) == 1}
    gone = [f for f in bm.faces if any(reach(f.calc_center_median(), h) < .72 for h in holes)]
    middle = sum((v.co for v in bm.verts), V()) / len(bm.verts)
    for v in bm.verts:
        soot = 1.0
        for h in holes:
            k = reach(v.co, h)
            if k < 3:
                soot = min(soot, .05 + .95 * max(0, min(1, (k - .7) / 2.3)) ** .9)
            if k < 1.5:
                v.co += (middle - h[0]).normalized() * h[1] * .30 * (1.5 - k) ** 2
        v[tone] = (soot, soot, soot, 1)
    bmesh.ops.delete(bm, geom=gone, context="FACES")
    torn, hot = len(mats), len(mats) + 1
    mats += [kit.MATS[TORN], kit.MATS[EMBER]]
    for e in [e for e in bm.edges if len(e.link_faces) == 1 and e not in before and e.calc_length() > .02]:
        f = e.link_faces[0]
        m = (e.verts[0].co + e.verts[1].co) / 2
        o = m - f.calc_center_median()
        if o.length < 1e-6:
            continue
        o.normalize()
        x = rnd.random()
        if x < .62:
            t = bm.verts.new(m + (o + f.normal * rnd.uniform(-.7, .7)) * min(.16, .03 + .05 * rnd.expovariate(1)))
        elif x < .78:
            t = bm.verts.new(m + o * .012)
        else:
            continue
        t[tone] = (.35, .35, .35, 1)
        g = bm.faces.new((e.verts[0], e.verts[1], t))
        g.material_index = torn if x < .62 else hot
        g.smooth = False
    bmesh.ops.translate(bm, verts=bm.verts, vec=-V(at))
    used = sorted({f.material_index for f in bm.faces})
    for f in bm.faces:
        f.material_index = used.index(f.material_index)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for i in used:
        me.materials.append(dark(mats[i]))
    me.set_sharp_from_angle(angle=math.radians(34))
    me.color_attributes.active_color_index = me.color_attributes.render_color_index = me.color_attributes.find("Tone")
    return me


# ---------------------------------------------------------------- the sections
def node(name, parent, loc=(0, 0, 0), data=None):
    o = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(o)
    o.parent, o.location = parent, loc
    return o


def copy_moves(ob, new):
    """The new node moves exactly as the old one does, in all its clips."""
    for name in list(kit.CLIPS):
        ways, frames = {}, None
        for o, prop, keys in kit.CLIPS[name]:
            if o is ob:
                ways[prop], frames = [v for _, v in keys], [f for f, _ in keys]
        if ways:
            S.move(name, new, frames, **ways)


bpy.context.view_layer.update()
top = node("GoodErrandSections", None)
center, names = {}, {}
for s in ID:
    P = [o.matrix_world @ v.co for o in mine[s] for c in [o, *([] if o.name.startswith("Inside") else o.children_recursive)] if c.type == "MESH" and not c.name.startswith(("Collision", "Trigger")) for o in [c] for v in o.data.vertices]
    P = np.array([tuple(p) for p in P])
    center[s] = V(((P.min(0) + P.max(0)) / 2 * .5 + P.mean(0) * .5).tolist())
    if s in ("Cabin", "Collar", "Petals_Top", "Tail", "Ramp"):
        center[s].x = 0
for s in ID:
    pre, c = ID[s][:10], center[s]
    head = node(ID[s], top, c)
    hull, lights = node(pre + "_Hull", head), node(pre + "_Lights", head)
    deep = kit.finish(inside(s), pre + "_Inside", head, recalc=False)
    deep.data.transform(T3(*-c))
    still, moving, names[s], solids = [], [], [], 0
    for o in mine[s]:
        names[s].append(o.name) if not o.name.startswith(("Collision", "Hull", "Trigger")) else None
        if o.name.startswith("Trigger"):
            bpy.data.objects.remove(o)
            continue
        solid = o.name.startswith("Collision")
        up = head if solid or o.name.startswith(ALWAYS) or o.type == "EMPTY" and not o.children and not o.name.startswith("Lamp") else lights if o.name.startswith(SHINES) else hull
        if solid:
            o.name = f"Collision_{pre}_{chr(97 + solids) if solids < 26 else 'z' + chr(71 + solids)}"
            solids += 1
        elif up is hull and o.type == "MESH":
            (moving if o.name.startswith("Petal_") and not o.name.startswith("PetalH") else still).append(o)
        o.parent = up
        if o.animation_data and any(q is o and p == "location" for k in kit.CLIPS.values() for q, p, _ in k):        # its clips say where it is from the middle of the craft
            f = bpy.data.objects.get(pre + "_Swing") or node(pre + "_Swing", hull, -c)
            o.parent = f
        else:
            o.location = o.location - c
    if s == "Ramp":                              # the ramp and its lip move, and so do their hurt looks
        r = kids["Ramp"]
        bpy.context.view_layer.update()
        bad = node(pre + "_Hurt", head)
        bad.hide_render = True
        m2, l2 = node("Ramp_Hurt", bad, r.location), None
        copy_moves(r, m2)
        lip = bpy.data.objects["Ramp_Lip"]
        l2 = node("Ramp_Lip_Hurt", m2, lip.location)
        copy_moves(lip, l2)
        for a, d, hs in ((r, m2, [((.45, 2.35, .0), .30)]), (lip, l2, [((-.4, 2.4, -.1), .26)])):
            me = hurt([k for k in a.children if k.type == "MESH" and not k.name.startswith("Collision")], [(a.matrix_world.inverted() @ V(p), q) for p, q in hs], d.name + "_Mesh", (0, 0, 0), a.matrix_world)
            node(d.name + "_Mesh", d, data=me)
    else:
        bpy.context.view_layer.update()
        bad = node(pre + "_Hurt", head, data=hurt([o for o in still if o.name not in ("Windows",)] + ([bpy.data.objects["Windows"]] if s == "Cabin" else []), HITS[s], pre + "_Hurt", c) if s in HITS else None)
        for o in moving:
            f = bpy.data.objects.get(pre + "_Hurt_Swing") or node(pre + "_Hurt_Swing", bad, -c)
            B = np.array([tuple(v.co) for v in o.data.vertices])
            plate = o.name.endswith("Plate")
            far = lambda a, b, B=B: V((B.min(0) * (1 - np.array((a, b, .5))) + B.max(0) * np.array((a, b, .5))).tolist())     # noqa: E731
            near_ = lambda q, B=B: V(B[np.linalg.norm(B - np.array(tuple(q)), axis=1).argmin()].tolist())     # noqa: E731
            big = .34 if s != "Petals_Top" else .22
            me = hurt([o], [(near_(far(.6, .3)), big), (near_(far(.4, .75)), big * .7)] if plate else [(V((.1, .8, 0)), .05)], o.name + "_Hurt", (0, 0, 0), o.matrix_world)
            d = node(o.name + "_Hurt", f, o.matrix_world.translation, me)
            d.rotation_mode, d.rotation_quaternion = "QUATERNION", o.rotation_quaternion
            copy_moves(o, d)
    print("SECTION", ID[s], [round(q, 2) for q in c], len(mine[s]), "parts", flush=True)
bpy.data.objects.remove(root)
for o in [o for o in top.children_recursive if "Collision" in o.name]:
    o.hide_render = True
OUT = os.path.join(S.OUT, "damage")
kit.CLIPS["Hatch_Open"] = kit.CLIPS.pop("Hatch_Open")
kit.export(top, os.path.join(OUT, "good_errand_sections.glb"))

# ---------------------------------------------------------------- the table
g = lambda v: [round(v[0], 3), round(v[2], 3), round(-v[1], 3)]     # noqa: E731
q_ = lambda q: [round(c, 5) for c in (q.x, q.z, -q.y, q.w)]     # noqa: E731
h1, h3 = S.ARMS["Petal_01"]["hub"], S.ARMS["Petal_03"]["hub"]
J = [("Cabin", "Collar", (0, -5.35, S.CZ), (0, -1, 0), 1.7), ("Cabin", "Petal_Port", h1, (1, 0, 0), .05), ("Cabin", "Petal_Starboard", (-h1.x, h1.y, h1.z), (-1, 0, 0), .05), ("Cabin", "Petals_Top", (0, h3.y, h3.z), (0, 0, 1), .1),
     ("Cabin", "Engine_Port", (1.36, 1.3, .95), (.1, 0, 1), .35), ("Cabin", "Engine_Starboard", (-1.36, 1.3, .95), (-.1, 0, 1), .35), ("Cabin", "Tail", (0, CUT, 1.8), (0, 1, 0), 1.6), ("Cabin", "Ramp", S.AX, (0, 1, 0), .1)]
stops = {s: sorted({n for n in names[s] if s != "Cabin"}) for s in ID}
stops["Cabin"] = ["Gear_Deploy"]
for s, more in dict(Collar=["CollarHatch_Open", "Interact_Collar", "Weapons_Deploy"], Petal_Port=["Petal_01_Close"], Petal_Starboard=["Petal_02_Close"], Petals_Top=["Petal_03_Close", "Petal_04_Close"],
                    Tail=["FTL_Charge"], Ramp=["Hatch_Open", "Ramp_Higher", "Ramp_Lower", "Interact_Ramp"]).items():
    stops[s] += more


def loose(s, by, turn, axis):
    return dict(section=ID[s], position=g(center[s] + V(by)), turn=q_(Quaternion(V(axis).normalized(), math.radians(turn))))


states = dict(
    damaged=dict(hurt=[ID[s] for s in ("Cabin", "Petal_Starboard", "Engine_Starboard")], gone=[], loose=[]),
    heavily_damaged=dict(hurt=[ID[s] for s in ("Cabin", "Collar", "Petal_Port", "Petals_Top", "Engine_Port", "Tail")], gone=[ID["Petal_Starboard"]], loose=[loose("Engine_Starboard", (-2.1, 2.6, 1.1), 38, (.4, .2, 1))]),
    destroyed=dict(hurt=list(ID.values()), gone=[], loose=[loose("Collar", (.5, -2.6, -.5), 24, (1, .2, .4)), loose("Petal_Port", (2.5, -1.2, .6), 52, (.2, 1, .3)), loose("Petal_Starboard", (-2.9, .5, -.4), 75, (.5, 1, .1)),
                                                           loose("Petals_Top", (.6, -1.1, 2.3), 33, (1, .3, 0)), loose("Engine_Port", (2.2, 1.9, 1.2), 46, (.3, .4, 1)), loose("Engine_Starboard", (-2.6, 3.0, .8), 95, (.6, .1, 1)),
                                                           loose("Tail", (-.4, 3.0, 1.0), 28, (1, .5, .2)), loose("Ramp", (.9, 2.7, -1.1), 64, (1, 0, .3))]))
sec = {ID[s]: dict(mass_kg=KG[s], strength=STRONG[s], core=s == "Cabin", hull=SIDE[s], rooms=[], stops=stops[s]) for s in ID}
with open(os.path.join(OUT, "good_errand_sections.json"), "w", encoding="utf8") as f:
    json.dump(dict(version=1, joins=[dict(between=[ID[a], ID[b]], at=g(p), direction=g(V(d).normalized()), area_m2=q) for a, b, p, d, q in J], sections=sec, states=states), f, indent=1)
print("WROTE", len(sec), "sections", len(J), "joins", sum(KG.values()), "kg")
