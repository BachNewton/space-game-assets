"""Builds Fair Exchange, the Ledger Houses' trading station: a square market deck round a grand octagonal exchange.

Run through the fleet queue:  run_blender.py build_station.py [--draft] [--check] [--only 15_station_hero,...]
Two starship slots, one on the +Y edge and one on the -Y edge, each between a pair of jetties; two small-craft bays on
the X edges. A ship comes in bow first and stops with its two upper cargo piers against the jetties' gangways.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from build_ship import *  # noqa: E402,F403
from build_ship import MATS  # noqa: E402

SHIP_Z, SHIP_Y = -19.0, 182.0                        # where a berthed ship's origin sits
JX, JW, JH = 72.0, 8.0, 7.0                          # jetty centre line, half width, half height
FACE = JX - JW
PORTS = [(1, 21.0 + SHIP_Z), (-1, 16.6 + SHIP_Z)]    # the ship's upper piers: side, height at the berth
PITCH = 64.0
BERTHS = [T(0, SHIP_Y, 0), R(180, "Z") @ T(0, SHIP_Y, 0)]


def sq(w, c):
    return [(-w + c, -w), (w - c, -w), (w, -w + c), (w, w - c), (w - c, w), (-w + c, w), (-w, w - c), (-w, -w + c)]


def rise(bm, rows, mats, M=I, cap=STEEL):
    """Skins square plans with cut corners: rows of (half width, corner cut, height)."""
    return skin(bm, [[M @ Vector((x, y, z)) for x, y in sq(w, c)] for w, c, z in rows], mats, cap)


def lines(bm, rows, w=.5, M=I):
    for (w0, c0, z0), (w1, c1, z1) in zip(rows, rows[1:]):
        for p, q in zip(sq(w0, c0), sq(w1, c1)):
            beam(bm, M, (*p, z0), (*q, z1), w, BRASS)


def shared(name, bm):
    ob = finish(bm, name, None)
    me = ob.data
    me.name = name
    bpy.data.objects.remove(ob)
    return me


def ports_row(bm, M, x0, x1, z, y, step=2.6, w=.55, h=.95):
    n = int((x1 - x0) / step)
    lit = True
    for i in range(n):
        if random.random() < .3:
            lit = random.random() < .8
        window(bm, M @ T(x0 + (i + .5) * (x1 - x0) / n, y, z), w, h, lit)


def house(kind):
    """One market block, 50 m square: 0 warehouse, 1 trading house, 2 transit house with crew quarters."""
    bm = bmesh.new()
    top = (17, 22, 26)[kind]
    rows = [(25, 7, -.5), (25, 7, 2), (24, 7, 3), (24, 7, top - 4), (21.5, 6.5, top), (15, 5, top + 2)]
    rise(bm, rows, [STEEL, CREAM, STEEL, BURG, BURG], cap=BURG)
    lines(bm, rows[2:], .55)
    decks = int((top - 7) / 3)
    for k in range(4):
        F = R(90 * k, "Z")
        for d in range(decks):
            z = 3.4 + 3 * d
            solid = kind == 0 and d < 3
            for i in range(4):                       # armor course under each strip of ports
                if solid and i in (1, 2):
                    continue
                x0 = -16.6 + 8.35 * i
                plate(bm, F, x0 + .08, x0 + 8.2, z, z + (2.8 if solid else 1.55), 24, .30, CREAM if (i + d) % 7 == 0 else BURG, .12)
            if not solid:
                ports_row(bm, F, -16, 16, z + 2.25, 24, 4.0 if kind == 0 else 2.6)
        if kind == 0:                                # cargo doors, ribbed, with a lit sill
            plate(bm, F, -8.0, 8.0, 3.2, 12.0, 24, .25, SHADE, .1)
            for i in range(7):
                box(bm, F, (0, 24.35, 4.0 + i * 1.2), (15.4, .22, .5), CREAM if i % 3 else BRASS)
            box(bm, F, (0, 24.6, 3.0), (17, .8, .4), BRASS)
            box(bm, F, (0, 24.5, 12.6), (15, .3, .35), LIGHT)
        else:                                        # a porch of brass ribs over the entry
            plate(bm, F, -3, 3, 3.1, 7.4, 24.2, .5, CREAM, .3)
            for s in (-1, 1):
                plate(bm, F, *sorted((s * .1, s * 1.5)), 3.3, 6.2, 24.7, .1, SHADE, .06)
            box(bm, F, (0, 24.8, 6.7), (3.4, .2, .3), LIGHT)
    if kind == 0:                                    # roof: ribbed radiator, vents
        for i in range(12):
            box(bm, I, (0, -11 + i * 2, top + 2.4), (22, .5, 1.1), CREAM if i % 3 else BRASS)
    elif kind == 1:                                  # roof lantern over the trading floor, behind thick ribs
        lathe(bm, [(9.5, top + 1.8), (9.5, top + 2.6), (8.6, top + 2.9), (8.6, top + 5.2), (9.3, top + 5.4), (8.0, top + 6.8), (2.5, top + 8.2)],
              [BRASS, BURG, LIGHT, BRASS, BURG, BURG])
        for k in range(8):
            for x in (-2.6, -.9, .9, 2.6):
                box(bm, face_rot(k), (x, 8.75, top + 4.05), (.55, .5, 2.4), STEEL)
            box(bm, corner_rot(k), (0, 9.35, top + 4.05), (.9, .8, 2.6), BRASS)
    else:                                            # roof garden court under small ribbed ports
        for k in range(4):
            F = R(90 * k, "Z")
            prism(bm, F @ T(0, 0, top + 3.2), chamfered(8, 1.6, .5), 6, 11, CREAM)
            ports_row(bm, F, -6.5, 6.5, top + 3.4, 11, 2.2, .8, 1.2)
        lathe(bm, [(5.5, top + 2), (5.5, top + 4.4), (4, top + 5.5)], [BURG, BRASS], 8)
    return shared(("Warehouse", "TradingHouse", "TransitHouse")[kind], bm)


def jetty_mesh():
    """152 m docking arm along +y, tapering outboard, with a lit promenade deck on both flanks."""
    bm = bmesh.new()
    st = [(-8, 9.5, 8.5, 3), (4, 8.6, 7.6, 2.8), (14, JW, JH, 2.5), (118, JW, JH, 2.5), (140, 6.2, 5.4, 2.0), (150, 4.4, 3.8, 1.5), (152, 3.2, 2.8, 1.1)]
    flank = [CREAM, BURG, STEEL, BURG, CREAM, BURG, STEEL, BURG]
    loft_y(bm, [(y, chamfered(w, h, c)) for y, w, h, c in st], [flank, flank, flank, flank, BURG, BRASS], None, CREAM)
    pr = [chamfered(w, h, c) for _, w, h, c in st]
    for i in range(8):
        for (y0, *_), (y1, *_), p, q in zip(st, st[1:], pr, pr[1:]):
            beam(bm, I, (p[i][0], y0, p[i][1]), (q[i][0], y1, q[i][1]), .5, BRASS)
    for y in range(12, 122, 12):
        prism(bm, I, chamfered(JW + .3, JH + .3, 2.5), y - .5, y + .5, BRASS if y % 24 == 0 else BURG)
    for s in (-1, 1):
        F = R(-90 * s, "Z")
        for y in range(13, 118, 12):
            if 70 < y < 96:                          # the berth machinery stands here
                continue
            a, b = sorted((-s * (y + .2), -s * (y + 10.6)))
            plate(bm, F, a, b, -4.2, -1.0, JW, .3, BURG, .15)
            plate(bm, F, a, b, 2.6, 4.3, JW, .3, CREAM, .12)
            ports_row(bm, F, a + .3, b - .3, .8, JW, 2.6)
        for y in range(6, 148, 6):                   # approach lights
            w, h, c = curve(st, y)
            box(bm, I, (s * (w - .1), y, h - c - .3 if y > 118 else 4.55), (.5, 1.6, .3), GOLD)
    for x in (-4, 4):                                # cargo rail along the roof
        box(bm, I, (x, 64, JH + .35), (.5, 124, .5), STEEL)
    for y in range(8, 126, 6):
        box(bm, I, (0, y, JH + .15), (9.4, .7, .3), CREAM)
    lathe(bm, [(1.2, 2.6), (1.0, 5.5), (.3, 6.5), (.2, 11)], [BRASS, CREAM, STEEL], 8, T(0, 146, 0))
    box(bm, I, (0, 146, 11.2), (.8, .8, .8), LIGHT)
    return shared("Jetty", bm)


def gangway_mesh():
    """Pressurized tube along +y; its collar mates at y = 0, the tail reaches back into the jetty."""
    bm = bmesh.new()
    prism(bm, I, disc(1.55, 16), -15.3, -.7, CREAM)
    for y in range(-14, -1, 2):
        prism(bm, I, disc(1.72, 16), y - .18, y + .18, BRASS if y % 4 else STEEL)
    for s in (-1, 1):
        box(bm, I, (s * 1.6, -7.5, 0), (.3, 13.5, .5), STEEL)
        box(bm, I, (s * 1.5, -7.5, .85), (.2, 12, .12), LIGHT)
    prism(bm, I, disc(1.45, 16), -.8, -.5, BURG)
    collar(bm, I)
    return shared("Gangway", bm)


def clamp_mesh():
    """Arm reaching +y from its hinge at the origin; the jaw drops toward -z onto a pier head trunnion."""
    bm = bmesh.new()
    lathe(bm, [(1.1, -1.7), (1.1, 1.7)], BRASS, 12, R(90, "Y"))
    loft_y(bm, [(0, chamfered(1.3, 1.2, .3)), (4, chamfered(1.15, 1.1, .3)), (15.2, chamfered(.85, .8, .2)), (17.6, chamfered(1.0, .9, .2))], [BURG, BURG, CREAM], None, STEEL)
    for y in (3, 8, 13):
        prism(bm, T(0, 0, 0), chamfered(1.3 - y * .03, 1.22 - y * .03, .3), y - .2, y + .2, BRASS)
    lathe(bm, [(.95, -2.77), (.95, -2.3), (.7, -2.1), (.7, -.4)], [BRASS, STEEL, STEEL], 12, T(0, 16.6, 0))
    for s in (-1, 1):
        beam(bm, I, (s * .8, 2.5, -1.5), (s * .6, 12, -.8), .35, STEEL)
        box(bm, I, (s * .95, 17, .2), (.12, .6, .5), GOLD)
    return shared("MooringClamp", bm)


def boom_mesh():
    """Cargo and propellant boom, 27 m along +y from its slewing post."""
    bm = bmesh.new()
    lathe(bm, [(1.5, -4), (1.5, 1.2), (1.1, 1.8)], [BURG, BRASS], 12)
    for s in (-1, 1):
        beam(bm, I, (s * .9, 0, 1.0), (s * .5, 27, .6), .35, BURG)
        beam(bm, I, (s * .5, 0, -.8), (s * .35, 27, -.1), .28, STEEL)
        for j in range(8):
            y = 1 + j * 3.2
            beam(bm, I, (s * .85, y, .9), (s * .45, y + 1.6, -.6), .16, STEEL)
            beam(bm, I, (s * .45, y + 1.6, -.6), (s * .75, y + 3.2, .85), .16, STEEL)
    for j in range(9):
        box(bm, I, (0, 1.5 + j * 3.1, .95), (1.7 - j * .08, .25, .25), BRASS)
    box(bm, I, (0, 25.5, -.6), (1.6, 2.4, 1.2), CREAM)
    beam(bm, I, (0, 25.5, -1), (0, 25.5, -3.2), .14, STEEL)
    box(bm, I, (0, 25.5, -3.4), (1.2, 1.2, .5), BRASS)
    box(bm, I, (0, 26.8, -.6), (.8, .15, .5), LIGHT)
    return shared("ServiceBoom", bm)


def bay_mesh():
    """Small-craft bay, opening toward +y at y = 0: real room 20 x 19 x 9 m behind a 16 x 8 m door."""
    bm = bmesh.new()
    out = [(-24, 13, 6.2, 2.5), (-6, 13, 6.2, 2.5), (-2, 12, 5.6, 2.2), (0, 12, 5.6, 2.2)]
    o = [chamfered(w, h, c) for _, w, h, c in out]
    grid = loft_y(bm, [(y, p) for (y, *_), p in zip(out, o)], [BURG, CREAM, STEEL], None, STEEL)
    front = next(f for f in bm.faces if all(abs(v.co.y) < 1e-6 for v in f.verts))
    bm.faces.remove(front)
    sill = [(x, z - .15) for x, z in chamfered(8, 4.35, .05)]                  # the threshold is level with the floor
    lips = [sill, sill, chamfered(10, 4.5, .05), chamfered(10, 4.5, .05)]
    ys = (0, -1.2, -1.21, -20)
    side = [STEEL, CREAM, CREAM, CREAM, CREAM, CREAM, CREAM, CREAM]
    outer = [bm.verts.new((x, 0, z)) for x, z in o[-1]]
    rings = [outer] + [[bm.verts.new((x, y, z)) for x, z in p] for y, p in zip(ys, lips)]
    for j, (a, b) in enumerate(zip(rings, rings[1:])):
        for i in range(8):
            f = bm.faces.new((a[i], a[(i + 1) % 8], b[(i + 1) % 8], b[i]))
            f.material_index = STEEL if j == 0 else side[i]
    bm.faces.new(rings[-1]).material_index = CREAM
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    for s in (-1, 1):                                # emitter frame, threshold and running lights
        box(bm, I, (s * 7.93, -.5, -.15), (.14, .8, 8.6), BRASS)
        box(bm, I, (s * 7.84, -.5, -.15), (.05, .2, 8.2), GOLD)
        box(bm, I, (0, -.5, 4.16 if s > 0 else -4.47), (15.8, .8, .08), BRASS)
        box(bm, I, (0, -.5, 4.11 if s > 0 else -4.45), (15.6, .2, .05), GOLD)
        box(bm, I, (0, .45, 4.65 if s > 0 else -4.8), (33, .5, .3), STEEL)                      # door rails
        box(bm, I, (s * 11.7, .1, 5.15), (.5, .3, .5), GREEN if s > 0 else RED)
        for i in range(12):
            box(bm, I, (s * 5.4, -1.6 - i * 1.3, -4.46), (.25, .55, .08), GOLD)
        box(bm, I, (s * 5.0, -9.5, -4.48), (.14, 16, .05), BRASS)
        for i in range(5):
            y = -2.2 - i * 4.2
            box(bm, I, (s * 9.9, y, 0), (.2, .5, 9), STEEL)
            if i < 4:
                box(bm, I, (s * 9.93, y - 2.1, 3.2), (.12, 3.0, .3), LIGHT)
        for x in (.95, 2.5):
            y = -11.3 + (2.0 if x < 2 else -2.9)
            lathe(bm, [(.75, -4.52), (.75, -4.44)], BRASS, 8, T(s * x, y, 0))
            lathe(bm, [(.6, -4.5), (.6, -4.42)], SHADE, 8, T(s * x, y, 0))
        box(bm, I, (s * 7.6, -19.9, -3.2), (2.2, .2, 2.6), STEEL)                # crew doors
        for q in (-.45, .45):
            box(bm, I, (s * 7.6 + q, -19.78, -3.35), (.85, .12, 2.2), BURG)
        box(bm, I, (s * 7.6, -19.76, -2.0), (1.3, .1, .14), LIGHT)
        box(bm, I, (s * 9.5, -10.5, 2.6), (.35, 18, .35), STEEL)                 # gantry rails
    box(bm, I, (0, -9.5, -4.48), (.16, 16, .05), CREAM)
    for y in (-17.6, -16.8):
        box(bm, I, (0, y, 3.1), (19.2, .28, .6), BURG)
    box(bm, I, (6.6, -17.2, 2.9), (1.2, 1.3, .8), STEEL)
    beam(bm, I, (6.6, -17.2, 2.6), (6.6, -17.2, .6), .07, STEEL)
    box(bm, I, (6.6, -17.2, .5), (.5, .4, .3), BRASS)
    for y in (-4, -8.5, -13):
        box(bm, I, (0, y, 4.4), (20, .4, .2), STEEL)
        for x in (-6, 0, 6):
            box(bm, I, (x, y - 2.2, 4.45), (2.4, .5, .1), LIGHT)
    box(bm, I, (0, -19.3, .3), (9, 1.4, .3), BURG)                               # control room bay window
    box(bm, I, (0, -19.3, 3.1), (9, 1.4, .4), BURG)
    box(bm, I, (0, -19.85, 1.7), (8.6, .1, 2.6), CREAM)
    for x in (-4.4, -2.2, 0, 2.2, 4.4):
        box(bm, I, (x, -18.7, 1.7), (.3, .3, 2.6), BRASS)
    for x in (-3.2, -1.1, 1.1, 3.2):
        box(bm, I, (x, -19.4, .95), (1.5, .1, .6), GOLD)
    box(bm, I, (0, -19.3, .7), (8.2, .5, .5), SHADE)
    for i, (y, n) in enumerate(((-5, 2), (-7.6, 3), (-10.2, 2), (-12.8, 3))):    # crates on one side, benches on the other
        for q in range(n):
            w = 2.0 - .25 * q
            box(bm, I, (8.5, y, -3.85 + 1.28 * q), (w, w, 1.25), (BURG, CREAM, SHADE)[(i + q) % 3])
            box(bm, I, (8.5, y, -3.85 + 1.28 * q), (w + .06, .18, 1.27), BRASS)
        box(bm, I, (-9.0, y, -3.6), (1.2, 2.2, .12), BRASS)
        box(bm, I, (-9.0, y, -4.05), (1.0, 1.9, .8), CREAM if i % 2 else BURG)
        box(bm, I, (-9.85, y, -1.9), (.12, 2.0, 1.4), SHADE)
        for q in range(5):
            box(bm, I, (-9.75, y - .7 + q * .35, -1.9), (.08, .12, .7), BRASS if q % 2 else STEEL)
    return shared("CraftBay", bm)


def exchange(root):
    """The Grand Exchange at the centre: tiers that widen upward, like the ship's own hall over its core."""
    bm = bmesh.new()
    prof = [(27, -.5), (27, 3), (24, 5), (23, 24), (24.5, 30), (32, 40), (35, 44), (35.6, 46), (35.6, 58), (35, 60), (31, 65), (20, 69), (11, 71)]
    lathe(bm, prof, [BRASS, CREAM, STEEL, STEEL, BURG, CREAM, BRASS, STEEL, BRASS, CREAM, BURG, BURG])
    for k in range(8):
        C, F = corner_rot(k), face_rot(k)
        for (a, z), (b, y) in zip(prof[2:], prof[3:]):
            beam(bm, C, (0, a * SEC, z), (0, b * SEC, y), .8, BRASS)
        for d in range(6):                           # shaft: decks of armor and ports
            a = 24 - d * .16
            for i in (-1, 0, 1):
                plate(bm, F, i * 6 - 2.9, i * 6 + 2.9, 5.6 + 3.1 * d, 7.3 + 3.1 * d, a - .05, .35, CREAM if (k + d + i) % 9 == 0 else BURG, .12)
            ports_row(bm, F, -8.6, 8.6, 8.0 + 3.1 * d, a - .15, 2.6)
        for z in (47.2, 50.6, 54.0, 57.2):           # great hall: armor belts and deep ribs in front of small panes
            box(bm, F, (0, 35.75, z), (29.4, 1.3, 1.5), BURG)
            box(bm, F, (0, 36.45, z), (29.6, .2, .3), BRASS)
        for i in range(-8, 9):
            box(bm, F, (i * 1.75, 35.75, 52.2), (.62, 1.2 if i % 4 else 1.7, 11), STEEL if i % 4 else BRASS)
        for i in range(8):
            for z in (48.9, 52.3, 55.6):
                if (i * 5 + k * 3 + int(z)) % 7:
                    box(bm, F, (-12.25 + i * 3.5, 35.62, z), (2.9, .1, 1.9), LIGHT)
        for i in range(3):
            slab(bm, [F @ Vector(p) for p in (((-3.3 + 6.3 * i), 24.95, 30.6), ((-9.3 + 6.3 * i), 24.95, 30.6), ((-9.3 + 6.3 * i) * 1.26, 31.62, 39.5), ((-3.3 + 6.3 * i) * 1.26, 31.62, 39.5))], .3, BURG if i != 1 else CREAM, .1)
        F2 = F @ T(0, 0, 71)                         # traffic control: three armored panes to a face
        for i in (-1, 0, 1):
            window(bm, F2 @ T(i * 2.5, 9.6, 2.4), 2.0, 1.8, True, .34, .06, .18, BRASS)
    lathe(bm, [(10.5, 70.5), (9.6, 71.2), (9.6, 74.6), (10.6, 75), (10.4, 76), (6, 77.4), (3, 78)], [BRASS, STEEL, BRASS, CREAM, BURG, BRASS])
    lathe(bm, [(1.6, 78), (1.4, 96), (.5, 98), (.3, 112)], [CREAM, BRASS, STEEL], 8)
    box(bm, I, (0, 0, 112.4), (1.2, 1.2, 1.2), LIGHT)
    finish(bm, "GrandExchange", root)
    bm = bmesh.new()                                 # the price ring: turns slowly round the mast
    lathe(bm, [(12.5, 84), (13.6, 84), (13.6, 89), (12.5, 89)], [STEEL, GOLD, STEEL, SHADE], 16, closed=True)
    for z in (83.6, 89):
        lathe(bm, [(12.2, z), (14.2, z), (14.2, z + .5), (12.2, z + .5)], BRASS, 16, closed=True)
    for k in range(16):
        box(bm, R(22.5 * k, "Z"), (0, 13.75, 86.5), (.5, .4, 5), CREAM if k % 2 else BRASS)
    for k in range(4):
        beam(bm, R(90 * k + 11.25, "Z"), (0, 1.9, 86.5), (0, 12.6, 86.5), .7, BRASS)
    lathe(bm, [(1.7, 85), (2.3, 85.4), (2.3, 87.6), (1.7, 88)], BRASS, 16, closed=True)
    return finish(bm, "PriceRing", root, (0, 0, 86.5))


