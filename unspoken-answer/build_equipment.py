"""Builds the Selvane's three hand-held tools and shows them in use.

Run:  python ../tools/run_blender.py build_equipment.py [view names]      (after build_character.py)

last_word.glb     melee: a flat bar; the blade folds along the knuckles as a guard and swings out into a short sword
quiet_word.glb    long range: a two-handed pulse emitter that packs down into a plain closed case
patient_ear.glb   science: a listening probe whose facets open over a sensor array, read through a small eyepiece
Also writes renders 19 and 20. Metres; origin at the main grip, -Y forward along the forearm, +Z towards the thumb.
"""
import os
HERE = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(HERE, "build_ship.py"), encoding="utf8") as f:
    exec(f.read().split("# ======================== KIT END")[0])
SELVANE_GUEST = True
with open(os.path.join(HERE, "build_character.py"), encoding="utf8") as f:
    exec(f.read().split("# ======================== SHARED END")[0])


def oval(rx, ry, z, cut=.45, y=0.0):
    """A cut-corner ring for grips and housings, in the XY plane."""
    return [Vector((px * rx, y + py * ry, z)) for px, py in ((-1 + cut, -1), (1 - cut, -1), (1, -1 + cut), (1, 1 - cut), (1 - cut, 1), (-1 + cut, 1), (-1, 1 - cut), (-1, -1 + cut))]


def section(hx, z0, z1, y, cut=.012):
    """The same ring standing up in the XZ plane at y."""
    return [Vector(p) for p in ((-hx + cut, y, z0), (hx - cut, y, z0), (hx, y, z0 + cut), (hx, y, z1 - cut), (hx - cut, y, z1), (-hx + cut, y, z1), (-hx, y, z1 - cut), (-hx, y, z0 + cut))]


def screws(bm, points, normal, r=.0022):
    for p in points:
        turned(bm, basis(Z if abs(Vector(normal).z) < .9 else X, normal, p), ((0, r), (.0008, r * .9)), SILVER, 6)


def handle(bm, z0, z1, rx=.0125, ry=.0165, ribs=7):
    """Ribbed grip sized to a Selvane fist."""
    loft(bm, [oval(rx * .92, ry * .92, z0), oval(rx, ry, z0 + .006), oval(rx, ry, z1 - .006), oval(rx * .92, ry * .92, z1)], BLACK)
    for i in range(ribs):
        z = z0 + (i + 1) * (z1 - z0) / (ribs + 1)
        loft(bm, [oval(rx, ry, z - .0025), oval(rx + .0010, ry + .0010, z - .0015), oval(rx + .0010, ry + .0010, z + .0015), oval(rx, ry, z + .0025)], PLUM, False)


grip_empties = lambda root_, *more: [new_empty(n, p, m, .03, "ARROWS") for n, p, m in (("Grip_Main", root_, Matrix()), *more)]

# ================================================================ Last Word
word = new_empty("LastWord", None, size=.1)
bm = bmesh.new()
handle(bm, -.062, .046, ribs=13)
loft(bm, [oval(.012, .016, -.098), oval(.0155, .021, -.092), oval(.0155, .021, -.068), oval(.013, .017, -.062)], SILVER)      # power cell in the pommel
loft(bm, [oval(.0160, .0215, -.084), oval(.0160, .0215, -.081)], LIGHT)
loft(bm, [oval(.013, .017, .046), oval(.0165, .024, .052), oval(.0165, .024, .060)], SILVER)
rail = lambda x, y0, y1, z0, z1: [Vector((x, y, z)) for y, z in ((y0, z0), (y1, z0), (y1, z1), (y0, z1))]
for s in (-1, 1):                                    # two cheek plates carry the hinge ahead of the hand
    outline = lambda x: [Vector((x, y, z)) for y, z in ((.022, .058), (.022, .082), (.004, .106), (-.050, .128), (-.080, .128), (-.088, .118), (-.088, .100), (-.070, .092), (-.024, .072), (-.020, .058))]
    loft(bm, [outline(s * .0062), outline(s * .0130)] if s > 0 else [outline(s * .0130), outline(s * .0062)], PLUM)
    screws(bm, [(s * .013, .012, .074), (s * .013, -.034, .100), (s * .013, .002, .092)], (s, 0, 0))
    turned(bm, basis(Y, (s, 0, 0), (s * .0130, -.074, .112)), ((0, .0090), (.0018, .0090), (.0024, .0060), (.0012, .0040)), SILVER, 28)
