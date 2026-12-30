"""Builds Finders' Wharf, the Loose Tide's free port: three retired cargo hulls run through one enormous field hoop.

Run:  python run_blender.py build_station.py      (SHOTS=15,18 renders only those pictures, DRAFT=1 draws them small)

Writes finders_wharf.blend/.glb and renders/15 to 18. Starships berth nose-in from +Y, one on each side of the hoop
(docks 01 and 02). Small craft use the two bays on the -Y side (docks 03 and 04). The hoop came off the same wreck
as Borrowed Fortune's oversized drive. Pictures 17 and 18b need borrowed_fortune.glb and loose_change.glb.
"""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from loose_tide_kit import *                     # noqa: E402,F403

LOOP = 480
scene = start(LOOP + 1)
root = new_root("FindersWharf")
YA = -24.0                                       # the main hull's axis runs along X at this Y
RING, RT = 34.0, 4.4                             # hoop radius and half thickness
BERTHS = (-33.0, 33.0)                           # x of each berthed ship's origin
REST_Y, PORT_X, PORT_Y = 34.0, 3.9, -32.7        # ship origin when docked; its collar relative to that origin
FACE_Y = -10.4                                   # berth face
lamps, masters, clips = [], [], []


def dup(src, name, M):
    """Another copy of a finished part, sharing its mesh."""
    ob = link(bpy.data.objects.new(name, src.data), root)
    ob.matrix_basis = M
    return ob


def master(draw, name):
    """A part drawn round its own origin, to be copied with dup. The original is dropped at the end."""
    bm = bmesh.new()
    draw(bm)
    masters.append(finish(bm, "master_" + name, root))
    return masters[-1]


# ---------------------------------------------------------------- three retired hulls
ROUND = [(math.cos(a), math.sin(a)) for a in (math.pi / 16 + k * math.pi / 8 for k in range(16))]
SQUARISH = [(-1, -.55), (-.86, -.88), (-.55, -1), (.55, -1), (.86, -.88), (1, -.55), (1, .55), (.86, .88), (.55, 1), (-.55, 1), (-.86, .88), (-1, .55)]


