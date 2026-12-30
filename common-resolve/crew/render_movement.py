"""Renders the human officer's movement clips: key-pose stills and one video per clip.

    python ..\\..\\tools\\run_blender.py render_movement.py stills [40_walk,42_sit]
    python ..\\..\\tools\\run_blender.py render_movement.py video Walk,Run [frames folder]

Chair, console, sidearm and floor are plain stand-ins for scale, never exported. The floor moves at each clip's stated
speed, so a sliding foot would show. Loops run whole cycles for at least four seconds. Everyone blinks, and Talk plays the
sample line Mouth_Talk.
"""
import json
import math
import os
import subprocess
import sys
import tempfile

import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.dirname(HERE)
args = sys.argv[sys.argv.index("--") + 1:]
mode = args[0]
pick = args[1].split(",") if len(args) > 1 else None

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.fps = 30


def load(color):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(HERE, f"officer_{color}.glb"))
    new = [o for o in bpy.data.objects if o not in before]
    rig = next(o for o in new if o.type == "ARMATURE")
    strips = {t.name.split(".")[0]: t.strips[0] for t in rig.animation_data.nla_tracks}
    for t in rig.animation_data.nla_tracks:
        t.mute = True
    for o in new:                                             # the importer's bone shape helpers
        if o.type == "MESH" and o.parent is None:
            o.hide_render = True
    global INFO, FACE
    INFO = json.load(open(os.path.join(HERE, f"officer_{color}.movement.json"), encoding="utf-8"))["clips"]
    keys = next(o.data.shape_keys for o in new if o.type == "MESH" and o.data.shape_keys)
    curves = {t.name.split(".")[0]: [(fc.data_path.split('"')[1], fc) for st in t.strips for fc in st.action.layers[0].strips[0].channelbag(st.action_slot).fcurves]
              for t in keys.animation_data.nla_tracks}
    keys.animation_data_clear()
    FACE = keys.key_blocks, curves
    furniture()
    return rig, strips, new


def face(clip, frame, end):
    """Blinks early and then every three seconds; in Talk the sample line plays, pauses and starts again."""
    blocks, curves = FACE
    for b in blocks[1:]:
        b.value = .25 if b.name == "smile" and clip not in ("Fall", "Hit", "Run") else 0
    for name, fc in curves["Blink"]:
        blocks[name].value = max(0, fc.evaluate(48 + frame % 88))              # closed 15 frames in
    if clip == "Talk":
        part = min(1, max(0, (end - 4 - frame) / 6))                          # the mouth is shut where the clip repeats
        for name, fc in curves["Mouth_Talk"]:
            v = max(0, fc.evaluate(max(1, (frame - 4) % 100))) * part
            blocks[name].value = max(v, blocks[name].value) if name == "blink" else v