box(bm, T(0, .010, .076), (.0126, .022, .030), BLACK)
box(bm, T(0, .0235, .070), (.010, .004, .014), LIGHT)      # safety catch under the thumb
finish(bm, "LastWord_Grip", word)
hinge = new_empty("LastWord_Hinge", word, T(0, -.074, .112), .03)
bm = bmesh.new()                                     # drawn folded: it runs down in front of the knuckles
prof = [(.012, .010), (-.014, .010), (-.0165, 0), (-.0165, -.250), (.004, -.315), (.012, -.290)]      # (y, z) from the hinge; the point leads
core_ = [(.006, .004), (-.008, .004), (-.0095, -.008), (-.0095, -.246), (.002, -.290), (.006, -.276)]
ring = lambda q, x: [Vector((x, y, z)) for y, z in q]
loft(bm, [ring(prof, 0), ring(core_, .0042)], SILVER, False)
loft(bm, [ring(core_, -.0042), ring(prof, 0)], SILVER, False)
poly(bm, ring(core_, .0042), PLUM)
poly(bm, ring(core_, -.0042)[::-1], PLUM)
for s in (-1, 1):                                    # a hot filament set behind the cutting edge
    box(bm, T(s * .0036, -.0118, -.128) , (.0022, .0016, .232), LIGHT)
    for i in range(8):
        box(bm, T(s * .0044, -.0015, -.030 - i * .029), (.0012, .006, .018), BLACK)
turned(bm, basis(Y, X, (-.0058, 0, 0)), ((0, .0090), (.0012, .0105), (.0104, .0105), (.0116, .0090)), SILVER, 44)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
blade = finish(bm, "LastWord_Blade", hinge)
keys("Blade_Extend", blade, "rotation_euler", [(1, (0, 0, 0)), (4, (0, 0, 0)), (18, (math.radians(-186), 0, 0)), (22, (math.radians(-180), 0, 0))])
exhaust_empty("Tip", blade, (0, .004, -.315), (0, 0, -1), .03)
grip_empties(word, ("Holster", word, T(0, .024, .02)))
collision("LastWord_Grip", word, oval(.0165, .024, -.098) + [Vector((x, y, z)) for x in (-.013, .013) for y, z in ((.022, .10), (-.088, .128), (-.088, .10))])
collision("LastWord_Blade", blade, ring(prof, -.004) + ring(prof, .004))

# ================================================================ Quiet Word
quiet = new_empty("QuietWord", None, size=.1)
hx, z0, z1 = .031, .078, .172
bm = bmesh.new()
# the case: a hollow housing so the barrel and the stock can slide in and out of it
outer = [section(hx - .004, z0 + .004, z1 - .004, -.300), section(hx, z0, z1, -.294), section(hx, z0, z1, .134), section(hx - .004, z0 + .004, z1 - .004, .140)]
loft(bm, outer, PLUM, False)
for y, s in ((-.300, 1), (.140, -1)):                # framed mouths at both ends
    a, b_, c = section(hx - .004, z0 + .004, z1 - .004, y), section(.021, z0 + .018, z1 - .020, y, .006), section(.021, z0 + .018, z1 - .020, y + s * .050, .006)
    for p, q in ((a, b_), (b_, c)):
        bridge(bm, p, q, SILVER) if s < 0 else bridge(bm, q, p, SILVER)
    poly(bm, c if s < 0 else c[::-1], BLACK)
