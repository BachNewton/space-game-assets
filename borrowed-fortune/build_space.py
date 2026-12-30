"""Things the Loose Tide has left in space: a derelict, a beacon and two satellites.

Run:  python run_blender.py build_space.py      (SHOTS=33, 34 or 35 renders only that picture)

space/derelict.glb    "Last Refund", a 34 m tug two generations older than Borrowed Fortune. One way in: Entry_01.
space/beacon.glb      a buoy made from a fuel tank. Clip Beacon_Pulse, Interact_01 at its service panel.
space/satellite_a.glb a lookout: listens for patrols and passes the warning on.
space/satellite_b.glb a dead drop: locked parcel drawers in orbit, collected by whoever holds the code.
"""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from loose_tide_kit import *                     # noqa: E402,F403

LOOP = 120
scene = start(LOOP + 1)
MATS.append(material("Scorched plating", (.030, .024, .021), .35, .85))
MATS.append(material("Dead lamp", (.045, .055, .060), .1, .35))
SCORCH, DEAD = 11, 12
OCT = [(math.cos(a), math.sin(a)) for a in (math.pi / 8 + k * math.pi / 4 for k in range(8))]
UP = Matrix()                                         # local Z up


def ring_of(bm, M, n, r, draw):
    for k in range(n):
        draw(bm, M @ Matrix.Rotation(2 * math.pi * k / n, 4, "Z") @ T(r, 0, 0), k)


def dish(bm, M, r, deep, mat, back):
    """Mesh-backed bowl opening along Z."""
    prof = [(deep * (t * t), r * t) for t in (.12, .35, .6, .82, 1)]
    lathe(bm, M, prof + [(z - .07, q) for z, q in prof[::-1]], [mat] * 4 + [METAL] + [back] * 4, 24)
    for k in range(3):
        a = 2 * math.pi * k / 3
        bar(bm, M @ V((r * .8 * math.cos(a), r * .8 * math.sin(a), deep * .64)), M @ V((0, 0, deep * 2.0)), .05, METAL)
    lathe(bm, M, [(deep * 1.85, .06), (deep * 2.0, .13), (deep * 2.2, .10)], [DARK, CYAN], 12)


# ================================================================ derelict: an old tug, long abandoned
old = new_root("Derelict")
H = Hull([(-13.5, -1.6, 1.6, -1.5, 1.2), (-11.5, -2.9, 2.9, -2.5, 2.2), (-6, -3.5, 3.5, -3.1, 2.9), (7, -3.5, 3.5, -3.1, 2.9), (11, -2.6, 2.6, -2.3, 2.3)],
         [(-1, -.45), (-.70, -.92), (0, -1), (.70, -.92), (1, -.45), (1, .45), (.62, .95), (-.62, .95), (-1, .45)])
SEAMS = [-11, -8.5, -6, -3.4, -.8, 1.8, 4.4, 7, 9]
lost = random.Random(8)
bald = {(b, k) for b in range(10) for k in range(9) if lost.random() < .27}


def faded(y, k):
    b = sum(y > s for s in SEAMS)
    return (METAL if (b + k) % 2 else SCORCH) if (b, k) in bald else PALE if (b * 3 + k) % 7 == 0 else CORAL if b in (3, 8) else TURQ


bm = bmesh.new()
H.skin(bm, -13.5, 11, 2.4, SEAMS, faded, caps=(METAL, METAL))
hull = finish(bm, "Old_Hull", old)
DOOR = facing((3.44, -2.2, -.15), (1, 0, 0))                         # the one way in, its door long gone
carve(hull, DOOR @ T(0, 0, 0), (1.2, 2.2, 1.4), DARK)
carve(hull, T(.75, -1.2, -.05), (4.6, 7.0, 2.6), PALE)
carve(hull, facing((-3.44, 3.4, .5), (-1, 0, 0)) @ Matrix(), (1.9, 1.5, 1.6), DARK)     # old meteor wound on the far side
carve(hull, T(-1.6, 3.4, -.05), (2.6, 2.4, 2.4), DARK)
GAPS = ((facing((3.44, 5.7, .1), (1, 0, 0)), 2.3, 1.9), (facing((3.2, -8.1, -.1), (1, -.10, 0)), 1.7, 1.6))        # plating taken for scrap
for G, w, h in GAPS:
    carve(hull, G, (w, h, 1.5), DARK)
