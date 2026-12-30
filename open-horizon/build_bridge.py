"""Builds the Open Horizon's bridge: a long bright gallery at the glazed bow end of the center hull.
Helm and navigation sit low in the bow behind the windscreen; four seats face each other across one shared worktable,
and two lookouts stand at the side windows.

Run:  blender --background --factory-startup --python-exit-code 1 --python build_bridge.py [-- options, see kit.py]

Writes open_horizon_bridge.blend, open_horizon_bridge.glb and renders 12 to 14. Metres, forward -Y, origin on the
floor at the centre of the room, which is (0, -50.5, arch axis) in the ship. The arch and the window positions are the
ones build_ship.py uses, so inside and outside agree.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rooms import *  # noqa: F403

reset()
MATS[GLASS] = material("Clear window glass", (.70, .86, .80), rough=.03, alpha=.035)
root = empty("OpenHorizonBridge")
OY = BRIDGE_Y
DR = BRIDGE_DR
CZ = curve([(-66, 1.2), (-45, 1.6), (0, 3.0)])
CU = curve([(-66, .5), (-60, 1.3), (-48, 2.6), (-25, 4.7)])
AX0 = CZ(-OY) + CU(-OY)
FRONT, BACK = -6.3, 6.2                                              # floor ends, local
STEP, WELL = -3.55, -.75                                             # the lookouts stand in a well two steps lower, where the bow narrows
BW0, BW1, PANES = -56.6 + OY, -44.6 + OY, 8


def arch(y, deg):
    """Inner face of the hull arch: 0 degrees is the crown, 90 is at floor height."""
    r = DR(y - OY) - .10
    lift = rise(y) * max(math.cos(rad(deg)), 0)
    n = Vector((-math.sin(rad(deg)), 0, -math.cos(rad(deg))))
    return Vector((r * math.sin(rad(deg)), y, r * math.cos(rad(deg)) + lift)), n


def rise(y):
    """How far the arch's own axis sits above its height at the origin."""
    return CZ(y - OY) + CU(y - OY) - AX0


def slab(bm, y0, y1, d0, d1, t0, t1, mat, ny=1, nd=3):
    skin_patch(bm, arch, y0, y1, d0, d1, ny, nd, t0, t1, mat)


# ---------------------------------------------------------------- shell, frames and glass
bm = bmesh.new()
pw = (BW1 - BW0) / PANES
slab(bm, FRONT - .3, BACK + .1, -30, 30, -.12, .03, WHITE, 30, 14)   # ceiling
for s in (-1, 1):
    slab(bm, FRONT - .3, BACK + .1, s * 72, s * 91, -.12, .04, TAN, 30, 5)         # wall below the windows
    slab(bm, BW1, BACK + .1, s * 30, s * 72, -.12, .03, WHITE, 2, 8)
soften(finish(bm, "Shell", root), 40)

bm = bmesh.new()
for i in range(PANES + 1):                                           # heavy ribs between the windows run right over the ceiling
    y = BW0 + i * pw
    slab(bm, y - .13, y + .13, -91, 91, -.10, .17, WHITE, 1, 52)
    slab(bm, y - .045, y + .045, -88, 88, .15, .195, TAN, 1, 48)
    for s in (-1, 1):
        slab(bm, y - .035, y + .035, s * 73, s * 79, .16, .205, DRIVE, 1, 2)       # small amber marker in every rib
for s in (-1, 1):
    for d in (31.5, 70.5):                                           # sills and heads
        slab(bm, BW0, BW1, s * (d - 2.2), s * (d + 2.2), -.10, .11, WHITE, 24, 2)
soften(finish(bm, "WindowFrames", root), 35)
bm = bmesh.new()
for i in range(PANES):
    for s in (-1, 1):
        slab(bm, BW0 + i * pw + .1, BW0 + (i + 1) * pw - .1, s * 33, s * 69, -.08, -.045, GLASS, 1, 10)
finish(bm, "WindowGlass", root)

