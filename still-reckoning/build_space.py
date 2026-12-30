"""Things of the Quiet Order found in space: a derelict, a beacon and two satellites.

Run: python ../tools/run_blender.py build_space.py [draft] [none | 33_derelict 34_beacon 35_satellites]
Writes space/derelict.glb, beacon.glb, satellite_a.glb, satellite_b.glb and renders/33_* to 36_*.

Derelict "Unfinished Sentence": a 62 m survey ship, four generations older, one thick blade with two short drive blades.
    Through the open airlock and a deck hatch lies the reading room, where the crew wrote their record on the wall.
Beacon "Plain Statement": 14 m, two slabs with a light between them that opens and closes.
Satellite A "Long Ear": 19 m, three radio apertures on one ruled boom. It listens.
Satellite B "Second Opinion": 8 m, a clock and relay. It checks everyone else's time.
"""
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector, noise

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_ship as kit
from build_ship import CABIN_LIGHT, CHAR, COMP, DRIVE, GLASS, GOLD, HULL, MATS, WHITE, beam, box, empty, finish, hatch, lathe, solid, tube

scene = kit.scene
rnd = random.Random(19)
MATS += [kit.material("Aged hull", (.200, .182, .160), .2, .72), kit.material("Aged dark", (.060, .056, .054), .15, .80), kit.material("Tarnished gold", (.36, .27, .15), .8, .55),
         kit.material("Dead light", (.05, .045, .04), 0, .4), kit.material("Last power", (1.0, .55, .22), 0, .5, 1.6)]
OLD, OLDDARK, TARNISH, DEAD, LAST = range(len(MATS) - 5, len(MATS))


def slab(bm, x, thick, a, b, h, rake, mats, z0=0.0, n=8):
    """Upright blade: curved narrow ends, leading edge raked toward the top."""
    rows = []
    for i in range(n + 1):
        k = i / n
        y0, y1, w = a + rake * k ** 1.6, b - (b - a) * .08 * k, thick / 2 * (1 - .10 * k)
        r = min(thick * .7, (b - a) * .25)
        arc = [(math.sin(t), math.cos(t)) for t in (-math.pi / 2 + math.pi * j / 8 for j in range(9))]
        rows.append([Vector((x - w * s, y0 + r * (1 - c), z0 + h * k)) for s, c in arc] + [Vector((x + w * s, y1 - r * (1 - c), z0 + h * k)) for s, c in arc])
    kit.ring_loft(bm, rows, [mats[i % len(mats)] for i in range(n)])


