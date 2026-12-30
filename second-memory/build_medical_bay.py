"""Builds the medical bay of the Second Memory: a warm, quiet ward where everything opens from one round of care.

Run:  blender --background --factory-startup --python build_medical_bay.py -- [--final]
Needs room_kit.py, build_ship.py and lorune_crew.glb beside it.

Writes second_memory_medical_bay.glb and .blend, renders/64 and 65. The origin is the middle of the floor, bow along -Y.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from room_kit import *

XW, YW, H = 4.7, 3.1, 2.95
room = empty("SecondMemoryMedicalBay")
kit.MATS.append(kit.material("Ward floor", (.30, .27, .21), rough=.7))
WARD = len(kit.MATS) - 1
BOW_X, AFT_X = -.9, 1.35
QX, QY = -1.9, .25                                 # the quiet room fills the corner x < QX, y > QY

# ---------------------------------------------------------------- shell
bm = bmesh.new()
box(bm, I, (0, 0, -.05), (2 * XW, 2 * YW, .10), WARD)
finish(bm, "Floor", room)
bm = bmesh.new()
for x in (-2.6, 0, 2.6):                           # floor inlays lead from the doors to the beds
    box(bm, I, (x, -.9, .002), (.05, 3.6, .006), COPPER)
box(bm, I, (.4, -.9, .003), (4.4, .05, .006), COPPER)
finish(bm, "FloorInlay", room)
bm = bmesh.new()
for e in (-1, 1):
    box(bm, I, (e * (XW + .10), 0, H / 2), (.20, 2 * YW + .4, H + .2), HULL)
    box(bm, I, (e * (XW - .015), 0, .50), (.03, 2 * YW, 1.0), MOSS)
    box(bm, I, (e * (XW - .02), 0, 1.02), (.05, 2 * YW, .05), COPPER, .01)
    beam(bm, I, (e * (XW - .02), -YW, H - .04), (e * (XW - .02), YW, H - .04), .30, HULL)
finish(bm, "Walls_Side", room)
for e, side, door in ((-1, "Bow", BOW_X), (1, "Aft", AFT_X)):
    bm = bmesh.new()
    y = e * (YW + .10)
    for a, b in ((-XW, door - .61), (door + .61, XW)):
        box(bm, I, ((a + b) / 2, y, H / 2), (b - a, .20, H + .2), HULL)
        a, b = a + (.06 if a > -XW else 0), b - (.06 if b < XW else 0)
        box(bm, I, ((a + b) / 2, e * (YW - .015), .50), (b - a - .12, .03, 1.0), MOSS)
        box(bm, I, ((a + b) / 2, e * (YW - .02), 1.02), (b - a - .12, .05, .05), COPPER, .01)
    box(bm, I, (door, y, (2.21 + H + .1) / 2), (1.22, .20, H + .1 - 2.21), HULL)
    finish(bm, f"Wall_{side}", room)
bm = bmesh.new()
box(bm, I, (0, 0, H + .05), (2 * XW, 2 * YW, .10), HULL)
for x in (-3.3, -1.1, 1.1, 3.3):                   # broad soft light instead of points
    for y in (-1.6, 1.5):
        box(bm, I, (x, y, H - .02), (1.5, 1.9, .05), MOSS, .02)
        box(bm, I, (x, y, H - .045), (1.36, 1.76, .02), LINEN)
        for s in (-1, 1):
            box(bm, I, (x + s * .60, y, H - .06), (.07, 1.70, .02), LAMP)
finish(bm, "Ceiling", room)


# ---------------------------------------------------------------- beds. Local +Y is the head
def bed(name, m, length=2.0, width=.84, wide=False):
    bm = bmesh.new()
    top = .62
    box(bm, I, (0, 0, .22), (width * .55, length * .62, .36), MOSS, .04)
    box(bm, I, (0, 0, .03), (width * .70, length * .72, .06), FRAME, .02)
    box(bm, I, (0, 0, .46), (width, length, .10), HULL, .03)
    if wide:                                       # split mattress: tails, wings or an unusual back fit the gap; sides fold down
        for e in (-1, 1):
            box(bm, I, (e * width * .26, 0, top - .055), (width * .40, length - .06, .13), LINEN, .05)
            box(bm, I, (e * (width / 2 + .16), -.1, .50), (.28, length * .6, .05), LINEN, .02)
            beam(bm, I, (e * width * .30, -.1, .38), (e * (width / 2 + .22), -.1, .47), .05, COPPER)
    else:
        box(bm, I, (0, 0, top - .055), (width - .06, length - .06, .13), LINEN, .05)
    box(bm, I, (0, length / 2 - .24, top + .035), (width * .62, .34, .10), LINEN, .045)
    for e in (-1, 1):                              # low side rails
        for y in (.05, .55):
            beam(bm, I, (e * (width / 2 + .01), y, .50), (e * (width / 2 + .01), y, .76), .025, FRAME)
        if not wide:
            beam(bm, I, (e * (width / 2 + .01), .02, .76), (e * (width / 2 + .01), .58, .76), .035, COPPER)
    box(bm, I, (0, length / 2 + .02, .72), (width + .06, .07, .70), HULL, .03)
    box(bm, I, (0, length / 2 - .02, 1.05), (width + .06, .10, .04), COPPER, .015)
    finish(bm, name, room, m)
    collider("Collision_" + name, room, (0, 0, .42), (width + (.55 if wide else .06), length + .1, .84), m)
    rest = spot(name.replace("Bed", "BedRest"), room, m @ T((0, -length / 2 + .12, top + .10)) @ R(rad(-90), 4, "X"))
    return rest


def bedside(m, seed, width=1.0):
    """What is on the wall behind a head: a reading light, the patient's record as layered lines, three quiet readings."""
    bm = bmesh.new()
    box(bm, I, (0, 0, 1.62), (width + .5, .06, .86), MOSS, .02)
    box(bm, I, (0, -.03, 1.23), (width + .5, .12, .04), COPPER, .01)
    face = T((-.30, -.035, 1.88)) @ R(rad(90), 4, "X")
    box(bm, face, (0, -.20, .0), (.66, .52, .02), SEAM)
    lines(bm, face @ T((0, 0, .013)), 8, .56, seed)
    for k in range(3):
        g = T((.36, -.035, 1.92 - k * .19)) @ R(rad(90), 4, "X")
        box(bm, g, (0, 0, 0), (.46, .15, .02), SEAM)
        for j in range(12):
            h = .02 + .035 * abs(math.sin(j * (.8 + .3 * k) + seed))
            box(bm, g, (-.19 + j * .034, 0, .013), (.014, h, .005), LILAC)
    beam(bm, I, (.0, -.02, 2.12), (.0, -.34, 2.20), .035, COPPER)
    box(bm, I, (0, -.40, 2.19), (.42, .12, .04), HULL, .015)
    box(bm, I, (0, -.40, 2.165), (.36, .08, .02), LAMP)
    finish(bm, f"Bedside_{seed}", room, m)


