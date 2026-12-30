"""Builds the sealed suit of the Amarit for work outside the Lamp Unbroken: rigged, animated, true scale.

Run:  python ../tools/run_blender.py build_eva_suit.py [--views 22,24 --draft]

Writes amarit_eva.blend, amarit_eva.glb and renders/22 to 24. The skeleton, proportions, face, hair and pose tools come
straight from build_character.py beside this script, so every crew clip also fits the suit. One bone is added: sun_shield.
Clips, all in place: EVA_Float and EVA_Walk loop, EVA_Reach and Visor_Close play once and can be reversed.
RCS_ empties point -Y along the exhaust. Metres, feet on the origin, facing -Y in Blender (+Z forward in glTF).
"""
import os
import sys

DRAFT = "--draft" in sys.argv
source = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "build_character.py"), encoding="utf8").read()
LINE = "# ---------------------------------------------------------------- "
section = lambda a, b: source[source.index(LINE + a) if a else 0:source.index(LINE + b)]
exec(compile(section("", "tunic"), "character: skeleton and tools", "exec"))

HELM, HR = Vector((0, .024, 1.540)), .185        # helmet sphere: clears the open mouth in front and the hair knot behind
BONES["sun_shield"] = (HELM, HELM + Vector((0, 0, .1)), "chest")
MATS[LINEN].name, MATS[TERRA].name, MATS[INDIGO].name, MATS[BOOT].name = "Suit linen", "Suit terracotta", "Suit indigo joints", "Suit dark metal"
for i, rough in ((LINEN, .62), (TERRA, .62), (INDIGO, .75), (BOOT, .45)):
    MATS[i].node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = rough
MATS[BOOT].node_tree.nodes["Principled BSDF"].inputs["Metallic"].default_value = .5
MATS[EYE] = material("Visor glass", (.75, .82, .90), 0, .04)
p = MATS[EYE].node_tree.nodes["Principled BSDF"]
p.inputs["Alpha"].default_value = .05
MATS[EYE].surface_render_method = "BLENDED"
MATS.append(material("Suit lamps", (1, .62, .32), 0, .4))
p = MATS[8].node_tree.nodes["Principled BSDF"]
p.inputs["Emission Color"].default_value, p.inputs["Emission Strength"].default_value = (1, .56, .24, 1), 5
CLEAR, LAMP, DARK = EYE, 8, BOOT
TRUNK, C, CH = ["hips", "spine", "chest"], TAU, ["chest"]


def box(center, size, mat, bones, rot=None):
    geo = bmesh.ops.create_cube(bm, size=1, matrix=Matrix.Translation(center) @ (rot or Matrix()) @ Matrix.Diagonal((*size, 1)))
    faces = {f for v in geo["verts"] for f in v.link_faces}
    for f in faces:
        f.material_index = mat
    owners.append((geo["verts"], bones))


def ring(center, axis, rows, mat, bones, sides=20):
    """Collar around an axis; rows are (distance, radius)."""
    q = Vector((0, 0, 1)).rotation_difference(Vector(axis)).to_matrix()
    skin_loops([[Vector(center) + q @ Vector((r * math.cos(TAU * k / sides), r * math.sin(TAU * k / sides), t)) for k in range(sides)] for t, r in rows], mat, bones, cap=False)


def pleats(a, b, n, r0, r1, depth):
    """Rows of a bellows joint from a to b."""
    out = []
    for i in range(n * 2 + 1):
        u = i / (n * 2)
        r = lerp(r0, r1, u) - (depth if i % 2 else 0)
        out.append((lerp(a, b, u), r))
    return out


# ---------------------------------------------------------------- torso
SUIT = [(.815, .150, .128, .004), (.86, .170, .145, .004), (.92, .172, .146, .003), (.985, .158, .134, 0), (1.03, .154, .131, 0), (1.12, .168, .140, -.002),
        (1.21, .186, .148, -.002), (1.28, .188, .142, .002), (1.335, .164, .130, .008), (1.375, .128, .118, .014), (1.392, .118, .116, .018)]
SIDES = 48
rows = catmull(SUIT, 3)
skin_loops([[Vector((rx * math.cos(TAU * k / SIDES), yc + ry * math.sin(TAU * k / SIDES), z)) for k in range(SIDES)] for z, rx, ry, yc in rows],
           lambda i, k: INDIGO if 8 <= i < 12 else TERRA if 37 <= k < 45 and 12 <= i < 24 else LINEN, TRUNK)
