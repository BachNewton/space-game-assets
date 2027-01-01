"""The room where the counselor of the Common Resolve sees people, beside the medical bay, with its own door on the cross street.

It is part of common_resolve_medical_bay.glb: build_medical_bay.py imports this script, which builds the room into a file of its own, and then takes
that file in with add_to(). To see the room alone, as common_resolve_counsel.glb in ROOMS_OUT:
    python tools/run_blender.py --shape common-resolve/build_counsel.py

Axes as in the ship: bow -Y, port +X, up +Z, with the origin on the floor in the middle.
Both guests look past the counselor to the plants, have the cloths and the lamp between them, and walk to the door without passing anybody.
Door_34 of common_resolve_hallways.glb closes the opening in the +Y wall. The only clock hangs where the counselor alone can read it:
Clock_Hour and Clock_Minute turn round their own axis. Each plant is a part of its own, Plant_<kind>_<nn>, and can be exchanged.
Nothing in here says who has been here, or why.
"""
import math
import os
import random
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "tools")]

import bmesh  # noqa: E402
import bpy  # noqa: E402
import numpy as np  # noqa: E402

import build_officer_quarters as home  # noqa: E402
import interior_kit as kit  # noqa: E402
import room_lamps  # noqa: E402
import solid_room  # noqa: E402
from interior_kit import T3, Matrix, Vector, X, Y, Z, block, empty, facing, finish, flat_at, loft, pivot, revolve, rounded, smooth, sweep  # noqa: E402

SHIP_AT = Vector((20.10, -67.95, -1.0))
PATH = os.path.join(os.environ.get("ROOMS_OUT", HERE) if __name__ == "__main__" else tempfile.gettempdir(), "common_resolve_counsel.glb")
A, B, H = 2.15, 2.25, 2.60
RX = lambda a: Matrix.Rotation(math.radians(a), 4, "X")     # noqa: E731
home.begin("CommonResolveCounsel")
root, lamps, WOOD, LEATHER = home.root, home.lamps, home.WOOD, home.LEATHER
RUBBED = kit.add(kit.material("Rubbed leather", (.070, .044, .030), 0, .36))          # where hands have rested for years
WATER = kit.add(kit.material("Still water", (.10, .14, .15), 0, .03, alpha=.35))
m_ = kit.material("Carpet", (.034, .046, .066), 0, .95)
home.materials.dress(m_, "cloth", (.034, .046, .066), .95, 0, 1.4)
kit.INLAY, kit.PANEL = kit.add(m_), WOOD
calm = [(a, z, {"GUIDE": "DARK", "SIGNAL": "SHADE"}.get(m, m)) for a, z, m in kit.profile(H, "PANEL")]      # no lines of blue light in here
S = home.Bent([(A, B), (A, -B), (-A, -B), (-A, B)], 0, H, calm, [dict(at=(0, B), w=1.30, z0=0, z1=2.25)], convex=.20, runner=False, seams=1.075, parts=((-A, A, -B, B),))
S.build("Room")
S.collide("Room")


# ================================================================ the chairs
def sat_in(b, m, w, l, h, mat, seed, deep, pinch=.035):
    """A cushion that has taken the shape of the people who sat in it: a hollow, and creases that run out from it."""
    old = set(b.verts)
    kit.cushion(b, m, w, l, h, mat, pinch, seed, 44, 42, .30, kit.DARK)
    up, back = m.to_3x3() @ Z, m.inverted()
    for v in b.verts:
        if v not in old:
            q = back @ v.co
            r, a = math.hypot(q.x / (w * .36), q.y / (l * .36)), math.atan2(q.y, q.x)
            if q.z > h / 2:
                v.co -= up * deep * (math.exp(-r * r * 1.3) + .17 * math.sin(a * 7 + seed + 2.5 * math.sin(a * 2)) * math.exp(-((r - .95) / .42) ** 2))


