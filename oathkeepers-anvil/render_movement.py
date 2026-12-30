"""Renders single frames of the movement clips, to check them by eye.

Run:  blender --background --factory-startup --python-exit-code 1 --python render_movement.py -- --out DIR --clips Walk:1,Walk:8 [--file brannoc_crew.glb] [--draft]
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from brannoc import *  # noqa: E402,F403

ONLY, OUT = options(sys.argv)
arg = lambda k, d: sys.argv[sys.argv.index(k) + 1] if k in sys.argv else d
scene = start()
bpy.ops.import_scene.gltf(filepath=os.path.join(HERE, arg("--file", "brannoc_crew.glb")))
rig = next(o for o in scene.objects if o.type == "ARMATURE")
for o in scene.objects:
    o.hide_render = is_helper(o)
print("CHECK clips", {t.name: round(t.strips[0].frame_end - t.strips[0].frame_start) for t in rig.animation_data.nla_tracks})
studio()
cam = camera_and_look()
cam.data.lens = 60
for item in arg("--clips", "Walk:1").split(","):
    name, f = item.split(":")
    rig.animation_data.action = None
    for t in rig.animation_data.nla_tracks:
        t.mute = t.name != name
    scene.frame_set(int(f))
    aim(cam, (3.1, -4.6, 1.25), (0, 0, .78))
    shoot(OUT, f"m_{name}_{int(f):03d}", (900, 1200))
