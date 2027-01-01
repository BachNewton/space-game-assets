"""The suit lockers of the Common Resolve and its shuttle: a spacesuit that hangs in a case behind two glass doors.

    import suit_locker
    suit_locker.ORANGE = ORANGE                  the material for handles
    mesh = suit_locker.suit()                    the suit of human_eva.glb with its arms down, as one mesh for every locker
    suit_locker.case(bm), suit_locker.door(bm, side, "1")        in a wall frame: X to the right of whoever faces it, -Y towards them, Z up. HIGH is the height
"""
import math
import os

import bmesh
import bpy
import interior_kit as kit
from interior_kit import T3, Matrix, Vector, Y, facing, revolve, rounded, smooth, sweep

HERE = os.path.dirname(os.path.abspath(__file__))
WIDE, DEEP, HIGH = 1.06, .62, 2.20
ORANGE = None


def suit():
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(HERE, "human_eva.glb"))
    new = [o for o in bpy.data.objects if o not in before]
    rig = next(o for o in new if o.type == "ARMATURE")
    for o in new:
        if o.animation_data:
            o.animation_data.action = None
            for t in o.animation_data.nla_tracks:
                t.mute = t.name != "Visor_Close"
                if not t.mute:
                    bpy.context.scene.frame_set(math.ceil(t.strips[0].frame_end))
    bpy.context.view_layer.update()
    suit = next(o for o in new if o.name.startswith("EvaSuit"))
    sun = next(o for o in new if o.name.startswith("SunVisor"))
    take = lambda o: bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))     # noqa: E731
    visor, vm = take(sun), sun.matrix_world.copy()
    for s, k in (("L", 1), ("R", -1)):               # the arms hang down
        p = rig.pose.bones["upper_arm_" + s]
        c = p.matrix.translation.copy()
        p.matrix = Matrix.Translation(c) @ Matrix.Rotation(k * math.radians(27), 4, rig.matrix_world.to_3x3().inverted() @ Y) @ Matrix.Translation(-c) @ p.matrix
    bpy.context.view_layer.update()
    me = take(suit)
    me.transform(suit.matrix_world)
    visor.transform(vm)
    mats = list(me.materials)
    bm = bmesh.new()
    bm.from_mesh(me)
    n = len(bm.faces)
    bm.from_mesh(visor)
    bm.faces.ensure_lookup_table()
    for f in bm.faces[n:]:
        f.material_index = len(mats)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(visor.materials[0])
    me.name = "HangingSuit"
    for o in new:
        bpy.data.objects.remove(o)
    xs = [v.co.x for v in me.vertices]
    print("SUIT", len(me.polygons), "wide", round(min(xs), 3), round(max(xs), 3))
    bpy.context.scene.frame_set(1)
    return me


