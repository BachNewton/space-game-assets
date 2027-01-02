"""Pictures of a finished person straight from the .glb:

    python tools/run_blender.py tools/look_person.py <glb> <out prefix> [light=soft|side|<room.glb>] [at=Seat_01] [size=900x1100] [samples=80] shot ...

A shot is a view, with the clip and the moment in it before it: "face", "Seated@0.5:elbow", "Walk@0.3:back". Without a clip the person stands as modeled.
Light: soft (a room), side (one hard lamp beside the person and almost nothing else, which shows every fold and every flaw), or a room of ours with
its real lamps, where the person is put on the marker `at`. "face=smile" adds a face shape, "hide=Shoes" leaves a part out, "held=<glb>:<node>@Hand_L,<node>@Hand_R" puts things into the hands. Pictures: <out prefix>_<light>_<clip>_<view>.png
"""
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True
import person  # noqa: E402

GLB, OUT, *REST = sys.argv[sys.argv.index("--") + 1:]
opt = dict(a.split("=", 1) for a in REST if "=" in a)
shots = [a for a in REST if "=" not in a] or ["whole", "face"]
light = opt.get("light", "soft")
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.fps = 30
place = Matrix()
if light.endswith(".glb"):
    import room_lamps
    bpy.ops.import_scene.gltf(filepath=light)
    for o in list(sc.objects):
        if o.name.startswith(("Collision", "Trigger", "Icosphere")):
            o.hide_render = True
        if o.animation_data:
            for t in o.animation_data.nla_tracks:
                t.mute = True
    room_lamps.as_area([o for o in sc.objects if o.type == "LIGHT"])
    room_lamps.glow_for_the_eye()
    place = sc.objects[opt.get("at", "Seat_01")].matrix_world.normalized()
room = set(sc.objects)
bpy.ops.import_scene.gltf(filepath=GLB)
new = [o for o in sc.objects if o not in room]
rig = next(o for o in new if o.type == "ARMATURE")
rig.matrix_world = place @ rig.matrix_world
strips, face_strips = {}, {}
for o in new:
    if o.name.startswith(("Collision", "Icosphere")) or o.type == "MESH" and o.parent is None:
        o.hide_render = True
    for owner, into in ((o, strips), (o.data.shape_keys if o.type == "MESH" and o.data.shape_keys else None, face_strips.setdefault(o.name, {}))):
        if owner and owner.animation_data:
            owner.animation_data.action = None
            for t in owner.animation_data.nla_tracks:
                t.mute = True
                if t.strips:
                    into[t.name.split(".")[0]] = t.strips[0]
    if o.type == "MESH" and o.data.shape_keys and opt.get("face", "") in o.data.shape_keys.key_blocks:
        o.data.shape_keys.key_blocks[opt["face"]].value = 1

    if o.name.split(".")[0] in opt.get("hide", "").split(","):
        o.hide_render = True
