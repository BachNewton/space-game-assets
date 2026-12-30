"""Builds what the Common Resolve's people have left out there: a derelict ship, a beacon and two satellites.

Run through the queue:  python ..\\tools\\run_blender.py build_space.py [derelict] [beacon] [satellites] [draft] [norender]

First Welcome (derelict): a smaller, much older explorer with one broken field ring, abandoned for a century. Its one way in
is the forward airlock, Entry_01, which leads down a corridor to the commons, open to the stars.
Metres, bow along -Y. Writes space/derelict.glb, space/beacon.glb, space/satellite_a.glb, space/satellite_b.glb and renders 33 to 35.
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


OLD = extra("Faded pearl", (.30, .30, .285), .2, .66)
OLD2 = extra("Faded shade", (.20, .205, .20), .25, .68)
OLDBLUE = extra("Faded blue", (.050, .085, .12), .15, .62)
TARN = extra("Tarnished bronze", (.17, .115, .075), .75, .55)
SCORCH = extra("Scorched metal", (.022, .019, .018), .45, .82)
AMBER = extra("Last lamp", (1.0, .50, .14), glow=2.4)
SOIL = extra("Dead leaves", (.10, .070, .035), 0, .9)
RED, GREEN, WHITE = extra("Port light", (1, .02, .02), glow=3), extra("Starboard light", (.02, 1, .10), glow=3), extra("Stern light", (1, 1, 1), glow=2)
PARTS = [a for a in ("derelict", "beacon", "satellites") if a in ARGS] or ["derelict", "beacon", "satellites"]
P = lambda r, t, z: Vector((r * math.cos(t), r * math.sin(t), z))
MADE = {}

# ================================================================ derelict
if "derelict" in PARTS:
    new_root("Derelict")
    rng = np.random.default_rng(21)
    Y0, Y1 = -44.0, 36.0
    grow = lambda d, L, p=2.3, q=1.9: (1 - (1 - min(max(d / L, 0), 1)) ** p) ** (1 / q)
    y_of = lambda u: Y0 + u - 4 * (1 - math.exp(-u / 4))
    U1 = Y1 - Y0 + 4

    def u_of(y):
        lo, hi = 0, U1
        for _ in range(40):
            m = (lo + hi) / 2
            lo, hi = (m, hi) if y_of(m) < y else (lo, m)
        return lo

    def section(y):
        d, aft = max(y - Y0, 0), ease(6, 38, y)
        return 9.6 * grow(d, 34) * (1 - .40 * aft), -2.4 + 9.6 * grow(d, 40) - 2.2 * aft, -2.4 - 4.2 * grow(d, 24) + 1.7 * aft, -2.4 + 2.2 * grow(d, 34)

    def body(u, v):
        y = y_of(u)
        w, top, low, wide = section(y)
        c, s = math.cos(2 * math.pi * v), math.sin(2 * math.pi * v)
        rho = (abs(c) ** 2.4 + abs(s) ** 2.4) ** (-1 / 2.4)
        return Vector((w * c * rho, y, wide + ((top - wide) if s > 0 else (wide - low)) * s * rho))

    def v_at(y, z, port=True):
        u, lo, hi = u_of(y), -.24, .24
        for _ in range(40):
            m = (lo + hi) / 2
            lo, hi = (m, hi) if body(u, m).z < z else (lo, m)
        return lo if port else .5 - lo

    def width(y, z):
        w, top, low, wide = section(y)
        h = (top - wide) if z > wide else (wide - low)
        k = abs(z - wide) / max(h, 1e-6)
        return w * max(1 - k ** 2.4, 0) ** (1 / 2.4)

    within = lambda x, y, z, room=.5: Y0 + 2 < y < Y1 - .3 and section(y)[2] + room < z < section(y)[1] - room and abs(x) < width(y, z) - room

    skin = Skin(body, [U1 * (.6 * t + .4 * t ** 1.5) for t in np.linspace(0, 1, 40)], list(np.linspace(-.25, .75, 49)), 52, OLD, thick=.35)
    for k, (y, v, w, h, c_) in enumerate(((-29.3, .06, 7.0, 3.6, OLD2), (-29.3, .20, 6.0, 4.2, SHADE), (-21.8, .30, 3.4, 5.0, OLD2), (-14.4, .16, 4.6, 5.4, OLD2), (-4, .10, 9.0, 3.4, SHADE), (-7, .42, 6.0, 4.4, OLD2), (2, .40, 9.0, 3.8, SHADE),
                                          (-19, .44, 6.0, 4.2, SHADE), (20, .14, 7.0, 3.2, OLD2), (25, .37, 4.0, 4.0, OLD2), (31.5, .06, 5.0, 3.0, SHADE), (-29, .66, 6.5, 5.0, OLD2), (-17, -.19, 8.0, 5.0, SHADE), (3, -.17, 11.0, 4.6, OLD2), (21, .67, 9.0, 4.0, SHADE), (-16, .62, 5, 4, OLD2))):
        skin.area(f"Plate{k}", skin.shape(u_of(y), v, w, h, 9, 20), c_)      # replaced and weathered plates
    DECK = -1.0                                  # the deck you walk on
    side = lambda f, port: [(u_of(y), v_at(y, f(y), port)) for y in np.linspace(-43.5, Y1, 30)]
    for port in (True, False):
        skin.stripe(f"Line{port}", side(lambda y: section(y)[3] - .15 - .8 * ease(-44, 20, y), port), side(lambda y: section(y)[3] + .15 + .8 * ease(-44, 20, y), port), OLDBLUE)

    def tear(name, y, v, w, h, n=17):
        """A ragged hole, w metres long and h metres around."""
        u0 = u_of(y)
        dv = (body(u0, v + .002) - body(u0, v - .002)).length / .004
        out = []
        for k in range(n):
            a = 2 * math.pi * k / n
            q = rng.uniform(.60, 1.15)
            out.append((u0 + math.cos(a) * w / 2 * q, v + math.sin(a) * h / 2 * q / dv))
        skin.area(name, out, None)

    tear("TearRoof", 5.5, .235, 13, 11, 21)      # over the commons
    tear("TearFlank", 21, .02, 12, 8, 19)
    tear("TearBow", -31, .40, 7, 6)
    tear("TearKeel", -8, .62, 11, 7, 19)
    ENTRY_Y, EW, EH = -18.0, 1.7, 2.45
    v0, v1 = v_at(ENTRY_Y, DECK), v_at(ENTRY_Y, DECK + EH)
    skin.area("Entry", even([(u_of(ENTRY_Y) + p * EW / 2, (v0 + v1) / 2 + q * (v1 - v0) / 2) for p, q in ([math.copysign(abs(t) ** (2 / 9), t) for t in (math.cos(2 * math.pi * k / 160), math.sin(2 * math.pi * k / 160))] for k in range(160))], 32), None)
    for y in (-34, -24.5, -11, 14, 28):
        skin.ring(u_of(y), .22, .14)
    for v in (.12, .25, .38, .72):
        skin.seam([(u_of(y), v + .006 * math.sin(y * .3)) for y in np.linspace(-33, 35, 18)], .18, .12)
    for y, v in ((-20, .16), (-2, .33), (17, .30), (30, .20), (-27, .28)):       # plates gone, ribs showing
        skin.area(f"Bare{y}", skin.shape(u_of(y), v, 3.2, 2.2, 8, 16), SCORCH)
    skin.solve()
    TEARS = ["TearRoof", "TearFlank", "TearBow", "TearKeel"]
    bm = bmesh.new()
    skin.emit(bm)
    skin.emit(bm, offset=-.35, mat=OLD2, grooves=False)
    for t in TEARS:
        for n, outline, _ in skin.areas:
            if n == t:                           # bent, ragged edges
                a = [(body(*p), skin.normal(*p)) for p in outline]
                lift = [rng.uniform(-.35, .9) for _ in a]
                mid = sum((p for p, _ in a), Vector()) / len(a)
                loft(bm, [[p for p, _ in a], [p + nn * l + (mid - p).normalized() * abs(l) * .9 for (p, nn), l in zip(a, lift)],
                          [p + nn * (l - .3) + (mid - p).normalized() * abs(l) * .8 for (p, nn), l in zip(a, lift)], [p - nn * .35 for p, nn in a]], SCORCH, cap=False)
    skin.jamb(bm, "Entry", TARN)
    skin.trim(bm, "Entry", TARN, .14, .10, 6)
    finish(bm, "Hull", recalc=False)

    def plates(bm, cells, at, mat):
        cells, made = set(cells), {}

        def vert(*q):
            if q not in made:
                made[q] = bm.verts.new(at(*q))
            return made[q]
        for i, j in cells:
            for k in (0, 1):
                bm.faces.new([vert(i, j, k), vert(i + 1, j, k), vert(i + 1, j + 1, k), vert(i, j + 1, k)]).material_index = mat(i, j)
            for di, dj, a, b in ((-1, 0, (0, 0), (0, 1)), (1, 0, (1, 0), (1, 1)), (0, -1, (0, 0), (1, 0)), (0, 1, (0, 1), (1, 1))):
                if (i + di, j + dj) not in cells:
                    bm.faces.new([vert(i + a[0], j + a[1], 0), vert(i + b[0], j + b[1], 0), vert(i + b[0], j + b[1], 1), vert(i + a[0], j + a[1], 1)]).material_index = SCORCH

    holes = []
    for n, outline, _ in skin.areas:
        if n in TEARS:
            q = [body(*p) for p in outline]
            c = sum(q, Vector()) / len(q)
            holes.append((c, max((p - c).length for p in q)))

    def gone(x, y, z):
        p = Vector((x, y, z))
        for c, r in holes:
            d = (p - c).length / r
            if d < .55:
                return True
            if d < .95 and rng.random() < .6:
                return True
        return False

    COMMONS = (-1.5, 13.0)                       # tall room under the torn roof
    HALL = 1.3                                   # half width of the corridor
    walk = lambda x, y: (abs(x) < 7.2 and COMMONS[0] - .8 < y < COMMONS[1] + .8) or (abs(x) < 2.4 and -21.5 < y < 13) or (-.8 < x < 10 and -20.4 < y < -15.6)
    G = 1.2
    bm = bmesh.new()
    tone = lambda i, j: DARK if math.sin(i * 12.9 + j * 78.2) * 43758.5 % 1 < .14 else OLD2
    for z in (DECK - 3.0, DECK, DECK + 3.0, DECK + 6.0):
        cells = []
        for i in range(-9, 9):
            for j in range(-36, 32):
                x, y = (i + .5) * G, (j + .5) * G
                if not all(within((i + a) * G, (j + b) * G, z, .38) for a in (0, 1) for b in (0, 1)):
                    continue
                if z == DECK and walk(x, y):
                    cells.append((i, j))
                    continue
                if z > DECK and COMMONS[0] < y < COMMONS[1] and abs(x) < 6.5:
                    continue                     # the commons is open to the roof
                if gone(x, y, z) or rng.random() < .04:
                    continue
                cells.append((i, j))
        plates(bm, cells, lambda i, j, k: Vector((i * G, j * G, z - .22 * k)), tone)
    for y in np.arange(-38, 35, 2.4):            # frames just inside the skin
        run = []
        for v in list(np.linspace(-.25, .75, 45)) + [None]:
            p = body(u_of(y), v) if v is not None else None
            if p is not None and all((p - c).length > r * .62 for c, r in holes) and not (abs(y - ENTRY_Y) < 1.3 and p.x > 0 and DECK - .5 < p.z < DECK + EH + .4):
                run.append((p, skin.normal(u_of(y), v)))
                continue
            if len(run) > 1:
                loft(bm, [[p - n * .34 + Y * .12, p - n * .78 + Y * .08, p - n * .78 - Y * .08, p - n * .34 - Y * .12] for p, n in run], TARN if int(y) % 3 else OLD2)
            run = []

    def wall(a, b, z0, z1, doors=(), mat=OLD, t=.12):
        """Partition from a to b (x, y), with (position, width, height) doorways."""
        a, b = Vector((*a, 0)), Vector((*b, 0))
        L, d = (b - a).length, (b - a).normalized()
        cuts = sorted([(p - w / 2, p + w / 2, h) for p, w, h in doors])
        at, segs = 0, []
        for s0, s1, h in cuts:
            segs += [(at, s0, z0, z1), (s0, s1, z0 + h, z1)]
            at = s1
        segs.append((at, L, z0, z1))
        for s0, s1, za, zb in segs:
            if s1 - s0 > .02 and zb - za > .02:
                c = a + d * (s0 + s1) / 2
                m = Matrix.Translation((c.x, c.y, (za + zb) / 2)) @ Matrix.Rotation(math.atan2(d.y, d.x), 4, "Z")
                box(bm, m, (s1 - s0, t, zb - za), mat)
                box(bm, m @ Matrix.Translation((0, 0, (za - zb) / 2 + .45)), (s1 - s0, t + .02, .9), OLDBLUE) if za == z0 and zb - za > 1.5 else None
                walls.append((m, (s1 - s0, t, zb - za)))
        for s0, s1, h in cuts:                   # door frames
            for s in (s0, s1):
                c = a + d * s
                box(bm, Matrix.Translation((c.x, c.y, z0 + h / 2)) @ Matrix.Rotation(math.atan2(d.y, d.x), 4, "Z"), (.10, t + .10, h), TARN)

    walls = []
    lid = DECK + 2.72
    wall((-HALL, -20.5), (-HALL, COMMONS[0]), DECK, lid, [(5.2, 1.3, 2.2), (12.5, 1.3, 2.2)])
    wall((HALL, -20.5), (HALL, COMMONS[0]), DECK, lid, [(2.5, 1.5, 2.25), (12.5, 1.3, 2.2)])
    wall((-HALL, -20.5), (HALL, -20.5), DECK, lid)
    ex = width(ENTRY_Y, DECK + 1.2) - .35
    wall((HALL, -20.0), (ex, -20.0), DECK, lid)              # airlock room between the hatch and the corridor
    wall((HALL, -16.0), (ex, -16.0), DECK, lid)
    wall((-5.8, COMMONS[0]), (5.8, COMMONS[0]), DECK, DECK + 5.4, [(5.8, 2.4, 2.45)])
    wall((-5.6, COMMONS[1]), (5.6, COMMONS[1]), DECK, DECK + 5.2, [(8.6, 1.3, 2.2)])
    for y0, y1 in ((-20.5, -9.6), (-7.8, COMMONS[0])):       # corridor ceiling, one panel missing
        box(bm, (0, (y0 + y1) / 2, lid + .05), (2 * HALL, y1 - y0, .10), OLD2)
    box(bm, ((HALL + ex) / 2, ENTRY_Y, lid + .05), (ex - HALL, 4.0, .10), OLD2)
    for y in np.arange(-19, COMMONS[0] - 1, 3.0):            # corridor lights, only two still alive
        box(bm, (0, y, lid - .03), (.35, 1.5, .06), AMBER if abs(y + 19) < .1 or abs(y + 7) < 1.1 else GLASS)
    for s in (1, -1):
        sweep(bm, [(s * (HALL - .10), -20, DECK + 1.0), (s * (HALL - .10), -17.0 if s > 0 else -16.2, DECK + 1.0)] if s < 0 else [(s * (HALL - .10), -16.8, DECK + 1.0), (s * (HALL - .10), -9.0, DECK + 1.0)], .03, TARN, 8)
    sweep(bm, [(.85, -8.8, lid), (.92, -8.7, lid - .5), (.80, -8.5, lid - 1.0), (.95, -8.3, lid - 1.35)], .035, DARK, 6)     # hanging cables
    sweep(bm, [(-.8, -8.9, lid), (-.85, -8.6, lid - .7), (-.7, -8.4, lid - .95)], .025, TARN, 6)
    for k in range(3):                           # suit lockers and bench in the airlock room, one left open
        x = 3.0 + k * 1.05
        box(bm, (x, -19.65, DECK + 1.1), (.95, .55, 2.1), OLD if k != 1 else DARK, .05)
        if k == 1:
            box(bm, Matrix.Translation((x + .42, -19.0, DECK + 1.1)) @ Matrix.Rotation(.35, 4, "Z"), (.05, .85, 2.0), OLD, .02)
        box(bm, (x + .35, -19.36, DECK + 1.1), (.04, .04, .3), TARN)
    box(bm, (3.9, -16.35, DECK + .46), (2.4, .45, .08), OLDBLUE, .03)
    for x in (3.0, 4.8):
        box(bm, (x, -16.35, DECK + .22), (.08, .4, .44), TARN)
    box(bm, (ex - .06, -16.55, DECK + 1.3), (.10, .30, .42), DARK, .03)
    box(bm, (ex - .12, -16.55, DECK + 1.38), (.03, .18, .12), AMBER)
    # the commons: a long table, seats, dry garden beds, a fallen beam
    c = Vector((0, 6.2, DECK))
    box(bm, c + Vector((0, 0, .74)), (1.3, 5.2, .07), TARN, .03)
    for y in (-1.8, 1.8):
        box(bm, c + Vector((0, y, .36)), (.7, .12, .7), DARK, .03)
    for y in (-2, -1, 0, 1, 2):
        for s in (1, -1):
            if (y, s) in ((1, 1), (-2, -1)):
                continue
            tube(bm, c + Vector((s * 1.05, y, 0)), c + Vector((s * 1.05, y, .42)), .05, .05, DARK, 10)
            tube(bm, c + Vector((s * 1.05, y, .42)), c + Vector((s * 1.05, y, .48)), .24, .22, OLDBLUE, 16)
    for s in (1, -1):
        box(bm, (s * 4.7, 5.6, DECK + .28), (1.0, 9.0, .56), OLD, .06)
        box(bm, (s * 4.7, 5.6, DECK + .57), (.8, 8.8, .06), SOIL)
        for k in range(26):
            p = Vector((s * 4.7 + rng.uniform(-.35, .35), 5.6 + rng.uniform(-4.2, 4.2), DECK + .58))
            a, h = rng.uniform(0, 6.28), rng.uniform(.25, .8)
            sweep(bm, [p, p + Vector((.06 * math.cos(a), .06 * math.sin(a), h * .6)), p + Vector((.28 * math.cos(a), .28 * math.sin(a), h * .8))], .014, SOIL, 4)
    tube(bm, (-3.6, 9.6, DECK + .12), (3.4, 3.2, DECK + 2.6), .20, .20, TARN, 10)
    finish(bm, "Inside", sharp=30)

    # ---- broken field ring, pylons, drive
    RC, RW, RT, RB = Vector((0, 20, .6)), 17.0, 12.5, 10.5

    def ring_mid(a):
        c_, s_ = math.cos(a), math.sin(a)
        rho = (abs(c_) ** 2.2 + abs(s_) ** 2.2) ** (-1 / 2.2)
        return Vector((RW * c_ * rho, RC.y + 3.4 * s_, RC.z + (RT if s_ > 0 else RB) * s_ * rho))

    ring_out = lambda a: Vector(((ring_mid(a + .01) - ring_mid(a - .01)).z, 0, -(ring_mid(a + .01) - ring_mid(a - .01)).x)).normalized()
    PROF = [(-.50, 0), (-.47, .085), (-.36, .155), (-.10, .19), (.20, .165), (.42, .09), (.50, 0), (.42, -.09), (.24, -.150), (.22, -.105), (-.22, -.115), (-.24, -.165), (-.36, -.145), (-.47, -.075)]
    CH = lambda a: 8.0 + 1.6 * math.cos(a) ** 2
    G0, G1 = math.radians(112), math.radians(152)            # the missing piece
    bm = bmesh.new()
    angles = np.linspace(G1, G0 + 2 * math.pi, 58)
    loops = []
    for i, a in enumerate(angles):
        ends = min(i, len(angles) - 1 - i)
        p, o = ring_mid(a), ring_out(a)
        t = Vector((0, 1, 0)).cross(o)
        loops.append([p + Y * (y * CH(a)) + o * (r * 4.4) + t * ((1.1 * math.sin(k * 2.7) * (1 if ends == 0 else 0))) for k, (y, r) in enumerate(PROF)])
    mats = [OLD, OLD, OLD, OLD2, OLD, TARN, TARN, OLD, DARK, DARK, DARK, OLD, OLD, OLD]
    loft(bm, loops, lambda i, k: SCORCH if i in (0, 1, 55, 56) else mats[k])
    for i, a in enumerate(np.linspace(G1 + .12, G0 + 2 * math.pi - .12, 17)):
        p, o = ring_mid(a), ring_out(a)
        t = Vector((0, 1, 0)).cross(o)
        m = Matrix.Translation(p - o * .52) @ Matrix((t, Y, o)).transposed().to_4x4()
        box(bm, m, (.7, CH(a) * .50, .55), TARN, .08)
    for a, s in ((G0, 1), (G1, -1)):             # coils and struts sticking out of the break
        p, o = ring_mid(a), ring_out(a)
        for y, r, L in ((-.30, .0, 2.8), (-.1, .06, 4.1), (.12, -.05, 3.2), (.3, .03, 1.9)):
            q = [ring_mid(a - s * .06) + Y * (y * CH(a)) + o * (r * 4.4)] + [ring_mid(a + s * L / 17 * k / 3) + Y * (y * CH(a) + .10 * k * k) + o * (r * 4.4 + .07 * k * k * (1 if r > 0 else -1)) for k in (0, 1, 2, 3)]
            sweep(bm, q, .22 if abs(y) > .2 else .32, TARN if y < 0 else DARK, 8)
    for k in range(16):                          # dead coil cells; two were torn out with the plating
        a = G1 + .12 + (G0 + 2 * math.pi - .24 - G1) * (k + .5) / 16
        if k in (3, 11):
            continue
        rows = []
        for q in np.linspace(-.13, .13, 5):
            p, o = ring_mid(a + q), ring_out(a + q)
            rows.append([p + Y * (y * CH(a)) + o * r for y, r in ((-.17, -.46), (-.17, -.56), (.17, -.56), (.17, -.46))])
        loft(bm, rows, GLASS)
    finish(bm, "FieldRing")
    bm = bmesh.new()
    for a, y in ((0, 20.4), (math.pi, 20.4), (math.radians(58), 22.6), (math.radians(270), 17.5)):
        d = Vector((math.cos(a), 0, math.sin(a)))
        w = width(y, RC.z + .2) if abs(d.z) < .5 else 0
        tip = ring_mid(a) - ring_out(a) * .5
        rootp = Vector((d.x * (w - .7), y, RC.z)) if w else Vector((0 if a > 3 else 2.4, y, section(y)[1] - 1.0 if d.z > 0 else section(y)[2] + .6))
        up = Z if abs(d.z) < .5 else X
        rows = []
        for i in range(9):
            t = i / 8
            f = 1 + 1.5 * abs(2 * t - 1) ** 5
            p = rootp.lerp(Vector((tip.x, tip.y, tip.z)), t)
            rows.append([p + Y * ((3.4 - 1.0 * t) * f ** .4 * math.copysign(abs(math.cos(q)) ** .8, math.cos(q))) + up * (.55 * f * math.sin(q)) for q in (2 * math.pi * k / 16 for k in range(16))])
        loft(bm, rows, OLD)
    finish(bm, "Pylons")
    bm = bmesh.new()
    rim = [body(U1, v) for v in np.linspace(-.25, .75, 37)[:-1]]
    mid = sum(rim, Vector()) / len(rim)
    loft(bm, [rim, [p.lerp(mid, .18) + Y * .9 for p in rim], [p.lerp(mid, .30) + Y * 1.1 for p in rim]], lambda i, k: (OLD2, DARK)[i], cap=True)
    for x in (-2.3, 2.3):
        m = Matrix.Translation((x, Y1 + .9, mid.z)) @ Matrix.Rotation(-math.pi / 2, 4, "X")
        revolve(bm, [(1.0, 0), (1.35, .5), (1.75, 2.0), (1.85, 3.2), (1.65, 3.2), (1.45, 2.0), (.9, .7), (.01, .5)], [OLD2, OLD, TARN, TARN, DARK, DARK, DARK], m, 28, closed=False)
    for y in range(-30, 34, 2):                  # rows of dark windows on two decks
        for z in (DECK + 1.35, DECK + 4.35):
            for port in (True, False):
                if section(y)[1] < z + 1.2 or (port and abs(y - ENTRY_Y) < 2.2) or (y // 2) % 5 == 0 or min(abs(y - q) for q in (-34, -24.5, -11, 14, 28)) < .9:
                    continue
                v = v_at(y, z, port)
                m = skin.frame(u_of(y), v)
                if any((m.translation - c).length < r * 1.1 for c, r in holes):
                    continue
                m = m @ Matrix.Rotation(math.pi / 2, 4, "Z")
                for w, h, l, c_ in ((1.1, .75, .03, DARK), (.85, .5, .06, GLASS)):
                    f = bm.faces.new([bm.verts.new(m @ Vector((a * w / 2, b * h / 2, l))) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
                    f.material_index = c_
    for k in range(7):                           # bridge windows across the brow
        v = .25 + (k - 3) * .028
        m = skin.frame(u_of(-32.5), v)
        box(bm, m, (1.35, 1.7, .22), DARK, .05)
        box(bm, m, (1.05, 1.4, .30), GLASS)
    m = skin.frame(u_of(-6), .30)                # aerials: one dish still up, one mast snapped
    tube(bm, m @ Vector((0, 0, -.3)), m @ Vector((0, 0, 1.6)), .3, .2, OLD2, 10)
    revolve(bm, [(.2, 1.6), (2.0, 2.5), (2.1, 2.6), (2.0, 2.62), (.2, 1.8)], [OLD, TARN, TARN, OLD], m @ Matrix.Rotation(.6, 4, "X"), 22, closed=False)
    m = skin.frame(u_of(-14), .22)
    sweep(bm, [m @ Vector((0, 0, -.2)), m @ Vector((0, 0, 1.4)), m @ Vector((.1, .3, 1.8)), m @ Vector((.5, 1.4, 1.5)), m @ Vector((.6, 2.6, .5))], .09, TARN, 7)
    for s in (1, -1):                            # handrail to the way in
        pts = []
        for y in np.linspace(-29 if s < 0 else -28, -19.6, 9):
            v = v_at(y, DECK + 1.1)
            pts.append(body(u_of(y), v) + skin.normal(u_of(y), v) * .35)
        if s > 0:
            sweep(bm, pts, .05, TARN, 6)
            for p in pts[::2]:
                tube(bm, p, p - (p - Vector((0, p.y, p.z))).normalized() * .5, .035, .035, DARK, 6)
    p = body(u_of(ENTRY_Y), v_at(ENTRY_Y, DECK + EH + .75)) + skin.normal(u_of(ENTRY_Y), v_at(ENTRY_Y, DECK + EH + .75)) * .08
    box(bm, p, (.25, .7, .22), DARK, .05)
    box(bm, p + X * .10, (.12, .5, .12), AMBER)
    finish(bm, "Fittings", recalc=True)
    # the outer hatch, jammed half open on its rail
    bm = bmesh.new()
    skin.emit(bm, pick=["Entry"], mat=OLD)
    skin.emit(bm, pick=["Entry"], offset=-.12, mat=OLD2, grooves=False)
    skin.jamb(bm, "Entry", TARN, 0, -.12)
    hatch_n = skin.normal(u_of(ENTRY_Y), (v0 + v1) / 2)
    ob = finish(bm, "EntryHatch", recalc=False, loc=tuple(hatch_n * .30 + Vector((0, 1.62, 0))))
    empty("Entry_01", body(u_of(ENTRY_Y), (v0 + v1) / 2) * 1 + Vector((0, 0, 0)), (1, 0, 0))
    # collision: shell in slabs with the way in and the torn roof left open
    slabs = [(-44, -34), (-34, -24), (-24, -20.4), (-15.6, -7), (-7, 0), (0, 12), (12, 24), (24, 36)]
    vs_ = np.linspace(-.25, .75, 13)
    for k, (a, b) in enumerate(slabs + [(-20.4, -15.6)]):
        cuts = vs_
        if k == len(slabs):                      # beside the way in the slabs end exactly at its sill and lintel
            sill, lintel = v_at(ENTRY_Y, DECK - .03), v_at(ENTRY_Y, DECK + EH + .03)
            cuts = sorted([v for v in vs_ if not sill - .01 < v < lintel + .01] + [sill, lintel])
        for j, (va, vb) in enumerate(zip(cuts, cuts[1:])):
            vm = (va + vb) / 2
            mid_p = body(u_of((a + b) / 2), vm)
            if any((mid_p - c).length < r * .8 for c, r in holes):
                continue
            if k == len(slabs) and sill - 1e-6 <= va and vb <= lintel + 1e-6:
                continue
            q = []
            for y in (a, (a + b) / 2, b):
                for v in (va, vb):
                    y_ = min(max(y, Y0 + .3), Y1)
                    q += [body(u_of(y_), v), body(u_of(y_), v) - skin.normal(u_of(y_), v) * .8]
            convex(f"Collision_Hull_{k + 1:02d}_{j + 1:02d}", q)
    for k, (a, b) in enumerate(((ENTRY_Y - 2, ENTRY_Y - EW / 2), (ENTRY_Y + EW / 2, ENTRY_Y + 2.4))):
        solid(f"Collision_EntrySide_{k + 1}", (ex + .3, (a + b) / 2, DECK + 1.3), (.7, b - a, 3.0))
    for k, (m, s_) in enumerate(walls):
        solid(f"Collision_Wall_{k + 1:02d}", m.translation, s_, rot=m.to_quaternion())
    solid("Collision_Deck", (0, -2, DECK - .11), (13, 38, .22))
    solid("Collision_Table", c + Vector((0, 0, .39)), (1.3, 5.2, .78))
    for s in (1, -1):
        solid(f"Collision_Bed_{'P' if s > 0 else 'S'}", (s * 4.7, 5.6, DECK + .3), (1.0, 9.0, .6))
    for k in range(10):
        a, b = G1 + (G0 + 2 * math.pi - G1) * k / 10, G1 + (G0 + 2 * math.pi - G1) * (k + 1) / 10
        convex(f"Collision_Ring_{k + 1:02d}", [ring_mid(q) + Y * (y * CH(q)) + ring_out(q) * (r * 4.4) for q in (a, (a + b) / 2, b) for y, r in PROF])
    bpy.context.view_layer.update()              # can a suited person really walk from the hatch to the commons?
    tree = world_tree([o for o in root.children_recursive if o.type == "MESH" and not o.name.startswith("Collision") and o.name != "EntryHatch"])
    route = [Vector((ex + 1.6, ENTRY_Y, 0)), Vector((0, ENTRY_Y, 0)), Vector((0, COMMONS[0] - 1, 0)), Vector((0, COMMONS[0] + 1.3, 0)), Vector((2.2, 3.0, 0)), Vector((2.6, 11.5, 0))]
    tight = (9, None)
    for a, b in zip(route, route[1:]):
        for t in np.linspace(0, 1, 24):
            p = a.lerp(b, t)
            for h in (.6, 1.1, 1.6):
                q = p + Z * (DECK + h)
                hit = tree.find_nearest(q)
                tight = min(tight, (hit[3], tuple(round(k, 1) for k in q)))
    print("derelict: narrowest gap along the route from the hatch to the commons, measured from its middle:", tight)
    tidy(root, 6.0)
    export(root, os.path.join(HERE, "space", "derelict.glb"))
    MADE["derelict"] = root

# ================================================================ beacon
if "beacon" in PARTS:
    CLIPS.clear()
    new_root("Beacon")
    bm = bmesh.new()
    low = smooth([(.05, -6.6), (.35, -6.2), (.62, -5.2), (1.10, -3.9), (1.55, -2.7), (1.62, -1.9), (1.35, -1.3), (1.15, -1.1)], 4)
    revolve(bm, [(float(r), float(z)) for r, z in low], [BRONZE if z < -5.6 else BLUE if -2.55 < z < -2.0 else PEARL for _, z in low], Matrix(), 40, closed=False)
    high = smooth([(1.15, 1.7), (1.35, 1.9), (1.45, 2.4), (1.20, 3.2), (.72, 4.0), (.36, 4.7), (.16, 5.6), (.07, 6.7), (.02, 7.0)], 4)
    revolve(bm, [(float(r), float(z)) for r, z in high], [BRONZE if z > 4.9 else BLUE if 2.0 < z < 2.4 else PEARL for _, z in high], Matrix(), 40, closed=False)
    for z in (-1.1, 1.7):
        revolve(bm, [(.4, z - .12), (1.30, z - .12), (1.38, z), (1.30, z + .12), (.4, z + .12)], [BRONZE, BRONZE, BRONZE, BRONZE, DARK], Matrix(), 40)
    for k in range(3):                           # three swept ribs carry the head and shelter the light
        t = 2 * math.pi * k / 3 + math.pi / 2
        rows = []
        for r, z, w, d in smooth([(1.25, -3.2, .16, .10), (1.95, -2.1, .24, .15), (2.35, -.6, .22, .16), (2.40, .9, .20, .15), (2.0, 2.2, .20, .13), (1.10, 3.3, .13, .10)], 5):
            c, o = P(r, t, z), Vector((-math.sin(t), math.cos(t), 0))
            n = Vector((math.cos(t), math.sin(t), 0))
            rows.append([c + o * (w * math.cos(a)) + n * (d * math.sin(a)) for a in (2 * math.pi * q / 14 for q in range(14))])
        loft(bm, rows, PEARL)
        for z in (-1.0, 1.6):                    # ties to the rings
            tube(bm, P(1.3, t, z), P(2.32 if z < 0 else 2.2, t, z), .07, .07, BRONZE, 10)
        box(bm, Matrix.Translation(P(2.55, t, .15)) @ Matrix.Rotation(t, 4, "Z"), (.05, .16, 1.6), FIELD, .02)
        a = t + math.pi / 3                      # radiators lie flush between the ribs
        for q in range(4 if k != 1 else 0):      # the service step takes the third place
            r = curve([(-5.2, .62), (-3.9, 1.10), (-2.7, 1.55)], -3.9 + q * .3)
            m = Matrix.Translation(P(r - .02, a, -3.9 + q * .3)) @ Matrix.Rotation(a, 4, "Z") @ Matrix.Rotation(.34, 4, "Y")
            box(bm, m, (.05, .8, .18), HEAT, .015)
    for k in range(4):                           # small thrusters hold it in place
        t = math.pi / 4 + k * math.pi / 2
        for z, r in ((3.35, 1.10), (-4.6, .86)):
            c = P(r, t, z)
            box(bm, Matrix.Translation(c) @ Matrix.Rotation(t, 4, "Z"), (.22, .34, .30), SHADE, .05)
            tube(bm, P(r + .08, t, z), P(r + .24, t, z), .06, .09, BRONZE, 12)
    # service step on one side: footplate, rails and the panel a visitor uses
    F = Vector((0, -1, 0))
    c = Vector((0, -1.62, -2.75))
    box(bm, c + Vector((0, -.55, -.92)), (1.5, 1.14, .08), SHADE, .03)
    for x in np.arange(-.6, .7, .2):
        box(bm, c + Vector((x, -.55, -.87)), (.05, .98, .03), DARK)
    for s in (1, -1):
        sweep(bm, [c + Vector((s * .72, .25, -.95)), c + Vector((s * .72, -1.04, -.88)), c + Vector((s * .72, -1.06, .05)), c + Vector((s * .70, -.86, .18)), c + Vector((s * .62, .22, .22))], .028, BRONZE, 8)
        sweep(bm, [c + Vector((s * .5, .7, -1.7)), c + Vector((s * .6, -.3, -.98))], .05, SHADE, 8)
    m = Matrix.Translation(c + Vector((0, -.34, .32))) @ Matrix((X, Vector((0, .34, .94)), Vector((0, -.94, .34)))).transposed().to_4x4()
    box(bm, m @ Matrix.Translation((0, 0, -.27)), (.86, .62, .56), SHADE, .06)
    if DISPLAY is None:
        displays(1.6)
    screen(bm, m @ Matrix.Translation((-.12, .04, .016)), .46, .40, 6)
    screen(bm, m @ Matrix.Translation((.27, .04, .016)), .20, .40, 14, (0, 0, .5, 1))
    tube(bm, m @ Vector((.0, -.24, 0)), m @ Vector((.0, -.24, .05)), .045, .04, BRONZE, 14)
    box(bm, (0, 0, 7.05), (.10, .10, .10), WHITE)
    finish(bm, "Body", sharp=38)
    core = pivot("Light", (0, 0, .3))
    b = bmesh.new()
    revolve(b, [(.05, -1.25), (.55, -1.15), (.78, -.6), (.84, 0), (.78, .6), (.55, 1.15), (.05, 1.25)], FIELD, Matrix(), 32, closed=False)
    finish(b, "Light_Core", core)
    b = bmesh.new()
    GLOW = extra("Beacon glow", (.03, .16, 1), glow=1.4, alpha=.16)
    revolve(b, [(.62, -1.28), (1.02, -.7), (1.10, 0), (1.02, .7), (.62, 1.28)], GLOW, Matrix(), 32, closed=False)
    halo = finish(b, "Light_Halo", loc=(0, 0, .3))
    clip("Beacon_Pulse", core, "scale", [(1, (.62, .62, .94)), (14, (1.10, 1.10, 1.0)), (40, (.80, .80, .97)), (90, (.62, .62, .94))])
    clip("Beacon_Pulse", halo, "scale", [(1, (.72, .72, .92)), (16, (1.42, 1.42, 1.0)), (50, (.95, .95, .96)), (90, (.72, .72, .92))])
    for k, z in enumerate((-.55, .3, 1.15)):     # rings of light ride up and down the lantern
        b = bmesh.new()
        revolve(b, [(1.18, -.03), (1.23, 0), (1.18, .03), (1.13, 0)], FIELD, Matrix(), 40)
        r = finish(b, f"PulseRing_{k + 1}", loc=(0, 0, z))
        clip("Beacon_Pulse", r, "scale", [(1, (.8, .8, .8)), (10 + 8 * k, (.8, .8, .8)), (22 + 8 * k, (1.18, 1.18, 1.6)), (60, (.8, .8, .8)), (90, (.8, .8, .8))])
    empty("Interact_01", c + Vector((0, -.80, -.88)), (0, 1, 0))
    convex("Collision_Low", [P(r, t, z) for r, z in ((.3, -6.5), (1.6, -2.6), (1.4, -1.0)) for t in np.linspace(0, 6.28, 11)])
    convex("Collision_Lantern", [P(r, t, z) for r, z in ((2.3, -1.6), (2.55, 0), (2.5, 1.2), (2.2, 2.1)) for t in np.linspace(0, 6.28, 11)])
    convex("Collision_High", [P(r, t, z) for r, z in ((1.9, 2.2), (.8, 4.0), (.1, 7)) for t in np.linspace(0, 6.28, 11)])
    solid("Collision_Step", c + Vector((0, -.55, -.92)), (1.5, 1.14, .1))
    solid("Trigger_01", c + Vector((0, -1.1, 0)), (2.4, 2.4, 2.6))
    tidy(root, 1.0)
    export(root, os.path.join(HERE, "space", "beacon.glb"))
    MADE["beacon"] = root

# ================================================================ satellites
if "satellites" in PARTS:
    if DISPLAY is None:
        displays(1.6)
    CLIPS.clear()
    new_root("Satellite_A")                      # relay: carries everyone's calls home
    bm = bmesh.new()
    bus = smooth([(.15, -3.2), (.55, -3.0), (.95, -2.2), (1.05, -1.0), (1.05, .6), (.90, 1.3), (.55, 1.7), (.4, 1.8)], 4)
    revolve(bm, [(float(r), float(z)) for r, z in bus], [BRONZE if z < -2.8 else BLUE if -.35 < z < .05 else PEARL for _, z in bus], Matrix(), 36, closed=False)
    for k in range(6):
        t = k * math.pi / 3
        for q in range(5):
            m = Matrix.Translation(P(1.055 if q else 1.045, t, -2.0 + q * .26 + .05)) @ Matrix.Rotation(t, 4, "Z")
            if k % 2 == 0:
                box(bm, m, (.06, .62, .16), HEAT, .015)
        if k % 2:
            m = Matrix.Translation(P(1.05, t, -1.2)) @ Matrix.Rotation(t, 4, "Z")
            box(bm, m, (.08, .55, .9), SHADE, .03)
            box(bm, m @ Matrix.Translation((.045, 0, .28)), (.03, .3, .06), FIELD)
            for z in (-.38, .1):
                tube(bm, m @ Vector((.02, .2, z)), m @ Vector((.06, .2, z)), .03, .03, DARK, 8)
    for z in (-2.35, .75):
        r = curve([(-3, .55), (-2.2, .95), (-1, 1.05), (.6, 1.05), (1.3, .9)], z)
        revolve(bm, [(r, z - .06), (r + .06, z - .03), (r + .06, z + .03), (r, z + .06)], BRONZE, Matrix(), 36)
    for k in range(3):                           # arms for the three smaller dishes
        t = k * 2 * math.pi / 3 + .4
        sweep(bm, smooth([P(.9, t, .3), P(2.0, t, .15), P(3.1, t, -.35), P(3.6, t, -.9)], 4), lambda u: .11 - .03 * u, SHADE, 10)
        m = Matrix.Translation(P(3.62, t, -.95)) @ Matrix.Rotation(t, 4, "Z") @ Matrix.Rotation(math.radians(100), 4, "Y")
        revolve(bm, [(.12, -.02), (.55, .12), (.88, .36), (.92, .38), (.88, .41), (.52, .17), (.10, .05)], [PALE, PALE, BRONZE, BRONZE, SHADE, SHADE], m, 24, closed=False)
        tube(bm, m @ Vector((0, 0, 0)), m @ Vector((0, 0, .55)), .025, .02, BRONZE, 6)
        ball(bm, m @ Matrix.Translation((0, 0, .56)), (.07, .07, .07), DARK, 10)
        ball(bm, P(3.6, t, -.92), (.17, .17, .17), BRONZE, 12)
    for k in range(4):
        t = k * math.pi / 2 + math.pi / 4
        box(bm, Matrix.Translation(P(.80, t, -2.62)) @ Matrix.Rotation(t, 4, "Z"), (.18, .26, .22), SHADE, .04)
        tube(bm, P(.86, t, -2.62), P(1.02, t, -2.62), .045, .07, BRONZE, 10)
    box(bm, P(1.10, .1, .35), (.08, .16, .10), RED)
    box(bm, P(1.10, .1 + math.pi, .35), (.08, .16, .10), GREEN)
    finish(bm, "Bus", sharp=38)
    dish = pivot("MainDish", (0, 0, 1.75))
    bm = bmesh.new()
    revolve(bm, [(.42, 0), (.42, .30), (.30, .42), (.22, .62)], [BRONZE, SHADE, SHADE], Matrix(), 28, closed=False)
    tilt = Matrix.Translation((0, 0, .75)) @ Matrix.Rotation(math.radians(38), 4, "X")
    ball(bm, (0, 0, .75), (.36, .36, .36), SHADE, 18)
    prof = [(.25, .22), (1.2, .42), (2.2, .92), (3.0, 1.62), (3.32, 2.0), (3.40, 2.04), (3.34, 2.10), (2.95, 1.76), (2.15, 1.06), (1.15, .56), (.10, .36)]
    revolve(bm, prof, [PEARL, PEARL, PEARL, BLUE, BRONZE, BRONZE, PALE, PALE, PALE, SHADE], tilt, 48, closed=False)
    for k in range(12):                          # ribs behind the dish
        t = k * math.pi / 6
        rows = []
        for r, z in prof[:5]:
            c, o = tilt @ P(r, t, z - .02), tilt.to_3x3() @ Vector((-math.sin(t), math.cos(t), 0))
            n = tilt.to_3x3() @ Vector((math.cos(t) * .5, math.sin(t) * .5, -.86))
            rows.append([c + o * .035, c + o * .02 + n * (.16 - .03 * r), c - o * .02 + n * (.16 - .03 * r), c - o * .035])
        loft(bm, rows, SHADE)
    for k in range(3):
        t = k * 2 * math.pi / 3 + .5
        sweep(bm, [tilt @ P(1.9, t, .80), tilt @ P(.18, t, 2.75)], .035, BRONZE, 7)
    revolve(bm, [(.05, 2.55), (.26, 2.62), (.30, 2.78), (.22, 3.0), (.05, 3.08)], [DARK, SHADE, SHADE, BRONZE], tilt, 20, closed=False)
    tube(bm, tilt @ Vector((0, 0, 2.50)), tilt @ Vector((0, 0, 2.60)), .12, .16, FIELD, 16)
    finish(bm, "MainDish_Mesh", dish, sharp=38)
    clip("Dish_Turn", dish, "rotation_euler", [(1, (0, 0, 0)), (120, (0, 0, math.pi)), (240, (0, 0, 2 * math.pi))], linear=True)
    convex("Collision_Bus", [P(r, t, z) for r, z in ((.3, -3.2), (1.1, -2), (1.1, .8), (.5, 1.8)) for t in np.linspace(0, 6.28, 10)])
    convex("Collision_Dish", [tilt @ P(r, t, z) for r, z in ((.3, .1), (2.2, .75), (3.4, 2.05), (.2, 3.0)) for t in np.linspace(0, 6.28, 12)], dish)
    for k in range(3):
        t = k * 2 * math.pi / 3 + .4
        solid(f"Collision_Arm_{k + 1}", P(2.6, t, -.4), (2.4, 1.0, 1.6), rot=Matrix.Rotation(t, 3, "Z").to_quaternion())
    tidy(root, 1.0)
    export(root, os.path.join(HERE, "space", "satellite_a.glb"))
    MADE["satellite_a"] = root

    CLIPS.clear()
    new_root("Satellite_B")                      # survey telescope: watches weather, ice and the sky, bow (-Y) is the open end
    bm = bmesh.new()
    AX = Matrix.Rotation(math.pi / 2, 4, "X")     # Z of the profile runs towards -Y
    SEG = 44
    prof = smooth([(1.05, -4.6), (1.42, -3.9), (1.55, -2.6), (1.55, -.8), (1.42, .2), (1.38, 1.6), (1.40, 3.4)], 3)
    revolve(bm, [(float(r), float(z)) for r, z in prof], [BLUE if -1.7 < z < -1.0 else SHADE if z < -3.3 else PEARL for _, z in prof], AX, SEG, closed=False)
    slant = lambda t: 4.9 - 1.15 * math.sin(t)    # the shade is cut at an angle, long side up
    TT = [2 * math.pi * k / SEG for k in range(SEG)]
    ringp = lambda r, f: [AX @ Vector((r * math.cos(t), -r * math.sin(t), f(t))) for t in TT]
    loft(bm, [ringp(1.40, lambda t: 3.4), ringp(1.46, lambda t: slant(t) - .12), ringp(1.49, lambda t: slant(t)), ringp(1.42, lambda t: slant(t) + .04), ringp(1.36, lambda t: slant(t) - .1),
              ringp(1.26, lambda t: 1.0), ringp(1.20, lambda t: -1.2)], lambda i, k: (PEARL, BRONZE, BRONZE, DARK, DARK, DARK)[i], cap=False)
    revolve(bm, [(1.20, -1.2), (1.0, -1.28), (.6, -1.36), (.30, -1.39), (.02, -1.39)], [BRONZE, GLASS, GLASS, DARK], AX, SEG, closed=False)      # main mirror
    MIRROR = extra("Mirror", (.62, .55, .42), 1.0, .06)
    revolve(bm, [(1.08, -1.20), (.6, -1.31), (.30, -1.34)], MIRROR, AX, SEG, closed=False)
    tube(bm, AX @ Vector((0, 0, 2.55)), AX @ Vector((0, 0, 2.95)), .30, .22, SHADE, 20)      # second mirror on four vanes
    for k in range(4):
        t = k * math.pi / 2 + math.pi / 4
        box(bm, AX @ Matrix.Translation(P(.78, t, 2.75)) @ Matrix.Rotation(t, 4, "Z"), (1.05, .035, .22), DARK)
    for z in (-2.9, -.55, 1.7):
        r = float(np.interp(z, [q[1] for q in prof], [q[0] for q in prof]))
        revolve(bm, [(r, z - .10), (r + .08, z - .06), (r + .08, z + .06), (r, z + .10)], BRONZE, AX, SEG)
    revolve(bm, [(1.05, -4.6), (.95, -4.75), (.62, -4.8), (.55, -5.4), (.62, -5.5), (.62, -6.3), (.40, -6.7), (.02, -6.75)], [SHADE, DARK, BRONZE, SHADE, HEAT, BRONZE, DARK], AX, 32, closed=False)    # reactor at the far end
    for k in range(8):
        t = k * math.pi / 4
        box(bm, AX @ Matrix.Translation(P(.66, t, -5.9)) @ Matrix.Rotation(t, 4, "Z"), (.10, .10, .74), DARK, .02)
    for k, t in enumerate((.0, math.pi)):        # instrument saddles low on both sides, sampling booms folded out from them
        s = 1 if k == 0 else -1
        m = Matrix.Translation((s * 1.66, .9, -.15))
        ball(bm, m, (.34, 1.25, .52), PEARL, 22)
        for y, r in ((-.75, .16), (-.25, .22), (.35, .16)):
            tube(bm, m @ Vector((s * .08, y, -.28)), m @ Vector((s * .20, y, -.56)), r, r * .92, DARK, 18)
            tube(bm, m @ Vector((s * .19, y, -.535)), m @ Vector((s * .205, y, -.575)), r * .75, r * .72, GLASS, 18)
        sweep(bm, smooth([m @ Vector((s * .2, .6, .1)), m @ Vector((s * 1.4, .9, .3)), m @ Vector((s * 3.0, 1.1, .35))], 4), lambda u: .07 - .03 * u, SHADE, 8)
        for q in (1.9, 2.55, 3.0):
            c = m @ Vector((s * q, .9 + (q - 1.4) * .13, .33))
            tube(bm, c - Vector((s * .10, 0, 0)), c + Vector((s * .10, 0, 0)), .13, .13, BRONZE, 14)
    m = Matrix.Translation((0, 2.4, 1.55))       # link home and a serviceable panel on top
    tube(bm, m @ Vector((0, 0, -.2)), m @ Vector((0, 0, .5)), .12, .09, SHADE, 12)
    md = m @ Matrix.Translation((0, 0, .5)) @ Matrix.Rotation(-.5, 4, "X")
    revolve(bm, [(.10, 0), (.5, .10), (.86, .34), (.90, .37), (.85, .39), (.46, .16), (.05, .06)], [PALE, PALE, BRONZE, BRONZE, SHADE, SHADE], md, 26, closed=False)
    tube(bm, md @ Vector((0, 0, 0)), md @ Vector((0, 0, .6)), .022, .018, BRONZE, 6)
    ball(bm, md @ Matrix.Translation((0, 0, .61)), (.06, .06, .06), DARK, 10)
    for x in (-.55, .55):                        # grab rails for whoever comes to repair it
        sweep(bm, [(x, 1.55, 1.40), (x * 1.04, 1.5, 1.60), (x * 1.04, -.55, 1.60), (x, -.6, 1.40)], .03, BRONZE, 8)
    for k in range(4):
        t = k * math.pi / 2 + math.pi / 4
        for z in (-4.15, 2.3):
            r = 1.36 if z < 0 else 1.40
            box(bm, AX @ Matrix.Translation(P(r + .04, t, z)) @ Matrix.Rotation(t, 4, "Z"), (.18, .28, .36), SHADE, .05)
            tube(bm, AX @ P(r + .10, t, z), AX @ P(r + .28, t, z), .05, .085, BRONZE, 10)
    box(bm, (1.62, 2.2, .2), (.08, .16, .10), RED)
    box(bm, (-1.62, 2.2, .2), (.08, .16, .10), GREEN)
    finish(bm, "Telescope", sharp=38)
    lid = pivot("Cover", (0, -(4.9 + 1.15) - .06, 1.52))
    bm = bmesh.new()
    n_ = Vector((0, -math.cos(math.atan(1.15 / 1.45)), -math.sin(math.atan(1.15 / 1.45))))
    rim = [Vector((1.50 * math.cos(t), -(4.9 + 1.15 * math.sin(t)) - .08, 1.50 * math.sin(t))) - lid.location for t in TT]
    rim2 = [p * 1.0 + n_ * .10 for p in rim]
    loft(bm, [rim, rim2], BRONZE)
    inner_c = sum(rim2, Vector()) / len(rim2)
    loft(bm, [[p.lerp(inner_c, .10) + n_ * .0 for p in rim2], [p.lerp(inner_c, .18) + n_ * .10 for p in rim2], [p.lerp(inner_c, .72) + n_ * .15 for p in rim2]], PEARL)
    tube(bm, (-.35, -.02, .02), (.35, -.02, .02), .06, .06, BRONZE, 12)
    finish(bm, "Cover_Panel", lid)
    solid("Collision_Cover", inner_c, (3.0, 1.4, 3.0), lid)
    clip("Cover_Open", lid, "rotation_euler", [(1, (0, 0, 0)), (50, (math.radians(-175), 0, 0))])
    empty("Sensor", (0, -5.0, 0))
    convex("Collision_Tube", [Vector((r * math.cos(t), y, r * math.sin(t))) for y, r in ((-5.0, 1.45), (0, 1.5), (2.6, 1.55), (4.6, 1.05)) for t in np.linspace(0, 6.28, 11)])
    convex("Collision_Reactor", [Vector((r * math.cos(t), y, r * math.sin(t))) for y, r in ((4.6, .8), (6.7, .5)) for t in np.linspace(0, 6.28, 9)])
    for s in (1, -1):
        solid(f"Collision_Boom_{'P' if s > 0 else 'S'}", (s * 3.0, 1.8, .15), (3.4, .5, .5))
    tidy(root, 1.0)
    export(root, os.path.join(HERE, "space", "satellite_b.glb"))
    MADE["satellite_b"] = root

# ================================================================ pictures
suns = space(1.0)
camera(bloom=.35)
scene.eevee.shadow_pool_size = "1024"


def only(*names):
    for k, top in MADE.items():
        for o in top.children_recursive:
            o.hide_render = k not in names or o.name.startswith(("Collision", "Trigger"))


if "derelict" in MADE:
    only("derelict")
    for p, e in (((0, -18.5, 1.3), 60), ((0, -8, 1.3), 60), ((4.0, -18, 1.3), 90), ((3, 21, 2), 600), ((-2, 9, 3.4), 520), ((3.5, 1.5, 3.2), 260)):
        light("POINT", p, e, (1, .62, .32), size=.3)
    shot("33_derelict", (62, -76, 34), (-1, -2, .5), 45)
    shot("33_derelict_entry", (24, -31, 5), (6, -16.5, .6), 34)
    if wanted("33_derelict_inside"):
        eva, parts = bring(os.path.join(HERE, "human_eva.glb"), "Suit", Matrix.Translation((1.9, 2.6, -1.0)) @ Matrix.Rotation(math.radians(160), 4, "Z"))
        shot("33_derelict_inside", (-3.4, -.7, 1.15), (1.6, 8, .7), 17)
        for o in parts:
            o.hide_render = True
if "beacon" in MADE:
    only("beacon")
    CL = 0
    for ob in MADE["beacon"].children_recursive:
        if ob.name in ("Light",):
            ob.scale = (1.0, 1.0, 1.0)
        elif ob.name == "Light_Halo":
            ob.scale = (1.25, 1.25, 1.0)
        elif ob.name.startswith("PulseRing"):
            ob.scale = (1.1, 1.1, 1.3)
    glow = light("POINT", (0, 0, .3), 700, (.10, .25, 1), size=.8)
    shot("34_beacon", (11.5, -23.5, 4.0), (0, 0, .35), 36)
    shot("34_beacon_panel", (2.3, -5.6, -1.0), (0, -1.9, -2.75), 38)
    glow.data.energy = 0
if "satellite_a" in MADE:
    only("satellite_a", "satellite_b")
    a, b = MADE["satellite_a"], MADE["satellite_b"]
    a.location = (-5.2, 0, .4)
    a.rotation_euler = (math.radians(10), math.radians(-14), math.radians(10))
    b.location = (6.2, 2.4, -.3)
    b.rotation_euler = (math.radians(4), math.radians(8), math.radians(-28))
    pose("Cover_Open")
    shot("35_satellites", (1.5, -29, 5.0), (.7, 0, .9), 42)
    only("satellite_a")
    shot("35_satellites_relay", (-9.5, -15.5, 1.5), (-5.2, 0, 1.9), 29)
    only("satellite_b")
    shot("35_satellites_survey", (-11, -12.5, 6.5), (4.6, -.8, 1.0), 38)
print("DONE")