for s in (-1, 1):                                    # skirts hide the folded grips
    for y0, y1 in ((-.292, -.060), (.026, .132)):
        loft(bm, [[Vector((s * x, y, z)) for x, y, z in ((hx - .005, y0, z0 + .004), (hx - .005, y1, z0 + .004), (hx, y1, z0 + .010), (hx, y0, z0 + .010))],
                  [Vector((s * x, y, z)) for x, y, z in ((hx - .005, y0 + .008, z0 - .030), (hx - .005, y1 - .008, z0 - .030), (hx, y1 - .008, z0 - .030), (hx, y0 + .008, z0 - .030))]], PLUM)
    screws(bm, [(s * hx, y, z) for y in (-.27, -.17, -.07, .05, .115) for z in (z0 + .016, z1 - .018)], (s, 0, 0))
    box(bm, T(s * hx, -.180, .128), (.003, .150, .003), BLACK)          # vents and a facet line
    for i in range(6):
        box(bm, T(s * hx, -.125 + i * .013, .108) @ R(24, "X"), (.003, .004, .020), BLACK)
    box(bm, T(s * hx, .080, .125), (.004, .058, .050), BLACK)             # cell cover with its latch
    box(bm, T(s * (hx + .002), .104, .125), (.004, .006, .024), SILVER)
    box(bm, T(s * (hx + .002), .074, .142), (.003, .030, .004), LIGHT)
box(bm, T(0, -.02, z1), (.020, .16, .004), BLACK)          # carry strip on top
box(bm, T(hx, .012, .096), (.005, .012, .008), SILVER)    # safety lever by the thumb
finish(bm, "QuietWord_Case", quiet)
bm = bmesh.new()                                     # barrel: three focusing frames round a square emitter
for y in (-.236, -.262, -.288):
    a, b_ = section(.0195, .098, .150, y, .006), section(.0195, .098, .150, y + .010, .006)
    c, d_ = section(.013, .1045, .1435, y, .004), section(.013, .1045, .1435, y + .010, .004)
    for p, q in ((c, a), (a, b_), (b_, d_), (d_, c)):
        bridge(bm, p, q, SILVER)
for sx, z in ((-1, .102), (1, .102), (1, .146), (-1, .146)):
    rod(bm, (sx * .0165, -.284, z), (sx * .0165, -.050, z), .0022, SILVER, 8)
loft(bm, [section(.010, .1085, .1395, -.050, .003), section(.010, .1085, .1395, -.200, .003), section(.0125, .105, .143, -.226, .004), section(.0125, .105, .143, -.284, .004)], BLACK)
loft(bm, [section(.0085, .110, .138, -.284, .003), section(.0085, .110, .138, -.2855, .003)], LIGHT)
box(bm, T(0, -.2975, .124), (.0350, .004, .048), PLUM)     # front lid, split round the emitter
box(bm, T(0, -.2998, .124), (.012, .002, .026), LIGHT)
barrel = finish(bm, "QuietWord_Barrel", quiet)
keys("Case_Unpack", barrel, "location", [(1, (0, 0, 0)), (6, (0, 0, 0)), (28, (0, -.170, 0))])
exhaust_empty("Muzzle", barrel, (0, -.302, .124), -Y, .04)
bm = bmesh.new()                                     # stock: two rails and a shoulder plate that is also the rear lid
for s in (-1, 1):
    rod(bm, (s * .015, .136, .137), (s * .015, .0905, .137), .0035, SILVER, 10)
    rod(bm, (s * .015, .136, .112), (s * .015, .0905, .112), .0035, SILVER, 10)
loft(bm, [section(.0195, .098, .150, .132, .005), section(.0195, .098, .150, .142, .005)], BLACK)
loft(bm, [section(.022, .092, .156, .142, .008), section(.020, .094, .154, .150, .008)], PLUM)
stock = finish(bm, "QuietWord_Stock", quiet)
bm = bmesh.new()                                     # sleeve that follows the shoulder plate halfway
for s in (-1, 1):
    for z in (.137, .112):
        rod(bm, (s * .015, .130, z), (s * .015, .0905, z), .0050, BLACK, 10)
