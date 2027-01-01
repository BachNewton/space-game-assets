"""Goods, first half: see goods.py."""
from kit import *                                                      # noqa: F401,F403
from kit import _inside                                                # noqa: F401
from cultures import CULTURES as C

STEEL, BRASS, BRONZE, GOLD, DARKMETAL = (.50, .50, .49), (.60, .40, .14), (.46, .27, .13), (.80, .55, .20), (.10, .10, .105)
steel = lambda **k: mat("metal", STEEL, **{"rough": .30, **k})         # noqa: E731
rubber = lambda c=(.022, .022, .024): mat("plastic", c, rough=.72)     # noqa: E731


def rag(p, at, r, color, seed=1, tilt=(0, 0, 1)):
    """A strip of cloth knotted round a pipe."""
    m, c = along(at, Vector(at) + Vector(tilt)), mat("cloth", color, thread=.8, wear=.5)
    p.tube([(r * math.cos(a), r * math.sin(a), .004 * math.sin(3 * a)) for a in [TAU * k / 24 for k in range(24)]], .0075, c, 8, closed=True, flat=.45, at=m)
    p.box((.020, .018, .020), m @ T(r + .006, 0, 0), c, .006, 3)
    rng = random.Random(seed)
    for s in (1, -1):
        a, b = rng.uniform(.2, .8), rng.uniform(.05, .09)
        p.sheet(lambda u, v, s=s, a=a, b=b: (r + .012 + .035 * u + .006 * math.sin(7 * u), s * (.008 + .035 * u * a) + (v - .5) * (.018 + .012 * u), -b * u * u + .004 * math.sin(9 * v + 5 * u)), 8, 4, c, .0016, m)


def air_scrubber():
    a = Asset("air_scrubber", OUT, 2048, .22, .2, 3)
    blue, bronze = mat("paint", (.15, .20, .27), rough=.44, chip=1.2), mat("metal", BRONZE, rough=.28)
    dark, white = mat("cast", (.045, .047, .05), rough=.5), mat("paint", (.50, .52, .54), rough=.42)
    b = Part("Body")
    r, L = .205, .50
    ax = T(0, L / 2, r + .055) @ R(90, "X")                            # its Z runs to the front
    b.lathe([(r - .030, L - .055), (r - .030, L - .008), (r - .026, L), (r + .004, L), (r + .009, L - .005), (r + .009, L - .045), (r + .004, L - .050), (r, L - .052), (r, L - .140), (r - .004, L - .143), (r - .004, L - .149), (r, L - .152),
             (r, .150), (r - .004, .147), (r - .004, .141), (r, .138), (r, .052), (r + .004, .050), (r + .009, .045), (r + .009, .014), (r + .002, .004), (r - .02, 0), (.09, 0), (.088, -.006), (0, -.006)],
            [dark, white, white, white, white, white, white, blue, blue, dark, dark, blue, blue, dark, dark, blue, blue, white, white, white, white, white, dark, dark], ax, 96)
    b.lathe([(r - .030, L - .055), (.0, L - .058)], dark, ax, 96, dens=.5)
    for k in range(7):                                                 # slots that let the cleaned air out
        for q in range(16):
            an = TAU * (q + .5) / 16
            if abs(math.sin(an) + 1) > .35:
                b.box((.045, .003, .0065), ax @ Matrix.Rotation(an, 4, "Z") @ T(r + .0006, 0, .175 + k * .026) @ R(90, "Z"), dark, .0008, 1)
    for an in (45, 135, 225, 315):                                     # bronze clips over both seams
        for z in (.1445, L - .1465):
            m = ax @ R(an, "Z") @ T(r + .003, 0, z)
            b.box((.007, .034, .062), m, bronze, .002)
            b.box((.012, .026, .020), m @ T(.004, 0, .014), bronze, .003)
            b.cyl(m @ Vector((.004, -.020, -.020)), m @ Vector((.004, .020, -.020)), .0045, steel())
    b.tube([ax @ Vector((rr * math.cos(t), rr * math.sin(t), L - .006)) for rr in (.168,) for t in [TAU * k / 64 for k in range(64)]], .0035, bronze, 8, closed=True)
    for rr in (.035, .062, .089, .116, .143):                          # the grille
        b.tube([ax @ Vector((rr * math.cos(t), rr * math.sin(t), L - .008)) for t in [TAU * k / 48 for k in range(48)]], .0022, steel(), 7, closed=True)
    for k in range(6):
        t = TAU * k / 6
        b.cyl(ax @ Vector((.010 * math.cos(t), .010 * math.sin(t), L - .011)), ax @ Vector((.176 * math.cos(t), .176 * math.sin(t), L - .011)), .0028, steel(), seg=10)
    b.lathe([(.020, L - .016), (.020, L - .006), (.016, L - .002), (0, L - .002)], bronze, ax, 32)
    for y in (-.14, .14):                                              # feet
        b.prism([(-.15, 0), (.15, 0), (.15, .018), (.125, .085), (.085, .070), (.045, .058), (0, .054), (-.045, .058), (-.085, .070), (-.125, .085), (-.15, .018)], .030, dark, T(0, y + .015, 0) @ R(90, "X"), .003)
        for s in (1, -1):
            b.box((.05, .036, .008), (s * .125, y, .004), rubber(), .002)
    b.handle((0, -.10, .46), (0, .10, .46), .055, .0085, rubber(), bronze)
    for y, rr in ((.255, .038), (.255, .024)):                         # air in and out at the back
        x = .075 if rr > .03 else -.075
        b.cyl((x, .248, .26), (x, .285, .26), rr, white, hole=rr * .78)
        b.cyl((x, .270, .26), (x, .278, .26), rr * 1.18, bronze, hole=rr * 1.0)
    b.box((.090, .060, .010), (0, -.170, .46), white, .004)
    b.box((.060, .006, .003), (0, -.186, .4655), mat("light", (.10, .32, 1.0), glow=2.5), .0008, 1)
    decal(b, "label:human:11", (0, -.160, .466), Z, (0, 1, 0), .062, .026, .012, worn=.1)
    decal(b, "plate:human:7:grey", ax @ Vector((r * math.cos(math.radians(160)), r * math.sin(math.radians(160)), .32)), ax.to_3x3() @ Vector((math.cos(math.radians(160)), math.sin(math.radians(160)), 0)), Z, .11, .045, .03)
    f = Part("Fan", at=ax @ Vector((0, 0, L - .035)), rot=(90, 0, 0))
    f.lathe([(.030, -.012), (.030, .010), (.022, .016), (0, .016)], dark, seg=32)
    for k in range(7):
        m = R(360 * k / 7, "Z")
        f.sheet(lambda u, v: (.026 + .138 * u, (v - .5) * (.045 + .050 * u) + .02 * u * u, (v - .5) * -.030 * (1.25 - .6 * u)), 8, 5, dark, .0022, m)
    clip("Idle", f, "rotation_euler", [(0, (90, 0, 0)), (1, (90, 0, 120)), (2, (90, 0, 240)), (3, (90, 0, 360))], True)
    hull_all()
    grip("Grip_Main", (0, 0, .515), -Z, -Y)


def antique():
    a = Asset("antique", OUT, 2048, .5, .35, 9)
    body = mat("glaze", (.50, .43, .31), rough=.20, crackle=.8, chip=.5, wear=.35)
    dark = mat("glaze", (.030, .034, .095), rough=.18, crackle=.5, wear=.3)
    gild = mat("paint", (.80, .55, .20), rough=.26, flake=1, bare=(.34, .20, .10), bare_metal=0, primer=(.30, .09, .04), chip=2.2, wear=.9)
    b = Part("Body", sharp=50)
    key = [(.0, .006), (.060, .004), (.066, 0), (.072, .004), (.073, .014), (.066, .020), (.064, .028), (.078, .070), (.104, .135), (.122, .205), (.124, .250), (.112, .300), (.086, .338), (.070, .352), (.066, .362), (.066, .385), (.072, .392), (.072, .398), (.064, .400), (.060, .392), (.060, .35), (.0, .30)]
    p = key[:6] + [(v.x, v.y) for v in curve([(r, h, 0) for r, h in key[6:14]], 7)] + key[14:]
    mats = []
    for (r0, h0), (r1, h1) in zip(p, p[1:]):
        h = (h0 + h1) / 2
        mats.append(gild if h < .016 and r0 > .05 or .292 < h < .306 or .384 < h or .134 < h < .142 else dark if .306 <= h < .36 or h < .07 else body)
    b.lathe(p, mats, seg=96)
    for s in (1, -1):
        b.tube(curve([(s * .100, 0, .318), (s * .135, 0, .338), (s * .140, 0, .300), (s * .121, 0, .262)], 6), lambda t: .0085 - .002 * math.sin(t * math.pi), gild, 14)
    l = Part("Lid", at=(0, 0, .400), sharp=50)
    l.lathe([(.056, -.010), (.060, -.006), (.060, 0), (.073, .001), (.076, .005), (.072, .011)] + [(v.x, v.y) for v in curve([(.066, .015, 0), (.048, .032, 0), (.022, .044, 0), (.012, .050, 0), (.010, .058, 0), (.019, .070, 0), (.016, .084, 0), (.004, .094, 0), (0, .095, 0)], 5)],
            [dark] * 2 + [gild] * 4 + [dark] * 12 + [gild] * 40, seg=72)
    decal(b, "label_wear:paler", (0, -.123, .228), -Y, Z, .088, .058, .03, worn=.3, rough=.62)
    for k in range(9):                                                 # a frieze in worn gold
        t = TAU * (k + .5) / 9 - math.pi / 2
        if abs(math.sin(t) + 1) > .15:
            decal(b, f"motif:{k % 3}", (.121 * math.cos(t), .121 * math.sin(t), .222), (math.cos(t), math.sin(t), 0), Z, .050, .060, .03, foil=GOLD, worn=.75, rough=.3)
    clip("Open", l, "location", [(0, (0, 0, .400)), (.5, (0, 0, .47)), (1.0, (0, -.05, .55))])
    hull_all()
    grip("Grip_Main", (.0, 0, .37), -Y, Z)
    grip("Grip_Off", (0, 0, .03), -Y, Z)


