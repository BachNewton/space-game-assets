"""Builds what the Assent leaves lying about in space.

    python ../tools/run_blender.py build_space.py derelict | beacon | satellites      models
    python ../tools/run_blender.py build_space.py 33 34 35 [final]                    pictures

space/derelict.glb     a Marowen ship that was half taken in and tore itself loose. The way in is its own bay, doors open
space/beacon.glb       a Standing Invitation: a quiet ring that tells everyone they are expected
space/satellite_a.glb  a Listener, which hears who is arguing with whom
space/satellite_b.glb  a Ferryman, which keeps a pool of clean air and light where the lost may wait
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import *

MAROWEN = os.path.join(FLEET, "open-horizon")


def twist_ring(g, M, RR, wide, thick, half_turns=1, n=96, mat=PORCELAIN, squash=1.0, grow=0.0):
    """One-sided band: the Assent's own mark, in every size."""
    prof = [(-1, -.35), (-.9, .35), (0, 1), (.9, .35), (1, -.35), (.9, -.8), (0, -1), (-.9, -.8)]
    prof = [(a * 1.0, b) for a, b in ((-1, 0), (-.8, .7), (0, 1), (.8, .7), (1, 0), (.8, -.7), (0, -1), (-.8, -.7))]
    k = len(prof)
    v = []
    for i in range(n):
        a = 2 * math.pi * i / n
        tw = half_turns * a / 2
        o, z = np.array([math.cos(a), math.sin(a) * squash, 0]), np.array([0, 0, 1.0])
        c = o * RR
        x, y = o * math.sin(tw) + z * math.cos(tw), o * math.cos(tw) - z * math.sin(tw)
        w = wide * (1 + grow * math.cos(a))
        v += [c + x * p * w + y * q * thick for p, q in prof]
    f = [(i * k + j, i * k + (j + 1) % k, ((i + 1) % n) * k + (j + 1 + (k // 2 if i == n - 1 else 0)) % k, ((i + 1) % n) * k + (j + (k // 2 if i == n - 1 else 0)) % k) for i in range(n) for j in range(k)]
    g.add(at(M, np.array(v)), f, mat)
    line = []
    for i in range(2 * n):                            # the light runs along the middle of the band, twice round before it meets itself
        a = 2 * math.pi * i / n
        tw = half_turns * a / 2
        o, z = np.array([math.cos(a), math.sin(a) * squash, 0]), np.array([0, 0, 1.0])
        line.append(o * RR + (o * math.cos(tw) - z * math.sin(tw)) * thick * .99)
    P = at(M, np.array(line))
    g.wire([tuple(p) for p in P], thick * .20, BLACK, 5, closed=True)
    N = at(M, np.array(line) * 1.0)
    return P


def derelict():
    import build_station as B
    fresh(21)
    root = bring_in("open_horizon.glb", MAROWEN)
    root.name = "Derelict"
    root.matrix_world = Matrix()
    bpy.context.view_layer.update()
    doors = {n: bpy.data.objects[n] for n in ("BayDoor_Port", "BayDoor_Starboard")}
    drop = ("BayField", "FieldCoilGlow", "MainEngineGlow", "Escape", "Dock", "Trigger", "Muzzle", "Launcher", "Tractor", "FTL", "Main_", "RCS", "Grab", "Garden", "Airlock_", "Port_", "ShutterAxis", "Collision_GardenShutter")
    for ob in list(root.children_recursive):
        if ob.name in bpy.data.objects and ob.name.startswith(drop) and not ob.name.startswith(("GardenArmor", "GardenShutter")):
            for c in list(ob.children):
                m = c.matrix_world.copy()
                c.parent = root
                c.matrix_parent_inverse = Matrix()
                c.matrix_basis = m
            bpy.data.objects.remove(ob)
    bpy.context.view_layer.update()
    for n, o in doors.items():                        # one leaf fully open, the other jammed part way
        o.matrix_world = Matrix.Translation(o.matrix_world.translation) @ R(-104 if n.endswith("Port") else 74, "Z")
    for ob in bpy.data.objects:
        ob.animation_data_clear()
    seen = {}
    names = set()
    for ob in visible_meshes(root):
        names |= {s.material.name for s in ob.material_slots if s.material}
    print("CHECK old materials:", sorted(names))
    # one side is already somebody else's: color by a slanting line across the ship
    side = lambda P: P[:, 0] * .95 - P[:, 1] * .16 + 30
    old = [m for m in bpy.data.materials if m not in MATS]
    for ob in visible_meshes(root):
        ob.data = ob.data.copy()
        recolor(ob, side, 8, 21)
    g = Geo()
    rng = np.random.default_rng(8)
    tree = B.tree_of([o.name for o in visible_meshes(root) if o.name.startswith("Hull_")])
    n = 0
    for i in range(46):                               # roots over the hull, and torn ends where it pulled free
        y = rng.uniform(-40, 48)
        x0 = -40
        pts = []
        yy, z = y, rng.uniform(-4, 4)
        for x in np.linspace(-32, rng.uniform(-18, 4), 22):
            hit = tree.ray_cast(V((x, yy, 40)), V((0, 0, -1))) if i % 3 else tree.ray_cast(V((x, yy, -40)), V((0, 0, 1)))
            yy += rng.normal(0, .35)
            if hit[0] is None:
                if len(pts) > 3:
                    break
                pts = []
                continue
            pts.append(hit[0])
        if len(pts) > 3:
            n += 1
            for _ in range(12):                       # growth has no corners
                pts = [pts[0], *[(a + b * 2 + c) / 4 for a, b, c in zip(pts, pts[1:], pts[2:])], pts[-1]]
            g.wire(pts, np.linspace(rng.uniform(.5, 1.1), .1, len(pts)), PORCELAIN, 7)
            if i % 3 == 1:
                e = pts[0]
                far, sway, lag = rng.uniform(5, 11), rng.uniform(-.9, .9), rng.uniform(0, 3)
                w = [e + V((-k, sway * math.sin(k * .45 + lag) * k * .22 - sway * k * .05, -k * k * .07)) for k in np.linspace(0, far, 13)]
                g.wire(w, np.linspace(.6, .05, 13), PORCELAIN, 6)
    g.obj("Torn_Roots", root, angle=60)
    # what is in the bay: two cradles they pushed out of their own hold, cut leads, and a lamp still burning
    from build_rooms import cradle_mesh
    floor = max((o.matrix_world @ v.co).z for o in root.children_recursive if o.name.startswith("Collision_BayFloor") for v in o.data.vertices)
    cr = cradle_mesh().mesh("Cradle")
    for i, (x, y, r, tip) in enumerate(((-4.2, 12, 100, 0), (3.6, 10.6, 60, 78))):
        ob = inst(f"Empty_Cradle_{i + 1}", cr, root, T(x, y, floor + (0 if not tip else .55)) @ R(r, "Z") @ R(tip, "Y"))
    g = Geo()
    for k in range(7):
        a = V((-4.2 + .15 * k, 11.4, floor + .3))
        g.wire([a, a + V((.3 * k - .6, -1.0, .15)), a + V((.5 * k - 1.2, -2.2 - .2 * k, .05 - .25))], .035, BLACK, 5)
    g.box(T(.2, 7.4, floor + .35), (1.1, .6, .7), TAKEN, .06, color=(.10, .26, .26))
    g.lathe(T(.2, 7.4, floor + .70), [(0, .09), (.05, .08), (.06, .05), (.24, .05), (.26, .08), (.30, .02)], [METAL, METAL, METAL, CABIN, METAL], n=12)
    g.wire([(.2 + .5 * math.cos(q), 7.4, floor + .7 + .5 * math.sin(q)) for q in np.linspace(-.3, math.pi + .3, 9)], .02, METAL, 5)
    g.obj("Left_Behind", root)
    empty("Entry_01", root, T(0, 26, (floor + 1.2)) @ R(180, "Z") if False else T(0, 25, floor + 1.0), 1)
    empty("Interact_01", root, T(.2, 8.4, floor), .5)
    empty("Interact_02", root, T(-4.2, 13.4, floor), .5)
    mats = {s.material.name for o in visible_meshes(root) for s in o.material_slots if s.material}
    print(f"BUILD derelict triangles {triangles(root):,}, {len(mats)} materials, floor {floor:.2f}, roots {n}")
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "space", "derelict.blend"))
    export("space/derelict.glb", root)


def recolor(ob, measure, near, far):
    """Old paint on one side, porcelain on the other. Every light is out except on the porcelain."""
    from mathutils import noise
    me = ob.data
    mats = [s.material for s in ob.material_slots]
    base, kind = [], []
    for m in mats:
        b = m.node_tree.nodes.get("Principled BSDF") if m and m.use_nodes else None
        c = np.array(b.inputs["Base Color"].default_value[:3]) if b else np.array([.3, .3, .3])
        glow = b.inputs["Emission Strength"].default_value > .05 and max(b.inputs["Emission Color"].default_value[:3]) > .05 if b else False
        base.append(np.array([.02, .02, .022]) if glow else c * .80)
        kind.append(glow)
    nf = len(me.polygons)
    mi, total = np.empty(nf, np.int32), np.empty(nf, np.int32)
    me.polygons.foreach_get("material_index", mi)
    me.polygons.foreach_get("loop_total", total)
    co = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get("co", co)
    P = at(ob.matrix_world, co.reshape(-1, 3))
    wob = np.array([noise.noise(V(p * .16)) for p in P]) * 9
    k = smoothstep(near, far, measure(P) + wob)
    lv = np.empty(len(me.loops), np.int32)
    me.loops.foreach_get("vertex_index", lv)
    fl = np.repeat(np.arange(nf), total)
    kk = k[lv][:, None]
    old = np.array(base)[mi][fl]
    dark = np.array(kind)[mi][fl][:, None]
    col = old * kk + np.where(dark, np.array([.02, .018, .02]), np.array(SKIN_RGB)) * (1 - kk)
    me.materials.clear()
    me.materials.append(MATS[TAKEN])
    me.polygons.foreach_set("material_index", np.zeros(nf, np.int32))
    for a in list(me.color_attributes):
        me.color_attributes.remove(a)
    a = me.color_attributes.new("Color", "FLOAT_COLOR", "CORNER")
    a.data.foreach_set("color", np.column_stack([col, np.ones(len(col))]).astype(np.float32).ravel())
    me.update()


def beacon():
    fresh(22)
    root = empty("Standing_Invitation", None)
    g = Geo()
    line = twist_ring(g, R(90, "X"), 6.2, 1.25, .34, grow=.35)
    g.wire([tuple(p) for p in line], .045, ROSE, 5, closed=True)
    for a in (35, 145, 270):                          # stays that hold the heart in the middle of the ring
        q = math.radians(a)
        p = V((5.9 * math.cos(q), 0, 5.9 * math.sin(q)))
        g.wire([p, p * .62 + V((0, .35, 0)), p * .26], [.26, .13, .17], PORCELAIN, 10)
    g.lathe(aim((0, 0, 0), (0, -1, 0)), [(-1.5, .35), (-1.3, .85), (-.4, 1.25), (.5, 1.18), (.9, .95), (.9, .82), (.6, .75)], [PORCELAIN] * 4 + [BLACK] * 2, (BLACK, BLACK), 40)
    for k in range(6):                                # dark ribs that shed the little heat it makes
        g.torus(aim((0, 1.0 - .17 * k, 0), (0, -1, 0)), .98 + .045 * k, .035, EMBER if k % 2 else SHADE, 36, 5)
    for i in range(6):                                # station-keeping jets on the ring
        q = math.radians(60 * i + 12)
        p = V((7.4 * math.cos(q), 0, 7.4 * math.sin(q)))
        for d in (V((math.cos(q), 0, math.sin(q))), V((0, 1, 0)), V((0, -1, 0))):
            g.lathe(aim(p * .985 + d * .16, d), [(-.25, .10), (.10, .16), (.10, .12), (-.02, .07)], [METAL, METAL, BLACK], (None, BLACK), 10)
        g.ball(Matrix.Translation(p * .98), (.32, .26, .32), PORCELAIN, 12, 8)
    g.box(T(0, 1.52, -.55), (.7, .2, .5), PORCELAIN, .06)      # service panel, a grip on each side
    g.box(T(0, 1.63, -.55), (.52, .02, .34), BLACK, .005)
    g.wire([(x, 1.645, -.55 + .05 * math.sin(9 * x)) for x in np.linspace(-.2, .2, 9)], .006, ROSE, 4)
    for s in (-1, 1):
        g.wire([(s * .42, 1.45, -.75), (s * .46, 1.72, -.72), (s * .46, 1.72, -.38), (s * .42, 1.45, -.35)], .025, METAL, 6)
    g.obj("Beacon_Body", root, angle=50)
    h = Geo()
    h.ball(None, (.62, .30, .62), ROSE, 24, 12)
    heart = h.obj("Beacon_Heart", root)
    heart.location = (0, -.92, 0)
    animate(heart, "Beacon_Pulse", "scale", [(1, (.55,) * 3), (22, (1.15,) * 3), (40, (.85,) * 3), (52, (1.05,) * 3), (96, (.55,) * 3)])
    for i in range(3):                                # rings of light that open outward, one after another
        h = Geo()
        h.torus(R(90, "X"), 1.0, .028, ROSE, 56, 6)
        ob = h.obj(f"Beacon_Ring_{i + 1}", root)
        ob.location = (0, -1.0 - .16 * i, 0)
        a, b = (1.2 + .7 * i,) * 3, (1.9 + 1.15 * i,) * 3
        ob.scale = a
        animate(ob, "Beacon_Pulse", "scale", [(1, a), (14 + 9 * i, a), (48 + 9 * i, b), (96, a)])
    empty("Interact_01", root, T(0, 2.6, -.55), .5)
    for i in range(12):
        q = [2 * math.pi * (i + e) / 12 for e in (0, 1)]
        collider(f"Collision_Ring_{i + 1:02d}", root, [(r * math.cos(a), y, r * math.sin(a)) for a in q for r in (4.9, 7.5) for y in (-1.3, 1.3)])
    collider("Collision_Heart", root, [(1.3 * math.cos(a), y, 1.3 * math.sin(a)) for a in np.arange(0, 6.2, .7) for y in (-1.6, 1.7)])
    print(f"BUILD beacon triangles {triangles(root):,}")
    export("space/beacon.glb", root)


def satellites():
    fresh(23)
    root = empty("Listener", None)                    # a flower of nine ribs round a black ear; no dish, no panels
    g = Geo()
    g.lathe(None, [(-5.2, .20), (-4.6, .55), (-2.0, .72), (0, 1.05), (.9, 1.35), (1.25, 1.25), (1.3, 1.0), (.7, .8)], [PORCELAIN] * 5 + [BLACK] * 2, (BLACK, BLACK), 36)
    g.ball(T(0, 0, .95), (.78, .78, .5), BLACK, 24, 10)
    g.torus(T(0, 0, 1.33), 1.12, .03, ROSE, 40, 5)
    for i in range(9):
        a = 2 * math.pi * i / 9
        o = V((math.cos(a), math.sin(a), 0))
        P = [o * r + V((0, 0, z)) for r, z in ((1.1, .4), (2.3, 1.1), (3.9, 2.7), (5.0, 4.9), (5.35, 7.2))]
        g.wire(P, [.22, .17, .13, .09, .05], PORCELAIN, 8)
        g.ball(Matrix.Translation(P[-1]), .15, BLACK, 10, 7)
        g.torus(aim(P[2], P[3] - P[1]), .20, .04, ROSE, 14, 5)
        for z in (.33, .66):
            pass
    for r, z in ((3.05, 1.8), (4.55, 3.85)):          # two hoops tie the ribs
        g.torus(T(0, 0, z), r, .045, METAL, 54, 5)
    for k in range(7):
        g.torus(T(0, 0, -4.2 + .32 * k), .62 + .03 * k, .045, EMBER if k % 2 else SHADE, 30, 5)
    for i in range(4):
        q = math.radians(90 * i + 45)
        p = V((.75 * math.cos(q), .75 * math.sin(q), -1.6))
        for d in (V((math.cos(q), math.sin(q), 0)), V((0, 0, -1))):
            g.lathe(aim(p, d), [(-.15, .08), (.22, .12), (.22, .09), (.08, .05)], [METAL, METAL, BLACK], (None, BLACK), 10)
    g.obj("Listener_Body", root, angle=50)
    turn = Geo()
    turn.torus(None, 1.9, .05, PORCELAIN, 48, 6)
    for i in range(3):
        q = 2 * math.pi * i / 3
        turn.ball(T(1.9 * math.cos(q), 1.9 * math.sin(q), 0), .17, ROSE, 10, 7)
    ob = turn.obj("Listener_Halo", root)
    ob.location = (0, 0, 2.2)
    animate(ob, "Listen", "rotation_euler", [(1, (0, 0, 0)), (241, (0, 0, 2 * math.pi / 3))], False)
    empty("Interact_01", root, T(0, -1.6, -2.6), .5)
    collider("Collision_Body", root, [(r * math.cos(a), r * math.sin(a), z) for a in np.arange(0, 6.2, .7) for r, z in ((.5, -5.2), (1.4, 1.3))])
    collider("Collision_Ribs", root, [(r * math.cos(a), r * math.sin(a), z) for a in np.arange(0, 6.2, .7) for r, z in ((1.2, .3), (5.4, 7.3))])
    print(f"BUILD satellite_a triangles {triangles(root):,}")
    export("space/satellite_a.glb", root)

    fresh(24)
    root = empty("Ferryman", None)                    # a long shell over a lit platform, open along one side, with a bench inside
    g = Geo()
    a = np.linspace(math.radians(38), math.radians(207), 21)
    ys = np.linspace(-6.0, 6.0, 15)
    k = lambda y: (1 - abs(y / 6.4) ** 3) ** .5
    out = np.array([[(3.2 * k(y) * math.cos(q) - .2, y, 2.9 * k(y) * math.sin(q) + .9) for q in a] for y in ys])
    inn = np.array([[(2.95 * k(y) * math.cos(q) - .2, y * .985, 2.65 * k(y) * math.sin(q) + .9) for q in a] for y in ys])
    rim = lambda A: np.concatenate([A[0], A[1:, -1], A[-1, -2::-1], A[-2:0:-1, 0]])
    c = (-.2, 0, .9)
    g.sheet(out, PORCELAIN, c, False)
    g.sheet(inn, SHADE, c)
    n0 = len(g.f)
    g.grid([rim(out), rim(inn)], PORCELAIN, wrap_v=True, orient=False)
    g.wire([tuple(p) for p in rim((out + inn) / 2)], .11, PORCELAIN, 8, closed=True)
    g.slab(T(-.2, 0, -.95), oval(5.6, 11.2, 3, 40), -.35, 0, PORCELAIN, .12)
    g.slab(T(-.2, 0, -.95), oval(4.6, 10.0, 3, 40), 0, .02, BLACK, .02, bottom=False)
    for y in ys[1:-1:2]:
        g.wire([(3.0 * k(y) * math.cos(q) - .2, y, 2.70 * k(y) * math.sin(q) + .9) for q in a[::2]], .06, PORCELAIN, 6)
    for x in (-1.0, .6):
        g.wire([(x, y, 3.25 * k(y) + .1) for y in np.linspace(-4.2, 4.2, 9)], .05, CABIN, 6)
    g.box(T(-1.75, 0, -.5), (.55, 5.4, .09), PORCELAIN, .04)
    g.box(T(-1.75, 0, -.445), (.46, 5.2, .03), BLACK, .01)
    for y in (-2.2, 0, 2.2):
        g.lathe(T(-1.75, y, -.94), [(0, .20), (.05, .16), (.12, .06), (.40, .10)], PORCELAIN, n=14)
    for s in (-1, 1):                                 # tanks and engines at the ends, collars to dock with
        g.lathe(aim((-.2, s * 5.7, .5), (0, s, 0)), [(-.6, 1.5), (.3, 1.75), (1.5, 1.6), (2.2, 1.0), (2.4, .5)], [PORCELAIN, PORCELAIN, SHADE, BLACK], (None, BLACK), 32)
        for q in range(5):
            g.torus(aim((-.2, s * (6.3 + .2 * q), .5), (0, s, 0)), 1.74 - .02 * q, .04, EMBER if q % 2 else SHADE, 32, 5)
        for q in (20, 110, 200, 290):
            t = math.radians(q)
            d = V((math.cos(t), 0, math.sin(t)))
            g.lathe(aim(V((-.2, s * 7.3, .5)) + d * 1.5, d), [(-.2, .10), (.25, .16), (.25, .12), (.08, .07)], [METAL, METAL, BLACK], (None, BLACK), 10)
        g.box(T(-1.2, s * 4.3, .05), (.8, .7, 2.0), PORCELAIN, .12)
        g.wire([(-.79, s * 4.3 + .05 * math.sin(5 * z), z) for z in np.linspace(-.7, .9, 7)], .012, ROSE, 4)
    rail_ = [(2.35, y, .15) for y in np.linspace(-3.6, 3.6, 9)]
    g.wire([p for p in rail_ if p[1] < -.9], .035, METAL, 6)
    g.wire([p for p in rail_ if p[1] > .8], .035, METAL, 6)
    for p in rail_:
        if abs(p[1]) > .85:
            g.tube(p, (p[0], p[1], -.95), .025, METAL, 5)
    g.obj("Ferryman_Shell", root, angle=45)
    m = frame((2.42, 0, .92), (0, 1, 0), (0, 0, 1), (1, 0, 0))
    bay_field("BayField_01", root, m, oval(9.6, 3.4, 4, 40), field_material())
    h = Geo()
    h.torus(None, .34, .05, ROSE, 28, 6)
    ob = h.obj("Ferryman_Halo", root)
    ob.location = (-.3, 0, 2.6)
    animate(ob, "Welcome_Glow", "scale", [(1, (1, 1, 1)), (40, (1.6, 1.6, 1.6)), (80, (1, 1, 1))])
    empty("Interact_01", root, T(.6, 0, -.93), .5)
    empty("Entry_01", root, T(1.8, 0, -.93) @ R(90, "Z"), .5)
    for name, c_, s_ in (("Floor", (-.2, 0, -1.1), (5.4, 11, .3)), ("Back", (-3.1, 0, 1), (.4, 10, 3.6)), ("Roof", (-.4, 0, 3.75), (4.4, 9, .3)), ("EndA", (-.2, 6.6, .5), (3.4, 2.6, 3.4)), ("EndB", (-.2, -6.6, .5), (3.4, 2.6, 3.4))):
        collider(f"Collision_{name}", root, box_points(c_, s_))
    print(f"BUILD satellite_b triangles {triangles(root):,}")
    export("space/satellite_b.glb", root)


if __name__ == "__main__":
    os.makedirs(os.path.join(HERE, "space"), exist_ok=True)
    if not PICK or "derelict" in PICK:
        derelict()
    if not PICK or "beacon" in PICK:
        beacon()
    if not PICK or "satellites" in PICK:
        satellites()
    if PICK and (wanted("33_derelict") or "bay33" in PICK):
        fresh()
        r = bring_in("space/derelict.glb")
        st = Stage(lens=50)
        st.point((0, 8, -9), 900, (1, .7, .45), .4)
        if wanted("33_derelict"):
            st.frame_up((-.75, .95, .34), (-.6, 1, .8), (.7, -.8, .4), corners(visible_meshes(r)), .02)
            st.shoot("33_derelict")
        if "bay33" in PICK:
            st.look_from((1.5, 34, -8.5), (-.5, 8, -11), 30)
            st.shoot("bay33")
    if PICK and wanted("34_beacon"):
        fresh()
        r = bring_in("space/beacon.glb")
        only("Beacon_Pulse")
        bpy.context.scene.frame_set(40)
        st = Stage(lens=55)
        st.frame_up((-.6, -1, .35), (-.9, -.5, .9), (.9, .6, .2), corners(visible_meshes(r)), .08)
        st.shoot("34_beacon")
    if PICK and wanted("35_satellites"):
        fresh()
        a, b = bring_in("space/satellite_a.glb"), bring_in("space/satellite_b.glb")
        a.matrix_world = T(-9.5, 0, 0) @ R(28, "Y") @ R(-38, "X")
        b.matrix_world = T(6.8, 0, 0) @ R(-68, "Z") @ R(8, "X")
        bpy.context.view_layer.update()
        st = Stage(lens=55)
        st.point((6.5, 0, 1.6), 120, (1, .85, .78), .5)
        st.frame_up((-.02, -1, .22), (-.6, -.8, .9), (.9, .6, .2), corners(visible_meshes(a) + visible_meshes(b)), .05)
        st.shoot("35_satellites")