bm = bmesh.new()
for G, w, h in GAPS:
    for i in range(4):
        x = -w / 2 + w * (i + .5) / 4
        bar(bm, G @ V((x, -h / 2 - .05, -.18)), G @ V((x, h / 2 + .05, -.18)), .12, METAL, .22)
    for y, r, m in ((-h * .28, .09, CORAL), (h * .08, .06, MUST), (h * .30, .11, METAL)):
        tube(bm, [G @ V((-w / 2 - .1, y, -.50)), G @ V((w * .30, y, -.50)), G @ V((w * .42, y - .15, -.25))], r, m, 8, .15)
    for k in range(9):                                               # bent edges where the plates were cut away
        a = 2 * math.pi * (k + .2) / 9
        E = G @ T(math.cos(a) * w * .52, math.sin(a) * h * .52, .03) @ Matrix.Rotation(a, 4, "Z") @ Matrix.Rotation(-.5 + .5 * math.sin(k * 3), 4, "Y")
        cbox(bm, E, (.30 + .12 * math.sin(k * 5), .42, .05), SCORCH if k % 2 else METAL, .015)
    tube(bm, [G @ V((w * .1, h * .45, -.3)), G @ V((w * .12, 0, .15)), G @ V((w * .2, -h * .5, .35))], .028, CORAL, 6, .3)
for s in (-1, 1):                                                    # door frame and hand rails
    cbox(bm, DOOR @ T(s * .70, 0, .08), (.18, 2.6, .30), METAL, .04)
    cbox(bm, DOOR @ T(0, s * 1.21, .08), (1.5, .18, .30), MUST, .04)
    bar(bm, DOOR @ V((s * .98, -1.0, .28)), DOOR @ V((s * .98, 1.0, .28)), .05, MUST)
cbox(bm, DOOR @ T(1.55, .10, .62) @ Matrix.Rotation(math.radians(58), 4, "Y") @ Matrix.Rotation(.16, 4, "Z"), (1.18, 2.15, .10), CORAL, .04)     # outer door hanging by one hinge
bar(bm, DOOR @ V((.80, .9, .15)), DOOR @ V((1.2, .85, .30)), .09, DARK)
R = T(.75, -1.2, -1.35)                                              # the cabin: floor at z -1.35, looted long ago
for i in range(7):
    if i != 4:
        cbox(bm, R @ T(0, -3 + i, .04), (4.5, .94, .08), METAL if i % 2 else DARK, .02)
for y in (-2.0, .4, 2.8):
    for s in (-1, 1):
        bar(bm, R @ V((s * 2.2, y, 0)), R @ V((s * 2.2, y, 2.6)), .16, METAL)
    bar(bm, R @ V((-2.2, y, 2.5)), R @ V((2.2, y, 2.5)), .16, METAL)
for y, z in ((-2.7, .55), (-2.7, 1.45), (-.8, .55), (-.8, 1.45)):    # bunks
    cbox(bm, R @ T(-1.85, y, z), (.8, 1.75, .10), MUST if z > 1 else TURQ, .03)
    bar(bm, R @ V((-1.46, y - .85, z - .5 if z < 1 else z - .8)), R @ V((-1.46, y - .85, z)), .05, METAL)
cbox(bm, R @ T(.2, -3.25, .75), (2.6, .5, .9), TURQ, .05)            # control desk, gutted
for q, tilt in ((-.8, -.35), (0, -.35), (.85, .5)):
    cbox(bm, R @ T(q, -3.05, 1.35) @ Matrix.Rotation(tilt, 4, "Y") @ Matrix.Rotation(-.5, 4, "X"), (.62, .08, .42), DARK, .02)
    box(bm, R @ T(q, -3.00, 1.35) @ Matrix.Rotation(tilt, 4, "Y") @ Matrix.Rotation(-.5, 4, "X"), (.5, .02, .3), DEAD)
