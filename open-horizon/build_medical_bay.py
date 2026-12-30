"""Builds the Open Horizon's medical bay, the Lee: a calm room across the center hull, under the garden.

Run:  blender --background --factory-startup --python-exit-code 1 --python build_medical_bay.py [-- options, see kit.py]

Writes open_horizon_medical_bay.blend, open_horizon_medical_bay.glb and renders 64 and 65. Metres, forward -Y, origin on
the floor at the centre of the room, which is (0, -21.5, 2.2) in the ship's axes. Its side windows are the upper window
channel of the center hull. "Lee" is the Marowen word for the sheltered side of a harbor wall.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rooms import *  # noqa: F403

reset()
MATS.append(material("Woven linen", (.70, .60, .44), 0, .92))
MATS.append(material("Marigold weave", (.66, .29, .05), 0, .92))
LINEN, WEAVE = len(MATS) - 2, len(MATS) - 1
random.seed(12)
root = empty("OpenHorizonMedicalBay")
Y0, Y1, TOP = -4.5, 4.5, 3.0
room = Room(root, [(0, 5.55), (1.25, 5.38), (1.90, 5.25), (2.55, 5.0), (TOP, 4.45)], Y0, Y1)
RIBS = [Y0 + .1, -3, -1.5, 0, 1.5, 3, Y1 - .1]

# ---------------------------------------------------------------- shell, windows, lights
bm = bmesh.new()
room.wall(bm, Y0, Y1, 0, 1.25, -.10, 0, WHITE)
room.wall(bm, Y0, Y1, 1.90, TOP, -.10, 0, WHITE)
block(bm, -4.5, 4.5, Y0, Y1, TOP, TOP + .1, WHITE)
for a, b in zip(RIBS, RIBS[1:]):
    room.wall(bm, a, a + .20, 1.25, 1.90, -.10, .03, WHITE)
    room.wall(bm, b - .20, b, 1.25, 1.90, -.10, .03, WHITE)
    room.wall(bm, (a + b) / 2 - .045, (a + b) / 2 + .045, 1.25, 1.90, -.10, .03, WHITE)
    room.wall(bm, a + .12, b - .12, .12, .98, -.01, .04, TAN)
for z in (1.22, 1.93):
    room.wall(bm, Y0, Y1, z - .035, z + .035, -.02, .07, TAN)
finish(bm, "Shell", root)
bm = bmesh.new()
room.wall(bm, Y0, Y1, 1.24, 1.91, -.09, -.06, GLASS)
finish(bm, "WindowGlass", root)
bm = bmesh.new()
for y in RIBS:
    room.rib(bm, y, .18, .13, WHITE, TAN)
finish(bm, "Ribs", root, .018)
bm = bmesh.new()
room.end(bm, Y0, -.16, [], WHITE, "Fore")
room.end(bm, Y1, .16, [(-.7, .7, 0, 2.2)], WHITE, "Aft")
finish(bm, "EndWalls", root)
room.doorway("Bay", Y1, .16, 0)
bm = bmesh.new()
block(bm, -5.6, 5.6, Y0, Y1, -.14, 0, TAN)
for i in range(-4, 5):                                               # soft pale floor mats
    for j in range(-3, 4):
        block(bm, i * 1.2 - .585, i * 1.2 + .585, j * 1.24 - .605, j * 1.24 + .605, -.01, .010, LINEN)
for s in (-1, 1):
    block(bm, s * 5.30, s * 5.36, Y0 + .1, Y1 - .1, .03, .07, DRIVE)
finish(bm, "Floor", root)
bm = bmesh.new()                                                     # ceiling: one broad ring of warm light, and a lamp over each place
coil(bm, ((2.30, TOP), (2.30, TOP - .10), (1.72, TOP - .10), (1.72, TOP)), (WHITE, WHITE, WHITE, WHITE), center=(.9, -.6))
coil(bm, ((2.20, TOP - .095), (2.20, TOP - .115), (1.84, TOP - .115), (1.84, TOP - .095)), (CABIN,) * 4, center=(.9, -.6))
for x, y in ((3.9, 2.9), (3.9, .15), (3.9, -2.6), (-4.2, 2.4), (-3.55, -2.85)):
    block(bm, x - .55, x + .55, y - .17, y + .17, TOP - .05, TOP - .02, CABIN)
finish(bm, "CeilingLights", root)

# ---------------------------------------------------------------- beds
bm = bmesh.new()


def mattress(m, long, wide, pads, mat, z=.62):
    """Cushions laid head to foot along -Y; pads gives the share of each."""
    y = long / 2
    for share in pads:
        d = share * long
        box(bm, m @ T((0, y - d / 2, z - .05)), (wide, d - .03, .10), mat)
        y -= d


def rest_bed(y):
    """Recovery bed: head at the port windows, feet to the room."""
    m = T((4.10, y, 0)) @ R(-90, "Z")                                # +Y of the frame points outboard, to the head
    box(bm, m @ T((0, .05, .22)), (.62, 1.70, .44), TAN)
    box(bm, m @ T((0, 0, .47)), (.96, 2.10, .10), WHITE)
    mattress(m, 2.02, .88, (.36, .34, .30), LINEN)
    box(bm, m @ T((0, 1.06, .72)), (.98, .08, .62), WHITE)
    box(bm, m @ T((0, .78, .655)), (.56, .32, .10), LINEN)           # pillow
    box(bm, m @ T((0, -.62, .632)), (.92, .62, .03), WEAVE)          # folded blanket
    for s in (-1, 1):
        box(bm, m @ T((s * .465, -.62, .57)), (.02, .62, .13), WEAVE)
        rod(bm, m @ Vector((s * .50, .15, .74)), m @ Vector((s * .50, .75, .74)), .018, GOLD, 8)
        for q in (.15, .75):
            rod(bm, m @ Vector((s * .50, q, .5)), m @ Vector((s * .50, q, .74)), .014, SHELL, 8)
    box(bm, m @ T((-.36, 1.13, 1.13)), (.24, .05, .16), DARK)        # small monitor turned to the medic, not the patient
    box(bm, m @ T((-.36, 1.10, 1.13)), (.19, .02, .11), DRIVE)
    return m


REST = [rest_bed(2.90), rest_bed(.15)]
VIS = T((3.95, -2.60, 0)) @ R(-90, "Z")                              # visitors' bed: wide, five parts that rise on their own, straps, basin rim
box(bm, VIS @ T((0, 0, .18)), (1.0, 2.0, .36), TAN)
box(bm, VIS @ T((0, 0, .42)), (1.42, 2.55, .12), WHITE)
for i in range(5):
    for s in (-1, 1):
        lift = (.10, .03, 0, 0, .05)[i]
        box(bm, VIS @ T((s * .335, 1.0 - i * .5, .55 + lift)) @ R((-9, -4, 0, 0, 6)[i], "X"), (.64, .47, .14), LINEN)
        rod(bm, VIS @ Vector((s * .4, 1.0 - i * .5, .42)), VIS @ Vector((s * .4, 1.0 - i * .5, .50 + lift)), .05, SHELL, 10)
for s in (-1, 1):
    box(bm, VIS @ T((s * .74, 0, .50)), (.05, 2.4, .10), GOLD)
arm = VIS @ T((.80, 1.0, 0))                                         # stand with breathing gas for other airs
rod(bm, arm @ Vector((0, 0, 0)), arm @ Vector((0, 0, 1.55)), .03, SHELL, 10)
for e, mat in ((-.11, WHITE), (.11, GOLD)):
    turned(bm, arm @ Vector((0, e, .10)), arm @ Vector((0, e, .85)), ((0, .07), (.08, .09), (.88, .09), (1, .03)), mat, 14)
box(bm, arm @ T((0, 0, 1.5)), (.10, .30, .20), WHITE)
finish(bm, "Beds", root, .02, segments=2)

bm = bmesh.new()                                                     # low screens with planting between the beds
for y in (1.62, -.78):
    line = [Vector((x, y + .07 * math.sin((x - 3.2) * 1.8), 0)) for x in [3.15 + .27 * i for i in range(8)]]
    for a, b in zip(line, line[1:]):
        beam(bm, a + Vector((0, 0, .72)), b + Vector((0, 0, .72)), .05, 1.36, WHITE)
        beam(bm, a + Vector((0, 0, 1.42)), b + Vector((0, 0, 1.42)), .16, .10, TAN)
finish(bm, "Screens", root, .01)
bm = bmesh.new()
for y in (1.62, -.78):
    for i in range(12):
        x = 3.22 + i * .155
        blob(bm, (x, y + .07 * math.sin((x - 3.2) * 1.8), 1.52 + random.uniform(-.01, .05)), random.uniform(.075, .12), 2, 1.1)
for i in range(9):
    blob(bm, (-1.05 + .25 * i, -4.22, 1.10 + random.uniform(-.02, .06)), random.uniform(.09, .14), 2, 1.1)
soften(finish(bm, "Plants", root), 60)

# ---------------------------------------------------------------- treatment bed and its scanner
BED = Vector((.90, -1.35, 0))
bm = bmesh.new()                                                     # one arm from the head end holds it, so the ring can pass all round
block(bm, BED.x - .42, BED.x + .42, BED.y - 1.72, BED.y - 1.18, 0, 1.0, WHITE)
block(bm, BED.x - .46, BED.x + .46, BED.y - 1.76, BED.y - 1.14, 1.0, 1.05, TAN)
block(bm, BED.x - .24, BED.x + .24, BED.y - 1.3, BED.y + 1.05, .60, .70, SHELL)
block(bm, BED.x - .38, BED.x + .38, BED.y - 1.06, BED.y + 1.06, .69, .75, WHITE)
for i, (a, b) in enumerate(((-1.03, -.35), (-.33, .35), (.37, 1.03))):
    block(bm, BED.x - .36, BED.x + .36, BED.y + a, BED.y + b, .74, .82, LINEN)
block(bm, BED.x - .20, BED.x + .20, BED.y - .98, BED.y - .70, .815, .86, WEAVE)
block(bm, BED.x - .30, BED.x + .30, BED.y - 1.38, BED.y - 1.34, 1.18, 1.62, DARK)     # display over the head, facing the medic at the foot
block(bm, BED.x - .27, BED.x + .27, BED.y - 1.345, BED.y - 1.33, 1.21, 1.59, CABIN)
block(bm, BED.x - .05, BED.x + .05, BED.y - 1.42, BED.y - 1.37, 1.0, 1.4, SHELL)
for s in (-1, 1):                                                    # floor rails for the ring
    block(bm, BED.x + s * .50 - .025, BED.x + s * .50 + .025, BED.y - 1.05, BED.y + 1.45, 0, .035, GOLD)
finish(bm, "TreatmentBed", root, .015, segments=2)
SC0, SC1 = BED.y + 1.24, BED.y - .92
scan = empty("Scanner", root, (BED.x, SC0, 0), size=.3)
flat = Matrix((Vector((1, 0, 0)), Vector((0, 0, 1)), Vector((0, -1, 0)))).transposed().to_4x4()     # stands the rounded square upright
flat.translation = Vector((0, 0, 1.00))
bm = bmesh.new()
coil(bm, ((.80, -.13), (.82, 0), (.80, .13), (.62, .13), (.60, 0), (.62, -.13)), (WHITE, WHITE, WHITE, DARK, DARK, WHITE), flat, per=6)
coil(bm, ((.825, -.03), (.825, .03), (.79, .03), (.79, -.03)), (GOLD,) * 4, flat, per=6)
for s in (-1, 1):
    block(bm, s * .50 - .07, s * .50 + .07, -.16, .16, .042, .25, TAN)
soften(finish(bm, "ScannerRing", scan), 40)
bm = bmesh.new()
coil(bm, ((.625, -.035), (.625, .035), (.592, .035), (.592, -.035)), (DRIVE,) * 4, flat, per=6)
finish(bm, "ScannerLight", scan)
collision("Collision_Scanner", scan, -.82, .82, -.16, .16, 0, 1.82)
bm = bmesh.new()                                                     # stool and a rolling tray at the treatment bed
turned(bm, (-.25, -1.0, 0), (-.25, -1.0, .50), ((0, .20), (.06, .20), (.12, .04), (.82, .04), (.84, .18), (1, .17)), TAN, 20)
for x, y in ((-.42, -2.35), (-.02, -2.35), (-.42, -1.95), (-.02, -1.95)):
    rod(bm, (x, y, 0), (x, y, .84), .014, SHELL, 8)
block(bm, -.46, .02, -2.39, -1.91, .82, .85, WHITE)
block(bm, -.44, 0, -2.37, -1.93, .30, .33, WHITE)
for i in range(3):
    block(bm, -.40 + i * .13, -.32 + i * .13, -2.30, -2.05, .85, .875, (GOLD, SHELL, TAN)[i])
finish(bm, "StoolAndTray", root, .004)

# ---------------------------------------------------------------- quiet room: small surgery and isolation, starboard forward
QX, QY = -1.75, -1.05                                                # its glazed walls
DX0, DX1 = -2.95, -1.95                                              # doorway in the aft wall
bm, glass = bmesh.new(), bmesh.new()
HIGH = 2.42


def screen_wall(p, q):
    """Solid to the waist, glass above, solid header; p and q on the floor."""
    p, q = Vector(p), Vector(q)
    up = lambda z: Vector((0, 0, z))
    beam(bm, p + up(.47), q + up(.47), .12, .94, WHITE)
    beam(bm, p + up(.96), q + up(.96), .16, .06, TAN)
    beam(bm, p + up((HIGH + TOP) / 2), q + up((HIGH + TOP) / 2), .12, TOP - HIGH, WHITE)
    n = max(int((q - p).length / 1.1), 1)
    for i in range(n + 1):
        beam(bm, p.lerp(q, i / n) + up(.96), p.lerp(q, i / n) + up(HIGH), .07, .07, WHITE)
    beam(glass, p + up((.96 + HIGH) / 2), q + up((.96 + HIGH) / 2), .03, HIGH - .96, GLASS)


screen_wall((QX, Y0 + .02, 0), (QX, QY, 0))
screen_wall((DX0 - .06, QY, 0), (-5.32, QY, 0))
beam(bm, (DX1 + .08, QY, 1.2), (QX, QY, 1.2), .12, 2.42, WHITE)
beam(bm, (DX0 - .1, QY, (2.2 + TOP) / 2), (QX, QY, (2.2 + TOP) / 2), .12, TOP - 2.2, WHITE)
for x in (DX0 - .03, DX1 + .03):
    block(bm, x - .04, x + .04, QY - .10, QY + .10, 0, 2.24, GOLD)
block(bm, DX0, DX1, QY - .10, QY + .10, 2.2, 2.28, GOLD)
finish(bm, "QuietRoomWalls", root, .008)
finish(glass, "QuietRoomGlass", root)
bm = bmesh.new()                                                     # door slides along the room's aft face
block(bm, 0, 1.06, -.025, .025, 0, 2.2, WHITE)
block(bm, .10, .96, -.035, .035, .12, .95, TAN)
block(bm, .22, .84, -.032, .032, 1.15, 2.0, CABIN)
block(bm, .92, .97, -.06, .06, .95, 1.25, GOLD)
quiet = finish(bm, "Door_QuietRoom", root, .006, (DX0 - .03, QY + .135, .012))
collision("Collision_Door_QuietRoom", quiet, 0, 1.06, -.04, .04, 0, 2.2)
QT = Vector((-3.55, -2.85, 0))
bm = bmesh.new()
turned(bm, QT, QT + Vector((0, 0, .72)), ((0, .34), (.05, .34), (.12, .16), (.85, .14), (1, .26)), WHITE, 20)      # table
box(bm, T(QT + Vector((0, 0, .75))), (2.0, .66, .07), WHITE)
for i in range(3):
    box(bm, T(QT + Vector((-.66 + i * .66, 0, .81))), (.63, .60, .07), LINEN)
hub = Vector((QT.x + .55, QT.y, TOP))                                # ceiling arm with two lamps
rod(bm, hub, hub - Vector((0, 0, .28)), .07, WHITE, 14)
for p, q in ((hub - Vector((0, 0, .25)), QT + Vector((-.15, .35, 2.32))), (hub - Vector((0, 0, .2)), QT + Vector((.75, -.42, 2.36)))):
    rod(bm, p, q, .025, SHELL, 10)
    turned(bm, q + Vector((0, 0, .05)), q - Vector((0, 0, .06)), ((0, .08), (.4, .24), (1, .25)), WHITE, 24)
    rod(bm, q - Vector((0, 0, .055)), q - Vector((0, 0, .07)), .21, CABIN, 24)
block(bm, -5.0, -4.55, -4.42, -2.0, 0, .92, WHITE)                    # side counter with instruments under lids
block(bm, -5.02, -4.50, -4.42, -1.98, .92, .96, TAN)
for i in range(4):
    block(bm, -4.55, -4.53, -4.34 + i * .58, -3.82 + i * .58, .08, .84, TAN)
    block(bm, -4.53, -4.51, -4.18 + i * .58, -3.98 + i * .58, .70, .73, GOLD)
    block(bm, -4.95, -4.62, -4.28 + i * .58, -3.90 + i * .58, .96, 1.04, (SHELL, WHITE, WHITE, SHELL)[i])
block(bm, -3.9, -2.2, Y0 + .02, Y0 + .06, 1.3, 2.0, DARK)
block(bm, -3.84, -3.1, Y0 + .055, Y0 + .07, 1.36, 1.94, DRIVE)
block(bm, -3.0, -2.26, Y0 + .055, Y0 + .07, 1.36, 1.94, CABIN)
finish(bm, "QuietRoom", root, .008)

# ---------------------------------------------------------------- medic's station, supplies, wash place, waiting seat
bm = bmesh.new()
desk = [(-4.62, .55), (-3.90, .62), (-3.42, 1.05), (-3.30, 1.75)]     # curved desk: the medic sees every bed over it
loft(bm, [[Vector((x + a * u, y + a * v, z)) for a, z in ((-.30, .70), (.28, .70), (.28, .76), (-.30, .76))]
          for (x, y), (u, v) in zip(desk, ((0, -1), (.42, -.9), (.9, -.42), (1, 0)))], lambda i, k: WHITE)
loft(bm, [[Vector((x + a * u, y + a * v, z)) for a, z in ((.18, 0), (.24, 0), (.24, .92), (.18, .92))]
          for (x, y), (u, v) in zip(desk, ((0, -1), (.42, -.9), (.9, -.42), (1, 0)))], lambda i, k: TAN)
for (x, y), a in (((-4.25, .64), 0), ((-3.52, 1.26), 62)):
    m = T((x, y, .80)) @ R(a, "Z") @ R(-28, "X")
    box(bm, m @ T((0, 0, .02)), (.52, .32, .03), DARK)
    box(bm, m @ T((0, 0, .037)), (.46, .26, .006), DRIVE if a else CABIN)
block(bm, -4.95, -4.72, 1.0, 1.9, .70, .74, WHITE)
finish(bm, "MedicStation", root, .006)
bm = bmesh.new()
for x0, x1 in ((-4.9, -1.15),):                                       # supply wall, aft on the starboard side
    block(bm, x0, x1, Y1 - .48, Y1 - .02, 0, .92, WHITE)
    block(bm, x0 - .02, x1 + .02, Y1 - .51, Y1 - .02, .92, .97, TAN)
    n = 7
    for i in range(n):
        a = x0 + (x1 - x0) * i / n
        b = a + (x1 - x0) / n
        block(bm, a + .02, b - .02, Y1 - .505, Y1 - .47, .06, .86, TAN if i % 3 == 1 else WHITE)
        block(bm, (a + b) / 2 - .08, (a + b) / 2 + .08, Y1 - .52, Y1 - .50, .74, .77, GOLD)
        if a > -4.45:
            block(bm, a + .02, b - .02, Y1 - .30, Y1 - .02, 1.50, 2.25, WHITE)
            block(bm, a + .06, b - .06, Y1 - .315, Y1 - .295, 1.56, 2.19, DARK)
            for z in (1.58, 1.90):                                   # jars and rolled cloth behind the panes
                for q in range(3):
                    p = Vector((a + .13 + q * .13, Y1 - .325, z + .02))
                    rod(bm, p, p + Vector((0, 0, .13 + .03 * ((i + q) % 3))), .042, (WHITE, GOLD, LINEN, SHELL)[(i * 2 + q) % 4], 10)
block(bm, 1.15, 2.25, Y1 - .52, Y1 - .02, 0, .86, WHITE)              # wash place by the door
block(bm, 1.12, 2.28, Y1 - .55, Y1 - .02, .86, .91, TAN)
turned(bm, (1.7, Y1 - .29, .90), (1.7, Y1 - .29, .945), ((0, .24), (.9, .25), (1, .23)), WHITE, 24)
rod(bm, (1.7, Y1 - .29, .944), (1.7, Y1 - .29, .95), .20, DARK, 24)
pipe(bm, [(1.7, Y1 - .06, .91), (1.7, Y1 - .06, 1.18), (1.7, Y1 - .25, 1.18)], .018, GOLD)
block(bm, 1.3, 2.1, Y1 - .05, Y1 - .01, 1.35, 2.05, SHELL)
block(bm, -1.2, 1.2, Y0 + .02, Y0 + .46, 0, .92, WHITE)               # long planter with cupboards, under the wall chart
block(bm, -1.22, 1.22, Y0 + .02, Y0 + .48, .92, .97, TAN)
for i in range(4):
    block(bm, -1.16 + i * .585, -.62 + i * .585, Y0 + .45, Y0 + .475, .06, .86, TAN)
    block(bm, -.97 + i * .585, -.81 + i * .585, Y0 + .47, Y0 + .49, .74, .77, GOLD)
block(bm, 1.9, 2.75, Y0 + .02, Y0 + .30, .0, 1.9, WHITE)
for i in range(4):
    block(bm, 1.94, 2.71, Y0 + .295, Y0 + .32, .06 + i * .46, .46 + i * .46, (TAN, WHITE)[i % 2])
    block(bm, 2.24, 2.40, Y0 + .315, Y0 + .335, .36 + i * .46, .39 + i * .46, GOLD)
finish(bm, "SuppliesAndWash", root, .006)
bm = bmesh.new()                                                     # bench for friends just inside the door
block(bm, 2.55, 3.45, Y1 - .50, Y1 - .05, .34, .42, WEAVE)
block(bm, 2.60, 3.40, Y1 - .46, Y1 - .09, 0, .34, WHITE)
block(bm, -1.15, 1.15, Y0 + .02, Y0 + .05, 1.50, 2.62, WEAVE)         # woven harbor chart: three hulls sharing one horizon
rod(bm, (-1.25, Y0 + .06, 2.64), (1.25, Y0 + .06, 2.64), .022, GOLD, 10)
for k, (wide, z) in enumerate(((.95, 1.74), (.68, 1.95), (.41, 2.16))):
    for q in range(14):
        a, b = (-1 + q / 7, -1 + (q + 1) / 7)
        beam(bm, (a * wide, Y0 + .055, z + .20 * (1 - a * a)), (b * wide, Y0 + .055, z + .20 * (1 - b * b)), .012, .055, LINEN)
finish(bm, "FriendsBench", root, .02, segments=2)
bm = bmesh.new()                                                     # the kept lamp: lit for as long as anyone lies here
q = Vector((-.98, Y1 - .20, 1.92))
rod(bm, q + Vector((0, .18, .30)), q + Vector((0, 0, .30)), .018, GOLD, 10)
rod(bm, q + Vector((0, 0, .30)), q + Vector((0, 0, .16)), .008, GOLD, 8)
turned(bm, q + Vector((0, 0, .17)), q + Vector((0, 0, .11)), ((0, .02), (1, .085)), GOLD, 20)
turned(bm, q + Vector((0, 0, .11)), q - Vector((0, 0, .11)), ((0, .062), (.5, .078), (1, .055)), DRIVE, 20)
turned(bm, q - Vector((0, 0, .11)), q - Vector((0, 0, .15)), ((0, .075), (1, .03)), GOLD, 20)
soften(finish(bm, "KeptLamp", root), 40)

SEATS = [T((-4.25, 1.42, 0)) @ R(12, "Z"), T((4.35, 1.98, 0)) @ R(180, "Z"), T((4.35, 1.19, 0)), T((4.45, -1.24, 0))]
first = None
for i, m in enumerate(SEATS, 1):                                     # medic, then one companion seat for every bed
    ob = seat_at(root, i, m, first)
    first = first or ob
beds = [m @ T((0, 0, .62)) for m in REST] + [VIS @ T((0, 0, .62)), T((BED.x, BED.y, .82)) @ R(180, "Z"), T((QT.x, QT.y, .845)) @ R(90, "Z")]
for i, m in enumerate(beds, 1):                                      # head toward +Y of the marker, on top of the mattress
    empty(f"Bed_{i:02d}", root, m.translation, m, .4)

# ---------------------------------------------------------------- game data
room.solid_sides()
for i, m in enumerate(REST, 1):
    collision(f"Collision_Bed_{i:02d}", root, -.52, .52, -1.05, 1.12, 0, .66, m)
collision("Collision_Bed_03", root, -.78, .78, -1.28, 1.28, 0, .72, VIS)
collision("Collision_Bed_04", root, BED.x - .46, BED.x + .46, BED.y - 1.76, BED.y + 1.06, 0, .85)
collision("Collision_Bed_05", root, QT.x - 1.0, QT.x + 1.0, QT.y - .34, QT.y + .34, 0, .85)
for i, y in enumerate((1.62, -.78), 1):
    collision(f"Collision_Screen_{i}", root, 3.1, 5.1, y - .12, y + .12, 0, 1.6)
collision("Collision_QuietWall_1", root, QX - .06, QX + .06, Y0, QY, 0, TOP)
collision("Collision_QuietWall_2", root, -5.4, DX0, QY - .06, QY + .06, 0, TOP)
collision("Collision_QuietWall_3", root, DX1, QX + .06, QY - .06, QY + .06, 0, TOP)
collision("Collision_QuietHead", root, DX0, DX1, QY - .06, QY + .06, 2.2, TOP)
collision("Collision_QuietCounter", root, -5.1, -4.5, Y0, -1.98, 0, 1.0)
for i, ((a, b), (c, d)) in enumerate(zip(desk, desk[1:]), 1):
    convex(f"Collision_Desk_{i}", root, [Vector((x + e * u, y + e * v, z)) for (x, y), (u, v) in (((a, b), (.3, -.95)), ((c, d), (.9, -.42))) for e in (-.28, .28) for z in (0, .92)])
collision("Collision_Supplies", root, -4.95, -1.12, Y1 - .52, Y1, 0, 2.3)
collision("Collision_Wash", root, 1.12, 2.28, Y1 - .55, Y1, 0, 1.0)
collision("Collision_Bench", root, 2.55, 3.45, Y1 - .5, Y1, 0, .42)
collision("Collision_Planter", root, -1.22, 1.22, Y0, Y0 + .5, 0, 1.0)
collision("Collision_Cabinet", root, 1.9, 2.75, Y0, Y0 + .34, 0, 1.9)
collision("Collision_Tray", root, -.48, .04, -2.41, -1.89, 0, .88)
marker("Entry_01", root, (0, Y1 - .7, 0), (0, -1, 0))
SPOTS = [((-.42, -.62, 0), (.9, -.25, 0)), ((-3.75, -2.05, 0), (0, -1, 0)), ((-2.6, Y1 - .95, 0), (0, 1, 0)), ((1.7, Y1 - .95, 0), (0, 1, 0)), ((2.35, -2.6, 0), (1, 0, 0))]
for i, (p, d) in enumerate(SPOTS, 1):                                # treatment bed, surgery table, supplies, wash place, visitors' bed
    marker(f"Interact_{i:02d}", root, p, d)
unwrap(root.children_recursive)
clip(scan, "Scanner_Sweep", "location", 1, [(0, SC0), (.4, SC0), (3.0, SC1), (3.4, SC1), (6.0, SC0)])
clip(quiet, "Door_Open", "location", 0, [(0, DX0 - .03), (.9, DX0 - 1.10)])
export("open_horizon_medical_bay", root)
report(root, "open_horizon_medical_bay")

# ---------------------------------------------------------------- checks and renders
if __name__ == "__main__":
    walk_check(root, dict(door=[(0, Y1 + .8, 0), (0, 2.6, 0)], quiet_room=[(-2.45, .2, 0), (-2.45, -1.9, 0)], middle=[(0, 2.6, 0), (-.95, .2, 0), (-.95, -3.6, 0)],
                          port_beds=[(0, 2.6, 0), (2.35, 2.2, 0), (2.10, -.2, 0), (2.25, -2.6, 0), (2.25, -3.7, 0)], supplies=[(0, 2.9, 0), (-2.7, 3.4, 0)]))
    from mathutils.bvhtree import BVHTree
    pose()
    bed_tree, _ = solid([o for o in root.children_recursive if o.name.startswith(("TreatmentBed", "StoolAndTray", "Floor", "SuppliesAndWash"))])
    hits = []
    for i in range(37):                                              # nothing stands in the scanner's way
        scan.location.y = SC0 + (SC1 - SC0) * i / 36
        bpy.context.view_layer.update()
        ring_tree, _ = solid([o for o in scan.children_recursive if o.name.startswith("ScannerRing")])
        if ring_tree.overlap(bed_tree):
            hits.append(round(scan.location.y, 2))
    print("CHECK scanner sweep touches:", hits or "nothing")
    pose()
    st = Stage(bloom=.16)
    st.sun((-.75, .25, -.42), 2.6, (1, .93, .82), 1)
    bpy.context.scene.eevee.shadow_pool_size = "1024"
    for x, y, e in ((.9, -.6, 120), (3.7, 2.6, 55), (3.7, -.4, 45), (3.7, -3.0, 50), (-3.6, 2.2, 75), (-3.4, -2.6, 70), (0, 3.4, 50)):
        st.lamp("POINT", e * 1.7, (1, .91, .79), (x, y, 2.55), .5)
    crew = Crew()
    lying = stand(1)
    lying.update({"upper_arm_L": [(Y, 33)], "upper_arm_R": [(Y, -33)], "forearm_L": [(X, -6), (Y, 5)], "forearm_R": [(X, -6), (Y, -5)], "foot_L": [(X, 14)], "foot_R": [(X, 14)]})
    crew.add(beds[3] @ T((0, -.86, .145)) @ R(-90, "X"), lying)
    medic = lambda: dict(stand(1, 0), upper_arm_L=[(Y, 18), (X, -30)], upper_arm_R=[(Y, -18), (X, -36)], forearm_L=[(X, -52)], forearm_R=[(X, -48)], head=[(X, 18)])
    face = lambda p, d: T(p) @ Vector(d).to_track_quat("-Y", "Z").to_matrix().to_4x4()
    crew.add(face((-.42, -.62, 0), (.9, -.25, 0)), medic())
    crew.add(SEATS[0], seated(1, -14, 6), SEAT_DROP)
    crew.add(SEATS[1], seated(1, 8, 2), SEAT_DROP)
    crew.add(REST[0] @ T((0, -.86, .62 + .145)) @ R(-90, "X"), lying)
    crew.check(root)
    st.shoot("64_medical_bay", (-.75, 4.36, 2.5), (.45, -2.2, .72), 17)
    pose(Scanner_Sweep=1.9)
    st.shoot("65_medical_bed", (-.95, -3.45, 2.0), (1.15, -.75, .90), 22)
    if "close" in OPT:
        pose()
        st.shoot("c64_port", (-.8, -3.4, 2.2), (4.2, 1.4, .8), 18)
        st.shoot("c64_starboard", (2.0, .9, 2.1), (-4.0, 1.6, .9), 18)
        st.shoot("c64_quiet", (-1.2, .9, 2.0), (-3.6, -3.0, 1.0), 20)
    pose()
    crew.clear()
    save("open_horizon_medical_bay")
