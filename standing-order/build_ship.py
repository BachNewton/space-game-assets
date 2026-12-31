"""Builds the Standing Order, a Directorate inspection and detention ship, and its launch, the Second Notice.

Run:  python ../tools/run_blender.py build_ship.py [--draft] [--only 1_hero,6_craft] [--nochecks]

Writes standing_order.blend, standing_order.glb, second_notice.glb and renders/ next to this script.
Units are metres. The bow points along -Y in Blender (+Z forward in glTF). Port is +X, starboard is -X.

The ship is built for custody: stopping other vessels, swallowing them for inspection and holding their crews.
Bow to stern: the capture gate with its shutters, a throat of scanner rings narrowing to the launch bay and
bridge windows, two cell blocks under the field-cell spines of the faster-than-light drive, the armored reactor
and propellant section, the sublight drive grid. Four armored shoulders run its length and splay out to the gate.
The other build scripts reuse everything above the CAPTURE GATE line as their modelling kit.
"""
import math
import os
import random
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
DRAFT, CHECKS = "--draft" in ARGS, "--nochecks" not in ARGS
ONLY = ARGS[ARGS.index("--only") + 1].split(",") if "--only" in ARGS else None
FRAMES = 240                                   # 8 s at 30 fps, the looping idle clip

# ---- main dimensions (half sizes for x and z)
GX, GZ = 42.0, 36.0                            # gate frame, outside
OX, OZ = 28.0, 22.0                            # gate opening
Y_FRONT, Y_SLOT0, Y_SLOT1, Y_BACK = -73.8, -66.0, -60.0, -53.0
Y_BLOCK, Y_STERN = -31.0, 71.0
BX, BZ, EDGE = 21.0, 15.0, 6.0                 # inner corner and width of the longerons
CELL_U, CELL_V = 4.1, 3.2                      # one cabin module: width, deck height
MODULE, GAP = 41.0, 1.8
LEAF_W, LEAF_STEP = 9.6, 9.35
BAY_X, BAY_Z, BAY_D = 8.2, 6.4, 21.0           # launch bay half width, half height, depth
BRIDGE_FLOOR, PANE, PANES = 9.0, 1.9, 12       # bridge deck height, window pitch, windows per row
PANE_ROWS = (1.70, 3.60)                       # window centres above the bridge floor
PANE_HALF = .83
BRIDGE_AT = (0, -64.0, GZ + .25)               # the bridge sits on top of the gate, clear of everything ahead

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.fps = 30


# ---------------------------------------------------------------- materials
def material(name, color, metallic=0.0, rough=0.5, glow=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.diffuse_color = (*color, 1)
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Metallic"].default_value = metallic
    b.inputs["Roughness"].default_value = rough
    if glow:
        b.inputs["Emission Color"].default_value = (*color, 1)
        b.inputs["Emission Strength"].default_value = glow
    return m


MATS = [
    material("Ceramic armor", (.235, .242, .236), .25, .50),
    material("Ceramic armor pale", (.315, .322, .312), .25, .46),
    material("Ceramic armor worn", (.160, .167, .160), .25, .55),
    material("Olive grey composite", (.072, .084, .050), .25, .52),
    material("Dull steel", (.26, .27, .275), .92, .36),
    material("Dark glass and seams", (.011, .013, .013), .3, .28),
    material("Hazard ochre", (.56, .27, .025), .2, .48),
    material("Sodium light", (.66, .86, .035), 0, .5, 2.6),
    material("Cabin light", (1.0, .72, .42), 0, .5, 2.0),
    material("Running light red", (1.0, .02, .01), 0, .5, 3.0),
    material("Running light green", (.01, 1.0, .08), 0, .5, 3.0),
]
ARMOR, PALE, WORN, OLIVE, STEEL, SHADOW, OCHRE, LAMP, CABIN, RED, GREEN = range(11)
GLASS, DRIVE = SHADOW, LAMP
MIX = (ARMOR, ARMOR, ARMOR, ARMOR, PALE, WORN)


def mirrored(p, tag=""):
    """Random source that is identical in all four mirrored quadrants."""
    return random.Random(f"{tag}{round(abs(p[0]), 1)}|{round(p[1], 1)}|{round(abs(p[2]), 1)}")


def pick(p, options):
    return mirrored(p).choice(options)


def lit_at(p, share=.62):
    return mirrored(p, "lit").random() < share


# ---------------------------------------------------------------- mesh helpers
I4 = Matrix.Identity(4)
AXES = {                                       # side name -> normal axis, sign, u axis, v axis
    "+x": (0, 1, 1, 2), "-x": (0, -1, 1, 2), "+y": (1, 1, 0, 2),
    "-y": (1, -1, 0, 2), "+z": (2, 1, 0, 1), "-z": (2, -1, 0, 1)}
UP, FORE, AFT = Vector((0, 0, 1)), Vector((0, -1, 0)), Vector((0, 1, 0))


def unit(i):
    return Vector([1.0 if k == i else 0.0 for k in range(3)])


def split(a, b, step):
    n = max(1, round((b - a) / step))
    return [a + (b - a) * k / n for k in range(n + 1)]


class Build:
    fine = 0.0                                  # bevels smaller than this are left square
    """Collects polygons for one object, wound outward by an explicit normal."""

    def __init__(self, matrix=I4):
        self.bm, self.m = bmesh.new(), matrix

    def poly(self, pts, normal, mat):
        if (pts[1] - pts[0]).cross(pts[2] - pts[1]).dot(normal) < 0:
            pts = pts[::-1]
        self.bm.faces.new([self.bm.verts.new(self.m @ p) for p in pts]).material_index = mat

    def box(self, lo, hi, mat, skip=(), chamfer=0.0, faces=None):
        """Box from any two opposite corners; `faces` fills a side with tiles: name -> function(side)."""
        chamfer = chamfer if chamfer >= Build.fine else 0
        lo, hi = Vector(map(min, lo, hi)), Vector(map(max, lo, hi))
        c = chamfer
        for name, (a, sg, u, v) in AXES.items():
            if name in skip:
                continue
            side = Side(self, unit(a) * (hi[a] if sg > 0 else lo[a]), unit(u), unit(v), unit(a) * sg,
                        (lo[u] + c, hi[u] - c), (lo[v] + c, hi[v] - c))
            if faces and name in faces:
                faces[name](side)
            else:
                side.quad(*side.u, *side.v, 0, mat)
        if not c:
            return

        def edge(a, sa, b, sb, w, e):
            p = Vector()
            p[a] = hi[a] if sa > 0 else lo[a]
            p[b] = hi[b] - c if sb > 0 else lo[b] + c
            p[w] = hi[w] - c if e > 0 else lo[w] + c
            return p
        for a, b, w in ((0, 1, 2), (0, 2, 1), (1, 2, 0)):
            for sa in (-1, 1):
                for sb in (-1, 1):
                    self.poly([edge(a, sa, b, sb, w, -1), edge(a, sa, b, sb, w, 1),
                               edge(b, sb, a, sa, w, 1), edge(b, sb, a, sa, w, -1)], unit(a) * sa + unit(b) * sb, mat)
        for s in ((x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)):
            base = Vector([(hi if s[k] > 0 else lo)[k] for k in range(3)])
            i = [unit(k) * (-s[k] * c) for k in range(3)]
            self.poly([base + i[1] + i[2], base + i[0] + i[2], base + i[0] + i[1]], Vector(s), mat)

    def hull(self, r0, r1, m, mat, caps=(True, True), cap_mat=None):
        """Closed skin between two matching point rings around the point m."""
        n = len(r0)
        for k in range(n):
            q = [r0[k], r0[(k + 1) % n], r1[(k + 1) % n], r1[k]]
            self.poly(q, sum(q, Vector()) / 4 - m, mat)
        for r, on in ((r0, caps[0]), (r1, caps[1])):
            if on:
                self.poly(r, sum(r, Vector()) / n - m, mat if cap_mat is None else cap_mat)

    def beam(self, p, q, w, h, mat, up=(0, 0, 1)):
        """Rectangular bar between two points."""
        p, q = Vector(p), Vector(q)
        d = (q - p).normalized()
        up = Vector(up) if abs(d.dot(Vector(up))) < .95 else Vector((0, 1, 0))
        a = d.cross(up).normalized() * w / 2
        b = a.cross(d).normalized() * h / 2
        ring = lambda c: [c - a - b, c + a - b, c + a + b, c - a + b]
        self.hull(ring(p), ring(q), (p + q) / 2, mat)

    def patch(self, q, normal, mat, seam=.055):
        """Armor plate on any quad, bordered by a dark seam."""
        size = min((q[1] - q[0]).length + (q[2] - q[3]).length, (q[2] - q[1]).length + (q[3] - q[0]).length) / 2
        if size < seam * 6:
            return self.poly(q, normal, mat)
        t = 2.5 * seam / size                  # seams on two sides: the neighbouring plates supply the others
        a, b, c, e = q
        n, k, h = b.lerp(a, t), c.lerp(e, t), e.lerp(a, t)
        m = k.lerp(n, t)
        self.poly([n, b, c, k], normal, SHADOW)
        self.poly([h, m, k, e], normal, SHADOW)
        self.poly([a, n, m, h], normal, mat)

    def skin(self, loops, options=MIX, cap=(None, None), inside=None, plain=()):
        """Plated loft through matching loops. Normals point away from the loops' own centre,
        or for a closed section swept round an axis, away from inside(i, k)."""
        n = len(loops[0])
        mids = [sum(r, Vector()) / n for r in loops]
        for i in range(len(loops) - 1):
            for k in range(n):
                j = (k + 1) % n
                q = [loops[i][k], loops[i][j], loops[i + 1][j], loops[i + 1][k]]
                c = sum(q, Vector()) / 4
                away = c - (inside(i, k) if inside else (mids[i] + mids[i + 1]) / 2)
                if i in plain:
                    self.poly(q, away, WORN)
                else:
                    self.patch(q, away, pick(self.m @ c, options))
        for r, m, at in ((loops[0], mids[0] - mids[-1], cap[0]), (loops[-1], mids[-1] - mids[0], cap[1])):
            if at is not None:
                self.poly(list(r), m, at)

    def drum(self, centre, axis, r0, r1, length, mat, cap=None, sides=24):
        """Closed cylinder or cone along an axis, r0 at the start and r1 at the end."""
        ax = Vector(axis).normalized()
        a = ax.orthogonal().normalized()
        b, c = ax.cross(a), Vector(centre)
        ring = lambda r, d: [c + ax * d + (a * math.cos(t) + b * math.sin(t)) * r
                             for t in (2 * math.pi * (k + .5) / sides for k in range(sides))]
        self.hull(ring(r0, -length / 2), ring(r1, length / 2), c, mat, cap_mat=cap)

    def tank(self, centre, axis, r, length, mat, sides=24):
        """Pressure vessel with domed ends and two strap bands."""
        ax, c = Vector(axis).normalized(), Vector(centre)
        a = ax.orthogonal().normalized()
        b = ax.cross(a)
        h = length / 2 - r * .6
        prof = [(-h - r * .6, r * .30), (-h - r * .48, r * .62), (-h - r * .25, r * .90), (-h, r),
                (h, r), (h + r * .25, r * .90), (h + r * .48, r * .62), (h + r * .6, r * .30)]
        rings = [[c + ax * d + (a * math.cos(t) + b * math.sin(t)) * q
                  for t in (2 * math.pi * k / sides for k in range(sides))] for d, q in prof]
        for i in range(len(rings) - 1):
            self.hull(rings[i], rings[i + 1], c, mat, (i == 0, i == len(rings) - 2))
        for d in (-.6, .6):
            self.drum(c + ax * h * d, ax, r * 1.025, r * 1.025, r * .12, STEEL, sides=sides)

    def nozzle(self, p, d, r, length, mat=STEEL, sides=12):
        """Small open bell pointing along d from its mounting point p."""
        d = Vector(d).normalized()
        a = d.orthogonal().normalized()
        b, p = d.cross(a), Vector(p)
        ring = lambda q, t: [p + d * t + (a * math.cos(k) + b * math.sin(k)) * q
                             for k in (2 * math.pi * j / sides for j in range(sides))]
        self.hull(ring(r * .5, 0), ring(r, length), p + d * length / 2, mat, (False, False))
        lip, throat = ring(r * .84, length), ring(r * .4, length * .3)
        out = ring(r, length)
        for k in range(sides):
            j = (k + 1) % sides
            self.poly([out[k], out[j], lip[j], lip[k]], d, mat)
            q = [lip[k], lip[j], throat[j], throat[k]]
            self.poly(q, p + d * length * .6 - sum(q, Vector()) / 4, SHADOW)
        self.poly(throat, d, SHADOW)

    def rcs(self, p, out, size, dirs):
        """Attitude thruster cluster: a housing on the hull with one bell per direction. Returns the nozzles."""
        p, out = Vector(p), Vector(out)
        c = p + out * size * .45
        e = Vector([size * (.5 if abs(out[k]) < .5 else .55) for k in range(3)])
        self.box(c - e, c + e, OLIVE, chamfer=size * .14)
        marks = []
        for d in map(Vector, dirs):
            self.nozzle(c + d * size * .48, d, size * .30, size * .42)
            marks.append((c + d * size * .9, d))
        return marks

    def rail(self, pts, stand, mat=STEEL, w=.07):
        """Handrail through points, each held off the surface by a post along -stand."""
        stand = Vector(stand)
        pts = [Vector(p) for p in pts]
        for p in pts:
            self.beam(p - stand, p, w, w, mat)
        for p, q in zip(pts, pts[1:]):
            self.beam(p, q, w, w, mat)

    def port(self, p, d):
        """Shared docking collar: 2.4 m across, 1.6 m clear opening, 12 bolts. Its face sits .5 m off p."""
        p, d = Vector(p), Vector(d).normalized()
        a = d.orthogonal().normalized()
        b = d.cross(a)
        ring = lambda r, t: [p + d * t + (a * math.cos(k) + b * math.sin(k)) * r for k in (2 * math.pi * j / 24 for j in range(24))]
        self.hull(ring(1.32, -.1), ring(1.26, .22), p, OLIVE, (False, True))
        self.hull(ring(1.2, .2), ring(1.2, .5), p + d * .35, STEEL, (False, False))
        o, i, f = ring(1.2, .5), ring(.8, .5), ring(.8, .24)
        for k in range(24):
            j = (k + 1) % 24
            self.poly([o[k], o[j], i[j], i[k]], d, STEEL)
            q = [i[k], i[j], f[j], f[k]]
            self.poly(q, p - sum(q, Vector()) / 4 + d * .37, SHADOW)
        self.poly(f, d, PALE)
        self.beam(p + a * -.45 + d * .27, p + a * .45 + d * .27, .12, .08, OCHRE, up=d)
        for k in range(12):
            t = 2 * math.pi * k / 12
            self.drum(p + (a * math.cos(t) + b * math.sin(t)) * 1.0 + d * .52, d, .07, .07, .06, WORN, sides=6)

    def mesh(self, name, origin=(0, 0, 0), uv_size=8.0):
        me = bpy.data.meshes.new(name)
        uv = self.bm.loops.layers.uv.new("UVMap")
        for f in self.bm.faces:                # box projection, one UV unit = uv_size metres, tiles cleanly
            f.normal_update()
            a = max(range(3), key=lambda k: abs(f.normal[k]))
            for lp in f.loops:
                p = lp.vert.co / uv_size
                lp[uv].uv = ((p.y, p.z), (p.x, p.z), (p.x, p.y))[a]
        bmesh.ops.translate(self.bm, verts=self.bm.verts, vec=-Vector(origin))
        used = sorted({f.material_index for f in self.bm.faces})
        for f in self.bm.faces:
            f.material_index = used.index(f.material_index)
        self.bm.to_mesh(me)
        self.bm.free()
        for k in used:
            me.materials.append(MATS[k])
        return me

    def done(self, name, parent, origin=(0, 0, 0), uv_size=8.0):
        return place(name, self.mesh(name, origin, uv_size), parent, origin)


class Side:
    """One flat side of a box that can be filled with tiles."""

    def __init__(self, build, base, U, V, N, u, v):
        self.b, self.base, self.U, self.V, self.N, self.u, self.v = build, base, U, V, N, u, v

    def at(self, u, v, d=0.0):
        return self.base + self.U * u + self.V * v + self.N * d

    def quad(self, u0, u1, v0, v1, d, mat):
        self.b.poly([self.at(u0, v0, d), self.at(u1, v0, d), self.at(u1, v1, d), self.at(u0, v1, d)], self.N, mat)

    def ring(self, outer, inner, d0, d1, mats, reveal=False):
        """Four quads joining two rectangles. A reveal is a hole wall facing its own centre."""
        (a0, a1, b0, b1), (c0, c1, e0, e1) = outer, inner
        o = [(a0, b0), (a1, b0), (a1, b1), (a0, b1)]
        i = [(c0, e0), (c1, e0), (c1, e1), (c0, e1)]
        dep = d0 if callable(d0) else lambda u, v: d0
        mid = self.at((a0 + a1) / 2, (b0 + b1) / 2)
        for k in range(4):
            j = (k + 1) % 4
            q = [self.at(*o[k], dep(*o[k])), self.at(*o[j], dep(*o[j])), self.at(*i[j], d1), self.at(*i[k], d1)]
            n = self.N
            if reveal:
                n = mid - sum(q, Vector()) / 4
                n = n - self.N * n.dot(self.N)
            self.b.poly(q, n, mats[k] if isinstance(mats, (list, tuple)) else mats)

    def block(self, u0, u1, v0, v1, d0, d1, mat, top=None):
        """Small box standing on the side from depth d0 to d1, without its hidden base."""
        self.quad(u0, u1, v0, v1, d1, mat if top is None else top)
        c = self.at((u0 + u1) / 2, (v0 + v1) / 2, (d0 + d1) / 2)
        cs = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
        for k in range(4):
            p, q = cs[k], cs[(k + 1) % 4]
            f = [self.at(*p, d0), self.at(*q, d0), self.at(*q, d1), self.at(*p, d1)]
            self.b.poly(f, sum(f, Vector()) / 4 - c, mat)

    # ---- tile kinds
    def panel(self, u0, u1, v0, v1, mat, gap=.07, depth=.14):
        """Armor tile with a V groove on every edge it shares with a neighbour."""
        eps = 1e-4
        bu = lambda u: abs(u - self.u[0]) < eps or abs(u - self.u[1]) < eps
        bv = lambda v: abs(v - self.v[0]) < eps or abs(v - self.v[1]) < eps
        self.ring((u0, u1, v0, v1), (u0 + gap, u1 - gap, v0 + gap, v1 - gap),
                  lambda u, v: 0 if bu(u) or bv(v) else -depth, 0,
                  [mat if on else SHADOW for on in (bv(v0), bu(u1), bv(v1), bu(u0))])
        self.quad(u0 + gap, u1 - gap, v0 + gap, v1 - gap, 0, mat)

    def cell(self, u0, u1, v0, v1, mat, lit):
        """The standard cabin module end: same armored opening, same depth, same window."""
        cu, cv = (u0 + u1) / 2, (v0 + v1) / 2
        inner = (cu - 1.62, cu + 1.62, cv - 1.18, cv + 1.18)
        self.ring((u0, u1, v0, v1), inner, 0, 0, mat)
        self.ring(inner, inner, 0, -.55, PALE, reveal=True)     # shallow, so the windows show from any side
        self.quad(*inner, -.55, ARMOR)
        for u in (cu - .78, cu + .78):
            self.quad(u - .56, u + .56, cv - .42, cv + .50, -.51, CABIN if lit else WORN)

    def emitter(self, cu, cv, r, proud):
        """Square drive emitter: flared steel housing standing off the plate, accelerator grid inside.
        The glowing plate is a separate object, see glow_plate."""
        k, small, deep = r / 2.3, r * .93, r * .72
        sq = lambda h: (cu - h, cu + h, cv - h, cv + h)
        self.ring(sq(r * 1.08), sq(r), 0, proud, STEEL)
        self.ring(sq(r), sq(small), proud, proud, PALE)
        self.ring(sq(small), sq(deep), proud, proud - 2.6 * k, WORN, reveal=True)
        self.quad(*sq(deep), proud - 2.6 * k, SHADOW)
        for j in (-1, 0, 1):
            y, x = cv + j * deep * .5, cu + j * deep * .5
            self.block(cu - deep * 1.05, cu + deep * 1.05, y - .11 * k, y + .11 * k, proud - 2.1 * k, proud - 1.7 * k, SHADOW)
            self.block(x - .11 * k, x + .11 * k, cv - deep * 1.05, cv + deep * 1.05, proud - 2.05 * k, proud - 1.75 * k, SHADOW)

    def field_cell(self, cu, cv, half):
        """Faster-than-light field cell: three square coils stepping down into the hull."""
        sq = lambda h: (cu - h, cu + h, cv - h, cv + h)
        self.ring(sq(half), sq(2.8), 0, 0, ARMOR)
        for h0, h1, d0, d1, m in ((2.8, 2.45, 0, -.8, WORN), (2.45, 2.1, -.8, -1.6, OLIVE), (2.1, 2.1, -1.6, -2.4, SHADOW)):
            self.ring(sq(h0), sq(h0), d0, d1, m, reveal=True)
            if h1 < h0:
                self.ring(sq(h0), sq(h1), d1, d1, STEEL)
        self.quad(*sq(2.1), -2.4, SHADOW)
        for s, t in ((1, 0), (-1, 0), (0, 1), (0, -1)):      # coil clamps across the steps
            a, b = cu + s * 2.45, cv + t * 2.45
            self.block(a - (.4 if s else .3), a + (.4 if s else .3), b - (.4 if t else .3), b + (.4 if t else .3), -1.2, -.45, STEEL)


def square(a, b, r, y, nu=10, nv=8, seg=5):
    """Rounded rectangle loop across the ship: half sizes a and b, corner radius r, at station y."""
    pts = []
    for sx, sz, turn in ((1, -1, -90), (1, 1, 0), (-1, 1, 90), (-1, -1, 180)):
        c = Vector((sx * (a - r), y, sz * (b - r)))
        arc = [c + Vector((math.cos(t), 0, math.sin(t))) * r for t in (math.radians(turn + 90 * k / seg) for k in range(seg + 1))]
        pts.append(arc)
    out = []
    for k, arc in enumerate(pts):
        nxt = pts[(k + 1) % 4][0]
        m = nv if k % 2 == 0 else nu
        out += arc + [arc[-1].lerp(nxt, j / m) for j in range(1, m)]
    return out


def octagon(a, b, cut, y):
    """Rectangle loop with its corners cut at 45 degrees."""
    return [Vector((x, y, z)) for x, z in ((a, -b + cut), (a, b - cut), (a - cut, b), (-a + cut, b), (-a, b - cut), (-a, -b + cut),
                                           (-a + cut, -b), (a - cut, -b))]


def panels(du, dv, options=MIX, **kw):
    def fill(s):
        us, vs = split(*s.u, du), split(*s.v, dv)
        for u0, u1 in zip(us, us[1:]):
            for v0, v1 in zip(vs, vs[1:]):
                s.panel(u0, u1, v0, v1, pick(s.at((u0 + u1) / 2, (v0 + v1) / 2), options), **kw)
    return fill


def slab(b, lo, hi, step=(4.5, 4.5), skip=(), chamfer=.22, options=MIX, mat=ARMOR, tiles=None, **kw):
    faces = {k: panels(*step, options, **kw) for k in AXES}
    faces.update(tiles or {})
    b.box(lo, hi, mat, skip=skip, chamfer=chamfer, faces=faces)


def radiator(b, x0, x1, y0, y1, z, drop, ribs):
    """Flat heat-rejection panel on struts, coolant tubes on the outside and headers at both ends."""
    t = .11 * drop
    b.box((x0, y0, z), (x1, y1, z + t), WORN)
    for x in split(x0 + .25 * t, x1 - .25 * t, (x1 - x0) / ribs):
        b.box((x - .35 * t, y0 + .1, z + t * .9), (x + .35 * t, y1 - .1, z + t * 1.5), PALE)
    for y in (y0, y1):
        b.box((x0 - .1, y - t, z - t * .5), (x1 + .1, y + t, z + t * 2), STEEL)
    for x in (x0 + (x1 - x0) * .2, x1 - (x1 - x0) * .2):
        for y in split(y0 + (y1 - y0) * .1, y1 - (y1 - y0) * .1, (y1 - y0) * .4):
            b.beam((x, y, z - drop), (x, y, z + .02), t * 1.3, t * 1.3, STEEL)
            b.beam((x, y + drop * .7, z - drop), (x, y, z + .02), t * .7, t * .7, STEEL)


def window(b, x, y, z, d, lit):
    """Thick 0.9 by 0.5 m window in an armored frame, on a wall that faces d along y."""
    frame = Side(b, Vector((0, y, 0)), unit(0), unit(2), AFT * d, (0, 0), (0, 0))
    o, i = (x - .75, x + .75, z - .52, z + .52), (x - .45, x + .45, z - .25, z + .25)
    p = [frame.at(u, v, t) for t in (-.05, .16) for u, v in ((o[0], o[2]), (o[1], o[2]), (o[1], o[3]), (o[0], o[3]))]
    b.hull(p[:4], p[4:], sum(p, Vector()) / 8, OLIVE, (False, False))
    frame.ring(o, i, .16, .16, OLIVE)
    frame.ring(i, i, .16, .02, SHADOW, reveal=True)
    frame.quad(*i, .02, CABIN if lit else GLASS)


FLIP = Matrix.Rotation(math.pi, 4, "Y")        # half turn about the long axis: dorsal part becomes ventral


# ---------------------------------------------------------------- energy surfaces with generated textures
def energy_image(name, alpha):
    """Sodium light whose colour and opacity both follow `alpha` (rows by columns)."""
    a = np.clip(alpha, 0, 1)
    px = np.empty((*a.shape, 4), np.float32)
    for c, (low, high) in enumerate(((.50, 1.0), (.54, .95), (.01, .32))):
        px[..., c] = low + (high - low) * a ** 1.3
    px[..., 3] = a
    img = bpy.data.images.new(name, a.shape[1], a.shape[0], alpha=True)
    img.pixels.foreach_set(px.ravel())
    img.file_format = "PNG"
    img.pack()
    return img


def energy_material(name, img, glow):
    m = material(name, (0, 0, 0), glow=glow)
    nt, b = m.node_tree, m.node_tree.nodes["Principled BSDF"]
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    nt.links.new(tex.outputs["Color"], b.inputs["Base Color"])
    nt.links.new(tex.outputs["Color"], b.inputs["Emission Color"])
    nt.links.new(tex.outputs["Alpha"], b.inputs["Alpha"])
    m.surface_render_method = "BLENDED"
    MATS.append(m)
    return len(MATS) - 1


def noise(h, w, scale, seed, stretch=1.0):
    """Seamless soft noise with zero mean and unit spread."""
    fy, fx = np.meshgrid(np.fft.fftfreq(h) * h, np.fft.fftfreq(w) * w, indexing="ij")
    f = np.hypot(fy * stretch, fx)
    amp = np.where(f > 0, 1 / (1 + (f / scale) ** 2) ** 1.4, 0)
    n = np.fft.ifft2(amp * np.exp(1j * np.random.default_rng(seed).uniform(0, 2 * np.pi, (h, w)))).real
    return (n - n.mean()) / n.std()


def bands(h, w, count, seed, drift=.35):
    """Steady parallel currents across the rows: each has a sharp leading edge and a long fading tail."""
    v = np.linspace(0, 1, h, endpoint=False)[:, None]
    phase = (v * count + drift * .35 * noise(h, w, 2, seed) + .05 * noise(h, w, 9, seed + 1)) % 1
    front = np.clip(phase / .10, 0, 1) * np.exp(-np.maximum(phase - .10, 0) / .22)
    streak = .55 + .45 * np.clip(noise(h, w, 14, seed + 2, .25) * .5 + .5, 0, 1)      # fine threads along the flow
    patchy = np.clip(noise(h, w, 3, seed + 3) * .30 + .62, .12, 1)
    return front * streak * patchy


def sheet(name, rows, mat, parent, tile=(1, 1)):
    """Thin open surface through rows of points with a clean 0 to 1 UV layout, both sides visible."""
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    vs = [[bm.verts.new(p) for p in r] for r in rows]
    n, m = len(rows) - 1, len(rows[0]) - 1
    for i in range(n):
        for k in range(m):
            f = bm.faces.new((vs[i][k], vs[i][k + 1], vs[i + 1][k + 1], vs[i + 1][k]))
            f.smooth = True
            for lp, (a, c) in zip(f.loops, ((k, i), (k + 1, i), (k + 1, i + 1), (k, i + 1))):
                lp[uv].uv = (a / m * tile[0], c / n * tile[1])
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(MATS[mat])
    return place(name, me, parent)


def field_material():
    """Force field that holds the air in a bay: almost clear, with light gathered along its edges."""
    gy, gx = np.meshgrid(np.linspace(0, 1, 256), np.linspace(0, 1, 320), indexing="ij")
    rim = np.minimum(np.minimum(gx, 1 - gx) * 16, np.minimum(gy, 1 - gy) * 12)
    return energy_material("Force field", energy_image("force_field", .03 + .10 * bands(256, 320, 5, 5) + .60 * np.exp(-rim / .22)), 1.6)


# ---------------------------------------------------------------- objects, game data, clips
def place(name, mesh, parent, location=(0, 0, 0)):
    ob = bpy.data.objects.new(name, mesh)
    ob.location, ob.parent = location, parent
    bpy.context.collection.objects.link(ob)
    return ob


def empty(name, parent=None, location=(0, 0, 0), size=5.0, turn=0.0):
    ob = bpy.data.objects.new(name, None)
    ob.empty_display_size, ob.empty_display_type, ob.parent = size, "ARROWS", parent
    ob.location, ob.rotation_euler = location, (0, 0, math.radians(turn))
    bpy.context.collection.objects.link(ob)
    return ob


def nozzle_marks(prefix, marks, parent, size):
    """Empties whose -Y axis points along the exhaust."""
    out = []
    for k, (p, d) in enumerate(marks):
        ob = empty(f"{prefix}_{k + 1:02d}", parent, p, size)
        ob.rotation_euler = FORE.rotation_difference(Vector(d)).to_euler() if Vector(d).dot(FORE) > -.999 else (0, 0, math.pi)
        out.append(ob)
    return out


def helper_hull(name, pts, parent):
    """Invisible convex mesh for the game, from points in the root's space."""
    c = sum(pts, Vector()) / len(pts)
    bm = bmesh.new()
    for p in pts:
        bm.verts.new(p - c)
    bmesh.ops.convex_hull(bm, input=bm.verts)
    bmesh.ops.dissolve_limit(bm, angle_limit=.01, verts=bm.verts, edges=bm.edges)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    uv = bm.loops.layers.uv.new("UVMap")
    for f in bm.faces:
        for lp in f.loops:
            q = lp.vert.co / 8
            lp[uv].uv = (q.x + q.z, q.y + q.z)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = place(name, me, parent, c - (parent.location if parent and parent.type == "MESH" else Vector()))
    ob.hide_render, ob.display_type = True, "WIRE"
    return ob


def helper_box(name, lo, hi, parent):
    return helper_hull(name, [Vector((x, y, z)) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])], parent)


