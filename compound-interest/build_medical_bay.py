"""Builds Compound Interest's medical bay, the House of Care: a quiet ward under the port-side windows.

Run through the fleet queue:  run_blender.py build_medical_bay.py [--draft] [--check] [--only 64_medical_bay,...]
Origin: centre of the floor, bow along -Y, the ship's side along +X. In the ship it lies at (14.55, -0.10, -2.95), on the
launch bay's deck and just aft of it, so the six ports over the beds are the six ports in the hull outside.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from build_ship import *  # noqa: E402,F403
from build_ship import MATS  # noqa: E402
import build_ship as ship  # noqa: E402
from build_engine_room import desk, doorway  # noqa: E402
import ombrey  # noqa: E402

PLACE = Vector((14.55, -.10, -2.95))
X0, X1, Y0, Y1, TALL = -4.55, 4.55, -7.0, 7.0, 2.80
BED = .62                                            # mattress top
BEDS = (-5.65, -3.55, -1.45, .65, 2.75)              # heads to the hull, 2.1 m apart, sized for people 1.9 m tall
GUEST = 5.55                                         # the wide, height-adjustable bed for other shapes
TREAT = Vector((-2.35, -.15, 0))                     # treatment bed
DIVIDE_X, DIVIDE_Y = -.95, -2.75                     # the isolation room fills the inner forward corner
AFT, FWD, INB, OUT = R(0, "Z"), R(180, "Z"), R(90, "Z"), R(-90, "Z")          # wall frames: local +y points at the wall


def cushion(bm, M, w, l, z0, z1, mat, soft=.06):
    """Mattress or pad: a slab with rounded shoulders, lying along local y."""
    rows = [(z0, -.02), (z0 + soft * .5, 0), (z1 - soft, 0), (z1 - soft * .3, -soft * .5), (z1, -soft * 1.5)]
    skin(bm, [[M @ Vector((x, y, z)) for x, y in chamfered(w / 2 + d, l / 2 + d, .09)] for z, d in rows], mat, mat)


def pillow(bm, M, w, mat):
    skin(bm, [[M @ Vector((x * k, y * k, z)) for x, y in chamfered(w / 2, .17, .07)] for z, k in ((0, .86), (.03, 1), (.08, 1), (.115, .80))], mat, mat)


def bed(bm, M, wide=.96, long=2.14, linen=0, guest=False):
    """Head end at local +y. A pedestal bed with lowered side rails, blanket and a lit head panel."""
    box(bm, M, (0, 0, .10), (wide * .62, long * .66, .20), STEEL)
    box(bm, M, (0, 0, .30), (wide * .46, long * .46, .24), CREAM)
    box(bm, M, (0, 0, .45), (wide, long, .07), BRASS)
    cushion(bm, M, wide - .04, long - .06, .485, BED, LINEN)
    cushion(bm, M @ T(0, -.36, 0), wide + .02, long * .62, .50, BED + .025, BURG if linen % 2 == 0 else CREAM)
    box(bm, M, (0, .30, BED + .035), (wide + .02, .22, .03), LINEN)
    pillow(bm, M @ T(0, long / 2 - .26, BED - .005), wide * .62, LINEN)
    for s in (-1, 1):                                # side rails, folded down
        beam(bm, M, (s * (wide / 2 + .04), -.35, .40), (s * (wide / 2 + .04), .75, .40), .035, BRASS)
        for y in (-.35, .20, .75):
            beam(bm, M, (s * (wide / 2 + .04), y, .40), (s * (wide / 2 - .02), y, .46), .03, BRASS)
    prism(bm, M @ T(0, 0, .72), chamfered(wide / 2, .28, .10), long / 2 - .02, long / 2 + .05, BURG)
    prism(bm, M @ T(0, 0, .56), chamfered(wide / 2 - .05, .16, .06), -long / 2 - .05, -long / 2 + .01, CREAM)
    if guest:                                        # lifting column and three pads that can be moved apart
        lathe(bm, [(.20, .10), (.20, .44)], BRASS, 12, M @ T(0, .55, 0))
        lathe(bm, [(.20, .10), (.20, .44)], BRASS, 12, M @ T(0, -.55, 0))
        for y in (-.45, .32):
            box(bm, M, (0, y, BED + .03), (wide + .03, .035, .035), BRASS)


def headwall(bm, y, n):
    """What each bed has on the wall: a reading lamp, quiet status bars, air, and a shelf for the patient's own things."""
    F = T(X1, y, 0) @ OUT                            # local y runs into the hull wall
    prism(bm, F @ T(0, 0, 1.36), chamfered(.62, .26, .06), -.10, -.03, CREAM)
    prism(bm, F @ T(-.28, 0, 1.40), chamfered(.24, .15, .03), -.13, -.09, SHADE)
    for i in range(3):
        box(bm, F, (-.30, -.135, 1.46 - i * .06), (.34 - .07 * ((n + i) % 3), .012, .022), (SOFT, GOLD, SOFT)[i])
    prism(bm, F @ T(.22, 0, 1.40), disc(.07, 14), -.14, -.09, BRASS)
    prism(bm, F @ T(.42, 0, 1.40), disc(.05, 12), -.13, -.09, BURG)
    box(bm, F, (0, -.11, 1.60), (1.0, .10, .04), BRASS)
    box(bm, F, (0, -.11, 1.572), (.92, .06, .02), LIGHT)
    box(bm, F, (.72, -.14, 1.02), (.34, .28, .03), BRASS)                        # shelf: cup, book, flower
    lathe(bm, [(.030, 0), (.036, .08), (.030, .08)], CREAM, 10, F @ T(.64, -.14, 1.035))
    if n % 2:
        box(bm, F, (.80, -.15, 1.06), (.13, .18, .035), BURG)
    else:
        lathe(bm, [(.035, 0), (.045, .05), (.022, .11)], BRASS, 10, F @ T(.80, -.12, 1.035))
        for q in range(3):
            beam(bm, F, (.80, -.12, 1.14), (.80 + .05 * (q - 1), -.12 - .03 * q, 1.28 + .03 * q), .010, LEAF)
            lathe(bm, [(.008, 0), (.026, .02), (.012, .04)], GOLD, 6, F @ T(.80 + .05 * (q - 1), -.12 - .03 * q, 1.28 + .03 * q))