HEAD = XW - 1.10
bed("Bed_01", at(HEAD, -2.45, 0, -90))
bed("Bed_02", at(HEAD, -.30, 0, -90))
bed("Bed_03_Visitors", at(XW - 1.33, 1.95, 0, -90), 2.45, 1.12, True)
for n, y in enumerate((-2.45, -.30, 1.95)):
    bedside(at(XW - .05, y, 0, -90), n + 1, 1.0)
chair(room, "FriendChair_01", at(3.05, -1.37, 0, 0))                  # a friend sits beside the bed, not across the room
chair(room, "FriendChair_02", at(3.05, .78, 0, 0))
spot("Seat_02", room, at(3.05, -1.37, .022, 0))
spot("Seat_03", room, at(3.05, .78, .022, 0))
bm = bmesh.new()                                   # between the beds: shelves of living plants
for y in (-1.37, .78):
    box(bm, I, (XW - .15, y, 1.25), (.26, .62, .04), COPPER, .01)
    for k in range(3):
        p = (XW - .15, y - .20 + k * .20, 1.27)
        lathe(bm, T(p), [(.05, 0), (.07, .11), (.055, .11), (.001, .09)], 12, HULL)
        for j in range(7):
            a = j * 2.4 + k
            l = .10 + .03 * (j % 3)
            beam(bm, I, (p[0], p[1], p[2] + .09), (p[0] + l * .6 * math.cos(a), p[1] + l * .6 * math.sin(a), p[2] + .12 + l), .022, MOSS)
