"""Builds the Threshold: an old human station, still open, with something else growing out of the middle of it.

    python ../tools/run_blender.py build_station.py glb              model
    python ../tools/run_blender.py build_station.py 15 16 17 18 [final]

build_old_station.py makes the human station; run it first.

Its four arms, its berths, clamps, gangways and hangars are the old station's own and still fit the ships they were made for:
that is why ships keep coming. A porcelain loop like Unanimous stands in its hub, round the old tower, and spreads along the arms.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_ship as S
import hull
from kit import *
from mathutils import noise
from mathutils.bvhtree import BVHTree

HUMAN = os.path.join(FLEET, "common-resolve")
K, UP, SIDE = .245, 137.0, -40.0
place = lambda U, v, h=0.0: Matrix.Translation((SIDE, 0, UP)) @ Matrix.Scale(K, 4) @ S.frame_at(U, v, h)


def tree_of(names):
    v, f, n = [], [], 0
    for name in names:
        ob = bpy.data.objects[name]
        p = [ob.matrix_world @ q.co for q in ob.data.vertices]
        v += p
        f += [[i + n for i in q.vertices] for q in ob.data.polygons]
        n += len(p)
    return BVHTree.FromPolygons(v, f)


def become(ob, near, far, measure=None):
    """Lets the old paint fade to porcelain toward the hub. Lights stay on."""
    me = ob.data = ob.data.copy()
    old = [s.material for s in ob.material_slots]
    names = [m.name.split(".")[0] for m in old]
    swap = {"Dark machinery": BLACK, "Cabin light": CABIN, "Field light": ROSE, "Port light": RED, "Starboard light": GREEN, "Window glass": BLACK, "Displays": ROSE}
    base = []
    for m in old:
        b = m.node_tree.nodes.get("Principled BSDF")
        base.append(np.array(b.inputs["Base Color"].default_value[:3]))
    nf = len(me.polygons)
    mi = np.empty(nf, np.int32)
    me.polygons.foreach_get("material_index", mi)
    nv = len(me.vertices)
    co = np.empty(nv * 3)
    me.vertices.foreach_get("co", co)
    P = at(ob.matrix_world, co.reshape(-1, 3))
    wob = np.array([noise.noise(V(p * .035)) for p in P]) * 38
    d = (np.hypot(P[:, 0], P[:, 1]) if measure is None else measure(P)) + wob * (1 if measure is None else .12)
    k = smoothstep(near, far, d)
    loops = np.empty(len(me.loops), np.int32)
    me.loops.foreach_get("vertex_index", loops)
    total = np.empty(nf, np.int32)
    me.polygons.foreach_get("loop_total", total)
    fl = np.repeat(np.arange(nf), total)
    col = np.array(base)[mi][fl] * k[loops][:, None] + np.array(SKIN_RGB) * (1 - k[loops][:, None])
    me.materials.clear()
    used = [TAKEN, PORCELAIN, *sorted(set(swap.values()))]
    for u in used:
        me.materials.append(MATS[u])
    fk = np.zeros(nf)
    np.maximum.at(fk, fl, k[loops])
    new = np.where(fk < .02, 1, 0)
    for i, n in enumerate(names):
        if n in swap:
            sel = mi == i
            new[sel] = used.index(swap[n])
            if n == "Dark machinery":
                new[sel & (fk < .3)] = 1
    me.polygons.foreach_set("material_index", new.astype(np.int32))
    for a in list(me.color_attributes):
        me.color_attributes.remove(a)
    a = me.color_attributes.new("Color", "FLOAT_COLOR", "CORNER")
    a.data.foreach_set("color", np.column_stack([col, np.ones(len(col))]).astype(np.float32).ravel())
    me.update()


def build():
    fresh(12)
    root = bring_in("old_station.glb", os.path.join(HERE, "parts"))
    root.name = "The_Threshold"
    root.matrix_world = Matrix()
    for name in ("Garden", "GardenFrames", "GardenGlass", "BayField_01", "BayField_02"):
        ob = bpy.data.objects.get(name)
        if ob:
            discard(ob)
    bpy.context.view_layer.update()
    skin = tree_of(["Hull"])
    tower = tree_of(["Tower"])
    done = {}
    for ob in visible_meshes(root):
        key = ob.data.name
        if key in done:
            ob.data = done[key]
            continue
        mech = ob.name.startswith(("Berth", "Hangar"))
        become(ob, -999 if mech else 55, -998 if mech else 128)      # the machinery that ships touch is kept as it was
        done[key] = ob.data
    field = field_material()
    for i, s in enumerate((1, -1)):
        m = frame((s * 63.6, 0, .55), (0, s, 0), (0, 0, 1), (s, 0, 0))
        bay_field(f"BayField_{i + 1:02d}", root, m, rect(0, 0, 33.4, 8.6), field)

    # the loop
    g = S.skin(110, True)
    g.v = [np.asarray(v) * K + np.array([SIDE, 0, UP]) for v in g.v]
    g.obj("Loop", root, angle=32)
    rib, seam = Geo(), Geo()
    r = S.rib()
    s = np.linspace(0, FULL_, 3000)
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(hull.surface(s, 0), axis=0), axis=1))]
    n = 104
    for i in range(n):
        rib.paste(r, place(float(np.interp(d[-1] * i / n, d, s)), 0))
    rib.obj("Loop_Coils", root)
    P = np.array([[tuple(place(u, v, -S.DEPTH + h) @ V()) for v, h in ((-1.6, .5), (0, 1.2), (1.6, .5))] for u in np.linspace(0, FULL_, 260)])
    for i in range(len(P) - 1):
        mid = place(np.linspace(0, FULL_, 260)[i], 0, 30) @ V()
        seam.sheet(P[i:i + 2], ROSE, mid)
    seam.obj("Loop_Light", root, angle=80)
    room, rng, k = S.Cargo(), random.Random(6), 0
    for tries in range(900):                          # what this one has already taken in
        name = rng.choice(["horizon", "fortune", "anvil", "lamp", "answer", "memory", "winter", "order"])
        L, W, _ = S.LIB[f"{name}_s"]
        U, v, yaw = rng.random() * FULL_, 0, rng.gauss(0, 12)
        v = rng.uniform(-.9, .9) * hull.half_width(U)
        if (place(U, v) @ V()).z < 62 or not room.block(U, v, L, W, yaw, 8):
            continue
        k += 1
        p = rng.random()
        me = (S.ghost(name, 1.0) if p < .6 else S.taken(name, "b", min(.25 + p, 1), windows=True)).mesh(f"Loop_{name}", 40)
        inst(f"Taken_{k:02d}_{name}", me, root, Matrix.Translation((SIDE, 0, UP)) @ S.frame_at(U, v, 0, yaw) if False else place(U, v) @ R(yaw, "Z"))
        if k == 26:
            break

    # roots along the arms, and a sheath climbing the old tower
    g = Geo()
    for sx in (-1, 1):
        for sy in (-1, 1):
            for j, off in enumerate((-9, 0, 9)):
                reach = rng.uniform(.55, .98)
                pts = []
                for t in np.linspace(0, reach, 20):
                    x = sx * (20 + 58 * math.sin(t * 1.45) + off * (1 - .4 * t) + 3 * math.sin(9 * t + j))
                    y = sy * (26 + 182 * t)
                    hit = skin.ray_cast(V((x, y, 60)), V((0, 0, -1)))
                    if hit[0] is None:
                        break
                    pts.append(hit[0] + V((0, 0, -.6)))
                if len(pts) > 4:
                    rr = np.linspace(5.4, .8, len(pts))
                    g.wire(pts, rr, PORCELAIN, 8)
                    if j == 1:
                        g.wire([p + V((0, 0, float(q) * .96)) for p, q in zip(pts, rr)], rr * .13, ROSE, 5)
                    for p in pts[4::4]:               # little branches gripping the skin
                        for w in (-1, 1):
                            b = [p]
                            for q in (3.5, 7, 9.5):
                                h = skin.ray_cast(V((p.x + w * q, p.y + sy * q * .7, 60)), V((0, 0, -1)))
                                if h[0] is None:
                                    break
                                b.append(h[0] + V((0, 0, -.15)))
                            if len(b) > 2:
                                g.wire(b, np.linspace(1.5, .3, len(b)), PORCELAIN, 6)
    g.obj("Roots", root, angle=60)
    n, rows = 40, []
    for t in np.linspace(0, 1, 12):
        row = []
        for i in range(n):
            a = 2 * math.pi * i / n
            z = 12 + t * (34 + 16 * math.sin(3 * a) + 7 * math.sin(7 * a + 1))
            o = V((math.cos(a), math.sin(a), 0))
            hit = tower.ray_cast(V((0, 0, z)) + o * 60, -o)
            rad = (hit[0] - V((0, 0, z))).length if hit[0] is not None else 11
            row.append(tuple(V((0, 0, z)) + o * (rad + 1.8 * (1 - t) ** .7 - .15 * t + (14 * max(0, .25 - t) * 4) * .5)))
        rows.append(row)
    g = Geo()
    g.grid(rows, PORCELAIN, wrap_v=True)
    g.obj("Tower_Sheath", root, angle=60)

    deck = max((o.matrix_world @ v.co).z for o in root.children_recursive if o.name.startswith("Collision_Hangar") and "Floor" in o.name for v in o.data.vertices)
    for i in range(3, 7):                             # the envoy's origin stands 2 m over the deck
        for w in ("Rest", "Approach", "Hold"):
            ob = bpy.data.objects[f"Dock_{i:02d}_{w}"]
            p = ob.matrix_world.translation.copy()
            ob.matrix_world = Matrix.Translation(V((p.x, p.y, deck + 2.0))) @ ob.matrix_world.to_3x3().to_4x4()
    q = np.linspace(-1, 1, 5)
    for i in range(40):
        u = [2 * math.pi * (i + e) / 40 for e in (0, 1)]
        for h, (a, b) in enumerate(((-1, 0), (0, 1))):
            pts = [place(x + o, (v if o == 0 else -v) * hull.half_width(x) * .97) @ V() for x in u for v in (a, (a + b) / 2, b) for o in (0, 2 * math.pi)]
            collider(f"Collision_Loop_{i * 2 + h + 1:02d}", root, pts)
    n = triangles(root)
    mats = {m.material.name for o in visible_meshes(root) for m in o.material_slots if m.material}
    print(f"BUILD the_threshold triangles {n:,}", "OK" if 50000 <= n <= 150000 else "CHECK LIMIT", len(mats), "materials; hangar deck at", round(deck, 2))
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "the_threshold.blend"))
    export("the_threshold.glb", root)


FULL_ = hull.FULL


def pale(ship):
    """A ship that has already said yes, for the picture of both berths in use."""
    for ob in visible_meshes(ship):
        become(ob, 5000, 5001)


if __name__ == "__main__":
    if not PICK or "glb" in PICK:
        build()
    if PICK and any(wanted(n) for n in ("15_station_hero", "16_station_top", "17_station_docked", "18_station_berth")):
        fresh()
        root = bring_in("the_threshold.glb")
        only("Idle")
        st = Stage(lens=50)
        bpy.context.view_layer.update()
        exact = lambda r, k=60: [o.matrix_world @ v.co for o in visible_meshes(r) for v in list(o.data.vertices)[::k]]
        pts = exact(root)
        for name, view, key, rim in (("15_station_hero", (-.75, -1, .42), (-.95, -.5, .9), (.9, .8, .2)), ("16_station_top", (.02, -.25, 1), (-.7, -.5, .8), (.8, .8, .2))):
            if wanted(name):
                st.frame_up(view, key, rim, pts, .04)
                st.shoot(name)
        if wanted("17_station_docked") or wanted("18_station_berth"):
            only("Idle", "Berth_01*", "Berth_02*")
            bpy.context.scene.frame_set(90)
            ships = []
            for i in (1, 2):
                r = bring_in("common_resolve.glb", HUMAN)
                r.matrix_world = bpy.data.objects[f"Dock_{i:02d}_Rest"].matrix_world.copy()
                ships.append(r)
            pale(ships[1])
            bpy.context.view_layer.update()
            if wanted("17_station_docked"):
                st.frame_up((-.95, -.62, .62), (-.9, -.7, .8), (.9, .8, .3), pts + [p for r in ships for p in exact(r)], .04)
                st.shoot("17_station_docked")
            if wanted("18_station_berth"):
                m = bpy.data.objects["Dock_01_Rest"].matrix_world
                st.light((-.6, 1, .8), (.8, -.4, .3), tuple(m.to_3x3() @ V((.2, 1, .3))))
                out = (bpy.data.objects["Dock_01_Approach"].matrix_world.translation - m.translation).normalized()
                side = V((1, 0, 0))
                st.look_from(m.translation + out * 175 + side * 66 + V((0, 0, 62)), m.translation + out * -30 + V((0, 0, 8)), 34)
                st.shoot("18_station_berth")