sleeve = finish(bm, "QuietWord_StockSleeve", quiet)
keys("Case_Unpack", stock, "location", [(1, (0, 0, 0)), (6, (0, 0, 0)), (28, (0, .080, 0))])
keys("Case_Unpack", sleeve, "location", [(1, (0, 0, 0)), (6, (0, 0, 0)), (28, (0, .040, 0))])


def folding_grip(name, y, forward, ln, clip_):
    """A grip on a pin at the belly of the case. Stowed it lies flat between the skirts."""
    s = -1 if forward else 1
    pin = new_empty(f"{name}_Pin", quiet, T(0, y, .070), .02)
    bm = bmesh.new()
    handle(bm, -ln, -.012, .0115, .0155, 6)
    loft(bm, [oval(.0115, .0155, -ln - .008), oval(.0140, .0190, -ln)], SILVER)
    loft(bm, [oval(.0125, .015, -.013), oval(.0125, .012, .006)], SILVER)
    rod(bm, (-.0155, 0, 0), (.0155, 0, 0), .0045, SILVER, 10)
    g = finish(bm, name, pin)
    a = math.radians(90 * s)
    g.rotation_euler = (a, 0, 0)
    keys(clip_, g, "rotation_euler", [(1, (a, 0, 0)), (20, (a, 0, 0)), (40, (0, 0, 0))])
    return g


main = folding_grip("QuietWord_Grip", 0, False, .122, "Case_Unpack")
fore_ = folding_grip("QuietWord_ForeGrip", -.150, True, .112, "Case_Unpack")
bm = bmesh.new()                                     # trigger bar, uncovered as the grip swings down
box(bm, T(0, -.028, .064), (.007, .006, .026), SILVER)
box(bm, T(0, -.0315, .056), (.007, .003, .010), LIGHT)
finish(bm, "QuietWord_Trigger", quiet)
eye = new_empty("QuietWord_SightPin", quiet, T(0, .020, z1 + .002), .02)
bm = bmesh.new()                                     # fold-up sight: a frame round a dark lens
for sx in (-1, 1):
    box(bm, T(sx * .0125, -.018, .0025), (.004, .036, .005), SILVER)
for y in (-.002, -.034):
    box(bm, T(0, y, .0025), (.029, .004, .005), SILVER)
box(bm, T(0, -.018, .0025), (.021, .028, .0015), GLASS)
box(bm, T(0, -.018, .0036), (.007, .0012, .0008), LIGHT)
sight = finish(bm, "QuietWord_Sight", eye)
keys("Case_Unpack", sight, "rotation_euler", [(1, (0, 0, 0)), (26, (0, 0, 0)), (45, (math.radians(-90), 0, 0))])
new_empty("Grip_Main", main, T(0, 0, -.070), .03, "ARROWS")
new_empty("Grip_Off", fore_, T(0, 0, -.064), .03, "ARROWS")
new_empty("Holster", quiet, T(0, -.02, z1), .03, "ARROWS")
collision("QuietWord", quiet, section(hx, z0 - .03, z1, -.30) + section(hx, z0 - .03, z1, .15))

# ================================================================ Patient Ear
ear = new_empty("PatientEar", None, size=.1)
bm = bmesh.new()
handle(bm, -.060, .044)
loft(bm, [oval(.012, .016, -.082), oval(.0155, .021, -.077), oval(.0155, .021, -.064), oval(.013, .017, -.060)], SILVER)
loft(bm, [oval(.013, .017, .044), oval(.018, .024, .054), oval(.020, .028, .064)], SILVER)
H0 = .104                                            # axis height of the listening head
hexy = lambda r, y, dz=0: [Vector((r * math.cos(math.pi * (k + .5) / 3), y, H0 + dz + r * math.sin(math.pi * (k + .5) / 3))) for k in range(6)][::-1]
loft(bm, [hexy(.030, .052), hexy(.038, .044), hexy(.043, -.020), hexy(.043, -.052)], PLUM, False)
poly(bm, hexy(.030, .052)[::-1], BLACK)
loft(bm, [hexy(.043, -.052), hexy(.0455, -.054), hexy(.0455, -.062), hexy(.040, -.062), hexy(.038, -.030)], SILVER, False)
poly(bm, hexy(.038, -.030), BLACK)
loft(bm, [hexy(.0435, -.006), hexy(.0450, -.008), hexy(.0450, -.013), hexy(.0435, -.015)], BLACK, False)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
for i in range(-3, 4):                               # sensor array: hexagonal tiles, some of them lit
    for j in range(-3, 4):
        x, z = .0092 * (i + j / 2), .0092 * .87 * j
        if max(abs(i), abs(j), abs(i + j)) <= 3:
            turned(bm, basis(X, -Y, (x, -.030, H0 + z)), ((0, .0048), (.0035, .0048), (.0045, .0035)), LIGHT if (i * 5 + j * 3) % 7 == 0 else GLASS if (i + j) % 2 else SILVER, 6)
