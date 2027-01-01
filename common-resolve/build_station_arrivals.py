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
from mathutils import Matrix, Vector  # noqa: E402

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
GATE = -18.6                                     # the line of the gates
GATES = ((-4.2, 1.5), (0.0, 2.2), (4.2, 1.5))    # the middle one is wide enough for a stretcher
rng = random.Random(5)
RZ = kit.RZ

kit.start()
layers.begin(20, stop=not FAST)
root = kit.new_root("OpenDoorArrivals")
folder = os.path.join(OUT, "pictures")
os.makedirs(folder, exist_ok=True)
sheet_file = os.path.join(folder, "arrivals_sheet.jpg")
if not os.path.exists(sheet_file) or os.path.getmtime(sheet_file) < os.path.getmtime(os.path.join(HERE, "arrivals_pictures.py")):
    subprocess.run(["python", os.path.join(HERE, "arrivals_pictures.py"), folder], check=True)
import station_kit as st  # noqa: E402

st.pictures(sheet_file, {k: (x, y * 2, w, h * 2) for k, (x, y, w, h) in pics.RECTS.items()}, "Arrivals")       # the sheet is half as high as it is wide, and the kit counts in a square one
from station_kit import B, BZ, D, EARTH, GREYC, L, P, PLAIN, S, STEEL, STONE, WOOD, WOODP, bag, hard, lamp_box, looking, plant  # noqa: E402

LIT = kit.LIT
WOODF = st.dressed("Wood floor", "wood", (.125, .080, .048), .60)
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
for x0, x1, m in ((-W, -1.56, WOODF), (1.56, W, kit.DECK)):        # cool before the gates, and behind them wood on the side where people rest
    kit.sheet(b, [(x0, BOW), (x1, BOW), (x1, GATE), (x0, GATE)], 0, kit.INLAY, step=1.6)
    kit.sheet(b, [(x0, GATE), (x1, GATE), (x1, STERN), (x0, STERN)], 0, m, step=1.6)
kit.sheet(b, [(-1.5, BOW), (1.5, BOW), (1.5, STERN), (-1.5, STERN)], 0, STONE, step=1.5)
for s in (-1, 1):
    box(b, T3(s * 1.53, (BOW + STERN) / 2, -.002), (.06, STERN - BOW, .012), BZ)
for i in range(13):
    box(b, T3(0, BOW + 1.46 * i + .7, .0015), (3.0, .010, .005), D)
floor_ = finish(b, "Floor", recalc=False)
hard("Floor", T3(0, (BOW + STERN) / 2, -.1), (2 * W + .2, STERN - BOW + .2, .2))

# ================================================================ walls
WALLS = {"Bow": (looking((0, BOW, 0), Y), W, [(0, 2.4)]), "Stern": (looking((0, STERN, 0), -Y), W, [(0, 2.4)]),
         "Port": (looking((W, (BOW + STERN) / 2, 0), -X), (STERN - BOW) / 2, [(None, 1.8)]), "Starboard": (looking((-W, (BOW + STERN) / 2, 0), X), (STERN - BOW) / 2, [])}
