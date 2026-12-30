"""Source parts and spec of the Oshene people kit: uniform with role colors, field outfit, gear, faces and head cloths.

Run: python ../tools/run_blender.py build_people_kit.py
Writes people-kit/parts/*.glb and people-kit/spec.json. Then build the kit itself:
     python ../tools/run_blender.py ../tools/people_kit.py people-kit/spec.json
Everything is modelled in the crew member's own space: meters, feet on the origin, facing -Y.
"""
import json
import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_character as crew
import build_civilians as civ
import build_ship as kit
from build_character import NECK_AT, TAU, TORSO, Figure, mirrored, surf
from build_civilians import TRUNK, cloth, ring_band, skin, sleeve, strip, widen

KIT = os.path.join(kit.HERE, "people-kit")
PARTS = os.path.join(KIT, "parts")


def save(objects, name):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objects:
        o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=os.path.join(PARTS, name + ".glb"), export_format="GLB", use_selection=True, export_apply=False, export_animations=False)
    print("PART FILE", name, sum(kit.triangles([o]) for o in objects if o.type == "MESH"), "triangles", flush=True)


def lighten(body, target, keep_mats=(), keep_heights=()):
    """A lighter copy of the clothes, so that a person with face, cloth and gear stays under 40,000 triangles. Hands keep their shape,
    and so does cloth of the named materials or between the given heights, where one layer lies close over another."""
    have = kit.triangles([body])
    if have <= target:
        return
    keep = {g.index for g in body.vertex_groups if g.name.startswith(("hand", "finger", "thumb"))}
    close = {i for p in body.data.polygons if body.data.materials[p.material_index].name.split(".")[0] in keep_mats for i in p.vertices}
    close |= {v.index for v in body.data.vertices if any(a < v.co.z < b for a, b in keep_heights)}
    loose = body.vertex_groups.new(name="loose")
    for v in body.data.vertices:
        loose.add([v.index], 0 if v.index in close else 1 - min(1, sum(g.weight for g in v.groups if g.group in keep)), "REPLACE")
    bpy.context.view_layer.objects.active = body
    if "custom_normal" in body.data.attributes:
        body.data.attributes.remove(body.data.attributes["custom_normal"])
    m = body.modifiers.new("Lighten", "DECIMATE")
    m.ratio, m.vertex_group, m.vertex_group_factor, m.use_symmetry = target / have, "loose", 40, False
    bpy.ops.object.modifier_move_to_index(modifier="Lighten", index=0)
    bpy.ops.object.modifier_apply(modifier="Lighten")
    body.vertex_groups.remove(body.vertex_groups["loose"])
    body.data.set_sharp_from_angle(angle=math.radians(42))


def save_rig(rig, name, target, **keep):
    lighten(rig.bodies[0], target, **keep)
    save([rig.arm, *rig.arm.children_recursive], name)


def uniform():
    """The crew coat, with collar and cuffs in the color of the work, and up to three rank strokes on the left chest."""
    fig = Figure(crew.crew_materials() + [cloth("Role cloth", (.5, .45, .36))])
    crew.dressed(fig, accent=6)
    crew.hands(fig, crew.SKIN)
    rig = fig.build("Uniform")
    for i in range(3):
        f = Figure([crew.crew_materials()[crew.GOLD]])
        z = 1.500 - .017 * i
        loops = []
        for a in kit.span(31, 45, 6):
            t = math.radians(-90 + a)
            loops.append([surf(TORSO, z + dz, t, g) for dz, g in ((-.0028, -.003), (-.0028, .0036), (.0028, .0036), (.0028, -.003))])
        f.loops(loops, 0, ["chest"])
        bar = f.mesh(f"RankBar_{i + 1}")
        rig.skin(bar)
    save_rig(rig, "uniform", 16800, keep_heights=[(1.60, 2)])


FIELD_SHELL = widen([r for r in TORSO if r[0] > .90], 1.06, 1.08)


