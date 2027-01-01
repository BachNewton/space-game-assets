"""Loaded before every Blender script by run_blender.py. Keeps the glow around bright lights gentle in every picture and film, whatever a script asks for.
Also lets the graphics card remove the noise of a traced picture: Blender leaves that to the processor unless told otherwise."""
import os

import bpy
from bpy.app.handlers import persistent

STRENGTH, SIZE = .1, .3


@persistent
def soften(scene, *_):
    tree = scene.node_tree if scene.use_nodes else None
    for n in tree.nodes if tree else []:
        if n.type == "GLARE":
            for name, most in (("Strength", STRENGTH), ("Size", SIZE)):
                if name in n.inputs and n.inputs[name].default_value > most:
                    n.inputs[name].default_value = most


@persistent
def denoise_on_card(scene, *_):
    if scene.render.engine == "CYCLES" and scene.cycles.device == "GPU":
        scene.cycles.denoising_use_gpu = True


@persistent
def card_or_nothing(scene, *_):
    """On the other computer of ours (farm_run.py sets FARM_CARD): a picture that was meant for the graphics card is never left to the processor unnoticed."""
    if scene.render.engine == "CYCLES" and scene.cycles.device == "GPU":
        p = bpy.context.preferences.addons["cycles"].preferences
        p.get_devices()
        used = [d.name for d in p.devices if d.use and d.type == p.compute_device_type != "NONE" and d.type != "CPU"]
        if not used:
            print("BROKE: no graphics card is switched on for this picture", flush=True)
            os._exit(70)
        print(f"CARD {p.compute_device_type} {', '.join(used)}", flush=True)


if os.environ.get("FARM_CARD"):
    bpy.app.handlers.render_init.append(card_or_nothing)
    bpy.app.handlers.object_bake_pre.append(card_or_nothing)
bpy.app.handlers.render_init.append(soften)
bpy.app.handlers.render_init.append(denoise_on_card)