def deck(root):
    bm = bmesh.new()
    rows = [(26, 11, -58), (40, 17, -46), (74, 30, -30), (97, 36, -17), (103, 37, -10), (103, 37, -4), (99, 36, 0)]
    grid = rise(bm, rows, [BURG, BURG, STEEL, CREAM, BRASS, STEEL], cap=STEEL)
    lines(bm, rows, 1.0)
    for k in range(4):                               # rim: armor and a promenade of ports
        F, C = R(90 * k, "Z"), R(90 * k + 45, "Z")
        for i in range(8):
            x0 = -64 + 16 * i
            if k % 2 and abs(x0 + 8) < 20:           # craft bays open here
                continue
            plate(bm, F, x0 + .3, x0 + 15.7, -9.6, -7.4, 103, .5, BURG, .2)
            ports_row(bm, F, x0 + .4, x0 + 15.6, -5.9, 103, 2.6)
        for j, (r0, z0, r1, z1) in enumerate(((94, -18.6, 76, -28.8), (72, -31, 43, -44.6))):
            for i in range(5):                       # belly armor
                w0, w1 = (r0 * .60, r1 * .60)
                a, b = -1 + 2 * i / 5, -1 + 2 * (i + 1) / 5
                slab(bm, [F @ Vector(p) for p in ((a * w0 + .4, r0, z0), (b * w0 - .4, r0, z0), (b * w1 - .4, r1, z1), (a * w1 + .4, r1, z1))], .5, BURG if i % 4 else CREAM, .2)
        d = (103 * 2 - 37) / math.sqrt(2)            # corner faces: tall ribbed radiators
        for i in range(-8, 9):
            box(bm, C, (i * 2.7, d + .6, -7), (.7, 2.6, 8.5), CREAM if i % 4 else BRASS)
        box(bm, C, (0, d + .2, -2.3), (48, 1.4, .8), BRASS)
    U = 31.0                                         # cargo rails between the blocks
    for s in (-1, 1):
        for g in (-1.6, 1.6):
            box(bm, I, (s * U + g, 0, .35), (.45, 190, .5), STEEL)
            box(bm, I, (0, s * U + g, .36), (190, .45, .5), STEEL)
        for j in range(-15, 16):
            box(bm, I, (s * U, j * 6, .1), (5, .8, .3), CREAM if j % 5 == 0 else SHADE)
            box(bm, I, (j * 6, s * U, .1), (.8, 5, .3), CREAM if j % 5 == 0 else SHADE)
            if j % 2:
                for g in (-3.4, 3.4):
                    box(bm, I, (s * U + g, j * 6, .3), (.3, .3, .5), GOLD)
                    box(bm, I, (j * 6, s * U + g, .3), (.3, .3, .5), GOLD)
    # keel: reactor column with field rings, vault tiers and nadir dish
    lathe(bm, [(22, -57), (20, -60), (20, -74), (23, -76), (23, -80), (16, -84)], [BRASS, STEEL, BRASS, CREAM, BURG], 8)
    for z in (-62, -65.4, -68.8, -72.2):
        lathe(bm, [(19, z - 1.2), (21.6, z - .9), (21.6, z + .9), (19, z + 1.2)], [BRASS, GOLD, BRASS, STEEL], 16, closed=True)
    for a, z0, z1 in ((17, -84, -95), (12.5, -95.4, -105)):
        lathe(bm, [(a - 1.5, z0), (a, z0 - 1.5), (a, z1 + 1.5), (a - 1.5, z1)], [CREAM, STEEL, CREAM], 8)
        for k in range(8):
            F = face_rot(k)
            w = a * TAN - .7
            for i in range(3):
                x0 = -w + 2 * w * i / 3
                plate(bm, F, x0 + .15, x0 + 2 * w / 3 - .15, z1 + 1.8, z0 - 1.8, a, .35, BURG if (i + k) % 5 else CREAM, .12)
                box(bm, F, (x0 + w / 3, a + .45, (z0 + z1) / 2), (1.6, .25, .5), BRASS)
    lathe(bm, [(3, -105), (2, -112), (.6, -113), (.4, -122)], [STEEL, BRASS, STEEL], 8)
    box(bm, I, (0, 0, -122.4), (1.2, 1.2, 1.2), LIGHT)
    finish(bm, "MarketDeck", root)


