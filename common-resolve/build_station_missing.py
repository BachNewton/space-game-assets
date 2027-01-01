"""The Register of the Missing on the station Open Door: a card for everybody who is lost or taken, of any people, and the officers who look for them.

    python tools/run_blender.py --shape common-resolve/build_station_missing.py <folder>      writes open_door_missing.glb

Axes as in the station: bow -Y, port +X, up +Z, with the origin on the floor under the middle of the station; Ship_Origin says where the station's own origin lies.
The cards stand by people, and each people has a bay as wide as every other's, under its own name. From the door the bays run clockwise through the alphabet. A card that is gone left its place open: its name stands on
the wall beside the window, under Found. The window looks along berth 1, where those who are found come in. Its panes belong to open_door.glb.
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
from mathutils import Matrix, Vector  # noqa: E402

import interior_kit as kit  # noqa: E402
import layers  # noqa: E402
import missing_pictures as pics  # noqa: E402
import room_lamps  # noqa: E402
import solid_room  # noqa: E402
from interior_kit import T3, X, Y, Z, box, empty, facing, finish, flat_at, loft, revolve, rounded, sweep  # noqa: E402

A = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = os.path.abspath(A[0]) if A else HERE
FAST = "fast" in A
H, DOOR_Y, LOW = 4.0, -15.0, 3.0                 # LOW: the ceiling over the seats at the window
RZ = kit.RZ
rng = random.Random(11)

kit.start()
layers.begin(20, stop=not FAST)
root = kit.new_root("OpenDoorMissing")
folder = os.path.join(OUT, "pictures")
os.makedirs(folder, exist_ok=True)
files = [os.path.join(folder, f) for f in ("missing_sheet.jpg", "missing_cards_1.jpg", "missing_cards_2.jpg")]
if any(not os.path.exists(f) or os.path.getmtime(f) < os.path.getmtime(os.path.join(HERE, "missing_pictures.py")) for f in files):
    subprocess.run(["python", os.path.join(HERE, "missing_pictures.py"), folder], check=True)
import station_kit as st  # noqa: E402

st.pictures(files[0], {k: (x, y * 4, w, h * 4) for k, (x, y, w, h) in pics.RECTS.items()}, "Register")        # a quarter as high as it is wide, and the kit counts in a square
from station_kit import B, BZ, D, GREYC, L, P, PLAIN, S, STEEL, WOOD, WOODP, hard, lamp_box, looking, plant  # noqa: E402

LIT = kit.LIT
WOODF = st.dressed("Wood floor", "wood", (.125, .080, .048), .60)
CARPET = st.dressed("Blue carpet", "cloth", (.030, .052, .095), .95)
FELT = st.dressed("Card wall", "cloth", (.018, .030, .058), .95)
CARDS = []
for n in (1, 2):
    k = kit.add(kit.material(f"Cards {n}", (.5, .5, .5), 0, .85))
    kit.picture(k, bpy.data.images.load(files[n]), "Base Color")
    CARDS.append(k)
SHAPE = {k: w / h for k, (x, y, w, h) in pics.RECTS.items()}


def sign(bm, m, name, w, frame_=S, both=False):
    h = w / SHAPE[name]
    rounded(bm, m @ T3(0, 0, .012), (w + .05, h + .05, .024), frame_, .008)
    st.shown(lambda: kit.middle(bm, m @ T3(0, 0, .024), w, h, name, r=.012, rim=.008, high=.008, mat=frame_), st.SIGNP)
    if both:
        sign(bm, m @ T3(0, 0, -.001) @ Matrix.Rotation(math.pi, 4, "Y"), name, w, frame_)


# ================================================================ the plan: the room, and a bay before the window that reaches to the hull
at = lambda a, r: Vector((r * math.sin(math.radians(a)), -r * math.cos(math.radians(a)), 0))        # noqa: E731
V = [Vector((*p, 0)) for p in ((12.3, -9), (29.92, -8.86), (28.04, -13.68), (25.24, -18.34), (21.67, -22.44), (17.45, -25.87), (12.3, -28.68))]


def on_side(a, p, q):
    """Where the line of sight at azimuth a crosses the side from p to q."""
    d, e = at(a, 1), q - p
    t = (p.x * d.y - p.y * d.x) / (e.y * d.x - e.x * d.y)
    return p + e * t


A0, A1, REACH = 45.3, 29.9, 33.56
BAY = [on_side(A0, V[3], V[4]), at(A0, REACH), at((A0 + A1) / 2, REACH + .03), at(A1, REACH), on_side(A1, V[5], V[6])]
ROOM = V[:4] + [BAY[0], BAY[4], V[6]]
MID = Vector((19.9, -16.0, 0))
SIDES = {"Back": (V[0], V[1]), "Port_1": (V[1], V[2]), "Port_2": (V[2], V[3]), "Found": (V[3], BAY[0]), "Corner": (BAY[4], V[6]), "West": (V[6], V[0]),
         "Bay_Port": (BAY[0], BAY[1]), "Window_2": (BAY[1], BAY[2]), "Window_1": (BAY[2], BAY[3]), "Bay_Starboard": (BAY[3], BAY[4])}
WALLS = {}
for name, (p, q) in SIDES.items():
    n = Z.cross(q - p).normalized()
    n = -n if (MID - (p + q) / 2).dot(n) < 0 else n
    WALLS[name] = looking((p + q) / 2, n), (q - p).length / 2
xat = lambda name, p: (WALLS[name][0].inverted() @ Vector(p)).x        # noqa: E731

# ================================================================ floor and ceiling
b = bmesh.new()
xy = lambda ps: [(p.x, p.y) for p in ps]         # noqa: E731
kit.sheet(b, xy(ROOM), 0, CARPET, step=1.6)
kit.sheet(b, xy(BAY), 0, WOODF, step=1.6)
F0 = looking((BAY[0] + BAY[4]) / 2, at(37.6, -1))
box(b, F0 @ T3(0, 0, -.002), ((BAY[0] - BAY[4]).length, .07, .012), BZ)
finish(b, "Floor", recalc=False)
for k, ring in enumerate((ROOM[:4] + ROOM[4:], BAY)):
    kit.convex(f"Collision_Floor_{k + 1:02d}", [p + Z * z for p in ring for z in (0, -.2)])
b = bmesh.new()
kit.sheet(b, xy(ROOM), H, PLAIN, up=False, step=1.6)
kit.sheet(b, xy(BAY), LOW, WOODP, up=False, step=1.6)
f = b.faces.new([b.verts.new(p + Z * z) for p, z in ((BAY[4], LOW), (BAY[0], LOW), (BAY[0], H), (BAY[4], H))])        # the step between the two
f.material_index = L
finish(b, "Ceiling", recalc=False)
for k, (ring, z) in enumerate(((ROOM, H), (BAY, LOW))):
    kit.convex(f"Collision_Ceiling_{k + 1:02d}", [p + Z * (z + q) for p in ring for q in (0, .2)])

# ================================================================ walls
HOLES = {"West": [(xat("West", (12.3, DOOR_Y, 0)), 2.0, 0, 2.3)]}
for name, a in (("Window_1", 32.45), ("Window_2", 42.55)):
    HOLES[name] = [(xat(name, at(a, 33.6)), 1.90, .72, 2.48)]
b = bmesh.new()
lay, drawn = b.loops.layers.uv.verify(), b.faces.layers.int.new("drawn")
for name, (F, half) in WALLS.items():
    top = LOW if name.startswith(("Bay", "Window")) else H
    upper = L
    rows = [(0, -.012, D), (.12, -.012, D), (.126, 0, WOOD if top == H else WOODP), (.50, 0, BZ), (.515, -.014, BZ), (.535, -.014, BZ), (.55, 0, upper), (.72, 0, upper), (2.30, 0, upper), (2.48, 0, upper), (top, 0, None)]
    holes = HOLES.get(name, [])
    cols = sorted({round(c, 4) for c in (-half, half, *[c + s * w / 2 for c, w, _, _ in holes for s in (-1, 1)])})
    cols = sorted({*cols, *[round(x0 + (x1 - x0) * i / max(1, round((x1 - x0) / 1.5)), 4) for x0, x1 in zip(cols, cols[1:]) for i in range(max(1, round((x1 - x0) / 1.5)))]})
    for x0, x1 in zip(cols, cols[1:]):
        for (z0, y0, m), (z1, y1, _) in zip(rows, rows[1:]):
            if any(abs((x0 + x1) / 2 - c) < w / 2 - .001 and lo - .001 <= z0 and z1 <= hi + .001 for c, w, lo, hi in holes):
                continue
            f = b.faces.new([b.verts.new(F @ Vector(q)) for q in ((x0, y0, z0), (x1, y0, z0), (x1, y1, z1), (x0, y1, z1))])
            f.material_index, f[drawn] = m, 1
            for lo_, q in zip(f.loops, ((x0, z0), (x1, z0), (x1, z1), (x0, z1))):
                lo_[lay].uv = q
    edges = [-half] + [e for c, w, lo, hi in holes for e in (c - w / 2, c + w / 2)] + [half]
    for x0, x1 in zip(edges[::2], edges[1::2]):
        if x1 - x0 > .02:
            hard("Wall", F @ T3((x0 + x1) / 2, .1, top / 2), (x1 - x0, .2, top))
    for c, w, lo, hi in holes:
        hard("Wall", F @ T3(c, .1, (top + hi) / 2), (w, .2, top - hi))
        if lo:
            hard("Wall", F @ T3(c, .1, lo / 2), (w, .2, lo))
            hard("Pane", F @ T3(c, .2, (lo + hi) / 2), (w, .05, hi - lo))
            for q, size in ((T3(c, .05, lo - .035), (w + .24, .30, .07)), (T3(c, .05, hi + .035), (w + .24, .20, .07)), (T3(c - w / 2 - .035, .05, (lo + hi) / 2), (.07, .20, hi - lo)), (T3(c + w / 2 + .035, .05, (lo + hi) / 2), (.07, .20, hi - lo))):
                rounded(b, F @ q, size, WOODP, .014, 2)
bmesh.ops.remove_doubles(b, verts=b.verts, dist=1e-5)
finish(b, "Walls", recalc=False)
kit.door("Door_22", WALLS["West"][0] @ T3(HOLES["West"][0][0], .15, 0), 1.8, 2.2, .30, "street")

# ================================================================ the cards
CARD_W, CARD_H, PITCH_X, PITCH_Z, FOOT, ROWS = .150, .0656, .157, .0745, .66, 25
stock, first = pics.order(), {}
for i, (p, _) in enumerate(stock):
    first.setdefault(p, i)
OPEN = {"selvane": .90, "joined": .985, "kesh": .30, "idrin": .72, "likewise": .62, "tender": .66, "human": .04, "stelk": .0}       # how much of a bay is empty. The Stelk file is complete, line by line
PER = pics.COLS * pics.LINES


def card(bm, m, i):
    """Card i of the two sheets, leaning on its rail. m: the middle of its foot, Z out, Y up."""
    n, i = divmod(i, PER)
    c, r = i % pics.COLS, i // pics.COLS
    m = m @ Matrix.Rotation(math.radians(-4 + rng.uniform(-1.2, 1.2)), 4, "X") @ Matrix.Rotation(math.radians(rng.gauss(0, .5)), 4, "Z")
    pts = [m @ Vector((x * CARD_W / 2, y, z)) for z in (.0012, 0) for x, y in ((-1, 0), (1, 0), (1, CARD_H), (-1, CARD_H))]
    vs = [bm.verts.new(p) for p in pts]
    for k, q in enumerate(((0, 1, 2, 3), (4, 5, 1, 0), (5, 6, 2, 1), (6, 7, 3, 2), (7, 4, 0, 3))):
        f = bm.faces.new([vs[j] for j in q])
        f.material_index, f[bm.faces.layers.int["drawn"]] = CARDS[n], 1
        for lo, (u, v) in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1)) if k == 0 else ((.5, .9),) * 4):
            lo[bm.loops.layers.uv.verify()].uv = (c + .01 + .98 * u) * pics.CARD[0] / pics.SIZE, 1 - (r + 1 - .01 - .98 * v) * pics.CARD[1] / pics.SIZE


def bay(name, people, F, w, rows=ROWS, head=True):
    """One people's part of the wall. F: on the floor in its middle, -Y into the room. Returns how many cards it holds."""
    b = bmesh.new()
    for s in (-1, 1):
        rounded(b, F @ T3(s * (w / 2), -.075, 1.50), (.07, .15, 1.94), WOOD, .012, 2)
    top = FOOT + rows * PITCH_Z
    rounded(b, F @ T3(0, -.012, 1.58), (w - .07, .020, 2.00), FELT, .004, 1)
    rounded(b, F @ T3(0, -.155, .575), (w + .07, .31, .035), WOOD, .010, 2)        # the shelf, where people leave what they bring
    rounded(b, F @ T3(0, -.09, 2.575), (w + .07, .20, .05), WOOD, .010, 2)
    for i in range(3):                           # the files themselves, under the shelf
        q = F @ T3((i - 1) * (w - .05) / 3, -.13, .335)
        rounded(b, q, ((w - .05) / 3 - .02, .24, .40), WOOD, .008, 2)
        kit.pull(b, q @ facing((0, -.12, .06), -Y), .20, .007, .030)
    rounded(b, F @ T3(0, -.11, .065), (w, .20, .13), D, .006, 1)
    if head:
        sign(b, F @ facing((0, -.0005, 2.875), -Y), "name_" + people, 1.40, BZ)
    n = int((w - .10) / PITCH_X)
    for j in range(rows):
        z = top - (j + 1) * PITCH_Z
        box(b, F @ T3(0, -.031, z - .003), (w - .08, .018, .005), BZ)
        box(b, F @ T3(0, -.039, z + .002), (w - .08, .0015, .007), BZ)
    finish(b, name)
    b = bmesh.new()
    b.loops.layers.uv.verify()
    b.faces.layers.int.new("drawn")
    held, count, gap, k = 0, pics.COUNT.get(people, 200), OPEN.get(people, .10), 0
    for j in range(rows):
        for i in range(n):
            if people == "kesh":                 # they stand by twelves, and the place of somebody who is gone stays open
                empty_ = i % 13 == 12 or j % 2 == 1 and rng.random() < .5 or rng.random() < .22
            elif gap > .5:                       # a short list, from the top
                empty_ = j * n + i > rows * n * (1 - gap) or rng.random() < .06
            else:
                empty_ = rng.random() < gap
            if people == "found":
                empty_ = j > rows * .78 or rng.random() < .10
            if empty_:
                continue
            at_ = rng.randrange(len(stock)) if people == "found" else first[people] + k % count
            card(b, F @ facing(((i - (n - 1) / 2) * PITCH_X + rng.gauss(0, .0015), -.0315, top - (j + 1) * PITCH_Z), -Y), at_)
            k, held = k + 1, held + 1
    finish(b, name.replace("Bay", "Cards"), recalc=False)
    hard("Shelf", F @ T3(0, -.155, .30), (w + .07, .31, .60))
    return held


