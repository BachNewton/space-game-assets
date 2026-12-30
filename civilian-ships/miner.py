"""Stubborn Ounce: a 112 m mining and salvage ship with two working arms. run_blender.py miner.py [noexport] [draft] ..."""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True
from civkit import *
import shapes

CULTURE = "oathkeepers-anvil"


def drum(bm, p, r, w, mat=GREY, axis=(1, 0, 0)):
    """Joint bearing: a stout drum with a bolted cap at each end."""
    a, p = Vector(axis), Vector(p)
    turned(bm, p - a * w / 2, p + a * w / 2, ((0, r * .7), (.06, r * .92), (.12, r), (.88, r), (.94, r * .92), (1, r * .7)), mat, 18, METAL)
    m, _ = axis_frame(p, p + a)
    for s in (-1, 1):
        for i in range(6):
            q = m @ R(60 * i, "Y") @ Vector((r * .5, s * w * .5, 0))
            box(bm, T(q), (.35, .35, .35), DARK)


def boom(bm, p, q, a, b, mat=LIV):
    """Tapered box arm from p to q with side plates, end collars and a hydraulic ram along its top."""
    m, l = axis_frame(p, q)

    def loop(u, s):
        w, h, c = s * .42, s * .5, s * .13
        return [m @ Vector((x, (u - .5) * l, z)) for x, z in ((w - c, -h), (w, -h + c), (w, h - c), (w - c, h), (-w + c, h), (-w, h - c), (-w, -h + c), (-w + c, -h))]
    loft(bm, [loop(.04, a * .8), loop(.16, a), loop(.86, b), loop(.96, b * .85)], lambda i, k: mat)
    for u in (.2, .5, .8):
        s = a + (b - a) * u + .3
        loft(bm, [loop(u - .025, s), loop(u + .025, s)], lambda i, k: TRIM if u == .5 else GREY)
    up = m.to_3x3() @ Vector((0, 0, 1))
    r0, r1, r2 = (m @ Vector((0, (u - .5) * l, 0)) + up * k for u, k in ((.10, a * .72), (.55, a * .74), (.88, b * .75)))
    rod(bm, r0, r1, a * .13, TRIM, 10)
    rod(bm, r1, r2, a * .075, METAL, 8)
    for r in (r0, r2):
        box(bm, T(r - up * a * .08), (a * .34, a * .3, a * .34), DARK)
    for x in (-1, 1):                                                    # hoses down both sides
        pipe(bm, [m @ Vector((x * a * .47, (u - .5) * l, -a * .2)) for u in (.12, .9)], a * .045, DARK, 5)


