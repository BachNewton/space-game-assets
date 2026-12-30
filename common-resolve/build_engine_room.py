"""Builds the engine room of the Common Resolve as a walkable room, true to scale.

Run through the queue:  python ..\\tools\\run_blender.py build_engine_room.py [draft] [views=62,63] [norender]

The front end of the ship's faster-than-light core. The blue cells and bronze coil rings seen between the two arms
carry on through the aft wall, on the same axis and with the same ring spacing, and end here in a bronze nose. People work round it on two levels.
Origin on the floor in the middle of the room, forward along -Y, metres. Ship position: see SHIP_AT below.
Writes common_resolve_engine_room.blend, common_resolve_engine_room.glb and renders 62 and 63.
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
SHIP_AT = Vector((0, -33.5, -5.6))               # room origin in the ship: the core's axis is the ship's centre line
HALF_L, WIDE, TALL, AXIS = 12.5, 9.4, 12.6, 5.6  # half length, half width, height, height of the core's axis above the floor
DECK_Z, DECK_X, DECK_Y = 4.6, 6.7, -8.9          # gallery: height, inner edge of the side walks, aft edge of the front deck
RINGS = [-2.833, 7.833]                          # coil rings: ship y -36.33 and -25.67, in step with the ship's
new_root("CommonResolveEngineRoom")
displays(1.35)
WOOD = extra("Warm composite", (.21, .105, .052), 0, .5)
DECK = extra("Deck covering", (.13, .15, .18), 0, .75)
ALARM = extra("Alarm light", (1, .05, .02), glow=3.2)
CORE = extra("Core glow", (.06, .22, 1.0), glow=2.2)
LOCAL = Matrix.Rotation(math.radians(-90), 4, "X")       # Z of this frame runs aft along the core
AXM = Matrix.Translation((0, 0, AXIS)) @ LOCAL
turn_y = lambda deg: (0, math.radians(deg), 0)


def wall_x(z):
    """Half width of the barrel-shaped room at height z."""
    t = min(abs(z - 5.8) / (TALL - 5.8 if z > 5.8 else 7.8), 1)
    return WIDE * (1 - t ** 3) ** (1 / 3)


side = [(wall_x(z), z) for z in (0, .65, 1.3, 2.4, 3.5, DECK_Z, 5.7, 7.2, 8.8, 9.35)]
side += [(x, 5.8 + (TALL - 5.8) * (1 - (x / WIDE) ** 3) ** (1 / 3)) for x in np.linspace(side[-1][0], 0, 9)[1:]]
SEC = [(-x, z) for x, z in side] + [(x, z) for x, z in side[-2::-1]]      # starboard floor, over the top, port floor

# ================================================================ shell
bm = bmesh.new()
ys = [-HALF_L] + [y + d for y in (-7.85, -4.7, -1.55, 1.55, 4.7, 7.85) for d in (-.02, .02)] + [HALF_L]


def shell_mat(i, k):
    if i % 2:
        return DARK
    if k == len(SEC) - 1:
        return DECK
    z = (SEC[k][1] + SEC[k + 1][1]) / 2
    return BLUE if z < 1.3 or DECK_Z < z < 5.7 else LIT if 8.8 < z < 9.35 else PALE


loft(bm, [[Vector((x, y, z)) for x, z in SEC] for y in ys], shell_mat, cap=False)
finish(bm, "Shell", recalc=False)
bm = bmesh.new()                                 # frames that carry the hull's load round the room
rib = []
for i, (x, z) in enumerate(SEC):
    a, b = SEC[max(i - 1, 0)], SEC[min(i + 1, len(SEC) - 1)]
    d = math.hypot(b[0] - a[0], b[1] - a[1])
    rib.append((x, z, x + (b[1] - a[1]) / d * .34, max(z - (b[0] - a[0]) / d * .34, 0)))
for y in (-12.2, -9.4, -6.3, -3.1, 0, 3.1, 6.3, 9.4, 12.2):
    loft(bm, [[Vector((x, y - .20, z)), Vector((xi, y - .11, zi)), Vector((xi, y + .11, zi)), Vector((x, y + .20, z))] for x, z, xi, zi in rib], PEARL)
finish(bm, "Frames")


def bulkhead(y, sign, doors):
    """End wall with door openings (x, z, width, height), cut by the shared surface tool."""
    w = Skin(lambda u, v: Vector((v * sign, y, u)), list(np.linspace(0, TALL, 14)), list(np.linspace(-WIDE, WIDE, 20)), 1.0, PALE, closed=False, thick=.3, sign=1)
    w.area("Room", [(z, x * sign) for x, z in SEC], PALE)
    low = [(-wall_x(z), z) for z in (0, .65, 1.3)]
    w.area("Dado", [(z, x * sign) for x, z in low + [(-x, z) for x, z in reversed(low)]], BLUE)
    for i, (x, z, a, h) in enumerate(doors, 1):
        sq = [(math.copysign(abs(math.cos(t)) ** .2, math.cos(t)), math.copysign(abs(math.sin(t)) ** .2, math.sin(t))) for t in np.linspace(0, 2 * math.pi, 120, endpoint=False)]
        w.area(f"Door{i}", even([(z + h / 2 + q * h / 2, x * sign + p * a / 2) for p, q in sq], 32), None)
    w.solve()
    b = bmesh.new()
    w.emit(b, pick=["Room", "Dado"])
    for i in range(1, len(doors) + 1):
        w.trim(b, f"Door{i}", BRONZE, .06, .04, 6)
    for x, z, a, h in doors:                     # the frames run flat over the thresholds, so nobody trips
        for v in b.verts:
            if abs(v.co.x - x) < a / 2 + .02 and z - .10 < v.co.z < z + .10:
                v.co.z = z - .016
    return finish(b, "Bulkhead_" + ("Aft" if y > 0 else "Front"), recalc=False)


DOORS = [(0, .02, 2.2, 2.3), (0, DECK_Z + .02, 1.7, 2.2)]
bulkhead(-HALF_L, -1, DOORS)
bulkhead(HALF_L, 1, [])
for n, (x, z, w, h) in enumerate(DOORS, 1):
    for s in (1, -1):
        p = pivot(f"Door_{n:02d}_{'P' if s > 0 else 'S'}", (0, -HALF_L - .16, z))
        b = bmesh.new()
        box(b, (s * w / 4, 0, h / 2), (w / 2 + .02, .10, h + .06), PEARL, .02)
        box(b, (s * w / 4, .055, 1.35), (w / 4, .02, .7), SHADE, .008)
        box(b, (s * w / 4, .055, .45), (w / 2 - .1, .02, .07), BLUE, .008)
        box(b, (s * .10, .075, 1.05), (.035, .05, .34), BRONZE, .012)
        finish(b, p.name + "_Leaf", p)
        solid(f"Collision_{p.name}", (s * w / 4, 0, h / 2), (w / 2, .12, h), p)
        clip(f"Door_{n:02d}_Open", p, "location", [(1, (0, -HALF_L - .16, z)), (24, (s * (w / 2 - .02), -HALF_L - .16, z))])
bm = bmesh.new()                                 # a short stretch of corridor behind each door
for x, z, w, h in DOORS:
    a, y0 = w / 2 + .35, -HALF_L - .24
    prof = [(-a, -.02), (-a - .1, .5), (-a - .1, 1.8), (-a + .3, h + .25), (a - .3, h + .25), (a + .1, 1.8), (a + .1, .5), (a, -.02)]
    loft(bm, [[Vector((px, y, z + pz)) for px, pz in prof] for y in (y0, y0 - .8, y0 - 1.6, y0 - 2.4)], lambda i, k: (BLUE, PALE, PALE, LIT if i == 1 else PALE, PALE, PALE, BLUE, DECK)[k], cap=False)
    bm.faces.new([bm.verts.new(Vector((px, y0 - 2.4, z + pz))) for px, pz in prof]).material_index = SHADE
    box(bm, (0, y0 - 2.36, z + 1.05), (.03, .04, 2.0), DARK)
finish(bm, "Corridors", recalc=False)

# ================================================================ the core
bm = bmesh.new()
revolve(bm, [(0, -5.35), (.10, -5.32), (.30, -5.05), (.70, -4.65), (1.35, -4.25), (2.2, -3.95), (3.0, -3.78), (3.38, -3.62), (3.38, -3.30), (0, -3.30)],
        [BRONZE, BRONZE, BRONZE, PEARL, PEARL, PEARL, BRONZE, BRONZE, DARK], AXM @ Matrix.Translation((0, 0, RINGS[0])), 48, closed=False)
for r in RINGS:                                  # coil rings
    m = AXM @ Matrix.Translation((0, 0, r))
    revolve(bm, [(3.3, -.50), (4.35, -.62), (4.95, -.45), (5.1, -.2), (5.1, .2), (4.95, .45), (4.35, .62), (3.3, .50)], [SHADE, BRONZE, BRONZE, PEARL, BRONZE, BRONZE, SHADE, DARK], m, 48)
    for k in range(12):                          # clamps round the coil
        t = Matrix.Rotation(math.radians(30 * k + 15), 4, "Z")
        box(bm, m @ t @ Matrix.Translation((4.98, 0, 0)), (.42, .62, 1.12), SHADE, .07)
        box(bm, m @ t @ Matrix.Translation((5.21, 0, 0)), (.06, .34, .5), DARK, .02)
revolve(bm, [(3.0, HALF_L - .62), (4.6, HALF_L - .62), (5.0, HALF_L - .37), (5.0, HALF_L + .03), (3.0, HALF_L + .03)], [BRONZE, BRONZE, PEARL, DARK, DARK], AXM, 48)      # collar in the aft wall
finish(bm, "Core_Body")
CELLS = [(RINGS[0] - 3.35, RINGS[0] - .45), (RINGS[0] + .45, RINGS[1] - .45), (RINGS[1] + .45, HALF_L - .55)]
bm = bmesh.new()
for a, b in CELLS:
    revolve(bm, [(2.25, a), (2.45, a + .5), (2.45, b - .5), (2.25, b)], CORE, LOCAL, 36, closed=False)
glow = finish(bm, "Core_Glow", loc=(0, 0, AXIS))


def plate(b, r0, r1, half, a, z, mat, seg=6):
    """Curved plate between two radii, `half` degrees either side of angle a, from z[0] to z[1] along the core."""
    rows = []
    for t in np.linspace(a - half, a + half, seg + 1):
        c, s = math.cos(math.radians(t)), math.sin(math.radians(t))
        rows.append([LOCAL @ Vector((r * c, r * s, q)) for r, q in ((r0, z[0]), (r1, z[0] + .12), (r1, z[1] - .12), (r0, z[1]))])
    loft(b, rows, mat)


for k in range(6):                               # six armored strakes, as on the outside; they stand off as the core charges
    ang = 60 * k
    p = pivot(f"Core_Strake_{k + 1}", (0, 0, AXIS))
    b = bmesh.new()
    for lo, hi in CELLS:
        plate(b, 3.02, 3.26, 13, ang, (lo + .1, hi - .1), PEARL)
        plate(b, 3.24, 3.32, 4, ang, (lo + .5, hi - .5), BRONZE, 2)
    finish(b, p.name + "_Plate", p)
    out = Vector((0, 0, AXIS)) + LOCAL @ Vector((math.cos(math.radians(ang)), math.sin(math.radians(ang)), 0)) * .30
    clip("Core_Charge", p, "location", [(1, (0, 0, AXIS)), (70, tuple(out)), (150, tuple(out))])
shield = pivot("Core_Shield", (0, 0, AXIS))      # shield plates wait behind the strakes and turn into the gaps
b = bmesh.new()
for k in range(6):
    for lo, hi in CELLS:
        plate(b, 2.74, 2.90, 17, 60 * k, (lo + .05, hi - .05), SHADE)
        plate(b, 2.88, 2.96, 15, 60 * k, (lo + .8, lo + 1.2), DARK)
        plate(b, 2.88, 2.96, 15, 60 * k, (hi - 1.2, hi - .8), DARK)
finish(b, "Core_Shield_Plates", shield)
clip("Core_Shutdown", shield, "rotation_euler", [(1, (0, 0, 0)), (30, (0, 0, 0)), (110, turn_y(30)), (150, turn_y(30))])
clip("Core_Shutdown", glow, "scale", [(1, (1, 1, 1)), (40, (1, 1, 1)), (120, (.12, 1, .12)), (150, (.12, 1, .12))])
for i, r in enumerate(RINGS, 1):                 # vaned rotors beside the coils
    way = 1 if i == 1 else -1
    drive = pivot(f"Core_RotorDrive_{i}", (0, 0, AXIS))
    idle = pivot(f"Core_Rotor_{i}", parent=drive)
    m = LOCAL @ Matrix.Translation((0, 0, r + 1.05 * way))
    b = bmesh.new()
    revolve(b, [(3.72, -.10), (3.88, -.14), (3.88, .14), (3.72, .10)], BRONZE, m, 36)
    for k in range(18):
        box(b, m @ Matrix.Rotation(math.radians(20 * k), 4, "Z") @ Matrix.Translation((4.12, 0, 0)) @ Matrix.Rotation(math.radians(28), 4, "X"), (.52, .07, .42), PEARL if k % 3 else BLUE, .02)
    finish(b, f"Core_Rotor_{i}_Vanes", idle)
    clip("Core_Idle", idle, "rotation_euler", [(1, (0, 0, 0)), (121, turn_y(60 * way))], linear=True)
    clip("Core_Charge", drive, "rotation_euler", [(1, (0, 0, 0)), (90, turn_y(540 * way)), (150, turn_y(1500 * way))])
    clip("Core_Breach_Warning", drive, "rotation_euler", [(f, turn_y(d * way)) for f, d in ((1, 0), (16, 14), (31, -10), (46, 18), (61, -14), (76, 9), (91, 0))])
b = bmesh.new()                                  # rings of light that travel aft through the cells, from inside one coil to inside the next
revolve(b, [(2.50, -.09), (2.68, -.03), (2.68, .03), (2.50, .09)], FIELD, LOCAL, 36)
step = (RINGS[1] - RINGS[0]) / 4
pulse = finish(b, "Core_Pulse_1", loc=(0, RINGS[0], AXIS))
for k in range(4):
    y = RINGS[0] + k * step
    ob = instance(pulse, f"Core_Pulse_{k + 1}", (0, y, AXIS)) if k else pulse
    clip("Core_Idle", ob, "location", [(1, (0, y, AXIS)), (121, (0, y + step, AXIS))], linear=True)
n = 0
gauge = None
for i, r in enumerate(RINGS):                    # gauges on the coils fill as energy builds
    for k in range(12):
        d = LOCAL @ Vector((math.cos(math.radians(30 * k)), math.sin(math.radians(30 * k)), 0))
        if d.z < -.75:
            continue
        n += 1
        at, rot = Vector((0, r, AXIS)) + d * 5.10, (0, -math.atan2(d.z, d.x), 0)
        if gauge is None:
            b = bmesh.new()
            box(b, (0, 0, 0), (.10, .84, .62), FIELD, .03)
            gauge = ob = finish(b, "Core_Gauge_01", loc=at, rot=rot)
        else:
            ob = instance(gauge, f"Core_Gauge_{n:02d}", at, rot)
        clip("Core_Charge", ob, "scale", [(1, (1, .14, 1)), (10 + k * 5 + i * 20, (1, .14, 1)), (40 + k * 5 + i * 20, (1, 1, 1)), (150, (1, 1, 1))])
bm = bmesh.new()                                 # cradles under the coils and the nose
for r in RINGS:
    for s in (1, -1):
        loft(bm, [[Vector((s * x, r + w, z)) for x, z in ((1.0, 0), (4.6, 0), (4.3, .9), (3.75, 1.95), (2.4, .92), (1.0, .55))] for w in (-.45, .45)], SHADE)
        box(bm, (s * 2.8, r, .06), (3.9, 1.5, .12), DARK, .03)
loft(bm, [[Vector((-a, y, z)), Vector((a, y, z)), Vector((a * .7, y, h)), Vector((-a * .7, y, h))] for y, z, a, h in ((RINGS[0] - 4.1, 0, .75, .7), (RINGS[0] - 3.65, 0, .75, 2.45), (RINGS[0] - 3.25, 0, .75, 2.45), (RINGS[0] - 2.5, 0, .75, .7))], SHADE)
finish(bm, "Core_Cradle")
HINGE_Z = 10.0
hx = wall_x(HINGE_Z) - .55
bm = bmesh.new()
for i, r in enumerate(RINGS):                    # emergency clamps: jaws on the walls that swing down onto the coil
    for s in (1, -1):
        c = Vector((s * hx, r, HINGE_Z))
        d = Vector((s * 3.86, r, AXIS + 3.86)) - c
        p = pivot(f"Core_Clamp_{i * 2 + (1 if s > 0 else 2)}", c)
        arm = Matrix.Rotation(math.atan2(-d.x, -d.z), 4, "Y")
        b = bmesh.new()
        tube(b, (0, -.45, 0), (0, .45, 0), .32, .32, BRONZE, 20)
        box(b, arm @ Matrix.Translation((0, 0, -d.length / 2 + .1)), (.40, .55, d.length - .3), SHADE, .10)
        box(b, arm @ Matrix.Translation((0, 0, -d.length + .20)), (.42, .9, .34), DARK, .08)
        finish(b, p.name + "_Arm", p)
        clip("Core_Breach_Warning", p, "rotation_euler", [(1, turn_y(s * 26)), (40, turn_y(s * 26)), (75, (0, 0, 0)), (91, (0, 0, 0))])
        for q in (-.60, .60):
            box(bm, c + Vector((s * .30, q, .05)), (1.3, .20, .7), PEARL, .06)
finish(bm, "ClampMounts")

# ================================================================ gallery, stairs, railings
edge = wall_x(DECK_Z) + .02
STAIR_X, STAIR_W, STAIR_Y0, STEPS = 5.75, 1.3, -1.9, 24
run, rise = (DECK_Y - STAIR_Y0) / STEPS, DECK_Z / STEPS
AFT = 11.2
bm = bmesh.new()
for z, flip, mat in ((DECK_Z, False, DECK), (DECK_Z - .22, True, SHADE)):
    for x0, x1, y0, y1 in ((-edge, edge, -HALF_L, DECK_Y), (DECK_X, edge, DECK_Y, AFT), (-edge, -DECK_X, DECK_Y, AFT)):
        q = [bm.verts.new((x, y, z)) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
        bm.faces.new(q[::-1] if flip else q).material_index = mat
rim = [(edge, AFT), (DECK_X, AFT), (DECK_X, DECK_Y), (-DECK_X, DECK_Y), (-DECK_X, AFT), (-edge, AFT)]
loft(bm, [[Vector((x, y, DECK_Z - .26)), Vector((x, y, DECK_Z + .02))] for x, y in rim], BRONZE, closed=False, cap=False)
finish(bm, "Gallery", recalc=False)
bm = bmesh.new()
for s in (1, -1):
    for y in (-9.4, -6.3, -3.1, 0, 3.1, 6.3, 9.4):             # brackets that carry the side walks
        loft(bm, [[Vector((s * x, y + w, z)) for x, z in ((DECK_X + .15, DECK_Z - .23), (edge, DECK_Z - .23), (wall_x(2.7), 2.7), (wall_x(2.8) - .22, 2.8), (edge - .55, DECK_Z - .75), (DECK_X + .15, DECK_Z - .42))] for w in (-.09, .09)], SHADE)
    tube(bm, (s * 3.4, DECK_Y - .25, 0), (s * 3.4, DECK_Y - .25, DECK_Z - .2), .16, .16, SHADE, 16)
    tube(bm, (s * 3.4, DECK_Y - .25, 0), (s * 3.4, DECK_Y - .25, .16), .30, .26, BRONZE, 16)
finish(bm, "GallerySupports")


def railing(b, pts, height=1.05):
    """Handrail, two lines and posts along floor points."""
    pts = [Vector(p) for p in pts]
    sweep(b, [p + Z * height for p in pts], .032, WOOD, 8)
    for h in (.38, .72):
        sweep(b, [p + Z * h for p in pts], .014, BRONZE, 5)
    for i, (p, q) in enumerate(zip(pts, pts[1:])):
        n = max(1, round((q - p).length / 1.55))
        for k in range(n + (i == len(pts) - 2)):
            c = p.lerp(q, k / n)
            tube(b, c, c + Z * height, .022, .018, BRONZE, 6)


bm = bmesh.new()
for s in (1, -1):
    for k in range(STEPS):
        y = STAIR_Y0 + run * (k + .5)
        box(bm, (s * STAIR_X, y, rise * (k + 1) - .025), (STAIR_W, abs(run) + .04, .05), DECK)
        box(bm, (s * STAIR_X, y - run * .5, rise * (k + 1) - .02), (STAIR_W, .03, .046), LIT if k % 4 == 0 else BRONZE)
    for q in (-1, 1):
        x = s * STAIR_X + q * (STAIR_W / 2 + .03)
        loft(bm, [[Vector((x + w, y, max(z + h, 0))) for w, h in ((-.03, -.12), (.03, -.12), (.03, .24), (-.03, .24))] for y, z in ((STAIR_Y0, .12), (DECK_Y, DECK_Z - .05))], PEARL)
finish(bm, "Stairs")
bm = bmesh.new()
GATE = STAIR_X - STAIR_W / 2 - .03
for s in (1, -1):
    for q in (-1, 1):
        x = s * STAIR_X + q * (STAIR_W / 2 + .03)
        railing(bm, [(x, STAIR_Y0, rise), (x, DECK_Y, DECK_Z)])
    railing(bm, [(s * (edge - .1), AFT - .1, DECK_Z), (s * (DECK_X + .08), AFT - .1, DECK_Z), (s * (DECK_X + .08), DECK_Y - .02, DECK_Z)])
railing(bm, [(-GATE, DECK_Y - .08, DECK_Z), (GATE, DECK_Y - .08, DECK_Z)])
finish(bm, "Railings")
bm = bmesh.new()                                 # floor lines: how close is close enough
for s in (1, -1):
    box(bm, (s * 5.3, 6.2, .006), (.08, 9.6, .012), BRONZE)
box(bm, (0, RINGS[0] - 5.3, .006), (3.2, .08, .012), BRONZE)
finish(bm, "FloorLines")

# ================================================================ consoles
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


UP = Vector((0, -12.9, DECK_Z))                  # upper control: two people side by side, the whole core in front of them
bm = bmesh.new()
desk(bm, UP, 2.55, 90, -34, 34, .28, n=25)
dress(bm, UP, 2.55, 90, [(-26, .60, 3, 14), (-13, .62, 5, None), (0, .56, 13, 15), (13, .62, 11, None), (26, .60, 4, 14)], .28)
finish(bm, "Console_Control")
STAND_UP = [UP + Vector((math.cos(math.radians(90 + a)), math.sin(math.radians(90 + a)), 0)) * 2.26 for a in (-17, 17)]
OFF = Vector((-3.0, -7.9, 0))                    # lower desk beside the nose: local readings
bm = bmesh.new()
desk(bm, OFF, .62, 90, -40, 40, .16)
dress(bm, OFF, .62, 90, [(-24, .46, 5, 14), (24, .46, 13, 15)], .16)
finish(bm, "Console_Local")
WHEEL = Vector((-4.45, -6.6, 1.12))              # the shut-off: a wheel anyone can turn, working the shield plates by cable alone
bm = bmesh.new()
loft(bm, [[WHEEL + Vector((a * w, c * w - .02, z - 1.12)) for a, c in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for z, w in ((0, .34), (.12, .34), (.14, .24), (1.36, .20), (1.44, .16))], PEARL)
box(bm, WHEEL + Vector((0, -.02, -.72)), (.49, .49, .10), BLUE, .01)
tube(bm, WHEEL + Vector((0, -.15, 0)), WHEEL + Vector((0, -.32, 0)), .09, .07, BRONZE, 16)
sweep(bm, smooth([WHEEL + Vector((.1, .2, -.95)), WHEEL + Vector((.4, .6, -1.03)), Vector((-2.2, RINGS[0] - 3.3, .09)), Vector((-1.1, RINGS[0] - 3.4, .12)), Vector((-.6, RINGS[0] - 3.4, .5))], 5), .06, BRONZE, 8)
finish(bm, "ShutOff_Post")
p = pivot("ShutOff_Wheel", WHEEL + Vector((0, -.34, 0)))
b = bmesh.new()
revolve(b, [(.25, 0), (.27, -.02), (.29, 0), (.27, .02)], HEAT, LOCAL, 28)
for a in (90, 210, 330):
    tube(b, (0, 0, 0), (.27 * math.cos(math.radians(a)), 0, .27 * math.sin(math.radians(a))), .018, .015, BRONZE, 8)
tube(b, (0, -.04, 0), (0, .04, 0), .06, .05, BRONZE, 14)
finish(b, "ShutOff_Wheel_Rim", p)
clip("Core_Shutdown", p, "rotation_euler", [(1, (0, 0, 0)), (60, turn_y(-540)), (150, turn_y(-540))])

# ================================================================ heat, power and coolant
bm = bmesh.new()
for s in (1, -1):
    wx = wall_x(3.55) - .42
    for r in RINGS:
        a = Vector((s * 2.2, r, AXIS + 4.5))     # heat: dark red ducts from the coils, over the ceiling and aft to the radiators on the hull
        sweep(bm, smooth([a, a + Vector((s * .15, 0, .7)), Vector((s * 2.9, r + .3, 11.45)), Vector((s * 3.0, r + 1.3, 11.6)), Vector((s * 3.0, HALF_L - .1, 11.6))], 6), .28, HEAT, 12)
        tube(bm, a - Vector((s * .05, 0, .25)), a + Vector((s * .03, 0, .2)), .42, .38, BRONZE, 16)
        for q in (-.24, 0, .24):                 # power: bronze bars from each coil to the wall, then aft to the engines in the arms
            z = 3.55 + q * .9
            a = Vector((s * 4.72, r + q, AXIS - 2.0))
            sweep(bm, smooth([a, a + Vector((s * .8, 0, -.05)), Vector((s * (wx - .4), r + q, z)), Vector((s * wx, r + .7 + q, z)), Vector((s * wx, r + 1.6, z))], 4), .055, BRONZE, 8)
    for q in (-.24, 0, .24):
        sweep(bm, [Vector((s * wx, y, 3.55 + q * .9)) for y in (RINGS[0] + 1.6, HALF_L - .05)], .055, BRONZE, 8)
    for y in np.arange(RINGS[0] + 2.6, 12, 2.45):
        box(bm, (s * (wx + .18), y, 3.55), (.42, .16, .72), DARK, .03)
finish(bm, "HeatAndPower")
bm = bmesh.new()                                 # coolant, port side: tanks, a pump and blue pipes to the coils
MAIN = Vector((7.55, 0, 2.95))
for y in (.9, 2.7, 4.5):
    c = Vector((8.1, y, 0))
    revolve(bm, [(0, .15), (.55, .15), (.70, .35), (.72, 1.9), (.55, 2.25), (.2, 2.42), (0, 2.42)], [DARK, DARK, PEARL, PEARL, PEARL, BRONZE], Matrix.Translation(c), 24, closed=False)
    revolve(bm, [(.735, .85), (.735, 1.25), (.70, 1.25), (.70, .85)], BLUE, Matrix.Translation(c), 24)
    box(bm, c + Z * .08, (1.45, 1.5, .16), DARK, .03)
    box(bm, c + Vector((-.73, 0, 1.55)), (.05, .10, .55), DARK, .01)
    box(bm, c + Vector((-.755, 0, 1.45)), (.02, .055, .30), FIELD)
    sweep(bm, smooth([c + Z * 2.4, c + Vector((-.1, 0, 2.75)), MAIN + Y * (y + .3)], 5), .09, BLUE, 10)
sweep(bm, smooth([Vector((4.3, RINGS[0], AXIS - 2.72)), Vector((4.85, RINGS[0] + .25, 2.80)), Vector((4.95, RINGS[0] + 1.6, 2.80)), Vector((5.4, -.45, 2.85)), Vector((7.0, -.25, 2.9)), MAIN + Y * .5, MAIN + Y * 2, MAIN + Y * (RINGS[1] - 1.0), Vector((7.0, RINGS[1] - .1, 2.9)), Vector((5.2, RINGS[1], 2.75)), Vector((4.3, RINGS[1], AXIS - 2.72))], 6), .14, BLUE, 12)
for r in RINGS:
    tube(bm, (4.75, r, AXIS - 2.78), (4.2, r, AXIS - 2.70), .24, .26, BRONZE, 14)
finish(bm, "Coolant")
bm = bmesh.new()
PUMP = Vector((8.3, 6.35, 1.15))
tube(bm, PUMP - X * .45, PUMP + X * .35, .52, .52, PEARL, 24)
box(bm, PUMP - Z * .80, (.95, 1.0, .7), SHADE, .06)
sweep(bm, smooth([PUMP + Z * .45, PUMP + Vector((-.2, -.1, 1.3)), MAIN + Y * 6.0], 5), .13, BLUE, 10)
finish(bm, "Pump")
pump = pivot("Pump_Wheel", PUMP - X * .48)
b = bmesh.new()
tube(b, (0, 0, 0), (.06, 0, 0), .42, .42, BRONZE, 24)
for k in range(5):
    a = 2 * math.pi * k / 5
    box(b, (-.02, .24 * math.cos(a), .24 * math.sin(a)), (.05, .13, .13), DARK, .02)
finish(b, "Pump_Wheel_Disc", pump)
clip("Core_Idle", pump, "rotation_euler", [(1, (0, 0, 0)), (121, (math.radians(360), 0, 0))], linear=True)

# ================================================================ workshop, starboard side
BX = -8.1
tx = .20 - wall_x(1.7)
bm = bmesh.new()
box(bm, (BX, -1.3, .92), (.85, 3.6, .07), WOOD, .02)
for y in (-2.95, -1.3, .35):
    box(bm, (BX - .02, y, .45), (.74, .08, .88), SHADE, .02)
box(bm, (BX - .05, -2.1, .62), (.70, 1.5, .48), PEARL, .02)
for k in range(3):
    box(bm, (BX + .31, -2.6 + k * .5, .62), (.03, .44, .42), PALE, .01)
    box(bm, (BX + .335, -2.6 + k * .5, .74), (.03, .20, .03), BRONZE, .008)
box(bm, (tx - .05, -1.3, 1.72), (.06, 3.4, 1.05), BLUE, .02)       # tool board: every tool has its place
for k in range(7):
    y, up = -2.75 + k * .36, .05 * (k % 3)
    tube(bm, (tx, y, 1.42), (tx, y, 1.72 + up), .018, .018, WOOD if k % 2 else DARK, 8)
    tube(bm, (tx, y, 1.70), (tx, y, 2.02 + up), .010, .010, BRONZE, 8)
    box(bm, (tx, y, 2.04 + up), (.03, .09 if k % 2 else .05, .05), BRONZE, .008)
box(bm, (BX + .02, -.35, 1.02), (.34, .26, .14), SHADE, .03)       # a vice, a coil segment on the bench, a lamp
box(bm, (BX + .02, -.35, 1.14), (.20, .10, .14), DARK, .02)
revolve(bm, [(.16, -.06), (.24, -.06), (.24, .06), (.16, .06)], BRONZE, Matrix.Translation((BX - .02, .1, 1.015)), 20)
tube(bm, (BX - .1, -2.75, .955), (BX - .1, -2.75, .975), .10, .10, DARK, 16)
sweep(bm, smooth([Vector((BX - .1, -2.75, .97)), Vector((BX - .15, -2.78, 1.35)), Vector((BX, -2.6, 1.62)), Vector((BX + .16, -2.45, 1.58))], 5), .016, SHADE, 8)
tube(bm, (BX + .16, -2.45, 1.60), (BX + .22, -2.41, 1.52), .05, .08, PEARL, 14)
finish(bm, "Workbench")
bm = bmesh.new()                                 # rack of spare cells: small ones, asleep, a warm guide light above
for y in (2.0, 5.2):
    box(bm, (BX, y, 1.3), (.95, .09, 2.6), SHADE, .02)
for z in (.25, 1.05, 1.85):
    box(bm, (BX, 3.6, z - .03), (.95, 3.15, .06), SHADE, .01)
    for k in range(4):
        y = 2.45 + k * .77
        tube(bm, (BX - .4, y, z + .27), (BX + .35, y, z + .27), .26, .26, PEARL, 18)
        tube(bm, (BX + .32, y, z + .27), (BX + .42, y, z + .27), .29, .27, BRONZE, 18)
        tube(bm, (BX + .41, y, z + .27), (BX + .435, y, z + .27), .14, .14, BLUE, 14)
box(bm, (BX, 3.6, 2.58), (.95, 3.3, .08), PEARL, .02)
box(bm, (BX + .42, 3.6, 2.53), (.05, 2.9, .03), LIT)
finish(bm, "SpareCells")
bm = bmesh.new()
for y, w, h in ((-10.6, 1.5, .95), (-9.2, 1.0, .75)):         # crates near the door, with feet and straps
    box(bm, (7.5, y, h / 2 + .08), (1.0, w * .8, h), PEARL, .05)
    box(bm, (7.5, y, h / 2 + .08), (1.03, .10, h + .03), BLUE, .01)
    box(bm, (7.5, y, .05), (.9, w * .7, .10), DARK, .02)
CART = Vector((-7.6, 7.9, 0))
box(bm, CART + Z * .42, (.80, 1.5, .08), SHADE, .02)
for a in (-.3, .3):
    for c in (-.55, .55):
        tube(bm, CART + Vector((a - .04, c, .14)), CART + Vector((a + .04, c, .14)), .14, .14, DARK, 14)
        tube(bm, CART + Vector((a, c, .14)), CART + Vector((a, c, .40)), .02, .02, BRONZE, 8)
sweep(bm, [CART + Vector(q) for q in ((-.3, -.75, .45), (-.3, -.95, 1.0), (.3, -.95, 1.0), (.3, -.75, .45))], .022, WOOD, 8)
box(bm, CART + Vector((0, .1, .62)), (.5, .7, .32), BRONZE, .04)
finish(bm, "CratesAndCart")
bm = bmesh.new()                                 # status pictures beside both doors, and breathing masks by the lower one
for s in (1, -1):
    for x, z, w, h, pic in ((3.1, 1.95, 1.86, .98, 5 if s > 0 else 3), (3.0, DECK_Z + 1.75, 1.76, .86, 13 if s > 0 else 11)):
        m = Matrix.Translation((s * x, -HALF_L + .10, z)) @ Matrix((-X, Z, Y)).transposed().to_4x4()
        box(bm, m @ Matrix.Translation((0, 0, -.04)), (w + .14, h + .14, .08), DARK, .025)
        screen(bm, m @ Matrix.Translation((0, 0, .006)), w, h, pic, (0, .24, 1, .76))
    for k in range(3):
        c = Vector((s * (5.2 + k * .55), -HALF_L + .12, 1.65))
        box(bm, c, (.42, .16, .55), PEARL, .04)
        box(bm, c + Vector((0, .085, .05)), (.26, .02, .24), GLASS, .008)
        box(bm, c + Vector((0, .085, -.18)), (.30, .02, .05), BRONZE, .008)
finish(bm, "WallFittings")

# ================================================================ warning lights: folded almost to nothing until they are needed
places = [(s * (wall_x(z) - .10), y, z, s) for s in (1, -1) for y in (-7.85, -1.55, 4.7) for z in (3.05, 8.05)]
b = bmesh.new()
box(b, (0, 0, 0), (.10, 1.9, .12), ALARM, .03)
lamp = None
bm = bmesh.new()
for n, (x, y, z, s) in enumerate(places, 1):
    lamp = ob = finish(b, "Alarm_01", loc=(x, y, z)) if n == 1 else lamp
    ob = lamp if n == 1 else instance(lamp, f"Alarm_{n:02d}", (x, y, z))
    clip("Core_Breach_Warning", ob, "scale", [(f, (1, v, 1)) for f, v in ((1, .02), (8, 1), (24, 1), (31, .02), (38, 1), (54, 1), (61, .02), (68, 1), (84, 1), (91, .02))])
    box(bm, (x + s * .06, y, z), (.12, 2.1, .24), DARK, .03)
finish(bm, "AlarmHousings")

# ================================================================ nodes and collision
empty("Entry_01", (0, -HALF_L + .6, 0), (0, 1, 0))
empty("Entry_02", (0, -HALF_L + .6, DECK_Z), (0, 1, 0))
for i, q in enumerate(STAND_UP, 1):
    empty(f"Stand_{i:02d}", q, (q - UP).normalized())
empty("Interact_01", WHEEL + Vector((0, -.95, -1.12)), (0, 1, 0))                 # the shut-off wheel
empty("Interact_02", OFF + Vector((0, .33, 0)), (0, 1, 0))
empty("Interact_03", (BX + .85, -1.3, 0), (-1, 0, 0))                             # workbench
empty("Interact_04", (BX + 1.1, 3.6, 0), (-1, 0, 0))                              # spare cells
empty("Interact_05", (PUMP.x - 1.1, PUMP.y, 0), (1, 0, 0))                        # coolant pump
empty("Ship_Origin", -SHIP_AT, (0, -1, 0))       # where the ship's own origin lies, seen from this room
solid("Collision_Floor", (0, 0, -.1), (2 * WIDE, 2 * HALF_L, .2))
solid("Collision_Ceiling", (0, 0, TALL + .1), (2 * WIDE, 2 * HALF_L, .2))
for s, t in ((1, "P"), (-1, "S")):
    solid(f"Collision_Wall_{t}", (s * (WIDE + .1), 0, TALL / 2), (.4, 2 * HALF_L, TALL))
    convex(f"Collision_WallFoot_{t}", [Vector((s * x, y, z)) for y in (-HALF_L, HALF_L) for x, z in ((wall_x(.05), 0), (wall_x(2.4), 2.4), (WIDE + .1, 0), (WIDE + .1, 2.4))])
    solid(f"Collision_Walk_{t}", (s * (DECK_X + edge) / 2, (DECK_Y + AFT) / 2, DECK_Z - .11), (edge - DECK_X, AFT - DECK_Y, .22))
    solid(f"Collision_WalkRail_{t}", (s * (DECK_X + .08), (DECK_Y + AFT) / 2, DECK_Z + .55), (.08, AFT - DECK_Y, 1.1))
    solid(f"Collision_WalkEnd_{t}", (s * (DECK_X + edge) / 2, AFT - .1, DECK_Z + .55), (edge - DECK_X, .08, 1.1))
    convex(f"Collision_Stair_{t}", [Vector((s * STAIR_X + q * STAIR_W / 2, y, z)) for q in (-1, 1) for y, z in ((STAIR_Y0, 0), (DECK_Y, DECK_Z), (DECK_Y, DECK_Z - .3), (STAIR_Y0 - .5, 0))])
    for q, u in ((-1, "A"), (1, "B")):
        convex(f"Collision_StairRail_{t}{u}", [Vector((s * STAIR_X + q * (STAIR_W / 2 + .03) + w, y, z)) for w in (-.03, .03) for y, z in ((STAIR_Y0, 0), (STAIR_Y0, 1.2), (DECK_Y, DECK_Z), (DECK_Y, DECK_Z + 1.05))])
    solid(f"Collision_Post_{t}", (s * 3.4, DECK_Y - .25, DECK_Z / 2), (.4, .4, DECK_Z))
    for i, r in enumerate(RINGS, 1):
        solid(f"Collision_Cradle_{i}{t}", (s * 2.8, r, .95), (3.7, 1.2, 1.9))
solid("Collision_FrontDeck", (0, (DECK_Y - HALF_L) / 2, DECK_Z - .11), (2 * edge, HALF_L + DECK_Y, .22))
solid("Collision_FrontRail", (0, DECK_Y - .08, DECK_Z + .55), (2 * GATE, .08, 1.1))
circle = [(math.cos(a), math.sin(a)) for a in np.linspace(0, 2 * math.pi, 17)[:-1]]
for i, r in enumerate(RINGS, 1):
    convex(f"Collision_Ring_{i}", [Vector((5.25 * c, r + q, AXIS + 5.25 * s)) for c, s in circle for q in (-.65, .65)])
convex("Collision_Cells", [Vector((4.4 * c, q, AXIS + 4.4 * s)) for c, s in circle for q in (RINGS[0] - 3.4, HALF_L)])
convex("Collision_Nose", [Vector((r * c, RINGS[0] + q, AXIS + r * s)) for c, s in circle for r, q in ((3.4, -3.3), (1.5, -4.2), (.3, -5.3))])
solid("Collision_NoseFoot", (0, RINGS[0] - 3.3, 1.2), (1.5, 1.6, 2.4))
for n, (z0, z1, w, z, h) in enumerate(((0, DECK_Z, DOORS[0][2], 0, DOORS[0][3]), (DECK_Z, TALL, DOORS[1][2], DECK_Z, DOORS[1][3])), 1):
    for s, t in ((1, "P"), (-1, "S")):
        solid(f"Collision_Front_{n}{t}", (s * (w / 2 + WIDE) / 2, -HALF_L - .15, (z0 + z1) / 2), (WIDE - w / 2, .3, z1 - z0))
    top = z + h + .02
    solid(f"Collision_Front_{n}M", (0, -HALF_L - .15, (top + z1) / 2), (w, .3, z1 - top))
solid("Collision_Aft", (0, HALF_L + .15, TALL / 2), (2 * WIDE, .3, TALL))
for ob in [o for o in root.children if o.name.startswith("Console_")]:
    pts = [v.co for v in ob.data.vertices]
    cuts = np.linspace(min(p.x for p in pts), max(p.x for p in pts), 5)
    for k, (a, b) in enumerate(zip(cuts, cuts[1:]), 1):
        convex(f"Collision_{ob.name}_{k}", [p for p in pts if a - .12 <= p.x <= b + .12])
solid("Collision_ShutOff", WHEEL + Vector((0, -.05, -.42)), (.6, .7, 1.4))
solid("Collision_Workbench", (BX, -1.3, .48), (.85, 3.6, .96))
solid("Collision_SpareCells", (BX, 3.6, 1.3), (.95, 3.3, 2.6))
solid("Collision_Tanks", (8.1, 2.7, 1.2), (1.5, 5.2, 2.4))
solid("Collision_Pump", PUMP - Z * .3, (1.1, 1.1, 1.7))
solid("Collision_Crates", (7.5, -9.95, .5), (1.05, 2.4, 1.0))
solid("Collision_Cart", CART + Z * .5, (.85, 1.9, 1.0))
hidden(solid("Trigger_01", (0, -HALF_L, 1.1), (2.2, 2.0, 2.2)))
hidden(solid("Trigger_02", (0, -HALF_L, DECK_Z + 1.1), (1.7, 2.0, 2.2)))
tidy(root)
bpy.context.view_layer.update()
export(root, os.path.join(HERE, "common_resolve_engine_room.glb"))

# ================================================================ pictures
studio()
scene.world.node_tree.nodes["Background"].inputs[1].default_value = 1.1
camera(bloom=.25)
scene.eevee.use_raytracing = True
scene.eevee.shadow_pool_size = "1024"
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "common_resolve_engine_room.blend"))
if "norender" not in ARGS:
    REACH = {"upper_arm_L": [(Y, 33), (X, -30)], "upper_arm_R": [(Y, -33), (X, -30)], "forearm_L": [(X, -71)], "forearm_R": [(X, -71)], "head": [(X, 8)], "hand_L": [(X, 15)], "hand_R": [(X, 15)]}
    for q, c in zip(STAND_UP, ("moss", "slate")):
        d = q - UP
        officer(c, q, math.degrees(math.atan2(d.y, d.x)) + 90, REACH)
    officer("moss", (BX + .82, -1.0, 0), -90, REACH)
    officer("plum", (-1.0, -9.0, 0), 150)
    officer("moss", (.1, -9.5, 0), 215)
    officer("moss", (7.6, -1.5, DECK_Z), -100)
    officer("slate", (PUMP.x - 1.3, PUMP.y, 0), 90)
    for x, y, z, e, w in ((0, -9.5, 11.6, 1100, 5), (6.6, -3, 10.6, 620, 4), (-6.6, -3, 10.6, 620, 4), (6.6, 6, 10.6, 620, 4), (-6.6, 6, 10.6, 620, 4)):
        light("AREA", (x, y, z), e, (1, .88, .74), target=(x * .9, y + .01, 0), size=w)
    for x, y in ((0, -10.7), (7.9, -4), (7.9, 3), (-7.9, -4), (-7.9, 3)):
        light("AREA", (x, y, 4.2), 190, (1, .86, .70), target=(x, y + .01, 0), size=1.6)
    for y in (0, 3, 6, 10):
        for x in (4.6, -4.6):
            light("POINT", (x, y, AXIS + .2), 170, (.25, .45, 1), size=1.2).data.use_shadow = False
    light("POINT", (0, -9.8, 2.4), 260, (.9, .92, 1), size=1.5).data.use_shadow = False
pose("Core_Idle", .3)
shot("62_engine_room", (8.0, -11.3, 7.2), (-1.6, 0, 3.7), 17)
shot("62_engine_room_floor", (-7.0, -11.6, 1.75), (1.2, 0, 4.7), 17)
pose("Core_Charge")
shot("63_engine_core", (-7.7, -8.0, 7.0), (.6, .6, 5.1), 18)
pose("Core_Charge", 0)
pose("Core_Shutdown")
shot("63_engine_core_shutdown", (-7.7, -8.0, 7.0), (.6, .6, 5.1), 18)
pose("Core_Shutdown", 0)
pose("Core_Breach_Warning", .9)
for x, y, z, _ in places:                        # what the warning lights would throw into the room
    light("POINT", (x * .94, y, z), 110, (1, .08, .04), size=.5).data.use_shadow = False
shot("63_engine_core_warning", (-7.7, -8.0, 7.0), (.6, .6, 6.0), 17)
print("DONE")
