"""Two rooms, each its own scene: the engine room of Kitchen Table and the ward of Nearest Hand.
run_blender.py rooms.py engine|ward [noexport] [draft] [views=...] [out=...]
Origin on the floor, forward along -Y. Ship_Origin shows where the ship lies as seen from the room."""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True
from civkit import *
import shapes

BLANKET, SOFT, LEAFY, SIGNAL = range(13, 17)


def extra(ward):
    MATS.extend((material("Blanket", (.52, .42, .29) if ward else (.62, .33, .10), rough=.85), material("Soft_Floor", (.42, .35, .26), rough=.80), material("Leaf", (.07, .25, .06), rough=.75), material("Signal_Red", (.55, .018, .012), rough=.45)))


def tube_room(section, y0, y1, wall, mats):
    """Room carved out of a thick shell. section: (x, z) points round the inside; mats(k) paints each inner side."""
    cx, cz = sum(p[0] for p in section) / len(section), sum(p[1] for p in section) / len(section)

    def loop(y, grow):
        out = []
        for x, z in section:
            d = Vector((x - cx, 0, z - cz))
            out.append(Vector((x, y, z)) + d.normalized() * grow)
        return out
    a, b = bmesh.new(), bmesh.new()
    loft(a, [loop(y0 - wall, wall * 1.3), loop(y1 + wall, wall * 1.3)], lambda i, k: GREY)
    loft(b, [loop(y0, 0), loop(y1, 0)], lambda i, k: mats(k if i is not None else None))
    return a, b


def mug(bm, p, mat=TRIM):
    p = Vector(p)
    turned(bm, p, p + Vector((0, 0, .10)), ((0, .038), (.9, .042), (1, .036)), mat, 10, DARK)
    box(bm, T(p + Vector((.055, 0, .05))), (.03, .012, .05), mat)


def chair(bm, m, mat=LIV):
    slab(bm, m @ T((0, 0, .44)), (.50, .48, .10), mat, .035)
    slab(bm, m @ T((0, .26, .80)) @ R(-10, "X"), (.48, .09, .62), mat, .04)
    for x in (-.2, .2):
        for y in (-.19, .19):
            rod(bm, m @ Vector((x, y, 0)), m @ Vector((x, y, .42)), .022, METAL, 6)


def door_leaf(bm, w, h, mat=LIV):
    slab(bm, Matrix(), (w, .08, h), mat, .03)
    slab(bm, T((0, 0, h * .18)), (w * .5, .11, h * .28), DARK, .02)
    box(bm, T((0, 0, h * .18)), (w * .42, .125, h * .22), CABIN)
    for s in (-1, 1):
        box(bm, T((w * .36, s * .06, -h * .06)), (.05, .04, .34), METAL)


def lying(path, at, yaw):
    """A character on their back, head toward +Y before yaw."""
    for o in person(path, "Idle", .5, (0, 0, 0)):
        if o.parent is None:
            o.matrix_world = T(at) @ R(yaw, "Z") @ T((0, -.9, .13)) @ R(-90, "X") @ o.matrix_world
    bpy.context.view_layer.update()


