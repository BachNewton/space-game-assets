"""Builds what the Hearth-Oath Clans leave in space: a beacon, two satellites and an old derelict breacher.

Run:  blender --background --factory-startup --python-exit-code 1 --python build_space.py
      optional, after `--`: --only 34_beacon, --out DIR, --draft

Writes space/beacon.glb, satellite_a.glb, satellite_b.glb, derelict.glb and renders 33 to 35. Metres, origin at the middle.
beacon       Vigil Lamp: a fire held in four tongs, 14 m. Clip Beacon_Pulse (loop), Interact_01 at the service hatch.
satellite_a  Long Ear: a listening post with two dishes, 17 m. Clip Dish_Sweep (loop).
satellite_b  Ash Watcher: looks down at volcanoes and weather, 9 m. Clip Scanner_Turn (loop).
derelict     The Elder Wedge: a 46 m breacher from the clans' first century, cold and torn open. Entry_01 is the way in; its hold
             can be floated through from Entry_01 to the broken stern.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import *  # noqa: E402,F403
from mathutils import noise  # noqa: E402

ONLY, OUT = options(sys.argv)
scene = start()
UP = lambda x, y, z: frame((x, y, z), Z, Y)
R = lambda a: Matrix.Rotation(a, 4, "Z")


def hoop(bm, m, r0, r1, z0, z1, mat, seg=28):
    """Open ring of rectangular section, so whatever it circles stays in sight."""
    at = lambda k: [m @ Vector((q * math.cos(2 * math.pi * k / seg), q * math.sin(2 * math.pi * k / seg), z)) for q, z in ((r0, z0), (r1, z0), (r1, z1), (r0, z1))]
    skin(bm, [at(k) for k in range(seg + 1)], mat)


def ship_out(top, filename, **extra):
    unwrap([o for o in top.children_recursive if o.type == "MESH"])
    export(top, os.path.join("space", filename), **extra)
    co = [o.matrix_world @ Vector(c) for o in top.children_recursive if o.type == "MESH" and not is_helper(o) for c in o.bound_box]
    print("BUILD OK", filename, "triangles", tri_count(top), "dims", [round(max(p[i] for p in co) - min(p[i] for p in co), 1) for i in range(3)])


# ---------------------------------------------------------------- Vigil Lamp
beacon = empty("Beacon", 3)
bm = bmesh.new()
turned(bm, UP(0, 0, 0), [(1.0, -6.6), (1.7, -6.0), (1.7, -4.6), (2.3, -4.2), (2.3, -2.6), (1.5, -2.0), (1.5, -1.5)], [SCORCH, IRON, BRASS, SCORCH, IRON, OX], 12)
for k in range(4):
    m = R(k * math.pi / 2)
    prof = [(1.6, -4.0), (2.9, -3.0), (3.6, -.6), (3.5, 2.0), (2.4, 4.6), (1.1, 5.9), (.7, 5.5), (1.7, 4.2), (2.7, 1.8), (2.8, -.5), (2.2, -2.4), (1.4, -3.0)]
    skin(bm, [[m @ Vector((x, d, z)) for x, z in prof] for d in (-.38, .38)], SCORCH)
    for z in (-1.6, 0, 1.6):
        plate(bm, m @ frame((3.45, 0, z), X, Z), 0, 0, .5, .9, .28, BRASS, .08)
    f = m @ R(math.pi / 4) @ frame((2.28, 0, -3.4), X, Z)
    if k:
        vent(bm, f, 0, 0, 1.7, 1.3, True)
hatch(bm, R(math.pi / 4) @ frame((2.28, 0, -3.5), X, Z) @ Matrix.Scale(.72, 4), 0, 0)
turned(bm, UP(0, 0, 5.6), [(.9, -.3), (.9, .4), (.3, .8), (.10, 1.0), (.10, 2.6)], [OX, SCORCH, ASH, ASH], 10)
marks = []
for k in range(4):
    rcs(bm, R(k * math.pi / 2) @ frame((1.65, 0, -5.4), X, Z), 0, 0, .34, marks)
finish(bm, "BeaconBody", beacon)
nozzle_empties("RCS", marks, beacon, .5)
bm = bmesh.new()
bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.25)
for f in bm.faces:
    f.material_index = CORE
fire = finish(bm, "BeaconFire", beacon)
fire.location = (0, 0, 1.4)
bm = bmesh.new()
for t in (0, 1):
    m = Matrix.Rotation(t * math.pi / 2, 4, "X") @ Matrix.Rotation(t * .5, 4, "Y")
    hoop(bm, m, 1.82, 2.02, -.14, .14, BRASS)
rings = finish(bm, "BeaconRings", beacon)
rings.location = fire.location
key(fire, "scale", ((1, (.7, .7, .7)), (13, (1.18, 1.18, 1.18)), (31, (.82, .82, .82)), (43, (1.1, 1.1, 1.1)), (91, (.7, .7, .7))))
to_track(fire, "Beacon_Pulse")
key(rings, "rotation_euler", ((1, (0, 0, 0)), (91, (0, 0, math.pi))))
to_track(rings, "Beacon_Pulse", "LINEAR")
d = (R(math.pi / 4) @ X).to_3d()
empty("Interact_01", .6, beacon, d * 3.4 + Z * -3.5, (0, 0, math.pi / 4 - math.pi / 2))
helper_hull("Collision_Base", [[Vector((r * math.cos(a * math.pi / 4), r * math.sin(a * math.pi / 4), z)) for a in range(8)] for r, z in ((2.0, -6.6), (2.6, -2.2))], beacon)
helper_hull("Collision_Cage", [[Vector((r * math.cos(a * math.pi / 4), r * math.sin(a * math.pi / 4), z)) for a in range(8)] for r, z in ((3.2, -2.2), (3.8, 1), (1.2, 6.2))], beacon)
ship_out(beacon, "beacon.glb")

# ---------------------------------------------------------------- Long Ear
ear = empty("SatelliteA", 3)
bm = bmesh.new()
turned(bm, frame((0, 0, 0), Y, Z), [(.8, -4.6), (1.5, -4.0), (1.5, 2.6), (1.1, 3.4), (.6, 4.4)], [OX, SCORCH, IRON, BRASS], 8)
for y in (-2.6, -.6, 1.4):
    turned(bm, frame((0, y, 0), Y, Z), [(1.75, -.18), (1.75, .18)], IRON, 8)
for a in (0, math.pi):                                                         # finned radiators stand clear of the body
    m = Matrix.Rotation(a, 4, "Y")
    rod(bm, m @ Vector((1.4, -1.6, 0)), m @ Vector((3.0, -1.6, 0)), .16, ASH)
    for i in range(7):
        q = m @ frame((3.0 + i * .34, -1.6, 0), X, Z)
        turned(bm, q, [(1.15 - .06 * i, -.05), (1.15 - .06 * i, .05)], IRON, 12)
        turned(bm, q, [(.55, .05), (.55, .29)], CORE, 10)
rod(bm, (0, 0, 1.3), (0, 0, 3.4), .3, SCORCH)
rod(bm, (0, 0, -1.3), (0, 0, -3.0), .3, SCORCH)
for s in (-1, 1):
    for k in range(3):
        rod(bm, (s * .5, 3.4, (k - 1) * .5), (s * (1.2 + k * .5), 8.6 - k, (k - 1) * 2.0), .06, BRASS, 6)
marks = []
for a in range(4):
    rcs(bm, Matrix.Rotation(a * math.pi / 2 + math.pi / 4, 4, "Y") @ frame((1.42, -3.4, 0), X, Y), 0, 0, .30, marks)
finish(bm, "ListeningPost", ear)
nozzle_empties("RCS", marks, ear, .5)


def dish(name, r, at, tilt):
    bm = bmesh.new()
    m = Matrix.Rotation(tilt, 4, "X")
    prof = [(r * q, .42 * r * q * q) for q in (.12, .35, .6, .82, 1)] + [(r * 1.03, .43 * r)] + [(r * q, .42 * r * q * q - .16) for q in (1, .82, .6, .35, .12)]
    turned(bm, m, prof, [SCORCH, SCORCH, SCORCH, SCORCH, BRASS, BRASS, IRON, IRON, IRON, IRON], 24, smooth=True)
    for k in range(12):
        t = R(k * math.pi / 6)
        rod(bm, m @ t @ Vector((r * .2, 0, -.05)), m @ t @ Vector((r * .97, 0, .38 * r)), .05, IRON, 5)
    for k in range(3):
        t = R(k * 2 * math.pi / 3)
        rod(bm, m @ t @ Vector((r * .8, 0, .28 * r)), m @ Vector((0, 0, .95 * r)), .05, ASH, 6)
    turned(bm, m @ UP(0, 0, .9 * r), [(.12, -.25), (.26, -.1), (.26, .25), (.12, .4)], [OX, OX, CORE], 10)
    rod(bm, (0, 0, -.9), m @ Vector((0, 0, .1)), .26, SCORCH)
    ob = finish(bm, name, ear)
    ob.location = at
    return ob


for ob, turn in ((dish("DishLarge", 3.4, (0, 0, 4.2), -.75), 1), (dish("DishSmall", 1.9, (0, 0, -3.6), math.pi - .5), -1)):
    key(ob, "rotation_euler", ((1, (0, 0, 0)), (91, (0, 0, .7 * turn)), (241, (0, 0, -.7 * turn)), (301, (0, 0, 0))))
    to_track(ob, "Dish_Sweep")
helper_box("Collision_Body", (-5.2, 5.2), (-4.6, 4.4), (-1.8, 1.8), ear)
helper_box("Collision_DishLarge", (-3.5, 3.5), (-3.5, 3.5), (3.4, 8.2), ear)
helper_box("Collision_DishSmall", (-2, 2), (-2, 2), (-6, -2.7), ear)
ship_out(ear, "satellite_a.glb")

# ---------------------------------------------------------------- Ash Watcher
ash = empty("SatelliteB", 2)
bm = bmesh.new()
turned(bm, UP(0, 0, 0), [(1.0, 2.6), (2.0, 2.2), (2.3, 1.0), (2.3, -.4), (1.7, -1.2)], [OX, SCORCH, IRON, SCORCH], 6)
for k in range(6):
    m = R(k * math.pi / 3 + math.pi / 6)
    f = m @ frame((2.0, 0, .3), X, Z)
    if k % 2:
        vent(bm, f, 0, 0, 1.6, 1.2, True)
    else:
        plate(bm, f, 0, 0, 1.5, 1.1, .22, OX if k else BRASS, .1)
        plate(bm, f, 0, 0, .8, .4, .28, ASH, .06, base=0)
    strut(bm, m @ Vector((1.9, 0, 1.4)), m @ Vector((3.7, 0, 3.0)), .10, 8)
hoop(bm, Matrix(), 3.45, 4.0, 2.85, 3.35, BRASS)
hoop(bm, Matrix(), 3.25, 3.5, 2.95, 3.25, CORE)              # field ring that spreads heat and carries the antennas
for k in range(3):
    m = R(k * 2 * math.pi / 3)
    rod(bm, m @ Vector((3.8, 0, 3.2)), m @ Vector((3.8, 0, 5.4)), .07, ASH, 6)
    turned(bm, m @ UP(3.8, 0, 5.2), [(.20, 0), (.20, .3), (.08, .45)], CORE, 8)
marks = []
for k in range(4):
    rcs(bm, R(k * math.pi / 2 + .2) @ frame((3.95, 0, 3.1), X, Z), 0, 0, .26, marks)
finish(bm, "WatcherBody", ash)
nozzle_empties("RCS", marks, ash, .4)
bm = bmesh.new()                                                               # turning head: three eyes behind hooded barrels, looking down
turned(bm, UP(0, 0, 0), [(1.5, .2), (1.6, -.2), (1.6, -.9), (1.1, -1.3)], [BRASS, SCORCH, IRON], 16)
for k, (r, L) in enumerate(((.62, 2.2), (.42, 1.7), (.34, 1.5))):
    c = R(k * 2 * math.pi / 3) @ Vector((.78, 0, -1.0))
    turned(bm, frame(c, -Z, Y), [(r, 0), (r, L), (r * .8, L), (r * .75, L - .3)], [IRON, BRASS, SOOT], 14, caps=(IRON, CORE if k else WINDOW))
head = finish(bm, "WatcherHead", ash)
head.location = (0, 0, -1.2)
key(head, "rotation_euler", ((1, (0, 0, 0)), (241, (0, 0, 2 * math.pi))))
to_track(head, "Scanner_Turn", "LINEAR")
helper_hull("Collision_Body", [[Vector((r * math.cos(a * math.pi / 4), r * math.sin(a * math.pi / 4), z)) for a in range(8)] for r, z in ((1.6, -4.4), (2.6, -1.2), (4.3, 2.9), (4.1, 5.6))], ash)
ship_out(ash, "satellite_b.glb")

# ---------------------------------------------------------------- The Elder Wedge
old = empty("Derelict", 6)
RUST = len(MATS)
MATS.append(material("Old weathered plate", (.150, .078, .046), .25, .86))
STN = [(-23, 1.6, 1.8), (-19, 3.4, 2.6), (-8, 5.2, 3.6), (4, 6.0, 4.0), (13, 5.6, 3.8), (18, 4.6, 3.2)]                 # y, half width, half height
NSEG = 12


def ring(y, k=1.0):
    j = max(0, min(len(STN) - 2, sum(1 for s in STN if s[0] <= y) - 1))
    a, b = STN[j], STN[j + 1]
    t = min(1, max(0, (y - a[0]) / (b[0] - a[0])))
    w, h = a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t
    return [Vector((math.copysign(abs(math.cos(q)) ** .6, math.cos(q)) * w * k, y, math.copysign(abs(math.sin(q)) ** .6, math.sin(q)) * h * k)) for q in (2 * math.pi * (i + .5) / NSEG for i in range(NSEG))]


r = random.Random(31)
bm = bmesh.new()
YS = [-19 + i * 2.6 for i in range(15)]                                         # courses of plate, each a thick slab; the missing ones show the frames
GONE = {(3, 1), (3, 2), (4, 1), (4, 2), (4, 3), (5, 2), (5, 1), (6, 2), (9, 7), (9, 8), (10, 7), (10, 8), (12, 4), (13, 4), (13, 3), (13, 5), (12, 10), (13, 10), (13, 9), (13, 0), (13, 11),
        (2, 9), (3, 9), (3, 8), (7, 3), (7, 4), (8, 4), (9, 2), (10, 2), (10, 1), (11, 6), (11, 5), (11, 10), (0, 5), (1, 5)}
DOOR = {(8, 11), (8, 0)}                                                       # way in: two plates on the port side
for i, (a, b) in enumerate(zip(YS, YS[1:])):
    o0, o1, n0, n1 = ring(a + .05), ring(b - .05), ring(a + .05, .93), ring(b - .05, .93)
    for k in range(NSEG):
        if (i, k) in GONE or (i, k) in DOOR:
            continue
        j = (k + 1) % NSEG
        lift = (o0[k] + o1[j]).normalized() * (r.uniform(-.05, .10) + (.35 if any((i + di, k + dk) in GONE for di, dk in ((1, 0), (-1, 0), (0, 1), (0, -1))) and r.random() < .5 else 0))
        lift.y = 0
        e = .03
        c0 = [o0[k].lerp(o0[j], e), o0[j].lerp(o0[k], e), o1[j].lerp(o1[k], e), o1[k].lerp(o1[j], e)]
        c1 = [n0[k].lerp(n0[j], e), n0[j].lerp(n0[k], e), n1[j].lerp(n1[k], e), n1[k].lerp(n1[j], e)]
        near = sum((i + di, k + dk) in GONE for di in (-1, 0, 1) for dk in (-1, 0, 1))
        pry = r.uniform(.25, .9) if near and r.random() < .45 else 0            # plates beside a hole curl up along one edge
        edge = r.random() < .5
        out = (o0[k] + o1[j]).normalized()
        n_ = 4
        rows_ = []
        for face in (c1, c0):
            for u in range(n_ + 1):
                line = []
                for v in range(n_ + 1):
                    p = face[0].lerp(face[1], v / n_).lerp(face[3].lerp(face[2], v / n_), u / n_)
                    dent = .22 * noise.noise(p * .55 + Vector((7, 0, 0))) + .07 * noise.noise(p * 2.1)     # a century of small knocks
                    away_ = (u if edge else n_ - u) / n_
                    bite = .30 * max(0, noise.noise(p * 1.9 + Vector((0, 0, 9)))) if near and (u in (0, n_) or v in (0, n_)) else 0
                    mid_ = (face[0] + face[2]) / 2
                    line.append((p + (mid_ - p) * bite) + lift + out * (dent + pry * away_ ** 2))
                rows_.append(line)
        top_, low_ = rows_[n_ + 1:], rows_[:n_ + 1]
        m_ = r.choice((IRON, SCORCH, RUST, RUST, OX if k in (2, 3) else SCORCH))
        grid = lambda rr, flip: [[bm.verts.new(p) for p in line] for line in rr]
        a_, b_ = grid(top_, 0), grid(low_, 1)
        made = []
        for u in range(n_):
            for v in range(n_):
                made += [bm.faces.new((a_[u][v], a_[u][v + 1], a_[u + 1][v + 1], a_[u + 1][v])), bm.faces.new((b_[u][v], b_[u + 1][v], b_[u + 1][v + 1], b_[u][v + 1]))]
        rim = [(0, v) for v in range(n_)] + [(u, n_) for u in range(n_)] + [(n_, v) for v in range(n_, 0, -1)] + [(u, 0) for u in range(n_, 0, -1)]
        for (u0, v0), (u1, v1) in zip(rim, rim[1:] + rim[:1]):
            made.append(bm.faces.new((a_[u0][v0], b_[u0][v0], b_[u1][v1], a_[u1][v1])))
        for f_ in made:
            f_.material_index = m_
        bmesh.ops.recalc_face_normals(bm, faces=made)
for q in range(46):                                                            # pits where grit has struck, dark with a bright broken lip
    i, a_ = r.uniform(-17, 14), r.randrange(NSEG)
    c = ring(i)
    at_ = c[a_].lerp(c[(a_ + 1) % NSEG], r.uniform(.2, .8))
    j_ = min(len(YS) - 2, max(0, int((i + 19) / 2.6)))
    if (j_, a_) in GONE or (j_, a_) in DOOR:
        continue
    n_ = (c[(a_ + 1) % NSEG] - c[a_]).cross(Y).normalized()
    n_ = n_ if n_.dot(at_) > 0 else -n_
    s_ = r.uniform(.10, .34)
    turned(bm, frame(at_ + n_ * .06, n_, Y), [(s_ * 1.5, -.12), (s_ * 1.15, .10), (s_ * .85, .06), (s_ * .3, -.03)], [RUST, ASH, SOOT], 9, caps=(None, SOOT))
finish(bm, "OldPlating", old)
bm = bmesh.new()                                                               # what holds her together: frames, longerons, decks, pipes
for y in YS:
    o, n = ring(y, .945), ring(y, .82)
    for k in range(NSEG):
        j = (k + 1) % NSEG
        skin(bm, [[p + Vector((0, d, 0)) for p in (n[k], n[j], o[j], o[k])] for d in (-.14, .14)], ASH if y > 10 else SCORCH)
for k in range(0, NSEG, 2):
    pts = [ring(y, .87)[k] for y in YS]
    for a, b in zip(pts, pts[1:]):
        rod(bm, a, b, .13, ASH, 6)
for i, y in enumerate(YS[1:-2]):                                               # deck plates, some gone
    w = max(abs(p.x) for p in ring(y + 1.3, .78))
    for s in (-1, 1):
        if (i, s) not in ((3, 1), (6, -1), (9, 1), (10, 1)):
            block(bm, (s * .06, s * w), (y + .06, y + 2.54), (-1.75, -1.62), IRON if i % 2 else SCORCH, .02)
for s, z, mt, rad in ((-1, 1.9, BRASS, .12), (-1, 2.25, OX, .16), (1, 2.0, SOOT, .14), (1, -2.4, BRASS, .2)):
    for a, b in ((-14, -3.5), (-1.2, 9.2), (11.0, 16.5)):
        rod(bm, (s * 2.7, a, z), (s * (2.7 + .1), b, z - .1), rad, mt, 8)
for y, s in ((-9, -1), (-6.4, -1), (6, -1), (8.4, -1), (8.4, 1)):               # lockers and dead consoles in the hold
    block(bm, (s * 2.6, s * 3.8), (y - .7, y + .7), (-1.62, -.1), OX if y > 0 else IRON, .08)
    plate(bm, frame((s * 2.6, y, -.7), -s * X, Z), 0, 0, .9, .5, .08, SOOT, .03, base=0)
f = frame((0, -14.2, 0), Y, Z)                                                 # bulkhead with an open hatchway
for u, v, w, h in ((-1.9, 0, 2.2, 4.4), (1.9, 0, 2.2, 4.4), (0, 1.5, 1.8, 1.4)):
    plate(bm, f, u, v, w, h, .12, SCORCH, .05)
for k in range(26):                                                            # cables torn loose, hanging out of the holes
    i, a_ = r.choice(sorted(GONE))
    y_ = YS[min(i, len(YS) - 1)] + r.uniform(.2, 2.2)
    p = ring(y_, .84)[a_]
    d = Vector((p.x, 0, p.z)).normalized()
    for _ in range(4):
        q = p + d * r.uniform(.35, .75) + Vector((r.uniform(-.3, .3), r.uniform(-.5, .5), r.uniform(-.35, .2)))
        rod(bm, p, q, .045, SOOT if k % 3 else BRASS, 5)
        p = q
for x, z in ((-2.4, -.4), (2.4, -.4), (0, 1.5)):                               # thrust frames: each engine is braced back to the ring frames
    for a_ in (30, 150, 270):
        s_ = Vector((x + 1.0 * math.cos(math.radians(a_)), 16.2, z + 1.0 * math.sin(math.radians(a_))))
        w_ = min((p for p in ring(YS[-2], .86)), key=lambda p: (p - s_).length)
        rod(bm, s_, w_, .13, ASH, 6)
    turned(bm, frame((x, 16.0, z), Y, Z), [(1.02, -.14), (1.22, -.14), (1.22, .14), (1.02, .14)], ASH, 16)
finish(bm, "OldBones", old)
bm = bmesh.new()                                                               # chisel ram, three drive bells, brow of small windows long dark
skin(bm, [[Vector(p) for p in ((-1.0, -26.5, -1.2), (1.0, -26.5, -1.2), (.35, -28, .1), (-.35, -28, .1))], [Vector(p) for p in ((-3.2, -18.6, -2.4), (3.2, -18.6, -2.4), (3.2, -18.6, 2.3), (-3.2, -18.6, 2.3))]], IRON)
for x in (-1.7, 0, 1.7):
    plate(bm, frame((x, -21.2, 1.75), (0, -.42, 1), Y), 0, 0, .7, 4.6, .25, OX if x else BRASS, .1)
for s in (-1, 1):                                                              # stub rams, one torn away short
    L = 7.5 if s < 0 else 3.4
    block(bm, (s * 5.6, s * 7.2), (-9, 5 if s < 0 else .6), (-1.0, 1.0), SCORCH, .3)             # the port one ends short of the way in
    turned(bm, frame((s * 6.4, -9, 0), -Y, Z), [(.85, -.5), (.85, L * .7), (.5, L)], [IRON, BRASS if s < 0 else SOOT], 10)
    for y in (-6, -2, 2) if s < 0 else (-6, -2):
        turned(bm, frame((s * 6.4, y, 0), Y, Z), [(1.35, -.25), (1.35, .25)], IRON, 8)
for i, (x, z) in enumerate(((-2.4, -.4), (2.4, -.4), (0, 1.5))):
    m = frame((x, 17.0, z), Y, Z) @ (Matrix.Rotation(.35, 4, "X") if i == 1 else Matrix())
    turned(bm, m, [(1.0, -1.5), (1.0, 1.2), (.8, 1.6), (1.6, 4.2), (1.42, 4.2), (.6, 1.7)], [SCORCH, BRASS, IRON, ASH, SOOT], 16, caps=(IRON, SOOT))
b = frame((0, -10.5, 3.55), (0, -.35, 1), Y)
plate(bm, b, 0, 0, 3.8, 3.6, 1.0, SCORCH, .5)
for u in (-1.2, -.4, .4, 1.2):
    plate(bm, frame((u, -12.35, 4.15), (0, -1, .25), Z), 0, 0, .56, .34, .16, SOOT, .04)
turned(bm, UP(1.2, -8.6, 4.2), [(.4, 0), (.4, .4), (.08, .5), (.08, 3.0)], ASH, 8)
finish(bm, "OldFittings", old)
bm = bmesh.new()                                                               # one lamp still answers: marks the way in
m = frame((ring(3.1)[0].x, 3.1, 0), X, Z)
for u, v, w, h in ((-1.42, 0, .3, 3.5), (1.42, 0, .3, 3.5), (0, 1.8, 3.1, .3), (0, -1.8, 3.1, .3)):
    plate(bm, m, u, v, w, h, .22, OX, .08, base=-.5)
plate(bm, m, -1.42, 1.0, .12, .4, .30, CORE, .03, base=0)
rail(bm, m, 1.9, 0, 2.4, True)
finish(bm, "EntryFrame", old)
empty("Entry_01", 2, old, (6.6, 3.1, 0), (0, 0, math.pi / 2))
empty("Interact_01", .5, old, (-2.0, 6, -1.6))
for i, (a, b) in enumerate(((-19, -13.6), (-13.6, 1.4), (4.8, 14.8))):          # shell pieces: the entry and torn stern stay open
    w0 = max(abs(p.x) for p in ring((a + b) / 2))
    h0 = max(abs(p.z) for p in ring((a + b) / 2))
    for tag, xs, zs in (("L", (-w0, -w0 * .8), (-h0, h0)), ("R", (w0 * .8, w0), (-h0, h0)), ("T", (-w0, w0), (h0 * .82, h0)), ("B", (-w0, w0), (-h0, -1.62))):
        helper_box(f"Collision_Hull_{i + 1}{tag}", xs, (a, b), zs, old)
helper_box("Collision_HullMid_L", (-6, -4.8), (1.4, 4.8), (-4, 4), old)
helper_box("Collision_HullMid_B", (-6, 6), (1.4, 4.8), (-4, -1.75), old)
helper_box("Collision_HullMid_T", (-6, 6), (1.4, 4.8), (3.2, 4), old)
helper_hull("Collision_Ram", [[Vector((x, -28, z)) for x, z in ((-1, -1.2), (1, -1.2), (1, .3), (-1, .3))], [Vector((x, -18.8, z)) for x, z in ((-3.3, -2.4), (3.3, -2.4), (3.3, 2.4), (-3.3, 2.4))]], old)
bpy.context.view_layer.update()
probe = [helper_box("tmp", xs, ys, zs, None) for xs, ys, zs in (((.4, 6.4), (2.3, 3.9), (-1.4, .9)), ((-1.0, 1.0), (3, 15), (-1.4, .9)))]
bpy.context.view_layer.update()
print("ENTRY CHECK a suited body from Entry_01 to the stern hits", clashes(trees(probe), trees([o for o in old.children if o.type == "MESH" and not is_helper(o)])) or "nothing")
for o in probe:
    bpy.data.objects.remove(o)
for o in [o for o in old.children if o.type == "MESH" and not is_helper(o)]:   # weather: grime, sun-bleached streaks and old fire, as vertex colour
    for i, m in enumerate(o.data.materials):                                   # a century of sun and grit: dull, faded, no shine left
        b_ = m.node_tree.nodes["Principled BSDF"]
        if b_.inputs["Emission Strength"].default_value > 0 and o.name == "EntryFrame":
            continue
        old_name = m.name if m.name.startswith("Old ") else "Old " + m.name.lower()
        if old_name not in bpy.data.materials:
            col = b_.inputs["Base Color"].default_value
            grey = sum(col[:3]) / 3
            tone = [(c_ * .45 + grey * .55) * .85 + g_ for c_, g_ in zip(col[:3], (.020, .013, .008))]
            material(old_name, tone, b_.inputs["Metallic"].default_value * .25, .90)
        o.data.materials[i] = bpy.data.materials[old_name]
    if o.name in ("OldFittings", "OldBones", "EntryFrame"):                    # fine enough for grime to show on the big flat faces
        fine = bmesh.new()
        fine.from_mesh(o.data)
        for _ in range(4):
            big = [f for f in fine.faces if f.calc_area() > .8]
            tri = bmesh.ops.triangulate(fine, faces=big)["faces"] if big else []
            long_ = [e for e in {e for f in tri for e in f.edges} if e.calc_length() > 1.3]
            if not long_:
                break
            bmesh.ops.subdivide_edges(fine, edges=long_, cuts=1)
        if o.name == "OldFittings":                                            # the ram has taken knocks too
            for v in fine.verts:
                if v.co.y < -18.7:
                    v.co += v.co.normalized() * .22 * noise.noise(v.co * .7)
        fine.to_mesh(o.data)
        fine.free()
    at_ = o.data.color_attributes.new("Soot", "FLOAT_COLOR", "POINT")
    for v, c in zip(o.data.vertices, at_.data):
        p = v.co
        k = .60 + .60 * noise.noise(p * .33) + .40 * noise.noise(Vector((p.x * 2.4, p.y * .22, p.z * 2.4)))
        for q, e in ((Vector((3, -6, 3)), 6.5), (Vector((-3, 6, -3)), 5.0), (Vector((0, 16, 1)), 7.0), (Vector((-4, -11, 0)), 4.5)):
            t = min(1, max(0, ((p - q).length / e - .35) / .65 + .25 * noise.noise(p * .8)))
            k *= .12 + .88 * t * t * (3 - 2 * t)
        k = min(1, max(.05, k)) if o.name != "EntryFrame" else min(1, max(.4, k + .3))
        c.color = (k, k * .95, k * .90, 1)
    o.data.color_attributes.active_color = at_
ship_out(old, "derelict.glb", export_vertex_color="ACTIVE")
show_vertex_colour(old)

# ---------------------------------------------------------------- pictures
starfield()
sun = suns()
point_along(sun, (-.62, .62, -.42))
lamp("Front", "SUN", 1.6, (1, .84, .70), toward=(-.35, .90, -.15), angle=math.radians(20))
lamps = [lamp("Inside", "POINT", 700, (.55, .70, 1), (0, y, 1.2), shadow_soft_size=.6) for y in (-6, 5)]
cam = camera_and_look()
cam.data.clip_start = .05
SETS = {"beacon": beacon, "a": ear, "b": ash, "old": old}
for name, on, loc, target, lens in (("33_derelict", ("old",), (47, -40, 25), (0, -4.6, .2), 40), ("34_beacon", ("beacon",), (22.5, -30, 6.2), (0, 0, 1.5), 40),
                                    ("35_satellites", ("a", "b"), (3, -38, 7), (1.6, 0, .4), 40), ("x_entry", ("old",), (13, 1, 2.2), (0, 4, -.2), 28)):
    if name not in ONLY if ONLY else name.startswith("x_"):
        continue
    for k, top in SETS.items():
        for o in top.children_recursive:
            o.hide_render = is_helper(o) or k not in on
    for o in lamps:
        o.hide_render = "old" not in on
    ear.location, ash.location = ((-6, 0, 0), (10.5, -2, 0)) if name == "35_satellites" else ((0, 0, 0), (0, 0, 0))
    ear.rotation_euler, ash.rotation_euler = (.1, .15, .9), (-.25, .1, .3)
    scene.frame_set(13)
    cam.data.lens = lens
    aim(cam, loc, target)
    shoot(OUT, name)
