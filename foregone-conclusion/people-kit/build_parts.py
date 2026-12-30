"""Builds what the Kesh people kit is made of: outfits, gear and batch marks, one small .glb each, in people-kit/parts.

Run:  python ..\\..\\tools\\run_blender.py build_parts.py [names]      names: uniform first field resident townsperson elder gear
Then: python ..\\..\\tools\\run_blender.py ..\\..\\tools\\people_kit.py spec.json

Same body, skeleton and cuts as kesh_crew.glb and the civilians, with fewer polygons so there is room for gear. The
colors that change from person to person each have their own material: Role cloth, Issue tunic, Keepsake cloth, Patch
cloth and Knotted cord. The game, and spec.json, dye them by name.
"""
import os
import sys

PARENT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.dont_write_bytecode = True
sys.path.insert(0, PARENT)
from build_civilians import *  # noqa: E402,F403
import kesh  # noqa: E402
import movement  # noqa: E402

PARTS = os.path.join(PARENT, "people-kit", "parts")
OWN = dict(role=("Role cloth", (.42, .66, .035), 0, .82), keep=("Keepsake cloth", (.40, .16, .05), 0, .92), patch=("Patch cloth", (.09, .08, .13), 0, .92),
           canvas=("Issue canvas", (.085, .085, .070), 0, .90), field=("Field cloth", (.115, .110, .085), 0, .88), vest=("Quilted vest", (.050, .044, .070), 0, .85),
           wrap=("Wrap cloth", (.30, .27, .19), 0, .92), steel=("Worn steel", (.30, .31, .33), .85, .42), lamp=("Kit lamp", (.75, 1.0, .35), 0, .4, 3.0))
for k_, v_ in OWN.items():
    kesh.PAINT[k_] = v_


class Light(Body):
    """The same shapes with fewer sides."""

    def stack(self, rows, mat, bones, x=0.0, sides=32, per=4, cap=True):
        super().stack(rows, mat, bones, x, 30 if sides > 30 else 18, min(per, 2), cap)

    def tube(self, origin, direction, rows, mat, bones, wide=(0, 1, 0), sides=20, per=3, cap=True):
        super().tube(origin, direction, rows, mat, bones, wide, sides if sides < 14 else max(14, round(sides * .75)), min(per, 2), cap)


