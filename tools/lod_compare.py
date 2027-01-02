"""The part of lod.py that draws: a full model and its lighter versions, in the same light, at the size where each version takes over.

    python tools/run_blender.py tools/lod_compare.py <jobs.json>
"""
import json
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Euler, Vector

ARGS = json.load(open(sys.argv[sys.argv.index("--") + 1]))


def stage():
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE_NEXT"
    sc.eevee.taa_render_samples = 16
    sc.render.film_transparent = True
    sc.view_settings.view_transform = "Standard"
    sc.render.image_settings.file_format, sc.render.image_settings.color_mode = "PNG", "RGBA"
    w = sc.world = bpy.data.worlds.new("w")
    w.use_nodes = True
    t = w.node_tree
    at, sep, ramp = t.nodes.new("ShaderNodeTexCoord"), t.nodes.new("ShaderNodeSeparateXYZ"), t.nodes.new("ShaderNodeValToRGB")
    t.links.new(at.outputs["Generated"], sep.inputs[0])
    half = t.nodes.new("ShaderNodeMath")
    half.operation = "MULTIPLY_ADD"
    half.inputs[1].default_value = half.inputs[2].default_value = .5
    t.links.new(sep.outputs[2], half.inputs[0])
    t.links.new(half.outputs[0], ramp.inputs[0])
    e = ramp.color_ramp.elements
    e[0].color, e[1].color = (.10, .11, .14, 1), (.55, .60, .70, 1)
    t.links.new(ramp.outputs[0], t.nodes["Background"].inputs[0])
    suns = []
    for power, turn in ((3.2, (50, 0, 35)), (.7, (110, 0, 200))):
        d = bpy.data.lights.new("s", "SUN")
        d.energy, d.angle = power, .05
        d.use_shadow = True
        o = bpy.data.objects.new("s", d)
        o.rotation_euler = Euler([math.radians(x) for x in turn])
        sc.collection.objects.link(o)
        suns.append(o)
    cam = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
    cam.data.type = "ORTHO"
    sc.collection.objects.link(cam)
    sc.camera = cam
    return sc, cam, suns, t.nodes["Background"]


def bring(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    for o in new:
        o.hide_render = o.type in ("LIGHT", "CAMERA") or o.name.startswith("Icosphere")
    return [o for o in new if not o.hide_render]


def light_in(path):
    """All the light in a picture."""
    im = bpy.data.images.load(path)
    a = np.empty(im.size[0] * im.size[1] * 4, np.float32)
    im.pixels.foreach_get(a)
    bpy.data.images.remove(im)
    a = a.reshape(-1, 4)
    c = np.where(a[:, :3] <= .04045, a[:, :3] / 12.92, ((a[:, :3] + .055) / 1.055) ** 2.4)
    return float((c @ (.2126, .7152, .0722) * a[:, 3]).sum())


FAINT = 2 ** -9                                                        # lights are measured this much fainter and exposed that much longer: EEVEE holds back bright samples, and would lose most of a lamp smaller than a pixel


def stronger(objects, by):
    for m in {s.material for o in objects for s in o.material_slots if s.material}:
        for n in m.node_tree.nodes if m.use_nodes else ():
            if n.type == "BSDF_PRINCIPLED":
                n.inputs["Emission Strength"].default_value *= by


for job in ARGS:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    try:
        sc, cam, suns, sky = stage()
        things = {n[:-4]: bring(os.path.join(job["folder"], n)) for n in sorted(os.listdir(job["folder"])) if n.endswith(".glb")}

        def show(which):
            for n, obs in things.items():
                for o in obs:
                    o.hide_render = n != which

        def shoot(which, name, view, pixels):
            show(which)
            around, up = (math.radians(x) for x in view)
            x, y, z = job["middle"]
            at, far = Vector((x, -z, y)), job["across"] * 2
            cam.location = at + Vector((math.sin(around) * math.cos(up), -math.cos(around) * math.cos(up), math.sin(up))) * far
            cam.rotation_euler = (at - cam.location).to_track_quat("-Z", "Y").to_euler()
            wide = job["across"] * 1.05
            cam.data.ortho_scale, cam.data.clip_start, cam.data.clip_end = wide, far * .2, far * 2
            sc.render.resolution_x = sc.render.resolution_y = max(8, round(wide / job["size"] * pixels))
            sc.render.filepath = os.path.join(job["folder"], name + ".png")
            bpy.ops.render.render(write_still=True)
        for glow in ((True, False) if job["light"] > 0 else (False,)):
            sky.inputs[1].default_value = 0 if glow else 1
            if job["light"] > 0:
                stronger([o for obs in things.values() for o in obs], FAINT if glow else 1 / FAINT)
            for s in suns:
                s.hide_render = glow
            sc.view_settings.exposure = -math.log2(max(job["light"], 1) * FAINT) if glow else 0
            for k in job["levels"]:
                for v, view in enumerate(job["views"]):
                    for who in ("full", "light"):
                        shoot(("full_idle" if k == 3 and "full_idle" in things else "full") if who == "full" else f"light{k}", f"{k}_{v}_{who}" + ("_glow" if glow else ""), view, job["pixels"][str(k)])
            if glow and job.get("mend"):                               # the lit windows are set as bright as the full model's; lod.py writes it into the file
                by = {}
                for k, turn in ((k, turn) for k in job["levels"] for turn in range(5)):        # light that falls on other surfaces doesn't follow in step, so it takes several turns when it is far off
                    a, b = (sum(light_in(os.path.join(job["folder"], f"{k}_{v}_{who}_glow.png")) for v in range(len(job["views"]))) for who in ("full", "light"))
                    if a > 1e-4 * len(job["views"]) and .3 < b / a and abs(b / a - 1) > (.1 if turn else .01):
                        by[k] = by.get(k, 1) * a / b
                        for n in (f"light{k}", f"light{k}_moved"):
                            stronger(things.get(n, []), a / b)
                        for v, view in enumerate(job["views"]):
                            shoot(f"light{k}", f"{k}_{v}_light_glow", view, job["pixels"][str(k)])
                json.dump(by, open(os.path.join(job["folder"], "by.json"), "w"))
            if job["moved"] and not glow:
                for who in ("full", "light"):
                    shoot("full_moved" if who == "full" else "light1_moved", f"1_{len(job['views'])}_{who}", job["views"][0], job["pixels"]["1"])
        if job.get("hair"):              # last, because it spoils the materials: hair white, all else black
            sky.inputs[1].default_value = sc.view_settings.exposure = 0
            for s in suns:
                s.hide_render = True
            for m in bpy.data.materials:
                for n in m.node_tree.nodes if m.use_nodes else ():
                    if n.type == "BSDF_PRINCIPLED":
                        for x in ("Base Color", "Emission Color", "Emission Strength"):
                            for link in list(n.inputs[x].links):
                                m.node_tree.links.remove(link)
                        n.inputs["Base Color"].default_value = (0, 0, 0, 1)
                        n.inputs["Emission Color"].default_value = (1, 1, 1, 1)
                        n.inputs["Emission Strength"].default_value = float(m.name.split(".")[0] in job["hair"])
            for k in job["levels"]:
                for v, view in enumerate(job["views"]) if k < 3 else ():
                    shoot("full", f"{k}_{v}_full_hair", view, job["pixels"][str(k)])
    except Exception:
        import traceback
        print("LOD FAILED to compare", job["folder"])
        traceback.print_exc()
