"""Builds what the people kit needs beyond the crew and civilians: the ring walker's field outfit and five pieces of gear.

Run:  python ../tools/run_blender.py build_kit_parts.py              then people_kit.py on people-kit/spec.json

Writes people-kit/parts/*.glb. Same skeleton as the crew. The outfit is for the ring between Halfword's burning day and its
frozen night: a hip-length quilted wrap, a mantle down the back that is pale inside against heat and dark outside against
being seen, bound sleeves and legs that keep dust out, and soft soles.
"""
import json
import os
HERE = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(HERE, "build_character.py"), encoding="utf8") as f:
    exec(f.read().split("# ======================== SHARED END")[0])
PARTS = os.path.join(HERE, "people-kit", "parts")
os.makedirs(PARTS, exist_ok=True)
MATS = [pmaterial("Selvane skin", skin_of("violet"), 0, .6), pmaterial("Field cloth", (.105, .075, .085), 0, .9), pmaterial("Field lining", (.33, .28, .25), 0, .9),
        pmaterial("Field trousers", (.034, .032, .040), 0, .88), pmaterial("Field wraps", (.19, .18, .18), 0, .9), pmaterial("Field boots", (.045, .032, .030), 0, .75),
        pmaterial("Field clasps", (.26, .25, .28), .8, .5), pmaterial("Lamp glow", (1.0, .30, .42), 0, .5, 1.6)]
SKIN, CLOTH_, LINING, LEGS, WRAPS, BOOT, CLASP, GLOW = range(8)
TRUNK = ["hips", "spine", "chest", "thigh_L", "thigh_R"]
JACKET = [(.830, .190, .148, .005), (.90, .184, .141, .004), (.97, .174, .134, .002), (1.06, .160, .122, 0), (1.12, .154, .117, 0), (1.22, .163, .124, -.002),
          (1.32, .176, .132, -.002), (1.40, .171, .119, .002), (1.445, .146, .099, .008), (1.485, .090, .078, .012), (1.51, .062, .064, .012)]
steps = lambda z0, z1, n: [lerp(z0, z1, i / n) for i in range(n + 1)]
circle = lambda n: [2 * math.pi * i / n for i in range(n)]


def save(name, body, tweak=None):
    rig = make_rig("SelvaneRig")
    ob = body.skin(name, rig, tweak)
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    rig.select_set(True)
    bpy.ops.export_scene.gltf(filepath=os.path.join(PARTS, name + ".glb"), export_format="GLB", use_selection=True, export_animations=False)
    print("PART", name, "tris", triangles([ob]), "size", [round(d, 3) for d in ob.dimensions], "materials", len(ob.data.materials))
    bpy.data.objects.remove(ob)
    bpy.data.objects.remove(rig)


def patch(b, zs, a0, a1, grow, mat, bones, n=24, thick=.007, z_of=None):
    """A closed piece lying on the jacket between two angles (degrees; 270 is the front, 90 the back)."""
    rows = []
    for z in zs:
        at_ = [(math.radians(lerp(a0(z) if callable(a0) else a0, a1(z) if callable(a1) else a1, i / n)), z) for i in range(n + 1)]
        g = grow(z) if callable(grow) else grow
        rows.append([surf(JACKET, zz, a, g) for a, zz in at_] + [surf(JACKET, zz, a, g - thick) for a, zz in at_[::-1]])
    b.loops(rows, mat, bones)


# ================================================================ the outfit
b = Body(MATS)
b.stack(JACKET, CLOTH_, TRUNK, sides=36, per=2)
for z in (.875, 1.115, 1.165, 1.215, 1.265, 1.315, 1.365):                   # quilting, soft and close to the body
    q = at_z(JACKET, z)
    b.stack([(z - .016, q[1] - .002, q[2] - .002, q[3]), (z, q[1] + .0055, q[2] + .0055, q[3]), (z + .016, q[1] - .002, q[2] - .002, q[3])], CLOTH_, TRUNK, sides=32, per=1)
