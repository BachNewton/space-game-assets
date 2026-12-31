"""Builds the Good Errand, the shuttle of the Common Resolve: six seats, 11.7 m, short-range faster-than-light.

Run through the queue:  python ..\\tools\\run_blender.py build_shuttle.py [draft] [views=6_craft,7_launch] [norender]

A rounded pressure hull sits inside one field ring, which carries the coils, the engines and the rear landing feet.
Units are metres, bow along -Y (+Z in glTF), origin where the ship's Dock_01_Rest and Dock_02_Rest expect it.
Writes good_errand.blend, good_errand.glb and renders 6 and 7.
"""
import math
import os
import random
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import delaunay_2d_cdt

HERE = os.path.dirname(os.path.abspath(__file__))
OFFICERS = os.path.join(HERE, "crew")
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
DRAFT = "draft" in ARGS
ONLY = next((a[6:].split(",") for a in ARGS if a.startswith("views=")), None)
random.seed(5)
X, Y, Z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))


# ================================================================ shared kit: materials (same values as build_ship.py)
def material(name, color, metallic=0.0, rough=0.5, glow=0.0, alpha=1.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Metallic"].default_value = metallic
    b.inputs["Roughness"].default_value = rough
    if glow:
        b.inputs["Emission Color"].default_value = (*color, 1)
        b.inputs["Emission Strength"].default_value = glow
    if alpha < 1:
        b.inputs["Alpha"].default_value = alpha
        m.surface_render_method = "BLENDED"
    return m


bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.fps = 30
MATS = [material("Armor pearl", (.45, .48, .52), .3, .46), material("Armor pale", (.56, .58, .60), .3, .48),
        material("Armor shade", (.33, .37, .42), .35, .44), material("Deep blue", (.022, .070, .17), .35, .32),
        material("Dark machinery", (.028, .032, .040), .6, .45), material("Bronze fittings", (.46, .27, .13), .95, .30),
        material("Window glass", (.02, .04, .06), .1, .06, alpha=.22), material("Cabin light", (1.0, .72, .42), glow=2.2),
        material("Heat panels", (.10, .030, .018), .3, .6), material("Field light", (.015, .085, 1.0), glow=2.4),
        material("Engine light", (1.0, .30, .05), glow=2.6)]
PEARL, PALE, SHADE, BLUE, DARK, BRONZE, GLASS, LIT, HEAT, FIELD, ENGINE = range(11)


def extra(*args, **kw):
    MATS.append(material(*args, **kw))
    return len(MATS) - 1


root = None


def new_root(name):
    global root
    root = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(root)
    return root


# ================================================================ shared kit: mesh helpers
def finish(bm, name, parent=None, loc=(0, 0, 0), sharp=35, recalc=True, rot=None):
    flat = [f for f in bm.faces if f.calc_area() < 1e-9]
    if flat:
        bmesh.ops.delete(bm, geom=flat, context="FACES")
    if recalc:
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    for m in MATS:
        mesh.materials.append(m)
    for p in mesh.polygons:
        p.use_smooth = True
    mesh.set_sharp_from_angle(angle=math.radians(sharp))
    ob = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(ob)
    ob.parent, ob.location = parent or root, loc
    if rot:
        ob.rotation_euler = rot
    return ob


def instance(src, name, loc=(0, 0, 0), rot=(0, 0, 0), parent=None):
    """Another object on the same mesh."""
    ob = bpy.data.objects.new(name, src.data)
    ob.location, ob.rotation_euler, ob.parent = loc, rot, parent or root
    bpy.context.collection.objects.link(ob)
    return ob


def pivot(name, loc=(0, 0, 0), parent=None, rot=(0, 0, 0)):
    ob = bpy.data.objects.new(name, None)
    ob.location, ob.rotation_euler, ob.parent = loc, rot, parent or root
    ob.empty_display_size = .3
    bpy.context.collection.objects.link(ob)
    return ob


def empty(name, loc, forward=(0, -1, 0), parent=None):
    """The empty's -Y axis points along `forward`."""
    ob = pivot(name, loc, parent)
    ob.rotation_euler = Vector(forward).to_track_quat("-Y", "Z").to_euler()
    return ob


def paint(geo, mat):
    for f in {f for v in geo["verts"] for f in v.link_faces}:
        f.material_index = mat


def box(bm, m, size, mat, bevel=0.0):
    if not isinstance(m, Matrix):
        m = Matrix.Translation(m)
    geo = bmesh.ops.create_cube(bm, size=1, matrix=m @ Matrix.Diagonal((*size, 1)))
    paint(geo, mat)
    if bevel:
        edges = list({e for v in geo["verts"] for e in v.link_edges})
        out = bmesh.ops.bevel(bm, geom=edges, offset=min(bevel, min(size) * .48), segments=2 if max(size) > 2 else 1, profile=.6, affect="EDGES")
        for f in out["faces"]:
            f.material_index = mat


def tube(bm, a, b, r0, r1, mat, seg=20, cap=True):
    a, b = Vector(a), Vector(b)
    m = (b - a).to_track_quat("Z", "Y").to_matrix().to_4x4()
    m.translation = (a + b) / 2
    paint(bmesh.ops.create_cone(bm, cap_ends=cap, segments=seg, radius1=r0, radius2=r1, depth=(b - a).length, matrix=m), mat)


def ball(bm, m, size, mat, seg=16):
    if not isinstance(m, Matrix):
        m = Matrix.Translation(m)
    paint(bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=max(seg // 2, 4), radius=1, matrix=m @ Matrix.Diagonal((*size, 1))), mat)


def loft(bm, loops, mat, closed=True, cap=True, ring=False):
    """Skin a list of equal-length point loops. `mat` is an index or a function of (row, column)."""
    vs = [[bm.verts.new(p) for p in loop] for loop in loops]
    n, pairs = len(vs[0]), list(zip(vs, vs[1:])) + ([(vs[-1], vs[0])] if ring else [])
    for i, (a, b) in enumerate(pairs):
        for k in range(n if closed else n - 1):
            f = bm.faces.new((a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]))
            f.material_index = mat(i, k) if callable(mat) else mat
    if cap and not ring:
        for i, end in ((0, vs[0]), (len(vs) - 2, vs[-1])):
            bm.faces.new(end).material_index = mat(i, 0) if callable(mat) else mat


def sweep(bm, path, r, mat, seg=8, cap=True):
    """Round pipe along a list of points."""
    path = [Vector(p) for p in path]
    loops, up = [], None
    for i, p in enumerate(path):
        t = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized()
        up = (up - t * up.dot(t)).normalized() if up else t.orthogonal().normalized()
        w = t.cross(up)
        q = r(i / (len(path) - 1)) if callable(r) else r
        loops.append([p + up * (q * math.cos(2 * math.pi * k / seg)) + w * (q * math.sin(2 * math.pi * k / seg)) for k in range(seg)])
    loft(bm, loops, mat, cap=cap)


def revolve(bm, profile, mats, m=Matrix(), seg=40, closed=True, arc=(0, 2 * math.pi)):
    """profile: (radius, height along Z of m)."""
    full = abs(arc[1] - arc[0] - 2 * math.pi) < 1e-6
    count = seg if full else seg + 1
    rings = []
    for s in range(count):
        a = arc[0] + (arc[1] - arc[0]) * s / seg
        rings.append([bm.verts.new(m @ Vector((r * math.cos(a), r * math.sin(a), z))) for r, z in profile])
    n = len(profile)
    for s in range(seg):
        for k in range(n if closed else n - 1):
            q = [rings[s][k], rings[s][(k + 1) % n], rings[(s + 1) % count][(k + 1) % n], rings[(s + 1) % count][k]]
            f = bm.faces.new(q)
            f.material_index = mats if isinstance(mats, int) else mats[k]
    if not full and closed:
        for r in (rings[0], rings[-1]):
            bm.faces.new(r).material_index = mats if isinstance(mats, int) else mats[0]


def smooth(points, per=6, closed=False):
    """Catmull-Rom through points of any dimension."""
    pts = [np.array(p, float) for p in points]
    n, out = len(pts), []
    at = (lambda i: pts[i % n]) if closed else (lambda i: pts[min(max(i, 0), n - 1)])
    for i in range(n if closed else n - 1):
        a, b, c, d = (at(i + k) for k in (-1, 0, 1, 2))
        for j in range(per):
            u = j / per
            out.append(.5 * (2 * b + (c - a) * u + (2 * a - 5 * b + 4 * c - d) * u * u + (3 * b - a - 3 * c + d) * u ** 3))
    return out + ([] if closed else [pts[-1]])


def curve(keys, y):
    """Smooth interpolation that never overshoots its keys."""
    if y <= keys[0][0]:
        return keys[0][1]
    if y >= keys[-1][0]:
        return keys[-1][1]
    d = [(b[1] - a[1]) / (b[0] - a[0]) for a, b in zip(keys, keys[1:])]
    m = [d[0]] + [0 if p * q <= 0 else 2 * p * q / (p + q) for p, q in zip(d, d[1:])] + [d[-1]]
    i = next(k for k in range(len(d)) if y <= keys[k + 1][0])
    h = keys[i + 1][0] - keys[i][0]
    t = (y - keys[i][0]) / h
    return ((1 + 2 * t) * (1 - t) ** 2 * keys[i][1] + t * (1 - t) ** 2 * h * m[i]
            + t * t * (3 - 2 * t) * keys[i + 1][1] + t * t * (t - 1) * h * m[i + 1])


def ease(a, b, x):
    x = min(max((x - a) / (b - a), 0), 1)
    return x * x * (3 - 2 * x)


def inside(poly, pts):
    """Which 2D points lie in the polygon."""
    poly, pts = np.asarray(poly), np.asarray(pts)
    hit = np.zeros(len(pts), bool)
    for (x0, y0), (x1, y1) in zip(poly, np.roll(poly, -1, 0)):
        cross = (y0 > pts[:, 1]) != (y1 > pts[:, 1])
        with np.errstate(divide="ignore", invalid="ignore"):
            hit ^= cross & (pts[:, 0] < (x1 - x0) * (pts[:, 1] - y0) / (y1 - y0) + x0)
    return hit


def even(outline, n):
    """The same closed outline with n points spaced evenly along it."""
    p = np.array(outline + outline[:1], float)
    d = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(p / np.ptp(p, 0), axis=0).T))])
    t = np.linspace(0, d[-1], n, endpoint=False)
    return [tuple(q) for q in np.stack([np.interp(t, d, p[:, 0]), np.interp(t, d, p[:, 1])], 1)]