finish(bm, "Plants", room)

# ---------------------------------------------------------------- treatment bed with a scanner arch, in the bow starboard corner
CARE = at(-3.25, -1.72, 0, 90)                     # head toward starboard
bm = bmesh.new()
lathe(bm, I, [(.42, 0), (.42, .05), (.24, .09), (.20, .60), (.30, .66)], 28, FRAME)
box(bm, I, (0, 0, .72), (.78, 2.10, .10), HULL, .04)
box(bm, I, (0, 0, .80), (.70, 2.02, .10), LINEN, .045)
box(bm, I, (0, .80, .87), (.44, .30, .08), LINEN, .035)
for e in (-1, 1):
    box(bm, I, (e * .40, 0, .72), (.03, 2.0, .05), COPPER, .01)
    box(bm, I, (e * .72, 0, .015), (.14, 2.6, .03), FRAME, .01)               # floor rails the arch runs on
    box(bm, I, (e * .72, 0, .034), (.03, 2.5, .012), COPPER)
finish(bm, "TreatmentBed", room, CARE)
collider("Collision_TreatmentBed", room, (0, 0, .44), (.86, 2.1, .88), CARE)
spot("BedRest_04", room, CARE @ T((0, -.88, .95)) @ R(rad(-90), 4, "X"))
bm = bmesh.new()
arc_slab(bm, T((0, 0, 1.0)), -.11, .11, 0, 180, .66, .78, HULL, 28)
arc_slab(bm, T((0, 0, 1.0)), -.13, -.10, 0, 180, .68, .80, COPPER, 28)
arc_slab(bm, T((0, 0, 1.0)), -.035, .035, 12, 168, .635, .665, LILAC, 28)
for e in (-1, 1):
    box(bm, I, (e * .72, 0, .52), (.12, .22, .98), HULL, .02)
    box(bm, I, (e * .72, 0, .07), (.16, .34, .09), MOSS, .02)
START, END = .92, -.92                             # parked at the head, clear of whoever stands beside the bed
arch = finish(bm, "Scanner", room, CARE @ T((0, START, 0)))
for e in (-1, 1):
    collider("Collision_Scanner_" + ("A" if e < 0 else "B"), arch, (e * .72, 0, .55), (.16, .34, 1.05))
a, b = arch.location.copy(), CARE @ Vector((0, END, 0))
animate(arch, "location", [(0, a), (12, a), (84, b), (96, b), (168, a), (180, a)], "Scanner_Sweep")
bm = bmesh.new()                                   # what the scanner sees, on an arm at the head
beam(bm, I, (-.62, 1.33, 0), (-.62, 1.33, 1.75), .06, FRAME)
beam(bm, I, (-.62, 1.33, 1.72), (-.25, 1.22, 1.80), .05, COPPER)
s = T((-.05, 1.20, 1.80)) @ R(rad(72), 4, "X")
box(bm, s, (0, 0, 0), (.96, .54, .04), HULL, .015)
box(bm, s, (0, 0, .021), (.90, .48, .01), SEAM)
for k in range(30):                                # a figure in slices, the way the arch reads it
    u = k / 29
    w = .035 + .055 * math.exp(-((u - .30) / .12) ** 2) + .035 * math.exp(-((u - .06) / .05) ** 2) + .02 * (1 - u)
    box(bm, s, (-.38 + .76 * u, 0, .030), (.012, 2 * w, .006), LILAC if k % 5 else LAMP)
finish(bm, "ScannerDisplay", room, CARE)
spot("Interact_01", room, at(-2.55, -.75, 0, 0))

# ---------------------------------------------------------------- quiet room: glass walls, a sliding door, a surgery table
bm = bmesh.new()
DOOR_A, DOOR_B = .70, 1.75                         # opening in the wall that faces the ward
for p in ((QX, QY), (QX, DOOR_A - .04), (QX, DOOR_B + .04), (QX, YW - .03), (-3.3, QY), (-XW + .03, QY)):
    box(bm, I, (*p, H / 2), (.08, .08, H), COPPER, .01)
