"""Pictures of the Long Winter, for the scripts beside it:  look.take(names, folder, views)"""
import math
import os

import bpy
from mathutils import Vector

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")


def sky(sc):
    w = bpy.data.worlds.new("W")
    sc.world = w
    w.use_nodes = True
    nt = w.node_tree
    bg = nt.nodes["Background"]
    co, vo, ra = nt.nodes.new("ShaderNodeTexCoord"), nt.nodes.new("ShaderNodeTexVoronoi"), nt.nodes.new("ShaderNodeValToRGB")
    vo.inputs["Scale"].default_value = 210
    ra.color_ramp.elements[0].color, ra.color_ramp.elements[1].position, ra.color_ramp.elements[1].color = (1, 1, 1, 1), .06, (.0035, .005, .010, 1)
    nt.links.new(co.outputs["Generated"], vo.inputs["Vector"])
    nt.links.new(vo.outputs["Distance"], ra.inputs[0])
    nt.links.new(ra.outputs[0], bg.inputs[0])
    for d, e, c in (((1.0, -.75, 1.0), 2.6, (1, .95, .88)), ((-.9, .6, .1), .7, (.45, .6, 1)), ((-.3, -.9, -.8), .45, (.6, .7, 1))):
        lamp = bpy.data.lights.new("S", "SUN")
        lamp.energy, lamp.color, lamp.angle = e, c, .02
        o = bpy.data.objects.new("S", lamp)
        o.rotation_euler = (-Vector(d)).to_track_quat("-Z", "Y").to_euler()
        sc.collection.objects.link(o)


def graphics(sc, samples=128):
    sc.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "OPTIX"
    prefs.get_devices()
    for q in prefs.devices:
        q.use = q.type == "OPTIX"
    sc.cycles.device = "GPU" if any(q.use for q in prefs.devices) else "CPU"
    sc.cycles.samples, sc.cycles.use_denoising = samples, True
    sc.view_settings.view_transform, sc.view_settings.look = "AgX", "AgX - Medium High Contrast"


def beside(sc, cam, out, kms=(2, 20)):
    """The ship beside the Common Resolve, 2 and 20 km away, on a screen of 1920 pixels that shows 85 degrees: the middle of the screen."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(ROOT, "common-resolve", "common_resolve.glb"))
    for o in [o for o in bpy.data.objects if o not in before]:
        if o.name.startswith(("Icosphere", "Collision", "Trigger")) or o.type in ("LIGHT", "EMPTY"):
            o.hide_render = True
        if not o.parent:
            o.location.x -= 230
    way = Vector((.35, -1, -.16)).normalized()
    for km in kms:
        cam.location = Vector((-105, 0, 0)) + way * km * 1000
        cam.rotation_euler = (-way).to_track_quat("-Z", "Y").to_euler()
        cam.data.angle, cam.data.clip_end, cam.data.clip_start = math.radians(85), 50000, 10
        sc.render.resolution_x, sc.render.resolution_y = 1920, 1080
        half = .13 if km == 2 else .0135
        sc.render.use_border = sc.render.use_crop_to_border = True
        sc.render.border_min_x = sc.render.border_min_y = .5 - half
        sc.render.border_max_x = sc.render.border_max_y = .5 + half
        sc.render.filepath = os.path.join(out, f"far_{km}km.png")
        bpy.ops.render.render(write_still=True)


def take(names, out, views, far=False, exposure=0.0, size=(1600, 900), samples=128, space=True):
    sc = bpy.context.scene
    if space:
        sky(sc)
    graphics(sc, samples)
    cam = bpy.data.objects.new("C", bpy.data.cameras.new("C"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.data.clip_start, cam.data.clip_end = .05, 5000
    sc.render.resolution_x, sc.render.resolution_y = size
    sc.view_settings.exposure = exposure
    for o in sc.objects:
        if o.name.startswith(("Collision", "Trigger")):
            o.hide_render = True
    for p in names:
        if p in views:
            eye, at, lens = views[p]
            cam.location, cam.data.lens = eye, lens
            cam.rotation_euler = (Vector(at) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()
            sc.render.filepath = os.path.join(out, p + ".png")
            bpy.ops.render.render(write_still=True)
            print("PICTURE", p, flush=True)
    if far:
        beside(sc, cam, out)