def berth_fixed(root, n, B):
    """Everything fixed to the jetties for one berth: gangway portals, clamp hinges, boom posts, guide lights."""
    bm = bmesh.new()
    for s, zp in PORTS:
        F = B @ T(s * FACE, 0, zp) @ R(90 * s, "Z")                              # local +y points at the ship
        prism(bm, F, chamfered(3.4, 3.2, .9), -1.5, .5, CREAM)
        prism(bm, F, disc(2.3, 16), .3, .9, BRASS)
        prism(bm, F, disc(1.95, 16), .7, .95, SHADE)
        for u in (-1, 1):
            for x in (-1.9, 1.9):
                box(bm, F, (x, .1, u * 6.2), (.7, 2.6, 2.4), STEEL)
            box(bm, F, (0, -1.1, u * 6.2), (4.6, 1.6, 2.8), BURG)
            box(bm, F, (u * 3.9, .3, 0), (.5, .3, 4.6), GOLD)                    # guide lights to steer by
            box(bm, F, (u * 7, .25, 0), (.5, .3, 3.0), GREEN if s < 0 else RED)
        lathe(bm, [(2.1, -1), (2.1, 2.8), (1.7, 3.2)], [BURG, BRASS], 12, B @ T(s * (FACE + 1.6), 14, JH))
        for i in range(4):                           # crew windows overlooking the slot
            window(bm, F @ T(-10.5 - i * 2.4, 0, -zp + 1.0), 1.4, 1.1, True, .3, .05, .16, BRASS)
    finish(bm, f"BerthMachinery_{n}", root)


