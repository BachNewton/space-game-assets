"""python tools/run_blender.py tools/inside_out.py <room.glb> ... : surfaces that show their back to somebody standing in the room.

Looks around from eye height at many places on the floor. A surface seen from behind breaks baked light and lets sunlight leak, even when its
material is drawn from both sides. Lists the parts and materials with the largest share, and how thick the outer shell is behind what is seen.
It looks from the model's markers (Stand_, Interact_, Seat_, Entry_). A model without them fails, and so does this run: nothing was measured.
"""
import math, os, random, sys
from collections import Counter
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

empty_handed = []
for path in sys.argv[sys.argv.index("--") + 1:]:
    name_ = "/".join(os.path.abspath(path).replace(os.sep, "/").split("/")[-2:])       # several cultures have an airlock_interior.glb
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=os.path.abspath(path))
    V, F, who = [], [], []
    dg = bpy.context.evaluated_depsgraph_get()
    for o in bpy.context.scene.objects:
        if o.type != "MESH" or o.name.startswith(("Collision", "Trigger", "Icosphere")): continue
        me, n, flip = o.data, len(V), o.matrix_world.determinant() < 0
        V += [o.matrix_world @ v.co for v in me.vertices]
        for p in me.polygons:
            ids = [n + i for i in p.vertices]
            F.append(ids[::-1] if flip else ids); who.append((o.name, me.materials[p.material_index].name if me.materials else "-"))
    tree = BVHTree.FromPolygons(V, F)
    marks = [o.matrix_world.translation.copy() for o in bpy.context.scene.objects if o.type == "EMPTY" and o.name.startswith(("Stand_", "Interact_", "Seat_", "Entry_"))]
    rnd = random.Random(4); seen = back = thin = solid = 0; bad = Counter(); all_ = Counter()
    for m in marks:
        eye = m + Vector((0, 0, 1.6))
        for k in range(6000):
            z = rnd.uniform(-1, 1); a = rnd.uniform(0, math.tau); s = math.sqrt(1 - z * z); d = Vector((s * math.cos(a), s * math.sin(a), z))
            at, n, i, dist = tree.ray_cast(eye, d)
            if at is None: continue
            name, mat = who[i]
            if "lass" in mat or "eaves" in mat: continue
            seen += 1; all_[name, mat] += 1
            if n.dot(d) > 0: back += 1; bad[name, mat] += 1
            if dist > 1.5:
                h = tree.ray_cast(at + d * .0005, d)
                thin, solid = (thin + 1, solid) if h[0] is None else (thin, solid + 1)
    if not seen:
        empty_handed.append(name_)
        print(f"INSIDE OUT FAILED {empty_handed[-1]}: " + (f"{len(marks)} markers, but nothing in sight of them: nothing measured" if marks else "no markers: nothing measured"))
        continue
    print(f"INSIDE OUT {name_}: {100 * back / max(seen, 1):.1f}% of what is seen shows its back; {100 * thin / max(thin + solid, 1):.1f}% of the far surfaces have nothing behind them ({len(marks)} places)")
    for (name, mat), c in bad.most_common(12):
        print(f"    {100 * c / seen:5.2f}%  {name} / {mat}  ({100 * c / all_[name, mat]:.0f}% of it)")
if empty_handed:
    print(f"INSIDE OUT FAILED for {len(empty_handed)}: {', '.join(empty_handed)}")
    sys.exit(1)