def field():
    """For long still hours under a low, bright sun: a pale tunic, a canvas vest full of pockets, a shoulder mantle that shades
    the back, loose trousers gathered at the knee, bound shins and broad soles that don't sink into sand."""
    fig = Figure([skin(), cloth("Field tunic", (.60, .53, .41)), cloth("Field canvas", (.30, .225, .145)), cloth("Mantle", (.50, .46, .38), .9),
                  cloth("Field trousers", (.40, .335, .245)), cloth("Shin cloth", (.56, .49, .38)), cloth("Sand boots", (.105, .068, .043), .7), crew.crew_materials()[crew.GOLD]])
    tunic = [(.865, .202, .160, .004), *widen([r for r in TORSO if r[0] > .90], 1.03, 1.05)]
    fig.stack(tunic, 1, TRUNK, sides=48, per=4)
    arms = []
    for tag, sx in (("L", 1), ("R", -1)):
        d, o = sleeve(fig, tag, sx, [(.015, .045, .043), (.06, .050, .047), (.16, .050, .047), (.28, .049, .046), (.335, .050, .048), (.42, .050, .047), (.47, .041, .039), (.655, .033, .030), (.659, .026, .023)], 1)
        arms.append(len(fig.owners) - 1)
        fig.tube(o + d * .455, d, [(0, .038, .036), (.003, .0475, .0450), (.012, .0475, .0450), (.015, .038, .036)], 7, [f"forearm_{tag}"], sides=28, per=1)
        wraps = [(.018 + .0125 * i, .0425 - .0055 * i / 14 + (.0018 if i % 2 else 0), .0400 - .0060 * i / 14 + (.0018 if i % 2 else 0)) for i in range(15)]
        fig.tube(o + d * .455, d, [(.014, .034, .032), *wraps, (.197, .028, .025)], 5, [f"forearm_{tag}"], sides=24, per=1)       # wrists bound against dust
        leg = [f"thigh_{tag}", f"shin_{tag}"]
        fig.stack([(.375, .050, .054, .006), (.385, .066, .072, .006), (.43, .080, .088, .003), (.52, .084, .092, -.001), (.66, .083, .090, .000), (.80, .080, .086, .002), (.93, .078, .084, .003)], 4, leg, x=sx * .099, sides=28, per=2)
        bound = [(.115 + i * .0145, .047 + .010 * i / 18 - (.007 if i < 2 else 0) + (.0025 if i % 2 else 0), .060 + .002 * i / 18 - (.007 if i < 2 else 0) + (.0025 if i % 2 else 0), .009) for i in range(19)]
        fig.stack([(.10, .038, .050, .006), *bound, (.384, .046, .050, .007)], 5, [f"shin_{tag}", f"foot_{tag}"], x=sx * .101, sides=26, per=1)
        fig.stack([(0, .054, .142, -.048), (.004, .058, .147, -.048), (.022, .058, .147, -.048), (.026, .053, .141, -.047)], 6, [f"foot_{tag}"], x=sx * .103, sides=32, per=1)
        fig.stack([(.024, .046, .136, -.047), (.050, .044, .122, -.039), (.080, .043, .090, -.014), (.112, .050, .066, .006), (.138, .050, .063, .008), (.141, .038, .048, .009)], 6, [f"shin_{tag}", f"foot_{tag}"], x=sx * .102, sides=28, per=2)
    vest = []                                                      # open in front: two edges and the tunic between them
    n = 60
    for z, g in [(1.00, -.004), (1.002, .013), *[(z, .013) for z in kit.span(1.03, 1.52, 14)], (1.535, .012), (1.545, -.004)]:
        row = []
        for k in range(n + 1):
            open_ = 13 + 9 * kit.smooth(1.25, 1.54, z)
            a = -90 + open_ + (360 - 2 * open_) * k / n
            edge = min(k, n - k)
            row.append(surf(FIELD_SHELL, z, math.radians(a), g if edge else -.004))
        vest.append(row)
    fig.loops(vest, 2, TRUNK, cap=False, closed=False)
    for a, z0, z1, w in ((-41, 1.02, 1.13, .046), (41, 1.02, 1.13, .046), (-39, 1.21, 1.29, .036), (39, 1.33, 1.41, .036)):
        strip(fig, FIELD_SHELL, [(z, a) for z in kit.span(z0, z1, 5)], w, .024, 2)
        strip(fig, FIELD_SHELL, [(z, a) for z in kit.span(z1 - .012, z1 + .006, 2)], w + .003, .028, 1)
    ring_band(fig, FIELD_SHELL, 1.150, 1.190, .019, 6, sides=56)
    strip(fig, FIELD_SHELL, [(1.152, 0), (1.170, 0), (1.188, 0)], .020, .024, 7)
    low = lambda a: 37 - (21 if math.sin(a) < 0 else 57) * math.sin(a) ** 2
    ply = lambda t: lambda a: (low(a) + (79 - low(a)) * t, .019 + .007 * math.sin(math.pi * t) + .0025 * math.sin(11 * a) * (1 - t))
    fig.drape([0, *arms], (0, .008, 1.50), [lambda a: (low(a) + .9, .012), *[ply(t) for t in kit.span(0, .97, 15)]], 3, 60)
    crew.collar(fig, 1, base=1.660, height=.036, dip=.007, r0=.066, r1=.0425)
    for z0, z1, x in ((1.545, 1.580, -.0045), (1.552, 1.573, .0065)):       # the Order's mark, on the clasp of the mantle
        def stroke(bm, z0=z0, z1=z1, x=x):
            y = surf(TORSO, (z0 + z1) / 2, math.radians(-90), .040).y
            kit.box(bm, (x - .0026, y - .004, z0), (x + .0026, y + .020, z1), 7)
        fig.hard(stroke, ["chest"])
    crew.hands(fig, 0)
    save_rig(fig.build("FieldOutfit"), "field", 16000, keep_mats=["Mantle"], keep_heights=[(.09, .16), (.36, .40)])


