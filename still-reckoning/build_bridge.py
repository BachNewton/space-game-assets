"""The bridge of Still Reckoning: a tall, quiet room for six.

Four watchkeepers sit in separate alcoves. The helm has a wide window, the other three a slit each. Two Readers stand on one low step
at the only full-height window: the First Reader decides, the Second must say aloud any reason not to. Between them
and the door hangs a plumb bob, which shows at a glance where the ship's thrust is really pointing.

Run: python ../tools/run_blender.py build_bridge.py [draft] [none | render names]
Writes still_reckoning_bridge.blend, still_reckoning_bridge.glb and renders/12_* to 14_*.
Meters, origin on the floor at the center, forward (toward the windows) -Y, up +Z.
Decks lie across the ship, so the windows look out to starboard. The helm's main display carries the view over the bow
from the ship's Camera_Bow. Ship_Origin places the ship around the room.
In the ship: this origin is at (-5.3, -17.4, 2.0), room up is the ship's bow (-Y) and room forward is starboard (-X).
The windows match the exterior ones in size and place. Presentation figures are not exported.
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
from build_ship import CABIN_LIGHT, CHAR, COMP, DRIVE, GLASS, GOLD, HULL, MATS, beam, box, empty, finish, lathe, solid, tube

scene = kit.scene
W, FRONT, BACK, TOP = 5.2, -2.75, 2.75, 5.4                    # half width, wall faces, ceiling
OPENINGS = [(0, 1.2, .40, 4.90)] + [(x, .24, 1.10, 3.20) for x in (-4.4, -2.6, 2.6, 4.4)]      # center x, half width, bottom, top
HELM = 3                                   # the opening and, less one, the seat of whoever flies
OPENINGS[HELM] = (2.6, .72, .86, 3.06)
SEATS = [(x, -1.62) for x in (-4.4, -2.6, 2.6, 4.4)]
STANDS = [(-.62, -1.20), (.62, -1.20)]
MATS += [kit.material("Clear armored glass", (.02, .025, .03), 0, .04, 0, .06), kit.material("Ceiling glow", (1.0, .86, .66), 0, .6, 1.3),
         kit.material("Stone composite", (.42, .39, .35), 0, .7), kit.material("Floor", (.085, .082, .082), .1, .6)]
CLEAR, SOFT, STONE, FLOOR = range(len(MATS) - 4, len(MATS))
MATS[CLEAR].surface_render_method = "BLENDED"


def wall_with_openings(bm, y0, y1, mat):
    """A slab across the front with every window cut out of it, made of plain pieces."""
    xs = sorted({-W, W, *(x - h for x, h, _, _ in OPENINGS), *(x + h for x, h, _, _ in OPENINGS)})
    for a, b in zip(xs, xs[1:]):
        hole = next(((lo, hi) for x, h, lo, hi in OPENINGS if x - h < (a + b) / 2 < x + h), None)
        for lo, hi in ([(0, hole[0]), (hole[1], TOP)] if hole else [(0, TOP)]):
            box(bm, (a, y0, lo), (b, y1, hi), mat)


def shell(root):
    bm = bmesh.new()
    box(bm, (-W, FRONT - .5, -.15), (W, BACK, 0), FLOOR)
    for i in range(-3, 4):                 # floor joints, and one gold line from the door to the window
        if i:
            box(bm, (i * 1.3 - .006, -.70, 0), (i * 1.3 + .006, BACK, .003), CHAR)
    box(bm, (-W, .9 - .006, 0), (W, .9 + .006, .003), CHAR)
    box(bm, (-.02, 1.32, 0), (.02, BACK, .005), GOLD)
    box(bm, (-.02, -.74, 0), (.02, -.12, .005), GOLD)
    finish(bm, "Floor", root)
    bm = bmesh.new()
    wall_with_openings(bm, FRONT - .12, FRONT, HULL)           # two skins with the shutter pocket between them
    wall_with_openings(bm, FRONT - .50, FRONT - .36, COMP)
    for x, h, lo, hi in OPENINGS:          # deep splayed frames
        d = .10 if h > 1 else .07
        for s in (-1, 1):
            box(bm, (x + s * h, FRONT - .04, lo - d), (x + s * (h + d), FRONT + .07, hi + d), COMP)
            box(bm, (x + s * (h + .004), FRONT + .02, lo), (x + s * (h + .024), FRONT + .078, hi), GOLD)
        box(bm, (x - h, FRONT - .04, hi), (x + h, FRONT + .07, hi + d), COMP)
        box(bm, (x - h, FRONT - .04, lo - d), (x + h, FRONT + .07, lo), COMP)
    for z in (1.30, 3.10):                 # armor bars, the same as on the hull outside
        box(bm, (-1.2, FRONT - .50, z - .06), (1.2, FRONT - .37, z + .06), COMP)
    box(bm, (-.05, FRONT - .50, .4), (.05, FRONT - .37, 4.9), COMP)
    finish(bm, "WindowWall", root, bevel=.012)
    bm = bmesh.new()
    for x, h, lo, hi in OPENINGS:
        box(bm, (x - h, FRONT - .49, lo), (x + h, FRONT - .46, hi), CLEAR)
    finish(bm, "WindowGlass", root)
    bm = bmesh.new()                       # side and back walls: tall narrow panels between ribs
    for s in (-1, 1):
        box(bm, (s * W, FRONT - .5, 0), (s * (W + .2), BACK + .2, TOP), HULL)
        for y in (-1.05, .22, 1.49, 2.68):
            box(bm, (s * (W - .12), y - .06, 0), (s * W, y + .06, TOP), COMP)
        for y in (.86, 2.09):              # inlaid panels, one gold seam each
            box(bm, (s * (W - .035), y - .48, .25), (s * W, y + .48, 4.6), STONE)
            box(bm, (s * (W - .042), y - .004, .25), (s * (W - .03), y + .004, 4.6), GOLD)
    for a, b, lo in ((-W, -.75, 0), (.75, W, 0), (-.75, .75, 2.40)):
        box(bm, (a, BACK, lo), (b, BACK + .2, TOP), HULL)
    for x in (-3.9, -2.5, -1.05, 1.05, 2.5, 3.9):
        box(bm, (x - .06, BACK - .12, 0), (x + .06, BACK, TOP), COMP)
    for x in (-3.2, 3.2):
        box(bm, (x - .60, BACK - .035, 2.55), (x + .60, BACK, 4.6), STONE)
    finish(bm, "Walls", root, bevel=.012)
    bm = bmesh.new()                       # ceiling: two coffers either side of one long line of light
    box(bm, (-W, FRONT - .5, TOP), (W, BACK + .2, TOP + .2), COMP)
    for s in (-1, 1):
        box(bm, (s * .10, FRONT, TOP - .22), (s * .50, BACK, TOP), COMP)
        for y in (-1.75, 0, 1.75):
            box(bm, (s * .50, y - .09, TOP - .16), (s * W, y + .09, TOP), HULL)
        for y in (-.875, .875):
            box(bm, (s * 1.0, y - .55, TOP - .05), (s * (W - .5), y + .55, TOP - .01), SOFT)
            for k in range(6):             # vents beside the lights
                box(bm, (s * (.62 + k * .05), y - .5, TOP - .04), (s * (.64 + k * .05), y + .5, TOP), CHAR)
    box(bm, (-.045, FRONT + .10, TOP - .19), (.045, BACK - .1, TOP - .15), DRIVE)
    box(bm, (-.045, BACK - .12, 2.75), (.045, BACK - .06, TOP - .15), DRIVE)          # and down the wall over the door
    finish(bm, "Ceiling", root, bevel=.01)
    # beyond the door: a lit lobby, so the open door leads somewhere
    bm = bmesh.new()
    box(bm, (-1.1, BACK + .2, -.15), (1.1, BACK + 1.9, 0), FLOOR)
    box(bm, (-1.1, BACK + 1.8, 0), (1.1, BACK + 1.95, 2.6), HULL)
    box(bm, (-1.1, BACK + .2, 2.6), (1.1, BACK + 1.95, 2.75), COMP)
    for s in (-1, 1):
        box(bm, (s * 1.1, BACK + .2, 0), (s * 1.25, BACK + 1.95, 2.6), HULL)
        box(bm, (s * .55, BACK + .4, 2.56), (s * .65, BACK + 1.7, 2.60), CABIN_LIGHT)
        beam(bm, (s * 1.02, BACK + .4, 1.0), (s * 1.02, BACK + 1.7, 1.0), .035, GOLD)
        for y in (.5, 1.6):
            beam(bm, (s * 1.02, BACK + y, 1.0), (s * 1.12, BACK + y, 1.0), .03, GOLD)
    box(bm, (-.5, BACK + 1.76, .3), (.5, BACK + 1.80, 2.2), STONE)
    finish(bm, "Lobby", root, bevel=.008)


def alcoves(root):
    bm = bmesh.new()
    for x in (-3.5, 3.5, -1.72, 1.72):     # fins between the alcoves, cut back in one curve toward the ceiling
        prof = [(FRONT, 0), (-1.15, 0), (-1.12, .4), (-1.16, 1.2), (-1.36, 2.2), (-1.78, 3.2), (-2.35, 4.0), (FRONT, 4.3)]
        kit.ring_loft(bm, [[Vector((x + e, y, z)) for y, z in prof] for e in (-.07, .07)], [COMP])
        line = [Vector((x, y + .004, z)) for y, z in prof[1:7]]
        for a, b in zip(line, line[1:]):
            beam(bm, a, b, .022, GOLD)
        for s in (-1, 1):                  # hand rail on both faces
            beam(bm, (x + s * .12, -2.2, 1.02), (x + s * .12, -1.35, 1.02), .032, GOLD)
            for y in (-2.1, -1.45):
                beam(bm, (x + s * .06, y, 1.02), (x + s * .12, y, 1.02), .026, GOLD)
    finish(bm, "AlcoveFins", root, bevel=.008)
    for i, (x, y) in enumerate(SEATS):
        bm = bmesh.new()                   # low seat on one post, with harness
        lathe(bm, (x, y, 0), (x, y, 1), [(0, .20, COMP), (.03, .18, COMP), (.05, .055, GOLD), (.36, .055, COMP), (.38, .15, COMP), (.41, .15, COMP)], None, 24)
        box(bm, (x - .24, y - .33, .41), (x + .24, y + .20, .435), COMP)
        box(bm, (x - .23, y - .32, .435), (x + .23, y + .15, .476), STONE)
        back = [(.170, .47), (.150, .75), (.160, 1.05), (.185, 1.28)]
        kit.ring_loft(bm, [[Vector((x + sx * w, y + d + t, z)) for sx, t in ((-1, 0), (1, 0), (1, .035), (-1, .035))] for (d, z), w in zip(back, (.21, .22, .20, .15))], [STONE] * 3)
        kit.ring_loft(bm, [[Vector((x + sx * .05, y + d + t, z)) for sx, t in ((-1, .034), (1, .034), (1, .065), (-1, .065))] for d, z in [(.170, .40), *back]], [COMP] * 4)
        for s in (-1, 1):
            beam(bm, (x + s * .10, y + .178, 1.22), (x + s * .12, y + .150, .52), .028, CHAR, None, .012)
            box(bm, (x + s * .225, y - .02, .44), (x + s * .25, y + .05, .52), GOLD)
        finish(bm, f"Seat_{i + 1}", root, bevel=.008)
        bm = bmesh.new()                   # shallow desk under the slit window: one display, one slide, four keys
        prof = [(FRONT, .70), (FRONT + .42, .705), (FRONT + .44, .735), (FRONT + .10, .82), (FRONT, .82)]
        kit.ring_loft(bm, [[Vector((x + e, yy, z)) for yy, z in prof] for e in (-.52, .52)], [HULL])
        slope = Matrix.Translation((x, FRONT + .27, .7775)) @ Matrix.Rotation(math.radians(-14), 4, "X")
        box(bm, (-.25, -.115, -.01), (.25, .115, .006), CHAR, slope)
        box(bm, (-.235, -.10, 0), (.235, .10, .0085), GLASS, slope)
        for k in range(0 if i == HELM - 1 else 4 + i % 2):         # calm abstract traces
            z = -.07 + k * .038
            box(bm, (-.20, z, .008), (-.20 + .34 * (.35 + .6 * ((k * 7 + i * 3) % 5) / 5), z + .006, .0098), DRIVE, slope)
        for k in range(4):
            tube(bm, slope @ Vector((.31 + (k % 2) * .06, -.05 + (k // 2) * .07, 0)), slope @ Vector((.31 + (k % 2) * .06, -.05 + (k // 2) * .07, .018)), .019, .017, GOLD if k == 0 else STONE, None, 16)
        box(bm, (-.40, -.10, 0), (-.375, .10, .008), CHAR, slope)
        box(bm, (-.415, -.02 + .02 * i, .004), (-.36, .015 + .02 * i, .03), GOLD, slope)
        box(bm, (x - .45, FRONT, .10), (x + .45, FRONT + .10, .70), COMP)
        box(bm, (x - .40, FRONT + .10, .62), (x + .40, FRONT + .115, .64), SOFT)
        finish(bm, f"Desk_{i + 1}", root, bevel=.006)
        empty(f"Seat_{i + 1:02d}", root, .3, (x, y, 0))
        if i == HELM - 1:                  # the view over the bow, framed, with a level line and a center mark
            bm = bmesh.new()
            box(bm, (-.262, -.127, .002), (.262, .127, .0092), GOLD, slope)
            box(bm, (-.25, -.115, .003), (.25, .115, .0104), CHAR, slope)
            for s in (-1, 1):
                box(bm, (s * .03, -.001, .0104), (s * .20, .001, .0118), DRIVE, slope)
                box(bm, (-.001, s * .03, .0104), (.001, s * .07, .0118), DRIVE, slope)
            finish(bm, "BowViewFrame", root)
            me = bpy.data.meshes.new("BowViewScreen")
            me.from_pydata([slope @ Vector(p) for p in ((-.24, -.105, .0109), (.24, -.105, .0109), (.24, .105, .0109), (-.24, .105, .0109))], [], [(0, 1, 2, 3)])
            for loop, uv in zip(me.uv_layers.new(name="UVMap").data, ((0, 0), (1, 0), (1, 1), (0, 1))):
                loop.uv = uv
            me.materials.append(kit.material("Bow view", (.05, .06, .085), 0, .3, .6))
            screen = bpy.data.objects.new("BowViewScreen", me)
            bpy.context.collection.objects.link(screen)
            screen.parent = root
            kit.UNWRAPPED.add(me.name)     # its picture coordinates are already right


def lecterns(root):
    bm = bmesh.new()
    box(bm, (-1.42, FRONT, 0), (1.42, -.70, .12), STONE)
    box(bm, (-1.42, -.715, .09), (1.42, -.69, .112), DRIVE)
    for x in (-1.30, 1.30):                # rails at the step's ends
        beam(bm, (x, -2.4, 1.12), (x, -.95, 1.12), .036, GOLD)
        for y in (-2.35, -1.0):
            beam(bm, (x, y, .1), (x, y, 1.12), .034, COMP)
    finish(bm, "ReadersStep", root, bevel=.008)
    for i, (x, y) in enumerate(STANDS):
        bm = bmesh.new()
        first = i == 0
        cy = y - .52
        post = [(.12, .20, .11), (.16, .17, .09), (.60, .10, .065), (1.02, .13, .075), (1.10, .20, .09)]
        kit.ring_loft(bm, [[Vector((x + w * math.copysign(abs(math.cos(a)) ** .6, math.cos(a)), cy + d * math.copysign(abs(math.sin(a)) ** .6, math.sin(a)), z))
                            for a in (math.tau * k / 24 for k in range(24))] for z, w, d in post], [GOLD, COMP, COMP, COMP])
        top = Matrix.Translation((x, cy + .02, 1.17)) @ Matrix.Rotation(math.radians(-16), 4, "X")
        box(bm, (-.33, -.20, -.045), (.33, .20, 0), HULL, top)
        box(bm, (-.345, -.21, -.055), (.345, .21, -.040), GOLD if first else COMP, top)
        box(bm, (-.27, -.15, 0), (.27, .09, .006), GLASS, top)
        for k in range(5):                 # the same measurement drawn twice, once by each team
            box(bm, (-.23, -.12 + k * .038, .005), (-.23 + .2 * (.5 + .1 * k), -.114 + k * .038, .0075), DRIVE, top)
            box(bm, (.03, -.12 + k * .038, .005), (.03 + .2 * (.5 + .1 * k), -.114 + k * .038, .0075), DRIVE, top)
        for k in range(3 if first else 2):
            tube(bm, top @ Vector((-.06 + k * .06, .145, 0)), top @ Vector((-.06 + k * .06, .145, .022)), .020, .018, GOLD, None, 16)
        beam(bm, (x - .33, cy + .245, 1.10), (x + .33, cy + .245, 1.10), .030, GOLD)
        for s in (-1, 1):
            beam(bm, (x + s * .30, cy + .245, 1.10), (x + s * .30, cy + .18, 1.11), .026, GOLD)
        finish(bm, "FirstReaderLectern" if first else "SecondReaderLectern", root, bevel=.006)
        empty(f"Stand_{i + 1:02d}", root, .3, (x, y, .12))


def fittings(root):
    bm = bmesh.new()                       # lockers, record shelves and a bench along the back wall
    for s in (-1, 1):
        box(bm, (s * 1.35, BACK - .42, .42), (s * 3.75, BACK, .47), STONE)
        for x in (1.45, 2.5, 3.65):
            box(bm, (s * x - .04, BACK - .38, 0), (s * x + .04, BACK, .42), COMP)
        for k in range(12):                # the record: one slate for every finished measurement
            x = s * (2.72 + k * .085)
            box(bm, (x - .028, BACK - .16, 1.35), (x + .028, BACK, 1.35 + (.62 if k % 5 else .74)), HULL if k < 8 else CHAR)
        box(bm, (s * 2.62, BACK - .19, 1.30), (s * 3.75, BACK, 1.35), COMP)
        for k in range(3):
            x = s * (1.32 + k * .40)
            box(bm, (min(x, x + s * .36), BACK - .05, .9), (max(x, x + s * .36), BACK, 2.2), COMP)
            box(bm, (x + s * .29, BACK - .075, 1.45), (x + s * .315, BACK - .04, 1.65), GOLD)
        for y in (.86, 2.09):              # emergency masks behind a flush door, grab bar beside
            box(bm, (s * (W - .06), y - .20, 1.35), (s * (W - .03), y + .20, 1.75), COMP)
            beam(bm, (s * (W - .10), y - .42, 1.05), (s * (W - .10), y + .42, 1.05), .034, GOLD)
            for yy in (y - .38, y + .38):
                beam(bm, (s * (W - .10), yy, 1.05), (s * W, yy, 1.05), .028, GOLD)
    finish(bm, "BackFittings", root, bevel=.006)
    bm = bmesh.new()                       # door frame with threshold
    for s in (-1, 1):
        box(bm, (s * .68, BACK - .10, 0), (s * .86, BACK + .24, 2.52), COMP)
        box(bm, (s * .69, BACK - .112, .1), (s * .705, BACK - .095, 2.4), GOLD)
    box(bm, (-.86, BACK - .10, 2.36), (.86, BACK + .24, 2.55), COMP)
    box(bm, (-.68, BACK - .05, 0), (.68, BACK + .20, .015), GOLD)
    box(bm, (.93, BACK - .03, 1.15), (1.0, BACK, 1.33), GLASS)
    box(bm, (.945, BACK - .034, 1.22), (.985, BACK - .028, 1.26), DRIVE)
    finish(bm, "DoorFrame", root, bevel=.008)
    # the plumb: gimbal in the ceiling, thin rod, heavy gold bob over a graduated ring in the floor
    bm = bmesh.new()
    lathe(bm, (0, .6, 0), (0, .6, 1), [(0, .42, COMP), (.012, .42, GOLD), (.018, .40, CHAR), (.018, .33, GOLD), (.022, .32, FLOOR), (.022, .012, FLOOR)], None, 48)
    for k in range(24):
        a = math.tau * k / 24
        r = .345 if k % 6 else .33
        box(bm, (r, -.003, .017), (.39, .003, .022), GOLD, Matrix.Translation((0, .6, 0)) @ Matrix.Rotation(a, 4, "Z"))
    lathe(bm, (0, .6, TOP - .40), (0, .6, TOP - .1), [(0, .06, GOLD), (.04, .10, COMP), (.28, .10, COMP)], None, 24)
    finish(bm, "PlumbMount", root, smooth_shade=True)
    bm = bmesh.new()
    lathe(bm, (0, .6, TOP - .38), (0, .6, .12), [(0, .007, COMP), (3.83, .007, GOLD), (3.85, .020, GOLD), (3.90, .055, GOLD), (4.02, .070, HULL), (4.04, .070, GOLD), (4.12, .062, GOLD),
                                                 (4.38, .014, GOLD), (4.42, .002, GOLD)], None, 24)
    plumb = finish(bm, "PlumbBob", root, (0, .6, TOP - .38), smooth_shade=True)
    return plumb


def moving(root, plumb):
    leaves = []
    for s, label in ((-1, "R"), (1, "L")):
        bm = bmesh.new()
        a, b = sorted((s * .005, s * .72))
        box(bm, (a, BACK + .05, .012), (b, BACK + .13, 2.38), STONE)
        box(bm, (min(s * .005, s * .04), BACK + .04, .012), (max(s * .005, s * .04), BACK + .14, 2.38), COMP)
        box(bm, (s * .12 - .012, BACK + .015, .95), (s * .12 + .012, BACK + .05, 1.45), GOLD)
        ob = finish(bm, f"Door_{label}", root, (s * .36, BACK + .09, 1.2), bevel=.006)
        solid(f"Collision_Door_{label}", ob, (-.36, -.04, -1.19), (.36, .04, 1.18))
        leaves.append((ob, s))
    # shutters wait in the pocket inside the window wall
    shutters = []
    for s in (-1, 1):
        for k, y in ((0, FRONT - .19), (1, FRONT - .30)):
            bm = bmesh.new()
            a, b = sorted((s * 1.215, s * 1.825))
            box(bm, (a, y - .035, .38), (b, y + .035, 4.92), STONE)
            for z in (1.3, 2.2, 3.1, 4.0):
                box(bm, (a, y - .038, z - .006), (b, y + .038, z + .006), CHAR)
            ob = finish(bm, f"Shutter_{'R' if s < 0 else 'L'}{k + 1}", root, (s * 1.52, y, 2.65), bevel=.006)
            shutters.append((ob, Vector((-s * (1.215 if k == 0 else .612), 0, 0)), 0 if k == 0 else 12))
    for i, (x, h, lo, hi) in enumerate(OPENINGS[1:]):
        bm = bmesh.new()
        y = FRONT - .24
        box(bm, (x - h - .02, y - .035, hi + .02), (x + h + .02, y + .035, min(TOP - .02, hi + (hi - lo) + .06)), STONE)
        ob = finish(bm, f"Shutter_Slit{i + 1}", root, (x, y, hi + 1.1), bevel=.006)
        shutters.append((ob, Vector((0, 0, lo - hi - .02)), 20 + 6 * i))
    return leaves, shutters


def collisions(root):
    solid("Collision_Floor", root, (-W, FRONT - .5, -.15), (W, BACK + 1.9, 0))
    solid("Collision_FrontWall", root, (-W, FRONT - .5, 0), (W, FRONT, TOP))
    solid("Collision_Ceiling", root, (-W, FRONT, TOP - .2), (W, BACK, TOP + .2))
    for s, n in ((-1, "R"), (1, "L")):
        solid(f"Collision_SideWall_{n}", root, (s * (W - .1), FRONT, 0), (s * (W + .2), BACK, TOP))
        solid(f"Collision_BackWall_{n}", root, (s * .72, BACK - .05, 0), (s * W, BACK + .2, TOP))
        solid(f"Collision_Bench_{n}", root, (s * 1.35, BACK - .42, 0), (s * 3.75, BACK, .47))
        solid(f"Collision_LobbyWall_{n}", root, (s * 1.0, BACK + .2, 0), (s * 1.25, BACK + 1.95, 2.6))
    solid("Collision_BackWall_Top", root, (-.72, BACK, 2.38), (.72, BACK + .2, TOP))
    solid("Collision_LobbyEnd", root, (-1.1, BACK + 1.76, 0), (1.1, BACK + 1.95, 2.6))
    solid("Collision_ReadersStep", root, (-1.42, FRONT, 0), (1.42, -.70, .12))
    solid("Collision_Plumb", root, (-.09, .51, .2), (.09, .69, TOP))
    for i, x in enumerate((-3.5, 3.5, -1.72, 1.72)):
        solid(f"Collision_Fin_{i + 1}", root, (x - .12, FRONT, 0), (x + .12, -1.12, 3.0))
    for i, (x, y) in enumerate(SEATS):
        solid(f"Collision_Seat_{i + 1}", root, (x - .24, y - .33, 0), (x + .24, y + .24, .476))
        solid(f"Collision_Desk_{i + 1}", root, (x - .52, FRONT, .70), (x + .52, FRONT + .44, .82))
    for i, (x, y) in enumerate(STANDS):
        solid(f"Collision_Lectern_{i + 1}", root, (x - .35, y - .74, .12), (x + .35, y - .28, 1.25))


def watch(x_seat=0.0):
    """Seated at the desk: hands on the controls, eyes on the slit window."""
    p = crew.sit(0, 0)
    for tag, sx in (("L", 1), ("R", -1)):
        up, fore = crew.reach(sx, (sx * .17, -.545, .865 + crew.SIT), (sx * .8, .3, -.6))
        p["aims"].update({f"upper_arm_{tag}": up, f"forearm_{tag}": fore, f"hand_{tag}": (Vector((-sx * .12, -1, -.12)), Vector((0, .12, -1)))})
    return p


def read(look=0.0):
    """Standing at a lectern, hands on its rail."""
    p = crew.stand(0, look)
    for tag, sx in (("L", 1), ("R", -1)):
        up, fore = crew.reach(sx, (sx * .20, -.175, 1.085), (sx * .7, .5, -.3))
        p["aims"] = {**p.get("aims", {}), f"upper_arm_{tag}": up, f"forearm_{tag}": fore, f"hand_{tag}": (Vector((-sx * .15, -.95, -.35)), Vector((0, .35, -1)))}
        p["turns"][f"fingers_{tag}"] = []
    return p


def build(root):
    shell(root)
    alcoves(root)
    lecterns(root)
    plumb = fittings(root)
    leaves, shutters = moving(root, plumb)
    collisions(root)
    # room X, Y, Z are the ship's -Z, +X, -Y
    inside = Matrix(((0, 1, 0, -5.3), (0, 0, -1, -17.4), (-1, 0, 0, 2.0), (0, 0, 0, 1)))
    place = inside.inverted()
    origin = empty("Ship_Origin", root, 1, place.translation)
    origin.rotation_euler = place.to_euler()
    for ob in [o for o in root.children_recursive if o.type == "MESH"]:
        kit.unwrap(ob)
        for mod in ob.modifiers:           # rounder edges than the ship's: these are seen from a meter away
            mod.segments = 2
    for ob, s in leaves:
        r = ob.location.copy()
        kit.clip(ob, "Door_Open", 41, lambda f: {"location": r + Vector((s * .70 * kit.smooth(1, 41, f), 0, 0))}, 2)
    for ob, move, late in shutters:
        r = ob.location.copy()
        kit.clip(ob, "Shutters_Close", 121, lambda f: {"location": r + move * kit.smooth(1 + late, 80 + late, f)}, 3)
    kit.clip(plumb, "Idle", 241, lambda f: {"rotation_euler": (math.radians(.25) * math.sin(math.tau * (f - 1) / 120), math.radians(.18) * math.sin(math.tau * (f - 1) / 240), 0)}, 4)


def main():
    root = empty("StillReckoningBridge", None, 1)
    build(root)
    kit.export(root, "still_reckoning_bridge.glb", 241)
    print("BUILD bridge triangles", kit.triangles(root.children_recursive))
    # ---- pictures
    cam = kit.space_scene(suns=False)
    cam.data.clip_start = .05
    kit.sun("Star", (.35, .8, -.45), 3.0, (1, .92, .82), .6)
    for x, y, e in ((-2.9, .3, 330), (2.9, .3, 330), (0, .6, 170), (0, -1.6, 110)):
        o = crew.area((x, y, TOP - .30), e, 1.6, (1, .86, .68), (x, y * .8, 0))
    crew.area((0, BACK + 1.0, 2.4), 40, .8, (1, .78, .5), (0, BACK + 1.0, 0))
    for x, _ in SEATS:
        crew.area((x, -1.0, 3.9), 42, .5, (1, .84, .62), (x, -2.2, .7))
    kit.show()
    kit.aim(cam, 205, 16, 6.5, (0, -.6, 1.6))
    kit.save_blend("still_reckoning_bridge.blend")
    people = []

    def place(pose, at):
        rig = crew.make_oshene()
        rig.show()
        rig.pose(0, **pose)
        rig.arm.location = at
        people.append(rig)
        return rig

    seated = place(watch(), (*SEATS[2], 0))
    place(watch(), (*SEATS[0], 0))
    place(read(3), (*STANDS[0], .12))
    second = place(read(-8), (*STANDS[1], .12))
    bpy.context.view_layer.update()
    if "check" in kit.ARGS:
        check(root, people)
    cam.data.lens = 21
    shots = {"12_bridge_wide": (Vector((3.3, 2.45, 2.25)), Vector((-1.0, -2.2, 1.55)), 19), "13_bridge_station": (Vector((3.20, -.62, 1.92)), Vector((2.42, -2.45, 1.02)), 19),
             "14_bridge_view": (Vector((.35, 1.35, 2.0)), Vector((-.10, -6, 2.25)), 24)}
    outside()
    for name, (at, to, lens) in shots.items():
        if set(kit.VIEWS) - {"check"} and name not in kit.VIEWS:
            continue
        cam.location, cam.data.lens = at, lens
        cam.rotation_euler = (to - at).to_track_quat("-Z", "Y").to_euler()
        kit.shoot(name)
    print("BUILD OK")


def outside():
    """The home world beyond the glass, for the pictures only."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(kit.HERE, "home-system", "bodies", "stillmere.glb"))
    new = [o for o in bpy.data.objects if o not in before]
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(c) for o in new if o.type == "MESH" for c in o.bound_box]
    size = max(max(p[i] for p in pts) - min(p[i] for p in pts) for i in range(3))
    holder = bpy.data.objects.new("Outside", None)
    bpy.context.collection.objects.link(holder)
    for o in new:
        if o.parent is None:
            o.parent = holder
    holder.scale = (900 / size,) * 3
    holder.location = (-260, -1500, 230)
    kit.sun("PlanetLight", (-.75, -1, -.25), 5.5, (1, .86, .70))           # from behind the room, so its walls keep it out
    crew.area((3.15, -2.35, 2.35), 16, .4, (1, .86, .68), (2.55, -1.6, 1.4))