def old_hull(name, M, stations, section, seams, main, second, accent, seed):
    """Hull drawn along local Y, then moved by M. Repaired bays show in odd colours."""
    H, pick, odd = Hull(stations, section), random.Random(seed), {}

    def coat(y, k):
        bay = sum(y > s for s in seams)
        if bay == accent:
            return CORAL
        c = odd.setdefault((bay, k // 3), pick.choice((None,) * 7 + (second, METAL)))
        return main if c is None else c

    bm = bmesh.new()
    H.skin(bm, stations[0][0], stations[-1][0], 6, seams, coat, caps=(METAL, METAL))
    finish(bm, name, root, warp=lambda p: M @ p)
    ys = [s[0] for s in stations]
    for i, (a, b) in enumerate(zip(ys, ys[1:])):
        collider(f"Collision_{name}_{i + 1}", root, [M @ p for p in H.ring(a) + H.ring(b)])
    return H


ALONG_X = T(0, YA, 0) @ Matrix.Rotation(-math.pi / 2, 4, "Z")        # local +Y becomes +X, local +X becomes -Y
A = old_hull("Hull_LongHaul", ALONG_X, [(-66, -3.5, 3.5, -4, 3.5), (-60, -8, 8, -8, 7.5), (-50, -11, 11, -10.5, 10), (50, -11, 11, -10.5, 10), (57, -9, 9, -9, 8.5), (60, -6, 6, -6, 6)],
             SQUARISH, [-58, -49, -38, -27, -16, -5, 6, 17, 28, 39, 50], TURQ, PALE, 2, 4)
MB = T(-14, YA - 9, 22) @ Matrix.Rotation(math.radians(-80), 4, "Z") @ Matrix.Rotation(math.radians(5), 4, "X")
B = old_hull("Hull_Tanker", MB, [(-46, -2, 2, -2, 2), (-43, -5.5, 5.5, -5.5, 5.5), (-37, -7.6, 7.6, -7.6, 7.6), (32, -7.6, 7.6, -7.6, 7.6), (38, -5.5, 5.5, -5.5, 5.5), (41, -2, 2, -2, 2)],
             ROUND, [-40, -30, -20, -10, 0, 10, 20, 30], PALE, MUST, 6, 9)
MC = T(24, YA + 1, -23) @ Matrix.Rotation(math.radians(-94), 4, "Z")
C = old_hull("Hull_BulkCarrier", MC, [(-36, -4, 4, -4, 4), (-31, -8, 8, -7, 7), (28, -8, 8, -7, 7), (34, -6, 6, -5, 5)], SQUARISH, [-32, -22, -12, -2, 8, 18, 28], METAL, TURQ, 3, 14)

win = master(lambda bm: [window(bm, T(x * 1.5, 0), 0, 0, 1.0, 1.4, lit, .02) for x, lit in ((-1.5, True), (-.5, True), (.5, False), (1.5, True))], "window_row")
n = 0
for H, M, side, rows, reach in ((A, ALONG_X, -1, (-3.6, 0, 3.6), (-44, 47)), (A, ALONG_X, 1, (3.6,), (-44, 47)), (B, MB, -1, (-1.5, 1.8), (-32, 28)), (C, MC, -1, (-1.6, 1.6), (-26, 26))):
    for z in rows:                                                   # decks people live on
        for y in np.arange(*reach, 7.4):
            P = M @ H.side(y, z, side)
            clear = side > 0 or H is not A or all(abs(P.translation.x - bx - PORT_X) > 10 for bx in BERTHS)
            if clear and abs(P.translation.x) > RT + 3 and rng.random() < .62:
                n += 1
                dup(win, f"Windows_{n:02d}", P)

# ---------------------------------------------------------------- the great hoop
HOOP = T(0, YA, 0) @ Matrix.Rotation(math.pi / 2, 4, "Y")            # local Z along X; local angle runs round the rim
H3 = HOOP.to_3x3()


def rim(r, a, z=0.0):
    return HOOP @ V((r * math.cos(a), r * math.sin(a), z))


bm = bmesh.new()
SEG = 48
for k in range(SEG):
    a0, a1 = 2 * math.pi * k / SEG, 2 * math.pi * (k + 1) / SEG
    if k % 12 == 5:                                                  # missing plating shows the frame
        for z in (-2.6, 2.6):
            sector(bm, HOOP, RING - 2.2, RING - .9, a0, a1, z - .5, z + .5, DARK, 2)
        for q in (a0 + .02, (a0 + a1) / 2, a1 - .02):
            bar(bm, rim(RING - 1.5, q, -2.6), rim(RING - 1.5, q, 2.6), .5, METAL)
        continue
    m = MUST if k % 12 in (0, 1) else TURQ if k % 12 in (7, 8, 9) else PALE if k % 5 == 2 else METAL
    sector(bm, HOOP, RING - 2.4, RING, a0 + .006, a1 - .006, -3.2, 3.2, m, 2, .16)
    if k % 2:
        sector(bm, HOOP, RING - 3.0, RING - 2.3, a0 + .03, a1 - .03, -.7, .7, CYAN, 2)               # coils that still hum
for z in (-3.5, 3.5):
    for k in range(72):
        bar(bm, rim(RING - 1.2, 2 * math.pi * k / 72, z), rim(RING - 1.2, 2 * math.pi * (k + 1) / 72, z), .8, DARK, 2.0)
finish(bm, "Great_Hoop", root)
for k in range(16):
    collider(f"Collision_Hoop_{k + 1:02d}", root, [rim(r, 2 * math.pi * (k + e) / 16, z) for r in (RING - 3, RING + .3) for e in (0, 1) for z in (-4, 4)])
bm = bmesh.new()
for deg, r0 in ((20, 10.4), (62, 11), (118, 11), (160, 10.4), (200, 10.4), (242, 11), (298, 11), (340, 10.4)):       # spokes to the main hull
    a = math.radians(deg)
    out = H3 @ V((math.cos(a), math.sin(a), 0))
    across = H3 @ V((0, 0, 1))
    P = basis(rim(r0, a), across, out, across.cross(out))
    truss(bm, P, RING - 2.4 - r0, (3.4, 3.4), (2.2, 2.2), 6, .42, .24, METAL, DARK)
    tube(bm, [P @ V((0, 0, 0)), P @ V((0, RING - 2.4 - r0, 0))], .85, CORAL if deg % 40 == 0 else PALE, 10)
finish(bm, "Hoop_Spokes", root)


# ---------------------------------------------------------------- containers: cargo, and homes with windows
def box_unit(mat, home):
    def draw(bm):
        L = 12.2
        for s in (-1, 1):
            corrugated(bm, facing((s * 1.80, 0, 0), (s, 0, 0)), L - .3, 3.5, mat, 1.5, .10)
            cbox(bm, T(0, 0, s * 1.78), (3.7, L - .1, .24), mat if s > 0 else DARK, .05)
            cbox(bm, T(0, s * (L / 2 - .1), 0), (3.6, .2, 3.5), mat, .05)
            for t in (-1, 1):
                box(bm, T(s * 1.78, t * (L / 2 - .15), 0), (.34, .34, 3.9), METAL)
        if home:
            for s in (-1, 1):
                for y in (-4.2, -1.4, 1.4, 4.2):
                    if (y, s) != (1.4, 1):
                        window(bm, facing((s * 1.92, y, .25), (s, 0, 0)), 0, 0, 1.0, 1.3, y * s != 4.2, .04)
            hatch(bm, facing((1.92, 1.4, 0), (1, 0, 0)), 0, -1.35, MUST if mat == CORAL else CORAL, rails=False)
            cbox(bm, T(.4, -3.5, 1.98), (1.3, 1.6, .3), METAL, .05)
        else:
            for s in (-.55, .55):
                bar(bm, (s, L / 2 + .06, -1.5), (s, L / 2 + .06, 1.5), .10, METAL)
    return draw


cargo = [master(box_unit(m, False), f"cargo_{i}") for i, m in enumerate((TURQ, CORAL, MUST, PALE))]
homes = [master(box_unit(m, True), f"home_{i}") for i, m in enumerate((TURQ, MUST, CORAL, PALE))]
tally_of = {"Home": 0, "Cargo": 0}


def put(kind, M, pick=None):
    tally_of[kind] += 1
    pool = homes if kind == "Home" else cargo
    dup(pool[pick % 4] if pick is not None else rng.choice(pool), f"{kind}_{tally_of[kind]:03d}", M)


bm = bmesh.new()
for deg, count, lift in ((34, 5, 2), (128, 4, 1), (215, 6, 2), (305, 3, 1)):                         # neighbourhoods strapped to the rim
    step_ = 22.4                                                     # degrees per container along the rim
    for i in range(count):
        a = math.radians(deg + (i - (count - 1) / 2) * step_)
        up, along = H3 @ V((math.cos(a), math.sin(a), 0)), H3 @ V((-math.sin(a), math.cos(a), 0))
        across = along.cross(up)
        for z in range(lift if 0 < i < count - 1 else 1):
            put("Home", basis(rim(RING + 2.7 + z * 3.95, a, rng.uniform(-.4, .4)), across, along, up), i * 3 + z + deg)
        F = basis(rim(RING, a), across, along, up)
        for y in (-4.4, 4.4):                                        # hold-down straps
            for x in (-2.1, 2.1):
                bar(bm, F @ V((x, y, -1.0)), F @ V((x, y, 4.75)), .16, MUST)
            bar(bm, F @ V((-2.1, y, 4.75)), F @ V((2.1, y, 4.75)), .16, MUST)
finish(bm, "Hoop_Straps", root)


def stack(x, y, z, nx, nz, kind):
    """Row of containers lying along Y, nx wide and nz high."""
    for i in range(nx):
        for k in range(nz):
            if k and k == nz - 1 and rng.random() < .25:
                continue
            home = kind == "home" or (kind == "mix" and rng.random() < .45)
            put("Home" if home else "Cargo", T(x + i * 3.95, y, z + k * 3.95))


stack(-46, YA - 3, 12.2, 4, 1, "mix")                                 # between the long-haul hull and the tanker
stack(14, YA - 4, 12.2, 4, 1, "mix")
stack(33, YA - 4, 12.2, 4, 3, "home")                                # the guest house: bunks for two visiting crews
stack(-46, YA - 2, -12.6, 6, 1, "cargo")
stack(-42, YA - 2, -16.5, 4, 1, "cargo")
stack(14, YA - 1, -12.6, 8, 1, "mix")

# ---------------------------------------------------------------- gangways, fuel farm, reactor barge, control tower
bm = bmesh.new()
for a, b in (((-52, YA - 4, 8), (-52, YA - 10, 19)), ((-20, YA - 6, 9), (-20, YA - 10, 17)), ((10, YA, 9), (10, YA - 6, 18)), ((49, YA - 4, 9), (46, YA - 4, 18)),
             ((11, YA, -9), (11, YA, -17)), ((47, YA, -9), (47, YA, -17)), ((52, YA, -7), (50, YA, -18)), ((-58, YA, 0), (-74, YA, 0))):
    tube(bm, [a, b], 1.25, PALE, 12)
    d = V(b) - V(a)
    for t in (.12, .5, .88):
        lathe(bm, facing(V(a) + d * t, d, (0, 1, 0) if abs(d.normalized().z) > .7 else (0, 0, 1)), [(-.25, 1.4), (.25, 1.4)], [CORAL if t == .5 else METAL], 14)
finish(bm, "Gangways", root)
bm = bmesh.new()
truss(bm, T(-84, YA - 18, -6), 36, (4, 4), (4, 4), 7, .5, .3, METAL, DARK)
for x, y, z, r, L, m in ((-91, YA - 17, -6, 5.6, 32, PALE), (-77, YA - 14, -11.5, 4.6, 26, MUST), (-84, YA - 16, 3, 5.2, 30, METAL), (-76, YA - 8, 1.5, 2.4, 20, CORAL)):
    tank(bm, aft_frame(x, y, z), r, L, m, 3, 24, DARK)
for y in (YA - 10, YA + 6):
    for x, z in ((-91, -6), (-77, -11.5), (-84, 3)):
        bar(bm, (-84, y, -6), (x, y, z), .9, METAL)
tube(bm, [(-84, YA + 13, 3), (-84, YA + 18, 3), (-72, YA + 18, 3), (-66, YA + 6, 2), (-58, YA + 4, 1)], .5, CORAL, 9, 3)
finish(bm, "Fuel_Farm", root)
collider("Collision_FuelFarm", root, ((-97, YA - 19, -16.5), (-72, YA + 19, 8.5)))
bm = bmesh.new()                                                     # reactor kept at arm's length on a boom
truss(bm, basis((-18, YA, -10), (1, 0, 0), (0, 0, -1), (0, 1, 0)), 26, (4.4, 4.4), (3, 3), 6, .5, .3, METAL, DARK)
RQ = T(-18, YA, -44)
lathe(bm, RQ, [(-9, 2), (-7.4, 5.4), (-3.6, 7.4), (3.6, 7.4), (7.4, 5.4), (9, 2)], [PALE, METAL, PALE, METAL, PALE], 28)
for z in (-4.6, 0, 4.6):
    lathe(bm, RQ, [(z - .5, 7.65), (z + .5, 7.65)], [DARK if z else MUST], 28)
for k in range(24):                                                  # heat fins glowing at their roots
    F = RQ @ Matrix.Rotation(k * math.pi / 12, 4, "Z")
    for z in (-2.4, 2.4):
        cbox(bm, F @ T(8.1, 0, z), (1.6, .22, 3.4), PALE, .05)
        if k % 2:
            box(bm, F @ Matrix.Rotation(math.pi / 24, 4, "Z") @ T(7.45, 0, z), (.12, .5, 2.6), CORAL)
finish(bm, "Reactor_Barge", root)
collider("Collision_Reactor", root, ((-27, YA - 9, -53.5), (-9, YA + 9, -35)))
collider("Collision_ReactorBoom", root, ((-20.5, YA - 2.5, -36), (-15.5, YA + 2.5, -10)))

TOP = T(0, YA, RING)
bm = bmesh.new()                                                     # traffic control: another freighter's wheelhouse, on the crown
plated(bm, TOP, cutrect(9, 11, 1.4), 4.2, 3, [.2, 2.2, 4.1], paint(TURQ, PALE, (METAL,), .2, .1))
loft(bm, TOP @ T(0, 0, 4.2), [(0, cutrect(9.6, 11.6, 2.2)), (.7, cutrect(10.6, 12.6, 2.4)), (3.0, cutrect(11.4, 13.4, 2.6)), (3.1, cutrect(12, 14, 2.6)), (3.9, cutrect(11.2, 13.2, 2.6))],
     [PALE, DARK, TURQ, TURQ, DARK, PALE])
base = cutrect(10.7, 12.7, 2.4)
for i, (p, q) in enumerate(zip(base, base[1:] + base[:1])):
    a, b = V((*p, 4.95)), V((*q, 4.95))
    k = max(1, round((b - a).length / 1.7))
    nrm = (b - a).cross(V((0, 0, 1))).normalized()

    def lift(v):
        return V((v.x * 1.065, v.y * 1.065, 7.15))
    for j in range(k):
        u0, u1 = a.lerp(b, j / k), a.lerp(b, (j + 1) / k)
        bar(bm, TOP @ u0, TOP @ lift(u0), .28, METAL)
        if (i + j) % 4:
            c0, c1 = u0.lerp(u1, .14), u0.lerp(u1, .86)
            quadset(bm, [TOP @ (v + nrm * w) for w in (-.05, .06) for v in (c0, c1, lift(c1), lift(c0))], BOXF, WARM)
for x, y, h in ((-3, 4, 9), (-3.6, 3, 6), (3, 4.4, 7)):
    bar(bm, TOP @ V((x, y, 8)), TOP @ V((x, y, 8 + h)), .22, METAL)
    box(bm, TOP @ T(x, y, 8.2 + h), (.4, .4, .4), CYAN)
lathe(bm, TOP @ T(0, 0, 8), [(0, 1.6), (.8, 1.2), (2.0, .7)], [METAL, MUST], 16)
finish(bm, "Control_Tower", root)
collider("Collision_Tower", root, ((-6, YA - 7, RING), (6, YA + 7, RING + 9)))
RP = V((0, YA, RING + 10.2))
bm = bmesh.new()
for s in (-1, 1):                                                    # traffic radar: two salvaged troughs back to back
    for i in range(8):
        t0, t1 = math.radians(20 + 140 * i / 8), math.radians(20 + 140 * (i + 1) / 8)
        p, q = ([V((x, s * (1.0 + 1.5 * math.sin(t)), 1.9 - 1.9 * math.cos(t))) + RP for x in (-3.4, 3.4)] for t in (t0, t1))
        quad = [p[0], p[1], q[1], q[0]]
        quadset(bm, quad + [v + V((0, s * .12, 0)) for v in quad], BOXF, PALE if s > 0 else CORAL)
cbox(bm, Matrix.Translation(RP) @ T(0, 0, .6), (1.4, 2.6, 1.2), DARK, .2)
radar = finish(bm, "Traffic_Radar", root, RP)

# ---------------------------------------------------------------- repair yard: a stripped hull under a gantry
YX = 66
bm = bmesh.new()
for y in (YA - 13, YA + 13):
    for z in (-30, -4):
        truss(bm, basis((YX - 8, y, z), (0, 1, 0), (1, 0, 0), (0, 0, -1)), 44, (3, 3), (3, 3), 9, .42, .25, MUST, METAL)
    for x in (YX - 6, YX + 14, YX + 34):
        bar(bm, (x, y, -30), (x, y, -4), 1.0, METAL)
for x in (YX - 6, YX + 34):
    bar(bm, (x, YA - 13, -30), (x, YA + 13, -30), 1.0, METAL)
R0 = Hull([(0, -2, 2, -2, 2), (7, -5, 5, -4, 4), (15, -6.4, 6.4, -4.8, 4.8), (32, -6.4, 6.4, -4.8, 4.8)], SQUARISH)
MR = T(YX - 1, YA, -18) @ Matrix.Rotation(-math.pi / 2, 4, "Z")
for i in range(12):                                                  # bare ribs and stringers
    pts = [MR @ p for p in R0.ring(2 + i * 2.7)]
    for p, q in zip(pts, pts[1:] + pts[:1]):
        bar(bm, p, q, .34, METAL if i % 3 else DARK, .7)
for k in range(0, 12, 2):
    pts = [MR @ R0.point(y, *R0.sec[k]) for y in (2, 7, 12, 18, 25, 31.7)]
    for p, q in zip(pts, pts[1:]):
        bar(bm, p, q, .3, METAL)
finish(bm, "Repair_Yard", root)
bm = bmesh.new()
R0.skin(bm, 16.4, 31.7, 3, [22, 27], lambda y, k: TURQ if y < 22 else PALE,
        loop=lambda y, s: [R0.point(y, u, v, s * 1.03) for u, v in R0.sec[1:8]] + [R0.point(y, u, v, .985) for u, v in R0.sec[7:0:-1]])
finish(bm, "Repair_Plating", root, warp=lambda p: MR @ p)
collider("Collision_RepairYard", root, ((YX - 9, YA - 15, -32), (YX + 37, YA + 15, -2)))
GP = V((YX + 6, YA, -1.6))
bm = bmesh.new()
cbox(bm, Matrix.Translation(GP) @ T(0, 0, .8), (3, 28, 1.6), CORAL, .3)
cbox(bm, Matrix.Translation(GP) @ T(0, 4, -1.0), (2.6, 3.4, 2.2), DARK, .3)
bar(bm, GP + V((0, 4, -2)), GP + V((0, 4, -8.2)), .3, METAL)
cbox(bm, Matrix.Translation(GP) @ T(0, 4, -8.4), (4.2, 1.2, .8), MUST, .2)
gantry = finish(bm, "Yard_Gantry", root, GP)

# ---------------------------------------------------------------- two starship berths, each patched together differently
for n, bx in enumerate(BERTHS):
    tag, px = f"Berth_{n + 1:02d}", bx + PORT_X
    main, second = ((MUST, TURQ), (CORAL, PALE))[n]
    bm = bmesh.new()
    F = facing((px, FACE_Y - 1.2, 0), (0, 1, 0))                     # Z points at the ship
    loft(bm, F, [(-3, cutrect(17, 15, 4)), (.4, cutrect(14, 13, 3)), (1.2, cutrect(11, 10.4, 2.4))], [METAL, main, DARK, DARK])
    lathe(bm, F, [(1.0, 3.3), (1.9, 3.1), (1.9, 1.75), (.2, 1.75)], [METAL, METAL, DARK], 32)
    for k in range(12):                                              # painted approach ring with its lamps
        a = 2 * math.pi * k / 12
        P = F @ T(math.cos(a) * 4.3, math.sin(a) * 4.3, 1.22) @ Matrix.Rotation(a, 4, "Z")
        box(bm, P, (.5, 1.5, .10), second)
        box(bm, P, (.22, .22, .24), CYAN)
    for s in (-1, 1):
        cbox(bm, F @ T(0, s * 2.45, 1.2), (1.1, .9, 1.4), METAL, .1)  # clamp housings
    cbox(bm, F @ T(0, 0, 1.24), (1.05, 1.85, .12), second, .04)      # the station's own hatch at the end of the gangway
    box(bm, F @ T(0, .45, 1.31), (.34, .34, .03), WARM)
    cbox(bm, F @ T(0, -.10, 1.33), (.60, .09, .08), METAL, .02)
    finish(bm, tag + "_Face", root)
    collider(f"Collision_{tag}_Face", root, ((px - 7, FACE_Y - 4, -6.5), (px + 7, FACE_Y + .75, 6.5)))
    bm = bmesh.new()                                                 # approach beacons on outriggers, outside the flight path
    s = 1 if bx > 0 else -1
    a, b = V((px + s * 14, FACE_Y - 6, -6)), V((bx + s * 29, FACE_Y + 30, -12))
    d = (b - a).normalized()
    xx = d.cross(V((0, 0, 1))).normalized()
    truss(bm, basis(a, xx, d, xx.cross(d)), (b - a).length, (2.4, 2.4), (1.2, 1.2), 9, .3, .18, METAL, DARK)
    cbox(bm, Matrix.Translation(b), (1.8, 1.8, 1.8), main, .3)
    for i in range(6):
        box(bm, Matrix.Translation(a.lerp(b, (i + .8) / 6.2) + V((0, 0, 1.3))), (.5, .5, .4), CYAN)
    work_light(bm, b + V((0, 0, 1.6)), V((-s * .8, .1, .45)), None, 1.6, lamps)
    finish(bm, tag + "_Beacons", root)
    collider(f"Collision_{tag}_Beacons", root, [q + xx * e * 1.3 + V((0, 0, f * 1.4)) for q in (a, b) for e in (-1, 1) for f in (-1, 1)])

    def ax(y):
        return basis((px, y, 0), (1, 0, 0), (0, 0, -1), (0, 1, 0))   # local Z towards the ship
    reach = REST_Y + PORT_Y - (FACE_Y + .6)                          # from the stowed collar to the ship's collar
    sleeves, parent = [], root
    for k, r in enumerate((1.62, 1.48, 1.34)):                       # telescoping gangway, stowed inside the face
        bm = bmesh.new()
        y0, y1 = FACE_Y - 4.0, FACE_Y + .6 - .25 * (2 - k)
        lathe(bm, ax(0), [(y0, r), (y1, r), (y1, r - .10), (y0, r - .10), (y0, r)], [(PALE, main, METAL)[k], METAL, DARK, METAL], 24)
        for y in np.linspace(y0 + .4, y1 - .3, 4):
            lathe(bm, ax(y), [(-.06, r + .05), (.06, r + .05), (.06, r - .02), (-.06, r - .02), (-.06, r + .05)], [DARK], 24)
        if k == 2:                                                   # the shared 2.4 m collar, facing the ship
            lathe(bm, ax(y1), [(-.5, 1.2), (0, 1.2), (0, .8), (-.5, .8), (-.5, 1.2)], [METAL, METAL, DARK, METAL], 32)
            for j in range(12):
                a = 2 * math.pi * j / 12
                lathe(bm, ax(y1) @ T(math.cos(a), math.sin(a), 0), [(-.05, .075), (-.002, .075)], [DARK], 6)
            lathe(bm, ax(y1 - .3), [(0, .82), (.05, .82), (.05, .77), (0, .77), (0, .82)], [WARM], 24)
        parent = finish(bm, f"{tag}_Gangway_{k + 1}", parent, (px, y1, 0))
        sleeves.append(parent)
        for j, (cx, cz) in enumerate(((1, 0), (-1, 0), (0, 1), (0, -1))):      # walls only: people walk through the middle
            c, e = r - .05, .06
            collider(f"Collision_{tag}_Gangway_{k + 1}{'abcd'[j]}", parent, ((px + cx * c - (e if cx else c), y0, cz * c - (e if cz else c)), (px + cx * c + (e if cx else c), y1, cz * c + (e if cz else c))))
    marker(f"Port_{n + 1:02d}", parent, (px, FACE_Y + .6, 0), (0, 1, 0))
    clips.append((sleeves, reach, f"{tag}_Gangway"))

    jaws = []                                                        # two rams reach out, then their jaws close on the collar's rim
    for s, word in ((1, "Upper"), (-1, "Lower")):
        z = s * 2.45
        bm = bmesh.new()
        bar(bm, (px, FACE_Y - 11.5, z), (px, FACE_Y + .5, z), .55, METAL)
        cbox(bm, T(px, FACE_Y + .5, z), (1.0, .7, .8), second, .1)
        ram = finish(bm, f"{tag}_ClampRam_{word}", root, (px, FACE_Y + .5, z))
        bm = bmesh.new()
        bar(bm, (px, FACE_Y + .72, z), (px, FACE_Y + .72, s * 2.1), .5, METAL)
        for k in range(5):                                           # curved pad that fits the rim
            a = math.radians(-90 * s - 45 + 18 * k)
            sector(bm, ax(FACE_Y + .72), 1.93, 2.18, a, a + math.radians(18), -.16, .16, DARK if k % 2 else MUST, 1)
        jaws.append((ram, finish(bm, f"{tag}_ClampJaw_{word}", ram, (px, FACE_Y + .72, z)), s))
    clips.append((jaws, reach, f"{tag}_Clamps"))

    side = 1 if n else -1                                            # service boom for fuel, water and power
    BP = V((px + side * 5.4, FACE_Y - .2, 4.6))
    bm = bmesh.new()
    truss(bm, T(BP.x, BP.y - 10, BP.z), 10, (1.2, 1.2), (1.0, 1.0), 5, .20, .12, main, METAL)
    cbox(bm, Matrix.Translation(BP) @ T(0, .3, 0), (1.4, .9, 1.4), DARK, .15)
    for dx, m in ((-.35, CORAL), (0, TURQ), (.35, MUST)):
        lathe(bm, basis(BP + V((dx, .7, -.1)), (1, 0, 0), (0, 0, -1), (0, 1, 0)), [(0, .16), (.35, .16), (.35, .10), (.55, .10)], [m, METAL, METAL], 12)
    clips.append((finish(bm, f"{tag}_ServiceBoom", root, BP), 8.0, f"{tag}_Service"))
    for word, d in (("Rest", 0), ("Approach", 60), ("Hold", 160)):
        marker(f"Dock_{n + 1:02d}_{word}", root, (bx, REST_Y + d, 0), size=4)
    collider(f"Trigger_{n + 1:02d}", root, ((px - 3, FACE_Y + 6, -3), (px + 3, FACE_Y + 16, 3)))

# ---------------------------------------------------------------- two small-craft bays on the far side, furnished and lit
field = field_texture()
BW, BH, BD = 15.0, 7.6, 13.0
Y1 = YA - 11.6                                                       # back wall; the mouth is at Y0
Y0, Z0, Z1 = Y1 - BD, -BH / 2, BH / 2
doors = []
for n, x in enumerate((-31.0, 31.0)):
    tag = f"Bay_{n + 1:02d}"
    main, second = ((CORAL, TURQ), (TURQ, MUST))[n]
    xs = (x - BW / 2, x + BW / 2)
    bm = bmesh.new()
    for a, b, m in (((xs[0] - 1.0, Y0, Z0 - 1.1), (xs[1] + 1.0, Y1 + 2, Z0), main), ((xs[0] - 1.0, Y0, Z1), (xs[1] + 1.0, Y1 + 2, Z1 + 1.1), main),
                    ((xs[0] - 1.0, Y0, Z0), (xs[0], Y1 + 2, Z1), second), ((xs[1], Y0, Z0), (xs[1] + 1.0, Y1 + 2, Z1), second)):
        span(bm, a, b, m, .3)
    for y in (Y0 + .6, Y0 + BD / 2, Y1 - .6):                        # outer ribs
        for s in (-1, 1):
            span(bm, (x + s * (BW / 2 + 1.0) - .25, y - .4, Z0 - 1.4), (x + s * (BW / 2 + 1.0) + .25, y + .4, Z1 + 1.4), METAL, .1)
            span(bm, (xs[0] - 1.2, y - .4, s * (BH / 2 + 1.2) - .25), (xs[1] + 1.2, y + .4, s * (BH / 2 + 1.2) + .25), METAL, .1)
    finish(bm, tag + "_Shell", root)
    bm = bmesh.new()
    span(bm, (xs[0], Y1, Z0), (xs[1], Y1 + .5, Z1), PALE, .02)
    p5 = (BD - .4) / 5
    for i in range(5):                                               # deck plates and wall linings
        y = Y0 + .2 + i * p5
        span(bm, (xs[0] + .02, y + .03, Z0 - .02), (xs[1] - .02, y + p5 - .03, Z0 + .04), METAL if i % 2 else DARK, .01)
        for s, w in ((-1, xs[0]), (1, xs[1])):
            for z0, z1, m in ((Z0 + .1, Z0 + 2.4, second), (Z0 + 2.5, Z1 - .1, PALE)):
                span(bm, (min(w, w - s * .08), y + .05, z0), (max(w, w - s * .08), y + p5 - .05, z1), m, .01)
            box(bm, T(w - s * .09, y + p5 / 2, Z0 + 2.45), (.06, 2.0, .07), WARM)
    for y in (Y0 + 3, Y0 + 7, Y0 + 11):
        cbox(bm, T(x, y, Z1 - .10), (9, .5, .2), DARK, .04)
        box(bm, T(x, y, Z1 - .21), (8.4, .28, .04), WARM)
    box(bm, T(x, Y0 + 5.4, Z0 + .05), (.18, 10, .02), MUST)          # landing marks and guide lamps
    box(bm, T(x, Y0 + 10.4, Z0 + .05), (7, .14, .02), CORAL)
    for s in (-1, 1):
        box(bm, T(x + s * 3.4, Y0 + 5.4, Z0 + .05), (.14, 10, .02), CORAL)
        for i in range(7):
            box(bm, T(x + s * 3.9, Y0 + 1 + i * 1.6, Z0 + .06), (.2, .2, .04), CYAN)
    IN = facing((x, Y1, Z0), (0, -1, 0))                             # back wall; X runs to +X
    for s in (-1, 1):
        hatch(bm, IN, s * 6.2, .05, MUST if m == CORAL else CORAL, 1.2, 2.2, .06)
    for z, h, m in ((4.9, .16, METAL), (5.35, .8, second), (7.25, .5, second)):                      # control room, a storey up
        cbox(bm, IN @ T(0, z, .55), (8.4, h, 1.1), m, .03)
    for q in (-4.12, -2.06, 0, 2.06, 4.12):
        cbox(bm, IN @ T(q, 6.3, 1.0), (.16, 1.5, .16), METAL, .03)
    cbox(bm, IN @ T(0, 5.8, .62), (7.4, .10, .55), DARK, .03)
    for q, w, m in ((-2.6, 1.4, CYAN), (-.6, .9, WARM), (1.0, 1.2, CYAN), (2.8, .8, MUST)):
        box(bm, IN @ T(q, 5.87, .62), (w, .03, .32), m)
    box(bm, IN @ T(0, 6.95, .5), (6.5, .06, .3), WARM)
    ladder(bm, IN @ T(4.6, 0), 0, 0, 6.0, .25)
    for q, z, w, h, m in ((-3.4, 0, 1.6, 1.3, CORAL), (-1.7, 0, 1.4, 1.8, TURQ), (0, 0, 1.6, 1.1, MUST), (1.7, 0, 1.5, 1.6, PALE), (3.4, 0, 1.3, 1.2, CORAL), (-3.3, 1.33, 1.2, 1.0, MUST), (.1, 1.13, 1.2, 1.1, TURQ)):
        cbox(bm, IN @ T(q, z + h / 2 + .05, .65), (w, h, 1.1), m, .06)     # strapped cargo along the back wall
        box(bm, IN @ T(q, z + h / 2 + .05, .65), (.12, h + .03, 1.14), DARK)
    for s in (-1, 1):                                                # hoist on its rails
        span(bm, (x + s * 6.2 - .12, Y0 + .6, Z1 - .5), (x + s * 6.2 + .12, Y1 - .2, Z1 - .15), METAL, .03)
    span(bm, (x - 6.4, Y1 - 2.4, Z1 - .9), (x + 6.4, Y1 - 1.9, Z1 - .5), MUST, .06)
    cbox(bm, T(x + 3, Y1 - 2.15, Z1 - 1.15), (1.0, .9, .6), DARK, .06)
    lathe(bm, facing((xs[0] + .1, Y1 - 3, Z0 + 1.3), (1, 0, 0)), [(0, .7), (.1, .7), (.1, .45), (.45, .45), (.45, .7), (.55, .7), (.55, .2)], [METAL, METAL, CORAL, METAL, METAL, METAL], 20)
    for s in (-1, 1):                                                # glowing emitter frame round the mouth
        box(bm, T(x + s * (BW / 2 - .06), Y0 + .35, 0), (.12, .22, BH - .1), CYAN)
        box(bm, T(x, Y0 + .35, s * (BH / 2 - .06)), (BW - .1, .22, .12), CYAN)
    finish(bm, tag + "_Interior", root)
    sheet(f"BayField_{n + 1:02d}", root, [[V((xs[0] + .1 + (BW - .2) * i / 6, Y0 + .35, Z0 + .08 + (BH - .16) * k / 4)) for k in range(5)] for i in range(7)], field)
    for s, word in ((1, "Port"), (-1, "Stbd")):                      # doors slide apart along the outside
        bm = bmesh.new()
        cx = x + s * BW / 4
        cbox(bm, T(cx, Y0 - .30, 0), (BW / 2 - .02, .34, BH + .5), second if s > 0 else main, .08)
        for k in (-1, 0, 1):
            cbox(bm, T(cx + k * 2.3, Y0 - .50, 0), (.35, .12, BH), METAL, .04)
        patch(bm, facing((cx + 1.1, Y0 - .47, -1.4), (0, -1, 0)), 0, 0, 1.6, 1.4, PALE, .06)
        ob = finish(bm, f"{tag}_Door_{word}", root, (cx, Y0 - .3, 0))
        collider(f"Collision_{tag}_Door_{word}", ob, ((cx - BW / 4, Y0 - .55, Z0 - .25), (cx + BW / 4, Y0 - .13, Z1 + .25)))
        doors.append((ob, s, tag))
    for w, (a, b) in enumerate((((xs[0] - 1.2, Y0, Z0 - 1.1), (xs[1] + 1.2, Y1, Z0)), ((xs[0] - 1.2, Y0, Z1), (xs[1] + 1.2, Y1, Z1 + 1.1)), ((xs[0] - 1.2, Y0, Z0), (xs[0], Y1, Z1)),
                                ((xs[1], Y0, Z0), (xs[1] + 1.2, Y1, Z1)), ((xs[0], Y1 - 1.3, Z0), (xs[1], Y1 + .5, Z1)))):
        collider(f"Collision_{tag}_{w + 1}", root, (a, b))
    rest = V((x, Y0 + 5.4, Z0 + .04 + 2.30))
    for word, d in (("Rest", 0), ("Approach", 25), ("Hold", 70)):
        marker(f"Dock_{n + 3:02d}_{word}", root, rest - V((0, d, 0)), (0, 1, 0), size=2)
    collider(f"Trigger_{n + 3:02d}", root, ((xs[0] + .3, Y0 - 3, Z0 + .1), (xs[1] - .3, Y1 - 1.5, Z1 - .1)))

bm = bmesh.new()                                                     # running lights and floods
for p, m in (((61, YA, 0), RED), ((-67, YA, 0), GREEN), ((0, YA, RING + 9.6), WHITE)):
    cbox(bm, T(*p), (.7, .7, .7), m, .1)
bar(bm, (0, YA, RING + 8), (0, YA, RING + 9.6), .5, METAL)
for x in (-12, 12):
    for s in (-1, 1):
        work_light(bm, (x, YA + s * 11.6, 9.5), (x / 12 * .7, s * .6, -.5), (x, YA + s * 8, 9), 1.8, lamps)
finish(bm, "Lights", root)
for ob in masters:
    bpy.data.objects.remove(ob)
unwrap(root)

# ---------------------------------------------------------------- clips
clip(radar, "Idle", "rotation_euler", [(1, (0, 0, 0)), (LOOP + 1, (0, 0, 4 * math.pi))], "LINEAR")
h = V(gantry.location)
clip(gantry, "Idle", "location", [(1, h), (200, h + V((20, 0, 0))), (241, h + V((20, 0, 0))), (440, h), (LOOP + 1, h)])
for item, reach, name in clips:
    if name.endswith("Gangway"):
        for ob in item:                                              # each sleeve carries the next
            h = V(ob.location)
            clip(ob, name, "location", [(1, h), (75, h + V((0, reach / 3, 0)))])
    elif name.endswith("Clamps"):
        for ram, jaw, s in item:
            h, j = V(ram.location), V(jaw.location)
            clip(ram, name, "location", [(1, h), (50, h + V((0, reach + .15, 0)))])
            clip(jaw, name, "location", [(1, j), (50, j), (70, j + V((0, 0, -s * .60)))])
    else:
        h = V(item.location)
        clip(item, name, "location", [(1, h), (60, h + V((0, reach, 0)))])
for ob, s, tag in doors:
    h = V(ob.location)
    clip(ob, f"{tag}_Open", "location", [(1, h), (75, h + V((s * BW / 2, 0, 0)))])
scene.frame_set(1)
export("finders_wharf", root)
tally("station", root)
print("CHECK units", tally_of)

# ---------------------------------------------------------------- pictures
cam = space(scene, .30)
key, rim_sun, fill = suns()
for i, (p, d) in enumerate(lamps):
    light(f"Flood_{i}", "SPOT", 9000, (1, .74, .48), p, d, shadow_soft_size=.4, spot_size=math.radians(80), spot_blend=.7)
for x in (-31, 31):
    light("BayGlow", "POINT", 900, (1, .82, .62), (x, Y1 - 6, 2), shadow_soft_size=.6)
station_set = visible(root)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "finders_wharf.blend"))


