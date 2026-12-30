"""Builds the medical bay of the Unspoken Answer: calm, warm and private.

Run:  python ../tools/run_blender.py build_medical_bay.py [picture names]      (after build_character.py)

Writes unspoken_answer_medical_bay.blend/.glb and renders 64 and 65. Metres; origin on the floor, forward is -Y.
The Assembly's idea of care is that nothing said here travels. Every bed stands inside its own folded screen, under a
quilted hood that swallows sound, with a chair for a friend inside the screen. Light is warm and comes from the side.
Two crew beds, one wide adjustable bed for visitors of other shapes, a treatment bed with a travelling scanner arch, and a
closed room for surgery or isolation.
"""
import os
HERE = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(HERE, "build_engine_room.py"), encoding="utf8") as f:
    exec(f.read().split("# ======================== ROOM KIT END")[0])
for name, color, metal, rough, glow, alpha in (("Care panel", (.235, .200, .245), 0, .75, 0, 1), ("Care cloth", (.330, .270, .300), 0, .95, 0, 1), ("Care quilt", (.120, .058, .105), 0, .95, 0, 1),
                                               ("Care lamp", (1.0, .66, .44), 0, .5, 2.2, 1), ("Care glass", (.40, .34, .42), 0, .08, 0, .16), ("Care floor", (.075, .060, .085), 0, .7, 0, 1)):
    MATS.append(material(name, color, metal, rough, glow, alpha))
PALE, CLOTH, QUILT, WARM, CLEAR, SOFT = range(len(MATS) - 6, len(MATS))
root = new_empty("UnspokenAnswerMedicalBay", None, size=1)
SHIP = Vector((2.2, -17.9, 2.3))                     # where this room's origin lies inside the ship; same axes
new_empty("Ship_Origin", root, T(*-SHIP), 2, "ARROWS")
WX, WY, TOP = 4.2, 3.7, 2.8
ROOM = {"Floor": ((0, 0, -1), (0, 0, 0)), "Ceiling": ((0, 0, 1), (0, 0, TOP)), "Front": ((0, -1, 0), (0, -WY, 0)), "Rear": ((0, 1, 0), (0, WY, 0)),
        "Port": ((1, 0, 0), (WX, 0, 0)), "Stbd": ((-1, 0, 0), (-WX, 0, 0)), "PortSlope": ((1, 0, .8), (WX, 0, 2.25)), "StbdSlope": ((-1, 0, .8), (-WX, 0, 2.25))}
room = panelled(ROOM, (1.7, 1.2), {k: PALE for k in ROOM} | {"Floor": SOFT}, [("Rear", (0, WY, 1.16), 1.5, 2.3)])
sliding_door("Door", T(0, WY, 0))
bm = bmesh.new()
add = lambda x, y, z, sx, sy, sz, m, rot=Matrix(): box(bm, T(x, y, z) @ rot, (sx, sy, sz), m)
for y in (-2.45, -.05, 1.35):                        # ceiling ribs with a warm line on each side
    add(0, y, TOP - .05, 7.4, .16, .10, PLUM)
    for s in (-1, 1):
        add(-.4 if y < 0 else 0, y + s * .11, TOP - .03, 5.2, .03, .03, WARM)
for s in (-1, 1):                                    # wall lamps behind a lip, so the light grazes the wall
    add(s * (WX - .06), 1.0 if s < 0 else 1.6, 2.12, .08, 5.0 if s < 0 else 3.8, .10, PLUM)
    add(s * (WX - .05), 1.0 if s < 0 else 1.6, 2.19, .05, 4.8 if s < 0 else 3.6, .02, WARM)
finish(bm, "RoomRibs", root)