# ---------------------------------------------------------------- gear, each piece on one bone
def gear_mesh(name, mats, build):
    keep, kit.MATS[:] = list(kit.MATS), mats
    bm = bmesh.new()
    build(bm)
    ob = kit.finish(bm, name, None, bevel=.003)
    kit.MATS[:] = keep
    kit.unwrap(ob)
    save([ob], name)
    bpy.data.objects.remove(ob)


def soft_ring(bm, rows, mat, sides=48):
    """Closed band from (x radius, y radius, z) rows; the last row joins the first."""
    vs = [[bm.verts.new((rx * math.cos(TAU * k / sides), rows_y + ry * math.sin(TAU * k / sides), z)) for k in range(sides)] for rx, ry, z, rows_y in rows]
    for a, b in zip(vs, vs[1:] + vs[:1]):
        for k in range(sides):
            f = bm.faces.new((a[k], a[(k + 1) % sides], b[(k + 1) % sides], b[k]))
            f.material_index, f.smooth = mat, True


def gear():
    canvas, strap, metal, shell = cloth("Gear canvas", (.36, .285, .19)), cloth("Gear strap", (.095, .062, .040), .7), kit.material("Gear metal", (.86, .68, .40), 1.0, .32), kit.material("Gear shell", (.09, .088, .094), .25, .45)
    light, pale = kit.material("Gear light", kit.IVORY_LIGHT, 0, .5, 2.2), cloth("Gear cloth", (.60, .53, .42))
    mats = [canvas, strap, metal, shell, light, pale]
    CANVAS, STRAP, METAL, SHELL, LIGHT, PALE = range(6)
    back = max(surf(FIELD_SHELL, z, math.radians(90), 0).y for z in (1.1, 1.3, 1.5))

    def pack(bm):
        y = back + .030
        kit.box(bm, (-.125, y, 1.06), (.125, y + .105, 1.44), CANVAS)
        kit.box(bm, (-.130, y - .004, 1.375), (.130, y + .112, 1.455), CANVAS)
        kit.box(bm, (-.095, y + .100, 1.09), (.095, y + .135, 1.24), CANVAS)
        for s in (-1, 1):
            kit.box(bm, (s * .070 - .011, y - .006, 1.055), (s * .070 + .011, y + .117, 1.461), STRAP)
            kit.box(bm, (s * .070 - .014, y + .113, 1.335), (s * .070 + .014, y + .121, 1.357), METAL)
        kit.lathe(bm, (-.165, y + .050, 1.010), (.165, y + .050, 1.010), [(0, .010, PALE), (.001, .046, PALE), (.329, .046, PALE), (.330, .010, PALE)], None, 20)      # sleeping mat
        for s in (-1, 1):
            kit.lathe(bm, (s * .095 - .008, y + .050, 1.010), (s * .095 + .008, y + .050, 1.010), [(0, .049, STRAP), (.016, .049, STRAP)], None, 20)
        for i, (dx, dy) in enumerate(((0, 0), (.021, .012), (.004, .024))):                      # folded tripod of the sighting level
            kit.lathe(bm, (.142 + dx, y + .035 + dy, 1.055), (.142 + dx, y + .035 + dy, 1.560), [(0, .005, METAL), (.02, .0085, SHELL), (.46, .0085, SHELL), (.48, .0095, METAL), (.505, .006, METAL)], None, 10)
        for z in (1.13, 1.40):
            kit.box(bm, (.118, y + .020, z), (.176, y + .074, z + .018), STRAP)
        kit.box(bm, (-.090, back - .020, 1.20), (.090, y + .004, 1.40), STRAP)                     # pad against the back

    def belt_kit(bm):
        for a, w, h, m in ((62, .044, .092, CANVAS), (-62, .044, .092, CANVAS), (128, .038, .078, CANVAS)):
            p = surf(FIELD_SHELL, 1.10, math.radians(-90 + a), .020)
            n = Vector((p.x, p.y, 0)).normalized()
            f = Matrix((kit.Vector((-n.y, n.x, 0)), n, Vector((0, 0, 1)))).transposed().to_4x4()
            f.translation = p
            kit.box(bm, (-w, -.012, -h), (w, .034, .040), m, f)
            kit.box(bm, (-w - .003, -.013, .000), (w + .003, .039, .044), m, f)
            kit.box(bm, (-.007, .038, -.010), (.007, .043, .010), METAL, f)
        p = surf(FIELD_SHELL, 1.09, math.radians(-90 - 118), .020)                              # reel of measuring cord
        n = Vector((p.x, p.y, 0)).normalized()
        kit.lathe(bm, p - n * .012, p + n * .040, [(0, .020, SHELL), (.002, .050, SHELL), (.012, .050, SHELL), (.013, .040, PALE), (.036, .040, PALE), (.037, .050, SHELL), (.047, .050, SHELL), (.049, .016, METAL), (.052, .012, METAL)], None, 24)

    def lamp(bm):
        p = surf(FIELD_SHELL, 1.455, math.radians(-90 - 40), .010)
        n = Vector((math.sin(math.radians(-24)), -math.cos(math.radians(24)), 0))
        kit.box(bm, (p.x - .024, p.y - .010, 1.405), (p.x + .024, p.y + .014, 1.500), STRAP)
        kit.lathe(bm, Vector((p.x, p.y, 1.458)) - n * .002, Vector((p.x, p.y, 1.458)) + n * .050, [(0, .018, SHELL), (.006, .025, SHELL), (.036, .027, METAL), (.044, .027, METAL), (.045, .021, LIGHT), (.050, .012, LIGHT)], None, 20)

    def brim(bm):
        z = 1.985                                               # a flat ring of shade; the tall skull stands through it
        soft_ring(bm, [(.050, .066, z + .008, .002), (.0730, .0900, z + .012, .002), (.0760, .0930, z + .004, .002), (.165, .182, z - .014, .000), (.172, .189, z - .019, .000),
                       (.172, .189, z - .024, .000), (.164, .181, z - .020, .000), (.0745, .0915, z - .004, .002), (.0725, .0895, z - .020, .002), (.066, .083, z - .022, .002)], PALE, 40)
        soft_ring(bm, [(.0735, .0905, z - .021, .002), (.0785, .0955, z - .019, .002), (.0785, .0955, z - .006, .002), (.0735, .0905, z - .004, .002)], STRAP, 40)

    def slits(bm):
        z, rx, ry, yc = 1.978, .0700, .0880, .002              # sun slits, pushed up on the forehead between readings
        soft_ring(bm, [(rx - .014, ry - .014, z - .007, yc), (rx + .003, ry + .003, z - .008, yc), (rx + .003, ry + .003, z + .008, yc), (rx - .014, ry - .014, z + .007, yc)], STRAP, 56)
        rows = []
        for i in range(29):
            a = math.radians(-90 - 62 + 124 * i / 28)
            h = .021 * (1 - .55 * abs(i / 14 - 1) ** 3)
            nose = .006 * math.exp(-((i - 14) / 2.5) ** 2)
            rows.append([Vector(((rx + g) * math.cos(a), yc + (ry + g) * math.sin(a), z + q)) for g, q in ((.002, -h + nose), (.011, -h + nose), (.014, 0), (.011, h), (.002, h))])
        kit.ring_loft(bm, rows, [SHELL] * 28)
        for s in (-1, 1):
            for i in range(8):
                a0, a1 = [math.radians(-90 + s * (13 + 4.2 * (i + e))) for e in (0, 1.05)]
                p, q = [Vector(((rx + .0135) * math.cos(a), yc + (ry + .0135) * math.sin(a), z)) for a in (a0, a1)]
                kit.beam(bm, p, q, .0045, METAL)

    for name, f in (("field_pack", pack), ("belt_kit", belt_kit), ("chest_lamp", lamp), ("sun_brim", brim), ("sun_slits", slits)):
        gear_mesh(name, mats, f)


