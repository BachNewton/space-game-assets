"""Every Half Hour: a 20 m ferry with a real cabin inside. run_blender.py ferry.py [noexport] [draft] ..."""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True
from civkit import *
import shapes

CULTURE = "second-memory"
FLOOR = -1.0
WINDOWS = [y for s in (-1, 1) for y in (s * 1.75, s * 3.05, s * 4.35)]


def seat_mesh():
    """Passenger seat facing -Y, origin on the floor under it."""
    g = bmesh.new()
    slab(g, T((0, 0, .43)), (.52, .50, .13), LIV, .04)
    slab(g, T((0, .27, .83)) @ R(-8, "X"), (.50, .12, .78), LIV, .045)
    slab(g, T((0, .33, 1.22)) @ R(-8, "X"), (.30, .11, .20), TRIM, .04)
    for s in (-1, 1):
        box(g, T((s * .27, .02, .62)), (.05, .42, .05), GREY)
        box(g, T((s * .27, .18, .40)), (.05, .08, .46), GREY)
    box(g, T((0, .05, .19)), (.10, .34, .36), METAL)
    box(g, T((0, .05, .02)), (.36, .42, .04), GREY)
    for s in (-1, 1):                                                    # lap belt
        box(g, T((s * .16, -.02, .505)) @ R(s * 12, "Y"), (.20, .05, .015), DARK)
    return g


def drum(ship, f, sx, sz):
    """Drive drum with a bell at each end, so that the ferry never has to turn round."""
    c = Vector((sx * 1.9, 0, sz * 3.12))
    turned(f, c - Vector((0, 2.7, 0)), c + Vector((0, 2.7, 0)), ((0, .56), (.05, .74), (.14, .80), (.86, .80), (.95, .74), (1, .56)), LIV, 18)
    for y in (-1.9, 1.9):
        hoopring(f, c + Vector((0, y, 0)), .8, .8, 2, ((-.18, -.02), (-.18, .05), (.18, .05), (.18, -.02)), TRIM, 18)
    slab(f, T((sx * 1.9, 0, sz * 2.62)), (1.0, 2.4, .9), GREY, .15)
    for e in (1, -1):
        y0 = 2.6 * e
        prof = ((0, .50), (.75, .72), (.75, .64), (.25, .42))
        vs = [[f.verts.new(c + Vector((r * math.cos(k * math.pi / 9), y0 + e * a, r * math.sin(k * math.pi / 9)))) for k in range(18)] for a, r in prof]
        fs = []
        for i in range(3):
            for k in range(18):
                fs.append(f.faces.new((vs[i][k], vs[i][(k + 1) % 18], vs[i + 1][(k + 1) % 18], vs[i + 1][k])))
                fs[-1].material_index = (METAL, METAL, DARK)[i]
        fs.append(f.faces.new(vs[3]))
        fs[-1].material_index = DARK
        bmesh.ops.recalc_face_normals(f, faces=fs)
        name = ship.mark("Main", c + Vector((0, y0 + e * .75, 0)), (0, e, 0), size=.5).name
        g = bmesh.new()
        turned(g, (0, 0, 0), (0, e * .34, 0), ((0, .38), (.6, .50), (1, .08)), DRIVE, 16)
        o = part(g, name.replace("Main", "Drive_Glow"), ship.root, c + Vector((0, y0 + e * .28, 0)))
        clip(o, "Drive_Ignite" if e > 0 else "Drive_Reverse", "scale", -1, ((0, .25), (.3, .6), (.5, .45), (1.2, 1.0)))
    tube_collision(ship, c - Vector((0, 3.3, 0)), c + Vector((0, 3.3, 0)), .8, "Drum")


