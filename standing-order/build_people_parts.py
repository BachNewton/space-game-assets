"""Builds the parts of the Stelk people kit that no other file has: the uniform with loose grade marks, the field outfit and its gear.

Run:  python ../tools/run_blender.py build_people_parts.py          then ../tools/people_kit.py people-kit/spec.json

Writes people-kit/parts/*.glb. Skeleton, weights and cloth helpers come from build_character.py and build_civilians.py.
Field issue: a square-cut canvas jacket, harness, knee plates and laced-up gaiters, the same for everybody. A person is told
apart by the number on chest and back: a row of three by two squares, filled or left empty, as on the station's doors.
"""
import math
import os

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
PARTS = os.path.join(HERE, "people-kit", "parts")
os.makedirs(PARTS, exist_ok=True)
MARK = "# ================================================================ "
exec(open(os.path.join(HERE, "build_civilians.py"), encoding="utf-8").read().split(MARK + "RESIDENT")[0])
CREW = open(os.path.join(HERE, "build_character.py"), encoding="utf-8").read().split(MARK + "CREW")[1].split("rig, body = finish(")[0]


def save(name, objects):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objects:
        o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=os.path.join(PARTS, name + ".glb"), export_format="GLB", use_selection=True, export_animations=False)
    print("PART FILE", name, sum(len(p.vertices) - 2 for o in objects if o.type == "MESH" for p in o.data.polygons), "triangles")


def grades(k, reach):
    """Grade marks as four separate pairs of steel squares on the cuffs: a person of grade 3 shows the first three."""
    V = k["Vector"]
    out = []
    for i in range(4):
        for sx, tag in ((1, "L"), (-1, "R")):
            o, d = V((sx * k["SHOULDER"].x, k["SHOULDER"].y, k["SHOULDER"].z)), V((sx * k["ARM"].x, 0, k["ARM"].z))
            k["block"](o + d * .529 + V((sx * reach, -.0255 + i * .017, 0)), (.005, .0105, .0105), k["STEEL"], [f"forearm_{tag}"], bevel=.001)
        out.append(k["finish"](f"RankBar_{i + 1}", "StelkRig")[1])
    return out


# ================================================================ UNIFORM
K, k = person(.206)
a, b = CREW.index("    for i in range(3):"), CREW.index("    stelk_hand(SKIN, tag, sx)")
exec(CREW[:a] + CREW[b:], k)
rig, body = k["finish"]("StelkOfficial", "StelkRig", skirt=(.98, .80))
save("uniform", [rig, body, *grades(k, .0425)])

# ================================================================ FIELD OUTFIT
JACKET = [(.862, .206, .156, .004), (.90, .206, .156, .004), (.98, .196, .150, .002), (1.06, .188, .146, 0), (1.16, .190, .146, 0), (1.27, .196, .146, 0), (1.36, .202, .142, .002),
          (1.43, .208, .130, .004), (1.462, .208, .108, .006), (1.482, .187, .087, .008), (1.503, .085, .070, .010)]
P = 3.2
PLATE = dict(x=.078, front=(1.305, 1.392), back=(1.315, 1.402))


def paints(K):
    m = K.material
    return dict(canvas=m("Field canvas", (.205, .180, .120), 0, .88), yoke=m("Field yoke", (.062, .070, .048), 0, .85), web=m("Field webbing", (.105, .110, .095), 0, .8), plate=m("Number plate", (.50, .50, .44), 0, .7),
                boot=m("Field boots", (.040, .038, .034), 0, .6), case=m("Issue case", (.085, .096, .064), .1, .6), mark=m("Number mark", (.018, .020, .020), 0, .6), lamp=m("Field lamp", (.82, .90, .42), 0, .3, 3.0))


K, k = person(.206)
c = paints(K)
for shape_ in ("stack", "tube"):              # a person in field issue carries gear as well, so the cloth is built with fewer points
    full = k[shape_]
    setattr(K, shape_, staticmethod(lambda *a, full=full, **q: full(*a, **q | dict(per=min(q.get("per", 3), 2), sides=round(q.get("sides", 24) * .8 / 2) * 2))))