DOOR_Y = -15.0
b = bmesh.new()
lay, drawn = b.loops.layers.uv.verify(), b.faces.layers.int.new("drawn")
for name, (F, half, holes) in WALLS.items():
    holes = [((F.inverted() @ Vector((W, DOOR_Y, 0))).x if c is None else c, w) for c, w in holes]
    WALLS[name] = F, half, holes
    warm = WOODP if name == "Starboard" else L
    rows = [(0, -.012, D), (.12, -.012, D), (.126, 0, B), (.94, 0, BZ), (.955, -.018, BZ), (.985, -.018, BZ), (1.0, 0, warm), (2.28, 0, warm), (3.24, 0, D), (3.255, .012, D), (3.275, .012, D), (3.29, 0, P), (H, 0, None)]
    cols = {-half, half}
    for c, w in holes:
        cols |= {c - w / 2 - .1, c + w / 2 + .1}
    cols = sorted({round(c, 4) for c in cols})
    cols = sorted({*cols, *[round(x0 + (x1 - x0) * i / max(1, round((x1 - x0) / 1.5)), 4) for x0, x1 in zip(cols, cols[1:]) for i in range(max(1, round((x1 - x0) / 1.5)))]})
    for x0, x1 in zip(cols, cols[1:]):
        for (z0, y0, m), (z1, y1, _) in zip(rows, rows[1:]):
            if z1 <= 2.28 and any(abs((x0 + x1) / 2 - c) < w / 2 + .09 for c, w in holes):
                continue
            f = b.faces.new([b.verts.new(F @ Vector(q)) for q in ((x0, y0, z0), (x1, y0, z0), (x1, y1, z1), (x0, y1, z1))])
            f.material_index, f[drawn] = m, 1
            for lo, q in zip(f.loops, ((x0, z0), (x1, z0), (x1, z1), (x0, z1))):
                lo[lay].uv = q
    edges = [-half] + [e for c, w in holes for e in (c - w / 2 - .1, c + w / 2 + .1)] + [half]
    for x0, x1 in zip(edges[::2], edges[1::2]):
        hard("Wall", F @ T3((x0 + x1) / 2, .1, H / 2), (x1 - x0, .2, H))
    for c, w in holes:
        hard("Wall", F @ T3(c, .1, (H + 2.3) / 2), (w + .2, .2, H - 2.3))
bmesh.ops.remove_doubles(b, verts=b.verts, dist=1e-5)
walls_ = finish(b, "Walls", recalc=False)
b = bmesh.new()                                  # ribs that carry the ceiling, and the joints between the plates
for name, (F, half, holes) in WALLS.items():
    n = round(2 * half / 3)
    for i in range(n + 1):
        x = -half + 2 * half * i / n
        y = (F @ Vector((x, 0, 0))).y
        if name in ("Port", "Starboard") and any(abs(y - c) < w for c, w in dict(Port=((DOOR_Y, 1.6), (-8.4, 1.2), (-21.5, 1.95)), Starboard=((-13.9, 2.3), (-10.3, .95), (-7.4, 1.15)))[name]):
            continue                             # a sign, a shelf or a door is there
        if name == "Stern" and 3.5 < abs(x) < 7.0:
            continue
        if i in (0, n) or any(abs(x - c) < w / 2 + .35 for c, w in holes) or abs((F @ Vector((x, 0, 0))).y - GATE) < .5:
            continue
        rounded(b, F @ T3(x, -.055, H / 2), (.22, .15, H), P, .02, 2)
        rounded(b, F @ T3(x, -.072, .13), (.26, .19, .28), S, .012, 1)
finish(b, "Ribs")
kit.door("Door_19", WALLS["Bow"][0] @ T3(0, .10, 0), 2.4, 2.2, .20, "street")
kit.door("Door_20", WALLS["Stern"][0] @ T3(0, .20, 0), 2.4, 2.2, .40, "street")
kit.door("Door_22", WALLS["Port"][0] @ T3(WALLS["Port"][2][0][0], .15, 0), 1.8, 2.2, .30, "street")

# ================================================================ ceiling: beams across the hall, long lights between them, and a ring of light over the place to wait
b = bmesh.new()
kit.sheet(b, [(-W, BOW), (W, BOW), (W, STERN), (-W, STERN)], H, PLAIN, up=False, step=2.0)
finish(b, "Ceiling", recalc=False)
b = bmesh.new()
BEAMS = (-22.6, -20.2, -16.6, -13.6, -10.6, -7.6)
for y in BEAMS:
    rounded(b, T3(0, y, H - .12), (2 * W - .02, .30, .26), P, .03, 2)
    rounded(b, T3(0, y, H - .255), (2 * W - .4, .09, .02), S, .005, 1)
finish(b, "Ceiling_Beams")
b = bmesh.new()
for y, rows_ in ((-21.4, (-8, -4, 0, 4, 8)), (-15.1, (-8, -4, 0, 4, 8)), (-12.1, (-8, 0, 4, 8)), (-9.1, (-8, 0, 4, 8)), (-6.3, (-8, -4, 0, 4, 8))):
    for x in rows_:
        lamp_box(b, T3(x, y, H) @ Matrix.Rotation(math.pi, 4, "X"), 2.9, .26, LIT, S, .06)