def bottled_fuel():
    a = Asset("bottled_fuel", OUT, 2048, .8, .55, 5)
    blue = mat("paint", (.10, .36, .36), rough=.46, chip=2.6, rust=.18, primer=(.30, .12, .05))
    b = Part("Body", sharp=50)
    p = [(0, .030), (.085, .022), (.100, .010), (.106, 0), (.114, .002), (.118, .012), (.121, .030)] + [(.128, .050), (.1295, .07)] + [(.1295, .07 + .33 * k / 22) for k in range(1, 23)] + [(v.x, v.y) for v in curve([(.1295, .40, 0), (.122, .432, 0), (.098, .464, 0), (.062, .484, 0), (.036, .490, 0), (.034, .508, 0)], 5)] + [(0, .508)]
    b.lathe(p, blue, seg=96)
    b.shape(lambda P: dents(P, [((.12, -.05, .28), .07, .012, (-1, .4, 0)), ((-.09, -.10, .17), .05, .008, (1, 1, 0)), ((-.03, .13, .33), .09, .013, (.2, -1, 0)), ((.05, -.125, .12), .035, .005, (-.3, 1, .1)), ((.09, .05, .455), .05, .007, (-.5, -.3, -1))]))
    for z in (.085, .385):                                             # weld beads
        b.tube([(.1305 * math.cos(t), .1305 * math.sin(t), z + .0006 * math.sin(40 * t)) for t in [TAU * k / 90 for k in range(90)]], .0022, blue, 6, closed=True)
    s = steel(rough=.36, wear=.6)
    b.cyl((0, 0, .505), (0, 0, .535), .024, mat("metal", BRASS, rough=.36), seg=32)
    b.lathe([(.021, .535), (.021, .556), (.017, .560), (.010, .560), (.010, .576)], mat("metal", BRASS, rough=.36), seg=6)
    b.cyl((.01, 0, .548), (.052, 0, .548), .0095, mat("metal", BRASS, rough=.34), seg=20)
    b.cyl((.044, 0, .548), (.060, 0, .548), .013, s, seg=6)
    b.lathe([(.006, .570), (.006, .590), (0, .590)], s, seg=14)
    wheel = mat("paint", (.55, .07, .03), rough=.5, chip=1.6)
    b.tube([(.026 * math.cos(t) * (1 + .05 * math.cos(6 * t)), .026 * math.sin(t) * (1 + .05 * math.cos(6 * t)), .587) for t in [TAU * k / 48 for k in range(48)]], .0048, wheel, 10, closed=True)
    for k in range(3):
        b.tube([(0, 0, .587), (.026 * math.cos(TAU * k / 3), .026 * math.sin(TAU * k / 3), .587)], .0042, wheel, 8)
    for k in range(3):                                                 # a guard whose rim is the handle
        t = TAU * (k + .25) / 3
        q = lambda r, z: (r * math.cos(t), r * math.sin(t), z)         # noqa: E731
        b.tube(curve([q(.092, .462), q(.094, .52), q(.082, .590), q(.074, .628)], 5), .0075, blue, 12)
    b.tube([(.074 * math.cos(t), .074 * math.sin(t), .630) for t in [TAU * k / 64 for k in range(64)]], .0105, rubber((.03, .03, .03)), 14, closed=True)
    n = Part("Net")
    rope = mat("cloth", (.30, .21, .12), thread=.7, wear=.7, fuzz=1)
    rad = lambda z: .1355 if z < .40 else .1355 - 1.6 * (z - .40) ** 1.35     # noqa: E731
    for k in range(9):
        for s_ in (1, -1):
            n.tube([(rad(z) * math.cos(t), rad(z) * math.sin(t), z) for z, t in [(.045 + .405 * i / 44, TAU * k / 9 + s_ * 1.4 * TAU * i / 44 / 2.0) for i in range(45)]], .0033, rope, 6, dens=.7)
    for z in (.045, .448):
        n.tube([((rad(z) + .002) * math.cos(t), (rad(z) + .002) * math.sin(t), z) for t in [TAU * k / 64 for k in range(64)]], .0046, rope, 8, closed=True, dens=.7)
    decal(b, "danger:blast", (0, -.1295, .30), -Y, Z, .085, .085, .03, worn=.6)
    decal(b, "num:07-118:pale", (0, -.1295, .205), -Y, Z, .10, .028, .03, worn=.7)
    hull_all()
    grip("Grip_Main", (0, -.074, .630), -Z, X)


def cipher_key():
    a = Asset("cipher_key", OUT, 1024, .15, .12, 4)
    black, velvet, silver = mat("plastic", (.020, .016, .026), rough=.34), mat("cloth", (.050, .010, .040), thread=.35, fuzz=1, shine=.3), mat("metal", (.50, .50, .53), rough=.24)
    W, H, D_ = .096, .042, .026
    b = Part("Body")
    holes = [[(x + .0135 * math.cos(t), .0135 * math.sin(t)) for t in [TAU * k / 40 for k in range(40)]] for x in (-.029, 0, .029)]
    b.slab(rounded(W, H, .006), [], .004, black)
    b.slab(rounded(W, H, .006), [rounded(W - .004, H - .004, .0045)], .0155, black, .0155)
    b.slab(rounded(W - .0042, H - .0042, .0045), holes, .0135, velvet, .011, at=(0, 0, .001))
    sp, ink = mat("plastic", (.012, .011, .014), rough=.28), mat("paper", (.66, .62, .52), leaves=.25, axis="y", age=.1)
    for x in (-.029, 0):
        m = T(x, 0, .0035)
        b.lathe([(.0030, .0), (.0125, 0), (.0128, .0006), (.0128, .0014), (.0045, .0016), (.0045, .0105), (.0128, .0108), (.0128, .0118), (.0124, .0122), (.0035, .0122), (.0030, .0116), (.0030, 0)], sp, m, 44)
        b.lathe([(.0046, .0018), (.0108, .0018), (.0108, .0104), (.0046, .0104)], mat("paper", (.66, .62, .52), leaves=.3, axis="x", age=.05), m, 40, cap=False)
        b.sheet(lambda u, v: (x + .0108 * math.cos(.5 + 1.0 * u) + .006 * u * u, -.0108 * math.sin(.5 + 1.0 * u) - .004 * u, .0052 + .0085 * v + .0015 * u), 10, 2, mat("paper", (.66, .62, .52)), .00025)
    l = Part("Lid", at=(0, H / 2, .0160))
    l.slab(rounded(W, H, .006), [rounded(W - .004, H - .004, .0045)], .010, black, .0075, at=T(0, -H / 2, .0100) @ R(180, "X"))
    l.box((W - .006, H - .006, .002), (0, -H / 2, .0078), velvet, .0006, 1)
    l.box((.016, .0022, .006), (0, -H - .0005, .001), silver, .0006)
    for x in (-.03, .03):
        b.cyl((x - .007, H / 2 + .0012, .0158), (x + .007, H / 2 + .0012, .0158), .0014, silver, seg=12)
    decal(l, "disc:faint", (0, -H / 2, .0100), Z, Y, .006, .006, .003, foil=(.5, .5, .53))
    clip("Open", l, "rotation_euler", [(0, (0, 0, 0)), (.6, (-108, 0, 0))])
    hull_all()
    grip("Grip_Main", (0, 0, .013), -Y, X)


