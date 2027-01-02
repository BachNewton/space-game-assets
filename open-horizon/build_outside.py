"""The outside of the Open Horizon: three boats moored round one garden.

    python tools/run_blender.py --shape open-horizon/build_outside.py -- <folder for open_horizon.glb and .blend>

Three equal hulls of lapped planks carry a garden between them. Each hull's own down points away from the ship's middle line, so the garden has three grounds.
Everything of one hull is written once, in ground 1's axes, and turned 120 degrees for the other two. Meters, bow along -Y, port +X, up +Z.
"""
import json
import math
import os
import random
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "tools"))
import layers  # noqa: E402
import materials  # noqa: E402
from small_colors import small_colors  # noqa: E402

OUT = sys.argv[-1]
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
layers.begin(125, stop=False)
T = lambda x, y, z: Matrix.Translation((x, y, z))               # noqa: E731
rad = math.radians
spin = lambda k: Matrix.Rotation(rad(120 * k), 4, "Y")          # noqa: E731   ground k+1. Its down is polar(-120 * k)
polar = lambda a, r, y: Vector((r * math.sin(rad(a)), y, -r * math.cos(rad(a))))     # noqa: E731   a: from ground 1's down, toward port

# ------------------------------------------------ materials: name -> color, rough, metal, glow, alpha, set
MATS = {"Hull white": ((.60, .60, .565), .55, 0, 0, 1, "painted"), "Hull white worn": ((.50, .49, .45), .68, 0, 0, 1, "painted"), "Weathered wood": ((.27, .215, .16), .75, 0, 0, 1, "wood"),
        "Mended wood": ((.43, .285, .16), .62, 0, 0, 1, "wood"), "Mended wood seasoned": ((.36, .275, .185), .7, 0, 0, 1, "wood"), "Mended wood grey": ((.40, .36, .30), .78, 0, 0, 1, "wood"), "Rib wood": ((.235, .125, .06), .5, 0, 0, 1, "wood"), "Seam": ((.03, .026, .022), .9, 0, 0, 1, None),
        "Bare alloy": ((.42, .41, .39), .38, .9, 0, 1, "brushed"), "Bronze fittings": ((.42, .27, .12), .4, .9, 0, 1, "cast"), "Marigold marking": ((.68, .29, .03), .55, 0, 0, 1, "painted"),
        "Tank green": ((.155, .235, .17), .5, 0, 0, 1, "painted"), "Cord": ((.42, .32, .19), .9, 0, 0, 1, "cloth"), "Glass": ((.10, .15, .125), .06, 0, 0, .17, None),
        "Cabin light": ((1, .56, .22), .25, 0, 1.15, 1, None), "Lit sill": ((1, .50, .18), .5, 0, .22, 1, None), "Dark room": ((.022, .024, .026), .12, 0, 0, 1, None), "Day lamp": ((1, .93, .80), .5, 0, 26, 1, None),
        "Engine core": ((1, 1, 1), .5, 0, 1.25, 1, None), "Jump core": ((1, .74, .42), .4, 0, 3.0, 1, None), "Warm vent": ((1, .36, .06), .5, 0, .55, 1, None),
        "Port light": ((1, .03, .02), .4, 0, 6, 1, None), "Starboard light": ((.02, 1, .12), .4, 0, 6, 1, None), "Stern light": ((1, .97, .9), .4, 0, 6, 1, None),
        "Leaf": ((.075, .20, .03), .6, 0, .45, 1, None), "Leaf pale": ((.20, .34, .06), .6, 0, .40, 1, None), "Leaf deep": ((.030, .085, .016), .7, 0, .30, 1, None), "Blossom": ((.75, .42, .30), .6, 0, .25, 1, None), "Root": ((.30, .20, .11), .8, 0, .16, 1, None),
        "Soil": ((.05, .032, .02), .95, 0, 0, 1, None), "Path": ((.36, .30, .22), .9, 0, 0, 1, None), "Force field": ((1, .55, .15), .5, 0, .10, .035, None),
        "Dark recess": ((.03, .03, .032), .8, 0, 0, 1, None), "Status air": ((.05, 1, .25), .4, 0, 3, 1, None), "Status vacuum": ((1, .05, .03), .4, 0, 3, 1, None), "Lens": ((.10, .07, .04), .05, .2, .25, 1, None)}
NAMES, MAT = list(MATS), {}
HOOPS = 2.05                                                     # from one hoop of the drive to the next


def glow_picture(m):
    """The fire in the drive, from one hoop to the next (across) and once round (up): strands that wind through each other, bright in the middle, dark at the hoops."""
    W, H = 256, 512
    u, v = np.meshgrid((np.arange(W) + .5) / W, (np.arange(H) + .5) / H)
    wave = lambda n, turn, sharp, ph: (np.cos(2 * np.pi * (n * v + turn * u) + ph + .35 * np.sin(2 * np.pi * u)) * .5 + .5) ** sharp     # noqa: E731
    strands = .50 * wave(11, 1, 9, 0) + .50 * wave(11, -1, 9, 1) + .22 * wave(29, 1, 4, 2) + .22 * wave(31, -1, 4, 0)
    heart = np.sin(np.pi * u) ** 1.6
    s = np.clip((.42 + .58 * np.clip(strands, 0, 1.2)) * (.07 + .93 * heart), 0, 1)
    rgb = np.stack([np.clip(.05 + .95 * s ** .8, 0, 1), np.clip(.010 + .60 * s ** 1.1, 0, 1), np.clip(.13 * s ** 2, 0, 1), np.ones_like(s)], -1)
    img = bpy.data.images.new("drive_fire", W, H)
    img.pixels.foreach_set(rgb.astype(np.float32).ravel())
    img.pack()
    x = m.node_tree.nodes.new("ShaderNodeTexImage")
    x.image = img
    m.node_tree.links.new(x.outputs["Color"], m.node_tree.nodes["Principled BSDF"].inputs["Emission Color"])


for name, (c, rough, metal, glow, alpha, kind) in MATS.items():
    m = MAT[name] = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value, p.inputs["Roughness"].default_value, p.inputs["Metallic"].default_value = (*c, 1), rough, metal
    if glow:
        if name not in ("Leaf", "Leaf pale", "Leaf deep", "Blossom", "Root", "Force field"):
            p.inputs["Base Color"].default_value = (*[v * .06 for v in c], 1)      # dark in itself, so that sunlight doesn't wash its color out
        p.inputs["Emission Color"].default_value, p.inputs["Emission Strength"].default_value = (*c, 1), glow
    if alpha < 1:
        p.inputs["Alpha"].default_value = alpha
        m.surface_render_method = "BLENDED"
    if name == "Engine core":
        glow_picture(m)
    if kind:
        materials.dress(m, kind, c, rough, metal)
        nt = m.node_tree                                         # each plank's own tone, and the dirt and wear on it
        a, x, old = nt.nodes.new("ShaderNodeVertexColor"), nt.nodes.new("ShaderNodeMix"), p.inputs["Base Color"].links[0].from_socket
        a.layer_name, x.data_type, x.blend_type = "Tone", "RGBA", "MULTIPLY"
        x.inputs["Factor"].default_value = 1
        nt.links.new(a.outputs["Color"], x.inputs[7]), nt.links.new(old, x.inputs[6]), nt.links.new(x.outputs[2], p.inputs["Base Color"])
    m.use_backface_culling = name not in ("Leaf", "Leaf pale", "Leaf deep", "Blossom", "Force field")


def weather():
    """Ten years on the white paint, over 4 x 2 m: fine brush lines and dirt along the plank, hairline cracks, and chips down to the wood."""
    W, H, rng = 1024, 512, np.random.default_rng(7)
    fu, fv = np.meshgrid(np.fft.fftfreq(W, 4 / W), np.fft.fftfreq(H, 2 / H))

    def noise(lu, lv):                                           # soft noise without a seam: lu m long, lv m wide
        n = np.fft.ifft2(np.fft.fft2(rng.standard_normal((H, W))) * np.exp(-2 * np.pi ** 2 * ((fu * lu) ** 2 + (fv * lv) ** 2))).real
        return n / n.std()
    tone = 1 - .020 * np.abs(noise(.5, .004)) - .030 * noise(.9, .10) - .020 * noise(.25, .25)
    run = np.clip(noise(.55, .010) - 1.25, 0, 2) * np.clip(noise(.6, .2) + .5, 0, 1.5)      # dirt, drawn out along the plank
    chip, near = noise(.022, .009) + .9 * noise(.25, .12) + .35 * noise(.005, .004), noise(.4, .3)
    hole = np.clip((chip - 3.15) * 4, 0, 1)
    edge = np.clip((chip - 2.85) * 4, 0, 1) - hole
    crack = np.clip(.10 - np.abs(noise(.30, .016)), 0, .1) * 10 * np.clip(near - .9, 0, 1)
    rgb = np.repeat(tone[..., None], 3, 2) * (1 - run[..., None] * np.array([.16, .19, .25])) * (1 - .45 * crack[..., None]) * (1 + .05 * edge[..., None])
    rgb = rgb * (1 - hole[..., None]) + np.array([.36, .25, .16]) * hole[..., None]
    mean = np.array(materials.sets()["painted"]["mean_color"][:3])
    lin = np.clip(rgb * mean, 0, 1)
    out = np.ones((H, W, 4), np.float32)
    out[..., :3] = np.where(lin < .0031308, lin * 12.92, 1.055 * lin ** (1 / 2.4) - .055)
    img = bpy.data.images.new("plank_weather", W, H)
    img.pixels.foreach_set(out.ravel())
    img.pack()
    for name in ("Hull white", "Hull white worn"):
        nt = MAT[name].node_tree
        x = next(n for n in nt.nodes if n.type == "TEX_IMAGE" and "color" in n.image.name)
        x.image = img
        at, by = nt.nodes.new("ShaderNodeUVMap"), nt.nodes.new("ShaderNodeMapping")
        at.uv_map, by.vector_type = "UVMap", "POINT"
        by.inputs["Scale"].default_value = (materials.tile("painted") / 4, materials.tile("painted") / 2, 1)
        nt.links.new(at.outputs["UV"], by.inputs["Vector"]), nt.links.new(by.outputs["Vector"], x.inputs["Vector"])


weather()
TILE = [materials.tile(MATS[n][5]) if MATS[n][5] else 1.0 for n in NAMES]


# ------------------------------------------------ a part: points, faces, materials
FIT = [None] * 3                                                 # what stands on each hull and never moves


class Part:
    def __init__(self):
        self.v, self.f, self.m, self.t = [], [], [], {}       # t: the tone of a point, where it isn't white

    def face(self, pts, mat):
        n = len(self.v)
        self.v += [tuple(p) for p in pts]
        self.f.append(tuple(range(n, n + len(pts))))
        self.m.append(NAMES.index(mat))

    def rows(self, rows, mat, closed=False, cap=(None, None), skip=None, tone=None):
        """A skin through rows of points. Its outside is where (next point) x (next row) looks. tone: a row of colors for each row of points."""
        n, w = len(self.v), len(rows[0])
        if tone:
            self.t.update({n + i * w + j: c for i, r in enumerate(tone) for j, c in enumerate(r)})
        for r in rows:
            self.v += [tuple(p) for p in r]
        for i in range(len(rows) - 1):
            for j in range(w if closed else w - 1):
                if skip and skip(i, j):
                    continue
                a, b = n + i * w + j, n + i * w + (j + 1) % w
                self.f.append((a, b, b + w, a + w))
                self.m.append(NAMES.index(mat(i, j) if callable(mat) else mat))
        for c, i, back in ((cap[0], 0, True), (cap[1], len(rows) - 1, False)):
            if c:
                ring = [n + i * w + j for j in range(w)]
                self.f.append(tuple(ring[::-1] if back else ring))
                self.m.append(NAMES.index(c))

    def join(self, o):
        n = len(self.v)
        self.t.update({n + i: c for i, c in o.t.items()})
        self.v, self.m = self.v + o.v, self.m + o.m
        self.f += [tuple(i + n for i in q) for q in o.f]

    def box(self, M, size, mat, bevel=0.0):
        """A box round M. A bevel breaks its upright edges and the edge of its top."""
        x, y, z = (s / 2 for s in size)
        b = min(bevel, x * .45, y * .45)

        def ring(d, h):
            X, Y = x - d, y - d
            flat_ = [(X, -Y), (X, Y), (-X, Y), (-X, -Y)] if not b else [(X, -Y + b), (X, Y - b), (X - b, Y), (-X + b, Y), (-X, Y - b), (-X, -Y + b), (-X + b, -Y), (X - b, -Y)]
            return [M @ Vector((p, q, h)) for p, q in flat_]
        self.rows([ring(0, -z), ring(0, z - b), ring(b, z)] if b else [ring(0, -z), ring(0, z)], mat, True, (mat, mat))

    def beam(self, pts, ups, w, h, mat, b=.02, closed=False):
        """A squared timber of width w (or one width per point) along pts; it stands h high along ups."""
        out = []
        for i, p in enumerate(pts):
            d = (pts[(i + 1) % len(pts)] - pts[i - 1]) if closed else (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)])
            d = d.normalized()
            u = ups[i] if isinstance(ups, list) else ups
            u = (u - d * u.dot(d)).normalized()
            s, q = d.cross(u), (w[i] if isinstance(w, list) else w) / 2
            out.append([p + s * x + u * z for x, z in ((q, 0), (q, h - b), (q - b, h), (-q + b, h), (-q, h - b), (-q, 0))])
        if closed:
            out.append(out[0])
        self.rows(out, mat, True, (None, None) if closed else (mat, mat))

    def tube(self, pts, r, mat, n=8):
        out, u = [], None
        for i, p in enumerate(pts):
            d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
            u = d.orthogonal() if u is None else u - d * u.dot(d)
            u.normalize()
            s = d.cross(u)
            q = r[i] if isinstance(r, (list, tuple)) else r
            out.append([p + (u * math.cos(t) + s * math.sin(t)) * q for t in [2 * math.pi * k / n for k in range(n)]])
        self.rows(out, mat, True, (mat, mat))

    def lathe(self, M, profile, mat, n=24):
        """Turned round M's z: (radius, height) from bottom to top. mat may be a list, one per step."""
        self.rows([[M @ Vector((r * math.cos(2 * math.pi * k / n), r * math.sin(2 * math.pi * k / n), z)) for k in range(n)] for r, z in profile], (lambda i, j: mat[i]) if isinstance(mat, list) else mat, True)

    def make(self, name, k=0, sharp=32, parent=None, check=True, at=None, near=0):
        """at: where its own origin lies, in the axes it is written in; what moves turns and grows round it. near: seen only from closer than this."""
        P = np.array(self.v, float)
        me = bpy.data.meshes.new(name)
        me.from_pydata(P.tolist(), [], self.f)
        used = sorted(set(self.m))
        for i in used:
            me.materials.append(MAT[NAMES[i]])
        M = np.array(self.m)
        me.polygons.foreach_set("material_index", np.searchsorted(used, M).astype(np.int32))
        me.polygons.foreach_set("use_smooth", np.ones(len(self.f), bool))
        me.update()
        size = np.array([len(q) for q in self.f])
        loops, face = np.concatenate([np.array(q) for q in self.f]), np.repeat(np.arange(len(self.f)), size)
        N = np.zeros(len(self.f) * 3)
        me.polygons.foreach_get("normal", N)
        N = N.reshape(-1, 3)[face]
        q = P[loops]
        across = np.abs(N[:, 1]) > .8                            # the grain of wood and metal runs along the ship
        side = np.abs(N[:, 0]) > np.abs(N[:, 2])
        u = np.where(across, q[:, 0], q[:, 1])
        v = np.where(across, q[:, 2], np.where(side, q[:, 2], q[:, 0]))
        uv = np.stack([u, v], 1) / np.array(TILE)[M][face][:, None]
        fire = (M == NAMES.index("Engine core"))[face]
        if fire.any():
            turn = np.arctan2(q[:, 0], q[:, 2] + np.array([line(y)[0] for y in q[:, 1]])) / (2 * np.pi)
            first = np.concatenate([[0], np.cumsum(size)[:-1]])
            turn += np.round(turn[first][face] - turn)               # a face that crosses the seam counts on
            uv[fire] = np.stack([(q[:, 1] - TAIL - 2.7) / HOOPS, turn], 1)[fire]
        if any(MATS[NAMES[i]][5] for i in used):
            C = np.ones((len(P), 4), np.float32)
            if self.t:
                C[list(self.t)] = np.array([(*c, 1) for c in self.t.values()], np.float32)
            me.color_attributes.new("Tone", "FLOAT_COLOR", "POINT").data.foreach_set("color", C.ravel())
        me.uv_layers.new(name="UVMap").data.foreach_set("uv", uv.astype(np.float32).ravel())
        me.set_sharp_from_angle(angle=rad(sharp))
        o = bpy.data.objects.new(name, me)
        sc.collection.objects.link(o)
        o.parent = parent
        if at is not None:
            me.transform(at.inverted())
        o.matrix_world = spin(k) @ (at or Matrix())
        if near:
            o["visible_within_m"] = near
        bpy.context.view_layer.update()
        if check:
            layers.placed(o)
        return o