def is_helper(ob):
    return ob.name.startswith(("Collision_", "Trigger_"))


def visible(objects):
    return [o for o in objects if o.type == "MESH" and not is_helper(o)]


def key(ob, path, index, samples):
    """Keys one channel from (frame, value) pairs and puts the object back at rest."""
    rest = getattr(ob, path)[index]
    for t, v in samples:
        getattr(ob, path)[index] = v
        ob.keyframe_insert(path, index=index, frame=t)
    getattr(ob, path)[index] = rest


def bake(ob, clip):
    """Moves the keyed action onto an NLA track; same-named tracks export as one clip."""
    ad = ob.animation_data
    act, slot = ad.action, ad.action_slot
    act.name = f"{clip}_{ob.name}"
    for fc in act.fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR"
    track = ad.nla_tracks.new()
    track.name = clip
    st = track.strips.new(clip, 1, act)
    if st.action_slot is None:
        st.action_slot = slot
    ad.action = None


def ease(a, z, t):
    t = min(max((t - a) / (z - a), 0), 1)
    return t * t * (3 - 2 * t)


def one_shot(ob, clip, path, index, delta, last=60, start=1, stop=None, step=2):
    """Mechanism clip from the stowed state at frame 1 to rest + delta."""
    rest = getattr(ob, path)[index]
    key(ob, path, index, [(t, rest + delta * ease(start, stop or last, t)) for t in [*range(1, last, step), last]])
    bake(ob, clip)


def light_up(ob, clip, start, stop, last):
    """Grows a glow plate from a pilot ember to its full size in its own plane."""
    for i in range(3):
        rest, full = ob.scale[i], ob["full"][i]
        key(ob, "scale", i, [(t, rest + (full - rest) * ease(start, stop, t)) for t in (1, start, *split(start, stop, 4)[1:], last)])
    bake(ob, clip)


def glow_plate(name, mesh, parent, location, thin):
    """Shared plate mesh, resting as a small ember; `thin` is the axis it keeps its thickness on."""
    ob = place(name, mesh, parent, location)
    ob["full"] = (1.0, 1.0, 1.0)
    ob.scale = [1.0 if k == thin else .16 for k in range(3)]
    return ob


REST = {}


def remember(objects):
    for ob in objects:
        REST[ob] = (ob.location.copy(), ob.rotation_euler.copy(), ob.scale.copy())


def reset():
    for ob, (loc, rot, sca) in REST.items():
        ob.location, ob.rotation_euler, ob.scale = loc, rot, sca


def play(frame, *clips):
    """Shows only the named clips at a frame, everything else at rest. Finished one-shots hold their end."""
    reset()
    scene.frame_set(frame)
    for ob in REST:                            # read straight from the curves: previews can go stale after an export
        ad = ob.animation_data
        if ad and ob.type != "ARMATURE":
            ad.use_nla = False
            for tr in ad.nla_tracks:
                if tr.name in clips:
                    for fc in tr.strips[0].action.fcurves:
                        getattr(ob, fc.data_path)[fc.array_index] = fc.evaluate(frame)
    bpy.context.view_layer.update()


def export(name, top, last):
    """Writes one object and everything under it, with every clip."""
    objects = [top, *top.children_recursive]
    remember(objects)
    for ob in objects:
        if ob.animation_data:
            ob.animation_data.use_nla = True
            for tr in ob.animation_data.nla_tracks:
                tr.mute = False
    scene.frame_start, scene.frame_end = 1, last
    scene.frame_set(1)
    reset()
    bpy.ops.object.select_all(action="DESELECT")
    for ob in objects:
        ob.select_set(True)
    bpy.ops.export_scene.gltf(filepath=os.path.join(HERE, name), export_format="GLB", use_selection=True,
                              export_apply=True, export_animations=True, export_animation_mode="NLA_TRACKS")


def triangles(obs):
    return sum(len(p.vertices) - 2 for ob in obs if ob.type == "MESH" for p in ob.data.polygons)


# ---------------------------------------------------------------- checks
def tree(obs, matrix=I4):
    verts, polys = [], []
    for ob in obs:
        n = len(verts)
        verts += [matrix @ ob.matrix_world @ v.co for v in ob.data.vertices]
        polys += [[n + i for i in p.vertices] for p in ob.data.polygons]
    return BVHTree.FromPolygons(verts, polys)


def report(label, a, *others):
    for tag, other in others:
        hits = a.overlap(other)
        if hits:
            print("COLLISION", label, tag, len(hits))


