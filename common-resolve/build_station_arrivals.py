"""The arrivals hall of the station Open Door: whoever comes from berth 1 walks in here, whoever they are. It is two decks high, and the register of the missing opens off it.

    python tools/run_blender.py --shape common-resolve/build_station_arrivals.py <folder>      writes open_door_arrivals.glb

Axes as in the station: bow -Y, port +X, up +Z, with the origin on the floor under the middle of the station; Ship_Origin says where the station's own origin lies.
People come in at the bow, through three gates, and leave at the stern for the lift. The sheets of light in the gates, Scanner_01 to _03, belong to open_door.glb, and so do the blast doors.
Prop_ and Plant_ nodes work as on the promenade.
"""
import math
import os
import random
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "tools")]
import bmesh  # noqa: E402
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Matrix, Vector, geometry  # noqa: E402

import arrivals_pictures as pics  # noqa: E402
import interior_kit as kit  # noqa: E402
import layers  # noqa: E402
import room_lamps  # noqa: E402
import solid_room  # noqa: E402
from interior_kit import T3, X, Y, Z, box, empty, facing, finish, flat_at, loft, revolve, rounded, sweep  # noqa: E402

A = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = os.path.abspath(A[0]) if A else HERE
FAST = "fast" in A                               # shapes only: no backs, for a first look
W, BOW, STERN, H = 12.0, -24.0, -5.0, 5.2        # the hall: from starboard to port, its two ends and its height
GATE = -19.06                                    # the line of the gates
GATES = ((-4.2, 1.5), (0.0, 2.2), (4.2, 1.5))    # a bed on wheels passes through each, with somebody beside it through the middle one
rng = random.Random(5)
RZ = kit.RZ

kit.start()
layers.begin(20, stop=not FAST)
root = kit.new_root("OpenDoorArrivals")
folder = os.path.join(OUT, "pictures")
os.makedirs(folder, exist_ok=True)
sheet_file = os.path.join(folder, "arrivals_sheet.jpg")
floor_file = os.path.join(folder, "arrivals_floor.jpg")
made = max(os.path.getmtime(os.path.join(HERE, f)) for f in ("arrivals_pictures.py", "worn_floor.py"))
if any(not os.path.exists(f) or os.path.getmtime(f) < made for f in (sheet_file, floor_file)):
    subprocess.run(["python", os.path.join(HERE, "arrivals_pictures.py"), folder], check=True)
import station_kit as st  # noqa: E402

st.pictures(sheet_file, {k: (x, y * 2, w, h * 2) for k, (x, y, w, h) in pics.RECTS.items()}, "Arrivals")       # the sheet is half as high as it is wide, and the kit counts in a square one
from station_kit import B, BZ, D, EARTH, GREYC, L, P, PLAIN, S, STEEL, STONE, WOOD, WOODP, bag, hard, lamp_box, looking, plant  # noqa: E402

LIT = kit.LIT
DECKF, STONEF = (st.worn_floor(n, k, floor_file, pics.FLOOR[0], q) for n, k, q in (("Worn deck", "deck", .86), ("Worn stone", "cast", .74)))
WARM = (1, .82, .62)
SHAPE = {k: w / h for k, (x, y, w, h) in pics.RECTS.items()}


def sign(bm, m, name, w, frame_=S, both=False):
    """A lit enamel plate. m: the middle of its back, Z out, Y up."""
    h = w / SHAPE[name]
    rounded(bm, m @ T3(0, 0, .012), (w + .05, h + .05, .024), frame_, .008)
    st.shown(lambda: kit.middle(bm, m @ T3(0, 0, .024), w, h, name, r=.012, rim=.008, high=.008, mat=frame_), st.SIGNP)
    if both:
        sign(bm, m @ T3(0, 0, -.001) @ Matrix.Rotation(math.pi, 4, "Y"), name, w, frame_)


# ================================================================ floor: a stone way from the door to the lift, and blue where one may stop
b = bmesh.new()
for x0, x1, y0, y1, m in ((-W, -1.56, BOW, GATE, DECKF), (1.56, W, BOW, GATE, DECKF), (1.56, W, GATE, STERN, DECKF), (-1.5, 1.5, BOW, STERN, STONEF)):
    st.lay_floor(b, [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], m, pics.FLOOR[1])
for s in (-1, 1):
    box(b, T3(s * 1.53, (BOW + STERN) / 2, -.002), (.06, STERN - BOW, .012), BZ)
TRODDEN = (((-4.2, -19), (-4.3, -17.2), (-8.6, -14.2)), ((-4.2, -17.5), (-2.6, -14.0), (-2.4, -6)), ((-8.6, -14.2), (-8.9, -8.2), (-9.6, -6.6)))       # where most of them walk over the boards


def walked(x, y):
    return .8 * max(math.exp(-((Vector((x, y)) - geometry.intersect_point_line(Vector((x, y)), Vector(p), Vector(q))[0]).length if 0 <= geometry.intersect_point_line(Vector((x, y)), Vector(p), Vector(q))[1] <= 1
                               else min((Vector((x, y)) - Vector(p)).length, (Vector((x, y)) - Vector(q)).length)) ** 2 / .5) for way in TRODDEN for p, q in zip(way, way[1:]))


kit.sheet(b, [(-W, GATE), (-1.56, GATE), (-1.56, STERN), (-W, STERN)], -.009, D, step=3)
st.boards(b, Matrix(), -W, -1.56, GATE, STERN, walked, rng)
floor_ = finish(b, "Floor", recalc=False)
hard("Floor", T3(0, (BOW + STERN) / 2, -.1), (2 * W + .2, STERN - BOW + .2, .2))

# ================================================================ walls
WALLS = {"Bow": (looking((0, BOW, 0), Y), W, [(0, 2.4)]), "Stern": (looking((0, STERN, 0), -Y), W, [(0, 2.4)]),
         "Port": (looking((W, (BOW + STERN) / 2, 0), -X), (STERN - BOW) / 2, [(None, 1.8)]), "Starboard": (looking((-W, (BOW + STERN) / 2, 0), X), (STERN - BOW) / 2, [])}