# forward: the raked windscreen the hull shows, over a low bulkhead
bm, glass = bmesh.new(), bmesh.new()
rf = DR(FRONT - OY) - .10
windscreen(bm, glass, rf, rise(FRONT), FRONT, GLASS)
block(bm, -rf * .93, rf * .93, FRONT - .56, FRONT - .44, WELL - .1, BRIDGE_SILL - .09, TAN)
block(bm, -rf * .93, rf * .93, FRONT - .50, FRONT - .10, BRIDGE_SILL - .16, BRIDGE_SILL - .10, WHITE)
for s in (-1, 1):
    block(bm, s * rf * .90, s * (rf + .1), FRONT - .55, FRONT + .05, WELL - .1, BRIDGE_SILL - .06, WHITE)
soften(finish(bm, "ForwardFrame", root, .010), 35)
finish(glass, "ForwardGlass", root)

# ---------------------------------------------------------------- floor, aft wall and door
bm = bmesh.new()
rows = [STEP + (BACK - STEP) * i / 12 for i in range(13)]
low = [FRONT - .5 + (STEP - FRONT + .5) * i / 5 for i in range(6)]
wide = lambda y: DR(y - OY) - .08
loft(bm, [[Vector((a * wide(y), y, z)) for a, z in ((-1, 0), (1, 0), (1, -.16), (-1, -.16))] for y in rows], lambda i, k: TAN)
loft(bm, [[Vector((a * wide(y), y, z)) for a, z in ((-1, WELL), (1, WELL), (1, WELL - .16), (-1, WELL - .16))] for y in low], lambda i, k: TAN)
block(bm, -wide(STEP), wide(STEP), STEP, STEP + .10, WELL, -.01, WHITE)
for s in (-1, 1):                                                    # sides of the well, padded, with a light at foot height
    loft(bm, [[Vector((s * (wide(y) + a), y, z)) for a, z in ((-.10, WELL), (-.10, .30), (.08, .30), (.08, WELL))] for y in low], lambda i, k: WHITE)
    for a, b in zip(low, low[1:]):
        beam(bm, (s * (wide(a) - .12), a, WELL + .06), (s * (wide(b) - .12), b, WELL + .06), .05, .07, DRIVE)
    for y0, y1 in ((STEP + .02, STEP + .02),):                       # rail at the head of the steps
        rod(bm, (s * .62, y0, 1.0), (s * (wide(y0) - .25), y0, 1.0), .022, GOLD, 10)
        for x in (.62, 1.4, wide(y0) - .25):
            rod(bm, (s * x, y0, 0), (s * x, y0, 1.0), .018, SHELL, 8)
for k in range(2):
    block(bm, -.58, .58, STEP - .30 * (2 - k), STEP - .30 * (1 - k), WELL, WELL + .25 * (k + 1), WHITE)
    block(bm, -.58, .58, STEP - .30 * (2 - k), STEP - .30 * (2 - k) + .05, WELL + .25 * (k + 1) - .02, WELL + .25 * (k + 1) + .006, GOLD)
for s in (-1, 1):                                                    # raised pads under the seats, grip tiles in the aisles
    loft(bm, [[Vector((s * (1.42 + a), y, z)) for a, z in ((-.56, 0), (.56, 0), (.53, .03), (-.53, .03))] for y in (-.45, 3.25)], lambda i, k: SHELL)
    for i in range(12):
        y = -3.40 + i * .78
        w = min(DR(y - OY) - .55, 2.62)
        block(bm, s * (w - .28), s * (w + .28), y, y + .70, -.01, .012, SHELL)
    skin = [Vector((s * (DR(y - OY) - .30), y, .05)) for y in rows]
    for a, b in zip(skin, skin[1:]):                                 # floor-level guide light
        beam(bm, a, b, .05, .07, DRIVE)
for i in range(4):
    block(bm, -1.5, 1.5, FRONT + .25 + i * .5, FRONT + .69 + i * .5, WELL - .01, WELL + .012, SHELL)