def check(root, people):
    """Do the figures pass through the furniture? Is anything between their eyes and space but glass?"""
    from mathutils.bvhtree import BVHTree
    deps = bpy.context.evaluated_depsgraph_get()

    def tree(ob):
        e = ob.evaluated_get(deps)
        me = e.to_mesh()
        return BVHTree.FromPolygons([ob.matrix_world @ v.co for v in me.vertices], [tuple(p.vertices) for p in me.polygons]), [ob.matrix_world @ v.co for v in me.vertices]

    room = {o.name: tree(o)[0] for o in root.children_recursive if o.type == "MESH" and not kit.is_solid(o)}
    for i, rig in enumerate(people):
        t, vs = tree(rig.bodies[0])
        print("CHECK figure", i, {n: len(r.overlap(t)) for n, r in room.items() if r.overlap(t)}, "lowest", round(min(v.z for v in vs), 3))
        eye = rig.arm.matrix_world @ rig.arm.pose.bones["head"].matrix @ Vector((0, .105, .12))
        free = 0
        for a in range(-12, 13, 4):
            d = Vector((math.sin(math.radians(a * .3)), -1, math.sin(math.radians(a)) * .5))
            free += not any(r.ray_cast(eye, d)[0] for n, r in room.items() if n != "WindowGlass")
        print("CHECK view", i, "eye", [round(c, 2) for c in eye], f"{free} of 7 sight lines clear")


if __name__ == "__main__":
    main()