def contract_seal():
    a = Asset("contract_seal", OUT, 2048, .04, .04, 6)
    red, cream = mat("leather", (.115, .010, .020), rough=.42), mat("paper", (.74, .67, .52), age=.05, rough=.7)
    brass = mat("metal", (.72, .47, .15), rough=.20, tarnish=.1)
    b = Part("Body")
    W, H = .235, .325
    b.slab(rounded(W, H, .006), [], .0030, red)
    b.box((W - .014, H - .014, .0030), (.003, 0, .0045), mat("paper", (.74, .67, .52), leaves=.3, axis="z"), .0004, 1)
    b.box((W - .016, H - .018, .0005), (.003, 0, .0063), cream, 0)
    c = Part("Cover")
    c.sheet(lambda u, v: (-W / 2 + .001 + W * u, H / 2 - .0005 - .195 * v, .0072 + .0011 * math.sin(u * math.pi) + .0008 * v), 20, 16, red, .0024)
    b.tube([(-W / 2 + .0005, H / 2 - .003 - (H - .006) * k / 10, .0042) for k in range(11)], .0044, red, 10, flat=.8)
    for x, y in ((-1, 1), (1, 1)):                                     # brass corners
        c.prism([(0, 0), (.026, 0), (0, .026)], .0031, brass, T(x * (W / 2 - .0005), y * (H / 2), .0059) @ R({(-1, 1): -90, (1, 1): 180}[(x, y)], "Z"), .0006)
    decal(c, "seal:ombrey:5", (.006, .078, .0085), Z, Y, .10, .10, .006, foil=(.80, .55, .20), rough=.24, raise_mm=-.15)
    decal(c, "frame", (.004, H / 2 - .098, .0085), Z, Y, .205, .175, .006, foil=(.80, .55, .20), rough=.24, raise_mm=-.1)
    decal(b, "page:ombrey:9:ink:7:.06", (.0, -.060, .0066), Z, Y, .200, .058, .004, worn=0)
    for s in (1, -1):
        decal(b, f"signature:{s + 4}:{'blue' if s > 0 else 'ink'}", (s * .066, -.108, .0066), Z, Y, .078, .030, .004, worn=0)
        decal(b, "band:ink", (s * .066, -.126, .0066), Z, Y, .078, .0006, .004, worn=0)
    s = Part("Seal", at=(0, -.118, .0066))
    s.sheet(lambda u, v: ((u - .5) * .022, .075 * (1 - v) - .004, .0016 - .0008 * v), 4, 12, mat("cloth", (.30, .02, .035), thread=.3, shine=.8), .0006)
    s.lathe([(0, 0), (.036, 0), (.0385, .0015), (.0385, .0055), (.0365, .0080), (.0335, .0080), (.0325, .0066), (.0270, .0066), (.0262, .0074), (0, .0074)], brass, seg=96)
    decal(s, "seal:ombrey:5:ink:36", (0, 0, .0075), Z, Y, .064, .064, .004, press_only=True, raise_mm=.55, worn=0)
    hull_all()
    grip("Grip_Main", (W / 2 - .02, 0, .004), X, Y)


def engine_part():
    a = Asset("engine_part", OUT, 4096, .8, .6, 8)
    teal, coral, mustard = (mat("paint", C["pellin"][k], rough=.5, chip=3, rust=.25) for k in ("hull", "second", "accent"))
    iron, al = mat("cast", (.075, .075, .078), rust=.25), mat("cast", (.34, .34, .33), rough=.5)
    copper, br, s = mat("metal", (.62, .26, .12), rough=.30, tint=(.10, .15, .10), tarnish=.5), mat("metal", BRASS, rough=.34, tarnish=.5), steel(rough=.38, tarnish=.5)
    b = Part("Body")
    W, D_, H = 1.2, .8, .52                                            # an open crate on the standard footprint, patched from panels of others
    b.box((W - .02, D_ - .02, .020), (0, 0, .075), teal, .002, dens=.5)
    for y in (-.30, 0, .30):
        b.box((W - .04, .09, .060), (0, y, .034), mat("wood", (.30, .19, .10), axis="x", wear=.7, dirt=.8), .004, dens=.6)
    sides = [((W - .10, .018, .36), (0, -(D_ / 2 - .016), .30), teal), ((W - .10, .018, .36), (0, D_ / 2 - .016, .30), mustard), ((.018, D_ - .10, .36), (W / 2 - .016, 0, .30), coral), ((.018, D_ - .10, .36), (-(W / 2 - .016), 0, .30), teal)]
    for size, at, m in sides:
        b.box(size, at, m, .003)
        for z in (.16, .30, .44):                                      # pressed ribs
            q = (size[0] - .10 if size[0] > .1 else .026, size[1] - .10 if size[1] > .1 else .026, .022)
            b.box(q, (at[0], at[1], z), m, .008, 3)
    for sx in (1, -1):
        for sy in (1, -1):
            x, y = sx * (W / 2 - .035), sy * (D_ / 2 - .035)
            b.prism([(0, 0), (.070, 0), (.070, .008), (.008, .008), (.008, .070), (0, .070)], H - .008, iron, T(sx * (W / 2 - .002), sy * (D_ / 2 - .002), .004) @ R({(1, 1): 180, (-1, 1): 270, (1, -1): 90, (-1, -1): 0}[(sx, sy)], "Z"), .002)
            for z in (.14, .26, .38, .48):
                b.bolt((sx * (W / 2 - .002), sy * (D_ / 2 - .045), z), (sx, 0, 0), .008, s, "round")
                b.bolt((sx * (W / 2 - .045), sy * (D_ / 2 - .002), z), (0, sy, 0), .008, s, "round")
    for sy in (1, -1):
        b.box((W - .04, .030, .030), (0, sy * (D_ / 2 - .017), H - .017), iron, .004)
    for sx in (1, -1):
        b.box((.030, D_ - .06, .030), (sx * (W / 2 - .017), 0, H - .017), iron, .004)
    b.box((W - .06, D_ - .06, .030), (0, 0, .10), mat("foam", (.07, .07, .075)), .006, dens=.5)
    decal(b, "label:pellin:3:yellow", (-.28, -(D_ / 2 - .007), .31), -Y, Z, .26, .15, .02, worn=.6)
    decal(b, "num:5/5:pale", (.32, -(D_ / 2 - .007), .30), -Y, Z, .22, .11, .02, worn=.7)
    p = Part("Pump", at=(-.30, .02, .115), rot=(0, 0, 12))             # a pump and its motor
    p.box((.46, .22, .02), (0, 0, .010), iron, .004)
    p.lathe([(0, -.17), (.060, -.17), (.088, -.160), (.090, -.150), (.090, .045), (.082, .055), (.082, .070), (.105, .072), (.105, .090), (0, .090)], iron, T(-.03, 0, .125) @ R(90, "Y"), 48)
    for k in range(20):
        t = TAU * k / 20
        p.box((.17, .006, .016), T(-.085, 0, .125) @ Matrix.Rotation(t, 4, "X") @ T(0, 0, .095), iron, .0015, 1)
    p.lathe([(.05, 0), (.105, 0), (.110, .005), (.110, .016), (.105, .020), (.085, .024), (.080, .030), (.080, .062), (.070, .078), (.045, .082), (.042, .086), (.042, .115), (.058, .117), (.060, .121), (.060, .132), (.036, .134), (.036, .05), (.0, .05)], al, T(.062, 0, .125) @ R(90, "Y"), 56)
    for k in range(8):
        t = TAU * k / 8
        p.bolt(T(.082, 0, .125) @ Vector((0, .096 * math.cos(t), .096 * math.sin(t))), X, .0075, s)
    p.cyl((.115, 0, .20), (.115, 0, .262), .036, al, hole=.026)
    p.cyl((.115, 0, .250), (.115, 0, .264), .056, al, hole=.026)
    for k in range(6):
        p.bolt((.115 + .046 * math.cos(TAU * k / 6), .046 * math.sin(TAU * k / 6), .264), Z, .006, s)
    p.box((.08, .09, .05), (-.10, 0, .225), teal, .008)
    p.tube(curve([(-.10, -.03, .25), (-.12, -.07, .262), (-.16, -.10, .22), (-.17, -.11, .10), (-.15, -.12, .03)], 5), .007, rubber(), 10)
    rag(p, (.115, 0, .222), .040, (.55, .10, .05), 1)
    v = Part("Valves", at=(.16, -.17, .115), rot=(0, 0, -20))
    for k, (x, sc) in enumerate(((0, 1.0), (.25, .78))):
        m = T(x, k * .05, .062 * sc) @ Matrix.Scale(sc, 4)
        col = (br, al)[k]
        v.cyl(m @ Vector((-.10, 0, 0)), m @ Vector((.10, 0, 0)), .036 * sc, col, hole=.026 * sc)
        for sx in (1, -1):
            v.cyl(m @ Vector((sx * .10, 0, 0)), m @ Vector((sx * .082, 0, 0)), .060 * sc, col, hole=.026 * sc)
            for q in range(6):
                v.bolt(m @ Vector((sx * .082, .049 * math.cos(TAU * q / 6), .049 * math.sin(TAU * q / 6))), (-sx, 0, 0), .006 * sc, s)
        v.lathe([(.050, -.030), (.052, 0), (.046, .034), (.030, .052), (.030, .074), (.038, .076), (.038, .090), (.014, .094), (.010, .100), (.010, .150), (0, .150)], col, m, 36)
        v.tube([m @ Vector((.058 * math.cos(t), .058 * math.sin(t), .140)) for t in [TAU * i / 48 for i in range(48)]], .0075 * sc, coral, 10, closed=True)
        for q in range(4):
            v.tube([m @ Vector((0, 0, .140)), m @ Vector((.058 * math.cos(TAU * q / 4), .058 * math.sin(TAU * q / 4), .140))], .0055 * sc, coral, 8)
    rag(v, (.045, 0, .062), .038, (.60, .36, .06), 2, X)
    rag(v, (.25, .05, .118), .027, (.05, .10, .30), 5)
    c = Part("Coils", at=(.28, .20, .115), rot=(0, 0, 6))
    c.box((.50, .20, .014), (0, 0, .007), s, .002)
    for k, x in enumerate((-.16, 0, .16)):
        c.lathe([(.030, 0), (.078, 0), (.080, .002), (.080, .008), (.078, .010), (.040, .010), (.040, .150), (.078, .150), (.080, .152), (.080, .158), (.078, .160), (.030, .160), (.030, 0)], mat("plastic", (.10, .055, .025), rough=.4), T(x, 0, .014), 48)
        c.lathe([(.040, .0101)] + [(.064 + (.0035 if i % 2 else 0), .0125 + .135 * i / 40) for i in range(41)] + [(.040, .1499)], copper, T(x, 0, .014), 48, cap=False)
        c.cyl((x, 0, .01), (x, 0, .195), .022, iron)
        c.tube(curve([(x + .060, 0, .155), (x + .07, .01, .195), (x + .05, .03, .215), (x + .03, .06, .20)], 5), .004, rubber((.4, .05, .03)), 8)
    c.box((.44, .05, .012), (0, 0, .192), iron, .003)
    rag(c, (.16, 0, .10), .070, (.06, .30, .28), 7)
    for size, at in (((W, D_, .10), (0, 0, .05)), ((W, .03, .42), (0, -(D_ / 2 - .015), .31)), ((W, .03, .42), (0, D_ / 2 - .015, .31)), ((.03, D_, .42), (W / 2 - .015, 0, .31)), ((.03, D_, .42), (-(W / 2 - .015), 0, .31)), ((.52, .30, .28), (-.28, .02, .25)), ((.5, .2, .25), (.27, .2, .23)), ((.45, .2, .2), (.27, -.16, .2))):
        collide(size, at)
    mark("Interact_01", (0, -D_ / 2, .5), (0, 1, 0))


