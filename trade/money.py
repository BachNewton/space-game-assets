"""Builds the money of each culture, as a thing that a hand can hold or lay on a counter.

    python make.py money [ombrey_money ...]
"""
import os
import sys

ALL = [c + "_money" for c in "amarit brannoc exchange hallin human joined kesh lorune marowen ombrey oshene pellin selvane stelk".split()]
if "--list" in sys.argv:
    sys.exit(print(*ALL))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit  # noqa: E402
from kit import *  # noqa: E402,F403
from goods_a import BRASS, BRONZE, GOLD, STEEL, steel  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = ""


def note(name, w, h, color, thick=.00035, bend=.0022, seed=1, wear=.4, dirt=.2, tear=None, **more):
    """A sheet that has been carried: it never lies quite flat. Returns its part."""
    Asset(name, OUT, 2048, wear, dirt, seed)
    m = mat("paper", color, wear=wear, **more)
    b = Part("Body", sharp=60)
    r = random.Random(seed)
    a1, a2, a3 = (r.uniform(-1, 1) for _ in range(3))

    def f(u, v):
        x, y = (u - .5) * w, (v - .5) * h
        if tear and u > .999:
            x += tear * (noise_1(y / .0035, seed) + .5 * noise_1(y / .0012, seed + 1))
        z = bend * ((2 * u - 1) ** 2 * (.8 + .5 * a1 * (v - .5)) + .30 * a2 * math.sin(5 * u + 3 * v) + .25 * a3 * (2 * v - 1) ** 2 * u)
        return x, y, z
    b.sheet(f, 40, 20 if not tear else 90, m, thick)
    low = min(v.co.z for v in b.bm.verts)
    for v in b.bm.verts:
        v.co.z -= low
    return b


noise_1 = lambda x, s: float(noise.perlin(np.array([[x, .5, .5]], np.float32), s)[0])     # noqa: E731


def amarit_money():
    """A spoon that broke at the neck and was joined with gold: worth what the mend is worth."""
    Asset("amarit_money", OUT, 2048, .7, .45, 5)
    horn = mat("metal", (.50, .47, .42), rough=.30, tarnish=.75, tint=(.11, .085, .06), hammer=.006, dent=.10)
    gold = mat("metal", (.90, .62, .24), rough=.20, tarnish=.1)
    b = Part("Body", sharp=60)
    L = .150

    def f(u, v):                                                       # u along the spoon, v across
        x = (u ** 1.5 - .5) * L
        s = 2 * v - 1
        bowl = max(0, min(1, (x + L / 2) / .052))
        wide = .0165 * max(0, 1 - abs(2 * bowl - .96) ** 2.3) ** .5 if bowl < .98 else 0
        neck = .0030 + .0036 * max(0, (x - .01) / .065) ** 1.5
        w = max(wide, neck if x > -.045 else 0) + .0002
        deep = .0080 * max(0, 1 - ((bowl - .46) / .50) ** 2) if x < -.026 else 0
        z = .0105 - deep * (1 - s * s) + .0060 * math.sin(max(0, (x + .030)) / .105 * math.pi) * .9 - .0075 * max(0, (x + .01) / .085) ** 2
        return x, s * w, z
    b.sheet(f, 150, 16, horn, .0016)
    low = min(v.co.z for v in b.bm.verts)
    for v in b.bm.verts:
        v.co.z -= low
    r = random.Random(3)
    for x0, slant in ((-.0165, .6), (-.049, -.35)):                    # the seams, thicker than the crack they closed
        wide = .0038 if x0 > -.03 else .0168
        pts = []
        for k in range(15):
            s = -1.0 + 2 * k / 14
            x = x0 + slant * s * wide * .8 + r.uniform(-.0006, .0006)
            p = f(((x / L) + .5) ** (1 / 1.5), .5 + s * .5)
            pts.append((p[0], p[1], p[2] - low + .0008))
        b.tube(curve(pts, 3), lambda t: .00055 + .00022 * math.sin(t * 40), gold, 8, flat=.8)
        if x0 > -.03:
            b.tube(curve([(p[0], p[1], p[2] - .0016) for p in pts], 3), .0007, gold, 8)
    hull_all()
    grip("Grip_Main", (.03, 0, .006), -Y, X)


