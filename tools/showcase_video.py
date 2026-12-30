"""Films a finished .glb for the showcase. Run through the queue:

    python run_blender.py showcase_video.py ship   model.glb out.mp4   full turn while doors, weapons and drives work
    python run_blender.py showcase_video.py person model.glb out.mp4   every clip in turn, captioned
    python run_blender.py showcase_video.py world  model.glb out.mp4   the globe turning from day into night
    python run_blender.py showcase_video.py thing  model.glb out.mp4   full turn of a small object, every clip playing

Add "draft" at the end for a quick low-quality test. Captions need ffmpeg on the PATH.
"""
import math
import os
import shutil
import subprocess
import sys

import bpy
from mathutils import Matrix, Vector

kind, source, target = sys.argv[sys.argv.index("--") + 1:][:3]
DRAFT = "draft" in sys.argv
source, target = os.path.abspath(source), os.path.abspath(target)
FPS = 30 if kind == "person" else 24
SECONDS = {"ship": 14, "world": 12, "thing": 9}.get(kind, 0)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.fps = FPS
bpy.ops.import_scene.gltf(filepath=source)
everything = list(bpy.data.objects)
HIDDEN = ("Icosphere", "Collision", "Trigger")
for o in everything:
    if o.name.startswith(HIDDEN) or o.type in ("LIGHT", "CAMERA"):
        o.hide_render = True
meshes = [o for o in everything if o.type == "MESH" and not o.hide_render]

# ---------------------------------------------------------------- clips
tracks = {}
for o in everything:
    ad = o.animation_data
    if not ad:
        continue
    ad.action = None
    for t in ad.nla_tracks:
        t.mute = True
        tracks.setdefault(t.name.rsplit(".", 1)[0] if t.name[-3:].isdigit() and "." in t.name else t.name, []).append((o, t))


for o in everything:                             # faces keep their clips on their morph targets
    ad = o.data.shape_keys.animation_data if o.type == "MESH" and o.data.shape_keys else None
    for t in (ad.nla_tracks if ad else []):
        t.mute = True
        tracks.setdefault(t.name.split(".")[0], []).append((o, t))
    if ad:
        ad.action = None


def play(track, start, repeat=1.0, hold="HOLD"):
    track.mute = False
    for st in track.strips:
        length = st.action_frame_end - st.action_frame_start
        st.frame_start, st.frame_end = start, start + length
        st.repeat = repeat
        st.extrapolation = hold
        st.blend_type = "REPLACE"
        return length * repeat


captions = []
if kind == "person":
    ORDER = ["Idle", "Talk", "Greet", "Walk", "Run", "Turn_L", "Turn_R", "Console", "Sit", "Stand_Up", "Aim", "Hit", "Fall",
             "EVA_Float", "EVA_Walk", "EVA_Reach", "Visor_Close"]
    WITH = {"Talk": ("Mouth_Talk", "Voice_Talk"), "Idle": ("Blink",)}         # face clips play along instead of getting a turn
    faces = {k: tracks.pop(k) for k in ("Mouth_Talk", "Voice_Talk", "Blink") if k in tracks}
    place = lambda n: ORDER.index(n) if n in ORDER else 8.5 if "Seat" in n else 2.5       # seated between Sit and Stand_Up, gestures after Talk
    names = sorted((n for n in tracks if not n.endswith("_Original") or n[:-9] not in tracks), key=lambda n: (place(n), n))
    at = 1
    for n in names:
        o, t = tracks[n][0]
        length = max(t.strips[0].action_frame_end - t.strips[0].action_frame_start, 1)
        loops = max(1, round(FPS * 2.6 / length))
        looping = n in ("Idle", "Talk", "Walk", "Run", "Console", "EVA_Float", "EVA_Walk")
        used = 0
        for _, track in tracks[n]:
            used = play(track, at, loops if looping else 1, "NOTHING")
        used = int(max(used, 1))
        for k in WITH.get(n, ()):
            for _, track in faces.get(k, []):
                long = track.strips[0].action_frame_end - track.strips[0].action_frame_start
                play(track, at + (12 if k == "Blink" else 0), 1 if k == "Blink" else max(1, used / long), "NOTHING")
        captions.append((n, at, at + used))
        at += used
    last = max(at - 1, 2)