cbox(bm, R @ T(.1, -1.9, .32) @ Matrix.Rotation(1.35, 4, "X"), (.62, .12, .85), CORAL, .04)       # chair tipped over
cbox(bm, R @ T(.1, -2.15, .16), (.6, .6, .12), CORAL, .04)
for q, y, z, s, m in ((1.6, 2.6, .35, .7, MUST), (.9, 2.9, .28, .5, PALE), (1.7, 2.7, 1.0, .5, TURQ), (-.3, 1.5, 1.5, .4, CORAL)):
    cbox(bm, R @ T(q, y, z) @ Matrix.Rotation(q * 2, 4, "Z") @ Matrix.Rotation(z * .4, 4, "X"), (s, s, s), m, .04)
for k in range(5):                                                   # cables hanging from the overhead
    tube(bm, [R @ V((-1.2 + k * .6, .4, 2.45)), R @ V((-1.1 + k * .6, .5, 1.9 - .1 * k)), R @ V((-1.0 + k * .6, .35 + .1 * k, 1.5 + .07 * k))], .025, (CORAL, DARK, MUST)[k % 3], 6, .2)
box(bm, R @ T(0, .4, 2.40), (.5, .12, .05), CORAL)                   # one emergency lamp, unlit
W = T(-1.6, 3.4, -1.25)                                              # behind the wound: frames, a split deck, burst pipes
for x in (-1.0, -.2, .6):
    bar(bm, W @ V((x, -1.1, 0)), W @ V((x, -1.1, 2.4)), .14, METAL)
    bar(bm, W @ V((x, 1.1, 0)), W @ V((x, 1.1, 2.4)), .14, METAL)
cbox(bm, W @ T(.25, 0, 1.15), (1.9, 2.3, .09), METAL, .03)
for y, r, m in ((-.6, .12, CORAL), (.1, .08, MUST), (.6, .10, METAL)):
    tube(bm, [W @ V((1.2, y, 1.8)), W @ V((-.5, y, 1.8)), W @ V((-1.2, y + .2, 1.5))], r, m, 8, .2)
for k in range(11):                                                  # torn skin round the wound
    a = 2 * math.pi * k / 11
    E = facing((-3.44, 3.4, .5), (-1, 0, 0)) @ T(math.cos(a) * 1.0, math.sin(a) * .85, .02) @ Matrix.Rotation(a, 4, "Z") @ Matrix.Rotation(-.9 + .5 * math.sin(k * 4), 4, "Y")
    cbox(bm, E, (.42 + .15 * math.sin(k * 3), .5, .06), SCORCH, .02)
finish(bm, "Old_Interior", old)
bm = bmesh.new()                                                     # bridge blister with armoured slit windows, one smashed
P = T(0, -7.6, 2.55)
loft(bm, P, [(0, cutrect(4.6, 5.4, 1.2)), (.9, cutrect(4.2, 5.0, 1.2)), (1.7, cutrect(3.7, 4.4, 1.1)), (2.0, cutrect(3.0, 3.6, .9))], [TURQ, METAL, TURQ, TURQ, PALE])
poly = cutrect(4.03, 4.8, 1.18)
for i, (p, q) in enumerate(zip(poly, poly[1:] + poly[:1])):
    a, b = V((*p, 0)), V((*q, 0))
    n_ = (b - a).cross(V((0, 0, 1))).normalized()
    if n_.y < .3:
        F = P @ facing((a + b) / 2 + V((0, 0, 1.25)), n_ + V((0, 0, .30)))
        L = (b - a).length
        cbox(bm, F @ T(0, 0, .02), (L * .82, .62, .12), DARK, .04)
        box(bm, F @ T(0, 0, .085), (L * .70, .40, .03), DEAD if i != 6 else SCORCH)
        for x in (-L * .18, L * .18):
            cbox(bm, F @ T(x, 0, .10), (.10, .6, .08), METAL, .02)
