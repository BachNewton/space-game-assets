"""Builds three Hallin civilians on the crew's skeleton: civilians/hallin_resident, _townsperson, _elder (.glb), pictures 60 and 61.

The resident grows food and cooks aboard the ship, the townsperson mends heat pipes in First Hearth, the elder teaches.
Their clothes are felt, fleece and knitwear in warm undyed colors. No uniform, rank or emblem.
Queue:  python ../tools/run_blender.py build_civilians.py [resident|townsperson|elder|60|61] [final]
Then run ../tools/movement.py on each .glb with movement.json (the elder with movement_elder.json, the townsperson with movement_townsperson.json).
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.append(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
import bpy
from mathutils import Matrix, Vector
from hallin import *
from clothes import *
from kit import Stage, bring_in, fresh, material, wanted

OUT = os.path.join(HERE, "civilians")
os.makedirs(OUT, exist_ok=True)
def resident():
    """Maren keeps the ship's galley and growing shelves: knitted jumper with the sleeves up, long apron, soft indoor boots."""
    SKIN, KNIT, RIB, APRON, LEG, BOOT = range(6)
    fig = Figure("HallinResident", [material("Skin", (.3, .1, .05), 0, .6), material("Moss knit", (.120, .150, .075), 0, .95), material("Oat knit", (.50, .42, .30), 0, .95),
                                    material("Indigo linen apron", (.055, .080, .135), 0, .9), material("Brown trousers", (.105, .075, .055), 0, .85), material("Felt boots", (.20, .13, .085), 0, .9)])
    body = shaped(.90, .97, .030)
    fig.stack(body, KNIT, TRUNK, sides=48, per=3, square=SQ)
    fig.loops(around(body, [(.892, -.01), (.894, .005), (.915, .008), (.945, .006), (.952, -.002)]), RIB, TRUNK, cap=False)
    for z in (1.445, 1.478):                          # two plain knitted stripes across the yoke
        fig.loops(around(body, [(z - .009, -.003), (z - .007, .004), (z + .007, .004), (z + .009, -.003)]), RIB, ["chest"], cap=False)
    wide = lambda z: 62 - 26 * min(max((z - 1.12) / .22, 0), 1)       # apron: a bib that widens into a skirt round the hips
    flare = body[:0] + [(.60, .262, .222, -.004), (.74, .260, .220, -.006)] + body
    rows = []
    for z in (.60, .68, .76, .84, .92, 1.0, 1.08, 1.16, 1.24, 1.32, 1.385):
        a = wide(z)
        line = [surf(flare, z, math.radians(-90 + a * t / 10), .026, SQ) for t in range(-10, 11)]
        rows.append(line + [surf(flare, z, math.radians(-90 + a * t / 10), .016, SQ) for t in range(10, -11, -1)])
    fig.loops(rows, APRON, SKIRT)
    fig.loops(around(body, [(1.095, -.002), (1.098, .031), (1.128, .031), (1.131, -.002)]), APRON, ["hips", "spine"], cap=False)
    for s in (-1, 1):                                 # straps that run under the collar and down to the waist tie behind
        for path in ([(z, -90 + s * a, .010) for z, a in ((1.365, 33), (1.42, 34), (1.48, 35), (1.53, 36), (1.57, 38), (1.605, 42))],
                     [(z, 90 - s * a, .008) for z, a in ((1.105, 12), (1.20, 18), (1.32, 25), (1.42, 31), (1.50, 36), (1.56, 40), (1.605, 44))]):
            loops = []
            for z, a, lift in path:
                a = math.radians(a)
                p, wide_way = surf(body, z, a, lift, SQ), Vector((-math.sin(a), math.cos(a), 0))
                out = Vector((math.cos(a), math.sin(a), 0))
                loops.append([p + wide_way * x + out * y for x, y in ((-.020, -.014), (-.018, .004), (.018, .004), (.020, -.014))])
            fig.loops(loops, APRON, ["spine", "chest"])
    q = surf(flare, 1.00, math.radians(-90), .029, SQ)
    fig.box(Matrix.Translation(q), (.200, .012, .130), APRON, ["hips"], .004)
    collar(fig, RIB, RIB, .114, .030)
    limbs(fig, KNIT, RIB, LEG, BOOT, RIB, SKIN, 1.0, .24, rolled=True)
    return fig, (.88, .70), dict(tone="russet", chin=1.702, top=1.998, tweaks=dict(width=.087, jaw=.93, nose=dict(size=.0140)))


