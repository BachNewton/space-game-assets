"""Builds the Lorune crew's three hand tools and renders them alone and in use.

Run:  blender --background --factory-startup --python build_equipment.py -- [--final]
Needs build_ship.py (shared modelling kit) and lorune_crew.blend beside it.

Writes reed_guard.glb, long_line.glb, open_leaf.glb and renders/19 and 20. Metres, forward -Y, up +Z.
Hand empties on the crew rig have -Y along the fingers and +Z toward the thumb; Grip_ empties use the same frame, so
an item sits in a hand when its Grip_Main is placed on Hand_R.
"""
import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_ship as kit
from build_ship import box, beam, lathe, finish, animate, collider, empty, export, link, axis, I
from build_ship import HULL, MOSS, COPPER, FRAME, SEAM, GLASS, LAMP, LILAC

FULL = "--final" in sys.argv
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.fps = 30
kit.make_materials()
FWD = axis(0, 0, 0, (0, -1, 0))                    # local Z forward


def at(y, x=0.0, z=0.0):
    return Matrix.Translation((x, y, z)) @ FWD


def node(name, parent, loc, minus_y=(0, -1, 0), up=(0, 0, 1)):
    f, u = Vector(minus_y).normalized(), Vector(up).normalized()
    ob = link(bpy.data.objects.new(name, None), parent, Matrix.Translation(loc) @ Matrix(((-f).cross(u), -f, u)).transposed().to_4x4())
    ob.empty_display_type, ob.empty_display_size = "ARROWS", .05
    return ob


def ribbed(bm, m, length, r, mat=SEAM):
    """Grip long enough for six fingers, ribbed so a glove can feel its place."""
    n = 9
    prof = [(r * .8, 0)]
    for k in range(n):
        a = length * k / n
        prof += [(r * .92, a + length * .015), (r * 1.04, a + length * .05), (r * 1.04, a + length * .085)]
    lathe(bm, m, prof + [(r * .8, length)], 18, mat)


# ================================================================ Reed Guard: a rod that opens into three guard slats
rod = empty("ReedGuard")
bm = bmesh.new()
ribbed(bm, at(.13), .235, .0165)
lathe(bm, at(.165), [(.012, 0), (.020, .006), (.020, .028), (.015, .036)], 20, COPPER)
lathe(bm, at(-.105), [(.017, 0), (.026, .008), (.026, .040), (.017, .050)], 24, COPPER)
lathe(bm, at(-.150), [(.0125, 0), (.0125, .30), (.0115, .31)], 20, HULL)
for y in (-.24, -.34, -.44):
    lathe(bm, at(y), [(.0142, 0), (.0142, .012)], 20, COPPER)
lathe(bm, at(-.455), [(.0135, 0), (.0185, .012), (.0185, .040), (.012, .058), (.004, .062)], 24, COPPER)
lathe(bm, at(-.470), [(.0190, 0), (.0190, .008)], 24, LILAC)
box(bm, I, (0, -.085, .0185), (.012, .026, .006), LILAC, .002)
for k in range(3):                                 # hinge lugs on the collar
    q = Matrix.Rotation(k * 2 * math.pi / 3, 4, "Y")
    for x in (-.017, .017):
        box(bm, q, (x, -.128, .026), (.006, .020, .016), FRAME, .0015)
    beam(bm, q, (-.021, -.128, .028), (.021, -.128, .028), .005, COPPER)