finish(bm, "Floor", root)

bm = bmesh.new()
rb = DR(BACK - OY) - .06
arc = [Vector((rb * math.cos(a), 0, (rb + rise(BACK)) * math.sin(a))) for a in [math.pi * k / 28 for k in range(29)]]
for t in range(28):                                                  # aft bulkhead in wedges around the doorway
    a, b = arc[t], arc[t + 1]
    f = lambda p: Vector((min(max(p.x, -.78), .78), 0, min(p.z, 2.22) if abs(p.x) < 1.2 or p.z > 2.22 else p.z if p.z < 2.22 else 2.22))
    c, d = f(a), f(b)
    quad = [a, b, d, c]
    if (c - d).length < 1e-4:
        quad = [a, b, d]
    loft(bm, [[p + Vector((0, BACK + q, 0)) for p in quad] for q in (0, .14)], lambda i, k: WHITE)
for s in (-1, 1):
    block(bm, s * .70, s * .84, BACK - .06, BACK + .2, 0, 2.26, GOLD)
    block(bm, s * 1.05, s * 2.35, BACK - .42, BACK + .02, 0, .92, TAN)            # lockers with a planted trough on top
    block(bm, s * 1.02, s * 2.38, BACK - .45, BACK + .02, .90, .98, WHITE)
    for i in range(3):
        x = 1.05 + i * .435
        block(bm, s * (x + .02), s * (x + .415), BACK - .445, BACK - .40, .06, .84, WHITE)
        block(bm, s * (x + .16), s * (x + .27), BACK - .46, BACK - .44, .70, .73, GOLD)
    block(bm, s * 1.25, s * 2.2, BACK - .05, BACK + .02, 1.25, 1.95, DARK)           # wall displays
    block(bm, s * 1.29, s * 2.16, BACK - .06, BACK - .04, 1.29, 1.91, CABIN if s > 0 else DRIVE)
block(bm, -.84, .84, BACK - .06, BACK + .2, 2.20, 2.34, GOLD)
block(bm, -.5, .5, BACK - .08, BACK - .04, 2.42, 2.50, CABIN)
finish(bm, "AftBulkhead", root, .01)
random.seed(5)
bm = bmesh.new()
for s in (-1, 1):
    for i in range(13):
        blob(bm, (s * (1.12 + i * .098), BACK - .22 + random.uniform(-.05, .05), 1.05 + random.uniform(0, .05)), random.uniform(.07, .115), 2, 1.1)
soften(finish(bm, "Plants", root), 60)
doors = []
for s, side in ((1, "Port"), (-1, "Starboard")):
    bm = bmesh.new()
    block(bm, 0, s * .72, -.035, .035, 0, 2.20, WHITE)
    block(bm, s * .10, s * .62, -.05, .05, .12, 1.0, TAN)
    block(bm, s * .16, s * .56, -.05, .05, 1.28, 1.92, DARK)
    block(bm, s * .20, s * .52, -.055, .055, 1.32, 1.88, CABIN)
    ob = finish(bm, f"Door_{side}", root, .008, (0, BACK + .07, .01))
    collision(f"Collision_Door_{side}", ob, 0, s * .72, -.05, .05, 0, 2.2)
    doors.append((ob, s * .70))

# ---------------------------------------------------------------- the shared worktable
T0, T1, TH = -1.25, 3.55, .74
bm = bmesh.new()


def board(y, w, z):
    return [Vector((-w, y, z)), Vector((w, y, z))]