def build():
    random.seed(6)
    ship = Ship("every_half_hour")
    root = ship.root
    hull = shapes.ferry()["hull"]
    bm = bmesh.new()

    def paint(y, x, z):
        return GREY if y is None or z < -.70 else TRIM if abs(y) > 8.9 or z > .86 else LIV
    hull.mesh(bm, paint, seams=(-6.9, -5.0, 5.0, 6.9), gap=.05, extra=(-8.9, 8.9))
    skin = part(bm, "Hull", root)

    # ---- hollow it out, then cut windows, doors and collars straight through the wall
    inner = Hull(-9.78, 9.78, lambda y: hull.w(y) - .17, lambda y: hull.up(y) - .15, lambda y: min(hull.dn(y) - .15, hull.cz(y) - FLOOR + .12),
                 hull.cz, n=4.2, ny=30, na=36)
    cuts = []
    c = bmesh.new()
    inner.mesh(c, TRIM)
    cuts.append(c)
    f = bmesh.new()                                                      # everything fixed outside
    for y in WINDOWS:
        c = bmesh.new()
        box(c, T((0, y, .52)), (7, 1.06, 1.04), DARK)
        cuts.append(c)
    for sg in (1, -1):
        for y in WINDOWS:
            p, n = hull.side(y, sg, .52)
            window_frame(f, frame_on(p - n * .07, n), 1.06, 1.04, .12, .12, DARK)
    for e in (-1, 1):
        c = bmesh.new()
        box(c, T((0, e * 7.75, .42)), (7, .95, .80), DARK)
        cuts.append(c)
        for sg in (1, -1):
            p, n = hull.side(e * 7.75, sg, .42)
            window_frame(f, frame_on(p - n * .07, n), .95, .80, .11, .12, DARK)
        for x in (-1.24, 0, 1.24):
            p, n = hull.top(e * (9.12 - abs(x) * .06), x)
            m = frame_on(p, n)
            c = bmesh.new()
            box(c, m, (1.14, 1.90, 1.0), DARK)
            cuts.append(c)
            window_frame(f, m @ T((0, 0, -.05)), 1.14, 1.90, .06, .10, DARK)
            for k in range(3):                                           # shutter slats stowed above each pane
                box(f, m @ T((0, 1.02 + k * .12, .10)) @ R(-10, "X"), (1.12, .13, .04), LIV)
    c = bmesh.new()
    box(c, T((0, -5.9, FLOOR + 1.05)), (7, 1.2, 2.1), DARK)               # street doors, both sides
    cuts.append(c)
    c = bmesh.new()
    rod(c, (-4, 5.9, 0), (4, 5.9, 0), .80, DARK, 20)                      # docking hatches, both sides
    cuts.append(c)
    carve(skin, cuts)

    # ---- doors and collars
    for i, sg in enumerate((1, -1)):
        x = hull.side(-5.9, sg, 0)[0].x
        name = ship.count("Airlock")
        for y0, y1, z0, z1 in ((-6.62, -6.5, -.12, 2.22), (-5.3, -5.18, -.12, 2.22), (-6.5, -5.3, 2.10, 2.22), (-6.5, -5.3, -.12, 0)):
            block(f, x - sg * .18, x + sg * .07, y0, y1, FLOOR + z0, FLOOR + z1, TRIM)
        box(f, T((x + sg * .13, -5.2, FLOOR + 2.24)), (.18, 2.9, .10), METAL)       # rail the door runs on
        g = bmesh.new()
        slab(g, T((0, 0, .12)), (.10, 1.26, 1.86), LIV, .03)              # leaf, with a window let into it
        box(g, T((0, 0, -.93)), (.12, 1.2, .10), DARK)
        box(g, T((sg * .06, .42, -.1)), (.05, .05, .5), METAL)
        o = part(g, f"{name}_Door", root, (x + sg * .16, -5.9, FLOOR + 1.05))
        c = bmesh.new()
        box(c, T((0, 0, .45)), (1, .62, .72), DARK)
        carve(o, [c])
        w = bmesh.new()
        window_frame(w, T((0, 0, .45)) @ R(90, "Z") @ R(90, "X"), .62, .72, .05, .07, DARK)
        w = part(w, f"{name}_Door_Window", o)
        clip(o, f"{name}_Open", "location", 1, ((0, -5.9), (1.2, -4.62)))
        collision(f"Collision_{name}_Door", o, -.08, .08, -.63, .63, -1.05, 1.05)
        ship.mark(name, (x + sg * .15, -5.9, FLOOR + 1.1), (sg, 0, 0))
        for tag, mat, dy in (("Safe", GREEN, -.14), ("Unsafe", OFF, .14)):
            g = bmesh.new()
            turned(g, (0, 0, 0), (sg * .07, 0, 0), ((0, .08), (1, .05)), mat, 10)
            part(g, f"{name}_Light_{tag}", root, (x + sg * .06, -5.9 + dy, FLOOR + 2.40))
        p, n = hull.side(-6.85, sg, .1)
        grab(ship, f, p, n, (0, 0, 1))
        port = ship.port(f, (sg * shapes.FERRY_PORT, 5.9, 0), (sg, 0, 0), closed=False)
        g = bmesh.new()
        turned(g, (0, 0, -.76), (sg * .16, 0, -.76), ((0, .74), (.6, .74), (1, .60)), LIV, 18)
        rod(g, (-sg * .02, 0, -.76), (-sg * .10, 0, -.76), .14, METAL, 10)
        rod(g, (sg * .12, 0, -.76), (sg * .20, 0, -.76), .16, CABIN, 10)
        hoopring(f, (0, 0, 0), .73, .73, 2, ((-.05, 0), (-.05, .14), (.05, .14), (.05, 0)), METAL, 20, T((sg * 2.62, 5.9, 0)) @ R(90, "Z"))
        o = part(g, f"Hatch_{i + 1:02d}", root, (sg * 2.42, 5.9, .76))     # swings in and up, like a cellar flap
        clip(o, "Hatches_Open", "rotation_euler", 1, ((0, 0), (1.4, sg * rad(115))))
        collision(f"Collision_Hatch_{i + 1:02d}", o, -.1, .1, -.74, .74, -1.5, -.02)

    # ---- belt, drums, belly, lights
    ship.coil(f, (0, 0, .15), 2.95, 2.50, 4.2, 1.5, .56, 8, 40, GREY, TRIM)
    for sx in (-1, 1):
        for sz in (-1, 1):
            drum(ship, f, sx, sz)
    for e in (-1, 1):
        for sx in (-1, 1):
            p = Vector((sx * 1.18, e * 9.97, -.86))
            turned(f, p, p + Vector((0, e * .16, 0)), ((0, .24), (.6, .30), (1, .27)), METAL, 14, LAMP)
        slab(f, T((0, e * 9.98, -.92)), (1.5, .22, .30), DARK, .05)
        for sx in (-1, 1):
            p, n = hull.side(e * 6.3, sx, -1.55)
            hatch(f, frame_on(p, n) @ T((0, 0, -.06)), .7, .45, TRIM)
        p, n = hull.top(e * 6.0, 0)
        slab(f, frame_on(p, n, (0, 1, 0)) @ T((0, 0, .1)), (1.7, 1.3, .3), GREY, .08)
    for y in (-3.9, 3.9):
        p, n = hull.top(y, 0)
        radiator(f, frame_on(p, n, (0, 1, 0)), 2.6, 1.7, 7, .22)
    for sg in (1, -1):
        stripe(f, hull, sg, -8.4, -6.66, -.34, -.22, TRIM, .02, 3)          # broken at the doors
        stripe(f, hull, sg, -5.14, 8.4, -.34, -.22, TRIM, .02, 13)
    mast(f, (0, 5.6, 2.6), 1.1, .035)
    dish(f, (0, -5.8, 3.05), (0, -.6, 1), .42)
    rod(f, (0, -5.8, 2.7), (0, -5.8, 3.1), .08, METAL)
    for e in (-1, 1):
        for sg in (1, -1):
            p, n = hull.side(e * 8.55, sg, -.75)
            ship.thruster(f, p, n, [n, n * .7 + Vector((0, 0, 1)), n * .7 - Vector((0, 0, 1))], .34)
        for s in (1, -1):
            p, n = hull.top(e * 6.9 if s > 0 else e * 7.4, 0, s)
            ship.thruster(f, p, n, [n], .34)
    ship.running(f, [hull.side(-6.95, 1, 1.35)[0]], [hull.side(-6.95, -1, 1.35)[0]], [(0, 9.98, -.55)])
    # lifeboat places: two inflatable-frame pods in the roof
    for i, y in enumerate((-2.05, 2.05)):
        p, n = hull.top(y, 0)
        m = frame_on(p, n, (0, 1, 0))
        g = bmesh.new()
        slab(g, m @ T((0, 0, .18)), (1.7, 1.5, .62), TRIM, .14)
        slab(g, m @ T((0, 0, .5)), (.8, .8, .12), GREY, .04)
        for k in (-.5, .5):
            box(g, m @ T((0, k, .2)), (1.76, .1, .66), METAL)
        name = ship.count("Escape")
        part(g, name.replace("Escape", "Lifeboat"), root)
        ship.mark(name, p + n * .6, n)
    part(f, "Fittings", root)
    for i, (sx, y) in enumerate(((1, -2.2), (-1, -2.2), (1, 2.2), (-1, 2.2))):
        g = bmesh.new()
        rod(g, (0, 0, 0), (0, 0, -.62), .10, METAL, 10)
        turned(g, (0, 0, -.60), (0, 0, -.74), ((0, .2), (.4, .40), (1, .38)), GREY, 14)
        o = part(g, f"Foot_{i + 1:02d}", root, (sx * 1.9, y, -3.20))
        clip(o, "Gear_Deploy", "location", 2, ((0, -3.20), (1.5, -3.75)))
        collision(f"Collision_Foot_{i + 1:02d}", o, -.4, .4, -.4, .4, -.74, 0)
    ship.emblem([hull.side(6.9 + .5, s, -.85) for s in (1, -1)], .34)
    g = bmesh.new()                                                      # idle: the destination light turns on the roof
    turned(g, (0, 0, -.1), (0, 0, .06), ((0, .16), (1, .14)), DARK, 10)
    slab(g, T((0, 0, .17)), (.30, .10, .18), CABIN, .02)
    o = part(g, "Roof_Beacon", root, (0, -6.5, 2.72))
    clip(o, "Idle", "rotation_euler", 2, ((0, 0), (3, 2 * math.pi)), "LINEAR")

    cabin(ship, inner)

    # ---- collision: the skin as thin boxes, so that people can walk about inside
    def wall(*b):
        collision(ship.count("Collision_Hull"), root, *b)
    wall(-2.7, 2.7, -8.4, 8.4, -2.2, FLOOR)
    wall(-2.6, 2.6, -8.0, 8.0, 2.2, 2.7)
    for sg in (1, -1):
        a = sorted((sg * 2.55, sg * 2.85))
        for y0, y1 in ((-8.3, -6.5), (-5.3, 5.05), (6.75, 8.3)):
            wall(*a, y0, y1, FLOOR, 2.3)
        wall(*a, -6.5, -5.3, 1.1, 2.3)
        wall(*a, 5.05, 6.75, .82, 2.3)
        wall(*a, 5.05, 6.75, FLOOR, -.82)
    for e in (-1, 1):
        convex(ship.count("Collision_Hull"), root, [p for y in (8.6, 9.3, 10) for p in hull.ring(e * y) if p.z < -.2])
        convex(ship.count("Collision_Hull"), root, [p for y in (8.0, 9.2, 10) for q in [hull.top(e * y, x)[0] for x in (-1.9, 0, 1.9)] for p in (q, q - Vector((0, 0, .15)))])
    return ship