class Skin:
    """A curved surface fn(u, v) cut cleanly along any drawn outline: windows, doors, seams, painted bands.

    v is in turns when closed. `scale` is the rough length of one unit of v, so triangles come out even.
    Areas are (name, outline in (u, v), material); later ones win. Holes are areas whose material is None.
    """

    def __init__(self, fn, us, vs, scale, base, closed=True, thick=.12, sign=0):
        self.fn, self.us, self.vs, self.scale, self.base, self.closed, self.thick = fn, us, vs, scale, base, closed, thick
        self.areas, self.lines, self.sign = [], [], 1
        pts = [fn(u, v) for u in us[1:-1:3] for v in vs[:-1:3]]
        mid = sum(pts, Vector()) / len(pts)
        if sign:
            self.sign = sign
        elif closed:
            self.sign = 1 if sum((self.normal(u, v)).dot(fn(u, v) - Vector((mid.x, fn(u, v).y, mid.z))) for u in us[1:-1:3] for v in vs[:-1:3]) > 0 else -1

    def normal(self, u, v):
        e, g = 1e-3 * (self.us[-1] - self.us[0]), 1e-3 * (self.vs[-1] - self.vs[0])
        hi, lo = min(u + e, self.us[-1]), max(u - e, self.us[0])
        n = (self.fn(hi, v) - self.fn(lo, v)).cross(self.fn(u, v + g) - self.fn(u, v - g))
        if n.length < 1e-12:
            return self.normal(u + (3 * e if u < (self.us[0] + self.us[-1]) / 2 else -3 * e), v)
        return n.normalized() * self.sign

    def frame(self, u, v, lift=0.0):
        """Z out of the surface, Y along increasing u."""
        n, e = self.normal(u, v), 1e-3 * (self.us[-1] - self.us[0])
        t = (self.fn(min(u + e, self.us[-1]), v) - self.fn(max(u - e, self.us[0]), v))
        t = (t - n * t.dot(n)).normalized()
        return Matrix.Translation(self.fn(u, v) + n * lift) @ Matrix((t.cross(n), t, n)).transposed().to_4x4()

    def shape(self, u, v, w, h, power=4, n=28, skew=0.0):
        """Rounded outline, w metres along u and h metres along v, centred on (u, v)."""
        e = .01
        du = (self.fn(u + e, v) - self.fn(u - e, v)).length / (2 * e)
        dv = (self.fn(u, v + e * .1) - self.fn(u, v - e * .1)).length / (.2 * e)
        out = []
        for k in range(200):
            a = 2 * math.pi * k / 200
            c, s = math.cos(a), math.sin(a)
            p, q = (math.copysign(abs(t) ** (2 / power), t) for t in (c, s))
            out.append((u + (p * w / 2 + skew * q * h / 2) / du, v + q * h / 2 / dv))
        return even(out, n)

    def area(self, name, outline, mat):
        self.areas.append((name, [tuple(p) for p in outline], mat))

    def band(self, name, u0, u1, mat):
        a, b = self.vs[0], self.vs[-1]
        n = 24
        self.area(name, [(u0, a + (b - a) * k / n) for k in range(n + 1)] + [(u1, b - (b - a) * k / n) for k in range(n + 1)], mat)

    def stripe(self, name, path0, path1, mat):
        self.area(name, list(path0) + list(reversed(path1)), mat)

    def seam(self, path, width=.05, depth=.035, mat=None, loop=False):
        """A recessed panel line along (u, v) points."""
        path = [tuple(p) for p in path]
        left, right, l2, r2 = [], [], [], []
        n = len(path)
        for i, (u, v) in enumerate(path):
            a, b = (path[(i - 1) % n], path[(i + 1) % n]) if loop else (path[max(i - 1, 0)], path[min(i + 1, n - 1)])
            e = 1e-3
            du = (self.fn(min(u + e, self.us[-1]), v) - self.fn(max(u - e, self.us[0]), v)).length / (2 * e) or 1
            dv = (self.fn(u, v + e) - self.fn(u, v - e)).length / (2 * e) or 1
            t = Vector(((b[0] - a[0]) * du, (b[1] - a[1]) * dv)).normalized()
            for lst, k in ((left, 1), (right, -1), (l2, .45), (r2, -.45)):
                lst.append((u - t.y * k * width / 2 / du, v + t.x * k * width / 2 / dv))
        self.lines.append((left, right, l2, r2, loop, [self.fn(*p) for p in path], width, depth, DARK if mat is None else mat))

    def ring(self, u, width=.05, depth=.035, mat=None, v0=None, v1=None):
        a, b = self.vs[0] if v0 is None else v0, self.vs[-1] if v1 is None else v1
        n = max(4, round(48 * (b - a) / (self.vs[-1] - self.vs[0])))
        self.seam([(u, a + (b - a) * k / n) for k in range(n + 1)], width, depth, mat)

    def solve(self):
        s = self.scale
        coords, edges = [], []

        def chain(pts, loop):
            start = len(coords)
            coords.extend((u, v * s) for u, v in pts)
            edges.extend((start + i, start + i + 1) for i in range(len(pts) - 1))
            if loop:
                edges.append((start + len(pts) - 1, start))

        lo, hi = self.vs[0], self.vs[-1]
        clampv = lambda pts: [(min(max(u, self.us[0]), self.us[-1]), min(max(v, lo), hi)) for u, v in pts]
        for _, outline, _ in self.areas:
            chain(clampv(outline), True)
        for l, r, l2, r2, loop, *_ in self.lines:
            for p in (l, r, l2, r2):
                chain(clampv(p), loop)
        seg = np.array([[coords[a], coords[b]] for a, b in edges]) if edges else np.zeros((0, 2, 2))
        cell = min(np.diff(self.us).min(), np.diff(self.vs).min() * s)
        grid = np.array([(u, v * s) for u in self.us for v in self.vs])
        near = np.full(len(grid), 1e9)
        for a, b in seg:
            ab = b - a
            t = np.clip(((grid - a) @ ab) / max(ab @ ab, 1e-12), 0, 1)
            near = np.minimum(near, np.hypot(*(grid - a - t[:, None] * ab).T))
        rim = np.isclose(grid[:, 0], self.us[0]) | np.isclose(grid[:, 0], self.us[-1]) | np.isclose(grid[:, 1], lo * s) | np.isclose(grid[:, 1], hi * s)
        for p, d, keep in zip(grid, near, rim):
            if d > cell * .42 or (keep and d > 1e-5):
                coords.append(tuple(p))
        for u in (self.us[0], self.us[-1]):      # outer frame keeps the rectangle whole
            coords.extend(((u, lo * s), (u, hi * s)))
        res = delaunay_2d_cdt([Vector(c) for c in coords], edges, [], 0, 1e-6, False)
        self.p2 = np.array([(p.x, p.y / s) for p in res[0]])
        self.tri = [f for f in res[2] if len(f) == 3]
        c = np.array([self.p2[list(f)].mean(0) for f in self.tri])
        names, mats = np.full(len(c), "", object), np.full(len(c), -9, object)
        for name, outline, mat in self.areas:
            hit = inside(clampv(outline), c)
            names[hit], mats[hit] = name, -1 if mat is None else mat
        for l, r, l2, r2, loop, _, _, _, mat in self.lines:
            if loop:
                hit = inside(l, c) ^ inside(r, c)
            else:
                hit = inside(l + r[::-1], c)
            hit &= mats != -1
            mats[hit] = mat
        self.names, self.mats, self.cent = names, mats, c
        co = np.array([self.fn(*p) for p in self.p2])
        sink = np.zeros(len(co))
        for *_, path, width, depth, _ in [(None, *ln[5:]) for ln in self.lines]:
            path = np.array(path)
            for a, b in zip(path, path[1:]):
                ab = b - a
                t = np.clip(((co - a) @ ab) / max(ab @ ab, 1e-12), 0, 1)
                d = np.linalg.norm(co - a - t[:, None] * ab, axis=1)
                sink[d < width * .36] = depth
        self.co, self.sink = co, sink
        self.nrm = np.array([self.normal(*p) for p in self.p2])
        return self

    def emit(self, bm, pick=None, offset=0.0, mat=None, skip=(), grooves=True, where=None):
        """Add faces to bm. pick: only these areas; otherwise everything except holes. offset < 0 moves inward."""
        made = {}

        def vert(i):
            p = self.co[i] + self.nrm[i] * (offset - (self.sink[i] if grooves else 0))
            key = tuple(np.round(p, 4))
            if key not in made:
                made[key] = bm.verts.new(p)
            return made[key]

        for f, name, m, c in zip(self.tri, self.names, self.mats, self.cent):
            if (name not in pick) if pick is not None else (m == -1 or name in skip):
                continue
            if where and not where(*c):
                continue
            q = [vert(i) for i in f]
            if len(set(q)) < 3:
                continue
            use = mat if mat is not None else self.base(*c) if m in (-9, -1) and callable(self.base) else self.base if m in (-9, -1) else m
            try:
                bm.faces.new(q).material_index = use(*c) if callable(use) else use
            except ValueError:
                pass

    def jamb(self, bm, name, mat, a=0.0, b=None):
        """Walls of a hole, from offset a to offset b."""
        b = -self.thick if b is None else b
        for n, outline, _ in self.areas:
            if n == name:
                at = lambda o: [self.fn(*p) + self.normal(*p) * o for p in outline]
                loft(bm, [at(a), at(b)], mat, cap=False)

    def trim(self, bm, name, mat, w=.05, h=.03, seg=6):
        """A rounded frame around an outline."""
        for n, outline, _ in self.areas:
            if n == name:
                pts = [(self.fn(*p), self.normal(*p)) for p in outline]
                loops = []
                for i, (p, nn) in enumerate(pts):
                    t = (pts[(i + 1) % len(pts)][0] - pts[i - 1][0]).normalized()
                    o = t.cross(nn)
                    loops.append([p + o * (w * math.cos(2 * math.pi * k / seg)) + nn * (h * math.sin(2 * math.pi * k / seg)) for k in range(seg)])
                loft(bm, loops, mat, ring=True)


# ================================================================ shared kit: collision, clips, export
def solid(name, center, size, parent=None, rot=None):
    b = bmesh.new()
    m = Matrix.Translation(center) @ (rot.to_matrix().to_4x4() if rot else Matrix())
    box(b, m, size, DARK)
    return hidden(finish(b, name, parent))


def convex(name, points, parent=None):
    b = bmesh.new()
    for q in points:
        b.verts.new(q)
    out = bmesh.ops.convex_hull(b, input=b.verts[:])
    bmesh.ops.delete(b, geom=list({g for g in out["geom_interior"] + out["geom_unused"] if isinstance(g, bmesh.types.BMVert)}), context="VERTS")
    return hidden(finish(b, name, parent))


def hidden(ob):
    ob.display_type, ob.hide_render = "WIRE", True
    return ob


def unwrap(ob, size=2.0):
    """Box-projected UVs at a constant scale, written straight to the mesh."""
    me = ob.data
    nl, drawn = len(me.loops), None
    if me.uv_layers:
        drawn = np.empty(nl * 2)
        me.uv_layers[0].data.foreach_get("uv", drawn)
        drawn = drawn.reshape(-1, 2)
    uv = me.uv_layers[0] if me.uv_layers else me.uv_layers.new(name="UVMap")
    co, idx, nrm = np.empty(len(me.vertices) * 3), np.empty(nl, int), np.empty(len(me.polygons) * 3)
    me.vertices.foreach_get("co", co)
    me.loops.foreach_get("vertex_index", idx)
    me.polygons.foreach_get("normal", nrm)
    tot = np.empty(len(me.polygons), int)
    me.polygons.foreach_get("loop_total", tot)
    axis = np.repeat(np.abs(nrm.reshape(-1, 3)).argmax(1), tot)
    p = co.reshape(-1, 3)[idx] / size
    pick = np.array([[1, 2], [0, 2], [0, 1]])[axis]
    out = np.take_along_axis(p, pick, 1)
    if drawn is not None:                        # displays keep the picture they were given
        mi = np.empty(len(me.polygons), int)
        me.polygons.foreach_get("material_index", mi)
        show = np.repeat(np.array([bool(m) and m.name.startswith("Display") for m in me.materials])[mi], tot)
        out[show] = drawn[show]
    uv.data.foreach_set("uv", out.ravel())


def tidy(top, size=2.0):
    """UVs on everything and no unused material slots."""
    done = set()
    for ob in [o for o in top.children_recursive if o.type == "MESH" and o.data.name not in done]:
        me = ob.data
        done.add(me.name)
        unwrap(ob, size)
        used = np.empty(len(me.polygons), int)
        me.polygons.foreach_get("material_index", used)
        keep = np.unique(used)
        remap = np.zeros(max(len(me.materials), 1), int)
        remap[keep] = np.arange(len(keep))
        mats = [me.materials[k] for k in keep]
        me.materials.clear()
        for m in mats:
            me.materials.append(m)
        me.polygons.foreach_set("material_index", remap[used])


CLIPS = {}