else:
    last = SECONDS * FPS
    busy = set()
    skip = ("close", "spin", "idle", "pulse", "loop")
    queue = [n for n in sorted(tracks) if not any(k in n.lower() for k in skip)]
    step = (last - 90) / max(len(queue), 1)
    for k, n in enumerate(queue):                # one after another, one clip per part
        for o, t in tracks[n]:
            if o.name not in busy:
                busy.add(o.name)
                play(t, 20 + k * step)
    for n in tracks:
        if n not in queue and "close" not in n.lower():
            for o, t in tracks[n]:
                if o.name not in busy:
                    busy.add(o.name)
                    length = max(t.strips[0].action_frame_end - t.strips[0].action_frame_start, 1)
                    play(t, 1, last / length + 1)
scene.frame_start, scene.frame_end = 1, int(last)

# ---------------------------------------------------------------- size, camera, light
scene.frame_set(1)
bpy.context.view_layer.update()
graph = bpy.context.evaluated_depsgraph_get()
pts = [o.evaluated_get(graph).matrix_world @ Vector(c) for o in meshes for c in o.evaluated_get(graph).bound_box]
lo, hi = (Vector([f(p[i] for p in pts) for i in range(3)]) for f in (min, max))
mid, size = (lo + hi) / 2, hi - lo
cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
rig = bpy.data.objects.new("Rig", None)
for o in (cam, rig):
    bpy.context.collection.objects.link(o)
scene.camera, cam.parent = cam, rig
rig.location = mid
r = scene.render
r.resolution_x, r.resolution_y = (810, 1080) if kind == "person" else (1920, 1080)
if DRAFT:
    r.resolution_percentage = 40
cam.data.lens = 50
half_v = math.atan(36 / (2 * 50) * min(1, r.resolution_y / r.resolution_x if kind != "person" else 1))
half_h = math.atan(math.tan(half_v) * r.resolution_x / r.resolution_y)
round_ = math.hypot(size.x, size.y) / 2
if kind == "person":
    dist = max(size.z * .70 / math.tan(half_v), size.x * .62 / math.tan(half_h)) + size.y / 2
    raise_ = 6
    cam.data.shift_y = -.07
elif kind == "world":
    dist, raise_ = 1.25 / math.sin(half_v), 12
else:
    raise_ = 20
    up = size.z / 2 * math.cos(math.radians(20)) + round_ * math.sin(math.radians(20))
    dist = max(round_ * 1.04 / math.sin(half_h), up * 1.08 / math.tan(half_v) + round_ * .35)
e = math.radians(raise_)
cam.location = (0, -dist * math.cos(e), dist * math.sin(e))
cam.rotation_euler = (-cam.location).to_track_quat("-Z", "Y").to_euler()
cam.data.clip_start, cam.data.clip_end = dist / 500, dist * 40


def sun(toward, energy, color, angle, parent=None):
    d = bpy.data.lights.new("Sun", "SUN")
    d.energy, d.color, d.angle = energy, color, math.radians(angle)
    o = bpy.data.objects.new("Sun", d)
    o.rotation_euler = Vector(toward).to_track_quat("-Z", "Y").to_euler()
    o.parent = parent
    bpy.context.collection.objects.link(o)


world = bpy.data.worlds.new("World")
scene.world = world
world.use_nodes = True
nt = world.node_tree
if kind == "person":
    nt.nodes["Background"].inputs["Color"].default_value = (.27, .295, .33, 1)
    nt.nodes["Background"].inputs["Strength"].default_value = .9
    sun((.5, .9, -.8), 3.2, (1, .95, .88), 8)
    sun((-.8, .5, -.3), 1.2, (.6, .78, 1), 12)
    sun((.2, -1, -.5), 2.0, (.8, .9, 1), 8)
    if not any("EVA" in n for n in tracks):
        pass
    bpy.ops.mesh.primitive_plane_add(size=60, location=(mid.x, mid.y, min(lo.z, 0)))
    m = bpy.data.materials.new("Floor")
    m.use_nodes = True
    m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (.12, .14, .17, 1)
    m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = .7
    bpy.context.object.data.materials.append(m)
    rig.rotation_euler.z = math.radians(28)
