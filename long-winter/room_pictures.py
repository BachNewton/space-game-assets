"""Pictures of a finished room of the Long Winter, with its own lamps and with people in it.

    python tools/run_blender.py long-winter/room_pictures.py <room.glb> <out folder> <watch|warm> [names of pictures ...] [people] [size=1600x900]

Without names it draws all. people: a human, a Hallin and an Ombrey take their places, to see that skin and cloth keep their color.
"""
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
sys.path[:0] = [HERE, os.path.join(ROOT, "tools")]
import look  # noqa: E402
import room_lamps  # noqa: E402

ARGS = sys.argv[sys.argv.index("--") + 1:]
PATH, OUT, WHAT = ARGS[:3]
F = -13.93
VIEWS = {
    "watch": {"watch_in": ((2.3, -38.3, 1.72), (-.35, -47, 1.25), 21), "watch_desk": ((.15, -44.3, 1.75), (-.55, -47.2, .95), 30), "watch_lamp": ((-1.35, -44.0, 1.55), (-4.3, -45.5, 1.15), 32),
              "watch_back": ((.7, -49.9, 1.7), (-1.3, -38.0, 1.15), 22), "watch_helm": ((1.6, -49.3, 1.65), (-.3, -52.6, 1.15), 24), "watch_hooks": ((-.3, -41.2, 1.6), (-.5, -37.5, 1.1), 26), "watch_log": ((-.72, -45.75, 1.28), (-1.0, -46.75, .86), 32),
              "watch_people": ((1.9, -44.6, 1.6), (-.9, -46.4, 1.15), 32)},
    "warm": {"warm_in": ((0, -18.0, F + 1.72), (.2, -9, F + 1.1), 20), "warm_hearth": ((3.2, -14.9, F + 1.5), (-.3, -10.9, F + .75), 27), "warm_lock": ((4.4, -9.6, F + 1.65), (8.2, -5.7, F + 1.0), 24), "warm_wall": ((1.9, -7.9, F + 1.6), (.6, -3.5, F + 1.05), 23),
             "warm_back": ((-5.9, -4.6, F + 1.75), (1.4, -14.2, F + .9), 20), "warm_bunks": ((-1.2, -14.6, F + 1.6), (-4.6, -17.7, F + .95), 24), "warm_people": ((2.6, -13.9, F + 1.45), (-.9, -10.6, F + .95), 32), "warm_exam": ((3.2, -7.9, F + 1.65), (5.6, -5.6, F + 1.0), 34)}}
PEOPLE = {"watch": (("common-resolve/crew/officer_slate.glb", (.84, -46.05, 0), -8, "sit"), ("long-winter/hallin_crew.glb", (-.84, -46.02, 0), 12, "sit"), ("compound-interest/ombrey_crew.glb", (-1.95, -45.9, 0), 40, "stand")),
          "warm": (("common-resolve/crew/officer_slate.glb", (-1.15, -13.2, F), 155, "sit"), ("long-winter/hallin_crew.glb", (-2.9, -11.0, F), 95, "sit"), ("compound-interest/ombrey_crew.glb", (.9, -8.6, F), 15, "stand"))}


def person(path, at, turn, how):
    """Somebody out of a file, in the first pose of a clip that fits: seat height follows the file."""
    old = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(ROOT, path))
    new = [o for o in bpy.data.objects if o not in old]
    names = sorted({t.name for o in new if o.animation_data for t in o.animation_data.nla_tracks})
    words = ("Sit_Idle", "Sit_Relaxed", "Sit_Work", "Sit") if how == "sit" else ("Idle", "Stand_Idle", "Talk")
    pick = next((n for w in words for n in names if n.split(".")[0] == w), None) or next((n for w in words for n in names if w in n), None)
    print("PERSON", os.path.basename(path), pick, len(names), flush=True)
    for o in new:
        if o.animation_data:
            o.animation_data.action = None
            for t in o.animation_data.nla_tracks:
                t.mute = t.name != pick
        if o.name.startswith(("Collision", "Icosphere", "Trigger")):
            o.hide_render = True
        if not o.parent:
            o.matrix_world = Matrix.Translation(at) @ Matrix.Rotation(math.radians(turn), 4, "Z") @ o.matrix_world


bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=PATH)
sc = bpy.context.scene
sc.frame_set(1)
for o in list(bpy.data.objects):
    if o.animation_data:
        for t in o.animation_data.nla_tracks:
            t.mute = True
    if o.name.startswith("Icosphere"):
        o.hide_render = True
lights = [o for o in bpy.data.objects if o.type == "LIGHT"]
room_lamps.setting(lights, next((a.split("=")[1] for a in ARGS if a.startswith("light=")), "normal"))
room_lamps.as_area(lights)
room_lamps.glow_for_the_eye()
if "people" in ARGS:
    for p in PEOPLE[WHAT]:
        person(*p)
bpy.context.view_layer.update()
names = [a for a in ARGS[3:] if a in VIEWS[WHAT]] or [k for k in VIEWS[WHAT] if "people" not in k]
size = next((tuple(int(x) for x in a[5:].split("x")) for a in ARGS if a.startswith("size=")), (1600, 900))
look.take(names, OUT, VIEWS[WHAT], exposure=float(next((a[9:] for a in ARGS if a.startswith("exposure=")), 0)), size=size, samples=160)
