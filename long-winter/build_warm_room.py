"""Builds the warm room of the Long Winter: long_winter_warm_room.glb. It is an extra of this ship, between the two airlocks.

    python tools/run_blender.py --shape long-winter/build_warm_room.py <out folder>

Whoever the ship has found comes in here. From the inner door of the lock it is seven steps to the hearth, and everything on the way stands ready. The fire holds the light; the edges of the room fall off.
Over the two litters hangs plain white light, so that somebody who examines sees skin as it is. Ship_Origin lies at 0 (floor-plans/long-winter.json). Pictures: room_pictures.py.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import room  # noqa: E402
from room import *  # noqa: E402,F403
from room import bmesh, form, math, random  # noqa: E402

OUT = os.path.abspath(form.kit.ARGS[0])
KZ, F, BOW, AFT, LOCK_Y = -14.3, -13.93, -18.3, -3.5, -6.0
KEEL = [(10.2, KZ), (7.55, KZ + 4.6), (-7.55, KZ + 4.6), (-10.2, KZ), (-7.55, KZ - 4.6), (7.55, KZ - 4.6)]
LICHEN = add("Lichen", (.30, .33, .14), 0, .95)
COAL = add("Charred wood", (.022, .020, .019), 0, .9)
EXAM = add("Work light", (.96, .98, 1), 0, .5, 1.6, (.96, .98, 1))
SHEET = add("Warm linen", (.60, .585, .55), 0, .9, look="woven")
root = empty("LongWinterWarmRoom", None)
empty("Ship_Origin", root)
up = lambda x, y, z=0: V((x, y, F + z))                                            # noqa: E731
at = lambda x, y, z=0, turn=0: Matrix.Translation((x, y, F + z)) @ Matrix.Rotation(math.radians(turn), 4, "Z")      # noqa: E731

# ================================================================ the shell
S = Shell(KEEL, F, BOW, AFT)
ROW = (-17.9, -15.8, -13.6, -11.4, -9.2, -3.85)
WINDOWS = (-16.9, -14.7, -12.5, -10.3)
way_in = [(-.9, F + SILL), (.9, F + SILL), (.9, F + 2.35), (-.9, F + 2.35)]
bm = S.build([(a, y - .72, y + .72, F + 1.01, F + 2.55) for a in (30, 150) for y in WINDOWS], [way_in], floor=WORNWOOD)
carve(bm, [box_planes(*sorted((s * 7.0, s * 9.9)), LOCK_Y - 1.1, LOCK_Y + 1.1, F - .01, F + 2.56) for s in (1, -1)])
finish(bm, "Walls", root)
S.collide(root, skip=(30, 150))
for s, a in ((1, 30), (-1, 150)):                                              # the leaning sides leave the way to the locks free
    k = S.side(a)
    o, i, q = S.b.o, S.b.i, (k + 1) % len(S.b.o)
    for n, (y0, y1) in enumerate(((BOW, LOCK_Y - 1.1), (LOCK_Y + 1.1, AFT))):
        kit.collider(f"Collision_Side_{'P' if s > 0 else 'S'}_{n + 1}", root, [(x, y, z) for x, z in (o[k], o[q], i[k], i[q]) for y in (y0, y1)])

bm = bmesh.new()
r = random.Random(8)
W = .32
half = S.half(F + .02) - .02
for i in range(int(2 * half / W) + 1):                                         # old planks, worn pale where people walk, sit and drag a sledge
    x, y = -half + W * (i + .5), AFT
    if x + W / 2 > half:
        break
    while y > BOW + .05:
        l = min(r.uniform(1.6, 3.2), y - BOW)
        n = len(bm.faces)
        rbox(bm, (x, y - l / 2, F), (W - .006, l - .006, layers.step(3)), WOOD, soft=0)
        bm.faces.ensure_lookup_table()
        d = math.hypot(x, y - l / 2 + 11.2)
        tint(bm.faces[n:], r.uniform(.70, .95) * (1.18 if abs(y - l / 2 - LOCK_Y) < 1.3 or d < 3.2 or abs(x) < .9 else .85), bm)
        y -= l
finish(bm, "Floor", root)
bm = bmesh.new()
for s in (-1, 1):
    for dy in (-.27, .27):                                                     # two runners have worn their tracks into the wood
        for k in range(9):
            w = r.uniform(.045, .075)
            rbox(bm, (s * (8.0 - k * .5), LOCK_Y + dy + r.uniform(-.012, .012) - .02 * k, F + layers.step(3)), (r.uniform(.44, .52), w, layers.step(1)), NEWWOOD, soft=0)
    rbox(bm, (s * 8.02, LOCK_Y, F + layers.step(3)), (.98, 1.9, .012), RUBBER, soft=0)        # the grate for the snow
    for k in range(11):
        rbox(bm, (s * (7.58 + k * .088), LOCK_Y, F + .012 + layers.step(3)), (.012, 1.86, .012), BARE, soft=0)
finish(bm, "Floor_Ways", root)

bm = bmesh.new()                                                               # ribs, boards, felt
TOP = max(z for _, z in S.i)
H = TOP - F
for y in ROW:
    for a in (30, 150):
        st = S.steep(a)
        rbox(bm, (0, 0, -.02), (.26, H * st + .04, .15), SLATE_IN, m=S.on(a, y, F + H / 2), soft=.025)
        rbox(bm, (0, 0, .12), (.13, H * st - .1, .03), TIDY, m=S.on(a, y, F + H / 2), soft=.01)
    rbox(bm, (0, y, TOP - .15), (S.half(TOP - .1) * 2, .26, .17), SLATE_IN, soft=.025)
    rbox(bm, (0, y, TOP - .17), (S.half(TOP - .1) * 2 - .2, .14, .03), WOOD, soft=.008)
for a in (30, 150):
    st = S.steep(a)
    for y0, y1 in zip(ROW[:4], ROW[1:5]):
        y0, y1 = y0 + .13, y1 - .13
        mid, w = (y0 + y1) / 2, y1 - y0
        for i in range(5):
            rbox(bm, (0, 0, 0), (w - .01, .17 * st, .022), TIDY, m=S.on(a, mid, F + .10 + i * .185), soft=.006)
        for z0, z1 in ((2.72, 3.18), (3.22, 3.66)):
            for i in range(3):
                dome(bm, S.on(a, y0 + w * (i + .5) / 3, F + (z0 + z1) / 2, -.005), w / 3 - .015, (z1 - z0) * st - .012, .055, CREAM, .35, i, 8, .002, .0)
        edge_frame(bm, S.on(a, mid, F + 1.78), 1.44, 1.54 * st, WOOD, .065, .055)
    for y0, y1, z0, z1 in ((ROW[4] + .13, LOCK_Y - 1.24, .1, 3.6), (LOCK_Y + 1.24, ROW[5] - .13, .1, 3.6), (LOCK_Y - 1.2, LOCK_Y + 1.2, 2.75, 3.6)):       # round the lock: boards from top to bottom, which can be washed
        n = max(1, round((z1 - z0) / .185))
        for i in range(n):
            rbox(bm, (0, 0, 0), (y1 - y0 - .01, (z1 - z0) / n * st * .96, .022), TIDY, m=S.on(a, (y0 + y1) / 2, F + z0 + (z1 - z0) * (i + .5) / n), soft=.006)
WALL = {"A": lambda x, z, off=0: Matrix.Translation((x, AFT - off, F + z)) @ Matrix(((1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1))),
        "B": lambda x, z, off=0: Matrix.Translation((x, BOW + off, F + z)) @ Matrix(((-1, 0, 0, 0), (0, 0, 1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))}
for side in "AB":
    for i in range(20):
        z = .10 + i * .185
        x1 = S.half(F + z + .17) - .03
        for a, b in (((-x1, x1),) if side == "A" or z > 2.45 else ((-x1, -1.05), (1.05, x1))):
            rbox(bm, (0, 0, 0), (b - a, .175, .022), TIDY, m=WALL[side]((a + b) / 2, z + .085), soft=.006)
for s in (-1, 1):
    rbox(bm, (0, 0, 0), (.13, 2.49, .05), WOOD, m=WALL["B"](s * .965, 1.245), soft=.015)
rbox(bm, (0, 0, 0), (1.8, .14, .05), WOOD, m=WALL["B"](0, 2.42), soft=.015)
finish(bm, "Frames", root)

bm = bmesh.new()                                                               # the way in from each lock: an upright frame in the leaning wall. Its door belongs to the hull
for s in (-1, 1):
    for d in (-1, 1):
        rbox(bm, (s * 8.58, LOCK_Y + d * .925, F), (.20, .55, 2.62), SLATE_IN, soft=.015)
        loft(bm, [[V((s * x, LOCK_Y + d * y, F + z)) for x, z in ((8.50, .0), (8.50, 2.62), (7.85, 2.62), (7.85, 2.5), (8.46, 1.35), (8.46, 0))] for y in (1.08, 1.20)], [WOOD] * 1, (WOOD, WOOD))
        rbox(bm, (s * 8.47, LOCK_Y + d * .70, F), (.035, .09, 2.43), SAFETY, soft=.008)
    rbox(bm, (s * 8.58, LOCK_Y, F + 2.35), (.20, 1.30, .27), SLATE_IN, soft=.015)
    rbox(bm, (s * 8.47, LOCK_Y, F + 2.36), (.035, 1.30, .09), SAFETY, soft=.008)
    rbox(bm, (s * 8.19, LOCK_Y, F + 2.56), (.66, 2.16, .06), WOOD, soft=.015)
    for d in (-1, 1):                                                          # a line to hold on to, high and low
        for z, q in ((.90, .021), (.58, .017)):
            rail(bm, [(s * 8.40, LOCK_Y + d * .80, F + z), (s * 8.40, LOCK_Y + d * 1.04, F + z)], q, out=(-s, 0, 0))
finish(bm, "Lock_Frames", root)
for s in (-1, 1):
    for d in (-1, 1):
        solid(f"Collision_Lock_{'P' if s > 0 else 'S'}_{'A' if d > 0 else 'F'}", root, (s * 8.58, LOCK_Y + d * .93, F + 1.3), (.2, .55, 2.6))

# ================================================================ the hearth
HX, HY = 0, -11.2
bm = bmesh.new()
n = 18
for c in range(3):                                                             # three rings of stones, none like the next
    for k in range(n):
        a = math.tau * (k + .5 * (c % 2)) / n + r.uniform(-.02, .02)
        q = len(bm.faces)
        w = math.tau * 1.16 / n * r.uniform(.90, .985)
        rbox(bm, (0, 0, 0), (.44 + r.uniform(-.03, .03), w, .135 if c < 2 else .11), STONE, m=at(HX + 1.16 * math.cos(a), HY + 1.16 * math.sin(a), c * .137) @ Matrix.Rotation(a + r.uniform(-.03, .03), 4, "Z"), soft=.022)
        bm.faces.ensure_lookup_table()
        tint(bm.faces[q:], r.uniform(.62, 1.0), bm)
lathe(bm, at(HX, HY), [(.0, 1.0), (.20, 1.0), (.24, .2)], [COAL] * 2, (None, COAL), 24)
for k in range(46):                                                            # embers, with ash on them
    a, d = r.uniform(0, math.tau), .74 * math.sqrt(r.random())
    s = r.uniform(.045, .10)
    rbox(bm, (0, 0, 0), (s, s * r.uniform(.6, 1), s * .7), EMBER if d < .50 and k % 3 else COAL, m=at(HX + d * math.cos(a), HY + d * math.sin(a), .235) @ Matrix.Rotation(r.uniform(0, 6), 4, "Z") @ Matrix.Rotation(r.uniform(-.4, .4), 4, "X"), soft=s * .25)
for k in range(5):
    a = math.tau * k / 5 + .3
    lathe(bm, pointing(up(HX + .52 * math.cos(a), HY + .52 * math.sin(a), .30), (-math.cos(a + .25), -math.sin(a + .25), .42)), [(0, .055), (.05, .066), (.30, .060), (.50, .050), (.60, .02)], [WORNWOOD, WORNWOOD, COAL, EMBER], (WORNWOOD, EMBER), 9)
for k in range(15):                                                            # lichen on the side that gets no heat
    a = r.uniform(0, math.tau)
    dome(bm, at(HX + 1.385 * math.cos(a), HY + 1.385 * math.sin(a), r.uniform(.08, .33)) @ Matrix.Rotation(a, 4, "Z") @ Matrix.Rotation(math.radians(90), 4, "Y"), r.uniform(.05, .13), r.uniform(.06, .17), .016, LICHEN, .9, k, 7, .004)
finish(bm, "Hearth", root)
solid("Collision_Hearth", root, up(HX, HY, .22), (2.3, 2.3, .44))
bm = bmesh.new()                                                               # the hood takes the heat to every cabin aboard
m = at(HX, HY)
lathe(bm, m, [(2.02, 1.16), (2.14, 1.24), (2.20, 1.24), (2.86, .40), (H - .02, .40)], [SLATE_IN] * 4, n=12)
lathe(bm, m, [(2.02, 1.155), (2.78, .36)], [COAL], (None, COAL), 12)
for z, q in ((2.05, 1.20), (2.16, 1.262), (2.95, .415), (3.45, .415)):
    lathe(bm, m, [(z, q - .02), (z, q), (z + .045, q), (z + .045, q - .02)], [BARE] * 3, n=12)
for k in range(3):
    a = math.radians(90 + 120 * k)
    tube(bm, up(HX + 1.16 * math.cos(a), HY + 1.16 * math.sin(a), .36), up(HX + 1.14 * math.cos(a), HY + 1.14 * math.sin(a), 2.08), .028, FRAME, 10)
for z in (1.52,):                                                              # a ring round it, where wet mittens, socks and boots hang
    pipe_run(bm, [up(HX + 1.215 * math.cos(a), HY + 1.215 * math.sin(a), z) for a in np.linspace(0, math.tau, 49)], .014, BARE, 8)
pipe_run(bm, [up(HX, HY, 2.5), up(HX, HY, 1.16)], .010, FRAME, 7)                # the pot on its chain
pipe_run(bm, [up(HX + .21 * math.cos(a), HY, .86 + .27 * math.sin(a)) for a in np.linspace(0, math.pi, 13)], .009, FRAME, 7)
lathe(bm, at(HX, HY, .58), [(0, .12), (.03, .20), (.12, .245), (.24, .23), (.27, .215), (.285, .23), (.285, .20), (.25, .195)], [FRAME] * 7, (FRAME, LEATHER), 26)
finish(bm, "Hearth_Hood", root)
solid("Collision_Hood", root, up(HX, HY, 2.95), (1.7, 1.7, 1.6))
bm = bmesh.new()
for k, mat in enumerate((OCHRE, CREAM, BLUEWOOL, WOOL, FELT, CREAM, BLUEWOOL, FELT)):       # mittens and socks, drying
    a = math.radians(-78 + k * 11.5)
    dome(bm, pointing(up(HX + 1.24 * math.cos(a), HY + 1.24 * math.sin(a), 1.36), (math.cos(a), math.sin(a), 0)) @ Matrix.Rotation(r.uniform(-.12, .12), 4, "Z"), .11, .25, .05, mat, .8, k, 8, .004)
for k in range(2):
    a = math.radians(38 + k * 21)
    boots(bm, at(HX + 1.25 * math.cos(a), HY + 1.25 * math.sin(a), 1.62, math.degrees(a)) @ Matrix.Rotation(math.pi, 4, "X") @ Matrix.Translation((0, 0, .03)), (LEATHER, BLUEWOOL)[k], .95, k)
finish(bm, "Hearth_Drying", root)
bm = bmesh.new()                                                               # steam over the pot
for k, (x, y, z, q) in enumerate(((.02, .03, .90, .9), (-.05, -.02, .98, 1.1), (.06, -.05, 1.06, .8))):
    lathe(bm, at(HX + x, HY + y, z), [(i * .11 * q, (.05 + .05 * i * q) * (1 + .25 * math.sin(i * 2.1 + k))) for i in range(8)], [STEAM] * 7, n=14)
finish(bm, "Steam", root)

# ================================================================ where people sit: low round the fire, higher behind, and one place to lie
seat_n = [0]


def bench(name, c, turn, l, high, deep, cloth, back=False, things=()):
    """A bench whose front looks along -Y of its own frame. Hands have rounded its front edge and worn it pale."""
    m = at(c[0], c[1], 0, turn)
    bm = bmesh.new()
    for s in (-1, 1):
        rbox(bm, (s * (l / 2 - .22), 0, 0), (.07, deep - .1, high - .045), SLATE_IN, m=m, soft=.018)
    rbox(bm, (0, .06, high * .38), (l - .44, .05, .09), WORNWOOD, m=m, soft=.014)
    rbox(bm, (0, 0, high - .045), (l, deep, .045), WORNWOOD, m=m, soft=.02)
    rbox(bm, (0, -deep / 2 + .012, high - .042), (l * .86, .05, .040), POLISHED, m=m, soft=.018)
    n = max(1, round(l / .85))
    for i in range(n):
        dome(bm, m @ Matrix.Translation((-l / 2 + l * (i + .5) / n, .03, high)), l / n - .03, deep - .10, .05, cloth[i % len(cloth)], .5, 50 + i + int(l * 10 + turn), 12, .004)
    if back:
        for i in range(3):
            rbox(bm, (0, deep / 2 - .02 + i * .014, high + .16 + i * .17), (l - .08, .03, .12), WORNWOOD, m=m, soft=.012)
        for s in (-1, 0, 1):
            rbox(bm, (s * (l / 2 - .2), deep / 2 + .03, high - .05), (.06, .05, .68), SLATE_IN, m=m, soft=.012)
    for kind, x, mat, sd in things:
        q = m @ Matrix.Translation((x, .04, high + .045))
        if kind == "folded":
            folded(bm, q @ Matrix.Rotation(r.uniform(-.1, .1), 4, "Z"), .46, .36, .11, mat, 3, sd, WOOL if mat != WOOL else CREAM)
        elif kind == "pillow":
            dome(bm, q @ Matrix.Translation((0, .10, .02)) @ Matrix.Rotation(math.radians(38), 4, "X"), .46, .36, .13, mat, .8, sd, 12, .006)
        elif kind == "mug":
            mug(bm, (0, 0, 0), mat, sd * 30, m=q)
        elif kind == "shawl":                                                  # somebody has got up and left it
            dome(bm, q @ Matrix.Rotation(.5, 4, "Z"), .58, .40, .09, mat, .9, sd, 16, .020)
    finish(bm, name, root)
    kit.collider(f"Collision_{name}", root, [m @ V(p) for p in kit.box_points((0, .02, high / 2), (l, deep, high))])
    for i in range(n):
        seat_n[0] += 1
        e = empty(f"Seat_{seat_n[0]:02d}", root, tuple(m @ V((-l / 2 + l * (i + .5) / n, 0, high + .04))), turn)
        e["height"] = round(high + .04, 2)


def ring(angle, d):
    a = math.radians(angle)
    return (HX + d * math.cos(a), HY + d * math.sin(a)), angle - 90


p, t = ring(150, 2.55)                                                         # 42 cm: who is tired gets up from it without help
bench("Bench_Low_01", p, t, 2.5, .42, .58, (FELT, BAFFLE, FELT), things=(("folded", .92, CREAM, 1), ("mug", -.35, ENAMEL, 2)))
p, t = ring(210, 2.55)
bench("Bench_Low_02", p, t, 2.5, .42, .58, (BAFFLE, FELT, BAFFLE), things=(("shawl", -.75, WOOL, 3), ("mug", .2, CORAL, 4)))
p, t = ring(330, 2.55)
bench("Bench_Low_03", p, t, 2.5, .42, .58, (FELT, FELT, BAFFLE), things=(("folded", -.95, BLUEWOOL, 5), ("pillow", .85, CREAM, 6)))
p, t = ring(272, 2.35)
bench("Stool_01", p, t + 8, .74, .28, .44, (OCHRE,))                            # for children, and for feet
p, t = ring(180, 4.05)                                                         # 52 cm with a back: for long legs and stiff knees
bench("Bench_High_01", p, t, 2.5, .52, .56, (BLUEWOOL, FELT, BLUEWOOL), True, things=(("pillow", .9, CREAM, 7), ("folded", -.9, FELT, 8)))
p, t = ring(0, 4.05)
bench("Bench_High_02", p, t, 2.5, .52, .56, (FELT, BLUEWOOL, FELT), True, things=(("folded", .95, CREAM, 9), ("folded", -.15, BAFFLE, 10)))

bm = bmesh.new()                                                               # the couch beside the fire: for whoever can't stand, with a back that rises and an arm to hold on both sides
c, t = ring(32, 2.75)
m = at(c[0], c[1], 0, t)
for s in (-1, 1):
    rbox(bm, (s * .80, 0, 0), (.08, .74, .375), SLATE_IN, m=m, soft=.018)
rbox(bm, (0, 0, .375), (2.10, .84, .05), WORNWOOD, m=m, soft=.02)
dome(bm, m @ Matrix.Translation((-.28, 0, .42)), 1.50, .78, .11, FELT, .4, 61, 16, .004)
q = m @ Matrix.Translation((.47, 0, .43)) @ Matrix.Rotation(math.radians(-34), 4, "Y")
rbox(bm, (.36, 0, -.02), (.74, .80, .04), WORNWOOD, m=q, soft=.015)
dome(bm, q @ Matrix.Translation((.36, 0, .02)), .72, .78, .11, FELT, .4, 62, 14, .004)
dome(bm, q @ Matrix.Translation((.53, 0, .12)), .30, .52, .11, CREAM, .8, 63, 12, .005)
dome(bm, m @ Matrix.Translation((-.72, .0, .52)), .62, .76, .075, CREAM, .7, 64, 16, .014)       # the blanket is turned down already
folded(bm, m @ Matrix.Translation((-.33, 0, .525)) @ Matrix.Rotation(math.radians(90), 4, "Z"), .78, .20, .05, WOOL, 2, 65)
for s in (-1, 1):
    pipe_run(bm, [m @ V(p_) for p_ in ((-.15, s * .41, .42), (-.13, s * .44, .66), (.35, s * .44, .70), (.52, s * .42, .52))], .020, CORD, 9)
finish(bm, "Couch", root)
kit.collider("Collision_Couch", root, [m @ V(p_) for p_ in kit.box_points((0, 0, .30), (2.1, .88, .60))])
e = empty("Lie_01", root, tuple(m @ V((-.2, 0, .53))), t)

# ================================================================ litters under white light, one for each lock
for s in (-1, 1):
    bm = bmesh.new()
    m = at(s * 5.4, LOCK_Y)
    for d in (-1, 1):                                                          # a sledge: the runners are worn bright
        pipe_run(bm, [m @ V((d * .30, y, z)) for y, z in ((-1.02, .22), (-.96, .09), (-.82, .03), (.82, .03), (.96, .09), (1.02, .22))], .022, BARE, 9)
        for y in (-.62, .62):
            tube(bm, m @ V((d * .30, y, .03)), m @ V((d * .26, y, .64)), .017, FRAME, 8)
        pipe_run(bm, [m @ V((d * .405, y, z)) for y, z in ((-.80, .70), (-.76, .79), (.76, .79), (.80, .70))], .016, CORD, 9)
        rbox(bm, (d * .385, 0, .655), (.05, 2.02, .06), NEWWOOD if s > 0 else WORNWOOD, m=m, soft=.018)
    for y in (-.62, 0, .62):
        rbox(bm, (0, y, .60), (.62, .05, .04), FRAME, m=m, soft=.008)
    tube(bm, m @ V((-.28, -.62, .30)), m @ V((.28, .62, .30)), .010, FRAME, 7)
    rbox(bm, (0, 0, .64), (.74, 2.0, .03), WORNWOOD, m=m, soft=.012)
    dome(bm, m @ Matrix.Translation((0, 0, .67)), .74, 1.98, .10, SHEET, .35, 70 + s, 18, .004)
    dome(bm, m @ Matrix.Translation((0, .76, .755)), .52, .32, .09, SHEET, .8, 72 + s, 12, .005)
    dome(bm, m @ Matrix.Translation((0, -.50, .755)), .76, .92, .06, CREAM, .7, 74 + s, 18, .012)
    folded(bm, m @ Matrix.Translation((0, .02, .77)) @ Matrix.Rotation(math.pi, 4, "Z"), .78, .20, .05, CREAM, 2, 76 + s, WOOL)
    for y in (-.25, -.7):
        strap(bm, m @ Matrix.Translation((0, y, .835)), .70)
    tube(bm, m @ V((-s * .30, .98, .10)), m @ V((-s * .30, .98, 1.78)), .012, BARE, 8)                  # a hook for a bag of warm salt water
    pipe_run(bm, [m @ V((-s * .30 + x, .98, z)) for x, z in ((0, 1.78), (.05, 1.84), (.11, 1.81), (.11, 1.76))], .007, BARE, 7)
    word = "P" if s > 0 else "S"
    finish(bm, f"Litter_{word}", root)
    solid(f"Collision_Litter_{word}", root, up(s * 5.4, LOCK_Y, .4), (.86, 2.1, .8))
    empty(f"Lie_{2 if s > 0 else 3:02d}", root, up(s * 5.4, LOCK_Y, .78), 0)
    empty(f"Stand_{1 if s > 0 else 2:02d}", root, up(s * 4.55, LOCK_Y, 0), 90 * s)
    bm = bmesh.new()                                                           # the lamp over it, on an arm that a hand can move
    tube(bm, up(s * 5.4, LOCK_Y, H), up(s * 5.4, LOCK_Y, 2.86), .020, BARE, 10)
    lathe(bm, at(s * 5.4, LOCK_Y, 2.60), [(0, .30), (.03, .31), (.10, .24), (.20, .09), (.27, .04)], [TIDY] * 4, (None, TIDY), 28)
    lathe(bm, at(s * 5.4, LOCK_Y, 2.60), [(.0, .285), (-.006, .27), (-.006, .001)], [FRAME, EXAM], n=28)
    pipe_run(bm, [up(s * 5.4 - .31, LOCK_Y, 2.64), up(s * 5.4 - .36, LOCK_Y, 2.56), up(s * 5.4 - .36, LOCK_Y + .0, 2.42)], .010, CORD, 7)
    finish(bm, f"Litter_Lamp_{word}", root)

# ================================================================ behind the litters: what is hot and ready
for s in (-1, 1):
    bm = bmesh.new()
    x = s * 3.55
    for d in (-1, 1):
        rbox(bm, (x + d * 1.13, AFT - .25, F), (.06, .50, 2.10), SLATE_IN, soft=.015)
    rbox(bm, (x, AFT - .025, F + .10), (2.2, .03, 1.95), DARKFELT, soft=0)
    rbox(bm, (x, AFT - .25, F), (2.2, .48, .10), SLATE_IN, soft=.01)
    rbox(bm, (x, AFT - .25, F + 2.08), (2.36, .54, .05), WOOD, soft=.018)
    for k in range(4):
        z = .10 + k * .49
        if k:
            rbox(bm, (x, AFT - .25, F + z - .03), (2.2, .46, .03), WORNWOOD, soft=.008)
            rbox(bm, (x, AFT - .47, F + z - .034), (2.2, .03, .038), POLISHED, soft=.012)
        pipe_run(bm, [up(x - 1.05, AFT - .10, z + .05), up(x + 1.05, AFT - .10, z + .05)], .018, BARE, 9)      # the hot pipe behind
        for c in range(4):
            if r.random() < .12:
                continue
            X = x + (c - 1.5) * .54 + r.uniform(-.015, .015)
            kind = (c + k * 3 + (s > 0)) % 5
            mat = (CREAM, FELT, CREAM, BAFFLE, BLUEWOOL)[kind]
            if k == 3:
                for j in range(3):                                            # towels, rolled
                    lathe(bm, pointing(up(X - .15 + j * .15, AFT - .44, z + .075), (0, 1, 0)), [(0, .05), (.005, .068), (.34, .068)], [SHEET] * 2, (SHEET, SHEET), 16)
            else:
                folded(bm, at(X, AFT - .27, z, r.uniform(-3, 3)), .46, .36, r.uniform(.24, .34), mat, 4 + kind % 3, k * 7 + c, WOOL if kind == 0 else None)
    finish(bm, f"Warmer_{'P' if s > 0 else 'S'}", root)
    solid(f"Collision_Warmer_{'P' if s > 0 else 'S'}", root, up(x, AFT - .25, 1.06), (2.34, .5, 2.12))

bm = bmesh.new()                                                               # hot water, and something to hold
for d in (-1, 0, 1):
    rbox(bm, (d * .74, AFT - .34, F), (.72, .56, .86), SLATE_IN, soft=.012)
    rbox(bm, (d * .74, AFT - .625, F + .12), (.66, .018, .70), TIDY, soft=.006)
    pipe_run(bm, [up(d * .74 - .09, AFT - .63, .70), up(d * .74 - .08, AFT - .665, .70), up(d * .74 + .08, AFT - .665, .70), up(d * .74 + .09, AFT - .63, .70)], .008, CORD, 7)
rbox(bm, (0, AFT - .35, F + .86), (2.34, .68, .045), POLISHED, soft=.02)
rbox(bm, (-.55, AFT - .86, F), (.9, .30, .20), WORNWOOD, soft=.016)                 # a step, so that children can serve themselves
C = .905
lathe(bm, at(-.80, AFT - .30, C), [(0, .15), (.03, .17), (.46, .17), (.50, .15), (.54, .06), (.58, .02), (.60, .03), (.62, .012)], [FRAME, ENAMEL, ENAMEL, BARE, BARE, BARE, WOOD], (None, WOOD), 28)
pipe_run(bm, [up(-.80, AFT - .46, C + .10), up(-.80, AFT - .54, C + .10), up(-.80, AFT - .56, C + .065)], .011, BARE, 8)
lever(bm, at(-.80, AFT - .50, C + .11), .32, CORAL)
for k in range(9):
    mug(bm, up(-.40 + (k % 5) * .125, AFT - .22 - .13 * (k // 5), C), (ENAMEL, CREAM, STONE, CREAM, CORAL, ENAMEL, BLUEWOOL, CREAM, STONE)[k] if k != 6 else SLATE_IN, 25 * k, False, .94)
for k in range(4):
    lathe(bm, at(.42, AFT - .25, C + k * .032), [(0, .05), (.012, .085), (.05, .10), (.05, .094), (.014, .07)], [CREAM if k % 2 else STONE] * 4, (None, STONE), 20)
for k in range(3):                                                             # jars: salt, dried berries, honey
    lathe(bm, at(.70 + k * .125, AFT - .20, C), [(0, .045), (.10, .050), (.115, .040)], [(CREAM, CORAL, OCHRE)[k]] * 2, (None, None), 16)
    lathe(bm, at(.70 + k * .125, AFT - .20, C + .112), [(0, .048), (.022, .046)], [WOOD], (WOOD, WOOD), 16)
rbox(bm, up(.72, AFT - .46, C), (.34, .22, .022), WORNWOOD, 8, .006)
dome(bm, at(.70, AFT - .46, C + .022, 20), .24, .15, .11, LEATHER, .9, 91, 12, .004)   # a loaf
finish(bm, "Counter", root)
solid("Collision_Counter", root, up(0, AFT - .35, .46), (2.34, .68, .92))

for s in (-1, 1):                                                              # hooks at two heights between warmer and lock
    bm = bmesh.new()
    x = s * 6.15
    for z, w, q in ((1.72, 2.1, 5), (1.12, 2.3, 5)):
        rbox(bm, (0, 0, 0), (w, .11, .03), POLISHED, m=WALL["A"](x, z, .018), soft=.01)
        for i in range(q):
            hook(bm, WALL["A"](x + (i - (q - 1) / 2) * .46, z, .048))
    for i, z, w, l, mat, hd in ((0, 1.72, .50, 1.0, BLUEWOOL, True), (1, 1.72, .50, 1.06, LEATHER, True), (4, 1.72, .46, .95, SAFETY, True), (2, 1.12, .32, .56, OCHRE, False), (3, 1.12, .40, .68, FELT, False)) if s > 0 else \
            ((0, 1.72, .48, 1.0, SAFETY, True), (3, 1.72, .50, 1.05, FELT, True), (1, 1.12, .36, .64, BLUEWOOL, False), (4, 1.12, .30, .52, CREAM, False)):
        hanging(bm, up(x + (i - 2) * .46, AFT - .12, z + .01), w, l, mat, i + 3 * s + 9, hood=hd, lining=CREAM)
    if s < 0:
        coil(bm, WALL["A"](x, 1.72, .05), .13, .010, 6)
    rbox(bm, (x, AFT - .25, F + .15), (2.1, .32, .025), WORNWOOD, soft=.006)
    for d in (-1, 1):
        rbox(bm, (x + d * .99, AFT - .25, F), (.04, .30, .15), FRAME, soft=.006)
    for i, (dx, mat, k) in enumerate(((-.85, LEATHER, 1.1), (-.42, RUBBER, 1.12), (.06, OCHRE, .72), (.36, BLUEWOOL, .78), (.82, LEATHER, 1.05))[:5 if s > 0 else 4]):
        boots(bm, at(x + dx, AFT - .26, .175), mat, k, 20 + i)
    finish(bm, f"Hooks_{'P' if s > 0 else 'S'}", root)
    solid(f"Collision_Hooks_{'P' if s > 0 else 'S'}", root, up(x, AFT - .18, .9), (2.3, .36, 1.8))

bm = bmesh.new()                                                               # a rack close to the fire: coats lent to people with thinner skins are warm when they put them on
X, Y = -2.05, -7.75
for d in (-1, 1):
    tube(bm, up(X + d * .62, Y, .02), up(X + d * .62, Y, 1.46), .020, FRAME, 10)
    rbox(bm, (X + d * .62, Y, F), (.06, .52, .04), FRAME, soft=.012)
rail(bm, [up(X - .66, Y, 1.46), up(X + .66, Y, 1.46)], .018, out=(0, 0, 1), every=9)
for dx, w, l, mat, sd in ((-.36, .44, .96, CREAM, 31), (.10, .42, .88, OCHRE, 32), (.44, .34, .62, BLUEWOOL, 33)):
    hanging(bm, up(X + dx, Y + .06, 1.46), w, l, mat, sd, lining=WOOL, face=(0, -1, 0))
finish(bm, "Coat_Rack", root)
solid("Collision_Coat_Rack", root, up(X, Y, .75), (1.4, .4, 1.5))

# ================================================================ bunks beside the way in, and seats below the windows
for s in (-1, 1):
    bm = bmesh.new()
    x0 = 1.34
    L, D = 2.06, .92
    y = BOW + .06 + D / 2
    for k in range(2):
        xc = s * (x0 + .06 + L / 2 + k * (L + .10))
        for lvl in (.40, 1.66):
            if lvl > 1 and abs(xc) + L / 2 > S.half(F + 2.5):
                continue
            rbox(bm, (xc, y, F + lvl - .07), (L, D, .07), WORNWOOD, soft=.012)
            rbox(bm, (xc, y + D / 2 - .01, F + lvl - .08), (L, .035, .16), POLISHED, soft=.014)
            dome(bm, at(xc, y - .01, lvl), L - .05, D - .06, .11, SHEET, .35, 80 + k, 16, .004)
            dome(bm, at(xc + s * .74, y, lvl + .09), .34, .58, .10, CREAM, .8, 82 + k, 12, .005)
            dome(bm, at(xc - s * .42, y, lvl + .09), 1.10, D - .05, .06, FELT if (k + (lvl > 1)) % 2 else BLUEWOOL, .7, 84 + k, 18, .012)
            folded(bm, at(xc + s * .16, y, lvl + .10, 90), D - .05, .22, .05, CREAM, 2, 86)
        for e in (-1, 1):
            X = xc + e * (L / 2 + .05)
            if e * s < 0 or k == 1:
                h = 2.72 if abs(X) < 5 else 2.2
                rbox(bm, (X, y, F), (.10, D, h), TIDY, soft=.015)
                rbox(bm, (X, y + D / 2, F), (.11, .05, h), WOOD, soft=.014)
    xr = s * (x0 + .06 + L + .05)
    rbox(bm, (s * (x0 + L + .11), y + D / 2 + .012, F + 2.50), (2 * L + .2, .045, .10), WOOD, soft=.014)
    for z in (.72, 1.02, 1.32):                                                # rungs on the post, and a drawn curtain of felt
        pipe_run(bm, [up(xr + d, y + D / 2 + e, z) for d, e in ((-.15, .03), (-.15, .07), (.15, .07), (.15, .03))], .013, CORD, 8)
    pts = [(s * (x0 + .12 + i * .016), y + D / 2 - .035 + .030 * math.sin(i * 1.25)) for i in range(34)]
    loft(bm, [[V((a, b + w, F + z)) for w in (-.004, .004) for a, b in (pts if w < 0 else pts[::-1])] for z in (1.60, 2.49)], [BAFFLE], (BAFFLE, BAFFLE))
    word = "P" if s > 0 else "S"
    finish(bm, f"Bunks_{word}", root)
    solid(f"Collision_Bunks_{word}", root, up(s * (x0 + L + .11), y, 1.25), (2 * L + .3, D, 2.5))
    for k in range(2):
        empty(f"Lie_{4 + k + (0 if s > 0 else 2):02d}", root, up(s * (x0 + .06 + L / 2 + k * (L + .10)), y, .52), 90 * s)
    bm = bmesh.new()                                                           # seats below the windows: the cold side, for whoever wants to be alone
    xw = S.half(F + .5) - .36
    for i, yy in enumerate(WINDOWS):
        if i == 0:
            continue
        rbox(bm, (s * xw, yy, F), (.58, 1.86, .34), TIDY, soft=.015)
        rbox(bm, (s * xw, yy, F + .34), (.66, 1.92, .045), WORNWOOD, soft=.018)
        dome(bm, at(s * xw, yy, .385), .58, 1.84, .06, (FELT, BAFFLE, BLUEWOOL)[i - 1], .4, 90 + i, 14, .004)
        seat_n[0] += 1
        empty(f"Seat_{seat_n[0]:02d}", root, up(s * xw, yy, .43), -90 * s)["height"] = .43
    dome(bm, at(s * (xw + .08), WINDOWS[2] + .62, .44, 8), .40, .46, .13, CREAM, .8, 95, 12, .006)
    folded(bm, at(s * xw, WINDOWS[3] - .55, .44, 90), .46, .38, .12, CREAM if s > 0 else FELT, 3, 96, WOOL)
    if s > 0:
        book(bm, at(s * (xw - .10), WINDOWS[2] - .25, .445, 24), .15, .21, .028, BLUEWOOL)
    finish(bm, f"Window_Seats_{word}", root)
    solid(f"Collision_Window_Seats_{word}", root, up(s * xw, -12.5, .2), (.66, 6.4, .42))
potted(root, 1, up(S.half(F + .5) - .40, WINDOWS[1] + .78, .385), "chard_young_fresh", turn=20)
potted(root, 2, up(-(S.half(F + .5) - .40), WINDOWS[3] + .78, .385), "basil_a_fresh", turn=80)

# ================================================================ overhead: the wide pipes that warm the ship start here
bm = bmesh.new()
for x in (-1.35, 1.35):
    tube(bm, up(x, BOW, 3.40), up(x, AFT, 3.40), .19, TIDY, 22)
    for y in ROW[1:5]:
        lathe(bm, Matrix.Translation(up(x, y - .07, 3.40)) @ Matrix.Rotation(math.radians(-90), 4, "X"), [(0, .195), (0, .215), (.14, .215), (.14, .195)], [CORAL] * 3, n=22)
    pipe_run(bm, [up(x, HY, 3.40), up(x * .6, HY, 3.36), up(x * .28, HY, 3.30)], .10, TIDY, 14)
finish(bm, "Ceiling_Pipes", root)
bm = bmesh.new()
for s, y in ((1, -13.6), (-1, -13.6), (1, -9.2), (-1, -9.2)):
    wall_light(bm, S.on(30 if s > 0 else 150, y, F + 1.62, .16), .11)
wall_light(bm, WALL["A"](0, 1.62, .03), .6)
wall_light(bm, WALL["B"](0, 2.62, .03), .5)
finish(bm, "Wall_Lights", root)
bm = bmesh.new()
for y in ROW:
    for a in (30, 150):
        rbox(bm, (0, 0, 0), (.14, .018, .006), LINE, m=S.on(a, y, F + .16, .15), soft=0)
finish(bm, "Way_Lights", root)
bm = bmesh.new()
for s in (-1, 1):
    q = S.on(30 if s > 0 else 150, -8.25, F + 1.5)
    rbox(bm, (0, 0, .03), (.62, .95, .18), SAFETY, m=q, soft=.02)
    rbox(bm, (0, 0, .205), (.54, .87, .014), TIDY, m=q, soft=.006)
    rbox(bm, (0, .30, .216), (.30, .05, .02), EMERGENCY, m=q, soft=.006)
    pipe_run(bm, [q @ V((.20, -.08, .21)), q @ V((.20, -.08, .255)), q @ V((.20, .08, .255)), q @ V((.20, .08, .21))], .009, CORAL, 7)
finish(bm, "Emergency_Cabinets", root)

# ================================================================ the door and the markers
door("Door_01", root, Matrix.Translation((0, BOW - .075, F)), 1.8, 2.35)
empty("Entry_01", root, up(0, BOW + .9), 180)
empty("Entry_02", root, up(7.4, LOCK_Y), -90)
empty("Entry_03", root, up(-7.4, LOCK_Y), 90)
empty("Stand_03", root, up(-.2, AFT - 1.25), 180)
e = empty("Effect_Steam", root, up(HX, HY, .9))
e = empty("Effect_Embers", root, up(HX, HY, .35))
solid("Trigger_01", root, up(HX, HY, 1.1), (8.4, 8.4, 2.2))


def lit(lamps):
    fire, warm = (1, .50, .22), (1, .74, .48)
    glow = room_lamps.joined(room_lamps.glowing("Hearth", "Fire"))
    for k in range(6):                                                         # low and round, so that it reaches faces from below and stops at the benches
        a = math.radians(60 * k + 30)
        lamps.add("Fire", glow, 34, color=fire, shape="point", surface="Hearth/Fire", power_loss="same", lift=.66, toward=V((math.cos(a), math.sin(a), .48)), sizes=(.16, .16))
    for s, word in ((1, "P"), (-1, "S")):
        lamps.add("Litter", room_lamps.glowing(f"Litter_Lamp_{word}", "Work light")[:1], 105, color=(1, .96, .90), shape="disc", toward=V((0, 0, -1)), cone=82, sizes=(.5, .5), alert="same", power_loss="dim")
    for q in room_lamps.glowing("Wall_Lights", "Lamp"):
        lamps.add("Wall", q, 7, color=warm, shape="strip", alert="dim", power_loss="off")
    lamps.add("Way", room_lamps.joined(room_lamps.glowing("Way_Lights", "Signal light")[:2]), 1.0, color=(1, .55, .28), power_loss="same", alert="red", sizes=(.03, 1.2))
    for q in room_lamps.glowing("Emergency_Cabinets", "Emergency light")[:2]:
        lamps.add("Emergency", q, 45, color=(.70, .84, 1), normal="off", alert="off", power_loss="on")


solid_room.close(root, also=[up(0, BOW - .6, 1.3)])
lamps = room_lamps.Lamps(root)
lit(lamps)
lamps.report()
write(os.path.join(OUT, "long_winter_warm_room.glb"), root)