def armchair(b, old=False):
    """A deep chair for a long talk, fixed to the deck. The sitter looks along -Y. old: the one that has been here longest."""
    revolve(b, [(.300, 0), (.300, .016), (.290, .026), (.270, .030), (.110, .046), (.085, .070), (.085, .200), (.150, .225), (.150, .240), (0, .240)], [kit.DARK] * 4 + [kit.SHADE] * 5, T3(0, .02), 64, closed=False)
    for k in range(6):
        kit.fastener(b, T3(.262 * math.cos(math.tau * k / 6), .02 + .262 * math.sin(math.tau * k / 6), .0300), .011)
    rounded(b, T3(0, .02, .270), (.66, .66, .070), WOOD, .028, 5)
    sat_in(b, T3(0, -.035, .300), .56, .62, .165, LEATHER, 3 if old else 8, .034 if old else .020)
    back = Matrix.Translation((0, .300, .36)) @ RX(-15)
    rows = []                                    # the shell: one bent piece of wood that narrows to the top
    for z in (-.055, -.050, -.035, 0, .10, .20, .30, .40, .50, .58, .64, .675, .690, .694):
        t = (z + .055) / .749
        edge = min(1, max(0, (z + .055) / .03), max(0, (.694 - z) / .05)) ** .5
        w, thick = .340 - .075 * t ** 2.2 - .020 * (1 - edge), .010 + .018 * edge
        bow = [(w * x, .088 - .050 * abs(x) ** 2.4) for x in np.linspace(-1, 1, 25)]
        rows.append([back @ Vector((x, y + thick, z)) for x, y in bow] + [back @ Vector((x, y - thick, z)) for x, y in bow[::-1]])
    loft(b, rows, WOOD)
    hind = [back @ Vector((0, .1185, z)) for z in np.linspace(.03, .60, 12)]           # its back is covered too, in two halves that meet in a seam
    for s in (1, -1):
        kit.cushion(b, back @ T3(s * .128, .098, .315) @ kit.RZ(-s * 9) @ RX(-90), .246, .58, .034, LEATHER, .03, 11 + s, 16, 28, .22, kit.DARK)
    sweep(b, hind, .0045, kit.DARK, 8)
    sat_in(b, back @ T3(0, .050, .30) @ RX(90), .58, .60, .150, LEATHER, 5, .020 if old else .012)
    for s in (1, -1):                            # the headrest slides on two bronze posts that come out of the shell
        sweep(b, smooth([back @ Vector((s * .105, *q)) for q in ((.085, .640), (.085, .715), (.060, .775), (.010, .790))], 6), .0075, kit.BRONZE, 14)
        revolve(b, [(.0075, .690), (.015, .690), (.015, .702), (.0075, .705)], kit.DARK, back @ T3(s * .105, .085), 20, closed=False)
    kit.cushion(b, back @ T3(0, .030, .775) @ RX(90), .44, .19, .105, LEATHER, .035, 7, 24, 16, .30, kit.DARK)
    for s in (1, -1):
        rows = smooth([Vector(q) for q in ((s * .335, .33, .30), (s * .345, .34, .50), (s * .350, .28, .600), (s * .350, .10, .612), (s * .350, -.18, .600), (s * .345, -.300, .560), (s * .335, -.310, .40), (s * .330, -.270, .285))], 5)
        sweep(b, rows, .030, WOOD, 18)
        rounded(b, T3(s * .350, .125, .632), (.110, .290, .046), LEATHER, .021, 6)
        rounded(b, T3(s * .350, -.125, .630), (.108, .205, .045), RUBBED, .021, 6)
    if old:                                      # mended once, with care
        q = T3(.350, .165, .6552)
        rounded(b, q, (.082, .110, .0030), RUBBED, .0014, 2)
        for k in range(9):
            for s in (1, -1):
                rounded(b, q @ T3(s * .036, (k - 4) * .0115, .0017), (.0085, .0022, .0016), kit.PALE, .0006, 1)


def sit(name, x, y, a, chair):
    """a: where the sitter looks, in degrees from +X."""
    hold = T3(x, y) @ kit.RZ(a + 90)
    kit.place("Chair_" + name, chair, hold)
    block("Collision_Chair_" + name, hold @ T3(0, .05, .30), (.80, .80, .60))
    block("Collision_Chair_" + name + "_Back", hold @ T3(0, .42, .70), (.70, .20, .80))
    empty("Seat_" + name, (x, y, 0), (math.cos(math.radians(a)), math.sin(math.radians(a)), 0))


sit("Counselor", -1.08, .05, -24, kit.again("Armchair_Old", lambda b: armchair(b, True)))
sit("Guest_01", 1.27, -.60, -162, kit.again("Armchair", armchair))
sit("Guest_02", 1.18, .90, -140, kit.again("Armchair", armchair))


# ================================================================ between them
def low_table(b, c, r, h, foot):
    revolve(b, [(foot, 0), (foot, .016), (foot - .010, .024), (.045, .034), (.032, .060), (.032, h - .070), (.110, h - .048), (.110, h - .040), (0, h - .040)], [kit.DARK] * 3 + [kit.BRONZE] * 5, c, 56, closed=False)
    revolve(b, [(r - .038, h - .040), (r - .008, h - .032), (r, h - .020), (r, h - .004), (r - .008, h), (r - .020, h), (r - .024, h - .006), (0, h - .006)], [WOOD] * 7, c, 72, closed=False)


b = bmesh.new()                                  # water and plain cups, in a tray that holds them when the ship rolls
c, h = T3(.02, -.72), .440
low_table(b, c, .330, h, .170)
tray = c @ T3(0, 0, h - .006)
revolve(b, [(0, .0004), (.190, .0004), (.196, .004), (.199, .020), (.196, .021), (.191, .007), (0, .006)], kit.SHADE, tray, 64, closed=False)
q = tray @ T3(-.050, -.055, .006)
revolve(b, [(0, .0005), (.050, .0005), (.056, .006), (.058, .060), (.052, .120), (.031, .165), (.029, .195), (.038, .222), (.0365, .223), (.0268, .195), (.0285, .165), (.049, .120), (.055, .060), (.052, .010), (0, .008)], kit.GLASS, q, 48, closed=False)
revolve(b, [(0, .0085), (.0505, .0105), (.0535, .060), (.0485, .116), (0, .116)], WATER, q, 48, closed=False)
for x, y in ((.085, -.020), (.030, .100), (-.085, .085)):
    revolve(b, [(0, .0005), (.026, .0005), (.030, .004), (.036, .078), (.0350, .080), (.0330, .078), (.027, .010), (0, .009)], kit.PEARL, tray @ T3(x, y, .006), 40, closed=False)
