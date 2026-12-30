"""The medical bay, run inside build_rooms.py. The Mandate's sign on the door says Returns.

What was issued: two beds, one treatment frame, one bed for other shapes, a cell, and a clock counting how long each
place has been occupied. What the Kesh brought: the stool, folded blankets, knotted cords on the bed ends, a shelf of
small things, and warm lamps taken from their own racks.
Starboard side, ship frames y -29 to -17, x -11.2 to -1.8, floor at z -3.4.
"""
L0, L1, W, H = -6.0, 6.0, 4.7, 3.1                                             # half lengths and half width, height
AT = Vector((-6.5, -23.0, -3.4))
CORD = len(MATS)
MATS.append(material("Knotted cord", (.42, .30, .05), 0, .85))                 # the only yellow on the ship that isn't a warning
BLANKET = len(MATS)
MATS.append(material("Blanket", (.17, .13, .20), 0, .9))
GLASS = bay_glass()
bm = bmesh.new()
block(bm, (-W, W), (L0, L1), (-.2, 0), SOOT, 0)
block(bm, (-W, W), (L0, L1), (H, H + .15), GRAPH, 0)
block(bm, (-W - .2, -W), (L0, L1), (0, H), GRAPH, 0)                           # outboard wall
for a, b_ in ((L0, 1.55), (3.05, L1)):                                         # inboard wall, with the door to the assault racks
    block(bm, (W, W + .25), (a, b_), (0, H), GRAPH, 0)
block(bm, (W, W + .25), (1.55, 3.05), (2.45, H), GRAPH, 0)
for y, d in ((L0, -1), (L1, 1)):
    block(bm, (-W, W), sorted((y, y + .2 * d)), (0, H), GRAPH, 0)
for i in range(7):                                                             # floor
    for j in range(8):
        plate(bm, frame((-W + .67 + i * 1.343, L0 + .75 + j * 1.5, 0), Z, Y), 0, 0, 1.31, 1.47, .014, SLATE if (i + j) % 2 else GRAPH, .008, base=-.02)
for y in (-5.9, -3.0, 0, 3.0, 5.9):                                            # ribs, the same bent frames as everywhere aboard
    for s in (-1, 1):
        if s > 0 and 1.5 < y < 3.1:
            pts = (((W - .3, H), (.4, H)),)
        else:
            pts = (((W, 0), (W, H - .55)), ((W, H - .55), (W - .6, H)), ((W - .6, H), (.4, H)))
        for a, b_ in pts:
            p, q = Vector((s * a[0], y, a[1])), Vector((s * b_[0], y, b_[1]))
            n = (q - p).cross(Y).normalized()
            n = n if n.dot(Vector((0, y, 1.4)) - p) > 0 else -n
            skin(bm, [[c + Y * d - n * .03 for d in (-.11, .11)] + [c + Y * d + n * .16 for d in (.07, -.07)] for c in (p, q)], SLATE)
walls = {"out": frame((-W, 0, 0), X, Z), "in": frame((W, 0, 0), -X, Z), "fore": frame((0, L0, 0), Y, Z), "aft": frame((0, L1, 0), -Y, Z)}
u = lambda k, x=0, y=0: (walls[k].inverted() @ Vector((x if k in ("fore", "aft") else walls[k].translation.x, y if k in ("in", "out") else walls[k].translation.y, 0))).x
for y in (-4.45, -1.5, 1.5, 4.45):
    plate(bm, walls["out"], u("out", y=y), .62, 2.6, 1.1, .05, SLATE, .03, base=0)
    plate(bm, walls["out"], u("out", y=y), 1.95, 2.6, 1.3, .04, INDIGO, .03, base=0)
for y in (-4.45, -1.5, 4.45):
    plate(bm, walls["in"], u("in", y=y), .62, 2.6, 1.1, .05, SLATE, .03, base=0)