# ------------------------------------------------ the line of a hull: y, its middle from the ship's axis, half its depth, half its width
KEYS = ((-60, 12.1, 1.55, 1.55), (-57.5, 12.5, 2.5, 2.6), (-50, 13.4, 3.9, 4.2), (-42, 13.8, 4.2, 4.7), (-34, 13.5, 3.5, 4.1), (-26, 12.2, 1.95, 2.3), (-16, 11.9, 1.6, 1.8), (-5, 12.1, 1.75, 2.1),
        (4, 13.2, 3.1, 3.7), (13, 14.1, 4.3, 4.8), (25, 14.1, 4.2, 4.6), (37, 13.3, 3.2, 3.5), (50, 12.1, 1.9, 2.0), (60, 11.3, 1.1, 1.1))
FRONT = ((-36, 11.8), (-42, 11.75), (-46.5, 11.2), (-50.3, 9.7), (-53, 7.0), (-54.8, 3.6), (-55.5, 1.0))
GARDEN, GLASS_END, MOUTH, ROOF, G = (-36, 4), 4, 31, -10.4, 10.0
Y0, Y1, TAIL = -60, 60, 41.0
BOW = T(0, Y0, -12.1) @ Matrix.Rotation(rad(90), 4, "X")         # the middle of a hull's collar, z ahead
SHELF = 5.95                                                    # half the width of a ground


def line(y):
    i = max(0, min(len(KEYS) - 2, sum(y > k[0] for k in KEYS) - 1))
    a, c = KEYS[i], KEYS[i + 1]
    h, u = c[0] - a[0], (y - a[0]) / (c[0] - a[0])
    out = []
    for q in (1, 2, 3):
        s = [(KEYS[min(j + 1, len(KEYS) - 1)][q] - KEYS[max(j - 1, 0)][q]) / (KEYS[min(j + 1, len(KEYS) - 1)][0] - KEYS[max(j - 1, 0)][0]) for j in (i, i + 1)]
        out.append((2 * u ** 3 - 3 * u ** 2 + 1) * a[q] + (u ** 3 - 2 * u ** 2 + u) * h * s[0] + (3 * u ** 2 - 2 * u ** 3) * c[q] + (u ** 3 - u ** 2) * h * s[1])
    return out


flat = lambda y: -51 < y < 13                                   # noqa: E731   here a hull has a level roof, for the ground to stand on


def skin(y, deg, lift=0.0, part=1.0):
    """A point of the hull in its own ground's axes. deg: 0 is outboard (down), 90 port, 180 toward the garden."""
    rc, h, w = line(y)
    a = rad(deg)
    c, e = math.cos(a), math.sin(a)
    f = (abs(c) ** 2.5 + abs(e) ** 2.5) ** (-1 / 2.5) * part
    m = min(1, h / 2)
    z = -rc - (h * f + lift * m) * c
    return Vector(((w * f + lift * m) * e, y, min(z, ROOF + lift * .5) if flat(y) else z))


def facing(y, deg, lift=0.0):
    """Axes on the hull: x round it, y astern, z outward."""
    ty = (skin(min(y + .3, Y1), deg) - skin(max(y - .3, Y0), deg)).normalized()
    ta = skin(y, deg - 3) - skin(y, deg + 3)
    ta = (ta - ty * ta.dot(ty)).normalized()
    M = Matrix((ta, ty, ta.cross(ty))).transposed().to_4x4()
    M.translation = skin(y, deg, lift)
    return M


def deg_at(y, z, side):
    """Where round the hull its wall passes a height."""
    return side * min((d / 2 for d in range(40, 322)), key=lambda d: abs(skin(y, d).z - z))


def seat(p, give=.06):
    """Keeps what wraps round the ship out of the three hulls: inside one, it lies on that hull's roof instead. Says whether it had to."""
    for g in range(3):
        q = spin(g).inverted() @ p
        rc, h, w = line(q.y)
        if abs(q.x) < w and q.z < -5:
            top = -rc + h * (1 - (abs(q.x) / w) ** 2.5) ** .4
            top = min(top, ROOF) if flat(q.y) else top
            if q.z < top + give:
                return spin(g) @ Vector((q.x, q.y, top + give)), True
    return p, False


# ------------------------------------------------ one hull, made three times
STRAKES = 18
ring_gap = lambda y: max(0, min(1, (y - TAIL) / 9))              # noqa: E731   astern the strakes part
NEW = ("Mended wood", "Mended wood seasoned", "Mended wood grey")   # three ages of it
LOCK = (11.2, 13.6)                                              # the airlock's porch, on the port side of each hull
PORCH = (5, 6)                                                   # the strakes that it takes the place of
LIFT = (-47.25, -44.5)                                           # the lift on the commons stands at the roof's edge
ROPE = (52, -52)
LAPS = ((0, None), (0, .070), (.02, .084), (.15, .077), (.32, .068), (.49, .053), (.66, .038), (.82, .026), (.975, .014), (1, .002), (1, None))    # across a plank: how far, and how high


def ages(rnd):
    return rnd.choices(NEW, (2, 3, 4))[0]


def worn(rnd, ys, y, y1, lo, hi, wear):
    """The tone of a white plank: its own white, dirt running aft from its joint and its pegs, and where hands, ropes and hulls rub on it."""
    w = rnd.uniform(.84, 1.0)
    own = (w, w * rnd.uniform(.975, 1.0), w * rnd.uniform(.92, 1.0))
    streak = [rnd.uniform(.0, 1) for _ in LAPS]
    for c in (3, 5, 7):
        streak[c] = rnd.uniform(.6, 1)                           # these lie behind pegs
    out = []
    for yy in ys:
        row = []
        for (u, _), s in zip(LAPS, streak):
            dirt = .42 * math.exp(-(yy - y) / (.25 + 1.5 * s)) + .30 * math.exp(-(y1 - yy) / .22) + (.20 if u > .9 else .10 if u < .01 else 0) + .07 * s
            rub = wear(yy, lo + (hi - lo) * u)
            d = 1 - min(.62, dirt + rub * .40)
            row.append((own[0] * d, own[1] * (d - .03 * rub - .02 * dirt), own[2] * (d - .09 * rub - .07 * dirt)))
        out.append(row)
    return out


def steps(y, y1, far):
    """Where a plank has points: close together at its ends, for the dirt there."""
    n = max(1, round((y1 - y - 1.0) / far))
    ends = [e for e in (.012, .14, .45) if e < (y1 - y) * .4]
    if y1 - y < 1.4:
        return [y + e for e in ends] + [y1 - e for e in ends[::-1]]
    return [y + e for e in ends] + [y + .45 + (y1 - y - .9) * i / n for i in range(1, n)] + [y1 - e for e in ends[::-1]]


def hull(k):
    rnd, b, near = random.Random(300 + k), Part(), Part()
    ya, yb = (-47.6, 14.4) if k == 0 else (-37, 4)               # below the garden the roof stays open for stairs and lifts, in hull 1 also below the commons and the bay
    ys = sorted([Y0 + (TAIL + 1.5 - Y0) * i / 110 for i in range(111)] + [ya, yb, *LOCK, *LIFT])      # what lies under the planks, dark, as far as the drive
    open_ = lambda m, j: ya < m < yb and 26 <= j < 46 or LOCK[0] < m < LOCK[1] and 20 <= j < 28 or k == 0 and LIFT[0] < m < LIFT[1] and 46 <= j < 48     # noqa: E731
    b.rows([[skin(y, 360 * j / 72, -.055) for j in range(72)] for y in ys], "Seam", True, ("Seam", "Seam"), skip=lambda i, j: open_((ys[i] + ys[i + 1]) / 2, j))

    def wear(y, deg):
        rub = max(math.exp(-((deg - d + 180) % 360 - 180) ** 2 / 90) for d in ROPE) * (.45 + .35 * math.sin(y * 1.9) * math.sin(y * .7))      # below the rope
        rub += .9 * math.exp(-(y - Y0) / 1.3) + .7 * math.exp(-((y - 12.4) / 1.9) ** 2 - ((deg - 112) / 34) ** 2)      # at the bow, and round the airlock
        return max(0, min(1, rub))
    for s in range(STRAKES):
        y, first, end, white = Y0 + .1, rnd.uniform(1.8, 6.4), Y1 - (0 if s % 2 else 1.1), True
        stops = [e for g in ([(ya, yb)] if s in (7, 8, 9, 10) else [LOCK] if s in PORCH else [LIFT] if s == 11 and k == 0 else []) for e in g]
        while y < end - .2:
            y1 = min(end, y + (first if y < Y0 + .2 else rnd.choice((rnd.uniform(2.2, 4), rnd.uniform(4.5, 8), rnd.uniform(6, 10.5)))))
            if end - y1 < 2.5 or y > TAIL - 2:                   # the last one runs through to the tip
                y1 = end
            for e in stops:                                      # a plank ends where an opening begins
                if y < e - .01 and y1 > e - 1.2:
                    y1 = e
            if stops and abs(y - stops[0]) < .01:
                y = stops[1]
                continue
            r = rnd.random()
            mat = ages(rnd) if r < (.075 if white else .02) and y1 < TAIL and y > Y0 + 1 else "Rib wood" if s in (4, 13) else "Weathered wood" if s in (7, 8, 9, 10) else "Hull white worn" if r < .22 else "Hull white"
            white = mat not in NEW
            at, rows = steps(y, y1, .75 if "white" in mat else 1.25), []
            for yy in at:
                g = ring_gap(yy)
                u1, u0, thick = .955 - .30 * g, .012 + .20 * g, -.05 - .05 * g
                rows.append([skin(yy, 360 * (s + u0 + (u1 - u0) * u) / STRAKES, thick if l is None else l) for u, l in LAPS])
            b.rows(rows, mat, cap=(mat, mat), tone=worn(rnd, at, y, y1, 20 * s, 20 * s + 19, wear))
            back = [[q[-1], q[0]] for q in rows if q[0].y > TAIL]
            if len(back) > 1:                                    # seen from inside as well, where the strakes stand apart
                b.rows(back, "Weathered wood")
            for e, d in ((y, .14), (y1, -.14)):                  # wooden pegs hold both ends
                if Y0 + 1 < e + d < TAIL - 1 and y1 - y > .6:
                    for u in (.2, .5, .8):
                        near.lathe(facing(e + d, 360 * (s + u) / STRAKES, .084 - .076 * u), [(.032, -.02), (.030, .012), (0, .014)], "Rib wood", 6)
            y = y1
    M = BOW                                                      # z ahead: the collar in the bow
    b.lathe(M, [(1.66, -.55), (1.66, -.10), (1.56, .04), (1.30, .08), (1.30, .02)], ["Rib wood", "Rib wood", "Bronze fittings", "Bronze fittings"], 48)
    if k == 1:                                                   # here the docking port reaches out of a bronze bore
        b.lathe(M, [(1.31, .05), (1.14, .05), (1.14, -3.2)], ["Bronze fittings", "Dark recess"], 48)
    else:                                                        # the helm of hull 1 and the school of hull 3 look ahead through one round pane
        b.lathe(M, [(1.31, .05), (1.31, .30), (1.24, .36), (1.02, .36), (.96, .30), (.96, .10)], ["Bronze fittings", "Bare alloy", "Bare alloy", "Marigold marking", "Rib wood"], 48)
        b.lathe(M, [(.97, .14), (0, .14)], "Glass", 32)
        b.lathe(M, [(.97, -.30), (.5, -.34), (0, -.34)], ["Cabin light", "Cabin light"] if k else ["Dark room", "Cabin light"], 32)
        for a in (0, 60, 120):
            q = M @ Matrix.Rotation(rad(a), 4, "Z")
            b.beam([q @ Vector((-.97, 0, .15)), q @ Vector((.97, 0, .15))], (M.to_3x3() @ Vector((0, 0, 1))), .085, .10, "Rib wood", .015)
        b.lathe(M @ T(0, 0, .24), [(.16, 0), (.16, .05), (.10, .07), (0, .07)], "Bronze fittings", 20)
        for a in range(12):
            near.lathe(M @ Matrix.Rotation(rad(30 * a + 15), 4, "Z") @ T(1.13, 0, .36), [(.045, 0), (.045, .03), (0, .04)], "Bronze fittings", 6)
    return b, near


