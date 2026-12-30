"""Builds the Rimewatch deep-cold field outfit and the kit's gear: field.glb and gear_*.glb, on the crew's skeleton.

The home moon's surface kills in minutes, and a watch party walks out to people who can't walk back. So: a quilted suit with mittened
gloves, a sleeveless storm shell with a rolled hood, a chest harness to clip a line to, gaiters and broad snow boots.
Queue:  python ../../tools/run_blender.py build_field.py
"""
import math
import os
import sys

FOLDER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(FOLDER))
import bpy
from mathutils import Matrix, Vector
from clothes import *
from hallin import *
from kit import fresh, material

ROT = lambda deg, axis="X": Matrix.Rotation(math.radians(deg), 4, axis)
AT = lambda *p: Matrix.Translation(p)
SHELL = [(z, rx, ry, y) for z, rx, ry, y in shaped(.865, 1.07)]


def save(fig, name):
    fig.build(skirt=(1.05, .86))
    bpy.ops.object.select_all(action="DESELECT")
    for ob in (fig.arm, *fig.pieces):
        ob.select_set(True)
    bpy.ops.export_scene.gltf(filepath=os.path.join(FOLDER, "parts", name + ".glb"), export_format="GLB", use_selection=True, export_animations=False)
    print("BUILD OK", name, "triangles", fig.triangles())


def ribbon(fig, pts, outs, wide, thick, mat, bones):
    """Webbing through points, flat side facing along `outs`."""
    pts, loops = [Vector(p) for p in pts], []
    for i, p in enumerate(pts):
        t = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        o = Vector(outs[i])
        o = (o - t * o.dot(t)).normalized()
        s = t.cross(o)
        loops.append([p + s * x + o * y for x, y in ((-wide, -thick), (-wide * .9, thick), (wide * .9, thick), (wide, -thick))])
    fig.loops(loops, mat, bones, smooth=False)


# ---------------------------------------------------------------- the outfit
fresh(3)
CLOTH, STORM, FLEECE, WEB, GLOVE, BOOT, MARK, METAL = range(8)
fig = Figure("HallinField", [material("Quilted suit", (.125, .125, .135), 0, .9), material("Storm shell", (.62, .30, .06), 0, .7), material("Fleece lining", (.60, .50, .38), 0, .95),
                             material("Webbing", (.050, .047, .050), 0, .8), material("Mitten leather", (.17, .095, .055), 0, .75), material("Snow boots", (.035, .032, .032), .05, .6),
                             material("Coral band", (.58, .070, .050), 0, .7), material("Worn steel", (.30, .30, .31), .85, .45)])
fig.stack(SHELL, STORM, SKIRT, sides=44, per=2, square=SQ)
fig.loops(around(SHELL, [(.857, -.012), (.859, .006), (.88, .009), (.905, .007), (.912, -.002)]), WEB, SKIRT, cap=False)
for z in (1.262, 1.300):                              # two reflective bars, seen from any side in blowing snow
    fig.loops(around(SHELL, [(z - .011, -.002), (z - .009, .005), (z + .009, .005), (z + .011, -.002)]), MARK, ["spine", "chest"], cap=False)
front = [surf(SHELL, z, math.radians(-90), .001, SQ) for z in (.90, 1.02, 1.14, 1.26, 1.38, 1.48, 1.56)]
fig.loops([[p + Vector((x + .045, y, 0)) for x, y in ((.030, .012), (.026, -.010), (-.026, -.010), (-.030, .012))] for p in front], STORM, SKIRT)       # flap set off to one side
for z in (.98, 1.12, 1.40):                           # toggles big enough for mittens
    p = surf(SHELL, z, math.radians(-90 + 14), .012, SQ)
    fig.tube(p - Vector((.030, 0, 0)), (1, 0, .0), [(0, .006, .006), (.006, .011, .011), (.054, .011, .011), (.060, .006, .006)], WEB, ["spine", "chest"] if z > 1.1 else SKIRT, sides=10, per=1)
fig.loops(around(SHELL, [(1.060, .000), (1.063, .018), (1.107, .018), (1.110, .000)]), WEB, ["hips"], cap=False)
p = surf(SHELL, 1.085, math.radians(-90), .022, SQ)
fig.box(AT(*p), (.075, .018, .060), METAL, ["hips"], .004)
for s in (-1, 1):                                     # chest harness: over the shoulders to a ring at the breastbone
    path = [(1.385, 7), (1.43, 18), (1.49, 29), (1.545, 36), (1.59, 42)]
    ribbon(fig, [surf(SHELL, z, math.radians(-90 + s * a), .010, SQ) for z, a in path], [(s * math.sin(math.radians(a)), -math.cos(math.radians(a)), .25) for _, a in path], .021, .006, WEB, ["chest"])
    path = [(1.375, 5), (1.36, 22), (1.355, 42), (1.36, 62), (1.37, 82), (1.38, 110), (1.38, 145), (1.38, 183)]
    ribbon(fig, [surf(SHELL, z, math.radians(-90 + s * a), .009, SQ) for z, a in path], [(s * math.sin(math.radians(a)), -math.cos(math.radians(a)), 0) for _, a in path], .021, .006, WEB, ["chest"])