def clip(name, ob, prop, keys, linear=False):
    """keys: [(frame, value)]. The object is left in its first pose; pose() can set any clip to its end."""
    if ob.animation_data is None:
        ob.animation_data_create()
    act = bpy.data.actions.new(f"{name}_{ob.name}_{prop}")
    ob.animation_data.action = act
    for f, v in keys:
        setattr(ob, prop, v)
        ob.keyframe_insert(prop, frame=f)
    slot = ob.animation_data.action_slot
    for fc in act.fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR" if linear else "BEZIER"
    track = ob.animation_data.nla_tracks.new()
    track.name = name
    st = track.strips.new(name, 1, act)
    if st.action_slot is None:
        st.action_slot = slot
    track.mute = True
    ob.animation_data.action = None
    setattr(ob, prop, keys[0][1])
    CLIPS.setdefault(name, []).append((ob, prop, keys))


def pose(name, t=1.0):
    """Set a mechanism to its start (0), end (1) or in between, for checks and pictures."""
    for ob, prop, keys in CLIPS[name]:
        f = keys[0][0] + (keys[-1][0] - keys[0][0]) * t
        for (f0, a), (f1, b) in zip(keys, keys[1:]):
            if f0 <= f <= f1:
                k = (f - f0) / (f1 - f0)
                setattr(ob, prop, tuple(p + (q - p) * k for p, q in zip(a, b)))
    bpy.context.view_layer.update()


def triangles(top):
    return sum(len(p.vertices) - 2 for d in {o.data for o in top.children_recursive if o.type == "MESH" and not o.name.startswith(("Collision", "Trigger"))} for p in d.polygons)


def export(top, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    for name in CLIPS:
        for ob, prop, keys in CLIPS[name]:
            setattr(ob, prop, keys[0][1])
            for tr in ob.animation_data.nla_tracks:
                tr.mute = False
    bpy.ops.object.select_all(action="DESELECT")
    for ob in (top, *top.children_recursive):
        ob.hide_set(False)
        ob.select_set(True)
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_apply=True,
                              export_animations=bool(CLIPS), export_animation_mode="NLA_TRACKS")
    for name in CLIPS:
        for ob, prop, keys in CLIPS[name]:
            for tr in ob.animation_data.nla_tracks:
                tr.mute = True
    print("EXPORTED", os.path.basename(path), "triangles, each mesh once:", triangles(top),
          "in scene:", sum(len(p.vertices) - 2 for o in top.children_recursive if o.type == "MESH" and not o.name.startswith(("Collision", "Trigger")) for p in o.data.polygons),
          "clips:", sorted(CLIPS))


# ================================================================ shared kit: console pictures, drawn as shapes only
class Pictures:
    """Sixteen 256 px console pictures on one 1024 px sheet."""
    ICE, SKY, DEEP, GOLD, WARN = (.75, .9, 1), (.16, .5, 1), (.03, .13, .42), (1, .62, .22), (1, .25, .12)

    def __init__(self):
        n = 256
        self.y, self.x = np.meshgrid(np.linspace(1, -1, n), np.linspace(-1, 1, n), indexing="ij")
        self.sheet = np.zeros((1024, 1024, 3))
        self.rng = np.random.default_rng(3)
        for k in range(16):
            self.a = np.zeros((n, n, 3)) + (.004, .010, .026)
            getattr(self, f"p{k}")()
            r, c = divmod(k, 4)
            fade = np.clip((1 - np.maximum(abs(self.x), abs(self.y))) * 30, 0, 1)[..., None]
            self.sheet[r * 256:(r + 1) * 256, c * 256:(c + 1) * 256] = self.a * fade

    def mark(self, d, color, w=.012, power=1.0):
        k = np.clip(1.5 - np.abs(d) / w, 0, 1)[..., None] * power
        self.a = self.a * (1 - k) + np.array(color) * k

    def fill(self, d, color, power=.5):
        k = np.clip(-d / .01, 0, 1)[..., None] * power
        self.a = self.a * (1 - k) + np.array(color) * k

    def ring(self, x, y, r, color, w=.012, a0=0, a1=360, power=1.0):
        d = np.hypot(self.x - x, self.y - y) - r
        ang = np.degrees(np.arctan2(self.y - y, self.x - x)) % 360
        self.mark(np.where((ang - a0) % 360 <= a1 - a0, d, 9), color, w, power)

    def dot(self, x, y, r, color, power=1.0):
        self.fill(np.hypot(self.x - x, self.y - y) - r, color, power)

    def line(self, pts, color, w=.012, power=1.0):
        for (ax, ay), (bx, by) in zip(pts, pts[1:]):
            dx, dy = bx - ax, by - ay
            t = np.clip(((self.x - ax) * dx + (self.y - ay) * dy) / max(dx * dx + dy * dy, 1e-9), 0, 1)
            self.mark(np.hypot(self.x - ax - t * dx, self.y - ay - t * dy), color, w, power)

    def rect(self, x, y, w, h, color, power=.6, edge=None):
        d = np.maximum(abs(self.x - x) - w / 2, abs(self.y - y) - h / 2)
        self.fill(d, color, power)
        if edge:
            self.mark(d, edge, .010)

    def poly(self, pts, color, power=.4, edge=None):
        hit = inside(np.array(pts), np.stack([self.x.ravel(), self.y.ravel()], 1)).reshape(self.x.shape)
        self.fill(np.where(hit, -1, 1), color, power)
        if edge:
            self.line(list(pts) + [pts[0]], edge, .010)

    def grid(self, step=.25, power=.25):
        for k in np.arange(-1, 1.01, step):
            self.mark(self.x - k, self.DEEP, .007, power * 2)
            self.mark(self.y - k, self.DEEP, .007, power * 2)

    def ship(self, x, y, s, color, edge):
        top = [(.075, 1), (.19, .75), (.29, .5), (.375, .2), (.42, -.1), (.42, -.25), (.40, -.6), (.33, -1), (.19, -1), (.16, -.75), (.12, -.3), (.05, -.08), (0, -.03)]
        self.poly([(x + s * a, y + s * b) for a, b in top] + [(x - s * a, y + s * b) for a, b in reversed(top)], color, .55, edge)
        self.line([(x, y - .12 * s), (x, y - .95 * s)], self.ICE, .03)

    def p0(self):                                # star chart with a course
        for x, y, r in self.rng.uniform(-1, 1, (90, 3)):
            self.dot(x, y, .008 + .014 * abs(r) ** 3, self.ICE, .9)
        for r in (.3, .6, .9):
            self.ring(-.1, -.1, r, self.SKY, .008, power=.5)
        self.line([(-.1 + .8 * t, -.1 + .75 * t ** 2 - .25 * math.sin(3 * t)) for t in np.linspace(0, 1, 20)], self.GOLD, .016)
        self.dot(-.1, -.1, .05, self.ICE)
        self.ring(.7, .615, .07, self.GOLD)

    def p1(self):                                # plan of the ship
        self.grid(.25)
        self.ship(0, 0, .86, self.SKY, self.ICE)
        for s in (-1, 1):
            for y in (.5, .1, -.4):
                self.line([(s * .45, y), (s * .72, y)], self.SKY, .008)
                self.rect(s * .82, y, .17, .09, self.SKY if y > -.3 else self.GOLD, .8)

    def p2(self):                                # layered traces
        self.grid()
        xs = np.linspace(-.95, .95, 60)
        for k, c in enumerate((self.DEEP, self.SKY, self.ICE)):
            self.line([(x, .5 - .45 * k + .16 * math.sin(6 * x + k * 2) * math.cos(17 * x + k)) for x in xs], c, .014)

    def p3(self):                                # bars
        for k in range(12):
            h = .35 + 1.1 * abs(math.sin(k * 1.7 + .6)) * .9
            self.rect(-.88 + k * .16, -.85 + h / 2, .10, h, self.SKY if k % 5 else self.GOLD, .85)
        self.line([(-.95, -.88), (.95, -.88)], self.ICE, .01)

    def p4(self):                                # tactical plot
        for r in (.25, .5, .75, .95):
            self.ring(0, 0, r, self.SKY, .008, power=.7)
        for a in range(0, 180, 30):
            c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
            self.line([(-c * .95, -s * .95), (c * .95, s * .95)], self.DEEP, .008)
        sweep = (np.degrees(np.arctan2(self.y, self.x)) - 40) % 360
        self.a += (np.clip(1 - sweep / 70, 0, 1) * (np.hypot(self.x, self.y) < .95))[..., None] * np.array(self.SKY) * .35
        for x, y, c in ((.4, .55, self.GOLD), (-.55, .2, self.ICE), (.15, -.6, self.ICE), (.62, -.2, self.GOLD)):
            self.dot(x, y, .035, c)
            self.ring(x, y, .075, c, .009)
        self.ship(0, 0, .13, self.ICE, self.ICE)

    def p5(self):                                # drive core: nine cells and flow lines
        for k in range(9):
            y = .8 - k * .2
            self.rect(0, y, .5, .13, self.SKY, .35 + .06 * k, self.ICE)
            for s in (-1, 1):
                self.line([(s * .27, y), (s * (.5 + .04 * k), y), (s * (.5 + .04 * k), -.93)], self.GOLD if k > 6 else self.SKY, .008)

    def p6(self):                                # signal rings and a carrier
        for k in range(6):
            self.ring(-.85, 0, .2 + k * .22, self.SKY, .012, 315, 405, 1 - k * .13)
        self.dot(-.85, 0, .06, self.ICE)
        self.line([(x, .62 * math.exp(-((x - .35) * 3) ** 2) * math.sin(x * 40)) for x in np.linspace(-.2, .95, 90)], self.GOLD, .013)

    def p7(self):                                # a world with latitude lines
        r = np.hypot(self.x, self.y) / .82
        z = np.sqrt(np.clip(1 - r ** 2, 0, 1))
        self.a += (np.where(r < 1, .15 + .5 * np.clip(.6 * z - .5 * self.x + .4 * self.y, 0, 1), 0))[..., None] * np.array((.08, .35, .9))
        for lat in np.arange(-60, 61, 30):
            t = math.radians(lat)
            self.line([(.82 * math.cos(t) * math.sin(q), .82 * (math.sin(t) * .95 - .3 * math.cos(t) * math.cos(q))) for q in np.linspace(-1.5, 1.5, 24)], self.SKY, .007, .8)
        self.ring(0, 0, .82, self.ICE)
        self.ring(0, 0, .94, self.GOLD, .008, 20, 140)

    def p8(self):                                # spectrum
        v = .5 + .5 * np.sin(self.x * 9) * np.sin(self.x * 23 + 1)
        c = np.stack([.1 + .9 * np.clip(self.x, 0, 1), .25 + .4 * v, np.clip(.9 - self.x, .1, 1)], -1)
        self.a = np.where((abs(self.y - .45) < .4)[..., None], c * (.25 + .75 * v[..., None]), self.a)
        self.line([(x, -.85 + .7 * abs(math.sin(x * 9) * math.sin(x * 23 + 1))) for x in np.linspace(-.95, .95, 90)], self.ICE, .012)

    def p9(self):                                # attitude
        self.fill(self.y - .25 * self.x, self.DEEP, .9)
        self.line([(-1, -.25), (1, .25)], self.ICE, .012)
        for k in (-2, -1, 1, 2):
            self.line([(-.22 - .06 * k, -.055 + k * .25), (.22 - .06 * k, .055 + k * .25)], self.SKY, .010)
        self.ring(0, 0, .8, self.SKY, .012)
        self.line([(-.35, 0), (-.12, 0), (0, -.1), (.12, 0), (.35, 0)], self.GOLD, .022)

    def p10(self):                               # orbits
        for a, b in ((.25, .1), (.45, .2), (.7, .32), (.93, .44)):
            self.line([(a * math.cos(t), b * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 50)], self.SKY, .008)
            self.dot(a * math.cos(a * 9), b * math.sin(a * 9), .045, self.ICE)
        self.dot(0, 0, .09, self.GOLD)

    def p11(self):                               # status tiles
        for i in range(7):
            for j in range(7):
                c = (self.SKY, self.SKY, self.DEEP, self.ICE, self.SKY, self.DEEP, self.GOLD)[(i * 3 + j * 5) % 7]
                self.rect(-.84 + i * .28, -.84 + j * .28, .21, .21, c, .75)

    def p12(self):                               # trend with a safe band
        self.rect(0, .1, 1.9, .7, self.DEEP, .6)
        xs = np.linspace(-.95, .95, 40)
        self.line([(x, .1 + .25 * math.sin(4 * x) + .08 * math.sin(19 * x)) for x in xs], self.ICE, .018)
        self.line([(x, -.62 + .15 * math.cos(5 * x)) for x in xs], self.GOLD, .014)

    def p13(self):                               # docking guide
        for r in (.2, .5, .85):
            self.ring(0, 0, r, self.SKY, .012)
        for a in (0, 90, 180, 270):
            c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
            self.line([(c * .28, s * .28), (c * .95, s * .95)], self.ICE, .012)
        self.ring(.09, -.06, .2, self.GOLD, .018)

    def p14(self):                               # touch controls
        for i in range(4):
            for j in range(6):
                self.rect(-.72 + i * .48, -.8 + j * .32, .38, .22, (self.SKY, self.DEEP, self.SKY, self.GOLD)[(i + j * 2) % 4], .6, self.SKY)

    def p15(self):                               # sliders and dials
        for i in range(5):
            x = -.8 + i * .4
            self.line([(x, -.1), (x, .9)], self.DEEP, .03)
            self.rect(x, .1 + .6 * abs(math.sin(i * 2.1)), .2, .08, self.ICE, .95)
        for i in range(3):
            self.ring(-.6 + i * .6, -.6, .22, self.SKY, .03, 320, 320 + 170 + 40 * i)
            self.ring(-.6 + i * .6, -.6, .14, self.GOLD, .012)


