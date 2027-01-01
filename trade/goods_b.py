"""Goods, second half: see goods.py."""
from kit import *                                                      # noqa: F401,F403
from cultures import CULTURES as C
from goods_a import BRASS, BRONZE, GOLD, STEEL, rubber, steel


def music():
    a = Asset("music", OUT, 2048, .3, .1, 21)
    b = Part("Body")
    W = .124
    card = mat("paper", (.50, .46, .38), age=.3, wear=.6)
    for z in (.0008, .0042):                                           # the sleeve, open at the top
        b.slab(rounded(W, W, .0015), [], .0008, card, at=(0, 0, z - .0004))
    for size, at in (((W, .0010, .0042), (0, -W / 2 + .0005, .0025)), ((.0010, W, .0042), (W / 2 - .0005, 0, .0025)), ((.0010, W, .0042), (-W / 2 + .0005, 0, .0025))):
        b.box(size, at, card, .0004, 1)
    decal(b, "sleeve:5", (0, 0, .0046), Z, Y, W, W, .0006, worn=.35, rough=.55, coat_mm=.03)
    c = Part("Card", at=(0, .030, .0019))
    c.prism(rounded(W - .008, W - .008, .005), .0012, mat("plastic", (.012, .045, .16), rough=.16, grain=0), bevel=.0003)
    c.prism([(-.004, -.0035), (.004, -.0035), (.004, .0035), (-.004, .0035)], .0002, mat("metal", BRONZE, rough=.2), T(-.045, .050, .0012), 0)
    c.box((W - .030, .0012, .0002), (0, .0395, .0013), mat("metal", BRONZE, rough=.25), 0)
    decal(c, "script:human:77:pale", (.012, .050, .0013), Z, Y, .075, .0055, .0006, worn=.05)
    hull_all()
    grip("Grip_Main", (0, -W / 2 + .02, .0025), Y, X)


def oath_iron():
    a = Asset("oath_iron", OUT, 2048, .5, .25, 22)
    L, W, H = .112, .030, .0135
    b = Part("Body", sharp=60)
    b.box((L, W, H), (0, 0, H / 2), mat("cast", (.055, .050, .047), hammer=.011, dent=.28, rough=.46, bare=(.28, .27, .26)), .0026, 4)
    bm = b.bm                                                          # finer where the thumbs went in
    bmesh.ops.subdivide_edges(bm, edges=[e for e in bm.edges if e.calc_length() > .01], cuts=24, use_grid_fill=True)
    b.shape(lambda P: dents(P + np.stack([0 * P[:, 0], .0007 * noise.fbm(P / .03, 1, 3, 2), .0006 * noise.fbm(P / .025, 1, 3, 3)], 1),
                            [((-.023, .001, H), .0125, .0022, (0, 0, -1)), ((-.0165, -.0005, H), .010, .0010, (0, 0, -1)), ((.022, -.001, H), .0135, .0025, (0, 0, -1)), ((.0155, .0008, H), .010, .0010, (0, 0, -1))]))
    for x, t in ((-.021, .15), (.020, -.1)):
        decal(b, "thumb", (x, 0, H), Z, (1 if x < 0 else -1, t, 0), .0185, .024, .005, press_only=True, raise_mm=-.16, worn=.1, facing=.3)
    decal(b, "script:brannoc:9", (0, -W / 2, H / 2), -Y, Z, .070, .0070, .003, press_only=True, raise_mm=-.5, worn=.1)
    hull_all()
    grip("Grip_Main", (0, 0, H / 2), -Y, X)


def permit_stamp():
    a = Asset("permit_stamp", OUT, 2048, .35, .3, 23)
    grey, leaf = mat("paper", (.20, .205, .20), rough=.6, age=.1, wear=.6), mat("paper", (.50, .51, .48), leaves=.22, axis="z", age=.12)
    one = mat("paper", (.50, .51, .48), age=.12)
    b = Part("Body", sharp=60)
    W, H = .118, .168                                                  # lies open at the first pages
    for s, n in ((-1, .0022), (1, .0074)):
        b.sheet(lambda u, v: (s * (.0006 + W * u), (v - .5) * H, .0008), 4, 4, grey, .0014)
        rise = lambda u: n * (1 - math.exp(-u / .05)) * (1 + .25 * math.exp(-((u - .12) / .1) ** 2))     # noqa: E731
        nu = 26
        pr = [(s * (.0015 + (W - .004) * i / nu), .0016 + rise(i / nu)) for i in range(nu + 1)]
        prof = pr + [(s * (W - .0025), .0016), (s * .0015, .0016)]
        m = [leaf] * (nu + 3)
        b.loft([[(x, y * (H - .006), z) for x, z in prof] for y in (-.5, .5)], leaf)
        b.sheet(lambda u, v: (s * (.0015 + (W - .004) * u), (v - .5) * (H - .0064), .0019 + rise(u) + .0006 * (u > .93) * math.sin(v * 5)), 26, 8, one, .00022)
        x = s * (W / 2 + .004)
        z = .0016 + n
        k = 2 if s > 0 else 1
        decal(b, "frame:ink", (x, 0, z), Z, Y, W - .022, H - .020, .004, worn=.1, ink=.7)
        decal(b, "page:stelk:%d:ink:9:.04" % k, (x, .038, z), Z, Y, W - .040, .050, .004, worn=.1, ink=.85)
        for q in range(4):
            decal(b, "band:ink", (x, -.002 - q * .0095, z), Z, Y, W - .040, .0005, .004, worn=.0, ink=.7)
        decal(b, f"num:0{k}_/_50:ink", (x + .026, -.069, z), Z, Y, .030, .0085, .004, worn=.1)
        decal(b, "seal:stelk:7:stamp:12", (x - .012, -.044, z), Z, (.12 * s, 1, 0), .046, .046, .004, worn=.5, ink=.9)
        decal(b, f"num:88{k}4_117:stamp", (x + .025, -.040, z), Z, (.05, 1, 0), .034, .0085, .004, worn=.5)
    for y in (-.05, .05):                                              # staples
        b.tube([(0, y - .006, .0030), (0, y + .006, .0030)], .0004, steel(), 6)
    hull_all()
    grip("Grip_Main", (.10, 0, .005), X, Y)


def precision_lens():
    a = Asset("precision_lens", OUT, 2048, .1, .08, 24)
    box_, felt = mat("plastic", (.032, .032, .034), rough=.46), mat("cloth", (.20, .195, .18), thread=.4, fuzz=1)
    gold, edge = mat("metal", C["oshene"]["accent"], rough=.17, tarnish=.05, brush="z"), mat("metal", C["oshene"]["accent"], rough=.22)
    W, H = .160, .046
    b = Part("Body")
    b.slab(rounded(W, W, .004), [rounded(W - .006, W - .006, .0025)], H, box_, H - .003)
    circle = [(.0655 * math.cos(TAU * k / 96), .0655 * math.sin(TAU * k / 96)) for k in range(96)]
    notch = [(x * (1.19 if abs(math.sin(TAU * k / 96)) < .17 else 1), y) for k, (x, y) in enumerate(circle)]
    b.slab(rounded(W - .0062, W - .0062, .0025), [notch], H - .010, felt, .024, at=(0, 0, .003))
    l = Part("Lid", at=(0, W / 2, H + .0005))
    l.slab(rounded(W, W, .004), [rounded(W - .006, W - .006, .0025)], .012, box_, .009, at=T(0, -W / 2, .012) @ R(180, "X"))
    l.box((W - .008, W - .008, .003), (0, -W / 2, .0076), felt, .001, 1)
    l.box((.060, .0012, .0006), (0, -W - .0002, .006), edge, .0002, 1)
    for x in (-.05, .05):
        b.cyl((x - .012, W / 2 + .0022, H), (x + .012, W / 2 + .0022, H), .0024, edge, seg=16)
    decal(l, "band:gold", (0, -W / 2, .012), Z, Y, .050, .0005, .002, foil=C["oshene"]["accent"], worn=0)
    decal(l, "script:oshene:3:gold", (0, -W / 2 - .008, .012), Z, Y, .040, .0045, .002, foil=C["oshene"]["accent"], worn=0)
    o = Part("Ring", at=(0, 0, .0135), sharp=40)
    r = .060
    o.lathe([(r - .0065, .0), (r - .0005, 0), (r, .0006), (r, .0066), (r - .0006, .0072), (r - .0006, .0088), (r, .0094), (r, .0154), (r - .0006, .0160), (r - .0065, .0160), (r - .0070, .0155), (r - .0070, .0005), (r - .0065, 0)], gold, seg=128)
    for k in range(3):
        t = TAU * k / 3 + .5
        o.cyl(((r - .0005) * math.cos(t), (r - .0005) * math.sin(t), .0080), ((r + .0006) * math.cos(t), (r + .0006) * math.sin(t), .0080), .0015, edge, seg=12)
    decal(o, "num:0.00000000012:ink", (0, -r, .0035), -Y, Z, .034, .0030, .004, worn=0, press_only=False)
    bulge = lambda R0, e, z, s: [(R0 * k / 14, z + s * e * (1 - (k / 14) ** 2)) for k in range(14, -1, -1)]     # noqa: E731
    g = Part("Lens", at=(0, 0, .0135), sharp=70)
    R0 = r - .0069
    g.lathe([(p[0], p[1]) for p in bulge(R0, .0045, .0050, -1)][::-1] + [(R0, .0110)] + bulge(R0, .0045, .0110, 1)[1:], mat("glass", (.90, .96, .97), alpha=.16, rough=.02, both=True), seg=96)
    clip("Open", l, "rotation_euler", [(0, (0, 0, 0)), (.8, (-105, 0, 0))])
    hull_all(parts=[b, l])
    grip("Grip_Main", (0, 0, .023), -Y, X)
    mark("Grip_Lens", (0, -r, .0215), Y, X)


