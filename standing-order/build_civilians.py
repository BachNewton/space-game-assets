"""Builds the three Stelk civilians: a dock porter who lives at Central Registry, a river-lock keeper and a retired teacher.

Run:  python ../tools/run_blender.py build_civilians.py [--draft] [--who resident,townsperson,elder | --pictures]

Writes civilians/stelk_<who>.glb with skin tones, then renders/60 and 61 with --pictures. Run ../tools/movement.py on each
.glb with civilians/<who>.settings.json in between. Same skeleton, weights, head and studio as build_character.py.
"""
import json
import math
import os
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "civilians")
KIT = open(os.path.join(HERE, "build_character.py"), encoding="utf-8").read().split("# ================================================================ CREW")[0]
WHO = sys.argv[sys.argv.index("--who") + 1].split(",") if "--who" in sys.argv else ["resident", "townsperson", "elder"]
MOVE = json.load(open(os.path.join(HERE, "movement.json")))
SETTINGS = {
    "resident": dict(stride=1.0, cadence=1.05, arm_swing=.95, sway=1.0, gesture="open", gesture_size=.95, energy=1.05, finger_curl=18),
    "townsperson": dict(stride=1.02, cadence=.95, arm_swing=.8, sway=.8, gesture="open", gesture_size=.8, energy=.85, finger_curl=16),
    "elder": dict(stride=.78, cadence=.86, arm_swing=.5, sway=.8, stoop=9, gesture="precise", gesture_size=.7, energy=.55, finger_curl=20, foot_lift=.8),
}
os.makedirs(OUT, exist_ok=True)


def person(shoulder):
    """A fresh scene with the crew's kit, on a skeleton with its own shoulder width."""
    k = {"__file__": os.path.join(HERE, "build_character.py"), "__name__": "kit"}
    assert KIT.count("Vector((.206, .006, 1.440))") == 1
    exec(KIT.replace("Vector((.206, .006, 1.440))", f"Vector(({shoulder}, .006, 1.440))"), k)
    k["material"]("spare", (1, 1, 1))
    return type("Kit", (), {n: staticmethod(v) if callable(v) and not isinstance(v, type) else v for n, v in k.items() if not n.startswith("__")}), k


def ring_band(K, rows, z0, z1, grow, mat, bones, sides=44, power=3.0):
    """A belt or hem band that follows a garment."""
    a, b = K.side_rows(rows, z0), K.side_rows(rows, z1)
    K.stack([(z0, a[1] - .004, a[2] - .004, a[3]), (z0 + .002, a[1] + grow, a[2] + grow, a[3]), (z1 - .002, b[1] + grow, b[2] + grow, b[3]), (z1, b[1] - .004, b[2] - .004, b[3])],
            mat, bones, sides=sides, per=1, power=power, cap=False)


def strip(K, rows, x0, x1, z0, z1, grow, mat, bones, power=3.0, n=16, back=False):
    """Cloth lying on the front (or back) of a garment. x0 and x1 are numbers, or functions of height."""
    f = lambda v, z: v(z) if callable(v) else v
    loops = []
    for i in range(n + 1):
        z = z0 + (z1 - z0) * i / n
        _, rx, ry, yc = K.side_rows(rows, z)
        a, b = f(x0, z), f(x1, z)
        def at(x, g):
            y = (ry + g) * (1 - min(abs(x) / (rx + g), .995) ** power) ** (1 / power)
            return K.Vector((x, yc + (y if back else -y), z))
        xs = [a + (b - a) * j / 5 for j in range(6)]
        loops.append([at(a, -.005), *[at(x, grow) for x in xs], at(b, -.005)])
    K.loops_to_skin(loops, mat, list(bones), cap=False, closed=False)


def drape(K, k, columns, low, thick, mat, bones, back=1.375, only_back=False):
    """Cloth laid over a garment: up the front, over the shoulder and down the back, on the garment's real surface."""
    from mathutils.bvhtree import BVHTree
    k["bm"].faces.ensure_lookup_table()
    tree, C, loops = BVHTree.FromBMesh(k["bm"]), 1.40, []
    path = [] if only_back else [("front", low + (C - low) * i / 14) for i in range(14)] + [("fan", math.pi * i / 20) for i in range(20)]
    path += [("back", C + .088 * only_back - (C + .088 * only_back - back) * i / 4) for i in range(5)]
    for kind, u in path:
        inner, outer = [], []
        for x in columns:
            a = 0 if kind == "front" else math.pi if kind == "back" else u
            d = K.Vector((0, -math.cos(a), math.sin(a)))
            o = K.Vector((x, .008, C if kind == "fan" else u))
            hit = tree.ray_cast(o + d * .6, -d)[0]
            inner.append(hit - d * .003)
            outer.append(hit + d * thick)
        loops.append([inner[0], *outer, inner[-1]])
    K.loops_to_skin(loops, mat, list(bones), cap=True, closed=True)


