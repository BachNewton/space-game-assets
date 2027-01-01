"""python tools/run_blender.py tools/windows.py <ship folder> ... : how big a ship's windows are, and what is in front of and behind them.

A station, or any model that isn't in a folder of its own name: give its floor plan and its file, as in open_door=common-resolve/open_door.glb.

Takes every separate pane of window glass or cabin light on the outside of the hull. Reports sizes, panes larger than a person could carry, panes that look
onto the ship itself within 6 m, and panes with a room or hallway of the floor plan within 4 m behind them. Cabins that the floor plan
leaves out also have windows, so the last number is a hint and not a fault.
"""
import json, os, re, sys
from collections import Counter
import bpy, bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
PANE = re.compile(r"window|cabin|lit pane|warm light|glass", re.I)
for ship in sys.argv[sys.argv.index("--") + 1:]:
    ship, _, model = ship.partition("=")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=os.path.join(ROOT, model or os.path.join(ship, ship.replace("-", "_") + ".glb")))
    V, F, panes, mats = [], [], [], Counter()
    for o in bpy.context.scene.objects:
        if o.type != "MESH" or re.match(r"Collision|Trigger|Icosphere|LOD|BayField|Shield", o.name): continue
        bm = bmesh.new(); bm.from_mesh(o.data); bm.transform(o.matrix_world); n = len(V); bm.verts.index_update()
        V += [v.co.copy() for v in bm.verts]; F += [[n + v.index for v in f.verts] for f in bm.faces]
        want = {i for i, m in enumerate(o.data.materials) if m and PANE.search(m.name)}
        if want:
            bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index not in want], context="FACES"); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=.002)
            todo = set(bm.faces)
            while todo:
                f = todo.pop(); part, line = [f], [f]
                while line:
                    for e in line.pop().edges:
                        for g in e.link_faces:
                            if g in todo: todo.discard(g); part.append(g); line.append(g)
                big = max(part, key=lambda q: q.calc_area()); a = sum(q.calc_area() for q in part)
                if a < .02: continue
                nrm = big.normal.copy(); u = nrm.orthogonal().normalized(); pts = [v.co for q in part for v in q.verts]; mid = sum(pts, Vector()) / len(pts)
                best = min(((max(p.dot(x) for p in pts) - min(p.dot(x) for p in pts), max(p.dot(y) for p in pts) - min(p.dot(y) for p in pts)) for k in range(18) for x in [u.copy()] for x in [__import__("mathutils").Matrix.Rotation(k * 3.14159 / 36, 3, nrm) @ u] for y in [nrm.cross(x)]), key=lambda s: s[0] * s[1])
                mat = o.data.materials[big.material_index].name; mats[mat] += 1; panes.append((mid, nrm, max(best), min(best), mat))
        bm.free()
    tree = BVHTree.FromPolygons(V, F)
    plan = json.load(open(os.path.join(ROOT, "floor-plans", ship + ".json"), encoding="utf-8")); ax = plan.get("axes", dict(x=[1, 0, 0], y=[0, 1, 0], z=[0, 0, 1])); X, Y, Z = (Vector(ax[k]) for k in "xyz")
    floor = {d["id"]: d["floor"] for d in plan["decks"]}; boxes = []
    for r in plan["rooms"] + plan["connectors"]:
        f = r.get("floor", floor.get(r.get("deck"))); xs, ys = zip(*r["outline"])
        if f is not None: boxes.append((min(xs), max(xs), min(ys), max(ys), f, f + r["height"]))
    out = []
    for mid, n, w, h, mat in panes:
        clear = []
        for s in (1, -1):
            hit = tree.ray_cast(mid + n * s * .25, n * s, 400)[3]; clear.append(hit or 400)
        if max(clear) < 400 and min(clear) < .5 and max(clear) < .5: continue           # buried in the hull: not a window to the outside
        p = Vector((mid.dot(X), mid.dot(Y), mid.dot(Z))); far = min((max(a - p.x, p.x - b, 0) ** 2 + max(c - p.y, p.y - d, 0) ** 2 + max(e - p.z, p.z - g, 0) ** 2) ** .5 for a, b, c, d, e, g in boxes)
        out.append((w, h, max(clear), far))
    N = len(out) or 1; q = lambda k, f: sorted(x[k] for x in out)[min(N - 1, int(N * f))] if out else 0; pc = lambda c: f"{100 * sum(map(c, out)) / N:.0f}%"
    print(f"WINDOWS {ship}: {len(out)} panes; long side {q(0, .1):.1f}/{q(0, .5):.1f}/{q(0, .9):.1f}/{q(0, .999):.1f} m, short side {q(1, .1):.1f}/{q(1, .5):.1f}/{q(1, .9):.1f} (small/middle/large/largest); over 2.2 m {pc(lambda x: x[0] > 2.2)}; blocked within 6 m {pc(lambda x: x[2] < 6)}; planned room behind {pc(lambda x: x[3] < 4)}; {dict(mats.most_common(4))}", flush=True)
