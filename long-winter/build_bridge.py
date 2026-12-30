"""Builds the Long Winter's bridge: long_winter_bridge.blend, long_winter_bridge.glb and renders 12 to 14.

Three joined hexagonal cells in the foremost module. Forward: the standing watch, on a raised step at the raked window,
with the hand-steered searchlight. Middle: the helm, facing the bow, at the head of a ring of five seats that look outward.
Aft: the rescue warden's board beside the door. Nine places, matching the crisis crew in crew-profile.md.

Origin on the floor at the middle of the ring; Ship_Origin marks the ship's own origin. Clips: Door_Open, Lamp_Steer,
Visor_Shutters_Close. Queue:  python ../tools/run_blender.py build_bridge.py [render numbers] [final]
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh
import bpy
from mathutils import Matrix, Vector
from kit import *
import rooms

fresh(8)
scene = bpy.context.scene
FLEECE, CLEAR = len(MATS), len(MATS) + 1
MATS += [material("Fleece", (.60, .50, .38), 0, .95), material("Port glass", (.80, .76, .70), 0, .04, alpha=.07)]
R, H, FWD, AFT = 4.92, 3.40, -9.0, 8.6                # half width at the floor, ceiling height, window foot, aft bulkhead
half = lambda z: R - z / S3                           # the hexagon's upper walls lean in
root = empty("LongWinterBridge", None)
empty("Ship_Origin", root, (0, 46, 0))


def frame(at, right, up):
    r, u = Vector(right).normalized(), Vector(up).normalized()
    return Matrix.Translation(at) @ Matrix((r, u, r.cross(u))).transposed().to_4x4()


FLOOR = Matrix()
CEIL = frame((0, 0, H), (-1, 0, 0), (0, 1, 0))
WALL = {s: frame((s * R, 0, 0), (0, -s, 0), (-s / S3, 0, 1)) for s in (1, -1)}            # X along the ship, Y up the slope, Z inward
UP = 2 / S3                                           # wall length per metre of height
BACK = frame((0, AFT, 0), (1, 0, 0), (0, 0, 1))
VISOR = frame((0, FWD, 0), (1, 0, 0), (0, .8, 1))     # raked window wall
VISOR = VISOR if VISOR.col[2].y > 0 else frame((0, FWD, 0), (-1, 0, 0), (0, .8, 1))
RAKE = math.hypot(1, .8)
flipx = 1 if VISOR.col[0].x > 0 else -1

def studs(bm, m, x0, x1, y0, y1, mat=SLATE, rad=.022, h=.012, inset=.09):
    """Fasteners in the corners of a panel."""
    for x in (x0 + inset, x1 - inset):
        for y in (y0 + inset, y1 - inset):
            tile(bm, m @ Matrix.Translation((x, y, 0)), [(rad * p[0], rad * p[1]) for p in hexagon(1)], 0, h, .006, mat)


# ---------------------------------------------------------------- shell
bm = bmesh.new()
flat(bm, FLOOR, [(-R, FWD), (R, FWD), (R, AFT), (-R, AFT)], -.02, SLATE)
top_y = FWD + .8 * H
flat(bm, CEIL, [(-half(H), top_y), (half(H), top_y), (half(H), AFT), (-half(H), AFT)], 0, GREY)
CELLS = [(-8.6, -4.35), (-4.15, 3.55), (3.75, 8.5)]
for y0, y1 in CELLS:                                  # deck plates in each cell, coral line round its edge
    n = round((y1 - y0) / 1.3)
    for i in range(n):
        a, b = y0 + (y1 - y0) * i / n, y0 + (y1 - y0) * (i + 1) / n
        for k in range(6):
            x0, x1 = -4.5 + 1.5 * k, -3.0 + 1.5 * k
            tile(bm, FLOOR, [(x0 + .03, a + .03), (x1 - .03, a + .03), (x1 - .03, b - .03), (x0 + .03, b - .03)], -.02, 0, .01, GREY)
            studs(bm, FLOOR, x0, x1, a, b, SLATE, .03, .004, .12)
            if k in (0, 5):                           # grip bars along the walkways
                for q in range(4):
                    tile(bm, FLOOR, rect((x0 + x1) / 2, a + (b - a) * (q + 1) / 5, .9, .05), -.002, .006, .004, SLATE)
PORTS = [-3.0, -1.0, 1.0, 3.0]                        # side ports; same deck line as the ship's outer windows
P0, P1, PW = 1.12 * UP, 2.12 * UP, 1.46
for s, m in WALL.items():
    top = H * UP
    line = lambda y: -y * s
    def strip(ya, yb, a, b, mat, depth=.06, back=HEARTH):
        x0, x1 = sorted((line(ya), line(yb)))
        flat(bm, m, rect((x0 + x1) / 2, (a + b) / 2, x1 - x0, b - a), 0, back)
        tile(bm, m, rect((x0 + x1) / 2, (a + b) / 2, x1 - x0 - .06, b - a - .06), 0, depth, .03, mat)
        if x1 - x0 > .4 and b - a > .4:
            studs(bm, m @ Matrix.Translation((0, 0, depth)), x0, x1, a, b)
    for y0, y1 in ((FWD + .8 * 1.3, -4.25), (3.65, AFT)):       # solid lining fore and aft
        n = max(1, round((y1 - y0) / 1.5))
        for i in range(n):
            a, b = y0 + (y1 - y0) * i / n, y0 + (y1 - y0) * (i + 1) / n
            for z0, z1, mat in ((0, .9 * UP, GREY), (.9 * UP, 2.3 * UP, FROST), (2.3 * UP, top, GREY)):
                strip(a, b, z0, z1, mat)
    quad = [(line(FWD), 0), (line(FWD + 1.04), 0), (line(FWD + 1.04), top), (line(FWD + .8 * H), top)]
    flat(bm, m, quad if s < 0 else quad[::-1], 0, FROST)
    for i in range(4):
        a, b = -4.25 + 1.975 * i, -4.25 + 1.975 * (i + 1)
        strip(a, b, 0, P0 - .12, GREY)
        strip(a, b, P1 + .12, top, FROST)
        c = PORTS[i]                                  # deep armored frame round each opening
        for y0, y1 in ((a, c - PW / 2), (c + PW / 2, b)):
            strip(y0, y1, P0 - .12, P1 + .12, FROST)
        for t0, t1 in ((P0 - .12, P0), (P1, P1 + .12)):
            tile(bm, m, rect(line(c), (t0 + t1) / 2, PW, t1 - t0), -.34, .10, .02, SLATE)
        for e in (-1, 1):
            tile(bm, m, rect(line(c) + e * (PW / 2 + .03), (P0 + P1) / 2, .10, P1 - P0 + .24), -.34, .12, .02, SLATE)
        tile(bm, m, rect(line(c), P1 + .24, .9, .05), .05, .09, .01, CABIN)
    handrail(bm, m, -3.9, 3.9, .98 * UP, .14, .025)
    for k, (q, rad) in enumerate(((3.02, .055), (3.16, .035), (3.26, .035))):       # heat and air lines under the ceiling
        pipe = [m @ Vector((line(y), q * UP, .10 + rad)) for y in (-5.2, 8.3)]
        tube(bm, *pipe, rad, (GREY, CORAL, SLATE)[k], 10)
        d = (pipe[1] - pipe[0]).normalized()
        for i in range(12):
            lathe(bm, pointing(pipe[0] + d * (.5 + i * 1.14), d), [(0, rad), (.01, rad + .018), (.07, rad + .018), (.08, rad)], SLATE, n=10)
    for i in range(5):                                # switch boxes and a hand lamp between the ports
        x = line(-4.25 + 1.975 * i)
        block(bm, (x, .55 * UP, .12), (.30, .42, .12), SLATE, m, .025)
        for a in range(3):
            for b in range(4):
                tile(bm, m, rect(x - .08 + a * .08, .55 * UP - .13 + b * .085, .055, .055), .175, .20, .008, (CORAL, GREY, CABIN, GREY)[(a + 2 * b + i) % 4])
for y in (-4.25, 3.65):                               # heavy hexagonal ribs where the cells join
    pts = [(R, 0), (half(H), H), (-half(H), H), (-R, 0)]
    for (xa, za), (xb, zb) in zip(pts, pts[1:]):
        a, b = Vector((xa, y, za)), Vector((xb, y, zb))
        d = (b - a).normalized()
        m = Matrix.Translation((a + b) / 2) @ Matrix((d, Vector((0, 1, 0)), d.cross(Vector((0, 1, 0))))).transposed().to_4x4()
        block(bm, (0, 0, 0), ((b - a).length + .1, .34, .36), SLATE, m, .06)
        for e in (-.1, .1):
            block(bm, (0, e, .0), ((b - a).length * .92, .05, .40), CABIN, m)
        for q in range(9):
            for w in (-.19, .19):
                lathe(bm, m @ Matrix.Translation(((q - 4) * (b - a).length / 9.4, 0, w)) @ (Matrix.Rotation(math.pi, 4, "X") if w < 0 else Matrix()),
                      [(-.02, .035), (.012, .030)], GREY, (None, GREY), 8)
for y0, y1 in CELLS:                                  # ceiling coffers, glowing like hearth stones
    c = (y0 + y1) / 2 if y0 > -8 else -5.35
    size = 1.75 if y0 == -4.15 else .95
    tile(bm, CEIL, [(size * 1.18 * p[0], size * 1.18 * p[1] + c) for p in hexagon(1)], 0, .12, .08, SLATE)
    tile(bm, CEIL, [(size * p[0], size * p[1] + c) for p in hexagon(1)], .11, .15, .04, CABIN)
    for a, b in zip(hexagon(1), hexagon(1)[1:] + hexagon(1)[:1]):       # slatted glare guard
        for q in (.35, .65):
            tube(bm, CEIL @ Vector((size * q * a[0], size * q * a[1] + c, .19)), CEIL @ Vector((size * q * b[0], size * q * b[1] + c, .19)), .022, SLATE, 6)
        tube(bm, CEIL @ Vector((0, c, .19)), CEIL @ Vector((size * a[0], size * a[1] + c, .19)), .022, SLATE, 6)
    for x in (-2.3, 2.3) if y0 > -8 else ():
        tile(bm, CEIL, rect(x, c, .26, (y1 - y0) * .8), 0, .06, .03, FROST)
# aft bulkhead round the door
for q in ([(-R, 0), (-.80, 0), (-.80, H), (-half(H), H)], [(.80, 0), (R, 0), (half(H), H), (.80, H)], [(-.80, 2.40), (.80, 2.40), (.80, H), (-.80, H)]):
    flat(bm, BACK, q, 0, FROST)
for s in (-1, 1):
    tile(bm, BACK, rect(s * .87, 1.2, .16, 2.4), 0, .14, .03, CORAL)
    tile(bm, BACK, rect(s * 2.55, 1.1, 2.9, .12), 0, .05, .02, CORAL)
tile(bm, BACK, rect(0, 2.47, 1.9, .16), 0, .14, .03, CORAL)
tile(bm, BACK, rect(0, 2.75, .7, .12), 0, .08, .02, SIGNAL)
HALL = Matrix.Translation((0, AFT + .26, 0))          # a finished lift lobby beyond the door
rooms.shell(bm, HALL, 2.6, 3.0, 2.5, door=(1.6, 2.38))
rooms.reveal(bm, HALL, 0, 1.6, 2.38, .26)
lift = HALL @ frame((0, 3.0, 0), (1, 0, 0), (0, 0, 1))
tile(bm, lift, rect(0, 1.12, 1.56, 2.24), 0, .10, .03, CORAL)
for s in (-1, 1):
    tile(bm, lift, rect(s * .34, 1.08, .66, 2.12), .09, .13, .02, GREY)
    flat(bm, lift, rect(s * .34, 1.6, .30, .36), .135, CABIN)
handrail(bm, HALL @ frame((1.3, 1.5, 0), (0, -1, 0), (0, 0, 1)), -1.2, 1.2, .95, .12, .022)
rooms.hearth(bm, HALL @ Matrix.Translation((-.9, 2.5, 0)), .8)

# ---------------------------------------------------------------- watch window: five deep lights in the raked wall
V0, V1 = .52 * RAKE, 3.20 * RAKE
span = lambda v, k=.97: half(v / RAKE) * k
flat(bm, VISOR, [(-R, 0), (R, 0), (span(V0, 1), V0), (-span(V0, 1), V0)], 0, GREY)
flat(bm, VISOR, [(-span(V1, 1), V1), (span(V1, 1), V1), (half(H), H * RAKE), (-half(H), H * RAKE)], 0, FROST)
tile(bm, VISOR, [(-span(V0) + .1, V0 - .30), (span(V0) - .1, V0 - .30), (span(V0) - .16, V0), (-span(V0) + .16, V0)], -.30, .24, .05, SLATE)
tile(bm, VISOR, [(-span(V1), V1), (span(V1), V1), (span(V1) - .1, V1 + .22), (-span(V1) + .1, V1 + .22)], -.30, .20, .05, SLATE)
for i in range(6):
    f = -1 + 2 * i / 5
    a, b = Vector((span(V0) * f, V0, 0)), Vector((span(V1) * f, V1, 0))
    d = (b - a).normalized()
    m = VISOR @ Matrix.Translation((a + b) / 2) @ Matrix((d, Vector((0, 0, 1)).cross(d), Vector((0, 0, 1)))).transposed().to_4x4()
    block(bm, (0, 0, -.06), ((b - a).length + .1, .15 if 0 < i < 5 else .26, .34), SLATE, m, .04)
    block(bm, (0, 0, .115), ((b - a).length * .9, .05, .02), CORAL if i in (2, 3) else GREY, m)
finish(bm, "Bridge_Shell", root)
bm = bmesh.new()
flat(bm, VISOR, [(-span(V0), V0), (span(V0), V0), (span(V1), V1), (-span(V1), V1)], -.14, CLEAR)
for s, m in WALL.items():
    for c in PORTS:
        flat(bm, m, rect(-c * s, (P0 + P1) / 2, PW, P1 - P0), -.16, CLEAR)
finish(bm, "Bridge_Glass", root)

# ---------------------------------------------------------------- furniture
def screen(bm, m, x, y, w, h, mat=CABIN, tilt=0):
    m = m @ Matrix.Translation((x, y, 0)) @ Matrix.Rotation(math.radians(tilt), 4, "X")
    tile(bm, m, rect(0, 0, w + .06, h + .06), 0, .03, .01, SLATE)
    flat(bm, m, rect(0, 0, w, h), .034, mat)
    return m @ Matrix.Translation((0, 0, .036))


def readout(bm, m, w, h, kind):
    """Pictures, never writing: bars, a trace, or range rings."""
    if kind == 0:
        for k in range(6):
            v = h * (.25 + .6 * abs(math.sin(k * 1.9 + 1)))
            flat(bm, m, rect(-w * .38 + k * w * .15, -h * .42 + v / 2, w * .09, v), .002, SLATE)
    elif kind == 1:
        for k in range(10):
            flat(bm, m, rect(-w * .42 + k * w * .093, h * .30 * math.sin(k * 1.1), w * .07, h * .07), .002, CORAL)
    else:
        for r in (.14, .27, .40):
            pts = [(r * h * math.cos(math.radians(60 * k)), r * h * math.sin(math.radians(60 * k))) for k in range(6)]
            for a, b in zip(pts, pts[1:] + pts[:1]):
                q = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
                flat(bm, m @ Matrix.Translation((*q, 0)) @ Matrix.Rotation(math.atan2(b[1] - a[1], b[0] - a[0]), 4, "Z"), rect(0, 0, r * h, h * .03), .002, SLATE)


def chair(bm):
    """Broad padded seat, top at .46 m, for shoulders .7 m across. Faces -Y with the sitter's feet at the origin."""
    y = .10
    lathe(bm, Matrix.Translation((0, y, 0)), [(0, .32), (.04, .30), (.06, .09), (.30, .08), (.33, .20)], [SLATE, SLATE, GREY, SLATE], (None, SLATE), 18)
    block(bm, (0, y + .01, .375), (.66, .60, .09), SLATE, bevel=.03)
    block(bm, (0, y, .42), (.60, .56, .08), FLEECE, bevel=.035)
    m = Matrix.Translation((0, y + .34, .50)) @ Matrix.Rotation(math.radians(-8), 4, "X")
    block(bm, (0, .055, .38), (.64, .06, .86), FROST, m, .028)
    block(bm, (0, .010, .36), (.54, .07, .74), FLEECE, m, .034)
    block(bm, (0, .092, .60), (.40, .02, .10), CORAL, m, .008)
    for z in (.14, .36, .58):                         # quilted back and seat
        block(bm, (0, -.030, z), (.48, .03, .19), FLEECE, m, .014)
    for q in (-.14, .05, .24):
        block(bm, (0, y - .05 + q, .463), (.52, .16, .022), FLEECE, bevel=.010)
    for s in (-1, 1):                                 # belts
        block(bm, (s * .17, -.050, .36), (.05, .012, .70), SLATE, m, .004)
        block(bm, (s * .17, -.060, .30), (.08, .015, .07), CORAL, m, .005)
    for s in (-1, 1):
        block(bm, (s * .38, y + .06, .66), (.09, .40, .06), FLEECE, bevel=.025)
        block(bm, (s * .38, y + .16, .52), (.05, .10, .26), SLATE, bevel=.015)


