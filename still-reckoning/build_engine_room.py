"""The engine room of Still Reckoning: three levels around the place where the drive passes through the Works hull.

The wall toward the channel is open to the line of light. Two blades, one dark and one pale like the ship's own hulls,
hold it. The dark field plates that cross it are the ship's plates at y = 51, 47 and 43, so the levels are 4 m apart too.
Coolant leaves at the sides for the radiators, power leaves at the top in three gold bars, and two levers that need two
people shut the drive off by hand.

Run: python ../tools/run_blender.py build_engine_room.py [draft] [none | check | render names]
Writes still_reckoning_engine_room.blend, still_reckoning_engine_room.glb, renders/62_engine_room and 63_engine_core.
Meters, origin on the lowest floor at the center, forward (toward the drive) -Y, up +Z.
In the ship: this origin is at (5.5, 52, -1.85); room X, Y, Z are the ship's -Z, +X, -Y, as on the bridge.
"""
import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_character as crew
import build_ship as kit
import build_bridge as bridge
from build_bridge import FLOOR, SOFT, STONE
from build_ship import CABIN_LIGHT, CHAR, COMP, DRIVE, GLASS, GOLD, HULL, MATS, RED, RED_OFF, beam, box, empty, finish, lathe, ring_loft, smooth, solid, tube

W, FRONT, BACK, TOP = 6.0, -3.0, 3.0, 11.8
LEVELS = (4.0, 8.0)
GAL, SIDE, END = 1.4, 4.4, -2.3            # front edge of the back galleries, inner edge and forward end of the side ones
PLATES = (1.0, 5.0, 9.0)
STAIR = (-1.3, GAL)
YOKES = (2.0, 4.2, 6.4, 8.6)
DOOR_Y = .5
TAU = math.tau


def shell(root):
    bm = bmesh.new()
    box(bm, (-W, FRONT, -.2), (W, BACK, 0), FLOOR)
    for x in (-3.0, 3.0):
        box(bm, (x - .006, FRONT, 0), (x + .006, BACK, .003), CHAR)
    box(bm, (-W, 1.4 - .006, 0), (W, 1.4 + .006, .003), CHAR)
    box(bm, (-2.75, -.30, 0), (2.75, -.27, .005), GOLD)            # keep-clear line in front of the moving yokes
    for s in (-1, 1):
        box(bm, (s * 2.75, FRONT, 0), (s * 2.72, -.27, .005), GOLD)
    finish(bm, "Floor", root)
    bm = bmesh.new()
    for s in (-1, 1):                      # the wall toward the channel, open where the drive stands
        box(bm, (s * 1.2, FRONT - .25, 0), (s * W, FRONT, TOP), HULL)
        for x in (2.95, 4.35, 5.88):
            box(bm, (s * x - .07, FRONT, 0), (s * x + .07, FRONT + .12, TOP), COMP)
    box(bm, (-W, BACK, 0), (W, BACK + .25, TOP), HULL)
    for x in (-5.88, -3.5, -1.2, 1.2, 3.5, 5.88):
        box(bm, (x - .07, BACK - .12, 0), (x + .07, BACK, TOP), COMP)
    box(bm, (W, FRONT, 0), (W + .2, BACK, TOP), HULL)
    for a, b, lo in ((FRONT, DOOR_Y - .75, 0), (DOOR_Y + .75, BACK, 0), (DOOR_Y - .75, DOOR_Y + .75, 2.40)):
        box(bm, (-W - .2, a, lo), (-W, b, TOP), HULL)
    for s in (-1, 1):
        for y in (-1.9, 1.9):
            box(bm, (s * (W - .12), y - .07, 0), (s * W, y + .07, TOP), COMP)
        for z in (4.6, 8.6):               # one stone panel per upper level, each with a gold seam
            box(bm, (s * (W - .03), -1.6, z), (s * W, 1.6, z + 2.6), STONE)
            box(bm, (s * (W - .037), -.004, z), (s * (W - .025), .004, z + 2.6), GOLD)
    finish(bm, "Walls", root, bevel=.012)
    bm = bmesh.new()
    box(bm, (-W, FRONT - .25, TOP), (W, BACK + .25, TOP + .2), COMP)
    for x in (-4.4, -2.7, 2.7, 4.4):
        box(bm, (x - .1, FRONT, TOP - .2), (x + .1, BACK, TOP), HULL)
    for s in (-1, 1):
        box(bm, (s * 3.0, -2.2, TOP - .06), (s * 4.1, 2.2, TOP - .02), SOFT)
    finish(bm, "Ceiling", root, bevel=.012)
    bm = bmesh.new()                       # lobby behind the door
    a, b = -W - .2, -W - 1.6
    box(bm, (b, DOOR_Y - 1.0, -.2), (a, DOOR_Y + 1.0, 0), FLOOR)
    box(bm, (b, DOOR_Y - 1.0, 2.5), (a, DOOR_Y + 1.0, 2.65), COMP)
    box(bm, (b - .15, DOOR_Y - 1.0, 0), (b, DOOR_Y + 1.0, 2.5), HULL)
    box(bm, (b, DOOR_Y - .5, .3), (b + .04, DOOR_Y + .5, 2.2), STONE)
    for s in (-1, 1):
        box(bm, (b, DOOR_Y + s * 1.0, 0), (a, DOOR_Y + s * 1.15, 2.5), HULL)
        box(bm, (b + .15, DOOR_Y + s * .5 - .05, 2.46), (a - .15, DOOR_Y + s * .5 + .05, 2.50), CABIN_LIGHT)
    finish(bm, "Lobby", root, bevel=.008)
    bm = bmesh.new()
    for s in (-1, 1):
        box(bm, (-W - .24, DOOR_Y + s * .68, 0), (-W + .10, DOOR_Y + s * .86, 2.52), COMP)
        box(bm, (-W + .095, DOOR_Y + s * .69, .1), (-W + .112, DOOR_Y + s * .705, 2.4), GOLD)
    box(bm, (-W - .24, DOOR_Y - .86, 2.36), (-W + .10, DOOR_Y + .86, 2.55), COMP)
    box(bm, (-W - .2, DOOR_Y - .68, 0), (-W + .05, DOOR_Y + .68, .015), GOLD)
    box(bm, (-W, DOOR_Y + .95, 1.15), (-W + .03, DOOR_Y + 1.02, 1.33), GLASS)
    finish(bm, "DoorFrame", root, bevel=.008)