def brannoc_money():
    Asset("brannoc_money", OUT, 2048, .8, .6, 7)
    iron = mat("cast", (.055, .050, .046), rough=.50, rust=.22, hammer=.007, dent=.30)
    br = mat("metal", BRASS, rough=.26, tarnish=.55)
    b = Part("Body", sharp=40)
    w, t, L = .019, .0105, .118
    out = [(-L / 2, -w / 2)]
    for k in range(5):                                                 # notches, one for each part that is owed
        x = -L / 2 + .008 + k * .0078
        out += [(x, -w / 2), (x + .0016, -w / 2 + .0052), (x + .0038, -w / 2)]
    out += [(L / 2 - .003, -w / 2), (L / 2, -w / 2 + .004), (L / 2, w / 2 - .004), (L / 2 - .003, w / 2), (-L / 2, w / 2)]
    b.prism(out, t, iron, bevel=.0009, seg=3)
    b.shape(lambda P: P + np.stack([P[:, 0] * 0, .0006 * np.sin(P[:, 0] * 90), .0004 * np.sin(P[:, 0] * 60 + 1)], 1) * np.array([1, 1, 1]))
    for k in range(5):
        x = -.008 + k * .0125
        if k < 3:                                                      # three parts are paid
            b.lathe([(.0031, t - .001), (.0031, t + .0003), (.0027, t + .0008), (.0015, t + .0011), (0, t + .0012)], br, T(x, .0008, 0), 24)
        else:
            b.lathe([(.0036, t - .0002), (.0036, t + .00045), (.0027, t + .0005), (.0026, t - .0001)], iron, T(x, .0008, 0), 24, cap=False)
            b.lathe([(.0026, t + .0001), (0, t + .0001)], mat("cast", (.010, .009, .009), rough=.9), T(x, .0008, 0), 24)
    decal(b, "script:brannoc:12", (.020, .0068, t), Z, Y, .050, .0036, .002, press_only=True, raise_mm=-.35)
    hull_all()
    grip("Grip_Main", (0, 0, t / 2), -Y, X)


def exchange_money():
    Asset("exchange_money", OUT, 2048, .65, .45, 9)
    br = mat("metal", BRASS, rough=.27, tarnish=.55)
    b = Part("Body", sharp=40)
    t, r, turn = .0028, .019, TAU / 16
    b.prism(ngon(8, r, turn), t, br, bevel=.0007, seg=3)
    for z, up in ((t, 1), (0, -1)):                                    # a rim on both faces
        V = [(x, y, z) for x, y in ngon(8, r - .0009, turn)] + [(x, y, z + up * .00035) for x, y in ngon(8, r - .0013, turn)] + [(x, y, z + up * .00035) for x, y in ngon(8, r - .0026, turn)] + [(x, y, z) for x, y in ngon(8, r - .0031, turn)]
        b.faces(V, [(i + 8 * k, (i + 1) % 8 + 8 * k, (i + 1) % 8 + 8 * k + 8, i + 8 * k + 8) for k in range(3) for i in range(8)], br)
    b.shape(lambda P: P + np.array([0, 0, .00035]))
    z = t + .00035
    b.lathe([(.0086, 0), (.0086, .0007), (.0080, .0009), (.0066, .00055), (.0035, .0003), (0, .00025)], br, T(0, .0016, z - .0001), 48, scale=(1, .52))     # the bowl, seen from above its rim
    for k in range(3):                                                 # and three lines of steam or song: it has been called both
        b.tube(curve([(-.0035 + k * .0035, .0070, z + .0001), (-.0029 + k * .0035, .0085, z + .0001), (-.0041 + k * .0035, .0100, z + .0001), (-.0035 + k * .0035, .0115, z + .0001)], 5), .00036, br, 8)
    b.prism([(-.0046, -.0078), (.0046, -.0078), (.0032, -.0062), (-.0032, -.0062)], .0006, br, T(0, 0, z - .0001), .0002, 1)
    decal(b, "num:5:ink", (0, 0, .00035), -Z, Y, .013, .018, .0006, press_only=True, raise_mm=.35, worn=0)
    hull_all()
    grip("Grip_Main", (0, 0, t / 2), -Y, X)


