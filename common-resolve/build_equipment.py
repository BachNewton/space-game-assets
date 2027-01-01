"""Builds the hand-held equipment of the Common Resolve: a stun baton, a two-handed pulse carbine and a field scanner.

Run through the queue:  python ..\\tools\\run_blender.py build_equipment.py [draft] [views=19,20] [norender]

Forward is -Y, up is +Z, origin at the main grip, metres. Every grip node uses one frame, on items and hands alike:
Z runs towards the thumb and -Y points out past the knuckles, so attaching an item means lining up two empties.
Writes equipment/stay.glb, equipment/longreach.glb, equipment/fieldglass.glb and renders 19 and 20.
"""
import json
import math
import os
import random
import struct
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


displays(1.4)
GRIP = DARK
ITEMS = {}


def shell(bm, rows, mat, seg=20, axis="Y", per=3):
    """Smooth body along -Y. rows: (y, half width, half height, z centre, roundness)."""
    fine = smooth(rows, per)
    loops = []
    for y, w, h, z, n in fine:
        loops.append([Vector((w * math.copysign(abs(math.cos(a)) ** (2 / n), math.cos(a)), y, z + h * math.copysign(abs(math.sin(a)) ** (2 / n), math.sin(a))))
                      for a in (2 * math.pi * (k + .5) / seg for k in range(seg))])
    loft(bm, loops, (lambda i, k: mat(fine[i][0], 2 * math.pi * (k + 1) / seg)) if callable(mat) else mat)


def handle(bm, a, b, r=.0165, deep=1.12, side=X):
    """Rounded grip from a to b with ridges; slightly fuller in the middle."""
    a, b = Vector(a), Vector(b)
    t = (b - a).normalized()
    f = side.cross(t).normalized()
    loops = []
    for i in range(25):
        u = i / 24
        q = r * (.93 + .07 * math.sin(u * math.pi)) * (.965 if i % 3 == 1 else 1)
        loops.append([a.lerp(b, u) + side * (q * math.cos(k * math.pi / 8)) + f * (q * deep * math.sin(k * math.pi / 8)) for k in range(16)])
    loft(bm, loops, GRIP)


def frame_node(name, at, knuckles, thumb):
    y, z = -Vector(knuckles).normalized(), Vector(thumb).normalized()
    m = Matrix((y.cross(z), y, z)).transposed()
    return pivot(name, at, rot=m.to_euler())


def done(key, name):
    tidy(root, .25)
    print(name, "size", tuple(round(float(v), 3) for v in np.ptp(world_points([o for o in root.children_recursive if o.type == "MESH" and not o.hide_render]), 0)))
    export(root, os.path.join(HERE, "equipment", name + ".glb"))
    ITEMS[key] = (root, dict(CLIPS))
    for o in root.children_recursive:            # leaves the plain names free for the next item
        o.name = f"{key}:{o.name}"
    CLIPS.clear()


# ================================================================ Stay: a telescoping stun baton with a hand guard
new_root("Stay")
b = bmesh.new()
handle(b, (0, .066, 0), (0, -.060, 0))
shell(b, [(.066, .0165, .0175, 0, 2), (.074, .020, .021, 0, 2.2), (.092, .021, .022, 0, 2.4), (.104, .015, .016, 0, 2.2), (.107, .004, .004, 0, 2)], lambda y, a: BRONZE if y < .076 else PEARL)
tube(b, (0, .100, 0), (0, .1085, 0), .009, .008, FIELD, 16)
shell(b, [(-.058, .0175, .019, 0, 2), (-.066, .026, .030, 0, 2.6), (-.078, .029, .034, 0, 2.8), (-.092, .025, .029, 0, 2.6), (-.150, .0205, .022, 0, 2.4), (-.215, .0185, .0195, 0, 2.2), (-.224, .0165, .0172, 0, 2)],
      lambda y, a: BRONZE if -.066 < y or y < -.216 else BLUE if -.150 < y < -.104 else PEARL)
sweep(b, smooth([(0, -.074, -.028), (0, -.066, -.050), (0, -.030, -.060), (0, .030, -.0605), (0, .072, -.050), (0, .088, -.019)], 5), lambda u: .0048 + .0016 * math.sin(u * math.pi), PEARL, 10)     # guard bow
for s in (1, -1):                                # charge windows and fixings
    box(b, (s * .0235, -.118, 0), (.004, .034, .006), FIELD, .001)
    for y in (-.082, -.162, -.204):
        tube(b, (s * .012, y, .010), (s * (.0295 if y > -.1 else .0215), y, .010), .0028, .0028, DARK, 8)
