"""Builds the Ledger Houses' things found in open space: a derelict trader, a price beacon and two satellites.

Run through the fleet queue:  run_blender.py build_space.py [--draft] [--only 33_derelict,...]
Writes space/derelict.glb, beacon.glb, satellite_a.glb (market relay) and satellite_b.glb (orbital strongroom).
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from build_ship import *  # noqa: E402,F403
import build_damage as bd  # noqa: E402
from build_ship import MATS  # noqa: E402
from build_damage import SOOT, burnt, carve, frame_at, grid, paint, ragged, rubble, show_soot  # noqa: E402


FADED = 11                                           # burgundy bleached by four generations of sunlight


def radiator(bm, M, w, h, n):
    """Ribbed fins standing off a spine: heat goes out edge-on, and nothing reads as a flat dark panel."""
    box(bm, M, (0, .12, 0), (w, .16, h * .96), STEEL)
    for i in range(n):
        box(bm, M, (0, .42, -h / 2 + h * (i + .5) / n), (w, .62, h / n * .30), CREAM if i % 4 else BRASS)


def derelict():
    """Sound Credit: a 74 m House trader from four generations back. One hall, one coil ring, no power, one way in."""
    root = empty("SoundCredit_Derelict", None, 12)
    P = lambda w, h, c, dz=0: [(x, z + dz) for x, z in chamfered(w, h, c)]
    form = [(-37, 2.6, 2.4, .8, 3.2), (-35.5, 4.6, 3.6, 1.3, 3.2), (-31, 6.6, 4.8, 1.9, 2.8), (-24, 8.0, 5.8, 2.4, 2.0), (-14, 8.4, 6.6, 2.6, 1.0), (-2, 7.8, 6.8, 2.6, .2), (8, 6.4, 6.0, 2.2, 0), (16, 5.6, 5.4, 2.0, 0), (26, 6.4, 6.2, 2.2, 0), (31, 5.8, 5.6, 2.0, 0), (33, 4.6, 4.4, 1.6, 0)]
    shell, plates, gear = bmesh.new(), bmesh.new(), bmesh.new()
    st = [(y, P(w, h, c, dz)) for y, w, h, c, dz in form]
    loft_y(shell, st, [CREAM, CREAM, STEEL, STEEL, STEEL, STEEL, STEEL, STEEL, STEEL, STEEL], cap=CREAM)
    for i in range(8):
        for (y0, p), (y1, q) in zip(st, st[1:]):
            beam(gear, I, (p[i][0], y0, p[i][1]), (q[i][0], y1, q[i][1]), .30, BRASS)
    q = random.Random(5)
    ys = [-34.5 + i * 3.35 for i in range(20)]
    def at(y):
        w, h, c, dz = curve(form, y)
        return P(w, h, c, dz)
    for y0, y1 in zip(ys, ys[1:]):                   # armor strakes, many of them long gone
        a, b = at(y0 + .06), at(y1 - .06)
        for i in range(8):
            j = (i + 1) % 8
            n = 3 if i % 2 == 0 else 1
            for k in range(n):
                if q.random() < .17:
                    continue
                u0, u1 = .05 + .9 * k / n + .008, .05 + .9 * (k + 1) / n - .008
                L = lambda p, r, u, y: Vector((p[i][0] + (p[j][0] - p[i][0]) * u, y, p[i][1] + (p[j][1] - p[i][1]) * u))
                slab(plates, [L(a, a, u1, y0 + .06), L(a, a, u0, y0 + .06), L(b, b, u0, y1 - .06), L(b, b, u1, y1 - .06)], .16, SHADE if q.random() < .12 else CREAM if (i + k) % 7 == 0 else FADED if q.random() < .72 else BURG)
    for s in (-1, 1):                                # dead windows and hall ribs
        F = R(-90 * s, "Z")
        for i in range(13):
            y = -31 + i * 2.5
            w, h, c, dz = curve(form, y)
            window(gear, F @ T(-s * y, w + .20, dz + .4), 1.3, 1.7, False, .36, .06, .16, BRASS)
            if y > -28 and i % 2:
                window(gear, F @ T(-s * y, w + .20, dz - 2.6), .7, .8, False, .3, .05, .14)
    lathe(gear, [(4.6, 5.8), (4.6, 8.0), (4.0, 8.4), (4.0, 10.2), (4.7, 10.5), (3.4, 11.6), (1.0, 12.0)], [BURG, BRASS, STEEL, BRASS, CREAM, BURG], 8, T(0, -8, 0))
    for k in range(8):
        window(gear, T(0, -8, 9.3) @ face_rot(k) @ T(0, 4.0, 0), 1.9, 1.1, False, .3, .05, .14, BRASS)
    lathe(gear, [(.25, 11.8), (.12, 15.5)], STEEL, 6, T(0, -8, 0))
    beam(gear, I, (0, -8, 15.4), (1.8, -7.2, 17.2), .14, STEEL)
    A = R(90, "X")                                   # old single coil ring round the waist, one sector missing
    cage = bmesh.new()
    lathe(cage, [(11.2, -14.2), (13.2, -14.0), (13.2, -10.0), (11.2, -9.8)], [BURG, CREAM, BURG, STEEL], 16, A, closed=True)
    lathe(cage, [(10.9, -13.2), (11.3, -13.2), (11.3, -10.8), (10.9, -10.8)], BRASS, 16, A, closed=True)
    for k in range(16):
        box(cage, T(0, 12, 0) @ R(22.5 * k, "Y"), (0, 0, 12.3), (1.0, 4.7, 2.5), BRASS if k % 2 else STEEL)
    c = Vector((8.5, 12, 8.5))
    carve(cage, ragged(c, (0, 1, 0), 5.0, 8, 4), c, 9)
    for k in range(4):
        beam(gear, I, *[(math.cos(math.radians(45 + 90 * k)) * r, 12, math.sin(math.radians(45 + 90 * k)) * r) for r in (5, 11.4)], .9, STEEL)
    for i in range(7):
        a = math.radians(45 + (18 if i % 2 else -18) + q.uniform(-4, 4))
        r = q.uniform(11.4, 13)
        beam(cage, I, (r * math.cos(a), 12 + q.uniform(-1.5, 1.5), r * math.sin(a)), (12 * math.cos(math.radians(45 + (8 if i % 2 else -8))), 12 + q.uniform(-2.5, 2.5), 12 * math.sin(math.radians(45 + (8 if i % 2 else -8)))), .3, SOOT, .1)
    for sx in (-1, 1):                               # four square engines, one torn off
        for sz in (-1, 1):
            if (sx, sz) == (1, -1):
                for i in range(6):
                    beam(gear, I, (2.6 + q.uniform(-1, 1), 32.5, -2.6 + q.uniform(-1, 1)), (2.6 + q.uniform(-1.6, 1.6), 35 + q.random() * 2, -2.6 + q.uniform(-1.6, 1.6)), .26, SOOT, .08)
                continue
            M = T(sx * 2.6, 0, sz * 2.6)
            wall = [chamfered(w, w, .4) for w in (1.5, 2.2, 2.0, 1.2)]
            loft_y(gear, [(32.6, wall[0]), (37, wall[1]), (37, wall[2]), (33.6, wall[3])], [CREAM, BRASS, SHADE], M, SHADE)
            for u in (-.8, 0, .8):
                box(gear, M, (u, 35.6, 0), (.16, .3, 3.7), STEEL)
                box(gear, M, (0, 35.6, u), (3.7, .3, .16), STEEL)
    for s in (-1, 1):
        radiator(gear, R(-90 * s, "Z") @ T(-s * 21, 6.0, 0), 7, 5, 9)
        for y, z in ((-33.4, 5.6), (29.5, 5.2)):     # dead thruster quads
            box(gear, I, (s * 4.4, y, z), (1.0, 1.4, 1.0), STEEL)
            lathe(gear, [(.18, 0), (.34, .5), (.28, .5), (.12, .05)], [BRASS, BRASS, SHADE], 10, T(s * 4.9, y, z) @ R(90 * s, "Y"))
    collar(gear, T(0, -36.95, 3.2) @ R(180, "Z"))
    hits = [(Vector((8.3, -13, 2.6)), Vector((1, 0, .1)), 4.0), (Vector((-3, 3, 7.0)), Vector((-.2, 0, 1)), 3.2), (Vector((-6.3, 22, -2.5)), Vector((-1, 0, -.3)), 2.7)]
    for bm, grow in ((shell, .82), (plates, 1.05), (gear, .95)):
        for i, (c, n, r) in enumerate(hits):
            grid(bm, c, n, r)
            carve(bm, ragged(c, n, r * grow, 11, i + (20 if grow < 1 else 30)), c, r * 1.4)
    inner = bmesh.new()
    for c, n, r in hits[1:]:
        rubble(inner, frame_at(c - n.normalized() * .4, n), r * 1.1, r * 2.1, 3.0, 0, 2.6)
    # behind the large breach: the old hall, a real room 13 x 12 m that a suited visitor can enter
    box(inner, I, (0, -13, -2.0), (14.6, 13, .25), STEEL)
    box(inner, I, (0, -13, 6.4), (11.8, 13, .25), CREAM)
    for y, d in ((-19.5, 1), (-6.5, -1)):
        box(inner, I, (0, y, 1.3), (14.4, .25, 6.6), CREAM)
        box(inner, I, (0, y, 5.6), (11.6, .25, 2.2), CREAM)
        for s in (-1, 1):
            box(inner, I, (s * 3.2, y + d * .2, -.6), (1.5, .16, 2.6), BURG)
            box(inner, I, (s * 3.2, y + d * .3, .85), (1.7, .12, .16), BRASS)
    box(inner, I, (-7.2, -13, 1.6), (.2, 13, 7.2), CREAM)
    for i in range(8):                               # hall furniture: weighing tables, fallen lamps, loose crates
        x, y = -5.4 + (i % 4) * 2.6, -16.4 + (i // 4) * 5.2
        lathe(inner, [(.35, -1.9), (.30, -1.3), (.9, -1.05), (.9, -.95)], [BRASS, STEEL, BURG], 8, T(x, y, 0) @ (R(q.uniform(-12, 12), "X") if i % 3 == 0 else I))
    for i in range(14):
        M = T(q.uniform(-5.4, 4), q.uniform(-18, -8), q.uniform(-.6, 4)) @ R(q.uniform(0, 90), "X") @ R(q.uniform(0, 90), "Z")
        box(inner, M, (0, 0, 0), (q.uniform(.4, 1.1),) * 3, (BURG, CREAM, BRASS)[i % 3])
    for i in range(5):
        beam(inner, I, (-5.8, -18.5 + i * 2.8, 6.0), (5.8, -18.5 + i * 2.8 + (1.5 if i == 3 else 0), 6.0 - (3 if i == 3 else 0)), .3, BRASS)
    for bm, name in ((shell, "Shell"), (plates, "Armor"), (gear, "Fittings"), (cage, "CoilRing"), (inner, "Interior")):
        paint(finish(bm, f"SoundCredit_{name}", root), None if name == "Interior" else burnt(hits))
    empty("Entry_01", root, 4, (8.6, -13, 1.6), forward=(1, 0, 0))
    sec = lambda y0, y1, zz=None: [(x, y, z) for y in (y0, y1) for x, z in at(y)]
    for name, pts in (("Bow", sec(-36.9, -19.6)), ("Waist", sec(-6.4, 8)), ("Stern", sec(8, 33)), ("HallFloor", corners(-8, 7.5, -19.5, -6.5, -5.6, -1.9)), ("HallRoof", corners(-5.8, 5.8, -19.5, -6.5, 6.5, 7.6)),
                      ("HallFar", corners(-8.4, -7.6, -19.5, -6.5, -2, 6.6)), ("HallNearFore", corners(7.2, 8.4, -19.5, -16.6, -2, 6.6)), ("HallNearAft", corners(7.2, 8.4, -9.4, -6.5, -2, 6.6)),
                      ("Bridge", [T(0, -8, 0) @ p for p in octa(4.7, 7, 3.4, 11.6)]), ("Engines", corners(-4.8, 4.8, 33, 37, -4.8, 4.8))):
        hull(f"Collision_{name}", root, pts)
    for k in range(8):
        if k != 1:
            hull(f"Collision_Coil_{k + 1}", root, [R(45 * k, "Y") @ Vector(p) for p in corners(-5, 5, 9.6, 14.4, 11, 13.3)])
    hull("Trigger_01", root, corners(5.5, 9.5, -16, -10, -1.8, 5))
    return root


def beacon():
    """Price beacon, 14 m: broadcasts a route's current rates and marks it. Rings of light travel up the lantern."""
    root = empty("PriceBeacon", None, 4)
    bm = bmesh.new()
    lathe(bm, [(1.2, -5.6), (2.0, -5.0), (2.0, -2.4), (2.7, -1.7), (2.7, -1.0), (1.5, -.7)], [STEEL, BURG, BRASS, CREAM, BURG], 8)
    lathe(bm, [(1.5, 4.6), (2.6, 4.9), (2.6, 5.5), (1.4, 6.3), (.5, 6.6)], [BRASS, CREAM, BURG, BURG], 8)
    lathe(bm, [(.55, -1), (.55, 4.8)], STEEL, 8)
    for k in range(8):
        C, F = corner_rot(k), face_rot(k)
        beam(bm, C, (0, 2.3, -.8), (0, 2.3, 5.0), .24, BRASS)
        plate(bm, F, -.74, .74, -4.7, -2.7, 2.0, .16, CREAM if k in (2, 6) else BURG)
        box(bm, F, (0, 2.62, -1.35), (1.5, .16, .22), GOLD)
        if k % 2 == 0:
            radiator(bm, F @ T(0, 1.9, -3.7), 1.1, 1.6, 7) if k in (0, 4) else None
            beam(bm, F, (0, 2.4, 5.2), (0, 4.1, 5.7), .16, STEEL)
            prism(bm, F @ T(0, 0, 5.7), chamfered(.45, .45, .12), 4.0, 4.3, CREAM)
            prism(bm, F @ T(0, 0, 5.7), chamfered(.32, .32, .08), 4.3, 4.34, SHADE)
        else:
            box(bm, F, (0, 2.55, -4.6), (.5, .7, .5), STEEL)
            for u in (-1, 1):
                lathe(bm, [(.07, 0), (.14, .22), (.11, .22), (.05, .03)], [BRASS, BRASS, SHADE], 10, F @ T(u * .24, 2.7, -4.6) @ R(90 * u, "Y"))
    lathe(bm, [(.10, 6.5), (.06, 8.3)], STEEL, 6)
    box(bm, I, (0, 0, 8.35), (.26, .26, .26), LIGHT)
    collar(bm, T(0, 0, -5.6) @ R(-90, "X") @ Matrix.Scale(.6, 4))
    F = face_rot(0)                                  # service panel with rails for a suited visitor
    box(bm, F, (0, 2.36, -1.32), (.1, .1, .1), BRASS)
    prism(bm, F @ T(0, 0, -.35), chamfered(.62, .42, .1), 1.7, 2.36, STEEL)
    prism(bm, F @ T(0, 0, -.35), chamfered(.50, .30, .08), 2.36, 2.41, SHADE)
    for i in range(3):
        box(bm, F, (-.28 + i * .28, 2.43, -.27), (.18, .04, .16), (GREEN, GOLD, LIGHT)[i])
    box(bm, F, (0, 2.45, -.55), (.6, .06, .06), BRASS)
    for x in (-.86, .86):
        handrail(bm, F @ T(x, 2.3, 0), 0, 0, -.75, .15, .18)
    finish(bm, "PriceBeacon_Frame", root)
    rings = []
    for i in range(4):
        bm = bmesh.new()
        lathe(bm, [(.75, -.32), (1.45, -.26), (1.45, .26), (.75, .32)], [BRASS, GOLD, BRASS, BRASS], 16, closed=True)
        rings.append(finish(bm, f"PriceBeacon_Ring_{i + 1}", root))
        rings[-1].location = (0, 0, .1 + i * 1.22)
    empty("Interact_01", root, 1, F @ Vector((0, 3.0, -.4)), forward=F.to_3x3() @ Vector((0, 1, 0)))
    hull("Collision_Base", root, octa(2.7, -5.6, 2.7, -1))
    hull("Collision_Lantern", root, octa(2.5, -1, 2.6, 6.5))
    for i, r in enumerate(rings):                    # a wave of light climbs the lantern, then rests
        r.rotation_mode = "XYZ"
        t = 1 + i * 12
        for f, s in ((1, .55), (t + 1, .55), (t + 13, 1.18), (t + 34, .55), (91, .55)):
            r.scale = (s, s, .6 + s * .5)
            r.keyframe_insert("scale", frame=f)
        to_track(r, "Beacon_Pulse")
        r.scale = (.55, .55, .87)
    return root


