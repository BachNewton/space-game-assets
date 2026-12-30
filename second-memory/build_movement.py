"""Adds the shared movement clips to the crew and the suit, then renders them. Run after build_character.py and build_eva_suit.py.

Run:  blender --background --factory-startup --python build_movement.py -- [--final]
Writes the clips into lorune_crew.glb and lorune_eva.glb, a .movement.json beside each, and renders/29_movement_*.png.
"""
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "tools"))
sys.dont_write_bytecode = True
import json
import struct

import movement

HEAD_FREEDOM = .25


def visor_apart(path):
    """Visor_Close drives the visor alone, and no other clip touches it, so a game can play it over any movement."""
    data = open(path, "rb").read()
    size = struct.unpack("<I", data[12:16])[0]
    doc = json.loads(data[20:20 + size])
    visor = next(i for i, n in enumerate(doc["nodes"]) if n.get("name") == "visor")
    for a in doc["animations"]:
        a["channels"] = [c for c in a["channels"] if (c["target"]["node"] == visor) == (a["name"] == "Visor_Close")]
    # inside a helmet the head turns only a little: every pose of neck and head is drawn toward its rest
    start, held = 20 + size + 8, {i: n for i, n in enumerate(doc["nodes"]) if n.get("name") in ("neck", "head")}
    data, done = bytearray(data), set()
    for a in doc["animations"]:
        for c in a["channels"]:
            if c["target"]["node"] in held and c["target"]["path"] == "rotation":
                k = a["samplers"][c["sampler"]]["output"]
                if k in done:
                    continue
                done.add(k)
                acc = doc["accessors"][k]
                at = start + doc["bufferViews"][acc["bufferView"]].get("byteOffset", 0) + acc.get("byteOffset", 0)
                q = np.frombuffer(bytes(data[at:at + acc["count"] * 16]), "<f4").reshape(-1, 4).copy()
                rest = np.array(held[c["target"]["node"]].get("rotation", (0, 0, 0, 1)))
                q *= np.where(q @ rest < 0, -1, 1)[:, None]
                q = rest + (q - rest) * HEAD_FREEDOM
                data[at:at + acc["count"] * 16] = (q / np.linalg.norm(q, axis=1, keepdims=True)).astype("<f4").tobytes()
    data = bytes(data)
    text = json.dumps(doc, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    body = struct.pack("<I", len(text)) + b"JSON" + text + data[20 + size:]
    with open(path, "wb") as f:
        f.write(data[:8] + struct.pack("<I", 12 + len(body)) + body)



FULL = "--final" in sys.argv
for who, setup in (("lorune_crew", "lorune_movement"), ("lorune_eva", "lorune_eva_movement")):
    path = os.path.join(HERE, who + ".glb")
    movement.build(path, path, os.path.join(HERE, setup + ".json"))
    if who == "lorune_eva":
        visor_apart(path)

SHOTS = [("walk", "lorune_crew", "Walk", .30), ("run", "lorune_crew", "Run", .30), ("sit", "lorune_crew", "Sit", 1.0), ("console", "lorune_crew", "Console", .4),
         ("talk", "lorune_crew", "Talk", .35), ("aim", "lorune_crew", "Aim", .4), ("hit", "lorune_crew", "Hit", .3), ("fall", "lorune_crew", "Fall", .55), ("suit_walk", "lorune_eva", "Walk", .30)]
with bpy.data.libraries.load(os.path.join(HERE, "lorune_crew.blend")) as (src, dst):
    dst.worlds = ["Studio"]
    dst.objects = [n for n in src.objects if n.startswith(("Area", "Studio floor"))]
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete()
scene = bpy.context.scene
scene.world = dst.worlds[0]
for o in dst.objects:
    scene.collection.objects.link(o)
cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
scene.collection.objects.link(cam)
scene.camera = cam
scene.render.engine = "BLENDER_EEVEE_NEXT"
scene.eevee.taa_render_samples = 48 if FULL else 16
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Medium High Contrast"
scene.render.fps = 30
scene.render.resolution_x, scene.render.resolution_y = (900, 1200) if FULL else (450, 600)
loaded = None
for name, who, clip, part in SHOTS:
    if who != loaded:
        for o in [o for o in bpy.data.objects if o.name not in [x.name for x in dst.objects] and o != cam]:
            bpy.data.objects.remove(o)
        bpy.ops.import_scene.gltf(filepath=os.path.join(HERE, who + ".glb"))
        loaded = who
        rig = next(o for o in bpy.data.objects if o.type == "ARMATURE")
        skins = [o for o in rig.children_recursive if o.type == "MESH" and o.find_armature()]
        for o in bpy.data.objects:                 # held-prop helpers and bone shapes stay out of the picture
            if o.type == "MESH" and o not in skins and o.name not in [x.name for x in dst.objects]:
                o.hide_render = True
    track = next(t for t in rig.animation_data.nla_tracks if t.name == clip)
    rig.animation_data.action = None
    for t in rig.animation_data.nla_tracks:
        t.mute, t.is_solo = t != track, False
    a, b = track.strips[0].frame_start, track.strips[0].frame_end
    scene.frame_set(round(a + (b - a) * part))
    if clip == "Aim":                              # with the College's own emitter in hand
        old = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=os.path.join(HERE, "long_line.glb"))
        gun = [o for o in bpy.data.objects if o not in old]
        now = scene.frame_current
        scene.frame_set(int(min(t.strips[0].frame_start for o in gun if o.animation_data for t in o.animation_data.nla_tracks)))
        for o in gun:                              # cell in, legs folded
            if o.animation_data:
                o.animation_data.action = None
                for t in o.animation_data.nla_tracks:
                    t.mute = True
        scene.frame_set(now)
        top, grip, off = next(o for o in gun if not o.parent), next(o for o in gun if o.name.startswith("Grip_Main")), next(o for o in gun if o.name.startswith("Grip_Off"))
        bpy.context.view_layer.update()
        top.matrix_world = bpy.data.objects["Hand_R"].matrix_world @ grip.matrix_world.inverted() @ top.matrix_world
        bpy.context.view_layer.update()
        print("AIM off hand to Grip_Off: %.3f m" % (bpy.data.objects["Hand_L"].matrix_world.translation - off.matrix_world.translation).length)
        muzzle = next((o for o in gun if o.name.startswith("Muzzle")), None)
        if muzzle:
            print("AIM barrel direction", [round(v, 2) for v in (muzzle.matrix_world.translation - grip.matrix_world.translation).normalized()])
    dg = bpy.context.evaluated_depsgraph_get()
    pts = [o.matrix_world @ v.co for s in skins for o in (s.evaluated_get(dg),) for v in o.data.vertices]
    lo, hi = Vector(map(min, zip(*pts))), Vector(map(max, zip(*pts)))
    mid = (lo + hi) / 2
    view = Vector((-1.0, -1.15, .22)).normalized()
    cam.data.lens = 70
    d = 6.0
    cam.location = mid + view * d
    cam.rotation_euler = (-view).to_track_quat("-Z", "Y").to_euler()
    bpy.context.view_layer.update()
    inv = cam.matrix_world.inverted()
    q = [inv @ p for p in pts]
    tall = max(max(abs(p.y / p.z) for p in q) / (36 / 70 / 2 * .85), max(abs(p.x / p.z) for p in q) / (27 / 70 / 2 * .85))
    cam.data.lens = 70 / tall                      # the figure fills 85% of the frame
    scene.render.filepath = os.path.join(HERE, "renders", f"29_movement_{name}.png")
    bpy.ops.render.render(write_still=True)
    if clip == "Aim":
        for o in gun:
            bpy.data.objects.remove(o)
print("BUILD OK")
