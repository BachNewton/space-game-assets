"""Builds the traffic-control bridge at the top of Compound Interest: an octagonal room with windows on all eight faces.

Run through the fleet queue:  run_blender.py build_bridge.py [--draft] [--only 12_bridge_wide,...]
Origin: centre of the floor, bow along -Y. In the ship the floor lies at z = 47.30, so the windows match the exterior.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from build_ship import *  # noqa: E402,F403
import ombrey  # noqa: E402

DECK = 47.30                                         # bridge floor in ship coordinates
WALL, TALL = 8.0, 3.20                               # inner apothem, ceiling height
SILL, HEAD = 46.9 + 2.15 - .81 - DECK, 46.9 + 2.15 + .81 - DECK          # exterior panes: 1.72 x 1.62 m, three to a face
SEAT_R = 6.15
SEATS = [(0, 0, "Helm"), (1, 0, "Guns"), (2, 0, "PierTraffic"), (5, 0, "Drive"), (6, 0, "Shields"), (7, 0, "Signals")]


def seat(bm, W):
    """Drawn in the sitter's own frame, facing -Y. Cushion top .50 m."""
    lathe(bm, [(.30, 0), (.30, .04), (.12, .08), (.10, .30), (.16, .34)], [BRASS, STEEL, STEEL, BRASS], 16, W)
    skin(bm, [[W @ Vector((x * k, y * k - .02, z)) for x, y in chamfered(.32, .28, .08)] for z, k in ((.33, .90), (.37, 1), (.46, 1), (.50, .93))], [BRASS, SHADE, SHADE], SHADE)
    for z0, z1, w, m in ((.56, 1.02, .27, SHADE), (1.05, 1.30, .24, SHADE), (1.36, 1.56, .15, SHADE)):       # ribbed back and headrest
        n = max(round((z1 - z0) / .10), 1)
        for i in range(n):
            a, b = z0 + (z1 - z0) * i / n, z0 + (z1 - z0) * (i + 1) / n - .012
            prism(bm, W @ T(0, 0, (a + b) / 2) @ R(180, "Z"), chamfered(w, (b - a) / 2, .02), -.330, -.262, m)
    prism(bm, W @ T(0, 0, .97) @ R(180, "Z"), chamfered(.31, .47, .10), -.395, -.330, BURG)
    prism(bm, W @ T(0, 0, .97) @ R(180, "Z"), chamfered(.24, .40, .08), -.415, -.390, CREAM)
    box(bm, W, (0, .36, 1.46), (.10, .05, .30), BRASS)
    beam(bm, W, (0, .30, .20), (0, .37, .60), .09, STEEL)
    for s in (-1, 1):
        beam(bm, W, (s * .315, .34, .52), (s * .315, .34, 1.40), .035, BRASS)
        beam(bm, W, (s * .37, .30, .62), (s * .37, .02, .62), .05, BRASS)        # short arm rests
        box(bm, W, (s * .37, .12, .66), (.08, .30, .04), SHADE)
        beam(bm, W, (s * .14, .262, 1.30), (s * .19, .25, .62), .040, CREAM)     # harness, parked on the back
        box(bm, W, (s * .165, .240, .98), (.07, .02, .05), BRASS)
        beam(bm, W, (s * .32, .24, .46), (s * .30, -.20, .44), .03, CREAM)
    beam(bm, W, (-.24, .415, 1.33), (.24, .415, 1.33), .035, BRASS)              # grab bar behind the headrest