def railing(bm, points):
    """Guard rail 1.1 m high through floor points: top bar, knee bar, toe plate, posts."""
    for p, q in zip(points, points[1:]):
        p, q = Vector(p), Vector(q)
        n = max(1, round((q - p).length / 1.3))
        up = Vector((0, 0, 1))
        beam(bm, p + up * 1.1, q + up * 1.1, .045, GOLD)
        beam(bm, p + up * .58, q + up * .58, .026, COMP)
        beam(bm, p + up * .06, q + up * .06, .02, COMP, None, .12)
        for i in range(n + 1):
            c = p.lerp(q, i / n)
            beam(bm, c, c + up * 1.1, .036, COMP)


def galleries(root):
    rails = {4.0: [[(-1.6, GAL), (-SIDE, GAL), (-SIDE, STAIR[0])], [(-3.4, STAIR[0]), (-3.4, END), (-W, END)],
                   [(-1.6, GAL), (-1.6, .2)], [(1.6, .2), (1.6, GAL), (3.45, GAL)], [(SIDE, GAL), (SIDE, END), (W, END)]],
             8.0: [[(-SIDE, GAL), (-SIDE, END), (-W, END)], [(-3.45, GAL), (SIDE, GAL), (SIDE, END), (W, END)]]}
    for k, z in enumerate(LEVELS):
        bm = bmesh.new()
        decks = [((-W, GAL), (W, BACK)), ((-W, END), (-SIDE, GAL)), ((SIDE, END), (W, GAL))]
        if k == 0:
            decks += [((-SIDE, END), (-3.4, STAIR[0])), ((-1.6, .2), (1.6, GAL))]
        for (x0, y0), (x1, y1) in decks:
            box(bm, (x0, y0, z - .05), (x1, y1, z), FLOOR)
            box(bm, (x0, y0, z - .16), (x1, y1, z - .05), COMP)
            for s in (y0 + .02, y1 - .02) if y0 != GAL else (y0 + .02,):       # edge beams
                box(bm, (x0, s - .05, z - .26), (x1, s + .05, z), HULL)
        for s in (-1, 1):
            box(bm, (s * SIDE - .05, END, z - .26), (s * SIDE + .05, GAL, z), HULL)
            box(bm, (s * 4.7, -1.8, z - .19), (s * 5.6, 1.0, z - .16), CABIN_LIGHT)
            box(bm, (s * .8, 1.95, z - .19), (s * 3.2, 2.35, z - .16), CABIN_LIGHT)
            for y in (END + .2, .9):       # brackets down to the walls
                beam(bm, (s * (SIDE + .05), y, z - .2), (s * (W - .05), y, z - 1.0), .09, COMP)
        finish(bm, f"Gallery_{k + 1}", root, bevel=.008)
        bm = bmesh.new()
        for line in rails[z]:
            railing(bm, [(x, y, z) for x, y in line])
        finish(bm, f"Railing_{k + 1}", root)
        for i, ((x0, y0), (x1, y1)) in enumerate(decks):
            solid(f"Collision_Gallery_{k + 1}{'abcde'[i]}", root, (x0, y0, z - .2), (x1, y1, z))
        i = 0
        for line in rails[z]:
            for p, q in zip(line, line[1:]):
                i += 1
                a, b = Vector((*p, z)), Vector((*q, z))
                pad = Vector((.03, .03, 0))
                solid(f"Collision_Railing_{k + 1}{i:02d}", root, Vector(map(min, a, b)) - pad, Vector(map(max, a, b)) + pad + Vector((0, 0, 1.12)))
    for k, (x, z0) in enumerate(((3.9, 0.0), (-3.9, 4.0))):        # one stair to each gallery
        bm = bmesh.new()
        y0, y1 = STAIR
        for i in range(1, 16):
            y = y0 + (y1 - y0) * (i - .5) / 16
            box(bm, (x - .38, y - .12, z0 + i * .25 - .04), (x + .38, y + .12, z0 + i * .25), COMP)
            box(bm, (x - .38, y - .125, z0 + i * .25 - .03), (x + .38, y - .105, z0 + i * .25 + .002), GOLD)
        a, b = Vector((0, y0 - .05, z0 + .05)), Vector((0, y1, z0 + 3.95))
        for s in (-1, 1):
            e = Vector((x + s * .41, 0, 0))
            beam(bm, a + e, b + e, .05, HULL, None, .22)
            up = Vector((0, 0, .95))
            beam(bm, a + e + up, b + e + up, .045, GOLD)
            for t in (.03, .35, .67, .97):
                c = (a + e).lerp(b + e, t)
                beam(bm, c, c + up, .034, COMP)
        finish(bm, f"Stair_{k + 1}", root)
        kit.convex(f"Collision_Stair_{k + 1}", root, [(x + s * .4, y, z) for s in (-1, 1) for y, z in ((y0 - .16, z0), (y1, z0 + 4), (y1, z0 + 3.8), (y0, z0))])