def hallin_money():
    Asset("hallin_money", OUT, 2048, .30, .25, 11)
    bone = mat("glaze", (.68, .66, .60), rough=.24, veins=(.56, .50, .40), size=.012, chip=0)
    coral = mat("glaze", (.62, .085, .055), rough=.20, chip=0)
    b = Part("Body", sharp=60)
    prof = [(0, 0), (.0095, 0), (.0128, .0008), (.0147, .0024), (.0150, .0036), (.0144, .0050), (.0125, .0063), (.0090, .0070), (.0050, .0072), (.0042, .0069), (.0040, .0066), (0, .0066)]
    b.lathe(prof, bone, seg=72, scale=(1.06, .97))
    b.lathe([(.0038, .0060), (.0038, .0068), (.0030, .0073), (.0015, .0075), (0, .0076)], coral, seg=40)
    b.shape(lambda P: P + np.stack([.00035 * np.sin(P[:, 1] * 190), P[:, 0] * 0, .00025 * np.sin(P[:, 0] * 160)], 1) * (P[:, 2:3] > .0005))
    hull_all()
    grip("Grip_Main", (0, 0, .0036), -Y, X)


def human_money():
    Asset("human_money", OUT, 2048, .28, .15, 13)
    blue, br = mat("plastic", (.020, .062, .165), rough=.36, grain=.35), mat("metal", BRONZE, rough=.24, tarnish=.2)
    b = Part("Body")
    w, h, t = .0856, .0540, .0014
    b.prism(rounded(w, h, .0042, 8), t, blue, bevel=.0004, seg=2)
    b.box((w - .0100, .0012, .00036), (0, -h / 2 + .0042, t), br, .00015, 1)     # the line along the edge
    decal(b, "script:human:21:pale", (-.014, .012, 0), -Z, Y, .046, .0034, .0006, worn=.3)
    decal(b, "script:human:22:faint", (-.020, .005, 0), -Z, Y, .034, .0026, .0006, worn=.3)
    decal(b, "num:4471_0936_118:pale", (-.008, -.012, 0), -Z, Y, .058, .0056, .0006, worn=.3)
    hull_all()
    grip("Grip_Main", (0, 0, t / 2), -Y, X)


def joined_money():
    """An open hand, palm up, without a line or a nail: what the Joined hold out when someone asks what a thing costs.
    It is the left hand of an officer of the Common Resolve, to the millimeter."""
    sys.path.insert(0, os.path.join(ROOT, "tools"))
    from check_set import load, values
    Asset("joined_money", OUT, 2048, 0, 0, 15)
    white = mat("glaze", (.78, .79, .81), rough=.20, chip=0)
    b = Part("Body", sharp=180)
    g, blob = load(os.path.join(ROOT, "common-resolve", "crew", "officer_slate.glb"))[:2]
    p = g["meshes"][next(n for n in g["nodes"] if n.get("name") == "Hands")["mesh"]]["primitives"][0]
    V = np.array(values(g, blob, p["attributes"]["POSITION"]), float).reshape(-1, 3)
    F = np.array(values(g, blob, p["indices"])).reshape(-1, 3)
    F = F[(V[F][:, :, 0] > 0).all(1)]
    used = np.unique(F)
    F, V = np.searchsorted(used, F), V[used]
    y, _, z = np.linalg.svd(V - V.mean(0), full_matrices=False)[2]
    y = y * np.sign(y @ (V[V[:, 1].argmin()] - V.mean(0)))             # the fingers hang down
    q = V - V.mean(0)
    z = z * np.sign((q @ z)[q @ y > .02].mean() - (q @ z)[abs(q @ y + .05) < .03].mean())      # and curl toward the palm
    V = np.stack([q @ np.cross(y, z), q @ y, q @ z], 1)
    bm = bmesh.new()
    vs = [bm.verts.new(v) for v in V]
    for f in F:
        if len(set(f)) == 3:
            bm.faces.new([vs[i] for i in f])
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    for _ in range(3):                                                 # no nails, no lines
        bmesh.ops.smooth_vert(bm, verts=bm.verts, factor=.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new("t")
    bm.to_mesh(me)
    ob = bpy.data.objects.new("t", me)
    bpy.context.collection.objects.link(ob)
    ob.modifiers.new("s", "SUBSURF").levels = 1
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(ob)
    bm.clear()
    bm.from_mesh(me)
    bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, -.088, 0), plane_no=(0, -1, 0), clear_outer=True)
    bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if e.is_boundary], sides=0)
    end = max(bm.faces, key=lambda f: len(f.verts))                    # cut off clean at the wrist, its rim a little rounded
    bmesh.ops.bevel(bm, geom=end.edges[:], offset=.0014, segments=2, affect="EDGES")
    bm.verts.index_update()
    V = np.array([v.co for v in bm.verts])
    V[:, [0, 2]] *= -1                                                 # palm up
    V[:, 2] -= V[:, 2].min()
    b.faces(V, [[v.index for v in f.verts] for f in bm.faces], white)
    hull_all()
    grip("Grip_Main", (0, -.08, .018), -X, Y)


