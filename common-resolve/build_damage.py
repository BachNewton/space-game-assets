"""Builds two later states of the Common Resolve from its finished model: battle-damaged, and broken up.

Run through the queue:  python ..\\tools\\run_blender.py build_damage.py [damaged] [wreck] [draft] [norender]

Reads common_resolve.glb, so run it again after the ship changes. The hull lines below are copied from build_ship.py and are
used to fit decks, frames, bulkheads and pipes inside the openings.
Writes damage/common_resolve_damaged.glb, damage/common_resolve_wreck.glb and renders 31 and 32.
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


# ================================================================ hull lines, from build_ship.py
OUTER = [(-120, 9), (-112, 13.5), (-90, 23), (-60, 34.5), (-25, 45), (10, 50), (30, 51), (60, 49), (90, 45), (120, 39)]
INNER = [(5, 0), (8, 3.8), (14, 7.2), (24, 11), (40, 14.5), (90, 20), (120, 23)]
TOP = [(-120, 2.0), (-104, 4.0), (-74, 7.6), (-35, 10.8), (0, 11.4), (40, 9.8), (80, 8.2), (120, 5.8)]
BOTTOM = [(-120, 1.6), (-104, 3.0), (-74, 5.4), (-35, 7.4), (0, 7.8), (40, 7.4), (80, 6.4), (120, 4.8)]
SPINE = [(-45, 0), (-38, 2.4), (-30, 3.0), (-12, 0)]


def hull(y, u, top, side=1, sink=0.0):
    xi, xo = curve(INNER, y), curve(OUTER, y)
    edge = .15 + .85 * ease(-121, -96, y)
    h = curve(TOP if top else BOTTOM, y)
    split = ease(-30, 6, y)
    outer = max(1 - u ** 2.2, 0) ** .72
    inner = max(1 - (1 - min(u / .42, 1)) ** 2.4, 0) ** (1 / 2.2)
    z = edge + max(h - edge, 0) * outer * (1 - split + split * inner) - sink
    if top and -45 < y < -12:
        z += curve(SPINE, y) * (1 - ease(4.5, 12, xo * u))
    return Vector((side * (xi + (xo - xi) * u), y, z if top else -z))


def surface(y, u, top, side=1):
    p = hull(y, u, top, side)
    aft = (hull(y + .3, u, top, side) - hull(y - .3, u, top, side)).normalized()
    across = (hull(y, min(u + .01, 1), top, side) - hull(y, max(u - .01, 0), top, side)).normalized()
    n = across.cross(aft).normalized()
    if (n.z > 0) != top:
        n.negate()
    return Matrix.Translation(p) @ Matrix((aft.cross(n), aft, n)).transposed().to_4x4()


def within(x, y, z, room=.5):
    """Is this point inside the hull with some room to spare?"""
    xi, xo = curve(INNER, y), curve(OUTER, y)
    if not -119 < y < 119 or not xi + (room if xi > 0 else 0) < abs(x) < xo - room:
        return False
    u = (abs(x) - xi) / (xo - xi)
    return hull(y, u, False).z + room < z < hull(y, u, True).z - room


# the ship's own glass is opaque and dark
MATS[GLASS].node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = 1
MATS[GLASS].node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (.015, .03, .05, 1)
MATS[GLASS].surface_render_method = "DITHERED"
SCORCH = extra("Scorched metal", (.022, .019, .018), .45, .82)
EMBER = extra("Emergency light", (1.0, .10, .02), glow=2.0)


def soot_material():
    n = 512
    y, x = np.meshgrid(np.linspace(-1, 1, n), np.linspace(-1, 1, n), indexing="ij")
    r, a = np.hypot(x, y), np.arctan2(y, x)
    rng = np.random.default_rng(7)
    ray = sum(rng.uniform(.3, 1) / k ** .7 * np.cos(k * a + rng.uniform(0, 6.28)) for k in range(3, 40)) / 3
    f = np.hypot(np.fft.fftfreq(n)[:, None] * n, np.fft.fftfreq(n)[None] * n)
    cloud = np.fft.ifft2(np.where(f > 0, 1 / (1 + (f / 6) ** 2), 0) * np.exp(1j * rng.uniform(0, 6.283, (n, n)))).real
    cloud /= cloud.std()
    reach = .62 + .22 * ray + .10 * cloud
    alpha = np.clip(1.15 * (1 - (r / np.clip(reach, .2, .97)) ** 1.6), 0, .93) * np.clip((1 - r) * 8, 0, 1)
    px = np.zeros((n, n, 4), np.float32)
    px[..., :3] = (.028, .024, .022)
    px[..., 3] = alpha
    img = bpy.data.images.new("soot", n, n, alpha=True)
    img.pixels.foreach_set(px.ravel())
    img.file_format = "PNG"
    img.pack()
    k = extra("Display soot", (.02, .018, .017), 0, .9)
    MATS[k].surface_render_method = "BLENDED"
    nt, b = MATS[k].node_tree, MATS[k].node_tree.nodes["Principled BSDF"]
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    nt.links.new(tex.outputs["Color"], b.inputs["Base Color"])
    nt.links.new(tex.outputs["Alpha"], b.inputs["Alpha"])
    return k


SOOT = soot_material()
rng = np.random.default_rng(12)


# ================================================================ structure inside the hull
def plates(bm, cells, at, mat):
    """Flat cells joined into one slab. at(i, j, k) gives a corner, k = 0 or 1 for the two faces."""
    cells = set(cells)
    made = {}

    def vert(*q):
        if q not in made:
            made[q] = bm.verts.new(at(*q))
        return made[q]

    for i, j in cells:
        m = mat(i, j) if callable(mat) else mat
        for k in (0, 1):
            bm.faces.new([vert(i, j, k), vert(i + 1, j, k), vert(i + 1, j + 1, k), vert(i, j + 1, k)]).material_index = m
        for di, dj, a, b in ((-1, 0, (0, 0), (0, 1)), (1, 0, (1, 0), (1, 1)), (0, -1, (0, 0), (1, 0)), (0, 1, (0, 1), (1, 1))):
            if (i + di, j + dj) not in cells:
                f = bm.faces.new([vert(i + a[0], j + a[1], 0), vert(i + b[0], j + b[1], 0), vert(i + b[0], j + b[1], 1), vert(i + a[0], j + a[1], 1)])
                f.material_index = SCORCH


LEVELS = (-5.4, -2.4, .6, 3.6, 6.6, 9.6)
S = 2.0


def joined(cells, least=10):
    """Only cells that still hang together in a patch worth keeping; loose tiles would float."""
    left, keep = set(cells), []
    while left:
        stack = [left.pop()]
        patch = list(stack)
        while stack:
            i, j = stack.pop()
            for q in ((i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1)):
                if q in left:
                    left.remove(q)
                    stack.append(q)
                    patch.append(q)
        if len(patch) >= least:
            keep += sorted(patch)
    return keep


def interior(bm, y0, y1, x0, x1, broken, walls=(), burnt=.35):
    """Decks 3 m apart, frames, stringers, bulkheads with doorways, pipes and rooms, all kept inside the hull.
    broken(x, y, z): how badly this spot is destroyed, 0 to 1. walls: y positions of closing bulkheads."""
    ni, nj = int(math.ceil((x1 - x0) / S)), int(math.ceil((y1 - y0) / S))
    grain = lambda x, y, z: .5 + .25 * math.sin(x * .83 + z * 1.7) + .25 * math.sin(y * 1.07 - z * 2.3 + x * .31)      # neighbours break together
    lost = lambda x, y, z: broken(x, y, z) > min(.95, .12 + grain(x, y, z))
    sa, sb = rng.uniform(0, 6.28, 2)
    sooty = lambda i, j: math.sin(i * .62 + sa) + math.sin(j * .71 + sb) + .5 * math.sin(i * 1.9 - j * 1.3) > 1.5 - 1.6 * burnt      # burnt patches run together
    tone = lambda a, b: (lambda i, j: SCORCH if sooty(i, j) else b if (i // 3 + j // 4) % 4 == 0 else a)
    for z in LEVELS:
        cells = []
        for i in range(ni):
            for j in range(nj):
                xx, yy = x0 + i * S, y0 + j * S
                if all(within(xx + a, yy + b, z, .45) for a in (0, S) for b in (0, S)) and not lost(xx + S / 2, yy + S / 2, z):
                    cells.append((i, j))
        cells = joined(cells)
        plates(bm, cells, lambda i, j, k: Vector((x0 + i * S, y0 + j * S, z - .28 * k)), tone(SHADE, DARK))
        for i, j in cells:                       # furniture, lockers, lamps under the deck above
            if (i * 7 + j * 3) % 11 == 0 and within(x0 + i * S + .7, y0 + j * S + .7, z + 2.0):
                box(bm, (x0 + (i + .5) * S, y0 + (j + .5) * S, z + .45), (rng.uniform(.6, 1.2), rng.uniform(.6, 1.3), .9), rng.choice((PALE, BLUE, SHADE, SCORCH)))
            if (i * 5 + j * 2) % 23 == 0 and within(x0 + i * S + .7, y0 + j * S + .7, z + 2.9):
                box(bm, (x0 + (i + .5) * S, y0 + (j + .5) * S, z + 2.62), (.9, .25, .08), EMBER if rng.random() < .55 else DARK)
        for i in range(2, ni, 5):                # pipes and cable runs under each deck
            path = [Vector((x0 + i * S + .4, y0 + j * S, z - .55)) for j in range(nj + 1)]
            run = []
            for p in path + [None]:
                if p is not None and within(p.x, p.y, p.z, .35) and broken(p.x, p.y, p.z) < rng.uniform(.5, .95):
                    run.append(p)
                    continue
                if len(run) > 2:
                    run[-1] = run[-1] + Vector((rng.uniform(-.5, .5), .3, rng.uniform(-.9, -.2)))
                    sweep(bm, run[::2] + ([run[-1]] if len(run) % 2 == 0 else []), .13, rng.choice((BRONZE, BLUE, PALE)), 6)
                    sweep(bm, [q + Vector((.42, 0, .08)) for q in (run[0], run[-1])], .07, DARK, 5)
                run = []
    zs = np.arange(LEVELS[0], 13.6, S)
    for wy in walls:                             # bulkheads across the ship, with doorways at each deck
        cells = [(i, k) for i in range(ni) for k in range(len(zs) - 1) if all(within(x0 + (i + a) * S, wy, zs[k] + b * S, .15) for a in (0, 1) for b in (0, 1))
                 and not (i % 6 == 3 and k % 2 == 0) and not lost(x0 + (i + .5) * S, wy, zs[k])]
        cells = joined(cells, 6)
        plates(bm, cells, lambda i, k, e: Vector((x0 + i * S, wy + .16 * e, zs[k])), tone(PALE, SHADE))
    for i in range(3, ni, 6):                    # and along it
        wx = x0 + i * S
        cells = [(j, k) for j in range(nj) for k in range(len(zs) - 1) if all(within(wx, y0 + (j + a) * S, zs[k] + b * S, .15) for a in (0, 1) for b in (0, 1))
                 and not (j % 5 == 2 and k % 2 == 0) and not lost(wx, y0 + (j + .5) * S, zs[k])]
        cells = joined(cells, 6)
        plates(bm, cells, lambda j, k, e: Vector((wx + .14 * e, y0 + j * S, zs[k])), tone(PALE, BLUE))
    for y in np.arange(y0 + .6, y1, 3.0):        # frames follow the skin, 0.35 m inside it
        for side in ((1, -1) if x0 < 0 < x1 else (1,) if x1 > 0 else (-1,)):
            for top in (True, False):
                run = []
                for u in list(np.linspace(.02, .97, 16)) + [None]:
                    if u is not None:
                        p = hull(y, u, top, side)
                        if x0 - .5 <= p.x <= x1 + .5 and broken(p.x, p.y, p.z) < rng.uniform(.7, .98):
                            run.append(p)
                            continue
                    if len(run) > 1:
                        dn = Vector((0, 0, -1 if top else 1))
                        loft(bm, [[p + dn * .12 + Y * .14, p + dn * .62 + Y * .10, p + dn * .62 - Y * .10, p + dn * .12 - Y * .14] for p in run], SCORCH if rng.random() < burnt else BRONZE if int(y) % 4 == 0 else SHADE)
                    run = []


# ================================================================ working on the imported ship
def load_ship():
    holder, parts = bring(os.path.join(HERE, "common_resolve.glb"), "Import")
    known = {m.name: m for m in MATS}
    for o in parts:
        if o.type == "MESH":
            for i, m in enumerate(o.data.materials):
                if m and m.name.split(".")[0] in known:
                    o.data.materials[i] = known[m.name.split(".")[0]]
    for o in parts:
        if o.name.startswith("Icosphere"):
            bpy.data.objects.remove(o)
    return holder, [o for o in bpy.data.objects if o.name != holder.name]


def slot(ob, k):
    """Index of a kit material on this mesh, added if missing."""
    for i, m in enumerate(ob.data.materials):
        if m == MATS[k]:
            return i
    ob.data.materials.append(MATS[k])
    return len(ob.data.materials) - 1


def islands(bm):
    seen, out = set(), []
    for v in bm.verts:
        if v in seen:
            continue
        stack, group = [v], []
        seen.add(v)
        while stack:
            w = stack.pop()
            group.append(w)
            for e in w.link_edges:
                o = e.other_vert(w)
                if o not in seen:
                    seen.add(o)
                    stack.append(o)
        out.append(group)
    return out


def jagged(R, n=15, squash=1.0):
    return [Vector((R * k * math.cos(a), R * k * squash * math.sin(a))) for a, k in ((2 * math.pi * i / n + rng.uniform(-.12, .12), rng.uniform(.62, 1.18)) for i in range(n))]


def poly_radius(poly, a):
    d = Vector((math.cos(a), math.sin(a)))
    best = 0
    for p, q in zip(poly, poly[1:] + poly[:1]):
        e = q - p
        den = d.x * e.y - d.y * e.x
        if abs(den) > 1e-9:
            t = (p.x * e.y - p.y * e.x) / den
            s = (p.x * d.y - p.y * d.x) / den
            if t > 0 and -1e-6 <= s <= 1 + 1e-6:
                best = max(best, t)
    return best


def breach(parts, m, poly, soot_bm, soot_tree):
    """Tear an opening through hull and fittings, with thick bent edges and soot around it."""
    inv, R = m.inverted(), max(p.length for p in poly)
    outline = np.array([tuple(p) for p in poly])
    for o in parts:
        if o.type != "MESH" or o.name.startswith(("Collision", "Trigger", "Hangar", "BayField")):
            continue
        w = np.array(inv @ o.matrix_world)
        co = np.empty(len(o.data.vertices) * 3)
        o.data.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3) @ w[:3, :3].T + w[:3, 3]
        if not ((np.hypot(co[:, 0], co[:, 1]) < R * 1.3) & (np.abs(co[:, 2]) < 4)).any():
            continue
        bm = bmesh.new()
        bm.from_mesh(o.data)
        local = inv @ o.matrix_world
        if o.name.split(".")[0] != "Hull":
            for g in islands(bm):
                q = [local @ v.co for v in g]
                if inside(outline * 1.12, [(p.x, p.y) for p in q]).any() and min(abs(p.z) for p in q) < 3.5:
                    bmesh.ops.delete(bm, geom=g, context="VERTS")
            bm.to_mesh(o.data)
            bm.free()
            continue
        back = local.inverted()
        near = {f for f in bm.faces if min(math.hypot(*(local @ v.co)[:2]) for v in f.verts) < R * 1.35 and min(abs((local @ v.co).z) for v in f.verts) < 5
                or (math.hypot(*(local @ f.calc_center_median())[:2]) < R * 1.35 and abs((local @ f.calc_center_median()).z) < 5)}
        for p, q in zip(poly, poly[1:] + poly[:1]):
            d = (q - p).normalized()
            n = back.to_3x3() @ Vector((d.y, -d.x, 0))
            geom = list(near) + list({e for f in near for e in f.edges}) + list({v for f in near for v in f.verts})
            res = bmesh.ops.bisect_plane(bm, geom=geom, plane_co=back @ Vector((p.x, p.y, 0)), plane_no=n, dist=1e-4)
            near = {f for f in res["geom"] if isinstance(f, bmesh.types.BMFace) and f.is_valid} | {f for f in near if f.is_valid}
        c = [(f, local @ f.calc_center_median()) for f in near if f.is_valid]
        hit = inside(outline, [(p.x, p.y) for _, p in c])
        bmesh.ops.delete(bm, geom=[f for (f, p), h in zip(c, hit) if h and abs(p.z) < 5], context="FACES")
        rim = [e for e in bm.edges if e.is_boundary and all(math.hypot(*(local @ v.co)[:2]) < R * 1.25 and abs((local @ v.co).z) < 5 for v in e.verts)]
        up = back.to_3x3() @ Vector((0, 0, 1))
        for v in {v for e in rim for v in e.verts}:
            v.co += up * rng.uniform(-.25, .75) - (back.to_3x3() @ Vector((*(local @ v.co)[:2], 0)).normalized()) * rng.uniform(0, .25)
        ex = bmesh.ops.extrude_edge_only(bm, edges=rim)
        for v in [g for g in ex["geom"] if isinstance(g, bmesh.types.BMVert)]:
            v.co -= up * .38
        k = slot(o, SCORCH)
        for f in [g for g in ex["geom"] if isinstance(g, bmesh.types.BMFace)]:
            f.material_index = k
        bm.to_mesh(o.data)
        bm.free()
    uv = soot_bm.loops.layers.uv.verify()
    rows, far = [], R * 2.7
    turn = rng.uniform(0, 6.28)
    for i in range(41):
        a = 2 * math.pi * i / 40
        r0 = poly_radius(poly, a) * .99
        row = []
        for t in np.linspace(0, 1, 7):
            r = r0 + (far - r0) * t ** 1.3
            q = Vector((r * math.cos(a), r * math.sin(a), 0))
            hit = soot_tree.ray_cast(m @ (q + Z * 9), -(m.to_3x3() @ Z), 24)
            row.append((soot_bm.verts.new(hit[0] + hit[1] * (.07 if hit[1].dot(m.to_3x3() @ Z) > 0 else -.07)) if hit[0] else None,
                        (.5 + .5 * r / far * math.cos(a + turn), .5 + .5 * r / far * math.sin(a + turn))))
        rows.append(row)
    for A_, B_ in zip(rows, rows[1:]):
        for (a, ua), (b, ub), (c_, uc), (d, ud) in zip(A_, A_[1:], B_[1:], B_):
            if None in (a, b, c_, d) or max((a.co - c_.co).length, (b.co - d.co).length) > R * 2:
                continue
            f = soot_bm.faces.new((a, b, c_, d))
            f.material_index = SOOT
            for loop, q in zip(f.loops, (ua, ub, uc, ud)):
                loop[uv].uv = q


def darken(o, rule):
    """Switch lit faces off where rule(world position) says so."""
    if o.type != "MESH":
        return
    lit = [i for i, m in enumerate(o.data.materials) if m in (MATS[LIT], MATS[FIELD], MATS[ENGINE])]
    if not lit:
        return
    k = slot(o, GLASS)
    for p in o.data.polygons:
        if p.material_index in lit and rule(o.matrix_world @ p.center):
            p.material_index = k


def section_dark(p, share):
    return (math.sin(math.floor((p.y + 120) / 13) * 12.9 + (3.1 if p.x > 0 else 7.7)) * 43758.5) % 1 < share


def rig_view(name, loc, target, lens, power=1.0):
    shot(name, loc, target, lens)


def presentation(bloom=.35):
    s = space(1.0)
    camera(bloom=bloom)
    scene.eevee.shadow_pool_size = "1024"
    return s


BOTH = not ({"damaged", "wreck"} & set(ARGS))
os.makedirs(os.path.join(HERE, "damage"), exist_ok=True)

# ================================================================ damaged: breached and scorched, still one ship
if BOTH or "damaged" in ARGS:
    holder, parts = load_ship()
    byname = {o.name.split(".")[0]: o for o in parts}
    top = byname["CommonResolve"]
    root = top
    tree = world_tree([byname["Hull"]])
    HITS = [(-46, .62, True, 1, 7.5, 1.3), (58, .40, True, 1, 6.0, 1.5), (-92, .30, True, -1, 4.6, 1.2), (6, .55, True, -1, 6.4, 1.1),
            (-24, .52, False, 1, 6.6, 1.3), (92, .62, True, -1, 4.8, 1.5), (-70, .74, True, 1, 2.6, 1.6), (-20, .74, True, 1, 3.4, 1.2)]
    soot = bmesh.new()
    inner = bmesh.new()
    for y, u, t, s, R, sq in HITS:
        m = surface(y, u, t, s)
        c = m.translation
        poly = jagged(R, 17 if R > 4 else 11, sq)
        breach(parts, m, poly, soot, tree)
        n = m.to_3x3() @ Z
        reach = R + 5
        y0, y1 = y - R * sq - 4, y + R * sq + 4
        x0, x1 = (c.x - reach, c.x + reach)
        xi = curve(INNER, y)
        if s > 0:
            x0 = max(x0, xi + .3 if xi > 0 else -4)
        else:
            x1 = min(x1, -xi - .3 if xi > 0 else 4)

        def gone(px, py, pz, c=c, n=n, R=R, sq=sq):
            d = Vector((px, py, pz)) - c
            depth = -d.dot(n)
            flat = math.hypot(d.x, d.y / sq)
            hole = R * max(1 - max(depth, 0) / (R * .95), 0)      # a crater: wide at the skin, closing with depth
            return 1.0 if flat < hole * .85 else .55 if flat < hole * 1.1 else .06

        def deep(px, py, pz, c=c, n=n, R=R, f=gone):
            return 1.0 if -(Vector((px, py, pz)) - c).dot(n) > R * 1.9 else f(px, py, pz)

        interior(inner, y0, y1, x0, x1, deep, walls=(y0 + .3, y1 - .5))
    ob = finish(inner, "BreachStructure", sharp=30)
    ob2 = finish(soot, "SootMarks", recalc=False, sharp=180)
    for o in parts:
        nm = o.name.split(".")[0]
        if nm.startswith(("FTLCell", "FTLRail")):
            k = int(nm[-2:])
            darken(o, lambda p, k=k, nm=nm: k in (3, 4, 7) or ("_P_" in nm and k in (5, 6)))
        elif nm in ("EngineLight_1", "EngineLight_4"):
            darken(o, lambda p: True)
        elif nm not in ("HangarFittings_01", "HangarFittings_02", "HangarShell"):
            darken(o, lambda p: section_dark(p, .55))
    for nm, tilt in (("Turret_01", (.35, -.2, .6)), ("Turret_04", (-.3, .3, 1.0))):     # two turrets knocked off their bearings
        g = byname.get(nm + "_Gun")
        if g:
            g.rotation_mode = "XYZ"
            g.rotation_euler = tilt
            g.location = (0, 0, .7)
    for o in list(parts):
        if o.type == "MESH":
            o.name = o.name.split(".")[0]
    tidy(root)
    bpy.ops.object.select_all(action="DESELECT")
    for o in (root, *root.children_recursive):
        o.hide_set(False)
        o.select_set(True)
        if o.animation_data:
            for tr in o.animation_data.nla_tracks:
                tr.mute = False
    path = os.path.join(HERE, "damage", "common_resolve_damaged.glb")
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_apply=True, export_animations=True, export_animation_mode="NLA_TRACKS")
    print("EXPORTED damaged", triangles(root), "triangles; new structure", sum(len(p.vertices) - 2 for p in ob.data.polygons))
    for o in root.children_recursive:
        if o.animation_data:
            for tr in o.animation_data.nla_tracks:
                tr.mute = True
    if wanted_group("31_damaged"):
        presentation()
        for y, u, t, s, R, sq in HITS:
            m = surface(y, u, t, s)
            light("POINT", m @ Vector((0, 0, -R * .55)), 950 * R, (1, .42, .16), size=1.0)
        shot("31_damaged", (205, -235, 140), (4, -4, 0), 50)
        c = surface(-46, .62, True, 1).translation
        shot("31_damaged_breach", c + Vector((20, -25, 30)), c + Vector((-1, .5, -2)), 38)
        c = surface(6, .55, True, -1).translation
        shot("31_damaged_breach_2", c + Vector((-14, -24, 24)), c + Vector((0, 0, -2)), 38)
        shot("31_damaged_below", (185, -235, -148), (0, -4, 0), 46)

# ================================================================ wreck: six pieces adrift
if BOTH or "wreck" in ARGS:
    if BOTH:
        for o in list(bpy.data.objects):
            bpy.data.objects.remove(o)
        CLIPS.clear()
    holder, parts = load_ship()
    byname = {o.name.split(".")[0]: o for o in parts}
    tree = world_tree([byname["Hull"]])
    soot, inner = bmesh.new(), {}
    noise = lambda a, b, c: math.sin(a * 1.31 + 1.7 * c) * 1.5 + math.sin(a * .47 + b * .9 + c) * 2.4 + math.sin(a * 2.9 + b * 2.1) * .9
    CUTS = {"bow": lambda p: -70 + noise(p.x, p.z, 1), "arms": lambda p: 10 + noise(p.x, p.z, 4), "aft": lambda p: 64 + noise(p.x, p.z, 7)}
    PIECES = {1: "Bow", 2: "Heart", 3: "Port arm, forward", 4: "Port arm, aft", 5: "Starboard arm", 6: "Drive core"}

    def piece(p, name=""):
        if name.startswith(("FTLCore", "FTLCell")):
            return 6
        if p.y < CUTS["bow"](p):
            return 1
        if p.y < CUTS["arms"](p):
            return 2
        if p.x > 0:
            return 3 if p.y < CUTS["aft"](p) else 4
        return 5

    for y, u, t, s, R, sq in ((-30, .5, True, 1, 6.5, 1.2), (40, .32, True, -1, 6.0, 1.6), (-88, .45, True, 1, 4.6, 1.2)):
        m = surface(y, u, t, s)
        breach(parts, m, jagged(R, 15, sq), soot, tree)
        c, n = m.translation, m.to_3x3() @ Z
        b = inner.setdefault(piece(c), bmesh.new())
        gone = lambda px, py, pz: 1.0 if math.hypot(px - c.x, (py - c.y) / sq) < R * .8 * max(1 + (Vector((px, py, pz)) - c).dot(n) / R, 0) or -(Vector((px, py, pz)) - c).dot(n) > R * 1.9 else .1
        xi = curve(INNER, y)
        interior(b, y - R * sq - 3, y + R * sq + 3, max(c.x - R - 4, xi + .3) if s > 0 else c.x - R - 4, c.x + R + 4 if s > 0 else min(c.x + R + 4, -xi - .3), gone, walls=(y - R * sq - 2.6, y + R * sq + 2.6), burnt=.6)
    # the torn ends: decks, frames and bulkheads run a few metres past the skin and break off unevenly
    DEEP = 13.0
    for cut, a, bside, xr in (("bow", 1, 2, (-37, 37)), ("arms", 2, 3, (3, 52)), ("arms", 2, 5, (-52, -3)), ("aft", 3, 4, (16, 51))):
        for pid, way in ((a, -1), (bside, 1)):
            if cut == "arms" and pid == 2 and xr[0] < 0:
                continue
            b = inner.setdefault(pid, bmesh.new())
            y0 = {"bow": -60, "arms": 10, "aft": 64}[cut]
            lo, hi = (y0 - DEEP, y0 + 7) if way < 0 else (y0 - 7, y0 + DEEP)
            span = (-51, 51) if cut == "arms" and pid == 2 else xr

            def ragged(px, py, pz, f=CUTS[cut], way=way):
                past = way * (f(Vector((px, py, pz))) - py)       # metres beyond the tear
                return 1.0 if past > 2.6 else .55 if past > .4 else .05
            interior(b, lo, hi, *span, ragged, walls=(lo + .3 if way < 0 else hi - .5,), burnt=.5)
    bms = {k: bmesh.new() for k in PIECES}
    for o in parts:
        if o.type != "MESH" or o.name.startswith(("Collision", "Trigger", "BayField", "Icosphere", "SuitOnRack")):
            continue
        nm = o.name.split(".")[0]
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bmesh.ops.transform(bm, matrix=o.matrix_world, verts=bm.verts)
        idx = [next((k for k, q in enumerate(MATS) if q == m), None) for m in o.data.materials]
        for i, m in enumerate(o.data.materials):
            if idx[i] is None:
                MATS.append(m)
                idx[i] = len(MATS) - 1
        if nm == "Hull":                         # finer faces along the tears, so the edges come out ragged
            for _ in range(2):
                close = [f for f in bm.faces if any(abs(f.calc_center_median().y - c(f.calc_center_median())) < 4.5 for c in CUTS.values()) and f.calc_area() > .8]
                bmesh.ops.subdivide_edges(bm, edges=list({e for f in close for e in f.edges if e.calc_length() > .9}), cuts=1, use_grid_fill=True)
            groups = [[f] for f in bm.faces]
        else:
            groups = []
            for g in islands(bm):
                groups.append(list({f for v in g for f in v.link_faces}))
        made = {k: {} for k in PIECES}
        for fs in groups:
            if not fs:
                continue
            c = sum((f.calc_center_median() for f in fs), Vector()) / len(fs)
            k = piece(c, nm)
            tb, seen = bms[k], made[k]
            for f in fs:
                vs = []
                for v in f.verts:
                    if v.index not in seen:
                        seen[v.index] = tb.verts.new(v.co)
                    vs.append(seen[v.index])
                try:
                    nf = tb.faces.new(vs)
                except ValueError:
                    continue
                mi = idx[f.material_index] if idx else DARK
                if mi in (LIT, FIELD, ENGINE) and not (mi == LIT and section_dark(c, .12) and rng.random() < .5) and not (k == 6 and nm.endswith(("08", "09"))):
                    mi = GLASS
                nf.material_index = mi
        bm.free()
    for bm in bms.values():                      # thickness and bent plating along every torn edge
        edges = [e for e in bm.edges if e.is_boundary and any(abs(((e.verts[0].co + e.verts[1].co) / 2).y - c((e.verts[0].co + e.verts[1].co) / 2)) < 3.5 for c in CUTS.values())
                 and abs(((e.verts[0].co + e.verts[1].co) / 2).x) > .5]
        ex = bmesh.ops.extrude_edge_only(bm, edges=edges)
        for v in [g for g in ex["geom"] if isinstance(g, bmesh.types.BMVert)]:
            y = min(max(v.co.y, -118), 118)
            v.co.z -= math.copysign(.40, v.co.z)
        for f in [g for g in ex["geom"] if isinstance(g, bmesh.types.BMFace)]:
            f.material_index = SCORCH
    new_root("CommonResolve_Wreck")
    HOME = {1: ((-22, -42, 20), (14, -16, 17)), 2: ((0, 0, 0), (-5, 9, -4)), 3: ((38, 26, -10), (9, 12, -20)), 4: ((56, 44, 18), (-34, 20, -38)), 5: ((-44, 34, 10), (-12, -22, 13)), 6: ((6, 66, -34), (24, 6, 8))}
    soot_v = {}
    for k, label in PIECES.items():
        pts = np.array([tuple(v.co) for v in bms[k].verts])
        c = Vector((pts.min(0) + pts.max(0)) / 2)
        p = pivot(f"Piece_{k:02d}", c + Vector(HOME[k][0]), rot=tuple(math.radians(a) for a in HOME[k][1]))
        for part, bm in (("Hull", bms[k]), ("Structure", inner.get(k))):
            if bm is None:
                continue
            for v in bm.verts:
                v.co -= c
            finish(bm, f"{p.name}_{part}", p, recalc=part == "Structure", sharp=32)
        convex(f"Collision_{p.name}", [Vector(q) - c for q in pts[::max(len(pts) // 900, 1)]], p)
        soot_v[k] = (p, c)
        print(f"  {p.name} ({label}): pivot at {tuple(round(x, 1) for x in p.location)}, {tuple((pts.max(0) - pts.min(0)).round(0))} m")
    for k, (p, c) in soot_v.items():             # each piece keeps its own soot
        b = bmesh.new()
        uv, src = b.loops.layers.uv.verify(), soot.loops.layers.uv.verify()
        for f in soot.faces:
            if piece(f.calc_center_median()) == k:
                nf = b.faces.new([b.verts.new(v.co - c) for v in f.verts])
                nf.material_index = SOOT
                for l0, l1 in zip(f.loops, nf.loops):
                    l1[uv].uv = l0[src].uv
        if len(b.faces):
            finish(b, f"{p.name}_Soot", p, recalc=False, sharp=180)
        else:
            b.free()
    for o in parts + [holder]:
        try:
            bpy.data.objects.remove(o)
        except ReferenceError:
            pass
    tidy(root)
    export(root, os.path.join(HERE, "damage", "common_resolve_wreck.glb"))
    bpy.context.view_layer.update()
    trees = {p.name: world_tree([o for o in p.children if not o.hide_render]) for p in root.children}
    for a in trees:
        for b in trees:
            if a < b and trees[a].overlap(trees[b]):
                print("  PIECES TOUCH", a, b)
    if wanted_group("32_wreck"):
        if scene.world is None or "Space" not in scene.world.name:
            presentation(.25)
        for p, dy in ((1, 24), (2, -30), (2, 34), (3, -26), (4, -22), (5, -48)):
            o = bpy.data.objects[f"Piece_{p:02d}"]
            light("POINT", o.matrix_world @ Vector((0, dy, 0)), 14000, (1, .45, .2), size=2)
        shot("32_wreck", (290, -300, 190), (6, 2, 2), 41)
        m = bpy.data.objects["Piece_01"].matrix_world
        light("AREA", m @ Vector((22, 74, 22)), 60000, (.80, .88, 1), m @ Vector((0, 26, -2)), 14)
        shot("32_wreck_close", bpy.data.objects["Piece_01"].matrix_world @ Vector((34, 78, 26)), bpy.data.objects["Piece_01"].matrix_world @ Vector((0, 18, 0)), 36)
print("DONE")