box(b, (0, -.080, .034), (.012, .016, .006), BRONZE, .002)     # thumb slide
box(b, (0, -.080, .038), (.006, .008, .004), FIELD, .001)
finish(b, "Handle", sharp=40)
last, parts = None, []
for k, (r, L) in enumerate(((.0142, .175), (.0112, .175), (.0084, .165))):
    p = pivot(f"Stage_{k + 1}", (0, -.050 if k == 0 else -.004, 0), parent=last)
    b = bmesh.new()
    prof = [(.001, -L), (r * .72, -L), (r, -L + .004), (r, -L + .012), (r * .955, -L + .015), (r * .955, -.006), (r, -.003), (r, 0), (.001, 0)]
    revolve(b, prof, [BRONZE, BRONZE, BRONZE, DARK, PEARL, DARK, BRONZE, DARK], Matrix.Rotation(-math.pi / 2, 4, "X"), 18, closed=False)
    for s in (0, 1):                             # stun rails
        box(b, Matrix.Rotation(s * math.pi, 4, "Y") @ Matrix.Translation((r * .97, -L / 2 - .002, 0)), (.0018, L - .040, r * .42), FIELD)
    if k == 2:
        tube(b, (0, -L + .001, 0), (0, -L - .020, 0), .0074, .0040, BRONZE, 14)
        for a in range(3):
            t = a * 2 * math.pi / 3
            tube(b, (.0052 * math.cos(t), -L - .008, .0052 * math.sin(t)), (.0036 * math.cos(t), -L - .028, .0036 * math.sin(t)), .0013, .0010, FIELD, 6)
    finish(b, f"Stage_{k + 1}_Tube", p)
    home = tuple(p.location)
    out = (0, home[1] - (.158 if k == 0 else .160), 0)
    clip("Blade_Extend", p, "location", [(1, home), (3 + k * 3, home), (12 + k * 3, out), (24, out)])
    solid(f"Collision_Stage_{k + 1}", (0, -L / 2, 0), (r * 2.2, L, r * 2.2), p)
    parts.append(p)
    last = p
frame_node("Grip_Main", (0, 0, 0), (0, 0, -1), (0, -1, 0))
empty("Tip", (0, -.195, 0), parent=last)
empty("Holster", (0, -.080, .034), (0, 0, 1))
solid("Collision_Handle", (0, -.06, -.010), (.058, .34, .095))
done("stay", "stay")

# ================================================================ Longreach: two-handed pulse carbine, a glowing chamber held between two arms
new_root("Longreach")
b = bmesh.new()
RAKE = Vector((0, -.17, .985)).normalized()
handle(b, RAKE * -.060, RAKE * .068, .0165, 1.2)
tube(b, RAKE * -.066, RAKE * -.058, .0185, .0175, BRONZE, 16)
BZ = .116                                        # bore line above the grip
shell(b, [(.335, .016, .050, BZ - .030, 2.8), (.325, .021, .060, BZ - .030, 3), (.27, .024, .054, BZ - .024, 3), (.17, .027, .043, BZ - .010, 3), (.05, .030, .044, BZ - .006, 3),
          (-.05, .031, .043, BZ - .004, 3), (-.12, .029, .038, BZ, 3), (-.150, .025, .032, BZ, 2.8), (-.156, .020, .026, BZ, 2.6)],
      lambda y, a: DARK if y > .318 else BLUE if .055 < y < .20 and math.sin(a) < -.35 else PEARL if math.sin(a) < -.75 else PEARL)