f_ = T(0, .046, H0 + .008) @ R(-90 + 14, "X")        # eyepiece at the back, tipped up to the eye
turned(bm, f_, ((-.004, .0125), (.016, .0125), (.018, .0150), (.030, .0165), (.034, .0150), (.030, .0115), (.020, .0100)), BLACK, 18, False)
turned(bm, f_, ((.0195, .001), (.020, .0100)), GLASS, 18)
turned(bm, f_, ((.004, .0138), (.010, .0138)), SILVER, 18)
turned(bm, basis(Y, X, (.0150, .006, .060)), ((-.030, .0085), (-.029, .0095), (-.001, .0095), (0, .0085)), BLACK, 14)      # tuning wheel under the thumb
for i in range(3):
    box(bm, T((i - 1) * .009, .0275, .0600), (.006, .003, .005), LIGHT if i == 1 else SILVER)
screws(bm, [tuple(p) for p in hexy(.0372, .0445)], Y, .002)
finish(bm, "PatientEar_Body", ear)
rim_ = hexy(.0445, -.0625)
apex = Vector((0, -.088, H0))
for i in range(6):                                   # six facets close over the array and fold back to make a dish
    a, b_ = rim_[i], rim_[(i + 1) % 6]
    mid = (a + b_) / 2
    ax = (b_ - a).normalized()
    out = Vector((mid.x, 0, mid.z - H0)).normalized()
    pin = new_empty(f"PatientEar_Pin{i + 1}", ear, basis(ax, -Y, mid), .01)
    inv = pin.matrix_basis.inverted()
    p0, p1, p2 = (inv @ (v + (mid - v) * .03) for v in (a, b_, apex))
    bm = bmesh.new()
    nrm = (p1 - p0).cross(p2 - p0).normalized()
    if (pin.matrix_basis.to_3x3() @ nrm).y > 0:
        nrm.negate()
    th = nrm * .0028
    face = [p0, p1, p2]
    loft(bm, [[p - th for p in face], face], PLUM)
    cen = (p0 + p1 + p2) / 3
    small = [cen + (p - cen) * .72 for p in face]
    loft(bm, [[p - th * 1.0 for p in small], [p - th * 1.45 for p in small]], SILVER)
    e0, e1 = [cen + (p - cen) * .55 - th * 1.6 for p in (p0, p1)]
    rod(bm, e0, e1, .0010, LIGHT, 6)
    rod(bm, p0.lerp(p1, .15), p0.lerp(p1, .85), .0020, SILVER, 8)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    petal = finish(bm, f"PatientEar_Petal{i + 1}", pin)
    swing_ = 1 if (Matrix.Rotation(.3, 3, "X") @ p2).z < 0 or (pin.matrix_basis.to_3x3() @ (Matrix.Rotation(.3, 3, "X") @ p2)).dot(out) > (pin.matrix_basis.to_3x3() @ p2).dot(out) else -1
    keys("Sensor_Open", petal, "rotation_euler", [(1, (0, 0, 0)), (4 + i * 2, (0, 0, 0)), (28 + i * 2, (math.radians(112) * swing_, 0, 0)), (40, (math.radians(108) * swing_, 0, 0))])