def reading_room(bm, top, p, y0, y1, x0, x1, hole):
    """Where the crew kept their record. Down is toward the stern (+Y); X runs into the ship. The last line on the wall stops short."""
    zc, hx0, hx1, hz0, hz1 = p.z, *hole
    z0, z1 = zc - 1.3, zc + 1.3
    box(bm, (x0, y1 - .06, z0), (x1, y1, z1), OLDDARK)
    box(bm, (x0, y0, z0), (x0 + .05, y1, z1), OLD)
    box(bm, (x1 - .05, y0, z0), (x1, y1, z1), OLD)
    for z, e in ((z0, .05), (z1, -.05)):
        box(bm, (x0, y0, z), (x1, y1, z + e), OLD)
    for a, b in (((x0, z0), (x1, hz0)), ((x0, hz1), (x1, z1)), ((x0, hz0), (hx0, hz1)), ((hx1, hz0), (x1, hz1))):
        box(bm, (a[0], y0, a[1]), (b[0], y0 + .05, b[1]), OLDDARK)
    for e in (.12, .56):                   # ladder down from the hatch, on the outer wall
        beam(bm, (x1 - .16, y0 - .2, hz0 + e), (x1 - .16, y1 - .06, hz0 + e), .05, TARNISH)
    for k in range(9):
        beam(bm, (x1 - .16, y0 + .1 + k * .30, hz0 + .12), (x1 - .16, y0 + .1 + k * .30, hz0 + .56), .04, TARNISH)
    # the wall of record: thirty-one ruled lines, each as long as the wall. The thirty-second stops, and still has power
    wx0, wx1 = x0 + .35, x1 - .35
    box(bm, (wx0 - .12, y0 + .50, z0 + .04), (wx1 + .12, y0 + 2.25, z0 + .08), OLDDARK)
    for k in range(17):
        yy = y0 + .60 + k * .095
        if k < 16:
            r, x = random.Random(k), wx0
            while x < wx1 - .05:           # words of unequal length
                n = min(.10 + .28 * r.random(), wx1 - x)
                box(bm, (x, yy, z0 + .075), (x + n, yy + .022, z0 + .092), TARNISH)
                x += n + .05
        else:
            for a, b in ((0, .30), (.35, .52), (.57, .98), (1.03, 1.16)):
                box(bm, (wx0 + a, yy, z0 + .075), (wx0 + b, yy + .022, z0 + .095), LAST)
    beam(bm, (wx0 + 1.24, y0 + 2.10, z0 + .20), (wx0 + 1.33, y0 + 1.96, z0 + .42), .018, TARNISH)       # the stylus, where it drifted to
    # a long table against the other wall: two seats, one pushed back, cups still in their holders
    box(bm, (x0 + .45, y1 - .84, z1 - .75), (x0 + 2.35, y1 - .78, z1 - .06), OLD)
    for x in (x0 + .55, x0 + 2.2):
        box(bm, (x, y1 - .78, z1 - .65), (x + .08, y1 - .06, z1 - .12), OLDDARK)
    for x, z in ((x0 + .9, z1 - 1.0), (x0 + 1.75, z1 - 1.45)):
        lathe(bm, (x, y1 - .06, z), (x, y1 - .55, z), [(0, .16, OLDDARK), (.04, .05, TARNISH), (.42, .05, TARNISH), (.42, .20, OLD), (.48, .20, OLD)], None, 16)
    for x in (x0 + .75, x0 + 1.95):
        lathe(bm, (x, y1 - .84, z1 - .25), (x, y1 - 1.2, z1 - .25), [(0, .055, TARNISH), (.02, .045, OLD), (.11, .050, OLD), (.11, .042, CHAR), (.03, .04, CHAR)], None, 14)
    for k in range(3):                     # slates left in a neat stack, one still lit
        box(bm, (x0 + 1.15, y1 - .868 - k * .03, z1 - .58), (x0 + 1.50, y1 - .842 - k * .03, z1 - .34), OLDDARK)
    box(bm, (x0 + 1.19, y1 - .936, z1 - .54), (x0 + 1.46, y1 - .927, z1 - .38), LAST)
    # the log core on the inner wall: the one thing they left running
    box(bm, (x0 + .05, y1 - 1.75, zc - .32), (x0 + .22, y1 - .70, zc + .32), OLDDARK)
    lathe(bm, (x0 + .20, y1 - 1.25, zc), (x0 + .5, y1 - 1.25, zc), [(0, .24, TARNISH), (.10, .22, TARNISH), (.10, .16, CHAR), (.05, .15, LAST), (.05, .02, LAST)], None, 24)
    for k in range(4):
        box(bm, (x0 + .21, y1 - .93, zc - .24 + k * .13), (x0 + .235, y1 - .86, zc - .16 + k * .13), LAST if k == 0 else DEAD)
    e = empty("Interact_01", top, .4, (x0 + .5, y1 - 1.25, zc), exhaust=(1, 0, 0))
    e["found"] = "Log core, still running. The crew's record, complete except for its last line."
    e = empty("Interact_02", top, .4, (wx0 + 1.2, y0 + 2.1, z0 + .2), exhaust=(0, 0, 1))
    e["found"] = "The wall of record. The last line stops in the middle."
    e = empty("Interact_03", top, .4, (x0 + 1.32, y1 - 1.0, z1 - .46), exhaust=(0, -1, 0))
    e["found"] = "A slate, still lit: the evacuation list, every name marked as safe."
    solid("Trigger_ReadingRoom", top, (x0, y0, z0), (x1, y1, z1))
    solid("Collision_ReadingTable", top, (x0 + .45, y1 - .84, z1 - .75), (x0 + 2.35, y1 - .06, z1 - .05))