shell(b, [(.345, .017, .055, BZ - .030, 2.8), (.333, .020, .060, BZ - .030, 3)], GRIP, per=1)     # shoulder pad
for s in (1, -1):                                # two arms either side of the chamber, like the ship's
    rows = []
    for y, x, z, w, h in smooth([(-.10, .018, BZ, .010, .030), (-.17, .026, BZ, .0075, .026), (-.27, .0285, BZ, .0065, .022), (-.37, .0255, BZ, .0065, .0185), (-.43, .0205, BZ, .0060, .0145), (-.445, .0185, BZ, .0045, .0115)], 3):
        rows.append([Vector((s * (x + w * math.cos(a)), y, z + h * math.copysign(abs(math.sin(a)) ** .8, math.sin(a)))) for a in (2 * math.pi * k / 14 for k in range(14))])
    loft(b, rows, lambda i, k: BRONZE if i > 13 else PEARL)
    for y in (-.02, .10, .245):
        tube(b, (s * .015, y, BZ + .012), (s * .0318 if y < .05 else s * .0295, y, BZ + .012), .0040, .0040, DARK, 10)
    box(b, (s * .0300, .03, BZ - .004), (.004, .060, .007), FIELD, .001)
    for k in range(5):                           # cooling slots
        box(b, Matrix.Translation((s * .0290, -.052 - k * .014, BZ - .012)) @ Matrix.Rotation(.35, 4, "X"), (.006, .005, .026), DARK, .001)
for k in range(5):                               # coil rings around the chamber
    y = -.175 - k * .052
    r = .0195 - k * .0013
    revolve(b, [(r - .005, -.005), (r, -.003), (r, .003), (r - .005, .005)], BRONZE, Matrix.Translation((0, y, BZ)) @ Matrix.Rotation(math.pi / 2, 4, "X"), 20)
tube(b, (0, -.13, BZ), (0, -.42, BZ), .0135, .0095, FIELD, 18)
tube(b, (0, -.41, BZ), (0, -.452, BZ), .0125, .0135, BRONZE, 18)
tube(b, (0, -.445, BZ), (0, -.4535, BZ), .0085, .0085, DARK, 16)
sweep(b, smooth([(0, -.030, BZ - .038), (0, -.040, BZ - .066), (0, -.058, BZ - .078), (0, -.082, BZ - .070), (0, -.092, BZ - .040)], 4), .0040, PEARL, 8)      # trigger guard
sweep(b, [(0, -.050, BZ - .040), (0, -.056, BZ - .052), (0, -.053, BZ - .064)], .0032, BRONZE, 8)
OFF = Vector((0, -.300, .020))                   # forward grip
handle(b, OFF - RAKE * .052, OFF + RAKE * .064, .0165, 1.1)
tube(b, OFF - RAKE * .058, OFF - RAKE * .050, .0185, .0175, BRONZE, 16)
shell(b, [(-.215, .012, .008, BZ - .031, 3), (-.235, .017, .013, BZ - .033, 3), (-.30, .019, .017, BZ - .034, 3), (-.345, .016, .012, BZ - .031, 3), (-.36, .011, .007, BZ - .028, 3)], PEARL)
shell(b, [(.125, .008, .006, BZ + .040, 3), (.11, .013, .010, BZ + .045, 3), (.03, .014, .013, BZ + .050, 3.2), (-.05, .013, .012, BZ + .050, 3.2), (-.075, .009, .008, BZ + .046, 3)], PEARL)     # sight
tube(b, (0, -.060, BZ + .054), (0, -.079, BZ + .054), .0085, .0095, DARK, 16)
tube(b, (0, -.078, BZ + .054), (0, -.0795, BZ + .054), .0075, .0075, FIELD, 16)
m = Matrix.Translation((0, .062, BZ + .070)) @ Matrix((X, Vector((0, -.42, .907)), Vector((0, .907, .42)))).transposed().to_4x4()
box(b, m @ Matrix.Translation((0, 0, -.004)), (.040, .028, .007), DARK, .002)
screen(b, m, .035, .023, 4, (0, .17, 1, .83))
finish(b, "Body", sharp=40)
cell = pivot("PowerCell", (0, .235, BZ - .058))
b = bmesh.new()
shell(b, [(.045, .012, .013, -.004, 3), (.040, .0155, .017, -.004, 3), (-.040, .0165, .019, -.002, 3), (-.045, .013, .014, -.002, 3)], lambda y, a: BRONZE if abs(y) > .036 else PEARL)
for s in (1, -1):
    box(b, (s * .0165, 0, -.006), (.003, .052, .008), FIELD, .001)
for k in range(3):
    box(b, (0, -.018 + k * .018, -.021), (.018, .004, .004), DARK, .001)