finish(b, "Table")
block("Collision_Table", c @ T3(0, 0, .22), (.66, .66, .44))

b = bmesh.new()                                  # within reach of both guests: cloths for whoever needs one, and a lamp
c, h = T3(1.52, .17), .520
low_table(b, c, .205, h, .140)
m = c @ T3(-.070, -.040, h - .006) @ kit.RZ(12)
rounded(b, m @ T3(0, 0, .038), (.118, .205, .075), kit.BLUE, .012, 4)
rounded(b, m @ T3(0, 0, .0758), (.040, .130, .003), kit.DARK, .0012, 2)
for s, lean_ in ((1, .020), (-1, -.014)):        # the next cloth stands up out of the slot
    rows = []
    for t in np.linspace(0, 1, 9):
        rows.append([m @ Vector((lean_ * t * t + .011 * math.sin(v * 9 + s) * t, .052 * v * (1 - .30 * t) + .004 * s, .074 + .078 * t * (1 - .30 * abs(v) ** 1.6) - .012 * t * t)) for v in np.linspace(-1, 1, 17)])
    kit.cloth(b, [[tuple(p) for p in r] for r in rows], .0009, kit.PEARL)
m = c @ T3(.085, .070, h - .006)
revolve(b, [(.048, .0005), (.048, .008), (.040, .013), (.008, .018), (.008, .150), (0, .150)], kit.BRONZE, m, 40, closed=False)
revolve(b, [(.060, .135), (.050, .290), (.0485, .290), (.0585, .135)], kit.LIT, m, 48)
for z, r in ((.133, .0605), (.291, .0502)):
    revolve(b, [(r - .003, z - .003), (r + .0015, z - .003), (r + .0015, z + .004), (r - .003, z + .004)], kit.BRONZE, m, 48)
for k in range(3):
    a = math.tau * k / 3
    sweep(b, [m @ Vector((.005 * math.cos(a), .005 * math.sin(a), .148)), m @ Vector((.059 * math.cos(a), .059 * math.sin(a), .136))], .0016, kit.BRONZE, 8)
finish(b, "SideTable")
block("Collision_SideTable", c @ T3(0, 0, .30), (.40, .40, .60))

# ================================================================ instead of a window: a bed of plants that somebody takes care of
b = bmesh.new()
N = S.at(0, -B)
w, d = 2.90, .46
BED = .600
for s in (1, -1):
    rounded(b, N @ T3(s * (w / 2 - .03), -d / 2, 1.30), (.060, d, 1.76), WOOD, .014, 4)
rounded(b, N @ T3(0, -d / 2, 2.15), (w, d, .11), WOOD, .016, 4)
rounded(b, N @ T3(0, -d / 2 + .020, .045), (w - .06, d - .06, .09), kit.DARK, .008, 3)
for k in range(4):                               # the trough, in four lengths of dark metal
    u = (k - 1.5) * (w - .02) / 4
    rounded(b, N @ T3(u, -d / 2 + .004, .330), ((w - .02) / 4 - .006, d - .012, .49), kit.BLUE, .016, 4)
    kit.vent(b, flat_at(N @ facing((u - .20, -d + .0095, .150), -Y)), .40, .050, 3)
sweep(b, smooth([N @ Vector(q) for q in ((-w / 2 + .07, -d - .004, .600), (-w / 2 + .09, -d - .012, .618), (w / 2 - .09, -d - .012, .618), (w / 2 - .07, -d - .004, .600))], 4), .016, kit.BRONZE, 14)
for y in (-d + .016, -.050):
    rounded(b, N @ T3(0, y, .615), (w - .125, .024, .050), kit.DARK, .006, 3)
rounded(b, N @ T3(0, -.040, 1.36), (w - .12, .030, 1.46), kit.GREY, .004)
rounded(b, N @ T3(0, -d + .070, 2.088), (w - .24, .050, .018), kit.LIT, .006)
e = [tuple((N @ Vector((x, y, 0))).xy) for x, y in ((-w / 2 + .06, -d + .026), (w / 2 - .06, -d + .026), (w / 2 - .06, -.055), (-w / 2 + .06, -.055))]
kit.sheet(b, e, BED, kit.SOIL)
rng = random.Random(4)
kit.pebbles(b, [(*(N @ Vector((rng.uniform(-w / 2 + .08, w / 2 - .08), rng.uniform(-d + .045, -.075), 0))).xy, BED + .004) for _ in range(330)], rng, .013)
for k in range(5):                               # wires for what wants to climb
    x = -1.10 + .55 * k
    sweep(b, [N @ Vector((x, -.064, .62)), N @ Vector((x, -.064, 2.08))], .0016, kit.BRONZE, 6)
lean = lambda q: N @ Vector((max(-w / 2 + .075, min(w / 2 - .075, q.x)), min(max(q.y, -.62), -.070), q.z))     # noqa: E731  leaves stay in the frame
finish(b, "Planter")                    # what holds the plants. Each plant is a part of its own, its origin where it leaves the soil



def stubs(p):                                    # cut back a week ago, and already two new leaves
    for q in range(9):
        a, r_ = q * 2.4, .012 + .0045 * q
        s_ = Vector((.06 + r_ * math.cos(a), -.20 + r_ * math.sin(a), BED - .004))
        sweep(p, [N @ s_, N @ (s_ + Vector((.25 * r_ * math.cos(a), .25 * r_ * math.sin(a), young.uniform(.060, .130))))], .0052, kit.LEAF, 8)


