"""Builds the raw materials as cargo (refined, or cleaned and packed: <material>.glb) and as what breaks off a deposit (<material>_pieces.glb).

    python ../trade/make.py materials [copper copper_pieces ...]
"""
import os
import sys

ORES = "carbon copper deuterium field_crystal gold ice iron platinum quartz rare_earths sulfur titanium uranium".split()
ALL = ORES + [o + "_pieces" for o in ORES]
if "--list" in sys.argv:
    sys.exit(print(*ALL))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "trade"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import geology  # noqa: E402
import kit  # noqa: E402
from containers import Box, casting, frame  # noqa: E402
from deposits import chunk, crystal, gem, glow, leaves  # noqa: E402
from goods_a import BRASS, GOLD, STEEL, steel, rubber  # noqa: E402
from kit import *  # noqa: E402,F403

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = ""


def rock(ore, place="asteroid", seed=5, **more):
    return mat("rock", **{**dict(ore=ore, place=place, state="whole", form="piece", seed=seed, fresh=True), **more})


def top_mark(h, size="m"):
    mark("Stack_01", (0, 0, h))


def lid_box(W, D_, H, cut, m, lining, steel_, r=.008, t=.004):
    """A small metal box with a hinged lid, origin below its middle. Returns body, lid."""
    body = Part("Body")
    body.slab(rounded(W, D_, r, 5), [rounded(W - 2 * t, D_ - 2 * t, r * .7, 5)], cut, m, cut - t)
    l = Part("Lid", at=(0, D_ / 2, cut + .0008))
    l.slab(rounded(W, D_, r, 5), [rounded(W - 2 * t, D_ - 2 * t, r * .7, 5)], H - cut - .0008, m, H - cut - .0008 - t, at=T(0, -D_ / 2, H - cut - .0008) @ R(180, "X"))
    l.box((W - 2 * t - .001, D_ - 2 * t - .001, .006), (0, -D_ / 2, H - cut - t - .0038), lining, .002, 2)
    for x in (-W * .30, W * .30):
        body.cyl((x - W * .06, D_ / 2 + .0015, cut), (x + W * .06, D_ / 2 + .0015, cut), .0032, steel_)
        body.box((W * .07, .004, .020), (x, -D_ / 2 - .0016, cut - .013), steel_, .001, 2)
        l.box((W * .055, .004, .011), (x, -D_ - .0016, .0070), steel_, .001, 2)
    clip("Open", l, "rotation_euler", [(0, (0, 0, 0)), (1.0, (-108, 0, 0))])
    collide((W, D_, cut), (0, 0, cut / 2))
    collide((W, D_, H - cut), (0, -D_ / 2, (H - cut) / 2), l)
    mark("Interact_01", (0, -D_ / 2, cut), (0, -1, 0))
    return body, l


# ================================================================ as cargo
def carbon():
    b = Box("m")
    Asset("carbon", OUT, 4096, .5, .4, 3)
    fr, mesh = mat("paint", (.19, .20, .21), rough=.46, chip=2.4), steel(rough=.4)
    body = Part("Body")
    frame(body, b, fr)
    W, D_, H = b.W, b.D, b.H
    body.box((W - .07, D_ - .07, .012), (0, 0, .040), mesh, .002, 1)
    for s in (-1, 1):
        for k in range(1, 4):
            body.cyl((-W / 2 + .03, s * (D_ / 2 - .018), k * .145), (W / 2 - .03, s * (D_ / 2 - .018), k * .145), .0045, mesh, seg=10)
            body.cyl((s * (W / 2 - .018), -D_ / 2 + .03, k * .145), (s * (W / 2 - .018), D_ / 2 - .03, k * .145), .0045, mesh, seg=10)
    soot = mat("grainy", (.013, .0125, .012), size=7, tones=(.005, .005, .005), spark=.3, rough=.92)
    film = mat("glass", (.50, .54, .56), rough=.14, alpha=.085, label="Film")
    tie = mat("plastic", (.60, .22, .02), rough=.5)
    for k, (x, y) in enumerate(((-.178, -.125), (.178, -.125), (-.178, .125), (.178, .125))):
        sx, sy = .165, .116
        p = Part(f"Sack_{k + 1:02d}", at=(x, y, .047), sharp=75)

        def shape(P, grow=0.0):
            z = P[:, 2]
            full = np.clip((z + .02) / .06, 0, 1) ** .5 * (1 - .16 * np.clip((z - .25) / .15, 0, 1) ** 2)
            a, c = np.maximum((sx - .012) * full, .01), np.maximum((sy - .010) * full, .01)
            n = ((np.abs(P[:, 0]) / a) ** 3.4 + (np.abs(P[:, 1]) / c) ** 3.4) ** (1 / 3.4)
            d = (n - 1) * np.minimum(a, c) * .8
            d = np.maximum(d, np.maximum(-z, z - .375 - .012 * np.cos(P[:, 0] * 14)))
            return d + .010 * noise.fbm(P / .06, 1, 3, k + 3) - grow
        p.solid(lambda P: shape(P, -.004) + .0035 * noise.fbm(P / .015, 1, 2, 9), (-.2, -.15, -.01), (.2, .15, .42), .0085, soot)
        p.solid(lambda P: shape(P, .003) + .0022 * noise.fbm(P / np.array([.03, .03, .09]), 1, 2, 5), (-.2, -.15, -.02), (.2, .15, .43), .0095, film)
        p.loft([[(a * math.cos(TAU * i / 20) * (1 + .18 * math.sin(i * 5)), a * .75 * math.sin(TAU * i / 20) * (1 + .18 * math.cos(i * 4)), z) for i in range(20)] for a, z in ((.085, .375), (.035, .400), (.015, .418), (.014, .426), (.030, .452), (.045, .468))], film, cap=False)
        p.tube([(.0165 * math.cos(TAU * i / 20), .0135 * math.sin(TAU * i / 20), .422) for i in range(20)], .0035, tie, 8, closed=True)
    decal(body, "band:orange", (0, -D_ / 2 + .003, H - .024), -Y, Z, .30, .020, .02, worn=.5)
    collide((W, D_, H), (0, 0, H / 2))
    top_mark(H)
    mark("Interact_01", (0, -D_ / 2, .4), -Y)