def build():
    random.seed(21)
    ship = Ship("stubborn_ounce")
    root, H = ship.root, shapes.miner()
    body = H["body"]
    bm = bmesh.new()
    body.mesh(bm, lambda y, x, z: GREY if y is None or z < -.6 else LIV, seams=(-4, 6, 16, 26, 35))
    skin = part(bm, "Body", root)
    f = bmesh.new()
    cuts = []
    for sg in (1, -1):
        cuts += ship.airlock(body, sg, 10.5, -1.2, f)
    m = bmesh.new()                                                      # the mouth: a real opening into the crusher
    block(m, -10.5, 6.5, -16, -7.5, -8.6, -.6, DARK)
    carve(skin, [m, *cuts])

    # ---- mouth, rollers, chin
    for x0, x1, z0, z1 in ((-11.6, 7.6, -.8, .9), (-11.6, 7.6, -10.2, -8.4), (-12.2, -10.3, -10.2, .9), (6.3, 8.2, -10.2, .9)):
        sblock(f, x0, x1, -16.2, -11, z0, z1, TRIM, .4)
    for i in range(9):                                                   # wear plates like blunt teeth on the lower lip
        sblock(f, -10.8 + i * 2.0, -9.2 + i * 2.0, -17.6, -15.6, -9.9, -8.2, METAL, .3)
    sblock(f, -10, 6, -8.2, -7.6, -8.4, -.8, HEAT, .1)
    for x in span(-9, 5, 2.8):
        box(f, T((x, -8.35, -4.6)), (1.2, .5, 7.8), DARK)
    for i, (z, turn) in enumerate(((-2.6, 1), (-6.5, -1))):
        g = bmesh.new()
        rod(g, (-8.3, 0, 0), (8.3, 0, 0), 1.0, GREY, 14)
        for k in range(7):
            for a in range(5):
                t_ = R(a * 72 + k * 24, "X") @ T((-7.2 + k * 2.4, 0, 1.25))
                loft(g, [[t_ @ Vector((sx * w, sy * d, h)) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
                         for w, d, h in ((.55, .5, -.5), (.22, .16, .55))], lambda i, k: METAL)
        o = part(g, f"Crusher_{i + 1:02d}", root, (-2, -11.4, z))
        clip(o, "Crusher_Turn", "rotation_euler", 0, ((0, 0), (4, turn * 2 * math.pi)), "LINEAR")
    for x, z, r in ((-8.2, 5.3, 2.1), (.6, 4.7, 1.5)):                   # two unequal work lamps over the mouth
        turned(f, (x, -10, z), (x, -15.4 - r * .4, z), ((0, r * 1.2), (.45, r * 1.25), (.8, r * 1.08), (1, r)), GREY, 20, LAMP)
        hoopring(f, (x, -15.4 - r * .4, z), r, r, 2, ((-.35, -.1), (-.35, .28), (.3, .28), (.3, -.1)), TRIM, 20)
        box(f, T((x, -15.4 - r * .4, z)), (.16, .3, r * 1.9), DARK)

    # ---- cab, off to port, leaning out so that the driver sees both arms
    slab(f, T((9.6, -9.5, 10.0)), (10.6, 12, 5), GREY, 1.0)
    wheelhouse(f, 9.6, -19.4, -5.5, 11.6, 18.2, 4.7, 5.5, -1.4, LIV, 1.3, .30, .84, (3, 1, 2), .3, TRIM, CABIN, .62)
    slab(f, T((9.6, -18.6, 11.2)), (6.6, 2.4, 1.3), TRIM, .3)
    for i in range(4):
        x = 6.9 + i * 1.8
        rod(f, (x, -20.9, 19.5), (x, -21.3, 19.4), .5, METAL, 12)
        rod(f, (x, -21.28, 19.4), (x, -21.36, 19.38), .4, LAMP, 12)
    mast(f, (12.6, -8, 19.2), 8, .15)
    mast(f, (11.2, -7, 19.2), 5, .12)
    dish(f, (6.6, -7.6, 20.2), (-.6, -.3, 1), 1.9)
    rod(f, (6.6, -7.6, 18.8), (6.6, -7.6, 20.4), .35, METAL)

    # ---- ore hopper on the starboard roof, heaped
    for x0, x1, y0, y1 in ((-14.5, -13.4, -7, 13), (1.4, 2.5, -7, 13), (-14.5, 2.5, -7, -5.9), (-14.5, 2.5, 11.9, 13)):
        sblock(f, x0, x1, y0, y1, 7.5, 16.2, GREY, .35)
    for y in (-3.4, .2, 3.8, 7.4):
        for x in (-14.7, 2.7):
            sblock(f, x - .35, x + .35, y - .5, y + .5, 8.5, 15.6, TRIM, .2)
    for i in range(46):
        x, y, r = random.uniform(-12, .2), random.uniform(-4.6, 10.6), random.uniform(1.0, 2.3)
        c = Vector((x, y, 14.6 + 2.6 * (1 - ((x + 6) / 8) ** 2) * (1 - ((y - 3) / 10) ** 2) - r * .4))
        geo = bmesh.ops.create_icosphere(f, subdivisions=1, radius=r, matrix=T(c) @ R(random.uniform(0, 90), "X"))
        mat = random.choice((GREY, DARK, DARK, METAL))
        for v in geo["verts"]:
            v.co = c + (v.co - c) * random.uniform(.75, 1.15)
            for q in v.link_faces:
                q.material_index = mat
    sblock(f, -13.6, 1.6, -6.2, 12.2, 11, 13.2, DARK, .2)

    # ---- flanks: windows, patches, tanks, boats, collars
    for sg in (1, -1):
        windows(f, body, sg, 3.6, span(1, 33, 2.5, ((8, 12.5), (15.2, 17), (25, 27))), .7, .95, .75)
        windows(f, body, sg, 6.9, span(3, 30, 2.5, ((5.2, 7), (15.2, 17), (25, 27))), .7, .95, .6)
        ship.port_tunnel(f, body, sg, 21, 0, 3.6, 1.6)
        ship.boat(f, body, sg, 13.5, -7.2, 8.5, 1.7)
        for y in (24, 29.4):
            p, n = body.side(y, sg, -7)
            radiator(f, frame_on(p, n), 4.2, 6.2, 5, 1.1)
    for sg, y0, y1, z0, z1, mat in ((1, 17, 24.6, 4.6, 8.2, TRIM), (1, 2, 5.6, -5.5, -.8, GREY), (-1, -3.5, 5.4, 1.8, 5.4, GREY),
                                    (-1, 27, 33.8, -3.6, 2, TRIM), (1, 27.2, 34, -3.2, 2.4, LIV), (-1, 17, 20.5, 4.5, 8.4, LIV)):
        stripe(f, body, sg, y0, y1, z0, z1, mat, .16, 5, 3)
        for y in np.linspace(y0 + .4, y1 - .4, 6):                      # held on with a row of studs
            for z in (z0 + .35, z1 - .35):
                p, n = body.side(y, sg, z)
                box(f, frame_on(p + n * .2, n), (.22, .22, .14), METAL)
    for x, mat in ((-8.5, LIV), (4.5, GREY)):                            # strapped tanks behind the hopper
        capsule(f, (x, 15.4, 14.4), (x, 37.5, 14.4), 5.2, mat, 20)
        for y in (19, 26, 33):
            hoopring(f, (x, y, 14.4), 5.2, 5.2, 2, ((-.45, -.1), (-.45, .22), (.45, .22), (.45, -.1)), TRIM if mat == LIV else METAL, 20)
            sblock(f, x - 4.6, x + 4.6, y - .6, y + .6, 8.5, 11.5, DARK, .2)
    pipe(f, [(-2, 17, 13), (-2, 34, 13), (-2, 37, 9)], .5, METAL)
    pipe(f, [(-2, 19, 16), (-2, 30, 16), (-8, 30, 19.2)], .35, TRIM)
    rail(f, [(11.6, -3, 11.6), (11.6, 30, 11.4)], (0, 0, 1), TRIM, 1, .06, 3.3)

    # ---- field coil round the waist, on heavy mounts
    ship.coil(f, (0, 36.5, 1.0), 23.2, 16.5, 3.0, 4.6, 3.6, 10, 44, GREY, LIV)
    ring_collision(ship, (0, 36.5, 1.0), 23.2, 16.5, 4.6, 4.6, 10, 3)
    for sg in (-1, 1):
        for z in (-5, 5):
            slab(f, T((sg * 19, 36, z)), (8, 3.2, 3.0), GREY, .4)
    for z in (-12.4, 13.5):
        for x in (8, -13):
            slab(f, T((x, 36, z)), (3.2, 3.2, 8), GREY, .4)
    part(f, "Works", root)

    # ---- three engines that never matched
    f = bmesh.new()
    for x, z, r, l, e in ((5.6, 0, 6.3, 14, 53), (-9, 4.6, 3.5, 9, 48), (-9, -4.6, 3.5, 9, 48)):
        slab(f, T((x, 39.5, z)), (r * 2.1, 5, r * 1.9), GREY, r * .3)
        ship.engine(f, (x, e, z), r, l)
        tube_collision(ship, (x, 40, z), (x, e, z), r)
    part(f, "Engines", root)

    # ---- arms: shoulder, elbow, wrist; every joint is its own part on its own pivot
    def arm(tag, sg, els, wr, reach):
        sh = Vector((sg * 20.5, -5, 2.5))
        base = bmesh.new()
        drum(base, (0, 0, 0), 4.2, 5.4)
        slab(base, T((-sg * 3.6, 1.5, 0)), (4, 9, 9), GREY, .8)
        part(base, f"Arm_{tag}_Mount", root, sh)
        g = bmesh.new()
        s0 = Vector((sg * 4.4, 0, 0))
        drum(g, s0, 3.4, 3.4, TRIM)
        boom(g, s0, Vector(els), 5.0, 4.0)
        drum(g, els, 2.9, 5.6)
        up = part(g, f"Arm_{tag}_Upper", root, sh)
        clip(up, f"Arm_{tag}_Reach", "rotation_euler", 0, ((0, 0), (3, rad(reach[0]))))
        g = bmesh.new()
        d = Vector(wr) - Vector(els)
        boom(g, Vector((0, 0, 0)), d, 3.7, 2.8)
        drum(g, d, 2.0, 4.4)
        lo = part(g, f"Arm_{tag}_Fore", up, Vector(els))
        clip(lo, f"Arm_{tag}_Reach", "rotation_euler", 0, ((0, 0), (3, rad(reach[1]))))
        for o, a, b, w in ((up, s0, Vector(els), 5), (lo, Vector((0, 0, 0)), d, 4)):
            beam_collision(ship, a, b, w, w * 1.2, "Arm", o)
        return lo, d

    fore, d = arm("P", 1, (9.5, -25, 12), (-1.5, -45, -1), (9, -16))
    g = bmesh.new()                                                      # port hand: three fingers round a palm
    turned(g, (0, 1.6, 0), (0, -4.2, 0), ((0, 1.6), (.3, 2.5), (.8, 3.0), (1, 2.6)), TRIM, 18, GREY)
    turned(g, (0, -4.2, 0), (0, -4.6, 0), ((0, 1.1), (1, .9)), LAMP, 14)
    palm = part(g, "Hand", fore, d)
    clip(palm, "Hand_Turn", "rotation_euler", 1, ((0, 0), (2.5, rad(120))))
    beam_collision(ship, (0, 1, 0), (0, -4.4, 0), 5.4, 5.4, "Arm", palm)
    for i in range(3):
        hub = empty(f"Finger_{i + 1:02d}_Root", palm, (0, -3.4, 0), R(120 * i, "Y"))
        g = bmesh.new()
        drum(g, (0, 0, 0), .85, 2.4, METAL)
        pts = [Vector(p) for p in ((0, 0, 0), (0, -3.2, 2.1), (0, -7.0, 1.6), (0, -9.6, -.9))]
        for a, b, s in zip(pts, pts[1:], (1.7, 1.5, 1.1)):
            beam(g, a, b + (b - a) * .06, s, s * .8, LIV if s > 1.2 else METAL, (0, 0, 1))
        for q in pts[1:3]:
            rod(g, q - Vector((1, 0, 0)), q + Vector((1, 0, 0)), .6, DARK, 10)
        o = part(g, f"Finger_{i + 1:02d}", hub, (0, 0, 2.4))
        clip(o, "Hand_Close", "rotation_euler", 0, ((0, rad(-16)), (1.4, rad(17))))
        beam_collision(ship, (0, 0, 0), (0, -8.6, .8), 1.7, 2.6, "Arm", o)

    fore, d = arm("S", -1, (-8, -24, 9), (.5, -43, -3), (7, -14))
    g = bmesh.new()                                                      # starboard hand: a cutter head
    turned(g, (0, 1.6, 0), (0, -5, 0), ((0, 1.8), (.25, 2.6), (.75, 2.6), (1, 3.4)), GREY, 18)
    for a in range(4):
        q = R(90 * a + 45, "Y") @ Vector((3.1, -4.6, 0))
        turned(g, q, q - Vector((0, 1.1, 0)), ((0, .5), (1, .42)), DARK, 8, LAMP)
    head = part(g, "Cutter_Head", fore, d)
    beam_collision(ship, (0, 1, 0), (0, -5, 0), 5.4, 5.4, "Arm", head)
    g = bmesh.new()
    turned(g, (0, 0, 0), (0, -7.4, 0), ((0, 3.2), (.1, 4.4), (.45, 4.3), (.75, 2.9), (1, .7)), METAL, 20, DARK)
    for j, (y, r, n) in enumerate(((-1.4, 4.4, 11), (-3.2, 4.3, 11), (-4.8, 3.4, 9), (-6.3, 2.0, 6))):
        for a in range(n):
            m = R(360 * (a + j * .4) / n, "Y") @ T((r, y, 0)) @ R(-18, "Z")
            loft(g, [[m @ Vector((-.5, sy * .55, sz * .45)) for sy, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))],
                     [m @ Vector((.95, -.35 + sy * .16, sz * .16)) for sy, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))]], lambda i, k: TRIM)
    o = part(g, "Cutter_Drum", head, (0, -5.1, 0))
    clip(o, "Cutter_Spin", "rotation_euler", 1, ((0, 0), (2, 2 * math.pi)), "LINEAR")
    tube_collision(ship, (0, 0, 0), (0, -7.4, 0), 5.0, "Cutter")
    bpy.data.objects["Collision_Cutter_01"].parent = o

    # ---- anchor legs that grip a rock face; stowed against the belly
    for i, (sx, y) in enumerate(((1, 2), (-1, 2), (1, 27), (-1, 27))):
        g = bmesh.new()
        drum(g, (0, 0, 0), 1.5, 3.4, METAL, (0, 1, 0))
        beam(g, (0, 0, 0), (-sx * 11, 0, -1.2), 1.9, 1.6, LIV, (0, 0, 1))
        rod(g, (-sx * 3, 0, -1.9), (-sx * 9.5, 0, -2.3), .45, METAL, 8)
        turned(g, (-sx * 10.2, 0, -1.0), (-sx * 12.4, 0, -1.3), ((0, .9), (.4, 2.0), (1, 1.8)), GREY, 14)
        for a in range(5):
            q = R(72 * a, "X") @ Vector((0, 1.3, 0))
            turned(g, Vector((-sx * 12.2, 0, -1.3)) + q, Vector((-sx * 13.4, 0, -1.5)) + q, ((0, .3), (1, .04)), METAL, 6)
        slab(g, T((sx * .6, 0, 1.4)), (3, 3.6, 3.2), GREY, .4)
        o = part(g, f"Anchor_{i + 1:02d}", root, (sx * 14.2, y, -14.6))
        clip(o, "Anchors_Deploy", "rotation_euler", 1, ((0, 0), (2.5, -sx * rad(118))))
        beam_collision(ship, (0, 0, 0), (-sx * 12.6, 0, -1.4), 3, 3, "Leg", o)

    f = bmesh.new()
    for sg in (1, -1):
        for way in (-1, 1):
            p, n = body.side(-1.5, sg, -9.4) if way < 0 else (Vector((sg * 25.6, 36.5, 1.0)), Vector((sg, 0, 0)))
            up = [n * .45 + Vector((0, 0, 1))] if way > 0 else []             # nothing fires up into the arms
            ship.thruster(f, p, n, [n, *up, n * .45 - Vector((0, 0, 1)), n * .6 + Vector((0, way, 0))], 1.3)
    for y, x in ((-6, 0), (15, -2)):
        p, n = body.top(y, x, -1)
        ship.thruster(f, p, n, [n], 1.4)
    ship.thruster(f, (-2, -9.8, 8.4), (0, -.2, 1), [(0, -.2, 1)], 1.3)
    ship.thruster(f, (-2, 36.5, 19.6), (0, 0, 1), [(0, 0, 1)], 1.3)
    ship.running(f, [body.side(-3, 1, 5.6)[0] + Vector((.2, 0, 0))], [body.side(-3, -1, 6.4)[0] + Vector((-.2, 0, 0))], [(-2, 41, 6)])
    slab(f, T((8, 2, 12)), (3.4, 3.4, 1.8), GREY, .3)
    ship.gun(f, (8, 2, 12.9), (0, 0, 1), (0, -1, .5), 1.2)
    part(f, "Thrusters_Lights_And_Rock_Breaker", root)
    ship.emblem([body.side(30.5, 1, -.4), body.side(23, -1, 6.4)], 1.5)
    g = bmesh.new()                                                      # idle: work beacon turning on the cab
    turned(g, (0, 0, -.3), (0, 0, .2), ((0, .8), (1, .7)), DARK, 12)
    slab(g, T((0, 0, .75)), (1.3, .5, 1.0), HEAT, .1)
    slab(g, T((0, .4, .75)), (1.5, .3, 1.2), METAL, .08)
    o = part(g, "Work_Beacon", root, (9.6, -15, 20.0))
    clip(o, "Idle", "rotation_euler", 2, ((0, 0), (2, 2 * math.pi)), "LINEAR")

    ship.holes.append((body, 1, -15, -8, -10.5, -8.6, -.6))
    body.collide(ship, (-14, -8, 5, 28, 40))
    for b in ((4.3, 15, -19.4, -4, 7.6, 20), (-14.6, 2.6, -7, 13, 7.5, 17.5), (-13.8, 9.8, 15.4, 37.5, 8, 19.6),
              (6.4, 8.2, -16.2, -8, -10.2, .9), (-12.2, -10.3, -16.2, -11, -10.2, .9), (-12, 8, -17.6, -11, -10.2, -8.4), (-12, 8, -16.2, -11, -.8, 7.4)):
        collision(ship.count("Collision_Works"), root, *b)
    for s in (-1, 1):
        x = abs(body.side(21, s, 0)[0].x) + 3.6
        beam_collision(ship, (s * 18, 21, 0), (s * x, 21, 0), 3.2, 3.2, "Tunnel")
    return ship


if __name__ == "__main__":
    reset()
    ship = build()
    done(ship, CULTURE, 60000)
    pose("Drive_Ignite", "FTL_Charge")
    st = Stage()
    st.space_light()
    st.shoot("3_miner", (45, -127, 35), (0, -14, 0), 40)
    st.shoot("t_rear", (62, 100, 40), (0, 0, 0), 42)
    st.shoot("t_mouth", (6, -48, 6), (-1, -12, 0), 40)