young = random.Random(9)
grown = [("pothos", -1.17, -.20, 1.95, False), ("lily", -.83, -.28, .78, True), ("aspidistra", -.38, -.17, 1.20, False), ("pothos", .52, -.19, 1.62, True), ("aspidistra", .92, -.30, .62, False), ("aspidistra", 1.22, -.17, 1.45, False)]
for kind, x, y, k, broad in grown:
    home.grow(kind, Vector((x, y, BED - .004)), broad, rng, k, lean)
b = bmesh.new()                                  # labels, a pot, and what is needed to care for them


def label(b, x, y, turn, lines):
    """A small stake with a few words in the counselor's own hand, too small to read."""
    q = N @ T3(x, y, BED) @ kit.RZ(turn) @ RX(74)
    rounded(b, q @ T3(0, .018, 0), (.007, .075, .0022), kit.PALE, .0008, 1)
    rounded(b, q @ T3(0, .072, 0), (.066, .040, .0026), kit.PEARL, .0010, 2)
    for k in range(lines):
        long_ = rng.uniform(.030, .050)
        pts = [q @ Vector((-.027 + long_ * t, .080 - .012 * k + .0024 * math.sin(t * 34 + k) * math.sin(t * 11 + 1), .0018)) for t in np.linspace(0, 1, 40)]
        sweep(b, pts, .0006, kit.BLUE, 4)


for x, y, turn, n in ((-1.02, -.395, 8, 2), (-.60, -.385, -12, 2), (.02, -.390, 5, 1), (.70, -.395, -6, 2), (1.10, -.390, 10, 2)):
    label(b, x, y, turn, n)
home.grow("violet", Vector((.06, -.20, BED + .01)), False, young, .30, lean, stubs)
c = N @ T3(.335, -.335, BED + .004)               # a cutting in its first pot, pressed into the bed
revolve(b, [(.040, -.012), (.058, .088), (.064, .088), (.065, .112), (.058, .113), (.054, .096), (0, .094)], [kit.UMBER] * 5 + [kit.SOIL], c, 40, closed=False)
home.grow("violet", Vector((.335, -.335, BED + .094)), True, young, .42, lean)
m = N @ T3(w / 2 - .0605, -.235, 1.16) @ facing((0, 0, 0), -X)          # shears and a cloth on the side of the frame, held by clips
rounded(b, m @ T3(0, .050, .004), (.085, .020, .010), kit.DARK, .003, 2)
for s in (1, -1):
    sweep(b, smooth([m @ Vector(q) for q in ((s * .004, .045, .014), (s * .008, .010, .015), (s * .026, -.030, .015), (s * .030, -.085, .015), (s * .016, -.112, .015), (s * .006, -.085, .015), (s * .003, -.020, .015))], 5), .0042, kit.RED if s > 0 else kit.RED, 10)
    loft(b, [[m @ Vector((s * .002 + x_, y_, z_)) for x_, z_ in ((-w_, .012), (w_, .012), (w_, .0165), (-w_, .0165))] for y_, w_ in ((.030, .008), (.085, .0075), (.140, .0010))], kit.SHADE)
c = N @ T3(-.06, -d + .070, .640)                 # the watering can stands in a ring on the edge
revolve(b, [(0, .001), (.062, .001), (.066, .006), (.066, .120), (.060, .134), (.030, .140), (.028, .136), (.056, .128), (.060, .010), (0, .008)], kit.BRONZE, c, 48, closed=False)
revolve(b, [(.0665, .040), (.0740, .040), (.0740, .052), (.0665, .052)], kit.DARK, c, 48)
sweep(b, smooth([c @ Vector(q) for q in ((.062, 0, .030), (.110, 0, .060), (.160, 0, .130), (.205, 0, .165))], 6), .0085, kit.BRONZE, 14)
sweep(b, smooth([c @ Vector(q) for q in ((-.064, 0, .030), (-.110, 0, .050), (-.115, 0, .130), (-.055, 0, .175), (.020, 0, .165), (.030, 0, .139))], 6), .0055, kit.BRONZE, 12)
finish(b, "Planter_Tools")
block("Collision_Plants", N @ T3(0, -d / 2, 1.1), (w, d + .03, 2.2))

# ================================================================ what people have left here, each thing with its own place
b = bmesh.new()
G = S.at(-A, -.35)
span = ((-1.35, -.46), (-.44, .44), (.46, 1.35))
cells = [(*u, .09, .52, "wood") for u in span] + [(*u, .54, .98, "open") for u in span] + [(*u, 1.00, 1.44, "open") for u in span]
home.unit(b, G, 2.72, 1.46, .30, cells, name="Shelf", back=WOOD)