def blade(s, z):
    """One half of the holder, cut like the ship's hulls: flat toward the light, one curve outside."""
    pts = [Vector((s * .55, FRONT, z))]
    for i in range(13):
        a = math.pi / 2 * (1 - i / 12)
        pts.append(Vector((s * (.55 + 1.35 * math.cos(a) ** .8), FRONT + 1.6 * math.sin(a) ** .8, z)))
    return pts


def core(root):
    """Everything about the drive that stands still, then its moving parts."""
    bm = bmesh.new()
    for s, main in ((-1, COMP), (1, HULL)):
        zs = [.0, .55, .57, .63, .65, 2.98, 3.0, 3.03, 3.05, 6.98, 7.0, 7.03, 7.05, 11.0, 11.02, 11.08, 11.1, TOP]
        mats = [CHAR, GOLD, GOLD, GOLD, main, CHAR, CHAR, CHAR, main, CHAR, CHAR, CHAR, main, GOLD, GOLD, GOLD, CHAR]
        ring_loft(bm, [blade(s, z) for z in zs], mats)
    finish(bm, "CoreBlades", root, smooth_shade=True)
    bm = bmesh.new()
    for z in PLATES:                       # the ship's own field plates, seen on edge
        box(bm, (-.54, FRONT, z - .40), (.54, -1.18, z + .40), CHAR)
        for e in (-.34, .34):
            box(bm, (-.56, -1.24, z + e - .07), (.56, -1.10, z + e + .07), GOLD)
        box(bm, (-.40, -1.20, z - .16), (.40, -1.165, z + .16), COMP)
        for s in (-1, 1):                  # heavy mounts, like those outside
            box(bm, (s * 1.45, FRONT, z - .30), (s * 2.02, -2.05, z + .30), HULL)
    for s in (-1, 1):                      # guide rails for the yokes
        box(bm, (s * 2.28, FRONT, .3), (s * 2.40, FRONT + .30, 11.4), COMP)
        box(bm, (s * 2.25, FRONT + .30, .3), (s * 2.43, FRONT + .34, 11.4), GOLD)
    box(bm, (-1.95, FRONT, 0), (1.95, -.72, .30), CHAR)
    box(bm, (-.55, FRONT - .02, 0), (.55, FRONT + .02, TOP), CHAR)
    finish(bm, "CorePlates", root, bevel=.012)
    moving = {}
    bm = bmesh.new()
    box(bm, (-.15, -2.9, .35), (.15, -.90, TOP - .1), DRIVE)       # it stands proud of the blades, as it does outside
    moving["line"] = finish(bm, "Core_Line", root, (0, -2.9, 6))
    moving["cells"] = []
    for i, (a, b) in enumerate(((1.45, 4.55), (5.45, 8.55), (9.45, 11.5))):
        bm = bmesh.new()
        box(bm, (-.50, -2.8, a), (.50, -1.12, b), DRIVE)
        ob = finish(bm, f"Core_Cell_{i + 1:02d}", root, (0, -2.8, (a + b) / 2))
        ob.scale = (.28, 1, 1)
        moving["cells"].append(ob)
    moving["shutters"] = []
    for s, tag in ((-1, "R"), (1, "L")):
        bm = bmesh.new()
        for a, b in ((.32, .56), (1.44, 4.56), (5.44, 8.56), (9.44, 11.6)):
            box(bm, (s * .565, -1.76, a), (s * 1.11, -1.62, b), STONE if b - a > 1 else COMP)
            if b - a > 1:
                box(bm, (s * .57, -1.625, a + .1), (s * .60, -1.61, b - .1), GOLD)
        moving["shutters"].append((finish(bm, f"Core_Shutter_{tag}", root, (s * .84, -1.69, 6)), s))
    moving["yokes"] = []
    for i, z in enumerate(YOKES):
        bm = bmesh.new()
        box(bm, (-2.16, -.80, z - .11), (2.16, -.62, z + .11), GOLD)
        box(bm, (-1.5, -.64, z - .06), (1.5, -.60, z + .06), COMP)
        for s in (-1, 1):
            box(bm, (s * 2.02, -2.66, z - .11), (s * 2.18, -.70, z + .11), GOLD)
            box(bm, (s * 1.98, -2.98, z - .20), (s * 2.26, -2.60, z + .20), COMP)
            for x, y in ((.95, -1.40), (1.55, -1.72)):             # pads that hold the field between the blades
                box(bm, (s * x - .10, y, z - .08), (s * x + .10, -.78, z + .08), CHAR)
            box(bm, (s * 1.80, -2.3, z - .08), (s * 2.04, -1.7, z + .08), CHAR)
        moving["yokes"].append(finish(bm, f"Core_Yoke_{i + 1:02d}", root, (0, -1.7, z), bevel=.012))
    moving["bobs"] = []
    for s, tag in ((-1, "R"), (1, "L")):   # counterweights: when the yokes rise, they sink
        bm = bmesh.new()
        lathe(bm, (s * 2.68, -2.55, 6.9), (s * 2.68, -2.55, 5.4), [(0, .02, GOLD), (.05, .08, GOLD), (.12, .15, HULL), (.75, .15, GOLD), (.85, .14, GOLD), (1.4, .012, GOLD)], None, 20)
        beam(bm, (s * 2.68, -2.55, 6.8), (s * 2.68, -2.55, 9.4), .014, GOLD)
        moving["bobs"].append(finish(bm, f"Core_Counterweight_{tag}", root, (s * 2.68, -2.55, 6), smooth_shade=True))
    bm = bmesh.new()
    for s in (-1, 1):
        box(bm, (s * 2.50, -2.72, 9.3), (s * 2.86, FRONT, 9.7), COMP)
        lathe(bm, (s * 2.68, -2.55, 9.1), (s * 2.68, -2.55, 9.4), [(0, .05, GOLD), (.1, .08, COMP), (.3, .08, COMP)], None, 16)
    finish(bm, "CounterweightMounts", root, bevel=.008)
    return moving


