"""Loaded before every Blender script by run_blender.py. Keeps the glow around bright lights gentle in every picture and film, whatever a script asks for.
Also lets the graphics card remove the noise of a traced picture: Blender leaves that to the processor unless told otherwise."""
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


bpy.app.handlers.render_init.append(soften)
bpy.app.handlers.render_init.append(denoise_on_card)