# ceiling: one long issued strip, plain and even, and it is enough
plate(bm, frame((0, 0, H), -Z, Y), 0, 0, .42, 11.2, .09, SLATE, .03, base=0)
for y in (-4.4, -1.5, 1.5, 4.4):
    plate(bm, frame((0, y, H), -Z, Y), 0, 0, .26, 2.3, .10, WINDOW, .01, base=0)
for v in (1.30,):                                                              # handrail along both walls
    rod(bm, (-W + .14, L0 + .3, v), (-W + .14, L1 - .3, v), .022, PALE, 8)
for i in range(7):
    plate(bm, walls["aft"], -3.2, 2.45 + i * .055, 1.5, .025, .04, STEEL, .005, base=0)
finish(bm, "Room", root)

# ---------------------------------------------------------------- beds
beds = bmesh.new()
gifts = bmesh.new()
BED_H, BED_L = .62, 2.25


def bed(bm, x, y, blanket=True, k=0):
    """A shelf with an edge. Head against the outboard wall, feet to the room."""
    x0 = -W + .10
    block(bm, (x0, x0 + BED_L), (y - .48, y + .48), (.40, .52), GRAPH, .03)
    block(bm, (x0 + .05, x0 + BED_L - .05), (y - .44, y + .44), (.52, BED_H), SLATE, .04)
    block(bm, (x0 + .10, x0 + .52), (y - .30, y + .30), (BED_H, BED_H + .08), SLATE, .035)
    for xx in (x0 + .30, x0 + BED_L - .30):
        block(bm, (xx - .06, xx + .06), (y - .38, y + .38), (0, .41), STEEL, .02)
    for s in (-1, 1):
        rod(bm, (x0 + .7, y + s * .50, .56), (x0 + .7, y + s * .50, .84), .016, STEEL, 6)
        rod(bm, (x0 + 1.5, y + s * .50, .56), (x0 + 1.5, y + s * .50, .84), .016, STEEL, 6)
        rod(bm, (x0 + .68, y + s * .50, .84), (x0 + 1.52, y + s * .50, .84), .018, PALE, 8)
    f = frame((-W, y, 0), X, Z)
    screen(bm, f @ Matrix.Translation((0, 1.72, .04)), .62, .40, 40 + k, 5)
    for i in range(12):                                                        # the clock: twelve marks, one goes dark each hour
        a = math.radians(90 - i * 30)
        plate(bm, f @ Matrix.Translation((.62, 1.72, .04)) @ Matrix.Rotation(a, 4, "Z"), .13, 0, .05, .016, .02, CORE if i < 4 + 3 * k else STEEL, .001, base=0)
    if blanket:                                                                # what the twelve added
        g = gifts
        block(g, (x0 + 1.25, x0 + 2.18), (y - .455, y + .455), (BED_H - .005, BED_H + .035), BLANKET, .015)
        block(g, (x0 + 1.55, x0 + 2.10), (y - .33, y + .33), (BED_H + .035, BED_H + .10), BLANKET, .03)
        p = [Vector((x0 + BED_L + .012, y - .40, .50)), Vector((x0 + BED_L + .025, y - .2, .40)), Vector((x0 + BED_L + .025, y + .02, .37)), Vector((x0 + BED_L + .025, y + .22, .41)), Vector((x0 + BED_L + .012, y + .40, .50))]
        for a, b_ in zip(p, p[1:]):
            rod(g, a, b_, .010, CORD, 6)
        for i in range(5 + 2 * k):                                             # knots: one from each friend who has sat here
            q = i / (4 + 2 * k) * 3.98
            c = p[int(q)].lerp(p[int(q) + 1], q % 1)
            turned(g, frame(c, X, Z), [(.012, -.02), (.024, -.008), (.024, .012), (.010, .022)], CORD, 8)


