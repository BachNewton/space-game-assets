"""Builds the shared family of cargo containers: 4 sizes in the look of each culture, and 6 for cargo that needs more than a box.

    python make.py containers [human_crate_m crate_cold ...]

One standard, so that everyone's crates stack on everyone else's. Outer size is the exact grid size, in meters (X, Y, Z):
S 0.6 x 0.4 x 0.3, M 0.8 x 0.6 x 0.6, L 1.2 x 0.8 x 0.9, XL 2.4 x 1.6 x 1.8. Castings at the corners have a slot on top, and a foot below that fits in it.
S, M and L open at the top; XL has two doors at its front. Everything is closed at rest.
"""
import os
import sys

WHO = "human marowen oshene selvane brannoc pellin ombrey hallin stelk amarit lorune kesh joined".split()
SIZES = dict(s=(.6, .4, .3), m=(.8, .6, .6), l=(1.2, .8, .9), xl=(2.4, 1.6, 1.8))
SPECIAL = "crate_cold crate_fragile crate_live crate_dangerous tank_liquid tank_gas".split()
ALL = [f"{c}_crate_{s}" for c in WHO for s in SIZES] + SPECIAL
if "--list" in sys.argv:
    sys.exit(print(*ALL))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit  # noqa: E402
from cultures import CULTURES as C  # noqa: E402
from goods_a import BRASS, GOLD, STEEL, steel, rubber  # noqa: E402
from kit import *  # noqa: E402,F403

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = ""
# frame: metal of the frame and its roughness. panel: what the walls look like. latch, handle: fittings. line: a light in the signature color. board: the recipe of the walls
STYLE = {
    "human": dict(frame=("paint", (.022, .060, .14)), panel="bead", wall=("paint", (.44, .46, .48)), fit=("metal", (.46, .27, .13)), corner=3, print="ink"),
    "marowen": dict(lid=1.25, frame=("metal", (.36, .25, .15)), panel="planks", wall=("paint", (.58, .50, .38)), fit=("metal", (.50, .34, .16)), corner=4, print="brown"),
    "oshene": dict(lid=0.8, frame=("metal", (.13, .125, .12)), panel="inlay", wall=("paint", (.040, .040, .042)), fit=("metal", (.66, .53, .32)), corner=1, print="gold"),
    "selvane": dict(frame=("paint", (.016, .010, .024)), panel="facets", wall=("plastic", (.020, .013, .030)), fit=("metal", (.16, .16, .18)), corner=5, print=None),
    "brannoc": dict(lid=0.85, frame=("cast", (.045, .042, .040)), panel="riveted", wall=("cast", (.060, .053, .048)), fit=("metal", (.52, .32, .10)), corner=0, print="pale"),
    "pellin": dict(frame=("cast", (.075, .072, .068)), panel="patched", wall=("paint", (.055, .25, .25)), fit=("metal", (.42, .41, .39)), corner=1, print="ink"),
    "ombrey": dict(lid=1.35, frame=("metal", (.66, .42, .12)), panel="framed", wall=("paint", (.145, .010, .022)), fit=("metal", (.74, .50, .18)), corner=3, print="gold"),
    "hallin": dict(frame=("paint", (.10, .13, .16)), panel="hex", wall=("paint", (.56, .60, .62)), fit=("paint", (.62, .075, .048)), corner=2, print="ink"),
    "stelk": dict(lid=0.8, frame=("paint", (.085, .092, .050)), panel="ribbed", wall=("grainy", (.23, .225, .21)), fit=("metal", (.30, .30, .29)), corner=0, print="ink"),
    "amarit": dict(lid=1.15, frame=("metal", (.40, .20, .09)), panel="mended", wall=("paint", (.33, .095, .042)), fit=("metal", (.72, .47, .13)), corner=3, print="pale"),
    "lorune": dict(lid=1.25, frame=("metal", (.34, .165, .085)), panel="flowing", wall=("paint", (.070, .115, .046)), fit=("metal", (.42, .20, .10)), corner=5, print="lilac"),
    "kesh": dict(lid=0.75, frame=("paint", (.045, .050, .045)), panel="twelve", wall=("plastic", (.155, .165, .14)), fit=("paint", (.36, .46, .045)), corner=1, print="ink"),
    "joined": dict(frame=("glaze", (.70, .71, .73)), panel="smooth", wall=("glaze", (.76, .77, .79)), fit=("glaze", (.62, .64, .68)), corner=8, print=None),
}
SEALED = ("human", "ombrey", "lorune", "marowen", "hallin", "stelk")       # who stamps the lid


def recipe(spec, **more):
    k, c = spec
    extra = {"paint": dict(rough=.44, chip=2.4), "metal": dict(rough=.34, tarnish=.4), "cast": dict(rough=.56), "plastic": dict(rough=.46), "glaze": dict(rough=.22, chip=0), "grainy": dict(size=2.2, rough=.86, tones=[x * .72 for x in c])}[k]
    return mat(k, c, **{**extra, **more})


class Box:
    """Measures that every culture shares."""
    def __init__(self, size, relief=1.0):
        """relief: how far walls stand back from the frame, 1 to 2. What they lose in thickness the space inside keeps, so every load fits every crate."""
        self.k = size
        self.W, self.D, self.H = SIZES[size]
        self.post = dict(s=.034, m=.046, l=.058, xl=.100)[size]        # width of a corner post
        self.cast = dict(s=.030, m=.040, l=.050, xl=.095)[size]        # height of a casting
        self.foot = .006 if size != "xl" else .014                     # how far a foot reaches into the casting below
        self.lid = dict(s=.052, m=.075, l=.095, xl=0)[size]            # height of the lid
        self.inset = dict(s=.006, m=.008, l=.010, xl=.022)[size]       # how far walls stand back from the frame
        self.wall = dict(s=.010, m=.014, l=.018, xl=.030)[size]
        self.shelf = self.inset                                        # the same for lids, which are alike in height
        deep = self.inset * (relief - 1)
        self.inset, self.wall = self.inset + deep, self.wall - deep
        self.room = self.inset * .80                                   # what may stand out from a wall without leaving the grid


def sign_board(part, at, n, w, h, m):
    """A flat board to print on, wherever something raised runs behind the print: ribs, struts, cracks, patches or rivets. It is exactly as thick as it must be.
    at: middle of the print, near the wall. n: the way the wall faces, along X or Y. On a wall that is flat there, nothing is made."""
    from mathutils.bvhtree import BVHTree
    tree, n = BVHTree.FromBMesh(part.bm), Vector(n)
    at, u = Vector(at), Vector((-n.y, n.x, 0))
    hit = [(q[0] - at).dot(n) for i in range(41) for j in range(25) for q in [tree.ray_cast(at + u * ((i / 40 - .5) * w) + Z * ((j / 24 - .5) * h) + n * .1, -n, .2)] if q[0]]
    if not hit or max(hit) - min(hit) < .0003:
        return
    a, b = min(hit) - .0010, max(hit) + .0008
    size = (w, b - a, h) if abs(n.y) > .5 else (b - a, w, h)
    part.box(size, at + n * ((a + b) / 2), m, min(.0015, (b - a) * .3), 2)


def tag(n, part, x, z, side=-1, w=.246, h=.115):
    """Marker Tag_nn: where a tag of tags.py hangs, side -1 on the front, 1 on the back. It lies on whatever stands out farthest behind the tag, so that no rib or rivet pokes through."""
    from mathutils.bvhtree import BVHTree
    tree, up = BVHTree.FromBMesh(part.bm), .013                        # a tag's hook reaches higher than its fields
    hit = [q[0].y for i in range(21) for j in range(13) for q in [tree.ray_cast(Vector((x + (i / 20 - .5) * w, side * 9, z + up + (j / 12 - .5) * h)), Vector((0, -side, 0)))] if q[0]]
    mark(f"Tag_{n:02d}", (x, max(hit) if side > 0 else min(hit), z), (0, side, 0), parent=part)


def board(p, x, z, side, y, m, w=.256, h=.126):
    """A sheet of steel on an open frame, for a tag."""
    p.box((w, .003, h), (x, side * y, z + .013), m, .001, 1)


def touched(W, D_, H, lip=None, grips=(), k=1.0):
    """What rubs on a container, for the painter: the corners that meet other crates, the grips, the lip where hands lift the lid, the bottom edge that gets dragged, the two runs of a strap."""
    rnd = random.Random(f"{W}{kit.S.name}")
    c = [(x * W / 2, y * D_ / 2, z, r * k, f) for x in (-1, 1) for y in (-1, 1) for z, r, f in ((0, .060 + .020 * rnd.random(), .80 + .25 * rnd.random()), (H, .045 + .025 * rnd.random(), .70 + .30 * rnd.random()))]
    c += [(*g, .085 * k, .95) for g in grips]
    if lip:
        x = rnd.uniform(-.14, .14)                                     # most people take it with one hand in the same place, and the other anywhere
        c += [(x * W, -D_ / 2, lip, .065 * k, .80), ((x + (.13 if x < 0 else -.16)) * W, -D_ / 2, lip + .01, .045 * k, .58)]
    c += [(x * W, y * D_ / 2, 0, .080 * k, .62) for x in (-.21, .16) for y in (-1, 1)] + [(x * W / 2, .12 * D_, 0, .070 * k, .55) for x in (-1, 1)]
    c += [(x * W, y * D_ / 2, H, .030 * k, .70) for x in (-.27, .27) for y in (-1, 1)]
    for _ in range(round(1 + 9 * kit.S.look["wear"])):                # knocks: anywhere along an edge, one or two on a cared-for crate, many on one that has been thrown about
        a, b, t = rnd.choice((-1, 1)), rnd.choice((-1, 1)), rnd.uniform(-.44, .44)
        at = rnd.choice(((t * W, a * D_ / 2, H if b > 0 else 0), (a * W / 2, t * D_, H if b > 0 else 0), (a * W / 2, b * D_ / 2, (t + .5) * H)))
        c.append((*at, rnd.uniform(.032, .060) * k, rnd.uniform(.8, 1.0)))
    kit.S.look["contact"] = c
    smear = random.Random("smudge" + kit.S.name)
    kit.S.look["smudge"] = [.26 * H, [(smear.uniform(a, b) * W, -D_ / 2, lip - .03 * k + smear.uniform(-.03, .02) * k, smear.uniform(.05, .11) * k, smear.uniform(.25, .9))
                                         for a, b in ((-.40, -.18), (-.12, .14), (.18, .40))] if lip else []]


def casting(p, b, m, x, y, z, top):
    """The corner that locks: an oblong slot on top, a foot that fits it below."""
    w, c, sx, sy = b.post, b.cast, math.copysign(1, x), math.copysign(1, y)
    at = T(x - sx * w / 2, y - sy * w / 2, z)
    r = min(w * .16, .010)
    if top:                                                            # flush with the grid, with a slot in it
        p.slab(rounded(w, w, r, 4), [super_(w * .56, w * .34, 6, 20)], c, m, c * .55, at=at @ T(0, 0, -c))
    else:
        p.prism(rounded(w, w, r, 4), c - .003, m, at @ T(0, 0, .003), .002, 2)
        p.prism(super_(w * .50, w * .29, 6, 20), b.foot + .004, m, at @ T(0, 0, .0045) @ R(180, "X"), b.foot * .4, 2)