def left(u, z, kind, k=1.0, forth=.10, turn=0):
    m = home.inside(G, u, z) @ T3(0, 0, forth) @ Matrix.Rotation(math.radians(turn), 4, "Y") @ Matrix.Diagonal((k, k, k, 1))
    up = m @ facing((0, 0, 0), Y, Z)
    if kind == "bird":                           # carved with a knife, from one piece
        body = [(-.105, .0035, .062), (-.080, .010, .061), (-.045, .024, .055), (-.005, .034, .052), (.030, .032, .060), (.052, .022, .080), (.066, .0205, .098), (.082, .017, .103), (.094, .006, .100), (.114, .0010, .096)]
        loft(b, [[up @ Vector((x, r * math.cos(a) * .92, z + r * math.sin(a))) for a in np.linspace(0, math.tau, 14, endpoint=False)] for x, r, z in body], RUBBED)
        for s in (1, -1):
            loft(b, [[up @ Vector((x, s * y, z)) for y, z in ((.0325 * q, .066 + .008 * q), (.0355 * q + .002, .058), (.030 * q, .046), (.020 * q, .055))] for x, q in ((.025, .55), (.0, 1.03), (-.035, .92), (-.072, .48))], LEATHER)
        sweep(b, [up @ Vector((0, 0, .004)), up @ Vector((0, 0, .030))], .0035, kit.DARK, 8)
        rounded(b, up @ T3(0, 0, .005), (.090, .058, .010), WOOD, .003, 2)
    elif kind == "hat":                          # knitted, with one row in the wrong color
        rows = []
        for j in range(25):
            t = j / 24
            r0, z = (.088 + .006 * math.sin(j * 1.57) if t < .28 else .086 * max(0, 1 - ((t - .28) / .72) ** 2.6) ** .5 + .002), .098 * t ** .85
            rows.append([up @ Vector(((r0 + .0022 * math.cos(a * 36 + (j % 2) * math.pi)) * math.cos(a), (r0 + .0022 * math.cos(a * 36 + (j % 2) * math.pi)) * .86 * math.sin(a), .002 + z)) for a in np.linspace(0, math.tau, 144, endpoint=False)])
        loft(b, rows, lambda i, k_: kit.RED if i == 11 else kit.CLOTH if i < 7 or i % 6 < 3 else kit.SOFT)
    elif kind == "mug":                          # broken once, and put together again with bronze
        home.cup(b, up, kit.PALE, False)
        for a0, rise in ((-.5, 1), (.9, -1), (2.3, 1)):
            sweep(b, smooth([up @ Vector(((.0385 + .0004 if z_ > .03 else .0385) * math.cos(a0 + rise * t), .0385 * math.sin(a0 + rise * t), z_)) for t, z_ in ((0, .081), (.12, .066), (.05, .050), (.28, .034))], 4), .0017, kit.BRONZE, 6)
    elif kind == "key":                          # the key of a house, on a nail
        rounded(b, up @ T3(0, 0, .085), (.120, .020, .170), LEATHER, .006, 3)
        q = up @ facing((0, -.010, .085), -Y)
        revolve(b, [(.0030, 0), (.0030, .016), (.0060, .0175), (0, .020)], kit.DARK, q @ T3(0, .050), 14, closed=False)
        ring_ = [q @ Vector((.018 * math.cos(a), .030 + .018 * math.sin(a), .008)) for a in np.linspace(0, math.tau, 28, endpoint=False)]
        sweep(b, ring_ + ring_[:1], .0032, kit.BRONZE, 10, cap=False)
        sweep(b, [q @ Vector((0, .012, .008)), q @ Vector((0, -.062, .008))], .0034, kit.BRONZE, 10)
        for y in (-.056, -.042):
            rounded(b, q @ T3(.0105, y, .008), (.018, .008, .0045), kit.BRONZE, .001, 1)
    elif kind == "crane":                        # folded from a page with nothing on it
        P = {k_: up @ Vector(v) for k_, v in dict(n=(.085, 0, .105), h=(.110, 0, .080), t=(-.100, 0, .110), f=(.022, 0, .040), a=(-.022, 0, .040), l=(0, .018, .012), r=(0, -.018, .012), u=(0, 0, .055), wl=(-.006, .105, .088), wr=(-.006, -.105, .078)).items()}
        for tri in ("flu", "fur", "alr", "flr", "aul", "aru", "fnl", "frn", "atr", "alt", "nhl", "nrh"):
            q = [P[x_] for x_ in tri]
            n_ = (q[1] - q[0]).cross(q[2] - q[0]).normalized() * .0005
            loft(b, [[p_ - n_ for p_ in q], [p_ + n_ for p_ in q]], kit.PEARL)
        for wing in ("wl", "wr"):
            q = [P["f"], P["u"], P["a"], P[wing]]
            n_ = Z * .0005
            loft(b, [[p_ - n_ for p_ in q], [p_ + n_ for p_ in q]], kit.PEARL)
    elif kind == "ball":                         # patched leather, older than the ship
        for s in range(3):
            geo = bmesh.ops.create_uvsphere(b, u_segments=40, v_segments=24, radius=.068, matrix=up @ T3(0, 0, .072) @ kit.RZ(20) @ RX(25)) if s == 0 else None
            if geo:
                kit.paint(geo, RUBBED)
            big = [up @ T3(0, 0, .072) @ kit.RZ(20) @ RX(25) @ (Matrix.Rotation(math.radians(90), 4, "XYZ"[s]) @ Vector((.0685 * math.cos(a), .0685 * math.sin(a), 0))) for a in np.linspace(0, math.tau, 48, endpoint=False)]
            sweep(b, big + big[:1], .0018, kit.DARK, 6, cap=False)
        revolve(b, [(.030, 0), (.040, 0), (.040, .016), (.034, .016)], WOOD, up, 32)
    else:
        home.keepsake(b, m, kind)