def door_in(b, M):
    """The pressure door inside a collar: seven planks, two iron bands and a wheel."""
    for i in range(7):
        x = -.6 + .2 * i
        b.box(M @ T(x, 0, 0), (.19, 2 * math.sqrt(.80 ** 2 - min(.79, abs(x) + .09) ** 2), .08), "Rib wood" if i % 2 else "Weathered wood", .015)
    for s in (1, -1):
        b.box(M @ T(0, s * .36, .055), (1.34, .12, .05), "Bare alloy", .01)
    b.lathe(M @ T(0, 0, .17), [(.25, 0), (.28, .025), (.25, .05), (.22, .025), (.25, 0)], "Bronze fittings", 20)
    b.tube([M @ Vector((0, 0, .03)), M @ Vector((0, 0, .21))], .05, "Bronze fittings", 8)
    for a in (0, 60, 120):
        q = Matrix.Rotation(rad(a), 4, "Z")
        b.tube([M @ q @ Vector((-.24, 0, .195)), M @ q @ Vector((.24, 0, .195))], .02, "Bronze fittings", 5)


def window(b, M, w, h, lit, sill=None):
    """Let into the planking: its pane lies level with the planks, and the boards of its frame slope down to them. What it lights falls on the sill, on the side of the deck's floor."""
    rnd = random.Random(int(M.translation.y * 997) + int(M.translation.x * 91))
    flat_ = lambda x0, x1, y0, y1, z, mat: b.face([M @ Vector(c) for c in ((x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z))], mat)     # noqa: E731
    X, Y = w / 2, h / 2
    flat_(-X, X, -Y, Y, .092, "Cabin light" if lit else "Dark room")
    ring = lambda g, z: [M @ Vector((a * (X + g), c * (Y + g), z)) for a, c in ((1, -1), (1, 1), (-1, 1), (-1, -1))]     # noqa: E731
    b.rows([ring(.17, -.03), ring(.155, .088), ring(.055, .125), ring(0, .125), ring(-.012, .088)], "Rib wood", True)
    b.box(M @ T(0, 0, .108), (.035, h, .03), "Rib wood")         # a glazing bar
    if lit:
        s = -1 if sill is None else sill
        b.face([M @ Vector(c) for c in ((s * (X + .060), -Y, .1262), (s * (X + .150), -Y, .0935), (s * (X + .150), Y, .0935), (s * (X + .060), Y, .1262))][::s], "Lit sill")
        kind = rnd.randrange(4)                                  # somebody lives there: a curtain, a shelf with jars, a plant
        if kind == 0:
            e = rnd.uniform(.25, .5) * h
            flat_(-X, X, Y - e, Y, .0955, "Cord")
        elif kind == 1:
            x = -s * X * .35
            flat_(min(x, x + .03), max(x, x + .03), -Y, Y, .0955, "Dark recess")
            for q in range(4):
                c, r, o = -Y + h * (q + .7) / 4.6, rnd.uniform(.035, .07), rnd.uniform(.07, .16)
                flat_(*sorted((x + (.03 if s < 0 else 0), x + (.03 if s < 0 else 0) - s * o)), c - r, c + r, .0955, "Dark recess")
        elif kind == 2:
            for q in range(7):
                c, g = Vector((s * X * rnd.uniform(.1, .95), rnd.uniform(-.8, .1) * Y, .0955)), rnd.uniform(0, 6.3)
                e, f = Vector((math.cos(g), math.sin(g), 0)) * .10, Vector((-math.sin(g), math.cos(g), 0)) * .04
                b.face([M @ p for p in (c - e, c - f, c + e, c + f)], "Dark recess")


def lid(b, M, r=.42):
    """A round hatch for tending what lies behind: rim, lid, wheel, two hinges."""
    b.lathe(M, [(r + .12, -.05), (r + .12, .15), (r + .06, .18), (r, .18), (r, .12)], "Bronze fittings", 24)
    b.lathe(M, [(r + .01, .13), (r - .03, .165), (.10, .19), (0, .19)], "Weathered wood", 24)
    b.lathe(M @ T(0, 0, .25), [(.20, 0), (.225, .02), (.20, .04), (.175, .02), (.20, 0)], "Bronze fittings", 16)
    b.tube([M @ Vector((0, 0, .18)), M @ Vector((0, 0, .29))], .03, "Bronze fittings", 6)
    for a in (0, 60, 120):
        q = Matrix.Rotation(rad(a), 4, "Z")
        b.tube([M @ q @ Vector((-.19, 0, .27)), M @ q @ Vector((.19, 0, .27))], .014, "Bronze fittings", 5)
    for s in (1, -1):
        b.box(M @ T(r + .09, s * .16, .12), (.16, .09, .16), "Bare alloy", .015)


def lamp(b, M):
    """A hooded lamp that lights the planks beside it."""
    b.box(M @ T(0, 0, .11), (.16, .22, .10), "Bronze fittings", .02)
    b.box(M @ T(0, 0, .165), (.10, .16, .02), "Cabin light")
    b.box(M @ T(0, .15, .17), (.20, .03, .20), "Rib wood", .01)


def fittings(k):
    """Windows, hatches, ropes, tanks and lamps of one hull. The rope and its eyes come apart: they show only from nearby."""
    rnd, b, near = random.Random(70 + k), Part(), Part()
    for q in range(-4, 5):                                       # the helm looks ahead through a band of panes just behind the collar
        window(b, facing(Y0 + 4.3, 180 + q * 15.5, .03), .52, 1.35, q % 3 == 0, 1 if q > 0 else -1)
    for z, spans in ((-11.55, ((-54.5, -37.5), (5.5, 10), (15.2, 28.5 + 4.5 * (k == 2)))), (-14.6, ((-46.8, -37), (11.4, 26.4)))):       # rows at eye height along both decks
        for side in (1, -1):
            for a, c in spans:
                y = a + rnd.uniform(0, 1)
                while y < c:
                    n, lit = rnd.choice((2, 2, 3)), rnd.random() < .72
                    for i in range(n):
                        if y + .95 * i < c:
                            window(b, facing(y + .95 * i, deg_at(y, z, side)), .86, .52, lit, side)
                    y += .95 * n + rnd.choice((1.5, 2.6, 3.8))
    for y, d in ((-52, 20), (-39, -25), (-33.5, 28), (-28, -60), (3, 62), (8.5, -28), (19, 25), (30, -32), (36, 60), (39, -75)):
        lid(b, facing(y, d, .03))
        lamp(b, facing(y - .95, d, .03))
    for d in ROPE:                                               # a rope to hold on to, from bow to tail, through an eye every 2.4 m
        eyes = [-54 + 2.4 * i for i in range(41)]
        rope = [skin(a + (c - a) * u, d, .25 - .025 * math.sin(math.pi * u)) for a, c in zip(eyes, eyes[1:]) for u in (0, .25, .5, .75)] + [skin(eyes[-1], d, .25)]
        near.tube(rope, .022, "Cord", 6)
        for y in eyes:
            M = facing(y, d, .02)
            near.tube([M @ Vector((0, 0, 0)), M @ Vector((0, 0, .22))], .022, "Bronze fittings", 6)
            near.lathe(M, [(.07, 0), (.07, .05), (.03, .06)], "Bronze fittings", 8)
            near.lathe(M @ T(0, 0, .25) @ Matrix.Rotation(rad(90), 4, "X"), [(.058, -.012), (.058, .012), (.031, .012), (.031, -.012), (.058, -.012)], "Bronze fittings", 10)
    for side in (1, -1):                                         # the waist carries the garden's water, in tanks strapped to the hull
        for row, d in enumerate((42, 82)):
            for i in range(6):
                y = -28.6 + 4.35 * i + 2.1 * row
                if y > -2.6:
                    continue
                out = facing(y, side * d).col[2].to_3d()
                c = [skin(y + t, side * d) for t in (-1.75, 1.75)]
                off = max((skin(y + t, side * d) - (c[0] + (c[1] - c[0]) * (t / 3.5 + .5))).dot(out) for t in (-1, 0, 1)) + .56
                c = [p + out * off for p in c]
                ax = (c[1] - c[0]).normalized()
                ox = (out - ax * out.dot(ax)).normalized()
                L = Matrix((ox, ax.cross(ox), ax)).transposed().to_4x4()
                L.translation = (c[0] + c[1]) / 2
                r, mat = .43, rnd.choice(("Tank green", "Tank green", "Hull white worn"))
                b.lathe(L, [(0, -1.75), (.20, -1.71), (.35, -1.58), (r, -1.34), (r, 1.34), (.35, 1.58), (.20, 1.71), (0, 1.75)], mat, 20)
                for t in (-.95, .95):
                    b.lathe(L @ T(0, 0, t), [(r - .01, -.07), (r + .03, -.05), (r + .03, .05), (r - .01, .07)], "Bare alloy", 20)
                    b.box(L @ T(-.38, 0, t), (.42, .34, .16), "Rib wood", .02)
                b.tube([L @ Vector((0, 0, 1.70)), L @ Vector((0, 0, 1.95)), L @ Vector((-.3, 0, 2.05))], .045, "Bronze fittings", 8)
    return b, near


def drive():
    """Astern the strakes part and stand on hoops, like staves on a cask. Between them one sees the amber that moves the ship, calm and without a nozzle."""
    b, glow = Part(), Part()

    def hoop(y, pts, w, h, mat):
        c = Vector((0, y, -line(y)[0]))
        b.beam(pts, [(p - c).normalized() for p in pts], w, h, mat, .012, closed=True)
        return c
    for i in range(9):
        y = TAIL + 1.6 + HOOPS * i
        if y > Y1 - 1:
            break
        c = hoop(y, [skin(y, 360 * j / 54, -.13 - .05 * ring_gap(y)) for j in range(54)], .17, .10, "Bronze fittings")
        for j in range(6):                                       # spokes carry the hoop on the core
            p = skin(y, 60 * j + 30, -.13)
            b.tube([c + (p - c) * .34, p], .035, "Bare alloy", 6)
    for i in range(7):                                           # where the core is held
        y = TAIL + 2.7 + HOOPS * i
        hoop(y, [skin(y, 360 * j / 32, 0, .60) for j in range(32)], .12, .05, "Bare alloy")
    core = ((TAIL + 1.55, .30), (TAIL + 2.7, .46), (TAIL + 4.75, .50), (TAIL + 6.8, .52), (TAIL + 8.85, .51), (TAIL + 10.9, .49), (TAIL + 12.95, .46), (TAIL + 15, .42), (Y1 - 3.2, .32), (Y1 - 2.9, .10))
    glow.rows([[skin(y, 360 * j / 32, 0, f) for j in range(32)] for y, f in core], lambda i, j: "Bare alloy" if i < 1 or i > 7 else "Engine core", True, ("Bare alloy", "Bare alloy"))
    for s in range(5):                                           # strands stand out of the fire, wound round it
        for w in (1, -1):
            pts = [skin(TAIL + 2.8 + 12 * i / 40, 72 * s + w * 9 * i, 0, .565) for i in range(41)]
            b.tube(pts, .022, "Bronze fittings", 5)
    return b, glow


# ------------------------------------------------ the shelf of a ground, seen from below: what lies between a hull and the glass
def under(x, y, d=0.0):
    return Vector((x, y, -9.86 - 2.0 * (1 - (x / SHELF) ** 2) - d))


