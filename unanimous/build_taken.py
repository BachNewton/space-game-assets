"""Prepares what the Assent has taken in: simplified pieces of the other cultures' own models, saved as taken_library.npz.

Every ship and station is brought in at true size, closed into one skin, reduced, and colored from its own paint. Each piece is
stored lying in its cradle: X along its length, Z out of the hull that is taking it in, z = 0 at the porcelain's surface.
Needs the other sets' .glb files, and the old human station that build_old_station.py makes. Run:  python ../tools/run_blender.py build_taken.py [name ...]
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import *
from mathutils.bvhtree import BVHTree

RES = os.path.join(FLEET, "common-resolve")
# name: file, triangles while still itself, triangles when half gone, tip over so it lies down (degrees), share of its height sunk
SHIPS = {
    "resolve": (RES + "/common_resolve.glb", 1500, 460, 0, .42), "horizon": (FLEET + "/open-horizon/open_horizon.glb", 1300, 420, 0, .30),
    "reckoning": (FLEET + "/still-reckoning/still_reckoning.glb", 900, 340, 0, .35), "answer": (FLEET + "/unspoken-answer/unspoken_answer.glb", 800, 320, 0, .38),
    "anvil": (FLEET + "/oathkeepers-anvil/oathkeepers_anvil.glb", 1200, 420, 0, .34), "fortune": (FLEET + "/borrowed-fortune/borrowed_fortune.glb", 1200, 420, 0, .34),
    "interest": (FLEET + "/compound-interest/compound_interest.glb", 1100, 400, 0, .50), "winter": (FLEET + "/long-winter/long_winter.glb", 1200, 420, 0, .36),
    "order": (FLEET + "/standing-order/standing_order.glb", 1000, 360, 0, .34), "lamp": (FLEET + "/lamp-unbroken/lamp_unbroken.glb", 1500, 460, 0, .36),
    "memory": (FLEET + "/second-memory/second_memory.glb", 1500, 460, 0, .34),
    "door": (HERE + "/parts/old_station.glb", 2200, 700, 0, .30), "exchange": (FLEET + "/compound-interest/fair_exchange.glb", 1700, 600, 0, .50),
    "proof": (FLEET + "/still-reckoning/long_proof.glb", 1000, 420, 90, .42), "stacks": (FLEET + "/second-memory/open_stacks.glb", 1300, 460, 90, .45)}
PATH = os.path.join(HERE, "taken_library.npz")
store = dict(np.load(PATH)) if os.path.exists(PATH) and PICK else {}


def as_object(name, v, f):
    me = bpy.data.meshes.new(name)
    me.from_pydata(v.tolist(), [], f.tolist())
    return link(bpy.data.objects.new(name, me))


def reduced(ob, voxel, count, soft):
    bpy.context.view_layer.objects.active = ob
    ob.modifiers.clear()
    r = ob.modifiers.new("r", "REMESH")
    r.mode, r.voxel_size, r.adaptivity = "VOXEL", voxel, 0
    if soft:
        s = ob.modifiers.new("s", "SMOOTH")
        s.factor, s.iterations = .5, soft
    ev = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
    n = sum(len(p.vertices) - 2 for p in ev.data.polygons)
    d = ob.modifiers.new("d", "DECIMATE")
    d.ratio = min(1, count / max(n, 1))
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    me.calc_loop_triangles()
    v = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get("co", v)
    t = np.empty(len(me.loop_triangles) * 3, np.int32)
    me.loop_triangles.foreach_get("vertices", t)
    return v.reshape(-1, 3), t.reshape(-1, 3)


for name, (path, fine, coarse, tip, sunk) in SHIPS.items():
    if not wanted(name):
        continue
    fresh()
    root = bring_in(path, "")
    vs, fs, cs, glow, base = [], [], [], [], 0
    for ob in visible_meshes(root):
        if ob.name.startswith(("BayField", "Icosphere", "Shield")):
            continue
        me = ob.data
        me.calc_loop_triangles()
        v = np.empty(len(me.vertices) * 3)
        me.vertices.foreach_get("co", v)
        t = np.empty(len(me.loop_triangles) * 3, np.int32)
        me.loop_triangles.foreach_get("vertices", t)
        mi = np.empty(len(me.loop_triangles), np.int32)
        me.loop_triangles.foreach_get("material_index", mi)
        table, lit = [], []
        for s in ob.material_slots:
            b = s.material.node_tree.nodes.get("Principled BSDF") if s.material and s.material.use_nodes else None
            col = np.array(b.inputs["Base Color"].default_value[:3]) if b else np.array([.3] * 3)
            table.append(col)
            strong = b.inputs["Emission Strength"].default_value > .5 and max(b.inputs["Emission Color"].default_value[:3]) > .1 if b else False
            lit.append(bool(strong and col[0] > .7 and .35 < col[1] < .9 and col[2] < .62))
        table, lit = np.array(table or [[.3] * 3]), np.array(lit or [False])
        mi = np.clip(mi, 0, len(table) - 1)
        vs.append(at(ob.matrix_world, v.reshape(-1, 3)))
        fs.append(t.reshape(-1, 3) + base)
        cs.append(table[mi])
        glow.append(lit[mi])
        base += len(me.vertices)
    discard(root)
    v, f, c, glow = np.vstack(vs), np.vstack(fs), np.vstack(cs), np.concatenate(glow)
    v -= (v.min(0) + v.max(0)) / 2
    if name == "exchange":                                       # its trading halls, without the long berthing arms
        ok = (np.abs(v[f].mean(1)[:, :2]) < 118).all(1)
        f, c, glow = f[ok], c[ok], glow[ok]
        keep, inv = np.unique(f, return_inverse=True)
        v, f = v[keep], inv.reshape(-1, 3)
    quarter = np.array([[0, 1., 0], [-1, 0, 0], [0, 0, 1]]).T                 # turns the bow (-Y) to look along -X
    v = v @ quarter @ np.array(R(tip, "Y"))[:3, :3].T
    if np.ptp(v[:, 1]) > np.ptp(v[:, 0]):
        v = v @ quarter
    v[:, 2] -= v[:, 2].min() + sunk * np.ptp(v[:, 2])
    size = np.ptp(v, axis=0)
    ob = as_object(name, v, f)
    tri = v[f]
    tree = BVHTree.FromPolygons(v.tolist(), f.tolist())
    for tag, count, voxel, soft in (("a", fine, max(size) / 130, 0), ("b", coarse, max(size) / 80, 3)):
        share = 1.0
        for _ in range(3):                                      # what lies deeper is already gone, so spend the triangles above
            w, t = reduced(ob, voxel, count / share, soft)
            total, t = len(t), t[w[t][:, :, 2].max(1) > -6]
            share = max(len(t) / total, .15)
        keep, inv = np.unique(t, return_inverse=True)
        w, t = w[keep], inv.reshape(-1, 3)
        paint = np.array([c[tree.find_nearest(V(p))[2]] for p in w[t].mean(1)])
        store[f"{name}_{tag}_v"], store[f"{name}_{tag}_f"], store[f"{name}_{tag}_c"] = w.astype(np.float32), t.astype(np.int32), paint.astype(np.float32)
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    area = np.linalg.norm(n, axis=1)
    n /= np.maximum(area, 1e-9)[:, None]
    mid = tri.mean(1)
    pick = np.flatnonzero(glow & (mid[:, 2] > 3) & (area > .15) & (area < 12))
    np.random.shuffle(pick)
    store[f"{name}_w"] = np.column_stack([mid[pick], n[pick]])[:160].astype(np.float32)
    U, W = 22, 11                                               # soft relief left when only the ship's outline remains
    x, y = np.linspace(-.56, .56, U) * size[0], np.linspace(-.6, .6, W) * size[1]
    H = np.zeros((U, W))
    for i in range(U):
        for k in range(W):
            hit = tree.ray_cast(V((x[i], y[k], 1e4)), V((0, 0, -1)))
            H[i, k] = max(hit[0].z, 0) if hit[0] is not None else 0
    for _ in range(2):
        P = np.pad(H, 1)
        H = (P[1:-1, 1:-1] * 4 + P[:-2, 1:-1] + P[2:, 1:-1] + P[1:-1, :-2] + P[1:-1, 2:]) / 8
    store[f"{name}_h"], store[f"{name}_s"] = H.astype(np.float32), size.astype(np.float32)
    print("TAKEN", name, "size", size.round(), "tris", len(store[name + "_a_f"]), len(store[name + "_b_f"]), "windows", len(store[name + "_w"]), flush=True)
np.savez_compressed(PATH, **store)
print("BUILD OK", os.path.getsize(PATH) // 1024, "KB")
