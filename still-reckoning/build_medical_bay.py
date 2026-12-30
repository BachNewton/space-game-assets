"""The medical bay of Still Reckoning: one quiet room, one treatment bed, three beds to rest in and a room that closes.

The Order holds that a hurt person is first listened to and then measured. So every bed has a seat beside it near the
pillow, the light comes from above and behind, instruments stay out of sight until they are needed, and
the window and the light panel between the beds have moss growing on the sill, kept by the physicians, who are also the gardeners.

Run: python ../tools/run_blender.py build_medical_bay.py [draft] [none | check | render names]
Writes still_reckoning_medical_bay.blend, still_reckoning_medical_bay.glb, renders/64_medical_bay and 65_medical_bed.
Meters, origin on the floor at the center, forward (toward the outer wall) -Y, up +Z.
In the ship: this origin is at (-5.0, -5.6, 0.9), on the deck below the crew airlock; axes as on the bridge.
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
from build_bridge import CLEAR, FLOOR, SOFT, STONE
from build_engine_room import place_in_ship, tend
from build_ship import CABIN_LIGHT, CHAR, COMP, DRIVE, GLASS, GOLD, HULL, MATS, beam, box, empty, finish, lathe, ring_loft, smooth, solid, tube

MATS += [kit.material("Linen", (.60, .57, .52), 0, .85), kit.material("Moss", (.10, .17, .06), 0, .95)]
LINEN, MOSS = len(MATS) - 2, len(MATS) - 1
W, FRONT, BACK, TOP = 6.0, -2.4, 2.4, 3.1
PART = -2.55                               # partition of the closed room
DOOR_Y = 1.65                              # corridor door, in the end wall: the other long side is the drive channel
CLOSED_Y, CLOSED_X = .80, -3.35            # wall of the closed room along the passage, and its door
WINDOWS = (2.65, 4.29)                     # niches between the beds: the first is a window, the same as on the hull.
                                           # The airlock door slides outside the second, so that one is a light panel
BEDS = ((1.85, .86, 2.25), (3.45, .86, 2.25), (5.25, 1.10, 2.45))     # x, width, length; the last one is for visitors
TREAT = -.55
SILL, HEAD_H = 1.30, 2.20


def shell(root):
    bm = bmesh.new()
    box(bm, (-W, FRONT, -.15), (W, BACK, 0), FLOOR)
    for x in (-2.55, 1.05):
        box(bm, (x - .006, FRONT, 0), (x + .006, BACK, .003), CHAR)
    box(bm, (-W, DOOR_Y - .02, 0), (-1.6, DOOR_Y + .02, .005), GOLD)
    finish(bm, "Floor", root)
    bm = bmesh.new()
    xs = [-W, WINDOWS[0] - .25, WINDOWS[0] + .25, WINDOWS[1] - .25, WINDOWS[1] + .25, W]
    for i, (a, b) in enumerate(zip(xs, xs[1:])):                    # outer wall with two deep windows
        for lo, hi in ((0, SILL), (HEAD_H, TOP)) if i % 2 else ((0, TOP),):
            box(bm, (a, FRONT - .25, lo), (b, FRONT, hi), HULL)
    box(bm, (-W, BACK, 0), (W, BACK + .2, TOP), HULL)
    box(bm, (W, FRONT, 0), (W + .2, BACK, TOP), HULL)
    box(bm, (W - .03, -1.5, .35), (W, 1.5, 2.6), STONE)
    box(bm, (W - .037, -.004, .35), (W - .025, .004, 2.6), GOLD)
    for a, b, lo in ((FRONT, DOOR_Y - .65, 0), (DOOR_Y + .65, BACK, 0), (DOOR_Y - .65, DOOR_Y + .65, 2.40)):
        box(bm, (-W - .2, a, lo), (-W, b, TOP), HULL)
    for x in (-4.3, .95, 5.9):
        box(bm, (x - .05, BACK - .08, 0), (x + .05, BACK, TOP), COMP)
    for x in (-5.9, -2.6, 1.05, 5.9):
        box(bm, (x - .05, FRONT, 0), (x + .05, FRONT + .08, TOP), COMP)
    box(bm, (-W, FRONT, .0), (W, FRONT + .02, .12), COMP)
    finish(bm, "Walls", root, bevel=.012)
    bm = bmesh.new()
    for x in WINDOWS:
        deep = FRONT - (.90 if x == WINDOWS[0] else .24)
        for s in (-1, 1):
            box(bm, (x + s * .25, deep, SILL - .07), (x + s * .32, FRONT + .05, HEAD_H + .07), COMP)
            box(bm, (x + s * .254, FRONT + .01, SILL), (x + s * .27, FRONT + .056, HEAD_H), GOLD)
        box(bm, (x - .25, deep, HEAD_H), (x + .25, FRONT + .05, HEAD_H + .07), COMP)
        box(bm, (x - .32, deep, SILL - .07), (x + .32, FRONT + .16, SILL), COMP)
    finish(bm, "WindowFrames", root, bevel=.008)
    bm = bmesh.new()
    for x in WINDOWS:                      # sill trays
        box(bm, (x - .22, FRONT - .16, SILL), (x + .22, FRONT + .12, SILL + .06), STONE)
        for k in range(14):
            a = k * 2.4
            r = .045 + .018 * ((k * 5) % 3)
            c = Vector((x - .17 + .34 * ((k * 5) % 14) / 13, FRONT - .10 + .16 * ((k * 3) % 5) / 4, SILL + .055))
            lathe(bm, c, c + Vector((0, 0, 1)), [(0, r, MOSS), (r * .45, r * .86, MOSS), (r * .8, r * .4, MOSS)], None, 8)
    finish(bm, "SillMoss", root, smooth_shade=True)
    bm = bmesh.new()
    x = WINDOWS[0]
    box(bm, (x - .25, FRONT - .86, SILL), (x + .25, FRONT - .83, HEAD_H), CLEAR)
    finish(bm, "WindowGlass", root)
    bm = bmesh.new()
    x = WINDOWS[1]
    box(bm, (x - .25, FRONT - .23, SILL), (x + .25, FRONT - .20, HEAD_H), SOFT)
    finish(bm, "LightPanel", root)
    bm = bmesh.new()
    box(bm, (-W, FRONT - .25, TOP), (W, BACK + .2, TOP + .2), COMP)
    for x0, x1 in ((-5.4, -3.2), (1.5, 5.6)):
        box(bm, (x0, -1.0, TOP - .05), (x1, -.35, TOP - .01), SOFT)
        box(bm, (x0, 1.2, TOP - .05), (x1, 1.75, TOP - .01), SOFT)
    lathe(bm, (TREAT, -.6, TOP - .10), (TREAT, -.6, TOP), [(0, .95, COMP), (.02, .95, GOLD), (.03, .90, SOFT), (.03, .55, COMP), (.02, .52, COMP)], None, 40)
    for x in (-2.55, 1.05):
        box(bm, (x - .09, FRONT, TOP - .14), (x + .09, BACK, TOP), HULL)
    finish(bm, "Ceiling", root, bevel=.008)
    bm = bmesh.new()                       # corridor beyond the door
    a, b, y0, y1 = -W - .2, -W - 1.6, DOOR_Y - .95, BACK
    box(bm, (b, y0, -.15), (a, y1, 0), FLOOR)
    box(bm, (b, y0, 2.5), (a, y1, 2.65), COMP)
    box(bm, (b - .15, y0, 0), (b, y1, 2.5), HULL)
    box(bm, (b, DOOR_Y - .5, .3), (b + .04, DOOR_Y + .5, 2.2), STONE)
    for e, f in ((y0 - .15, y0), (y1, y1 + .15)):
        box(bm, (b, e, 0), (a, f, 2.5), HULL)
    for s in (-1, 1):
        box(bm, (b + .15, DOOR_Y + s * .42 - .05, 2.46), (a - .15, DOOR_Y + s * .42 + .05, 2.50), CABIN_LIGHT)
        box(bm, (-W - .24, DOOR_Y + s * .60, 0), (-W + .10, DOOR_Y + s * .74, 2.52), COMP)
        box(bm, (-W + .095, DOOR_Y + s * .61, .1), (-W + .112, DOOR_Y + s * .625, 2.4), GOLD)
    box(bm, (-W - .24, DOOR_Y - .74, 2.36), (-W + .10, DOOR_Y + .74, 2.55), COMP)
    box(bm, (-W - .2, DOOR_Y - .60, 0), (-W + .05, DOOR_Y + .60, .012), GOLD)
    finish(bm, "CorridorAndFrame", root, bevel=.008)


def slab(bm, x, y0, y1, half, z0, z1, mat, edge=.045):
    """A pad with soft edges and rounded corners."""
    def ring(z, inset):
        h, a, b, r = half - inset, y0 + inset, y1 - inset, .12
        pts = []
        for cx, cy, start in ((h - r, b - r, 0), (-h + r, b - r, 90), (-h + r, a + r, 180), (h - r, a + r, 270)):
            for k in range(5):
                t = math.radians(start + 22.5 * k)
                pts.append(Vector((x + cx + r * math.cos(t), cy + r * math.sin(t), z)))
        return pts
    ring_loft(bm, [ring(z0, edge * .5), ring(z0 + edge * .6, 0), ring(z1 - edge, 0), ring(z1 - edge * .3, edge * .3), ring(z1, edge)], [mat] * 4)


def rest_beds(root):
    for i, (x, w, l) in enumerate(BEDS):
        bm = bmesh.new()
        h, y0 = w / 2, FRONT + .22
        y1 = y0 + l
        box(bm, (x - h * .72, y0 + .15, 0), (x + h * .72, y1 - .25, .12), CHAR)
        ring_loft(bm, [[Vector((x + sx * hw, y, z)) for sx, y in ((-1, y0 + .06), (1, y0 + .06), (1, y1 - e), (-1, y1 - e))] for z, hw, e in ((.12, h * .78, .20), (.36, h * .98, .03), (.42, h, .0))], [HULL, HULL])
        box(bm, (x - h, y0, .42), (x + h, y1, .445), GOLD)
        finish(bm, f"Bed_{i + 1}_Base", root, bevel=.008)
        bm = bmesh.new()
        if i < 2:
            slab(bm, x, y0 + .04, y1 - .04, h - .03, .445, .60, LINEN)
        else:                              # visitors: three pads that can be set to other shapes, and a wider frame
            for a, b in ((.04, .84), (.87, 1.60), (1.63, l - .04)):
                slab(bm, x, y0 + a, y0 + b, h - .03, .445, .60, LINEN)
        slab(bm, x, y0 + .10, y0 + .42, h * .62, .595, .68, LINEN, .035)
        slab(bm, x, y1 - .62, y1 - .10, h - .06, .595, .635, STONE, .02)      # folded blanket
        finish(bm, f"Bed_{i + 1}_Linen", root, smooth_shade=True)
        bm = bmesh.new()                   # head panel: one lamp, one reading, one call key
        box(bm, (x - h - .04, FRONT, .30), (x + h + .04, FRONT + .10, 1.22), STONE)
        box(bm, (x - h - .04, FRONT, 1.22), (x + h + .04, FRONT + .14, 1.27), COMP)
        box(bm, (x - h * .8, FRONT + .09, 1.175), (x + h * .8, FRONT + .125, 1.215), CABIN_LIGHT)
        box(bm, (x - .20, FRONT, 1.50), (x + .20, FRONT + .05, 1.80), COMP)
        box(bm, (x - .17, FRONT + .045, 1.53), (x + .17, FRONT + .056, 1.77), GLASS)
        for k in range(3):
            box(bm, (x - .13, FRONT + .054, 1.58 + k * .06), (x - .13 + .08 * (1 + (k + i) % 3), FRONT + .059, 1.588 + k * .06), DRIVE)
        tube(bm, (x + h - .06, FRONT + .10, 1.0), (x + h - .06, FRONT + .13, 1.0), .03, .028, GOLD, None, 16)
        finish(bm, f"Bed_{i + 1}_Head", root, bevel=.006)
        empty(f"Bed_{i + 1:02d}", root, .3, (x, (y0 + y1) / 2, .60))
        solid(f"Collision_Bed_{i + 1}", root, (x - h, FRONT, 0), (x + h, y1, .62))
    bm = bmesh.new()                       # a seat for a friend at each pillow, and one long bench across the way
    for x in WINDOWS:
        lathe(bm, (x, -1.50, 0), (x, -1.50, 1), [(0, .16, COMP), (.03, .15, COMP), (.05, .045, GOLD), (.38, .045, COMP), (.40, .19, COMP), (.42, .20, LINEN), (.475, .20, LINEN), (.49, .17, LINEN)], None, 24)
    finish(bm, "FriendSeats", root, smooth_shade=True)
    for i, x in enumerate(WINDOWS):
        empty(f"Seat_{i + 2:02d}", root, .3, (x, -1.50, 0)).rotation_euler = (0, 0, math.pi)       # facing the room
        solid(f"Collision_FriendSeat_{i + 1}", root, (x - .2, -1.70, 0), (x + .2, -1.30, .48))


def treatment(root):
    bm = bmesh.new()
    x, y0, y1 = TREAT, -1.75, .55
    ring_loft(bm, [[Vector((x + a, y, z)) for a, y in ((-w, -1.2 + e), (w, -1.2 + e), (w, 0 - e), (-w, 0 - e))] for z, w, e in ((0, .30, 0), (.06, .30, 0), (.10, .20, .12), (.60, .20, .12), (.70, .34, -.25))], [GOLD, COMP, COMP, COMP])
    ring_loft(bm, [[Vector((x + s * w, y, z)) for s, y in ((-1, y0 + e), (1, y0 + e), (1, y1 - e), (-1, y1 - e))] for z, w, e in ((.68, .30, .15), (.77, .43, 0), (.80, .44, 0))], [HULL, GOLD])
    for s in (-1, 1):                      # floor rails for the scanner
        box(bm, (x + s * .72, -2.25, 0), (x + s * .80, .75, .025), COMP)
        box(bm, (x + s * .75, -2.25, .025), (x + s * .77, .75, .035), GOLD)
    finish(bm, "TreatmentBed", root, bevel=.008)
    bm = bmesh.new()
    slab(bm, x, y0 + .03, y1 - .03, .41, .80, .92, LINEN)
    slab(bm, x, y0 + .08, y0 + .36, .24, .915, .98, LINEN, .03)
    finish(bm, "TreatmentPad", root, smooth_shade=True)
    empty("Bed_04", root, .3, (x, -.6, .92))
    solid("Collision_TreatmentBed", root, (x - .44, y0, 0), (x + .44, y1, .92))
    bm = bmesh.new()                       # the scanner: a slim arch that passes over once, slowly
    def arch(r, z0, y, n=20):
        pts = [Vector((x + r, y, .04))]
        pts += [Vector((x + r * math.cos(t), y, z0 + r * math.sin(t))) for t in (math.pi * k / n for k in range(n + 1))]
        return pts + [Vector((x - r, y, .04))]
    def hoop(r0, r1, a, b, mat):
        for (p, q), (u, v) in zip(zip(arch(r0, 1.05, a), arch(r0, 1.05, a)[1:]), zip(arch(r1, 1.05, a), arch(r1, 1.05, a)[1:])):
            d = Vector((0, b - a, 0))
            vs = [bm.verts.new(c) for c in (p, q, v, u, p + d, q + d, v + d, u + d)]
            for f in ((0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (3, 2, 6, 7)):
                bm.faces.new([vs[k] for k in f]).material_index = mat
    hoop(.70, .82, -2.22, -1.98, HULL)
    hoop(.690, .70, -2.12, -2.08, DRIVE)
    hoop(.82, .832, -2.115, -2.085, GOLD)
    for s in (-1, 1):
        box(bm, (x + s * .66, -2.26, .035), (x + s * .86, -1.94, .20), COMP)
    scanner = finish(bm, "Scanner", root, (x, -2.10, .04))
    solid("Collision_Scanner_R", scanner, (-.86, -.16, 0), (-.66, .16, 1.0))
    solid("Collision_Scanner_L", scanner, (.66, -.16, 0), (.86, .16, 1.0))
    bm = bmesh.new()                       # a stool for the medic, a rolling tray, a wall display that shows two readings
    lathe(bm, (x - 1.15, .15, 0), (x - 1.15, .15, 1), [(0, .17, COMP), (.03, .16, COMP), (.05, .045, GOLD), (.46, .045, COMP), (.48, .18, COMP), (.50, .19, LINEN), (.555, .19, LINEN), (.57, .16, LINEN)], None, 24)
    finish(bm, "MedicStool", root, smooth_shade=True)
    solid("Collision_MedicStool", root, (x - 1.34, -.04, 0), (x - .96, .34, .57))
    bm = bmesh.new()
    box(bm, (x - 1.35, -.95, .86), (x - .95, -.35, .885), HULL)
    box(bm, (x - 1.35, -.95, .40), (x - .95, -.35, .42), HULL)
    for a in (-1.33, -.97):
        for b in (-.93, -.37):
            beam(bm, (x + a, b, .05), (x + a, b, .90), .025, GOLD)
            tube(bm, (x + a - .015, b, .035), (x + a + .015, b, .035), .035, .035, CHAR, None, 12)
    for k in range(4):                     # closed instrument cases, labeled by length
        box(bm, (x - 1.31, -.90 + k * .13, .885), (x - 1.31 + .16 + .05 * k, -.81 + k * .13, .925), STONE)
        box(bm, (x - 1.30, -.86 + k * .13, .925), (x - 1.26, -.85 + k * .13, .928), GOLD)
    box(bm, (x - 1.3, -.85, .42), (x - 1.0, -.45, .58), LINEN)
    finish(bm, "InstrumentTray", root, bevel=.005)
    solid("Collision_Tray", root, (x - 1.37, -.97, 0), (x - .93, -.33, .93))
    bm = bmesh.new()
    box(bm, (x - .62, FRONT, 1.75), (x + .62, FRONT + .07, 2.45), COMP)
    box(bm, (x - .58, FRONT + .065, 1.79), (x + .58, FRONT + .08, 2.41), GLASS)
    for s in (-1, 1):
        for k in range(7):
            l = .06 + .05 * ((k * 3 + 2) % 5)
            box(bm, (x + s * .05, FRONT + .079, 1.87 + k * .072), (x + s * (.05 + l + .15), FRONT + .085, 1.878 + k * .072), DRIVE)
    box(bm, (x - .004, FRONT + .079, 1.83), (x + .004, FRONT + .085, 2.37), GOLD)
    finish(bm, "TreatmentDisplay", root, bevel=.006)
    empty("Interact_01", root, .2, (x + .5, -.3, .95))
    return scanner


def closed_room(root):
    y, x = CLOSED_Y, CLOSED_X
    bm = bmesh.new()                       # partition: solid to the hip, thick glass above, heavy frame
    box(bm, (PART - .08, FRONT, 0), (PART + .08, y + .08, 1.0), HULL)
    box(bm, (PART - .10, FRONT, .98), (PART + .10, y + .08, 1.05), COMP)
    box(bm, (PART - .08, FRONT, 2.45), (PART + .08, y + .08, TOP), HULL)
    for c in (FRONT + .05, -.80, y):
        box(bm, (PART - .10, c - .05, 0), (PART + .10, c + .08, TOP), COMP)
    for a, b, lo in ((-W, x - .55, 0), (x + .55, PART, 0), (x - .55, x + .55, 2.35)):      # wall along the passage
        box(bm, (a, y - .08, lo), (b, y + .08, TOP), HULL)
    box(bm, (-W + .25, y + .075, .35), (x - .75, y + .09, 2.3), STONE)
    box(bm, (x + .58, y + .08, 1.15), (x + .70, y + .105, 1.35), GLASS)
    box(bm, (x + .61, y + .10, 1.27), (x + .67, y + .108, 1.31), DRIVE)
    finish(bm, "ClosedRoomWall", root, bevel=.008)
    bm = bmesh.new()
    box(bm, (PART - .02, FRONT + .08, 1.05), (PART + .02, y - .05, 2.45), CLEAR)
    finish(bm, "ClosedRoomGlass", root)
    bm = bmesh.new()
    box(bm, (x - .57, y + .11, .01), (x + .57, y + .17, 2.36), STONE)
    box(bm, (x + .40, y + .165, .95), (x + .44, y + .20, 1.45), GOLD)
    box(bm, (x - .15, y + .105, 1.35), (x + .15, y + .175, 1.95), GLASS)
    leaf = finish(bm, "ClosedRoomDoor", root, (x, y + .14, 1.2), bevel=.006)
    solid("Collision_ClosedRoomDoor", leaf, (-.57, -.03, -1.19), (.57, .03, 1.16))
    x = -4.05
    bm = bmesh.new()                       # operating table under one ring lamp on a jointed arm
    lathe(bm, (x, -1.10, 0), (x, -1.10, 1), [(0, .34, COMP), (.04, .33, GOLD), (.06, .14, COMP), (.62, .14, COMP), (.70, .28, COMP), (.74, .28, COMP)], None, 28)
    box(bm, (x - .38, -2.20, .74), (x + .38, .0, .80), HULL)
    beam(bm, (x + .75, .3, TOP), (x + .75, .3, 2.55), .07, COMP)
    beam(bm, (x + .75, .3, 2.58), (x + .1, -.85, 2.45), .06, COMP)
    beam(bm, (x + .1, -.85, 2.47), (x, -1.10, 2.25), .05, GOLD)
    lathe(bm, (x, -1.10, 2.10), (x, -1.10, 3), [(0, .46, HULL), (.03, .48, HULL), (.10, .42, GOLD), (.12, .14, COMP), (.16, .08, COMP)], None, 36)
    lathe(bm, (x, -1.10, 2.085), (x, -1.10, 3), [(0, .38, SOFT), (.02, .38, SOFT)], None, 36)
    finish(bm, "OperatingTable", root, bevel=.005)
    bm = bmesh.new()
    slab(bm, x, -2.18, -.02, .36, .80, .89, LINEN)
    slab(bm, x, -2.13, -1.87, .22, .885, .94, LINEN, .03)
    finish(bm, "OperatingPad", root, smooth_shade=True)
    empty("Bed_05", root, .3, (x, -1.10, .89))
    bm = bmesh.new()                       # own air, own water, own stores
    box(bm, (-W, -2.35, 0), (-5.15, .05, .90), HULL)
    box(bm, (-W, -2.35, .90), (-5.12, .05, .95), STONE)
    for k in range(4):
        a = -2.32 + k * .59
        box(bm, (-5.16, a, .10), (-5.13, a + .55, .84), COMP)
        box(bm, (-5.135, a + .21, .74), (-5.115, a + .34, .765), GOLD)
        box(bm, (-W, a, 1.55), (-W + .32, a + .55, 2.35), COMP if k % 2 else HULL)
        box(bm, (-W + .315, a + .04, 1.60), (-W + .335, a + .51, 2.30), GLASS)
    lathe(bm, (-5.55, -.35, .90), (-5.55, -.35, 1), [(0, .20, COMP), (.06, .22, GOLD), (.06, .19, HULL), (.01, .12, CHAR)], None, 24)
    beam(bm, (-5.88, -.35, .95), (-5.88, -.35, 1.25), .03, GOLD)
    beam(bm, (-5.88, -.35, 1.25), (-5.62, -.35, 1.25), .03, GOLD)
    for s in (-1, 1):                      # air returns low, supply high
        for k in range(5):
            box(bm, (-W, .30 + k * .07, .25 if s < 0 else 2.65), (-W + .02, .34 + k * .07, .60 if s < 0 else 2.95), CHAR)
    finish(bm, "ClosedRoomStores", root, bevel=.006)
    solid("Collision_OperatingTable", root, (x - .38, -2.20, 0), (x + .38, .0, .9))
    solid("Collision_ClosedStores", root, (-W, -2.35, 0), (-5.12, .05, .95))
    solid("Collision_Partition_a", root, (PART - .1, FRONT, 0), (PART + .1, y + .1, TOP))
    solid("Collision_Partition_b", root, (-W, y - .1, 0), (CLOSED_X - .55, y + .1, TOP))
    solid("Collision_Partition_c", root, (CLOSED_X + .55, y - .1, 0), (PART, y + .1, TOP))
    solid("Collision_Partition_d", root, (CLOSED_X - .55, y - .1, 2.35), (CLOSED_X + .55, y + .1, TOP))
    empty("Interact_02", root, .2, (CLOSED_X + .64, y + .1, 1.25))
    return leaf


def medic(root):
    bm = bmesh.new()                       # low counter so nobody is hidden behind it; the medic faces the beds
    pts = [(.95, .98), (1.15, .80), (3.05, .80), (3.05, 1.30), (1.40, 1.30), (1.40, 1.55), (.95, 1.55)]
    ring_loft(bm, [[Vector((x + (2 - x) * k, y + (1.1 - y) * k, z)) for x, y in pts] for z, k in ((0, .06), (.10, .06), (.12, .03), (.72, .0), (.76, -.02))], [CHAR, HULL, HULL, STONE])
    slope = Matrix.Translation((2.25, 1.10, .80)) @ Matrix.Rotation(math.pi, 4, "Z") @ Matrix.Rotation(math.radians(24), 4, "X")
    box(bm, (-.34, -.15, -.03), (.34, .15, .0), COMP, slope)
    box(bm, (-.31, -.125, 0), (.31, .125, .008), GLASS, slope)
    for k in range(5):
        for s in (-1, 1):
            box(bm, (s * .04, -.10 + k * .045, .007), (s * (.08 + .045 * (1 + (k * 2) % 4)), -.094 + k * .045, .0095), DRIVE, slope)
    box(bm, (1.05, .95, .775), (1.32, 1.35, .80), LINEN)
    lathe(bm, (1.75, 1.0, .775), (1.75, 1.0, 1), [(0, .05, STONE), (.10, .055, GOLD), (.105, .045, CHAR)], None, 20)
    finish(bm, "MedicStation", root, bevel=.008)
    solid("Collision_MedicStation", root, (.95, .80, 0), (3.05, 1.32, .8))
    bm = bmesh.new()
    lathe(bm, (2.2, 1.78, 0), (2.2, 1.78, 1), [(0, .20, COMP), (.03, .18, COMP), (.05, .055, GOLD), (.38, .055, COMP), (.40, .20, COMP), (.42, .22, LINEN), (.47, .22, LINEN), (.485, .18, LINEN)], None, 24)
    ring_loft(bm, [[Vector((2.2 + s * w, 1.78 + d + t, z)) for s, t in ((-1, 0), (1, 0), (1, .035), (-1, .035))] for z, w, d in ((.46, .16, .17), (.75, .20, .175), (1.0, .18, .19))], [LINEN] * 2)
    finish(bm, "MedicSeat", root, bevel=.006)
    e = empty("Seat_01", root, .3, (2.2, 1.70, 0))
    solid("Collision_MedicSeat", root, (1.98, 1.56, 0), (2.42, 2.02, .48))
    bm = bmesh.new()                       # stores along the back wall: labeled drawers below, glass above
    for k in range(5):
        a = 3.35 + k * .51
        for j in range(3):
            box(bm, (a, BACK - .45, .08 + j * .30), (a + .48, BACK, .36 + j * .30), HULL if (k + j) % 4 else COMP)
            box(bm, (a + .17, BACK - .475, .25 + j * .30), (a + .31, BACK - .445, .275 + j * .30), GOLD)
        box(bm, (a, BACK - .30, 1.45), (a + .48, BACK, 2.35), COMP)
        box(bm, (a + .03, BACK - .315, 1.48), (a + .45, BACK - .295, 2.32), GLASS)
        for j in range(2):
            box(bm, (a + .07, BACK - .32, 1.62 + j * .38), (a + .16 + .05 * ((k + j) % 4), BACK - .313, 1.63 + j * .38), DRIVE)
    box(bm, (3.33, BACK - .48, .98), (5.92, BACK, 1.02), STONE)
    for k in range(4):
        box(bm, (3.5 + k * .30, BACK - .34, 1.02), (3.74 + k * .30, BACK - .08, 1.14), LINEN)
    box(bm, (4.95, BACK - .36, 1.02), (5.65, BACK - .06, 1.32), HULL)          # hand kit for the airlock deck
    box(bm, (5.15, BACK - .22, 1.32), (5.45, BACK - .19, 1.38), GOLD)
    box(bm, (5.26, BACK - .368, 1.10), (5.34, BACK - .355, 1.24), DRIVE)
    box(bm, (3.4, BACK - .28, 1.415), (5.85, BACK - .22, 1.45), CABIN_LIGHT)
    finish(bm, "Stores", root, bevel=.006)
    solid("Collision_Stores", root, (3.33, BACK - .48, 0), (5.92, BACK, 1.05))
    bm = bmesh.new()                       # basin beside the door
    box(bm, (-2.35, BACK - .42, .80), (-1.95, BACK, .92), STONE)
    lathe(bm, (-2.15, BACK - .22, .86), (-2.15, BACK - .22, 1), [(0, .14, COMP), (.07, .15, GOLD), (.07, .135, HULL), (.02, .08, CHAR)], None, 24)
    beam(bm, (-2.15, BACK - .04, .92), (-2.15, BACK - .04, 1.15), .028, GOLD)
    beam(bm, (-2.15, BACK - .04, 1.15), (-2.15, BACK - .20, 1.15), .028, GOLD)
    box(bm, (-2.33, BACK - .05, 1.3), (-1.97, BACK, 1.9), GLASS)
    finish(bm, "Basin", root, bevel=.006)
    solid("Collision_Basin", root, (-2.35, BACK - .42, 0), (-1.95, BACK, .95))
    empty("Interact_03", root, .2, (2.25, 1.1, .85))
    empty("Interact_04", root, .2, (5.3, BACK - .3, 1.3))
    bm = bmesh.new()                       # low screens between the beds: privacy when lying down, sight when standing
    for x in (1.12, 3.02 + .0, 4.42):
        if x > 1.2:
            continue
        prof = [(FRONT, 0), (-.15, 0), (-.13, .5), (-.35, 1.05), (-.95, 1.5), (FRONT, 1.7)]
        ring_loft(bm, [[Vector((x + e, y, z)) for y, z in prof] for e in (-.05, .05)], [COMP])
        line = [Vector((x, y + .003, z)) for y, z in prof[1:]]
        for a, b in zip(line, line[1:]):
            beam(bm, a, b, .02, GOLD)
    finish(bm, "BedScreen", root, bevel=.006)
    solid("Collision_BedScreen", root, (1.07, FRONT, 0), (1.17, -.14, 1.6))


def corridor_door(root):
    """One leaf that slides toward the outer wall."""
    bm = bmesh.new()
    box(bm, (-W - .15, DOOR_Y - .64, .012), (-W - .07, DOOR_Y + .64, 2.38), STONE)
    box(bm, (-W - .06, DOOR_Y + .42, .95), (-W - .02, DOOR_Y + .445, 1.45), GOLD)
    ob = finish(bm, "Door", root, (-W - .11, DOOR_Y, 1.2), bevel=.006)
    solid("Collision_Door_01", ob, (-.04, -.64, -1.19), (.04, .64, 1.18))
    return ob


def collisions(root):
    solid("Collision_Floor", root, (-W - 1.6, FRONT, -.15), (W, BACK, 0))
    solid("Collision_FrontWall", root, (-W, FRONT - .25, 0), (W, FRONT + .02, TOP))
    solid("Collision_BackWall", root, (-W - 1.6, BACK - .02, 0), (W, BACK + .2, TOP))
    solid("Collision_Ceiling", root, (-W, FRONT, TOP), (W, BACK, TOP + .2))
    solid("Collision_EndWall_L", root, (W, FRONT, 0), (W + .2, BACK, TOP))
    solid("Collision_EndWall_Ra", root, (-W - .2, FRONT, 0), (-W, DOOR_Y - .60, TOP))
    solid("Collision_EndWall_Rb", root, (-W - .2, DOOR_Y + .60, 0), (-W, BACK, TOP))
    solid("Collision_EndWall_Rc", root, (-W - .2, DOOR_Y - .60, 2.38), (-W, DOOR_Y + .60, TOP))
    solid("Collision_CorridorWall", root, (-W - 1.6, DOOR_Y - 1.10, 0), (-W - .2, DOOR_Y - .95, 2.5))
    solid("Collision_CorridorEnd", root, (-W - 1.75, DOOR_Y - .95, 0), (-W - 1.58, BACK, 2.5))
    empty("Entry_01", root, .5, (-W - .9, DOOR_Y, 0)).rotation_euler = (0, 0, math.pi / 2)


def build(root):
    shell(root)
    rest_beds(root)
    scanner = treatment(root)
    leaf = closed_room(root)
    medic(root)
    entry = corridor_door(root)
    collisions(root)
    place_in_ship(root, -5.0, -5.6, .9)
    for ob in [o for o in root.children_recursive if o.type == "MESH"]:
        kit.unwrap(ob)
    r = scanner.location.copy()
    kit.clip(scanner, "Scanner_Sweep", 241, lambda f: {"location": r + Vector((0, 2.55 * (smooth(1, 150, f) - smooth(165, 241, f)), 0))}, 6)
    q = leaf.location.copy()
    kit.clip(leaf, "ClosedRoom_Open", 41, lambda f: {"location": q + Vector((-1.10 * smooth(1, 41, f), 0, 0))}, 2)
    p = entry.location.copy()
    kit.clip(entry, "Door_Open", 41, lambda f: {"location": p + Vector((0, -1.24 * smooth(1, 41, f), 0))}, 2)


def main():
    root = empty("StillReckoningMedicalBay", None, 1)
    build(root)
    kit.export(root, "still_reckoning_medical_bay.glb", 241)
    print("BUILD medical bay triangles", kit.triangles(root.children_recursive))
    cam = kit.space_scene(suns=False)
    cam.data.clip_start = .05
    warm = (1, .92, .80)
    for x, y, e in ((-4.3, -.8, 80), (-4.3, 1.6, 45), (2.4, -.6, 105), (4.7, -.6, 105), (2.4, 1.1, 80), (4.7, 1.1, 80), (TREAT, -.6, 140), (TREAT, 1.3, 70)):
        crew.area((x, y, TOP - .12), e, 1.2, warm, (x, y, 0))
    crew.area((-W - .9, DOOR_Y, 2.4), 20, .8, warm, (-W - .9, DOOR_Y, 0))
    kit.show()
    kit.aim(cam, 190, 25, 9, (0, 0, 1))
    kit.save_blend("still_reckoning_medical_bay.blend")
    people = []
    lying = (math.radians(-90), 0, math.pi)

    def place(pose, at, turn):
        rig = crew.make_oshene()
        rig.show()
        rig.pose(0, **pose)
        rig.arm.location, rig.arm.rotation_euler = at, turn if isinstance(turn, tuple) else (0, 0, math.radians(turn))
        people.append(rig)

    x2 = BEDS[1][0]
    place(crew.stand(0, 0), (TREAT, .42, 1.04), lying)
    place(tend(.15, -.50, 1.03), (TREAT + 1.06, -.55, 0), -90)
    place(crew.stand(0, 0), (x2, FRONT + .30 + 2.08, .72), lying)
    place(crew.sit(0, 24), (WINDOWS[1], -1.50, 0), 180)
    bpy.context.view_layer.update()
    if "check" in kit.ARGS:
        bridge.check(root, people)
    shots = {"64_medical_bay": (("",), 1, (-2.2, 2.05, 2.15), (2.35, -1.35, .75), 15),
             "65_medical_bed": (("Scanner_Sweep",), 80, (-1.25, 2.0, 2.2), (-.36, -1.0, .98), 21),
             "test_closed": (("ClosedRoom_Open",), 41, (-3.1, 1.9, 1.85), (-4.3, -.9, 1.05), 16),
             "test_medic": (("Door_Open",), 41, (.6, .3, 1.9), (-5.8, 1.6, 1.0), 16)}
    for name, (clips, frame, at, to, lens) in shots.items():
        if (set(kit.VIEWS) - {"check"} and name not in kit.VIEWS) or (name.startswith("test") and name not in kit.VIEWS):
            continue
        if name.startswith("65"):          # hands clear while the arch passes
            people[1].pose(0, **crew.stand(0, 0))
            people[1].arm.location = (TREAT + 1.16, -1.0, 0)
        kit.show(*clips)
        kit.scene.frame_set(frame)
        cam.location, cam.data.lens = at, lens
        cam.rotation_euler = (Vector(to) - Vector(at)).to_track_quat("-Z", "Y").to_euler()
        kit.shoot(name)
    print("BUILD OK")


if __name__ == "__main__":
    main()
