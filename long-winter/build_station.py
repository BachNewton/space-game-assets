"""Builds the rescue outpost Near Shelter: near_shelter.blend, near_shelter.glb and renders 15 to 18.

A thick six-sided shield wall faces the hazard (-Y). Everything alive stands behind it: a hub of six hexagonal modules
(hospital, shelter wards, quarters for two ships' crews), a craft hangar, and two berths where ships come in bow first
and lie in the wall's lee. Each berth meets the ship's bow collar (Port_01) and dorsal collar (Port_02).

You can walk in: each gangway leads through its hatch to a reception room inside the wall, and the middle triage door
in the hangar opens on a ward. Clips: Beacon_Sweep (loop), Berth_nn_Clamps, Berth_nn_Gangway, Berth_nn_ServiceArm,
Berth_nn_Hatch_Open, BayDoor_Open, Triage_Door_Open.
Run build_ship.py first. Queue:  python ../tools/run_blender.py build_station.py [render numbers] [final]
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from kit import *
import rooms

fresh(12)
scene = bpy.context.scene
root = empty("NearShelter", None)
WALL_F, THICK, HUB = 232.0, 16.0, 19.5                # shield wall flat to flat, its depth, ring radius of the modules
BERTH_X, TIP = 66.0, 31.0                             # berths either side of the hub; y of the bow collar's mating face
BOW_PORT, TOP_PORT = Vector((0, -56.60, -2.95)), Vector((0, -22.5, 15.07))     # from build_ship.py
SHIP = {n: Vector((s * BERTH_X, TIP - BOW_PORT.y, 0)) for n, s in ((1, 1), (2, -1))}
AFTFACE = lambda y, x=0, z=0: Matrix.Translation((x, 0, z)) @ endframe(y, True)


def tree(objects, shift=Vector()):
    deps, vs, fs = bpy.context.evaluated_depsgraph_get(), [], []
    for ob in objects:
        ev = ob.evaluated_get(deps)
        me = ev.to_mesh()
        k = len(vs)
        vs += [ev.matrix_world @ q.co + shift for q in me.vertices]
        fs += [[i + k for i in p.vertices] for p in me.polygons]
        ev.to_mesh_clear()
    return BVHTree.FromPolygons(vs, fs)


# the claws are fitted to the real ship: how far its hull lies from the collar's axis where each pad will close
CLAWS, GRIP = (270, 40, 140), 4.5
probe = bring_in("long_winter.glb")
hull = tree([o for o in visible_meshes(probe) if not o.name.startswith("BayField")])
REACH = []
for deg in CLAWS:
    d = Vector((math.cos(math.radians(deg)), 0, math.sin(math.radians(deg))))
    hits = [hull.ray_cast(BOW_PORT + Vector((0, GRIP + off, 0)) + d * 30, -d)[3] for off in (-1.0, 0, 1.0)]
    REACH.append(30 - min(h for h in hits if h))
for o in [probe, *probe.children_recursive]:
    bpy.data.objects.remove(o)
print("CHECK hull distance under each claw", [round(v, 2) for v in REACH])

# ---------------------------------------------------------------- the shield wall
bm = bmesh.new()
sweep(bm, [hexring(WALL_F * .93, 0), hexring(WALL_F, 5), hexring(WALL_F, THICK - 2), hexring(WALL_F * .975, THICK)], [SLATE, FROST, GREY], (SLATE, SLATE))
front = endframe(0)
r = 8.6                                               # honeycomb of armor, thickest at the middle where the hazard strikes
inside = lambda x, y, m: all(abs(x * math.cos(a) + y * math.sin(a)) < WALL_F * .465 - m for a in (math.radians(30), math.radians(90), math.radians(150)))
for i in range(-10, 11):
    for j in range(-10, 11):
        x, y = 1.5 * r * i, S3 * r * (j + (i % 2) / 2)
        if not inside(x, y, 7.0):
            continue
        d = math.hypot(x, y)
        ring_no = max(abs(i), abs(j + (i % 2) / 2) + abs(i) / 2)
        mat = CORAL if 4.6 < ring_no < 5.4 else GREY if (i * 7 + j * 3) % 5 == 0 else FROST
        tile(bm, front, [(x + (r - .35) * p[0], y + (r - .35) * p[1]) for p in hexagon(1)], 0, 3.6 - 2.4 * d / 116, 1.1, mat)
        if ring_no < 1 or (6.6 < ring_no < 7.4 and (i + j) % 3 == 0):
            shield_node(bm, front @ Matrix.Translation((x, y, 3.6 - 2.4 * d / 116)), 3.0 if ring_no < 1 else 1.9)
for j in range(6):                                    # rim: armor, a watch gallery and heat fins, sheltered by the lip
    m = hexface(WALL_F, j)
    half = WALL_F / S3 / 2
    for k in range(8):
        t = (k - 3.5) * half * 2 / 8.6
        panel(bm, m @ Matrix.Rotation(math.pi / 2, 4, "Z"), t - 6.9, t + 6.9, -13.4, -10.6, FROST, .5)
        if k in (1, 6):
            for i in range(8):
                block(bm, (8.0, t - 5.6 + i * 1.6, .55), (4.2, .5, 1.1), FROST, m, .15)
        else:
            for c in (6.6, 9.6):
                window_run(bm, m @ Matrix.Rotation(math.pi / 2, 4, "Z") @ Matrix.Translation((0, -c, .02)), t - 6.2, t + 6.2, 0, .55)
back = endframe(THICK, True)
for j in range(6):                                    # back: deep radial frames with lit corridors running along them
    a = math.radians(60 * j)
    m = back @ Matrix.Rotation(a, 4, "Z")
    block(bm, (74, 0, 3.0), (92, 7.0, 6.0), GREY, m, .8)
    block(bm, (74, 0, 6.3), (90, 2.2, .8), CORAL, m, .2)
    for s in (-1, 1):
        side = m @ Matrix.Translation((74, s * 3.5, 3.0)) @ Matrix.Rotation(-s * math.pi / 2, 4, "X")
        for x in range(-42, 43, 12):
            window_run(bm, side, x - 5, x + 5, 0, .8)
    for q in (52, 92):                                # cross beams make a hexagonal web
        p0, p1 = back @ Vector((q * math.cos(a), q * math.sin(a), 2)), back @ Vector((q * math.cos(a + math.pi / 3), q * math.sin(a + math.pi / 3), 2))
        truss(bm, p0, p1, 3.2, .32, SLATE, 6.0)
    b = a + math.pi / 6                               # armor plates between the frames, in courses like laid stone
    sector = back @ Matrix.Rotation(b, 4, "Z")
    for c, q in enumerate(range(26, 106, 10)):
        n = 1 + c // 2
        w0, w1 = q / S3 - 5.2, (q + 9.4) / S3 - 5.2
        for k in range(n):
            f0, f1 = 2 * k / n - 1, 2 * (k + 1) / n - 1
            tile(bm, sector, [(q, w0 * f0 + .2), (q + 9.4, w1 * f0 + .2), (q + 9.4, w1 * f1 - .2), (q, w0 * f1 - .2)], 0, .8, .4,
                 (GREY, FROST, FROST, GREY, FROST)[(c * 2 + k + j) % 5])
GATE = {n: Matrix.Translation((s * BERTH_X, 0, BOW_PORT.z)) for n, s in ((1, 1), (2, -1))}


def bore(bm, m, r, y0, y1, n=8):
    """Cuts an n-sided shaft along Y through everything between two stations."""
    c = m.translation
    normals = [Vector((math.cos(2 * math.pi * (k + .5) / n), 0, math.sin(2 * math.pi * (k + .5) / n))) for k in range(n)]
    near = lambda f: all(min(v.co[a] for v in f.verts) < c[a] + r * 1.1 and max(v.co[a] for v in f.verts) > c[a] - r * 1.1 for a in (0, 2)) and \
        min(v.co.y for v in f.verts) < y1 and max(v.co.y for v in f.verts) > y0
    for d in normals:
        geom = [f for f in bm.faces if near(f)]
        geom += list({e for f in geom for e in f.edges}) + list({v for f in geom for v in f.verts})
        bmesh.ops.bisect_plane(bm, geom=geom, plane_co=c + d * r, plane_no=d)
    inside = [f for f in bm.faces if y0 < f.calc_center_median().y < y1 and all((v.co - c).dot(d) < r + .002 for v in f.verts for d in normals)]
    bmesh.ops.delete(bm, geom=inside, context="FACES")
    return len(inside)


print("CHECK berth shafts cut through the wall:", [bore(bm, m, 2.36, THICK - .6, THICK + 7.4) for m in GATE.values()])
finish(bm, "ShieldWall", root)

# ---------------------------------------------------------------- hub: six modules, three meshes used twice each
def module_mesh(length, kind):
    """Hexagonal pressure module 17 m across flats, y 0 to length. Three decks of windows on the outer faces."""
    f, bm = 17.0, bmesh.new()
    sweep(bm, [hexring(f * .9, -.6), hexring(f, 0), hexring(f, length), hexring(f * .94, length + 1.0), hexring(f * .72, length + 2.6)],
          [SLATE, SLATE, SLATE, GREY], (SLATE, SLATE))
    half = f / S3 / 2 - .35
    for j in range(6):
        m = hexface(f, j)
        n = round(length / 6)
        for i in range(n):
            x0, x1 = length * i / n + .12, length * (i + 1) / n - .12
            if i == 1:
                panel(bm, m, x0, x1 - 3.2, -half, half, FROST, .3)
                panel(bm, m, x1 - 3.0, x1, -half, half, CORAL if kind != "ward" else HEARTH, .3)
            elif i == n - 2:
                panel(bm, m, x0, x1, -half, half, GREY, .1)
                for k in range(6):
                    tile(bm, m, rect(x0 + .5 + k * (x1 - x0 - 1) / 5, 0, .5, half * 1.85), .08, .5, .16, FROST)
            elif (i + j) % 4 == 3:
                panel(bm, m, x0, x1, -half, -.1, FROST, .3)
                panel(bm, m, x0, x1, .1, half, GREY if j % 2 else FROST, .3)
            else:
                rows = (-3.0, 0, 3.0)
                edges = [-half] + [v for t in rows for v in (t - .5, t + .5)] + [half]
                for a, b in zip(edges[::2], edges[1::2]):
                    panel(bm, m, x0, x1, a, b, FROST, .3)
                for t in rows:
                    window_run(bm, m, x0, x1, t, .8 if kind != "quarters" else .65)
        block(bm, (length / 2, 0, .5), (length * .96, .5, .5), SLATE, m, .1) if kind == "ward" and j % 2 else None
    for k in range(3):                                # end cap: a broad window behind thick bars, or a collar
        a = math.radians(120 * k + 30)
        block(bm, (4.4 * math.cos(a), 4.4 * math.sin(a), .1), (1.6, 1.6, .7), CORAL, AFTFACE(length + 2.6), .2)
    docking_port(bm, AFTFACE(length + 2.6), 2.4)
    ob = finish(bm, f"Module_{kind}", root)
    return ob


PLAN = [(30, "ward", 20), (90, "hospital", 18), (150, "ward", 20), (210, "quarters", 17), (270, "quarters", 17), (330, "hospital", 18)]
LENGTH = {"hospital": 78, "ward": 54, "quarters": 66}
first = {}
for i, (ang, kind, y) in enumerate(PLAN):
    a = math.radians(ang)
    at = Vector((HUB * math.cos(a), y, HUB * math.sin(a)))
    if kind not in first:
        ob = first[kind] = module_mesh(LENGTH[kind], kind)
    else:
        ob = link(bpy.data.objects.new("tmp", first[kind].data), root)
    ob.name = f"{kind.title()}_{1 if ob is first[kind] else 2}"
    ob.location = at
    ob.rotation_euler.y = -a
    collider(f"Collision_{ob.name}", root, [q + at for yy in (0, LENGTH[kind] + 3) for q in hexring(17.6, yy)])
bm = bmesh.new()                                      # core: reactor, lifts and the glow between the modules
sweep(bm, [hexring(19, THICK - 1), hexring(19, 88), hexring(15, 91)], [HEARTH, SLATE], (None, SLATE))
for y in range(24, 88, 9):
    sweep(bm, [hexring(19, y - 1.0), hexring(21.6, y - .8), hexring(21.6, y + .8), hexring(19, y + 1.0)], [SLATE, CORAL if (y // 9) % 3 == 0 else GREY, SLATE])
for k in range(6):                                    # gangways between neighbours
    a = math.radians(60 * k + 60)
    n, t = Vector((math.cos(a), 0, math.sin(a))), Vector((-math.sin(a), 0, math.cos(a)))
    for y in (30, 46, 62):
        lathe(bm, pointing(n * (HUB * S3 / 2) + Vector((0, y, 0)) - t * 1.4, t), [(0, 2.4), (.4, 2.4), (.42, 1.9), (2.4, 1.9), (2.42, 2.4), (2.8, 2.4)],
              [CORAL, SLATE, FROST, SLATE, CORAL], n=14)
tip = AFTFACE(91)
lathe(bm, tip, [(0, 4.4), (.6, 4.2), (.7, 2.2), (24, 1.2), (24.2, .5)], [SLATE, GREY, GREY, SLATE], (None, CORAL), 18)      # signal mast
for h, w in ((9, 5.5), (15, 4), (21, 2.6)):
    for k in range(3):
        d = Vector((math.cos(k * math.pi / 3), math.sin(k * math.pi / 3), 0)) * w
        tube(bm, tip @ (Vector((0, 0, h)) - d), tip @ (Vector((0, 0, h)) + d), .16, SLATE)
for s in (-1, 1):
    dish = pointing(Vector((s * 6.5, 91, 8.5)), (s * .5, .8, .5))
    tube(bm, (s * 5, 90, 6), dish.translation, .4, SLATE, 8)
    lathe(bm, dish, [(0, .7), (.8, 3.0), (1.6, 4.4), (1.7, 4.4), (.4, .9)], [SLATE, FROST, GREY, GREY], (SLATE, GREY), 28)
finish(bm, "HubCore", root)

# ---------------------------------------------------------------- craft hangar under the hub, mouth to the lee
HY, HZ, DEEP, DECK = 84.0, -47.0, 24.0, -4.2          # mouth station, centre height, depth, deck below centre
BAY = (8.6, 11.4, 4.85)
def six(v, c, h, y, inset=.04):
    pts, vs = [], [(v, 0), (c, h), (-c, h), (-v, 0), (-c, -h), (c, -h)]
    for i, p in enumerate(vs):
        for q in (vs[i - 1], vs[(i + 1) % 6]):
            pts.append(Vector((p[0] + (q[0] - p[0]) * inset, y, p[1] + (q[1] - p[1]) * inset + HZ)))
    return pts


bm = bmesh.new()
c, v, h = BAY
sweep(bm, [six(v * .8, c * .8, h * .85, 22), six(v + 1, c + .8, h + .9, 26), six(v + 1, c + .8, h + .9, HY - .6), six(v + .7, c + .55, h + .6, HY), six(v, c, h, HY),
           six(v, c, h, HY - DEEP)], [GREY, SLATE, SLATE, CORAL, GREY], (SLATE, None))
WARD_W, WARD_H = 2.6, 2.7                             # the middle door is a real opening with a ward behind it
aft_wall = AFTFACE(HY - DEEP, 0, HZ)
edge = [(p.x, p.z - HZ) for p in six(v, c, h, 0)]
def clipped(poly, keep):
    out = []
    for (xa, ya), (xb, yb) in zip(poly, poly[1:] + poly[:1]):
        da, db = keep(xa, ya), keep(xb, yb)
        if da >= 0:
            out.append((xa, ya))
        if da * db < 0:
            t = da / (da - db)
            out.append((xa + (xb - xa) * t, ya + (yb - ya) * t))
    return out
w2, sill, head = WARD_W / 2, DECK, DECK + WARD_H
for rules in ((lambda x, y: x - w2,), (lambda x, y: -w2 - x,), (lambda x, y: w2 - x, lambda x, y: x + w2, lambda x, y: y - head), (lambda x, y: w2 - x, lambda x, y: x + w2, lambda x, y: sill - y)):
    piece = edge
    for r in rules:
        piece = clipped(piece, r)
    q = [((aft_wall.inverted() @ Vector((x, HY - DEEP, y + HZ))).x, (aft_wall.inverted() @ Vector((x, HY - DEEP, y + HZ))).y) for x, y in piece]
    if sum(q[i - 1][0] * q[i][1] - q[i][0] * q[i - 1][1] for i in range(len(q))) < 0:
        q.reverse()
    flat(bm, aft_wall, q, 0, FROST)
for i in range(9):
    y0, y1 = 27 + i * 6.3, 27 + i * 6.3 + 6.1
    r0, r1 = six(v + 1, c + .8, h + .9, y0), six(v + 1, c + .8, h + .9, y1)
    for j in range(6):
        a, b = (2 * j + 1) % 12, (2 * j + 2) % 12
        cell = lambda u0, u1: [r0[a].lerp(r0[b], u0), r1[a].lerp(r1[b], u0), r1[a].lerp(r1[b], u1), r0[a].lerp(r0[b], u1)]
        if i == 7:
            pane(bm, cell(.03, .97), 0, .35, CORAL)
        else:
            for k in range(3 if j in (1, 4) else 1):
                n = 3 if j in (1, 4) else 1
                pane(bm, cell(.03 + .94 * k / n + .004, .03 + .94 * (k + 1) / n - .004), 0, .3, FROST if (i + j + k) % 4 else GREY)
deck = Matrix.Translation((0, HY - DEEP, HZ + DECK)) @ Matrix.Rotation(math.pi / 2, 4, "Z")       # X toward the mouth
tile(bm, deck, rect(DEEP / 2, 0, DEEP - .4, 17.6), -.6, 0, 0, SLATE)
LANES = (4.6, -4.6)
for x in LANES:
    for s in (-2.0, 2.0):
        tile(bm, deck, rect(DEEP / 2 + 2, -x + s, DEEP - 5, .16), -.01, .01, 0, CORAL)
        for k in range(8):
            tile(bm, deck, rect(5 + k * 2.4, -x + s * 1.2, .6, .2), -.01, .025, .01, CABIN)
    tile(bm, deck, [(12 + 1.8 * p[0], -x + 1.8 * p[1]) for p in hexagon(1)], -.01, .008, 0, CORAL)
    tile(bm, deck, [(12 + 1.5 * p[0], -x + 1.5 * p[1]) for p in hexagon(1)], 0, .012, 0, SLATE)
tile(bm, deck, rect(DEEP - .8, 0, .35, 17.4), -.01, .02, 0, SIGNAL)
sweep(bm, [six(v - o, c - o * .8, h - o * .8, HY - y) for y, o in ((.95, -.02), (.90, .12), (.76, .12), (.74, .06), (.66, .06), (.64, .12), (.5, .12), (.46, -.02))],
      [SLATE, SLATE, SIGNAL, SIGNAL, SIGNAL, SLATE, SLATE])
ribs = six(v, c, h, 0, 0)[::2]
for k in range(7):
    y = HY - 2.6 - k * 3.4
    for j in range(3):
        a, b = ribs[j], ribs[j + 1]
        q = lambda y0, y1, f0, f1: [Vector((p.x, yy, p.z)) for p, yy in ((a.lerp(b, f0), y0), (a.lerp(b, f1), y0), (a.lerp(b, f1), y1), (a.lerp(b, f0), y1))]
        pane(bm, q(y - .2, y + .2, .02, .98), 0, .2, GREY, SLATE)
        for f in ((.35, .65),) if j != 1 else ((.12, .30), (.41, .59), (.70, .88)):
            pane(bm, q(y - 2.6, y - .7, *f), 0, .07, CABIN, SLATE)
wall = AFTFACE(HY - DEEP, 0, HZ)
rooms.jamb(bm, wall @ Matrix.Translation((0, DECK, 0)), 0, WARD_W, WARD_H)
WARD = Matrix.Translation((0, HY - DEEP - .30, HZ + DECK)) @ Matrix.Rotation(math.pi, 4, "Z")
rng = random.Random(4)
rooms.shell(bm, WARD, 6.4, 6.0, 3.0, door=(WARD_W, WARD_H))
rooms.reveal(bm, WARD, 0, WARD_W, WARD_H, .30)
on = lambda x, y, turn=0, r=WARD: r @ Matrix.Translation((x, y, 0)) @ Matrix.Rotation(math.radians(turn), 4, "Z")
for x, y in ((-2.35, 1.7), (-2.35, 4.2), (2.35, 4.2)):               # three cots for the first off a craft
    m = on(x, y)
    block(bm, (0, 0, .30), (.95, 2.10, .16), SLATE, m, .03)
    block(bm, (0, 0, .46), (.92, 2.06, .16), FROST, m, .05)
    block(bm, (0, -.25, .555), (.94, 1.30, .05), CORAL if x < 0 else GREY, m, .02)
    block(bm, (0, .80, .58), (.60, .34, .10), FROST, m, .04)
    for s in (-.36, .36):
        for e in (-.85, .85):
            tube(bm, m @ Vector((s, e, 0)), m @ Vector((s, e, .24)), .035, SLATE, 8)
rooms.console(bm, on(2.75, 1.7, -90), 1.7, 2, True)
rooms.shelves(bm, on(-.9, 5.72), 1.7, 2.1, rng)
rooms.shelves(bm, on(.95, 5.72), 1.7, 2.1, rng)
rooms.hearth(bm, on(0, 3.2), 1.0)
for a in (40, 160, 280):
    rooms.stool(bm, on(1.0 * math.cos(math.radians(a)), 3.2 + 1.0 * math.sin(math.radians(a))), CORAL)
for x in (-7.2, 7.2):                                 # doors to surgery and stores, kept shut
    tile(bm, wall, rect(x, DECK + 1.5, 3.2, 3.0), 0, .16, .08, CORAL)
    for s in (-.7, .7):
        tile(bm, wall, rect(x + s, DECK + 1.42, 1.32, 2.6), .14, .22, .05, GREY)
block(bm, (0, HY - DEEP + 1.0, HZ + 1.0), (9.0, 2.0, .2), SLATE)       # control room over the middle door
block(bm, (0, HY - DEEP + 1.0, HZ + 3.6), (9.0, 2.0, .26), FROST)
tile(bm, wall, rect(0, 2.3, 8.8, 2.4), 0, .04, 0, HEARTH)
for x in (-4.4, -2.2, 0, 2.2, 4.4):
    block(bm, (x, HY - DEEP + 1.9, HZ + 2.3), (.18, .18, 2.5), SLATE)
tile(bm, AFTFACE(HY - DEEP + 1.85, 0, HZ), rect(0, 2.5, 8.8, 1.9), 0, .02, 0, GLASS)
block(bm, (0, HY - DEEP + 1.9, HZ + 1.35), (8.9, .14, .55), CORAL)
for x in (-3.3, -1.1, 1.1, 3.3):
    block(bm, (x, HY - DEEP + 1.4, HZ + 1.7), (1.5, .5, .1), GREY, bevel=.03)
    block(bm, (x, HY - DEEP + 1.5, HZ + 1.98), (.7, .05, .4), CABIN if x < 0 else SIGNAL)
for s in (-1, 1):                                     # stores, stretchers and the parked crane
    for dx, z, w, mat in ((0, 0, 1.6, FROST), (1.7, 0, 1.5, GREY), (.8, 1.25, 1.6, CORAL)):
        block(bm, (s * (3.0 + dx), HY - DEEP + 1.6, HZ + DECK + z + .6), (w, 1.7, 1.2), mat, bevel=.08)
    block(bm, (s * 7.4, HY - DEEP / 2, HZ + h - .5), (.3, DEEP - 3, .4), SLATE)
    for k in range(3):
        block(bm, (s * 9.0, HY - DEEP + 5 + k * 1.5, HZ + DECK + .8), (.7, 1.0, 1.6), GREY if k % 2 else FROST, bevel=.06)
        block(bm, (s * 8.62, HY - DEEP + 5 + k * 1.5, HZ + DECK + 1.2), (.06, .6, .35), CABIN if k != 1 else SIGNAL)
block(bm, (0, HY - DEEP + 4.2, HZ + h - 1.0), (15.0, .6, .5), GREY, bevel=.06)
block(bm, (1.5, HY - DEEP + 4.2, HZ + h - 1.4), (1.4, 1.1, .5), CORAL, bevel=.1)
for y in (30, 48):                                    # lifts up to the hub
    block(bm, (0, y + 4, HZ + h + 5.5), (8.0, 9.0, 12.0), SLATE, bevel=1.4)
    for s in (-1, 1):
        for z in (2.5, 6, 9.5):
            window_run(bm, Matrix.Translation((s * 4.0, y + 4, HZ + h + z)) @ Matrix(((0, 0, s), (s, 0, 0), (0, 1, 0))).to_4x4(), -3.4, 3.4, 0, .85)
finish(bm, "Hangar", root)
FIELD = field_material()
hd = v + DECK * (v - c) / h
bay_field("BayField_01", root, [Vector((x, HY - .7, z + HZ)) for x, z in ((-hd, DECK), (-v, 0), (-c, h), (c, h), (v, 0), (hd, DECK))], FIELD)
for s, label in ((1, "Upper"), (-1, "Lower")):
    bm = bmesh.new()
    pts = [Vector((-c, 0, 0)), Vector((-v, 0, .03 - h)), Vector((v, 0, .03 - h)), Vector((c, 0, 0))]
    m = AFTFACE(0)
    quad = [((m.inverted() @ p).x, (m.inverted() @ p).y * s) for p in pts]
    quad = quad if s < 0 else quad[::-1]
    area = sum(quad[i][0] * quad[(i + 1) % 4][1] - quad[(i + 1) % 4][0] * quad[i][1] for i in range(4))
    quad = quad if area > 0 else quad[::-1]
    tile(bm, m, quad, 0, .3, .06, GREY)
    tile(bm, m @ Matrix.Rotation(math.pi, 4, "Y"), [(-x, y) for x, y in quad][::-1], 0, .05, .02, SLATE)
    for k in range(3):
        z0, z1 = .35 + k * 1.5, .35 + k * 1.5 + 1.35
        w = c + (v - c) * z0 / h - .5
        for q in (-1, 1):
            tile(bm, m, rect(q * w / 2, -s * (z0 + z1) / 2, w - .2, z1 - z0), .28, .44, .1, CORAL if k == 2 else FROST)
    d = finish(bm, f"BayDoor_{label}", root, (0, HY + .02, HZ + s * h))
    collider(f"Collision_BayDoor_{label}", d, [Vector((x, y, z * s)) for y in (0, .45) for x, z in ((-c, 0), (c, 0), (v, .05 - h), (-v, .05 - h))])
    animate(d, "BayDoor_Open", "rotation_euler", [(1, (0, 0, 0)), (75, (math.radians(100 * s), 0, 0))])

# ---------------------------------------------------------------- berths
bay_light = []
for n, s in ((1, 1), (2, -1)):
    X = s * BERTH_X
    gate = AFTFACE(THICK, X, BOW_PORT.z)              # Z of this frame points out along the berth, toward the ship
    bm = bmesh.new()
    lathe(bm, gate, [(0, 11.5), (1.2, 11.0), (1.4, 9.4), (5.0, 9.0), (5.2, 8.6), (5.2, 2.4)], [SLATE, FROST, GREY, SLATE, SLATE], (None, None), 6)
    lathe(bm, gate, [(5.1, 3.0), (7.1, 2.85), (7.1, 2.32), (-6.4, 2.32)], [CORAL, SLATE, GREY], n=20)      # lined shaft the gangway slides in
    way = GATE[n] @ Matrix.Translation((0, 0, -.80))
    block(bm, (0, 14.4, -.06), (3.2, 9.6, .10), SLATE, way)
    for x in (-1.56, 1.56):
        tube(bm, way @ Vector((x, 9.6, .95)), way @ Vector((x, 19.1, .95)), .035, CORAL, 6)
        for y in range(10, 20, 3):
            tube(bm, way @ Vector((x, y, 0)), way @ Vector((x, y, .95)), .03, SLATE, 6)
    for y in (11, 14, 17):
        lathe(bm, GATE[n] @ Matrix.Translation((0, y, 0)) @ endframe(0, True), [(.12, 2.26), (.12, 2.12), (-.12, 2.12), (-.12, 2.26)], [SLATE, CABIN, SLATE], n=20)
    # reception inside the thickness of the wall: a hearth, seats, stores and the lift to the hub
    HALL = Matrix.Translation((X, 9.6, BOW_PORT.z - .80)) @ Matrix.Rotation(math.pi, 4, "Z")
    rooms.shell(bm, HALL, 6.0, 6.0, 2.8, door=(2.4, 2.3))
    back = HALL @ rooms.frame((0, 0, 0), (1, 0, 0), (0, 0, 1))
    for q in (rect(-2.1, .9, 1.8, 5.2), rect(2.1, .9, 1.8, 5.2), rect(0, 2.9, 2.4, 1.2), rect(0, -.88, 2.4, 1.64)):
        flat(bm, back, q, .02, SLATE)                 # the same wall seen from the gangway
    seat = lambda x, y, turn=0: HALL @ Matrix.Translation((x, y, 0)) @ Matrix.Rotation(math.radians(turn), 4, "Z")
    rooms.bench(bm, seat(-2.68, 2.2, 90), 2.6, CORAL)
    rooms.bench(bm, seat(-2.68, 4.7, 90), 1.6, CORAL)
    rooms.hearth(bm, seat(-1.3, 3.3), 1.0)
    rooms.console(bm, seat(2.45, 1.9, -90), 1.8, 2, True)
    rooms.shelves(bm, seat(2.74, 4.5, -90), 2.2, 2.0, random.Random(n))
    lift = HALL @ rooms.frame((0, 6.0, 0), (1, 0, 0), (0, 0, 1))
    tile(bm, lift, rect(0, 1.16, 1.9, 2.32), 0, .10, .03, CORAL)
    for e in (-1, 1):
        tile(bm, lift, rect(e * .42, 1.12, .82, 2.20), .09, .13, .02, GREY)
        flat(bm, lift, rect(e * .42, 1.62, .34, .40), .135, CABIN)
    rooms.room_colliders(f"Berth_{n:02d}_Reception", root, HALL, 6.0, 6.0, 2.8, door=(2.4, 2.3))
    collider(f"Collision_Berth_{n:02d}_Way", root, box_points((0, 14.4, -.10), (3.2, 9.6, .18), way))
    for e, tag in ((1, "A"), (-1, "B")):
        collider(f"Collision_Berth_{n:02d}_Rail{tag}", root, box_points((e * 1.66, 14.4, .8), (.14, 9.6, 1.6), way))
    empty(f"Interact_Reception_{n}", root, HALL @ Vector((1.7, 1.9, 1.0)), size=.2)
    for k in range(6):
        a = math.radians(60 * k + 30)
        q = gate @ Matrix.Rotation(a, 4, "Z")
        block(bm, (9.3, 0, 1.8), (1.6, 3.0, 1.4), CORAL if k % 2 else SLATE, q, .2)
        lathe(bm, q @ Matrix.Translation((10.2, 0, 1.0)), [(0, .8), (.8, .7), (.7, .5)], [SLATE, GREY], (None, CABIN), 12)
        window_run(bm, Matrix.Translation(q @ Vector((8.05, 0, 3.2))) @ Matrix(((q.to_3x3() @ Vector((0, 1, 0))), (q.to_3x3() @ Vector((0, 0, 1))), (q.to_3x3() @ Vector((1, 0, 0))))).transposed().to_4x4(),
                   -2.6, 2.6, 0, .9)
    finish(bm, f"Berth_{n:02d}_Gate", root)
    # gangway: slides out of the gate to the mating face
    reach = TIP - THICK
    tunnel = empty(f"Berth_{n:02d}_Tunnel", root, gate.translation, size=1)
    bm = bmesh.new()
    m = endframe(0, True)
    lathe(bm, m, [(3.0, 2.0)] + [(3.0 + k * .9 + e, 2.0 + b) for k in range(9) for e, b in ((.1, .25), (.5, .25), (.6, 0))] + [(reach - 1.8, 2.0), (reach - 1.75, 2.6), (reach - COLLAR, 2.6)],
          [GREY, FROST, SLATE] * 9 + [GREY, CORAL, CORAL], n=20)
    base = m @ Matrix.Translation((0, 0, reach - COLLAR))
    docking_port(bm, base, 2.5, way_through=True)
    rib = [(3.0 + k * .9 + e, 1.88 + b) for k in range(11) for e, b in ((.1, 0), (.5, 0), (.55, -.10), (.75, -.10), (.8, 0))] + [(reach - COLLAR - .1, 1.88)]
    lathe(bm, m, rib[::-1], [FROST] + [GREY, CORAL , SLATE, FROST, FROST] * 11, n=20)       # lining, seen from inside
    lathe(bm, m, [(3.0, 1.88), (3.0, 2.0)], [CORAL], n=20)
    lathe(bm, base, [(-.10, .80), (-.10, 1.88)], [GREY], n=24)       # end wall round the hatch
    block(bm, (0, (3.0 + reach - .75) / 2, -.79), (3.3, reach - 3.75, .06), SLATE)
    for y in range(4, int(reach) - 1, 2):
        tile(bm, Matrix.Translation((0, y, -.76)), rect(0, 0, 2.6, 1.7), 0, .012, .006, GREY)
        for e in (-1, 1):
            block(bm, (e * 1.30, y, 1.22), (.10, 1.2, .06), CABIN)
    for k in range(4):
        a = math.radians(45 + 90 * k)
        lathe(bm, m @ Matrix.Translation((2.05 * math.cos(a), 2.05 * math.sin(a), reach - COLLAR + .1)), [(0, .2), (.12, .16)], SIGNAL, (None, SIGNAL), 10)
    finish(bm, f"Berth_{n:02d}_Gangway", tunnel)
    lid = empty(f"Berth_{n:02d}_HatchHinge", tunnel, (-.92, reach - COLLAR - .16, 0), size=.3)
    bm = bmesh.new()
    lathe(bm, Matrix.Translation((.92, .06, 0)) @ endframe(0, True), [(-.12, .80), (-.10, .90), (0, .90)], [SLATE, GREY], (None, GREY), 24)
    lathe(bm, Matrix.Translation((.92, .06, 0)) @ endframe(0), [(.0, .90), (.12, .80)], [SLATE], (None, GREY), 24)
    for k in range(3):
        block(bm, (0, 0, .15), (.12, 1.3, .06), CORAL, Matrix.Translation((.92, .06, 0)) @ endframe(0) @ Matrix.Rotation(math.radians(60 * k), 4, "Z"), .01)
    finish(bm, f"Berth_{n:02d}_Hatch", lid)
    animate(lid, f"Berth_{n:02d}_Hatch_Open", "rotation_euler", [(1, (0, 0, 0)), (45, (0, 0, math.radians(-105)))])
    collider(f"Collision_Berth_{n:02d}_Hatch", lid, box_points((.92, .03, 0), (1.6, .18, 1.7)))
    long = reach - 3.7
    for tag, at, size in (("Floor", (0, 3 + long / 2, -.86), (3.3, long, .18)), ("SideA", (1.72, 3 + long / 2, .3), (.14, long, 2.2)), ("SideB", (-1.72, 3 + long / 2, .3), (.14, long, 2.2)),
                          ("Roof", (0, 3 + long / 2, 1.9), (2.4, long, .14)), ("EndA", (1.35, reach - .35, 0), (1.0, .60, 3.6)), ("EndB", (-1.35, reach - .35, 0), (1.0, .60, 3.6)), ("EndTop", (0, reach - .35, 1.35), (1.7, .60, 1.0)), ("EndSill", (0, reach - .30, -.87), (1.7, .72, .18))):
        collider(f"Collision_Berth_{n:02d}_Gangway{tag}", tunnel, box_points(at, size))
    out = tunnel.location.copy()
    stow = out - Vector((0, 9.0, 0))
    tunnel.location = stow
    animate(tunnel, f"Berth_{n:02d}_Gangway", "location", [(1, stow), (70, out)])
    # clamps: three jointed claws that close on the ship's bow module, clear of its visor and tubes
    for k, ang in enumerate(CLAWS):
        a = math.radians(ang)
        base = gate @ Vector((0, 0, 5.9)) + Vector((math.cos(a), 0, math.sin(a))) * (REACH[k] + 1.35)
        hinge = empty(f"Berth_{n:02d}_ClawPivot_{k + 1}", root, base, size=.6)
        inward = Vector((-math.cos(a), 0, -math.sin(a)))
        axis = Vector((0, 1, 0)).cross(inward)
        length = reach - 5.9 + GRIP
        bm = bmesh.new()
        f = Matrix((axis, Vector((0, 1, 0)), axis.cross(Vector((0, 1, 0))))).transposed().to_4x4()
        block(bm, (0, length / 2, 0), (1.5, length, 1.1), GREY, f, .25)
        block(bm, (0, length / 2, .62), (.5, length * .85, .2), CORAL, f, .05)
        block(bm, (0, length - .2, 0), (2.2, 2.0, 1.8), SLATE, f, .3)
        tube(bm, f @ Vector((-1.2, 0, 0)), f @ Vector((1.2, 0, 0)), .95, SLATE, 12)
        lathe(bm, Matrix.Translation(Vector((0, length, 0))) @ pointing((0, 0, 0), inward), [(0, 1.0), (.9, .8), (1.0, 1.25), (1.35, 1.2)], [SLATE, GREY, DARK], (None, DARK), 12)
        finish(bm, f"Berth_{n:02d}_Claw_{k + 1}", hinge)
        open_q = Matrix.Rotation(math.radians(-24), 3, axis).to_euler()
        if (open_q.to_matrix() @ Vector((0, 1, 0))).dot(inward) > 0:
            open_q = Matrix.Rotation(math.radians(24), 3, axis).to_euler()
        hinge.rotation_euler = open_q
        animate(hinge, f"Berth_{n:02d}_Clamps", "rotation_euler", [(1, open_q), (10 + 6 * k, open_q), (60 + 6 * k, (0, 0, 0))])
    # service arm: a boom high over the berth, its trunk telescoping down to the dorsal collar
    top = SHIP[n] + TOP_PORT
    Z = 46.0
    bm = bmesh.new()
    truss(bm, Vector((X, THICK, Z)), Vector((X, top.y + 7, Z)), 5.0, .38, SLATE, 6.0)
    block(bm, (X, (THICK + top.y) / 2, Z + 3.0), (3.4, top.y - THICK, 1.2), GREY, bevel=.3)
    truss(bm, Vector((X, THICK + 1, Z + 26)), Vector((X, top.y - 6, Z + 3)), 2.2, .26, SLATE, 6.0)
    block(bm, (X, top.y, Z), (8.0, 9.0, 6.4), FROST, bevel=1.0)
    block(bm, (X, top.y, Z - 3.4), (5.4, 5.4, .8), CORAL, bevel=.2)
    for e in (-1, 1):
        window_run(bm, Matrix.Translation((X + e * 4.0, top.y, Z + .6)) @ Matrix(((0, 0, e), (e, 0, 0), (0, 1, 0))).to_4x4(), -3.2, 3.2, 0, .9)
        tube(bm, (X + e * 3.2, top.y + 3.6, Z - 3.0), (X + e * 3.2, top.y + 4.4, Z - 4.4), .3, SLATE, 8)
        lathe(bm, pointing((X + e * 3.2, top.y + 4.4, Z - 4.4), (0, -.1, -1)), [(0, .5), (.8, .7), (.75, .5)], [SLATE, GREY], (None, CABIN), 12)
    finish(bm, f"Berth_{n:02d}_Boom", root)
    drop, parent = Z - 3.8 - top.z, root
    stage_len = drop / 2 + .8
    for k, rad in enumerate((2.0, 1.6)):
        holder = empty(f"Berth_{n:02d}_ServiceStage_{k + 1}", parent, (X, top.y, Z - 2.2) if k == 0 else (0, 0, 0), size=.6)
        bm = bmesh.new()
        dn = pointing((0, 0, 0), (0, 0, -1))
        end = stage_len
        lathe(bm, dn, [(0, rad), (end - .5, rad), (end - .45, rad + .25), (end, rad + .25)] if k == 0 else [(0, rad), (end - COLLAR, rad)], [FROST, CORAL, CORAL] if k == 0 else [GREY], (None, SLATE), 18)
        for y in (2.5, 5.0, 7.5):
            lathe(bm, dn, [(y, rad), (y + .05, rad + .1), (y + .3, rad + .1), (y + .35, rad)], SLATE, n=18)
        if k:
            docking_port(bm, dn @ Matrix.Translation((0, 0, end - COLLAR)), 2.0)
        finish(bm, f"Berth_{n:02d}_ServiceTube_{k + 1}", holder)
        full = Vector((X, top.y, top.z + 2 * stage_len - .8)) if k == 0 else Vector((0, 0, .8 - stage_len))
        rest = Vector((X, top.y, Z - 1.0 + stage_len - 3.0)) if k == 0 else Vector((0, 0, 0))
        holder.location = rest
        animate(holder, f"Berth_{n:02d}_ServiceArm", "location", [(1, rest), (80, full)])
        parent = holder
    empty(f"Dock_{n:02d}_Rest", root, SHIP[n], 0, 4)
    empty(f"Dock_{n:02d}_Approach", root, SHIP[n] + Vector((0, 60, 0)), 0, 4)
    empty(f"Dock_{n:02d}_Hold", root, SHIP[n] + Vector((s * 25, 170, 0)), 0, 4)
    collider(f"Trigger_{n:02d}", root, box_points(SHIP[n] + Vector((0, 0, -2)), (50, 124, 52)))
    nozzle_empty(f"Port_{n:02d}", root, (X, TIP, BOW_PORT.z), (0, 1, 0))
    nozzle_empty(f"Port_{n + 2:02d}", root, top, (0, 0, -1))
    collider(f"Collision_Berth_{n:02d}_Boom", root, box_points((X, (THICK + top.y + 5) / 2, Z + .4), (8, top.y + 5 - THICK, 8)))
    shape = [gate @ Vector((q * math.cos(math.radians(60 * k)), q * math.sin(math.radians(60 * k)), z)) for k in range(6) for q, z in ((11.5, 0), (8.0, 5.2))]
    mid = gate.translation
    PX, PZ = Vector((1, 0, 0)), Vector((0, 0, 1))
    for tag, cuts in (("Above", ((mid + PZ * 2.3, PZ),)), ("Below", ((mid - PZ * .95, -PZ),)), ("Port", ((mid + PX * 1.6, PX), (mid + PZ * 2.3, -PZ), (mid - PZ * .95, PZ))),
                      ("Stbd", ((mid - PX * 1.6, -PX), (mid + PZ * 2.3, -PZ), (mid - PZ * .95, PZ)))):
        hull_block(f"Collision_Berth_{n:02d}_Gate{tag}", root, shape, *cuts)      # solid all round the way in
for i, x in enumerate(LANES):                         # craft fly in nose first toward the wall
    rest = Vector((x, HY - DEEP + 12, HZ + DECK + 2.25))
    empty(f"Dock_{i + 3:02d}_Rest", root, rest, 0, 1)
    empty(f"Dock_{i + 3:02d}_Approach", root, rest + Vector((0, 38, .8)), 0, 1)
    empty(f"Dock_{i + 3:02d}_Hold", root, rest + Vector((x * 1.5, 80, -4)), 0, 1)
    collider(f"Trigger_{i + 3:02d}", root, box_points(rest + Vector((0, 0, 1.4)), (8.2, 18, 7.5)))

# ---------------------------------------------------------------- beacons on the wall's six corners, crew airlocks
bm = bmesh.new()
lathe(bm, Matrix.Identity(4), [(0, 3.2), (1.2, 3.0), (1.4, 1.5), (13, 1.1), (13.2, 2.6), (14.4, 2.6)], [SLATE, GREY, GREY, CORAL, SLATE], (None, SLATE), 12)
for k in range(3):
    a = math.radians(120 * k)
    tube(bm, (2.6 * math.cos(a), 2.6 * math.sin(a), .8), (1.2 * math.cos(a), 1.2 * math.sin(a), 9), .2, SLATE)
mast = finish(bm, "BeaconMast_1", root)
bm = bmesh.new()
lathe(bm, Matrix.Translation((0, 0, 14.4)), [(0, 1.7), (.4, 1.9), (3.0, 1.9), (3.4, 1.7)], [SLATE, SIGNAL, SLATE], (None, CORAL), 12)
for s in (-1, 1):
    lathe(bm, pointing((0, 0, 15.9 + .001), (s, 0, 0)), [(1.6, 1.2), (2.7, 1.5), (2.65, 1.25)], [FROST, GREY], (None, CABIN), 16)
lamp = finish(bm, "BeaconLamp_1", root)
for k in range(6):
    a = math.radians(60 * k)
    d = Vector((math.cos(a), 0, math.sin(a)))
    m = Matrix.Translation(d * (WALL_F / S3 - 4.4) + Vector((0, THICK / 2 + 1, 0))) @ d.to_track_quat("Z", "Y").to_matrix().to_4x4()
    for ob, mesh in ((mast, mast.data), (lamp, lamp.data)):
        o = ob if k == 0 else link(bpy.data.objects.new(ob.name[:-1] + str(k + 1), mesh), root)
        o.matrix_basis = m
        if ob is lamp:
            o.rotation_mode = "XYZ"
            q = m.to_3x3()
            last, keys = None, []
            for i in range(9):
                e = (q @ Matrix.Rotation(math.radians(45 * i), 3, "Z")).to_euler("XYZ", last) if last else (q @ Matrix.Rotation(0, 3, "Z")).to_euler("XYZ")
                last = e
                keys.append((1 + 30 * i, e.copy()))
            animate(o, "Beacon_Sweep", "rotation_euler", keys)
wall_pts = [q for y, f in ((-3.6, WALL_F * .55), (0, WALL_F * .93), (5, WALL_F), (THICK, WALL_F)) for q in hexring(f, y)]
PX, PY, PZ = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))
lo, hi = BOW_PORT.z - .85, BOW_PORT.z + 2.05          # the wall is solid except for the two receptions and their shafts
hull_block("Collision_WallFace", root, wall_pts, (PY * 3.4, -PY))
hull_block("Collision_WallMiddle", root, wall_pts, (PY * 3.4, PY), (PX * (BERTH_X - 3.1), -PX), (-PX * (BERTH_X - 3.1), PX))
for s, tag in ((1, "Port"), (-1, "Stbd")):
    hull_block(f"Collision_Wall{tag}", root, wall_pts, (PY * 3.4, PY), (PX * s * (BERTH_X + 3.1), PX * s))
    slot = ((PY * 3.4, PY), (PX * s * (BERTH_X - 3.1), PX * s), (PX * s * (BERTH_X + 3.1), -PX * s))
    hull_block(f"Collision_Wall{tag}Above", root, wall_pts, *slot, (PZ * hi, PZ))
    hull_block(f"Collision_Wall{tag}Below", root, wall_pts, *slot, (PZ * lo, -PZ))
    for e, side in ((1, "Out"), (-1, "In")):          # beside the shaft, aft of the room
        hull_block(f"Collision_Wall{tag}{side}", root, wall_pts, (PY * 9.8, PY), (PX * s * (BERTH_X + e * 1.7), PX * s * e), (PX * s * (BERTH_X + e * 3.1), -PX * s * e), (PZ * hi, -PZ), (PZ * lo, PZ))
collider("Collision_Core", root, [q for y in (THICK, 91) for q in hexring(21, y)])
collider("Collision_HangarTop", root, box_points((0, 55, HZ + h + 7), (21, 60, 12.6)))
for s in (-1, 1):
    collider(f"Collision_HangarSide_{'Port' if s > 0 else 'Stbd'}", root, [Vector((s * (x + o), y, HZ + z)) for y in (24, HY) for x, z in ((v, 0), (c, h), (c, -h)) for o in (.1, 1.2)])
collider("Collision_HangarFloor", root, box_points((0, HY - DEEP / 2, HZ + DECK - .4), (19, DEEP, .7)))
collider("Collision_HangarBack", root, box_points((0, 37.7, HZ), (20, 31.2, 11)))
for s, tag in ((1, "Port"), (-1, "Stbd")):
    collider(f"Collision_HangarBack{tag}", root, box_points((s * 6.65, 56.6, HZ), (6.7, 6.6, 11)))
collider("Collision_HangarBackTop", root, box_points((0, 56.6, HZ + DECK + 6.3), (6.6, 6.6, 6.5)))
rooms.room_colliders("Ward", root, WARD, 6.4, 6.0, 3.0, door=(WARD_W, WARD_H))
collider("Collision_WardSill", root, box_points((0, HY - DEEP - .15, HZ + DECK - .1), (2.8, .5, .18)))
rooms.sliding_pair("TriageDoor", "Triage_Door_Open", root, rooms.frame((0, HY - DEEP - .15, HZ + DECK), (-1, 0, 0), (0, 0, 1)), WARD_W, WARD_H - .02)
empty("Interact_Ward", root, WARD @ Vector((1.9, 1.7, 1.0)), size=.2)
unwrap(root)
tri = triangles(root)
mats = {q.material.name for o in visible_meshes(root) for q in o.material_slots}
size = corners(visible_meshes(root))
print("BUILD OK station triangles", tri, "materials", len(mats), "size", [round(max(q[i] for q in size) - min(q[i] for q in size)) for i in range(3)],
      "OK" if 50000 <= tri <= 150000 and len(mats) <= 14 else "OUT OF RANGE")
volume = sum(S3 / 2 * 16 ** 2 * LENGTH[k] for _, k, _ in PLAN) / 2
print(f"CHECK room: {volume:.0f} m3 usable; two crews of 42, 30 staff and 120 patients get {volume / 234:.0f} m3 each")
export("near_shelter.glb", root)


# ---------------------------------------------------------------- does the real ship fit?
stage = Stage(lens=50)
ours = set(bpy.data.objects)
if not PICK or {"fit", "17", "18"} & set(PICK):
    ship = bring_in("long_winter.glb")
    hull = [o for o in visible_meshes(ship) if not o.name.startswith("BayField")]
    port = next(o for o in ship.children_recursive if o.name.split(".")[0] == "Port_01").matrix_world.translation.copy()
    top = next(o for o in ship.children_recursive if o.name.split(".")[0] == "Port_02").matrix_world.translation.copy()
    print("CHECK ship ports", [round(q, 2) for q in port], [round(q, 2) for q in top], "off by", round((port - BOW_PORT).length, 3), round((top - TOP_PORT).length, 3))
    only("ShelterCage_Extend_none")
    scene.frame_set(1)
    fixed = tree([o for o in visible_meshes(root)])   # everything stowed: what an arriving ship must miss
    for d in (0, 4, 10, 20, 40, 60, 120):
        hits = fixed.overlap(tree(hull, SHIP[1] + Vector((0, d, 0))))
        print(f"CHECK approach, {d} m out:", "clear" if not hits else f"{len(hits)} contacts")
    only("Berth_01_Clamps", "Berth_01_Gangway", "Berth_01_ServiceArm")
    scene.frame_set(80)
    hits = tree([o for o in visible_meshes(root) if o.name.startswith("Berth_01")]).overlap(tree(hull, SHIP[1]))
    print("CHECK docked, contacts at collars and claws:", len(hits))
    for n in (1, 2):
        o = ship if n == 1 else bring_in("long_winter.glb")
        o.location = SHIP[n]

body = [o for o in visible_meshes(root)]
KEY, RIM = (-.45, -.75, .7), (.6, .9, .4)
LEE = ((.55, .9, .55), (-.6, -.8, .35))
for x, y, z, e in ((0, HY - 10, HZ + 3, 9000), (0, HY - 19, HZ + 2, 5000)):
    stage.point((x, y, z), e, size=2)
for a in range(0, 360, 60):
    stage.point((34 * math.cos(math.radians(a + 30)), 50, 34 * math.sin(math.radians(a + 30))), 11000, (1, .55, .25), 3)
for name, view, light, clips, f, pts in (
        ("15_station_hero", (.95, 1.0, .42), LEE, (), 1, None), ("16_station_top", (.001, .10, 1), ((.6, .5, 1), (-.8, -.4, .1)), (), 1, None),
        ("17_station_docked", (.80, 1.0, .50), LEE, ("Berth_01_Clamps", "Berth_01_Gangway", "Berth_01_ServiceArm", "Berth_02_Clamps", "Berth_02_Gangway", "Berth_02_ServiceArm", "BayDoor_Open"), 80, None),
        ("18_station_berth", None, LEE, ("Berth_01_Clamps", "Berth_01_Gangway", "Berth_01_ServiceArm"), 80, None)):
    if not wanted(name):
        continue
    for o in set(bpy.data.objects) - ours:
        if o.type == "MESH":
            o.hide_render = name[:2] in ("15", "16") or is_helper(o)
    only(*clips)
    scene.frame_set(f)
    if view:
        stage.frame_up(view, *light, corners(body), .02)
    else:
        stage.look_from((BERTH_X - 46, TIP + 40, 34), (BERTH_X + 2, TIP + 4, 1), 32)
        stage.light(*light, (0, 1, .3))
    stage.shoot(name)
for o in list(set(bpy.data.objects) - ours):
    bpy.data.objects.remove(o)
only("Beacon_Sweep")
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "near_shelter.blend"))
print("BUILD OK done")