def ram_plate():
    a = Asset("ram_plate", OUT, 4096, .6, .4, 25)
    iron = mat("cast", (.040, .037, .035), hammer=.085, dent=2.2, rough=.50, rust=.10, bare=(.30, .29, .28))
    br, s = mat("metal", BRASS, rough=.26, tarnish=.3), steel(rough=.35)
    b = Part("Body", sharp=30)
    o = [(-1.16, -.42), (-.78, -.80), (.78, -.80), (1.16, -.42), (1.16, .42), (.78, .80), (-.78, .80), (-1.16, .42)]
    levels = [(.80, .100), (.97, .115), (1.0, .150), (1.0, .190), (.965, .240), (.80, .290)]
    loops = []
    for k, z in levels:                                                # a wedge all round: thick in the middle
        ring = []
        for (x0, y0), (x1, y1) in zip(o, o[1:] + o[:1]):
            ring += [((x0 + (x1 - x0) * i / 12) * k, (y0 + (y1 - y0) * i / 12) * k, z) for i in range(12)]
        loops.append(ring)
    b.loft(loops, iron)
    bmesh.ops.inset_region(b.bm, faces=[f for f in b.bm.faces if f.normal.z > .9 and len(f.verts) > 20], thickness=.1)
    for f in b.bm.faces:
        f.material_index, f[b.scale] = iron, 1
    for x in (-.86, .86):
        for y in (-.36, .36):                                          # mounting holes with their collars
            b.lathe([(.045, .006), (.075, .006), (.080, .001), (.080, -.02), (.045, -.02), (.045, .006)], iron, T(x, y, .287), 40)
            b.lathe([(.044, -.05), (.0, -.05)], mat("plastic", (.004, .004, .004), rough=.9), T(x, y, .30), 30, cap=False)
    b.box((.46, .15, .006), (0, -.28, .293), br, .003)
    for x in (-.21, .21):
        for y in (-.335, -.225):
            b.bolt((x, y, .296), Z, .008, s, "rivet")
    decal(b, "script:brannoc:15", (0, -.265, .296), Z, Y, .36, .060, .01, press_only=True, raise_mm=-1.0, worn=.1)
    decal(b, "num:4-117-9:ink", (0, -.325, .296), Z, Y, .17, .028, .01, press_only=True, raise_mm=-.8, worn=.1)
    decal(b, "glyph1:brannoc:7:second", (0, .16, .29), Z, Y, .42, .58, .03, worn=.75, rough=.6)
    for x in (-.80, .80):                                              # timbers for the forks of a cargo handler
        b.box((.16, 1.30, .100), (x, 0, .050), mat("wood", (.20, .125, .070), axis="y", wear=.8, dirt=.8, ring=9), .008, dens=.7)
    hull([(x * k, y * k, z) for k, z in levels for x, y in o])
    for x in (-.80, .80):
        collide((.16, 1.30, .10), (x, 0, .05))
    mark("Interact_01", (0, -.80, .2), Y)


def ration():
    a = Asset("ration", OUT, 2048, .35, .15, 26)
    bar, wrap = mat("grainy", (.34, .34, .085), size=1.3, tones=(.22, .20, .055), rough=.86), mat("paper", (.45, .46, .40), rough=.55, wear=.8, age=.15)
    foil = mat("metal", (.58, .58, .56), rough=.34)
    b = Part("Body")
    L, W, H = .168, .064, .0215
    b.box((L, W, H - .0055), (0, 0, (H - .0055) / 2 + .0006), bar, .0016)
    cw, cd = L / 6, W / 2
    for i in range(6):                                                 # scored in twelve
        for j in range(2):
            b.box((cw - .0018, cd - .0018, .0085), ((i - 2.5) * cw, (j - .5) * cd, H - .0045), bar, .0021, 3)
    p = Part("Wrapper", sharp=50)
    x0, x1 = -L / 2 - .004, .012
    o = rounded(W + .0022, H + .0020, .0022, 3)
    n = len(o)

    def sleeve(u, v):
        k = u * n
        i = int(k) % n
        y = o[i][0] + (o[(i + 1) % n][0] - o[i][0]) * (k - int(k))
        z = o[i][1] + (o[(i + 1) % n][1] - o[i][1]) * (k - int(k))
        tear = .010 * math.sin(u * 19) + .005 * math.sin(u * 47 + 1) + .003 * math.sin(u * 91)
        puff = 1 + .035 * v ** 6 * (1 + math.sin(u * 23)) + .006 * math.sin(v * 21 + 9 * u)
        return (x0 + (x1 + tear * v - x0) * v, -y * puff, H / 2 + .0006 + z * puff)
    p.sheet(sleeve, n * 3, 22, wrap, .00035, closed_u=True)
    p.sheet(lambda u, v: (x0 + .0005 - .013 * v, (u - .5) * (W + .002) * (1 - .05 * v), H / 2 + (H * .5 * (1 - v) ** 3 + .0004) * (1 if u < 2 else 1) * math.sin(u * math.pi * 1) ** .2), 24, 8, wrap, .0003)
    p.sheet(lambda u, v: (x0 + .0005 - .013 * v, (u - .5) * (W + .002) * (1 - .05 * v), H / 2 - (H * .5 * (1 - v) ** 3 + .0004) * math.sin(u * math.pi) ** .2), 24, 8, wrap, .0003)
    for s in (1, -1):                                                  # the torn flap folded back
        pass
    p.sheet(lambda u, v: (x1 - .004 + .020 * v - .012 * v * v, (u - .5) * W * (.9 - .35 * v) + .004, H + .0010 + .015 * math.sin(v * 1.9) + .002 * math.sin(u * 9)), 16, 10, foil, .0002)
    decal(p, "num:12:ink", (-.050, 0, H + .0016), Z, Y, .030, .030, .004, worn=.15)
    decal(p, "script:kesh:3", (-.018, .014, H + .0016), Z, Y, .030, .0055, .004, worn=.15)
    decal(p, "script:kesh:4", (-.018, .004, H + .0016), Z, Y, .030, .0040, .004, worn=.15)
    decal(p, "num:0417-2206:ink", (-.018, -.012, H + .0016), Z, Y, .032, .0070, .004, worn=.15)
    decal(p, "band:stamp", (-.072, 0, H + .0016), Z, Y, .008, .056, .004, worn=.2)
    hull_all()
    grip("Grip_Main", (-.04, 0, H / 2), -Y, X)


def reference_clock():
    a = Asset("reference_clock", OUT, 2048, .08, .06, 27)
    ivory, gold, dark = mat("plastic", (.66, .62, .52), rough=.30, grain=.5), mat("metal", C["oshene"]["accent"], rough=.2, tarnish=.05), mat("plastic", (.035, .035, .037), rough=.5)
    b = Part("Body")
    W, D_, H = .138, .108, .46
    b.box((W + .018, D_ + .018, .012), (0, 0, .010), dark, .0025)
    for sx in (1, -1):
        for sy in (1, -1):
            b.cyl((sx * .058, sy * .043, 0), (sx * .058, sy * .043, .006), .009, gold, seg=24)
            b.cyl((sx * .058, sy * .043, .002), (sx * .058, sy * .043, .005), .0105, gold, seg=24)
    b.box((W - .004, D_ - .004, .005), (0, 0, .0175), gold, .0008)
    for s in (1, -1):                                                  # two halves that never touch; the light is the gap
        b.box((W / 2 - .0016, D_, H - .022), (s * (W / 4 + .0008), 0, .020 + (H - .022) / 2), ivory, .0030, 3)
    b.box((.0040, D_ - .010, H - .030), (0, 0, .020 + (H - .022) / 2), dark, 0)
    b.box((W - .004, D_ - .004, .003), (0, 0, H - .0005), gold, .0006)
    b.box((W, D_, .010), (0, 0, H + .006), ivory, .0025)
    g = Part("Glow")
    g.box((.0012, .0014, H - .060), (0, -D_ / 2 + .0032, .020 + (H - .022) / 2), mat("light", (1.0, .88, .62), glow=3.2, label="Light_Line"), 0)
    for z in (.10, .38):                                               # the two seals of the two measurers
        b.lathe([(.0065, 0), (.0065, .0008), (.0058, .0014), (0, .0014)], gold, T(W / 2 - .0002, .02 * (1 if z > .2 else -1), z) @ R(90, "Y"), 40)
        decal(b, f"seal:oshene:{int(z * 10)}:ink:12", (W / 2 + .0014, .02 * (1 if z > .2 else -1), z), X, Z, .0105, .0105, .002, press_only=True, raise_mm=-.12, worn=0)
    b.cyl((-.03, D_ / 2 - .001, .05), (-.03, D_ / 2 + .006, .05), .011, gold, hole=.007)
    b.cyl((.03, D_ / 2 - .001, .05), (.03, D_ / 2 + .006, .05), .008, gold, hole=.005)
    decal(b, "script:oshene:11:ink", (.034, -D_ / 2, .044), -Y, Z, .036, .0036, .004, worn=0, ink=.7)
    b.handle((-.030, 0, H + .010), (.030, 0, H + .010), .022, .0040, gold, gold)
    hull_all()
    grip("Grip_Main", (0, 0, H + .032), -Z, X)
    grip("Grip_Off", (0, 0, .02), Z, X)