def console(bm, kind):
    """Desk for a seated Hallin: hands rest at .78 m, knees clear below. Placed on the same frame as the chair."""
    block(bm, (0, -.92, .36), (1.10, .30, .72), GREY, bevel=.04)
    block(bm, (0, -.76, .05), (1.20, .62, .10), SLATE, bevel=.03)
    top = Matrix.Translation((0, -.70, .745)) @ Matrix.Rotation(math.radians(12), 4, "X")
    block(bm, (0, 0, -.02), (1.36, .52, .07), FROST, top, .02)
    block(bm, (0, .262, -.02), (1.36, .03, .085), CORAL, top, .01)
    top = top @ Matrix.Translation((0, 0, .016))
    readout(bm, screen(bm, top, 0, .02, .50, .28), .50, .28, kind)
    for s in (-1, 1):
        for a in range(3):                            # mitten-wide keys, a row of small guarded switches, a dial
            for b in range(2):
                tile(bm, top, rect(s * (.36 + a * .105), -.08 + b * .12, .085, .09), 0, .028, .01, (CORAL, GREY, SLATE)[(a + b + kind) % 3])
        for a in range(5):
            tube(bm, top @ Vector((s * (.34 + a * .062), -.19, 0)), top @ Vector((s * (.34 + a * .062), -.20, .035)), .009, CORAL if a == kind else SLATE, 6)
        lathe(bm, top @ Matrix.Translation((s * .42, .165, 0)), [(0, .05), (.012, .05), (.016, .036), (.042, .032)], [SLATE, SLATE, GREY], (None, CORAL), 18)
    if kind == 2:                                     # tractor hands and helm steer with fat levers
        for s in (-1, 1):
            tube(bm, top @ Vector((s * .33, .18, .02)), top @ Vector((s * .33, .16, .14)), .022, DARK, 10)
    back = Matrix.Translation((0, -1.02, .93)) @ Matrix.Rotation(math.radians(66), 4, "X")
    block(bm, (0, .02, -.03), (1.10, .34, .05), SLATE, back, .015)
    for k, x in enumerate((-.28, .28)):
        readout(bm, screen(bm, back, x, .03, .46, .22, CABIN if (k + kind) % 3 else HEARTH), .46, .22, (kind + k + 1) % 3)