bar(bm, P @ V((1.0, 1.2, 1.9)), P @ V((1.25, 1.5, 4.0)), .10, METAL)                 # bent mast
bar(bm, P @ V((1.25, 1.5, 4.0)), P @ V((2.3, 1.9, 4.5)), .08, METAL)
finish(bm, "Old_Bridge", old)
bm = bmesh.new()                                                     # two pusher engines on a thrust frame; the port one was cut off for parts
truss(bm, T(0, 10.6, 0), 3.4, (4.0, 3.2), (6.0, 3.0), 3, .30, .18, METAL, DARK)
E = aft_frame(2.6, 13.6, 0)
lathe(bm, E, [(-1.6, .9), (-1.2, 1.45), (.9, 1.45), (1.2, 1.1), (1.7, .8), (3.8, 1.75), (3.9, 1.65), (1.9, .62), (1.7, .1)], [PALE, MUST, METAL, METAL, METAL, METAL, SCORCH, DEAD], 24)
ring_of(bm, E, 8, 1.52, lambda b, M, k: cbox(b, M @ T(0, 0, -.1), (.22, .30, 1.9), DARK if k % 2 else METAL, .04))
for k in range(4):                                                   # sawn-off stumps where the other engine was
    a = math.pi / 4 + k * math.pi / 2
    c = V((-2.6 + math.cos(a) * .9, 13.9, math.sin(a) * .9))
    bar(bm, c, c + V((0, .5 + .3 * (k % 2), 0)), .26, SCORCH)
tube(bm, [(-2.6, 13.6, 0), (-2.6, 14.6, 0), (-2.2, 15.2, -.5)], .22, CORAL, 9, .4)
tank(bm, aft_frame(-2.2, 8.0, 3.5), 1.05, 7.0, MUST, 3, 18, METAL)
tank(bm, aft_frame(2.2, 8.0, 3.5), 1.05, 7.0, PALE, 3, 18, DARK)
for x in (-2.2, 2.2):
    for y in (6, 10):
        cbox(bm, T(x, y, 2.75), (.9, .4, .9), METAL, .06)
finish(bm, "Old_Engines", old)
bm = bmesh.new()                                                     # field hoop: half its coils are missing
F = aft_frame(0, 4.2, 0)
for k in range(24):
    a0, a1 = 2 * math.pi * k / 24, 2 * math.pi * (k + 1) / 24
    sector(bm, F, 6.2, 6.55, a0, a1, -.8, .8, METAL, 1)
    if lost.random() < .55:
        sector(bm, F, 6.5, 7.2, a0 + .03, a1 - .03, -1.0, 1.0, lost.choice((TURQ, MUST, PALE, TURQ)), 2, .12)
        sector(bm, F, 6.0, 6.22, a0 + .05, a1 - .05, -.35, .35, DEAD, 1)
for deg in (35, 145, 215, 325):
    a = math.radians(deg)
    c = V((math.cos(a), math.sin(a), 0))
    bar(bm, F @ (c * 3.2), F @ (c * 6.25), .5, DARK, .8)
finish(bm, "Old_FieldHoop", old)
bm = bmesh.new()
J = facing((0, -13.4, -.1), (0, -1, 0))
collar(bm, J)
for (y, k), m in (((-4.8, 4), METAL), ((3.0, 4), PALE), ((-9.6, 5), RUST)):
    patch(bm, H.frame(y, k), 0, 0, 1.7, 1.2, m, .06)
for y in (-10.2, -4.2, 6.2):                                         # old attitude thrusters
    for s in (-1, 1):
        thrusters(bm, H.side(y, 1.3, s), .55)
truss(bm, basis((0, -3.2, 2.8), (1, 0, 0), (0, .18, 1), (0, -1, .18)), 3.6, (.8, .8), (.5, .5), 4, .09, .06, MUST, METAL)
finish(bm, "Old_Fittings", old)
marker("Entry_01", old, DOOR @ V((0, 0, .25)), (1, 0, 0))
marker("Salvage_01", old, R @ V((1.6, 2.6, .8)))
marker("Salvage_02", old, E @ V((0, 0, 1.0)))
marker("Port_01", old, J @ V((0, 0, .5)))
for i, (y0, y1) in enumerate(((-13.5, -5.0), (2.4, 11.0))):
    collider(f"Collision_Hull_{i + 1}", old, H.ring(y0) + H.ring(max(y0, -6) if y1 < 0 else 7) + H.ring(y1))
