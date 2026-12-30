"""Pictures that bring finished files together: the spacewalk beside an airlock, and the crew in motion.

Run through the fleet queue:  run_blender.py render_scenes.py [--draft] [--only 24_eva_spacewalk,...]
Reads the exported .glb files and writes nothing but pictures.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from build_ship import *  # noqa: E402,F403
import ombrey  # noqa: E402

HIDE = ("Collision_", "Trigger_", "Icosphere", "BayField")


def bring(path):
    """Imports a file with its clips muted. Returns every object and {clip: [(object, action, slot)]}."""
    bpy.ops.import_scene.gltf(filepath=os.path.join(HERE, path))
    obs, clips = list(bpy.context.selected_objects), {}
    for t in ombrey.tracks([o for o in obs if o.type == "MESH"]):
        t.mute = True                                # mouths stay still
    for o in obs:
        o.hide_render = o.hide_render or o.name.startswith(HIDE)
        if o.animation_data:
            for tr in o.animation_data.nla_tracks:
                tr.mute = True
                st = tr.strips[0]
                clips.setdefault(tr.name, []).append((o, st.action, st.action_slot))
            o.animation_data.action = None
    return obs, clips


def play(clips, name, frame):
    for o, act, slot in clips[name]:
        o.animation_data.action = act
        o.animation_data.action_slot = slot
    bpy.context.scene.frame_set(frame)
    bpy.context.view_layer.update()


def want(name):
    return name in ONLY if ONLY else not name.startswith("draft")


def spacewalk():
    setup()
    ship, sclips = bring("compound_interest.glb")
    lock = next(o for o in ship if o.name.startswith("Airlock_01") and o.type == "EMPTY")
    room, rclips = bring("airlock_room.glb")
    root = next(o for o in room if o.parent is None and o.type == "EMPTY")
    root.matrix_world = lock.matrix_world
    for o in ship:
        if o.name.startswith("AirlockBlank_01"):
            o.hide_render = True
    play(sclips, "Airlock_01_Open", 60)
    L = lock.matrix_world.copy()                     # -Y outward from the sill
    for at, turn, clip, f in (((-1.9, -2.7, .55), 28, "EVA_Float", 40), ((1.75, -1.5, .1), 300, "EVA_Reach", 40)):
        eva, eclips = bring("ombrey_eva.glb")
        arm = next(o for o in eva if o.type == "ARMATURE")
        play(eclips, clip, f)
        arm.parent = None
        arm.matrix_world = L @ T(*at) @ R(turn, "Z") @ R(9, "X")
    studio(1.0)
    p = L @ Vector((0, 3.6, 2.2))
    lamp("POINT", p, 140, size=.5)
    lamp("AREA", L @ Vector((-4, -9, 5)), 900, color=(1, .93, .84), size=4, toward=L.to_3x3() @ Vector((.35, .85, -.4)))
    aim(L @ Vector((-.7, -7.0, 2.9)), L @ Vector((0, 0, 1.3)), 28)
    shoot("24_eva_spacewalk")


def motion():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.render.fps = 30
    cam = ombrey.studio(DRAFT)
    crew, clips = bring("ombrey_crew.glb")
    seat = []
    if any(want(n) for n in ("30_sit", "draft_console")):
        bpy.ops.mesh.primitive_cylinder_add(radius=.24, depth=.5, location=(0, .02, .25), vertices=8)
        seat = [bpy.context.object]
        seat[0].hide_render = True
    look = {"29_walk": ("Walk", 8, (-2.9, -3.5, 1.4)), "30_run": ("Run", 6, (-3.3, -3.1, 1.4)), "draft_talk": ("Talk", 60, (.9, -4.4, 1.5)), "draft_console": ("Console", 50, (-2.6, -3.7, 1.5)),
            "draft_aim": ("Aim", 30, (-2.6, -3.7, 1.5)), "draft_fall": ("Fall", 60, (-2.6, -3.7, 1.5)), "draft_sit": ("Sit", 48, (-3.2, -3.2, 1.4)), "draft_hit": ("Hit", 8, (-2.6, -3.7, 1.5))}
    gun, gclips = bring("long_guarantor.glb")        # the real rifle, for looking at the grip in Aim
    grip = next(o for o in gun if o.parent is None and o.type == "EMPTY")
    hand = next(o for o in crew if o.type == "EMPTY" and "_R" in o.name)
    for name, (clip, f, loc) in look.items():
        if want(name):
            for o in gun:
                o.hide_render = "aim" not in name or o.name.startswith(HIDE)
            if "aim" in name:
                play(gclips, "Stock_Unfold", 24)
            play(clips, clip, f)
            grip.matrix_world = hand.matrix_world.copy()
            bpy.context.view_layer.update()
            if "aim" in name:
                print("CHECK Aim, rifle leans", round(math.degrees(math.acos(min(hand.matrix_world.col[2].to_3d().normalized().z, 1))), 1), "deg")
            if DRAFT:                                # close view of both hands
                p = sum((o.matrix_world.translation for o in crew if o.type == "EMPTY" and o.name[-2:] in ("_R", "_L")), Vector()) / 2
                ombrey.shoot(cam, os.path.join(HERE, "renders", name + "_hands.png"), p + (Vector(loc) - Vector((0, 0, .95))).normalized() * 1.5, p, 62, (900, 900))
            ombrey.shoot(cam, os.path.join(HERE, "renders", name + ".png"), loc, (0, 0, .95), 70, (900, 1200))


if __name__ == "__main__":
    if want("24_eva_spacewalk"):
        spacewalk()
    if any(want(n) for n in ("29_walk", "30_run", "draft_talk", "draft_console", "draft_aim", "draft_fall", "draft_sit", "draft_hit")):
        motion()
