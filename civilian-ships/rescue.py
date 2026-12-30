"""Nearest Hand: a 114 m rescue and hospital ship. run_blender.py rescue.py [noexport] [draft] ..."""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True
from civkit import *
import shapes

CULTURE = "long-winter"


def build():
    random.seed(12)
    ship = Ship("nearest_hand")
    root, H = ship.root, shapes.rescue()
    deck = H["deck"]
    # ---- the two hulls
    for sg, pod in ((1, H["port"]), (-1, H["star"])):
        side = "Port" if sg > 0 else "Starboard"
        bm = bmesh.new()

        def paint(y, x, z):
            if y is None or -46 < y < -37 or 8 < y < 11 or 14 < y < 17:
                return TRIM
            return GREY if z < -.80 else LIV
        pod.mesh(bm, paint, seams=(-30, -15, 2, 24, 38, 46), gap=.13, extra=(-46, -37, 8, 11, 14, 17))
        skin = part(bm, f"Hull_{side}", root)
        f = bmesh.new()
        carve(skin, ship.airlock(pod, sg, -20, -1.1, f) + ship.airlock(pod, -sg, -12, -1.1, f))
        windows(f, pod, sg, 3.6, span(-34, 22, 2.3, ((-32, -28), (-16, -14), (.6, 3.4), (7, 18))), .7, 1.0, .85)
        windows(f, pod, sg, .6, span(-34, 22, 2.3, ((-32, -28), (-22, -18), (-16, -14), (-6.5, 3.4), (7, 18))), .7, 1.0, .85)
        windows(f, pod, -sg, 3.4, span(-28, 22, 2.8, ((-31, -28), (-16, -14), (.6, 3.4), (7, 18))), .7, 1.0, .8)
        ship.port_tunnel(f, pod, sg, -3, 0, 1.6, 1.5)
        for y in (-26, 20.5):
            ship.boat(f, pod, sg, y, -4.3, 9.6, 1.95)
        for y in (-23, -7, 5):                                          # lamps that light the way through
            p, n = pod.side(y, -sg, 0)
            m = frame_on(p, n)
            slab(f, m, (5.4, .8, .5), DARK, .1)
            box(f, m @ T((0, 0, .26)), (5.0, .4, .04), LAMP)
        for y in span(-24, 20, 11):                                      # grab line for swimmers, the whole length of the way through
            pts = [pod.side(yy, -sg, -2.6)[0] for yy in (y - 5.5, y, y + 5.5)]
            rail(f, pts, (-sg, 0, -.3), TRIM, .35, .05, 2.75)
        for y, z in ((-34, -4.5), (-6, -5.5), (30, 0)):
            p, n = pod.side(y, sg if y < 0 else -sg, z)
            hatch(f, frame_on(p, n), 1.2, 2.0, GREY)
        for y in (-22, -13):                                             # radiators on the shoulders
            p, n = pod.top(y, 0)
            radiator(f, frame_on(p, n, (0, 1, 0)), 5.2, 7.2, 6, 1.0)
        c = Vector((sg * 18.5, 0, 0))
        for y in (28.5, 41.5):                                           # field coils
            ship.coil(f, c + Vector((0, y, 0)), 7.9, 9.0 if y < 40 else 8.2, 2.6, 3.8, 2.2, 8, 40, GREY, LIV)
            ring_collision(ship, c + Vector((0, y, 0)), 7.9, 9.0 if y < 40 else 8.2, 3.8, 2.6, 8, 2.6)
            for a in range(4):
                d = Vector((math.cos(rad(45 + 90 * a)), 0, math.sin(rad(45 + 90 * a))))
                beam(f, c + d * 5 + Vector((0, y, 0)), c + d * 8.6 + Vector((0, y, 0)), 1.4, 2.4, GREY)
        ship.engine(f, (sg * 18.5, 57, 0), 5.0, 11)
        tube_collision(ship, (sg * 18.5, 47, 0), (sg * 18.5, 57, 0), 5.0)
        # nose: sensor band and a searchlight
        p, n = pod.top(-50, 0)
        turned(f, p - n * .3, p + n * .9, ((0, .9), (.6, .8), (1, .4)), GREY, 14)
        p, n = pod.side(-47.5, -sg, pod.cz(-47.5) + .5)
        d = Vector((-sg * .25, -1, 0)).normalized()
        q = p + n * .9
        turned(f, q - d * 1.1, q + d * .9, ((0, .4), (.5, .95), (1, .9)), METAL, 16, LAMP)
        part(f, f"Fittings_{side}", root)
        # pylon up to the hospital deck
        f = bmesh.new()
        loops = []
        for u, l, w in ((0, 17, 4.6), (.3, 14.5, 3.5), (.7, 14.5, 3.5), (1, 18, 5)):
            loops.append([Vector((sg * (18.5 - 1.2 * u) + w * math.copysign(abs(math.cos(a)) ** .7, math.cos(a)), 7 + l * math.copysign(abs(math.sin(a)) ** .9, math.sin(a)), 5.4 + 5.4 * u))
                          for a in (np.arange(24) + .5) * math.pi / 12])
        loft(f, loops, lambda i, k: LIV)
        part(f, f"Pylon_{side}", root)
        beam_collision(ship, (sg * 18, 7, 4), (sg * 18, 7, 11), 7.5, 30)
        pod.collide(ship, (-57, -44, -30, 0, 25, 50))

    # ---- hospital deck
    bm = bmesh.new()
    deck.mesh(bm, lambda y, x, z: LIV if y is None or z > -.55 else GREY, seams=(-14, 0, 13, 26), gap=.13)
    part(bm, "Hospital_Deck", root)
    f = bmesh.new()
    for x in (-5.4, -1.8, 1.8, 5.4):                                     # the ward looks forward over the bows
        picture_window(f, frame_on((x, -24.0, 10.7), (0, -1, 0)), 2.7, 1.45, 1, CABIN, .18, TRIM)
    for sg in (1, -1):
        windows(f, deck, sg, 11.9, span(-12, 28, 2.4, ((-1.2, 1.2), (12, 14.2), (25, 27))), .9, 1.1, .9)
        a = lambda y, k: sg * ((y + 15) * .62 + k)                       # broad chevrons that point the way she is going
        for y0, k in ((-13, .6), (-3.5, -4.6)):
            deckplate(f, deck, y0, y0 + 24, lambda y: a(y, k), lambda y: a(y, k + 4.2), TRIM, .07, 16, 3)
        for x in (5, 11.5):
            p, n = deck.top(26.5, sg * x)
            radiator(f, frame_on(p, n, (0, 1, 0)), 5.4, 8, 6, 1.0)
        p, n = deck.top(-19, sg * 9.5)                                   # lamps on the brow
        slab(f, frame_on(p, n) @ T((0, 0, .2)), (5.4, 1.0, .9), DARK, .15)
        box(f, frame_on(p, n) @ T((0, 0, .66)), (5.0, .6, .05), LAMP)
    z = deck.top(0)[0].z
    slab(f, T((0, 4, z - .3)), (17, 22, 2.2), LIV, .9)
    wheelhouse(f, 0, -7.5, 9, z + .2, z + 4.6, 7.4, 6.4, 1.6, LIV, 1.0, .34, .86, (5, 1, 4), .3, TRIM)
    top = z + 5.4                                                        # beacon tower
    turned(f, (0, 13.5, z - .5), (0, 13.5, z + 12.5), ((0, 4.2), (.16, 2.6), (.5, 1.7), (.93, 1.5), (1, 2.6)), LIV, 20)
    for i in range(3):
        hoopring(f, (0, 0, 0), 1.72, 1.72, 2, ((-.4, -.1), (-.4, .1), (.4, .1), (.4, -.1)), TRIM, 20, T((0, 13.5, z + 6.4 + i * 1.7)) @ R(90, "X"))
    turned(f, (0, 13.5, z + 16.4), (0, 13.5, z + 17.8), ((0, 2.9), (.3, 2.9), (1, .8)), TRIM, 20)
    for a in range(6):
        d = R(60 * a + 30, "Z") @ Vector((2.4, 0, 0))
        rod(f, Vector((0, 13.5, z + 12.3)) + d, Vector((0, 13.5, z + 16.6)) + d, .14, METAL, 6)
    mast(f, (0, 13.5, z + 17.6), 5, .12)
    dish(f, (4.6, 6.5, z + 6.4), (.4, -.3, 1), 1.8)
    rod(f, (4.6, 6.5, z + 4.8), (4.6, 6.5, z + 6.6), .3, METAL)
    # underside: reception, lamps, cradle rails
    under = deck.top(4, 0, -1)[0].z
    slab(f, T((0, 6, under + .2)), (11, 26, 2.0), GREY, .7)
    for x in (-4.4, 4.4):
        box(f, T((x, 6, under - .82)), (.5, 22, .06), LAMP)
    for y in span(-3, 15, 6):
        box(f, T((0, y, under - .82)), (3.6, .7, .06), CABIN)
    part(f, "Hospital_Fittings", root)
    g = bmesh.new()                                                      # idle: the beacon that everybody looks for
    for s in (-1, 1):
        turned(g, (0, s * .3, 0), (0, s * 1.75, 0), ((0, .5), (.6, 1.5), (1, 1.45)), METAL, 18, LAMP)
        slab(g, T((s * 1.0, 0, 0)), (1.0, 2.0, 2.4), HEAT, .15)
    rod(g, (0, 0, -1.9), (0, 0, 1.9), .4, METAL, 12)
    o = part(g, "Beacon", root, (0, 13.5, z + 14.4))
    clip(o, "Idle", "rotation_euler", 2, ((0, 0), (4, 2 * math.pi)), "LINEAR")

    # ---- cradle arms and gangways for whoever is brought in between the hulls
    for i, (sg, y) in enumerate(((1, 5.4), (-1, 5.4), (1, 14), (-1, 14))):
        g = bmesh.new()
        rod(g, (0, -.7, 0), (0, .7, 0), .7, METAL, 14)
        beam(g, (0, 0, 0), (sg * 3.4, 0, -2.6), 1.0, .9, LIV)
        beam(g, (sg * 3.2, 0, -2.3), (sg * 3.0, 0, -6.4), .9, .8, LIV)
        slab(g, T((sg * 2.6, 0, -6.4)), (.7, 2.6, 1.8), TRIM, .2)
        slab(g, T((sg * 2.2, 0, -6.4)), (.3, 2.4, 1.6), DARK, .1)
        o = part(g, f"Cradle_Arm_{i + 1:02d}", root, (sg * 3.4, y, under - 1.2))
        clip(o, "Cradle_Close", "rotation_euler", 1, ((0, -sg * rad(28)), (2, sg * rad(6))))
        beam_collision(ship, (0, 0, 0), (sg * 3.4, 0, -2.6), 1.2, 1.2, "Cradle", o)
        beam_collision(ship, (sg * 3.1, 0, -2.3), (sg * 2.9, 0, -7.2), 1.2, 1.4, "Cradle", o)
    for i, (sg, pod) in enumerate(((1, H["port"]), (-1, H["star"]))):
        x = abs(pod.side(2, -sg, 0)[0].x)
        g = bmesh.new()
        turned(g, (sg * 8.4, 0, 0), (sg * .5, 0, 0), ((0, 1.5), (.9, 1.5), (1, 1.35)), GREY, 18, DARK)
        for k in range(4):
            hoopring(g, (0, 0, 0), 1.5, 1.5, 2, ((-.15, -.1), (-.15, .1), (.15, .1), (.15, -.1)), TRIM if k == 0 else METAL, 18, T((sg * (1.4 + 2 * k), 0, 0)) @ R(90, "Z"))
        e = ship.port(g, (0, 0, 0), (-sg, 0, 0))
        o = part(g, f"Gangway_{i + 1:02d}", root, (sg * (x - .9), 2, 0))
        e.parent = o
        clip(o, "Gangways_Extend", "location", 0, ((0, sg * (x - .9)), (3, sg * shapes.FERRY_PORT)))
        tube_collision(ship, (sg * 8.4, 0, 0), (0, 0, 0), 1.6, "Gangway")
        bpy.data.objects[f"Collision_Gangway_{i + 1:02d}"].parent = o
    f = bmesh.new()
    for sg, pod in ((1, H["port"]), (-1, H["star"])):
        for y, way in ((-41.5, -1), (34.8, 1)):
            for s2 in (1, -1):                                           # both flanks of each hull, so exhaust never meets the other one
                if s2 == -sg:
                    continue
                p, n = pod.side(y, s2, pod.cz(y))
                ship.thruster(f, p, n, [n, n * .4 + Vector((0, 0, 1)), n * .4 - Vector((0, 0, 1)), n * .5 + Vector((0, way, 0))], 1.2)
            for s2 in (1, -1):
                p, n = pod.top(y, 0, s2)
                ship.thruster(f, p, n, [n], 1.2)
    a, b = H["port"], H["star"]
    ship.running(f, [a.side(-35.4, 1, 1)[0] + Vector((.2, 0, 0))], [b.side(-35.4, -1, 1)[0] + Vector((-.2, 0, 0))], [(0, 34.2, 12.5)])
    part(f, "Thrusters_And_Lights", root)
    ship.emblem([a.side(12.5, 1, 4.6), b.side(12.5, -1, 4.6), deck.top(-9.5, 0)], 1.5)
    deck.collide(ship, (-24, -14, 5, 20, 34), "Deck")
    collision(ship.count("Collision_Deck"), root, -8.4, 8.4, -7.5, 15, z, z + 5.6)
    tube_collision(ship, (0, 13.5, z), (0, 13.5, z + 18), 2.9, "Beacon")
    collision(ship.count("Collision_Deck"), root, -5.5, 5.5, -7, 19, under - .8, under + 1)
    ship.dock(1, (0, -3.9, 0), (0, -62, 0), (0, -110, 0), (0, 1, 0), (14, 24, 8))
    ship.mark("Ward_01", (0, -16, 9.2), (0, -1, 0))                      # floor centre of the ward inside this hull
    ship.cloud = a.cloud(3) + b.cloud(3) + deck.cloud(3) + [Vector((x, y, z)) for x in range(-9, 10, 3) for y in range(-24, 37, 3) for z in (-3, 1, 5)] + \
        [Vector((x, 13.5, zz)) for zz in range(16, 36, 2) for x in (-2.6, 2.6)] + \
        [Vector((sg * 18.5 + 9.5 * math.cos(t), y, 10 * math.sin(t))) for sg in (1, -1) for y in (27, 30, 41, 44, 50, 56) for t in np.arange(12) * math.pi / 6]
    return ship


if __name__ == "__main__":
    reset()
    ship = build()
    done(ship, CULTURE, 60000)
    if "noexport" not in OPT:
        s = shield("effects/nearest_hand_shield", ship.cloud, CULTURE, seed=8)
        export("effects/nearest_hand_shield", s)
        for o in s.children:
            o.hide_render = True
    pose("Drive_Ignite", "FTL_Charge")
    st = Stage()
    st.space_light()
    st.shoot("5_rescue", (84, -154, 62), (3, -8, 5), 42)
    st.shoot("t_front", (4, -110, 6), (0, 0, 8), 45)
    st.shoot("t_rear", (62, 96, 40), (0, 4, 4), 42)