def console(bm, W, kind):
    """Desk open for the knees, two screens under the window line, keys and one feature that tells the posts apart."""
    prof = [(-.47, .745), (-.47, .785), (-.86, .835), (-1.10, 1.03), (-1.20, 1.04), (-1.30, .98), (-1.30, .0), (-1.00, .0), (-1.00, .66), (-.86, .70)]
    side = [BRASS, SHADE, BURG, BRASS, BURG, BURG, STEEL, BURG, STEEL, STEEL]
    skin(bm, [[W @ Vector((x, y, z)) for y, z in prof] for x in (-1.35, -1.29, 1.29, 1.35)], [[BRASS] * 10, side, [BRASS] * 10], BURG)
    D = W @ T(0, -.665, .814) @ R(-7.3, "X")         # key deck plane
    P = W @ T(0, -.98, .936) @ R(-39, "X")           # screen plane
    for x in (-.82, 0, .82):
        prism(bm, P @ T(x, 0, 0) @ R(90, "X"), chamfered(.37, .115, .03), -.004, .012, BRASS)
        prism(bm, P @ T(x, 0, 0) @ R(90, "X"), chamfered(.34, .092, .025), .0, .017, SHADE)
        n = 9
        for i in range(n):                           # bar and trace graphics, no writing
            h = .03 + .11 * abs(math.sin(i * 1.3 + x * 5 + len(kind)))
            box(bm, P, (x - .26 + i * .065, -.07 + h / 2, .019), (.036, h, .004), GOLD if i % 3 else LIGHT)
    for bx in (-1, 1):
        for i in range(9):
            for j in range(4):
                m = GOLD if (i * 7 + j * 3 + len(kind)) % 11 == 0 else CREAM if (i + j) % 5 else BRASS
                box(bm, D, (bx * (.40 + i * .092), -.10 + j * .065, .010), (.068, .044, .024), m)
    for s in (-1, 1):
        box(bm, W, (s * 1.32, -.47, .80), (.05, .05, .09), BRASS)
    beam(bm, W, (-1.32, -.47, .85), (-.95, -.47, .85), .03, BRASS)               # grab rail on the desk edge
    beam(bm, W, (1.32, -.47, .85), (.95, -.47, .85), .03, BRASS)
    if kind in ("Helm", "Guns"):                     # twin grips
        for s in (-1, 1):
            lathe(bm, [(.05, 0), (.045, .02), (.018, .03), (.020, .09), (.028, .12), (.018, .14)], [BRASS, BRASS, SHADE, SHADE, GOLD if kind == "Guns" else BRASS], 12, D @ T(s * .19, -.05, 0))
    elif kind == "PierTraffic":                      # one slide per pier
        for i in range(4):
            box(bm, D, (-.18 + i * .12, 0, .004), (.018, .24, .012), SHADE)
            box(bm, D, (-.18 + i * .12, -.07 + i * .045, .022), (.05, .03, .04), GOLD)
    elif kind == "Drive":                            # coil dial: eight lights in a ring
        lathe(bm, [(.13, -.01), (.13, .02), (.10, .03)], [BRASS, SHADE], 24, D)
        for k in range(8):
            box(bm, D @ R(45 * k, "Z"), (0, .10, .028), (.030, .026, .012), GOLD)
    elif kind == "Shields":                          # domed ship plot
        lathe(bm, [(.14, -.01), (.14, .015), (.12, .02)], BRASS, 24, D)
        lathe(bm, [(.10, .015), (.085, .06), (.05, .085), (.01, .095)], GOLD, 16, D)
    else:
        for i in range(3):
            lathe(bm, [(.035, 0), (.035, .03), (.026, .045)], [SHADE, BRASS], 12, D @ T(-.12 + i * .12, 0, 0))