def townsperson():
    """Osk mends the heat pipes of First Hearth: short padded work jacket, scarf, tool belt and heavy boots."""
    SKIN, JACKET, FLEECE, SCARF, LEG, BOOT, METAL = range(7)
    fig = Figure("HallinTownsperson", [material("Skin", (.195, .15, .125), 0, .6), material("Rust padded cloth", (.30, .105, .045), 0, .85), material("Fleece lining", (.55, .47, .36), 0, .95),
                                       material("Mustard scarf", (.52, .30, .06), 0, .95), material("Canvas trousers", (.165, .150, .115), 0, .9), material("Work boots", (.055, .040, .032), .05, .6),
                                       material("Worn steel", (.30, .30, .31), .85, .45)])
    body = shaped(.93, 1.08)
    k = .010                                          # quilting: shallow rolls all the way round
    rows = [(r[0], r[1] + k * (i % 2), r[2] + k * (i % 2), r[3]) for i, r in enumerate(at_z(body, .93 + (1.46 - .93) * i / 12) for i in range(13))] + [r for r in body if r[0] > 1.47]
    fig.stack(rows, JACKET, TRUNK, sides=48, per=3, square=SQ)
    fig.loops(around(body, [(.922, -.01), (.924, .012), (.945, .017), (.968, .012), (.975, -.002)]), FLEECE, TRUNK, cap=False)
    front = [surf(body, z, math.radians(-90), .010, SQ) for z in (.955, 1.05, 1.15, 1.25, 1.35, 1.46, 1.54, 1.585)]
    fig.loops([[p + Vector((x, y, 0)) for x, y in ((.024, .012), (.021, -.010), (-.021, -.010), (-.024, .012))] for p in front], FLEECE, TRUNK)
    fig.loops(around(body, [(1.045, .002), (1.048, .021), (1.092, .021), (1.095, .002)]), BOOT, ["hips"], cap=False)       # tool belt
    for a, size in ((-90 + 52, (.105, .050, .135)), (-90 - 50, (.120, .055, .110))):
        p = surf(body, 1.015, math.radians(a), .036, SQ)
        fig.box(Matrix.Translation(p) @ Matrix.Rotation(math.radians(a + 90), 4, "Z"), size, BOOT, ["hips"], .012)
    p = surf(body, 1.02, math.radians(-90 + 52), .040, SQ)
    for dx, h, r in ((-.024, .120, .009), (.012, .105, .012)):         # a wrench and a gauge standing in the pouch
        fig.tube(p + Vector((dx, 0, .02)), (0, 0, 1), [(0, r, r), (h - .03, r, r), (h - .025, r * 1.9, r * 1.3), (h, r * 1.7, r * 1.2)], METAL, ["hips"], sides=12, per=1)
    collar(fig, SCARF, SCARF, .130, .046, 1.604)
    end = [surf(body, z, math.radians(-90 + 24), g, SQ) for z, g in ((1.600, .012), (1.57, .024), (1.53, .024), (1.46, .022), (1.38, .021), (1.31, .021), (1.30, .017))]
    fig.loops([[q + Vector((x, y + x * .35, 0)) for x, y in ((.040, .010), (.041, 0), (.034, -.009), (-.034, -.009), (-.041, 0), (-.040, .010))] for q in end], SCARF, ["chest"])
    limbs(fig, JACKET, FLEECE, LEG, BOOT, LEG, SKIN, 1.08, .34)
    return fig, None, dict(tone="slate", hair=(.105, .065, .042), chin=1.700, top=2.020, tweaks=dict(width=.088, jaw=.95, nose=dict(size=.0160)))