TORSO[:] = SUIT                                  # surf() and seam() now follow the suit
wrap = lambda z, g: [surf(SUIT, z, TAU * k / SIDES, g) for k in range(SIDES)]
for z0, z1, m in ((.985, 1.035, DARK), (1.168, 1.186, GOLD)):       # waist bearing, gold seam under the chest plate
    skin_loops([wrap(z0, -.004), wrap(z0 + .004, .010), wrap(z1 - .004, .010), wrap(z1, -.004)], m, ["hips", "spine"] if m == DARK else ["spine", "chest"], cap=False)
a0 = TAU * 37 / SIDES
seam([(a0, z) for z in [1.19 + .130 * q / 8 for q in range(9)]], .0038, CH, .006)
for q in range(5):                               # slanted mending stitches, clear of the chest controls
    z = 1.268 + q * .011
    seam([(a0 - .055, z - .006), (a0, z), (a0 + .055, z + .006)], .0017, CH, .007)
for flip in (1, -1):                             # affiliation mark, the same as on the tunic
    seam([(math.radians(-122) + flip * .085 * math.cos(q), 1.285 + flip * .0150 * math.sin(q)) for q in [math.pi * (.12 + .62 * i / 12) for i in range(13)]], .0024, CH, .005)
box(surf(SUIT, 1.225, math.radians(-90), .012), (.105, .034, .060), DARK, CH)        # chest controls
for i, m in enumerate((LAMP, TERRA, GOLD)):
    box(surf(SUIT, 1.225, math.radians(-90), .030) + Vector(((i - 1) * .031, 0, .010)), (.020, .012, .020), m, CH)
box(surf(SUIT, 1.225, math.radians(-90), .030) + Vector((0, 0, -.016)), (.080, .010, .010), LINEN, CH)
for s in (-1, 1):                                # hip bearings, belt loops and the tether ring on her right
    box(Vector((s * .100, -.148, 1.010)), (.030, .022, .070), GOLD, ["hips"])
    ring(Vector((s * .180, -.030, .965)), (0, 1, 0), [(-.006, .026), (.006, .026), (.006, .019), (-.006, .019), (-.006, .026)], DARK, ["hips"], 14)
TETHER = Vector((-.150, -.098, 1.010))
ring(TETHER + Vector((-.012, -.018, 0)), (.3, -.6, .1), [(-.006, .030), (.006, .030), (.006, .021), (-.006, .021), (-.006, .030)], GOLD, ["hips"], 16)