def lined(K, rings, mat):
    """The underside of a skirt or coat, seen when its wearer sits, in a darker lining."""
    low = set(rings[0])
    for f in {f for v in low for f in v.link_faces}:
        if set(f.verts) == low:
            f.material_index = mat


def legs(K, mat, shoe, wide=1.0, x=.104, tall_boot=False):
    for tag, sx in (("L", 1), ("R", -1)):
        leg = [f"thigh_{tag}", f"shin_{tag}"]
        K.stack([(.075, .056 * wide, .064 * wide, .008), (.10, .055 * wide, .062 * wide, .010), (.24, .055 * wide, .060 * wide, .010), (.40, .060 * wide, .065 * wide, .004), (.52, .062 * wide, .067 * wide, -.002),
                 (.66, .070 * wide, .078 * wide, 0), (.82, .074 * wide, .088 * wide, .002), (.95, .060, .080, .002)], mat, leg, x=sx * x, sides=22, power=2.4)
        K.stack([(0, .050, .128, -.044), (.010, .053, .133, -.044), (.030, .053, .131, -.043), (.055, .050, .112, -.033), (.085, .048, .080, -.010), (.120, .047, .056, .008)],
                shoe, [f"shin_{tag}", f"foot_{tag}"], x=sx * .110, sides=26, per=2, power=2.3)
        if tall_boot:
            w = wide
            K.stack([(.100, .050, .058, .010), (.105, .062 * w, .070 * w, .010), (.235, .063 * w, .069 * w, .010), (.240, .056 * w, .060 * w, .010)], shoe, [f"shin_{tag}"], x=sx * .107, sides=24, per=1, power=2.4)


def sleeves(K, mat, end=.552, wide=1.0, flare=1.0, cuff=None):
    """Sleeves from the shoulder to `end` along the arm; the hand starts under them."""
    full = [(-.030, .028, .026), (-.020, .050, .043), (.004, .060, .051), (.05, .061, .052), (.14, .055, .050), (.24, .050, .047), (.29, .048, .046), (.35, .048, .045), (.46, .044, .041), (.552, .042, .038)]
    for tag, sx in (("L", 1), ("R", -1)):
        o, d = K.Vector((sx * K.SHOULDER.x, K.SHOULDER.y, K.SHOULDER.z)), K.Vector((sx * K.ARM.x, 0, K.ARM.z))
        rows = [(t, a * (wide if t > 0 else 1), b * (wide if t > 0 else 1)) for t, a, b in full if t < end - .03]
        a = K.side_rows(full, end)
        rows.append((end, a[1] * wide * flare, a[2] * wide * flare))
        K.tube(o, d, rows, mat, [f"shoulder_{tag}", f"upper_arm_{tag}", f"forearm_{tag}"], sides=22, power=2.6)
        if cuff is not None:
            g = .0035
            K.tube(o, d, [(end - .040, a[1] * wide * flare * .96, a[2] * wide * flare * .96), (end - .036, a[1] * wide * flare + g, a[2] * wide * flare + g), (end - .002, a[1] * wide * flare + g, a[2] * wide * flare + g), (end + .004, a[1] * wide * flare - .004, a[2] * wide * flare - .004)],
                   cuff, [f"forearm_{tag}"], sides=22, per=1, power=2.6)


def forearms(K, start):
    """Bare forearms below rolled sleeves."""
    for tag, sx in (("L", 1), ("R", -1)):
        o, d = K.Vector((sx * K.SHOULDER.x, K.SHOULDER.y, K.SHOULDER.z)), K.Vector((sx * K.ARM.x, 0, K.ARM.z))
        K.tube(o, d, [(start, .036, .034), (.42, .036, .033), (.50, .030, .026), (.560, .027, .021)], K.SKIN, [f"upper_arm_{tag}", f"forearm_{tag}"], sides=18, per=3, power=2.3)


def collar(K, mat, height=1.536, r=.0):
    K.stack([(1.474, .073 + r, .076 + r, .010), (1.500, .067 + r, .071 + r, .010), (height - .006, .064 + r, .068 + r, .009), (height, .058 + r, .062 + r, .009)], mat, ["chest", "neck"], sides=32, per=2, power=2.4)