DISPLAY = None


def displays(glow=1.5):
    """One material for every screen."""
    global DISPLAY
    a = Pictures().sheet[::-1]
    px = np.ones((1024, 1024, 4), np.float32)
    px[..., :3] = np.clip(a, 0, 1) ** (1 / 2.2)
    img = bpy.data.images.new("console_pictures", 1024, 1024)
    img.pixels.foreach_set(px.ravel())
    img.file_format = "PNG"
    img.pack()
    DISPLAY = extra("Displays", (0, 0, 0), 0, .25, glow=glow)
    nt = MATS[DISPLAY].node_tree
    tex, b = nt.nodes.new("ShaderNodeTexImage"), nt.nodes["Principled BSDF"]
    tex.image = img
    nt.links.new(tex.outputs["Color"], b.inputs["Base Color"])
    nt.links.new(tex.outputs["Color"], b.inputs["Emission Color"])


def picture_uv(k, u, v, crop=(0, 0, 1, 1)):
    r, c = divmod(k, 4)
    u, v = crop[0] + (crop[2] - crop[0]) * u, crop[1] + (crop[3] - crop[1]) * v
    return (c + .01 + .98 * u) / 4, 1 - (r + 1 - .01 - .98 * v) / 4


def screen(bm, m, w, h, k, crop=(0, 0, 1, 1), bend=0.0, seg=1):
    """A picture on the XY plane of m, facing its +Z. bend curves it towards the viewer at the sides (radius)."""
    uv = bm.loops.layers.uv.verify()
    cols = []
    for i in range(seg + 1):
        t = i / seg
        if bend:
            a = (t - .5) * w / bend
            x, z = bend * math.sin(a), bend * (1 - math.cos(a))
        else:
            x, z = (t - .5) * w, 0
        cols.append((t, bm.verts.new(m @ Vector((x, -h / 2, z))), bm.verts.new(m @ Vector((x, h / 2, z)))))
    for (t0, a, b), (t1, c, d) in zip(cols, cols[1:]):
        f = bm.faces.new((a, c, d, b))
        f.material_index = DISPLAY
        for loop, (u, v) in zip(f.loops, ((t0, 0), (t1, 0), (t1, 1), (t0, 1))):
            loop[uv].uv = picture_uv(k, u, v, crop)


# ================================================================ shared kit: pictures
def light(kind, loc, energy, color=(1, 1, 1), target=None, size=1.0, angle=2, spot=60):
    d = bpy.data.lights.new("Light", kind)
    d.energy, d.color = energy, color
    if kind == "SUN":
        d.angle = math.radians(angle)
    elif kind == "AREA":
        d.size = size
    else:
        d.shadow_soft_size = size
    if kind == "SPOT":
        d.spot_size = math.radians(spot)
    o = bpy.data.objects.new("Light", d)
    o.location = loc
    if target is not None:
        o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.collection.objects.link(o)
    return o


def space(power=1.0, stars=130):
    world = bpy.data.worlds.new("Space")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    coord, vor, ramp = (nt.nodes.new(k) for k in ("ShaderNodeTexCoord", "ShaderNodeTexVoronoi", "ShaderNodeValToRGB"))
    vor.inputs["Scale"].default_value = stars
    ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[0].color = .03, (.9, .95, 1, 1)
    ramp.color_ramp.elements[1].position, ramp.color_ramp.elements[1].color = .07, (.010, .014, .026, 1)
    nt.links.new(coord.outputs["Generated"], vor.inputs["Vector"])
    nt.links.new(vor.outputs["Distance"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], nt.nodes["Background"].inputs["Color"])
    suns = []
    for toward, energy, color, angle in (((-.75, .4, -.62), 2.7, (1, .94, .86), 2), ((.75, -.6, -.25), 1.6, (.5, .72, 1), 4),
                                         ((-.1, .3, 1), .7, (.45, .62, .95), 30), ((.4, .9, -.25), .5, (.75, .85, 1), 30)):
        suns.append(light("SUN", (0, 0, 0), energy * power, color, target=toward, angle=angle))
    return suns


def studio():
    world = bpy.data.worlds.new("Studio")
    scene.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (.06, .075, .10, 1)


cam = None


def camera(samples=48, bloom=.4):
    global cam
    scene.use_nodes = True
    ct = scene.node_tree
    layers = next((n for n in ct.nodes if n.type == "R_LAYERS"), None) or ct.nodes.new("CompositorNodeRLayers")
    comp = next((n for n in ct.nodes if n.type == "COMPOSITE"), None) or ct.nodes.new("CompositorNodeComposite")
    glare = ct.nodes.new("CompositorNodeGlare")
    glare.glare_type = "BLOOM"
    for key, val in (("Threshold", 1.2), ("Strength", bloom), ("Size", .45)):
        if key in glare.inputs:
            glare.inputs[key].default_value = val
    ct.links.new(layers.outputs["Image"], glare.inputs["Image"])
    ct.links.new(glare.outputs["Image"], comp.inputs["Image"])
    cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
    cam.data.clip_end, cam.data.clip_start = 5000, .05
    bpy.context.collection.objects.link(cam)
    scene.camera = cam
    scene.render.engine = "BLENDER_EEVEE_NEXT"
    scene.eevee.taa_render_samples = 16 if DRAFT else samples
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.render.resolution_x, scene.render.resolution_y = (800, 450) if DRAFT else (1600, 900)


def wanted(name):
    """views=a,b picks pictures by the start of their name; a trailing = asks for that one alone."""
    return "norender" not in ARGS and (ONLY is None or any(name == v[:-1] if v.endswith("=") else name.startswith(v) for v in ONLY))


def wanted_group(start):
    """Is any picture asked for whose name begins like this?"""
    return "norender" not in ARGS and (ONLY is None or any(v.rstrip("=").startswith(start) or start.startswith(v) for v in ONLY))


def shot(name, loc, target, lens=50, folder="renders"):
    if not wanted(name):
        return
    cam.location, cam.data.lens = loc, lens
    cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = os.path.join(HERE, folder, name + ".png")
    bpy.ops.render.render(write_still=True)


