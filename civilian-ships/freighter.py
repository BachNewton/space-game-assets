"""Slow and Certain: a 320 m bulk freighter. run_blender.py freighter.py [noexport] [draft] [views=...] [out=...]"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True
from civkit import *
import shapes

CULTURE = "compound-interest"


def unit(kind):
    """One detachable cargo unit, 17 x 25 x 20 m, centred on its own origin. kind: 0 livery, 1 trim, 2 tanks."""
    bm = bmesh.new()
    x, y, z = 8.5, 12.5, 10
    if kind < 2:
        mat = (LIV, TRIM)[kind]
        c = 1.5
        def loop(yy, k):
            a, b = x - k, z - k
            return [Vector(p) for p in ((a - c, yy, -b), (a, yy, -b + c), (a, yy, b - c), (a - c, yy, b), (-a + c, yy, b), (-a, yy, b - c), (-a, yy, -b + c), (-a + c, yy, -b))]
        loft(bm, [loop(-y, 1.0), loop(-y + .5, .1), loop(-y + 1.9, .1), loop(-y + 1.9, .55), loop(y - 1.9, .55), loop(y - 1.9, .1), loop(y - .5, .1), loop(y, 1.0)],
             lambda i, k: GREY if i in (0, 1, 5, 6, None) else mat)
        for i in range(7):                                               # pressed ribs on both flanks and the roof
            yy = -y + 3.6 + i * (2 * y - 7.2) / 6
            for s in (-1, 1):
                box(bm, T((s * (x - .45), yy, 0)), (.5, 1.2, 2 * z - 5), mat)
                box(bm, T((0, yy, s * (z - .45))), (2 * x - 5, 1.2, .5), mat)
        for s in (-1, 1):
            slab(bm, T((s * (x - .1), 0, -z + 4.2)), (.5, 6.4, 5.2), DARK, .12)      # loading door in each flank
            slab(bm, T((s * (x + .05), 0, -z + 4.2)), (.5, 5.6, 4.6), GREY, .12)
            box(bm, T((s * (x + .33), 0, -z + 4.2)), (.1, .14, 4.4), DARK)
            box(bm, T((s * (x + .33), 1.6, -z + 4.0)), (.14, .9, .16), METAL)
            slab(bm, T((0, s * (y + .02), 0)), (8, .4, 9), DARK, .1)
            slab(bm, T((0, s * (y + .12), 0)), (7.2, .4, 8.2), mat, .1)
    else:
        for s in (-1, 1):
            capsule(bm, (0, -y + .9, s * 4.9), (0, y - .9, s * 4.9), 4.6, LIV if s > 0 else TRIM, 16)
        for yy in (-y + .4, -4, 4, y - .4):
            for s in (-1, 1):
                box(bm, T((s * (x - .4), yy, 0)), (.8, .8, 2 * z), GREY)
                box(bm, T((0, yy, s * (z - .4))), (2 * x, .8, .8), GREY)
            box(bm, T((0, yy, 0)), (2 * x, .8, .7), GREY)
        for s in (-1, 1):
            for t in (-1, 1):
                box(bm, T((s * (x - .4), 0, t * (z - .4))), (.8, 2 * y, .8), GREY)
            for a in (-1, 1):
                beam(bm, (s * (x - .4), a * (y - .5), -z + .6), (s * (x - .4), a * 4, z - .6), .3, .3, METAL)
            rod(bm, (s * 3, -y + .5, 0), (s * 3, y - .5, 0), .35, METAL, 8)
    for s in (-1, 1):                                                    # lifting eyes that the keel clamps take hold of
        for t in (-1, 1):
            box(bm, T((s * (x - 1.6), t * 7.5, z + .1)), (1.4, 1.4, .6), METAL)
    return bm


def build(load=True):
    random.seed(4)
    ship = Ship("slow_and_certain")
    root, H = ship.root, shapes.freighter()
    head, keel, stern = H["head"], H["keel"], H["stern"]

    # ---- command house
    bm = bmesh.new()
    head.mesh(bm, lambda y, x, z: TRIM if y is None else LIV if y > -153 and z > -.62 else GREY if y > -153 else TRIM,
              seams=(-153, -145, -137, -129), extra=(-149, -141, -133))
    skin = part(bm, "Command_House", root)
    trim = bmesh.new()
    cuts = []
    for sg in (1, -1):
        cuts += ship.airlock(head, sg, -143.2, -1.1, trim)
    carve(skin, cuts)
    for sg in (1, -1):
        for z, lit in ((10.2, .85), (7.0, .8), (3.9, .6)):
            windows(trim, head, sg, z, span(-148.4, -122.6, 1.55, ((-146, -144.4), (-137.8, -136.4), (-130, -128.4))), .6, .95, lit)
        stripe(trim, head, sg, -152.5, -119, 5.1, 5.75, TRIM, .06, 14)
        for y in (-150.6, -121):
            for z in (-3.5, -6.5):
                p, n = head.side(y, sg, z)
                hatch(trim, frame_on(p, n), 1.2, 1.9, GREY)
        ship.port_tunnel(trim, head, sg, -126, 0, 7.6, 1.6)
        ship.boat(trim, head, sg, -134, -6.6, 9.5, 1.8)
        for y in span(-153.5, -147, 3.2):                                # dust shield plates
            stripe(trim, head, sg, y - 1.4, y + 1.4, -8.5, -4.4, GREY, .22, 3, 2)
    q = Vector((0, -160, 2))                                             # dust deflector and lamps on the bow
    turned(trim, q + Vector((0, .6, 0)), q - Vector((0, 1.5, 0)), ((0, 5.2), (.45, 5.2), (.62, 4.6), (.62, 3.9), (.9, 3.0), (1, 1.2)), GREY, 24, METAL)
    for s in (-1, 1):
        turned(trim, (s * 6.7, -159.4, -3.6), (s * 6.7, -161, -3.6), ((0, .7), (.7, 1.05), (1, 1.0)), METAL, 14, LAMP)
    for a in span(-10, 10, 3.4):
        deckplate(trim, head, -156.5, -151.5, a - 1.45, a + 1.45, GREY, .22, 4, 1)
    for x in (-7.8, 0, 7.8):
        p, n = head.top(-124.5, x)
        slab(trim, frame_on(p, n) @ T((0, 0, .5)), (4.5, 5, 1.6), GREY, .4)
    wheelhouse(trim, 0, -148.5, -130, 13.4, 19.4, 9.6, 8.2, 2.6, LIV, 1.1, .40, .86, (6, 1, 5), .28)
    slab(trim, T((0, -136, 20.8)), (7, 8, 1.6), GREY, .5)
    mast(trim, (2.4, -134, 21.5), 9, .16)
    mast(trim, (-2.4, -137, 21.5), 6, .12)
    dish(trim, (-5.6, -132.5, 20.4), (-.4, -.5, 1), 2.4)
    rod(trim, (-5.6, -132.5, 19.8), (-5.6, -132.5, 20.8), .4, METAL)
    rail(trim, [(-7, -131.5, 20.5), (7, -131.5, 20.5)], (0, 0, 1))
    for sg in (-1, 1):                                                   # approach lamps on the brow
        turned(trim, (sg * 7.4, -148, 12.4), (sg * 7.4, -149.6, 12.2), ((0, .5), (.7, .85), (1, .8)), METAL, 14, LAMP)
    part(trim, "Command_Fittings", root)

    # ---- keel: walkway, pipes, tanks and the pylons that carry the coils
    bm = bmesh.new()
    keel.mesh(bm, GREY, seams=[y + 14.5 for y in shapes.UNIT_Y])
    for y in shapes.UNIT_Y:
        for d in (-7.5, 0, 7.5):
            keel.hoop(bm, y + d - .5, y + d + .5, .28, METAL if d else LIV)
        capsule(bm, (0, y - 11, 9.6), (0, y + 11, 9.6), 2.5, LIV, 16)
        for d in (-6, 6):
            hoopring(bm, (0, y + d, 9.6), 2.5, 2.5, 2, ((-.3, -.1), (-.3, .14), (.3, .14), (.3, -.1)), METAL, 16)
        for s in (-1, 1):
            slab(bm, T((0, y + s * 12, 9)), (2, 1.6, 2.6), DARK, .2)
    for x in (-3.4, 3.4):
        rail(bm, [(x, -116, 8), (x, 100, 8)], (0, 0, 1), TRIM, 1.0, .06, 7.25)
        pipe(bm, [(x * .9, -118, -7.4), (x * .9, 102, -7.4)], .42, METAL)
        pipe(bm, [(x * .4, -118, -7.5), (x * .4, 102, -7.5)], .28, TRIM)
    for y in shapes.HOOPS:
        for s in (-1, 1):
            slab(bm, T((s * 15.5, y, 0)), (24, 2.2, 3.4), GREY, .4)
            beam(bm, (s * 3.5, y, 7), (s * 13, y, 16.4), 1.6, 1.6, GREY)
            beam(bm, (s * 3.5, y, -6), (s * 13, y, -16.4), 1.6, 1.6, GREY)
            rod(bm, (s * 4, y - .7, 2.2), (s * 27, y - .7, 2.2), .28, METAL)
        ship.coil(bm, (0, y, 0), 28.5, 17.4, 5, 3.4, 2.6, 8, 40)
        ring_collision(ship, (0, y, 0), 28.5, 17.4, 3.4, 3.4, 12, 5)
        for s in (-1, 1):
            beam_collision(ship, (s * 5, y, 0), (s * 28, y, 0), 2.2, 3.4)
    part(bm, "Keel", root)

    # ---- cargo and its clamps
    meshes = [part(unit(k), f"Unit_{k}", None) for k in range(3)]
    order = [0, 1, 0, 0, 2, 0, 1, 0, 0, 1, 0, 0, 2, 0]
    for i in range(14):
        s, y = (1, -1)[i % 2], shapes.UNIT_Y[i // 2]
        at = (s * 14.9, y, 0)
        ship.mark(f"CargoSlot_{i + 1:02d}", at, (0, -1, 0))
        g = bmesh.new()                                                  # clamp: an L arm that reaches over the lifting eyes
        for d in (-7.5, 7.5):
            slab(g, T((s * 2.2, d, 1.0)), (4.6, 1.3, .8), TRIM, .15)
            slab(g, T((s * 4.0, d, .35)), (.9, 1.7, 1.1), METAL, .15)
        c = part(g, f"Clamp_{i + 1:02d}", root, (s * 4.4, y, 9.8))
        clip(c, "Clamps_Release", "rotation_euler", 1, ((0, 0), (1.5, -s * rad(62))))
        if load:
            m = meshes[order[i]]
            u = link(bpy.data.objects.new(f"Cargo_{i + 1:02d}", m.data), root)
            u.location = at
            collision(f"Collision_Cargo_{i + 1:02d}", u, -8.5, 8.5, -12.5, 12.5, -10, 10)
    if OPT.get("noexport") is None and load:
        solo = empty("cargo_unit")
        u = link(bpy.data.objects.new("Unit", meshes[0].data), solo)
        collision("Collision_Unit", u, -8.5, 8.5, -12.5, 12.5, -10, 10)
        u2 = link(bpy.data.objects.new("Unit_Tank", meshes[2].data), solo)
        u2.location = (22, 0, 0)
        collision("Collision_Unit_Tank", u2, -8.5, 8.5, -12.5, 12.5, -10, 10)
        ship.solo = solo
    for m in meshes:
        bpy.data.objects.remove(m)

    # ---- engine house
    bm = bmesh.new()
    stern.mesh(bm, lambda y, x, z: LIV if y is None or (y > 109 and abs(z) < .92) else GREY, seams=(108, 118, 128, 138))
    for sg in (1, -1):
        stripe(bm, stern, sg, 109, 142, 5.1, 5.75, TRIM, .06, 10)
        for y in (113, 123, 133):
            p, n = stern.side(y, sg, -1)
            radiator(bm, frame_on(p, n), 5.6, 8.4, 6, 1.1)
        for y in (113, 123, 133):
            p, n = stern.top(y, sg * 10)
            radiator(bm, frame_on(p, n), 6.4, 7.6, 6, 1.1)
        windows(bm, stern, sg, 8.4, span(110, 136, 2.2, ((117, 119), (127, 129), (137, 139))), .6, .95, .5)
        p, n = stern.top(123, 0)
        hatch(bm, frame_on(p, n), 3.4, 3.4, TRIM)
    for x in (-10, 10):
        for z in (-6.2, 6.2):
            ship.engine(bm, (x, 160, z), 5.4, 17)
            tube_collision(ship, (x, 146, z), (x, 160, z), 5.4)
    for z in (-1, 1):
        slab(bm, T((0, 147, z * 3)), (5, 6, 3.4), GREY, .6)
    for sg in (1, -1):
        p, n = stern.top(112, 0, sg)
        slab(bm, frame_on(p, n) @ T((0, 0, .4)), (5, 5, 1.4), GREY, .4)
    part(bm, "Engine_House", root)

    bm = bmesh.new()
    for h, y, way in ((head, -155, -1), (stern, 142, 1)):
        for sg in (1, -1):
            p, n = h.side(y, sg, 0 if way < 0 else 6.5)
            ship.thruster(bm, p, n, [n, n * .4 + Vector((0, 0, 1)), n * .4 - Vector((0, 0, 1)), n * .5 + Vector((0, way, 0))], 1.7)
            p, n = h.top(y, 0, sg)
            ship.thruster(bm, p, n, [n], 1.7)
    part(bm, "Thrusters", root)
    bm = bmesh.new()
    ship.running(bm, [(28.5 + 1.5, y, 0) for y in (-113.5, 94.5)], [(-30, y, 0) for y in (-113.5, 94.5)], [(0, 150.2, 3)])
    ship.gun(bm, head.top(-121.5, 0)[0] + Vector((0, 0, .1)), (0, 0, 1), (0, -.3, 1), 1.1)
    part(bm, "Lights_And_Guard", root)
    ship.emblem([head.side(-124.5, 1, -7.4), head.side(-124.5, -1, -7.4), stern.top(142, 0)], 2.3)

    # ---- idle: the approach dish on the wheelhouse turns
    g = bmesh.new()
    rod(g, (0, 0, -.6), (0, 0, .5), .22, METAL)
    slab(g, T((0, 0, .8)), (5.2, .5, .9), TRIM, .15)
    o = part(g, "Approach_Radar", root, (3.6, -141.5, 21.4))
    clip(o, "Idle", "rotation_euler", 2, ((0, 0), (6, 2 * math.pi)), "LINEAR")
    head.collide(ship, (-160, -154, -146, -130, -118))
    collision(ship.count("Collision_Hull"), root, -9.6, 9.6, -148.5, -130, 13, 20.6)
    keel.collide(ship, (-118, 0, 101))
    stern.collide(ship, (100, 108, 140, 146))
    for s in (-1, 1):
        beam_collision(ship, (s * 12, -126, 0), (s * 21.5, -126, 0), 3.4, 3.4)
    # visiting craft: a ferry lies alongside the port collar
    x = 14.5 + 7.6 + shapes.FERRY_PORT
    ship.dock(1, (x, -126, 0), (x + 24, -126, 0), (x + 60, -126, 0), size=(9, 24, 8))
    ship.dock(2, (-x, -126, 0), (-x - 24, -126, 0), (-x - 60, -126, 0), size=(9, 24, 8))
    return ship


if __name__ == "__main__":
    reset()
    ship = build()
    done(ship, CULTURE, 60000)
    if "noexport" not in OPT:
        export("cargo_unit", ship.solo)
    if hasattr(ship, "solo"):
        for o in [ship.solo, *ship.solo.children_recursive]:
            o.hide_render = True
    pose("Drive_Ignite", "FTL_Charge")
    st = Stage()
    st.space_light()
    st.shoot("1_freighter", (150, -285, 108), (3, -40, -6), 40)
    st.shoot("t_front", (70, -235, 50), (0, -130, 2), 50)
    st.shoot("t_rear", (150, 260, 70), (0, 110, 0), 50)