exhaust_empty("Sensor", ear, (0, -.035, H0), -Y, .03)
grip_empties(ear, ("Holster", ear, T(0, .024, .02)))
collision("PatientEar", ear, oval(.0155, .021, -.082) + [Vector((x, y, z)) for x in (-.044, .044) for y in (-.088, .08) for z in (H0 - .044, H0 + .044)])

# ================================================================ export
ITEMS = {"last_word": word, "quiet_word": quiet, "patient_ear": ear}
GROUPS = {k: [o, *o.children_recursive] for k, o in ITEMS.items()}
ALL = [o for g in GROUPS.values() for o in g]
unwrap(ALL)
bpy.context.view_layer.update()
REST = {o: o.matrix_basis.copy() for o in ALL}
for c in CLIPS:
    make_track(c, REST)
scene.frame_start, scene.frame_end = 1, 45
SHARED_ = {o: o.name.split(".")[0] for o in ALL if o.type == "EMPTY" and o.name.split(".")[0] in ("Grip_Main", "Holster")}
for k, g in GROUPS.items():
    for i, o in enumerate(SHARED_):
        o.name = f"tmp{i}"
    for o in g:
        if o in SHARED_:
            o.name = SHARED_[o]
    export(k + ".glb", g, REST)
    box_ = [o.matrix_world @ Vector(c) for o in g if o.type == "MESH" and not o.name.startswith("Collision_") for c in o.bound_box]
    print("ITEM", k, "tris", count_tris([o for o in g if not o.name.startswith("Collision_")]), "size", [round(max(p[i] for p in box_) - min(p[i] for p in box_), 3) for i in range(3)],
          "materials", len({m for o in g if o.type == "MESH" and not o.name.startswith("Collision_") for m in o.data.materials}))
print("CLIPS", clip_lengths())

# ================================================================ presentation
for o in ALL:
    if o.name.startswith("Collision_"):
        o.hide_render = True
cam = studio((1600, 900))
show(REST, "Blade_Extend", "Case_Unpack", "Sensor_Open")
scene.frame_set(45)
bench = bmesh.new()
box(bench, T(0, 0, .97), (1.7, .72, .06), BLACK)
for x in (-.852, .852):
    box(bench, T(x, 0, .97), (.012, .72, .064), SILVER)
box(bench, T(0, -.362, .97), (1.7, .012, .064), SILVER)
bench = finish(bench, "Bench", None)
word.matrix_basis = T(.02, -.20, 1.013) @ R(90, "Y") @ R(180, "X")
ear.matrix_basis = T(.46, -.04, 1.084) @ R(-64, "Z")
quiet.matrix_basis = T(-.24, .10, 1.031) @ R(180, "Z") @ R(-90, "Y") @ R(90, "X")
bpy.context.view_layer.update()
picture(cam, "19_equipment", (0, -1.45, 1.92), (.04, -.02, 1.06), 40)
bench.hide_render = True

# ---- held: the crew member with Quiet Word raised, then each of the others
with bpy.data.libraries.load(os.path.join(HERE, "selvane_crew.blend")) as (src, dst):
    dst.objects = [n for n in src.objects if n in ("SelvaneRig", "SelvaneCrew", "SelvaneHead", "RankBar_1", "RankBar_2", "RankBar_3", "Hand_L", "Hand_R")]
for o in dst.objects:
    scene.collection.objects.link(o)
rig = next(o for o in dst.objects if o.type == "ARMATURE")
rig.animation_data.action = None
hand_r = next(o for o in dst.objects if o.name.startswith("Hand_R"))
hand_l = next(o for o in dst.objects if o.name.startswith("Hand_L"))


def hold(turns, *visible):
    pose(rig, turns)
    bpy.context.view_layer.update()
    for k, g in GROUPS.items():
        for o in g:
            o.hide_render = k not in visible or o.name.startswith("Collision_")


CLOSED = lambda tag, sx, a=66, b_=62: {f"fingers_{tag}": [(Y, sx * a)], f"fingertips_{tag}": [(Y, sx * b_)]}