def check_control(label, marks, size):
    """Can a non-negative mix of thrusts push and turn both ways on every axis, with nothing left over?"""
    A = np.array([[*(-d), *((p / size).cross(-d))] for p, d in ((Vector(p), Vector(d)) for p, d in marks)]).T
    step = 1 / np.linalg.norm(A, 2) ** 2
    bad = []
    for i in range(12):
        goal = np.zeros(6)
        goal[i // 2] = 1 if i % 2 else -1
        x = np.zeros(A.shape[1])
        for _ in range(20000):
            x = np.maximum(0, x - step * (A.T @ (A @ x - goal)))
        if np.linalg.norm(A @ x - goal) > .01:
            bad.append((("push x", "push y", "push z", "turn x", "turn y", "turn z")[i // 2], goal[i // 2]))
    print("CONTROL", label, "all 12 directions OK" if not bad else f"MISSING {bad}")


# ---------------------------------------------------------------- presentation, never exported
SODIUM = (.92, 1, .50)


def light(name, kind, energy, color, toward=None, loc=(0, 0, 0), angle=2, **kw):
    d = bpy.data.lights.new(name, kind)
    d.energy, d.color = energy, color
    if kind == "SUN":
        d.angle = math.radians(angle)
    for k, v in kw.items():
        setattr(d, k, v)
    o = bpy.data.objects.new(name, d)
    o.location = loc
    if toward:
        o.rotation_euler = Vector(toward).to_track_quat("-Z", "Y").to_euler()
    bpy.context.collection.objects.link(o)
    return o


def space_scene():
    """Starfield, bloom and a camera; relight() adds the suns for each view."""
    world = bpy.data.worlds.new("Space")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    coord = nt.nodes.new("ShaderNodeTexCoord")
    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.inputs["Scale"].default_value = 130
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[0].color = .025, (.75, .8, .9, 1)
    ramp.color_ramp.elements[1].position, ramp.color_ramp.elements[1].color = .07, (.005, .008, .016, 1)
    nt.links.new(coord.outputs["Generated"], vor.inputs["Vector"])
    nt.links.new(vor.outputs["Distance"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], nt.nodes["Background"].inputs["Color"])
    camera_setup()


def camera_setup(bloom=.35):
    scene.use_nodes = True
    ct = scene.node_tree
    layers = next((n for n in ct.nodes if n.type == "R_LAYERS"), None) or ct.nodes.new("CompositorNodeRLayers")
    comp = next((n for n in ct.nodes if n.type == "COMPOSITE"), None) or ct.nodes.new("CompositorNodeComposite")
    glare = ct.nodes.new("CompositorNodeGlare")
    glare.glare_type = "BLOOM"
    for k, val in (("Threshold", 1.0), ("Strength", bloom), ("Size", .4)):
        if k in glare.inputs:
            glare.inputs[k].default_value = val
    ct.links.new(layers.outputs["Image"], glare.inputs["Image"])
    ct.links.new(glare.outputs["Image"], comp.inputs["Image"])
    cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
    cam.data.clip_end, cam.data.clip_start = 6000, .05
    bpy.context.collection.objects.link(cam)
    scene.camera = cam
    scene.render.engine = "BLENDER_EEVEE_NEXT"
    scene.eevee.taa_render_samples = 64
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.render.resolution_x, scene.render.resolution_y = 1600, 900


SUNS = []


def relight():
    """Warm key from the viewer's upper left, cool rim from the right and behind, soft fill."""
    if not SUNS:
        SUNS.extend([light("Key", "SUN", 4.4, (1, .94, .84)), light("Rim", "SUN", 2.6, (.50, .68, 1)),
                     light("Fill", "SUN", .55, (.62, .76, 1), angle=40)])
    R = scene.camera.rotation_euler.to_matrix()
    for o, v in zip(SUNS, ((-.40, .62, .72), (.95, .30, -.12), (.25, -.5, .8))):   # right, up, towards the viewer
        o.rotation_euler = (R @ -Vector(v)).to_track_quat("-Z", "Y").to_euler()


def look(loc, target, lens=50):
    cam = scene.camera
    cam.data.lens, cam.location = lens, loc
    cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()


def fit(direction, obs, lens=50, roll=None, room=1.06):
    """Points the camera from a direction and backs off until everything fits."""
    cam = scene.camera
    cam.data.lens = lens
    d = Vector(direction).normalized()
    cam.rotation_euler = roll or (-d).to_track_quat("-Z", "Y").to_euler()
    bpy.context.view_layer.update()
    pts = [ob.matrix_world @ v.co for ob in obs for v in list(ob.data.vertices)[::7]]
    centre = sum(pts, Vector()) / len(pts)
    loc, _ = cam.camera_fit_coords(bpy.context.evaluated_depsgraph_get(), [k for p in pts for k in p])
    cam.location = loc + d * ((loc - centre).length * (room - 1))


def render(name, suns=True):
    if suns:
        relight()
    scene.render.resolution_percentage = 50 if DRAFT else 100
    scene.eevee.taa_render_samples = 16 if DRAFT else 48
    scene.render.filepath = os.path.join(HERE, "renders", name + ".png")
    bpy.ops.render.render(write_still=True)


# ================================================================ CAPTURE GATE
Build.fine = .13                               # invisible at ship scale
root = empty("StandingOrder", size=10)


def gate_ring(b, profile, plain):
    """Closed ring of plated armor swept round the opening. profile: half width, corner radius, y; height follows."""
    loops = [square(a, a - (GX - GZ), r, y) for a, r, y in profile]
    core = square(35, 29, 5, sum(p[2] for p in profile) / len(profile))
    b.skin(loops + loops[:1], inside=lambda i, k: core[k], plain=plain)


b = Build()
gate_ring(b, [(OX, .5, Y_SLOT0), (OX, .5, -70), (OX, .5, Y_FRONT), (33.4, 3.5, Y_FRONT), (38.5, 6, Y_FRONT),
              (40.6, 7.6, -72.9), (41.7, 8.6, -71.2), (GX, 9, -69), (GX, 9, Y_SLOT0), (35, 5, Y_SLOT0)], (8, 9))
gate_ring(b, [(OX, .5, Y_BACK), (OX, .5, -56.5), (OX, .5, Y_SLOT1), (35, 5, Y_SLOT1), (GX, 9, Y_SLOT1), (GX, 9, -58),
              (41.4, 8.6, -56), (39.9, 7.4, -54.2), (37.4, 6, Y_BACK), (33, 3.5, Y_BACK)], (2, 3))
for s in (-1, 1):                              # recessed core between the two rings; the shutters park inside
    b.box((-GX + 1.2, Y_SLOT0, s * (OZ + 1.5)), (GX - 1.2, Y_SLOT1, s * (GZ - 1.2)), OLIVE, skip=("+y", "-y"))
    b.box((s * (GX - 3), Y_SLOT0, -OZ - 1.5), (s * (GX - 1.2), Y_SLOT1, OZ + 1.5), OLIVE, skip=("+y", "-y", "+z", "-z"))
    for y in (-65.72, -63.85, -62.15, -60.28):  # shutter rails across the opening and into the piers
        b.box((-GX + 3, y - .1, s * (OZ + .15)), (GX - 3, y + .1, s * (OZ + 1.55)), STEEL)
    for k in range(4):                         # shutter drive motors in the outer channel
        x = (k - 1.5) * 6.4
        b.box((x - 1.5, -64.6, s * (GZ - 1.3)), (x + 1.5, -61.4, s * (GZ - .35)), STEEL, chamfer=.15)
    for z in (-14, -7, 7, 14):
        b.box((s * (GX - 1.3), -64.6, z - 1.5), (s * (GX - .4), -61.4, z + 1.5), STEEL, chamfer=.15)
b.done("GateFrame", root)

# raised capture lip with an unbroken square of light set round it, reveal lamps, hazard corners
b = Build()
Y0, LW = Y_FRONT - 1.0, 3.2
for s in (-1, 1):
    b.box((-OX - LW, Y0, s * OZ), (OX + LW, Y_FRONT + .3, s * (OZ + LW)), OLIVE, chamfer=.35)
    b.box((s * OX, Y0, -OZ), (s * (OX + LW), Y_FRONT + .3, OZ), OLIVE, chamfer=.35, skip=("+z", "-z"))
    e = LW + .9
    for g, m, d in ((.45, SHADOW, .06), (.27, LAMP, .10)):
        b.box((-OX - e - g, Y_FRONT - d, s * (OZ + e - g)), (OX + e + g, Y_FRONT + .1, s * (OZ + e + g)), m)
        b.box((s * (OX + e - g), Y_FRONT - d, -OZ - e + g), (s * (OX + e + g), Y_FRONT + .1, OZ + e - g), m)
    for t in (-1, 1):
        for k in range(5):
            b.box((t * (OX + LW - .5 - k * 1.5), Y0 - .08, s * (OZ + .6)),
                  (t * (OX + LW - 1.25 - k * 1.5), Y0 + .1, s * (OZ + LW - .6)), OCHRE)
            if k > 1:
                b.box((t * (OX + .6), Y0 - .08, s * (OZ + 2.6 - k * 1.5)),
                      (t * (OX + LW - .6), Y0 + .1, s * (OZ + 1.85 - k * 1.5)), OCHRE)
for yc in (-70.5, -56.5):
    for s in (-1, 1):
        for k in range(11):
            u = (k - 5) * 5
            b.box((u - 1.9, yc - .3, s * (OZ + .2)), (u + 1.9, yc + .3, s * (OZ - .22)), LAMP)
        for k in range(8):
            u = (k - 3.5) * 5
            b.box((s * (OX + .2), yc - .3, u - 1.9), (s * (OX - .22), yc + .3, u + 1.9), LAMP)
b.done("CaptureLip", root)

# "Summons" tractor emitters at strict intervals round the lip, canted towards the centreline ahead of the gate
b = Build()
tractor_marks = []
spots = [(x, s * (OZ + 1.6)) for s in (-1, 1) for x in (-14, 0, 14)] + [(s * (OX + 1.6), z) for s in (-1, 1) for z in (-9, 9)]
for x, z in spots:
    d = (Vector((0, -190, 0)) - Vector((x, Y0, z))).normalized()
    u = Vector((1, 0, 0)) if abs(z) > OZ else Vector((0, 0, 1))
    v = d.cross(u).normalized()
    u = v.cross(d).normalized()
    p = Vector((x, Y0, z))
    ring = lambda h, t: [p + d * t + u * (h * i) + v * (h * j) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    b.hull(ring(1.35, -.8), ring(1.2, .35), p, STEEL)
    for h, t, m in ((1.05, .50, SHADOW), (.95, .56, LAMP), (.76, .62, SHADOW), (.62, .68, LAMP), (.44, .74, SHADOW), (.30, .80, LAMP)):
        b.hull(ring(h, .2), ring(h, t), p, m, (False, True))
    tractor_marks.append((p + d * .85, d))
b.done("TractorEmitters", root)

# "Writ" torpedo tubes: six over and six under the gate, all looking dead ahead
b = Build()
launcher_marks = []
for s in (-1, 1):
    face = Side(b, AFT * Y_FRONT, unit(0), unit(2), FORE, (-24, 24), (-40, 40))
    z = s * 29.9
    b.box((-23.2, Y_FRONT - .35, z - 2.0), (23.2, Y_FRONT + .1, z + 2.0), OLIVE, chamfer=.3)
    for x in (-19, -12, -5, 5, 12, 19):
        sq = lambda h: (x - h, x + h, z - h, z + h)
        face.ring(sq(1.55), sq(1.3), .34, .85, STEEL)
        face.ring(sq(1.3), sq(1.1), .85, .85, PALE)
        face.ring(sq(1.1), sq(1.1), .85, .37, SHADOW, reveal=True)
        face.quad(*sq(1.1), .37, SHADOW)
        for i in (-1, 1):                      # launch rails and the blast shutter's hazard bar
            face.block(x + i * .85 - .08, x + i * .85 + .08, z - .9, z + .9, .37, .7, STEEL)
        face.block(x - .7, x + .7, z + s * 1.62 - .08, z + s * 1.62 + .08, .3, .42, OCHRE)
        launcher_marks.append((Vector((x, Y_FRONT - .9, z)), FORE))
b.done("TorpedoTubes", root)

ship_ports = []
b = Build()
for s in (-1, 1):                              # inspection offices in the piers, decks 3 m apart
    for y, d in ((Y_FRONT, -1), (Y_BACK, 1)):
        for col in (34.2, 36.4):
            for k in range(13):
                z = (k - 6) * 3.0
                window(b, s * col, y, z, d, lit_at((col, y, z), .7))
    for t in (-1, 1):
        for k in range(6):
            x = t * (4.4 + k * 4.4)
            window(b, x, Y_BACK, s * 30.4, 1, lit_at((x, Y_BACK, 30.4), .55))
    x = s * GX                                 # personnel docking ports and rails in the flank channel
    b.box((x - 1.3 * s, -65.7, -2.6), (x + .7 * s, -60.3, 2.6), OLIVE, chamfer=.3)
    b.port((x + .7 * s, -63, 0), (s, 0, 0))
    ship_ports.append(Vector((x + 1.2 * s, -63, 0)))
    for y in (-65.3, -60.7):
        b.rail([(x + 1.1 * s, y, z) for z in (-1.0, 0, 1.0)], (.42 * s, 0, 0))
b.done("GateWindowsAndPorts", root)

# the bridge on top of the gate and the standby bridge under it, with approach sensors and long-range antennas
BRIDGE_GLASS = material("Bridge glass", (.030, .038, .034), .2, .08)             # tinted, but the crew behind it can see out
BRIDGE_GLASS.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = .35
BRIDGE_GLASS.surface_render_method = "BLENDED"
MATS.append(BRIDGE_GLASS)
BRIDGE_GLASS = len(MATS) - 1
for label, F in (("Upper", I4), ("Lower", FLIP)):
    b = Build(F @ Matrix.Translation((0, 0, GZ)))
    cut = lambda a, d, c, z: [Vector((p.x, -63.4 + p.z, z)) for p in octagon(a, d, c, 0)]
    fine = []
    for r in (cut(13.9, 7.6, 1.6, -.4), cut(13.9, 7.6, 1.6, 4.95), cut(13.2, 7.0, 1.5, 5.95), cut(11.4, 5.4, 1.2, 6.5)):
        out = []                               # split the long faces into plates
        for k in range(8):
            n = {2: 5, 6: 5, 0: 2, 4: 2}.get(k, 1)
            out += [r[k].lerp(r[(k + 1) % 8], j / n) for j in range(n)]
        fine.append(out)
    b.skin(fine, cap=(None, ARMOR))
    M = b.m.inverted()                         # the front wall is opened and rebuilt round two rows of real windows
    front = [f for f in b.bm.faces if all((M @ v.co).y < -70.99 and (M @ v.co).z < 4.96 for v in f.verts)]
    bmesh.ops.delete(b.bm, geom=front, context="FACES")
    s = Side(b, Vector((0, -71.0, 0)), unit(0), unit(2), -unit(1), (-12.3, 12.3), (-.4, 4.95))
    half, rows_ = PANE * PANES / 2, [.25 + r for r in PANE_ROWS]
    lo, hi = rows_[0] - PANE / 2, rows_[-1] + PANE / 2
    for u0, u1, v0, v1, m in ((-12.3, 12.3, -.4, lo, ARMOR), (-12.3, 12.3, hi, 4.95, OLIVE), (-12.3, -half, lo, hi, OLIVE), (half, 12.3, lo, hi, OLIVE)):
        s.quad(u0, u1, v0, v1, 0, m)
    for z in rows_:
        for k in range(PANES):
            u, h = (k - (PANES - 1) / 2) * PANE, PANE / 2
            pane = (u - PANE_HALF, u + PANE_HALF, z - PANE_HALF, z + PANE_HALF)
            s.ring((u - h, u + h, z - h, z + h), pane, 0, 0, ARMOR)
            s.ring(pane, pane, 0, -.45, WORN, reveal=True)
            s.quad(*pane, -.45, BRIDGE_GLASS)
    b.box((-half - .4, -71.45, hi + .02), (half + .4, -70.95, 5.15), STEEL, chamfer=.1)                    # shutter drum, and a brow lamp over it
    b.box((-half, -71.47, hi + .16), (half, -71.44, hi + .22), LAMP)
    for k in range(8):
        for z in (1.3, 3.5):
            window(b, (k - 3.5) * 2.9, -55.8, z, 1, lit_at((k, z, 0), .7))
    b.m = b.m @ Matrix.Translation((0, 0, 1.5))
    for s in (-1, 1):
        b.box((s * 7.6 - 2.2, -66, 4.7), (s * 7.6 + 2.2, -61.4, 6.2), OLIVE, chamfer=.3)
        b.box((s * 7.6 - 1.7, -66.15, 5.1), (s * 7.6 + 1.7, -65.9, 5.9), GLASS)
        b.drum((s * 3.4, -63.6, 5.3), (0, 0, 1), .8, .6, .8, STEEL)
        b.beam((s * 3.4, -63.6, 5.5), (s * 3.4, -63.6, 7.2), .35, .35, STEEL)
        b.nozzle((s * 3.4, -63.7, 7.2), (0, -1, .25), 1.5, .8, PALE, 24)
        b.beam((s * 3.4, -63.7, 7.2), (s * 3.4, -65.2, 7.58), .12, .12, STEEL)
    b.box((-.8, -62.4, 4.8), (.8, -60.8, 5.7), OLIVE, chamfer=.1)
    b.beam((0, -61.6, 5.5), (0, -61.6, 9.6), .2, .2, STEEL)
    for z in (7.4, 8.3, 9.2):
        b.beam((-1.2, -61.6, z), (1.2, -61.6, z), .1, .1, STEEL)
    b.done(f"GateControl_{label}", root)

# ================================================================ SENSOR TURRETS at the four corners of the gate
TY, TX = -63.0, 36.4
turrets = []


def trunk(b, cx):
    corner = lambda r, c, z: [Vector((cx + p.x, TY + p.z, z)) for p in octagon(r, r, c, 0)]
    b.skin([corner(4.6, 1.2, z) for z in (-10, -5, -.6, 2.4)] + [corner(4.2, 1.2, 4.6), corner(3.9, 1.3, 6)], cap=(None, OLIVE))
    b.drum((cx, TY, 6.35), (0, 0, 1), 3.7, 3.7, .9, STEEL, sides=28)
    b.drum((cx, TY, 7.0), (0, 0, 1), 3.2, 3.2, .4, SHADOW, sides=28)
    for d in (-1, 1):
        window(b, cx, TY + d * 4.6, 1.2, d, True)
    for k in range(4):                         # bearing drive motors around the ring
        t = math.pi / 4 + k * math.pi / 2
        b.drum((cx + 3.95 * math.cos(t), TY + 3.95 * math.sin(t), 6.2), (0, 0, 1), .4, .4, .9, WORN, sides=12)


def turret(b, cx):
    b.drum((cx, TY, 7.6), (0, 0, 1), 3.6, 3.3, .7, STEEL, sides=28)
    side = lambda x, k: [Vector((x, TY + y * k, 10.1 + (z - 10.1) * k)) for y, z in (
        (-2.9, 8.6), (-2.5, 7.9), (2.4, 7.9), (3.2, 9), (2.6, 11.4), (1.2, 12.3), (-1.8, 12.3), (-2.9, 11.6))]
    b.skin([side(cx - 2.2, .9), side(cx - 1.9, 1), side(cx + 1.9, 1), side(cx + 2.2, .9)], cap=(ARMOR, ARMOR))
    for s in (-1, 1):                          # twin searchlights on trunnions either side
        x = cx + s * 3.7
        b.drum((cx + s * 2.4, TY - .2, 10.1), (1, 0, 0), .7, .7, .9, STEEL, sides=16)
        b.drum((x, TY - .1, 10.1), (0, -1, 0), 1.15, 1.35, 3.6, OLIVE, sides=18)
        b.drum((x, TY - 2.1, 10.1), (0, -1, 0), 1.55, 1.55, .6, STEEL, sides=18)
        b.drum((x, TY - 2.42, 10.1), (0, -1, 0), 1.3, 1.3, .08, LAMP, sides=18)
        b.box((x - .06, TY - 2.55, 8.85), (x + .06, TY - 2.4, 11.35), SHADOW)
        b.box((x - 1.25, TY - 2.55, 10.04), (x + 1.25, TY - 2.4, 10.16), SHADOW)
        for k in range(3):
            b.drum((x, TY + 1.9 + k * .36, 10.1), (0, 1, 0), 1.25, 1.25, .12, STEEL, sides=14)
        b.drum((x, TY + 2.2, 10.1), (0, 1, 0), .7, .7, 1.3, SHADOW, sides=16)
    b.box((cx - 1.6, TY - 3.1, 8.9), (cx + 1.6, TY - 2.7, 11.4), GLASS, chamfer=.08)     # phased sensor face
    for k in range(4):
        b.box((cx - 1.65, TY - 3.18, 9.0 + k * .76), (cx + 1.65, TY - 3.05, 9.1 + k * .76), STEEL)
    b.box((cx - 1.0, TY - .8, 12.2), (cx + 1.0, TY + .8, 12.7), STEEL, chamfer=.12)
    b.beam((cx, TY, 12.6), (cx, TY, 15.4), .18, .18, STEEL)
    b.beam((cx - .9, TY, 14.6), (cx + .9, TY, 14.6), .1, .1, STEEL)


for level, F in (("Upper", I4), ("Lower", FLIP)):
    M = F @ Matrix.Translation((0, 0, GZ))
    for side, sx in (("Port", 1), ("Starboard", -1)):
        cx = sx * TX * (1 if level == "Upper" else -1)     # the half turn also swaps left and right
        b = Build(M)
        trunk(b, cx)
        b.done(f"TurretTrunk_{level}{side}", root)
        b = Build(M)
        turret(b, cx)
        turrets.append(b.done(f"SearchlightTurret_{level}{side}", root, M @ Vector((cx, TY, 7.25))))

# ================================================================ GATE SHUTTERS
leaves = []
Z_LEAF = OZ + 1.2
for side, sx in (("Port", 1), ("Starboard", -1)):
    for n in range(3):                         # leaf 1 leads to the centre, leaf 3 stays nearest the pier
        yc = -64.78 + n * 1.78
        xc = sx * (OX + .6 + LEAF_W / 2)       # parked just inside the pier
        b = Build()
        h, t = LEAF_W / 2, .42
        bars = [-h + .3 + k * (LEAF_W - .6) / 4 for k in range(5)]
        for k, u in enumerate(bars):
            w = .30 if k in (0, 4) else .22
            b.box((xc + u - w, yc - t, -Z_LEAF), (xc + u + w, yc + t, Z_LEAF), STEEL, chamfer=.05)
        for r in split(-Z_LEAF + .3, Z_LEAF - .3, 2.9):
            b.box((xc - h + .1, yc - t + .1, r - .2), (xc + h - .1, yc + t - .1, r + .2), STEEL)
            for u in bars[1:4:2]:
                b.box((xc + u - .5, yc - t - .1, r - .5), (xc + u + .5, yc + t + .1, r + .5), OLIVE)
        if n == 0:                             # hazard-marked closing edge
            zs = split(-Z_LEAF, Z_LEAF, 1.35)
            for k, (z0, z1) in enumerate(zip(zs, zs[1:])):
                b.box((xc - sx * h, yc - .6, z0), (xc - sx * (h - .75), yc + .6, z1), OCHRE if k % 2 else SHADOW)
        leaves.append((b.done(f"GateShutter_{side}_{n + 1}", root, (xc, yc, 0)), sx, n))

# ================================================================ ARMORED SHOULDERS AND THE SCANNER THROAT
ALONG = [Y_BLOCK, Y_BLOCK + MODULE + GAP, Y_BLOCK + 2 * (MODULE + GAP)]
Y_COWL = ALONG[2] - GAP                        # where the reactor section starts
SECTION = [(0, 0), (6, 0), (6, 2.5), (2.5, 6), (0, 6)]     # shoulder, measured from its inner corner
arm_hulls = []


def shoulder_loop(sx, sz, y, u=0.0):
    """u runs from 0 at the hull to 1 at the gate, widening and moving outward."""
    k, off = 1 + .55 * u, 8.6 * u ** 1.35
    return [Vector((sx * (BX + off + a * k), y, sz * (BZ + off + c * k))) for a, c in SECTION]


b = Build()
for sx in (-1, 1):
    for sz in (-1, 1):
        b.skin([shoulder_loop(sx, sz, y) for y in split(Y_COWL + .2, Y_BLOCK - .5, 5.6)])
        arm = [shoulder_loop(sx, sz, Y_BLOCK - .5 - 21.6 * k / 8, k / 8) for k in range(9)]
        b.skin(arm)
        for i in range(0, 8, 2):
            arm_hulls.append(arm[i] + arm[i + 2])
        for y in (Y_BLOCK - .5, ALONG[1] - GAP / 2):       # joint collars
            r = shoulder_loop(sx, sz, y)
            m = sum(r, Vector()) / 5
            g = [m + (p - m) * 1.07 for p in r]
            b.hull([p - AFT * .8 for p in g], [p + AFT * .8 for p in g], m, OLIVE)
b.done("ArmoredShoulders", root)

RINGS = (-49.5, -45.0, -40.5, -36.0)


def ring_size(y):
    off = 8.6 * ((Y_BLOCK - .5 - y) / 21.6) ** 1.35
    return BX + off + .6, BZ + off + .6


b = Build()
for yc in RINGS:                               # square rings shrinking towards the hull
    rx, rz = ring_size(yc)
    for s in (-1, 1):
        b.box((-rx - 1.8, yc - .8, s * rz), (rx + 1.8, yc + .8, s * (rz + 1.8)), STEEL, chamfer=.12)
        b.box((s * rx, yc - .8, -rz), (s * (rx + 1.8), yc + .8, rz), STEEL, chamfer=.12, skip=("+z", "-z"))
        b.box((-rx + .4, yc - .3, s * (rz + .05)), (rx - .4, yc + .3, s * (rz - .2)), LAMP)
        b.box((s * (rx + .05), yc - .3, -rz + .4), (s * (rx - .2), yc + .3, rz - .4), LAMP)
        for u in (-rx * .5, 0, rx * .5):       # scanner emitter housings outside the rings
            b.box((u - 1.7, yc - 1.2, s * (rz + 1.7)), (u + 1.7, yc + 1.2, s * (rz + 3.2)), OLIVE, chamfer=.4)
        for v in (-rz * .4, rz * .4):
            b.box((s * (rx + 1.7), yc - 1.2, v - 1.7), (s * (rx + 3.2), yc + 1.2, v + 1.7), OLIVE, chamfer=.4)
b.done("ScannerThroat", root)

b = Build()
arm_boxes = []
for sx in (-1, 1):                             # four berthing arms, folded clear of the approach lane
    for sz in (-1, 1):
        x, rz = sx * 15.5, ring_size(-45)[1]
        P = lambda y, z: Vector((x, y, sz * z))
        b.box((x - 1.0, -45.9, sz * (rz + .1)), (x + 1.0, -44.1, sz * (rz - .7)), OLIVE, chamfer=.15)
        b.drum(P(-45, rz - 1.1), (0, 0, 1), .85, .85, 1.0, STEEL, sides=20)
        s0, e0, e1 = P(-45, rz - 1.9), P(-36.3, rz - 6.4), P(-42.5, rz - 9.4)
        b.beam(s0, e0, .95, .8, PALE)
        b.drum(s0, (1, 0, 0), .8, .8, 1.3, WORN, sides=20)
        b.drum(e0, (1, 0, 0), .8, .8, 1.5, STEEL, sides=20)
        b.beam(e0, e1, .7, .65, PALE)
        b.beam(s0.lerp(e0, .35) + Vector((.65, 0, 0)), s0.lerp(e0, .9) + Vector((.65, 0, 0)), .22, .22, STEEL)
        b.drum(e1, (1, 0, 0), .6, .6, 1.2, STEEL, sides=20)
        b.box(e1 + Vector((-1.3, -.8, -sz * .4)), e1 + Vector((1.3, .8, -sz * 1.3)), OLIVE, chamfer=.12)
        for t in (-1, 1):
            b.box(e1 + Vector((t * 1.0 - .22, -.6, -sz * 1.2)), e1 + Vector((t * 1.0 + .22, .6, -sz * 2.7)), OCHRE, chamfer=.06)
        arm_boxes.append(((x - 1.4, -45.9, sz * (rz + .1)), (x + 1.4, -35.4, sz * (rz - 12.2))))
b.done("BerthingArms", root)

# ================================================================ CELL BLOCKS
ROWS = [-15, -14.2, -11.0, -7.8, -4.6, -1.4, 1.4, 4.6, 7.8, 11.0, 14.2, 15]
COLS = [-21, -20.2, -17.0, -13.8, -10.6, -7.4, 7.4, 10.6, 13.8, 17.0, 20.2, 21]


def cell_wall(along, across, share, reach=99, hole=None):
    """Identical recessed cells on a strict grid; rows beyond `reach` are left as calm armor."""
    def fill(s):
        if s.U[1] != 1:                        # roofs run along y in v: swap so every cell lies the same way
            s = Side(s.b, s.base, s.V, s.U, s.N, s.v, s.u)
        for c0, c1 in zip(across, across[1:]):
            if abs(c1 - c0 - CELL_V) > .01:
                if hole is None or c1 - c0 < 1:
                    s.quad(along[0], along[-1], c0, c1, 0, ARMOR if c1 - c0 < 1 else OLIVE)
                else:                          # leave the crew airlock open
                    for u0, u1, v0, v1 in ((along[0], hole - .72, c0, c1), (hole + .72, along[-1], c0, c1), (hole - .72, hole + .72, c0, -1.2), (hole - .72, hole + .72, 1.2, c1)):
                        s.quad(u0, u1, v0, v1, 0, OLIVE)
                continue
            for i, (a0, a1) in enumerate(zip(along, along[1:])):
                p = s.at((a0 + a1) / 2, (c0 + c1) / 2)
                if abs(c0 + c1) / 2 < reach:
                    s.cell(a0, a1, c0, c1, ARMOR, lit_at(p, share))
                elif i % 2 == 0:
                    a2 = along[min(i + 2, len(along) - 1)]
                    s.b.patch([s.at(a0, c0), s.at(a2, c0), s.at(a2, c1), s.at(a0, c1)], s.N, pick(p, MIX))
    return fill


def flush_radiator(b, axis, at, s, u0, u1, v0, v1, n):
    """Armored radiator set against the hull: heavy louvre blades in a rim. axis 0 side, 2 roof."""
    def bx(d0, d1, ua, ub, va, vb, m, c=0.0):
        lo, hi = [0, ua, 0], [0, ub, 0]
        lo[axis], hi[axis] = s * (at + d0), s * (at + d1)
        lo[2 - axis], hi[2 - axis] = va, vb
        b.box(lo, hi, m, chamfer=c)
    bx(-.1, .08, u0, u1, v0, v1, WORN)
    n = n * 2 // 3
    for v in split(v0 + .5, v1 - .5, (v1 - v0 - 1) / n):
        bx(-.05, .62, u0 + .3, u1 - .3, v - .17, v + .17, PALE)
    for ua, ub, va, vb in ((u0, u1, v0 - .15, v0 + .3), (u0, u1, v1 - .3, v1 + .15), (u0 - .15, u0 + .3, v0, v1), (u1 - .3, u1 + .15, v0, v1)):
        bx(-.1, .75, ua, ub, va, vb, OLIVE, .1)


b = Build()                                    # inner core seen in the joint between the blocks
b.box((-24, ALONG[1] - GAP - 1, -18), (24, ALONG[1] + 1, 18), SHADOW)
y = ALONG[1] - GAP / 2
for s in (-1, 1):
    for k in range(9):
        b.box((s * 22, y - .95, (k - 4) * 3.3 - .35), (s * 25.1, y + .95, (k - 4) * 3.3 + .35), STEEL)
    for k in range(12):
        x = (k - 5.5) * 3.3
        b.box((x - .35, y - .95, s * 17), (x + .35, y + .95, s * 19.1), STEEL)
b.done("BlockJoint", root)

for n in range(2):
    b = Build()
    y0 = ALONG[n]
    y1 = y0 + MODULE
    along = split(y0, y1, CELL_U)
    ends = ("-y",) if n == 0 else ()
    wall = cell_wall(along, ROWS, .62, 99 if n == 0 else 7, y0 + (16.55 if n == 0 else 24.45))
    roof = panels(4.2, 8.2)                    # calm plain armor above and below
    b.box((-26, y0, -15), (26, y1, 15), ARMOR, skip=("+z", "-z") + ends, faces={"+x": wall, "-x": wall})
    b.box((-21, y0 + (.05 if n else 0), -20), (21, y1 - .05, 20), ARMOR, skip=("+x", "-x") + ends,
          faces={"+z": roof, "-z": roof})
    for s in (-1, 1):
        for k in (0, 5, 10):                   # pressure bulkhead frames
            yc = min(max(y0 + k * CELL_U, y0 + .35), y1 - .35)
            b.box((s * 25.9, yc - .35, -15.1), (s * 26.7, yc + .35, 15.1), PALE, chamfer=.08)
        for ya, yb in ((y0 + .9, y0 + 7.4), (y0 + 33.6, y1 - .9)):
            for z in (-.8, 0, .8):             # service conduits in the centre band
                b.box((s * 25.9, ya, z - .2), (s * 26.4, yb, z + .2), STEEL, chamfer=.06)
        for ya in (y0 + 10.25, y0 + 30.75):    # personnel airlock with docking collar
            b.box((s * 25.8, ya - 2.6, -1.95), (s * 26.6, ya + 2.6, 1.95), OLIVE, chamfer=.3)
            b.port((s * 26.6, ya, 0), (s, 0, 0))
            ship_ports.append(Vector((s * 27.1, ya, 0)))
            for t in (-1, 1):
                b.rail([(s * 27.0, ya + t * 2.2, z) for z in (-1.0, 0, 1.0)], (s * .45, 0, 0))
        if n:                                  # main radiators outboard of the field-cell spines
            for d in (-1, 1):
                yc = (y0 + y1) / 2 + d * 10.1
                for x0, x1 in ((9.6, 20.2), (-20.2, -9.6)):
                    flush_radiator(b, 2, 20, s, yc - 9.3, yc + 9.3, x0, x1, 18)
    b.done(f"CellBlock_{n + 1}", root)

# ================================================================ ESCAPE PODS, CREW AIRLOCKS, SPACEWALK ROUTES
# 32 pods of 24 seats: strict rows of ejection hatches in the calm armor beside the second cell block.
b = Build()
escapes, airlocks, grabs = [], [], []
for s in (-1, 1):
    for t in (1, -1):
        for k in range(8):
            y, z, x = ALONG[1] + 2.56 + k * 5.126, t * 11.0, s * 26
            f = Side(b, Vector((x, 0, 0)), unit(1), unit(2), Vector((s, 0, 0)), (0, 0), (0, 0))
            sq = lambda h: (y - h, y + h, z - h, z + h)
            f.ring(sq(1.95), sq(1.6), .0, .34, OLIVE)
            f.ring(sq(1.6), sq(1.6), .34, .1, SHADOW, reveal=True)
            f.ring(sq(1.5), sq(1.2), .1, .26, OCHRE)
            f.quad(*sq(1.2), .26, PALE)
            f.quad(y - .45, y + .45, z - .16, z + .16, .28, SHADOW)
            b.box((x, y - .5, z + t * 1.72 - .08), (x + s * .42, y + .5, z + t * 1.72 + .08), LAMP)
            escapes.append((Vector((x + s * .3, y, z)), Vector((s, 0, 0))))
XA = 27.75                                     # outer face of the armored airlock porches
for y in (ALONG[0] + 16.55, ALONG[1] + 24.45):
    for s in (1, -1):
        p = lambda x0, y0, z0, x1, y1, z1, m, c=0: b.box((s * x0, y + y0, z0), (s * x1, y + y1, z1), m, chamfer=c)
        p(25.9, -1.5, -1.75, XA, -.7, 1.75, OLIVE, .15)
        p(25.9, .7, -1.75, XA, 1.5, 1.75, OLIVE, .15)
        p(25.9, -.75, 1.17, XA, .75, 1.75, OLIVE)
        p(25.9, -.75, -1.75, XA, .75, -1.17, OLIVE)
        for e in (-1.32, 1.24):                                    # rails for the sliding outer door
            p(XA - .05, -.8, e, XA + .2, 2.35, e + .08, STEEL)
        for e in (-.88, .76):
            p(XA - .02, e, -1.2, XA + .03, e + .12, 1.2, OCHRE)
        p(XA - .02, -.35, 1.42, XA + .06, .35, 1.6, LAMP)
        airlocks.append(Vector((s * XA, y, 0)))


def spacewalk_rail(pts, stand, mat=STEEL):
    """Handrail with a marked hold at every post."""
    b.rail(pts, stand, mat, .08)
    grabs.extend(Vector(p) + Vector(stand) for p in pts)


for sx in (-1, 1):
    X = Vector((.42 * sx, 0, 0))
    for y in (ALONG[0], ALONG[1]):             # ladder up the middle pressure frame, airlock level to shoulder
        yc = y + 5 * CELL_U
        for side in (-.32, .32):
            b.beam((sx * 27.12, yc + side, 1.9), (sx * 27.12, yc + side, 17.2), .07, .07, OCHRE)
        for k in range(26):
            b.beam((sx * 27.12, yc - .32, 2.1 + k * .6), (sx * 27.12, yc + .32, 2.1 + k * .6), .05, .05, STEEL)
        grabs += [Vector((sx * 27.12, yc, z)) for z in (2.1, 8.1, 14.1)]
    spacewalk_rail([(sx * 27, y, 16.9) for y in split(Y_BLOCK, 54, 7.7)], X)                          # to the weapons and the drive
    run = []
    for k in range(8):                         # and forward to the gate's sensor turrets
        r = shoulder_loop(sx, 1, Y_BLOCK - .5 - 21.6 * k / 8, k / 8)
        run.append(r[1].lerp(r[2], .75))
    spacewalk_rail(run, X)
    spacewalk_rail([(sx * 25.3, Y_BLOCK, z) for z in (13, 10.6, 8.3)], (0, -.42, 0))                  # over the edge to the bay
    spacewalk_rail([(sx * x, Y_BLOCK, 8.3) for x in (24.9, 20.5, 16.4, 12.6, 9)], (0, -.42, 0))
b.done("EscapeHatchesAndAirlocks", root)

# The room behind each outer door. Every exit is recorded: suits hang in numbered bays, two people stand on marked
# plates, the register reads them, and only then does the outer door unlock. Built once: x across, y inboard, door at y 0.
b = Build()
RX, R0, R1, RZ, RC = 1.7, 1.75, 5.35, 1.2, 9.6     # half width, room start and end, half height, end of the corridor
inner = lambda pts, n, m: b.poly([Vector(p) for p in pts], Vector(n), m)
for t in (-1, 1):
    for x0, x1, y0, y1 in ((-.75, .75, 0, R0), (-RX, RX, R0, R1), (-.95, .95, R1, RC)):
        inner([(x0, y0, t * RZ), (x1, y0, t * RZ), (x1, y1, t * RZ), (x0, y1, t * RZ)], (0, 0, -t), ARMOR if t > 0 else OLIVE)
    for x, y0, y1 in ((.75, 0, R0), (RX, R0, R1), (.95, R1 + .12, RC)):
        inner([(t * x, y0, -RZ), (t * x, y1, -RZ), (t * x, y1, RZ), (t * x, y0, RZ)], (-t, 0, 0), ARMOR)
    inner([(t * .72, R0, -RZ), (t * RX, R0, -RZ), (t * RX, R0, RZ), (t * .72, R0, RZ)], (0, 1, 0), PALE)
    for y, n in ((R1, -1), (R1 + .12, 1)):
        inner([(t * .65, y, -RZ), (t * RX, y, -RZ), (t * RX, y, RZ), (t * .65, y, RZ)], (0, n, 0), PALE)
    b.box((t * .65, R1 - .03, -RZ), (t * .77, R1 + .15, 1.0), OCHRE)                                   # inner door frame
    for y0, y1, x in ((R0 + .2, R1 - .2, 1.15), (R1 + .3, RC - .3, .75)):
        b.box((t * x - .06, y0, RZ - .05), (t * x + .06, y1, RZ + .01), CABIN)                       # ceiling light
b.box((-.77, R1 - .03, 1.0), (.77, R1 + .15, 1.14), OCHRE)
for k in range(17):                            # raised steel bars that magnetic boots hold to
    y = .12 + k * .33
    w = .68 if y < R0 else 1.62
    b.box((-w, y, -RZ), (w, y + .09, -RZ + .025), STEEL)
for y in (2.9, 4.1):                           # the two standing plates
    b.box((-.36, y - .36, -RZ), (.36, y + .36, -RZ + .03), OCHRE)
    b.box((-.30, y - .30, -RZ), (.30, y + .30, -RZ + .036), WORN)


for k in range(4):                             # suit bays along one wall, numbered by lit squares
    y = R0 + .50 + k * .87
    b.box((1.62, y - .36, -RZ), (RX, y + .36, .98), SHADOW)
    b.box((1.10, y - .41, -RZ), (RX, y - .37, 1.02), STEEL)
    b.box((1.10, y - .41, 1.00), (RX, y + .46, 1.08), OLIVE)
    b.box((1.50, y - .05, .66), (RX, y + .05, .72), STEEL)
    if k > 1:                                  # signed out: only the spare air cylinders are left
        for t in (-.13, .13):
            b.drum((1.46, y + t, -RZ), (0, 0, 1), .10, .10, .92, WORN, sides=12)
            b.drum((1.46, y + t, -RZ + .92), (0, 0, 1), .10, .035, .10, OCHRE, sides=12)
        b.box((1.34, y - .26, -.62), (1.40, y + .26, -.56), STEEL)
    for j in range(k + 1):
        b.box((1.085, y - .12 + j * .08, 1.02), (1.10, y - .07 + j * .08, 1.06), LAMP)
b.box((1.10, R1 - .19, -RZ), (RX, R1 - .15, 1.02), STEEL)
b.box((-RX, 2.0, -.78), (-1.27, 3.7, -.70), OLIVE)                                                  # bench with tool lockers beneath
for k in range(3):
    b.box((-RX, 2.03 + k * .56, -1.15), (-1.32, 2.55 + k * .56, -.80), WORN)
    b.box((-1.325, 2.22 + k * .56, -.93), (-1.30, 2.36 + k * .56, -.90), STEEL)
b.beam((-1.60, 2.0, .15), (-1.60, 3.7, .15), .045, .045, OCHRE)                                     # handholds
for y in (2.0, 2.85, 3.7):
    b.beam((-1.60, y, .15), (-RX, y, .15), .04, .04, STEEL)
for t in (-1, 1):
    for z in (-1, 1):
        b.beam((t * .9, R0 + .10, z * .5), (t * .9, R0, z * .5), .04, .04, STEEL)
    b.beam((t * .9, R0 + .10, -.5), (t * .9, R0 + .10, .5), .045, .045, OCHRE)
b.box((-RX, 3.95, -.35), (-1.48, 5.10, .72), OLIVE)                                                 # pressure control desk
b.box((-1.49, 4.02, -.05), (-1.46, 4.55, .64), SHADOW)
for k in range(4):
    b.box((-1.465, 4.08, .06 + k * .13), (-1.45, 4.08 + (.38, .30, .20, .34)[k], .12 + k * .13), LAMP)
for k in range(3):                             # valve wheels: fill, drain, emergency
    b.drum((-1.45, 4.80, -.12 + k * .30), (1, 0, 0), .11, .11, .04, OCHRE if k == 2 else STEEL, sides=12)
    b.drum((-1.42, 4.80, -.12 + k * .30), (1, 0, 0), .035, .035, .06, WORN, sides=8)
b.beam((-1.1, 5.15, -RZ), (-1.1, 5.15, -.25), .10, .10, STEEL)                                      # register post by the inner door
b.box((-1.24, 5.04, -.28), (-.96, 5.24, -.16), OLIVE)
b.box((-1.20, 5.08, -.165), (-1.00, 5.20, -.145), LAMP)
for t in (-1, 1):                              # vent grids overhead
    for k in range(4):
        b.box((t * .55 - .16, 2.3 + k * .8, RZ - .03), (t * .55 + .16, 2.62 + k * .8, RZ + .01), SHADOW)
for k in range(5):                             # corridor: ribs, handrail, floor line, a door at the end
    y = R1 + .55 + k * .85
    for t in (-1, 1):
        b.box((t * .95, y - .05, -RZ), (t * .88, y + .05, RZ), STEEL)
    b.box((-.95, y - .05, RZ - .08), (.95, y + .05, RZ), STEEL)
for t in (-1, 1):
    b.beam((t * .85, R1 + .3, -.15), (t * .85, RC - .1, -.15), .045, .045, OCHRE)
    b.box((t * .55, R1 + .15, -RZ), (t * .60, RC, -RZ + .012), OCHRE)
inner([(-.95, RC, -RZ), (.95, RC, -RZ), (.95, RC, RZ), (-.95, RC, RZ)], (0, -1, 0), PALE)
b.box((-.62, RC, -RZ), (.62, RC - .06, .95), STEEL)
b.box((-.015, RC - .07, -RZ), (.015, RC, .95), SHADOW)
b.box((-.30, RC - .08, 1.0), (.30, RC, 1.08), LAMP)
room = b.mesh("AirlockRoom")
b = Build()                                    # inner door, rises into the ceiling
b.box((-.66, -.035, -1.1), (.66, .035, 1.1), PALE)
for z in (-.8, -.35, .1):
    b.box((-.60, -.05, z), (.60, .05, z + .08), STEEL)
b.box((-.22, -.042, .42), (.22, .042, .78), GLASS)
b.box((-.66, -.052, -1.1), (.66, .052, -.98), OCHRE)
inner_door = b.mesh("AirlockInnerDoor")
b = Build()
b.box((-.13, -.03, -.045), (.13, .01, .045), GREEN)
safe = b.mesh("AirlockStatusSafe")
b = Build()                                    # a barred square, so the state never depends on color alone
b.box((-.13, -.03, -.045), (.13, .01, .045), RED)
b.box((-.13, -.034, -.010), (.13, .01, .010), SHADOW)
unsafe = b.mesh("AirlockStatusUnsafe")
with bpy.data.libraries.load(os.path.join(HERE, "stelk_eva_rack.blend")) as (_, lib):       # written by build_eva_suit.py
    lib.objects = ["RackedSuit"]
rack_suit = lib.objects[0].data
SUIT_COLORS = {"Pressure cloth": OLIVE, "Armor grey": ARMOR, "Clear visor": SHADOW, "Suit lamp": LAMP, "Ochre": OCHRE, "Dull steel": STEEL, "Black glass": SHADOW}
for i, m in enumerate(list(rack_suit.materials)):
    rack_suit.materials[i] = MATS[SUIT_COLORS.get(m.name.split(".")[0], SHADOW)]     # the skin slot is left over and empty
airlock_inner = []
for k, c in enumerate(airlocks):
    R = Matrix.Rotation(math.copysign(math.pi / 2, c.x), 3, "Z")
    parts_ = [(f"AirlockRoom_{k + 1:02d}", room, (0, 0, 0)), (f"AirlockInnerDoor_{k + 1:02d}", inner_door, (0, R1 + .06, -.1)),
              (f"AirlockStatus_{k + 1:02d}_Safe", safe, (-.18, R1 - .04, 1.07)), (f"AirlockStatus_{k + 1:02d}_Unsafe", unsafe, (.18, R1 - .04, 1.07))]
    for name, me, p in parts_:
        ob = place(name, me, root, c + R @ Vector(p))
        ob.rotation_euler = R.to_euler()
        if me is inner_door:
            airlock_inner.append(ob)
    for j in range(2):                         # separate parts, so a suit leaves the rack when somebody wears it
        ob = place(f"RackedSuit_{2 * k + j + 1:02d}", rack_suit, root, c + R @ Vector((1.275, R0 + .545 + j * .87, -RZ + .03)))
        ob.rotation_euler = (R @ Matrix.Rotation(-math.pi / 2, 3, "Z")).to_euler()
airlock_doors = []
for k, c in enumerate(airlocks):
    s = 1 if c.x > 0 else -1
    b = Build()
    b.box((c.x + s * .04, c.y - .73, -1.2), (c.x + s * .14, c.y + .73, 1.2), PALE, chamfer=.03)
    b.box((c.x + s * .13, c.y - .3, .35), (c.x + s * .17, c.y + .3, .8), GLASS)
    b.beam((c.x + s * .22, c.y - .5, -.35), (c.x + s * .22, c.y - .5, .35), .05, .05, OCHRE)
    for z in (-.3, .3):
        b.box((c.x + s * .13, c.y - .53, z - .03), (c.x + s * .23, c.y - .47, z + .03), STEEL)
    airlock_doors.append(b.done(f"AirlockDoor_{k + 1:02d}", root, (c.x + s * .09, c.y, 0)))

# ================================================================ FASTER-THAN-LIGHT DRIVE
# Two rows of square field cells along the spine and two along the keel, lit in strict order bow to stern.
FTL_N, FTL_P, FTL_Z = 14, 6.05, 23.6
FTL_Y0 = Y_BLOCK + 1.6
plate = Build()
plate.box((-1.95, -1.95, -.1), (1.95, 1.95, .1), DRIVE)
plate = plate.mesh("FieldCellGlow")
field_glow, ftl_marks = [], []
for label, F in (("Dorsal", I4), ("Ventral", FLIP)):
    b = Build(F)
    y1 = FTL_Y0 + FTL_N * FTL_P
    top = Side(b, UP * FTL_Z, unit(0), unit(1), UP, (-7, 7), (FTL_Y0, y1))
    for i in (-1, 1):
        for k in range(FTL_N):
            top.field_cell(i * 3.3, FTL_Y0 + (k + .5) * FTL_P, FTL_P / 2)
    a = 3.3 + FTL_P / 2
    top.quad(-3.3 + FTL_P / 2, 3.3 - FTL_P / 2, FTL_Y0, y1, 0, PALE)
    ys = [FTL_Y0 + k * FTL_P for k in range(FTL_N + 1)]
    for s in (-1, 1):                          # battered armor flanks, ramped at both ends
        for ya, yb in zip(ys, ys[1:]):
            for (xa, za), (xb, zb) in (((a, FTL_Z), (7.0, FTL_Z - .5)), ((7.0, FTL_Z - .5), (8.2, 19.9))):
                q = [Vector((s * xa, ya, za)), Vector((s * xa, yb, za)), Vector((s * xb, yb, zb)), Vector((s * xb, ya, zb))]
                b.patch(q, Vector((s, 0, .6)), pick(q[0], MIX))
        for y in ys:                           # mounts tying every cell to the hull
            b.beam((s * 8.5, y, 19.8), (s * 7.0, y, FTL_Z - .3), .55, .7, STEEL)
        for k in range(FTL_N):                 # coolant and power feeds between the mounts
            for t, r, m in ((.25, .3, WORN), (.62, .3, OCHRE if k % 7 == 0 else STEEL)):
                x, z = s * (8.35 - 1.2 * t), 20.05 + 2.9 * t
                b.beam((x, ys[k] + .25, z), (x, ys[k + 1] - .25, z), r, r, m)
    for y, d in ((FTL_Y0, -1), (y1, 1)):
        ye = y + d * (1.3 if d < 0 else 3.4)
        lo, hi = [Vector((x, ye, 19.9)) for x in (-8.2, 8.2)], [Vector((x, y, FTL_Z - .5)) for x in (-7, 7)]
        t0, t1 = [Vector((x, y, FTL_Z)) for x in (-a, a)]
        b.poly([lo[0], lo[1], hi[1], hi[0]], Vector((0, d, .7)), OLIVE)
        b.poly([hi[0], hi[1], t1, t0], Vector((0, d, .7)), OLIVE)
        for s, l, h in ((-1, lo[0], hi[0]), (1, lo[1], hi[1])):
            b.poly([l, h, Vector((s * 8.2, y, 19.9))], Vector((s, 0, 0)), OLIVE)
    b.done(f"FieldCellSpine_{label}", root)
    for k in range(FTL_N):
        for i in (-1, 1):
            p = F @ Vector((i * 3.3, FTL_Y0 + (k + .5) * FTL_P, FTL_Z - 2.2))
            field_glow.append((glow_plate(f"FieldGlow_{label}_{k + 1:02d}_{'Port' if p.x > 0 else 'Starboard'}", plate, root, p, 2), k))
            d = F.to_3x3() @ UP
            ftl_marks.append((p + d * 2.2, d))

# ================================================================ LAUNCH BAY AND BRIDGE WINDOWS, facing the throat
b = Build()
s = Side(b, Vector((0, Y_BLOCK, 0)), unit(0), unit(2), -unit(1), (-26, 26), (-20, 20))


def region(u0, u1, v0, v1, kind):
    us, vs = split(u0, u1, CELL_U), split(v0, v1, CELL_V)
    for a0, a1 in zip(us, us[1:]):
        for c0, c1 in zip(vs, vs[1:]):
            p = s.at((a0 + a1) / 2, (c0 + c1) / 2)
            if kind == "cell":
                s.cell(a0, a1, c0, c1, ARMOR, lit_at(p))
            else:
                s.b.patch([s.at(a0, c0), s.at(a1, c0), s.at(a1, c1), s.at(a0, c1)], s.N, pick(p, MIX))


for t in (-1, 1):
    m = lambda a, c: sorted((t * a, t * c))
    region(-26, 26, *m(14.4, 20), "flat")
    region(-16.4, 16.4, *m(BAY_Z, 8), "flat")
    region(*m(BAY_X, 16.4), -BAY_Z, BAY_Z, "flat")
    region(*m(16.4, 24.6), -14.4, 14.4, "cell")
    region(*m(24.6, 26), -14.4, 14.4, "flat")
    # window grid of the inspection hall above the bay, and of its twin below
    half = PANE * PANES / 2
    zs = [BRIDGE_FLOOR + r for r in PANE_ROWS]
    lo, hi = zs[0] - PANE / 2, zs[-1] + PANE / 2
    region(-16.4, 16.4, *m(8, lo), "flat")
    region(-16.4, 16.4, *m(hi, 14.4), "flat")
    region(*m(half, 16.4), lo, hi, "flat")
    region(*m(half, 16.4), -hi, -lo, "flat")
    for z in zs:
        for k in range(PANES):
            u, h = (k - (PANES - 1) / 2) * PANE, PANE / 2
            pane = (u - PANE_HALF, u + PANE_HALF, t * z - PANE_HALF, t * z + PANE_HALF)
            s.ring((u - h, u + h, t * z - h, t * z + h), pane, 0, 0, OLIVE)
            s.ring(pane, pane, 0, -.45, WORN, reveal=True)
            s.quad(*pane, -.45, GLASS)
            s.block(u - .6, u + .6, t * z + .72, t * z + .77, -.45, -.41, SHADOW, LAMP)
    b.box((-half - .5, Y_BLOCK - .45, t * (hi + .02)), (half + .5, Y_BLOCK + .1, t * (hi + .5)), STEEL, chamfer=.1)   # shutter drum housing
    # visible rails for the bay door
    b.box((-17, Y_BLOCK - 1.0, t * 6.75), (17, Y_BLOCK + .1, t * 7.35), STEEL, chamfer=.08)
    b.box((-17, Y_BLOCK - 1.0, t * 6.5), (17, Y_BLOCK - .9, t * 6.8), STEEL)
    for u in (-14, -7, 7, 14):
        b.box((u - .8, Y_BLOCK - .8, t * 7.3), (u + .8, Y_BLOCK + .1, t * 7.95), OLIVE, chamfer=.08)
hole = (-BAY_X, BAY_X, -BAY_Z, BAY_Z)
s.ring(hole, hole, 0, -BAY_D, [OLIVE, WORN, WORN, WORN], reveal=True)
s.quad(*hole, -BAY_D, WORN)
YB = Y_BLOCK + BAY_D
b.done("BayAndBridgeFront", root)

b = Build()                                    # the bay is a working room: decks, walls, service gear, holding pen
DECK = -BAY_Z
for d in (-1, 1):                              # wall plating between the frames
    for k in range(5):
        ya, yb = Y_BLOCK + 1.0 + k * 4.1, Y_BLOCK + 4.7 + k * 4.1
        for z0, z1, m in ((-6.1, -4.7, OLIVE), (-4.5, -1.3, ARMOR), (-1.1, 2.1, PALE), (2.3, 5.4, ARMOR)):
            x = d * (BAY_X - .06)
            b.patch([Vector((x, ya, z0)), Vector((x, yb, z0)), Vector((x, yb, z1)), Vector((x, ya, z1))], Vector((-d, 0, 0)), m)
for k in range(5):                             # frames with lamps
    y = Y_BLOCK + 4.9 + k * 4.1
    if k == 4:
        y = YB - .3
    for d in (-1, 1):
        b.box((d * (BAY_X + .1), y - .25, DECK), (d * (BAY_X - .45), y + .25, BAY_Z), STEEL)
        b.box((d * (BAY_X - .4), y - .13, -2.5), (d * (BAY_X - .52), y + .13, 3.5), LAMP)
        b.box((d * 4 - 1.6, y - .2, BAY_Z - .4), (d * 4 + 1.6, y + .2, BAY_Z - .6), LAMP)
    b.box((-BAY_X, y - .25, BAY_Z + .1), (BAY_X, y + .25, BAY_Z - .45), STEEL)
flat = lambda x0, y0, x1, y1, m: b.box((x0, y0, DECK - .1), (x1, y1, DECK + .012), m, skip=("-z",))
PAD = Y_BLOCK + 9.0
for d in (-1, 1):                              # floor markings: landing square, centreline, walkway edges, guide lights
    flat(d * 5.0, PAD - 5.2, d * 5.2, PAD + 5.2, OCHRE)
    flat(-5.0, PAD + d * 5.2 - .1, 5.0, PAD + d * 5.2 + .1, OCHRE)
    for k in range(5):
        flat(d * 6.9, Y_BLOCK + 1.5 + k * 3.4, d * 7.05, Y_BLOCK + 3.5 + k * 3.4, PALE)
    for k in range(6):
        flat(d * 5.45, Y_BLOCK + 1.4 + k * 2.2, d * 5.62, Y_BLOCK + 2.0 + k * 2.2, LAMP)
flat(-.1, Y_BLOCK + 1.2, .1, PAD - 1.2, OCHRE)
flat(-1.2, PAD - .1, 1.2, PAD + .1, OCHRE)
CR = YB - 2.6                                  # control room over the aft deck, looking down the bay
b.box((-5.4, CR, 1.5), (5.4, YB, 1.9), OLIVE, chamfer=.08)
b.box((-5.4, CR, 1.9), (5.4, CR + .25, 2.5), ARMOR)
b.box((-5.4, CR, 4.1), (5.4, YB, 4.8), ARMOR, chamfer=.08)
for d in (-1, 1):
    b.box((d * 5.4, CR, 1.9), (d * 5.15, YB, 4.1), ARMOR)
    b.box((d * 4.3 - .15, CR + .3, .2), (d * 4.3 + .15, YB, 1.5), STEEL)          # brackets
for k in range(6):
    x = -5.2 + k * 2.08
    b.box((x - .1, CR - .04, 2.45), (x + .1, CR + .2, 4.15), OLIVE)
b.box((-5.2, CR + .10, 2.5), (5.2, CR + .13, 2.62), STEEL)
b.box((-5.15, YB - .3, 1.9), (5.15, YB - .2, 4.1), WORN)
b.box((-4.8, CR + .4, 1.9), (4.8, CR + .95, 2.72), OLIVE)                          # desks and their lit panels
for k in range(5):
    x = -4.16 + k * 2.08
    b.box((x - .7, CR + .5, 2.7), (x + .7, CR + .85, 2.75), LAMP)
    b.box((x - .6, YB - .34, 2.7), (x + .6, YB - .28, 3.6), GLASS if k % 2 else LAMP)
    b.box((x - .6, CR + 1.1, 4.02), (x + .6, CR + 1.5, 4.12), CABIN)
for x, m in ((-1.35, OCHRE), (6.55, OCHRE)):   # crew doors on the aft wall, 2.2 m tall
    b.box((x - .85, YB + .1, DECK), (x + .85, YB - .22, DECK + 2.45), m)
    b.box((x - .65, YB, DECK + .02), (x + .65, YB - .28, DECK + 2.2), STEEL, chamfer=.04)
    b.box((x - .03, YB, DECK + .1), (x + .03, YB - .31, DECK + 2.1), SHADOW)
    b.box((x - .3, YB, DECK + 2.6), (x + .3, YB - .25, DECK + 2.72), CABIN)
    b.box((x + .95, YB, DECK + 1.1), (x + 1.2, YB - .2, DECK + 1.5), OLIVE)
for d in (-1, 1):                              # travelling crane on its rails, parked aft of the pad
    b.box((d * 7.35, Y_BLOCK + 5.4, 5.1), (d * 7.75, YB - .6, 5.45), STEEL)
    b.box((d * 7.2, -14.9, 4.75), (d * 7.72, -13.5, 5.2), OCHRE, chamfer=.05)
b.box((-7.4, -14.5, 4.85), (7.4, -13.9, 5.4), OLIVE, chamfer=.06)
b.box((2.0, -14.9, 4.55), (3.6, -13.5, 5.5), STEEL, chamfer=.08)
b.beam((2.8, -14.2, 4.6), (2.8, -14.2, 3.4), .06, .06, SHADOW)
b.box((2.55, -14.35, 3.0), (3.05, -14.05, 3.45), OCHRE, chamfer=.05)
for i, (x, y, z, w, l, h) in enumerate(((-6.3, -12.0, 0, 1.6, 2.4, 1.3), (-6.3, -12.0, 1.32, 1.6, 2.4, 1.3), (-4.3, -11.9, 0, 1.6, 2.2, 1.3),
                                        (-6.4, -14.6, 0, 1.4, 1.8, 1.0))):         # impounded cargo, strapped down
    b.box((x - w / 2, y - l / 2, DECK + z), (x + w / 2, y + l / 2, DECK + z + h), (ARMOR, WORN, OLIVE, ARMOR)[i], chamfer=.06)
    for t in (-.3, .3):
        b.box((x - w / 2 - .02, y + t * l - .05, DECK + z), (x + w / 2 + .02, y + t * l + .05, DECK + z + h + .02), OCHRE if t < 0 else STEEL)
PX0, PX1, PY0, PY1 = 2.0, 5.2, YB - 2.9, YB - .1                                   # holding pen for detained crews
GX0, GX1 = 2.95, 4.05                                                              # its gate, framed and locked
for x in split(PX0, PX1, .32):
    if not GX0 - .05 < x < GX1 + .05:
        b.box((x - .025, PY0 - .025, DECK), (x + .025, PY0 + .025, DECK + 2.6), STEEL)
for x in (GX0, GX1):
    b.box((x - .06, PY0 - .09, DECK), (x + .06, PY0 + .09, DECK + 2.3), OCHRE)
b.box((GX0, PY0 - .09, DECK + 2.18), (GX1, PY0 + .09, DECK + 2.3), OCHRE)
for x in split(GX0 + .15, GX1 - .15, .2):
    b.box((x - .02, PY0 - .10, DECK + .08), (x + .02, PY0 - .06, DECK + 2.14), STEEL)
for z in (.10, 1.1, 2.12):
    b.box((GX0 + .07, PY0 - .11, DECK + z - .04), (GX1 - .07, PY0 - .05, DECK + z + .04), WORN)
b.box((GX1 - .28, PY0 - .18, DECK + .98), (GX1 - .07, PY0 - .05, DECK + 1.28), OLIVE, chamfer=.02)
b.box((GX1 - .23, PY0 - .19, DECK + 1.18), (GX1 - .12, PY0 - .17, DECK + 1.23), LAMP)
for x in (PX0, PX1):
    for y in split(PY0, PY1, .32):
        b.box((x - .025, y - .025, DECK), (x + .025, y + .025, DECK + 2.6), STEEL)
for z in (.05, 1.2, 2.6):
    b.box((PX0 - .05, PY0 - .06, DECK + z - .05), (PX1 + .05, PY0 + .06, DECK + z + .05), OLIVE)
    for x in (PX0, PX1):
        b.box((x - .06, PY0, DECK + z - .05), (x + .06, PY1, DECK + z + .05), OLIVE)
b.box((PX0 + .1, YB - .6, DECK), (PX1 - .1, YB - .1, DECK + .45), WORN)
for d in (-1, 1):                              # fuelling reels, tool lockers and a searchlight on each wall
    b.drum((d * 7.55, -19.6, -3.4), (1, 0, 0), .62, .62, .5, OCHRE, sides=18)
    b.drum((d * 7.35, -19.6, -3.4), (1, 0, 0), .3, .3, .5, STEEL, sides=12)
    b.beam((d * 7.4, -19.0, -3.4), (d * 7.4, -19.0, -5.4), .09, .09, SHADOW)
    for k in range(3):
        b.box((d * 7.55, -25.6 + k * 1.05, DECK), (d * 8.15, -24.65 + k * 1.05, DECK + 2.1), OLIVE if k % 2 else WORN, chamfer=.03)
b.done("BayInterior", root)

b = Build()                                    # emitter frame of the bay's force field
FY = Y_BLOCK + .75
for t in (-1, 1):
    b.box((-BAY_X - .1, FY - .35, t * (BAY_Z + .1)), (BAY_X + .1, FY + .35, t * (BAY_Z - (.34 if t > 0 else .0) + (0 if t > 0 else .03))), STEEL)
    b.box((t * (BAY_X + .1), FY - .35, -BAY_Z), (t * (BAY_X - .34), FY + .35, BAY_Z), STEEL)
    b.box((t * (BAY_X - .3), FY - .08, -BAY_Z + .1), (t * (BAY_X - .40), FY + .08, BAY_Z - .4), LAMP)
    for z in (-4.5, -1.5, 1.5, 4.5):
        b.box((t * (BAY_X - .2), FY - .5, z - .35), (t * (BAY_X - .5), FY + .5, z + .35), OLIVE, chamfer=.06)
b.box((-BAY_X + .4, FY - .08, BAY_Z - .3), (BAY_X - .4, FY + .08, BAY_Z - .40), LAMP)
b.box((-BAY_X + .4, FY - .08, -BAY_Z), (BAY_X - .4, FY + .08, -BAY_Z + .04), LAMP)
b.done("BayFieldFrame", root)
FIELD = field_material()
xs, zs = split(-BAY_X + .40, BAY_X - .40, 4), split(-BAY_Z + .04, BAY_Z - .40, 4)
sheet("BayField_01", [[Vector((x, FY, z)) for x in xs] for z in zs], FIELD, root)

doors = []
for side, sx in (("Port", 1), ("Starboard", -1)):
    b = Build()
    b.box((sx * .03, Y_BLOCK - .75, -6.55), (sx * 8.45, Y_BLOCK - .3, 6.55), WORN, chamfer=.06)
    for x in split(.45, 8.05, 1.9):            # same grid language as the gate shutters
        b.box((sx * (x - .2), Y_BLOCK - .84, -6.4), (sx * (x + .2), Y_BLOCK - .7, 6.4), STEEL)
    for z in split(-6.2, 6.2, 2.07):
        b.box((sx * .3, Y_BLOCK - .82, z - .2), (sx * 8.2, Y_BLOCK - .72, z + .2), STEEL)
    for k, z in enumerate(split(-6.2, 6.2, 1.24)[:-1]):
        if k % 2:
            b.box((sx * .04, Y_BLOCK - .87, z), (sx * .3, Y_BLOCK - .7, z + 1.24), OCHRE)
    for x in (1.5, 7):                         # hanger trucks behind the rail lip
        for t in (-1, 1):
            b.drum((sx * x, Y_BLOCK - .52, t * 6.62), (0, 1, 0), .11, .11, .3, STEEL, sides=12)
    doors.append((b.done(f"BayDoor_{side}", root, (sx * 4.24, Y_BLOCK - .52, 0)), sx))

# ================================================================ REACTOR AND PROPELLANT SECTION, SUBLIGHT DRIVE GRID
b = Build()


def cowl(a, c, cut, y):
    r, out = octagon(a, c, cut, y), []
    for k in range(8):
        n = {0: 6, 4: 6, 2: 8, 6: 8}.get(k, 1)
        out += [r[k].lerp(r[(k + 1) % 8], j / n) for j in range(n)]
    return out


b.skin([cowl(27, 21, 3.5, Y_COWL), cowl(27, 21, 3.5, 59), cowl(27, 21, 3.5, 65), cowl(26.6, 20.6, 3.6, 67.4),
        cowl(25.6, 19.6, 3.8, 69.8), cowl(24.4, 18.4, 4.0, 71.6)], cap=(OLIVE, None))
rim, lip, floor = cowl(24.4, 18.4, 4.0, 71.6), cowl(22.8, 16.8, 3.2, 72.2), cowl(22.8, 16.8, 3.2, 70.6)
b.skin([rim, lip], (PALE,), inside=lambda i, k: Vector((0, 60, 0)))
n = len(lip)
for k in range(n):                             # well around the emitters
    j = (k + 1) % n
    q = [lip[k], lip[j], floor[j], floor[k]]
    b.poly(q, Vector((0, 71, 0)) - sum(q, Vector()) / 4, WORN)
b.poly(floor, AFT, WORN)
back = Side(b, AFT * 70.6, unit(0), unit(2), AFT, (-22, 22), (-16, 16))
for i in range(7):
    for j in range(5):
        back.emitter((i - 3) * 6.0, (j - 2) * 6.0, 2.3, 3.0)
for i in range(6):                             # feed lines and service nodes between the emitters
    back.block((i - 2.5) * 6.0 - .16, (i - 2.5) * 6.0 + .16, -14.8, 14.8, 0, .6, STEEL)
for j in range(4):
    z = (j - 1.5) * 6.0
    back.block(-20.8, 20.8, z - .2, z + .2, 0, .8, OLIVE)
    for i in range(6):
        back.block((i - 2.5) * 6 - .55, (i - 2.5) * 6 + .55, z - .55, z + .55, .4, 1.2, STEEL)
for s in (-1, 1):
    for t in (-1, 1):                          # reactor heat rejection, clear of thrusters and ports
        flush_radiator(b, 0, 27, s, 54.4, 64.6, *sorted((t * 5, t * 16.6)), 18)
        b.box((s * 26.9, 63.0, t * 2.2 - .9), (s * 27.12, 64.8, t * 2.2 + .9), OLIVE, chamfer=.08)   # reactor service hatches
        b.box((s * 27.0, 63.7, t * 2.2 - .5), (s * 27.2, 64.1, t * 2.2 + .5), STEEL)
        for k in range(3):                     # propellant filling points
            b.drum((s * (17 + k * 2.4), 64.0, t * 21.02), (0, 0, t), .75, .7, .3, OLIVE, sides=20)
            b.drum((s * (17 + k * 2.4), 64.0, t * 21.15), (0, 0, t), .45, .4, .3, STEEL, sides=16)
b.done("ReactorAndDriveSection", root)
plate = Build()
plate.box((-1.62, -.06, -1.62), (1.62, .06, 1.62), DRIVE)
plate = plate.mesh("DriveGlow")
drive_glow, main_marks = [], []
for j in range(5):
    for i in range(7):
        p = Vector(((i - 3) * 6.0, 71.1, (2 - j) * 6.0))
        drive_glow.append((glow_plate(f"DriveGlow_{j * 7 + i + 1:02d}", plate, root, p, 1), j))
        main_marks.append((p + AFT * 2.5, AFT))

# ================================================================ BEAM WEAPONS AND SHIELD NODES, in strict rows
muzzles, guns = [], []


def add_gun(name, mesh, loc, rot, tips):
    ob = place(name, mesh, root, loc)
    ob.rotation_euler = rot.to_euler()
    guns.append(ob)
    for t, d in tips:
        muzzles.append(empty(f"Muzzle_{len(muzzles) + 1:02d}", ob, t, 1.5))
        muzzles[-1].rotation_euler = FORE.rotation_difference(Vector(d)).to_euler()


b = Build()                                    # "Compliance" lance turret, mounted on the gate lintels
b.box((-3.3, -4.6, -.5), (3.3, 4.6, .7), OLIVE, chamfer=.3)
b.drum((0, 0, .95), (0, 0, 1), 2.9, 2.8, .6, STEEL, sides=32)
prof = lambda x, k: [Vector((x, y, 2.4 + (z - 2.4) * k)) for y, z in ((-3.0, 1.9), (-2.4, 1.2), (2.6, 1.2), (3.2, 2.2), (2.2, 3.7), (-.8, 3.7))]
b.skin([prof(-2.7, .75), prof(-2.1, 1), prof(0, 1), prof(2.1, 1), prof(2.7, .75)], cap=(ARMOR, ARMOR))
for s in (-1, 1):
    b.box((s * 1.2 - .6, -3.6, 1.75), (s * 1.2 + .6, -1.5, 2.95), STEEL, chamfer=.1)
    b.box((s * 1.2 - .36, -8.2, 1.99), (s * 1.2 + .36, -3.5, 2.71), WORN, chamfer=.06)
    for k in range(5):                         # field coils along the square barrels
        b.box((s * 1.2 - .5, -7.7 + k * .85, 1.85), (s * 1.2 + .5, -7.4 + k * .85, 2.85), STEEL if k % 2 else OLIVE, chamfer=.05)
    b.box((s * 1.2 - .2, -8.24, 2.15), (s * 1.2 + .2, -8.1, 2.55), LAMP)
b.box((-.5, 1.2, 3.6), (.5, 2.2, 4.1), GLASS, chamfer=.1)
heavy = b.mesh("ComplianceLance")
b = Build()                                    # light lance on the armored shoulders
b.drum((0, 0, .1), (0, 0, 1), 1.7, 1.5, .5, STEEL, sides=18)
prof = lambda x, k: [Vector((x, y * k, 1.0 + (z - 1.0) * k)) for y, z in ((-1.4, .8), (-1.1, .3), (1.2, .3), (1.4, .9), (.7, 1.8), (-.6, 1.8))]
b.skin([prof(-1.1, .75), prof(-.85, 1), prof(.85, 1), prof(1.1, .75)], cap=(OLIVE, OLIVE))
for s in (-1, 1):
    p = lambda t: Vector((s * .45, -.5 - t, 1.0 + t))          # barrels rest 45 degrees up, level and abeam on the shoulder
    b.beam(p(0), p(2.0), .32, .32, WORN)
    b.beam(p(1.6), p(1.85), .48, .48, STEEL)
    b.beam(p(1.9), p(2.02), .17, .17, LAMP)
light_gun = b.mesh("LightLance")
SIDES = [(sx, sz, ("Upper" if sz > 0 else "Lower") + ("Port" if sx > 0 else "Starboard")) for sz in (1, -1) for sx in (1, -1)]
for sx, sz, n in SIDES:
    add_gun(f"ComplianceLance_{n}", heavy, (sx * 23.5, -63, sz * GZ), I4 if sz > 0 else FLIP, [((s * 1.2, -8.3, 2.35), FORE) for s in (-1, 1)])
b = Build()


def shield_node(m, h):
    """Square shield emitter: armored frame, stepped coil and a lit face."""
    keep, b.m = b.m, m
    b.box((-h, -h, -.3), (h, h, .35), OLIVE, chamfer=.18)
    b.box((-h * .72, -h * .72, .3), (h * .72, h * .72, .5), STEEL, chamfer=.06)
    b.box((-h * .52, -h * .52, .45), (h * .52, h * .52, .56), SHADOW)
    b.box((-h * .34, -h * .34, .5), (h * .34, h * .34, .62), LAMP)
    b.m = keep


for sx, sz, n in SIDES:
    out = Vector((sx, 0, sz)).normalized()
    aim = Vector((sx, 0, -sz)).normalized()
    R = Matrix((aim.cross(-out), -aim, out)).transposed()            # local +z leaves the shoulder at 45 degrees
    spot = lambda y: Vector((sx * 25.25, y, sz * 19.25))
    for k in range(4):                         # lance, node, lance, node, at one pitch down each shoulder
        add_gun(f"LightLance_{n}_{k + 1}", light_gun, spot(-22 + k * 19), R, [((t * .45, -2.6, 3.1), (0, -1, 1)) for t in (-1, 1)])
        shield_node(Matrix.Translation(spot(-12.5 + k * 19)) @ R.to_4x4(), 1.25)
    F = Matrix((unit(0), unit(2), FORE)).transposed()
    shield_node(Matrix.Translation((sx * 35.3, Y_FRONT, sz * 29.0)) @ F.to_4x4(), 1.8)

# ================================================================ MANEUVERING THRUSTERS AND RUNNING LIGHTS
rcs_marks = []
for sx in (-1, 1):
    X = Vector((sx, 0, 0))
    rcs_marks += b.rcs((sx * 27, 60, 0), X, 2.0, (AFT, X))
    for sz in (-1, 1):
        Z = UP * sz
        rcs_marks += b.rcs((sx * GX, -67.6, sz * 22), X, 2.0, (FORE, AFT, X))
        rcs_marks += b.rcs((sx * 17, -59.1, sz * GZ), Z, 1.8, (Z,))
        rcs_marks += b.rcs((sx * 14, 60, sz * 21), Z, 2.0, (AFT, Z))
        color = RED if sx > 0 else GREEN       # red to port, green to starboard, white astern
        for p, e in (((37.4, Y_FRONT, 23.6), (.25, .15, .25)), ((GX, -68, 12), (.15, .25, .25)), ((27, 56, 17.4), (.15, .25, .25))):
            q, e = Vector((sx * p[0], p[1], sz * p[2])), Vector(e)
            b.box(q - e, q + e, color)
        q = Vector((sx * 21.8, 72.0, sz * 15.8))
        b.box(q - Vector((.25, .3, .25)), q + Vector((.25, .3, .25)), CABIN)
b.done("ThrustersAndShieldNodes", root)
nozzle_marks("RCS", rcs_marks, root, 2)
nozzle_marks("Main", main_marks, root, 3)
nozzle_marks("FTL", ftl_marks, root, 3)
nozzle_marks("Launcher", launcher_marks, root, 2)
nozzle_marks("Tractor", tractor_marks, root, 2)

# ================================================================ GAME DATA: ports, docking, collision, triggers
ship_ports.sort(key=lambda p: (p.y, -p.x))
for k, p in enumerate(ship_ports):
    empty(f"Port_{k + 1:02d}", root, p, 3, 90 if p.x > 0 else -90)
hb = lambda name, lo, hi, parent=root: helper_box("Collision_" + name, lo, hi, parent)


def carve(name, lo, hi, rooms):
    """Collision boxes that fill lo to hi but leave the airlock rooms open. rooms: [(lo, hi)]"""
    lo, hi = Vector(map(min, lo, hi)), Vector(map(max, lo, hi))
    if not rooms:
        return hb(name, lo, hi)
    (a, c), rest = rooms[0], rooms[1:]
    a, c = Vector(map(max, a, lo)), Vector(map(min, c, hi))
    n = 0
    for axis in (1, 0, 2):
        for side in (0, 1):
            l, h = lo.copy(), hi.copy()
            (h if side == 0 else l)[axis] = a[axis] if side == 0 else c[axis]
            if h[axis] - l[axis] > .02:
                n += 1
                inside = [r for r in rest if all(r[0][i] < h[i] and r[1][i] > l[i] for i in range(3))]
                carve(f"{name}_{n}", l, h, inside)
        lo[axis], hi[axis] = a[axis], c[axis]


def room_void(c):
    s = math.copysign(1, c.x)
    p, q = Vector((c.x - s * 9.6, c.y - 1.7, -1.2)), Vector((c.x + s, c.y + 1.7, 1.2))
    return Vector(map(min, p, q)), Vector(map(max, p, q))


for s, n in ((1, "Upper"), (-1, "Lower")):
    hb(f"Gate_{n}", (-GX, Y0, s * OZ), (GX, Y_BACK, s * GZ))
    hb(f"GateControl_{n}", (-13.9, -71, s * GZ), (13.9, -55.8, s * (GZ + 7.7)))
    hb(f"Block_{n}", (-27, Y_BLOCK, s * 6.9), (27, YB, s * 21))
    hb(f"Spine_{n}", (-8.6, Y_BLOCK, s * 21), (8.6, 58.8, s * FTL_Z))
    for t, m in ((1, "Port"), (-1, "Starboard")):
        hb(f"TurretTrunk_{n}{m}", (t * TX - 4.6, TY - 4.6, s * GZ), (t * TX + 4.6, TY + 4.6, s * (GZ + 7.2)))
        hb(f"ComplianceLance_{n}{m}", (t * 23.5 - 3.3, -71.3, s * GZ), (t * 23.5 + 3.3, -58.4, s * (GZ + 4.1)))
for s, n in ((1, "Port"), (-1, "Starboard")):
    hb(f"Gate_{n}", (s * OX, Y0, -OZ), (s * GX, Y_BACK, OZ))
    carve(f"BlockSide_{n}", (s * BAY_X, Y_BLOCK, -6.9), (s * 27, YB, 6.9), [room_void(c) for c in airlocks[:2] if c.x * s > 0])
hb("BayFloor", (-BAY_X, Y_BLOCK, -6.9), (BAY_X, YB, -BAY_Z))
hb("BayCeiling", (-BAY_X, Y_BLOCK, 5.7), (BAY_X, YB, 6.9))
hb("BayBack", (-BAY_X, YB - .3, -BAY_Z), (BAY_X, YB, 5.7))
hb("BayControlRoom", (-5.4, YB - 2.65, 1.5), (5.4, YB, 4.8))
hb("BayCrane", (-7.75, -14.9, 4.5), (7.75, -13.5, 5.5))
hb("BayCargo", (-7.1, -15.5, -BAY_Z), (-3.5, YB, -BAY_Z + 2.65))
hb("BayPen", (1.9, YB - 3, -BAY_Z), (5.3, YB, -BAY_Z + 2.65))
carve("Block_Aft", (-27, YB, -21), (27, 65, 21), [room_void(c) for c in airlocks[2:]])
helper_hull("Collision_Stern", octagon(27, 21, 3.5, 65) + octagon(24.4, 18.4, 4, 72.2) + octagon(20.6, 14.6, 1, 73.7), root)
for k, pts in enumerate(arm_hulls):
    helper_hull(f"Collision_Shoulder_{k + 1:02d}", pts, root)
for k, yc in enumerate(RINGS):
    rx, rz = ring_size(yc)
    for s, n in ((1, "A"), (-1, "B")):
        hb(f"Ring_{k + 1}_H{n}", (-rx - 3.2, yc - 1.2, s * (rz - .2)), (rx + 3.2, yc + 1.2, s * (rz + 3.2)))
        hb(f"Ring_{k + 1}_V{n}", (s * (rx - .2), yc - 1.2, -rz), (s * (rx + 3.2), yc + 1.2, rz))
for k, (lo, hi) in enumerate(arm_boxes):
    hb(f"BerthingArm_{k + 1}", lo, hi)
for ob, sx in doors:
    hb(ob.name, (sx * .03, Y_BLOCK - .87, -6.55), (sx * 8.45, Y_BLOCK - .3, 6.55), ob)
for ob, sx, n in leaves:
    c = ob.location
    hb(ob.name, (c.x - LEAF_W / 2, c.y - .6, -Z_LEAF), (c.x + LEAF_W / 2, c.y + .6, Z_LEAF), ob)
for ob in turrets:
    c, s = ob.location, 1 if ob.location.z > 0 else -1
    hb(ob.name, (c.x - 5.3, c.y - 3.2, c.z), (c.x + 5.3, c.y + 3.3, c.z + s * 5.5), ob)

CRAFT_LOW = -3.895                             # sole of the craft's landing gear below its origin
# The craft enters nose first, so the docking frames are turned to put its -Y along the ship's +Y.
DOCK_REST = Vector((0, Y_BLOCK + 9.0, -BAY_Z - CRAFT_LOW + .03))
DOCK_APPROACH = DOCK_REST + Vector((0, -70, 4.2))
DOCK_HOLD = Vector((0, -125, 8))
for n, p in (("Rest", DOCK_REST), ("Approach", DOCK_APPROACH), ("Hold", DOCK_HOLD)):
    empty(f"Dock_01_{n}", root, p, 3, 180)
helper_box("Trigger_01", (-BAY_X + .6, Y_BLOCK, -BAY_Z), (BAY_X - .6, YB - 5.6, 5.6), root)
helper_box("Trigger_Gate", (-OX, Y_FRONT, -OZ), (OX, Y_BACK, OZ), root)
nozzle_marks("Escape", escapes, root, 1.5)
nozzle_marks("Airlock", [(c, Vector((math.copysign(1, c.x), 0, 0))) for c in airlocks], root, 1.5)
for k, p in enumerate(grabs):
    empty(f"Grab_{k + 1:02d}", root, p, .5)
for k, ob in enumerate(airlock_doors):
    c, s = ob.location, math.copysign(1, ob.location.x)
    R, at_ = Matrix.Rotation(s * math.pi / 2, 3, "Z"), airlocks[k]
    for n, lo, hi in (("Suits", (1.1, R0, -RZ), (RX, R1, 1.08)), ("Bench", (-RX, 2.0, -RZ), (-1.27, 3.7, -.70)), ("Controls", (-RX, 3.95, -.35), (-1.45, 5.1, .72)),
                      ("WallA", (.77, R1 - .03, -RZ), (RX, R1 + .15, RZ)), ("WallB", (-RX, R1 - .03, -RZ), (-.77, R1 + .15, RZ))):
        helper_hull(f"Collision_AirlockRoom_{k + 1}_{n}", [at_ + R @ Vector((x, y, z)) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])], root)
    door = airlock_inner[k]
    p = door.location
    hb(door.name, (p.x - .05, p.y - .66, p.z - 1.1), (p.x + .05, p.y + .66, p.z + 1.1), door)
    hb(ob.name, (c.x - .07, c.y - .73, -1.2), (c.x + .07, c.y + .73, 1.2), ob)
    for t in (-1, 1):
        hb(f"AirlockPorch_{k + 1}{'A' if t < 0 else 'B'}", (s * 25.9, c.y + t * .74, -1.75), (s * XA, c.y + t * 1.5, 1.75))
empty("Bridge", root, BRIDGE_AT, 3)     # where standing_order_bridge.glb sits

# ================================================================ COMPANION CRAFT: SECOND NOTICE
# Sled, upright pressure cabin forward, tanks and drive aft. Built with the sled deck at z = 0.
Build.fine = 0.0
craft = empty("SecondNotice", size=2)
CZ = 1.475                                     # height of the bounding-box centre above the sled deck
CO = Vector((0, .1, CZ))
CALM = (ARMOR, ARMOR, ARMOR, PALE)
FINE = dict(gap=.025, depth=.05)
SLED = 4.3


def craft_part(b, name, pivot=None):
    ob = b.done(name, craft, CO if pivot is None else pivot, 2.0)
    ob.location = (0, 0, 0) if pivot is None else Vector(pivot) - CO
    return ob


def plan(a, y0, y1, cut, z, n=5):
    """Cut-corner deck outline seen from above, each long edge split into n plates."""
    r = [Vector((p.x, (y0 + y1) / 2 + p.z, z)) for p in octagon(a, (y1 - y0) / 2, cut, 0)]
    out = []
    for k in range(8):
        m = n if k % 2 == 0 else 1
        out += [r[k].lerp(r[(k + 1) % 8], j / m) for j in range(m)]
    return out


b = Build()
craft_rcs = []
b.skin([plan(3.9, -SLED + .4, 3.5, .7, -1.05), plan(SLED, -SLED, 3.9, .8, -.7), plan(SLED, -SLED, 3.9, .8, -.25),
        plan(4.1, -SLED + .2, 3.7, .75, 0)], CALM, cap=(OLIVE, ARMOR))
b.hull(plan(SLED + .07, -SLED - .07, 3.97, .82, -.6, 1), plan(SLED + .07, -SLED - .07, 3.97, .82, -.36, 1), Vector((0, -.2, -.5)), STEEL)
for sx in (-1, 1):
    X = Vector((sx, 0, 0))
    for y in (-SLED, 3.9):                     # corner thrusters, above and below the sled
        for z, Z in ((0, UP), (-1.05, -UP)):
            craft_rcs += b.rcs((sx * 3.3, y + (.75 if y < 0 else -.75), z), Z, .5, (FORE if y < 0 else AFT, X, Z))
        q = Vector((sx * 4.0, y + (.5 if y < 0 else -.5), -.13))                 # running lights
        b.box(q - Vector((.15, .15, .08)), q + Vector((.15, .15, .08)), RED if sx > 0 else GREEN)
    for k in range(4):                         # hazard ticks on the bow corners
        b.box((sx * (3.4 - k * .36), -SLED - .09, -.58), (sx * (3.22 - k * .36), -SLED, -.38), OCHRE)
    for k in range(12):                        # flush radiators let into the deck
        x = sx * (2.45 + k * .125)
        b.box((x - .035, -2.8, -.02), (x + .035, .5, .12), STEEL)
    for y in (-2.9, .5):
        b.box((sx * 2.33, y, -.02), (sx * 3.97, y + .12, .16), OLIVE)
    for x in (2.33, 3.87):
        b.box((sx * x, -2.78, -.02), (sx * (x + .1), .5, .16), OLIVE)
    b.rail([(sx * 4.02, y, .95) for y in split(-2.6, 1.0, .9)], (0, 0, .97), w=.05)
    b.box((sx * 2.5 - .3, -SLED - .05, -.24), (sx * 2.5 + .3, -SLED + .1, -.1), LAMP)      # approach lights
    for x in (2.55, 3.55):                     # upright propellant tanks
        b.tank((sx * x, 1.75, 1.35), (0, 0, 1), .46, 2.5, PALE if x < 3 else ARMOR, 20)
        b.box((sx * x - .3, 1.45, -.02), (sx * x + .3, 2.05, .22), OLIVE)
    for z in (.8, 1.9):
        b.beam((sx * 1.6, 1.75, z), (sx * 4.0, 1.75, z), .12, .16, STEEL)
        b.beam((sx * 1.6, 1.75, z), (sx * 1.6, 2.6, z), .12, .16, STEEL)
    for y in (-2.9, 2.5):                      # hinge brackets for the landing gear
        for d in (-.46, .46):
            b.box((sx * 2.2 + d - .06, y - .2, -1.60), (sx * 2.2 + d + .06, y + .2, -1.0), STEEL)

side = lambda x, k: [Vector((x, 3.3 + (y - 3.3) * k, .45 + (z - .45) * k)) for y, z in (
    (2.5, -.95), (3.3, -1.15), (4.15, -1.0), (4.15, 1.95), (3.5, 2.15), (2.5, 1.8))]
b.skin([side(x, k) for x, k in ((-2.95, .82), (-2.6, 1), (-1.3, 1), (0, 1), (1.3, 1), (2.6, 1), (2.95, .82))], cap=(ARMOR, ARMOR))
back = Side(b, AFT * 4.15, unit(0), unit(2), AFT, (-2.6, 2.6), (-1, 1.9))
for i in range(5):
    for j in range(3):
        back.emitter((i - 2) * 1.0, .47 + (j - 1) * .94, .42, .5)
for x in split(-2.2, 2.2, .44):                # heat sink over the drive
    b.box((x - .05, 2.75, 1.85), (x + .05, 3.5, 2.4), STEEL)
b.box((-.15, 3.7, 2.05), (.15, 4.0, 2.3), CABIN)   # stern light
craft_part(b, "SecondNotice_Sled")

# cabin: window slot wraps the bow and both forward quarters, hatch aft on the port side
b = Build()
CX, C0, C1, CH = 1.85, -3.5, 1.0, 3.7
W0, W1, WY = 2.05, 2.6, -1.35
HY0, HY1, HZ0, HZ1 = -.75, .35, .62, 2.67
c = .22


def cabin_front(s):
    s.quad(*s.u, W0, W1, -.18, GLASS)
    for v, n in ((W0, UP), (W1, -UP)):
        s.b.poly([s.at(s.u[0], v, 0), s.at(s.u[1], v, 0), s.at(s.u[1], v, -.18), s.at(s.u[0], v, -.18)], n, SHADOW)
    for v in ((s.v[0], W0), (W1, s.v[1])):
        us, vs = split(*s.u, 1.14), split(*v, 1.0)
        for u0, u1 in zip(us, us[1:]):
            for v0, v1 in zip(vs, vs[1:]):
                q = Side(s.b, s.base, s.U, s.V, s.N, s.u, v)
                q.panel(u0, u1, v0, v1, pick(s.at((u0 + u1) / 2, (v0 + v1) / 2), CALM), **FINE)


def cabin_side(s):
    cabin_front(Side(s.b, s.base, s.U, s.V, s.N, (s.u[0], WY), s.v))
    s.b.poly([s.at(WY, W0, 0), s.at(WY, W1, 0), s.at(WY, W1, -.18), s.at(WY, W0, -.18)], FORE, SHADOW)
    us = [WY, HY0, HY1, s.u[1]]
    vs = [s.v[0], HZ0, HZ1, s.v[1]]
    for i in range(3):
        for j in range(3):
            if s.N[0] > 0 and i == 1 and j == 1:
                hole = (HY0, HY1, HZ0, HZ1)    # airlock chamber behind the hatch
                s.ring(hole, hole, 0, -1.25, PALE, reveal=True)
                s.quad(*hole, -1.25, OLIVE)
                s.block(HY0 + .2, HY1 - .2, HZ0 + .12, HZ1 - .25, -1.25, -1.18, STEEL)
                s.block(HY0 + .35, HY1 - .35, HZ1 - .85, HZ1 - .5, -1.18, -1.15, SHADOW, CABIN)
            else:
                q = Side(s.b, s.base, s.U, s.V, s.N, (WY, s.u[1]), s.v)
                q.panel(us[i], us[i + 1], vs[j], vs[j + 1], pick(s.at(us[i], vs[j]), (ARMOR, PALE)), **FINE)


b.box((-CX, C0, -.02), (CX, C1, CH), ARMOR, chamfer=c,
      faces={"-y": cabin_front, "+x": cabin_side, "-x": cabin_side,
             "+z": panels(1.1, 1.1, **FINE), "+y": panels(1.1, 1.0, **FINE)})
for sx in (-1, 1):                             # glazed corner posts carry the slot round the chamfer
    n = Vector((sx, -1, 0)).normalized()
    t = Vector((sx, 1, 0)).normalized()
    p = Vector((sx * (CX - c / 2), C0 + c / 2, (W0 + W1) / 2)) + n * .012
    h, w = (W1 - W0) / 2, c * .66
    b.poly([p - t * w - UP * h, p + t * w - UP * h, p + t * w + UP * h, p - t * w + UP * h], n, GLASS)
for x in (-1.0, 0, 1.0):                       # window bars
    b.box((x - .05, C0 - .03, W0 - .05), (x + .05, C0 + .2, W1 + .05), STEEL)
for sx in (-1, 1):
    b.box((sx * (CX - .2), -2.4, W0 - .05), (sx * (CX + .03), -2.3, W1 + .05), STEEL)
    b.box((sx * .5 - .36, C0 + .1, W0 + .06), (sx * .5 + .36, C0 + .165, W0 + .13), CABIN)   # light from inside
for z, g in ((W0 - .1, .08), (W1 + .1, .30)):  # armored sill, and a deep brow holding the roll-down shutter
    b.box((-CX - g, C0 - g, z - .07), (CX + g, C0 + .02, z + .1), OLIVE, chamfer=.03)
    for sx in (-1, 1):
        b.box((sx * (CX - .02), C0 - g, z - .07), (sx * (CX + g), WY + .05, z + .1), OLIVE, chamfer=.03)
d = CX + .05                                   # hatch surround, grab rail and step
b.box((CX - .02, HY0 - .16, HZ0 - .14), (d, HY0, HZ1 + .14), OCHRE)
b.box((CX - .02, HY1, HZ0 - .14), (d, HY1 + .16, HZ1 + .14), OCHRE)
b.box((CX - .02, HY0, HZ0 - .14), (d, HY1, HZ0), OCHRE)
b.box((CX - .02, HY0, HZ1), (d, HY1, HZ1 + .14), OCHRE)
b.rail([(CX + .16, HY0 - .32, z) for z in (.7, 1.3, 1.85)], (.17, 0, 0), w=.045)
b.box((CX - .02, HY0, .30), (CX + .4, HY1, .38), STEEL)
b.port((0, -.6, CH), (0, 0, 1))                # roof docking collar
b.box((-.8, -3.2, CH - .02), (.8, -2.2, CH + .22), OLIVE, chamfer=.06)
b.box((-.6, -3.24, CH + .04), (.6, -3.18, CH + .17), GLASS)
for sx in (-1, 1):                             # life-support pack on the back of the cabin
    b.tank((sx * 1.1, 1.3, 1.5), (0, 0, 1), .26, 1.7, WORN, 16)
b.box((-1.3, .9, 1.4), (1.3, 1.3, 1.6), STEEL)
b.box((-.55, .95, .4), (.55, 1.35, 2.6), OLIVE, chamfer=.06)
b.box((-.32, 1.42, -.02), (.32, 2.02, .5), OLIVE, chamfer=.05)
b.box((-.17, 1.55, .3), (.17, 1.89, 4.35), STEEL, chamfer=.03)                             # searchlight mast
for z in split(1.0, 4.0, .5):
    b.box((-.3, 1.62, z - .03), (.3, 1.82, z + .03), WORN)
b.beam((0, 1.75, 3.2), (0, .95, 2.5), .12, .12, STEEL)
b.drum((0, 1.72, 4.40), (0, 0, 1), .30, .30, .16, WORN, sides=20)
craft_part(b, "SecondNotice_Cabin")

b = Build()                                    # hatch leaf, hinged on its aft edge
b.box((CX - .06, HY0 + .02, HZ0 + .02), (CX + .06, HY1 - .02, HZ1 - .02), PALE, chamfer=.03)
b.box((CX + .05, HY0 + .16, HZ0 + .2), (CX + .09, HY1 - .16, HZ0 + 1.0), OLIVE)
b.box((CX + .04, HY0 + .3, HZ1 - .62), (CX + .08, HY1 - .3, HZ1 - .28), GLASS)
b.beam((CX + .13, HY0 + .18, 1.75), (CX + .13, HY0 + .55, 1.75), .05, .05, STEEL)
b.beam((CX + .05, HY0 + .2, 1.75), (CX + .13, HY0 + .2, 1.75), .05, .05, STEEL)
for z in (1.0, 2.25):
    b.drum((CX + .13, HY1 - .02, z), (0, 0, 1), .06, .06, .3, STEEL, sides=10)
hatch = craft_part(b, "SecondNotice_Hatch", (CX + .13, HY1 - .02, 1.645))

b = Build()                                    # searchlight head on the mast bearing
b.drum((0, 1.72, 4.54), (0, 0, 1), .26, .24, .12, STEEL, sides=20)
b.drum((0, 1.62, 4.92), (0, -1, 0), .32, .40, .9, OLIVE, sides=24)
b.drum((0, 1.12, 4.92), (0, -1, 0), .45, .45, .16, STEEL, sides=24)
b.drum((0, 1.03, 4.92), (0, -1, 0), .37, .37, .04, LAMP, sides=24)
for k in range(3):
    b.drum((0, 2.12 + k * .09, 4.92), (0, 1, 0), .33, .33, .04, STEEL, sides=20)
b.drum((0, 2.2, 4.92), (0, 1, 0), .2, .2, .26, SHADOW, sides=16)
craft_part(b, "SecondNotice_Searchlight", (0, 1.72, 4.48))

gear = []
for sx, sn in ((1, "Port"), (-1, "Starboard")):
    for y, yn, fold in ((-2.9, "Fore", 1), (2.5, "Aft", -1)):
        b = Build()
        p = Vector((sx * 2.2, y, -1.42))
        b.drum(p, (1, 0, 0), .13, .13, 1.0, WORN, sides=16)
        b.box(p + Vector((-.13, -.13, -.62)), p + Vector((.13, .13, .02)), STEEL, chamfer=.03)
        b.drum(p - UP * .72, (0, 0, 1), .08, .08, .36, PALE, sides=14)
        b.box(p + Vector((-.36, -.30, -1.0)), p + Vector((.36, .30, -.86)), OLIVE, chamfer=.04)
        gear.append((craft_part(b, f"SecondNotice_Gear_{yn}{sn}", p), fold))

plate = Build()
plate.box((-.29, -.015, -.29), (.29, .015, .29), DRIVE)
plate = plate.mesh("SecondNotice_DriveGlow", uv_size=2.0)
craft_glow, craft_main = [], []
for j in range(3):
    for i in range(5):
        p = Vector(((i - 2) * 1.0, 4.21, .47 + (1 - j) * .94)) - CO
        craft_glow.append((glow_plate(f"SecondNotice_DriveGlow_{j * 5 + i + 1:02d}", plate, craft, p, 1), j))
        craft_main.append((p + AFT * .5, AFT))
craft_rcs = [(p - CO, d) for p, d in craft_rcs]
nozzle_marks("RCS", craft_rcs, craft, .5)
nozzle_marks("Main", craft_main, craft, .5)
empty("Port_01", craft, Vector((0, -.6, CH + .5)) - CO, 1).rotation_euler = (-math.pi / 2, 0, math.pi)     # roof docking collar
empty("Gear_Contact", craft, (0, 0, CRAFT_LOW), 1)                  # landing gear contact plane
hb("Craft_Sled", Vector((-4.4, -4.45, -1.65)) - CO, Vector((4.4, 4.2, .55)) - CO, craft)
hb("Craft_Cabin", Vector((-2.2, -3.8, .5)) - CO, Vector((2.2, 1.4, 4.25)) - CO, craft)
hb("Craft_Aft", Vector((-4.05, 1.2, .5)) - CO, Vector((4.05, 4.65, 2.75)) - CO, craft)
hb("Craft_Mast", Vector((-.46, .95, 2.7)) - CO, Vector((.46, 2.35, 5.4)) - CO, craft)

# ================================================================ EFFECT MODELS
os.makedirs(os.path.join(HERE, "effects"), exist_ok=True)


def see_through(name, color, alpha, glow):
    m = material(name, color, 0, .5, glow)
    m.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = alpha
    m.surface_render_method, m.use_backface_culling = "BLENDED", True
    MATS.append(m)
    return len(MATS) - 1


SIG = (.66, .86, .035)
CORE = see_through("Lance core", (.86, .95, .30), 1, 6)
HALO = see_through("Lance halo", SIG, .28, 2.5)
PULL = see_through("Summons field", SIG, .10, 1.2)
PULL_BAND = see_through("Summons band", SIG, .34, 1.6)
frame4 = lambda h, y: [Vector((x * h, y, z * h)) for x, z in ((-1, -1), (1, -1), (1, 1), (-1, 1))]


def effect(name):
    return empty(name, size=1)


beam_fx = effect("ComplianceBeam")             # square-section lance beam, 1 m, stretched by the game
b = Build()
b.hull(frame4(.16, 0), frame4(.16, -1), Vector((0, -.5, 0)), CORE)
b.hull(frame4(.42, 0), frame4(.42, -1), Vector((0, -.5, 0)), HALO, (False, False))
b.done("ComplianceBeam_Mesh", beam_fx, uv_size=1)

torpedo = effect("Writ")                       # square-section guided torpedo, 4.4 m
b = Build()
octo = lambda a, c, y: octagon(a, a, c, y)
b.skin([octo(.18, .07, -2.2), octo(.42, .16, -1.95), octo(.62, .2, -1.35), octo(.62, .2, -.4), octo(.62, .2, .6), octo(.62, .2, 1.4),
        octo(.5, .16, 1.75)], (ARMOR, PALE), cap=(GLASS, OLIVE))
for y, m in ((-1.25, OCHRE), (-.95, OLIVE), (.75, OLIVE), (1.05, STEEL)):
    b.hull(octo(.65, .21, y - .1), octo(.65, .21, y + .1), Vector((0, y, 0)), m)
for t in range(4):
    keep = b.m
    b.m = Matrix.Rotation(t * math.pi / 2, 4, "Y")
    b.box((-.09, -.7, .6), (.09, .5, .70), STEEL, chamfer=.02)               # guidance strips and field vanes
    b.box((-.05, 1.0, .6), (.05, 1.7, .95), WORN, chamfer=.015)
    b.box((-.3, 1.62, .93), (.3, 1.74, .99), OLIVE, chamfer=.01)
    b.nozzle((.3, 1.3, .58), (0, 0, 1), .07, .1, STEEL, 8)
    b.m = keep
s = Side(b, AFT * 1.75, unit(0), unit(2), AFT, (-.5, .5), (-.5, .5))
s.ring((-.4, .4, -.4, .4), (-.36, .36, -.36, .36), 0, .42, STEEL)
s.ring((-.36, .36, -.36, .36), (-.3, .3, -.3, .3), .42, .42, PALE)
s.ring((-.3, .3, -.3, .3), (-.24, .24, -.24, .24), .42, .1, SHADOW, reveal=True)
s.quad(-.24, .24, -.24, .24, .1, LAMP)
s.quad(-.12, .12, -.12, .12, -.0, SHADOW)
b.done("Writ_Mesh", torpedo, uv_size=1)
empty("Exhaust", torpedo, (0, 2.2, 0), .5, 180)

tractor_fx = effect("SummonsField")            # widening square funnel crossed by bands
b = Build()
wide = lambda t: .10 + .16 * t
for k in range(8):
    t0, t1 = k / 8, (k + .8) / 8
    b.hull(frame4(wide(t0), -t0), frame4(wide(t1), -t1), Vector((0, -(t0 + t1) / 2, 0)), PULL, (False, False))
    t2 = (k + 1) / 8
    b.hull(frame4(wide(t1) * 1.03, -t1), frame4(wide(t2) * 1.03, -t2), Vector((0, -(t1 + t2) / 2, 0)), PULL_BAND, (False, False))
b.done("SummonsField_Mesh", tractor_fx, uv_size=1)

# "Cordon" shield: a skin that follows the gate, the narrowing throat and the hull a few metres out
shield = effect("Cordon")
STATIONS = [(-80, 33, 28), (-79.4, 41, 36), (-77.6, 45, 40.5), (-74, 47, 43.5), (-70, 47.4, 45.8), (-66.5, 47.5, 47), (-63, 47.5, 47.5), (-59.5, 47.4, 47),
            (-56, 47, 45), (-52, 45, 40.5), (-47, 41.5, 35.8), (-42, 38, 32), (-37, 35, 29.6), (-31, 33, 28.4), (-22, 32.4, 28), (-4, 32.4, 28),
            (14, 32.4, 28), (32, 32.4, 28), (48, 32.4, 28), (60, 32.2, 27.6), (67, 31.4, 26.6), (72.5, 29, 24.2), (76, 25, 20.4), (78, 18, 14)]


def shell(y, a, z):
    """One loop of the skin, swelling gently over the corner turrets."""
    out = []
    for p in square(a, z, min(a, z) * .34, y, 8, 3, 4):
        swell = 10.5 * math.exp(-((y + 63) / 9) ** 2) * math.exp(-((abs(p.x) - 36) / 13) ** 2) * ease(.55, .95, abs(p.z) / z)
        out.append(p + Vector((0, 0, math.copysign(swell, p.z))))
    return out + out[:1]


rows = [shell(*s) for s in STATIONS]
for r, y in ((rows[0], -81), (rows[-1], 79.5)):                                    # close both ends
    c = Vector((0, y, 0))
    rows.insert(0, [c.copy() for _ in r]) if y < 0 else rows.append([c.copy() for _ in r])
bpy.context.view_layer.update()
hull_tree = tree(visible(root.children_recursive))
for _ in range(12):                                                               # nowhere nearer than 3 m, whatever stands proud of the hull
    for r in rows:
        for p in r:
            q, _n, _i, gap = hull_tree.find_nearest(p)
            if gap < 3.2:
                p += (p - q).normalized() * (3.25 - gap)
hull_points = [o.matrix_world @ v.co for o in visible(root.children_recursive) for v in o.data.vertices]
wide = len(rows[0])
for _ in range(10):                                                               # and no flat of the skin may cut a corner of the hull either
    quads = [(i * wide + j, i * wide + j + 1, (i + 1) * wide + j + 1, (i + 1) * wide + j) for i in range(len(rows) - 1) for j in range(wide - 1)]
    skin_tree, push = BVHTree.FromPolygons([p for r in rows for p in r], quads), {}
    for v in hull_points:
        q, _n, f, gap = skin_tree.find_nearest(v, 3.15)
        if q is not None:
            for i in quads[f]:
                if i not in push or push[i].length < 3.25 - gap:
                    push[i] = (q - v).normalized() * (3.25 - gap)
    if not push:
        break
    for i, d in push.items():
        rows[i // wide][i % wide] += d
    for r in rows:                                                                # the seam stays shut
        r[-1] = r[0].copy()
length = [0.0]
for r0, r1 in zip(rows, rows[1:]):
    length.append(length[-1] + (r1[2] - r0[2]).length)
FLOW = energy_material("Cordon flow", energy_image("shield_flow", .012 + .34 * bands(1024, 1024, 7, 21)), 1.5)
gy = np.linspace(-1, 1, 64)[:, None] * np.ones((1, 256))
EDGE = energy_material("Cordon edge", energy_image("shield_edge", .55 * np.exp(-(np.abs(gy) / .30) ** 1.2) * np.clip((1 - np.abs(gy)) * 4, 0, 1)), 1.6)
skin_ob = sheet("ShieldFlow", rows, FLOW, shield)
uv = skin_ob.data.uv_layers[0].data                                                # even speed along the hull
for lp in skin_ob.data.loops:
    i = lp.vertex_index // len(rows[0])
    uv[lp.index].uv[1] = length[i] / length[-1]
bmesh_ = bmesh.new()
bmesh_.from_mesh(skin_ob.data)
bmesh.ops.dissolve_degenerate(bmesh_, dist=1e-4, edges=bmesh_.edges)
bmesh_.to_mesh(skin_ob.data)
bmesh_.free()
ribbons = []
for i in (4, len(STATIONS) - 3):                                                  # glowing outline round the gate and the stern
    ribbons.append([[p.lerp(q, t) * 1.003 for p, q in zip(rows[i], rows[i + 1])] for t in (0, .5, 1)])
parts = [sheet(f"edge{k}", [list(c) for c in zip(*r)], EDGE, shield) for k, r in enumerate(ribbons)]
LOOP = len(rows[0]) - 1
mid = rows[16]
corners = [max(range(LOOP), key=lambda k: sx * mid[k].x + sz * mid[k].z) for sx in (-1, 1) for sz in (-1, 1)]
for c in corners:                                                         # and along the four corners of the hull
    parts.append(sheet("edge", [[r[(c + j) % LOOP] * 1.003 for j in (-1, 0, 1)] for r in rows[5:-3]], EDGE, shield))
for p in parts:                                                                   # run the soft profile across each ribbon
    for l in p.data.uv_layers[0].data:
        l.uv = (l.uv[1], l.uv[0])
bpy.ops.object.select_all(action="DESELECT")
for p in parts:
    p.select_set(True)
bpy.context.view_layer.objects.active = parts[0]
bpy.ops.object.join()
parts[0].name = parts[0].data.name = "ShieldEdge"
fx = [beam_fx, torpedo, tractor_fx, shield]
for name, ob in zip(("beam", "torpedo", "tractor_beam", "shield"), fx):
    export(f"effects/{name}.glb", ob, 1)
    print("EFFECT", name, "triangles", triangles(ob.children_recursive))

# ================================================================ MECHANISM CLIPS AND EXPORT
one_shot(hatch, "Hatch_Open", "rotation_euler", 2, math.radians(112), 40)
for ob, fold in gear:                          # stowed under the sled at frame 1, down and locked at the end
    key(ob, "rotation_euler", 0, [(t, math.radians(90) * fold * (1 - ease(1, 45, t))) for t in [*range(1, 45, 2), 45]])
    bake(ob, "Gear_Deploy")
for ob, j in craft_glow:
    light_up(ob, "Drive_Ignite", 4 + j * 10, 20 + j * 10, 45)
export("second_notice.glb", craft, 45)

for ob in turrets:                             # every turret swings to the same bearing at the same time
    key(ob, "rotation_euler", 2, [(t, math.radians(42) * math.sin(2 * math.pi * (t - 1) / FRAMES))
                                  for t in range(1, FRAMES + 2, 4)])
    bake(ob, "SearchlightSweep")
TRAVEL = OX + .6 - .03                         # leading leaves stop 6 cm apart
for ob, sx, n in leaves:                       # telescoping: each leaf is picked up by the one ahead
    home = ob.location.x
    key(ob, "location", 0, [(t, home - sx * max(0, TRAVEL * ease(1, 121, t) - n * LEAF_STEP)) for t in range(1, 122, 2)])
    bake(ob, "GateShutters_Close")
for ob, sx in doors:                           # slides outboard along the rails
    one_shot(ob, "BayDoor_Open", "location", 0, sx * 8.35, 61)
for k, ob in enumerate(airlock_doors):         # crew airlocks open one by one, sliding aft on their rails
    one_shot(ob, f"Airlock_{k + 1:02d}_Open", "location", 1, 1.55, 45)
for k, ob in enumerate(airlock_inner):
    one_shot(ob, f"Airlock_{k + 1:02d}_Inner_Open", "location", 2, 2.12, 45)
for ob, k in field_glow:                       # one station at a time, bow to stern, never out of order
    light_up(ob, "FTL_Charge", 4 + k * 8, 14 + k * 8, 121)
for ob, j in drive_glow:
    light_up(ob, "Drive_Ignite", 4 + j * 10, 20 + j * 10, 61)
export("standing_order.glb", root, FRAMES + 1)

# ================================================================ CHECKS
ship_all, craft_all = root.children_recursive, craft.children_recursive
ship_mesh, craft_mesh = [o for o in visible(ship_all) if not o.name.startswith("BayField_")], visible(craft_all)
check_control("ship", rcs_marks + main_marks, 40)
check_control("ship thrusters only", rcs_marks, 40)
check_control("craft", craft_rcs + craft_main, 4)
leaf_obs, door_obs = [o for o, *_ in leaves], [o for o, _ in doors]


span = lambda obs, i, f: f((o.matrix_world @ v.co)[i] for o in obs for v in o.data.vertices)


def dock_at(p):
    craft.location, craft.rotation_euler = p, (0, 0, math.pi)
    remember([craft])
    bpy.context.view_layer.update()


if CHECKS:
    play(1)
    fixed = tree([o for o in ship_mesh if o not in leaf_obs + door_obs + turrets + airlock_doors + airlock_inner])
    everything = tree(ship_mesh)
    sight = [(m.name, m.matrix_world.translation.copy(), m.matrix_world.to_3x3() @ FORE) for m in muzzles]
    sight += [(f"Launcher {k}", p, d) for k, (p, d) in enumerate(launcher_marks)] + [(f"Tractor {k}", p, d) for k, (p, d) in enumerate(tractor_marks)]
    sight += [(f"Thruster {k}", p, d) for k, (p, d) in enumerate(rcs_marks + main_marks)]
    for n, p, d in sight:                          # everything that fires must look into open space
        for off in (Vector(), Vector((.6, 0, .6)), Vector((-.6, 0, -.6))) if "Launcher" in n else (Vector(),):
            hit = everything.ray_cast(p + off + d * .3, d, 400)
            if hit[0]:
                print("PATH BLOCKED", n, [round(v, 1) for v in p], [round(v, 2) for v in d], "at", round(hit[3], 1))
    report("shield", tree(shield.children_recursive), ("ship", everything))
    near = tree([bpy.data.objects["ShieldFlow"]])
    gaps = sorted(near.find_nearest(o.matrix_world @ v.co)[3] for o in ship_mesh for v in o.data.vertices)
    print("SHIELD closest %.2f m" % gaps[0])


    play(61, "BayDoor_Open")
    for k, ob in enumerate(airlock_doors):
        for f in (1, 15, 30, 45):
            play(f, f"Airlock_{k + 1:02d}_Open")
            report(f"airlock {k + 1} f{f}", tree([ob]), ("hull", fixed))
    for k, ob in enumerate(airlock_inner):
        for f in (1, 15, 30, 45):
            play(f, f"Airlock_{k + 1:02d}_Inner_Open")
            report(f"inner airlock door {k + 1} f{f}", tree([ob]), ("hull", fixed), ("outer doors", tree(airlock_doors)))
    play(61, "BayDoor_Open")
    door, shut = tree(door_obs), tree(leaf_obs)
    report("open bay doors", door, ("hull", fixed))
    solids = tree([o for o in ship_all if o.name.startswith("Collision_")])
    path = [DOCK_HOLD.lerp(DOCK_APPROACH, k / 4) for k in range(4)] + [DOCK_APPROACH.lerp(DOCK_REST, k / 24) for k in range(25)]
    for k, p in enumerate(path):
        dock_at(p)
        report(f"docking step {k}", tree(craft_mesh), ("hull", fixed), ("doors", door), ("shutters", shut), ("collision meshes", solids))
    print("BAY CLEARANCE side %.2f  above %.2f  behind doors %.2f  control room %.2f" % (
        BAY_X - .6 - span(craft_mesh, 0, max), 5.75 - span(craft_mesh, 2, max), span(craft_mesh, 1, min) - Y_BLOCK, YB - 2.6 - span(craft_mesh, 1, max)))
    for f in range(1, 122, 24):
        play(f, "GateShutters_Close")
        for ob in leaf_obs:
            report(f"GateShutters f{f} {ob.name}", tree([ob]), ("hull", fixed))
    for f in range(1, FRAMES + 2, 24):
        play(f, "SearchlightSweep")
        for ob in turrets:
            report(f"Sweep f{f} {ob.name}", tree([ob]), ("hull", fixed))
    for f in (8, 16, 24, 32, 40):
        play(f, "Hatch_Open")
        report(f"craft hatch f{f}", tree([hatch]), ("body", tree([o for o in craft_mesh if o.name.endswith(("Sled", "Cabin"))])))
    print("CHECKS DONE")
for o in sorted(ship_mesh, key=lambda o: -triangles([o]))[:22]:
    print("  ", triangles([o]), o.name)
print("BUILD ship triangles:", triangles(ship_mesh), "craft triangles:", triangles(craft_mesh),
      "helpers:", triangles([o for o in ship_all if o.type == "MESH" and is_helper(o)]))
for n, obs in (("ship", ship_mesh), ("craft", craft_mesh)):
    print(n, "size", [round(span(obs, i, max) - span(obs, i, min), 2) for i in range(3)])

# ================================================================ RENDERS
space_scene()
glows = [light("Throat glow", "POINT", 15000, SODIUM, loc=(0, -44, 8), shadow_soft_size=5),
         light("Gate glow", "POINT", 15000, SODIUM, loc=(0, -66, 0), shadow_soft_size=6),
         light("Bay glow", "POINT", 6500, SODIUM, loc=(0, -27, 5), shadow_soft_size=1.5),
         light("Bay glow aft", "POINT", 5500, SODIUM, loc=(0, -17, 3.8), shadow_soft_size=1.5),
         light("Bay deck", "POINT", 1500, (1, .72, .42), loc=(0, -12.8, 0), shadow_soft_size=1)]


def hide(objects, on=True):
    for ob in objects:
        ob.hide_render = on


fx_mesh = [o for e in fx for o in e.children_recursive if o.type == "MESH"]
hide(craft_mesh + fx_mesh)
for o in fx_mesh:
    o.hide_set(True)
dock_at(DOCK_REST)
play(1, "SearchlightSweep")
HERO = (.66, -1.0, .42)
fit(HERO, ship_mesh, 42)
relight()
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "standing_order.blend"))
POWER = ("FTL_Charge", "Drive_Ignite")
want = lambda name: ONLY is None or name in ONLY
for name, direction, roll, lens, f, clips in (
        ("1_hero", HERO, None, 42, 121, POWER),
        ("2_top", (0, 0, 1), (0, 0, math.pi / 2), 60, 121, POWER),
        ("3_side", (1, 0, 0), None, 60, 121, POWER),
        ("4_rear", (.85, 1.0, .40), None, 45, 121, POWER),
        ("5_below", (.55, -1.0, -.50), None, 42, 72, ("GateShutters_Close", "FTL_Charge"))):
    if want(name):
        play(f, *clips)
        fit(direction, ship_mesh, lens, roll)
        render(name)

if want("21_combat"):
    play(121, *POWER)
    for o in fx_mesh:
        o.hide_set(False)
    hide(fx_mesh, False)
    hide(tractor_fx.children_recursive)
    m = bpy.data.objects["Muzzle_01"].matrix_world
    beam_fx.location, beam_fx.scale = m.translation, (2.2, 260, 2.2)
    p, _ = launcher_marks[1]
    torpedo.location = p + FORE * 26
    fit((.95, -1.0, .30), ship_mesh, 34, room=1.22)
    render("21_combat")
    hide(fx_mesh)
if want("7_launch"):
    hide(craft_mesh, False)
    dock_at(DOCK_REST.lerp(DOCK_APPROACH, .33))
    play(61, "BayDoor_Open", "Drive_Ignite")
    look((19, -66, 13), (0, -37, 1.5), 24)
    render("7_launch")
if want("6_craft"):
    hide(craft_mesh, False)
    hide(ship_mesh + glows)
    craft.location, craft.rotation_euler = (0, 0, 0), (0, 0, 0)
    remember([craft])
    play(26, "Hatch_Open")
    fit((.85, -1.0, .38), craft_mesh, 50)
    render("6_craft")
print("ALL DONE")