def copper():
    Asset("copper", OUT, 4096, .6, .45, 5)
    cu = mat("metal", (.62, .25, .13), rough=.46, tarnish=.55, tint=(.16, .060, .035), hammer=.020, dent=.5, patina=(.085, .27, .20))
    w, s = mat("wood", (.20, .125, .070), axis="y", wear=.7, dirt=.7, ring=7), mat("metal", (.30, .29, .28), rough=.42, tarnish=.6)
    b = Part("Body", sharp=50)
    L, D_, n, t = .56, .36, 5, .034
    for x in (-.19, .19):
        b.box((.060, D_, .040), (x, 0, .020), w, .004)
    for k in range(n):
        rng = np.random.default_rng(k)
        ox, oy, a = rng.uniform(-.010, .010), rng.uniform(-.008, .008), rng.uniform(-.012, .012)
        z = .040 + k * (t + .0025) + t / 2
        f = lambda P, k=k: brick(P + np.stack([.007 * noise.fbm(P / .09, 1, 3, k * 9 + 1), .007 * noise.fbm(P / .09, 1, 3, k * 9 + 2), .0025 * noise.fbm(P / .05, 1, 3, k * 9 + 3)], 1), (L, D_, t), .009)     # noqa: E731
        b.solid(f, (-L / 2 - .02, -D_ / 2 - .02, -t), (L / 2 + .02, D_ / 2 + .02, t), .0075, cu, T(ox, oy, z) @ Matrix.Rotation(a, 4, "Z"))
    top = .040 + n * (t + .0025)
    for x in (-.10, .10):
        for q in (-.004, .004):
            o = rounded(D_ + .022, top + .006, .012, 4)
            b.tube([(x + q, y, z + top / 2 + .001) for y, z in o], .0022, s, 8, closed=True)
        b.tube([(x + .0045 * math.cos(i * .8), -D_ / 2 - .013 - .0005 * i, top * .55 + .0045 * math.sin(i * .8)) for i in range(34)], .0020, s, 6)
    b.box((.060, .0016, .040), (.19, -D_ / 2 - .010, top * .60), steel(), .0005, 1)
    decal(b, "num:29-99:ink", (.19, -D_ / 2 - .0108, top * .60), -Y, Z, .050, .016, .002, worn=.2)
    collide((L + .03, D_ + .02, top), (0, 0, top / 2))
    top_mark(top)


def deuterium():
    b = Box("m")
    Asset("deuterium", OUT, 4096, .45, .3, 7)
    W, D_, H = b.W, b.D, b.H
    fr, s = mat("paint", (.19, .20, .21), rough=.46, chip=2.4), steel()
    br, pale = mat("metal", BRASS, rough=.3, tarnish=.5), mat("paint", (.52, .55, .57), rough=.35)
    frost = mat("grainy", (.74, .80, .84), size=1.1, tones=(.60, .70, .78), spark=.6, rough=.72)
    body = Part("Body", sharp=50)
    frame(body, b, fr)
    body.box((W - .07, D_ - .07, .012), (0, 0, .040), s, .002, 1)
    r, zc = .178, .262
    for x in (-.185, .185):
        prof = [(max(r * math.cos(a), 0), zc + r * math.sin(a)) for a in np.linspace(-math.pi / 2, math.pi / 2, 41)]
        body.lathe(prof, pale, T(x, 0, 0), 72)
        f = lambda P: np.maximum(np.abs(np.linalg.norm(P, axis=1) - r) - .0035 - .0025 * noise.fbm(P / .02, 1, 3, 4), .30 * (P[:, 2] - .030 - .09 * noise.fbm(P / .10, 1, 4, 6 + int(x * 50))) * .5)     # noqa: E731
        body.solid(f, (-r - .02,) * 3, (r + .02,) * 3, .0062, frost, T(x, 0, zc), keep=.7)      # frost creeps up from below
        body.lathe([(r * .99, -.014), (r + .006, -.013), (r + .006, .013), (r * .99, .014)], s, T(x, 0, zc), 72, cap=False)
        body.lathe([(.090, .046), (.100, .046), (.118, zc - r + .026), (.108, zc - r + .026), (.090, .046)], fr, T(x, 0, 0), 48)
        for a in range(4):
            t = TAU * (a + .5) / 4
            body.cyl((x + (r + .004) * math.cos(t), (r + .004) * math.sin(t), zc), (x + .178 * (1 if math.cos(t) > 0 else -1), .262 * (1 if math.sin(t) > 0 else -1), zc), .009, fr, seg=14)
        body.cyl((x, 0, zc + r - .004), (x, 0, zc + r + .040), .020, s)
        body.cyl((x - .034, 0, zc + r + .052), (x + .034, 0, zc + r + .052), .013, br)
        body.cyl((x, 0, zc + r + .030), (x, 0, zc + r + .072), .016, br)
        body.cyl((x, 0, zc + r + .072), (x, 0, zc + r + .082), .026, mat("paint", (.50, .045, .020), rough=.4), seg=8)
        decal(body, "stripes:yellow:ink:9", (x, -r, zc + .070), (0, -1, .40), Z, .24, .034, .05, worn=.35, facing=.4)
    body.cyl((-.151, 0, zc + r + .052), (.151, 0, zc + r + .052), .0065, br)
    body.box((.16, .004, .07), (0, -D_ / 2 + .016, H - .088), s, .001, 1)
    for x in (-.07, .07):
        body.box((.010, .006, .05), (x, -D_ / 2 + .018, H - .05), s, .001, 1)
    decal(body, "label:none:81:white:ink:cold", (0, -D_ / 2 + .014, H - .088), -Y, Z, .150, .062, .005, worn=.3)
    collide((W, D_, H), (0, 0, H / 2))
    top_mark(H)
    mark("Interact_01", (0, -D_ / 2, H - .06), -Y)