def services(root):
    """Coolant, heat and power, each with somewhere to go."""
    def flange(bm, p, d, r):
        p, d = Vector(p), Vector(d)
        lathe(bm, p - d * .05, p + d * .05, [(0, r * 1.35, GOLD), (.03, r * 1.35, COMP), (.07, r * 1.35, GOLD), (.10, r * 1.35, GOLD)], None, 20)

    bm = bmesh.new()
    for s in (-1, 1):
        for z in PLATES:                   # cold in below, hot out above, at every plate
            for dz, r, mat in ((-.16, .07, HULL), (.16, .09, CHAR)):
                tube(bm, (s * 1.95, -2.52, z + dz), (s * 5.25, -2.52, z + dz), r, r, mat, None, 14)
                flange(bm, (s * 3.6, -2.52, z + dz), (1, 0, 0), r)
        for x, r, mat in ((5.05, .13, HULL), (5.48, .17, CHAR)):   # the two risers in each corner
            tube(bm, (s * x, -2.52, 0), (s * x, -2.52, 9.6), r, r, mat, None, 18)
            for z in (.35, 2.6, 6.6, 9.6):
                flange(bm, (s * x, -2.52, z), (0, 0, 1), r)
            for z in (3.1, 7.1):
                box(bm, (s * x - r - .04, -2.6, z - .05), (s * x + r + .04, FRONT, z + .05), COMP)
        box(bm, (s * 4.75, -2.80, 0), (s * 5.80, -1.62, .22), COMP)            # pump
        lathe(bm, (s * 5.27, -2.0, .22), (s * 5.27, -2.0, 1.4), [(0, .30, HULL), (.55, .30, GOLD), (.60, .30, COMP), (.95, .24, COMP), (1.05, .12, GOLD), (1.10, .06, GOLD)], None, 24)
        tube(bm, (s * 5.27, -2.0, .45), (s * 5.27, -2.52, .45), .10, .10, HULL, None, 14)
    for x in (4.55, 5.25):                 # through the outer wall, on their way to the port radiator
        tube(bm, (x, 2.5, 2.9), (x, BACK, 2.9), .19, .19, CHAR if x > 5 else HULL, None, 20)
        lathe(bm, (x, 2.86, 2.9), (x, BACK, 2.9), [(0, .30, COMP), (.06, .32, GOLD), (.10, .32, COMP), (.14, .34, COMP)], None, 24)
        tube(bm, (x, 2.5, 3.08), (x, 2.5, 1.95), .19, .19, CHAR if x > 5 else HULL, None, 20)
    lathe(bm, (4.9, 2.42, 0), (4.9, 2.42, 2), [(0, .50, COMP), (.12, .50, HULL), (.30, .47, HULL), (1.75, .47, GOLD), (1.80, .47, COMP), (1.95, .40, COMP), (2.0, .2, COMP)], None, 28)
    for k in range(8):                     # heat exchanger: a banded drum, not a panel
        lathe(bm, (4.9, 2.42, .42 + k * .16), (4.9, 2.42, .50 + k * .16), [(0, .49, COMP), (.02, .53, COMP), (.04, .53, COMP), (.06, .49, COMP)], None, 28)
    finish(bm, "Coolant", root, smooth_shade=True)
    bm = bmesh.new()
    for k in range(3):                     # power: three gold bars from the head of the drive to the switch cabinets
        x, y, z = -1.2 - .0 * k, -2.0 + k * .32, 11.32
        box(bm, (-5.35 - k * .0, y - .05, z - .09), (x, y + .05, z + .09), GOLD)
        box(bm, (-5.45, y - .05, 10.35), (-5.35, y + .05, z + .09), GOLD)
        for xx in (-2.0, -3.4, -4.8):
            box(bm, (xx - .07, y - .10, z - .14), (xx + .07, y + .10, TOP - .02), CHAR)
    for k in range(3):
        y = -1.95 + k * .80
        box(bm, (-W + .02, y - .36, 8.0), (-5.15, y + .36, 10.35), HULL)
        box(bm, (-5.16, y - .31, 8.12), (-5.13, y + .31, 9.45), COMP)
        box(bm, (-5.14, y - .22, 9.60), (-5.12, y + .22, 9.95), GLASS)
        for j in range(3):
            box(bm, (-5.125, y - .16, 9.67 + j * .08), (-5.115, y - .16 + .10 * (1 + (j + k) % 3), 9.69 + j * .08), DRIVE)
        box(bm, (-5.13, y + .20, 8.6), (-5.09, y + .24, 9.0), GOLD)
    finish(bm, "Power", root, bevel=.008)
    solid("Collision_Switchgear", root, (-W, -2.31, 8), (-5.1, .02, 10.4))
    solid("Collision_Exchanger", root, (4.37, 1.9, 0), (5.45, BACK, 3.1))
    for s, n in ((-1, "R"), (1, "L")):
        solid(f"Collision_Pump_{n}", root, (s * 4.75, FRONT, 0), (s * 5.80, -1.62, 1.35))