def seed_stock():
    a = Asset("seed_stock", OUT, 4096, .45, .25, 28)
    lin_, ter, ind = mat("cloth", (.50, .41, .28), thread=.85, fuzz=.7), mat("cloth", (.34, .095, .045), thread=.8, fuzz=.6), mat("cloth", (.030, .036, .135), thread=.8, fuzz=.6)
    b = Part("Body", sharp=60)
    W, px_, n = .30, .066, 5                                           # five pockets across, eight along; the last three rows are still rolled up
    flat_ = .345

    def spine(s):
        """Height and place along the cloth at length s."""
        if s < flat_:
            return -.23 + s, .0035 + .0012 * math.sin(s * 30), 0
        t = (s - flat_)
        th = 0
        r0 = .030
        # inward spiral
        th = t / .024
        r = r0 - .0016 * th
        return -.23 + flat_ + r * math.sin(th), .0035 + r0 - r * math.cos(th), th
    L = .345 + .30
    b.sheet(lambda u, v: (lambda q: ((v - .5) * W, q[0], q[1]))(spine(u * L)), 150, 20, lin_, .0026)
    for y in (-.226, ):
        b.box((W, .007, .0045), (0, y, .0042), ter, .0015)
    rng = random.Random(5)
    for r in range(5):
        y = -.190 + r * .066
        for c in range(5):
            x = (c - 2) * .0575
            col = (ter, ind, lin_)[(r * 2 + c) % 3]
            full = .0055 + .002 * rng.random()
            pw, ph = .050, .048
            fn = lambda u, v: (x + (u - .5) * pw, y + (v - .5) * ph - .004, .0052 + full * max(0, 1 - abs(2 * u - 1) ** 3) ** .6 * max(0, 1 - max(0, 1 - 2 * v) ** 3) ** .6 + .0006 * math.sin(u * 13 + r))     # noqa: E731
            b.sheet(fn, 12, 9, col, .0012)
            b.tube([Vector(fn(i / 12, 1)) + Vector((0, 0, .0004)) for i in range(13)], .0011, ind if col is ter else ter, 6)
            decal(b, f"plant:{r * 5 + c}:{'pale' if col in (ind, ter) else 'brown'}", (x, y - .005, .012), Z, Y, .034, .036, .010, worn=.1, raise_mm=.25, facing=.3)
            if rng.random() < .45:                                     # packets that stick out
                b.box((.030, .020, .0022), T(x + rng.uniform(-.004, .004), y + ph / 2 - .006, .0075) @ R(rng.uniform(-7, 7), "Z"), mat("paper", (.50, .40, .26), age=.4), .0005, 1)
    for k in range(6):                                                 # a few seeds at the edge
        pass
    zc = .0035 + .030
    for s in (1, -1):
        b.tube(curve([(s * .09, -.23 + .345 + .032, .03), (s * .10, .16, .012), (s * .08, .19, .004), (s * .11, .225, .004), (s * .09, .25, .004)], 6), .0019, ter, 7)
    hull_all()
    grip("Grip_Main", (0, -.23 + .345, zc), -Y, X)


def ship_lamp():
    a = Asset("ship_lamp", OUT, 2048, .45, .25, 29)
    slate, frost = mat("paint", (.095, .115, .135), rough=.48, chip=1.8, wear=.55), mat("paint", C["hallin"]["hull"], rough=.44, chip=1.8, wear=.5)
    s = steel(rough=.32)
    b = Part("Body", sharp=40)
    hexa = lambda r: ngon(6, r, math.pi / 6)                           # noqa: E731
    b.prism(hexa(.078), .016, slate, T(0, 0, 0), .003)
    b.prism(hexa(.070), .030, frost, T(0, 0, .015), .004)
    b.prism(hexa(.060), .008, slate, T(0, 0, .044), .002)
    b.prism(hexa(.060), .008, slate, T(0, 0, .190), .002)
    b.loft([[(x * k, y * k, z) for x, y in hexa(.070)] for k, z in ((.98, .197), (1, .200), (1, .212), (.97, .216), (.62, .240), (.58, .243), (.56, .252), (.52, .255))], frost)
    for k in range(6):
        t = TAU * k / 6 + math.pi / 6
        x, y = .067 * math.cos(t), .067 * math.sin(t)
        b.cyl((x, y, .036), (x, y, .204), .0042, slate, seg=14)
        t2 = t + math.pi / 6
        b.box((.004, .020, .006), T(.0665 * math.cos(t2), .0665 * math.sin(t2), .208) @ Matrix.Rotation(t2, 4, "Z"), mat("plastic", (.01, .01, .01)), .0015)
    for z in (.085, .155):
        b.tube([(.0685 * math.cos(TAU * k / 6 + math.pi / 6), .0685 * math.sin(TAU * k / 6 + math.pi / 6), z) for k in range(6)], .0030, slate, 10, closed=True)
    b.tube([(.046 * math.cos(t), 0, .252 + .050 * math.sin(t)) for t in [math.pi * k / 24 for k in range(25)]], .0050, s, 12)
    for sx in (1, -1):
        b.cyl((sx * .034, 0, .250), (sx * .052, 0, .250), .0075, slate, seg=18)
    b.lathe([(.020, .050), (.020, .060), (.013, .066), (.008, .068), (.008, .072), (0, .072)], s, seg=32)
    b.cyl((.060, -.034, .030), (.071, -.0405, .030), .009, mat("paint", C["hallin"]["accent"], rough=.4), seg=20)
    decal(b, "glyph1:hallin:5:accent", (0, -.061, .030), -Y, Z, .016, .020, .008, worn=.2)
    g = Part("Glass")
    g.loft([[(x, y, z) for x, y in ngon(6, r, math.pi / 6)] for r, z in ((.055, .052), (.055, .190), (.046, .190), (.046, .052))] + [[(x, y, .052) for x, y in ngon(6, .055, math.pi / 6)]], mat("glass", (.90, .95, .97), alpha=.16, rough=.06), cap=False)
    f = Part("Filament", at=(0, 0, .072), sharp=180)                   # a coil that glows, between two rods, in a tube of its own
    ht, cer = mat("light", (1.0, .60, .26), glow=9, label="Light_Coil"), mat("glaze", (.62, .60, .55), rough=.5, chip=0)
    f.lathe([(0, 0), (.0135, 0), (.0135, .007), (.011, .009), (0, .009)], cer, seg=32)
    f.lathe([(0, .070), (.0060, .070), (.0060, .0735), (0, .0735)], cer, seg=24)
    for s in (-1, 1):
        f.cyl((s * .0072, 0, .008), (s * .0072, 0, .0735 if s < 0 else .016), .0008, steel(rough=.3), seg=10)
    f.tube([(.0046 * math.cos(u), .0046 * math.sin(u), .016 + .054 * u / (TAU * 11)) for u in np.linspace(0, TAU * 11, 11 * 14)], .00085, ht, 6)
    f.cyl((0, 0, .010), (0, 0, .071), .0017, mat("light", (1.0, .80, .52), glow=14, label="Light_Core"), seg=10)
    dome = [(.0118 * math.cos(u), .0745 + .0095 * math.sin(u)) for u in np.linspace(0, math.pi / 2, 7)]
    f.lathe([(.0118, .006)] + dome[:-1] + [(0, .084)], mat("glass", (1.0, .93, .84), rough=.02, alpha=.10, label="Tube"), seg=36)
    hull_all(parts=[b])
    grip("Grip_Main", (0, 0, .302), -Z, X)
    mark("Light_01", (0, 0, .11))