seats, DAIS = [], .20                                 # the helm sits a step up, so the pilot sees over the watch rail
ANG = [0, 60, 120, 180, 240, 300]                     # bearings from the bow, clockwise seen from above
ROLES = ["Helm", "TractorPort", "Shields", "Drive", "Signals", "TractorStbd"]
for i, a in enumerate(ANG):
    t = math.radians(a)
    out = Vector((math.sin(t), -math.cos(t), 0))
    m = Matrix.Translation(out * (1.62 if a else 3.10) + Vector((0, -.25, 0 if a else DAIS))) @ Matrix.Rotation(t, 4, "Z")
    bm = bmesh.new()
    chair(bm)
    c = finish(bm, f"Chair_{i + 1:02d}", root)
    c.matrix_basis = m
    bm = bmesh.new()
    console(bm, (2, 2, 1, 0, 1, 2)[i])
    d = finish(bm, f"Console_{ROLES[i]}", root)
    d.matrix_basis = m
    e = empty(f"Seat_{i + 1:02d}", root, m.translation, a, .3)
    seats.append(e)
    collider(f"Collision_Chair_{i + 1:02d}", root, box_points((0, .22, .5), (.80, .76, 1.0), m))
    collider(f"Collision_Console_{i + 1:02d}", root, box_points((0, -.86, .5), (1.36, .66, 1.0), m))
