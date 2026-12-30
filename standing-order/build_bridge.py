"""Builds the bridge of the Standing Order: a control hall on top of the gate, with clear space ahead of its windows.

Run:  python ../tools/run_blender.py build_bridge.py [--draft] [--only 12_bridge_wide]

Writes standing_order_bridge.blend, standing_order_bridge.glb and renders/12 to 14. Metres, origin on the floor at the
centre, forward -Y. Place it on the ship's Bridge empty and its windows line up with the hull.
Twelve identical desks in three rows face the windows. Behind them, on the gallery, the Presiding Registrar stands at
the centre between the Countersignatory and the Recorder: nothing happens until two of them have signed.
"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
exec(open(os.path.join(HERE, "build_ship.py")).read().split("# ================================================================ CAPTURE GATE")[0])
CLEAR = material("Clear window", (.30, .36, .32), 0, .04)
CLEAR.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = .08
CLEAR.surface_render_method = "BLENDED"
MATS.append(CLEAR)
CLEAR = len(MATS) - 1

root = empty("StandingOrderBridge", size=2)
W, YF, YB, TOP = 11.6, -6.5, 6.4, 5.3          # half width, window wall, back wall, ceiling
HALL_X = PANE * PANES / 2
GY, GZ_ = 3.55, .90                            # gallery edge and height
COLUMNS, ROWS_Y = (-6.3, -2.1, 2.1, 6.3), (-3.3, -.95, 1.4)
UV = 3.0


def done(b, name, origin=(0, 0, 0)):
    return b.done(name, root, origin, UV)


def plate_wall(b, base, u, v, n, us, vs, mats):
    s = Side(b, Vector(base), Vector(u), Vector(v), Vector(n), (us[0], us[-1]), (vs[0], vs[-1]))
    for i, (u0, u1) in enumerate(zip(us, us[1:])):
        for j, (v0, v1) in enumerate(zip(vs, vs[1:])):
            b.patch([s.at(u0, v0), s.at(u1, v0), s.at(u1, v1), s.at(u0, v1)], s.N, mats[j % len(mats)], seam=.02)
    return s


# ---------------------------------------------------------------- shell
b = Build()
plate_wall(b, (0, 0, 0), X_ := (1, 0, 0), (0, 1, 0), (0, 0, 1), split(-W, W, 1.45), split(YF, GY, 1.45), (OLIVE,))
plate_wall(b, (0, 0, GZ_), X_, (0, 1, 0), (0, 0, 1), split(-W, W, 1.45), split(GY, YB, 1.45), (OLIVE,))
plate_wall(b, (0, 0, TOP), X_, (0, 1, 0), (0, 0, -1), split(-W, W, 2.9), split(YF, YB, 2.15), (WORN,))
levels = (0, .95, 2.45, 3.95, TOP)
plate_wall(b, (0, YB, 0), X_, (0, 0, 1), (0, -1, 0), split(-W, W, 1.45), levels, (OLIVE, ARMOR, PALE, ARMOR))
DOOR_Y, DW, DH = 2.35, .75, 2.35               # side doors, at the foot of the gallery stairs
for s in (-1, 1):
    ys = [*split(YF, DOOR_Y - DW, 1.45), DOOR_Y + DW, *split(DOOR_Y + DW, YB, 1.45)[1:]]
    for y0, y1 in zip(ys, ys[1:]):
        hole = abs((y0 + y1) / 2 - DOOR_Y) < .1
        for (z0, z1), m in zip(zip(levels, levels[1:]), (OLIVE, ARMOR, PALE, ARMOR)):
            z0 = max(z0, DH) if hole else z0
            if z1 > z0:
                b.patch([Vector((s * W, y0, z0)), Vector((s * W, y1, z0)), Vector((s * W, y1, z1)), Vector((s * W, y0, z1))], Vector((-s, 0, 0)), m, seam=.02)
    x0, x1 = s * W, s * (W + 1.8)              # finished lobby behind each door
    for y, n in ((DOOR_Y - DW, 1), (DOOR_Y + DW, -1)):
        b.poly([Vector((x0, y, 0)), Vector((x1, y, 0)), Vector((x1, y, DH)), Vector((x0, y, DH))], Vector((0, n, 0)), ARMOR)
    for z, n, m in ((0, 1, OLIVE), (DH, -1, WORN)):
        b.poly([Vector((x0, DOOR_Y - DW, z)), Vector((x1, DOOR_Y - DW, z)), Vector((x1, DOOR_Y + DW, z)), Vector((x0, DOOR_Y + DW, z))], Vector((0, 0, n)), m)
    b.poly([Vector((x1, DOOR_Y - DW, 0)), Vector((x1, DOOR_Y + DW, 0)), Vector((x1, DOOR_Y + DW, DH)), Vector((x1, DOOR_Y - DW, DH))], Vector((-s, 0, 0)), PALE)
    b.box((x1, DOOR_Y - .4, DH - .30), (x1 - s * .05, DOOR_Y + .4, DH - .18), CABIN)
    for y in (DOOR_Y - DW - .14, DOOR_Y + DW):
        b.box((s * (W + .02), y, 0), (s * (W - .10), y + .14, DH + .14), OCHRE, chamfer=.02)
    b.box((s * (W + .02), DOOR_Y - DW, DH), (s * (W - .10), DOOR_Y + DW, DH + .14), OCHRE, chamfer=.02)
    b.box((s * (W - .11), DOOR_Y - .3, DH + .04), (s * (W - .13), DOOR_Y + .3, DH + .10), LAMP)
done(b, "Bridge_Shell")

# structural frames in strict rhythm: each is a tapered portal rib with a lamp channel
b = Build()
for y in (-5.7, -2.15, .22, 4.6):
    for s in (-1, 1):
        lo, hi = (0 if y < GY else GZ_), TOP
        outer = [Vector((s * W, y + d, z)) for d, z in ((-.22, lo), (.22, lo), (.22, hi), (-.22, hi))]
        inner_ = [Vector((s * (W - .42 if z < hi else W - 1.05), y + d * .7, z)) for d, z in ((-.22, lo), (.22, lo), (.22, hi), (-.22, hi))]
        b.hull(outer, inner_, sum(outer + inner_, Vector()) / 8, STEEL)
        b.box((s * (W - .40), y - .035, lo + .5), (s * (W - .50), y + .035, 3.6), LAMP)
    b.box((-W + .9, y - .18, TOP - .42), (W - .9, y + .18, TOP), STEEL, chamfer=.05)
for x in (-8.4, -4.2, 0, 4.2, 8.4):            # long sodium lights over the aisles, hard and even
    b.box((x - .17, -5.4, TOP - .52), (x + .17, 3.1, TOP - .40), OLIVE, chamfer=.03)
    for k in range(5):
        y = -4.55 + k * 1.65
        b.box((x - .12, y - .70, TOP - .545), (x + .12, y + .70, TOP - .50), LAMP)
for x in (-6.3, -2.1, 2.1, 6.3):               # vent grids and cable trays
    for y in (-3.6, -.95, 1.9):
        b.box((x - .55, y - .55, TOP - .12), (x + .55, y + .55, TOP + .01), OLIVE, chamfer=.02)
        for i in range(4):
            for j in range(4):
                b.box((x - .39 + i * .26 - .10, y - .39 + j * .26 - .10, TOP - .135), (x - .39 + i * .26 + .10, y - .39 + j * .26 + .10, TOP - .11), SHADOW)
    for t in (-.9, .9):
        b.box((x + t - .10, YF + .5, TOP - .20), (x + t + .10, YB, TOP - .12), WORN)
done(b, "Bridge_Frames")

# ---------------------------------------------------------------- window wall: real openings behind thick frames
b = Build()
wall = Side(b, Vector((0, YF, 0)), Vector(X_), Vector((0, 0, 1)), Vector((0, 1, 0)), (-W, W), (0, TOP))
lo, hi = PANE_ROWS[0] - PANE / 2, PANE_ROWS[1] + PANE / 2
for u0, u1, v0, v1, m in ((-W, W, 0, lo, OLIVE), (-W, W, hi, TOP, OLIVE), (-W, -HALL_X, lo, hi, ARMOR), (HALL_X, W, lo, hi, ARMOR)):
    wall.quad(u0, u1, v0, v1, 0, m)
panes = []
for z in PANE_ROWS:
    for k in range(PANES):
        u, h, g = (k - (PANES - 1) / 2) * PANE, PANE / 2, PANE_HALF
        face, hole = (u - h, u + h, z - h, z + h), (u - g, u + g, z - g, z + g)
        lip = (u - g - .05, u + g + .05, z - g - .05, z + g + .05)
        wall.ring(face, lip, 0, 0, ARMOR)
        wall.ring(lip, lip, 0, .035, OLIVE, reveal=True)
        wall.ring(lip, hole, .035, .035, OLIVE)
        wall.ring(hole, hole, .035, -.50, WORN, reveal=True)
        panes.append((u, z, g))
for z in (lo - .06, sum(PANE_ROWS) / 2, hi + .06):  # handrail and stiffeners
    b.box((-HALL_X - .1, YF, z - .05), (HALL_X + .1, YF + .10, z + .05), STEEL, chamfer=.015)
b.rail([(x, YF + .1, .98) for x in split(-10.8, 10.8, 1.8)], (0, .16, 0), OCHRE, .045)
for k in range(PANES + 1):                     # shutter rails between the windows
    b.box(((k - PANES / 2) * PANE - .045, YF, lo - .1), ((k - PANES / 2) * PANE + .045, YF + .34, TOP), STEEL)
b.box((-HALL_X - .1, YF, hi + .12), (HALL_X + .1, YF + .42, TOP), OLIVE, chamfer=.04)
for k in range(PANES):
    b.box(((k - 5.5) * PANE - .3, YF + .41, TOP - .45), ((k - 5.5) * PANE + .3, YF + .44, TOP - .33), LAMP if k % 3 == 1 else SHADOW)
done(b, "Bridge_WindowWall")
b = Build()
for u, z, g in panes:
    b.poly([Vector((u - g, YF - .30, z - g)), Vector((u + g, YF - .30, z - g)), Vector((u + g, YF - .30, z + g)), Vector((u - g, YF - .30, z + g))], Vector((0, 1, 0)), CLEAR)
done(b, "Bridge_Glass")
shutters = []
SH = (hi - lo) / 4 + .02
for n in range(4):                             # four overlapping leaves, picked up one by one on the way down
    b = Build()
    z0, y = hi + .06, YF + .13 + n * .055
    b.box((-HALL_X, y - .014, z0), (HALL_X, y + .014, z0 + SH), WORN)
    for k in range(4):
        b.box((-HALL_X, y - .022, z0 + .05 + k * SH / 4), (HALL_X, y + .022, z0 + .12 + k * SH / 4), STEEL)
    if n == 0:
        b.box((-HALL_X, y - .024, z0), (HALL_X, y + .024, z0 + .05), OCHRE)
    shutters.append((done(b, f"WindowShutter_{n + 1}", (0, y, z0 + SH / 2)), n))

# ---------------------------------------------------------------- one desk and one seat, used twelve times
b = Build()                                    # seat position at the origin, facing -Y
for s in (-1, 1):
    b.hull([Vector((s * .86, y, 0)) for y in (-.98, -.98, -.42, -.42)][:0] or [Vector((s * .80, -.98, 0)), Vector((s * .80, -.42, 0)), Vector((s * .80, -.30, .66)), Vector((s * .80, -1.02, .98))],
           [Vector((s * .88, -.98, 0)), Vector((s * .88, -.42, 0)), Vector((s * .88, -.30, .66)), Vector((s * .88, -1.02, .98))], Vector((s * .84, -.7, .45)), OLIVE)
    b.box((s * .80, -.80, .12), (s * .78, -.55, .50), WORN)
b.box((-.90, -.78, .665), (.90, -.25, .700), ARMOR, chamfer=.010)
b.box((-.80, -.98, .05), (.80, -.93, .80), OLIVE)
for k in range(8):                             # square vents on the face the row in front never sees
    b.box((-.70 + k * .2 - .07, -.995, .42), (-.70 + k * .2 + .07, -.97, .56), SHADOW)
tilt = Matrix.Translation((0, -.80, .70)) @ Matrix.Rotation(math.radians(58), 4, "X")
keep, b.m = b.m, tilt                          # display bank, tilted to a seated eye
b.box((-.88, 0, -.05), (.88, .36, 0), OLIVE, chamfer=.012)
for x0, x1 in ((-.84, -.32), (-.27, .27), (.32, .84)):
    b.box((x0, .035, -.004), (x1, .325, .006), SHADOW, chamfer=.003)
for k in range(5):
    b.box((-.80, .07 + k * .048, .004), (-.80 + (.42, .30, .38, .20, .34)[k], .095 + k * .048, .008), LAMP)
for i in range(7):
    for j in range(4):
        if (i * 3 + j * 5) % 4:
            b.box((-.22 + i * .066, .065 + j * .066, .004), (-.18 + i * .066, .105 + j * .066, .008), LAMP)
b.box((.37, .06, .004), (.79, .30, .0065), WORN)
for k in range(4):
    b.box((.40 + k * .10, .08, .006), (.45 + k * .10, .12 + (.12, .05, .15, .09)[k], .0085), CABIN if k == 2 else LAMP)
b.m = keep
for i in range(2):                             # keys, levers and a guarded switch under the hands
    for k in range(6):
        for j in range(3):
            x = (-.42, .16)[i] + k * .052
            b.box((x, -.52 + j * .052, .699), (x + .040, -.48 + j * .052, .712), PALE if j else STEEL)
for x in (-.70, -.60):
    b.box((x - .025, -.56, .699), (x + .025, -.38, .708), SHADOW)
    b.beam((x, -.47, .70), (x, -.50, .775), .014, .014, STEEL)
    b.box((x - .020, -.525, .765), (x + .020, -.485, .795), OCHRE, chamfer=.005)
b.box((.62, -.54, .699), (.76, -.40, .715), OCHRE, chamfer=.004)
b.box((.655, -.505, .714), (.725, -.435, .728), STEEL, chamfer=.004)
b.box((-.02, -.40, .699), (.06, -.30, .706), SHADOW)              # signature plate
b.box((-.012, -.392, .705), (.052, -.308, .708), LAMP)
desk = b.mesh("Desk", uv_size=UV)
b = Build()
b.box((-.17, -.10, 0), (.17, .26, .04), STEEL, chamfer=.01)
b.box((-.07, .02, .04), (.07, .16, .40), WORN, chamfer=.01)
b.box((-.25, -.23, .395), (.25, .24, .425), OLIVE, chamfer=.01)
b.box((-.235, -.22, .42), (.235, .23, .458), SHADOW, chamfer=.015)
for s in (-1, 1):
    b.beam((s * .17, .235, .41), (s * .17, .285, .62), .035, .035, STEEL)
b.box((-.21, .255, .60), (.21, .300, .95), OLIVE, chamfer=.015)
b.box((-.19, .235, .62), (.19, .262, .93), SHADOW, chamfer=.01)
for s in (-1, 1):                              # restraint reels beside the back
    b.box((s * .215, .245, .70), (s * .255, .30, .84), OCHRE, chamfer=.008)
seat = b.mesh("Seat", uv_size=UV)
n = 0
for y in ROWS_Y:
    for x in COLUMNS:
        n += 1
        place(f"Desk_{n:02d}", desk, root, (x, y, 0))
        place(f"SeatFrame_{n:02d}", seat, root, (x, y, 0))
        empty(f"Seat_{n:02d}", root, (x, y, 0), .5)
        helper_hull(f"Collision_Desk_{n:02d}", [Vector((x + s * .9, y + a, z)) for s in (-1, 1) for a, z in ((-1.02, 0), (-.40, 0), (-.25, .70), (-1.02, 1.02))], root)
        helper_box(f"Collision_Seat_{n:02d}", (x - .25, y - .22, 0), (x + .25, y + .30, .95), root)

# ---------------------------------------------------------------- gallery: who decides, and who must agree
b = Build()
plate_wall(b, (0, GY, 0), X_, (0, 0, 1), (0, -1, 0), split(-9.2, 9.2, 1.15), (0, .45, GZ_), (ARMOR, PALE))
b.box((-9.2, GY - .04, GZ_ - .10), (9.2, GY + .10, GZ_ + .02), STEEL, chamfer=.02)
b.box((-9.1, GY - .055, GZ_ - .07), (9.1, GY - .035, GZ_ - .03), LAMP)
for s in (-1, 1):                              # stairs at both ends, 1.6 m wide clear of the wall ribs
    for k in range(5):
        b.box((s * 9.3, GY + .05 - (4 - k) * .28, 0), (s * 11.1, GY + .33 - (4 - k) * .28 if k < 4 else GY + .02, (k + 1) * .18), OLIVE)
        b.box((s * 9.3, GY + .045 - (4 - k) * .28, (k + 1) * .18 - .03), (s * 11.1, GY + .09 - (4 - k) * .28, (k + 1) * .18 + .004), OCHRE)
    b.beam((s * 9.25, GY - 1.1, 1.0), (s * 9.25, GY + .1, 1.95), .045, .045, STEEL)
    b.beam((s * 9.25, GY - 1.05, 0), (s * 9.25, GY - 1.05, 1.04), .045, .045, STEEL)
    for t in range(9):
        x = s * (.0 + 1.0 + t * 1.02)
        if abs(abs(x) - 3.4) > .75:
            b.beam((x, GY + .06, GZ_), (x, GY + .06, GZ_ + 1.05), .035, .035, STEEL)
    for z in (.55, 1.05):
        b.beam((s * 1.0, GY + .06, GZ_ + z), (s * 9.25, GY + .06, GZ_ + z), .045 if z > 1 else .03, .045 if z > 1 else .03, OCHRE if z > 1 else STEEL)
done(b, "Bridge_Gallery")


def lectern(name, x, w, main):
    b = Build(Matrix.Translation((x, GY + .72, GZ_)))
    y = -.60
    base = [Vector((-w * .62, y - .08, 0)), Vector((w * .62, y - .08, 0)), Vector((w * .62, y + .22, 0)), Vector((-w * .62, y + .22, 0))]
    top = [Vector((-w, y - .16, 1.10)), Vector((w, y - .16, 1.10)), Vector((w, y + .26, .96)), Vector((-w, y + .26, .96))]
    b.hull(base, top, Vector((0, y, .5)), ARMOR if main else OLIVE, (False, True), OLIVE)
    b.box((-w * .5, y + .195, .14), (w * .5, y + .235, .80), WORN)
    b.box((-w * .4, y - .125, .40), (w * .4, y - .105, .62), LAMP if main else SHADOW)
    keep, b.m = b.m, b.m @ Matrix.Translation((0, y + .26, .965)) @ Matrix.Rotation(math.radians(-18.4), 4, "X")
    b.box((-w * .9, -.40, 0), (w * .9, -.20, .010), SHADOW, chamfer=.003)
    for k in range(int(w * 14)):
        b.box((-w * .85 + k * .12, -.38, .009), (-w * .85 + k * .12 + .085, -.38 + (.08, .14, .05, .11)[k % 4], .013), LAMP)
    b.box((-.09, -.16, 0), (.09, -.03, .012), OCHRE, chamfer=.003)                        # signature plate
    b.box((-.07, -.145, .011), (.07, -.045, .016), LAMP)
    for s in (-1, 1):
        for k in range(3):
            b.box((s * (.16 + k * .07), -.14, 0), (s * (.21 + k * .07), -.05, .014), STEEL, chamfer=.003)
    b.m = keep
    done(b, name)
    helper_hull(f"Collision_{name}", [Vector((x + p.x, GY + .72 + p.y, GZ_ + p.z)) for p in base + top], root)


lectern("Lectern_Registrar", 0, .78, True)
lectern("Lectern_Countersignatory", 3.4, .48, False)
lectern("Lectern_Recorder", -3.4, .48, False)
b = Build()                                    # one lit line in the floor joins the two signatures
b.box((0, GY + .80, GZ_ - .01), (3.4, GY + .86, GZ_ + .006), LAMP)
b.box((-1.0, GY + .42, GZ_ - .01), (1.0, GY + 1.30, GZ_ + .004), ARMOR)
for x in (0, 3.4, -3.4):
    for s in (-1, 1):
        b.box((x + s * .08, GY + .60, GZ_), (x + s * .20, GY + .90, GZ_ + .010), OCHRE)                # footmarks
# the custody register: one square for every place aboard, lit where someone is held
for s in (-1, 1):
    x0 = s * 2.0
    b.box((x0, YB - .10, 1.85), (s * 9.4, YB, 4.25), OLIVE, chamfer=.03)
    for i in range(20):
        for j in range(6):
            u, v = x0 + s * (.42 + i * .345), 2.13 + j * .345
            lit = lit_at((i * 7, j * 11, s), .46)
            b.poly([Vector((u - .12, YB - .104, v - .12)), Vector((u + .12, YB - .104, v - .12)), Vector((u + .12, YB - .104, v + .12)), Vector((u - .12, YB - .104, v + .12))], FORE, LAMP if lit else SHADOW)
b.box((-1.5, YB - .12, 1.6), (1.5, YB, 4.4), ARMOR, chamfer=.05)
b.box((-1.2, YB - .14, 1.9), (1.2, YB - .11, 4.1), SHADOW)
for k in range(4):                             # plain gate outline: four nested squares, no emblem of any real state
    a = 1.0 - k * .22
    for t in (-1, 1):
        b.box((-a, YB - .155, 3.0 + t * a - .02), (a, YB - .135, 3.0 + t * a + .02), LAMP)
        b.box((t * a - .02, YB - .155, 3.0 - a), (t * a + .02, YB - .135, 3.0 + a), LAMP)
for s in (-1, 1):                              # cabinets and wall instruments along the sides
    for y in (-4.8, -3.6, -1.35, -.15, .95):
        b.box((s * W, y - .45, 0), (s * (W - .34), y + .45, 1.55), OLIVE, chamfer=.02)
        for k in range(4):
            b.box((s * (W - .33), y - .40, .10 + k * .36), (s * (W - .355), y + .40, .40 + k * .36), WORN, chamfer=.006)
            b.box((s * (W - .35), y - .10, .23 + k * .36), (s * (W - .375), y + .10, .27 + k * .36), STEEL)
        b.box((s * W, y - .38, 1.75), (s * (W - .10), y + .38, 2.55), SHADOW, chamfer=.01)
        for k in range(4):
            b.box((s * (W - .098), y - .32, 1.84 + k * .17), (s * (W - .108), y - .32 + (.55, .38, .60, .25)[k], 1.93 + k * .17), LAMP)
for x in (-8.4, -4.2, 0, 4.2, 8.4):            # painted aisle lines
    for t in (-.62, .62):
        b.box((x + t - .03, -5.2, -.01), (x + t + .03, 2.4, .005), OCHRE)
done(b, "Bridge_Fittings")
for k, x in enumerate((0, 3.4, -3.4)):
    empty(f"Stand_{k + 1:02d}", root, (x, GY + .75, GZ_), .5)

# the inspection step: where the Registrar comes to look at a ship with her own eyes before she signs for it
SX, SY0, SY1, SH_ = 1.35, -6.30, -5.05, .30
b = Build()
b.box((-SX, SY0, 0), (SX, SY1, SH_), OLIVE, chamfer=.03)
b.box((-SX + .08, SY0 + .05, SH_), (SX - .08, SY1 - .10, SH_ + .010), WORN)
b.box((-SX, SY1 - .06, SH_ - .02), (SX, SY1 + .012, SH_ + .012), OCHRE)
b.box((-.55, SY1, 0), (.55, SY1 + .30, .15), OLIVE, chamfer=.02)
b.box((-.55, SY1 + .24, .13), (.55, SY1 + .312, .162), OCHRE)
for s in (-1, 1):                              # rails at the two ends only, so nothing crosses the view
    for y in (SY0 + .12, SY1 - .10):
        b.beam((s * (SX - .06), y, SH_), (s * (SX - .06), y, SH_ + 1.0), .035, .035, STEEL)
    b.beam((s * (SX - .06), SY0 + .10, SH_ + 1.0), (s * (SX - .06), SY1 - .08, SH_ + 1.0), .05, .05, OCHRE)
    b.beam((s * (SX - .06), SY0 + .10, SH_ + .52), (s * (SX - .06), SY1 - .08, SH_ + .52), .03, .03, STEEL)
    b.box((s * .16 - .06, -5.90, SH_ + .010), (s * .16 + .06, -5.60, SH_ + .018), OCHRE)               # footmarks
done(b, "Bridge_InspectionStep")
empty("Stand_04", root, (0, -5.80, SH_ + .01), .5)
empty("Ship_Origin", root, -Vector(BRIDGE_AT), 2)                         # parent standing_order.glb here to line the ship up

doors = []
for k, s in enumerate((1, -1)):
    b = Build()
    b.box((s * (W + .03), DOOR_Y - DW + .005, .01), (s * (W + .11), DOOR_Y + DW - .005, DH - .01), PALE)
    for z in (.35, 1.0, 1.9):
        b.box((s * (W + .015), DOOR_Y - DW + .06, z), (s * (W + .05), DOOR_Y + DW - .06, z + .10), STEEL)
    b.box((s * (W + .02), DOOR_Y - .25, 1.40), (s * (W + .05), DOOR_Y + .25, 1.72), GLASS)
    b.box((s * (W + .012), DOOR_Y - .30, 1.08), (s * (W + .035), DOOR_Y - .12, 1.20), OCHRE)
    doors.append(done(b, f"BridgeDoor_{k + 1:02d}", (s * (W + .07), DOOR_Y, DH / 2)))

# ---------------------------------------------------------------- collision
hb = lambda n, a, c, parent=root: helper_box("Collision_" + n, a, c, parent)
hb("Floor", (-W, YF, -.2), (W, GY, 0))
hb("InspectionStep", (-SX, SY0, 0), (SX, SY1, SH_))
hb("InspectionStep_Tread", (-.55, SY1, 0), (.55, SY1 + .30, .15))
for s, n in ((1, "Port"), (-1, "Starboard")):
    hb(f"InspectionRail_{n}", (s * (SX - .09), SY0 + .1, SH_), (s * (SX - .03), SY1 - .08, SH_ + 1.0))
hb("Gallery", (-9.25, GY, -.2), (9.25, YB, GZ_))
hb("Ceiling", (-W, YF, TOP), (W, YB, TOP + .2))
hb("WindowWall", (-W, YF - .5, 0), (W, YF + .1, TOP))
hb("BackWall", (-W, YB, 0), (W, YB + .3, TOP))
hb("Rail_Port", (.85, GY, GZ_), (9.25, GY + .12, GZ_ + 1.1))
hb("Rail_Starboard", (-9.25, GY, GZ_), (-.85, GY + .12, GZ_ + 1.1))
for s, n in ((1, "Port"), (-1, "Starboard")):
    hb(f"WallFore_{n}", (s * W, YF, 0), (s * (W + 2), DOOR_Y - DW, TOP))
    hb(f"WallAft_{n}", (s * W, DOOR_Y + DW, 0), (s * (W + 2), YB, TOP))
    hb(f"WallOver_{n}", (s * W, DOOR_Y - DW, DH), (s * (W + 2), DOOR_Y + DW, TOP))
    hb(f"CabinetsA_{n}", (s * W, -5.95, 0), (s * (W - .40), -1.9, 1.55))
    hb(f"CabinetsB_{n}", (s * W, -1.8, 0), (s * (W - .40), 1.4, 1.55))
    hb(f"GalleryEnd_{n}", (s * 9.25, GY + .02, -.2), (s * W, YB, GZ_))
    helper_hull(f"Collision_Stairs_{n}", [Vector((s * x, y, z)) for x in (9.3, W) for y, z in ((GY - 1.10, 0), (GY + .05, 0), (GY + .05, GZ_), (GY - 1.09, .10))], root)
for k, ob in enumerate(doors):
    p = ob.location
    hb(ob.name, (p.x - .05, p.y - DW, 0), (p.x + .05, p.y + DW, DH), ob)

# ---------------------------------------------------------------- clips and export
for k, ob in enumerate(doors):                 # aft into the wall
    one_shot(ob, f"Door_{k + 1:02d}_Open", "location", 1, 1.46, 31)
for ob, n in shutters:
    home = ob.location.z
    key(ob, "location", 2, [(t, home - max(0, 4 * (SH - .02) * ease(1, 91, t) + .06 - n * (SH - .02))) for t in range(1, 92, 2)])
    bake(ob, "Shutters_Close")
export("standing_order_bridge.glb", root, 91)
obs = visible(root.children_recursive)
print("BUILD bridge triangles", triangles(obs), "materials", len({p.material_index for o in obs for p in o.data.polygons}),
      "helpers", triangles([o for o in root.children_recursive if o.type == "MESH" and is_helper(o)]))

# ---------------------------------------------------------------- people, the ship outside, and renders
space_scene()
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "standing_order_bridge.blend"))
with bpy.data.libraries.load(os.path.join(HERE, "stelk_crew.blend")) as (src, dst):
    dst.objects = ["StelkRig", "StelkOfficial", "StelkHead"]
    dst.actions = [a for a in src.actions if a in ("Seated", "Idle")]
base_rig, base_parts = bpy.data.objects["StelkRig"], [bpy.data.objects[n] for n in ("StelkOfficial", "StelkHead")]
seated, idle = bpy.data.actions["Seated"], bpy.data.actions["Idle"]
people = []


def official(at, action):
    r, parts_ = base_rig.copy(), [m.copy() for m in base_parts]
    for o in (r, *parts_):
        bpy.context.collection.objects.link(o)
    for m in parts_:
        m.parent, m.modifiers[0].object = r, r
    r.location = at
    r.animation_data_clear()
    r.animation_data_create()
    r.animation_data.action, r.animation_data.action_slot = action, action.slots[0]
    people.append((r, parts_))
    return r


for e in [o for o in root.children if o.name.startswith("Seat_")]:
    if e.name not in ("Seat_04", "Seat_09", "Seat_10"):
        official(e.location, seated)
for k in (1, 2, 3):
    official(bpy.data.objects[f"Stand_{k:02d}"].location, idle)
have = set(bpy.data.objects)
bpy.ops.import_scene.gltf(filepath=os.path.join(HERE, "standing_order.glb"))
bpy.ops.import_scene.gltf(filepath=os.path.join(HERE, "second_notice.glb"))
new = [o for o in bpy.data.objects if o not in have]
for o in new:
    if o.name.startswith(("Collision_", "Trigger_", "BayField")):
        o.hide_render = True
    if o.parent is None:
        o.location = o.location - Vector(BRIDGE_AT) if not o.name.startswith("SecondNotice") else Vector((-7, -34, 3.0))
        if o.name.startswith("SecondNotice"):
            o.rotation_mode, o.rotation_euler = "XYZ", (0, 0, math.radians(150))
scene.frame_set(20)


def lamp(loc, energy, size, color=SODIUM, aim=(0, 0, -1)):
    o = light("Bridge light", "AREA", energy, color, loc=loc, size=size)
    o.rotation_euler = Vector(aim).to_track_quat("-Z", "Y").to_euler()


for x in (-8.4, -4.2, 0, 4.2, 8.4):
    for y in (-3.4, -.2, 2.4):
        lamp((x, y, TOP - .62), 210, 1.3, (1, .98, .72))
for x in (-6, 0, 6):
    lamp((x, 5.0, TOP - .3), 190, 1.6, (1, .90, .70))
    lamp((x, -4.6, 3.9), 60, 2.5, (.95, 1, .85), (0, 1, -.35))
sun = light("Gate sun", "SUN", 3.0, (1, .96, .88))
sun.rotation_euler = Vector((-.5, .7, -.5)).to_track_quat("-Z", "Y").to_euler()
for name, eye, target, lens in (("12_bridge_wide", (9.7, 5.7, 4.1), (-2.2, -4.2, .9), 21),
                                ("13_bridge_station", (3.55, -4.35, 1.62), (1.95, -3.35, .98), 30),
                                ("14_bridge_view", (.55, GY + 1.55, GZ_ + 1.78), (0, -8, 1.55), 24)):
    if ONLY is None or name in ONLY:
        look(eye, target, lens)
        render(name, suns=False)
print("ALL DONE")