lined(K, K.stack(JACKET, c["canvas"], ["skirt"], sides=44, per=3, power=P), c["boot"])
top = [r for r in JACKET if r[0] > 1.40]
s = K.side_rows(JACKET, 1.405)
K.stack([(1.403, s[1] - .004, s[2] - .004, s[3]), (1.405, s[1] + .004, s[2] + .004, s[3]), *[(z + .003, x + .004, y + .004, q) for z, x, y, q in top[:-1]], (1.507, .088, .073, .010)], c["yoke"], ["skirt"], sides=44, per=2, power=P)
K.cloth_hip(c["canvas"], half=.186, r=.112)
for sx in (-1, 1):
    drape(K, k, [sx * (.094 + .036 * i / 4) for i in range(5)], 1.05, .007, c["web"], ["spine", "chest"], back=1.36)
    strip(K, JACKET, sx * .112 - .018, sx * .112 + .018, 1.05, 1.372, .0075, c["web"], ["spine", "chest"], power=P, n=8, back=True)
    strip(K, JACKET, min(sx * .048, sx * .160), max(sx * .048, sx * .160), .880, .984, .014, c["canvas"], ["skirt"], power=P, n=5)      # square bellows pockets
    strip(K, JACKET, min(sx * .044, sx * .164), max(sx * .044, sx * .164), .958, .990, .018, c["yoke"], ["skirt"], power=P, n=3)
strip(K, JACKET, -.006, .006, 1.05, 1.300, .004, c["mark"], ["spine", "chest"], power=P)
for back, key in ((False, "front"), (True, "back")):
    strip(K, JACKET, -PLATE["x"], PLATE["x"], *PLATE[key], .010, c["plate"], ["chest"], power=P, n=6, back=back)
ring_band(K, JACKET, 1.000, 1.052, .010, c["web"], ["hips", "spine"], power=P)
K.block(K.Vector((0, -.160, 1.026)), (.062, .012, .046), K.STEEL, ["hips", "spine"], bevel=.004)
K.stack([(1.478, .080, .080, .010), (1.500, .077, .078, .010), (1.546, .074, .076, .010), (1.552, .068, .070, .010)], c["yoke"], ["chest", "neck"], sides=32, per=2, power=3.0)
sleeves(K, c["canvas"], end=.552, wide=1.10, flare=1.0, cuff=c["yoke"])
for tag, sx in (("L", 1), ("R", -1)):
    K.stelk_hand(K.SKIN, tag, sx)
legs(K, c["canvas"], c["boot"], wide=1.13)
for tag, sx in (("L", 1), ("R", -1)):
    K.stack([(.095, .052, .060, .010), (.100, .067, .074, .010), (.22, .070, .076, .010), (.365, .074, .079, .006), (.372, .064, .070, .006)], c["web"], [f"shin_{tag}"], x=sx * .106, sides=24, per=2, power=2.5)    # gaiter
    for z in (.15, .235, .32):
        K.stack([(z - .009, .066, .072, .009), (z - .007, .0765, .0825, .009), (z + .007, .0765, .0825, .009), (z + .009, .066, .072, .009)], c["boot"], [f"shin_{tag}"], x=sx * .106, sides=24, per=1, power=2.5)
    K.block(K.Vector((sx * .106, -.080, .475)), (.092, .024, .125), c["yoke"], [f"shin_{tag}"], bevel=.009)
rig, body = K.finish("StelkField", "StelkRig", skirt=(.98, .80))
save("field", [rig, body, *grades(k, .0495)])


# ================================================================ GEAR: loose meshes in the same rest pose
def gear(name, make):
    K, k = person(.206)
    make(K, paints(K))
    rig, ob = K.finish(name, "StelkRig")
    ob.modifiers.clear()
    ob.parent = None
    bpy.data.objects.remove(rig)
    save(name, [ob])


def number(pattern):
    def make(K, c):
        for back, key in ((False, "front"), (True, "back")):
            z0, z1 = PLATE[key]
            for i, on in enumerate(pattern):
                col, row = i % 3, i // 3
                x, z = (col - 1) * .046 * (-1 if back else 1), z1 - .026 - row * .036
                r = .0135 if on == "1" else .0045
                strip(K, JACKET, x - r, x + r, z - r, z + r, .0125, c["mark"], ["chest"], power=P, n=1, back=back)
    return make


def field_case(K, c):
    V, B = K.Vector, ["chest"]
    y = .150 + .058
    K.block(V((0, y, 1.165)), (.262, .112, .232), c["case"], B, bevel=.012)
    for x in (-1, 1):
        for z in (1.060, 1.270):
            K.block(V((x * .118, y + .004, z)), (.036, .114, .030), K.STEEL, B, bevel=.004)
    K.block(V((0, y + .002, 1.215)), (.266, .114, .005), c["mark"], B)
    for x in (-.065, .065):
        K.block(V((x, y + .058, 1.212)), (.026, .010, .034), K.OCHRE, B, bevel=.003)
    K.block(V((0, y + .058, 1.130)), (.120, .006, .070), c["plate"], B, bevel=.002)
    K.block(V((0, y + .012, 1.290)), (.110, .022, .012), K.STEEL, B, bevel=.004)