finish(bm, "ReedGuard_Body", rod)
for k in range(3):
    q = Matrix.Rotation(k * 2 * math.pi / 3, 4, "Y") @ Matrix.Translation((0, -.128, .028))
    bm = bmesh.new()                               # local: hinge at the origin, slat lying forward along the rod
    out = [(-.012, .004), (-.024, -.030), (-.027, -.18), (-.022, -.275), (-.010, -.292), (.010, -.292), (.022, -.275), (.027, -.18), (.024, -.030), (.012, .004)]
    lo, hi = ([bm.verts.new((x, y, z)) for x, y in out] for z in (-.004, .004))
    for a in range(len(out)):
        b = (a + 1) % len(out)
        bm.faces.new((lo[a], lo[b], hi[b], hi[a])).material_index = COPPER
    bm.faces.new(lo).material_index = HULL
    bm.faces.new(hi).material_index = MOSS
    for y in (-.075, -.135, -.195, -.245):
        box(bm, I, (0, y, .0045), (.034, .004, .003), COPPER)
    box(bm, I, (0, -.150, -.0045), (.004, .20, .003), LILAC)
    lathe(bm, axis(-.012, 0, 0, (1, 0, 0)), [(.0065, 0), (.0065, .024)], 14, FRAME)
    slat = finish(bm, f"ReedGuard_Slat_{k + 1}", rod, q)
    slat.rotation_mode = "QUATERNION"
    animate(slat, "rotation_quaternion", [(f, (q @ Matrix.Rotation(math.radians(a), 4, "X")).to_quaternion()) for f, a in ((0, 0), (4 + k * 2, 0), (13 + k * 2, -76), (17 + k * 2, -72))], "Blade_Extend")
node("Grip_Main", rod, (0, .015, 0), (-1, 0, 0), (0, -1, 0))
node("Grip_Off", rod, (0, .095, 0), (1, 0, 0), (0, -1, 0))
node("Holster", rod, (0, -.09, .02))
node("Tip", rod, (0, -.517, 0))
collider("Collision_ReedGuard", rod, (0, -.175, 0), (.06, .69, .06))
export(rod, "reed_guard.glb")

# ================================================================ Long Line: precision emitter on three folding legs
gun = empty("LongLine")
bm = bmesh.new()
lathe(bm, at(.17, z=.065), [(.020, 0), (.030, .012), (.032, .05), (.032, .25), (.026, .275)], 28, HULL)
lathe(bm, at(.02, z=.065), [(.0335, 0), (.0335, .055)], 28, MOSS)
lathe(bm, at(-.10, z=.065), [(.016, 0), (.016, .33)], 20, FRAME)
for k in range(7):                                 # copper focusing plates, each narrower than the last
    rr = .036 - k * .0026
    lathe(bm, at(-.125 - k * .034, z=.065), [(.015, 0), (rr, 0), (rr, .007), (.015, .007)], 28, COPPER, ring=True)
lathe(bm, at(-.375, z=.065), [(.019, 0), (.022, .01), (.022, .065), (.012, .070), (.012, .02)], 24, COPPER, ring=True)
lathe(bm, at(-.395, z=.065), [(.011, 0), (.009, .018), (.003, .022)], 16, LILAC)
for a in (45, 135, 225, 315):                      # rods tying the plate stack together
    x, z = .0235 * math.cos(math.radians(a)), .0235 * math.sin(math.radians(a))
    beam(bm, I, (x, -.09, .065 + z), (x * .82, -.385, .065 + z * .82), .004, FRAME)
grip = Matrix.Translation((0, .062, .040)) @ Matrix.Rotation(math.radians(180 - 12), 4, "X")
ribbed(bm, grip, .125, .0165)
lathe(bm, grip, [(.019, .122), (.021, .128), (.021, .138), (.016, .142)], 18, COPPER)
beam(bm, I, (0, .018, .034), (0, .010, -.010), .006, COPPER)               # trigger and its guard, wide enough for a glove
for a, b in (((0, -.020, .036), (0, -.024, -.026)), ((0, -.024, -.026), (0, .040, -.030))):
    beam(bm, I, a, b, .007, FRAME)
lathe(bm, at(.085, z=.118), [(.012, 0), (.015, .01), (.015, .10), (.018, .115), (.018, .135)], 20, FRAME)      # sight
lathe(bm, at(-.0475, z=.118), [(.0155, 0), (.0155, .004)], 20, GLASS)
lathe(bm, at(.088, z=.118), [(.0105, 0), (.0105, .004)], 20, LILAC)
for y in (.055, -.015):
    box(bm, I, (0, y, .100), (.012, .014, .018), COPPER, .002)
