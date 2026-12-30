"""Shows what a clip does: pictures of its start, middle and end, close to the parts that move.

    python run_blender.py clip_look.py <model.glb> <clip> <out.png> [near=<part name>] [from=1,-1,.6] [wide=1.0]
"""
import os
import re
import sys

import bpy
from mathutils import Vector

a = sys.argv[sys.argv.index("--") + 1:]
opt = dict(x.split("=", 1) for x in a[3:])
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
bpy.ops.import_scene.gltf(filepath=os.path.abspath(a[0]))
moving, end = [], 1
for o in list(bpy.data.objects):
    if re.match("Collision|Trigger|Icosphere", o.name):
        o.hide_render = True
    ad = o.animation_data
    if ad:
        ad.action = None
        for t in ad.nla_tracks:
            t.mute = t.name.split(".")[0] != a[1]
            if not t.mute:
                moving.append(o)
                end = max(end, t.strips[-1].frame_end)
near = [o for o in bpy.data.objects if o.name == opt.get("near")] or moving
meshes = [m for o in near for m in [o, *o.children_recursive] if m.type == "MESH" and not m.hide_render] or [o for o in bpy.data.objects if o.type == "MESH" and not o.hide_render]
pts = []
for f in (1, end):
    sc.frame_set(int(f))
    dg = bpy.context.evaluated_depsgraph_get()
    pts += [m.matrix_world @ Vector(c) for m in meshes for c in m.evaluated_get(dg).bound_box]
lo, hi = (Vector([g(p[i] for p in pts) for i in range(3)]) for g in (min, max))
mid, r = (lo + hi) / 2, max((hi - lo).length / 2, .02) * float(opt.get("wide", 1))
cam = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
sc.collection.objects.link(cam)
sc.camera = cam
d = Vector([float(x) for x in opt.get("from", "1,-1,.6").split(",")]).normalized()
cam.data.lens, cam.data.clip_start, cam.data.clip_end = 50, r / 50, r * 500
cam.location = mid + d * r * 3.4
cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
w = bpy.data.worlds.new("w")
sc.world = w
w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (.3, .33, .38, 1)
for v, e in (((.5, -.6, 1), 4), ((-1, -.2, .3), 1.5)):
    s = bpy.data.objects.new("s", bpy.data.lights.new("s", "SUN"))
    s.data.energy = e
    s.rotation_euler = Vector(v).to_track_quat("Z", "Y").to_euler()
    sc.collection.objects.link(s)
sc.render.engine = "BLENDER_EEVEE_NEXT"
sc.eevee.taa_render_samples = 16
sc.render.resolution_x, sc.render.resolution_y = 640, 480
names = []
for i, f in enumerate((1, (1 + end) / 2, end)):
    sc.frame_set(int(round(f)))
    sc.render.filepath = os.path.abspath(a[2])[:-4] + f"_{i}.png"
    bpy.ops.render.render(write_still=True)
    names.append(sc.render.filepath)
print("LOOK OK", len(moving), "parts move over", int(end), "frames")