def cabin(ship, inner):
    """Seats for thirty, a ferryman's cab at each end, and a vestibule behind each pair of doors."""
    root = ship.root
    f = bmesh.new()
    slab(f, T((0, 0, FLOOR - .05)), (4.9, 17.0, .10), DARK, .02)
    box(f, T((0, 0, FLOOR + .008)), (1.0, 13.0, .016), GREY)
    for sg in (-1, 1):
        box(f, T((sg * .56, 0, FLOOR + .012)), (.07, 13.0, .02), TRIM)
        for y0, y1 in ((-4.95, 4.95),):
            box(f, T((sg * .95, 0, 2.13)), (.30, y1 - y0, .05), CABIN)
            rod(f, (sg * .82, y0 + .1, 1.72), (sg * .82, y1 - .1, 1.72), .022, METAL, 8)
            for y in span(y0 + .4, y1 - .4, 1.8):
                rod(f, (sg * .82, y, 1.72), (sg * .82, y, 2.12), .016, METAL, 6)
                box(f, T((sg * .82, y + .5, 1.62)), (.03, .03, .20), TRIM)          # hanging grips
                box(f, T((sg * .82, y + .5, 1.51)), (.03, .16, .03), TRIM)
            slab(f, T((sg * 2.20, 0, 1.36)), (.42, y1 - y0 - .3, .05), METAL, .015)  # luggage shelf over the windows
            box(f, T((sg * 1.99, 0, 1.45)), (.03, y1 - y0 - .3, .10), TRIM)
            for y in span(y0 + .5, y1 - .5, 1.75):
                box(f, T((sg * 2.25, y, 1.28)), (.34, .05, .14), GREY)
            for y, w, mat in ((-3.9, .55, TRIM), (-2.7, .4, GREY), (.9, .6, LIV), (2.6, .45, METAL), (3.7, .5, TRIM)):
                if (y > 0) == (sg > 0) or y < -3:
                    slab(f, T((sg * 2.2, y, 1.53)), (.32, w, .28), mat, .05)          # bags
    for e in (-1, 1):
        box(f, T((0, e * 5.9, 2.16)), (1.6, .9, .05), CABIN)
        box(f, T((0, e * 7.6, 1.86)), (.9, .4, .05), CABIN)
        for y in (e * 5.1, e * 6.7):
            for sg in (-1, 1):
                block(f, sg * .56, sg * 2.52, y - .05, y + .05, FLOOR, 1.50, TRIM)
                block(f, sg * .56, sg * 2.18, y - .05, y + .05, 1.50, 1.93, TRIM)
                box(f, T((sg * .60, y, FLOOR + 1.03)), (.10, .16, 2.06), LIV)
                rod(f, (sg * .78, y - e * .09, FLOOR + .8), (sg * .78, y - e * .09, FLOOR + 1.6), .02, METAL, 8)
            block(f, -.62, .62, y - .05, y + .05, FLOOR + 2.06, 2.22, TRIM)
            block(f, -1.62, 1.62, y - .05, y + .05, 1.92, 2.22, TRIM)
            box(f, T((0, y, FLOOR + 2.12)), (1.3, .16, .12), LIV)
        # the route shown as a line of lights, on the wall everybody faces
        y = e * 5.03
        for sg in (-1, 1):
            slab(f, T((sg * 1.55, y - e * .02, 1.12)), (1.5, .05, .42), DARK, .015)
            box(f, T((sg * 1.55, y - e * .05, 1.12)), (1.30, .02, .025), METAL)
            for k in range(5):
                box(f, T((sg * 1.55 - .6 + k * .3, y - e * .055, 1.12)), (.07, .02, .07), CABIN if k != (1 if sg > 0 else 3) else DRIVE)
        for sg in (-1, 1):                                               # fold-down seats and a handrail in the vestibule
            rod(f, (sg * 2.42, e * 5.25, FLOOR + 1.0), (sg * 2.42, e * 5.25, FLOOR + 1.9), .02, METAL, 8)
        # cab: dash, screens, levers, wheel-like twin grips
        slab(f, T((0, e * 9.0, -.52)) @ R(-e * 14, "X"), (3.1, .72, .14), LIV, .05)
        slab(f, T((0, e * 9.15, -.78)), (2.9, .5, .46), GREY, .06)
        for x in (-.95, -.32, .32, .95):
            box(f, T((x, e * 9.02, -.43)) @ R(-e * 14, "X"), (.42, .34, .02), DRIVE if abs(x) < .5 else CABIN)
        for x in (-.68, .68):
            rod(f, (x, e * 8.78, -.50), (x, e * 8.66, -.28), .02, METAL, 6)
            for d in (-.12, .12):
                rod(f, (x + d, e * 8.66, -.30), (x + d, e * 8.64, -.20), .02, DARK, 6)
            rod(f, (x - .12, e * 8.66, -.29), (x + .12, e * 8.66, -.29), .016, DARK, 6)
    for sg in (-1, 1):                                                   # clear corner for luggage, a pram or a wheelchair
        box(f, T((sg * 2.45, 0, FLOOR + .9)), (.03, 1.0, .04), TRIM)
    part(f, "Cabin", root)

    # ---- seats: rows face the middle, where people can talk
    meshes = part(seat_mesh(), "Seat_Mesh", None)
    n, places = 2, []
    for e in (-1, 1):
        for k in range(4):
            for x in (-2.12, -1.52, 1.52, 2.12):
                if e > 0 and k == 0 and x > 0:                           # the clear corner by the aft doors
                    continue
                places.append((x, e * (4.62 - k * 1.06), e < 0))
    for i, (x, y, back) in enumerate([(-.68, -8.12, False), (.68, 8.12, True)] + places):
        ob = link(bpy.data.objects.new(f"Chair_{i + 1:02d}", meshes.data), root)
        ob.location = (x, y, FLOOR)
        ob.rotation_euler = (0, 0, math.pi if back else 0)
        ship.mark("Seat", (x, y, FLOOR), (0, 1, 0) if back else (0, -1, 0), size=.4)
        collision(f"Collision_Chair_{i + 1:02d}", ob, -.27, .27, -.25, .36, 0, 1.2)
    bpy.data.objects.remove(meshes)
    ship.mark("Stand", (.68, -7.9, FLOOR), (0, -1, 0), size=.4)
    ship.mark("Stand", (0, .0, FLOOR), (1, 0, 0), size=.4)
    # inner doors
    for i, e in enumerate((-1, 1)):
        g = bmesh.new()
        slab(g, Matrix(), (1.14, .06, 2.04), LIV, .02)
        box(g, T((.4, -e * .04, 0)), (.05, .04, .4), METAL)
        o = part(g, f"Vestibule_Door_{i + 1:02d}", root, (0, e * 5.0 - e * .035, FLOOR + 1.03))
        c = bmesh.new()
        box(c, T((0, 0, .42)), (.6, 1, .7), DARK)
        carve(o, [c])
        w = bmesh.new()
        window_frame(w, T((0, 0, .42)) @ R(90, "X"), .6, .7, .05, .05, DARK)
        part(w, f"Vestibule_Door_{i + 1:02d}_Window", o)
        clip(o, f"Airlock_{i + 1:02d}_Inner_Open", "location", 0, ((0, 0), (1.0, 1.12)))
        collision(f"Collision_Vestibule_Door_{i + 1:02d}", o, -.57, .57, -.05, .05, -1.02, 1.02)
        for y in (e * 5.1, e * 6.7):
            for sg in (-1, 1):
                collision(ship.count("Collision_Bulkhead"), root, sg * .62 if sg > 0 else -2.6, 2.6 if sg > 0 else -.62, y - .06, y + .06, FLOOR, 2.2)
        collision(ship.count("Collision_Dash"), root, -1.6, 1.6, *sorted((e * 8.75, e * 9.4)), FLOOR, -.42)


if __name__ == "__main__":
    reset()
    ship = build()
    done(ship, CULTURE, 35000)
    pose("Drive_Ignite", "FTL_Charge")
    st = Stage()
    st.space_light()
    for y in (-8.0, -5.9, -2.6, 2.6, 5.9, 8.0):                          # the cabin lamps, as the game would light them
        st.lamp("POINT", 60, (1, .86, .68), (0, y, 1.5), .3)
    st.shoot("6_ferry", (15.5, -26.5, 8.6), (0, .2, .1), 44)
    st.shoot("t_rear", (14, 25, 7), (0, 0, 0), 42)
    pose("Hatches_Open")
    st.shoot("7_ferry_cabin", (.1, 4.75, .72), (0, -4, .05), 19)
    st.shoot("t_cab", (.05, -7.0, .55), (0, -10, -.2), 18)
