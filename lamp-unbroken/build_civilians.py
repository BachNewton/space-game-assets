"""Builds three Amarit civilians on the crew's skeleton and face: a resident of the ship, a townsperson and an elder.

Run:  python ../tools/run_blender.py build_civilians.py
Then: python ../tools/run_blender.py ../tools/movement.py civilians/<file>.glb civilians/<file>.glb civilians/<name>-movement.json

Writes civilians/amarit_resident.glb, amarit_townsperson.glb and amarit_elder.glb with the clips Mouth_Talk and Blink; the movement tool adds the rest.
The body, bones, arms, legs and head come from build_character.py; the clothes, hair, face, build and skin tone are set here.
"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
SOURCE = open(os.path.join(HERE, "build_character.py"), encoding="utf8").read()


def cut(a, b):
    i = SOURCE.index(a)
    return SOURCE[i:SOURCE.index(b, i)]


SETUP = SOURCE[:SOURCE.index("lerp = lambda a, b, u")] + "lerp = lambda a, b, u: a + (b - a) * u\n"
LIMBS = cut("# ---------------------------------------------------------------- arms and hands", "# ---------------------------------------------------------------- head")
HEAD = cut("# ---------------------------------------------------------------- head", "# ---------------------------------------------------------------- mesh, armature, weights")
BIND = cut("# ---------------------------------------------------------------- mesh, armature, weights", "# ---------------------------------------------------------------- animation")

COMMON = '''
SKIRT = ["hips", "spine", "chest", "thigh_L", "thigh_R"]
SIDES = 60
def garment(rows, mat, bones=SKIRT, hem=.012, per=4):
    fine = catmull(rows, per)
    lp = lambda r, g=0.0, dz=0.0: [Vector(((r[1] - g) * math.cos(TAU * k / SIDES), r[3] + (r[2] - g) * math.sin(TAU * k / SIDES), r[0] + dz)) for k in range(SIDES)]
    skin_loops([lp(fine[0], hem, .06), lp(fine[0], hem * .5, .003)] + [lp(r) for r in fine], lambda i, k: mat(rows and fine[max(i - 2, 0)][0], k), bones)
def band(z0, z1, grow, mat, bones, rows):
    skin_loops([[surf(rows, z, TAU * k / SIDES, g) for k in range(SIDES)] for z, g in ((z0, -.004), (z0 + .004, grow), (z1 - .004, grow), (z1, -.004))], mat, bones, cap=False)
def panel(a0, a1, z0, z1, grow, mat, bones, rows, n=12, m=14):
    """A layer of cloth lying on the garment between two angles."""
    ang = [lerp(a0, a1, q / n) for q in range(n + 1)]
    loops = []
    for j in range(m + 1):
        z = lerp(z0, z1, j / m)
        loops.append([surf(rows, z, a, grow) for a in ang] + [surf(rows, z, a, -.002) for a in reversed(ang)])
    skin_loops(loops, mat, bones)
def collar(top, grow, mat):
    """Soft collar that narrows from the shoulders to the neck."""
    loops = []
    for h, g in ((0, .004), (.5, .007), (1, .007), (1.06, .004), (1, 0), (.4, 0)):
        loops.append([Vector(((lerp(.060 + grow, .0440, h) + g) * math.cos(TAU * k / 40), lerp(.011, .019, h) + (lerp(.056 + grow, .0450, h) + g) * math.sin(TAU * k / 40),
                              lerp(1.352, top + .010 * math.sin(TAU * k / 40), h))) for k in range(40)])
    skin_loops(loops, mat, ["chest", "neck"], cap=False)
'''

RESIDENT = '''
wide = [(z, rx * lerp(1.13, 1.0, min(max((z - 1.0) / .28, 0), 1)), ry * lerp(1.17, 1.0, min(max((z - 1.0) / .28, 0), 1)), yc) for z, rx, ry, yc in TORSO]
garment(wide, lambda z, k: LINEN)
front = -math.pi / 2
panel(front - .95, front + .95, .775, 1.03, .010, TERRA, SKIRT, wide)                 # work apron: skirt, bib, one deep pocket
panel(front - .62, front + .62, 1.03, 1.215, .010, TERRA, ["spine", "chest"], wide)
panel(front - .52, front + .52, .845, .935, .017, INDIGO, SKIRT, wide, m=5)
band(1.005, 1.035, .013, GOLD, ["hips", "spine"], wide)
def ribbon(pts, half, mat, bones):
    """A strap of even width lying flat on the garment along (angle, height) points."""
    path = [Vector(p) for p in catmull(pts, 6)]
    at = [surf(wide, z, a) for a, z in path]
    loops = []
    for i, (a, z) in enumerate(path):
        t = (at[min(i + 1, len(at) - 1)] - at[max(i - 1, 0)]).normalized()
        n = (surf(wide, z, a + .02) - surf(wide, z, a - .02)).cross(surf(wide, z + .004, a) - surf(wide, z - .004, a)).normalized()
        w = t.cross(n).normalized()
        loops.append([at[i] + w * q * half + n * g for q, g in ((-1, -.004), (-1, .008), (-.5, .011), (.5, .011), (1, .008), (1, -.004))])
    skin_loops(loops, mat, bones)
for s in (-1, 1):                                # shoulder straps, over the shoulders and crossed behind
    side = [(.62, 1.20), (.70, 1.26), (.82, 1.31), (1.08, 1.340), (1.57, 1.350), (2.10, 1.340), (2.42, 1.31), (2.85, 1.24), (3.38, 1.13), (3.80, 1.03)]
    ribbon([(front + s * a, z) for a, z in side], .0125, TERRA, ["spine", "chest"])
collar(1.392, .006, LINEN)
'''
TOWN = '''
slim = [(z, rx * .95, ry * .95, yc) for z, rx, ry, yc in TORSO]
coat = [(.545, .205, .168, .006), (.64, .197, .158, .005)] + slim
garment(coat, lambda z, k: GOLD if z < .552 else LINEN if 43 <= k < 47 else INDIGO, hem=.014)        # long weather coat, open over a linen shirt
for a in (TAU * 43 / 60, TAU * 47 / 60):
    skin_loops([[surf(coat, z, a - .055, -.002), surf(coat, z, a - .055, .010), surf(coat, z, a + .055, .010), surf(coat, z, a + .055, -.002)] for z in [.56 + .77 * q / 26 for q in range(27)]], TERRA, SKIRT)
band(.990, 1.018, .008, TERRA, ["hips", "spine"], coat)
for q, (g, z) in enumerate(((.008, 1.358), (-.004, 1.379))):                             # thick wool scarf, wound twice
    skin_loops([[Vector(((.063 + g + .019 * math.cos(b)) * math.cos(TAU * k / 40), .019 + (.063 + g + .019 * math.cos(b)) * math.sin(TAU * k / 40), z + .016 * math.sin(b) + .003 * math.sin(TAU * k / 40 * 2 + q)))
                 for k in range(40)] for b in [TAU * j / 12 for j in range(13)]], TERRA, ["chest", "neck"], cap=False)
panel(-1.62, -1.38, 1.12, 1.350, .022, TERRA, ["chest"], coat, n=4, m=6)
'''
ELDER = '''
soft = [(z, rx * lerp(1.06, .97, min(max((z - .95) / .3, 0), 1)), ry * lerp(1.08, .98, min(max((z - .95) / .3, 0), 1)), yc) for z, rx, ry, yc in TORSO]
gown = [(.50, .222, .184, .010), (.60, .211, .172, .008)] + soft
garment(gown, lambda z, k: TERRA if z < .56 else LINEN, hem=.014)
seam([(TAU * k / 60, .566) for k in range(61)], .0030, SKIRT)
band(.985, 1.012, .008, INDIGO, ["hips", "spine"], gown)
for a in (-.42, .42):                            # a long wool stole over the shoulders, clear of the arms
    c = -math.pi / 2 + a
    panel(c - .20, c + .20, .80, 1.338, .013, INDIGO, SKIRT, gown, n=5, m=14)
    panel(c - .20, c + .20, .825, .845, .0155, GOLD, SKIRT, gown, n=5, m=1)
panel(math.pi / 2 - 1.05, math.pi / 2 + 1.05, 1.17, 1.345, .013, INDIGO, ["chest"], gown, n=14, m=5)
band(1.334, 1.352, .015, INDIGO, ["chest"], gown)
collar(1.394, .004, LINEN)
'''

PEOPLE = {
    "resident": dict(clothes=RESIDENT, scale=1.0, tone="night", hairs=None,
                     face={"width": .077, "jaw": .55, "nose": {"wide": 9.2}, "hair": {"thick": .013, "lumps": .8, "lump_size": 30, "bun": 0}}, short=True, legs="INDIGO", sleeve="LINEN", cuff="LINEN", shoe=True,
                     cloth={"Indigo cloth": (.050, .065, .130)}),
    "townsperson": dict(clothes=TOWN, scale=1.045, tone="bronze", hairs=(.050, .022, .012),
                        face={"width": .071, "nose": {"size": .0172}, "brows": {"thick": 2.5}, "hair": {"front": 46, "thick": .012, "bun": .034, "bun_el": 22}}, short=False, legs="BOOT", sleeve="INDIGO", cuff="TERRA", shoe=False,
                        cloth={"Boots": (.085, .052, .030), "Terracotta cloth": (.36, .055, .030)}),
    "elder": dict(clothes=ELDER, scale=.955, tone="pearl", hairs=(.42, .41, .40),
                  face={"jaw": .50, "brows": {"el": 19.5, "thick": 1.4}, "hair": {"front": 55, "temple": 45, "thick": .006, "bun": .023, "bun_el": -14}}, short=False, legs="LINEN", sleeve="LINEN", cuff="INDIGO", shoe=True, cloth={}),
}


def swap(text, a, b):
    assert text.count(a) >= 1, a[:70]
    return text.replace(a, b)


for who, p in PEOPLE.items():
    setup = swap(SETUP, '"gold", {}, None, 1.0', f'{p["tone"]!r}, {p["face"]!r}, {p["hairs"]!r}, {p["scale"]}')
    limbs = swap(LIMBS, "LINEN, [f\"shoulder_{tag}\", *arm])", p["sleeve"] + ", [f\"shoulder_{tag}\", *arm])")
    limbs = swap(limbs, "LINEN if sx > 0 else INDIGO, arm)", p["cuff"] + ", arm)")
    limbs = swap(limbs, "INDIGO, [f\"thigh_{tag}\"", p["legs"] + ", [f\"thigh_{tag}\"")
    if p["short"]:                               # sleeves rolled above the elbow
        limbs = swap(limbs, "(.13, .046, .043), (.22, .044, .041), (UPPER, .043, .041),", "(.13, .046, .043), (.165, .047, .044), (.180, .046, .043)],")
        limbs = swap(limbs, "\n                (.315, .044, .042), (.338, .045, .043)],", "")
        limbs = swap(limbs, "[(.326, .040, .038), (.328, .0485, .0465), (.350, .0490, .0470), (.372, .0480, .0460), (.374, .036, .034)]",
                     "[(.150, .040, .038), (.152, .0505, .0475), (.172, .0510, .0480), (.194, .0500, .0470), (.196, .036, .034)]")
        limbs = swap(limbs, "[(.300, .034, .033), (.36,", "[(.150, .0395, .0375), (.21, .0395, .0375), (UPPER, .0375, .0365), (.300, .0365, .0350), (.36,")
        limbs = swap(limbs, "SKIN, arm[1:] + hand)", "SKIN, arm + hand)")
    if p["shoe"]:                                # soft low shoes under gathered trousers
        limbs = swap(limbs, "BOOT, [f\"shin_{tag}\"", "(lambda i, k: BOOT if i < 17 else " + p["legs"] + "), [f\"shin_{tag}\"")
        limbs = swap(limbs, "(.25, .051, .056, .008), (.300, .055, .060, .005), (.318, .056, .061, .004)]", "(.25, .0455, .0510, .008), (.300, .0475, .0530, .006), (.345, .0482, .0535, .005)]")
    bind = swap(BIND, "mesh = bpy.data.meshes.new(\"AmaritCrew\")", f"mesh = bpy.data.meshes.new(\"Amarit_{who}\")")
    bind = swap(bind, "bpy.data.objects.new(\"AmaritCrew\", mesh)", f"bpy.data.objects.new(\"Amarit_{who}\", mesh)")
    s = p["scale"]
    bind = swap(bind, "eb.head, eb.tail = h, t", f"eb.head, eb.tail = h * {s}, t * {s}")
    bind = swap(bind, "body.parent = arm\n", f"mesh.transform(Matrix.Scale({s}, 4))\nbody.parent = arm\n")
    bind = swap(bind, "Matrix.Translation(pos) @", f"Matrix.Translation(pos * {s}) @")
    ns = {"__file__": os.path.join(HERE, "build_character.py"), "__name__": who}
    exec(compile(setup + COMMON + p["clothes"] + limbs + HEAD + bind, who, "exec"), ns)
    bpy, mesh = ns["bpy"], ns["mesh"]
    for n, c in p["cloth"].items():
        bpy.data.materials[n].node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*c, 1)
    head = ns["head"]
    mesh.calc_loop_triangles()
    head.data.calc_loop_triangles()
    print("BUILD OK", who, "triangles:", len(mesh.loop_triangles) + len(head.data.loop_triangles), "height:", round(max(v.co.z for v in head.data.vertices), 3))
    bpy.ops.object.select_all(action="DESELECT")
    for ob in (ns["arm"], ns["body"], head, *ns["palms"]):
        ob.select_set(True)
    bpy.ops.export_scene.gltf(filepath=os.path.join(HERE, "civilians", f"amarit_{who}.glb"), export_format="GLB", use_selection=True, export_animation_mode="NLA_TRACKS",
                              export_morph=True, export_apply=False, export_optimize_animation_size=False)
    ns["save_tones"](f"civilians/amarit_{who}")
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "civilians", f"amarit_{who}.blend"))
