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
import numpy as np  # noqa: E402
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
files = [os.path.join(folder, f) for f in ("missing_sheet.jpg", "missing_cards_1.jpg", "missing_cards_2.jpg", "missing_floor.jpg", "missing_table.jpg")]
made = max(os.path.getmtime(os.path.join(HERE, f)) for f in ("missing_pictures.py", "worn_floor.py"))
if any(not os.path.exists(f) or os.path.getmtime(f) < made for f in files):
    subprocess.run(["python", os.path.join(HERE, "missing_pictures.py"), folder], check=True)
import station_kit as st  # noqa: E402

st.pictures(files[0], {k: (x, y * 4, w, h * 4) for k, (x, y, w, h) in pics.RECTS.items()}, "Register")        # a quarter as high as it is wide, and the kit counts in a square
from station_kit import B, BZ, D, GREYC, L, P, PLAIN, S, STEEL, WOOD, WOODP, hard, lamp_box, looking, plant  # noqa: E402

LIT = kit.LIT
CARPET = st.worn_floor("Worn carpet", "carpet", files[3], pics.FLOOR[0], .95)
TABLETOP = st.worn_floor("Worn tabletop", "wood", files[4], pics.TABLE[0], .5)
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
    n = -n if ((at(37.6, 32) if name.startswith("Bay") else MID) - (p + q) / 2).dot(n) < 0 else n
    WALLS[name] = looking((p + q) / 2, n), (q - p).length / 2
xat = lambda name, p: (WALLS[name][0].inverted() @ Vector(p)).x        # noqa: E731

# ================================================================ floor and ceiling
b = bmesh.new()
xy = lambda ps: [(p.x, p.y) for p in ps]         # noqa: E731
st.lay_floor(b, xy(ROOM), CARPET, pics.FLOOR[1])
kit.sheet(b, xy(BAY), -.009, D, step=3)
SILL = looking((BAY[0] + BAY[4]) / 2, at(37.6, -1))                               # the boards run from the room to the window
inner = [(SILL.inverted() @ p).xy for p in BAY]
if sum(p[0] * q[1] - p[1] * q[0] for p, q in zip(inner, inner[1:] + inner[:1])) < 0:
    inner = inner[::-1]
inner = [tuple(p) for p in inner]
st.boards(b, SILL, min(p[0] for p in inner), max(p[0] for p in inner), min(p[1] for p in inner), max(p[1] for p in inner), lambda x, y: .75 * math.exp(-((abs(x) - .3) / .8) ** 2), rng, inner)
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
x_ = HOLES["West"][0][0]
h_ = {k: v[1] for k, v in WALLS.items()}
FREE_ = {"West": [(-h_["West"] + .04, x_ - 8.50), (x_ - 1.27, x_ - 1.02), (x_ + 1.02, x_ + 1.27)], "Corner": None, "Bay_Port": None, "Bay_Starboard": None, "Window_1": None, "Window_2": None}       # where no cards hang
b = bmesh.new()
trim = bmesh.new()
for name, (F, half) in WALLS.items():
    top = LOW if name.startswith(("Bay", "Window")) else H
    holes = HOLES.get(name, [])
    zones = [(.094, .505, [WOOD] if top == H else [WOODP]), (.545, 2.48, st.ENAMEL), (2.48, top - .01, st.ENAMEL)] if top == H else [(.094, .505, [WOODP]), (.545, top - .01, st.ENAMEL)]
    st.clad(b, F, half, top - .01, zones, holes, rng, near=3.3 if top == H else 2.9)
    low = [(c - w / 2 - .01, c + w / 2 + .01) for c, w, lo, hi in holes if lo < .1]
    for x0, x1 in st.cut([(-half, half)], low):
        st.run(trim, F, x0, x1, [(.014, .505), (0, .505), (-.011, .512), (-.014, .518), (-.014, .532), (-.011, .538), (0, .545), (.014, .545)], BZ)
    if name in FREE_:
        st.skirting(trim, F, st.cut(FREE_[name] or [(-half + .04, half - .04)], low), False)
    edges = [-half] + [e for c, w, lo, hi in holes for e in (c - w / 2, c + w / 2)] + [half]
    for x0, x1 in zip(edges[::2], edges[1::2]):
        if x1 - x0 > .02:
            hard("Wall", F @ T3((x0 + x1) / 2, .1, top / 2), (x1 - x0, .2, top))
    for c, w, lo, hi in holes:
        hard("Wall", F @ T3(c, .1, (top + hi) / 2), (w, .2, top - hi))
        if lo:                                   # a window: a deep frame of wood, a sill pale from the arms of those who wait, and the metal that holds the pane
            hard("Wall", F @ T3(c, .1, lo / 2), (w, .2, lo))
            hard("Pane", F @ T3(c, .2, (lo + hi) / 2), (w, .05, hi - lo))
            rounded(trim, F @ T3(c, .05, lo - .035), (w + .24, .30, .07), WOODP, .014, 3)
            rounded(trim, F @ T3(c, -.060, lo - .034), (w - .30, .075, .0705), st.HANDLED, .014, 3)
            rounded(trim, F @ T3(c, .05, hi + .035), (w + .24, .20, .07), WOODP, .014, 3)
            for s in (-1, 1):
                rounded(trim, F @ T3(c + s * (w / 2 + .035), .05, (lo + hi) / 2), (.07, .20, hi - lo), WOODP, .014, 3)
                rounded(trim, F @ T3(c + s * (w / 2 - .012), .115, (lo + hi) / 2), (.024, .030, hi - lo), S, .006, 2)
                for k in range(5):
                    kit.fastener(trim, F @ facing((c + s * (w / 2 - .012), .100, lo + .15 + (hi - lo - .3) * k / 4), -Y), .005)
            for z in (lo + .012, hi - .012):
                rounded(trim, F @ T3(c, .115, z), (w - .048, .030, .024), S, .006, 2)
