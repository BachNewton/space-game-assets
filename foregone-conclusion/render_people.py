"""Pictures of the Kesh where they work. Needs the finished .glb and .blend files of this folder.

Run:  python ..\\tools\\run_blender.py render_people.py [held walk home engine medical bed bridge]   optional: --out DIR  --draft

held 20, walk 24, home 61, engine 62, medical 64, bed 65, bridge 12 and 13. Rooms come from their saved .blend, which already
holds the picture lights. Nobody here is part of a room's .glb.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kesh import *  # noqa: E402,F403

ONLY, OUT = options(sys.argv)
JOBS = [a for a in sys.argv[sys.argv.index("--") + 1:] if a in ("held", "walk", "home", "engine", "medical", "bed", "bridge")]


def room(name, clips, frame):
    """Opens a saved room and shows some of its clips at one frame. Returns its objects by name."""
    bpy.ops.wm.open_mainfile(filepath=os.path.join(HERE, name + ".blend"))
    obs = list(bpy.data.objects)
    solo([o for o in obs if o.type == "MESH"], {}, clips, frame)
    return {o.name: o for o in obs}


def shot(name, loc, at, lens, size=(1600, 900)):
    cam = bpy.context.scene.camera
    cam.data.clip_start = .02
    view(cam, OUT, name, loc, at, lens, size)


def item(filename):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(HERE, filename))
    new = {o.name.split(".")[0]: o for o in bpy.data.objects if o not in before}
    for o in new.values():
        if o.name.startswith("Collision"):
            o.hide_render = True
        if o.animation_data:
            o.animation_data.action = None
            for t in o.animation_data.nla_tracks:
                t.mute = True
    return new


def held(rig, tag, M, grip, along, thumb, elbow, curl):
    """Closes a hand on a tool that sits at M in the person's space. along and thumb are directions in the tool's own space."""
    q = M.to_3x3()
    return to_front(rig, tag, M @ Vector(grip), q @ Vector(along), q @ Vector(thumb), elbow, curl)


UPRIGHT = dict(along=(0, -.968, -.25), thumb=(0, -.25, .968))        # a raked pistol grip


def carbine(rig, M=None):
    """Low ready: stock by the right hip, off hand under the fore grip."""
    M = M or T((-.170, -.262, 1.260)) @ R(43, "Z") @ R(14, "X")
    parts = item("last_clause.glb")
    held(rig, "R", M, (0, .012, -.022), elbow=(-.6, .7, -1), curl=CURL["R"], **UPRIGHT)
    held(rig, "L", M, (0, -.345, .014), (-.92, -.39, 0), (.39, -.92, 0), (.9, .2, -1), CURL["L"])
    return parts["LastClause"], M


def blade(rig):
    M = T((-.33, -.40, 1.10)) @ R(12, "Z") @ R(-28, "X")
    parts = item("kept_edge.glb")
    held(rig, "R", M, (0, 0, 0), (0, 0, -1), (0, -1, 0), (-.5, .8, -.6), CURL["R"])
    return parts["KeptEdge"], M


def reader(rig):
    M = T((-.17, -.40, 1.28)) @ R(12, "Z") @ R(24, "X")
    parts = item("fair_reading.glb")
    held(rig, "R", M, (0, .005, -.045), elbow=(-.6, .6, -1), curl=CURL["R"], along=(0, -.98, -.18), thumb=(0, -.18, .98))
    return parts["FairReading"], M


CURL = dict(R=1.0, L=.80)

for WHAT in JOBS:
    if WHAT == "held":
        start()
        cam = studio()
        for name, fn, look_, near in (("20_equipment_held", carbine, 0, (0, -.35, 1.25)), ("20_equipment_held_edge", blade, 8, (-.30, -.35, 1.12)), ("20_equipment_held_reading", reader, 6, (-.16, -.35, 1.30))):
            rig = person("kesh_crew.glb")
            pose_rig(rig, {**stand(1), "head": [(X, 8), (Z, -look_)]})
            top_, M = fn(rig)
            cast = frozen(rig, Matrix())
            top_.matrix_world = M
            if "edge" in name:                                                     # the brace swings up until it lies along the forearm
                next(o for o in top_.children if o.name.startswith("Brace")).rotation_mode = "XYZ"
                next(o for o in top_.children if o.name.startswith("Brace")).rotation_euler = (rad(46), 0, 0)
            bpy.context.view_layer.update()
            view(cam, OUT, name, (-1.5 if "edge" in name else 1.2, -4.45, 1.45), (0, 0, .985), 72)
            if "--near" in sys.argv:
                for k, d in enumerate(((-.8, -.6, .35), (.8, -.7, .1), (.1, -.5, -.9))):
                    view(cam, OUT, f"t_{name[19:] or 'x'}_{k}", Vector(near) + Vector(d), near, 45, (700, 700))
            for o in [*cast, *top_.children_recursive, top_, *rig.children_recursive, rig]:
                bpy.data.objects.remove(o)

    if WHAT == "walk":
        start()
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=os.path.join(HERE, "foregone_conclusion.glb"))
        ship = [o for o in bpy.data.objects if o not in before]
        for o in ship:
            o.hide_render = o.hide_render or o.type == "MESH" and is_helper(o)
            if o.animation_data:
                o.animation_data.action = None
        pose([o for o in ship if o.animation_data], rest_of([o for o in ship if o.animation_data]), ("Airlock_01_Open",), 200)
        door = next(o for o in ship if o.name == "Airlock_01").matrix_world
        rig = person("kesh_eva.glb")
        strike(rig, "EVA_Float", 55)
        pb = rig.pose.bones["sun_shield"]
        r = pb.bone.matrix_local.to_quaternion()
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = r.inverted() @ Quaternion((1, 0, 0), rad(-84)) @ r
        at = door @ Vector((-1.5, -2.6, -.30))
        frozen(rig, T(at) @ R(62, "Z") @ R(-8, "X"))
        starfield()
        camera_and_look()
        suns()
        away = (door.to_3x3() @ Vector((0, -1, 0))).normalized()
        lamp("LockLight", "POINT", 90, (1, .8, .6), door @ Vector((0, .5, 1.9)), shadow_soft_size=.2)
        lamp("Bounce", "AREA", 1500, (.80, .88, 1), at + away * 8 + Vector((0, -7, 3)), Vector((-7, 6, -3)), size=4)
        face = T(at) @ R(62, "Z") @ R(-8, "X")
        lamp("Face", "POINT", .8, (1, .92, .8), face @ Vector((0, -.165, 1.99)), shadow_soft_size=.03)
        shot("24_eva_spacewalk", at + Vector((5.2, -4.6, 2.0)), at + Vector((-.5, .7, 1.05)), 50)

    if WHAT == "home":
        room("ample_provision", ("Bay_01_Door", "Bay_02_Door"), 91)
        for o in bpy.data.objects:                                                 # only the yard itself and its light
            top_ = o
            while top_.parent:
                top_ = top_.parent
            if o.type == "MESH":
                o.hide_render = is_helper(o) or top_.name != "AmpleProvision"
        o = bpy.data.objects["BayRoom_01"].matrix_world
        minder, mate = person("civilians/kesh_resident.glb"), person("kesh_crew.glb")
        strike(minder, "Talk", 40)
        say(minder, viseme_E=.5, smile=.35)
        a, b = o @ T((2.05, 15.2, .02)) @ R(-62, "Z"), o @ T((3.15, 15.3, .02)) @ R(58, "Z")
        to_front(minder, "R", (-.13, -.40, 1.26), (.35, -.9, .1), (.2, .1, 1), (-.8, .4, -1), .35)
        to_front(minder, "L", (.13, -.42, 1.26), (-.35, -.9, .1), (-.2, .1, 1), (.8, .4, -1), .35)
        strike(mate, "Idle", 20)
        say(mate, smile=.3)
        pose_part = mate.pose.bones["head"]
        turn_to(mate, "head", Quaternion((1, 0, 0), rad(14)))
        frozen(minder, a)
        frozen(mate, b)
        bm = bmesh.new()                                                           # the lesson: a cord between two hands
        tmp = MATS[:]
        MATS[:] = [material("Lesson cord", (.45, .31, .045), 0, .85)]
        p = [Vector((-.13 + .26 * i / 12, -.41 - .02 * math.sin(i / 12 * math.pi), 1.265 - .11 * math.sin(i / 12 * math.pi))) for i in range(13)]
        for q, r in zip(p, p[1:]):
            rod(bm, q, r, .0045, 0, 6)
        for q in p[2:11:2]:
            turned(bm, frame(q, X, Z), [(.005, -.011), (.012, -.004), (.012, .005), (.005, .011)], 0, 8)
        finish(bm, "Lesson", None).matrix_world = a
        MATS[:] = tmp
        lamp("Near", "AREA", 260, (1, .80, .60), o @ Vector((1.2, 11.5, 4.2)), (o.to_3x3() @ Vector((1.4, 3.6, -3.0))), size=1.8)
        lamp("Near", "AREA", 110, (.80, .86, 1), o @ Vector((5.0, 12.2, 2.4)), (o.to_3x3() @ Vector((-2.4, 3.0, -1.0))), size=1.8)
        shot("61_civilians_home", o @ Vector((1.35, 11.7, 1.75)), o @ Vector((2.25, 15.2, 1.22)), 27)

    if WHAT == "engine":
        room("foregone_conclusion_engine_room", ("Core_Idle",), 60)
        eng, mate = person("crew/kesh_engineer.glb"), person("kesh_crew.glb")
        strike(eng, "Walk", 9)
        frozen(eng, standing(6.55, -3.2, 5.0, 8))                              # rounds on the port gallery, toward us
        strike(mate, "Idle", 30)
        frozen(mate, standing(6.1, 1.9, 5.0, -78))                             # and one who has stopped to look at the light
        shot("62_engine_room", (6.9, -9.6, 6.9), (-1.2, 1.5, 4.0), 17)

    if WHAT in ("medical", "bed"):
        room("foregone_conclusion_medical_bay", ("Scanner_Sweep",), 30)
        for x, y in ((-1.2, -3.2), (1.8, .4)):                                 # the bay's own lamps are few; this is for the picture
            lamp("Fill", "AREA", 70, (1, .88, .74), (x, y, 2.9), (-.2, -.3, -1), size=1.6)
        hurt, friend, medic = person("kesh_crew.glb"), person("kesh_crew.glb"), person("crew/kesh_medic.glb")
        bed = bpy.data.objects["Bed_01"].matrix_world
        pose_rig(hurt, {**{f"upper_arm_{t}": [(Y, s * 31), (X, -6)] for t, s in S.items()}, **{f"forearm_{t}": [(X, -14), (Z, -s * 6)] for t, s in S.items()}, "head": [(X, 6), (Z, 14)],
                        **{f"foot_{t}": [(X, 14), (Z, s * 9)] for t, s in S.items()}, **{f"fingers_{t}": [(Y, s * 14)] for t, s in S.items()}})
        say(hurt, blink=.35, smile=.25)
        frozen(hurt, bed @ T((0, 0, .172)) @ R(-90, "X") @ T((0, 0, -1.70)))
        seat = bpy.data.objects["Seat_01"].matrix_world
        pose_rig(friend, {**seated(), "chest": [(X, 9)], "head": [(X, 6), (Z, 24)]}, (0, 0, -SEAT_DROP + .04))
        say(friend, smile=.3, viseme_E=.3)
        frozen(friend, T((seat.translation.x, seat.translation.y, 0)) @ seat.to_quaternion().to_matrix().to_4x4() @ R(8, "Z"))
        strike(medic, "Console" if WHAT == "bed" else "Idle", 20)
        if WHAT == "bed":
            frozen(medic, standing(3.35, -4.45, 0, 90))
            shot("65_medical_bed", (-4.15, -1.75, 1.55), (-2.65, -4.4, .85), 24)
        else:
            frozen(medic, standing(1.55, -2.7, 0, -100))
            shot("64_medical_bay", (3.9, 5.4, 2.45), (-1.5, -2.2, .9), 17)

    if WHAT == "bridge":
        room("foregone_conclusion_bridge", ("Shutters_Open",), 100)
        for o in bpy.data.objects:
            if o.type == "MESH" and is_helper(o):
                o.hide_render = True
        who = dict(Stand_01="crew/kesh_first.glb", Stand_02="crew/kesh_second.glb", Stand_03="crew/kesh_engineer.glb", Stand_05="crew/kesh_medic.glb", Seat_01="kesh_crew.glb", Seat_02="kesh_crew.glb")
        for post, file in who.items():
            rig = person(file)
            m = bpy.data.objects[post].matrix_world.copy()
            if post.startswith("Seat"):
                m = T((0, 0, -.50)) @ m
                pose_rig(rig, seated(0, 5), (0, 0, -SEAT_DROP))
                for t, s in S.items():
                    to_front(rig, t, (s * .20, -.50, .84), (-s * .15, -.96, -.1), (-s * .9, -.1, .3), (s * .8, .3, -1), .30)
            elif post in ("Stand_01", "Stand_02"):
                strike(rig, "Idle", 30)
            else:
                strike(rig, "Console", 40)
            frozen(rig, m)
            for o in [*rig.children_recursive, rig]:
                bpy.data.objects.remove(o)
        shot("12_bridge_wide", (4.6, 3.45, 2.35), (-1.2, -2.4, 1.05), 17)
        shot("13_bridge_station", (-3.75, -.55, 1.80), (-1.95, -2.25, 1.0), 24)