def reach(tag, sx, target, forward, up, pull=0):
    """Solves shoulder and elbow so the hand empty lands on target with its axes along forward and up."""
    o = side(SHOULDER, sx)
    names = [f"upper_arm_{tag}", f"forearm_{tag}", f"hand_{tag}"]
    rest = {n: rig.data.bones[n].matrix_local.to_3x3() for n in names}
    d = side(ARM_DIR, sx)
    # hand orientation: rest empty axes to wanted axes
    e0 = Matrix((Vector((-d).cross(-Y)), -d, -Y)).transposed()
    f, u = Vector(forward).normalized(), Vector(up)
    u = (u - f * u.dot(f)).normalized()
    want = Matrix(((-f).cross(u), -f, u)).transposed() @ e0.inverted()       # world rotation of the hand from rest
    palm = d * .640 + Vector((-sx * .766, 0, -.643)) * .034
    wrist = Vector(target) - want @ (palm - d * .56)
    v = wrist - o
    a, b_, c = .29, .27, min(v.length, .555)
    v.normalize()
    pole = Vector((sx * .55, .25, -1)) if not pull else Vector(pull)
    n = (pole - v * pole.dot(v)).normalized()
    ca = (a * a + c * c - b_ * b_) / (2 * a * c)
    elbow = o + v * a * ca + n * a * math.sqrt(max(0, 1 - ca * ca))
    wrist = o + v * c
    q1 = d.rotation_difference(elbow - o)
    q2 = d.rotation_difference(wrist - elbow)
    world = {names[0]: q1.to_matrix(), names[1]: q2.to_matrix(), names[2]: want}
    before = Matrix.Identity(3)
    for n_ in names:                                 # each bone's own turn, seen from its parent
        pb = rig.pose.bones[n_]
        local = before.inverted() @ world[n_]
        r = rest[n_]
        pb.rotation_quaternion = (r.inverted() @ local @ r).to_quaternion()
        before = world[n_]


def attach(item, hand):
    bpy.context.view_layer.update()
    g = next(o for o in GROUPS[item] if o.name.split(".")[0] in ("Grip_Main",) or SHARED_.get(o) == "Grip_Main")
    root_ = ITEMS[item]
    root_.matrix_world = hand.matrix_world.normalized() @ (root_.matrix_world.inverted() @ g.matrix_world).inverted()
    bpy.context.view_layer.update()


aim = {**stand(), **CLOSED("R", -1), **CLOSED("L", 1), "chest": [(Z, -22)], "neck": [(Z, 10)], "head": [(Z, 12)]}
hold({**aim, "chest": [], "neck": [], "head": [(X, 3)]}, "quiet_word")
fwd = Vector((-.10, -1, -.02)).normalized()
base_ = Vector((-.10, -.27, 1.30))
reach("R", -1, base_, fwd, Z)
off = base_ + fwd * .150 + Vector((0, 0, .008))
reach("L", 1, off, fwd, Z)
attach("quiet_word", hand_r)
scene.render.resolution_x, scene.render.resolution_y = 900, 1200
picture(cam, "20_equipment_held", (-2.9, -3.5, 1.25), (0, -.10, .905), 74)
picture(cam, "test_grip_a", (1.0, -1.3, 1.25), (-.12, -.36, 1.27), 95)
picture(cam, "test_grip_b", (-1.3, -.9, 1.10), (-.12, -.36, 1.27), 95)
hold({**stand(), **CLOSED("R", -1)}, "last_word")
reach("R", -1, (-.26, -.34, 1.16), (-.1, -1, .15), (0, -.35, 1))
attach("last_word", hand_r)
picture(cam, "test_held_blade", (-1.2, -1.9, 1.5), (-.15, -.2, 1.25), 50)
hold({**stand(), **CLOSED("R", -1)}, "patient_ear")
reach("R", -1, (-.10, -.27, 1.52), (.05, -1, 0), Z)
attach("patient_ear", hand_r)
picture(cam, "test_held_ear", (-1.2, -1.9, 1.7), (-.05, -.2, 1.5), 60)
print("BUILD OK")