lap = lambda z: lerp(246, 300, min(max((1.47 - z) / .62, 0), 1))             # the closing edge runs from the right of the throat to the left hip
patch(b, steps(.838, 1.495, 14), lap, lambda z: lap(z) + 10, lambda z: .011 if z < 1.44 else lerp(.011, .002, (z - 1.44) / .055), WRAPS, TRUNK, 4)
b.stack([(.985, .172, .133, .002), (.988, .186, .147, .002), (1.030, .181, .142, .001), (1.034, .184, .145, .001), (1.078, .177, .138, 0), (1.081, .160, .123, 0)], WRAPS, ["hips", "spine"], sides=44, per=1)   # broad sash
c = surf(JACKET, 1.033, math.radians(298), .026)
b.block(Matrix.Translation(c) @ Matrix.Rotation(math.radians(28), 4, "Z"), (.046, .022, .062), WRAPS, ["hips", "spine"], .3)
for i, (dx, lo) in enumerate(((-.012, .845), (.016, .875))):                 # the sash's two short ends
    top = c + Vector((dx, -.004, -.02))
    b.loops([[Vector((top.x + s * .013, top.y - .004 * k + t, lerp(top.z, lo, k / 4))) for s, t in ((-1, -.004), (1, -.004), (1, .004), (-1, .004))] for k in range(5)], WRAPS, ["hips", "thigh_L"], smooth=False)

# the folded cowl: a hood worn down, low under the chin and full behind the neck
loops = []
for j in range(10):
    t = 2 * math.pi * j / 10
    lp = []
    for a in circle(32):
        back = max(math.sin(a), 0) ** 1.5
        w, h = .022 + .020 * back, .029 + .014 * back
        r = .080 + .012 * back + w * math.cos(t)
        lp.append(Vector((r * math.cos(a), .010 + r * 1.03 * math.sin(a), 1.507 + .020 * back + h * math.sin(t) + .006 * math.sin(2 * a + .5))))
    loops.append(lp)
b.loops(loops + [loops[0]], CLOTH_, ["chest", "neck"], cap=False)
b.loops([[Vector((x * math.cos(a), .010 + x * 1.03 * math.sin(a), z + .016 * max(math.sin(a), 0) ** 1.5)) for a in circle(28)] for x, z in ((.0575, 1.478), (.0575, 1.520), (.062, 1.531), (.067, 1.520), (.067, 1.478))], LINING, ["chest", "neck"], cap=False)

# the mantle: free of both arms, dark cloth outside, pale lining toward the body
edge = lambda z: lerp(50, 34, min(max((1.44 - z) / .35, 0), 1))
flare = lambda z: lerp(.012, .036, min(max((1.47 - z) / .58, 0), 1)) + (.004 if z < 1.45 else 0)
lift = lambda u: .0045 * math.cos(u * math.pi * 6)                           # shallow folds
for mat, g0, thick in ((CLOTH_, .006, .006), (LINING, 0, .005)):
    rows = []
    for z in steps(.862, 1.490, 10):
        n = 20
        f_ = min(max((1.42 - z) / .3, 0), 1)
        row = []
        for i in range(n + 1):
            u = i / n
            a = math.radians(lerp(edge(z), 180 - edge(z), u))
            row.append((a, flare(z) + g0 + lift(u) * f_, z - (.030 * math.sin(math.pi * u) if z < .87 else 0)))
        rows.append([surf(JACKET, max(zz, .831), a, g) * 1 for a, g, zz in row] + [surf(JACKET, max(zz, .831), a, g - thick) for a, g, zz in row[::-1]])
    b.loops(rows, mat, ["chest", "spine", "hips"])
for sx in (-1, 1):                                                             # what holds it: a clasp and tab on each shoulder
    p = surf(JACKET, 1.462, math.radians(90 - sx * 38), .020)
    b.block(Matrix.Translation(p) @ Matrix.Rotation(math.radians(-sx * 30), 4, "Z") @ Matrix.Rotation(math.radians(-38), 4, "X"), (.036, .013, .026), CLASP, ["chest"], .25)

