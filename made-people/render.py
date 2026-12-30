"""Loads the finished .glb files and takes pictures. Everything shown comes from the exported files themselves.

    python ..\\tools\\run_blender.py render.py <name,name,...> [--final] [--out folder]
Names are listed in shots.py. Without --final the pictures are small drafts.
"""
import json
import math
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bpy
from mathutils import Matrix, Quaternion, Vector

ARGS = sys.argv[sys.argv.index("--") + 1:]
FINAL = "--final" in ARGS
OUT = ARGS[ARGS.index("--out") + 1] if "--out" in ARGS else os.path.join(HERE, "renders")
PROJECT = os.path.dirname(HERE)


def fresh():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.render.fps = 30
    s.render.engine = "BLENDER_EEVEE_NEXT"
    s.eevee.taa_render_samples = 64 if FINAL else 16
    s.view_settings.view_transform, s.view_settings.look = "AgX", "AgX - Medium High Contrast"
    return s


def load(path, loc=(0, 0, 0), turn=0.0, clip=None, time=0.0):
    """Imports a .glb, stands it somewhere and holds it at a moment of one clip. Returns (root, objects)."""
    if not os.path.isabs(path):
        path = os.path.join(HERE, path)
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    for o in new:
        if o.name.startswith(("Icosphere", "Collision", "Trigger")):
            o.hide_render = o.hide_viewport = True
        keys = o.data.shape_keys if o.type == "MESH" else None
        if keys:                                                                 # a quiet, friendly face unless a picture asks for more
            if keys.animation_data:
                keys.animation_data.action = None
                for t in keys.animation_data.nla_tracks:
                    t.mute = True
            for b in keys.key_blocks[1:]:
                b.value = .45 if b.name == "smile" else 0
        if o.animation_data:
            for t in o.animation_data.nla_tracks:
                t.mute = True
            if clip and clip.startswith(("Face", "Voice", "Blink", "Visor")):
                hold(o, "Idle", 0)
            hold(o, clip, time)
    # a rig's own first pose is whatever the file holds; everything moves with one handle
    hub = bpy.data.objects.new("Hub", None)
    bpy.context.scene.collection.objects.link(hub)
    for o in new:
        if o.parent is None:
            o.parent = hub
    hub.location, hub.rotation_euler = loc, (0, 0, math.radians(turn))
    bpy.context.view_layer.update()
    return hub, new


def hold(o, clip, time):
    """Freezes an object at a time in seconds, by copying the pose out of the clip."""
    scene = bpy.context.scene
    if clip is None:
        return
    for t in o.animation_data.nla_tracks:
        if t.name.split(".")[0] == clip:
            time = min(time, (t.strips[0].action_frame_end - t.strips[0].action_frame_start) / 30)
            st = t.strips[0]
            o.animation_data.action, o.animation_data.action_slot = st.action, st.action_slot
            f = st.action_frame_start + time * 30
            scene.frame_set(int(f), subframe=f - int(f))
            bpy.context.view_layer.update()
            if o.type == "ARMATURE":
                saved = {b.name: b.matrix_basis.copy() for b in o.pose.bones}
                o.animation_data.action = None
                for b in o.pose.bones:
                    b.matrix_basis = saved[b.name]
            else:
                m = o.matrix_basis.copy()
                o.animation_data.action = None
                o.matrix_basis = m
            return


def rig_of(new):
    return next(o for o in new if o.type == "ARMATURE")


def mat(name, color, metallic=0.0, rough=.55, glow=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Metallic"].default_value, b.inputs["Roughness"].default_value = metallic, rough
    if glow:
        b.inputs["Emission Color"].default_value, b.inputs["Emission Strength"].default_value = (*color, 1), glow
    return m


def area(loc, energy, size, color, target=(0, 0, 1)):
    d = bpy.data.lights.new("Area", "AREA")
    d.energy, d.size, d.color = energy, size, color
    o = bpy.data.objects.new("Area", d)
    o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.collection.objects.link(o)
    return o


def studio(wide=1.0, back=1):
    """Plain mid-grey floor sweeping up into the backdrop, warm key from the upper left, cool rim."""
    s = bpy.context.scene
    w = bpy.data.worlds.new("Studio")
    s.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (.36, .36, .365, 1)
    grey = mat("Studio floor", (.21, .21, .213), 0, .8)
    b = 2.6 * wide + 1.2                                          # floor, a quarter-round sweep, then the wall behind
    rows = [(-30, 0), (b, 0)] + [(b + 3 * math.sin(a), 3 - 3 * math.cos(a)) for a in (math.radians(9 * i) for i in range(1, 11))] + [(b + 3, 30)]
    me = bpy.data.meshes.new("Sweep")
    me.from_pydata([(x, y * back, z) for y, z in rows for x in (-40, 40)], [], [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(len(rows) - 1)])
    for f in me.polygons:
        f.use_smooth = True
    o = bpy.data.objects.new("Sweep", me)
    s.collection.objects.link(o)
    me.materials.append(grey)
    area((-2.4 * wide, -3.4, 3.2), 150 * wide * wide, 1.8 * wide, (1, .94, .86))
    area((3.2 * wide, -2.0, 1.9), 70 * wide * wide, 2.4 * wide, (.86, .92, 1))
    area((1.4 * wide, 3.0, 2.9), 190 * wide * wide, 1.5 * wide, (.82, .91, 1))
    area((0, b * back * .2, 6 * wide), 420 * wide * wide, 5 * wide, (1, 1, 1), (0, (b + 3) * back, 2.2 * wide))


def shoot(name, loc, target, lens, size=(900, 1200), up=None, clip_start=.05):
    s = bpy.context.scene
    cam = s.camera
    if cam is None:
        cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
        s.collection.objects.link(cam)
        s.camera = cam
    cam.location, cam.data.lens, cam.data.clip_start, cam.data.clip_end = loc, lens, clip_start, 2000
    z = (Vector(loc) - Vector(target)).normalized()
    x = Vector(up or (0, 0, 1)).cross(z).normalized()
    cam.rotation_euler = Matrix((x, z.cross(x), z)).transposed().to_euler()
    s.render.resolution_x, s.render.resolution_y = size
    s.render.resolution_percentage = 100 if FINAL else 50
    s.render.filepath = os.path.join(OUT, name + ".png")
    bpy.ops.render.render(write_still=True)
    print("SHOT", name, flush=True)


if __name__ == "__main__":
    sys.modules["render"] = sys.modules["__main__"]
    import shots
    for n in ARGS[0].split(","):
        shots.SHOTS[n]()