# ================================================================ furniture
def bed(tag, e, w=.86, ln=2.05, top=.62, raise_=0, treat=False):
    """Bed with its head toward local +Y. raise_ tilts the back rest."""
    bm = bmesh.new()
    b = lambda x, y, z, sx, sy, sz, m, rot=Matrix(): box(bm, e @ T(x, y, z) @ rot, (sx, sy, sz), m)
    b(0, 0, .05, w * .62, ln * .55, .10, BLACK)
    b(0, 0, (top - .14) / 2 + .04, w * .36, ln * .30, top - .22, SILVER)
    b(0, 0, top - .14, w, ln, .07, PLUM)
    b(0, 0, top - .185, w * .8, ln * .94, .03, SILVER)
    split = ln * .16                                 # where back and legs meet
    leg, back = ln / 2 + split, ln / 2 - split
    n = 3 if w > 1 else 2                            # the visitor bed is made of sections that can spread or fold away
    for part, (y0, y1) in enumerate(((-ln / 2 + .02, split - .01), (split + .01, ln / 2 - .02))):
        for k in range(n if w > 1 else 1):
            sw = (w - .06) / (n if w > 1 else 1)
            x = -w / 2 + .03 + (k + .5) * sw if w > 1 else 0
            c, h = Vector((x, (y0 + y1) / 2, top - .045)), .11
            rot = Matrix()
            if part and raise_:
                rot = T(0, split, top - .10) @ R(raise_, "X") @ T(0, -split, -top + .10)
            fr = e @ rot @ T(*c)
            q = lambda z, d: [fr @ Vector((sx * (sw / 2 - .008 - d), sy * ((y1 - y0) / 2 - d), z)) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            loft(bm, [q(-h / 2, .015), q(-h / 2 + .02, 0), q(h / 2 - .025, 0), q(h / 2, .025)], CLOTH)
    rot = T(0, split, top - .10) @ R(raise_, "X") @ T(0, -split, -top + .10) if raise_ else Matrix()
    fr = e @ rot @ T(0, ln / 2 - .22, top + .045)
    q = lambda z, d: [fr @ Vector((sx * (.25 - d), sy * (.15 - d), z)) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    loft(bm, [q(-.04, .03), q(-.01, 0), q(.02, .005), q(.045, .05)], PALE)
    if not treat:
        b(0, -ln / 2 + .32, top + .028, w - .02, .46, .035, QUILT)              # folded quilt at the foot
        b(0, -ln / 2 + .34, top + .055, w - .08, .36, .025, QUILT)
    for s in (-1, 1):                                # low side rails with a warm line below
        y0, y1 = (.05, ln / 2 - .25)
        rod(bm, e @ Vector((s * (w / 2 + .03), y0, top + .17)), e @ Vector((s * (w / 2 + .03), y1, top + .17)), .016, SILVER, 8)
        for y in (y0, y1):
            rod(bm, e @ Vector((s * (w / 2 + .03), y, top - .12)), e @ Vector((s * (w / 2 + .03), y, top + .17)), .013, SILVER, 6)
        b(s * w / 2, 0, top - .19, .02, ln * .8, .015, WARM)
    if w > 1:                                        # handles that move the sections
        for y in (-.7, .0):
            for s in (-1, 1):
                turned(bm, e @ T(s * (w / 2 + .02), y, top - .14) @ R(90 * s, "Y"), ((0, .05), (.03, .05), (.04, .035)), SILVER, 10)
    finish(bm, tag, root)
    fr = e.copy()
    new_empty(f"{tag}_Lie", root, e @ T(0, 0, top + .01), .4, "ARROWS")          # head toward its +Y
    collision(tag, root, box_points(e @ T(0, 0, (top + .15) / 2), (w + .06, ln, top + .15)))


def headboard(bm, e, w, ln, readings=True):
    """Wall panel at the head: a quiet screen, a lamp, and the quilted hood that swallows sound."""
    b = lambda x, y, z, sx, sy, sz, m, rot=Matrix(): box(bm, e @ T(x, y, z) @ rot, (sx, sy, sz), m)
    y = ln / 2 + .07
    b(0, y, 1.00, w + .30, .06, 1.10, PLUM)
    b(0, y - .035, .98, w + .10, .02, .60, QUILT)
    for i in range(int((w + .1) / .16)):
        b(-(w + .1) / 2 + .10 + i * .16, y - .048, .98, .015, .012, .58, PLUM)
    for z, d0, d1 in ((1.72, .0, .52),):
        arm = [[e @ Vector((s * (w / 2 + .12), y - d, zz)) for s in (-1, 1)] for d, zz in ((.0, z), (.30, z + .09), (.56, z - .02))]
        loft(bm, [[p[0] for p in arm] + [q + e.to_3x3() @ Vector((0, 0, -.07)) for q in [p[0] for p in arm][::-1]], [p[1] for p in arm] + [q + e.to_3x3() @ Vector((0, 0, -.07)) for q in [p[1] for p in arm][::-1]]], QUILT)
    b(0, y - .06, 1.60, w * .7, .04, .03, WARM)
    if readings:
        s = e @ T(w / 2 + .02, y - .12, 1.32) @ R(-24, "Z") @ R(90, "X")
        box(bm, s, (.40, .26, .03), BLACK)
        box(bm, s @ T(0, 0, .018), (.36, .22, .008), GLASS)
        for i in range(3):
            box(bm, s @ T(-.04, -.06 + i * .055, .024), (.24 - i * .05, .010, .005), WARM if i != 1 else LIGHT, False)
        box(bm, s @ T(.13, .02, .024), (.03, .12, .005), WARM, False)


def chair(bm, m):
    """A chair for a friend. Faces local -Y; cushion .43 m high."""
    b = lambda x, y, z, sx, sy, sz, mt, rot=Matrix(): box(bm, m @ T(x, y, z) @ rot, (sx, sy, sz), mt)
    loft(bm, [[m @ Vector((x, y, z)) for x, y in ((-.24 + c, -.33 + c), (.24 - c, -.33 + c), (.24 - c, .17), (-.24 + c, .17))] for z, c in ((.33, .02), (.35, 0), (.41, 0), (.43, .03))], CLOTH)
    b(0, .235, .74, .46, .08, .60, CLOTH, R(-7, "X"))
    b(0, .285, .70, .50, .03, .62, PLUM, R(-7, "X"))
    for s in (-1, 1):
        b(s * .25, -.05, .30, .03, .46, .05, SILVER)
        for y in (-.26, .20):
            rod(bm, m @ Vector((s * .25, y, 0)), m @ Vector((s * .25, y * .9, .31)), .016, SILVER, 6)


def screen(name, x, y0, y1, ht=1.9):
    """Folded privacy screen across the room's width direction, in four leaves."""
    bm = bmesh.new()
    n = 4
    pts = [Vector((lerp(y0, y1, i / n), x + (.07 if i % 2 else -.07), 0)) for i in range(n + 1)]
    for a, b_ in zip(pts, pts[1:]):
        d = b_ - a
        fr = basis(d, Z.cross(d) * -1, (a + b_) / 2 + Z * (.12 + (ht - .12) / 2))
        box(bm, fr, (d.length - .02, ht - .12, .035), PALE)
        box(bm, fr, (d.length - .10, ht - .26, .045), QUILT)
    for p in pts:
        rod(bm, p, p + Z * (ht + .03), .017, SILVER, 8)
    finish(bm, name, root)
    collision(name, root, [(x_, y_, z) for x_ in (y0, y1) for y_ in (x - .09, x + .09) for z in (0, ht)])


BEDS = [("Bed_01", T(-2.98, -.35, 0) @ R(90, "Z"), .86, 2.05, 24), ("Bed_02", T(-2.98, 2.10, 0) @ R(90, "Z"), .86, 2.05, 0), ("Bed_Visitor", T(2.72, 1.95, 0) @ R(-90, "Z"), 1.20, 2.50, 0)]
heads = bmesh.new()
for tag, e, w, ln, up in BEDS:
    bed(tag, e, w, ln, .55 if w > 1 else .62, up)
    headboard(heads, e, w, ln)
finish(heads, "BedHeads", root)
CHAIRS = [T(-3.05, .72, 0), T(-3.05, 3.17, 0), T(2.75, 3.22, 0), T(-1.74, -2.72, 0) @ R(90, "Z")]
bm = bmesh.new()
for n, m in enumerate(CHAIRS):
    chair(bm, m)
    new_empty(f"Seat_{n + 1:02d}", root, m, .4, "ARROWS")
    collision(f"Chair_{n + 1}", root, box_points(m @ T(0, -.02, .5), (.52, .64, 1.0)))
finish(bm, "FriendChairs", root)
screen("Screen_1", 1.18, -4.0, -1.95)
screen("Screen_2", .98, 2.05, 4.0)

# ---- treatment bed and its scanner arch
TB = T(-.55, -2.05, 0) @ R(180, "Z")                 # head toward the bow
bed("Bed_Treatment", TB, .82, 2.10, .80, 0, True)
bm = bmesh.new()
for s in (-1, 1):                                    # rails in the floor
    box(bm, TB @ T(s * .68, 0, .03), (.10, 2.7, .06), BLACK)
    box(bm, TB @ T(s * .68, 0, .065), (.04, 2.66, .02), SILVER)
finish(bm, "ScannerRails", root)
hold_ = new_empty("Scanner_Park", root, TB @ T(0, 1.22, 0), .3)
bm = bmesh.new()
arch = lambda k: [(.66 * k, .10), (.72 * k, .95), (.40 * k, .80 + .74 * k), (-.40 * k, .80 + .74 * k), (-.72 * k, .95), (-.66 * k, .10)]
o_, i_ = arch(1.0), [(.56, .10), (.62, .92), (.34, 1.42), (-.34, 1.42), (-.62, .92), (-.56, .10)]
for a in range(5):
    q = [o_[a], o_[a + 1], i_[a + 1], i_[a]]
    loft(bm, [[Vector((x, -.13, z)) for x, z in q], [Vector((x, .13, z)) for x, z in q]], PALE if a % 2 else PLUM)
    m0, m1 = Vector((i_[a][0], 0, i_[a][1])), Vector((i_[a + 1][0], 0, i_[a + 1][1]))
    d = m1 - m0
    if 0 < a < 4:
        box(bm, basis(d, d.cross(Y) * (-1 if d.cross(Y).dot(Vector((0, 0, .9)) - m0) < 0 else 1), (m0 + m1) / 2), (d.length - .10, .05, .03), WARM)
for s in (-1, 1):
    box(bm, T(s * .61, 0, .10), (.16, .34, .12), BLACK)
box(bm, T(0, -.14, 1.48), (.40, .03, .08), GLASS)
box(bm, T(0, -.16, 1.48), (.26, .01, .015), WARM)
arch_ = finish(bm, "Scanner_Arch", hold_)
keys("Scanner_Sweep", arch_, "location", [(1, (0, 0, 0)), (12, (0, 0, 0)), (96, (0, -2.28, 0)), (108, (0, -2.28, 0)), (170, (0, 0, 0)), (181, (0, 0, 0))])
beam_ = new_empty("Scanner_LightLine", arch_, T(0, 0, .86), .1)
bm = bmesh.new()
box(bm, Matrix(), (.74, .02, .012), WARM)
line = finish(bm, "Scanner_Line", beam_, Matrix.Diagonal((.05, 1, 1, 1)))
keys("Scanner_Sweep", line, "scale", [(1, (.05, 1, 1)), (8, (.05, 1, 1)), (16, (1, 1, 1)), (164, (1, 1, 1)), (174, (.05, 1, 1)), (181, (.05, 1, 1))])
collision("Scanner_Arch", arch_, [(x, y, z) for x in (-.72, .72) for y in (-.13, .13) for z in (1.42, 1.55)])

# ---- the closed room for surgery or isolation
IX, IY, DX, DW = 1.45, -.45, 2.25, 1.10              # its corner, and the middle and width of its door
bm = bmesh.new()
add(IX, (-WY + IY) / 2, .45, .10, IY + WY, .90, PLUM)
add(IX, (-WY + IY) / 2, 1.55, .04, IY + WY - .1, 1.30, CLEAR)
add(IX, (-WY + IY) / 2, 2.50, .12, IY + WY, .60, PALE)
for y in (-WY + .06, -2.05, IY):
    add(IX, y, TOP / 2, .14, .12, TOP, SILVER)
right = DX + DW / 2
add((IX + DX - DW / 2) / 2, IY, 1.1, DX - DW / 2 - IX, .10, 2.2, PLUM)
add((right + WX) / 2, IY, .45, WX - right, .08, .90, PLUM)
add((right + WX) / 2, IY, 1.55, WX - right, .04, 1.30, CLEAR)
add((IX + WX) / 2, IY, 2.50, WX - IX, .12, .60, PALE)
for x in (DX - DW / 2 - .04, right + .04):
    add(x, IY, 1.12, .08, .16, 2.24, SILVER)
add(DX, IY + .09, 2.30, DW, .04, .05, WARM)
add(DX + .4, IY + .13, 2.24, 2.0, .06, .05, SILVER)      # the door's track
add(right + .24, IY + .10, 1.05, .16, .08, .26, BLACK)
add(right + .24, IY + .15, 1.08, .10, .01, .08, WARM)
finish(bm, "Isolation_Walls", root)
leaf_ = new_empty("IsolationDoor_Track", root, T(DX, IY + .13, 1.10), .2)
bm = bmesh.new()
box(bm, T(0, 0, -.62), (DW, .05, .96), PALE)
box(bm, T(0, 0, .48), (DW - .12, .03, 1.24), CLEAR)
for s in (-1, 1):
    box(bm, T(s * (DW / 2 - .04), 0, .0), (.08, .06, 2.20), SILVER)
box(bm, T(-.40, .05, -.02), (.04, .05, .36), SILVER)
d_ = finish(bm, "IsolationDoor", leaf_)
collision("IsolationDoor", d_, box_points(Matrix(), (DW, .06, 2.2)))
keys("IsolationDoor_Open", d_, "location", [(1, (0, 0, 0)), (4, (0, 0, 0)), (32, (DW - .06, 0, 0))])
OP = T(3.05, -2.25, 0) @ R(180, "Z")
bed("Bed_Surgery", OP, .74, 2.0, .86, 0, True)
bm = bmesh.new()                                     # ceiling column: a ring of lamps and two folded instrument arms
c = OP @ Vector((0, .15, 0))
turned(bm, T(c.x, c.y, 2.50), ((0, .10), (.05, .16), (.28, .16)), PLUM, 14)
turned(bm, T(c.x, c.y, 2.18), ((0, .30), (.0, .42), (.07, .42), (.10, .30)), PALE, 10)
for k in range(5):
    a = 2 * math.pi * k / 5
    turned(bm, T(c.x + .32 * math.cos(a), c.y + .32 * math.sin(a), 2.165), ((0, .065), (.02, .065)), WARM, 10)
rod(bm, (c.x, c.y, 2.24), (c.x, c.y, 2.54), .05, SILVER, 10)
for s in (-1, 1):
    j = [Vector((c.x + s * .12, c.y, 2.46)), Vector((c.x + s * .74, c.y - .30, 2.40)), Vector((c.x + s * .80, c.y - .62, 1.92)), Vector((c.x + s * .56, c.y - .72, 1.62))]
    for a, b_ in zip(j, j[1:]):
        rod(bm, a, b_, .028, SILVER, 8)
    for q in j[1:3]:
        turned(bm, T(q.x, q.y, q.z - .05), ((0, .05), (.10, .05)), PLUM, 10)
    turned(bm, basis(Y, j[3] - j[2], j[3]), ((-.02, .045), (.10, .045), (.16, .015), (.20, .012)), PALE, 10)
for x, z0, z1 in ((3.92, .0, .95),):                 # instrument cabinet on the port wall
    add(x, -2.2, .47, .50, 2.2, .94, PALE)
    for i in range(4):
        for k in range(3):
            add(x - .26, -3.0 + i * .54, .18 + k * .29, .02, .48, .25, CLOTH)
            add(x - .28, -3.0 + i * .54, .25 + k * .29, .02, .16, .02, SILVER)
    add(x, -2.2, .955, .54, 2.24, .03, SILVER)
    for i in range(5):
        turned(bm, T(x, -3.0 + i * .22, .97), ((0, .045), (.10 + .03 * (i % 3), .045), (.13 + .03 * (i % 3), .02)), (CLEAR, PLUM, SILVER)[i % 3], 10)
    add(x, -1.55, 1.02, .34, .42, .10, PLUM)
add(4.1, -2.2, 1.55, .04, 1.3, .60, BLACK)
add(4.07, -2.2, 1.55, .02, 1.2, .52, GLASS)
for i in range(5):
    add(4.055, -2.35 + .06 * (i % 2), 1.38 + i * .085, .006, .6 + .08 * i, .012, WARM if i % 2 else LIGHT)
finish(bm, "SurgeryFittings", root)

# ---- the medic's station, supplies and a basin
bm = bmesh.new()
MED = T(-3.10, -3.20, 0)
desk(bm, MED, 1.5, 21)
add(-3.10, -3.64, 1.62, 1.6, .05, .62, BLACK)
add(-3.10, -3.61, 1.62, 1.5, .02, .54, GLASS)
rs = random.Random(8)
for i in range(4):                                   # one calm line of readings per bed
    z = 1.44 + i * .12
    for k in range(12):
        add(-3.70 + k * .075, -3.597, z, .05, .006, .012 + .04 * rs.random(), WARM if i % 2 else LIGHT)
    add(-2.55, -3.597, z, .18, .006, .03, WARM)
finish(bm, "MedicStation", root)
new_empty("Stand_01", root, T(-3.10, -2.62, 0), .4, "ARROWS")
bm = bmesh.new()


def cupboard(e, w, seed):
    r = random.Random(seed)
    b = lambda x, y, z, sx, sy, sz, m: box(bm, e @ T(x, y, z), (sx, sy, sz), m)
    b(0, 0, .43, w, .46, .86, PALE)
    n = max(2, round(w / .5))
    for i in range(n):
        for k in range(3):
            b(-w / 2 + (i + .5) * w / n, -.235, .16 + k * .27, w / n - .03, .02, .24, CLOTH)
            b(-w / 2 + (i + .5) * w / n, -.255, .23 + k * .27, .16, .02, .02, SILVER)
    b(0, 0, .875, w + .03, .49, .03, SILVER)
    b(0, .22, 1.62, w, .02, .92, PALE)               # an open case with a glass front
    for z in (1.17, 2.07):
        b(0, .10, z, w, .26, .02, PALE)
    for s in (-1, 1):
        b(s * (w / 2 - .01), .10, 1.62, .02, .26, .92, PALE)
    b(0, -.035, 1.62, w - .06, .02, .84, CLEAR)
    for k in range(3):                               # open shelves behind glass: jars, folded cloth, boxes
        z = 1.22 + k * .28
        b(0, .08, z, w - .05, .20, .02, SILVER)
        x = -w / 2 + .10
        while x < w / 2 - .10:
            kind, s = r.randrange(3), .06 + .05 * r.random()
            if kind == 0:
                turned(bm, e @ T(x + s / 2, .05, z + .01), ((0, s / 2), (.12, s / 2), (.15, s / 3)), QUILT, 8)
            elif kind == 1:
                b(x + s / 2, .06, z + .07, s, .14, .12, CLOTH)
            else:
                b(x + s / 2, .06, z + .05, s, .14, .08, PLUM)
            x += s + .035
    b(0, -.03, 1.15, w - .1, .03, .02, WARM)


cupboard(T(.72, -3.42, 0) @ R(180, "Z"), 1.25, 3)
cupboard(T(-1.72, 3.42, 0), 1.10, 5)
e = T(1.55, 3.44, 0)                                 # basin by the door
box(bm, e @ T(0, 0, .40), (.60, .42, .80), PLUM)
loft(bm, [[e @ Vector((x * k, y * k - .02, z)) for x, y in ((-.30, -.22), (.30, -.22), (.30, .22), (-.30, .22))] for z, k in ((.78, .9), (.90, 1.0), (.90, .86), (.82, .60))], PALE, False)
box(bm, e @ T(0, -.02, .82), (.37, .28, .01), SILVER)
pipe(bm, [e @ Vector((0, .20, .88)), e @ Vector((0, .20, 1.10)), e @ Vector((0, .02, 1.12)), e @ Vector((0, .0, 1.04))], .016, SILVER, 8)
box(bm, e @ T(0, .23, 1.55), (.50, .03, .60), SILVER)
box(bm, e @ T(0, .22, 1.90), (.50, .04, .03), WARM)
finish(bm, "Supplies", root)

# ================================================================ markers and collision
new_empty("Entry_01", root, T(0, WY - .5, 0), .4, "ARROWS")
new_empty("Entry_02", root, T(DX, IY + .5, 0), .4, "ARROWS")
for n, (what, m) in enumerate((("Scanner", TB @ T(.98, .2, 0) @ R(-90, "Z")), ("MedicStation", T(-3.10, -2.62, 0)), ("Surgery", OP @ T(.80, .1, 0) @ R(-90, "Z")), ("Supplies", T(.72, -2.75, 0)), ("VisitorBed", T(1.15, 1.5, 0) @ R(90, "Z")), ("Basin", T(1.2, 2.95, 0) @ R(180, "Z")))):
    new_empty(f"Interact_{n + 1:02d}_{what}", root, m, .4, "ARROWS")
solid("Floor", -WX, WX, -WY, WY + 2.1, -.2, 0)
solid("Wall_Port", WX, WX + .2, -WY, WY, 0, TOP)
solid("Wall_Stbd", -WX - .2, -WX, -WY, WY, 0, TOP)
solid("Wall_Front", -WX, WX, -WY - .2, -WY, 0, TOP)
solid("Wall_RearA", -WX, -.75, WY, WY + .2, 0, TOP)
solid("Wall_RearB", .75, WX, WY, WY + .2, 0, TOP)
solid("Wall_RearTop", -.75, .75, WY, WY + .2, 2.3, TOP)
solid("Ceiling", -WX, WX, -WY, WY, TOP, TOP + .2)
solid("Isolation_Side", IX - .06, IX + .06, -WY, IY, 0, TOP)
solid("Isolation_FrontA", IX, DX - DW / 2, IY - .06, IY + .06, 0, TOP)
solid("Isolation_FrontB", right, WX, IY - .06, IY + .06, 0, TOP)
solid("Isolation_FrontTop", DX - DW / 2, right, IY - .06, IY + .06, 2.2, TOP)
solid("SurgeryCabinet", 3.65, WX, -3.32, -1.08, 0, 1.0)
solid("MedicDesk", -3.85, -2.35, -3.46, -2.98, 0, 1.08)
solid("Cupboard_1", .09, 1.36, -WY, -3.16, 0, 2.1)
solid("Cupboard_2", -2.28, -1.16, 3.16, WY, 0, 2.1)
solid("Basin", 1.24, 1.86, 3.20, WY, 0, .92)

ALL, REST, seen = write_out("unspoken_answer_medical_bay.glb")

# ================================================================ presentation
LIGHTS, cam = space_scene()
for o in LIGHTS:
    o.data.energy = 0
for p, e_, c in (((-2.6, .5, 2.45), 60, None), ((-.4, -1.9, 2.5), 75, None), ((0, 1.9, 2.5), 80, None), ((2.8, 1.6, 2.4), 60, None), ((3.0, -2.1, 2.05), 45, (1, .88, .80)), ((-3.1, -2.4, 2.2), 35, None), ((0, WY + 1, 2.2), 25, None), ((.9, -.9, 1.2), 14, (1, .40, .60))):
    lamp("Room lamp", p, e_ * 2.6, c or (1, .80, .64), .45)
CREW0 = load_crew()
LIE = R(-90, "X")                                    # standing figure to lying on its back, head toward +Y
rest_pose = merged(stand(), upper_arm_L=[(Y, 40)], upper_arm_R=[(Y, -40)], forearm_L=[(X, -4)], forearm_R=[(X, -4)], hand_L=[(Z, 0)])
person_at(TB @ T(0, -.93, .80 + .155) @ LIE, rest_pose)
hands = {"upper_arm_L": [(Y, 30), (X, -14)], "upper_arm_R": [(Y, -30), (X, -14)], "forearm_L": [(X, -58)], "forearm_R": [(X, -58)]}
person_at(TB @ T(1.0, .10, 0) @ R(-90, "Z"), merged(stand(), **hands, head=[(X, 20)]))
person_at(CHAIRS[3], sit(0, 0, 4), SEAT_DROP)
person_at(T(-3.10, -2.62, 0), merged(stand(), **hands, head=[(X, 8)]))
bpy.context.view_layer.update()
walk_test(REST, ("Door_Open", "IsolationDoor_Open"), {
    "door to treatment bed": [(0, 3.0, 0), (0, .2, 0), (.55, -.3, 0), (.55, -2.3, 0)],
    "to the medic's station": [(0, .2, 0), (-1.55, -.40, 0), (-1.62, -1.15, 0), (-2.5, -1.35, 0), (-3.05, -2.45, 0)],
    "round the closed room": [(2.25, -1.0, 0), (2.05, -2.4, 0)],
    "to the crew beds": [(-.6, 1.8, 0), (-1.45, 1.75, 0)],
    "to the visitor bed": [(.4, 2.2, 0), (1.0, 2.2, 0)]})
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "unspoken_answer_medical_bay.blend"))
take("64_medical_bay", (.35, 3.45, 2.05), (-.9, -1.6, .95), 17, 60, "Scanner_Sweep")
take("65_medical_bed", (1.15, -.25, 1.75), (-.75, -2.15, .92), 22, 62, "Scanner_Sweep")
take("test_med_beds", (.9, .2, 1.8), (-3.4, 1.0, .8), 18, 1)
take("test_med_iso", (1.3, 1.0, 1.9), (3.1, -2.0, 1.0), 18, 32, "IsolationDoor_Open")
print("BUILD OK")
