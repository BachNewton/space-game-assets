"""The part of lod.py --view that draws: a model and its lighter version as a player sees them in space, at their real distance.

    python tools/run_blender.py tools/lod_view.py <jobs.json>

A screen of 1920 x 1080, 85 degrees wide, one sun, black sky. Each side is drawn once in full quality, once with only its own lights, and then from an eye that
drifts sideways by a part of a pixel at a time, in the quality of a game and in full quality: what differs between those two is what shimmers.
"""
import json
import math
import os
import sys

import bpy
from mathutils import Euler, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
ARGS = json.load(open(sys.argv[sys.argv.index("--") + 1]))
WIDE, HIGH, ANGLE = 1920, 1080, math.radians(85)
FOCUS = WIDE / 2 / math.tan(ANGLE / 2)                                 # pixels that something as wide as it is far away fills

FAINT = 2 ** -9                                                        # lights are measured this much fainter and exposed that much longer: EEVEE holds back bright samples, and would lose most of a lamp smaller than a pixel


def stronger(by):
    for m in bpy.data.materials:
        for n in m.node_tree.nodes if m.use_nodes else ():
            if n.type == "BSDF_PRINCIPLED":
                n.inputs["Emission Strength"].default_value *= by


for job in ARGS:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    try:
        sc = bpy.context.scene
        sc.render.engine = "BLENDER_EEVEE_NEXT"
        sc.render.film_transparent = True
        sc.render.resolution_x, sc.render.resolution_y = WIDE, HIGH
        sc.view_settings.view_transform = "Standard"
        sc.render.image_settings.file_format, sc.render.image_settings.color_mode = "PNG", "RGBA"
        w = sc.world = bpy.data.worlds.new("w")
        w.use_nodes = True
        sky = w.node_tree.nodes["Background"].inputs
        sky[0].default_value = (.35, .4, .5, 1)
        d = bpy.data.lights.new("sun", "SUN")
        d.energy, d.angle = 4, .01
        sun = bpy.data.objects.new("sun", d)
        sun.rotation_euler = Euler([math.radians(x) for x in (62, 0, 50)])
        sc.collection.objects.link(sun)
        cam = bpy.data.objects.new("eye", bpy.data.cameras.new("eye"))
        cam.data.sensor_fit, cam.data.angle = "HORIZONTAL", ANGLE
        sc.collection.objects.link(cam)
        sc.camera = cam
        things = {}
        for n in sorted(os.listdir(job["folder"])):
            if n.endswith(".glb"):
                before = set(bpy.data.objects)
                bpy.ops.import_scene.gltf(filepath=os.path.join(job["folder"], n))
                things[n[:-4]] = [o for o in bpy.data.objects if o not in before]
        x, y, z = job["middle"]
        at = Vector((x, -z, y))
        for far, which in job["distances"]:
            half = max(8, job["across"] / far * FOCUS * .55 + 4)       # only the part of the screen with the ship in it is drawn
            sc.render.use_border = sc.render.use_crop_to_border = True
            sc.render.border_min_x, sc.render.border_max_x = .5 - half / WIDE, .5 + half / WIDE
            sc.render.border_min_y, sc.render.border_max_y = .5 - half / HIGH, .5 + half / HIGH
            cam.data.clip_start, cam.data.clip_end = far * .5, far * 2
            for v, (around, up) in enumerate(job["views"]):
                around, up = math.radians(around), math.radians(up)
                way = Vector((math.sin(around) * math.cos(up), -math.cos(around) * math.cos(up), math.sin(up)))
                turn = (-way).to_track_quat("-Z", "Y")
                cam.rotation_euler = turn.to_euler()
                side, high = turn @ Vector((1, 0, 0)), turn @ Vector((0, 1, 0))
                for who, name in (("full", "full"), ("light", which)):
                    for n, obs in things.items():
                        for o in obs:
                            o.hide_render = n != name or o.type in ("LIGHT", "CAMERA") or o.name.startswith("Icosphere")

                    def shoot(label, shift, samples, lit=True):
                        cam.location = at + way * far + (side * shift * .37 + high * shift * .21) * far / FOCUS
                        sun.hide_render = not lit
                        sky[1].default_value = .04 if lit else 0
                        sc.view_settings.exposure = 0 if lit else -math.log2(max(job["light"], 1) * FAINT)
                        sc.eevee.taa_render_samples = samples
                        sc.render.filepath = os.path.join(job["folder"], f"{far}_{v}_{who}{label}.png")
                        bpy.ops.render.render(write_still=True)
                    shoot("", 0, 32)
                    if job["light"] > 0:
                        stronger(FAINT)
                        shoot("_glow", 0, 32, False)
                        stronger(1 / FAINT)
                    for k in range(job["frames"]):
                        shoot(f"_game{k}", k, 4)
                        shoot(f"_true{k}", k, 32)
    except Exception:
        import traceback
        print("LOD FAILED", job["folder"])
        traceback.print_exc()