# ================================================================ the engine room of Kitchen Table
def engine_room():
    random.seed(77)
    ship = Ship("kitchen_table_engine_room")
    root = ship.root
    Y0, Y1, TOP, G, AX = -3.4, 3.4, 5.7, 2.8, 3.2                        # ends, ceiling, gallery floor, axis of the drive
    sec = [(-2.1, 0), (2.1, 0), (2.85, .75), (3.1, 2.0), (3.1, 4.3), (2.5, 5.3), (1.6, TOP), (-1.6, TOP), (-2.5, 5.3), (-3.1, 4.3), (-3.1, 2.0), (-2.85, .75)]
    a, b = tube_room(sec, Y0, Y1, .16, lambda k: LIV if k in (3, 9, 2, 10) else DARK if k == 0 else GREY if k is None else TRIM if k in (1, 11) else GREY)
    shell = part(a, "Room", root)
    cuts = [b]
    for x, z in ((-1.55, G), (1.2, 0)):                                  # upper door to the kitchen, lower door to the shop
        c = bmesh.new()
        block(c, x - .5, x + .5, Y0 - 1, Y0 + .1, z + .001, z + 2.05, TRIM)
        cuts.append(c)
    for sg in (-1, 1):                                                   # the two pairs of portholes seen from outside
        for y in (.3, 1.8):
            c = bmesh.new()
            block(c, sg * 2.5, sg * 4, y - .25, y + .25, AX + 2.1 - .4, AX + 2.1 + .4, TRIM)
            cuts.append(c)
    carve(shell, cuts)
    f = bmesh.new()
    for sg in (-1, 1):
        for y in (.3, 1.8):
            window_frame(f, frame_on((sg * 3.0, y, AX + 1.55), (sg, 0, .25)), .5, .62, .07, .06, DARK)
    for y in (-3.3, -1.7, -.1, 1.5, 3.1):                                # frames of the hull
        vs = [[f.verts.new((x * k, yy, 2.85 + (z - 2.85) * k)) for x, z in sec] for k, yy in ((1.01, y - .09), (.955, y - .07), (.955, y + .07), (1.01, y + .09))]
        fs = []
        for i in range(3):
            for k in range(1, 12):
                j = (k + 1) % 12
                fs.append(f.faces.new((vs[i][k], vs[i + 1][k], vs[i + 1][j], vs[i][j])))
                fs[-1].material_index = METAL if i == 1 else GREY
        orient(fs, Vector((0, y, 2.85)))
        for q in fs:
            q.normal_flip()

    # ---- the machine: the forward end of the drive, held by four feeds that run out to the ring
    for x, z in ((-1.55, G), (1.2, 0)):
        for x0, x1, z0, z1 in ((x - .62, x - .5, 0, 2.15), (x + .5, x + .62, 0, 2.15), (x - .62, x + .62, 2.05, 2.17)):
            block(f, x0, x1, Y0 - .1, Y0 + .10, z + z0, z + z1, TRIM)
    c = Vector((0, 0, AX))
    turned(f, (0, -1.5, AX), (0, Y1 + .05, AX), ((0, .50), (.03, .74), (.10, .84), (.13, .84), (.14, .70), (.60, .70), (.61, 1.0), (.74, 1.12), (.97, 1.18), (1, 1.3)), GREY, 28, METAL)
    turned(f, (0, -1.52, AX), (0, -1.72, AX), ((0, .50), (.7, .46), (1, .30)), TRIM, 20, DARK)
    for y in (-1.02, 1.42):
        hoopring(f, (0, y, AX), .86, .86, 2, ((-.12, -.1), (-.12, .13), (.12, .13), (.12, -.1)), METAL, 28)
        for k in range(12):
            q = R(30 * k + 15, "Y") @ Vector((.92, 0, 0))
            box(f, T(c + q + Vector((0, y - .13, 0))) @ R(30 * k + 15, "Y"), (.08, .06, .08), DARK, False)
    for k in range(4):                                                   # ring feeds, on the diagonals like the struts outside
        d = R(45 + 90 * k, "Y") @ Vector((1, 0, 0))
        p, q = c + d * .9 + Vector((0, 2.35, 0)), c + d * 3.6 + Vector((0, 2.35, 0))
        turned(f, p, q, ((0, .34), (.12, .34), (.16, .25), (.9, .25), (1, .3)), LIV if k != 2 else TRIM, 14)
        for u in (.35, .6):
            hoopring(f, (0, 0, 0), .25, .25, 2, ((-.04, -.02), (-.04, .05), (.04, .05), (.04, -.02)), METAL, 14, axis_frame(p, q)[0] @ T((0, (u - .5) * 2.7, 0)))
    for s in (-1, 1):                                                    # cradle under the machine
        for y in (-.9, 1.3, 2.6):
            beam(f, (s * .55, y, AX - .75), (s * 1.0, y, .02), .16, .26, METAL, (0, 1, 0))
        slab(f, T((s * 1.0, .9, .05)), (.36, 4.1, .10), GREY, .02)
    # coolant: out of the machine, down through a pump, away aft
    for s, mat in ((-1, TRIM), (1, METAL)):
        pipe(f, [(s * .62, -.75, AX - .7), (s * .62, -.75, 1.35), (s * .62, .2, .95), (s * .62, 3.35, .95)], .085, mat, 8)
        turned(f, (s * .62, .5, .95), (s * .62, 1.15, .95), ((0, .12), (.15, .22), (.85, .22), (1, .12)), GREY, 14)
        pipe(f, [(s * 2.7, -3.35, 4.62), (s * 2.7, 3.35, 4.62)], .06, mat, 6)
        pipe(f, [(s * 2.55, -3.35, 4.86), (s * 2.55, 3.35, 4.86)], .035, DARK, 6)
    for k in range(5):
        pipe(f, [(-1.2 + k * .1, 3.3, TOP - .12), (-1.2 + k * .1, -.2, TOP - .12), (-1.2 + k * .1, -.2, AX + .85)] if k < 2 else [(-1.2 + k * .1, 3.3, TOP - .12), (-1.2 + k * .1, -3.35, TOP - .12)], .03, DARK if k % 2 else TRIM, 5)
    for x in (-.9, .9):                                                  # lamps: caged strips, and a string of odd ones
        slab(f, T((x, .2, TOP - .10)), (.18, 2.6, .07), DARK, .02)
        box(f, T((x, .2, TOP - .15)), (.12, 2.5, .04), CABIN)
    for x in (-1.45, 1.45):
        slab(f, T((x, -.6, G - .16)), (.14, 1.8, .06), DARK, .02)
        box(f, T((x, -.6, G - .20)), (.09, 1.7, .03), CABIN)
    pts = [Vector((-2.35 + 4.7 * u, -3.1 + .25 * math.sin(3 * math.pi * u), 5.12 - .30 * math.sin(math.pi * u))) for u in np.linspace(0, 1, 13)]
    for p, q in zip(pts, pts[1:]):
        rod(f, p, q, .008, DARK, 4)
        rod(f, q - Vector((0, 0, .02)), q - Vector((0, 0, .06)), .018, METAL, 6)
        turned(f, q - Vector((0, 0, .06)), q - Vector((0, 0, .15)), ((0, .018), (.6, .042), (1, .015)), CABIN, 8)

    # ---- gallery on three sides, with railings, and a steep stair down to port
    def deck(x0, x1, y0, y1):
        slab(f, T(((x0 + x1) / 2, (y0 + y1) / 2, G - .05)), (x1 - x0, y1 - y0, .10), METAL, .015)
        for y in span(y0 + .12, y1 - .12, .24):
            box(f, T(((x0 + x1) / 2, y, G + .004)), (x1 - x0 - .12, .05, .012), DARK, False)
    deck(-3.05, 3.05, -3.38, -2.05)
    deck(-3.05, -1.55, -2.05, 1.3)
    deck(1.55, 3.05, -.75, 1.3)
    rails = (((1.6, -2.05), (-1.55, -2.05), (-1.55, 1.25)), ((1.55, 1.25), (1.55, -.75), (2.0, -.75)))
    for line in rails:
        for h in (.5, 1.0):
            for p, q in zip(line, line[1:]):
                rod(f, (*p, G + h), (*q, G + h), .024, TRIM if h == 1 else METAL, 8)
        for p, q in zip(line, line[1:]):
            n = max(1, round((Vector(q) - Vector(p)).length / 1.0))
            for i in range(n + 1):
                x, y = Vector(p).lerp(Vector(q), i / n)
                rod(f, (x, y, G - .1), (x, y, G + 1.0), .024, METAL, 8)
    for x, y in ((-1.62, -2.0), (-1.62, 1.2), (1.90, 1.2), (1.90, -.7)):
        rod(f, (x, y, 0), (x, y, G), .05, GREY, 8)
    for i in range(9):                                                   # stair along the port wall, from the front gallery down
        u = (i + 1) / 10
        slab(f, T((2.35, -2.05 + 1.35 * 1.55 * u, G * (1 - u))), (.78, .24, .04), METAL, .01)
    for x in (1.94, 2.76):
        beam(f, (x, -2.05, G - .02), (x, -2.05 + 1.35 * 1.55, .02), .05, .20, GREY)
        if x < 2:
            rod(f, (x, -2.05, G + .9), (x, .0, .95), .022, TRIM, 8)
            rod(f, (x, .0, .95), (x, .0, 0), .022, METAL, 8)

    # ---- control desk on the gallery, looking down the length of the machine
    d = T((-.35, -2.28, G))
    slab(f, d @ T((0, .08, .42)), (1.5, .30, .84), LIV, .04)
    slab(f, d @ T((0, .02, .90)) @ R(20, "X"), (1.6, .52, .09), GREY, .03)
    for x, w, m in ((-.52, .34, DRIVE), (-.12, .30, CABIN), (.22, .22, DRIVE)):
        box(f, d @ T((x, .02, .952)) @ R(20, "X"), (w, .28, .015), m)
    for i in range(4):
        rod(f, d @ Vector((.44 + i * .09, .06, .94)), d @ Vector((.44 + i * .09, 0, 1.06)), .012, METAL, 6)
        rod(f, d @ Vector((.44 + i * .09, 0, 1.05)), d @ Vector((.44 + i * .09, -.01, 1.10)), .024, TRIM if i % 2 else DARK, 8)
    mug(f, d @ Vector((-.72, -.10, .92)), TRIM)
    chair(f, T((-.5, -2.98, G)) @ R(180, "Z"), TRIM)

    # ---- downstairs: bench, tools, spares, and the corner somebody really lives in
    slab(f, T((-2.2, -.7, .86)), (.72, 2.5, .07), BLANKET, .02)            # workbench
    for y in (-1.8, .4):
        for x in (-1.92, -2.46):
            rod(f, (x, y, 0), (x, y, .84), .03, METAL, 6)
    slab(f, T((-2.2, -.7, .26)), (.60, 2.2, .04), GREY, .01)
    slab(f, T((-2.05, .2, .97)), (.24, .20, .16), METAL, .03)              # vice
    rod(f, (-1.92, .2, .98), (-1.74, .2, .98), .02, METAL, 6)
    for i, (y, s) in enumerate(((-1.5, .24), (-1.15, .30), (-.75, .22), (-.35, .27), (.1, .3))):
        slab(f, T((-2.2, y, .28 + s / 2)), (.42, .3, s), (TRIM, METAL, LIV, GREY, TRIM)[i], .02)
    for a, b in ((-1.59, -.21), (.01, .50)):
        slab(f, T((-2.93, (a + b) / 2, 1.52)), (.05, b - a, .85), BLANKET, .01)          # tool board, every tool in its painted place
    for i in range(11):
        y, h = -1.51 + i * .172 if i < 8 else .10 + (i - 8) * .15, (.42, .30, .36, .24, .46, .34, .28, .40, .22, .38, .30)[i]
        box(f, T((-2.88, y, 1.84 - h / 2)), (.03, .035, h), METAL)
        slab(f, T((-2.88, y, 1.84 - h)), (.05, .08 if i % 3 else .13, .09), (TRIM, DARK, LIV)[i % 3], .01)
    turned(f, (-2.25, -1.4, .90), (-2.25, -1.4, 1.0), ((0, .13), (.7, .15), (1, .14)), METAL, 14, DARK)     # half-stripped pump
    rod(f, (-2.25, -1.4, .98), (-2.25, -1.4, 1.12), .03, TRIM, 8)
    for i in range(6):
        rod(f, (-2.02 + .05 * (i % 2), -1.2 + i * .08, .90), (-2.02 + .05 * (i % 2), -1.2 + i * .08, .93), .018, METAL, 6)
    rod(f, (-2.5, .45, .9), (-2.42, .3, 1.35), .015, METAL, 6)              # bench lamp
    rod(f, (-2.42, .3, 1.35), (-2.2, .1, 1.42), .015, METAL, 6)
    turned(f, (-2.2, .1, 1.45), (-2.14, .06, 1.34), ((0, .03), (1, .09)), TRIM, 10, CABIN)
    for z in (.05, .62, 1.2):                                            # spares, strapped in
        slab(f, T((2.32, 1.7, z + .02)), (.62, 2.4, .04), GREY, .01)
    for y in (.5, 2.9):
        for x in (2.03, 2.6):
            rod(f, (x, y, 0), (x, y, 1.75), .025, METAL, 6)
    y = .66
    for z in (.09, .66, 1.24):
        y = .66
        while y < 2.7:
            w, h = random.uniform(.2, .42), random.uniform(.2, .40)
            at = T((2.32, y + w / 2, z + h / 2))
            if random.random() < .6:
                slab(f, at, (.44, w * .92, h), random.choice((LIV, TRIM, GREY, METAL)), .02)
            else:
                turned(f, at @ Vector((0, 0, -h / 2)), at @ Vector((0, 0, h / 2)), ((0, w * .45), (.85, w * .45), (1, w * .3)), random.choice((METAL, TRIM)), 12)
            y += w + .04
        rod(f, (2.02, .5, z + .24), (2.02, 2.9, z + .24), .012, TRIM, 6)
    m = T((-2.05, 2.1, 0)) @ R(-62, "Z")                                 # the armchair by the warm end of the pump
    slab(f, m @ T((0, 0, .27)), (.78, .74, .30), TRIM, .06)
    slab(f, m @ T((0, -.03, .46)), (.54, .58, .14), BLANKET, .05)
    slab(f, m @ T((0, .33, .74)) @ R(-12, "X"), (.76, .18, .74), TRIM, .07)
    for s in (-1, 1):
        slab(f, m @ T((s * .36, 0, .52)), (.14, .70, .26), TRIM, .05)
    slab(f, m @ T((.36, -.06, .67)), (.20, .40, .05), LIV, .02)             # a folded blanket on its arm
    slab(f, T((-1.35, 2.75, .24)), (.44, .44, .48), METAL, .04)              # crate for a table, kettle, two mugs, a board game
    turned(f, (-1.42, 2.84, .48), (-1.42, 2.84, .68), ((0, .10), (.5, .115), (.9, .07), (1, .02)), METAL, 14)
    rod(f, (-1.42, 2.76, .60), (-1.42, 2.64, .68), .018, METAL, 6)
    mug(f, (-1.24, 2.66, .48), LIV)
    mug(f, (-1.20, 2.86, .48), TRIM)
    slab(f, T((-1.7, 1.75, .012)), (1.3, 1.9, .022), BLANKET, .008)          # rug
    for i in range(5):
        box(f, T((-1.7, 1.05 + i * .35, .026)), (1.26, .06, .006), TRIM if i % 2 else LIV)
    for i, (y, s) in enumerate(((2.25, .15), (2.55, .19), (2.85, .13))):       # plants in a clamped tray under a lamp
        p = Vector((-2.78, y, 1.36))
        turned(f, p, p + Vector((0, 0, .15)), ((0, .06), (1, .085)), TRIM if i % 2 else METAL, 10, DARK)
        for k in range(7):
            a = 2.4 * k
            q = p + Vector((0, 0, .13))
            e = q + Vector((math.cos(a) * s * .7 + .03, math.sin(a) * s * .7, s * (1.3 - .1 * k)))
            m2, l = axis_frame(q, e)
            loft(f, [[m2 @ Vector((sx * w_, u * l, sz * .006)) for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for u, w_ in ((-.5, .008), (.1, .035), (.5, .004))], lambda i_, k_: LEAFY)
    slab(f, T((-2.80, 2.55, 1.33)), (.28, .92, .05), GREY, .01)
    box(f, T((-2.78, 2.55, 1.86)), (.10, .8, .03), CABIN)
    rod(f, (-3.02, -2.62, 1.92), (-3.02, -1.98, 1.92), .015, METAL, 6)          # a line with two work shirts and a towel
    for y, mat, w, h in ((-2.5, LIV, .34, .52), (-2.12, BLANKET, .24, .42)):
        slab(f, T((-2.96, y, 1.90 - h / 2)), (.05, w, h), mat, .02)
    for i in range(6):                                                   # heights of growing children, marked on the door post
        box(f, T((1.76, Y0 + .115, .78 + i * .13)), (.10 if i % 2 else .07, .02, .018), CABIN if i == 5 else TRIM)
    part(f, "Fittings", root)

    # ---- moving parts. One clip each
    g = bmesh.new()                                                      # rotor inside the open waist of the machine
    for k in range(10):
        m = R(36 * k, "Y") @ T((.77, 0, 0))
        slab(g, m, (.10, 1.9, .20), METAL if k % 2 else TRIM, .025)
    o = part(g, "Core_Rotor", root, (0, .2, AX))
    clip(o, "Core_Idle", "rotation_euler", 1, ((0, 0), (4, 2 * math.pi)), "LINEAR")
    g = bmesh.new()
    turned(g, (0, -.95, 0), (0, .95, 0), ((0, .715), (.5, .73), (1, .715)), DRIVE, 28)
    part(g, "Core_Glow", root, (0, .2, AX))
    g = bmesh.new()
    for y in (-.62, 0, .62):
        hoopring(g, (0, y, 0), .80, .80, 2, ((-.07, 0), (-.07, .13), (.07, .13), (.07, 0)), DRIVE, 28)
    o = part(g, "Core_Charge_Bands", root, (0, .2, AX))
    clip(o, "Core_Charge", "scale", -1, ((0, .86), (.8, .94), (1.3, .90), (3, 1.0)))
    for i, s in enumerate((-1, 1)):                                      # two sleeves close over the light
        g = bmesh.new()
        hoopring(g, (0, 0, 0), 1.0, 1.0, 2, ((-.5, -.04), (-.5, .04), (.5, .04), (.5, -.04)), GREY, 28)
        hoopring(g, (0, -s * .46, 0), 1.0, 1.0, 2, ((-.05, 0), (-.05, .09), (.05, .09), (.05, 0)), TRIM, 28)
        o = part(g, f"Core_Sleeve_{i + 1:02d}", root, (0, .2 + s * 1.62, AX))
        clip(o, "Core_Shutdown", "location", 1, ((0, .2 + s * 1.62), (.5, .2 + s * 1.62), (2.2, .2 + s * .50)))
    g = bmesh.new()                                                      # the hand shut-off: a big red wheel nobody can miss
    hoopring(g, (0, 0, 0), .24, .24, 2, ((-.025, -.025), (-.025, .025), (.025, .025), (.025, -.025)), SIGNAL, 20)
    for k in range(3):
        rod(g, (0, 0, 0), R(120 * k, "Y") @ Vector((.24, 0, 0)), .018, METAL, 6)
    rod(g, (0, -.03, 0), (0, .16, 0), .035, METAL, 8)
    o = part(g, "Shutoff_Wheel", root, (.95, -1.98, G + 1.16))
    clip(o, "Core_Shutdown", "rotation_euler", 1, ((0, 0), (1.2, rad(270))))
    b = bmesh.new()
    slab(b, T((.95, -1.80, G + .55)), (.22, .16, 1.3), TRIM, .03)
    pipe(b, [(.95, -1.76, G + .1), (.95, -1.76, AX - .1), (.62, -1.4, AX - .1)], .035, METAL, 6)
    part(b, "Shutoff_Post", root)
    for i, (x, y) in enumerate(((-2.2, -2.9), (2.2, 2.9))):
        b = bmesh.new()
        turned(b, (0, 0, .12), (0, 0, 0), ((0, .10), (1, .12)), DARK, 12)
        part(b, f"Warning_Lamp_Base_{i + 1:02d}", root, (x, y, 5.05))
        g = bmesh.new()
        slab(g, T((0, 0, -.07)), (.16, .07, .12), RED, .02)
        slab(g, T((0, .05, -.07)), (.19, .03, .14), METAL, .01)
        o = part(g, f"Warning_Lamp_{i + 1:02d}", root, (x, y, 5.05))
        clip(o, "Core_Breach_Warning", "rotation_euler", 2, ((0, 0), (1.5, 2 * math.pi)), "LINEAR")
    for i in range(4):                                                   # vents over the machine swing open and shut in alarm
        g = bmesh.new()
        slab(g, T((0, 0, -.16)), (1.1, .03, .32), TRIM, .01)
        o = part(g, f"Vent_{i + 1:02d}", root, (0, 1.0 + i * .5, TOP - .02))
        clip(o, "Core_Breach_Warning", "rotation_euler", 0, ((0, rad(82)), (.4, rad(10)), (1.1, rad(10)), (1.5, rad(82))))
    for i, (x, z) in enumerate(((-1.55, G), (1.2, 0))):
        g = bmesh.new()
        door_leaf(g, 1.04, 2.05)
        o = part(g, f"Door_{i + 1:02d}", root, (x, Y0 - .08, z + 1.03))
        clip(o, f"Door_{i + 1:02d}_Open", "location", 0, ((0, x), (1.0, x + (1.06 if i == 0 else -1.06))))
        collision(f"Collision_Door_{i + 1:02d}", o, -.52, .52, -.05, .05, -1.02, 1.02)
        ship.mark("Entry", (x, Y0 + .2, z), (0, 1, 0))
    for p, dn in (((-.35, -2.75, G), (0, 1, 0)), ((.95, -2.4, G), (0, 1, 0)), ((-1.5, -.7, 0), (-1, 0, 0)), ((1.6, 1.7, 0), (1, 0, 0))):
        ship.mark("Interact", p, dn)
    ship.mark("Seat", (-.5, -2.95, G), (0, 1, 0))
    ship.mark("Seat", (-2.0, 2.08, 0), (.88, -.47, 0))
    e = empty("Ship_Origin", root, (0, -6.0, 3.2))
    # ---- collision
    K = lambda *b: collision(ship.count("Collision_Room"), root, *b)
    K(-2.2, 2.2, Y0, Y1, -.2, 0)
    for s in (-1, 1):
        K(s * 3.05, s * 3.3, Y0, Y1, 0, TOP)
    K(-3.2, 3.2, Y1, Y1 + .2, 0, TOP)
    K(-3.2, 3.2, Y0, Y1, TOP, TOP + .2)
    for x0, x1, z0, z1 in ((-3.2, -2.05, G, TOP), (-1.05, 3.2, G, TOP), (-2.05, -1.05, G + 2.05, TOP), (-3.2, .7, 0, G - .1), (1.7, 3.2, 0, G - .1), (.7, 1.7, 2.05, G - .1)):
        K(x0, x1, Y0 - .16, Y0, z0, z1)
    K(-3.05, 3.05, Y0, -2.05, G - .1, G)
    K(-3.05, -1.55, -2.05, 1.3, G - .1, G)
    K(1.55, 3.05, -.75, 1.3, G - .1, G)
    K(-1.55, 1.6, -2.08, -2.0, G, G + 1.05)
    K(-1.6, -1.5, -2.05, 1.3, G, G + 1.05)
    K(1.5, 1.6, -.75, 1.3, G, G + 1.05)
    tube_collision(ship, (0, -1.7, AX), (0, Y1, AX), 1.0, "Core")
    beam_collision(ship, (2.35, -2.05, G - .06), (2.35, .04, .0), .82, .1, "Stair")
    K(-2.6, -1.84, -1.95, .55, 0, .9)
    K(2.0, 2.65, .5, 2.9, 0, 1.8)
    K(-2.5, -1.55, 1.6, 2.55, 0, .95)
    K(-1.15, .5, -2.45, -2.1, G, G + .95)
    return ship


# ================================================================ the ward of Nearest Hand
def bed():
    """Hospital bed 2.2 m long, head at +Y, made up and ready. It has rails, wheels that lock, and a light of its own."""
    g = bmesh.new()
    slab(g, T((0, 0, .34)), (.80, 2.05, .10), GREY, .03)
    for x in (-.32, .32):
        for y in (-.85, .85):
            rod(g, (x, y, .08), (x, y, .32), .028, METAL, 6)
            rod(g, (x - .03, y, .06), (x + .03, y, .06), .06, DARK, 10)
    slab(g, T((0, -.32, .47)), (.88, 1.45, .17), LIV, .06)
    slab(g, T((0, .68, .54)) @ R(14, "X"), (.88, .68, .17), LIV, .06)
    slab(g, T((0, -.42, .55)), (.93, 1.30, .11), BLANKET, .045)
    slab(g, T((0, .20, .585)), (.93, .20, .07), LIV, .03)
    slab(g, T((0, .72, .70)) @ R(16, "X"), (.58, .36, .12), LIV, .05)
    slab(g, T((0, 1.08, .62)), (.92, .07, .86), LIV, .03)
    slab(g, T((0, -1.07, .50)), (.92, .06, .54), LIV, .03)
    box(g, T((0, -1.105, .60)), (.92, .012, .06), TRIM)
    for s in (-1, 1):
        rod(g, (s * .48, .15, .74), (s * .48, .85, .74), .018, METAL, 8)
        for y in (.18, .82):
            rod(g, (s * .48, y, .38), (s * .48, y, .74), .015, METAL, 6)
    return g


def ward():
    random.seed(5)
    ship = Ship("nearest_hand_ward")
    root = ship.root
    W, Y0, Y1, TOP = 7.3, -6.9, 6.5, 2.95
    sec = [(-W, 0), (W, 0), (W, 2.35), (W - .55, 2.80), (W - 1.2, TOP), (-W + 1.2, TOP), (-W + .55, 2.80), (-W, 2.35)]
    a, b = tube_room(sec, Y0, Y1, .16, lambda k: SOFT if k == 0 else LIV)
    shell = part(a, "Room", root)
    cuts = [b]
    for x in (-5.4, -1.8, 1.8, 5.4):
        c = bmesh.new()
        block(c, x - 1.35, x + 1.35, Y0 - 1, Y0 + .1, .775, 2.225, LIV)
        cuts.append(c)
    c = bmesh.new()
    block(c, -1.1, 1.1, Y1 - .1, Y1 + 1, .001, 2.25, TRIM)
    cuts.append(c)
    carve(shell, cuts)
    f = bmesh.new()
    # ---- forward windows, matching the four seen from outside, each with a sill to sit on
    for i, x in enumerate((-5.4, -1.8, 1.8, 5.4)):
        window_frame(f, T((x, Y0 - .09, 1.5)) @ R(90, "X"), 2.62, 1.38, .16, .12, LIV)
        box(f, T((x, Y0 - .06, 1.5)), (.09, .16, 1.4), LIV)
        slab(f, T((x, Y0 + .24, .42)), (2.8, .46, .10), BLANKET, .04)
        slab(f, T((x, Y0 + .22, .18)), (2.7, .38, .36), LIV, .04)
        g = bmesh.new()                                                  # shutter, stowed in its box over the window
        for k in range(6):
            slab(g, T((0, 0, -.62 + k * .25)), (2.66, .05, .235), GREY, .012)
        o = part(g, f"Shutter_{i + 1:02d}", root, (x, Y0 + .10, 2.98))
        clip(o, "Shutters_Close", "location", 2, ((0, 2.98), (2.5, 1.5)))
    # ---- a band of color, a rail to hold and warm strips of light
    for s in (-1, 1):
        box(f, T((s * (W - .015), -.2, 1.02)), (.03, 13.2, .16), TRIM)
        rod(f, (s * (W - .10), Y0 + .3, .90), (s * (W - .10), Y1 - .1, .90), .025, METAL, 8)
        slab(f, T((s * 3.1, -.2, TOP - .04)), (.42, 12.2, .07), LIV, .02)
        box(f, T((s * 3.1, -.2, TOP - .085)), (.30, 12.0, .03), CABIN)
    for y in span(Y0 + .2, Y1 - .2, 2.45):                               # hull frames across the ceiling
        slab(f, T((0, y, TOP - .02)), (12.2, .22, .12), GREY, .03)
    for x in span(-4.4, 4.4, 2.2):
        box(f, T((x, -.4, .006)), (.05, 12.8, .010), GREY)
    # ---- eight beds, four on each side; each has its own light, shelf, screen and a chair for a friend
    meshes = part(bed(), "Bed_Mesh", None)
    n = 0
    for s in (-1, 1):
        for k in range(4):
            y = -4.55 + k * 2.45
            n += 1
            m = T((s * (W - 1.26), y, 0)) @ R(-90 * s, "Z")
            ob = link(bpy.data.objects.new(f"Bed_{n:02d}", meshes.data), root)
            ob.matrix_local = m
            collision(f"Collision_Bed_{n:02d}", ob, -.5, .5, -1.1, 1.1, 0, .85)
            ship.mark("Bed", (s * (W - 1.26), y, .62), (-s, 0, 0), size=.4)
            w = s * (W - .06)
            slab(f, T((w, y, 1.62)), (.14, 1.5, .34), GREY, .03)
            box(f, T((w - s * .08, y - .25, 1.62)), (.02, .62, .22), DRIVE if n in (2, 7) else DARK)
            for j in range(3):
                box(f, T((w - s * .095, y - .25, 1.56 + j * .06)), (.01, .50 - .12 * j, .014), CABIN)
            box(f, T((w - s * .08, y + .42, 1.66)), (.03, .32, .08), CABIN)
            slab(f, T((s * (W - .30), y + .84, .60)), (.44, .40, .05), LIV, .015)
            slab(f, T((s * (W - .30), y + .84, .30)), (.40, .36, .52), LIV, .03)
            box(f, T((s * (W - .52), y + .84, .42)), (.02, .22, .025), METAL)
            if n % 2:
                mug(f, (s * (W - .34), y + .78, .625), TRIM)
            else:                                                        # a plant from the ship's own garden
                p = Vector((s * (W - .30), y + .84, .625))
                turned(f, p, p + Vector((0, 0, .12)), ((0, .05), (1, .07)), TRIM, 10, DARK)
                for j in range(6):
                    a_ = 2.4 * j
                    e = p + Vector((math.cos(a_) * .11, math.sin(a_) * .11, .34 - .025 * j))
                    m2, l = axis_frame(p + Vector((0, 0, .1)), e)
                    loft(f, [[m2 @ Vector((sx * w_, u * l, sz * .005)) for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for u, w_ in ((-.5, .008), (.1, .032), (.5, .004))], lambda i_, k_: LEAFY)
            if k < 3:                                                    # slim screens between neighbors, folded back by the wall
                slab(f, T((s * (W - .85), y + 1.225, 1.15)), (1.5, .045, 1.7), LIV, .015)
                box(f, T((s * (W - .85), y + 1.225, 1.92)), (1.44, .055, .05), TRIM)
                for x in (s * (W - .2), s * (W - 1.5)):
                    rod(f, (x, y + 1.225, 0), (x, y + 1.225, .32), .02, METAL, 6)
            chair(f, T((s * (W - (2.4 if n == 4 else 2.75)), y + (-.86 if n == 4 else .86), 0)) @ R(s * 70, "Z"), TRIM)
    bpy.data.objects.remove(meshes)
    # ---- a nest for visitors of other shapes: a wide padded bowl with its own heat and air
    c = Vector((-1.75, 4.1, 0))
    turned(f, c, c + Vector((0, 0, .62)), ((0, .95), (.12, 1.05), (.8, 1.16), (1, 1.12)), LIV, 26, SOFT)
    hoopring(f, c + Vector((0, 0, .60)), 1.0, 1.0, 2, ((-.10, -.12), (-.13, .06), (.04, .14), (.14, 0), (.04, -.14)), BLANKET, 26, T(c + Vector((0, 0, .60))) @ R(90, "X") @ T(-(c + Vector((0, 0, .60)))))
    turned(f, c + Vector((0, 0, .55)), c + Vector((0, 0, .66)), ((0, .86), (.6, .84), (1, .55)), BLANKET, 22)
    ship.mark("Bed", c + Vector((0, 0, .66)), (0, -1, 0), size=.4)
    rod(f, c + Vector((-.9, .9, 0)), c + Vector((-.9, .9, 2.1)), .035, METAL, 8)
    rod(f, c + Vector((-.9, .9, 2.1)), c + Vector((-.3, .35, 2.2)), .03, METAL, 8)
    turned(f, c + Vector((-.3, .35, 2.24)), c + Vector((-.24, .30, 2.08)), ((0, .1), (1, .26)), TRIM, 16, HEAT)
    # ---- treatment bed in the middle, under its scanner
    slab(f, T((0, -1.4, .38)), (.62, 1.0, .72), GREY, .08)
    slab(f, T((0, -1.4, .80)), (.86, 2.2, .14), LIV, .05)
    slab(f, T((0, -1.4, .89)), (.76, 2.08, .08), TRIM, .035)
    slab(f, T((0, -.52, .96)), (.44, .28, .09), LIV, .035)
    slab(f, T((0, -1.4, .015)), (2.7, 3.6, .03), GREY, .01)
    for s in (-1, 1):
        slab(f, T((s * .92, -1.4, .09)), (.14, 2.9, .12), METAL, .02)       # rails for the scanner arch
        for y in (-2.0, -.8):
            box(f, T((s * .46, y, .80)), (.04, .3, .05), METAL)
    ship.mark("Bed", (0, -1.4, .93), (0, -1, 0), size=.4)
    turned(f, (0, -1.4, TOP), (0, -1.4, TOP - .22), ((0, .25), (1, .18)), GREY, 16)
    for a_ in (30, 150, 270):                                            # lamp cluster over the bed
        d = R(a_, "Z") @ Vector((.62, 0, 0))
        p = Vector((0, -1.4, TOP - .16))
        rod(f, p, p + d + Vector((0, 0, -.14)), .025, METAL, 6)
        turned(f, p + d + Vector((0, 0, -.08)), p + d + Vector((0, 0, -.20)), ((0, .1), (.4, .2), (1, .19)), LIV, 16, CABIN)
    g = bmesh.new()                                                      # the scanner: an open arch that glides the length of the bed
    pts = [Vector((math.cos(t) * .92, 0, .22 + (1.55 * math.sin(t) if 0 < t < math.pi else 0))) for t in np.linspace(0, math.pi, 15)]
    for p, q in zip(pts, pts[1:]):
        m, l = axis_frame(p, q, (0, 1, 0))
        slab(g, m, (.13, l + .05, .34), LIV, .03)
        up = (Vector((0, 0, .85)) - (p + q) / 2).normalized()
        box(g, T(up * .075) @ m, (.02, l * .8, .07), DRIVE)
    for s in (-1, 1):
        slab(g, T((s * .92, 0, .20)), (.22, .42, .16), GREY, .03)
    o = part(g, "Scanner_Arch", root, (0, -.45, 0))
    clip(o, "Scanner_Sweep", "location", 1, ((0, -.45), (2.5, -2.35), (5, -.45)))
    slab(f, T((1.55, -.6, .55)), (.5, .7, 1.1), LIV, .05)                    # its console
    slab(f, T((1.48, -.6, 1.22)) @ R(-24, "Y"), (.05, .62, .40), DARK, .02)
    box(f, T((1.45, -.6, 1.225)) @ R(-24, "Y"), (.02, .54, .32), DRIVE)
    slab(f, T((-1.5, -1.7, .82)), (.50, .8, .04), METAL, .01)                 # instrument trolley
    slab(f, T((-1.5, -1.7, .40)), (.50, .8, .04), METAL, .01)
    for x in (-1.72, -1.28):
        for y in (-2.05, -1.35):
            rod(f, (x, y, .05), (x, y, .82), .015, METAL, 6)
    for i, (y, m_) in enumerate(((-1.95, LIV), (-1.75, TRIM), (-1.5, GREY))):
        slab(f, T((-1.5, y, .88)), (.24, .13, .08), m_, .02)
    # ---- isolation room to starboard aft: glass from waist height, its own air, its own door
    x0, x1, yy = -7.3, -3.55, 4.15
    for a_, b_, y in ((-4.05, -3.5, yy),):
        slab(f, T(((a_ + b_) / 2, y, 1.42)), (b_ - a_, .12, 2.84), LIV, .02)
    slab(f, T((-6.2, yy, .45)), (2.2, .12, .90), LIV, .02)
    window_frame(f, T((-6.2, yy, 1.56)) @ R(90, "X"), 2.06, 1.24, .07, .07, TRIM)
    slab(f, T((-6.2, yy, 2.54)), (2.2, .12, .62), LIV, .02)
    slab(f, T((-4.6, yy, 2.52)), (1.1, .12, .70), LIV, .02)
    slab(f, T((-3.55, 5.33, .45)), (.12, 2.34, .90), LIV, .02)
    window_frame(f, T((-3.55, 5.33, 1.56)) @ R(90, "Z") @ R(90, "X"), 2.1, 1.24, .07, .07, TRIM)
    slab(f, T((-3.55, 5.33, 2.54)), (.12, 2.34, .62), LIV, .02)
    slab(f, T((-5.7, 5.75, .40)), (1.2, .5, .74), GREY, .06)                  # operating bed
    slab(f, T((-5.7, 5.75, .84)), (2.1, .76, .14), TRIM, .05)
    ship.mark("Bed", (-5.7, 5.75, .92), (1, 0, 0), size=.4)
    rod(f, (-5.7, 5.75, TOP), (-5.7, 5.75, 2.45), .04, METAL, 8)
    turned(f, (-5.7, 5.75, 2.48), (-5.7, 5.75, 2.34), ((0, .16), (.4, .42), (1, .40)), LIV, 22, CABIN)
    slab(f, T((-7.05, 5.2, .95)), (.42, 1.7, .06), METAL, .015)
    slab(f, T((-7.05, 5.2, .46)), (.38, 1.6, .92), LIV, .03)
    g = bmesh.new()
    slab(g, Matrix(), (1.10, .06, 2.15), LIV, .02)
    box(g, T((-.42, -.045, -.05)), (.05, .04, .4), METAL)
    o = part(g, "Isolation_Door", root, (-4.6, yy - .10, 1.09))
    c = bmesh.new()
    box(c, T((.06, 0, .38)), (.62, 1, .84), TRIM)
    carve(o, [c])
    w = bmesh.new()
    window_frame(w, T((.06, 0, .38)) @ R(90, "X"), .62, .84, .04, .045, TRIM)
    part(w, "Isolation_Door_Window", o)
    clip(o, "Isolation_Door_Open", "location", 0, ((0, -4.6), (1.2, -5.72)))
    collision("Collision_Isolation_Door", o, -.55, .55, -.05, .05, -1.07, 1.07)
    # ---- medics' desk to port aft: a curve that sees every bed
    d = Vector((3.9, 4.75, 0))
    for i in range(7):
        a_ = 180 + 15 * i - 5
        m = T(d) @ R(a_, "Z") @ T((1.35, 0, 0))
        slab(f, m @ T((0, 0, .50)), (.12, .38, 1.0), LIV, .03)
        slab(f, m @ T((-.20, 0, .76)), (.52, .345, .05), BLANKET, .012)
        box(f, m @ T((.065, 0, .84)), (.02, .37, .07), TRIM)
        if i in (1, 3, 5):
            slab(f, m @ T((-.16, 0, 1.00)) @ R(14, "Y"), (.03, .32, .30), DARK, .01)
            box(f, m @ T((-.18, 0, 1.00)) @ R(14, "Y"), (.02, .28, .25), DRIVE)
    chair(f, T(d + Vector((-.45, -.35, 0))) @ R(-45, "Z"), BLANKET)
    chair(f, T(d + Vector((.25, -.55, 0))) @ R(-10, "Z"), BLANKET)
    ship.mark("Seat", d + Vector((-.45, -.35, 0)), (-.7, -.7, 0))
    ship.mark("Seat", d + Vector((.25, -.55, 0)), (-.17, -.98, 0))
    for i in range(4):                                                   # supply wall: labelled by color and by place
        x = 2.2 + i * 1.22
        slab(f, T((x, 6.28, 1.15)), (1.16, .42, 2.3), LIV, .03)
        for k in range(4):
            slab(f, T((x, 6.06, .36 + k * .54)), (1.04, .05, .47), LIV if (i + k) % 3 else TRIM, .015)
            box(f, T((x, 6.02, .36 + k * .54)), (.3, .03, .03), METAL)
    slab(f, T((-2.35, 6.20, .55)), (1.8, .5, 1.1), LIV, .04)                 # tea, water, clean cups
    slab(f, T((-2.35, 6.18, 1.12)), (1.86, .56, .05), BLANKET, .015)
    turned(f, (-2.9, 6.2, 1.14), (-2.9, 6.2, 1.46), ((0, .12), (.6, .13), (.9, .08), (1, .03)), METAL, 16)
    for k in range(5):
        mug(f, (-2.45 + k * .13, 6.22, 1.145), TRIM if k % 2 else LIV)
    for s in (-1, 1):                                                    # doorway
        block(f, s * 1.1, s * 1.24, Y1 - .08, Y1 + .2, 0, 2.38, TRIM)
    block(f, -1.24, 1.24, Y1 - .08, Y1 + .2, 2.25, 2.40, TRIM)
    part(f, "Fittings", root)
    for i, s in enumerate((-1, 1)):
        g = bmesh.new()
        door_leaf(g, 1.10, 2.24)
        o = part(g, f"Door_{i + 1:02d}", root, (s * .55, Y1 + .09, 1.13))
        clip(o, "Door_Open", "location", 0, ((0, s * .55), (1.4, s * 1.62)))
        collision(f"Collision_Door_{i + 1:02d}", o, -.55, .55, -.05, .05, -1.12, 1.12)
    ship.mark("Entry", (0, Y1 - .3, 0), (0, -1, 0))
    for p, dn in (((1.9, -.6, 0), (-1, 0, 0)), ((-4.6, 3.6, 0), (0, 1, 0)), ((4.0, 5.7, 0), (0, 1, 0)), ((-2.35, 5.6, 0), (0, 1, 0))):
        ship.mark("Interact", p, dn)
    ship.mark("Stand", (0, -5.7, 0), (0, -1, 0))
    empty("Ship_Origin", root, (0, 16.0, -9.2))
    K = lambda *b: collision(ship.count("Collision_Room"), root, *b)
    K(-W, W, Y0, Y1, -.2, 0)
    K(-W, W, Y0, Y1, TOP, TOP + .2)
    K(-W, W, Y0 - .2, Y0 + .44, 0, TOP)
    for s in (-1, 1):
        K(s * W, s * (W + .2), Y0, Y1, 0, TOP)
        K(s * 1.1, s * W, Y1, Y1 + .2, 0, TOP)
    K(-1.1, 1.1, Y1, Y1 + .2, 2.25, TOP)
    K(-7.3, -5.15, 4.08, 4.22, 0, TOP)
    K(-4.05, -3.5, 4.08, 4.22, 0, TOP)
    K(-3.62, -3.48, 4.2, Y1, 0, TOP)
    K(-6.8, -4.6, 5.35, 6.15, 0, .95)
    K(-.5, .5, -2.5, -.3, 0, .95)
    K(1.3, 1.8, -.95, -.25, 0, 1.4)
    K(1.6, 6.5, 6.05, Y1, 0, 2.3)
    K(-3.3, -1.4, 5.9, Y1, 0, 1.15)
    tube_collision(ship, (-1.75, 4.1, 0), (-1.75, 4.1, .7), 1.15, "Nest")
    K(2.45, 3.1, 3.7, 5.0, 0, 1.0)
    K(2.8, 4.1, 3.3, 3.9, 0, 1.0)
    return ship


if __name__ == "__main__":
    which = "ward" if "ward" in OPT else "engine"
    reset()
    extra(which == "ward")
    culture = "long-winter" if which == "ward" else "borrowed-fortune"
    ship = ward() if which == "ward" else engine_room()
    done(ship, culture, 40000)
    st = Stage(bloom=.18)
    if which == "engine":
        bpy.context.scene.world.node_tree.nodes["Background"].inputs[1].default_value = 1
        P = "borrowed-fortune/civilians/pellin_"
        person(P + "resident.glb", "Console", 1.0, (-.35, -2.72, 2.8), 180)
        person(P + "elder.glb", "Sit", 9, (-2.0, 2.08, .0), 62)
        person(P + "townsperson.glb", "Talk", 1.2, (-1.42, -.35, 0), -100)
        for p, e, s in (((-.9, .2, 5.3), 55, .4), ((.9, .2, 5.3), 55, .4), ((-1.4, -.6, 2.4), 22, .25), ((1.4, -.6, 2.4), 22, .25), ((0, -3.0, 4.9), 26, .3), ((-2.0, .0, 1.38), 5, .1), ((-2.6, 2.5, 1.8), 7, .15), ((0, 2.6, 1.6), 16, .3), ((1.9, 2.2, 2.4), 14, .3)):
            st.lamp("POINT", e, (1, .80, .56), p, s)
        for p in ((0, .2, 4.35), (1.05, .2, 3.2), (-1.05, .2, 3.2), (0, .2, 2.0)):
            st.lamp("POINT", 13, (.10, .72, 1), p, .3)
        st.lamp("POINT", 30, (1, .84, .64), (-1.2, 1.9, 2.5), .4)
        st.shoot("62_engine_room", (2.62, -3.05, 4.62), (-1.25, 1.5, 2.35), 15)
        for q in ((0, -2.4, 1.9), (0, .4, 1.5), (-1.3, -1.6, 1.9)):
            st.lamp("POINT", 24, (1, .84, .64), q, .4)
        st.shoot("62_engine_room_below", (.35, -3.2, 1.62), (-1.75, 1.6, 1.05), 17)
        pose("Core_Charge")
        st.shoot("63_engine_core", (-2.1, -2.55, 4.75), (.55, 1.4, 2.9), 17)
        pose("Core_Shutdown")
        st.shoot("t_shut", (2.62, -3.05, 4.62), (-.6, 1.5, 2.9), 15)
    else:
        for s in (-1, 1):
            for y in (-5, -1.7, 1.7, 5):
                st.lamp("AREA", 105, (1, .89, .76), (s * 3.1, y, 2.8), 1.3)
                st.lamp("POINT", 34, (1, .90, .78), (s * 1.9, y, 1.9), .9)
        st.lamp("POINT", 24, (1, .88, .74), (-5.7, 5.3, 2.2), .3)
        person("long-winter/hallin_crew.glb", "Console", 1.0, (.95, -1.55, 0), -90)
        person("common-resolve/civilians/human_elder.glb", "Idle", .5, (3.9, .2, 0), 50)
        person("long-winter/hallin_crew.glb", "Talk", 1.6, (4.05, 1.55, 0), -20)
        person("common-resolve/civilians/human_resident.glb", "Idle", 1.0, (-1.9, -5.7, 0), 15)
        lying("common-resolve/civilians/human_townsperson.glb", (0, -1.4, .93), 0)
        st.shoot("64_medical_bay", (.95, 6.2, 2.35), (.15, -3.2, .75), 15)
        pose(Scanner_Sweep=1.0)
        st.shoot("65_medical_bed", (-2.6, .9, 1.75), (.35, -1.7, .95), 24)
        st.shoot("t_window", (0, -3.2, 1.65), (0, -10, 1.4), 18)