def room(root):
    bm, wn = bmesh.new(), bmesh.new()
    face = WALL * TAN
    # floor: plates, a brass ring for the walkway and the raised step of command
    lathe(bm, [(WALL + .30, -.30), (WALL + .30, -.02), (WALL + .30, 0)], STEEL, 8)
    for k in range(8):
        F = face_rot(k)
        for r0, r1, m in ((5.25, 7.95, SHADE), (3.05, 5.15, STEEL)):
            n = 3 if r0 > 4 else 2
            for i in range(n):
                u0, u1 = -1 + 2 * i / n, -1 + 2 * (i + 1) / n
                slab(bm, [F @ Vector(p) for p in ((u0 * r0 * TAN + .02, r0, 0), (u1 * r0 * TAN - .02, r0, 0), (u1 * r1 * TAN - .02, r1, 0), (u0 * r1 * TAN + .02, r1, 0))][::-1], .015, m, .012)
        box(bm, F, (0, 5.20, .010), (2 * 5.2 * TAN, .07, .022), BRASS)
        for i in range(-2, 3):                       # floor lights along the walkway
            box(bm, F, (i * .46, 3.02, .02), (.16, .05, .03), LIGHT)
    lathe(bm, [(2.90, 0), (2.90, .15), (2.82, .18)], [BURG, BRASS], 8)
    lathe(bm, [(2.80, .17), (2.80, .185)], SHADE, 8)
    # walls: real window openings that line up with the ship's exterior
    for k in range(8):
        F, C = face_rot(k), corner_rot(k)
        for z0, z1, t in ((0, SILL, .34), (HEAD, TALL, .34)):
            box(bm, F, (0, WALL + t / 2, (z0 + z1) / 2), (2 * face + .28, t, z1 - z0), STEEL)
        for x0, x1 in ((-face - .14, -3.02), (-1.30, -.86), (.86, 1.30), (3.02, face + .14)):
            box(bm, F, ((x0 + x1) / 2, WALL + .17, (SILL + HEAD) / 2), (x1 - x0, .34, HEAD - SILL), CREAM)
        for i in (-1, 0, 1):
            x, zc = i * 2.16, (SILL + HEAD) / 2
            pane(wn, [F @ Vector((x + a * .86, WALL + .22, zc + b * .81)) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))], (0, 0, 1))
            for a in (-1, 1):                        # brass window frames
                box(bm, F, (x + a * .89, WALL - .015, zc), (.07, .07, 1.76), BRASS)
                box(bm, F, (x, WALL - .015, zc + a * .845), (1.85, .07, .07), BRASS)
            plate(bm, F, x - 1.02, x + 1.02, .16, SILL - .16, WALL, -.05, BURG, .04)
            if k not in (3, 4):                      # ledger drawers under the windows
                h = (SILL - .48) / 2
                for j in range(8):
                    u, z = x - .69 + (j % 4) * .46, .24 + h * (j // 4 + .5)
                    box(bm, F, (u, WALL - .06, z), (.42, .04, h - .04), SHADE)
                    box(bm, F, (u, WALL - .09, z), (.14, .03, .03), BRASS)
            plate(bm, F, x - 1.02, x + 1.02, HEAD + .16, TALL - .20, WALL, -.05, BURG, .04)
            box(bm, F, (x, WALL - .03, .08), (1.9, .06, .05), LIGHT)             # skirting light
        # corner ribs carry the roof
        rad = WALL * SEC
        prism(bm, C @ T(0, 0, TALL / 2), chamfered(.21, TALL / 2, .02), rad - .22, rad + .30, CREAM)
        box(bm, C, (0, rad - .24, TALL / 2), (.09, .05, TALL - .3), BRASS)
        beam(bm, C, (0, rad - .20, TALL - .16), (0, 1.75, TALL - .16), .30, CREAM)
        box(bm, C, (0, (rad + 1.6) / 2, TALL - .33), (.07, rad - 2.0, .05), BRASS)
        handrail(bm, C @ T(0, rad - .24, 0) @ R(180, "Z") @ T(-.0, 0, 0), .16, 0, .9, 1.7, .09)
        # ceiling coffers with sloped sides
        for r0, r1 in ((1.8, 3.9), (4.1, 6.2)):
            q = [F @ Vector(p) for p in ((-r0 * TAN + .2, r0, TALL - .02), (r0 * TAN - .2, r0, TALL - .02), (r1 * TAN - .2, r1, TALL - .02), (-r1 * TAN + .2, r1, TALL - .02))]
            slab(bm, [Vector((p.x, p.y, TALL - .02)) for p in q], .10, BURG, .06)
            m = (r0 + r1) / 2
            box(bm, F, (0, m, TALL - .14), (2 * m * TAN - 1.1, .22, .05), LIGHT)
            for i in range(-1, 2, 2):
                box(bm, F, (0, m + i * .42, TALL - .13), (2 * m * TAN - .9, .05, .05), BRASS)
        box(bm, F, (0, 5.0, TALL - .30), (2.9, .05, .05), BRASS)                 # overhead grab rail
        for x in (-1.4, 0, 1.4):
            box(bm, F, (x, 5.0, TALL - .16), (.04, .04, .30), BRASS)
    lathe(bm, [(WALL + .35, TALL), (WALL + .35, TALL + .25)], STEEL, 8)
    lathe(bm, [(1.75, TALL - .32), (1.75, TALL), (1.45, TALL), (1.45, TALL - .32)], [BRASS, STEEL, SHADE, BRASS], 8, None, closed=True)
    lathe(bm, [(1.40, TALL - .16), (1.40, TALL - .08)], CREAM, 8)
    lathe(bm, [(1.05, TALL - .24), (1.05, TALL - .17), (.90, TALL - .17), (.90, TALL - .24)], LIGHT, 8, None, closed=True)
    # stair head at the stern, with pressure doors facing the table
    F = face_rot(4)
    for s in (-1, 1):
        box(bm, F, (s * 1.45, 6.25, 1.20), (.30, 1.7, 2.40), BURG)
        box(bm, F, (s * 1.45, 5.38, 1.20), (.34, .08, 2.44), BRASS)
        box(bm, F, (s * .98, 5.52, 1.12), (.66, .10, 2.24), STEEL)
        handrail(bm, F @ T(0, 5.34, 0) @ R(180, "Z"), s * 1.45, 0, .9, 1.7, .08)
        box(bm, F, (s * 1.62, 6.3, 1.5), (.05, .9, .7), CREAM)
    box(bm, F, (0, 6.25, 2.46), (3.2, 1.8, .14), CREAM)
    box(bm, F, (0, 5.45, 2.31), (2.7, .22, .16), BRASS)
    box(bm, F, (0, 5.32, 2.31), (.7, .04, .06), GOLD)
    box(bm, F, (0, 7.08, 1.2), (2.9, .06, 2.4), CREAM)
    box(bm, F, (0, 6.3, 2.36), (1.4, .6, .05), LIGHT)
    for i in range(6):                               # steps going down behind the doors
        box(bm, F, (0, 5.75 + i * .22, .012 - i * .001), (1.3, .03, .02), BRASS)
    # port quarter: the lookout, a step and a rail right at the glass, between two emergency lockers with bench tops
    F = face_rot(3)
    box(bm, F, (0, 7.30, .03), (1.34, 1.0, .06), BURG)
    box(bm, F, (0, 6.82, .035), (1.34, .05, .07), BRASS)
    for i in range(5):
        box(bm, F, (0, 6.98 + i * .15, .062), (1.1, .05, .008), SHADE)
    beam(bm, F, (-.80, 7.86, 1.02), (.80, 7.86, 1.02), .055, BRASS)
    for x in (-.80, .80):
        beam(bm, F, (x, 7.86, 1.02), (x, 8.02, .96), .045, BRASS)
    for i in (-1, 1):
        prism(bm, F @ T(i * 1.55, 0, .42), chamfered(.72, .38, .05), 7.45, 7.95, CREAM)
        prism(bm, F @ T(i * 1.55, 0, .42), chamfered(.60, .27, .04), 7.42, 7.5, BURG)
        box(bm, F, (i * 1.55, 7.40, .42), (.22, .04, .06), BRASS)
        box(bm, F, (i * 1.55, 7.70, .84), (1.40, .52, .07), SHADE)
    finish(bm, "BridgeRoom", root)
    finish(wn, "BridgeWindows", root, normals=False)


def table(root):
    """The cargo table: every pier, vault and mooring as a small gold model, under a rail the standing officers hold."""
    bm = bmesh.new()
    U = T(0, 0, .18)
    lathe(bm, [(.95, 0), (.95, .06), (.70, .14), (.62, .60), (1.05, .78), (1.32, .82), (1.32, .92), (1.24, .95)], [BRASS, BURG, BURG, CREAM, BURG, BRASS, SHADE], 8, U)
    lathe(bm, [(1.12, .945), (1.12, .955)], STEEL, 8, U)
    lathe(bm, [(1.42, .86), (1.47, .86), (1.47, .91), (1.42, .91)], BRASS, 8, U, closed=True)                                  # grab rail
    for k in range(8):
        C, F = U @ corner_rot(k), U @ face_rot(k)
        beam(bm, C, (0, 1.36, .84), (0, 1.52, .885), .045, BRASS)
        for i in range(-2, 3):
            box(bm, F, (i * .17, 1.18, .958), (.11, .06, .014), GOLD if (i + k) % 3 == 0 else CREAM)
        box(bm, F, (0, .66, .36), (.34, .10, .30), CREAM)
        for i in range(8):
            box(bm, U @ R(45 * k + 5.6 * i, "Z"), (0, 1.055, .962), (.012, .05 if i else .09, .008), GOLD)
    S = U @ T(0, 0, 1.06) @ Matrix.Scale(.0125, 4)   # the ship herself, 1:80
    for z0, z1, step in ((-19, 14, 3.3), (14, 46, 3.2)):
        for i in range(10):
            z = z0 + i * step
            p = curve(FORM_LITE, z)
            loop = [(-p[2], -p[0]), (p[2], -p[0]), (p[1], -9), (p[1], 9), (p[2], p[3]), (-p[2], p[3]), (-p[1], 9), (-p[1], -9)]
            for a, b in zip(loop, loop[1:] + loop[:1]):
                beam(bm, S, (*a, z), (*b, z), .8, GOLD)
    for s, z in ((1, 21), (1, -9), (-1, 17), (-1, -3)):
        box(bm, S, (s * 36, 0, z), (28, 4, 3.4), CREAM)
        for y in (-6.5, 6.5):
            box(bm, S, (s * 37, y, z), (11, 4, 4), LIGHT if y > 0 else BRASS)
    for a, z in ((17, -25), (14, -34), (10, -43)):
        lathe(bm, [(a, z - 3.6), (a, z + 3.6)], BURG, 8, S)
        lathe(bm, [(a + .5, z - .8), (a + .5, z + .8)], GOLD, 8, S)
    box(bm, S, (0, 38, 0), (20, 26, 20), BRASS)
    finish(bm, "CargoTable", root)


FORM_LITE = [(-19, 17, 15, 7.5, 16), (-12, 23.5, 20, 9.6, 20), (13, 23.8, 19.4, 9.5, 23), (22, 53, 19, 8.4, 33), (26, 66, 19.8, 7.8, 36), (37, 66, 19.8, 7.8, 35), (42, 53, 17, 7.2, 28), (46, 20, 11, 5.6, 15)]


def main():
    scene = setup()
    MATS[GLASS].node_tree.nodes["Principled BSDF"].inputs["Specular IOR Level"].default_value = .03     # anti-glare coating: cabin lamps must not mirror in the view
    root = empty("CompoundInterest_Bridge", None, 2)
    room(root)
    table(root)
    stations = []
    for n, (k, x, kind) in enumerate(SEATS):
        F = face_rot(k)
        W = F @ T(x, SEAT_R, .024) @ R(180, "Z")
        bm = bmesh.new()
        seat(bm, W)
        finish(bm, f"Seat_{kind}", root, W.translation)
        bm = bmesh.new()
        console(bm, W, kind)
        finish(bm, f"Console_{kind}", root)
        stations.append(empty(f"Seat_{n + 1:02d}", root, .5, W.translation, forward=F.to_3x3() @ Vector((0, 1, 0))))
        hull(f"Collision_Seat_{kind}", root, corners(-.38, .38, -.30, .42, 0, 1.56, W))
        hull(f"Collision_Console_{kind}", root, corners(-1.36, 1.36, -1.31, -.47, 0, 1.05, W))
    # the Principal looks forward over the table; the Auditor faces them across it
    stand = [empty("Stand_01", root, .5, (0, 2.05, .195), forward=(0, -1, 0)), empty("Stand_02", root, .5, (0, -2.05, .195), forward=(0, 1, 0))]
    out = face_rot(3).to_3x3() @ Vector((0, 1, 0))
    stand.append(empty("Stand_03", root, .5, out * 7.22 + Vector((0, 0, .068)), forward=out))    # the lookout
    empty("Ship_Origin", root, 1, (0, 0, -DECK))     # parent the ship here and it lines up with this room
    F = face_rot(4)
    doors = []
    for s in (-1, 1):
        bm = bmesh.new()
        prism(bm, F @ T(s * .325, 0, 1.125), chamfered(.325, 1.085, .04), 5.40, 5.46, BURG)
        prism(bm, F @ T(s * .325, 0, 1.45), chamfered(.18, .40, .05), 5.375, 5.41, CREAM)
        box(bm, F, (s * .06, 5.375, 1.02), (.04, .05, .34), BRASS)
        ob = finish(bm, f"PressureDoor_{'Port' if s < 0 else 'Stbd'}", root, F @ Vector((s * .325, 5.43, 1.1)))
        hull(f"Collision_{ob.name}", ob, corners(-.33, .33, -.05, .05, -1.1, 1.1))
        doors.append((ob, F.to_3x3() @ Vector((s, 0, 0))))
    screens = []
    for k in (0, 1, 2, 3, 5, 6, 7):                  # smoked glare screens, stowed flat under the header; the stair head shades the stern
        F = face_rot(k)
        bm = bmesh.new()
        for i in (-1, 0, 1):
            x, w = i * 1.95, 1.62 if i else 1.98
            box(bm, I, (x, -.50, 0), (w, .92, .018), SHADE)
            for a in (-1, 1):
                box(bm, I, (x + a * (w / 2 - .01), -.50, 0), (.05, .98, .04), BRASS)
                box(bm, I, (x, -.50 + a * .475, 0), (w, .05, .04), BRASS)
            for j in range(4):
                box(bm, I, (x, -.18 - j * .21, .012), (w - .08, .02, .02), STEEL)
        lathe(bm, [(.030, -2.8), (.030, 2.8)], BRASS, 10, R(90, "Y"))
        ob = finish(bm, f"GlareScreen_{k + 1}", root)
        ob.matrix_basis = F @ T(0, WALL - .20, HEAD + .16)
        screens.append(ob)
    # simplified collision
    hull("Collision_Floor", root, octa(WALL + .3, -.3, WALL + .3, 0))
    hull("Collision_Step", root, octa(2.90, 0, 2.90, .18))
    hull("Collision_Table", root, octa(1.47, .18, 1.47, 1.13))
    hull("Collision_Ceiling", root, octa(WALL + .3, TALL, WALL + .3, TALL + .3))
    for s, label in ((-1, "A"), (1, "B")):
        hull(f"Collision_Locker_{label}", root, corners(*sorted((s * .82, s * 2.3)), 7.4, 8, 0, .88, face_rot(3)))
    hull("Collision_LookoutStep", root, corners(-.67, .67, 6.8, 7.8, 0, .06, face_rot(3)))
    hull("Collision_LookoutRail", root, corners(-.82, .82, 7.82, 8, .9, 1.05, face_rot(3)))
    for k in range(8):
        hull(f"Collision_Wall_{k + 1}", root, corners(-3.45, 3.45, WALL, WALL + .34, 0, TALL, face_rot(k)))
    for s in (-1, 1):
        hull(f"Collision_StairHead_{'P' if s < 0 else 'S'}", root, corners(*sorted((s * .65, s * 1.62)), 5.36, 5.6, 0, 2.5, face_rot(4)))
        hull(f"Collision_StairSide_{'P' if s < 0 else 'S'}", root, corners(*sorted((s * 1.30, s * 1.62)), 5.36, 7.1, 0, 2.5, face_rot(4)))
    group = [root, *root.children_recursive]
    unwrap(group)
    scene.frame_start, scene.frame_end = 1, 60
    for ob, d in doors:
        move_clip("PressureDoor_Open", ob, [(1, (0, 0, 0), None), (30, tuple(d * .63), None)])
    for ob in screens:
        move_clip("GlareScreens_Tilt", ob, [(1, None, 0), (50, None, 68)], axis=0)
    export("compound_interest_bridge.glb", group)
    print("BUILD OK triangles", count(group), "materials", len({m.name for o in solids(group) for m in o.data.materials}))
    parts = [o for o in solids(group)]
    for clip, movers, f in (("PressureDoor_Open", [d for d, _ in doors], 30), ("GlareScreens_Tilt", screens, 50)):
        for fr in (1, f // 2, f):
            pose(group, **{clip: fr})
            trees = {o.name: tree(o) for o in parts}
            hits = {(m.name, n) for m in movers for n, t in trees.items() if n != m.name and trees[m.name].overlap(t)}
            print("CHECK", clip, fr, sorted(hits) or "clear")
    pose(group)

    # ---- presentation: the crew at their posts and the ship outside
    import build_character
    studio(1)
    crew = []
    for i, e in enumerate(stations + stand):
        arm, pieces, socks, clips = build_character.make()
        arm.matrix_world = e.matrix_world.copy()
        if e.name.startswith("Seat"):
            ombrey.set_pose(arm, ombrey.seated(0, (i % 3 - 1) * 5, (i % 4 - 1.5) * 9), ombrey.SEAT_DROP)
        else:
            turns = ombrey.stand(0, 4)
            turns["head"] = [(ombrey.X, 9)]
            if e.name == "Stand_03":                 # off watch, both hands on the lookout rail
                turns.update({f"upper_arm_{a}": [(ombrey.Y, 14 * q), (ombrey.X, -18)] for a, q in (("L", 1), ("R", -1))})
                turns.update({f"forearm_{a}": [(ombrey.X, -48)] for a in "LR"})
            if e.name == "Stand_02":
                turns.update({"upper_arm_R": [(ombrey.Y, -14), (ombrey.X, -30)], "forearm_R": [(ombrey.X, -52)], "hand_R": [(ombrey.ROLL_R, 80)]})
            ombrey.set_pose(arm, turns)
        crew.append((arm, pieces, e))
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    from mathutils.bvhtree import BVHTree
    trees = {o.name: tree(o) for o in parts}
    for arm, pieces, e in crew:
        ev = pieces[0].evaluated_get(dg)
        me = ev.to_mesh()
        t = BVHTree.FromPolygons([ev.matrix_world @ v.co for v in me.vertices], [p.vertices[:] for p in me.polygons])
        print("CHECK person at", e.name, {n: len(h) for n, q in trees.items() if (h := q.overlap(t))} or "touches nothing")
        if e.name == "Stand_03":
            print("CHECK lookout contact heights", sorted({round(me.polygons[y].center.z + .068, 1) for q in trees.values() for _, y in q.overlap(t)}))
        ev.to_mesh_clear()
    bpy.ops.import_scene.gltf(filepath=os.path.join(HERE, "compound_interest.glb"))
    for ob in list(bpy.context.selected_objects):
        if ob.name.startswith(("Collision_", "Trigger_")) or ob.type == "MESH" and ob.name.startswith("SensorDrum"):
            bpy.data.objects.remove(ob)
            continue
        if ob.animation_data:
            for tr in ob.animation_data.nla_tracks:
                tr.mute = True
        if ob.type == "MESH" and ob.name.startswith(("CoreHull", "RecessedWindows", "ExternalGear", "ArmorPlating")):
            b = bmesh.new()                          # this room stands in for the solid control room outside
            b.from_mesh(ob.data)
            bmesh.ops.delete(b, geom=[v for v in b.verts if v.co.z > 46.95 and math.hypot(v.co.x, v.co.y) < 11], context="VERTS")
            b.to_mesh(ob.data)
            b.free()
    ship = bpy.data.objects.get("CompoundInterest")
    ship.location.z = -DECK
    bpy.ops.import_scene.gltf(filepath=os.path.join(HERE, "home-system", "bodies", "vaultmere.glb"))
    print("BUILD world", [(o.name, o.type) for o in bpy.context.selected_objects])
    for o in [o for o in bpy.context.selected_objects if o.type in ('LIGHT', 'CAMERA')]:
        bpy.data.objects.remove(o)
    for o in bpy.context.selected_objects:           # these windows look down on the daylit side
        o.hide_render = o.hide_render or o.name.startswith("NightLights")
    world = [o for o in bpy.context.selected_objects if o.parent is None]
    pts = [o.matrix_world @ Vector(c) for o in bpy.context.selected_objects if o.type == "MESH" for c in o.bound_box]
    k = 900 / max(max(p.x for p in pts) - min(p.x for p in pts), 1e-6)
    for o in world:                                  # the home world fills the forward windows
        o.scale = [s * k for s in o.scale]
        o.location = (330, -1250, 60)
    for k in range(8):
        p = face_rot(k) @ Vector((0, 4.6, TALL - .35))
        lamp("AREA", p, 130, size=2.4, size_y=.6)
    lamp("AREA", (0, 0, TALL - .4), 55, size=2, size_y=2)
    lamp("POINT", (0, 0, 1.75), 26, color=(1, .7, .25), size=.5)
    if DRAFT is False:
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "compound_interest_bridge.blend"))
    for name, loc, target, lens, clips in (
            ("12_bridge_wide", (4.2, 5.6, 2.55), (-1.6, -3.4, .85), 19, {}), ("13_bridge_station", (-3.0, -3.6, 1.75), (.35, -6.7, 1.0), 26, {}),
            ("14_bridge_view", (1.15, 3.35, 2.02), (-.35, -9, 1.35), 24, {}), ("draft_bridge_screens", (-4.2, 3.5, 2.3), (3, -5, 1.2), 20, dict(GlareScreens_Tilt=50))):
        if ONLY and name not in ONLY or not ONLY and name.startswith("draft"):
            continue
        pose(group, **clips)
        aim(loc, target, lens)
        shoot(name)


if __name__ == "__main__":
    main()
