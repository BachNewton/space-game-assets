"""Pictures of the Amarit civilians, from the finished files: renders/60_civilians.png and renders/61_civilians_home.png.

Run:  python ../tools/run_blender.py build_civilian_pictures.py [--draft] [--views 60,61]
60: a crew member with the resident, the townsperson and the elder. 61: the resident visiting in the medical bay's ward.
"""
import math
import os
import sys

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
DRAFT = "--draft" in sys.argv
VIEWS = sys.argv[sys.argv.index("--views") + 1].split(",") if "--views" in sys.argv else ("60", "61")
scene = None


def start():
    global scene
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.fps = 30
    scene.render.engine = "BLENDER_EEVEE_NEXT"
    scene.eevee.taa_render_samples = 16 if DRAFT else 48
    scene.render.resolution_x, scene.render.resolution_y = 1600, 900
    scene.render.resolution_percentage = 50 if DRAFT else 100
    scene.view_settings.view_transform, scene.view_settings.look = "AgX", "AgX - Medium High Contrast"
    scene.world = bpy.data.worlds.new("Studio")
    scene.world.use_nodes = True


def bring(file, loc=(0, 0, 0), turn=0.0, clip=None, frame=1, face=None):
    """One of our finished files; a person holds one frame of a clip, with morph targets set by face."""
    have = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(HERE, file))
    new = [o for o in bpy.data.objects if o not in have]
    for o in new:
        if o.type == "MESH" and o.data.shape_keys:
            for t in o.data.shape_keys.animation_data.nla_tracks:
                t.mute = True
            for k, v in (face or {}).items():
                o.data.shape_keys.key_blocks[k].value = v
        if o.type == "ARMATURE" and clip:
            for t in o.animation_data.nla_tracks:
                t.mute = True
                if t.name.split(".")[0] == clip:
                    o.animation_data.action, o.animation_data.action_slot = t.strips[0].action, t.strips[0].action_slot
            for c in o.animation_data.action.fcurves:
                v = c.evaluate(frame)
                c.keyframe_points.clear()
                c.keyframe_points.insert(1, v)
        if o.name.startswith(("Icosphere", "Collision", "Trigger")):
            o.hide_render = True
    hold = bpy.data.objects.new("Hold", None)
    scene.collection.objects.link(hold)
    hold.location, hold.rotation_euler = loc, (0, 0, math.radians(turn))
    for o in new:
        if o.parent is None:
            o.parent = hold
    return new


def light(kind, loc, energy, size, color, target=(0, 0, 1), shadow=True):
    d = bpy.data.lights.new(kind, kind)
    d.energy, d.color = energy, color
    if kind == "AREA":
        d.size = size
    else:
        d.shadow_soft_size = size
    o = bpy.data.objects.new(kind, d)
    o.location, o.rotation_euler = loc, (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    d.use_shadow = shadow
    scene.collection.objects.link(o)


def shoot(name, loc, target, lens):
    cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
    scene.collection.objects.link(cam)
    scene.camera, cam.location, cam.data.lens = cam, loc, lens
    cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = os.path.join(os.environ.get("TEMP", HERE) if DRAFT else os.path.join(HERE, "renders"), name + ".png")
    bpy.ops.render.render(write_still=True)
    print("PICTURE", scene.render.filepath)


if "60" in VIEWS:
    start()
    scene.world.node_tree.nodes["Background"].inputs[0].default_value = (.17, .17, .175, 1)
    bring("amarit_crew.glb", (-1.32, .10, 0), 14, "Idle", 20)
    bring("civilians/amarit_resident.glb", (-.44, -.05, 0), 6, "Idle", 55, {"smile": .8})
    bring("civilians/amarit_townsperson.glb", (.46, .05, 0), -6, "Idle", 60, {"brows_up": .3})
    bring("civilians/amarit_elder.glb", (1.32, -.05, 0), -16, "Talk", 70, {"smile": .6})
    light("AREA", (-2.8, -3.6, 3.2), 185, 2.2, (1, .92, .80))
    light("AREA", (3.4, -2.6, 2.0), 85, 2.6, (.72, .82, 1))
    light("AREA", (1.8, 2.9, 2.8), 260, 2.0, (.62, .74, 1))
    light("AREA", (-2.4, 2.9, 2.0), 120, 2.0, (1, .66, .40))
    bpy.ops.mesh.primitive_plane_add(size=60)
    m = bpy.data.materials.new("Floor")
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value, b.inputs["Roughness"].default_value = (.30, .30, .305, 1), .8
    b.inputs["Emission Color"].default_value, b.inputs["Emission Strength"].default_value = (.105, .105, .108, 1), 1
    bpy.context.object.data.materials.append(m)
    shoot("60_civilians", (0, -6.4, 1.35), (0, 0, .84), 62)
    if DRAFT:
        shoot("60_back", (.6, 6.4, 1.5), (0, 0, .84), 62)

if "61" in VIEWS:
    start()
    scene.world.node_tree.nodes["Background"].inputs[0].default_value = (.02, .02, .024, 1)
    bring("lamp_unbroken_medical_bay.glb")
    bring("civilians/amarit_elder.glb", (.98, 7.20, 0), -38, "Idle", 40, {"smile": .7})
    bring("civilians/amarit_resident.glb", (.02, 7.40, 0), 30, "Talk", 60, {"viseme_E": .6, "smile": .6})
    for y in (3.8, 6.4, 9.0, 12.4):
        light("POINT", (0, y, 3.30), 125, 1.1, (1, .88, .72), shadow=y in (6.4, 9.0))
    for s in (-1, 1):
        light("POINT", (s * .9, 5.4, 2.3), 34, .8, (.82, .88, 1), shadow=False)
    light("AREA", (.2, 4.9, 2.3), 38, 1.2, (1, .92, .82), (.4, 7.3, 1.2))
    shoot("61_civilians_home", (.05, 4.75, 1.50), (.48, 7.4, .95), 27)
