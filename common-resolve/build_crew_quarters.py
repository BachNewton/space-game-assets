"""The crew quarters of the Common Resolve: two bays of six bunks, and the places that the people who sleep there share.

    python tools/run_blender.py --shape common-resolve/build_crew_quarters.py      writes common_resolve_crew_quarters.glb

Axes as in the ship: bow -Y, port +X, up +Z, with the origin on the floor inside the room; Ship_Origin says where the ship's own origin lies.
Door_31 of common_resolve_hallways.glb closes the opening in the +Y wall. Hide the ship's View_Room_Crew_Quarters where this room is shown.
Bunk_nn_Open draws the curtain of a bunk back. Most stand open in the file; 02, 07 and 12 are closed, because somebody sleeps. Shutters_Close lowers the
blinds of all windows. Bed_nn lies in the middle of each mattress, its -Y towards the feet.
"""
import json
import math
import os
import random
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "tools")]

import bmesh  # noqa: E402
import numpy as np  # noqa: E402

import build_officer_quarters as home  # noqa: E402
import duty_kit  # noqa: E402
import interior_kit as kit  # noqa: E402
import room_lamps  # noqa: E402
import solid_room  # noqa: E402
from interior_kit import T3, Matrix, Vector, X, Y, Z, block, clip, empty, facing, finish, flat_at, loft, pivot, revolve, rounded, smooth, sweep  # noqa: E402

SHIP_AT = Vector((-17.5, -91.8, -4.2))
A, B, H = 7.50, 4.80, 2.60
HULL = (-5.10, -B), (-10.30, 1.95)               # the wall along the hull
DOOR = (-1.0, B)
LOOK_OUT = home.hull(SHIP_AT, -1, *HULL)

home.begin("CommonResolveCrewQuarters")
root, lamps, WOOD = home.root, home.lamps, home.WOOD
S = home.Bent([(A, B), (A, -B), *HULL, (-11.70, B)], 0, H, kit.profile(H, "BLUE"), [dict(at=DOOR, w=1.30, z0=0, z1=2.25)] + home.openings(LOOK_OUT), convex=.20, runner=False, seams=1.15,
              parts=((-9.0, 2.9, .4, B), (-6.0, 2.9, -B, .4), (2.9, A, 1.0, B), (2.9, A, -B, -1.0)))
S.build("Room")
S.collide("Room")
home.ports(S, LOOK_OUT)
wall = lambda x, y, up: S.at(x, y) @ facing((0, 0, up), -Y)     # noqa: E731
rng = random.Random(31)

# ================================================================ the bunks: two bays of six, each bunk a deep alcove with its own light, air, mask and curtain
L, DEEP, LOW, UP = 2.17, 1.22, .42, 1.46         # one block: its width and depth, and where the two beds begin
OPEN_W, OPEN_H = 1.86, .84
WALL = .17                                       # how thick the front is that the curtains run behind


def frame(bm):
    """Two alcoves over each other, from the deck to the ceiling. The origin is on the floor in the middle of the back; the front looks along -Y, the heads lie at -X."""
    top = H - .006
    holes = []
    at = flat_at(facing((0, -DEEP, 0), -Y) @ T3(-L / 2, 0))
    for z in (LOW, UP):
        holes.append(kit.ring_of(lambda u, v, l: (u, v), (L - OPEN_W) / 2, (L + OPEN_W) / 2, z, z + OPEN_H, 0, 0, .12))
    kit.field(bm, at, [(.004, .10), (L - .004, .10), (L - .004, top), (.004, top)], kit.PEARL, 0, holes, .30)
    rounded(bm, T3(0, -DEEP + .06, .05), (L - .01, .06, .10), kit.DARK, .004)
    for s in (1, -1):                            # posts between the blocks
        rounded(bm, T3(s * (L / 2 - .006), -DEEP + .03, top / 2), (.070, .11, top), kit.SHADE, .014, 4)
        rounded(bm, T3(s * (L / 2 - .010), -DEEP / 2, top / 2), (.018, DEEP - .02, top), kit.PALE, .003)
    for z in (LOW, UP):
        ring = lambda g, l, z=z: kit.ring_of(at, (L - OPEN_W) / 2, (L + OPEN_W) / 2, z, z + OPEN_H, g, l, .12)     # noqa: E731
        loft(bm, [ring(g, l) for g, l in ((.030, -.004), (.030, .012), (.026, .018), (.006, .018), (.0, .012), (0, -WALL))], lambda i, k: kit.BRONZE if i < 4 else kit.SHADE, cap=False)
        y0, y1 = -DEEP + WALL, -.012             # inside: a soft lining, so that nobody hits an edge
        rounded(bm, T3(0, -.006, z + .44), (L - .03, .012, .98), kit.SOFT, .003)
        rounded(bm, T3(0, (y0 + y1) / 2, z + .905), (L - .03, y1 - y0, .05), kit.PALE, .006)
        for s in (1, -1):
            rounded(bm, T3(s * (L / 2 - .030), (y0 + y1) / 2, z + .44), (.024, y1 - y0, .98), kit.SOFT, .004)
        rounded(bm, T3(0, -DEEP / 2 + .02, z - .030), (L - .03, DEEP - .06, .050), kit.SHADE, .006)
        rounded(bm, T3(0, (y0 + y1) / 2 + .035, z + .065), (L - .07, y1 - y0 - .08, .14), home.LINEN, .040, 5)
        roof = z + .878
        rounded(bm, T3(-L / 2 + .050, -DEEP * .40, roof - .15), (.022, .40, .060), kit.BRONZE, .009, 3)          # the light to read by, at the head
        rounded(bm, T3(-L / 2 + .063, -DEEP * .40, roof - .150), (.010, .36, .034), kit.LIT, .003)
        rounded(bm, T3(.48, -.085, z + .52), (.90, .145, .020), kit.SHADE, .007, 3)       # a shelf along the back, with a bar
        sweep(bm, smooth([Vector(q) for q in ((.05, -.02, z + .600), (.05, -.152, z + .600), (.91, -.152, z + .600), (.91, -.02, z + .600))], 3), .0045, kit.BRONZE, 10)
        sweep(bm, [Vector((-L / 2 + .06, -DEEP + WALL + .022, roof - .010)), Vector((L / 2 - .06, -DEEP + WALL + .022, roof - .010))], .008, kit.BRONZE, 12)        # the curtain's rod
        rounded(bm, T3(0, -.060, roof - .012), (1.30, .030, .018), kit.LIT, .005)          # a second light along the back
        home.mask(bm, facing((L / 2 - .043, -.62, z + .55), -X))
        kit.vent(bm, flat_at(facing((-.92, -.013, z + .62), -Y) @ T3(-.07, -.05)), .14, .10, 4)
        for u in (-.62, .40):                    # two soft straps, for a night without weight
            kit.cloth(bm, [[Vector((u + .02 * v, y, z + .1375 + .004 * math.cos(y * 6))) for v in (-1, 0, 1)] for y in np.linspace(-.05, y0 + .10, 12)], .003, kit.DARK, .3)
    q = facing((0, -DEEP, .255), -Y)
    for s in (1, -1):                            # drawers under the lower one
        kit.plate(bm, flat_at(q @ T3(s * .525 - .50, -.110, .001)), 1.00, .215, kit.BLUE, .010, .016)
    for z in (.56, .86, 1.36):                   # steps let into the post at the feet
        kit.framed(bm, flat_at(facing((L / 2 - .098, -DEEP, z), -Y) @ T3(-.050, -.040)), .100, .080, r=.022, rim=.008, high=.006, fill=kit.DARK, bend=1, mat=kit.BRONZE)
    for z in (1.62, 2.06):
        duty_kit.grab(bm, [Vector((L / 2 - .090, -DEEP - .002, z + q)) + Y * -d for q, d in ((-.11, 0), (-.108, .055), (.108, .055), (.11, 0))], .011, kit.BRONZE)