def along(wall, x0, x1, n):
    """n bays of one width between two places on a wall, in X of the wall."""
    w = (x1 - x0) / n
    return [(WALLS[wall][0] @ T3(x0 + w * (i + .5), 0, 0), w) for i in range(n)]


x_ = HOLES["West"][0][0]
h_ = {k: v[1] for k, v in WALLS.items()}
places = along("West", x_ + 1.35, h_["West"] - .42, 2) + along("Back", -h_["Back"] + .42, h_["Back"] - .42, 7) + along("Port_1", -h_["Port_1"] + .42, h_["Port_1"] - .30, 2) + along("Port_2", -h_["Port_2"] + .30, h_["Port_2"] - .30, 2) \
    + along("West", x_ - 1.35 - 7.05, x_ - 1.35, 3)
total = 0
for people, (F, w) in zip(pics.PEOPLES, places):
    total += bay(f"Bay_{people.title()}", people, F, w)
found = bay("Bay_Found", "found", WALLS["Found"][0], 2 * h_["Found"] - .60, head=False)
print("CARDS", total, "missing,", found, "found,", len(places), "bays", [round(w, 2) for _, w in places])
b = bmesh.new()
sign(b, WALLS["Found"][0] @ facing((0, -.0005, 2.87), -Y), "Found", 1.85, BZ)
M = facing((17.9, MID.y + .6, 3.50), (-1, -.05, 0))        # over the table, across the way in
sign(b, M, "LOOKING", 4.2, BZ)
sign(b, M @ T3(0, 0, -.045) @ Matrix.Rotation(math.pi, 4, "Y"), "LOOKING", 4.2, BZ)
rounded(b, M @ T3(0, 0, -.022), (4.25, .73, .030), WOOD, .008, 2)
for s in (-1, 1):
    sweep(b, [M @ Vector((s * 1.8, .30, -.01)), M @ Vector((s * 1.8, H - 3.50, -.01))], .012, BZ, 10)
