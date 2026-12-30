"""Long Proof, the Quiet Order's station: three tall slabs of unequal height on one broad service deck.

Two starships berth in the parallel channels between the slabs, flying straight in from +Y and straight out at -Y.
Two launches land on pads on the lowest slab. Quarters for 80 guests, enough for two full ships' crews.

Run: python ../tools/run_blender.py build_station.py [draft] [check] [none | render names]
Writes long_proof.blend, long_proof.glb and renders/15_* to 18_*. Meters, origin at the middle of the deck's top.
"""
import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_ship as kit
from build_ship import CABIN_LIGHT, CHAR, COMP, DRIVE, GLASS, GOLD, GREEN, HULL, MATS, RED, WHITE, beam, box, docking_collar, empty, finish, hatch, lathe, solid, tube, window

scene = kit.scene
# towers: center x, half thickness, half length, height, how far the top is raked
TOWERS = {"Record": (0, 9, 44, 196, 16), "Lodging": (-70, 7.5, 40, 142, 13), "Works": (71, 8.5, 36, 112, 11)}
SHIP_Z = 46                                # height of a berthed ship's own origin
# berth: center x, the wall its gangway comes from. Ships point -Y, so their crew collar is on -X
BERTHS = [(-35.5, "Lodging"), (35.5, "Record")]
PORT = Vector((-8.99, -10.5, .89))         # the ship's Port_01, read again from still_reckoning.glb when it exists
KEEL = [Vector((3.9, 3, -12.87)), Vector((3.9, 47.5, -12.94))]


def slab(y_half, z, rake, top, corner=.55):
    """Lengthwise extent of a tower at height z: bow edge raked like the ships' bows, slightly tapering."""
    k = max(0, z) / top
    return -y_half + rake * k ** 1.6, y_half - 3.5 * k


def section(name, z, inset=0.0):
    """Horizontal section: flat sides, one long convex curve at each narrow end."""
    x, h, half, top, rake = TOWERS[name]
    a, b = slab(half, z, rake, top)
    a, b = a + inset, b - inset
    w = (h - inset) * (1 - .10 * (z / top))
    pts = []
    n = 9
    for i in range(n + 1):
        t = -math.pi / 2 + math.pi * i / n
        pts.append(Vector((x + w * math.sin(t) * -1, a + 5.0 * (1 - math.cos(t)) , z)))
    for i in range(n + 1):
        t = -math.pi / 2 + math.pi * i / n
        pts.append(Vector((x + w * math.sin(t), b - 5.0 * (1 - math.cos(t)), z)))
    return pts


def side_x(name, s, z):
    x, h, half, top, _ = TOWERS[name]
    return x + s * h * (1 - .10 * z / top)


def wall_frame(name, s, y, z):
    """Frame on a tower's flat side: X toward -Y or +Y, Y up, Z outward."""
    m = Matrix(((0, 0, s, side_x(name, s, z)), (s, 0, 0, y), (0, 1, 0, z), (0, 0, 0, 1)))
    return m


def shared_windows(root):
    """One lit strip of four windows, reused as linked copies."""
    bm = bmesh.new()
    for i in range(4):
        window(bm, Matrix.Translation(((i - 1.5) * 2.2, 0, 0)), .5, .9)
    first = finish(bm, "WindowStrip", root)
    first.hide_render = False
    return first


def copy_of(ob, name, matrix):
    c = bpy.data.objects.new(name, ob.data)
    bpy.context.collection.objects.link(c)
    c.parent = ob.parent
    c.matrix_local = matrix
    for m in ob.modifiers:
        n = c.modifiers.new(m.name, m.type)
        for k in ("width", "segments", "limit_method"):
            setattr(n, k, getattr(m, k))
    return c