def stations(root):
    bm = bmesh.new()                       # drive station on the middle level, facing the light
    prof = [(.24, 4.0), (.24, 4.92), (.30, 5.02), (.82, 4.90), (.84, 4.82), (.62, 4.76), (.52, 4.0)]
    ring_loft(bm, [[Vector((x, y, z)) for y, z in prof] for x in (-1.45, 1.45)], [HULL])
    slope = Matrix.Translation((0, .57, 4.965)) @ Matrix.Rotation(math.radians(-13), 4, "X")
    for k, x in enumerate((-.95, 0, .95)):
        box(bm, (x - .40, -.19, -.004), (x + .40, .12, .006), GLASS, slope)
        for j in range(5):
            if k == 1:                     # the yokes as marks on one line
                box(bm, (-.006, -.17, .005), (.006, .10, .0075), DRIVE, slope)
                box(bm, (-.16, -.15 + j * .055, .005), (.16, -.142 + j * .055, .0078), DRIVE, slope)
            else:                          # the same reading twice, as the Order does everything
                box(bm, (x - .34, -.15 + j * .05, .005), (x - .34 + .16 * (1 + ((j * 3 + 1) % 4)), -.143 + j * .05, .0075), DRIVE, slope)
        for j in range(4):
            tube(bm, slope @ Vector((x - .18 + j * .12, .185, -.01)), slope @ Vector((x - .18 + j * .12, .185, .018)), .022, .020, GOLD if j == 0 else STONE, None, 16)
    beam(bm, (-1.4, .92, 4.80), (1.4, .92, 4.80), .034, GOLD)
    for x in (-1.35, 0, 1.35):
        beam(bm, (x, .92, 4.80), (x, .80, 4.84), .028, GOLD)
    finish(bm, "DriveStation", root, bevel=.008)
    solid("Collision_DriveStation", root, (-1.6, .2, 4), (1.6, .84, 5.02))
    empty("Stand_01", root, .3, (-.95, 1.12, 4))
    empty("Stand_02", root, .3, (.95, 1.12, 4))
    empty("Interact_03", root, .2, (0, .57, 5.0))
    levers = []
    bm = bmesh.new()
    for x in (-1.5, 1.5):                  # hand shutdown: two levers too far apart for one person
        lathe(bm, (x, .35, 0), (x, .35, 1), [(0, .26, COMP), (.05, .26, GOLD), (.07, .15, COMP), (.80, .12, COMP), (.84, .12, COMP)], None, 24)
        for s in (-1, 1):
            box(bm, (x + s * .055, .17, .80), (x + s * .12, .53, 1.06), HULL)
        box(bm, (x - .15, .56, .86), (x + .15, .60, 1.02), RED_OFF)
        box(bm, (x - .055, .20, .80), (x + .055, .50, .86), CHAR)
    finish(bm, "ShutdownPedestals", root, bevel=.008)
    for i, x in enumerate((-1.5, 1.5)):
        bm = bmesh.new()
        tube(bm, (x - .13, .35, .98), (x + .13, .35, .98), .045, .045, GOLD, None, 16)
        beam(bm, (x, .35, .98), (x, .35, 1.42), .045, COMP)
        tube(bm, (x - .15, .35, 1.44), (x + .15, .35, 1.44), .028, .028, GOLD, None, 14)
        levers.append(finish(bm, f"Shutdown_Lever_{i + 1:02d}", root, (x, .35, .98)))
        empty(f"Interact_{i + 1:02d}", root, .2, (x, .35, 1.4))
        solid(f"Collision_Lever_{i + 1}", root, (x - .22, .12, 0), (x + .22, .62, 1.1))
    return levers