fig.ring(AT(*surf(SHELL, 1.375, math.radians(-90), .024, SQ)) @ ROT(90), .030, .0075, METAL, ["chest"], 20, 8)
# hood: rolled down into a deep soft ring, fuller behind
m = AT(0, .020, 1.600) @ ROT(10)
fig.ring(m, .136, .047, STORM, ["chest", "neck"], 32, 10, .98)
fig.ring(m @ AT(0, -.006, .014), .104, .032, FLEECE, ["chest", "neck"], 32, 8, .98)
fig.blob((0, .165, 1.540), (.170, .066, .100), STORM, ["chest"], ROT(-18), 20)
for tag in "LR":
    d, o = side(tag, ARM_DIR), side(tag, SHOULDER)
    arm = [f"shoulder_{tag}", f"upper_arm_{tag}", f"forearm_{tag}"]
    rows = [(-.085, .045, .040), (-.055, .074, .068), (0, .092, .084)]
    for i in range(9):                                # quilted rolls down the sleeve
        q = .030 + i * .060
        r = .096 - i * .0022
        rows += [(q, r - .008, r - .012), (q + .030, r + .003, r - .001)]
    fig.tube(o, d, rows + [(.575, .066, .062), (.60, .050, .046)], CLOTH, arm, sides=18, per=1)
    fig.tube(o, d, [(-.030, .098, .090), (-.026, .110, .101), (.014, .112, .103), (.030, .107, .099), (.034, .088, .080)], STORM, [f"shoulder_{tag}", f"upper_arm_{tag}"], sides=22, per=1)      # shell's armhole
    fig.tube(o, d, [(.490, .060, .056), (.494, .088, .083), (.52, .090, .085), (.585, .076, .070), (.622, .058, .050), (.640, .046, .036)], GLOVE, [f"forearm_{tag}"], sides=20, per=1)       # gauntlet
    fig.tube(o, d, [(.480, .066, .062), (.484, .093, .088), (.504, .094, .089), (.508, .066, .062)], FLEECE, [f"forearm_{tag}"], sides=24, per=1)
    bare_hand(fig, tag, GLOVE)
    x = side(tag, HIP).x
    leg = [f"thigh_{tag}", f"shin_{tag}"]
    rows = [(.36, .078, .084, .008)]
    for i in range(9):                                # slimmer under the shell, so a seated lap stays inside it
        q = .44 + i * .056
        r = .084 + i * .0028 - .010 * max(0, i - 5)
        rows += [(q, r - .006, r + .001, .002), (q + .028, r + .004, r + .012, .002)]
    fig.stack(rows + [(.96, .070, .076, .010), (1.02, .055, .060, .014)], CLOTH, leg, x=x * 1.06, sides=20, per=1)
    fig.box(AT(x * 1.08, -.098, .545) @ ROT(3), (.112, .034, .150), WEB, leg, .014)             # knee pad: they kneel beside people
    fig.stack([(.115, .074, .100, -.002), (.120, .084, .110, -.002), (.20, .083, .094, .008), (.32, .092, .098, .008), (.405, .099, .104, .006), (.410, .080, .086, .006)], STORM, [f"shin_{tag}", f"foot_{tag}"], x=x * 1.10, sides=20, per=2)
    fig.stack([(.392, .088, .094, .006), (.396, .104, .110, .006), (.424, .105, .111, .006), (.428, .082, .088, .006)], WEB, [f"shin_{tag}"], x=x * 1.10, sides=24, per=1)
    fig.stack([(.020, .080, .172, -.046), (.050, .082, .174, -.046), (.085, .079, .156, -.034), (.125, .076, .122, -.010), (.170, .072, .090, .008)], BOOT, [f"shin_{tag}", f"foot_{tag}"], x=x * 1.12, sides=20, per=2)
    fig.stack([(0, .086, .178, -.046), (.005, .093, .186, -.046), (.030, .093, .186, -.046), (.035, .080, .172, -.046)], WEB, [f"foot_{tag}"], x=x * 1.12, sides=24, per=1)
save(fig, "field")