def bedding(kind, hue):
    """What lies on a mattress: 0 made, 1 thrown back, 2 somebody is under it, 3 folded away. hue: the colour of the blanket."""
    def make(bm):
        kit.cushion(bm, T3(-.76, -.50, .135) @ kit.RZ(90 + 4 * kind), .58, .38, .115, home.LINEN, .05, kind, 24, 20)
        if kind == 3:
            home.folded(bm, T3(.66, -.50, .139) @ kit.RZ(1.5), .46, .58, 7, hue)
            return
        if kind == 1:
            thrown_back(bm, hue)
            return
        rows = []
        for t in np.linspace(0, 1, 64 if kind == 2 else 40):
            row = []
            for v in np.linspace(-1, 1, 44 if kind == 2 else 28):
                x = .98 - 1.44 * t
                z = .149 + .004 * math.sin(17 * t + 3 * v)
                if kind == 2:                    # knees drawn up, a shoulder
                    body = .20 * math.exp(-((t - .86) / .13) ** 2 - ((v + .05) / .42) ** 2) + .17 * math.exp(-((t - .50) / .15) ** 2 - ((v - .18) / .48) ** 2) + .09 * math.exp(-((t - .20) / .2) ** 2 - ((v - .05) / .32) ** 2)
                    z += body + .006 * math.sin(30 * t + 9 * v) * min(1, body * 12)
                row.append(Vector((x, -.52 + v * .405 + .008 * math.sin(14 * t) * kind, z)))
            rows.append(row)
        home.blanket(bm, rows, lambda i, j: home.LINEN if i > len(rows) * .88 else hue)
        if kind == 2:                            # and the back of a head on the pillow
            kit.paint(bmesh.ops.create_icosphere(bm, subdivisions=4, radius=1, matrix=T3(-.70, -.52, .290) @ Matrix.Diagonal((.095, .080, .090, 1))), kit.DARK)
    return make


def thrown_back(bm, hue):
    """A blanket as somebody leaves it who got up: pulled aside at the head, its upper end folded over, so that the white lining shows."""
    creases = ((.62, -.30, 2.2, .060, .020), (.30, .10, 2.6, .045, .024), (.10, -.12, 1.9, .050, .018), (.72, .25, .9, .055, .014), (.45, -.05, 1.3, .035, .016))     # where (x, v), which way it runs, how wide, how high

    def lie(x, v):                               # how high the cloth lies over the mattress
        y, z = v * .405, 0
        for cx, cv, a, w, h in creases:
            along, off = (x - cx) * math.cos(a) + (y - cv * .405) * math.sin(a), -(x - cx) * math.sin(a) + (y - cv * .405) * math.cos(a)
            off += .03 * math.sin(along * 9 + cx * 20)
            z += h * math.exp(-(off / w) ** 2) * math.exp(-(along / .30) ** 4)
        return .149 + z * min(1, (1 - abs(v)) * 5) + .003 * math.sin(x * 23 + v * 4)

    rows, flat = [], 34
    for i in range(flat + 8 + 14):
        row = []
        for v in np.linspace(-1, 1, 34):
            edge, back = -.02 - .26 * v + .035 * math.sin(v * 5), .30 + .07 * math.sin(v * 2.4 + 1)           # where it turns over, and how far it comes back
            high = .011 + .004 * (1 + math.sin(v * 7)) / 2
            if i < flat:
                x = .98 + (edge - .98) * i / (flat - 1)
                z = lie(x, v)
            elif i < flat + 8:
                a = math.pi * (i - flat + 1) / 8
                x, z = edge - high * .8 * math.sin(a), lie(edge, v) + high * (1 - math.cos(a)) / 2 * 1.2
            else:
                t = (i - flat - 7) / 14
                x = edge + back * t
                z = lie(x, v) + .010 + (high * 1.2 - .010) * (1 - t) ** 2 + .007 * t * math.sin(v * 6 + 2) ** 2
            row.append(Vector((x, -.52 + v * .405 + .012 * math.sin(3 * x + 1) + .01 * (i >= flat + 8) * math.sin(i * .3), z)))
        rows.append(row)
    home.blanket(bm, rows, lambda i, j: home.LINEN if i >= flat - 1 else hue)


