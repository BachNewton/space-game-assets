"""What the rooms of the Long Winter share: shells that fit into the hull, things of felt, wood, cord and paper, seats, desks, panes, lamps, collision and the export.

A room's script says  from room import *  and builds in the ship's own coordinates, so Ship_Origin stands at 0. Words for the look: form.py.
The colors: frost white and slate carry the room, wood only where hands lie, coral red only where somebody must find something.
"""
import json
import os
import random  # noqa: F401
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import form  # noqa: E402
from form import *  # noqa: E402,F403
from form import HERE, ROOT, T, bmesh, bpy, math  # noqa: E402,F401
import glass  # noqa: E402
import numpy as np  # noqa: E402
import room_lamps  # noqa: E402
import solid_room  # noqa: E402

V = Vector  # noqa: F405
IN, THICK = T + .03, .15                              # how far the lining of a room lies below the ship's skin, and how thick it is
TIDY = add("Frost-white paint", (.52, .535, .55), 0, .55, look="painted")  # noqa: F405
SLATE_IN = add("Slate paint", (.085, .10, .125), .1, .5, look="painted")  # noqa: F405
BAFFLE = add("Grey felt", (.20, .225, .255), 0, .95, look="carpet", relief=1.3)  # noqa: F405
DARKFELT = add("Dark felt", (.075, .08, .092), 0, .95, look="carpet", relief=.8)  # noqa: F405
NEWWOOD = add("New wood", (.46, .33, .205), 0, .5, look="wood")  # noqa: F405
WORNWOOD = add("Old wood", (.17, .125, .09), 0, .62, look="wood", relief=1.5)  # noqa: F405
BLUEWOOL = add("Slate wool", (.10, .13, .175), 0, .95, look="knit")  # noqa: F405
OCHRE = add("Ochre wool", (.38, .25, .08), 0, .95, look="knit")  # noqa: F405
ENAMEL = add("White enamel", (.62, .62, .59), 0, .22)  # noqa: F405
RUBBER = add("Black rubber", (.02, .021, .023), 0, .7)  # noqa: F405
INK = add("Ink", (.035, .04, .06), 0, .8)  # noqa: F405
STEAM = add("Steam", (.9, .92, .95), 0, 1, alpha=.05)  # noqa: F405
EMERGENCY = add("Emergency light", (.70, .84, 1), 0, .5, .11, (.70, .84, 1))  # noqa: F405
LINE = add("Signal light", (1, .55, .30), 0, .5, 1.2, (1, .50, .24))  # noqa: F405
M = MATS  # noqa: F405
PICTURES, CLIPS = {}, {}


# ---------------------------------------------------------------- pictures of instruments on one sheet
def sheet(keys, size=2048):
    """Puts pictures of ui/instruments on one sheet and makes the material Displays. keys: {id: (x, y, w, h)} in shares of the sheet."""
    path = os.path.join(bpy.app.tempdir, "panes.jpg")
    code = ("import sys, json; from PIL import Image; keys, size, root, path = json.loads(sys.argv[1]); out = Image.new('RGB', (size, size))\n"
            "for k, (x, y, w, h) in keys.items():\n"
            "    im = Image.open(f'{root}/ui/instruments/{k}.png').convert('RGB')\n"
            "    out.paste(im.resize((int(w * size), int(h * size)), Image.LANCZOS), (int(x * size), int(y * size)))\n"
            "out.save(path, quality=92)")
    subprocess.run(["python", "-c", code, json.dumps([keys, size, ROOT, path])], check=True)           # Blender's own Python has no Pillow
    img = bpy.data.images.load(path)
    img.pack()
    k = add("Displays", (.006, .008, .010), 0, .16, 1.3)  # noqa: F405
    nt = M[k].node_tree
    t = nt.nodes.new("ShaderNodeTexImage")
    t.image = img
    nt.links.new(t.outputs[0], nt.nodes["Principled BSDF"].inputs["Emission Color"])
    PICTURES.update(keys)
    globals()["DISPLAYS"] = form.DISPLAYS = k
    return k


def shows(u, v):
    v = 1 - v
    return next(k for k, (x, y, w, h) in PICTURES.items() if x <= u <= x + w and y <= v <= y + h)