bed(beds, 0, -4.45, True, 0)
bed(beds, 0, -2.35, True, 1)
# the visitors' bed: a wide low cradle whose sides fold, for whatever shape arrives. Officially, for prisoners.
vb = (-W + .10, -.05)
block(beds, (vb[0], vb[0] + 2.5), (vb[1] - .72, vb[1] + .72), (.22, .34), GRAPH, .03)
for i in range(5):
    skin(beds, [[Vector((vb[0] + .08 + i * .48 + d, vb[1] + yy, z)) for yy, z in ((-.70, .34), (.70, .34), (.70, .60), (.50, .46), (-.50, .46), (-.70, .60))] for d in (0, .43)], SLATE)
for xx in (vb[0] + .3, vb[0] + 2.2):
    block(beds, (xx - .07, xx + .07), (vb[1] - .5, vb[1] + .5), (0, .23), STEEL, .02)
screen(beds, frame((-W, vb[1], 1.72), X, Z) @ Matrix.Translation((0, 0, .04)), .62, .40, 47, 5)
finish(beds, "Beds", root)

# ---------------------------------------------------------------- treatment frame with its scanner
TX, TY = .55, -3.55
bm = bmesh.new()
skin(bm, [[Vector((TX + sx * a, TY + sy * b_, z)) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for z, a, b_ in ((0, .42, .85), (.08, .38, .80), (.14, .20, .5), (.62, .20, .5), (.72, .36, 1.05))], [SLATE, STEEL, GRAPH, SLATE])
block(bm, (TX - .40, TX + .40), (TY - 1.15, TY + 1.15), (.72, .80), GRAPH, .03)
block(bm, (TX - .36, TX + .36), (TY - 1.10, TY + 1.10), (.80, .90), VIOLET, .04)
block(bm, (TX - .22, TX + .22), (TY - 1.05, TY - .70), (.90, .97), SLATE, .03)
for s in (-1, 1):                                                              # scanner rails run the length of the frame
    block(bm, (TX + s * .50 - .035, TX + s * .50 + .035), (TY - 1.2, TY + 1.2), (.70, .78), STEEL, .01)
    for y in (TY - 1.15, TY + 1.15):
        block(bm, (TX + s * .43 - .1, TX + s * .43 + .1), (y - .04, y + .04), (.70, .77), SLATE, .01)
arm = [Vector((TX + .95, TY - 1.25, H)), Vector((TX + .95, TY - 1.25, 2.25)), Vector((TX + .55, TY - .5, 2.12))]      # lamp on a ceiling arm
bent(bm, arm, .03, STEEL, 8)
turned(bm, frame(arm[-1], -Z, Y), [(.05, -.05), (.24, 0), (.24, .05), (.20, .06)], [SLATE, SLATE, WINDOW], 20, caps=(SLATE, WINDOW))
screen(bm, frame((TX + 1.15, TY - 1.35, 1.55), (-.35, .94, 0), Z), .8, .5, 52, 7)
rod(bm, (TX + 1.16, TY - 1.39, 0), (TX + 1.16, TY - 1.39, 1.35), .035, STEEL, 8)
turned(bm, frame((TX + 1.16, TY - 1.39, 0), Z, Y), [(.22, 0), (.22, .03), (.06, .06)], SLATE, 16)
finish(bm, "TreatmentFrame", root)
bm = bmesh.new()                                                               # the arch: a bent rib, like the ship's, with light along its inside
pts = [(math.cos(a) * .52, .06 + math.sin(a) * .86) for a in [math.pi * i / 12 for i in range(13)]]
for (a, b_), (c, d) in zip(pts, pts[1:]):
    for r0, r1, w, mt in ((1.0, 1.16, .11, SLATE), (.985, 1.005, .035, CORE)):
        skin(bm, [[Vector((p * r, q, z_ * r)) for r, q in ((r0, -w), (r1, -w), (r1, w), (r0, w))] for p, z_ in ((a, b_), (c, d))], mt)
for s in (-1, 1):
    block(bm, (s * .56 - .07, s * .56 + .07), (-.16, .16), (-.09, .10), GRAPH, .02)
scan = part(bm, "ScannerArch")
scan.location = (TX, TY - 1.0, .80)

# ---------------------------------------------------------------- isolation cell and small surgery, aft outboard
CX, CY = -1.35, 2.1                                                            # its inner corner
bm = bmesh.new()
block(bm, (-W, CX), (CY - .10, CY), (0, .95), SLATE, .02)                      # low wall with thick glass above, so whoever is inside can see friends
block(bm, (-W, CX), (CY - .10, CY), (2.35, H), SLATE, .02)
for x in (-W + .08, -3.05, CX - .06):
    block(bm, (x - .08, x + .08), (CY - .13, CY + .03), (.9, 2.4), SLATE, .02)
block(bm, (-W, CX), (CY - .07, CY - .03), (.95, 2.35), GLASS, 0)
for y0, y1 in ((CY - .1, 3.05), (4.45, L1)):
    block(bm, (CX - .10, CX), (y0, y1), (0, .95 if y0 < 3 else H), SLATE, .02)
block(bm, (CX - .07, CX - .03), (CY, 3.05), (.95, 2.35), GLASS, 0)
block(bm, (CX - .10, CX), (CY - .1, 4.45), (2.35, H), SLATE, .02)
block(bm, (CX - .13, CX + .03), (2.97, 3.10), (0, 2.4), SLATE, .02)
block(bm, (CX - .13, CX + .03), (4.40, 4.53), (0, 2.4), SLATE, .02)
plate(bm, frame((CX, 3.75, 2.55), X, Z), 0, 0, .7, .05, .03, CORE, .008, base=0)
block(bm, (-3.85, -1.95 - .25), (4.95, 5.75), (.70, .82), GRAPH, .03)          # table
block(bm, (-3.80, -2.25), (5.0, 5.70), (.82, .90), VIOLET, .03)
turned(bm, frame((-3.0, 5.35, 0), Z, Y), [(.32, 0), (.32, .05), (.13, .1), (.13, .70)], [SLATE, STEEL, STEEL], 16)
turned(bm, frame((-3.0, 5.35, H), -Z, Y), [(.46, 0), (.46, .10), (.40, .13)], [SLATE, SLATE], 24, caps=(SLATE, WINDOW))
plate(bm, walls["out"], u("out", y=3.6), 1.2, 1.4, .9, .28, SLATE, .04, base=0)  # instrument locker
for i in range(4):
    plate(bm, walls["out"], u("out", y=3.6) + (i - 1.5) * .33, 1.2, .29, .8, .30, GRAPH if i % 2 else STEEL, .02, base=0)
block(bm, (-W + .02, -W + .55), (2.3, 2.9), (0, .85), SLATE, .03)              # wash basin
turned(bm, frame((-W + .30, 2.6, .85), Z, Y), [(.20, -.02), (.22, .02), (.19, .02), (.12, -.01)], STEEL, 20)
finish(bm, "Cell", root)
b2 = bmesh.new()
f = frame((CX + .05, 3.75, 0), X, Z)
plate(b2, f, 0, 1.18, 1.42, 2.36, .05, GRAPH, .03, base=0)
plate(b2, f, 0, 1.65, .8, .75, .055, GLASS, .01, base=0)
plate(b2, f, .55, 1.05, .05, .4, .10, PALE, .01, base=0)
cell_door = finish(b2, "CellDoor", root)

# ---------------------------------------------------------------- medic's station and supplies, forward inboard
bm = bmesh.new()
block(bm, (W - .85, W - .05), (-5.7, -3.2), (.92, 1.00), SLATE, .03)
for y in (-5.6, -4.45, -3.3):
    block(bm, (W - .80, W - .08), (y - .05, y + .05), (0, .93), GRAPH, .015)
for i, y in enumerate((-5.0, -3.9)):
    screen(bm, walls["in"] @ Matrix.Translation((u("in", y=y), 1.62, .06)), .92, .56, 60 + i, 7)
    plate(bm, frame((W - .50, y, 1.0), (-.25, 0, .97), Y), 0, 0, .55, .30, .03, GRAPH, .01, base=0)
    for a in range(8):
        for b_ in range(3):
            plate(bm, frame((W - .50, y, 1.0), (-.25, 0, .97), Y), (a - 3.5) * .06, (b_ - 1) * .08, .045, .055, .042, PALE if (a + b_ * 3) % 7 == 0 else VIOLET, .006, base=0)
for j in range(3):                                                             # supplies: every shelf labelled for twelve, most of them half full
    z = .35 + j * .62
    block(bm, (W - .48, W - .03), (-2.6, .9), (z, z + .035), STEEL, .008)
    for i in range(8):
        if (i * 5 + j * 3) % 7 in (1, 4):
            continue
        y = -2.38 + i * .44
        h = .26 + .08 * ((i + j) % 3)
        block(bm, (W - .42, W - .08), (y - .17, y + .17), (z + .036, z + .036 + h), (SLATE, INDIGO, GRAPH)[(i + j) % 3], .02)
        plate(bm, frame((W - .42, y, z + .036 + h / 2), -X, Z), 0, 0, .16, .04, .006, PALE, .001, base=0)
for y in (-2.65, -.85, .95):
    block(bm, (W - .50, W - .03), (y - .03, y + .03), (0, 2.0), GRAPH, .01)
fr_ = walls["in"]
for y0 in (1.42, 3.18):                                                        # door surround
    plate(bm, fr_, u("in", y=y0), 1.25, .24, 2.5, .10, SLATE, .03, base=0)
plate(bm, fr_, u("in", y=2.3), 2.56, 2.0, .22, .10, SLATE, .03, base=0)
plate(bm, fr_, u("in", y=2.3), 2.56, .8, .04, .12, CORE, .006, base=0)
block(bm, (W - .55, W - .02), (3.7, 5.7), (.44, .50), SLATE, .02)              # bench by the door, where the rest of a twelve waits
for y in (3.9, 5.5):
    block(bm, (W - .48, W - .06), (y - .04, y + .04), (0, .45), GRAPH, .01)
finish(bm, "Station", root)

# ---------------------------------------------------------------- what the Kesh brought themselves
g = gifts
for x, y in ((-1.75, -3.40), (-1.35, -1.25)):                                   # stools made from drive-coil offcuts
    turned(g, frame((x, y, 0), Z, Y), [(.17, 0), (.17, .04), (.07, .09), (.07, .40), (.20, .46), (.20, .50)], [SLATE, STEEL, STEEL, SLATE, VIOLET], 16)
    turned(g, frame((x, y, .50), Z, Y), [(.19, 0), (.18, .035), (.10, .045)], BLANKET, 16)
sh = walls["out"]
plate(g, sh, u("out", y=-3.4), 1.30, .75, .03, .20, STEEL, .006, base=0)        # a shelf between the beds, and the things left on it
for i, (du, h, mt) in enumerate(((-.27, .10, PALE), (-.10, .06, CORD), (.06, .13, VIOLET), (.22, .08, STEEL))):
    turned(g, frame(sh @ Vector((u("out", y=-3.4) + du, 1.315, .11)), Z, Y), [(.035, 0), (.045, h * .5), (.025, h)], mt, 10)
turned(g, frame((-W + .30, -3.4, 1.98), Z, Y), [(.05, -.05), (.09, 0), (.09, .10), (.05, .14)], WINDOW, 12)      # a rack lamp, hung lower than regulations allow
rod(g, (-W + .30, -3.4, 2.12), (-W + .30, -3.4, H - .1), .008, SOOT, 6)
turned(g, frame((W - .30, 4.7, 2.0), Z, Y), [(.05, -.05), (.09, 0), (.09, .10), (.05, .14)], WINDOW, 12)
rod(g, (W - .30, 4.7, 2.14), (W - .30, 4.7, H - .02), .008, SOOT, 6)
block(g, (W - .50, W - .08), (3.8, 4.5), (.50, .62), BLANKET, .04)
for i in range(12):                                                            # twelve scratched marks beside the door, one twelve to a row
    for j in range(4):
        if j < 3 or i < 5:
            plate(g, walls["in"], u("in", y=5.6) + i * .055, 1.75 - j * .13, .012, .085, .008, PALE, .001, base=.0)
for i in range(9):                                                             # a long cord of knots over the bench: everyone who walked out again
    a, b_ = Vector((W - .10, 3.6 + i * .24, 1.28 - .10 * math.sin(i / 9 * math.pi))), Vector((W - .10, 3.84 + i * .24, 1.28 - .10 * math.sin((i + 1) / 9 * math.pi)))
    rod(g, a, b_, .010, CORD, 6)
    turned(g, frame(a.lerp(b_, .5), X, Z), [(.012, -.02), (.026, -.008), (.026, .012), (.010, .022)], CORD, 8)
finish(gifts, "Kindnesses", root)

b2 = bmesh.new()
f = frame((W + .12, 2.3, 0), -X, Z)
plate(b2, f, 0, 1.22, 1.48, 2.44, .05, GRAPH, .04, base=-.05)
plate(b2, f, 0, .75, 1.0, .85, .075, INDIGO, .04, base=0)
plate(b2, f, 0, 1.78, .3, .3, .08, WINDOW, .03, base=0)
door = finish(b2, "Door", root)

# ---------------------------------------------------------------- marks, collision, clips
empty("Entry_01", .5, root, (W - .6, 2.3, 0), (0, 0, math.radians(-90)))
for i, (p, a) in enumerate((((TX + 1.0, TY, 0), -90), ((W - 1.35, -4.45, 0), 90), ((-1.8, -4.45, 0), -90), ((-1.75, -3.40, .5), -90), ((CX + .7, 3.75, 0), -90))):
    empty(f"Interact_{i + 1:02d}", .4, root, p, (0, 0, math.radians(a)))
for i, (p, a) in enumerate((((-W + .5, -4.45, BED_H), 90), ((-W + .5, -2.35, BED_H), 90), ((-W + .5, -.05, .48), 90), ((TX, TY - .9, .90), 0))):
    empty(f"Bed_{i + 1:02d}", .4, root, p, (0, 0, math.radians(a)))              # head of the bed; -Y runs toward the feet
bpy.data.objects["Bed_04"].rotation_euler = (0, 0, math.pi)
empty("Seat_01", .3, root, (-1.75, -3.40, .54), (0, 0, math.radians(-90)))
empty("Ship_Origin", 2, root, -AT)
B = helper_box
B("Collision_Floor", (-W, W), (L0, L1), (-.2, 0), root)
B("Collision_Ceiling", (-W, W), (L0, L1), (H, H + .2), root)
B("Collision_Out", (-W - .2, -W), (L0, L1), (0, H), root)
B("Collision_Fore", (-W, W), (L0 - .2, L0), (0, H), root)
B("Collision_Aft", (-W, W), (L1, L1 + .2), (0, H), root)
B("Collision_InA", (W, W + .25), (L0, 1.55), (0, H), root)
B("Collision_InB", (W, W + .25), (3.05, L1), (0, H), root)
B("Collision_InTop", (W, W + .25), (1.55, 3.05), (2.45, H), root)
for i, y in enumerate((-4.45, -2.35)):
    B(f"Collision_Bed_{i + 1:02d}", (-W, -W + BED_L + .1), (y - .48, y + .48), (0, BED_H), root)
B("Collision_Bed_03", (-W, -W + 2.6), (-.77, .67), (0, .5), root)
B("Collision_Treatment", (TX - .55, TX + .55), (TY - 1.2, TY + 1.2), (0, .9), root)
B("Collision_CellWall", (-W, CX), (CY - .1, CY), (0, H), root)
B("Collision_CellFrontA", (CX - .1, CX), (CY, 3.05), (0, H), root)
B("Collision_CellFrontB", (CX - .1, CX), (4.45, L1), (0, H), root)
B("Collision_CellTable", (-3.85, -2.2), (4.95, 5.75), (0, .9), root)
B("Collision_Desk", (W - .85, W), (-5.7, -3.2), (0, 1.0), root)
B("Collision_Shelves", (W - .5, W), (-2.7, 1.0), (0, 2.0), root)
B("Collision_Bench", (W - .55, W), (3.7, 5.7), (0, .5), root)
B("Collision_Door", (-.05, .1), (-.75, .75), (0, 2.45), door).location = (W + .1, 2.3, 0)
B("Collision_CellDoor", (0, .06), (-.71, .71), (0, 2.36), cell_door).location = (CX + .05, 3.75, 0)
bpy.context.view_layer.update()
a = scan.location.copy()
key(scan, "location", [(1, a), (50, a + Y * 2.0), (60, a + Y * 2.0), (110, a)])
to_track(scan, "Scanner_Sweep")
scan.location = a
key(door, "location", [(1, (0, 0, 0)), (24, (0, 1.52, 0))])
to_track(door, "Door_Open")
door.location = (0, 0, 0)
key(cell_door, "location", [(1, (0, 0, 0)), (24, (0, -1.46, 0))])
to_track(cell_door, "CellDoor_Open")
cell_door.location = (0, 0, 0)
objs = list(root.children_recursive)
solids = trees([o for o in objs if o.type == "MESH" and not is_helper(o) and o.name != "Room"])
person_check({"entry": (W - .6, 2.3, 0), "treatment": (TX + 1.0, TY + .2, 0), "medic": (W - 1.35, -4.45, 0), "bedside": (-1.55, -4.6, 0), "cell door": (CX + .7, 3.75, 0), "in the cell": (-2.3, 3.7, 0), "middle": (1.6, 0, 0)}, solids)
bad = [(x, y, z) for y in (L0, L1) for x in (-W - .2, W + .2) for z in (-.1, H + .1) if (lambda k, p: abs(p.x) > k[0] - .2 or p.z > k[2] - .1 or p.z < k[1] + .1)(keel(y + AT.y), Vector((x, y, z)) + AT)]
print("FIT CHECK", bad or "inside the keel")
lamps = [("AREA", 190, (1, .80, .60), dict(loc=(0, y, H - .14), toward=(0, 0, -1), size=1.3)) for y in (-4.4, -1.5, 1.5, 4.4)]
lamps += [("POINT", 14, (1, .62, .32), dict(loc=(-W + .45, -3.4, 1.85), shadow_soft_size=.1)), ("POINT", 10, (1, .62, .32), dict(loc=(W - .5, 4.7, 1.9), shadow_soft_size=.1)),
          ("AREA", 45, (1, .82, .64), dict(loc=(-3.0, 4.6, H - .2), toward=(0, 0, -1), size=.8)), ("AREA", 25, (1, .85, .7), dict(loc=(TX + .5, TY - .5, 2.0), toward=(-.1, 0, -1), size=.35))]
lamps += [("POINT", 55, (.9, .88, 1), dict(loc=(x, y, 1.7), shadow_soft_size=1.5, use_shadow=False)) for x in (-2.2, 2.4) for y in (-4, 0, 4)]      # soft fill, for the pictures only
end(objs, "foregone_conclusion_medical_bay", (("64_medical_bay", (3.9, 5.4, 2.45), (-1.5, -2.2, .9), 17, ("Scanner_Sweep",), 25), ("65_medical_bed", (2.75, -1.35, 1.75), (-.6, -3.7, .95), 22, ("Scanner_Sweep",), 30),
                                               ("x_med_beds", (.2, -.3, 1.7), (-4.0, -3.9, .8), 20, ("Scanner_Sweep",), 1), ("x_med_door", (-1.0, -5.6, 1.9), (2.4, 3.6, 1.1), 17, ("CellDoor_Open",), 24)), lamps)