# ---------------------------------------------------------------- arms with the long Amarit forearm
for tag, sx in (("L", 1), ("R", -1)):
    d, o = Vector((sx * ARM_DIR.x, 0, ARM_DIR.z)), Vector((sx * SHOULDER.x, SHOULDER.y, SHOULDER.z))
    arm, hand = [f"upper_arm_{tag}", f"forearm_{tag}"], [f"hand_{tag}"]
    sh = [f"shoulder_{tag}", arm[0]]
    limb = lambda rows, mat, bones, per=1, sides=18: tube(o, d, [(t, r, r * .95) for t, r in rows], mat, bones, sides=sides, per=per)
    limb([(-.062, .030), (-.035, .056), (0, .070), (.035, .071)], INDIGO, sh, 3)
    ring(o + d * .036, d, [(-.004, .066), (0, .078), (.020, .078), (.024, .066)], GOLD, [arm[0]])
    limb([(.055, .066), (.10, .064), (.17, .061)], TERRA if sx > 0 else LINEN, [arm[0]], 2)
    limb([(.04, .060), *pleats(.165, .335, 6, .061, .058, .008)], INDIGO, arm)
    limb([(.330, .054), (.336, .061), (.40, .058), (.47, .051), (WRIST - .042, .046)], LINEN, [arm[1]], 2)
    ring(o + d * (WRIST - .045), d, [(-.002, .042), (0, .054), (.014, .054), (.016, .049), (.022, .049), (.024, .054), (.036, .054), (.038, .042)], lambda i, k: DARK if i in (2, 3, 4) else GOLD, [arm[1], hand[0]])
    tube(o, d, [(WRIST - .015, .036, .032), (WRIST + .015, .036, .027), (WRIST + .050, .043, .0235), (WRIST + .085, .046, .0215), (WRIST + .108, .042, .0165)], TERRA if sx < 0 else INDIGO, hand)
    fingers = [f"hand_{tag}", f"fingers_{tag}", f"fingertips_{tag}"]
    for i, length in enumerate((.080, .091, .087, .070)):
        base = o + d * (WRIST + .094) + Vector((0, -.0330 + i * .0220, 0))
        tube(base, (d + Vector((0, (i - 1.5) * .04, 0))).normalized(), [(0, .0112, .0118), (length * .3, .0110, .0114), (length * .55, .0106, .0108), (length * .9, .0094, .0094), (length, .005, .005)],
             DARK, fingers, sides=8, per=2)
    tube(o + d * (WRIST + .024) + Vector((0, -.026, 0)), (d + Vector((0, -.75, 0))).normalized(), [(0, .0165, .0165), (.03, .0145, .014), (.060, .0122, .0118), (.073, .006, .006)],
         DARK, hand, wide=Vector((0, 1, 0)).cross(d).normalized(), sides=10, per=2)
    out = d.cross(Vector((0, 1, 0))).normalized()
    out = out if out.z > 0 else -out
    if sx > 0:                                   # wrist controls on her left forearm
        basis = Matrix((d, Vector((0, 1, 0)), out)).transposed().to_4x4()
        box(o + d * .42 + out * .060, (.090, .056, .022), DARK, [arm[1]], basis)
        box(o + d * .42 + out * .071, (.060, .036, .008), LAMP, [arm[1]], basis)

    # ------------------------------------------------------------ legs
    thigh, shin, foot = f"thigh_{tag}", f"shin_{tag}", f"foot_{tag}"
    x = sx * .092
    leg = lambda rows, mat, bones, per=1: stack([(z, r, r * 1.06, y) for z, r, y in rows], mat, bones, x=x, sides=20, per=per)
    leg([(.735, .083, .002), (.755, .075, .002), (.775, .087, .002), (.795, .079, .002), (.815, .090, .002), (.835, .080, .002), (.855, .088, .002), (.90, .070, .002)], INDIGO, ["hips", thigh])
    leg([(.565, .074, 0), (.62, .079, 0), (.68, .084, .001), (.745, .086, .002)], LINEN, [thigh], 2)
    ring(Vector((x, .001, .715)), (0, 0, 1), [(-.012, .078), (-.010, .092), (.010, .092), (.012, .078)], GOLD if sx < 0 else DARK, [thigh])
    leg([(r[0], r[1], 0) for r in pleats(.385, .575, 6, .070, .077, .009)], INDIGO, [thigh, shin])
    stack([(.435, .046, .018, -.076), (.45, .052, .026, -.078), (.49, .052, .028, -.080), (.505, .044, .018, -.076)], TERRA, [thigh, shin], x=x, sides=18, per=2)     # knee pad
    leg([(.215, .066, .010), (.26, .070, .010), (.33, .072, .006), (.395, .070, .002)], LINEN, [shin], 2)
    x2 = sx * .096
    ring(Vector((x2, .010, .215)), (0, 0, 1), [(-.014, .060), (-.012, .076), (.014, .076), (.016, .060)], GOLD, [shin])
    stack([(.030, .052, .128, -.036), (.055, .052, .122, -.032), (.085, .050, .098, -.016), (.115, .052, .072, .004), (.150, .056, .066, .010), (.215, .066, .070, .010)], DARK, [shin, foot], x=x2, sides=20, per=2)
    stack([(0, .058, .134, -.036), (.004, .061, .138, -.036), (.026, .061, .138, -.036), (.032, .054, .130, -.036)], lambda i, k: GOLD if i in (1, 2, 3) and k % 7 == 3 else DARK, [foot], x=x2, sides=28, per=1)      # magnetic sole
    stack([(.112, .053, .076, .002), (.114, .057, .080, .002), (.128, .058, .076, .004), (.130, .053, .070, .005)], LINEN if sx > 0 else TERRA, [shin, foot], x=x2, sides=20, per=1)      # ankle strap

# ---------------------------------------------------------------- head, exactly as aboard, inside a fixed helmet
exec(compile(section("head", "mesh, armature"), "character: head", "exec"))
NU, NV = 48, 20