def derelict():
    top = empty("UnfinishedSentence", None, 8)
    hull = kit.Hull(1, [(-31, -2.2, 3.2, 2.0), (-20, -4.4, 5.2, 4.4), (-4, -5.6, 6.2, 6.0), (18, -5.8, 6.2, 6.2), (27, -5.0, 5.4, 5.0)])
    bm = bmesh.new()
    hull.body(bm, kit.span(-31, 27, 34), [-26, -13, 1, 14], OLD, OLDDARK)
    shell = finish(bm, "Hull", top, smooth_shade=True)
    # one way in: the old crew airlock, its outer door gone, with the chamber and the first deck behind it
    y, v = -4.0, .05
    p = hull.skin(y, v)
    kit.cut(shell, (p.x - 4.4, y - 1.45, p.z - 1.3), (p.x - .5, y + 1.15, p.z + 1.3))
    kit.cut(shell, (p.x - .7, y - 1.28, p.z - .65), (p.x + 1.5, y + 1.1, p.z + .65))
    kit.cut(shell, (p.x - 4.4, y + 1.5, p.z - 1.3), (p.x - .5, y + 4.4, p.z + 1.3))        # the reading room, one deck down
    kit.cut(shell, (p.x - 1.75, y + 1.0, p.z + .20), (p.x - .85, y + 1.6, p.z + 1.10))      # and the way through its ceiling
    # a slow leak of time: two punctures and one long split, with the structure showing
    for yy, vv, ry, rz, dd, seed in ((13, .35, 4.6, 1.7, 2.2, 4), (-17, -.25, 1.7, 1.4, 1.6, 9)):
        c = hull.skin(yy, vv)
        tb = bmesh.new()
        bmesh.ops.create_icosphere(tb, subdivisions=3, radius=1)
        for q in tb.verts:
            d = q.co * (1 + .30 * noise.noise(q.co * 2 + Vector((seed, 0, 0))) + .18 * noise.noise(q.co * 5))
            q.co = Vector((c.x + d.x * dd, yy + d.y * ry, c.z + d.z * rz))
        for f in tb.faces:
            f.material_index = CHAR
        tool = finish(tb, "cutter", None)
        mod = shell.modifiers.new("Cut", "BOOLEAN")
        mod.object, mod.operation, mod.solver, mod.material_mode = tool, "DIFFERENCE", "EXACT", "TRANSFER"
        bpy.context.view_layer.objects.active = shell
        bpy.ops.object.modifier_apply(modifier="Cut")
        bpy.data.objects.remove(tool)
        rb = bmesh.new()
        for q in kit.span(yy - ry * .8, yy + ry * .8, max(2, int(ry * 1.4))):
            zs = kit.span(c.z - rz * 1.1, c.z + rz * 1.1, 6)
            pts = [hull.skin(q, hull.v(q, z), .22) for z in zs]
            miss = rnd.randrange(6)
            for i, (a, b) in enumerate(zip(pts, pts[1:])):
                if i != miss:
                    beam(rb, a, b, .14, OLDDARK, None, .22)
            box(rb, (c.x - dd * .95, q - .06, c.z - rz * .7), (c.x - dd * .35, q + .06, c.z + rz * .7), OLDDARK)
        for z in (-.5, .1, .55):
            tube(rb, (c.x - dd * .6, yy - ry, c.z + z * rz), (c.x - dd * .6, yy + ry, c.z + z * rz), .09, .09, TARNISH, None, 8)
        finish(rb, f"Puncture_{seed}", top)
    shell.data.set_sharp_from_angle(angle=math.radians(30))

    bm = bmesh.new()
    for s in (-1, 1):                      # frame of the way in, hinges bent, and a dim lamp that still has power
        box(bm, (p.x - .5, y - 1.54, p.z + s * .78 - .13), (p.x + .16, y + 1.36, p.z + s * .78 + .13), OLDDARK)
        edge = y + (1.24 if s > 0 else -1.42)
        box(bm, (p.x - .5, edge - .12, p.z - .9), (p.x + .16, edge + .12, p.z + .9), OLDDARK)
    box(bm, (p.x + .14, y - 1.48, p.z - .22), (p.x + .20, y - 1.36, p.z + .22), LAST)
    x0, x1 = p.x - 4.4, p.x - .55          # the room: floor toward the stern, ceiling toward the bow
    hx0, hx1, hz0, hz1 = p.x - 1.75, p.x - .85, p.z + .20, p.z + 1.10                       # floor, with an open deck hatch in it
    for a, b in (((x0, p.z - 1.3), (x1, hz0)), ((x0, hz1), (x1, p.z + 1.3)), ((x0, hz0), (hx0, hz1)), ((hx1, hz0), (x1, hz1))):
        box(bm, (a[0], y + 1.09, a[1]), (b[0], y + 1.15, b[1]), OLDDARK)
    for k in range(9):
        box(bm, (x0 + .3 + k * .4, y + 1.06, p.z - .7), (x0 + .4 + k * .4, y + 1.09, p.z + .12), OLD)
    for a, b in (((hx0 - .08, hz0 - .08), (hx1 + .08, hz0)), ((hx0 - .08, hz1), (hx1 + .08, hz1 + .08)), ((hx0 - .08, hz0), (hx0, hz1)), ((hx1, hz0), (hx1 + .08, hz1))):
        box(bm, (a[0], y + 1.04, a[1]), (b[0], y + 1.52, b[1]), TARNISH)
    box(bm, (hx0 - .10, y + .14, hz0 + .02), (hx0 - .04, y + 1.04, hz1 - .02), OLD)          # its lid stands open
    reading_room(bm, top, p, y + 1.5, y + 4.4, x0, x1, (hx0, hx1, hz0, hz1))
    box(bm, (x0, y - 1.45, p.z - 1.3), (x0 + .06, y + 1.15, p.z + 1.3), OLD)
    hatch(bm, Matrix(((0, 0, 1, x0 + .05), (0, 1, 0, y + .05), (-1, 0, 0, p.z), (0, 0, 0, 1))), 1.1, 2.1)
    for s in (-1, 1):
        box(bm, (x0, y - 1.45, p.z + s * 1.27 - .03), (x1, y + 1.1, p.z + s * 1.27 + .03), OLD)
        for k in range(3 if s < 0 else 2): # empty suit racks and lockers, one hanging open
            xk = x0 + .5 + k * 1.1 - (s > 0) * .25
            box(bm, (xk, y - .9, p.z + s * 1.0 - .22), (xk + .8, y + 1.06, p.z + s * 1.0 + .22), OLDDARK)
            box(bm, (xk + .35, y - .1, p.z + s * .78 - .03), (xk + .45, y + .1, p.z + s * .78 + .03), TARNISH)
    box(bm, (x0 + .08, y - .9, p.z + .75), (x0 + .16, y - .5, p.z + 1.1), LAST)
    # they left in good order: a lifeboat cradle stands empty, and a tether is still tied beside the open door
    m = hull.on(-10.6, -.50)
    lathe(bm, (0, 0, -.5), (0, 0, 1), [(0, 1.30, OLD), (.62, 1.22, OLD), (.72, 1.08, TARNISH), (.72, .98, CHAR), (.12, .92, CHAR), (.12, .05, CHAR)], m, 28)
    for k in range(4):
        a = math.tau * (k + .5) / 4
        d = Vector((math.cos(a), math.sin(a), 0))
        beam(bm, d * .90 + Vector((0, 0, -.3)), d * .90 + Vector((0, 0, .5)), .10, TARNISH, m)
        beam(bm, d * 1.15 + Vector((0, 0, .2)), d * 1.62 + Vector((0, 0, .42)), .20, OLDDARK, m, .08)      # clamps thrown open
    tie = Vector((p.x + .16, y - 1.05, p.z - 1.05))
    beam(bm, tie + Vector((-.1, 0, 0)), tie + Vector((.22, 0, 0)), .09, TARNISH)
    line = [tie + Vector((.2 + 3.4 * t + .35 * math.sin(5 * t), -4.6 * t * t - .5 * math.sin(7 * t), -1.6 * t + .7 * math.sin(4 * t))) for t in kit.span(0, 1, 22)]
    for a, b in zip(line, line[1:]):
        tube(bm, a, b, .028, .028, TARNISH, None, 6)
    box(bm, line[-1] - Vector((.05, .09, .03)), line[-1] + Vector((.05, .09, .03)), OLD)     # the clip at its end, closed on nothing
    # windows gone dark, one ruled line of them, and two still lit
    for i, yy in enumerate(range(-24, 24, 2)):
        for vv in ((.55,) if i % 4 else (.55, -.45)):
            if abs(yy - 13) < 6 or abs(yy - y) < 3 and vv > 0 or abs(yy + 17) < 3 or vv < 0 and abs(yy + 10) < 3:
                continue
            m = hull.on(yy, vv)
            box(bm, (-.34, -.50, -.1), (.34, .50, .04), OLD, m)
            box(bm, (-.22, -.38, 0), (.22, .38, .06), LAST if i in (2, 19) else DEAD, m)
    kit.patch(bm, hull.skin, kit.span(-27, 26, 24), lambda q: (.80 - .008, .80 + .008), 1, .04, .1, TARNISH, hull.on(0, .8).col[2].xyz)
    # its instrument: a single large aperture near the bow, iris jammed half closed
    m = hull.on(-22, .10)
    lathe(bm, (0, 0, -.4), (0, 0, 1), [(0, 1.7, OLD), (.7, 1.6, OLD), (.9, 1.4, TARNISH), (.9, 1.3, CHAR), (.35, 1.2, CHAR), (.35, 1.18, GLASS), (.5, .5, GLASS), (.5, .05, GLASS)], m, 32)
    for k in range(4):
        a = math.tau * k / 7
        d = Vector((math.cos(a), math.sin(a), 0))
        beam(bm, d * 1.25 + Vector((0, 0, .4)), d * .45 + Vector((0, 0, .4)), .62, OLDDARK, m, .05)
    hatch(bm, hull.on(8, -.35), 1.1, 2.0, OLDDARK)
    # flat inner wall: ribbed heat fins, dead
    for i in range(16):
        if i not in (5, 6, 12):
            box(bm, (1.55, -10 + i * 1.5, -3.6), (2.25, -9.88 + i * 1.5, 4.2), OLDDARK)
    finish(bm, "Fittings", top, smooth_shade=True)

    # two short drive blades on pylons, one knocked askew; engines cold; thrusters
    for tag, cx, tilt in (("A", -3.2, 0), ("B", 12.6, 9)):
        bm = bmesh.new()
        kit.ring_loft(bm, [[Vector((w * a, yy, h * b)) for a, b in ((-.5, -.9), (.5, -.9), (1, -.6), (1, .6), (.5, .9), (-.5, .9), (-1, .6), (-1, -.6))]
                           for yy, w, h in ((-11, .25, 1.6), (-9.6, .55, 2.6), (-4, .8, 3.3), (9, .8, 3.3), (11, .65, 3.0), (11, .5, 2.7), (10.2, .5, 2.7))], [OLD, OLD, OLD, OLD, OLDDARK, CHAR])
        for s in (-1, 1):
            for k in range(26):            # raised field ribs along each face, a few missing
                if (k * 7 + (tag == "B") * 3) % 11 != 5:
                    beam(bm, (s * .80, -7 + k * .58, -1.7), (s * .80, -7 + k * .58, 1.7), .12, OLD if k % 2 else TARNISH, None, .34)
        ob = finish(bm, f"DriveBlade_{tag}", top, smooth_shade=True)
        ob.location = (cx, 20, .4)
        ob.rotation_euler = (math.radians(tilt * .5), 0, math.radians(tilt))
        solid(f"Collision_DriveBlade_{tag}", ob, (-.95, -11, -3.0), (.95, 11, 3.0))
        empty(f"FTL_{'01' if tag == 'A' else '02'}", ob, 1.5, (0, 11, 0), exhaust=(0, 1, 0))
    bm = bmesh.new()
    for z in (-1.6, 2.4):
        beam(bm, (2.4, 16, z), (-2.6, 18, z), .8, OLDDARK, None, .5)
        beam(bm, (7.4, 16, z), (12.0, 18.5, z), .8, OLDDARK, None, .5) if z > 0 else beam(bm, (7.4, 16, z), (9.6, 17.2, z), .8, OLDDARK, None, .5)
    for z in (-2.6, .2, 3.0):              # main engines: three deep cold nozzles
        lathe(bm, (4.7, 26.2, z), (4.7, 27.2, z), [(0, 1.35, OLDDARK), (1.4, 1.3, OLD), (2.4, 1.15, TARNISH), (2.4, 1.0, CHAR), (.9, .7, CHAR), (.9, .05, DEAD)], None, 24)
    finish(bm, "PylonsAndEngines", top, smooth_shade=True)
    empty("Main_01", top, 2, (4.7, 28.6, .2), exhaust=(0, 1, 0))
    bm = bmesh.new()
    pods = kit.Thrusters(bm, top)
    for yy in (-22, 21):
        for vv in (.86, -.86):
            q = hull.skin(yy, vv)
            u = 1 if vv > 0 else -1
            pods.pod(q + Vector((0, 0, u * .1)), [(1, 0, 0), (0, 0, u), (0, -1 if yy < 0 else 1, 0)], .8)
    finish(bm, "ThrusterPods", top, smooth_shade=True)
    e = empty("Entry_01", top, 1.5, p + Vector((.16, 0, 0)), exhaust=(1, 0, 0))
    solid("Trigger_Entry_01", top, (x0, y - 1.4, p.z - 1.3), (p.x + 2.0, y + 1.1, p.z + 1.3))
    for name, a, b in (("Bow", -31, -18), ("Fore", -18, y - 1.45), ("Main", y + 7.0, 27)):
        kit.convex(f"Collision_Hull_{name}", top, [q for yy in kit.span(a, b, 4) for q in hull.ring(yy, 0, 8)])
    for part, sgn in (("Above", 1), ("Below", -1)):
        ez = p.z + sgn * 1.3
        pts = [q for yy in (y - 1.45, y + 4.4) for q in hull.ring(yy, 0, 24) if (q.z - ez) * sgn >= 0]
        pts += [q for yy in (y - 1.45, y + 4.4) for q in (hull.skin(yy, hull.v(yy, ez)), Vector((kit.GAP, yy, ez)))]
        kit.convex(f"Collision_Entry_{part}", top, pts)
    solid("Collision_Entry_End", top, (kit.GAP, y - 1.45, p.z - 1.3), (x0, y + 4.4, p.z + 1.3))
    skin_x = min(hull.skin(yy, hull.v(yy, p.z + e)).x for yy in (y + 1.15, y + 4.4) for e in (-1.3, 1.3))
    solid("Collision_ReadingRoom_Outer", top, (x1, y + 1.5, p.z - 1.3), (skin_x, y + 4.4, p.z + 1.3))
    for k, (a, b) in enumerate((((x0, p.z - 1.3), (skin_x, hz0)), ((x0, hz1), (skin_x, p.z + 1.3)), ((x0, hz0), (hx0, hz1)), ((hx1, hz0), (skin_x, hz1)))):
        solid(f"Collision_EntryFloor_{k + 1}", top, (a[0], y + 1.09, a[1]), (b[0], y + 1.5, b[1]))
    for ob in list(top.children_recursive):   # the flat wall faces -X; center the model on its origin
        if ob.parent is top:
            ob.location.x -= 4.7
    return top


