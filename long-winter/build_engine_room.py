"""Builds the engine room: long_winter_engine_room.blend, .glb and renders 62 and 63.

It fills the drive prism between the ship's two sets of coil collars, and the machine down its middle is the drive's own
axis: the same turned hexagons, the same coral-pink glow. Its heat is piped forward to warm every cabin aboard.
Two levels: a gallery on each side at the height of the machine, and the lower deck with stores, tools and pumps.

Origin on the lower deck under the axis at the forward wall, aft along +Y; Ship_Origin marks the ship's own origin.
Clips: Core_Idle (loop), Core_Charge, Core_Shutdown, Core_Breach_Warning, Door_Open.
Queue:  python ../tools/run_blender.py build_engine_room.py [62] [63] [final]
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh
import bpy
from mathutils import Matrix, Vector
from kit import *
import rooms
from rooms import frame

fresh(11)
scene, rng = bpy.context.scene, random.Random(11)
F, L, AX, G = 8.2, 16.0, 3.3, 2.75                    # inner width between flats, length, height of the axis, gallery deck
STATION = -2.0                                        # ship station of the forward wall; the drive prism runs from -35 to 43
R = F / S3
half = lambda z: R - abs(z - AX) / S3
root = empty("LongWinterEngineRoom", None)
empty("Ship_Origin", root, (0, -STATION, AX))
AXIS = Matrix.Translation((0, 0, AX))
IN = {j: Matrix.Translation((0, 0, AX)) @ hexface(F, j) @ Matrix.Rotation(math.pi, 4, "X") for j in range(6)}      # X aft, Z into the room


def turned(f, y):
    return [Matrix.Rotation(math.radians(30), 3, "Y") @ q + Vector((0, 0, AX)) for q in hexring(f, y)]


# ---------------------------------------------------------------- shell
bm = bmesh.new()
for j in (0, 1, 2, 3, 5):
    m, w = IN[j], F / S3
    flat(bm, m, rect(L / 2, 0, L, w), 0, SLATE)
    for i in range(8):
        a, b = i * 2 + .16, i * 2 + 1.84
        for t0, t1 in ((-w / 2 + .12, -.06), (.06, w / 2 - .12)):
            tile(bm, m, rect((a + b) / 2, (t0 + t1) / 2, b - a, t1 - t0), 0, .06, .03, FROST if j == 1 else GREY)
for i in range(9):                                    # ring frames, the same hoops the hull has outside
    y = min(max(i * 2, .12), L - .12)
    sweep(bm, [[p + Vector((0, 0, AX)) for p in hexring(f, y + d)][::-1] for f, d in ((F, -.12), (F - .44, -.09), (F - .44, .09), (F, .12))], [SLATE, CORAL if i in (0, 8) else GREY, SLATE])
hexa = [(R * math.cos(math.radians(60 * k)), AX + R * math.sin(math.radians(60 * k))) for k in range(6)]
FORE, AFT = frame((0, 0, 0), (-1, 0, 0), (0, 0, 1)), frame((0, L, 0), (1, 0, 0), (0, 0, 1))
DOORS = [(-3.0, 1.2, G, G + 2.1), (3.0, 1.2, G, G + 2.1)]
fore = rooms.pierced(bm, FORE, hexa, DOORS, GREY)
aft = rooms.pierced(bm, AFT, hexa, [], GREY)
for c, w, lo, hi in DOORS:
    rooms.jamb(bm, FORE @ Matrix.Translation((0, lo, 0)), c, w, hi - lo)
flat(bm, Matrix(), [(-half(0), 0), (half(0), 0), (half(0), L), (-half(0), L)], 0, SLATE)
for i in range(12):
    for k in range(4):
        tile(bm, Matrix(), rect(-2.1 + 1.4 * k, L * (i + .5) / 12, 1.36, L / 12 - .04), 0, .015, .008, GREY)
for s in (-1, 1):                                     # coral walking lines on the lower deck
    tile(bm, Matrix(), rect(s * 1.36, L / 2, .06, L - .6), .012, .022, .004, CORAL)

# ---------------------------------------------------------------- galleries and stairs
STAIR = 11.4
for s in (-1, 1):
    x0, x1 = 2.05, half(G) - .03
    for y0, y1, a in ((0, STAIR, x0), (STAIR, L, 2.95)):
        block(bm, (s * (a + x1) / 2, (y0 + y1) / 2, G - .07), (x1 - a, y1 - y0, .13), SLATE)
        n = round((y1 - y0) / 1.0)
        for i in range(n):
            tile(bm, Matrix.Translation((0, 0, G - .006)), rect(s * (a + x1) / 2, y0 + (y1 - y0) * (i + .5) / n, x1 - a - .10, (y1 - y0) / n - .05), 0, .010, .006, GREY)
        tile(bm, frame((s * a, (y0 + y1) / 2, G - .07), (0, -s, 0), (0, 0, 1)) @ Matrix.Rotation(math.pi, 4, "Y"), rect(0, 0, y1 - y0, .10), 0, .02, .005, CORAL)
    for y in (2, 4, 6, 8, 10):                        # brackets from the ring frames
        tube(bm, (s * 2.15, y, G - .14), (s * (half(1.6) - .1), y, 1.6), .055, SLATE, 8)
    runs = [((2.10, .25), (2.10, 4.1)), ((2.10, 5.9), (2.10, STAIR - .05)), ((2.98, STAIR + .15), (2.98, L - .2))]
    if s < 0:
        runs[0], runs[1] = ((2.10, .25), (2.10, 4.55)), ((2.10, 5.45), (2.10, STAIR - .05))
    for (xa, ya), (xb, yb) in runs:                   # railings
        n = max(1, round((yb - ya) / 1.5))
        for i in range(n + 1):
            tube(bm, (s * xa, ya + (yb - ya) * i / n, G), (s * xa, ya + (yb - ya) * i / n, G + 1.08), .028, SLATE, 8)
        for z, r, mat in ((1.08, .038, CORAL), (.72, .016, GREY), (.38, .016, GREY)):
            tube(bm, (s * xa, ya - .04, G + z), (s * xa, yb + .04, G + z), r, mat, 8)
    n = 13                                            # stairs down to the lower deck
    for i in range(1, n):
        z, y = G - G * i / n, STAIR + 3.5 * (i - .5) / (n - 1)
        block(bm, (s * 2.38, y, z - .025), (.82, .30, .05), GREY)
        block(bm, (s * 2.38, y - .13, z - .012), (.82, .04, .04), CORAL)
    for x in (1.95, 2.81):
        tube(bm, (s * x, STAIR, G - .10), (s * x, STAIR + 3.55, .04), .055, SLATE, 8)
    for z, r, mat in ((1.02, .032, CORAL), (.55, .016, GREY)):
        tube(bm, (s * 1.95, STAIR, G + z), (s * 1.95, STAIR + 3.5, z), r, mat, 8)
    for t in (0, .5, 1):
        tube(bm, (s * 1.95, STAIR + 3.5 * t, G * (1 - t) - .05), (s * 1.95, STAIR + 3.5 * t, G * (1 - t) + 1.02), .026, SLATE, 8)
finish(bm, "EngineRoom_Shell", root)

# ---------------------------------------------------------------- the machine
RINGS = [3.0, 6.5, 10.0]
bm = bmesh.new()
for y0, y1, f0, f1 in ((-.02, 2.5, 3.2, 2.3), (10.5, L + .02, 2.3, 3.0)):             # solid ends that run on through both walls
    a, b = (.55, 1.7) if y0 < 1 else (12.4, 15.3)
    sweep(bm, [turned(f, y) for f, y in ((f0, y0), (f0, y0 + .5 if y0 < 1 else a), (2.3, a + .5), (2.3, b), (f1, b + .3), (f1, y1))], [SLATE, GREY, FROST, GREY, SLATE])
    for y in (a + .8, a + 1.3) if y0 > 1 else (1.2, 1.5):
        sweep(bm, [turned(f, y + d) for f, d in ((2.3, -.10), (2.5, -.08), (2.5, .08), (2.3, .10))], [SLATE, CORAL, SLATE])
for y in RINGS:                                       # drive rings: the coil collars again, at the size of a room
    sweep(bm, [turned(f, y + d) for f, d in ((1.9, -.52), (3.1, -.52), (3.7, -.40), (3.7, -.17), (3.0, -.17), (3.0, .17), (3.7, .17), (3.7, .40), (3.1, .52), (1.9, .52), (1.9, -.52))],
          [SLATE, GREY, FROST, DARK, DARK, DARK, FROST, GREY, SLATE, DARK])
    for k in range(6):
        n = Vector((math.cos(math.radians(60 * k)), 0, math.sin(math.radians(60 * k))))
        for s in (-1, 1):
            up = Vector((0, s, 0))
            m = Matrix.Translation(Vector((0, y, AX)) + n * 1.36 + up * .52) @ Matrix((n, up.cross(n), up)).transposed().to_4x4()
            tile(bm, m, rect(0, 0, .42, .16), 0, .08, .02, CORAL)
    for s in (-1, 1):                                 # splayed feet carry it to the keel frame
        block(bm, (s * 1.05, y, .07), (.62, .95, .14), SLATE, None, .03)
        tube(bm, (s * 1.05, y, .1), (s * .95, y, AX - 1.45), .15, GREY, 10)
        for d in (-.33, .33):
            tube(bm, (s * 1.12, y + d, .1), (s * 1.0, y + d, AX - 1.3), .05, CORAL, 8)
for a, b in ((3.5, 6.0), (7.0, 9.5)):                 # cage of six bars round each open bay
    for k in range(6):
        t = math.radians(60 * k)
        p = Vector((math.cos(t) * 1.02, 0, AX + math.sin(t) * 1.02))
        tube(bm, p + Vector((0, a - .1, 0)), p + Vector((0, b + .1, 0)), .07, SLATE, 8)
finish(bm, "Core_Frame", root)
bm = bmesh.new()
for a, b in ((3.5, 6.0), (7.0, 9.5)):
    lathe(bm, pointing((0, a, AX), (0, 1, 0)), [(0, .80), (b - a, .80)], GLASS, n=18)
finish(bm, "Core_Sleeve", root)
col = Vector((0, 6.5, AX))
bm = bmesh.new()
prof = [(-3.4, .20), (-2.9, .34), (-1.75, .42), (-.6, .30), (.6, .30), (1.75, .42), (2.9, .34), (3.4, .20)]
lathe(bm, pointing((0, 0, 0), (0, 1, 0)), prof, SIGNAL, n=16)
heart = finish(bm, "Core_Heart", root, col)
glow = []
for i, y in enumerate(RINGS):
    bm = bmesh.new()
    sweep(bm, [[q - Vector((0, 0, AX)) for q in turned(f, d)] for f, d in ((2.95, -.15), (3.6, -.15), (3.6, .15), (2.95, .15))], [SIGNAL] * 3)
    glow.append(finish(bm, f"Core_RingGlow_{i + 1}", root, (0, y, AX)))
spin = []
for i, y in enumerate((4.75, 8.25)):                  # governors: three heavy blades circling the heart in each bay
    bm = bmesh.new()
    for k in range(3):
        m = Matrix.Rotation(math.radians(120 * k), 4, "Y")
        block(bm, (0, 0, .60), (.30, 1.5, .14), FROST, m, .04)
        block(bm, (0, 0, .69), (.12, 1.2, .05), CORAL, m, .01)
    for d in (-.80, .80):
        lathe(bm, pointing((0, d - .06, 0), (0, 1, 0)), [(0, .54), (0, .68), (.12, .68), (.12, .54), (0, .54)], SLATE, n=18)
    spin.append(finish(bm, f"Core_Governor_{i + 1}", root, (0, y, AX)))
sleeves = []
for i, (y, way, f) in enumerate(((3.0, 1, 2.42), (6.5, -1, 2.42), (6.5, 1, 2.52), (10.0, -1, 2.42))):        # armor that closes over the bays
    bm = bmesh.new()
    sweep(bm, [[q - Vector((0, 0, AX)) for q in turned(k, d)] for k, d in ((f - .10, -.62), (f, -.62), (f, .62), (f - .10, .62), (f - .10, -.62))], [CORAL, FROST, CORAL, SLATE])
    sleeves.append((finish(bm, f"Core_Shutter_{i + 1}", root, (0, y, AX)), way, y))

# ---------------------------------------------------------------- where it all goes: power, heat, coolant
bm = bmesh.new()
for y in RINGS:
    for s in (-1, 1):
        a, b = Vector((s * 1.5, y, AX + .90)), Vector((s * (half(AX + 2.2) + .1), y, AX + 2.2))
        d = (b - a).normalized()                      # power: square bus bars out to the coil collars in the hull
        for o in (-.17, .17):
            tube(bm, a + Vector((0, o, 0)), b + Vector((0, o, 0)), .085, CORAL, 8)
        for t in (.25, .55, .85):
            lathe(bm, pointing(a.lerp(b, t) - d * .05, d), [(0, .10), (0, .33), (.10, .33), (.10, .10)], SLATE, n=12)
        lathe(bm, pointing(b - d * .16, d), [(0, .10), (0, .42), (.16, .46)], GREY, n=14)
    tube(bm, (0, y, AX + 1.75), (0, y, 6.7), .13, HEARTH, 12)                        # heat rises into the ship's warm main
    for z in (5.7, 6.2):
        lathe(bm, Matrix.Translation((0, y, z)), [(0, .13), (0, .20), (.08, .20), (.08, .13)], CORAL, n=12)
main = pointing((0, .02, 6.85), (0, 1, 0))
lathe(bm, main, [(0, .27), (L - .04, .27)], GREY, n=16)
for i in range(16):
    lathe(bm, main @ Matrix.Translation((0, 0, .4 + i)), [(0, .27), (0, .33), (.42, .33), (.42, .27)], [SLATE, HEARTH if i % 2 else CORAL, SLATE], n=16)
for s in (-1, 1):                                     # coolant: pale ribbed lines, low on both walls, with a pump each
    x = s * (half(.42) - .24)
    for z, r in ((.42, .13), (.80, .10)):
        tube(bm, (s * (half(z) - .24), .05, z), (s * (half(z) - .24), 10.9, z), r, FROST, 12)
    for y in RINGS:
        tube(bm, (x, y, .42), (x, y, 0), .09, FROST, 10)           # the branch to each ring runs under the deck, clear of the aisle
        tube(bm, (s * 1.05, y + .62, 0), (s * 1.02, y + .62, 1.0), .08, FROST, 10)
        tube(bm, (s * 1.02, y + .62, 1.0), (s * .98, y + .40, 1.35), .08, FROST, 10)
        lathe(bm, pointing((x, y - .13, .42), (0, 1, 0)), [(0, .13), (0, .20), (.26, .20), (.26, .13)], SLATE, n=12)
finish(bm, "Core_Services", root)
pumps = []
for s in (-1, 1):
    bm = bmesh.new()
    lathe(bm, Matrix(), [(0, .42), (.12, .42), (.16, .30), (.62, .30), (.72, .36), (.88, .36), (.94, .22)], [SLATE, SLATE, GREY, SLATE, FROST, SLATE], (None, CORAL), 18)
    finish(bm, f"CoolantPump_{'Port' if s > 0 else 'Stbd'}", root, (s * 1.0, 13.6, .0))
    bm = bmesh.new()
    for k in range(4):
        block(bm, (.13, 0, .03), (.20, .07, .06), FROST, Matrix.Rotation(math.pi / 2 * k, 4, "Z"), .01)
    pumps.append(finish(bm, f"CoolantFan_{'Port' if s > 0 else 'Stbd'}", root, (s * 1.0, 13.6, .94)))
    bm = bmesh.new()
    tube(bm, (s * 1.0, 13.3, .4), (s * 1.0, 11.0, .42), .11, FROST, 10)
    tube(bm, (s * 1.0, 11.0, .42), (s * 1.0, 11.0, 0), .11, FROST, 10)
    tube(bm, (s * (half(.42) - .24), 10.9, .42), (s * (half(.42) - .24), 10.9, 0), .13, FROST, 10)
    tube(bm, (s * (half(.80) - .24), 10.9, .80), (s * (half(.80) - .24), 10.9, 0), .10, FROST, 10)
    tube(bm, (s * 1.0, 13.9, .5), (s * 1.0, L, .5), .13, FROST, 10)
    finish(bm, f"CoolantLine_{'Port' if s > 0 else 'Stbd'}", root)

# ---------------------------------------------------------------- people's things
bm = bmesh.new()
at = lambda x, y, z=0, turn=0: Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.radians(turn), 4, "Z")
rooms.console(bm, at(2.42, 5.0, G, 90), 1.7, 3, True)                               # control station, facing the heart
block(bm, (-2.36, 5.0, G + .55), (.50, .80, 1.10), CORAL, None, .06)                  # hand shutdown: a waist-high pillar with one big lever
block(bm, (-2.36, 5.0, G + 1.12), (.42, .70, .06), SLATE, None, .02)
for y, x in ((1.6, 1), (3.2, 1), (1.6, -1)):                                          # spares under the gallery
    rooms.shelves(bm, at(x * 2.52, y + .1, 0, -90 * x), 1.4, 1.75, rng)
bench = at(-2.35, 4.75, 0, 90)                        # tool bench with a vice, a ring segment on it, tools on the board behind
block(bm, (0, 0, .86), (2.1, .66, .08), FROST, bench, .02)
for x in (-.9, .9):
    block(bm, (x, 0, .41), (.10, .56, .82), SLATE, bench, .02)
block(bm, (.35, .05, .36), (.90, .5, .40), GREY, bench, .03)
block(bm, (.70, -.12, .99), (.18, .30, .18), SLATE, bench, .03)
for a in range(3):
    block(bm, (-.62 + a * .27, .02, .97 + .05 * (a == 1)), (.25, .34, .14), (SIGNAL, FROST, SIGNAL)[a] if a == 1 else GREY, bench, .03)
board = bench @ Matrix.Translation((0, .36, 1.45)) @ Matrix.Rotation(math.radians(90), 4, "X")
block(bm, (0, 0, 0), (2.0, .80, .04), SLATE, board, .01)
for a in range(7):
    x, long = -.84 + a * .28, .34 + .16 * (a % 3)
    block(bm, (x, .02, .05), (.05, long, .05), GREY if a % 2 else FROST, board, .01)
    block(bm, (x, .02 + long / 2, .05), (.13, .10, .06), CORAL if a % 3 == 0 else SLATE, board, .02)
for i, (x, y, sx, sy, sz, mat) in enumerate(((2.42, 8.2, .6, .9, .6, GREY), (2.42, 9.2, .55, .7, .45, CORAL), (-2.35, 8.3, .6, 1.1, .7, FROST), (2.42, 8.15, .5, .6, .4, FROST))):
    rooms.crate(bm, at(x, y, .6 if i == 3 else 0), (sx, sy, sz), mat)
sweep(bm, [[Matrix.Translation((-2.35, 9.7, 1.12 - AX)) @ Matrix.Rotation(math.radians(90), 4, "Z") @ q for q in turned(f, d)] for f, d in ((1.0, -.10), (1.6, -.10), (1.6, .10), (1.0, .10), (1.0, -.10))],
      [GREY, CORAL, GREY, SLATE])                     # a spare governor ring in its cradle
block(bm, (-2.35, 9.7, .16), (.45, 1.1, .32), SLATE, None, .03)
rooms.bench(bm, at(3.72, 9.3, G, -90), 2.0, HEARTH)     # the warm seat: everyone's favorite place on a night watch
rooms.hearth(bm, at(3.55, 7.6, G), .62)
for x, y in ((-3.75, 8.4), (-3.75, 9.6)):             # suits and masks
    block(bm, (x, y, G + .85), (.45, 1.05, 1.7), FROST, None, .04)
    block(bm, (x + .235, y + .36, G + .9), (.03, .05, .36), SLATE)
    tile(bm, frame((x + .225, y, G + 1.45), (0, 1, 0), (0, 0, 1)), rect(0, 0, .5, .12), 0, .01, .003, CORAL)
finish(bm, "EngineRoom_Fittings", root)
bm = bmesh.new()
lathe(bm, frame((0, -.30, 0), (0, 1, 0), (0, 0, 1)), [(-.0, .05), (.0, .10), (.60, .10), (.60, .05)], SLATE, n=12)
for y in (-.16, .16):
    block(bm, (0, y, .24), (.06, .07, .48), SLATE, None, .015)
tube(bm, (0, -.26, .50), (0, .26, .50), .045, FROST, 12)
lever = finish(bm, "Shutdown_Lever", root, (-2.36, 5.0, G + 1.16))
lever.rotation_euler = (0, math.radians(-38), 0)

# ---------------------------------------------------------------- light that changes with the drive
def lamps(name, mat):
    bm = bmesh.new()
    for y in (1, 5, 9, 13):
        for j in (0, 2):
            m = IN[j] @ Matrix.Translation((y + 1 - .0, (-1.55 if j == 0 else 1.55), .0))
            tile(bm, m, rect(0, 0, 1.5, .16), .06, .10, .01, mat)
    for s in (-1, 1):
        for y in (1, 3, 5, 7, 9):
            block(bm, (s * 3.0, y, G - .15), (.16, 1.0, .03), mat)
        tile(bm, IN[5 if s > 0 else 3] @ Matrix.Translation((L / 2, 0, 0)), rect(0, (.6 if s > 0 else -.6), L - 1, .05), .06, .075, .005, mat)
    for v in bm.verts:
        v.co -= Vector((0, 6.5, AX))
    return finish(bm, name, root, (0, 6.5, AX))       # shrinks to a point inside the machine when it is off


calm, alarm = lamps("Lamps_Calm", CABIN), lamps("Lamps_Alarm", RED)
OFF, ON = (.001,) * 3, (1, 1, 1)
beacons = []
for i, (x, y) in enumerate(((3.55, .35), (-3.55, .35), (3.5, 11.9), (-3.5, 11.9))):
    z = G + 2.55
    bm = bmesh.new()
    lathe(bm, Matrix.Translation((x, y, z)), [(0, .13), (.10, .13), (.10, .06)], SLATE, (None, SLATE), 14)
    tube(bm, (x, y, z + .05), (x * 1.02, y, z + .4), .04, SLATE)
    finish(bm, f"Alarm_{i + 1}_Mount", root)
    bm = bmesh.new()
    lathe(bm, Matrix(), [(-.17, .06), (-.14, .10), (0, .10)], RED, (RED, None), 14)
    lens = finish(bm, f"Alarm_{i + 1}_Glow", root, (x, y, z))
    bm = bmesh.new()
    block(bm, (0, .115, -.09), (.20, .02, .18), SLATE)
    hood = finish(bm, f"Alarm_{i + 1}_Hood", root, (x, y, z))
    beacons.append((lens, hood))

# ---------------------------------------------------------------- clips
def turn(ob, clip, n, rate, wobble=0.0):
    animate(ob, clip, "rotation_euler", [(1 + 10 * k, (wobble * math.sin(k * 2.1), rate(k / n), wobble * math.cos(k * 1.7))) for k in range(n + 1)])
    steady(ob, clip)


from rooms import steady
T = 2 * math.pi
for i, g in enumerate(spin):
    w = 1 if i == 0 else -1
    turn(g, "Core_Idle", 12, lambda t: w * T / 3 * t)                                 # blades repeat every third of a turn
    turn(g, "Core_Charge", 15, lambda t: w * T * 4 * t * t)
    turn(g, "Core_Shutdown", 12, lambda t: w * T / 3 * (1 - (1 - t) ** 2))
    turn(g, "Core_Breach_Warning", 12, lambda t: w * T * 2 * t, .035)
animate(heart, "Core_Idle", "scale", [(1, ON), (31, (1.10, 1, 1.10)), (61, ON), (91, (1.10, 1, 1.10)), (121, ON)])
animate(heart, "Core_Charge", "scale", [(1, ON), (50, (1.15, 1, 1.15)), (110, (1.34, 1, 1.34)), (151, (1.3, 1, 1.3))])
animate(heart, "Core_Shutdown", "scale", [(1, ON), (45, (.55, 1, .55)), (80, (.06, 1, .06)), (121, (.06, 1, .06))])
animate(heart, "Core_Breach_Warning", "scale", [(1 + 10 * k, ((1, 1.6, .85, 1.5, 1.1, 1.7)[k % 6], 1, (1, 1.45, .9, 1.65, 1, 1.5)[k % 6])) for k in range(12)] + [(121, ON)])
for i, g in enumerate(glow):
    dim = (.93, .8, .93)
    animate(g, "Core_Idle", "scale", [(1, ON), (31 + i * 10, (1.015, 1, 1.015)), (121, ON)])
    animate(g, "Core_Charge", "scale", [(1, ON), (20 + i * 22, ON), (34 + i * 22, (1.06, 1.05, 1.06)), (110, (1.03, 1, 1.03)), (125, (1.07, 1.08, 1.07)), (151, (1.06, 1.05, 1.06))])
    animate(g, "Core_Shutdown", "scale", [(1, ON), (30 + i * 12, ON), (50 + i * 12, dim), (121, dim)])
    animate(g, "Core_Breach_Warning", "scale", [(1 + 10 * k, dim if (k + i) % 3 == 0 and 0 < k < 12 else ON) for k in range(13)])
for ob, way, y in sleeves:
    home, shut = Vector((0, y, AX)), Vector((0, y + way * 1.13, AX))
    animate(ob, "Core_Shutdown", "location", [(1, home), (40, home), (85, shut), (121, shut)])
    animate(ob, "Core_Breach_Warning", "location", [(1, home), (25, home.lerp(shut, .55)), (45, home.lerp(shut, .35)), (70, home.lerp(shut, .6)), (95, home.lerp(shut, .3)), (121, home)])
rest = Vector(lever.rotation_euler)
animate(lever, "Core_Shutdown", "rotation_euler", [(1, rest), (8, rest), (26, (0, math.radians(38), 0)), (121, (0, math.radians(38), 0))])
for p in pumps:
    for clip, turns, n in (("Core_Idle", 2, 12), ("Core_Charge", 6, 15), ("Core_Breach_Warning", 8, 12)):
        animate(p, clip, "rotation_euler", [(1 + 10 * k, (0, 0, T * turns * k / n)) for k in range(n + 1)])
        steady(p, clip)
alarm.scale = OFF
animate(calm, "Core_Breach_Warning", "scale", [(1, ON), (4, OFF), (117, OFF), (121, ON)])
animate(alarm, "Core_Breach_Warning", "scale", [(1, OFF), (4, ON), (117, ON), (121, OFF)])
for lens, hood in beacons:
    lens.scale = (.35, .35, .35)
    animate(lens, "Core_Breach_Warning", "scale", [(1, lens.scale), (6, (1.25, 1.25, 1.25)), (115, (1.25, 1.25, 1.25)), (121, lens.scale)])
    animate(hood, "Core_Breach_Warning", "rotation_euler", [(1 + 10 * k, (0, 0, T * 4 * k / 12)) for k in range(13)])
    steady(hood, "Core_Breach_Warning")
for i, (c, w, lo, hi) in enumerate(DOORS):
    rooms.sliding_pair(f"Door_{i + 1:02d}", "Door_Open", root, FORE @ Matrix.Translation((c, lo, -.10)), w, hi - lo)
    empty(f"Entry_{i + 1:02d}", root, (-c, .15, G), 180, .3)
    collider(f"Collision_Sill_{i + 1:02d}", root, box_points((c, -.15, G - .07), (1.3, .34, .14)))
for n, x, y, z, a in (("Console", 3.15, 5.0, G, -90), ("Shutdown", -3.05, 5.0, G, 90), ("Bench", -1.55, 4.75, 0, -90), ("Spares", 1.75, 2.4, 0, 90), ("CoolantPump", 1.0, 12.6, 0, 180)):
    empty(f"Interact_{n}", root, (x, y, z), a, .2)

# ---------------------------------------------------------------- collision
collider("Collision_Floor", root, box_points((0, L / 2, -.1), (2 * half(0), L, .2)))
for s, n in ((1, "Port"), (-1, "Stbd")):
    x1 = half(G)
    collider(f"Collision_Gallery_{n}", root, box_points((s * (2.05 + x1) / 2, STAIR / 2, G - .07), (x1 - 2.05, STAIR, .14)))
    collider(f"Collision_GalleryAft_{n}", root, box_points((s * (2.95 + x1) / 2, (STAIR + L) / 2, G - .07), (x1 - 2.95, L - STAIR, .14)))
    collider(f"Collision_Stair_{n}", root, [Vector((s * x, y, z)) for x in (1.95, 2.85) for y, z in ((STAIR - .01, G), (STAIR - .01, G - .3), (STAIR + 3.55, 0), (STAIR + 3.0, 0))])
    for q, y0, y1, x in ((1, 0, STAIR, 2.08), (2, STAIR + .1, L, 2.98)):
        collider(f"Collision_Rail_{n}_{q}", root, box_points((s * x, (y0 + y1) / 2, G + .55), (.08, y1 - y0, 1.1)))
for j in (0, 1, 2, 3, 5):
    collider(f"Collision_Wall_{j}", root, box_points((L / 2, 0, -.1), (L, F / S3 + .1, .2), IN[j]))
for name, m, pieces in (("Fore", FORE, fore), ("Aft", AFT, aft)):
    for i, q in enumerate(pieces):
        collider(f"Collision_{name}_{i + 1}", root, [m @ Vector((x, y, z)) for x, y in q for z in (0, -.2)])
collider("Collision_Machine", root, [q for y in (0, L) for q in turned(2.5, y)])
for i, y in enumerate(RINGS):
    collider(f"Collision_Ring_{i + 1}", root, [q for d in (-.52, .52) for q in turned(3.7, y + d)])
    for s in (-1, 1):
        collider(f"Collision_Foot_{i + 1}_{'A' if s > 0 else 'B'}", root, box_points((s * 1.05, y, .9), (.62, .95, 1.8)))
for n, c, size in (("Console", (2.42, 5.0, G + .6), (.7, 1.7, 1.2)), ("Shutdown", (-2.36, 5.0, G + .6), (.5, .8, 1.2)), ("SparesA", (2.52, 2.5, .9), (.5, 3.1, 1.8)),
                   ("SparesB", (-2.52, 1.7, .9), (.5, 1.5, 1.8)), ("Bench", (-2.35, 4.75, .5), (.7, 2.1, 1.0)), ("Crates", (2.42, 8.6, .5), (.6, 1.9, 1.0)),
                   ("SpareRing", (-2.35, 9.0, .8), (.6, 2.5, 1.6)), ("PumpPort", (1.0, 13.6, .5), (.84, .84, 1.0)), ("PumpStbd", (-1.0, 13.6, .5), (.84, .84, 1.0)),
                   ("WarmSeat", (3.72, 9.3, G + .5), (.55, 2.0, 1.0)), ("Lockers", (-3.75, 9.0, G + .85), (.45, 2.25, 1.7))):
    collider("Collision_" + n, root, box_points(c, size))
unwrap(root)
fit = max(max(abs((v.co.x * math.cos(a) + (v.co.z - AX) * math.sin(a))) for a in map(math.radians, (30, 90, 150)))
          for o in visible_meshes(root) if o.name.startswith("EngineRoom_Shell") for v in o.data.vertices)
print(f"CHECK fits the drive prism: half width used {fit:.2f} of 4.50 m, stations {STATION} to {STATION + L} of -35 to 43, coil collars at -6 and 18 clear")
export("long_winter_engine_room.glb", root)
print("BUILD OK engine room triangles", triangles(root), "OK" if triangles(root) <= 60000 else "OVER")

# ---------------------------------------------------------------- renders
stage = Stage(lens=20)
import hallin
only("Core_Idle")
for x, y, z, e in ((0, 1.2, 6.2, 90), (2.9, 4, 5.2, 90), (-2.9, 4, 5.2, 90), (2.9, 9, 5.2, 90), (-2.9, 9, 5.2, 90), (0, 14, 6.0, 90), (1.8, 5, 2.1, 45), (-1.8, 7, 2.1, 45), (0, 12, 2.0, 45)):
    stage.point((x, y, z), e * 1.6, (1, .78, .56), .6)
for y in (4.75, 8.25):
    for x in (-1.25, 1.25):
        stage.point((x, y, AX), 40, (1, .22, .24), .3)
rooms.crew((3.12, 5.0, G), -90, rooms.reaching(1.10, -.42))
rooms.crew((-2.98, 5.0, G), 90, rooms.reaching(1.42, -.44, .17))
rooms.crew((-3.35, 12.7, G), 165, hallin.standing(0, 8))
rooms.crew((3.72, 9.75, G), -90, hallin.seated())
for sun in (stage.key, stage.rim, stage.fill):
    sun.data.energy = .02
stage.cam.data.clip_start = .05
if wanted("62_engine_room"):
    scene.frame_set(20)
    stage.look_from((-1.7, 15.6, 6.15), (.25, 7.2, 2.75), 15)
    stage.shoot("62_engine_room")
if wanted("63_engine_core"):
    only("Core_Charge")
    scene.frame_set(128)
    bpy.context.view_layer.update()
    stage.look_from((-3.45, 3.35, G + 1.72), (-1.0, 7.0, AX + .05), 17)
    stage.shoot("63_engine_core")
if PICK and "states" in PICK:                         # drafts of the other two states, not part of the set
    for clip, f in (("Core_Shutdown", 121), ("Core_Breach_Warning", 60)):
        only(clip)
        scene.frame_set(f)
        bpy.context.view_layer.update()
        stage.look_from((-3.35, 2.9, G + 1.75), (.35, 7.1, AX - .05), 22)
        stage.shoot("test_" + clip)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "long_winter_engine_room.blend"))
print("BUILD OK done")