def stool(bm, M):
    """A friend's seat: padded, with a low back, at the height an Ombrey sits comfortably."""
    lathe(bm, [(.22, 0), (.22, .03), (.05, .05), (.05, .40)], [BRASS, STEEL, STEEL], 12, M)
    skin(bm, [[M @ Vector((x * k, y * k, z)) for x, y in chamfered(.24, .22, .08)] for z, k in ((.39, .9), (.42, 1), (.47, 1), (.50, .90))], BURG, BURG)
    for s in (-1, 1):
        beam(bm, M, (s * .17, .20, .42), (s * .17, .25, .86), .03, BRASS)
    prism(bm, M @ T(0, 0, .80), chamfered(.23, .10, .05), .225, .275, BURG)


def shell(root):
    bm, glass = bmesh.new(), bmesh.new()
    W, L = X1 - X0, Y1 - Y0
    cx = (X0 + X1) / 2
    box(bm, I, (cx, 0, -.06), (W + .4, L + .4, .12), STEEL)
    for i in range(5):                               # warm floor in broad tiles, a lit line down the aisle
        for j in range(8):
            x0, y0 = X0 + i * W / 5, Y0 + j * L / 8
            box(bm, I, (x0 + W / 10, y0 + L / 16, .004), (W / 5 - .02, L / 8 - .02, .012), CREAM if 1 < i < 4 else TAN_)
    for s in (0, 1):
        box(bm, I, ((-.78, 1.72)[s], 0, .012), (.04, L - .3, .02), BRASS)
    box(bm, I, (cx, 0, TALL + .06), (W + .4, L + .4, .12), STEEL)
    box(bm, I, (cx, 0, TALL - .01), (W, L, .02), CREAM)
    for i in range(4):                               # vaulted ceiling: ribs with soft light between
        y = Y0 + 1.75 + i * 3.5
        for a, b in ((-4.45, -2.4), (-2.4, 0), (0, 2.4), (2.4, 4.45)):
            za, zb = (TALL - .05 - .22 * abs(v / 4.45) ** 2 for v in (a, b))
            beam(bm, I, (a, y - 1.75, za), (b, y - 1.75, zb), .13, BRASS)
        for x, w in ((-2.7, 1.3), (.45, 1.5), (3.1, 1.3)):
            box(bm, I, (x, y, TALL - .05), (w, 2.5, .05), LINEN)
            box(bm, I, (x, y, TALL - .085), (w * .55, 1.9, .03), LIGHT)
    # hull side: ribs, a padded lower wall and the six ports
    F = T(X1, 0, 0) @ OUT
    ports = [q + .0 for q in (-6.25, -3.75, -1.25, 1.25, 3.75, 6.25)]
    z0, z1 = 2.32 - .45, 2.32 + .45
    for a, b in ((0, z0), (z1, TALL)):
        box(bm, I, (X1 + .10, 0, (a + b) / 2), (.20, L + .4, b - a), STEEL)
    edges = [Y0 - .2] + [v for q in ports for v in (q - .30, q + .30)] + [Y1 + .2]
    for a, b in zip(edges[::2], edges[1::2]):
        box(bm, I, (X1 + .10, (a + b) / 2, 2.32), (.20, b - a, .90), CREAM)
    for q in ports:
        pane(glass, [(X1 + .16, q + a * .30, 2.32 + b * .45) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))], (0, 0, 1.5))
        for a in (-1, 1):
            box(bm, I, (X1 - .02, q + a * .33, 2.32), (.10, .06, 1.02), BRASS)
            box(bm, I, (X1 - .02, q, 2.32 + a * .48), (.10, .72, .06), BRASS)
    for i in range(7):
        y = Y0 + (i + .5) * 2
        prism(bm, F @ T(-y, 0, .62), chamfered(.97, .52, .10), -.05, .02, LINEN)
    box(bm, I, (X1 - .03, 0, 1.18), (.08, L, .06), BRASS)
    # inner wall and the two ends
    box(bm, I, (X0 - .10, 0, TALL / 2), (.20, L + .4, TALL), STEEL)
    G = T(X0, 0, 0) @ INB
    for i in range(7):
        y = Y0 + (i + .5) * 2
        for a, b, m in ((.62, .52, LINEN), (1.95, .72, CREAM)):
            prism(bm, G @ T(y, 0, a), chamfered(.97, b, .08), -.04, .02, m)
    box(bm, I, (X0 + .03, 0, 1.18), (.08, L, .06), BRASS)
    leaves = []
    for n, (F2, y) in enumerate(((T(0, 0, 0) @ AFT, Y1), (FWD, -Y0)), 1):        # a door aft to the lifts, one forward to the launch bay
        s = 1 if n == 1 else -1
        dx = .47 * s
        for x0, x1, h0, h1 in ((X0 * s, dx - .8 * s, 0, TALL), (dx + .8 * s, X1 * s, 0, TALL), (dx - .8 * s, dx + .8 * s, 2.3, TALL)):
            a, b = sorted((x0, x1))
            box(bm, F2, ((a + b) / 2, y + .10, (h0 + h1) / 2), (b - a, .20, h1 - h0), STEEL)
            if h0 == 0:
                prism(bm, F2 @ T((a + b) / 2, 0, .62), chamfered((b - a) / 2 - .14, .52, .10), y - .05, y + .02, LINEN)
                prism(bm, F2 @ T((a + b) / 2, 0, 1.95), chamfered((b - a) / 2 - .14, .72, .10), y - .05, y + .02, CREAM)
            hull(f"Collision_End_{n}_{'ABC'[(x0 != X0 * s) + (h0 > 0)]}", root, corners(a, b, y, y + .2, h0, h1, F2))
        leaves.append(doorway(bm, F2 @ T(dx, 0, 0), y, 0, root, n))
    return bm, glass, leaves