for name, a, b in (("Floor", (-3.4, -5, -3.1), (3.4, 2.4, -1.4)), ("Roof", (-3.4, -5, 1.25), (3.4, 2.4, 2.9)), ("Far", (-3.5, -5, -1.4), (-1.6, 2.4, 1.25)),
                   ("DoorFore", (3.05, -5, -1.4), (3.5, -2.8, 1.25)), ("DoorAft", (3.05, -1.6, -1.4), (3.5, 2.4, 1.25)), ("Bridge", (-2.3, -10.3, 2.5), (2.3, -4.9, 4.6)),
                   ("Engine", (1.0, 12, -1.6), (4.4, 17.6, 1.6)), ("Frame", (-3, 10.6, -1.7), (3, 14.0, 1.7)), ("Tanks", (-3.3, 4.4, 2.5), (3.3, 11.6, 4.7))):
    collider(f"Collision_{name}", old, (a, b))
for k in range(8):
    a0, a1 = 2 * math.pi * k / 8, 2 * math.pi * (k + 1) / 8
    collider(f"Collision_Hoop_{k + 1}", old, [F @ V((r * math.cos(a), r * math.sin(a), z)) for r in (6.0, 7.2) for a in (a0, a1) for z in (-1, 1)])

# ================================================================ beacon: a fuel tank with a light on top
buoy = new_root("Beacon")
bm = bmesh.new()
lathe(bm, UP, [(-3.4, .5), (-3.0, 1.25), (-2.3, 1.62), (1.7, 1.62), (2.4, 1.25), (2.7, .8)], [METAL, TURQ, MUST, TURQ, METAL], 28)
for z, m in ((-2.2, DARK), (-.9, METAL), (.4, METAL), (1.6, DARK)):
    lathe(bm, UP, [(z - .14, 1.70), (z + .14, 1.70)], [m], 28)
for k in range(7):                                                   # painted warning blocks round the middle
    sector(bm, UP, 1.60, 1.645, 2 * math.pi * k / 7, 2 * math.pi * (k + .5) / 7, -.7, .2, CORAL, 2)
truss(bm, basis((0, 0, 2.6), (1, 0, 0), (0, 0, 1), (0, -1, 0)), 3.4, (1.3, 1.3), (.8, .8), 4, .13, .08, METAL, MUST)
lathe(bm, T(0, 0, 6.0), [(0, .85), (.18, .85)], [DARK], 20)
lathe(bm, T(0, 0, 7.55), [(0, .85), (.12, .85), (.4, .35), (.5, .1)], [DARK, CORAL, CORAL], 20)
ring_of(bm, T(0, 0, 6.85), 6, .78, lambda b, M, k: cbox(b, M, (.09, .14, 1.45), METAL, .02))        # lamp cage
for deg in (45, 165, 285):                                           # three legs with sensor pods and mooring rings
    a = math.radians(deg)
    c = V((math.cos(a), math.sin(a), 0))
    foot = c * 3.7 + V((0, 0, -4.6))
    bar(bm, c * 1.3 + V((0, 0, -2.4)), foot, .22, METAL)
    bar(bm, c * 1.5 + V((0, 0, -.9)), foot, .14, DARK)
    cbox(bm, Matrix.Translation(foot) @ Matrix.Rotation(a, 4, "Z"), (.75, .60, .60), MUST if deg == 45 else PALE, .10)
    lathe(bm, Matrix.Translation(foot) @ Matrix.Rotation(a, 4, "Z") @ facing((.4, 0, 0), (1, 0, 0)), [(0, .20), (.18, .24), (.18, .16), (.10, .14)], [DARK, METAL, CYAN], 14)
lathe(bm, UP, [(-4.2, .34), (-3.3, .42)], [DARK], 16)                # little power core hangs below, heat fins glowing at the root
ring_of(bm, T(0, 0, -4.9), 10, .62, lambda b, M, k: cbox(b, M, (.55, .06, 1.2), PALE, .02))
lathe(bm, UP, [(-5.6, .2), (-5.5, .36), (-4.3, .36), (-4.2, .2)], [METAL, CORAL, METAL], 14)
C = facing((0, -1.60, .60), (0, -1, 0))                              # service panel with a foot bar and rails
cbox(bm, C @ T(0, 0, .10), (1.25, 1.35, .22), PALE, .06)
box(bm, C @ T(0, .28, .22), (.86, .42, .03), CYAN)
for k in range(4):
    lathe(bm, C @ T(-.36 + k * .24, -.12, .21), [(0, .06), (.05, .05)], [(CORAL, MUST, METAL, CORAL)[k]], 10)