finish(b, "PowerCell_Mesh", cell)
clip("Cell_Eject", cell, "location", [(1, (0, .235, BZ - .058)), (6, (0, .235, BZ - .062)), (22, (0, .240, BZ - .150)), (30, (0, .240, BZ - .150))])
solid("Collision_PowerCell", (0, 0, 0), (.034, .09, .042), cell)
frame_node("Grip_Main", (0, 0, 0), X.cross(RAKE), RAKE)
frame_node("Grip_Off", OFF, X.cross(RAKE), RAKE)
empty("Muzzle", (0, -.455, BZ))
empty("Sight", (0, .13, BZ + .054))
empty("Holster", (0, .02, BZ + .038), (0, 0, 1))
solid("Collision_Body", (0, .09, BZ - .012), (.062, .50, .10))
solid("Collision_Barrel", (0, -.30, BZ), (.072, .31, .05))
solid("Collision_Grips", (0, -.15, .005), (.036, .34, .12))
done("longreach", "longreach")

# ================================================================ Fieldglass: scanner with three folding sensor petals
new_root("Fieldglass")
b = bmesh.new()
handle(b, (0, .008, -.062), (0, 0, .050), .0165, 1.12)
tube(b, (0, .009, -.069), (0, .008, -.060), .0185, .0175, BRONZE, 16)
TILT = math.radians(24)
C = Vector((0, -.018, .094))
bodym = Matrix.Translation(C) @ Matrix.Rotation(TILT, 4, "X")       # the face leans back towards the reader
tmp = bmesh.new()
shell(tmp, [(.062, .030, .009, .000, 3), (.056, .046, .0150, .000, 3.4), (.030, .0545, .0190, -.001, 3.8), (-.012, .0555, .0200, -.001, 3.8), (-.044, .046, .0190, -.001, 3.4), (-.062, .032, .0160, -.001, 3), (-.068, .022, .011, -.001, 2.6)],
      lambda y, a: BRONZE if y < -.055 else BLUE if abs(math.sin(a)) < .45 else PEARL, seg=28)
box(tmp, (0, .012, .0182), (.092, .074, .004), DARK, .0018)
screen(tmp, Matrix.Translation((0, .019, .0206)), .080, .052, 7, (0, .175, 1, .825))
screen(tmp, Matrix.Translation((0, -.0165, .0206)), .080, .012, 14, (0, .02, 1, .17))
for s in (1, -1):
    tube(tmp, (s * .040, -.036, .010), (s * .040, -.036, .0205), .0055, .0050, BRONZE, 14)
    box(tmp, (s * .0550, .010, .002), (.004, .040, .006), FIELD, .001)
    for y in (.040, -.028):
        tube(tmp, (s * .030, y, -.012), (s * .030, y, -.0215), .0030, .0030, DARK, 8)
box(tmp, (0, .012, -.0195), (.056, .050, .005), PEARL, .002)       # battery hatch
box(tmp, (0, .032, -.0225), (.020, .006, .003), DARK, .001)
tube(tmp, (0, -.060, -.001), (0, -.078, -.001), .0140, .0120, DARK, 20)
tube(tmp, (0, -.076, -.001), (0, -.0795, -.001), .0090, .0060, FIELD, 16)
bmesh.ops.transform(tmp, matrix=bodym, verts=tmp.verts)
me = bpy.data.meshes.new("tmp")
tmp.to_mesh(me)
uvname = b.loops.layers.uv.verify()
b.from_mesh(me)
shell(b, [(-.030, .012, .010, .056, 3), (-.012, .018, .017, .060, 3), (.012, .018, .017, .062, 3), (.026, .011, .010, .064, 3)], PEARL)
finish(b, "Body", sharp=40)
hold = pivot("SensorHead", C, rot=(TILT, 0, 0))
for k in range(3):
    t = math.pi / 2 + k * 2 * math.pi / 3
    d = Vector((math.cos(t), 0, math.sin(t)))
    rr = .0145
    p = pivot(f"Petal_{k + 1}", Vector((0, -.066, -.001)) + d * rr, hold)
    side = Vector((-math.sin(t), 0, math.cos(t)))
    base_q = Matrix((side, Vector((0, 1, 0)), side.cross(Y))).transposed().to_quaternion()
    p.rotation_mode = "QUATERNION"
    p.rotation_quaternion = base_q
    dl = base_q.inverted() @ d
    b = bmesh.new()
    rows = []
    for y, w, lift in smooth([(.004, .0045, .001), (-.010, .0085, .0025), (-.026, .0105, .003), (-.040, .0080, .0015), (-.048, .0025, -.001)], 3):
        rows.append([Vector((q * w, y, 0)) + dl * (lift + h - .22 * abs(q) ** 2 * w) for q, h in ((-1, 0), (0, 0), (1, 0), (1, .0022), (0, .0030), (-1, .0022))])
    loft(b, rows, lambda i, k_: FIELD if k_ in (0, 1) else PEARL)
    tube(b, (-.0055, 0, 0), (.0055, 0, 0), .0022, .0022, BRONZE, 10)
    finish(b, f"Petal_{k + 1}_Blade", p)
    axis = Vector((1, 0, 0))
    want = max((1, -1), key=lambda s: ((Quaternion(axis, s * 1.0) @ Vector((0, -1, 0))).dot(dl)))
    clip("Sensor_Open", p, "rotation_quaternion", [(1, tuple(base_q)), (4 + 3 * k, tuple(base_q)), (22 + 3 * k, tuple(base_q @ Quaternion(axis, want * math.radians(62)))), (30, tuple(base_q @ Quaternion(axis, want * math.radians(62))))])