for u, z, kind, *how in ((-1.16, .54, "stone", 1.35), (-.70, .54, "hat", 1.15), (-.25, .54, "box", 1.25), (.20, .54, "ball", 1.15), (.68, .54, "ore", 1.15), (1.10, .54, "sand", 1.20),
                         (-1.17, 1.00, "key", 1.15), (-.72, 1.00, "mug", 1.25), (-.20, 1.00, "flute", 1.10, .05), (.26, 1.00, "crane", 1.15, .11, 30), (.72, 1.00, "bird", 1.25, .11, -20), (1.14, 1.00, "compass", 1.10)):
    left(u, z, kind, *how)
for u in span:
    home.bar(b, G, *u, .600, .30)
    home.bar(b, G, *u, 1.060, .30)
home.books(b, G @ facing((-.62, -.05, 1.505), -Y), 1.10, 77, .17, (.18, .25))
sweep(b, smooth([G @ Vector(q) for q in ((-1.30, -.27, 1.50), (-1.29, -.27, 1.56), (-1.22, -.27, 1.575), (1.22, -.27, 1.575), (1.29, -.27, 1.56), (1.30, -.27, 1.50))], 4), .006, kit.BRONZE, 12)
finish(b, "Shelf")

# ================================================================ the counselor's own corner: a narrow desk, its stool, and a woven piece from home
b = bmesh.new()
D = S.at(-A, 1.61)
turn = 1 if (D @ Vector((1, 0, 0))).y > D.translation.y else -1          # +1: the local X of this wall runs to the door
rounded(b, D @ T3(0, -.215, .740), (1.02, .43, .036), WOOD, .014, 4)
rounded(b, D @ T3(turn * .27, -.19, .56), (.44, .36, .32), WOOD, .012, 3)
for k in range(2):
    home.front(b, D @ facing((turn * .27, -.372, .485 + .155 * k), -Y), .43, .150, "wood")
rounded(b, D @ T3(-turn * .47, -.20, .36), (.040, .36, .72), WOOD, .012, 3)
top = D @ T3(0, 0, .758)
m = top @ T3(-turn * .14, -.245) @ kit.RZ(7)    # the notebook is closed, and a strap holds it
rounded(b, m @ T3(0, 0, .0120), (.156, .214, .0200), kit.PEARL, .002, 2)
for z in (.0015, .0232):
    rounded(b, m @ T3(0, 0, z), (.166, .224, .0030), LEATHER, .0014, 2)
rounded(b, m @ T3(-.084, 0, .0124), (.004, .224, .0248), LEATHER, .0018, 2)
rounded(b, m @ T3(.052, 0, .0125), (.009, .2275, .0285), kit.DARK, .0016, 2)
sweep(b, [m @ Vector((.104, -.070, .0052)), m @ Vector((.107, .070, .0052))], .0048, kit.BRONZE, 12)
q = top @ T3(turn * .15, -.125) @ facing((0, 0, .145), (0, -1, .28))       # its screen is dark
rounded(b, q, (.34, .22, .012), kit.DARK, .005, 3)
kit.framed(b, flat_at(q @ T3(-.158, -.098, .0062)), .316, .196, r=.012, rim=.005, high=.003, fill=kit.TINT, bend=1, mat=kit.SHADE)
sweep(b, smooth([top @ Vector((turn * .15, *q_)) for q_ in ((-.085, .002), (-.080, .050), (-.100, .100), (-.112, .135))], 4), .010, kit.SHADE, 12)
rounded(b, top @ T3(turn * .15, -.095, .004), (.15, .11, .008), kit.SHADE, .003, 2)
m = top @ T3(-turn * .41, -.110)                 # a small lamp on a bent arm
revolve(b, [(.052, .0005), (.052, .010), (.044, .015), (.009, .018), (.009, .030), (0, .030)], kit.BRONZE, m, 36, closed=False)
sweep(b, smooth([m @ Vector(q_) for q_ in ((0, 0, .020), (0, .010, .160), (turn * .010, .005, .270), (turn * .060, -.040, .335), (turn * .115, -.085, .325))], 6), .0055, kit.BRONZE, 12)
q = m @ T3(turn * .125, -.093, .318) @ Matrix.Rotation(math.radians(-turn * 16), 4, "Y")
revolve(b, [(.012, .020), (.030, .012), (.056, -.034), (.0545, -.035), (.029, .008), (0, .010)], kit.BLUE, q, 40, closed=False)
revolve(b, [(0, .002), (.026, .002), (.028, -.006), (0, -.012)][::-1], kit.LIT, q, 32, closed=False)
finish(b, "Desk")
block("Collision_Desk", D @ T3(0, -.215, .40), (1.02, .43, .80))
b = bmesh.new()
c = T3(-1.42, 1.42)
revolve(b, [(.175, 0), (.175, .014), (.165, .022), (.040, .034), (.028, .055), (.028, .395), (.120, .410), (.120, .420), (0, .420)], [kit.DARK] * 3 + [kit.BRONZE] * 5, c, 48, closed=False)
revolve(b, [(0, .4205), (.155, .4205), (.172, .432), (.175, .450), (.166, .466), (.120, .474), (0, .470)], LEATHER, c, 56, closed=False)
finish(b, "Stool")
block("Collision_Stool", c @ T3(0, 0, .235), (.34, .34, .47))

