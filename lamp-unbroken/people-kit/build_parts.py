"""Sews the clothes and gear of the Amarit people kit onto the crew's skeleton: people-kit/parts/*.glb.

Run:  python ../../tools/run_blender.py build_parts.py
Then: python ../../tools/run_blender.py ../../tools/people_kit.py spec.json

Body, skeleton and sewing helpers come from ../build_character.py. Every cloth has its own material name, so the kit can dye it.
RankBar_1 to 3 are gold bands on the left cuff, one for each long voyage served: they mark time aboard, not command.
"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
SOURCE = open(os.path.join(HERE, "..", "build_character.py"), encoding="utf8").read()
SETUP = SOURCE[:SOURCE.index("lerp = lambda a, b, u")]

KIT = '''
lerp = lambda a, b, u: a + (b - a) * u
SKIRT = ["hips", "spine", "chest", "thigh_L", "thigh_R"]
TRUNK = ["hips", "spine", "chest"]
SIDES, FRONT, BACK = 60, -math.pi / 2, math.pi / 2
IDS = {}
def cloth(name, color, metallic=0.0, rough=.82, glow=0):
    """The number of a material, made on first use."""
    if name not in IDS:
        m = material(name, color, metallic, rough)
        if glow:
            m.node_tree.nodes["Principled BSDF"].inputs["Emission Color"].default_value = (*color, 1)
            m.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = glow
        MATS.append(m)
        IDS[name] = len(MATS) - 1
    return IDS[name]
LINEN_, TERRA_, INDIGO_, OCHRE_, WALNUT_ = (.50, .43, .32), (.33, .085, .038), (.028, .034, .105), (.42, .22, .055), (.10, .055, .03)
LINING = cloth("Lining", (.045, .035, .032))
MATS[SKIN].node_tree.links.clear()                # one plain skin color: the kit gives hands and face the same tone
sk = MATS[SKIN].node_tree
sk.links.new(sk.nodes["Principled BSDF"].outputs[0], sk.nodes["Material Output"].inputs[0])

def finish(name):
    """Turns what has been sewn so far into a skinned mesh and clears the table."""
    global bm, owners
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.verts.index_update()
    groups = {}
    def distance(p, a, b):
        ab = b - a
        return (p - (a + ab * min(max((p - a).dot(ab) / ab.length_squared, 0), 1))).length
    for verts, bones in owners:
        for v in verts:
            w = {b: 1 / max(distance(v.co, BONES[b][0], BONES[b][1]), .004) ** 5 for b in bones}
            if "thigh_L" in bones and "hips" in bones:
                pull = min(max((.90 - v.co.z) / .11, 0), 1)
                pull = pull * pull * (3 - 2 * pull) * .96
                left = min(max(v.co.x / .12 + .5, 0), 1)
                trunk = {b: x for b, x in w.items() if not b.startswith("thigh")}
                total = sum(trunk.values())
                w = {b: x / total * (1 - pull) for b, x in trunk.items()}
                w["thigh_L"], w["thigh_R"] = pull * left, pull * (1 - left)
            top = sorted(w.items(), key=lambda i: -i[1])[:4]
            total = sum(x for _, x in top)
            for b, x in top:
                if x / total > .01:
                    groups.setdefault(b, []).append((v.index, x / total))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    bm, owners = bmesh.new(), []
    me.set_sharp_from_angle(angle=math.radians(42))
    used = sorted({p.material_index for p in me.polygons})
    ids = [used.index(p.material_index) for p in me.polygons]
    for i in used:
        me.materials.append(MATS[i])
    me.polygons.foreach_set("material_index", ids)
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    for b, items in groups.items():
        g = ob.vertex_groups.new(name=b)
        for i, x in items:
            g.add([i], x, "REPLACE")
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=.003)
    bpy.ops.object.mode_set(mode="OBJECT")
    return ob

_tube, _stack = tube, stack                       # lighter than the single crew model: a kit person also carries a face, hair and gear
def tube(origin, direction, rows, mat, bones, wide=Vector((0, 1, 0)), sides=16, per=2):
    _tube(origin, direction, rows, mat, bones, wide, sides, per)
def stack(rows, mat, bones, x=0.0, sides=20, per=2, cap=True):
    _stack(rows, mat, bones, x, sides, per, cap)

# ---- cloth on a body: rows are horizontal sections (height, half width, half depth, centre)
def wider(rows, w, d=None, hips=None):
    hips = hips or w
    return [(z, rx * lerp(hips, w, min(max((z - .95) / .3, 0), 1)), ry * lerp(hips, d or w, min(max((z - .95) / .3, 0), 1)), yc) for z, rx, ry, yc in rows]
def garment(rows, mat, hem=.012, per=2, bones=SKIRT):
    fine = catmull(rows, per) if per else rows
    ring = lambda r, g=0.0, dz=0.0: [Vector(((r[1] - g) * math.cos(TAU * k / SIDES), r[3] + (r[2] - g) * math.sin(TAU * k / SIDES), r[0] + dz)) for k in range(SIDES)]
    skin_loops([ring(fine[0], hem, .022), ring(fine[0], hem * .5, .003)] + [ring(r) for r in fine], lambda i, k: LINING if i < 1 else mat(fine[max(i - 2, 0)][0], k), bones)
def band(z0, z1, grow, mat, bones, rows):
    skin_loops([[surf(rows, z, TAU * k / SIDES, g) for k in range(SIDES)] for z, g in ((z0, -.004), (z0 + .004, grow), (z1 - .004, grow), (z1, -.004))], mat, bones, cap=False)
def panel(a0, a1, z0, z1, grow, mat, bones, rows, n=12, m=14, slant=0.0):
    ang = [lerp(a0, a1, q / n) for q in range(n + 1)]
    loops = []
    for j in range(m + 1):
        z, s = lerp(z0, z1, j / m), slant * j / m
        loops.append([surf(rows, z, a + s, grow) for a in ang] + [surf(rows, z, a + s, -.002) for a in reversed(ang)])
    skin_loops(loops, mat, bones)
def ribbon(pts, half, mat, bones, rows, lift=.011, per=6, ends=True):
    """A strap or stitch of even width lying flat along (angle, height) points."""
    path = catmull(pts, per) if per else pts
    at = [surf(rows, z, a) for a, z in path]
    loops = []
    for i, (a, z) in enumerate(path):
        t = (at[min(i + 1, len(at) - 1)] - at[max(i - 1, 0)]).normalized()
        n = (surf(rows, z, a + .02) - surf(rows, z, a - .02)).cross(surf(rows, z + .004, a) - surf(rows, z - .004, a)).normalized()
        w = t.cross(n).normalized()
        loops.append([at[i] + w * q * half + n * g for q, g in ((-1, -.003), (-1, lift * .8), (0, lift), (1, lift * .8), (1, -.003))])
    skin_loops(loops, mat, bones, cap=ends)
def patch(a0, a1, z0, z1, mat, bones, rows, grow=.0055, step=.034):
    """A mend: another cloth laid over the garment, held by rows of gold stitches."""
    panel(a0, a1, z0, z1, grow, mat, bones, rows, n=8, m=6)
    r = surf(rows, (z0 + z1) / 2, (a0 + a1) / 2).xy.length
    da = .0065 / r
    for z in (z0, z1):
        for q in range(max(2, round((a1 - a0) * r / step))):
            a = lerp(a0, a1, (q + .5) / max(2, round((a1 - a0) * r / step)))
            ribbon([(a, z - .0065), (a, z + .0065)], .0014, GOLD, bones, rows, grow + .0022, 0)
    for a in (a0, a1):
        for q in range(max(2, round((z1 - z0) / step))):
            z = lerp(z0, z1, (q + .5) / max(2, round((z1 - z0) / step)))
            ribbon([(a - da, z), (a + da, z)], .0014, GOLD, bones, rows, grow + .0022, 0)
def collar(mat, top=1.394, grow=.004, stand=0.0):
    loops = []
    for h, g in ((0, .004), (.5, .007), (1, .007), (1.06, .004), (1, 0), (.4, 0)):
        loops.append([Vector(((lerp(.060 + grow, .0440 + stand, h) + g) * math.cos(TAU * k / 32), lerp(.011, .019, h) + (lerp(.056 + grow, .0450 + stand, h) + g) * math.sin(TAU * k / 32),
                              lerp(1.352, top + .010 * math.sin(TAU * k / 32), h))) for k in range(32)])
    skin_loops(loops, mat, ["chest", "neck"], cap=False)
def emblem(rows, height=1.215):
    """Affiliation mark: two bands sheltering a light."""
    am = math.radians(-122)
    for flip in (1, -1):
        ribbon([(am + flip * .100 * math.cos(q), height + flip * .0150 * math.sin(q)) for q in [math.pi * (.12 + .62 * i / 9) for i in range(10)]], .0020, GOLD, ["chest"], rows, .0035, 0)
    blob(surf(rows, height, am, .0005), (.0052, .003, .0052), GOLD, ["chest"], seg=12)

# ---- limbs
def side(sx):
    return Vector((sx * SHOULDER.x, SHOULDER.y, SHOULDER.z)), Vector((sx * ARM_DIR.x, ARM_DIR.y, ARM_DIR.z))
ROLLED = [(-.046, .018, .017), (-.028, .037, .033), (0, .049, .044), (.045, .051, .046), (.13, .046, .043), (.22, .044, .041), (UPPER, .043, .041), (.315, .044, .042), (.338, .045, .043)]
SHORT = ROLLED[:4] + [(.13, .046, .043), (.165, .047, .044), (.180, .046, .043)]
LONG = [(-.046, .020, .019), (-.028, .040, .036), (0, .053, .048), (.045, .055, .050), (.13, .050, .047), (.22, .048, .046), (UPPER, .048, .046), (.32, .048, .046), (.40, .043, .041), (.47, .036, .034), (.502, .031, .029)]
def sleeve(sx, rows, mat, cuff=None, at=None, per=2):
    tag, (o, d) = "L" if sx > 0 else "R", side(sx)
    bones = [f"shoulder_{tag}", f"upper_arm_{tag}", f"forearm_{tag}"]
    tube(o, d, rows, mat, bones, per=per)
    if cuff is not None:
        t, a, b = at
        tube(o, d, [(t, a - .008, b - .008), (t + .002, a, b), (t + .024, a + .0005, b + .0005), (t + .046, a - .0005, b - .0005), (t + .048, a - .012, b - .012)], cuff, bones[1:])
def arm_patch(sx, mat, t0, t1, half, rows, grow=.004):
    """An elbow mend."""
    tag, (o, d) = "L" if sx > 0 else "R", side(sx)
    w = Vector((0, 1, 0))
    v = d.cross(w).normalized()
    def at(t, q, g):
        r = at_z(rows, t)
        return o + d * t + w * ((r[1] + g) * math.cos(q)) + v * ((r[2] + g) * math.sin(q))
    loops = []
    for j in range(7):
        t, h = lerp(t0, t1, j / 6), half * (1 - .35 * abs(j / 3 - 1) ** 3)
        qs = [lerp(-h, h, i / 8) for i in range(9)]
        loops.append([at(t, q, grow) for q in qs] + [at(t, q, -.002) for q in reversed(qs)])
    skin_loops(loops, mat, [f"upper_arm_{tag}", f"forearm_{tag}"])
def hands(start=.315):
    for tag, sx in (("L", 1), ("R", -1)):
        o, d = side(sx)
        arm = [f"upper_arm_{tag}", f"forearm_{tag}"]
        hand, fingers = [f"hand_{tag}"], [f"hand_{tag}", f"fingers_{tag}", f"fingertips_{tag}"]
        rows = [(.150, .0395, .0375), (.21, .0395, .0375), (UPPER, .0375, .0365), (.315, .0350, .0335), (.36, .0345, .033), (.41, .0325, .031), (.48, .0270, .0245), (WRIST - .012, .0235, .0190),
                (WRIST + .015, .0255, .0165), (WRIST + .050, .0345, .0150), (WRIST + .085, .0365, .0130), (WRIST + .106, .0325, .0095)]
        rows = [r for r in rows if r[0] >= start - .001]
        rows[0] = (rows[0][0], rows[0][1] - .006, rows[0][2] - .006)          # tucked well inside the sleeve
        tube(o, d, rows, SKIN, arm + hand)
        for i, length in enumerate((.074, .085, .081, .064)):
            fan = (d + Vector((0, (i - 1.5) * .04, 0))).normalized()
            tube(o + d * (WRIST + .094) + Vector((0, -.0262 + i * .0175, 0)), fan, [(0, .0084, .0084), (length * .3, .0081, .0081), (length * .55, .0077, .0077), (length * .9, .0063, .0062), (length, .003, .003)], SKIN, fingers, sides=8, per=1)
        tube(o + d * (WRIST + .026) + Vector((0, -.020, 0)), (d + Vector((0, -.75, 0))).normalized(), [(0, .012, .012), (.03, .0105, .010), (.057, .0087, .0082), (.067, .004, .004)], SKIN, hand,
             wide=Vector((0, 1, 0)).cross(d).normalized(), sides=10)
THIGH = [(.25, .041, .045, .009), (.37, .049, .054, .004), (.468, .051, .055, -.002), (.60, .061, .066, 0), (.735, .068, .078, .002), (.87, .056, .076, .002)]
SOLE = [(0, .039, .112, -.041), (.011, .042, .117, -.041), (.028, .042, .116, -.040), (.050, .040, .101, -.031), (.074, .038, .075, -.011), (.101, .039, .054, .007), (.156, .042, .049, .011)]
def legs(mat, boots=True, knee=None):
    for tag, sx in (("L", 1), ("R", -1)):
        stack(THIGH, mat, [f"thigh_{tag}", f"shin_{tag}"], x=sx * .090)
        top = [(.25, .051, .056, .008), (.300, .055, .060, .005), (.318, .056, .061, .004)] if boots else [(.25, .0455, .0510, .008), (.300, .0475, .0530, .006), (.345, .0482, .0535, .005)]
        stack(SOLE + top, BOOT if boots else (lambda i, k: BOOT if i < 9 else mat), [f"shin_{tag}", f"foot_{tag}"], x=sx * .095)
    if knee is not None:
        knee_patch(1, knee, THIGH, .43, .55)
def knee_patch(sx, mat, rows, z0, z1, grow=.004):
    tag, loops = "L" if sx > 0 else "R", []
    for j in range(7):
        z, h = lerp(z0, z1, j / 6), .85 * (1 - .3 * abs(j / 3 - 1) ** 3)
        qs = [FRONT + lerp(-h, h, i / 8) for i in range(9)]
        loops.append([surf(rows, z, q, grow) + Vector((sx * .090, 0, 0)) for q in qs] + [surf(rows, z, q, -.002) + Vector((sx * .090, 0, 0)) for q in reversed(qs)])
    skin_loops(loops, mat, [f"thigh_{tag}", f"shin_{tag}"])
def bands_of_service():
    for i in range(3):
        o, d = side(1)
        t = .295 - i * .017
        r = at_z(ROLLED, t)
        tube(o, d, [(t - .0045, r[1] - .003, r[2] - .003), (t - .004, r[1] + .0025, r[2] + .0025), (t + .004, r[1] + .0025, r[2] + .0025), (t + .0045, r[1] - .003, r[2] - .003)], GOLD, ["upper_arm_L", "forearm_L"], per=1)
        finish(f"RankBar_{i + 1}")
def block(size, center, mat, bones, turn=0.0, soft=.25, taper=1.0):
    """A soft-cornered box."""
    m = Matrix.Translation(center) @ Matrix.Rotation(turn, 4, "Z")
    x, y, z = (s / 2 for s in size)
    pw = lambda c: math.copysign(abs(c) ** soft, c)
    loops, sides = [], 16 if max(size) > .12 else 10
    for h, g in ((-1, .84), (-.88, 1), (0, 1.0), (.88, 1), (1, .84)):
        k = lerp(1, taper, h / 2 + .5)
        loops.append([m @ Vector((x * g * k * pw(math.cos(TAU * i / sides)), y * g * k * pw(math.sin(TAU * i / sides)), z * h)) for i in range(sides)])
    skin_loops(loops, mat, bones)
QUILT = [(.80, .172, .131, .003), (.90, .170, .129, .002), (.985, .155, .119, 0), (1.03, .150, .115, 0), (1.12, .158, .119, -.002), (1.21, .169, .122, -.002), (1.28, .169, .112, .002), (1.322, .143, .092, .008), (1.356, .083, .070, .011), (1.374, .050, .050, .017)]
'''

UNIFORM = '''
tunic, inset, trim, trousers = cloth("Tunic", LINEN_), cloth("Panel", TERRA_), cloth("Trim", INDIGO_), cloth("Trousers", INDIGO_)
P0, P1 = 47, 56
garment(TORSO, lambda z, k: inset if P0 <= k < P1 and z < 1.27 else tunic)
a0, a1 = TAU * P0 / SIDES, TAU * P1 / SIDES
ribbon([(a0, z) for z in [lerp(.745, 1.272, q / 20) for q in range(21)]], .0030, GOLD, SKIRT, TORSO, .003, 0)
for q in range(6):
    z = 1.10 + q * .026
    ribbon([(a0 - .085, z), (a0, z + .002), (a0 + .085, z)], .0016, GOLD, SKIRT, TORSO, .0042, 0)
band(.975, 1.025, .007, trim, ["hips", "spine"], TORSO)
collar(trim)
emblem(TORSO)
sleeve(1, ROLLED, tunic, trim, (.326, .0485, .0465))
sleeve(-1, ROLLED, tunic, trim, (.326, .0485, .0465))
hands()
legs(trousers)
finish("Uniform")
bands_of_service()
'''
MENDED = '''
tunic, inset, trim, trousers, mend = cloth("Tunic", LINEN_), cloth("Panel", TERRA_), cloth("Trim", INDIGO_), cloth("Trousers", INDIGO_), cloth("Mend", OCHRE_)
P0, P1 = 34, 43                                  # the replaced panel sits on the other side, and one sleeve came from another tunic
garment(TORSO, lambda z, k: inset if P0 <= k < P1 and z < 1.10 else tunic)
a0, a1 = TAU * P0 / SIDES, TAU * P1 / SIDES
ribbon([(a1, z) for z in [lerp(.745, 1.10, q / 14) for q in range(15)]], .0030, GOLD, SKIRT, TORSO, .003, 0)
ribbon([(lerp(a0, a1, q / 8), 1.104) for q in range(9)], .0030, GOLD, TRUNK, TORSO, .003, 0)
patch(FRONT + .25, FRONT + .80, 1.13, 1.235, mend, TRUNK, TORSO)
patch(BACK - .75, BACK - .05, 1.06, 1.20, mend, TRUNK, TORSO)
patch(FRONT + .55, FRONT + 1.05, .900, .965, mend, SKIRT, TORSO, .007)
band(.975, 1.025, .007, trim, ["hips", "spine"], TORSO)
collar(trim)
emblem(TORSO)
sleeve(1, ROLLED, tunic, trim, (.326, .0485, .0465))
sleeve(-1, ROLLED, inset, trim, (.326, .0485, .0465))
arm_patch(1, mend, .205, .290, .95, ROLLED)
hands()
legs(trousers, knee=mend)
finish("Uniform_mended")
bands_of_service()
'''
APRON = '''
shirt, apron, pocket, trousers, mend = cloth("Shirt", LINEN_), cloth("Apron", TERRA_), cloth("Pocket", INDIGO_), cloth("Trousers", (.05, .065, .13)), cloth("Mend", OCHRE_)
wide = wider(TORSO, 1.0, hips=1.15)
garment(wide, lambda z, k: shirt)
panel(FRONT - .95, FRONT + .95, .775, 1.03, .010, apron, SKIRT, wide)
panel(FRONT - .62, FRONT + .62, 1.03, 1.215, .010, apron, ["spine", "chest"], wide)
panel(FRONT - .52, FRONT + .10, .845, .935, .019, pocket, SKIRT, wide, n=8, m=6)
patch(FRONT + .10, FRONT + .48, 1.075, 1.150, mend, ["spine", "chest"], wide, .0155)
band(1.005, 1.035, .013, pocket, ["hips", "spine"], wide)
for s in (-1, 1):
    ribbon([(FRONT + s * a, z) for a, z in ((.62, 1.20), (.70, 1.26), (.82, 1.31), (1.08, 1.340), (1.57, 1.350), (2.10, 1.340), (2.42, 1.31), (2.85, 1.24), (3.38, 1.13), (3.80, 1.03))], .0125, apron, ["spine", "chest"], wide)
collar(shirt, grow=.006)
for s in (1, -1):
    sleeve(s, SHORT, shirt, shirt, (.150, .0505, .0475))
hands(.150)
legs(trousers, boots=False, knee=mend)
finish("Apron")
'''
COAT = '''
coat, trim, shirt, trousers, mend = cloth("Coat", INDIGO_), cloth("Trim", (.36, .055, .03)), cloth("Shirt", LINEN_), cloth("Trousers", WALNUT_), cloth("Mend", OCHRE_)
rows = [(.60, .192, .157, .005)] + wider(TORSO, .99)
garment(rows, lambda z, k: trim if z < .612 else shirt if 43 <= k < 47 else coat, hem=.014)
for a in (TAU * 43 / 60, TAU * 47 / 60):
    skin_loops([[surf(rows, z, a - .055, -.002), surf(rows, z, a - .055, .010), surf(rows, z, a + .055, .010), surf(rows, z, a + .055, -.002)] for z in [.615 + .715 * q / 26 for q in range(27)]], trim, SKIRT)
patch(FRONT + .55, FRONT + 1.10, .66, .79, mend, SKIRT, rows, .011)
patch(FRONT - .85, FRONT - .40, 1.10, 1.21, trim, TRUNK, rows)
patch(BACK - .15, BACK + .65, .72, .90, mend, SKIRT, rows, .011)
band(.990, 1.018, .008, trim, ["hips", "spine"], rows)
collar(shirt)
sleeve(1, ROLLED, coat, trim, (.326, .0485, .0465))
sleeve(-1, ROLLED, coat, trim, (.326, .0485, .0465))
arm_patch(-1, mend, .205, .290, .95, ROLLED)
hands()
legs(trousers)
finish("Coat")
'''
GOWN = '''
gown, stole, hem, mend = cloth("Gown", LINEN_), cloth("Stole", INDIGO_), cloth("Hem", TERRA_), cloth("Mend", OCHRE_)
rows = [(.56, .214, .176, .008), (.63, .206, .166, .006)] + wider(TORSO, .97, .98, 1.07)
garment(rows, lambda z, k: hem if z < .605 else gown, hem=.014)
ribbon([(TAU * k / 60, .612) for k in range(61)], .0030, GOLD, SKIRT, rows, .003, 0, False)
band(.985, 1.012, .008, stole, ["hips", "spine"], rows)
for a in (-.42, .42):
    c = FRONT + a
    panel(c - .20, c + .20, .80, 1.338, .013, stole, SKIRT, rows, n=5, m=14)
    panel(c - .20, c + .20, .825, .845, .0155, GOLD, SKIRT, rows, n=5, m=1)
panel(BACK - 1.05, BACK + 1.05, 1.17, 1.345, .013, stole, ["chest"], rows, n=14, m=5)
band(1.334, 1.352, .015, stole, ["chest"], rows)
patch(FRONT + .80, FRONT + 1.25, .67, .78, mend, SKIRT, rows, .011)
patch(BACK - .80, BACK - .30, .70, .84, hem, SKIRT, rows, .011)
collar(gown)
for s in (1, -1):
    sleeve(s, ROLLED, gown, stole, (.326, .0485, .0465))
hands()
legs(gown, boots=False)
finish("Gown")
'''
FIELD = '''
quilt, yoke, left, right, mend, trousers, wraps = (cloth("Quilt", (.13, .15, .06)), cloth("Yoke", TERRA_), cloth("Sleeve left", INDIGO_), cloth("Sleeve right", (.36, .27, .17)),
                                                   cloth("Mend", OCHRE_), cloth("Field trousers", WALNUT_), cloth("Leg wraps", LINEN_))
SIDES = 34
puffed = []                                      # quilted body: seven stuffed channels up to the yoke
for i in range(29):
    z = .80 + (1.225 - .80) * i / 28
    r = at_z(QUILT, z)
    g = .0075 * abs(math.sin(math.pi * (z - .80) / .0607)) ** .6 - .003
    puffed.append((z, r[1] + g, r[2] + g, r[3]))
garment(puffed + [r for r in catmull(QUILT, 1) if r[0] > 1.226], lambda z, k: quilt, per=0)
panel(0, TAU, 1.215, 1.372, .006, yoke, ["chest"], QUILT, n=32, m=6)                    # the shoulders of an older coat
n = 20
for q in range(n):                               # stitched on by hand
    a = TAU * (q + .5) / n
    ribbon([(a, 1.206), (a, 1.224)], .0015, GOLD, ["chest"], QUILT, .010, 0)
panel(FRONT - .10, FRONT + .24, .815, 1.215, .013, yoke, SKIRT, QUILT, n=6, m=12, slant=.30)       # slanted storm flap
for q in range(4):                               # wooden toggles
    z = .88 + q * .095
    c = surf(QUILT, z, FRONT - .04 + .30 * (z - .815) / .4, .017)
    tube(c + Vector((-.019, 0, 0)), Vector((1, 0, 0)), [(0, .003, .003), (.004, .0062, .0062), (.034, .0062, .0062), (.038, .003, .003)], BOOT, TRUNK, sides=10, per=1)
patch(FRONT - .95, FRONT - .35, .92, 1.04, mend, SKIRT, QUILT, .010)
patch(BACK + .10, BACK + .85, .90, 1.08, left, SKIRT, QUILT, .010)
patch(BACK - .75, BACK - .15, 1.02, 1.16, mend, TRUNK, QUILT, .010)
collar(yoke, 1.394, .008, .002)
loops = []                                       # hood of another garment, lying folded behind the neck
for i in range(17):
    u = i / 16
    a, fat = lerp(-.25, math.pi + .25, u), .010 + .021 * math.sin(math.pi * u) ** .7
    c = Vector((.082 * math.cos(a), .016 + .080 * math.sin(a), 1.345 + .008 * math.sin(math.pi * u)))
    out = Vector((math.cos(a), math.sin(a), 0))
    loops.append([c + out * fat * math.cos(TAU * j / 10) + Vector((0, 0, fat * .8 * math.sin(TAU * j / 10))) for j in range(10)])
skin_loops(loops, left, ["chest"])
sleeve(1, LONG, left, per=1)
sleeve(-1, LONG, right, per=1)
arm_patch(1, mend, .195, .305, 1.0, LONG)
arm_patch(-1, left, .195, .305, 1.0, LONG)
for sx, m in ((1, right), (-1, mend)):           # bound wrists keep wind and sparks out
    tag, (o, d) = "L" if sx > 0 else "R", side(sx)
    ring = []
    for i in range(4):
        t = .415 + i * .023
        w = at_z(LONG, t)
        ring += [(t, w[1] + .001, w[2] + .001), (t + .004, w[1] + .006, w[2] + .006), (t + .018, w[1] + .005, w[2] + .005)]
    tube(o, d, ring, m, [f"upper_arm_{tag}", f"forearm_{tag}"], sides=14, per=1)
hands(.410)
stack([(.775, .050, .070, .002), (.80, .115, .092, .002), (.90, .148, .108, .002)], trousers, SKIRT, sides=24)
BAGGY = [(.29, .050, .054, .007), (.33, .062, .066, .004), (.39, .066, .070, .001), (.468, .062, .067, -.002), (.60, .069, .074, 0), (.735, .073, .083, .002), (.87, .060, .080, .002)]
for tag, sx in (("L", 1), ("R", -1)):
    stack(BAGGY, trousers, [f"thigh_{tag}", f"shin_{tag}"], x=sx * .090, sides=16)
    ring = []
    for i in range(6):                           # cloth wound round the shins, over the boot tops
        z = .150 + i * .029
        w = at_z(SOLE[-1:] + [(.25, .049, .054, .008), (.34, .054, .059, .004)], z)
        ring += [(z, w[1] + .003, w[2] + .003, w[3]), (z + .005, w[1] + .0075, w[2] + .0075, w[3]), (z + .023, w[1] + .0055, w[2] + .0055, w[3])]
    stack(ring, wraps if sx > 0 else mend, [f"shin_{tag}", f"foot_{tag}"], x=sx * .094, sides=16, per=1)
    stack([(0, .046, .122, -.041), (.006, .050, .127, -.041), (.030, .050, .127, -.041), (.036, .046, .122, -.040), (.060, .044, .106, -.030), (.084, .042, .078, -.010), (.110, .041, .054, .007), (.160, .039, .046, .011)],
          BOOT, [f"shin_{tag}", f"foot_{tag}"], x=sx * .095, sides=16)
knee_patch(1, right, BAGGY, .42, .56)
knee_patch(-1, left, BAGGY, .42, .56)
emblem([(z, a + .006, b + .006, c) for z, a, b, c in QUILT], 1.268)
finish("Field")
'''
OVER = "SIDES = 32\nover = [(z, a + .008, b + .008, c) for z, a, b, c in QUILT]\n"
GEAR = {
    "pack": OVER + '''
sack, flap, strap, roll = cloth("Pack cloth", (.20, .15, .085)), cloth("Mend", OCHRE_), cloth("Leather", (.085, .042, .022), 0, .55), cloth("Bedroll", (.10, .14, .21))
block((.225, .105, .235), (0, .190, 1.165), sack, ["chest"], taper=.92)
block((.232, .118, .080), (0, .192, 1.268), flap, ["chest"], taper=.90)
block((.130, .040, .110), (0, .252, 1.120), flap, ["chest"])
for s in (-1, 1):
    block((.050, .080, .130), (s * .130, .188, 1.120), strap, ["chest"])
    block((.018, .012, .110), (s * .058, .250, 1.235), strap, ["chest"])
    block((.016, .012, .016), (s * .058, .257, 1.190), GOLD, ["chest"])
    ribbon([(FRONT + s * a, z) for a, z in ((1.42, 1.115), (1.06, 1.135), (.80, 1.18), (.76, 1.24), (.86, 1.29), (1.14, 1.328), (1.57, 1.345), (2.05, 1.328), (2.42, 1.29), (2.70, 1.24))], .0150, strap, ["chest"], over, .008, 3)
    block((.030, .130, .034), (s * .120, .110, 1.118), strap, ["chest"], turn=-s * .30)
    tube(Vector((s * .085 - .008, .176, 1.010)), Vector((1, 0, 0)), [(0, .050, .050), (.002, .0535, .0535), (.014, .0535, .0535), (.016, .050, .050)], strap, ["chest"], sides=16, per=1)
tube(Vector((-.150, .176, 1.010)), Vector((1, 0, 0)), [(0, .030, .030), (.004, .047, .047), (.012, .050, .050), (.288, .050, .050), (.296, .047, .047), (.300, .030, .030)], roll, ["chest"], sides=16, per=1)
''',
    "pouches": OVER + '''
strap, cl = cloth("Leather", (.085, .042, .022), 0, .55), cloth("Pack cloth", (.20, .15, .085))
band(.935, .968, .006, strap, ["hips"], over)
c = surf(over, .951, FRONT, .009)
block((.036, .008, .030), c, GOLD, ["hips"])
for a, w in ((.62, .060), (-.62, .060), (-1.15, .050)):
    c = surf(over, .925, FRONT + a, .024)
    t = math.atan2(math.sin(FRONT + a) / .13, math.cos(FRONT + a) / .17) + math.pi / 2
    block((w, .040, .078), c, cl, ["hips"], turn=t)
    block((w + .005, .046, .026), c + Vector((0, 0, .030)), strap, ["hips"], turn=t)
    blob(c + Vector((math.sin(t) * .023, -math.cos(t) * .023, .020)), (.005, .005, .005), GOLD, ["hips"], seg=8)
''',
    "tool_roll": OVER + '''
cl, strap, steel = cloth("Mend", OCHRE_), cloth("Leather", (.085, .042, .022), 0, .55), cloth("Tool steel", (.30, .31, .33), .85, .35)
o = surf(over, .905, .12, .036)
tube(o + Vector((0, -.075, 0)), Vector((0, 1, 0)), [(0, .018, .018), (.003, .030, .030), (.147, .030, .030), (.150, .018, .018)], cl, ["hips"], wide=Vector((0, 0, 1)), sides=14, per=1)
for y in (-.045, .035):
    tube(o + Vector((0, y, 0)), Vector((0, 1, 0)), [(0, .028, .028), (.001, .0325, .0325), (.011, .0325, .0325), (.012, .028, .028)], strap, ["hips"], wide=Vector((0, 0, 1)), sides=14, per=1)
    block((.012, .012, .060), o + Vector((-.012, y + .006, .042)), strap, ["hips"])
for z, l in ((.012, .035), (-.010, .028), (.001, .045)):
    tube(o + Vector((.008 if z < .01 else -.010, -.070, z)), Vector((0, -1, 0)), [(0, .0045, .0045), (l, .0045, .0045), (l + .004, .002, .002)], steel, ["hips"], sides=8, per=1)
''',
    "shoulder_lamp": OVER + '''
case, lens = cloth("Leather", (.085, .042, .022), 0, .55), cloth("Lamp light", (1.0, .42, .12), 0, .4, 3.0)
c = surf(over, 1.262, FRONT + .77, .030)
block((.040, .022, .050), surf(over, 1.262, FRONT + .77, .012), case, ["chest"], turn=.5)
tube(c + Vector((0, .016, 0)), Vector((0, -1, 0)), [(0, .010, .010), (.003, .018, .018), (.034, .019, .019), (.036, .022, .022), (.044, .022, .022), (.045, .017, .017)], GOLD, ["chest"], wide=Vector((1, 0, 0)), sides=14, per=1)
tube(c + Vector((0, -.0275, 0)), Vector((0, -1, 0)), [(0, .017, .017), (.003, .015, .015), (.005, .006, .006)], lens, ["chest"], wide=Vector((1, 0, 0)), sides=14, per=1)
''',
    "scarf": '''
wool = cloth("Scarf", (.36, .055, .03))
for q, (g, z) in enumerate(((.010, 1.356), (.001, 1.378))):
    skin_loops([[Vector(((.066 + g + .019 * math.cos(b)) * math.cos(TAU * k / 32), .019 + (.066 + g + .019 * math.cos(b)) * math.sin(TAU * k / 32), z + .016 * math.sin(b) + .003 * math.sin(TAU * k / 32 * 2 + q)))
                 for k in range(32)] for b in [TAU * j / 8 for j in range(9)]], wool, ["chest"], cap=False)
tail = [(z, a + .008, b + .008, c) for z, a, b, c in QUILT]
panel(FRONT - .36, FRONT - .10, 1.17, 1.350, .014, wool, ["chest"], tail, n=4, m=7)
ribbon([(FRONT - .36, 1.19), (FRONT - .10, 1.19)], .004, GOLD, ["chest"], tail, .016, 4)
''',
}
END = '''
import os as _os
rig = None
if RIGGED:
    rig = bpy.data.objects.new("AmaritRig", bpy.data.armatures.new("AmaritRig"))
    bpy.context.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    for name, (h, t, parent) in BONES.items():
        eb = rig.data.edit_bones.new(name)
        eb.head, eb.tail = h, t
        if parent:
            eb.parent = rig.data.edit_bones[parent]
    bpy.ops.object.mode_set(mode="OBJECT")
    for o in [o for o in bpy.data.objects if o.type == "MESH"]:
        o.parent = rig
        o.modifiers.new("Armature", "ARMATURE").object = rig
bpy.ops.object.select_all(action="SELECT")
bpy.ops.export_scene.gltf(filepath=OUT, export_format="GLB", use_selection=True, export_animations=False, export_apply=False)
print("PART OK", _os.path.basename(OUT), {o.name: sum(len(p.vertices) - 2 for p in o.data.polygons) for o in bpy.data.objects if o.type == "MESH"}, flush=True)
'''
os.makedirs(os.path.join(HERE, "parts"), exist_ok=True)
for name, text in {"uniform": UNIFORM, "uniform_mended": MENDED, "apron": APRON, "coat": COAT, "gown": GOWN, "field": FIELD, **GEAR}.items():
    rigged = name not in GEAR
    ns = {"__file__": os.path.join(HERE, "..", "build_character.py"), "__name__": name, "RIGGED": rigged, "OUT": os.path.join(HERE, "parts", name + ".glb")}
    exec(compile(SETUP + KIT + text + ("" if rigged else f'\nfinish("Gear_{name}")\n') + END, name, "exec"), ns)