def workshop(root):
    bm = bmesh.new()                       # bench and tool wall under the first gallery
    box(bm, (-5.2, 2.25, .84), (-2.2, BACK, .92), STONE)
    box(bm, (-5.2, 2.24, .80), (-2.2, 2.29, .84), GOLD)
    for x in (-5.1, -3.7, -2.3):
        box(bm, (x - .05, 2.35, 0), (x + .05, BACK, .84), COMP)
    for k in range(3):
        box(bm, (-3.6, 2.36, .12 + k * .22), (-2.4, 2.9, .31 + k * .22), HULL)
        box(bm, (-3.12, 2.335, .20 + k * .22), (-2.88, 2.365, .225 + k * .22), GOLD)
    box(bm, (-5.2, BACK - .06, 1.25), (-2.2, BACK, 2.55), COMP)
    for k in range(9):                     # hand tools in order of size
        x, l = -4.95 + k * .31, .22 + .055 * k
        beam(bm, (x, BACK - .09, 2.40 - l), (x, BACK - .09, 2.40), .035, HULL if k % 3 else GOLD)
        box(bm, (x - .055 - .003 * k, BACK - .115, 2.38), (x + .055 + .003 * k, BACK - .06, 2.44), CHAR)
        box(bm, (x - .04, BACK - .115, 2.40 - l - .05), (x + .04, BACK - .06, 2.42 - l), HULL if k % 3 else GOLD)
    box(bm, (-4.85, 2.45, .92), (-4.55, 2.75, 1.0), COMP)          # vise with a yoke pad in it
    for y in (2.47, 2.66):
        box(bm, (-4.80, y, 1.0), (-4.60, y + .07, 1.15), HULL)
    box(bm, (-4.78, 2.54, 1.04), (-4.62, 2.66, 1.24), CHAR)
    box(bm, (-3.4, 2.42, .92), (-2.9, 2.78, .945), GLASS)
    for j in range(4):
        box(bm, (-3.34, 2.48 + j * .07, .945), (-3.34 + .1 * (1 + j), 2.49 + j * .07, .948), DRIVE)
    box(bm, (-5.0, 2.55, 2.62), (-2.4, 2.70, 2.66), CABIN_LIGHT)
    box(bm, (-5.05, 2.50, 2.66), (-2.35, BACK, 2.72), COMP)
    finish(bm, "Workbench", root, bevel=.006)
    bm = bmesh.new()                       # spares: one whole yoke on the wall, coil bars and pads on the rack
    box(bm, (-.9, BACK - .20, 2.45), (3.4, BACK - .06, 2.67), GOLD)
    for s, x in ((-1, -.9), (1, 3.4)):
        box(bm, (x - .08, BACK - .20, .95), (x + .08, BACK - .06, 2.67), GOLD)
        box(bm, (x - .16, BACK - .22, .65), (x + .16, BACK - .05, 1.0), COMP)
    for x in (-.2, 2.7):
        box(bm, (x - .05, BACK - .26, 2.34), (x + .05, BACK, 2.45), CHAR)
    for z in (.10, .75, 1.40):
        box(bm, (-.4, 2.45, z), (2.9, BACK - .05, z + .05), COMP)
    for x in (-.4, 1.25, 2.9):
        box(bm, (x - .035, 2.45, 0), (x + .035, 2.52, 1.85), COMP)
    for k in range(5):
        box(bm, (-.25, 2.50 + k * .085, .15), (1.10, 2.56 + k * .085, .29), GOLD)
        box(bm, (1.45 + k * .28, 2.55, .15), (1.66 + k * .28, 2.8, .33), CHAR)
    for k in range(4):
        box(bm, (-.25 + k * .36, 2.52, .80), (.05 + k * .36, 2.88, 1.10), HULL)
        box(bm, (-.13 + k * .36, 2.505, .93), (-.07 + k * .36, 2.525, .97), GOLD)
        lathe(bm, (1.55 + k * .32, 2.7, .80), (1.55 + k * .32, 2.7, 1.2), [(0, .12, HULL), (.24, .12, GOLD), (.28, .06, COMP), (.36, .06, COMP)], None, 16)
        lathe(bm, (-.05 + k * .42, 2.7, 1.45), (-.05 + k * .42, 2.7, 1.8), [(0, .15, CHAR), (.05, .15, GOLD), (.07, .10, HULL), (.24, .10, GOLD), (.26, .15, CHAR), (.30, .15, CHAR)], None, 16)
    finish(bm, "Spares", root, bevel=.006)
    solid("Collision_Workbench", root, (-5.2, 2.25, 0), (-2.2, BACK, .92))
    solid("Collision_Spares", root, (-1.06, 2.45, 0), (3.56, BACK, 1.85))
    bm = bmesh.new()                       # upper levels: record of every reading, lockers, a bench
    for z in LEVELS:
        for x in (-5.0, 2.0) if z < 5 else (-3.3, .3, 3.9):
            for k in range(4):
                a = x + k * .48
                box(bm, (a, BACK - .42, z), (a + .44, BACK - .02, z + 2.0), HULL if k % 2 else COMP)
                box(bm, (a + .36, BACK - .45, z + .95), (a + .39, BACK - .41, z + 1.15), GOLD)
    box(bm, (-1.5, BACK - .42, 4.42), (1.5, BACK, 4.47), STONE)
    for x in (-1.35, 0, 1.35):
        box(bm, (x - .04, BACK - .36, 4), (x + .04, BACK, 4.42), COMP)
    for k in range(26):                    # the drive's record: one slate for every month it has run
        x = -1.44 + k * .113
        box(bm, (x - .035, BACK - .16, 5.40), (x + .035, BACK, 6.02 + (.12 if k % 6 == 0 else 0)), HULL if k < 19 else CHAR)
    box(bm, (-1.55, BACK - .19, 5.34), (1.55, BACK, 5.40), COMP)
    finish(bm, "Lockers", root, bevel=.006)
    for z, spans in ((4, ((-5.0, -3.1), (2.0, 3.9))), (8, ((-3.3, -1.4), (.3, 2.2), (3.9, 5.8)))):
        for i, (a, b) in enumerate(spans):
            solid(f"Collision_Lockers_{int(z / 4)}{i + 1}", root, (a, BACK - .42, z), (b, BACK, z + 2))
    solid("Collision_Bench", root, (-1.5, BACK - .42, 4), (1.5, BACK, 4.47))
    empty("Interact_04", root, .2, (-3.7, 2.5, 1.0))
    empty("Interact_05", root, .2, (0, 2.85, 5.7))


def warning_lamps(root):
    """Dark red housings; the lit bar inside each is smaller than its housing until the warning swells it."""
    bm = bmesh.new()
    lamps = []
    spots = [(s * 3.4, FRONT + .10, z) for s in (-1, 1) for z in (3.0, 7.0, 10.4)]
    for i, (x, y, z) in enumerate(spots):
        box(bm, (x - .16, y - .10, z - .34), (x + .16, y - .02, z + .34), COMP)
        box(bm, (x - .09, y - .03, z - .27), (x + .09, y + .05, z + .27), RED_OFF)
        b2 = bmesh.new()
        box(b2, (x - .10, y - .02, z - .29), (x + .10, y + .07, z + .29), RED)
        ob = finish(b2, f"Warning_Lamp_{i + 1:02d}", root, (x, y, z))
        ob.scale = (.6, .5, .6)
        lamps.append(ob)
    finish(bm, "WarningHousings", root, bevel=.008)
    return lamps


def door(root):
    leaves = []
    for s, tag in ((-1, "R"), (1, "L")):
        bm = bmesh.new()
        a, b = sorted((DOOR_Y + s * .005, DOOR_Y + s * .72))
        box(bm, (-W - .15, a, .012), (-W - .07, b, 2.38), STONE)
        box(bm, (-W - .06, DOOR_Y + s * .12 - .012, .95), (-W - .02, DOOR_Y + s * .12 + .012, 1.45), GOLD)
        ob = finish(bm, f"Door_{tag}", root, (-W - .11, DOOR_Y + s * .36, 1.2), bevel=.006)
        solid(f"Collision_Door_{tag}", ob, (-.04, -.36, -1.19), (.04, .36, 1.18))
        leaves.append((ob, s))
    return leaves