bar(bm, C @ V((-.30, -.42, .26)), C @ V((.30, -.42, .26)), .07, MUST)
for s in (-1, 1):
    bar(bm, C @ V((s * .85, -.8, .32)), C @ V((s * .85, .8, .32)), .06, MUST)
    for q in (-.8, .8):
        bar(bm, C @ V((s * .85, q, 0)), C @ V((s * .85, q, .32)), .05, METAL)
patch(bm, facing((1.60, .2, -1.55), (1, .1, 0)), 0, 0, .9, .8, CORAL, .06)
dish(bm, T(-.2, 1.65, 1.2) @ Matrix.Rotation(-1.1, 4, "X"), .75, .28, PALE, DARK)
finish(bm, "Beacon_Body", buoy)
bm = bmesh.new()
lathe(bm, T(0, 0, 6.85), [(-.62, .20), (-.45, .42), (.45, .42), (.62, .20)], [CYAN] * 3, 16)
lamp = finish(bm, "Beacon_Lamp", buoy, (0, 0, 6.85))
bm = bmesh.new()                                                     # shutter that sweeps the light round
for s in (-1, 1):
    sector(bm, T(0, 0, 6.85), .50, .60, -.62 + (math.pi if s > 0 else 0), .62 + (math.pi if s > 0 else 0), -.62, .62, DARK, 5)
for z in (-.62, .62):
    lathe(bm, T(0, 0, 6.85), [(z - .04, .50), (z - .04, .62), (z + .04, .62), (z + .04, .50), (z - .04, .50)], [METAL] * 4, 20)
shutter = finish(bm, "Beacon_Shutter", buoy, (0, 0, 6.85))
marker("Interact_01", buoy, C @ V((0, -.1, .75)), (0, -1, 0))
collider("Collision_Tank", buoy, ((-1.7, -1.9, -3.4), (1.7, 1.7, 2.7)))
collider("Collision_Mast", buoy, ((-.9, -.9, 2.7), (.9, .9, 8.1)))
collider("Collision_Legs", buoy, [p for deg in (45, 165, 285) for p in (V((math.cos(math.radians(deg)) * 4.2, math.sin(math.radians(deg)) * 4.2, -4.9)), V((math.cos(math.radians(deg)) * 1.5, math.sin(math.radians(deg)) * 1.5, -2.3)))] + [V((0, 0, -5.6))])

# ================================================================ satellite A: a lookout with big ears
sat = new_root("SatelliteLookout")
bm = bmesh.new()
loft(bm, UP, [(-1.5, cutrect(1.5, 1.5, .4)), (-1.2, cutrect(1.9, 1.9, .5)), (1.1, cutrect(1.9, 1.9, .5)), (1.5, cutrect(1.3, 1.3, .35))], [METAL, TURQ, METAL, DARK, METAL])
for k in range(4):
    F = Matrix.Rotation(k * math.pi / 2, 4, "Z") @ facing((.94, 0, 0), (1, 0, 0))
    cbox(bm, F @ T(0, -.35, .04), (.8, 1.2, .12), (MUST, PALE, CORAL, PALE)[k], .04)
    if k % 2:
        for q in range(6):                                           # finned heat sink
            cbox(bm, F @ T(-.33 + q * .13, -.35, .22), (.035, 1.1, .28), PALE, .01)
truss(bm, basis((.8, 0, 0), (0, 1, 0), (1, 0, 0), (0, 0, -1)), 6.6, (.7, .7), (.4, .4), 7, .08, .05, METAL, MUST)
truss(bm, basis((-.8, 0, 0), (0, 1, 0), (-1, 0, 0), (0, 0, 1)), 4.2, (.7, .7), (.45, .45), 5, .08, .05, METAL, DARK)
cbox(bm, T(-5.3, 0, 0), (.9, 1.1, 1.1), MUST, .14)                   # power core kept away from the ears
ring_of(bm, facing((-6.1, 0, 0), (-1, 0, 0)), 8, .42, lambda b, M, k: cbox(b, M, (.5, .05, .8), PALE, .01))
lathe(bm, facing((-5.7, 0, 0), (-1, 0, 0)), [(0, .22), (.8, .22), (.9, .1)], [CORAL, METAL], 12)
for x, L in ((3.4, 3.0), (4.8, 2.4), (6.2, 1.8), (7.4, 1.2)):        # listening rods, like a fish spine
    for s in (-1, 1):
        tube(bm, [(x, 0, 0), (x + .25, 0, s * L)], .045, METAL, 6)
        box(bm, T(x + .25, 0, s * L), (.12, .12, .12), CYAN)