def towers(root):
    strip = shared_windows(root)
    count = 0
    for name, (x, h, half, top, rake) in TOWERS.items():
        bm = bmesh.new()
        seams = {"Record": (22, 58, 94, 130, 166), "Lodging": (22, 52, 82, 112), "Works": (22, 46, 70, 92)}[name]
        st = [(z, 0, COMP if name == "Works" else HULL) for z in kit.span(-1, top, 26) if all(abs(z - s) > 1.2 for s in seams)]
        for z in seams:
            st += [(z - .5, 0, CHAR), (z - .4, .35, CHAR), (z + .4, .35, CHAR), (z + .5, 0, COMP if name == "Works" else HULL)]
        st += [(top + .01, 1.2, CHAR), (top + 1.6, 1.6, CHAR), (top + 1.61, 3.2, COMP)]
        st.sort(key=lambda i: i[0])
        kit.ring_loft(bm, [section(name, min(z, top), i) if z <= top else [p + Vector((0, 0, z - top)) for p in section(name, top, i)] for z, i, _ in st], [m for *_, m in st])
        finish(bm, f"Tower_{name}", root, smooth_shade=True)
        zs = [z for z in range(9, int(top) - 6, 6)]
        for s in (-1, 1):
            facing = {("Record", -1): None, ("Record", 1): None}.get((name, s))
            for z in zs:
                if any(abs(z - q) < 2 for q in seams):
                    continue
                a, b = slab(half, z, rake, top)
                rows = [y for y in kit.span(a + 11, b - 11, 5)]
                for i, y in enumerate(rows):
                    if name == "Works" and i % 3:
                        continue
                    if (z // 6 + i) % 5 == 4 or 27 < z < 64 and -32 < y < 12 and name != "Works":      # quiet wall where gangways and arms work
                        continue
                    if name == "Works" and (z < 60 or 72 < z < 92 and s == 1):
                        continue
                    m = wall_frame(name, s, y, z)
                    if count == 0:
                        strip.matrix_local = m
                    else:
                        copy_of(strip, f"WindowStrip_{count + 1:03d}", m)
                    count += 1
    # one line of light climbs the raked edge of every tower
    bm = bmesh.new()
    for name, (x, h, half, top, rake) in TOWERS.items():
        rows = []
        for z in kit.span(14, top - 3, 24):
            a, _ = slab(half, z, rake, top)
            rows.append([Vector((x + u, a + v, z)) for u, v in ((-.22, .2), (-.22, -.35), (.22, -.35), (.22, .2))])
        kit.ring_loft(bm, rows, [DRIVE] * 24)
    finish(bm, "LinesOfLight", root)
    return strip


def deck(root):
    bm = bmesh.new()
    outline = [(-94, -34), (-80, -54), (80, -54), (94, -34), (94, 44), (82, 58), (-82, 58), (-94, 44)]
    rings = []
    for z, k in ((-11, .86), (-9.5, .93), (-3, 1), (-.4, 1), (0, .995)):
        rings.append([Vector((x * k, y * k, z)) for x, y in outline])
    kit.ring_loft(bm, rings, [COMP, COMP, HULL, GOLD])
    finish(bm, "ServiceDeck", root, bevel=.15)
    bm = bmesh.new()                       # underside: load frames, service ways, tank hatches and vents round the keel
    for x in (-68, -50, -32, 32, 50, 68):
        half = 45 - max(0, abs(x) - 60) * 1.1
        box(bm, (x - .7, -half, -12.4), (x + .7, half, -10.8), COMP)
    for y in (-34, -20, 22, 38):
        box(bm, (-72, y - .5, -11.9), (72, y + .5, -10.8), COMP)
    for y in (-28, 30):                    # lit service ways along the long axis
        box(bm, (-66, y - 1.6, -11.7), (66, y + 1.6, -10.8), HULL)
        for x in kit.span(-62, 62, 24):
            box(bm, (x - .8, y - .22, -11.8), (x + .8, y + .22, -11.6), DRIVE)
    for x in (-59, -41, 41, 59):           # tank hatches with their couplings, one per bay
        for y in (-7, 9):
            lathe(bm, (x, y, -10.9), (x, y, -13), [(0, 5.2, HULL), (.7, 5.0, HULL), (.9, 4.6, GOLD), (1.0, 4.4, COMP), (1.5, 2.2, COMP), (1.5, 1.0, CHAR)], None, 28)
            tube(bm, (x, y + 5.4, -11.7), (x, y + 8.0 - (y > 0) * .2, -11.7), .45, .45, GOLD)
    for s in (-1, 1):                      # coolant mains from the reactor out to the heat exchangers
        for y in (18.4, 20.4):
            tube(bm, (s * 14, y, -12.4), (s * 76, y, -12.4), .55, .55, GOLD)
        for k in range(7):
            box(bm, (s * 22 - .8, -12 + k * 3.2, -11.5), (s * 22 + .8, -10.8 + k * 3.2, -10.8), CHAR)
    finish(bm, "DeckUnderside", root, bevel=.05)
    bm = bmesh.new()                       # keel mast with reactor, radiators' feed and the counterweight
    lathe(bm, (0, 2, -10.5), (0, 2, -96), [(0, 17, COMP), (5, 15, HULL), (18, 14, CHAR), (19, 13, HULL), (34, 10, GOLD), (35, 9, COMP), (62, 5.5, COMP), (64, 8, CHAR), (66, 8.6, GOLD), (67, 8.6, HULL), (78, 7, COMP), (85, 2, COMP)], None, 40)
    for k in range(20):                    # lit vents of the reactor hall
        a = math.tau * (k + .5) / 20
        m = Matrix.Translation((0, 2, -23)) @ Matrix.Rotation(a, 4, "Z")
        box(bm, (14.2, -.25, -4), (14.75, .25, 4), DRIVE, m)
    finish(bm, "ReactorKeel", root, smooth_shade=True)
    bm = bmesh.new()                       # painted channels, edge lights, cargo rails
    for bx, _ in BERTHS:
        for y in kit.span(-46, 50, 16):
            box(bm, (bx - .25, y - 1.6, 0), (bx + .25, y + 1.6, .05), GOLD)
        for s in (-1, 1):
            box(bm, (bx + s * 15 - .15, -50, 0), (bx + s * 15 + .15, 54, .06), HULL)
            for y in kit.span(-50, 54, 13):
                lathe(bm, (bx + s * 16.5, y, 0), (bx + s * 16.5, y, 1), [(0, .5, HULL), (.25, .4, DRIVE), (.45, .2, DRIVE)], None, 10)
    finish(bm, "DeckMarkings", root)
    bm = bmesh.new()                       # approach lights at both mouths of each channel: ruled bars, red to port
    for bx, _ in BERTHS:
        for y in (57, -53):
            for s in (-1, 1):
                px = bx + s * 22.6
                beam(bm, (px, y, 0), (px, y, 72), .7, COMP)
                for z in range(10, 72, 6):
                    port = s > 0
                    lathe(bm, (px, y, z), (px, y + (1.2 if y > 0 else -1.2), z), [(0, .5, HULL), (.8, .45, RED if port else GREEN), (1.0, .2, RED if port else GREEN)], None, 10)
                box(bm, (px - .5, y - .5, 72), (px + .5, y + .5, 72.8), GOLD)
    finish(bm, "ApproachLights", root, smooth_shade=True)


def cargo(root):
    bm = bmesh.new()                       # one container: ribbed, latched, standard frame
    box(bm, (-1.2, -3, 0), (1.2, 3, 2.4), HULL)
    for y in (-2.95, -1.5, 0, 1.5, 2.95):
        box(bm, (-1.27, y - .09, -.04), (1.27, y + .09, 2.47), COMP)
    for s in (-1, 1):
        box(bm, (s * .5 - .04, -3.06, .3), (s * .5 + .04, -3, 2.1), GOLD)
    first = finish(bm, "Cargo_001", root, bevel=.03)
    n = 1
    first.location = (54.9, -47, .1)
    for gx, gy, cols, rows in ((52, -47, 6, 1), (-59, -46, 3, 2), (-62, 50, 4, 2), (55, 50, 5, 2), (-4, 51, 4, 1)):
        for i in range(cols):
            for j in range(rows):
                if (i * 3 + j) % 4 == 3 or (gx == 52 and i == 1):
                    continue
                n += 1
                copy_of(first, f"Cargo_{n:03d}", Matrix.Translation((gx + i * 2.9, gy, .1 + j * 2.5)))
    return n


def radiators(root):
    """Finned heat exchangers standing edge-on behind the Works and Lodging slabs, coolant glowing between the fins."""
    bm = bmesh.new()
    for x0, x1 in ((80.5, 91), (-90, -78.5)):
        for z in (6, 60):
            box(bm, (min(x0, x1), 12, z - .5), (max(x0, x1), 28, z + .5), COMP)
        xc = (x0 + x1) / 2
        for k in range(9):
            y = 13 + k * 1.75
            box(bm, (x0 + .3, y - .10, 6), (x1 - .3, y + .10, 60), HULL)
            if k < 8:
                box(bm, (xc - .12, y + .75, 7), (xc + .12, y + 1.0, 59), DRIVE)
        for z in (12, 33, 54):             # arms and feed lines to the tower
            s = 1 if x0 > 0 else -1
            box(bm, (s * 77, 18, z - .7), (s * 81, 22, z + .7), COMP)
            for y in (18.5, 21.5):
                tube(bm, (s * 77, y, z + 1.1), (s * 82, y, z + 1.1), .3, .3, GOLD)
    finish(bm, "Radiators", root, bevel=.03)


def crowns(root):
    bm = bmesh.new()
    # traffic control: a glazed gallery under an armored brow, near the top of the Record tower
    z0 = 172
    for z, inset, mat in ((z0, -1.4, COMP),):
        kit.ring_loft(bm, [section("Record", q, i) for q, i in ((z0 - 1.6, 0), (z0, -1.8), (z0 + .6, -1.8), (z0 + .6, -1.2), (z0 + 3.4, -1.0), (z0 + 3.4, -2.2), (z0 + 4.4, -2.0), (z0 + 6, 0))],
                      [COMP, GOLD, COMP, GLASS, COMP, COMP, HULL])
    a, b = slab(44, z0 + 2, 16, 196)
    for y in kit.span(a + 6, b - 6, 14):   # thick ribs in front of the glass
        for s in (-1, 1):
            x = side_x("Record", s, z0 + 2)
            box(bm, (x + s * .9, y - .22, z0 + .3), (x + s * 1.75, y + .22, z0 + 3.8), COMP)
    for name in TOWERS:                    # aerials, stern-white and side lights on each crown
        x, h, half, top, rake = TOWERS[name]
        a, b = slab(half, top, rake, top)
        for y, k in ((a + 8, 14), (a + 13, 9), (b - 9, 6)):
            tube(bm, (x, y, top + 1), (x, y, top + 1 + k), .28, .10, GOLD, None, 8)
        lathe(bm, (x, b - 5, top + 1.5), (x, b - 5, top + 3), [(0, .8, HULL), (.8, .7, WHITE), (1.3, .3, WHITE)], None, 12)
    # long-baseline array, the station's own instrument: five apertures up the Record tower's aft edge
    for i in range(5):
        z = 84 + i * 17
        _, b = slab(44, z, 16, 196)
        lathe(bm, (0, b - 1.2, z), (0, b + 2, z), [(0, 5.2, HULL), (2.2, 4.9, HULL), (2.6, 4.2, GOLD), (2.6, 3.9, CHAR), (1.4, 3.6, CHAR), (1.4, 3.5, GLASS), (1.8, 2, GLASS), (1.9, .3, GLASS)], None, 32)
    finish(bm, "Crowns", root, smooth_shade=True)


def hangar(root, i, y, z, x0):
    """Pressurized workshop behind a landing pad: 14 m wide, 7.4 m high, 12.5 m deep, kept in by a force field."""
    y0, y1, z1, back = y - 7, y + 7, z + 7.4, x0 - 12.5
    kit.cut(bpy.data.objects["Tower_Works"], (back, y0, z), (x0 + 6, y1, z1))
    bm = bmesh.new()
    lining = .06
    box(bm, (back, y0, z), (x0 - .3, y1, z + lining), COMP)
    box(bm, (back, y0, z), (back + .1, y1, z1), HULL)
    for s, w in ((-1, y0), (1, y1)):
        box(bm, (back, min(w, w - s * .1), z), (x0 - .3, max(w, w - s * .1), z1), HULL)
    box(bm, (back, y0, z1 - .1), (x0 - .3, y1, z1), COMP)
    for q in (-4.4, 0, 4.4):               # light strips, ruled lines on the floor
        box(bm, (back + 1, y + q - .14, z1 - .16), (x0 - 1.5, y + q + .14, z1 - .09), CABIN_LIGHT)
    for q in (-4.6, 4.6):
        box(bm, (back + 2.6, y + q - .07, z + .05), (x0 - .4, y + q + .07, z + .075), GOLD)
    box(bm, (x0 - 1.1, y0 + .2, z + .05), (x0 - .9, y1 - .2, z + .075), GOLD)
    box(bm, (back + .1, y - 5.6, z + 3.6), (back + .7, y - .4, z + 5.8), COMP)             # control room, looking over the floor
    box(bm, (back + .66, y - 5.3, z + 4.0), (back + .78, y - .7, z + 5.4), GLASS)
    box(bm, (back + .72, y - 5.3, z + 5.42), (back + .80, y - .7, z + 5.5), CABIN_LIGHT)
    for q in (-3.0, 3.2):                  # crew doors, each under its own lamp
        hatch(bm, Matrix(((0, 0, 1, back + .1), (1, 0, 0, y + q), (0, 1, 0, z + 1.25), (0, 0, 0, 1))), 1.2, 2.3)
        box(bm, (back + .1, y + q - .4, z + 2.7), (back + .2, y + q + .4, z + 2.8), DRIVE)
    for s in (-1, 1):                      # gantry rails and hoist
        box(bm, (back + .3, y + s * 6 - .12, z1 - .55), (x0 - .8, y + s * 6 + .12, z1 - .2), HULL)
    box(bm, (back + 4.6, y - 6.1, z1 - .75), (back + 5.2, y + 6.1, z1 - .45), GOLD)
    box(bm, (back + 4.4, y + 1.6, z1 - 1.05), (back + 5.4, y + 2.8, z1 - .7), COMP)
    tube(bm, (back + 4.9, y + 2.2, z1 - 2.0), (back + 4.9, y + 2.2, z1 - 1.0), .06, .06, GOLD, None, 8)
    for a, b, h, mat in ((.4, 2.2, 1.3, HULL), (2.5, 4.0, 1.0, COMP), (.5, 1.9, 2.4, COMP)):   # strapped cargo
        lo = 1.36 if h == 2.4 else 0
        box(bm, (back + a, y1 - 1.7, z + .07 + lo), (back + b, y1 - .3, z + .07 + max(h, lo + .9)), mat)
        box(bm, (back + (a + b) / 2 - .05, y1 - 1.73, z + .07 + lo), (back + (a + b) / 2 + .05, y1 - .28, z + .10 + max(h, lo + .9)), GOLD)
    for q in range(4):                     # tool lockers and a workbench
        box(bm, (back + 2 + q * 1.05, y0 + .1, z + .06), (back + 2.95 + q * 1.05, y0 + .75, z + 2.2), COMP)
        box(bm, (back + 2.35 + q * 1.05, y0 + .74, z + 1.0), (back + 2.6 + q * 1.05, y0 + .79, z + 1.3), GOLD)
    box(bm, (back + 6.8, y0 + .1, z + .9), (back + 9.6, y0 + 1.0, z + 1.0), HULL)
    for q in (7.0, 9.3):
        box(bm, (back + q, y0 + .15, z + .06), (back + q + .12, y0 + .9, z + .9), COMP)
    finish(bm, f"HangarInterior_{i + 1}", root, bevel=.02)
    bm = bmesh.new()                       # emitter frame round the mouth
    for lo, hi in (((y0 - .4, z - .02), (y0, z1 + .4)), ((y1, z - .02), (y1 + .4, z1 + .4)), ((y0, z1), (y1, z1 + .4))):
        box(bm, (x0 - .8, lo[0], lo[1]), (x0 + .35, hi[0], hi[1]), HULL)
    for lo, hi in (((y0 - .22, z), (y0 - .12, z1)), ((y1 + .12, z), (y1 + .22, z1)), ((y0, z1 + .12), (y1, z1 + .22))):
        box(bm, (x0 + .3, lo[0], lo[1]), (x0 + .40, hi[0], hi[1]), DRIVE)
    finish(bm, f"HangarFieldFrame_{i + 1}", root, bevel=.03)
    if "Hangar field" not in bpy.data.materials:
        gy, gx = np.mgrid[0:128, 0:128] / 127.0
        rim = np.minimum(np.minimum(gx, 1 - gx) * 14, np.minimum(gy, 1 - gy) * 7.4)
        kit.energy_material("Hangar field", kit.make_image("hangar_field", .010 + .5 * np.exp(-rim / .16) + .05 * np.exp(-rim / .8)), 1.0)
    kit.sheet(f"BayField_{i + 3:02d}", root, [[Vector((x0 - .35, b, c)) for c in kit.span(z, z1, 4)] for b in kit.span(y0, y1, 6)], bpy.data.materials["Hangar field"])


def pads(root):
    """Two craft pads on platforms off the outer face of the Works tower, each with floor clamps and a crew hatch."""
    clamps = []
    bm = bmesh.new()
    top = TOWERS["Works"][3]
    for i, y in enumerate((-15, 10)):
        z = 78
        x0 = side_x("Works", 1, z)
        cx = x0 + 12
        kit.ring_loft(bm, [[Vector((x0 - .5 + (px - x0 + .5) * k, y + py * k, zz)) for px, py in ((x0 - .5, -9), (cx + 7, -9), (cx + 10, -5), (cx + 10, 5), (cx + 7, 9), (x0 - .5, 9))]
                           for zz, k in ((z - 2.2, .86), (z - .3, 1), (z, 1))], [COMP, GOLD])
        for s in (-1, 1):
            beam(bm, (x0 - .5, y + s * 7, z - 12), (cx + 5, y + s * 7, z - 1.6), 1.0, COMP)
        for r0, r1 in ((6.0, 6.25), (3.9, 4.0)):
            lathe(bm, (cx, y, z - .02), (cx, y, z + 1), [(0, r1, GOLD), (.05, r1, GOLD), (.05, r0, HULL), (.03, r0 - .01, HULL)], None, 40)
        for k in range(12):
            a = math.tau * (k + .5) / 12
            lathe(bm, (cx + 7.4 * math.cos(a), y + 7.4 * math.sin(a), z), (cx + 7.4 * math.cos(a), y + 7.4 * math.sin(a), z + 1), [(0, .3, HULL), (.15, .24, DRIVE), (.28, .1, DRIVE)], None, 10)
        hangar(root, i, y, z, x0)
        for s in (-1, 1):
            box(bm, (cx + s * 1.1 - .5, y - 2.4, z), (cx + s * 1.1 + .5, y - 1.0, z + .012), CHAR)
        rest = Vector((cx, y, z + 3.232))      # the feet stand on the plates, 12 mm above the pad
        empty(f"Dock_{i + 3:02d}_Rest", root, 3, rest)
        empty(f"Dock_{i + 3:02d}_Approach", root, 3, rest + Vector((0, 0, 30)))
        empty(f"Dock_{i + 3:02d}_Hold", root, 3, rest + Vector((40, 25 if i else -25, 45)))
        empty(f"Port_{i + 3:02d}", root, 2, (cx, y - .7, z + .012))
        solid(f"Trigger_{i + 3:02d}", root, (cx - 7, y - 7, z + .1), (cx + 7, y + 7, z + 16))
        solid(f"Collision_Pad_{i + 1}", root, (x0, y - 9, z - 2.2), (cx + 10, y + 9, z))
        cb = bmesh.new()                   # low cradle that rises to the keel skids
        box(cb, (cx - .8, y - 1.9, z - .30), (cx + .8, y - 1.3, z + .02), COMP)
        box(cb, (cx - .8, y + 1.3, z - .30), (cx + .8, y + 1.9, z + .02), COMP)
        for q in (-1.6, 1.6):
            for u in (-.62, .62):
                tube(cb, (cx + u, y + q, z - 2.0), (cx + u, y + q, z - .05), .16, .16, GOLD)
                for e in (-.19, .19):
                    box(cb, (cx + u + e - .05, y + q - .25, z), (cx + u + e + .05, y + q + .25, z + .14), GOLD)
        clamps.append((finish(cb, f"PadCradle_{i + 1}", root, bevel=.02), 1.58, f"Berth_{i + 3:02d}_Clamps"))
    finish(bm, "CraftPads", root, smooth_shade=True)
    return clamps


def berth_gear(root):
    """Clamp masts out of the deck, a telescoping gangway and a swinging service arm for each berth."""
    masts, gangs, arms = [], [], []
    fixed = bmesh.new()
    for i, (bx, wall) in enumerate(BERTHS):
        n = i + 1
        o = Vector((bx, 0, SHIP_Z))
        for k in KEEL:
            p = o + k
            box(fixed, (p.x - 2.6, p.y - 2.6, 0), (p.x + 2.6, p.y + 2.6, 5), COMP)
            box(fixed, (p.x - 2.8, p.y - 2.8, 4.6), (p.x + 2.8, p.y + 2.8, 5.2), GOLD)
            bm = bmesh.new()               # stowed: head 14 m below the keel
            top = p.z - 14
            tube(bm, (p.x, p.y, top - 17), (p.x, p.y, top - 1.2), 1.1, 1.1, GOLD, None, 20)
            tube(bm, (p.x, p.y, top - 17), (p.x, p.y, top - 9), 1.5, 1.5, COMP, None, 20)
            box(bm, (p.x - 1.7, p.y - 1.7, top - 1.6), (p.x + 1.7, p.y + 1.7, top), HULL)
            for s in (-1, 1):              # jaws either side of the hard point
                box(bm, (p.x + s * 1.42 - .22, p.y - 1.2, top - .8), (p.x + s * 1.42 + .22, p.y + 1.2, top + .02), COMP)
            ob = finish(bm, f"Berth_{n:02d}_Mast_{len(masts) % 2 + 1}", root, (p.x, p.y, top), bevel=.04)
            solid(f"Collision_Berth_{n:02d}_Mast_{len(masts) % 2 + 1}", ob, (-1.7, -1.7, -17), (1.7, 1.7, 0))
            masts.append((ob, 14.0, f"Berth_{n:02d}_Clamps"))
        # gangway: fixed root on the tower wall, two sliding tubes, the shared collar at the end
        port = o + PORT
        x0 = side_x(wall, 1, port.z)
        length = port.x - x0               # collar face to wall when mated
        run, tube_len, half = 11.0, 12.4, length - 11.6      # travel, sliding tube, fixed sleeve
        m = Matrix(((0, 0, 1, x0), (1, 0, 0, port.y), (0, 1, 0, port.z), (0, 0, 0, 1)))
        lathe(fixed, (0, 0, -.6), (0, 0, 1), [(0, 3.4, COMP), (1.4, 3.1, GOLD), (1.7, 2.5, HULL), (half, 2.5, COMP), (half + .4, 2.62, CHAR), (half + .4, 2.2, CHAR), (0, 2.2, CHAR)], m, 32)
        for z in (-2.2, 2.6):
            beam(fixed, m @ Vector((0, z * 1.9, -.3)), m @ Vector((0, z * .9, half * .75)), .55, COMP)
        for q in (2.4, half - .8):
            lathe(fixed, (0, 0, q), (0, 0, q + .3), [(0, 2.58, GOLD), (.3, 2.58, GOLD)], m, 32)
        bm = bmesh.new()
        out = length - run                 # stowed: the collar waits this far short of the ship
        inner = Matrix.Translation((out, 0, 0)) @ m
        e = tube_len
        lathe(bm, (0, 0, -e), (0, 0, 0), [(0, 2.12, HULL), (e - 1.4, 2.12, CHAR), (e - 1.2, 1.9, HULL), (e - .25, 1.55, COMP), (e - .15, 1.2, COMP), (e, 1.2, GOLD),
                                                   (e, 1.02, HULL), (e, .80, CHAR), (e - .5, .80, CHAR), (e - .5, .1, HULL)], inner, 32)
        for k in range(12):
            a = math.tau * (k + .5) / 12
            c = Vector((math.cos(a) * 1.11, math.sin(a) * 1.11, -.09))
            tube(bm, c, c + Vector((0, 0, .04)), .05, .05, GOLD, inner, 6)
        ob = finish(bm, f"Gangway_{n:02d}", root, (x0 + out, port.y, port.z), smooth_shade=True)
        solid(f"Collision_Gangway_{n:02d}", ob, (-tube_len, -2.2, -2.2), (0, 2.2, 2.2))
        gangs.append((ob, run, f"Gangway_{n:02d}_Extend"))
        solid(f"Collision_GangwayRoot_{n:02d}", root, (x0, port.y - 2.8, port.z - 4.4), (x0 + half + .2, port.y + 2.8, port.z + 5))
        # service arm: folded flat against the wall, swings out over the ship's crown
        hz, hy = SHIP_Z + 24, -26
        ax = side_x(wall, 1, hz)
        bm = bmesh.new()
        for w, z in ((.9, 0), (.9, 2.2)):
            box(bm, (ax + 1.0, hy, hz + z - .3), (ax + 1.9, hy + 25, hz + z + .3), COMP)
        for q in kit.span(0, 24, 8):
            beam(bm, (ax + 1.45, hy + q, hz), (ax + 1.45, hy + min(25, q + 1.5), hz + 2.2), .3, HULL)
        for q in (.35, -.35):
            tube(bm, (ax + 1.45 + q, hy + 1, hz + 2.7), (ax + 1.45 + q, hy + 25, hz + 2.7), .22, .22, GOLD)
        box(bm, (ax + .8, hy + 23.5, hz - 1.6), (ax + 2.1, hy + 26, hz + 2.9), HULL)
        for z in (-3.6, -1.6):
            lathe(bm, (ax + 1.45, hy + 24.7, hz + z), (ax + 1.45, hy + 24.7, hz + z + 2.1), [(0, .30, GOLD), (.3, .42, COMP), (2.1, .42, COMP)], None, 14)
        tube(bm, (ax + 1.45, hy, hz - 1.2), (ax + 1.45, hy, hz + 3.4), .8, .8, GOLD, None, 20)
        ob = finish(bm, f"ServiceArm_{n:02d}", root, (ax + 1.45, hy, hz), bevel=.03)
        solid(f"Collision_ServiceArm_{n:02d}", ob, (-.8, 0, -3.6), (.8, 26, 3))
        arms.append((ob, f"ServiceArm_{n:02d}_Swing"))
        for z in (-1.8, 3.5):
            box(fixed, (ax - .4, hy - 1.2, hz + z), (ax + 2.6, hy + 1.2, hz + z + .5), COMP)
        rest = o.copy()
        empty(f"Dock_{n:02d}_Rest", root, 8, rest)
        empty(f"Dock_{n:02d}_Approach", root, 8, rest + Vector((0, 190, 0)))
        empty(f"Dock_{n:02d}_Hold", root, 8, rest + Vector((0, 340, 60)))
        empty(f"Port_{n:02d}", root, 3, port, exhaust=None)
        solid(f"Trigger_{n:02d}", root, (bx - 15, -80, SHIP_Z - 16), (bx + 15, 85, SHIP_Z + 17))
    finish(fixed, "BerthGear", root, smooth_shade=True)
    return masts, gangs, arms


def build(root):
    strip = towers(root)
    deck(root)
    print("BUILD cargo units", cargo(root))
    radiators(root)
    crowns(root)
    clamps = pads(root)
    masts, gangs, arms = berth_gear(root)
    bm = bmesh.new()                       # traffic beacon that sweeps for the idle loop
    lathe(bm, (0, 0, -1), (0, 0, 2), [(0, 1.4, COMP), (1.2, 1.2, GOLD), (1.4, 1.0, COMP), (2.6, .9, HULL)], None, 20)
    box(bm, (-3.4, -.35, .9), (3.4, .35, 1.6), HULL)
    for s in (-1, 1):
        box(bm, (s * 3.4, -.28, .97), (s * 3.55, .28, 1.53), DRIVE)
    dish = finish(bm, "TrafficBeacon", root, bevel=.03)
    dish.location = (0, 12, TOWERS["Record"][3] + 3)
    for name, (x, h, half, top, rake) in TOWERS.items():
        kit.convex(f"Collision_Tower_{name}", root, [p for z in (0, top * .5, top) for p in section(name, z)[::3]])
    solid("Collision_Deck", root, (-94, -54, -11), (94, 58, 0))
    kit.convex("Collision_Keel", root, [Vector((r * math.cos(a), 2 + r * math.sin(a), z)) for r, z in ((17, -10), (14, -30), (8.6, -96)) for a in (math.tau * k / 10 for k in range(10))])
    for ob in [o for o in root.children_recursive if o.type == "MESH"]:
        kit.unwrap(ob)
    kit.clip(dish, "Idle", 301, lambda f: {"rotation_euler": (0, 0, math.tau * (f - 1) / 300)}, 10)
    for ob, rise, name in masts + clamps:
        r = ob.location.copy()
        kit.clip(ob, name, 91, lambda f: {"location": r + Vector((0, 0, rise * kit.smooth(1, 91, f)))}, 3)
    for ob, run, name in gangs:
        r = ob.location.copy()
        kit.clip(ob, name, 121, lambda f: {"location": r + Vector((run * kit.smooth(1, 121, f), 0, 0))}, 4)
    for ob, name in arms:
        kit.clip(ob, name, 121, lambda f: {"rotation_euler": (0, 0, -math.radians(84) * kit.smooth(1, 121, f))}, 4)


def visitors():
    """The real ship and launch, loaded for pictures and checks only."""
    out = {}
    for name in ("still_reckoning", "small_proof"):
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=os.path.join(kit.HERE, name + ".glb"))
        new = [o for o in bpy.data.objects if o not in before]
        for o in new:
            if o.animation_data:
                for t in o.animation_data.nla_tracks:
                    t.mute = True
                o.animation_data.action = None
            if o.type == "MESH" and o.name.startswith(("Collision_", "Trigger_")):
                o.hide_render = True
        out[name] = (next(o for o in new if o.parent is None and o.type == "EMPTY"), new)
    return out