def wall_panel(p, st, b, m, fit, w, h, at, seed, front=False):
    """One wall in its culture's manner: drawn in X and Y around the middle, outward along Z. Its face stays behind the frame."""
    kind, t = st["panel"], b.wall
    room = b.room
    r = random.Random(seed)
    k = {"s": .62, "m": .8, "l": 1.0, "xl": 1.8}[b.k]
    p.box((w, h, t), at @ T(0, 0, -t / 2), m, .001, 1)
    if kind == "planks":                                               # laid over each other like the planks of a hull, each lower edge outward
        n = max(3, round(h / (.085 * k)))
        q = h / n
        lean = math.degrees(math.atan2(room * .50, q))
        for i in range(n):
            p.box((w - .002, q * 1.10 if i else q * .99, room * .42), at @ T(0, (i + .5) * q - h / 2 + (.0 if i == 0 else -q * .03), room * .38) @ R(-lean, "X"), m, .0016, 2)
        for s in (-1, 1):
            p.box((.026 * k, h * .985, room * .30), at @ T(s * w * .43, 0, room * .84), fit, .001, 2)
            for i in range(n):
                p.bolt(at @ Vector((s * w * .43, (i + .5) * q - h / 2, room * .95)), at.to_3x3() @ Z, .0034 * k, fit, "round", room * .06)
    elif kind == "inlay":                                              # measured lines of brass, let into the face
        for u in (-.5, -.25, 0, .25, .5):
            p.box((.0011 * k, h * .94, room * .10), at @ T(u * w * .94, 0, room * .05), fit, 0)
        for v in (-.47, .47):
            p.box((w * .94, .0011 * k, room * .12), at @ T(0, v * h, room * .06), fit, 0)
    elif kind == "facets":                                             # folded planes that turn a beam aside
        n = max(3, round(w / (.13 * k)))
        q, z, y = (w - .002) / n, room * .97, h / 2 - .001
        lean = min(q * .55, h * .30)
        for i in range(n):                                             # each fold runs to a crest that slants
            x0 = -w / 2 + .001 + i * q
            a, c = x0 + q * .5 - lean * .5, x0 + q * .5 + lean * .5
            p.faces([(x0, -y, 0), (x0 + q, -y, 0), (x0 + q, y, 0), (x0, y, 0), (a, -y, z), (c, y, z)], [(0, 1, 4), (1, 2, 5, 4), (2, 3, 5), (3, 0, 4, 5)], m, at)
    elif kind == "bead":                                               # two long pressed fields
        for s in (-1, 1):
            o = rounded(w * .46, h * .80, .018 * k, 5)
            p.loft([[(x + s * w * .24, y, -.0005) for x, y in o], [(x * .985 + s * w * .24, y * .97, room * .7) for x, y in o], [(x * .97 + s * w * .24, y * .94, room * .9) for x, y in o]], m, at=at)
    elif kind == "riveted":
        for s in (-1, 1):
            p.box((.040 * k, h, room * .55), at @ T(s * (w / 2 - .020 * k), 0, room * .27), m, .001, 1)
            p.box((w - .08 * k, .040 * k, room * .55), at @ T(0, s * (h / 2 - .020 * k), room * .27), m, .001, 1)
        n, q = max(3, round(w / (.055 * k))), max(2, round(h / (.055 * k)))
        for i in range(n):
            for s in (-1, 1):
                p.bolt(at @ Vector(((i + .5) * w / n - w / 2, s * (h / 2 - .020 * k), room * .5)), at.to_3x3() @ Z, .0060 * k, m, "rivet", room * .45)
        for i in range(1, q - 1):
            for s in (-1, 1):
                p.bolt(at @ Vector((s * (w / 2 - .020 * k), (i + .5) * h / q - h / 2, room * .5)), at.to_3x3() @ Z, .0060 * k, m, "rivet", room * .45)
        p.box((w * 1.0, .024 * k, room * .5), at @ R(math.degrees(math.atan2(h - .06 * k, w - .06 * k)), "Z") @ T(0, 0, room * .22) @ Matrix.Diagonal((.86, 1, 1, 1)), m, .001, 1)
    elif kind == "patched":                                            # plates from other crates, each another color
        cols = [(.58, .15, .085), (.52, .32, .05), (.055, .25, .25), (.34, .33, .31), (.10, .16, .28)]
        for i in range({"s": 1, "m": 2, "l": 3, "xl": 4}[b.k]):
            a, c = r.uniform(.24, .46) * w, r.uniform(.34, .62) * h
            x, y = r.uniform(-.5, .5) * (w - a) * .95, r.uniform(-.5, .5) * (h - c) * .95
            z = room * (.28 + .15 * i)
            q = mat("paint", cols[(seed + i * 2) % 5], rough=.5, chip=3.2, rust=.5)
            p.prism([(x - a / 2, y - c / 2 + r.uniform(0, .01)), (x + a / 2, y - c / 2), (x + a / 2 - r.uniform(0, .014), y + c / 2), (x - a / 2, y + c / 2)], z, q, at, .0008, 1)
            for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1), (0, 1), (0, -1)):
                p.bolt(at @ Vector((x + u * (a / 2 - .014 * k), y + v * (c / 2 - .016 * k), z - .0003)), at.to_3x3() @ Z, .0042 * k, fit, "rivet", room * .22)
    elif kind == "framed":
        for q, z in ((.90, .55), (.80, .35)):
            a, c = w * q, h * q - (.0 if q > .85 else .02 * k)
            n = .0045 * k
            o, i = rounded(a, c, .012 * k, 5), rounded(a - 2 * n, c - 2 * n, .010 * k, 5)
            p.loft([[(x, y, -.0004) for x, y in o], [(x * .998, y * .998, room * z) for x, y in o], [(x, y, room * z) for x, y in i], [(x, y, -.0004) for x, y in i]], fit, cap=False, at=at)
    elif kind == "hex":                                                # ribs in the shape of ice
        s, d = .085 * k, room * .75
        seen = set()
        for i in range(-20, 21):
            for j in range(-14, 15):
                cx, cy = s * 1.5 * i, s * math.sqrt(3) * (j + .5 * (i % 2))
                for a in range(6):
                    p0, p1 = [(cx + s * math.cos(TAU * (a + o) / 6), cy + s * math.sin(TAU * (a + o) / 6)) for o in (0, 1)]
                    key = (round((p0[0] + p1[0]) * 500), round((p0[1] + p1[1]) * 500))
                    if key in seen:
                        continue
                    seen.add(key)
                    seg = clip_line(p0, p1, w / 2 - .003, h / 2 - .003)
                    if seg:
                        (x0, y0), (x1, y1) = seg
                        L = math.hypot(x1 - x0, y1 - y0)
                        if L > .006:
                            p.box((L + .003, .0075 * k, d), at @ T((x0 + x1) / 2, (y0 + y1) / 2, d / 2 - .0004) @ Matrix.Rotation(math.atan2(y1 - y0, x1 - x0), 4, "Z"), m, .001, 1)
    elif kind == "ribbed":
        n = max(3, round(w / (.115 * k)))
        for i in range(n):
            if not (front and abs(i - (n - 1) / 2) < n * .34):
                p.box((w / n * .40, h * .96, room * .9), at @ T((i + .5) * w / n - w / 2, 0, room * .42), m, .002 * k, 2)
    elif kind == "mended":
        gold = mat("metal", GOLD, rough=.24, tarnish=.15)
        for i in range({"s": 1, "m": 2, "l": 3, "xl": 4}[b.k]):        # a crack closed with gold
            x, y, a = r.uniform(-.36, .36) * w, r.choice((-.5, .5)) * h * .985, r.uniform(-.4, .4)
            pts, go = [], -1 if y > 0 else 1
            for q in range(6):
                pts.append((max(-w * .48, min(w * .48, x)), y, .0004))
                a += r.uniform(-.7, .7) * .8
                x, y = x + math.sin(a) * h * .12, y + go * abs(math.cos(a)) * h * .12
            p.tube([at @ Vector(v) for v in pts], lambda u: .0022 * k * (1.15 - .6 * u), gold, 7)
        for s in (-1, 1):
            p.box((.018 * k, h * .96, room * .7), at @ T(s * w * .40, 0, room * .34), m, .002, 2)
    elif kind == "flowing":                                            # long bent ribs, like stems
        for i in range({"s": 3, "m": 4, "l": 5, "xl": 7}[b.k]):
            x0 = -w * .42 + w * .84 * i / ({"s": 3, "m": 4, "l": 5, "xl": 7}[b.k] - 1)
            pts = [(max(-w * .48, min(w * .48, x0 + w * .050 * math.sin(3.2 * (v - .1 * i)) * (1 - abs(v)))), v * h * .47, .0002) for v in np.linspace(-1, 1, 15)]
            p.tube(curve([at @ Vector(q) for q in pts], 2), lambda u: (.0055 - .0028 * abs(2 * u - 1)) * k, m if i % 2 else fit, 8)
    elif kind == "twelve":
        for i in range(6):
            for j in range(2):
                a, c = w / 6 - .010 * k, h / 2 - .012 * k
                o = rounded(a, c, .008 * k, 3)
                x, y = (i + .5) * w / 6 - w / 2, (j - .5) * h / 2
                p.loft([[(u + x, v + y, -.0004) for u, v in o], [(u * .96 + x, v * .97 + y, room * .8) for u, v in o]], m, at=at)


def clip_line(a, b, x, y):
    t0, t1, (dx, dy) = 0, 1, (b[0] - a[0], b[1] - a[1])
    for p, q in ((-dx, a[0] + x), (dx, x - a[0]), (-dy, a[1] + y), (dy, y - a[1])):
        if abs(p) < 1e-9:
            if q < 0:
                return None
        else:
            t = q / p
            t0, t1 = (max(t0, t), t1) if p < 0 else (t0, min(t1, t))
    return ((a[0] + t0 * dx, a[1] + t0 * dy), (a[0] + t1 * dx, a[1] + t1 * dy)) if t0 < t1 else None