def beacon():
    top = empty("PlainStatement", None, 3)
    bm = bmesh.new()
    slab(bm, -1.05, 1.0, -1.9, 1.9, 13.2, .9, [HULL, HULL, HULL, COMP], -5.6)
    slab(bm, 1.05, 1.0, -1.6, 1.7, 10.4, .7, [COMP, COMP, COMP, HULL], -5.6)
    finish(bm, "Slabs", top, bevel=.03, smooth_shade=True)
    bm = bmesh.new()
    lathe(bm, (0, 0, -5.4), (0, 0, -8), [(0, 2.3, COMP), (.25, 2.35, GOLD), (.45, 2.2, HULL), (1.3, 1.6, HULL), (1.35, 1.3, CHAR), (1.9, 1.1, COMP), (2.3, .5, GOLD), (2.4, .1, GOLD)], None, 32)
    for k in range(10):                    # heat fins of the small power core
        a = math.tau * k / 10
        beam(bm, (1.0 * math.cos(a), 1.0 * math.sin(a), -7.3), (1.9 * math.cos(a), 1.9 * math.sin(a), -6.9), .06, COMP, None, .7)
    for z in (-4.2, 0, 4.0):               # ties between the slabs
        for y in (-1.0, 1.0):
            beam(bm, (-.6, y, z), (.6, y, z), .14, GOLD)
    for x, y, z, k in ((-1.05, .5, 7.5, 1.7), (-1.05, 1.1, 7.5, 1.1), (1.05, .6, 4.7, 1.3)):
        tube(bm, (x, y, z), (x, y, z + k), .045, .02, GOLD, None, 8)
    m = Matrix(((0, 0, -1, -1.56), (-1, 0, 0, 0), (0, 1, 0, -2.6), (0, 0, 0, 1)))            # service panel at the interaction point
    hatch(bm, m, .8, 1.2)
    box(bm, (.55, -.35, 0), (.95, .35, .12), GLASS, m)
    for k in range(3):
        box(bm, (.60, -.25 + k * .2, .11), (.90, -.17 + k * .2, .135), DRIVE, m)
    for s in (-1, 1):
        kit.rail(bm, m, (s * 1.15, -.8, 0), (s * 1.15, .8, 0), 2, .16)
    pods = kit.Thrusters(bm, top)
    for z in (-5.0, 6.6):
        for s in (-1, 1):
            if z > 0 and s > 0:
                continue
            pods.pod(Vector((s * 1.62, 0, z)), [(s, 0, 0), (0, -1, 0), (0, 1, 0)], .35)
    finish(bm, "Services", top, bevel=.01, smooth_shade=True)
    bm = bmesh.new()
    box(bm, (-.10, -.55, -4.9), (.10, .55, 4.5), DRIVE)
    light = finish(bm, "PulseLight", top, (0, 0, -.2), bevel=.03)
    leaves = []
    for s in (-1, 1):                      # shutters that uncover the light: the pulse is carried by moving parts and scale only
        bm = bmesh.new()
        for k in range(19):                # a roller blind of slats that gathers at the top
            box(bm, (-.50, s * .78 - .04, -4.9 + k * .5), (.50, s * .78 + .04, -4.44 + k * .5), CHAR)
        for x in (-.46, .46):
            box(bm, (x - .03, s * .78 - .06, -4.9), (x + .03, s * .78 + .06, 4.56), GOLD)
        leaves.append((finish(bm, f"Shutter_{'A' if s < 0 else 'B'}", top, (0, 0, 4.6), bevel=.01), s))
    e = empty("Interact_01", top, .6, (-1.75, 0, -2.6), exhaust=(-1, 0, 0))
    solid("Collision_Beacon", top, (-1.6, -2.0, -8), (1.6, 2.0, 7.7))
    solid("Trigger_Interact_01", top, (-4.5, -2, -4.6), (-1.6, 2, -.6))

    def wave(f):                           # two short, one long, then a long silence. The loop starts and ends shut
        t = (f - 1) / 180
        return max(kit.smooth(a, a + .04, t) * (1 - kit.smooth(b, b + .06, t)) for a, b in ((.06, .12), (.24, .30), (.42, .64)))

    for ob, s in leaves:
        kit.clip(ob, "Beacon_Pulse", 181, lambda f: {"scale": (1, 1, 1 - .95 * wave(f))}, 2)
    kit.clip(light, "Beacon_Pulse", 181, lambda f: {"scale": (.7 + .8 * wave(f), .5 + .5 * wave(f), 1)}, 2)
    return top