sign(b, WALLS["West"][0] @ facing((x_, 0, 2.66), -Y), "Arrivals", 1.7)
finish(b, "Signs")

# a strip of light over every row of bays: one reads here, and doesn't look for the switch
b = bmesh.new()
STRIPS = [("West", x_ + 1.35, h_["West"] - .42), ("Back", -h_["Back"] + .42, h_["Back"] - .42), ("Port_1", -h_["Port_1"] + .42, h_["Port_1"] - .30), ("Port_2", -h_["Port_2"] + .30, h_["Port_2"] - .30), ("Found", -h_["Found"] + .30, h_["Found"] - .30), ("West", x_ - 8.40, x_ - 1.35)]
for wall, x0, x1 in STRIPS:
    F = WALLS[wall][0] @ T3((x0 + x1) / 2, -.82, 3.24)
    n = round((x1 - x0) / 2.5)
    rounded(b, F, (x1 - x0, .10, .07), S, .012, 2)
    for i in range(n):
        u = (x1 - x0) / n
        box(b, F @ T3(-(x1 - x0) / 2 + u * (i + .5), .0, -.036), (u - .10, .06, .006), LIT)
    for i in range(n + 1):
        x = -(x1 - x0) / 2 + .06 + (x1 - x0 - .12) * i / n
        sweep(b, [F @ Vector((x, 0, .03)), F @ Vector((x, 0, H - 3.24))], .009, S, 8)