def field_crystal():
    Asset("field_crystal", OUT, 2048, .3, .15, 9)
    W, D_, H = .150, .095, .058
    shell, lin, s = mat("metal", (.085, .088, .095), rough=.36, tarnish=.3), mat("foam", (.022, .022, .026)), steel(rough=.24)
    b, l = lid_box(W, D_, H, .034, shell, lin, s, .009, .0035)
    b.slab(rounded(W - .008, D_ - .008, .006, 4), [super_(.112, .044, 5, 40)], .020, lin, .014, at=(0, 0, .0045))
    c = Part("Crystal", sharp=18)
    m = gem("field_crystal")
    edges_ = crystal(c, (-.036, 0, .0215), (1, .02, .03), .0062, .074, m, 5)
    crystal(c, (-.033, -.003, .0210), (.9, -.28, .05), .0036, .034, m, 8)
    glow(c, edges_, .0062, mat("light", (.05, .03, .20), glow=.55, glow_color=(.20, .07, 1.0), label="Light_Crystal"))
    for x in (-.030, .012):                                            # the clamp
        b.box((.0050, .030, .0050), (x, 0, .0105), s, .001, 2)
        for y in (-1, 1):
            b.cyl((x, y * .0105, .011), (x, y * .0105, .0300), .0019, s, seg=14)
        b.box((.0045, .026, .0030), (x, 0, .0312), s, .0008, 2)
        b.bolt((x, .0105, .0327), Z, .0026, s, "round", .0016)
        b.bolt((x, -.0105, .0327), Z, .0026, s, "round", .0016)
    mark("Crystal_Light", (0, 0, .024))
    grip("Grip_Main", (0, 0, .02), -Y, X)