def check(root, ships):
    from mathutils.bvhtree import BVHTree
    deps = bpy.context.evaluated_depsgraph_get()

    def tree(obs, shift=Vector()):
        vs, fs = [], []
        for o in obs:
            if o.type != "MESH" or o.name.startswith(("Collision_", "Trigger_", "BayField")):
                continue
            me = o.evaluated_get(deps).to_mesh()
            k = len(vs)
            vs += [o.matrix_world @ v.co + shift for v in me.vertices]
            fs += [tuple(i + k for i in p.vertices) for p in me.polygons]
        return BVHTree.FromPolygons(vs, fs), vs

    body, new = ships["still_reckoning"]
    port = next(o for o in new if o.name.split(".")[0] == "Port_01").matrix_world.translation - body.matrix_world.translation
    keel = [next(o for o in new if o.name.split(".")[0] == n).matrix_world.translation - body.matrix_world.translation for n in ("Port_02", "Port_03")]
    print("CHECK ship ports", [round(c, 2) for c in port], [[round(c, 2) for c in k] for k in keel], "expected", list(PORT), [list(k) for k in KEEL])
    station = [o for o in root.children_recursive]
    here = body.matrix_world.translation.copy()
    for state in ("stowed", "mated"):
        kit.show(*([] if state == "stowed" else [t.name for o in kit.ANIMATED for t in o.animation_data.nla_tracks if "Swing" not in t.name and t.name != "Idle"]))
        scene.frame_set(301)
        poke = bpy.data.objects.new("poke", None)
        scene.collection.objects.link(poke)
        bpy.context.view_layer.update()
        bpy.data.objects.remove(poke)
        scene.frame_set(300)
        bpy.context.view_layer.update()
        deps = bpy.context.evaluated_depsgraph_get()
        st, _ = tree(station)
        for i, (bx, _) in enumerate(BERTHS):
            path = [Vector((bx, y, SHIP_Z)) for y in ((190, 140, 110, 80, 60, 40, 20, 8, 0) if state == "stowed" else (0,))]
            for p in path:
                t, vs = tree(new, p - here)
                hits = st.overlap(t)
                gap = min(st.find_nearest(v)[3] for v in vs[::7])
                print("CHECK", state, "berth", i + 1, "y", p.y, "overlap", len(hits), "gap", round(gap, 2))
                if hits:
                    print("CHECK   touching:", {o.name: n for o in station if o.type == "MESH" for n in [len(tree([o])[0].overlap(t))] if n})