bm = bmesh.new()                                      # hearth light at the ring's centre: a warm hexagonal lantern
c = Matrix.Translation((0, -.25, 0))
lathe(bm, c, [(0, .40), (.06, .38), (.10, .24), (.44, .22), (.48, .30), (.54, .30)], [SLATE, SLATE, GREY, SLATE, CORAL], (None, SLATE), 6)
lathe(bm, c, [(.54, .20), (.60, .24), (.92, .20), (1.0, .08)], [CABIN, CABIN, CABIN], (None, SLATE), 6)
finish(bm, "Hearth", root)
bm = bmesh.new()
dais = [(-.95, -4.62), (.95, -4.62), (1.25, -3.6), (.95, -2.45), (-.95, -2.45), (-1.25, -3.6)]
tile(bm, FLOOR, dais, 0, DAIS - .02, .05, SLATE)
tile(bm, FLOOR, [(x * .93, -3.55 + (y + 3.55) * .92) for x, y in dais], DAIS - .03, DAIS, .02, FROST)
finish(bm, "HelmDais", root)
collider("Collision_HelmDais", root, [Vector((x, y, z)) for x, y in dais for z in (0, DAIS)])
collider("Collision_Hearth", root, box_points((0, -.25, .5), (.7, .7, 1.0)))

