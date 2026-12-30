"""The Scenic Route: a 262 m passenger liner for 600. run_blender.py liner.py [noexport] [draft] [views=...] [out=...]"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True
from civkit import *
import shapes

CULTURE = "open-horizon"


def promenade(ship, bm, h, sg, z, y0, y1, pitch, wide, tall, skip=(), group=6):
    """Row of large windows between armored ribs, each with a shutter stowed above it. Shutters_Close lowers them."""
    zz = val(z)
    ys = span(y0, y1, pitch, skip)
    for i in range(0, len(ys), group):
        g, some = bmesh.new(), ys[i:i + group]
        mid = some[len(some) // 2]
        p, n = h.side(mid, sg, zz(mid))
        down = -frame_on(p, n).to_3x3().col[1] * (tall + .30)
        for y in some:
            p, n = h.side(y, sg, zz(y))
            m = frame_on(p, n)
            pane(bm, m, wide, tall, CABIN, .30, LIV, .12)
            for x in (-wide / 6, wide / 6):
                box(bm, m @ T((x, 0, .10)), (.14, tall, .16), TRIM, False)
            s = m @ T((0, tall + .30, .17))
            box(g, s, (wide + .5, tall + .1, .10), LIV, False)
            for k in (-.25, .25):
                box(g, s @ T((0, k * tall, .06)), (wide + .1, tall * .16, .08), TRIM if k < 0 else LIV, False)
            for x in (-1, 1):                                            # the shutter runs in these two rails
                box(bm, m @ T((x * (wide / 2 + .36), tall * .55, .13)), (.14, tall * 2.2, .30), LIV, False)
        c = Vector((0, 0, 0))
        ob = part(g, ship.count("Shutter"), ship.root)
        clip(ob, "Shutters_Close", "location", -1, ((0, c), (2.4, c + down)))


def build():
    random.seed(9)
    ship = Ship("the_scenic_route")
    root, H = ship.root, shapes.liner()
    hull, arch = H["hull"], H["arch"]
    sheer = lambda k: (lambda y: hull.cz(y) + k)
    crown = lambda k: (lambda y: arch.cz(y) + k)
    doors = ((-33, -27), (37, 43), (2, 8))                               # port, port, airlock

    # ---- lower hull
    bm = bmesh.new()
    hull.mesh(bm, lambda y, x, z: LIV if y is None or z > -.80 else GREY, seams=[-104, -84, -64, -44, -24, -4, 16, 36, 56, 76, 96, 114], gap=.16)
    skin = part(bm, "Hull", root)
    f = bmesh.new()
    cuts = []
    for sg in (1, -1):
        cuts += ship.airlock(hull, sg, 5, -1.15, f)
    carve(skin, cuts)
    for sg in (1, -1):
        promenade(ship, f, hull, sg, lambda y: hull.cz(y) + 3.2 - max(0, (abs(y) - 60) / 60), -78, 82, 4.7, 3.3, 1.75)
        windows(f, hull, sg, sheer(-.3), span(-92, 96, 2.9, doors), .75, 1.05, .8)
        windows(f, hull, sg, sheer(-3.0), span(-80, 84, 2.9, doors), .75, 1.05, .75)
        for y0, y1, n in ((-127, 3.7, 23), (6.3, 124, 20)):              # broken at the airlock
            stripe(f, hull, sg, y0, y1, lambda y: hull.cz(y) + 1.0 * min(1, (131 - abs(y)) / 40), lambda y: hull.cz(y) + 1.55 * min(1, (131 - abs(y)) / 40), TRIM, .08, n)
        for y in (-30, 40):
            ship.port_tunnel(f, hull, sg, y, 0, 1.5, 1.5)
        for i in range(8):
            ship.boat(f, hull, sg, -62 + 17.2 * i, hull.cz(-62 + 17.2 * i) - 6.6, 11.5, 2.1, TRIM, 10)
        for y in span(-90, -72, 9) + span(88, 97, 9):
            p, n = hull.side(y, sg, hull.cz(y) - 3.4)
            hatch(f, frame_on(p, n), 1.2, 2, GREY)
        for y in (72, 81):                                               # radiators, low on the quarter
            p, n = hull.side(y, sg, hull.cz(y) - 6.4)
            radiator(f, frame_on(p, n), 6.0, 4.4, 7, .9)
    for sg in (1, -1):                                                   # First Look, the lounge in the bow
        for y in (-112.5, -108, -103.5):
            p, n = hull.side(y, sg, hull.cz(y) + 2.2)
            picture_window(f, frame_on(p, n), 3.4, 1.7, 1, CABIN, .2, LIV)
    picture_window(f, frame_on((0, 131.05, 12.3), (0, 1, 0)), 4.6, 2.3, 3, CABIN, .15, LIV)      # Last Look, in the stern
    for i in range(7):                                                   # skylights of the garden court
        y = -30 + 13.5 * i
        for x in (-6.6, 0, 6.6):
            p, n = hull.top(y, x)
            picture_window(f, frame_on(p, n, (0, 1, 0)), 4.6, 9.2, 3, CABIN, 0, LIV)
    for sg in (1, -1):
        for y in span(-44, 72, 14.5):                                    # low lamps along the court
            p, n = hull.top(y, sg * 11)
            turned(f, p, p + n * .8, ((0, .22), (.5, .22), (.55, .35), (1, .1)), CABIN, 8)
    part(f, "Hull_Fittings", root)

    # ---- promenade bridge
    bm = bmesh.new()
    arch.mesh(bm, lambda y, x, z: LIV if y is None or z > -.86 else GREY, seams=[-82, -62, -42, -22, -2, 18, 38, 58, 78, 98, 112], gap=.16)
    part(bm, "Promenade", root)
    f = bmesh.new()
    for sg in (1, -1):
        promenade(ship, f, arch, sg, crown(.2), -46, 78, 4.7, 3.3, 1.75)
        stripe(f, arch, sg, -96, 122, lambda y: arch.cz(y) - arch.dn(y) * .58, lambda y: arch.cz(y) - arch.dn(y) * .43, TRIM, .08, 40)
        windows(f, arch, sg, crown(.2), span(-70, -52, 2.2) + span(84, 104, 2.2), .75, 1.05, .85)
    for x in (-5.4, -3.6, -1.8, 0, 1.8, 3.6, 5.4):                       # the bridge looks out over the bow
        p, n = arch.top(-76.5 + abs(x) * .12, x)
        pane(f, frame_on(p, n), 1.35, 1.9, CABIN, .18, DARK, .16)
    deckplate(f, arch, -74.6, -72.6, -6.3, 6.3, TRIM, .55, 2, 6)
    for y in span(-34, 62, 16):                                          # ribbed skylights along the crown
        p, n = arch.top(y, 0)
        picture_window(f, frame_on(p, n, (0, 1, 0)), 5.0, 9.4, 3, CABIN, 0, LIV)
    for y in span(-40, 70, 5.5):                                         # down-lights over the court
        p, n = arch.top(y, 0, -1)
        pane(f, frame_on(p, n, (0, 1, 0)), 1.0, 2.4, CABIN, .2, GREY, .08)
    p, _ = arch.top(-58, 0)
    turned(f, p - Vector((0, 0, .5)), p + Vector((0, 0, 1.0)), ((0, 2.4), (.5, 2.2), (1, 1.2)), LIV, 24)
    mast(f, p + Vector((0, 2.5, .3)), 6.5, .13)
    part(f, "Promenade_Fittings", root)

    # ---- raked lift towers join the two and carry the drive spindle
    f = bmesh.new()
    for y, d in ((-46, 7), (62, -7)):
        z0, z1 = hull.top(y, 0)[0].z - 1, arch.top(y + d, 0, -1)[0].z + 1.2
        loops = []
        for u in np.linspace(0, 1, 7):
            w, l = 1.9 + 2.6 * (2 * u - 1) ** 4, 5.0 + 5.0 * (2 * u - 1) ** 4
            c = Vector((0, y + d * u, z0 + (z1 - z0) * u))
            loops.append([c + Vector((w * math.copysign(abs(math.cos(a)) ** .8, math.cos(a)), l * math.sin(a), 0)) for a in np.arange(20) * 2 * math.pi / 20])
        loft(f, loops, lambda i, k: LIV)
        for i in range(5):
            zz, u = z0 + 4.2 + i * 3.1, (4.2 + i * 3.1) / (z1 - z0)
            for s in (-1, 1):
                pane(f, frame_on((s * (1.92 + 2.6 * (2 * u - 1) ** 4), y + d * u, zz), (s, 0, 0)), 1.5, 1.4, CABIN, .18, TRIM, .12)
    c = Vector((0, 8, 17))
    turned(f, (0, -42, 16.4), (0, 58, 17.6), ((0, .8), (.04, 1.3), (.25, 1.5), (.5, 1.8), (.75, 1.5), (.96, 1.3), (1, .8)), GREY, 16)
    for y, r in ((-28, 4.6), (-10, 6.6), (8, 7.6), (26, 6.6), (44, 4.6)):
        z = 17 + (y - 8) * .012
        ship.coil(f, (0, y, z), r, r, 2, 2.6, 1.5, 5, 28, LIV)
        ring_collision(ship, (0, y, z), r, r, 2.6, 2.4, 6)
        for a in range(3):
            d = Vector((math.cos(rad(90 + 120 * a)), 0, math.sin(rad(90 + 120 * a))))
            beam(f, Vector((0, y, z)) + d * 1.2, Vector((0, y, z)) + d * r, .35, 1.3, METAL)
        hoopring(f, (0, y, z), 1.7, 1.7, 2, ((-1.4, -.3), (-1.2, .3), (1.2, .3), (1.4, -.3)), TRIM, 16)
    part(f, "Lift_Towers", root)

    # ---- engines in fairings on the quarters
    f = bmesh.new()
    for sg in (1, -1):
        pod = Hull(80, 121, [(80, .6), (90, 3.2), (105, 4.6), (121, 4.2)], [(80, .6), (90, 3), (105, 4.5), (121, 4.2)], [(80, .6), (90, 3), (105, 4.5), (121, 4.2)],
                   cz=[(80, 1.5), (105, 3.0), (121, 3.6)], cx=[(80, sg * 12.2), (121, sg * 12.8)], n=2.3, ny=18, na=24)
        pod.mesh(f, LIV, seams=(101, 111))
        stripe(f, pod, sg, 88, 119, lambda y: pod.cz(y) - .3, lambda y: pod.cz(y) + .3, TRIM, .08, 10)
        ship.engine(f, (sg * 12.8, 131, 3.6), 4.3, 12)
        slab(f, T((sg * 7.5, 112, 4.5)), (8, 14, 3.0), LIV, .8)
        pod.collide(ship, (80, 100, 121), "Engine")
        tube_collision(ship, (sg * 12.8, 119, 3.6), (sg * 12.8, 131, 3.6), 4.3)
    part(f, "Engines", root)
    f = bmesh.new()
    for y, way in ((-119, -1), (100, 1)):
        for sg in (1, -1):
            if way < 0:
                p, n = hull.side(y, sg, hull.cz(y))
                ship.thruster(f, p, n, [n, n * .4 + Vector((0, 0, 1)), n * .4 - Vector((0, 0, 1)), n * .5 + Vector((0, -1, 0))], 1.2)
            else:
                p, n = Vector((sg * 17.2, 104, 3.0)), Vector((sg, 0, 0))
                ship.thruster(f, p, n, [n, n * .4 + Vector((0, 0, 1)), n * .4 - Vector((0, 0, 1)), n * .5 + Vector((0, 1, 0))], 1.2)
        p, n = hull.top(y, 0, -1)
        ship.thruster(f, p, n, [n], 1.2)
    p, n = hull.top(-117, 0)
    ship.thruster(f, p, n, [n], 1.2)
    p, n = arch.top(108, 0)
    ship.thruster(f, p, n, [n], 1.2)
    ship.running(f, [hull.side(-20, 1, -1.4)[0] + Vector((.25, 0, 1.6))], [hull.side(-20, -1, -1.4)[0] + Vector((-.25, 0, 1.6))], [(0, 131.0, 14.4)])
    part(f, "Thrusters_And_Lights", root)
    ship.emblem([hull.side(-92, 1, hull.cz(-92) + 3.0), hull.side(-92, -1, hull.cz(-92) + 3.0)], 1.9)
    g = bmesh.new()                                                      # idle: the welcome beacon on the bridge roof
    slab(g, Matrix(), (3.4, .4, .7), TRIM, .12)
    o = part(g, "Beacon_Bar", root, p := arch.top(-58, 0)[0] + Vector((0, 0, 1.4)))
    clip(o, "Idle", "rotation_euler", 2, ((0, 0), (8, 2 * math.pi)), "LINEAR")

    hull.collide(ship, (-131, -105, -70, -35, 0, 40, 80, 131))
    arch.collide(ship, (-101, -85, -65, -45, -20, 10, 40, 65, 90, 126), "Promenade")
    for y, d in ((-46, 7), (62, -7)):
        beam_collision(ship, (0, y, 5), (0, y + d, 29), 8.5, 4.5, "Tower")
    tube_collision(ship, (0, -42, 16.4), (0, 58, 17.6), 1.8, "Spindle")
    n = 1
    for sg in (1, -1):
        for y in (-30, 40):
            x = abs(hull.side(y, sg, 0)[0].x) + 1.5 + shapes.FERRY_PORT
            ship.dock(n, (sg * x, y, 0), (sg * (x + 26), y, 0), (sg * (x + 60), y, 0), size=(9, 24, 8))
            n += 1
    ship.cloud = hull.cloud(3) + arch.cloud(3) + [Vector((s * 12.8, y, z)) for s in (-1, 1) for y in range(84, 132, 4) for z in (-1, 8)] + \
        [Vector((0, y, z)) for y in range(-60, 90, 3) for z in range(8, 30, 3)]
    return ship


if __name__ == "__main__":
    reset()
    ship = build()
    done(ship, CULTURE, 60000)
    if "noexport" not in OPT:
        s = shield("effects/the_scenic_route_shield", ship.cloud, CULTURE)
        export("effects/the_scenic_route_shield", s)
        for o in s.children:
            o.hide_render = True
    pose("Drive_Ignite", "FTL_Charge")
    st = Stage()
    st.space_light()
    for y in range(-36, 66, 17):                                         # the court is lit from both sides
        st.lamp("POINT", 2600, (1, .74, .46), (9, y, 11), 2)
        st.lamp("POINT", 2600, (1, .74, .46), (-9, y, 11), 2)
    st.shoot("2_liner", (150, -228, 88), (2, -14, 8), 42)
    st.shoot("t_front", (62, -96, 30), (4, -10, 8), 40)
    st.shoot("t_rear", (120, 215, 60), (0, 60, 10), 42)