for z, h in ((.05, .10), (2.25, .08), (H - .06, .12)):
    box(bm, I, ((QX - XW) / 2, QY, z), (XW + QX, .08, h), HULL)
    if z > 1:
        box(bm, I, (QX, (QY + YW) / 2, z), (.08, YW - QY, h), HULL)
for a, b in ((QY, DOOR_A), (DOOR_B, YW)):
    box(bm, I, (QX, (a + b) / 2, .05), (.08, b - a, .10), HULL)
box(bm, I, ((QX - XW) / 2, QY, .55), (XW + QX - .1, .05, .9), MOSS)
box(bm, I, (QX, (DOOR_B + YW) / 2, .55), (.05, YW - DOOR_B - .1, .9), MOSS)
finish(bm, "QuietRoom_Frame", room)
bm = bmesh.new()
box(bm, I, ((QX - 3.3) / 2, QY, 1.60), (3.3 + QX - .08, .02, 1.22), CLEAR)
box(bm, I, ((-3.3 - XW) / 2, QY, 1.60), (XW - 3.3 - .08, .02, 1.22), CLEAR)
box(bm, I, (QX, (DOOR_B + YW) / 2, 1.60), (.02, YW - DOOR_B - .1, 1.22), CLEAR)
finish(bm, "QuietRoom_Glass", room)
bm = bmesh.new()
W2 = DOOR_B - DOOR_A
for y in (-W2 / 2 + .03, W2 / 2 - .03):
    box(bm, I, (0, y, 1.10), (.05, .06, 2.16), COPPER, .008)
for z in (.06, 1.0, 2.15):
    box(bm, I, (0, 0, z), (.05, W2 - .06, .08), HULL)
box(bm, I, (0, 0, .53), (.03, W2 - .1, .86), MOSS)
box(bm, I, (0, 0, 1.57), (.02, W2 - .1, 1.08), CLEAR)
box(bm, I, (.04, -W2 / 2 + .10, 1.10), (.03, .03, .30), COPPER)
quiet = finish(bm, "QuietDoor", room, T((QX + .09, (DOOR_A + DOOR_B) / 2, 0)))
collider("Collision_QuietDoor", quiet, (0, 0, 1.1), (.06, W2, 2.2))
p = quiet.location.copy()
animate(quiet, "location", [(0, p), (30, p + Vector((0, W2 + .06, 0)))], "QuietDoor_Open")
bm = bmesh.new()
C = Vector((-3.35, 1.85, 0))
lathe(bm, T(C), [(.34, 0), (.34, .05), (.16, .08), (.14, .72), (.24, .78)], 24, FRAME)
box(bm, T(C), (0, 0, .84), (.66, 1.90, .09), HULL, .03)
box(bm, T(C), (0, 0, .91), (.58, 1.84, .07), LINEN, .03)
lathe(bm, T(C + Vector((0, 0, 2.15))), [(.001, .10), (.34, .08), (.40, .02), (.36, 0), (.001, 0)], 28, HULL)          # wide lamp without glare
lathe(bm, T(C + Vector((0, 0, 2.145))), [(.10, 0), (.30, 0), (.30, .008), (.10, .008)], 28, LAMP, ring=True)
beam(bm, I, C + Vector((0, 0, 2.22)), C + Vector((0, 0, H)), .07, COPPER)
for k in range(3):                                 # cabinets along the starboard wall
    box(bm, I, (-XW + .22, .85 + k * .78, .46), (.42, .74, .88), HULL, .02)
    box(bm, I, (-XW + .44, .85 + k * .78, .72), (.02, .30, .03), COPPER)
box(bm, I, (-XW + .23, 1.63, .92), (.46, 2.36, .04), COPPER, .01)
for k in range(4):
    lathe(bm, T((-XW + .22, .75 + k * .24, .94)), [(.055, 0), (.055, .15), (.03, .17), (.001, .17)], 14, (LINEN, MOSS, HULL, COPPER)[k])
