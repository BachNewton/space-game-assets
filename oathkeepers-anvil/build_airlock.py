"""Builds the furnished crew airlock of Oathkeeper's Anvil and a short stretch of corridor behind it.

Run:  blender --background --factory-startup --python-exit-code 1 --python build_airlock.py
      optional, after `--`: --out DIR, --draft

Writes airlock_interior.glb and renders/28_airlock_inside.png. Needs oathkeepers_anvil.glb and brannoc_eva.glb.
The origin is the middle of the outer door sill, -Y pointing outside: place it on the ship's Airlock_01 or Airlock_02
empty and hide AirlockPlug_01 or _02. The outer door and its clip belong to the ship. airlock_interior_02.glb is the same
room with every name numbered for the second lock. Safe is lit and unsafe is dark in the file: to change over, swap the
materials of Airlock_nn_Light_Safe and Airlock_nn_Light_Unsafe for their lit and unlit versions.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import *  # noqa: E402,F403

ONLY, OUT = options(sys.argv)
scene = start()
root = empty("AirlockInterior", 1)
W, Y0, Y1, H, YE = 1.74, .76, 4.20, 2.48, 9.6                                  # room half width, outer and inner ends, height, end of the corridor
CW = 1.10                                                                      # corridor half width
bm = bmesh.new()
FL, CE = frame((0, 0, 0), Z, Y), frame((0, 0, H), -Z, Y)
WL, WR = frame((W, 0, 0), -X, Z), frame((-W, 0, 0), X, Z)                       # suit wall and bench wall; local X runs along Y (reversed on WR)
u_of = lambda fr, y: (fr.inverted() @ Vector((fr.translation.x, y, 0))).x

# ---- room shell: ribbed walls, plated ceiling, slatted floor over a drain tray
for s in (-1, 1):
    block(bm, (s * W, s * (W + .02)), (Y0, Y1), (0, H), IRON, 0)
    for y in (Y0 + .10, 2.48, Y1 - .10):                                       # bent frames that carry wall into roof
        skin(bm, [[Vector((s * x, y + d, z)) for x, z in ((W, 0), (W - .10, 0), (W - .10, 1.95), (W - .42, H - .07), (0, H - .07), (0, H), (W, H))] for d in (-.09, .09)], SCORCH)
block(bm, (-W, W), (Y0, Y1), (H, H + .015), IRON, 0)
block(bm, (-W, W), (Y0, Y1), (.004, .012), SOOT, 0)
for i in range(17):                                                            # bare steel slats, with brass strips a magnetic boot can hold
    y = Y0 + .12 + i * .2
    block(bm, (-W + .02, W - .02), (y - .075, y + .075), (.01, .045), ASH if i % 4 else BRASS, .008)
block(bm, (-W, -.64), (Y0 - .02, Y0), (0, H), SCORCH, 0)                        # liner round the outer door
block(bm, (.64, W), (Y0 - .02, Y0), (0, H), SCORCH, 0)
block(bm, (-.66, .66), (Y0 - .02, Y0), (2.2, H), SCORCH, 0)
for s in (-1, 1):                                                              # padded kick panels and handholds beside both doors
    for y, n in ((Y0, Y), (Y1, -Y)):
        f = frame((s * 1.12, y, 0), n, Z)
        plate(bm, f, 0, .55, .70, .80, .05, OX, .03, base=0)
        rail(bm, f, 0, 1.45, .75, True)

# ---- suit wall (+X): two racks with hoops, boot clamps and service hoses
SUITS = (1.62, 3.34)
for y in SUITS:
    u = u_of(WL, y)
    plate(bm, WL, u, 1.18, 1.10, 2.10, .05, SCORCH, .04, base=0)
    plate(bm, WL, u, 1.18, .62, 1.70, .08, SOOT, .03, base=0)
    for q in (-.50, .50):
        plate(bm, WL, u + q, 1.18, .08, 2.12, .20, ASH, .02, base=0)
        plate(bm, WL, u + q, 1.18, .03, 1.60, .215, CORE, .004, base=0)
    for q in (-1, 1):                                                          # shoulder arms and boot clamps
        rod(bm, WL @ Vector((u + q * .44, 1.02, .05)), WL @ Vector((u + q * .40, 1.02, .50)), .025, BRASS, 8)
        plate(bm, FL, 0, 0, .001, .001, .001, SOOT)
        block(bm, (W - .72, W - .30), (y + q * .132 - .115, y + q * .132 + .115), (.045, .075), OX, .01)
    for q, mat in ((-.40, OX), (.40, SOOT)):                                    # air and heating hoses from the header
        pts = [WL @ Vector((u + q, 2.22, .10)), WL @ Vector((u + q * 1.05, 1.95, .24)), WL @ Vector((u + q * .85, 1.62, .22)), WL @ Vector((u + q * .55, 1.38, .16))]
        for a, b in zip(pts, pts[1:]):
            rod(bm, a, b, .026, mat, 8)
        turned(bm, frame(pts[-1], pts[-1] - pts[-2], Z), [(.036, -.05), (.036, .02), (.030, .04)], BRASS, 10)
rod(bm, (W - .10, Y0 + .1, 2.26), (W - .10, Y1 - .1, 2.26), .045, BRASS, 12)      # gas header

# ---- bench wall (-X): one bench for two, helmet shelf, tag board, pressure controls
block(bm, (-W, -W + .46), (2.02, 3.92), (.36, .44), OX, .035)
for y in (2.14, 2.97, 3.80):
    skin(bm, [[Vector((x, y + d, z)) for x, z in ((-W, .37), (-W + .38, .37), (-W + .30, .28), (-W, .05))] for d in (-.03, .03)], SCORCH)
for y in (2.42, 3.50):                                                         # seat straps
    plate(bm, WR, u_of(WR, y), .80, .10, .62, .025, BRASS, .008, base=0)
block(bm, (-W, -W + .30), (2.02, 3.92), (1.86, 1.90), ASH, .01)
for y in (2.30, 2.97, 3.64):                                                   # kit bins on the shelf
    block(bm, (-W + .02, -W + .27), (y - .24, y + .24), (1.90, 2.12), SCORCH if y != 2.97 else OX, .025)
    plate(bm, frame((-W + .27, y, 2.01), X, Z), 0, 0, .16, .03, .03, BRASS, .006, base=0)
tag = frame((-W, 2.97, 1.40), X, Z)                                            # twelve pegs, one per hearth: an empty peg means someone is outside
plate(bm, tag, 0, 0, 1.36, .52, .045, SCORCH, .02, base=0)
plate(bm, tag, 0, .215, 1.24, .02, .052, CORE, .004, base=0)
for i in range(12):
    u, v = (i % 6 - 2.5) * .205, .085 - .20 * (i // 6)
    turned(bm, tag @ Matrix.Translation((u, v, .04)), [(.012, 0), (.012, .05), (.018, .052), (.018, .062)], ASH, 8)
    if i not in (4, 9):
        plate(bm, tag, u, v - .055, .085, .105, .066, BRASS, .008, base=.052)
        plate(bm, tag, u, v - .066, .038 + .012 * (i % 3), .010 + .012 * (i % 2), .071, SOOT, .001, base=.06)
pc = frame((-W, 1.36, 1.38), X, Z)                                             # pressure station by the outer door
plate(bm, pc, 0, 0, .74, .92, .10, SCORCH, .04, base=0)
dial = pc @ Matrix.Translation((0, .20, .09))
turned(bm, dial, [(.17, 0), (.17, .03), (.145, .04), (.135, .025)], [IRON, BRASS, BRASS], 28, caps=(IRON, SOOT))
for k in range(9):                                                             # lit arc: vacuum at one end, full air at the other
    r = dial @ Matrix.Rotation(math.radians(210 - 30 * k), 4, "Z")
    plate(bm, r, .108, 0, .040, .012, .034, CORE if k > 5 else BRASS, .001, base=.02)
plate(bm, dial @ Matrix.Rotation(math.radians(-12), 4, "Z"), .045, 0, .12, .014, .040, ASH, .002, base=.03)
for q in (-.2, 0, .2):
    turned(bm, pc @ Matrix.Translation((q, -.08, .09)), [(.036, 0), (.036, .02), (.028, .032)], OX if q else BRASS, 12)
for q in (-.18, .18):                                                          # two long levers: fill and empty, both hands needed
    plate(bm, pc, q, -.30, .10, .24, .12, SOOT, .01, base=.09)
    rod(bm, pc @ Vector((q, -.34, .10)), pc @ Vector((q, -.20, .27)), .016, ASH, 8)
    turned(bm, frame(pc @ Vector((q, -.20, .27)), pc.to_3x3() @ Vector((0, .6, .7)), Y), [(.026, -.01), (.030, .02), (.026, .09)], OX, 10)

# ---- ceiling: lamps, fast-fill vents, central grab rail
for x in (-.95, .95):
    plate(bm, CE, u_of(CE, 0) + x * (1 if (CE.to_3x3() @ X).x > 0 else -1), 2.48, .16, 2.7, .10, SCORCH, .03, base=0)
    plate(bm, CE, u_of(CE, 0) + x * (1 if (CE.to_3x3() @ X).x > 0 else -1), 2.48, .09, 2.5, .115, WINDOW, .01, base=0)
for y in (1.64, 3.30):
    plate(bm, CE, 0, y, .62, .62, .10, IRON, .04, base=0)
    for i in range(5):
        plate(bm, CE, 0, y + (i - 2) * .10, .50, .05, .13, ASH, .01, base=.05)
rod(bm, (0, Y0 + .3, 2.20), (0, Y1 - .3, 2.20), .022, BRASS, 8)
for y in (Y0 + .5, 2.48, Y1 - .5):
    rod(bm, (0, y, 2.20), (0, y, H), .018, BRASS, 8)

# ---- inner bulkhead with door pocket, and the corridor beyond
block(bm, (-W, -.62), (Y1, Y1 + .38), (0, H), SCORCH, 0)
block(bm, (.62, W), (Y1, Y1 + .12), (0, H), SCORCH, 0)
block(bm, (.62, W), (Y1 + .26, Y1 + .38), (0, H), SCORCH, 0)
block(bm, (-.64, .64), (Y1, Y1 + .38), (2.2, H), SCORCH, 0)
block(bm, (-.64, .64), (Y1, Y1 + .38), (0, .045), ASH, .01)
for y, n in ((Y1, -Y), (Y1 + .38, Y)):
    f = frame((0, y, 0), n, Z)
    for u, wd, v, ht in ((-.69, .14, 1.12, 2.30), (.69, .14, 1.12, 2.30), (0, 1.52, 2.30, .16)):
        plate(bm, f, u, v, wd, ht, .05, OX, .02, base=0)
C0 = Y1 + .38
for s in (-1, 1):
    block(bm, (s * CW, s * (CW + .04)), (C0, YE), (0, H), IRON, 0)
    f = frame((s * CW, 0, 0), -s * X, Z)
    for i in range(3):
        y = C0 + .85 + i * 1.62
        plate(bm, f, u_of(f, y), 1.62, 1.34, 1.10, .04, SCORCH if (i + (s > 0)) % 2 else IRON, .03, base=0)
        plate(bm, f, u_of(f, y), .46, 1.34, .74, .06, OX if i == 1 else SCORCH, .04, base=0)
    for i in range(4):
        y = C0 + .06 + i * 1.62
        skin(bm, [[Vector((s * x, y + d, z)) for x, z in ((CW, 0), (CW - .08, 0), (CW - .08, 2.02), (CW - .30, H - .06), (0, H - .06), (0, H), (CW, H))] for d in (-.06, .06)], SCORCH)
    rod(bm, (s * (CW - .10), C0 + .2, 1.0), (s * (CW - .10), YE - .3, 1.0), .022, BRASS, 8)
    for z in (2.16, 2.26):
        rod(bm, (s * (CW - .08), C0, z), (s * (CW - .08), YE, z), .032, BRASS if z < 2.2 else SOOT, 8)
block(bm, (-CW, CW), (C0, YE), (H, H + .015), IRON, 0)
block(bm, (-CW, CW), (C0, YE), (0, .02), SOOT, 0)
for i in range(6):
    y = C0 + .42 + i * .82
    block(bm, (-CW + .03, CW - .03), (y - .38, y + .38), (.012, .045), IRON if i % 2 else SCORCH, .01)
plate(bm, CE, 0, (C0 + YE) / 2, .16, YE - C0 - .5, .07, WINDOW, .01, base=0)
f = frame((0, YE, 0), -Y, Z)                                                   # closed pressure door at the far end
block(bm, (-CW, CW), (YE, YE + .06), (0, H), IRON, 0)
plate(bm, f, 0, 1.14, 1.50, 2.28, .06, OX, .03, base=0)
plate(bm, f, 0, 1.12, 1.24, 2.10, .10, IRON, .04, base=0)
plate(bm, f, 0, 1.62, .34, .34, .13, WINDOW, .02, base=0)
turned(bm, f @ Matrix.Translation((0, .98, .09)), [(.17, 0), (.17, .05), (.12, .05), (.12, .02)], BRASS, 20)
finish(bm, "AirlockRoom", root)

DARK = len(MATS)
MATS.append(material("Status light, unlit", (.035, .006, .006), .1, .35))
safe, unsafe = bmesh.new(), bmesh.new()                                        # safe is a green bar, unsafe a pair of red blocks: shape and colour both tell
for y, n in ((Y0, Y), (Y1, -Y), (Y1 + .38, Y)):
    f = frame((0, y, 2.40), n, Z)
    for b_, q, w in ((safe, 0, .46), (unsafe, -.30, .10), (unsafe, .30, .10)):
        plate(b_, f, q, 0, w, .055, .035, GREEN if b_ is safe else DARK, .008, base=.004)
lights = [finish(safe, "Airlock_01_Light_Safe", root), finish(unsafe, "Airlock_01_Light_Unsafe", root)]
bm = bmesh.new()
m = frame((0, 0, 0), -Y, Z)
plate(bm, m, 0, 0, 1.34, 2.24, .05, IRON, .02, base=-.05)
plate(bm, m, 0, .50, .34, .34, .065, WINDOW, .015, base=0)
plate(bm, m, 0, -.32, .72, .74, .062, OX, .02, base=0)
for q in (-.42, .42):
    plate(bm, m, q, .1, .06, .50, .062, BRASS, .01, base=0)
door = finish(bm, "AirlockInnerDoor", root)
SHUT = Vector((0, Y1 + .19, 1.12))
door.location = SHUT

# ---- two suits on the racks: the real suit, made light and still
before = set(scene.objects)
bpy.ops.import_scene.gltf(filepath=os.path.join(HERE, "brannoc_eva.glb"))
came = [o for o in scene.objects if o not in before]
rig = next(o for o in came if o.type == "ARMATURE")
rig.animation_data_clear()
for pb in rig.pose.bones:
    pb.matrix_basis.identity()
    s_ = 1 if pb.name.endswith("_L") else -1
    if pb.name.startswith("upper_arm"):                                        # arms hang beside the body
        q = pb.bone.matrix_local.to_quaternion()
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = q.inverted() @ Matrix.Rotation(math.radians(s_ * 24), 4, "Y").to_quaternion() @ q
bpy.context.view_layer.update()
dg = bpy.context.evaluated_depsgraph_get()
src = next(o for o in came if o.type == "MESH" and o.name.split(".")[0] == "BrannocEVA")       # the head is a separate mesh and stays out
me = bpy.data.meshes.new_from_object(src.evaluated_get(dg))
me.transform(src.matrix_world)
work = bmesh.new()
work.from_mesh(me)
names = [m_.name.split(".")[0] if m_ else "" for m_ in me.materials]
print("CHECK suit materials", names)
hide = [f for f in work.faces if names[f.material_index] == "Clear visor"]
bmesh.ops.delete(work, geom=hide, context="FACES")                             # nobody inside; the visor opening is backed by a dark liner
remap = {"Suit weave": SCORCH, "Black iron shell": IRON, "Oxblood shell": OX, "Seals and soles": SOOT, "Brass": BRASS, "Suit light": WINDOW}
for f in work.faces:
    f.material_index = remap.get(names[f.material_index], IRON)
geo = bmesh.ops.create_uvsphere(work, u_segments=16, v_segments=10, radius=1, matrix=Matrix.Translation((0, .03, 1.44)) @ Matrix.Diagonal((.180, .195, .185, 1)))
for f in {f for v in geo["verts"] for f in v.link_faces}:
    f.material_index = SOOT
me.materials.clear()                                                           # before the faces are written back: clearing slots resets their colours
for m_ in MATS:
    me.materials.append(m_)
work.to_mesh(me)
work.free()
for o in came:
    bpy.data.objects.remove(o)
suit = bpy.data.objects.new("RackSuit_1", me)
scene.collection.objects.link(suit)
mod = suit.modifiers.new("Lighter", "DECIMATE")
mod.ratio = .48
bpy.context.view_layer.update()
light = bpy.data.meshes.new_from_object(suit.evaluated_get(bpy.context.evaluated_depsgraph_get()))
suit.modifiers.clear()
suit.data = light
light.name = "RackSuit"
for ob, y in ((suit, SUITS[0]), (bpy.data.objects.new("RackSuit_2", light), SUITS[1])):
    if ob is not suit:
        scene.collection.objects.link(ob)
    ob.parent = root
    ob.location, ob.rotation_euler = (W - .56, y, .075), (0, 0, math.radians(-90))      # backs to the wall, facing into the room

for nm, xs, ys, zs in (("Floor", (-W, W), (0, YE), (-.2, .045)), ("Ceiling", (-W, W), (Y0, YE), (H, H + .2)), ("WallSuits", (W - .10, W + .1), (Y0, Y1), (0, H)), ("Racks", (W - 1.0, W - .1), (1.0, 3.95), (0, H)),
                       ("WallBench", (-W - .1, -W + .05), (Y0, Y1), (0, H)), ("Bench", (-W, -W + .46), (2.02, 3.92), (0, .44)), ("InnerL", (-W, -.62), (Y1, C0), (0, H)), ("InnerR", (.62, W), (Y1, C0), (0, H)),
                       ("CorridorL", (-CW - .2, -CW + .1), (C0, YE), (0, H)), ("CorridorR", (CW - .1, CW + .2), (C0, YE), (0, H)), ("CorridorEnd", (-CW, CW), (YE - .1, YE + .2), (0, H))):
    helper_box("Collision_" + nm, xs, ys, zs, root)
helper_box("Collision_InnerDoor", (-.67, .67), (-.06, .06), (-1.12, 1.12), door)
for i, p in enumerate(((-W + .30, 1.12, 1.45), (0, 2.48, 2.20), (-W + .30, Y1 - .3, 1.45))):
    empty(f"Grab_{i + 1:02d}", .2, root, p)
empty("Seat_01", .3, root, (-W + .24, 2.50, .44), (0, 0, math.radians(90)))
empty("Seat_02", .3, root, (-W + .24, 3.42, .44), (0, 0, math.radians(90)))
empty("Interact_Pressure", .2, root, (-W + .75, 1.36, 0), (0, 0, math.radians(-90)))
unwrap([o for o in root.children_recursive if o.type == "MESH"])
OPEN = SHUT + Vector((1.34, 0, 0))                                             # all the way into the wall
key(door, "location", ((1, SHUT), (31, OPEN)))
to_track(door, "Airlock_01_Inner_Open")
door.location = SHUT
clear = [o for o in root.children if o.name in ("AirlockRoom", "RackSuit_1", "RackSuit_2")]
bpy.context.view_layer.update()
person = [helper_box("tmp", (x - .36, x + .36), (y - .36, y + .36), (.06, 1.72), None) for x, y in ((-.55, 1.75), (-.55, 2.75))]
bpy.context.view_layer.update()
print("ROOM CHECK two suited people standing hit", clashes(trees(person), trees(clear)) or "nothing")
for o in person:
    bpy.data.objects.remove(o)
export(root, "airlock_interior.glb")
for o in lights:                                                               # the second lock: same room, own names
    o.name = o.name.replace("_01_", "_02_")
door.animation_data.nla_tracks[0].name = "Airlock_02_Inner_Open"
export(root, "airlock_interior_02.glb")
print("BUILD OK triangles", tri_count(root), "suit", sum(len(p.vertices) - 2 for p in light.polygons))

# ---------------------------------------------------------------- picture, inside the real ship
had = set(scene.objects)
bpy.ops.import_scene.gltf(filepath=os.path.join(HERE, "oathkeepers_anvil.glb"))
ship = [o for o in scene.objects if o not in had]
for o in ship:
    o.hide_render = is_helper(o) or o.name.startswith("AirlockPlug")
    if o.animation_data:
        o.animation_data.action = None
        for t in o.animation_data.nla_tracks:
            t.mute = True
lock = next(o for o in ship if o.name == "Airlock_01")
root.matrix_world = Matrix.Translation(lock.matrix_world.translation) @ Matrix.Rotation(math.radians(90), 4, "Z")
bpy.context.view_layer.update()
walk = [helper_box("tmp", xs, ys, (.10, 2.15), None) for xs, ys in (((-1.5, 1.5), (.95, 4.1)), ((-.6, .6), (4.1, 4.7)), ((-.95, .95), (4.7, 9.4)))]
for o in walk:
    o.matrix_world = root.matrix_world
bpy.context.view_layer.update()
print("PASSAGE CHECK ship parts crossing the room or corridor:", clashes(trees(walk), trees([o for o in ship if o.type == "MESH" and not is_helper(o) and not o.name.startswith("AirlockPlug")])) or "none")
for o in walk:
    bpy.data.objects.remove(o)
starfield()
at = lambda p: root.matrix_world @ Vector(p)
for x in (-.95, .95):
    lamp("Lamp", "AREA", 95, (1, .74, .48), at((x, 2.48, 2.33)), -Z, size=.5)
lamp("Fill", "POINT", 40, (1, .78, .58), at((0, 1.3, 1.9)), shadow_soft_size=.5)
lamp("Corridor", "AREA", 90, (1, .74, .48), at((0, 7.0, 2.38)), -Z, size=.8)
cam = camera_and_look()
cam.data.lens, cam.data.clip_start = 17, .02
for t in door.animation_data.nla_tracks:
    t.mute = True
door.location = OPEN
aim(cam, at((-.35, .92, 1.72)), at((.22, 4.2, .98)))                           # from the outer door: suits, bench, and the way in
shoot(OUT, "28_airlock_inside")
if "--draft" in sys.argv:
    aim(cam, at((.35, 4.05, 1.72)), at((-.55, .9, 1.05)))
    shoot(OUT, "x_airlock_out")