def done(K, k, who, skirt, tall, tone, tweaks):
    """Skeleton, head, height, sockets and export."""
    rig, body = K.finish("Stelk" + who.capitalize(), "StelkRig", skirt=skirt)
    head = K.stelk_head(rig, tone, tweaks)
    for me in (body.data, head.data):
        me.transform(K.Matrix.Scale(tall, 4), shape_keys=True)
    rig.data.transform(K.Matrix.Scale(tall, 4))
    K.hand_sockets(rig)
    for o in rig.children:
        if o.type == "EMPTY":
            q = o.matrix_world.to_quaternion()
            o.matrix_world = K.Matrix.Translation(o.matrix_world.translation * tall) @ q.to_matrix().to_4x4()
    rig.animation_data_create()
    K.export_rig(rig, f"civilians/stelk_{who}.glb", 121)
    K.write_tones(f"civilians/stelk_{who}.glb")
    s = MOVE | SETTINGS[who]
    s.pop("seat_height"), s.pop("console_height")
    json.dump(s, open(os.path.join(OUT, who + ".settings.json"), "w"), indent=1)
    print("BUILD", who, "triangles", K.count(rig), "materials", len({m.name for o in (body, head) for m in o.data.materials}), "height", round(max(v.co.z for v in head.data.vertices), 3))


# ================================================================ RESIDENT: dock porter at Central Registry, sturdy, sleeves rolled
def resident():
    K, k = person(.200)
    BLUE, LINEN, CANVAS, SHOE = K.material("Work jacket blue", (.105, .165, .215), 0, .8), K.material("Linen", (.46, .43, .36), 0, .85), K.material("Canvas trousers", (.13, .115, .095), 0, .85), K.material("Work boots", (.055, .042, .034), 0, .6)
    BELT = K.material("Load belt", (.30, .155, .06), 0, .7)
    T = [(.84, .196, .152, .002), (.90, .198, .154, .002), (.96, .192, .148, .002), (1.04, .176, .136, 0), (1.12, .172, .134, 0), (1.24, .180, .140, -.002), (1.36, .192, .142, -.002),
         (1.43, .198, .128, .002), (1.462, .198, .106, .006), (1.482, .178, .086, .008), (1.503, .085, .070, .010)]
    K.stack(T, BLUE, ["skirt"], sides=44, per=3, power=2.6)
    opening = lambda z: .010 + .058 * max(0, (z - 1.24) / .23)            # jacket open at the neck over a linen shirt
    strip(K, T, lambda z: -opening(z), opening, 1.24, 1.478, .0035, LINEN, ["chest"], power=2.6, n=12)
    for s in (-1, 1):                                                      # turned collar edges along the opening
        strip(K, T, lambda z: s * opening(z) - .004, lambda z: s * (opening(z) + .016 + .012 * max(0, (z - 1.34) / .14)), 1.235, 1.480, .0075, BLUE, ["chest"], power=2.6, n=12)
    strip(K, T, -.007, .007, .845, 1.24, .0035, K.EYE, ["skirt"], power=2.6, n=14)
    ring_band(K, T, 1.005, 1.060, .007, BELT, ["hips", "spine"], power=2.6)
    p = K.Vector((0, -.150, 1.032))
    K.block(p, (.050, .012, .044), K.STEEL, ["hips", "spine"], bevel=.004)
    strip(K, T, -.150, -.070, .885, .985, .010, BLUE, ["skirt"], power=2.6, n=4)      # patch pockets
    strip(K, T, .070, .150, .885, .985, .010, BLUE, ["skirt"], power=2.6, n=4)
    collar(K, LINEN, 1.520)
    sleeves(K, BLUE, end=.335, wide=1.08, cuff=LINEN)
    forearms(K, .27)
    for tag, sx in (("L", 1), ("R", -1)):
        K.stelk_hand(K.SKIN, tag, sx, start=.535)
    legs(K, CANVAS, SHOE, wide=1.10, tall_boot=True)
    K.cloth_hip(BLUE, half=.170, r=.106)
    done(K, k, "resident", (.98, .84), .955, "dark", dict(width=.082, height=.111, jaw=1.0, mouth=dict(wide=14.5, smile=.6), eyes=dict(h=.0138, w=.0130), brows=dict(thick=1.4, el=20, tilt=-1),
         hair=dict(front=48, temple=44, thick=.010, bun=.030, bun_el=8), hair_color=(.050, .040, .036)))


