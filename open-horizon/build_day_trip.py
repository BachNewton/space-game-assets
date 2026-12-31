"""Builds the Day Trip, the Open Horizon's landing craft: a squat glazed cabin
slung on shock mounts inside an open truss frame, reactor and drive behind it.

Run:  blender --background --factory-startup --python-exit-code 1 --python build_day_trip.py [-- options, see kit.py]

Writes day_trip.blend, day_trip.glb and renders 6 and 7 (7 needs open_horizon.glb).
Metres, bow along -Y, origin at the centre of the craft. Legs, hatch and drive start stowed.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import *  # noqa: F403

reset()
root = empty("DayTrip")
SIDE_NAMES = ((1, "Port"), (-1, "Starboard"))
FX = curve([(-4.6, 1.55), (-3.7, 2.25), (-2.7, 2.55), (2.6, 2.55), (4.5, 1.85)])       # half width and height of the frame
FZ = curve([(-4.6, 1.10), (-3.7, 1.48), (-2.7, 1.65), (2.6, 1.65), (4.5, 1.25)])
STATIONS = (-4.6, .85, 2.6, 4.5)
CY, AP, Z0, Z1 = -1.55, 2.08, -1.15, .95                             # cabin axis, apothem, floor and wall top


def corner(y, sx, sz, k=1.0):
    return Vector((sx * FX(y) * k, y, sz * FZ(y) * k))


# ---------------------------------------------------------------- truss frame
bm = bmesh.new()
line = [-4.6, -4.15, -3.7, -3.2, -2.7, 0, 2.6, 3.3, 3.9, 4.5]
for sx in (-1, 1):
    for sz in (-1, 1):                                               # four bent longerons
        loops = []
        for y in line:
            c = corner(y, sx, sz)
            loops.append([c + Vector((.11 * math.cos(rad(45 * k + 22.5)), 0, .11 * math.sin(rad(45 * k + 22.5)))) for k in range(8)])
        loft(bm, loops, lambda i, k: WHITE)
        for y in STATIONS:                                           # joints
            c = corner(y, sx, sz)
            rod(bm, c + Vector((0, -.17, 0)), c + Vector((0, .17, 0)), .19, TAN, 8)
for y in STATIONS:                                                   # rounded hoops
    x, z, c = FX(y), FZ(y), .5
    pts = [Vector((a, y, b)) for a, b in ((x, c - z), (x, z - c), (x - c * .3, z - c * .3), (x - c, z), (c - x, z), (c * .3 - x, z - c * .3),
                                          (-x, z - c), (-x, c - z), (c * .3 - x, c * .3 - z), (c - x, -z), (x - c, -z), (x - c * .3, c * .3 - z))]
    for a, b in zip(pts, pts[1:] + pts[:1]):
        rod(bm, a, b, .085, WHITE, 6)
for s in (-1, 1):                                                    # diagonals behind the cabin, where no window looks out
    rod(bm, corner(2.6, s, -1), corner(4.5, s, 1), .06, SHELL, 6)
    rod(bm, corner(2.6, s, 1), corner(4.5, -s, 1), .05, SHELL, 6)
    for y in (-.95, .95):                                            # cradle shoes that ride the bay's rails
        rod(bm, (s * 2.35, y, -1.62), (s * 1.95, y, -2.15), .09, SHELL, 8)
        rod(bm, (s * 1.45, y, -1.62), (s * 1.85, y, -2.15), .07, SHELL, 8)
    loft(bm, [[Vector((s * 1.9 + a, y, z)) for a, z in ((-.2, -2.35), (.2, -2.35), (.17, -2.1), (-.17, -2.1))] for y in (-1.45, 1.45)], lambda i, k: GOLD if i is None else TAN)
    rod(bm, (s * 2.55, .85, -1.65), (0, .85, -1.65), .06, SHELL, 6)
    rod(bm, corner(-4.6, s, -1), corner(-2.7, s, -1) + Vector((0, 0, .02)), .05, SHELL, 6)
soften(finish(bm, "Frame", root), 40)

# ---------------------------------------------------------------- cabin: an eight-sided glazed room
W = 2 * AP * math.tan(rad(22.5))                                     # facet width


def facet(k, out=0.0):
    """Frame of wall k: x along the wall, y inward, z up. Wall 0 faces the bow, wall 2 is port."""
    return T((0, CY, 0)) @ R(45 * k, "Z") @ T((0, -AP - out, 0))


def octagon(z, r):
    return [Vector((0, CY, z)) + R(45 * k + 22.5, "Z") @ Vector((0, -r / math.cos(rad(22.5)), 0)) for k in range(8)]


bm = bmesh.new()
loft(bm, [octagon(z, r) for z, r in ((-1.52, 1.25), (-1.42, 1.80), (-1.28, 2.04), (Z0 - .04, 2.10))], lambda i, k: TAN)
loft(bm, [octagon(z, r) for z, r in ((Z1, 2.14), (Z1 + .10, 2.14), (Z1 + .32, 1.86), (Z1 + .48, 1.40), (Z1 + .52, 1.2))], lambda i, k: GOLD if i == 0 else WHITE)
loft(bm, [octagon(z, r) for z, r in ((Z0 - .05, 2.0), (Z0, 2.0))], lambda i, k: SHELL)
GLAZED, HATCH = (7, 0, 1, 6, 2), 2                                   # walls with windows; the port one is the hatch
for k in range(8):
    m = facet(k)
    post = T((0, CY, 0)) @ R(45 * k + 22.5, "Z") @ T((0, -AP / math.cos(rad(22.5)) + .03, 0))
    box(bm, post @ T((0, 0, (Z0 + Z1) / 2)), (.17, .20, Z1 - Z0 + .04), WHITE)
    if k == HATCH:
        for x in (-1, 1):
            box(bm, m @ T((x * .70, .08, (Z0 + Z1) / 2)), (.32, .16, Z1 - Z0), WHITE)
        box(bm, m @ T((0, .08, Z1 - .02)), (1.2, .16, .08), WHITE)
        box(bm, m @ T((0, -.16, Z0 - .08)), (1.1, .42, .06), SHELL)
    elif k in GLAZED:                                                # thick sill and header, deep-set pane, bright frame
        sill = -.62 if k in (7, 0, 1) else -.30
        box(bm, m @ T((0, .08, (Z0 + sill) / 2)), (W - .1, .18, sill - Z0), WHITE)
        box(bm, m @ T((0, .08, Z1 - .09)), (W - .1, .18, .18), WHITE)
        for z in (sill, Z1 - .18):
            box(bm, m @ T((0, .0, z)), (W - .22, .10, .07), SHELL)
        for x in (-1, 1):
            box(bm, m @ T((x * (W / 2 - .13), 0, (sill + Z1 - .18) / 2)), (.07, .10, Z1 - .18 - sill), SHELL)
        box(bm, m @ T((0, .10, (sill + Z1 - .18) / 2)), (W - .2, .05, Z1 - .18 - sill), GLASS)
    else:
        box(bm, m @ T((0, .08, (Z0 + Z1) / 2)), (W - .1, .18, Z1 - Z0), WHITE)
        box(bm, m @ T((0, -.03, -.05)), (W - .5, .06, 1.2), TAN)
for s in (-1, 1):                                                    # shock mounts tie the cabin to the frame
    for sz in (-1, 1):
        for y in (-2.9, .1):
            a = octagon(Z1 + .1 if sz > 0 else -1.3, 1.95)
            near = min(a, key=lambda p: (p - corner(y, s, sz)).length)
            q = corner(y, s, sz)
            rod(bm, near, q, .045, SHELL, 6)
            rod(bm, near.lerp(q, .25), near.lerp(q, .8), .085, TAN, 8)
docking_collar(bm, (0, CY, 1.92), (0, 0, 1))
turned(bm, (0, CY, 1.36), (0, CY, 1.50), ((0, 1.36), (1, 1.24)), WHITE, 20)
soften(finish(bm, "Cabin", root), 28)

bm = bmesh.new()                                                     # inside: two pilots, four guests, a floor lamp and a console
for x, y, turn in ((-.55, -2.55, 0), (.55, -2.55, 0), (-1.42, -1.35, 90), (-1.42, -.45, 90), (.45, -.20, 180), (-.45, -.20, 180)):
    m = T((x, y, Z0)) @ R(turn, "Z")
    box(bm, m @ T((0, 0, .22)), (.16, .3, .44), SHELL)
    box(bm, m @ T((0, 0, .46)), (.50, .50, .12), TAN)
    box(bm, m @ T((0, .27, .86)) @ R(-10, "X"), (.46, .10, .78), TAN)
loft(bm, [[Vector((x, y, z)) for y, z in ((-3.30, Z0 + .5), (-2.98, Z0 + .62), (-3.10, Z0 + .80), (-3.38, Z0 + .72))] for x in (-.95, .95)], lambda i, k: WHITE)
for x in (-.6, 0, .6):
    box(bm, T((x, -3.05, Z0 + .72)) @ R(-32, "X"), (.48, .02, .13), DRIVE if x else CABIN)
for k in (3, 4, 5):
    box(bm, facet(k) @ T((0, .20, .78)), (1.1, .05, .08), CABIN)
box(bm, T((0, CY, Z1 - .02)), (.9, .9, .05), CABIN)
finish(bm, "CabinInterior", root)

# hinged hatch, 1.08 by 2.0 m
bm = bmesh.new()
H = Z1 - Z0 - .08
hinge = facet(HATCH) @ T((-.54, 0, (Z0 + Z1) / 2 - .03))
box(bm, T((.54, .06, 0)), (1.06, .10, H), WHITE)
for x, z, w, h in ((.54, .82, .84, .12), (.54, -.55, .84, .75), (.18, .30, .12, .95), (.90, .30, .12, .95)):
    box(bm, T((x, -.02, z)), (w, .07, h), GOLD if z == .82 else TAN)
box(bm, T((.54, -.0, .30)), (.60, .06, .90), DARK)
box(bm, T((.54, -.02, .30)), (.50, .06, .80), CABIN)
rod(bm, (.86, -.10, -.32), (.98, -.10, -.32), .035, SHELL, 6)
hatch = finish(bm, "Hatch", root)
hatch.matrix_local = hinge
hatch.rotation_mode = "XYZ"

# ---------------------------------------------------------------- reactor, tanks, armoured radiators, drive
bm = bmesh.new()
turned(bm, (0, .62, -.25), (0, 3.35, -.25), ((0, .45), (.05, .72), (.40, .74), (.42, .82), (.55, .82), (.57, .74), (.94, .70), (1, .5)), WHITE, 20)
ring(bm, (0, 1.95, -.25), (0, 1, 0), ((-.13, .80), (.13, .80), (.13, .85), (-.13, .85)), GOLD, 20)
for s in (-1, 1):
    capsule(bm, (s * 1.45, .95, .55), (s * 1.45, 3.35, .55), .62, TAN, 16)
    capsule(bm, (s * 1.45, 1.05, -.85), (s * 1.45, 3.25, -.85), .52, WHITE, 14)
    for y in (1.45, 2.85):
        ring(bm, (s * 1.45, y, .55), (0, 1, 0), ((-.06, .58), (.06, .58), (.06, .66), (-.06, .66)), SHELL, 16)
        rod(bm, (s * 1.45, y, .55), (s * 2.5, y, 1.5), .05, SHELL, 6)
        rod(bm, (s * 1.45, y, -.85), (s * 2.5, y, -1.55), .05, SHELL, 6)
    rod(bm, (s * .5, 1.2, .2), (s * 1.2, 1.2, .5), .07, SHELL, 6)
    rod(bm, (s * .5, 2.6, -.4), (s * 1.2, 2.6, -.8), .07, SHELL, 6)
    block(bm, s * 2.45, s * 2.53, 1.02, 2.43, -1.12, 1.12, DARK)     # louvred radiator between the longerons
    for i in range(15):                                              # deep level fins, close together
        z = -1.05 + i * .15
        block(bm, s * 2.50, s * 2.655, 1.04, 2.41, z - .022, z + .022, WHITE if i % 7 else TAN)
    for y in (1.02, 2.43):                                           # end plates give the louvres a straight edge
        block(bm, s * 2.42, s * 2.68, y - .05, y + .05, -1.14, 1.14, WHITE)
    for z in (-1.18, 1.18):
        block(bm, s * 2.42, s * 2.60, .95, 2.50, z - .05, z + .05, TAN)
sect = lambda y, w, h: [Vector((a * w, y, b * h)) for a, b in ((1, .6), (.6, 1), (-.6, 1), (-1, .6), (-1, -.6), (-.6, -1), (.6, -1), (1, -.6))]
loft(bm, [sect(3.2, .62, .62), sect(3.7, 1.05, .95), sect(4.55, 1.12, 1.02), sect(4.55, 1.0, .90), sect(4.15, .98, .88)], lambda i, k: DARK if i is None else TAN if i == 1 else SHELL if i > 1 else WHITE)
for s in (-1, 1):
    for z in (-1, 1):
        rod(bm, (s * .95, 4.0, z * .75), corner(4.5, s, z) * .97, .07, SHELL, 6)
glow = bmesh.new()
for i in range(4):
    for j in range(4):
        x, z = (i - 1.5) * .46, (j - 1.5) * .41
        block(bm, x - .20, x + .20, 4.16, 4.44, z - .175, z + .175, SHELL)
        box(glow, T((x, 0, z)), (.32, .05, .27), DRIVE)
soften(finish(bm, "DriveSection", root), 30)
drive = finish(glow, "DriveGlow", root, loc=(0, 4.38, 0))

# ---------------------------------------------------------------- maneuvering clusters, lamps and sensors at the frame corners
jets = []
bm = bmesh.new()
for sx in (-1, 1):
    for sz in (-1, 1):
        for y, end in ((-4.6, -1), (4.5, 1)):
            c = corner(y, sx, sz)
            capsule(bm, c + Vector((0, -.30, 0)), c + Vector((0, .30, 0)), .21, TAN, 10)
            for d, off in ((Vector((sx, 0, 0)), -.10 * end), (Vector((0, 0, sz)), .10 * end), (Vector((0, end, 0)), 0)):
                base = c + d * (.15 if off else .24) + Vector((0, off, 0))
                jets.append((nozzle(bm, base, d, .42), d))
for s in (-1, 1):                                                    # landing lamps on the bow hoop
    c = Vector((s * .85, -4.62, -1.10))
    turned(bm, c + Vector((0, .2, 0)), c + Vector((0, -.12, 0)), ((0, .10), (.5, .19), (1, .21)), TAN, 12)
    turned(bm, c + Vector((0, -.08, 0)), c + Vector((0, -.15, 0)), ((0, .16), (1, .12)), CABIN, 12)
turned(bm, (0, -4.6, 1.02), (0, -4.6, 1.32), ((0, .10), (.35, .24), (.8, .24), (1, .08)), DARK, 12)      # sensor ball
for s, mat in ((1, RED), (-1, GREEN)):
    running_light(bm, (s * 2.66, -.6, 1.65), (s, 0, 0), mat, .20)
running_light(bm, (0, 4.58, 1.12), (0, 1, 0), STERN, .20)
for y in (-2.25, -.85):                                              # grab rails beside the hatch
    rod(bm, (2.24, y, -.8), (2.24, y, .6), .03, GOLD, 6)
    for z in (-.75, .55):
        rod(bm, (2.0, y, z), (2.24, y, z), .03, GOLD, 6)
soften(finish(bm, "Controls", root), 35)

# ---------------------------------------------------------------- landing legs: fold flat under the lower longerons
legs = []
for sx, side in SIDE_NAMES:
    for y, end in ((-2.95, "Fore"), (2.95, "Aft")):
        a = -1 if y < 0 else 1
        bm = bmesh.new()
        rod(bm, (-.16, 0, 0), (.16, 0, 0), .13, TAN, 10)
        rod(bm, (0, 0, 0), (0, a * .28, -.85), .085, WHITE, 8)
        rod(bm, (0, a * .26, -.78), (0, a * .42, -1.28), .055, SHELL, 8)
        turned(bm, (0, a * .42, -1.24), (0, a * .42, -1.36), ((0, .10), (.4, .26), (1, .28)), TAN, 12)
        ob = soften(finish(bm, f"Leg_{side}_{end}", root, loc=(sx * 2.38, y * .97, -1.86)), 35)
        box_ob = collision(f"Collision_Leg_{side}_{end}", ob, -.28, .28, a * .14, a * .70, -1.36, 0)
        legs.append((ob, a * rad(-106)))
bm = bmesh.new()                                                     # leg brackets
for sx in (-1, 1):
    for y in (-2.95, 2.95):
        for e in (-.20, .20):
            block(bm, sx * 2.38 + e - .03, sx * 2.38 + e + .03, y * .97 - .12, y * .97 + .12, -1.98, -1.55, SHELL)
finish(bm, "LegBrackets", root)

# ---------------------------------------------------------------- markers and collision
aim_marker("Port_01", root, (0, CY, 1.92), (0, 0, 1))
aim_marker("Main_01", root, (0, 4.6, 0), (0, 1, 0))
for i, (p, d) in enumerate(jets, 1):
    aim_marker(f"RCS_{i:02d}", root, p, d)
empty("Hatch_Outside", root, facet(HATCH) @ Vector((0, -1.2, Z0)))
for i, (x, y) in enumerate(((-.55, -2.55), (.55, -2.55)), 1):
    empty(f"Seat_{i:02d}", root, (x, y, Z0))
convex("Collision_Cabin", root, octagon(-1.52, 1.3) + octagon(-1.2, 2.12) + octagon(1.0, 2.12) + octagon(1.45, 1.3))
convex("Collision_Frame", root, [corner(y, sx, sz, 1.06) for y in line for sx in (-1, 1) for sz in (-1, 1)])
convex("Collision_Drive", root, sect(3.2, 1.0, 1.0) + sect(4.62, 1.15, 1.05))
for s, side in SIDE_NAMES:
    collision(f"Collision_Shoe_{side}", root, s * 1.68, s * 2.12, -1.45, 1.45, -2.35, -1.6)
convex("Collision_Collar", root, [Vector((1.2 * math.cos(rad(a)), CY + 1.2 * math.sin(rad(a)), z)) for a in range(0, 360, 30) for z in (1.3, 1.92)])
unwrap(root.children_recursive)

# ---------------------------------------------------------------- clips
for ob, a in legs:
    clip(ob, "Gear_Deploy", "rotation_euler", 0, [(0, a), (1.6, 0)])
z = hatch.rotation_euler.z
clip(hatch, "Hatch_Open", "rotation_euler", 2, [(0, z), (1.8, z - rad(112))])
clip(drive, "Drive_Ignite", "location", 1, [(0, 4.30), (.8, 4.47)])
export("day_trip", root)
report(root, "day_trip")

# ---------------------------------------------------------------- renders
st = Stage()
st.space_light()
lamps = [st.lamp("POINT", 26, (1, .80, .52), (0, CY, .75), .3), st.lamp("POINT", 10, (1, .80, .52), (0, -2.7, .4), .2)]
pose("Drive_Ignite")
st.shoot("6_craft", (9.4, -14.6, 6.6), (.1, .1, -.1), 46)
if "close" in OPT:
    pose("Drive_Ignite")
    st.shoot("c7_craft_rear", (-9, 12.5, 5), (0, .3, 0), 50)
    pose("Gear_Deploy", "Hatch_Open")
    st.shoot("c8_craft_landed", (14, -7.5, .6), (0, 0, -.6), 42)
    pose("Drive_Ignite")
if "views" not in OPT or "7_launch" in OPT["views"]:
    _, ship = bring("open_horizon", held=("BayDoor_Open", "FTL_Charge", "Drive_Ignite"))
    root.matrix_world = T((3.2, 47, -13.2)) @ R(-152, "Z") @ R(-6, "X")    # turning away under the player's control
    for lamp in lamps:
        lamp.parent = root
    for y in (8.5, 14, 20):
        for x in (-5, 5):
            st.lamp("POINT", 170, (1, .82, .56), (x, y, -6.5), .3)
    st.lamp("AREA", 9000, (1, .86, .68), (-26, 62, 14), 10).rotation_euler = Vector((26, -44, -24)).to_track_quat("-Z", "Y").to_euler()
    st.shoot("7_launch", (-14.5, 64, -4.4), (.6, 38, -10.4), 34)
    root.matrix_world = Matrix()
    for o in ship.values():
        bpy.data.objects.remove(o)
pose()
save("day_trip")