def fever_medicine():
    a = Asset("fever_medicine", OUT, 2048, .05, .04, 7)
    white, foam_ = mat("plastic", (.74, .75, .75), rough=.34), mat("foam", (.55, .56, .57))
    W, D_, H = .168, .092, .034
    b = Part("Body")
    b.slab(rounded(W, D_, .007), [rounded(W - .005, D_ - .005, .005)], .020, white, .0175)
    xs, ys = [-.066 + .0264 * i for i in range(6)], (-.021, .021)
    b.slab(rounded(W - .0054, D_ - .0054, .005), [super_(.0172, .0370, 5, 28) and [(x + p, y + q) for p, q in super_(.0172, .0370, 5, 28)] for x in xs for y in ys], .0145, foam_, .0115, at=(0, 0, .0025))
    cap, med = mat("metal", (.72, .70, .66), rough=.22), mat("glaze", (.62, .42, .10), rough=.08)
    for i, x in enumerate(xs):
        for y in ys:                                                   # vials lying in their beds
            m = T(x, y - .0165, .0135) @ R(-90, "X")
            b.lathe([(0, .0012), (.0058, .0012), (.0064, .002), (.0064, .0185), (0, .0185)], med, m, 20, dens=1)
            b.lathe([(0, 0), (.0066, 0), (.0074, .0008), (.0074, .0225), (.0066, .0245), (.0044, .0262), (.0044, .0280)], mat("glass", (.9, .95, .97), alpha=.20), m, 24, cap=False)
            b.lathe([(.0056, .0272), (.0060, .0276), (.0060, .0328), (.0056, .0333), (0, .0333)], cap, m, 24)
            b.lathe([(.0036, .0333), (.0036, .0340), (0, .0340)], mat("plastic", (.55, .05, .05)), m, 16)
    l = Part("Lid", at=(0, D_ / 2, .0205))
    l.slab(rounded(W, D_, .007), [rounded(W - .005, D_ - .005, .005)], H - .0205, white, .0095, at=T(0, -D_ / 2, H - .0205) @ R(180, "X"))
    l.box((W - .012, D_ - .012, .002), (0, -D_ / 2, .0026 + .001), foam_, 0)
    l.box((.030, .003, .010), (0, -D_ - .0008, -.001), mat("metal", GOLD, rough=.22), .0008)
    for x in (-.05, .05):
        b.cyl((x - .01, D_ / 2 + .0013, .0203), (x + .01, D_ / 2 + .0013, .0203), .0018, cap, seg=14)
    zt = H - .0205
    decal(l, "seal:ombrey:5:ink:30", (-.055, -D_ / 2, zt), Z, Y, .044, .044, .004, foil=(.80, .55, .20), rough=.22, raise_mm=.12)
    decal(l, "script:ombrey:31", (.026, -D_ / 2 + .026, zt), Z, Y, .092, .0075, .004)
    decal(l, "script:ombrey:32", (.018, -D_ / 2 + .013, zt), Z, Y, .076, .0045, .004)
    decal(l, "num:12:ink", (.063, -D_ / 2 - .0005, zt), Z, Y, .018, .012, .004)
    decal(l, "warmth", (.026, -D_ / 2 - .024, zt), Z, Y, .092, .012, .004, rough=.25, raise_mm=.05)
    clip("Open", l, "rotation_euler", [(0, (0, 0, 0)), (.7, (-112, 0, 0))])
    hull_all()
    grip("Grip_Main", (W / 2 - .02, 0, .017), X, Y)


def field_coil():
    a = Asset("field_coil", OUT, 4096, .6, .45, 2, 1)
    iron = mat("cast", (.045, .042, .040), hammer=.028, dent=.5, rough=.55, rust=.08)
    wind, s, br = mat("metal", (.060, .050, .052), rough=.36, brush="x", tint=(.03, .02, .02)), steel(rough=.33), mat("metal", BRASS, rough=.30, tarnish=.4)
    ox = mat("paint", C["brannoc"]["second"], rough=.5, chip=2.6)
    b = Part("Body")
    for y in (-.30, .30):                                              # sledge on the standard footprint
        b.box((1.16, .10, .075), (0, y, .0575), ox, .008)
    for x in (-.50, 0, .50):
        b.box((.10, .66, .050), (x, 0, .118), iron, .006)
    for x in (-.55, .55):
        for y in (-.35, .35):
            b.box((.085, .085, .020), (x, y, .010), iron, .004)
    for sx in (1, -1):                                                 # two A-frames hold the ring's collar
        for sy in (1, -1):
            b.box((.07, .07, .62), T(sx * .50, sy * .205, .42) @ R(sy * 17, "X"), iron, .008)
            for z in (.16, .22):
                b.bolt((sx * .537, sy * .285 - sy * (z - .16) * .3, z), (sx, 0, 0), .014, s)
        b.box((.09, .26, .12), (sx * .50, 0, .735), iron, .012)
        for dy in (-.08, .08):
            b.bolt((sx * .546, dy, .735), (sx, 0, 0), .018, s)
    RING, cx = .385, .735
    m0 = T(0, 0, cx) @ R(90, "X")                                      # the ring stands upright and faces front
    b.tube([m0 @ Vector((RING * math.cos(t), RING * math.sin(t), 0)) for t in [TAU * k / 96 for k in range(96)]], .060, iron, 20, closed=True)
    for k in range(14):
        t = TAU * (k + .5) / 14
        if min(abs(t), abs(t - math.pi), abs(t - TAU)) < .12:
            continue
        m = m0 @ Matrix.Rotation(t, 4, "Z") @ T(RING, 0, 0) @ R(-90, "X")
        q = .104
        prof = [(.062, -.056)] + [(q + (.0045 if i % 2 else 0) - .018 * (abs(i - 12) / 12) ** 4, -.052 + .104 * i / 24) for i in range(25)] + [(.062, .056)]
        b.lathe(prof, wind, m, 36, cap=False)
        for z in (-.060, .060):
            b.lathe([(.060, z - .005), (.106, z - .005), (.109, z - .002), (.109, z + .002), (.106, z + .005), (.060, z + .005)], br if k % 7 == 3 else iron, m, 36, cap=False)
        o = m0 @ Matrix.Rotation(t + TAU / 28, 4, "Z")
        if min(abs(t + TAU / 28 - math.pi), abs(t + TAU / 28 - TAU)) > .1:
            b.tube([o @ Vector((RING - .10 + .02 * abs(i), .05 * i, .065 - .01 * i * i)) for i in (-2, -1, 0, 1, 2)], .009, mat("metal", (.62, .26, .12), rough=.3, tint=(.08, .12, .08), tarnish=.4), 10)
    for k in range(3):                                                 # the clamp in the middle
        m = m0 @ R(90 + 120 * k, "Z")
        b.box((.215, .050, .040), m @ T(.215, 0, 0), iron, .008)
        b.box((.060, .070, .070), m @ T(.125, 0, 0), ox, .008)
        b.box((.060, .034, .026), m @ T(.072, 0, 0), s, .006)
        for dy in (-.022, .022):
            b.bolt(m @ Vector((.125, dy, .035)), m.to_3x3() @ Z, .009, s)
    b.lathe([(.108, -.020), (.122, -.020), (.125, -.016), (.125, .016), (.122, .020), (.108, .020), (.105, .016), (.105, -.016), (.108, -.020)], br, m0, 64)
    c = Part("Crystal", at=(0, 0, cx))
    c.lathe([(0, -.060), (.016, -.046), (.021, -.01), (.019, .03), (.009, .054), (0, .062)], mat("glaze", (.055, .035, .10), rough=.07), T(0, 0, 0) @ R(8, "Y"), 6)
    c.lathe([(0, -.046), (.006, -.03), (.006, .03), (0, .044)], mat("light", (.62, .48, 1.0), glow=3), R(8, "Y") @ T(.0, -.0195, 0), 6)
    for x in (-.5, .5):                                                # eyes to lift it by
        b.tube([(x + .040 * math.cos(t), 0, .842 + .040 * math.sin(t)) for t in [TAU * k / 32 for k in range(32)]], .011, s, 12, closed=True)
    b.box((.17, .006, .085), (0, -.358, .0575), br, .002)
    decal(b, "script:brannoc:5", (0, -.361, .070), -Y, Z, .13, .030, .01, press_only=True, raise_mm=-.8)
    decal(b, "num:61-4:ink", (0, -.361, .037), -Y, Z, .08, .020, .01, press_only=True, raise_mm=-.6)
    decal(b, "sign:fragile:pale", (-.36, -.35, .0575), -Y, Z, .055, .055, .01)
    collide((1.16, .72, .14), (0, 0, .07))
    collide((.98, .24, .98), (0, 0, .735))
    for s_ in (1, -1):
        collide((.1, .55, .70), (s_ * .50, 0, .45))
    mark("Interact_01", (0, -.36, .75), Y)