DOOR_Y = -15.0
BEAMS = (-22.6, -20.2, -16.6, -13.6, -10.6, -7.6)
FREE = dict(Starboard=(-22.6, -20.2), Port=(-16.6, -10.6))                        # where a frame of the hall comes down to the floor; the others stand on a shoe over what is there
PILASTERS = dict(Bow=(-9, -6, -3, 3, 6, 9), Stern=(-9, -3, 3, 9))
# what stands against the walls: (middle, half its width) in X on the walls at the ends, in Y on those at the sides
TAKEN = dict(Bow=[], Stern=[(-10.6, 1.42)], Port=[(-21.5, 1.87)], Starboard=[(-13.9, 2.28), (-5.3, .75)])
NO_RAIL = dict(Bow=[], Stern=[], Port=[(-8.4, 2.1)], Starboard=[(-17.35, 1.36), (-10.3, .62), (-7.55, 1.15)])
along_ = lambda F, name, v: (F.inverted() @ Vector((v, v, 0))).x                  # noqa: E731
b = bmesh.new()
trim = bmesh.new()
for name, (F, half, holes) in WALLS.items():
    holes = [((F.inverted() @ Vector((W, DOOR_Y, 0))).x if c is None else c, w) for c, w in holes]
    WALLS[name] = F, half, holes
    here = lambda v: along_(F, name, v)          # noqa: E731
    resting = lambda x: (F @ Vector((x, 0, 0))).x < (-3.0 if name == "Stern" else -1.9) and (F @ Vector((x, 0, 0))).y > GATE        # noqa: E731
    wood = lambda mats, warm: lambda x: warm if resting(x) else mats                # noqa: E731
    st.clad(b, F, half, H - .01, [(.094, .940, wood(st.ENAMELB, [WOOD])), (1.0, 2.28, wood(st.ENAMEL, st.PANELW)), (2.28, 3.24, wood(st.ENAMEL, st.PANELW)), (3.24, 4.24, st.ENAMEL), (4.24, H - .01, st.ENAMEL)],
            [(c, w + .2, 0, 2.28) for c, w in holes], rng)
    doors = [(c - w / 2 - .11, c + w / 2 + .11) for c, w in holes]
    gap = lambda ps: [(here(c) - r, here(c) + r) for c, r in ps]                     # noqa: E731
    feet = gap([(y, .125) for y in FREE.get(name, ())]) + gap([(x, .125) for x in PILASTERS.get(name, ())])
    gate = gap([(GATE, .13 if name == "Port" else .29)]) if name in FREE else []
    for x0, x1 in st.cut([(-half, half)], doors + feet):
        st.run(trim, F, x0, x1, [(.014, .940), (0, .940), (-.014, .950), (-.018, .958), (-.018, .982), (-.014, .990), (0, 1.0), (.014, 1.0)], BZ)
    spans = st.cut([(-half + .035, half - .035)], doors + [(x0 - .04, x1 + .04) for x0, x1 in feet] + gate + gap(TAKEN[name]))
    st.skirting(trim, F, [q for q in spans if not resting(sum(q) / 2)])
    st.skirting(trim, F, [q for q in spans if resting(sum(q) / 2)], False)
    st.handrail(trim, F, [(x0 + .07, x1 - .07) for x0, x1 in st.cut(spans, gap(NO_RAIL[name]))])
    for v in PILASTERS.get(name, ()):            # the frames at the two ends stand against the wall
        x = here(v)
        st.frame_rib(trim, [F @ Vector((x, 0, z)) for z in (0, 1.2, 2.4, 3.6, H - .005)], F.to_3x3() @ X, None, .11, .22)
        rounded(trim, F @ T3(x, -.065, .06), (.28, .15, .12), S, .012, 2)
    edges = [-half] + [e for c, w in holes for e in (c - w / 2 - .1, c + w / 2 + .1)] + [half]
    for x0, x1 in zip(edges[::2], edges[1::2]):
        hard("Wall", F @ T3((x0 + x1) / 2, .1, H / 2), (x1 - x0, .2, H))
    for c, w in holes:
        hard("Wall", F @ T3(c, .1, (H + 2.3) / 2), (w + .2, .2, H - 2.3))
    # what keeps the hall running: air outlets high up, two conduits along the wall with a box here and there, and covers over what is behind it
    clear = [v for v in dict(Bow=(-7.5, 7.5), Stern=(-7.5, 7.5), Port=(-17.8, -12.1, -6.3), Starboard=(-21.4, -15.1, -12.1, -9.1)).get(name)]
    for v in clear:
        st.outlet(trim, F, here(v), 3.70, .96, .24, 6)
    for z, r_, mat in ((4.05, .016, S), (4.115, .011, BZ)):
        for x0, x1 in st.cut([(-half + .2, half - .2)], gap([(GATE, .27)]) if name in FREE else []):
            st.pipe(trim, [F @ Vector((x0, -.050, z)), F @ Vector((x1, -.050, z))], r_, mat, 1.1, F.to_3x3() @ -Y)
    for v in dict(Bow=(-4.5, 4.5), Stern=(-5, 5), Port=(-19.70, -11.6), Starboard=(-15.9, -8.9))[name]:           # a branch to each emergency light
        x = here(v)
        rounded(trim, F @ T3(x, -.040, 4.05), (.17, .078, .17), S, .010, 2)
        kit.fastener(trim, F @ facing((x + .06, -.079, 4.11), -Y), .006)
        kit.fastener(trim, F @ facing((x - .06, -.079, 3.99), -Y), .006)
        if name != "Port" or v != -19.70:
            st.pipe(trim, [F @ Vector((x, -.032, 3.97)), F @ Vector((x, -.032, 3.02))], .010, S, .45, F.to_3x3() @ -Y)
    for v, z, w, h in dict(Bow=((-7.4, .60, .52, .40), (4.45, 1.62, .34, .46)), Stern=((7.4, .60, .52, .40),), Port=((-17.6, .60, .46, .40), (-12.4, 1.62, .34, .46)), Starboard=((-21.3, .60, .52, .40), (-9.1, .55, .42, .36)))[name]:
        st.cover(trim, F, here(v), z, w, h, (WOOD if z < 1 else WOODP) if resting(here(v)) else (B if z < 1 else st.ENAMEL[1]))
for f in b.faces:                                # every panel looks into the hall
    f.normal_update()