def isolation(bm, glass, root):
    """Isolation and small operations: solid to the waist, glazed above, one sliding door, its own table and lamp."""
    t = .10
    door = (-4.75, -3.55)                            # the opening, along y
    x = DIVIDE_X
    def panel(p, q):
        p, q = Vector((*p, 0)), Vector((*q, 0))
        d = (q - p)
        M = T(*p) @ Matrix.Rotation(math.atan2(d.y, d.x), 4, "Z")
        L = d.length
        box(bm, M, (L / 2, 0, .50), (L, t, 1.0), CREAM)
        box(bm, M, (L / 2, 0, .50), (L - .24, t + .04, .70), LINEN)
        box(bm, M, (L / 2, 0, 1.03), (L, t + .06, .06), BRASS)
        box(bm, M, (L / 2, 0, 2.38), (L, t + .06, .06), BRASS)
        box(bm, M, (L / 2, 0, 2.60), (L, t, .40), CREAM)
        n = max(round(L / 1.1), 1)
        for i in range(n + 1):
            box(bm, M, (min(max(L * i / n, .04), L - .04), 0, 1.70), (.08, t + .02, 1.34), BRASS)
        pane(glass, [M @ Vector(v) for v in ((0, 0, 1.05), (L, 0, 1.05), (L, 0, 2.36), (0, 0, 2.36))], M @ Vector((L / 2, 5, 1.7)))
        hull(f"Collision_Isolation_{len([c for c in root.children if 'Isolation' in c.name]) + 1}", root, [M @ v for v in corners(0, L, -t / 2, t / 2, 0, TALL)])
    panel((X0, DIVIDE_Y), (x, DIVIDE_Y))
    panel((x, Y0), (x, door[0]))
    panel((x, door[1]), (x, DIVIDE_Y))
    box(bm, I, (x, sum(door) / 2, 2.52), (t, door[1] - door[0], .56), CREAM)
    box(bm, I, (x + .07, sum(door) / 2, 2.36), (.05, .5, .06), GOLD)
    hull("Collision_IsolationHead", root, corners(x - .05, x + .05, *door, 2.24, TALL))
    c = bmesh.new()
    M = T(x + .10, 0, 0) @ R(90, "Z")
    prism(c, M @ T(sum(door) / 2, 0, 1.12), chamfered(.62, 1.10, .03), -.025, .025, CREAM)
    prism(c, M @ T(sum(door) / 2, 0, 1.55), chamfered(.36, .48, .10), -.035, .035, BRASS)
    prism(c, M @ T(sum(door) / 2, 0, 1.55), chamfered(.31, .43, .08), -.040, .040, LIGHT)
    box(c, M, (sum(door) / 2 - .48, -.05, 1.05), (.04, .05, .40), BRASS)
    slide = finish(c, "IsolationDoor", root, (x + .10, sum(door) / 2, 1.12))
    hull("Collision_IsolationDoor", slide, corners(-.03, .03, -.62, .62, -1.1, 1.1))
    empty("Entry_03", root, .5, (x, sum(door) / 2, 0), forward=(1, 0, 0))
    cx, cy = -2.75, -5.0                             # the operating table, lying fore and aft
    lathe(bm, [(.42, 0), (.42, .05), (.16, .09), (.14, .62), (.26, .74)], [BRASS, STEEL, CREAM, BRASS], 16, T(cx, cy, 0))
    box(bm, I, (cx, cy, .77), (.70, 2.06, .06), BRASS)
    cushion(bm, T(cx, cy, 0), .70, 2.04, .80, .92, LINEN)
    pillow(bm, T(cx, cy + .84, .905), .42, LINEN)
    hull("Collision_OperatingTable", root, corners(cx - .36, cx + .36, cy - 1.04, cy + 1.04, 0, .95))
    lathe(bm, [(.10, TALL - .02), (.10, TALL - .20)], BRASS, 12, T(cx, cy, 0))
    beam(bm, I, (cx, cy, TALL - .22), (cx + .5, cy + .12, 2.36), .05, CREAM)
    beam(bm, I, (cx + .5, cy + .12, 2.36), (cx + .1, cy + .1, 2.18), .045, CREAM)
    lathe(bm, [(.42, 2.14), (.46, 2.09), (.46, 2.05), (.40, 2.03)], [CREAM, BRASS, BRASS], 8, T(cx + .1, cy + .1, 0))
    lathe(bm, [(.34, 2.035), (.34, 2.02)], LIGHT, 8, T(cx + .1, cy + .1, 0))
    G = T(X0, 0, 0) @ INB                            # cabinet and basin along the inner wall
    box(bm, G, (-5.0, -.26, .45), (3.2, .50, .90), CREAM)
    box(bm, G, (-5.0, -.27, .92), (3.24, .54, .04), BRASS)
    for i in range(4):
        box(bm, G, (-6.2 + i * .8, -.52, .48), (.74, .03, .74), LINEN)
        box(bm, G, (-6.2 + i * .8, -.55, .72), (.24, .03, .03), BRASS)
    lathe(bm, [(.17, .93), (.20, .96), (.17, .965), (.13, .945)], BRASS, 16, G @ T(-6.2, -.26, 0), closed=True)
    box(bm, G, (-4.6, -.24, 1.02), (.60, .30, .14), SHADE)
    for i in range(4):
        lathe(bm, [(.035, .94), (.045, .96), (.045, 1.10), (.025, 1.13)], [BRASS, (BURG, CREAM)[i % 2], BRASS], 10, G @ T(-5.55 + i * .13, -.22, 0))
    hull("Collision_IsolationCabinet", root, corners(-6.62, -3.38, -.55, 0, 0, .95, G))