box(bm, I, (-XW + .20, 2.2, 1.0), (.26, .60, .10), FRAME, .015)               # covered instrument case
box(bm, I, (-XW + .20, 2.2, 1.055), (.22, .54, .02), LINEN, .008)
finish(bm, "Surgery", room)
collider("Collision_SurgeryTable", room, (C.x, C.y, .48), (.70, 1.94, .96))
collider("Collision_Cabinets", room, (-XW + .24, 1.63, .48), (.48, 2.4, .96))
collider("Collision_QuietWall_A", room, ((QX - XW) / 2, QY, H / 2), (XW + QX, .10, H))
collider("Collision_QuietWall_B", room, (QX, (QY + DOOR_A) / 2, H / 2), (.10, DOOR_A - QY, H))
collider("Collision_QuietWall_C", room, (QX, (DOOR_B + YW) / 2, H / 2), (.10, YW - DOOR_B, H))
spot("Interact_04", room, at(-2.60, 1.85, 0, -90))

# ---------------------------------------------------------------- medic's station, with every bed in sight
DESK = at(-.62, 2.42, 0, 0)
bm = bmesh.new()
slope = T((0, -.58, .80)) @ R(rad(-12), 4, "X")
box(bm, slope, (0, 0, 0), (1.5, .58, .05), HULL, .015)
box(bm, slope, (-.30, .02, .027), (.74, .42, .012), SEAM)
for k in range(4):                                 # one small ring for each bed
    lathe(bm, slope @ T((-.55 + k * .17, .10, .034)), [(.045, 0), (.056, 0), (.056, .004), (.045, .004)], 20, LAMP if k == 3 else LILAC, ring=True)
lines(bm, slope @ T((-.30, 0, .036)), 4, .62, 5)
for k in range(5):
    box(bm, slope, (.24 + k * .09, .10, .035), (.055, .07, .02), HULL if k % 2 else MOSS, .004)
for x in (-.62, .62):
    box(bm, I, (x, -.62, .37), (.08, .44, .74), MOSS, .02)
box(bm, I, (.42, -.62, .85), (.20, .15, .035), COPPER, .008)
finish(bm, "MedicDesk", room, DESK)
collider("Collision_MedicDesk", room, (0, -.58, .42), (1.5, .58, .84), DESK)
chair(room, "MedicChair", DESK)
spot("Seat_01", room, DESK @ T((0, 0, .022)))
spot("Interact_03", room, at(-.62, 1.10, 0, 180))
bm = bmesh.new()                                   # the ward book: every healer writes over the last, and nothing is erased
q = T((-.62, YW - .05, 1.72)) @ R(rad(90), 4, "X")
box(bm, q, (0, 0, 0), (1.7, .90, .05), FRAME, .02)
box(bm, q, (0, 0, .027), (1.6, .80, .01), SEAM)
for seed, x, y in ((1, -.42, .32), (2, .38, .30), (4, -.02, .22)):
    lines(bm, q @ T((x, y, .035)), 11, .70, seed)
finish(bm, "WardBook", room)

# ---------------------------------------------------------------- supplies and washing, along the bow wall
bm = bmesh.new()
box(bm, I, (1.25, -YW + .24, .45), (2.1, .46, .86), HULL, .02)
box(bm, I, (1.25, -YW + .25, .90), (2.14, .50, .05), COPPER, .012)
for k in range(4):
    box(bm, I, (.46 + k * .525, -YW + .475, .46), (.49, .02, .76), MOSS, .008)
    box(bm, I, (.46 + k * .525, -YW + .49, .76), (.20, .02, .025), COPPER)
lathe(bm, T((.55, -YW + .27, .93)), [(.19, 0), (.21, .0), (.21, .04), (.18, .04), (.13, .01), (.001, .008)], 24, HULL)
pipe(bm, [(.55, -YW + .06, .92), (.55, -YW + .06, 1.20), (.55, -YW + .22, 1.20)], .018, COPPER, COPPER, .5)
box(bm, I, (1.25, -YW + .13, 1.92), (2.1, .26, .80), FRAME, .02)
for r in range(2):
    box(bm, I, (1.25, -YW + .20, 1.60 + r * .38), (2.0, .20, .02), HULL)
    for k in range(9):
        x = .36 + k * .222
        z = 1.61 + r * .38
        if (k + r) % 3:
            box(bm, I, (x, -YW + .22, z + .10), (.15, .15, .20), (HULL, MOSS, LINEN)[(k * 2 + r) % 3], .015)
        else:
            lathe(bm, T((x, -YW + .22, z)), [(.05, 0), (.05, .18), (.025, .21), (.001, .21)], 12, COPPER)