def shell(r, az0, az1, el0, el1, n, m, mat, bones, thick=0.0):
    """Part of a sphere around the helmet centre; azimuth 0 faces forward."""
    grid = lambda rr: [[HELM + Vector((rr * math.cos(e) * math.sin(a), -rr * math.cos(e) * math.cos(a), rr * math.sin(e))) for a in [lerp(az0, az1, k / n) for k in range(n + 1)]]
                       for e in [lerp(el0, el1, i / m) for i in range(m + 1)]]
    g = grid(r)
    if thick:
        inner = grid(r - thick)
        edge = lambda q: q[0] + [row[-1] for row in q[1:-1]] + q[-1][::-1] + [row[0] for row in q[-2:0:-1]]
        skin_loops(inner, mat, bones, cap=False, closed=False)
        skin_loops([edge(inner), edge(g)], mat, bones, cap=False)
    skin_loops(g, mat, bones, cap=False, closed=False)


rad = math.radians
AZ, E0, E1 = rad(82), rad(-37), rad(48)          # clear visor: very wide, chin to forehead
shell(HR, -AZ, AZ, E0, E1, 24, 12, CLEAR, CH)
shell(HR, AZ, TAU - AZ, rad(-52), rad(89), 24, 12, LINEN, CH, .008)
shell(HR, -AZ, AZ, E1, rad(89), 28, 6, LINEN, CH, .008)
shell(HR, -AZ, AZ, rad(-52), E0, 28, 3, LINEN, CH, .008)
rim = [(AZ * u, E0) for u in [q / 14 - 1 for q in range(28)]] + [(AZ, lerp(E0, E1, q / 12)) for q in range(12)] + [(-AZ * u, E1) for u in [q / 14 - 1 for q in range(28)]] + [(-AZ, lerp(E1, E0, q / 12)) for q in range(12)]
on = lambda a, e, r: HELM + Vector((r * math.cos(e) * math.sin(a), -r * math.cos(e) * math.cos(a), r * math.sin(e)))
skin_loops([[on(a * k, e + dk * ((e - E0) / (E1 - E0) * 2 - 1), r) for k, dk, r in ((.975, -.02, HR - .004), (.98, -.015, HR + .008), (1.03, .02, HR + .008), (1.035, .025, HR - .004))] for a, e in rim + rim[:1]], GOLD, CH)
for x in (-.052, .052):                          # two protective bands over the crown, down to the neck ring behind
    path = [(q, math.sqrt((HR + .010) ** 2 - x * x)) for q in [rad(52 + 176 * i / 22) for i in range(23)]]
    skin_loops([[HELM + Vector((x + w, -(r + g) * math.cos(a), (r + g) * math.sin(a))) for w, g in ((-.012, -.012), (-.012, .004), (.012, .004), (.012, -.012))] for a, r in path], TERRA if x < 0 else INDIGO, CH)
ring((0, .016, 1.385), (0, 0, 1), [(-.004, .112), (-.002, .134), (.016, .134), (.018, .127), (.024, .127), (.026, .132), (.036, .128), (.038, .104)], lambda i, k: DARK if i in (2, 3, 4) else GOLD, CH, 40)
for s in (-1, 1):                                # lamps and the sun shield's pivots
    c = on(s * rad(99), rad(28), HR + .030)
    tube(c + Vector((0, .040, 0)), Vector((0, -1, 0)), [(0, .010, .010), (.008, .022, .022), (.066, .024, .024), (.070, .020, .020)], DARK, CH, wide=Vector((1, 0, 0)), sides=16, per=1)
    tube(c + Vector((0, -.026, 0)), Vector((0, -1, 0)), [(0, .019, .019), (.006, .017, .017)], LAMP, CH, wide=Vector((1, 0, 0)), sides=16, per=1)
    tube(HELM + Vector((s * (HR - .006), 0, 0)), Vector((s, 0, 0)), [(0, .030, .030), (.024, .028, .028), (.028, .020, .020)], GOLD, CH, sides=18, per=1)
shell(HR + .015, -rad(74), rad(74), rad(-34), rad(44), 20, 9, GOLD, ["sun_shield"], .004)
for s in (-1, 1):                                # shield arms down to the pivots
    skin_loops([[HELM + Vector((s * (HR + g), -y - w * .5, z + w)) for g, w in ((.006, -.012), (.018, -.012), (.018, .012), (.006, .012))] for y, z in ((0, 0), (.030, .004), (.062, .008))], DARK, ["sun_shield"])