def treatment(bm, root):
    """The treatment bed and its scanner: an arch on floor rails that passes over the patient from head to foot."""
    M = T(*TREAT) @ R(90, "Z")                       # head end toward the inner wall
    lathe(bm, [(.40, 0), (.40, .05), (.20, .10), (.18, .46), (.30, .55)], [BRASS, STEEL, CREAM, BRASS], 16, M)
    box(bm, M, (0, 0, .58), (.80, 2.20, .06), BRASS)
    cushion(bm, M, .80, 2.18, .61, .74, LINEN)
    pillow(bm, M @ T(0, .86, .725), .46, BURG)
    box(bm, M, (0, 0, .50), (.70, 1.7, .10), CREAM)
    for s in (-1, 1):
        box(bm, M, (s * .64, 0, .03), (.12, 2.7, .06), STEEL)                    # rails
        box(bm, M, (s * .64, 0, .065), (.05, 2.7, .02), BRASS)
        for y in (-1.38, 1.38):
            box(bm, M, (s * .64, y, .07), (.18, .08, .14), BRASS)
    hull("Collision_TreatmentBed", root, corners(-.40, .40, -1.10, 1.10, 0, .78, M))
    c = bmesh.new()
    arch, inner = [], []
    for i in range(13):
        a = math.pi * i / 12
        arch.append((-.86 * math.cos(a), .78 + .92 * math.sin(a)))
        inner.append((-.66 * math.cos(a), .78 + .74 * math.sin(a)))
    arch, inner = [(-.86, .10)] + arch + [(.86, .10)], [(-.66, .10)] + inner + [(.66, .10)]
    vs = [[c.verts.new((x, y, z)) for x, z in p] for p, y in ((arch, -.17), (arch, .17), (inner, .17), (inner, -.17))]
    n = len(arch)
    for j, (p, q) in enumerate(zip(vs, vs[1:] + vs[:1])):
        for i in range(n - 1):
            c.faces.new((p[i], p[i + 1], q[i + 1], q[i])).material_index = (CREAM, BRASS, CREAM, BRASS)[j]
    for e in (0, n - 1):
        c.faces.new([v[e] for v in vs]).material_index = STEEL
    for i in range(1, n - 2):                        # a band of soft light along the inside of the arch
        a, b = Vector((inner[i][0], 0, inner[i][1])), Vector((inner[i + 1][0], 0, inner[i + 1][1]))
        beam(c, I, a * .985, b * .985, .05, SOFT)
    for s in (-1, 1):
        box(c, I, (s * .76, 0, .16), (.26, .46, .16), BURG)
        box(c, I, (s * .88, 0, .95), (.04, .22, .30), SHADE)
        box(c, I, (s * .905, 0, .98), (.01, .16, .18), GOLD)
    scan = finish(c, "Scanner_Arch", root)
    scan.matrix_basis = M @ T(0, 1.10, 0)
    c = bmesh.new()                                  # the sheet of light it draws across the patient
    f = c.faces.new([c.verts.new((x * .985, 0, max(z, .80))) for x, z in inner[1:-1]])
    f.material_index = BEAM
    light = finish(c, "Scanner_Light", scan, normals=False)
    light.scale = (1, 1, .01)
    light.location.z = 0
    for s, label in ((-1, "A"), (1, "B")):
        hull(f"Collision_Scanner_{label}", scan, corners(*sorted((s * .64, s * .92)), -.23, .23, .08, 1.0))
    P = M @ T(1.35, .45, 0)                          # the scanner's own reading post, on the aisle side of the head
    lathe(bm, [(.20, 0), (.20, .04), (.04, .07), (.04, 1.10)], [BRASS, STEEL, STEEL], 12, P)
    prism(bm, P @ T(0, 0, 1.32) @ R(180, "Z") @ R(-12, "X"), chamfered(.36, .25, .05), -.03, .02, BRASS)
    prism(bm, P @ T(0, 0, 1.32) @ R(180, "Z") @ R(-12, "X"), chamfered(.32, .21, .04), .01, .035, SHADE)
    for i in range(9):
        h = .05 + .22 * abs(math.sin(i * .9))
        box(bm, P @ T(0, 0, 1.32) @ R(180, "Z") @ R(-12, "X"), (-.24 + i * .06, .04, -.14 + h / 2), (.034, .008, h), SOFT if i % 4 else GOLD)
    hull("Collision_ScannerPost", root, [P @ v for v in corners(-.2, .2, -.2, .2, 0, 1.5)])
    empty("Interact_01", root, .4, P @ Vector((0, 0, 1.3)), forward=P.to_3x3() @ Vector((0, 1, 0)))
    empty("Stand_01", root, .4, M @ Vector((1.35, -.35, 0)), forward=M.to_3x3() @ Vector((-1, 0, 0)))
    return scan, light, M