else:
    co, vo, ra = (nt.nodes.new(k) for k in ("ShaderNodeTexCoord", "ShaderNodeTexVoronoi", "ShaderNodeValToRGB"))
    vo.inputs["Scale"].default_value = 130
    ra.color_ramp.elements[0].position, ra.color_ramp.elements[0].color = .03, (.9, .95, 1, 1)
    ra.color_ramp.elements[1].position, ra.color_ramp.elements[1].color = .07, (.010, .014, .026, 1)
    nt.links.new(co.outputs["Generated"], vo.inputs["Vector"])
    nt.links.new(vo.outputs["Distance"], ra.inputs["Fac"])
    nt.links.new(ra.outputs["Color"], nt.nodes["Background"].inputs["Color"])
    if kind == "world":
        light = Vector((-.95, -.05, .22)).normalized()
        sun(-light, 4.5, (1, .96, .9), .6)
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import world_look
        world_look.dress(os.path.dirname(source), radius=1.0)
        world_look.sun(light)
        for o in meshes:
            o.visible_shadow = o.name.startswith("Surface") or "Rings" in o.name
    else:
        sun((.55, .75, -.62), 3.0, (1, .95, .88), 2, rig)
        sun((-.8, .5, .25), 1.3, (.55, .74, 1), 6, rig)
        sun((-.2, -.9, -.6), 1.5, (.75, .85, 1), 10, rig)
        nt.nodes["Background"].inputs["Strength"].default_value = 1

# ---------------------------------------------------------------- turning
turner = None
if kind == "world":
    turner = bpy.data.objects.new("Turner", None)
    bpy.context.collection.objects.link(turner)
    for o in everything:
        if o.parent is None:
            o.parent = turner
if kind != "person":
    ob, start, end = (turner, 0, math.tau) if turner else (rig, math.radians(-38), math.radians(-38) + math.tau)
    for f, a in ((1, start), (last + 1, end)):
        ob.rotation_euler.z = a
        ob.keyframe_insert("rotation_euler", index=2, frame=f)
    for fc in ob.animation_data.action.fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR"

r.engine = "BLENDER_EEVEE_NEXT"
scene.eevee.taa_render_samples = 6 if DRAFT else 16
scene.view_settings.view_transform, scene.view_settings.look = "AgX", "AgX - Medium High Contrast"
r.image_settings.file_format = "FFMPEG"
r.ffmpeg.format, r.ffmpeg.codec = "MPEG4", "H264"
r.ffmpeg.constant_rate_factor, r.ffmpeg.gopsize = "HIGH", 24
os.makedirs(os.path.dirname(target), exist_ok=True)
raw = target[:-4] + "_raw.mp4" if captions else target
r.filepath = raw
bpy.ops.render.render(animation=True)
if captions:
    font = "C\\:/Windows/Fonts/segoeui.ttf"
    draw = ",".join(f"drawtext=fontfile='{font}':text='{n.replace('_', ' ')}':x=(w-tw)/2:y=h-th-36:fontsize=34:fontcolor=white:"
                    f"box=1:boxcolor=black@0.45:boxborderw=12:enable='between(n,{a - 1},{b - 2})'" for n, a, b in captions)
    done = shutil.which("ffmpeg") and subprocess.call(["ffmpeg", "-loglevel", "error", "-y", "-i", raw, "-vf", draw, "-c:v", "libx264",
                                                       "-crf", "18", "-pix_fmt", "yuv420p", target]) == 0
    if done:
        os.remove(raw)
    else:
        os.replace(raw, target)
print("VIDEO OK", target, f"{last / FPS:.1f} s, {os.path.getsize(target) / 1e6:.1f} MB; clips:", list(tracks))
