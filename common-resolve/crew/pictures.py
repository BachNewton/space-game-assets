"""Shared picture helpers for the human characters, and the pictures of crew and civilians.

    python ..\\..\\tools\\run_blender.py pictures.py [--draft --out <folder>] [9 10 11 60 61]

Imported by build_eva_suit.py.
"""
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

SET = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
DRAFT = "--draft" in args
OUT = args[args.index("--out") + 1] if "--out" in args else os.path.join(SET, "renders")
person = lambda who: os.path.join(SET, "civilians", f"human_{who}.glb")
crew = lambda color: os.path.join(SET, "crew", f"officer_{color}.glb")


def quiet_face(objects, **mood):
    """Stops the talking and blinking clips and sets an expression, such as smile=.5."""
    for o in objects:
        if o.type == "MESH" and o.data.shape_keys:
            o.data.shape_keys.animation_data_clear()
            for key in o.data.shape_keys.key_blocks[1:]:
                key.value = mood.get(key.name, 0)


def load(path, at=(0, 0, 0), turn=0, clip=None, part=0.0, **mood):
    """Brings in a .glb; people are held `part` of the way through a clip."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    for o in new:
        if o.name.startswith(("Icosphere", "Collision", "Trigger")):
            o.hide_render = True
    rig = next((o for o in new if o.type == "ARMATURE"), None)
    if rig and clip:
        quiet_face(new, **mood)
        rig.location, rig.rotation_mode, rig.rotation_euler = at, "XYZ", (0, 0, math.radians(turn))
        for t in rig.animation_data.nla_tracks:
            t.mute = True
        st = next(t for t in rig.animation_data.nla_tracks if t.name.split(".")[0] == clip).strips[0]
        rig.animation_data.action, rig.animation_data.action_slot = st.action, st.action_slot
        for pb in rig.pose.bones:
            pb.matrix_basis = Matrix()
        a, b = st.action.frame_range
        now = a + (b - a) * part
        bpy.context.scene.frame_set(int(now), subframe=now % 1)
        held = {pb.name: pb.matrix_basis.copy() for pb in rig.pose.bones}
        rig.animation_data_clear()                                            # keep the pose while others are set
        for pb in rig.pose.bones:
            pb.matrix_basis = held[pb.name]
    return new


def light(kind, loc, energy, size, color, target):
    d = bpy.data.lights.new("Light", kind)
    d.energy, d.color = energy, color
    if kind == "AREA":
        d.size = size
    o = bpy.data.objects.new("Light", d)
    o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.collection.objects.link(o)


def scene_for(background, size=(1600, 900)):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.render.fps = 30
    world = s.world = bpy.data.worlds.new("World")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (*background, 1)
    s.render.engine = "BLENDER_EEVEE_NEXT"
    s.eevee.taa_render_samples = 16 if DRAFT else 48
    s.eevee.use_raytracing = True
    s.view_settings.view_transform, s.view_settings.look = "AgX", "AgX - Medium High Contrast"
    s.render.resolution_x, s.render.resolution_y = size
    s.render.resolution_percentage = 50 if DRAFT else 100
    s.camera = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
    bpy.context.collection.objects.link(s.camera)
    return s


def studio(size=(1600, 900), behind=1):
    """A gray floor that curves up into a wall, on the far side (behind=1) or the near side (-1) of the subject."""
    scene_for((.20, .21, .23), size)
    line = [(-14, 0), (3, 0)] + [(3 + 4 * math.sin(a), 4 - 4 * math.cos(a)) for a in (math.pi / 2 * k / 16 for k in range(1, 17))] + [(7, 14)]
    mesh = bpy.data.meshes.new("Backdrop")
    mesh.from_pydata([(x * behind, y * behind, z) for y, z in line for x in (-20, 20)], [], [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(len(line) - 1)])
    mesh.shade_smooth()
    floor = bpy.data.objects.new("Backdrop", mesh)
    bpy.context.collection.objects.link(floor)
    m = bpy.data.materials.new("Floor")
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value, b.inputs["Roughness"].default_value = (.17, .175, .185, 1), .6
    mesh.materials.append(m)
    light("AREA", (2.6, -4.6 * behind, 3.8), 330, 2.0, (1, .94, .86), (0, 0, 1))
    light("AREA", (-4.2, -3.2 * behind, 2.2), 190, 2.6, (.78, .88, 1), (0, 0, 1))
    light("AREA", (-2.2, 2.6 * behind, 3.6), 170, 2.0, (.80, .92, 1), (0, 0, 1.2))
    light("AREA", (2.8, 2.6 * behind, 3.2), 110, 1.8, (.85, .93, 1), (0, 0, 1.2))
    light("AREA", (0, -2.0 * behind, 7.0), 700, 6.0, (.95, .97, 1), (0, 7 * behind, 2.0))


def shoot(name, loc, target, lens):
    s = bpy.context.scene
    s.camera.location, s.camera.data.lens = loc, lens
    s.camera.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    s.render.filepath = os.path.join(OUT, name + ".png")
    bpy.ops.render.render(write_still=True)
    print("PICTURE", name, flush=True)


if __name__ == "__main__":
    every = ("9", "10", "11", "60", "61")
    jobs = [a for a in args if a in every] or every
    if "9" in jobs:
        studio()
        for c, x, t, smile in (("slate", -.95, 8, .5), ("plum", 0, 0, .35), ("moss", .95, -8, .6)):
            load(crew(c), (x, 0, 0), t, "Idle", .1, smile=smile)
        shoot("9_crew_front", (0, -7.2, 1.15), (0, 0, .91), 68)
    if "10" in jobs:
        studio()
        for c, x, y, t, smile in (("slate", -.36, .10, 14, .5), ("plum", 0, -.05, 0, .3), ("moss", .36, .10, -14, .7)):
            load(crew(c), (x * 1.25, y, 0), t, "Idle", .1, smile=smile)
        shoot("10_crew_face", (0, -2.9, 1.60), (0, 0, 1.56), 74)
    if "11" in jobs:
        studio()
        for c, x, t, p, smile, mouth in (("slate", -1.05, -30, .42, .6, .0), ("plum", 0, -34, .55, .5, .35), ("moss", 1.05, -38, .36, .8, .0)):
            load(crew(c), (x, 0, 0), t, "Greeting", p, smile=smile, viseme_E=mouth)
        shoot("11_crew_greeting", (0, -7.2, 1.25), (-.08, 0, .93), 66)
    if "60" in jobs:
        studio()
        load(crew("slate"), (-1.42, .10, 0), 10, "Idle", .1, smile=.4)
        load(person("resident"), (-.48, -.05, 0), 6, "Talk", .27, smile=.5, viseme_E=.4)
        load(person("townsperson"), (.50, .05, 0), -4, "Idle", .3, smile=.4)
        load(person("elder"), (1.42, -.05, 0), -12, "Talk", .5, smile=.7)
        shoot("60_civilians", (0, -7.4, 1.18), (0, 0, .915), 69)
    if "61" in jobs:                                                              # tending the planters on the bridge, with an officer off watch
        scene_for((.075, .085, .105))
        load(os.path.join(SET, "common_resolve_bridge.glb"))
        step = .16
        load(person("resident"), (1.72, 4.40, step), 42, "Talk", .27, smile=.5, viseme_E=.5)
        load(crew("moss"), (3.45, 4.22, step), -60, "Idle", .1, smile=.6)
        for loc, e, size, col, to in (((.6, 2.6, 2.7), 60, 1.4, (1, .93, .84), (2.2, 4.5, 1.1)), ((4.4, 3.3, 2.5), 34, 1.2, (1, .93, .84), (2.2, 4.6, 1.0)), ((-3, 3.6, 2.5), 40, 1.6, (1, .95, .88), (0, 5, 1))):
            light("AREA", loc, e, size, col, to)
        shoot("61_civilians_home", (.30, 3.05, 1.68), (2.28, 4.55, .98), 20)
    print("PICTURES OK")