def station(bm, root):
    """The medic's station: a desk open to the aisle, supplies behind it, and the tea things that every ward needs."""
    W = T(-2.55, 4.55, 0) @ R(90, "Z")               # sits at the origin, facing the aisle (+X)
    D = T(-1.35, 4.45, 0)
    for y0, y1 in ((-1.35, 1.35),):
        box(bm, D, (0, 0, .74), (.72, y1 - y0, .06), BRASS)
        box(bm, D, (0, 0, .775), (.66, y1 - y0 - .06, .012), LINEN)
        box(bm, D, (.30, 0, .40), (.08, y1 - y0 - .1, .72), BURG)
        box(bm, D, (.36, 0, .40), (.03, y1 - y0 - .5, .44), CREAM)
        for s in (-1, 1):
            box(bm, D, (0, s * 1.30, .40), (.60, .08, .72), BURG)
        box(bm, D, (.31, 0, .93), (.10, y1 - y0, .30), BURG)
        box(bm, D, (.31, 0, 1.09), (.18, y1 - y0 + .04, .04), BRASS)
    for y in (-.78, 0, .78):
        N = D @ T(.20, y, .96) @ R(90, "Z") @ R(12, "X")
        prism(bm, N, chamfered(.34, .15, .03), -.02, .02, BRASS)
        prism(bm, N, chamfered(.31, .125, .02), .015, .03, SHADE)
        for i in range(8):
            h = .03 + .13 * abs(math.sin(i * 1.1 + y * 3))
            box(bm, N, (-.23 + i * .066, .034, -.09 + h / 2), (.04, .006, h), SOFT if i % 3 else GOLD)
    box(bm, D, (-.12, .2, .787), (.22, .60, .014), SHADE)
    for i in range(24):
        box(bm, D, (-.19 + (i % 3) * .07, -.05 + (i // 3) * .07, .798), (.05, .05, .012), CREAM if i % 5 else GOLD)
    hull("Collision_MedicDesk", root, corners(-1.75, -.95, 3.05, 5.85, 0, 1.1))
    stool(bm, T(-2.20, 4.55, 0) @ R(90, "Z"))
    empty("Seat_01", root, .4, (-2.20, 4.55, 0), forward=(1, 0, 0))
    empty("Interact_02", root, .4, (-1.5, 4.55, .9), forward=(1, 0, 0))
    G = T(X0, 0, 0) @ INB                            # tall supply cabinets: drawers below, glazed shelves above
    for j in range(4):
        y = 2.35 + j * 1.15
        box(bm, G, (y, -.24, 1.12), (1.11, .48, 2.24), CREAM)
        box(bm, G, (y, -.25, 2.27), (1.15, .52, .06), BRASS)
        box(bm, G, (y, -.485, 1.62), (.95, .02, 1.02), SHADE)
        for q in range(3):
            z = 1.16 + q * .34
            box(bm, G, (y, -.50, z), (.95, .05, .03), BRASS)
            for i in range(6):
                h, m = .12 + .10 * ((i * 5 + q * 3 + j) % 4) / 3, (LINEN, BURG, CREAM, SOFT, BRASS)[(i * 3 + q + j) % 5]
                if (i + q * 2 + j) % 5:
                    lathe(bm, [(.055, 0), (.055, h), (.030, h + .03)], m, 8, G @ T(y - .38 + i * .152, -.485, z + .015))
        for q in range(4):
            box(bm, G, (y, -.49, .16 + q * .25), (1.0, .04, .22), LINEN)
            box(bm, G, (y, -.52, .16 + q * .25), (.24, .03, .03), BRASS)
    hull("Collision_Supplies", root, corners(1.75, 6.4, -.55, 0, 0, 2.3, G))
    # tea table by the aft wall, and a green plant in a brass tub
    P = T(-1.70, 6.55, 0)
    box(bm, P, (0, 0, .78), (1.3, .60, .05), BRASS)
    box(bm, P, (0, .02, .39), (1.2, .50, .74), BURG)
    lathe(bm, [(.10, .81), (.16, .86), (.17, 1.06), (.10, 1.16), (.05, 1.18), (.05, 1.24)], [BRASS, BRASS, BRASS, CREAM, BRASS], 14, P @ T(-.30, .05, 0))
    beam(bm, P, (-.30, -.10, .92), (-.30, -.20, .90), .025, STEEL)
    for i in range(4):
        lathe(bm, [(.028, .805), (.038, .87), (.032, .87)], CREAM, 10, P @ T(.08 + i * .12, -.06 + .1 * (i % 2), 0))
    hull("Collision_TeaTable", root, [P @ v for v in corners(-.65, .65, -.3, .4, 0, 1.2)])
    P = T(-.50, 2.35, 0)
    lathe(bm, [(.17, 0), (.23, .06), (.25, .42), (.21, .42), (.20, .37)], [BRASS, BRASS, BRASS, SHADE], 8, P)
    for i in range(22):
        a, r = i * 2.4, .08 + .012 * i
        base, tip = Vector((.05 * math.cos(a), .05 * math.sin(a), .38)), Vector((r * 1.25 * math.cos(a), r * 1.25 * math.sin(a), 1.20 - .016 * i))
        side = Vector((-math.sin(a), math.cos(a), 0)) * .055
        m1 = base.lerp(tip, .55) + Vector((0, 0, .08))
        v = [bm.verts.new(P @ q) for q in (base, m1 - side, tip, m1 + side)]
        bm.faces.new(v).material_index = LEAF
        w = [bm.verts.new(P @ (q + Vector((0, 0, -.004)))) for q in (base, m1 - side, tip, m1 + side)]
        bm.faces.new(w[::-1]).material_index = LEAF
    hull("Collision_Plant", root, [P @ v for v in corners(-.25, .25, -.25, .25, 0, 1.2)])


def main():
    global LINEN, TAN_, SOFT, LEAF, BEAM
    scene = setup(41)
    k = len(MATS)
    MATS.extend((material("Clean linen", (.74, .69, .60), .0, .85), material("Warm floor", (.36, .27, .19), .0, .55), material("Calm light", (.55, .95, .72), .0, .5, 1.1),
                 material("Leaf green", (.07, .20, .06), .0, .6), material("Scan light", (.60, 1.0, .78), .0, .5, 1.6, alpha=.22)))
    LINEN, TAN_, SOFT, LEAF, BEAM = range(k, k + 5)
    root = empty("CompoundInterest_MedicalBay", None, 2)
    bm, glass, leaves = shell(root)
    for n, y in enumerate(BEDS):
        M = T(X1 - 1.16, y, 0) @ OUT                 # local +y, the head end, points at the hull
        bed(bm, M, linen=n)
        headwall(bm, y, n)
        hull(f"Collision_Bed_{n + 1}", root, corners(-.52, .52, -1.1, 1.12, 0, .9, M))
        empty(f"Bed_{n + 1:02d}", root, .4, M @ Vector((0, 0, BED + .03)), forward=M.to_3x3() @ Vector((0, 1, 0)))
        stool(bm, T(X1 - 1.75, y + 1.02, 0) @ R(-18, "Z") @ R(0, "Z"))
        empty(f"Seat_{n + 2:02d}", root, .4, (X1 - 1.75, y + 1.02, 0), -math.radians(18))
    M = T(X1 - 1.33, GUEST, 0) @ OUT
    bed(bm, M, 1.40, 2.46, 1, True)
    headwall(bm, GUEST, 6)
    hull("Collision_Bed_6", root, corners(-.74, .74, -1.27, 1.28, 0, .9, M))
    empty("Bed_06", root, .4, M @ Vector((0, 0, BED + .03)), forward=M.to_3x3() @ Vector((0, 1, 0)))
    for y in [a + 1.05 for a in BEDS[:-1]] + [BEDS[-1] + 1.18, BEDS[0] - 1.05]:                            # curtains drawn back to the wall between beds
        beam(bm, I, (X1 - .1, y, 2.34), (X1 - 2.35, y, 2.34), .03, BRASS)
        beam(bm, I, (X1 - 2.35, y, 2.34), (X1 - 2.35, y, TALL), .03, BRASS)
        folds = [(X1 - .10 - .055 * i, y + (.05 if i % 2 else -.05)) for i in range(10)]
        for (x0, y0), (x1, y1) in zip(folds, folds[1:]):
            vs = [bm.verts.new(p) for p in ((x0, y0, .30), (x1, y1, .30), (x1, y1, 2.32), (x0, y0, 2.32))]
            bm.faces.new(vs).material_index = BURG
            vs = [bm.verts.new(Vector(p) + Vector((0, .006, 0))) for p in ((x0, y0, .30), (x0, y0, 2.32), (x1, y1, 2.32), (x1, y1, .30))]
            bm.faces.new(vs).material_index = BURG
    isolation(bm, glass, root)
    scan, light, TM = treatment(bm, root)
    station(bm, root)
    finish(bm, "MedicalBay", root)
    finish(glass, "MedicalBayGlass", root, normals=False)
    for name, c in (("Floor", corners(X0 - .2, X1 + .2, Y0 - .2, Y1 + .2, -.12, .01)), ("Ceiling", corners(X0 - .2, X1 + .2, Y0 - .2, Y1 + .2, TALL, TALL + .12)),
                    ("WallHull", corners(X1, X1 + .2, Y0, Y1, 0, TALL)), ("WallInner", corners(X0 - .2, X0, Y0, Y1, 0, TALL))):
        hull(f"Collision_{name}", root, c)
    door = next(o for o in root.children if o.name == "IsolationDoor")
    group = [root, *root.children_recursive]
    unwrap(group)
    scene.frame_start, scene.frame_end = 1, 180
    for n in (1, 2):
        for ob, d in leaves[n - 1]:
            move_clip(f"Door_{n:02d}_Open", ob, [(1, (0, 0, 0), None), (30, tuple(d), None)])
    move_clip("Door_03_Open", door, [(1, (0, 0, 0), None), (30, (0, -1.24, 0), None)])
    foot = TM.to_3x3() @ Vector((0, -2.15, 0))
    move_clip("Scanner_Sweep", scan, [(1, (0, 0, 0), None), (20, (0, 0, 0), None), (90, tuple(foot), None), (100, tuple(foot), None), (165, (0, 0, 0), None), (180, (0, 0, 0), None)])
    lift = lambda s: (0, 0, .80 * (1 - s))           # the sheet opens upward from the mattress
    move_clip("Scanner_Sweep", light, [(1, lift(.01), None, (1, 1, .01)), (10, lift(.01), None, (1, 1, .01)), (20, lift(1), None, (1, 1, 1)), (160, lift(1), None, (1, 1, 1)), (170, lift(.01), None, (1, 1, .01)), (180, lift(.01), None, (1, 1, .01))])
    light.location.z = .792
    export("compound_interest_medical_bay.glb", group)
    pts = [o.matrix_world @ v.co for o in solids(group) for v in o.data.vertices]
    print("BUILD OK triangles", count(group), "materials", len({m.name for o in solids(group) for m in o.data.materials}), "size",
          [round(max(p[i] for p in pts) - min(p[i] for p in pts), 2) for i in range(3)])
    room = max((p.x + PLACE.x) - ship.curve(FORM, p.z + PLACE.z)[2] for p in pts)
    print("CHECK outermost point against the hull skin:", round(room, 2), "m (negative is inside)")
    parts = solids(group)
    for clip, movers, frames in (("Scanner_Sweep", [scan], (1, 40, 60, 90)), ("Door_01_Open", [o for o, _ in leaves[0]], (1, 15, 30)), ("Door_02_Open", [o for o, _ in leaves[1]], (1, 15, 30)), ("Door_03_Open", [door], (1, 15, 30))):
        hits = {}
        for f in frames:
            pose(group, **{clip: f})
            trees = {o.name: tree(o) for o in parts}
            for m in movers:
                for n, t in trees.items():
                    if n not in (m.name, "Scanner_Light") and trees[m.name].overlap(t):
                        hits.setdefault(n, set()).add(f)
        print("CHECK", clip, "movers:", hits or "clear")
    pose(group)
    if CHECK:
        return

    import build_character
    studio(.35)
    for y in (-5.2, -1.7, 1.8, 5.3):
        for x in (-2.7, .45, 3.1):
            lamp("AREA", (x, y, TALL - .13), 34, color=(1, .88, .72), size=.9, size_y=2.0)
    crew = []

    def person(M, turns, drop=(0, 0, 0)):
        arm, pieces, socks, _ = build_character.make()
        arm.matrix_world = M
        ombrey.set_pose(arm, turns, drop)
        crew.append((arm, pieces))
    Y, X = ombrey.Y, ombrey.X
    rest = {**ombrey.stand(0, 0), "upper_arm_L": [(Y, 24)], "upper_arm_R": [(Y, -24)], "foot_L": [(X, 26)], "foot_R": [(X, 26)]}
    lying = lambda M, top: M @ T(0, -.93, top) @ R(-90, "X")                      # feet down the bed, face up
    person(lying(TM, .74 + .15), rest)
    at = lambda n: next(o for o in group if o.name == n).matrix_world.copy()
    tend = {**ombrey.stand(0, 0), "head": [(X, 18)], "upper_arm_R": [(Y, -14), (X, -34)], "forearm_R": [(X, -52)], "hand_R": [(ombrey.ROLL_R, -70)]}
    person(at("Stand_01"), tend)
    calm = {**ombrey.seated(0, 0, 0), "upper_arm_L": [(Y, 16), (X, -14)], "upper_arm_R": [(Y, -16), (X, -14)], "forearm_L": [(X, -58)], "forearm_R": [(X, -58)]}
    person(at("Seat_01"), ombrey.seated(0, 4, 8), ombrey.SEAT_DROP)
    person(at("Seat_04"), calm, ombrey.SEAT_DROP)
    if not DRAFT:
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "compound_interest_medical_bay.blend"))
    for name, loc, target, lens, clips in (
            ("64_medical_bay", (.55, -6.7, 1.95), (.35, 2.0, 1.02), 17, dict(Scanner_Sweep=1)),
            ("65_medical_bed", (.55, 1.95, 1.85), (-2.45, -.30, .92), 23, dict(Scanner_Sweep=78)),
            ("draft_med_aft", (.4, 6.7, 1.9), (0, -2, 1.0), 17, dict(Door_03_Open=30)), ("draft_med_iso", (-1.2, -3.0, 1.9), (-3.4, -6.2, .9), 18, {}),
            ("draft_med_station", (.3, 1.8, 1.7), (-3.2, 5.4, 1.0), 20, {}), ("draft_med_ward", (-.6, -.6, 1.7), (4.4, 2.2, .9), 20, {})):
        if ONLY and name not in ONLY or not ONLY and name.startswith("draft"):
            continue
        pose(group, **clips)
        aim(loc, target, lens)
        shoot(name)


if __name__ == "__main__":
    main()