# ================================================================ TOWNSPERSON: river-lock keeper in Meridine Court, tall and lean, sun-pale cloth
def townsperson():
    K, k = person(.194)
    SAND, REED, LOOSE, SHOE = K.material("Sand cotton", (.47, .40, .285), 0, .88), K.material("Reed sash", (.085, .200, .150), 0, .85), K.material("Loose trousers", (.235, .215, .175), 0, .88), K.material("Leather shoes", (.12, .065, .035), 0, .7)
    T = [(.60, .206, .160, .006), (.70, .202, .152, .005), (.82, .190, .142, .004), (.94, .172, .130, .002), (1.04, .152, .116, 0), (1.12, .149, .113, 0), (1.24, .162, .118, 0), (1.36, .181, .122, .002),
         (1.43, .191, .116, .004), (1.462, .192, .098, .006), (1.482, .172, .080, .008), (1.503, .085, .070, .010)]
    lined(K, K.stack(T, SAND, ["skirt"], sides=44, per=3, power=2.5), SHOE)
    ring_band(K, T, 1.030, 1.120, .008, REED, ["hips", "spine"], power=2.5)
    strip(K, T, -.095, -.045, .74, 1.035, .010, REED, ["skirt"], power=2.5, n=16)    # the sash end hangs down one side
    strip(K, T, -.012, .012, 1.12, 1.478, .0045, REED, ["spine", "chest"], power=2.5, n=12)
    ring_band(K, T, .612, .640, .004, REED, ["skirt"], power=2.5)                   # woven border at the hem
    K.stack([(1.480, .062, .064, .010), (1.504, .064, .066, .010), (1.520, .064, .067, .010), (1.526, .058, .062, .009)], REED, ["chest", "neck"], sides=32, per=2, power=2.4)
    sleeves(K, SAND, end=.50, wide=1.10, flare=1.16, cuff=REED)
    forearms(K, .40)
    for tag, sx in (("L", 1), ("R", -1)):
        K.stelk_hand(K.SKIN, tag, sx, start=.535)
    legs(K, LOOSE, SHOE, wide=1.05)
    K.cloth_hip(SAND, half=.156, r=.100)
    done(K, k, "townsperson", (.98, .78), 1.030, "light", dict(width=.0735, height=.121, jaw=.90, nose=dict(size=.015), mouth=dict(wide=12, smile=.2), brows=dict(thick=2.2, el=20, tilt=1),
         hair=dict(front=44, temple=40, thick=.014, side=8, nape=-46), hair_color=(.115, .085, .060)))


# ================================================================ ELDER: retired teacher, a little stooped, long wrap and stole
def elder():
    K, k = person(.190)
    WINE, GREY, SHAWL, SHOE = K.material("Wine wool", (.165, .050, .055), 0, .9), K.material("Grey dress", (.26, .265, .255), 0, .88), K.material("Oat stole", (.50, .45, .36), 0, .95), K.material("Soft shoes", (.075, .065, .06), 0, .85)
    T = [(.555, .192, .138, 0), (.60, .196, .144, 0), (.70, .200, .152, .002), (.82, .198, .156, .002), (.94, .190, .148, 0), (1.04, .176, .138, -.002), (1.12, .172, .138, -.004), (1.24, .176, .140, -.004), (1.36, .185, .134, 0),
         (1.43, .189, .118, .004), (1.462, .188, .098, .006), (1.482, .168, .080, .008), (1.503, .085, .070, .010)]
    lined(K, K.stack(T, WINE, ["skirt"], sides=44, per=3, power=2.5), SHOE)
    strip(K, T, lambda z: -.050 - .03 * max(0, (1.0 - z) / .6), lambda z: .050 + .03 * max(0, (1.0 - z) / .6), .560, 1.478, .0045, GREY, ["skirt"], power=2.5, n=30)     # plain dress between the edges of the wrap
    # stole: one long cloth laid round the neck, clear of the arms, both ends hanging down the front
    for s, low in ((-1, .93), (1, .99)):
        drape(K, k, [s * (.052 + .064 * i / 5) for i in range(6)], low, .010, SHAWL, ["skirt"])
        strip(K, T, lambda z: s * .084 - .033, lambda z: s * .084 + .033, low + .020, low + .034, .0125, GREY, ["skirt"], power=2.5, n=2)
    drape(K, k, [-.0515 + .103 * i / 6 for i in range(7)], 0, .010, SHAWL, ["chest"], only_back=True)
    K.stack([(1.470, .076, .064, .012), (1.496, .078, .066, .012), (1.512, .073, .070, .011), (1.524, .066, .069, .011), (1.529, .058, .062, .010)], SHAWL, ["chest", "neck"], sides=32, per=2, power=2.3)
    sleeves(K, WINE, end=.548, wide=1.05, flare=1.06, cuff=GREY)
    for tag, sx in (("L", 1), ("R", -1)):
        K.stelk_hand(K.SKIN, tag, sx)
    legs(K, GREY, SHOE, wide=.98)
    K.cloth_hip(WINE, half=.168, r=.108)
    done(K, k, "elder", (.98, .72), .935, "mid", dict(width=.0765, height=.114, jaw=.92, nose=dict(size=.0150), mouth=dict(wide=12.5, smile=.3), eyes=dict(h=.0118), brows=dict(thick=1.5, el=16.5, tilt=-2),
         hair=dict(front=52, temple=46, thick=.0065, bun=.022, bun_el=-14), hair_color=(.285, .30, .315)))