lathe(bm, facing((0, 0, -1.5), (0, 0, -1)), [(0, .35), (.5, .35), (.6, .5), (.9, .5), (.9, .38), (.8, .34)], [DARK, METAL, METAL, DARK, CYAN], 18)     # telescope looking down
for s in (-1, 1):
    thrusters(bm, facing((0, s * .97, 1.0), (0, s, 0)), .28)
finish(bm, "Lookout_Body", sat)
bm = bmesh.new()
bar(bm, (0, 0, 1.4), (0, 0, 2.3), .16, METAL)
dish(bm, T(0, 0, 2.55) @ Matrix.Rotation(.9, 4, "X"), 1.7, .62, PALE, CORAL)
cbox(bm, T(0, 0, 2.35), (.4, .4, .4), DARK, .06)
bowl = finish(bm, "Lookout_Dish", sat, (0, 0, 1.5))
marker("Interact_01", sat, (0, 1.7, -.2), (0, 1, 0))
collider("Collision_Body", sat, ((-1, -1.1, -2.4), (1, 1.1, 1.5)))
collider("Collision_Boom", sat, ((-7, -.7, -.7), (8, .7, .7)))
collider("Collision_Dish", bowl, ((-1.75, -1.9, 1.5), (1.75, 1.6, 4.4)))

