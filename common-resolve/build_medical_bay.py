"""Builds the medical bay of the Common Resolve as a walkable room, true to scale.

Run through the queue:  python ..\\tools\\run_blender.py build_medical_bay.py [draft] [views=64,65] [norender]

Six ward beds and one in the closed care room serve 310 people, with a wide low bed for visitors of other shapes, a treatment
bed under a travelling scanner, and a chair for a friend beside every ward bed.
Origin on the floor in the middle of the room, forward along -Y, metres. Ship position: see SHIP_AT below.
Writes common_resolve_medical_bay.blend, common_resolve_medical_bay.glb and renders 64 and 65.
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


# ================================================================ the room and where it lies
SHIP_AT = Vector((21, -47, 0))                   # port side, on the middle deck between the bridge and the commons
A, B = 8.0, 6.5                                  # half width and half length
new_root("CommonResolveMedicalBay")
displays(1.2)
CLOTH = extra("Seat cloth", (.030, .055, .10), 0, .8)
WOOD = extra("Warm composite", (.21, .105, .052), 0, .5)
LEAF = extra("Leaves", (.045, .16, .040), 0, .65)
DECK = extra("Deck covering", (.20, .20, .19), 0, .75)
LINEN = extra("Linen", (.62, .60, .55), 0, .85)
BLANKET = extra("Blanket", (.10, .24, .28), 0, .9)
SKYLIT = extra("Daylight panel", (.55, .74, .95), glow=.9)
KEYS = (0, .24, .32, .60, .80, 1.0)
INSET, HEIGHT = (0, 0, 0, .05, .30, 1.1), (0, .96, 1.10, 2.15, 2.85, 3.10)


def plan(v):
    c, s = math.cos(2 * math.pi * v), math.sin(2 * math.pi * v)
    rho = (abs(c) ** 5 + abs(s) ** 5) ** (-1 / 5)
    return Vector((A * c * rho, B * s * rho, 0))


def wall(u, v):
    p = plan(v % 1.0)
    q = p * (1 - curve(list(zip(KEYS, INSET)), u) / p.length)
    return Vector((q.x, q.y, curve(list(zip(KEYS, HEIGHT)), u)))


VS = np.linspace(0, 1, 2001)                     # equal steps round the room, so the corners stay round
RIM = np.array([plan(v)[:2] for v in VS])
ARC = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(RIM, axis=0), axis=1))])
turn_at = lambda s_: float(np.interp(s_, ARC, VS))
near = lambda x, y: float(VS[np.argmin(np.hypot(RIM[:, 0] - x, RIM[:, 1] - y))])
u_at = lambda z: float(np.interp(z, HEIGHT, KEYS))
room = Skin(wall, [0, .08, .16, .24, .28, .32, .39, .46, .53, .60, .67, .74, .80, .86, .92, 1.0],
            [round(turn_at(a), 5) for a in np.linspace(0, ARC[-1], 73)], 12, lambda u, v: BLUE if u < .235 else PALE, thick=.25, sign=1)
if room.normal(.1, .02).x < 0:
    room.sign = -1
DOOR_W, DOOR_H = 1.8, 2.15
super_ = lambda n, e: [(math.copysign(abs(math.cos(t)) ** (2 / e), math.cos(t)), math.copysign(abs(math.sin(t)) ** (2 / e), math.sin(t))) for t in np.linspace(0, 2 * math.pi, n, endpoint=False)]
room.area("Door", even([(u_at(.02 + DOOR_H / 2 * (1 + p)), near(q * DOOR_W / 2, B)) for p, q in super_(200, 12)], 32), None)
room.band("Cove", .925, .965, LIT)
room.ring(.245, .035, .015, BRONZE)
for x, y in ((8, 4.6), (8, 2.0), (8, -.45), (8, -2.8), (-8, 4.5), (-8, 2.2), (-8, 0), (2.4, -6.5), (-2.9, -6.5)):
    room.seam([(u, near(x, y)) for u in np.linspace(.26, .90, 9)], .03, .015)
room.solve()
bm = bmesh.new()
room.emit(bm)
room.jamb(bm, "Door", BRONZE, 0, .25)
room.trim(bm, "Door", BRONZE, .05, .035, 6)
for v in bm.verts:                               # the frame runs flat over the threshold, so nobody trips
    if abs(v.co.x) < DOOR_W / 2 + .02 and v.co.y > B - .7 and -.10 < v.co.z < .11:
        v.co.z = .004
ends = [wall(1.0, v) for v in room.vs[:-1]]
loft(bm, [[Vector((p.x * (1 - t), p.y * (1 - t), z)) for p in ends] for t, z in ((0, 3.10), (.20, 3.18), (.36, 3.20), (.365, 3.27), (.42, 3.27), (.425, 3.20), (.7, 3.22), (.97, 3.22))],
     lambda i, k: (PALE, PALE, BRONZE, LIT, BRONZE, PALE, PALE)[i], cap=True)
finish(bm, "Walls", recalc=False, sharp=40)
bm = bmesh.new()
bm.faces.new([bm.verts.new(plan(turn_at(a))) for a in np.linspace(0, ARC[-1], 72, endpoint=False)]).material_index = DECK
revolve(bm, [(2.68, .003), (2.62, .003)], BRONZE, Matrix.Translation((0, 1.2, 0)), 48, closed=False)       # a quiet ring in the floor round the medics' desk
finish(bm, "Floor", recalc=False)
for s in (1, -1):
    p = pivot(f"Door_01_{'P' if s > 0 else 'S'}", (0, B + .12, 0))
    b = bmesh.new()
    box(b, (s * DOOR_W / 4, 0, DOOR_H / 2 + .02), (DOOR_W / 2 + .01, .09, DOOR_H + .04), PALE, .02)
    box(b, (s * DOOR_W / 4, -.05, 1.40), (.40, .03, .75), SHADE, .012)
    box(b, (s * DOOR_W / 4, -.062, 1.40), (.28, .03, .60), GLASS, .012)
    box(b, (s * DOOR_W / 4, -.05, .48), (DOOR_W / 2 - .14, .03, .06), BLUE, .01)
    box(b, (s * .10, -.065, 1.02), (.035, .05, .34), BRONZE, .012)
    finish(b, p.name + "_Leaf", p)
    solid(f"Collision_{p.name}", (s * DOOR_W / 4, 0, DOOR_H / 2), (DOOR_W / 2, .12, DOOR_H), p)
    clip("Door_01_Open", p, "location", [(1, (0, B + .12, 0)), (24, (s * (DOOR_W / 2 - .02), B + .12, 0))])
bm = bmesh.new()                                 # a finished stretch of corridor behind the door
prof = [(-1.25, 0), (-1.35, .5), (-1.35, 1.7), (-1.05, 2.25), (-.5, 2.42), (.5, 2.42), (1.05, 2.25), (1.35, 1.7), (1.35, .5), (1.25, 0)]
loft(bm, [[Vector((x, y, z)) for x, z in prof] for y in (B + .2, B + 1.2, B + 2.0, B + 3.0)], lambda i, k: (BLUE, PALE, PALE, PALE, LIT if i == 1 else PALE, PALE, PALE, PALE, BLUE, DECK)[k], cap=False)
bm.faces.new([bm.verts.new(Vector((x, B + 3.0, z))) for x, z in prof]).material_index = SHADE
finish(bm, "Corridor", recalc=False)


# ================================================================ beds
def bed(b, m, wide=.92, long=2.10, top=.62):
    """Ward bed. Head towards +Y of m, feet towards -Y; the mattress top lies at `top`."""
    out = lambda w, l, z: [m @ Vector((w / 2 * p, l / 2 * q, z)) for p, q in super_(28, 6)]
    loft(b, [out(.42, 1.2, 0), out(.42, 1.2, .06), out(.34, 1.0, .10), out(.34, 1.0, .30), out(wide - .10, long - .14, top - .24), out(wide, long, top - .19)], SHADE)
    loft(b, [out(wide + .02, long + .02, top - .20), out(wide + .05, long + .05, top - .17), out(wide + .02, long + .02, top - .13)], WOOD)
    loft(b, [out(wide - .03, long - .03, top - .14), out(wide, long, top - .09), out(wide - .01, long - .01, top - .02), out(wide - .09, long - .09, top)], LINEN)


def pillow(b, m, w=.58, l=.36, h=.10):
    loft(b, [[m @ Vector((w / 2 * p * k, l / 2 * q * k, z)) for p, q in super_(24, 3.4)] for k, z in ((.80, 0), (.98, h * .35), (.96, h * .62), (.68, h))], LINEN)


def cover(b, m, wide=.92, y0=-1.0, y1=.12, top=.62):
    """Blanket, turned back at the chest and hanging over both sides."""
    side = [(-wide / 2 - .035, top - .17), (-wide / 2 - .03, top - .02), (-wide / 2 + .06, top + .022), (0, top + .03), (wide / 2 - .06, top + .022), (wide / 2 + .03, top - .02), (wide / 2 + .035, top - .17)]
    under = [(x * .96, z - .018) for x, z in reversed(side)]
    loft(b, [[m @ Vector((x, y, z + lift)) for x, z in side + under] for y, lift in ((y0 - .03, -.03), (y0 + .06, 0), (y1 - .22, 0), (y1 - .20, .014), (y1, .012))], lambda i, k: LINEN if i == 3 else BLANKET)


WARD = [(6.62, y) for y in (-4.05, -1.62, .78, 3.25)] + [(-6.62, y) for y in (1.05, 3.35)]
first = None
head_wall = bmesh.new()
for n, (x, y) in enumerate(WARD, 1):             # heads to the wall, so people see the room and each other
    s = 1 if x > 0 else -1
    rot = (0, 0, math.radians(-90 * s))
    if first is None:
        b = bmesh.new()
        bed(b, Matrix())
        pillow(b, Matrix.Translation((0, .78, .61)))
        cover(b, Matrix())
        first = finish(b, "Bed_01_Frame", loc=(x, y, 0), rot=rot)
    else:
        instance(first, f"Bed_{n:02d}_Frame", (x, y, 0), rot)
    empty(f"Bed_{n:02d}", (x, y, .62), (-s, 0, 0))
    f = Matrix.Translation((s * (A - .02), y, 1.45)) @ Matrix((Vector((0, s, 0)), Z, Vector((-s, 0, 0)))).transposed().to_4x4()
    outline = [(1.02 * p, .52 * q) for p, q in super_(36, 5)]             # padded panel at the head, with readings, a lamp and a shelf
    loft(head_wall, [[f @ Vector((p * k, q * k, z)) for p, q in outline] for k, z in ((1, -.10), (1, .05), (.96, .08))], WOOD)
    loft(head_wall, [[f @ Vector((p * .88, q * .82, z)) for p, q in outline] for z in (.07, .095)], PEARL)
    screen(head_wall, f @ Matrix.Translation((-.42, .10, .10)), .72, .44, 6 if n % 2 else 2, (0, .2, 1, .8))
    screen(head_wall, f @ Matrix.Translation((.22, .14, .10)), .34, .34, 14, (0, 0, .5, .5))
    box(head_wall, f @ Matrix.Translation((0, -.27, .15)), (1.66, .035, .16), WOOD, .01)
    box(head_wall, f @ Matrix.Translation((.62, .16, .12)), (.24, .42, .05), LIT, .012)
    tube(head_wall, f @ Vector((.62, -.25, .17)), f @ Vector((.62, -.14, .17)), .03, .035, BLUE, 14)       # a cup
finish(head_wall, "BedsideWalls")
CHAIRS = [(s * 6.75, y, s) for s, y in ((1, -2.83), (1, -.42), (1, 2.02), (1, 4.45), (-1, 2.2), (-1, .02))]


def easy_chair(b):
    """A soft low chair, facing -Y."""
    shell = smooth([(-.33, .40, .60), (-.31, .44, .62), (0, .41, .62), (.20, .42, .62), (.29, .60, .60), (.36, .86, .54), (.40, .98, .42)], 2)
    for off, mat, wide in ((0, CLOTH, 0), (.07, WOOD, .05)):
        rows = []
        for i, (yy, zz, ww) in enumerate(shell):
            p, q = shell[max(i - 1, 0)], shell[min(i + 1, len(shell) - 1)]
            t = Vector((0, q[0] - p[0], q[1] - p[1])).normalized()
            nn = Vector((0, t.z, -t.y))
            rows.append([Vector((px * (ww + wide) / 2, yy, zz)) + nn * (off + d) for px, d in ((-1, 0), (0, .015), (1, 0), (1, .06), (-1, .06))])
        loft(b, rows, mat)
    for s in (1, -1):
        sweep(b, smooth([Vector((s * .33, .30, .02)), Vector((s * .34, .33, .56)), Vector((s * .34, .22, .63)), Vector((s * .34, -.20, .61)), Vector((s * .34, -.30, .50)), Vector((s * .33, -.32, .02))], 3), .020, WOOD, 6)


chair = None
for n, (x, y, s) in enumerate(CHAIRS, 1):
    rot = (0, 0, math.radians(-90 * s))
    if chair is None:
        b = bmesh.new()
        easy_chair(b)
        chair = finish(b, "FriendChair_01", loc=(x, y, 0), rot=rot)
    else:
        instance(chair, f"FriendChair_{n:02d}", (x, y, 0), rot)
    empty(f"Friend_{n:02d}", (x, y, 0), (-s, 0, 0))

# ================================================================ treatment bed and scanner
TB = Vector((-.55, -3.35, 0))
TOP = .86
bm = bmesh.new()
bed(bm, Matrix.Translation(TB), .78, 2.12, TOP)
pillow(bm, Matrix.Translation(TB + Vector((0, .84, TOP - .01))), .50, .30, .07)
for s in (1, -1):                                # rails for the scanner
    box(bm, TB + Vector((s * .70, 0, .09)), (.12, 2.9, .10), PEARL, .02)
    box(bm, TB + Vector((s * .70, 0, .145)), (.04, 2.8, .02), BRONZE)
    box(bm, TB + Vector((s * .70, 0, .02)), (.22, 3.0, .04), DARK, .01)
finish(bm, "TreatmentBed")
p0, p1 = TB + Vector((0, 1.22, 0)), TB + Vector((0, -1.22, 0))
scan = pivot("Scanner", p0)
half = [(.70, .15), (.70, .5), (.72, .9)] + [(.72 * math.cos(a), .90 + .80 * math.sin(a)) for a in np.linspace(.25, math.pi / 2, 8)]
path = half + [(-x, z) for x, z in half[-2::-1]]
rows = []
for i, (x, z) in enumerate(path):
    p, q = path[max(i - 1, 0)], path[min(i + 1, len(path) - 1)]
    t = Vector((q[0] - p[0], 0, q[1] - p[1])).normalized()
    o = Vector((t.z, 0, -t.x))
    c = Vector((x, 0, z))
    rows.append([c - o * .05 - Y * .09, c + o * .05 - Y * .13, c + o * .09, c + o * .05 + Y * .13, c - o * .05 + Y * .09])
b = bmesh.new()
loft(b, rows, lambda i, k: DARK if k == 4 else PEARL)
finish(b, "Scanner_Arch", scan)
b = bmesh.new()
rows = []
for x, z in path[2:-2]:
    c = Vector((x, 0, z)) - Vector((x, 0, z - .9)).normalized() * .062
    rows.append([c + Y * w for w in (-.025, .025)])
loft(b, rows, FIELD, closed=False, cap=False)
finish(b, "Scanner_Light", scan, recalc=False)
clip("Scanner_Sweep", scan, "location", [(1, tuple(p0)), (10, tuple(p0)), (100, tuple(p1)), (115, tuple(p1)), (170, tuple(p0))])
bm = bmesh.new()                                 # readings on a stand, and lamps on ceiling arms here and in the care room
S = TB + Vector((-1.35, .55, 0))
tube(bm, S, S + Z * .03, .24, .22, DARK, 24)
tube(bm, S + Z * .03, S + Z * 1.12, .03, .025, BRONZE, 12)
m = Matrix.Translation(S + Z * 1.36) @ Matrix.Rotation(math.radians(80), 4, "Z") @ Matrix.Rotation(math.radians(78), 4, "X")
box(bm, m @ Matrix.Translation((0, 0, -.025)), (.82, .52, .05), PEARL, .02)
screen(bm, m @ Matrix.Translation((0, 0, .003)), .74, .44, 7, (0, .2, 1, .8))
for c, r in ((TB + Vector((.95, .25, 2.22)), .30), (Vector((-5.75, -3.85, 2.25)), .34)):
    sweep(bm, smooth([c + Vector((.5, .3, .95)), c + Vector((.5, .3, .5)), c + Vector((.2, .15, .28)), c + Z * .08], 5), .03, PEARL, 8)
    revolve(bm, [(0, .08), (r * .7, .07), (r, .02), (r, -.02), (r * .9, -.03), (0, -.03)], [PEARL, PEARL, PEARL, BRONZE, LIT], Matrix.Translation(c), 28, closed=False)
finish(bm, "LampsAndReadings")

# ================================================================ wide low bed for visitors of other shapes
VB = Vector((3.35, -4.75, 0))
bm = bmesh.new()
out = lambda w, l, z: [VB + Vector((w / 2 * p, l / 2 * q, z)) for p, q in super_(40, 4)]
loft(bm, [out(1.9, 1.3, 0), out(1.9, 1.3, .10), out(2.3, 1.7, .18), out(2.36, 1.76, .24)], SHADE)
loft(bm, [out(2.40, 1.80, .22), out(2.44, 1.84, .26), out(2.40, 1.80, .30)], WOOD)
loft(bm, [out(2.36, 1.76, .29), out(2.38, 1.78, .36), out(2.30, 1.70, .43), out(1.9, 1.3, .385), out(.6, .4, .37)], LINEN)       # a shallow hollow that holds any shape
for k in range(3):                               # loose cushions
    loft(bm, [[VB + Vector((-.72 + k * .62 + .26 * p * g, .60 - .05 * abs(k - 1) + .15 * q * g, .40 + z)) for p, q in super_(18, 3)] for g, z in ((.8, 0), (1, .07), (.95, .13), (.6, .18))], BLANKET)
V2 = VB + Vector((1.45, .5, 0))
tube(bm, V2, V2 + Z * .03, .2, .18, DARK, 20)
tube(bm, V2 + Z * .03, V2 + Z * .95, .025, .02, BRONZE, 10)
m = Matrix.Translation(V2 + Z * 1.12) @ Matrix.Rotation(math.radians(200), 4, "Z") @ Matrix.Rotation(math.radians(80), 4, "X")
box(bm, m @ Matrix.Translation((0, 0, -.02)), (.50, .36, .04), PEARL, .015)
screen(bm, m @ Matrix.Translation((0, 0, .003)), .44, .30, 2, (0, .15, 1, .85))
finish(bm, "VisitorBed")
empty("Bed_Visitor", VB + Z * .40, (0, -1, 0))
empty("Bed_Treatment", TB + Z * TOP, (0, -1, 0))

# ================================================================ closed care room, for surgery or isolation
CX, CY = -3.15, -1.35                            # its two inner walls
D0, D1, D_H = -3.55, -2.25, 2.12                 # doorway in the wall towards the treatment bed
bm, gl = bmesh.new(), bmesh.new()


def partition(a, b, low=True):
    """Solid below, thick-framed glass above, up to the ceiling."""
    a, b = Vector((*a, 0)), Vector((*b, 0))
    d = b - a
    m = Matrix.Translation((a + b) / 2) @ Matrix.Rotation(math.atan2(d.y, d.x), 4, "Z")
    if low:
        box(bm, m @ Matrix.Translation((0, 0, .95)), (d.length, .14, .10), PALE)
        box(bm, m @ Matrix.Translation((0, 0, .45)), (d.length, .15, .90), BLUE)
        box(bm, m @ Matrix.Translation((0, 0, 1.02)), (d.length, .18, .05), WOOD, .01)
        box(gl, m @ Matrix.Translation((0, 0, 1.60)), (d.length, .03, 1.12), GLASS)
    box(bm, m @ Matrix.Translation((0, 0, 2.69)), (d.length, .16, 1.10), PALE)


corner = [(CX, CY - .55), (CX - .05, CY - .28), (CX - .20, CY - .10), (CX - .50, CY)]
partition((CX, -6.44), (CX, D0))
partition((CX, D0), (CX, D1), False)
partition((CX, D1), corner[0])
for a, b in zip(corner, corner[1:]):
    partition(a, b)
partition(corner[-1], (-7.95, CY))
for x, y in ((CX, D0), (CX, D1), (CX, -5.0), corner[0], corner[-1], (-5.8, CY)):
    box(bm, (x, y, 1.6), (.20, .20, 3.2), SHADE, .03)
box(bm, (CX, (D0 + D1) / 2, D_H + .03), (.20, D1 - D0, .06), BRONZE, .01)
finish(bm, "CareRoom_Walls")
finish(gl, "CareRoom_Glass")
shut = (CX + .15, (D0 + D1) / 2, 0)
p = pivot("Door_02", shut)
b = bmesh.new()
W2 = D1 - D0
for y0, y1, z0, z1 in ((-W2 / 2 - .05, W2 / 2 + .05, .02, 1.02), (-W2 / 2 - .05, W2 / 2 + .05, 1.90, D_H), (-W2 / 2 - .05, -.32, 1.02, 1.90), (.38, W2 / 2 + .05, 1.02, 1.90)):
    box(b, (0, (y0 + y1) / 2, (z0 + z1) / 2), (.06, y1 - y0, z1 - z0), PALE)
box(b, (0, .03, 1.46), (.02, .72, .90), GLASS)
box(b, (0, -.50, 1.02), (.13, .035, .34), BRONZE, .012)
box(b, (0, 0, .45), (.07, W2 - .1, .06), BLUE)
finish(b, "Door_02_Leaf", p)
solid("Collision_Door_02", (0, 0, D_H / 2), (.10, W2, D_H), p)
clip("Door_02_Open", p, "location", [(1, shut), (24, (shut[0], shut[1] - W2 - .02, 0))])
SB = Vector((-5.75, -4.15, 0))
bm = bmesh.new()
bed(bm, Matrix.Translation(SB), .80, 2.10, .84)
pillow(bm, Matrix.Translation(SB + Vector((0, .84, .83))), .48, .30, .07)
empty("Bed_07", SB + Z * .84, (0, -1, 0))
for s in (1, -1):                                # two steady helping arms on the ceiling, folded up
    h = Vector((SB.x + s * .95, SB.y - .1, 3.2))
    e, w = h + Vector((s * .10, -.35, -.62)), h + Vector((-s * .15, .20, -.88))
    tube(bm, h, h - Z * .22, .11, .09, PEARL, 18)
    for a, c, r in ((h - Z * .2, e, .05), (e, w, .042)):
        tube(bm, a, c, r, r * .85, PEARL, 12)
    for q in (e, w):
        ball(bm, q, (.065, .065, .065), BRONZE, 12)
    tube(bm, w, w + Vector((-s * .04, .05, -.20)), .025, .008, DARK, 10)
box(bm, (-7.35, -3.2, .48), (.60, 2.6, .92), PEARL, .03)     # counter with a basin
box(bm, (-7.35, -3.2, .96), (.64, 2.64, .05), WOOD, .012)
revolve(bm, [(.17, 0), (.21, .02), (.21, 0), (.15, -.02)], BRONZE, Matrix.Translation((-7.35, -4.0, .985)), 24)
sweep(bm, smooth([Vector((-7.55, -4.0, .98)), Vector((-7.55, -4.0, 1.22)), Vector((-7.46, -4.0, 1.30)), Vector((-7.34, -4.0, 1.22))], 4), .014, BRONZE, 8)
for k in range(4):
    box(bm, (-7.04, -4.2 + k * .66, .50), (.02, .58, .78), PALE, .008)
    box(bm, (-7.025, -4.2 + k * .66, .74), (.03, .24, .03), BRONZE, .006)
f = Matrix.Translation((-7.90, -2.75, 1.62)) @ Matrix((Y, Z, X)).transposed().to_4x4()        # readings and supplies above the counter
outline = [(1.00 * p, .46 * q) for p, q in super_(36, 5)]
loft(bm, [[f @ Vector((p * k, q * k, z)) for p, q in outline] for k, z in ((1, -.05), (1, .10), (.96, .13))], WOOD)
loft(bm, [[f @ Vector((p * .92, q * .86, z)) for p, q in outline] for z in (.12, .145)], PEARL)
screen(bm, f @ Matrix.Translation((-.36, .02, .15)), .90, .56, 6, (0, .2, 1, .8))
screen(bm, f @ Matrix.Translation((.46, .02, .15)), .52, .52, 7, (0, 0, 1, 1))
for k, c in enumerate((BLUE, LINEN, LINEN, BRONZE)):
    box(bm, (-7.42, -2.95 + k * .27, 1.05), (.26, .20, .13), c, .02)
finish(bm, "CareRoom_Fittings")

# ================================================================ medics' desk
SEATED_PROFILE = [(.0, .705), (-.012, .725), (.0, .750), (.30, .765), (.33, .785), (.60, .985), (.66, 1.0), (.72, .985), (.715, .50), (.712, .47), (.70, .10), (.62, .10), (.60, .60), (.10, .665)]
DESK_MATS = [WOOD, WOOD, SHADE, DARK, DARK, DARK, BRONZE, PALE, BRONZE, BLUE, DARK, SHADE, SHADE, SHADE]


def desk(bm, K, R, face, a0, a1, lift=0.0, squeeze=1.0, n=17):
    """Curved console around point K. face: angle of the middle, a0..a1: sweep either side (degrees)."""
    K = Vector(K).to_3d()
    rows = []
    for a in np.linspace(a0, a1, n):
        t = math.radians(face + a)
        d = Vector((math.cos(t), math.sin(t), 0))
        rows.append([K + d * (R + p * squeeze) + Z * (z + (lift if z > .2 else 0)) for p, z in SEATED_PROFILE])
    loft(bm, rows, lambda i, k: DESK_MATS[k])
    rows = []                                    # plinth set back from the feet
    for a in np.linspace(a0 + 2, a1 - 2, n):
        t = math.radians(face + a)
        d = Vector((math.cos(t), math.sin(t), 0))
        rows.append([K + d * (R + p * squeeze) + Z * z for p, z in ((.60, 0), (.66, 0), (.66, .12), (.60, .12))])
    loft(bm, rows, DARK)
    for a in np.linspace(a0, a1, max(3, round((a1 - a0) * R / 32) + 1))[1:-1]:      # panel joints on the outside
        t = math.radians(face + a)
        d = Vector((math.cos(t), math.sin(t), 0))
        box(bm, Matrix.Translation(K + d * (R + .7075 * squeeze) + Z * (.54 + lift / 2)) @ Matrix.Rotation(t, 4, "Z"), (.02, .022, .86 + lift), DARK)


def on_desk(K, R, face, a, d0, z0, d1, z1, lift=0.0, squeeze=1.0):
    """Frame on a console between two profile points, facing the operator."""
    t = math.radians(face + a)
    d = Vector((math.cos(t), math.sin(t), 0))
    p0, p1 = (Vector(K).to_3d() + d * (R + q * squeeze) + Z * (z + lift) for q, z in ((d0, z0), (d1, z1)))
    up = (p1 - p0).normalized()
    xa = up.cross(Vector((-d.y, d.x, 0)).cross(up)).normalized()
    xa = Vector((d.y, -d.x, 0))
    return Matrix.Translation((p0 + p1) / 2) @ Matrix((xa, up, xa.cross(up))).transposed().to_4x4(), (p1 - p0).length


def dress(bm, K, R, face, spots, lift=0.0, squeeze=1.0):
    """spots: (angle, width, picture for the slope, picture for the flat part)."""
    for a, w, top, flat in spots:
        m, h = on_desk(K, R, face, a, .335, .789, .595, .981, lift, squeeze)
        screen(bm, m @ Matrix.Translation((0, 0, .008)), w, h * .90, top, (0, .12, 1, .88), bend=(R + .5) * 1.05, seg=4)
        if flat is not None:
            m, h = on_desk(K, R, face, a, .06, .753, .285, .764, lift, squeeze)
            screen(bm, m @ Matrix.Translation((0, 0, .006)), w * .82, h * .80, flat, (0, .2, 1, .75), bend=(R + .17) * 1.05, seg=4)


MK, MR = Vector((0, .80, 0)), .72                # the medic stands inside the curve and sees door, ward and treatment bed
bm = bmesh.new()
desk(bm, MK, MR, 90, -78, 78, .10, n=25)
dress(bm, MK, MR, 90, [(-58, .50, 6, 14), (-20, .50, 2, 15), (20, .50, 8, 14), (58, .50, 7, 15)], .10)
finish(bm, "Console_Medics")
empty("Stand_01", MK + Vector((0, .42, 0)), (0, 1, 0))

# ================================================================ supplies, plants, daylight panel
bm = bmesh.new()
for x0, x1 in ((1.75, 5.55), (-5.55, -1.75)):
    c, w = (x0 + x1) / 2, x1 - x0
    box(bm, (c, B - .36, .46), (w, .58, .86), PEARL, .03)
    box(bm, (c, B - .36, .02), (w - .1, .50, .05), DARK)
    box(bm, (c, B - .37, .91), (w + .04, .62, .045), WOOD, .012)
    box(bm, (c, B - .28, 1.98), (w, .36, .72), PEARL, .03)
    n = round(w / .63)
    for k in range(n):
        x = x0 + (k + .5) * w / n
        for z, h in ((.68, .34), (.29, .36)):
            box(bm, (x, B - .655, z), (w / n - .05, .02, h), PALE, .008)
            box(bm, (x, B - .67, z + .09), (.20, .025, .025), BRONZE, .006)
        if k % 2:
            box(bm, (x, B - .465, 1.98), (w / n - .05, .02, .62), PALE, .008)
            continue
        box(bm, (x, B - .468, 1.98), (w / n - .05, .012, .62), DARK)               # open shelves with rolled linen and boxes
        for z in (1.72, 2.0):
            for q in (-.15, 0, .15):
                if z < 1.9:
                    tube(bm, (x + q, B - .56, z + .07), (x + q, B - .46, z + .07), .065, .065, LINEN, 12)
                else:
                    box(bm, (x + q, B - .51, z + .09), (.12, .10, .17), BLUE if q else BRONZE, .008)
            box(bm, (x, B - .52, z - .01), (w / n - .05, .12, .015), WOOD)
    box(bm, (c, B - .46, 1.605), (w - .1, .03, .02), LIT)
    for q in (-.9, -.55, .8):                    # things in use on the counter
        tube(bm, (c + q, B - .35, .93), (c + q, B - .35, 1.10), .055, .055, BLUE if q > 0 else PALE, 14)
        tube(bm, (c + q, B - .35, 1.10), (c + q, B - .35, 1.12), .06, .06, BRONZE, 14)
finish(bm, "Supplies")
bm = bmesh.new()                                 # soft daylight over a planted ledge, in sight of the treatment bed
f = Matrix.Translation((-.3, -B + .10, 1.86)) @ Matrix((-X, Z, Y)).transposed().to_4x4()
shape = [(2.35 * p, .74 * q) for p, q in super_(48, 5)]
loft(bm, [[f @ Vector((p * k, q * k, z)) for p, q in shape] for k, z in ((1.04, -.06), (1.04, .05), (.99, .06), (.97, .02))], WOOD, cap=False)
bm.faces.new([bm.verts.new(f @ Vector((p * .975, q * .975, .025))) for p, q in shape]).material_index = SKYLIT
for x in (-1.2, 0, 1.2):
    box(bm, f @ Matrix.Translation((x, 0, .045)), (.05, 1.42, .05), WOOD, .01)
box(bm, (-.3, -B + .30, .55), (4.6, .44, .70), PEARL, .06)
box(bm, (-.3, -B + .30, .90), (4.66, .50, .05), WOOD, .015)
box(bm, (-.3, -B + .30, .925), (4.4, .32, .01), DARK)
rng = np.random.default_rng(12)
plants = [(rng.uniform(-2.4, 1.8), -B + rng.uniform(.18, .42), .91) for _ in range(74)]
TUBS = ((-7.0, 4.95), (7.0, 5.4))
for cx, cy in TUBS:                              # two tubs in the corners by the door
    revolve(bm, [(0, .05), (.26, .05), (.36, .50), (.38, .54), (.33, .54), (.31, .46), (0, .46)], [DARK, PALE, WOOD, WOOD, WOOD, DARK], Matrix.Translation((cx, cy, 0)), 28, closed=False)
    plants += [(cx + rng.uniform(-.2, .2), cy + rng.uniform(-.2, .2), .44) for _ in range(26)]
for x, y, z in plants:
    p, ledge = Vector((x, y, z)), z > .6
    a, tall, w = rng.uniform(0, 6.28), rng.uniform(.22, .50) * (1 if ledge else 1.5), rng.uniform(.03, .055)
    o = Vector((math.cos(a), math.sin(a) * .35 + .35 if ledge else math.sin(a), 0))
    side_ = Vector((-o.y, o.x, 0)).normalized()
    path = [p, p + o * .05 + Z * tall * .5, p + o * .13 + Z * tall * .85, p + o * .24 + Z * tall]
    loft(bm, [[q - side_ * w * k, q - Z * .008 + o * .01 * k, q + side_ * w * k] for q, k in zip(path, (.25, 1, .85, .06))], LEAF, closed=False, cap=False)
finish(bm, "GardenLedge", recalc=False)
bm = bmesh.new()                                 # trolley by the treatment bed
C = TB + Vector((1.55, -.95, 0))
for z in (.35, .85):
    box(bm, C + Z * z, (.46, .66, .035), PEARL, .012)
for a in (-.19, .19):
    for c in (-.29, .29):
        tube(bm, C + Vector((a, c, .07)), C + Vector((a, c, .98)), .014, .014, BRONZE, 8)
        ball(bm, C + Vector((a, c, .045)), (.045, .045, .045), DARK, 10)
box(bm, C + Vector((0, .1, .92)), (.30, .20, .10), BLUE, .02)
for k in range(3):
    tube(bm, C + Vector((-.12 + k * .12, -.18, .87)), C + Vector((-.12 + k * .12, -.18, .97)), .035, .035, PALE, 12)
for k in range(2):
    box(bm, C + Vector((0, -.12 + k * .27, .43)), (.34, .22, .12), LINEN, .03)
finish(bm, "Trolley")

# ================================================================ nodes and collision
empty("Entry_01", (0, B - .8, 0), (0, -1, 0))
empty("Entry_02", (CX + .9, (D0 + D1) / 2, 0), (-1, 0, 0))
empty("Interact_01", TB + Vector((.95, .35, 0)), (-1, 0, 0))                      # treatment bed and scanner
empty("Interact_02", (3.6, B - 1.1, 0), (0, 1, 0))                                # supplies
empty("Interact_03", SB + Vector((.75, 0, 0)), (-1, 0, 0))                        # care room bed
empty("Interact_04", VB + Vector((0, 1.3, 0)), (0, -1, 0))                        # visitors' bed
empty("Ship_Origin", -SHIP_AT, (0, -1, 0))       # where the ship's own origin lies, seen from this room
solid("Collision_Floor", (0, 0, -.1), (2 * A, 2 * B, .2))
solid("Collision_Ceiling", (0, 0, 3.32), (2 * A, 2 * B, .2))
ring_ = [plan(turn_at(a)) for a in np.linspace(0, ARC[-1], 25)]
k = 0
for a, b in zip(ring_, ring_[1:]):
    if a.y > B - .4 and b.y > B - .4 and min(abs(a.x), abs(b.x)) < 1.6:           # the door side is built from exact pieces below
        continue
    k += 1
    o = ((a + b) / 2).normalized() * .2
    convex(f"Collision_Wall_{k:02d}", [q + d + Z * z for q in (a, b) for d in (Vector(), o) for z in (0, 3.1)])
for s, t in ((1, "P"), (-1, "S")):
    solid(f"Collision_DoorSide_{t}", (s * (DOOR_W / 2 + 1.7), B + .1, 1.55), (3.4, .2, 3.1))
solid("Collision_DoorTop", (0, B + .1, (DOOR_H + 3.1) / 2 + .02), (DOOR_W, .2, 3.1 - DOOR_H))
for n, (x, y) in enumerate(WARD, 1):
    solid(f"Collision_Bed_{n:02d}", (x, y, .35), (2.12, .95, .70))
for n, (x, y, s) in enumerate(CHAIRS, 1):
    solid(f"Collision_Chair_{n:02d}", (x, y, .48), (.76, .72, .96))
solid("Collision_TreatmentBed", TB + Z * .46, (.80, 2.14, .92))
for s, t in ((1, "P"), (-1, "S")):
    solid(f"Collision_Scanner_{t}", (s * .74, 0, .85), (.14, .26, 1.7), scan)
solid("Collision_VisitorBed", VB + Z * .22, (2.42, 1.82, .44))
solid("Collision_VisitorStand", V2 + Z * .65, (.5, .4, 1.3))
solid("Collision_Readings", S + Z * .8, (.46, .5, 1.6))
solid("Collision_Trolley", C + Z * .5, (.48, .68, 1.0))
solid("Collision_Ledge", (-.3, -B + .30, .47), (4.7, .55, .94))
for t, x in (("P", 3.65), ("S", -3.65)):
    solid(f"Collision_Supplies_{t}", (x, B - .36, 1.2), (3.84, .62, 2.4))
solid("Collision_Care_1", (CX, (-6.44 + D0) / 2, 1.6), (.18, D0 + 6.44, 3.2))
solid("Collision_Care_2", (CX, (D1 + corner[0][1]) / 2, 1.6), (.18, corner[0][1] - D1 + .02, 3.2))
convex("Collision_Care_3", [Vector((x + q, y + q, z)) for x, y in corner for q in (0, -.1) for z in (0, 3.2)])
solid("Collision_Care_4", ((corner[-1][0] - 7.95) / 2, CY, 1.6), (corner[-1][0] + 7.95, .18, 3.2))
solid("Collision_Care_5", (CX, (D0 + D1) / 2, 2.68), (.18, W2, 1.05))
solid("Collision_CareBed", SB + Z * .45, (.82, 2.12, .9))
solid("Collision_CareCounter", (-7.35, -3.2, .5), (.64, 2.64, 1.0))
for (x, y), t in zip(TUBS, "SP"):
    solid(f"Collision_Tub_{t}", (x, y, .27), (.7, .7, .55))
pts = [v.co for v in bpy.data.objects["Console_Medics"].data.vertices]
for k, a in enumerate((-58, -20, 20, 58), 1):
    convex(f"Collision_Console_{k}", [q for q in pts if abs((math.degrees(math.atan2(q.y - MK.y, q.x - MK.x)) - 90 - a + 180) % 360 - 180) < 22])
hidden(solid("Trigger_01", (0, B, 1.1), (1.8, 2.0, 2.2)))
hidden(solid("Trigger_02", (CX, (D0 + D1) / 2, 1.1), (2.0, W2, 2.2)))
tidy(root)
bpy.context.view_layer.update()
export(root, os.path.join(HERE, "common_resolve_medical_bay.glb"))

# ================================================================ pictures
studio()
scene.world.node_tree.nodes["Background"].inputs[1].default_value = 1.2
camera(bloom=.15)
scene.eevee.use_raytracing = True
scene.eevee.shadow_pool_size = "1024"
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "common_resolve_medical_bay.blend"))
if "norender" not in ARGS:
    REACH = {"upper_arm_L": [(Y, 33), (X, -30)], "upper_arm_R": [(Y, -33), (X, -30)], "forearm_L": [(X, -71)], "forearm_R": [(X, -71)], "head": [(X, 8)], "hand_L": [(X, 15)], "hand_R": [(X, 15)]}
    SIT = {"thigh_L": [(X, -86)], "thigh_R": [(X, -86)], "shin_L": [(X, 80)], "shin_R": [(X, 80)], "chest": [(X, 2)], "head": [(X, 6)],
           "upper_arm_L": [(Y, 26), (X, -18)], "upper_arm_R": [(Y, -26), (X, -18)], "forearm_L": [(X, -62), (Z, -14)], "forearm_R": [(X, -62), (Z, 14)]}
    LIE = {"upper_arm_L": [(Y, 22)], "upper_arm_R": [(Y, -22)], "forearm_L": [(X, -10)], "forearm_R": [(X, -10)]}
    officer("slate", MK + Vector((0, .42, 0)), 180, REACH)
    holder, _, _ = officer("moss", (0, 0, 0), 0, LIE)                  # someone at rest on their back, with a blanket to the chest
    holder.matrix_world = Matrix.Translation(TB + Vector((0, -.86, TOP + .135))) @ Matrix.Rotation(math.radians(-90), 4, "X")
    b = bmesh.new()
    cov = [(-.44, -.16), (-.42, .10), (-.20, .27), (0, .285), (.20, .27), (.42, .10), (.44, -.16)]
    loft(b, [[TB + Vector((x, y, TOP + z * k)) for x, z in cov] for y, k in ((-1.03, .5), (-.95, 1.05), (-.75, .85), (-.2, .82), (.12, .95))], BLANKET, closed=False, cap=False)
    finish(b, "PictureBlanket", recalc=False)
    officer("slate", TB + Vector((.92, .35, 0)), -80, REACH)
    officer("plum", (CHAIRS[1][0] - .08, CHAIRS[1][1], 0), -90, SIT, -.45)
    officer("moss", (1.7, 3.9, 0), -30)
    officer("plum", SB + Vector((-.86, .25, 0)), 80, REACH)
    for x, y, e, w in ((0, 1.2, 260, 3.0), (5.2, -2.4, 150, 2.2), (5.2, 2.4, 150, 2.2), (-5.2, 2.6, 150, 2.2), (-5.4, -3.8, 130, 1.8), (-.4, -3.6, 170, 2.0), (3.4, -4.6, 90, 1.4)):
        light("AREA", (x, y, 3.02), e, (1, .90, .78), target=(x, y + .01, 0), size=w)
    light("AREA", (-.3, -B + .3, 1.9), 70, (.70, .84, 1), target=(-.3, 0, 1.0), size=2.2)
    for x, y in ((0, 3.4), (4, 0), (-4, 2)):
        light("POINT", (x, y, 1.4), 40, (1, .92, .84), size=1.0).data.use_shadow = False
pose("Scanner_Sweep", .30)
shot("64_medical_bay", (-5.3, 4.9, 2.10), (1.7, -1.8, .55), 18)
shot("64_medical_bay_ward", (.9, -5.3, 1.75), (3.6, 2.2, .85), 18)
shot("65_medical_bed", (1.65, -1.25, 1.75), (-.75, -3.55, 1.0), 25)
shot("65_medical_bed_care_room", (-3.55, -1.95, 1.90), (-6.35, -4.0, 1.12), 17)
print("DONE")
