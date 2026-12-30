"""Builds the clothes and gear that the Brannoc people kit is made from: people-kit/parts/*.glb, on the crew member's skeleton.

Run:  blender --background --factory-startup --python-exit-code 1 --python build_people_parts.py -- parts [field] [gear] [uniform] [civilians]

The uniform and the civilians wear the finished characters' own clothes, a little lighter and without the braid, because in the kit hair belongs to the head.
The field outfit is a heavy coat over a lifting harness, made to carry people out through ash and wind. Then run tools/people_kit.py.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from brannoc import *  # noqa: E402,F403
import build_character as people  # noqa: E402
import build_civilians as home  # noqa: E402  (builds nobody: no civilian is called "parts")
from heads import person  # noqa: E402

ONLY = [a for a in sys.argv[sys.argv.index("--") + 1:] if a != "parts"] if "--" in sys.argv else []
OUT = "people-kit/parts/"
people.braid = lambda *a, **k: None
LIGHT = .74                                                                     # the kit's clothes are round with fewer sides, so a person with hair, marks and gear stays under 40,000 triangles
Figure.soft_skirt = .10
_stack, _tube, _garment = Figure.stack, Figure.tube, home.garment
Figure.stack = lambda self, rows, mat, bones, x=0.0, sides=32, per=4, **k: _stack(self, rows, mat, bones, x, max(12, round(sides * LIGHT)), min(per, 2), **k)
Figure.tube = lambda self, o, d, rows, mat, bones, wide=Y, sides=20, per=3, part=None: _tube(self, o, d, rows, mat, bones, wide, max(8, round(sides * LIGHT)), min(per, 2), part)
home.garment = lambda fig, body, z0, mat, grow, flare=0.0, sides=44, folds=0.0: _garment(fig, body, z0, mat, grow, flare, 36 if folds else 32, folds)
STEEL = lambda: material("Dark steel", (.115, .112, .110), .85, .42)
BRASS = lambda: material("Brass", (.62, .37, .13), .9, .36)
WEB = lambda: material("Webbing", (.050, .036, .026), 0, .8)
FRONT = math.radians(-90)


def save(fig, name):
    rig, pieces = fig.build(name)
    export_rig(rig, f"{OUT}{name}.glb")
    print("BUILD OK", name, "triangles", tri_count(rig), [m.name for m in pieces[0].data.materials])
    for o in [rig, *rig.children_recursive]:
        bpy.data.objects.remove(o)


def arc(fig, rows, zs, a0, a1, g0, g1, mat, bones, x=0.0, n=14):
    """A shell lying on part of a round body: from angle a0 to a1, between heights zs. Angles may depend on the height."""
    loops = []
    for z in zs:
        p, q = (f(z) if callable(f) else f for f in (a0, a1))
        row = [surf(rows, z, p + (q - p) * i / n, g1) for i in range(n + 1)] + [surf(rows, z, q + (p - q) * i / n, g0) for i in range(n + 1)]
        loops.append([v + Vector((x, 0, 0)) for v in row])
    fig.loops(loops, mat, bones)


def ribbon(fig, body, path, half, grow, thick, mat, bones):
    """A strap along points (height, angle) of the body, lying flat on it."""
    loops, pts = [], [surf(body, z, a, grow) for z, a in path]
    for i, (z, a) in enumerate(path):
        t = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        n = (surf(body, z, a + .02, grow) - surf(body, z, a - .02, grow)).cross(surf(body, z + .004, a, grow) - surf(body, z - .004, a, grow)).normalized()
        side = t.cross(n).normalized()
        loops.append([pts[i] + side * (half * u) + n * (thick * v) for u, v in ((-1, -.6), (1, -.6), (1, .7), (.86, 1), (-.86, 1), (-1, .7))])
    fig.loops(loops, mat, bones)


def over_shoulder(body, x, low_front, low_back, grow):
    """Heights and angles of a strap that runs straight over the shoulder, x metres from the middle."""
    top = max(z / 1000 for z in range(1180, 1291) if section(body, z / 1000)[1] + grow >= abs(x) * 1.002)
    out = []
    for i in range(25):
        u = i / 24
        z = low_front + (top - low_front) * math.sin(math.pi * u) ** .75 if u <= .5 else low_back + (top - low_back) * math.sin(math.pi * u) ** .75
        a = math.acos(min(abs(x) / (section(body, z)[1] + grow), 1))
        a = -a if u <= .5 else a
        out.append((z, a if x > 0 else math.pi - a))
    return out


def field():
    """Heavy field coat with a slanted closure, storm collar and rolled hood, lifting harness, padded knees, steel-toed boots and gauntlets."""
    COAT, ROLE, STRAP, TROUSER, BOOT, IRON, GLOVE, RANK = range(8)
    fig = Figure([material("Field coat", (.105, .088, .070), 0, .92), material("Shoulder cloth", (.120, .016, .014), 0, .85), WEB(), material("Field trousers", (.045, .043, .043), 0, .88),
                  material("Field boots", (.026, .021, .018), .05, .6), STEEL(), material("Gauntlets", (.060, .036, .022), 0, .7), BRASS()])
    fig.skirt = .92
    body, trunk = TORSO, home.TRUNK
    home.garment(fig, body, .600, COAT, .016, .016, sides=40)
    edge = lambda z: FRONT + -.25 + .93 * min(max((1.20 - z) / .56, 0), 1)                              # the front crosses over and closes low on the left
    loops = []
    for i in range(12):
        z = .604 + (1.205 - .604) * i / 11
        out = .016 + .016 * max((.80 - z) / .20, 0)
        a0, a1 = FRONT - .85, edge(z)
        point = lambda a, g: home.at(body, z, a, g)
        loops.append([point(a0 + (a1 - a0) * k / 10, out + .009 * min(k / 3, 1) + .0004) for k in range(11)] + [point(a1 + (a0 - a1) * k / 10, out - .006) for k in range(11)])
    fig.loops(loops, COAT, trunk)
    lap = lambda z: .016 + .016 * max((.80 - z) / .20, 0) + .009
    seam = [.610 + (1.200 - .610) * i / 18 for i in range(19)]
    fig.loops([[home.at(body, z, edge(z) + a, lap(z) + g) for a, g in ((-.055, -.006), (-.055, .003), (.012, .003), (.012, -.012))] for z in seam], STRAP, trunk)                    # leather edging down the closure
    for z in (.690, .790, .970, 1.030):                                         # steel hooks across the edging
        p, q = home.at(body, z, edge(z) - .085, lap(z) + .009), home.at(body, z, edge(z) + .055, lap(z) + .009)
        fig.tube(p, q - p, [(0, .004, .004), (.004, .0075, .0075), ((q - p).length - .004, .0075, .0075), ((q - p).length, .004, .004)], IRON, trunk, sides=11, per=0, wide=Z)
    fig.stack([(1.236, .150, .122, .010), (1.256, .116, .108, .013), (1.272, .101, .100, .016), (1.296, .096, .095, .017), (1.301, .092, .091, .017), (1.295, .086, .086, .017), (1.262, .080, .081, .017)],
              COAT, ["chest", "neck"], sides=32, per=2, cap=False)              # storm collar
    lp = []
    for i in range(23):                                                         # hood, rolled up behind the collar
        a, u = math.radians(-22 + 224 * i / 22), i / 22
        r = .029 * (.25 + .75 * math.sin(math.pi * u) ** .5)
        c, out = Vector((.122 * math.cos(a), .014 + .116 * math.sin(a), 1.262 - .010 * math.cos(math.pi * 2 * (u - .5)) + .008)), Vector((math.cos(a), math.sin(a), 0))
        lp.append([c + out * (r * math.cos(q)) + Z * (r * .85 * math.sin(q)) for q in [2 * math.pi * k / 12 for k in range(12)]])
    fig.loops(lp, ROLE, ["chest"])
    for s in (1, -1):                                                           # lifting harness: strong enough to carry a person by
        ribbon(fig, body, over_shoulder(body, s * .092, .915, .915, .0275), .017, .0275, .005, STRAP, ["chest", "spine"])
        for z in (1.005, 1.145):                                                # the buckles on it
            a = -math.acos(.092 / (section(body, z)[1] + .034))
            p = surf(body, z, a if s > 0 else math.pi - a, .031)
            fig.solid(lambda bm: plate(bm, frame(p, Vector((s * .12, -1, 0)), Z), 0, 0, .046, .024, .0075, IRON, .003, base=-.004), ["chest", "spine"])
    ribbon(fig, body, [(1.075, FRONT - .36 + .72 * i / 10) for i in range(11)], .012, .029, .004, STRAP, ["chest"])
    ribbon(fig, body, [(1.12, -FRONT - .36 + .72 * i / 10) for i in range(11)], .015, .029, .005, STRAP, ["chest"])
    home.belt(fig, body, .900, .046, .031, STRAP, clasp=IRON)
    home.sleeves(fig, COAT, UPPER + FORE - .030, .006)
    w0 = UPPER + FORE
    for tag, s in (("L", 1), ("R", -1)):
        d, o = Vector((s * ARM_DIR.x, 0, ARM_DIR.z)), Vector((s * SHOULDER.x, SHOULDER.y, SHOULDER.z))
        arm = [f"shoulder_{tag}", f"upper_arm_{tag}", f"forearm_{tag}"]
        fig.tube(o, d, [(-.072, .030, .028), (-.047, .066, .060), (0, .088, .079), (.06, .086, .078), (.130, .078, .072), (.134, .070, .066)], ROLE, arm, sides=24, per=2)      # shoulders in the color of the wearer's work
        fig.tube(o, d, [(w0 - .066, .054, .050), (w0 - .063, .0725, .0675), (w0 - .040, .0700, .0650), (w0 - .012, .0600, .0540), (w0 + .012, .0500, .0420), (w0 + .020, .0440, .0340)], GLOVE, [f"forearm_{tag}", f"hand_{tag}"], sides=24, per=1)
        out = d.cross(Y).normalized()
        out = -out if out.z < 0 else out
        for i in range(4):                                                      # rank bars above the gauntlet
            t0, lp = w0 - .080 - i * .0165, []
            _, r1, r2, _ = section([(UPPER - .01, .068, .065, 0), (UPPER + .05, .074, .070, 0), (UPPER + .11, .072, .067, 0), (w0 - .045, .0615, .0565, 0)], t0)
            for k in range(9):
                a = math.radians(-28 + 56 * k / 8)
                lp.append([o + d * (t0 + t) + Y * ((r1 + g) * math.sin(a)) + out * ((r2 + g) * math.cos(a)) for t, g in ((-.004, -.004), (-.004, .004), (.004, .004), (.004, -.004))])
            fig.loops(lp, RANK, [f"forearm_{tag}"], part=f"RankBar_{i + 1}")
        bones = [f"thigh_{tag}", f"shin_{tag}"]
        leg = [(.215, .062, .068, .011), (.262, .070, .076, .010), (.34, .084, .088, .004), (.42, .086, .089, -.004), (.54, .098, .104, 0), (.68, .104, .114, .002), (.78, .085, .105, .002)]
        fig.stack(leg, TROUSER, bones, x=s * .123, sides=24, per=3)
        pad = lambda z: .75 * (1 - abs((z - .4375) / .0625) ** 4 * .45)
        arc(fig, leg, [.375 + .125 * i / 6 for i in range(7)], lambda z: FRONT - pad(z), lambda z: FRONT + pad(z), -.004, .010, GLOVE, bones, x=s * .123, n=10)                                             # knee pads
        shoe = [(0, .062, .142, -.046), (.016, .067, .149, -.046), (.036, .067, .147, -.045), (.064, .064, .128, -.034), (.092, .061, .098, -.010), (.120, .063, .079, .010), (.180, .071, .079, .013), (.250, .083, .089, .010), (.268, .085, .091, .010)]
        fig.stack(shoe, BOOT, [f"shin_{tag}", f"foot_{tag}"], x=s * .130, sides=28, per=2)
        arc(fig, shoe, [.004, .020, .040, .058], FRONT - .95, FRONT + .95, -.003, .004, IRON, [f"foot_{tag}"], x=s * .130, n=12)                                                  # toe caps
        for z in (.150, .215):
            fig.stack([(z - .012, .060, .066, .012), (z - .010, .078, .086, .012), (z + .010, .083, .091, .012), (z + .012, .064, .070, .012)], STRAP, [f"shin_{tag}"], x=s * .130, sides=24, per=0)
    for w0_, w1, z0, z1 in ((-.021, .021, -.020, -.014), (-.021, -.015, -.016, .016), (.015, .021, -.016, .016), (-.004, .004, -.006, .022)):
        fig.loops([[surf(TORSO, 1.140 + z, math.radians(-50) + w / .20, g) for w, g in ((w0_, .010), (w0_, .0215), (w1, .0215), (w1, .010))] for z in (z0, z1)], RANK, ["chest"], flat=True)
    people.hands(fig, GLOVE)
    save(fig, "field")


def uniform():
    for m, n in ((people.VEST, "Quilted vest"), (people.SLEEVE, "Shirt")):
        people.CREW[m].name = n
    fig = Figure(people.CREW)
    people.dress(fig)
    save(fig, "uniform")


def civilians():
    for who in ("resident", "townsperson", "elder"):
        save(getattr(home, who)()[0], who)


def piece(name, mats, draw):
    """One piece of gear, without a skeleton: the kit ties it to a bone."""
    fig = Figure(mats)
    draw(fig)
    bmesh.ops.recalc_face_normals(fig.bm, faces=fig.bm.faces)
    me = bpy.data.meshes.new(name)
    fig.bm.to_mesh(me)
    fig.bm.free()
    me.set_sharp_from_angle(angle=math.radians(42))
    for m in mats:
        me.materials.append(m)
    top = empty(name + "_gear", .1)
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    o.parent = top
    unwrap([o])
    export(top, f"{OUT}{name}.glb")
    print("BUILD OK", name, "triangles", tri_count(top))
    for x in (o, top):
        bpy.data.objects.remove(x)


def soft_box(fig, c, size, mat, bones=("chest",), n=20, power=3.6, rows=((-1, .80), (-.93, .94), (-.75, 1), (.75, 1), (.93, .94), (1, .80)), turn=None):
    """A stuffed box: size is half width, half depth, half height."""
    lp = []
    for h, k in rows:
        ring = []
        for i in range(n):
            a = 2 * math.pi * i / n
            r = (abs(math.cos(a)) ** power + abs(math.sin(a)) ** power) ** (-1 / power) * k
            ring.append(Vector((size[0] * r * math.cos(a), size[1] * r * math.sin(a), size[2] * h)))
        lp.append([Vector(c) + (turn @ p if turn else p) for p in ring])
    fig.loops(lp, mat, list(bones))


def gear():
    cloth = lambda: material("Pack canvas", (.125, .070, .034), 0, .9)

    def pack(f):                                                                # sits on the harness: a frame, a main bag, a lid and two side pockets
        for s in (1, -1):
            f.tube(Vector((s * .098, .212, .950)), Z, [(0, .009, .009), (.225, .009, .009)], 2, ["chest"], sides=8, per=0, wide=X)
            soft_box(f, (s * .150, .262, 1.020), (.026, .040, .060), 0, n=14)
        for z in (.975, 1.150):
            f.tube(Vector((-.110, .212, z)), X, [(0, .008, .008), (.220, .008, .008)], 2, ["chest"], sides=8, per=0)
        soft_box(f, (0, .268, 1.050), (.128, .056, .112), 0, n=28)
        soft_box(f, (0, .270, 1.158), (.134, .061, .020), 1, n=28)
        for s in (1, -1):                                                       # straps over the lid, with steel buckles
            f.tube(Vector((s * .065, .333, .985)), Z, [(0, .013, .003), (.180, .013, .003)], 1, ["chest"], sides=8, per=0, wide=X)
            f.solid(lambda bm: plate(bm, frame((s * .065, .334, 1.085), Y, Z), 0, 0, .034, .022, .008, 2, .003, base=-.003), ["chest"])
    piece("pack", [cloth(), WEB(), STEEL()], pack)

    def pouches(f):                                                             # on the belt behind each hip, clear of the hands and of a chair's front edge
        for s, wide, z in ((1, .050, .865), (-1, .042, .870)):
            a = math.radians(24) if s > 0 else math.radians(156)
            p = surf(TORSO, z, a, .048)
            out = Vector((math.cos(a) * .9, math.sin(a), 0)).normalized()
            turn = Matrix((Z.cross(out), out, Z)).transposed()
            soft_box(f, p, (wide, .024, .050), 0, n=18, turn=turn)
            soft_box(f, p + Z * .030 + out * .004, (wide + .003, .025, .024), 1, n=18, turn=turn)
            f.solid(lambda bm: plate(bm, frame(p + Z * .014 + out * .027, out, Z), 0, 0, .016, .020, .007, 2, .003, base=-.003), ["hips"])
    piece("pouches", [cloth(), WEB(), STEEL()], pouches)

    def lamp_(f):                                                               # clipped to the left harness strap, shining forward
        z = 1.196
        a = -math.acos(.092 / (section(TORSO, z)[1] + .034))
        p = surf(TORSO, z, a, .030)
        soft_box(f, p + Vector((0, -.012, .008)), (.024, .018, .028), 0, n=16, power=4)
        c = p + Vector((0, -.024, .012))
        f.tube(c, -Y, [(0, .020, .020), (.016, .021, .021), (.018, .017, .017), (.012, .016, .016)], 0, ["chest"], sides=18, per=0, wide=X)
        f.tube(c + Vector((0, -.010, 0)), -Y, [(0, .0165, .0165), (.004, .0150, .0150), (.006, .009, .009)], 1, ["chest"], sides=18, per=0, wide=X)
    piece("lamp", [STEEL(), material("Lamp glass", (1, .78, .48), 0, .3, 4)], lamp_)

    def roll(f):                                                                # hand tools rolled in leather, across the small of the back
        y = surf(TORSO, .885, math.pi / 2, .028).y + .036
        f.tube(Vector((-.125, y, .885)), X, [(0, .028, .028), (.004, .034, .034), (.030, .036, .036), (.220, .036, .036), (.246, .034, .034), (.250, .028, .028)], 0, ["hips"], sides=18, per=0)
        for x in (-.070, .058):
            f.tube(Vector((x, y, .885)), X, [(0, .034, .034), (.001, .0395, .0395), (.013, .0395, .0395), (.014, .034, .034)], 1, ["hips"], sides=18, per=0)
        for x, dy, dz, r, long in ((.120, .010, .012, .008, .040), (.120, -.012, -.004, .007, .028), (.120, .012, -.014, .006, .034)):                               # handles showing at one end
            f.tube(Vector((x, y + dy, .885 + dz)), X, [(0, r, r), (long - .003, r, r), (long, r * .6, r * .6)], 2, ["hips"], sides=8, per=0)
    piece("toolroll", [material("Roll leather", (.150, .060, .026), 0, .65), WEB(), STEEL()], roll)

    def mask(f):                                                                # dust mask for the ash, hanging ready below the collar
        p = surf(TORSO, 1.178, FRONT, .034)
        soft_box(f, p + Vector((0, -.016, 0)), (.044, .026, .036), 0, n=20, power=2.6)
        for s in (1, -1):
            f.tube(p + Vector((s * .030, -.030, -.010)), Vector((s * .75, -.65, -.12)), [(0, .017, .017), (.014, .019, .019), (.018, .015, .015)], 1, ["chest"], sides=14, per=0, wide=Z)
        lp = []
        for i in range(33):                                                     # one strap up round the outside of the collar
            u = i / 32
            a = FRONT + .30 + (2 * math.pi - .60) * u
            k = min(1, min(u, 1 - u) / .16)
            k = k * k * (3 - 2 * k)
            low = surf(TORSO, 1.196, a, .034)
            high = Vector((.118 * math.cos(a), .014 + .112 * math.sin(a), 1.276))
            lp.append(low.lerp(high, k))
        loops = []
        for i, q in enumerate(lp):
            t = (lp[min(i + 1, 32)] - lp[max(i - 1, 0)]).normalized()
            up = (Z - t * t.z).normalized()
            side = t.cross(up)
            loops.append([q + up * (.007 * math.sin(b)) + side * (.0035 * math.cos(b)) for b in [2 * math.pi * j / 8 for j in range(8)]])
        f.loops(loops, 2, ["chest"])
    piece("mask", [material("Mask rubber", (.040, .040, .042), 0, .75), STEEL(), WEB()], mask)


for what in ("uniform", "civilians", "field", "gear"):
    if not ONLY or what in ONLY:
        globals()[what]()