walls_ = finish(b, "Walls", recalc=False)
finish(trim, "Walls_Trim")
kit.door("Door_19", WALLS["Bow"][0] @ T3(0, .10, 0), 2.4, 2.2, .20, "street")
kit.door("Door_20", WALLS["Stern"][0] @ T3(0, .20, 0), 2.4, 2.2, .40, "street")
kit.door("Door_22", WALLS["Port"][0] @ T3(WALLS["Port"][2][0][0], .15, 0), 1.8, 2.2, .30, "street")

# ================================================================ ceiling: beams across the hall, long lights between them, and a ring of light over the place to wait
b = bmesh.new()
kit.sheet(b, [(-W, BOW), (W, BOW), (W, STERN), (-W, STERN)], H, PLAIN, up=False, step=2.0)
finish(b, "Ceiling", recalc=False)
b = bmesh.new()
KNEE = ((0, 4.10), (.035, 4.42), (.12, 4.70), (.27, 4.92), (.48, 5.08), (.78, 5.165), (1.10, H - .005))
for y in BEAMS:                                  # the hall's frames: up one side, across and down the other
    feet = [0 if y in FREE[k] else 2.99 for k in ("Starboard", "Port")]
    side_ = lambda s, z0: [Vector((s * (W - u), y, z)) for u, z in ((0, z0), (0, (z0 + 4.1) / 2), *KNEE)]        # noqa: E731
    st.frame_rib(b, side_(-1, feet[0]) + [Vector((x, y, H - .005)) for x in np.linspace(-9.6, 9.6, 9)] + side_(1, feet[1])[::-1], Y, None, .17, .24)
    for s, z in zip((-1, 1), feet):
        rounded(b, T3(s * (W - .10), y, .07 if z == 0 else z), (.22, .31, .14), S, .014, 2)
        for v in (-.11, .11):
            kit.fastener(b, T3(s * (W - .211), y + v, .09 if z == 0 else z) @ facing((0, 0, 0), (-s, 0, 0)), .008)
for s in (-1, 1):                                # stringers between them, and the trays that carry the cables to the lift
    for y0, y1 in zip((BOW, *BEAMS), (*BEAMS, STERN)):
        if y1 - y0 > .5:
            rounded(b, T3(s * 6.25, (y0 + y1) / 2, H - .05), (.07, y1 - y0 - .15, .11), S, .006, 1)
    st.tray(b, (s * 2.02, BOW + .05, 4.83), (s * 2.02, STERN - .05, 4.83), H, rng)
st.duct(b, (10.35, BOW + .12, 4.72), (10.35, STERN - .12, 4.72), .165, H, S, (.14, .34, .55, .76, .93))
for y in (-21.4, -15.1, -12.1, -9.1, -6.3):      # the line that feeds each row of lamps
    st.pipe(b, [Vector((-9.9 if y == -21.4 else -1.9, y, H - .016)), Vector((9.9, y, H - .016))], .009, S, 1.3, -Z)
for x, y in ((-5.85, -21.4), (5.70, -21.4), (5.70, -15.1), (5.70, -9.1), (-8.8, -15.1), (-8.8, -8.9)):
    st.sensor(b, (x, y + .12, H))
finish(b, "Ceiling_Beams")
b = bmesh.new()
for y, rows_ in ((-21.4, (-8, -4, 0, 4, 8)), (-15.1, (0, 4, 8)), (-12.1, (0, 4, 8)), (-9.1, (0, 4, 8)), (-6.3, (0, 4, 8))):
    for x in rows_:
        lamp_box(b, T3(x, y, H) @ Matrix.Rotation(math.pi, 4, "X"), 2.9, .26, LIT, S, .06)
finish(b, "Ceiling_Lights")
b = bmesh.new()                                  # where people rest, the light hangs low and warm
PENDANTS = ((-10.4, -17.3, 1.95), (-9.9, -14.9, 2.55), (-9.9, -12.7, 2.55), (-9.9, -10.3, 2.55), (-10.6, -5.75, 2.25), (-5.2, -6.3, 2.55), (-3.4, -15.6, 2.7))
for x, y, z in PENDANTS:
    M = T3(x, y, z)
    revolve(b, [(.27, 0), (.285, .015), (.20, .24), (.07, .31), (0, .31)], [BZ, WOOD, WOOD, S], M, 48, closed=False, exact=True)
    revolve(b, [(0, .045), (.235, .045), (.235, .060), (0, .060)], LIT, M, 48, closed=False, exact=True)
    sweep(b, [M @ Vector((0, 0, .30)), Vector((x, y, H))], .007, D, 8)
finish(b, "Pendants")
hard("Ceiling", T3(0, (BOW + STERN) / 2, H + .1), (2 * W + .2, STERN - BOW + .2, .2))

# ================================================================ the gates: nobody is stopped by a wall here. One sees the whole hall through glass before one walks in
b = bmesh.new()
glass = bmesh.new()
for x, w in GATES:                               # a slender frame of metal, lined with wood where a hand would touch it
    for s in (-1, 1):
        for y in (-.17, .17):
            rounded(b, T3(x + s * (w / 2 + .050), GATE + y, 1.56), (.055, .055, 3.10), S, .012, 2)
        rounded(b, T3(x + s * (w / 2 + .045), GATE, 1.40), (.036, .285, 2.50), WOOD, .008, 2)
        rounded(b, T3(x + s * (w / 2 + .050), GATE, .030), (.13, .46, .06), S, .010, 2)
        for y in (-.20, .20):
            kit.fastener(b, T3(x + s * (w / 2 + .095), GATE + y, .060), .007)
    rounded(b, T3(x, GATE, 2.78), (w + .155, .40, .055), S, .012, 2)
    rounded(b, T3(x, GATE, 2.745), (w - .02, .28, .024), WOOD, .006, 1)
    rounded(b, T3(x, GATE, 2.728), (w - .30, .045, .016), LIT, .004, 1)
    hard("Gate", T3(x, GATE, 2.98), (w + .15, .4, .5))
    for s in (-1, 1):
        hard("Gate", T3(x + s * (w / 2 + .05), GATE, 1.5), (.10, .42, 3.0))
