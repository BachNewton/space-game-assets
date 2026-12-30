"""Builds the Open Horizon's engine room: two levels around the Hearth, the master field coil of the drive.

Run:  blender --background --factory-startup --python-exit-code 1 --python build_engine_room.py [-- options, see kit.py]

Writes open_horizon_engine_room.blend, open_horizon_engine_room.glb and renders 62 and 63. Metres, forward -Y, origin on
the lower floor at the centre of the room, which is (0, 37.5, -0.4) in the ship's axes. The Hearth is a stack of the same
rounded square coils that fill the lattice deck, turned the same way; its four trunks leave the walls exactly
where the last two rows of deck cells meet the hull.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rooms import *  # noqa: F403

reset()
root = empty("OpenHorizonEngineRoom")
SECTION = [(0, 4.0), (1.0, 4.9), (2.0, 5.25), (3.5, 5.75), (5.0, 5.65), (5.7, 5.5), (6.6, 5.2), (7.9, 3.9)]
Y0, Y1, UP, TOP = -7.5, 7.5, 3.5, 7.9                                # end walls, gallery height, ceiling
room = Room(root, SECTION, Y0, Y1)
GX, GY = 3.9, 5.0                                                    # opening in the gallery
ROWS = (-3.75, 3.75)                                                 # deck cell rows 9 and 10, 7.5 m apart
C0, PITCH, COILS, CH = 1.45, 1.15, 5, .36                            # the Hearth's coils
rng = random.Random(3)

# ---------------------------------------------------------------- shell
bm = bmesh.new()
room.wall(bm, Y0, Y1, 0, 5.0, -.10, 0, TAN)
room.wall(bm, Y0, Y1, 5.7, TOP, -.10, 0, WHITE)
block(bm, -3.95, 3.95, Y0, Y1, TOP, TOP + .1, WHITE)
RIBS = [Y0 + .15, *(-6 + 1.5 * i for i in range(9)), Y1 - .15]
for a, b in zip(RIBS, RIBS[1:]):                                     # padded wall panels on both levels, window surrounds
    for z0, z1, m in ((.25, .95, WHITE), (1.1, 1.95, WHITE), (2.1, 2.45, SHELL), (3.65, 4.85, WHITE)):
        if z0 > 2 and z0 < 3 and any(a < y < b or abs(y - a) < .8 or abs(y - b) < .8 for y in ROWS):
            continue
        room.wall(bm, a + .22, b - .22, z0, z1, -.01, .05, m)
    lit = -6.1 < a < 5
    if lit:
        room.wall(bm, a, a + .28, 5.0, 5.7, -.10, .02, WHITE)
        room.wall(bm, b - .28, b, 5.0, 5.7, -.10, .02, WHITE)
        room.wall(bm, (a + b) / 2 - .05, (a + b) / 2 + .05, 5.0, 5.7, -.10, .03, WHITE)
    else:
        room.wall(bm, a, b, 5.0, 5.7, -.10, .02, WHITE)
finish(bm, "Shell", root)
bm = bmesh.new()
room.wall(bm, -6, 6, 4.98, 5.72, -.09, -.06, GLASS)
finish(bm, "WindowGlass", root)
bm = bmesh.new()
for y in RIBS:
    room.rib(bm, y, .26, .20, WHITE, TAN)
finish(bm, "Ribs", root, .02)
bm = bmesh.new()
DOORS = [(-.7, .7, 0, 2.2), (-.7, .7, UP, UP + 2.2)]
room.end(bm, Y0, -.18, DOORS, WHITE, "Fore")
room.end(bm, Y1, .18, [], WHITE, "Aft")
finish(bm, "EndWalls", root)
room.doorway("Lower", Y0, -.18, 0)
room.doorway("Gallery", Y0, -.18, UP)

# ---------------------------------------------------------------- floors, gallery, gantry and stair
bm = bmesh.new()
block(bm, -4.05, 4.05, Y0, Y1, -.16, 0, TAN)
for i in range(-3, 4):                                               # grip tiles, leaving the lit channels clear
    for j in range(-6, 7):
        if (abs(i) < 2 and abs(j) < 2) or (i == 1 and j > 1):
            continue
        block(bm, i * 1.12 - .52, i * 1.12 + .52, j * 1.12 - .52, j * 1.12 + .52, -.01, .012, SHELL)
block(bm, .92, 1.32, 1.9, Y1 - .3, .000, .010, DRIVE)                # power to the ion engines runs under a grating
for i in range(27):
    block(bm, .86, 1.38, 1.95 + i * .2, 2.02 + i * .2, .0, .028, DARK)
for x in (.84, 1.38):
    block(bm, x, x + .04, 1.9, Y1 - .3, 0, .030, GOLD)
finish(bm, "Floor", root)
bm = bmesh.new()
wide = 5.72
SLABS = [(GX, wide, Y0, Y1), (-wide, -GX, Y0, Y1), (-GX, GX, Y0, -GY), (-GX, GX, GY, Y1)]
for x0, x1, y0, y1 in SLABS:
    block(bm, x0, x1, y0, y1, UP - .14, UP, WHITE)
block(bm, -.72, .72, -GY, -2.45, UP - .12, UP, WHITE)                # gantry to the hand shutoff
for i in range(12):                                                  # gratings
    for s in (-1, 1):
        block(bm, s * 4.12, s * 5.42, -7.2 + i * 1.22, -6.12 + i * 1.22, UP - .01, UP + .012, SHELL)
for i in range(6):
    for y0, y1 in ((-7.2, -5.2), (5.2, 7.2)):
        block(bm, -3.85 + i * 1.3, -2.65 + i * 1.3, y0, y1, UP - .01, UP + .012, SHELL)
for i in range(3):
    block(bm, -.60, .60, -4.9 + i * .8, -4.2 + i * .8, UP - .01, UP + .012, SHELL)
for s in (-1, 1):                                                    # lit edge under the gallery's lip
    block(bm, s * (GX - .01), s * (GX - .05), -GY, GY, UP - .11, UP - .05, DRIVE)
    for y in (-6, -1.5, 1.5, 6):                                     # brackets
        loft(bm, [[Vector((s * x, q, z)) for x, z in ((GX + .1, UP - .14), (5.7, UP - .14), (5.5, UP - .75))] for q in (y - .06, y + .06)], lambda i, k: TAN)
    block(bm, -GX, GX, s * (GY - .01), s * (GY - .05), UP - .11, UP - .05, DRIVE)
SX0, SX1, SY0, SY1, STEPS = -.70, GX, 3.92, 4.92, 18
for i in range(STEPS - 1):                                           # stair climbs to port, aft of the Hearth
    x, z = SX0 + (SX1 - SX0) * i / STEPS, UP * (i + 1) / STEPS
    block(bm, x, x + .29, SY0 + .04, SY1 - .04, z - .05, z, SHELL)
    block(bm, x, x + .03, SY0 + .04, SY1 - .04, z - .051, z + .004, GOLD)
for y in (SY0, SY1):
    beam(bm, (SX0, y, .02), (SX1, y, UP - .16), .05, .26, WHITE)
finish(bm, "GalleryAndStair", root)
FORE = [(-GX, -GY, UP), (-.72, -GY, UP)], [(.72, -GY, UP), (GX, -GY, UP)]
RAILS = [[(-.72, -GY, UP), (-GX, -GY, UP), (-GX, GY, UP), (GX, GY, UP)], [(.72, -GY, UP), (GX, -GY, UP), (GX, SY0 - .02, UP)],
         [(-.72, -GY, UP), (-.72, -2.45, UP)], [(.72, -GY, UP), (.72, -2.45, UP)]]
bm = bmesh.new()
for line in RAILS:
    railing(bm, line)
for y in (SY0, SY1):                                                 # stair rails
    a, b = Vector((SX0, y, 0)), Vector((SX1, y, UP))
    for z, r, m in ((1.0, .024, GOLD), (.55, .014, SHELL)):
        rod(bm, a + Vector((0, 0, z)), b + Vector((0, 0, z)), r, m, 8)
    for i in range(6):
        p = a.lerp(b, i / 5)
        rod(bm, p, p + Vector((0, 0, 1.0)), .017, SHELL, 6)
soften(finish(bm, "Railings", root), 40)

# ---------------------------------------------------------------- the Hearth: five stacked field coils round one burning column
HZ = [C0 + PITCH * i for i in range(COILS)]
bm = bmesh.new()
coil(bm, ((2.06, 0), (2.06, .16), (1.86, .34), (1.86, .86), (.9, .86), (.9, 0)), (TAN, GOLD, WHITE, WHITE, DARK, DARK))      # plinth
coil(bm, ((1.72, TOP - .02), (1.86, TOP - .5), (1.86, TOP - 1.18), (1.5, TOP - 1.42), (.62, TOP - 1.42), (.62, TOP - .02)), (WHITE, WHITE, TAN, DARK, DARK, WHITE))
for z in HZ:
    coil(bm, tuple((a * 1.80, z + b * CH) for a, b in ((.97, -1), (1.0, -.72), (1.02, 0), (1.0, .72), (.97, 1), (.71, 1), (.71, -1))),
         (WHITE, TAN, TAN, WHITE, WHITE, DARK, WHITE))
for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1)):                    # corner posts carry the coils, as in the deck
    d = Vector((a, b, 0)).normalized()
    p = Vector((a * 1.62, b * 1.62, 0))
    beam(bm, p + Vector((0, 0, .3)), p + Vector((0, 0, TOP - .4)), .34, .20, WHITE, d)
    for z in HZ:
        box(bm, T(p + Vector((0, 0, z)) - d * .10) @ Matrix.Rotation(math.atan2(b, a), 4, "Z"), (.34, .44, .30), TAN)
        box(bm, T(p + Vector((0, 0, z)) + d * .09) @ Matrix.Rotation(math.atan2(b, a), 4, "Z"), (.05, .20, .10), GOLD)
soften(finish(bm, "Hearth", root, .012), 30)
bm = bmesh.new()                                                     # the column itself, waisted between the coils
turned(bm, (0, 0, .7), (0, 0, TOP - 1.3), [(0, .30)] + [((z + e - .7) / (TOP - 2.0), r) for z in HZ for e, r in ((-.42, .26), (0, .40), (.42, .26))] + [(1, .30)], DRIVE, 24)
soften(finish(bm, "HearthColumn", root), 60)


def nest(name, clips, at):
    """A chain of empties, one for every clip that has to move the same part."""
    top = root
    out = {}
    for i, c in enumerate(clips):
        top = empty(f"{name}_{c}", top, at if i == 0 else (0, 0, 0), size=.2)
        out[c] = top
    return top, out


rotor_at = Vector((0, 0, C0 - .3))
spin, spins = nest("Rotor", ("Idle", "Charge", "Shutdown", "Warning"), rotor_at)
bm = bmesh.new()                                                     # four tall vanes that turn between column and coils
for k in range(4):
    e = R(90 * k, "Z")
    tall = HZ[-1] - HZ[0] + .6
    loft(bm, [[e @ Vector((.86 + a * .055, b + off, z)) for a, b in ((-1, -.20), (1, -.17), (1, .17), (-1, .20))]
              for z, off in ((0, -.16), (tall / 2, .0), (tall, .16))], lambda i, k: SHELL)
    for z in (.02, tall - .02):
        beam(bm, (0, 0, z), e @ Vector((.86, -.16 if z < 1 else .16, z)), .10, .08, SHELL)
for z in (.02, tall - .02):
    turned(bm, (0, 0, z - .09), (0, 0, z + .09), ((0, .46), (1, .46)), WHITE, 20)
finish(bm, "RotorVanes", spin)

bands = []
for i, z in enumerate(HZ):                                           # light inside each coil, like FieldCoilGlow in the deck
    leaf, chain = nest(f"Band_{i + 1}", ("Idle", "Charge", "Shutdown", "Warning"), (0, 0, z))
    bm = bmesh.new()
    coil(bm, tuple((a * 1.80, b) for a, b in ((.93, -CH - .035), (.93, CH + .035), (.755, CH + .035), (.755, -CH - .035))), (DRIVE,) * 4)
    finish(bm, f"BandGlow_{i + 1}", leaf)
    bands.append(chain)
shades = []                                                          # dampers on the four faces: open to charge, closed to shut down
for k in range(4):
    leaf, chain = nest(f"Damper_{k + 1}", ("Charge", "Shutdown", "Warning"), (0, 0, 0))
    bm = bmesh.new()
    e = R(90 * k, "Z")
    for i in range(COILS - 1):
        z = HZ[i] + PITCH / 2
        for s in (-1, 1):
            box(bm, e @ T((s * .98, -1.70, z)), (.52, .07, .37), TAN)
            box(bm, e @ T((s * .98, -1.745, z)), (.44, .03, .06), GOLD)
    finish(bm, f"DamperPlates_{k + 1}", leaf, .008)
    shades.append((chain, e.to_3x3() @ Vector((0, -1, 0))))
sleeve = empty("Quench_Shutdown", root, (0, 0, TOP - 1.36), size=.2)  # telescoping sleeve that covers the column
bm = bmesh.new()
turned(bm, (0, 0, 0), (0, 0, -(TOP - 1.36 - .72)), [(q / 5 + e, .56 - .02 * q) for q in range(5) for e in (0.001, .199)], SHELL, 24)
for q in range(1, 5):
    d = -(TOP - 2.08) * q / 5
    turned(bm, (0, 0, d + .03), (0, 0, d - .03), ((0, .575 - .02 * q), (1, .575 - .02 * q)), GOLD, 24)
finish(bm, "QuenchSleeve", sleeve)

# ---------------------------------------------------------------- where the power, heat and coolant go
bm = bmesh.new()
for s in (-1, 1):
    for y in ROWS:                                                   # four trunks to the deck lattice
        a, b = Vector((s * 1.70, math.copysign(1.15, y), 2.92)), Vector((s * 5.30, y, 2.92))
        u = (b - a).normalized()
        rod(bm, a, b, .25, WHITE, 16)
        rod(bm, a - u * .2, a + u * .22, .36, TAN, 16)
        for t in (.22, .48, .74):
            p = a.lerp(b, t)
            rod(bm, p - u * .16, p + u * .16, .31, SHELL, 16)
            rod(bm, p - u * .07, p + u * .07, .325, DRIVE, 16)
        m = Matrix((Vector((0, 1, 0)), Vector((0, 0, 1)), Vector((s, 0, 0)))).transposed().to_4x4()
        m.translation = Vector((s * 5.18, y, 2.60))
        prof = tuple((h, z) for h, z in ((.66, 0), (.70, .45), (.42, .45), (.42, 0)))                     # the wall end is a deck coil in small
        coil(bm, prof, (TAN, TAN, WHITE, WHITE), m)
        coil(bm, ((.54, -.02), (.54, .03), (.46, .03), (.46, -.02)), (DRIVE,) * 4, m)
        rod(bm, m @ Vector((0, .32, .02)), m @ Vector((0, .32, .4)), .30, SHELL, 16)
a, b = Vector((-1.25, 1.70, 2.92)), Vector((-1.9, 7.35, 2.92))       # one trunk aft to the sublight engines
rod(bm, a, b, .22, WHITE, 16)
for t in (.05, .35, .65, .95):
    p, u = a.lerp(b, t), (b - a).normalized()
    rod(bm, p - u * .12, p + u * .12, .28, TAN if t in (.05, .95) else SHELL, 16)
block(bm, -2.35, 2.35, Y1 - .34, Y1 - .02, .35, 2.75, WHITE)         # feed panel: the ion engines' square grid
block(bm, -2.18, 2.18, Y1 - .37, Y1 - .33, .50, 2.60, DARK)
for i in range(8):
    for j in range(4):
        x, z = -1.86 + i * .53, .77 + j * .52
        block(bm, x - .21, x + .21, Y1 - .42, Y1 - .36, z - .21, z + .21, SHELL)
        block(bm, x - .15, x + .15, Y1 - .435, Y1 - .41, z - .15, z + .15, DRIVE if (i * 3 + j * 5) % 7 else CABIN)
soften(finish(bm, "PowerTrunks", root), 35)

bm = bmesh.new()                                                     # heat goes up to the fins on the ship's spine
for s in (-1, 1):
    for y in (-.9, .9):
        pipe(bm, [(s * 1.7, y, 7.05), (s * 3.1, y, 7.05), (s * 3.1, math.copysign(5.6, y), 7.05), (s * 3.1, math.copysign(5.6, y), 7.95)], .13, SHELL, GOLD)
for i, y in enumerate((-2.0, -.75, .5)):                             # coolant tanks along the port wall, pumps below, returns to the plinth
    x = 3.95
    turned(bm, (x, y, .30), (x, y, 2.45), ((0, .20), (.06, .42), (.94, .42), (1, .20)), WHITE, 20)
    for z in (.62, 2.05):
        rod(bm, (x, y, z - .05), (x, y, z + .05), .435, GOLD if z < 1 else TAN, 20)
    rod(bm, (x, y, .0), (x, y, .34), .30, TAN, 16)
    block(bm, x - .47, x - .41, y - .07, y + .07, .95, 1.75, DARK)   # level glass
    block(bm, x - .48, x - .45, y - .04, y + .04, .99, 1.25 + .15 * i, CABIN)
pipe(bm, [(3.95, -2.0, 2.42), (3.95, -2.0, 2.72), (3.95, .5, 2.72), (3.95, .5, 2.42)], .075, SHELL, TAN)
pipe(bm, [(3.95, -.75, 2.42), (3.95, -.75, 2.72), (5.05, -.75, 2.72), (5.05, -.75, 3.3)], .075, SHELL, TAN)
for y in (-.55, .05):
    pipe(bm, [(3.6, y, .16), (1.95, y, .16)], .085, SHELL, GOLD)
    block(bm, 2.0, 3.45, y - .13, y + .13, .27, .30, TAN)            # step-over plates
soften(finish(bm, "HeatAndCoolant", root), 35)

# ---------------------------------------------------------------- places to work
bm = bmesh.new()
CY = -3.62                                                           # control station, facing the Hearth
for x in (-1.0, 1.0):
    turned(bm, (x, CY, 0), (x, CY, .72), ((0, .22), (.05, .22), (.12, .10), (.9, .10), (1, .2)), TAN, 16)
arc = [(-1.62, -.34), (-1.0, -.10), (0, 0), (1.0, -.10), (1.62, -.34)]
loft(bm, [[Vector((x, CY + y + d, z)) for d, z in ((-.30, .72), (.26, .72), (.30, .80), (.24, .98), (.17, .98), (-.30, .77))] for x, y in arc], lambda i, k: WHITE)
for i, x in enumerate((-1.18, -.42, .42, 1.18)):
    y = CY - (.10 * abs(x) ** 1.5) + .0
    m = T((x, y - .02, .868)) @ R(24, "X")
    box(bm, m, (.62, .36, .02), DARK)
    box(bm, m @ T((-.12, .03, .012)), (.30, .22, .008), CABIN if i % 2 else DRIVE)
    for q in range(4):
        rod(bm, m @ Vector((.10 + q * .055, -.08, .01)), m @ Vector((.10 + q * .055, -.08, .03)), .014, GOLD if q == i else SHELL, 8)
finish(bm, "ControlStation", root, .006)
S1, S2 = T((-.62, -4.42, 0)) @ R(180, "Z"), T((.62, -4.42, 0)) @ R(180, "Z")
first = seat_at(root, 1, S1)
seat_at(root, 2, S2, first)

bm = bmesh.new()                                                     # workshop along the starboard wall
block(bm, -4.55, -3.62, -5.6, -2.6, .86, .93, WHITE)
for y in (-5.5, -4.1, -2.7):
    block(bm, -4.4, -3.7, y - .04, y + .04, 0, .86, TAN)
for i in range(3):                                                   # drawers
    block(bm, -4.4, -3.70, -4.0, -2.8, .12 + i * .24, .33 + i * .24, WHITE)
    block(bm, -3.71, -3.68, -3.6, -3.2, .21 + i * .24, .25 + i * .24, GOLD)
f = room.side(-1)
for i in range(8):                                                   # tools clipped over the bench
    p, n = f(-5.35 + i * .37, 1.52)
    rod(bm, p + n * .10 - Vector((0, 0, .20)), p + n * .10 + Vector((0, 0, .06)), .022, TAN if i % 2 else GOLD, 8)
    box(bm, T(p + n * .10 + Vector((0, 0, .13))), (.05, .10 + .03 * (i % 3), .10), SHELL)
m = T((-3.98, -4.9, .93))                                            # an ion cell opened for repair on the bench
box(bm, m @ T((0, 0, .10)), (.46, .46, .20), SHELL)
box(bm, m @ T((0, 0, .205)), (.34, .34, .02), DRIVE)
box(bm, m @ T((.02, .52, .03)), (.42, .42, .05), WHITE)
vice = m @ T((0, 1.35, 0))
box(bm, vice @ T((0, 0, .08)), (.16, .22, .16), TAN)
for e in (-1, 1):
    box(bm, vice @ T((0, e * .10, .20)), (.18, .05, .10), SHELL)
finish(bm, "Workbench", root, .005)
bm = bmesh.new()                                                     # spares: rack of coil segments and ion cells
RY0, RY1 = -1.2, 2.2
for y in (RY0, (RY0 + RY1) / 2, RY1):
    for x in (-4.5, -3.65):
        block(bm, x - .03, x + .03, y - .03, y + .03, 0, 2.3, SHELL)
for z in (.12, .85, 1.55, 2.27):
    block(bm, -4.55, -3.60, RY0, RY1, z, z + .04, TAN)
for i in range(4):                                                   # ion cells
    y = RY0 + .30 + i * .42
    box(bm, T((-4.05, y, 1.06)), (.62, .36, .34), SHELL)
    box(bm, T((-3.73, y, 1.06)), (.03, .28, .26), DARK if i != 2 else DRIVE)
    box(bm, T((-4.05, y, 1.72)), (.6, .34, .26), (WHITE, TAN, GOLD, WHITE)[i])
for i in range(3):                                                   # short coil segments
    y = RY0 + 2.12 + i * .46
    for z, mat in ((1.08, WHITE), (.36, TAN)):
        loft(bm, [[Vector((-4.48 + .82 * u, y + .16 * a, z + .17 * b)) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for u in (0, 1)], lambda i, k: mat)
        box(bm, T((-3.65, y, z)), (.03, .20, .22), DARK)
for i in range(3):
    box(bm, T((-4.05, RY0 + .45 + i * .5, .34)), (.7, .42, .34), (GOLD, WHITE, TAN)[i])
    box(bm, T((-4.05, RY0 + 2.1 + i * .45, 1.70)), (.66, .36, .20), (TAN, WHITE, GOLD)[i])
finish(bm, "SpareParts", root, .008)

bm = bmesh.new()                                                     # hand shutoff housing at the end of the gantry
block(bm, -.42, .42, -2.36, -1.80, 4.22, 4.98, WHITE)
block(bm, -.50, .50, -2.30, -1.90, 4.30, 4.36, GOLD)
block(bm, .50, .60, -2.2, -1.86, 4.2, 5.0, TAN)
block(bm, -.60, -.50, -2.2, -1.86, 4.2, 5.0, TAN)
block(bm, -.30, .30, -2.375, -2.35, 4.84, 4.92, DARK)
for i in range(5):
    block(bm, -.26 + i * .11, -.18 + i * .11, -2.385, -2.36, 4.86, 4.90, CABIN if i < 4 else GOLD)
block(bm, 1.98, 2.36, -1.62, -1.20, 0, 1.12, WHITE)                  # floor breaker beside the plinth
block(bm, 1.96, 2.38, -1.64, -1.18, 1.12, 1.16, GOLD)
for x, y in ((-5.25, -5.4), (-5.25, 5.4), (5.25, -5.4)):             # gallery lockers and a coolant valve board
    s = 1 if x > 0 else -1
    block(bm, x - .28, x + .28, y - .9, y + .9, UP, UP + 1.0, WHITE)
    for i in range(3):
        q = y - .58 + i * .58
        block(bm, x - s * .28, x - s * .305, q - .26, q + .26, UP + .08, UP + .92, TAN)
        block(bm, x - s * .30, x - s * .33, q - .06, q + .06, UP + .74, UP + .78, GOLD)
block(bm, -5.60, -5.42, -1.2, 1.2, UP + .55, UP + 1.45, WHITE)       # drive watch board on the starboard gallery
block(bm, -5.43, -5.40, -1.1, 1.1, UP + .65, UP + 1.38, DARK)
for i in range(5):
    block(bm, -5.405, -5.39, -.96 + i * .40, -.70 + i * .40, UP + .74, UP + .86 + .09 * ((i * 2) % 5), DRIVE)
finish(bm, "GalleryFittings", root, .008)
wheel = empty("ShutoffWheel_Shutdown", root, (0, -2.44, 4.56), size=.2)
bm = bmesh.new()
ring(bm, (0, 0, 0), (0, 1, 0), ((-.028, .30), (-.028, .355), (.028, .355), (.028, .30)), GOLD, 32)
for k in range(3):
    rod(bm, (0, 0, 0), (.31 * math.cos(2.094 * k + .5), 0, .31 * math.sin(2.094 * k + .5)), .022, SHELL, 8)
rod(bm, (0, -.04, 0), (0, .10, 0), .06, SHELL, 14)
soften(finish(bm, "ShutoffWheel", wheel), 40)
lever = empty("BreakerLever_Shutdown", root, (1.96, -1.41, .82), size=.2)
bm = bmesh.new()
rod(bm, (0, 0, 0), (-.10, 0, .38), .020, SHELL, 8)
capsule(bm, (-.10, -.09, .38), (-.10, .09, .38), .030, GOLD, 12)
rod(bm, (-.03, 0, 0), (.05, 0, 0), .07, TAN, 14)
soften(finish(bm, "BreakerLever", lever), 40)

# ---------------------------------------------------------------- lights and warning lamps
bm = bmesh.new()
for s in (-1, 1):
    for a, b in zip(RIBS[1:-1], RIBS[2:-1]):
        block(bm, s * 3.55, s * 3.70, a + .3, b - .3, TOP - .05, TOP - .02, CABIN)
        block(bm, s * 4.6, s * 4.75, a + .3, b - .3, UP - .18, UP - .14, CABIN)
    for y in (-6.3, 6.3):
        block(bm, s * .9, s * 2.6, y - .07, y + .07, UP - .18, UP - .14, CABIN)
finish(bm, "WorkLights", root)
bm = bmesh.new()
beacons = []
for i, (x, y, z, d) in enumerate(((2.6, Y0 + .02, 2.75, 1), (-2.6, Y0 + .02, 2.75, 1), (2.6, Y0 + .02, 6.6, 1), (-2.6, Y0 + .02, 6.6, 1),
                                  (3.2, Y1 - .02, 2.95, -1), (-3.2, Y1 - .02, 2.95, -1), (2.6, Y1 - .02, 6.6, -1), (-2.6, Y1 - .02, 6.6, -1)), 1):
    rod(bm, (x, y, z), (x, y + d * .10, z), .17, DARK, 20)
    ring(bm, (x, y + d * .10, z), (0, d, 0), ((-.02, .17), (.03, .17), (.03, .14), (-.02, .14)), GOLD, 20)
    e = empty(f"WarningLamp_{i}", root, (x, y + d * .10, z), size=.1)
    g = bmesh.new()
    turned(g, (0, 0, 0), (0, d * .11, 0), ((0, .13), (.6, .11), (1, .04)), RED, 20)
    finish(g, f"WarningLens_{i}", e)
    beacons.append(e)
finish(bm, "WarningHousings", root)
strips = []
for s, side in ((1, "Port"), (-1, "Starboard")):                     # red edge light slides out from behind the gallery lip
    e = empty(f"WarningStrip_{side}", root, (0, 0, UP - .07), size=.1)
    g = bmesh.new()
    block(g, s * (GX + .02), s * (GX + .06), -GY + .1, GY - .1, -.06, .05, RED)
    finish(g, f"WarningEdge_{side}", e)
    strips.append((e, s))

# ---------------------------------------------------------------- game data
room.solid_sides()
for i, (x0, x1, y0, y1) in enumerate(SLABS + [(-.72, .72, -GY, -2.45)], 1):
    collision(f"Collision_Gallery_{i}", root, x0, x1, y0, y1, UP - .14, UP)
for i, line in enumerate(RAILS, 1):
    rail_collision(root, f"Rail_{i}", line)
convex("Collision_Stair", root, [Vector((x, y, z)) for y in (SY0, SY1) for x, z in ((SX0, 0), (SX1, UP), (SX1, UP - .3), (SX0 + .4, 0))])
for i, y in enumerate((SY0, SY1), 1):
    convex(f"Collision_StairRail_{i}", root, [Vector((x, y + e, z + h)) for e in (-.03, .03) for x, z in ((SX0, 0), (SX1, UP)) for h in (0, 1.0)])
collision("Collision_Hearth", root, -1.95, 1.95, -1.95, 1.95, 0, TOP)
collision("Collision_Shutoff", root, -.6, .6, -2.46, -1.9, 4.2, 5.0)
collision("Collision_Breaker", root, 1.95, 2.38, -1.64, -1.18, 0, 1.2)
convex("Collision_Console", root, [Vector((x, CY + y + d, z)) for x, y in arc for d in (-.30, .30) for z in (0, .98)])
collision("Collision_Workbench", root, -4.6, -3.6, -5.6, -2.6, 0, 1.15)
collision("Collision_Spares", root, -4.6, -3.58, RY0 - .03, RY1 + .03, 0, 2.3)
collision("Collision_Coolant", root, 3.45, 4.5, -2.45, .95, 0, 2.6)
collision("Collision_CoolantPipes", root, 1.95, 3.5, -.70, .20, 0, .30)
collision("Collision_FeedPanel", root, -2.35, 2.35, Y1 - .44, Y1, 0, 2.75)
for i, (x, y) in enumerate(((-5.25, -5.4), (-5.25, 5.4), (5.25, -5.4)), 1):
    collision(f"Collision_Locker_{i}", root, x - .33, x + .33, y - .9, y + .9, UP, UP + 1.0)
for s, side in ((1, "Port"), (-1, "Starboard")):
    for y, end in zip(ROWS, ("Fore", "Aft")):
        a, b = Vector((s * 1.7, math.copysign(1.15, y), 2.92)), Vector((s * 5.3, y, 2.92))
        convex(f"Collision_Trunk_{side}_{end}", root, [p + Vector((0, e, h)) for p in (a, b) for e in (-.3, .3) for h in (-.32, .32)])
collision("Collision_Trunk_Aft", root, -2.2, -.95, 1.7, Y1, 2.65, 3.2)
marker("Entry_01", root, (0, Y0 + .7, UP), (0, 1, 0))
marker("Entry_02", root, (0, Y0 + .7, 0), (0, 1, 0))
SPOTS = [((0, -3.02, UP), (0, 1, 0)), ((1.62 + .05, -2.15, 0), (.35, 1, 0)), ((-3.15, -4.4, 0), (-1, 0, 0)), ((0, 6.45, 0), (0, 1, 0)), ((3.05, -1.4, 0), (1, 0, 0)), ((-4.85, 0, UP), (-1, 0, 0))]
for i, (p, d) in enumerate(SPOTS, 1):                                # hand shutoff, floor breaker, bench, feed panel, coolant, drive watch
    marker(f"Interact_{i:02d}", root, p, d)
marker("Stand_01", root, (-4.6, 3.2, UP), (1, -.5, 0))
marker("Stand_02", root, (4.6, -2.0, UP), (-1, .3, 0))
unwrap(root.children_recursive)

# ---------------------------------------------------------------- clips
turn = lambda ob, name, keys, way="LINEAR": clip(ob, name, "rotation_euler", 2, keys, way)
turn(spins["Idle"], "Core_Idle", [(0, 0), (6, rad(90))])             # four vanes, so a quarter turn closes the loop
clip(spins["Charge"], "Core_Charge", "rotation_euler", 2, [(0, 0), (1.5, rad(60)), (3.0, rad(330)), (4.0, rad(720))])
clip(spins["Shutdown"], "Core_Shutdown", "rotation_euler", 2, [(0, 0), (1.0, rad(50)), (2.6, rad(80)), (4.0, rad(90))])
turn(spins["Warning"], "Core_Breach_Warning", [(0, 0), (.5, rad(34)), (.75, rad(28)), (1.25, rad(66)), (1.5, rad(60)), (2.0, rad(90))])
for i, chain in enumerate(bands):
    keys = []
    for q in range(13):                                              # a slow pulse that climbs the stack
        w = max(math.cos(2 * math.pi * (q / 12 - i / 5)), 0) ** 2
        keys.append((q * .5, (1 + .012 * w, 1 + .012 * w, 1 + .16 * w)))
    clip(chain["Idle"], "Core_Idle", "scale", -1, keys)
    t0 = .3 + i * .55
    clip(chain["Charge"], "Core_Charge", "scale", -1, [(0, (1, 1, 1)), (t0, (1, 1, 1)), (t0 + .45, (1.02, 1.02, 1.40)), (3.4, (1.02, 1.02, 1.32)), (4.0, (1.03, 1.03, 1.56))])
    t0 = 1.2 + (COILS - 1 - i) * .35
    clip(chain["Shutdown"], "Core_Shutdown", "scale", -1, [(0, (1, 1, 1)), (t0, (1, 1, 1)), (t0 + .5, (1, 1, .72)), (4.0, (1, 1, .72))])
    keys = [(q * .125, (1, 1, 1 + (.42 if (q * 5 + i * 3) % 7 < 3 else -.25))) for q in range(1, 16)]
    clip(chain["Warning"], "Core_Breach_Warning", "scale", -1, [(0, (1, 1, 1))] + keys + [(2.0, (1, 1, 1))], "LINEAR")
for k, (chain, d) in enumerate(shades):
    clip(chain["Charge"], "Core_Charge", "location", -1, [(0, (0, 0, 0)), (.2 + .15 * k, (0, 0, 0)), (1.4 + .15 * k, tuple(d * .30)), (4.0, tuple(d * .30))])
    clip(chain["Shutdown"], "Core_Shutdown", "location", -1, [(0, (0, 0, 0)), (1.0, (0, 0, 0)), (2.2, tuple(d * -.04)), (4.0, tuple(d * -.04))])
    j = tuple(d * .05)
    clip(chain["Warning"], "Core_Breach_Warning", "location", -1, [(0, (0, 0, 0)), (.25, j), (.5, (0, 0, 0)), (.75, j), (1.0, (0, 0, 0)), (1.25, j), (1.5, (0, 0, 0)), (1.75, j), (2.0, (0, 0, 0))], "LINEAR")
clip(sleeve, "Core_Shutdown", "scale", 2, [(0, .02), (1.6, .02), (3.6, 1), (4.0, 1)])
clip(wheel, "Core_Shutdown", "rotation_euler", 1, [(0, 0), (1.4, rad(270)), (4.0, rad(270))])
clip(lever, "Core_Shutdown", "rotation_euler", 1, [(0, 0), (.5, rad(-75)), (4.0, rad(-75))])
for i, e in enumerate(beacons):
    a, b = (1, .15) if i % 2 else (.15, 1)
    clip(e, "Core_Breach_Warning", "scale", -1, [(0, (.15,) * 3), (.25, (a,) * 3), (.75, (b,) * 3), (1.25, (a,) * 3), (1.75, (b,) * 3), (2.0, (.15,) * 3)])
for e, s in strips:
    clip(e, "Core_Breach_Warning", "location", 0, [(0, 0), (.25, s * -.125), (1.75, s * -.125), (2.0, 0)])
export("open_horizon_engine_room", root)
report(root, "open_horizon_engine_room")

# ---------------------------------------------------------------- checks and renders
if __name__ == "__main__":
    walk_check(root, dict(gallery_door=[(0, Y0 - .8, UP), (0, -6.2, UP)], floor_door=[(0, Y0 - .8, 0), (0, -5.6, 0)],
                          gantry=[(0, -5.6, UP), (0, -3.1, UP)], round_the_gallery=[(0, -6.2, UP), (-4.45, -6.2, UP), (-4.45, 6.2, UP), (4.6, 6.2, UP), (4.6, -3.9, UP)],
                          stair=[(-1.35, 4.42, 0), (-1.05, 4.42, 0), (3.9, 4.42, UP), (4.6, 4.42, UP)],
                          floor_starboard=[(0, -5.6, 0), (-2.6, -5.2, 0), (-2.6, 5.6, 0), (0, 6.3, 0)], floor_port=[(0, -5.6, 0), (2.7, -5.2, 0), (2.85, -1.1, 0)]))
    st = Stage(bloom=.22)
    st.sun((-.6, .3, -.5), 2.0, (1, .92, .80), 1)
    bpy.context.scene.eevee.shadow_pool_size = "1024"
    for x, y, z, e in ((-2.9, -5.6, 6.9, 130), (2.9, -5.6, 6.9, 130), (-2.9, 5.6, 6.9, 130), (2.9, 5.6, 6.9, 130), (-3.0, -5.6, 3.0, 60), (3.0, -4.6, 3.0, 55),
                       (-3.1, .5, 3.1, 55), (-3.0, 5.8, 3.1, 55), (2.9, 1.9, 2.4, 45), (0, -6.5, 3.0, 40)):
        st.lamp("POINT", e * 1.6, (1, .90, .77), (x, y, z), .4)
    glow = [st.lamp("POINT", 60, (1, .46, .10), (s * 2.3, t * 2.3, z), .5, "HearthGlow") for s in (-1, 1) for t in (-1, 1) for z in (2.0, 5.3)]
    crew = Crew()
    for i, m in enumerate((S1, S2)):
        crew.add(m, seated(1, (10, -14)[i], 4), SEAT_DROP)
    at = lambda p, d: T(p) @ Vector(d).to_track_quat("-Y", "Z").to_matrix().to_4x4()
    p = stand(1, 4)
    p.update({"upper_arm_L": [(Y, 16), (X, -46)], "upper_arm_R": [(Y, -16), (X, -46)], "forearm_L": [(X, -80)], "forearm_R": [(X, -80)]})
    crew.add(at(*SPOTS[0]), p)
    p = stand(1, 0)
    p.update({"upper_arm_L": [(Y, 18), (X, -24)], "upper_arm_R": [(Y, -18), (X, -30)], "forearm_L": [(X, -62)], "forearm_R": [(X, -66)], "head": [(X, 14)]})
    crew.add(at(*SPOTS[2]), p)
    crew.add(at((-4.6, 3.2, UP), (1, -.5, 0)), stand(1, 12))
    crew.check(root)
    st.shoot("62_engine_room", (-4.75, 6.7, 5.75), (.35, -1.0, 2.75), 17.5)
    if "close" in OPT:
        st.shoot("c62_fore", (4.7, -6.7, 5.6), (-.3, 1.0, 2.6), 17)
        st.shoot("c62_low", (-3.0, 6.6, 1.7), (.8, 0, 2.6), 17)
        st.shoot("c62_bench", (-1.2, -6.6, 1.8), (-3.9, -2.0, 1.2), 22)
        st.shoot("c62_port", (-.4, -6.9, 1.7), (3.6, 0, 1.6), 20)
    pose("Core_Charge")
    for o in glow:
        o.data.energy = 190
    st.shoot("63_engine_core", (-3.2, -6.4, 1.55), (.25, 0, 3.55), 19)
    if "close" in OPT:
        pose("Core_Shutdown")
        for o in glow:
            o.data.energy = 4
        st.shoot("c63_shutdown", (-3.2, -6.4, 1.55), (.25, 0, 3.55), 19)
        pose(Core_Breach_Warning=.75)
        for o in glow:
            o.data.energy = 60
        for x in (-2.6, 2.6):
            st.lamp("POINT", 60, (1, .05, .03), (x, 6.9, 6.4), .3)
        st.shoot("c63_warning", (-3.0, -6.6, 5.4), (.6, 1.5, 3.6), 17)
    pose()
    crew.clear()
    save("open_horizon_engine_room")