frame_node("Grip_Main", (0, 0, 0), (0, -1, -.0), (0, -.0, 1))
fwd = Matrix.Rotation(TILT, 3, "X") @ Vector((0, -1, 0))
empty("Sensor", C + fwd * .080, fwd)
empty("Holster", C + Matrix.Rotation(TILT, 3, "X") @ Vector((0, .012, -.022)), Matrix.Rotation(TILT, 3, "X") @ Vector((0, 0, -1)))
solid("Collision_Head", C, (.112, .15, .042), rot=Matrix.Rotation(TILT, 3, "X").to_quaternion())
solid("Collision_Grip", (0, .004, -.008), (.036, .038, .125))
done("fieldglass", "fieldglass")

# ================================================================ fitting the officer's hands to the grips
ARM_DIR, SHOULDER = np.array((.643, 0, -.766)), np.array((.166, .005, 1.402))
SIZE = 1.0                                       # the officer's height against the standard 1.8 m; set by hold_item


def officer_size(color):
    with open(os.path.join(OFFICERS, f"officer_{color}.glb"), "rb") as f:
        f.seek(12)
        nodes = json.loads(f.read(struct.unpack("<I4s", f.read(8))[0]))["nodes"]
    return next(n for n in nodes if n["name"] == "hips")["translation"][1] / .96


def rotvec(v):
    a = np.linalg.norm(v)
    if a < 1e-9:
        return np.eye(3)
    k = np.array(v) / a
    K = np.array(((0, -k[2], k[1]), (k[2], 0, -k[0]), (-k[1], k[0], 0)))
    return np.eye(3) + math.sin(a) * K + (1 - math.cos(a)) * K @ K


def hand_frame(side, x):
    """Where the grip centre and grip frame end up for joint rotations x (upper arm, forearm, hand)."""
    s = 1 if side == "L" else -1
    d, o = ARM_DIR * (s, 1, 1) * SIZE, SHOULDER * (s, 1, 1) * SIZE
    n = np.array((-s * .766, 0, -.643))          # out of the palm
    R1 = rotvec(x[:3])
    R2 = R1 @ rotvec(x[3:6])
    R3 = R2 @ rotvec(x[6:9])
    elbow = o + R1 @ (d * .29)
    wrist = elbow + R2 @ (d * .26)
    grip = wrist + R3 @ (d * .0705 + n * .0335 * SIZE)
    y, z = -d / SIZE, np.array((0, -1.0, 0))
    return grip, R3 @ np.stack([np.cross(y, z), y, z], 1)


