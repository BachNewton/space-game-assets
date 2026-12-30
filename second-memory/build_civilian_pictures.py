"""Renders 60_civilians.png and 61_civilians_home.png from the finished files. Run after build_civilians.py and build_bridge.py.

Run:  blender --background --factory-startup --python build_civilian_pictures.py [-- --final]
"""
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
FULL = "--final" in sys.argv


def person(path, clip, part, m, face=()):
    old = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(HERE, path))
    new = [o for o in bpy.data.objects if o not in old]
    rig = next(o for o in new if o.type == "ARMATURE")
    rig.animation_data.action = None
    track = next(t for t in rig.animation_data.nla_tracks if t.name == clip)
    for t in rig.animation_data.nla_tracks:
        t.mute, t.is_solo = t != track, False
    a, b = track.strips[0].frame_start, track.strips[0].frame_end
    bpy.context.scene.frame_set(round(a + (b - a) * part))
    out = []
    for o in [o for o in new if o.type == "MESH" and o.find_armature()]:
        k = o.data.shape_keys
        if k:
            for t in k.animation_data.nla_tracks if k.animation_data else ():
                t.mute = True
            for n, v in face:
                k.key_blocks[n].value = v
        bpy.context.view_layer.update()
        ev = o.evaluated_get(bpy.context.evaluated_depsgraph_get())
        me = bpy.data.meshes.new_from_object(ev)
        me.transform(ev.matrix_world)
        p = bpy.data.objects.new("Person", me)
        bpy.context.scene.collection.objects.link(p)
        p.matrix_world = m
        out.append(p)
    for o in new:
        bpy.data.objects.remove(o)
    return out


def shoot(name, loc, target, lens):
    scene = bpy.context.scene
    cam = scene.camera
    cam.location, cam.data.lens = loc, lens
    cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    scene.render.resolution_x, scene.render.resolution_y = (1600, 900) if FULL else (800, 450)
    scene.eevee.taa_render_samples = 48 if FULL else 16
    scene.render.filepath = os.path.join(HERE, "renders", name + ".png")
    bpy.ops.render.render(write_still=True)


at = lambda x, y, z, deg: Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.radians(deg), 4, "Z")

# ---- the three beside a crew member, in the crew's own gray studio
bpy.ops.wm.open_mainfile(filepath=os.path.join(HERE, "lorune_crew.blend"))
for o in list(bpy.data.objects):
    if o.name.startswith(("Lorune", "Hand_")):
        bpy.data.objects.remove(o)
for o in bpy.data.objects:
    if o.type == "LIGHT":
        o.data.energy *= 1.05
        o.data.size *= 1.6
person("lorune_crew.glb", "Idle", .2, at(-1.32, 0, 0, 10))
person("civilians/lorune_resident.glb", "Talk", .30, at(-.44, -.05, 0, 6), (("smile", .5),))
person("civilians/lorune_townsperson.glb", "Idle", .6, at(.44, 0, 0, -6), (("smile", .3),))
person("civilians/lorune_elder.glb", "Idle", .4, at(1.28, -.05, 0, -12), (("smile", .6),))
shoot("60_civilians", (0, -6.6, 1.30), (0, 0, .90), 56)

# ---- the binder at work by the record shelves on the bridge mezzanine
bpy.ops.wm.open_mainfile(filepath=os.path.join(HERE, "second_memory_bridge.blend"))
for o in bpy.data.objects:
    if o.name.startswith("Crew at Stand"):
        o.hide_render = True
person("civilians/lorune_resident.glb", "Console", .35, at(.35, 4.02, 1.20, 128), (("brows_up", .2),))
lamp = bpy.data.objects.new("Reading lamp", bpy.data.lights.new("Reading lamp", "AREA"))
lamp.data.energy, lamp.data.size, lamp.data.color = 45, .9, (1, .88, .72)
bpy.context.scene.collection.objects.link(lamp)
lamp.location = (1.7, 2.6, 3.5)
lamp.rotation_euler = (Vector((.4, 4.0, 2.4)) - lamp.location).to_track_quat("-Z", "Y").to_euler()
shoot("61_civilians_home", (2.75, 2.75, 2.75), (.25, 4.15, 2.12), 30)
print("BUILD OK")