box(bm, I, (0, -.045, .030), (.036, .07, .020), FRAME, .004)                                  # leg yoke
beam(bm, I, (.030, .15, .065), (.030, .04, .065), .010, LILAC)
box(bm, I, (0, .180, .065), (.050, .020, .050), FRAME, .006)
finish(bm, "LongLine_Body", gun)
bm = bmesh.new()                                   # power cell, slides out of the back
lathe(bm, axis(0, .19, .065, (0, -1, 0)), [(.017, -.012), (.0195, -.004), (.0195, .012), (.015, .016), (.015, .10)], 20, COPPER)
lathe(bm, axis(0, .2035, .065, (0, 1, 0)), [(.010, 0), (.007, .004)], 16, LILAC)
cell = finish(bm, "LongLine_Cell", gun)
animate(cell, "location", [(0, Vector((0, 0, 0))), (6, Vector((0, .02, 0))), (20, Vector((0, .16, 0))), (32, Vector((0, .24, -.10)))], "Cell_Eject")
for k, (x, yaw) in enumerate(((0, 0), (.021, 32), (-.021, -32))):          # legs folded forward under the barrel
    bm = bmesh.new()
    lathe(bm, axis(-.006, 0, 0, (1, 0, 0)), [(.008, 0), (.008, .012)], 14, COPPER)
    beam(bm, I, (0, 0, 0), (0, -.17, 0), .010, FRAME)
    beam(bm, I, (0, -.10, 0), (0, -.235, 0), .0065, COPPER)
    lathe(bm, axis(0, -.232, 0, (0, -1, 0)), [(.006, 0), (.011, .006), (.011, .014), (.006, .018)], 12, SEAM)
    leg = finish(bm, f"LongLine_Leg_{k + 1}", gun, Matrix.Translation((x, -.040, .012)))
    leg.rotation_mode = "QUATERNION"
    down = Matrix.Rotation(math.radians(0 if k else 180), 4, "Z") @ Matrix.Rotation(math.radians(yaw * 1.6), 4, "Z") @ Matrix.Rotation(math.radians(62), 4, "X")
    animate(leg, "rotation_quaternion", [(0, Matrix().to_quaternion()), (30, down.to_quaternion())], "Legs_Deploy")
node("Grip_Main", gun, (0, .049, -.022), (0, -1, 0), (0, .2, 1))
node("Grip_Off", gun, (0, -.10, .010), (-1, 0, 0), (0, -1, 0))      # palm up under the fore-end, thumb forward
node("Holster", gun, (.034, .06, .065))
node("Muzzle", gun, (0, -.446, .065))
node("Cell", gun, (0, .19, .065), (0, 1, 0))
collider("Collision_LongLine", gun, (0, -.12, .045), (.08, .66, .15))
export(gun, "long_line.glb")

# ================================================================ Open Leaf: a field recorder that opens like a book
book = empty("OpenLeaf")
PW, PL, T = .125, .185, .011                       # one page: across, along, thick
bm = bmesh.new()
lathe(bm, at(PL / 2 + .008), [(.007, 0), (.012, .003), (.012, PL + .013), (.007, PL + .016)], 18, COPPER)
for y in (-.055, 0, .055):
    lathe(bm, at(y + .008), [(.0135, 0), (.0135, .016)], 18, FRAME)
