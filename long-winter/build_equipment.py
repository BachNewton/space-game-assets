"""Builds the Rimewatch hand equipment, one .glb each, and renders 19 and 20.

icebreaker_spade.glb   rescue spade with a broad axe edge; the head folds back along the haft (Head_Unfold)
flare_rifle.glb        two-handed heat-flare rifle in a hexagonal shroud, mitten-sized controls (Shroud_Open)
breathfinder.glb       life-sign finder: hexagonal case, large direction dial, warm lamp (Dial_Search)

Origin at the main grip, forward along -Y, up +Z, real scale in metres.
Run through the fleet queue:  python ../tools/run_blender.py build_equipment.py [render numbers] [final]
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh
import bpy
from mathutils import Matrix, Vector
from kit import *

fresh(4)
scene = bpy.context.scene
Y = lambda y, x=0, z=0: pointing((x, y, z), (0, -1, 0))       # lathe frame looking forward


def hexbar(bm, stations, mats, caps, cx=0, cz=0):
    """Six-sided body along Y: (y, flat-to-flat width)."""
    if stations[0][0] > stations[-1][0]:              # sweep needs rising Y for outward faces
        stations, mats, caps = stations[::-1], mats[::-1], caps[::-1]
    sweep(bm, [hexring(f, y, cx, cz) for y, f in stations], mats, caps)


def grip(bm, a, b, r):
    """Fat ribbed grip sized for gloves."""
    d = b - a
    prof = [(0, r * .8)]
    for i in range(6):
        t = d.length * (i + .5) / 6
        prof += [(t - d.length * .06, r), (t + d.length * .045, r), (t + d.length * .06, r * .88)]
    lathe(bm, pointing(a, d), prof + [(d.length, r * .8)], DARK, (SLATE, SLATE), 14)


def finish_tool(root, name, holster, box, extra, shaft=False):
    grips = [empty("Grip_Main", root, size=.05)]
    for label, at, d in extra:
        grips.append(nozzle_empty(label, root, at, d))
        grips[-1].empty_display_size = .05
    for g in grips:
        if shaft and g.name.startswith("Grip"):               # held along a shaft: thumbs toward the working end, knuckles down
            g.rotation_euler = (math.radians(90), 0, 0)
    nozzle_empty("Holster", root, holster[0], holster[1])
    collider("Collision_" + name, root, box_points(*box))
    unwrap(root)
    n = triangles(root)
    mats = {s.material.name for o in visible_meshes(root) for s in o.material_slots}
    print(f"BUILD OK {name} triangles {n} materials {len(mats)}", "OK" if 2000 <= n <= 10000 and len(mats) <= 6 else "OUT OF RANGE")


tools = []
# ---------------------------------------------------------------- spade-axe, 1.1 m open
root = empty("IcebreakerSpade", None)
bm = bmesh.new()
lathe(bm, Y(.36), [(0, .018), (.01, .021), (.70, .021), (.71, .018)], GREY, (SLATE, SLATE), 16)
for y0, y1 in ((.10, -.10), (-.14, -.30)):
    grip(bm, Vector((0, y0, 0)), Vector((0, y1, 0)), .027)
lathe(bm, Y(.125), [(0, .028), (.016, .028)], CORAL, (CORAL, CORAL), 16)
for s in (-1, 1):                                     # D-handle, wide enough for a mitten
    tube(bm, (0, .345, 0), (s * .062, .405, 0), .012, SLATE, 10)
    tube(bm, (s * .062, .400, 0), (s * .062, .455, 0), .012, SLATE, 10)
grip(bm, Vector((-.074, .462, 0)), Vector((.074, .462, 0)), .018)
hexbar(bm, [(-.340, .050), (-.350, .062), (-.415, .062), (-.425, .050)], [SLATE, FROST, SLATE], (SLATE, SLATE))
for s in (-1, 1):
    block(bm, (s * .026, -.445, 0), (.014, .070, .050), SLATE, bevel=.004)
    lathe(bm, pointing((s * .033, -.455, 0), (s, 0, 0)), [(0, .021), (.008, .019)], CORAL, (None, GREY), 14)
block(bm, (0, -.385, .034), (.022, .040, .014), CORAL, bevel=.003)       # head lock
finish(bm, "Spade_Haft", root)
bm = bmesh.new()                                      # head, drawn round its hinge
block(bm, (0, -.035, 0), (.036, .090, .042), SLATE, bevel=.006)
outline = [(.030, -.060), (.105, -.085), (.118, -.150), (.118, -.255), (.070, -.325), (0, -.350)]
outline += [(-x, y) for x, y in outline[-2::-1]]
c = Vector((0, -.19, 0))


def plate(k, z, lift=0.0):
    out = []
    for x, y in outline:
        p = c + (Vector((x, y, 0)) - c) * k
        out.append(Vector((p.x, p.y, z + lift + .55 * p.x * p.x)))
    return out


rings = [plate(.55, -.004), plate(.90, -.005), plate(1, 0), plate(.90, .005), plate(.55, .004)]
vs = [[bm.verts.new(p) for p in r] for r in rings]
for a, b, mat in zip(vs, vs[1:], (GREY, SLATE, SLATE, GREY)):
    for i in range(len(outline)):
        bm.faces.new((a[i], a[(i + 1) % len(outline)], b[(i + 1) % len(outline)], b[i])).material_index = mat
bm.faces.new(vs[0][::-1]).material_index = GREY
bm.faces.new(vs[-1]).material_index = GREY
for x in (-.045, 0, .045):                            # stiffening ribs, middle one coral
    block(bm, (x, -.165, .008 + .55 * x * x), (.010, .150, .010), CORAL if x == 0 else SLATE, bevel=.003)
for y in (-.105, -.125, -.145):                       # prying teeth down one edge
    block(bm, (.112, y, .007), (.014, .010, .012), SLATE, bevel=.002)
lathe(bm, pointing((-.024, 0, 0), (1, 0, 0)), [(0, .018), (.048, .018)], GREY, (GREY, GREY), 16)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
head = finish(bm, "Spade_Head", root, (0, -.465, 0))
head.rotation_euler = (math.radians(180), 0, 0)
head.location.z = 0
animate(head, "Head_Unfold", "rotation_euler", [(1, (math.radians(172), 0, 0)), (16, (math.radians(60), 0, 0)), (24, (0, 0, 0)), (27, (math.radians(5), 0, 0)), (30, (0, 0, 0))])
finish_tool(root, "IcebreakerSpade", ((0, .02, .03), (0, 0, 1)), ((0, -.17, 0), (.26, 1.30, .09)),
            [("Grip_Off", (0, -.22, 0), (0, -1, 0)), ("Tip", (0, -.815, 0), (0, -1, 0))], shaft=True)
tools.append((root, "icebreaker_spade.glb", "Head_Unfold", 30))

# ---------------------------------------------------------------- flare rifle, 0.95 m
root = empty("FlareRifle", None)
bm = bmesh.new()
grip(bm, Vector((0, .012, .030)), Vector((0, .045, -.105)), .029)
hexbar(bm, [(.130, .070), (.115, .098), (-.200, .098), (-.215, .080)], [SLATE, FROST, SLATE], (SLATE, SLATE), cz=.085)
for y in (.095, -.180):
    hexbar(bm, [(y + .012, .100), (y + .010, .106), (y - .010, .106), (y - .012, .100)], [SLATE] * 3, (None, None), cz=.085)
hexbar(bm, [(.020, .100), (.018, .104), (-.022, .104), (-.024, .100)], [CORAL] * 3, (None, None), cz=.085)
for s in (-1, 1):                                     # open stock with a padded butt
    tube(bm, (s * .024, .120, .100), (s * .018, .350, .085), .010, SLATE, 10)
tube(bm, (0, .120, .050), (0, .350, .010), .011, SLATE, 10)
block(bm, (0, .362, .045), (.058, .034, .150), DARK, bevel=.012)
block(bm, (0, .235, .112), (.050, .110, .022), GREY, bevel=.008)
pts = [Vector((0, -.012, .035)), Vector((0, -.030, -.045)), Vector((0, -.095, -.050)), Vector((0, -.125, .035))]
for a, b in zip(pts, pts[1:]):                        # guard with room for a mitten
    tube(bm, a, b, .007, SLATE, 8)
block(bm, (0, -.050, .002), (.018, .014, .060), CORAL, bevel=.004)
hexbar(bm, [(-.095, .066), (-.100, .074), (-.180, .074), (-.185, .066)], [SLATE, GREY, SLATE], (GREY, GREY), cz=.005)     # flare drum
for k in range(6):
    a = math.radians(60 * k + 30)
    lathe(bm, Y(-.183, .021 * math.cos(a), .005 + .021 * math.sin(a)), [(0, .008), (.006, .006)], SIGNAL, (None, SIGNAL), 8)
grip(bm, Vector((0, -.300, .022)), Vector((0, -.300, -.090)), .026)       # fore grip
block(bm, (0, -.300, .030), (.046, .070, .024), SLATE, bevel=.006)
lathe(bm, Y(-.200, 0, .085), [(0, .024), (.330, .024), (.335, .031), (.375, .031), (.375, .021), (.30, .019)], [GREY, SLATE, CORAL, SLATE, DARK], (None, SIGNAL), 20)
for x, z in ((-.030, .150), (.030, .150)):            # sight rail and a big flip sight
    block(bm, (x * .4, -.040, z), (.010, .190, .014), SLATE, bevel=.003)
hexbar(bm, [(-.055, .036), (-.060, .046), (-.120, .046), (-.125, .036)], [SLATE, FROST, SLATE], (DARK, DARK), cz=.182)
for y in (.080, .050):
    tile(bm, hexface(.098, 0, 0, .085) @ Matrix.Translation((y, 0, 0)), rect(0, 0, .018, .030), 0, .004, .002, SIGNAL)
finish(bm, "Rifle_Body", root)
for k in range(6):                                    # six shroud leaves open like a flower to shed the barrel's heat
    a = math.radians(30 + 60 * k)
    leaf = empty(f"ShroudHinge_{k + 1}", root, (.036 * math.cos(a), -.215, .085 + .036 * math.sin(a)), size=.02)
    leaf.rotation_euler = (0, -a, 0)
    bm = bmesh.new()
    m = Matrix(((0, 0, 1, 0), (1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 0, 1)))       # tile X along Y, Y along Z, height along X
    tile(bm, m, [(-.285, -.017), (0, -.024), (0, .024), (-.285, .017)], .004, .012, .003, FROST)
    tile(bm, m, [(-.285, .017), (0, .024), (0, -.024), (-.285, -.017)][::1], .004, .003, .001, SLATE)
    for y in (-.06, -.11, -.16, -.21):
        tile(bm, m, rect(y, 0, .022, .018), .011, .0135, .001, DARK)
    tile(bm, m, rect(-.262, 0, .016, .030), .011, .0145, .002, CORAL)
    finish(bm, f"Rifle_ShroudLeaf_{k + 1}", leaf)
    base = leaf.rotation_euler.copy()
    open_q = (Matrix.Rotation(-a, 3, "Y") @ Matrix.Rotation(math.radians(-24), 3, "Z")).to_euler()
    animate(leaf, "Shroud_Open", "rotation_euler", [(1, base), (6 + 2 * k, base), (18 + 2 * k, open_q), (32, open_q)])
finish_tool(root, "FlareRifle", ((0, -.02, .16), (0, 0, 1)), ((0, -.095, .05), (.12, .96, .30)),
            [("Grip_Off", (0, -.300, -.035), (0, -1, 0)), ("Muzzle", (0, -.580, .085), (0, -1, 0))])
tools.append((root, "flare_rifle.glb", "Shroud_Open", 32))

# ---------------------------------------------------------------- life-sign finder, 0.30 m
root = empty("Breathfinder", None)
bm = bmesh.new()
grip(bm, Vector((0, 0, -.060)), Vector((0, .012, .050)), .024)
face = Matrix.Translation((0, -.020, .130)) @ Matrix.Rotation(math.radians(62), 4, "X")       # dial leans back to the holder's eye
ring = lambda r, h: [face @ Vector((r * math.cos(math.radians(60 * i)), r * math.sin(math.radians(60 * i)), h)) for i in range(6)]
sweep(bm, [ring(.070, -.034), ring(.088, -.026), ring(.092, .012), ring(.082, .022), ring(.074, .022), ring(.072, .014)][::-1],
      [DARK, SLATE, CORAL, FROST, FROST], (DARK, SLATE))
for k in range(36):                                   # bearing marks
    a = math.radians(10 * k)
    tile(bm, face @ Matrix.Rotation(a, 4, "Z"), rect(.057, 0, .012 if k % 9 else .018, .003), .014, .0165, .001, CABIN if k % 9 else SIGNAL)
for r in (.022, .040):
    lathe(bm, face, [(.014, r + .0012), (.0155, r), (.014, r - .0012)], SLATE, n=72)
for s in (-1, 1):                                     # side bumpers and mitten-wide keys
    block(bm, (s * .088, 0, -.004), (.018, .070, .040), DARK, face, .006)
    block(bm, (s * .030, -.093, .004), (.034, .014, .024), CORAL if s > 0 else SLATE, face, .004)
lathe(bm, pointing((0, -.040, .205), (0, -1, 0)), [(0, .016), (.008, .024), (.050, .026), (.056, .022), (.050, .019)], [SLATE, FROST, SLATE, SLATE], (SLATE, CABIN), 36)
lathe(bm, pointing((0, -.045, .115), (0, -1, 0)), [(0, .030), (.030, .034), (.036, .030), (.026, .012)], [SLATE, SLATE, DARK], (None, SIGNAL), 36)      # breath sensor
finish(bm, "Finder_Case", root)
pivot = empty("Finder_DialPivot", root, face.translation, size=.02)
pivot.rotation_euler = face.to_euler()
bm = bmesh.new()
q = Matrix.Translation((0, 0, .017))
bm.faces.new([bm.verts.new(q @ Vector(p)) for p in ((-.007, -.012, .002), (.007, -.012, .002), (0, .050, .002))]).material_index = SIGNAL
bm.faces.new([bm.verts.new(q @ Vector(p)) for p in ((.007, -.012, .002), (-.007, -.012, .002), (0, -.026, .002))]).material_index = SLATE
lathe(bm, q, [(0, .010), (.005, .008)], CORAL, (None, CORAL), 14)
finish(bm, "Finder_Needle", pivot)
base = face.to_3x3()
animate(pivot, "Dial_Search", "rotation_euler", [(f, (base @ Matrix.Rotation(math.radians(d), 3, "Z")).to_euler("XYZ"))
                                                  for f, d in ((1, 0), (14, 38), (28, -30), (40, 16), (50, -8), (60, 0))])
finish_tool(root, "Breathfinder", ((0, .045, .10), (0, 1, 0)), ((0, -.02, .09), (.22, .15, .33)),
            [("Grip_Off", (.09, -.02, .13), (0, -1, 0)), ("Sensor", (0, -.085, .115), (0, -1, 0))])
tools.append((root, "breathfinder.glb", "Dial_Search", 60))

for root, path, _, _ in tools:
    if wanted("glb"):
        renamed = []                                  # exported names stay plain; Blender would add .001 to repeats
        for ob in root.children_recursive:
            plain = ob.name.split(".")[0]
            if plain != ob.name:
                other = bpy.data.objects.get(plain)
                other.name = "hold_" + plain
                renamed.append((ob, other, plain))
                ob.name = plain
        export(path, root)
        for ob, other, plain in renamed:
            ob.name = plain + "_b"
            other.name = plain

# ---------------------------------------------------------------- renders
stage = Stage(lens=70)
stage.studio(False)
scene.frame_start, scene.frame_end = 1, 60
if wanted("19_equipment"):
    only("Head_Unfold")
    scene.frame_set(30)
    for (root, *_), (loc, rot) in zip(tools, (((0, 0, .56), (12, 0, 90)), ((-.10, 0, .16), (0, 0, 90)), ((.62, .05, .06), (0, 0, 24)))):
        root.location, root.rotation_euler = loc, tuple(math.radians(v) for v in rot)
    pts = corners([o for r, *_ in tools for o in visible_meshes(r)])
    stage.floor.rotation_euler.z = math.atan2(-1, .12) + math.pi / 2
    stage.frame_up((.12, -1, .22), (-.5, -1, .8), (.6, .9, .5), pts, .06)
    stage.shoot("19_equipment")
if wanted("20_equipment_held") and os.path.exists(os.path.join(HERE, "hallin_crew.blend")):
    for root, *_ in tools:
        root.location, root.rotation_euler = (0, 0, 0), (0, 0, 0)
    import hallin
    only("Head_Unfold")
    scene.frame_set(30)
    figures = []
    for i, (root, *_) in enumerate(tools):
        with bpy.data.libraries.load(os.path.join(HERE, "hallin_crew.blend")) as (src, dst):
            dst.objects = [n for n in src.objects if not n.startswith(("Camera", "Key", "Rim", "Fill", "StudioFloor", "Glow"))]
        for ob in dst.objects:
            scene.collection.objects.link(ob)
        fig = hallin.Figure("held", [])
        fig.arm = next(o for o in dst.objects if o.type == "ARMATURE")
        for t in fig.arm.animation_data.nla_tracks:
            t.mute = True
        side = hallin.side
        d_r, spot, tilt = ((0, -.35, -.94), Vector((-.10, -.44, 1.18)), (30, 0, 24)) if i == 0 else \
            ((0, -.45, -.89), Vector((-.155, -.36, 1.32)), (0, 0, 0)) if i == 1 else ((0, -.5, -.86), Vector((-.18, -.46, 1.30)), (0, 0, 0))
        turn = Matrix.Rotation(math.radians(tilt[2]), 4, "Z") @ Matrix.Rotation(math.radians(tilt[0]), 4, "X")
        root.matrix_world = Matrix.Translation(spot) @ turn
        bpy.context.view_layer.update()
        off = next(o for o in root.children if o.name.startswith("Grip_Off")).matrix_world.translation.copy()
        spec = hallin.standing()
        reach = hallin.PALM * .78


        def hold(tag, at, fingers, palm):
            f, p = Vector(fingers).normalized(), Vector(palm).normalized()
            p = (p - f * p.dot(f)).normalized()
            spec["arm_" + tag] = (at - f * reach - p * .048, side(tag, (.7, .5, -.7)), f, p)
            spec["curl_" + tag] = 78


        if i == 0:
            shaft = (off - spot).normalized()         # both hands close on the shaft from its sides, square to it
            ahead = Vector((0, -1, -.6))
            ahead = (ahead - shaft * ahead.dot(shaft)).normalized()
            hold("R", spot, ahead, (1, 0, 0))
            hold("L", off, ahead, (-1, 0, 0))
        elif i == 1:
            hold("R", spot + Vector((0, .02, -.04)), (.25, -1, -.15), (1, .1, 0))
            hold("L", off, (-.25, -1, .05), (-1, .1, 0))
        else:
            hold("R", spot, (.25, -1, -.05), (1, .1, 0))
        fig.pose(spec)
        x = (i - 1) * 1.35
        fig.arm.location.x += x
        root.matrix_world = Matrix.Translation((x, 0, 0)) @ root.matrix_world
        figures += [o for o in dst.objects if o.type == "MESH"]
    stage.floor.rotation_euler.z = math.atan2(-1, .30) + math.pi / 2          # sweep square to the camera
    stage.frame_up((.30, -1, .10), (-.5, -1, .7), (.6, .9, .5), [Vector((x, y, z)) for x in (-1.9, 1.9) for y in (-.8, .3) for z in (0, 2.05)], .06)
    stage.shoot("20_equipment_held")
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "equipment.blend"))
print("BUILD OK done")
