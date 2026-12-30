"""Builds the clothes and gear that spec.json puts together. Run before tools/people_kit.py.

Run:  blender --background --factory-startup --python build_parts.py
Writes parts/<name>.glb: the crew uniform with rank lines, the three civilian outfits, the field outfit and the gear.
Everything stands on the crew's own skeleton (build_character.py), metres, feet on the origin, facing -Y.

field   the handed-down coat: a wrap coat closed across the body, re-cut from cloth that earlier owners wore, with an
        oiled yoke and sash in the role color, patched elbows and hem, and wrapped shins for wet quays and canal steps
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SET = os.path.dirname(HERE)
sys.path.insert(0, SET)
sys.path.insert(0, os.path.join(SET, "..", "tools"))
sys.dont_write_bytecode = True
import bpy
from mathutils import Matrix, Vector

import lorune_head
import movement

BODY = open(os.path.join(SET, "build_character.py"), encoding="utf8").read()
PEOPLE = open(os.path.join(SET, "build_civilians.py"), encoding="utf8").read()
RULE = "# " + "-" * 64 + " "


def section(text, start, stop):
    a = text.index(start)
    return compile(text[a:text.index(stop, a)], "section", "exec")


SETUP = compile(BODY[:BODY.index(RULE + "clothing")], "build_character.py", "exec")
FOLD = section(BODY, RULE + "clothing", "stack(COAT, DEEP")
COLLAR = section(BODY, "loops = []                                                                # soft cream collar", "# affiliation mark")
EMBLEM = section(BODY, "# affiliation mark", RULE + "arms, hands, legs")
LIMBS = section(BODY, RULE + "arms, hands, legs", RULE + "mesh, armature")
RIG = section(BODY, RULE + "mesh, armature", RULE + "animation")
HELP = section(PEOPLE, "LAP = [", "for WHO, ONE in")
FIELD_COAT = [(.62, .176, .103, -.011), (.72, .177, .108, -.007), (.82, .170, .118, -.001)]   # cut close behind, so it lies under a seated person
GROW = .014                                        # how far the field coat stands off the tunic under it


def save(path, objects):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objects:
        o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_animations=False, export_apply=False, export_skins=True)


def add_uvs(me):
    """Texture coordinates in metres, laid on from the side each face looks to, so cloth pictures keep one scale."""
    uv = me.uv_layers.new(name="UVMap")
    for p in me.polygons:
        n = [abs(x) for x in p.normal]
        a, b = ((1, 2), (0, 2), (0, 1))[n.index(max(n))]
        for i in p.loop_indices:
            c = me.vertices[me.loops[i].vertex_index].co
            uv.data[i].uv = (c[a], c[b])


def triangles(o):
    return sum(len(p.vertices) - 2 for p in o.data.polygons)


def lighten(o, target):
    """Takes triangles away where the surface is flattest."""
    n = triangles(o)
    if n > target:
        m = o.modifiers.new("Fewer", "DECIMATE")
        m.ratio = target / n
        o.modifiers.move(len(o.modifiers) - 1, 0)
        bpy.context.view_layer.objects.active = o
        bpy.ops.object.modifier_apply(modifier="Fewer")
        o.data.shade_smooth()
        o.data.set_sharp_from_angle(angle=math.radians(46))
    print("PART", o.name, n, "->", triangles(o), flush=True)


def rank_lines(rig, grow):
    """One to four short copper lines on the right breast, like lines of writing."""
    copper = material("Rank copper", (.50, .245, .135), .9, .35)
    out = []
    for i in range(4):
        w, n = .0175 - .0025 * (i % 2), 6
        a0 = math.radians(-90 - 43)
        rows = []
        for h, g in ((-.0028, -.004), (-.0024, .0022), (.0024, .0022), (.0028, -.004)):
            rows.append([surf(COAT, 1.222 - i * .0115 + h, a0 + (w - .0175) / .15 + (k / n * 2 - 1) * w / .15, grow + g) for k in range(n + 1)])
        v = [p for r in rows for p in r]
        f = [(r * (n + 1) + k, r * (n + 1) + k + 1, (r + 1) * (n + 1) + k + 1, (r + 1) * (n + 1) + k) for r in range(3) for k in range(n)]
        f += [tuple(r * (n + 1) + k for r in ((0, 1, 2, 3) if k else (3, 2, 1, 0))) for k in (0, n)]
        me = bpy.data.meshes.new(f"RankBar_{i + 1}")
        me.from_pydata(v, [], f)
        me.materials.append(copper)
        add_uvs(me)
        o = bpy.data.objects.new(me.name, me)
        bpy.context.collection.objects.link(o)
        o.vertex_groups.new(name="chest").add(range(len(v)), 1.0, "REPLACE")
        o.parent = rig
        o.modifiers.new("Armature", "ARMATURE").object = rig
        out.append(o)
    return out


# ---------------------------------------------------------------- outfits taken from the finished people
for OUTFIT, SOURCE, TARGET in (("uniform", "lorune_crew.glb", 16500), ("apron", "civilians/lorune_resident.glb", 17500),
                             ("letterboat", "civilians/lorune_townsperson.glb", 18500), ("robe", "civilians/lorune_elder.glb", 17500)):
    exec(SETUP)
    bpy.ops.import_scene.gltf(filepath=os.path.join(SET, SOURCE), bone_heuristic="BLENDER")
    rig = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    rig.animation_data_clear()
    rig.data.pose_position = "REST"
    keep = [o for o in bpy.data.objects if o.type == "MESH" and o.find_armature() and not o.data.shape_keys]
    lighten(keep[0], TARGET)
    if OUTFIT == "uniform":
        bpy.context.view_layer.update()
        keep += rank_lines(rig, .0165)
    save(os.path.join(HERE, "parts", OUTFIT + ".glb"), [rig, *keep])


# ---------------------------------------------------------------- the field outfit
def begin():
    """A fresh scene with the crew's measurements and the field coat's outline."""
    exec(SETUP, globals())
    exec(HELP, globals())
    globals()["COAT"] = FIELD_COAT + [r for r in COAT if r[0] > .83]
    exec(FOLD, globals())
    globals()["skirt_weights"] = lap_weights


begin()
for i, name, col in ((1, "Field coat", (.115, .105, .070)), (2, "Field tunic", (.075, .080, .062)), (3, "Field collar and soles", (.56, .49, .36)), (4, "Field trousers", (.055, .050, .045))):
    MATS[i].name = name
    MATS[i].node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*col, 1)
MATS += [material("Field role cloth", (.105, .150, .052), 0, .55), material("Handed-down cloth", (.36, .25, .13))]
ROLE, OLD = 6, 7
hem = FIELD_COAT[0][0]
inside = [[surf(COAT, hem + h, 2 * math.pi * k / 36, -.007) for k in range(36)] for h in (.16, .08, .02, .002)]
outside = [[Vector((rx * math.cos(2 * math.pi * k / 36), yc + ry * math.sin(2 * math.pi * k / 36), z)) for k in range(36)] for z, rx, ry, yc in catmull(COAT, 2)]
skin(inside + outside, DEEP, skirt_weights)

shift = lambda z: 42 * smooth(1.20, .98, z)                    # the closing edge runs from the throat to the left hip
gap = lambda z: .8 + 15 * smooth(1.18, 1.33, z) + 5 * smooth(.92, .70, z)
stand_off = lambda z: GROW + .004 * smooth(.95, .72, z)
loops = []
for i in range(23):
    z = lerp(.675, 1.335, i / 22)
    angs = [math.radians(-90 + shift(z) + lerp(gap(z), 360 - gap(z), k / 36)) for k in range(37)]
    loops.append([surf(COAT, z, a, stand_off(z)) for a in angs] + [surf(COAT, z, a, stand_off(z) - .009) for a in reversed(angs)])
skin(loops, MOSS, skirt_weights)
for side, low in ((1, 1.175), (-1, .680)):                     # bound edges: the upper one all the way down
    zs = [lerp(low, 1.333, k / (6 if side > 0 else 13)) for k in range(7 if side > 0 else 14)]
    way = [(z, math.radians(-90 + shift(z) + side * gap(z))) for z in zs]
    strap([surf(COAT, z, a, stand_off(z) + .003) for z, a in way], .009, .004, OLD, [face_of(z, a) for z, a in way])
loops = []                                                     # oiled yoke over shoulders and upper back
for i, (z, g) in enumerate(((1.232, .0145), (1.232, .021), (1.245, .0225), (1.275, .0225), (1.305, .0225), (1.328, .0225), (1.336, .0205), (1.336, .0145))):
    angs = [math.radians(-90 + lerp(gap(z) + 9, 351 - gap(z), k / 34)) for k in range(35)]
    loops.append([surf(COAT, z, a, g) for a in angs] + [surf(COAT, z, a, .0125) for a in reversed(angs)])
skin(loops, ROLE, skirt_weights)
exec(COLLAR)
ring(1.030, .027, .0215, ROLE, skirt_weights, sides=36)        # sash, tied over the closing edge
knot = math.radians(-90 + shift(1.03))
blob(surf(COAT, 1.030, knot, .031), (.017, .012, .021), ROLE, skirt_weights)
for k in (-1, 1):
    ends = [(1.022, knot + k * .02), (.97, knot + k * .07), (.91, knot + k * .10), (.86, knot + k * .11)]
    strap([surf(COAT, z, a, .027) for z, a in ends], .011, .003, ROLE, [face_of(z, a) for z, a in ends])
blob(surf(COAT, 1.030, knot, .043), (.008, .005, .008), COPPER, skirt_weights)
on = lambda z, a, g: surf(COAT, z, a, g)
for z0, z1, half, centre in ((.70, .82, 13, 205), (.86, .95, 10, 158), (1.09, 1.19, 11, 118)):      # patches from earlier coats
    panel(on, z0, z1, lambda z, h=half: h, lambda z: stand_off(z) + .0045, OLD, skirt_weights, steps=4, across=5, centre=centre, thick=.006)
exec(EMBLEM)
exec(LIMBS)
for tag, sx in (("L", 1), ("R", -1)):
    o, d, palm = FRAMES[tag]
    tube(o, d, [(.215, .0440, .0430), (.222, .0465, .0455), (.262, .0465, .0455), (.300, .0465, .0455), (.307, .0440, .0430)], OLD, [f"upper_arm_{tag}", f"forearm_{tag}"], per=1)
    rows = []                                                  # shin wraps, wound from the boot to the knee
    for k in range(13):
        z = .235 + k * .0165
        r = .0555 + .0020 * (k % 2) + .003 * smooth(.24, .42, z)
        rows.append((z, r, r * 1.10, lerp(.008, .001, k / 12)))
    stack(rows, OLD, [f"thigh_{tag}", f"shin_{tag}"], x=sx * .0885, sides=20, per=1)
exec(RIG)
bars = rank_lines(arm, GROW + .0025)
lighten(body, 15600)
path = os.path.join(HERE, "parts", "field.glb")
face, _ = lorune_head.fit(arm, "mid")                       # only to measure the movement by; the kit has its own heads
save(path, [arm, body, face, *bars])
movement.build(path, path, dict(stride=1.04, cadence=.88, hem_fix=.6, sole_fix=1))


# ---------------------------------------------------------------- gear, in place on the body
def rounded(center, size, mat, turn=0, n=20, power=.45):
    """A soft box: a pack, a pouch."""
    m = Matrix.Translation(center) @ Matrix.Rotation(turn, 4, "Z")
    w, d, h = (s / 2 for s in size)
    rows = []
    for z, k in ((-1, .80), (-.92, .95), (-.78, 1), (.78, 1), (.92, .95), (1, .80)):
        a = [2 * math.pi * j / n for j in range(n)]
        rows.append([m @ Vector((w * k * math.copysign(abs(math.cos(q)) ** power, math.cos(q)), d * k * math.copysign(abs(math.sin(q)) ** power, math.sin(q)), z * h)) for q in a])
    skin(rows, mat, None)


def gear(name, make):
    begin()
    MATS[:] = [material(n, *c) for n, c in (("Pack cloth", ((.17, .135, .080), 0, .8)), ("Gear strap", ((.050, .042, .036), 0, .7)), ("Gear copper", ((.50, .245, .135), .9, .35)),
                                            ("Lamp glass", ((.80, .74, 1.0), 0, .3)), ("Roll cloth", ((.50, .42, .30), 0, .85)))]
    b = MATS[3].node_tree.nodes["Principled BSDF"]
    b.inputs["Emission Color"].default_value, b.inputs["Emission Strength"].default_value = (.80, .74, 1, 1), 3
    make()
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.set_sharp_from_angle(angle=math.radians(46))
    for m in MATS:
        me.materials.append(m)
    add_uvs(me)
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    print("GEAR", name, triangles(o), flush=True)
    save(os.path.join(HERE, "parts", name + ".glb"), [o])


CLOTH_, STRAP_, METAL_, GLASS_, ROLL_ = range(5)


def sling(path, half=.010, lift=.030):
    way = [(z, math.radians(a)) for z, a in path]
    strap([surf(COAT, z, a, lift) for z, a in way], half, .003, STRAP_, [face_of(z, a) for z, a in way])


def pack():
    back = surf(COAT, 1.12, math.pi / 2, .020).y
    rounded(Vector((0, back + .055, 1.125)), (.27, .115, .25), CLOTH_)
    rounded(Vector((0, back + .062, 1.232)), (.25, .118, .055), STRAP_)                          # the flap
    rounded(Vector((0, back + .121, 1.085)), (.17, .040, .13), CLOTH_)                           # a flat pocket for a folder
    tube(Vector((-.155, back + .055, .962)), X, [(0, .030, .030), (.004, .037, .037), (.306, .037, .037), (.31, .030, .030)], ROLL_, None, wide=Y, sides=14, per=1)
    for x in (-.085, .085):
        tube(Vector((x - .009, back + .055, .962)), X, [(0, .0395, .0395), (.018, .0395, .0395)], METAL_, None, wide=Y, sides=14, per=1)
    for e in (-1, 1):
        sling([(z, -90 + e * a) for z, a in ((1.075, 64), (1.13, 44), (1.19, 28), (1.26, 27), (1.31, 37), (1.333, 60), (1.335, 90), (1.325, 120), (1.28, 142), (1.20, 152))])


def case():
    """A sealed scroll case, slung across the back."""
    a, b = Vector((-.135, .150, .985)), Vector((.125, .152, 1.235))
    d, n = (b - a).normalized(), (b - a).length
    tube(a, d, [(0, .024, .024), (.006, .033, .033), (.03, .033, .033), (n / 2, .033, .033), (n - .03, .033, .033), (n - .006, .033, .033), (n, .024, .024)], CLOTH_, None, sides=16, per=1)
    for t in (.02, n / 2 - .01, n - .045):
        tube(a + d * t, d, [(0, .0355, .0355), (.024, .0355, .0355)], METAL_, None, sides=16, per=1)
    sling([(1.03, -165), (1.06, -135), (1.12, -112), (1.19, -88), (1.26, -62), (1.31, -45), (1.334, -20), (1.334, 10), (1.315, 34), (1.28, 44), (1.245, 49), (1.215, 52)])


def lamp():
    p = surf(COAT, 1.288, math.radians(-90 + 31), .040)
    tube(p + Vector((0, .026, .010)), Vector((.10, -1, -.10)), [(0, .010, .010), (.005, .0165, .0165), (.040, .0165, .0165), (.046, .0195, .0195), (.054, .0195, .0195)], STRAP_, None, wide=X, sides=14, per=1)
    q = p + Vector((0, .026, .010)) + Vector((.10, -1, -.10)).normalized() * .053
    tube(q, Vector((.10, -1, -.10)), [(0, .0155, .0155), (.004, .0150, .0150), (.006, .009, .009)], GLASS_, None, wide=X, sides=14, per=1)
    rounded(p + Vector((0, .012, -.012)), (.022, .040, .020), METAL_, n=10)


def pouches():
    for a, w in ((-148, .075), (-32, .065)):
        p = surf(COAT, 1.0, math.radians(a), .043)
        n = face_of(1.0, math.radians(a))
        turn = math.atan2(n.y, n.x) + math.pi / 2
        rounded(p, (w, .040, .085), CLOTH_, turn, n=16)
        rounded(p + Z * .024 + n * .0025, (w + .005, .042, .040), STRAP_, turn, n=16)
        blob(p + Z * .010 + Vector((n.x, n.y, 0)).normalized() * .024, (.006, .006, .006), METAL_, None)


for name, make in (("pack", pack), ("case", case), ("lamp", lamp), ("pouches", pouches)):
    gear(name, make)
print("PARTS OK")