for tag, sx in (("L", 1), ("R", -1)):
    d, o = side(ARM_DIR, sx), side(SHOULDER, sx)
    arm = [f"shoulder_{tag}", f"upper_arm_{tag}", f"forearm_{tag}"]
    b.tube(o, d, [(-.048, .022, .020), (-.030, .044, .038), (0, .056, .050), (.05, .057, .052), (.14, .053, .050), (.24, .050, .048), (.29, .049, .047), (.33, .047, .044), (.36, .040, .038), (.375, .034, .032)], CLOTH_, arm, per=2)
    b.tube(o, d, [(.340, .037, .035), (.45, .034, .032), (.545, .029, .026), (.556, .024, .021)], WRAPS, arm[2:], per=2)
    for i in range(6):                                                         # bound forearm
        t = .362 + i * .032
        r = lerp(.0385, .0315, i / 5)
        b.tube(o, d, [(t, r - .003, r - .005), (t + .006, r + .0025, r), (t + .022, r + .0018, r - .0008), (t + .029, r - .003, r - .005)], WRAPS, arm[2:], sides=14, per=1)
    selvane_hand(b, tag, sx, SKIN)
    leg = [f"thigh_{tag}", f"shin_{tag}"]
    b.stack([(.355, .050, .055, .005), (.385, .064, .069, .004), (.43, .071, .077, .002), (.51, .070, .077, -.002), (.65, .073, .081, 0), (.79, .073, .084, .002), (.85, .066, .074, .003), (.91, .046, .058, .004)], LEGS, leg, x=sx * .092, sides=18, per=3)
    b.stack([(.085, .044, .056, .010), (.17, .046, .054, .012), (.27, .055, .061, .009), (.37, .060, .066, .004), (.392, .056, .061, .003)], WRAPS, [f"shin_{tag}", f"foot_{tag}"], x=sx * .098, sides=16, per=1)
    for i in range(7):                                                         # bound shins
        z = .105 + i * .040
        q = at_z([(.085, .044, .056, .010), (.17, .046, .054, .012), (.27, .055, .061, .009), (.392, .061, .067, .003)], z + .018)
        b.stack([(z, q[1] - .002, q[2] - .002, q[3]), (z + .006, q[1] + .0045, q[2] + .0045, q[3]), (z + .029, q[1] + .0036, q[2] + .0036, q[3]), (z + .036, q[1] - .002, q[2] - .002, q[3])], WRAPS, [f"shin_{tag}"], x=sx * .098, sides=16, per=1)
    b.stack([(0, .046, .122, -.043), (.010, .050, .128, -.043), (.026, .049, .126, -.042), (.048, .046, .112, -.034), (.074, .045, .084, -.014), (.100, .046, .062, .008), (.118, .045, .058, .010)], BOOT, [f"shin_{tag}", f"foot_{tag}"], x=sx * .098, sides=22, per=2)


def hem(co, bones, w):
    if "hips" in bones and "thigh_L" in bones and "thigh_R" not in bones:      # the sash ends lie on the left thigh when seated
        k = min(max((1.005 - co.z) / .08, 0), 1)
        w["hips"], w["thigh_L"] = 1 - k, k
    elif "thigh_L" in bones and "hips" in bones:
        pull = min(max((.965 - co.z) / .10, 0), 1) if co.y < 0 else min(max((.95 - co.z) / .19, 0), 1) * .5
        for n in ("thigh_L", "thigh_R"):
            w[n] *= pull


save("ringwalker", b, hem)

# ================================================================ gear
OUTER = [(z, rx + (.045 if .85 < z < 1.45 else .03), ry + .045, y) for z, rx, ry, y in JACKET]
b = Body(MATS)                                                                  # a flat, quiet pack that lies on the mantle
C = ["chest"]
back = lambda z: max(surf(JACKET, z, math.radians(90), flare(z) + .012).y, .125)
rows = []
for z, w, deep, inset in ((1.075, .085, .050, .010), (1.090, .108, .078, 0), (1.20, .116, .088, 0), (1.33, .112, .082, 0), (1.395, .100, .064, 0), (1.410, .078, .036, .008)):
    y0 = back(z) + inset
    c_ = .022
    rows.append([Vector(p) for p in ((-w, y0, z), (w, y0, z), (w, y0 + deep - c_, z), (w - c_, y0 + deep, z), (-w + c_, y0 + deep, z), (-w, y0 + deep - c_, z))])
b.loops(rows, WRAPS, C, smooth=False)
y1 = back(1.2)
b.block(Matrix.Translation((0, y1 + .096, 1.175)), (.150, .034, .110), CLOTH_, C, .25)        # outside pocket and the flap over it
b.block(Matrix.Translation((0, y1 + .099, 1.225)), (.156, .036, .026), LEGS, C, .3)
b.block(Matrix.Translation((0, y1 + .119, 1.212)), (.020, .008, .026), CLASP, C, .25)
b.tube(Vector((-.128, y1 + .050, 1.056)), X, [(0, .030, .030), (.004, .036, .036), (.252, .036, .036), (.256, .030, .030)], LINING, C, wide=Y, sides=18, per=1)     # rolled heat sheet
for x in (-.075, .075):
    b.tube(Vector((x - .008, y1 + .050, 1.056)), X, [(0, .0375, .0375), (.016, .0375, .0375)], LEGS, C, wide=Y, sides=18, per=1)