def relay():
    """Satellite A, 16 m: market relay. Three deep dishes round an octagonal drum carry prices between ships and city."""
    root = empty("MarketRelay", None, 4)
    bm = bmesh.new()
    lathe(bm, [(1.0, -4.2), (1.7, -3.6), (1.7, -1.4), (2.3, -.9), (2.3, 1.3), (1.6, 1.8), (1.6, 3.2), (.9, 3.8)], [BRASS, BURG, STEEL, CREAM, BRASS, BURG, CREAM], 8)
    for k in range(8):
        F = face_rot(k)
        plate(bm, F, -.62, .62, -3.4, -1.6, 1.7, .13, BURG if k % 2 else CREAM)
        box(bm, F, (0, 2.32, .2), (1.2, .1, .18), GOLD if k % 2 else LIGHT)
        beam(bm, corner_rot(k), (0, 2.48, -.9), (0, 2.48, 1.3), .15, BRASS)
    for k in range(3):
        A = R(120 * k, "Z")
        beam(bm, A, (0, 2.0, .2), (0, 5.0, 1.0), .42, STEEL)
        beam(bm, A, (0, 1.6, 2.4), (0, 4.9, 1.2), .22, BRASS)
        D = A @ T(0, 5.3, 1.2) @ R(-58, "X")
        lathe(bm, [(.35, -.5), (.9, -.2), (1.9, .35), (2.7, 1.15), (2.8, 1.15), (2.75, 1.30), (2.6, 1.28), (1.8, .55), (.8, .05), (.15, 0)], [STEEL, STEEL, BURG, BRASS, BRASS, BRASS, CREAM, CREAM, CREAM], 24, D)
        for j in range(3):
            q = math.radians(120 * j + 30)
            beam(bm, D, (2.3 * math.cos(q), 2.3 * math.sin(q), .95), (.12 * math.cos(q), .12 * math.sin(q), 2.7), .07, STEEL)
        lathe(bm, [(.24, 2.5), (.30, 2.7), (.30, 3.0), (.1, 3.1)], [BRASS, GOLD, BRASS], 12, D)
        radiator(bm, R(120 * k + 60, "Z") @ T(0, 1.5, -2.5), 1.0, 2.0, 9)
        box(bm, R(120 * k + 60, "Z"), (0, 2.1, 2.6), (.5, .8, .5), STEEL)
        for u in (-1, 1):
            lathe(bm, [(.07, 0), (.14, .22), (.11, .22), (.05, .03)], [BRASS, BRASS, SHADE], 10, R(120 * k + 60, "Z") @ T(u * .24, 2.3, 2.6) @ R(90 * u, "Y"))
    lathe(bm, [(.5, -4.2), (.7, -4.9), (.7, -6.6), (.4, -7.0)], [STEEL, BRASS, STEEL], 8)          # reactor pod on its boom
    for z in (-5.2, -5.7, -6.2):
        lathe(bm, [(.72, z - .08), (1.0, z - .06), (1.0, z + .06), (.72, z + .08)], CREAM, 8, closed=True)
    finish(bm, "MarketRelay_Body", root)
    hull("Collision_Body", root, octa(2.3, -4.2, 2.3, 3.8))
    hull("Collision_Reactor", root, octa(1, -7, 1, -4.2))
    for k in range(3):
        D = R(120 * k, "Z") @ T(0, 5.3, 1.2) @ R(-58, "X")
        hull(f"Collision_Dish_{k + 1}", root, [D @ Vector((r * math.cos(a * math.pi / 6), r * math.sin(a * math.pi / 6), z)) for r, z in ((.9, -.4), (2.8, 1.3), (.3, 3.1)) for a in range(12)])
    empty("Interact_01", root, 1, face_rot(4) @ Vector((0, 3.0, 0)), forward=(0, 1, 0))
    return root