ends = [-W] + [e for x, w in GATES for e in (x - w / 2 - .078, x + w / 2 + .078)] + [W]
for x0, x1 in zip(ends[::2], ends[1::2]):        # between them a low wall with a rail, and glass above it
    c, w = (x0 + x1) / 2, x1 - x0
    rounded(b, T3(c, GATE, .53), (w, .16, .82), B, .015, 1)
    rounded(b, T3(c, GATE, .0725), (w, .20, .135), D, .01, 1)
    rounded(b, T3(c, GATE, .965), (w, .24, .05), WOODP, .012, 2)
    rounded(b, T3(c, GATE, 2.96), (w, .12, .10), S, .012, 1)
    n = max(1, round(w / 1.7))
    for i in range(1, n):
        rounded(b, T3(x0 + w * i / n, GATE, 1.95), (.06, .08, 1.92), S, .01, 1)
    for i in range(n):
        box(glass, T3(x0 + w * (i + .5) / n, GATE, 1.95), (w / n - .05, .012, 1.92), kit.GLASS)
    hard("Screen", T3(c, GATE, 1.5), (w, .16, 3.0))
finish(b, "Gates")
finish(glass, "Gates_Glass")
b = bmesh.new()                                  # above them the beam that everybody reads first: what is promised here, and every people's own name, all of one size
rounded(b, T3(0, GATE, 3.86), (2 * W - .02, .42, 1.34), B, .03, 2)
for z in (3.17, 4.55):
    rounded(b, T3(0, GATE, z), (2 * W - .02, .47, .05), BZ, .01, 1)
for side, head, mirror in ((-1, "HEAD", 1), (1, "BACK_", -1)):
    F = facing((0, GATE + side * .21, 0), (0, side, 0))
    sign(b, F @ T3(0, 3.86), head, 5.3, BZ)
    for k, q in enumerate(pics.PEOPLES):
        col, row = k % 8, k // 8
        x = (-1 if col < 4 else 1) * (3.95 + 1.98 * ((3 - col) if col < 4 else (col - 4)))
        sign(b, F @ T3(x, 4.17 - .62 * row), f"name_{q}", 1.80)
finish(b, "Gates_Names")
hard("Beam", T3(0, GATE, 3.86), (2 * W, .44, 1.4))

# ================================================================ before the gates: a counter where weapons stay, with a locker for each, and seats for whoever can't go on
b = bmesh.new()
F = WALLS["Port"][0] @ T3((WALLS["Port"][0].inverted() @ Vector((W, -21.5, 0))).x, 0, 0)
for i in range(4):
    for j in range(5):
        q = F @ T3(-1.35 + .9 * i, -.22, .28 + .40 * j)
        rounded(b, q, (.86, .44, .37), S, .012, 1)
        rounded(b, q @ T3(0, -.225, 0), (.80, .02, .32), P, .008, 1)
        rounded(b, q @ facing((.28, -.236, .06), -Y), (.10, .02, .008), kit.GUIDE, .003, 1)
hard("Lockers", F @ T3(0, -.25, 1.1), (3.7, .5, 2.2))
sign(b, F @ facing((0, 0, 2.70), -Y), "ARMS", 2.6)
C = F @ T3(0, -2.15, 0)
rounded(b, C @ T3(0, 0, .48), (3.3, .62, .92), B, .05, 3)
rounded(b, C @ T3(0, 0, .97), (3.5, .78, .05), WOODP, .018, 2)
for y in (-.377, .377):
    rounded(b, C @ T3(0, y, .9705), (3.44, .034, .053), st.HANDLED, .016, 3)
rounded(b, C @ T3(0, 0, .06), (3.2, .54, .12), D, .01, 1)
rounded(b, C @ T3(0, -.32, .78), (3.3, .02, .03), BZ, .006, 1)
hard("Counter", C @ T3(0, 0, .5), (3.5, .78, 1.0))
finish(b, "Weapons_Counter")
empty("Interact_Weapons", C @ Vector((0, -.80, 0)), F.to_3x3() @ Y)
Q = WALLS["Starboard"][0]
sx = lambda y: (Q.inverted() @ Vector((-W, y, 0))).x              # noqa: E731
st.settle(Q @ T3(sx(-22.1), -.55), 4, kit.CLOTH)
bag("case", T3(-10.9, -20.3) @ RZ(70))
bag("trolley", T3(-10.7, -19.75) @ RZ(84))
bag("duffel", T3(-10.72, -19.72, .19) @ RZ(97))

# ================================================================ behind the gates: somebody who knows what comes next, at a round desk that one sees from the door
b = bmesh.new()
C = Matrix.Translation((5.2, -13.4, 0))
LOWER = 258, 304                                 # here it is as high as somebody in a wheelchair or a child needs it, with room for knees
for a0, a1 in ((95, LOWER[0]), (LOWER[1], 395)):
    arc = (math.radians(a0), math.radians(a1))
    n = round((a1 - a0) / 5)
    revolve(b, [(1.20, .05), (1.55, .05), (1.55, .12), (1.66, .12), (1.66, .98), (1.20, .98)], [D, D, B, B, B, S], C, n, arc=arc, exact=True)
    revolve(b, [(1.14, .981), (1.74, .981), (1.76, 1.00), (1.74, 1.03), (1.60, 1.03), (1.14, 1.03)], [WOODP, st.HANDLED, st.HANDLED, st.HANDLED, WOODP, WOODP], C, n, arc=arc, exact=True)
    revolve(b, [(1.659, .80), (1.685, .80), (1.685, .83), (1.659, .83)], BZ, C, n, arc=(arc[0] + .004, arc[1] - .004), exact=True)
arc = tuple(math.radians(a) for a in LOWER)
revolve(b, [(1.16, .705), (1.80, .705), (1.82, .722), (1.80, .745), (1.66, .745), (1.16, .745)], [WOODP, st.HANDLED, st.HANDLED, st.HANDLED, WOODP, WOODP], C, 9, arc=arc, exact=True)
revolve(b, [(1.20, .05), (1.28, .05), (1.28, .700), (1.20, .700)], B, C, 9, arc=arc, exact=True)
st.files(b, C @ RZ(210) @ T3(1.42, 0, 1.031) @ RZ(80), 2, 3)
st.cup(b, C @ RZ(190) @ T3(1.34, 0, 1.031) @ RZ(40), P, 1.0, D)
st.cup(b, C @ RZ(268) @ T3(1.60, 0, .746) @ RZ(200), st.RUSTP, .9)
for k in range(10):
    a = math.radians(110 + 30 * k)
    hard("Desk", C @ Matrix.Rotation(a, 4, "Z") @ T3(1.45, 0, .5), (.62, .85, 1.0))