# ---------------------------------------------------------------- the spec
def signs(half, rings):
    """Every face keeps the shallow ear slit and one gold ring per ten years, low enough to move with the neck."""
    return [dict(kind="dots", mat="dark", path=[(93, -3)], size=.0045, tall=.3), *[dict(kind="ring", mat="gold", z=round(half * 1.3 + .0035 + .0057 * i, 4), size=.0016, mirror=False) for i in range(rings)]]


def face(age, rings, build, height, weight=1, half=.150, **head):
    return dict(age=age, weight=weight, build=build, height=height, head=dict(height=half, signs=signs(half, rings), **head))


SLIM, EVEN, WIDE = dict(Slim=[.75, .2], Broad=[0, 0], Curvy=[.1, .1], Belly=[.05, .05]), dict(Slim=[.35, .25], Broad=[.1, .15], Curvy=[.15, .15], Belly=[.1, .1]), dict(Slim=[0, 0], Broad=[.8, .2], Curvy=[0, 0], Belly=[.2, .2])
HIPS, FULL = dict(Slim=[.25, .2], Broad=[0, 0], Curvy=[.85, .15], Belly=[.05, .1]), dict(Slim=[0, 0], Broad=[.35, .2], Curvy=[.25, .2], Belly=[.8, .2])

SPEC = dict(
    species="oshene", name="oshene", base="../oshene_crew.glb", skin=["Oshene skin"], sink=0.0, head=dict(neck_len=.16),
    build=EVEN, height=[.93, 1.04],
    outfits=dict(
        uniform=dict(file="parts/uniform.glb", weight=1, rank_choices=[0, 0, 0, 0, 0, 0, 1, 1, 1, 2],
                     roles=dict(observer=dict(weight=12, dyes={"Role cloth": "bone"}), engineer=dict(weight=8, dyes={"Role cloth": "ochre"}), navigator=dict(weight=6, dyes={"Role cloth": "slate"}),
                                instrument_maker=dict(weight=4, dyes={"Role cloth": "clay"}), physician_gardener=dict(weight=3, dyes={"Role cloth": "moss"}), steward=dict(weight=3, dyes={"Role cloth": "plum"}))),
        field=dict(file="parts/field.glb", weight=1, dyes={"Mantle": ["bone", "ochre", "slate", "clay", "moss"], "Field canvas": ["umber", "drab", "stone"]}),
        resident=dict(file="parts/resident.glb", weight=1, dyes={"Moss tunic": ["moss", "slate", "clay", "plum", "drab"], "Oat knit": ["oat", "bone", "stone"], "Wide trousers": ["umber", "charcoal", "drab"], "Rust sash": ["rust", "ochre", "indigo"]}),
        townsperson=dict(file="parts/townsperson.glb", weight=1, dyes={"Rust coat": ["rust", "indigo", "drab", "ochre", "plum"], "Sand cloth": ["sand", "bone", "stone"], "Dark trousers": ["charcoal", "umber", "slate"]}),
        elder=dict(file="parts/elder.glb", weight=.7, dyes={"Undyed robe": ["oat", "stone", "clay", "slate"], "Night-blue shawl": ["indigo", "charcoal", "moss", "plum"], "Pale trim": ["bone", "sand", "ochre"]})),
    dye_colors=dict(bone=[.60, .55, .45], ochre=[.40, .265, .110], slate=[.120, .148, .190], clay=[.300, .165, .110], moss=[.115, .135, .078], plum=[.135, .076, .108], umber=[.170, .110, .068], drab=[.225, .200, .130],
                    stone=[.33, .31, .28], oat=[.47, .405, .305], charcoal=[.048, .046, .050], rust=[.225, .100, .060], indigo=[.045, .056, .110], sand=[.54, .42, .265]),
    faces=dict(
        even=face("adult", 4, EVEN, [.95, 1.02], width=.072, jaw=.60, mouth=dict(wide=8, smile=.8)),
        broad=face("adult", 3, WIDE, [.96, 1.03], half=.143, width=.0800, jaw=.80, square=2.55, nose=dict(size=.0105, wide=10), mouth=dict(el=-29, wide=11.5, smile=.3, lips=.0016), eyes=dict(az=29, w=.0120, h=.0165, open_up=34)),
        narrow=face("adult", 3, SLIM, [.99, 1.04], half=.160, width=.0650, jaw=.47, square=2.1, nose=dict(size=.0095, wide=6.5, up=11), mouth=dict(el=-29, wide=6.4, smile=.2, lips=.0012), eyes=dict(az=25, w=.0118, h=.0165, slant=7, open_up=32)),
        young=face("young", 2, HIPS, [.93, .99], half=.143, width=.0755, jaw=.58, nose=dict(size=.0065, wide=7.5), mouth=dict(el=-27, wide=8.6, smile=2.8, lips=.0021), eyes=dict(az=28, w=.0145, h=.0225, open_up=46)),
        watcher=face("adult", 5, EVEN, [.95, 1.02], half=.153, width=.0740, jaw=.70, square=2.35, nose=dict(size=.0110, wide=8, up=12), mouth=dict(el=-30, wide=9.6, smile=-1.2, lips=.0011), eyes=dict(az=30, w=.0135, h=.0165, open_up=19, open_down=40)),
        bright=face("adult", 4, HIPS, [.94, 1.0], half=.152, width=.0690, jaw=.52, nose=dict(size=.0075, wide=7), mouth=dict(el=-28, wide=7.8, smile=1.8, lips=.0030), eyes=dict(az=27, w=.0140, h=.0185, slant=-9, open_up=36)),
        old_keeper=face("old", 6, SLIM, [.94, 1.0], .7, half=.158, width=.0680, jaw=.50, crown=.90, nose=dict(size=.0110, wide=7, up=13), mouth=dict(el=-31, wide=9, smile=-.3, lips=.0008), eyes=dict(az=26, w=.0125, h=.0165, open_up=16, open_down=36, slant=-4)),
        old_warm=face("old", 7, FULL, [.93, .98], .7, half=.145, width=.0785, jaw=.74, square=2.4, nose=dict(size=.0105, wide=10.5), mouth=dict(el=-29, wide=11, smile=3.0, lips=.0013), eyes=dict(az=28, w=.0130, h=.0155, open_up=24, open_down=34, slant=-6))),
    hair=dict(
        bare=dict(weight=3.2, hair=None),
        close_cap=dict(weight=1, hair=dict(thick=.0050, front=24, temple=14, side=4, nape=-30)),
        crown_cap=dict(weight=1, hair=dict(thick=.0055, front=54, temple=46, side=10, nape=14)),
        quilted_cap=dict(weight=.9, hair=dict(thick=.0062, front=34, temple=22, side=6, nape=-18, lumps=.42, lump_size=20)),
        knotted_wrap=dict(weight=.9, hair=dict(thick=.0062, front=30, temple=26, side=4, nape=-22, bun=.019, bun_el=-6)),
        tailed_wrap=dict(weight=.9, hair=dict(thick=.0058, front=40, temple=20, side=4, nape=-26, long=.115)),
        sloped_wrap=dict(weight=.8, hair=dict(thick=.0068, front=17, temple=30, side=12, nape=-34))),
    hair_colors=dict(bone=[.56, .50, .41], charcoal=[.050, .048, .053], slate=[.095, .125, .180], rust=[.235, .092, .050], moss=[.110, .130, .070], plum=[.130, .072, .105]),
    face_extras=dict(
        flecks=dict(chance=.30, slot="skin", signs=[dict(kind="dots", mat="skin2", path=p, size=s, tall=.16, mirror=False) for p, s in (([(48, -13), (-57, -9)], .0034), ([(59, -8), (-46, -16), (-66, -15)], .0023))]),
        cheek_shade=dict(chance=.22, slot="skin", signs=[dict(kind="patch", mat="skin2", area=(44, 72, -25, -13), n=2.2, mirror=False)]),
        scar=dict(chance=.12, slot="scar", signs=[dict(kind="band", mat="skin2", path=[(39, -14), (44, -22), (45, -31)], size=.0013, taper=.6, mirror=False)])),
    gear=dict(
        field_pack=dict(file="parts/field_pack.glb", bone="chest", slot="back", not_with=["uniform", "resident", "townsperson", "elder"]),
        belt_kit=dict(file="parts/belt_kit.glb", bone="hips", slot="belt", not_with=["uniform", "resident", "townsperson", "elder"]),
        chest_lamp=dict(file="parts/chest_lamp.glb", bone="chest", slot="chest", not_with=["uniform", "resident", "townsperson", "elder"]),
        sun_brim=dict(file="parts/sun_brim.glb", bone="head", slot="head", hides_hair=True),
        sun_slits=dict(file="parts/sun_slits.glb", bone="head", slot="head", hides_hair=True)),
    groups=dict(
        crew=dict(outfits=dict(uniform=1)),
        away_team=dict(outfits=dict(field=1), gear=dict(belt_kit=.85, field_pack=.6, chest_lamp=.65, sun_brim=.45, sun_slits=.45)),
        civilians=dict(outfits=dict(resident=1, townsperson=1, elder=.7), gear=dict(sun_brim=.12))))


def main():
    os.makedirs(PARTS, exist_ok=True)
    uniform()
    field()
    for name, make in (("resident", civ.resident), ("townsperson", civ.townsperson), ("elder", civ.elder)):
        save_rig(make(), name, 16800, keep_mats=["Night-blue shawl"], keep_heights=[(.34, .46)] if name == "townsperson" else [])
    gear()
    with open(os.path.join(KIT, "spec.json"), "w", encoding="utf-8") as f:
        json.dump(SPEC, f, indent=1)
    print("BUILD OK")


if __name__ == "__main__":
    main()