# ---------------------------------------------------------------- life support, wrapped in two mended bands, with the thruster frame
pack = [(1.000, .120, .046), (1.020, .150, .070), (1.10, .158, .078), (1.26, .158, .078), (1.355, .146, .070), (1.385, .110, .044)]
PY = .222
sq = lambda w, h, z, n=32: [Vector((w * math.copysign(abs(math.cos(TAU * k / n)) ** .45, math.cos(TAU * k / n)), PY + h * math.copysign(abs(math.sin(TAU * k / n)) ** .45, math.sin(TAU * k / n)), z)) for k in range(n)]
skin_loops([sq(w, h, z) for z, w, h in pack], LINEN, CH)
box(Vector((0, .150, 1.20)), (.20, .06, .26), DARK, CH)
for z, m in ((1.075, TERRA), (1.285, INDIGO)):
    skin_loops([sq(.156, .076, z - .024), sq(.170, .090, z - .020), sq(.170, .090, z + .020), sq(.156, .076, z + .024)], m, CH, cap=False)
for x in (-.062, .062):                          # breathing gas bottles between the bands
    tube(Vector((x, PY + .080, 1.105)), Vector((0, 0, 1)), [(0, .010, .010), (.012, .030, .030), (.140, .030, .030), (.152, .010, .010)], GOLD if x > 0 else DARK, CH, sides=16, per=1)
box(Vector((0, PY + .092, 1.075)), (.070, .012, .018), LAMP, CH)
NOZZLES, pods = [], []
for s in (-1, 1):
    for z, x in ((1.415, .262), (.985, .372)):
        c = Vector((s * x, .245, z))
        tube(Vector((s * .10, PY, 1.35 if z > 1.2 else 1.05)), c - Vector((s * .10, PY, 1.35 if z > 1.2 else 1.05)), [(0, .016, .016), ((c - Vector((s * .10, PY, 1.35 if z > 1.2 else 1.05))).length, .016, .016)], DARK, CH, sides=10, per=1)
        box(c, (.050, .056, .056), LINEN if s > 0 else TERRA, CH)
        for n in ((s, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1 if z > 1.2 else -1)):
            n = Vector(n)
            tube(c + n * .022, n, [(0, .009, .009), (.010, .011, .011), (.032, .020, .020), (.030, .013, .013), (.012, .004, .004)], DARK, CH, wide=n.orthogonal().normalized(), sides=8, per=1)
            NOZZLES.append((c + n * .055, n))
for s in (-1, 1):                                # air hoses from the pack to the chest
    pts = [(.115, .165, 1.05), (.196, .10, 1.085), (.214, .0, 1.11), (.186, -.095, 1.135), (.112, -.150, 1.165)]
    pts = catmull([list(q) for q in pts], 4)
    loops = []
    for i, q in enumerate(pts):
        t = (Vector(pts[min(i + 1, len(pts) - 1)]) - Vector(pts[max(i - 1, 0)])).normalized()
        u = t.cross(Vector((0, 0, 1))).normalized()
        w = u.cross(t)
        loops.append([Vector((s * p_.x, p_.y, p_.z)) for p_ in [Vector(q) + (u * math.cos(TAU * k / 10) + w * math.sin(TAU * k / 10)) * (.0125 if i % 2 else .0105) for k in range(10)]])
    skin_loops(loops, DARK, ["spine", "chest"])

exec(compile(section("mesh, armature", "animation").replace("AmaritCrew", "AmaritEVA").replace("AmaritRig", "AmaritEVARig"), "character: mesh and armature", "exec"))
bpy.ops.object.select_all(action="DESELECT")
body.select_set(True)
bpy.context.view_layer.objects.active = body
bpy.ops.object.material_slot_remove_unused()


def fixed(name, pos, forward, bone):
    e = bpy.data.objects.new(name, None)
    e.empty_display_type, e.empty_display_size = "ARROWS", .06
    bpy.context.collection.objects.link(e)
    e.parent, e.parent_type, e.parent_bone = arm, "BONE", bone
    f = Vector(forward).normalized()
    up = Vector((0, 0, 1)) if abs(f.z) < .9 else Vector((0, -1, 0))
    x = f.cross(up).normalized()
    e.matrix_world = Matrix.Translation(pos) @ Matrix((x, -f, x.cross(f))).transposed().to_4x4()
    palms.append(e)


for i, (q, n) in enumerate(NOZZLES):
    fixed(f"RCS_{i + 1:02d}", q, n, "chest")