finish(b, "Ceiling_Lights")
hard("Ceiling", T3(0, (BOW + STERN) / 2, H + .1), (2 * W + .2, STERN - BOW + .2, .2))

# ================================================================ the gates: nobody is stopped by a wall here. One sees the whole hall through glass before one walks in
b = bmesh.new()
glass = bmesh.new()
for x, w in GATES:
    for s in (-1, 1):
        rounded(b, T3(x + s * (w / 2 + .17), GATE, 1.55), (.34, 1.10, 2.72), P, .07, 4)
        rounded(b, T3(x + s * (w / 2 + .17), GATE, .10), (.38, 1.14, .20), S, .03, 2)
        rounded(b, T3(x + s * (w / 2 - .002), GATE, 1.50), (.012, .07, 2.20), kit.SIGNAL, .004, 1)
        for y in (-.30, .30):
            rounded(b, T3(x + s * (w / 2 - .002), GATE + y, 1.45), (.010, .012, 2.5), S, .003, 1)
    rounded(b, T3(x, GATE, 3.02), (w + .68, 1.10, .26), P, .07, 4)
    rounded(b, T3(x, GATE, 2.886), (w - .1, .30, .014), LIT, .004, 1)
    hard("Gate", T3(x, GATE, 3.02), (w + .68, 1.1, .26))
    for s in (-1, 1):
        hard("Gate", T3(x + s * (w / 2 + .17), GATE, 1.45), (.34, 1.1, 2.9))
ends = [-W] + [e for x, w in GATES for e in (x - w / 2 - .34, x + w / 2 + .34)] + [W]
for x0, x1 in zip(ends[::2], ends[1::2]):        # between them a low wall with a rail, and glass above it
    c, w = (x0 + x1) / 2, x1 - x0
    rounded(b, T3(c, GATE, .53), (w, .16, .82), B, .015, 1)
    rounded(b, T3(c, GATE, .07), (w, .20, .14), D, .01, 1)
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
rounded(b, C @ T3(0, 0, .06), (3.2, .54, .12), D, .01, 1)
rounded(b, C @ T3(0, -.32, .78), (3.3, .02, .03), BZ, .006, 1)
hard("Counter", C @ T3(0, 0, .5), (3.5, .78, 1.0))
finish(b, "Weapons_Counter")
Q = WALLS["Starboard"][0]
sx = lambda y: (Q.inverted() @ Vector((-W, y, 0))).x              # noqa: E731
st.settle(Q @ T3(sx(-22.0), -.55), 4, kit.CLOTH)
bag("case", T3(-10.9, -20.3) @ RZ(70))
bag("trolley", T3(-10.8, -19.45) @ RZ(90))

# ================================================================ behind the gates: somebody who knows what comes next, at a round desk that one sees from the door
b = bmesh.new()
C = Matrix.Translation((5.2, -13.4, 0))
arc = (math.radians(95), math.radians(395))
revolve(b, [(1.20, .05), (1.55, .05), (1.55, .12), (1.66, .12), (1.66, .98), (1.20, .98)], [D, D, B, B, B, S], C, 64, arc=arc, exact=True)
revolve(b, [(1.14, .98), (1.74, .98), (1.76, 1.00), (1.74, 1.03), (1.14, 1.03)], WOODP, C, 64, arc=arc, exact=True)
revolve(b, [(1.665, .80), (1.685, .80), (1.685, .83), (1.665, .83)], BZ, C, 64, arc=arc, exact=True)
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
revolve(b, [(1.88, .42), (1.92, .43), (1.92, .47), (1.88, .48), (1.44, .48), (1.44, .42)], WOODP, M, 72, exact=True)
for k in range(10):
    rounded(b, M @ Matrix.Rotation(math.tau * k / 10, 4, "Z") @ T3(1.64, 0, .30), (.44, .05, .24), S, .008, 1)