def curtain(bm):
    """Cloth on rings, as wide as the alcove. Its origin is at the head end of the rod."""
    n, wide = 150, L - .14
    rows = [[Vector((wide * i / n, .020 * math.sin(i * math.tau / 9.4) * (.55 + .45 * k / 6), -.010 - .835 * k / 6)) for k in range(7)] for i in range(n + 1)]
    kit.cloth(bm, rows, .004, kit.CLOTH)
    for i in range(3, n, 9):
        sweep(bm, [Vector((wide * i / n, .0125 * math.cos(a), -.003 + .0145 * math.sin(a) - .010)) for a in np.linspace(0, math.tau, 17)], .0018, kit.BRONZE, 6, cap=False)


X0 = A - .02 - 3 * L                             # where both bays begin
BLOCKS = [(S.at(X0 + L * (k + .5), B) @ T3(0, -.035), 0) for k in range(3)] + [(S.at(X0 + L * (k + .5), -B) @ T3(0, -.035), 180) for k in range(3)]
frame_, curtain_ = kit.again("BunkFrame", frame), kit.again("BunkCurtain", curtain)
CLOSED, n = (2, 7, 12), 0
HUES = (kit.CLOTH, home.WOOL, kit.CLOTH, home.BROWN, kit.CLOTH, home.WOOL)
# who sleeps where: what stands on the shelf (where along it), and what is held to the wall
OWN = (((.16, "books"), (.66, "cup")), ((.20, "stone"), (.60, "books")), ((.35, "flute"), (.78, "photo")), ((.16, "ears"), (.50, "box")), ((.14, "books"), (.52, "sand")), ((.30, "ship"), (.74, "tin")),
       ((.18, "cup"), (.55, "books")), ((.12, "photo"), (.44, "ore"), (.76, "tin")), ((.30, "books"), (.72, "ears")), ((.22, "compass"), (.62, "books")), ((.14, "tin"), (.50, "ore"), (.80, "cup")), ((.40, "box"), (.78, "stone")))
PINNED = {1: home.LETTER, 4: home.FAMILY, 6: home.LETTER, 9: home.DRAWING, 11: home.LETTER}
things = bmesh.new()
for k, (F, r) in enumerate(BLOCKS, 1):
    kit.place(f"BunkFrame_{k:02d}", frame_, F)
    block(f"Collision_Bunks_{k:02d}", F @ T3(0, -DEEP / 2, H / 2), (L, DEEP, H))
    for z in (LOW, UP):
        n += 1
        q = F @ T3(0, 0, z)
        kind = 2 if n in CLOSED else (0, 1, 3, 0, 0)[n % 5]
        kit.place(f"Bedding_{n:02d}", kit.again(f"Bedding_{kind}_{n % 6}", bedding(kind, HUES[n % 6])), q)
        p = pivot(f"Bunk_{n:02d}", (q @ T3(-L / 2 + .07, -DEEP + WALL + .022, .868)).translation, rot=q.to_euler())
        kit.place(f"Bunk_{n:02d}_Curtain", curtain_, Matrix(), p)
        clip(f"Bunk_{n:02d}_Open", p, "scale", [(1, (1, 1, 1)), (30, (.13, 1, 1))])
        if n not in CLOSED:
            p.scale = (.13, 1, 1)
        empty(f"Bed_{n:02d}", (q @ Vector((0, -.50, .15))), F.to_3x3() @ X)
        if n in PINNED:
            home.pinned(things, q @ facing((-.13, -.0125, .61), -Y), PINNED[n], .13 if PINNED[n] != home.DRAWING else .20, (0, 0, 1, 1), rng.uniform(-3, 3))
        home.shown(kit.middle, things, q @ facing((-.42, -.014, .56), -Y), .288, .245, "rest", r=.014, rim=.010, high=.008, mat=kit.SHADE)
        for u, kind in OWN[n - 1]:
            at = q @ facing((u, -.014, .530), -Y)
            if kind == "books":
                home.books(things, at, .24 + .03 * (n % 4), 40 + n, .105, (.13, .20))
            else:
                home.keepsake(things, at @ T3(0, .001, .070 if kind not in ("flute", "photo", "ears") else .010) @ Matrix.Scale(.82, 4), kind)
        kit.stencil(things, F @ facing((-L / 2 + .20, -DEEP - .001, z + OPEN_H + .075), -Y), f"{n:02d}", .060)
finish(things, "BunkThings")

# ================================================================ between the bays: lockers on both sides, and a washroom behind a door
CORE, FACE, IN = 2.02, 1.42, .92                 # where it begins, where its lockers' fronts stand, and its walls inside
b = bmesh.new()
W_ = A - CORE
for s in (1, -1):
    F = T3((CORE + A) / 2, s * IN) @ kit.RZ(0 if s < 0 else 180)
    w = W_ / 7
    cells = [(-W_ / 2 + k * w, -W_ / 2 + (k + 1) * w - .004, .09, 2.10, "door") for k in range(6)] + [(W_ / 2 - w, W_ / 2, .09, .92, "blue"), (W_ / 2 - w, W_ / 2, .94, 2.10, "open")]
    cells = [(*c_[:4], "bronze") if (k, s) in ((1, 1), (4, -1)) else c_ for k, c_ in enumerate(cells)]
    home.unit(b, F, W_, 2.12, FACE - IN, cells, name=f"Lockers_{1 if s > 0 else 2}", number=lambda k, s=s: f"{k + (6 if s < 0 else 0):02d}")
    rounded(b, F @ T3(0, -.20, (2.15 + H) / 2), (W_, .44, H - 2.16), kit.PALE, .006)
    rounded(b, F @ T3(0, .050, H / 2), (W_, .10, H - .012), kit.PALE, .004)
    rounded(b, F @ T3(0, -(FACE - IN) - .004, 2.215), (W_ - .10, .012, .030), kit.SHADE, .004)
    block(f"Collision_Core_{1 if s > 0 else 2}", F @ T3(0, -.2, H / 2), (W_, .60, H))