# forward watch: the raised step, a leaning rail and the searchlight yoke
bm = bmesh.new()
step = [(-2.5, -7.95), (2.5, -7.95), (2.9, -7.2), (2.1, -5.55), (-2.1, -5.55), (-2.9, -7.2)]
tile(bm, FLOOR, step, 0, .18, .05, SLATE)
cx, cy = 0, -6.75
tile(bm, FLOOR, [(cx + (x - cx) * .94, cy + (y - cy) * .92) for x, y in step], .17, .20, .02, FROST)
for x in (-1.6, 1.6):
    tile(bm, FLOOR, [(x + .42 * p[0], -6.45 + .42 * p[1]) for p in hexagon(1)], .19, .205, .01, CORAL)
    tile(bm, FLOOR, [(x + .34 * p[0], -6.45 + .34 * p[1]) for p in hexagon(1)], .20, .215, .01, GREY)
for a, b in ((-2.05, -.75), (.75, 2.05)):             # rail to lean on at the glass, padded
    for x in (a, b):
        tube(bm, (x, -7.45, .18), (x, -7.45, 1.16), .035, SLATE, 10)
    tube(bm, (a - .1, -7.45, 1.18), (b + .1, -7.45, 1.18), .055, FLEECE, 12)
block(bm, (-2.42, -7.10, .66), (.52, .36, .95), GREY, bevel=.05)      # watch-keeper's column: the only board with every reading
m = Matrix.Translation((-2.42, -7.05, 1.15)) @ Matrix.Rotation(math.radians(35), 4, "X")
block(bm, (0, 0, -.02), (.66, .50, .06), CORAL, m, .02)
readout(bm, screen(bm, m, 0, 0, .52, .36), .52, .36, 2)
finish(bm, "WatchStep", root)
bm = bmesh.new()
lathe(bm, Matrix.Translation((1.6, -7.38, .18)), [(0, .24), (.05, .22), (.08, .10), (.86, .08), (.92, .13), (.98, .13)], [SLATE, SLATE, GREY, SLATE, CORAL], (None, SLATE), 18)
finish(bm, "LampPedestal", root)
yoke = empty("LampYoke", root, (1.6, -7.38, 1.16), size=.1)
bm = bmesh.new()
block(bm, (0, -.02, .06), (.16, .34, .14), FROST, bevel=.03)
lathe(bm, pointing((0, -.16, .08), (0, -1, 0)), [(0, .06), (.05, .09), (.10, .09)], [SLATE, CORAL], (None, CABIN), 18)      # small copy of the lamp it steers
for s in (-1, 1):
    tube(bm, (s * .06, .10, .07), (s * .30, .16, .10), .020, SLATE, 10)
    tube(bm, (s * .30, .18, .02), (s * .30, .14, .20), .032, DARK, 12)