def ship_log():
    a = Asset("ship_log", OUT, 2048, .6, .5, 30)
    soot = [[.05, -.03, .05, .075, 1.0], [-.05, .04, .02, .03, .5]]
    blk, s = mat("plastic", (.050, .053, .060), rough=.38, grain=.3, soot=soot), mat("metal", (.42, .42, .41), rough=.34, heat=.9, soot=soot, tarnish=.4)
    br = mat("metal", BRASS, rough=.3, tarnish=.6, soot=[[.05, -.03, .05, .05, .6]])
    b = Part("Body")
    W, D_, H = .118, .078, .046
    b.box((W - .012, D_ - .012, H - .008), (0, 0, H / 2), blk, .0025, 3)
    for sx in (1, -1):                                                 # the frame: two end plates and four rails
        b.box((.007, D_, H), (sx * (W / 2 - .0035), 0, H / 2), s, .0018)
        for sy in (1, -1):
            for z in (.004, H - .004):
                b.cyl((-W / 2 + .004, sy * (D_ / 2 - .005), z), (W / 2 - .004, sy * (D_ / 2 - .005), z), .0032, s, seg=14)
                b.bolt((sx * W / 2, sy * (D_ / 2 - .005), z), (sx, 0, 0), .0034, s, "round", .0022)
    for k in range(7):                                                 # cooling grooves
        b.box((.0035, D_ - .020, .0016), (-.040 + k * .0062, 0, H - .0036), mat("plastic", (.010, .010, .011)), .0004, 1)
    for k in range(10):                                                # contacts
        b.box((.0030, .0012, .012), (-.027 + k * .006, D_ / 2 - .0062, H / 2), mat("metal", GOLD, rough=.25), .0003, 1)
    b.box((.052, .0018, .020), (0, -(D_ / 2 - .0055), H / 2), br, .0005, 1)
    for x in (-.023, .023):
        b.bolt((x, -(D_ / 2 - .0046), H / 2), -Y, .0014, s, "round", .0008)
    decal(b, "script:human:41", (0, -(D_ / 2 - .0046), H / 2 + .0038), -Y, Z, .038, .0060, .002, press_only=True, raise_mm=-.25, worn=.1)
    decal(b, "num:70-0231:ink", (0, -(D_ / 2 - .0046), H / 2 - .0045), -Y, Z, .026, .0055, .002, press_only=True, raise_mm=-.25, worn=.1)
    b.cyl((.033, 0, H - .004), (.033, 0, H - .0022), .0038, s, hole=.0026)
    b.cyl((.033, 0, H - .004), (.033, 0, H - .0030), .0024, mat("light", (1.0, .45, .08), glow=1.2), seg=14)
    decal(b, "stripes:orange:pale:8", (.042, .006, H - .004), Z, X, .044, .010, .003, worn=.6)
    hull_all()
    grip("Grip_Main", (0, 0, H / 2), -Y, X)


def side_arm(p, m):
    """A plain sidearm without a maker, seen from its side."""
    dk, gr, s = mat("metal", (.085, .088, .095), rough=.36, tarnish=.2), mat("plastic", (.020, .020, .021), rough=.72), steel(rough=.25)
    p.prism([(-.070, .000), (.118, .000), (.124, .005), (.124, .024), (.118, .030), (-.058, .030), (-.070, .020)], .026, dk, m @ T(0, 0, -.013), .0035, 3)
    p.prism([(-.062, .002), (-.096, -.088), (-.092, -.096), (-.056, -.098), (-.050, -.092), (-.026, .002)], .024, gr, m @ T(0, 0, -.012), .006, 3)
    p.tube(curve([m @ Vector(v) for v in ((-.030, .002, 0), (-.030, -.022, 0), (-.010, -.030, 0), (.012, -.022, 0), (.016, .002, 0))], 5), .0030, dk, 8)
    p.tube([m @ Vector(v) for v in ((-.008, .002, 0), (-.012, -.010, 0), (-.009, -.019, 0))], .0026, s, 8)
    p.cyl(m @ Vector((.120, .016, 0)), m @ Vector((.136, .016, 0)), .0095, dk, hole=.0055)
    for k in range(5):
        p.box((.0022, .020, .0275), m @ T(-.056 + k * .0055, .019, 0), gr, .0005, 1)
    p.box((.040, .008, .0275), m @ T(.055, .014, 0), gr, .002)
    p.box((.090, .005, .010), m @ T(.020, .0315, 0), gr, .0015)


def side_arms():
    a = Asset("side_arms", OUT, 4096, .7, .5, 31)
    grey, foam_ = mat("paint", (.17, .18, .18), rough=.55, chip=2.4), mat("foam", (.030, .030, .033))
    s, dk = steel(rough=.36), mat("cast", (.05, .05, .052))
    W, D_, H = .98, .40, .19
    b = Part("Body")
    b.slab(rounded(W, D_, .012), [rounded(W - .016, D_ - .016, .008)], .115, grey, .109, at=(0, 0, .018))
    for x in (-.36, 0, .36):
        b.box((.055, D_ - .02, .020), (x, 0, .010), dk, .004)
    for z in (.040, .112):
        for sy in (1, -1):
            b.box((W - .06, .008, .010), (0, sy * D_ / 2, z), grey, .003, 3)
    cut = [(-.082, -.010), (-.108, -.092), (-.100, -.108), (-.048, -.108), (-.036, -.040), (.024, -.040), (.030, -.010), (.146, -.010), (.146, .046), (-.082, .046)]
    at = [(-.325 + .325 * i, .105 - .165 * j) for j in range(2) for i in range(3)]
    b.slab(rounded(W - .0165, D_ - .0165, .008), [[(x + px_, y + py) for px_, py in cut] for x, y in at], .090, foam_, .036, at=(0, 0, .030))
    l = Part("Lid", at=(0, D_ / 2, .1345))
    l.slab(rounded(W, D_, .012), [rounded(W - .016, D_ - .016, .008)], H - .1345, grey, .046, at=T(0, -D_ / 2, H - .1345) @ R(180, "X"))
    l.box((W - .02, D_ - .02, .030), (0, -D_ / 2, .030), foam_, .003, dens=.5)
    for y in (-.31, -.09):
        l.box((W - .10, .020, .006), (0, y, H - .1345), grey, .003, 3)
    for x in (-.30, .30):
        l.box((.050, .007, .044), (x, -D_ - .003, .008), s, .0025)
        b.box((.050, .010, .030), (x, -D_ / 2 - .004, .095), s, .003)
        b.cyl((x - .030, D_ / 2 + .004, .1345), (x + .030, D_ / 2 + .004, .1345), .0055, s, seg=16)
    for sx in (1, -1):
        b.tube(curve([(sx * W / 2, -.07, .088), (sx * (W / 2 + .012), -.068, .080), (sx * (W / 2 + .016), -.05, .050), (sx * (W / 2 + .016), .05, .050), (sx * (W / 2 + .012), .068, .080), (sx * W / 2, .07, .088)], 5), .006, s, 10)
        for y in (-.07, .07):
            b.box((.012, .030, .030), (sx * W / 2, y, .090), dk, .003)
    decal(b, "smear:60625c", (.0, -D_ / 2, .076), -Y, Z, .42, .070, .012, worn=.35, rough=.5)
    decal(l, "smear:5c5e5a", (-.10, -D_ / 2, H - .1345), Z, Y, .50, .16, .008, worn=.35, rough=.5)
    for i, (x, y) in enumerate(at):
        g = Part(f"Arm_{i + 1:02d}", at=(x, y, .102))
        side_arm(g, Matrix())
    clip("Open", l, "rotation_euler", [(0, (0, 0, 0)), (.9, (-108, 0, 0))])
    for size, c in (((W, D_, .03), (0, 0, .015)), ((W, .02, .12), (0, -D_ / 2 + .01, .075)), ((W, .02, .12), (0, D_ / 2 - .01, .075)), ((.02, D_, .12), (W / 2 - .01, 0, .075)), ((.02, D_, .12), (-W / 2 + .01, 0, .075)), ((W - .02, D_ - .02, .08), (0, 0, .07))):
        collide(size, c)
    collide((W, D_, .055), (0, -D_ / 2, .027), l)
    grip("Grip_Main", (-W / 2 - .016, 0, .05), -Z, -Y)
    grip("Grip_Off", (W / 2 + .016, 0, .05), -Z, -Y)
    mark("Interact_01", (0, -D_ / 2, .13), Y)