def gold():
    Asset("gold", OUT, 2048, .45, .25, 11)
    W, D_, H = .230, .150, .095
    shell, lin, s = mat("metal", (.30, .305, .31), rough=.36, tarnish=.35), mat("cloth", (.055, .020, .024), thread=.5, shine=.3), steel(rough=.28)
    au = mat("metal", (.92, .62, .22), rough=.24, tarnish=.18, tint=(.50, .27, .07), hammer=.008, dent=.10)
    b, l = lid_box(W, D_, H, .062, shell, lin, s, .010, .005)
    b.slab(rounded(W - .012, D_ - .012, .008, 4), [[(x - .047, y) for x, y in rounded(.112, .126, .010, 4)], [(x + .060, y) for x, y in rounded(.088, .126, .010, 4)]], .046, lin, .034, at=(0, 0, .0055))
    g = Part("Gold", sharp=50)
    r = random.Random(3)
    for k in range(10):                                                # bars
        y, z, x = -.048 + (k % 5) * .0235, .0180 + (k // 5) * .0122, -.047
        o = [(-.0098, 0), (.0098, 0), (.0078, .0112), (-.0078, .0112)]
        g.loft([[(u * q, w_, v * .999) for u, w_ in o] for v, q in ((-.0480, .97), (-.0470, 1), (.0470, 1), (.0480, .97))], au, at=T(x, y, z) @ R(90, "Z") @ R(90, "X") @ R(r.uniform(-1.5, 1.5), "Y"))
        if k > 4:
            decal(g, f"num:{r.randint(1000, 9999)}:ink", (x + .018, y, z + .0112), Z, Y, .030, .0070, .002, press_only=True, raise_mm=-.25, worn=0)
            decal(g, "seal:none:4", (x - .026, y, z + .0112), Z, Y, .0110, .0110, .002, press_only=True, raise_mm=-.25, worn=0)
    spots, n = [], 0
    while n < 150:                                                     # beads, as they drop from the melt
        q = r.uniform(.0032, .0062)
        x, y = .060 + r.uniform(-.038, .038), r.uniform(-.057, .057)
        z = .0172 + q
        for x2, y2, z2, q2 in spots:
            d = math.hypot(x - x2, y - y2)
            if d < (q + q2) * .97:
                z = max(z, z2 + math.sqrt(((q + q2) * .97) ** 2 - d * d))
        if z + q > .050:
            n += 1
            continue
        spots.append((x, y, z, q))
        g.lathe([(max(0, q * math.cos(a)), q * .90 * math.sin(a)) for a in np.linspace(-math.pi / 2, math.pi / 2, 9)], au, T(x, y, z) @ R(r.uniform(0, 90), "X"), 14)
        n += 1
    b.handle((-.05, -D_ / 2, .030), (.05, -D_ / 2, .030), .014, .0035, s, s, (0, -1, 0))


def ice():
    b = Box("m")
    Asset("ice", OUT, 4096, .4, .2, 13)
    W, D_, H = b.W, b.D, b.H
    fr = mat("paint", (.19, .20, .21), rough=.46, chip=2.4)
    foam_, s = mat("plastic", (.50, .52, .53), rough=.55), steel()
    body = Part("Body")
    frame(body, b, fr)
    body.box((W - .07, D_ - .07, .020), (0, 0, .040), foam_, .003, 1)
    for s_ in (-1, 1):
        body.box((W - 2 * b.post, .020, H - .11), (0, s_ * (D_ / 2 - .018), H / 2), foam_, .003, 2)
        body.box((.020, D_ - 2 * b.post, H - .11), (s_ * (W / 2 - .018), 0, H / 2), foam_, .003, 2)
    c = Part("Ice", sharp=50)
    clear = rock("ice", seed=15, see=.90)
    k = 0
    for z in range(2):
        for y in range(2):
            for x in range(2):
                sx, sy, sz = .345, .245, .230
                at = ((x - .5) * .353, (y - .5) * .252 - .004, .052 + sz / 2 + z * (sz + .004))
                k += 1
                f = lambda P, k=k: brick(P, (sx, sy, sz), .010) + .004 * noise.fbm(P / .06, 1, 3, k) + .012 * np.clip(noise.fbm(P / .05, 1, 3, k + 50, ridged=True) - .82, 0, 1)     # noqa: E731
                c.solid(f, (-.19, -.14, -.13), (.19, .14, .13), .011, clear, T(*at) @ R(random.Random(k).uniform(-1.2, 1.2), "Z"), keep=.5)
    for x in (-.18, .18):
        body.box((.030, .004, H - .05), (x, -D_ / 2 + .010, H / 2), s, .001, 1)
    decal(body, "sign:cold:pale", (W / 2 - .008, 0, .33), X, Z, .20, .20, .03, worn=.4)
    decal(body, "sign:cold:pale", (-W / 2 + .008, 0, .33), -X, Z, .20, .20, .03, worn=.4)
    collide((W, D_, H), (0, 0, H / 2))
    top_mark(H)


def iron():
    Asset("iron", OUT, 4096, .5, .4, 17)
    b = Part("Body", sharp=45)
    fe = rock("iron", seed=19, fresh=.96)
    w, strap = mat("wood", (.20, .125, .070), axis="x", wear=.8, dirt=.8, ring=8), mat("metal", (.20, .20, .20), rough=.38, tarnish=.5)
    W, D_ = 1.20, .80
    for y in (-.33, 0, .33):                                           # the pallet
        b.box((W, .100, .022), (0, y, .011), w, .003)
        for x in (-.53, 0, .53):
            b.box((.140, .100, .078), (x, y, .061), w, .003)
    for k in range(7):
        b.box((.145, D_, .020), (-W / 2 + .0725 + k * (W - .145) / 6, 0, .110), mat("wood", (.20, .125, .070), axis="y", wear=.8, dirt=.8, ring=8), .003)
    sx, sy, sz, top = .365, .245, .185, .1205
    for z in range(3):
        for x in range(3):
            for y in range(3):
                r = random.Random(x + 3 * y + 9 * z)
                if z == 2 and (x == 2 or (x == 1 and y == 0)):
                    continue
                f = T((x - 1) * (sx + .010) + r.uniform(-.004, .004), (y - 1) * (sy + .008) + r.uniform(-.004, .004), top + sz / 2 + z * (sz + .002)) @ R(r.uniform(-1.2, 1.2), "Z")
                b.box((sx, sy, sz), f, fe, .0045, 2)
                c = f.to_3x3()
                if y == 0:
                    decal(b, f"num:{r.randint(100, 999)}:pale", f @ Vector((-.11, -sy / 2, .05)), c @ -Y, c @ Z, .075, .030, .004, worn=.5)
    h = top + 2 * (sz + .002)
    for x in (-.365, .01):
        b.tube([(x, y, z) for y, z in [(q[0], q[1] + (h + .022) / 2) for q in rounded(D_ + .004, h - .018, .006, 2)]], .016, strap, 4, closed=True, flat=.06)
    collide((W, D_, .121), (0, 0, .0605))
    collide((W - .05, D_ - .03, h - top), (0, 0, (h + top) / 2))
    collide((sx * 1.6, D_ - .03, sz), (-.27, 0, h + sz / 2))


def platinum():
    Asset("platinum", OUT, 2048, .35, .15, 21)
    W, D_, H = .260, .180, .075
    shell, lin, s = mat("plastic", (.036, .038, .042), rough=.5), mat("cloth", (.030, .034, .050), thread=.45, shine=.35), steel(rough=.25)
    pt = mat("metal", (.66, .65, .62), rough=.25, tarnish=.15, hammer=.014, dent=.05)
    b, l = lid_box(W, D_, H, .046, shell, lin, s, .014, .005)
    cells_ = [((x - 1.5) * .057, (y - .5) * .078) for y in range(2) for x in range(4)]
    b.slab(rounded(W - .012, D_ - .012, .010, 5), [[(x + px_, y + py) for px_, py in rounded(.0385, .0645, .004, 3)] for x, y in cells_], .036, lin, .020, at=(0, 0, .0055))
    p = Part("Bars", sharp=40)
    for k, (x, y) in enumerate(cells_):
        if k == 6:                                                     # one is out
            continue
        o = lambda q, z: [(a, c, z) for a, c in rounded(.036 - q, .062 - q, .003, 4)]     # noqa: E731
        p.loft([o(.001, .0), o(.0, .001), o(.0035, .0125), o(.0055, .0140)], pt, at=T(x, y, .0222))
        decal(p, "num:999.5:ink", (x, y + .012, .0362), Z, Y, .022, .0065, .002, press_only=True, raise_mm=-.28, worn=0)
        decal(p, "seal:none:9", (x, y - .008, .0362), Z, Y, .0165, .0165, .002, press_only=True, raise_mm=-.28, worn=0)
        decal(p, f"num:{4471 + k * 13}:ink", (x, y - .023, .0362), Z, Y, .016, .0042, .002, press_only=True, raise_mm=-.20, worn=0)


def quartz():
    Asset("quartz", OUT, 4096, .35, .25, 23)
    W, D_, H = .60, .40, .130
    tray, pap = mat("wood", (.30, .215, .130), axis="x", ring=5, rough=.55), mat("paper", (.56, .50, .40), age=.4, wear=.6)
    clear = gem("quartz")
    b = Part("Body")
    for s in (-1, 1):
        b.box((W, .014, H), (0, s * (D_ / 2 - .007), H / 2), tray, .003)
        b.box((.014, D_ - .028, H), (s * (W / 2 - .007), 0, H / 2), tray, .003)
        b.box((.10, .004, .026), (s * (W / 2 - .050), -D_ / 2 - .0015, H - .030), steel(), .001, 1)
    b.box((W - .026, D_ - .026, .008), (0, 0, .010), tray, .001, 1)
    n = 7
    pitch = (W - .034) / n
    q = Part("Paper", sharp=70)                                        # one sheet, folded into a nest for each
    amp = .030
    q.sheet(lambda u, v: ((u - .5) * (W - .034), (v - .5) * (D_ - .034), .050 + amp * abs(math.cos(u * n * math.pi)) ** .7 + .003 * math.sin(v * 23 + u * 40)), 140, 24, pap, .0012)
    c = Part("Crystals", sharp=16)
    r = random.Random(4)
    for k in range(n):
        x = -(W - .034) / 2 + (k + .5) * pitch
        rr, L = r.uniform(.017, .024), r.uniform(.24, .335)
        crystal(c, (x, -L / 2, .0525 + rr), (r.uniform(-.02, .02), 1, .01), rr, L, clear, k + 3)
    decal(b, "sign:fragile:brown", (-.18, -D_ / 2, H / 2), -Y, Z, .075, .075, .004, worn=.4)
    decal(b, "script:none:5:brown", (.03, -D_ / 2, H / 2 + .01), -Y, Z, .20, .020, .004, worn=.4)
    decal(b, "num:14-7:brown", (-.02, -D_ / 2, H / 2 - .025), -Y, Z, .09, .024, .004, worn=.4)
    collide((W, D_, H), (0, 0, H / 2))
    top_mark(H)
    for s, nm in ((1, "Grip_Main"), (-1, "Grip_Off")):
        grip(nm, (s * W / 2, 0, H - .03), (s, 0, 0), (0, 1, 0))


def rare_earths():
    Asset("rare_earths", OUT, 4096, .35, .25, 25)
    W, D_, H = .60, .40, .190
    tray, lin = mat("plastic", (.060, .064, .070), rough=.55), mat("foam", (.035, .037, .040))
    cap, s = mat("plastic", (.020, .021, .023), rough=.45), steel()
    cols = [((.58, .36, .33), (.48, .27, .25)), ((.42, .55, .36), (.31, .44, .27)), ((.62, .60, .53), (.50, .48, .42)), ((.56, .32, .40), (.44, .24, .32)), ((.50, .60, .46), (.40, .48, .36)), ((.60, .44, .34), (.48, .33, .25))]
    b = Part("Body")
    b.slab(rounded(W, D_, .020, 5), [rounded(W - .020, D_ - .020, .014, 5)], .105, tray, .097)
    at = [((x - 1) * .185, (y - .5) * .178) for y in range(2) for x in range(3)]
    b.slab(rounded(W - .022, D_ - .022, .013, 4), [[(x + px_, y + py) for px_, py in ngon(40, .0765)] for x, y in at], .070, lin, .060, at=(0, 0, .010))
    for s_ in (-1, 1):
        b.box((.006, .16, .030), (s_ * (W / 2 + .0005), 0, .080), cap, .002, 2)
        b.box((W - .06, .010, .012), (0, s_ * (D_ / 2), .098), tray, .003, 2)
    for k, (x, y) in enumerate(at):
        r, h, z = .073, .172, .022
        gl = mat("glass", (.72, .80, .80), rough=.04, alpha=.16, label="Glass_Jar")
        j = Part(f"Jar_{k + 1:02d}", at=(x, y, z), sharp=50)
        j.lathe([(0, .0), (r - .006, 0), (r, .006), (r, h - .052), (r - .004, h - .040), (.056, h - .030), (.054, h - .024)], gl, seg=56, cap=False)
        fill = .060 + .012 * (k % 3)
        rng = np.random.default_rng(k)
        a = rng.uniform(0, TAU)
        pow_ = mat("grainy", cols[k][0], size=.5, tones=cols[k][1], rough=.95)
        rings = [(r - .007, .004), (r - .0035, .008)]
        V = [[(q * math.cos(TAU * i / 40), q * math.sin(TAU * i / 40), zz) for i in range(40)] for q, zz in rings]
        for q in (r - .0035, r * .7, r * .4, .004):
            V.append([(q * math.cos(TAU * i / 40), q * math.sin(TAU * i / 40), fill + .10 * q * math.cos(TAU * i / 40 - a) + .004 * math.sin(3 * TAU * i / 40 + q * 90) * (q / r)) for i in range(40)])
        j.loft(V, pow_)
        j.lathe([(.050, h - .030), (.061, h - .030), (.062, h - .028), (.062, h - .004), (.059, h), (0, h)], cap, seg=56)
        for i in range(30):
            t = TAU * i / 30
            j.box((.0022, .0040, .020), T(.062 * math.cos(t), .062 * math.sin(t), h - .016) @ Matrix.Rotation(t, 4, "Z"), cap, .0006, 1)
        j.tube([(.0585 * math.cos(TAU * i / 40), .0585 * math.sin(TAU * i / 40), h - .0315) for i in range(40)], .0012, mat("metal", (.45, .44, .42), rough=.3), 6, closed=True)
        j.box((.060, .060, .0004), (0, 0, h + .0001), mat("paper", (.72, .70, .62)), 0)
        decal(j, f"num:{57 + k * 2}:ink", (0, .009, h + .0004), Z, Y, .034, .026, .002, worn=.1)
        decal(j, f"script:none:{k}:ink", (0, -.018, h + .0004), Z, Y, .046, .009, .002, worn=.1)
    decal(b, "label:none:91:pale:ink:fragile", (-.17, -D_ / 2, .050), -Y, Z, .13, .070, .004, worn=.3)
    collide((W, D_, H), (0, 0, H / 2))
    top_mark(H)


def heap(P, size, seed, high):
    """A heap in a bin: higher in the middle."""
    return high - .5 * (np.abs(P[:, 0]) / size[0]) ** 2 * .10 - .5 * (np.abs(P[:, 1]) / size[1]) ** 2 * .10 + .012 * noise.fbm(P * np.array([1, 1, 0]) / .07, 1, 3, seed)


def sulfur():
    b = Box("m")
    Asset("sulfur", OUT, 4096, .65, .5, 27)
    W, D_, H = b.W, b.D, .42
    bin_ = mat("paint", (.19, .20, .21), rough=.50, chip=3, rust=.35)
    yl = mat("grainy", (.74, .58, .045), size=3.0, tones=(.66, .47, .025), rough=.85)
    body = Part("Body", sharp=50)
    for x in (-1, 1):
        for y in (-1, 1):
            casting(body, b, bin_, x * W / 2, y * D_ / 2, 0, False)
            casting(body, b, bin_, x * W / 2, y * D_ / 2, H, True)
            body.prism(rounded(b.post * .8, b.post * .8, .006, 2), H - 2 * b.cast + .006, bin_, T(x * (W / 2 - b.post / 2), y * (D_ / 2 - b.post / 2), b.cast - .003), .001, 1)
    body.slab(rounded(W - .030, D_ - .030, .02, 4), [rounded(W - .040, D_ - .040, .016, 4)], H - .030, bin_, H - .050, at=(0, 0, .018))
    for s in (-1, 1):
        body.cyl((-W / 2 + .03, s * (D_ / 2 - .016), H - .014), (W / 2 - .03, s * (D_ / 2 - .016), H - .014), .010, bin_)
        body.cyl((s * (W / 2 - .016), -D_ / 2 + .03, H - .014), (s * (W / 2 - .016), D_ / 2 - .03, H - .014), .010, bin_)
        for k in range(4):
            body.box((.020, .010, H - .07), (-.24 + k * .16, s * (D_ / 2 - .011), H / 2), bin_, .003, 2)
    w2, d2 = W - .046, D_ - .046
    body.solid(lambda P: np.maximum(brick(P, (w2, d2, 2), .014), P[:, 2] - heap(P, (w2, d2), 3, .350)), (-W / 2, -D_ / 2, .28), (W / 2, D_ / 2, .44), .0125, yl)
    lumps = Part("Lumps", sharp=180)
    m = rock("sulfur", "ground", 31, host="carbonatite", fresh=.6)
    r = random.Random(5)
    for k in range(34):
        x, y, q = r.uniform(-.30, .30), r.uniform(-.20, .20), r.uniform(.05, .13) * (1 if k < 14 else .5)
        z = float(heap(np.array([[x, y, 0]], np.float32), (w2, d2), 3, .350)[0])
        chunk(lumps, (x, y, z - q * .18), q, k + 400, m, flat=True)
    decal(body, "num:16:pale", (0, -D_ / 2 + .015, .21), -Y, Z, .11, .05, .02, worn=.6)
    collide((W, D_, H), (0, 0, H / 2))
    top_mark(H)


def drum(name, x, y, r, h, m, lidm, s, ribs=True, t=.006):
    p = Part(name, at=(x, y, 0), sharp=45)
    prof = [(0, .010), (r - .012, .010), (r - .012, 0), (r - .004, 0), (r, .004)]
    for z in ((.33, .66) if ribs else ()):
        prof += [(r, h * z - .014), (r + .005, h * z - .006), (r + .005, h * z + .006), (r, h * z + .014)]
    prof += [(r, h - .016), (r + .006, h - .010), (r + .006, h - .003), (r + .002, h), (r - t, h), (r - t, .020), (0, .020)]
    p.lathe(prof, m, seg=80)
    return p


def titanium():
    Asset("titanium", OUT, 4096, .5, .35, 33)
    st = mat("paint", (.27, .28, .29), rough=.42, chip=2.4)
    s, dark = steel(), rubber()
    sand = mat("rock", ore="titanium", place="ground", state="whole", form="piece", seed=35, fresh=1.0, sand=True)
    r, h = .185, .40
    for k, x in enumerate((-.20, .20)):
        p = drum(f"Drum_{k + 1:02d}", x, 0, r, h, st, None, s)
        a = 1.2 + k * 2
        p.solid(lambda P, a=a: np.maximum(np.hypot(P[:, 0], P[:, 1]) - r + .0065, P[:, 2] - (h - .058 + .05 * (P[:, 0] * math.cos(a) + P[:, 1] * math.sin(a)) + .010 * noise.fbm(P * np.array([1, 1, 0]) / .06, 1, 3, k + 8) + .012 * np.exp(-((P[:, 0] - .03) ** 2 + P[:, 1] ** 2) / .004))), (-r, -r, h - .14), (r, r, h + .01), .0078, sand)
        l = Part(f"Lid_{k + 1:02d}", at=(x, 0, h + .0006), sharp=45)
        l.lathe([(r - .030, .002), (r + .006, .002), (r + .009, .004), (r + .009, .010), (r + .004, .013), (r - .030, .013), (r - .030, .002)], s, seg=80)
        l.lathe([(0, .0052), (r - .030, .0052), (r - .030, .0095), (0, .0095)], mat("glass", (.70, .76, .78), rough=.04, alpha=.18, label="Glass_Lid"), seg=80, cap=False)
        for q in range(4):
            t = TAU * (q + .5) / 4
            l.box((.020, .028, .030), T((r + .009) * math.cos(t), (r + .009) * math.sin(t), .002) @ Matrix.Rotation(t, 4, "Z"), s, .003, 2)
        clip("Open", l, "location", [(0, (x, 0, h + .0006)), (.7, (x, 0, h + .10)), (1.4, (x, .30, h + .12))])
        decal(p, "label:none:97:white:ink:dry" if k == 0 else "num:22:pale", (0, -r, h * .495), -Y, Z, .17 if k == 0 else .14, .095 if k == 0 else .05, .06, worn=.4)
        hull([(x + (r + .006) * math.cos(TAU * i / 16), (r + .006) * math.sin(TAU * i / 16), z) for i in range(16) for z in (0, h)])
        mark(f"Stack_{k + 1:02d}", (x, 0, h + .014))
    mark("Interact_01", (0, -r, h), -Y)


def uranium():
    Asset("uranium", OUT, 4096, .55, .4, 37)
    lead, yl, s = mat("metal", (.20, .205, .215), rough=.50, tarnish=.6, hammer=.03, dent=.25), mat("paint", (.64, .44, .025), rough=.42, chip=2.2), steel(rough=.35)
    ore = rock("uranium", "ground", 39)
    r, h, t = .200, .300, .030
    for k, x in enumerate((-.215, .215)):
        p = drum(f"Drum_{k + 1:02d}", x, 0, r, h, lead, None, s, ribs=False, t=t)
        p.lathe([(r - .002, h * .56), (r + .003, h * .57), (r + .003, h * .83), (r - .002, h * .84)], yl, seg=80, cap=False)
        q = Part(f"Ore_{k + 1:02d}", p, sharp=180)
        rr = random.Random(k)
        for i in range(17):
            a, d = rr.uniform(0, TAU), (r - .088) * math.sqrt(rr.random())
            chunk(q, (d * math.cos(a), d * math.sin(a), h - .135 + .03 * (i / 17) + rr.uniform(0, .018)), rr.uniform(.075, .125) * .92, 500 + i + 40 * k, ore)
        q.lathe([(0, h - .125), (r - t + .0008, h - .125)], ore, seg=40, cap=False)
        l = Part(f"Lid_{k + 1:02d}", at=(x, 0, h + .0006), sharp=45)
        l.lathe([(0, -.020), (r - t - .004, -.020), (r - t - .002, -.018), (r - t - .002, 0), (r + .004, 0), (r + .007, .003), (r + .007, .016), (r + .002, .021), (r * .62, .024), (r * .55, .030), (0, .030)], lead, seg=80)
        for i in range(6):
            a = TAU * (i + .5) / 6
            l.bolt(((r - .018) * math.cos(a), (r - .018) * math.sin(a), .0222), Z, .0085, s, "hex", .010)
        l.handle((-.055, 0, .030), (.055, 0, .030), .030, .0070, s, s)
        clip("Open", l, "location", [(0, (x, 0, h + .0006)), (.8, (x, 0, h + .12)), (1.7, (x, .28, h + .14))])
        decal(p, "danger:rays", (0, -r, h * .30), -Y, Z, .105, .105, .05, worn=.3)
        decal(p, "num:92:ink", (0, -r - .003, h * .70), -Y, Z, .105, .045, .05, worn=.4)
        decal(l, "sign:rays:yellow", (0, -.060, .030), Z, Y, .050, .050, .004, worn=.3)
        hull([(x + (r + .006) * math.cos(TAU * i / 16), (r + .006) * math.sin(TAU * i / 16), z) for i in range(16) for z in (0, h + .03)])
    mark("Interact_01", (0, -r, h), -Y)


# ================================================================ as it breaks off
def pieces(ore):
    """Five pieces, each a mesh of its own with its own collision, from a fist to what one person can just lift."""
    Asset(ore + "_pieces", OUT, 4096, 0, 0, 50 + ORES.index(ore))
    sizes, x = (.30, .22, .15, .10, .065), 0
    place = "ground" if ore in ("sulfur", "copper", "uranium", "carbon", "gold", "rare_earths", "platinum") else "asteroid"
    m = rock(ore, place, 60 + ORES.index(ore))
    quartz, field = ore == "quartz", ore == "field_crystal"
    c = gem(ore) if quartz or field else None
    leaf = mat("metal", (1.0, .68, .22), rough=.22, tarnish=0, chip=0) if ore == "gold" else None
    lit = mat("light", (.05, .03, .20), glow=.55, glow_color=(.20, .07, 1.0), label="Light_Crystal") if field else None
    for k, q in enumerate(sizes):
        x += q * .62
        p = Part(f"Piece_{k + 1:02d}", at=(x, 0, 0), sharp=180 if c is None else 22)
        if c is not None and k in (1, 3, 4) and quartz:                # a single crystal, lying down
            crystal(p, (-q * .7, 0, q * .20), (1, .1, .0), q * .17, q * 1.5, c, 20 + k)
        else:
            chunk(p, (0, 0, 0), q, 700 + k + 10 * ORES.index(ore), m, cell=q / 24)
            p.bm.normal_update()
            if ore in ("gold", "copper", "uranium", "sulfur", "rare_earths", "platinum"):      # what is harder than the rock stands out of it
                w = Matrix.Translation((x, 0, 0))
                V = np.array([w @ v.co for v in p.bm.verts], np.float32)
                e = geology.vein(V, dict(ore=ore, place=place, state="whole", form="piece", seed=60 + ORES.index(ore)))
                for v, a in zip(p.bm.verts, e):
                    v.co += v.normal * float(a) * q * {"gold": .012, "copper": .035, "platinum": .008}.get(ore, .020)
                if ore == "gold":                                      # native metal in the white veins
                    p.bm.normal_update()
                    P, N = np.array([v.co for v in p.bm.verts]), np.array([v.normal for v in p.bm.verts])
                    leaves(p, P, N, np.nonzero(e > .7)[0], np.random.default_rng(90 + k), 26, .006 + q * .022, q * .05, leaf)
            if c is not None:                                          # crystals that grow on it
                r = np.random.default_rng(k + 3)
                up = [f for f in p.bm.faces if f.normal.z > .55]
                mid = np.mean([f.calc_center_median() for f in up], 0)
                spots = sorted(up, key=lambda f: (f.calc_center_median() - Vector(mid)).length)
                for i in range(22 if quartz else 6):
                    f = spots[min(len(spots) - 1, int(len(spots) * .6 * r.random() ** 1.3))]
                    a = f.calc_center_median().copy()
                    way = f.normal * .9 + (a - Vector(mid)) / q * 1.5 + Vector(r.normal(size=3)) * .16
                    L = q * (r.uniform(.25, .75) if quartz else r.uniform(.20, .42)) * (1 - .9 * min(1, (a - Vector(mid)).length / q))
                    rr = L * r.uniform(.13, .19)
                    g = way.normalized()
                    edges_ = crystal(p, a - g * L * .12, g, rr, L, c, 40 + i + 30 * k)
                    if lit is not None:
                        glow(p, edges_, rr, lit)
        co = [T(x, 0, 0) @ v.co for v in p.bm.verts]
        hull(co)
        mark(f"Pick_{k + 1:02d}", (x, 0, max(v.z for v in co) / 2))
        x += q * .62 + .05
    for o in kit.S.root.children:                                        # the row stands around the origin
        o.location.x -= x / 2
    for one in (kit.S.specs[c]["crystals"] if c is not None else []):
        one["at"][0] -= x / 2
        for q in one["planes"]:
            q[3] -= q[0] * x / 2


def make(n):
    global OUT
    OUT = os.path.join(HERE, "materials", n + ".glb")
    if n.endswith("_pieces"):
        pieces(n[:-7])
    else:
        globals()[n]()
    kit.finish()


if __name__ == "__main__":
    kit.build([a for a in sys.argv if a in ALL] or ALL, make)