def export(rig, name):
    os.makedirs(PARTS, exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    for ob in [rig, *rig.children_recursive]:
        ob.select_set(True)
    n = 0
    for o in rig.children_recursive:
        if o.type == "MESH":
            o.data.calc_loop_triangles()
            n += len(o.data.loop_triangles)
    bpy.ops.export_scene.gltf(filepath=os.path.join(PARTS, name + ".glb"), export_format="GLB", use_selection=True, export_apply=False, export_skins=True, export_animations=False)
    print("PART OK", name, n, "triangles", flush=True)


def finish(name, shapes, mats):
    """shapes: {object name: Body}. All end up on one skeleton."""
    rig = None
    for k, b in shapes.items():
        r, o = b.build(k, mats)
        o.name = o.data.name = k
        if rig is None:
            rig = r
        else:
            o.parent = rig
            o.modifiers["Armature"].object = rig
            bpy.data.objects.remove(r)
    export(rig, name)
    if "KitBody" in shapes:
        path = os.path.join(PARTS, name + ".glb")
        glb = movement.Glb(path)
        Headless(glb, movement.DEFAULTS).fix_weights(True, HOW["hem_fix"])
        glb.save(path)


class Headless(movement.Rig):
    """The shared weight fixes (soles, coat fronts that follow the legs) for an outfit, which has no head to measure."""

    def _proportions(self):
        pass


def bars(C):
    out = {}
    for i in range(3):
        b = Light()
        patch(b, TORSO, 1.418 - i * .022, 1.431 - i * .022, -68, -50, .0045 + LIFT, C["count"], ["chest"], 1, 5)
        out[f"RankBar_{i + 1}"] = b
    return out


LIFT = 0.0


def issue(b, C):
    """The ship uniform. Role shows on collar, cuffs and a broad band on both arms, so it reads from any side."""
    trunk = ["hips", "spine", "chest"]
    legs(b, C["trousers"])
    boots(b, C["boots"])
    b.stack(TORSO, C["tunic"], trunk, sides=48, per=4)
    skirt(b, .872, C["tunic"], .020, sides=32)
    b.band(TORSO, 1.052, 1.098, .0085, C["boots"], ["hips", "spine"], 32)
    patch(b, TORSO, 1.056, 1.094, -99, -81, .0125, C["pale"], ["hips", "spine"], 2, 4)
    patch(b, TORSO, 1.100, 1.592, -92.2, -87.8, .0035, C["trousers"], trunk, 18, 2, sink=.003)
    collar(b, C["role"])
    sleeves(b, C["tunic"])
    for tag in S:
        cuff(b, tag, FORE - .062, FORE - .014, .0050, C["role"])
        cuff(b, tag, .135, .215, .0050, C["role"])
        hand(b, tag, C["skin"], sides=8)


def uniform_part(name):
    global LIFT
    LIFT = 0.0
    start()
    C, mats = paints("skin", "tunic", "trousers", "boots", "pale", "role", "count", "shell")
    b = Light()
    issue(b, C)
    if name == "first":                                                          # the lacquered yoke
        rows = [(z, rx + .010, ry + .011, y) for z, rx, ry, y in catmull(TORSO, 5) if 1.468 <= z <= 1.606]
        inner = [(z, rx - .014, ry - .015, y) for z, rx, ry, y in rows]
        b.skin([[Vector((p * math.cos(a), y + q * math.sin(a), z)) for a in (2 * math.pi * k / 40 for k in range(40))] for z, p, q, y in inner[:1] + rows + inner[-1:]], C["shell"], ["chest"], cap=False)
    finish(name, {"KitBody": b, **bars(C)}, mats)


def around(b, center, half, z0, z1, mat, grow, flare, n=7, m=8):
    """Hanging coat tail, center and half width in degrees (-90 is the front)."""
    _, a, d, c = at_z(TORSO, 1.075)
    loops = []
    for i in range(n + 1):
        u = i / n
        z, g = z0 + (z1 - z0) * u, grow + flare * u ** .8
        q = [rad(center - half + 2 * half * k / m) for k in range(m + 1)]
        ring = lambda gg: [Vector(((a + gg) * math.cos(t), c + (d + gg * 1.7) * math.sin(t), z)) for t in q]
        loops.append(ring(g) + ring(g - .007)[::-1])
    b.skin(loops, mat, HANG)


def field():
    """Landing dress for a wet, stormy home: quilted vest under a shell breastplate, a rolled storm scarf in the role color,
    bare forearms bound in cloth, one shell shoulder, shell knees and short tails that let the legs run."""
    global LIFT
    start()
    C, mats = paints("skin", "field", "boots", "vest", "shell", "role", "wrap", "count")
    b = Light()
    legs(b, C["field"])
    boots(b, C["boots"], .34)
    for tag, sx in S.items():
        b.stack([(.335, .074, .083, .009), (.345, .080, .089, .009), (.365, .079, .087, .009), (.375, .071, .080, .009)], C["wrap"], [f"shin_{tag}"], x=sx * .121, sides=20)
        bones = [f"thigh_{tag}", f"shin_{tag}"]                                  # shell knee, hung from the thigh so it doesn't shear
        rows = []
        for z, w in ((.462, .020), (.475, .038), (.505, .050), (.545, .053), (.585, .048), (.612, .034), (.622, .018)):
            lift = .013 * math.sin(math.pi * (z - .452) / .18)
            rows.append([Vector((sx * .1195 + w * u, -.004 - math.sqrt(max((.071 + .010 * (z - .5)) ** 2 - (w * u * .9) ** 2, 0)) - .004 - lift * (1 - u * u), z)) for u in (-1, -.8, -.4, 0, .4, .8, 1)]
                        + [Vector((sx * .1195 + w * u, -.050, z)) for u in (1, 0, -1)])
        b.skin(rows, C["shell"], [f"thigh_{tag}"])
    b.stack(TORSO, C["field"], TRUNK, sides=40, per=3)
    b.band(TORSO, 1.050, 1.100, .021, C["boots"], ["hips", "spine"], 32)
    patch(b, TORSO, 1.054, 1.096, -98, -82, .026, C["wrap"], ["hips", "spine"], 1, 4)
    n, rows = 5, []                                                              # vest: five quilted rolls
    lo, hi = 1.095, 1.560
    for i in range(n * 4 + 1):
        z = lo + (hi - lo) * i / (n * 4)
        _, rx, ry, yc = at_z(TORSO, z)
        g = .008 + .007 * abs(math.sin(math.pi * i / 4))
        rows.append((z, rx + g, ry + g, yc))
    ends = [(rows[0][0], rows[0][1] - .016, rows[0][2] - .016, rows[0][3]), *rows, (rows[-1][0] + .002, rows[-1][1] - .016, rows[-1][2] - .016, rows[-1][3])]
    b.skin([[Vector((p * math.cos(a), y + q * math.sin(a), z)) for a in (2 * math.pi * k / 32 for k in range(32))] for z, p, q, y in ends], C["vest"], TRUNK, cap=False)
    plate = []                                                                   # breastplate: one smooth shell, higher in the middle
    for i in range(15):
        u = i / 14
        z = 1.245 + .270 * u
        half = 47 * (1 - .55 * abs(2 * u - .9) ** 3.2)
        g = .020 + .012 * math.sin(math.pi * min(max(u, .04), .96)) ** .6
        ang = [rad(-90 + half * v) for v in (-1, -.96, -.84, -.6, -.3, 0, .3, .6, .84, .96, 1)]
        edge = [0, .7, .95, 1, 1, 1, 1, 1, .95, .7, 0]
        plate.append([surf(TORSO, z, a, .012 + (g - .012) * e) for a, e in zip(ang, edge)] + [surf(TORSO, z, a, .004) for a in ang[::-1]])
    b.skin(plate, C["shell"], ["spine", "chest"])
    patch(b, TORSO, 1.268, 1.300, -124, -56, .0335, C["role"], ["spine", "chest"], 2, 12, sink=-.010)
    neck_ = ((1.565, .112), (1.580, .137), (1.605, .143), (1.632, .132), (1.650, .112), (1.652, .096), (1.638, .086), (1.610, .082))
    neckline(b, C["role"], neck_)
    neckline(b, C["role"], ((1.548, .126), (1.555, .150), (1.576, .160), (1.596, .150), (1.602, .130)))
    sleeves(b, C["field"], end=.360)
    for tag in S:
        o, d = limb(tag)
        cuff(b, tag, .322, .366, .009, C["field"], [f"forearm_{tag}"])
        b.tube(o, d, [(.34, .047, .044), (.42, .049, .045), (.50, .040, .036), (FORE - .015, .0325, .0285), (FORE + .006, .031, .025)], C["skin"], [f"forearm_{tag}", f"hand_{tag}"], sides=18)
        ARMR = [(.34, .047, .044), (.42, .049, .045), (.50, .040, .036), (FORE - .015, .0325, .0285)]
        rows = []
        for i in range(13):                                                      # cloth bound round the wrist, in turns
            t = .455 + .095 * i / 12
            p, q = at_t(ARMR, t)
            g = .0035 + .0030 * (i % 3 != 0)
            rows.append((t, p + g, q + g))
        rows = [(rows[0][0], rows[0][1] - .008, rows[0][2] - .008), *rows, (rows[-1][0], rows[-1][1] - .008, rows[-1][2] - .008)]
        Body.tube(b, o, d, rows, C["wrap"], [f"forearm_{tag}"], per=1, sides=14, cap=False)
        hand(b, tag, C["skin"], sides=8)
    o, d = limb("L")                                                             # one shell shoulder, on the side that faces the door
    bones = ["shoulder_L", "upper_arm_L"]
    for t0, t1, g in ((-.050, .070, .017), (.050, .135, .012)):
        rows = []
        for i in range(7):
            t = t0 + (t1 - t0) * i / 6
            p, q = (at_t([(-.068, .010, .010), (-.060, .030, .034), (-.036, .050, .055), (0, .064, .068), (.05, .076, .075), *kesh.ARM[2:]], t))
            rows.append((t, p + g, q + g))
        rows += [(t1 + .001, rows[-1][1] - .012, rows[-1][2] - .012)]
        Body.tube(b, o, d, rows, C["shell"], bones, per=1, sides=18, cap=False)
    cuff(b, "R", .125, .205, .0065, C["role"])
    skirt(b, .905, C["vest"], .012, z0=1.070, grow=.009, sides=32)              # covers the seat; the tails hang outside it
    around(b, 0, 38, 1.075, .845, C["vest"], .014, .030)
    around(b, 180, 38, 1.075, .845, C["vest"], .014, .030)
    around(b, 90, 44, 1.075, .800, C["vest"], .014, .030)
    LIFT = .0325
    finish("field", {"KitBody": b, **bars(C)}, mats)
    LIFT = 0.0


def civilian(kind):
    start()
    C, mats = paints("skin", "boots", "cord", **COLORS[kind])
    b = Light()
    MAKE[kind](b, C)
    finish(kind, {"KitBody": b}, mats)


# ---- things a hand or a friend added -----------------------------------------------------------------------------------
def one(name, fn, *names):
    start()
    C, mats = paints(*names)
    b = Light()
    fn(b, C)
    finish(name, {"KitGear": b}, mats)


def pack(b, C):
    y = lambda z: at_z(TORSO, z)[2] + at_z(TORSO, z)[3]
    b.block(T((0, y(1.36) + .070, 1.345)), (.265, .110, .310), C["canvas"], ["chest"], .022)
    b.block(T((0, y(1.36) + .128, 1.290)), (.190, .040, .150), C["canvas"], ["chest"], .014)
    b.block(T((0, y(1.36) + .150, 1.352)), (.196, .008, .050), C["role"], ["chest"], .003)
    b.tube(Vector((-.165, y(1.36) + .070, 1.540)), X_, [(0, .020, .020), (.004, .046, .046), (.326, .046, .046), (.330, .020, .020)], C["keep"], ["chest"], sides=16, per=1)
    for sx in (-1, 1):
        b.tube(Vector((sx * .085 - .010, y(1.36) + .070, 1.540)), X_, [(0, .049, .049), (.020, .049, .049)], C["boots"], ["chest"], sides=16, per=1, cap=True)
        pts = [surf(TORSO, z, rad(-90 + sx * an), .026) for z, an in ((1.300, 78), (1.355, 58), (1.42, 45), (1.49, 38), (1.545, 36))]
        pts += [surf(TORSO, z, rad(90 - sx * an), .022) for z, an in ((1.565, 50), (1.530, 42), (1.480, 36))]
        loops = []
        for i, p in enumerate(pts):
            t = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
            out = (p - Vector((0, .008, p.z - .03 if i > 2 else p.z))).normalized()
            side = t.cross(out).normalized()
            loops.append([p + side * w + out * h for w, h in ((-.019, -.004), (-.019, .005), (.019, .005), (.019, -.004))])
        b.skin(loops, C["canvas"], ["chest"])


X_ = Vector((1, 0, 0))


def pouches(b, C):
    for a, w, h, m in ((206, .090, .105, "canvas"), (232, .062, .085, "canvas"), (168, .070, .120, "canvas")):
        p = surf(TORSO, 1.040, rad(a), .046)
        m_ = T(p) @ Matrix.Rotation(rad(a + 90), 4, "Z")
        b.block(m_, (w, .044, h), C[m], ["hips"], .009)
        b.block(m_ @ T((0, -.004, h * .30)), (w + .006, .046, h * .42), C["boots"], ["hips"], .006)
    p = surf(TORSO, 1.030, rad(140), .040)
    b.tube(p + Vector((0, 0, -.055)), Z, [(0, .020, .020), (.003, .026, .026), (.105, .026, .026), (.110, .017, .017), (.126, .017, .017)], C["steel"], ["hips"], sides=14, per=1)


def shoulder_lamp(b, C):
    p = surf(TORSO, 1.490, rad(-128), .040)
    b.block(T(p), (.052, .034, .074), C["boots"], ["chest"], .007)
    b.tube(p + Vector((0, -.010, .022)), -Y_, [(0, .019, .019), (.022, .022, .022), (.026, .022, .022)], C["steel"], ["chest"], wide=(1, 0, 0), sides=14, per=1)
    b.tube(p + Vector((0, -.034, .022)), -Y_, [(0, .017, .017), (.004, .017, .017), (.007, .010, .010)], C["lamp"], ["chest"], wide=(1, 0, 0), sides=14, per=1)
    b.block(T(p + Vector((0, -.018, -.018))), (.034, .008, .012), C["role"], ["chest"], .002)


Y_ = Vector((0, 1, 0))
HEAD_MID = Vector((0, -.008, 1.8215))
_tree = []


def skull(az, el, lift):
    """A point on the Kesh head, lifted off the skin. A plain measuring head is built once."""
    if not _tree:
        s = dressed("kesh")
        s["head"] = {**s["head"], "signs": []}
        before = set(bpy.data.objects)
        o = head_model.build("kesh", s, floor=kesh.NECK_FLOOR, clips=False)
        k = (TOP - CHIN) / (2 * o["half_height"])
        v = [Vector(q.co) * k + Vector((0, kesh.HEAD_Y, CHIN + o["half_height"] * k)) for q in o.data.vertices]
        _tree.append(BVHTree.FromPolygons(v, [tuple(p.vertices) for p in o.data.polygons]))
        for q in set(bpy.data.objects) - before:
            bpy.data.objects.remove(q)
    d = Vector((math.sin(rad(az)) * math.cos(rad(el)), -math.cos(rad(az)) * math.cos(rad(el)), math.sin(rad(el))))
    hit = _tree[0].ray_cast(HEAD_MID + d * .4, -d, .5)[0]
    return hit + d * lift


def shell_cap(b, mat, rim, lift, rows=7, cols=28, top=86, inside=.0015):
    """Cloth over the crown, from the rim (a function of the angle round the head) upward."""
    az = [360 * k / cols for k in range(cols)]
    ring = lambda u, l: [skull(a, rim(a) + (top - rim(a)) * u, l) for a in az]
    b.skin([ring(0, inside), *(ring(u / rows, lift * (.55 if u == 0 else 1)) for u in range(rows + 1))], mat, ["head"], cap=True)


def cap(b, C):
    front = lambda a: 27 - 21 * (1 - math.cos(rad(a))) / 2                     # low at the nape, clear of the brow
    shell_cap(b, C["canvas"], front, .010)
    az = [360 * k / 28 for k in range(28)]
    b.skin([[skull(a, front(a) + e, l) for a in az] for e, l in ((-1, .002), (-1, .0125), (9, .0140), (9, .004))], C["role"], ["head"], cap=False)
    visor = []
    for k in range(9):
        a = -44 + 11 * k
        e = 1 - (abs(a) / 48) ** 2.2
        p = skull(a, 27, .011)
        out = Vector((math.sin(rad(a * .55)), -math.cos(rad(a * .55)), -.30)).normalized()
        visor.append([p + Vector((0, 0, .003)), p + out * (.040 * e + .002) + Vector((0, 0, .002)), p + out * (.040 * e + .002) - Vector((0, 0, .002)), p - Vector((0, 0, .003))])
    b.skin(visor, C["canvas"], ["head"])


def headwrap(b, C):
    """Storm cloth wound round the head: the same length of cloth every Kesh is issued, and no two wind it alike."""
    front = lambda a: 28 - 20 * (1 - math.cos(rad(a))) / 2
    shell_cap(b, C["keep"], front, .008)
    for base, tilt, wide, l in ((2, 5, 11, .016), (11, -6, 11, .0145), (21, 4, 11, .013)):
        az = [360 * k / 28 for k in range(28)]
        mid = lambda a: front(a) + base + tilt * math.sin(rad(a)) + 2
        b.skin([[skull(a, mid(a) + wide * e, q) for a in az] for e, q in ((-.5, .003), (-.42, l * .8), (0, l), (.42, l * .8), (.5, .003))], C["keep"], ["head"], cap=False)
    knot = skull(168, 14, .014)
    b.blob(knot, (.021, .016, .017), C["keep"], ["head"], u=12, v=8)
    for sx, long in ((-1, .105), (1, .075)):
        pts = [knot + Vector((sx * (.004 + .022 * u), .006 + .012 * math.sin(u * 2.4), -long * u)) for u in (0, .25, .5, .75, 1)]
        b.skin([[p + Vector((w * (1 + .5 * i / 4), h, 0)) for w, h in ((-.012, -.002), (.012, -.002), (.012, .002), (-.012, .002))] for i, p in enumerate(pts)], C["keep"], ["head"])


def headset(b, C):
    arc = [skull(-90, 14 + 76 * k / 8, .007) for k in range(9)] + [skull(90, 90 - 76 * k / 8, .007) for k in range(1, 9)]
    b.skin([[p + Vector((0, w, 0)) + (p - HEAD_MID).normalized() * h for w, h in ((-.008, -.003), (-.008, .003), (.008, .003), (.008, -.003))] for p in arc], C["boots"], ["head"])
    for sx in (-1, 1):
        p = skull(sx * 90, 10, -.004)
        b.tube(p, Vector((sx, 0, 0)), [(0, .020, .024), (.004, .027, .031), (.018, .027, .031), (.023, .018, .021)], C["boots"], ["head"], sides=18, per=1)
        b.tube(p + Vector((sx * .0225, 0, 0)), Vector((sx, 0, 0)), [(0, .013, .015), (.003, .013, .015)], C["role"], ["head"], sides=14, per=1)
    boom = [skull(-88, 4, .016), skull(-76, -6, .020), skull(-62, -16, .020), skull(-50, -24, .018), skull(-40, -30, .016)]
    cord(b, boom, C["steel"], ["head"], .0028)
    b.blob(boom[-1], (.008, .007, .007), C["boots"], ["head"], u=10, v=6)


def cord_frame(a=-28, lift=.012):
    p, out = surf(TORSO, 1.074, rad(a), lift), Vector((math.cos(rad(a)), math.sin(rad(a)), 0))
    return p, out, Vector((-out.y, out.x, 0))


def cord_short(b, C):
    p, out, side = cord_frame(lift=.026)
    cord(b, [p + side * .010 * math.sin(k * .7) + out * (.003 + .0022 * k) - Z * .013 * k for k in range(9)], C["cord"], ["hips"], knots=(0, 2, 4, 5, 7, 8))


def cord_loops(b, C):
    p, out, side = cord_frame(lift=.026)
    for r, drop in ((.018, .034), (.026, .056)):
        cord(b, [p + side * r * math.sin(2 * math.pi * k / 12) + out * (.004 + .012 * k / 12) - Z * (drop - drop * math.cos(2 * math.pi * k / 12)) for k in range(13)], C["cord"], ["hips"], .0034, knots=(0, 3, 6, 9))


def cord_ladder(b, C):
    p, out, side = cord_frame(lift=.026)
    for s_ in (-1, 1):
        cord(b, [p + side * s_ * .015 + out * (.003 + .002 * k) - Z * .016 * k for k in range(10)], C["cord"], ["hips"], .0032, knots=(0, 9))
    for k in (2, 4, 6, 8):
        q = p + out * (.003 + .002 * k) - Z * .016 * k
        cord(b, [q - side * .015, q, q + side * .015], C["cord"], ["hips"], .0030, knots=(1,))


def cord_token(b, C):
    """A chip of nursery shell on a cord: the one thing a Kesh brings from before."""
    p, out, side = cord_frame(lift=.026)
    cord(b, [p + out * (.003 + .002 * k) - Z * .012 * k for k in range(6)], C["cord"], ["hips"], knots=(0, 2, 5))
    q = p + out * .016 - Z * .092
    b.blob(q, (.026, .007, .032), C["shell"], ["hips"], rot=Matrix.Rotation(rad(-28 + 90), 4, "Z"), u=14, v=8)


def ribbon(b, C):
    """A strip of someone else's cloth, tied above the elbow."""
    o, d = limb("R")
    Body.tube(b, o, d, [(t, at_t(kesh.ARM, t)[0] + g, at_t(kesh.ARM, t)[1] + g) for t, g in ((.232, -.003), (.234, .008), (.246, .011), (.262, .008), (.264, -.003))], C["keep"], ["upper_arm_R"], per=1, sides=18, cap=False)
    k = o + d * .248 + Vector((-.050, -.052, .010))
    b.blob(k, (.013, .012, .012), C["keep"], ["upper_arm_R"], u=10, v=6)
    for w, long in ((-.010, .085), (.012, .062)):
        b.skin([[k + Vector((w * (1 + u) + q, -.006 - .004 * u, -long * u + r)) for q, r in ((-.009, 0), (.009, 0), (.009, 0.0))] + [k + Vector((w * (1 + u), -.001 - .004 * u, -long * u))] for u in (0, .33, .66, 1)], C["keep"], ["upper_arm_R"])


def stitches(b, C, corners, bones, n=5):
    """Short ties round a patch, given its corner points."""
    for p, q in zip(corners, corners[1:] + corners[:1]):
        for i in range(n):
            m = p.lerp(q, (i + .5) / n)
            mid = sum(corners, Vector()) / len(corners)
            t = (mid - m).normalized() * .006
            cord(b, [m - t, m + t], C["cord"], bones, .0016)


def chest_patch(b, C):
    patch(b, TORSO, 1.215, 1.305, -134, -108, .0040, C["patch"], ["spine", "chest"], 3, 5)
    stitches(b, C, [surf(TORSO, z, rad(a), .005) for z, a in ((1.215, -134), (1.215, -108), (1.305, -108), (1.305, -134))], ["spine", "chest"], 4)


def back_patch(b, C):
    patch(b, TORSO, 1.330, 1.450, 98, 128, .0040, C["patch"], ["chest"], 3, 6)
    stitches(b, C, [surf(TORSO, z, rad(a), .005) for z, a in ((1.330, 98), (1.330, 128), (1.450, 128), (1.450, 98))], ["chest"], 4)


def elbow_patch(b, C):
    for tag in "L":
        o, d = limb(tag)
        v = d.cross(Vector((0, 1, 0))).normalized()
        at = lambda t, a, g: o + d * t + Vector((0, 1, 0)) * ((at_t(kesh.ARM, t)[0] + g) * math.cos(a)) + v * ((at_t(kesh.ARM, t)[1] + g) * math.sin(a))
        rows = []
        for i in range(8):
            t, w = .245 + .125 * i / 7, 48 * math.sqrt(max(1 - (2 * i / 7 - 1) ** 4, .12))
            an = [rad(w * (k / 4 - 1)) for k in range(9)]
            rows.append([at(t, a, .0045) for a in an] + [at(t, a, -.004) for a in an[::-1]])
        b.skin(rows, C["patch"], [f"upper_arm_{tag}", f"forearm_{tag}"])
        for i in range(1, 7, 1):
            t, w = .245 + .125 * i / 7, 48 * math.sqrt(max(1 - (2 * i / 7 - 1) ** 4, .12))
            for s_ in (-1, 1):
                cord(b, [at(t, rad(s_ * (w - 5)), .005), at(t, rad(s_ * (w + 6)), .0035)], C["cord"], [f"upper_arm_{tag}", f"forearm_{tag}"], .0016)


MARKS = dict(  # batch marks on the neck: (angle, bottom, top, half width in degrees), millimetres round the middle
    bars=[(106, -13, 13, 2.6), (115, -13, 13, 2.6), (124, -13, 13, 2.6), (133, -4, 4, 2.6)],
    steps=[(104, -13, -3, 3.4), (113, -8, 3, 3.4), (122, -3, 8, 3.4), (131, 2, 13, 3.4)],
    twin=[(110, -13, -3, 8.5), (110, 3, 13, 8.5), (128, -13, 13, 2.6)],
    gate=[(104, -13, 13, 2.6), (128, -13, 13, 2.6), (116, 6, 13, 9.5)],
    five=[(103, 5, 13, 3), (112, -13, -5, 3), (116, 5, 13, 3), (125, -13, -5, 3), (129, 5, 13, 3)],
    long=[(118, 6, 13, 16), (118, -4, 3, 16), (106, -13, -7, 4)])


def batch(name):
    start()
    C, mats = paints("boots")
    b = Body()
    b.block(T((0, 0, 1)), (.001, .001, .001), 0, ["hips"], 0)
    rig, junk = b.build("KitMark", mats)
    bpy.data.objects.remove(junk)
    face = head(rig)
    v = np.array([q.co for q in face.data.vertices])
    tree = BVHTree.FromPolygons([Vector(q) for q in v], [tuple(p.vertices) for p in face.data.polygons])
    names = {g.index: g.name for g in face.vertex_groups}
    pts, faces, weights = [], [], []
    for a, z0, z1, w in MARKS[name]:
        n, cols = len(pts), max(2, round(w / 2) + 1)
        for i in range(4):
            for k in range(cols):
                an = rad(a - w + 2 * w * k / (cols - 1))
                d = Vector((math.sin(an), -math.cos(an), 0))
                o = Vector((0, .003, kesh.MARK_Z + .001 + (z0 + (z1 - z0) * i / 3) / 1000))
                hit = tree.ray_cast(o + d * .3, -d, .3)
                pts.append(hit[0] + hit[1] * .0009)
                near = min(face.data.polygons[hit[2]].vertices, key=lambda q: (face.data.vertices[q].co - hit[0]).length)
                weights.append({names[g.group]: g.weight for g in face.data.vertices[near].groups})
        faces += [(n + cols * i + k, n + cols * i + k + 1, n + cols * (i + 1) + k + 1, n + cols * (i + 1) + k) for i in range(3) for k in range(cols - 1)]
    bpy.data.objects.remove(face)
    me = bpy.data.meshes.new("KitMark")
    me.from_pydata(pts, [], faces)
    uv = me.uv_layers.new(name="UVMap")
    for loop in me.loops:                                                        # one flat colour, so a plain sideways view will do
        p = me.vertices[loop.vertex_index].co
        uv.data[loop.index].uv = (p.y * 5 + .5, p.z * 5 % 1)
    me.materials.append(mats[0])
    ob = link(bpy.data.objects.new("KitMark", me), rig)
    for g_ in ("head", "neck"):
        g = ob.vertex_groups.new(name=g_)
        for i, w in enumerate(weights):
            if w.get(g_, 0) > .001:
                g.add([i], w[g_], "REPLACE")
    ob.modifiers.new("Armature", "ARMATURE").object = rig
    export(rig, "batch_" + name)


GEAR = dict(pack=(pack, "canvas", "role", "keep", "boots"), pouches=(pouches, "canvas", "boots", "steel"), shoulder_lamp=(shoulder_lamp, "boots", "steel", "lamp", "role"),
            cap=(cap, "canvas", "role"), headwrap=(headwrap, "keep"), headset=(headset, "boots", "role", "steel"),
            cord_short=(cord_short, "cord"), cord_loops=(cord_loops, "cord"), cord_ladder=(cord_ladder, "cord"), cord_token=(cord_token, "cord", "shell"),
            ribbon=(ribbon, "keep"), chest_patch=(chest_patch, "patch", "cord"), back_patch=(back_patch, "patch", "cord"), elbow_patch=(elbow_patch, "patch", "cord"))

if __name__ == "__main__":
    want = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ok = lambda k: not want or k in want
    for n_ in ("uniform", "first"):
        if ok(n_):
            uniform_part(n_)
    if ok("field"):
        field()
    for n_ in ("resident", "townsperson", "elder"):
        if ok(n_):
            civilian(n_)
    for n_, (fn, *names) in GEAR.items():
        if ok("gear") or n_ in want:
            _tree.clear()
            one(n_, fn, *names)
    for n_ in MARKS:
        if ok("gear") or "batch" in want:
            batch(n_)