for s in (1, -1):                                # the end that faces the room, with the door
    rounded(b, T3(CORE - .05, s * (.47 + FACE) / 2, H / 2), (.10, FACE - .47 + .01, H - .012), kit.PALE, .008, 3)
    rounded(b, T3(CORE - .104, s * (.53 + FACE) / 2, .50), (.014, FACE - .62, .80), kit.BLUE, .004)
    rounded(b, T3(CORE - .104, s * (.53 + FACE) / 2, .918), (.022, FACE - .62, .030), kit.BRONZE, .007, 3)
    block(f"Collision_Core_End_{1 if s > 0 else 2}", T3(CORE - .05, s * (.47 + FACE) / 2, H / 2), (.10, FACE - .47, H))
rounded(b, T3(CORE - .05, 0, (2.13 + H) / 2), (.10, .95, H - 2.14), kit.PALE, .008, 3)
F = T3(CORE - .10, 0) @ kit.RZ(-90)
loft(b, [[F @ Vector((x, -l, z)) for x, z in kit.arch(.90, 2.10, .12, g)] for g, l in ((.080, -.004), (.080, .020), (.074, .026), (.012, .026), (.004, .020), (.002, -.10))], kit.SHADE, closed=False, cap=False)
finish(b, "Core")
p = pivot("Washroom_Door", (CORE + .030, 0, 0))
d = bmesh.new()
rounded(d, T3(0, 0, 1.06), (.036, .96, 2.11), kit.PEARL, .008, 3)
for s in (1, -1):
    m = facing((s * .018, 0, 0), X * s)
    for y in (.16, .22, 1.02):
        rounded(d, m @ T3(0, y), (.86, .012, .004), kit.BLUE if y < 1 else kit.BRONZE, .001, 1)
    kit.framed(d, flat_at(m @ T3(-s * .40 - .021, .90, .0003)), .042, .20, r=.020, rim=.006, high=.0045, fill=kit.DARK, bend=1, mat=kit.BRONZE)
finish(d, "Washroom_Door_Leaf", p)
block("Collision_Washroom_Door", T3(0, 0, 1.05), (.05, .95, 2.1), p)
clip("Washroom_Door_Open", p, "location", [(1, (CORE + .030, 0, 0)), (24, (CORE + .030, -.90, 0))])
b = bmesh.new()                                  # inside: three basins, two cubicles, two showers
W0 = IN - .10                                    # its walls
for s in (1, -1):
    rounded(b, T3((CORE + A) / 2, s * W0, .50), (A - CORE - .02, .016, .82), kit.BLUE, .004)
    rounded(b, T3((CORE + A) / 2, s * (W0 - .004), .925), (A - CORE - .02, .024, .030), kit.BRONZE, .007, 3)
    rounded(b, T3((CORE + A) / 2, s * (W0 - .002), .050), (A - CORE - .02, .020, .10), kit.DARK, .004)
for k, x in enumerate((2.72, 3.46, 4.20), 1):
    home.wash(b, T3(x, W0 - .010))
    block(f"Collision_Basin_{k}", T3(x, W0 - .25, .45), (.72, .50, .90))
for k, x in enumerate((5.05, 5.95), 1):          # each with a curtain that closes
    home.privy(b, T3(x, -W0 + .010) @ kit.RZ(180))
    block(f"Collision_Toilet_{k}", T3(x, -W0 + .30, .45), (.60, .60, .90))
    sweep(b, [Vector((x - .42, .045, 2.02)), Vector((x + .42, .045, 2.02))], .009, kit.BRONZE, 14)
    kit.cloth(b, [[Vector((x - .41 + .16 * i / 60, .045 + .030 * math.sin(i * math.tau / 7.5) * (.6 + .4 * z / 8), 2.008 - 1.80 * z / 8)) for z in range(9)] for i in range(61)], .004, kit.CLOTH)
for x in (4.60, 5.50, 6.40):
    rounded(b, T3(x, -W0 / 2 + .025, 1.07), (.040, W0 + .05, 1.98), kit.PALE, .010, 3)
    rounded(b, T3(x, .050, 1.06), (.060, .050, 2.12), kit.SHADE, .012, 4)
    block(f"Collision_Cubicle_{x:.1f}".replace(".", "_"), T3(x, -W0 / 2 + .03, 1.06), (.06, W0 + .07, 2.12))
home.shower(b, S.at(A, .41) @ T3(0, -.03), .80)
home.shower(b, S.at(A, -.41) @ T3(0, -.03), .80)
finish(b, "Washroom")

# ================================================================ the way in
b = bmesh.new()
home.partition(b, "Fin", (-2.72, B - .01), (-2.72, 2.75))
finish(b, "Partitions")
b = bmesh.new()
P_ = facing((X0 - .012, 0, 0), -X)
rounded(b, T3(X0 - .004, B - DEEP / 2, H / 2), (.030, DEEP + .09, H - .012), kit.PALE, .006)
rounded(b, T3(X0 - .004, -B + DEEP / 2, H / 2), (.030, DEEP + .09, H - .012), kit.PALE, .006)
for s in (1, -1):
    rounded(b, T3(X0 - .020, s * (B - DEEP / 2), .50), (.014, DEEP - .06, .80), kit.BLUE, .004)
home.shown(kit.board, b, facing((X0 - .020, B - .62, 1.58), -X), "room", .84)
home.intercom(b, facing((X0 - .020, B - .62 - .0, .98 + .10), -X))
home.pinned(b, facing((X0 - .020, -B + .62, 1.55), -X), home.ROSTER, .58)
m = wall(-1.0, B, 2.40)
rounded(b, m @ T3(0, -.012, .012), (.70, .050, .026), kit.SHADE, .008, 3)
rounded(b, m @ T3(0, -.012, .0255), (.64, .020, .006), kit.SIGNAL, .002, 1)
kit.stores(b, S.at(-2.28, B), "Collision_Locker_1", None, False)
kit.stencil(b, wall(-.06, B, 1.56), "3-F08", .070)
m = wall(-.06, B, 1.22)                          # the lock of the door
rounded(b, m @ T3(0, 0, .010), (.13, .24, .022), kit.PEARL, .008, 3)
home.shown(kit.middle, b, m @ T3(0, .040, .0205), .070, .100, "door", r=.008, rim=.005, high=.004, mat=kit.BRONZE)
for j, c in enumerate((kit.FIELD, kit.RED)):
    kit.button(b, m @ T3(-.025 + .05 * j, -.060, .0205), .013, c)