def material(name, color, metallic=0.0, rough=.5, glow=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Metallic"].default_value, b.inputs["Roughness"].default_value = metallic, rough
    if glow:
        b.inputs["Emission Color"].default_value, b.inputs["Emission Strength"].default_value = (*color, 1), glow
    return m


FLOOR = material("Floor", (.050, .058, .075), .1, .55)
LINE = material("Lines", (.16, .20, .28), 0, .5)
PEARL, BLUE, BRONZE = material("Pearl", (.42, .43, .45), .3, .45), material("Blue", (.020, .050, .140), .3, .45), material("Bronze", (.36, .20, .09), .9, .35)
GLOW = material("Sapphire", (.08, .25, 1.0), 0, .4, 2.5)


def box(size, at, mat, parent=None, bevel=.012, turn=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1)
    o = bpy.context.object
    o.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    o.location, o.rotation_euler = at, turn
    if bevel:
        b = o.modifiers.new("Bevel", "BEVEL")
        b.width, b.segments = bevel, 3
        for f in o.data.polygons:
            f.use_smooth = True
    o.data.materials.append(mat)
    o.parent = parent
    return o


def empty(name):
    o = bpy.data.objects.new(name, None)
    scene.collection.objects.link(o)
    return o


bpy.ops.mesh.primitive_plane_add(size=60)
bpy.context.object.data.materials.append(FLOOR)
grid, dial, chair, desk, gun = (empty(n) for n in ("grid", "dial", "chair", "desk", "gun"))


def floor_lines(gap):
    for o in list(grid.children):
        bpy.data.objects.remove(o)
    for i in range(-24, 25):
        box((14, .008, .002), (0, i * gap, .0006), LINE, grid, 0)
    for i in range(-10, 11):
        box((.008, 48 * gap, .002), (i * .5, 0, .0006), LINE, grid, 0)


for i in range(36):
    a = math.radians(i * 10)
    box((.008, .35 if i % 3 else .6, .002), (math.sin(a) * .95, -math.cos(a) * .95, .0006), LINE, dial, 0, (0, 0, a))

PANEL = material("Panel", (.012, .018, .035), 0, .3)


def furniture():
    """A chair and a standing console, sized by what this person's clips report."""
    for o in [*chair.children, *desk.children]:
        bpy.data.objects.remove(o)
    sit = INFO["Sit"]
    h, edge = sit["seat_height_m"], sit["seat_front_edge_y_blender"]
    box((.50, .46, .07), (0, edge + .23, h - .035), BLUE, chair, .025)
    box((.44, .06, .60), (0, edge + .47, h + .33), BLUE, chair, .025, (math.radians(-6), 0, 0))
    box((.52, .07, .10), (0, edge + .24, h - .11), PEARL, chair)
    box((.12, .12, h - .16), (0, edge + .24, (h - .16) / 2 + .01), PEARL, chair)
    box((.46, .42, .03), (0, edge + .24, .015), PEARL, chair)
    con = INFO["Console"]
    ch, cy = con["console_height_m"], con["hands_y_blender"]
    box((1.10, .40, .045), (0, cy - .02, ch - .0235), PEARL, desk, .015)
    box((.96, .27, .004), (0, cy - .01, ch - .002), PANEL, desk, 0)
    box((.90, .10, ch - .05), (0, cy - .13, (ch - .05) / 2), BLUE, desk, .02)
    for i in range(3):
        for k in range(7):
            box((.055, .020, .003), (-.36 + k * .12, cy - .10 + i * .075, ch + .0002), GLOW if (i + k) % 4 else BRONZE, desk, 0)


# a plain sidearm: origin in the closed fist, barrel along -Y, up +Z
box((.026, .035, .105), (0, .004, -.012), BLUE, gun, .006, (math.radians(-12), 0, 0))
box((.032, .185, .038), (0, -.055, .058), PEARL, gun, .008)
box((.018, .012, .018), (0, -.150, .058), GLOW, gun, .003)

world = bpy.data.worlds.new("Studio")
scene.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (.055, .068, .100, 1)


def area(loc, energy, size, color, target=(0, 0, 1)):
    d = bpy.data.lights.new("Area", "AREA")
    d.energy, d.size, d.color = energy, size, color
    o = bpy.data.objects.new("Area", d)
    o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(o)


area((-1.2, -3.6, 3.4), 260, 1.6, (1, .93, .84))
area((3.4, -1.8, 2.0), 110, 2.2, (.75, .86, 1))
area((-2.4, 3.0, 2.8), 260, 1.4, (.65, .82, 1))
cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
scene.collection.objects.link(cam)
scene.camera = cam
scene.render.engine = "BLENDER_EEVEE_NEXT"
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Medium High Contrast"


def look(loc, target, lens):
    cam.location, cam.data.lens = loc, lens * 1.1
    cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()


VIEW = {                                                      # camera place, target, lens
    "Walk": ((3.6, -2.9, 1.25), (0, 0, .90), 60), "Run": ((4.0, -2.6, 1.25), (0, .05, .90), 58), "Sit": ((3.4, -2.6, 1.35), (0, .22, .86), 58),
    "Stand_Up": ((3.4, -2.6, 1.35), (0, .22, .86), 58), "Console": ((3.1, -2.4, 1.75), (0, -.12, .92), 56), "Talk": ((1.5, -4.2, 1.35), (0, 0, .92), 60),
    "Aim": ((3.3, -3.1, 1.40), (0, -.12, .92), 58), "Hit": ((2.7, -3.6, 1.30), (0, 0, .90), 58), "Fall": ((4.6, -2.3, 1.9), (0, .42, .62), 50),
}
SHOWN = {}


def show(rig, strips, clip):
    st = strips[clip]
    rig.animation_data.action, rig.animation_data.action_slot = st.action, st.action_slot
    gap = INFO[clip].get("stride_m", 1.2) / (4 if clip == "Run" else 2)
    if SHOWN.get("gap") != gap:
        floor_lines(gap)
        SHOWN["gap"] = gap
    for ob, on in ((grid, not clip.startswith("Turn")), (dial, clip.startswith("Turn")), (chair, clip in ("Sit", "Stand_Up")), (desk, clip == "Console"), (gun, clip == "Aim")):
        for c in ob.children:
            c.hide_render = not on
    look(*VIEW.get(clip, ((2.1, -3.9, 1.30), (0, 0, .92), 60)))
    if clip == "Aim":
        scene.frame_set(1)
        w, f = (rig.matrix_world @ rig.pose.bones[b].head for b in ("hand_R", "fingers_R"))
        d = (f - w).normalized()
        gun.matrix_world = Matrix.Translation(w + d * .072 + Vector((.029, 0, -.012)))


def place(clip, frame, end=10000):
    n = INFO[clip]["frames"]
    scene.frame_set(frame % n if INFO[clip]["loops"] else frame)
    face(clip, frame, end)
    grid.location.y = INFO[clip].get("speed_mps", 0) * frame / 30
    dial.rotation_euler.z = -math.radians(INFO[clip].get("turn_deg_per_s", 0)) * frame / 30


if mode == "stills":
    scene.eevee.taa_render_samples = 48
    scene.render.resolution_x, scene.render.resolution_y = 900, 1200
    folder = os.path.join(OUT, "renders")
    os.makedirs(folder, exist_ok=True)
    for name, color, clip, frame in (("40_walk", "plum", "Walk", 1), ("41_run", "slate", "Run", 8), ("42_sit", "moss", "Sit", 48),
                                     ("43_console", "slate", "Console", 22), ("44_talk", "plum", "Talk", 50), ("45_aim", "moss", "Aim", 0)):
        if pick and name not in pick:
            continue
        rig, strips, new = load(color)
        show(rig, strips, clip)
        place(clip, frame)
        scene.render.filepath = os.path.join(folder, name + ".png")
        bpy.ops.render.render(write_still=True)
        for o in new:
            bpy.data.objects.remove(o)
else:
    scene.eevee.taa_render_samples = 12
    scene.render.resolution_x, scene.render.resolution_y = 720, 960
    scene.render.image_settings.file_format = "JPEG"
    scene.render.image_settings.quality = 95
    folder = os.path.join(OUT, "video")
    os.makedirs(folder, exist_ok=True)
    who = dict(Idle="plum", Walk="plum", Run="slate", Turn_L="slate", Turn_R="moss", Sit="moss", Stand_Up="moss", Console="slate", Talk="plum", Aim="moss", Hit="slate", Fall="moss")
    for clip in pick or who:
        rig, strips, new = load(who[clip])
        n = INFO[clip]
        with tempfile.TemporaryDirectory(dir=args[2] if len(args) > 2 else None) as tmp:
            show(rig, strips, clip)
            count = n["frames"] * max(1, math.ceil(4 * 30 / n["frames"])) if n["loops"] else n["frames"] + 1
            for f in range(count):
                place(clip, f, count)
                scene.render.filepath = os.path.join(tmp, f"{f:04d}.jpg")
                bpy.ops.render.render(write_still=True)
            src = ["-framerate", "30", "-i", os.path.join(tmp, "%04d.jpg")]
            flt = "null"
            if not n["loops"]:                                # hold both ends so the poses can be read
                flt = "tpad=start_mode=clone:start_duration=0.4:stop_mode=clone:stop_duration=0.9"
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *src, "-vf", flt + ",format=yuv420p", "-c:v", "libx264", "-crf", "18", "-preset", "medium",
                            "-movflags", "+faststart", os.path.join(folder, clip.lower() + ".mp4")], check=True)
        for o in new:
            bpy.data.objects.remove(o)
        print("VIDEO", clip, count, "frames", flush=True)
print("RENDER OK")