def elder():
    """Ilve teaches the ship's children and minds a hearth: long wrap robe, broad knitted stole, slippers with fleece."""
    SKIN, ROBE, SHAWL, SASH, SHOE, FLEECE = range(6)
    fig = Figure("HallinElder", [material("Skin", (.52, .38, .32), 0, .6), material("Plum felt robe", (.135, .050, .075), 0, .95), material("Cream knit stole", (.56, .49, .38), 0, .95),
                                 material("Amber sash", (.50, .22, .05), 0, .85), material("Felt slippers", (.12, .085, .07), 0, .9), material("Fleece lining", (.60, .52, .41), 0, .95)])
    body = [(.62, .258, .206, .005)] + shaped(.70, .97, .018)
    fig.stack(body, ROBE, SKIRT, sides=48, per=3, square=SQ)
    fig.loops(around(body, [(.614, -.012), (.612, .008), (.630, .014), (.660, .012), (.670, -.002)]), FLEECE, SKIRT, cap=False)
    wrap = [surf(body, z, math.radians(-90 + a), .003, SQ) for z, a in ((.68, 14), (.78, 13), (.90, 11), (1.05, 8), (1.20, 4), (1.34, 1), (1.46, 0), (1.57, 0))]
    fig.loops([[p + Vector((x, y, 0)) for x, y in ((.017, .010), (.014, -.007), (-.014, -.007), (-.017, .010))] for p in wrap], FLEECE, SKIRT)
    fig.loops(around(body, [(1.080, -.002), (1.085, .024), (1.092, .027), (1.158, .027), (1.165, .024), (1.170, -.002)]), SASH, ["hips", "spine"], cap=False)
    for q in (-1, 1):                                 # stole: broad, soft, round the neck and tucked under the sash
        loops = []
        for z, a, lift in ((1.605, 44, .016), (1.57, 40, .024), (1.52, 37, .024), (1.44, 34, .022), (1.34, 32, .020), (1.24, 30, .016), (1.18, 28, .012), (1.12, 27, .004)):
            a = math.radians(-90 + q * a)
            p, wide_way, out = surf(body, z, a, lift, SQ), Vector((-math.sin(a), math.cos(a), 0)), Vector((math.cos(a), math.sin(a), 0))
            loops.append([p + wide_way * x + out * y for x, y in ((-.050, -.022), (-.050, -.008), (-.042, .001), (0, .005), (.042, .001), (.050, -.008), (.050, -.022))])
        fig.loops(loops, SHAWL, ["spine", "chest"])
    collar(fig, SHAWL, SHAWL, .128, .045, 1.606)
    limbs(fig, ROBE, FLEECE, ROBE, SHOE, FLEECE, SKIN, .95, .15)
    return fig, (1.05, .82), dict(tone="pale", hair=(.36, .335, .315), chin=1.700, top=1.990, tweaks=dict(width=.081, jaw=.84, brows=dict(el=14.4, thick=2.5, arch=.6), hair=dict(thick=.90)))