outline = [(T0, .22), (T0 + .10, .40), (T0 + .35, .54), (T0 + 1.2, .60), (0, .62), (T1 - 1.2, .60), (T1 - .35, .54), (T1 - .10, .40), (T1, .22)]
plan = [(w, y) for y, w in outline] + [(-w, y) for y, w in reversed(outline)]
loft(bm, [[Vector((x * k, y, z)) for x, y in plan] for z, k in ((TH - .075, .90), (TH - .05, .99), (TH - .012, 1.0), (TH, .985))], lambda i, k: WHITE)
for y in (-.30, 1.42, 2.85):                                         # pedestals
    loft(bm, [[Vector((x * a, y + b * c, z)) for x, b in ((1, .3), (.7, 1), (-.7, 1), (-1, .3), (-1, -.3), (-.7, -1), (.7, -1), (1, -.3))]
              for z, a, c in ((0, .32, .34), (.05, .30, .32), (.14, .15, .19), (.52, .14, .18), (.68, .34, .36))], lambda i, k: TAN)
block(bm, -.255, .255, T0 + .75, T1 - .75, TH - .004, TH + .006, DARK)                 # chart glass set in the middle
soften(finish(bm, "Worktable", root, .006, segments=2), 35)
bm = bmesh.new()                                                     # the chart itself: soundings, routes and harbors
for i in range(13):
    y = T0 + 1.0 + i * (T1 - T0 - 2.0) / 12
    w = .20 - .05 * math.cos(i * 1.7)
    for j in range(8):
        a, b = -w + 2 * w * j / 8, -w + 2 * w * (j + 1) / 8
        f = lambda x: y + .07 * math.sin(x * 14 + i * .9)
        beam(bm, (a, f(a), TH + .008), (b, f(b), TH + .008), .007, .003, DRIVE)
for i in range(16):
    p = Vector((random.uniform(-.2, .2), random.uniform(T0 + 1, T1 - 1), TH + .010))
    rod(bm, p, p + Vector((0, 0, .004)), random.choice((.012, .018, .026)), CABIN, 12)
ring(bm, (0, .25, TH + .008), (0, 0, 1), ((0, .225), (.004, .225), (.004, .215), (0, .215)), GOLD, 40)
finish(bm, "Chart", root)
bm = bmesh.new()                                                     # convenor's lamp at the head of the table
turned(bm, (0, T0 + .30, TH), (0, T0 + .30, TH + .34), ((0, .070), (.05, .070), (.09, .020), (.62, .014), (.64, .050), (.70, .056), (.71, .02)), GOLD, 24)
turned(bm, (0, T0 + .30, TH + .235), (0, T0 + .30, TH + .33), ((0, .040), (.4, .052), (.8, .040), (1, .012)), DRIVE, 24)
turned(bm, (0, T0 + .30, TH + .325), (0, T0 + .30, TH + .36), ((0, .055), (.4, .045), (1, .012)), GOLD, 24)
soften(finish(bm, "ConvenorLamp", root), 40)

# ---------------------------------------------------------------- stations
SEATX, SEATY = 1.42, (.25, 2.60)
seats = []


def console(bm, m, tall=False):
    """Station face: a low tilted panel that never blocks the view across the table."""
    for x in (-.2, .2):
        beam(bm, m @ Vector((x, -.60, TH - .02)), m @ Vector((x, -.95, TH - .045)), .06, .05, SHELL)
    k = m @ T((0, -.62, TH + .035)) @ R(24, "X")
    box(bm, k, (.66, .27, .035), WHITE)
    box(bm, k @ T((0, .0, .018)), (.62, .23, .008), DARK)
    box(bm, k @ T((-.13, .02, .024)), (.30, .15, .005), CABIN)
    box(bm, k @ T((.17, .055, .024)), (.22, .07, .005), DRIVE)
    for i in range(5):
        rod(bm, k @ Vector((.08 + i * .045, -.035, .02)), k @ Vector((.08 + i * .045, -.035, .034)), .013, GOLD if i == 2 else SHELL, 12)
    for i in range(6):
        box(bm, k @ T((-.25 + i * .05, -.085, .024)), (.036, .024, .010), TAN if i % 3 else GOLD)


