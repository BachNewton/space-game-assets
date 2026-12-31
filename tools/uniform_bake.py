"""Folds of a draped garment into pictures:  python tools/run_blender.py tools/uniform_bake.py <folder> tunic|trousers [size=4096]

Writes <piece>_fold.npy (relief), <piece>_at.npy (where on the flat garment each pixel is) and <piece>_shade.npy (occlusion).
"""
import os
import sys

import bpy
import numpy as np

FOLDER, PIECE, *REST = sys.argv[sys.argv.index("--") + 1:]
SIZE = int(dict(a.split("=") for a in REST).get("size", 4096))
d = np.load(os.path.join(FOLDER, PIECE + ".npz"))
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
bpy.ops.preferences.addon_enable(module="cycles")
P = bpy.context.preferences.addons["cycles"].preferences
P.compute_device_type = "OPTIX"
P.get_devices()
for q in P.devices:
    q.use = q.type == "OPTIX"
sc.render.engine, sc.cycles.device = "CYCLES", "GPU"


def build(name, V, F, uv=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(p) for p in V], [], [tuple(int(i) for i in f if i >= 0) for f in F])
    if uv is not None:
        me.uv_layers.new(name="UVMap").data.foreach_set("uv", uv.ravel())
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    ob = bpy.data.objects.new(name, me)
    sc.collection.objects.link(ob)
    return ob


nl = int(d["faces"].max()) + 1
low, flat = build("low", d["end"][:nl], d["faces"], d["uv"]), build("flat", d["start"][:nl], d["faces"], d["uv"])
high = build("high", d["end"], d["fine"])
s = high.modifiers.new("s", "SUBSURF")
s.levels = s.render_levels = 1
low.data.materials.append(bpy.data.materials.new("m"))
flat.data.materials.append(low.data.materials[0])
high.data.materials.append(bpy.data.materials.new("h"))
nt = low.data.materials[0]
nt.use_nodes = True
tex = nt.node_tree.nodes.new("ShaderNodeTexImage")
nt.node_tree.nodes.active = tex


def bake(kind, name, on, high_=None, samples=1, **kw):
    im = bpy.data.images.new(name, SIZE, SIZE, float_buffer=True, alpha=True, is_data=True)
    im.generated_color = (0, 0, 0, 0)
    tex.image = im
    for o in (low, flat, high):
        o.hide_render = o not in (on, high_)
    bpy.ops.object.select_all(action="DESELECT")
    on.select_set(True)
    if high_:
        high_.select_set(True)
    bpy.context.view_layer.objects.active = on
    sc.cycles.samples = samples
    bpy.ops.object.bake(type=kind, use_selected_to_active=bool(high_), cage_extrusion=.015 if high_ else 0, max_ray_distance=.04 if high_ else 0, margin=12, use_clear=False, **kw)
    a = np.empty(SIZE * SIZE * 4, np.float32)
    im.pixels.foreach_get(a)
    np.save(os.path.join(FOLDER, f"{PIECE}_{name}.npy"), a.reshape(SIZE, SIZE, 4)[::-1].astype(np.float16))
    print("BAKED", name)


bake("NORMAL", "fold", low, high)
bake("POSITION", "at", flat)
w = bpy.data.worlds.new("w")
w.light_settings.distance = .06
sc.world = w
bake("AO", "shade", low, high, 32)