finish(b, "EntryFittings")

# ================================================================ where the watch eats: one table, bolted down, with fixed benches
b = bmesh.new()
M = T3(-2.55, -1.75)
home.board_(b, M, 3.60, .92, .745, 3, "Table")
finish(b, "Table")
b = bmesh.new()
home.plank(b, M @ T3(0, .86), 3.40, .40, "Bench_01", 5)
home.plank(b, M @ T3(0, -.86) @ kit.RZ(180), 3.40, .40, "Bench_02", 5)
finish(b, "Benches")
b = bmesh.new()
G = S.at(-2.10, -B)
home.unit(b, G, 5.00, 2.18, .58, [(-2.5, -1.68, .09, .92, "door"), (-2.5, -1.68, .94, 2.16, "door"), (-1.66, -.84, .09, .92, "door"), (-1.66, -.84, .94, 2.16, "door"), (-.82, .82, .09, .92, "blue"), (-.82, .82, .94, 1.54, "open"), (-.82, .82, 1.56, 2.16, "bronze"),
                                  (.84, 1.66, .09, .92, "door"), (.84, 1.66, .94, 1.54, "open"), (.84, 1.66, 1.56, 2.16, "door"), (1.68, 2.5, .09, .92, "door"), (1.68, 2.5, .94, 2.16, "door")], name="Stores", number="09")
for k in range(7):                               # trays and closed cups, each in its slot
    rounded(b, home.inside(G, -.52, .94) @ T3(0, .030 + .034 * k, .29), (.44, .012, .36), kit.SHADE if k % 2 else kit.GREY, .005, 3)
for s in (1, -1):
    rounded(b, home.inside(G, -.52, .94) @ T3(s * .235, .14, .29), (.016, .28, .30), kit.DARK, .004, 2)
for k in range(6):
    home.keepsake(b, home.inside(G, .05 + .125 * k, .94) @ T3(0, 0, .34), "cup")
home.bar(b, G, -.82, .82, 1.045, .58)
for k in range(3):
    home.keepsake(b, home.inside(G, 1.02 + .20 * k, .94) @ T3(0, 0, .32), "tin")
home.bar(b, G, .84, 1.66, 1.045, .58)
finish(b, "Stores")

# a low wall of lockers keeps the light and the talk at the table away from the bunks
b = bmesh.new()
D_ = T3(.26, -1.00)
E1, E2 = D_ @ T3(0, 0) @ kit.RZ(-90) @ T3(0, .0), D_ @ kit.RZ(90)
w = 4.00 / 6
home.unit(b, E2, 4.00, 1.42, .40, [(-2 + k * w, -2 + (k + 1) * w - .004, .09, 1.40, "bronze" if k == 4 else "door") for k in range(6)], name="Divider", number=lambda k: f"{k + 12:02d}")
home.unit(b, E1, 4.00, 1.42, .20, [(-2.0, -.68, .09, .52, "blue"), (-2.0, -.68, .54, 1.40, "flat"), (-.66, .66, .09, .52, "blue"), (-.66, .66, .54, 1.40, "flat"), (.68, 2.0, .09, .52, "blue"), (.68, 2.0, .54, 1.40, "flat")], name="Divider_Back")
sweep(b, smooth([D_ @ Vector(q) for q in ((.10, -1.90, 1.455), (.10, -1.89, 1.520), (.10, -1.82, 1.540), (.10, 1.82, 1.540), (.10, 1.89, 1.520), (.10, 1.90, 1.455))], 5), .017, kit.BRONZE, 18)
m = E1 @ facing((0, -.222, .97), -Y)
rounded(b, m @ T3(0, 0, .012), (1.00, .46, .024), kit.SHADE, .010, 3)
home.framed(b, flat_at(m @ T3(-.45, -.1934, .0235)), .90, .3867, "duties", r=.014, rim=.009, high=.006, bend=1, mat=kit.BRONZE)
finish(b, "Divider")

# ================================================================ the long seat under the windows, and the bench where gear is mended
c = Vector(((LOOK_OUT[0][0][0] + LOOK_OUT[3][0][0]) / 2, (LOOK_OUT[0][0][1] + LOOK_OUT[3][0][1]) / 2, 0))
W = S.at(c.x, c.y)
home.settee("Window_Seat", W, 6.40, 9, .66, .905)
b = bmesh.new()
for k, u in enumerate((-1.75, 1.75), 1):
    home.board_(b, W @ T3(u, -1.22), 1.30, .56, .60, 1, f"LowTable_{k}")