fixed("Tether", TETHER, (-.6, -.8, 0), "hips")
for tag, sx in (("L", 1), ("R", -1)):
    fixed(f"Lamp_{tag}", on(sx * rad(99), rad(28), HR + .030) + Vector((0, -.034, 0)), (0, -1, 0), "chest")
cm = bmesh.new()
bmesh.ops.create_uvsphere(cm, u_segments=12, v_segments=8, radius=.36)
for v in cm.verts:
    v.co.z += .36 if v.co.z < 0 else 1.40 if v.co.z > .001 else .36
    v.co.y += .05
bmesh.ops.convex_hull(cm, input=cm.verts)
me = bpy.data.meshes.new("Collision_Suit")
cm.to_mesh(me)
capsule = bpy.data.objects.new("Collision_Suit", me)
bpy.context.collection.objects.link(capsule)
capsule.parent, capsule.display_type, capsule.hide_render = arm, "WIRE", True
me.uv_layers.new(name="UVMap")
palms.append(capsule)

# ---------------------------------------------------------------- clips
exec(compile(source[source.index(LINE + "animation"):source.index("def greet(")], "character: pose tools", "exec"))
B, PIV = Quaternion(), BONES["chest"][0]
OPEN = rot(X, 118)                               # the sun shield parks over the crown
T1, T2 = BONES["thigh_L"][1] - BONES["thigh_L"][0], BONES["shin_L"][1] - BONES["shin_L"][0]


def step(tag, ankle, pitch=0.0, bob=0.0, slide=0.0):
    """Leg rotations that put the ankle at a point with the knee forward."""
    sx = 1 if tag == "L" else -1
    h = Vector((sx * .084, slide, .865 + bob))
    v = Vector((sx * abs(ankle[0]), ankle[1], ankle[2])) - h
    l1, l2 = T1.length, T2.length
    dist = min(v.length, l1 + l2 - .001)
    v.normalize()
    k = Vector((0, -1, 0)) - v * v.dot(Vector((0, -1, 0)))
    k.normalize()
    ca = (l1 ** 2 + dist ** 2 - l2 ** 2) / (2 * l1 * dist)
    knee = (v * ca + k * math.sqrt(max(1 - ca * ca, 0))) * l1
    a, b = Vector((sx * T1.x, T1.y, T1.z)), Vector((sx * T2.x, T2.y, T2.z))
    return {f"thigh_{tag}": a.rotation_difference(knee), f"shin_{tag}": b.rotation_difference(v * dist - knee), f"foot_{tag}": rot(X, pitch)}


def afloat(b=0.0, drift=0.0):
    p = {"sun_shield": OPEN, "chest": rot(X, 5 + b), "head": rot(Z, 5 * drift) @ rot(X, -2)}
    p["sun_shield"] = p["chest"] @ OPEN
    p.update(step("L", (.13, .17 + .02 * drift, .155), 32))
    p.update(step("R", (.11, .06 - .02 * drift, .125), 26))
    p.update(reach("L", (.40, -.300 + .012 * b, 1.060 + .010 * b), (.7, .4, -.8), (.15, -1, -.12), (-.75, .1, -.6), p["chest"], PIV, 14))
    p.update(reach("R", (-.42, -.260 - .012 * b, 1.010 - .010 * b), (-.7, .4, -.8), (-.12, -1, -.20), (.75, .1, -.6), p["chest"], PIV, 14))
    return p


def stride(u):
    """u runs 0 to 1. Boots stay flat while planted, then peel off heel first and set down again."""
    p = {"chest": rot(X, 7) @ rot(Z, 4 * math.sin(TAU * u))}
    p["sun_shield"], p["head"] = p["chest"] @ OPEN, rot(X, 4)
    for tag, off in (("L", 0), ("R", .5)):
        t = (u + off) % 1
        if t < .62:
            q = t / .62
            p.update(step(tag, (.096, -.150 + .30 * q, .083), 0, -.035))
        else:
            q = (t - .62) / .38
            s = q * q * (3 - 2 * q)
            p.update(step(tag, (.100, .150 - .30 * s + .02 * math.sin(math.pi * q), .083 + .095 * math.sin(math.pi * q)), 24 * math.sin(math.pi * min(q * 1.6, 1)) * (1 - q), -.035))
    sw = .075 * math.sin(TAU * u)
    for tag, sx in (("L", 1), ("R", -1)):
        p.update(reach(tag, (sx * .345, -.150 + sx * sw, .840), (sx * .5, 1, -.2), (sx * .04, -.45, -1), (-sx, .2, 0), p["chest"], PIV, 18))
    return p