# ---------------------------------------------------------------- gear: each piece rides on one bone
MATS = lambda: [material("Pack canvas", (.20, .19, .165), 0, .9), material("Webbing", (.050, .047, .050), 0, .8), material("Worn steel", (.30, .30, .31), .85, .45), material("Coral band", (.58, .070, .050), 0, .7),
                material("Warm lamp", (1, .72, .42), 0, .5, 2.2, (1, .50, .16)), material("Fleece lining", (.60, .50, .38), 0, .95)]
CANVAS, STRAP, STEEL, CORAL, LAMP, BLANKET = range(6)
BACK = .202


def straps(fig):
    for s in (-1, 1):
        path = [(1.40, 158), (1.49, 146), (1.555, 132)]
        pts = [surf(SHELL, z, math.radians(-90 + s * a), .014, SQ) for z, a in path] + [Vector((s * .172, .030, 1.606)), Vector((s * .178, -.050, 1.590))]
        outs = [(s * .3, 1, .2), (s * .3, .8, .5), (s * .3, .5, .8), (s * .25, 0, 1), (s * .25, -.5, .8)]
        path = [(1.52, 50), (1.44, 48), (1.34, 50), (1.24, 58), (1.17, 76), (1.13, 104), (1.12, 132), (1.12, 152)]
        pts += [surf(SHELL, z, math.radians(-90 + s * a), .018, SQ) for z, a in path]
        outs += [(s * math.sin(math.radians(a)), -math.cos(math.radians(a)), .1) for _, a in path]
        ribbon(fig, pts, outs, .025, .007, STRAP, ["chest"])


fresh(3)
fig = Figure("Pack", MATS())
straps(fig)
fig.box(AT(0, BACK + .075, 1.225), (.340, .170, .400), CANVAS, ["chest"], .040)
fig.box(AT(0, BACK + .172, 1.180), (.240, .060, .230), CANVAS, ["chest"], .022)
fig.box(AT(0, BACK + .080, 1.418), (.350, .182, .050), STRAP, ["chest"], .018)
for x in (-.095, .095):
    fig.box(AT(x, BACK + .080, 1.225), (.030, .186, .412), STRAP, ["chest"], .008)
fig.box(AT(0, BACK + .206, 1.215), (.070, .010, .070), CORAL, ["chest"], .003)
fig.tube((-.225, BACK + .080, .975), (1, 0, 0), [(0, .050, .050), (.010, .070, .070), (.440, .070, .070), (.450, .050, .050)], BLANKET, ["chest"], sides=20, per=1)       # rolled blanket for whoever they find
for x in (-.120, .120):
    fig.tube((x - .013, BACK + .080, .975), (1, 0, 0), [(0, .066, .066), (.003, .075, .075), (.023, .075, .075), (.026, .066, .066)], STRAP, ["chest"], sides=20, per=1)
save(fig, "gear_pack")

fresh(3)
fig = Figure("RescueFrame", MATS())
straps(fig)
for x in (-.135, .135):                               # carrying frame with a folded stretcher and a coil of line
    fig.tube((x, BACK + .025, .93), (0, 0, 1), [(0, .013, .013), (.54, .013, .013)], STEEL, ["chest"], sides=10, per=1)
for z in (.96, 1.20, 1.43):
    fig.tube((-.135, BACK + .025, z), (1, 0, 0), [(0, .010, .010), (.27, .010, .010)], STEEL, ["chest"], sides=10, per=1)
for x, r in ((-.105, .030), (.105, .030)):
    fig.tube((x, BACK + .085, .90), (0, 0, 1), [(0, r * .7, r * .7), (.012, r, r), (.548, r, r), (.560, r * .7, r * .7)], CORAL, ["chest"], sides=16, per=1)
fig.box(AT(0, BACK + .080, 1.18), (.150, .070, .470), CANVAS, ["chest"], .024)
for z in (1.02, 1.34):
    fig.box(AT(0, BACK + .085, z), (.285, .090, .028), STRAP, ["chest"], .008)
for i in range(4):
    fig.ring(AT(0, BACK + .132 + .012 * (i % 2), 1.18) @ ROT(90) @ ROT(7 * i, "Z"), .084 + .012 * i, .0085, BLANKET, ["chest"], 20, 5, 1.25)
fig.box(AT(0, BACK + .140, 1.300), (.036, .042, .075), STRAP, ["chest"], .006)
save(fig, "gear_rescue_frame")