def spirits():
    a = Asset("spirits", OUT, 2048, .5, .35, 32)
    glass = mat("glaze", (.0065, .0055, .0050), rough=.10, chip=.5, wear=.25)
    iron, br = mat("cast", (.055, .050, .047), hammer=.010, dent=.25, rough=.5, rust=.1), mat("metal", BRASS, rough=.30, tarnish=.4)
    b = Part("Body", sharp=50)
    p = [(0, .010), (.020, .006), (.042, 0), (.050, .001), (.054, .006)] + [(v.x, v.y) for v in curve([(.056, .012, 0), (.061, .040, 0), (.060, .080, 0), (.050, .106, 0), (.032, .122, 0), (.021, .132, 0), (.0185, .145, 0), (.0185, .158, 0)], 7)] + [(.0215, .160), (.0225, .163), (.0215, .167), (.0185, .168), (.0145, .168), (.0140, .160), (.0, .150)]
    b.lathe(p, glass, seg=72)
    b.lathe([(.0598, .033), (.0635, .033), (.0640, .0335), (.0640, .0475), (.0635, .048), (.0605, .048), (.0598, .033)], iron, seg=72)
    b.lathe([(.0575, .083), (.0618, .083), (.0622, .0835), (.0598, .0945), (.0592, .095), (.0555, .095), (.0575, .083)], iron, seg=72)
    for k in range(4):                                                 # straps between the bands
        t = TAU * (k + .5) / 4
        f = lambda z: {0: .0610, 1: .0636, 2: .0634, 3: .0600}[z]      # noqa: E731
        m = Matrix.Rotation(t, 4, "Z")
        b.loft([[m @ Vector((f(i) + dx, dy, .036 + i * .0185)) for dx, dy in ((.0016, .007), (-.0015, .007), (-.0015, -.007), (.0016, -.007))] for i in range(4)], iron)
        for z, r in ((.0405, .0645), (.0890, .0625)):
            b.bolt((r * math.cos(t), r * math.sin(t), z), (math.cos(t), math.sin(t), 0), .0030, br, "rivet")
    b.box((.034, .0030, .022), T(0, -.0622, .066) @ R(3, "X"), br, .0010)
    decal(b, "glyph1:brannoc:11", (0, -.0638, .066), -Y, Z, .013, .018, .004, press_only=True, raise_mm=-.4, worn=.1)
    st = Part("Stopper", at=(0, 0, .168), sharp=45)
    st.lathe([(0, -.016), (.0125, -.016), (.0138, 0), (.0190, .0005), (.0198, .002), (.0198, .006), (.0170, .009), (.0120, .012), (.0120, .016), (.0165, .021), (.0165, .028), (.0110, .033), (0, .034)], iron, seg=40)
    st.tube([(.0055 * math.cos(t), 0, .0385 + .0055 * math.sin(t)) for t in [TAU * k / 20 for k in range(20)]], .0014, iron, 8, closed=True)
    way = curve([(.0055, 0, .2065), (.018, -.004, .200), (.0285, -.006, .170), (.036, -.006, .140), (.052, -.006, .117), (.0600, -.005, .098)], 9)
    d, pts, last = 0, [], None
    for q in way:                                                      # a link every 5 mm
        if last is None or (q - last).length > .0052:
            pts.append(q)
            last = q
    for i in range(len(pts) - 1):
        m = along(pts[i], pts[i + 1]) @ T(0, 0, .0026) @ R(90 * (i % 2), "Z")
        b.tube([m @ Vector((.0019 * math.cos(t), 0, .0037 * math.sin(t))) for t in [TAU * k / 14 for k in range(14)]], .00065, iron, 6, closed=True, dens=.6)
    hull_all()
    grip("Grip_Main", (0, 0, .066), -Y, Z)
    clip("Open", st, "location", [(0, (0, 0, .168)), (.5, (0, 0, .190)), (1.0, (.045, 0, .185))])


def star_chart():
    a = Asset("star_chart", OUT, 4096, .15, .1, 33)
    film = mat("glaze", (.62, .30, .050), rough=.16, chip=0, wear=0)
    br = mat("metal", BRONZE, rough=.25)
    b = Part("Body", sharp=70)
    W, flat_, r0 = .46, .250, .020

    def roll(s):
        if s < flat_:
            lift_ = .012 * (1 - s / flat_) ** 3 * 2.2
            return -.17 + s, .0012 + lift_
        th = (s - flat_) / (r0 * .90)
        r = r0 - .00055 * th
        return -.17 + flat_ + r * math.sin(th), .0012 + r0 - r * math.cos(th)
    L = flat_ + .36
    b.sheet(lambda u, v: (lambda q: ((v - .5) * W, q[0], q[1]))(roll(u * L)), 190, 12, film, .0005)
    y = -.17 + flat_
    for s in (1, -1):
        b.lathe([(.0055, 0), (.0095, 0), (.0102, .0008), (.0102, .010), (.0080, .013), (.0080, .016), (.0110, .019), (.0110, .024), (.0085, .027), (0, .0275)], br, T(s * (W / 2 - .004), y, .0012 + r0) @ R(s * 90, "Y"), 36)
    b.cyl((-W / 2 + .003, y, .0012 + r0), (W / 2 - .003, y, .0012 + r0), .0055, br, seg=18, dens=.3)
    b.box((W, .006, .0030), (0, -.172, .0277), br, .0010)
    decal(b, "chart:7a3c06:4", (0, -.17 + flat_ / 2, .012), Z, Y, W - .02, flat_ - .006, .040, foil=(.98, .74, .30), rough=.10, worn=0, raise_mm=.03, facing=.25)
    hull_all()
    grip("Grip_Main", (0, y, .0012 + r0), -Y, X)


def still_band():
    a = Asset("still_band", OUT, 1024, 0, 0, 34)
    b = Part("Body", sharp=80)
    sec = [(.0335 + .0026 * math.cos(t) * (1 if math.cos(t) > 0 else .75) + (.0010 * math.cos(2 * t)), .0155 * math.copysign(abs(math.sin(t)) ** .75, math.sin(t))) for t in [TAU * k / 36 for k in range(36)]]
    b.lathe([(r, z + .0155) for r, z in sec + sec[:1]], mat("glaze", (.80, .81, .83), rough=.22, wear=0), seg=128, scale=(1.0, .84))
    hull_all()
    grip("Grip_Main", (0, -.027, .0155), -Y, Z)


def stun_cells():
    a = Asset("stun_cells", OUT, 2048, .45, .3, 35)
    yel, grey, blk = mat("plastic", (.42, .50, .060), rough=.45), mat("paint", (.24, .24, .23), rough=.5, chip=1.2), rubber()
    s, cu = steel(rough=.24), mat("metal", GOLD, rough=.28)
    b = Part("Body")
    W, D_ = .112, .078
    holes = [[(x + .0168 * math.cos(TAU * k / 32), y + .0168 * math.sin(TAU * k / 32)) for k in range(32)] for x in (-.036, 0, .036) for y in (-.018, .018)]
    b.slab(rounded(W, D_, .008), holes, .030, yel, .026)
    b.slab(rounded(W - .002, D_ - .002, .007), [[(x, y) for x, y in h] for h in holes], .005, grey, None, False, at=(0, 0, .030))
    for i, (x, y) in enumerate([(x, y) for x in (-.036, 0, .036) for y in (-.018, .018)]):
        c = Part(f"Cell_{i + 1:02d}", at=(x, y, .0045))
        c.lathe([(0, 0), (.0150, 0), (.0160, .001), (.0160, .006), (.0152, .0068), (.0152, .0085), (.0160, .0093), (.0160, .043), (.0150, .0445), (.0150, .047), (.0160, .048), (.0160, .052), (.0148, .0532), (.0095, .0532), (.0095, .0560), (.0085, .0568), (0, .0568)],
                [grey, grey, grey, cu, cu, cu, grey, yel, yel, blk, blk, blk, s, s, cu, cu], seg=40)
        decal(c, f"num:{i + 1}:ink", (0, -.016, .036), -Y, Z, .006, .0075, .004, worn=.3)
        decal(c, "glyph1:stelk:3:ink", (0, -.016, .0225), -Y, Z, .009, .012, .004, worn=.3)
    for sx in (1, -1):
        b.box((.006, .024, .020), (sx * (W / 2 + .002), 0, .020), grey, .002)
        b.cyl((sx * (W / 2 - .001), 0, .022), (sx * (W / 2 + .0085), 0, .022), .0055, s, seg=20)
    st = Part("Strap", at=(0, 0, .022))
    web = mat("cloth", (.055, .058, .050), thread=.9, fuzz=.3)
    w2 = W / 2 + .0062
    path = curve([(-w2, 0, -.004), (-w2, 0, .030), (-w2 + .006, 0, .052), (-w2 + .024, 0, .062), (0, 0, .064), (w2 - .024, 0, .062), (w2 - .006, 0, .052), (w2, 0, .030), (w2, 0, -.004)], 5)
    st.loft([[p + Vector((0, dy, 0)) + (n := Vector(((path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).z, 0, -(path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).x)).normalized()) * dn for dy, dn in ((.010, .0011), (-.010, .0011), (-.010, -.0011), (.010, -.0011))] for i, p in enumerate(path)], web)
    for dy in (-.0075, .0075):
        pass
    decal(b, "script:stelk:8:ink", (0, -D_ / 2, .018), -Y, Z, .060, .008, .003, worn=.3)
    decal(b, "num:6:ink", (.040, -D_ / 2, .008), -Y, Z, .016, .008, .003, worn=.3)
    clip("Open", st, "rotation_euler", [(0, (0, 0, 0)), (.5, (82, 0, 0))])
    hull_all()
    grip("Grip_Main", (0, 0, .086), -Z, X)


