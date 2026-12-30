"""Builds the rooms aboard Unanimous, each its own walkable .glb with the floor at z = 0 and forward along -Y.

    python ../tools/run_blender.py build_rooms.py bridge | engine | hall | airlock      one room, model only
    python ../tools/run_blender.py build_rooms.py 12 14 62 final                        named pictures from the saved models

unanimous_bridge.glb        the Quorum, where the ship thinks. Nobody sits at its center and nobody faces anybody.
unanimous_engine_room.glb   the Pulse, inside the Seam: a loop like the ship itself turning in the arms of its field coils
unanimous_medical_bay.glb   the Welcome, the hall where newcomers are joined
unanimous_airlock.glb       both crew airlocks with inner doors and a finished stretch of passage
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hull
from kit import *

QUORUM_XYZ = tuple(hull.place(1.50, 46)[:3, 3] + np.array([0, 2.5, -4.0]))      # same place as in build_ship.py
RIBS = [-90, -64, -38, -12.5, 12.5, 38, 64, 90]
PALE = GLASS = GRIP = 0


def start(seed=5):
    global PALE, GLASS, GRIP
    fresh(seed)
    bpy.data.materials["Wet black"].node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = .10
    PALE = add_mat(material("Room light", (1, .95, .93), 0, .5, 1.6, (1, .90, .88)))
    GLASS = add_mat(material("Window glass", (.80, .78, .80), 0, .03, alpha=.06, both=True))
    GRIP = add_mat(material("Floor", (.20, .19, .195), .15, .30))


def ell(rx, ry, a, z=0.0):
    a = np.radians(np.asarray(a, float))
    return np.stack([rx * np.sin(a), -ry * np.cos(a), np.broadcast_to(z, a.shape)], -1)


def seat(name, parent, M, desk=True, reach=.60):
    """A rest: one poured shell with a black cushion, two arms with palm pads, and a floating leaf of black glass."""
    g = Geo()
    prof = [(.30, .415), (.18, .44), (0, .45), (-.16, .445), (-.235, .52), (-.27, .72), (-.30, .98), (-.33, 1.24), (-.33, 1.42)]
    wide = [.20, .25, .27, .27, .27, .27, .25, .20, .11]
    for off, mat, k in ((0, PORCELAIN, 1.0), (.018, BLACK, .80)):
        rows = []
        for i, ((y, z), w) in enumerate(zip(prof, wide)):
            a, b = prof[max(i - 1, 0)], prof[min(i + 1, len(prof) - 1)]
            t = np.array([b[0] - a[0], b[1] - a[1]])
            t /= np.linalg.norm(t)
            n = np.array([t[1], -t[0]])               # out of the back of the shell
            n = -n if n[1] < 0 and i < 4 else n
            s = np.linspace(-1, 1, 9)
            th = .055 if not off else .02
            top = [(x * w * k, -(y - 0) + (-n[0]) * 0 - 0, z + .05 * abs(x) ** 3 * (1 if i < 4 else 0)) for x in s]
            lift = np.array([0, n[0], -n[1]]) if i < 4 else np.array([0, -t[1], t[0]])
            up = V((0, 0, 1)) if i < 3 else V((0, -t[1], -t[0] * 0)).normalized() if i > 4 else V((0, -.7, .7))
            front = [V(p) + up * (off + .012) for p in top]
            back = [V(p) - up * th for p in top[::-1]]
            rows.append(front + back)
        g.grid(rows, mat, wrap_v=True, caps=(True, True))
    g.lathe(T(0, .05, 0), [(0, .24), (.03, .22), (.07, .07), (.30, .06), (.40, .15)], PORCELAIN, n=20)
    for s_ in (-1, 1):
        g.wire([(s_ * .20, .10, .40), (s_ * .33, .10, .50), (s_ * .345, .02, .655), (s_ * .335, -.20, .665), (s_ * .32, -.32, .650)], [.03, .034, .036, .036, .028], PORCELAIN, 8)
        g.slab(T(s_ * .335, -.16, .698), oval(.07, .22, 2.6, 16), 0, .012, BLACK, .006)
        g.slab(T(s_ * .335, -.16, .698), oval(.016, .12, 2, 10), .011, .015, ROSE, .002, bottom=False)
    if desk:
        top = R(-8, "X")
        m = T(0, -reach, .775) @ top
        g.slab(m, oval(.92, .34, 3.2, 28), -.022, .012, PORCELAIN, .01)
        g.slab(m, oval(.84, .27, 3.2, 28), .011, .016, BLACK, .003, bottom=False)
        for k in range(5):                            # slow lines of thought where other people have buttons
            x = np.linspace(-.36, .36, 14)
            y = .035 * np.sin(x * 9 + k) * (1 - (x / .38) ** 2) - .08 + .04 * k
            g.wire([m @ V((a, b, .018)) for a, b in zip(x, y)], .0016, ROSE if k % 2 else PALE, 4)
        for s_ in (-1, 1):
            g.slab(m, oval(.13, .17, 2.4, 18, s_ * .30, -.015), .015, .022, DIM, .004, bottom=False)
        g.wire([(0, -.05, .03), (0, -reach * .72, .06), (0, -reach * .98, .32), (0, -reach, .76)], [.05, .04, .032, .028], PORCELAIN, 8)
    return g.obj(name, parent) if M is None else inst(name, g.mesh(name), parent, M)


def doors(root, tag, M, w=1.9, h=2.55, clip="Door_01_Open"):
    """Two leaves that part along one soft curve. M: X across, Y through the wall, Z up, origin on the sill."""
    for s in (-1, 1):
        slide = empty(f"DoorSlide_{tag}_{'A' if s > 0 else 'B'}", root, M, .3)
        z = np.linspace(0, h, 9)
        edge = .16 * np.sin(z / h * 2 * math.pi)
        pts = [(e, q) for e, q in zip(edge, z)] + [(s * (w / 2 + .12), h), (s * (w / 2 + .12), 0)]
        g = Geo()
        m = frame((0, 0, 0), (1, 0, 0), (0, 0, 1), (0, -1, 0))
        g.slab(m, pts, -.06, .06, PORCELAIN, .01)
        for d in (-.064, .064):
            g.wire([(e + s * .05, d, q) for e, q in zip(edge, z)], .012, ROSE, 5)
        g.obj(f"Door_{tag}_{'A' if s > 0 else 'B'}", slide)
        collider(f"Collision_Door_{tag}_{'A' if s > 0 else 'B'}", slide, box_points((s * w / 4, 0, h / 2), (w / 2 + .06, .16, h)))
        to = slide.location + M.to_3x3() @ V((s * (w / 2 + .16), 0, 0))
        animate(slide, clip, "location", [(1, slide.location.copy()), (28, to)])


def doorway(g, M, w=1.9, h=2.55, deep=.5, mat=PORCELAIN):
    """Rounded frame standing proud of a wall on both sides, with a guide line and a dark sill."""
    ring = lambda k, y: [M @ V((x, y, z)) for x, z in ((-w / 2 - k, 0), (-w / 2 - k, h * .8), (-w / 2 * .8 - k, h + k * .8), (0, h + k), (w / 2 * .8 + k, h + k * .8), (w / 2 + k, h * .8), (w / 2 + k, 0))]
    rows = [ring(0, -deep / 2), ring(.14, -deep / 2 - .05), ring(.34, -deep / 2 + .02), ring(.34, deep / 2 - .02), ring(.14, deep / 2 + .05), ring(0, deep / 2)]
    g.grid(rows, mat, wrap_u=True)
    for y in (-deep / 2 - .055, deep / 2 + .055):
        g.wire(ring(.09, y), .012, ROSE, 5)
    g.box(M @ T(0, 0, .01), (w, deep, .04), BLACK)


def passage(root, name, M, w=2.4, h=2.9, long=5.0, sides=((-1, 0), (1, 0))):
    """Finished stretch of corridor beyond a door, closed at its far end by another."""
    g = Geo()
    n = np.array([(-w / 2, 0), (-w / 2 - .12, h * .45), (-w / 2 + .10, h * .86), (0, h), (w / 2 - .10, h * .86), (w / 2 + .12, h * .45), (w / 2, 0)])
    rows = [[M @ V((x, y, z)) for x, z in n] for y in np.linspace(.2, long, 7)]
    mid = M @ V((0, long / 2, h / 2))
    g.sheet(rows, PORCELAIN, mid)
    g.sheet([[M @ V((x, y, 0)) for x in (-w / 2, -.3, .3, w / 2)] for y in (.0, long)], [GRIP, BLACK, GRIP], mid)
    for y in np.linspace(1.0, long - .8, 4):
        g.wire([M @ V((x * .97, y, z * .985)) for x, z in n], .05, SHADE, 6)
    for s in (-1, 1):
        g.wire([M @ V((s * (w / 2 - .02), y, .06)) for y in (.3, long - .1)], .018, ROSE, 5)
        g.wire([M @ V((s * (w / 2 - .02), y, 1.0)) for y in (.6, long - .5)], .022, METAL, 6)
        for y in (.6, long / 2, long - .5):
            g.tube(M @ V((s * (w / 2 - .02), y, 1.0)), M @ V((s * (w / 2 + .1), y, 1.0)), .018, METAL, 5)
    g.wire([M @ V((0, y, h - .06)) for y in (.5, long - .4)], .035, PALE, 6)
    end = M @ T(0, long, 0)
    g.slab(end @ R(90, "X"), [(x, z) for x, z in n], -.02, .1, SHADE)
    doorway(g, end @ T(0, -.12, 0), 1.7, 2.3, .16)
    g.slab(end @ T(0, -.05, 0) @ R(90, "X"), rect(0, 1.15, 1.7, 2.3), 0, .05, PORCELAIN)
    g.wire([end @ V((.12 * math.sin(z * 2.7), -.12, z)) for z in np.linspace(.05, 2.25, 9)], .010, BLACK, 5)
    g.obj(name, root)
    for tag, c, s in (("Floor", (0, long / 2, -.1), (w, long, .2)), ("WallA", (w / 2 + .15, long / 2, h / 2), (.3, long, h)), ("WallB", (-w / 2 - .15, long / 2, h / 2), (.3, long, h)),
                      ("End", (0, long + .1, h / 2), (w, .3, h)), ("Roof", (0, long / 2, h + .1), (w, long, .2))):
        collider(f"Collision_{name}_{tag}", root, box_points(c, s), M)


def finish_room(root, path, limit=60000):
    n = triangles(root)
    mats = {s.material.name for o in visible_meshes(root) for s in o.material_slots}
    print(f"BUILD {path} triangles {n:,} materials {len(mats)}", "OK" if n <= limit else "OVER")
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, path.replace(".glb", ".blend")))
    export(path, root)


# ---------------------------------------------------------------- the Quorum
def quorum():
    start()
    root = empty("Unanimous_Quorum", None)
    RX, RY, BACK, H, SILL = 17.0, 10.5, 8.0, 7.9, .62
    mid = (0, 0, 3.5)
    front, rear = np.linspace(-90, 90, 49), np.linspace(90, 270, 49)
    top = 8.3
    g = Geo()                                         # floor: black, still, with one pale walk round it
    for r0, r1, mat in ((0, .40, BLACK), (.40, .412, ROSE), (.412, .80, BLACK), (.80, 1.0, GRIP)):
        for a, ry in ((front, RY), (rear, BACK)):
            g.sheet([ell(RX * r0, ry * r0, a, .0), ell(RX * r1, ry * r1, a, .0)], mat, mid)
    # front: low sill, then glass between heavy ribs, then the brow
    g.sheet([ell(RX - .9, RY - .9, front, 0), ell(RX - .55, RY - .55, front, .10), ell(RX - .42, RY - .42, front, SILL - .06), ell(RX - .2, RY - .2, front, SILL), ell(RX + .4, RY + .4, front, SILL)],
            PORCELAIN, (0, 0, 4))
    g.sheet([ell(RX + .4, RY + .4, front, H - .5), ell(RX - .1, RY - .1, front, H - .45), ell(RX - .5, RY - .5, front, H), ell(RX - 1.4, RY - 1.2, front, top)], PORCELAIN, (0, 0, 3))
    # back wall, folded like one sheet round the niches
    fold = lambda a, k: ell(RX - .5 - k * .55 * (np.cos(np.radians((a - 180) * 6)) * .5 + .5), BACK - .5 - k * .55 * (np.cos(np.radians((a - 180) * 6)) * .5 + .5), a)
    rows = []
    for z, k in ((0, 0), (.4, .2), (2.2, 1), (4.5, 1), (7.0, .6), (top, 0)):
        p = fold(rear, k)
        p[:, 2] = z
        rows.append(p)
    gap = np.abs(rear - 180) < 6.0                    # the way in
    lo = np.array(rows)
    for keep in (rear <= 180 - 5.6, rear >= 180 + 5.6):
        g.sheet(lo[:, keep], PORCELAIN, mid)
    hole = np.abs(rear - 180) <= 7.6
    up = lo[:, hole].copy()
    up = up[2:]
    up[0, :, 2] = 2.95
    g.sheet(up, PORCELAIN, mid)
    # ceiling: petals between ribs, rising to a ring over the middle
    allr = np.concatenate([front, rear[1:]])
    outer = np.concatenate([ell(RX - 1.4, RY - 1.2, front, top), fold(rear, 0)[1:]])
    outer[:, 2] = top
    rows = []
    for k in np.linspace(0, 1, 8):
        p = outer.copy()
        p[:, :2] *= 1 - k * .80
        p[:, 2] = top + 2.2 * math.sin(k * math.pi / 2)
        rows.append(p)
    g.sheet(rows, SHADE, mid)
    for i, q in enumerate(RIBS + [115, 140, 220, 245]):       # ribs run from the sill, up the glass and over
        glass = abs(q) <= 90
        base = ell(RX, RY if glass else BACK, np.array([q]))[0]
        P = []
        if glass:
            for z in np.linspace(SILL, H - .3, 6):
                P.append((base[0] * 1.004, base[1] * 1.004, z))
        else:
            for z in np.linspace(.0, H - .3, 6):
                P.append((base[0] * .95, base[1] * .93, z))
        for k in np.linspace(.06, 1, 9):
            P.append((base[0] * .93 * (1 - k * .80), base[1] * .93 * (1 - k * .80), top - .12 + 2.2 * math.sin(k * math.pi / 2)))
        g.wire(P, [.21] * 6 + list(np.linspace(.22, .12, 9)), PORCELAIN, 8)
    g.wire(ell(RX + .10, RY + .10, front, 5.55), .055, BLACK, 6)            # one slim transom, above every eye line
    for q in [(a + b) / 2 for a, b in zip(RIBS[:-1], RIBS[1:]) if a + b]:              # slim bars halve every pane but the one dead ahead
        p = ell(RX + .12, RY + .12, np.array([q]))[0]
        g.wire([(p[0], p[1], z) for z in (SILL, H - .4)], .05, BLACK, 6)
    c = ell(RX * .20, RY * .20, np.arange(0, 360, 6), top + 2.15)
    g.wire(c, .22, PORCELAIN, 8, closed=True)
    g.wire(c * [.9, .9, 1], .05, ROSE, 6, closed=True)
    for a, ry in ((front, RY), (rear, BACK)):         # hidden light at the foot of the walls and under the brow
        g.wire(ell(RX - 1.05, ry - 1.05, a, .03), .03, ROSE, 5)
    g.wire(ell(RX - 1.5, BACK - 1.3, rear, top - .10), .07, PALE, 6)
    for q in (128, 152, 208, 232):                    # vents, one under each fold
        p = ell(RX - 1.18, BACK - 1.18, np.array([q]))[0]
        m = aim((p[0], p[1], .55), (-p[0], -p[1] * 2, 0), (0, 0, 1))
        for k in range(4):
            g.slab(m @ T(0, -.12 + .08 * k, .25), oval(1.1, .028, 3, 12), 0, .02, BLACK, .003, bottom=False)
    # grab rail along the window, at hand height and clear of the eye
    for a0, a1 in ((-86, -14), (14, 86)):
        P = ell(RX - 1.0, RY - 1.0, np.linspace(a0, a1, 16), 1.0)
        g.wire(P, .026, METAL, 6)
        for p in P[::3]:
            g.tube(p, (p[0] * 1.035, p[1] * 1.05, .58), .02, METAL, 5)
    M = T(0, BACK - .62, 0)
    doorway(g, M, 1.9, 2.55, .7)
    g.obj("Quorum_Room", root, angle=40)
    w = Geo()
    w.sheet([ell(RX + .28, RY + .28, front, SILL), ell(RX + .28, RY + .28, front, H - .5)], GLASS, mid)
    w.obj("Quorum_Glass", root)
    doors(root, "01", M)
    passage(root, "Passage_01", T(0, BACK - .3, 0))

    # what the ship thinks with: a black body hanging over a black pool, threads between them, nothing anyone could call a face
    g = Geo()
    g.lathe(T(0, 0, 0), [(-.02, 2.7), (.16, 2.6), (.20, 2.42), (.10, 2.3)], [PORCELAIN, PORCELAIN, ROSE], (None, BLACK), 64)
    g.lathe(T(0, 0, 0), [(6.5, .08), (6.62, .55), (7.0, 1.10), (7.6, 1.42), (8.3, 1.30), (9.2, .62), (10.4, .28)], BLACK, n=48)
    g.lathe(T(0, 0, 0), [(8.45, 1.27), (8.55, 1.35), (8.65, 1.27), (8.62, 1.15)], PORCELAIN, (None, None), 48)
    g.obj("Mind_Body", root, angle=60)
    for i, (r, n, z0, deg) in enumerate(((2.05, 26, .16, 360), (1.45, 18, .16, -360), (.8, 10, .16, 360))):
        ring = empty(f"Mind_Threads_{i + 1}", root, None, .5)
        g = Geo()
        for k in range(n):
            a = 2 * math.pi * k / n
            low, high = r * (1 + .05 * math.sin(3 * a)), r * .42
            z = np.linspace(.18, 7.0 - .25 * i, 6)
            u = (z - z[0]) / np.ptp(z)
            P = [((low + (high - low) * q ** .6) * math.cos(a + .5 * q), (low + (high - low) * q ** .6) * math.sin(a + .5 * q), h) for q, h in zip(u, z)]
            g.wire(P, .006, ROSE if k % 3 == 0 else METAL, 3)
            g.ball(T(*P[1 + (k * 3 + i) % 4]), (.022, .022, .07), PALE if k % 2 else ROSE, 6, 4)
        g.obj(f"Mind_ThreadSet_{i + 1}", ring, angle=70)
        animate(ring, "Quorum_Think", "rotation_euler", [(1, (0, 0, 0)), (301, (0, 0, math.radians(deg / 1 if i != 1 else deg)))], False)

    # places: two by the glass that steer, four along the back, three to stand
    spots = [(-4.2, -5.6, 0), (4.2, -5.6, 0), (-9.6, 1.2, 0), (-5.6, 3.9, 0), (5.6, 3.9, 0), (9.6, 1.2, 0)]
    shape = None
    dais = 0
    for i, (x, y, turn) in enumerate(spots):
        lift = 0 if y < 0 else .36
        m = T(x, y, lift) @ R(turn, "Z")
        if shape is None:
            shape = seat("Rest_01", root, m).data
        else:
            inst(f"Rest_{i + 1:02d}", shape, root, m)
        empty(f"Seat_{i + 1:02d}", root, m @ T(0, -.40, 0), .4)
        collider(f"Collision_Rest_{i + 1:02d}", root, box_points((0, .06, .7), (.72, .62, 1.4)), m)
        collider(f"Collision_Leaf_{i + 1:02d}", root, box_points((0, -.62, .4), (.92, .34, .78)), m)
        if lift:
            dais += 1
            g = Geo()
            g.slab(T(x, y - .1, 0), oval(3.4, 3.2, 3, 32), 0, lift, PORCELAIN, .10, bottom=False)
            g.slab(T(x, y - .1, 0), oval(2.9, 2.7, 3, 32), lift - .001, lift + .004, GRIP, .02, bottom=False)
            g.slab(T(x, y - .1 - 1.85, 0), oval(1.6, .7, 3, 20), 0, lift / 2, PORCELAIN, .05, bottom=False)
            g.obj(f"Dais_{dais:02d}", root)
            collider(f"Collision_Dais_{dais:02d}", root, box_points((x, y - .1, lift / 2), (3.2, 3.0, lift)))
    g = Geo()
    for i, (x, y, yaw) in enumerate(((0, -8.0, 0), (-12.2, -4.6, -40), (12.2, -4.6, 40))):
        empty(f"Stand_{i + 1:02d}", root, T(x, y, 0) @ R(yaw, "Z"), .4)
        g.lathe(T(x, y, 0), [(.0, .62), (.012, .60)], PORCELAIN, (None, BLACK), 40)
        g.torus(T(x, y, .012), .50, .010, ROSE, 40, 4)
    g.obj("Standing_Marks", root)

    for i, (a, b) in enumerate(zip(RIBS[:-1], RIBS[1:])):     # shutters rise out of the sill and lock under the brow
        g = Geo()
        q = np.linspace(a + 1.0, b - 1.0, 9)
        rows = [ell(RX + .62, RY + .62, q, z) for z in (0, H - .9)] + [ell(RX + .52, RY + .52, q, z) for z in (H - .9, 0)]
        g.grid(rows, PORCELAIN, wrap_u=True)
        for z in (1.6, 3.4, 5.2):
            g.wire(ell(RX + .50, RY + .50, q, z), .02, BLACK, 4)
        ob = g.obj(f"Shutter_{i + 1}", root)
        ob.location.z = -(H - .1)
        animate(ob, "Shutters_Close", "location", [(1 + 4 * abs(i - 3), (0, 0, -(H - .1))), (46 + 4 * abs(i - 3), (0, 0, SILL - .1))])
    empty("Ship_Origin", root, V([-c for c in QUORUM_XYZ]), 5)
    empty("Entry_01", root, T(0, BACK - 1.8, 0), .4)
    empty("Interact_01", root, T(0, -2.7, .3), .4)
    collider("Collision_Floor", root, [(*p[:2], z) for p in np.vstack([ell(RX, RY, front), ell(RX, BACK, rear)])[::4] for z in (-.3, 0)])
    ring = np.vstack([ell(RX - .5, RY - .5, front), ell(RX - .8, BACK - .8, rear)[1:]])[::6]
    ring = np.vstack([ring, ring[:1]])
    for i, (p, q) in enumerate(zip(ring[:-1], ring[1:])):
        if min(abs(p[0]), abs(q[0])) < 3.4 and p[1] > 0:
            continue
        o = np.array([1.05, 1.09, 1])
        collider(f"Collision_Wall_{i + 1:02d}", root, [(*(r * o if far else r)[:2], z) for r in (p, q) for far in (0, 1) for z in (0, 8.3)])
    for s in (-1, 1):
        collider(f"Collision_WallDoor_{'A' if s > 0 else 'B'}", root, box_points((s * 2.95, BACK - .7, 4.1), (3.9, .8, 8.2)))
    collider("Collision_WallDoor_Top", root, box_points((0, BACK - .6, 5.4), (2.2, .7, 5.6)))
    collider("Collision_Mind", root, [(2.7 * math.cos(a), 2.7 * math.sin(a), z) for a in np.arange(0, 6.2, .52) for z in (0, .2)])
    finish_room(root, "unanimous_bridge.glb", 90000)


# ---------------------------------------------------------------- the Pulse
def loop_band(scale, n=150, thin=.5):
    """The ship's own shape, small: used as the moving heart of its drive."""
    u = np.linspace(0, 2 * np.pi, n, endpoint=False)
    q = np.array([-1, -.9, -.5, .5, .9, 1])
    side = lambda U: hull.surface(U[:, None], q[None] * hull.half_width(U)[:, None]) * scale
    a, b = side(u), side(u + 2 * np.pi)
    ring = np.concatenate([a[:, :-1], b[:, :-1]], 1)
    r = ring.shape[1]
    f, m = [], []
    for i in range(n):
        j, s = (i + 1) % n, r // 2 if i == n - 1 else 0
        for k in range(r):
            f.append((i * r + k, i * r + (k + 1) % r, j * r + (k + 1 + s) % r, j * r + (k + s) % r))
            m.append(ROSE if k % 5 == 2 and False else BLACK)
    return ring.reshape(-1, 3), f, m