finish(bm, "OpenLeaf_Spine", book)
for e, label in ((1, "Left"), (-1, "Right")):
    bm = bmesh.new()                               # each page hinges on the spine; local origin on the hinge
    box(bm, I, (e * (PW / 2 + .012), 0, 0), (PW, PL, T), MOSS, .003)
    box(bm, I, (e * (PW / 2 + .012), 0, -.0045), (PW - .02, PL - .02, .006), HULL, .002)
    box(bm, I, (e * (PW / 2 + .010), 0, T / 2), (PW - .018, PL - .022, .0024), SEAM)
    box(bm, I, (e * (PW / 2 + .010), .006, T / 2 + .0012), (PW - .030, PL - .050, .0016), GLASS)
    for k in range(6):                             # lines of writing, or a trace, lit in the page
        w = (.080, .062, .074, .050, .078, .036)[k if e > 0 else 5 - k]
        box(bm, I, (e * .022 + e * w / 2, -.052 + k * .021, T / 2 + .0022), (w, .0035, .0012), LILAC)
    box(bm, I, (e * (PW / 2 + .010), -PL / 2 + .012, T / 2 + .001), (.050, .008, .003), COPPER)
    for y in (-PL / 2 + .010, PL / 2 - .010):
        box(bm, I, (e * (PW + .004), y, 0), (.020, .020, T + .003), COPPER, .003)
    for k in range(6):                             # six finger rests on the back
        lathe(bm, axis(e * .070, -.0425 + k * .017, -T / 2 - .001, (0, 0, -1)), [(.0065, -.002), (.0065, .002), (.004, .003)], 12, SEAM)
    page = finish(bm, f"OpenLeaf_Page_{label}", book)
    page.rotation_mode = "XYZ"
    animate(page, "rotation_euler", [(0, Vector((0, -e * math.radians(83), 0))), (34, Vector((0, -e * math.radians(12), 0)))], "Sensor_Open")
    page.rotation_euler = (0, -e * math.radians(83), 0)
    collider(f"Collision_OpenLeaf_{label}", page, (e * (PW / 2 + .010), 0, 0), (PW + .01, PL, T + .006))
bm = bmesh.new()                                   # magnifier on a jointed arm, stowed along the spine
beam(bm, I, (0, 0, 0), (0, .085, 0), .006, COPPER)
lathe(bm, axis(0, 0, -.005, (0, 0, 1)), [(.008, 0), (.008, .010)], 16, FRAME)
lathe(bm, axis(0, .112, -.004, (0, 0, 1)), [(.0225, 0), (.0275, 0), (.0275, .008), (.0225, .008)], 28, COPPER, ring=True)
lathe(bm, axis(0, .112, -.002, (0, 0, 1)), [(.0225, 0), (.0225, .002), (.012, .004)], 28, GLASS)
lens = finish(bm, "OpenLeaf_Magnifier", book, Matrix.Translation((0, -.094, .022)))
animate(lens, "rotation_euler", [(0, Vector((0, 0, 0))), (30, Vector((0, 0, 0))), (52, Vector((0, 0, math.radians(180))))], "Sensor_Open")
node("Grip_Main", book, (-.070, .045, -.012), (0, -1, 0), (-1, 0, 0))
node("Grip_Off", book, (.070, .045, -.012), (0, -1, 0), (1, 0, 0))
node("Holster", book, (0, .09, .06))
node("Sensor", book, (0, -.13, .02))
collider("Collision_OpenLeaf_Spine", book, (0, 0, 0), (.028, .21, .03))
export(book, "open_leaf.glb")

# ================================================================ presentation, not exported
ITEMS = (rod, gun, book)
for top in ITEMS:
    n = 0
    for o in top.children_recursive:
        if o.type == "MESH" and not o.hide_render:
            o.data.calc_loop_triangles()
            n += len(o.data.loop_triangles)
    print("TRIANGLES", top.name, n)


def play(frame):
    """Shows every item with its mechanism at the given frame; the cell stays in and the legs stay folded."""
    for top in ITEMS:
        for o in top.children_recursive:
            if o.animation_data:
                for t in o.animation_data.nla_tracks:
                    t.mute = t.name not in ("Blade_Extend", "Sensor_Open")
    scene.frame_set(frame)
    bpy.context.view_layer.update()


world = bpy.data.worlds.new("Studio")
scene.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (.42, .43, .45, 1)


def area(loc, energy, size, color, target):
    d = bpy.data.lights.new("Area", "AREA")
    d.energy, d.size, d.color = energy, size, color
    o = link(bpy.data.objects.new("Area", d))
    o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return o