finish(b, "Walls", recalc=False)
# what keeps the room running: air outlets, a conduit, and covers over what is behind the wall
for name, x, z in (("Back", -4.4, 3.68), ("Back", 4.4, 3.68), ("West", x_ - 4.9, 3.68), ("West", x_ + 3.3, 3.68), ("Port_1", -.6, 3.68)):
    st.outlet(trim, WALLS[name][0], x, z, .96, .22, 5)
for name, v0, v1 in (("Back", -h_["Back"] + .2, h_["Back"] - .2), ("West", -h_["West"] + .2, h_["West"] - .2), ("Port_1", -h_["Port_1"] + .2, h_["Port_1"] - .2)):
    F = WALLS[name][0]
    for z, r_, mat in ((3.40, .014, S), (3.455, .010, BZ)):
        st.pipe(trim, [F @ Vector((v0, -.046, z)), F @ Vector((v1, -.046, z))], r_, mat, 1.1, F.to_3x3() @ -Y)
    for v in (v0 + .5, (v0 + v1) / 2 + .7, v1 - .5):
        rounded(trim, F @ T3(v, -.036, 3.42), (.16, .070, .16), S, .010, 2)
        kit.fastener(trim, F @ facing((v, -.071, 3.48), -Y), .006)
st.cover(trim, WALLS["Corner"][0], .9, .30, .34, .26, WOOD)
st.cover(trim, WALLS["Bay_Port"][0], 0, 1.55, .34, .46, st.ENAMEL[1])
st.cover(trim, WALLS["Bay_Starboard"][0], 0, 1.55, .34, .46, st.ENAMEL[1])


def across(y):
    """Where the room begins and ends at this y."""
    xs = [p.x + (q.x - p.x) * (y - p.y) / (q.y - p.y) for p, q in zip(ROOM, ROOM[1:] + ROOM[:1]) if (p.y - y) * (q.y - y) < 0]
    return min(xs), max(xs)


for y in (-10.55, -13.6, -17.1, -20.0, -24.3):   # the frames that carry the ceiling
    x0, x1 = across(y)
    st.frame_rib(trim, [Vector((x, y, H - .005)) for x in np.linspace(x0 + .02, x1 - .14, 7)], Y, None, .15, .20)
    for x in (x0 + .05, x1 - .20):
        rounded(trim, T3(x, y, H - .085), (.09, .26, .17), S, .010, 2)
st.duct(trim, (14.35, -9.3, 3.64), (14.35, -25.4, 3.64), .125, H, S, (.12, .42, .68, .92))
st.tray(trim, (12.6, -9.42, 3.72), (29.3, -9.42, 3.72), H, rng, .22, 6)
for x, y in ((18.2, -15.5), (23.6, -13.1), (18.9, -18.5), (26.4, -11.2)):
    st.sensor(trim, (x, y, H))