def main():
    scene = setup(11)
    field = field_material()
    root = empty("FairExchange", None, 40)
    deck(root)
    ring = exchange(root)
    houses = [house(0), house(1), house(2)]
    plan_ = {(-1, -1): 0, (0, -1): 1, (1, -1): 0, (-1, 0): 2, (1, 0): 2, (-1, 1): 0, (0, 1): 1, (1, 1): 0}
    for n, ((i, j), kind) in enumerate(plan_.items()):
        ob = place(f"{houses[kind].name}_{n + 1}", houses[kind], root, (i * PITCH, j * PITCH, 0))
        hull(f"Collision_{ob.name}", ob, [(x, y, z) for w, c, z in ((25, 7, 0), (24, 7, (13, 18, 22)[kind]), (15, 5, (20, 30, 32)[kind])) for x, y in sq(w, c)])
    arm = jetty_mesh()
    gang, clampm, boom = gangway_mesh(), clamp_mesh(), boom_mesh()
    gangs, clamps, booms = [], [], []
    for n, B in enumerate(BERTHS, 1):
        for s, zp in PORTS:
            tag = "Port" if s > 0 else "Stbd"
            j = place(f"Jetty_{n}_{tag}", arm, root, (0, 0, 0))
            j.matrix_basis = B @ T(s * JX, 98 - SHIP_Y, 0)
            hull(f"Collision_Jetty_{n}_{tag}", j, corners(-JW - .4, JW + .4, -6, 120, -JH - .4, JH + .7) + corners(-3.4, 3.4, 120, 152, -3, 3))
            F = B @ T(s * FACE, 0, zp) @ R(90 * s, "Z")
            g = place(f"Gangway_{n}_{tag}", gang, root, (0, 0, 0))
            g.matrix_basis = F @ T(0, 1.0, 0)
            hull(f"Collision_Gangway_{n}_{tag}", g, corners(-1.8, 1.8, -15, 0, -1.8, 1.8))
            empty(f"Port_{len(gangs) + 1:02d}", g, 4, (0, 0, 0), forward=(0, 1, 0))
            gangs.append((n, g, F.to_3x3() @ Vector((0, 13.0, 0))))
            for u in (1, -1):
                c = place(f"Clamp_{n}_{tag}_{'Upper' if u > 0 else 'Lower'}", clampm, root, (0, 0, 0))
                rest = F @ T(0, 0, u * 6.2) @ (I if u > 0 else R(180, "Y"))
                c.matrix_basis = rest
                hull(f"Collision_{c.name}", c, corners(-1.3, 1.3, 0, 17.7, -3, 1.2))
                clamps.append((n, c, rest))
            b = place(f"ServiceBoom_{n}_{tag}", boom, root, (0, 0, 0))
            b.matrix_basis = B @ T(s * (FACE + 1.6), 14, JH + 5.4)
            hull(f"Collision_{b.name}", b, corners(-1.3, 1.3, -1, 27.2, -3.6, 1.6))
            booms.append((n, b, s))
        berth_fixed(root, n, B)
        rest, back = B @ Vector((0, 0, SHIP_Z)), B.to_3x3() @ Vector((0, 1, 0))
        rz = 0 if n == 1 else math.pi
        for label, d in (("Rest", 0), ("Approach", 190), ("Hold", 420)):
            empty(f"Dock_{n:02d}_{label}", root, 12, rest + back * d, rz)
        hull(f"Trigger_{n:02d}", root, corners(-60, 60, -72, 75, SHIP_Z - 55, SHIP_Z + 66, B))
    baym = bay_mesh()
    doors = []
    for n, s in ((3, 1), (4, -1)):                   # small-craft bays on the two free edges
        F = T(s * 122, 0, -4.6) @ R(-90 * s, "Z")
        ob = place(f"CraftBay_{n - 2}", baym, root, (0, 0, 0))
        ob.matrix_basis = F
        for name, c in (("Floor", corners(-12, 12, -23, 0, -6, -4.5)), ("Roof", corners(-12, 12, -23, 0, 4.5, 6)), ("Back", corners(-12, 12, -24, -20, -6, 6)),
                        ("WallA", corners(-12.5, -10, -23, -1.2, -6, 6)), ("WallB", corners(10, 12.5, -23, -1.2, -6, 6)), ("LipA", corners(-12, -8, -1.3, 0, -5.5, 5.5)), ("LipB", corners(8, 12, -1.3, 0, -5.5, 5.5)),
                        ("Goods", corners(7.4, 9.7, -14, -3.8, -4.5, -.4)), ("Benches", corners(-10, -8.3, -14, -3.8, -4.5, -1))):
            hull(f"Collision_Bay{n - 2}_{name}", ob, c)
        f = field_pane(f"BayField_{n - 2:02d}", ob, field, 15.7, 8.5, (0, -.5, -.15), math.pi)
        for q in (-1, 1):
            bm = bmesh.new()
            box(bm, I, (0, 0, -.1), (8.1, .3, 9.0), STEEL)
            for i in range(3):
                plate(bm, I, -4.0 + 2.68 * i + .06, -4.0 + 2.68 * (i + 1) - .06, -4.5, 4.3, .15, .16, CREAM if i == 1 else BURG, .08)
            box(bm, I, (-q * 3.95, .3, 0), (.16, .2, 8.2), BRASS)
            d = finish(bm, f"BayDoor_{n - 2}_{'A' if q < 0 else 'B'}", ob, (0, 0, 0))
            d.location = (q * 4.06, .45, 0)
            hull(f"Collision_{d.name}", d, corners(-4.05, 4.05, -.15, .35, -4.6, 4.2))
            doors.append((n - 2, d, q))
        rest = F @ Vector((0, -11.3, -4.42 + 3.0))
        back = F.to_3x3() @ Vector((0, 1, 0))
        rz = math.atan2(-back.x, back.y)             # the visitor flies in nose first, away from the opening
        for label, d, up in (("Rest", 0, 0), ("Over", 0, 1.35), ("Approach", 45, 1.35), ("Hold", 110, 1.35)):       # level in to Over, then down to Rest
            empty(f"Dock_{n:02d}_{label}", root, 4, rest + back * d + Vector((0, 0, up)), rz)
        hull(f"Trigger_{n:02d}", ob, corners(-7.6, 7.6, -19, 0, -4.4, 4.4))
        empty(f"Port_{n + 2:02d}", ob, 2, (0, -11.3, -4.42), forward=(0, 0, 1))
    bm = bmesh.new()                                 # cargo carriers that shuttle along the rails
    box(bm, I, (0, 0, 1.1), (4.6, 9, .7), STEEL)
    for y in (-3, 0, 3):
        box(bm, I, (0, y, 2.7), (3.8, 2.7, 2.5), BURG if y else CREAM)
        box(bm, I, (0, y, 2.7), (3.9, .3, 2.6), BRASS)
    for x in (-1.6, 1.6):
        for y in (-3.4, 3.4):
            box(bm, I, (x, y, .75), (.9, 1.2, .5), BRASS)
    carrier = shared("CargoCarrier", bm)
    carts = []
    for i, (x, y, along) in enumerate(((31, -55, 1), (-31, 50, 1), (-55, 31, 0), (52, -31, 0), (31, 30, 1), (-31, -28, 1))):
        c = place(f"CargoCarrier_{i + 1}", carrier, root, (x, y, .15), 0 if along else math.pi / 2)
        carts.append((c, along, 1 if i % 2 else -1))
    for name, pts in (("DeckRim", [(x, y, z) for w, c, z in ((97, 36, -17), (103, 37, -10), (99, 36, 0)) for x, y in sq(w, c)]),
                      ("DeckBelly", [(x, y, z) for w, c, z in ((97, 36, -17), (74, 30, -30), (26, 11, -58)) for x, y in sq(w, c)])):
        hull(f"Collision_{name}", root, pts)
    for name, o in (("Keel", octa(23, -58, 23, -84)), ("KeelVaults", octa(17, -84, 12.5, -105)), ("ExchangeShaft", octa(27, 0, 25, 30)), ("ExchangeHall", octa(25, 30, 36.5, 44) + octa(36.5, 44, 36.5, 59)),
                    ("ExchangeRoof", octa(36.5, 59, 11, 71)), ("TrafficControl", octa(10.6, 71, 6, 77.4)), ("PriceRing", octa(14.2, 83.5, 14.2, 89.6))):
        hull(f"Collision_{name}", root, o)

    group = [root, *root.children_recursive]
    unwrap(group)
    scene.frame_start, scene.frame_end = 1, 481
    move_clip("Idle", ring, [(1, None, 0), (481, None, 45)], "LINEAR")           # the ring repeats every 45 degrees
    for i, (c, along, s) in enumerate(carts):
        d = s * 14
        move_clip("Idle", c, [(1, (0, 0, 0), None), (120, (0, d, 0) if along else (d, 0, 0), None), (241, (0, 0, 0), None), (361, (0, -d, 0) if along else (-d, 0, 0), None), (481, (0, 0, 0), None)], "BEZIER")
    for n, g, off in gangs:
        move_clip(f"Berth_{n:02d}_Gangway_Extend", g, [(1, (0, 0, 0), None), (75, tuple(off), None)])
    for n, c, rest in clamps:                        # arms rest upright against the jetty and swing down onto the piers
        q1 = rest.to_quaternion()
        q0 = (rest @ R(88, "X")).to_quaternion()
        if q0.dot(q1) < 0:                           # swing the short way
            q0.negate()
        c.rotation_mode = "QUATERNION"
        for f, q in ((1, q0), (60, q1)):
            c.rotation_quaternion = q
            c.keyframe_insert("rotation_quaternion", frame=f)
        to_track(c, f"Berth_{n:02d}_Clamps")
        c.rotation_quaternion = q0
    for n, b, s in booms:
        move_clip(f"Berth_{n:02d}_ServiceBoom", b, [(1, None, 0), (90, None, s * 104)])
    for n, d, q in doors:
        move_clip(f"BayDoor_{n:02d}_Open", d, [(1, (0, 0, 0), None), (60, (q * 8.15, 0, 0), None)])
    export("fair_exchange.glb", group)
    pts = [o.matrix_world @ v.co for o in solids(group) for v in o.data.vertices]
    print("BUILD OK triangles", count(group), "size", [round(max(p[i] for p in pts) - min(p[i] for p in pts), 1) for i in range(3)], "materials", len({m.name for o in solids(group) for m in o.data.materials}))

    # ---- the real vehicles, for the fit check and the pictures only
    def visitor(path, name):
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=os.path.join(HERE, path))
        new = [o for o in bpy.data.objects if o not in before]
        for o in new:
            if o.animation_data:
                for tr in o.animation_data.nla_tracks:
                    tr.mute = True
        for o in new:
            if o.name.startswith(("Collision_", "Trigger_", "Icosphere")):
                o.hide_render = True
                o.hide_set(True)
        r = next(o for o in new if o.name.startswith(name) and o.parent is None)
        r.rotation_mode = "XYZ"
        return r, [o for o in new if o.type == "MESH" and not o.hide_render and not o.name.startswith("BayField")], new

    def dock(r, name):
        e = bpy.data.objects[name]
        r.location, r.rotation_euler = e.matrix_world.translation, (0, 0, e.matrix_world.to_euler().z)
        bpy.context.view_layer.update()

    ships = [visitor("compound_interest.glb", "CompoundInterest") for _ in range(2)]
    tenders = [visitor("petty_cash.glb", "PettyCash") for _ in range(2)]
    if CHECK:
        solid = [o for o in solids(group) if not o.name.startswith("BayField")]
        pose(group)
        trees = {o.name: tree(o) for o in solid}
        r, meshes, new = ships[0]
        for u in (0, .1, .25, .5, .75, 1):
            dock(r, "Dock_01_Rest")
            r.location.y += 190 * u
            bpy.context.view_layer.update()
            print("CHECK ship approach", u, clearance(meshes, trees))
        dock(r, "Dock_01_Rest")
        pose(group, Berth_01_Gangway_Extend=75, Berth_01_Clamps=60, Berth_01_ServiceBoom=90)
        trees2 = {o.name: tree(o) for o in solid if o.name.startswith(("Gangway_1", "Clamp_1", "ServiceBoom_1"))}
        for n, t in trees2.items():
            print("CHECK berthed", n, clearance(meshes, {n: t}))
        ends = [next(o for o in group if o.name == f"Port_{i:02d}").matrix_world.translation for i in (1, 2)]
        own = [o.matrix_world.translation for o in new if o.name.startswith("Port_") and o.name[5:7] in ("01", "03")]
        print("CHECK gangway to ship port distance", [round(min((a - b).length for b in own), 3) for a in ends])
        pose(group, BayDoor_01_Open=60)
        trees = {o.name: tree(o) for o in solid}
        r, meshes, new = tenders[0]
        for up, u in ((0, 0), (.5, 0), (1, 0), (1.35, 0), (1.35, .1), (1.35, .15), (1.35, .2), (1.35, .25), (1.35, .3), (1.35, .4), (1.35, .5), (1.35, .7), (1.35, 1)):
            dock(r, "Dock_03_Rest")
            r.location += Vector((45 * u, 0, up))
            bpy.context.view_layer.update()
            reach = {}
            for m in meshes:
                for v in m.data.vertices:
                    p = m.matrix_world @ v.co
                    for way, d in (("side", (0, 1, 0)), ("other side", (0, -1, 0)), ("above", (0, 0, 1)), ("below", (0, 0, -1)), ("ahead", (-1, 0, 0))):
                        for t in trees.values():
                            h = t.ray_cast(p, Vector(d), reach.get(way, 60))
                            if h[0]:
                                reach[way] = h[3]
            print("CHECK free space", up, u, {k: round(v, 2) for k, v in reach.items()})
            print("CHECK craft approach", u, clearance(meshes, trees))
        for clip, movers in (("Idle", [ring] + [c for c, *_ in carts]), ("Berth_01_Clamps", [c for n, c, _ in clamps if n == 1]), ("Berth_01_ServiceBoom", [b for n, b, _ in booms if n == 1]),
                             ("BayDoor_01_Open", [d for n, d, _ in doors if n == 1])):
            hits = set()
            end = 481 if clip == "Idle" else 90
            for f in range(1, end + 1, end // 6):
                pose(group, **{clip: f})
                trees = {o.name: tree(o) for o in solid}
                hits |= {(m.name, n) for m in movers for n, t in trees.items() if n != m.name and trees[m.name].overlap(t)}
            print("CHECK", clip, "movers:", sorted(hits) or "clear")
        pose(group)

    studio(1)
    dock(ships[0][0], "Dock_01_Rest")
    dock(ships[1][0], "Dock_02_Rest")
    dock(tenders[0][0], "Dock_03_Rest")
    dock(tenders[1][0], "Dock_04_Approach")
    everyone = [o for _, _, new in ships + tenders for o in new]
    if not DRAFT:
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "fair_exchange.blend"))
    docked = dict(Berth_01_Gangway_Extend=75, Berth_01_Clamps=60, Berth_01_ServiceBoom=90, Berth_02_Gangway_Extend=75, Berth_02_Clamps=60, BayDoor_01_Open=60, BayDoor_02_Open=60)
    seen = {o: o.hide_render for o in everyone}
    for name, loc, target, lens, spin, clips, full in (
            ("15_station_hero", (340, -500, 235), (6, -14, -8), 42, None, dict(BayDoor_01_Open=60), False),
            ("16_station_top", (0, -1, 760), (0, 0, 0), 50, 90, {}, False),
            ("17_station_docked", (400, -455, 175), (8, -30, -14), 40, None, docked, True),
            ("18_station_berth", (26, 400, 48), (2, 100, 8), 26, None, dict(Berth_01_Gangway_Extend=30), False),
            ("draft_station_bay", (166, 8, 1), (110, 0, -5), 35, None, dict(BayDoor_01_Open=60), True),
            ("draft_station_clamp", (20, 214, 34), (60, 182, 2), 32, None, docked, True)):
        if ONLY and name not in ONLY or not ONLY and name.startswith("draft"):
            continue
        for o in everyone:
            o.hide_render = seen[o] or not full
        pose(group, **clips)
        aim(loc, target, lens, spin)
        shoot(name)


if __name__ == "__main__":
    main()