def case(bm, HIGH=HIGH):
    """A locker without its doors. Wall frame: X to the right of whoever faces it, -Y towards them."""
    rounded(bm, T3(0, -DEEP / 2 + .02, .045), (WIDE - .04, DEEP - .07, .09), kit.DARK, .006)
    for s in (1, -1):
        rounded(bm, T3(s * (WIDE / 2 - .018), -DEEP / 2, .09 + (HIGH - .09) / 2), (.036, DEEP, HIGH - .09), kit.PEARL, .008, 3)
        rounded(bm, T3(s * (WIDE / 2 - .044), -DEEP + .060, HIGH / 2 + .06), (.014, .030, HIGH - .26), kit.LIT, .004)          # light on whoever gets dressed
        sweep(bm, [Vector((s * (WIDE / 2 - .05), -.06, .20)), Vector((s * (WIDE / 2 - .05), -.06, 2.0))], .012, kit.SHADE, 12)
    rounded(bm, T3(0, -DEEP / 2, HIGH - .035), (WIDE - .07, DEEP - .002, .070), kit.BLUE, .010, 3)
    rounded(bm, T3(0, -DEEP / 2, .115), (WIDE - .07, DEEP - .002, .050), kit.SHADE, .010, 3)
    rounded(bm, T3(0, -.018, HIGH / 2 + .04), (WIDE - .07, .028, HIGH - .18), kit.DARK, .003)
    o = lambda x, z, w, h, r: rounded(bm, T3(x, -.0348, z), (w, .007, h), kit.PALE, r, 2)     # noqa: E731
    revolve(bm, [(.155, 0), (.155, .0035), (0, .0035)], kit.PALE, facing((0, -.0348, 1.70), -Y), 40, closed=False)          # the outline of whoever is outside
    o(0, 1.22, .44, .60, .003)
    for s in (1, -1):
        o(s * .112, .56, .185, .76, .003)
        rounded(bm, T3(s * .300, -.0348, 1.17) @ Matrix.Rotation(-s * .13, 4, "Y"), (.115, .007, .70), kit.PALE, .003)
    for s in (1, -1):                            # arms that carry the pack, and a tray that holds the boots
        rounded(bm, T3(s * .115, -.055, 1.245), (.050, .070, .11), kit.SHADE, .010)
        sweep(bm, smooth([Vector(p) for p in ((s * .115, -.075, 1.215), (s * .115, -.150, 1.205), (s * .115, -.172, 1.235))], 5), .010, ORANGE, 12)
        rounded(bm, T3(s * .115, -.335, .146), (.175, .40, .012), kit.BRONZE, .004)
        rounded(bm, T3(s * .115, -.15, .175), (.175, .016, .05), kit.BRONZE, .004)
    hose = smooth([Vector(p) for p in ((.455, -.10, 1.62), (.42, -.16, 1.60), (.435, -.20, 1.35), (.455, -.17, 1.0), (.445, -.12, .74), (.44, -.05, .66))], 8)       # air and power while it waits
    sweep(bm, hose, .014, kit.DARK, 14)
    for p in (hose[0], hose[-1]):
        rounded(bm, Matrix.Translation(p), (.05, .05, .06), kit.BRONZE, .010)
    if HIGH < 2.15:                              # a low room has no space for the shelf
        return
    for k in range(3):                           # a shelf for the gloves' liners and the cap
        sweep(bm, [Vector((-.47, -.08 - .05 * k, 2.02)), Vector((.47, -.08 - .05 * k, 2.02))], .006, kit.SHADE, 10)
    rounded(bm, T3(-.25, -.14, 2.055), (.26, .17, .055), kit.CLOTH, .022, 3)
    rounded(bm, T3(.20, -.14, 2.050), (.20, .15, .045), kit.BLANKET, .018, 3)


def door(bm, s, number, HIGH=HIGH):
    """A leaf that hangs at the origin and reaches to the middle. A tall window shows from afar whether the suit is there."""
    w, h, t = WIDE / 2 - .006, HIGH - .11, .034
    c, y = -s * (w / 2), -t / 2
    for z, hh in ((.10, .20), (h - .05, .10)):
        rounded(bm, T3(c, y, z), (w, t, hh), kit.PEARL, .008, 3)
    for k in (-1, 1):
        rounded(bm, T3(c + k * (w / 2 - .050), y, h / 2), (.100, t - .0008, h - .002), kit.PEARL, .008, 3)
    rounded(bm, T3(c, y, (h - .05) / 2), (w - .19, .007, h - .37), kit.GLASS, .002, 1)
    for z in (.205, h - .105):
        rounded(bm, T3(c, y, z), (w - .19, t + .006, .014), kit.BRONZE, .004)
    for k in (-1, 1):
        rounded(bm, T3(c + k * (w / 2 - .105), y, (h + .10) / 2), (.014, t + .006, h - .30), kit.BRONZE, .004)
    gx = -s * (w - .050)                         # a handle for a thick glove
    sweep(bm, smooth([Vector(p) for p in ((gx, -t, .86), (gx, -t - .058, .875), (gx, -t - .060, 1.02), (gx, -t - .058, 1.165), (gx, -t, 1.18))], 6), .012, ORANGE, 16)
    for z in (.25, 1.05, 1.90):
        revolve(bm, [(0, -.05), (.013, -.05), (.013, .05), (0, .05)], kit.BRONZE, T3(0, -t - .004, z), 16, closed=False)
    if s == 1:                                   # at the left hand of whoever faces it
        kit.stencil(bm, facing((c, -t, .105), -Y), number, .105)
