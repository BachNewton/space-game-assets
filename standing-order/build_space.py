"""Builds what the Directorate leaves in open space: an old derelict, a beacon and two satellites.

Run:  python ../tools/run_blender.py build_space.py [--draft]

Writes space/derelict.glb, beacon.glb, satellite_a.glb, satellite_b.glb and renders/33 to 35. Metres, bow -Y, +Z up.
"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
exec(open(os.path.join(HERE, "build_ship.py")).read().split("# ================================================================ CAPTURE GATE")[0])
os.makedirs(os.path.join(HERE, "space"), exist_ok=True)
MATS.append(material("Old corroded plate", (.085, .072, .055), .35, .8))
RUST = len(MATS) - 1
Build.fine = .05
rng = random.Random(19)
OLD = (WORN, WORN, RUST, OLIVE, ARMOR)

# ================================================================ DERELICT: "Prior Notice", a customs cutter from two centuries back
# One gate in the bow, no bigger than a launch, on a round-shouldered hull. The Standing Order grew out of ships like her.
old = empty("PriorNotice", size=6)
sect = lambda w, h, c, y, z=0.0: [Vector((p.x, y, p.z + z)) for p in octagon(w, h, c, 0)]


def fine(r, n=(2, 1, 2, 1, 2, 1, 2, 1)):
    out = []
    for k in range(8):
        out += [r[k].lerp(r[(k + 1) % 8], j / n[k]) for j in range(n[k])]
    return out


HULL = [(5.2, 4.6, 1.6, -9), (5.6, 5.0, 1.9, -4), (5.6, 5.0, 1.9, 1), (5.6, 5.0, 1.9, 6), (5.3, 4.7, 1.9, 11), (4.4, 3.9, 1.7, 15), (3.6, 3.2, 1.4, 17.5)]
b = Build()
loops = [fine(sect(*s)) for s in HULL]
n = len(loops[0])
HOLE = {(2, 0), (2, 1), (3, 1), (1, 7), (4, 10), (5, 5)}               # plates lost over the years
for i in range(len(loops) - 1):
    for k in range(n):
        q = [loops[i][k], loops[i][(k + 1) % n], loops[i + 1][(k + 1) % n], loops[i + 1][k]]
        c = sum(q, Vector()) / 4
        out = c - Vector((0, c.y, 0))
        if (i, k) in HOLE:
            continue
        for u in range(3):                     # small overlapping plates, a few patched, a few lifting
            for v in range(2):
                at = lambda a, c: q[0].lerp(q[1], a).lerp(q[3].lerp(q[2], a), c)
                lift = out.normalized() * rng.choice((0, 0, .03, .05, .09))
                b.patch([p + lift for p in (at(v / 2, u / 3), at((v + 1) / 2, u / 3), at((v + 1) / 2, (u + 1) / 3), at(v / 2, (u + 1) / 3))], out, OLD[(i * 5 + k * 3 + (rng.random() < .3) * 2) % 5])
        inside = [p - out.normalized() * .28 for p in q]
        b.poly(inside, -out, WORN)             # hull has thickness, seen through the gaps
b.poly(loops[-1], AFT, WORN)
for i, s in enumerate(HULL[:-1]):              # ribs and decks inside
    r0, r1 = sect(s[0] - .35, s[1] - .35, s[2], s[3] + .2), sect(s[0] - .35, s[1] - .35, s[2], s[3] + .55)
    r2, r3 = sect(s[0] - .95, s[1] - .95, s[2], s[3] + .2), sect(s[0] - .95, s[1] - .95, s[2], s[3] + .55)
    for k in range(8):
        j = (k + 1) % 8
        c = (r0[k] + r1[j]) / 2
        for q, d in (([r2[k], r2[j], r3[j], r3[k]], -Vector((c.x, 0, c.z))), ([r0[k], r0[j], r2[j], r2[k]], FORE), ([r1[k], r1[j], r3[j], r3[k]], AFT)):
            b.poly(q, d, STEEL)
for z in (-2.4, .9):
    for y0, y1 in ((-8.6, -2), (-1.6, 3.4), (4.2, 11.5)):
        if (z, y0) != (.9, -1.6):
            b.box((-4.4, y0, z - .12), (4.4, y1, z), OLIVE)
for k in range(5):                             # cabins, a fallen cable run, abandoned lockers
    b.box((-4.4, -7.5 + k * 3.6, -2.4), (-1.0, -7.4 + k * 3.6, .8), ARMOR if k % 2 else WORN)
    b.box((1.2 + k % 2, -6.8 + k * 3.4, -2.4), (2.2 + k % 2, -5.9 + k * 3.4, -.5), RUST)
    b.beam((-3 + k * 1.4, -8 + k * 2, .7), (-2.6 + k * 1.3, -4 + k * 2.2, -1.8 + .3 * k), .09, .09, SHADOW)
for w, h, c, y in ((6.2, 5.6, 2.1, -4), (6.2, 5.6, 2.1, 6)):           # heavy outside frames
    r0, r1 = sect(w, h, c, y - .5), sect(w, h, c, y + .5)
    b.hull(r0, r1, Vector((0, y, 0)), STEEL, (False, False))
    for r, d in ((r0, FORE), (r1, AFT)):
        i_ = [p * .90 + Vector((0, p.y * .10, 0)) for p in r]
        for k in range(8):
            b.poly([r[k], r[(k + 1) % 8], i_[(k + 1) % 8], i_[k]], d, STEEL)
DOOR = (Vector((4.0, -7.70, -2.40)), Vector((6.6, -6.30, -.02)))                 # the crew entrance goes right through plate, lining and ribs
inside_door = lambda c, m=0: all(DOOR[0][i] - m < c[i] < DOOR[1][i] + m for i in range(3))
for i in (1, 2):
    for co in (DOOR[0][i], DOOR[1][i]):
        near = [f for f in b.bm.faces if any(v.co.x > 4 for v in f.verts) and -11 < f.calc_center_median().y < -3]
        geom = near + list({e for f in near for e in f.edges}) + list({v for f in near for v in f.verts})
        bmesh.ops.bisect_plane(b.bm, geom=geom, dist=.0005, plane_co=unit(i) * co, plane_no=unit(i))
bmesh.ops.delete(b.bm, geom=[f for f in b.bm.faces if inside_door(f.calc_center_median())], context="FACES")
y0, y1, z0, z1 = DOOR[0].y, DOOR[1].y, DOOR[0].z, DOOR[1].z
for q, n in (([(4.9, y0, z0), (5.75, y0, z0), (5.75, y0, z1), (4.9, y0, z1)], AFT), ([(4.9, y1, z0), (5.75, y1, z0), (5.75, y1, z1), (4.9, y1, z1)], FORE),
             ([(4.9, y0, z1), (5.75, y0, z1), (5.75, y1, z1), (4.9, y1, z1)], -unit(2))):      # cut edge of the hull
    b.poly([Vector(p) for p in q], n, STEEL)
b.box((4.2, y0, z0 - .14), (5.75, y1, z0), STEEL)                                 # sill joins the deck
b.done("PriorNotice_Hull", old)
b = Build()                                    # the old gate: a square hoop on four struts
G, T = 8.4, 1.5
for s in (-1, 1):
    x0 = -G + (4.6 if s > 0 else 0)            # its top beam is broken off on one side
    b.box((x0, -19, s * G), (G, -15.6, s * (G + T)), WORN, chamfer=.35)
    b.box((s * G, -19, -G - T), (s * (G + T), -15.6, G + (T if s > 0 else -3.5)), RUST if s < 0 else WORN, chamfer=.35)
    for k in range(5):
        u = (k - 2) * 3.2
        if s < 0 or u > -2:
            b.box((u - .6, -19.12, s * (G + .4)), (u + .6, -18.9, s * (G + 1.0)), OCHRE if k % 2 else SHADOW)
    for sz in (-1, 1):
        a, c = Vector((s * (G + .5), -16.4, sz * (G - (4.6 if s < 0 and sz > 0 else 0)))), Vector((s * 4.7, -8.4, sz * 4.0))
        b.beam(a, c, 1.0, 1.1, WORN)
        b.beam(a + Vector((0, 1, 0)), c + Vector((0, 1.4, -sz * 1.2)), .3, .3, STEEL)
for k in range(4):                             # snapped beam end: bare stringers
    b.beam((-3.9, -18.6 + k * .85, G + .3 + (k % 2) * .7), (-4.9 - rng.random() * 1.2, -18.5 + k * .8, G + .1 + rng.random()), .18, .18, STEEL)
b.box((-7.4, -17.9, -G - .3), (-5.6, -16.8, -G + .5), STEEL)
b.done("PriorNotice_Gate", old)
b = Build()                                    # drive: four square bells, one gone, and a single field cell ring
for sx in (-1, 1):
    for sz in (-1, 1):
        c = Vector((sx * 1.55, 17.4, sz * 1.35))
        if (sx, sz) == (1, 1):
            b.box(c - Vector((.5, .1, .5)), c + Vector((.5, .15, .5)), SHADOW)
            for k in range(3):
                b.beam(c + Vector((-.3 + k * .3, .1, 0)), c + Vector((-.4 + k * .5, .8 + k * .3, .3)), .09, .09, RUST)
            continue
        f4 = lambda h, y: [c + Vector((x * h, y, z * h)) for x, z in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        b.hull(f4(.7, 0), f4(1.2, 2.2), c + Vector((0, 1, 0)), WORN, (False, False))
        b.hull(f4(.62, .1), f4(1.1, 2.2), c + Vector((0, 40, 0)), SHADOW, (True, False))
for s in (-1, 1):                              # square field coils above and below, dark for two centuries
    for k in range(3):
        y = -2.4 + k * 4.4
        b.box((-1.7, y - 1.6, s * 4.9), (1.7, y + 1.6, s * 5.8), WORN, chamfer=.2)
        b.box((-1.2, y - 1.1, s * 5.75), (1.2, y + 1.1, s * 5.88), SHADOW)
        b.box((-.7, y - .6, s * 5.86), (.7, y + .6, s * 5.98), RUST)
    for k in range(6):                         # ribbed radiators
        b.box((s * 5.5, 7.4 + k * .75, -2.2), (s * 6.9, 7.55 + k * .75, 2.2 - (1.5 if k == 3 else 0)), RUST if k % 3 else STEEL)
b.box((-1.3, -8.4, 4.4), (1.3, -6.0, 6.2), OLIVE, chamfer=.3)                             # little wheelhouse with its shutters down
for k in range(3):
    b.box((-1.1, -8.47, 4.9 + k * .32), (1.1, -8.38, 5.12 + k * .32), WORN)
b.beam((0, -6.8, 6.1), (.6, -6.6, 10.4), .16, .16, STEEL)
b.beam((.6, -6.6, 10.4), (2.3, -6.9, 10.0), .1, .1, RUST)
b.port((-5.6, 8.4, 0), (-1, 0, 0))
b.done("PriorNotice_Machinery", old)
b = Build()                                    # the way in: an open crew hatch on the port side, its leaf hanging
EX, EY = 5.62, -7.0
b.box((EX - .5, EY - .95, -2.4), (EX + .15, EY - .7, .1), OCHRE)
b.box((EX - .5, EY + .7, -2.4), (EX + .15, EY + .95, .1), OCHRE)
b.box((EX - .5, EY - .95, -.02), (EX + .15, EY + .95, .24), OCHRE)
b.box((EX - .5, EY - .95, -2.6), (EX + .55, EY + .95, -2.4), STEEL)
b.done("PriorNotice_EntryFrame", old)
b = Build()
b.box((EX + .05, EY + .72, -2.35), (EX + .17, EY + 2.1, -.05), RUST, chamfer=.03)
b.box((EX + .16, EY + 1.2, -1.0), (EX + .2, EY + 1.6, -.6), GLASS)
leaf = b.done("PriorNotice_EntryLeaf", old, (EX + .1, EY + .72, -1.2))
leaf.rotation_euler = (math.radians(4), 0, math.radians(-38))
nozzle_marks("Entry", [(Vector((EX + .3, EY, -1.2)), Vector((1, 0, 0)))], old, 2)
empty("Port_01", old, (-6.1, 8.4, 0), 2)
hbox = lambda n, a, c, p: helper_box("Collision_" + n, a, c, p)
hbox("Derelict_Roof", (-5.6, -9, 3.6), (5.6, 17, 5.9), old)
hbox("Derelict_Keel", (-5.6, -9, -5.9), (5.6, 17, -2.4), old)
hbox("Derelict_Starboard", (-6.9, -9, -2.4), (-4.4, 17, 3.6), old)
hbox("Derelict_PortAft", (4.4, EY + .95, -2.4), (6.9, 17, 3.6), old)
hbox("Derelict_PortFore", (4.4, -9, -2.4), (5.8, EY - .95, 3.6), old)
hbox("Derelict_Stern", (-4.4, 14.5, -2.4), (4.4, 19.7, 3.6), old)
hbox("Derelict_GateFoot", (-G - T, -19, -G - T), (G + T, -15.6, -G), old)
hbox("Derelict_GatePort", (G, -19, -G), (G + T, -15.6, G + T), old)
hbox("Derelict_GateStarboard", (-G - T, -19, -G), (-G, -15.6, G - 3.5), old)

# ================================================================ BEACON: "Standing Notice", a square lantern on a square mast
beacon = empty("StandingNotice", size=3)
f4 = lambda h, z, x=0.0, y=0.0: [Vector((x + a * h, y + c * h, z)) for a, c in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
b = Build()
b.hull(f4(1.5, -6.2), f4(2.0, -5.0), Vector((0, 0, -5.6)), OLIVE)
b.hull(f4(2.0, -5.0), f4(2.0, -2.4), Vector((0, 0, -4)), ARMOR)
b.hull(f4(2.0, -2.4), f4(.9, -1.2), Vector((0, 0, -2)), ARMOR)
for h, z in ((2.12, -4.6), (2.12, -2.8)):
    b.box((-h, -h, z - .1), (h, h, z + .1), STEEL, chamfer=.05)
b.box((-.55, -.55, -1.3), (.55, .55, 3.4), STEEL)
for z in split(-.8, 3.0, .75):
    b.box((-.75, -.75, z - .09), (.75, .75, z + .09), WORN, chamfer=.05)
b.hull(f4(.7, 3.2), f4(1.9, 4.1), Vector((0, 0, 3.6)), ARMOR)
for s in (-1, 1):                              # open lantern cage
    for t in (-1, 1):
        b.box((s * 1.9, t * 1.9, 4.0), (s * 1.5, t * 1.5, 7.2), ARMOR, chamfer=.06)
b.box((-1.95, -1.95, 4.0), (1.95, 1.95, 4.3), OLIVE, chamfer=.06)
b.hull(f4(1.95, 7.1), f4(1.95, 7.5), Vector((0, 0, 7.3)), OLIVE)
b.hull(f4(1.95, 7.5), f4(.9, 8.2), Vector((0, 0, 7.6)), ARMOR)
b.beam((0, 0, 8.1), (0, 0, 9.9), .12, .12, STEEL)
for s in (-1, 1):
    for z in (8.8, 9.5):
        b.beam((-.6, 0, z), (.6, 0, z), .07, .07, STEEL)
    for k in range(6):                         # heat fins for the small reactor
        b.box((s * 1.95, -1.4 + k * .52, -4.4), (s * 2.9, -1.28 + k * .52, -3.0), PALE)
    b.box((-1.2, s * 2.0, -4.3), (1.2, s * 2.14, -3.1), OLIVE)
    for k in range(3):                         # its notice, in lit bars nobody has to read
        b.box((-.95, s * 2.12, -4.1 + k * .32), (-.95 + (1.9, 1.3, 1.6)[k], s * 2.18, -3.92 + k * .32), LAMP)
    for t in (-1, 1):
        for d in ((s, 0, 0), (0, t, 0), (0, 0, -1)):
            b.nozzle(Vector((s * 1.3, t * 1.3, -5.7)) + Vector(d) * .42, d, .16, .26, STEEL, 10)
b.box((1.0, -2.3, -4.2), (1.9, -2.0, -3.2), OCHRE, chamfer=.05)                           # service panel
b.box((1.1, -2.36, -4.0), (1.8, -2.28, -3.4), SHADOW)
for k in range(3):
    b.box((1.18, -2.39, -3.92 + k * .18), (1.18 + (.5, .3, .42)[k], -2.35, -3.84 + k * .18), LAMP)
b.rail([(.85, -2.02, z) for z in (-4.3, -3.7, -3.1)], (0, -.3, 0), STEEL, .06)
b.done("StandingNotice_Body", beacon)
b = Build()                                    # stepped square lamp
for h, z0, z1, m in ((1.0, 4.3, 6.9, SHADOW), (1.12, 4.7, 5.0, LAMP), (1.12, 5.45, 5.75, LAMP), (1.12, 6.2, 6.5, LAMP)):
    b.box((-h, -h, z0), (h, h, z1), m)
b.done("StandingNotice_Lamp", beacon)
b = Build()                                    # the pulse: a square ring of light that rises up the mast and widens
for s in (-1, 1):
    b.box((-1.0, s * .9, -.07), (1.0, s * 1.0, .07), LAMP)
    b.box((s * .9, -1.0, -.07), (s * 1.0, 1.0, .07), LAMP)
pulses = [b.done("StandingNotice_Pulse_1", beacon)]
pulses.append(place("StandingNotice_Pulse_2", pulses[0].data, beacon))
nozzle_marks("Interact", [(Vector((1.45, -2.4, -3.7)), FORE)], beacon, 1)
hbox("Beacon_Body", (-2.2, -2.4, -6.2), (2.2, 2.2, -1.2), beacon)
hbox("Beacon_Mast", (-.8, -.8, -1.2), (.8, .8, 3.4), beacon)
hbox("Beacon_Lantern", (-1.95, -1.95, 3.2), (1.95, 1.95, 8.2), beacon)
for k, ob in enumerate(pulses):
    ob.location = (0, 0, -.6)
    for f in range(1, 122, 3):
        u = ((f - 1) / 120 + k * .5) % 1
        z = -.9 + 9.6 * u
        s = 1.0 if z < 3 else 1.0 + 1.35 * ease(3, 4.2, z)
        s = s * (1 - .98 * ease(.90, 1, u)) if u > .9 else s * ease(0, .06, u) if u < .06 else s
        ob.location.z, ob.scale = z, (max(s, .02), max(s, .02), 1)
        ob.keyframe_insert("location", index=2, frame=f)
        ob.keyframe_insert("scale", frame=f)
    bake(ob, "Beacon_Pulse")

# ================================================================ SATELLITE A: "Tally", traffic watch. Two searching heads on a square spine
sat_a = empty("Tally", size=3)
b = Build()
oc = lambda r, y: [Vector((p.x, y, p.z)) for p in octagon(r, r, r * .3, 0)]
b.skin([oc(1.2, -4.4), oc(1.7, -3.6), oc(1.7, -1.2), oc(1.7, 1.2), oc(1.7, 3.6), oc(1.2, 4.4)], cap=(OLIVE, OLIVE))
for y in (-2.4, 0, 2.4):
    b.hull(oc(1.82, y - .18), oc(1.82, y + .18), Vector((0, y, 0)), STEEL, (False, False))
for s in (-1, 1):
    b.beam((s * 1.5, 0, 0), (s * 6.2, 0, 0), .55, .55, STEEL)
    for k in range(5):
        b.box((s * (2.3 + k * .8) - .1, -.42, -.42), (s * (2.3 + k * .8) + .1, .42, .42), WORN)
    for k in range(7):                         # upright heat ribs
        b.box((-1.2 + k * .4 - .05, -1.9, s * 1.65), (-1.2 + k * .4 + .05, 1.9, s * 2.5), PALE)
    b.nozzle((0, s * 4.35, 0), (0, s, 0), .35, .5, STEEL, 14)
    b.box((-.35, s * 3.9 - .35, 1.4), (.35, s * 3.9 + .35, 1.75), LAMP)
b.done("Tally_Spine", sat_a)
b = Build()
b.drum((0, 0, 0), (1, 0, 0), .75, .75, 1.0, STEEL, sides=20)
b.box((-1.2, -1.5, -1.3), (1.2, 1.3, 1.3), ARMOR, chamfer=.35)
b.box((-.95, -1.62, -1.05), (.95, -1.45, 1.05), GLASS)
for k in range(5):
    b.box((-1.0, -1.72, -.95 + k * .45), (1.0, -1.58, -.85 + k * .45), STEEL)
b.drum((0, -1.75, 0), (0, -1, 0), .45, .55, .5, OLIVE, sides=18)
b.drum((0, -2.02, 0), (0, -1, 0), .42, .42, .06, LAMP, sides=18)
watch = b.mesh("Tally_Head")
watchers = []
for s, n in ((1, "Port"), (-1, "Starboard")):
    watchers.append((place(f"Tally_Head_{n}", watch, sat_a, (s * 7.2, 0, 0)), s))
hbox("Tally_Spine", (-1.8, -4.8, -2.5), (1.8, 4.8, 2.5), sat_a)
for ob, s in watchers:
    hbox(ob.name, (ob.location.x - 1.2, -2.1, -1.3), (ob.location.x + 1.2, 1.3, 1.3), ob)
    key(ob, "rotation_euler", 2, [(f, math.radians(40) * math.sin(2 * math.pi * (f - 1) / FRAMES)) for f in range(1, FRAMES + 2, 6)])
    bake(ob, "Sweep")

# ================================================================ SATELLITE B: "Relay Nine", record relay. A flat square dish frame round a coil stack
sat_b = empty("RelayNine", size=5)
b = Build()
R = 8.5
for s in (-1, 1):                              # square antenna frame, open in the middle
    b.box((-R, -1.0, s * R), (R, .6, s * (R - 1.3)), ARMOR, chamfer=.25)
    b.box((s * R, -1.0, -R + 1.3), (s * (R - 1.3), .6, R - 1.3), ARMOR, chamfer=.25)
    b.box((-R + .4, -1.12, s * (R - .5)), (R - .4, -.95, s * (R - .8)), LAMP)
    b.box((s * (R - .5), -1.12, -R + .8), (s * (R - .8), -.95, R - .8), LAMP)
    for t in (-1, 1):
        b.beam((s * (R - 1), 0, t * (R - 1)), (s * 1.5, 1.6, t * 1.5), .45, .45, STEEL)
        b.box((s * (R + .15), -.9, t * (R + .15)), (s * (R - 1.6), .9, t * (R - 1.6)), OLIVE, chamfer=.25)
        for d in ((s, 0, 0), (0, 0, t), (0, -1, 0), (0, 1, 0)):
            b.nozzle(Vector((s * (R - .7), 0, t * (R - .7))) + Vector(d) * .8, d, .26, .4, STEEL, 10)
oq = lambda r, y: [Vector((p.x, y, p.z)) for p in octagon(r, r, r * .32, 0)]
b.skin([oq(1.4, -2.2), oq(2.1, -1.2), oq(2.1, 1.6), oq(2.1, 4.4), oq(1.5, 5.6)], cap=(OLIVE, OLIVE))
for k in range(4):                             # stepped coil stack is the transmitter
    b.box((-1.3 + k * .28, -2.9 - k * .75, -1.3 + k * .28), (1.3 - k * .28, -2.2 - k * .75, 1.3 - k * .28), (STEEL, WORN)[k % 2], chamfer=.08)
    b.box((-1.36 + k * .28, -2.62 - k * .75, -1.36 + k * .28), (1.36 - k * .28, -2.5 - k * .75, 1.36 - k * .28), LAMP)
for s in (-1, 1):
    for k in range(6):
        b.box((s * 2.0, 1.4 + k * .55, -1.6), (s * 3.3, 1.52 + k * .55, 1.6), PALE)
b.nozzle((0, 5.5, 0), (0, 1, 0), .8, 1.2, STEEL, 16)
b.done("RelayNine_Body", sat_b)
for s, n in ((1, "Top"), (-1, "Foot")):
    hbox(f"RelayNine_{n}", (-R, -1, s * (R - 1.3)), (R, .8, s * R), sat_b)
    hbox(f"RelayNine_{'A' if s > 0 else 'B'}", (s * (R - 1.3), -1, -R), (s * R, .8, R), sat_b)
hbox("RelayNine_Core", (-3.3, -5.4, -2.1), (3.3, 6.7, 2.1), sat_b)
b = Build()                                    # one square of light walks round the frame, relaying
b.box((-R + .15, -1.25, R - 1.15), (-R + 1.15, -1.0, R - .15), LAMP)
runner = b.done("RelayNine_Runner", sat_b, (-R + .65, -1.1, R - .65))
E = R - .65
for f in range(1, 242, 4):
    u = ((f - 1) / 240 * 4) % 4
    k, t = int(u), u - int(u)
    P = [(-E, E), (E, E), (E, -E), (-E, -E)]
    a, c = P[k % 4], P[(k + 1) % 4]
    runner.location = (a[0] + (c[0] - a[0]) * t, -1.1, a[1] + (c[1] - a[1]) * t)
    runner.keyframe_insert("location", frame=f)
bake(runner, "Relay")

# ================================================================ EXPORT AND RENDERS
bpy.context.view_layer.update()
person = lambda p: [p + Vector((x, y, z)) for x in (-.25, .25) for y in (-.30, .30) for z in (.03, 1.93)]


def walks(tag, obs, path):
    """Moves a box the size of a suited person along a path and reports anything it touches."""
    wall, box = tree(obs), [(0, 1, 3, 2), (4, 5, 7, 6), (0, 1, 5, 4), (2, 3, 7, 6), (0, 2, 6, 4), (1, 3, 7, 5)]
    bad = [tuple(round(c, 2) for c in p) for a, c in zip(path, path[1:]) for p in (a.lerp(c, k / 12) for k in range(13)) if wall.overlap(BVHTree.FromPolygons(person(p), box))]
    print("WALK", tag, "clear" if not bad else f"BLOCKED at {bad[:4]}")


route = [Vector((8.5, EY, -2.40)), Vector((3.4, EY, -2.40)), Vector((3.4, -5.2, -2.40))]
walks("derelict entry, what you see", visible(old.children_recursive), route)
walks("derelict entry, collision", [o for o in old.children_recursive if o.name.startswith("Collision_")], route)
items = ((old, "derelict", 1), (beacon, "beacon", 121), (sat_a, "satellite_a", 241), (sat_b, "satellite_b", 241))
for top, name, last in items:
    export(f"space/{name}.glb", top, last)
    obs = visible(top.children_recursive)
    pts = [o.matrix_world @ v.co for o in obs for v in o.data.vertices]
    print("BUILD", name, "triangles", triangles(obs), "size", [round(max(p[i] for p in pts) - min(p[i] for p in pts), 2) for i in range(3)])
space_scene()


def only(*tops):
    for top, *_ in items:
        for o in top.children_recursive:
            o.hide_render = is_helper(o) or top not in tops
    out = []
    for top in tops:
        out += visible(top.children_recursive)
    return out


if ONLY is None or "33_derelict" in ONLY:
    light("One lamp left", "POINT", 260, SODIUM, loc=(1.5, 0, 0), shadow_soft_size=.5)
    light("Hold", "POINT", 160, (1, .72, .42), loc=(1, -6, -1), shadow_soft_size=.4)
    fit((1.0, -.85, .30), only(old), 46)
    render("33_derelict")
play(56, "Beacon_Pulse")
if ONLY is None or "34_beacon" in ONLY:
    fit((.62, -1.0, .22), only(beacon), 55)
    render("34_beacon")
if ONLY is None or "35_satellites" in ONLY:
    sat_a.location, sat_b.location = (15, -4, -1), (-12, 4, 0)
    sat_b.rotation_euler, sat_a.rotation_euler = (0, 0, math.radians(20)), (math.radians(4), 0, math.radians(-14))
    bpy.context.view_layer.update()
    fit((.45, -1.0, .30), only(sat_a, sat_b), 50)
    render("35_satellites")
print("ALL DONE")