def shelf(k):
    b, rnd, n = Part(), random.Random(500 + k), 21
    ys = [GARDEN[0] - .4 + (GLASS_END + .9 - GARDEN[0]) * i / n for i in range(n + 1)]
    for s in (1, -1):
        def X(y, t):
            w = line(y)[2] - .28
            return s * (w + (SHELF - w) * t)                     # noqa: B023

        def out(x):
            return Vector((4.0 * x / SHELF ** 2, 0, -1)).normalized()

        for i, y in enumerate(ys):                               # knees: curved timbers from the hull out to the edge
            pts, big = [under(X(y, t / 8), y) for t in range(9)], i % 4 == 0 or i == n
            b.beam(pts, [out(p.x) for p in pts], .30 if big else .15, .30 if big else .17, "Rib wood", .025)
        for i, (y, y1) in enumerate(zip(ys, ys[1:])):
            kind = (i * 3 + (s > 0) * 2 + k) % 5
            ya, yb = y + (.17 if i % 4 == 0 else .095), y1 - (.17 if (i + 1) % 4 == 0 or i + 1 == n else .095)      # from knee to knee
            at = lambda t, v, d=0.0: under(X(ya + (yb - ya) * v, t), ya + (yb - ya) * v, d)     # noqa: E731, B023

            def sheet(m, down, mat):                             # a skin over the whole field, seen from below
                r = [[at(t / m, v, down(t / m, v)) for t in range(m + 1)] for v in (0, .2, .5, .8, 1)]     # noqa: B023
                b.rows([q[::-1] for q in r] if s > 0 else r, mat)     # noqa: B023
            if kind in (0, 3):                                   # the belly of a bed: boards bent round its soil
                bulge = lambda t, v: .05 + .34 * (math.sin(math.pi * t) * math.sin(math.pi * v)) ** .6 if 0 < t < 1 and 0 < v < 1 else .05      # noqa: E731
                sheet(10, bulge, lambda a, j: "Weathered wood" if j % 2 else "Hull white worn")
                for t in (.25, .5, .75):
                    b.tube([at(t, v, bulge(t, v) + .03) for v in (.02, .2, .5, .8, .98)], .03, "Cord", 6)
            elif kind == 1:                                      # a pane where one sees the roots
                sheet(6, lambda t, v: -.20, "Soil")
                for q in range(15):
                    t, v, turn = rnd.uniform(.03, .97), .03 + .94 * (q % 2), rnd.gauss(0, .35)
                    way, pts = (1 if v < .5 else -1), []
                    for step in range(13):                       # from a knee into the field, thinner and thinner
                        pts.append(at(t, v, -.185 + .055 * math.sin(step * .9 + q) ** 2))
                        turn = .75 * turn + rnd.gauss(0, .30)
                        t, v = min(.98, max(.02, t + .018 * turn)), min(.98, max(.02, v + way * .055))
                        if step in (4, 7):                       # and it forks
                            f, g, u, fork = t, v, turn + rnd.choice((-1.6, 1.6)), []
                            for c in range(6):
                                fork.append(at(f, g, -.17 + .01 * c))
                                u += rnd.gauss(0, .35)
                                f, g = min(.98, max(.02, f + .022 * u)), min(.98, max(.02, g + way * .035))
                            b.tube(fork, [.013 - .002 * c for c in range(6)], "Root", 5)
                    b.tube(pts, [.032 - .0023 * c for c in range(13)], "Root", 6)
                sheet(6, lambda t, v: .05, "Glass")
                for t in (.02, .34, .66, .98):
                    b.beam([at(t, 0), at(t, 1)], out(X(y, t)), .09, .12, "Rib wood", .015)
            elif kind == 2:                                      # the warm breath of the beds goes out between slats
                sheet(6, lambda t, v: -.16, lambda a, j: "Warm vent" if 1 <= j <= 4 else "Seam")
                for t in range(13):
                    u = .03 + .94 * t / 12
                    b.beam([at(u, 0), at(u, 1)], out(X(y, u)), .068 * abs(X(y, 1) - X(y, 0)) * .8, .05, "Hull white worn" if t in (0, 1, 11, 12) else "Weathered wood", .012)
            else:                                                # plain boards, a round lid in the middle
                sheet(9, lambda t, v: .05 + .018 * (round(t * 9) % 2), lambda a, j: "Hull white" if j % 3 else "Hull white worn")
                z = out(X((y + y1) / 2, .55))
                M = Matrix((Vector((0, 1, 0)).cross(z), Vector((0, 1, 0)), z)).transposed().to_4x4()
                M.translation = at(.55, .5, .06)
                lid(b, M, .36)
        for t, r, mat in ((.18, .085, "Bronze fittings"), (.25, .055, "Tank green"), (.80, .07, "Bronze fittings")):       # water out, water back, and the heat of the beds
            pts = [under(X(y, t), y) + out(X(y, t)) * .44 for y in ys]
            b.tube(pts, r, mat, 10)
            for p in pts[::2]:
                M = Matrix((Vector((0, 0, 1)), Vector((1, 0, 0)), Vector((0, 1, 0)))).transposed().to_4x4()
                M.translation = p
                b.lathe(M, [(r - .005, -.06), (r + .03, -.04), (r + .03, .04), (r - .005, .06)], "Bare alloy", 10)
        side = Vector((s * .6, 0, -.8))                          # the gunwale: where the ground ends, and the glass begins
        b.beam([Vector((s * (SHELF + .02), y, -10.02)) for y in ys], side, .34, .34, "Hull white", .05)
        b.beam([Vector((s * (SHELF + .02), y, -10.02)) + side * .335 for y in (ys[0] + .03, *ys[1:-1], ys[-1] - .03)], side, .12, .03, "Marigold marking", .01)
    return b


# ------------------------------------------------ the garden as it shows through the glass. A game hides it where the finished garden is shown
HOLES = ((-.95, .95, -36.9, -30.5), (-2.45, -.95, -36.1, -33.8), (-.95, .95, -1.9, 3.9), (-2.45, -.95, 1.55, 3.9))
path = lambda y, k: 1.9 * math.sin((y + 36) / 6.3 + 2.1 * k)     # noqa: E731
LIB = {}


def tree(b, file, shape, M):
    """One of the real trees in its plainest version, in this model's own colors."""
    if file not in LIB:
        old = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=os.path.join(os.path.dirname(HERE), "plants", file, file + "_LOD2.glb"))
        new = [o for o in bpy.data.objects if o not in old]
        bpy.context.view_layer.update()
        LIB[file] = {o.name.split(".")[0]: ([o.matrix_world.to_3x3() @ v.co for v in o.data.vertices], [tuple(p.vertices) for p in o.data.polygons]) for o in new if o.type == "MESH" and not o.name.startswith("Coll")}
        for o in new:
            bpy.data.objects.remove(o)
    for part, mat in (("Wood", "Rib wood"), ("Leaves", "Leaf" if file == "elm" else "Leaf pale")):
        v, f = LIB[file][f"{shape}_{part}"]
        n = len(b.v)
        b.v += [tuple(M @ p) for p in v]
        b.f += [tuple(i + n for i in q) for q in f]
        b.m += [NAMES.index(mat)] * len(f)