for k in range(8):
    t = math.tau * k / 8 + .2
    d_ = Vector((math.cos(t), math.sin(t), 0))
    kit.SEATS.append((c + d_ * 1.68, d_, None))
revolve(b, [(2.0, H - .74), (2.36, H - .74), (2.40, H - .69), (2.34, H - .52), (2.02, H - .52), (1.96, H - .69)], [D, S, S, S, S, S], M, 72, exact=True)        # its light, and everybody's who sits below
revolve(b, [(2.05, H - .755), (2.31, H - .755), (2.31, H - .735), (2.05, H - .735)], kit.COOL, M, 72, exact=True)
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
for j, z in enumerate((.318, .818, 1.318)):
    for i in range(9):
        if rng.random() < .12:
            continue
        x = -1.95 + .487 * i
        if abs(abs(x) - .75) < .17:
            continue
        for k in range(rng.randint(2, 4)):
            rounded(b, F @ T3(x + rng.uniform(-.01, .01), -.30, z + .045 + .085 * k) @ RZ(rng.uniform(-3, 3)), (.38, .42, .078), (kit.BLANKET, GREYC, kit.CLOTH)[(i // 2 + j) % 3], .034, 3)
sign(b, F @ facing((0, -.0, 2.62), -Y), "Take what you need", 2.4)
hard("Shelf", F @ T3(0, -.3, 1.0), (4.5, .56, 2.0))
G = Q @ T3(sx(-10.3), 0, 0)
kit.water(b, G)
sign(b, G @ facing((0, 0, 2.62), -Y), "Drinking water", 1.5)
hard("Water", G @ T3(0, -.18, .8), (.4, .36, .5))
G = Q @ T3(sx(-7.4), 0, 0)
rounded(b, G @ T3(0, -.45, .40), (2.1, .78, .10), S, .03, 2)
kit.cushion(b, G @ T3(0, -.45, .455), 2.0, .72, .10, kit.SOFT, .02, 3, 18, 10, .24)
for x in (-.85, .85):
    rounded(b, G @ T3(x, -.45, .18), (.07, .60, .36), S, .01, 1)
sign(b, G @ facing((0, 0, 2.62), -Y), "First aid", 1.5)
hard("Cot", G @ T3(0, -.45, .28), (2.1, .8, .56))
finish(b, "Care")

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
finish(b, "Port_Side")
for s in (-1, 1):
    for y, t in ((-2.1, 180), (-.42, 0)):
        st.settle(F @ T3(s * 1.45, y) @ RZ(t), 1, kit.CLOTH)
for x in (-2.9, 2.9):
    st.settle(T3(x * 1.8, -6.1), 4, kit.CLOTH)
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
for name, ys in (("Port", (-19.6, -11.6)), ("Starboard", (-16.9, -5.9))):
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
    lamps.add("Hall", room_lamps.joined(ps), 80 * len(ps), color=WHITE, toward=-Z, sizes=(.4, 6.5), cone=150, alert="dim")
for p in downward(room_lamps.glowing("Gates", "Cabin light")):
    lamps.add("Gate", p, 42, color=WHITE, toward=-Z, sizes=(.3, 1.6), cone=120, power_loss="dim")
lamps.add("Desk", room_lamps.round_(room_lamps.joined(downward(room_lamps.glowing("Desk", "Cabin light"))), 1, (5.2, -13.4)), 170, color=WHITE, toward=-Z, sizes=(2.6, 2.6), cone=120, power_loss="dim")
lamps.add("Tree", room_lamps.round_(room_lamps.joined(downward(room_lamps.glowing("Tree_Bed", "Work light"))), 1, (-5.4, -11.6)), 300, color=(.92, .96, 1), toward=-Z, sizes=(3.6, 3.6), cone=130)
for p in room_lamps.glowing("Signs", "Emergency light"):
    lamps.add("Emergency", p, 40, toward=lambda q: (-q.middle[0], -14.5 - q.middle[1], 3), **battery)
kit.seats()
lamps.report()
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "open_door_arrivals.blend"))
kit.export(root, os.path.join(OUT, "open_door_arrivals.glb"))