def kesh_money():
    b = note("kesh_money", .112, .052, (.52, .62, .075), .00022, .0030, 17, .55, .30, tear=.0016, age=.1)
    z = .004
    kw = dict(depth=.006, worn=.2)
    decal(b, "num:0417:ink", (-.027, .010, z), Z, Y, .046, .020, **kw)
    decal(b, "num:21.40:ink", (.030, .012, z), Z, Y, .034, .013, **kw)
    decal(b, "script:kesh:3", (-.020, -.006, z), Z, Y, .060, .0042, **kw)
    decal(b, "stripes:ink:c8d828:12", (-.008, -.0175, z), Z, Y, .084, .0045, **kw)
    decal(b, "script:kesh:4", (.031, -.006, z), Z, Y, .026, .0030, **kw)
    decal(b, "num:0417:ink", (0, 0, z), -Z, Y, .040, .012, **kw)
    hull_all()
    grip("Grip_Main", (0, 0, .002), -Y, X)


def lorune_money():
    b = note("lorune_money", .190, .050, (.64, .60, .50), .0006, .0018, 19, .25, .15, age=.3)
    kw = dict(depth=.006, worn=.1)
    decal(b, "band:lilac", (0, .0234, .003), Z, Y, .190, .0032, **kw)
    decal(b, "band:lilac", (0, -.0234, .003), Z, Y, .190, .0032, **kw)
    decal(b, "script:lorune:8:plum", (-.020, .002, .003), Z, Y, .118, .0085, **kw)
    decal(b, "seal:lorune:3:plum:36", (.068, .0, .003), Z, Y, .032, .032, depth=.006, worn=.45)
    decal(b, "script:lorune:9:faint", (-.050, -.014, .003), Z, Y, .050, .0032, **kw)
    decal(b, "seal:lorune:4:lilac:36", (-.06, 0, .0), -Z, Y, .026, .026, depth=.006, worn=.5)
    hull_all()
    grip("Grip_Main", (0, 0, .002), -Y, X)


def marowen_money():
    Asset("marowen_money", OUT, 2048, .45, .30, 21)
    wd, cord = mat("wood", (.42, .20, .062), axis="x", ring=3, rough=.38), mat("cloth", (.085, .060, .040), thread=.6)
    b = Part("Body")
    w, h, t = .100, .062, .0075
    b.slab(rounded(w, h, .007, 8), [[(.0405 + x, .0215 + y) for x, y in ngon(20, .0034)]], t, wd, floor=False)
    dark = mat("wood", (.10, .045, .016), axis="x", ring=3, rough=.7)
    r = random.Random(4)
    for row in range(3):                                               # notches: cut for what is owed, cut across when it is settled
        n = (13, 9, 6)[row]
        for k in range(n):
            x, y = -.042 + k * .0053 + r.uniform(-.0003, .0003), .017 - row * .0165
            b.box((.0011, .0095, .0005), T(x, y, t + .0001) @ R(r.uniform(-4, 4), "Z"), dark, 0)
        if row < 2:
            b.box((.0053 * n + .002, .0010, .0005), T(-.042 + .0053 * (n - 1) / 2, .017 - row * .0165, t + .00035) @ R(3, "Z"), dark, 0)
    decal(b, "seal:marowen:6:brown", (.030, -.013, t), Z, Y, .022, .022, .002, worn=.4, press_only=True, raise_mm=-.25)
    c = Part("Cord", sharp=180)
    path = [(.0405, .0215, -.0006), (.0405, .0215, t * .5), (.0407, .0220, t + .0022), (.050, .030, t + .001), (.062, .034, .0022), (.082, .030, .0015), (.094, .012, .0015), (.086, -.008, .0015), (.070, -.006, .0015), (.060, .010, .0015), (.0535, .022, .0017), (.050, .0235, .0008)]
    c.tube(curve(path, 7), .0014, cord, 9)
    for k in range(3):
        c.tube([(.0585 + .0030 * math.cos(a) + k * .0016, .0325 + .0034 * math.sin(a), .0030 + .0026 * math.sin(a * 2 + k)) for a in [TAU * i / 16 for i in range(16)]], .0013, cord, 8, closed=True)
    hull_all(parts=[b])
    b.shape(lambda P: P + np.array([0, 0, .0016]))
    c.shape(lambda P: P + np.array([0, 0, .0016]) * 0)
    grip("Grip_Main", (0, 0, t / 2), -Y, X)


