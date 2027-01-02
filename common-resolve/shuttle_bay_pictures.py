"""Pictures of the starboard cargo bay as somebody sees it who walks through it.

    python tools/run_blender.py common-resolve/shuttle_bay_pictures.py <room.glb> <out folder> [names of pictures ...] [empty] [light=normal|alert|power_loss] [size=1600x900]

The shuttlecraft stands on its pad with its ramp down, unless "empty" is among the words. Without names it draws all.
"""
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
sys.path[:0] = [HERE, os.path.join(ROOT, "tools")]
import room_lamps  # noqa: E402

ARGS = sys.argv[sys.argv.index("--") + 1:]
PATH, OUT = ARGS[:2]
EYE, UP = 1.68, 3.3
# eye, what it looks at, lens in mm. In the ship's x and y, z from the floor
VIEWS = {"enter": ((-2.35, 38.25, UP + EYE), (-11.6, 30.6, 2.2), 19), "ramp": ((-7.45, 30.4, 1.15 + 1.60), (-2.2, 29.6, 1.75), 18), "foot": ((-3.9, 28.3, EYE), (-12.6, 30.8, 2.0), 19),
         "suits": ((-10.9, 35.0, EYE), (-6.8, 41, 1.5), 20), "control": ((-8.0, 40.2, UP + 1.6), (-10.8, 31, 2.1), 19), "home": ((-6.2, 27.0, EYE), (-1.7, 24.4, 1.75), 21), "bench": ((-10.5, 23.6, EYE), (-5.5, 17.2, 1.4), 20),
         "mouth": ((-19.6, 24.0, EYE), (-7.0, 33.5, 2.2), 19), "side": ((-10.0, 24.2, EYE), (-11.5, 30.4, 2.4), 18), "hoist": ((-7.2, 29.0, EYE), (-3.6, 36, 1.9), 20)}

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene


def load(path, at=Matrix(), ends=()):
    old = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    new = [o for o in bpy.data.objects if o not in old]
    for o in new:
        if o.name.startswith(("Collision", "Trigger", "Icosphere")) or o.get("shown") is False:
            o.hide_render = True
        ad = o.animation_data
        if ad:
            ad.action = None
            for t in ad.nla_tracks:
                t.mute = t.name.split(".")[0] not in ends
                if not t.mute:
                    for s in t.strips:           # held at its end
                        s.frame_start, s.extrapolation = -500, "HOLD"
                        s.frame_end = -400
        if not o.parent:
            o.matrix_world = at @ o.matrix_world
    return new


room = load(PATH)
origin = next(o for o in room if o.name.startswith("Ship_Origin"))
bpy.context.view_layer.update()
shift = origin.matrix_world.translation.copy()   # the ship's x and y, and z from the floor, in this scene
to = lambda p: Vector((p[0] + shift.x, p[1] + shift.y, p[2]))     # noqa: E731
if "empty" not in ARGS:
    load(os.path.join(HERE, "good_errand.glb"), Matrix.Translation(to((-12.6, 30.4, 2.55))) @ Matrix.Rotation(math.radians(-90), 4, "Z"), ("Hatch_Open", "Gear_Deploy"))
sc.frame_set(1)
for o in bpy.data.objects:
    if o.name.startswith("Mouth_Shut"):
        o.hide_render = True
lights = [o for o in bpy.data.objects if o.type == "LIGHT"]
room_lamps.setting(lights, next((a[6:] for a in ARGS if a.startswith("light=")), "normal"))
room_lamps.as_area(lights)
room_lamps.glow_for_the_eye()
w = sc.world = bpy.data.worlds.new("Space")
w.use_nodes = True
nt = w.node_tree
bg = nt.nodes["Background"]
v, c, r = nt.nodes.new("ShaderNodeTexVoronoi"), nt.nodes.new("ShaderNodeTexCoord"), nt.nodes.new("ShaderNodeValToRGB")
v.inputs["Scale"].default_value = 130
nt.links.new(c.outputs["Generated"], v.inputs["Vector"])
nt.links.new(v.outputs["Distance"], r.inputs["Fac"])
r.color_ramp.elements[0].position, r.color_ramp.elements[0].color = .03, (3, 3, 3.2, 1)
r.color_ramp.elements[1].position, r.color_ramp.elements[1].color = .075, (.004, .006, .012, 1)
nt.links.new(r.outputs[0], bg.inputs["Color"])
sc.render.engine = "CYCLES"
sc.cycles.samples, sc.cycles.use_denoising = 128, True
prefs = bpy.context.preferences.addons["cycles"].preferences
for kind in ("OPTIX", "CUDA"):
    try:
        prefs.compute_device_type = kind
        prefs.get_devices()
        for d in prefs.devices:
            d.use = d.type != "CPU"
        sc.cycles.device = "GPU"
        break
    except TypeError:
        continue
sc.view_settings.view_transform = "AgX"
sc.view_settings.exposure = float(next((a[9:] for a in ARGS if a.startswith("exposure=")), 0))
sc.render.resolution_x, sc.render.resolution_y = (int(x) for x in next((a[5:] for a in ARGS if a.startswith("size=")), "1600x900").split("x"))
cam = bpy.data.objects.new("Eye", bpy.data.cameras.new("Eye"))
sc.collection.objects.link(cam)
sc.camera = cam
for n in [a for a in ARGS[2:] if a in VIEWS] or list(VIEWS):
    eye, aim, lens = VIEWS[n]
    cam.location, cam.data.lens, cam.data.clip_start = to(eye), lens, .05
    cam.rotation_euler = (to(aim) - to(eye)).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = os.path.join(OUT, f"bay_{n}{'_empty' if 'empty' in ARGS else ''}.png")
    bpy.ops.render.render(write_still=True)
    print("PICTURE", n, flush=True)
