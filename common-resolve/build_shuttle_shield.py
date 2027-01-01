"""Draws the Good Errand's shield round it: a skin of light, as round the ship, with the same pictures.

    python tools/run_blender.py --shape common-resolve/build_shuttle_shield.py [model=<good_errand.glb>] [out=<folder>]

Writes effects/good_errand_shield.glb with ShieldFlow and ShieldEdge. It fits with the petals folded, closed, and with the legs in; with the legs out the craft stands on the ground and needs none.
Run it after build_shuttle.py and after build_ship_heart.py, which makes effects/shield.glb.
"""
import math
import os
import re
import sys

import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ARGS = dict(a.split("=", 1) for a in sys.argv[sys.argv.index("--") + 1:] if "=" in a) if "--" in sys.argv else {}
MODEL, OUT = ARGS.get("model", os.path.join(HERE, "good_errand.glb")), ARGS.get("out", HERE)
ROWS, AROUND, CLEAR, MID = 48, 72, .55, .15          # rings along it, steps round it, how near it comes, and how high its axis runs

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=MODEL)
P = []
for when in ("start", "end"):                        # petals folded, and closed
    for o in bpy.data.objects:
        ad = o.animation_data
        if not ad:
            continue
        ad.action = None
        for t in ad.nla_tracks:
            t.mute = True
        for t in [t for t in ad.nla_tracks if re.fullmatch(r"Petal_\d\d_Close", t.name)]:
            act = t.strips[0].action
            for c in act.layers[0].strips[0].channelbag(t.strips[0].action_slot).fcurves:
                getattr(o, c.data_path)[c.array_index] = c.evaluate(act.frame_range[0 if when == "start" else 1])
    bpy.context.view_layer.update()
    for o in bpy.data.objects:
        if o.type == "MESH" and not o.name.startswith(("Collision", "Trigger", "Gear_0", "Ramp_Lip", "Icosphere")):
            a = np.empty(len(o.data.vertices) * 3, np.float32)
            o.data.vertices.foreach_get("co", a)
            M = np.array(o.matrix_world)
            P.append(a.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3])
P = np.concatenate(P) - np.array((0, 0, MID))
T = math.tau
lo, hi = P[:, 1].min(), P[:, 1].max()
Y0, Y1 = lo - 1.25, hi + 1.15
ys = np.array([Y0 + (Y1 - Y0) * (i / ROWS - .125 * math.sin(T * i / ROWS)) for i in range(ROWS + 1)])
r, a = np.hypot(P[:, 0], P[:, 2]), np.arctan2(P[:, 2], P[:, 0])
need = np.zeros((ROWS + 1, AROUND))
i0, k0 = np.interp(P[:, 1], ys, range(ROWS + 1)), a / T * AROUND
for di in range(-1, 3):
    for dk in range(-2, 4):
        np.maximum.at(need, (np.clip(np.floor(i0).astype(int) + di, 0, ROWS), (np.floor(k0).astype(int) + dk) % AROUND), r)
need += CLEAR
ends = np.array([math.sqrt(max(0, 1 - max(0, (lo + .3 - y) / (lo + .3 - Y0), (y - hi + .3) / (Y1 - hi + .3)) ** 2)) for y in ys])
g = need.copy()
along = lambda g: np.concatenate([g[:1], g[:-1]]) + np.concatenate([g[1:], g[-1:]])     # noqa: E731
for _ in range(90):                                  # taut like a soap film, and never nearer than it may come
    g = np.maximum(need, .25 * (np.roll(g, 1, 1) + np.roll(g, -1, 1) + along(g)))
for _ in range(14):
    g = .2 * (g + np.roll(g, 1, 1) + np.roll(g, -1, 1) + along(g))
g = g * ends[:, None]
near = (g[np.clip(np.round(i0).astype(int), 0, ROWS), np.round(k0).astype(int) % AROUND] - r)[np.interp(P[:, 1], ys, ends) > .8]
print("SHIELD nearest", round(float(near.min()), 2), "m; length", round(Y1 - Y0, 1), "widest", round(float(2 * g.max()), 1))

keep = set(bpy.data.objects)
bpy.ops.import_scene.gltf(filepath=os.path.join(HERE, "effects", "shield.glb"))
mats = {o.name.split(".")[0]: o.data.materials[0] for o in bpy.data.objects if o not in keep and o.type == "MESH"}
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
top = bpy.data.objects.new("shield", None)
bpy.context.scene.collection.objects.link(top)
pt = lambda i, k, o=0.0: ((g[i, k % AROUND] + o) * math.cos(T * k / AROUND), ys[i], MID + (g[i, k % AROUND] + o) * math.sin(T * k / AROUND))     # noqa: E731
for name in ("ShieldFlow", "ShieldEdge"):
    V, F, U = [], [], []
    if name == "ShieldFlow":
        V = [pt(i, k) for i in range(ROWS + 1) for k in range(AROUND + 1)]
        for i in range(ROWS):
            for k in range(AROUND):
                q = [(i, k), (i, k + 1), (i + 1, k + 1), (i + 1, k)]
                F.append([x * (AROUND + 1) + y for x, y in q])
                U += [(2 * y / AROUND, 1.2 * x / ROWS) for x, y in q]
    else:                                            # four bright seams, where the petals meet
        for c in (AROUND // 8, 3 * AROUND // 8, 5 * AROUND // 8, 7 * AROUND // 8):
            n0 = len(V)
            V += [pt(i, c + j, .012) for i in range(ROWS + 1) for j in (-1, 0, 1)]
            for i in range(ROWS):
                for j in range(2):
                    q = [(i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j)]
                    F.append([n0 + x * 3 + y for x, y in q])
                    U += [(4 * x / ROWS, y / 2) for x, y in q]
    me = bpy.data.meshes.new(name)
    me.from_pydata(V, [], F)
    me.materials.append(mats[name])
    me.uv_layers.new(name="UVMap").data.foreach_set("uv", np.array(U, np.float32).ravel())
    me.polygons.foreach_set("use_smooth", [True] * len(F))
    ob = bpy.data.objects.new(name, me)
    ob.parent = top
    bpy.context.scene.collection.objects.link(ob)
os.makedirs(os.path.join(OUT, "effects"), exist_ok=True)
bpy.ops.object.select_all(action="SELECT")
bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, "effects", "good_errand_shield.glb"), export_format="GLB", use_selection=True, export_animations=False)
print("EXPORTED good_errand_shield.glb")