bm = bmesh.new()
first = None
number = 0
helm = []
for s in (1, -1):                                                    # helm (port) and navigation, low in the bow behind the windscreen
    m = T((s * .62, -4.92, WELL))
    number += 1
    ob = seat_at(root, number, m, first)
    first = first or ob
    c = m @ T((0, -.66, 0))
    turned(bm, c.translation, c @ Vector((0, 0, .70)), ((0, .20), (.06, .20), (.12, .08), (.9, .07), (1, .16)), TAN, 16)
    k = c @ T((0, .02, .76)) @ R(20, "X")
    box(bm, k, (.74, .34, .045), WHITE)
    box(bm, k @ T((0, 0, .024)), (.70, .30, .008), DARK)
    box(bm, k @ T((0, .035, .030)), (.34, .19, .005), CABIN if s < 0 else DRIVE)
    for e in (-1, 1):
        box(bm, k @ T((e * .265, .06, .030)), (.13, .13, .005), DRIVE if s < 0 else CABIN)
        rod(bm, k @ Vector((e * .265, -.075, .02)), k @ Vector((e * .265, -.085, .10)), .013, SHELL, 10)           # hand controllers
        capsule(bm, k @ Vector((e * .265, -.085, .08)), k @ Vector((e * .265, -.095, .16)), .021, GOLD, 12)
    collision(f"Collision_HelmConsole_{number:02d}", root, -.38, .38, -.84, -.47, 0, .84, m)
    helm.append((ob, s))
    seats.append(m)
for y in SEATY:
    for s in (1, -1):
        m = T((s * SEATX, y, 0)) @ R(s * -90, "Z")                   # -Y of the frame points at the table
        number += 1
        seat_at(root, number, m @ T((0, 0, .03)), first)
        console(bm, m)
        seats.append(m @ T((0, 0, .03)))
stands = []
for i, s in enumerate((1, -1), 1):                                   # lookouts at the big side windows, facing out over the outer hulls
    m = T((s * (DR(-2.35 - OY) - 1.12), -2.35, 0)) @ R(s * 90, "Z")
    stands.append(m)
    empty(f"Stand_{i:02d}", root, m.translation, m, .4)
    c = m @ T((-.42, -.76, .98))                                     # a small finder scope on the hand rail, beside the lookout
    rod(bm, c.translation, c @ Vector((0, 0, .10)), .022, SHELL, 10)
    box(bm, c @ T((0, .02, .15)) @ R(30, "X"), (.20, .13, .035), WHITE)
    box(bm, c @ T((0, .012, .168)) @ R(30, "X"), (.16, .09, .006), DRIVE)
finish(bm, "Stations", root, .004)

bm = bmesh.new()                                                     # handrails under the windows, ceiling lights, wall lockers
for s in (-1, 1):
    pts = [Vector((s * (DR(y - OY) - .33), y, 1.0)) for y in [BW0 + .3 + i * (BW1 - BW0 - .6) / 10 for i in range(11)]]
    for a, b in zip(pts, pts[1:]):
        rod(bm, a, b, .020, GOLD, 10)
    for q in pts[::2]:
        rod(bm, q, q + Vector((s * .17, 0, -.05)), .014, SHELL, 8)
    for i in range(PANES):
        y = BW0 + (i + .5) * pw
        slab(bm, y - .48, y + .48, s * 21, s * 23.5, .02, .07, CABIN, 3, 1)
        slab(bm, y - .50, y + .50, s * 78, s * 88, .03, .11, WHITE, 3, 3)          # padded wall lockers
        slab(bm, y - .10, y + .10, s * 79, s * 80.2, .10, .13, GOLD, 1, 1)
for i in range(PANES):
    y = BW0 + (i + .5) * pw
    slab(bm, y - .42, y + .42, -7, 7, .02, .06, TAN, 2, 4)
    slab(bm, y - .30, y + .30, -2.2, 2.2, .05, .075, CABIN, 2, 1)
soften(finish(bm, "WallsAndLights", root), 40)

