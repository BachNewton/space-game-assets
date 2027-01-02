"""Shared picture helpers for the human characters, and the pictures of crew and civilians.

    python ..\\..\\tools\\run_blender.py pictures.py [--draft --out <folder>] [9 11 12 13 14 60 61]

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
sys.path.insert(0, os.path.join(SET, "..", "tools"))
import room_lamps  # noqa: E402

person = lambda who: os.path.join(SET, "civilians", f"human_{who}.glb")
crew = lambda color: os.path.join(SET, "crew", f"officer_{color}.glb")


def quiet_face(objects, **mood):
    """Stops the talking and blinking clips and sets an expression, such as smile=.5. The folds of the clothes stay: they belong to the pose."""
    for o in objects:
        if o.type == "MESH" and o.data.shape_keys and "blink" in o.data.shape_keys.key_blocks:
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
        cloth = [o.data.shape_keys for o in new if o.type == "MESH" and o.data.shape_keys and any(key.name.startswith("Fold_") for key in o.data.shape_keys.key_blocks)]
        for keys in cloth:                                                    # the same clip also moves the folds
            for t in keys.animation_data.nla_tracks if keys.animation_data else ():
                t.mute = True
                if t.name.split(".")[0] == clip:
                    keys.animation_data.action, keys.animation_data.action_slot = t.strips[0].action, t.strips[0].action_slot
        a, b = st.action.frame_range
        now = a + (b - a) * part
        bpy.context.scene.frame_set(int(now), subframe=now % 1)
        held = {pb.name: pb.matrix_basis.copy() for pb in rig.pose.bones}
        folds = [[key.value for key in keys.key_blocks] for keys in cloth]
        for keys, values in zip(cloth, folds):
            keys.animation_data_clear()
            for key, value in zip(keys.key_blocks, values):
                key.value = value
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


def traced():
    """Path tracing on the graphics card, for pictures that are about skin, hair and cloth."""
    s = bpy.context.scene
    bpy.ops.preferences.addon_enable(module="cycles")
    p = bpy.context.preferences.addons["cycles"].preferences
    p.compute_device_type = "OPTIX"
    p.get_devices()
    for d in p.devices:
        d.use = d.type == "OPTIX"
    s.render.engine, s.cycles.device, s.cycles.samples, s.cycles.use_denoising = "CYCLES", "GPU", 48 if DRAFT else 192, True
    s.cycles.transparent_max_bounces = 24
    s.view_settings.look = "AgX - Medium High Contrast"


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
    every = ("9", "11", "12", "13", "14", "60", "61")
    moment = dict(lindqvist=.5, anton=.34, koskinen=.45, nare=.62, sarkis=.28, brandt=.34, ruiz=.36, elder=.4, park=.4, aalto=.66, plum=.3, moss=.18, slate=.2)      # of Idle, when each does what only he or she does
    jobs = [a for a in args if a in every] or every
    floor, along = -1.0, -96.0                                                    # a clear stretch of the main street, which runs along Y

    def street():
        scene_for((.010, .014, .024))
        traced()
        room_lamps.as_area(load(os.path.join(SET, "common_resolve_hallways.glb")))
        light("AREA", (-.8, along - 3.2, floor + 2.3), 95, 1.4, (1, .95, .89), (0, along, floor + 1.4))         # a little more on the faces than the lamps of the street give
    if "9" in jobs:                                                               # as a player meets them: 3 m away, at eye height
        street()
        for c, x, y, t, smile in (("slate", -.78, .10, 10, .45), ("plum", 0, 0, 0, .3), ("moss", .78, .10, -10, .5)):
            load(crew(c), (x, along + y, floor), t, "Idle", moment[c], smile=smile)
        shoot("9_crew_front", (0, along - 3.0, floor + 1.45), (0, along, floor + 1.02), 29)
    if "11" in jobs:
        street()
        load(crew("slate"), (-.50, along + .05, floor), 52, "Greeting", .42, smile=.6)
        load(crew("moss"), (.50, along - .05, floor), -52, "Greeting", .45, smile=.7)
        shoot("11_crew_greeting", (0, along - 2.7, floor + 1.45), (0, along, floor + 1.20), 42)
    if "12" in jobs or "13" in jobs:                                              # the people of the first day: each from as near as one talks
        cast = (("lindqvist", crew("lindqvist"), 1.66), ("anton", person("anton"), 1.66), ("koskinen", crew("koskinen"), 1.45), ("nare", person("nare_child"), 1.10), ("sarkis", crew("sarkis"), 1.72), ("brandt", crew("brandt"), 1.53), ("ruiz", crew("ochre"), 1.55),
                ("park", crew("park"), 1.55), ("aalto", crew("aalto"), 1.53))
        for name, path, high in cast if "12" in jobs else ():
            street()
            load(path, (0, along, floor), 6, "Idle", .1)
            shoot("12_cast_" + name, (-.30, along - 1.15, floor + high + .03), (0, along - .05, floor + high - .07), 48)
    if "12" in jobs or "13" in jobs:                                              # all of them in the Commons, and each from head to foot
        cx, cy = 27.0, 3.4                                                        # the widest clear floor there

        def commons():
            scene_for((.010, .014, .024))
            traced()
            room_lamps.as_area(load(os.path.join(SET, "common_resolve_commons.glb")))
            light("AREA", (cx - .8, cy - 2.6, 2.6), 120, 1.6, (1, .95, .89), (cx, cy + 1, 1.2))
        commons()
        for i, (name, path, high) in enumerate(cast):
            x = (i - (len(cast) - 1) / 2) * .66
            load(path, (cx + x, cy + 1.2 - .08 * abs(i - (len(cast) - 1) / 2), 0), -7 * x, "Idle", moment[name])
        shoot("12_cast", (cx, cy - 3.9, 1.40), (cx, cy + 1.2, .93), 32)
        for name, path, high in cast if "13" in jobs else ():
            commons()
            load(path, (cx, cy, 0), 14, "Idle", moment[name])
            s = bpy.context.scene
            s.render.resolution_x, s.render.resolution_y = 900, 1200
            shoot("13_whole_" + name, (cx, cy - 2.9, high * .80), (cx, cy, high * .53), 38)
    if "14" in jobs:                                                              # what hands do while somebody waits
        studio((1800, 700))
        traced()
        for i, (name, path) in enumerate((("ruiz", crew("ochre")), ("brandt", crew("brandt")), ("plum", crew("plum")), ("anton", person("anton")), ("koskinen", crew("koskinen")), ("slate", crew("slate")))):
            load(path, ((i - 2.5) * .66, 0, 0), 12, "Idle", moment[name])
        shoot("14_hands", (0, -3.6, 1.15), (0, 0, .93), 31)
    if "60" in jobs:
        studio()
        load(person("father"), (-1.72, .05, 0), 14, "Idle", .55, smile=.3)
        load(person("teen_child"), (-.98, -.10, 0), 10, "Idle", .30, smile=.3)
        load(person("resident"), (-.22, -.05, 0), 6, "Talk", .27, smile=.5, viseme_E=.4)
        load(person("nare_child"), (.48, -.22, 0), -6, "Idle", .62, smile=.3)
        load(person("townsperson"), (1.10, .05, 0), -8, "Idle", .34, smile=.3)
        load(person("elder"), (1.84, -.05, 0), -14, "Talk", .5, smile=.6)
        shoot("60_civilians", (0, -7.4, 1.18), (0, 0, .915), 60)
    if "61" in jobs:                                                              # the teacher of the station asks when the next ship goes
        scene_for((.010, .014, .024))
        room_lamps.as_area(load(os.path.join(SET, "common_resolve_bridge.glb")))
        load(person("resident"), (.98, 1.98, 0), -72, "Talk", .27, smile=.15, viseme_E=.5)
        load(crew("moss"), (-.12, 2.60, 0), 10, "Press", .5)
        for at, power, size in (((-2.2, .1, 2.3), 110, 1.0), ((2.2, .4, 2.6), 80, 1.2), ((0, 2.4, 3.1), 170, 3.5)):     # a little more on faces and deck than the room gives
            light("AREA", at, power, size, (1, .94, .87), (.4, 2.3, 1.2))
        shoot("61_civilians_home", (-2.05, .10, 1.58), (.38, 2.20, 1.05), 30)
    print("PICTURES OK")