def tea():
    a = Asset("tea", OUT, 2048, .3, .2, 36)
    tin, cop = mat("paint", (.060, .105, .042), rough=.34, flake=.3, chip=1.2, wear=.35), mat("metal", (.45, .21, .11), rough=.3, tint=(.07, .14, .10), tarnish=.45)
    band, leaf = mat("paper", (.40, .33, .58), age=.15, rough=.7), mat("leaves", (.035, .050, .020), tones=(.060, .050, .022))
    r, H = .070, .205
    b = Part("Body", sharp=40)
    b.lathe([(0, .003), (r - .006, .003), (r - .004, 0), (r + .0008, 0), (r + .0014, .0014), (r + .0008, .003), (r, .0035)] + [(r, .0035 + (H - .04) * k / 10) for k in range(1, 11)] + [(r - .0015, H - .034), (r - .0015, H), (r - .0025, H + .0006), (r - .0035, H), (r - .0035, H - .030), (0, H - .030)], [cop] * 6 + [tin] * 10 + [cop] * 4 + [tin] * 2, seg=96)
    b.lathe([(r + .0002, .045), (r + .0007, .0452), (r + .0007, .135), (r + .0002, .1352)], band, seg=96, cap=False)
    decal(b, "label_tea", (0, -r - .0007, .090), -Y, Z, .088, .078, .06, worn=.15)
    for x, k in ((-1, 3), (1, 4)):
        decal(b, f"page:lorune:{k}:plum:9:.02", (x * r, 0, .090), (x, 0, 0), Z, .060, .070, .05, worn=.15)
    rng = random.Random(3)
    for i in range(210):                                               # rolled like scrolls
        q, t = (r - .010) * math.sqrt(rng.random()), rng.random() * TAU
        m = T(q * math.cos(t), q * math.sin(t), H - .030 + rng.uniform(.0005, .0045)) @ R(rng.uniform(0, 360), "Z") @ R(rng.uniform(-28, 28), "Y")
        L, w = rng.uniform(.007, .014), rng.uniform(.0009, .0016)
        b.sheet(lambda u, v: ((v - .5) * L, (w * (1 - .35 * u)) * math.cos(u * 8.5) * (1 - .3 * abs(2 * v - 1)), (w * (1 - .35 * u)) * math.sin(u * 8.5) + .0012 * math.sin(3 * v + i)), 7, 3, leaf, .00022, m, dens=.8)
    l = Part("Lid", at=(0, 0, H - .034))
    l.lathe([(r + .0002, 0), (r + .0010, .0006), (r + .0004, .0014), (r + .0004, .034), (r - .0010, .0365), (r - .008, .0385), (r - .011, .0380), (r - .013, .0365), (0, .0365), ], [cop, cop, tin, tin, tin, cop, cop, tin], seg=96, cap=False)
    l.lathe([(r - .0008, 0), (r - .0008, .0345), (0, .0350)], tin, seg=64, cap=False, dens=.4)
    decal(l, "seal:lorune:8:lilac", (0, 0, .0365), Z, Y, .070, .070, .004, worn=.2)
    clip("Open", l, "location", [(0, (0, 0, H - .034)), (.5, (0, 0, H + .03)), (1.1, (.155, 0, .001))])
    hull_all()
    grip("Grip_Main", (0, 0, .10), -Y, Z)


def tinned_food():
    a = Asset("tinned_food", OUT, 2048, .45, .3, 37)
    tin, lab = mat("metal", (.56, .56, .55), rough=.30, tarnish=.25), mat("paper", (.50, .44, .33), age=.7, wear=.9, rough=.72)
    r, H = .0415, .096
    b = Part("Body", sharp=40)
    rim = [(r - .0030, .0025), (r - .0026, .0004), (r - .0006, 0), (r + .0010, .0006), (r + .0012, .0018), (r + .0002, .0030)]
    side = [(r - .0006, .0040)] + [(r - .0006 - (.0007 if .30 < k / 40 < .70 and k % 3 == 1 else 0), .0040 + (H - .0084) * k / 40) for k in range(1, 41)]
    top = [(r + .0002, H - .0030), (r + .0012, H - .0018), (r + .0010, H - .0006), (r - .0006, H), (r - .0026, H - .0004), (r - .0030, H - .0035), (r - .0050, H - .0040), (r - .0060, H - .0036), (r - .0075, H - .0040), (r * .55, H - .0040), (r * .53, H - .0046), (0, H - .0046)]
    b.lathe([(0, .0035)] + rim + side + top, tin, seg=96)
    b.lathe([(r - .0003, .009), (r + .0001, .0092), (r + .0001, H - .0092), (r - .0003, H - .009)], lab, seg=96, cap=False)
    m = T(0, 0, H - .0036)
    ring = [(x * .0118, y * .0155 - .008) for x, y in ngon(36, 1)]
    b.tube([m @ Vector((x, y, .0010 + .0006 * max(0, -y * 60))) for x, y in ring], .0013, tin, 8, closed=True)
    b.prism([(x * .0070, y * .0055 + .0105) for x, y in ngon(24, 1)], .0016, tin, m, .0005)
    b.bolt(m @ Vector((0, .0105, .0016)), Z, .0028, tin, "rivet", .0012)
    decal(b, "label_tin", (0, -r, H / 2), -Y, Z, .066, H - .022, .03, worn=.35)
    decal(b, "page:pellin:3:brown:8:.04", (0, r, H / 2), Y, Z, .060, .060, .03, worn=.4, ink=.7)
    decal(b, "num:0416:ink", (0, -.018, H - .0046), Z, Y, .018, .006, .002, press_only=True, raise_mm=.18, worn=0)
    hull_all()
    grip("Grip_Main", (0, 0, H / 2), -Y, Z)