def strongroom():
    """Satellite B, 22 m: a crewless vault that holds sealed goods between buyer and seller while a contract runs."""
    root = empty("OrbitalStrongroom", None, 5)
    bm = bmesh.new()
    lathe(bm, [(1.1, -9.0), (1.1, 9.0)], STEEL, 8)
    for z0, a, m in ((-7.2, 3.6, BURG), (-2.4, 4.6, CREAM), (2.4, 3.6, BURG)):
        lathe(bm, [(a - .9, z0), (a, z0 + .8), (a, z0 + 3.3), (a - .9, z0 + 4.1)], [CREAM, STEEL, CREAM], 8)
        for k in range(8):
            F = face_rot(k)
            w = a * TAN - .16
            for s in (-1, 1):                        # numbered lockers with heavy brass bolts
                plate(bm, F, *sorted((s * .06, s * w)), z0 + .92, z0 + 3.18, a, .18, BURG if (k + s) % 3 else m)
                box(bm, F, (s * w * .52, a + .24, z0 + 2.05), (.5, .14, .5), BRASS)
                box(bm, F, (s * w * .52, a + .30, z0 + 2.05), (.16, .12, .16), GOLD)
            beam(bm, corner_rot(k), (0, a * SEC - .05, z0 + .8), (0, a * SEC - .05, z0 + 3.3), .2, BRASS)
    lathe(bm, [(1.1, 6.6), (2.0, 7.0), (2.0, 8.6), (1.3, 9.2)], [BRASS, CREAM, BURG], 8)
    lathe(bm, [(1.3, -9.4), (1.9, -8.9), (1.9, -7.6), (1.1, -7.2)], [BRASS, STEEL, BRASS], 8)
    collar(bm, T(0, 0, 9.2) @ R(90, "X"))
    lathe(bm, [(1.32, 8.9), (1.32, 9.2)], STEEL, 16)
    for k in range(4):                               # guard rail, thrusters, fins
        C, F = R(90 * k + 45, "Z"), R(90 * k, "Z")
        beam(bm, C, (0, 1.8, -8.2), (0, 4.6, -8.2), .3, STEEL)
        box(bm, C, (0, 4.8, -8.2), (.7, .7, .7), STEEL)
        for u in (-1, 1):
            lathe(bm, [(.09, 0), (.18, .28), (.14, .28), (.06, .04)], [BRASS, BRASS, SHADE], 10, C @ T(u * .34, 4.8, -8.2) @ R(90 * u, "Y"))
        radiator(bm, F @ T(0, 1.8, -8.25), 1.5, 1.2, 6)
        box(bm, F, (0, 2.05, 7.8), (.9, .1, .22), LIGHT)
        beam(bm, F, (0, 1.9, 8.2), (0, 3.4, 8.7), .14, BRASS)
        box(bm, F, (0, 3.5, 8.75), (.3, .3, .3), GREEN if k % 2 else RED)
    finish(bm, "OrbitalStrongroom_Body", root)
    hull("Collision_Body", root, octa(4.6, -7.2, 4.6, 6.6))
    hull("Collision_Top", root, octa(2, 6.6, 1.6, 9.7))
    hull("Collision_Base", root, corners(-3.8, 3.8, -3.8, 3.8, -9.4, -7.2))
    empty("Port_01", root, 1.5, (0, 0, 9.65), forward=(0, 0, 1))
    empty("Interact_01", root, 1, (0, -5.8, .1), forward=(0, -1, 0))
    return root