def reach(side, target):
    """Damped least squares from a few natural arm positions; the best one wins. Joints stay as relaxed as they can."""
    goal_p, goal_r = np.array(target.translation), np.array(target.to_3x3().normalized())
    s = 1 if side == "L" else -1
    weight = np.array((.05, .05, .05, .03, .30, .20, .22, .22, .22))

    def err(x):
        p, r = hand_frame(side, x)
        return np.concatenate([(p - goal_p) * 30, (r - goal_r).ravel() * 1.6, x * weight])

    best = None
    for start in ((-.35, s * .35, 0, -1.1), (-.9, -s * .3, 0, -.7), (-.6, s * .2, -s * .3, -.9), (-.2, -s * .3, 0, -1.4), (.4, -s * .5, 0, -1.6)):
        x = np.array((*start, 0, 0, 0, 0, 0), float)
        lam, e = .1, err(x)
        for _ in range(150):
            J = np.stack([(err(x + h) - e) / 1e-5 for h in np.eye(9) * 1e-5], 1)
            dx = np.linalg.solve(J.T @ J + lam * np.eye(9), -J.T @ e)
            e2 = err(x + dx)
            if e2 @ e2 < e @ e:
                x, e, lam = x + dx, e2, lam * .5
            else:
                lam *= 3
        if best is None or e @ e < best[0]:
            best = (e @ e, x)
    x = best[1]
    p, r = hand_frame(side, x)
    print(f"  {side} hand: {np.linalg.norm(p - goal_p) * 1000:.1f} mm and {math.degrees(math.acos(np.clip((np.trace(r.T @ goal_r) - 1) / 2, -1, 1))):.1f} degrees off the grip")
    out = {}
    for name, v in ((f"upper_arm_{side}", x[:3]), (f"forearm_{side}", x[3:6]), (f"hand_{side}", x[6:9])):
        a = np.linalg.norm(v)
        out[name] = [(Vector(v / a), math.degrees(a))] if a > 1e-6 else []
    out[f"fingers_{side}"] = [(Y, 100 if side == "L" else -100)]
    return out


SHOWN = {}


def hold_item(color, at, turn, key, item_m, both=False, look=0, rank=2):
    """Pose an officer around an item placed in the officer's own space; report any overlap."""
    global SIZE
    SIZE = officer_size(color)
    item_m = Matrix.Translation(item_m.translation * SIZE) @ item_m.to_3x3().to_4x4()
    top, clips = ITEMS[key]
    top.matrix_world = Matrix()
    bpy.context.view_layer.update()
    node = lambda n: next(o for o in top.children_recursive if o.name == f"{key}:{n}").matrix_world.copy()
    turns = dict(STAND)
    turns.update(reach("R", item_m @ node("Grip_Main")))
    if both:
        turns.update(reach("L", item_m @ node("Grip_Off")))
    turns["head"] = [(Z, look)]
    holder, rig, objs = officer(color, at, turn, turns, 0, rank)
    top.matrix_world = holder.matrix_world @ item_m
    bpy.context.view_layer.update()
    body_ = next(o for o in objs if o.type == "MESH" and o.parent == rig and o.name.startswith("BridgeOfficer"))
    ev = body_.evaluated_get(bpy.context.evaluated_depsgraph_get())
    verts = [ev.matrix_world @ v.co for v in ev.data.vertices]
    faces = [tuple(p.vertices) for p in ev.data.polygons]
    rest = [abs(v.co.x) for v in body_.data.vertices]
    hand_faces = [f for f in faces if all(rest[i] > .50 for i in f)]
    other = [f for f in faces if not all(rest[i] > .50 for i in f)]
    th, to = BVHTree.FromPolygons(verts, hand_faces), BVHTree.FromPolygons(verts, other)
    for o in top.children_recursive:
        if o.type == "MESH" and not o.hide_render:
            t = world_tree([o])
            a, b_ = len(t.overlap(th)), len(t.overlap(to))
            if a or b_:
                deep = 0
                for f in {j for _, j in t.overlap(th)}:
                    for i in hand_faces[f]:
                        q = t.find_nearest(verts[i])
                        if q[0] and (verts[i] - q[0]).dot(q[1]) < 0:
                            deep = max(deep, q[3])
                print(f"  {key} {o.name}: {a} face pairs touch the hand (deepest {deep * 1000:.1f} mm), {b_} touch the rest of the body")
    SHOWN[key] = [o for o in objs + top.children_recursive if o.type == "MESH" and not o.hide_render]


