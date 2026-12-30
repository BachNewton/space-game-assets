"""Builds the rooms behind the Long Winter's two crew airlocks: airlock_interiors.glb and render 28.

Placed on the ship's own origin, so the game loads it beside long_winter.glb and the doorways line up. Each room has a
suit rack with two Hallin suits, a warming bench, handholds, pressure controls, status lamps, a gripping floor and an inner
door (Airlock_nn_Inner_Open) into a finished stretch of corridor. Status lamps are separate parts: Lamp_Safe, Lamp_Unsafe.
Run build_ship.py and build_eva_suit.py first. Queue:  python ../tools/run_blender.py build_airlock.py [28] [final]
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh
import bpy
from mathutils import Matrix, Vector
from kit import *

fresh(6)
scene = bpy.context.scene
FLEECE = len(MATS)
MATS.append(material("Fleece", (.60, .50, .38), 0, .95))
X0, X1, W, H, Z = 6.55, 9.86, 1.66, 2.42, -13.92      # inner wall, outer wall, half width, height, floor (ship metres)
CX, CW = 4.55, 3.6                                    # corridor's far wall and half length

root = empty("AirlockInteriors", None)
room = empty("AirlockRoom_01", root, (0, -6, 0))
# frames on each surface: X along it, Y up (or across), Z into the room
FLOOR = Matrix.Translation((0, 0, Z))
SIDE = {s: Matrix.Translation((0, s * W, Z)) @ Matrix(((-s * -1.0, 0, 0), (0, 0, -s), (0, 1, 0))).to_4x4() for s in (-1, 1)}
for s in SIDE:                                        # make sure each side frame is right-handed and faces inward
    n = Vector((0, -s, 0))
    x = Vector((0, 0, 1)).cross(n)
    SIDE[s] = Matrix.Translation((0, s * W, Z)) @ Matrix((x, Vector((0, 0, 1)), n)).transposed().to_4x4()


def wall(x, out, y=0.0):
    """Frame on a wall across the ship at x, facing `out` (+1 toward port)."""
    n = Vector((out, 0, 0))
    return Matrix.Translation((x, y, Z)) @ Matrix((Vector((0, 0, 1)).cross(n), Vector((0, 0, 1)), n)).transposed().to_4x4()


bm = bmesh.new()
mid, long = (X0 + X1) / 2, X1 - X0
CEIL = Matrix.Translation((0, 0, Z + H)) @ Matrix.Rotation(math.pi, 4, "X")
flat(bm, FLOOR, rect(mid, 0, long, 2 * W), 0, SLATE)
flat(bm, CEIL, rect(mid, 0, long, 2 * W), 0, GREY)
for i in range(7):                                    # ribbed floor plates that boots can grip
    for y in (-.95, 0, .95):
        tile(bm, FLOOR, rect(X0 + .30 + i * .45, y, .40, .88), 0, .035, .015, GREY if (i + int(y > 0)) % 2 else SLATE)
        for k in (-.1, .1):
            tile(bm, FLOOR, rect(X0 + .30 + i * .45 + k, y, .035, .80), .03, .05, .008, CORAL if y == 0 else DARK)
for s, m in SIDE.items():
    sx = (m.inverted() @ Vector((mid, s * W, Z))).x
    flat(bm, m, rect(sx, H / 2, long, H), 0, SLATE)
    tile(bm, m, rect(sx, .055, long, .05), 0, .03, .01, CABIN)
    for k in range(4):                                # padded lining between ribs
        x = sx + (k - 1.5) * long / 4
        for y0, y1, mat in ((.10, .95, GREY), (1.0, 1.85, FROST), (1.90, 2.34, GREY)):
            tile(bm, m, rect(x, (y0 + y1) / 2, long / 4 - .10, y1 - y0), 0, .05, .03, mat)
    handrail(bm, m, sx - 1.45, sx + 1.45, 1.42 if s < 0 else 2.12, .13, .022)
for x in (-.6, .6):                                   # roof lamps
    tile(bm, CEIL, rect(mid, x, 2.4, .20), 0, .04, .02, CABIN)
handrail(bm, CEIL, mid - 1.3, mid + 1.3, 0, .16, .022)
outer = wall(X1 + .02, -1)                            # round the outer doorway; the ship's own door closes it
inner, hall_side = wall(X0, 1), wall(X0 - .16, -1)
for m, w, h, mats in ((outer, W, H, (FROST, CORAL)), (inner, W, H, (FROST, CORAL)), (hall_side, CW, H, (FROST, GREY))):
    door_top = 2.32 if m is outer else 2.16
    a = .65 if m is outer else .55
    for q in ([(-w, 0), (-a, 0), (-a, h), (-w, h)], [(a, 0), (w, 0), (w, h), (a, h)], [(-a, door_top), (a, door_top), (a, h), (-a, h)]):
        flat(bm, m, q, 0, mats[0])
    for s in (-1, 1):
        tile(bm, m, rect(s * (a + .06), door_top / 2, .12, door_top), 0, .06, .02, mats[1])
    tile(bm, m, rect(0, door_top + .04, 2 * a + .24, .08), 0, .06, .02, mats[1])
for s in (-1, 1):                                     # reveals through the inner wall
    y = s * .55
    q = [(X0 - .16, y, Z), (X0, y, Z), (X0, y, Z + 2.16), (X0 - .16, y, Z + 2.16)]
    bm.faces.new([bm.verts.new(p) for p in (q if s > 0 else q[::-1])]).material_index = SLATE
flat(bm, FLOOR, rect(X0 - .08, 0, .16, 1.1), .004, CORAL)

bench = SIDE[1]                                       # warming bench down the forward-facing side, fleece over heated slats
bx = (bench.inverted() @ Vector((mid - .55, W, Z))).x
block(bm, (bx, .24, .22), (1.70, .40, .36), SLATE, bench, .03)
block(bm, (bx, .47, .25), (1.76, .09, .46), FLEECE, bench, .035)
for k in range(5):
    tile(bm, bench, rect(bx - .64 + k * .32, .24, .20, .22), .39, .41, .01, CABIN)
for k in range(3):                                    # mitten hooks and folded blankets above it
    tube(bm, bench @ Vector((bx - .5 + k * .5, 1.62, .05)), bench @ Vector((bx - .5 + k * .5, 1.66, .20)), .018, CORAL, 8)
block(bm, (bx - .45, 1.98, .17), (.55, .14, .26), FLEECE, bench, .05)
block(bm, (bx + .25, 1.96, .17), (.55, .10, .26), CORAL, bench, .04)
tile(bm, bench, rect(bx, 1.88, 1.7, .04), 0, .32, .01, SLATE)
px = (bench.inverted() @ Vector((X1 - .48, W, Z))).x   # pressure controls by the outer door
block(bm, (px, 1.32, .10), (.50, .62, .14), SLATE, bench, .03)
tile(bm, bench, rect(px, 1.48, .38, .20), .165, .18, .01, CABIN)
for k in range(3):
    block(bm, (px - .13 + k * .13, 1.24, .19), (.095, .095, .05), (GREY, CORAL, GREY)[k], bench, .015)
fig_ring = [bench @ Vector((px + .13 * math.cos(math.pi * k / 8), .82 + .13 * math.sin(math.pi * k / 8), .20)) for k in range(17)]
for a, b in zip(fig_ring, fig_ring[1:]):              # manual pressure wheel, big enough for gloves
    tube(bm, a, b, .016, CORAL, 6)
for k in range(3):
    a = math.radians(120 * k + 90)
    tube(bm, bench @ Vector((px, .82, .20)), bench @ Vector((px + .13 * math.cos(a), .82 + .13 * math.sin(a), .20)), .011, SLATE, 6)
tube(bm, bench @ Vector((px, .82, .04)), bench @ Vector((px, .82, .21)), .03, SLATE, 10)
rack = SIDE[-1]                                       # suit rack frames
SPOTS = [mid - .55, mid + .70]
for x in SPOTS:
    rx = (rack.inverted() @ Vector((x, -W, Z))).x
    for s in (-1, 1):
        block(bm, (rx + s * .46, 1.12, .10), (.07, 2.10, .12), SLATE, rack, .02)
        block(bm, (rx + s * .30, 1.62, .16), (.30, .05, .06), CORAL, rack, .015)
    block(bm, (rx, .05, .30), (.80, .06, .55), SLATE, rack, .02)
    tile(bm, rack, rect(rx, 2.25, .5, .06), .05, .10, .01, CABIN)
for y in (-1.25, 1.25):                               # tethers coiled either side of the outer door
    for r in (.10, .125, .15):
        ring = [outer @ Vector((y + r * math.cos(math.pi * k / 8), 1.05 + r * math.sin(math.pi * k / 8), .07 + r * .2)) for k in range(17)]
        for a, b in zip(ring, ring[1:]):
            tube(bm, a, b, .011, CORAL, 5)
    block(bm, (y, 1.20, .05), (.08, .06, .10), SLATE, outer, .01)

# corridor: a finished stretch of the keel deck, closed at both ends by bulkhead doors
cm, cl = (CX + X0 - .16) / 2, X0 - .16 - CX
flat(bm, FLOOR, rect(cm, 0, cl, 2 * CW), 0, SLATE)
flat(bm, CEIL, rect(cm, 0, cl, 2 * CW), 0, GREY)
far = wall(CX, 1)
flat(bm, far, rect(0, H / 2, 2 * CW, H), 0, SLATE)
tile(bm, far, rect(0, .055, 2 * CW, .05), 0, .03, .01, CABIN)
for i in range(6):
    y = -CW + .6 + i * 1.2
    tile(bm, FLOOR, rect(cm, y, cl - .3, 1.12), 0, .03, .02, GREY)
    tile(bm, CEIL, rect(cm, y, .30, .8), 0, .04, .02, CABIN)
    for y0, y1, mat in ((.10, .95, GREY), (1.0, 1.85, FROST), (1.90, 2.34, GREY)):
        tile(bm, far, rect(y, (y0 + y1) / 2, 1.10, y1 - y0), 0, .05, .03, mat)
tile(bm, far, rect(0, 1.42, 2 * CW, .10), .045, .06, .01, CORAL)
handrail(bm, far, -CW + .3, CW - .3, 1.12, .12, .022)
for s in (-1, 1):
    n = Vector((0, -s, 0))
    m = Matrix.Translation((cm, s * CW, Z)) @ Matrix((Vector((0, 0, 1)).cross(n), Vector((0, 0, 1)), n)).transposed().to_4x4()
    flat(bm, m, rect(0, H / 2, cl, H), 0, FROST)
    tile(bm, m, rect(0, 1.1, 1.25, 2.2), 0, .06, .03, CORAL)
    tile(bm, m, rect(0, 1.08, 1.05, 2.06), .05, .10, .04, GREY)
    flat(bm, m, rect(0, 1.62, .45, .32), .105, CABIN)
finish(bm, "AirlockRoom_Shell", room)

bm = bmesh.new()                                      # inner door slides aft inside the wall
m = Matrix.Translation((X0 - .08, 0, Z + 1.09)) @ Matrix((Vector((0, 1, 0)), Vector((0, 0, 1)), Vector((1, 0, 0)))).transposed().to_4x4()
block(bm, (0, 0, 0), (1.16, 2.18, .08), FROST, m, .02)
for s in (-1, 1):
    f = m if s > 0 else m @ Matrix.Rotation(math.pi, 4, "Y")
    tile(bm, f, rect(0, -.30, 1.04, .16), .04, .055, .01, CORAL)
    tile(bm, f, rect(0, .50, .46, .34), .04, .055, .01, SLATE)
    flat(bm, f, rect(0, .50, .38, .26), .057, CABIN)
    block(bm, (.40, -.02, .07), (.05, .34, .05), SLATE, f, .012)
door = finish(bm, "AirlockInnerDoor", room)
UNLIT = len(MATS)
MATS.append(material("Lamp unlit", (.06, .035, .032), 0, .35))
for name, mat, x in (("Airlock_01_Light_Safe", GREEN, -.14), ("Airlock_01_Light_Unsafe", UNLIT, .14)):
    bm = bmesh.new()                                  # at rest the room holds air: safe is lit, unsafe is dark
    for f in (outer, inner):
        lathe(bm, f @ Matrix.Translation((x, 2.335 if f is outer else 2.32, .03)), [(0, .05), (.03, .045), (.05, .02)], [SLATE, mat], (None, mat), 14)
    finish(bm, name, room)

suit = None
blend = os.path.join(HERE, "hallin_eva.blend")        # the real suit without its wearer, thinned out for hanging on a rack
with bpy.data.libraries.load(blend) as (src, dst):
    dst.objects = [n for n in src.objects if n in ("HallinSuit", "HallinSuitRig", "VisorClear", "SunShield")]
for ob in dst.objects:
    scene.collection.objects.link(ob)
bpy.context.view_layer.update()
deps = bpy.context.evaluated_depsgraph_get()
bm = bmesh.new()
used = []
for ob in dst.objects:
    if ob.type != "MESH":
        continue
    ev = ob.evaluated_get(deps)
    me = ev.to_mesh()
    names = [s.material for s in ob.material_slots]
    start = len(bm.faces)
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    for f in bm.faces[start:]:
        mat = names[f.material_index]
        if mat not in used:
            used.append(mat)
        f.material_index = used.index(mat)
    ev.to_mesh_clear()
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=.0004)
mesh = bpy.data.meshes.new("RackSuit")
bm.to_mesh(mesh)
bm.free()
for mat in used:
    mesh.materials.append(mat)
for ob in dst.objects:
    bpy.data.objects.remove(ob)
for i, x in enumerate(SPOTS):
    ob = link(bpy.data.objects.new(f"RackSuit_{i + 1}", mesh), room, (x, -W + .52, Z + .09))
    ob.rotation_euler.z = math.pi                     # facing into the room
    if i == 0:
        thin = ob.modifiers.new("Thin", "DECIMATE")
        thin.ratio = .24
        bpy.context.view_layer.update()
        slim = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        ob.modifiers.clear()
        ob.data = mesh = slim
        mesh.name = "RackSuit"
        mesh.validate()
        mesh.update()
empty("Interact_Pressure", room, bench @ Vector((px, 1.2, .3)), size=.1)
for i, x in enumerate(SPOTS):
    empty(f"Interact_Suit_{i + 1}", room, (x, -W + 1.0, Z + 1.2), size=.1)
nozzle_empty("Inner", room, (X0 - .16, 0, Z + 1.1), (-1, 0, 0))
for label, c, size in (("Floor", (mid, 0, Z - .06), (long, 2 * W, .10)), ("CorridorFloor", (cm, 0, Z - .06), (cl, 2 * CW, .10)),
                       ("SideA", (mid, W + .05, Z + H / 2), (long, .1, H)), ("SideB", (mid, -W - .05, Z + H / 2), (long, .1, H)),
                       ("Bench", (mid - .55, W - .25, Z + .25), (1.76, .46, .52)), ("CorridorWall", (CX - .05, 0, Z + H / 2), (.1, 2 * CW, H)),
                       ("InnerWallA", (X0 - .08, (W + .55) / 2 + .5, Z + H / 2), (.16, 2.1, H)), ("InnerWallB", (X0 - .08, -(W + .55) / 2 - .5, Z + H / 2), (.16, 2.1, H))):
    collider("Collision_" + label, room, box_points(c, size))
unwrap(root)

second = empty("AirlockRoom_02", root, (0, -6, 0), 180)       # starboard room: same meshes, turned about the keel
for ob in list(room.children):
    twin = ob.copy()                                  # shares the mesh
    twin.name = ob.name.replace("_01_", "_02_") if ob.name.startswith("Airlock_01") else ob.name.split(".")[0] + "_S"
    scene.collection.objects.link(twin)
    twin.parent = second
doors = [door, next(o for o in second.children if o.name.startswith("AirlockInnerDoor"))]
for i, d in enumerate(doors):
    collider(f"Collision_AirlockInnerDoor_{i + 1:02d}", d, box_points((X0 - .08, 0, Z + 1.09), (.10, 1.16, 2.18)))
    home = d.location.copy()
    animate(d, f"Airlock_{i + 1:02d}_Inner_Open", "location", [(1, home), (10, home), (42, home + Vector((0, 1.14, 0)))])
export("airlock_interiors.glb", root)
n = triangles(root)
print("BUILD OK airlock triangles", n, "each suit", len(mesh.polygons))

stage = Stage(lens=18)
if wanted("28_airlock_inside"):
    ship = bring_in("long_winter.glb")
    only("Airlock_01_Inner_Open", "Airlock_01_Open")
    scene.frame_set(45)
    for ob in second.children:
        ob.hide_render = True
    for loc, e in (((mid - .8, .1, Z + 2.25), 130), ((mid + .9, .3, Z + 2.25), 130), ((mid, 1.2, Z + 1.3), 40), ((cm, -.3, Z + 2.2), 90), ((cm, 2.2, Z + 2.2), 70)):
        stage.point((loc[0], loc[1] - 6, loc[2]), e, (1, .74, .50), .4)
    stage.cam.data.clip_start = .02
    stage.look_from((X1 - .10, -6 + 1.15, Z + 1.75), (X0 + .7, -6 - .75, Z + 1.05), 17)
    stage.light((1, -.3, .5), (1, .4, .2), (.5, 0, 1))
    for sun in (stage.key, stage.rim, stage.fill):   # a closed room: only its own lamps light it
        sun.data.energy = 0
    stage.shoot("28_airlock_inside")
print("BUILD OK done")