b = bmesh.new()                                  # the weaving: bands of land, water and sky, thinner where it has been folded for years
W = D @ facing((0, 0, 1.545), -Y)
w, h, N_ = .86, .96, 72
yarn = lambda u, v: (LEATHER, RUBBED, kit.UMBER, kit.CLOTH, kit.BLANKET, kit.PALE, kit.GREY)[     # noqa: E731
    0 if v < .07 or v > .955 else 2 if v < .24 + .06 * abs(2 * ((u * 3) % 1) - 1) else 1 if v < .33 + .10 * abs(2 * ((u * 1.5 + .3) % 1) - 1) else 4 if v < .47 else 3 if v < .58 + .03 * round(3 * math.sin(u * 5)) / 3 else 6 if v < .70 else 5 if v < .80 + .09 * abs(2 * ((u * 1.0 + .1) % 1) - 1) else 3]
us = np.linspace(0, 1, 61)
rounded(b, W @ T3(0, 0, .0085), (w - .030, h - .030, .005), kit.DARK, .001, 1)
for j in range(N_):
    v, tall = (j + .5) / N_, h / N_
    loops = []
    for i, u in enumerate(us):
        lift = .0155 + .0016 * math.cos(math.pi * (i + j)) + .0020 * math.sin(u * 4 + v * 3) - .0022 * math.exp(-((v - .5) / .012) ** 2)
        x, y = (u - .5) * (w + .006 * math.sin(v * 21) + .004 * math.sin(j * 2.3)), (v - .5) * h + .002 * math.sin(u * 7 + v * 2)
        loops.append([W @ Vector((x, y + dy * tall, lift + dz)) for dy, dz in ((-.56, -.0030), (-.30, 0), (.30, 0), (.56, -.0030))])
    loft(b, loops, lambda i, k, v=v: yarn(us[min(i, 59)], v), closed=False, cap=False)
for k in range(44):                              # its fringe; some threads have gone
    if k in (6, 7, 19, 30, 31, 32):
        continue
    x = (k / 43 - .5) * (w - .02)
    sweep(b, smooth([W @ Vector(q_) for q_ in ((x, -h / 2 + .008, .013), (x + .002 * math.sin(k), -h / 2 - .022, .012), (x + .005 * math.sin(k * 1.7), -h / 2 - rng.uniform(.040, .058), .009))], 3), .0020, kit.PALE if k % 3 else LEATHER, 6)
sweep(b, [W @ Vector((-w / 2 - .045, h / 2 + .004, .020)), W @ Vector((w / 2 + .045, h / 2 + .004, .020))], .0095, WOOD, 14)
for s in (1, -1):
    revolve(b, [(0, 0), (.016, 0), (.016, .005), (.006, .008), (.006, .012), (0, .012)], kit.BRONZE, W @ T3(s * (w / 2 + .020), h / 2 + .004), 20, closed=False)
    rounded(b, W @ T3(s * (w / 2 - .010), -h / 2 + .014, .0145), (.030, .012, .016), kit.BRONZE, .003, 2)          # and it stays flat when the ship has no weight
finish(b, "Weaving")

clock = S.at(A, .17) @ facing((0, 0, 1.72), -Y)   # the one clock, behind both guests
dial = pivot("Clock", clock.translation, rot=clock.to_euler())
b = bmesh.new()
revolve(b, [(.118, 0), (.118, .022), (.112, .028), (.104, .028), (.100, .020), (0, .020)], [WOOD] * 4 + [kit.PEARL], Matrix(), 56, closed=False)
for k in range(12):
    rounded(b, T3(0, 0, .0215) @ kit.RZ(30 * k) @ T3(0, .088), (.003, .012, .002), kit.DARK, .0006, 1)
finish(b, "Clock_Dial", dial)
for name, l, t, z, turned in (("Hour", .060, .0070, .0235, 305), ("Minute", .085, .0045, .0262, 60)):       # without a turn of its own, a hand points up. It turns round its own Z, clockwise is negative
    b = bmesh.new()
    rounded(b, T3(0, l / 2 - .008, z), (t, l + .016, .002), kit.DARK, .0008, 1)
    revolve(b, [(0, z - .001), (.0085, z - .001), (.0085, z + .0011), (0, z + .0011)][::-1], kit.DARK, Matrix(), 20, closed=False)
    hand = pivot("Clock_" + name, (0, 0, 0), dial, (0, 0, math.radians(-turned)))
    finish(b, f"Clock_{name}_Hand", hand)
b = bmesh.new()
m = S.at(1.06, B) @ facing((0, 0, 1.22), -Y)     # by the door: a dial for the light, which a guest may turn down too
rounded(b, m @ T3(0, 0, .010), (.13, .24, .022), kit.PEARL, .008, 3)
revolve(b, [(.040, .021), (.040, .040), (.034, .046), (0, .046)], kit.BRONZE, m @ T3(0, .030), 40, closed=False)
rounded(b, m @ T3(0, .055, .047), (.005, .022, .003), kit.LIT, .001, 1)
m = S.at(-1.16, B) @ facing((0, 0, 1.68), -Y)
rounded(b, m @ T3(0, 0, .010), (.56, .070, .022), WOOD, .008, 3)
for k in range(4):
    sweep(b, smooth([m @ Vector(((k - 1.5) * .14, *q)) for q in ((.004, .020), (.000, .055), (-.022, .070), (-.034, .052))], 4), .0065, kit.BRONZE, 12)