def fireproof_cloth():
    a = Asset("fireproof_cloth", OUT, 2048, .35, .2, 11)
    c = mat("cloth", (.62, .58, .48), thread=1.1, shine=.75, fuzz=.5, second=(.52, .50, .44))
    cord = mat("cloth", (.028, .034, .125), thread=.6, fuzz=.8)
    b = Part("Body", sharp=60)
    L, turns, t0 = .46, 4.6, .0125
    N = 150

    def at(u, v):
        th = u * turns * TAU
        r = .012 + t0 * th / TAU + .0012 * math.sin(3 * th + 4 * v)
        sink = 1 - .07 * math.exp(-((v - .24) / .035) ** 2) * (r / .07) - .07 * math.exp(-((v - .76) / .035) ** 2) * (r / .07)
        r *= sink
        y, z = r * math.cos(th - 1.1), r * math.sin(th - 1.1) * .95
        return ((v - .5) * L + .003 * math.sin(2 * th + 1) + .004 * math.sin(.7 * th), y, max(z, -.0655 + .0003 * th / TAU) + .070)
    b.sheet(at, N, 26, c, .0085)
    for v in (.24, .76):
        for d in (-.006, .006):
            x = (v - .5) * L + d
            b.tube([(x + .001 * math.sin(5 * t), .0705 * math.cos(t), max(.0675 * math.sin(t), -.066) + .070) for t in [TAU * k / 48 for k in range(48)]], .0042, cord, 8, closed=True)
        x = (v - .5) * L
        b.box((.022, .018, .014), (x, -.020, .1375), cord, .006, 3)
        for s in (1, -1):
            b.tube(curve([(x, -.020, .138), (x + s * .020, -.030, .142), (x + s * .030, -.052, .130), (x + s * .022, -.030, .1385)], 6), .0036, cord, 8)
            b.tube(curve([(x, -.022, .137), (x + s * .012, -.050, .128), (x + s * .018, -.072, .102), (x + s * .012, -.080, .070)], 6), .0036, cord, 8)
    hull_all()
    grip("Grip_Main", (0, 0, .07), -Z, X)
    decal(b, "mend:4:gold:1", (.02, -.03, .125), (0, -.6, 1), X, .10, .12, .03, foil=GOLD, raise_mm=.3, worn=.1)


def forged_papers():
    a = Asset("forged_papers", OUT, 2048, .4, .25, 12)
    lea = mat("leather", (.035, .024, .034), rough=.5)
    b = Part("Body", sharp=50)
    W, H = .215, .145                                                  # opened flat: pockets left, photograph and stamps right
    bow = lambda x: .0035 * math.exp(-(x / .006) ** 2)                 # noqa: E731
    b.sheet(lambda u, v: ((u - .5) * W, (v - .5) * H, .0014 + bow((u - .5) * W)), 36, 14, lea, .0016)
    for s in (1, -1):
        b.sheet(lambda u, v: (s * .058 + (u - .5) * .092, -.020 + (v - .5) * .096, .0060 + .0006 * math.sin(u * math.pi)), 10, 8, lea, .0011)
    card = lambda c: mat("plastic", c, rough=.35, grain=.2)            # noqa: E731
    for k, (col, dy, tilt) in enumerate((((.34, .37, .36), .030, 3), ((.55, .50, .38), .018, -2), ((.10, .20, .32), .008, 1))):
        m = T(-.058, dy, .0026 + k * .0010) @ R(tilt, "Z")
        b.prism(rounded(.084, .100, .005), .0008, card(col), m, .0002, 1)
        decal(b, f"label:{('stelk', 'ombrey', 'human')[k]}:{k + 20}:{('grey', 'pale', 'blue')[k]}:{('ink', 'brown', 'white')[k]}", m @ Vector((0, .034, .0008)), Z, m.to_3x3() @ Y, .078, .028, .0012, worn=.2) if k == 2 else decal(b, f"script:{('stelk', 'ombrey')[k]}:{k}", m @ Vector((0, .044, .0008)), Z, m.to_3x3() @ Y, .07, .005, .0009, worn=.2)
    m = T(.058, .010, .0028)
    b.prism(rounded(.086, .120, .002), .0006, mat("paper", (.56, .55, .46), age=.5, wear=.6), m, .0002, 1)
    b.prism(rounded(.032, .040, .001), .0005, mat("paper", (.50, .48, .42), age=.4, rough=.35), T(.036, .046, .0034) @ R(-2, "Z"), .0001, 1)
    decal(b, "portrait", (.036, .046, .0039), Z, Y, .0285, .036, .0008, worn=.5, rough=.35)
    decal(b, "page:stelk:4:ink:5:.02", (.078, .050, .0034), Z, Y, .038, .030, .0010, worn=.2)
    decal(b, "seal:stelk:7:stamp", (.055, .030, .0036), Z, (.2, 1, 0), .030, .030, .0016, worn=.5, ink=.9)
    decal(b, "num:4471 903:ink", (.080, .0345, .0034), Z, Y, .034, .006, .0010, worn=.2)
    hull_all()
    grip("Grip_Main", (.09, -.03, .003), X, Y)


def glassware():
    a = Asset("glassware", OUT, 2048, .1, .12, 13)
    glass = mat("glaze", (.66, .24, .022), rough=.04, veins=(.93, .78, .50), size=.05, chip=0, dirt=0, wear=0, see=.68)
    b = Part("Body", sharp=60)
    b.lathe([(0, 0), (.050, 0), (.054, .003), (.054, .012), (.050, .018), (.036, .022), (.030, .027), (.0, .027)], mat("wood", (.20, .115, .060), axis="x", ring=3), seg=64)
    b.lathe([(.022, .026), (.026, .027), (.027, .031), (.023, .034), (.016, .034)], mat("metal", BRASS, rough=.3), seg=48, cap=False)
    g = Part("Glass", sharp=70)
    tubes = []                                                         # it forks, and each arm forks again, never evenly

    def arm(p, way, r, L, n, rng):
        bend = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), .25)) * .16
        mid = p + way * L * .5 + bend * L * .5
        q = mid + (way + bend * 1.6).normalized() * L * .5
        tubes.append(([tuple(p), tuple(mid), tuple(q)], r, r * .84, n == 0))
        if n:
            d = (q - mid).normalized()
            side = d.cross(Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), .2))).normalized()
            arm(q, (d + side * rng.uniform(.28, .42)).normalized(), r * .84, L * rng.uniform(.72, .95), n - 1, rng)
            arm(q, (d - side * rng.uniform(.55, .80)).normalized(), r * .72, L * rng.uniform(.55, .80), n - 1 if rng.random() < .75 else 0, rng)
    arm(Vector((0, 0, .030)), Vector((.05, .02, 1)).normalized(), .0098, .088, 3, random.Random(12))
    segs, ends = [], []
    for path, r0, r1, tip in tubes:
        p = [np.array(q) for q in curve(path, 7)]
        for k in range(len(p) - 1):
            a_, b_ = (r0 + (r1 - r0) * t / (len(p) - 1) for t in (k, k + 1))
            segs.append((p[k], p[k + 1], a_, b_))
        if not tip:
            continue
        d = (p[-1] - p[-2]) / np.linalg.norm(p[-1] - p[-2])
        segs.append((p[-1], p[-1] + d * .012, r1, r1 * 1.75))            # each ends in an open mouth
        ends.append((p[-1] + d * .014, p[-1] + d * .030, r1 * .78, r1 * 2.6, p[-1] - d * .003, d))

    def f(P):
        d = np.full(len(P), 9.0)
        for a_, b_, r, r2 in segs:
            d = smin(d, capsule(P, a_, b_, r, r2), .0045)
        for a_, b_, r, r2, low, way in ends:
            d = np.maximum(d, np.where(np.linalg.norm(P - a_, axis=1) < r2 * 1.6, (P - a_) @ way, -9))
            d = np.maximum(d, -capsule(P, a_, b_, r * 1.35, r2))
            d = np.maximum(d, -capsule(P, low, a_, r * .8, r * 1.3))
        return d + .0002 * noise.fbm(P / .016, 1, 2, 4)
    V = np.array([q for s in segs for q in s[:2]])
    g.solid(f, np.minimum(V.min(0) - .03, (0, 0, .020)), V.max(0) + .03, .0015, glass, keep=.45)
    hull_all()
    grip("Grip_Main", (0, 0, .06), -Y, Z)


def join_rims(p, vs, nu, nv):
    """Two sheets of the same grid, one above the other, become one closed skin. Open, a program can't tell its inside from its outside."""
    half = len(vs) // 2
    rim = [i * (nv + 1) + j for i in range(nu + 1) for j in range(nv + 1) if i in (0, nu) or j in (0, nv)]
    bmesh.ops.weld_verts(p.bm, targetmap={vs[half + k]: vs[k] for k in rim})


