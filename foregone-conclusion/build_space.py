"""Builds what the Provident Mandate leaves in space: a beacon, two satellites and an old derelict.

Run:  python ..\\tools\\run_blender.py build_space.py   optional: --only 34_beacon (or none)  --out DIR  --draft
Writes space/beacon.glb, satellite_a.glb, satellite_b.glb, derelict.glb and renders 33 to 35. Metres, origin at the middle.
beacon       Standing Instruction, 16 m: two lacquered halves parted round a light. Clip Beacon_Pulse (loop), Interact_01 at its reading desk.
satellite_a  Attentive, 18 m: a listener that counts whoever passes. Clip Horn_Sweep (loop).
satellite_b  Allotment, 9 m: a drum of sealed supply canisters, dropped to whoever is on the list. Clip Drum_Index (loop).
derelict     First Provision, 45 m: a seed ship sent ahead long before the borders reached here. Its nursery is empty and every
             shell was opened from the inside. Entry_01 is the open port hatch; float aft past the shells and out of the torn stern.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import *  # noqa: E402,F403
from mathutils import noise  # noqa: E402

ONLY, OUT = options(sys.argv)
scene = start()
os.makedirs(os.path.join(HERE, "space"), exist_ok=True)
UP = frame((0, 0, 0), Z, Y)
RZ = lambda a: Matrix.Rotation(a, 4, "Z")
r_ = random.Random(19)


def wing(bm, m, prof, a0, a1, th, mats, seg=10, flat=1.0, wob=None):
    """Part of a shell of revolution, with thickness. prof is (radius, height) along local Z; flat squashes local Y."""
    def pt(r, z, a, inn):
        k = r - (th if inn else 0) + (wob(a, z) if wob else 0)
        return m @ Vector((k * math.cos(a), k * math.sin(a) * flat, z))
    g = [[[bm.verts.new(pt(r, z, a0 + (a1 - a0) * j / seg, inn)) for j in range(seg + 1)] for r, z in prof] for inn in (0, 1)]
    made = []

    def fc(vs, mt, sm):
        f = bm.faces.new(vs)
        f.material_index, f.smooth = mt, sm
        made.append(f)
    n = len(prof) - 1
    for i in range(n):
        for j in range(seg):
            fc((g[0][i][j], g[0][i][j + 1], g[0][i + 1][j + 1], g[0][i + 1][j]), mats[i % len(mats)], True)
            fc((g[1][i][j], g[1][i + 1][j], g[1][i + 1][j + 1], g[1][i][j + 1]), GRAPH, True)
        for j in (0, seg):
            fc((g[0][i][j], g[0][i + 1][j], g[1][i + 1][j], g[1][i][j]), STEEL, False)
    for j in range(seg):
        for i in (0, n):
            fc((g[0][i][j], g[1][i][j], g[1][i][j + 1], g[0][i][j + 1]), STEEL, False)
    bmesh.ops.recalc_face_normals(bm, faces=made)


def out(top, filename, **extra):
    unwrap([o for o in top.children_recursive if o.type == "MESH"])
    export(top, os.path.join("space", filename), **extra)
    co = [o.matrix_world @ Vector(c) for o in top.children_recursive if o.type == "MESH" and not is_helper(o) for c in o.bound_box]
    print("SPACE", filename, "triangles", tri_count(top), "dims", [round(max(p[i] for p in co) - min(p[i] for p in co), 1) for i in range(3)])


# ---------------------------------------------------------------- Standing Instruction
beacon = empty("Beacon", 3)
bm = bmesh.new()
turned(bm, UP, [(.5, -7.6), (1.5, -6.8), (1.7, -5.2), (1.35, -4.6), (1.35, -3.2), (.62, -2.6), (.62, 3.6), (1.1, 4.2), (1.1, 5.0), (.35, 5.8), (.12, 6.0), (.12, 8.3)],
       [SLATE, GRAPH, SLATE, STEEL, SLATE, GRAPH, SLATE, STEEL, GRAPH, STEEL, STEEL], 16)
PROF = [(1.0, -5.6), (1.9, -4.4), (2.45, -2.4), (2.6, 0), (2.45, 2.2), (1.95, 4.0), (1.2, 5.3)]
for k in range(2):
    wing(bm, RZ((k + .5) * math.pi), PROF, math.radians(33), math.radians(147), .16, (INDIGO, SHELL, SHELL, SHELL, SHELL, VIOLET), 14)
    for z in (-3.6, 3.4):                                                      # yokes from the spine to each half
        for a in (55, 125):
            d = Vector((math.cos(math.radians(a) + (k + .5) * math.pi), math.sin(math.radians(a) + (k + .5) * math.pi), 0))
            rod(bm, d * .6 + Z * z, d * 1.95 + Z * z, .13, STEEL, 10)
    m = RZ((k + .5) * math.pi)
    for i in range(12):                                                        # the count of twelve, in pale marks on the edge
        plate(bm, m @ frame((2.42 * math.cos(math.radians(33)), 2.42 * math.sin(math.radians(33)), -1.65 + i * .3), (math.sin(math.radians(33)), -math.cos(math.radians(33)), 0), Z), 0, 0, .10, .16, .05, PALE, .02, base=0)
marks = []
for k in range(4):
    rcs(bm, RZ(k * math.pi / 2 + math.pi / 4) @ frame((1.50, 0, -6.0), X, Z), 0, 0, .34, marks)
desk = frame((0, -1.37, -4.0), -Y, Z)                                          # a ledge, a desk with a slot, two grab rails
plate(bm, desk, 0, -.55, 2.0, .16, 1.15, SLATE, .04, base=-.2)
plate(bm, desk @ Matrix.Rotation(math.radians(-18), 4, "X"), 0, .42, .95, .70, .30, GRAPH, .06, base=-.3)
plate(bm, desk @ Matrix.Rotation(math.radians(-18), 4, "X"), 0, .52, .60, .20, .325, CORE, .02, base=.2)
plate(bm, desk @ Matrix.Rotation(math.radians(-18), 4, "X"), 0, .24, .50, .05, .325, PALE, .01, base=.2)
for s in (-1, 1):
    rail(bm, desk, s * .78, .25, 1.1, True)
finish(bm, "BeaconBody", beacon)
nozzle_empties("RCS", marks, beacon, .5)
rings = []
for i in range(5):                                                             # rings of light that climb the spine
    bm = bmesh.new()
    turned(bm, UP, [(.66, -.22), (.98, -.14), (.98, .14), (.66, .22)], CORE, 20)
    o = finish(bm, f"BeaconRing_{i + 1}", beacon)
    o.location = (0, 0, -1.6 + i * 1.05)
    rings.append(o)
for s in (1, -1):
    bm = bmesh.new()
    turned(bm, frame((0, 0, 0), Z, Y), [(.10, 0), (.10, .16), (.05, .2)], RED if s > 0 else GREEN, 10)
    o = finish(bm, "RunningLight_Port" if s > 0 else "RunningLight_Starboard", beacon)
    o.location = (s * 1.75, 0, -5.2)
empty("Interact_01", .5, beacon, (0, -3.0, -3.6))
helper_hull("Collision_Beacon", [[Vector((r * math.cos(a * math.pi / 4), r * math.sin(a * math.pi / 4), z)) for a in range(8)] for r, z in ((1.6, -7.6), (2.7, -3), (2.7, 3), (.6, 8.3))], beacon)
for i, o in enumerate(rings):
    at = [(1, .55), (61, .55)]
    p = 1 + i * 7
    key(o, "scale", [(1, (1, 1, .55)), (max(2, p), (1, 1, .55)), (p + 6, (1.12, 1.12, 1.9)), (p + 16, (1, 1, .55)), (61, (1, 1, .55))])
    to_track(o, "Beacon_Pulse")
print("CONTROL")
control_check(marks, "beacon")
out(beacon, "beacon.glb")

# ---------------------------------------------------------------- Attentive
ear = empty("SatelliteA", 3)
bm = bmesh.new()
FB = frame((0, 0, 0), Y, Z)
turned(bm, FB, [(.4, -4.4), (.9, -4.0), (1.15, -2.6), (1.15, 1.6), (.8, 2.2), (.4, 2.4)], [SLATE, GRAPH, SLATE, GRAPH, STEEL], 14, caps=(STEEL, STEEL))
for k in range(2):
    wing(bm, FB @ RZ(k * math.pi + math.pi / 2), [(1.15, -3.8), (1.42, -2.6), (1.5, -.8), (1.42, .9), (1.2, 1.8)], math.radians(22), math.radians(158), .10, (SHELL, INDIGO, VIOLET, SHELL), 12)
for z in (.32, -.32):                                                          # trussed boom aft with counting rods, each a different length
    for x in (.32, -.32):
        rod(bm, (x, 2.2, z), (x * .5, 10.4, z * .5), .055, STEEL, 8)
for i in range(8):
    y = 2.6 + i * 1.05
    k = 1 - .5 * i / 7.8
    p = [Vector((sx * .32 * k, y, sz * .32 * k)) for sx, sz in ((1, 1), (-1, 1), (-1, -1), (1, -1))]
    for a, b in zip(p, p[1:] + p[:1]):
        rod(bm, a, b, .035, SLATE, 6)
    L = 2.9 - i * .28
    if i % 2 == 0:
        rod(bm, (-L, y, 0), (L, y, 0), .045, PALE, 8)
        for s in (-1, 1):
            turned(bm, frame((s * L, y, 0), (s, 0, 0), Z), [(.10, -.12), (.10, .04), (.04, .12)], VIOLET, 10)
    else:
        rod(bm, (0, y, -L), (0, y, L), .045, PALE, 8)
        for s in (-1, 1):
            turned(bm, frame((0, y, s * L), (0, 0, s), Y), [(.10, -.12), (.10, .04), (.04, .12)], VIOLET, 10)
turned(bm, frame((0, 10.2, 0), Y, Z), [(.30, 0), (.38, .2), (.38, .8), (.2, 1.0)], [SLATE, GRAPH, STEEL], 12)
marks = []
for k in range(4):
    rcs(bm, FB @ RZ(k * math.pi / 2 + math.pi / 4) @ frame((1.02, 0, -3.5), X, Z), 0, 0, .28, marks)
vent(bm, frame((0, -.6, -1.14), -Z, Y), 0, 0, 1.0, 2.0, True)
hatch(bm, frame((0, -.6, 1.14), Z, Y) @ Matrix.Scale(.6, 4), 0, 0)
for i in range(6):
    plate(bm, frame((0, -4.42, 0), -Y, Z) @ RZ(i * math.pi / 3), .24, 0, .12, .10, .05, CORE if i < 4 else SOOT, .01, base=-.02)
finish(bm, "EarBody", ear)
nozzle_empties("RCS", marks, ear, .4)
bm = bmesh.new()                                                               # one deep horn on a yoke: solid metal throat, no dish of panels
turned(bm, frame((0, 0, 0), -Y, Z), [(.24, .1), (.30, .7), (.62, 1.5), (1.25, 2.4), (1.40, 2.45), (1.33, 2.55), (1.12, 2.4), (.50, 1.45), (.16, .7)], [SLATE, GRAPH, SHELL, STEEL, STEEL, SLATE, GRAPH, SOOT], 24, smooth=False, caps=(STEEL, CORE))
turned(bm, frame((0, 0, 0), X, Z), [(.26, -.5), (.26, .5)], STEEL, 14, caps=(SLATE, SLATE))
for s in (-1, 1):
    skin(bm, [[Vector((s * x, y, z)) for y, z in ((-.22, .2), (.22, .2), (.3, -1.6), (-.3, -1.6))] for x in (.50, .62)], GRAPH)
block(bm, (-.62, .62), (-.32, .32), (-1.75, -1.5), SLATE, .05)
horn = finish(bm, "EarHorn", ear)
horn.location = (0, -2.4, 3.02)
bm = bmesh.new()
turned(bm, frame((0, -2.4, 1.0), Z, Y), [(.42, 0), (.42, .30), (.34, .34)], STEEL, 16)
finish(bm, "EarBearing", ear)
helper_box("Collision_Ear", (-1.6, 1.6), (-4.6, 2.4), (-1.6, 1.6), ear)
helper_box("Collision_Boom", (-.5, .5), (2.4, 11.2), (-.5, .5), ear)
helper_box("Collision_Horn", (-1.5, 1.5), (-5, -1), (1.6, 4.5), ear)
q = math.radians
key(horn, "rotation_euler", [(1, (0, 0, 0)), (60, (0, 0, q(70))), (75, (0, 0, q(70))), (180, (0, 0, q(-70))), (195, (0, 0, q(-70))), (240, (0, 0, 0))])
to_track(horn, "Horn_Sweep")
control_check(marks, "satellite_a")
out(ear, "satellite_a.glb")

# ---------------------------------------------------------------- Allotment
sup_ = empty("SatelliteB", 3)
bm = bmesh.new()
turned(bm, UP, [(.6, -2.6), (1.3, -2.2), (1.3, -1.9), (.7, -1.7), (.7, 1.9), (1.9, 2.1), (2.2, 2.7), (1.9, 3.5), (.9, 3.9)], [GRAPH, STEEL, SLATE, SLATE, STEEL, GRAPH, SLATE, GRAPH], 20, caps=(SOOT, STEEL))
for k in range(2):                                                             # case halves hooded over the drum
    wing(bm, RZ(k * math.pi), [(2.0, 3.6), (2.75, 3.0), (3.1, 2.1), (3.2, 1.0), (3.15, .1)], q(16), q(164), .13, (INDIGO, SHELL, SHELL, VIOLET), 14)
    for a in (50, 130):
        d = Vector((math.cos(q(a) + k * math.pi), math.sin(q(a) + k * math.pi), 0))
        rod(bm, d * 1.9 + Z * 3.0, d * 2.7 + Z * 2.8, .10, STEEL, 8)
for k in range(3):                                                             # legs down to the drop ring
    d = RZ(k * 2 * math.pi / 3 + .5) @ X
    rod(bm, d * 1.0 - Z * 2.1, d * 1.7 - Z * 4.0, .11, STEEL, 10)
turned(bm, UP, [(1.55, -4.2), (1.95, -4.2), (1.95, -3.9), (1.55, -3.9), (1.55, -4.2)], SLATE, 24)
for k in range(8):
    plate(bm, RZ(k * math.pi / 4) @ frame((1.95, 0, -4.05), X, Z), 0, 0, .5, .12, .04, CORE, .01, base=-.01)
marks = []
for k in range(4):
    rcs(bm, RZ(k * math.pi / 2) @ frame((2.12, 0, 2.7), X, Z) @ Matrix.Translation((0, 0, 1.05)), 0, 0, .30, marks)
    d = RZ(k * math.pi / 2) @ X
    rod(bm, d * 2.0 + Z * 2.7, d * 3.2 + Z * 2.7, .12, STEEL, 8)
turned(bm, UP, [(.10, 3.8), (.10, 4.9), (.16, 4.95), (.16, 5.1)], STEEL, 10)
finish(bm, "AllotmentFrame", sup_)
nozzle_empties("RCS", marks, sup_, .4)
bm = bmesh.new()
turned(bm, UP, [(.75, -1.45), (1.1, -1.45), (1.1, -1.2), (.95, -1.2), (.95, 1.4), (1.1, 1.4), (1.1, 1.65), (.75, 1.65), (.75, -1.45)], [STEEL, STEEL, STEEL, GRAPH, STEEL, STEEL, STEEL, SOOT], 24)
for k in range(9):                                                             # nine canisters; one place is empty, somebody was on the list
    m = RZ(k * 2 * math.pi / 9)
    f = m @ frame((1.72, 0, 0), Z, Y)
    for z in (-1.0, 1.1):
        turned(bm, f, [(.60, z - .1), (.60, z + .1), (.52, z + .1), (.52, z - .1), (.60, z - .1)], STEEL, 14)
        rod(bm, m @ Vector((1.0, 0, z)), m @ Vector((1.2, 0, z)), .09, STEEL, 8)
    if k == 2:
        continue
    turned(bm, f, [(.20, -1.75), (.46, -1.5), (.50, -1.2), (.50, 1.3), (.42, 1.6), (.2, 1.75)], [SLATE, VIOLET, SHELL if k % 2 else INDIGO, VIOLET, SLATE], 14, caps=(STEEL, STEEL))
    plate(bm, m @ frame((2.21, 0, .1), X, Z), 0, 0, .30, .9, .04, PALE, .02, base=-.02)
    plate(bm, m @ frame((2.21, 0, -.62), X, Z), 0, 0, .20, .10, .05, CORE, .01, base=-.02)
drum = finish(bm, "AllotmentDrum", sup_)
helper_hull("Collision_Allotment", [[Vector((r * math.cos(a * math.pi / 4), r * math.sin(a * math.pi / 4), z)) for a in range(8)] for r, z in ((2.0, -4.2), (2.4, -1.8), (3.3, .1), (3.3, 2.2), (1.2, 4))], sup_)
step = 2 * math.pi / 9
key(drum, "rotation_euler", [(1, (0, 0, 0)), (40, (0, 0, 0)), (90, (0, 0, step)), (120, (0, 0, step))])
to_track(drum, "Drum_Index")
control_check(marks, "satellite_b")
out(sup_, "satellite_b.glb")

# ---------------------------------------------------------------- First Provision
old = empty("Derelict", 6)
STN = [(-22, 1.5, 1.3), (-18, 3.0, 2.3), (-8, 4.2, 3.1), (6, 4.6, 3.3), (16, 4.0, 3.0), (22, 3.2, 2.6)]
SIDES = 10


def ring(y, k=1.0):
    j = max(0, min(len(STN) - 2, sum(1 for s in STN if s[0] <= y) - 1))
    a, b = STN[j], STN[j + 1]
    t = min(1, max(0, (y - a[0]) / (b[0] - a[0])))
    w, h = a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t
    e = .72
    return [Vector((math.copysign(abs(math.cos(q)) ** e, math.cos(q)) * w * k, y, math.copysign(abs(math.sin(q)) ** e, math.sin(q)) * h * k)) for q in (2 * math.pi * (i + .5) / SIDES for i in range(SIDES))]


YS = [-18 + i * 2.8 for i in range(14)]
DOORY = YS[6] + 1.4
GONE = {(12, k) for k in range(SIDES)} - {(12, 6), (12, 7)} | {(11, 1), (11, 2), (11, 3), (11, 9), (10, 2), (10, 3), (4, 3), (4, 4), (3, 3), (3, 4), (5, 4), (2, 6), (8, 6), (8, 7), (9, 6)}
DOOR = {(6, SIDES - 1)}                                                        # the port panel whose hatch stands open
bm = bmesh.new()


def panel(c0, c1, bent, n_=3, mt=GRAPH):
    """Slab from four outer and four inner corners, dented, one side peeled where it meets a hole."""
    away = (c0[0] + c0[2]) / 2
    away = Vector((away.x, 0, away.z)).normalized()
    g = []
    for face in (c1, c0):
        rows = []
        for u in range(n_ + 1):
            line = []
            for v in range(n_ + 1):
                p = face[0].lerp(face[1], v / n_).lerp(face[3].lerp(face[2], v / n_), u / n_)
                line.append(bm.verts.new(p + away * (.10 * noise.noise(p * .6) + .05 * noise.noise(p * 2.3) + bent[0] * (abs(bent[1] - u / n_)) ** 2)))
            rows.append(line)
        g.append(rows)
    lo, hi = g
    fs = []
    for u in range(n_):
        for v in range(n_):
            fs += [bm.faces.new((hi[u][v], hi[u][v + 1], hi[u + 1][v + 1], hi[u + 1][v])), bm.faces.new((lo[u][v], lo[u + 1][v], lo[u + 1][v + 1], lo[u][v + 1]))]
    rim = [(0, v) for v in range(n_)] + [(u, n_) for u in range(n_)] + [(n_, v) for v in range(n_, 0, -1)] + [(u, 0) for u in range(n_, 0, -1)]
    for (u0, v0), (u1, v1) in zip(rim, rim[1:] + rim[:1]):
        fs.append(bm.faces.new((hi[u0][v0], lo[u0][v0], lo[u1][v1], hi[u1][v1])))
    for f in fs:
        f.material_index = mt
    bmesh.ops.recalc_face_normals(bm, faces=fs)


for i, (a, b) in enumerate(zip(YS, YS[1:])):
    o0, o1, n0, n1 = ring(a + .04), ring(b - .04), ring(a + .04, .94), ring(b - .04, .94)
    for k in range(SIDES):
        if (i, k) in GONE | DOOR:
            continue
        j = (k + 1) % SIDES
        by = any((i + d, k + e) in GONE for d in (-1, 0, 1) for e in (-1, 0, 1))
        bent = (r_.uniform(.2, .8), float((i + 1, k) not in GONE)) if by and r_.random() < .55 else (0, 0)
        panel([o0[k], o0[j], o1[j], o1[k]], [n0[k], n0[j], n1[j], n1[k]], bent, mt=r_.choice((GRAPH, SLATE, SLATE, GRAPH, STEEL)))
finish(bm, "OldKeel", old)
bm = bmesh.new()                                                               # the wing cases: fewer and thicker plates than today's; the port one is half gone
FA = frame((0, 0, 0), Y, Z)                                                    # local X is ship X mirrored: a runs over the back
cprof = [(1.4, -21.5), (3.4, -18), (4.7, -13), (5.5, -6), (5.8, 2), (5.6, 9), (5.0, 15), (4.2, 20)]
wob = lambda a, z: .14 * noise.noise(Vector((a * 2.5, z * .3, 4))) + .05 * noise.noise(Vector((a * 9, z, 1)))
for s, cut in ((1, ((0, 7),)), (-1, ((0, 2), (4, 7)))):
    for lo_, hi_ in cut:
        for a, b, mt, lift in ((8, 46, SHELL, .16), (44, 84, INDIGO, 0)):
            if (s, lo_, a) == (-1, 4, 44) or (s, a) == (1, 44):
                rows = cprof[lo_:hi_ + 1] if s < 0 else cprof[:4]
            else:
                rows = cprof[lo_:hi_ + 1]
            t0, t1 = (q(90 + a), q(90 + b)) if s > 0 else (q(90 - a), q(90 - b))
            wing(bm, FA @ Matrix.Scale(1, 4), [(r + lift, y) for r, y in rows], t0, t1, .22, (mt, mt, VIOLET if mt == INDIGO else SHELL), 7, .74, wob)
finish(bm, "OldCases", old)
bm = bmesh.new()                                                               # bent frames, stringers, decks, and the nursery down both sides
for i, y in enumerate(YS):
    o, n = ring(y, .945), ring(y, .84)
    for k in range(SIDES):
        if i >= 12 and k in (1, 2, 3, 9):
            continue
        j = (k + 1) % SIDES
        skin(bm, [[p + Y * d for p in (n[k], n[j], o[j], o[k])] for d in (-.13, .13)], STEEL if i % 3 == 0 else SLATE)
for k in range(0, SIDES, 2):
    p = [ring(y, .88)[k] for y in YS]
    for i, (a, b) in enumerate(zip(p, p[1:])):
        if (i, k) not in GONE:
            rod(bm, a, b, .10, STEEL, 6)
for s in (-1, 1):                                                              # braces hold the cases to the keel
    for y in (-15.2, -9.6, -1.2, 7.2, 12.8):
        p = ring(y, .97)[2 if s < 0 else 1]
        rod(bm, p, Vector((p.x * 1.02, y, p.z * 1.10 + .1)), .16, STEEL, 8)
FLO = -1.55
for i in range(12):
    y0, y1 = YS[i] + .05, YS[i + 1] - .05
    for s in (-1, 1):
        if (i, s) in ((8, -1), (11, 1), (10, 1)):
            continue
        w = min(abs(p.x) for p in (ring(y0, .82)[7], ring(y1, .82)[7], ring(y0, .82)[5], ring(y1, .82)[5])) + .4
        block(bm, (s * .04, s * w), (y0, y1), (FLO - .14, FLO), SLATE if i % 2 else GRAPH, .02)
SHELLS = [(s, y) for y in (-13.2, -10.4, -7.6, -4.8, 2.6, 5.4, 8.2, 11.0) for s in (-1, 1)]
for n, (s, y) in enumerate(SHELLS):                                            # each nursery shell stands with its lid folded back, opened from inside
    x = s * (2.35 if abs(y) < 9 else 2.0)
    m = frame((x, y, FLO), Z, Y) @ RZ(q(0 if s < 0 else 180))
    turned(bm, m, [(.55, 0), (.62, .10), (.50, .22)], STEEL, 14)
    wing(bm, m, [(.45, .2), (.62, .5), (.68, 1.1), (.60, 1.7), (.36, 2.1)], q(75), q(285), .06, (VIOLET, INDIGO, SHELL, SHELL), 9)
    turn = r_.uniform(55, 95)
    lid = m @ Matrix.Translation((.10, .66, 0)) @ RZ(q(turn)) @ Matrix.Translation((-.10, -.66, 0))
    wing(bm, lid, [(.45, .24), (.62, .5), (.68, 1.1), (.60, 1.7), (.36, 2.05)], q(-72), q(72), .05, (INDIGO, SHELL, INDIGO, SHELL), 7)
    plate(bm, m @ frame((-.48, 0, 1.2), X, Z), 0, 0, .34, .9, .06, SOOT, .02, base=0)
    if n == 11:
        plate(bm, m @ frame((-.40, 0, 1.2), X, Z), 0, .2, .16, .05, .05, CORE, .005, base=0)
for s, z, mt, rad in ((-1, 1.75, VIOLET, .10), (-1, 2.0, STEEL, .07), (1, 1.8, STEEL, .11), (1, -2.1, VIOLET, .15)):
    for a, b in ((-13, -3.0), (-1.4, 7.4), (9.4, 16.2)):
        rod(bm, (s * 1.7, a, z), (s * 1.75, b, z - .08), rad, mt, 8)
f = frame((0, YS[1], 0), Y, Z)                                                 # forward bulkhead with an open doorway
for u, v, w, h in ((-1.55, .2, 1.7, 3.4), (1.55, .2, 1.7, 3.4), (0, 1.35, 1.4, .8)):
    plate(bm, f, u, v, w, h, .10, SLATE, .04)
for k in range(24):                                                            # cables torn loose at the holes
    i, a = r_.choice(sorted(GONE))
    p = ring(YS[i] + r_.uniform(.2, 2.4), .86)[a]
    d = Vector((p.x, 0, p.z)).normalized()
    for _ in range(4):
        e = p + d * r_.uniform(.25, .55) + Vector((r_.uniform(-.25, .25), r_.uniform(-.4, .5), r_.uniform(-.3, .2)))
        rod(bm, p, e, .035, SOOT if k % 3 else VIOLET, 5)
        p = e
rib = ring(YS[12], .9)                                                         # the stern broke here: decks and frames bitten off at different lengths
for k in range(26):
    a = r_.uniform(0, 2 * math.pi)
    p = Vector((math.cos(a) * 3.2 * r_.uniform(.75, 1), YS[12] - 1.0, math.sin(a) * 2.6 * r_.uniform(.75, 1)))
    if abs(p.x) < 1.1 and p.z < 1.4 and p.z > -1.7:
        continue
    rod(bm, p, p + Vector((r_.uniform(-.3, .3), r_.uniform(1.6, 4.6), r_.uniform(-.3, .3))), r_.uniform(.05, .13), r_.choice((STEEL, SOOT, VIOLET, SLATE)), 6)
finish(bm, "OldBones", old)
bm = bmesh.new()                                                               # bow: blunt wedge with a pilot's slit; two stub drive pods, one torn off its strut
lp = lambda w, z0, z1, y: [Vector((x, y, z)) for x, z in ((-w, z0 + .5), (-w + .5, z0), (w - .5, z0), (w, z0 + .5), (w, z1 - .6), (w - .6, z1), (-w + .6, z1), (-w, z1 - .6))]
skin(bm, [lp(1.2, -.9, .7, -24.6), lp(2.2, -1.6, 1.5, -22.0), lp(2.9, -2.1, 2.1, -17.9)], [SLATE, GRAPH])
b = frame((0, -22.6, 1.32), (0, -.42, .91), (0, .91, .42))
plate(bm, b, 0, 0, 2.6, .9, .30, GRAPH, .1)
for u in (-.8, 0, .8):
    plate(bm, b, u, 0, .62, .34, .33, SOOT, .03, base=0)
for s in (-1, 1):
    m = frame((s * 5.6, 12.4, -1.6), Y, Z) @ (Matrix.Rotation(.22, 4, "X") if s > 0 else Matrix())
    turned(bm, m, [(.7, -3.2), (1.15, -2.4), (1.25, 1.6), (.95, 2.2), (1.3, 3.8), (1.14, 3.8), (.6, 2.0)], [SLATE, GRAPH, STEEL, SLATE, STEEL, SOOT], 14, caps=(STEEL, SOOT))
    for y in (11.0, 13.6):
        rod(bm, (s * 3.7, y, -1.0), (s * 4.7, y, -1.5), .22, STEEL, 8)
turned(bm, frame((-1.4, -6, 3.9), Z, Y), [(.35, -.6), (.35, .5), (.07, .6), (.07, 3.4)], STEEL, 8)
finish(bm, "OldFittings", old)
bm = bmesh.new()                                                               # the port hatch: frame, door standing open, one lamp still answering
X0 = ring(DOORY)[0].x
m = frame((X0, DOORY, 0), X, Z)
for u, v, w, h in ((-1.22, -.05, .32, 3.2), (1.22, -.05, .32, 3.2), (0, 1.5, 2.76, .32), (0, -1.66, 2.76, .32)):
    plate(bm, m, u, v, w, h, .20, STEEL, .06, base=-.42)
plate(bm, m, -1.22, .9, .10, .5, .26, CORE, .02, base=0)
hd = m @ Matrix.Translation((1.30, 0, .22)) @ Matrix.Rotation(q(108), 4, "Y") @ Matrix.Translation((-1.0, 0, 0))
plate(bm, hd, 0, -.05, 1.9, 2.8, .16, SLATE, .06, base=0)
plate(bm, hd, 0, -.05, 1.3, 2.1, .24, INDIGO, .06, base=.06)
rail(bm, m, -1.75, 0, 2.0, True)
finish(bm, "EntryFrame", old)
empty("Entry_01", 2, old, (X0 + 1.2, DOORY, 0), (0, 0, math.pi / 2))
empty("Interact_01", .5, old, (1.2, SHELLS[11][1], FLO + 1.2), (0, 0, math.pi / 2))
for i, (a, b) in enumerate(((-18, DOORY - 1.1), (DOORY + 1.1, YS[12]))):
    w, h = max(p.x for p in ring((a + b) / 2)), max(p.z for p in ring((a + b) / 2))
    for tag, xs, zs in (("L", (w * .86, w), (-h, h)), ("R", (-w, -w * .86), (-h, h)), ("T", (-w, w), (h * .84, h)), ("B", (-w, w), (-h, FLO))):
        helper_box(f"Collision_Hull_{i + 1}{tag}", xs, (a, b), zs, old)
for tag, xs, zs in (("R", (-4.5, -3.9), (-3.2, 3.2)), ("T", (-4.5, 4.5), (2.7, 3.2)), ("B", (-4.5, 4.5), (-3.2, FLO)), ("Lintel", (3.9, 4.6), (1.45, 3.2))):
    helper_box(f"Collision_Door_{tag}", xs, (DOORY - 1.1, DOORY + 1.1), zs, old)
helper_hull("Collision_Bow", [lp(1.2, -.9, .7, -24.6), lp(2.9, -2.1, 2.1, -18)], old)
for s, t in ((1, "L"), (-1, "R")):
    helper_box(f"Collision_Pod{t}", (s * 4.3, s * 6.9), (9, 16.4), (-3, -.2), old)
bpy.context.view_layer.update()
probe = [helper_box("tmp", xs, ys, zs, None) for xs, ys, zs in (((-.42, X0 + 1.2), (DOORY - .42, DOORY + .42), (-1.22, .85)), ((-.42, .42), (-14.6, 21), (-1.42, .85)))]
bpy.context.view_layer.update()
solid = trees([o for o in old.children if o.type == "MESH" and not is_helper(o)])
for lab, o in zip(("hatch to aisle", "aisle, bow door to torn stern"), probe):
    print("ENTRY CHECK", lab, clashes(trees([o]), solid) or "clear")
    bpy.data.objects.remove(o)
for o in [o for o in old.children if o.type == "MESH" and not is_helper(o)]:   # long exposure: dull, faded, dusty
    for i, m in enumerate(o.data.materials):
        b_ = m.node_tree.nodes["Principled BSDF"]
        if b_.inputs["Emission Strength"].default_value > 0:
            continue
        name = "Old " + m.name.lower()
        if name not in bpy.data.materials:
            c = b_.inputs["Base Color"].default_value
            g = sum(c[:3]) / 3
            lift_ = .016 if m in (MATS[SHELL], MATS[INDIGO], MATS[VIOLET]) else .0
            material(name, [(v * .8 + g * .2) * 1.5 + lift_ * w for v, w in zip(c[:3], ((.8, .9, 1.7) if m is not MATS[VIOLET] else (1.5, .7, 1.8)))], b_.inputs["Metallic"].default_value * .4, .78)
        o.data.materials[i] = bpy.data.materials[name]
    if o.name in ("OldFittings", "EntryFrame"):
        fine = bmesh.new()
        fine.from_mesh(o.data)
        for _ in range(3):
            big = [f for f in fine.faces if f.calc_area() > 1.0]
            tri = bmesh.ops.triangulate(fine, faces=big)["faces"] if big else []
            es = [e for e in {e for f in tri for e in f.edges} if e.calc_length() > 1.4]
            if not es:
                break
            bmesh.ops.subdivide_edges(fine, edges=es, cuts=1)
        fine.to_mesh(o.data)
        fine.free()
    at_ = o.data.color_attributes.new("Soot", "FLOAT_COLOR", "POINT")
    for v, c in zip(o.data.vertices, at_.data):
        p = v.co
        k = .74 + .42 * noise.noise(p * .35) + .26 * noise.noise(Vector((p.x * 2.2, p.y * .25, p.z * 2.2)))
        for s_, e in ((Vector((0, 17.5, 0)), 8.5), (Vector((-4, -5, 1)), 5.0), (Vector((-3, 5.5, -3)), 4.0)):      # soot, darkest at the breaks and fading outward
            t = min(1, max(0, ((p - s_).length / e - .35) / .65 + .22 * noise.noise(p * .8)))
            k *= .15 + .85 * t * t * (3 - 2 * t)
        k = min(1, max(.07, k)) if o.name != "EntryFrame" else min(1, max(.5, k + .3))
        c.color = (k, k * .97, k * .93, 1)
    o.data.color_attributes.active_color = at_
out(old, "derelict.glb", export_vertex_color="ACTIVE")
show_vertex_colour(old)

# ---------------------------------------------------------------- pictures
starfield()
suns()
scene.eevee.shadow_resolution_scale = .5
extra = [lamp("Inside", "POINT", 420, (.86, .88, 1), (0, y, 1.2), shadow_soft_size=.6) for y in (-10, -2, 6, 12)] + [lamp("Front", "SUN", 1.3, (1, .90, .78), toward=(-.45, .85, -.25), angle=q(20))]
cam = camera_and_look()
cam.data.clip_start = .05
SETS = {"beacon": beacon, "a": ear, "b": sup_, "old": old}
for name, on, loc, target, lens in (("33_derelict", ("old",), (38, -34, 17), (0, -3.0, .2), 34), ("34_beacon", ("beacon",), (9, -30, 4.5), (0, 0, .4), 35),
                                    ("35_satellites", ("a", "b"), (4, -34, 7), (1.2, 0, .2), 42), ("x_entry", ("old",), (13.5, -5.5, 2.4), (1, DOORY, 0), 30),
                                    ("x_aisle", ("old",), (0, -14, .55), (0, 6, -.2), 20), ("x_stern", ("old",), (19, 37, 9), (0, 12, 0), 38)):
    if (name not in ONLY) if ONLY else (name.startswith("x_") and "--draft" not in sys.argv):
        continue
    for k, top in SETS.items():
        for o in top.children_recursive:
            o.hide_render = is_helper(o) or k not in on
    for o in extra:
        o.hide_render = "old" not in on
    ear.location, sup_.location = ((-6.5, 0, 0), (8.5, -1, 0)) if name == "35_satellites" else ((0, 0, 0), (0, 0, 0))
    ear.rotation_euler, sup_.rotation_euler = (.12, .15, -.95), (-.22, .12, .3)
    scene.frame_set(18)
    cam.data.lens = lens
    aim(cam, loc, target)
    shoot(OUT, name)