d_ = Vector((-.62, -.78, 0)).normalized()
sign(b, C @ facing(d_ * 1.664 + Z * .46, d_), "Ask here", 1.1)
for r in (1.9,):                                 # a ring of light over it, so that one finds it
    revolve(b, [(r - .22, 3.42), (r + .22, 3.42), (r + .26, 3.47), (r + .20, 3.62), (r - .20, 3.62), (r - .26, 3.47)], [D, S, B, B, B, S], C, 64, exact=True)
    revolve(b, [(r - .14, 3.405), (r + .14, 3.405), (r + .14, 3.422), (r - .14, 3.422)], LIT, C, 64, exact=True)
    for k in range(3):
        a = math.tau * k / 3 + .4
        sweep(b, [C @ Vector((r * math.cos(a), r * math.sin(a), 3.6)), C @ Vector((r * math.cos(a), r * math.sin(a), H))], .012, S, 8)
finish(b, "Desk")
empty("Stand_Desk_01", C @ (d_ * .55), d_)
empty("Stand_Welcome_01", (2.05, -17.0, 0), (-.5, -1, 0))

# a birch in a round bed with a seat round it. Who sits here has the door, the desk and the way on in view
b = bmesh.new()
c = Vector((-5.4, -11.6, 0))
M = Matrix.Translation(c)
revolve(b, [(1.52, 0), (1.52, .05), (1.46, .07), (1.40, .07), (1.40, .62), (1.42, .64), (1.42, .72), (1.38, .74), (1.16, .74), (1.14, .72), (1.14, .62)], [D, D, D, STONE, STONE, STONE, STONE, STONE, STONE, STONE], M, 64, closed=False, exact=True)
vs = [[b.verts.new(c + Vector((r * math.cos(t), r * math.sin(t), .64 + (.03 if r < .5 else 0)))) for t in np.linspace(0, math.tau, 40, endpoint=False)] for r in (1.145, .8, .45, .15)]
for p, q in zip(vs, vs[1:]):
    for i in range(40):
        b.faces.new((p[i], p[(i + 1) % 40], q[(i + 1) % 40], q[i])).material_index = EARTH
b.faces.new(vs[-1]).material_index = EARTH
revolve(b, [(1.88, .42), (1.92, .43), (1.92, .47), (1.88, .48), (1.80, .48), (1.44, .48), (1.44, .42)], [WOODP, st.HANDLED, st.HANDLED, st.HANDLED, WOODP, WOODP, WOODP], M, 72, exact=True)
for k in range(10):
    rounded(b, M @ Matrix.Rotation(math.tau * k / 10, 4, "Z") @ T3(1.64, 0, .30), (.44, .05, .24), S, .008, 1)
for k in range(8):
    t = math.tau * k / 8 + .2
    d_ = Vector((math.cos(t), math.sin(t), 0))
    kit.SEATS.append((c + d_ * 1.68, d_, None))
revolve(b, [(2.0, H - .74), (2.36, H - .74), (2.40, H - .69), (2.34, H - .52), (2.02, H - .52), (1.96, H - .69)], [D, S, S, S, S, S], M, 72, exact=True)        # its light, and everybody's who sits below
revolve(b, [(2.05, H - .755), (2.31, H - .755), (2.31, H - .735), (2.05, H - .735)], LIT, M, 72, exact=True)
for k in range(4):
    a = math.tau * k / 4 + .6
    sweep(b, [c + Vector((2.18 * math.cos(a), 2.18 * math.sin(a), H - .54)), c + Vector((2.18 * math.cos(a), 2.18 * math.sin(a), H))], .012, S, 8)
finish(b, "Tree_Bed")
hard("Tree", M @ T3(0, 0, .37), (2.3, 2.3, .74))
hard("Tree", M @ RZ(45) @ T3(0, 0, .24), (3.0, 3.0, .48))
hard("Trunk", M @ T3(0, 0, 2.0), (.3, .3, 2.6))
plant("birch_b", c + Z * .66, (1, -.3, 0))
for k, t in enumerate((20, 80, 140, 200, 260, 320)):
    plant("periwinkle_" + "abc"[k % 3], c + Vector((.78 * math.cos(math.radians(t)), .78 * math.sin(math.radians(t)), .655)), (math.cos(math.radians(t)), math.sin(math.radians(t)), 0))

# along the starboard wall: blankets, dry clothes, water, and no one who asks what for
b = bmesh.new()
F = Q @ T3(sx(-13.9), 0, 0)
for z in (.30, .80, 1.30, 1.80):
    rounded(b, F @ T3(0, -.30, z), (4.4, .52, .035), WOODP, .008, 2)
for x in (-2.2, -.75, .75, 2.2):
    rounded(b, F @ T3(x, -.30, 1.0), (.05, .54, 2.0), S, .01, 1)