def collisions(root):
    solid("Collision_Floor", root, (-W - 1.6, FRONT, -.2), (W, BACK, 0))
    solid("Collision_Core", root, (-2.45, FRONT, 0), (2.45, -.58, TOP))
    solid("Collision_FrontWall", root, (-W, FRONT - .25, 0), (W, FRONT + .05, TOP))
    solid("Collision_BackWall", root, (-W, BACK - .02, 0), (W, BACK + .25, TOP))
    solid("Collision_LeftWall", root, (W - .05, FRONT, 0), (W + .2, BACK, TOP))
    solid("Collision_RightWall_a", root, (-W - .2, FRONT, 0), (-W + .05, DOOR_Y - .70, TOP))
    solid("Collision_RightWall_b", root, (-W - .2, DOOR_Y + .70, 0), (-W + .05, BACK, TOP))
    solid("Collision_RightWall_c", root, (-W - .2, DOOR_Y - .70, 2.38), (-W + .05, DOOR_Y + .70, TOP))
    solid("Collision_Ceiling", root, (-W, FRONT, TOP), (W, BACK, TOP + .2))
    solid("Collision_LobbyEnd", root, (-W - 1.75, DOOR_Y - 1.0, 0), (-W - 1.58, DOOR_Y + 1.0, 2.5))
    for s, n in ((-1, "a"), (1, "b")):
        solid(f"Collision_LobbyWall_{n}", root, (-W - 1.6, DOOR_Y + s * .98, 0), (-W - .2, DOOR_Y + s * 1.15, 2.5))
    e = empty("Entry_01", root, .5, (-W - .9, DOOR_Y, 0))
    e.rotation_euler = (0, 0, math.pi / 2)


def animate(m, levers, lamps, leaves):
    end = 181
    n = len(m["yokes"])

    def wave(f, i, a=.5):
        p = TAU * i / n * .75
        return a * (math.sin(TAU * (f - 1) / (end - 1) + p) - math.sin(p))

    for i, ob in enumerate(m["yokes"]):
        r = ob.location.copy()
        up = lambda dz: {"location": r + Vector((0, 0, dz))}
        target = (3.0, 5.0, 7.0, 9.0)[i] - r.z
        kit.clip(ob, "Core_Idle", end, lambda f: up(wave(f, i)), 6)
        kit.clip(ob, "Core_Charge", 151, lambda f: up(target * smooth(10 + i * 8, 80 + i * 8, f)), 4)
        kit.clip(ob, "Core_Shutdown", 121, lambda f: up((.72 + i * .46 - r.z) * smooth(20 + i * 4, 90 + i * 4, f)), 4)
        kit.clip(ob, "Core_Breach_Warning", 121, lambda f: up(.16 * (1 if i % 2 else -1) * (smooth(1, 9, f) - smooth(9, 21, f) + smooth(61, 69, f) - smooth(69, 81, f)) * (1 + .5 * i)), 2)
    for ob in m["bobs"]:
        r = ob.location.copy()
        down = lambda dz: {"location": r + Vector((0, 0, dz))}
        kit.clip(ob, "Core_Idle", end, lambda f: down(-sum(wave(f, i) for i in range(n)) * .45), 6)
        kit.clip(ob, "Core_Charge", 151, lambda f: down(-1.6 * smooth(10, 104, f)), 5)
        kit.clip(ob, "Core_Shutdown", 121, lambda f: down(1.9 * smooth(20, 102, f)), 5)
    for i, ob in enumerate(m["cells"]):
        s = ob.scale.copy()
        kit.clip(ob, "Core_Idle", end, lambda f: {"scale": (s.x + .10 * (1 - math.cos(TAU * 2 * (f - 1) / (end - 1) - 0)) * (.6 + .4 * i / 2), s.y, 1)}, 6)
        kit.clip(ob, "Core_Charge", 151, lambda f: {"scale": (s.x + .70 * smooth(30 + i * 30, 75 + i * 30, f), s.y, 1)}, 4)
        kit.clip(ob, "Core_Shutdown", 121, lambda f: {"scale": (s.x + (.02 - s.x) * smooth(5 + (2 - i) * 12, 40 + (2 - i) * 12, f), 1 - .5 * smooth(40, 78, f), 1)}, 4)
        kit.clip(ob, "Core_Breach_Warning", 121, lambda f: {"scale": (s.x + .62 * abs(math.sin(TAU * (f - 1) / 60)) ** 1.5 * (.7 + .15 * i), s.y, 1)}, 3)
    kit.clip(m["line"], "Core_Shutdown", 121, lambda f: {"scale": (1 - .95 * smooth(30, 80, f), 1 - .5 * smooth(35, 80, f), 1)}, 4)      # it draws back, then
    kit.clip(m["line"], "Core_Breach_Warning", 121, lambda f: {"scale": (1 - .45 * abs(math.sin(TAU * (f - 1) / 60)), 1, 1)}, 3)
    for ob, s in m["shutters"]:
        r = ob.location.copy()
        shut = lambda k: {"location": r + Vector((-s * .562 * k, 0, 0))}
        kit.clip(ob, "Core_Shutdown", 121, lambda f: shut(smooth(80, 120, f)), 4)
    for ob in levers:
        kit.clip(ob, "Core_Shutdown", 121, lambda f: {"rotation_euler": (math.radians(62) * smooth(1, 18, f), 0, 0)}, 3)
    for i, ob in enumerate(lamps):
        s = ob.scale.copy()
        kit.clip(ob, "Core_Breach_Warning", 121, lambda f: {"scale": Vector(s).lerp(Vector((1.12, 1.25, 1.06)), .5 - .5 * math.cos(TAU * (f - 1) / 60))}, 3)
    for ob, s in leaves:
        r = ob.location.copy()
        kit.clip(ob, "Door_Open", 41, lambda f: {"location": r + Vector((0, s * .70 * smooth(1, 41, f), 0))}, 2)