cam = link(bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera")))
scene.camera = cam
scene.render.engine = "BLENDER_EEVEE_NEXT"
scene.eevee.taa_render_samples = 48 if FULL else 16
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Medium High Contrast"
scene.render.resolution_x, scene.render.resolution_y = (1600, 900) if FULL else (960, 540)


def shoot(name, loc, target, lens):
    cam.location, cam.data.lens = loc, lens
    cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = os.path.join(HERE, "renders", name + ".png")
    bpy.ops.render.render(write_still=True)


with bpy.data.libraries.load(os.path.join(HERE, "lorune_crew.blend")) as (src, dst):
    dst.objects = [n for n in src.objects if n.startswith("Studio floor")]
ground = link(dst.objects[0])                                             # the same plain gray studio as the crew
lights = [area((-.8, -1.0, 1.3), 14, .6, (1, .94, .86), (0, 0, 0)), area((1.2, -.4, .9), 6, .8, (.7, .85, 1), (0, 0, 0)), area((.2, 1.3, 1.0), 10, .6, (.75, .85, 1), (0, 0, 0))]
play(60)
rod.matrix_world = Matrix.Translation((-.46, .16, .24)) @ Matrix.Rotation(math.radians(-62), 4, "Z") @ Matrix.Rotation(math.radians(8), 4, "X")
gun.matrix_world = Matrix.Translation((.10, .12, .16)) @ Matrix.Rotation(math.radians(-68), 4, "Z")
book.matrix_world = Matrix.Translation((.44, -.26, .06)) @ Matrix.Rotation(math.radians(20), 4, "Z") @ Matrix.Rotation(math.radians(24), 4, "X")
shoot("19_equipment", (-.10, -1.75, 1.05), (-.10, .02, .14), 41)

with bpy.data.libraries.load(os.path.join(HERE, "lorune_crew.blend")) as (src, dst):
    dst.objects = [n for n in src.objects if n in ("Lorune", "LoruneRig", "Hand_L", "Hand_R")]
    dst.actions = [n for n in src.actions if n.startswith("Hold_")]
rig = {o.name: o for o in dst.objects}
for o in dst.objects:
    bpy.context.collection.objects.link(o)
holds = {a.name: a for a in dst.actions}
for li in lights:
    bpy.data.objects.remove(li)
area((-1.8, -2.8, 2.7), 150, 1.4, (1, .94, .86), (0, 0, 1))
area((2.6, -1.6, 1.6), 50, 2, (.7, .85, 1), (0, 0, 1))
area((1.0, 2.6, 2.6), 160, 1.2, (.75, .85, 1), (0, 0, 1))
bpy.context.view_layer.update()
grips = {t: next(o for o in t.children if o.name.split(".")[0] == "Grip_Main").matrix_basis.copy() for t in ITEMS}
deps = bpy.context.evaluated_depsgraph_get
for x, top, hold in ((-.85, rod, "Hold_Rod"), (0, gun, "Hold_Emitter"), (.85, book, "Hold_Recorder")):
    rig["LoruneRig"].location = (x, 0, 0)
    ad = rig["LoruneRig"].animation_data or rig["LoruneRig"].animation_data_create()
    for t in ad.nla_tracks:
        t.mute = True
    ad.action = holds[hold]
    ad.action_slot = holds[hold].slots[0]
    play(60)
    top.matrix_world = rig["Hand_R"].matrix_world @ grips[top].inverted()
    if top is book:                                # held level between two hands rather than hung from one
        mid = (rig["Hand_R"].matrix_world.translation + rig["Hand_L"].matrix_world.translation) / 2
        book.matrix_world = Matrix.Translation(mid + Vector((0, -.035, .030))) @ Matrix.Rotation(math.radians(20), 4, "X")
    body = bpy.data.meshes.new_from_object(rig["Lorune"].evaluated_get(deps()))
    link(bpy.data.objects.new("Posed " + hold, body), matrix=rig["Lorune"].matrix_world.copy())
    off = next(o for o in top.children if o.name.split(".")[0] == "Grip_Off")
    bpy.context.view_layer.update()
    print("HOLD", hold, "off hand to Grip_Off: %.3f m" % (rig["Hand_L"].matrix_world.translation - off.matrix_world.translation).length)
rig["Lorune"].hide_render = True
shoot("20_equipment_held", (-.6, -5.2, 1.45), (-.04, 0, .87), 54)
if not FULL:
    for n, x in enumerate((-.85, 0, .85)):
        shoot(f"test_hold_{n}", (x - .35, -1.25, 1.4), (x, -.3, 1.12), 50)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "lorune_equipment.blend"))
print("BUILD OK")