finish(bm, "LampYoke_Handles", yoke)

# aft: rescue board, triage table and lockers
bm = bmesh.new()
m = WALL[-1]
bx = 6.2
block(bm, (bx, .50 * UP, .34), (2.9, .92 * UP, .62), GREY, m, .05)
desk = frame((-(half(.98) - .42), 6.2, 1.02), (0, -1, 0), (-1, 0, .22))
block(bm, (0, 0, 0), (2.9, .62, .06), FROST, desk, .02)
block(bm, (0, -.31, 0), (2.9, .03, .08), CORAL, desk, .01)
for k, x in enumerate((-.95, 0, .95)):
    readout(bm, screen(bm, desk @ Matrix.Translation((0, 0, .03)), x, .03, .72, .34, CABIN if k != 1 else HEARTH), .72, .34, k)
big = m @ Matrix.Translation((bx, 1.86 * UP, .06))     # wall board: who is out there, and how far
sc = screen(bm, big, 0, 0, 2.6, 1.0, HEARTH)
readout(bm, sc, 1.6, 1.0, 2)
for x, y in ((-.31, .12), (.18, .26), (.36, -.18), (-.12, -.33), (.95, .2), (1.05, -.1), (-1.0, .15)):
    flat(bm, sc @ Matrix.Translation((x, y, 0)), [(.035 * p[0], .035 * p[1]) for p in hexagon(1)], .004, SIGNAL if x > -.9 else CABIN)