home.potted("lily", b, W @ T3(-1.95, -1.22, .600), .0925, .120, True, random.Random(3), .72, dry=True, shape="lily_small_thirsty", turn=200)           # everybody thought that somebody else had watered it
finish(b, "LowTables")
b = bmesh.new()
V = T3(-5.55, 1.70)
for s in (1, -1):                                # cast legs, and a deep shelf for what waits to be mended
    for y in (1, -1):
        rounded(b, V @ T3(s * .98, y * .30, .43), (.085, .085, .84), kit.SHADE, .018, 4)
        rounded(b, V @ T3(s * .98, y * .30, .010), (.17, .17, .020), kit.DARK, .006, 3)
        for k in range(4):
            kit.fastener(b, V @ T3(s * .98 + .062 * (-1) ** k, y * .30 + .062 * (-1) ** (k // 2), .0198), .009)
    rounded(b, V @ T3(s * .98, 0, .24), (.060, .56, .060), kit.SHADE, .014, 3)
rounded(b, V @ T3(0, 0, .255), (1.96, .66, .030), kit.SHADE, .008, 3)
for y in (1, -1):
    sweep(b, [V @ Vector((-.95, y * .325, .40)), V @ Vector((.95, y * .325, .40))], .009, kit.BRONZE, 12)
for k, (x, w_, h_, c) in enumerate(((-.66, .50, .30, kit.GREY), (-.08, .44, .24, kit.PALE), (.36, .30, .34, kit.BLUE))):
    rounded(b, V @ T3(x, .02 * (-1) ** k, .272 + h_ / 2), (w_, .46, h_), c, .022, 4)
    rounded(b, V @ T3(x, .02 * (-1) ** k, .272 + h_ - .05), (w_ + .012, .472, .018), kit.DARK, .005, 3)
    for s in (1, -1):
        rounded(b, V @ T3(x + s * w_ * .30, .02 * (-1) ** k + .232, .272 + h_ - .05), (.050, .020, .070), kit.BRONZE, .006, 3)
rounded(b, V @ T3(.76, 0, .60), (.36, .60, .46), kit.SHADE, .012, 3)
for k in range(3):
    home.front(b, V @ facing((.76, .302, .445 + .155 * k), Y), .34, .148, ("blue", "drawer", "drawer")[k])
rounded(b, V @ T3(0, 0, .865), (2.20, .80, .060), kit.DARK, .010, 3)
rounded(b, V @ T3(0, 0, .902), (2.26, .84, .020), kit.SHADE, .007, 3)           # a steel top, with a mat where the work lies
rounded(b, V @ T3(-.10, .10, .9135), (1.00, .54, .005), kit.DARK, .002, 2)
rounded(b, V @ T3(0, -.400, 1.16), (2.20, .050, .52), kit.SHADE, .016, 4)       # the board for the tools
for k in range(3):
    home.front(b, V @ facing(((k - 1) * .70, -.4105, 1.16), -Y), .69, .44, ("flat", "blue", "flat")[k])
q = V @ facing((0, -.374, 1.16), Y)
rounded(b, q @ T3(0, 0, .001), (2.08, .42, .006), kit.DARK, .002, 2)
sweep(b, smooth([q @ Vector(p_) for p_ in ((-1.00, .085, .002), (-.99, .085, .055), (-.93, .085, .070), (.93, .085, .070), (.99, .085, .055), (1.00, .085, .002))], 4), .007, kit.BRONZE, 12)
for k in range(5):                               # spanners, from large to small
    x, l = .88 - .085 * k, .27 - .026 * k
    rounded(b, q @ T3(x, .02, .014), (.020 - .0015 * k, l, .008), kit.SHADE, .003, 2)
    for e in (1, -1):
        revolve(b, [(.012, -.006), (.022 - .002 * k, -.006), (.022 - .002 * k, .006), (.012, .006)], kit.SHADE, q @ T3(x, .02 + e * l / 2, .014), 24)
for k in range(6):                               # drivers, their grips up
    x = .40 - .062 * k
    revolve(b, [(0, 0), (.006, .001), (.011, .006), (.0125, .030), (.0105, .060), (.0125, .085), (.009, .096), (.0032, .098), (.0028, .100 + .10 + .012 * (k % 3)), (0, .101 + .10 + .012 * (k % 3))], [(kit.RED, kit.BLUE, kit.BRONZE)[k % 3]] * 6 + [kit.SHADE] * 3, q @ facing((x, .125, .034), (0, -1, 0), Z), 20, closed=False)
for k, x in enumerate((-.10, -.24)):             # two hammers with worn handles
    sweep(b, [q @ Vector((x, -.15, .026)), q @ Vector((x, .12, .026))], .0105, home.WOOD, 14)
    rounded(b, q @ T3(x, .135, .026), (.100 - .02 * k, .030, .030), kit.SHADE if k else kit.DARK, .006, 3)
for k, x in enumerate((-.42, -.56)):             # and two pairs of pliers
    for s in (1, -1):
        sweep(b, smooth([q @ Vector(p_) for p_ in ((x + s * .030, -.13, .020), (x + s * .026, -.04, .020), (x + s * .005, .045, .020), (x - s * .004, .060, .020), (x - s * .005, .120, .020))], 4), .0070, kit.RED if k else kit.BLUE, 12)
    revolve(b, [(.013, .012), (.013, .029), (0, .030)], kit.SHADE, q @ T3(x, .055), 20, closed=False)
rounded(b, q @ T3(-.82, .0, .030), (.26, .28, .050), kit.PALE, .012, 3)         # a meter
kit.middle(b, q @ T3(-.82, .050, .0555), .20, .14, fill=kit.TINT, r=.008, rim=.005, high=.004, mat=kit.BRONZE)          # dark until somebody measures something
for s in (1, -1):
    revolve(b, [(.020, 0), (.020, .010), (.016, .014), (0, .014)], kit.DARK, q @ T3(-.82 + s * .055, -.080, .055), 24, closed=False)
g = V @ T3(-.88, .22, .912)                      # the vise
rounded(b, g @ T3(0, 0, .018), (.20, .18, .036), kit.DARK, .010, 3)
revolve(b, [(.062, .030), (.062, .046), (.050, .056), (.044, .075)], kit.DARK, g, 32, closed=False)
rounded(b, g @ T3(0, -.045, .100), (.17, .075, .085), kit.BLUE, .012, 4)
rounded(b, g @ T3(0, .075, .100), (.17, .050, .085), kit.BLUE, .012, 4)
for y in (-.012, .055):
    rounded(b, g @ T3(0, y, .128), (.150, .012, .034), kit.SHADE, .002, 2)
rounded(b, g @ T3(.01, .0215, .150), (.070, .050, .070), kit.BRONZE, .008, 3)   # what it holds: a valve, half cleaned
revolve(b, [(.017, 0), (.017, .030), (.024, .034), (.024, .044), (.012, .046), (.012, .0)], kit.BRONZE, g @ T3(.01, .0215, .183), 28, closed=False)
sweep(b, [g @ Vector((0, .05, .080)), g @ Vector((0, .190, .080))], .012, kit.SHADE, 18)
sweep(b, [g @ Vector((-.085, .178, .100)), g @ Vector((.085, .178, .060))], .0055, kit.SHADE, 12)
for e in (1, -1):
    bmesh_ball = bmesh.ops.create_icosphere(b, subdivisions=3, radius=.010, matrix=g @ T3(-.085 * e, .178, .080 + .020 * e))
    kit.paint(bmesh_ball, kit.SHADE)
g = V @ T3(-.06, .10, .916) @ kit.RZ(-7)         # an air unit from a wall, open, with its cover beside it
for s in (1, -1):
    rounded(b, g @ T3(s * .255, 0, .050), (.014, .36, .100), kit.PALE, .004, 2)
    rounded(b, g @ T3(0, s * .173, .050), (.50, .014, .100), kit.PALE, .004, 2)
rounded(b, g @ T3(0, 0, .007), (.51, .35, .014), kit.PALE, .003, 2)
rounded(b, g @ T3(-.13, .05, .026), (.19, .19, .008), kit.TEAL, .002, 2)
for k in range(9):
    rounded(b, g @ T3(-.20 + .035 * (k % 5), .00 + .085 * (k // 5), .036), (.022, .030 + .02 * (k % 3), .014), (kit.DARK, kit.SHADE, kit.BRONZE)[k % 3], .003, 2)
revolve(b, [(.072, .014), (.072, .070), (.066, .074), (.060, .070), (.060, .020)], kit.SHADE, g @ T3(.12, .04), 40, closed=False)
for k in range(7):
    a = math.tau * k / 7
    rounded(b, g @ T3(.12 + .034 * math.cos(a), .04 + .034 * math.sin(a), .046) @ kit.RZ(math.degrees(a)) @ Matrix.Rotation(.6, 4, "X"), (.044, .024, .0025), kit.BRONZE, .001, 1)
revolve(b, [(.014, .020), (.014, .060), (0, .062)], kit.DARK, g @ T3(.12, .04), 20, closed=False)
for k, c in enumerate((kit.RED, kit.BLUE, kit.BRONZE, kit.DARK)):       # its wires lead to the meter's clips
    sweep(b, smooth([g @ Vector(p_) for p_ in ((-.04, .02 + .018 * k, .030), (-.02, -.05, .060 + .008 * k), (.05, -.10 - .008 * k, .040), (.16, -.12 + .010 * k, .030), (.19, -.06 + .012 * k, .060), (.18, .01 + .01 * k, .066))], 6), .0032, c, 8)
q = V @ T3(.52, .10, .916) @ kit.RZ(12)
rounded(b, q @ T3(0, 0, .007), (.38, .50, .010), kit.PALE, .004, 3)
for k in range(8):
    rounded(b, q @ T3(0, -.14 + .040 * k, .0125), (.26, .016, .005), kit.DARK, .002, 2)
for k in range(4):                               # four fasteners in a dish, so that none gets lost
    kit.fastener(b, V @ T3(.20 + .016 * (k % 2), .335 + .016 * (k // 2), .9200), .007)
revolve(b, [(.042, .0), (.046, .004), (.048, .018), (.045, .018), (.042, .006), (0, .0045)], kit.SHADE, V @ T3(.208, .343, .912), 36, closed=False)
g = V @ T3(.88, -.27, .912)                      # a lamp on an arm
revolve(b, [(.060, 0), (.060, .016), (.050, .024), (.018, .028), (.016, .050)], kit.DARK, g, 36, closed=False)
arm = [Vector(p_) for p_ in ((0, 0, .04), (.03, .02, .52), (-.42, .25, .74))]
for p_, q_ in zip(arm, arm[1:]):
    for s in (1, -1):
        sweep(b, [g @ (p_ + Vector((0, s * .012, 0))), g @ (q_ + Vector((0, s * .012, 0)))], .0055, kit.BRONZE, 12)
for p_ in arm[1:]:
    revolve(b, [(0, -.022), (.018, -.022), (.018, .022), (0, .022)], kit.DARK, g @ facing(p_, Y), 24, closed=False)
LAMP_AT = g @ Vector((-.44, .26, .700))
head = Matrix.Translation(LAMP_AT)
revolve(b, [(.105, -.018), (.108, -.010), (.090, .020), (.045, .044), (.020, .050), (0, .050)], kit.BLUE, head, 40, closed=False)
revolve(b, [(.105, -.018), (.100, -.016), (.088, .000), (0, .000)], [kit.BRONZE, kit.SHADE, kit.LIT], head, 40, closed=False)
finish(b, "Workbench")
block("Collision_Workbench", V @ T3(0, 0, .45), (2.26, .84, .92))
block("Collision_Workbench_Board", V @ T3(0, -.400, 1.17), (2.20, .07, .54))

# ================================================================ what the watch needs at 03:00, along the wall to the hallway
b = bmesh.new()
for k, x in enumerate((-3.30, -4.18), 1):
    home.suit_bay(b, f"Suit_{k:02d}", S.at(x, B), .88, .62)
G = S.at(-7.62, B)
home.unit(b, G, 6.00, 2.18, .58, [(-3.0, -2.10, .09, 2.16, "door"), (-2.08, -1.20, .09, 2.16, "door"), (-1.18, .30, .09, .92, "blue"), (-1.18, .30, .94, 2.16, "flat"), (.32, 1.20, .09, .92, "drawer"), (.32, 1.20, .94, 1.54, "open"), (.32, 1.20, 1.56, 2.16, "door"),
                                  (1.22, 2.10, .09, 2.16, "door"), (2.12, 3.0, .09, 2.16, "door")], name="Gear", number="10")
home.books(b, home.inside(G, .60, .94) @ T3(0, 0, .22), .44, 71, .18, (.20, .27))         # the manuals of everything that breaks
home.keepsake(b, home.inside(G, 1.02, .94) @ T3(0, 0, .32), "tin")
home.bar(b, G, .32, 1.20, 1.045, .58)
home.picture(b, G @ facing((-.44, -.606, 1.60), -Y), home.NAMES, .95, kit.BRONZE)       # the ship's own list, where everybody passes it
finish(b, "Gear")

b = bmesh.new()
home.carpet(b, [(-2.66, 4.72), (-2.66, 1.70), (X0 - .08, 1.70), (X0 - .08, 3.56), (A - .08, 3.56), (A - .08, FACE + .03), (CORE - .15, FACE + .03), (CORE - .15, -FACE - .03), (A - .08, -FACE - .03), (A - .08, -3.56),
                (X0 - .08, -3.56), (X0 - .08, -B + .08), (-5.02, -B + .08), (-10.22, 1.98), (-11.54, 4.72)])
finish(b, "Carpets", recalc=False)
home.canopy("Canopy_Table", M, 4.10, 2.40)
home.canopy("Canopy_Window", W @ T3(0, -1.02), 6.20, 1.50)
b = bmesh.new()
for m, w in ((facing((-2.78, 3.6, .30), -X), .40), (facing((X0 - .020, B - .6, .30), -X), .40), (facing((X0 - .020, -B + .6, .30), -X), .40), (wall(A, 2.45, .30), .40), (wall(A, -2.45, .30), .40)):
    kit.battery(b, m @ T3(0, 0, .012), w, .050)
finish(b, "Fittings")
spots = home.down([(-1.0, 3.6, (-1.0, 3.7, 0), 26), (-3.6, -1.75, (-3.6, -1.75, .74), 32, 2.32), (-1.5, -1.75, (-1.5, -1.75, .74), 32, 2.32), (-2.1, -3.6, (-2.1, -4.4, 1.0), 26), (-5.55, 1.70, (-5.55, 1.70, .9), 30), (-.9, 1.5, (-.9, 1.5, 0), 26), (1.20, -.9, (1.2, -.9, 0), 24),
                   (2.2, 2.50, (2.2, 2.5, 0), 120), (4.3, 2.50, (4.3, 2.5, 0), 120), (6.4, 2.50, (6.4, 2.5, 0), 120), (2.2, -2.50, (2.2, -2.5, 0), 120), (4.3, -2.50, (4.3, -2.5, 0), 120), (6.4, -2.50, (6.4, -2.5, 0), 120),
                   (-6.0, 3.3, (-6.2, 4.2, 1.1), 24), (-8.4, 3.3, (-8.4, 4.2, 1.1), 24), (2.95, -.1, (2.95, .2, .6), 46), (4.15, -.1, (4.15, .2, .6), 46), (5.5, .42, (5.5, .1, 0), 46), (6.75, 0, (6.75, 0, .6), 40)], H)
empty("Entry_01", (DOOR[0], B - .7, 0), (0, -1, 0))
for k, (F, off) in enumerate(((V @ kit.RZ(180), .88), (S.at(-2.10, -B), 1.15), (T3(3.46, W0), .90)), 1):         # the workbench, the stores, the basins
    empty(f"Interact_{k:02d}", F @ Vector((0, -off, 0)), F.to_3x3() @ Y)
empty("Ship_Origin", -SHIP_AT, (0, -1, 0))
kit.tidy(root)
solid_room.close(root, also=[(x, y, z) for x, y in ((-1.0, 3.9), (1.05, 2.55), (.6, .7), (-3.3, .9), (-7.6, .3), (-4.9, 3.35), (4.2, 2.5), (6.4, 2.5), (1.0, -2.5), (4.2, -2.5), (6.4, -2.5), (2.6, -.2), (4.15, -.1), (5.5, .4), (5.05, -.15), (5.95, -.15)) for z in (1.2, 1.7)]
                 + [o.matrix_world.translation + Z * .40 for o in root.children_recursive if o.name.startswith("Bed_")])
beds = [(o.matrix_world.translation, o.name[-2:]) for o in root.children_recursive if o.name.startswith("Bed_")]
for o in home.panes({"BunkThings": "Bunk", "EntryFittings": dict(room="Wall", door="Door"), "Divider": "Wall"}):
    if o.name.startswith("Screen_Bunk_"):        # each has the number of its bunk
        mid = o.matrix_world @ (sum((Vector(c) for c in o.bound_box), Vector()) / 8)
        o["bed"] = min(beds, key=lambda q: (q[0] - mid).length)[1]
for o in [o for o in root.children_recursive if "bed" in o]:
    o.name = "Screen_Bed_" + o["bed"]
for o in [o for o in root.children_recursive if "bed" in o]:
    del o["bed"]
kit.seats()
home.lights(S, spots)
home.canopies()
for k, (F, _) in enumerate(BLOCKS, 1):           # the lights in the bunks
    for p in sorted(room_lamps.glowing(f"BunkFrame_{k:02d}", "Cabin light"), key=lambda q: q.middle[2])[:4]:
        lamps.add("Bunk", p, 11.0, color=(1, .86, .68), toward=F.to_3x3() @ Vector((.15, -.25, -1)), sizes=(.03, .36), alert="same", power_loss="same")
lamps.add("Niche", [p for n_ in ("Core", "Stores", "Gear") for p in room_lamps.glowing(n_, "Cabin light")], 60, color=home.WARM, toward=(0, 0, -1), alert="same", power_loss="dim")
lamps.add("Mirror", room_lamps.glowing("Washroom", "Cabin light"), 27, color=home.WARM, toward=(0, 0, -1), alert="same", power_loss="dim")
lamps.add("Bench", room_lamps.glowing("Workbench", "Cabin light"), 16, color=home.WARM, shape="disc", toward=(0, 0, -1), sizes=(.16, .16), cone=120, alert="same", power_loss="off")
lamps.add("Emergency", room_lamps.glowing("Fittings", "Emergency light"), 5 * 22, toward=lambda p: (p.normal[0], p.normal[1], -.15), **home.battery)
home.night()
lamps.report()
path = os.path.join(home.OUT, "common_resolve_crew_quarters.glb")
kit.export(root, path)
with open(path, "rb") as f:                      # a clip starts with its curtain closed; in the file the bunks that nobody sleeps in stand open
    raw = f.read()
size = struct.unpack("<I", raw[12:16])[0]
tree = json.loads(raw[20:20 + size])
for node in tree["nodes"]:
    if node.get("name") in {f"Bunk_{k:02d}" for k in range(1, 13) if k not in CLOSED}:
        node["scale"] = [.13, 1, 1]
text = json.dumps(tree, separators=(",", ":"), ensure_ascii=False).encode()
text += b" " * (-len(text) % 4)
raw = text + raw[20 + size:]
with open(path, "wb") as f:
    f.write(struct.pack("<4sIIII", b"glTF", 2, 20 + len(raw), len(text), 0x4E4F534A) + raw)