def place_in_ship(root, x, y, z):
    """Ship_Origin: parent the ship to it and the room sits where it belongs."""
    inside = Matrix(((0, 1, 0, x), (0, 0, -1, y), (-1, 0, 0, z), (0, 0, 0, 1))).inverted()
    ob = empty("Ship_Origin", root, 1, inside.translation)
    ob.rotation_euler = inside.to_euler()


def build(root):
    shell(root)
    galleries(root)
    moving = core(root)
    services(root)
    levers = stations(root)
    workshop(root)
    lamps = warning_lamps(root)
    leaves = door(root)
    collisions(root)
    place_in_ship(root, 5.5, 52, -1.85)
    for ob in [o for o in root.children_recursive if o.type == "MESH"]:
        kit.unwrap(ob)
    animate(moving, levers, lamps, leaves)
    return moving


def tend(x=.18, y=-.42, z=.93):
    """Standing at a slope of controls, both hands on it."""
    p = crew.stand(0, 0)
    for tag, sx in (("L", 1), ("R", -1)):
        up, fore = crew.reach(sx, (sx * x, y, z), (sx * .7, .5, -.4))
        p["aims"] = {**p.get("aims", {}), f"upper_arm_{tag}": up, f"forearm_{tag}": fore, f"hand_{tag}": (Vector((-sx * .1, -1, -.15)), Vector((0, .2, -1)))}
        p["turns"][f"fingers_{tag}"] = []
    return p


def main():
    root = empty("StillReckoningEngineRoom", None, 1)
    build(root)
    kit.export(root, "still_reckoning_engine_room.glb", 181)
    print("BUILD engine room triangles", kit.triangles(root.children_recursive))
    cam = kit.space_scene(suns=False)
    cam.data.clip_start = .05
    warm, ivory = (1, .86, .68), (1, .82, .55)
    for z in (2.2, 6.3, 10.2):             # the light of the drive on the room, and lamps under each gallery
        crew.area((0, -.45, z), 260, 1.6, ivory, (0, 4, z))
        for s in (-1, 1):
            crew.area((s * .75, -.3, z), 90, 1.0, ivory, (s * 5, -.5, z - .4))
    for z in (3.75, 7.75, TOP - .1):
        for s in (-1, 1):
            crew.area((s * 5.1, -.4, z), 45, 1.0, warm, (s * 5.1, -.4, 0))
            crew.area((s * 2.2, 2.1, z), 45, 1.0, warm, (s * 2.2, 2.1, 0))
    for s in (-1, 1):
        crew.area((s * 3.5, .4, TOP - .2), 220, 1.6, warm, (s * 2.6, -1.2, 0))
    crew.area((0, 1.1, TOP - .3), 300, 2.0, warm, (0, -2, 4))
    crew.area((-W - .9, DOOR_Y, 2.4), 25, .8, warm, (-W - .9, DOOR_Y, 0))
    kit.show()
    kit.aim(cam, 200, 20, 12, (0, 0, 4))
    kit.save_blend("still_reckoning_engine_room.blend")
    people = []
    for pose, at, turn in ((tend(), (-.95, 1.12, 4), 0), (crew.stand(0, 10), (2.45, 1.05, 0), -50), (crew.stand(0, -5), (-4.9, .9, 8), 40), (crew.stand(0, 0), (-3.6, 1.55, 0), 180)):
        rig = crew.make_oshene()
        rig.show()
        rig.pose(0, **pose)
        rig.arm.location, rig.arm.rotation_euler = at, (0, 0, math.radians(turn))
        people.append(rig)
    bpy.context.view_layer.update()
    if "check" in kit.ARGS:
        bridge.check(root, people)
    shots = {"62_engine_room": (("Core_Idle",), 40, (4.25, 1.25, 7.1), (-1.3, -1.85, 4.2), 13),
             "63_engine_core": (("Core_Charge",), 151, (3.6, 2.35, 5.95), (-.15, -1.7, 6.0), 17),
             "test_low": (("Core_Charge",), 100, (-2.6, 2.5, 1.7), (.6, -1.9, 3.3), 15),
             "test_shut": (("Core_Shutdown",), 121, (3.0, 2.3, 5.9), (-.1, -1.6, 5.6), 16),
             "test_warn": (("Core_Breach_Warning",), 31, (3.0, 2.3, 5.9), (-.1, -1.6, 5.6), 16),
             "test_top": (("Core_Idle",), 1, (5.6, -1.9, 9.8), (-4, .6, 8.6), 15)}
    for name, (clips, frame, at, to, lens) in shots.items():
        if (set(kit.VIEWS) - {"check"} and name not in kit.VIEWS) or (name.startswith("test") and name not in kit.VIEWS):
            continue
        kit.show(*clips)
        kit.scene.frame_set(frame)
        cam.location, cam.data.lens = at, lens
        cam.rotation_euler = (Vector(to) - Vector(at)).to_track_quat("-Z", "Y").to_euler()
        kit.shoot(name)
    print("BUILD OK")


if __name__ == "__main__":
    main()