for sx in (-1, 1):                                                              # straps over the shoulders and round to the back
    pts = []
    for ang, z in ((90, 1.39), (74, 1.435), (52, 1.468), (20, 1.480), (-14, 1.462), (-38, 1.425), (-48, 1.36), (-44, 1.28), (-32, 1.21), (-10, 1.165), (22, 1.145), (52, 1.13)):
        a = math.radians(ang)
        g = .013 + (flare(z) + .010 if ang > 34 else .006 * (ang > 10))
        p = surf(JACKET, z, a, g)
        pts.append(Vector((sx * abs(p.x) if ang != 90 else sx * .055, p.y, p.z)))
    loops = []
    for i, p in enumerate(pts):
        tan = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        out = Vector((p.x, p.y - .004, .06 if i < 5 else 0)).normalized()
        out = (out - tan * out.dot(tan)).normalized()
        wide = tan.cross(out)
        loops.append([p + wide * (s * .016) + out * t for s, t in ((-1, -.005), (1, -.005), (1, .004), (-1, .004))])
    b.loops(loops, LEGS, C, smooth=False)
save("day_pack", b)

b = Body(MATS)                                                                  # three pouches on a second, narrow belt
H = ["hips"]
b.stack([(.940, .184, .144, .003), (.943, .194, .154, .003), (.968, .192, .152, .003), (.971, .180, .140, .003)], LEGS, H, sides=44, per=1, cap=False)
for ang, w, h in ((226, .056, .078), (250, .062, .088), (318, .050, .080)):
    a = math.radians(ang)
    p = surf(JACKET, .93, a, .036)
    m = Matrix.Translation((p.x, p.y, .915)) @ Matrix.Rotation(a + math.pi / 2, 4, "Z")
    b.block(m, (w, .038, h), BOOT, H, .22)
    b.block(m @ Matrix.Translation((0, -.003, h * .30)), (w + .006, .042, h * .42), LEGS, H, .22)
    b.block(m @ Matrix.Translation((0, -.025, h * .10)), (.012, .006, .018), CLASP, H, .25)
save("belt_pouches", b)

b = Body(MATS)                                                                  # a lamp under a hood: it lights the ground ahead and nothing else
p = surf(JACKET, 1.418, math.radians(311), .012)
m = Matrix.Translation(p) @ Matrix.Rotation(math.radians(41), 4, "Z")
b.block(m @ Matrix.Translation((0, .004, 0)), (.040, .016, .066), LEGS, C, .2)
f_ = m.to_3x3() @ Vector((0, -.94, -.34))
q = m @ Vector((0, -.006, .012))
b.tube(q, f_, [(0, .014, .014), (.006, .021, .021), (.040, .023, .023), (.044, .019, .019)], CLASP, C, wide=(m.to_3x3() @ X), sides=16, per=1)
b.tube(q + f_ * .0435, f_, [(0, .0175, .0175), (.003, .014, .014)], GLOW, C, wide=(m.to_3x3() @ X), sides=16, per=1)
b.block(m @ Matrix.Translation((0, -.036, .040)) @ Matrix.Rotation(math.radians(14), 4, "X"), (.056, .062, .007), CLASP, C, .3)
save("hooded_lamp", b)

b = Body(MATS)                                                                  # a hard case for samples, strapped to the right thigh
T_ = ["thigh_R"]
x = -.092
for z in (.590, .675):
    b.stack([(z - .010, .072, .081, .001), (z - .009, .080, .089, .001), (z + .009, .080, .089, .001), (z + .010, .072, .081, .001)], LEGS, T_, x=x, sides=24, per=1, cap=False)
m = Matrix.Translation((x - .092, 0, .632))
b.block(m, (.034, .082, .150), CLASP, T_, .2)
b.block(m @ Matrix.Translation((-.018, 0, .030)), (.008, .060, .036), LEGS, T_, .2)
for y in (-.016, 0, .016):
    b.block(m @ Matrix.Translation((-.018, y, -.036)), (.007, .009, .044), LINING, T_, .2)
save("sample_case", b)

# the shade cap must clear every face in the kit wearing the haircut that goes under it
spec = json.load(open(os.path.join(HERE, "people-kit", "spec.json"), encoding="utf-8"))
base = dressed("selvane", "violet")
probe = build_head("selvane", base, clips=False)
K_ = (CROWN - CHIN) / (max(v.co.z for v in probe.data.vertices) + base["head"]["height"])
MID = CHIN + base["head"]["height"] * K_
bpy.data.objects.remove(probe)
cloud = []
for f in spec["faces"].values():
    s = dict(base, head=dict(base["head"]))
    for part in (f["head"], dict(hair=spec["hair"]["cropped"]["hair"], ears=None)):
        for k, v in part.items():
            old = s["head"].get(k)
            s["head"][k] = {**old, **v} if isinstance(v, dict) and isinstance(old, dict) else v
    ob = build_head("selvane", s, clips=False)
    up = MID + (s["head"]["height"] - base["head"]["height"]) * K_
    cloud += [(v.co.x * K_, v.co.y * K_ + .004, v.co.z * K_ + up) for v in ob.data.vertices]
    bpy.data.objects.remove(ob)