fresh(3)
fig = Figure("ShoulderLamp", MATS())
p = surf(SHELL, 1.478, math.radians(-90 - 46), .030, SQ)
fig.box(AT(*p) @ ROT(-34, "Z"), (.060, .040, .062), STRAP, ["chest"], .008)
q = p + Vector((-.012, -.026, .012))
fig.tube(q + Vector((0, .020, 0)), (-.10, -1, -.06), [(0, .024, .024), (.010, .034, .034), (.060, .036, .036), (.066, .031, .031)], STEEL, ["chest"], sides=18, per=1)
fig.tube(q + Vector((-.0047, -.0445, -.003)), (-.10, -1, -.06), [(0, .029, .029), (.005, .026, .026)], LAMP, ["chest"], sides=18, per=1)
save(fig, "gear_shoulder_lamp")

fresh(3)
fig = Figure("WristSet", MATS())                      # signal set on the left forearm, over any sleeve
d, o = side("L", ARM_DIR), side("L", SHOULDER)
out = d.cross(Vector((0, 1, 0))).normalized()
out = out if out.z > 0 else -out
f = Matrix((d, Vector((0, 1, 0)), d.cross(Vector((0, 1, 0))))).transposed().to_4x4()
for q in (.385, .445):
    fig.tube(o, d, [(q - .011, .074, .070), (q - .008, .086, .083), (q + .008, .086, .083), (q + .011, .074, .070)], STRAP, ["forearm_L"], sides=22, per=1)
fig.box(AT(*(o + d * .415 + out * .092)) @ f, (.105, .074, .024), STEEL, ["forearm_L"], .006)
fig.box(AT(*(o + d * .415 + out * .1055)) @ f, (.080, .052, .006), LAMP, ["forearm_L"], .002)
save(fig, "gear_wrist_set")

fresh(3)
COAT = [(1.00, .246, .190, .004), (1.14, .238, .183, .002), (1.28, .248, .184, 0)]
fig = Figure("HipKit", MATS())                        # belt with a case and a roll, worn over the uniform coat
fig.loops(around(COAT, [(1.085, .000), (1.088, .013), (1.128, .013), (1.131, .000)]), STRAP, ["hips"], cap=False)
for a, size, mat in ((52, (.115, .060, .125), CANVAS), (-54, (.095, .055, .100), CANVAS)):
    p = surf(COAT, 1.075, math.radians(-90 + a), .038, SQ)
    fig.box(AT(*p) @ ROT(a, "Z"), size, mat, ["hips"], .014)
    fig.box(AT(*(p + Vector((0, 0, size[2] * .36)))) @ ROT(a, "Z"), (size[0] + .008, size[1] + .010, size[2] * .30), STRAP, ["hips"], .008)
p = surf(COAT, 1.10, math.radians(90), .052, SQ)
fig.tube(p - Vector((.115, 0, 0)), (1, 0, 0), [(0, .030, .030), (.008, .044, .044), (.222, .044, .044), (.230, .030, .030)], CANVAS, ["hips"], sides=18, per=1)
for x in (-.06, .06):
    fig.tube(p + Vector((x - .009, 0, 0)), (1, 0, 0), [(0, .042, .042), (.002, .048, .048), (.016, .048, .048), (.018, .042, .042)], CORAL, ["hips"], sides=18, per=1)
save(fig, "gear_hip_kit")
fresh(3)
fig = Figure("StormHood", MATS() + [material("Storm shell", (.62, .30, .06), 0, .7)])     # the shell's hood, raised: worn over close fur
SHELL_H, MID_H = 6, Vector((0, .012, 1.850))


def hoop(y, w, up, down):
    """One upright section of the hood: rounder above, drawn in toward the collar below."""
    out = []
    for k in range(32):
        a = 2 * math.pi * k / 32
        c, z = math.cos(a), math.sin(a)
        out.append(MID_H + Vector((w * c * (1 - .16 * max(0, -z)), y, (up if z > 0 else down) * z)))
    return out


inner = [(.205, .02, .03, .03), (.190, .080, .095, .105), (.150, .125, .150, .170), (.080, .155, .180, .210), (0, .166, .190, .222), (-.080, .160, .184, .215), (-.128, .146, .168, .195)]
outer = [(-.134, .160, .182, .208), (-.080, .177, .201, .230), (0, .183, .207, .238), (.080, .172, .197, .226), (.150, .142, .167, .186), (.200, .096, .110, .120), (.224, .03, .04, .04)]
fig.loops([hoop(*r) for r in inner + outer], SHELL_H, ["head"])
fig.loops([hoop(-.132 - .024 * math.sin(a), .150 - .024 * math.cos(a), .173 - .024 * math.cos(a), .199 - .024 * math.cos(a)) for a in [2 * math.pi * k / 10 for k in range(11)]], BLANKET, ["head"], cap=False)
save(fig, "gear_storm_hood")
print("BUILD OK done")