# ---------------------------------------------------------------- sun shutters: slide down from the ceiling along the arch
shutters = []
for i in range(PANES):
    y = BW0 + (i + .5) * pw
    lift = rise(y)
    r = DR(y - OY) - .10
    for s, side in ((1, "Port"), (-1, "Starboard")):
        def leaf(yy, deg, r=r):
            nn = Vector((-math.sin(rad(deg)), 0, -math.cos(rad(deg))))
            return Vector((0, yy, 0)) - nn * (r - .045), nn
        bm = bmesh.new()
        for q in range(6):                                           # six slats
            skin_patch(bm, leaf, -pw / 2 + .15, pw / 2 - .15, s * (34 + q * 6), s * (39.6 + q * 6), 1, 2, 0, .022, TAN if q % 2 else WHITE)
        skin_patch(bm, leaf, -pw / 2 + .15, pw / 2 - .15, s * 69, s * 71, 1, 1, -.005, .040, GOLD)
        ob = soften(finish(bm, f"SunShutter_{side}_{i + 1}", root, loc=(0, y, lift * .7)), 35)
        shutters.append((ob, -s * rad(37.5), i))

# ---------------------------------------------------------------- collision
for i in range(7):
    y0, y1 = FRONT + (BACK - FRONT) * i / 7, FRONT + (BACK - FRONT) * (i + 1) / 7
    w = min(DR(y0 - OY), DR(y1 - OY)) - .12
    for s, side in ((1, "Port"), (-1, "Starboard")):
        convex(f"Collision_Wall_{side}_{i + 1}", root, [Vector((s * (w + a), y, z)) for y in (y0, y1) for a, z in ((0, WELL), (.3, WELL), (-.05, 1), (.3, 1))])
        convex(f"Collision_Arch_{side}_{i + 1}", root, [Vector((s * w * math.sin(rad(d)) * k, y, (w + rise(y)) * math.cos(rad(d)) * k)) for y in (y0, y1) for d in (30, 72) for k in (1, 1.1)])
collision("Collision_Floor", root, -3.4, 3.4, STEP, BACK + .3, -.2, 0)
collision("Collision_WellFloor", root, -2.7, 2.7, FRONT, STEP, WELL - .2, WELL)
collision("Collision_WellBack", root, -2.7, 2.7, STEP, STEP + .1, WELL, 0)
for k in range(2):
    collision(f"Collision_Step_{k + 1}", root, -.58, .58, STEP - .30 * (2 - k), STEP - .30 * (1 - k), WELL, WELL + .25 * (k + 1))
collision("Collision_Front", root, -2, 2, FRONT - .3, FRONT + .1, WELL, 1.4)
convex("Collision_Table", root, [Vector((x, y, z)) for x, y in plan for z in (0, TH)])
for s, side in ((1, "Port"), (-1, "Starboard")):
    collision(f"Collision_Aft_{side}", root, s * .74, s * 3.4, BACK, BACK + .2, 0, 3.3)
    collision(f"Collision_Lockers_{side}", root, s * 1.02, s * 2.4, BACK - .46, BACK, 0, 1.15)
collision("Collision_AftHead", root, -.74, .74, BACK, BACK + .2, 2.2, 3.3)
unwrap(root.children_recursive)

for ob, a, i in shutters:
    begin = .05 + i * .12
    clip(ob, "Shutters_Close", "rotation_euler", 1, [(0, a), (begin, a), (begin + 1.2, 0)])
for ob, x in doors:
    clip(ob, "Door_Open", "location", 0, [(0, 0), (.9, x)])
for ob, s in helm:                                                   # between watches the two bow seats swing round to the table
    clip(ob, "Helm_Turn", "rotation_euler", 2, [(0, 0), (1.4, s * rad(152))])
empty("Ship_Origin", root, (0, OY, -(CZ(-OY) + CU(-OY) - 1.0)))
export("open_horizon_bridge", root)
report(root, "open_horizon_bridge")

