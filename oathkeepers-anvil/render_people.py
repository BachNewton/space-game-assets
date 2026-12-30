"""Renders the civilians beside a crew member in the gray studio, from the finished files.

Run:  blender --background --factory-startup --python-exit-code 1 --python render_people.py -- [--out DIR] [--draft]
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from brannoc import *  # noqa: E402,F403

ONLY, OUT = options(sys.argv)
scene = start()
for i, (path, yaw, f) in enumerate((("civilians/brannoc_elder.glb", 14, 20), ("civilians/brannoc_resident.glb", 5, 60), ("civilians/brannoc_townsperson.glb", -5, 40), ("brannoc_crew.glb", -14, 1))):
    had = set(scene.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(HERE, path))
    came = [o for o in scene.objects if o not in had]
    rig = next(o for o in came if o.type == "ARMATURE")
    rig.animation_data.action = None
    for t in rig.animation_data.nla_tracks:
        t.mute = t.name != "Idle"
        t.strips[0].frame_start += f - 60                                      # nobody breathes in step
        t.strips[0].extrapolation = "HOLD"
    rig.rotation_mode = "XYZ"
    rig.location.x, rig.rotation_euler.z = (i - 1.5) * .90, math.radians(yaw)
    for o in came:
        if is_helper(o):
            o.hide_render = True
        if o.type == "MESH" and o.data.shape_keys and o.data.shape_keys.animation_data:
            for t in o.data.shape_keys.animation_data.nla_tracks:
                t.mute = True
            o.data.shape_keys.key_blocks["smile"].value = .35 if "crew" not in path else 0
scene.frame_set(61)
studio()
lamp("Front", "AREA", 90, (1, .95, .90), (.6, -4.5, 2.2), (-.1, 1, -.3), size=2.5)
cam = camera_and_look()
cam.data.lens = 51
aim(cam, (.25, -6.05, 1.22), (0, 0, .79))
shoot(OUT, "60_civilians")