def grab(q, grip):
    """From floating to a firm hold on a rail ahead and above, at head height."""
    p = afloat()
    end = Vector((-.170, -.500, 1.500))
    p.update(reach("R", Vector((-.42, -.260, 1.010)).lerp(end, q), (-.8, .2, -.8), Vector((-.12, -1, -.20)).lerp(Vector((.25, -.85, .45)), q), Vector((.75, .1, -.6)).lerp(Vector((.1, -.45, -1)), q),
                   p["chest"], PIV, lerp(14, 58, grip)))
    p["head"] = rot(X, -10 * q)
    return p


FLOAT, WALK = 151, 61
clips = {
    "EVA_Float": clip("EVA_Float", [(1, afloat()), (39, afloat(1.6, 1)), (76, afloat()), (114, afloat(-1.6, -1)), (FLOAT, afloat())]),
    "EVA_Walk": clip("EVA_Walk", [(1 + i * 3, stride(i / 20), -.035) for i in range(21)]),
    "EVA_Reach": clip("EVA_Reach", [(1, grab(0, 0)), (12, grab(.45, -.25)), (24, grab(1, -.1)), (34, grab(1, 1)), (45, grab(1, 1))]),
}
act = bpy.data.actions.new("Visor_Close")        # one bone only, so it can play over any other clip
arm.animation_data.action = act
pb = arm.pose.bones["sun_shield"]
rest = pb.bone.matrix_local.to_quaternion()
for f in range(1, 26, 4):
    u = (f - 1) / 24
    pb.rotation_quaternion = rest.inverted() @ rot(X, 118 * (1 - u * u * (3 - 2 * u))) @ rest
    pb.keyframe_insert("rotation_quaternion", frame=f)
slot = arm.animation_data.action_slot
track = arm.animation_data.nla_tracks.new()
track.name = "Visor_Close"
st = track.strips.new("Visor_Close", 1, act)
if st.action_slot is None:
    st.action_slot = slot
arm.animation_data.action = None
clips["Visor_Close"] = act, slot

for t in arm.animation_data.nla_tracks:
    t.mute = False
bpy.ops.object.select_all(action="DESELECT")
for ob in (arm, body, head, *palms):
    ob.hide_set(False)
    ob.select_set(True)
scene.frame_start, scene.frame_end = 1, FLOAT
bpy.ops.export_scene.gltf(filepath=os.path.join(HERE, "amarit_eva.glb"), export_format="GLB", use_selection=True, export_animations=True, export_animation_mode="NLA_TRACKS",
                          export_morph=True, export_apply=False, export_optimize_animation_size=False)
save_tones("amarit_eva")
for t in head.data.shape_keys.animation_data.nla_tracks:
    t.mute = True


def visor_only(path):
    """Leaves the visor bone to Visor_Close alone and that clip to the visor bone alone, so it can play over any other clip."""
    import json, struct
    raw = open(path, "rb").read()
    n = struct.unpack("<I", raw[12:16])[0]
    j, rest = json.loads(raw[20:20 + n]), raw[20 + n:]
    blob = rest[8:]
    bone = next(i for i, x in enumerate(j["nodes"]) if x.get("name") == "sun_shield")
    for a in j["animations"]:
        only = a["name"] == "Visor_Close"
        keep = [c for c in a["channels"] if (c["target"]["node"] == bone) == only]
        used = sorted({c["sampler"] for c in keep})
        a["samplers"], a["channels"] = [a["samplers"][s] for s in used], [dict(c, sampler=used.index(c["sampler"])) for c in keep]
        if only:                                 # the node itself rests with the visor open
            for c in a["channels"]:
                acc = j["accessors"][a["samplers"][c["sampler"]]["output"]]
                at = j["bufferViews"][acc["bufferView"]].get("byteOffset", 0) + acc.get("byteOffset", 0)
                k = 4 if acc["type"] == "VEC4" else 3
                j["nodes"][bone][c["target"]["path"]] = list(struct.unpack(f"<{k}f", blob[at:at + 4 * k]))
    text = json.dumps(j, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    open(path, "wb").write(struct.pack("<III", 0x46546C67, 2, 20 + len(text) + len(rest)) + struct.pack("<II", len(text), 0x4E4F534A) + text + rest)


visor_only(os.path.join(HERE, "amarit_eva.glb"))

for t in arm.animation_data.nla_tracks:
    t.mute = True
mesh.calc_loop_triangles()
head.data.calc_loop_triangles()
print("BUILD OK triangles:", len(mesh.loop_triangles) + len(head.data.loop_triangles), "materials:", len(mesh.materials), "nozzles:", len(NOZZLES))

# ---------------------------------------------------------------- presentation, not exported
exec(compile(source[source.index("scene.world = "):source.index("bpy.ops.wm.save_as_mainfile")], "character: studio", "exec"))
scene.eevee.taa_render_samples = 16 if DRAFT else 48
scene.render.resolution_percentage = 50 if DRAFT else 100
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "amarit_eva.blend"))