def ombrey_money():
    b = note("ombrey_money", .165, .085, (.72, .66, .52), .0005, .0016, 23, .06, .04, age=.06)
    kw = dict(depth=.005, worn=0)
    decal(b, "frame:7a1830", (0, 0, .002), Z, Y, .163, .083, **kw)
    decal(b, "seal:ombrey:14:d2c29a:48", (-.040, .0, .002), Z, Y, .066, .066, ink=.55, **kw)
    decal(b, "script:ombrey:41", (.020, .024, .002), Z, Y, .096, .0080, **kw)
    decal(b, "script:ombrey:42", (.020, .012, .002), Z, Y, .096, .0040, **kw)
    decal(b, "script:ombrey:43", (.020, .006, .002), Z, Y, .096, .0040, **kw)
    decal(b, "num:1_000:7a1830", (-.056, -.026, .002), Z, Y, .032, .012, **kw)
    for k, x in enumerate((.000, .048)):
        decal(b, f"signature:{k + 11}:{'ink' if k else 'blue'}", (x, -.014, .002), Z, Y, .042, .016, **kw)
        decal(b, "band:ink", (x, -.0235, .002), Z, Y, .040, .0004, **kw)
    decal(b, "script:ombrey:44", (.020, -.030, .002), Z, Y, .080, .0026, **kw)
    decal(b, "seal:ombrey:15:7a1830:48", (0, 0, .0), -Z, Y, .050, .050, **kw)
    z = max(v.co.z for v in b.bm.verts if abs(v.co.x + .056) < .012 and abs(v.co.y - .016) < .012)
    s = Part("Seal", at=(-.056, .016, z - .0004))
    g = mat("metal", GOLD, rough=.20, tarnish=.15)
    s.lathe([(.0135, 0), (.0135, .0007), (.0128, .0012), (.0118, .0012), (.0112, .0008), (0, .0008)], g, seg=64)
    for k in range(40):
        a = TAU * k / 40
        s.box((.0012, .0011, .0008), T(.0135 * math.cos(a), .0135 * math.sin(a), .0006) @ Matrix.Rotation(a, 4, "Z"), g, .0003, 1)
    decal(s, "seal:ombrey:5:ink:36", (0, 0, .0009), Z, Y, .021, .021, .001, press_only=True, raise_mm=.22, worn=0)
    hull_all()
    grip("Grip_Main", (0, 0, .002), -Y, X)


def oshene_money():
    Asset("oshene_money", OUT, 2048, .12, .08, 25)
    g = mat("metal", (.83, .70, .46), rough=.24, tarnish=.12)
    b = Part("Body", sharp=35)
    r, t = .0155, .0022
    b.lathe([(0, 0), (r - .0005, 0), (r - .00015, .00015), (r, .0005), (r, t - .0005), (r - .00015, t - .00015), (r - .0005, t), (0, t)], g, seg=96)
    decal(b, "band:ink", (.0036, 0, t), Z, Vector((.18, 1, 0)), .00016, .0300, .0006, rough=.5, worn=0, raise_mm=-.10)
    hull_all()
    grip("Grip_Main", (0, 0, t / 2), -Y, X)


