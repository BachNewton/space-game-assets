"""Builds the engine room of the Second Memory: two ribbons turning round a line of light, inside the reactor hull.

Run:  blender --background --factory-startup --python build_engine_room.py -- [--final]
Needs room_kit.py, build_ship.py and lorune_crew.glb beside it.

Writes second_memory_engine_room.glb and .blend, renders/62 and 63. The origin is the middle of the lower deck, which
lies at (0, 43.5, -3.5) in the ship's own coordinates, so the core runs along the ship's own axis.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from room_kit import *

AZ, RAD, HALF, G = 3.5, 5.7, 6.1, 2.8              # height of the core's axis, inner radius, half length, gallery height
AX = T((0, 0, AZ))
COVERS, GAPS = (90, 210, 330), (30, 150, 270)      # the same three directions as the FTL covers outside
room = empty("SecondMemoryEngineRoom")
kit.MATS.append(kit.material("Deck plate", (.115, .110, .095), .35, .60))
PLATE = len(kit.MATS) - 1
polar = lambda r, deg, y=0: Vector((r * math.cos(rad(deg)), y, r * math.sin(rad(deg))))


def on_wall(deg, y, r):
    """Frame on the inside of the hull: local Z points outward, local Y aft."""
    return AX @ R(rad(90 - deg), 4, "Y") @ T((0, y, r))


# ---------------------------------------------------------------- shell
bm = bmesh.new()
lathe(bm, T((0, -HALF, AZ)) @ ALONG, [(RAD, 0), (RAD, 2 * HALF), (RAD + .15, 2 * HALF), (RAD + .15, 0)], 64, HULL, ring=True)
finish(bm, "Shell", room)
bm = bmesh.new()
STEP = (2 * HALF - .24) / 7
for k in range(8):
    y = -HALF + .12 + k * STEP
    arc_slab(bm, AX, y - .10, y + .10, -40, 220, RAD - .16, RAD + .02, FRAME, 32)
    arc_slab(bm, AX, y - .03, y + .03, -40, 220, RAD - .20, RAD - .15, COPPER, 32)
for k in range(7):                                 # plating between the frames
    y0 = -HALF + .32 + k * STEP
    for n, (a, b) in enumerate(((-6, 14), (17, 37), (40, 60), (63, 83), (97, 117), (120, 140), (143, 163), (166, 186))):
        arc_slab(bm, AX, y0, y0 + 1.38, a, b, RAD - .07, RAD + .01, MOSS if (n + k) % 3 == 0 else HULL, 4)
finish(bm, "Frames", room)
for e, side in ((-1, "Bow"), (1, "Aft")):
    bm = bmesh.new()
    lathe(bm, T((0, e * (HALF + .10), AZ)) @ ALONG, [(.001, -.10), (RAD + .15, -.10), (RAD + .15, .10), (.001, .10)], 64, HULL)
    wall = finish(bm, f"Wall_{side}", room)
    if e < 0:
        for z in (0, G):
            bpy.context.view_layer.update()
            kit.boolean(wall, kit.cutter((0, -HALF - .1, z + 1.105), (1.22, .6, 2.21), HULL))
bm = bmesh.new()
for e in (-1, 1):
    y = e * (HALF - .03)
    for x in (-3.55, -2.25, 2.25, 3.55):
        for z, h in ((1.35, 2.3), (4.15, 2.4), (6.25, 1.4)):
            if math.hypot(abs(x) + .55, abs(z - AZ) + h / 2) < RAD - .2:
                box(bm, I, (x, y, z), (1.10, .06, h), MOSS if (z == 4.15) == (abs(x) > 3) else HULL, .02)
                for v in range(5):
                    box(bm, I, (x, y - e * .04, z - .2 + v * .09), (.7, .02, .035), SEAM)
    arc_slab(bm, AX, y - .06, y + .06, 0, 360, RAD - .25, RAD - .05, COPPER, 48)
box(bm, I, (1.45, -HALF + .035, G + 1.30), (1.0, .05, 1.5), FRAME, .02)
for k in range(9):                                 # each engineer who has kept the core adds one line beside the door
    box(bm, I, (1.45 - .06 * (k % 3), -HALF + .07, G + .75 + k * .13), (.70 - .12 * (k % 3), .03, .016), LILAC)
finish(bm, "EndPanels", room)

# ---------------------------------------------------------------- decks, stair, rails
SX0, SX1, SY0, SY1, RUN = 3.15, 4.15, -4.2, 0.0, 3.6                   # the stair well in the port gallery
bm = bmesh.new()
box(bm, I, (0, 0, -.08), (8.96, 2 * HALF, .16), PLATE)
plates = [((-3.95, 0), (3.1, 2 * HALF)), ((0, -5.35), (4.8, 1.5)), ((2.775, (SY0 + SY1) / 2), (.75, SY1 - SY0)),
          ((4.825, (SY0 + SY1) / 2), (1.35, SY1 - SY0)), ((3.95, (HALF + SY1) / 2), (3.1, HALF - SY1)), ((3.95, (SY0 - HALF) / 2), (3.1, SY0 + HALF))]
for (x, y), (w, d) in plates:
    box(bm, I, (x, y, G - .04), (w, d, .08), PLATE)
    box(bm, I, (x, y, G - .14), (w, d, .12), HULL)
for x, y, l in ((-4.6, 0, 11.8), (-2.7, 0, 11.8), (2.7, 3.0, 5.9), (4.6, 3.0, 5.9)):                 # tread strips
    box(bm, I, (x, y, G + .005), (.05, l, .012), COPPER)
for x in (-2.6, 2.05):
    box(bm, I, (x, 0, .005), (.05, 11.8, .012), COPPER)
N = 14
for k in range(1, N):
    z, y = G - k * G / N, SY0 + (k - .5) * RUN / N
    box(bm, I, ((SX0 + SX1) / 2, y, z - .02), (.90, .29, .04), SEAM)
    box(bm, I, ((SX0 + SX1) / 2, y + .13, z - .015), (.90, .03, .05), COPPER)
for x in (SX0 + .02, SX1 - .02):
    beam(bm, I, (x, SY0, G - .14), (x, SY0 + RUN, -.02), .07, HULL)
    for h, w in ((1.0, .045), (.52, .03)):
        beam(bm, I, (x, SY0 + .1, G + h - .1), (x, SY0 + RUN, h), w, COPPER)
    for k in range(4):
        y = SY0 + .15 + k * 1.12
        z = G - (y - SY0) * G / RUN
        beam(bm, I, (x, y, z), (x, y, z + 1.0), .04, FRAME)
for e in (-1, 1):
    for y in (-4.7, .3, 5.0):
        beam(bm, I, (e * 2.5, y, 0), (e * 2.5, y, G - .2), .12, FRAME)
        box(bm, I, (e * 2.5, y, .05), (.24, .24, .10), COPPER, .02)
    for y in ((-3.4, -.6, 2.2, 4.6) if e < 0 else (1.2, 4.0)):                 # lights under the galleries
        box(bm, I, (e * 3.6, y, G - .215), (.24, 1.2, .03), LAMP)
finish(bm, "Decks", room)
bm = bmesh.new()
for name, a, b in [("Port_A", (2.42, -4.62), (2.42, HALF - .1)), ("Star", (-2.42, -4.62), (-2.42, HALF - .1)), ("Bridge_A", (-2.42, -4.62), (-.55, -4.62)), ("Bridge_B", (.55, -4.62), (2.42, -4.62)),
                   ("Well_In", (SX0 - .02, SY0), (SX0 - .02, SY1)), ("Well_Out", (SX1 + .02, SY0), (SX1 + .02, SY1)), ("Well_End", (SX0, SY1 + .02), (SX1, SY1 + .02))]:
    rail(bm, a, b, G)
    collider("Collision_Rail_" + name, room, ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, G + .55), (max(abs(a[0] - b[0]), .08), max(abs(a[1] - b[1]), .08), 1.1))
finish(bm, "Rails", room)

# ---------------------------------------------------------------- the core: the ship in small
core = empty("Core", room, (0, 0, AZ))
bm = bmesh.new()
lathe(bm, T((0, -4.15, 0)) @ ALONG, [(.001, 0), (.55, .02), (1.1, .16), (1.42, .42), (1.5, .72), (1.25, .80), (.6, .82), (.001, .82)], 40, HULL)
lathe(bm, T((0, -3.62, 0)) @ ALONG, [(1.40, 0), (1.58, .02), (1.58, .20), (1.40, .22)], 40, COPPER, ring=True)
lathe(bm, T((0, 4.75, 0)) @ ALONG, [(.001, 0), (.6, .0), (1.25, .03), (1.55, .12), (1.85, .6), (1.95, 1.36), (.001, 1.36)], 40, HULL)
lathe(bm, T((0, 4.95, 0)) @ ALONG, [(1.60, 0), (1.76, .02), (1.80, .20), (1.62, .22)], 40, COPPER, ring=True)
lathe(bm, T((0, 5.55, 0)) @ ALONG, [(1.85, 0), (2.02, .02), (2.02, .28), (1.85, .30)], 40, MOSS, ring=True)
for a in GAPS:                                     # spars that hold both ends, in the gaps between the covers
    p = polar(1.62, a)
    beam(bm, I, p + Vector((0, -3.7, 0)), p + Vector((0, 5.0, 0)), .09, FRAME)
for x in (-1, 1):                                  # cradle down to the deck
    for y in (-3.5, 5.2):
        beam(bm, I, (x * .9, y, -1.2), (x * 1.5, y, -AZ), .18, FRAME)
        box(bm, I, (x * 1.5, y, -AZ + .06), (.42, .42, .12), COPPER, .03)
        beam(bm, I, (x * 1.45, y, 0), (x * 2.45, y, -.85), .12, FRAME)
finish(bm, "Core_Bed", core)
bm = bmesh.new()
lathe(bm, T((0, -3.4, 0)) @ ALONG, [(.24, 0), (.40, .25), (.40, 7.95), (.24, 8.2)], 28, LILAC)
column = finish(bm, "Core_Column", core)
bm = bmesh.new()
TURNS, M, W = 1.25, 60, 34                         # the ship's own number of turns
for start in (0, 180):
    grid = []
    for k in range(M + 1):
        u = k / M
        y, mid, taper = -3.25 + u * 7.8, start + 360 * TURNS * u, 1 if .06 < u < .94 else .75
        grid.append([bm.verts.new(polar(r, mid + W * taper * f, y)) for f, r in ((-1, 1.06), (-.8, 1.13), (.8, 1.13), (1, 1.06), (.8, 1.01), (-.8, 1.01))])
    for a, b in zip(grid, grid[1:]):
        for j in range(6):
            bm.faces.new((a[j], a[(j + 1) % 6], b[(j + 1) % 6], b[j])).material_index = (COPPER, MOSS, COPPER, COPPER, HULL, COPPER)[j]
    for end in (grid[0], grid[-1]):
        bm.faces.new(end).material_index = COPPER
    for k in range(2, M - 1, 2):                   # marks of light down the middle of each ribbon, like lit ports
        q = R(-rad(start + 360 * TURNS * k / M), 4, "Y") @ T((1.135, -3.25 + 7.8 * k / M, 0))
        box(bm, q, (0, 0, 0), (.02, .06, .26), LILAC)
twist = finish(bm, "Core_Twist", core)
rings, surges, covers = [], [], []
for k in range(5):                                 # focusing rings
    bm = bmesh.new()
    lathe(bm, ALONG, [(1.24, -.06), (1.46, -.09), (1.46, .09), (1.24, .06)], 40, COPPER, ring=True)
    for a in GAPS:
        box(bm, R(-rad(a), 4, "Y"), (1.52, 0, 0), (.18, .30, .26), FRAME, .02)
    rings.append(finish(bm, f"Core_Ring_{k + 1}", core, T((0, -2.6 + k * 1.6, 0))))
for k in range(4):                                 # knots of light that travel aft along the column
    bm = bmesh.new()
    lathe(bm, ALONG, [(.38, -.30), (.52, -.10), (.55, 0), (.52, .10), (.38, .30)], 24, LILAC)
    surges.append(finish(bm, f"Core_Surge_{k + 1}", core, T((0, -2.9 + k * 1.95, 0))))
for n, deg in enumerate(COVERS):                   # ribbed covers, the inner halves of the three outside
    bm = bmesh.new()
    q = R(rad(90 - deg), 4, "Y")
    for k in range(9):
        y = -2.75 + k * .78
        arc_slab(bm, q, y, y + .56, 60, 120, 1.78, 1.92, HULL, 12)
        if k < 8:
            arc_slab(bm, q, y + .54, y + .80, 61, 119, 1.80, 1.87, COPPER, 12)
    for a in (59, 121):
        arc_slab(bm, q, -2.8, 4.05, a - 1.6, a + 1.6, 1.75, 1.95, MOSS, 2)
    out = polar(1, deg)
    covers.append((finish(bm, f"Core_Cover_{n + 1}", core, T(out * .12)), out))

# ---- power out: three trunks to the FTL covers, a pair forward along the ship's spine
bm = bmesh.new()
for deg in COVERS:
    q = axis(*polar(1.2, deg, 4.42), polar(1, deg))
    lathe(bm, q, [(.24, 0), (.24, 4.55)], 18, LILAC)
    for k in range(11):
        z = .30 + k * .37
        lathe(bm, q, [(.22, z), (.36, z), (.36, z + .22), (.22, z + .22)], 18, COPPER if k % 3 else HULL, ring=True)
    lathe(bm, q, [(.3, 4.22), (.62, 4.26), (.62, 4.42), (.3, 4.46)], 24, FRAME, ring=True)
for x in (-.24, .24):
    pipe(bm, [(x, -3.75, 1.0), (x, -3.75, 4.35), (x, -HALF - .02, 4.35)], .13, HULL, COPPER, .45)
    beam(bm, I, (x, -3.92, 1.6), (x, -3.92, 4.15), .05, LILAC)
    beam(bm, I, (x, -4.0, 4.18), (x, -HALF, 4.18), .05, LILAC)
finish(bm, "PowerTrunks", core)
# ---- coolant: tanks on the lower deck, pipes out through the wall to the hull's radiators
bm = bmesh.new()
TANKS = ((3.4, 1.7), (3.4, 3.1), (-3.4, 3.1))
for x, y in TANKS:
    e = math.copysign(1, x)
    lathe(bm, T((x, y, 0)), [(.60, 0), (.60, .08), (.5, .12), (.55, .22), (.55, 1.9), (.42, 2.12), (.15, 2.2), (.001, 2.2)], 24, MOSS)
    for z in (.45, 1.65):
        lathe(bm, T((x, y, 0)), [(.53, z), (.59, z), (.59, z + .10), (.53, z + .10)], 24, COPPER, ring=True)
    pipe(bm, [(x, y, 2.1), (x, y, 2.38), (e * 5.0, y, 2.38), (e * 5.55, y, 2.5)], .09, HULL)
    pipe(bm, [(x - e * .45, y, .30), (x - e * .74, y, .30), (x - e * .74, y, -.02)], .09, HULL)       # under the deck, so the aisle stays clear
    pipe(bm, [(e * 1.25, y, -.02), (e * 1.25, y, .95), (e * .9, y, 1.75)], .09, HULL)
    for g in (x - e * .74, e * 1.25):
        lathe(bm, T((g, y, 0)), [(.09, .0), (.18, .0), (.18, .03), (.09, .05)], 20, COPPER, ring=True)
    box(bm, I, (x - e * .56, y, 1.05), (.03, .10, .8), FRAME)
    box(bm, I, (x - e * .58, y, .95), (.02, .06, .55), LILAC)
for e in (-1, 1):                                  # radiator headers along the wall, above the gallery
    for a in (26, 31):
        p = AX @ polar(RAD - .30, a if e > 0 else 180 - a)
        pipe(bm, [p + Vector((0, -5.6, 0)), p + Vector((0, 5.6, 0))], .07, HULL, COPPER, 1.7)
finish(bm, "Coolant", room)
slats = []
for n, (deg, y) in enumerate(((118, -2.2), (118, 1.1), (62, -.4), (62, 2.8))):
    q = on_wall(deg, y, RAD - .16)
    bm = bmesh.new()
    box(bm, q, (0, 0, 0), (1.3, .8, .08), FRAME, .02)
    box(bm, q, (0, 0, -.045), (1.14, .64, .02), SEAM)
    finish(bm, f"Vent_{n + 1}", room)
    for k in range(4):
        bm = bmesh.new()
        box(bm, I, (0, 0, 0), (1.10, .15, .02), HULL)
        slats.append(finish(bm, f"Vent_{n + 1}_Slat_{k + 1}", room, q @ T((0, -.24 + k * .16, -.07))))

# ---------------------------------------------------------------- control station on the starboard gallery, facing the core
DESK = at(-3.35, 1.6, G, 90)
bm = bmesh.new()
slope = T((0, -.52, .86)) @ R(rad(-16), 4, "X")
box(bm, slope, (0, 0, 0), (2.5, .56, .05), HULL, .015)
box(bm, slope, (0, 0, .027), (2.4, .47, .012), SEAM)
box(bm, slope, (0, .27, .012), (2.5, .03, .05), COPPER, .01)
box(bm, I, (0, -.62, .42), (2.3, .28, .78), MOSS, .02)
for k in range(3):                                 # three rising stacks, one for each cover, and the core seen end on
    for j in range(6):
        box(bm, slope, (-1.0 + k * .28, -.16 + j * .05, .035), (.20 - .018 * j, .022, .004), LILAC)
    lathe(bm, slope @ T((.05, 0, .034)), [(.05 + k * .045, 0), (.056 + k * .045, 0), (.056 + k * .045, .003), (.05 + k * .045, .003)], 24, LAMP if k == 1 else LILAC, ring=True)
for k in range(8):
    box(bm, slope, (.36 + k * .095, .10, .04), (.055, .07, .02), HULL if k % 2 else MOSS, .004)
    lathe(bm, slope @ T((.36 + k * .095, -.06, .03)), [(.022, 0), (.022, .03), (.008, .035)], 10, COPPER)
finish(bm, "ControlDesk", room, DESK)
collider("Collision_ControlDesk", room, (0, -.55, .5), (2.5, .56, 1.0), DESK)
spot("Interact_01", room, DESK)
bm = bmesh.new()                                   # chart of the drive behind the watch
w = on_wall(176, 1.6, RAD - .20)
box(bm, w, (0, 0, 0), (1.3, 2.6, .08), FRAME, .02)
box(bm, w, (0, 0, -.045), (1.2, 2.5, .02), SEAM)
for k in range(40):
    for s in (0, math.pi):
        box(bm, w, (.28 * math.sin(2.5 * math.pi * k / 39 + s), -1.1 + 2.2 * k / 39, -.06), (.05, .045, .008), LILAC if s else LAMP)
finish(bm, "DriveChart", room)

# ---------------------------------------------------------------- shutting the drive off by hand: a wheel on the core's own axis line
bm = bmesh.new()
box(bm, I, (0, -4.62, G + .50), (.30, .22, 1.0), HULL, .03)
box(bm, I, (0, -4.62, G + .05), (.50, .40, .10), COPPER, .02)
lathe(bm, axis(0, -4.62, G + 1.12, (0, 1, 0)), [(.16, -.16), (.16, .12), (.07, .14), (.07, .62)], 20, FRAME)
box(bm, I, (.26, -4.70, G + .62), (.16, .05, .32), FRAME, .01)
box(bm, I, (.26, -4.73, G + .62), (.10, .02, .24), RED)
finish(bm, "ShutoffPost", room)
bm = bmesh.new()
lathe(bm, I, [(.36, -.025), (.41, -.025), (.41, .025), (.36, .025)], 32, COPPER, ring=True)
for k in range(3):
    p = Vector((math.cos(rad(90 + 120 * k)), math.sin(rad(90 + 120 * k)), 0))
    beam(bm, I, (0, 0, 0), p * .38, .035, COPPER)
    lathe(bm, T(p * .385), [(.03, -.03), (.035, .04), (.02, .12), (.001, .125)], 12, MOSS)
lathe(bm, I, [(.08, -.03), (.08, .05), (.05, .07), (.001, .07)], 20, RED)
wheel = finish(bm, "Shutoff_Wheel", room, T((0, -4.82, G + 1.12)) @ R(rad(90), 4, "X"))
collider("Collision_Shutoff", room, (0, -4.68, G + .77), (.84, .42, 1.54))
spot("Interact_02", room, at(0, -5.36, G, 180))

# ---------------------------------------------------------------- spare parts and tools, on the lower deck
bm = bmesh.new()
box(bm, I, (-3.95, -2.6, .92), (.80, 3.0, .06), COPPER, .015)
for y in (-3.95, -2.6, -1.25):
    box(bm, I, (-3.95, y, .45), (.70, .08, .88), HULL, .02)
for k in range(4):
    box(bm, I, (-3.62, -3.63 + k * .69, .62), (.05, .60, .42), MOSS, .01)
    box(bm, I, (-3.585, -3.63 + k * .69, .72), (.02, .24, .03), COPPER)
board = T((-4.66, -2.6, 1.66)) @ R(rad(98), 4, "Y")                        # tool board; local Z faces the room, local X runs down
box(bm, board, (0, 0, 0), (1.0, 2.9, .05), FRAME, .015)
for k in range(9):                                 # tools in clips, longest first
    y, l = -1.25 + k * .31, .62 - .045 * k
    beam(bm, board, (-.30, y, .05), (-.30 + l, y, .05), .032, COPPER if k % 2 else HULL)
    box(bm, board, (-.27, y, .055), (.10, .10 + .02 * (k % 3), .035), HULL if k % 3 else MOSS, .008)
box(bm, I, (-4.35, -2.6, 2.42), (.10, 2.6, .04), LAMP)
lathe(bm, T((-3.92, -3.4, .95)), [(.22, 0), (.22, .05), (.12, .07), (.12, .16), (.17, .18), (.17, .24), (.001, .24)], 20, HULL)        # a pump head being mended
lathe(bm, T((-3.80, -2.75, .955)), [(.13, 0), (.17, 0), (.17, .05), (.13, .05)], 24, COPPER, ring=True)
box(bm, I, (-3.95, -1.9, 1.01), (.34, .46, .12), MOSS, .02)
for k in range(3):                                 # spare focusing rings, racked upright
    lathe(bm, T((-3.75, .15 + k * .26, .90)) @ ALONG, [(.58, -.04), (.70, -.05), (.70, .05), (.58, .04)], 32, COPPER, ring=True)
for x in (-4.2, -3.3):
    box(bm, I, (x, .41, .12), (.10, .95, .24), FRAME, .02)
    for y in (-.05, .87):
        beam(bm, I, (x, y, .1), (x, y, 1.0), .05, FRAME)
for y, z, c in ((1.35, .30, HULL), (2.05, .30, MOSS), (1.70, .88, HULL)):
    box(bm, I, (-3.85, y, z), (.72, .66, .56), c, .03)
    box(bm, I, (-3.48, y, z + .05), (.02, .30, .05), COPPER)
finish(bm, "Workshop", room)
collider("Collision_Bench", room, (-4.0, -2.6, .5), (.95, 3.0, 1.0))
collider("Collision_Spares", room, (-3.8, 1.15, .75), (1.1, 2.6, 1.5))
spot("Interact_03", room, at(-3.05, -2.6, 0, -90))
bm = bmesh.new()                                   # coolant valves on the port tanks
for x, y in TANKS[:2]:
    q = T((x - .66, y, 1.42)) @ R(rad(-90), 4, "Y")
    lathe(bm, q, [(.05, -.12), (.05, .06)], 12, FRAME)
    lathe(bm, q, [(.13, .04), (.165, .04), (.165, .07), (.13, .07)], 20, COPPER, ring=True)
    for a in range(3):
        beam(bm, q @ R(a * math.pi / 3, 4, "Z"), (-.14, 0, .055), (.14, 0, .055), .02, COPPER)
finish(bm, "Valves", room)
spot("Interact_04", room, at(2.15, 1.7, 0, 90))

# ---------------------------------------------------------------- lights that change
whites, reds = [], []
for n, (deg, y) in enumerate(((132, -3.6), (132, 0), (132, 3.6), (48, -3.6), (48, 0), (48, 3.6))):
    q = on_wall(deg, y, RAD - .17)
    bm = bmesh.new()
    box(bm, I, (0, 0, .03), (.30, 1.9, .06), FRAME, .015)
    finish(bm, f"LightHousing_{n + 1}", room, q)
    bm = bmesh.new()
    box(bm, I, (0, 0, 0), (.20, 1.8, .03), LAMP)
    whites.append(finish(bm, f"RoomLight_{n + 1}", room, q @ T((0, 0, -.015))))
for n, p in enumerate(((-2.42, -4.62, G + 1.12), (2.42, -4.62, G + 1.12), (-2.42, 5.6, G + 1.12), (2.42, 5.6, G + 1.12), (-2.5, .20, 1.9), (2.5, .20, 1.9))):
    bm = bmesh.new()
    lathe(bm, T(p), [(.09, -.05), (.09, .02), (.06, .03), (.001, .03)], 16, FRAME)
    finish(bm, f"WarningBase_{n + 1}", room)
    bm = bmesh.new()
    lathe(bm, I, [(.065, 0), (.065, .10), (.04, .15), (.001, .165)], 16, RED)
    box(bm, I, (.09, 0, .07), (.10, .04, .10), RED)
    reds.append(finish(bm, f"Core_Warning_{n + 1}", room, T(Vector(p) + Vector((0, 0, .02)))))

# ---------------------------------------------------------------- clips
twist.rotation_mode = "XYZ"
turn = lambda keys: [(f, (0, rad(a), 0)) for f, a in keys]
thick = lambda s: Vector((s, 1, s))
one, off = Vector((1, 1, 1)), Vector((.001, .001, .001))
for r in reds:                                     # dark until a warning: the lamp shrinks into its base
    r.scale = off
# Core_Idle, 8 s: half a turn brings the pair of ribbons back onto itself, and each knot of light moves into the next one's place
animate(twist, "rotation_euler", turn([(0, 0), (240, 180)]), "Core_Idle", "LINEAR")
for k, s in enumerate(surges):
    a = s.location.copy()
    animate(s, "location", [(0, a), (240, a + Vector((0, 1.95 if k < 3 else 1.2, 0)))], "Core_Idle", "LINEAR")
    if k in (0, 3):
        animate(s, "scale", [(0, off if k == 0 else one), (240, one if k == 0 else off)], "Core_Idle", "LINEAR")
animate(column, "scale", [(0, one), (60, thick(1.10)), (120, one), (180, thick(1.10)), (240, one)], "Core_Idle")
# Core_Charge, 5 s, the same length as the ship's FTL_Charge
animate(twist, "rotation_euler", turn([(0, 0), (30, 20), (60, 90), (90, 260), (120, 540), (150, 900)]), "Core_Charge")
animate(column, "scale", [(0, one), (60, thick(1.25)), (120, thick(1.75)), (138, thick(2.05)), (150, thick(1.9))], "Core_Charge")
for k, r in enumerate(rings):
    a, b = r.location.copy(), r.location + Vector((0, .42, 0))
    animate(r, "location", [(0, a), (40 + k * 8, a), (100 + k * 6, b), (150, b)], "Core_Charge")
for k, s in enumerate(surges):
    a = s.location.copy()
    animate(s, "scale", [(0, one), (110, Vector((2.0, 1.6, 2.0))), (150, Vector((2.1, 2.4, 2.1)))], "Core_Charge")
    animate(s, "location", [(0, a), (150, Vector((0, .3 * a.y + 1.6, 0)))], "Core_Charge")
for c, out in covers:
    animate(c, "location", [(0, out * .12), (70, out * .30), (150, out * .34)], "Core_Charge")
# Core_Shutdown, 4 s: the wheel turns, the covers come in, the light sinks
q0 = wheel.matrix_basis.to_quaternion()
wheel.rotation_mode = "QUATERNION"
wheel.rotation_quaternion = q0
animate(wheel, "rotation_quaternion", [(f, q0 @ R(rad(-a), 3, "Z").to_quaternion()) for f, a in ((0, 0), (12, 90), (24, 180), (36, 270), (45, 300))], "Core_Shutdown")
animate(twist, "rotation_euler", turn([(0, 0), (30, 22), (60, 38), (90, 45), (120, 45)]), "Core_Shutdown")
animate(column, "scale", [(0, one), (30, one), (75, thick(.35)), (110, thick(.10)), (120, thick(.10))], "Core_Shutdown")
for k, s in enumerate(surges):
    animate(s, "scale", [(0, one), (30 + k * 10, one), (55 + k * 10, off), (120, off)], "Core_Shutdown")
for c, out in covers:
    animate(c, "location", [(0, out * .12), (45, out * .12), (105, out * -.12), (120, out * -.12)], "Core_Shutdown")
# Core_Breach_Warning, 4 s, loops: white lights sink, red beacons turn, rings hunt, vents stand open
for w_ in whites:
    animate(w_, "scale", [(0, Vector((.25, 1, 1))), (120, Vector((.25, 1, 1)))], "Core_Breach_Warning")
for r in reds:
    r.rotation_mode = "XYZ"
    animate(r, "scale", [(0, one * 1.5), (120, one * 1.5)], "Core_Breach_Warning")
    animate(r, "rotation_euler", [(0, (0, 0, 0)), (120, (0, 0, rad(720)))], "Core_Breach_Warning", "LINEAR")
animate(twist, "rotation_euler", turn([(0, 0), (14, 34), (22, 28), (44, 86), (52, 78), (78, 140), (86, 133), (120, 180)]), "Core_Breach_Warning")
animate(column, "scale", [(f, thick(s)) for f, s in ((0, 1), (10, 1.7), (18, .8), (34, 1.5), (46, .7), (62, 1.9), (76, .9), (92, 1.6), (104, .75), (120, 1))], "Core_Breach_Warning")
for k, r in enumerate(rings):
    a = r.location.copy()
    animate(r, "location", [(f, a + Vector((0, .10 * math.sin(f * .9 + k * 2) if 0 < f < 120 else 0, 0))) for f in range(0, 121, 10)], "Core_Breach_Warning")
for v in slats:
    q = v.matrix_basis.to_quaternion()
    v.rotation_mode = "QUATERNION"
    v.rotation_quaternion = q
    o = q @ R(rad(62), 3, "X").to_quaternion()
    animate(v, "rotation_quaternion", [(0, o), (120, o)], "Core_Breach_Warning")

# ---------------------------------------------------------------- doors and collision
pressure_door(room, 1, 0, -HALF - .10, G, 180)     # to the spine corridor
pressure_door(room, 2, 0, -HALF - .10, 0, 180)     # to the machinery deck
collider("Collision_Floor", room, (0, 0, -.1), (9.0, 12.2, .2))
for n, ((x, y), (w, d)) in enumerate(plates):
    collider(f"Collision_Gallery_{n + 1}", room, (x, y, G - .1), (w, d, .2))
collider("Collision_Stairs", room, (0, 0, -.06), (1.0, math.hypot(RUN, G), .12), T(((SX0 + SX1) / 2, SY0 + RUN / 2, G / 2)) @ R(-math.atan2(G, RUN), 4, "X"))
for k in range(12):
    collider(f"Collision_Shell_{k + 1:02d}", room, (0, 0, RAD + .1), (3.12, 12.2, .2), AX @ R(rad(k * 30), 4, "Y"))
collider("Collision_Wall_Aft", room, (0, HALF + .1, AZ), (11.6, .2, 11.6))
for name, x0, x1, z0, z1 in (("A", -5.8, -.62, -.2, 9.2), ("B", .62, 5.8, -.2, 9.2), ("C", -.62, .62, 2.24, G), ("D", -.62, .62, G + 2.24, 9.2)):
    collider(f"Collision_Wall_Bow_{name}", room, ((x0 + x1) / 2, -HALF - .1, (z0 + z1) / 2), (x1 - x0, .2, z1 - z0))
collider("Collision_Core", room, (0, .95, AZ), (3.5, 10.2, 3.4))
collider("Collision_CoreCradle", room, (0, .95, .9), (3.3, 9.4, 1.8))
for n, (x, y) in enumerate(TANKS):
    collider(f"Collision_Tank_{n + 1}", room, (x, y, 1.1), (1.24, 1.24, 2.2))
for e, side in ((-1, "Star"), (1, "Port")):
    collider(f"Collision_Trunk_{side}", room, (e * 3.4, 4.5, 1.2), (2.6, .9, 2.4))
export(room, "second_memory_engine_room.glb")

# ---------------------------------------------------------------- pictures
play(room)
people = [person("Console", .4, DESK), person("Idle", .3, at(.95, -5.35, G, 160)), person("Talk", .35, at(1.95, .4, .004, 30)), person("Walk", .3, at(4.85, 3.2, G, 0))]
report(room, people)
studio((.035, .032, .045))
for y in (-3.6, 0, 3.6):
    for e in (-1, 1):
        light((e * 3.3, y, 7.2), 120, 1.6, (1, .88, .72), (-e * .3, 0, -1))
        light((e * 3.6, y, 2.5), 60, .9, (1, .85, .68))
glow = [light((e * 1.3, y, 3.5), 26, 1.4, (.62, .45, 1), (e, 0, 0)) for y in (-2, 1, 3.6) for e in (-1, 1)]
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "second_memory_engine_room.blend"))
shoot("62_engine_room", (4.55, -5.35, 5.2), (-1.3, 2.2, 2.7), 17)
play(room, "Core_Charge", 126)
for g in glow:
    g.data.energy = 85
shoot("63_engine_core", (-3.1, -4.9, 4.75), (.35, 1.0, 3.3), 21)
print("BUILD OK")