def bring(path, name, matrix=Matrix(), end=()):
    """Import a .glb under a holder for pictures and checks. Mechanisms named in `end` are shown finished."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    holder = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(holder)
    holder.matrix_world = matrix
    for o in new:
        if o.parent is None:
            o.parent = holder
        if o.name.startswith(("Icosphere", "Collision", "Trigger")):
            o.hide_render = True
            o.display_type = "WIRE"
        ad = o.animation_data
        if ad:
            final = {}
            for tr in ad.nla_tracks:
                if any(tr.name.startswith(e) for e in end):
                    for st in tr.strips:
                        bag = st.action.layers[0].strips[0].channelbag(st.action_slot)
                        for fc in bag.fcurves if bag else ():
                            final[(fc.data_path, fc.array_index)] = fc.keyframe_points[-1].co[1]
                tr.mute = True
            ad.action = None
            for (path_, i), val in final.items():
                if not path_.startswith("pose"):
                    getattr(o, path_)[i] = val
    bpy.context.view_layer.update()
    return holder, new


def officer(color, loc, turn=0.0, turns=None, drop=0.0, rank=3):
    """A bridge officer, posed. turns: bone -> [(world axis, degrees)]."""
    holder, new = bring(os.path.join(OFFICERS, f"officer_{color}.glb"), "Officer", Matrix.Translation(loc) @ Matrix.Rotation(math.radians(turn), 4, "Z"))
    rig = next(o for o in new if o.type == "ARMATURE")
    turns = STAND if turns is None else turns
    for pb in rig.pose.bones:
        pb.rotation_mode = "QUATERNION"
        rest = pb.bone.matrix_local.to_quaternion()
        q = Quaternion()
        for axis, deg in turns.get(pb.name, ()):
            q = Quaternion(axis, math.radians(deg)) @ q
        pb.rotation_quaternion = rest.inverted() @ q @ rest
        pb.location = (0, 0, 0)
        pb.scale = (1, 1, 1)
    rig.location.z += drop * rig.data.bones["hips"].head_local.z / .96       # sitting height follows the person's own height
    for o in new:
        if o.type == "MESH" and o.data.shape_keys:                            # a resting face with a slight smile
            o.data.shape_keys.animation_data_clear()
            for key in o.data.shape_keys.key_blocks[1:]:
                key.value = .35 if key.name == "smile" else 0
        if o.name.startswith("RankBar_") and int(o.name[8]) > rank:
            o.hide_render = True
    bpy.context.view_layer.update()
    return holder, rig, new


STAND = {"upper_arm_L": [(Y, 29)], "upper_arm_R": [(Y, -29)], "forearm_L": [(X, -12)], "forearm_R": [(X, -12)],
         "fingers_L": [(Y, 14)], "fingers_R": [(Y, -14)]}


def world_points(objs, step=1):
    out = []
    for o in objs:
        if o.type == "MESH":
            co = np.empty(len(o.data.vertices) * 3)
            o.data.vertices.foreach_get("co", co)
            co = co.reshape(-1, 3)[::step]
            m = np.array(o.matrix_world)
            out.append(co @ m[:3, :3].T + m[:3, 3])
    return np.concatenate(out) if out else np.zeros((0, 3))


def world_tree(objs):
    verts, faces = [], []
    for o in objs:
        if o.type == "MESH":
            n = len(verts)
            verts.extend(o.matrix_world @ v.co for v in o.data.vertices)
            faces.extend([n + i for i in p.vertices] for p in o.data.polygons)
    return BVHTree.FromPolygons(verts, faces)


def control_report(top, prefix=("RCS_", "Main_"), arm=80.0, share=.2):
    """Can the thrusters push and turn the craft every way? Same test as build_ship.py."""
    bpy.context.view_layer.update()
    cols = []
    for ob in top.children_recursive:
        if ob.name.startswith(prefix):
            push = ob.matrix_world.to_quaternion() @ Vector((0, 1, 0))
            cols.append([*push, *(ob.matrix_world.translation.cross(push) / arm)])
    A = np.array(cols).T
    bad = []
    for axis, label in enumerate(("move X", "move Y", "move Z", "pitch", "roll", "yaw")):
        for sign in (1, -1):
            goal = np.zeros(6)
            goal[axis] = sign * share
            x, step = np.zeros(A.shape[1]), 1 / np.linalg.norm(A, 2) ** 2
            for _ in range(15000):
                x = np.maximum(x - step * A.T @ (A @ x - goal), 0)
            if np.linalg.norm(A @ x - goal) / share > .02:
                bad.append(label + ("+" if sign > 0 else "-"))
    print("CONTROL", len(cols), "nozzles:", "all 12 motions OK" if not bad else f"FAILS {bad}")


# ================================================================ hull shape
GROUND = -2.26                                   # top of the ship's landing clamps, measured from the docking point
FLOOR, Y0, Y1 = -.95, -6.4, 5.0


def grow(d, length, p=2.3, q=1.9):
    return (1 - (1 - min(max(d / length, 0), 1)) ** p) ** (1 / q)


def y_of(u):                                     # u is distance along the hull, bunched so the nose closes smoothly
    return Y0 + u - .55 * (1 - math.exp(-u / .55))


U1 = Y1 - Y0 + .55


def u_of(y):
    lo, hi = 0, U1
    for _ in range(40):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if y_of(mid) < y else (lo, mid)
    return lo


def section(y):
    d = max(y - Y0, 0)
    aft = ease(.8, 5.6, y)
    w = 2.25 * grow(d, 4.6) * (1 - .32 * aft)
    top = -.75 + 2.30 * grow(d, 5.4) - .20 * aft
    low = -.75 - .75 * grow(d, 3.0) + .20 * aft
    wide = -.75 + .50 * grow(d, 4.6) + .2 * aft
    return w, top, low, wide


def body(u, v):
    y = y_of(u)
    w, top, low, wide = section(y)
    c, s = math.cos(2 * math.pi * v), math.sin(2 * math.pi * v)
    n = 2.5
    rho = (abs(c) ** n + abs(s) ** n) ** (-1 / n)
    return Vector((w * c * rho, y, wide + ((top - wide) if s > 0 else (wide - low)) * s * rho))


def v_at(y, z, port=True):
    """v where the hull reaches height z on one side."""
    u, lo, hi = u_of(y), -.24, .24
    for _ in range(40):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if body(u, mid).z < z else (lo, mid)
    return lo if port else .5 - lo


new_root("GoodErrand")
displays()
RUBBER = extra("Seat cloth", (.030, .055, .10), 0, .8)
RED, GREEN, WHITE = extra("Port light", (1, .02, .02), glow=3), extra("Starboard light", (.02, 1, .10), glow=3), extra("Stern light", (1, 1, 1), glow=2)

us = [U1 * (.55 * t + .45 * t ** 1.6) for t in np.linspace(0, 1, 25)]
vs = list(np.linspace(-.25, .75, 37))


def base(u, v):
    z = body(u, v).z
    return SHADE if math.sin(2 * math.pi * v) < -.62 else PEARL if y_of(u) < 2.2 else PALE


hull = Skin(body, us, vs, 11.5, base, thick=.12)


def petal(v0, v1, y0, y1, n=28, power=5):
    """A pane of the windshield: edges run with the nose, corners rounded."""
    out = []
    for k in range(200):
        a = 2 * math.pi * k / 200
        p, q = (math.copysign(abs(t) ** (2 / power), t) for t in (math.cos(a), math.sin(a)))
        v = v0 + (v1 - v0) * (q + 1) / 2
        t = (q + 1) / 2
        a0, a1 = (f[0] + (f[1] - f[0]) * t for f in (y0, y1))
        out.append((u_of(a0 + (a1 - a0) * (p + 1) / 2), v))
    return even(out, n)


# deep blue line around the widest part of the hull, sweeping up at the tail, with a bronze edge
def stripe(port, lo, hi, y0=-6.36, y1=Y1):
    side = lambda f: [(u_of(y), v_at(y, f(y), port)) for y in np.linspace(y0, y1, 24)]
    return side(lo), side(hi)


mid_line = lambda y: section(y)[3] - .02
wid = lambda y: .02 + .06 * ease(-6.4, -5, y) + .16 * ease(-6.0, 4.5, y)
for port, tag in ((True, "P"), (False, "S")):
    hull.stripe("Line" + tag, *stripe(port, lambda y: mid_line(y) - wid(y), lambda y: mid_line(y) + wid(y)), BLUE)
    hull.stripe("Trim" + tag, *stripe(port, lambda y: mid_line(y) + wid(y) + .02, lambda y: mid_line(y) + wid(y) + .055), BRONZE)
hull.area("Visor", petal(.030, .470, (-6.27, -6.27), (-3.98, -3.98), 48, 3.4), DARK)
hull.area("PaneP", petal(.112, .243, (-6.18, -6.21), (-4.42, -4.72)), None)
hull.area("PaneS", petal(.257, .388, (-6.21, -6.18), (-4.72, -4.42)), None)
hull.area("SideP", petal(.052, .100, (-5.72, -6.06), (-4.18, -4.36), 24), None)
hull.area("SideS", petal(.400, .448, (-6.06, -5.72), (-4.36, -4.18), 24), None)
PANES = ["PaneP", "PaneS", "SideP", "SideS"]
HATCH_Y, HATCH_W, HATCH_H = -1.2, 1.12, 2.08
hv = v_at(HATCH_Y, FLOOR + HATCH_H / 2)
lo_v, hi_v = v_at(HATCH_Y, FLOOR), v_at(HATCH_Y, FLOOR + HATCH_H)
hatch_outline = even([(u_of(HATCH_Y) + p * HATCH_W / 2, (lo_v + hi_v) / 2 + q * (hi_v - lo_v) / 2)
                 for a in (2 * math.pi * k / 200 for k in range(200)) for p, q in [[math.copysign(abs(t) ** (2 / 9), t) for t in (math.cos(a), math.sin(a))]]], 36)
hull.area("Hatch", hatch_outline, None)
WINDOWS = []
for y, port in ((-1.2, True), (-.1, True), (1.0, True), (-1.9, False), (-.1, False), (1.0, False)):
    name = f"Win{len(WINDOWS)}"
    hull.area(name, hull.shape(u_of(y), v_at(y, .42, port), .50 if y != -1.2 else .40, .64 if y != -1.2 else .42, 3.2, 18), None)
    WINDOWS.append(name)
HATCH_WIN = WINDOWS[0]
for y in (-3.45, 2.3, 4.2):
    hull.ring(u_of(y), .045, .03)
hull.seam([(u_of(y), .25) for y in np.linspace(-3.4, 4.9, 16)], .04, .025)
for s in (-1, 1):
    hull.seam([(u_of(y), .25 + s * (.105 + .012 * math.sin(y))) for y in np.linspace(-3.4, 4.9, 16)], .035, .025)
    hull.seam([(u_of(y), -.25 + s * .11 + (0 if s > 0 else 1)) for y in np.linspace(-4.6, 4.9, 16)], .035, .025)
hull.seam(hull.shape(u_of(-2.7), .25, .7, .7, 4, 20), .03, .02, loop=True)      # roof service panel
hull.solve()

glass_all = PANES + WINDOWS
bm = bmesh.new()
hull.emit(bm, skip=["Hatch", HATCH_WIN])
for w in PANES + WINDOWS[1:]:
    hull.jamb(bm, w, DARK)
    hull.trim(bm, w, DARK, .035, .022, 5)
hull.jamb(bm, "Hatch", BRONZE)
hull.trim(bm, "Hatch", BRONZE, .05, .035, 5)
finish(bm, "Hull", recalc=False)

liner = Skin(body, [u for u in us[2::2]] + [U1], vs[::2], 11.5, PALE)      # inner wall, coarser, same openings
liner.areas = [a for a in hull.areas if a[0] in glass_all or a[0] == "Hatch"]
for port in (True, False):
    edge = [(u_of(y), v_at(y, FLOOR, port)) for y in np.linspace(-4.6, 2.55, 12)]
    liner.areas.insert(0, (f"Lower{port}", edge + [(u_of(y), v_at(y, FLOOR + .74, port)) for y in np.linspace(2.55, -4.6, 12)], BLUE))
liner.solve()
bm = bmesh.new()
liner.emit(bm, skip=["Hatch", HATCH_WIN], offset=-.12, where=lambda u, v: y_of(u) > -5.9)
finish(bm, "CabinWall", recalc=False)

bm = bmesh.new()
liner.emit(bm, pick=PANES + WINDOWS[1:], offset=-.05, mat=GLASS)
glass = finish(bm, "Windows", recalc=False)

# ================================================================ boarding hatch: hinged at the sill, steps on its inner face
hinge = Vector((body(u_of(HATCH_Y), lo_v).x - .02, HATCH_Y, FLOOR - .03))
door = pivot("BoardingHatch", hinge)


def swing(deg):
    return Matrix.Translation(hinge) @ Matrix.Rotation(math.radians(deg), 4, "Y")


bm = bmesh.new()
hull.emit(bm, pick=["Hatch"])
hull.emit(bm, pick=["Hatch"], offset=-.10, mat=PALE)
hull.jamb(bm, "Hatch", BRONZE, 0, -.10)
hull.jamb(bm, HATCH_WIN, DARK, 0, -.10)
hull.trim(bm, HATCH_WIN, DARK, .03, .02)
hull.emit(bm, pick=[HATCH_WIN], offset=-.05, mat=GLASS)
OPEN = 90.0
while min((swing(OPEN) @ (v.co - hinge)).z for v in bm.verts) > GROUND + .03 and OPEN < 160:
    OPEN += .5
print(f"boarding hatch opens {OPEN:.1f} degrees, tip {min((swing(OPEN) @ (v.co - hinge)).z for v in bm.verts) - GROUND:.3f} m above the deck")
back = swing(OPEN).inverted()
slope = [swing(OPEN) @ (hull.fn(u_of(HATCH_Y), v) - hull.normal(u_of(HATCH_Y), v) * .10 - hinge) for v in np.linspace(lo_v + .004, hi_v - .004, 40)]
steps = 6
for k in range(1, steps + 1):                    # treads are level when the hatch is down
    z = FLOOR + (GROUND - FLOOR) * k / (steps + 1)
    p = min(slope, key=lambda q: abs(q.z + .02 - z) + (0 if q.x > hinge.x else 9))
    depth = .24
    m = Matrix.Translation(hinge) @ back @ Matrix.Translation((p.x + .02, HATCH_Y, z))
    box(bm, m, (depth, .82, .035), SHADE, .01)
    box(bm, m @ Matrix.Translation((depth / 2 - .02, 0, .012)), (.04, .82, .02), BRONZE)
for v in bm.verts:
    v.co -= hinge
finish(bm, "BoardingHatch_Panel", door, recalc=False)
clip("Hatch_Open", door, "rotation_euler", [(1, (0, 0, 0)), (12, (0, math.radians(6), 0)), (60, (0, math.radians(OPEN), 0))])

# ================================================================ field ring
RC = Vector((0, 2.9, .12))
RW, RT, RB = 3.72, 2.18, 1.98


def ring_mid(a):
    c, s = math.cos(a), math.sin(a)
    n = 2.25
    rho = (abs(c) ** n + abs(s) ** n) ** (-1 / n)
    return Vector((RW * c * rho, RC.y + .75 * s + .10, RC.z + (RT if s > 0 else RB) * s * rho))


def ring_out(a):
    t = ring_mid(a + .01) - ring_mid(a - .01)
    return Vector((t.z, 0, -t.x)).normalized()


def chord(a):
    return 1.95 + .55 * abs(math.cos(a)) ** 2 - .25 * max(-math.sin(a), 0)


def ring_loop(a, grow_=0.0):
    p, o, c = ring_mid(a), ring_out(a), chord(a)
    prof = [(-.50, 0), (-.47, .085), (-.36, .155), (-.10, .19), (.20, .165), (.42, .09), (.50, 0), (.42, -.09), (.24, -.150),
            (.22, -.105), (-.22, -.115), (-.24, -.165), (-.36, -.145), (-.47, -.075)]
    return [p + Vector((0, y * c, 0)) + o * r for y, r in prof]


SEG = 48
bm = bmesh.new()
ring_mats = [PALE, PEARL, PEARL, PEARL, PEARL, BRONZE, BRONZE, PEARL, DARK, DARK, DARK, PEARL, PALE, PALE]
loft(bm, [ring_loop(2 * math.pi * k / SEG) for k in range(SEG)], lambda i, k: ring_mats[k], ring=True)
CELLS = 16
for k in range(CELLS):                           # bronze frames between the glowing cells
    a = 2 * math.pi * (k + .5) / CELLS + math.pi / CELLS
    p, o, c = ring_mid(a), ring_out(a), chord(a)
    t = Vector((0, 1, 0)).cross(o)
    m = Matrix.Translation(p - o * .125) @ Matrix((t, Y, o)).transposed().to_4x4()
    box(bm, m, (.17, c * .50, .11), BRONZE, .02)
    m = Matrix.Translation(p + o * .172) @ Matrix((t, Y, o)).transposed().to_4x4()
    box(bm, m @ Matrix.Translation((0, -.05 * c, 0)), (.07, c * .55, .045), SHADE, .015)
finish(bm, "FieldRing")
cells = []
for k in range(CELLS):
    a0, a1 = (2 * math.pi * (k + e) / CELLS + math.pi / CELLS for e in (.5, 1.5))
    mid = ring_mid((a0 + a1) / 2)
    b = bmesh.new()
    rows = []
    for j in range(6):
        a = a0 + (a1 - a0) * (.10 + .80 * j / 5)
        p, o, c = ring_mid(a) - mid, ring_out(a), chord(a)
        rows.append([p + Vector((0, y * c, 0)) + o * r for y, r in ((-.17, -.10), (-.17, -.128), (.17, -.128), (.17, -.10))])
    loft(b, rows, FIELD)
    cells.append((finish(b, f"FTLCell_{k + 1:02d}", loc=mid), k))
for ob, k in cells:
    j = min(k, CELLS - 1 - k)
    clip("FTL_Charge", ob, "scale", [(1, (.55, .55, .55)), (8 + j * 4, (.55, .55, .55)), (18 + j * 4, (1, 1, 1)), (60, (.85, .85, .85)), (72, (1.02, 1.35, 1.02)), (90, (1, 1.3, 1))])
empty("FTL_01", (0, RC.y + 1.3, RC.z), (0, 1, 0))


# ---------------------------------------------------------------- blended pylons and engine pods
def pylon(bm, root_p, tip_p, chord0, chord1, thick, up, n=8):
    root_p, tip_p = Vector(root_p), Vector(tip_p)
    loops = []
    for i in range(n):
        t = i / (n - 1)
        flare = 1 + 1.6 * (abs(2 * t - 1) ** 5)
        c, h = (chord0 + (chord1 - chord0) * t) * (1 + .22 * abs(2 * t - 1) ** 5), thick * flare
        p = root_p.lerp(tip_p, t)
        loops.append([p + Y * (c / 2 * math.copysign(abs(math.cos(a)) ** .8, math.cos(a))) + up * (h / 2 * math.sin(a)) for a in (2 * math.pi * k / 14 for k in range(14))])
    loft(bm, loops, PEARL)


bm = bmesh.new()
for s in (1, -1):
    pylon(bm, (s * 1.75, 2.75, .06), (s * 3.62, 2.95, .10), 1.9, 1.5, .24, Z)
pylon(bm, (0, 3.35, 1.25), (0, 3.72, 2.20), 1.7, 1.35, .20, X)
EP = Vector((3.86, 0, .10))
pod = [(1.05, .10), (1.10, .24), (1.35, .40), (1.9, .53), (2.8, .58), (3.8, .55), (4.45, .50), (4.75, .47)]
for s in (1, -1):
    c = Vector((s * EP.x, 0, EP.z))
    m = Matrix.Translation(c) @ Matrix.Rotation(-math.pi / 2, 4, "X")
    prof = [(.01, 1.05)] + [(float(r), float(y)) for y, r in smooth(pod, 2)]
    revolve(bm, prof, [PEARL if y < 3.9 else BLUE for _, y in prof][:-1], m, 28, closed=False)
    revolve(bm, [(.47, 4.70), (.52, 4.78), (.50, 5.12), (.43, 5.12), (.36, 4.80), (.30, 4.45), (.01, 4.40)], [BRONZE, BRONZE, BRONZE, DARK, DARK, DARK], m, 28, closed=False)
    for k in range(8):                           # cooling fins inside the bell
        a = 2 * math.pi * k / 8
        tube(bm, m @ Vector((.33 * math.cos(a), .33 * math.sin(a), 4.5)), m @ Vector((.41 * math.cos(a), .41 * math.sin(a), 5.02)), .018, .018, BRONZE, 6)
    revolve(bm, [(.590, 2.70), (.600, 2.74), (.600, 2.86), (.590, 2.90)], BRONZE, m, 28)
finish(bm, "EnginePodsAndPylons")
for s, n in ((1, 1), (-1, 2)):
    b = bmesh.new()
    tube(b, (0, 0, 0), (0, .55, 0), .30, .24, ENGINE, 24)
    f = finish(b, f"EngineLight_{n}", loc=(s * EP.x, 4.42, EP.z))
    clip("Drive_Ignite", f, "scale", [(1, (.62, .06, .62)), (15, (1.05, 1.15, 1.05)), (28, (1, 1, 1))])
    empty(f"Main_{n:02d}", (s * EP.x, 5.12, EP.z), (0, 1, 0))

# ================================================================ landing gear
bm = bmesh.new()
for s in (1, -1):                                # forward gear fairings, faired into the lower flank
    c = Vector((s * 2.06, -2.62, -1.12))
    rows = []
    for t in [(1 - math.cos(math.pi * j / 13)) / 2 for j in range(14)]:
        y = -1.33 + 2.13 * t
        r = max(1 - abs(2 * (t ** .85) - 1) ** 2.4, 0) ** .5
        rows.append([c + Vector((.44 * r * math.copysign(abs(math.cos(a)) ** .8, math.cos(a)), y, .52 * r * math.copysign(abs(math.sin(a)) ** .8, math.sin(a))))
                     for a in (2 * math.pi * k / 20 for k in range(20))])
    rows = [r for r in rows if (r[0] - r[10]).length > .01]
    loft(bm, rows, lambda i, k: SHADE if 11 <= k <= 18 else PEARL)
finish(bm, "GearFairings")
feet = []
for n, (x, y) in enumerate(((2.2, -2.5), (-2.2, -2.5), (2.2, 2.5), (-2.2, 2.5)), 1):
    top = -1.55 if y < 0 else ring_mid(math.asin(-.79)).z - .12
    g = pivot(f"Gear_{n:02d}", (x, y, GROUND))
    b = bmesh.new()
    box(b, (0, 0, .055), (.34, .76, .11), DARK, .045)
    box(b, (0, 0, .12), (.25, .56, .06), SHADE, .025)
    ball(b, (0, 0, .17), (.10, .10, .09), BRONZE, 12)
    tube(b, (0, 0, .15), (0, 0, .52), .055, .055, BRONZE, 14)
    tube(b, (0, 0, .34), (0, 0, .66), .085, .085, SHADE, 14)
    finish(b, g.name + "_Leg", g)
    solid(f"Collision_Gear_{n:02d}", (0, 0, .25), (.42, .86, .5), g)
    feet.append(g)
    clip("Gear_Deploy", g, "location", [(1, (x, y, GROUND + (.92 if y < 0 else .56))), (40, (x, y, GROUND))])
bm = bmesh.new()
for x, y in ((2.2, -2.5), (-2.2, -2.5), (2.2, 2.5), (-2.2, 2.5)):      # wells
    z = -1.60 if y < 0 else -1.58
    tube(bm, (x * .97, y, z - .10), (x * .97, y, z + .02), .14, .14, DARK, 18)
finish(bm, "GearWells")

# ================================================================ stern docking collar and its hatch
bm = bmesh.new()
sy = Y1
rim = [body(U1, v) for v in np.linspace(-.25, .75, 49)[:-1]]
CZ = .02
circ = lambda r, y: [Vector((r * math.cos(2 * math.pi * v), y, CZ + r * math.sin(2 * math.pi * v))) for v in np.linspace(-.25, .75, 49)[:-1]]
loft(bm, [rim, [p.lerp(q, .35) + Y * .13 for p, q in zip(rim, circ(1.2, sy))], [p.lerp(q, .75) + Y * .22 for p, q in zip(rim, circ(1.2, sy))], circ(1.16, sy + .27)], lambda i, k: (PALE, PALE, SHADE)[i], cap=False)
m = Matrix.Translation((0, sy, CZ)) @ Matrix.Rotation(-math.pi / 2, 4, "X")
revolve(bm, [(1.20, .20), (1.20, .55), (1.12, .60), (.84, .60), (.80, .55), (.80, .02)], [BRONZE, BRONZE, SHADE, BRONZE, DARK], m, 48, closed=False)
for k in range(12):
    a = 2 * math.pi * k / 12
    tube(bm, m @ Vector((1.0 * math.cos(a), 1.0 * math.sin(a), .58)), m @ Vector((1.0 * math.cos(a), 1.0 * math.sin(a), .64)), .045, .045, DARK, 8)
finish(bm, "DockingCollar")
port_hatch = pivot("CollarHatch", (-.74, sy + .06, CZ))
bm = bmesh.new()
m = Matrix.Translation((.74, 0, 0)) @ Matrix.Rotation(-math.pi / 2, 4, "X")
revolve(bm, [(.79, 0), (.79, .10), (.70, .14), (.22, .17), (.22, .02), (.01, .02)], [SHADE, BRONZE, PALE, DARK, GLASS], m, 40, closed=False)
revolve(bm, [(.79, 0), (.24, 0)], [PALE], m, 40, closed=False)
for a in (.6, 2.2, 3.8, 5.4):
    tube(bm, m @ Vector((.36 * math.cos(a), .36 * math.sin(a), .15)), m @ Vector((.60 * math.cos(a), .60 * math.sin(a), .16)), .022, .022, BRONZE, 8)
finish(bm, "CollarHatch_Panel", port_hatch)
clip("CollarHatch_Open", port_hatch, "rotation_euler", [(1, (0, 0, 0)), (40, (0, 0, math.radians(-88)))])
empty("Gear_Contact", (0, 0, GROUND), (0, -1, 0))
empty("Port_01", (0, sy + .60, CZ), (0, 1, 0))

# ================================================================ maneuvering thrusters
bm = bmesh.new()
jets = 0


def jet(p, d):
    global jets
    p, d = Vector(p), Vector(d).normalized()
    m = Matrix.Translation(p) @ d.to_track_quat("Z", "Y").to_matrix().to_4x4()
    revolve(bm, [(.17, -.05), (.17, .02), (.15, .05), (.115, .05), (.07, -.03), (.01, -.04)], [SHADE, BRONZE, BRONZE, DARK, DARK], m, 14, closed=False)
    jets += 1
    empty(f"RCS_{jets:02d}", p + d * .06, d)


def onto(y, v):
    p, n = body(u_of(y), v), hull.normal(u_of(y), v)
    return p, n


for s in (1, -1):
    p, n = onto(-3.0, .25 - s * .075)            # up, behind the windshield
    jet(p + n * .02, n)
    p, n = onto(-4.3, -.25 + s * .07)            # down, under the nose
    jet(p + n * .02, n)
    jet((s * 2.50, -2.95, -1.05), (s, 0, 0))     # sideways, on the gear fairings
    jet((s * (EP.x + .56), 3.6, EP.z), (s, 0, 0))
    jet((s * EP.x, 3.95, EP.z + .53), (0, 0, 1))
    jet((s * EP.x, 3.95, EP.z - .53), (0, 0, -1))
    jet((s * EP.x, 1.08, EP.z), (0, -1, 0))      # braking
finish(bm, "ThrusterNozzles")

# ================================================================ lights, sensors, handholds
bm = bmesh.new()
for s, c in ((1, RED), (-1, GREEN)):
    box(bm, (s * (EP.x + .585), 2.45, EP.z), (.05, .30, .12), c, .02)
top_mid = ring_mid(math.pi / 2)
box(bm, (0, top_mid.y + chord(math.pi / 2) / 2 - .02, top_mid.z), (.30, .10, .08), WHITE, .02)
for s in (1, -1):                                # landing lamps in the gear fairings
    ball(bm, (s * 2.06, -3.88, -1.08), (.11, .10, .11), LIT, 14)
finish(bm, "Lights")
bm = bmesh.new()
p, n = onto(-.6, .25)
ball(bm, Matrix.Translation(p + Z * .03), (.34, .62, .11), DARK, 24)       # sensor blister and folded aerial
sweep(bm, [p + Vector((.0, .5, .03)), p + Vector((0, .9, .10)), p + Vector((0, 1.7, .11)), p + Vector((0, 1.8, .03))], .022, BRONZE, 8)
for y0, y1, v in ((-2.05, -2.05, None),):
    for dy in (-.78, .78):                       # grab bars each side of the hatch
        pts = []
        for z in np.linspace(-.45, .75, 7):
            uu = u_of(HATCH_Y + dy)
            vv = v_at(HATCH_Y + dy, z)
            pts.append(body(uu, vv) + hull.normal(uu, vv) * (.085 if -.44 < z < .74 else -.02))
        sweep(bm, pts, .020, BRONZE, 6)
for s in (1, -1):                                # roof rails for spacewalks
    pts = []
    for y in np.linspace(-2.2, 2.0, 12):
        uu, vv = u_of(y), .25 + s * .125
        pts.append(body(uu, vv) + hull.normal(uu, vv) * (.10 if -2.19 < y < 1.99 else -.02))
    sweep(bm, pts, .020, BRONZE, 6)
box(bm, hull.frame(u_of(-2.02), v_at(-2.02, .15)), (.16, .16, .03), DARK, .01)
box(bm, hull.frame(u_of(-2.02), v_at(-2.02, .15), .015), (.10, .10, .02), FIELD)
finish(bm, "FittingsOutside")

# ================================================================ cabin
AFT = 2.55
inner = lambda y, z: max(abs(body(u_of(y), v_at(y, z)).x) - .13, .1)
bm = bmesh.new()
ys = list(np.linspace(-5.0, Y1 - .02, 22))
loft(bm, [[Vector((-inner(y, FLOOR), y, FLOOR)), Vector((inner(y, FLOOR), y, FLOOR)), Vector((inner(y, FLOOR), y, FLOOR - .06)), Vector((-inner(y, FLOOR), y, FLOOR - .06))] for y in ys], SHADE)
loft(bm, [[Vector((s * .33, y, FLOOR + .006)) for s in (-1, 1)] + [Vector((s * .33, y, FLOOR - .01)) for s in (1, -1)] for y in ys[3:]], BLUE)
finish(bm, "CabinFloor")


def bulkhead(bm, y, door_w, door_h, mat, t=.08):
    """Wall across the cabin with a rounded doorway, open unless a door is added."""
    n = 44
    arch = []
    for k in range(n):
        a = 2 * math.pi * k / n
        p, q = (math.copysign(abs(f) ** (2 / 6), f) for f in (math.cos(a), math.sin(a)))
        arch.append((p * door_w / 2, FLOOR + door_h / 2 + q * door_h / 2))
    wall = []
    for x, z in arch:
        c = Vector((0, 0, .15))
        d = (Vector((x, 0, z)) - c).normalized()
        lo, hi = 0, 4
        for _ in range(30):
            r = (lo + hi) / 2
            q = c + d * r
            ok = q.z > FLOOR - .02 and section(y)[2] + .13 < q.z < section(y)[1] - .13 and abs(q.x) < inner(y, q.z)
            lo, hi = (r, hi) if ok else (lo, r)
        wall.append((c.x + d.x * lo, c.z + d.z * lo))
    f = lambda pts, yy: [Vector((x, yy, z)) for x, z in pts]
    loft(bm, [f(arch, y + t), f(arch, y), f(wall, y), f(wall, y + t), f(arch, y + t)], lambda i, k: BRONZE if i == 0 else mat, cap=False)


def seat(bm, x, y, pilot=False, turn=0.0, z=None):
    """Shell seat with headrest and straps. Cushion top is .46 m above the floor."""
    M = Matrix.Translation((x, y, FLOOR if z is None else z)) @ Matrix.Rotation(turn, 4, "Z")
    side = [(-.30, .36, .43), (-.29, .455, .44), (-.10, .455, .46), (.10, .44, .47), (.17, .50, .47), (.215, .75, .46), (.255, .97, .41), (.285, 1.15, .33), (.308, 1.30, .30), (.325, 1.38, .22), (.335, 1.405, .10)]
    fine = smooth(side, 2)
    for off, mat, w in ((0, RUBBER, 0), (.065, PALE, .05)):
        loops = []
        for i, (yy, zz, ww) in enumerate(fine):
            a, b = fine[max(i - 1, 0)], fine[min(i + 1, len(fine) - 1)]
            t = Vector((0, b[0] - a[0], b[1] - a[1])).normalized()
            nn = Vector((0, t.z, -t.y))
            loops.append([M @ (Vector((px * (ww + w) / 2, yy, zz)) + nn * (off + thick - (.035 * abs(px) ** 3 if thick < .05 else 0) * (1 if zz > .3 else 0)))
                          for px, thick in ((-1, 0), (-.6, 0), (0, .012), (.6, 0), (1, 0), (1, .06), (0, .06), (-1, .06))])
        loft(bm, loops, mat)
    tube(bm, M @ Vector((0, .02, 0)), M @ Vector((0, .02, .04)), .24, .22, DARK, 20)
    tube(bm, M @ Vector((0, .02, .03)), M @ Vector((0, .02, .37)), .07, .09, SHADE, 14)
    for s in (1, -1):
        sweep(bm, [M @ Vector((s * .30, .20, .50)), M @ Vector((s * .315, .16, .66)), M @ Vector((s * .315, -.02, .685)), M @ Vector((s * .315, -.18, .68))], .026, DARK, 8)
        sweep(bm, [M @ Vector((s * .10, .275, 1.12)), M @ Vector((s * .11, .185, .85)), M @ Vector((s * .15, .13, .52))], .014, BRONZE, 6)


bm = bmesh.new()
bulkhead(bm, AFT, .95, 2.02, PALE)
SEATS = [(.74, -3.62), (-.74, -3.62), (-1.05, -1.75), (-1.05, -.05), (1.05, -.05), (-1.05, 1.10), (1.05, 1.10)]
SEATS = [q for q in SEATS if q != (-1.05, -1.75)]
finish(bm, "AftBulkhead")
bm = bmesh.new()
seat(bm, 0, 0, z=0)
chair = finish(bm, "Seat_01_Chair", loc=(*SEATS[0], FLOOR))
for n, (x, y) in enumerate(SEATS[1:], 2):
    instance(chair, f"Seat_{n:02d}_Chair", (x, y, FLOOR))

bm = bmesh.new()                                 # flight console, one curved desk under the windshield
desk = []
for t in np.linspace(-1, 1, 25):
    a = t * .92
    x = 1.62 * math.sin(a) / math.sin(.92)
    y = -4.22 - .52 * math.cos(a * 1.35)
    lim = inner(y - .25, -.15) - .02
    x = max(min(x, lim), -lim)
    desk.append([Vector((x, y + .28, -.30)), Vector((x, y + .27, -.265)), Vector((x * .97, y + .02, -.20)), Vector((x * .95, y - .22, -.02)),
                 Vector((x * .93, y - .27, -.02)), Vector((x * .90, y - .20, -.42)), Vector((x * .97, y + .15, -.40))])
loft(bm, desk, lambda i, k: (BRONZE, SHADE, SHADE, DARK, DARK, DARK, SHADE)[k])
for i, k in ((3, 1), (7, 9), (12, 0), (17, 9), (21, 5)):     # sloped displays
    q = desk[i]
    c, xax = (q[2] + q[3]) / 2, (desk[i - 1][2] - desk[i + 1][2]).normalized()
    up = (q[3] - q[2]).normalized()
    nn = xax.cross(up).normalized()
    up = nn.cross(xax)
    screen(bm, Matrix.Translation(c + nn * .012) @ Matrix((xax, up, nn)).transposed().to_4x4(), .40 if i != 12 else .50, .25, k, (0, .18, 1, .82))
for i, k in ((7, 15), (12, 14), (17, 15)):       # hand controls
    q = desk[i]
    c, xax = (q[1] + q[2]) / 2, (desk[i - 1][1] - desk[i + 1][1]).normalized()
    up = (q[2] - q[1]).normalized()
    nn = xax.cross(up).normalized()
    screen(bm, Matrix.Translation(c + nn * .010) @ Matrix((xax, nn.cross(xax), nn)).transposed().to_4x4(), .36, .17, k, (0, .25, 1, .75))
for y in (-4.55,):
    for x in (-1.0, 0, 1.0):
        box(bm, (x, y + .05, (FLOOR - .40) / 2), (.16, .22, -.42 - FLOOR + .04), SHADE, .04)
for s in (1, -1):                                # sidesticks on the seat arms' outer side
    base_p = Vector((s * 1.17, -3.86, FLOOR))
    box(bm, base_p + Vector((0, 0, .32)), (.14, .34, .64), SHADE, .04)
    tube(bm, base_p + Vector((0, -.05, .62)), base_p + Vector((0, -.07, .78)), .022, .030, DARK, 10)
    ball(bm, base_p + Vector((0, -.07, .79)), (.032, .038, .034), BRONZE, 10)
c0 = Vector((0, -3.55, FLOOR))                   # centre pedestal between the pilots
box(bm, c0 + Vector((0, 0, .26)), (.30, .80, .52), SHADE, .05)
screen(bm, Matrix.Translation(c0 + Vector((0, 0, .524))), .22, .60, 14, (0, 0, .5, 1))
for x in (-.05, .05):
    tube(bm, c0 + Vector((x, -.30, .52)), c0 + Vector((x, -.33, .62)), .014, .018, BRONZE, 8)
finish(bm, "FlightConsole")

bm = bmesh.new()                                 # working details: science desk, lockers, lights, handrails, suits' stowage
q = Vector((-1.55, -1.95, FLOOR))
box(bm, q + Vector((-.05, 0, .40)), (.46, .95, .80), SHADE, .05)
m = Matrix.Translation(q + Vector((.03, 0, 1.02))) @ Matrix.Rotation(math.pi / 2, 4, "Z") @ Matrix.Rotation(math.radians(62), 4, "X")
box(bm, m @ Matrix.Translation((0, 0, -.022)), (.82, .42, .04), DARK, .015)
screen(bm, m, .74, .34, 8, (0, .1, 1, .9))
screen(bm, Matrix.Translation(q + Vector((.03, 0, .803))) @ Matrix.Rotation(math.pi / 2, 4, "Z"), .8, .26, 14, (0, .3, 1, .8))
for s in (1, -1):
    for y0, y1 in ((-3.2, 2.45),):               # soft light along both sides of the ceiling
        pts = [Vector((s * .86, y, section(y)[1] - .30)) for y in np.linspace(y0, y1, 14)]
        sweep(bm, pts, .035, LIT, 8)
        pts = [p + Vector((-s * .22, 0, -.02)) for p in pts]
        sweep(bm, pts, .016, BRONZE, 8)
        for p in pts[1::4]:
            tube(bm, p, p + Vector((0, 0, .26)), .010, .010, DARK, 6)
    for k in range(3):                           # lockers either side of the aft passage
        y = 3.0 + k * .52
        w = min(inner(y + e, z) for e in (0, .5) for z in (FLOOR + .1, FLOOR + 1.62))
        box(bm, (s * (w - .20), y + .24, FLOOR + .83), (.42, .48, 1.55), PALE if k % 2 else PEARL, .03)
        box(bm, (s * (w - .425), y + .40, FLOOR + .98), (.03, .03, .30), BRONZE, .01)
        box(bm, (s * (w - .415), y + .24, FLOOR + 1.42), (.02, .26, .06), FIELD if k == 0 else BLUE)
box(bm, (0, 3.6, section(3.6)[1] - .22), (.5, 1.2, .05), LIT, .02)
m = Matrix.Translation((-.62, AFT - .012, FLOOR + 1.45)) @ Matrix.Rotation(math.pi / 2, 4, "X")
box(bm, m @ Matrix.Translation((0, 0, -.004)), (.26, .34, .02), DARK, .008)
screen(bm, m @ Matrix.Translation((0, 0, .008)), .20, .28, 1)
for y in (-2.62, .47, 1.72):                     # frames across the ceiling and down both walls
    pts = []
    for v in np.linspace(-.115, .615, 21):
        p, n = body(u_of(y), v), hull.normal(u_of(y), v)
        pts.append((p - n * .13, p - n * .19))
    loft(bm, [[a + Y * .05, a - Y * .05, b - Y * .035, b + Y * .035] for a, b in pts], PEARL)
for s in (1, -1):                                # rail along the top of the blue lower wall
    for y0, y1 in (((-3.4, -1.86), (-.54, 2.5)) if s > 0 else ((-3.4, 2.5),)):
        pts = []
        for y in np.linspace(y0, y1, 9):
            v = v_at(y, FLOOR + .74, s > 0)
            pts.append(body(u_of(y), v) - hull.normal(u_of(y), v) * .145)
        sweep(bm, pts, .022, BRONZE, 6)
finish(bm, "CabinFittings")
for n, (x, y) in enumerate(SEATS, 1):
    empty(f"Seat_{n:02d}", (x, y, FLOOR), (0, -1, 0))
empty("Stand_01", (-.35, -1.95, FLOOR), (-1, 0, 0))

# ================================================================ collision, triggers
pts = lambda y0, y1, n=4: [body(u_of(y), v) for y in np.linspace(y0, y1, n) for v in np.linspace(-.25, .75, 17)]
convex("Collision_Nose", pts(-6.39, -1.8))
convex("Collision_Belly", [p for p in pts(-1.8, Y1) if p.z < FLOOR + .05] + [Vector((s * 2.1, y, FLOOR)) for s in (1, -1) for y in (-1.8, 1.5)])
convex("Collision_Roof", [p for p in pts(-1.8, Y1) if p.z > 1.12])
convex("Collision_SideS", [p for p in pts(-1.8, Y1) if p.x < -1.35])
convex("Collision_SideP", [p for p in pts(-.62, Y1) if p.x > 1.35])
for k in range(8):                               # a ring, so that people can pass through it
    aa = [2 * math.pi * (k + e) / 8 for e in (0, .5, 1)]
    convex(f"Collision_Collar_{k + 1:02d}", [Vector((r * math.cos(a), y, CZ + r * math.sin(a))) for a in aa for r in (.84, 1.2) for y in (Y1, Y1 + .6)])
convex("Collision_CollarHatch", [Vector((.74 + .79 * math.cos(a), y, .79 * math.sin(a))) for a in np.linspace(0, 2 * math.pi, 17)[:-1] for y in (0, .14)], port_hatch)
for k in range(8):
    aa = [2 * math.pi * (k + e) / 8 for e in (0, .5, 1)]
    convex(f"Collision_Ring_{k + 1:02d}", [q for a in aa for q in ring_loop(a)])
for s, tag in ((1, "P"), (-1, "S")):
    convex(f"Collision_Pod{tag}", [Vector((s * EP.x + r * math.cos(a), y, EP.z + r * math.sin(a))) for y, r in ((1.05, .25), (1.9, .56), (4.4, .56), (5.1, .5)) for a in np.linspace(0, 2 * math.pi, 9)])
    solid(f"Collision_Pylon{tag}", (s * 2.7, 2.85, .08), (1.9, 1.7, .3))
solid("Collision_Fin", (0, 3.5, 1.75), (.3, 1.6, 1.0))
solid("Collision_BoardingHatch", Vector((body(u_of(HATCH_Y), .0).x - .15, HATCH_Y, FLOOR + 1.0)) - hinge, (.35, HATCH_W, 2.0), door)
solid("Trigger_01", (3.0, HATCH_Y, -1.2), (2.4, 1.8, 2.2))
hidden(bpy.data.objects["Trigger_01"])
tidy(root)
control_report(root, arm=4.0, share=1.0)

# ================================================================ checks: clear cabin, clear exhausts, reach
bpy.context.view_layer.update()
solidparts = [o for o in root.children_recursive if o.type == "MESH" and not o.hide_render]
tree = world_tree(solidparts)
for ob in root.children_recursive:
    if ob.name.startswith(("RCS_", "Main_")):
        d = ob.matrix_world.to_quaternion() @ Vector((0, -1, 0))
        hit = tree.ray_cast(ob.matrix_world.translation + d * .08, d, 60)
        if hit[0]:
            print("EXHAUST BLOCKED", ob.name, f"{hit[3]:.2f} m")
for n, (x, y) in enumerate(SEATS[:2], 1):
    eye = Vector((x, y - .02, FLOOR + 1.22))
    clear = world_tree([o for o in solidparts if o != glass])
    seen = []
    for yaw in range(-60, 61, 10):
        for pitch in range(-20, 41, 5):
            d = Vector((math.sin(math.radians(yaw)) * math.cos(math.radians(pitch)), -math.cos(math.radians(yaw)) * math.cos(math.radians(pitch)), math.sin(math.radians(pitch))))
            if not clear.ray_cast(eye, d, 30)[0]:
                seen.append((yaw, pitch))
    print(f"pilot {n} sees out over {len(seen)} of 169 directions; level ahead {(0, 0) in seen}; pitch range ahead",
          [p for w, p in seen if w == 0][:1], [p for w, p in seen if w == 0][-1:])
export(root, os.path.join(HERE, "good_errand.glb"))

# ================================================================ pictures
suns = space()
camera()
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "good_errand.blend"))
SEATED = {"thigh_L": [(X, -88)], "thigh_R": [(X, -88)], "shin_L": [(X, 84)], "shin_R": [(X, 84)], "foot_L": [(X, 4)], "foot_R": [(X, 4)],
          "upper_arm_L": [(Y, 32), (X, -38)], "upper_arm_R": [(Y, -32), (X, -38)], "forearm_L": [(X, -58)], "forearm_R": [(X, -58)], "chest": [(X, 3)], "spine": [(X, 3)]}
SEAT_DROP = -.42
pose("FTL_Charge")
pose("Drive_Ignite")
crew = []
if wanted_group("6_craft") or wanted_group("7_launch"):
    for k, (x, y) in enumerate(SEATS[:4]):
        crew.append(officer(("plum", "slate", "moss", "slate")[k], (x, y + .02, FLOOR), 0, SEATED, SEAT_DROP))
    rig = crew[0][1]
    meshes = [o for o in crew[0][2] if o.type == "MESH" and o.parent == rig]
    dg = bpy.context.evaluated_depsgraph_get()
    pts_ = [o.evaluated_get(dg).matrix_world @ v.co for o in meshes for v in o.evaluated_get(dg).data.vertices]
    print(f"seated pilot: soles {min(p.z for p in pts_) - FLOOR:+.3f} m from the floor, head {max(p.z for p in pts_) - FLOOR:.2f} m up, roof there {section(SEATS[0][1])[1] - FLOOR:.2f} m")
lamp = [light("POINT", (0, y, .85), 75, (1, .84, .66), size=.25) for y in (-2.6, -.6, 1.4, 3.7)]
shot("6_craft", (10.6, -14.6, 5.6), (.15, -.55, -.05), 44)
shot("6_craft_rear", (-10.5, 14.6, 5.2), (0, -.4, .0), 46)
shot("6_craft_side", (21, -.6, 1.2), (0, -.6, .1), 50)
shot("6_craft_front", (0, -19, 1.6), (0, 0, .15), 62)
shot("6_craft_below", (-8.5, -10.5, -7.5), (0, -.3, -.1), 55)
pose("Gear_Deploy")
pose("Hatch_Open")
for s_ in suns:
    s_.data.energy *= .45
pose("Hatch_Open", 0)
shot("6_craft_cabin", (.05, 2.40, .78), (-.05, -4.6, -.38), 16)
for o in crew[0][2]:
    o.hide_render = True
shot("6_craft_cockpit", (.74, -3.60, .27), (.60, -6.4, .0), 16)
for o in crew[0][2]:
    o.hide_render = o.name.startswith("Icosphere") or o.name == "RankBar_4"
for s_ in suns:
    s_.data.energy /= .45
pose("Hatch_Open")

if wanted_group("7_launch"):
    ship, parts = bring(os.path.join(HERE, "common_resolve.glb"), "Ship", end=("BayDoor_P",))
    named = {o.name.split(".")[0]: o for o in parts}
    rest = named["Dock_01_Rest"].matrix_world.copy()
    deck = named["Collision_BayP_Floor"]
    deck_z = max((deck.matrix_world @ v.co).z for v in deck.data.vertices)
    root.matrix_world = rest
    bpy.context.view_layer.update()
    mine = [o for o in root.children_recursive if o.type == "MESH" and not o.hide_render]
    pp = world_points(mine)
    print(f"parked: lowest point {pp[:, 2].min() - deck_z:+.3f} m above the deck (clamp plates are .04 m high)")
    room_ = [o for o in parts if o.type == "MESH" and not o.name.startswith(("Collision", "Trigger", "BayField", "Dock"))]
    tr_ = world_tree(room_)
    trees = {o.name: world_tree([o]) for o in room_}
    for label, x in (("rest", 0), ("in the doorway", 9), ("outside", 16), ("approach", 56.5)):
        best = (99, "", "")
        for p in pp[pp[:, 2] > deck_z + 1.0][::12]:
            q = Vector(p) + Vector((x, 0, 0))
            for nm, t_ in trees.items():
                h = t_.find_nearest(q, 6)
                if h[0] and h[0].z > deck_z + .3 and h[3] < best[0]:
                    best = (h[3], nm, tuple(round(c, 1) for c in q))
        print(f"clearance {label}: {best}")
    away = Vector((25, 0, 0))
    glow = [light("POINT", (x, y, 3.3), 900, (1, .86, .68), size=.6) for x, y in ((28, 22), (28, 40), (35, 31), (40, 20), (40, 42))]
    crew += [officer("moss", (31.2, 26.6, deck_z), 120), officer("plum", (23.3, 27.5, deck_z + 4), 90)]
    pose("Drive_Ignite", 0)
    pose("FTL_Charge", 0)
    shot("7_launch_parked", (40.8, 20.4, deck_z + 4.6), (32.3, 31.5, deck_z + 1.9), 20)
    pose("Gear_Deploy", 0)
    pose("Hatch_Open", 0)
    pose("Drive_Ignite")
    root.matrix_world = Matrix.Translation(away) @ rest @ Matrix.Rotation(math.pi, 4, "Z")
    shot("7_launch", (84, 4, 12.5), (49, 30.5, .4), 42)
print("DONE")