def sack(p, size, m, mat_, seed=1, ears=True):
    """A filled sack lying on its side: full in the middle, flat where it is sewn shut."""
    L, W, H = size

    def face(s):
        def f(u, v):
            x, y = (u - .5) * 2, (v - .5) * 2
            e = max(0, 1 - abs(x) ** 7) ** .36 * max(0, 1 - abs(y) ** 4.6) ** .36
            n = float(noise.fbm(np.array([[x * 1.6, y * 1.3, s * .5]]), 1.5, 3, seed)[0])
            fold = math.sin(y * 9 + 2 * n + seed) * .010 * abs(x) ** 3 + math.sin(x * 7 + seed) * .004 * abs(y) ** 3
            return (x * L / 2 * (1 - .035 * (1 - abs(x)) + .02 * n * (abs(x) > .9)), y * W / 2 * (1 - .05 * abs(x) ** 4), (s * H / 2 * e * (1 + .16 * n) * (1 if s > 0 else .82) + fold * e - .016 * max(abs(x), abs(y)) ** 4))
        return f
    nu, nv, both = 34, 24, []
    for s in (1, -1):
        f = face(s)
        V = [f(i / nu, j / nv) for i in range(nu + 1) for j in range(nv + 1)]
        F = [(i * (nv + 1) + j, (i + 1) * (nv + 1) + j, (i + 1) * (nv + 1) + j + 1, i * (nv + 1) + j + 1)[::s] for i in range(nu) for j in range(nv)]
        both += p.faces(V, F, mat_, m)
    join_rims(p, both, nu, nv)
    for s in (1, -1):                                                  # the sewn ends
        p.sheet(lambda u, v: (s * (L / 2 - .004 + .030 * v), (u - .5) * W * .90 * (1 - .04 * v), .004 * math.sin(u * 17 + seed) * v - .016), 20, 3, mat_, .004, m)


def grain():
    a = Asset("grain", OUT, 4096, .3, .3, 14)
    amber = [.72, .33, .03]
    jute = mat("cloth", (.47, .37, .22), thread=1.7, fuzz=.8, pattern=[[-.050, -.026, amber], [.026, .050, amber]], across="y")
    b = Part("Body", sharp=70)
    sz = (.60, .38, .135)
    for k, (x, y, z, t) in enumerate(((0, -.005, .066, 1), (.01, .004, .178, -3), (-.012, -.002, .290, 2))):
        s = Part(f"Sack_{k + 1:02d}", at=(x, y, z + .010), rot=(0, 0, t), sharp=70)
        sack(s, sz, Matrix(), jute, k + 3)
        decal(s, "seal:marowen:3:brown", (.13, .10, .066), Z, Y, .13, .13, .06, worn=.3, only=["cloth"])
        decal(s, "num:25:brown", (-.17, .10, .066), Z, Y, .12, .06, .06, worn=.3)
    rope = mat("cloth", (.26, .20, .13), thread=.8, fuzz=1)
    for i in range(9):                                                 # the net it stands on, its corners gathered at the top
        x = -.32 + .08 * i
        b.tube([(x, -.21 + .42 * j / 12, .0045 + .003 * math.sin(i + j)) for j in range(13)], .0042, rope, 6, dens=.6)
    for i in range(6):
        y = -.20 + .08 * i
        b.tube([(-.33 + .66 * j / 16, y, .0062 + .003 * math.cos(i + j)) for j in range(17)], .0042, rope, 6, dens=.6)
    b.tube([(.33 * math.copysign(min(1, abs(1.35 * math.cos(t))), math.cos(t)), .215 * math.copysign(min(1, abs(1.35 * math.sin(t))), math.sin(t)), .008) for t in [TAU * k / 64 for k in range(64)]], .0075, rope, 8, closed=True, dens=.6)
    hull_all()
    mark("Interact_01", (0, -.22, .2), Y)
    mark("Stack_01", (0, 0, .36))


def heat_pack():
    a = Asset("heat_pack", OUT, 1024, .35, .15, 15)
    c, seam = mat("cloth", (.56, .58, .59), thread=.55, fuzz=.3), mat("cloth", (.16, .18, .20), thread=.5)
    b = Part("Body", sharp=70)
    W, D_, H = .135, .098, .030
    fn = lambda s: (lambda u, v: ((u - .5) * W, (v - .5) * D_, .0155 + s * (.0012 + H / 2 * (1 if s > 0 else .8) * max(0, 1 - abs(2 * u - 1) ** 3.5) ** .5 * max(0, 1 - abs(2 * v - 1) ** 3.5) ** .5 * (1 + .10 * math.sin(7 * u + 3 * v) * math.sin(6 * v)))))     # noqa: E731
    both = []
    for s in (1, -1):
        f, n, k = fn(s), 30, 24
        both += b.faces([f(i / n, j / k) for i in range(n + 1) for j in range(k + 1)], [(i * (k + 1) + j, (i + 1) * (k + 1) + j, (i + 1) * (k + 1) + j + 1, i * (k + 1) + j + 1)[::s] for i in range(n) for j in range(k)], c)
    join_rims(b, both, n, k)
    b.prism(super_(W + .010, D_ + .010, 9, 64), .0024, seam, T(0, 0, .0143), .0008)
    b.tube(curve([(W / 2 + .002, .034, .0155), (W / 2 + .020, .036, .017), (W / 2 + .020, .020, .017), (W / 2 + .002, .022, .0155)], 6), .0016, mat("cloth", (.60, .07, .045), thread=.4), 8)
    g = Part("Glow")
    f = fn(1)
    zz = [(-.050 + .100 * i / 5, .016 * (1 if i % 2 else -1)) for i in range(6)]
    path = [Vector(zz[i]).lerp(Vector(zz[i + 1]), t / 8) for i in range(5) for t in range(8)] + [Vector(zz[-1])]
    up = [Vector(f(q.x / W + .5, q.y / D_ + .5)) + Vector((0, 0, .0004)) for q in path]
    g.tube(up, .0032, mat("light", (.95, .16, .10), glow=1.6, label="Glow_Warm"), 8, flat=.4)
    hull_all(parts=[b])
    decal(b, "num:10:grey", (.045, -.030, .02), Z, Y, .018, .011, .02, worn=.1)
    grip("Grip_Main", (0, 0, .0155), -Y, X)


def hull_plate():
    a = Asset("hull_plate", OUT, 4096, .8, .5, 16)
    soot = [[.45, .30, .0, .75, 1.0], [-.5, -.35, 0, .5, .7]]
    pearl = mat("paint", (.40, .42, .42), rough=.46, flake=.2, chip=4, soot=soot, rust=.06)
    inner, torn = mat("paint", (.11, .16, .13), rough=.6, chip=2, soot=soot), mat("metal", (.30, .29, .28), rough=.44, heat=.6, soot=soot)
    b = Part("Body", sharp=40)
    L, W, R_ = 1.75, 1.15, 2.6
    nu, nv = 110, 72

    def outline(u, v):
        """The left and upper sides were torn off; the others were cut with a torch along the frame."""
        n1 = float(noise.fbm(np.array([[v * 5, 1.5, .3]]), 1, 4, 3)[0])
        n2 = float(noise.fbm(np.array([[u * 7, 4.5, .9]]), 1, 4, 5)[0])
        x = -L / 2 + .16 * max(0, .5 + n1) + (L - .16 * max(0, .5 + n1)) * u
        y = -W / 2 + (W - .15 * max(0, .5 + n2) * min(1, 3 * (1 - u) + .3)) * v
        return x, y
    lift = lambda x, y: R_ - math.sqrt(R_ * R_ - y * y)                # noqa: E731

    def top(u, v):
        x, y = outline(u, v)
        d = min(x + L / 2, 9)
        bend = .05 * math.exp(-d / .14) * math.sin(5 * y + 1) + .03 * math.exp(-(1 - v) * 9) * math.sin(6 * x)
        return Vector((x, y, .20 - lift(x, y) + bend))
    P = [[top(i / nu, j / nv) for j in range(nv + 1)] for i in range(nu + 1)]
    V = [p for r in P for p in r] + [p - Vector((0, 0, .026)) for r in P for p in r]
    N, I = len(V) // 2, lambda i, j: i * (nv + 1) + j
    F, m = [], []
    for i in range(nu):
        for j in range(nv):
            F += [(I(i, j), I(i + 1, j), I(i + 1, j + 1), I(i, j + 1)), (N + I(i, j + 1), N + I(i + 1, j + 1), N + I(i + 1, j), N + I(i, j))]
            m += [pearl, inner]
    for i in range(nu):
        F += [(I(i, 0), N + I(i, 0), N + I(i + 1, 0), I(i + 1, 0)), (I(i + 1, nv), N + I(i + 1, nv), N + I(i, nv), I(i, nv))]
        m += [torn, torn]
    for j in range(nv):
        F += [(I(0, j + 1), N + I(0, j + 1), N + I(0, j), I(0, j)), (I(nu, j), N + I(nu, j), N + I(nu, j + 1), I(nu, j + 1))]
        m += [torn, torn]
    b.faces(V, F, m)
    on = lambda x, y, up=0.0: Vector((x, y, .20 - lift(x, y) + up))    # noqa: E731
    s = steel(rough=.42, heat=.5, tarnish=.5)
    for k in range(13):                                                # a row of bolts, cut off at different heights
        x = -.60 + k * .112
        for y in (-W / 2 + .060,):
            h = (.004, .011, .007, .016)[k % 4]
            b.cyl(on(x, y, -.03), on(x, y, h), .0105, s, seg=18)
            b.lathe([(.021, 0), (.021, .003), (.0105, .0032)], pearl, T(*on(x, y, 0)), 24, cap=False)
    for x in (-.35, .30):                                              # frames still welded to the inside
        pts = [(x, y, .20 - lift(x, y) - .026) for y in np.linspace(-W / 2 + .03, W / 2 - .18, 14)]
        for dx, dz, w, h in ((0, -.045, .010, .09), (0, -.090, .07, .010)):
            b.loft([[(p[0] + dx + sx * w / 2, p[1], p[2] + dz + sz * h / 2) for sx, sz in ((1, 1), (-1, 1), (-1, -1), (1, -1))] for p in pts], inner)
    for y in (-.2, .12):
        b.tube([(x, y, .20 - lift(x, y) - .05) for x in np.linspace(-.72, .78, 10)], .011, torn, 10)
    for y in (-.35,):                                                  # panel seam
        pass
    decal(b, "glyph1:human:4:second", (L / 2 - .08, .02, .20), Z, X, .62, .62, .08, worn=.85, ink=.95)
    decal(b, "script:human:61:second", (.10, -.36, .19), Z, Y, .55, .050, .06, worn=.8)
    decal(b, "band:second:human", (0, -.44, .18), Z, Y, 1.7, .025, .08, worn=.8)
    for y in np.linspace(-W / 2, W / 2, 6)[:-1]:
        yy = y + W / 10
        hull([(x, yy + dy, .20 - lift(x, yy + dy) + dz) for x in (-L / 2 + .06, L / 2) for dy in (-W / 10, W / 10) for dz in (.0, -.035)])
    grip("Grip_Main", on(L / 2 - .01, -.3, -.013), -Z, Y)
    grip("Grip_Off", on(L / 2 - .01, .3, -.013), -Z, Y)