def belt_pouches(K, c):
    V, B = K.Vector, ["hips"]
    for deg, w, h in ((-52, .060, .082), (-28, .052, .082), (28, .052, .082), (52, .060, .082)):
        t = math.radians(deg)
        _, rx, ry, yc = K.side_rows(JACKET, 1.02)
        s, q = math.sin(t), math.cos(t)
        r = (abs(s / rx) ** P + abs(q / ry) ** P) ** (-1 / P)
        n = V((abs(s / rx) ** (P - 1) / rx * (1 if s > 0 else -1), -abs(q / ry) ** (P - 1) / ry, 0)).normalized()
        turn = K.Matrix.Rotation(math.atan2(n.x, -n.y), 4, "Z")
        p = V((s * r, yc - q * r, 1.020)) + n * .026
        K.block(p, (w, .036, h), c["case"], B, turn)
        K.block(p + n * .003 + V((0, 0, .026)), (w + .004, .037, .034), c["yoke"], B, turn, bevel=.005)
        K.block(p + n * .022 + V((0, 0, .008)), (.014, .005, .016), K.STEEL, B, turn)


def shoulder_lamp(K, c):
    V, B = K.Vector, ["chest"]
    x, z = -.152, 1.405
    _, rx, ry, yc = K.side_rows(JACKET, z)
    y = yc - ry * (1 - (abs(x) / rx) ** P) ** (1 / P)
    K.block(V((x, y - .006, z)), (.050, .030, .072), c["yoke"], B, bevel=.005)
    K.block(V((x, y - .040, z + .010)), (.044, .048, .044), c["case"], B, bevel=.006)
    K.block(V((x, y - .066, z + .010)), (.036, .006, .036), c["lamp"], B, bevel=.002)
    K.block(V((x, y - .040, z + .035)), (.018, .020, .008), K.OCHRE, B, bevel=.002)


def tag_reader(K, c):
    V, B = K.Vector, ["thigh_R"]
    x, y = -.200, .004
    K.block(V((x, y, .765)), (.026, .078, .150), c["yoke"], B, bevel=.006)
    K.block(V((x - .006, y, .820)), (.026, .062, .110), c["case"], B, bevel=.006)
    K.block(V((x - .0195, y, .838)), (.003, .044, .046), c["lamp"], B, bevel=.001)
    K.block(V((x - .0195, y, .795)), (.003, .044, .012), K.OCHRE, B, bevel=.001)
    K.stack([(.720, .080, .092, .002), (.722, .087, .099, .002), (.746, .087, .099, .002), (.748, .080, .092, .002)], c["web"], B, x=-.104, sides=24, per=1, power=2.4)


def sun_hat(K, c):
    """A low square crown under a wide awning with a turned-down edge, and a cloth over the neck. Open below, so no head touches it."""
    B, y = ["head"], .010
    def rings(rows, mat, sides=36):
        """rows: height, half width, half depth, squareness"""
        K.loops_to_skin([[K.Vector((rx * u, y + ry * v, z)) for u, v in (K.rounded(i, sides, n) for i in range(sides))] for z, rx, ry, n in rows], mat, B, cap=False)
    rings([(1.812, .100, .119, 3.6), (1.850, .100, .119, 3.6), (1.876, .097, .116, 3.8), (1.886, .090, .108, 4), (1.888, .045, .054, 4), (1.888, .002, .002, 4)], c["yoke"])
    rings([(1.818, .099, .118, 3.6), (1.812, .150, .172, 6), (1.786, .157, .180, 6), (1.786, .153, .176, 6), (1.807, .147, .169, 6), (1.812, .098, .117, 3.6)], c["canvas"], 40)
    for x in (-1, 1):
        K.block(K.Vector((x * .101, y, 1.838)), (.008, .050, .022), K.STEEL, B, bevel=.002)
    K.block(K.Vector((0, y - .121, 1.842)), (.050, .008, .028), c["plate"], B, bevel=.002)
    loops = []
    for i in range(6):
        z, g = 1.806 - .165 * i / 5, .006 * i / 5
        arc = [math.radians(-60 + 120 * j / 12) for j in range(13)]
        ring = lambda q: [K.Vector(((.106 + g - q) * math.sin(t), y + (.127 + g - q) * math.cos(t), z)) for t in arc]
        loops.append(ring(0) + ring(.004)[::-1])
    K.loops_to_skin(loops, c["canvas"], B)


for n, p in enumerate(("100110", "110010", "011101", "101011", "010111", "111000"), 1):
    gear(f"number_{n}", number(p))
for f in (field_case, belt_pouches, shoulder_lamp, tag_reader, sun_hat):
    gear(f.__name__, f)
print("ALL DONE")
