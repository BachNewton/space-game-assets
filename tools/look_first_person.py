"""What the player sees of their own arms, from the camera at their eyes:

    python tools/run_blender.py tools/look_first_person.py <arms.glb> <out prefix> [size=960x540] [view=90] [samples=24] [every=0] shot ...

A shot is a clip and a moment, "Press@0.4" (a share of its length), or with "every=2" a clip, of which each second frame is taken. view: how wide the camera sees, in degrees.
"down=40" turns the camera down. The weapon, the science tool and the shuttle's controls come by themselves, when the clip needs them.
"""
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True
import person  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
CR = os.path.join(os.path.dirname(HERE), "common-resolve")
GLB, OUT, *REST = sys.argv[sys.argv.index("--") + 1:]
opt = dict(a.split("=", 1) for a in REST if "=" in a)
shots = [a for a in REST if "=" not in a]
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.fps = 30
bpy.ops.import_scene.gltf(filepath=GLB)
new = list(sc.objects)
rig = next(o for o in new if o.type == "ARMATURE")
find = lambda n: next(o for o in new if o.name.split(".")[0] == n)
strips, shapes = {}, {}
for o in new:
    if o.type == "MESH" and o.parent is None:
        o.hide_render = True
    for owner, into in ((o, strips), (o.data.shape_keys if o.type == "MESH" and o.data.shape_keys else None, shapes.setdefault(o.name, {}))):
        if owner and owner.animation_data:
            owner.animation_data.action = None
            for t in owner.animation_data.nla_tracks:
                t.mute = True
                if t.strips:
                    into[t.name.split(".")[0]] = t.strips[0]
ITEMS = dict(gun=("equipment/longreach.glb", ("Ready", "Aim", "Shoot", "Draw", "Put_Away")), tool=("equipment/fieldglass.glb", ("Scan",)), stay=("equipment/stay.glb", ("Melee_",)), seat=("good_errand.glb", ("Steer",)))
things = {}
for key, (path, clips) in ITEMS.items():
    if not any(s.startswith(clips) for s in shots):
        continue
    before = set(sc.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(CR, path))
    got = [o for o in sc.objects if o not in before]
    for o in got:
        if o.animation_data:
            o.animation_data.action = None
            for t in o.animation_data.nla_tracks:
                t.mute = key not in ("stay", "tool")                          # the baton and the tool at work, unfolded
    bpy.context.view_layer.update()
    if key == "seat":
        m = next(o for o in got if o.name == "Seat_01").matrix_world.normalized().inverted()
        for o in got:
            if o.type == "MESH" and not o.name.startswith(("Collision", "Trigger", "Hull")):
                w = o.matrix_world.copy()
                o.parent = None
                o.matrix_world = m @ w
            elif o.type == "LIGHT":
                o.hide_render = True
    else:
        grip = next(o for o in got if o.name.split(".")[0] == "Grip_Main").matrix_world.normalized().inverted()
        top = bpy.data.objects.new(key, None)
        sc.collection.objects.link(top)
        for o in got:
            if o.parent is None:
                o.parent, o.matrix_parent_inverse = top, grip
        top.parent = find("Hand_R")
    things[key] = [o for o in got if o.type == "MESH" and not o.name.startswith(("Collision", "Trigger"))]
    for o in got:
        if o.type == "MESH" and o.name.startswith(("Collision", "Trigger")):
            o.hide_render = True
shot = person.studio((0, -.1, 1.6))
for o in list(sc.objects):
    if o.type == "LIGHT":
        bpy.data.objects.remove(o)
for at, e, size, col in (((-1.6, -1.2, 3.0), 90, 1.4, (1, .95, .88)), ((2.2, -2.6, 2.4), 70, 1.6, (.85, .92, 1)), ((.3, 1.6, 2.6), 40, 1.5, (1, 1, 1))):
    l = bpy.data.lights.new("l", "AREA")
    l.energy, l.size, l.color = e, size, col
    o = bpy.data.objects.new("l", l)
    sc.collection.objects.link(o)
    o.location = at
    o.rotation_euler = (Vector((0, -.4, 1.3)) - o.location).to_track_quat("-Z", "Y").to_euler()
me = bpy.data.meshes.new("wall")
me.from_pydata([(-6, -4, 0), (6, -4, 0), (6, -4, 5), (-6, -4, 5), (-6, 2, 0), (6, 2, 0)], [], [(0, 1, 2, 3), (4, 5, 1, 0)])
me.materials.append(person.material("wall", flat=(.10, .11, .125), rough=.55))
wall = bpy.data.objects.new("wall", me)
sc.collection.objects.link(wall)
cam = sc.camera
cam.data.clip_start, cam.data.sensor_fit, cam.data.angle = .02, "HORIZONTAL", math.radians(float(opt.get("view", 90)))
cam.data.dof.use_dof = False
sc.render.resolution_x, sc.render.resolution_y = (int(v) for v in opt.get("size", "960x540").split("x"))
sc.cycles.samples = int(opt.get("samples", 24))
n = 0
for s in shots:
    clip, _, at = s.partition("@")
    st = strips[clip]
    rig.animation_data.action, rig.animation_data.action_slot = st.action, st.action_slot
    for o in new:
        if o.type == "MESH" and o.data.shape_keys and clip in shapes.get(o.name, {}):
            k, ad = shapes[o.name][clip], o.data.shape_keys.animation_data
            ad.action, ad.action_slot = k.action, k.action_slot
    for key, got in things.items():
        for o in got:
            o.hide_render = not clip.startswith(ITEMS[key][1])
    wall.hide_render = clip.startswith("Steer")
    a, b = st.action.frame_range
    step = int(opt.get("every", 0))
    for f in ([a + float(at or .5) * (b - a)] if not step else range(int(a), int(b) + 1, step)):
        sc.frame_set(int(f), subframe=f % 1)
        bpy.context.view_layer.update()
        eye = find("Eyes_Seated" if clip.startswith("Steer") else "Eyes").matrix_world.translation
        cam.matrix_world = Matrix.Translation(eye) @ Matrix.Rotation(math.pi, 4, "Z") @ Matrix.Rotation(math.radians(90 - float(opt.get("down", 42 if clip.startswith("Steer") else 0))), 4, "X")
        sc.render.filepath = f"{OUT}_{n:04d}.png"
        bpy.ops.render.render(write_still=True)
        n += 1
    print("PICTURE", s, n, flush=True)