def garden(k):
    b, rnd, step = Part(), random.Random(900 + k), .5
    for i in range(round(11.5 / step)):
        for j in range(round((GARDEN[1] - GARDEN[0]) / step)):
            x, y = -5.75 + (i + .5) * step, GARDEN[0] + (j + .5) * step
            if any(a - .1 < x < c + .1 and p - .1 < y < q + .1 for a, c, p, q in HOLES):
                continue
            on = abs(x - path(y, k)) < .9 or y < GARDEN[0] + 3.2 or y > GARDEN[1] - 3.2
            z = -G if on else -G + .14
            b.face([(x + a * step / 2, y + c * step / 2, z) for a, c in ((-1, -1), (1, -1), (1, 1), (-1, 1))], "Path" if on else "Soil")
            if on:
                continue
            kind = (int((y + 40) // 2.5) + k + (x > path(y, k))) % 4
            for _ in range(2):
                h, o = (.95, .30, .48, .32)[kind] * rnd.uniform(.75, 1.15), Vector((x + rnd.uniform(-.2, .2), y + rnd.uniform(-.2, .2), z))
                for q in range(6):
                    a = rnd.uniform(0, 6.28)
                    d = Vector((math.cos(a), math.sin(a), 0))
                    w, up = Vector((-d.y, d.x, 0)) * h * .22, Vector((0, 0, h))
                    b.face([o + d * .02, o + d * h * .35 + w + up * .6, o + d * h * .75 + up * .8, o + d * h * .35 - w + up * .65], "Leaf pale" if kind == 1 else "Leaf")
                    if kind == 3 and q < 2 and abs(x) < 5:
                        b.box(Matrix.Translation(o + d * .1 + up * .9), (.07, .07, .04), "Blossom")
    for s in (1, -1):
        b.beam([Vector((s * 5.62, y, -G - .05)) for y in GARDEN], Vector((0, 0, 1)), .30, .50, "Weathered wood", .03)
    for file, shape, x, y in (("elm", "elm_b", -3.4, -24.5), ("birch", "birch_a", 3.6, -17.5), ("elm", "elm_c", 3.7, -9), ("elm", "elm_young", -3.9, -13), ("birch", "birch_a", 3.5, -4.5)):
        y += (k - 1) * 1.7
        x = x if abs(x - path(y, k)) > 1.4 else -x
        tree(b, file, shape, T(x, y, -G + .1) @ Matrix.Rotation(rnd.uniform(0, 6), 4, "Z"))
    return b


# ------------------------------------------------ the glass: panes 4 cm thick in wooden ribs, between three hulls
NA, E0, E1 = 8, 31.0, 89.0
PITCH = (GLASS_END - GARDEN[0]) / 21


def sail(g, i, y):
    """Between two grounds the glass stands out like a sail."""
    u = i / NA
    c = max(0, math.sin(math.pi * min(1, max(0, (y - GARDEN[0]) / (GARDEN[1] - GARDEN[0])))))
    return polar(120 * g + E0 + (E1 - E0) * u, 11.75 + 2.2 * (.35 + .65 * c ** .7) * max(0, math.sin(math.pi * u)) ** .8, y)


def pane(b, P, thick=.04, edge=.045):
    """P: four corners. The pane has an outer face, an inner face and edges."""
    c = sum(P, Vector()) / 4
    n = (P[2] - P[0]).cross(P[3] - P[1]).normalized()
    if n.dot(Vector((c.x, 0, c.z))) < 0:
        P, n = P[::-1], -n
    P = [p + (c - p).normalized() * edge for p in P]
    outer, inner = [p + n * thick / 2 for p in P], [p - n * thick / 2 for p in P]
    b.face(outer, "Glass")
    b.face(inner[::-1], "Glass")
    for i in range(4):
        j = (i + 1) % 4
        b.face([outer[i], inner[i], inner[j], outer[j]], "Glass")


def clear_runs(pts, closed, give):
    """The stretches of a line that no hull is in the way of."""
    runs, run = [], []
    for p in pts + (pts[:1] if closed else []):
        if seat(p, give)[1]:
            runs.append(run)
            run = []
        else:
            run.append(p)
    return [r for r in runs + [run] if len(r) > 1]


def timber(b, pts, w, h, mat, closed=False):
    """A rib that follows the glass, standing a third out of it and the rest inward. Where a hull is in its way, it ends."""
    for r in clear_runs(pts, closed, h * .7):
        ups = [Vector((p.x, 0, p.z)).normalized() for p in r]
        b.beam([p - u * h * .62 for p, u in zip(r, ups)], ups, w, h, mat, min(w, h) * .14)


def glass():
    gl, fr = Part(), Part()
    ys = [GARDEN[0] + PITCH * i for i in range(22)]
    for g in range(3):
        for y, y1 in zip(ys, ys[1:]):
            for a in range(NA):
                pane(gl, [sail(g, a, y), sail(g, a + 1, y), sail(g, a + 1, y1), sail(g, a, y1)])
        for i, y in enumerate(ys):
            big = i % 4 == 0 or i == 21
            timber(fr, [sail(g, a / 3, y) for a in range(3 * NA + 1)], .34 if big else .11, .46 if big else .20, "Rib wood" if big else "Weathered wood")
            if big:                                              # a bronze shoe where the rib stands on the gunwale
                for a, e in ((0, E0), (NA, E1)):
                    fr.box(Matrix.Translation(sail(g, a, y)) @ Matrix.Rotation(rad(-120 * g - e), 4, "Y") @ T(0, .013, .05), (.53, .52, .62), "Bronze fittings", .04)
        for a in range(NA + 1):
            rim = a in (0, NA)
            timber(fr, [sail(g, a, y) for y in ys], .22 if rim else .10, .30 if rim else .17, "Hull white" if rim else "Weathered wood")
    fine = []                                                    # the bow: the same glass closes to a bud, and one looks through it down the whole garden
    for (y, r), (z, q) in zip(FRONT, FRONT[1:]):
        fine += [(y, r), ((y + z) / 2, (r + q) / 2 + .12)] if y > -46 else [(y, r)]
    fine.append(FRONT[-1])

    def rim_at(y, r):                                            # how far round a hull reaches up to the glass
        return max([a / 4 for a in range(0, 180) if seat(polar(a / 4, r, y), .03)[1]] or [0])
    S = 8
    ring = [[[polar(120 * g + e + (120 - 2 * e) * a / S, r, y) for a in range(S + 1)] for g in range(3)] for y, r, e in [(y, r, rim_at(y, r)) for y, r in fine]]
    for i, (near_, far) in enumerate(zip(ring, ring[1:])):
        for g in range(3):
            for a in range(S):
                pane(gl, [near_[g][a], near_[g][a + 1], far[g][a + 1], far[g][a]])
    for i, (y, r) in enumerate(fine):
        last = i == len(fine) - 1
        if i:
            e = rim_at(y, r)
            for g in range(3) if e else (0,):
                turn = (120 - 2 * e) if e else 360
                pts = [polar(120 * g + e + turn * a / 40, r, y) for a in range(41 if e else 40)]
                timber(fr, pts, .2 if last else .11, .20, "Rib wood" if last else "Weathered wood", not e)
    for g in range(3):
        for a in range(S + 1):
            big = a in (0, 2, 6, S)
            timber(fr, [r[g][a] for r in ring], .24 if big else .09, (.20 if a in (0, S) else .36) if big else .17, "Rib wood" if big else "Weathered wood")
    for g in range(3):                                           # each hull sends a stem of white planks to the middle: three boats, tied together at the bow
        way = [(-50.1, 9.85), (-51, 9.2), (-51.8, 8.45), (-52.6, 7.55), (-53.4, 6.4), (-54.1, 5.2), (-54.85, 3.7), (-55.35, 2.2), (-55.55, .9)]
        mid = [Vector((0, y, -r)) for y, r in way]
        for s in (-1, 0, 1):
            pts = [spin(g) @ (p + Vector((s * (.80 - .44 * i / 8), 0, 0))) for i, p in enumerate(mid)]
            ups = []
            for i in range(len(mid)):
                d = mid[min(i + 1, 8)] - mid[max(i - 1, 0)]
                ups.append((spin(g).to_3x3() @ Vector((0, d.z, -d.y))).normalized())
            ups = [u if u.dot(spin(g).to_3x3() @ Vector((0, -1, -1))) > 0 else -u for u in ups]
            fr.beam([p + u * .065 for p, u in zip(pts, ups)], ups, [.78 - .44 * i / 8 for i in range(9)], .26 if s else .34, "Hull white" if s else "Hull white worn", .04)
        for i in (1, 4, 7):                                      # bands hold the planks of a stem
            p, u = spin(g) @ mid[i], ups[i]
            x = spin(g).to_3x3() @ Vector((1, 0, 0))
            w = 1.19 - .66 * i / 8 + .06
            fr.beam([p + x * q * w + u * .30 for q in (-1, 1)], u, .16, .13, "Bronze fittings", .02)
    M = T(0, FRONT[-1][0], 0) @ Matrix.Rotation(rad(90), 4, "X")
    fr.lathe(M, [(1.30, -.30), (1.30, .34), (1.22, .42), (.98, .43), (.90, .47), (.72, .47), (.66, .43), (0, .43)], ["Hull white worn", "Hull white", "Hull white", "Marigold marking", "Marigold marking", "Marigold marking", "Hull white"], 36)
    for g in range(3):                                           # booms between the hulls, and the stays from their tips to bows and tails: along them one tends the glass
        for y, far in ((GARDEN[0], -54.5), (GLASS_END, 38.0)):
            foot, tip = sail(g, NA / 2, y), polar(120 * g + 60, 17.9, y)
            out = (tip - foot).normalized()
            Q = Matrix((Vector((0, 1, 0)).cross(out), Vector((0, 1, 0)), out)).transposed().to_4x4()
            Q.translation = foot
            high = (tip - foot).length
            fr.lathe(Q, [(.27, -.1), (.27, .25), (.21, .32), (.17, high * .55), (.11, high - .25)], ["Bronze fittings", "Bronze fittings", "Rib wood", "Rib wood"], 12)
            fr.lathe(Q @ T(0, 0, high), [(.115, -.34), (.17, -.30), (.17, -.14), (.12, -.10), (0, -.08)], "Bronze fittings", 12)
            for q in range(1, 5):
                fr.tube([Q @ Vector((0, s * .30, .25 + q * (high - .6) / 5)) for s in (-1, 1)], .022, "Bronze fittings", 5)
            for h, d in ((-g % 3, 82), ((-g - 1) % 3, -82)):
                fr.tube([tip - out * .22, spin(h) @ skin(far, d, .16)], .03, "Cord", 6)
                fr.lathe(spin(h) @ facing(far, d, .02), [(.13, 0), (.13, .06), (.06, .09), (.05, .18), (0, .19)], "Bronze fittings", 10)
        fr.tube([polar(120 * g + 60, 17.68, y) for y in (GARDEN[0], GLASS_END)], .03, "Cord", 6)
    return gl, fr


def middle():
    """Inside the glass: the day lamp and the garden's two end walls."""
    b, N = Part(), 72
    for y, d in ((GARDEN[0] - .15, 1), (GARDEN[1] + .15, -1)):
        rnd = random.Random(int(y * 10))
        for i in range(36):                                      # a trellis with panes, where beans and ivy climb: one looks from the commons down the whole garden
            a0, a1 = 10 * i, 10 * (i + 1)
            P = [seat(polar(a, r, y))[0] for a, r in ((a0, 6.2), (a1, 6.2), (a1, 11.3), (a0, 11.3))]
            b.face([p + Vector((0, .02, 0)) for p in P], "Glass")
            b.face([p - Vector((0, .02, 0)) for p in P][::-1], "Glass")
            b.beam([P[0], P[3]], Vector((0, d, 0)), .09 if i % 3 else .20, .14 if i % 3 else .22, "Weathered wood" if i % 3 else "Rib wood")
            for q in range(rnd.choice((2, 2, 3)) if i % 4 else 1):   # climbers hang in masses, thick where the light is
                r, lean = 10.6 - 3.6 * rnd.random() ** 1.6, rnd.uniform(-3, 3)
                c = polar(a0 + 5 + lean, r, y)
                if any((c - spin(g) @ Vector((-3.8, y, -G + 1.15))).length < 2.1 for g in range(3)):
                    continue                                     # the cabins' doors stay free
                wide = rnd.uniform(.55, .95)
                for e in range(36):                              # large dark leaves behind, small pale ones before them, each a little nearer than the last
                    back = e < 10
                    o = seat(c + polar(rnd.uniform(0, 360), wide * 1.1 * math.sqrt(rnd.random()), 0))[0] + Vector((0, d * (.17 + .02 * e if back else .25 + .015 * e), 0))
                    g, l = rnd.uniform(0, 6.28), rnd.uniform(.34, .48) if back else rnd.uniform(.16, .25)
                    u, v = Vector((math.cos(g), d * rnd.uniform(-.2, .3), math.sin(g))) * l, Vector((-math.sin(g), 0, math.cos(g))) * l * .55
                    b.face([o - u, o - v, o + u, o + v], "Leaf deep" if back else "Leaf" if e % 3 else "Leaf pale")
        for r in (7.9, 9.6, 11.2):
            for run in clear_runs([polar(5 * i, r, y + d * .03) for i in range(72)], True, .05):
                b.beam(run, Vector((0, d, 0)), .09, .13, "Weathered wood")
        for i in range(12):
            b.beam([polar(30 * i, 1.25, y + .06), polar(30 * i, 6.1, y + .06)], Vector((0, d, 0)), .10, .14, "Rib wood")
        for r in (3.6, 6.1):
            b.beam([polar(6 * i, r, y + .06) for i in range(60)], Vector((0, d, 0)), .12, .18, "Rib wood", closed=True)
        for g in range(3):                                       # the cabins' doors
            M = spin(g) @ T(-3.8, y + d * .22, -G + 1.15)
            for i in range(5):                                   # five planks between two posts, under a lintel with a lamp
                b.box(M @ T(-.48 + .24 * i, 0, 0), (.225, .07, 2.2), "Weathered wood" if i % 2 else "Mended wood grey", .012)
            for s in (1, -1):
                b.box(M @ T(s * .72, 0, .05), (.20, .26, 2.42), "Rib wood", .03)
                b.box(M @ T(0, d * .05, s * .75), (1.18, .05, .10), "Bronze fittings", .01)
            b.box(M @ T(0, 0, 1.33), (1.9, .32, .18), "Rib wood", .03)
            b.box(M @ T(0, d * .19, 1.33), (1.1, .05, .07), "Marigold marking", .01)
            b.box(M @ T(0, d * .05, .25), (.34, .05, .34), "Cabin light")
    b.tube([Vector((0, y, 0)) for y in (GARDEN[0] + .5, GARDEN[1] - .5)], .15, "Day lamp", 16)
    for y in range(GARDEN[0] + 5, GARDEN[1], 9):
        for g in range(3):
            b.tube([polar(120 * g + 60, .15, y), polar(120 * g + 60, 11.5, y)], .018, "Bare alloy", 6)
    return b


def commons():
    """What one sees through the bow: a deck, the long table, the galley, lamps. A game hides it where the finished commons is shown."""
    b, w = Part(), lambda y: math.sqrt(max(0, (next(r + (q - r) * (y - a) / (c - a) for (a, r), (c, q) in zip(FRONT, FRONT[1:]) if a >= y >= c) - .45) ** 2 - G * G))     # noqa: E731
    ys = [-36.4 - .6 * i for i in range(23)]
    for y, y1 in zip(ys, ys[1:]):
        n = 12
        for i in range(n):
            u0, u1 = -1 + 2 * i / n, -1 + 2 * (i + 1) / n
            b.face([(u0 * w(y1), y1, -G), (u1 * w(y1), y1, -G), (u1 * w(y), y, -G), (u0 * w(y), y, -G)], "Weathered wood" if (i + int(-y * 2)) % 5 else "Mended wood")
    b.box(T(1.4, -43, -G + .74), (1.05, 6.2, .07), "Rib wood", .02)
    for s in (1, -1):
        b.box(T(1.4 + s * .95, -43, -G + .44), (.34, 6.0, .06), "Weathered wood", .02)
        for y in (-45.6, -43, -40.4):
            b.box(T(1.4 + s * .95, y, -G + .21), (.28, .08, .41), "Rib wood")
    for y in (-45.4, -43, -40.6):
        b.box(T(1.4, y, -G + .36), (.8, .10, .70), "Rib wood")
    b.box(T(3.5, -38.4, -G + .46), (.7, 2.6, .92), "Hull white worn", .02)
    b.box(T(3.5, -38.4, -G + .945), (.8, 2.7, .05), "Rib wood", .01)
    for i in range(9):                                           # lamps on long cords over the table, hung where somebody sat last
        x, y, z = 1.4 + .9 * math.sin(i * 2.4), -46.2 + .85 * i, -G + 2.5 + .7 * math.sin(i * 1.7)
        b.lathe(T(x, y, z), [(0, -.20), (.15, -.14), (.20, 0), (.15, .14), (.04, .19)], "Cabin light", 12)
        b.tube([Vector((x, y, z + .18)), Vector((x, y, z + 2.2 + .3 * (i % 3)))], .012, "Cord", 5)
    rnd = random.Random(5)
    for x, y in ((-3.4, -39), (3.2, -46.5), (-1.2, -48.2), (-3.7, -41.5)):
        b.lathe(T(x, y, -G), [(.24, 0), (.34, .5), (.30, .5), (.28, .42), (0, .42)], "Bronze fittings", 14)
        for q in range(60):
            a, h = rnd.uniform(0, 6.28), rnd.uniform(.3, 1.3)
            c = Vector((x + math.cos(a) * h * .35, y + math.sin(a) * h * .35, -G + .45 + h * .9))
            e, f = (Vector([rnd.gauss(0, .13) for _ in range(3)]) for _ in range(2))
            b.face([c + e, c + f, c - e, c - f], "Leaf" if q % 3 else "Leaf pale")
    return b


# ------------------------------------------------ astern of the glass: a planked body that draws in to the mouth of the bay, which looks aft
BODY = ((4.0, 11.75, 0), (7, 11.8, 0), (10, 11.75, 0), (14, 11.4, .02), (18, 11.1, .08), (21, 10.94, .17), (24, 10.6, .33), (27, 10.2, .62), (29.5, 10, .93), (31, 10, 1))
AROUND = 144


def frame(y, grow=0.0, k_=None):
    """Once round the body: a circle at the glass, the mouth of the bay at the end."""
    y_ = min(MOUTH, max(GLASS_END, y))
    (a, r0, k0), (c, r1, k1) = next((p, q) for p, q in zip(BODY, BODY[1:]) if p[0] <= y_ <= q[0])
    u = (y_ - a) / (c - a)
    r, k_ = r0 + (r1 - r0) * u, k0 + (k1 - k0) * u if k_ is None else k_
    out = []
    for i in range(AROUND):
        t = 2 * math.pi * i / AROUND
        c, e = math.cos(t), math.sin(t)
        f = (abs(e / (7.85 + grow)) ** 9 + abs(c / (4.25 + grow)) ** 9) ** (-1 / 9)
        q = (r + grow) * (1 - k_) + f * k_
        out.append(Vector((q * e, y, -q * c - .2 * k_)))
    return out


def body():
    b, rnd, W = Part(), random.Random(44), 4
    grid = list(np.linspace(GLASS_END + .05, MOUTH, 24))
    seats = [[seat(p, .03) for p in frame(y, -.06)] for y in grid]
    b.rows([[p for p, _ in r] for r in seats], "Seam", True, skip=lambda i, j: all(seats[a][c % AROUND][1] for a in (i, i + 1) for c in (j, j + 1)))
    for s in range(AROUND // W):                                 # planks along, each with its own joints
        i, all_ = 0, [(s * W + w) % AROUND for w in range(W + 1)]
        while i < len(grid) - 1:
            e = min(len(grid) - 1, i + (rnd.randint(2, 5) if i == 0 else rnd.choice((4, 5, 6))))
            e = len(grid) - 1 if len(grid) - 1 - e < 2 else e
            rows, r = [], rnd.random()
            mat = ages(rnd) if r < .07 else "Rib wood" if s % 9 == 4 else "Hull white worn" if r < .25 else "Hull white"
            free = [w for w, j in enumerate(all_) if not all(seats[q][j][1] for q in range(i, e + 1))] or [0, W]
            J = all_[max(0, free[0] - 1):free[-1] + 2]           # where a hull's roof lies under it, a plank is narrower
            own = worn(rnd, grid[i:e + 1], grid[i], grid[e], 0, 1, lambda y, d: 0)
            tones = []
            for q in range(i, e + 1):
                y = grid[q] + (.012 if q == i else -.012 if q == e else 0)
                lo, hi = frame(y, -.05), frame(y, .05)
                mix = lambda A, a, c, u: A[a] + (A[c] - A[a]) * u     # noqa: E731
                row = [mix(lo, J[0], J[1], .04), mix(hi, J[0], J[1], .04), *[hi[j] for j in J[1:-1]], mix(hi, J[-2], J[-1], .96), mix(lo, J[-2], J[-1], .96)]
                if all(seat(p, 0)[1] for p in row):
                    if len(rows) > 1:
                        b.rows(rows, mat, tone=tones)
                    rows, tones = [], []
                else:
                    rows.append([seat(p, .10 if 0 < a < len(row) - 1 else .09)[0] for a, p in enumerate(row)])
                    tones.append([own[q - i][round(a * 10 / (len(row) - 1))] for a in range(len(row))])
            if len(rows) > 1:
                b.rows(rows, mat, tone=tones)
            i = e
    for y in (GLASS_END + .1, 9.9, 16.5, 23.2):                  # hoops hold the planks, and the hulls to each other
        for r in clear_runs(frame(y, .03), True, .1):
            b.beam(r, [Vector((q.x, 0, q.z)).normalized() for q in r], .42, .20, "Rib wood", .03)
    lips = [[p + Vector((0, d, 0)) for p in frame(MOUTH, g)] for d, g in ((-.3, .05), (-.3, .30), (.12, .30), (.18, .22), (.18, -.20), (-.3, -.28))]
    b.rows(lips, lambda i, j: ("Rib wood", "Rib wood", "Marigold marking", "Hull white", "Rib wood")[i], True)
    return b


def bay():
    """What one sees of the bay from outside. A game hides it where the finished cargo bay is shown."""
    b = Part()
    b.rows([[p + Vector((0, y - MOUTH, 0)) for p in frame(MOUTH, -.30)] for y in (MOUTH - .3, MOUTH - 17)], lambda i, j: "Weathered wood" if 24 < j < 120 else "Bare alloy", True)
    b.face([p + Vector((0, -16.99, 0)) for p in frame(MOUTH, -.30)], "Hull white worn")
    for x in (-4.5, 0, 4.5):
        b.box(T(x, MOUTH - 8, 3.55), (.3, 13, .08), "Cabin light")
    for y in range(15, 31, 3):
        pts = [p + Vector((0, y - MOUTH, 0)) for p in frame(MOUTH, -.27)[30:115]]
        b.beam(pts, [Vector((-p.x, 0, -p.z)) for p in pts], .22, .21, "Rib wood", .02)
    return b


# ------------------------------------------------ what moves: airlocks, docking port, bay doors, lamps that defend, lifeboats, and the points a game needs
NODE = {}
top = bpy.data.objects.new("OpenHorizon", None)
sc.collection.objects.link(top)


def mark(name, M, parent=None, **extras):
    """An empty. Its -Y says which way it points, its +Z what is up there."""
    e = NODE[name] = bpy.data.objects.new(name, None)
    sc.collection.objects.link(e)
    e.parent = parent or top
    e.matrix_world = M
    for a, v in extras.items():
        e[a] = v
    bpy.context.view_layer.update()
    return e


def aim(p, d, up=Vector((0, 0, 1))):
    """Axes at p whose -Y points along d."""
    y = -d.normalized()
    z = up - y * up.dot(y)
    z = z.normalized() if z.length > .05 else y.orthogonal().normalized()
    M = Matrix((y.cross(z), y, z)).transposed().to_4x4()
    M.translation = p
    return M


def put(part, name, k=0, at=None, parent=None, near=0, check=True):
    o = NODE[name] = part.make(name, k, parent=parent or top, at=at, near=near, check=check)
    return o


def solid(name, pts, k=0, parent=None):
    """A convex body that things bump into. Never drawn."""
    import bmesh
    bm = bmesh.new()
    for q in pts:
        bm.verts.new(q)
    bmesh.ops.convex_hull(bm, input=bm.verts)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = NODE[name] = bpy.data.objects.new(name, me)
    sc.collection.objects.link(o)
    o.parent = parent or top
    o.matrix_world = spin(k)
    o.hide_render = True
    return o


block = lambda a, c: [Vector((x, y, z)) for x in (a[0], c[0]) for y in (a[1], c[1]) for z in (a[2], c[2])]     # noqa: E731   the corners of a box


# ---- airlocks: a porch of planks lets an upright door out through the round of the hull
LY, LF, LX = 12.4, -13.1, 5.06                                   # middle of the door, the deck's floor, the front of the porch


def porch(k, n):
    b, inner, door, idoor, near = Part(), Part(), Part(), Part(), Part()
    y0, y1, z0, z1 = LOCK[0] + .012, LOCK[1] - .012, LF - .26, LF + 2.72
    # cheeks and roof: boards from deep in the hull out to the front, the roof bent like a boat's cabin
    arch = [Vector((0, y0, z0)), Vector((0, y0, LF + 2.1))] + [Vector((0, LY + (y0 - LY) * math.cos(rad(a)), LF + 2.1 + .62 * math.sin(rad(a)))) for a in range(15, 180, 15)] + [Vector((0, y1, LF + 2.1)), Vector((0, y1, z0))]
    for a, c in zip(arch, arch[1:]):
        mid = (a + c) / 2 - Vector((0, LY, LF + 1.1))
        out, run = Vector((0, mid.y, mid.z)), c - a
        out = (out - run * out.dot(run) / run.length_squared).normalized()
        nb = max(1, round(run.length / .36))
        for q in range(nb):
            p, s = a + run * (q + .5) / nb, run.length / nb
            M = Matrix((Vector((1, 0, 0)), out.cross(Vector((1, 0, 0))), out)).transposed().to_4x4()
            M.translation = Vector((3.02 + (LX - 3.02) / 2, p.y, p.z)) - out * .05
            b.box(M, (LX - 3.02, s - .012, .10), "Hull white worn" if (q + int(p.z * 9)) % 3 == 0 else "Hull white", .012)
    b.box(T((3.02 + LX) / 2, LY, z0 + .05), (LX - 3.02, y1 - y0 - .22, .10), "Hull white worn", .01)
    F = T(LX, LY, 0)                                             # the front: a stout frame, marigold round the opening, a step to stand on
    for s in (1, -1):
        b.box(F @ T(-.10, s * .86, LF + 1.115), (.26, .50, 2.69), "Rib wood", .03)
        b.box(F @ T(.045, s * .645, LF + 1.1), (.05, .07, 2.2), "Marigold marking", .008)
    b.box(F @ T(-.10, 0, LF + 2.40), (.26, 2.2, .36), "Rib wood", .03)
    b.box(F @ T(.045, 0, LF + 2.245), (.05, 1.36, .07), "Marigold marking", .008)
    b.box(F @ T(-.10, 0, LF - .13), (.26, 2.2, .24), "Rib wood", .03)
    b.box(F @ T(.28, 0, LF - .14), (.50, 1.9, .07), "Bare alloy", .01)
    for z in (LF - .33, LF + 2.66):                              # the rail on which the door slides aft, held off the hull
        b.beam([Vector((LX + .24, LY - .95, z + .06)), Vector((LX + .24, LY + 2.25, z + .06))], Vector((0, 0, 1)), .10, .07, "Bare alloy", .01)
        for y in (LY - .8, LY + .9, LY + 2.1):
            x = skin(y, deg_at(y, z, 1)).x if y > LY + 1 else LX - .05
            b.beam([Vector((x, y, z + .03)), Vector((LX + .30, y, z + .03))], Vector((0, 0, 1)), .07, .035, "Bronze fittings", .008)
    for s in (1, -1):                                            # grips at two heights: for whoever floats in, however tall
        for z, r in ((LF + .55, .30), (LF + 1.45, .38)):
            near.tube([Vector((LX + .03, LY + s * 1.0, z - r)), Vector((LX + .13, LY + s * 1.0, z - r + .06)), Vector((LX + .13, LY + s * 1.0, z + r - .06)), Vector((LX + .03, LY + s * 1.0, z + r))], .02, "Marigold marking", 8)
    for i in range(6):                                           # the door: upright planks, two bands, a round pane and a wheel
        door.box(T(LX + .24, LY - .5625 + .225 * i, LF + 1.11), (.10, .215, 2.34), "Weathered wood" if i % 2 else "Mended wood grey", .015)
    for z in (.36, 1.86):
        door.box(T(LX + .30, LY, LF + z), (.05, 1.30, .12), "Bare alloy", .01)
    D = T(LX + .29, LY, LF + 1.5) @ Matrix.Rotation(rad(90), 4, "Y")
    door.lathe(D, [(.25, -.02), (.25, .05), (.19, .07), (.19, .055), (0, .055)], ["Bronze fittings", "Bronze fittings", "Bronze fittings", "Cabin light"], 24)
    W = T(LX + .29, LY, LF + .98) @ Matrix.Rotation(rad(90), 4, "Y")
    door.lathe(W @ T(0, 0, .12), [(.17, 0), (.195, .02), (.17, .04), (.145, .02), (.17, 0)], "Bronze fittings", 20)
    door.tube([W @ Vector((0, 0, 0)), W @ Vector((0, 0, .15))], .03, "Bronze fittings", 8)
    for a in (0, 60, 120):
        q = W @ Matrix.Rotation(rad(a), 4, "Z")
        door.tube([q @ Vector((-.16, 0, .14)), q @ Vector((.16, 0, .14))], .012, "Bronze fittings", 5)
    for z in (LF - .24, LF + 2.56):
        for s in (-.45, .45):
            door.box(T(LX + .24, LY + s, z), (.06, .16, .20), "Bronze fittings", .01)
    # inside: one sees a chamber of boards, suits would hang aft, benches forward
    X0, X1, Y_, H_ = .85, LX - .24, (10.75, 14.05), 2.4
    board = lambda a, c, mat: inner.box(T(*[(u + v) / 2 for u, v in zip(a, c)]), [abs(v - u) for u, v in zip(a, c)], mat)     # noqa: E731
    wide = 2.88                                                  # from here outward the chamber narrows to the porch
    board((X0, Y_[0], LF - .06), (wide, Y_[1], LF), "Weathered wood")
    board((X0, Y_[0], LF + H_), (wide, Y_[1], LF + H_ + .05), "Hull white worn")
    for y in Y_:
        board((X0, y - .03, LF), (wide, y + .03, LF + H_), "Hull white")
        for z in (.55, .95):                                     # two rails, one above the other
            inner.tube([Vector((X0 + .2, y + (.10 if y < LY else -.10), LF + z)), Vector((wide - .15, y + (.10 if y < LY else -.10), LF + z))], .022, "Marigold marking", 8)
    for a, c in ((Y_[0], LY - .95), (LY + .95, Y_[1])):
        board((wide, a, LF), (wide + .05, c, LF + H_), "Hull white")
    board((wide, LY - .95, LF + 2.2), (wide + .05, LY + .95, LF + H_), "Hull white")
    board((wide, LY - .95, LF - .06), (LX - .24, LY + .95, LF), "Bare alloy")
    for s in (1, -1):
        board((wide + .05, LY + s * .95, LF), (X1, LY + s * .99, LF + 2.2), "Hull white worn")
    board((wide + .05, LY - .95, LF + 2.2), (X1, LY + .95, LF + 2.24), "Hull white worn")
    for a, c in ((Y_[0], LY - .62), (LY + .62, Y_[1])):
        board((X0 - .05, a, LF), (X0, c, LF + H_), "Hull white")
    board((X0 - .05, LY - .62, LF + 2.2), (X0, LY + .62, LF + H_), "Hull white")
    board((X0 + .25, Y_[0] + .55, LF + H_ - .05), (wide - .25, Y_[0] + .75, LF + H_ - .03), "Cabin light")
    board((X0 + .35, Y_[0] + .04, LF + .40), (wide - .2, Y_[0] + .46, LF + .46), "Rib wood")
    for i in range(5):
        idoor.box(T(X0 - .04, LY - .5 + .25 * i, LF + 1.1), (.06, .24, 2.2), "Mended wood grey" if i % 2 else "Weathered wood", .012)
    idoor.lathe(T(X0 - .005, LY, LF + 1.5) @ Matrix.Rotation(rad(90), 4, "Y"), [(.22, -.02), (.22, .03), (.16, .04), (.15, .01), (0, .01)], ["Bronze fittings", "Bronze fittings", "Bronze fittings", "Cabin light"], 20)
    FIT[k].join(b)
    put(near, f"Near_Airlock_{n:02d}", k, near=100)
    put(door, f"AirlockDoor_{n:02d}", k, T(LX + .24, LY, LF + 1.1))
    view = put(inner, f"View_Airlock_{n:02d}", k)
    put(idoor, f"AirlockInnerDoor_{n:02d}", k, T(X0 - .04, LY, LF + 1.1), view)
    G_ = spin(k)
    mark(f"Airlock_{n:02d}", G_ @ aim(Vector((LX + .3, LY, LF + 1.1)), Vector((1, 0, 0))))
    mark(f"Interact_Airlock_{n:02d}", G_ @ aim(Vector((2.6, LY - 1.2, LF + 1.3)), Vector((0, 1, 0))), view)
    mark(f"Lamp_Airlock_{n:02d}", G_ @ aim(Vector((1.9, Y_[0] + .65, LF + H_ - .08)), Vector((0, 0, -1)), Vector((0, 1, 0))), view, shape="panel", width_m=.2, length_m=1.5, length_axis="X")
    for i in (0, 1):
        mark(f"SuitRack_{2 * n - 1 + i:02d}", G_ @ aim(Vector((1.45 + .8 * i, Y_[1] - .25, LF)), Vector((0, -1, 0))), view)
    for what, mat, y in (("Safe", "Status air", -.18), ("Unsafe", "Status vacuum", .18)):
        q = Part()
        q.lathe(T(LX + .03, LY + y, LF + 2.42) @ Matrix.Rotation(rad(90), 4, "Y"), [(.075, 0), (.075, .05), (.05, .075), (0, .08)], mat, 14)
        put(q, f"Airlock_{n:02d}_Light_{what}", k, T(LX + .03, LY + y, LF + 2.42))
    solid(f"Collision_AirlockDoor_{n:02d}", block((LX + .18, LY - .68, LF - .06), (LX + .33, LY + .68, LF + 2.28)), k, NODE[f"AirlockDoor_{n:02d}"])
    solid(f"Collision_AirlockInnerDoor_{n:02d}", block((X0 - .07, LY - .62, LF), (X0 - .01, LY + .62, LF + 2.2)), k, NODE[f"AirlockInnerDoor_{n:02d}"])
    for w, (a, c) in {"Floor": ((X0, Y_[0], LF - .26), (LX, Y_[1], LF)), "Step": ((LX, LY - .95, LF - .18), (LX + .5, LY + .95, LF - .10)), "Roof": ((X0, Y_[0], LF + 2.4), (wide, Y_[1], LF + 2.5)), "Roof_b": ((wide, y0, LF + 2.22), (LX, y1, LF + 2.7)),
                      "Wall_a": ((X0, Y_[0] - .1, LF), (wide, Y_[0], LF + 2.4)), "Wall_b": ((X0, Y_[1], LF), (wide, Y_[1] + .1, LF + 2.4)), "Front_a": ((wide, Y_[0], LF), (LX, LY - .62, LF + 2.4)), "Front_b": ((wide, LY + .62, LF), (LX, Y_[1], LF + 2.4)),
                      "Back_a": ((X0 - .1, Y_[0], LF), (X0, LY - .62, LF + 2.4)), "Back_b": ((X0 - .1, LY + .62, LF), (X0, Y_[1], LF + 2.4)), "Back_c": ((X0 - .1, LY - .62, LF + 2.2), (X0, LY + .62, LF + 2.4))}.items():
        solid(f"Collision_Airlock_{n:02d}_{w}", block(a, c), k)


# ---- the docking port in the bow of hull 2: three lengths of one tube, one in the other
REACH, SLEEVE = 6.1, 3.05


def port(k=1):
    G_ = spin(k) @ BOW                                           # z ahead
    b, sl, gw, hatch, near = Part(), Part(), Part(), Part(), Part()
    b.lathe(BOW, [(.80, -2.9), (.80, .50), (.86, .60), (1.14, .60), (1.20, .54), (1.20, .22), (1.14, .16), (.93, .14), (.93, -2.9), (.80, -2.9)],
            ["Hull white worn", "Marigold marking", "Bare alloy", "Bare alloy", "Bare alloy", "Bare alloy", "Bare alloy", "Hull white", "Bronze fittings"], 48)
    for i in range(6):
        b.lathe(BOW @ T(0, 0, -2.5 + .45 * i), [(.925, -.03), (.945, -.03), (.945, .03), (.925, .03)], "Bronze fittings", 48)
    sl.lathe(BOW, [(.975, -3.05), (.975, .10), (1.06, .10), (1.06, -3.05), (.975, -3.05)], ["Dark recess", "Bronze fittings", "Hull white worn", "Bronze fittings"], 48)
    for a in range(12):
        near.lathe(BOW @ Matrix.Rotation(rad(30 * a + 15), 4, "Z") @ T(1.01, 0, .595), [(.05, 0), (.05, .018), (.03, .024), (0, .024)], "Bronze fittings", 6)
    for a in range(4):                                           # grips round the collar
        q = BOW @ Matrix.Rotation(rad(90 * a + 45), 4, "Z")
        near.tube([q @ Vector((1.19, -.2, .38)), q @ Vector((1.29, -.16, .38)), q @ Vector((1.29, .16, .38)), q @ Vector((1.19, .2, .38))], .018, "Marigold marking", 8)
    door_in(hatch, BOW @ T(0, 0, .30))
    L0 = Y0 + 2.9                                                # the gangway grows from here
    for i in range(5):
        gw.box(T(-.40 + .20 * i, Y0 + 1.2, -12.1 - .625), (.185, 3.4, .05), "Weathered wood" if i % 2 else "Mended wood grey", .01)
    for s in (1, -1):
        for z in (-.05, .38):
            gw.tube([Vector((s * (.70 if z < .2 else .60), y, -12.1 + z)) for y in (L0, Y0 - .5)], .018, "Marigold marking", 8)
    reach = put(b, f"PortReach_{1:02d}", k, BOW)
    put(near, "Near_PortReach_01", k, BOW, reach, near=100)
    put(sl, "PortSleeve_01", k, BOW)
    put(gw, "PortGangway_01", k, T(0, L0, -12.1))
    h = put(hatch, "PortHatch_01", k, BOW @ T(0, 0, .30), reach)
    for what, mat, x in (("Safe", "Status air", -.3), ("Unsafe", "Status vacuum", .3)):
        q = Part()
        q.lathe(BOW @ T(x, .62, .34), [(.05, 0), (.05, .03), (.03, .045), (0, .05)], mat, 12)
        put(q, f"Port_01_Light_{what}", k, BOW @ T(x, .62, .34), h)
    mark("Port_01", spin(k) @ T(0, Y0 - .6, -12.1), reach)
    solid("Collision_PortHatch_01", [BOW @ Vector((.78 * math.cos(rad(a)), .78 * math.sin(rad(a)), z)) for a in range(0, 360, 30) for z in (.26, .36)], k, h)
    for i in range(8):                                           # the tube, in eight staves, and the floor
        A = [rad(45 * i + q) for q in (0, 45)]
        solid(f"Collision_PortReach_01_{'abcdefgh'[i]}", [BOW @ Vector((r * math.cos(a), r * math.sin(a), z)) for a in A for r in (.83, 1.18) for z in (.2, .6)] + [BOW @ Vector((r * math.cos(a), r * math.sin(a), -2.9)) for a in A for r in (.83, .93)], k, reach)
    solid("Collision_PortGangway_01_Floor", block((-.5, Y0 - .5, -12.1 - .65), (.5, L0, -12.1 - .60)), k, NODE["PortGangway_01"])


# ---- the bay's doors, and what holds them
def bay_doors():
    yd, mid = MOUTH + .24, -.2
    high = lambda x: 4.34 * max(0, 1 - (abs(x) / 7.94) ** 9) ** (1 / 9)     # noqa: E731
    xs = np.linspace(-7.9, 7.9, 27)
    for what, s in (("Upper", 1), ("Lower", -1)):
        b, rnd = Part(), random.Random(20 + s)
        for a, c in zip(xs, xs[1:]):                             # upright planks, their ends cut to the round of the mouth
            a, c = a + .008, c - .008
            mat = ages(rnd) if rnd.random() < .09 else "Hull white worn" if rnd.random() < .35 else "Hull white"
            zz = [(a, .012), (c, .012), (c, high(c)), (a, high(a))]
            P = [Vector((x, 0, mid + s * z)) for x, z in zz]
            P = P if s > 0 else P[::-1]
            w = rnd.uniform(.84, 1)
            b.rows([[p + Vector((0, yd + d, 0)) for p in P[::-1]] for d in (0, .14)], mat, True, (mat, mat), tone=[[(w, w, w * .97)] * 4] * 2)
        for z in (.35, 2.1, 3.55):                               # bands across
            x = 7.55 if z < 3 else 7.0
            b.beam([Vector((-x, yd + .145, mid + s * z)), Vector((x, yd + .145, mid + s * z))], Vector((0, 1, 0)), .26 if z > 1 else .34, .09, "Rib wood" if z > 1 else "Marigold marking", .02)
        for x in (-5.4, -1.8, 1.8, 5.4):                         # one looks out of it, and in
            M = T(x, yd + .15, mid + s * 1.25) @ Matrix.Rotation(rad(-90), 4, "X")
            b.lathe(M, [(.44, -.02), (.44, .09), (.36, .12), (.33, .03), (0, .03)], ["Bronze fittings", "Bronze fittings", "Bronze fittings", "Cabin light" if x * s > 0 else "Dark room"], 28)
        for x in (-5, 0, 5):                                     # hinges at the lip: the upper half opens to a roof, the lower half to a quay
            b.tube([Vector((x - .45, yd + .02, mid + s * 4.50)), Vector((x + .45, yd + .02, mid + s * 4.50))], .10, "Bronze fittings", 12)
            b.box(T(x, yd + .17, mid + s * 4.05), (.7, .07, .95), "Bronze fittings", .02)
        put(b, f"BayDoor_01_{what}", 0, T(0, yd + .02, mid + s * 4.50))
        solid(f"Collision_BayDoor_01_{what}", [Vector((x, yd + d, mid + s * z)) for d in (0, .24) for x, z in ((-7.9, 0), (7.9, 0), (7.9, 3.4), (-7.9, 3.4), (7.2, 4.3), (-7.2, 4.3))], 0, NODE[f"BayDoor_01_{what}"])
    mark("Dock_01_Rest", T(0, 22.4, -3.9 + 3.22))                # a guest's boat flies in from astern, nose first, between the three tails
    mark("Dock_01_Approach", T(0, 75, .2))
    mark("Dock_01_Hold", T(0, 130, .2))
    solid("Trigger_01", block((-7, 15, -3.9), (7, 31, 3.3)))


# ---- the harbor lights: lamps with a lens, each in a well under a lid. Against what attacks they come up, and shine as beams
WELLS = ((0, -45, 36), (0, 23, -36), (1, -45, 36), (1, 23, -36), (1, 33.5, 20), (2, -45, 36), (2, 23, -36), (2, 33.5, 20))


def turrets():
    for n, (k, y, d) in enumerate(WELLS, 1):
        M = facing(y, d, .06)
        b, base, gun = Part(), Part(), Part()
        b.lathe(M, [(.98, -.08), (.98, .10), (.90, .16), (.80, .16), (.76, .10), (.76, -1.15)], ["Rib wood", "Bronze fittings", "Bronze fittings", "Marigold marking", "Dark recess"], 36)
        b.lathe(M @ T(0, 0, -1.15), [(.76, 0), (0, 0)], "Dark recess", 24)
        b.lathe(M, [(.765, .095), (0, .095)], "Dark recess", 36)      # a shutter closes round the stand
        D = M @ T(0, 0, -1.02)                                   # stowed, its cap closes the well
        base.lathe(D, [(.50, 0), (.50, .10), (.34, .16), (.34, .30), (.52, .36), (.52, .42), (0, .42)], "Bare alloy", 28)
        for s in (1, -1):
            base.box(D @ T(s * .47, 0, .68), (.09, .30, .56), "Bronze fittings", .02)
        base.lathe(D @ T(0, 0, 1.13), [(.72, 0), (.74, .03), (.72, .07), (.30, .13), (0, .14)], ["Rib wood", "Hull white", "Hull white", "Hull white worn"], 36)
        for a in (45, 135, 225, 315):
            q = D @ Matrix.Rotation(rad(a), 4, "Z")
            base.tube([q @ Vector((.50, 0, .40)), q @ Vector((.60, 0, 1.14))], .025, "Bronze fittings", 6)
        A = D @ T(0, 0, .74) @ Matrix.Rotation(rad(90), 4, "X")   # the lamp: z ahead, where its lens is
        gun.lathe(A, [(0, -.40), (.16, -.38), (.27, -.26), (.31, -.05), (.31, .24), (.36, .28), (.36, .36), (.30, .36), (.28, .30), (.15, .335), (0, .345)],
                  ["Bronze fittings", "Bronze fittings", "Bronze fittings", "Hull white", "Bronze fittings", "Marigold marking", "Bronze fittings", "Dark recess", "Lens", "Lens"], 28)
        for i in range(3):
            gun.lathe(A @ T(0, 0, -.02 + .09 * i), [(.305, -.015), (.335, -.01), (.335, .01), (.305, .015)], "Bare alloy", 28)
        FIT[k].join(b)
        base_ = put(base, f"Turret_{n:02d}", k, D)
        g = put(gun, f"Turret_{n:02d}_Gun", k, D @ T(0, 0, .74), base_)
        mark(f"Muzzle_{n:02d}", spin(k) @ D @ T(0, -.40, .74), g)


def keel():
    """Along the outboard line of each hull: herald tubes, lifeboats, and on hull 1 the tractor."""
    for n, k in ((1, 1), (2, 2)):                                # a herald is sent ahead, from a tube that lies half in the hull
        b = Part()
        p, q = skin(-47.5, 0, .20), skin(-43.0, 0, -.25)
        M = aim(p, p - q)  @ Matrix.Rotation(rad(90), 4, "X")
        b.lathe(M, [(.30, -5), (.52, -3.6), (.58, -1.2), (.58, -.1), (.52, 0), (.40, 0), (.38, -.05), (.38, -1.4), (0, -1.4)], ["Hull white worn", "Hull white", "Hull white", "Bronze fittings", "Marigold marking", "Bare alloy", "Dark recess", "Dark recess"], 32)
        for h in (-3.2, -2.1, -.8):
            b.lathe(M @ T(0, 0, h), [(.57, -.06), (.62, -.05), (.62, .05), (.57, .06)], "Bronze fittings", 32)
        FIT[k].join(b)
        mark(f"Launcher_{n:02d}", spin(k) @ aim(M @ Vector((0, 0, .1)), p - q))
    n = 0
    for k, ys in ((0, (15.2, 17.6, 20, 22.4)), (1, (15.2, 17.6, 20)), (2, (15.2, 17.6, 20))):      # sixty places: everybody who lives here, and their guests
        for y in ys:
            n += 1
            b, near, M = Part(), Part(), facing(y, 0, .05)
            b.lathe(M, [(1.02, -.06), (1.02, .09), (.95, .15), (.86, .15), (.84, .05)], ["Rib wood", "Rib wood", "Marigold marking", "Bronze fittings"], 36)
            b.lathe(M, [(.845, .06), (.80, .13), (.55, .19), (.20, .215), (0, .22)], ["Bare alloy", "Hull white", "Hull white", "Hull white worn"], 36)
            b.lathe(M @ T(0, -.42, .15), [(.14, .02), (.14, .06), (.10, .07), (0, .065)], ["Bronze fittings", "Bronze fittings", "Cabin light"], 16)
            for s in (1, -1):
                near.tube([M @ Vector((s * .30, -.30, .17)), M @ Vector((s * .33, -.24, .29)), M @ Vector((s * .33, .24, .29)), M @ Vector((s * .30, .30, .17))], .02, "Marigold marking", 8)
            FIT[k].join(b)
            put(near, f"Near_Escape_{n:02d}", k, near=100)
            mark(f"Escape_{n:02d}", spin(k) @ aim(M @ Vector((0, 0, .25)), M.to_3x3() @ Vector((0, 0, 1)), Vector((0, -1, 0))))
    b, v, M = Part(), Part(), facing(8.2, 0, .05)                # the towing hand: a bowl with turning vanes
    b.lathe(M, [(1.25, -.06), (1.25, .14), (1.15, .22), (1.02, .22), (.96, .12), (.70, -.16), (.25, -.28), (0, -.28)], ["Rib wood", "Bronze fittings", "Marigold marking", "Bare alloy", "Bare alloy", "Bare alloy", "Warm vent"], 40)
    for i in range(7):
        q = M @ Matrix.Rotation(rad(360 * i / 7), 4, "Z") @ T(.56, 0, .02) @ Matrix.Rotation(rad(38), 4, "X")
        v.box(q, (.66, .05, .26), "Bronze fittings", .01)
    v.lathe(M, [(.20, -.14), (.24, .04), (.16, .16), (0, .20)], "Bare alloy", 20)
    v.lathe(M, [(.86, -.03), (.91, -.02), (.91, .05), (.86, .06), (.86, -.03)], "Bronze fittings", 40)
    FIT[0].join(b)
    put(v, "TractorVanes_01", 0, M)
    mark("Tractor_01", aim(M @ Vector((0, 0, .3)), M.to_3x3() @ Vector((0, 0, 1)), Vector((0, -1, 0))))


def points():
    """Steering slits, running lights, the jump, the drive, grips, grounds and cabins."""
    plan, n = json.load(open(os.path.join(HERE, "concepts", "open-horizon.json"), encoding="utf8")), 0
    for k in range(3):
        b = Part()
        for y in (-55.6, 39.0):                                  # warm gas through a slit: the ship leans on it gently
            for d in (0, 64, -64):
                n += 1
                M = facing(y, d, .05)
                b.box(M @ T(0, 0, .07), (.72, .52, .26), "Bronze fittings", .05)
                b.box(M @ T(0, 0, .205), (.52, .16, .012), "Warm vent")
                for s in (-1, 1):
                    b.box(M @ T(0, s * .12, .225), (.56, .05, .05), "Bare alloy", .01)
                mark(f"RCS_{n:02d}", spin(k) @ aim(M @ Vector((0, 0, .26)), M.to_3x3() @ Vector((0, 0, 1)), Vector((0, -1, 0))))
        FIT[k].join(b)
        mark(f"Main_{k + 1:02d}", spin(k) @ aim(Vector((0, Y1 + .2, -line(Y1)[0])), Vector((0, 1, 0))))
        g, M = Part(), T(0, Y1 - 1.9, -line(Y1 - 1.9)[0])         # the jump gathers in the tips of the three tails
        g.lathe(M, [(.34 * math.cos(rad(a)), .34 * math.sin(rad(a))) for a in range(-90, 91, 18)], "Jump core", 20)
        put(g, f"FTLCore_{k + 1:02d}", k, M)
        mark(f"Ground_{k + 1:02d}", spin(k) @ T(0, -16, -G))
    mark("FTL_01", aim(Vector((0, Y1 + 2, 0)), Vector((0, 1, 0))))
    lights = [("Port light", 2, y, -60) for y in (-52.3, 34.5)] + [("Starboard light", 1, y, 60) for y in (-52.3, 34.5)]
    lights += [("Stern light", k, 57.4, 0) for k in range(3)]
    for i, (mat, k, y, d) in enumerate(lights, 1):               # a lantern on a short post: red to port, green to starboard, white astern
        b, M = Part(), facing(y, d, .05)
        b.lathe(M, [(.14, 0), (.14, .05), (.05, .08), (.05, .30), (.12, .33), (.12, .37)], "Bronze fittings", 14)
        b.lathe(M @ T(0, 0, .37), [(.10, 0), (.115, .10), (.10, .22)], mat, 14)
        b.lathe(M @ T(0, 0, .59), [(.14, 0), (.13, .05), (.04, .11), (0, .12)], "Bronze fittings", 14)
        FIT[k].join(b)
        way = Vector((0, 1, 0)) if mat == "Stern light" else Vector((1, 0, 0)) if mat == "Port light" else Vector((-1, 0, 0))
        mark(f"RunningLight_{i:02d}", aim(spin(k) @ M @ Vector((0, 0, .48)), way), color=list(MATS[mat][0]), candela=1000)
    for k in range(3):
        for i, (d, y) in enumerate((d, -54 + 2.4 * i) for d in ROPE for i in range(41)):
            M = facing(y, d, .25)
            mark(f"Grab_{82 * k + i + 1:03d}", spin(k) @ aim(M.translation, M.to_3x3() @ Vector((0, 0, 1)), Vector((0, -1, 0))))
    K = {d["id"]: int(d["ground"][-1]) - 1 for d in plan["decks"]}
    for c in plan["connectors"]:                                 # where a cabin stands on its own ground, and where its twin takes over
        if c["id"].startswith("Threshold"):
            xs, ys = zip(*c["outline"])
            M = T((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, -G)
            for what in ("In", "Out"):
                mark(f"{c['id']}_{what}", spin(K[c["deck"]]) @ M, ground=f"Ground_{K[c['deck']] + 1:02d}", rides_to=[r + "_In" for r in c["rides_to"]])


def solids():
    """What a ship or a suit bumps into, in convex bodies."""
    YS = [-60, -54, -47.6, -42, -36.5, -30, -23, -15, -8, -1, 4.2, 10.6, 14.2, 20, 26, 32, 38, 44, 50, 60]
    for k in range(3):
        for i, (a, c) in enumerate(zip(YS, YS[1:])):
            P = [skin(y, d, .05) for y in (a, c) for d in range(0, 360, 15)]
            if a == 10.6:                                        # round the airlock: below its floor, beside it, above it
                for w, ok in (("a", lambda q: Vector((q.x, q.y, min(q.z, LF - .27)))), ("b", lambda q: Vector((min(q.x, .74), q.y, q.z)))):
                    solid(f"Collision_Hull_{k + 1:02d}_{i + 1:02d}{w}", [ok(q) for q in P], k)
            else:
                solid(f"Collision_Hull_{k + 1:02d}_{i + 1:02d}", P, k)
        for s in (1, -1):
            solid(f"Collision_Shelf_{k + 1:02d}_{'a' if s > 0 else 'b'}", [Vector((s * x, y, z)) for y in (GARDEN[0], GLASS_END) for x, z in ((1.7, -11.9), (SHELF, -10.3), (SHELF, -G), (1.7, -G))], k)
    for g in range(3):
        for a in range(0, NA, 2):
            for i, (y, y1) in enumerate(zip(range(-36, 4, 8), range(-28, 5, 8))):
                P = [sail(g, e, v) for e in (a, a + 2) for v in (y, y1)]
                solid(f"Collision_Glass_{g + 1:02d}_{a // 2 + 1}{'abcde'[i]}", P + [p - Vector((p.x, 0, p.z)).normalized() * .15 for p in P])
        for i, ((y, r), (y1, r1)) in enumerate(zip(FRONT, FRONT[1:])):
            for a in range(4):
                P = [polar(120 * g + 30 * (a + e), q, v) for e in (0, 1) for v, q in ((y, r), (y1, r1))]
                solid(f"Collision_Bow_{g + 1:02d}_{i + 1}{'abcd'[a]}", P + [p * 1.0 + Vector((0, .15, 0)) for p in P])
    for i in range(24):
        for j, (y, y1) in enumerate(((4.1, 14), (14, 22.5), (22.5, 31))):
            A, B = frame(y), frame(y1)
            P = [q for R in (A, B) for q in (R[i * 6], R[(i * 6 + 3) % AROUND], R[(i * 6 + 6) % AROUND])]
            solid(f"Collision_Body_{i + 1:02d}{'abc'[j]}", P + [p - Vector((p.x, 0, p.z)).normalized() * .2 for p in P])
    solid("Collision_Bay_01_Floor", block((-7.4, 14, -4.3), (7.4, 31, -3.9)))
    solid("Collision_Bay_01_Back", block((-7.4, 13.8, -3.9), (7.4, 14.0, 3.9)))


def clips():
    """Every clip is a track of its own. Distances are in the ship's axes."""
    sc.render.fps = 24

    def track(ob, name, keys, how="BEZIER"):
        for f, loc, q, size in keys:
            if loc is not None:
                ob.location = loc
                ob.keyframe_insert("location", frame=f)
            if q is not None:
                ob.rotation_mode = "QUATERNION"
                ob.rotation_quaternion = q
                ob.keyframe_insert("rotation_quaternion", frame=f)
            if size is not None:
                ob.scale = size
                ob.keyframe_insert("scale", frame=f)
        ad = ob.animation_data
        act, slot = ad.action, ad.action_slot
        act.name = f"{name}_{ob.name}"
        for fc in act.fcurves:
            for kp in fc.keyframe_points:
                kp.interpolation = how
        tr = ad.nla_tracks.new()
        tr.name = name
        st = tr.strips.new(name, 1, act)
        if st.action_slot is None:
            st.action_slot = slot
        ad.action = None
        first = keys[0]                                          # back to the pose in the file
        if first[1] is not None:
            ob.location = first[1]
        if first[2] is not None:
            ob.rotation_quaternion = first[2]
        if first[3] is not None:
            ob.scale = first[3]
    base = lambda ob: ob.matrix_basis.translation.copy()         # noqa: E731
    way = lambda k, *v: spin(k).to_3x3() @ Vector(v)             # noqa: E731
    for n, k in LOCKS:
        o = NODE[f"AirlockDoor_{n:02d}"]
        p = base(o)
        track(o, f"Airlock_{n:02d}_Open", [(1, p, None, None), (9, p + way(k, .06, 0, 0), None, None), (36, p + way(k, .06, 1.38, 0), None, None)])
        o = NODE[f"AirlockInnerDoor_{n:02d}"]
        p = base(o)
        q = NODE[f"View_Airlock_{n:02d}"].matrix_world.to_3x3().inverted() @ way(k, 0, -1.27, 0)
        track(o, f"Airlock_{n:02d}_Inner_Open", [(1, p, None, None), (28, p + q, None, None)])
    for name, far, t0 in (("PortReach_01", REACH, 12), ("PortSleeve_01", SLEEVE, 12)):
        o = NODE[name]
        p = base(o)
        track(o, "Port_01_Extend", [(1, p, None, None), (t0, p + Vector((0, -.05, 0)), None, None), (108, p + Vector((0, -far, 0)), None, None)])
    track(NODE["PortGangway_01"], "Port_01_Extend", [(1, None, None, (1, 1, 1)), (12, None, None, (1, 1, 1)), (108, None, None, (1, (3.4 + REACH) / 3.4, 1))])
    for what, s in (("Upper", 1), ("Lower", -1)):
        o = NODE[f"BayDoor_01_{what}"]
        track(o, "BayDoor_01_Open", [(1 + 12 * i, None, Matrix.Rotation(rad(s * (96 if s > 0 else 90) * (3 * (i / 6) ** 2 - 2 * (i / 6) ** 3)), 3, "X").to_quaternion(), None) for i in range(7)], "LINEAR")
    for k in range(1, 4):
        track(NODE[f"EngineLight_{k:02d}"], "Drive_Ignite", [(1, None, None, (1, 1, 1)), (10, None, None, (.97, .96, .97)), (40, None, None, (1.10, 1.04, 1.10))])
        track(NODE[f"FTLCore_{k:02d}"], "FTL_Charge", [(1, None, None, (1, 1, 1)), (100, None, None, (1.55, 2.2, 1.55)), (120, None, None, (1.9, 3.0, 1.9)), (130, None, None, (.25, .25, .25))])
    for n, (k, y, d) in enumerate(WELLS, 1):
        o = NODE[f"Turret_{n:02d}"]
        p = base(o)
        track(o, "Weapons_Deploy", [(1, p, None, None), (40, p + spin(k).to_3x3() @ facing(y, d).col[2].to_3d() * 1.12, None, None)])
    o = NODE["TractorVanes_01"]
    r = o.matrix_basis.to_quaternion()
    track(o, "Idle", [(1 + 24 * i, None, r @ Matrix.Rotation(rad(90 * i), 3, "Z").to_quaternion(), None) for i in range(5)], "LINEAR")


LOCKS = ((1, 1), (2, 0), (3, 2))                                 # airlock and the hull it is in
for k in range(3):
    planks, pegs = hull(k)
    put(planks, f"Hull_{k + 1:02d}", k)
    put(pegs, f"Near_Hull_{k + 1:02d}", k, near=60)
    things, ropes = fittings(k)
    FIT[k] = things
    put(ropes, f"Near_Fittings_{k + 1:02d}", k, near=100)
    stands, glow = drive()
    put(stands, f"Drive_{k + 1:02d}", k)
    o = put(glow, f"EngineLight_{k + 1:02d}", k, T(0, TAIL + 1.55, -line(TAIL + 9)[0]))
    o["color"], o["candela"] = [1.0, .40, .065], 120000
    put(shelf(k), f"Shelf_{k + 1:02d}", k)
    put(garden(k), "View_Room_Garden" + ("", "_02", "_03")[k], k, check=False)
    print("HULL", k + 1, flush=True)
panes, ribs = glass()
put(panes, "GardenGlass")
put(ribs, "GardenRibs")
put(middle(), "View_Garden_Ends")
put(commons(), "View_Room_Commons")
put(body(), "Body")
put(bay(), "View_Room_Cargo")
field = Part()
field.face([p + Vector((0, -.28, 0)) for p in frame(MOUTH, -.32)], "Force field")
put(field, "BayField_01")
for n, k in LOCKS:
    porch(k, n)
port()
bay_doors()
turrets()
keel()
points()
for k in range(3):
    put(FIT[k], f"Fittings_{k + 1:02d}", k)
solids()
bpy.context.view_layer.update()
layers.summary()
clips()
total = draws = near = 0
kinds = {}
for o in sc.objects:
    if o.type == "MESH" and not o.hide_render:
        n = sum(len(p.vertices) - 2 for p in o.data.polygons)
        total, draws = total + n, draws + len(o.data.materials)
        near += n if o.name.startswith("Near_") else 0
        c = kinds.setdefault(o.name.rstrip("0123456789").rstrip("_"), [0, 0, 0])
        c[0], c[1], c[2] = c[0] + 1, c[1] + n, c[2] + len(o.data.materials)
for n, c in kinds.items():
    print(f"  {n:24s}{c[0]:3d} nodes{c[1]:8d} triangles{c[2]:4d} draws")
print("TOTAL", total, "triangles", draws, "draws,", near, "triangles of them only from nearby")
os.makedirs(OUT, exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "open_horizon.blend"))
bpy.ops.object.select_all(action="DESELECT")
bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, "open_horizon.glb"), export_format="GLB", export_extras=True, export_yup=True, export_animations=True, export_animation_mode="NLA_TRACKS",
                          export_vertex_color="MATERIAL", export_all_vertex_colors=False, export_image_format="AUTO")
small_colors(os.path.join(OUT, "open_horizon.glb"))
print("BUILT")