# ================================================================ satellite B: the dead drop
drop = new_root("SatelliteDeadDrop")
bm = bmesh.new()
AXD = facing((0, 0, 0), (0, -1, 0))
lathe(bm, AXD, [(-2.6, .6), (-2.3, 1.1), (2.3, 1.1), (2.6, .6)], [METAL, DARK, METAL], 16)
for k in range(8):                                                   # eight rows of locked drawers round a drum
    F = Matrix.Rotation(k * math.pi / 4, 4, "Y") @ facing((0, 0, 1.08), (0, 0, 1), (0, 1, 0))
    for q, L, y in ((0, 1.35, -1.45), (1, 1.35, 0), (2, 1.35, 1.45)):
        if (k, q) == (2, 1):                                         # one drawer left open and empty
            cbox(bm, F @ T(0, y, .22), (.86, L, .10), METAL, .03)
            for s in (-1, 1):
                cbox(bm, F @ T(s * .42, y, .52), (.08, L, .62), PALE, .02)
                cbox(bm, F @ T(0, y + s * (L / 2 - .04), .52), (.86, .08, .62), PALE, .02)
            continue
        m = (TURQ, CORAL, MUST, PALE)[(k * 3 + q * 2 + k // 3) % 4]
        cbox(bm, F @ T(0, y, .22), (.88, L, .50), m, .07)
        bar(bm, F @ V((-.2, y - .42, .52)), F @ V((.2, y - .42, .52)), .06, METAL)
        box(bm, F @ T(.26, y + .45, .475), (.14, .14, .03), CYAN if (k + q) % 5 else CORAL)
for y in (-2.25, 2.25):
    lathe(bm, facing((0, y, 0), (0, -1, 0)), [(-.10, 1.62), (.10, 1.62), (.10, 1.2), (-.10, 1.2), (-.10, 1.62)], [METAL] * 4, 24)
for s in (-1, 1):                                                    # rails a suited courier can hold on to
    for k in (0, 3, 5):
        a = k * math.pi / 4 + math.pi / 8
        c = V((math.sin(a) * 1.78, 0, math.cos(a) * 1.78))
        if s > 0:
            bar(bm, c + V((0, -2.3, 0)), c + V((0, 2.3, 0)), .06, MUST)
lathe(bm, facing((0, 2.6, 0), (0, 1, 0)), [(0, .45), (1.0, .45), (1.3, .7), (2.0, .7), (2.2, .4)], [DARK, METAL, CORAL, METAL], 18)     # power core and its glowing fins
ring_of(bm, facing((0, 4.25, 0), (0, 1, 0)), 10, .82, lambda b, M, k: cbox(b, M, (.42, .05, .8), PALE, .01))
lathe(bm, facing((0, -2.6, 0), (0, -1, 0)), [(0, .4), (.35, .4), (.55, .62), (.7, .62), (.7, .5), (.6, .46)], [DARK, METAL, METAL, DARK, CYAN], 18)      # lock and code reader
for k in range(4):
    a = math.pi / 4 + k * math.pi / 2
    c = V((math.cos(a) * .55, 3.0, math.sin(a) * .55))
    bar(bm, c, c * 1.0 + V((math.cos(a) * 1.0, .3, math.sin(a) * 1.0)), .09, METAL)
    thrusters(bm, facing(c + V((math.cos(a) * 1.05, .32, math.sin(a) * 1.05)), (math.cos(a), 0, math.sin(a))), .26)
finish(bm, "DeadDrop_Body", drop)
marker("Interact_01", drop, (0, -4.2, 0), (0, -1, 0))
marker("Drawer_01", drop, Matrix.Rotation(2 * math.pi / 4, 4, "Y") @ V((0, 0, 1.6)), (1, 0, 0))
collider("Collision_Drum", drop, ((-1.7, -3.4, -1.7), (1.7, 2.6, 1.7)))
collider("Collision_Core", drop, ((-1.2, 2.6, -1.2), (1.2, 4.9, 1.2)))

# ---------------------------------------------------------------- clips and files
clip(lamp, "Beacon_Pulse", "scale", [(1, (.35, .35, .35)), (12, (1, 1, 1)), (30, (.45, .45, .45)), (42, (1, 1, 1)), (62, (.35, .35, .35)), (LOOP + 1, (.35, .35, .35))])
clip(shutter, "Beacon_Pulse", "rotation_euler", [(1, (0, 0, 0)), (LOOP + 1, (0, 0, math.pi))], "LINEAR")
clip(bowl, "Idle", "rotation_euler", [(1, (0, 0, 0)), (LOOP + 1, (0, 0, 2 * math.pi))], "LINEAR")
SETS = {"derelict": old, "beacon": buoy, "satellite_a": sat, "satellite_b": drop}
for name, rt in SETS.items():
    unwrap(rt)
    export("space/" + name, rt)
    tally(name, rt)

# ---------------------------------------------------------------- pictures
cam = space(scene, .5)
key, rim, fill = suns()
fill.data.energy = .9
play("Beacon_Pulse")
scene.frame_set(12)
light("Torch", "SPOT", 700, (.85, .93, 1), (8.0, -3.6, .5), V((-4.4, 1.6, -.6)), shadow_soft_size=.05, spot_size=math.radians(50), spot_blend=.5)
light("Cabin", "POINT", 90, (1, .75, .5), (.6, -.6, .7), shadow_soft_size=.2)
views = (("33_derelict", (old,), (-.80, .50, -.30), None, 1.05), ("34_beacon", (buoy,), (-.52, .84, -.14), None, 1.06), ("35_satellites", (sat, drop), (-.42, .88, -.20), None, 1.04),
         ("33b", (old,), None, ((7.4, -7.6, 1.2), (.6, -1.4, -.2), 34), 0), ("33c", (old,), None, ((-17, -6, 5), (-1.5, 3, 0), 45), 0))
sat.location, drop.location = (-3.6, 0, 1.0), (7.4, -1.0, -1.2)
sat.rotation_euler, drop.rotation_euler = (.1, .15, .45), (.15, -.1, .75)
for name, shown, view, eye, margin in views:
    if not wanted(name) or (eye and not os.environ.get("SHOTS")):
        continue
    for rt in SETS.values():
        for o in visible(rt):
            o.hide_render = rt not in shown
    v = V(view) if view else V(eye[1]) - V(eye[0])
    v.normalize()
    side = v.cross(V((0, 0, 1))).normalized()
    toward(key, v * .55 + side * .62 + V((0, 0, -.55)))
    toward(rim, v * -.6 - side * .6 + V((0, 0, .05)))
    toward(fill, v)
    if eye:
        cam.location, cam.data.lens = eye[0], eye[2]
        toward(cam, v)
    else:
        cam.data.lens = 60
        frame_on(cam, [o for rt in shown for o in visible(rt)], view, margin)
    render(name)