def satellite_a():
    top = empty("LongEar", None, 3)
    bm = bmesh.new()
    kit.ring_loft(bm, [[Vector((w * a, y, h * b)) for a, b in ((-.6, -1), (.6, -1), (1, -.6), (1, .6), (.6, 1), (-.6, 1), (-1, .6), (-1, -.6))] for y, w, h in ((-9.4, .12, .20), (-9, .22, .34), (-1.6, .30, .48), (1.6, .30, .48), (9, .22, .34), (9.4, .12, .20))],
                  [HULL, HULL, COMP, HULL, HULL])
    for s in (-1, 1):
        beam(bm, (0, s * 1.4, .55), (0, s * 8.8, .42), .06, GOLD)
    for y, r in ((-7.6, 1.55), (0, 1.9), (7.6, 1.55)):       # deep round dishes, all looking the same way
        lathe(bm, (0, y, .2), (0, y, 1), [(0, .35, COMP), (.4, .45, COMP), (.55, r * .55, HULL), (1.0, r * .86, HULL), (1.5, r, HULL), (1.55, r, GOLD), (1.5, r * .95, CHAR), (1.05, r * .80, CHAR), (.72, r * .42, CHAR), (.66, .1, CHAR)], None, 36)
        for k in range(3):
            a = math.tau * k / 3 + .4
            beam(bm, (r * .85 * math.cos(a), y + r * .85 * math.sin(a), 1.5), (.1 * math.cos(a), y + .1 * math.sin(a), 2.7), .05, GOLD)
        lathe(bm, (0, y, 2.55), (0, y, 2.9), [(0, .16, COMP), (.25, .2, COMP), (.3, .06, GOLD)], None, 14)
    kit.ring_loft(bm, [[Vector((x * k, y * k, z)) for x, y in ((-.9, -1.3), (.9, -1.3), (1.1, -1.0), (1.1, 1.0), (.9, 1.3), (-.9, 1.3), (-1.1, 1.0), (-1.1, -1.0))] for z, k in ((-1.9, .75), (-1.7, .92), (-.4, 1), (.1, .8))], [COMP, HULL, COMP])
    lathe(bm, (0, 0, -1.8), (0, 0, -3), [(0, .6, COMP), (.9, .5, COMP), (1.0, .55, GOLD), (1.1, .3, GOLD)], None, 20)
    for k in range(8):                     # finned heat sink round the power core
        a = math.tau * k / 8
        beam(bm, (.45 * math.cos(a), .45 * math.sin(a), -2.3), (.95 * math.cos(a), .95 * math.sin(a), -2.3), .05, HULL, None, .8)
    box(bm, (-.5, -1.32, -1.2), (.5, -1.28, -1.12), DRIVE)
    hatch(bm, Matrix(((0, 0, 1, 1.08), (1, 0, 0, 0), (0, 1, 0, -1.0), (0, 0, 0, 1))), .7, .9)
    pods = kit.Thrusters(bm, top)
    for s in (-1, 1):
        pods.pod(Vector((0, s * 9.45, 0)), [(1, 0, 0), (-1, 0, 0), (0, 0, 1), (0, 0, -1)], .3)
    finish(bm, "LongEarBody", top, bevel=.012, smooth_shade=True)
    solid("Collision_Boom", top, (-.35, -9.6, -.5), (.35, 9.6, .6))
    solid("Collision_Core", top, (-1.1, -1.3, -2.9), (1.1, 1.3, .2))
    for i, (y, r) in enumerate(((-7.6, 1.55), (0, 1.9), (7.6, 1.55))):
        solid(f"Collision_Dish_{i + 1}", top, (-r, y - r, .2), (r, y + r, 1.8))
    empty("Interact_01", top, .5, (1.2, 0, -1.0), exhaust=(1, 0, 0))
    return top