def engine_room():
    start()
    root = empty("Unanimous_Pulse", None)
    W, L, H, CZ = 22.0, 30.0, 17.0, 9.2               # room half open above and below its one machine
    g = Geo()
    n = 48
    a = np.linspace(0, 2 * np.pi, n, endpoint=False) + math.pi / n
    sect = lambda y, k=1.0: np.stack([W / 2 * k * np.sign(np.cos(a)) * np.abs(np.cos(a)) ** .55, np.full(n, y), H / 2 + H / 2 * k * np.sign(np.sin(a)) * np.abs(np.sin(a)) ** .55], 1)
    mid = (0, 0, H / 2)
    ys = np.linspace(-L / 2, L / 2, 13)
    g.sheet([sect(y) for y in ys], PORCELAIN, mid, wrap_v=True)
    for y in ys[1:-1]:                                # field coil frames: the same arches that cross the Seam outside
        g.grid([[*p] for p in ()] or [sect(y - .35, .995), sect(y - .28, .955), sect(y + .28, .955), sect(y + .35, .995)], SHADE, wrap_v=True)
    for k in range(6):
        t = a[(k * 8 + 4) % n]
        x, z = W / 2 * .965 * np.sign(np.cos(t)) * abs(np.cos(t)) ** .55, H / 2 + H / 2 * .965 * np.sign(np.sin(t)) * abs(np.sin(t)) ** .55
        for q in range(12):
            g.wire([(x, ys[q] + .5, z), (x, ys[q + 1] - .5, z)], .055, ROSE if k in (1, 4) else PALE, 5)
    for s in (-1, 1):                                 # end walls, thick rings round the conduit
        rows = []
        for r in (1.0, .72, .5, .34):
            p = sect(s * L / 2, 1.0)
            c = np.array([0, 0, CZ])
            t = np.arctan2(p[:, 2] - CZ, p[:, 0])
            circle = np.stack([2.6 * np.cos(t), np.full(n, s * L / 2), CZ + 2.6 * np.sin(t)], 1)
            k = (1 - r) / .66
            rows.append(p * (1 - k) + circle * k + np.array([0, -s * .5 * math.sin(k * math.pi), 0]))
        if s < 0:
            g.sheet(rows, PORCELAIN, mid, wrap_v=True)
        else:                                         # the way in is at deck level under the conduit
            P = np.array(rows)
            k0 = len(g.f)
            g.sheet(P, PORCELAIN, mid, wrap_v=True)
            v = np.vstack(g.v)
            keep = []
            for i in range(k0, len(g.f)):
                c = v[list(g.f[i])]
                bad = c[:, 0].min() < 1.3 and c[:, 0].max() > -1.3 and c[:, 2].min() < 4.4 and c[:, 2].max() < 8.0
                if not bad:
                    keep.append(i)
            g.f, g.m = g.f[:k0] + [g.f[i] for i in keep], g.m[:k0] + [g.m[i] for i in keep]
            g.box(T(0, L / 2 - .1, 6.0), (5.6, .5, 3.0), PORCELAIN, .2)
            for x in (-2.35, 2.35):
                g.box(T(x, L / 2 - .1, 2.9), (2.2, .5, 4.4), PORCELAIN, .2)
            g.box(T(0, L / 2 - .1, 4.85), (2.6, .5, 1.66), PORCELAIN, .1)
        # conduit: where the Seam's current comes in and goes out again
        prof = [(0, 2.65), (.3, 2.75), (.7, 2.3), (1.6, 2.1), (1.9, 1.7), (3.4, 1.45), (3.7, 1.0), (4.4, .7)]
        g.lathe(aim((0, s * L / 2, CZ), (0, -s, 0)), prof, [PORCELAIN, PORCELAIN, BLACK, METAL, BLACK, PORCELAIN, BLACK], (None, ROSE), 40)
        for k in range(8):
            t = math.radians(45 * k + 22)
            g.wire([(2.45 * math.cos(t), s * (L / 2 - .5), CZ + 2.45 * math.sin(t)), (2.0 * math.cos(t), s * (L / 2 - 2.2), CZ + 2.0 * math.sin(t)), (1.0 * math.cos(t), s * (L / 2 - 3.8), CZ + 1.0 * math.sin(t))], .10, METAL, 6)
    # lower floor
    D0, D1, IN = 1.6, 6.4, 6.3                        # deck heights, and how close the upper gallery comes to the machine
    g.box(T(0, 0, D0 - .2), (W - 3.0, L - .4, .4), GRIP, .05)
    g.slab(T(0, 0, D0), oval(9.4, 15.5, 3, 48), .0, .05, BLACK, .05, bottom=False)
    g.slab(T(0, 0, D0), oval(9.0, 15.1, 3, 48), .049, .06, SHADE, .02, bottom=False)
    for s in (-1, 1):                                 # heat leaves by finned manifolds down the walls and out toward the rim
        for k in range(5):
            y = -9.6 + 4.8 * k
            g.wire([(s * 3.4, y * .55, D0 + .1), (s * 5.4, y * .8, D0 + .55), (s * 8.4, y, D0 + .8), (s * 9.6, y, D0 + 1.6), (s * 9.9, y, D1 - .4)], .20, PORCELAIN, 10)
            for z in np.linspace(D0 + 2.0, D1 - .9, 7):
                g.lathe(T(s * 9.82, y, z), [(-.04, .20), (-.03, .44), (.03, .44), (.04, .20)], SHADE, n=16)
                g.lathe(T(s * 9.82, y, z + .22), [(-.03, .23), (.03, .23)], EMBER, n=12)
        # upper gallery, stairs and rails
        g.box(T(s * (IN + W / 2 - 1.0) / 2, 0, D1 - .12), (W / 2 - 1.0 - IN, L - 1.2, .24), GRIP, .04)
        g.box(T(s * (IN + .06), 0, D1 - .12), (.12, L - 1.2, .34), PORCELAIN, .03)
        g.wire([(s * (IN + .03), -L / 2 + .7, D1 - .30), (s * (IN + .03), L / 2 - .7, D1 - .30)], .025, ROSE, 5)
        for k in range(7):
            y = -12.6 + 4.2 * k
            g.wire([(s * IN, y, D1 - .2), (s * (IN + 1.8), y, D1 - .7), (s * 9.9, y, D1 - 2.4)], .10, PORCELAIN, 8)
        for ya, yb, k in ((-10.7, 4.3, 9), (6.0, L / 2 - .8, 6)):       # open where the crossing and the stair arrive
            rail(g, [(s * (IN + .10), y, D1) for y in np.linspace(ya, yb, k)])
        g.box(T(s * 5.4, 5.1, D1 - .12), (1.9, 1.7, .24), GRIP, .04)            # landing at the head of the stair
        rail(g, [(s * 6.3, 4.3, D1), (s * 4.55, 4.3, D1), (s * 4.55, 5.9, D1)])
        steps = 24
        for k in range(steps):                        # stair against the wall, at the entrance end
            z = D0 + (D1 - D0) * (k + 1) / steps
            g.box(T(s * 5.3, 12.9 - .30 * k, z - .03), (1.3, .34, .06), GRIP, .015)
        for x in (4.6, 6.0):
            g.wire([(s * x, 13.1, D0), (s * x, 13.1 - .30 * steps, D1)], .07, PORCELAIN, 6)
            g.wire([(s * x, 13.1, D0 + 1.0), (s * x, 13.1 - .30 * steps, D1 + 1.0)], .028, METAL, 6)
            for k in range(0, steps + 1, 6):
                z = D0 + (D1 - D0) * k / steps
                g.tube((s * x, 13.1 - .30 * k, z), (s * x, 13.1 - .30 * k, z + 1.0), .02, METAL, 5)
    # bridge between the galleries at the far end, with the control station looking at the machine
    g.box(T(0, -L / 2 + 2.6, D1 - .12), (2 * IN, 3.4, .24), GRIP, .04)
    rail(g, [(x, -L / 2 + 4.25, D1) for x in np.linspace(-IN, IN, 9)])
    # stores and tools under the port gallery
    for k in range(4):
        m = T(8.0, -11.0 + 2.1 * k, D0)
        g.box(m @ T(.6, 0, 1.1), (.9, 1.8, 2.2), PORCELAIN, .10)
        for z in (.45, 1.05, 1.65):
            g.box(m @ T(.12, 0, z), (.12, 1.5, .46), BLACK, .03)
            for q in range(3):
                if (k + q) % 4:
                    g.lathe(m @ T(.0, -.48 + .48 * q, z - .20), [(0, .13), (.05, .16), (.26, .16), (.32, .08)], METAL if q % 2 else SHADE, n=12)
    g.box(T(8.0, -1.8, D0 + .45), (1.1, 2.2, .9), PORCELAIN, .08)           # bench with a coil shoe laid out on it
    g.slab(T(8.0, -1.8, D0 + .9), oval(.9, 2.0, 4, 24), 0, .02, BLACK, .01, bottom=False)
    g.torus(T(7.95, -2.0, D0 + 1.02), .32, .09, METAL, 24, 8, a1=math.pi * 1.4)
    for k in range(5):
        g.tube((7.75 + .02 * k, -1.35 + .13 * k, D0 + .94), (8.2, -1.32 + .13 * k, D0 + .94), .018 + .004 * (k % 3), PORCELAIN if k % 2 else METAL, 8)
    M = T(0, L / 2 - .1, D0)
    doorway(g, M, 1.9, 2.4, .7)
    # manual shut-off: two tall handles that must be drawn down together, on the floor beside the machine
    for s in (-1, 1):
        g.box(T(s * .62, 9.6, D0 + .5), (.34, .42, 1.0), PORCELAIN, .06)
        g.box(T(s * .62, 9.6, D0 + 1.005), (.10, .34, .02), BLACK)
    g.box(T(0, 9.6, D0 + .32), (.95, .24, .64), PORCELAIN, .06)
    g.torus(T(0, 9.6 + .13, D0 + .42) @ R(90, "X"), .15, .014, ROSE, 24, 5)
    g.obj("Pulse_Room", root, angle=40)
    doors(root, "01", M, 1.9, 2.4)
    passage(root, "Passage_01", T(0, L / 2 + .15, D0))
    for s in (-1, 1):
        piv = empty(f"ShutOff_Handle_{'A' if s > 0 else 'B'}", root, T(s * .62, 9.6, D0 + .98), .2)
        h = Geo()
        h.wire([(0, 0, 0), (0, .02, .55), (0, .02, .62)], .028, METAL, 8)
        h.wire([(-.12, .02, .64), (.12, .02, .64)], .032, BLACK, 8)
        h.obj(f"ShutOff_Lever_{'A' if s > 0 else 'B'}", piv)
        animate(piv, "Core_Shutdown", "rotation_euler", [(1, (0, 0, 0)), (26, (math.radians(-68), 0, 0)), (160, (math.radians(-68), 0, 0))])

    # ---- the machine: a loop like the ship itself, black, turning without touching anything inside eight porcelain arms
    turn = empty("Core_Turn", root, T(0, 0, CZ), 2)
    tilt = empty("Core_Beat", turn, None, 2)
    v, f, m = loop_band(.0072)
    g = Geo()
    g.add(v, f, m)
    for U0 in (0,):
        U = np.linspace(0, hull.FULL, 300, endpoint=False)
        g.wire(hull.surface(U, 0 * U, 1.5) * .0072, .085, ROSE, 6, closed=True)
    g.obj("Core_Loop", tilt, angle=70)
    for i, (r, k) in enumerate(((5.35, 1), (5.75, -1))):      # two gimbal rings carry the field that holds it
        ring = empty(f"Core_Gimbal_{i + 1}", root, T(0, 0, CZ), 2)
        g = Geo()
        g.torus(R(90, "X") if i == 0 else R(90, "Y"), r, .20, PORCELAIN, 72, 10, squash=.7 if i else 1)
        for q in range(12):
            t = 2 * math.pi * q / 12
            p = V((r * math.cos(t), 0, r * math.sin(t))) if i == 0 else V((0, r * math.cos(t), r * math.sin(t)))
            g.lathe(aim(p * .985, -p), [(0, .24), (.10, .20), (.26, .10)], [BLACK, ROSE], (None, ROSE), 10)
        g.obj(f"Core_GimbalRing_{i + 1}", ring, angle=60)
        ax = 1 if i == 0 else 0
        e = lambda d: tuple(math.radians(d) if j == ax else 0 for j in range(3))
        animate(ring, "Core_Idle", "rotation_euler", [(1, e(0)), (241, e(30 * k))], False)
        animate(ring, "Core_Charge", "rotation_euler", [(1, e(0)), (60, e(20 * k)), (150, e(180 * k))])
        animate(ring, "Core_Shutdown", "rotation_euler", [(1, e(0)), (60, e(18 * k)), (160, e(30 * k))])
        animate(ring, "Core_Breach_Warning", "rotation_euler", [(1, e(0)), (20, e(7 * k)), (40, e(-7 * k)), (61, e(0))])
    zr = lambda d: (0, 0, math.radians(d))
    animate(turn, "Core_Idle", "rotation_euler", [(1, zr(0)), (241, zr(360))], False)
    animate(turn, "Core_Charge", "rotation_euler", [(1, zr(0)), (60, zr(160)), (150, zr(1080))])
    animate(turn, "Core_Shutdown", "rotation_euler", [(1, zr(0)), (50, zr(120)), (160, zr(180))])
    animate(turn, "Core_Breach_Warning", "rotation_euler", [(1, zr(0)), (61, zr(360))], False)
    animate(tilt, "Core_Charge", "scale", [(1, (1, 1, 1)), (60, (.92, .92, .92)), (150, (1.06, 1.06, 1.06))])
    animate(tilt, "Core_Shutdown", "scale", [(1, (1, 1, 1)), (160, (.82, .82, .82))])
    animate(tilt, "Core_Breach_Warning", "scale", [(1, (1, 1, 1)), (15, (1.05, .96, 1.05)), (31, (.97, 1.04, .97)), (46, (1.05, .97, 1.04)), (61, (1, 1, 1))])
    arm = Geo()                                       # drawn along +X from the wall inward, turning about its own root
    P = [(0, 0, 0), (-1.2, 0, .5), (-2.6, 0, .55), (-3.6, 0, .15)]
    arm.wire(P, [.55, .46, .34, .22], PORCELAIN, 12)
    arm.ball(None, .72, PORCELAIN, 16, 10)
    arm.lathe(aim((-3.45, 0, .22), (-1, 0, -.35)), [(0, .24), (.18, .42), (.42, .40), (.42, .30), (.25, .12)], [METAL, METAL, BLACK, BLACK], (None, ROSE), 16)
    arm.wire([(-.4, .42, .2), (-1.4, .40, .72), (-2.6, .28, .78), (-3.4, .16, .42)], .05, BLACK, 6)
    arm = arm.mesh("Core_Arm")
    for i in range(8):
        t = math.radians(45 * i + 22.5)
        y = (-1) ** i * 3.6
        rad = 9.4 if abs(math.cos(t)) > .7 else 7.6
        p = V((rad * math.cos(t), y, CZ + rad * .86 * math.sin(t)))
        z = V((0, 1 if y > 0 else -1, 0))
        x = V((math.cos(t), 0, math.sin(t)))
        if t > math.pi and abs(math.cos(t)) > .7:     # the low pair stand under the gallery, out of people's way
            p = V((math.copysign(8.6, math.cos(t)), y, 4.3))
            x = (p - V((0, y, CZ))).normalized()
        base = frame(p, x, z.cross(x), z)
        piv = inst(f"Core_Arm_{i + 1}", arm, root, base)
        q0 = base.to_quaternion()
        q = lambda d: q0 @ Matrix.Rotation(math.radians(d), 3, "Y").to_quaternion()
        animate(piv, "Core_Charge", "rotation_quaternion", [(1, q(0)), (70 + 4 * i, q(-13)), (150, q(-13))])
        animate(piv, "Core_Shutdown", "rotation_quaternion", [(1, q(0)), (30, q(0)), (120, q(38)), (160, q(38))])
        animate(piv, "Core_Breach_Warning", "rotation_quaternion", [(1, q(0)), (16, q(9 if i % 2 else -9)), (46, q(-9 if i % 2 else 9)), (61, q(0))])
    for i in range(6):                                # beats of light moving in along the conduits
        s = 1 if i % 2 else -1
        g = Geo()
        g.torus(R(90, "X"), .9, .10, ROSE, 28, 6)
        y0, y1 = s * (L / 2 - 4.6), s * 6.0
        ob = g.obj(f"Core_Beat_{i + 1}", root)
        ob.location = (0, y0, CZ)
        k = i // 2
        pos = lambda u: (0, y0 + (y1 - y0) * u, CZ)
        animate(ob, "Core_Idle", "location", [(1, pos(k / 3)), (241, pos(k / 3 + 1 / 3))], False)
        animate(ob, "Core_Charge", "location", [(1, pos(k / 3)), (150, pos(min(1, k / 3 + .33)))])
        ob.location = pos(k / 3)
        animate(ob, "Core_Charge", "scale", [(1, (1, 1, 1)), (150, (1.9, 1.9, 1.9))])
        animate(ob, "Core_Shutdown", "scale", [(1, (1, 1, 1)), (100, (.05, .05, .05)), (160, (.05, .05, .05))])
    for i in range(8):                                # warning lamps: dark until needed, then they swell in turn
        s, y = (1 if i % 2 else -1), -10.5 + 7 * (i // 2)
        g = Geo()
        g.ball(None, (.16, .5, .16), ROSE, 12, 8)
        ob = g.obj(f"Warning_Lamp_{i + 1}", root)
        ob.location, ob.scale = (s * 9.3, y, D1 + 3.6), (.25, .25, .25)
        lo, hi = (.25,) * 3, (1.7,) * 3
        animate(ob, "Core_Breach_Warning", "scale", [(1, lo), (16, hi if i % 4 < 2 else lo), (31, lo), (46, lo if i % 4 < 2 else hi), (61, lo)])
        b = Geo()
        b.lathe(aim((s * 9.75, y, D1 + 3.6), (-s, 0, 0)), [(0, .62), (.3, .5), (.36, .30)], [PORCELAIN, BLACK], (None, BLACK), 20, sy=1.0)
        b.obj(f"Warning_Seat_{i + 1}", root)
    for i, x in enumerate((-1.3, 1.3)):               # control station
        m = T(x, -L / 2 + 2.3, D1) @ R(180, "Z")
        seat(f"Rest_{i + 1:02d}", root, m)
        empty(f"Seat_{i + 1:02d}", root, m @ T(0, -.40, 0), .4)
        collider(f"Collision_Rest_{i + 1:02d}", root, box_points((0, -.2, .7), (.9, 1.2, 1.4)), m)
    for i, (x, y, z, r) in enumerate(((0, 10.5, D0, 0), (6.9, -1.8, D0, 90), (-7.6, 2, D1, 90))):
        empty(f"Interact_{i + 1:02d}", root, T(x, y, z) @ R(r, "Z"), .4)
    empty("Entry_01", root, T(0, L / 2 - 1.6, D0), .4)
    for name, c, s in (("Floor", (0, 0, D0 - .3), (W - 2, L, .6)), ("GalleryA", ((IN + W / 2) / 2, 0, D1 - .12), (W / 2 - IN, L, .24)), ("GalleryB", (-(IN + W / 2) / 2, 0, D1 - .12), (W / 2 - IN, L, .24)),
                       ("Crossing", (0, -L / 2 + 2.6, D1 - .12), (2 * IN, 3.4, .24)), ("WallA", (W / 2 - .4, 0, H / 2), (.8, L, H)), ("WallB", (-W / 2 + .4, 0, H / 2), (.8, L, H)),
                       ("WallFar", (0, -L / 2 - .2, H / 2), (W, .5, H)), ("WallNearA", (6.1, L / 2, H / 2), (10.2, .6, H)), ("WallNearB", (-6.1, L / 2, H / 2), (10.2, .6, H)),
                       ("WallNearTop", (0, L / 2, 10.5), (2.0, .6, 13.0)), *((f"Rail{n}{m}", (e * (IN + .1), y, D1 + .5), (.1, l, 1)) for n, e in (("A", 1), ("B", -1)) for m, y, l in ((1, -3.2, 15.0), (2, 10.1, 8.2))),
                       ("LandingA", (5.4, 5.1, D1 - .12), (1.9, 1.7, .24)), ("LandingB", (-5.4, 5.1, D1 - .12), (1.9, 1.7, .24)),
                       ("RailCross", (0, -L / 2 + 4.25, D1 + .5), (2 * IN, .1, 1)), ("Stores", (8.5, -7.8, D0 + 1.1), (1.2, 8.4, 2.2)), ("Bench", (8.0, -1.8, D0 + .45), (1.1, 2.2, .9)),
                       ("ShutOff", (0, 9.6, D0 + .5), (1.7, .5, 1.1))):
        collider(f"Collision_{name}", root, box_points(c, s))
    for s in (-1, 1):
        collider(f"Collision_Stair_{'A' if s > 0 else 'B'}", root, [(s * x, y, z) for x in (4.6, 6.0) for y, z in ((13.1, D0 - .1), (13.1, D0), (5.9, D1), (5.9, D1 - .4))])
    finish_room(root, "unanimous_engine_room.glb")


def rail(g, pts, h=1.0):
    tops = [V(p) + V((0, 0, h)) for p in pts]
    g.wire(tops, .032, METAL, 6)
    g.wire([V(p) + V((0, 0, h * .55)) for p in pts], .014, METAL, 5)
    for p, q in zip(pts, tops):
        g.tube(p, q, .022, PORCELAIN, 6)


# ---------------------------------------------------------------- the Welcome
def cradle_mesh():
    """Where one person lies down: a long open shell, tipped back, that will close like cupped hands. Foot toward -Y."""
    g = Geo()
    s = np.linspace(0, 1, 10)
    for off, mat, k in ((0, PORCELAIN, 1.0), (.012, BLACK, .74)):
        rows = []
        for u in s:
            y, z = -1.05 + 2.15 * u, .62 + .05 * math.cos(u * math.pi) + .42 * max(u - .55, 0) ** 1.3 * 1.6
            w = (.40 + .10 * math.sin(math.pi * min(u * 1.2, 1))) * (1 - .55 * abs(2 * u - 1) ** 5)
            x = np.linspace(-1, 1, 9)
            rise = .30 * np.abs(x) ** 2.6
            top = [(q * w * k, y, z + r * k ** 2 + off) for q, r in zip(x, rise)]
            low = [(q * w * .96, y, z + r - .07 - .10 * (1 - q * q)) for q, r in zip(x[::-1], rise[::-1])]
            rows.append(top + low if mat == PORCELAIN else top + [(p[0], p[1], p[2] - .008) for p in top[::-1]])
        g.grid(rows, mat, wrap_v=True, caps=(True, True))
    g.lathe(T(0, .05, 0), [(0, .52), (.05, .48), (.12, .17), (.36, .14), (.55, .26)], PORCELAIN, n=18, sy=1.5)
    g.torus(T(0, .05, .055), .46, .012, ROSE, 24, 3)
    g.ball(T(0, .86, .86), (.19, .12, .055), PORCELAIN, 12, 6)
    return g


def hall():
    start(9)
    root = empty("Unanimous_Welcome", None)
    W, L, H = 15.0, 34.0, 10.5
    mid = (0, 0, 4)
    g = Geo()
    a = np.linspace(-.06, math.pi + .06, 33)
    arch = lambda y, k=1.0: np.stack([W / 2 * k * np.sign(np.cos(a)) * np.abs(np.cos(a)) ** .62, np.full(33, y), np.maximum(H * k * np.maximum(np.sin(a), 0) ** .80, -.1)], 1)
    ys = np.linspace(-L / 2, L / 2, 12)
    g.sheet([arch(y) for y in ys], PORCELAIN, mid)
    for y in ys[1:-1]:
        g.grid([arch(y - .24, .998), arch(y - .16, .962), arch(y + .16, .962), arch(y + .24, .998)], PORCELAIN)
        g.wire(arch(y + .30, .985)[2:-2], .018, PALE, 5)
    g.sheet([[(x, y, 0) for x in (-W / 2, -1.7, -1.62, 1.62, 1.7, W / 2)] for y in (-L / 2, L / 2)], [GRIP, ROSE, BLACK, ROSE, GRIP], mid)
    # far end: a round, soft dawn. Everyone walks toward it.
    y = -L / 2
    e = arch(y)
    ring = lambda r, d: np.stack([r * np.cos(a), np.full(33, y + d), 4.3 + r * np.sin(a)], 1)
    full = np.linspace(0, 2 * np.pi, 49)
    disc = lambda r, d: np.stack([r * np.cos(full), np.full(49, y + d), 4.4 + r * np.sin(full)], 1)
    out = np.stack([np.clip(np.cos(full) * 20, -W / 2, W / 2), np.full(49, y), np.clip(4.4 + np.sin(full) * 20, 0, H)], 1)
    g.sheet([out, disc(3.7, 0), disc(3.5, .35), disc(3.2, .35), disc(3.05, .1)], PORCELAIN, (0, 0, 4.4))
    DAWN = add_mat(material("Dawn", (1, .80, .80), 0, .6, .85, (1, .70, .68)))
    g.sheet([disc(3.06, .12), disc(.02, .12)], DAWN, (0, 0, 4.4))
    for r in (2.3, 1.5, .75):
        g.wire(disc(r, .16)[:-1], .022, PORCELAIN, 5, closed=True)
    # near end wall, around the way in
    y = L / 2
    P = arch(y)
    P[:, 2] = np.maximum(P[:, 2], 0)
    dw, dh = 1.35, 2.95
    inner = np.stack([np.clip(np.cos(a) * 3, -dw, dw), np.full(33, y), np.clip(np.sin(a) * 3.6, 0, dh)], 1)
    g.sheet([P, inner], PORCELAIN, mid)
    M = T(0, y - .1, 0)
    doorway(g, M, 2.3, 2.7, .6)
    g.obj("Welcome_Hall", root, angle=40)
    doors(root, "01", M, 2.3, 2.7)
    passage(root, "Passage_01", T(0, L / 2 + .05, 0), 2.8, 3.1)

    cr = cradle_mesh().mesh("Cradle")
    lid = Geo()                                       # one of the two hands that close over the sleeper: a thin shell drawn round its hinge
    s = np.linspace(0, 1, 9)
    rows = []
    for u in s:
        w = (.40 + .10 * math.sin(math.pi * min(u * 1.2, 1))) * (1 - .55 * abs(2 * u - 1) ** 5)
        t = np.linspace(0, 1, 6)
        arc = [(-(w * 1.02) * (1 - math.cos(q * math.pi / 2)) - 0 + 0, .34 * math.sin(q * math.pi / 2)) for q in t]
        yv = -1.05 + 2.15 * u
        rows.append([(x, yv, z) for x, z in arc] + [(x * .97, yv, z - .02) for x, z in arc[::-1]])
    lid.grid(rows, PORCELAIN, wrap_v=True, caps=(True, True))
    lid = lid.mesh("Cradle_Hand", 60)
    bench = Geo()
    bench.box(T(0, 0, .41), (.46, 1.25, .08), PORCELAIN, .035)
    bench.box(T(0, 0, .455), (.38, 1.12, .02), BLACK, .008)
    bench.lathe(None, [(0, .20), (.04, .17), (.10, .06), (.38, .09)], PORCELAIN, n=16)
    bench = bench.mesh("Bench")
    lamp = Geo()
    lamp.wire([(0, 0, 0), (0, 0, 1.5), (-.12, 0, 2.1), (-.55, 0, 2.38)], [.045, .035, .03, .026], PORCELAIN, 8)
    lamp.lathe(aim((-.58, 0, 2.38), (-.25, 0, -1)), [(-.05, .05), (.02, .17), (.05, .16)], [PORCELAIN, PORCELAIN], (PORCELAIN, PALE), 12)
    lamp.lathe(None, [(0, .16), (.03, .14)], PORCELAIN, n=16)
    lamp = lamp.mesh("Cradle_Lamp")
    k = 0
    for i in range(7):
        for s_ in (-1, 1):
            y = 5.3 - 2.6 * i
            if s_ > 0 and i == 6 or s_ < 0 and i == 6:
                continue
            k += 1
            m = T(s_ * 4.7, y, 0) @ R(-90 * s_, "Z")
            inst(f"Cradle_{k:02d}", cr, root, m)
            for h in (-1, 1):
                q = m @ T(h * .47, 0, .90) @ (R(180, "Z") if h < 0 else Matrix())
                shut = q.to_quaternion()
                openq = shut @ Matrix.Rotation(math.radians(98), 3, "Y").to_quaternion()
                p = inst(f"Cradle_{k:02d}_Hand_{'A' if h > 0 else 'B'}", lid, root, q)
                p.rotation_mode = "QUATERNION"
                closed = k % 3 != 0                   # some still wait, open
                p.rotation_quaternion = shut if closed else openq
                if k == 3:
                    animate(p, "Cradle_Close", "rotation_quaternion", [(1, openq), (90, shut)])
            inst(f"Bench_{k:02d}", bench, root, T(s_ * 4.9, y + 1.3, 0) @ R(90, "Z"))
            inst(f"CradleLamp_{k:02d}", lamp, root, T(s_ * 6.35, y + .65, 0) @ (Matrix() if s_ > 0 else R(180, "Z")))
            empty(f"Bed_{k:02d}", root, m @ T(0, 0, .66), .4)
            collider(f"Collision_Cradle_{k:02d}", root, box_points((0, 0, .6), (1.0, 2.2, 1.2)), m)
    # what people brought with them, kept in perfect order and never asked for again
    g = Geo()
    colors = [(.085, .30, .29), (.30, .04, .06), (.55, .20, .09), (.62, .60, .55), (.20, .03, .03), (.70, .45, .10), (.14, .22, .08), (.13, .14, .09), (.25, .24, .23), (.16, .05, .16), (.05, .10, .22)]
    for s_ in (-1, 1):
        X = s_ * 6.35
        for z in (.30, .95, 1.60):
            g.box(T(X, 10.2, z), (.70, 5.6, .05), PORCELAIN, .02)
        for yy in (7.4, 10.2, 13.0):
            g.box(T(X + s_ * .30, yy, 1.05), (.10, .08, 2.1), PORCELAIN, .03)
        g.wire([(X - s_ * .33, 7.5, 1.56), (X - s_ * .33, 12.9, 1.56)], .010, PALE, 5)
        for n_ in range(22):
            yy, c = 7.75 + .46 * (n_ % 11), colors[(n_ * 7 + (s_ > 0) * 3) % 11]
            z = .325 if n_ < 11 else .975
            m = T(X - s_ * .05, yy, z) @ R(90 * s_, "Z")
            if n_ < 11:                               # shoes, in pairs, toes to the room
                for q in (-1, 1):
                    P = [(.050, .062, 0), (.052, .062, .05), (.046, .060, .11), (.046, .058, .22 + .05 * (n_ % 3))]
                    rows = [[(q * .072 + rx * math.cos(t), .06 + (-.17 if z_ < .06 else -.02 if z_ < .12 else 0) * max(-math.sin(t), 0) + ry * math.sin(t), z_) for t in np.arange(10) / 10 * 2 * math.pi] for rx, ry, z_ in P]
                    g.rings([at(m, r) for r in rows], TAKEN, color=np.array(c) * .55 + .02)
            else:                                     # folded coats
                for q in range(3):
                    g.box(m @ T(0, 0, .04 + .07 * q), (.34 - .01 * q, .42, .065), TAKEN, .025, color=np.array(c) * (1 - .08 * q))
        for n_ in range(9):                           # and the things they had in their hands
            m = T(X - s_ * .02, 7.9 + .58 * n_, 1.625)
            c = colors[(n_ * 4 + (s_ > 0)) % 11]
            if n_ % 3 == 0:
                g.lathe(m, [(0, .07), (.02, .085), (.16, .085), (.17, .07)], TAKEN, n=16, color=c)
                g.torus(m @ T(.10, 0, .09) @ R(90, "X"), .045, .010, TAKEN, 12, 5, a0=-1.5, a1=1.5)
            elif n_ % 3 == 1:
                g.box(m @ T(0, 0, .02), (.16, .22, .04), TAKEN, .006, color=c)
                g.box(m @ T(.01, 0, .055) @ R(12, "Z"), (.15, .20, .03), TAKEN, .006, color=np.array(colors[(n_ * 5) % 11]))
            else:
                g.ball(m @ T(0, 0, .09), (.08, .10, .09), TAKEN, 10, 6, color=c)
                g.ball(m @ T(0, -.09, .20), (.055, .06, .055), TAKEN, 10, 6, color=c)
                for q in (-1, 1):
                    g.ball(m @ T(q * .045, -.09, .255), (.02, .015, .03), TAKEN, 8, 6, color=c)
    g.obj("Belongings", root)
    for s_ in (-1, 1):
        collider(f"Collision_Shelf_{'A' if s_ > 0 else 'B'}", root, box_points((s_ * 6.35, 10.2, 1.0), (.8, 5.7, 2.1)))
    # the first cradle: a low island before the dawn, with an arch that passes over whoever lies there
    dais = T(0, -11.0, 0)
    g = Geo()
    g.lathe(dais, [(0, 3.1), (.14, 3.0), (.15, 2.9)], PORCELAIN, (None, GRIP), 56)
    g.torus(dais @ T(0, 0, .15), 2.75, .016, ROSE, 64, 4)
    g.obj("First_Dais", root)
    m = dais @ T(0, 0, .15) @ R(180, "Z")
    inst("Cradle_First", cr, root, m)
    empty("Bed_13", root, m @ T(0, 0, .66), .4)
    for s_ in (-1, 1):
        g = Geo()
        g.box(None, (.10, 2.6, .05), BLACK, .01)
        inst(f"Scanner_Rail_{'A' if s_ > 0 else 'B'}", g.mesh("Scanner_Rail"), root, m @ T(s_ * .92, 0, .02))
    g = Geo()
    t = np.linspace(-.12, math.pi + .12, 25)
    rows = [[(1.0 * math.cos(q) * k, y_, 1.0 * math.sin(q) * k + .45) for y_, k in ((-.09, 1), (.09, 1), (.07, .91), (-.07, .91))] for q in t]
    g.grid(rows, PORCELAIN, wrap_v=True, caps=(True, True))
    g.grid([[(.905 * math.cos(q), y_, .905 * math.sin(q) + .45) for y_ in (-.02, .02)] for q in t], ROSE, orient=False)
    g.look(len(g.f) - 24, (0, 0, .45))
    for s_ in (-1, 1):
        g.box(T(s_ * .97, 0, .16), (.16, .34, .32), PORCELAIN, .05)
    arch_ob = g.obj("Scanner_Arch", root)
    arch_ob.matrix_basis = m @ T(0, .95, .02)
    p0, p1 = arch_ob.location.copy(), (m @ T(0, -1.05, .02)).translation
    animate(arch_ob, "Scanner_Sweep", "location", [(1, p0), (75, p1), (150, p0)])
    collider("Collision_First", root, box_points((0, 0, .6), (2.1, 2.4, 1.2)), m)
    # attendant's place, stores, and a quiet room for those who need longer
    m = T(-4.9, -12.2, 0) @ R(-55, "Z")
    seat("Rest_01", root, m)
    empty("Seat_01", root, m @ T(0, -.40, 0), .4)
    collider("Collision_Rest_01", root, box_points((0, -.2, .7), (.9, 1.2, 1.4)), m)
    g = Geo()
    for i in range(4):
        q = T(-6.0, -15.6 + 1.0 * i, 0) @ R(90, "Z")
        g.box(q @ T(0, 0, 1.0), (.88, .5, 2.0), PORCELAIN, .08)
        g.wire([q @ V((.06 * math.sin(z * 4), .26 - .52, z)) for z in np.linspace(.15, 1.85, 8)], .007, BLACK, 4)
    Q = T(5.2, -14.2, 0)                              # the quiet room: a smooth pod with its own door
    n = 40
    pod = lambda k, z: [Q @ V((x, y_, z)) for x, y_ in oval(4.0 * k, 4.6 * k, 3, n)]
    P = np.array([[tuple(p) for p in pod(k, z)] for k, z in ((1, 0), (1.03, 1.2), (1, 2.6), (.85, 3.25), (.45, 3.6), (.02, 3.7))])
    cut = lambda A: [k for k in range(n) if not (A[0, k, 0] < 3.6 and abs(A[0, k, 1] + 14.2) < .95)]
    keep = cut(P)
    first = next(i for i in range(n) if i not in keep)
    order = [(first + j) % n for j in range(n)]
    order = [k for k in order if k in keep]
    order = order[:]
    # start the strip just after the opening so it stays one piece
    gaps = [i for i in range(len(order)) if (order[i] - order[i - 1]) % n != 1]
    order = order[gaps[0]:] + order[:gaps[0]]
    c = np.array(Q @ V((0, 0, 1.5)))
    for A, tow in ((P, False), (c + (P - c) * .95, True)):
        g.sheet(A[:3, order], PORCELAIN, c, tow)
        g.sheet(A[2:], PORCELAIN, c, tow, wrap_v=True)
    qd = Q @ T(-2.02, 0, 0) @ R(90, "Z")
    doorway(g, qd, 1.5, 2.3, .34)
    g.lathe(Q @ T(0, 0, 3.38), [(0, .5), (.04, .45)], PALE, n=24)
    g.obj("Quiet_Room", root)
    doors(root, "02", qd, 1.5, 2.3, "Door_02_Open")
    inst("Cradle_Quiet", cr, root, Q @ T(.55, 0, 0))
    empty("Bed_14", root, Q @ T(.55, 0, .66), .4)
    for name, c_, s in (("QuietA", (7.2, -14.2, 1.6), (.3, 4.6, 3.2)), ("QuietB", (5.2, -11.95, 1.6), (4.0, .3, 3.2)), ("QuietC", (5.2, -16.45, 1.6), (4.0, .3, 3.2)),
                        ("QuietD", (3.2, -12.7, 1.6), (.3, 1.4, 3.2)), ("QuietE", (3.2, -15.7, 1.6), (.3, 1.4, 3.2)), ("Stores", (-6.0, -14.1, 1), (.6, 4.2, 2)),
                        ("Floor", (0, 0, -.2), (W, L, .4)), ("WallA", (W / 2 + .1, 0, 4), (.8, L, 8)), ("WallB", (-W / 2 - .1, 0, 4), (.8, L, 8)), ("WallFar", (0, -L / 2 - .1, 5), (W, .5, 10)),
                        ("WallNearA", (4.35, L / 2, 5), (6.3, .5, 10)), ("WallNearB", (-4.35, L / 2, 5), (6.3, .5, 10)), ("WallNearTop", (0, L / 2, 6.4), (2.4, .5, 7.3)), ("Dais", (0, -11, .07), (5.4, 5.4, .14))):
        collider(f"Collision_{name}", root, box_points(c_, s))
    empty("Entry_01", root, T(0, L / 2 - 1.6, 0), .4)
    for i, (x, y_, r) in enumerate(((-5.7, 10.2, 90), (0, -9.2, 0), (2.6, -14.2, -90))):
        empty(f"Interact_{i + 1:02d}", root, T(x, y_, 0) @ R(r, "Z"), .4)
    finish_room(root, "unanimous_medical_bay.glb")


# ---------------------------------------------------------------- airlocks
def airlock():
    """Two rooms, 4.2 m wide. Each is drawn on the marker Airlock_nn of the ship: door toward -Y, floor at z = 0."""
    start(4)
    root = empty("Unanimous_Airlocks", None)
    for i in (1, 2):
        tag = f"{i:02d}"
        base = empty(f"AirlockRoom_{tag}", root, T((i - 1) * 12, 0, 0), 1)
        W, D, H = 4.2, 5.6, 2.85
        g = Geo()
        plan = oval(W, D, 4, 48, 0, D / 2 + .35)
        mid = (0, D / 2, 1.4)
        P = np.array([[(x, y, z) for x, y in plan * 1.0] for z in (0, .25, 2.2, 2.62)])
        c = plan.mean(0)
        P[3, :, :2] = c + (plan - c) * .90
        for sgn, dw in ((-1, .80), (1, .85)):         # leave both doorways open
            pass
        keep = [k for k in range(48) if not (abs(plan[k, 0]) < .98 and (plan[k, 1] < 1.0 or plan[k, 1] > D - .4))]
        runs, run = [], [keep[0]]
        for k in keep[1:]:
            if k == run[-1] + 1:
                run.append(k)
            else:
                runs.append(run)
                run = [k]
        runs.append(run)
        if runs[0][0] == 0 and runs[-1][-1] == 47 and len(runs) > 1:
            runs[0] = runs.pop() + runs[0]
        for r in runs:
            g.sheet(P[:3, r], PORCELAIN, mid)
        g.sheet(P[2:], PORCELAIN, mid, wrap_v=True)
        g.sheet(np.array([P[3], c.tolist() + [2.85] + (P[3] - [*c, 2.62]) * .45]) if False else np.array([P[3], np.column_stack([c + (plan - c) * .35, np.full(48, H)])]), SHADE, mid, wrap_v=True)
        g.sheet(np.array([np.column_stack([c + (plan - c) * .35, np.full(48, H)]), np.column_stack([c + (plan - c) * .01, np.full(48, H)])]), PALE, mid, wrap_v=True)
        for y, h in ((.35, 2.55), (D + .30, 2.55)):   # walls beside and above the two doors
            for s in (-1, 1):
                g.box(T(s * 1.16, y, h / 2 + .05), (.62, .34, h + .1), PORCELAIN, .06)
            g.box(T(0, y, 2.52), (1.9, .34, .26), PORCELAIN, .05)
        g.box(T(0, D / 2 + .3, -.10), (W - .15, D + .3, .2), GRIP, .02)
        for x in np.linspace(-1.5, 1.5, 9):           # ridges that boots can grip
            g.box(T(x, D / 2 + .3, .008), (.05, D - .8, .02), BLACK)
        for s in (-1, 1):
            g.wire([(s * 1.98, y, .10) for y in (1.0, D - .3)], .016, ROSE, 5)
            for y0, y1 in ((.9, 2.0), (D - 1.2, D - .1)):
                g.wire([(s * 1.86, y0, 1.05), (s * 1.80, y0 + .05, 1.05), (s * 1.80, y1 - .05, 1.05), (s * 1.86, y1, 1.05)], .022, METAL, 6)
        # bench where newcomers are helped out of their own suits; pressure controls; the tall niches are filled by the rack below
        g.box(T(-1.62, 3.15, .43), (.46, 1.5, .08), PORCELAIN, .035)
        g.box(T(-1.62, 3.15, .475), (.38, 1.36, .02), BLACK, .008)
        for y in (2.65, 3.65):
            g.lathe(T(-1.66, y, 0), [(0, .13), (.03, .11), (.10, .045), (.39, .07)], PORCELAIN, n=14)
        for y in (2.75, 3.15, 3.55):
            g.box(T(-1.93, y, 1.0), (.05, .34, .62), SHADE, .02)
        g.box(T(-1.90, 1.75, 1.42), (.10, .52, .62), PORCELAIN, .04)
        g.box(T(-1.845, 1.75, 1.50), (.02, .42, .34), BLACK, .008)
        for k in range(4):
            y = np.linspace(-.18, .18, 9)
            g.wire([(-1.832, 1.75 + q, 1.42 + .055 * k + .015 * math.sin(q * 22 + k)) for q in y], .002, ROSE if k % 2 else PALE, 4)
        g.lathe(aim((-1.85, 1.75, 1.22), (1, 0, 0)), [(0, .06), (.03, .055), (.035, .035)], [METAL, BLACK], (None, ROSE), 18)
        g.lathe(aim((-1.85, 1.75, .92), (1, 0, 0)), [(0, .03), (.10, .03)], METAL, n=10)
        g.torus(aim((-1.74, 1.75, .92), (1, 0, 0)), .12, .016, PORCELAIN, 24, 6)                 # vent wheel
        for q in range(3):
            t = 2 * math.pi * q / 3
            g.tube((-1.74, 1.75, .92), (-1.74, 1.75 + .12 * math.cos(t), .92 + .12 * math.sin(t)), .010, PORCELAIN, 5)
        for y in (2.15, 2.95, 3.75, 4.55):            # rack: four slim standing niches
            g.box(T(1.92, y, 1.12), (.08, .62, 2.1), SHADE, .03)
            for dy in (-.33, .33):
                g.box(T(1.80, y + dy, 1.12), (.34, .045, 2.1), PORCELAIN, .02)
            g.wire([(1.86, y - .20, 1.62), (1.70, y - .16, 1.60), (1.70, y + .16, 1.60), (1.86, y + .20, 1.62)], .016, METAL, 6)
            g.wire([(1.875, y, .2), (1.875, y, 2.0)], .008, ROSE, 4)
        for x in (-.6, .6):
            for y in (2.0, 4.2):
                g.slab(T(x, y, 2.80) @ R(180, "X"), oval(.34, .34, 2.4, 16), -.03, .02, BLACK, .02)
        doorway(g, T(0, .35, 0), 1.5, 2.4, .36)
        inner = T(0, D + .30, 0)
        doorway(g, inner, 1.6, 2.4, .40)
        g.obj(f"Airlock_{tag}_Room", base, angle=40)
        doors(base, f"{tag}_Inner", inner, 1.6, 2.4, f"Airlock_{tag}_Inner_Open")
        passage(base, f"Airlock_{tag}_Passage", T(0, D + .35, 0), 2.2, 2.7, 4.2)
        for name, z, lit in (("Safe", 2.70, i == 1 or True), ("Unsafe", 2.70, False)):      # one lit, one dark; the game swaps their materials
            b = Geo()
            x = .30 if name == "Safe" else -.30
            for y, d in ((.56, 1), (D + .06, -1)):
                b.lathe(aim((x, y, 2.62), (0, d, 0)), [(-.02, .10), (.03, .095), (.035, .07), (.07, .05)], [PORCELAIN, BLACK, GREEN if name == "Safe" else DIM], (None, GREEN if name == "Safe" else DIM), 16)
            b.obj(f"Airlock_{tag}_Light_{name}", base)
        for k in range(4):
            empty(f"SuitRack_{(i - 1) * 4 + k + 1:02d}", base, T(1.52, 2.15 + .8 * k, .04) @ R(-90, "Z"), .3)
        empty(f"Interact_{i:02d}", base, T(-1.3, 1.75, 0) @ R(-90, "Z"), .3)
        for name, c_, s in (("Floor", (0, D / 2 + .3, -.1), (W, D + .6, .2)), ("WallA", (2.0, D / 2 + .3, 1.4), (.35, D, 2.8)), ("WallB", (-2.05, D / 2 + .3, 1.4), (.3, D, 2.8)), ("Roof", (0, D / 2, 2.95), (W, D, .2)),
                            ("OuterA", (1.4, .35, 1.4), (1.3, .36, 2.8)), ("OuterB", (-1.4, .35, 1.4), (1.3, .36, 2.8)), ("InnerA", (1.45, D + .3, 1.4), (1.3, .36, 2.8)), ("InnerB", (-1.45, D + .3, 1.4), (1.3, .36, 2.8)),
                            ("Bench", (-1.62, 3.15, .24), (.46, 1.5, .48))):
            collider(f"Collision_Airlock_{tag}_{name}", base, box_points(c_, s))
    finish_room(root, "unanimous_airlock.glb")


# ---------------------------------------------------------------- pictures
def people(spots, clip=None):
    """Joined crew in a picture; skipped until the character files exist."""
    out = []
    for i, (kind, M, name, frame_) in enumerate(spots):
        path = f"joined_{kind}_crew.glb"
        if not os.path.exists(os.path.join(HERE, path)):
            continue
        r = bring_in(path)
        r.matrix_world = M
        for ob in [r, *r.children_recursive]:
            if ob.animation_data:
                for tr in ob.animation_data.nla_tracks:
                    tr.mute = tr.name != ("Sit" if name == "Seated" else name)
                    if name == "Seated" and tr.name == "Sit":            # already sat down
                        s = tr.strips[0]
                        s.frame_start, s.frame_end = s.frame_start - 500, s.frame_end - 500
        out.append(r)
    return out


def pictures():
    p = lambda f: os.path.join(HERE, f)
    jobs = [("12_bridge_wide", "unanimous_bridge.glb"), ("13_bridge_station", "unanimous_bridge.glb"), ("14_bridge_view", "unanimous_bridge.glb"),
            ("62_engine_room", "unanimous_engine_room.glb"), ("63_engine_core", "unanimous_engine_room.glb"),
            ("64_medical_bay", "unanimous_medical_bay.glb"), ("65_medical_bed", "unanimous_medical_bay.glb"), ("28_airlock_inside", "unanimous_airlock.glb")]
    for name, file in jobs:
        if not (PICK and wanted(name)):
            continue
        start()
        root = bring_in(file)
        st = Stage(lens=22, bloom=.22)
        st.scene.eevee.use_shadows = True
        st.fill.data.energy = .25
        seat_at = lambda n: bpy.data.objects[n].matrix_world.copy()
        if file == "unanimous_bridge.glb":
            st.light((-1, .22, .45), (.9, .3, .3), (0, -1, .3))
            st.key.data.energy, st.rim.data.energy = 2.4, .8
            for x in (-9, 0, 9):
                st.area((x, 1.5, 9.4), (x, 0, 0), 620, (6, 4))
            people([("human", seat_at("Seat_01"), "Seated", 1), ("marowen", seat_at("Seat_02"), "Seated", 1), ("human", seat_at("Seat_05"), "Seated", 1),
                    ("marowen", seat_at("Seat_03"), "Seated", 1)] + ([("human", seat_at("Stand_01"), "Idle", 1)] if name != "14_bridge_view" else []))
            ship = bring_in("unanimous.glb")
            o = bpy.data.objects["Ship_Origin"].matrix_world.translation
            ship.matrix_world = Matrix.Translation(o)
            for ob in ship.children_recursive:
                if ob.name.startswith("Quorum_Window"):
                    ob.hide_render = True
            backdrop(st)
            guest = bring_in("open_horizon.glb", os.path.join(FLEET, "open-horizon"))
            guest.matrix_world = T(-120, -330, 30) @ R(128, "Z") @ R(8, "Y")
            if name == "12_bridge_wide":
                st.look_from((-8.8, 6.9, 3.3), (2.2, -5.5, 2.2), 19)
            elif name == "13_bridge_station":
                m = seat_at("Seat_02")
                st.area(m @ V((1.0, -1.7, 3.0)), m @ V((0, .3, 1.0)), 95, (1.6, 1.6), (1, .93, .91))
                st.area(m @ V((-2.4, -.6, 2.2)), m @ V((0, .3, 1.0)), 40, (1.2, 1.2), (1, .80, .80))
                st.look_from(m @ V((1.45, -1.75, 1.62)), m @ V((-.12, .22, .90)), 30)
            else:
                m = seat_at("Stand_01")
                st.look_from(m @ V((0, 2.6, 1.75)), m @ V((-.3, -8, 2.5)), 17)
        elif file == "unanimous_engine_room.glb":
            for s in (-1, 1):
                for y in (-9, 0, 9):
                    st.area((s * 6.5, y, 15.4), (0, y * .6, 5), 500, (4, 5))
            st.point((0, 0, 9.2), 1500, (1, .42, .50), 3)
            for l in (st.key, st.rim):
                l.data.energy = 0
            if name == "62_engine_room":
                people([("human", T(-1.3, 11.0, 1.6), "Idle", 1), ("marowen", T(-7.4, 5.6, 6.4) @ R(80, "Z"), "Idle", 1), ("human", seat_at("Seat_01"), "Seated", 1), ("marowen", T(6.6, -1.8, 1.6) @ R(90, "Z"), "Console", 1)])
                st.look_from((-7.9, 13.6, 8.6), (1.6, -3.0, 7.4), 17)
            else:
                only("Core_Charge")
                people([("marowen", T(-6.9, 3.4, 6.4) @ R(70, "Z"), "Idle", 1)])
                st.scene.frame_set(118)
                st.look_from((2.4, 13.4, 3.3), (0, 0, 9.0), 20)
        elif file == "unanimous_medical_bay.glb":
            for l in (st.key, st.rim):
                l.data.energy = 0
            for y in (-10, -2, 6, 13):
                st.area((0, y, 9.6), (0, y, 0), 640, (5, 4), (1, .93, .91))
            st.area((0, -16.2, 4.4), (0, 0, 2), 700, (5, 5), (1, .78, .76))
            if name == "64_medical_bay":
                people([("marowen", T(-3.6, 9.2, 0) @ R(-80, "Z"), "Idle", 1), ("human", T(3.0, -1.2, 0) @ R(70, "Z"), "Talk", 1), ("human", T(-1.9, -10.6, .15) @ R(80, "Z"), "Idle", 1)])
                st.look_from((3.7, 16.3, 2.5), (-3.0, -3, 1.8), 18)
            else:
                only("Scanner_Sweep")
                lying = people([("selvane", seat_at("Bed_13") @ T(0, -.92, .13) @ R(-84, "X"), "Idle", 1), ("human", T(-1.75, -11.0, .15) @ R(90, "Z"), "Idle", 1)])
                for ob in lying[0].children_recursive if lying else ():
                    if ob.type == "MESH" and ob.data.shape_keys:         # eyes closed
                        ob.data.shape_keys.key_blocks["blink"].value = 1
                st.scene.frame_set(48)
                st.look_from((3.6, -7.2, 2.3), (-.3, -11.4, 1.0), 27)
        else:
            for l in (st.key, st.rim):
                l.data.energy = 0
            st.area((0, 3, 2.75), (0, 3, 0), 130, (1.6, 2.6))
            st.area((0, 8, 2.6), (0, 8, 0), 50, (1, 2))
            only("Airlock_01_Inner_Open")
            st.scene.frame_set(28)
            if os.path.exists(p("joined_eva.glb")):
                for k in (1, 2, 4):
                    r = bring_in("joined_eva.glb")
                    r.matrix_world = seat_at(f"SuitRack_{k:02d}") @ T(0, -.10, 0)
                    for ob in [r, *r.children_recursive]:
                        if ob.type == "MESH" and "human_Head" in ob.name:      # hung up empty
                            ob.hide_render = True
                        for tr in ob.animation_data.nla_tracks if ob.type == "ARMATURE" else ():
                            tr.mute = tr.name != "Idle"
            st.look_from((-1.1, .75, 1.75), (.62, 5.4, 1.12), 17)
        st.shoot(name)


def backdrop(st):
    """Something worth looking at outside: a ringed pale world, a nebula glow and two small ships about to be greeted."""
    g = Geo()
    PLANET = add_mat(material("Backdrop world", (.46, .40, .40), 0, .8))
    RING = add_mat(material("Backdrop ring", (.75, .66, .66), 0, .9, alpha=.5, both=True))
    M = T(1500, -7200, 1100)
    g.ball(M, 1500, PLANET, 96, 48)
    m = M @ R(72, "X") @ R(14, "Y")
    a = np.linspace(0, 2 * np.pi, 129)
    for r0, r1 in ((2050, 2350), (2420, 2900), (2960, 3050)):
        g.grid([at(m, np.stack([r * np.cos(a), r * np.sin(a), 0 * a], 1)) for r in (r0, r1)], RING, orient=False)
    g.obj("Backdrop")


if __name__ == "__main__":
    for tag, make in (("bridge", quorum), ("engine", engine_room), ("hall", hall), ("airlock", airlock)):
        if not PICK or tag in PICK:
            make()
    pictures()