for k in range(3):                                    # lockers to port: masks, blankets, splints
    y = -5.0 - k * 1.05
    block(bm, (y, .95 * UP, .26), (.98, 1.80 * UP, .46), FROST, WALL[1], .04)
    block(bm, (y - .36, .95 * UP, .50), (.05, .42, .05), SLATE, WALL[1], .015)
    tile(bm, WALL[1], rect(y, 1.62 * UP, .5, .14), .48, .50, .01, CORAL if k == 1 else CABIN)
finish(bm, "RescueStation", root)

stands = [("Stand_01", (-1.6, -6.70, .20), 0, "watch-keeper"), ("Stand_02", (1.6, -6.72, .20), 0, "lamp-keeper"), ("Stand_03", (-3.22, 6.2, 0), -90, "rescue warden")]
for n, at, turn_deg, _ in stands:
    empty(n, root, at, turn_deg, .3)

# door and shutters
doors = []
for s in (-1, 1):
    bm = bmesh.new()
    m = BACK @ Matrix.Translation((s * .40, 1.19, -.12))
    block(bm, (0, 0, 0), (.80, 2.38, .10), GREY, m, .015)
    tile(bm, m, rect(0, -.35, .74, .18), .05, .065, .01, CORAL)
    tile(bm, m, rect(0, .55, .40, .50), .05, .065, .01, SLATE)
    flat(bm, m, rect(0, .55, .32, .42), .067, CABIN)
    doors.append((finish(bm, f"Door_{'Port' if s * BACK.col[0].x > 0 else 'Stbd'}", root), s * BACK.col[0].x))
    collider(f"Collision_{doors[-1][0].name}", doors[-1][0], box_points((0, 0, 0), (.80, 2.38, .12), m))
for d, way in doors:
    animate(d, "Door_Open", "location", [(1, (0, 0, 0)), (24, (way * .78, 0, 0))])
for i in range(4):                                    # armored slats fold down outside the glass
    a, b = V0 + (V1 - V0) * i / 4, V0 + (V1 - V0) * (i + 1) / 4
    hinge = empty(f"VisorShutter_{i + 1}", root, size=.1)
    hinge.matrix_basis = VISOR @ Matrix.Translation((0, b, -.42))
    bm = bmesh.new()
    d = b - a
    for face, mat in ((0, GREY), (1, FROST)):
        q = [(-span(a), -d + .02), (span(a), -d + .02), (span(b), 0), (-span(b), 0)]
        m = Matrix() if not face else Matrix.Rotation(math.pi, 4, "Y") @ Matrix.Translation((0, 0, .02))
        tile(bm, m, q, 0, .03, .02, mat)
    finish(bm, f"VisorShutter_{i + 1}_Slat", hinge)
    shut = hinge.rotation_euler.copy()
    down = hinge.location.copy()                      # open, the slats ride up and stack under the brow, clear of the view
    stack = (VISOR @ Matrix.Translation((0, V1 + .06, -.42))).translation + Vector((0, 0, .07 * (3 - i)))
    raised = (hinge.matrix_basis.to_3x3() @ Matrix.Rotation(math.radians(-51.3 * flipx), 3, "X")).to_euler("XYZ", shut)
    hinge.rotation_euler, hinge.location = raised, stack
    animate(hinge, "Visor_Shutters_Close", "rotation_euler", [(1, raised), (1 + i * 5, raised) if i else (2, raised), (32 + i * 5, shut)])
    animate(hinge, "Visor_Shutters_Close", "location", [(1, stack), (22 + i * 5, down), (32 + i * 5, down)])
animate(yoke, "Lamp_Steer", "rotation_euler", [(1 + 10 * k, (math.radians(4) * math.sin(4 * math.pi * k / 12), 0, math.radians(34) * math.sin(2 * math.pi * k / 12))) for k in range(13)])

# collision
collider("Collision_Floor", root, box_points((0, (FWD + AFT) / 2, -.10), (2 * R, AFT - FWD, .16)))
collider("Collision_Step", root, [Vector((x, y, z)) for x, y in step for z in (0, .20)])
for s in (-1, 1):
    n = "Port" if s > 0 else "Stbd"
    collider(f"Collision_Wall_{n}", root, [Vector((s * (half(z) + o), y, z)) for z in (0, H) for y in (FWD, AFT) for o in (0, .2)])
    collider(f"Collision_Aft_{n}", root, box_points((s * (R + .8) / 2, AFT + .1, H / 2), (R - .8, .2, H)))