def listening_device():
    a = Asset("listening_device", OUT, 1024, .1, .1, 17)
    velvet, case = mat("cloth", (.055, .008, .042), thread=.3, fuzz=1, shine=.35), mat("plastic", (.020, .015, .026), rough=.30)
    blk, sil = mat("plastic", (.012, .012, .013), rough=.62, grain=.4), mat("metal", (.50, .50, .53), rough=.24)
    b = Part("Body")
    W, D_ = .098, .068
    spots = [(x, y) for y in (-.0145, .0145) for x in (-.029, 0, .029)]
    b.slab(rounded(W, D_, .007), [rounded(W - .006, D_ - .006, .005)], .0135, case, .0115)
    b.slab(rounded(W - .0062, D_ - .0062, .005), [[(x + .0092 * math.cos(TAU * k / 36), y + .0092 * math.sin(TAU * k / 36)) for k in range(36)] for x, y in spots], .0085, velvet, .0035, at=(0, 0, .0025))
    for i, (x, y) in enumerate(spots):
        if i == 4:
            continue                                                   # somebody already has this one
        b.lathe([(0, 0), (.0070, 0), (.0084, .0008), (.0088, .0020), (.0085, .0032), (.0072, .0040), (.0064, .0036), (.0055, .0034), (0, .0033)], blk, T(x, y, .0076), 40)
        for q in range(4):
            b.lathe([(.0009, 0), (.0009, .00012), (0, .00012)], mat("plastic", (.004, .004, .004), rough=.9), T(x + .0021 * math.cos(TAU * q / 4 + .78), y + .0021 * math.sin(TAU * q / 4 + .78), .01092), 12)
    l = Part("Lid", at=(0, D_ / 2, .0138))
    l.slab(rounded(W, D_, .007), [rounded(W - .006, D_ - .006, .005)], .0085, case, .0060, at=T(0, -D_ / 2, .0085) @ R(180, "X"))
    l.box((W - .008, D_ - .008, .0014), (0, -D_ / 2, .0054), velvet, .0004, 1)
    l.box((.014, .002, .005), (0, -D_ - .0004, 0), sil, .0005)
    for x in (-.03, .03):
        b.cyl((x - .007, D_ / 2 + .001, .0137), (x + .007, D_ / 2 + .001, .0137), .0013, sil, seg=12)
    clip("Open", l, "rotation_euler", [(0, (0, 0, 0)), (.6, (-105, 0, 0))])
    hull_all()
    grip("Grip_Main", (0, 0, .011), -Y, X)


def manuscript():
    a = Asset("manuscript", OUT, 2048, .35, .2, 18)
    moss, cop = mat("leather", (.060, .105, .040), rough=.55, wear=.7), mat("metal", (.45, .21, .11), rough=.32, tint=(.07, .14, .10), tarnish=.5)
    case, seal_, felt = mat("plastic", (.20, .20, .17), rough=.42), rubber((.03, .03, .03)), mat("cloth", (.46, .42, .32), thread=.5, fuzz=1)
    W, D_ = .285, .355
    t = Part("Body")
    t.slab(rounded(W, D_, .018), [rounded(W - .012, D_ - .012, .013)], .046, case, .040)
    t.slab(rounded(W - .0125, D_ - .0125, .013), [rounded(.208, .284, .004)], .030, felt, .022, at=(0, 0, .006))
    t.tube([(x, y, .0462) for x, y in rounded(W - .006, D_ - .006, .016, 8)], .0022, seal_, 8, closed=True)
    k = Part("Book", at=(0, 0, .0145), rot=(0, 0, .6), sharp=40)
    w, d, h = .198, .272, .058
    for z in (.0022, h - .0022):
        k.box((w, d, .0044), (.001, 0, z), moss, .0014)
    k.box((w - .012, d - .010, h - .0088), (-.003 + .002, 0, h / 2), mat("paper", (.60, .50, .33), leaves=.55, axis="z", age=.8), .001)
    k.sheet(lambda u, v: (-w / 2 + .0015 - .0095 * math.sin(math.pi * v), (u - .5) * d, .001 + (h - .002) * v), 24, 10, moss, .0032)
    for y in (-.085, -.028, .028, .085):                               # raised bands on the spine
        k.tube([(-w / 2 - .0005 - .0095 * math.sin(math.pi * v / 10), y, .002 + (h - .004) * v / 10) for v in range(11)], .0036, moss, 8)
    for sx, sy in ((1, 1), (1, -1)):
        k.prism([(0, 0), (.034, 0), (0, .034)], .0052, cop, T(w / 2 + .0015, sy * (d / 2 + .0005), h - .0047) @ R({1: 180, -1: 90}[sy], "Z"), .0008)
    for y in (-.06, .06):
        k.box((.060, .016, .0016), (w / 2 - .029, y, h + .0006), cop, .0005)
        k.cyl((w / 2 + .003, y - .009, h / 2), (w / 2 + .003, y + .009, h / 2), .003, cop, seg=14)
        k.box((.0016, .014, h * .5), (w / 2 + .0024, y, h * .76), cop, .0004)
    decal(k, "motif:1", (.0, .02, h), Z, Y, .075, .10, .004, foil=(.62, .36, .16), raise_mm=-.3, worn=.7)
    decal(k, "frame", (-.004, 0, h), Z, Y, .165, .250, .004, foil=(.62, .36, .16), raise_mm=-.2, worn=.75)
    decal(k, "page:lorune:5:brown:11:.01", (w / 2 - .0055, 0, h / 2), X, Z, .25, .046, .004, worn=.2)
    decal(k, "page:lorune:6:brown:11:.01", (0, -d / 2 + .005, h / 2), -Y, Z, .17, .046, .004, worn=.2)
    l = Part("Lid", at=(-W / 2, 0, .048))
    l.slab(rounded(W, D_, .018), [rounded(W - .050, D_ - .050, .012)], .034, case, None, False, at=(W / 2, 0, 0))
    l.prism(rounded(W - .046, D_ - .046, .012), .0035, mat("glass", (.85, .90, .88), alpha=.13), T(W / 2, 0, .0285), 0)
    for y in (-.09, .09):
        l.box((.007, .036, .030), (W + .002, y, -.002), cop, .002)
        t.cyl((-W / 2 - .002, y - .022, .047), (-W / 2 - .002, y + .022, .047), .0042, cop, seg=16)
    t.handle((W / 2, -.05, .022), (W / 2, .05, .022), .026, .0052, rubber(), cop, X)
    decal(t, "label:lorune:12:pale:brown", (-.02, -D_ / 2, .023), -Y, Z, .095, .032, .01)
    clip("Open", l, "rotation_euler", [(0, (0, 0, 0)), (.9, (0, -112, 0))])
    hull_all(parts=[t, l])
    grip("Grip_Main", (W / 2 + .026, 0, .022), X, Y)
    mark("Interact_01", (W / 2, 0, .047), (-1, 0, 0))