def satellite_b():
    top = empty("SecondOpinion", None, 2)
    bm = bmesh.new()
    slab(bm, 0, 1.5, -1.3, 1.3, 3.8, .5, [HULL, HULL, COMP, HULL], -1.9)
    lathe(bm, (0, 0, -1.8), (0, 0, -4), [(0, .62, COMP), (.2, .7, GOLD), (.35, .55, COMP), (1.3, .42, COMP), (1.4, .5, HULL), (1.7, .2, GOLD)], None, 24)
    for s in (-1, 1):                      # ribbed heat fins on short arms, coolant glowing down the middle
        beam(bm, (s * .7, 0, .1), (s * 1.6, 0, .1), .22, COMP)
        box(bm, (s * 2.6 - .95, -.05, -1.35), (s * 2.6 + .95, .05, 1.55), COMP)
        for k in range(9):
            box(bm, (s * 2.6 - .9 + k * .225 - .02, -.34, -1.3), (s * 2.6 - .9 + k * .225 + .02, .34, 1.5), HULL)
        box(bm, (s * 2.6 - .97, -.09, .02), (s * 2.6 + .97, .09, .18), DRIVE)
    for z in (-.9, .4):                    # the two clocks: sealed drums behind thick round ports
        lathe(bm, (0, -1.05, z), (0, -2, z), [(0, .5, COMP), (.36, .5, GOLD), (.42, .42, CHAR), (.30, .38, GLASS), (.34, .05, GLASS)], None, 28)
    tube(bm, (0, .4, 1.9), (0, .4, 3.4), .05, .025, GOLD, None, 8)
    box(bm, (-.4, 1.22, -.6), (.4, 1.30, -.52), DRIVE)
    hatch(bm, Matrix(((-1, 0, 0, 0), (0, 0, 1, 1.24), (0, 1, 0, .4), (0, 0, 0, 1))), .6, .9)
    pods = kit.Thrusters(bm, top)
    for s in (-1, 1):
        pods.pod(Vector((s * 3.6, 0, .1)), [(s, 0, 0), (0, -1, 0), (0, 1, 0), (0, 0, s)], .22)
    finish(bm, "Body", top, bevel=.012, smooth_shade=True)
    bm = bmesh.new()                       # relay dish that turns from one listener to the next
    lathe(bm, (0, 0, 0), (0, -.35, 1), [(0, .12, COMP), (.35, .14, GOLD), (.4, .5, HULL), (.62, 1.0, HULL), (.80, 1.25, GOLD), (.78, 1.18, CHAR), (.58, .7, CHAR), (.5, .06, CHAR)], None, 32)
    beam(bm, (0, -.18, .5), (0, -.52, 1.45), .05, GOLD)
    lathe(bm, (0, 0, -.35), (0, 0, 1), [(0, .3, COMP), (.25, .3, GOLD), (.4, .2, COMP)], None, 20)
    dish = finish(bm, "RelayDish", top, smooth_shade=True)
    dish.location = (0, -.35, 2.2)
    solid("Collision_Core", top, (-.8, -1.6, -3.7), (.8, 1.3, 1.95))
    solid("Collision_Fins", top, (-3.7, -.4, -1.4), (3.7, .4, 1.6))
    empty("Interact_01", top, .5, (0, 1.4, .4), exhaust=(0, 1, 0))
    kit.clip(dish, "Idle", 301, lambda f: {"rotation_euler": (0, 0, math.radians(70) * math.sin(math.tau * (f - 1) / 300))}, 6)
    return top


