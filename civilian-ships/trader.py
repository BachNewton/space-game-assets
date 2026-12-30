"""Kitchen Table: a 38 m family trader, home and shop in one hull. run_blender.py trader.py [noexport] [draft] ..."""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True
from civkit import *
import shapes

CULTURE = "borrowed-fortune"
SHOP = (-9.6, -2.4, -3.5, -.75)                                          # the shop opening: y from, y to, floor, head


def goods(bm, x0, x1, y0, y1, z):
    """Shelves and stock for the shop hold."""
    for y in (y0, (y0 + y1) / 2, y1):
        box(bm, T(((x0 + x1) / 2, y, z + 1.05)), (x1 - x0, .06, 2.1), METAL)
    for h in (.35, 1.0, 1.65):
        box(bm, T(((x0 + x1) / 2, (y0 + y1) / 2, z + h)), (x1 - x0, y1 - y0, .05), GREY)
        y = y0 + .3
        while y < y1 - .3:
            w, t = random.uniform(.25, .55), random.uniform(.22, .48)
            kind, mat = random.random(), random.choice((LIV, TRIM, GREY, METAL, TRIM))
            at = T(((x0 + x1) / 2, y + w / 2, z + h + .03 + t / 2))
            if kind < .65:
                slab(bm, at, ((x1 - x0) * .7, w * .9, t), mat, .04)
            else:
                turned(bm, at @ Vector((0, 0, -t / 2)), at @ Vector((0, 0, t / 2)), ((0, w * .4), (.8, w * .42), (1, w * .25)), mat, 10)
            y += w + .08