# ================================================================ pictures
studio()
camera(bloom=.18)
floor_m = material("Bench", (.30, .32, .34), 0, .7)
bpy.ops.mesh.primitive_plane_add(size=60)
ground = bpy.context.object
ground.data.materials.append(floor_m)
bpy.ops.mesh.primitive_plane_add(size=60, location=(0, 9, 0), rotation=(math.pi / 2, 0, 0))
back = bpy.context.object
back.data.materials.append(floor_m)
light("AREA", (0, 3, 6), 900, (.95, .97, 1), (0, 9, 1.5), 8)
key1 = light("AREA", (-1.4, -1.6, 2.2), 75, (1, .93, .85), (0, 0, 0), 1.2)
key2 = light("AREA", (1.8, .8, 1.4), 36, (.6, .78, 1), (0, 0, 0), 1.4)
for k, (top, clips) in ITEMS.items():
    for c, items in clips.items():
        for ob, prop, keys in items:
            setattr(ob, prop, keys[-1][1])
bpy.context.view_layer.update()


def lay(key, x, y, turn, on_side=True):
    top = ITEMS[key][0]
    m = Matrix.Rotation(math.radians(turn), 4, "Z") @ (Matrix.Rotation(math.radians(90), 4, "Y") if on_side else Matrix())
    top.matrix_world = m
    bpy.context.view_layer.update()
    low = world_points([o for o in top.children_recursive if o.type == "MESH" and not o.hide_render])[:, 2].min()
    top.matrix_world = Matrix.Translation((x, y, -low + .0005)) @ m
    bpy.context.view_layer.update()


lay("stay", -.10, -.17, 78)
lay("longreach", -.10, .13, 82)
lay("fieldglass", .42, -.06, -58)
shot("19_equipment", (.20, -1.30, 1.06), (.20, -.02, .01), 45)
lay("stay", 0, 0, 78)
if wanted_group("19_equipment"):
    for k in ("longreach", "fieldglass"):
        ITEMS[k][0].location.z -= 50
    lay("stay", .14, 0, 78)
    shot("19_equipment_stay", (.36, -.66, .44), (.33, 0, .01), 40)
    ITEMS["stay"][0].location.z -= 50
    lay("longreach", 0, 0, 82)
    shot("19_equipment_longreach", (.05, -.95, .66), (.05, .0, .01), 50)
    ITEMS["longreach"][0].location.z -= 50
    lay("fieldglass", 0, 0, -58)
    shot("19_equipment_fieldglass", (.02, -.40, .27), (0, 0, .03), 48)
for ob, prop, keys in ITEMS["longreach"][1]["Cell_Eject"]:
    setattr(ob, prop, keys[0][1])

key1.location, key1.data.energy, key1.data.size = (-2.6, -3.2, 3.4), 190, 1.6
key2.location, key2.data.energy = (3.0, 1.6, 2.6), 130
light("AREA", (2.5, -3, 1.6), 60, (.75, .87, 1), (0, 0, 1.1), 2)
for k_ in (key1, key2):
    k_.rotation_euler = (Vector((0, 0, 1.1)) - k_.location).to_track_quat("-Z", "Y").to_euler()
rot = lambda ax, d: Matrix.Rotation(math.radians(d), 4, ax)
print("Longreach held:")
hold_item("slate", (0, 0, 0), -14, "longreach", Matrix.Translation((-.22, -.24, 1.18)) @ rot("Z", 68) @ rot("X", -8), both=True, look=14)
print("Stay held:")
hold_item("plum", (-.95, .1, 0), 18, "stay", Matrix.Translation((-.27, -.36, 1.06)) @ rot("Z", -12) @ rot("X", -38), look=-6)
print("Fieldglass held:")
hold_item("moss", (.95, .1, 0), -16, "fieldglass", Matrix.Translation((-.15, -.36, 1.12)) @ rot("Z", 8), look=-6)
shot("20_equipment_held", (.0, -5.6, 1.35), (0, 0, .92), 50)
for k, n in (("longreach", "20_equipment_held_longreach"), ("stay", "20_equipment_held_stay"), ("fieldglass", "20_equipment_held_fieldglass")):
    c = ITEMS[k][0].matrix_world.translation
    side = {"longreach": Vector((.25, -1.25, .22)), "stay": Vector((-.55, -.62, .22)), "fieldglass": Vector((-.42, -.60, .20))}[k]
    for ob in [o for o in bpy.data.objects if o.type == "MESH"]:
        ob.hide_render = ob not in SHOWN[k] and ob not in (ground, back)
    shot(n, c + side, c + (Vector((.16, -.05, .05)) if k == "longreach" else Vector((0, -.05, .02))), 50)
print("DONE")