def medical_kit():
    a = Asset("medical_kit", OUT, 4096, .4, .2, 19)
    frost, red, slate, white = mat("plastic", C["hallin"]["hull"], rough=.40), mat("plastic", (.56, .060, .040), rough=.40), mat("plastic", (.085, .10, .115), rough=.5), mat("plastic", (.66, .69, .70), rough=.36)
    s, lit = steel(rough=.24), mat("light", (1.0, .97, .93), glow=2.2, label="Light_Medical")
    W, D_, H = .40, .285, .175
    b = Part("Body")
    b.slab(rounded(W, D_, .030, 7), [rounded(W - .008, D_ - .008, .026, 7)], .098, frost, .094)
    for z in (.022, .050, .078):
        for sy in (1, -1):
            b.box((W - .10, .006, .010), (0, sy * D_ / 2, z), slate, .003, 3)
    b.slab(rounded(W - .002, D_ - .002, .029, 7), [rounded(W - .016, D_ - .016, .022, 7)], .005, slate, None, False, at=(0, 0, .0955))
    b.box((W - .012, D_ - .012, .006), (0, 0, .007), slate, .002, dens=.6)
    for x in (-.11, .11):
        b.cyl((x - .03, D_ / 2 + .003, .099), (x + .03, D_ / 2 + .003, .099), .0062, slate, seg=18)
    l = Part("Lid", at=(0, D_ / 2 + .003, .099))
    o = T(0, -D_ / 2 - .003, 0)
    l.slab(rounded(W, D_, .030, 7), [rounded(W - .008, D_ - .008, .026, 7)], H - .101, frost, H - .106, at=o @ T(0, 0, H - .099) @ R(180, "X"))
    sign = o @ T(0, 0, H - .0995)                                      # the sign of medicine on every screen (ui/icons/systems/medical.svg): a frame around four short arms
    l.prism(rounded(.190, .190, .034, 8), .0022, slate, sign, .0008)
    l.slab(rounded(.170, .170, .027, 8), [rounded(.152, .152, .019, 8)], .0042, lit, .004, False, at=sign)
    w, q = .019, .047
    l.prism([(w, w), (w, q), (-w, q), (-w, w), (-q, w), (-q, -w), (-w, -w), (-w, -q), (w, -q), (w, -w), (q, -w), (q, w)], .0042, lit, sign, .0008)
    for x in (-.12, .12):                                              # latches
        l.box((.046, .010, .030), o @ T(x, -D_ / 2 - .004, .004), red, .003)
        l.box((.030, .004, .008), o @ T(x, -D_ / 2 - .010, -.004), s, .0015)
    l.handle(o @ Vector((-.065, -D_ / 2, .040)), o @ Vector((.065, -D_ / 2, .040)), .034, .0075, rubber(), slate, (0, -1, 0))
    l.box((W - .05, D_ - .05, .003), o @ T(0, 0, H - .108), white, .001, dens=1)
    for k in range(6):                                                 # instructions in pictures
        decal(l, f"steps:{k}", o @ Vector((-.11 + .11 * (k % 3), .055 - .11 * (k // 3), H - .1095)), -Z, Y, .092, .092, .004, worn=.05)
    trays = []
    for k in range(3):
        t = Part(f"Tray_{k + 1:02d}", at=(0, 0, .012 + k * .029))
        trays.append(t)
        tw, td = W - .034, D_ - .034
        t.slab(rounded(tw, td, .016, 5), [rounded(tw - .005, td - .005, .0135, 5)], .0265, white, .024)
        t.box((.003, td - .006, .019), (-.06, 0, .0125), white, .001)
        t.box((.003, td - .006, .019), (.08, 0, .0125), white, .001)
    t = trays[2]                                                       # on top: what is needed first
    for i in range(4):
        t.lathe([(.0, 0), (.007, 0), (.0085, .0015), (.0085, .060), (.006, .066), (.0035, .068), (.0035, .078), (0, .078)], [s, s, mat("glaze", (.10, .30, .42), rough=.1)] + [s] * 4, T(-.165 + i * .026, -.095, .0125) @ R(-90, "X"), 20)
        t.lathe([(0, 0), (.0062, 0), (.007, .001), (.007, .050), (.004, .054), (.0012, .056), (.0008, .082), (0, .082)], [white] * 4 + [s] * 3, T(-.165 + i * .026, .02, .0110) @ R(-90, "X"), 18)
    for i, y in enumerate((-.075, -.035, .005)):                       # bandages
        t.lathe([(.004, 0), (.018, 0), (.0185, .001), (.0185, .046), (.018, .047), (.004, .047)], mat("cloth", (.64, .62, .56), thread=.6, fuzz=.8), T(-.045 + .0 * i, y, .0185) @ R(90, "Y"), 30)
        t.lathe([(.004, 0), (.018, 0), (.0185, .001), (.0185, .046), (.018, .047), (.004, .047)], mat("cloth", (.64, .62, .56), thread=.6, fuzz=.8), T(.015, y + .0, .0185) @ R(90, "Y"), 30)
    for sx in (1, -1):                                                 # scissors
        t.tube([(.110 + sx * .018 + .013 * math.cos(v), -.070 + .017 * math.sin(v), .0075) for v in [TAU * i / 28 for i in range(28)]], .0032, slate, 8, closed=True)
        t.prism([(-.004, -.055), (.004, -.055), (.0045, 0), (.0005, .070), (-.0030, .060), (-.0045, 0)], .0022, s, T(.110, .002, .0060 + .0012 * sx) @ R(sx * 9, "Z"), .0005)
    t.cyl((.110, .002, .0045), (.110, .002, .0110), .0035, s, seg=14)
    for i in range(3):
        t.cyl((.145 + .012 * i, -.09, .0075), (.145 + .012 * i, .06, .0075), .0028 + .0006 * i, s, seg=12)
    t.box((.07, .045, .016), (-.12, .085, .013), mat("plastic", (.10, .32, .28), rough=.4), .003)
    t.box((.10, .035, .014), (.01, .085, .012), mat("plastic", (.56, .060, .040), rough=.4), .003)
    t.box((.07, .030, .012), (.13, .095, .011), mat("cloth", (.10, .25, .32), thread=.5), .004)
    for n, t in enumerate(trays[:2]):                                  # below: dressings, bottles, splints
        for i in range(3):
            t.box((.085, .070, .013), (-.116, -.075 + i * .076, .010), mat("cloth", (.64, .62, .56), thread=.6) if n else mat("plastic", (.45, .50, .52), rough=.35), .004)
        for i in range(5):
            t.lathe([(0, 0), (.012, 0), (.013, .001), (.013, .018), (.0, .018)], (mat("plastic", (.50, .30, .05)), mat("plastic", (.10, .25, .38)))[(i + n) % 2], T(-.035 + .0235 * i, -.085, .003), 22)
            t.box((.016, .120, .006), (-.035 + .0235 * i, .02, .007), s if n else white, .002)
        t.box((.085, .20, .012), (.132, 0, .010), mat("plastic", (.085, .10, .115), rough=.5), .004)
    clip("Open", l, "rotation_euler", [(0, (0, 0, 0)), (.7, (-118, 0, 0)), (1.8, (-118, 0, 0))])
    for k, t in enumerate(trays[1:]):                                  # the trays rise and step forward like a staircase
        z = .012 + (k + 1) * .029
        clip("Open", t, "location", [(0, (0, 0, z)), (.6, (0, 0, z)), (1.1, (0, 0, z + .050 * (k + 1))), (1.8, (0, -.145 * (k + 1), z + .050 * (k + 1)))])
    decal(b, "label:hallin:4:white:ink", (W / 2, 0, .05), X, Z, .12, .055, .01, worn=.3)
    hull_all(parts=[b, l])
    grip("Grip_Main", (0, -D_ / 2 - .034, .139), -Y, X)
    mark("Interact_01", (0, -D_ / 2, .10), Y)


def mended_cloth():
    a = Asset("mended_cloth", OUT, 2048, .4, .2, 20)
    ind, ter, lin_ = [.030, .036, .135], [.34, .095, .045], [.55, .46, .33]
    c = mat("cloth", tuple(ind), thread=1.15, fuzz=.7, across="x", second=(.045, .045, .13),
            pattern=[[-.20, -.085, ter], [-.078, -.072, lin_], [.02, .032, ter], [.044, .050, lin_], [.10, .135, ter], [.141, .146, lin_]])
    b = Part("Body", sharp=70)
    L, D_, n = .34, .25, 5
    t = .0098

    def at(u, v):                                                      # folded like a letter, five layers
        s = u * n
        k = min(int(s), n - 1)
        f = s - k
        y = (f - .5) * D_ * (1 if k % 2 == 0 else -1)
        z = .005 + k * t
        e = .045
        if f > 1 - e and k < n - 1:
            q = (f - 1 + e) / e / 2
            y, z = (D_ / 2 - .011 + .011 * math.sin(q * math.pi)) * (1 if k % 2 == 0 else -1), z + t * (1 - math.cos(q * math.pi)) / 2
        elif f < e and k > 0:
            q = .5 + f / e / 2
            y, z = (D_ / 2 - .011 + .011 * math.sin(q * math.pi)) * (-1 if k % 2 == 0 else 1), z - t * (1 + math.cos(q * math.pi)) / 2
        w = .0018 * k / n * math.sin(9 * v + k) + .0022 * math.sin(3 * v + 2 * y * 14 + k) * (k / n)
        return ((v - .5) * L + .003 * math.sin(k * 2.2), y * (1 - .012 * k), z + w * (.3 + k * .15))
    b.sheet(at, 150, 44, c, .0074)
    for v in range(44):                                                # fringe
        for s in (1, -1):
            for k in (2, 4):
                pass
    decal(b, "mend:7:gold:4", (0, 0, .049), Z, Y, L * .96, D_ * .94, .012, foil=(.80, .52, .16), raise_mm=.5, worn=.1, rough=.33)
    hull_all()
    grip("Grip_Main", (0, 0, .025), -Y, X)