finish(b, "Card_Lights")
b = bmesh.new()                                  # and a calm light over the floor between them
for x, y in ((16.0, -18.9), (16.0, -11.9), (19.6, -11.9), (23.2, -11.9), (24.6, -15.2), (16.6, -22.6), (20.4, -20.9)):
    lamp_box(b, T3(x, y, H) @ Matrix.Rotation(math.pi, 4, "X"), 1.9, .30, LIT, S, .06)
finish(b, "Ceiling_Lights")

# ================================================================ the table in the middle: officers and those who wait sit at the same one
b = bmesh.new()
T = Matrix.Translation(MID + Vector((.6, .2, 0))) @ RZ(-52)
oval = lambda g, z: [T @ Vector((math.copysign(abs(math.cos(t)) ** .72, math.cos(t)) * (2.15 + g), math.copysign(abs(math.sin(t)) ** .72, math.sin(t)) * (.78 + g), z)) for t in [math.tau * i / 72 for i in range(72)]]       # noqa: E731
loft(b, [oval(g, z) for g, z in ((-.06, .700), (-.008, .706), (0, .716), (0, .738), (-.006, .746), (-.02, .750))], WOODP)
loft(b, [oval(g, z) for g, z in ((-.30, .60), (-.30, .699))], WOOD)
for x in (-1.25, 1.25):
    loft(b, [[T @ Vector((x + u * kx, v * ky, z)) for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for z, kx, ky in ((0, .16, .42), (.03, .16, .42), (.05, .10, .36), (.60, .07, .30))], S)
finish(b, "Table")
hard("Table", T @ T3(0, 0, .375), (4.1, 1.45, .75))
for s in (-1, 1):
    for x in (-1.35, -.45, .45, 1.35):
        st.settle(T @ T3(x, s * 1.12) @ RZ(0 if s > 0 else 180), 1, kit.CLOTH)
b = bmesh.new()                                  # a ring of light over it, low enough to gather people
for r in (1.75,):
    C = T @ T3(0, 0, 0)
    revolve(b, [(r - .13, 2.90), (r + .13, 2.90), (r + .16, 2.94), (r + .12, 3.04), (r - .12, 3.04), (r - .16, 2.94)], [D, S, WOOD, WOOD, WOOD, S], C, 72, exact=True)
    revolve(b, [(r - .08, 2.885), (r + .08, 2.885), (r + .08, 2.902), (r - .08, 2.902)], LIT, C, 72, exact=True)
    for k in range(3):
        a = math.tau * k / 3
        sweep(b, [C @ Vector((r * math.cos(a), r * math.sin(a), 3.03)), C @ Vector((r * math.cos(a), r * math.sin(a), H))], .010, S, 8)
finish(b, "Table_Light")

# ================================================================ where one asks: a round table, and a chair beside the officer's, not across from it
b = bmesh.new()
Q = Vector((15.9, -12.4, 0))
R = Matrix.Translation(Q)
revolve(b, [(.62, .70), (.65, .712), (.65, .735), (.63, .75), (0, .75)], WOODP, R, 56, closed=False, exact=True)
revolve(b, [(.32, 0), (.32, .02), (.08, .06), (.05, .12), (.05, .66), (.30, .70)], S, R, 32, closed=False)
d = Vector((-.80, -.60, 0)).normalized()         # towards the door
m = R @ looking(d * .42 + Z * .751, d)
rounded(b, m @ T3(0, .0, .135), (.84, .035, .26), WOOD, .010, 2)
sign(b, m @ facing((0, -.0175, .145), -Y), "Ask for a name", .78, BZ)
finish(b, "Ask_Table")
hard("Ask", R @ T3(0, 0, .375), (1.0, 1.0, .75))
e = Vector((-d.y, d.x, 0))
m = R @ looking(-d * .10 + Z * .751, -d) @ Matrix.Rotation(math.radians(-58), 4, "X")
b = bmesh.new()
loft(b, [kit.ring_of(flat_at(m @ facing((0, 0, .17), -Y) @ T3(-.24, -.149)), 0, .48, 0, .297, g, l, .012) for g, l in ((.018, -.018), (.018, .004), (.014, .008), (.004, .008), (.0, .002))], S, cap=True)
finish(b, "Frame_Register_01")
st.pane("Screen_Register_01", m @ facing((0, -.006, .17), -Y), .48, .297, "FIND", "station_register")
empty("Stand_Clerk_01", Q - d * 1.15 + e * .30, d)
for s in (-1, 1):
    k = (-d * .55 + e * s * .85).normalized()
    st.settle(R @ Matrix.Translation(k * 1.12) @ Matrix((Z.cross(k), k, Z)).transposed().to_4x4() @ RZ(0), 1, kit.CLOTH)

# ================================================================ at the window: who waits for somebody sees them come in
for name, a in (("Window_2", 42.3), ("Window_1", 32.7)):
    F = looking(at(a, 32.0), at(a, 1))
    st.settle(F, 3, kit.CLOTH)
b = bmesh.new()
for a in (37.6,):
    F = looking(at(a, 32.75), at(a, -1))
    revolve(b, [(.30, .44), (.32, .45), (.32, .47), (.30, .48), (0, .48)], WOODP, F, 40, closed=False, exact=True)
    revolve(b, [(.18, 0), (.18, .015), (.05, .04), (.03, .08), (.03, .44), (.15, .44)], S, F, 24, closed=False)
    hard("Low_Table", F @ T3(0, 0, .24), (.55, .55, .48))
finish(b, "Window_Table")
b = bmesh.new()
for a in (41.4, 33.8):
    F = Matrix.Translation(at(a, 32.3) + Z * LOW) @ RZ(a) @ Matrix.Rotation(math.pi, 4, "X")
    lamp_box(b, F, 1.6, .10, LIT, S, .04)
finish(b, "Window_Lights")

# a corner for two, out of everybody's way
E_ = V[6] + Vector((1.55, 2.35, 0))
st.settle(Matrix.Translation((12.3 + .55, -26.35, 0)) @ RZ(90), 2, kit.CLOTH)
F = WALLS["Corner"][0]
st.settle(F @ T3(xat("Corner", V[6]) * .30, -.52), 2, kit.CLOTH)
plant("aspidistra_a", V[6] + Vector((.60, .95, 0)), (.6, 1, 0), "pot_large")
b = bmesh.new()
c = V[6] + Vector((1.9, 2.5, 0))
revolve(b, [(.24, 2.50), (.26, 2.52), (.17, 2.80), (.05, 2.86), (0, 2.86)], [S, B, B, B], Matrix.Translation(c), 40, closed=False, exact=True)
revolve(b, [(0, 2.535), (.19, 2.535), (.19, 2.55), (0, 2.55)], LIT, Matrix.Translation(c), 40, closed=False, exact=True)
sweep(b, [c + Z * 2.85, c + Z * H], .008, S, 8)
finish(b, "Corner_Light")

b = bmesh.new()
for wall, x, z in (("West", x_ + 1.18, 2.98), ("Port_1", h_["Port_1"] - .12, 3.55), ("Corner", -.4, 2.95), ("Back", 0, 3.60)):
    kit.battery(b, WALLS[wall][0] @ facing((x, 0, z), -Y) @ T3(0, 0, .012), .44 if wall in ("Corner", "Back") else .20, .06)
finish(b, "Battery_Lights")
empty("Entry_01", (13.3, DOOR_Y, 0), X)
empty("Ship_Origin", (0, 0, 10.6), (0, -1, 0))
kit.tidy(root)
st.panes()
if not FAST:
    solid_room.close(root, rays=900, also=[Vector((x, y, z)) for x, y in ((14, -12), (14, -20), (16, -25), (20, -12), (25, -12), (22, -18), (20, -24)) for z in (1.7, 3.4)])

# ================================================================ lamps
bpy.context.view_layer.update()
lamps = room_lamps.Lamps(root)
WHITE, battery = (1, .94, .86), dict(color=(.70, .84, 1), normal="off", alert="off", power_loss="on")
downward = lambda ps: [q for q in (p.side((0, 0, -1)) for p in ps) if q.area > .004]     # noqa: E731
for p in downward(room_lamps.glowing("Card_Lights", "Cabin light")):
    lamps.add("Cards", p, 85, color=WHITE, toward=-Z, sizes=(.3, 2.4), cone=150, alert="dim")
for p in downward(room_lamps.glowing("Ceiling_Lights", "Cabin light")):
    lamps.add("Hall", p, 150, color=WHITE, toward=-Z, sizes=(.4, 2.0), cone=150, alert="dim")
lamps.add("Table", room_lamps.round_(room_lamps.joined(downward(room_lamps.glowing("Table_Light", "Cabin light"))), 1, (MID.x + .6, MID.y + .2)), 300, color=WHITE, toward=-Z, sizes=(2.4, 2.4), cone=140, power_loss="dim")
for p in downward(room_lamps.glowing("Window_Lights", "Cabin light")):
    lamps.add("Window", p, 75, color=WHITE, toward=-Z, sizes=(.3, 1.6), cone=130)
for p in downward(room_lamps.glowing("Corner_Light", "Cabin light")):
    lamps.add("Corner", p, 45, color=WHITE, toward=-Z, sizes=(.4, .4), cone=130)
for p in room_lamps.glowing("Battery_Lights", "Emergency light"):
    lamps.add("Emergency", p, 30, toward=lambda q: (MID.x - q.middle[0], MID.y - q.middle[1], -1), **battery)
kit.seats()
lamps.report()
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "open_door_missing.blend"))
kit.export(root, os.path.join(OUT, "open_door_missing.glb"))