def pellin_money():
    Asset("pellin_money", OUT, 2048, .85, .55, 27)
    cols = [(.55, .30, .035), (.060, .30, .29), (.58, .135, .075), (.52, .50, .44), (.055, .10, .28), (.42, .055, .035)]
    w = Part("Wire", sharp=180)
    st = mat("metal", (.34, .33, .31), rough=.38, tarnish=.6)
    ring = [(.034 * math.cos(a), .026 * math.sin(a), .0042 + .0024 * math.sin(3 * a + 1)) for a in [TAU * k / 60 for k in range(58)]]
    w.tube(ring, .0009, st, 8)
    for k in range(5):                                                 # its ends are twisted together
        a = TAU * 57 / 60
    w.tube([(.034 + .0016 * math.cos(t * 9) + .002 * t, -.003 - .010 * t, .0030 + .0016 * math.sin(t * 9)) for t in [i / 24 for i in range(25)]], .0008, st, 7)
    r = random.Random(8)
    parts = []
    for k in range(7):                                                 # one tag each, so they can lie apart
        a = -2.55 + k * .62
        p = Part(f"Tag_{k + 1:02d}", at=(.034 * math.cos(a), .026 * math.sin(a), 0))
        L, W = r.uniform(.030, .046), r.uniform(.022, .030)
        cut = r.uniform(-.006, .006)
        o = [(-.007, -W / 2), (L - .007 + cut, -W / 2 + r.uniform(-.001, .001)), (L - .007 - cut, W / 2 + r.uniform(-.001, .001)), (-.007, W / 2)]
        m = mat("plastic", cols[k % 6], rough=.55, grain=.6)
        turn = Matrix.Rotation(a + r.uniform(-.25, .25), 4, "Z")
        h = .0006 + (k % 3) * .0019
        tilt = Matrix.Rotation(-math.atan2(h + .0008, L) * .7, 4, "Y") if h > .001 else Matrix()
        fr = T(0, 0, h + .0008) @ turn @ tilt
        p.slab(o, [[(x, y) for x, y in ngon(16, .0030)]], .0009, m, floor=False, at=fr)
        u = fr.to_3x3()
        c = fr @ Vector((L * .42, 0, .0009))
        decal(p, ("num:%d:ink" % r.randint(12, 940)) if k % 2 else f"label:pellin:{k}:{'pale' if k % 4 else 'yellow'}", c, u @ Z, u @ Y, W * .95, W * .42, .003, worn=.55)
        parts.append(p)
    hull_all()
    grip("Grip_Main", (.02, 0, .003), -Y, X)


def selvane_money():
    Asset("selvane_money", OUT, 1024, .10, .05, 29)
    b = Part("Body")
    b.prism(rounded(.070, .042, .0030, 8), .0011, mat("plastic", (.0075, .0060, .0095), rough=.50, grain=.25), bevel=.0003, seg=2)
    hull_all()
    grip("Grip_Main", (0, 0, .0006), -Y, X)


def stelk_money():
    Asset("stelk_money", OUT, 2048, .50, .35, 31)
    b = Part("Body")
    t, w = .0011, .074
    m = mat("plastic", (.20, .205, .20), rough=.44, grain=.5)
    b.prism(rounded(w, w, .0016, 3), t, m, bevel=.0003, seg=1)
    kw = dict(depth=.0008, worn=.25)
    decal(b, "num:20:ink", (-.012, .013, t), Z, Y, .040, .028, **kw)
    decal(b, "num:0417-2206:ink", (-.008, -.012, t), Z, Y, .050, .0068, **kw)
    decal(b, "script:stelk:61", (-.005, -.0215, t), Z, Y, .054, .0034, **kw)
    decal(b, "script:stelk:62", (-.005, -.0275, t), Z, Y, .054, .0034, **kw)
    decal(b, "seal:stelk:9:stamp:20", (.021, .016, t), Z, Vector((.25, 1, 0)), .028, .028, depth=.0008, worn=.5)
    decal(b, "num:20:ink", (0, .004, 0), -Z, Y, .030, .020, **kw)
    decal(b, "stripes:ink:8c9016:9", (0, -.024, 0), -Z, Y, .060, .005, **kw)
    hull_all()
    grip("Grip_Main", (0, 0, t / 2), -Y, X)


def make(n):
    global OUT
    OUT = os.path.join(HERE, "money", n + ".glb")
    globals()[n]()
    kit.finish()


if __name__ == "__main__":
    kit.build([a for a in sys.argv if a in ALL] or ALL, make)