def torpedo_body():
    a = Asset("torpedo_body", OUT, 4096, .08, .08, 38)
    red, gold, cream = mat("paint", C["ombrey"]["hull"], rough=.28, flake=.25, chip=1.0), mat("metal", C["ombrey"]["accent"], rough=.22, tarnish=.1), mat("paint", C["ombrey"]["second"], rough=.38)
    dk, s = mat("cast", (.045, .043, .045), rough=.45), steel(rough=.24)
    r, L, zc = .262, 2.9, .47
    ax = T(0, L / 2, zc) @ R(90, "X")
    b = Part("Body", sharp=36)
    b.lathe([(0, .060), (.08, .060), (.09, .055), (.13, .0), (.145, -.004), (.160, .004), (.172, .070), (.185, .110), (.225, .190), (.250, .270), (r, .360), (r, .700), (r - .005, .704), (r - .005, .712), (r, .716), (r, 1.30), (r + .008, 1.304), (r + .008, 1.376), (r, 1.38), (r, 2.05), (r - .005, 2.054), (r - .005, 2.062), (r, 2.066),
             (r, 2.46), (r + .006, 2.466), (r + .006, 2.50), (r - .004, 2.506), (r - .012, 2.60), (r - .035, 2.72), (r - .060, 2.79), (r - .068, 2.80), (r - .068, 2.83), (r - .078, 2.838), (r - .092, 2.838), (r - .096, 2.830), (r - .096, 2.48), (0, 2.48)],
            [dk, dk, dk, gold, gold, gold, dk, red, red, red, red, dk, dk, dk, red, gold, gold, gold, red, dk, dk, dk, red, gold, gold, gold, red, red, red, gold, gold, gold, gold, gold, dk, dk], ax, 112)
    for k in range(12):                                                # the empty collar: bolts and contacts for what is delivered on another day
        t = TAU * k / 12
        q = ax @ Vector(((r - .085) * math.cos(t), (r - .085) * math.sin(t), 2.838))
        b.bolt(q, -Y, .007, s, "round")
    for k in range(4):
        t = TAU * k / 4 + .4
        b.cyl(ax @ Vector((.095 * math.cos(t), .095 * math.sin(t), 2.48)), ax @ Vector((.095 * math.cos(t), .095 * math.sin(t), 2.56)), .030, dk if k % 2 else s, hole=.020)
        b.tube(curve([ax @ Vector((.05 * math.cos(t), .05 * math.sin(t), 2.48)), ax @ Vector((.055 * math.cos(t + .5), .055 * math.sin(t + .5), 2.56)), ax @ Vector((.07 * math.cos(t + 1), .07 * math.sin(t + 1), 2.60)), ax @ Vector((.11 * math.cos(t + 1.3), .11 * math.sin(t + 1.3), 2.55))], 5), .007, mat("plastic", ((.5, .06, .04), (.05, .05, .05), (.55, .4, .05), (.1, .2, .4))[k], rough=.5), 8)
    for k in range(6):                                                 # thruster ports in the tail
        t = TAU * (k + .5) / 6
        m = ax @ Matrix.Rotation(t, 4, "Z") @ T(r + .0005, 0, .44) @ R(90, "Y")
        b.lathe([(.016, -.01), (.020, .002), (.026, .004), (.029, .002), (.030, -.004)], gold, m, 24, cap=False)
        b.lathe([(.017, .0005), (0, .0005)], mat("plastic", (.004, .004, .004)), m, 20, cap=False)
    for k in range(3):                                                 # access panels
        m = ax @ R(90 + 120 * k + (0 if k else 0), "Z") @ T(r, 0, 1.72) @ R(90, "Y")
        b.faces([(0, 0, 0)], [], red)
        for i in range(6):
            b.bolt(ax @ Matrix.Rotation(math.radians(150 + 120 * k + (-9 + 18 * (i % 2))), 4, "Z") @ Vector((r, 0, 1.56 + .15 * (i // 2))), (ax.to_3x3() @ Matrix.Rotation(math.radians(150 + 120 * k + (-9 + 18 * (i % 2))), 3, "Z") @ X), .007, gold, "round", .003)
    decal(b, "frame:gold", (r, 0 - .0, zc), X, Z, .62, .20, .09, foil=(.80, .55, .20), worn=.05, rough=.25)
    decal(b, "script:ombrey:51:gold", (r, -.02, zc + .03), X, Z, .46, .055, .09, foil=(.80, .55, .20), worn=.05)
    decal(b, "num:118-0044:gold", (r, -.02, zc - .045), X, Z, .34, .050, .09, foil=(.80, .55, .20), worn=.05)
    decal(b, "script:ombrey:51:gold", (-r, -.02, zc + .03), -X, Z, .46, .055, .09, foil=(.80, .55, .20), worn=.05)
    decal(b, "num:118-0044:gold", (-r, -.02, zc - .045), -X, Z, .34, .050, .09, foil=(.80, .55, .20), worn=.05)
    tg = Part("Tag", at=(0, -L / 2 + .30, zc + r - .004))
    tg.prism(rounded(.085, .055, .008), .0020, gold, T(.06, .03, .0068) @ R(14, "Y") @ R(18, "Z"), .0006)
    tg.tube(curve([(0, .03, .006), (.012, .032, .014), (.024, .034, .009), (.0, .05, .003), (-.03, .03, .002)], 5), .0016, mat("cloth", (.30, .02, .035), thread=.4, shine=.6), 7)
    decal(tg, "num:118-0044:ink", T(.06, .03, .0068) @ R(14, "Y") @ R(18, "Z") @ Vector((.004, -.006, .002)), R(14, "Y").to_3x3() @ Z, (T(0, 0, 0) @ R(14, "Y") @ R(18, "Z")).to_3x3() @ Y, .055, .012, .004, press_only=True, raise_mm=-.3, worn=0)
    decal(tg, "script:ombrey:3", T(.06, .03, .0068) @ R(14, "Y") @ R(18, "Z") @ Vector((.004, .012, .002)), R(14, "Y").to_3x3() @ Z, (R(14, "Y") @ R(18, "Z")).to_3x3() @ Y, .055, .010, .004, press_only=True, raise_mm=-.3, worn=0)
    c = Part("Cradle")                                                 # sledge on the standard footprint, 2.4 by 0.8 m
    for x in (-.33, .33):
        c.box((.10, 2.36, .085), (x, 0, .0625), cream, .008)
        for y in (-1.13, 1.13):
            c.box((.085, .085, .022), (x + math.copysign(.0, x), y, .011), dk, .004)
    for y in (-.78, .78):
        o = [(-.38, .0), (.38, .0), (.38, .05)] + [(.31 * math.cos(t), .365 + .31 * math.sin(t)) for t in []] + [(.300, .30), (.262, .335)] + [(.268 * math.cos(t), .365 + .268 * math.sin(t)) for t in np.linspace(-.12, -math.pi + .12, 25)] + [(-.262, .335), (-.300, .30), (-.38, .05)]
        c.prism(o, .09, cream, T(0, y + .045, .105) @ R(90, "X"), .006)
        c.sheet(lambda u, v: (.2655 * math.cos(-.2 - 2.74 * u), y + (v - .5) * .085, .470 + .2655 * math.sin(-.2 - 2.74 * u)), 30, 2, rubber((.03, .03, .03)), .006)
        st_ = [(.2665 * math.cos(t), y, zc + .2665 * math.sin(t)) for t in np.linspace(-.15, math.pi + .15, 34)]
        c.loft([[(p[0] * (1 + dn), p[1] + dy, zc + (p[2] - zc) * (1 + dn)) for dy, dn in ((.022, .012), (-.022, .012), (-.022, .0), (.022, .0))] for p in st_], mat("cloth", (.30, .02, .035), thread=1.2, shine=.2))
        for sx in (1, -1):
            c.box((.030, .060, .070), (sx * .283, y, zc - .055), s, .005)
    for s_ in range(8):
        a0, a1 = TAU * s_ / 8, TAU * (s_ + 1) / 8
    hull([(r * math.cos(t), y, zc + r * math.sin(t)) for t in np.linspace(0, TAU, 14) for y in (-L / 2 + .1, L / 2)])
    collide((.76, 2.36, .30), (0, 0, .15))
    mark("Interact_01", (0, -L / 2 + .06, zc), Y)
    mark("Warhead", (0, -L / 2 + .06, zc), -Y)


def toy():
    a = Asset("toy", OUT, 2048, .8, .4, 39)
    wd = (.34, .20, .10)
    teal, coral, bare = mat("wood", wd, coat=C["pellin"]["hull"], axis="x", ring=2.5, chip=1.6, rough=.5), mat("wood", wd, coat=C["pellin"]["second"], axis="x", ring=2.5, chip=1.6), mat("wood", wd, axis="x", ring=2.5, rough=.45)
    must = mat("wood", wd, coat=C["pellin"]["accent"], axis="z", ring=2.5, chip=1.4)
    b = Part("Body", sharp=40)

    def f(P):                                                          # whittled: flat knife cuts all over
        h = brick(P, (.135, .040, .026), .011, (0, 0, .034))
        h = np.maximum(h, (P[:, 0] * .62 + P[:, 2] * .55) - .063)
        h = np.maximum(h, (P[:, 0] * .55 + np.abs(P[:, 1]) * .8) - .047)
        h = smin(h, brick(P, (.050, .030, .024), .006, (-.016, 0, .054)), .004)
        h = smin(h, capsule(P, (-.066, .020, .036), (-.040, .020, .036), .0105), .003)
        h = smin(h, capsule(P, (-.066, -.020, .036), (-.040, -.020, .036), .0105), .003)
        d1, d2, w = noise.cells(P / np.array([.019, .011, .010]), 4)
        return h - .0007 * (d1 - .5)
    b.solid(f, (-.085, -.045, .010), (.080, .045, .080), .0017, teal, keep=.5, which=lambda c: np.where((c[:, 2] > .0485) & (np.abs(c[:, 0] + .016) < .030), coral, np.where(c[:, 0] < -.0585, coral, teal)))
    for x, y, r in ((.036, 1, .0125), (.036, -1, .0125), (-.040, 1, .0125), (-.040, -1, .0125), (.0, 1, .0118)):      # the fifth wheel
        b.lathe([(0, 0), (r - .001, 0), (r, .001), (r, .0055), (r - .001, .0065), (.004, .0065), (.0035, .0085), (0, .009)], must, T(x, y * .0215, r + .0001) @ R(-90 * y, "X"), 26)
        b.cyl((x, y * .010, r), (x, y * .024, r), .0026, bare, seg=12)
    b.cyl((-.016, 0, .060), (-.016, 0, .083), .0030, bare, seg=12)
    b.cyl((-.016, 0, .0825), (-.016, 0, .0870), .0052, coral, seg=14)
    for k in range(3):
        decal(b, "disc:ink", (-.030 + k * .013, -.015, .057), -Y, Z, .0065, .0065, .004, worn=.5)
    decal(b, "glyph1:pellin:9:pale", (.018, -.020, .034), -Y, Z, .011, .015, .006, worn=.5)
    hull_all()
    grip("Grip_Main", (0, 0, .04), -Y, X)


def translator():
    a = Asset("translator", OUT, 2048, .25, .12, 40)
    br, pearl, blue = mat("metal", BRONZE, rough=.24, tarnish=.2), mat("plastic", (.42, .45, .49), rough=.36, grain=.6), mat("plastic", C["human"]["second"], rough=.3, grain=.5)
    lit = mat("light", (.10, .34, 1.0), glow=3.0, label="Light_Ring")
    b = Part("Body", sharp=40)
    r = .037
    b.lathe([(0, 0), (.024, 0), (.032, .0010), (.0355, .0030), (r, .0052), (r, .0088), (.0362, .0104), (.0330, .0112), (.0322, .0108), (.0300, .0108), (.0294, .0112), (.0235, .0124), (.0228, .0118), (.0150, .0118), (.0140, .0112), (0, .0108)],
            [pearl, pearl, pearl, br, br, br, br, br, blue, blue, pearl, pearl, blue, blue, blue], seg=96)
    g = Part("Glow")
    g.lathe([(.0303, .0109), (.0303, .01165), (.0319, .01165), (.0319, .0109)], lit, seg=96, cap=False)
    for k in range(3):                                                 # holes for the voice
        for q in range(6 * k or 1):
            t = TAU * q / (6 * k or 1)
            b.lathe([(.0009, 0), (0, 0)], mat("plastic", (.003, .003, .004), rough=.9), T(.0044 * k * math.cos(t), .0044 * k * math.sin(t), .0111 + .00015), 10, cap=False)
    for t in (35, 145, 270):
        b.box((.0052, .0016, .0010), T(.0265 * math.cos(math.radians(t)), .0265 * math.sin(math.radians(t)), .0121) @ R(t + 90, "Z"), br, .0003, 1)
    b.box((.011, .007, .0060), (0, r + .0010, .0070), br, .0015)
    b.tube([(.0042 * math.cos(t), r + .0062, .0070 + .0042 * math.sin(t)) for t in [TAU * k / 24 for k in range(24)]], .0011, br, 8, closed=True)
    cord = mat("cloth", (.030, .034, .050), thread=.5, fuzz=.6)
    q = curve([(0, r + .0066, .0112), (.010, .058, .004), (.034, .082, .0017), (.060, .108, .0017), (.056, .150, .0017), (.018, .170, .0017), (-.026, .158, .0017), (-.055, .122, .0017), (-.040, .088, .0017), (-.012, .060, .004), (0, r + .0062, .0030)], 9)
    b.tube(q, .0015, cord, 8)
    b.cyl((-.016, .1655, .0025), (-.004, .1690, .0025), .0030, br, seg=18)
    decal(b, "script:human:88:pale", (0, -.0262, .0118), Z, Y, .020, .0030, .003, worn=.1)
    hull_all()
    grip("Grip_Main", (0, 0, .006), -Y, X)
    mark("Speaker", (0, 0, .012), Z, Y)


def water_filter():
    a = Asset("water_filter", OUT, 4096, .28, .2, 41)
    pearl, shade, br = mat("paint", C["human"]["hull"], rough=.42, chip=1.4), mat("paint", (.15, .20, .27), rough=.44, chip=1.2), mat("metal", BRONZE, rough=.28)
    s, dk = steel(rough=.26), mat("cast", (.045, .047, .050), rough=.5)
    r, H = .178, .88
    b = Part("Body", sharp=38)
    arc0 = 58                                                          # degrees left open for the window, in front
    b.lathe([(0, .060), (r - .02, .060), (r - .006, .064), (r, .072), (r, .180), (r + .010, .184), (r + .013, .190), (r + .013, .210), (r + .010, .216), (r, .220)], [shade] * 4 + [pearl] * 6, seg=96, cap=False)
    m = R(-90 + arc0 / 2, "Z")
    b.lathe([(r, .220), (r, .640), (r - .012, .640), (r - .012, .220), (r, .220)], pearl, m, 80, 360 - arc0)
    b.lathe([(r, .640), (r + .010, .644), (r + .013, .650), (r + .013, .670), (r + .010, .676), (r, .680), (r, .740), (r - .010, .775), (r - .045, .800), (r - .09, .808), (.060, .810), (.060, .835), (0, .835)], [pearl] * 10 + [shade] * 2, seg=96, cap=False)
    b.lathe([(r - .013, .222), (0, .222)], dk, seg=48, cap=False, dens=.4)
    b.lathe([(0, .638), (r - .013, .638)], dk, seg=48, cap=False, dens=.4)
    for z in (.200, .660):                                             # band bolts
        for k in range(10):
            t = TAU * (k + .5) / 10
            b.bolt(((r + .013) * math.cos(t), (r + .013) * math.sin(t), z), (math.cos(t), math.sin(t), 0), .0065, br, "round")
    for k in range(5):                                                 # what the water goes through, seen through the window
        z = .235 + k * .080
        col = ((.16, .12, .07), (.45, .38, .26), (.025, .025, .027), (.50, .52, .54), (.06, .16, .30))[k]
        b.lathe([(0, z), (r - .022, z), (r - .020, z + .002), (r - .020, z + .062), (r - .022, z + .064), (0, z + .064)], mat("grainy", col, size=(3.5, 1.8, 2.5, 1.2, 1.2)[k], rough=.6), seg=64, dens=.6)
        b.lathe([(r - .030, z + .064), (r - .017, z + .064), (r - .017, z + .078), (r - .030, z + .078)], s, seg=64, cap=False, dens=.6)
    g = Part("Window")
    g.lathe([(r - .004, .222), (r - .004, .638)], mat("glass", (.80, .90, .95), alpha=.16), R(-90 - arc0 / 2 - 2, "Z"), 24, arc0 + 4, cap=False)
    for sx in (1, -1):                                                 # its frame
        t = math.radians(-90 + sx * arc0 / 2)
        b.box((.016, .018, .424), T((r - .002) * math.cos(t), (r - .002) * math.sin(t), .430) @ Matrix.Rotation(t, 4, "Z"), br, .003)
    for z in (.226, .634):
        b.tube([((r + .002) * math.cos(t), (r + .002) * math.sin(t), z) for t in np.linspace(math.radians(-90 - arc0 / 2), math.radians(-90 + arc0 / 2), 20)], .0055, br, 8)
    for k in range(3):                                                 # feet that can be staked
        t = TAU * k / 3 + math.pi / 2
        m = Matrix.Rotation(t, 4, "Z")
        b.tube(curve([m @ Vector(v) for v in ((r - .02, 0, .10), (r + .03, 0, .075), (r + .06, 0, .03), (r + .065, 0, .012))], 5), .014, dk, 12)
        b.cyl(m @ Vector((r + .065, 0, 0)), m @ Vector((r + .065, 0, .014)), .036, dk, hole=.006)
    for sx, z, rr in ((1, .150, .021), (-1, .720, .016)):              # dirty water in, clean water out
        b.cyl((sx * (r - .01), 0, z), (sx * (r + .035), 0, z), rr * 1.25, br, seg=28)
        b.cyl((sx * (r + .030), 0, z), (sx * (r + .060), 0, z), rr * 1.45, dk, seg=8)
        ends = [(sx * (r + .055), 0, z), (sx * (r + .13), 0, z - .005), (sx * (r + .19), -.02, z * .55 + .01), (sx * (r + .17), -.07, .05), (sx * (r + .10), -.16, .021), (sx * (r - .02), -.27, .021), (sx * (r - .15), -.30, .021)]
        h = curve(ends, 12)
        b.tube(h, lambda u, rr=rr: rr * (1 + .05 * math.sin(u * 420)), mat("plastic", (.045, .050, .060) if sx > 0 else (.030, .085, .20), rough=.55), 14, dens=.8)
        d = (h[-1] - h[-2]).normalized()
        b.cyl(h[-1] - d * .02, h[-1] + d * .045, rr * 1.25, br, seg=24, hole=rr * .8)
    c = Part("Crank", at=(0, 0, .835))
    c.cyl((0, 0, 0), (0, 0, .030), .030, br)
    c.box((.170, .026, .012), (.062, 0, .030), s, .004)
    c.cyl((.135, 0, .030), (.135, 0, .048), .008, s)
    c.lathe([(0, 0), (.011, 0), (.0135, .003), (.0155, .030), (.0145, .060), (.0125, .078), (.008, .084), (0, .085)], mat("plastic", (.022, .070, .17), rough=.5), T(.135, 0, .046), 28)
    for sx in (1, -1):
        b.handle((sx * (r + .001) * math.cos(.5), (r + .001) * math.sin(.5), .34), (sx * (r + .001) * math.cos(.5), (r + .001) * math.sin(.5), .52), .045, .0085, rubber(), br, (sx * math.cos(.5), math.sin(.5), 0))
    decal(b, "label:human:21:pale:ink:liquid", (0, -r, .125), -Y, Z, .14, .062, .04, worn=.2)
    decal(b, "plate:human:9:grey", (0, -r - .0, .710), -Y, Z, .11, .036, .03, worn=.1)
    clip("Work", c, "rotation_euler", [(0, (0, 0, 0)), (.5, (0, 0, 120)), (1, (0, 0, 240)), (1.5, (0, 0, 360))], True)
    hull([(q * math.cos(t), q * math.sin(t), z) for q, z in ((r + .09, 0), (r + .012, .08), (r + .012, .7), (.07, .84)) for t in np.linspace(0, TAU, 12)])
    mark("Grip_Crank", (.135, 0, .09), -Y, Z, c)
    grip("Grip_Main", ((r + .046) * math.cos(.5), (r + .046) * math.sin(.5), .43), (math.cos(.5), math.sin(.5), 0), Z)
    grip("Grip_Off", (-(r + .046) * math.cos(.5), (r + .046) * math.sin(.5), .43), (-math.cos(.5), math.sin(.5), 0), Z)
    mark("Interact_01", (0, -r, .86), Y)
    mark("Pour_01", ((-(r - .15)) * 1.0, -.30, .021), -X)