def inside(cam, tops):
    """The reading room, by the light of one hand lamp."""
    for k, top in tops.items():
        for ob in top.children_recursive:
            ob.hide_render = k != "derelict" or ob.name.split(":")[1].startswith(("Collision_", "Trigger_"))
    t = next(o for o in tops["derelict"].children_recursive if ":Trigger_ReadingRoom" in o.name)
    pts = [t.matrix_world @ v.co for v in t.data.vertices]
    lo, hi = (Vector([f(q[i] for q in pts) for i in range(3)]) for f in (min, max))
    # inside, up is -Y and the long axis runs along X
    eye, look = Vector((hi.x - .45, lo.y + 1.05, hi.z - .35)), Vector((lo.x + .55, lo.y + 1.72, lo.z + .55))
    for at, e, size in ((Vector((hi.x - 1.2, lo.y + .35, lo.z + 1.5)), 38, .5), (Vector((lo.x + .9, lo.y + .3, lo.z + 1.3)), 14, .5)):
        d = bpy.data.lights.new("HandLamp", "AREA")
        d.energy, d.size, d.color = e, size, (1, .87, .70)
        o = bpy.data.objects.new("HandLamp", d)
        o.location, o.rotation_euler = at, Vector((0, 1, -.5)).to_track_quat("-Z", "X").to_euler()
        bpy.context.collection.objects.link(o)
    cam.data.lens, cam.data.clip_start = 18, .03
    back = (eye - look).normalized()
    side = Vector((0, -1, 0)).cross(back).normalized()
    cam.matrix_world = Matrix.Translation(eye) @ Matrix((side, back.cross(side), back)).transposed().to_4x4()
    kit.shoot("36_derelict_inside")