# ---------------------------------------------------------------- renders, with the crew at work
if __name__ == "__main__":
    st = Stage(bloom=.18)
    st.sun((.80, .12, -.42), 3.2, (1, .92, .80), 1)
    bpy.context.scene.eevee.shadow_pool_size = "1024"
    for y, z, e in ((-4.9, .75, 55), (-2.4, 1.75, 95), (.4, 2.1, 110), (3.2, 2.3, 110), (5.3, 2.3, 70)):
        st.lamp("POINT", e, (1, .86, .68), (0, y, z), .45)
    st.lamp("POINT", 5, (1, .55, .16), (0, T0 + .30, TH + .28), .06)
    planet = os.path.join(HERE, "home-system", "bodies", "islen.glb")
    if os.path.exists(planet):
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=planet)
        ball = next(o for o in bpy.data.objects if o not in before and not o.parent)
        ball.matrix_world = Matrix()
        bpy.context.view_layer.update()
        size = max(max(o.dimensions) for o in bpy.data.objects if o not in before and o.type == "MESH")
        ball.matrix_world = T((-120, -330, 34)) @ R(35, "Z") @ Matrix.Scale(176 / size, 4)
    people = Crew()
    crewed, crew = people.add, people.all
    for n_, m in enumerate(seats):
        look = (6, -10, 0, 10, -20, 8)[n_]
        crewed(m, seated(1, look, (12, 8, 0, 8, -2, 3)[n_]), SEAT_DROP)
    p = stand(1, 8)
    p.update({"upper_arm_R": [(Y, -14), (X, -30)], "forearm_R": [(X, -50)], "upper_arm_L": [(Y, 14), (X, -30)], "forearm_L": [(X, -50)]})
    crewed(stands[0], p)
    crewed(stands[1], stand(1, -10))
    bpy.context.view_layer.update()
    room, _ = solid([o for o in root.children_recursive if o.name.startswith(("Worktable", "Chair", "Stations"))])
    for rig, body in crew[:1] + crew[-2:]:                           # nobody sits through the furniture
        pts = solid([body])[1][::3]
        worst = 0.0
        for q in pts:
            at_, nn, _, dist = room.find_nearest(q)
            if (q - at_).dot(nn) < 0 and dist < .08:
                worst = max(worst, dist)
        print(f"CHECK {rig.name}: deepest contact with furniture {worst * 1000:.0f} mm")
    out, _ = solid([o for o in root.children_recursive if not o.name.startswith(("WindowGlass", "ForwardGlass", "SunShutter"))])
    for label, m, z in [(f"Seat_{i + 1:02d}", m, 1.17) for i, m in enumerate(seats)] + [(f"Stand_{i + 1:02d}", m, 1.6) for i, m in enumerate(stands)]:
        eye, free = m @ Vector((0, -.16, z)), 0                      # share of a 90 by 40 degree forward view that is open sky
        for i in range(19):
            for j in range(9):
                a, e = rad(-45 + 5 * i), rad(-10 + 5 * j)
                d = m.to_3x3() @ Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))
                free += out.ray_cast(eye, d, 50)[0] is None
        print(f"CHECK {label}: {free / 171:.0%} of the forward view is open window")
    st.shoot("12_bridge_wide", (1.15, 5.35, 2.12), (-.12, -3.2, .55), 20)
    st.shoot("13_bridge_station", (-.05, -2.75, 1.25), (.22, -6.0, .12), 21)
    people.hide(0)                                    # seen from the helm
    st.shoot("14_bridge_view", seats[0] @ Vector((0, -.02, 1.27)), seats[0] @ Vector((-.35, -4.0, 1.22)), 19)
    if "close" in OPT:
        people.hide(-1)
        st.shoot("c17_lookout", stands[1] @ Vector((0, .0, 1.62)), stands[1] @ Vector((0, -5, 1.62)), 19)
        st.shoot("c18_top", (0, 1, 2.6), (0, 6, 1.0), 20)
    people.clear()
    pose()
    save("open_horizon_bridge")
