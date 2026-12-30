"""Damage states and lonely things in space for the Rimewatch.

damage/long_winter_damaged.glb  scorched and breached, half her lights out, decks and frames showing
damage/long_winter_wreck.glb    broken into six pieces, Piece_01 to Piece_06, each with its own pivot and collision
space/derelict.glb              the Lamplighter, an older 60 m cutter, iced over; one way in, Entry_01
space/beacon.glb                the Long Lamp, a 15 m distress beacon (Beacon_Pulse, Interact_01)
space/satellite_a.glb           Listener, hears life signs and distress calls across a border
space/satellite_b.glb           Cache, stores of air, heat and food that anyone in trouble may open (Cache_Open)

Run build_ship.py first. Queue:  python ../tools/run_blender.py build_space.py [31 32 33 34 35] [final]
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh
import bpy
from mathutils import Matrix, Vector, noise
from kit import *

fresh(9)
scene = bpy.context.scene
SCORCH, EMBER, RIME = len(MATS), len(MATS) + 1, len(MATS) + 2
MATS += [material("Scorched armor", (.035, .030, .028), .3, .8), material("Cooling metal", (.9, .25, .06), .2, .6, 1.2, (1, .22, .04)),
         material("Old ice", (.74, .76, .78), 0, .55)]
os.makedirs(os.path.join(HERE, "damage"), exist_ok=True)
os.makedirs(os.path.join(HERE, "space"), exist_ok=True)
S30 = math.radians(30)
PITCH, OUTER = 10.0, 16.63


def cavity(bm, x, z, f, y0, y1, ends=(True, True), roll=0.0, warm=0.0, door=None):
    """What is really inside a pressure module: lining, ring frames, two decks, a corridor wall, pipes and torn cable."""
    m = Matrix.Translation((x, 0, z)) @ Matrix.Rotation(roll, 4, "Y")
    ring = lambda g, y: [m @ p for p in hexring(g, y)]
    lining = [ring(f - .8, y0), ring(f - .8, y1)]
    if door is None:
        sweep(bm, lining[::-1], [SLATE])
    else:                                             # one face is left open round a hatch: face, first and last y, half width
        face, d0, d1, dt = door
        w = hexface(f - .8, face, x, z)
        a, b = lining
        for k in range(12):
            p = [a[k], a[(k + 1) % 12], b[(k + 1) % 12], b[k]]
            q = [w.inverted() @ v for v in p]
            if max(abs(v.z) for v in q) < .01 and max(v.y for v in q) - min(v.y for v in q) > 1:
                t0, t1 = min(v.y for v in q), max(v.y for v in q)
                for u0, u1, s0, s1 in ((y0, d0, t0, t1), (d1, y1, t0, t1), (d0, d1, t0, -dt), (d0, d1, dt, t1)):
                    bm.faces.new([bm.verts.new(w @ Vector(c)) for c in ((u0, s0, 0), (u0, s1, 0), (u1, s1, 0), (u1, s0, 0))]).material_index = SLATE
            else:
                bm.faces.new([bm.verts.new(v) for v in p]).material_index = SLATE
    n = max(2, round((y1 - y0) / 2.0))
    for i in range(n + 1):                            # ring frames
        y = y0 + (y1 - y0) * i / n
        a, b = ring(f - .8, y), ring(f - 1.7, y)
        for d in (-.12, .12):
            va, vb = [bm.verts.new(p + Vector((0, d, 0))) for p in a], [bm.verts.new(p + Vector((0, d, 0))) for p in b]
            for k in range(12):
                q = (va[k], va[(k + 1) % 12], vb[(k + 1) % 12], vb[k])
                bm.faces.new(q if d < 0 else q[::-1]).material_index = GREY
        c, e = [bm.verts.new(p + Vector((0, -.12, 0))) for p in b], [bm.verts.new(p + Vector((0, .12, 0))) for p in b]
        for k in range(12):
            bm.faces.new((c[k], c[(k + 1) % 12], e[(k + 1) % 12], e[k])).material_index = CORAL if i % 3 == 0 else GREY
    for h in (-1.45, 1.35):                           # decks, their edges bitten away
        half = (f - 1.0) / S3 - abs(h) / S3
        cells = max(3, round((y1 - y0) / .8))
        for i in range(cells):
            for k in range(7):
                mid_u, mid_y = -half + 2 * half * (k + .5) / 7, y0 + (y1 - y0) * (i + .5) / cells
                if random.random() < .10 or (door and h > 0 and mid_u < .8 and door[1] - .9 < mid_y < door[2] + .9):
                    continue
                u0, u1 = -half + 2 * half * k / 7, -half + 2 * half * (k + 1) / 7
                block(bm, ((u0 + u1) / 2, y0 + (y1 - y0) * (i + .5) / cells, h), (u1 - u0 - .02, (y1 - y0) / cells - .02, .14), GREY if (i + k) % 3 else SLATE, m)
    for i in range(cells):                            # corridor wall between cabins
        if random.random() > .2:
            y = y0 + (y1 - y0) * (i + .5) / cells
            block(bm, (.9, y, -.05), (.10, (y1 - y0) / cells * .96, 2.6), FROST if i % 2 else HEARTH if random.random() < warm else GREY, m)
    for u, h, r, mat in ((-2.0, 1.1, .12, CORAL), (-1.6, 1.12, .08, GREY), (1.9, 1.08, .14, SLATE), (-1.9, -1.75, .10, GREY), (1.5, -1.8, .12, CORAL)):
        if door and u < 0 and h > 0:                  # pipes on the hatch side stop short of the way in
            tube(bm, m @ Vector((u, y0, h)), m @ Vector((u, door[1] - .6, h)), r, mat, 7)
            tube(bm, m @ Vector((u, door[2] + .6, h)), m @ Vector((u, y1, h)), r, mat, 7)
            continue
        gap = y0 + (y1 - y0) * random.uniform(.35, .6)
        tube(bm, m @ Vector((u, y0, h)), m @ Vector((u, gap, h)), r, mat, 7)
        tube(bm, m @ Vector((u, gap, h)), m @ Vector((u + random.uniform(-.4, .4), gap + .5, h - .5)), r, mat, 7)
        tube(bm, m @ Vector((u, gap + 1.2, h)), m @ Vector((u, y1, h)), r, mat, 7)
    for flag, y, flip in ((ends[0], y0, False), (ends[1], y1, True)):
        if flag:                                      # bulkhead with a shut door
            fr = m @ endframe(y + (.02 if not flip else -.02), not flip)
            pts = [fr.inverted() @ p for p in ring(f - .8, y)]
            area = sum(pts[i].x * pts[(i + 1) % 12].y - pts[(i + 1) % 12].x * pts[i].y for i in range(12))
            quad = [(p.x, p.y) for p in (pts if area > 0 else pts[::-1])]
            flat(bm, fr, quad, 0, SLATE)
            tile(bm, fr, rect(0, -.25, 1.1, 2.2), 0, .08, .03, CORAL)


def take_ship():
    """The real ship as plain meshes in ship coordinates, module by module."""
    ship = bring_in("long_winter.glb")
    only()
    scene.frame_set(1)
    out, deps = {}, bpy.context.evaluated_depsgraph_get()
    names = [m.name for m in MATS]
    for ob in visible_meshes(ship):
        if ob.name.startswith("BayField"):
            continue
        bm = bmesh.new()
        me = ob.evaluated_get(deps).to_mesh()
        bm.from_mesh(me)
        bm.transform(ob.matrix_world)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=.0005)       # the file splits corners; whole panes must hang together
        slots = [names.index(s.material.name.split(".")[0]) for s in ob.material_slots]
        for f in bm.faces:
            f.material_index = slots[f.material_index]
        for uv in list(bm.loops.layers.uv):
            bm.loops.layers.uv.remove(uv)
        out[ob.name.split(".")[0]] = bm
    for ob in [ship, *ship.children_recursive]:
        bpy.data.objects.remove(ob)
    return out


def rough(p, scale=.45):
    return noise.noise(p * scale) * .6 + noise.noise(p * scale * 3.1) * .3


def hot_rim(bm, torn, wide=.075):
    """A thin line of glowing metal along freshly torn edges, broken where the metal has already cooled."""
    for e in torn:
        if not e.is_valid or len(e.link_faces) != 1 or e.link_faces[0].calc_area() < .02 or not .03 < e.calc_length() < 1.6:
            continue
        a, b = e.verts
        mid = (a.co + b.co) / 2
        if rough(mid, .9) < -.10:
            continue
        f = e.link_faces[0]
        f.normal_update()
        along = (b.co - a.co).normalized()
        into = f.normal.cross(along)
        into = into if into.dot(f.calc_center_median() - mid) > 0 else -into
        up = f.normal * .012
        q = [a.co + up, b.co + up, b.co + up + into * wide, a.co + up + into * wide]
        if (q[1] - q[0]).cross(q[2] - q[1]).dot(f.normal) < 0:
            q.reverse()
        bm.faces.new([bm.verts.new(p) for p in q]).material_index = EMBER


def tear(bm, c, r, depth=None, stretch=1.0, hot=True):
    """Tears a ragged hole of radius r about c, scorches round it, curls the lips and leaves the edges hot."""
    depth = depth or r
    inv = 1 / stretch
    dist = lambda p: Vector(((p.x - c.x), (p.y - c.y) * inv, (p.z - c.z))).length
    for _ in range(4):
        near = [e for e in bm.edges if e.calc_length() > .9 and dist((e.verts[0].co + e.verts[1].co) / 2) < r * 1.5 + e.calc_length() * .5]
        if not near:
            break
        bmesh.ops.subdivide_edges(bm, edges=near, cuts=1)
        bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    ragged = lambda p: r * (1 + .55 * noise.noise(p * .5) + .16 * noise.noise(p * 2.1))
    near = [f for f in bm.faces if len(f.verts) > 3 and dist(f.calc_center_median()) < r * 2.2]
    bmesh.ops.triangulate(bm, faces=near)
    cut = []
    for e in list(bm.edges):                          # cut exactly along a ragged outline, so no loose slivers are left
        a, b = e.verts
        da, db = dist(a.co) - ragged(a.co), dist(b.co) - ragged(b.co)
        if da * db < 0 and .04 < da / (da - db) < .96:
            cut.append(bmesh.utils.edge_split(e, a, da / (da - db))[1])
    if cut:
        bmesh.ops.connect_verts(bm, verts=cut)
    gone = [f for f in bm.faces if dist(f.calc_center_median()) < ragged(f.calc_center_median())]
    lost = set(gone)
    torn = [e for e in {e for f in gone for e in f.edges} if any(f not in lost for f in e.link_faces)]
    bmesh.ops.delete(bm, geom=gone, context="FACES")
    lights_out(bm, lambda p: dist(p) < r * 3.2)
    for f in bm.faces:
        p = f.calc_center_median()
        if dist(p) / ragged(p) < 1.15:
            f.material_index = SCORCH
    for v in bm.verts:
        d = dist(v.co) / r
        if d < 1.6:
            v.co += (v.co - c).normalized() * random.uniform(-.05, .12) * (1.6 - d)
    torn = [e for e in torn if e.is_valid]
    if hot:
        hot_rim(bm, torn)
    soot(bm, [(c, r * 1.25, stretch)])


def soot_shading(on):
    """Multiplies every color by the Soot vertex color, which travels in the glTF as COLOR_0."""
    for m in MATS:
        nt, b = m.node_tree, m.node_tree.nodes["Principled BSDF"]
        for n in [n for n in nt.nodes if n.name.startswith("Soot")]:
            nt.nodes.remove(n)
        if on:
            v, x = nt.nodes.new("ShaderNodeVertexColor"), nt.nodes.new("ShaderNodeMix")
            v.name, v.layer_name, x.name = "Soot color", "Soot", "Soot mix"
            x.data_type, x.blend_type = "RGBA", "MULTIPLY"
            x.inputs[0].default_value = 1
            x.inputs[6].default_value = b.inputs["Base Color"].default_value
            nt.links.new(v.outputs["Color"], x.inputs[7])
            nt.links.new(x.outputs[2], b.inputs["Base Color"])


def painted(bm):
    """The soot layer of a mesh, clean where nothing has burned."""
    lay = bm.loops.layers.float_color.get("Soot")
    if lay is None:
        lay = bm.loops.layers.float_color.new("Soot")
        for f in bm.faces:
            for l in f.loops:
                l[lay] = (1, 1, 1, 1)
    return lay


def soot(bm, hits):
    """Burns that are black at the heart and fade out into clean plate. hits: centre, radius, stretch along the hull."""
    away = lambda p, c, st: Vector((p.x - c.x, (p.y - c.y) / st, p.z - c.z)).length
    for _ in range(3):
        long = [e for e in bm.edges if e.calc_length() > 1.5 and any(away((e.verts[0].co + e.verts[1].co) / 2, c, st) < r * 2.3 + e.calc_length() * .4 for c, r, st in hits)]
        if not long:
            break
        painted(bm)
        bmesh.ops.subdivide_edges(bm, edges=long, cuts=1)
        bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    lay = painted(bm)
    clean = {}
    for v in bm.verts:
        k = 1.0
        for c, r, st in hits:
            t = min(1, max(0, (away(v.co, c, st) / (r * (1 + .5 * rough(v.co, .5))) - .55) / 1.65))
            k *= .06 + .94 * t * t * (3 - 2 * t)
        clean[v] = k
    for f in bm.faces:
        for l in f.loops:
            k = clean[l.vert]
            l[lay] = (l[lay][0] * k, l[lay][1] * k, l[lay][2] * k, 1)
    lights_out(bm, lambda p: any(away(p, c, st) < r * 1.5 for c, r, st in hits))


def lights_out(bm, test, keep=0.0):
    """Whole panes go dark together, however many triangles they are made of."""
    todo = {f for f in bm.faces if f.material_index in (CABIN, HEARTH, SIGNAL)}
    for first in list(bm.faces):
        if first not in todo:
            continue
        todo.discard(first)
        pane, front = [first], [first]
        while front:
            for e in front.pop().edges:
                for g in e.link_faces:
                    if g in todo:
                        todo.discard(g)
                        pane.append(g)
                        front.append(g)
        if test(sum((f.calc_center_median() for f in pane), Vector()) / len(pane)) and random.random() >= keep:
            for f in pane:
                f.material_index = DARK


def polar(deg, r):
    return Vector((r * math.cos(math.radians(deg)), 0, r * math.sin(math.radians(deg))))


BREACH = {                                            # module: direction, centre radius, width, breach station, size, stretch
    "Module_Sliding_TopStbd": (120, OUTER, 8.0, 6.0, 3.1, 1.7),
    "Module_Sliding_Port": (0, OUTER, 8.0, 14.0, 3.6, 1.6),
    "Module_Fixed_UpperPort": (30, PITCH, 8.6, -20.0, 3.3, 1.7),
}
stage = Stage(lens=60)
KEY, RIM = (-.25, -1.0, .85), (.5, .9, .35)


def show(name, view, objects, margin=.04, light=(KEY, RIM), clips=(), frame=1):
    if wanted(name):
        only(*clips)
        scene.frame_set(frame)
        for ob in scene.objects:
            if ob.type == "MESH":
                ob.hide_render = ob not in objects or is_helper(ob)
        stage.frame_up(view, *light, corners(objects), margin)
        stage.shoot(name)


# ---------------------------------------------------------------- damaged
if wanted("31_damaged"):
    soot_shading(True)
    parts = take_ship()
    root = empty("LongWinter_Damaged", None)
    inside = bmesh.new()
    for n, (deg, rad, f, y, r, stretch) in BREACH.items():
        axis = polar(deg, rad)
        c = polar(deg, rad + f * .47) + Vector((0, y, 0))
        tear(parts[n], c, r, stretch=stretch)
        rail = n.replace("Module", "Rail")
        if rail in parts:
            tear(parts[rail], c, r, stretch=stretch)
        cavity(inside, axis.x, axis.z, f, y - r * stretch - 1.6, y + r * stretch + 1.6, warm=.7)
    keel_hit = Vector((9.6, 2.0, -15.5))
    tear(parts["Keel_CraftBay"], keel_hit, 2.6, stretch=1.6)
    cavity(inside, 5.0, -14.2, 8.4, -3.8, 7.6, warm=.7)
    for n, bm in parts.items():
        soot(bm, [(Vector((14, -8, 12)), 2.6, 1.6), (Vector((7, -47, 5)), 2.4, 1.5), (Vector((-3, 48, 2)), 3.5, 1), (Vector((9.5, -30, -13)), 2.4, 1.8), (Vector((-12, 30, 15)), 3, 1.4)])
        lights_out(bm, lambda p: p.y > 6 or p.z > 9 and p.x < 2, .12)
        if n.startswith(("FTL_CoilGlow_04", "FTL_CoilGlow_05", "FTL_EmitterGlow")):
            lights_out(bm, lambda p: True)
        if n in ("Engine_UpperPort", "Engine_Dorsal", "Engine_UpperPort_Glow", "Engine_Dorsal_Glow"):
            soot(bm, [(Vector((8, 46, 6)), 6, 1)])
        finish(bm, n + "_Damaged", root)
    painted(inside)
    finish(inside, "BreachInteriors", root)
    unwrap(root)
    print("BUILD OK damaged triangles", triangles(root))
    export("damage/long_winter_damaged.glb", root)
    for n, (deg, rad, f, y, r, stretch) in BREACH.items():
        stage.point(polar(deg, rad + f * .2) + Vector((0, y, 0)), 4500, (1, .62, .34), .6)
    stage.point((6.2, 2, -14.2), 4000, (1, .62, .34), .6)
    show("31_damaged", (.95, -1.0, .36), visible_meshes(root))
    for ob in [*root.children_recursive, root]:
        bpy.data.objects.remove(ob)

# ---------------------------------------------------------------- wreck
if wanted("32_wreck"):
    soot_shading(True)
    parts = take_ship()
    BREAK = -2.0                                      # her back breaks at the forward coil gap
    pieces = {i: [] for i in range(1, 7)}


    def split(bm, y):
        """Cuts a mesh in two at a ragged station and returns the stern half."""
        for _ in range(3):
            long = [e for e in bm.edges if e.calc_length() > 1.6 and min(abs(v.co.y - y) for v in e.verts) < 5 and (e.verts[0].co.y - y - 3) * (e.verts[1].co.y - y + 3) < 9]
            long = [e for e in long if min(v.co.y for v in e.verts) < y + 3 and max(v.co.y for v in e.verts) > y - 3]
            if long:
                bmesh.ops.subdivide_edges(bm, edges=long, cuts=1)
                bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
        aft = bm.copy()
        where = lambda f: f.calc_center_median().y - y - 2.2 * rough(f.calc_center_median(), .35) * 2
        for half, side in ((bm, 1), (aft, -1)):
            gone = {f for f in half.faces if where(f) * side > (0 if side > 0 else -1e-9)}
            torn = [e for e in {e for f in gone for e in f.edges} if any(f not in gone for f in e.link_faces)]
            bmesh.ops.delete(half, geom=list(gone), context="FACES")
            hot_rim(half, [e for e in torn if e.is_valid])
            lay = painted(half)
            for f in half.faces:
                for l in f.loops:
                    t = min(1, abs(l.vert.co.y - y) / (6 + 3 * rough(l.vert.co, .4)))
                    k = .10 + .90 * t * t * (3 - 2 * t)
                    l[lay] = tuple(v * k for v in l[lay][:3]) + (1,)
        return aft


    inner_names = [n for n in parts if n.startswith("Module_Fixed")]
    fore, aft = bmesh.new(), bmesh.new()
    for n, bm in parts.items():
        c = sum((v.co for v in bm.verts), Vector()) / max(len(bm.verts), 1)
        if n.startswith(("Module_Bridge", "BridgeVisor", "WatchLamp", "BridgeRoof")):
            pieces[1].append(bm)
        elif n.startswith(("Keel", "BayDoor", "AirlockDoor")) or n == "Engine_Keel" or n == "Engine_Keel_Glow":
            if n == "Keel_CraftBay":
                tear(bm, Vector((-8.6, -10, -12.5)), 3.4, stretch=1.7)
                extra = bmesh.new()
                cavity(extra, -4.6, -14.2, 8.4, -17.5, -2.5)
                pieces[4].append(extra)
            if n == "KeelTrunk":                      # the passage up to the hub, ripped open along its top
                pts = [v.co.copy() for v in bm.verts]
                lo, hi = (Vector(tuple(f(q[k] for q in pts) for k in range(3))) for f in (min, max))
                for f in bm.faces:
                    f.material_index = SLATE
                for t in (.18, .5, .8):
                    tear(bm, Vector(((lo.x + hi.x) / 2, lo.y + (hi.y - lo.y) * t, hi.z)), (hi.x - lo.x) * .5, stretch=2.6)
                extra = bmesh.new()
                mid = (lo + hi) / 2
                cavity(extra, mid.x, mid.z, (hi.z - lo.z) * .96, lo.y + 1, hi.y - 1)
                pieces[4].append(extra)
            pieces[4].append(bm)
        elif n.endswith(("Sliding_TopPort", "Sliding_Port")):
            pieces[5].append(bm)
        elif n.endswith(("Sliding_TopStbd", "Sliding_Stbd")):
            pieces[6].append(bm)
        elif n in inner_names or n in ("FTL_DriveCore", "LadderFrame"):
            pieces[3].append(split(bm, BREAK))
            pieces[2].append(bm)
        else:
            pieces[2 if c.y < BREAK else 3].append(bm)
    for deg in (30, 90, 150, 210, 330):               # decks and frames standing out of the broken ends
        p = polar(deg, PITCH)
        cavity(fore, p.x, p.z, 8.6, BREAK - 9, BREAK + random.uniform(-.8, 1.2), (True, False))
        cavity(aft, p.x, p.z, 8.6, BREAK + random.uniform(-1.2, .8), BREAK + 9, (False, True))
    pieces[2].append(fore)
    pieces[3].append(aft)
    tear(pieces[5][0], polar(60, OUTER + 3.6) + Vector((0, -2, 0)), 3.0, stretch=1.8)
    extra = bmesh.new()
    cavity(extra, polar(60, OUTER).x, polar(60, OUTER).z, 8.0, -9, 5)
    pieces[5].append(extra)
    neck = next(b for b in pieces[1] if max(v.co.y for v in b.verts) - min(v.co.y for v in b.verts) > 8)      # the bridge tore off at its neck
    pts = [v.co.copy() for v in neck.verts]
    lo, hi = (Vector(tuple(g(q[k] for q in pts) for k in range(3))) for g in (min, max))
    f_ = (hi.x - lo.x) * S3 / 2
    ragged = lambda p: hi.y - 2.2 + 1.6 * rough(p, .5) * 2
    for b in pieces[1]:
        for _ in range(2):
            long = [e for e in b.edges if e.calc_length() > 1.4 and max(v.co.y for v in e.verts) > hi.y - 5]
            if long:
                bmesh.ops.subdivide_edges(b, edges=long, cuts=1)
                bmesh.ops.triangulate(b, faces=[f for f in b.faces if len(f.verts) > 4])
        bmesh.ops.delete(b, geom=[f for f in b.faces if f.calc_center_median().y > ragged(f.calc_center_median())], context="FACES")
    extra = bmesh.new()
    cavity(extra, (lo.x + hi.x) / 2, 0, f_ * .97, hi.y - 8, hi.y - .6, (True, False))
    pieces[1].append(extra)
    for b in pieces[1]:
        soot(b, [(Vector((0, hi.y, 0)), 3.6, 1.2)])
    DRIFT = {1: ((3, -26, -6), (18, 24, -14)), 2: ((-2, -6, 3), (4, -9, 3)), 3: ((4, 20, 6), (-7, 13, 9)), 4: ((6, 2, -20), (-5, 4, 6)),
             5: ((26, 6, 13), (10, -22, -16)), 6: ((-27, 10, 6), (-9, 20, 13))}
    root = empty("LongWinter_Wreck", None)
    for i, bms in pieces.items():
        pts = [v.co for bm in bms for v in bm.verts]
        lo, hi = (Vector(tuple(f(p[k] for p in pts) for k in range(3))) for f in (min, max))
        c = (lo + hi) / 2
        pivot = empty(f"Piece_{i:02d}", root, c + Vector(DRIFT[i][0]), size=4)
        pivot.rotation_euler = tuple(math.radians(v) for v in DRIFT[i][1])
        whole = bmesh.new()
        for bm in bms:
            lights_out(bm, lambda p: True, .015)
            painted(bm)
            tmp = bpy.data.meshes.new("tmp")
            bm.to_mesh(tmp)
            whole.from_mesh(tmp)
            bpy.data.meshes.remove(tmp)
            bm.free()
        whole.transform(Matrix.Translation(-c))
        soot(whole, [(Vector([random.uniform(a, b) for a, b in zip(lo - c, hi - c)]), random.uniform(1.8, 3.4), random.uniform(1.2, 2)) for _ in range(4)])
        finish(whole, f"Piece_{i:02d}_Mesh", pivot)
        collider(f"Collision_Piece_{i:02d}", pivot, [Vector((x, y, z)) * .96 for x in (lo - c).to_tuple()[:1] + (hi - c).to_tuple()[:1] for y in ((lo - c).y, (hi - c).y) for z in ((lo - c).z, (hi - c).z)])
    unwrap(root)
    print("BUILD OK wreck triangles", triangles(root), "pieces", len(pieces))
    export("damage/long_winter_wreck.glb", root)
    show("32_wreck", (.95, -1.0, .30), visible_meshes(root), .02)
    for ob in [*root.children_recursive, root]:
        bpy.data.objects.remove(ob)

# ---------------------------------------------------------------- derelict: the Lamplighter
soot_shading(False)
if wanted("33_derelict"):
    root = empty("Lamplighter_Derelict", None)
    bm = bmesh.new()


    def prism(x, z, f, y0, y1, slope=0.0, warm=False, stove=None):
        """An older pattern of module: riveted hoops, small round-cornered plates, few windows."""
        o = Vector((x, 0, z))
        sweep(bm, [[p + o for p in hexring(f * .9, y0 - .5)], [p + o for p in hexring(f, y0)], [p + o for p in hexring(f, y1)], [p + o for p in hexring(f * .85, y1 + .8)]], [SLATE] * 3, (SLATE, SLATE))
        half = f / S3 / 2 - .25
        for j in range(6):
            m = hexface(f, j, x, z)
            n = round((y1 - y0) / 2.6)
            for i in range(n):
                a, b = y0 + (y1 - y0) * i / n + .05, y0 + (y1 - y0) * (i + 1) / n - .05
                if (i, j) in ((n // 2, 0), (n // 2, 5)):
                    window_run(bm, m, a, b, 0, 0)
                    continue
                for t0, t1 in ((-half, -.05), (.05, half)):
                    if random.random() < .07:         # plates lost to a century of grit
                        for q in range(3):
                            tube(bm, m @ Vector((a, t0 + (t1 - t0) * (q + .5) / 3, .06)), m @ Vector((b, t0 + (t1 - t0) * (q + .5) / 3, .06)), .05, SLATE, 5)
                        continue
                    p = m @ Vector(((a + b) / 2, (t0 + t1) / 2, 0))
                    frost = noise.noise(p * .16 + Vector((3, 1, 7)))      # rime spreads in drifts along the shaded side
                    mat = RIME if frost > .16 else CORAL if i == 2 else GREY
                    if random.random() < .12:         # sprung from its fasteners at one end, or buckled
                        lift = random.uniform(.10, .38)
                        q = m @ Matrix.Translation(((a + b) / 2, (t0 + t1) / 2, .10 + lift * .5)) @ Matrix.Rotation(random.choice((-1, 1)) * lift / (b - a) * 1.6, 4, "Y") @ Matrix.Rotation(random.uniform(-.10, .10), 4, "Z")
                        block(bm, (0, 0, 0), ((b - a) * .97, (t1 - t0) * .95, .07), mat, q)
                        continue
                    panel(bm, m, a, b, t0, t1, mat, .14 + random.uniform(0, .04) + (.05 if mat == RIME else 0))
            for _ in range(5):                        # pits and gouges from a century of ice grains
                u, t = random.uniform(y0 + 1, y1 - 1), random.uniform(-half * .8, half * .8)
                s = random.uniform(.10, .30)
                lathe(bm, m @ Matrix.Translation((u, t, .13)), [(0, s * 1.5), (.09, s), (.06, s * .6)], [SLATE, DARK], (None, DARK), 7)
            for i in range(0, n + 1, 2):
                y = y0 + (y1 - y0) * i / n
                tile(bm, m, rect(y, 0, .30, f / S3 * .98), 0, .30, .06, SLATE)


    F = 7.0
    prism(0, 0, F, -30, 18)
    prism(6.9, -2.0, 6.0, -14, 20)
    prism(-6.9, -2.0, 6.0, -6, 24)
    wound = hexface(F, 2) @ Vector((-17.5, 0, 0))     # what killed her: one blow through the side of the main hull
    tear(bm, wound, 2.7, stretch=1.9, hot=False)
    cavity(bm, 0, 0, F, -24.5, -10.5)
    for k in range(7):                                # skin peeled back round it
        a = 2 * math.pi * k / 7 + .3
        at = hexface(F, 2) @ Vector((-17.5 + 5.0 * math.cos(a), 1.6 * math.sin(a), .25))
        out = hexface(F, 2).to_3x3() @ Vector((math.cos(a) * .7, math.sin(a) * .7, .8))
        block(bm, (0, 0, .45), (.9 + .5 * (k % 3), .05, 1.0 + .4 * (k % 2)), SLATE, pointing(at, out) @ Matrix.Rotation(a, 4, "Z"))
    for cx, cz, f0, y in ((-6.9, -2.0, 6.0, -6.5), (6.9, -2.0, 6.0, -14.5)):         # bow bulkheads: ribs, a torn collar, dead lamps and rime
        cap = Matrix.Translation((cx, 0, cz)) @ endframe(y)
        for a in range(6):
            q = cap @ Matrix.Rotation(math.radians(60 * a + 30), 4, "Z")
            block(bm, (1.75, 0, .14), (1.7, .22, .28), GREY, q, .03)
            tile(bm, q @ Matrix.Rotation(math.radians(30), 4, "Z"), [(1.15, -.42), (2.45, -.95), (2.45, .95), (1.15, .42)], 0, .10, .05, (RIME, GREY, FROST, SLATE, RIME, GREY)[a])
        lathe(bm, cap, [(0, 1.05), (.30, 1.0), (.34, .80), (.05, .74)], [SLATE, GREY, SLATE], (None, DARK), 20)
        for a in range(3):
            lathe(bm, cap @ Matrix.Rotation(math.radians(120 * a), 4, "Z") @ Matrix.Translation((2.2, 0, .1)), [(0, .16), (.14, .13)], CORAL, (None, DARK), 8)
        tube(bm, cap @ Vector((.7, .5, .3)), cap @ Vector((1.5, 1.7, .9)), .05, SLATE)
        tube(bm, cap @ Vector((-.8, .2, .3)), cap @ Vector((-1.2, -1.5, .7)), .04, CORAL)
    for x, y in ((3.4, -8), (3.4, 10), (-3.4, 0), (-3.4, 14)):
        block(bm, (x, y, -1.0), (1.6, 2.2, 2.4), SLATE, bevel=.2)
    bow = endframe(-30.5)                             # her lamp, long out: a great dish in a barred hood
    lathe(bm, bow, [(0, 3.0), (1.6, 3.2), (2.2, 3.0), (2.2, 2.7), (.8, .8)], [GREY, FROST, SLATE, SLATE], (None, DARK), 24)
    for k in range(-2, 3):
        tube(bm, bow @ Vector((k * 1.0, -math.sqrt(8.4 - k * k), 2.25)), bow @ Vector((k * 1.0, math.sqrt(8.4 - k * k), 2.25)), .10, SLATE, 6)
    for x, z, y in ((0, 0, 18.8), (6.9, -2, 20.8), (-6.9, -2, 24.8)):        # cold engines
        lathe(bm, pointing((x, y, z), (0, 1, 0)), [(0, 1.9), (1.0, 1.7), (1.3, 1.0), (2.2, 1.5), (3.6, 2.1), (4.8, 2.3), (4.8, 2.15), (2.2, 1.2)], [SLATE, SLATE, GREY, SLATE, GREY, SLATE, DARK], (None, DARK), 20)
    sweep(bm, [hexring(9.2, 21.8), hexring(12.5, 22.1), hexring(12.5, 23.3), hexring(9.2, 23.6)], [SLATE, GREY, SLATE])      # one early drive coil
    for a in (30, 90, 150):
        tube(bm, polar(a, 2.5) + Vector((0, 22.7, 0)), polar(a, 6) + Vector((0, 22.7, 0)), .3, SLATE, 8)
    tube(bm, (0, -4, 3.4), (.6, -4.6, 8.2), .12, SLATE)               # snapped mast
    tube(bm, (.6, -4.6, 8.2), (2.9, -5.4, 9.0), .09, SLATE)
    # one way in: a hatch standing open on the starboard module, with the room behind it
    m = hexface(6.0, 2, -6.9, -2.0)
    hole = m @ Vector((6, 0, 0))
    doomed = [f for f in bm.faces if (f.calc_center_median() - hole).length < 1.75 and f.normal.length >= 0]
    bmesh.ops.delete(bm, geom=doomed, context="FACES")
    big = [f for f in bm.faces if len(f.verts) == 4 and f.calc_area() > 60 and abs((m.inverted() @ f.calc_center_median()).z) < .15]
    for f in big:                                     # the hull skin itself: rebuilt round the opening
        q = [m.inverted() @ v.co for v in f.verts]
        x0, x1, t0, t1 = min(p.x for p in q), max(p.x for p in q), min(p.y for p in q), max(p.y for p in q)
        bm.faces.remove(f)
        for r in (((x0 + 5.1) / 2 - 0, 0, 5.1 - x0, t1 - t0), ((x1 + 6.9) / 2, 0, x1 - 6.9, t1 - t0), (6, (t0 - 1.25) / 2, 1.8, -1.25 - t0), (6, (t1 + 1.25) / 2, 1.8, t1 - 1.25)):
            flat(bm, m, rect(*r), 0, SLATE)
    rim = [(5.1, -1.25), (6.9, -1.25), (6.9, 1.25), (5.1, 1.25)]
    for (xa, ya), (xb, yb) in zip(rim, rim[1:] + rim[:1]):
        block(bm, ((xa + xb) / 2, (ya + yb) / 2, -.1), (abs(xb - xa) + .22, abs(yb - ya) + .22, .7), CORAL, m, .05)
    leaf = m @ Matrix.Translation((5.0, 0, .15)) @ Matrix.Rotation(math.radians(-112), 4, "Y")
    block(bm, (.95, 0, 0), (1.8, 2.4, .16), FROST, leaf, .05)
    cavity(bm, -6.9, -2.0, 6.0, -3, 15, door=(2, 5.1, 6.9, 1.25))
    finish(bm, "Lamplighter_Hull", root)
    nozzle_empty("Entry_01", root, hole + m.col[2].to_3d() * .4, m.col[2].to_3d())
    empty("Interact_Log", root, (-6.9, 12.4, -2.0), size=.3)
    for i, (x, z, f, y0, y1) in enumerate(((0, 0, 7.4, -33, 24), (6.9, -2, 6.4, -14, 25.6))):
        collider(f"Collision_Hull_{i + 1}", root, [p + Vector((x, 0, z)) for y in (y0, y1) for p in hexring(f, y)])
    for i, (y0, y1) in enumerate(((-6.6, -3.1), (15.1, 29))):          # left open around the room you can enter
        collider(f"Collision_StbdModule_{i + 1}", root, [p + Vector((-6.9, 0, -2)) for y in (y0, y1) for p in hexring(6.3, y)])
    for j in (0, 1, 3, 4, 5):
        w = hexface(6.0, j, -6.9, -2.0)
        collider(f"Collision_RoomWall_{j}", root, [w @ Vector((y, t, h)) for y in (-3, 15) for t in (-1.7, 1.7) for h in (-.4, .3)])
    w = hexface(6.0, 2, -6.9, -2.0)                   # and the hatch wall, solid except for the way in
    for i, (ya, yb, ta, tb) in enumerate(((-3, 5.1, -1.7, 1.7), (6.9, 15, -1.7, 1.7), (5.1, 6.9, -1.7, -1.3), (5.1, 6.9, 1.3, 1.7))):
        collider(f"Collision_HatchWall_{i + 1}", root, [w @ Vector((y, t, h)) for y in (ya, yb) for t in (ta, tb) for h in (-.4, .3)])
    unwrap(root)
    print("BUILD OK derelict triangles", triangles(root))
    export("space/derelict.glb", root)
    for ob in [o for o in scene.objects if o.type == "LIGHT" and o.data.type == "POINT"]:
        bpy.data.objects.remove(ob)
    stage.point((-6.9, 6, -2.0), 260, (1, .75, .5), .4)
    stage.point((-1.4, -17.5, .9), 500, (.80, .88, 1), .4)      # starlight reaching the frames inside the wound
    show("33_derelict", (-1.0, -.75, .50), visible_meshes(root), .04, ((-.6, -1.0, .7), (.9, .6, .3)))
    for ob in [*root.children_recursive, root]:
        bpy.data.objects.remove(ob)

# ---------------------------------------------------------------- beacon: the Long Lamp
if wanted("34_beacon"):
    root = empty("LongLamp_Beacon", None)
    bm = bmesh.new()
    up = Matrix.Identity(4)
    hexa = lambda f, z, roll=0: [Matrix.Rotation(roll, 3, "Z") @ Vector((f / S3 * math.cos(math.radians(60 * k)), f / S3 * math.sin(math.radians(60 * k)), z)) for k in range(6)]
    stack = [(1.2, -7.4), (2.6, -6.6), (2.6, -3.2), (3.4, -2.7), (3.4, 1.9), (2.4, 2.5), (2.4, 3.2)]
    sweep(bm, [hexa(f, z) for f, z in stack], [SLATE, GREY, SLATE, FROST, SLATE, GREY], (SLATE, SLATE))
    bmesh.ops.reverse_faces(bm, faces=bm.faces) if sum(f.calc_center_median().xy.dot(f.normal.xy) for f in bm.faces if not f.normal_update()) < 0 else None
    for k in range(6):
        a = math.radians(60 * k + 30)
        n = Vector((math.cos(a), math.sin(a), 0))
        m = lambda f, z: Matrix.Translation(n * f / 2 + Vector((0, 0, z))) @ Matrix((Vector((0, 0, 1)).cross(n), Vector((0, 0, 1)), n)).transposed().to_4x4()
        q = m(3.4, -.4)
        panel(bm, q, -.82, .82, -2.1, -.75, FROST, .12)
        panel(bm, q, -.82, .82, -.65, -.15, CORAL, .12)
        panel(bm, q, -.82, .82, -.05, 2.1, FROST if k % 2 else GREY, .12)
        studs = [(x, y) for x in (-.7, .7) for y in (-1.98, -.87, .08, 1.98)]
        for x, y in studs:
            lathe(bm, q @ Matrix.Translation((x, y, .12)), [(0, .05), (.03, .04)], SLATE, (None, SLATE), 6)
        low = m(2.6, -4.9)                            # warm fins shed the reactor's heat
        flat(bm, low, rect(0, 0, 1.4, 3.0), .02, HEARTH)
        for i in range(8):
            tile(bm, low, rect(0, -1.3 + i * .37, 1.36, .20), .02, .34, .08, FROST if i % 4 else CORAL)
        if k % 2 == 0:                                # keepers that carry the three antennas
            tip = n * 4.6 + Vector((0, 0, 4.6))
            tube(bm, n * 1.6 + Vector((0, 0, 1.4)), tip, .10, SLATE, 8)
            tube(bm, n * 1.6 + Vector((0, 0, -1.2)), n * 3.1 + Vector((0, 0, 3.0)), .07, GREY, 6)
            lathe(bm, pointing(tip, n + Vector((0, 0, .3))), [(0, .12), (.15, .5), (.30, .72), (.32, .72), (.12, .1)], [FROST, FROST, GREY, SLATE], (SLATE, SLATE), 18)
        else:
            thrusters(bm, m(3.4, 1.35) @ Matrix.Translation((0, 0, .12)), [(1, 0, .3), (-1, 0, .3), (0, 0, 1)], .5)
    lathe(bm, Matrix.Translation((0, 0, 3.2)), [(0, 1.35), (.25, 1.35), (.3, 1.0), (.5, 1.0)], [SLATE, CORAL, SLATE], (None, SLATE), 24)
    lathe(bm, Matrix.Translation((0, 0, 6.5)), [(0, 1.0), (.2, 1.0), (.25, 1.45), (.55, 1.35), (1.0, .4), (1.9, .10)], [SLATE, SLATE, FROST, FROST, CORAL], (SLATE, SIGNAL), 24)
    for k in range(6):
        a = math.radians(60 * k)
        tube(bm, (1.12 * math.cos(a), 1.12 * math.sin(a), 3.6), (1.12 * math.cos(a), 1.12 * math.sin(a), 6.8), .075, SLATE, 8)
    front = Matrix.Translation((0, -1.70, -.4)) @ endframe(0)          # hand controls anyone can work in gloves
    lathe(bm, front @ Matrix.Translation((0, 1.0, .10)), [(0, .42), (.10, .40), (.12, .30)], [CORAL, SLATE], (None, CABIN), 24)
    for s in (-1, 1):
        handrail(bm, front @ Matrix.Rotation(math.pi / 2, 4, "Z"), -1.7, 1.9, s * .74, .34)
    finish(bm, "LongLamp_Body", root)
    bm = bmesh.new()                                  # the lamp swells and sinks like breathing
    lathe(bm, Matrix.Identity(4), [(-1.35, .35), (-1.2, .62), (0, .74), (1.2, .62), (1.35, .35)], SIGNAL, (SIGNAL, SIGNAL), 24)
    core = finish(bm, "LongLamp_Light", root, (0, 0, 5.2))
    bm = bmesh.new()
    lathe(bm, Matrix.Identity(4), [(-.10, 1.30), (-.10, 1.52), (.10, 1.52), (.10, 1.30), (-.10, 1.30)], CABIN, n=36)
    halo = finish(bm, "LongLamp_Halo", root, (0, 0, 4.1))
    beat = [(1, .62), (10, 1.0), (18, .72), (26, 1.0), (44, .62), (90, .62)]
    animate(core, "Beacon_Pulse", "scale", [(f, (v, v, .7 + .3 * v)) for f, v in beat])
    animate(halo, "Beacon_Pulse", "location", [(1, (0, 0, 4.1)), (10, (0, 0, 4.3)), (30, (0, 0, 6.2)), (60, (0, 0, 4.1)), (90, (0, 0, 4.1))])
    nozzle_empty("Interact_01", root, (0, -2.3, .6), (0, -1, 0))
    collider("Collision_Beacon", root, [p for f, z in ((1.4, -7.4), (2.9, -6.6), (3.8, -2.7), (3.8, 1.9), (3.2, 7.2)) for p in hexa(f, z)])
    unwrap(root)
    size = corners(visible_meshes(root))
    print("BUILD OK beacon triangles", triangles(root), "height", round(max(p.z for p in size) - min(p.z for p in size), 1))
    export("space/beacon.glb", root)
    show("34_beacon", (.6, -1.0, .22), visible_meshes(root), .06, clips=("Beacon_Pulse",), frame=10)
    for ob in [*root.children_recursive, root]:
        bpy.data.objects.remove(ob)

# ---------------------------------------------------------------- satellites
if wanted("35_satellites"):
    a_root = empty("Listener_Satellite", None)
    bm = bmesh.new()                                  # Listener: three ears round a warm core, one always toward the dark
    sweep(bm, [hexring(1.6, -1.6), hexring(2.2, -1.2), hexring(2.2, 1.4), hexring(1.4, 1.9)], [SLATE, FROST, SLATE], (SLATE, SLATE))
    for j in range(6):
        q = hexface(2.2, j)
        panel(bm, q, -1.05, -.35, -.55, .55, FROST, .08)
        panel(bm, q, -.28, -.05, -.55, .55, CORAL, .08)
        flat(bm, q, rect(.65, 0, 1.3, 1.1), .02, HEARTH)
        for i in range(5):
            tile(bm, q, rect(.13 + i * .26, 0, .14, 1.06), .02, .26, .05, FROST)
    face = endframe(-1.6)
    lathe(bm, face, [(0, .5), (1.0, .4), (1.05, .9), (1.6, 2.4), (2.5, 4.3), (2.62, 4.35), (2.55, 4.15), (1.75, 2.3), (1.3, .6)], [SLATE, SLATE, GREY, FROST, CORAL, CORAL, GREY, SLATE], (None, DARK), 36)
    for k in range(12):
        t = math.radians(30 * k)
        tube(bm, face @ Vector((.8 * math.cos(t), .8 * math.sin(t), 1.02)), face @ Vector((4.2 * math.cos(t), 4.2 * math.sin(t), 2.42)), .05, SLATE, 5)
    for k in range(3):
        t = math.radians(120 * k + 90)
        tube(bm, face @ Vector((2.4 * math.cos(t), 2.4 * math.sin(t), 1.8)), face @ Vector((0, 0, 4.6)), .06, SLATE, 6)
        d = Vector((math.cos(t), .55, math.sin(t))).normalized()
        base, tip = Vector((math.cos(t), 1.3, math.sin(t))), Vector((math.cos(t), 1.3, math.sin(t))) + d * 3.6
        tube(bm, base, tip, .09, SLATE, 8)
        lathe(bm, pointing(tip, d), [(0, .2), (.2, .75), (.55, 1.25), (.62, 1.25), (.3, .2)], [GREY, FROST, CORAL, GREY], (SLATE, DARK), 24)
    lathe(bm, face @ Matrix.Translation((0, 0, 4.5)), [(0, .18), (.25, .34), (.6, .26)], [SLATE, CORAL], (SLATE, SIGNAL), 16)
    tube(bm, (0, 1.8, 0), (0, 6.0, 0), .10, SLATE, 8)
    for y in (3.4, 4.4, 5.4):
        tube(bm, (-1.0, y, 0), (1.0, y, 0), .05, GREY, 5)
        tube(bm, (0, y, -1.0), (0, y, 1.0), .05, GREY, 5)
    thrusters(bm, hexface(2.2, 1) @ Matrix.Translation((-.7, 0, .08)), [(0, 1, .3), (0, -1, .3), (0, 0, 1)], .4)
    thrusters(bm, hexface(2.2, 4) @ Matrix.Translation((-.7, 0, .08)), [(0, 1, .3), (0, -1, .3), (0, 0, 1)], .4)
    finish(bm, "Listener_Body", a_root)
    collider("Collision_Listener", a_root, [p for f, y in ((8.8, -4.3), (2.6, -2.6), (2.6, 1.9)) for p in hexring(f, y)])
    empty("Interact_01", a_root, (0, .3, -1.7), size=.3)
    unwrap(a_root)
    export("space/satellite_a.glb", a_root)

    b_root = empty("Cache_Satellite", None)
    bm = bmesh.new()                                  # Cache: six stores round a spine, a warm lamp at each end
    tube(bm, (0, -5.6, 0), (0, 5.6, 0), .85, SLATE, 12)
    for k in range(6):
        c = Matrix.Rotation(math.radians(60 * k), 4, "Y") @ Vector((2.6, 0, 0))
        y0, y1 = (-4.0, 2.6) if k % 2 else (-2.6, 4.0)
        sweep(bm, [hexring(1.9, y0, c.x, c.z), hexring(2.3, y0 + .3, c.x, c.z), hexring(2.3, y1 - .3, c.x, c.z), hexring(1.9, y1, c.x, c.z)], [SLATE, GREY, SLATE], (SLATE, SLATE))
        for j in range(6):
            q = hexface(2.3, j, c.x, c.z)
            for i in range(3):
                a = y0 + .45 + i * (y1 - y0 - .9) / 3
                panel(bm, q, a + .04, a + (y1 - y0 - .9) / 3 - .04, -.56, .56, CORAL if i == 1 and k % 2 else FROST if (i + j + k) % 3 else GREY, .09)
        for y, s in ((y0, False), (y1, True)):
            e = Matrix.Translation((c.x, 0, c.z)) @ endframe(y, s)
            tile(bm, e, rect(0, 0, .9, .9), 0, .10, .06, CORAL)
            tube(bm, e @ Vector((-.3, 0, .22)), e @ Vector((.3, 0, .22)), .04, SLATE, 6)
        for y in (-1.6, 1.6):
            tube(bm, (0, y, 0), (c.x, y, c.z), .14, SLATE, 6)
    for s in (-1, 1):
        e = endframe(s * 5.6, s > 0)
        lathe(bm, e, [(0, 1.0), (.3, 1.0), (.35, .75), (.8, .65)], [CORAL, SLATE, SLATE], (None, CABIN), 20)
        for k in range(3):                            # tether posts with big rings to catch hold of
            t = math.radians(120 * k)
            p = e @ Vector((1.0 * math.cos(t), 1.0 * math.sin(t), .1))
            o = e @ Vector((3.4 * math.cos(t), 3.4 * math.sin(t), 1.6))
            tube(bm, p, o, .08, SLATE, 6)
            ring = [o + (e.to_3x3() @ Vector((.45 * math.cos(math.pi * i / 6), .45 * math.sin(math.pi * i / 6), 0))) for i in range(13)]
            for a, b in zip(ring, ring[1:]):
                tube(bm, a, b, .06, CORAL, 5)
    finish(bm, "Cache_Body", b_root)
    q = hexface(2.3, 0, 2.6, 0) @ Matrix.Translation((.6, 0, .09))
    bm = bmesh.new()
    tile(bm, Matrix.Translation((.8, 0, 0)), rect(0, 0, 1.6, 1.0), 0, .10, .05, CABIN)
    tile(bm, Matrix.Translation((.8, 0, 0)), rect(0, 0, .5, .22), .10, .15, .02, SLATE)
    door = finish(bm, "Cache_Hatch", b_root)
    door.matrix_basis = q @ Matrix.Translation((-.8, 0, 0))
    home = door.rotation_euler.copy()
    swung = (door.matrix_basis.to_3x3() @ Matrix.Rotation(math.radians(-105), 3, "Y")).to_euler("XYZ", home)
    animate(door, "Cache_Open", "rotation_euler", [(1, home), (30, swung)])
    nozzle_empty("Interact_01", b_root, q.translation + q.col[2].to_3d() * .8, q.col[2].to_3d())
    collider("Collision_Cache", b_root, [p for y in (-5.8, 5.8) for p in hexring(8.4, y)])
    unwrap(b_root)
    export("space/satellite_b.glb", b_root)
    print("BUILD OK satellites triangles", triangles(a_root), triangles(b_root))
    a_root.location, a_root.rotation_euler = (-7.5, 0, 0), (0, 0, math.radians(-24))
    b_root.location, b_root.rotation_euler = (7.0, 0, 0), (math.radians(12), 0, math.radians(38))
    show("35_satellites", (.18, -1.0, .26), visible_meshes(a_root) + visible_meshes(b_root), .05)
print("BUILD OK done")
