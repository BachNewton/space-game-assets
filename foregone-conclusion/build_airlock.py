"""Builds the furnished crew airlock of the Foregone Conclusion and a short stretch of corridor behind it.

Run:  python ..\\tools\\run_blender.py build_airlock.py   optional: --only 28_airlock_inside (or none)  --out DIR  --draft
Writes airlock_interior.glb and airlock_interior_02.glb (the same room, numbered for the second lock). The origin is the
middle of the outer door sill, -Y pointing outside: place it on the ship's Airlock_01 or Airlock_02 empty and hide
AirlockPlug_01 or _02. The outer door and its clip belong to the ship. Safe is lit and unsafe is dark in the file: to
change over, swap the materials of Airlock_nn_Light_Safe and Airlock_nn_Light_Unsafe. Suits stand on Rack_01 to Rack_04.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from hull import *  # noqa: E402,F403

ONLY, OUT = options(sys.argv)
scene = start()
root = empty("AirlockInterior", 1)
W, Y0, Y1, H, YE, CW = 1.86, .76, 4.6, 2.50, 9.3, 1.10                         # half width, outer and inner ends, height, end of corridor, its half width
CORD = len(MATS)
MATS.append(material("Knotted cord", (.42, .30, .05), 0, .85))
DARK = len(MATS)
MATS.append(material("Status light, unlit", (.035, .006, .006), .1, .35))
FL, CE = frame((0, 0, 0), Z, Y), frame((0, 0, H), -Z, Y)
WALL = {s: frame((s * W, 0, 0), -s * X, Z) for s in (1, -1)}
u_ = lambda fr, y: (fr.inverted() @ Vector((fr.translation.x, y, 0))).x
bm = bmesh.new()
for s in (-1, 1):
    block(bm, (s * W, s * (W + .02)), (Y0, Y1), (0, H), GRAPH, 0)
    for y in (Y0 + .10, 2.0, 3.36, Y1 - .10):                                  # the bent frame, as everywhere aboard
        skin(bm, [[Vector((s * x, y + d, z)) for x, z in ((W, 0), (W - .10, 0), (W - .10, 1.85), (W - .55, H - .08), (0, H - .08), (0, H), (W, H))] for d in (-.07, .07)], SLATE)
block(bm, (-W, W), (Y0, Y1), (H, H + .015), GRAPH, 0)
block(bm, (-W, W), (Y0, Y1), (.002, .012), SOOT, 0)
for i in range(18):                                                            # steel bars boots can hold
    y = Y0 + .14 + i * .213
    block(bm, (-W + .02, W - .02), (y - .07, y + .07), (.01, .045), STEEL if i % 3 else SLATE, .008)
block(bm, (-W, -.64), (Y0 - .02, Y0), (0, H), SLATE, 0)
block(bm, (.64, W), (Y0 - .02, Y0), (0, H), SLATE, 0)
block(bm, (-.66, .66), (Y0 - .02, Y0), (2.2, H), SLATE, 0)
RACK_IN = .50                                                                  # a suit stands this far from the wall: its thrusters just clear the plate
RACKS = [(s, y) for s in (1, -1) for y in (1.72, 3.02)]                        # four standing frames: arms, a back plate, boot clamps, two hoses
for s, y in RACKS:
    f = WALL[s]
    u = u_(f, y)
    plate(bm, f, u, 1.12, .98, 2.0, .05, GRAPH, .04, base=0)
    plate(bm, f, u, 1.20, .40, 1.45, .10, VIOLET, .04, base=0)
    for q in (-1, 1):
        plate(bm, f, u + q * .45, 1.12, .07, 2.05, .15, STEEL, .02, base=0)
        rod(bm, f @ Vector((u + q * .27, 1.46, .06)), f @ Vector((u + q * .22, 1.44, .30)), .020, STEEL, 8)        # arms that hold the pack by its sides
        block(bm, (s * (W - .31), s * (W - .20)), (y + q * .20 - .018, y + q * .20 + .018), (1.38, 1.50), PALE, .008)
        block(bm, (s * (W - .74), s * (W - .34)), (y + q * .125 - .09, y + q * .125 + .09), (.045, .08), VIOLET, .01)
        pts = [f @ Vector((u + q * .36, 2.12, .08)), f @ Vector((u + q * .40, 1.98, .10)), f @ Vector((u + q * .40, 1.36, .10)), f @ Vector((u + q * .27, 1.28, .20)), f @ Vector((u + q * .20, 1.28, .22))]
        for a, b in zip(pts, pts[1:]):
            rod(bm, a, b, .022, SOOT if q > 0 else VIOLET, 8)
        turned(bm, frame(pts[-1], pts[-1] - pts[-2], X), [(.032, -.05), (.032, .02), (.024, .04)], PALE, 10)
    plate(bm, f, u, 2.18, .5, .10, .12, SLATE, .02, base=0)
    for i in range(12):                                                        # which of the twelve this frame belongs to
        plate(bm, f, u + (i - 5.5) * .036, 2.18, .016, .06, .13, PALE if i != (3 if s > 0 else 8) + (y > 2.5) else CORE, .002, base=.1)
for s in (-1, 1):
    rod(bm, (s * (W - .08), Y0 + .1, 2.28), (s * (W - .08), Y1 - .1, 2.28), .04, STEEL, 12)
    for y, n in ((Y0, Y), (Y1, -Y)):
        rail(bm, frame((s * .98, y, 0), n, Z), 0, 1.30, .85, True)
pc = frame((-1.42, Y1, 1.40), -Y, Z)                                           # pressure station by the inner door: big keys for gloved hands
plate(bm, pc, 0, 0, .56, .86, .08, SLATE, .03, base=0)
dial = pc @ Matrix.Translation((0, .22, .08))
turned(bm, dial, [(.15, 0), (.15, .03), (.128, .04), (.12, .025)], [GRAPH, PALE, PALE], 28, caps=(GRAPH, SOOT))
for k in range(9):
    plate(bm, dial @ Matrix.Rotation(math.radians(210 - 30 * k), 4, "Z"), .095, 0, .036, .011, .034, CORE if k > 2 else STEEL, .001, base=.02)
plate(bm, dial @ Matrix.Rotation(math.radians(20), 4, "Z"), .04, 0, .10, .012, .040, PALE, .002, base=.03)
for i in range(3):
    plate(bm, pc, (i - 1) * .16, -.06, .12, .10, .115, (VIOLET, STEEL, VIOLET)[i], .015, base=.07)
for q in (-.13, .13):
    plate(bm, pc, q, -.28, .10, .22, .10, SOOT, .01, base=.07)
    rod(bm, pc @ Vector((q, -.32, .09)), pc @ Vector((q, -.20, .22)), .015, STEEL, 8)
    turned(bm, frame(pc @ Vector((q, -.20, .22)), pc.to_3x3() @ Vector((0, .6, .7)), X), [(.026, -.01), (.030, .02), (.026, .08)], PALE, 10)
tag = frame((1.42, Y1, 1.45), -Y, Z)                                           # the count board: twelve lights go out as twelve go out, and come back on one by one
plate(bm, tag, 0, 0, .56, .62, .05, SLATE, .02, base=0)
for i in range(12):
    plate(bm, tag, (i % 3 - 1) * .15, .20 - .13 * (i // 3), .11, .08, .07, CORE if i not in (5, 10) else SOOT, .012, base=.04)
p = [tag @ Vector((-.24 + i * .06, -.36 - .06 * math.sin(i / 8 * math.pi), .03)) for i in range(9)]      # and a cord somebody tied beneath it
for a, b in zip(p, p[1:]):
    rod(bm, a, b, .008, CORD, 6)
for q in p[1:-1]:
    turned(bm, frame(q, X, Z), [(.010, -.016), (.020, -.006), (.020, .010), (.008, .018)], CORD, 8)
for x in (-1.0, 1.0):                                                          # lamps, vents, and a rail down the middle
    plate(bm, CE, x, 2.68, .16, 3.1, .10, SLATE, .03, base=0)
    plate(bm, CE, x, 2.68, .09, 2.9, .115, WINDOW, .01, base=0)
for y in (1.4, 3.9):
    plate(bm, CE, 0, y, .6, .6, .09, GRAPH, .04, base=0)
    for i in range(5):
        plate(bm, CE, 0, y + (i - 2) * .10, .48, .05, .12, STEEL, .01, base=.05)
rod(bm, (0, Y0 + .3, 2.22), (0, Y1 - .3, 2.22), .022, PALE, 8)
for y in (Y0 + .5, 2.68, Y1 - .5):
    rod(bm, (0, y, 2.22), (0, y, H), .018, STEEL, 8)
# inner bulkhead with its door pocket, and the corridor
for a, b, y0, y1 in ((-W, -.62, 0, .38), (.62, W, 0, .12), (.62, W, .26, .38)):
    block(bm, (a, b), (Y1 + y0, Y1 + y1), (0, H), SLATE, 0)
block(bm, (-.64, .64), (Y1, Y1 + .38), (2.2, H), SLATE, 0)
block(bm, (-.64, .64), (Y1, Y1 + .38), (0, .045), STEEL, .01)
C0 = Y1 + .38
for y, n in ((Y1, -Y), (C0, Y)):
    f = frame((0, y, 0), n, Z)
    for u, wd, v, ht in ((-.69, .14, 1.12, 2.30), (.69, .14, 1.12, 2.30), (0, 1.52, 2.26, .12)):
        plate(bm, f, u, v, wd, ht, .05, INDIGO, .02, base=0)
for s in (-1, 1):
    block(bm, (s * CW, s * (CW + .04)), (C0, YE), (0, H), GRAPH, 0)
    f = frame((s * CW, 0, 0), -s * X, Z)
    for i in range(3):
        y = C0 + .75 + i * 1.44
        plate(bm, f, u_(f, y), 1.62, 1.22, 1.0, .04, SLATE if (i + (s > 0)) % 2 else GRAPH, .03, base=0)
        plate(bm, f, u_(f, y), .46, 1.22, .74, .05, INDIGO if i == 1 else SLATE, .03, base=0)
    for i in range(4):
        y = C0 + .06 + i * 1.40
        skin(bm, [[Vector((s * x, y + d, z)) for x, z in ((CW, 0), (CW - .08, 0), (CW - .08, 1.95), (CW - .36, H - .06), (0, H - .06), (0, H), (CW, H))] for d in (-.06, .06)], SLATE)
    rod(bm, (s * (CW - .10), C0 + .2, 1.0), (s * (CW - .10), YE - .3, 1.0), .022, PALE, 8)
    for z, mt in ((2.10, VIOLET), (2.20, STEEL)):
        rod(bm, (s * (CW - .08), C0, z), (s * (CW - .08), YE, z), .030, mt, 8)
block(bm, (-CW, CW), (C0, YE), (H, H + .015), GRAPH, 0)
block(bm, (-CW, CW), (C0, YE), (0, .02), SOOT, 0)
for i in range(5):
    y = C0 + .46 + i * .86
    block(bm, (-CW + .03, CW - .03), (y - .41, y + .41), (.012, .045), GRAPH if i % 2 else SLATE, .01)
plate(bm, CE, 0, (C0 + YE) / 2, .16, YE - C0 - .5, .07, WINDOW, .01, base=0)
f = frame((0, YE, 0), -Y, Z)                                                   # closed pressure door at the far end
block(bm, (-CW, CW), (YE, YE + .06), (0, H), GRAPH, 0)
plate(bm, f, 0, 1.14, 1.50, 2.28, .06, SLATE, .03, base=0)
plate(bm, f, 0, 1.12, 1.24, 2.10, .10, INDIGO, .04, base=0)
plate(bm, f, 0, 1.62, .34, .34, .13, WINDOW, .02, base=0)
finish(bm, "AirlockRoom", root)

import kesh  # noqa: E402
rig = kesh.person("kesh_eva.glb")                                              # four empty suits, shields down, arms at their sides
kesh.pose_rig(rig, {"upper_arm_L": [(Y, 33)], "upper_arm_R": [(Y, -33)], "forearm_L": [(X, -10)], "forearm_R": [(X, -10)], "fingers_L": [(Y, 16)], "fingers_R": [(Y, -16)]})
suit = kesh.frozen(rig, Matrix(), lambda o: "Head" not in o.name)[0]
for o in [rig, *rig.children_recursive]:
    bpy.data.objects.remove(o)
CLOTH = len(MATS)
MATS.append(material("Suit cloth", (.155, .150, .205), 0, .80))
SHADE = len(MATS)
MATS.append(material("Sun shield", (.13, .17, .025), .9, .18))
TRIM = len(MATS)
MATS.append(material("Count mark", (.42, .66, .035), 0, .55))
SWAP = {"Suit cloth": CLOTH, "Joint bellows": GRAPH, "Lacquered shell": SHELL, "Dark rubber": SOOT, "Sun shield": SHADE, "Count mark": TRIM, "Suit lamp": SOOT, "Clear visor": None}
bm = bmesh.new()
bm.from_mesh(suit.data)
slot = [SWAP[m.name.split(".")[0]] for m in suit.data.materials]
bmesh.ops.delete(bm, geom=[f for f in bm.faces if slot[f.material_index] is None], context="FACES")
for f in bm.faces:
    f.material_index = slot[f.material_index]
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=.0004)
me = bpy.data.meshes.new("tmp")
bm.to_mesh(me)
bm.free()
suit.data = me
dec = suit.modifiers.new("Fewer", "DECIMATE")
dec.ratio = 7000 / sum(len(p.vertices) - 2 for p in me.polygons)
bm = bmesh.new()
bpy.context.view_layer.update()
bm.from_mesh(suit.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh())
bpy.data.objects.remove(suit)
while bm.loops.layers.uv:
    bm.loops.layers.uv.remove(bm.loops.layers.uv[0])
suits = [finish(bm, "RackedSuit_01", root)]
suits[0].data.set_sharp_from_angle(angle=math.radians(50))
for i in range(1, 4):
    suits.append(bpy.data.objects.new(f"RackedSuit_{i + 1:02d}", suits[0].data))
    scene.collection.objects.link(suits[-1])
    suits[-1].parent = root
for o, (s, y) in zip(suits, RACKS):
    o.location, o.rotation_euler = (s * (W - RACK_IN), y, .08), (0, 0, math.radians(-90 if s > 0 else 90))
safe, unsafe = bmesh.new(), bmesh.new()                                        # safe is one bar, unsafe a pair of blocks: shape and colour both tell
for y, n in ((Y0, Y), (Y1, -Y), (C0, Y)):
    f = frame((0, y, 2.37), n, Z)
    for b_, q, w in ((safe, 0, .46), (unsafe, -.32, .11), (unsafe, .32, .11)):
        plate(b_, f, q, 0, w, .055, .035, GREEN if b_ is safe else DARK, .008, base=.004)
finish(safe, "Airlock_01_Light_Safe", root)
finish(unsafe, "Airlock_01_Light_Unsafe", root)
bm = bmesh.new()
m = frame((0, 0, 0), -Y, Z)
plate(bm, m, 0, 0, 1.34, 2.24, .05, GRAPH, .02, base=-.05)
plate(bm, m, 0, .50, .34, .34, .065, WINDOW, .015, base=0)
plate(bm, m, 0, -.32, .74, .74, .062, INDIGO, .02, base=0)
for q in (-.48, .48):
    plate(bm, m, q, .1, .05, .50, .075, PALE, .01, base=0)
door = finish(bm, "AirlockInnerDoor", root)
SHUT = Vector((0, Y1 + .19, 1.12))
door.location = SHUT
B = helper_box
B("Collision_Floor", (-W, W), (Y0, YE), (-.1, .045), root)
B("Collision_Ceiling", (-W, W), (Y0, YE), (H, H + .1), root)
for s, n in ((1, "L"), (-1, "R")):
    B("Collision_Wall" + n, (s * (W - .08), s * (W + .1)), (Y0, Y1), (0, H), root)
    B("Collision_Inner" + n, (s * .62, s * W), (Y1, C0), (0, H), root)
    B("Collision_Outer" + n, (s * .64, s * W), (Y0 - .1, Y0), (0, H), root)
    B("Collision_Hall" + n, (s * (CW - .06), s * (CW + .1)), (C0, YE), (0, H), root)
B("Collision_InnerTop", (-.64, .64), (Y1, C0), (2.2, H), root)
B("Collision_End", (-CW, CW), (YE, YE + .1), (0, H), root)
B("Collision_InnerDoor", (-.66, .66), (-.05, .05), (-1.12, 1.12), door)
for i, (s, y) in enumerate(RACKS):
    empty(f"Rack_{i + 1:02d}", .3, root, (s * (W - RACK_IN), y, .08), (0, 0, math.radians(-90 if s > 0 else 90)))
empty("Interact_01", .3, root, (-1.42, Y1 - .65, .045), (0, 0, math.pi))
unwrap([o for o in root.children_recursive if o.type == "MESH"])
key(door, "location", [(1, SHUT), (30, SHUT + X * 1.27)])
to_track(door, "Airlock_01_Inner_Open")
bpy.context.view_layer.update()
print("AIRLOCK TRIS", tri_count(root))
still = trees([o for o in root.children if o.type == "MESH" and o is not door and not is_helper(o)])
for lab, y0, y1 in (("straight through both doors", Y0 - .2, YE - .3),):
    t = helper_box("tmp", (-.42, .42), (y0, y1), (.06, 2.14), None)
    bpy.context.view_layer.update()
    print("PERSON BOX", lab, clashes(trees([t]), still) or "clear")
    bpy.data.objects.remove(t)
export(root, "airlock_interior.glb")
second = [(o, o.name) for o in root.children if "_01_" in o.name]
for o, n in second:
    o.name = n.replace("_01_", "_02_")
door.animation_data.nla_tracks[0].name = "Airlock_02_Inner_Open"
export(root, "airlock_interior_02.glb")
walls_ = trees([o for o in root.children if o.name == "AirlockRoom"])
print("SUIT TOUCHES", [(n, len(t.overlap(walls_[0][1]))) for n, t in trees(suits)], "suit tris", sum(len(p.vertices) - 2 for p in suits[0].data.polygons))
starfield()
cam = camera_and_look()
cam.data.clip_start = .02
scene.eevee.shadow_resolution_scale = .4
for y in (1.6, 3.6):
    for x in (-1, 1):
        lamp("L", "AREA", 60, (1, .8, .6), (x, y, H - .14), -Z, size=.8)
for y in (6.0, 8.2):
    lamp("L", "AREA", 45, (1, .8, .6), (0, y, H - .1), -Z, size=.8)
lamp("Fill", "POINT", 50, (.86, .88, 1), (0, 1.2, 1.5), shadow_soft_size=1, use_shadow=False)
lamp("Fill", "POINT", 14, (.86, .88, 1), (0, 7, 1.5), shadow_soft_size=1, use_shadow=False)
solo([door], {}, ("Airlock_01_Inner_Open", "Airlock_02_Inner_Open"), 40)
cam.data.lens = 16
aim(cam, (-.30, .95, 1.82), (.10, 4.8, 1.05))
if not ONLY or "28_airlock_inside" in ONLY:
    shoot(OUT, "28_airlock_inside")