# ================================================================ PICTURES
def stand(K, scene, path, at, turn, clip, frame, shapes):
    have, acts = set(bpy.data.objects), set(bpy.data.actions)
    bpy.ops.import_scene.gltf(filepath=os.path.join(HERE, path))
    new = [o for o in bpy.data.objects if o not in have]
    rig = next(o for o in new if o.type == "ARMATURE")
    act = next(a for a in bpy.data.actions if a not in acts and a.name.split(".")[0] == clip)
    for t in list(rig.animation_data.nla_tracks):
        rig.animation_data.nla_tracks.remove(t)
    for fc in act.fcurves:
        v = fc.evaluate(frame)
        fc.keyframe_points.clear()
        fc.keyframe_points.insert(1, v)
    rig.animation_data.action, rig.animation_data.action_slot = act, act.slots[0]
    rig.location, rig.rotation_mode, rig.rotation_euler = at, "XYZ", (0, 0, math.radians(turn))
    for o in new:
        o.hide_render = o.name.startswith("Icosphere")
        if o.type == "MESH" and o.data.shape_keys:
            o.data.shape_keys.animation_data.action = None
            for t in o.data.shape_keys.animation_data.nla_tracks:
                t.mute = True
            K.face(o, **shapes)
    return rig


def pictures():
    K, k = person(.206)
    scene = k["scene"]
    K.studio()
    P = lambda who: f"civilians/stelk_{who}.glb"
    stand(K, scene, "stelk_crew.glb", (-1.35, 0, 0), 10, "Idle", 1, {})
    stand(K, scene, P("resident"), (-.45, -.05, 0), 6, "Talk", 40, {"smile": .5})
    stand(K, scene, P("townsperson"), (.45, 0, 0), -4, "Idle", 40, {"smile": .25})
    stand(K, scene, P("elder"), (1.30, -.05, 0), -12, "Idle", 60, {"smile": .4})
    for o in bpy.data.objects:
        if o.type == "LIGHT":
            o.data.energy *= 1.15
            o.location *= 1.35
    K.shoot("60_civilians", (-.03, -9.4, 1.30), (-.03, 0, .93), 78, (1600, 900))
    # the porter at work in the upper launch bay of Central Registry
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    bpy.ops.import_scene.gltf(filepath=os.path.join(HERE, "central_registry.glb"))
    for o in bpy.data.objects:
        if o.name.startswith(("Collision_", "Trigger_", "BayField", "Icosphere")):
            o.hide_render = True
    floor, back = -4.6, .6                     # the bay's floor and back wall in station space
    stand(K, scene, P("resident"), (-5.25, -2.75, floor + .02), 66, "Talk", 40, {"smile": .35, "viseme_E": .5})
    stand(K, scene, "stelk_crew.glb", (-4.05, -2.15, floor + .02), -52, "Idle", 1, {})
    cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
    bpy.context.collection.objects.link(cam)
    scene.camera = cam
    scene.world.node_tree.nodes["Background"].inputs[0].default_value = (.10, .105, .10, 1)
    for loc, e, size, c, aim in (((-2.0, -7.0, floor + 5.5), 420, 2.5, (1, .95, .82), (-4.5, -2, floor + 1)), ((-7.0, -6.0, floor + 4), 160, 2, (.8, .9, 1), (-4.5, -2, floor + 1.2)),
                                 ((3.0, -3.0, floor + 5.5), 380, 3, (1, .93, .78), (1.5, 0, floor + 1)), ((-6.0, .1, floor + 3.9), 120, 1.5, (1, .9, .7), (-5, -2, floor + 1))):
        K.area(loc, e, size, c, aim)
    K.shoot("61_civilians_home", (-1.5, -7.6, floor + 1.75), (-4.85, -2.2, floor + 1.12), 33, (1600, 900))


if "--pictures" in sys.argv:
    pictures()
else:
    for w in WHO:
        globals()[w]()
print("ALL DONE")