def build(old=False):
    """old=True leaves out what the derelict has lost and skips the export extras."""
    random.seed(33)
    ship = Ship("kitchen_table")
    root, H = ship.root, shapes.trader()
    hull = H["hull"]
    ship.hull = hull
    bm = bmesh.new()

    def paint(y, x, z):
        if y is None or z < -.72:
            return GREY
        return TRIM if y < -16.4 or 2.6 < y < 3.7 else LIV
    hull.mesh(bm, paint, seams=(-13, -6.2, -1.0, 5, 9.2), gap=.07, extra=(-16.4, 2.6, 3.7))
    skin = part(bm, "Hull", root)
    f = bmesh.new()
    cuts = ship.airlock(hull, -1, -9.0, -1.05, f, (2.0, 1.7))
    y0, y1, z0, z1 = SHOP
    c = bmesh.new()                                                      # the hold behind the shop front is a real room
    block(c, -1.4, 4.6, y0 - .8, y1 + .8, z0, z1 + .15, GREY)
    d = bmesh.new()
    block(d, 4.2, 9, y0, y1, z0 + .001, z1, TRIM)
    carve(skin, [*cuts, c, d])
    ship.holes.append((hull, 1, y0 - .8, y1 + .8, -1.4, z0, z1 + .15))

    # ---- shop front: the flank folds down into a counter and ramp
    g = bmesh.new()
    pts = [hull.side((y0 + y1) / 2, 1, z)[0].x for z in np.linspace(z0 + .02, z1 - .02, 6)]
    zs = np.linspace(z0 + .02, z1 - .02, 6)
    hinge = Vector((pts[0], (y0 + y1) / 2, z0))
    half = (y1 - y0) / 2 - .04
    loops = [[Vector((x - hinge.x + dx, s * half, z - z0)) for z, x in zip(zs, pts)] for dx in (.03, -.16) for s in (-1, 1)]
    for a, b, mat, flip in ((loops[0], loops[1], LIV, False), (loops[2], loops[3], GREY, True), (loops[0], loops[2], TRIM, True), (loops[1], loops[3], TRIM, False)):
        va, vb = [g.verts.new(p) for p in a], [g.verts.new(p) for p in b]
        for i in range(5):
            q = (va[i], vb[i], vb[i + 1], va[i + 1])
            g.faces.new(q[::-1] if flip else q).material_index = mat
    for i in (0, 5):
        q = [g.verts.new(l[i]) for l in (loops[0], loops[1], loops[3], loops[2])]
        g.faces.new(q if i == 0 else q[::-1]).material_index = TRIM
    for yy in span(-half + .5, half - .5, 1.25):                         # grip strips on the inside, stiffeners outside
        for k in range(5):
            p, q = Vector((pts[k] - hinge.x - .18, yy, zs[k] - z0)), Vector((pts[k + 1] - hinge.x - .18, yy, zs[k + 1] - z0))
            beam(g, p, q, .07, .05, METAL)
        beam(g, Vector((pts[1] - hinge.x + .05, yy, zs[1] - z0)), Vector((pts[4] - hinge.x + .05, yy, zs[4] - z0)), .16, .08, TRIM)
    o = part(g, "Shop_Front", root, hinge)
    clip(o, "ShopFront_Open", "rotation_euler", 1, ((0, 0), (2.5, rad(97))))
    collision("Collision_Shop_Front", o, -.08, .35, -half, half, 0, z1 - z0)
    ship.mark("ShopFront_01", (hinge.x, hinge.y, z0 + 1.2), (1, 0, 0))
    for yy in (y0 + .25, y1 - .25):
        rod(f, (4.4, yy, z0 + .1), (4.4, yy, z1), .06, METAL)
    goods(f, -1.3, -.75, y0 - .4, y1 + .4, z0)
    goods(f, 1.0, 1.55, y1 - .1, y1 + .7, z0)
    slab(f, T((2.6, y0 + 1.6, z0 + .5)), (.7, 2.6, 1.0), TRIM, .06, METAL)      # sales counter
    slab(f, T((2.6, y0 + .8, z0 + 1.12)), (.3, .5, .28), GREY, .05)              # scales and a till
    turned(f, (2.6, y0 + 2.2, z0 + 1.0), (2.6, y0 + 2.2, z0 + 1.2), ((0, .2), (.5, .06), (.7, .24), (1, .26)), METAL, 12)
    for x, yy, s in ((3.4, y1 - .6, .9), (2.4, y1 - .5, .8), (3.3, y1 - .7, .7)):
        slab(f, T((x, yy, z0 + s / 2 + (.9 if s == .7 else 0))), (s, s, s), LIV if s == .8 else METAL, .07)
    for yy in span(y0 + .4, y1 - .4, 1.6):
        box(f, T((1.8, yy, z1 + .09)), (3.6, .18, .08), CABIN)
    for i in range(24):                                                  # checked mat at the door
        box(f, T((3.75 + .22 * (i % 2), y0 + 3.0 + .22 * (i // 2), z0 + .02)), (.22, .22, .03), TRIM if (i + i // 2) % 2 else DARK)

    # ---- windows. Home is the upper deck
    for sg in (1, -1):
        for y, w in ((-14.6, .62), (-12.0, .62), (-10.6, .62), (-3.4, .62), (-1.9, .62), (6.3, .5), (7.8, .5)):
            if sg < 0 and -5 < y < 1:
                continue
            p, n = hull.side(y, sg, 2.1)
            pane(f, frame_on(p, n), w, .8, CABIN, .13, TRIM if sg < 0 and y == -12 else DARK, .07)
    p, n = hull.side(-2.6, -1, 1.75)                                     # the kitchen window, over the table
    picture_window(f, frame_on(p, n), 3.3, 1.35, 2, CABIN, .22, TRIM)
    pane(f, frame_on(*hull.side(.9, -1, 2.0)), .62, .8, CABIN, .13, DARK, .07)
    wheelhouse(f, 0, -15.9, -7.0, 3.6, 7.0, 3.1, 2.6, .7, LIV, .55, .36, .88, (3, 1, 3), .3, TRIM, CABIN, .7)
    slab(f, T((0, -6.4, 4.7)), (4.2, 1.8, 1.2), GREY, .25)

    # ---- roof: tank, lashed crates, aerials
    capsule(f, (-1.9, -4.6, 5.6), (-1.9, .8, 5.6), .95, METAL, 14)
    for y in (-3.6, -.2):
        hoopring(f, (-1.9, y, 5.6), .95, .95, 2, ((-.1, -.02), (-.1, .06), (.1, .06), (.1, -.02)), TRIM, 14)
        slab(f, T((-1.9, y, 4.9)), (1.5, .3, .9), DARK, .05)
    for x, y, s, mat in ((1.2, -4.2, (1.7, 1.6, 1.1), TRIM), (1.5, -2.2, (1.4, 1.9, .9), GREY), (1.3, .2, (1.8, 2.0, 1.2), LIV)):
        slab(f, T((x, y, 4.65 + s[2] / 2)), s, mat, .08)
        for k in (-.3, .3):
            box(f, T((x, y + k * s[1], 4.68 + s[2] / 2)), (s[0] + .06, .09, s[2] + .06), DARK)
    for x in (.2, 2.4):
        rail(f, [(x, -5.2, 4.7), (x, 1.5, 4.55)], (0, 0, 1), METAL, .5, .035, 1.7)
    mast(f, (1.9, -9.0, 7.4), 3.2, .07)
    mast(f, (2.2, -8.4, 7.3), 2.0, .05)
    rod(f, (-1.7, -8.6, 7.2), (-1.7, -8.6, 7.8), .09, METAL)
    dish(f, (-1.7, -8.6, 7.7), (-.6, -.5, .8), .8)
    # ---- repairs: plates of three colors, none quite the same shape
    for sg, a, b, u, v, mat in ((1, 0.2, 2.2, -2.6, -.6, GREY), (1, -15.6, -13.6, -1.6, .8, METAL), (-1, -5.7, -3.6, -3.0, -.4, TRIM), (-1, 5.6, 7.4, -2.2, -.2, GREY),
                                (-1, -14.8, -12.0, -3.4, -1.7, METAL), (1, 6.0, 8.2, -.6, 1.2, TRIM), (-1, -2.6, -.4, -3.2, -1.5, LIV)):
        stripe(f, hull, sg, a, b, u, v, mat, .05, 4, 2)
        for y in np.linspace(a + .15, b - .15, 5):
            for z in (u + .13, v - .13):
                p, n = hull.side(y, sg, z)
                box(f, frame_on(p + n * .07, n), (.09, .09, .05), DARK, False)
    for sg in (1, -1):                                                   # a painted line, gone over by hand more than once
        stripe(f, hull, sg, -16.2, 2.4, [(-16.2, .92), (-12, .98), (-7, .90), (-2, .97), (2.4, .93)], [(-16.2, 1.16), (-11, 1.18), (-6, 1.12), (2.4, 1.17)], TRIM, .02, 16)
        ship.port_tunnel(f, hull, sg, 1.0 if sg > 0 else 3.2, 0, .75, 1.35)
        ship.boat(f, hull, sg, 7.0, .1, 3.6, .95, GREY if sg > 0 else TRIM, 12)
        p, n = hull.side(-15.3, sg, -1.6 if sg < 0 else -2.6)
        hatch(f, frame_on(p, n), .8, 1.2, GREY)
    for x in (-1.7, 1.7):
        turned(f, (x, -18.0, -.9), (x, -18.75, -.9), ((0, .42), (.6, .56), (1, .5)), METAL, 14, LAMP)
    for i in range(3):                                                   # tow eye and bumpers on the nose
        slab(f, T((-1.6 + 1.6 * i, -18.45, -2.0)), (1.1, .5, .5), DARK, .12)
    turned(f, (0, -18.3, .35), (0, -18.7, .35), ((0, .62), (.5, .62), (1, .3)), GREY, 16, METAL)
    part(f, "Fittings", root)

    # ---- the ring that carries her, and the engine in its middle
    f = bmesh.new()
    ry, rr = shapes.RING
    ship.coil(f, (0, ry, 0), rr, rr, 2, 2.9, 1.7, 8, 48, GREY, LIV)
    ring_collision(ship, (0, ry, 0), rr, rr, 2.9, 2.0, 10)
    for a in range(4):
        d = Vector((math.cos(rad(45 + 90 * a)), 0, math.sin(rad(45 + 90 * a))))
        p, q = Vector((0, 5.8, 0)) + d * 3.6, Vector((0, ry, 0)) + d * (rr - .5)
        m, l = axis_frame(p, q, (0, 1, 0))
        loft(f, [[m @ Vector((sx * w, u * l, sz * h)) for sx, sz in ((-.6, -1), (.6, -1), (1, -.6), (1, .6), (.6, 1), (-.6, 1), (-1, .6), (-1, -.6))]
                 for u, w, h in ((-.5, .42, 1.7), (-.2, .3, 1.0), (.25, .28, .9), (.5, .42, 1.3))], lambda i, k: TRIM if a == 2 else LIV)
        n = Vector((-d.z, 0, d.x))
        pipe(f, [p + n * .55 + Vector((0, .3, 0)), q + n * .5 + Vector((0, .3, 0)) - d * .5], .09, METAL)
        beam_collision(ship, p, q, 1.6, 2.4)
    slab(f, T((0, 12.4, 0)), (6.2, 1.6, 5.4), GREY, .5)
    ship.engine(f, (0, 19.4, 0), 2.7, 6.8)
    tube_collision(ship, (0, 12, 0), (0, 19.4, 0), 2.7)
    for a in range(5):                                                   # cooling fins round the tail
        for s in (1, -1):
            p, n = hull.top(10.8, (a - 2) * .95, s)
            slab(f, frame_on(p, n, (0, 1, 0)) @ T((0, 0, .3)), (.16, 2.6, .8), HEAT if a % 2 else METAL, .05)
    part(f, "Drive", root)

    # ---- landing legs
    for i, (sx, y) in enumerate(((1, -13.2), (-1, -13.2), (1, 4.6), (-1, 4.6))):
        g = bmesh.new()
        rod(g, (0, -.5, 0), (0, .5, 0), .34, DARK, 12)
        beam(g, (0, 0, 0), (-sx * 2.7, 0, -.12), .52, .42, METAL, (0, 0, 1))
        rod(g, (-sx * .5, 0, -.35), (-sx * 2.2, 0, -.38), .11, TRIM, 8)
        turned(g, (-sx * 2.6, 0, -.1), (-sx * 3.0, 0, -.13), ((0, .3), (.4, .72), (1, .68)), GREY, 14)
        o = part(g, f"Leg_{i + 1:02d}", root, (sx * 3.5, y, -4.72))
        clip(o, "Gear_Deploy", "rotation_euler", 1, ((0, 0), (1.8, -sx * rad(100))))
        beam_collision(ship, (0, 0, 0), (-sx * 2.9, 0, -.1), .9, .8, "Leg", o)
    f = bmesh.new()
    for sg in (1, -1):
        for y, z, way in ((-16.2, .1, -1), (10.6, .9, 1)):
            p, n = hull.side(y, sg, z)
            ship.thruster(f, p, n, [n, n * .6 + Vector((0, 0, 1)), n * .6 - Vector((0, 0, 1)), n * .7 + Vector((0, way, 0))], .55)
    for y, sg, x in ((-16.6, 1, 0), (-15.0, -1, 0), (11.6, 1, 0), (9.6, -1, 0)):
        p, n = hull.top(y, x, sg)
        ship.thruster(f, p, n, [n], .5)
    ship.running(f, [(rr + 1.15, ry, 0)], [(-rr - 1.15, ry, 0)], [(0, ry + 1.45, rr)])
    ship.gun(f, (0, -11.8, 7.6), (0, 0, 1), (0, -1, .4), .55)
    part(f, "Thrusters_And_Lights", root)
    ship.emblem([hull.side(-15.2, -1, .3), hull.side(-11.2, 1, .2)], .62)
    g = bmesh.new()                                                      # idle: the little roof fan that never quite stops
    turned(g, (0, 0, -.35), (0, 0, 0), ((0, .5), (1, .42)), DARK, 14)
    for a in range(5):
        box(g, R(72 * a, "Z") @ T((.32, 0, .06)) @ R(24, "X"), (.5, .2, .03), METAL)
    rod(g, (0, 0, -.1), (0, 0, .14), .09, TRIM, 8)
    o = part(g, "Roof_Fan", root, (0, 3.1, 5.0))
    clip(o, "Idle", "rotation_euler", 2, ((0, 0), (3, 2 * math.pi)), "LINEAR")
    hull.collide(ship, (-18.4, -14, -4, 4, 12.5))
    collision(ship.count("Collision_Works"), root, -3.2, 3.2, -15.9, -5.5, 3.6, 7.8)
    collision(ship.count("Collision_Works"), root, -2.9, 2.5, -5.4, 1.7, 4.2, 6.6)
    ship.mark("EngineRoom_01", (0, 6.0, -3.2), (0, -1, 0))               # floor centre of the engine room in this hull
    return ship


if __name__ == "__main__":
    reset()
    ship = build()
    done(ship, CULTURE, 35000)
    pose("Drive_Ignite", "FTL_Charge")
    st = Stage()
    st.space_light()
    st.shoot("4_trader", (27, -49, 16), (.2, -1.2, .4), 43)
    st.shoot("t_star", (-22, -30, 9), (0, -1, 0), 42)
    st.shoot("t_rear", (20, 34, 13), (0, 1, 0), 42)
    pose("ShopFront_Open", "Gear_Deploy")
    st.lamp("POINT", 120, (1, .8, .55), (2.5, -6, -1.0), .3)
    st.shoot("t_shop", (15, -14, -.5), (3, -6, -1.8), 38)