PEOPLE = dict(resident=resident, townsperson=townsperson, elder=elder)
for name, make in PEOPLE.items():
    if not wanted(name) and not wanted("glb"):
        continue
    fresh(3)
    fig, skirt, look = make()
    arm = fig.build(skirt=skirt)
    if isinstance(look["tweaks"].get("hair"), dict):                    # a share of the species' own thickness
        from face_species import SPECIES
        look["tweaks"]["hair"] = dict(thick=SPECIES["hallin"]["head"]["hair"]["thick"] * look["tweaks"]["hair"]["thick"])
    talking_head(fig, **look)
    fig.clip("Seated", [(1, seated()), (25, seated(.8, 5)), (45, seated(1.2, 0)), (70, seated(.4, -6)), (91, seated())])
    fig.pose(standing())
    path = os.path.join(OUT, f"hallin_{name}")
    for t in arm.animation_data.nla_tracks:
        t.mute = False
    face_clips(fig, True)
    bpy.ops.object.select_all(action="DESELECT")
    for ob in (arm, *fig.pieces, *fig.nodes):
        ob.select_set(True)
    bpy.context.scene.frame_start, bpy.context.scene.frame_end = 1, 121
    bpy.ops.export_scene.gltf(filepath=path + ".glb", export_format="GLB", use_selection=True, export_animations=True, export_animation_mode="NLA_TRACKS", export_apply=False, export_extras=True)
    write_tones(path + ".glb")
    face_clips(fig, False)
    for t in arm.animation_data.nla_tracks:
        t.mute = True
    fig.pose(standing())
    bpy.ops.wm.save_as_mainfile(filepath=path + ".blend")
    mats = {s.material.name for o in fig.pieces for s in o.material_slots}
    print(f"BUILD OK {name} triangles", fig.triangles(), "materials", len(mats), "OK" if fig.triangles() <= 40000 and len(mats) <= 9 else "OVER")


# ---------------------------------------------------------------- pictures
civ = lambda n: f"civilians/hallin_{n}.blend"
if wanted("60_civilians"):
    import rooms
    fresh(3)
    stage = Stage(lens=70)
    stage.studio(False)
    talk = standing(1, 6)                             # the teacher, telling a story
    talk["arm_R"] = ((-.330, -.380, 1.190), (-.7, .5, -.6), (.10, -.95, .25), (.25, .15, 1))
    rooms.crew((-1.42, .05, 0), 8, standing(0, -6))
    rooms.crew((-.46, 0, 0), 4, standing(1, 5), who=civ("resident"))
    rooms.crew((.52, 0, 0), -4, standing(0, -5), who=civ("townsperson"))
    rooms.crew((1.46, .05, 0), -9, talk, who=civ("elder"))
    stage.person((.05, -1, .07), (-.5, -1, .7), (.6, .9, .5), [Vector((x, y, z)) for x in (-1.9, 1.95) for y in (-.3, .3) for z in (0, 2.03)])
    stage.shoot("60_civilians")
if wanted("61_civilians_home"):                       # the hearth corner of the medical bay, where a friend waits
    import rooms
    fresh(3)
    stage = Stage(lens=24)
    bring_in("long_winter_medical_bay.glb")
    for x, y, z, e, size in ((-1.95, 1.55, 1.35, 22, .25), (0, 1.8, 2.5, 90, .7), (1.4, 4.2, 2.5, 80, .7), (-1.6, 5.2, 2.5, 80, .7), (.4, .5, 2.3, 45, .5)):
        stage.point((x, y, z), e, (1, .80, .60), size)
    for sun in (stage.key, stage.rim, stage.fill):
        sun.data.energy = .02
    stage.cam.data.clip_start = .05
    warm = standing(1, 8)
    warm["head"] = [((1, 0, 0), 8), ((0, 0, 1), 14)]
    for tag, z in (("L", 1.02), ("R", 1.06)):         # hands held out over the hearth
        warm["arm_" + tag] = (side(tag, (.190, -.400, z)), side(tag, (.7, .4, -.6)), side(tag, (-.10, -1, -.05)), side(tag, (0, .05, -1)))
    rooms.crew((-1.95, 2.28, 0), 12, warm, who=civ("resident"))
    rooms.crew((-3.09, 1.62, 0), 90, seated(), who=civ("elder"))
    stage.look_from((1.15, .30, 1.70), (-1.95, 2.0, 1.02), 24)
    stage.shoot("61_civilians_home")
print("BUILD OK done")
