"""Builds the Hallin crew member: hallin_crew.blend, hallin_crew.glb and renders 8 to 11.

Clips Idle, Greeting (cupped hands offered forward) and Seated. Rank is one to four cuff bars, each its own mesh.
Run through the fleet queue:  python ../tools/run_blender.py build_character.py [render numbers] [final]
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from mathutils import Matrix, Vector
from hallin import *
from kit import Stage, corners, fresh, material, wanted

fresh(3)
scene = bpy.context.scene
SKIN, COAT, LINING, TROUSER, BOOT, BAND = range(6)
COAT_SHAPE = [(.70, .262, .205, .004), (.84, .258, .200, .004), (1.00, .246, .190, .004), (1.14, .238, .183, .002), (1.28, .248, .184, 0),
              (1.40, .262, .186, 0), (1.49, .262, .176, .004), (1.555, .222, .150, .010), (1.60, .150, .122, .012), (1.625, .118, .108, .012)]

fig = Figure("HallinCrew", [
    material("Skin", (.12, .05, .025), 0, .6),
    material("Pale grey coat", (.40, .395, .385), 0, .8), material("Fleece lining", (.60, .50, .38), 0, .95),
    material("Slate trousers", (.075, .074, .080), 0, .8), material("Boots", (.030, .026, .025), .1, .5),
    material("Coral band", (.58, .070, .050), 0, .7)])
TRUNK, SKIRT = ["hips", "spine", "chest"], ["hips", "spine", "chest", "thigh_L", "thigh_R"]
SQ = 2.35


def round_loops(rows, square=SQ, sides=48):
    """rows: (z, how far off the coat's surface)."""
    return [[surf(COAT_SHAPE, z, 2 * math.pi * k / sides, g, square) for k in range(sides)] for z, g in rows]


# ---------------------------------------------------------------- coat: one plain insulated shape, one coral band
fig.stack(COAT_SHAPE, COAT, SKIRT, sides=48, per=3, square=SQ)
fig.loops(round_loops([(.694, -.01), (.690, .010), (.705, .018), (.735, .016), (.748, .004)]), LINING, SKIRT, cap=False)
fig.loops(round_loops([(1.255, -.004), (1.258, .007), (1.342, .007), (1.345, -.004)]), BAND, ["spine", "chest"], cap=False)
front = [surf(COAT_SHAPE, z, math.radians(-90), .001, SQ) for z in (.75, .9, 1.05, 1.2, 1.35, 1.48)]     # storm flap down the front
fig.loops([[p + Vector((x, y, 0)) for x, y in ((.034, .012), (.030, -.010), (-.030, -.010), (-.034, .012))] for p in front], COAT, SKIRT)
COLLAR = Matrix.Translation((0, .008, 1.612)) @ Matrix.Rotation(math.radians(7), 4, "X")
fig.ring(COLLAR, .122, .038, COAT, ["chest", "neck"], 40, 14, .98)
fig.ring(COLLAR @ Matrix.Translation((0, 0, .012)), .098, .027, LINING, ["chest", "neck"], 40, 12, .98)      # fleece that meets the neck fur all round
for s in (-1, 1):                                     # quilted pockets
    p = surf(COAT_SHAPE, .92, math.radians(-90 + s * 42), .004, SQ)
    fig.box(Matrix.Translation(p) @ Matrix.Rotation(math.radians(s * 32), 4, "Z"), (.130, .026, .150), COAT, SKIRT, .012)
# emblem: a hexagon of light with a hand's-width gap, always open at the bottom
p = surf(COAT_SHAPE, 1.425, math.radians(-90 + 33), .004, SQ)
badge = Matrix.Translation(p) @ Matrix.Rotation(math.radians(24), 4, "Z") @ Matrix.Rotation(math.radians(-6), 4, "X")
for k in range(6):
    if k != 4:
        a = math.radians(30 + 60 * k)
        fig.box(badge @ Matrix.Rotation(-a, 4, "Y") @ Matrix.Translation((.026, 0, 0)), (.008, .008, .026), BAND, ["chest"], .001, part="Emblem")

for tag in "LR":
    d, o = side(tag, ARM_DIR), side(tag, SHOULDER)
    arm = [f"shoulder_{tag}", f"upper_arm_{tag}", f"forearm_{tag}"]
    fig.tube(o, d, [(-.085, .045, .040), (-.055, .082, .072), (0, .102, .092), (.07, .100, .092), (.18, .088, .083), (.30, .078, .076),
                    (.37, .078, .075), (.48, .072, .069), (.585, .066, .062)], COAT, arm, sides=22, per=3)
    fig.tube(o, d, [(.572, .064, .060), (.576, .077, .073), (.60, .080, .076), (.625, .076, .072), (.630, .055, .050)], LINING, [f"forearm_{tag}"], sides=24, per=2)
    for i in range(4):                                # rank bars above the cuff
        q = .548 - i * .021
        fig.tube(o, d, [(q - .005, .066, .062), (q - .0045, .0735 + .0014 * i, .0705 + .0014 * i), (q + .0045, .0735 + .0014 * i, .0705 + .0014 * i), (q + .005, .066, .062)], BAND, [f"forearm_{tag}"],
                 sides=16, per=1, cap=False, part=f"RankBar_{i + 1}")
    bare_hand(fig, tag, SKIN)
    x = side(tag, HIP).x
    fig.stack([(.32, .072, .078, .010), (.45, .077, .084, .002), (.55, .080, .088, -.002), (.66, .088, .096, .002), (.76, .084, .088, .006), (.88, .082, .084, .010), (1.0, .074, .080, .012)],
              TROUSER, [f"thigh_{tag}", f"shin_{tag}"], x=x * 1.05, sides=24)
    fig.stack([(0, .062, .155, -.045), (.012, .067, .162, -.045), (.040, .067, .160, -.044), (.072, .064, .140, -.032), (.105, .061, .106, -.008),
               (.150, .063, .080, .012), (.24, .070, .076, .012), (.34, .079, .084, .008), (.385, .080, .086, .006)], BOOT, [f"shin_{tag}", f"foot_{tag}"], x=x * 1.10, sides=24, per=3)
    fig.stack([(.372, .078, .084, .006), (.376, .092, .098, .006), (.40, .095, .101, .006), (.424, .090, .096, .006), (.428, .072, .078, .006)], LINING, [f"shin_{tag}"], x=x * 1.10, sides=24, per=2)

arm = fig.build(skirt=(1.05, .84))
head = talking_head(fig, "dark")

# ---------------------------------------------------------------- clips
fig.clip("Idle", [(1, standing()), (31, standing(1.4, 4)), (61, standing(0, 0)), (91, standing(1.4, -5)), (121, standing())])


def cupped(y, z, bow=0):
    """Both hands together palm up, as if carrying an ember out of the wind."""
    out = {"chest": [((1, 0, 0), bow)], "head": [((1, 0, 0), bow * 1.2 + 4)], "curl_L": 24, "curl_R": 24}
    for tag in "LR":
        out["arm_" + tag] = (side(tag, (.090, y, z)), side(tag, (.9, .1, -.6)), side(tag, (-.42, -.9, .10)), side(tag, (-.30, .10, 1)))
    return out


fig.clip("Greeting", [(1, standing()), (22, cupped(-.27, 1.24)), (36, cupped(-.27, 1.25)), (56, cupped(-.47, 1.27, 7)), (78, cupped(-.47, 1.27, 7)), (104, standing())])
fig.clip("Seated", [(1, seated()), (25, seated(.8, 5)), (45, seated(1.2, 0)), (70, seated(.4, -6)), (91, seated())])

for t in arm.animation_data.nla_tracks:
    t.mute = False
bpy.ops.object.select_all(action="DESELECT")
for ob in (arm, *fig.pieces, *fig.nodes):
    ob.select_set(True)
scene.frame_start, scene.frame_end = 1, 121
face_clips(fig, True)
if wanted("glb"):
    bpy.ops.export_scene.gltf(filepath=os.path.join(HERE, "hallin_crew.glb"), export_format="GLB", use_selection=True, export_animations=True,
                              export_animation_mode="NLA_TRACKS", export_apply=False, export_extras=True)
    write_tones(os.path.join(HERE, "hallin_crew.glb"))
face_clips(fig, False)
for t in arm.animation_data.nla_tracks:
    t.mute = True
print("BUILD OK crew triangles", fig.triangles(), "height", round(max(v.z for v in corners(fig.pieces)), 2))

# ---------------------------------------------------------------- renders
stage = Stage(lens=70)
stage.studio()
figure_box = [Vector((x, y, z)) for x in (-.55, .55) for y in (-.3, .3) for z in (0, 2.02)]
key, rim = (-.5, -1.0, .7), (.6, .9, .5)
for name, view, spec, box, wide in (
        ("8_crew_front", (.35, -1, .06), standing(), figure_box, .08), ("9_crew_back", (-.55, 1, .10), standing(), figure_box, .08),
        ("10_crew_face", (.42, -1, .04), standing(), [Vector((x, y, z)) for x in (-.20, .20) for y in (-.15, .15) for z in (1.56, 2.04)], .04),
        ("11_crew_greeting", (.55, -1, .10), cupped(-.47, 1.27, 7), [Vector((x, y, z)) for x in (-.5, .5) for y in (-.7, .2) for z in (0, 2.02)], .04)):
    if wanted(name):
        fig.pose(spec)
        flip = (-1 if name.startswith("9") else 1)
        (stage.person if name[:2] in ("8_", "9_", "11") else stage.frame_up)(view, tuple(c * (flip if i < 2 else 1) for i, c in enumerate(key)), tuple(c * (flip if i < 2 else 1) for i, c in enumerate(rim)), box)
        stage.shoot(name)
if wanted("seat"):                                    # a working check, not a deliverable
    fig.pose(seated())
    stage.person((1, -.75, .45), key, rim, figure_box)
    stage.shoot("check_seated")
fig.pose(standing())
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "hallin_crew.blend"))
print("BUILD OK done")