finish(trim, "Walls_Trim")
kit.door("Door_22", WALLS["West"][0] @ T3(HOLES["West"][0][0], .15, 0), 1.8, 2.2, .30, "street")

# ================================================================ the cards
CARD_W, CARD_H, PITCH_X, PITCH_Z, FOOT, ROWS = .150, .0656, .157, .0745, .66, 25
stock, first = pics.order(), {}
for i, (p, _) in enumerate(stock):
    first.setdefault(p, i)
OPEN = {"kesh": .30, "idrin": .72, "likewise": .62, "tender": .66, "human": .04, "stelk": .0}       # how much of a bay is empty. The Stelk file is complete, line by line
PER = pics.COLS * pics.LINES


def card(bm, m, i):
    """Card i of the two sheets, leaning on its rail. m: the middle of its foot, Z out, Y up."""
    n, i = divmod(i, PER)
    c, r = i % pics.COLS, i // pics.COLS
    m = m @ Matrix.Rotation(math.radians(-4 + rng.uniform(-1.2, 1.2)), 4, "X") @ Matrix.Rotation(math.radians(rng.gauss(0, .5)), 4, "Z")
    how = rng.random()
    if how < .035:                               # somebody added something: a note behind it, or a second one
        for k in range(1 + (how < .008)):
            st.paper(bm, m @ T3(rng.uniform(-.035, .035), .012 + .010 * k, -.0026 - .0016 * k) @ RZ(rng.gauss(0, 4)), rng.uniform(.075, .105), .066 + .006 * rng.random(), rng.choice(("NOTE_0", "NOTE_1", "FORM")), .001)
    if how > .94:                                # taken out and read so often that it no longer lies flat
        s, much = rng.choice((-1, 1)), rng.uniform(.004, .010)
        us = [-1, -.5, 0, .4, .7, 1] if s > 0 else [-1, -.7, -.4, 0, .5, 1]
        rows = [[bm.verts.new(m @ Vector((u * CARD_W / 2, y * CARD_H, .0012 + much * max(0, s * u) ** 2 * (.25 + .75 * y)))) for u in us] for y in (0, .5, 1)]
        for j in range(2):
            for q in range(5):
                f = bm.faces.new((rows[j][q], rows[j][q + 1], rows[j + 1][q + 1], rows[j + 1][q]))
                f.material_index, f[bm.faces.layers.int["drawn"]] = CARDS[n], 1
                for lo, (u, v) in zip(f.loops, ((us[q], j / 2), (us[q + 1], j / 2), (us[q + 1], (j + 1) / 2), (us[q], (j + 1) / 2))):
                    lo[bm.loops.layers.uv.verify()].uv = (c + .01 + .98 * (u + 1) / 2) * pics.CARD[0] / pics.SIZE, 1 - (r + 1 - .01 - .98 * v) * pics.CARD[1] / pics.SIZE
        return
    pts = [m @ Vector((x * CARD_W / 2, y, z)) for z in (.0012, 0) for x, y in ((-1, 0), (1, 0), (1, CARD_H), (-1, CARD_H))]
    vs = [bm.verts.new(p) for p in pts]
    for k, q in enumerate(((0, 1, 2, 3), (4, 5, 1, 0), (5, 6, 2, 1), (6, 7, 3, 2), (7, 4, 0, 3))):
        f = bm.faces.new([vs[j] for j in q])
        f.material_index, f[bm.faces.layers.int["drawn"]] = CARDS[n], 1
        for lo, (u, v) in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1)) if k == 0 else ((.5, .9),) * 4):
            lo[bm.loops.layers.uv.verify()].uv = (c + .01 + .98 * u) * pics.CARD[0] / pics.SIZE, 1 - (r + 1 - .01 - .98 * v) * pics.CARD[1] / pics.SIZE


FREE = {}


