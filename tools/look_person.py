"""Pictures of a finished person straight from the .glb, lit like a room:  python tools/run_blender.py tools/look_person.py <glb> <out prefix> [clip=Walk] [at=0.3] view ...

Views: seat seat2 grip whole back face side hand chest cuff belt feet
"""
import os
import sys

import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True
import person  # noqa: E402

GLB, OUT, *REST = sys.argv[sys.argv.index("--") + 1:]
opt = dict(a.split("=") for a in REST if "=" in a)
views = [a for a in REST if "=" not in a] or ["whole", "face"]
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.fps = 30
bpy.ops.import_scene.gltf(filepath=GLB)
rig = next(o for o in sc.objects if o.type == "ARMATURE")
for o in sc.objects:
    if o.name.startswith(("Collision", "Icosphere")):
        o.hide_render = True
    ad = o.animation_data
    if ad:
        ad.action = None
        for t in ad.nla_tracks:
            t.mute = t.name.split(".")[0] != opt.get("clip", "-")
    if o.type == "MESH" and o.data.shape_keys and o.data.shape_keys.animation_data:
        o.data.shape_keys.animation_data_clear()
    if o.type == "MESH" and o.data.shape_keys and "face" in opt:
        o.data.shape_keys.key_blocks[opt["face"]].value = 1
if "clip" in opt:
    a = next(t.strips[0] for t in rig.animation_data.nla_tracks if not t.mute)
    f = a.frame_start + float(opt.get("at", .3)) * (a.frame_end - a.frame_start)
    sc.frame_set(int(f), subframe=f % 1)
bpy.context.view_layer.update()
pos = lambda b: np.array(rig.matrix_world @ rig.pose.bones[b if b in rig.pose.bones else b.replace("middle_01", "fingers")].head)
eye = pos("head") + np.array([0, -.08, .09])
shot = person.studio(eye)
for o in list(sc.objects):
    if o.type == "LIGHT":
        o.data.energy *= 4.2
        o.location = Vector(eye) + (o.location - Vector(eye)) * 2.0
        o.data.size *= 1.6
person_light = bpy.data.objects.new("low", bpy.data.lights.new("low", "AREA"))
person_light.data.energy, person_light.data.size, person_light.location = 45, 2, (-1.6, -2.6, .9)
person_light.rotation_euler = (Vector((0, 0, .8)) - person_light.location).to_track_quat("-Z", "Y").to_euler()
sc.collection.objects.link(person_light)
me = bpy.data.meshes.new("floor")
me.from_pydata([(-6, -6, 0), (6, -6, 0), (6, 6, 0), (-6, 6, 0)], [], [(0, 1, 2, 3)])
me.materials.append(person.material("floor", flat=(.10, .11, .125), rough=.45))
sc.collection.objects.link(bpy.data.objects.new("floor", me))
sc.cycles.samples = int(opt.get("samples", 80))
mid = np.array([eye[0], eye[1] + .05, 0])
hand, chest, hips = pos("middle_01_L"), pos("chest"), pos("hips")
V = {"whole": (mid + [-1.5, -4.6, 1.35], mid + [0, 0, .95], 72), "back": (mid + [1.7, 4.4, 1.5], mid + [0, 0, .95], 72), "face": (eye + [-.22, -1.05, .02], eye + [0, 0, -.045], 92),
     "side": (eye + [-1.0, -.15, .05], eye + [0, .05, -.03], 88), "hand": (hand + [.32, -.62, .16], hand, 80), "chest": (chest + [.22, -.95, .20], chest + [.05, 0, .14], 60),
     "cuff": (pos("hand_L") + [.42, -.42, .16], pos("hand_L") + [0, 0, .05], 75), "belt": (hips + [-.2, -.85, .15], hips + [0, 0, .06], 62), "feet": (mid + [-.7, -1.5, .5], mid + [0, -.05, .12], 70),
     "grip": ((pos("hand_L") + pos("hand_R")) / 2 + [-.75, -.75, .25], (pos("middle_01_L") + pos("middle_01_R")) / 2, 75),
     "seat": (hips + [-1.5, -.9, .35], hips + [0, -.1, .05], 70), "seat2": (hips + [1.6, -.2, .3], hips + [0, -.1, .05], 70),
     "threequarter": (eye + [.75, -2.3, .05], eye + [0, 0, -.30], 80)}
for v in views:
    a, b, lens = V[v]
    shot(f"{OUT}_{v}.png", tuple(a), tuple(b), lens, (900, 1100))