box(bm, I, (1.25, -YW + .26, 2.27), (2.0, .03, .03), LAMP)
finish(bm, "Supplies", room)
collider("Collision_Supplies", room, (1.25, -YW + .25, .47), (2.14, .52, .94))
collider("Collision_Shelf", room, (1.25, -YW + .14, 1.92), (2.1, .30, .82))
spot("Interact_02", room, at(1.25, -2.0, 0, 0))

# ---------------------------------------------------------------- doors and collision
pressure_door(room, 1, BOW_X, -YW - .10, 0, 180)
pressure_door(room, 2, AFT_X, YW + .10, 0, 0)
collider("Collision_Floor", room, (0, 0, -.1), (2 * XW, 2 * YW, .2))
collider("Collision_Ceiling", room, (0, 0, H + .1), (2 * XW, 2 * YW, .2))
for e, side in ((-1, "Star"), (1, "Port")):
    collider("Collision_Wall_" + side, room, (e * (XW + .1), 0, H / 2), (.2, 2 * YW, H))
for e, side, door in ((-1, "Bow", BOW_X), (1, "Aft", AFT_X)):
    for part, a, b in (("A", -XW, door - .62), ("B", door + .62, XW)):
        collider(f"Collision_Wall_{side}_{part}", room, ((a + b) / 2, e * (YW + .1), H / 2), (b - a, .2, H))
    collider(f"Collision_Wall_{side}_C", room, (door, e * (YW + .1), (2.24 + H) / 2), (1.24, .2, H - 2.24))
export(room, "second_memory_medical_bay.glb")

# ---------------------------------------------------------------- pictures
play(room)
patient = person("Idle", .2, CARE @ T((0, -.88, .95)) @ R(rad(-90), 4, "X"), resting=True)
friend, sick = person("Seated", .3, at(3.05, -1.37, .022, 0)), person("Idle", .6, at(HEAD, -2.45, 0, -90) @ T((0, -.88, .73)) @ R(rad(-90), 4, "X"), resting=True)
medic = person("Console", .4, at(-2.62, -.70, 0, 0))
writer = person("Seated", .5, DESK @ T((0, 0, .022)))
report(room, [friend, medic, writer])


def blanket(m, top, mat):
    """A rounded cover over a lying figure, feet to chest. For the pictures only."""
    bm = bmesh.new()
    rows, n = [], 14
    for k in range(17):
        y = -1.0 + max(0, k - 1) * .092
        hump = 0 if k == 0 else .30 if k < 4 else .335
        rows.append([bm.verts.new(m @ Vector((-.37 + .74 * j / n, y, top + .01 + hump * max(0, 1 - abs(2 * j / n - 1) ** 3.2)))) for j in range(n + 1)])
    for a, b in zip(rows, rows[1:]):
        for j in range(n):
            f = bm.faces.new((a[j], a[j + 1], b[j + 1], b[j]))
            f.material_index, f.smooth = mat, True
    ob = finish(bm, "Picture blanket", None)
    ob.modifiers.new("Thick", "SOLIDIFY").thickness = .02
    return ob


blanket(at(HEAD, -2.45, 0, -90), .63, CLOTH)
blanket(CARE, .86, CLOTH)
studio((.24, .22, .20))
for x in (-3.3, -1.1, 1.1, 3.3):
    for y in (-1.6, 1.5):
        light((x, y, H - .10), 40, 1.3, (1, .90, .78))
for y in (-2.45, -.30, 1.95):
    light((XW - .5, y, 2.1), 5, .35, (1, .82, .62), (-.3, 0, -1))
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "second_memory_medical_bay.blend"))
shoot("64_medical_bay", (1.75, 2.75, 2.35), (-.7, -1.9, .70), 15)
play(room, "Scanner_Sweep", 52)
shoot("65_medical_bed", (-1.55, -2.75, 1.85), (-3.45, -1.45, .95), 22)
print("BUILD OK")