def blank(people, M):
    """A card that a game writes a name on. Its origin is the middle of its foot, Y up and Z out of the wall, so it fits into every other open place."""
    def make(b):
        lay, drawn = b.loops.layers.uv.verify(), b.faces.layers.int.new("drawn")
        vs = [b.verts.new((x * CARD_W / 2, y, z)) for z in (.0012, 0) for x, y in ((-1, 0), (1, 0), (1, CARD_H), (-1, CARD_H))]
        for k, q in enumerate(((0, 1, 2, 3), (4, 5, 1, 0), (5, 6, 2, 1), (6, 7, 3, 2), (7, 4, 0, 3))):
            f = b.faces.new([vs[j] for j in q])
            f.material_index, f[drawn] = st.PAPER, 1
            for lo, uv in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1)) if k == 0 else ((.5, .9),) * 4):
                lo[lay].uv = kit.picture_uv("CASE", *uv)
    FREE[people] = FREE.get(people, 0) + 1
    ob = kit.place(f"Card_{people.title()}_{FREE[people]:02d}", kit.again("Card_Blank", make), M @ Matrix.Rotation(math.radians(-4), 4, "X"))
    ob["width_m"], ob["height_m"], ob["shows"] = CARD_W, CARD_H, "a name"


def open_places(people, rows, n):
    """Where the cards of a story go: where one reads them standing, but at the end of a list that is short or complete."""
    if people == "found":
        return {(14, 4), (14, 11), (12, 19), (16, 8), (13, 24), (15, 15), (11, 7), (16, 21)}
    if people == "stelk":
        return {(rows - 1, n - 2), (rows - 1, n - 1)}
    if people in ("joined", "selvane"):
        return {(11, 4), (12, 9)}
    if people == "kesh":
        return {(11, 5), (13, 9)}
    return {(rng.randint(9, 12), rng.randint(2, n // 2 - 1)), (rng.randint(13, 15), rng.randint(n // 2, n - 3))}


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
    mine = open_places(people, rows, n)
    for j in range(rows):
        for i in range(n):
            if (j, i) in mine:
                blank(people, F @ facing(((i - (n - 1) / 2) * PITCH_X, -.0315, top - (j + 1) * PITCH_Z), -Y))
                k += people == "stelk"
                continue
            if people == "kesh":                 # they stand by twelves, and the place of somebody who is gone stays open
                empty_ = i % 13 == 12 or j % 2 == 1 and rng.random() < .5 or rng.random() < .22
            elif people in ("joined", "selvane"):      # only a few, where one reads them standing
                t = (j - 9) * n + i
                empty_ = not 0 <= t < (5 if people == "joined" else 31) or people == "selvane" and rng.random() < .1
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


places = along("West", x_ + 1.35, h_["West"] - .42, 2) + along("Back", -h_["Back"] + .42, h_["Back"] - .42, 7) + along("Port_1", -h_["Port_1"] + .42, h_["Port_1"] - .30, 2) + along("Port_2", -h_["Port_2"] + .30, h_["Port_2"] - .30, 2) \
    + along("West", x_ - 1.35 - 7.05, x_ - 1.35, 3)
total = 0
for people, (F, w) in zip(pics.PEOPLES, places):
    total += bay(f"Bay_{people.title()}", people, F, w)
found = bay("Bay_Found", "found", WALLS["Found"][0], 2 * h_["Found"] - .60, head=False)
print("CARDS", total, "missing,", found, "found,", len(places), "bays", [round(w, 2) for _, w in places])
b = bmesh.new()
sign(b, WALLS["Found"][0] @ facing((0, -.0005, 2.87), -Y), "Found", 1.85, BZ)
sign(b, WALLS["Port_2"][0] @ facing((0, -.0005, 3.62), -Y), "LOOKING", 2.8, BZ)        # across from the door, over the cards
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
super_ = [(math.copysign(abs(math.cos(t)) ** .72, math.cos(t)), math.copysign(abs(math.sin(t)) ** .72, math.sin(t))) for t in np.linspace(0, math.tau, 4001)]
far_ = np.concatenate([[0], np.cumsum([math.hypot((q[0] - p[0]) * 2.15, (q[1] - p[1]) * .78) for p, q in zip(super_, super_[1:])])])
super_ = [super_[int(np.searchsorted(far_, far_[-1] * i / 132))] for i in range(132)]                  # evenly along the edge
oval = lambda g, z: [T @ Vector((u * (2.15 + g), v * (.78 + g), z)) for u, v in super_]                # noqa: E731
loft(b, [oval(g, z) for g, z in ((-.06, .700), (-.008, .706), (0, .716), (0, .738), (-.006, .746), (-.02, .750))], lambda i, k: WOODP if i < 2 else st.HANDLED)
lay = b.loops.layers.uv.verify()
lid = max(b.faces, key=lambda f: len(f.verts) * 10 + f.calc_center_median().z)            # its top, polished by arms
lid.material_index, lid[b.faces.layers.int["drawn"]] = TABLETOP, 1
for lo in lid.loops:
    q = T.inverted() @ lo.vert.co
    lo[lay].uv = q.x - pics.TABLE[1][0], q.y - pics.TABLE[1][1]
loft(b, [oval(g, z) for g, z in ((-.30, .60), (-.30, .699))], WOOD)
for x in (-1.25, 1.25):
    loft(b, [[T @ Vector((x + u * kx, v * ky, z)) for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for z, kx, ky in ((0, .16, .42), (.03, .16, .42), (.05, .10, .36), (.60, .07, .30))], S)
finish(b, "Table")
hard("Table", T @ T3(0, 0, .375), (4.1, 1.45, .75))
for s in (-1, 1):
    for x in (-1.35, -.45, .45, 1.35)[s < 0:]:   # one place stays open, for whoever brings a seat of their own or needs none
        st.settle(T @ T3(x, s * 1.12) @ RZ(0 if s > 0 else 180), 1, kit.CLOTH)
b = bmesh.new()                                  # a ring of light over it
for r in (1.75,):
    C = T @ T3(0, 0, 0)
    revolve(b, [(r - .13, 3.34), (r + .13, 3.34), (r + .16, 3.38), (r + .12, 3.48), (r - .12, 3.48), (r - .16, 3.38)], [D, S, WOOD, WOOD, WOOD, S], C, 72, exact=True)
    revolve(b, [(r - .08, 3.325), (r + .08, 3.325), (r + .08, 3.342), (r - .08, 3.342)], LIT, C, 72, exact=True)
    for k in range(3):
        a = math.tau * k / 3
        sweep(b, [C @ Vector((r * math.cos(a), r * math.sin(a), 3.47)), C @ Vector((r * math.cos(a), r * math.sin(a), H))], .010, S, 8)
finish(b, "Table_Light")

# ================================================================ where one asks: a round table, and a chair beside the officer's, not across from it
b = bmesh.new()
Q = Vector((15.9, -12.4, 0))
R = Matrix.Translation(Q)
revolve(b, [(.62, .70), (.65, .712), (.65, .735), (.63, .75), (.50, .75), (0, .75)], [WOODP, st.HANDLED, st.HANDLED, st.HANDLED, WOODP], R, 56, closed=False, exact=True)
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
empty("Interact_Register", Q - d * .98 - e * .45, d)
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
st.settle(F @ T3(xat("Corner", V[6]) * .02, -.52), 2, kit.CLOTH)
plant("aspidistra_a", V[6] + Vector((.60, .95, 0)), (.6, 1, 0), "pot_large")
b = bmesh.new()
c = V[6] + Vector((1.9, 2.5, 0))
revolve(b, [(.24, 2.50), (.26, 2.52), (.17, 2.80), (.05, 2.86), (0, 2.86)], [S, B, B, B], Matrix.Translation(c), 40, closed=False, exact=True)
revolve(b, [(0, 2.535), (.19, 2.535), (.19, 2.55), (0, 2.55)], LIT, Matrix.Translation(c), 40, closed=False, exact=True)
sweep(b, [c + Z * 2.85, c + Z * H], .008, S, 8)
finish(b, "Corner_Light")

# ================================================================ what people left on the shelves, at one bay in three. Nobody says why
SHELF = .5935
spot = {p: F @ T3(0, 0, SHELF) for p, (F, _) in zip(pics.PEOPLES, places)}
side = lambda p, x, y=-.235: (spot[p] @ Vector((x, y, 0)))         # noqa: E731
toward = lambda p: -(spot[p].to_3x3() @ Y)       # noqa: E731
for x, state in ((-.62, "thirsty"), (-.47, "dead"), (.55, "fresh")):        # cut flowers, brought on different days
    plant("daisy_cut", side("human", x), toward("human"), "glass_daisy", state)
plant("aspidistra_small", side("amarit", -.55), toward("amarit"), "pot_small", "fresh")       # one that is kept alive, and a pot that is never put away
o = empty("Prop_pot_small_50_empty", side("amarit", -.28), toward("amarit"))
o["file"], o["shape"] = "plants/pots/pots.glb", "pot_small"
for x, k in ((.34, "stone_d"), (.50, "stone_e")):
    o = empty(f"Prop_{k}_01", side("brannoc", x) + Z * .008, toward("brannoc"))
    o["file"], o["shape"] = "plants/stones/stones.glb", k
o = empty("Prop_driftwood_c_01", side("selvane", .30) + Z * .14, toward("selvane"))
o["file"], o["shape"] = "plants/driftwood/driftwood.glb", "driftwood_c"
b = bmesh.new()                                  # a ration tin, pushed behind the post where nobody looks, with something green in it
F, w = places[pics.PEOPLES.index("stelk")]
m = F @ T3(w / 2 - .092, -.080, SHELF)
loft(b, [[m @ Vector((x, y, z)) for x, y in kit.flat_ring(.105, .070, .016, g)] for g, z in ((-.002, 0), (0, .002), (0, .046), (.0015, .047), (.0015, .050), (-.0015, .050), (-.0015, .012))], STEEL, cap=False)
kit.field(b, flat_at(m), kit.flat_ring(.105, .070, .016, -.0015), st.EARTH, .036, (), .5)
finish(b, "Ration_Tin")
plant("basil_seedling", m.translation + Z * .036, toward("stelk"), None, "fresh")

# on the tables: work that goes on, whoever is on watch
b = bmesh.new()
top = T @ T3(0, 0, .751)
for x, y, a, n in ((-1.35, .42, 8, 3), (-.55, -.40, -12, 1), (.52, .36, 176, 5), (1.25, -.34, 170, 2), (-1.55, -.28, 30, 1)):
    st.files(b, top @ T3(x, y) @ RZ(a), n, n * 3 + 1)
for x, y, a in ((-.95, .50, 20), (.10, -.52, 200), (1.62, .12, 100)):
    st.cup(b, top @ T3(x, y) @ RZ(a), (P, B, st.RUSTP)[round(a) % 3], 1.0, D)
st.files(b, R @ Matrix.Translation(-d * .28 + e * .36 + Z * .751) @ RZ(40), 2, 5)
st.cup(b, R @ Matrix.Translation(e * -.44 + Z * .751) @ RZ(70), P, 1.0, D)
sweep(b, kit.smooth([Q - d * .05 + Z * .745, Q - d * .07 + Z * .60, Q - d * .065 + Z * .12, Q - d * .20 + Z * .012, Q - d * .34 + Z * .006], 5), .005, D, 8)       # the cable of its glass, down the foot into the floor
rounded(b, Matrix.Translation(Q - d * .36) @ T3(0, 0, .006), (.10, .10, .014), S, .004, 1)
F = looking(at(37.6, 32.75), at(37.6, -1))
st.cup(b, F @ T3(.12, .05, .481) @ RZ(60), st.OCHREP, 1.0, D)
st.cup(b, F @ T3(-.10, -.08, .481) @ RZ(200), P, 1.0)
finish(b, "Table_Things")
st.bag("duffel", looking(at(44.0, 32.6), at(44.0, -1)) @ RZ(80))
st.bag("case", looking(at(31.0, 32.5), at(31.0, -1)) @ RZ(15))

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
    lamps.add("Cards", p, 12, color=WHITE, toward=-Z, sizes=(.3, 2.4), cone=150, alert="dim")
for p in downward(room_lamps.glowing("Ceiling_Lights", "Cabin light")):
    lamps.add("Hall", p, 200, color=WHITE, toward=-Z, sizes=(.4, 2.0), cone=150, alert="dim")
lamps.add("Table", room_lamps.round_(room_lamps.joined(downward(room_lamps.glowing("Table_Light", "Cabin light"))), 1, (MID.x + .6, MID.y + .2)), 116, color=(1, .84, .66), toward=-Z, sizes=(2.4, 2.4), cone=140, power_loss="dim")
for p in downward(room_lamps.glowing("Window_Lights", "Cabin light")):
    lamps.add("Window", p, 32, color=(1, .84, .66), toward=-Z, sizes=(.3, 1.6), cone=130)
for p in downward(room_lamps.glowing("Corner_Light", "Cabin light")):
    lamps.add("Corner", p, 36, color=(1, .84, .66), toward=-Z, sizes=(.4, .4), cone=130)
for p in room_lamps.glowing("Battery_Lights", "Emergency light"):
    lamps.add("Emergency", p, 30, toward=lambda q: (MID.x - q.middle[0], MID.y - q.middle[1], -1), **battery)
kit.seats()
lamps.report()
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "open_door_missing.blend"))
kit.export(root, os.path.join(OUT, "open_door_missing.glb"))
