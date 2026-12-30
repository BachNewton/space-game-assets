"""Builds the envoy craft, Every Courtesy: 11 m, lands without a sound, opens one wide door and waits.

    python ../tools/run_blender.py build_craft.py glb          model
    python ../tools/run_blender.py build_craft.py 6 7 [final]  pictures (7 needs unanimous.glb)

Bow along -Y, origin at its center, ground at z = -2.0 when the feet are down.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_rooms as rooms
from kit import *

L, W, H, P = 5.6, 3.0, 1.75, 3.0
FLOOR, DOOR = -1.15, (-1.05, 1.15, 1.08)              # floor height; door from y to y, and its top
taper = lambda y: (1 - np.abs(np.asarray(y, float) / L) ** 2.7) ** .5


def shell(y, a, k=1.0):
    """Point on the pebble at length y and angle a round it (0 = port side, 90 = top)."""
    c, s = np.cos(a), np.sin(a)
    r = (np.abs(c) ** P + np.abs(s) ** P) ** (-1 / P) * taper(y / k) * k
    return np.stack([W * r * c, np.broadcast_to(y, np.shape(r)), H * r * s * (1 + .10 * (s > 0))], -1)


def side_x(y, z):
    t = taper(y)
    return W * t * (1 - (np.abs(z) / (H * t * (1.10 if z > 0 else 1))) ** P) ** (1 / P)


def body(g, k, mat, ny=30, na=44):
    y = -L * k * np.cos(np.linspace(.10, math.pi - .10, ny))
    a = np.linspace(0, 2 * np.pi, na, endpoint=False)
    g.grid([shell(np.full(na, q), a, k) for q in y], mat, wrap_v=True, caps=(True, True))


def build():
    rooms.start(8)
    PALE, GLASS, GRIP = rooms.PALE, rooms.GLASS, rooms.GRIP
    root = empty("Every_Courtesy", None)
    g = Geo()
    body(g, 1.0, PORCELAIN)
    hull = g.obj("Body", root, angle=40)
    cuts = []
    g = Geo()                                         # cabin: the same pebble inside, cut off flat at the floor
    a = np.linspace(0, 2 * np.pi, 32, endpoint=False)
    rows = []
    for q in np.linspace(-4.5, 2.7, 13):
        p = shell(np.full(32, q), a, .945)
        p[:, 2] = np.maximum(p[:, 2], FLOOR)
        rows.append(p)
    g.grid(rows, SHADE, wrap_v=True, caps=(True, True))
    cuts.append(g.obj("cut1"))
    y0, y1, z1 = DOOR
    g = Geo()
    door = lambda grow: oval(y1 - y0 + grow, z1 - FLOOR + grow, 7, 32, (y0 + y1) / 2, (z1 + FLOOR) / 2)
    g.rings([[(x, p, q) for p, q in door(0)] for x in (1.6, 4.2)], PORCELAIN)
    cuts.append(g.obj("cut2"))
    g = Geo()                                         # the one window: a tall ribbed slot from the bow up over the crown
    line = lambda k: np.array([shell(np.array(q), np.array(math.radians(e)), k) for q, e in WINDOW])
    WINDOW = [(-5.25, 90), (-5.0, 90), (-4.6, 90), (-4.0, 90), (-3.3, 90), (-2.5, 90), (-1.6, 90)]
    prof = line(1.0)
    g.grid([[(x, q[1], q[2] + d) for x, d in ((-.62, .6), (.62, .6), (.62, -.9), (-.62, -.9))] for q in prof], PORCELAIN, wrap_v=True, caps=(True, True))
    cuts.append(g.obj("cut3"))
    import build_ship
    build_ship.carve(hull, cuts)

    g = Geo()
    rows = line(1.0)
    k0 = len(g.f)
    g.sheet([[(x, q[1], q[2] - .07) for x in (-.62, 0, .62)] for q in rows], GLASS, (0, -3, 9))
    for i, q in enumerate(np.linspace(-5.2, -1.65, 8)):       # thick ribs, then a lip round the whole slot
        z = float(np.interp(q, rows[:, 1], rows[:, 2]))
        g.wire([(x, q, z + .035 - .02 * abs(x)) for x in (-.66, -.3, .3, .66)], .045, BLACK, 6)
    for s in (-1, 1):
        g.wire([(s * .66, q[1], q[2] - .01) for q in rows], .055, PORCELAIN, 8)
    g.obj("Window", root)

    g = Geo()                                         # wet black waistline with the rose light in it, and rim of the door
    y = -L * np.cos(np.linspace(.16, math.pi - .16, 40))
    for s in (-1, 1):
        rows = []
        for q in y:
            for_ = [side_x(q, z) for z in (-.50, -.42, -.36)]
            rows.append([(s * (x + .012), q, z) for x, z in zip(for_, (-.50, -.42, -.36))])
        keep = [r for r in rows if s < 0 or not (y0 - .28 < r[0][1] < y1 + .28)]
        for part in ([r for r in keep if r[0][1] < 0], [r for r in keep if r[0][1] >= 0]) if s > 0 else (keep,):
            if len(part) > 1:
                g.sheet(part, BLACK, (s * 20, 0, 0))
                g.wire([tuple(np.array(r[1]) + np.array([s * .008, 0, 0])) for r in part], .018, ROSE, 5)
    ring = lambda grow, off: [(side_x(p, q) + off, p, q) for p, q in door(grow)]
    k0 = len(g.f)
    g.grid([ring(.26, -.02), ring(.20, .05), ring(.06, .06), ring(0, .0)], PORCELAIN, wrap_v=True, orient=False)
    g.look(k0, (30, 0, 0))
    g.wire(ring(.13, .06), .012, ROSE, 5, closed=True)
    # cabin
    g.box(T(0, -.9, FLOOR + .01), (4.4, 6.6, .03), GRIP)
    for x in (-.7, .7):
        g.wire([(x, -3.6, FLOOR + .035), (x, 2.4, FLOOR + .035)], .012, ROSE, 5)
    for q in (-3.2, -1.7, 1.5):
        pts = [tuple(shell(np.array(q), np.array(t), .935)) for t in np.linspace(-.12, math.pi + .12, 15)]
        g.wire(pts, .055, PORCELAIN, 6)
    g.wire([(x, q, 1.55) for x, q in ((-.55, -.9), (-.55, 2.2))], .05, PALE, 5)
    g.wire([(x, q, 1.55) for x, q in ((.55, -.9), (.55, 2.2))], .05, PALE, 5)
    B = [(-2.05 + .10 * abs(q) ** 1.5, q) for q in np.linspace(-1.9, 1.9, 9)]      # one long shared bench, for those who come along
    g.grid([[(x - .30, q, FLOOR + .40), (x + .30, q, FLOOR + .42), (x + .32, q, FLOOR + .47), (x - .30, q, FLOOR + .50)] for x, q in B], PORCELAIN, wrap_v=True, caps=(True, True))
    g.grid([[(x - .24, q, FLOOR + .495), (x + .27, q, FLOOR + .48), (x + .27, q, FLOOR + .50), (x - .24, q, FLOOR + .52)] for x, q in B], BLACK, wrap_v=True, caps=(True, True))
    for q in (-1.4, 0, 1.4):
        g.lathe(T(-2.0, q, FLOOR), [(0, .15), (.06, .06), (.41, .09)], PORCELAIN, n=12)
    for x in (-1.1, 0, 1.1):                          # aft: air and power, behind three smooth lockers
        g.box(T(x, 2.42, FLOOR + .95), (.98, .42, 1.8), PORCELAIN, .10)
        g.wire([(x + .06 * math.sin(4 * z), 2.20, FLOOR + z) for z in np.linspace(.2, 1.7, 7)], .008, BLACK, 4)
    g.wire([(1.95, 1.45, FLOOR + .9), (1.95, 1.45, FLOOR + 1.75)], .022, METAL, 6)
    g.wire([(1.95, -1.35, FLOOR + .9), (1.95, -1.35, FLOOR + 1.75)], .022, METAL, 6)
    g.obj("Cabin", root)
    m = T(0, -2.55, FLOOR + .02)
    rooms.seat("Rest_01", root, m, True, .62)
    empty("Seat_01", root, m @ T(0, -.40, 0), .4)

    # the carrying ring: high over the door, low on the far side; it holds the thrusters and the shield
    N = 72
    t = np.linspace(0, 2 * np.pi, N, endpoint=False)
    RX, RY = 4.55, 6.15
    lift = lambda t: .95 + 1.45 * np.cos(t)
    cen = lambda t: np.stack([RX * np.cos(t) + .20, RY * np.sin(t), lift(t)], -1)
    g = Geo()
    prof = [(-.30, -.10), (-.26, .10), (0, .17), (.26, .10), (.30, -.10), (0, -.17)]
    rows = []
    for q in t:
        c = cen(q)
        o = np.array([math.cos(q) / RX, math.sin(q) / RY, 0])
        o /= np.linalg.norm(o)
        tw = .5 * q                                   # half a turn on the way round, like the great ship
        u = o * math.cos(tw) + np.array([0, 0, 1]) * math.sin(tw)
        v = -o * math.sin(tw) + np.array([0, 0, 1]) * math.cos(tw)
        wide = 1 + .5 * math.cos(q / 2) ** 2
        rows.append([c + u * a_ * wide + v * b_ for a_, b_ in prof])
    n = len(prof)
    v = np.array(rows).reshape(-1, 3)
    f = [(i * n + k, i * n + (k + 1) % n, ((i + 1) % N) * n + ((k + 1) + (n // 2 if i == N - 1 else 0)) % n, ((i + 1) % N) * n + (k + (n // 2 if i == N - 1 else 0)) % n) for i in range(N) for k in range(n)]
    g.add(v, f, [BLACK if (j % n) in (2, 5) and False else PORCELAIN for j in range(len(f))])
    for a0 in (35, 145, 215, 325):                    # arms from the body
        q = math.radians(a0)
        c = cen(q)
        s = np.sign(c[0])
        b = (side_x(c[1] * .62, .35) * s * .97, c[1] * .62, .35)
        mid_ = ((b[0] + c[0]) / 2 + .1 * s, (b[1] + c[1]) / 2, (b[2] + c[2]) / 2 + .10)
        g.wire([b, mid_, tuple(c)], [.34, .19, .16], PORCELAIN, 10)
    jets = []
    for a0 in (20, 70, 110, 160, 200, 250, 290, 340):
        q = math.radians(a0)
        c = V(cen(q)) 
        o = V((math.cos(q), math.sin(q), 0))
        g.ball(T(*c), (.40, .40, .26), PORCELAIN, 14, 8)
        for d in (V((0, 0, 1)), V((0, 0, -1)), V((0, 1 if c.y > 0 else -1, 0)), V((1 if c.x > 0 else -1, 0, 0))):
            p = c + d * (.20 if abs(d.z) else .33)
            g.lathe(aim(p, d), [(-.06, .06), (.10, .10), (.10, .08), (.0, .05)], [METAL, METAL, BLACK], (None, BLACK), 10)
            jets.append((p + d * .12, d))
    for a0 in (0, 90, 180, 270):
        c = V(cen(math.radians(a0)))
        shield_node(g, frame(c + V((0, 0, .14)), (1, 0, 0), (0, 1, 0), (0, 0, 1)), .22)
    for x, q, mat in ((1, 0, RED), (-1, 180, GREEN)):
        c = V(cen(math.radians(q))) + V((x * .42, 0, 0))
        g.lathe(aim(c, (x, 0, 0)), [(-.1, .08), (.06, .07), (.10, .03)], [BLACK, mat], (None, mat), 10)
    g.obj("Ring", root, angle=50)
    for i, (p, d) in enumerate(jets):
        facing(f"RCS_{i + 1:02d}", root, p, d, (0, 1, 0) if abs(d.z) else (0, 0, 1), .2)

    # drive: one black well in the stern
    E = aim((0, 4.95, .05), (0, 1, 0), (0, 0, 1))
    g = Geo()
    g.lathe(E, [(-.9, 1.62), (.15, 1.36), (.62, 1.18), (.70, 1.06), (.62, .96), (.1, .92)], [PORCELAIN, PORCELAIN, PORCELAIN, BLACK, BLACK], (None, BLACK), 36, sy=.82)
    for i in range(8):
        g.box(E @ R(45 * i, "Z") @ T(.62, 0, .16), (.50, .05, .22), METAL)
    g.lathe(E, [(.1, .34), (.42, .28), (.42, .2), (.2, .16)], [METAL, METAL, BLACK], (None, None), 20)
    for i in range(7):                                # heat fins above it
        z = 1.42 - .02 * i
        q = 2.75 + .24 * i
        top = float(shell(np.array(q), np.array(math.pi / 2))[2])
        g.wire([(x, q, top - .02 - .10 * x * x) for x in np.linspace(-1.0, 1.0, 7)], .045, PORCELAIN, 5)
        g.wire([(x, q + .12, top - .05 - .10 * x * x) for x in np.linspace(-.9, .9, 7)], .03, EMBER, 4)
    g.lathe(aim((0, 5.2, 1.05), (0, .7, .7)), [(-.1, .10), (.05, .08), (.09, .03)], [BLACK, WHITE], (None, WHITE), 10)
    g.obj("Drive", root)
    g = Geo()
    g.lathe(None, [(0, .80), (.08, .70), (.08, .46), (0, .38)], ROSE, (None, None), 32, sy=.82)
    glow = inst("Drive_Glow", g.mesh("Drive_Glow"), root, E @ T(0, 0, .12))
    animate(glow, "Drive_Ignite", "scale", [(1, (.7, .7, .3)), (16, (.85, .85, .8)), (40, (1, 1, 4.5)), (55, (1, 1, 3.4))])
    facing("Main_01", root, (0, 5.7, .05), (0, 1, 0))
    # a soft light under the bow, the only thing it does that could be called asking
    g = Geo()
    g.lathe(aim((2.55, .05, 1.42), (1, 0, -.9)), [(-.08, .20), (.04, .17), (.05, .12)], [PORCELAIN, BLACK], (None, PALE), 18)
    docking_collar(g, T(0, 1.15, 1.93), .5)
    g.obj("Fittings", root)
    facing("Port_01", root, (0, 1.15, 1.93), (0, 0, 1), (0, -1, 0))
    facing("Port_02", root, (0, 0, -2.0), (0, 0, -1), (0, -1, 0))

    # door that becomes the way in
    hinge = V((side_x(0, FLOOR) - .05, 0, FLOOR))
    piv = empty("Hatch_Hinge", root, Matrix.Translation(hinge), .3)
    g = Geo()
    zs, ys = np.linspace(FLOOR + .03, z1 - .03, 9), np.linspace(y0 + .03, y1 - .03, 9)
    out = np.array([[(side_x(q, z) + .005, q, z) for q in ys] for z in zs]) - np.array(hinge)
    inn = out - np.array([.12, 0, 0])
    k = len(g.f)
    rim = lambda A: np.concatenate([A[0], A[1:, -1], A[-1, -2::-1], A[-2:0:-1, 0]])
    g.grid(out, PORCELAIN, orient=False)
    g.look(k, (50, 0, 0))
    k = len(g.f)
    g.grid(inn, GRIP, orient=False)
    g.look(k, (-50, 0, 0))
    k = len(g.f)
    g.grid([rim(out), rim(inn)], PORCELAIN, wrap_v=True, orient=False)
    g.look(k, (0, 0, 1), False)
    for j in range(1, 8):
        g.wire([tuple(p - np.array([.012, 0, 0])) for p in inn[j, 1:-1]], .016, BLACK, 4)
    for j in (0, -1):
        g.wire([tuple(p - np.array([.02, 0, 0])) for p in inn[:, j]], .014, ROSE, 4)
    g.obj("Hatch", piv, angle=40)
    q0 = piv.matrix_basis.to_quaternion()
    animate(piv, "Hatch_Open", "rotation_quaternion", [(1, q0), (12, Matrix.Rotation(math.radians(6), 3, "Y").to_quaternion()), (75, Matrix.Rotation(math.radians(109), 3, "Y").to_quaternion())])
    collider("Collision_Hatch", piv, [tuple(p) for p in out[::4, ::4].reshape(-1, 3)] + [tuple(p) for p in inn[::4, ::4].reshape(-1, 3)])
    # three feet that press out of the skin
    for i, (x, q) in enumerate(((0, -3.3), (-1.6, 2.4), (1.6, 2.4))):
        top = -H * float(taper(q)) * (1 - abs(x / W / float(taper(q))) ** P) ** (1 / P)
        g = Geo()
        g.lathe(None, [(0, .42), (.05, .46), (.12, .34), (.20, .13)], [BLACK, PORCELAIN, PORCELAIN], n=20)
        g.lathe(None, [(.16, .10), (.95, .10)], METAL, n=12)
        ob = g.obj(f"Foot_{i + 1}", root)
        ob.location = (x, q, -1.82)
        up_ = V((x, q, top + .02))
        animate(ob, "Gear_Deploy", "location", [(1, up_), (40, V((x, q, -2.0)))])
        ob.location = up_
        g = Geo()
        g.lathe(T(x, q, top), [(-.02, .54), (.05, .52), (.05, .47)], [BLACK, BLACK], (None, None), 24)
        g.obj(f"Foot_Well_{i + 1}", root)
        collider(f"Collision_Foot_{i + 1}", ob, box_points((0, 0, .1), (.8, .8, .2)))
    empty("Entry_01", root, T(1.9, .05, FLOOR) @ R(90, "Z"), .4)
    # collision: open cabin inside slabs of hull
    for name, c, s in (("Floor", (0, 0, -1.45), (4.6, 9.0, .6)), ("Roof", (0, .3, 1.80), (3.6, 7.6, .3)), ("Stern", (0, 3.9, 0), (3.6, 2.4, 2.8)), ("Side", (-2.75, 0, .2), (.35, 7.0, 2.6)),
                       ("DoorFore", (2.55, -2.2, .2), (.5, 2.1, 2.6)), ("DoorAft", (2.55, 2.2, .2), (.5, 1.9, 2.6)), ("DoorTop", (2.4, .05, 1.42), (.6, 2.4, .55)), ("Bow", (0, -4.7, -.6), (2.6, 1.0, 1.2))):
        collider(f"Collision_{name}", root, box_points(c, s))
    for i in range(12):
        q = np.linspace(t[0] + i * math.pi / 6, i * math.pi / 6 + math.pi / 6, 2)
        collider(f"Collision_Ring_{i + 1:02d}", root, [tuple(cen(a_) + np.array([dx, dy, dz])) for a_ in q for dx in (-.35, .35) for dy in (-.3, .3) for dz in (-.3, .3)])
    n = triangles(root)
    print(f"BUILD every_courtesy triangles {n:,}", "OK" if 6000 <= n <= 20000 else "CHECK LIMIT")
    check_propulsion(root, 4)
    box = np.array([tuple(p) for p in corners(visible_meshes(root))])
    print("CHECK craft box", box.min(0).round(2), box.max(0).round(2))
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "every_courtesy.blend"))
    export("every_courtesy.glb", root)


if __name__ == "__main__":
    if not PICK or "glb" in PICK:
        build()
    if PICK and wanted("6_craft"):
        fresh()
        root = bring_in("every_courtesy.glb")
        only("Hatch_Open", "Gear_Deploy")
        bpy.context.scene.frame_set(80)
        st = Stage(lens=60)
        st.point((0, 0, .9), 260, (1, .86, .82), .5)
        st.key.data.energy, st.rim.data.energy = 2.4, .9
        st.frame_up((.85, -.9, .38), (.95, -.75, .55), (-.9, .5, .15), corners([o for o in visible_meshes(root)]), .06)
        st.shoot("6_craft")
    if PICK and wanted("7_launch"):
        fresh()
        ship = bring_in("unanimous.glb")
        craft = bring_in("every_courtesy.glb")
        only("BayDoor_04_Open")
        bpy.context.scene.frame_set(60)
        d = bpy.data.objects
        rest, app = d["Dock_04_Rest"].matrix_world, d["Dock_04_Approach"].matrix_world.translation
        out = (app - rest.translation).normalized()
        craft.matrix_world = Matrix.Translation(rest.translation + out * 44) @ rest.to_3x3().to_4x4() @ R(180, "Z")
        st = Stage(lens=42)
        up = rest.to_3x3() @ V((0, 0, 1))
        side = out.cross(up)
        eye = rest.translation + out * 84 + side * 24 + up * 11
        st.light(tuple(out + up * .8 - side * .5), tuple(-side + up * .2), tuple(out))
        st.area(rest.translation + up * 9 + out * 2, rest.translation, 5000, (20, 14))
        st.look_from(eye, rest.translation + out * 18 + up * 1, 36, up)
        st.shoot("7_launch")