def locks(body, L, who, b, fit, fr, dark, cut, back, k):
    """What holds the lid down, each people's own way. All of it stays behind the grid: `back` is how far the front rails stand back to make room."""
    W, D_, g = b.W, b.D, back + .0028
    face = -D_ / 2 + .0012

    def plate(p, x, z, w, h, m, near=0.0, far=g, bevel=.0012):
        """near, far: meters behind the outermost plane."""
        p.box((w, far - near, h), (x, face + (near + far) / 2, z), m, bevel, 2)
    rod = lambda p, x0, x1, z, r, m, d=None: p.cyl((x0, face + (r if d is None else d), z), (x1, face + (r if d is None else d), z), r, m, seg=18)      # noqa: E731
    push = lambda p, x, z, r, m, near=0.0, far=g: p.cyl((x, face + near, z), (x, face + far, z), r, m, seg=24)     # noqa: E731
    wall = b.inset + .0008                                             # the wall itself, behind the plane
    lx, up, leather = W * (.30 if b.k != "s" else .24), cut + .0016, mat("leather", (.16, .085, .040))
    if who == "human":                                                 # over-center toggles
        for x in (-lx, lx):
            plate(body, x, cut - .024 * k, .050 * k, .044 * k, fit, g * .55)
            plate(body, x, cut - .034 * k, .030 * k, .050 * k, fit, 0, g * .45)
            rod(body, x - .022 * k, x + .022 * k, cut - .010 * k, g * .34, fit)
            plate(L, x, up + .015 * k, .042 * k, .026 * k, fit, g * .30)
    elif who == "marowen":                                             # a strap of sailcloth over a turned peg
        peg = mat("plastic", (.20, .105, .045), rough=.5)
        for x in (-lx, lx):
            plate(L, x, up + b.lid * .22 - .016 * k, .030 * k, b.lid * .44 + .030 * k, leather, g * .35, g * .70, .0006)
            plate(L, x, up + b.lid * .36, .040 * k, .016 * k, fit, g * .1)
            rod(body, x - .034 * k, x + .034 * k, cut - .022 * k, g * .46, peg, g * .46)
            for s in (-1, 1):
                plate(body, x + s * .026 * k, cut - .022 * k, .007 * k, .022 * k, fit, g * .08)
    elif who == "oshene":                                              # one round lock, turned a quarter
        plate(L, 0, cut - .006 * k, .014 * k, .040 * k, fit, g * .55)
        push(body, 0, cut - .030 * k, .019 * k, fit, g * .12)
        push(body, 0, cut - .030 * k, .016 * k, fr, g * .02, g * .5)
        plate(body, 0, cut - .030 * k, .0022 * k, .024 * k, fit, 0, g * .2, .0004)
    elif who == "selvane":                                             # no lock to be seen, only where a finger goes
        for x in (-.010 * k, 0, .010 * k):
            plate(body, x, cut - .012 * k, .0030 * k, .0110 * k, dark, back + .0006, back + .003, 0)
    elif who == "brannoc":                                             # two iron straps and a padlock
        for x in (-W * .40, W * .40):
            plate(body, x, (cut + .012) / 2, .046 * k, cut - .014, fr, 0, wall + .001)
            plate(L, x, up + (b.lid - .006) / 2, .046 * k, b.lid - .008, fr, 0)
            for i in range(5):
                body.bolt((x, face + .0004, .030 * k + i * (cut - .06 * k) / 4), (0, -1, 0), .0080 * k, fit, "rivet", .0011)
            L.bolt((x, face + .0004, up + b.lid * .5), (0, -1, 0), .0080 * k, fit, "rivet", .0011)
        plate(L, 0, cut - .012 * k, .050 * k, .058 * k, fr, g * .45)
        z = cut - .066 * k
        plate(body, 0, z - .016 * k, .050 * k, .042 * k, fit, 0, wall, .003)
        body.tube([(.015 * k * math.cos(a), face + min(wall * .5, g * .5), z + .004 * k + .026 * k * math.sin(a)) for a in np.linspace(0, math.pi, 13)], min(.0045 * k, g * .34), fit, 10)
        plate(body, 0, z - .016 * k, .004 * k, .014 * k, dark, -.0003, .002, 0)
    elif who == "pellin":                                              # two belts from two different ships, and the one lock that still works
        for x, c in ((-W * .40, (.62, .24, .035)), (W * .41, (.060, .12, .24))):
            belt = mat("cloth", c, thread=1.1, fuzz=.3)
            plate(body, x, (cut + .010) / 2, .040 * k, cut - .012, belt, g * .45, wall * .96, .0008)
            plate(L, x, up + (b.lid - .006) / 2, .040 * k, b.lid - .008, belt, g * .45, g, .0008)
            z = cut - .050 * k if x < 0 else cut - .100 * k
            for q in (-1, 1):
                plate(body, x, z + q * .014 * k, .054 * k, .007 * k, fit, 0, g * .6)
                plate(body, x + q * .024 * k, z, .007 * k, .034 * k, fit, g * .04, g * .6)
            plate(body, x, z, .040 * k, .005 * k, fit, g * .05, g * .6)
        plate(body, W * .05, cut - .022 * k, .046 * k, .040 * k, fit, g * .3)
        rod(body, W * .05 - .018 * k, W * .05 + .018 * k, cut - .010 * k, g * .3, fit)
        plate(L, W * .05, up + .013 * k, .038 * k, .022 * k, fit, g * .2)
    elif who == "ombrey":                                              # a lock plate as on a family chest
        shape = [(x * (1 + .16 * math.cos(4 * math.atan2(z, x))), z * (1 + .16 * math.cos(4 * math.atan2(z, x)))) for x, z in super_(.110 * k, .072 * k, 2, 64)]
        m = T(0, face + g, cut - .040 * k) @ R(90, "X")
        body.prism([(x, min(z, .038 * k)) for x, z in shape], g * .72, fit, m, .0012, 2)
        push(body, 0, cut - .036 * k, .0060 * k, dark, g * .24, g * .6)
        plate(body, 0, cut - .046 * k, .0050 * k, .018 * k, dark, g * .25, g * .6, 0)
        for a in range(6):
            body.bolt((.040 * k * (1 if a % 2 else -1), face + g * .29, cut - (.022 + .018 * (a // 2)) * k), (0, -1, 0), .0026 * k, fit, "round", g * .2)
        plate(L, 0, up + .012 * k, .040 * k, .022 * k, fit, g * .2)
        for x in (-W * .36, W * .36):
            plate(body, x, cut - .011 * k, .030 * k, .018 * k, fit, g * .2)
            plate(L, x, up + .010 * k, .030 * k, .018 * k, fit, g * .2)
    elif who == "hallin":                                              # one long bar that a mitten finds in the dark
        z = cut - .020 * k
        rod(body, -W * .33, W * .33, z, g * .48, fit)
        for x in (-W * .33, 0, W * .33):
            plate(body, x, z, .030 * k, .030 * k, fr, g * .30)
        for x in (-W * .26, W * .26):
            plate(L, x, up + .006 * k, .034 * k, .034 * k - .006 * k, fit, g * .15)
    elif who == "stelk":                                               # a bar across everything, with a seal at each end
        z = cut - .016 * k
        plate(body, 0, z, W * .74, .018 * k, fit, g * .25)
        lead = mat("metal", (.16, .16, .17), rough=.62, tarnish=.5)
        for i in range(5):
            plate(L, (i - 2) * W * .165, up + .004 * k, .016 * k, .026 * k - .008 * k, fr, g * .05)
            plate(body, (i - 2) * W * .165, z, .016 * k, .025 * k, fr, g * .05)
        for x in (-W * .25, W * .25):
            push(body, x, z - .040 * k, .013 * k, lead, 0, wall)
            body.tube([(x - .004 * k, face + g * .5, z - .008 * k), (x - .006 * k, face + g * .5, z - .030 * k)], .0011, fit, 6)
            body.tube([(x + .004 * k, face + g * .5, z - .008 * k), (x + .006 * k, face + g * .5, z - .030 * k)], .0011, fit, 6)
    elif who == "amarit":                                              # lashed, so that anyone can mend it
        rope = mat("cloth", (.47, .36, .20), thread=1.5, fuzz=.7)
        for x in (-lx, lx):
            for q in (-1, 1):
                push(L, x + q * .020 * k, up + b.lid * .30, .0075 * k, fit)
                push(body, x + q * .020 * k, cut - .046 * k, .0075 * k, fit)
            d = face + g * .5
            a, c = up + b.lid * .30 + .010 * k, cut - .056 * k
            L.tube(curve([(x - .030 * k, d, a), (x + .030 * k, d + .0006, c), (x - .030 * k, d + .0012, c + .004 * k), (x + .030 * k, d - .0006, a - .003 * k), (x - .028 * k, d + .0004, a + .002 * k)], 6), min(g * .30, .0034 * k), rope, 8)
            L.tube([(x - .010 * k, d - g * .1, (a + c) / 2), (x + .010 * k, d - g * .1, (a + c) / 2 + .002 * k)], g * .36, rope, 8)
    elif who == "lorune":                                              # a leaf of bronze behind a peg
        for x in (-lx, lx):
            leaf = [(.018 * k * math.sin(math.pi * u) ** .8, -.072 * k * u) for u in np.linspace(0, 1, 14)]
            leaf = leaf + [(-a, c) for a, c in leaf[-2:0:-1]]
            L.prism(leaf[::-1], g * .36, fit, T(x, face + g * .88, cut + b.lid * .34) @ R(90, "X"), .0008, 2)
            rod(body, x - .024 * k, x + .024 * k, cut - .018 * k, g * .26, fr, g * .27)
            for s in (-1, 1):
                plate(body, x + s * .025 * k, cut - .018 * k, .006 * k, .014 * k, fr, g * .05)
    elif who == "kesh":                                                # a tab for each field, every one of them checked
        n, w = 6, W - 2 * b.post
        for i in range(n):
            x = (i + .5) * w / n - w / 2
            plate(body, x, cut - .012 * k, .034 * k, .019 * k, fit, g * .12)
            plate(body, x, cut - .0145 * k, .020 * k, .0040 * k, dark, 0, g * .3, .0006)
            plate(L, x, up + .008 * k, .034 * k, .013 * k, fr, g * .12)


def crate(name, who, size):
    """S, M and L."""
    st, c = STYLE[who], C[who]
    b = Box(size, 1.0 if who in ("joined", "oshene") else {"s": 1.9, "m": 2.0, "l": 2.05}[size])
    b.lid *= st.get("lid", 1)
    W, D_, H = b.W, b.D, b.H
    Asset(name, OUT, 4096 if size != "s" else 2048, c["wear"], c["dirt"], 40 + WHO.index(who) * 5 + list(SIZES).index(size))
    fr, wl, fit = recipe(st["frame"]), recipe(st["wall"]), recipe(st["fit"], chip=1.6) if st["fit"][0] == "paint" else recipe(st["fit"])
    inner = mat("plastic", (.070, .072, .074), rough=.62) if who not in ("marowen", "joined", "oshene", "selvane") else mat("plastic", (.20, .17, .13) if who == "marowen" else (.55, .56, .58) if who == "joined" else (.018, .017, .020), rough=.66)
    dark, smooth = rubber(), who == "joined"
    k = {"s": .62, "m": .85, "l": 1.0}[size]
    body = Part("Body")
    cut = H - b.lid                                                    # where the lid begins
    zi = b.foot + .010 + b.wall                                        # the floor inside
    t, e, w = b.wall, b.inset, b.post
    wi, di = W - 2 * (e + t), D_ - 2 * (e + t)                         # the space inside
    ri = max(.016 * k, .02 - t)                                        # round enough to stay within the corners of the tray
    flush = who == "oshene"                                            # one closed face, with no rails to see
    back = .0026 if flush else e * .42                                 # how far the front rails stand back behind the posts, for the locks
    if smooth:                                                         # grown in one piece: no frame, no seam but one
        o = [super_(W - .004 - q, D_ - .004 - q, 14, 72) for q in (.030, .010, .0, .0)]
        hole = super_(W - 2 * t - .010, D_ - 2 * t - .010, 14, 72)
        body.loft([[(x, y, z) for x, y in l] for l, z in zip(o, (.006, .010, .026, cut - .004))] + [[(x * .996, y * .996, cut - .0015) for x, y in o[3]]] +
                  [[(x, y, cut - .0015) for x, y in hole], [(x, y, zi + .012) for x, y in hole], [(x * .97, y * .97, zi) for x, y in hole]], wl, cap=False)
        body.faces([(x * .97, y * .97, zi) for x, y in hole], [tuple(range(72))], wl)
        body.faces([(x, y, .006) for x, y in o[0]], [tuple(range(72))[::-1]], wl)
        kit.bmesh.ops.remove_doubles(body.bm, verts=body.bm.verts, dist=1e-6)       # one closed body, so that all of it faces outward
        for x in (-1, 1):
            for y in (-1, 1):
                body.prism(super_(w * .50, w * .29, 6, 20), b.foot + .006, wl, T(x * (W / 2 - w / 2), y * (D_ / 2 - w / 2), .012) @ R(180, "X"), b.foot * .4, 2)
    else:
        for x in (-1, 1):
            for y in (-1, 1):
                casting(body, b, fr, x * W / 2, y * D_ / 2, 0, False)
                r = min(w * (.10 + .05 * st["corner"]), w * .45)
                o = [(x * (px_ + W / 2 - w / 2), y * (py + D_ / 2 - w / 2)) for px_, py in rounded(w - .004, w - .004, r, max(1, st["corner"]))]
                body.prism(o if x * y > 0 else o[::-1], cut - .002 - b.cast + .004, fr, T(0, 0, b.cast - .004), .001, 1)
        h0, h1 = b.cast * .55 + .006, cut - .002
        rail = dict(s=.022, m=.028, l=.036)[size]
        for s in (-1, 1):                                              # rails below and at the rim
            for z0, z1 in ((.008, .008 + rail * 1.1), (h1 - rail, h1)):
                q = back if s < 0 else 0
                body.box((W - 2 * w + .004, e + t * .9 - q, z1 - z0), (0, s * (D_ / 2 - .002 - q - (e + t * .9 - q) / 2), (z0 + z1) / 2), fr, .002, 2)
                body.box((e + t * .9, D_ - 2 * w + .004, z1 - z0), (s * (W / 2 - .002 - (e + t * .9) / 2), 0, (z0 + z1) / 2), fr, .002, 2)
        lo, hi = .008 + rail * 1.1 - .002, h1 - rail + .002
        zc, hh = (lo + hi) / 2, hi - lo
        for s in (-1, 1):
            if flush:
                body.box((W - 2 * w + .002, e, cut - .010), (0, s * (D_ / 2 - .0046 - e / 2), (cut + .006) / 2), wl, .0015, 2)
                wall_panel(body, st, b, wl, fit, W - 2 * w, hh, T(0, s * (D_ / 2 - .0047), zc) @ R(180 if s > 0 else 0, "Z") @ R(90, "X"), 7 + s, s < 0)
            else:
                wall_panel(body, st, b, wl, fit, W - 2 * w + .004, hh, T(0, s * (D_ / 2 - e - .002), zc) @ R(180 if s > 0 else 0, "Z") @ R(90, "X"), 7 + s, s < 0)
            split = cut - {"s": .118, "m": .180, "l": .235}[size]       # its ends are plain where the handle folds in
            wall_panel(body, st, b, wl, fit, D_ - 2 * w + .004, split - lo, T(s * (W / 2 - e - .002), 0, (lo + split) / 2) @ R(90 * s, "Z") @ R(90, "X"), 17 + s)
            body.box((t, D_ - 2 * w + .004, hi - split), (s * (W / 2 - e - .002 - t / 2), 0, (hi + split) / 2), wl, .001, 1)
            body.box((e * .5, D_ - 2 * w + .004, .014 * k), (s * (W / 2 - e - .002 + e * .2), 0, split), fr, .0015, 2)
        # a molded tray inside
        body.slab(rounded(W - 2 * e - t * 1.2, D_ - 2 * e - t * 1.2, .02, 5), [rounded(wi, di, ri, 5)], cut - .003 - .012, inner, cut - .003 - zi, at=T(0, 0, .012), dens=.8)
    # lid
    L = Part("Lid", at=(0, D_ / 2 - .010, cut + .004))
    L.m = T(0, -(D_ / 2 - .010), -(cut + .004))
    if smooth:
        o = lambda q: super_(W - .004 - q, D_ - .004 - q, 14, 72)      # noqa: E731
        L.loft([[(x, y, z) for x, y in l] for l, z in ((o(.030), cut + .0015), (o(.0), cut + .0015), (o(.0), H - .030), (o(.008), H - .012), (o(.030), H - .0028), (o(.060), H - .0012), (o(.16), H - .0010))], wl)
        for x in (-1, 1):
            for y in (-1, 1):
                L.slab(super_(w * .74, w * .52, 6, 24), [super_(w * .56, w * .34, 6, 20)], .010, fit, .008, at=T(x * (W / 2 - w / 2 - .003), y * (D_ / 2 - w / 2 - .003), H - .0102))
    else:
        for x in (-1, 1):
            for y in (-1, 1):
                casting(L, b, fr, x * W / 2, y * D_ / 2, H, True)
                if b.lid - b.cast > .004:
                    L.prism(rounded(w - .004, w - .004, min(w * .25, .01), 3), b.lid - b.cast, fr, T(x * (W / 2 - w / 2), y * (D_ / 2 - w / 2), cut + .0015), .001, 1)
        for s in (-1, 1):
            q, m = back if s < 0 else 0, wl if flush else fr
            L.box((W - 2 * w + .006, .014 * k + e - q, b.lid - .008), (0, s * (D_ / 2 - (.0046 if flush else .002 + q) - (.014 * k + e - q) / 2), cut + .0015 + (b.lid - .008) / 2), m, .0025, 2)
            L.box((.014 * k + e, D_ - 2 * w + .006, b.lid - .008), (s * (W / 2 - .002 - (.014 * k + e) / 2), 0, cut + .0015 + (b.lid - .008) / 2), fr, .0025, 2)
        g = b.shelf
        top = H - .0065 - g * .5
        L.box((W - .030 * k, D_ - .030 * k, .010 * k), (0, 0, top - .0022 - .005 * k), wl, .002, 2)
        roof = Box(size)                                               # the lid is built like the walls, as low as what stands on it allows
        roof.wall, roof.room = .002, H - .0016 - top
        wall_panel(L, st, roof, wl, fit, W - 2 * (.014 * k + e) - .004, D_ - 2 * (.014 * k + e) - .004, T(0, 0, top), 3)
        if who in SEALED:
            L.prism(ngon(48, .100 * k), roof.room * .985, wl, T(0, 0, top), .001, 2)
        L.slab(rounded(W - 2 * e - t * 1.2, D_ - 2 * e - t * 1.2, .02, 5), [rounded(wi, di, ri, 5)], b.lid - .018 * k - g * .5 - .007, inner, b.lid - .022 * k - g * .5 - .007, at=T(0, 0, cut + .0018 + (b.lid - .018 * k - g * .5 - .007)) @ R(180, "X"), dens=.7)
    seal = Part("Seal", dens=.5)                                       # rubber that keeps dust out
    o, i = rounded(W - 2 * e - t * .8, D_ - 2 * e - t * .8, .02, 5), rounded(wi + t * .5, di + t * .5, .018, 5)
    seal.loft([[(x, y, cut - .0032) for x, y in o], [(x, y, cut + .0010) for x, y in o], [(x, y, cut + .0010) for x, y in i], [(x, y, cut - .0032) for x, y in i], [(x, y, cut - .0032) for x, y in o]], dark, cap=False)
    # latches, hinges and handles
    lx = W * .30 if size != "s" else W * .24
    if not smooth:
        for s in (-1, 1):
            body.cyl((s * lx - .035 * k, D_ / 2 - .006, cut + .0005), (s * lx + .035 * k, D_ / 2 - .006, cut + .0005), .0046, fit, seg=18)
            body.box((.066 * k, .004, .026 * k), (s * lx, D_ / 2 - .0035, cut - .016 * k), fit, .001, 2)
            L.box((.066 * k, .004, .026 * k), (s * lx, D_ / 2 - .0035, cut + .018 * k), fit, .001, 2)
    locks(body, L, who, b, fit, fr, dark, cut, back, k)
    hz = cut - {"s": .078, "m": .135, "l": .19}[size]
    for s in (-1, 1):                                                  # a handle folded into each end
        m = T(s * (W / 2 - e - .002), 0, hz) @ R(90 * s, "Z") @ R(90, "X")
        if smooth:
            m = T(s * (W / 2 - .002), 0, hz) @ R(90 * s, "Z") @ R(90, "X")
            body.loft([[(x, y, -.0004) for x, y in super_(.13 * max(k, .8), .036, 3, 40)], [(x * .97, y * .9, .0010) for x, y in super_(.13 * max(k, .8), .036, 3, 40)]], dark, at=m)
            continue
        hw = .125 if size != "s" else .115
        body.slab(rounded(hw + .030, .058, .008, 4), [rounded(hw + .012, .040, .006, 4)], e * .72, fr, e * .70, at=m @ T(0, 0, -.0002))
        body.box((hw + .011, .039, .0006), m @ T(0, 0, .0001), dark, 0)
        body.cyl(m @ Vector((-hw / 2 - .005, .010, e * .46)), m @ Vector((hw / 2 + .005, .010, e * .46)), min(.0070, e * .44), fit, seg=14)
        body.box((hw * .78, .017, e * .50), m @ T(0, .008, e * .62), dark, e * .2, 2)
    # markings
    f = Vector((0, -1, 0))
    yw = -(D_ / 2 - e - .002)
    ink, face = st["print"], dict(depth=.030, facing=.7)
    n = WHO.index(who) * 37 + list(SIZES).index(size) * 11
    zl = zi + (cut - zi) * .5
    zt = zl + {"s": 0, "m": .075, "l": .115}[size]                     # the tag hangs here, the printed label below it; a small crate has room for one
    if ink and who != "oshene":
        lw = {"s": .13, "m": .19, "l": .26}[size]
        for x, z, a, q in ((-W * .24, zl - {"m": .060, "l": .080}.get(size, 0), lw + .014, lw * .56 + .014), (W * .20, zl + .002 * k, .33 * k, .125 * k))[size == "s":]:
            sign_board(body, (x, yw, z), f, a, q, wl)
        for s in (-1, 1):
            sign_board(body, (s * (W / 2 - e), 0, zi + (cut - {"s": .118, "m": .180, "l": .235}[size] - zi) * .5), (s, 0, 0), .18 * k, .070 * k, wl)
        if size != "s":
            decal(body, f"label:{who}:{n}:{'pale' if who != 'pellin' else 'yellow'}:ink", (-W * .24, yw, zl - {"m": .060, "l": .080}[size]), f, Z, lw, lw * .56, worn=c["wear"] * .6, rough=.55, coat_mm=.10, **face)
        decal(body, f"num:{n % 90 + 10}-{(n * 7919) % 9000 + 1000}:{ink}", (W * .20, yw, zl + .02 * k), f, Z, .30 * k, .066 * k, worn=c["wear"] * .8, **face)
        decal(body, f"script:{who}:{n}:{ink}", (W * .20, yw, zl - .035 * k), f, Z, .27 * k, .024 * k, worn=c["wear"] * .8, **face)
        for s in (-1, 1):
            decal(body, f"num:{n % 90 + 10}:{ink}", (s * W / 2 - s * e, 0, zi + (cut - {"s": .118, "m": .180, "l": .235}[size] - zi) * .5), (s, 0, 0), Z, .16 * k, .052 * k, worn=c["wear"] * .8, **face)
        decal(L, f"seal:{who}:{n}:{ink}", (0, -(D_ / 2 - .010), H - .002 - cut - .004), Z, Y, .17 * k, .17 * k, depth=.006, worn=c["wear"], rough=.5) if who in SEALED else None
    elif who == "oshene":
        decal(body, f"script:oshene:{n}:gold", (W * .30, -D_ / 2, cut - .07 * k - .02), f, Z, .16 * k, .014 * k, worn=0, **face)
        decal(body, "band:gold", (W * .30, -D_ / 2, cut - .084 * k - .02), f, Z, .16 * k, .0010, worn=0, **face)
    elif who == "selvane":
        body.cyl((W * .34, yw + .004, zl), (W * .34, yw - .0012, zl), .009 * k, mat("light", C[who]["light"], glow=.9, label="Light_Selvane"), seg=24)
    if who == "joined":
        body.lathe([(.006 * k, 0), (.0062 * k, .0006), (0, .0008)], mat("light", C[who]["light"], glow=1.2, label="Light_Joined"), T(W * .34, -D_ / 2 + .0025, zl) @ R(90, "X"), 24)
    touched(W, D_, H, cut, [(s * W / 2, y, hz) for s in (-1, 1) for y in (-.06, .06)], {"s": .70, "m": .9, "l": 1.1}[size])
    # markers, collision, clip
    tag(1, body, -W * .24, zt)
    tag(2, body, W * .24, zt, 1)
    clip("Open", L, "rotation_euler", [(0, (0, 0, 0)), (.25, (-4, 0, 0)), (1.3, (-105, 0, 0))])
    for x in (-1, 1):
        collide((.020, D_ - .01, cut), (x * (W / 2 - .012), 0, cut / 2))
    for y in (-1, 1):
        collide((W - .01, .020, cut), (0, y * (D_ / 2 - .012), cut / 2))
    collide((W - .01, D_ - .01, zi - .002), (0, 0, zi / 2))
    collide((W - .004, D_ - .004, b.lid - .004), (0, -(D_ / 2 - .010), (b.lid - .004) / 2 - .002), L)
    mark("Stack_01", (0, 0, H))
    mark("Load_01", (0, 0, zi))
    mark("Interact_01", (0, -D_ / 2, cut), (0, -1, 0))
    for s, nm in ((1, "Grip_Main"), (-1, "Grip_Off")):
        grip(nm, (s * (W / 2 - e * .5), 0, hz + .008), (s, 0, 0), (0, 1, 0))


def crate_xl(name, who):
    """As large as a cargo bay's lift takes: its front is two doors, and a pallet truck drives in."""
    b, st, c = Box("xl", 1.6), STYLE[who], C[who]
    W, D_, H = b.W, b.D, b.H
    Asset(name, OUT, 4096, c["wear"], c["dirt"], 43 + WHO.index(who) * 5)
    fr, wl, fit = recipe(st["frame"]), recipe(st["wall"]), recipe(st["fit"])
    pale = who == "joined"
    inner, dark = mat("plastic", (.55, .56, .58) if pale else (.15, .152, .155), rough=.6), rubber()
    plate = mat("metal", (.20, .20, .20) if not pale else (.60, .61, .63), rough=.42, tarnish=.5)
    body = Part("Body")
    w, e, t, cs = b.post, b.inset, b.wall, b.cast
    for x in (-1, 1):
        for y in (-1, 1):
            casting(body, b, fr, x * W / 2, y * D_ / 2, 0, False)
            casting(body, b, fr, x * W / 2, y * D_ / 2, H, True)
            r = min(w * (.06 + .035 * st["corner"]), w * .42)
            body.prism(rounded(w - .006, w - .006, r, max(1, st["corner"])), H - 2 * cs + .008, fr, T(x * (W / 2 - w / 2), y * (D_ / 2 - w / 2), cs - .004), .0015, 1)
    rl = .11
    for s in (-1, 1):
        for z in (.016 + rl / 2, H - .004 - rl / 2):
            body.box((W - 2 * w + .006, .065, rl), (0, s * (D_ / 2 - .003 - .0325), z), fr, .004, 2)
            body.box((.065, D_ - 2 * w + .006, rl), (s * (W / 2 - .003 - .0325), 0, z), fr, .004, 2)
    zi = .016 + rl
    body.box((W - .05, D_ - .05, .030), (0, 0, zi - .014), plate, .002, 1)
    lo, hi = zi - .004, H - rl
    hh, zc = hi - lo, (lo + hi) / 2
    wall_panel(body, st, b, wl, fit, W - 2 * w + .006, hh, T(0, D_ / 2 - e, zc) @ R(180, "Z") @ R(90, "X"), 3)
    for s in (-1, 1):
        wall_panel(body, st, b, wl, fit, D_ - 2 * w + .006, hh, T(s * (W / 2 - e), 0, zc) @ R(90 * s, "Z") @ R(90, "X"), 5 + s)
        body.box((.006, D_ - 2 * w, hh), (s * (W / 2 - e - t - .012), 0, zc), inner, .001, 1, dens=.5)
        for z in (.55, .95, 1.35):                                     # rails to lash the load to
            body.box((.012, D_ - 2 * w - .06, .034), (s * (W / 2 - e - t - .020), 0, z), fr, .003, 2, dens=.5)
            for k in range(5):
                body.box((.0016, .050, .014), (s * (W / 2 - e - t - .0262), (k - 2) * .24, z), dark, .0004, 1, dens=.5)
    body.box((W - 2 * w, .006, hh), (0, D_ / 2 - e - t - .012, zc), inner, .001, 1, dens=.5)
    body.box((W - .08, D_ - .08, .030), (0, 0, H - .040), wl, .003, 2)
    for k in range(7):
        body.box((.060, D_ - .16, .012), ((k - 3) * .31, 0, H - .020), wl, .004, 2)
    lamp = mat("light", c["light"] if who not in ("brannoc",) else (1, .55, .25), glow=3.0, label="Light_Load")
    body.box((1.2, .050, .014), (0, 0, H - .061), plate, .004, 2)
    body.box((1.16, .030, .006), (0, 0, H - .0695), lamp, .002, 2)
    doors = []
    dw = (W - 2 * w) / 2 - .003
    dh = H - 2 * rl - .020 + .012
    for s in (-1, 1):
        d = Part("Door_Left" if s < 0 else "Door_Right", at=(s * (W / 2 - w - .001), -D_ / 2 + .030, zc))
        mm = T(-s * dw / 2, 0, 0) @ R(90, "X")
        d.box((dw, dh, .034), mm @ T(0, 0, -.017), wl, .003, 2)
        for q in (-1, 1):
            d.box((.040, dh, .008), mm @ T(q * (dw / 2 - .020), 0, .003), fr, .002, 2)
            d.box((dw - .08, .040, .008), mm @ T(0, q * (dh / 2 - .020), .003), fr, .002, 2)
        pane = Box("xl")
        pane.wall, pane.room = .004, .0072
        wall_panel(d, st, pane, wl, fit, dw - .085, dh - .085, mm @ T(0, 0, .0022), 30 + s, False)
        d.box((.0060, .006, dh - .02), (-s * (dw - .0005), .004, 0), dark, .001, 1)
        x = -s * (dw - .115)                                           # the bar that holds it shut, top and bottom
        d.cyl((x, -.018, -dh / 2 + .012), (x, -.018, dh / 2 - .012), .0095, fit, seg=16)
        for z in (-dh / 2 + .05, -.28, .28, dh / 2 - .05):
            d.box((.046, .020, .046), (x, -.012, z), fr, .004, 2)
        d.box((.030, .012, .24), T(x, -.0235, -.10), fit, .005, 2)
        d.box((.024, .010, .10), T(x, -.0245, -.17), dark, .004, 2)
        for z in (-dh * .36, 0, dh * .36):
            d.cyl((0, -.008, z - .055), (0, -.008, z + .055), .013, fit, seg=18)
            d.box((.085, .008, .060), (-s * .046, -.010, z), fit, .002, 2)
        collide((dw - .01, .034, dh), (-s * dw / 2, .010, 0), d)
        doors.append(d)
        clip("Open", d, "rotation_euler", [(0, (0, 0, 0)), (.4, (0, 0, s * 3)), (2.2, (0, 0, s * 112))])
    L, Rr = doors
    n = WHO.index(who) * 37 + 33
    ink, face = st["print"], dict(depth=.022, facing=.7)
    if ink and who != "oshene":
        sign_board(L, (dw * .42, -.006, dh * .17), -Y, .462, .272, wl)
        sign_board(Rr, (-dw * .48, -.006, dh * .109), -Y, .50, .70, wl)
        for s in (-1, 1):
            sign_board(body, (s * (W / 2 - e), .30, zc + .345), (s, 0, 0), .56, .27, wl)
        decal(L, f"label:{who}:{n}:{'pale' if who != 'pellin' else 'yellow'}:ink", (dw * .42, -.006, dh * .17), -Y, Z, .44, .25, worn=c["wear"] * .6, rough=.55, **face)
        decal(Rr, f"num:{n % 90 + 10}:{ink}", (-dw * .48, -.006, dh * .22), -Y, Z, .44, .32, worn=c["wear"] * .8, **face)
        decal(Rr, f"num:{(n * 7919) % 9000 + 1000}:{ink}", (-dw * .48, -.006, -dh * .02), -Y, Z, .46, .085, worn=c["wear"] * .8, **face)
        decal(Rr, f"script:{who}:{n}:{ink}", (-dw * .48, -.006, -dh * .09), -Y, Z, .46, .045, worn=c["wear"] * .8, **face)
        for s in (-1, 1):
            decal(body, f"num:{n % 90 + 10}:{ink}", (s * (W / 2 - e), .30, zc + .38), (s, 0, 0), Z, .52, .17, depth=.03, facing=.7, worn=c["wear"] * .8)
            decal(body, f"script:{who}:{n}:{ink}", (s * (W / 2 - e), .30, zc + .25), (s, 0, 0), Z, .52, .048, depth=.03, facing=.7, worn=c["wear"] * .8)
    elif who == "oshene":
        decal(Rr, f"script:oshene:{n}:gold", (-dw * .5, -.006, dh * .25), -Y, Z, .40, .036, worn=0, **face)
        decal(Rr, "band:gold", (-dw * .5, -.006, dh * .25 - .034), -Y, Z, .40, .0024, worn=0, **face)
    for s in (-1, 1):
        collide((.055, D_ - .01, H - .02), (s * (W / 2 - .030), 0, H / 2))
    collide((W - .1, .055, H - .02), (0, D_ / 2 - .030, H / 2))
    collide((W - .01, D_ - .01, zi), (0, 0, zi / 2 + .001))
    collide((W - .01, D_ - .01, .075), (0, 0, H - .0385))
    touched(W, D_, H, k=2.0)
    mark("Stack_01", (0, 0, H))
    mark("Load_01", (0, .02, zi + .001))
    tag(1, L, dw * .42, dh * .17 + .20)
    tag(2, body, W * .24, zc + dh * .17 + .20, 1)
    mark("Interact_01", (0, -D_ / 2, 1.0), (0, -1, 0))


# ================================================================ cargo that needs more than a box
def frame(body, b, fr, H=None, top=True, rails=True):
    """An open frame on the same grid and castings."""
    W, D_, H, w = b.W, b.D, H or b.H, b.post
    for x in (-1, 1):
        for y in (-1, 1):
            casting(body, b, fr, x * W / 2, y * D_ / 2, 0, False)
            casting(body, b, fr, x * W / 2, y * D_ / 2, H, True)
            body.prism(rounded(w * .78, w * .78, w * .12, 3), H - 2 * b.cast + .006, fr, T(x * (W / 2 - w / 2), y * (D_ / 2 - w / 2), b.cast - .003), .001, 1)
    if rails:
        for z in (b.cast / 2 + .002, H - b.cast / 2 - .002):
            for s in (-1, 1):
                body.box((W - 2 * w + .006, w * .62, b.cast * .78), (0, s * (D_ / 2 - w * .40), z), fr, .003, 2)
                body.box((w * .62, D_ - 2 * w + .006, b.cast * .78), (s * (W / 2 - w * .40), 0, z), fr, .003, 2)


def ends(b, H=None):
    H = H or b.H
    touched(b.W, b.D, H, None, [], .9 if b.k == "m" else 1.1)
    mark("Stack_01", (0, 0, H))
    mark("Interact_01", (0, -b.D / 2, min(1.0, H * .7)), (0, -1, 0))


def crate_cold():
    """Medium: thick walls, a cooler at one end and a screen that shows the temperature."""
    b = Box("m")
    W, D_, H, w = b.W, b.D, b.H, b.post
    Asset("crate_cold", OUT, 4096, .4, .25, 91)
    white, fr = mat("paint", (.56, .59, .61), rough=.36, chip=2), mat("metal", (.34, .35, .36), rough=.34, tarnish=.3)
    blue, dark, s = mat("paint", (.035, .16, .30), rough=.42), mat("plastic", (.028, .030, .033), rough=.6), steel()
    foam_, inner = mat("foam", (.56, .58, .58)), mat("plastic", (.50, .52, .53), rough=.38)
    cut, xs = H - .105, W / 2 - .150                                   # the cooler takes the right end
    body = Part("Body")
    for x in (-1, 1):
        for y in (-1, 1):
            casting(body, b, fr, x * W / 2, y * D_ / 2, 0, False)
            casting(body, b, fr, x * W / 2, y * D_ / 2, H, True) if x > 0 else None
            body.prism(rounded(w - .004, w - .004, .008, 3), (H - 2 * b.cast if x > 0 else cut - .002 - b.cast) + .006, fr, T(x * (W / 2 - w / 2), y * (D_ / 2 - w / 2), b.cast - .003), .001, 1)
    X0, X1 = -W / 2 + .008, xs
    o = [(X0 + (X1 - X0) / 2 + x, y) for x, y in rounded(X1 - X0, D_ - .016, .020, 5)]
    hole = [(X0 + (X1 - X0) / 2 + x, y) for x, y in rounded(X1 - X0 - .110, D_ - .126, .030, 6)]
    body.slab(o, [hole], cut - .010, white, cut - .070, at=(0, 0, .008))
    body.slab([(x * .995, y * .995) for x, y in hole], [[((x - (X0 + X1) / 2) * .965 + (X0 + X1) / 2, y * .965) for x, y in hole]], cut - .074, inner, cut - .085, at=(0, 0, .066))
    L = Part("Lid", at=((X0 + X1) / 2, D_ / 2 - .012, cut))
    q = lambda r, d: rounded(X1 - X0 - d, D_ - .016 - d, r, 6)         # noqa: E731
    L.m = T(0, -(D_ / 2 - .012), 0)
    L.loft([[(x, y, z) for x, y in l] for l, z in ((q(.02, 0), .002), (q(.02, 0), H - cut - .026), (q(.02, .012), H - cut - .018))], white)
    L.loft([[(x, y, z) for x, y in l] for l, z in ((q(.03, .150), -.042), (q(.03, .126), -.036), (q(.03, .126), .003))], foam_)
    for x in (-1,):
        for y in (-1, 1):
            casting(L, b, fr, -(X1 - X0) / 2 - .008, y * D_ / 2, H - cut, True)
            L.prism(rounded(w - .004, w - .004, .008, 3), H - cut - b.cast, fr, T(-(X1 - X0) / 2 - .008 + w / 2, y * (D_ / 2 - w / 2), .002), .001, 1)
    ring = [(x, y, .0) for x, y in q(.03, .060)]
    body.tube([(x + (X0 + X1) / 2, y, cut - .001) for x, y, _ in ring], .0045, dark, 8, closed=True)
    u = (X1 + W / 2 - .008) / 2                                        # the cooler
    uw = W / 2 - .008 - X1
    body.box((uw - .004, D_ - .016, H - .020), (u, 0, H / 2), dark, .008, 3)
    for k in range(13):
        body.box((uw - .060, .006, .006), (u - .005, -D_ / 2 + .007, .075 + k * .018), fr, .0015, 1)
        for y in (-1, 1):
            body.box((.005, .17, .006), (W / 2 - .0085, y * .120, .075 + k * .018), fr, .0015, 1)
    body.box((uw - .030, .010, .150), (u, -D_ / 2 + .0095, .425), blue, .004, 2)
    scr = mat("screen", (.004, .012, .018), rough=.16, label="Screen", glow=.0)
    body.faces([(u - .043, -D_ / 2 + .0042, .410), (u + .043, -D_ / 2 + .0042, .410), (u + .043, -D_ / 2 + .0042, .480), (u - .043, -D_ / 2 + .0042, .480)], [(0, 1, 2, 3)], scr)
    body.cyl((u - .030, -D_ / 2 + .008, .378), (u - .030, -D_ / 2 + .0015, .378), .008, fr)
    body.cyl((u + .025, -D_ / 2 + .008, .378), (u + .025, -D_ / 2 + .0035, .378), .0045, mat("light", (.1, .75, 1.0), glow=3, label="Light_Cold"), seg=20)
    for x in (-.28, .02):
        body.box((.042, .010, .050), (x, -D_ / 2 + .006, cut - .032), s, .002, 2)
        L.box((.034, .008, .026), (x - (X0 + X1) / 2, -D_ / 2 + .005, .016), s, .002, 2)
    for x in (-.28, .02):
        body.cyl((x - .03, D_ / 2 - .007, cut), (x + .03, D_ / 2 - .007, cut), .006, s)
    body.box((.006, .15, .030), (-W / 2 + .006, 0, .40), dark, .002, 2)
    body.handle((-W / 2 + .009, -.06, .42), (-W / 2 + .009, .06, .42), .008, .0045, s, None, (-1, 0, 0))
    decal(body, "sign:cold:blue", (-.25, -D_ / 2 + .008, .27), -Y, Z, .17, .17, .01, worn=.4)
    decal(body, "label:none:44:white:ink", (.045, -D_ / 2 + .008, .185), -Y, Z, .20, .112, .01, worn=.3)
    decal(body, "band:blue", ((X0 + X1) / 2, -D_ / 2 + .008, .085), -Y, Z, X1 - X0 - .01, .030, .01, worn=.5)
    clip("Open", L, "rotation_euler", [(0, (0, 0, 0)), (.3, (-4, 0, 0)), (1.3, (-102, 0, 0))])
    collide((W - .01, D_ - .01, cut), (0, 0, cut / 2))
    collide((X1 - X0, D_ - .016, H - cut - .01), (0, -(D_ / 2 - .012), (H - cut) / 2), L)
    collide((uw, D_ - .016, H - .01), (u, 0, H / 2))
    ends(b)
    mark("Load_01", ((X0 + X1) / 2, 0, .08))
    tag(1, body, .045, .310)
    tag(2, body, -.045, .310, 1)
    return [(body, "Screen")]


def crate_fragile():
    """Medium: a tray that hangs on springs in an open frame, so that no knock reaches what lies in it."""
    b = Box("m")
    W, D_, H, w = b.W, b.D, b.H, b.post
    Asset("crate_fragile", OUT, 4096, .4, .3, 93)
    fr, s = mat("paint", (.62, .22, .025), rough=.42, chip=2.2), steel()
    shell, foam_, dark = mat("plastic", (.090, .094, .100), rough=.5), mat("foam", (.085, .090, .10)), rubber()
    body = Part("Body")
    frame(body, b, fr)
    body.box((W - .09, D_ - .09, .010), (0, 0, .034), s, .002, 1)
    w2, d2, z0, z1 = W - .190, D_ - .190, .135, .400
    c = Part("Case")
    c.slab(rounded(w2, d2, .035, 7), [rounded(w2 - .030, d2 - .030, .026, 6)], z1 - z0, shell, z1 - z0 - .016, at=(0, 0, z0))
    c.slab(rounded(w2 - .0304, d2 - .0304, .0258, 6), [rounded(w2 - .040, d2 - .040, .021, 6)], z1 - z0 - .022, foam_, z1 - z0 - .034, at=(0, 0, z0 + .016))
    for z in (z0 + .045, z1 - .030):
        c.loft([[(x, y, z + dz) for x, y in rounded(w2 + q, d2 + q, .036, 7)] for dz, q in ((-.014, -.001), (-.010, .010), (.010, .010), (.014, -.001))], shell, cap=False)
    L = Part("Lid", c, at=(0, d2 / 2, z1 + .002))
    L.m = T(0, -d2 / 2, 0)
    L.loft([[(x, y, z) for x, y in rounded(w2 + q, d2 + q, .035, 7)] for z, q in ((0, 0), (.040, 0), (.052, -.010), (.056, -.030))], shell)
    L.loft([[(x, y, z) for x, y in rounded(w2 - .036, d2 - .036, .024, 6)] for z in (-.022, .002)], foam_)
    for x in (-.17, .17):
        c.box((.044, .012, .046), (x, -d2 / 2 - .004, z1 - .028), s, .003, 2)
        L.box((.034, .010, .026), (x, -d2 / 2 - .004, .016), s, .002, 2)
        c.cyl((x - .03, d2 / 2 + .003, z1 + .001), (x + .03, d2 / 2 + .003, z1 + .001), .006, s)
    for x in (-1, 1):                                                  # eight coils of wire rope
        for y in (-1, 1):
            for z, up in ((z0 + .012, 1), (z1 - .012, -1)):
                a = Vector((x * (W / 2 - w * .9), y * (D_ / 2 - w * .9), z + (-.055 if up > 0 else .055)))
                q = Vector((x * (w2 / 2 - .004), y * (d2 / 2 - .004), z))
                n = 9
                m = along(a, q)
                L_ = (q - a).length
                r = .019
                body.tube([m @ Vector((r * math.cos(t), r * math.sin(t), L_ * t / (TAU * n))) for t in [TAU * n * i / 130 for i in range(131)]], .0028, s, 6)
                body.cyl(a - (q - a).normalized() * .010, a + (q - a).normalized() * .006, .023, dark, seg=20)
                body.cyl(q - (q - a).normalized() * .006, q + (q - a).normalized() * .004, .023, dark, seg=20)
    decal(c, "sign:fragile:pale", (-.215, -d2 / 2 - .004, .262), -Y, Z, .105, .105, .012, worn=.3)
    decal(c, "sign:up:pale", (-.085, -d2 / 2 - .004, .262), -Y, Z, .105, .105, .012, worn=.3)
    clip("Open", L, "rotation_euler", [(0, (0, 0, 0)), (1.1, (-82, 0, 0))])
    for x in (-1, 1):
        for y in (-1, 1):
            collide((w, w, H), (x * (W / 2 - w / 2), y * (D_ / 2 - w / 2), H / 2))
    collide((W, D_, .045), (0, 0, .0225))
    collide((w2, d2, z1 - z0), (0, 0, (z0 + z1) / 2))
    collide((w2, d2, .055), (0, -d2 / 2, .0275), L)
    ends(b)
    mark("Load_01", (0, 0, z0 + .0285))
    tag(1, c, .135, .262)
    tag(2, c, -.135, .262, 1)


def crate_live():
    """Large: for an animal or rooted plants. Air comes in through a grille that no paw fits through, water stays level, and a lamp follows its day."""
    b = Box("l")
    W, D_, H, w = b.W, b.D, b.H, b.post
    Asset("crate_live", OUT, 4096, .45, .35, 95)
    fr, pan, s = mat("paint", (.060, .135, .090), rough=.46, chip=2.4), mat("plastic", (.36, .37, .34), rough=.5), steel()
    dark, soil = rubber(), mat("grainy", (.075, .050, .030), size=5, tones=(.030, .020, .012), rough=.95)
    body = Part("Body")
    frame(body, b, fr)
    x0, x1, y0, y1, z0, z1 = -W / 2 + .035, W / 2 - .035, -D_ / 2 + .035, D_ / 2 - .035, .055, H - .055
    wide, deep = x1 - x0, y1 - y0
    body.slab(rounded(wide, deep, .03, 5), [rounded(wide - .03, deep - .03, .02, 5)], .16, pan, .145, at=(0, 0, z0))
    body.solid(lambda P: P[:, 2] - .165 - .012 * noise.fbm(P / .15, 1, 3, 4), (-wide / 2 + .018, -deep / 2 + .018, .12), (wide / 2 - .018, deep / 2 - .018, .20), .014, soil)
    body.box((wide, deep, .090), (0, 0, z1 - .045), pan, .010, 3)
    body.box((wide, .016, z1 - z0 - .2), (0, y1 - .008, (z0 + z1) / 2 + .03), pan, .003, 2)
    body.box((.55, .07, .012), (0, 0, z1 - .094), s, .003, 2)
    body.box((.52, .045, .005), (0, 0, z1 - .101), mat("light", (1.0, .82, .58), glow=4, label="Light_Day"), .002, 1)
    for s_ in (-1, 1):                                                 # ends: a grille of round bars
        x = s_ * (wide / 2 - .010)
        for k in range(25):
            y = y0 + .030 + k * (deep - .06) / 24
            body.cyl((x, y, z0 + .15), (x, y, z1 - .08), .0032, s, seg=8)
        for z in (.38, .56):
            body.cyl((x, y0 + .01, z), (x, y1 - .01, z), .0045, s, seg=10)
    d = Part("Door", at=(x0 + .012, y0 + .008, (z0 + z1) / 2 + .035))
    dw, dh = wide - .024, z1 - z0 - .250
    d.m = T(dw / 2, 0, 0)
    o, i = rounded(dw, dh, .016, 4), rounded(dw - .080, dh - .080, .012, 4)
    mm = R(90, "X")
    d.loft([[(x, y, z) for x, y in q] for q, z in ((o, -.012), (o, .012), (i, .012), (i, -.012), (o, -.012))], fr, cap=False, at=mm)
    for k in range(35):
        x = -dw / 2 + .052 + k * (dw - .104) / 34
        d.cyl((x, 0, -dh / 2 + .036), (x, 0, dh / 2 - .036), .0032, s, seg=8)
    d.cyl((-dw / 2 + .03, 0, 0), (dw / 2 - .03, 0, 0), .0045, s, seg=10)
    for z in (-dh * .32, dh * .32):
        d.cyl((-dw / 2, -.010, z - .035), (-dw / 2, -.010, z + .035), .008, s)
    for z in (-.10, .10):                                              # two bolts, so that a clever animal needs help
        d.cyl((dw / 2 - .085, -.018, z), (dw / 2 + .004, -.018, z), .0065, s)
        d.box((.030, .016, .030), (dw / 2 - .055, -.016, z), dark, .004, 2)
        d.cyl((dw / 2 - .075, -.018, z), (dw / 2 - .075, -.036, z), .005, s)
    body.cyl((x1 - .10, y0 - .010, z0 + .11), (x1 - .10, y0 + .03, z0 + .11), .018, s)     # water from outside
    body.cyl((x1 - .10, y0 - .022, z0 + .11), (x1 - .10, y0 - .008, z0 + .11), .024, mat("paint", (.035, .16, .30)))
    body.lathe([(.0, .0), (.075, .0), (.085, .034), (.081, .034), (.070, .006), (0, .006)], s, T(x1 - .13, y0 + .13, .165), 40)
    body.lathe([(.0, .022), (.0775, .022)], mat("glass", (.55, .70, .75), rough=.03, alpha=.35, label="Water"), T(x1 - .13, y0 + .13, .165), 40, cap=False)
    decal(body, "sign:up:ink", (-.22, y0, z0 + .080), -Y, Z, .10, .10, .012, worn=.3)
    clip("Open", d, "rotation_euler", [(0, (0, 0, 0)), (.3, (0, 0, -3)), (1.5, (0, 0, -115))])
    collide((W, D_, .17), (0, 0, .085))
    collide((W, D_, .11), (0, 0, H - .055))
    collide((W, .05, H), (0, D_ / 2 - .025, H / 2))
    for s_ in (-1, 1):
        collide((.05, D_, H), (s_ * (W / 2 - .025), 0, H / 2))
    collide((dw, .03, dh), (dw / 2, 0, 0), d)
    ends(b)
    mark("Load_01", (0, 0, .17))
    tag(1, body, .02, z0 + .078)
    tag(2, body, 0, H * .7, 1)


def crate_dangerous():
    """Medium: a steel drum in a cage. Its lid is screwed down by eight bolts, and its wall is thick enough to matter."""
    b = Box("m")
    W, D_, H, w = b.W, b.D, b.H, b.post
    Asset("crate_dangerous", OUT, 4096, .6, .45, 97)
    fr, yl, s = mat("paint", (.030, .031, .033), rough=.5, chip=2.6), mat("paint", (.62, .42, .025), rough=.44, chip=2.6), steel(rough=.36)
    lead, dark = mat("metal", (.20, .205, .215), rough=.48, tarnish=.6), rubber()
    body = Part("Body")
    frame(body, b, fr)
    r, z0, z1 = .245, .050, H - .150
    body.box((W - .07, D_ - .07, .012), (0, 0, .040), fr, .002, 1)
    body.lathe([(0, z0), (r - .012, z0), (r, z0 + .012), (r, .165), (r + .010, .172), (r + .010, .188), (r, .195), (r, .330), (r + .010, .337), (r + .010, .353), (r, .360), (r, z1 - .030), (r + .024, z1 - .026), (r + .026, z1 - .004), (r + .022, z1), (r - .060, z1), (r - .064, z1 - .004), (r - .064, z0 + .075), (0, z0 + .070)],
               [yl] * 11 + [s, s, s, lead, lead, lead, lead], seg=96)
    for k in range(8):                                                 # struts hold it to the posts, low and high, clear of what is printed on it
        p = Vector(((W / 2 - w * .7) * (1 if k % 4 in (0, 3) else -1), (D_ / 2 - w * .7) * (1 if k % 4 < 2 else -1), 0))
        z, n = (.115, .398)[k // 4], p.normalized()
        q = n * (r - .004)
        body.box(((p - q).length, .034, .012), T(*((p + q) / 2 + Vector((0, 0, z)))) @ Matrix.Rotation(math.atan2(n.y, n.x), 4, "Z"), fr, .003, 2)
        body.box((.010, .070, .060), T(*(n * (r + .004) + Vector((0, 0, z)))) @ Matrix.Rotation(math.atan2(n.y, n.x), 4, "Z"), fr, .003, 2)
    L = Part("Lid", at=(0, 0, z1 + .001))
    L.lathe([(0, -.050), (r - .070, -.050), (r - .067, -.046), (r - .067, 0), (r + .018, 0), (r + .022, .004), (r + .022, .020), (r + .016, .026), (r - .045, .030), (r - .060, .046), (0, .050)], [lead, lead, lead] + [s] * 2 + [yl] * 5 + [yl], seg=96)
    for k in range(8):
        a = TAU * (k + .5) / 8
        L.bolt((math.cos(a) * (r - .008), math.sin(a) * (r - .008), .024), Z, .0105, s, "hex", .012)
    L.handle((-.055, 0, .047), (.055, 0, .047), .030, .0075, s, s)
    L.cyl((0, .120, .045), (0, .120, .062), .020, s)                   # a gauge that shows whether anything leaks
    L.cyl((0, .120, .060), (0, .120, .064), .017, mat("light", (.25, .85, .20), glow=1.6, label="Light_Tight"), seg=28)
    for a, print_ in ((-90 - 28, "label:none:63:pale:ink"), (-90 + 28, "num:3-0771:ink")):
        t = math.radians(a)
        decal(body, print_, (r * math.cos(t), r * math.sin(t), .262), (math.cos(t), math.sin(t), 0), Z, .135, .075 if a < -90 else .034, .05, worn=.4)
    for s_ in (-1, 1):                                                 # what is in it, and what it does to you, stands on its tag
        board(body, 0, H - .104, s_, D_ / 2 - .010, fr)
    for s_ in (-1, 1):
        decal(body, "stripes:yellow:ink:16", (0, s_ * (D_ / 2 - w * .09), H - b.cast / 2 - .002), (0, s_, 0), Z, W - 2 * w - .02, b.cast * .70, .02, worn=.6)
    clip("Open", L, "location", [(0, (0, 0, z1 + .001)), (.9, (0, 0, z1 + .120)), (1.8, (0, 0, z1 + .340))])
    for x in (-1, 1):
        for y in (-1, 1):
            collide((w, w, H), (x * (W / 2 - w / 2), y * (D_ / 2 - w / 2), H / 2))
    collide((W, D_, .046), (0, 0, .023))
    hull([((r + .02) * math.cos(TAU * k / 16), (r + .02) * math.sin(TAU * k / 16), z) for k in range(16) for z in (z0, z1)])
    hull([((r + .02) * math.cos(TAU * k / 16), (r + .02) * math.sin(TAU * k / 16), z) for k in range(16) for z in (0, .05)], L)
    ends(b)
    mark("Load_01", (0, 0, z0 + .075))
    tag(1, body, 0, H - .104)
    tag(2, body, 0, H - .104, 1)


def tank_liquid():
    """Large: 600 liters in a clear-walled tank, so that the level can be seen, on the same frame as a crate."""
    b = Box("l")
    W, D_, H, w = b.W, b.D, b.H, b.post
    Asset("tank_liquid", OUT, 4096, .45, .35, 99)
    fr, s, dark = mat("paint", (.19, .20, .21), rough=.46, chip=2.4), steel(), rubber()
    poly, blue = mat("plastic", (.60, .62, .60), rough=.36, grain=.4), mat("paint", (.035, .16, .30), rough=.42)
    body = Part("Body")
    frame(body, b, fr)
    bw, bd, z0, z1 = W - .11, D_ - .11, .075, H - .085
    body.box((W - .08, D_ - .08, .014), (0, 0, .0556), s, .002, 1)   # its underside clears the corner blocks
    for x in (-.36, 0, .36):
        body.box((.07, D_ - .10, .030), (x, 0, .034), fr, .004, 2)
    o = lambda q: rounded(bw - q, bd - q, .075, 9)                     # noqa: E731
    lv = z0 + (z1 - z0) * .72
    rows, z = [(z0, .06), (z0 + .020, .012), (z0 + .035, 0)], z0 + .06
    while z < z1 - .10:
        rows += [(z, 0), (z + .012, .012), (z + .030, .012), (z + .042, 0)]
        z += .135
    rows += [(z1 - .035, 0), (z1 - .018, .012), (z1, .06)]
    body.loft([[(x, y, h) for x, y in o(q)] for h, q in rows], poly)
    gw = .050                                                          # the strip that shows the level
    yg = -bd / 2
    gl = mat("glass", (.62, .72, .74), rough=.05, alpha=.30, label="Glass_Gauge")
    liq = mat("glass", (.06, .22, .30), rough=.05, alpha=.85, label="Liquid")
    body.box((gw + .020, .012, z1 - z0 - .12), (.40, yg - .005, (z0 + z1) / 2), fr, .004, 2)
    body.box((gw - .004, .0012, z1 - z0 - .16), (.40, yg - .0116, (z0 + z1) / 2), mat("plastic", (.72, .73, .71), rough=.5), 0)
    body.box((gw * .36, .0046, lv - z0 - .083), (.40, yg - .0137, (lv + z0 + .083) / 2), liq, .001, 1)
    body.cyl((.40, yg - .0146, z0 + .076), (.40, yg - .0146, z1 - .076), .0125, gl, seg=20)
    for k in range(13):
        body.box((.012 if k % 3 else .020, .0008, .0016), (.40 - gw / 2 + .012, yg - .0126, z0 + .10 + k * (z1 - z0 - .20) / 12), dark, 0)
    body.cyl((-.18, 0, z1 - .004), (-.18, 0, z1 + .018), .105, poly, hole=.088)
    L = Part("Lid", at=(-.18, 0, z1 + .018))
    L.lathe([(0, .030), (.060, .030), (.098, .026), (.108, .018), (.108, .002), (.104, 0), (0, 0)], blue, seg=64)
    for k in range(18):
        a = TAU * k / 18
        L.box((.008, .014, .020), T(.108 * math.cos(a), .108 * math.sin(a), .011) @ Matrix.Rotation(a, 4, "Z"), blue, .002, 1)
    L.box((.130, .018, .014), (0, 0, .034), blue, .005, 2)
    v = (0, -D_ / 2 + .052, .150)                                      # the tap, behind the frame's line
    body.cyl((0, -bd / 2 + .01, .150), (0, -D_ / 2 + .020, .150), .034, s, hole=.024)
    body.cyl((0, -D_ / 2 + .030, .150), (0, -D_ / 2 + .006, .150), .044, blue, hole=.026)
    body.box((.060, .030, .060), (0, -D_ / 2 + .046, .150), s, .008, 3)
    body.cyl((0, -D_ / 2 + .046, .175), (0, -D_ / 2 + .046, .210), .009, s)
    h = Part("Tap", at=(0, -D_ / 2 + .046, .212))
    h.box((.120, .020, .010), (.045, 0, 0), mat("paint", (.60, .07, .03), rough=.4), .004, 2)
    for x in (-.37, 0, .37):                                           # bars that keep it from bulging
        for y in (-1, 1):
            if x or y > 0:
                body.cyl((x, y * (D_ / 2 - .024), b.cast * .8), (x, y * (D_ / 2 - .024), H - b.cast * .8), .008, s, seg=14)
    for z in (.33, .60):
        for y in (-1, 1):
            body.cyl((-W / 2 + w * .7, y * (D_ / 2 - .024), z), (W / 2 - w * .7, y * (D_ / 2 - .024), z), .008, s, seg=14)
        for x in (-1, 1):
            body.cyl((x * (W / 2 - .024), -D_ / 2 + w * .7, z), (x * (W / 2 - .024), D_ / 2 - w * .7, z), .008, s, seg=14)
    body.box((.27, .004, .28), (-.20, -D_ / 2 + .0125, .465), s, .001, 1)
    decal(body, "label:none:71:white:ink", (-.20, -D_ / 2 + .0105, .410), -Y, Z, .25, .15, .006, worn=.3)
    body.box((.27, .004, .28), (.20, D_ / 2 - .0125, .465), s, .001, 1)
    clip("Open", L, "location", [(0, (-.18, 0, z1 + .018)), (.6, (-.18, 0, z1 + .085)), (1.3, (.10, 0, z1 + .100))])
    clip("Pour", h, "rotation_euler", [(0, (0, 0, 0)), (.5, (0, 0, -90))])
    collide((W, D_, H), (0, 0, H / 2))
    ends(b)
    tag(1, body, -.20, .535)
    tag(2, body, .20, .535, 1)
    mark("Interact_02", (0, -D_ / 2, .150), (0, -1, 0))
    mark("Flow_01", (0, -D_ / 2 + .004, .150), (0, -1, 0))


def tank_gas():
    """Large: six bottles of pressed gas in one rack, on one line with one valve."""
    b = Box("l")
    W, D_, H, w = b.W, b.D, b.H, b.post
    Asset("tank_gas", OUT, 4096, .55, .4, 101)
    fr, s, dark = mat("paint", (.19, .20, .21), rough=.46, chip=2.6), steel(), rubber()
    br, red = mat("metal", BRASS, rough=.3, tarnish=.5), mat("paint", (.50, .045, .020), rough=.4)
    tank = mat("paint", (.50, .53, .54), rough=.34, chip=2.4)
    col = mat("paint", (.07, .28, .22), rough=.38, chip=2.4)
    body = Part("Body")
    frame(body, b, fr)
    body.box((W - .08, D_ - .08, .014), (0, 0, .054), s, .002, 1)
    r, z0, z1 = .155, .062, H - .215
    at = [(x, y) for y in (-.175, .175) for x in (-.345, 0, .345)]
    for k, (x, y) in enumerate(at):
        dome = [(r * math.cos(a), z1 - r * .62 + r * .62 * math.sin(a)) for a in [math.pi / 2 * i / 10 for i in range(9)]]
        body.lathe([(0, z0 + .010), (r - .030, z0), (r - .010, z0 + .006), (r, z0 + .022), (r, z1 - r * .62 - .060)], tank, T(x, y, 0), 64, cap=False)
        body.lathe([(r, z1 - r * .62 - .060)] + dome + [(.036, z1 + .006), (.036, z1 + .024), (.030, z1 + .028), (0, z1 + .028)], [col] * (len(dome)) + [s] * 4, T(x, y, 0), 64)
        body.cyl((x, y, z1 + .026), (x, y, z1 + .070), .015, br)
        body.cyl((x, y, z1 + .066), (x, y, z1 + .082), .026, br, seg=12)
    for z in (.215, .485):                                             # clamps
        for y in (-1, 1):
            body.box((W - 2 * w + .01, .010, .042), (0, y * (D_ / 2 - .019), z), fr, .003, 2)
            for x in (-.1725, .1725):
                body.cyl((x, y * (D_ / 2 - .022), z), (x, y * .02, z), .007, s, seg=12)
                body.bolt((x, y * (D_ / 2 - .014), z), (0, y, 0), .0105, s, "hex", .008)
    zp = z1 + .060
    for y in (-.175, .175):
        body.cyl((-.345, y, zp), (.345, y, zp), .0085, br, seg=14)
    body.tube(curve([(.345, .175, zp), (.44, .17, zp), (.47, .13, zp), (.47, -.13, zp), (.455, -.20, zp - .01), (.44, -.26, zp - .02), (.44, -.335, zp - .02)], 6), .0085, br, 12)
    body.cyl((.345, -.175, zp), (.47, -.175, zp), .0085, br, seg=14)
    body.box((.050, .060, .050), (.44, -.335, zp - .02), br, .010, 3)
    body.cyl((.44, -.360, zp - .02), (.44, -.392, zp - .02), .018, br, hole=.010)
    body.cyl((.44, -.335, zp), (.44, -.335, zp + .026), .007, s)
    v = Part("Lid", at=(.44, -.335, zp + .030))
    v.tube([(.036 * math.cos(TAU * k / 32), .036 * math.sin(TAU * k / 32), 0) for k in range(32)], .0055, red, 10, closed=True)
    for k in range(3):
        v.cyl((0, 0, 0), (.036 * math.cos(TAU * k / 3), .036 * math.sin(TAU * k / 3), 0), .0035, red, seg=10)
    v.cyl((0, 0, -.006), (0, 0, .008), .010, red)
    v.ob.name = v.name = "Valve"
    body.cyl((.33, -.335, zp - .02), (.33, -.352, zp - .02), .034, s)   # a pressure gauge
    body.cyl((.33, -.351, zp - .02), (.33, -.3535, zp - .02), .030, mat("plastic", (.72, .73, .71), rough=.4), seg=40)
    body.box((.0022, .0010, .022), T(.33, -.3545, zp - .02) @ R(38, "Y") @ T(0, 0, .009), red, 0)
    body.cyl((.33, -.335, zp - .02), (.44, -.335, zp - .02), .006, br)
    for y in (-1, 1):
        body.box((.43, .004, .17), (y * .19, y * (D_ / 2 - .0125), .350), s, .001, 1)
    decal(body, "label:none:77:white:ink", (-.31, -D_ / 2 + .0105, .350), -Y, Z, .175, .11, .006, worn=.3)
    clip("Open", v, "rotation_euler", [(0, (0, 0, 0)), (.5, (0, 0, 120)), (1.0, (0, 0, 240)), (1.5, (0, 0, 360))], linear=True)
    collide((W, D_, H), (0, 0, H / 2))
    touched(W, D_, H, None, [], 1.1)
    mark("Stack_01", (0, 0, H))
    mark("Interact_01", (.44, -D_ / 2, zp), (0, -1, 0))
    mark("Flow_01", (.44, -.394, zp - .02), (0, -1, 0))
    tag(1, body, -.100, .345)
    tag(2, body, .19, .345, 1)


def make(n):
    global OUT
    OUT = os.path.join(HERE, "containers", n + ".glb")
    screens = ()
    if n in SPECIAL:
        screens = globals()[n]() or ()
    else:
        who, _, size = n.split("_")
        crate_xl(n, who) if size == "xl" else crate(n, who, size)
    kit.finish(screens)


if __name__ == "__main__":
    kit.build([a for a in sys.argv if a in ALL] or ALL, make)