def main():
    scene = bd.begin()
    MATS.append(material("Faded armor", (.115, .045, .042), 0, .85))
    scene.frame_start, scene.frame_end = 1, 91
    made = {}
    for fn, path in ((derelict, "derelict"), (beacon, "beacon"), (relay, "satellite_a"), (strongroom, "satellite_b")):
        before = set(bpy.data.objects)
        root = fn()
        group = [root, *root.children_recursive]
        unwrap([o for o in group if o.type == "MESH" and not helper(o)])
        bpy.context.view_layer.update()
        pts = [o.matrix_world @ v.co for o in solids(group) for v in o.data.vertices]
        for o in solids(group):
            if not o.data.color_attributes and path == "derelict":
                paint(o)
        export(f"space/{path}.glb", group, "ACTIVE" if path == "derelict" else "MATERIAL")
        for o in solids(group):
            if not o.data.color_attributes:
                paint(o)
        print("BUILD OK", path, "triangles", count(group), "size", [round(max(p[i] for p in pts) - min(p[i] for p in pts), 1) for i in range(3)])
        made[path] = group
        for o in group:                              # out of the way of the next file's names
            o.name = f"{path}~{o.name}"
    show_soot()
    studio(1.1)
    pose(made["beacon"], Beacon_Pulse=26)
    made["satellite_a"][0].location, made["satellite_b"][0].location = (-10, 0, 0), (10, 4, 0)
    made["satellite_a"][0].rotation_euler, made["satellite_b"][0].rotation_euler = (.12, .15, .5), (.1, -.12, .35)
    for name, loc, target, lens, keys in (("33_derelict", (62, -62, 24), (0, -1, 1), 40, ["derelict"]), ("34_beacon", (17, -35, 6), (0, 0, 1.3), 50, ["beacon"]), ("35_satellites", (0, -54, 11), (0, 0, .4), 50, ["satellite_a", "satellite_b"]),
                                          ("draft_derelict_entry", (22, -20, 5), (2, -13, 2), 30, ["derelict"])):
        if ONLY and name not in ONLY or not ONLY and name.startswith("draft"):
            continue
        for k, g in made.items():
            for o in g:
                o.hide_render = k not in keys or helper(o) or "Collision_" in o.name or "Trigger_" in o.name
        aim(loc, target, lens)
        shoot(name)


if __name__ == "__main__":
    main()