def main():
    os.makedirs(os.path.join(kit.HERE, "space"), exist_ok=True)
    tops = {}
    for name, make, end in (("derelict", derelict, 2), ("beacon", beacon, 181), ("satellite_a", satellite_a, 2), ("satellite_b", satellite_b, 301)):
        kit.ANIMATED.clear()
        top = make()
        for ob in top.children_recursive:
            if ob.type == "MESH":
                kit.unwrap(ob)
        kit.export(top, os.path.join("space", name + ".glb"), end)
        pts = [ob.matrix_world @ Vector(c) for ob in top.children_recursive if ob.type == "MESH" and not kit.is_solid(ob) for c in ob.bound_box]
        size = [round(max(p[i] for p in pts) - min(p[i] for p in pts), 1) for i in range(3)]
        print("BUILD", name, "triangles", kit.triangles(top.children_recursive), "size", size)
        for ob in top.children_recursive:  # frees the plain marker names for the next file
            ob.name = f"{name}:{ob.name}"
        tops[name] = top
        if name == "beacon":
            kit.show("Beacon_Pulse")
    if kit.VIEWS == ["none"]:
        print("BUILD OK")
        return
    cam = kit.space_scene()
    shots = {"33_derelict": (("derelict",), 56, 14, 136, (0, 1, .5)), "34_beacon": (("beacon",), -34, 10, 60, (0, 0, .6)), "35_satellites": (("satellite_a", "satellite_b"), 58, 14, 50, (0, 0, -.6))}
    for name, (seen, *view) in shots.items():
        if kit.VIEWS and name not in kit.VIEWS:
            continue
        for k, top in tops.items():
            for ob in top.children_recursive:
                ob.hide_render = k not in seen or ob.name.split(":")[1].startswith(("Collision_", "Trigger_"))
        scene.frame_set(90 if name == "34_beacon" else 1)
        tops["satellite_a"].location, tops["satellite_a"].rotation_euler = (0, -1.5, 3.4), (math.radians(8), math.radians(38), math.radians(-12))
        tops["satellite_b"].location, tops["satellite_b"].rotation_euler = (1.5, 3.5, -4.6), (0, math.radians(-8), math.radians(25))
        kit.aim(cam, *view)
        kit.shoot(name)
    if not kit.VIEWS or "36_derelict_inside" in kit.VIEWS:
        inside(cam, tops)
    print("BUILD OK")


if __name__ == "__main__":
    main()