if opt.get("held"):
    path, parts = opt["held"].rsplit(":", 1)
    before = set(sc.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    things = set(sc.objects) - before
    for part in parts.split(","):
        node, marker = part.split("@")
        o = next(t for t in things if t.name.split(".")[0] == node)
        o.parent, o.matrix_parent_inverse, o.matrix_basis = next(h for h in new if h.name.split(".")[0] == marker), Matrix(), Matrix()


def pose(clip, at):
    """The body clip, and the folds that go with it: shapes of the clothes that the same clip moves."""
    st = strips[clip]
    rig.animation_data.action, rig.animation_data.action_slot = st.action, st.action_slot
    for o in new:
        if o.type == "MESH" and o.data.shape_keys and clip in face_strips.get(o.name, {}):
            s, ad = face_strips[o.name][clip], o.data.shape_keys.animation_data
            ad.action, ad.action_slot = s.action, s.action_slot
    f = st.action.frame_range[0] + at * (st.action.frame_range[1] - st.action.frame_range[0])
    sc.frame_set(int(f), subframe=f % 1)


turn = np.array(place.to_3x3())
pos = lambda b: turn.T @ (np.array(rig.matrix_world @ rig.pose.bones[b if b in rig.pose.bones else b.replace("middle_01", "fingers")].head) - np.array(place.translation))
shot = person.studio((0, -.1, 1.6))
if light.endswith(".glb"):
    for o in list(sc.objects):
        if o.type == "LIGHT" and o not in room:
            bpy.data.objects.remove(o)
    sc.world.node_tree.nodes["Background"].inputs[0].default_value = (.004, .005, .008, 1)
    sc.view_settings.exposure = float(opt.get("exposure", -1.2))
else:
    for o in list(sc.objects):
        if o.type == "LIGHT":
            bpy.data.objects.remove(o)
    lamps = [((-2.2, -3.0, 3.2), 190, 1.5, (1, .95, .88)), ((3.2, -2.0, 2.0), 60, 2.2, (.8, .88, 1)), ((1.6, 2.8, 3.0), 210, 1.2, (.85, .92, 1)), ((-1.6, -2.6, .9), 40, 2, (1, 1, 1))] if light == "soft" else \
        [((-3.4, -.5, 2.0), 420, .25, (1, .96, .9))]
    for at, e, size, col in lamps:
        l = bpy.data.lights.new("l", "AREA")
        l.energy, l.size, l.color = e, size, col
        o = bpy.data.objects.new("l", l)
        sc.collection.objects.link(o)
        o.location = at
        o.rotation_euler = (Vector((0, 0, 1.0)) - o.location).to_track_quat("-Z", "Y").to_euler()
    if light == "side":
        sc.world.node_tree.nodes["Background"].inputs[0].default_value = (.02, .023, .03, 1)
    me = bpy.data.meshes.new("floor")
    me.from_pydata([(-6, -6, 0), (6, -6, 0), (6, 6, 0), (-6, 6, 0)], [], [(0, 1, 2, 3)])
    me.materials.append(person.material("floor", flat=(.10, .11, .125), rough=.45))
    sc.collection.objects.link(bpy.data.objects.new("floor", me))
sc.cycles.samples = int(opt.get("samples", 80))
size = tuple(int(x) for x in opt.get("size", "900x1100").split("x"))
for s in shots:
    clip, v = s.split(":") if ":" in s else ("", s)
    if clip:
        name, at = (clip.split("@") + [".3"])[:2]
        pose(name, float(at))
    bpy.context.view_layer.update()
    eye = pos("head") + np.array([0, -.08, .09])
    hand, chest, hips, wl, el, kn, fo, sh = (pos(b) for b in ("middle_01_L", "chest", "hips", "hand_L", "forearm_L", "shin_L", "foot_L", "upper_arm_L"))
    mid, tall = np.array([hips[0], hips[1], 0]), (eye[2] - .0) / 1.7
    body = (eye + hips) / 2 * [1, 1, 0] + [0, 0, max(.5, (eye[2] + .1) / 2)]
    V = {"whole": (mid + [-1.5, -4.6, 1.35], body, 72 / max(tall, .8)), "ahead": (mid + [0, -4.9, .9], body, 72 / max(tall, .8)), "front": (eye + [0, -.60, .01], eye + [0, 0, -.03], 52), "quarter": (eye + [-.37, -.47, .02], eye + [0, 0, -.03], 52),
         "back": (mid + [1.7, 4.4, 1.5], body, 72 / max(tall, .8)), "left": (mid + [4.9, -.7, 1.2], body, 72 / max(tall, .8)),
         "right": (mid + [-4.9, -.7, 1.2], body, 72 / max(tall, .8)), "face": (eye + [-.22, -1.05, .02], eye + [0, 0, -.045], 92), "meter": (eye + [.25, -.97, .0], eye + [0, 0, -.03], 50),
         "side": (eye + [-1.0, -.15, .05], eye + [0, .05, -.03], 88), "nape": (eye + [.45, 1.05, .05], eye + [0, .06, -.03], 80), "hairline": (eye + [-.10, -.62, .20], eye + [0, 0, .06], 90),
         "hand": (hand + [.32, -.62, .16], hand, 80), "chest": (chest + [.22, -.95, .20], chest + [.05, 0, .10], 60), "collar": (eye + [.25, -.62, -.10], eye + [.02, 0, -.20], 80),
         "shoulder": (sh + [.55, -.62, .22], sh + [0, 0, -.06], 66), "upperback": (chest + [.35, 1.05, .25], chest + [0, 0, .08], 56), "elbow": (el + [.62, -.38, .12], el, 66), "elbowback": (el + [.55, .62, .12], el, 66),
         "cuff": (wl + [.42, -.42, .16], wl + [0, 0, .05], 75), "belt": (hips + [-.2, -.85, .15], hips + [0, 0, .06], 62), "knee": (kn + [.45, -.85, .12], kn, 66), "kneeback": (kn + [.5, .85, .12], kn, 66),
         "feet": (fo + [.6, -.95, .38], fo + [0, -.03, .02], 66), "grip": ((wl + pos("hand_R")) / 2 + [-.75, -.75, .25], (hand + pos("middle_01_R")) / 2, 75),
         "seat": (hips + [-1.5, -.9, .35], hips + [0, -.1, .05], 70), "seat2": (hips + [1.6, -.2, .3], hips + [0, -.1, .05], 70), "lap": (hips + [.35, -1.5, .75], hips + [0, -.15, .05], 66),
         "threequarter": (eye + [.75, -2.3, .05], eye + [0, 0, -.30], 80), "bust": (eye + [-.55, -1.75, .03], eye + [0, 0, -.19], 80)}
    a, b, lens = V[v]
    a, b = (place @ Vector(a)), (place @ Vector(b))
    sc.camera.data.clip_start = .03 if light in ("soft", "side") else .15
    shot(f"{OUT}_{os.path.basename(light).split('.')[0][-6:]}_{clip.split('@')[0] or 'Rest'}_{v}.png", tuple(a), tuple(b), lens, size)
    print("PICTURE", s, flush=True)
