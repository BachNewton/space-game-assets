"""Adds the shared movement clips to marowen_crew.glb, tuned in movement.json. Run it after build_character.py.

Run:  python build_movement.py                                                                   clips only, no Blender
      blender --background --factory-startup --python-exit-code 1 --python build_movement.py     clips and renders 29, 30
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "tools")]
FILE = os.path.join(HERE, "marowen_crew.glb")


def move():
    from movement import build
    with open(os.path.join(HERE, "movement.json"), encoding="utf-8") as f:
        build(FILE, FILE, json.load(f))


def pictures():
    from marowen import OPT, bpy, lounge, portrait, reset
    reset()
    bpy.ops.import_scene.gltf(filepath=FILE)
    rig = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    actions = {t.name: (t.strips[0].action, t.strips[0].action_slot) for t in rig.animation_data.nla_tracks}
    for t in rig.animation_data.nla_tracks:
        t.mute = True
    st = lounge()

    def show(name, seconds):
        rig.animation_data.action, rig.animation_data.action_slot = actions[name]
        bpy.context.scene.frame_set(int(round(seconds * 30)))
    show("Walk", .03)
    portrait(st, "29_walk", (3.1, -2.8, 1.25), (0, 0, .875), 70, (900, 1200))
    show("Run", .20)
    portrait(st, "30_run", (3.3, -2.6, 1.25), (0, 0, .875), 68, (900, 1200))
    if "close" in OPT:
        show("Aim", 1.0)                                             # the launcher as a game would hold it: grip on the hand marker
        bpy.context.view_layer.update()
        from kit import bring
        hand = bpy.data.objects["Hand_R"].matrix_world.copy()
        bpy.context.scene.frame_set(1)                              # bring() reads props as they are on this frame
        tool, _ = bring("line_launcher")
        show("Aim", 1.0)
        grip = next(o for o in tool.children_recursive if o.name.startswith("Grip_Main"))
        bpy.context.view_layer.update()
        tool.matrix_world = hand @ grip.matrix_world.inverted() @ tool.matrix_world
        portrait(st, "c29_aim_a", (1.5, -1.5, 1.6), (-.05, -.4, 1.28), 70, (900, 700))
        portrait(st, "c29_aim_b", (-1.6, -1.2, 1.6), (-.05, -.4, 1.28), 70, (900, 700))
        for o in [tool, *tool.children_recursive]:
            o.hide_render = True
        for name, s in (("Idle", 1.0), ("Walk", .03), ("Console", 1.5), ("Sit", 1.5)):
            show(name, s)
            portrait(st, f"c29_{name}", (1.0, -1.9, 1.1), (0, -.1, .85), 60, (900, 700))
        for i, (name, s) in enumerate((("Talk", 2.0), ("Aim", 1.0), ("Console", 1.5), ("Fall", 2.1), ("Sit", 1.5), ("Hit", .25))):
            show(name, s)
            portrait(st, f"c30_{i}_{name}", (2.6, -3.3, 1.3), (0, 0, .8), 60, (900, 1200))


if __name__ == "__main__":
    move()
    if "bpy" in sys.modules or "Blender" in sys.executable:
        pictures()