def shot(name, loc, target, lens, key, f):
    if name not in VIEWS and name.split("_")[0] not in VIEWS if VIEWS else name.startswith("check"):
        return
    arm.animation_data.action, arm.animation_data.action_slot = clips[key]
    for pb_ in arm.pose.bones:
        if key == "Visor_Close" and pb_.name != "sun_shield":
            pb_.rotation_quaternion = (1, 0, 0, 0)
    scene.frame_set(f)
    cam.location, cam.data.lens = loc, lens
    cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = os.path.join(os.environ.get("TEMP", HERE) if DRAFT else os.path.join(HERE, "renders"), name + ".png")
    bpy.ops.render.render(write_still=True)


shot("22_eva_front", (1.3, -4.2, 1.45), (0, 0, .86), 72, "EVA_Walk", 7)
shot("23_eva_back", (-1.8, 4.0, 1.7), (0, .05, .88), 72, "EVA_Walk", 7)
shot("check_face", (.45, -1.35, 1.62), (0, 0, 1.47), 70, "EVA_Walk", 7)
shot("check_shield", (.9, -2.0, 1.75), (0, 0, 1.45), 70, "Visor_Close", 25)
shot("check_reach", (2.4, -3.0, 1.5), (0, -.15, .95), 60, "EVA_Reach", 45)
shot("check_float", (2.4, -3.0, 1.5), (0, -.05, .90), 60, "EVA_Float", 1)
if not VIEWS or "24" in VIEWS:                   # on the balcony of the ship, just outside the workshop airlock
    for ob in list(bpy.data.objects):
        if ob.type == "LIGHT" or ob.name == "Floor":
            bpy.data.objects.remove(ob)
    with bpy.data.libraries.load(os.path.join(HERE, "lamp_unbroken.blend")) as (src, dst):
        dst.objects = [n for n in src.objects if not n.startswith(("Collision", "Trigger", "Ember", "Shield", "Beam_", "Torpedo_", "Tractor_S", "Tractor_R")) or n.startswith("ShieldBand")]
        dst.worlds = list(src.worlds)
    lock = None
    for ob in dst.objects:
        if ob and ob.type != "CAMERA":
            scene.collection.objects.link(ob)
            if ob.animation_data:
                for t in ob.animation_data.nla_tracks:
                    t.mute = t.name != "Airlock_01_Open"
                    t.is_solo = False
    if dst.worlds:
        scene.world = dst.worlds[0]
    scene.frame_set(121)
    bpy.context.view_layer.update()
    lock = next(o for o in dst.objects if o and o.name.startswith("Airlock_01"))
    q = lock.matrix_world.translation
    print("CHECK airlock at", tuple(round(v, 2) for v in q))
    arm.location, arm.rotation_euler = (q.x - .75, q.y - 1.9, q.z - .02), (0, 0, rad(12))
    for loc, e, c, size in (((q.x - 1.0, q.y - 4.6, q.z + 2.6), 130, (1, .90, .78), .5), ((q.x - 2.6, q.y - .5, q.z + 2.4), 70, (.55, .66, 1), .5), ((q.x + .9, q.y, q.z + 2.0), 40, (1, .62, .32), .3)):
        d = bpy.data.lights.new("Work", "POINT")
        d.energy, d.color, d.shadow_soft_size = e, c, size
        o = bpy.data.objects.new("Work", d)
        o.location = loc
        scene.collection.objects.link(o)
    b = Vector((q.x, q.y, q.z))
    scene.render.resolution_x, scene.render.resolution_y = 1600, 900
    shot("24_eva_spacewalk", b + Vector((-1.25, -5.6, 1.62)), b + Vector((-.50, -1.6, .88)), 29, "EVA_Walk", 7)