rooms.room_colliders("Lobby", root, HALL, 2.6, 3.0, 2.5, door=(1.6, 2.38))
collider("Collision_AftTop", root, box_points((0, AFT + .13, (2.4 + H) / 2), (1.6, .26, H - 2.4)))
collider("Collision_Sill", root, box_points((0, AFT + .13, -.10), (1.8, .30, .16)))
collider("Collision_Window", root, [Vector((s * half(z), FWD + .8 * z - o, z)) for s in (-1, 1) for z in (0, H) for o in (0, .2)])
collider("Collision_WatchRail", root, box_points((0, -7.45, .75), (5.0, .5, 1.15)))
collider("Collision_RescueDesk", root, box_points((-4.05, 6.2, .55), (1.3, 3.0, 1.1)))
collider("Collision_Lockers", root, box_points((4.35, 6.05, 1.0), (.9, 3.2, 2.0)))
unwrap(root)
print("CHECK places: seats", len(seats), "stands", len(stands), "crisis crew 9", "OK" if len(seats) + len(stands) == 9 else "FAIL")
reach = max((Matrix.Translation((0, -.25, 0)) @ (Vector((math.sin(math.radians(a)), -math.cos(math.radians(a)), 0)) * (1.62 + 1.10))).x for a in ANG)
print(f"CHECK walkway beside the ring {half(.9) - reach:.2f} m, behind the watch {5.55 - 4.62:.2f} m of .90 needed")
export("long_winter_bridge.glb", root)
mats = {s.material.name for o in visible_meshes(root) for s in o.material_slots}
print("BUILD OK bridge triangles", triangles(root), "materials", len(mats))

# ---------------------------------------------------------------- renders, with crew standing in for the players
stage = Stage(lens=24)
import hallin
from rooms import crew


def steering():
    spec = hallin.standing()
    for tag in "LR":
        spec["arm_" + tag] = (hallin.side(tag, (.29, -.40, 1.14)), hallin.side(tag, (.7, .4, -.6)), hallin.side(tag, (-.05, -1, .15)), hallin.side(tag, (-1, 0, -.2)))
        spec["curl_" + tag] = 70
    return spec


only()
for x, y, e in ((0, -5.6, 160), (-1.6, -.3, 210), (1.6, -.3, 210), (0, 5.9, 230), (-3.0, 2, 60), (3.0, 2, 60)):
    stage.point((x, y, 2.85), e, (1, .76, .54), .8)
stage.point((0, -.25, 1.25), 25, (1, .55, .25), .2)
people = {i: crew(s.location, ANG[i], hallin.seated()) for i, s in enumerate(seats) if i in (0, 1, 3, 4)}
people["watch"] = crew(stands[0][1], 0, hallin.standing(0, 8))
people["lamp"] = crew(stands[1][1], 0, steering())
people["warden"] = crew(stands[2][1], -90, hallin.standing(0, -10))
stage.light((.5, -1, .35), (-.4, -1, .2), (0, 1, .4))
stage.key.data.energy, stage.rim.data.energy, stage.fill.data.energy = .5, .2, .1
stage.cam.data.clip_start = .03
if wanted("12_bridge_wide"):
    stage.look_from((2.9, 8.2, 2.55), (-.7, -4.2, .95), 19)
    stage.shoot("12_bridge_wide")
if wanted("13_bridge_station"):
    s = seats[1]
    stage.look_from(s.matrix_world @ Vector((-1.75, -1.0, 1.55)), s.matrix_world @ Vector((.1, .02, .95)), 32)
    stage.shoot("13_bridge_station")
if wanted("14_bridge_view"):
    for ob in people["watch"]:
        ob.hide_render = True
    ship = bring_in("short_thaw.glb")                 # something worth looking at outside
    ship.location, ship.rotation_euler = (4.6, -31, 1.2), (0, 0, math.radians(-28))
    haven = bring_in("near_shelter.glb")              # and home ahead
    haven.location, haven.rotation_euler = (-95, -560, 30), (0, 0, math.radians(-14))
    stage.key.data.energy = 3.0
    stage.light((-.5, 1, .55), (.6, .8, .2), (0, 1, .4))
    stage.look_from((-1.0, -5.7, 2.02), (.35, -12, 1.95), 17)
    stage.shoot("14_bridge_view")
    for ob in [ship, *ship.children_recursive, haven, *haven.children_recursive]:
        bpy.data.objects.remove(ob)
for group in people.values():
    for ob in group:
        bpy.data.objects.remove(ob)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "long_winter_bridge.blend"))
print("BUILD OK done")