kit.battery(b, S.at(1.62, B) @ facing((0, 0, .30), -Y) @ T3(0, 0, .012), .40, .050)
finish(b, "Fittings")
b = bmesh.new()
home.carpet(b, [(-A + .08, B - .42), (A - .08, B - .42), (A - .08, -B + .08), (-A + .08, -B + .08)])
finish(b, "Carpet", recalc=False)

# ================================================================ light: low and warm, from the side. Nothing shines straight down on a face
home.canopy("Canopy", T3(-.02, -.35), 1.70, 1.60)
spots = home.down([(0, -.68, (.02, -.72, .44), 9, 2.32), (0, 1.72, (0, 1.9, 0), 14)], H)
kit.tidy(root)
solid_room.close(root, also=[(x, y, z) for x, y in ((0, 1.6), (0, .6), (.1, -.1), (-.5, -1.3), (.75, -1.45), (1.85, .17)) for z in (1.2, 1.7)])
kit.ceiling(lamps, "Room_Walls", "Ceiling", S, .9)
kit.strips(lamps, "Room_Walls", "Ceiling", "Cabin light", 72, 10.5, shell=S, color=home.HOME, alert="dim")
for p, to, watts, *low in spots:
    way = (to - p).normalized()
    lamps.add("Work", room_lamps.Patch(*(np.array(v) for v in ([p], [way], [.011])), "Downlights/Cabin light"), watts, color=home.HOME, shape="disc", toward=way, sizes=(.12, .12), cone=70)
p = room_lamps.joined(room_lamps.glowing("Canopy", "Cabin light"))
p.middle = np.array([-.02, -.35, 2.29])
lamps.add("Canopy", p, 32, color=home.HOME, shape="panel", toward=-Z, sizes=(1.2, 1.3), alert="dim")
p = room_lamps.joined(room_lamps.glowing("SideTable", "Cabin light"))
c = p.mids.mean(0)
p.normals = np.stack([p.mids[:, 0] - c[0], p.mids[:, 1] - c[1], 0 * p.mids[:, 0]], 1)
p.normals /= np.linalg.norm(p.normals, axis=1)[:, None]      # away from the lamp, all round its shade
lamps.add("Talk", room_lamps.round_(p, 3, center=c[:2]), 28, color=home.HOME, shape="panel", sizes=(.12, .12), cone=170, alert="same", power_loss="same")      # it has a battery of its own: nobody is left alone in the dark here
lamps.add("Desk", room_lamps.glowing("Desk", "Cabin light")[0], 5, color=home.HOME, shape="disc", toward=(.35, 0, -1), cone=120, alert="same", power_loss="off")
lamps.add("Niche", room_lamps.glowing("Shelf", "Cabin light"), 24, color=home.HOME, toward=(0, 0, -1), alert="same", power_loss="off")
lamps.add("Plants", room_lamps.glowing("Planter", "Cabin light"), 46, color=(1, .93, .82), toward=(0, .55, -1), alert="same", power_loss="off")
lamps.add("Emergency", room_lamps.glowing("Fittings", "Emergency light"), 22, toward=lambda p_: (p_.normal[0], p_.normal[1], -.15), **home.battery)
LOW = dict(Ceiling="off", Work="off", Canopy="dim", Talk="same", Desk="same", Niche="dim", Plants="dim", Emergency="off")          # turned down at the dial
for o in root.children_recursive:
    if o.type == "LIGHT":
        o["night"] = LOW[o.name.split("_")[1]]
lamps.report()
bpy.context.view_layer.update()
for o in root.children_recursive:                # names that are clear in the medical bay's file too
    head = next((h_ for h_ in ("Collision_", "Lamp_") if o.name.startswith(h_)), "")
    if not o.name.startswith("Seat_"):
        o.name = head + "Counsel_" * (head != "Lamp_") + "Counsel" * (head == "Lamp_") + o.name[len(head):]
    if "surface" in o:
        o["surface"] = "Counsel_" + o["surface"]
kit.export(root, PATH)


def add_to(parent, ship_at):
    """Takes the finished room into the model of the medical bay. ship_at: where that model's origin lies in the ship."""
    had = set(bpy.data.objects), set(bpy.data.materials)
    bpy.ops.import_scene.gltf(filepath=PATH)
    new = [o for o in bpy.data.objects if o not in had[0]]
    top = next(o for o in new if o.name.startswith("CommonResolveCounsel"))
    known = {m.name: m for m in had[1]}
    for me in {o.data for o in new if o.type == "MESH"}:
        for i, m in enumerate(me.materials):     # what both rooms have is one material
            me.materials[i] = known.get(m.name.split(".")[0], m)
    for o in [o for o in new if o.type == "MESH" and o.name.startswith("Icosphere")]:
        bpy.data.objects.remove(o)
    for o in list(top.children):
        o.parent = parent
        o.location += SHIP_AT - ship_at
    bpy.data.objects.remove(top)
    return [o for o in parent.children if o not in had[0]]