def main():
    root = empty("LongProof", None, 20)
    build(root)
    kit.export(root, "long_proof.glb", 301)
    print("BUILD station triangles", kit.triangles(root.children_recursive))
    cam = kit.space_scene()
    cam.data.clip_start = 1
    kit.show("Idle")
    kit.aim(cam, 150, 14, 560, (0, 0, 40))
    kit.save_blend("long_proof.blend")
    if kit.VIEWS == ["none"]:
        print("BUILD OK")
        return
    ships = visitors()
    if "check" in kit.ARGS:
        check(root, ships)
    ship, parts = ships["still_reckoning"]
    launch, launch_parts = ships["small_proof"]
    second = {}
    for o in parts:                        # a second ship made of the same meshes
        c = o.copy()
        bpy.context.collection.objects.link(c)
        second[o] = c
    for o, c in second.items():
        if o.parent:
            c.parent = second[o.parent]
            c.matrix_parent_inverse = o.matrix_parent_inverse
    fleet = [ship, second[ship]]
    guests = parts + list(second.values()) + launch_parts
    clips = [t.name for o in kit.ANIMATED for t in o.animation_data.nla_tracks if t.name != "Idle"]
    shots = {   # clips held, ships shown, azimuth, elevation, distance, target
        "test_under": ([], 0, 40, -32, 700, (0, 0, 40), 60),
        "15_station_hero": ([], 0, 34, 13, 900, (0, 0, 62), 60), "16_station_top": ([], 0, 0, 90, 610, (4, 4, 0), 60),
        "17_station_docked": (clips, 2, 38, 18, 910, (0, 0, 58), 60), "18_station_berth": (["Berth_01_Clamps", "Gangway_01_Extend", "ServiceArm_01_Swing"], 1, 6, 15, 330, (BERTHS[0][0], 0, 56), 60)}
    for name, (held, n, az, el, dist, target, lens) in shots.items():
        if set(kit.VIEWS) - {"check"} and name not in kit.VIEWS or name.startswith("test") and name not in kit.VIEWS:
            continue
        kit.show(*held)
        scene.frame_set(300)
        for o in guests:
            if not o.name.startswith(("Collision_", "Trigger_")):
                o.hide_render = n == 0
        for k, s in enumerate(fleet):
            s.location = (BERTHS[k][0], 0, SHIP_Z)
        if n == 1:                         # one ship in its channel, the other away
            for o in second.values():
                o.hide_render = True
        rest = bpy.data.objects["Dock_03_Rest"].matrix_world.translation
        launch.location = rest - Vector((0, 0, 0 if held == clips else 0))
        cam.data.lens = lens
        kit.aim(cam, az, el, dist, target)
        kit.shoot(name)
    print("BUILD OK")


if __name__ == "__main__":
    main()