CLOTHS = (kit.BLANKET, GREYC, kit.CLOTH, st.RUST, st.OCHRE, st.GREENC)
for j, z in enumerate((.318, .818, 1.318)):      # folded by whoever had a hand free: in halves, in thirds, rolled, or just put down. Some places are empty
    for i in range(9):
        x = -1.95 + .487 * i
        if rng.random() < .22 or abs(abs(x) - .75) < .17:
            continue
        way, c, up = rng.choice("hhhtrl"), rng.choice(CLOTHS), 0
        for k in range(rng.randint(1, 4)):
            c = rng.choice(CLOTHS) if rng.random() < .3 else c
            q = F @ T3(x + rng.uniform(-.02, .02), -.30 + rng.uniform(-.03, .03), z + up) @ RZ(rng.gauss(0, 7))
            if way == "r":                       # rolled
                if k < 2:
                    n_ = [[q @ Vector((-.09 + .18 * k + (.085 + .004 * math.sin(3 * t)) * math.cos(t), y, .088 + .085 * math.sin(t))) for t in [math.tau * s / 18 for s in range(18)]] for y in (-.19, -.18, 0, .18, .19)]
                    loft(b, n_, c)
                continue
            if way == "l" and k:                 # thrown down
                continue
            w_, l_, h_ = dict(h=(.38, .42, .072), t=(.30, .44, .098), l=(.44, .46, .11))[way]
            w_, l_, h_ = w_ * rng.uniform(.92, 1.06), l_ * rng.uniform(.92, 1.04), h_ * rng.uniform(.8, 1.15)
            nx, ph = 9, rng.uniform(0, 6)
            sag = lambda u, v, a=(.09 if way == "l" else .05), ph=ph: 1 - a * (.5 + .5 * math.sin(4 * u + ph)) * (.5 + .5 * math.cos(3 * v + ph))       # noqa: E731
            rings = []
            for g, hz in ((.012, .0), (0, .18), (-.004, .5), (0, .82), (.014, .97), (.05, 1.0)):
                rings.append([q @ Vector((px, py, .002 + h_ * hz * sag(px / .2, py / .2))) for px, py in kit.flat_ring(w_, l_, .035, -g)])
            loft(b, rings, c)
            up += h_ * .93
sign(b, F @ facing((0, -.0, 2.62), -Y), "Take what you need", 2.4)
hard("Shelf", F @ T3(0, -.3, 1.0), (4.5, .56, 2.0))
G = Q @ T3(sx(-10.3), 0, 0)
kit.water(b, G)
sign(b, G @ facing((0, 0, 2.62), -Y), "Drinking water", 1.5)
empty("Interact_Water", G @ Vector((0, -.85, 0)), G.to_3x3() @ Y)
hard("Water", G @ T3(0, -.18, .8), (.4, .36, .5))
G = Q @ T3(sx(-7.55), 0, 0)
rounded(b, G @ T3(0, -.45, .40), (2.1, .78, .10), S, .03, 2)
kit.cushion(b, G @ T3(0, -.45, .455), 2.0, .72, .10, kit.SOFT, .02, 3, 18, 10, .24)
for x in (-.85, .85):
    rounded(b, G @ T3(x, -.45, .18), (.07, .60, .36), S, .01, 1)
sign(b, G @ facing((0, 0, 2.62), -Y), "First aid", 1.5)
hard("Cot", G @ T3(0, -.45, .28), (2.1, .8, .56))
finish(b, "Care")

# a corner for children, and everything in it is as high as they are
b = bmesh.new()
K = T3(-10.35, -17.35)
revolve(b, [(0, .010), (1.28, .010), (1.30, .006), (1.30, .0005)], [st.RUST, st.OCHRE, st.OCHRE], K, 64, closed=False, exact=True)
revolve(b, [(.44, .40), (.46, .41), (.46, .43), (.44, .44), (0, .44)], WOODP, K, 48, closed=False, exact=True)
for k in range(4):
    a = math.radians(45 + 90 * k)
    sweep(b, [K @ Vector((.34 * math.cos(a), .34 * math.sin(a), .010)), K @ Vector((.26 * math.cos(a), .26 * math.sin(a), .40))], .020, WOODP, 12)
for k, (a, q) in enumerate(((20, .80), (118, .74), (205, .92), (300, .78))):
    m = K @ RZ(a) @ T3(q, 0, .010)
    revolve(b, [(.145, .215), (.155, .225), (.155, .245), (.140, .255), (0, .250)], (st.RUSTP, B, st.OCHREP, kit.TEAL)[k], m, 32, closed=False)
    for i in range(3):
        u = math.tau * i / 3 + k
        sweep(b, [m @ Vector((.125 * math.cos(u), .125 * math.sin(u), 0)), m @ Vector((.095 * math.cos(u), .095 * math.sin(u), .218))], .012, WOODP, 10)
for k, (x, y, a, size) in enumerate(((.12, .10, 15, (.10, .05, .05)), (.02, .16, 62, (.05, .05, .05)), (.13, .11, 30, (.05, .05, .05)), (-.20, -.12, 5, (.15, .05, .05)), (-.10, -.22, 80, (.05, .05, .10)))):
    rounded(b, K @ T3(x, y, .4405 + size[2] / 2 + (.0505 if k == 2 else 0)) @ RZ(a), size, (WOODP, st.RUSTP, B, WOOD, st.OCHREP)[k], .004, 2)
for k, (x, y, a, size) in enumerate(((.66, -.72, 20, (.16, .08, .08)), (.86, -.60, 70, (.08, .08, .08)), (.60, -.94, 44, (.08, .08, .08)))):       # and a tower that fell over
    rounded(b, K @ T3(x, y, .0105 + size[2] / 2) @ RZ(a), size, (B, WOODP, st.RUSTP)[k], .006, 2)