cloud = np.array(cloud)
AX, top = .012, cloud[:, 2].max()
ang_ = np.arctan2(cloud[:, 1] - AX, cloud[:, 0])
rad_ = np.hypot(cloud[:, 0], cloud[:, 1] - AX)


def skull(a, z):
    """How far the widest head and haircut of the kit reaches at this height and direction."""
    near = (np.abs(cloud[:, 2] - z) < .010) & (np.abs((ang_ - a + np.pi) % (2 * np.pi) - np.pi) < .22)
    return float(rad_[near].max()) if near.any() else .03


N = 36
low = lambda a: MID + .062 + .014 * -math.sin(a) - .030 * max(math.sin(a), 0)        # above the brows in front, lower behind
b = Body(MATS)
HD = ["head"]
ring = lambda u, g: [(lambda a, z: Vector(((skull(a, z) + g) * math.cos(a), AX + (skull(a, z) + g) * math.sin(a), z)))(a, lerp(low(a), top - .012, u)) for a in circle(N)]
outer, inner = [], []
for u in (0, .18, .38, .58, .76, .90):
    outer.append(ring(u, .0085 + .016 * u ** 1.6))
    inner.append(ring(u, .0040))
crown = [Vector((v.x * k, AX + (v.y - AX) * k, top + h)) for k, h in ((.80, .0035), (.45, .0055), (.04, .006)) for v in outer[-1]]
b.loops(inner[::-1] + outer + [crown[i * N:(i + 1) * N] for i in range(3)], CLOTH_, HD, cap=False)
b.loops([[Vector((v.x + n_.x * g, v.y + n_.y * g, v.z + dz)) for v in ring(0, .0085) for n_ in [Vector((v.x, v.y - AX, 0)).normalized()]] for g, dz in ((-.003, .002), (.0035, .002), (.0035, .024), (-.003, .024), (-.003, .002))], WRAPS, HD, cap=False)
rows = []                                                                        # short stiff brim, dipping a little at the front
for i in range(21):
    a = math.radians(lerp(206, 334, i / 20))
    z = low(a) + .005
    r0, reach = skull(a, z) + .004, .050 * math.sin(math.pi * i / 20) ** .55
    e_ = Vector((math.cos(a), math.sin(a), 0))
    p0, p1 = Vector((0, AX, z)) + e_ * r0, Vector((0, AX, z - .012 * reach / .05)) + e_ * (r0 + .006 + reach)
    rows.append([p0, p1, p1 + Z * .005, p0 + Z * .007])
b.loops(rows, LEGS, HD, smooth=False)
rows = []                                                                        # neck curtain behind, clear of the ears
for i in range(17):
    a = math.radians(lerp(38, 142, i / 16))
    e_ = Vector((math.cos(a), math.sin(a), 0))
    line = []
    for z, g in ((low(a) + .010, .009), (low(a) - .030, .013), (MID - .030, .014), (MID - .072, .012)):
        r = max(skull(a, zz) for zz in (z, z + .012, z + .024)) + g
        line.append(Vector((0, AX, z)) + e_ * (r + .002 * math.cos(i * 1.6)))
    rows.append(line + [p - e_ * .004 for p in line[::-1]])
b.loops(rows, LINING, HD)
save("shade_cap", b)
# the town coat as made is heavier than a kit part may be, so the kit gets a lighter copy
bpy.ops.object.select_all(action="DESELECT")
bpy.ops.import_scene.gltf(filepath=os.path.join(HERE, "civilians", "selvane_townsperson.glb"), bone_heuristic="BLENDER")
for o in [o for o in bpy.context.selected_objects if o.type == "MESH" and not o.data.shape_keys and len(o.data.polygons) > 5000]:
    m = o.modifiers.new("Lighter", "DECIMATE")
    m.ratio = .90
    bpy.context.view_layer.objects.active = o
    while o.modifiers[0] != m:
        bpy.ops.object.modifier_move_up(modifier=m.name)
    bpy.ops.object.modifier_apply(modifier=m.name)
    print("PART town coat tris", triangles([o]))
bpy.ops.export_scene.gltf(filepath=os.path.join(PARTS, "townsperson.glb"), export_format="GLB", use_selection=True, export_animations=False)
print("BUILD OK")