def guest(file, places):
    """Vehicles for the pictures only: one import, then shared copies."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(HERE, file))
    new = [o for o in bpy.data.objects if o not in before]
    bpy.context.view_layer.update()
    out = []
    for M in places:
        for o in new:
            if o.type == "MESH" and not is_data(o):
                c = link(bpy.data.objects.new("guest", o.data), None)
                c.matrix_world = M @ o.matrix_world
                out.append(c)
    for o in new:
        o.hide_render = True
    return out


DOCKED = [f"Berth_0{n}_{w}" for n in (1, 2) for w in ("Gangway", "Clamps", "Service")]
OPEN = ["Bay_01_Open", "Bay_02_Open"]
# name, view direction or None, (camera, target, lens) or None, clips, guests shown
SHOTS = (("15_station_hero", (-.62, .70, -.34), None, OPEN, False), ("16_station_top", None, None, [], False),
         ("17_station_docked", (.52, -.76, -.40), None, DOCKED, True), ("18_station_berth", None, ((-30, 74, 30), (24, 18, 0), 30), [], "arriving"),
         ("18b_station_bay", None, ((-31 + 15, -86, 4), (-31, -48, -.5), 50), OPEN, True))
guests, shifted = [], 0
for name, view, eye, active, crowd in SHOTS:
    if not wanted(name):
        continue
    if crowd and not guests:
        guests = guest("borrowed_fortune.glb", [T(bx, REST_Y, 0) for bx in BERTHS]) + guest("loose_change.glb", [T(-31, Y0 + 5.4, Z0 + 2.34) @ Matrix.Rotation(math.pi, 4, "Z")])
    for o in guests:
        o.hide_render = not crowd
        o.location.y += {True: 0, False: 0, "arriving": 20}[crowd] - shifted                 # one ship still nosing in
    shifted = 20 if crowd == "arriving" else 0
    play(*active)
    scene.frame_set(75 if active else 1)
    v = V(view or (V(eye[1]) - V(eye[0]) if eye else (0, 0, -1))).normalized()
    side = v.cross(V((0, 0, 1)))
    side = side.normalized() if side.length > .01 else V((0, 1, 0))
    toward(key, v * .55 + side * .62 + V((0, 0, -.55)))
    toward(rim_sun, v * -.6 - side * .6 + V((0, 0, .05)))
    toward(fill, v)
    if eye:
        cam.location, cam.data.lens = eye[0], eye[2]
        toward(cam, v)
    else:
        cam.data.lens = 60
        frame_on(cam, station_set + (guests if crowd else []), view, 1.04, 0)
    render(name)