V_ = Q @ T3(sx(-17.35), 0, 0)
rounded(b, V_ @ T3(0, -.012, .90), (2.50, .020, .78), st.GREENC, .004, 1)         # what they drew, hung where they can reach it
for k in range(8):
    x, y = -1.0 + .285 * k, .90 + (.17 if k % 2 else -.15) + rng.uniform(-.04, .04)
    m = V_ @ facing((x, -.0235, y), -Y) @ RZ(rng.gauss(0, 4))
    h_ = .19 * 224 / 160
    f = b.faces.new([b.verts.new(m @ Vector((u * .095, v * h_ / 2, 0))) for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
    f.material_index, f[b.faces.layers.int["drawn"]] = st.PAPER, 1
    for lo, uv in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
        lo[b.loops.layers.uv.verify()].uv = kit.picture_uv(f"child_{k}", *uv)
    revolve(b, [(.006, 0), (.006, .008), (0, .010)], (BZ, kit.RED, STEEL)[k % 3], m @ T3(0, h_ / 2 - .016, .0002), 10, closed=False)
finish(b, "Children_Corner", recalc=False)
hard("Low_Table", K @ T3(0, 0, .22), (.8, .8, .44))
b = bmesh.new()                                  # the post at the end of the gates' wall: how tall they were when they came through here
m = T3(-W + .085, GATE + .165)
rounded(b, m @ T3(0, 0, 1.45), (.15, .13, 2.90), WOOD, .010, 2)
for k, z in enumerate((.71, .78, .83, .94, .955, 1.02, 1.07, 1.13, 1.21, 1.235, 1.31, 1.42, 1.46, 1.57)):
    u = rng.uniform(.045, .095)
    q = m @ facing((-.065 + u / 2 + .003 + rng.uniform(0, .008), .0655, z), Y) @ RZ(rng.gauss(0, 2.5))
    box(b, q, (u, .0026, .0022), D)
    for i in range(k * 5 % 4 + 1):               # each made a mark of its own beside it
        box(b, q @ T3(-u / 2 - .009 - .006 * i, .006 * (i % 2), 0) @ RZ((20, 70, -35, 90)[(i + k) % 4]), (.010, .0020, .0022), D)
finish(b, "Height_Post")
hard("Post", m @ T3(0, 0, 1.45), (.15, .13, 2.9))

# in the corner at the stern: a seat with its back to the wall, a side on either hand, and the door in full view
b = bmesh.new()
N = T3(-10.55, STERN) @ T3(0, 0)
for x in (-1.20, 1.20):
    rounded(b, N @ T3(x, -.42, .86), (.055, .84, 1.72), WOOD, .020, 3)
rounded(b, N @ T3(0, -.035, 1.08), (2.34, .030, 1.18), WOOD, .008, 2)
rounded(b, N @ T3(0, -.40, 1.745), (2.46, .80, .045), WOOD, .014, 2)
rounded(b, N @ T3(0, -.42, .385), (2.34, .66, .045), WOODP, .012, 2)
rounded(b, N @ T3(0, -.16, .185), (2.34, .03, .35), WOOD, .006, 1)
for k in range(3):
    kit.cushion(b, N @ T3((k - 1) * .775, -.44, .408), .76, .60, .09, (kit.CLOTH, st.GREENC, kit.CLOTH)[k], .02, k, 12, 10, .24)
    kit.cushion(b, N @ T3((k - 1) * .775, -.112, .80) @ Matrix.Rotation(math.radians(82), 4, "X"), .74, .52, .07, (kit.CLOTH, st.GREENC, kit.CLOTH)[k], .02, k + 4, 12, 10, .24)
    kit.SEATS.append((N @ Vector(((k - 1) * .775, -.50, 0)), -Y, None))
finish(b, "Corner_Seat")
hard("Corner_Seat", N @ T3(0, -.40, .30), (2.4, .74, .60))
for x in (-1.20, 1.20):
    hard("Corner_Seat", N @ T3(x, -.42, .86), (.06, .84, 1.72))

# what others forgot: a basket of lost things, with one shoe in it
b = bmesh.new()
m = T3(-11.45, -9.15)
for k in range(11):
    z, q = .012 + .024 * k, .185 + .0045 * k
    sweep(b, [m @ Vector(((q + .0035 * math.cos(13 * t + math.pi * k)) * math.cos(t), (q + .0035 * math.cos(13 * t + math.pi * k)) * math.sin(t), z)) for t in [math.tau * i / 52 for i in range(53)]], .0125, WOODP if k != 8 else st.RUST, 7)
revolve(b, [(0, .020), (.185, .020)], WOODP, m, 40, closed=False, exact=True)
q = m @ T3(.02, -.02, .175) @ RZ(35) @ Matrix.Rotation(math.radians(-24), 4, "Y")          # the shoe, a small one
loft(b, [[q @ Vector((x, .034 * w_ * math.cos(t), .030 * h_ * (1 + math.sin(t)))) for t in [math.tau * i / 20 for i in range(20)]] for x, w_, h_ in ((-.092, .25, .8), (-.088, .75, 1.35), (-.070, .95, 1.62), (-.040, .96, 1.52), (-.005, 1.0, 1.10), (.035, 1.14, .84), (.070, 1.04, .66), (.090, .66, .48), (.097, .2, .3))], st.HIDE)
loft(b, [[q @ Vector((x * g, y * g, z)) for x, y in [(.100 * math.cos(t), .040 * math.sin(t) * (1 + .12 * math.cos(t))) for t in [math.tau * i / 28 for i in range(28)]]] for g, z in ((.97, -.010), (1, -.006), (1, .004), (.96, .008))], P)
revolve(b, [(.020, .0), (.026, .003), (.021, .007)], D, q @ T3(-.052, 0, .096), 18)
for k, (x, y, z, c) in enumerate(((-.07, .07, .13, st.OCHRE), (.07, .08, .12, kit.BLANKET), (-.05, -.08, .12, GREYC))):      # a cap, a scarf, a glove
    kit.cushion(b, m @ T3(x, y, z) @ RZ(50 * k), .17, .14, .07, c, .2, k, 9, 9, .5)
finish(b, "Lost_Things")
empty("Interact_Lost", m @ Vector((.75, 0, 0)), -X)
hard("Basket", m @ T3(0, 0, .14), (.44, .44, .28))

# the way to the register stays free, and it is quiet there
b = bmesh.new()
F = WALLS["Port"][0] @ T3(WALLS["Port"][2][0][0], 0, 0)
sign(b, F @ facing((0, 0, 2.72), -Y), "Register of the Missing", 2.5, BZ)
F = WALLS["Port"][0] @ T3((WALLS["Port"][0].inverted() @ Vector((W, -8.4, 0))).x, 0, 0)
for s in (-1, 1):                                # two tables where interpreters sit with those who need more than words
    G = F @ T3(s * 1.45, -1.15, 0)
    revolve(b, [(.50, .70), (.52, .72), (.52, .74), (.50, .75), (0, .75)], WOODP, G, 40, closed=False, exact=True)
    revolve(b, [(.25, 0), (.25, .02), (.06, .05), (.04, .10), (.04, .70), (.2, .70)], S, G, 24, closed=False)
    hard("Table", G @ T3(0, 0, .37), (.9, .9, .74))
sign(b, F @ facing((0, 0, 2.62), -Y), "Interpreters", 2.0)
finish(b, "Interpreters")
for s in (-1, 1):
    for y, t in ((-2.1, 180), (-.42, 0)):
        st.settle(F @ T3(s * 1.45, y) @ RZ(t), 1, kit.CLOTH)
for x in (-5.22, 5.22):
    st.settle(T3(x, -6.1), 4, kit.CLOTH)
b = bmesh.new()                                  # cups that nobody has taken back yet
F = WALLS["Port"][0] @ T3((WALLS["Port"][0].inverted() @ Vector((W, -8.4, 0))).x, 0, 0)
for p, mat, full in ((F @ T3(-1.60, -1.02, .751), P, D), (F @ T3(-1.28, -1.34, .751) @ RZ(140), B, None), (F @ T3(1.30, -1.10, .751) @ RZ(70), st.OCHREP, D), (T3(-3.78, -11.75, .481) @ RZ(200), P, None),
                     (T3(-6.05, -10.08, .481) @ RZ(20), st.RUSTP, D), (T3(-5.95, -10.2, .481) @ RZ(120), P, D), (T3(-11.66, -9.72, .0) @ RZ(0), B, None)):
    st.cup(b, p, mat, 1.0, full)
st.files(b, F @ T3(1.62, -1.28, .751) @ RZ(28), 2, 8)
finish(b, "Cups")
bag("bundle", T3(-7.55, -10.95) @ RZ(30))
bag("chest", T3(6.9, -6.0) @ RZ(4))
b = bmesh.new()
F = WALLS["Stern"][0]
sign(b, F @ facing((0, 0, 2.86), -Y), "Lift", 1.7)
m = facing((0, GATE + 4.0, 0), -Y)
for i, k in enumerate(("on_lift", "on_clinic")):
    sign(b, facing((0, -9.2, 3.72 - .36 * i), -Y), k, 1.7, both=False)
for i, k in enumerate(("on_berth", "left_missing")):
    sign(b, facing((0, -9.175, 3.72 - .36 * i), Y), k, 1.7)
for s in (-1, 1):
    sweep(b, [Vector((s * .7, -9.188, 3.85)), Vector((s * .7, -9.188, H))], .014, S, 10)
sign(b, WALLS["Bow"][0] @ facing((0, 0, 2.86), -Y), "Berth 1", 1.7)
for name, xs in (("Bow", (-4.5, 4.5)), ("Stern", (-5, 5))):
    for x in xs:
        kit.battery(b, WALLS[name][0] @ facing((x, 0, 2.95), -Y) @ T3(0, 0, .012), .44, .06)
for name, ys in (("Port", (-19.45, -11.6)), ("Starboard", (-15.9, -8.9))):
    for y in ys:
        kit.battery(b, WALLS[name][0] @ facing(((WALLS[name][0].inverted() @ Vector((0, y, 0))).x, 0, 2.95), -Y) @ T3(0, 0, .012), .44, .06)
finish(b, "Signs")
for x, w, key, name, shows in ((-5.2, 3.1, "BOARD", "Screen_Ships_03", "station_board"), (5.2, 1.9, "MAP", "Screen_Map_01", "ship_map")):       # in X of the wall, which runs to starboard here
    b = bmesh.new()
    m, h = WALLS["Stern"][0] @ facing((x, -.03, 1.82), -Y), w / SHAPE[key]
    loft(b, [kit.ring_of(flat_at(m @ T3(-w / 2, -h / 2)), 0, w, 0, h, g, l, .03) for g, l in ((.055, -.03), (.055, .020), (.045, .030), (.012, .030), (.002, .022), (.0, .004))], S, cap=False)
    finish(b, name.replace("Screen", "Frame"))
    st.pane(name, m @ T3(0, 0, .010), w, h, key, shows)
for x, k in ((-2.4, "aspidistra_a"), (2.4, "aspidistra_b")):
    plant(k, (x, STERN - .45, 0), (0, -1, 0), "pot_large")

empty("Entry_01", (0, BOW + .9, 0), Y)
empty("Entry_02", (0, STERN - .9, 0), -Y)
empty("Ship_Origin", (0, 0, 10.6), (0, -1, 0))
kit.tidy(root)
st.panes()
if not FAST:
    solid_room.close(root, rays=900, also=[Vector((x, y, z)) for x in (-9, -4, 0, 4, 9) for y in (-22, -16, -10, -6.5) for z in (1.7, 4.0)])

# ================================================================ lamps
bpy.context.view_layer.update()
lamps = room_lamps.Lamps(root)
WHITE, battery = (1, .95, .89), dict(color=(.70, .84, 1), normal="off", alert="off", power_loss="on")
downward = lambda ps: [q for q in (p.side((0, 0, -1)) for p in ps) if q.area > .01]     # noqa: E731
rows_ = {}
for p in downward(room_lamps.glowing("Ceiling_Lights", "Cabin light")):
    rows_.setdefault((round(p.middle[1]), p.middle[0] > 2, p.middle[0] < -2), []).append(p)
for ps in rows_.values():
    lamps.add("Hall", room_lamps.joined(ps), (175 if ps[0].middle[1] < -20 else 145) * len(ps), color=WHITE, toward=-Z, sizes=(.4, 6.5), cone=150, alert="dim")
for p in downward(room_lamps.glowing("Gates", "Cabin light")):
    lamps.add("Gate", p, 22, color=WHITE, toward=-Z, sizes=(.05, 1.4), cone=120, power_loss="dim")
lamps.add("Desk", room_lamps.round_(room_lamps.joined(downward(room_lamps.glowing("Desk", "Cabin light"))), 1, (5.2, -13.4)), 95, color=WHITE, toward=-Z, sizes=(2.6, 2.6), cone=120, power_loss="dim")
lamps.add("Tree", room_lamps.round_(room_lamps.joined(downward(room_lamps.glowing("Tree_Bed", "Cabin light"))), 1, (-5.4, -11.6)), 270, color=(1, .88, .72), toward=-Z, sizes=(3.6, 3.6), cone=130)
for p in downward(room_lamps.glowing("Pendants", "Cabin light")):
    lamps.add("Rest", p, 95, color=WARM, toward=-Z, sizes=(.46, .46), cone=150, alert="dim")
for p in room_lamps.glowing("Signs", "Emergency light"):
    lamps.add("Emergency", p, 40, toward=lambda q: (-q.middle[0], -14.5 - q.middle[1], 3), **battery)
kit.seats()
lamps.report()
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "open_door_arrivals.blend"))
kit.export(root, os.path.join(OUT, "open_door_arrivals.glb"))