def pane(bm, m, w, h, key, frame=None):
    """A pane that shows an instrument: m is its middle, Z toward the eyes, Y up. It lies in a rounded frame."""
    rbox(bm, (0, 0, -.045), (w + .05, h + .05, .04), FRAME if frame is None else frame, m=m, soft=.012)
    uv = bm.loops.layers.uv.get("UVMap") or bm.loops.layers.uv.new("UVMap")
    given = bm.faces.layers.int.get("placed") or bm.faces.layers.int.new("placed")
    x, y, a, b = PICTURES[key]
    lift = -.005 + layers.step(2)
    f = bm.faces.new([bm.verts.new(m @ V((sx * w / 2, sy * h / 2, lift))) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
    f.material_index, f[given] = form.DISPLAYS, 1
    e = .002
    for l, (s, t) in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
        l[uv].uv = (x + e + (a - 2 * e) * s, 1 - (y + b) + e + (b - 2 * e) * t)


# ---------------------------------------------------------------- the shell
class Shell:
    """The inside of a hull: its outline, cut off at the floor, with walls THICK away from the room. Sides are found by the way they look."""

    def __init__(self, outline, floor, bow, stern):
        o = clip(shrink(outline, IN - THICK), 0, -1, -(floor - THICK))
        form.T = THICK
        self.b = Body(o, (lambda x, z: bow(x, z) - THICK) if callable(bow) else bow - THICK, stern + THICK)
        form.T = T
        self.floor, self.i = floor, self.b.i

    def side(self, angle):
        """The wall whose outside looks toward `angle` degrees: 0 port, 90 up."""
        want = V((math.cos(math.radians(angle)), 0, math.sin(math.radians(angle))))
        return max(range(len(self.b.o)), key=lambda k: self.b.side(k)[2].dot(want))

    def build(self, windows, bow_holes=(), stern_holes=(), wall=None, floor=None, roof=None, glass_=None):
        """windows: (angle, y0, y1, z0, z1). Holes in the ends are outlines (x, z). Returns the mesh."""
        form.T = THICK
        bm = self.b.build([(self.side(a), *q) for a, *q in windows], list(bow_holes), TIDY if wall is None else wall, TIDY if wall is None else wall, stern=False, open_holes=list(bow_holes) if glass_ is None else ())
        form.T = T
        for f in bm.faces[:]:
            if f.material_index == GLASS and glass_ is None:
                bm.faces.remove(f)
        y = self.b.stern
        plate(bm, lambda x, z, d: V((x, y - d, z)), self.b.o, self.b.i, list(stern_holes), THICK, V((0, 1, 0)), TIDY if wall is None else wall, TIDY if wall is None else wall, None, FRAME)
        for f in bm.faces:
            f.normal_update()
            if f.normal.z > .9 and f.calc_center_median().z < self.floor + .01 and f.calc_center_median().z > self.floor - .02:
                f.material_index = METAL if floor is None else floor
            elif f.normal.z < -.9 and f.calc_center_median().z > self.floor + 2:
                f.material_index = SLATE_IN if roof is None else roof
        return bm

    def on(self, angle, y, z, off=0.0):
        """A frame on a wall: Y up along it, Z into the room, X to the right of whoever looks at it."""
        k = self.side(angle)
        a, b = V((self.i[k][0], 0, self.i[k][1])), V((self.i[(k + 1) % len(self.i)][0], 0, self.i[(k + 1) % len(self.i)][1]))
        t = (b - a).normalized()
        n = -V((t.z, 0, -t.x))
        up = t if t.z > 0 or (abs(t.z) < 1e-6 and t.x > 0) else -t
        p = a + t * ((z - a.z) / t.z if abs(t.z) > 1e-6 else 0) + V((0, y, 0)) + n * off
        return Matrix.Translation(p) @ Matrix((up.cross(n), up, n)).transposed().to_4x4()

    def half(self, z):
        """Half the room's width at a height."""
        return max(x for x, _ in clip(clip(self.i, 0, 1, z + .005), 0, -1, -(z - .005)))

    def steep(self, angle):
        """Meters along the wall for each meter of height."""
        m = self.on(angle, 0, self.floor + 1)
        return 1 / max(abs(m.col[1].z), .01)

    def collide(self, root, windows=True, skip=()):
        """One box for each wall, as thick as the wall. skip: angles that are made by hand."""
        o, i = self.b.o, self.b.i
        ends = [(self.b.bow(*o[k]), self.b.stern) for k in range(len(o))]
        for k in range(len(o)):
            q = (k + 1) % len(o)
            if any(self.side(a) == k for a in skip):
                continue
            kit.collider(f"Collision_Shell_{k + 1:02d}", root, [(x, y, z) for e, r in ((k, o), (q, o), (k, i), (q, i)) for (x, z) in (r[e],) for y in ends[e]])


def edge_frame(bm, m, w, h, mat, wide=.07, high=.05, soft=.012):
    """A frame round an opening in a wall: m is the middle of the opening."""
    for s in (-1, 1):
        rbox(bm, (s * (w + wide) / 2, 0, -.01), (wide, h + wide * 2, high), mat, m=m, soft=soft)
        rbox(bm, (0, s * (h + wide) / 2, -.01), (w + .004, wide, high - .004), mat, m=m, soft=soft)


# ---------------------------------------------------------------- soft things
def dome(bm, m, w, l, h, mat, puff=.5, seed=0, n=10, crease=.006, round_=.06):
    """A cushion, a mattress or a folded layer: soft edges, a little crooked from use. m: the middle of its foot."""
    r = np.random.default_rng(seed)
    ph = r.uniform(0, 6.3, 6)
    rows = []
    for up in (1, 0):
        g = []
        for i in range(n + 1):
            for j in range(n + 1):
                u, v = -math.cos(math.pi * i / n), -math.cos(math.pi * j / n)
                edge = (1 - abs(u) ** 6) * (1 - abs(v) ** 6)
                x, y = u * w / 2 * (1 - round_ * abs(v) ** 8), v * l / 2 * (1 - round_ * abs(u) ** 8)
                wave = crease * (math.sin(x * 23 + ph[0] + 2 * math.sin(y * 9 + ph[1])) + math.sin(y * 27 + ph[2] + 2 * math.sin(x * 8 + ph[3])))
                z = h * (1 - puff / 2 + puff / 2 * (1 - u * u) * (1 - v * v)) * (.45 + .55 * edge ** .3) + wave * edge if up else h * .45 * (1 - edge ** .25)
                g.append(bm.verts.new(m @ V((x, y, z))))
        rows.append(g)
    N, fs = n + 1, []
    for up, g in zip((1, 0), rows):
        for i in range(n):
            for j in range(n):
                q = (g[i * N + j], g[(i + 1) * N + j], g[(i + 1) * N + j + 1], g[i * N + j + 1])
                fs.append(bm.faces.new(q if up else q[::-1]))
    ring = [i * N for i in range(N)] + [n * N + j for j in range(1, N)] + [i * N + n for i in range(n - 1, -1, -1)] + [j for j in range(n - 1, 0, -1)]
    for a, b in zip(ring, ring[1:] + ring[:1]):
        fs.append(bm.faces.new((rows[1][a], rows[1][b], rows[0][b], rows[0][a])))
    for f in fs:
        f.material_index = mat
    return fs


def folded(bm, m, w, l, h, mat, times=3, seed=0, hem=None):
    """A blanket folded `times` over: its front shows the folds, round and not quite even. w across, l deep, h high, front at -Y."""
    r = np.random.default_rng(seed)
    t, n = h / times, 7
    for k in range(times):
        dx, dy, s = r.normal(0, .006), r.normal(0, .008), 1 - .012 * k
        lo, hi = k * t, (k + 1) * t * .995
        loops = []
        for i in range(n + 1):
            x = (i / n - .5) * w * s + dx
            sag = -.012 * (1 - (2 * i / n - 1) ** 2) * k / max(times - 1, 1) + r.normal(0, .0025)
            p = [(l / 2 * s, lo), (-l / 2 * s + t * .5, lo)]
            p += [(-l / 2 * s + t * .5 - t * .5 * math.sin(a), (lo + hi) / 2 - (hi - lo) / 2 * math.cos(a)) for a in np.linspace(.35, math.pi - .35, 6)]
            p += [(-l / 2 * s + t * .5, hi), (0, hi + .003), (l / 2 * s, hi)]
            loops.append([m @ V((x, y + dy, z + sag)) for y, z in p])
        loft(bm, loops, [mat] * n, (mat, mat))
    if hem is not None:                               # a stripe woven into the top layer, which says whose it is
        rbox(bm, (0, -.01, h - .006), (w * .07, l * .94, .006 + layers.step(2)), hem, m=m @ Matrix.Translation((w * .36, 0, 0)), soft=.002)


def hanging(bm, top, w, l, mat, seed=0, sleeves=True, hood=False, thick=.11, lining=None, face=(0, -1, 0)):
    """A coat on a hook: top is the loop at its neck, face the way its front looks. Folds run down from the shoulders."""
    r, n, rows = np.random.default_rng(seed), 28, 9
    y = V(face).normalized()
    m = Matrix.Translation(top) @ Matrix((V((0, 0, 1)).cross(-y), -y, V((0, 0, 1)))).transposed().to_4x4()
    ph, loops = r.uniform(0, 6.3, 3), []
    for j in range(rows + 1):
        t = j / rows
        a = (.055 + (w / 2 - .055) * min(1, t * 5) ** .6) * (1 + .10 * t)
        b = (.05 + (thick / 2) * min(1, t * 4)) * (1 + .5 * t)
        q = []
        for i in range(n):
            c = math.tau * i / n
            k = 1 + .10 * t * math.sin(c * 7 + ph[0] + .6 * t) + .05 * t * math.sin(c * 11 + ph[1])
            q.append(m @ V((a * math.cos(c) * k, b * math.sin(c) * k - b * .9 - .02, -.03 - l * t ** 1.15 + .012 * math.sin(c * 3 + ph[2]) * t)))
        loops.append(q)
    loft(bm, loops, [mat] * rows, (mat, lining if lining is not None else mat))
    for s in (-1, 1) if sleeves else ():
        p = [(s * w * .40, -.05, -.10), (s * w * .52, -.065, -.28), (s * w * .55, -.085, -.48), (s * w * .53, -.10, -.66)]
        rings, rad = [], (.062, .068, .060, .056)
        for q, e in zip(p, rad):
            rings.append([m @ V((q[0] + e * .9 * math.cos(math.tau * i / 10), q[1] + e * math.sin(math.tau * i / 10), q[2])) for i in range(10)])
        loft(bm, rings, [mat] * 3, (mat, DARK))
    if hood:
        dome(bm, m @ Matrix.Translation((0, -.05, -.16)) @ Matrix.Rotation(math.radians(74), 4, "X"), .27, .24, .09, lining if lining is not None else mat, .8, seed, 8)


def boot(bm, m, mat, k=1.0, lean=0.0):
    """One boot, its toe toward -Y."""
    prof = ((.0, .052, .135, -.04), (.03, .050, .130, -.038), (.075, .046, .105, -.022), (.11, .045, .066, .012), (.17, .048, .060, .020), (.27, .055, .066, .018), (.285, .057, .068, .018))
    rings = [[m @ V(((a * math.cos(math.tau * i / 14) + lean * z) * k, (b * math.sin(math.tau * i / 14) + c) * k, z * k)) for i in range(14)] for z, a, b, c in prof]
    loft(bm, rings, [RUBBER, RUBBER, mat, mat, mat, CREAM], (RUBBER, DARK))


def boots(bm, m, mat, k=1.0, seed=0):
    r = random.Random(seed)
    for s in (-1, 1):
        boot(bm, m @ Matrix.Translation((s * .065 * k, r.uniform(-.02, .03), 0)) @ Matrix.Rotation(r.uniform(-.14, .14), 4, "Z"), mat, k, r.uniform(-.15, .15))


# ---------------------------------------------------------------- small things
def turned(bm, at, prof, mats, n=20, m=None):
    lathe(bm, (m or Matrix()) @ Matrix.Translation(at), prof, mats, n=n)


def mug(bm, at, mat, turn=0, full=True, k=1.0, m=None):
    """A mug with two handles, as hands that shake can hold it."""
    m = (m or Matrix()) @ Matrix.Translation(at) @ Matrix.Rotation(math.radians(turn), 4, "Z")
    lathe(bm, m, [(0, .034 * k), (.006, .038 * k), (.095 * k, .043 * k), (.097 * k, .039 * k), (.072 * k, .036 * k)], [mat] * 4, (None, LEATHER if full else mat), 18)
    for s in (-1, 1):
        pipe_run(bm, [m @ V((s * (.040 + d) * k, 0, z * k)) for d, z in ((-.003, .078), (.022, .076), (.029, .050), (.020, .026), (-.003, .022))], .0055 * k, mat, 6)


def kettle(bm, at, k=1.0, mat=None, turn=0):
    mat = SLATE_IN if mat is None else mat
    m = Matrix.Translation(at) @ Matrix.Rotation(math.radians(turn), 4, "Z")
    lathe(bm, m, [(0, .095 * k), (.015 * k, .105 * k), (.09 * k, .098 * k), (.14 * k, .060 * k), (.146 * k, .058 * k), (.158 * k, .02 * k), (.17 * k, .008 * k), (.185 * k, .014 * k)], [mat] * 7, (None, mat), 24)
    pipe_run(bm, [m @ V(p) * 1 for p in ((.09 * k, 0, .05 * k), (.135 * k, 0, .08 * k), (.165 * k, 0, .135 * k))], .014 * k, mat, 10)
    pipe_run(bm, [m @ V(p) for p in ((-.075 * k, 0, .12 * k), (-.07 * k, 0, .21 * k), (0, 0, .245 * k), (.07 * k, 0, .21 * k), (.075 * k, 0, .12 * k))], .007 * k, WOOD, 8)


def paper(bm, m, w=.21, h=.28, seed=0, sheets=1, lines=True):
    """Sheets that lie a little askew, written on by hand."""
    r = random.Random(seed)
    for i in range(sheets):
        q = m @ Matrix.Translation((r.uniform(-.008, .008), r.uniform(-.008, .008), i * layers.step())) @ Matrix.Rotation(r.uniform(-.06, .06), 4, "Z")
        rbox(bm, (0, 0, 0), (w, h, layers.step()), PAPER, m=q, soft=0)
    if lines:
        for i in range(int(h / .026) - 2):
            l = w * r.uniform(.35, .82)
            rbox(bm, (-w * .42 + l / 2, h / 2 - .034 - i * .026, layers.step() - .0005), (l, .005, .0005 + layers.step()), INK, m=q, soft=0)


def book(bm, m, w=.24, l=.32, h=.04, mat=None, open_=False, seed=0):
    """A log book with a cord to keep the place. Open, it shows two pages of handwriting."""
    mat = LEATHER if mat is None else mat
    if not open_:
        rbox(bm, (0, 0, 0), (w, l, h), mat, m=m, soft=.006)
        rbox(bm, (.006, 0, .005), (w, l - .014, h - .01), PAPER, m=m, soft=.002)
        return
    rbox(bm, (0, 0, 0), (w * 2 + .03, l + .02, .008), mat, m=m, soft=.003)
    for s in (-1, 1):
        q = m @ Matrix.Translation((s * (w / 2 + .002), 0, .008)) @ Matrix.Rotation(math.radians(s * 2.5), 4, "Y")
        rbox(bm, (0, 0, 0), (w, l, h * .5), PAPER, m=q, soft=.004)
        paper(bm, q @ Matrix.Translation((0, 0, h * .5)), w * .94, l * .96, seed + s)
    pipe_run(bm, [m @ V((.0, l / 2, h * .5 + .012)), m @ V((.008, 0, h * .5 + .014)), m @ V((.004, -l / 2 - .03, h * .5)), m @ V((.02, -l / 2 - .09, .004))], .0025, CORD, 6)


def coil(bm, m, r=.14, thick=.011, turns=5, mat=None, n=26):
    """A hank of cord on a hook; m: the hook, Z off the wall, Y up."""
    mat, rnd = CORD if mat is None else mat, random.Random(int(r * 1000) + turns)
    for i in range(turns):
        e, d = r * rnd.uniform(.9, 1.08), rnd.uniform(-.008, .008)
        pts = [m @ V((e * .62 * math.cos(a) + d, -r * 1.05 + e * math.sin(a), .03 + (i % 3) * thick * 1.9 + .004 * math.sin(3 * a))) for a in np.linspace(math.pi / 2, math.pi * 2.5, n)]
        pipe_run(bm, pts, thick, mat, 7)


def hook(bm, m, mat=None):
    """A plain iron hook that holds a wet coat. m: on the wall, Z out of it, Y up."""
    mat = FRAME if mat is None else mat
    rbox(bm, (0, 0, -.004), (.035, .10, .012), mat, m=m, soft=.003)
    pipe_run(bm, [m @ V(p) for p in ((0, .02, .0), (0, .012, .05), (0, .0, .07), (0, .018, .088), (0, .036, .09))], .0065, mat, 8)


def rail(bm, pts, r=.020, mat=None, out=(0, 0, 1), every=.95):
    """A cord rail: two strands twisted round a core, worn bright by hands, on brackets to the wall behind (out points away from the wall)."""
    mat, pts, out = CORD if mat is None else mat, [V(p) for p in pts], V(out).normalized()
    pipe_run(bm, pts, r * .8, mat, 8)
    L = (pts[-1] - pts[0]).length
    d = (pts[-1] - pts[0]).normalized()
    s = out.cross(d).normalized()
    N = int(L / .05)
    for q in (0, math.pi):
        pipe_run(bm, [pts[0] + d * L * i / N + (out * math.cos(q + i * 1.05) + s * math.sin(q + i * 1.05)) * r * .55 for i in range(N + 1)], r * .5, mat, 5)
    k = max(1, round(L / every))
    for i in range(k + 1):
        p = pts[0] + d * (.06 + (L - .12) * i / k)
        pipe_run(bm, [p, p - out * .035, p - out * .062 - V((0, 0, .02))], .011, FRAME, 7)
        lathe(bm, pointing(p - d * .02, d), [(0, r * 1.35), (.04, r * 1.35)], [FRAME], n=10)


def strap(bm, m, w, mat=None):
    """A leather band with a buckle across something, w wide."""
    rbox(bm, (0, 0, 0), (w, .035, .005), LEATHER if mat is None else mat, m=m, soft=.002)
    rbox(bm, (w * .3, 0, .002), (.03, .05, .008), BARE, m=m, soft=.002)


def keys(bm, m, w, h, rows=3, cols=8, seed=0, coral=1):
    """Keys for cold fingers: 30 mm, domed, on a plate. One in coral red is the one that matters."""
    r = random.Random(seed)
    rbox(bm, (0, 0, -.012), (w, h, .016), SLATE_IN, m=m, soft=.005)
    dx, dy = w / cols, h / rows
    hot = [(r.randrange(rows), r.randrange(cols)) for _ in range(coral)]
    for i in range(rows):
        for j in range(cols):
            if r.random() < .10:
                continue
            a = min(.030, dx * .78)
            rbox(bm, ((j - cols / 2 + .5) * dx, (i - rows / 2 + .5) * dy, .004), (a, min(.030, dy * .76), .011), CORAL if (i, j) in hot else (TIDY if (i + j * 2) % 5 else GREY), m=m, soft=.006)


def lever(bm, m, k=1.0, grip=None):
    """A lever that a mitten can hold."""
    rbox(bm, (0, 0, 0), (.06 * k, .16 * k, .02), FRAME, m=m, soft=.006)
    pipe_run(bm, [m @ V((0, .02 * k, .015)), m @ V((0, -.01 * k, .09 * k)), m @ V((0, -.03 * k, .15 * k))], .009 * k, BARE, 8)
    lathe(bm, m @ Matrix.Translation((0, -.03 * k, .145 * k)) @ Matrix.Rotation(math.radians(10), 4, "X"), [(0, .012 * k), (.01 * k, .024 * k), (.07 * k, .022 * k), (.085 * k, .010 * k)], [CORD if grip is None else grip] * 3, n=12)


def desk_lamp(bm, foot, head, toward, k=1.0, shade=None):
    """A lamp on a bent arm that lights the work and nobody's eyes. Returns where its light is and the way it shines."""
    foot, head, d = V(foot), V(head), V(toward).normalized()
    lathe(bm, Matrix.Translation(foot), [(0, .06 * k), (.012, .058 * k), (.03, .016 * k)], [FRAME] * 2, (None, FRAME), 16)
    mid = V(((foot.x * 2 + head.x) / 3, (foot.y * 2 + head.y) / 3, head.z + .03))
    pipe_run(bm, [foot + V((0, 0, .02)), foot.lerp(mid, .55) + V((0, 0, .05)), mid, head - d * .06], .008, BARE, 8)
    m = pointing(head, d)
    lathe(bm, m, [(-.07, .012), (-.055, .028), (.0, .062 * k), (.03, .070 * k), (.03, .066 * k), (-.002, .056 * k)], [CORAL if shade is None else shade] * 3 + [CREAM] * 2, n=20)
    lathe(bm, m, [(-.005, .05 * k), (.004, .046 * k), (.008, .02 * k)], [LAMP] * 2, (None, LAMP), 16)
    return head + d * .012, d


def wall_light(bm, m, w=.30, mat=None):
    """A short light behind a slate hood. m: on the wall, Z out of it, Y up."""
    rbox(bm, (0, .03, -.01), (w + .05, .05, .10), SLATE_IN, m=m, soft=.012)
    rbox(bm, (0, -.008, .01), (w, .024, .055), LAMP if mat is None else mat, m=m, soft=.008)


# ---------------------------------------------------------------- seats and desks
def chair(name, root, x, y, face, z=0, old=False, cloth=None, arms=True, high=.49):
    """A chair on a foot that turns: seat at 49 cm and a foot bar at 12 cm for shorter people. face: degrees, 0 looks to the bow.
    old: thirty years of watches. Its leather is patched, its arms are worn through the paint, and somebody has sewn a cushion for it."""
    hold = empty(name, root, (x, y, z), face)
    wood = WORNWOOD if old else NEWWOOD
    cover = (LEATHER if old else BLUEWOOL) if cloth is None else cloth
    bm = bmesh.new()
    lathe(bm, Matrix(), [(0, .30), (.022, .30), (.035, .27), (.05, .07), (.06, .045), (high - .13, .045), (high - .12, .08), (high - .10, .17)], [FRAME, FRAME, SLATE_IN, SLATE_IN, BARE, FRAME, FRAME], (None, FRAME), 28)
    rbox(bm, (0, 0, high - .105), (.56, .54, .03), wood, soft=.012)
    dome(bm, Matrix.Translation((0, -.01, high - .078)), .58, .56, .085, cover, .45, 3 + old, 12, .004 if old else .002)
    lean = Matrix.Translation((0, .265, high - .02)) @ Matrix.Rotation(math.radians(-9), 4, "X")
    rbox(bm, (0, .045, .0), (.54, .028, .80), wood, m=lean, soft=.012)
    for i in range(3):
        rbox(bm, (0, .062, .16 + i * .24), (.44, .02, .05), wood, m=lean, soft=.006)
    dome(bm, lean @ Matrix.Translation((0, .032, .40)) @ Matrix.Rotation(math.radians(90), 4, "X"), .52, .76, .085, cover, .5, 8 + old, 12, .004 if old else .002)
    for s in (-1, 1) if arms else ():
        pipe_run(bm, [(s * .27, .18, high - .10), (s * .325, .19, high - .06), (s * .335, .17, high + .17)], .016, FRAME, 8)
        pipe_run(bm, [(s * .27, -.12, high - .10), (s * .325, -.13, high - .06), (s * .335, -.14, high + .17)], .016, FRAME, 8)
        rbox(bm, (s * .335, .02, high + .165), (.075, .44, .035), POLISHED if old else wood, soft=.016)
    pipe_run(bm, [(-.25, -.37, .12), (.25, -.37, .12)], .017, BARE, 10)
    for s in (-1, 1):
        pipe_run(bm, [(s * .21, -.37, .12), (s * .19, -.27, .05), (s * .12, -.10, .04)], .012, FRAME, 7)
    if old:
        dome(bm, Matrix.Translation((.01, -.02, high + .002)) @ Matrix.Rotation(.06, 4, "Z"), .47, .45, .05, CREAM, .7, 21, 12, .005)
        rbox(bm, (.13, -.006, .52), (.15, .006, .13), CORD, m=lean @ Matrix.Translation((0, -.075, 0)), turn=0, soft=.002)           # a patch on the back
        folded(bm, lean @ Matrix.Translation((0, .05, .80)), .44, .17, .045, WOOL, 2, 4)                                            # a shawl over the back
        for s in (-1, 1):                                                    # cord wound round the arm where it has cracked
            lathe(bm, pointing((s * .335, -.14, high + .182), (0, 1, 0)), [(0, .024), (.055, .024)], [CORD], (CORD, CORD), 12)
    finish(bm, name + "_Body", hold)
    solid(f"Collision_{name}", hold, (0, .06, .62), (.56, .62, 1.24))
    return hold


def seat(n, hold, height=.50):
    return empty(f"Seat_{n:02d}", hold, (0, 0, height))


def solid(name, parent, at, size):
    return kit.collider(name, parent, kit.box_points(at, size))


def station(name, root, x, y, face, wide, z=0, panes=(), key=None, deep=.74, seed=0, levers=0, lamp=True, tilt=32, high=.31):
    """A desk that looks the way `face` says (degrees, 0 to the bow). Its user sits at its +Y. panes: [(id, width)] from left to right. Returns its frame and its lamp."""
    m = Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.radians(face), 4, "Z")
    bm, r = bmesh.new(), random.Random(seed)
    top = .745
    rbox(bm, (0, 0, top - .045), (wide, deep, .045), POLISHED, m=m, soft=.018)
    rbox(bm, (0, deep / 2 - .02, top - .085), (wide - .16, .035, .05), WOOD, m=m, soft=.01)
    for s in (-1, 1):
        rbox(bm, (s * (wide / 2 - .07), -.03, 0), (.055, deep - .14, top - .045), SLATE_IN, m=m, soft=.015)
        rbox(bm, (s * (wide / 2 - .07), -.03, .0), (.09, deep - .06, .05), FRAME, m=m, soft=.015)
        rbox(bm, (s * (wide / 2 - .07) + s * .03, -.03, .18), (.012, deep - .34, .36), TIDY, m=m, soft=.004)
    rbox(bm, (0, -deep / 2 + .07, .10), (wide - .16, .035, top - .16), TIDY, m=m, soft=.008)
    pipe_run(bm, [m @ V((-wide / 2 + .1, deep / 2 - .26, .12)), m @ V((wide / 2 - .1, deep / 2 - .26, .12))], .016, BARE, 10)         # for feet that don't reach the floor
    for i in range(3):                                # cords of the desk run down its back in a sleeve
        pipe_run(bm, [m @ V((-.12 + i * .05, -deep / 2 + .03, top - .1)), m @ V((-.10 + i * .04, -deep / 2 + .0, .3)), m @ V((-.14 + i * .05, -deep / 2 + .02, .0))], .008, (RUBBER, CORD, RUBBER)[i], 6)
    w = sum(q for _, q in panes) + .035 * (len(panes) - 1)
    turn = Matrix.Rotation(math.pi, 4, "Z")                                          # what lies on the desk is read from +Y
    t = m @ Matrix.Translation((0, -deep / 2 + .135, top + .015)) @ turn @ Matrix.Rotation(math.radians(90 - tilt), 4, "X")
    rbox(bm, (0, high / 2, -.085), (w + .09, high + .09, .045), SLATE_IN, m=t, soft=.014)
    for s in (-1, 1):
        rbox(bm, (s * (w / 2 - .1), -deep / 2 + .10, top - .002), (.05, .14, .10), FRAME, m=m, soft=.01)
    a = -w / 2
    for id_, q in panes:
        pane(bm, t @ Matrix.Translation((a + q / 2, high / 2, 0)), q, high, id_)
        a += q + .035
    u = m @ Matrix.Translation((0, .03, top + .022)) @ turn @ Matrix.Rotation(math.radians(7), 4, "X")
    if key:
        pane(bm, u @ Matrix.Translation((-.17, .0, .018)), .24, .20, key)
        keys(bm, u @ Matrix.Translation((.13, .0, .006)), .30, .17, 4, 8, seed)
    for i in range(levers):
        lever(bm, m @ Matrix.Translation((wide / 2 - .16 - i * .085, .02, top)), .9, CORD if i == 0 else WOOD)
    light = None
    if lamp:
        s = -1 if seed % 2 else 1
        foot, head = m @ V((s * (wide / 2 - .08), -deep / 2 + .10, top)), m @ V((s * (wide / 2 - .34), -.05, top + .47))
        light = desk_lamp(bm, foot, head, m.to_3x3() @ V((-s * .22, .16, -1)), 1, SLATE_IN)
    finish(bm, f"Console_{name}", root)
    solid(f"Collision_Console_{name}_A", root, (0, 0, 0), (.1, .1, .1))
    c = bpy.data.objects[f"Collision_Console_{name}_A"]
    bpy.data.objects.remove(c)
    kit.collider(f"Collision_Console_{name}", root, [m @ V(p) for p in kit.box_points((0, -.03, .56), (wide, deep + .04, 1.12))])
    return m, light


# ---------------------------------------------------------------- the end
def door(name, root, F, w, h, mat=None, thick=.055, out=.10):
    """Two leaves that slide into the wall. F: on the floor in the middle of the doorway, Y up through it is Z, X across, -Y toward the room. Returns the leaves."""
    leaves = []
    for s, word in ((-1, "S"), (1, "P")):
        hold = empty(f"{name}_{word}", root)
        hold.matrix_world = F
        bm = bmesh.new()
        rbox(bm, (s * w / 4, 0, .004), (w / 2 - .004, thick, h - .008), TIDY if mat is None else mat, soft=.008)
        for d in (-1, 1):
            rbox(bm, (s * w / 4, d * (thick / 2 + .002), .10), (w / 2 - .10, .012, .62), WOOD, soft=.004)
            for i in range(3):
                rbox(bm, (s * w / 4, d * (thick / 2 + .006), .18 + i * .17), (w / 2 - .16, .012, .03), WORNWOOD, soft=.004)
            pipe_run(bm, [(s * .05, d * (thick / 2), .98), (s * .05, d * (thick / 2 + .045), 1.0), (s * .05, d * (thick / 2 + .045), 1.24), (s * .05, d * (thick / 2), 1.26)], .013, CORD, 8)
            rbox(bm, (s * (w / 4 + .02), d * (thick / 2 + .002), 1.42), (w / 2 - .22, .012, .46), SLATE_IN, soft=.006)
        rbox(bm, (s * .012, 0, .004), (.02, thick + .012, h - .008), DARKFELT, soft=.004)
        finish(bm, f"{name}_{word}_Leaf", hold)
        solid(f"Collision_{name}_{word}", hold, (s * w / 4, 0, h / 2), (w / 2, thick + .02, h))
        a = F.translation.copy()
        animate(hold, f"{name}_Open", "location", [(1, a), (26, a + F.to_3x3() @ V((s * (w / 2 - .02), 0, 0)))])
        leaves.append(hold)
    return leaves


def close(root, panes, lit, also=()):
    """Backs for thin walls, panes as parts of their own, lamps. lit: a function of the Lamps."""
    solid_room.close(root, also=list(also))
    glass.part(root, panes, shows)
    lamps = room_lamps.Lamps(root)
    lit(lamps)
    lamps.report()


def write(path, root):
    """Writes the room with its clips, lamps and extras."""
    import lamp_priority
    for o in root.children_recursive:
        for tr in o.animation_data.nla_tracks if o.animation_data else ():
            tr.mute = False
    bpy.ops.object.select_all(action="DESELECT")
    for o in [root, *root.children_recursive]:
        o.hide_set(False)
        o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_apply=True, export_animations=True, export_animation_mode="NLA_TRACKS", export_extras=True, export_lights=True,
                              export_vertex_color="MATERIAL", export_all_vertex_colors=False, export_image_format="AUTO")
    lamp_priority.rank(path)
    n = sum(len(p.vertices) - 2 for o in root.children_recursive if o.type == "MESH" and not o.name.startswith(("Collision", "Trigger")) for p in o.data.polygons)
    print("WROTE", os.path.basename(path), f"{os.path.getsize(path) / 1e6:.1f} MB,", n, "triangles", flush=True)


def potted(root, n, at, plant, pot="pot_small", turn=0):
    """A pot and what grows in it: plant_in.py puts both there."""
    soil = {"pot_small": .108, "pot_violet": .07, "pot_large": .228}[pot]
    a, b = empty(f"Plant_Pot_{n:02d}", root, at, turn), empty(f"Plant_{plant.split('_')[0].title()}_{n:02d}", root, V(at) + V((0, 0, soil)), turn + 50)
    a["plant"], b["plant"] = pot, plant
