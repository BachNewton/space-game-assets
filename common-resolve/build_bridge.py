"""Builds the bridge of the Common Resolve as a walkable room, true to scale.

Run through the queue:  python ..\\tools\\run_blender.py build_bridge.py [draft] [views=12,13] [norender]

Seven stations (crew-profile.md): command two steps up in the middle, helm and operations low and to either
side of the view ahead, and sciences, communications, tactical and engineering turned inwards, so the crew see each other.
Visitors stand behind the rail. Nine tall windows sweep round the front inside the crown that build_ship.py puts over the room.
Origin on the floor in the middle of the room, forward along -Y, metres. Ship position: see SHIP_AT below.
Writes common_resolve_bridge.blend, common_resolve_bridge.glb and renders 12 to 14.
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


# ================================================================ where the room sits in the ship
A, FRONT, REAR = 7.2, 6.4, 5.6                   # half width, and distance from the origin to the front and back walls
SKIN = .30                                       # wall thickness
SHIP_AT = Vector((0, -55.0, 10.2))                # the floor lies just above the ship's upper hull, inside the bridge crown
PANES_N, BAND_END = 9, -1.5                      # windows in the band, and how far aft (y) it wraps on each side

new_root("CommonResolveBridge")
displays(1.35)
CLOTH = extra("Seat cloth", (.030, .055, .10), 0, .8)
WOOD = extra("Warm composite", (.21, .105, .052), 0, .5)
LEAF = extra("Leaves", (.045, .16, .040), 0, .65)
DECK = extra("Deck covering", (.13, .15, .18), 0, .75)

KEYS = (0, .24, .32, .60, .80, 1.0)
PROFILE = {"front": ((0, 0), (0, .24), (.06, .36), (1.05, 3.25), (1.50, 3.45), (2.40, 3.60)),      # distance in from the wall line, height
           "side": ((0, 0), (.02, .96), (.04, 1.10), (.16, 1.84), (.70, 2.90), (1.50, 3.30)),
           "rear": ((0, 0), (0, .96), (0, 1.10), (.05, 1.92), (.35, 2.85), (1.2, 3.25))}


def plan(v):
    c, s = math.cos(2 * math.pi * v), math.sin(2 * math.pi * v)
    n, b = (2.6, FRONT) if s < 0 else (3.4, REAR)
    rho = (abs(c) ** n + abs(s) ** n) ** (-1 / n)
    return A * c * rho, b * s * rho, abs(c * rho) ** n, s < 0


def wall(u, v):
    x, y, side, ahead = plan(v % 1.0)
    get = lambda name, j: curve([(a, p[j]) for a, p in zip(KEYS, PROFILE[name])], u)
    if ahead:                                    # one sweeping band that leans in towards the middle of the room
        k = ease(.2, 1.4, -y)
        d = Vector((x, y, 0))
        p = d * (1 - (get("side", 0) * (1 - k) + get("front", 0) * k) / d.length)
        p.z = get("side", 1) * (1 - k) + get("front", 1) * k
        return p
    k = 1 - side
    lean = get("side", 0) * ease(0, .6, side)
    return Vector((x - math.copysign(min(lean, abs(x)), x), y - get("rear", 0) * k, get("side", 1) * (1 - k) + get("rear", 1) * k))


VS = np.linspace(.5, 1.0, 2001)                  # equal steps along the front wall
XY = np.array([plan(v)[:2] for v in VS[:-1]] + [(A, 0)])
ARC = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(XY, axis=0), axis=1))])
S0 = float(np.interp(-BAND_END, -XY[:1000, 1], ARC[:1000]))
SHARE = np.array([.85, .95, 1, 1.05, 1.3, 1.05, 1, .95, .85])      # window widths, widest in the middle
EDGE_S = S0 + (ARC[-1] - 2 * S0) * np.concatenate([[0], np.cumsum(SHARE)]) / SHARE.sum()      # the pillars stand on these
v_arc = lambda s_: float(np.interp(s_, ARC, VS))


def v_rear(x):
    lo, hi = 0.0, .5
    for _ in range(40):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if plan(mid)[0] > x else (lo, mid)
    return lo


VB = np.linspace(0, .5, 1001)                    # equal steps along the back and sides too, so the corners stay round
XB = np.array([plan(v)[:2] for v in VB])
AB = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(XB, axis=0), axis=1))])
BACK_V = [round(float(np.interp(a, AB, VB)), 5) for a in np.linspace(0, AB[-1], 33)]
UPPER = lambda u, v: BLUE if u < .235 else PALE
room = Skin(wall, [0, .08, .16, .24, .28, .32, .39, .46, .53, .60, .67, .74, .80, .86, .90, .95, 1.0],
            sorted(set([round(v_arc(a), 5) for a in np.linspace(0, ARC[-1], 46)] + BACK_V)),
            9, UPPER, thick=SKIN, sign=1)
if room.normal(.1, 0.02).x < 0:
    room.sign = -1
PANES = []
for i, (a, b) in enumerate(zip(EDGE_S, EDGE_S[1:])):
    PANES.append(f"Pane{i + 1}")
    mid, wide = (a + b) / 2, (b - a) / 2 - .075
    ring = []
    for k in range(160):
        p, q = (math.copysign(abs(t) ** (2 / 9), t) for t in (math.cos(2 * math.pi * k / 160), math.sin(2 * math.pi * k / 160)))
        ring.append((.460 + p * .132, v_arc(mid + q * wide)))
    room.area(PANES[-1], even(ring, 28), None)
DOOR_W, DOOR_H, STEP = 1.7, 2.12, .16
z_rear = [(0, 0), (.24, .96), (.32, 1.10), (.60, 1.92), (.80, 2.62)]


def u_rear(z):
    lo, hi = 0, 1
    for _ in range(40):
        m = (lo + hi) / 2
        lo, hi = (m, hi) if wall(m, .25).z < z else (lo, m)
    return lo


sq = lambda k, n, e: [math.copysign(abs(t) ** (2 / e), t) for t in (math.cos(2 * math.pi * k / n), math.sin(2 * math.pi * k / n))]
room.area("Door", even([(u_rear(STEP + DOOR_H / 2 + p * DOOR_H / 2), v_rear(q * DOOR_W / 2)) for p, q in (sq(k, 200, 12) for k in range(200))], 32), None)
room.band("Cove", .925, .965, LIT)
room.ring(.245, .035, .015, BRONZE)
for x in (-6.4, -4.6, -2.7, 2.7, 4.6, 6.4):
    room.seam([(u, v_rear(x)) for u in np.linspace(.26, .90, 10)], .03, .015)
room.solve()
bm = bmesh.new()
room.emit(bm)
for w in PANES:
    room.jamb(bm, w, SHADE, 0, SKIN)
    room.trim(bm, w, DARK, .028, .03, 6)
room.jamb(bm, "Door", BRONZE, 0, .30)
room.trim(bm, "Door", BRONZE, .05, .035, 6)
for v in bm.verts:                               # the frame runs flat over the threshold, so nobody trips
    if abs(v.co.x) < DOOR_W / 2 + .02 and v.co.y > REAR - .7 and STEP - .10 < v.co.z < STEP + .06:
        v.co.z = STEP + .004
ends = [wall(1.0, v) for v in room.vs[:-1]]      # ceiling, rising to a calm oval over the middle
centre = Vector((0, .55, 0))
loops = []
for t in (0, .18, .36, .40, .46, .50, .75, .97):
    loops.append([p if t == 0 else Vector((p.x + (centre.x - p.x) * t, p.y + (centre.y - p.y) * t, p.z + (3.66 - p.z) * math.sin(min(t, .5) * math.pi) ** .9 + (.07 if .39 < t else 0))) for p in ends])
loft(bm, loops, lambda i, k: (PALE, PALE, BRONZE, LIT, BRONZE, PALE, PALE)[i], cap=True)
finish(bm, "Walls", recalc=False, sharp=40)
bm = bmesh.new()
room.emit(bm, pick=PANES, offset=.16, mat=GLASS)
finish(bm, "WindowGlass", recalc=False)

# frames between the windows run on over the ceiling; lighter ones divide the side and back walls
bm = bmesh.new()
stations_v = [(v_arc(s_), .065, .15) for s_ in EDGE_S] + [(v, .045, .06) for v in (.03, .47)] + [(v_rear(x), .045, .06) for x in (-5.6, -3.65, -1.7, 1.7, 3.65, 5.6)]
for v, w, d in stations_v:
    rows = []
    for u in np.linspace(.26, .915, 14):
        p, n = wall(u, v), room.normal(u, v)
        t = (wall(u + .01, v) - wall(u - .01, v)).normalized()
        o = t.cross(n)
        rows.append([p + o * w + n * .02, p + o * w * .8 - n * d, p - o * w * .8 - n * d, p - o * w + n * .02])
    loft(bm, rows, SHADE if d < .08 else PALE)
finish(bm, "Frames")

# armoured shutters: stowed in the hull below the sill, they rise like lower eyelids in the gap between wall and crown
shutters = []
for i, (a, b) in enumerate(zip(EDGE_S, EDGE_S[1:])):
    off = SKIN + (.112 if i % 2 else .06)        # neighbours overlap
    grid = [[wall(u, v_arc(s_)) + room.normal(u, v_arc(s_)) * off for s_ in np.linspace(a - .04, b + .04, 5)] for u in np.linspace(.312, .612, 6)]
    c = wall(.46, v_arc((a + b) / 2))
    t = (wall(.59, v_arc((a + b) / 2)) - wall(.33, v_arc((a + b) / 2))).normalized()
    n = room.normal(.46, v_arc((a + b) / 2))
    m = bmesh.new()
    loft(m, [[p - c for p in row] + [p - c + n * .045 for p in reversed(row)] for row in grid], SHADE)
    for row in grid[1:-1]:                       # ribs on the inner face
        sweep(m, [p - c - n * .005 for p in row[0:5]], .022, DARK, 6)
    down, late = c - t * 3.55, abs(i - PANES_N // 2) * 3
    s = finish(m, f"Shutter_{i + 1:02d}", loc=down)
    shutters.append(s)
    clip("Shutters_Close", s, "location", [(1, tuple(down)), (6 + late, tuple(down)), (44 + late, tuple(c)), (60, tuple(c))])

# ================================================================ floor, visitors' deck, step, door and corridor
deck_edge = lambda x: 3.02 - .012 * x * x
CMD = Vector((0, -1.25, .36))                    # the captain's place, two steps up, so the crew ahead never hide the view
outline = [plan(k / 120)[:2] for k in range(120)]
floor = Skin(lambda u, v: Vector((v, u, 0)), list(np.linspace(-FRONT, REAR, 13)), list(np.linspace(-A, A, 15)), 1.0, DECK, closed=False, sign=1)
floor.area("Room", [(y, x) for x, y in outline], DECK)
oval = lambda a, b, cy: [(cy + b * math.sin(t), a * math.cos(t)) for t in np.linspace(0, 2 * math.pi, 48, endpoint=False)]
floor.area("RingOut", oval(2.02, 2.02, CMD.y), BRONZE)
floor.area("RingIn", oval(1.98, 1.98, CMD.y), DECK)
floor.area("CarpetOut", oval(1.86, 1.86, CMD.y), CLOTH)
floor.area("Path", [(CMD.y + 1.9, -.55), (CMD.y + 1.9, .55), (deck_edge(0) + .1, .55), (deck_edge(0) + .1, -.55)], CLOTH)
floor.solve()
bm = bmesh.new()
floor.emit(bm, pick=["Room", "RingOut", "RingIn", "CarpetOut", "Path"])
back = [(x, y) for x, y in outline if y > deck_edge(x) + .03]
back.sort(key=lambda q: -math.atan2(q[1] - 3.0, q[0]))
edge = [(x, deck_edge(x)) for x in np.linspace(back[-1][0], back[0][0], 24)]
upper = [Vector((x, y, STEP)) for x, y in edge] + [Vector((x, y, STEP)) for x, y in back]
f = bm.faces.new([bm.verts.new(p) for p in upper])
f.material_index = DECK
loft(bm, [[Vector((x, y, 0)), Vector((x, y, STEP - .045))] for x, y in edge], SHADE, closed=False, cap=False)
loft(bm, [[Vector((x, y + .02, STEP - .05)), Vector((x, y - .025, STEP - .045)), Vector((x, y - .025, STEP + .006)), Vector((x, y + .05, STEP + .006))] for x, y in edge], BRONZE)
loft(bm, [[Vector((x, y - .006, .06)), Vector((x, y - .006, .085))] for x, y in edge], LIT, closed=False, cap=False)
finish(bm, "Floor", recalc=False)
bm = bmesh.new()
for r_, z0, z1 in ((1.62, 0, .18), (1.26, .18, .36)):
    revolve(bm, [(r_ - .05, z0), (r_ - .05, z1 - .06), (r_, z1 - .05), (r_, z1 - .012), (r_ - .015, z1), (0, z1)], [LIT if z0 == 0 else SHADE, SHADE, BRONZE, BRONZE, DECK], Matrix.Translation((0, CMD.y, 0)), 48, closed=False)
finish(bm, "CommandDais")

leaves = []
wall_y = REAR + .10
for s in (1, -1):
    p = pivot(f"Door_01_{'P' if s > 0 else 'S'}", (0, wall_y, STEP))
    b = bmesh.new()
    box(b, (s * .43, .05, DOOR_H / 2), (.86, .09, DOOR_H + .04), PALE, .02)
    box(b, (s * .43, .0, 1.35), (.42, .03, .75), SHADE, .012)
    box(b, (s * .43, -.012, 1.35), (.30, .03, .60), GLASS, .012)
    box(b, (s * .43, 0, .48), (.70, .03, .05), BLUE, .01)
    box(b, (s * .10, -.02, 1.02), (.035, .05, .34), BRONZE, .012)
    finish(b, p.name + "_Leaf", p)
    solid(f"Collision_{p.name}", (s * .43, .05, DOOR_H / 2), (.86, .12, DOOR_H), p)
    clip("Door_01_Open", p, "location", [(1, (0, wall_y, STEP)), (24, (s * .84, wall_y, STEP))])
bm = bmesh.new()                                 # a finished stretch of corridor behind the door
y0, y1 = REAR + .22, REAR + 3.4
prof = [(-1.25, 0), (-1.35, .5), (-1.35, 1.7), (-1.05, 2.25), (-.5, 2.42), (.5, 2.42), (1.05, 2.25), (1.35, 1.7), (1.35, .5), (1.25, 0)]
rows = [[Vector((x, y, STEP + z)) for x, z in prof] for y in np.linspace(y0, y1, 5)]
loft(bm, rows, lambda i, k: (BLUE, PALE, PALE, PALE, LIT if i in (1, 2) else PALE, PALE, PALE, PALE, BLUE, DECK)[k], cap=False)
f = bm.faces.new([bm.verts.new(p) for p in rows[-1]])
f.material_index = PALE
box(bm, (0, y1 - .03, STEP + 1.06), (1.7, .06, 2.12), SHADE, .02)
box(bm, (0, y1 - .07, STEP + 1.06), (.02, .04, 2.0), DARK)
box(bm, (0, y0 + .02, STEP + DOOR_H + .16), (2.7, .04, .30), SHADE)     # collar between the wall and the corridor
for s in (1, -1):
    box(bm, (s * 1.10, y0 + .02, STEP + 1.1), (.52, .04, 2.2), SHADE)
finish(bm, "Corridor", recalc=False)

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


STATIONS = {}
def station(name, seat_at, face, screens, lift=0.0, gap=.31, R=.66, sweep_=50):
    f = Vector((math.cos(math.radians(face)), math.sin(math.radians(face)), 0))
    K = Vector((*seat_at, 0)) - f * (R - gap)
    b = bmesh.new()
    desk(b, K[:2], R, face, -sweep_, sweep_, lift)
    dress(b, K[:2], R, face, screens, lift)
    STATIONS[name] = Vector((*seat_at, 0)), face
    return finish(b, "Console_" + name)


HELM = Vector((-2.40, -3.35, 0))
station("Helm", HELM[:2], -90, [(-33, .60, 13, 14), (0, .62, 9, 15), (33, .60, 11, 14)])
station("Operations", (-HELM.x, HELM.y), -90, [(-33, .60, 1, 14), (0, .62, 10, 15), (33, .60, 12, 14)])
bm = bmesh.new()
for s in (1, -1):                                # helm's two hand controls, on the desk beside the pilot
    p = HELM + Vector((s * .40, -.36, .762))
    tube(bm, p, p + Z * .02, .05, .045, BRONZE, 14)
    tube(bm, p + Z * .02, p + Z * .10, .014, .018, DARK, 10)
    ball(bm, p + Z * .115, (.026, .026, .022), WOOD, 10)
finish(bm, "HelmControls")
SIDE = [(4.75, -2.05, 214), (4.95, .95, 200)]
station("Sciences", SIDE[0][:2], SIDE[0][2], [(-33, .60, 8, 14), (0, .62, 7, 15), (33, .60, 3, 14)])
station("Communications", SIDE[1][:2], SIDE[1][2], [(-33, .60, 6, 14), (0, .62, 0, 15), (33, .60, 2, 14)])
station("Tactical", (-SIDE[0][0], SIDE[0][1]), 180 - SIDE[0][2], [(-33, .60, 1, 14), (0, .62, 4, 15), (33, .60, 12, 14)])
station("Engineering", (-SIDE[1][0], SIDE[1][1]), 180 - SIDE[1][2], [(-33, .60, 3, 14), (0, .62, 5, 15), (33, .60, 11, 14)], lift=.30, gap=.27)
bm = bmesh.new()                                 # command: two small wings, nothing between the seat and the crew
for s in (1, -1):
    face = -90 + s * 62
    desk(bm, (0, CMD.y + .02, CMD.z), .47, face, -17, 17, squeeze=.62, n=9)
    dress(bm, (0, CMD.y + .02, CMD.z), .47, face, [(0, .27, 1 if s > 0 else 0, 14)], squeeze=.62)
finish(bm, "Console_Command")
STATIONS["Command"] = CMD, -90

bm = bmesh.new()                                 # plot table behind command, where talks and planning happen standing up
T = Vector((0, 1.65, 0))
mt = Matrix.Translation(T)
revolve(bm, [(.0, .0), (.34, 0), (.32, .05), (.15, .10), (.13, .55), (.40, .70), (.56, .735), (.575, .76), (.56, .785), (.49, .79), (.48, .775), (.0, .775)],
        [DARK, DARK, SHADE, SHADE, SHADE, PALE, WOOD, WOOD, WOOD, BRONZE, DARK], mt, 40, closed=False)
uvl = bm.loops.layers.uv.verify()
ringv = [bm.verts.new(T + Vector((.475 * math.cos(a), .475 * math.sin(a), .779))) for a in np.linspace(0, 2 * math.pi, 40, endpoint=False)]
f = bm.faces.new(ringv)
f.material_index = DISPLAY
for loop in f.loops:
    d = (loop.vert.co - T) / .475
    loop[uvl].uv = picture_uv(0, .5 + d.x * .47, .5 + d.y * .47)
finish(bm, "PlotTable")


# ================================================================ seats
def seat(bm, M):
    """Shell seat with headrest, straps and arms. Cushion top is .46 m above the floor."""
    side = [(-.30, .36, .43), (-.29, .455, .44), (-.10, .455, .46), (.10, .44, .47), (.17, .50, .47), (.215, .75, .46), (.255, .97, .41), (.285, 1.15, .33), (.308, 1.30, .30), (.325, 1.38, .22), (.335, 1.405, .10)]
    fine = smooth(side, 3)
    for off, mat, w in ((0, CLOTH, 0), (.065, PALE, .05)):
        rows = []
        for i, (yy, zz, ww) in enumerate(fine):
            a, b = fine[max(i - 1, 0)], fine[min(i + 1, len(fine) - 1)]
            t = Vector((0, b[0] - a[0], b[1] - a[1])).normalized()
            nn = Vector((0, t.z, -t.y))
            rows.append([M @ (Vector((px * (ww + w) / 2, yy, zz)) + nn * (off + q)) for px, q in ((-1, 0), (-.6, 0), (0, .012), (.6, 0), (1, 0), (1, .06), (0, .06), (-1, .06))])
        loft(bm, rows, mat)
    tube(bm, M @ Vector((0, .02, 0)), M @ Vector((0, .02, .035)), .25, .23, DARK, 24)
    tube(bm, M @ Vector((0, .02, .03)), M @ Vector((0, .02, .37)), .07, .09, SHADE, 16)
    for s in (1, -1):
        sweep(bm, [M @ Vector((s * .30, .20, .50)), M @ Vector((s * .315, .16, .645)), M @ Vector((s * .315, .06, .665)), M @ Vector((s * .315, -.10, .665))], .024, WOOD, 8)
        sweep(bm, [M @ Vector((s * .10, .272, 1.12)), M @ Vector((s * .11, .175, .85)), M @ Vector((s * .15, .125, .52))], .014, BRONZE, 6)


bm = bmesh.new()
seat(bm, Matrix())
chair = None
ORDER = [("Command", "Command"), ("Helm", "Helm"), ("Operations", "Operations"), ("Sciences", "Sciences"), ("Tactical", "Tactical"), ("Communications", "Communications")]
for n, (key, label) in enumerate(ORDER, 1):
    p, face = STATIONS[key]
    hold = pivot(f"Chair_{n:02d}", p, rot=(0, 0, math.radians(face + 90)))
    if chair is None:
        chair = finish(bm, f"Chair_{n:02d}_{label}", hold)
    else:
        instance(chair, f"Chair_{n:02d}_{label}", parent=hold)
    e = empty(f"Seat_{n:02d}", p, (math.cos(math.radians(face)), math.sin(math.radians(face)), 0))
    a0 = math.radians(face + 90)
    turn = math.radians(-75 if p.x > .1 else 75)
    clip(f"Chair_{n:02d}_Turn", hold, "rotation_euler", [(1, (0, 0, a0)), (30, (0, 0, a0 + turn))])
    c = p + Vector((0, 0, .5))
    solid(f"Collision_Chair_{n:02d}", (0, .1, .7), (.52, .6, 1.4), hold)
p, face = STATIONS["Engineering"]
empty("Stand_01", p, (math.cos(math.radians(face)), math.sin(math.radians(face)), 0))

for n, s in ((2, 1), (3, -1)):                   # two places to stand at the glass and simply look
    empty(f"Stand_{n:02d}", (s * 4.15, -3.95, 0), (s * .42, -.91, 0))

# ================================================================ rail, bench, planters, wall displays
bm = bmesh.new()
for s in (1, -1):
    xs = np.linspace(s * .78, s * 4.55, 15)
    top = [Vector((x, deck_edge(x) + .12, STEP + 1.0)) for x in xs]
    top = [top[0] - Z * .55] + [top[0] - Z * .10] + top[1:-1] + [top[-1] - Z * .10, top[-1] - Z * .55]
    sweep(bm, smooth(top, 2), .030, WOOD, 10)
    sweep(bm, [Vector((x, deck_edge(x) + .12, STEP + .50)) for x in xs], .016, BRONZE, 8)
    for x in np.linspace(s * .78, s * 4.55, 5):
        tube(bm, (x, deck_edge(x) + .12, STEP), (x, deck_edge(x) + .12, STEP + .96), .022, .018, BRONZE, 10)
        tube(bm, (x, deck_edge(x) + .12, STEP), (x, deck_edge(x) + .12, STEP + .02), .05, .05, DARK, 12)
finish(bm, "VisitorRail")
bm = bmesh.new()
rng = np.random.default_rng(8)
for s in (1, -1):                                # planters follow the back wall
    rows, soil = [], []
    for x in np.linspace(1.75, 3.55, 9):
        v = v_rear(s * x)
        p, n = wall(.05, v), room.normal(.05, v)
        p.z = 0
        n = Vector((n.x, n.y, 0)).normalized()
        rows.append([p - n * o + Z * (STEP + z) for o, z in ((.02, 0), (.40, 0), (.46, .42), (.43, .45), (.38, .44), (.36, .36), (.02, .36))])
        soil.append((p, n))
    loft(bm, rows, lambda i, k: (DARK, PALE, WOOD, WOOD, WOOD, DARK, DARK)[k])
    for j in range(46):
        q = rng.uniform(.1, 7.9)
        i = int(q)
        p = soil[i][0].lerp(soil[i + 1][0], q - i) - soil[i][1] * rng.uniform(.08, .32) + Z * (STEP + .35)
        a, tall, w = rng.uniform(0, 6.28), rng.uniform(.28, .62), rng.uniform(.035, .06)
        out = Vector((math.cos(a), math.sin(a), 0)) - soil[i][1] * .6
        side_ = Vector((-out.y, out.x, 0)).normalized()
        path = [p, p + out * .05 + Z * tall * .5, p + out * .13 + Z * tall * .85, p + out * .24 + Z * tall]
        loft(bm, [[q_ - side_ * w * f, q_ - Z * .008 + out * .01 * f, q_ + side_ * w * f] for q_, f in zip(path, (.25, 1, .85, .06))], LEAF, closed=False, cap=False)
finish(bm, "Planters", recalc=False)
bm = bmesh.new()
for s in (1, -1):                                # benches for visitors
    rows = []
    for x in np.linspace(3.95, 5.55, 9):
        v = v_rear(s * x)
        p, n = wall(.05, v), room.normal(.05, v)
        n = Vector((n.x, n.y, 0)).normalized()
        p.z = 0
        rows.append([p - n * o + Z * (STEP + z) for o, z in ((.03, .30), (.44, .32), (.49, .37), (.46, .45), (.10, .44), (.08, .82), (.03, .84))])
    loft(bm, rows, CLOTH)
    for r_ in (rows[1], rows[-2]):
        c = (r_[0] + r_[1]) / 2
        tube(bm, Vector((c.x, c.y, STEP)), Vector((c.x, c.y, STEP + .33)), .05, .07, BRONZE, 12)
finish(bm, "Benches")


def wall_frame(u, v, lift):
    p, n = wall(u, v), -room.normal(u, v)
    up = (Z - n * Z.dot(n)).normalized()
    return Matrix.Translation(p + n * lift) @ Matrix((up.cross(n), up, n)).transposed().to_4x4()


bm = bmesh.new()
for pic, v in ((6, .10), (1, .40)):              # large displays the whole room can read
    m = wall_frame(.46, v, .05)
    box(bm, m @ Matrix.Translation((0, 0, -.03)), (1.92, .96, .06), DARK, .025)
    screen(bm, m @ Matrix.Translation((0, 0, .004)), 1.80, .84, pic, (0, .25, 1, .75))
for s in (1, -1):
    m = wall_frame(.42, v_rear(s * 1.24), .03)   # door panels, both sides
    box(bm, m, (.20, .30, .04), DARK, .012)
    screen(bm, m @ Matrix.Translation((0, 0, .024)), .16, .25, 14, (0, 0, .5, .8))
for v in list(np.linspace(.05, .16, 3)) + list(np.linspace(.34, .45, 3)):
    m = wall_frame(.09, v, .015)                 # air grilles
    box(bm, m, (.90, .16, .02), DARK, .006)
    for k in (-.045, 0, .045):
        box(bm, m @ Matrix.Translation((0, k, .012)), (.84, .016, .012), SHADE)
finish(bm, "WallFittings")

# ================================================================ nodes and collision
for n, x in enumerate((-3.9, -2.8, -1.7, 1.7, 2.8, 3.9), 1):
    empty(f"Visitor_{n:02d}", (x, deck_edge(x) + .55, STEP), (0, -1, 0))
empty("Ship_Origin", -SHIP_AT, (0, -1, 0))       # where the ship's own origin lies, seen from this room
solid("Collision_Floor", (0, 0, -.1), (2 * A, FRONT + REAR + .6, .2))
solid("Collision_VisitorDeck", (0, (3.0 + REAR) / 2, STEP / 2), (2 * A - .6, REAR - 3.0, STEP))
ring_ = [plan(k / 20)[:2] for k in range(21)]
for k, (a, b) in enumerate(zip(ring_, ring_[1:])):
    a, b = Vector((*a, 0)), Vector((*b, 0))
    if k in (4, 5):                              # leave the doorway open
        far = a if k == 4 else b
        b, a = (far, Vector((math.copysign(DOOR_W / 2, far.x), REAR, 0)))
    m = (a + b) / 2
    out = Vector((m.x, m.y, 0)).normalized() * .15
    convex(f"Collision_Wall_{k + 1:02d}", [q + o + Z * z for q in (a, b) for o in (Vector((0, 0, 0)), out) for z in (0, 3.0)])
solid("Collision_Ceiling", (0, 0, 3.85), (2 * A, FRONT + REAR, .2))
for i, (a, b) in enumerate(zip(EDGE_S, EDGE_S[1:])):      # the leaning band
    q = [wall(u, v_arc(s_)) for u in (.32, .61) for s_ in (a, b)]
    convex(f"Collision_Window_{i + 1:02d}", q + [p + room.normal(.46, v_arc((a + b) / 2)) * .25 for p in q])
for k, (r_, z1) in enumerate(((1.62, .18), (1.26, .36)), 1):
    convex(f"Collision_Dais_{k}", [Vector((r_ * math.cos(a), CMD.y + r_ * math.sin(a), z)) for a in np.linspace(0, 2 * math.pi, 17)[:-1] for z in (0, z1)])
for ob in [o for o in root.children if o.name.startswith("Console_")]:
    pts = [v.co for v in ob.data.vertices]
    if ob.name == "Console_Command":
        for s in (1, -1):
            convex(f"Collision_Console_Command_{'P' if s > 0 else 'S'}", [p for p in pts if p.x * s > 0])
    else:
        p, face = STATIONS[ob.name.split("_")[1]]
        for tag, cond in (("A", lambda a: a < -12), ("B", lambda a: abs(a) <= 20), ("C", lambda a: a > 12)):
            K = p - Vector((math.cos(math.radians(face)), math.sin(math.radians(face)), 0)) * .35
            sel = [q for q in pts if cond((math.degrees(math.atan2(q.y - K.y, q.x - K.x)) - face + 180) % 360 - 180)]
            convex(f"Collision_{ob.name}_{tag}", sel)
solid("Collision_PlotTable", (T.x, T.y, .39), (1.0, 1.0, .78))
for s in (1, -1):
    solid(f"Collision_Rail_{'P' if s > 0 else 'S'}", (s * 2.66, 3.03, STEP + .5), (3.8, .12, 1.0))
    solid(f"Collision_Bench_{'P' if s > 0 else 'S'}", (s * 4.6, 4.45, STEP + .25), (1.7, .8, .5))
    solid(f"Collision_Planter_{'P' if s > 0 else 'S'}", (s * 2.65, 5.2, STEP + .4), (1.9, .5, .8))
hidden(solid("Trigger_01", (0, REAR - .2, STEP + 1.1), (1.8, 2.0, 2.2)))
tidy(root)

# ================================================================ checks
bpy.context.view_layer.update()
export(root, os.path.join(HERE, "common_resolve_bridge.glb"))

CROWN = [(1.06, -2.0), (1.02, -.4), (1.0, .10), (.99, .28), (.86, 3.34), (.835, 3.62), (.76, 3.95), (.62, 4.13), (.30, 4.24), (.02, 4.25)]     # share of the outline, height
CROWN_X, CROWN_BOW, CROWN_AFT = 7.95, 7.1, 20.0


def crown_point(k, v):
    """Outer shell over the bridge as build_ship.py draws it: level k, once round for v in 0..1. Room coordinates."""
    c, s = math.cos(2 * math.pi * v), math.sin(2 * math.pi * v)
    n, b = (2.6, CROWN_BOW) if s < 0 else (3.0, CROWN_AFT)
    rho = (abs(c) ** n + abs(s) ** n) ** (-1 / n)
    x, y = CROWN_X * c * rho, b * s * rho
    f, z = CROWN[k]
    t = ease(.2, 1.4, -y)
    z = z if k <= 1 else 4.25 * (1 - min(f, 1) ** 9) * (1 - t) + z * t
    return Vector((x * f, y * f, z))


print("window pillars at", [round(v_arc(s_), 5) for s_ in EDGE_S])
if "fit" in ARGS:                                # does the room fit under the crown?
    cv = [k / 96 for k in range(96)]
    pts = [[crown_point(k, v) for v in cv] for k in range(len(CROWN))]
    flat = [p for row in pts for p in row]
    faces = [(k * 96 + i, k * 96 + (i + 1) % 96, (k + 1) * 96 + (i + 1) % 96, (k + 1) * 96 + i) for k in range(len(CROWN) - 1) for i in range(96)] + [tuple(range(len(flat) - 96, len(flat)))]
    ct = BVHTree.FromPolygons(flat, faces)
    solid_wall = BVHTree.FromPolygons([v.co for v in bpy.data.objects["Walls"].data.vertices], [tuple(p.vertices) for p in bpy.data.objects["Walls"].data.polygons])
    for o, when in [(bpy.data.objects["Walls"], 0), (bpy.data.objects["Corridor"], 0)] + [(o, w) for w in (0, .2, .3, .4, .5, .6, .7, .8, 1) for o in shutters]:
        pose("Shutters_Close", when)
        bpy.context.view_layer.update()
        gap, P = [], [o.matrix_world @ v.co for v in o.data.vertices]
        for p in P:
            if p.z < (-1.7 if o in shutters else .2):
                continue
            near = ct.find_nearest(p)
            out = sum(1 for _ in [0] if ct.ray_cast(p, Z, 50)[0] is None)
            gap.append((round(-near[3] if out else near[3], 3), tuple(round(c, 2) for c in p)))
        hits = len(solid_wall.overlap(BVHTree.FromPolygons(P, [tuple(p.vertices) for p in o.data.polygons]))) if o in shutters else 0
        print(f"crown over {o.name} at {when}: {sum(g < 0 for g, _ in gap)} of {len(gap)} points outside, tightest {min(gap)}, cuts the wall {hits} times")
    pose("Shutters_Close", 0)

# ================================================================ pictures
space(.55)
camera(bloom=.22)
scene.eevee.use_raytracing = True
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "common_resolve_bridge.blend"))


def seated(reach=0.0, look=0.0, arms=True):
    p = {"thigh_L": [(X, -88)], "thigh_R": [(X, -88)], "shin_L": [(X, 80)], "shin_R": [(X, 80)], "foot_L": [(X, 8)], "foot_R": [(X, 8)],
         "chest": [(X, 1)], "head": [(Z, look)]}
    for tag, s in (("L", 1), ("R", -1)):
        if arms:
            p.update({f"upper_arm_{tag}": [(Y, s * 33), (X, -36 - reach)], f"forearm_{tag}": [(X, -79 + reach * .6), (Z, -s * 12)], f"hand_{tag}": [(X, 25)], f"fingers_{tag}": [(X, 5)]})
        else:
            p.update({f"upper_arm_{tag}": [(Y, s * 26), (X, -14)], f"forearm_{tag}": [(X, -70)], f"hand_{tag}": [(Y, s * 6)], f"fingers_{tag}": [(X, 12)]})
    return p


DROP = -.417
crew = {}
bpy.context.scene.eevee.shadow_pool_size = "1024"
if "norender" not in ARGS or "crew" in ARGS:
    for (key, label), color, look, arms in zip(ORDER, ("plum", "slate", "moss", "slate", "plum", "moss"), (6, 0, -14, -10, 0, 12), (False, True, True, True, True, True)):
        p, face = STATIONS[key]
        crew[label] = officer(color, p, face + 90, seated(0, look, arms), DROP, 4 if key == "Command" else 2)
    p, face = STATIONS["Engineering"]
    ENG = {"upper_arm_L": [(Y, 33), (X, -30)], "upper_arm_R": [(Y, -33), (X, -30)], "forearm_L": [(X, -71)], "forearm_R": [(X, -71)], "head": [(X, 10)], "hand_L": [(X, 15)], "hand_R": [(X, 15)]}
    crew["Engineering"] = officer("moss", p, face + 90, ENG)
    for x, c, t in ((-2.8, "slate", 6), (1.7, "plum", -8), (2.7, "moss", 14)):
        crew[f"Visitor{x}"] = officer(c, (x, deck_edge(x) + .5, STEP), t)
    dg = bpy.context.evaluated_depsgraph_get()
    for label, (holder, rig, objs) in crew.items():
        if label.startswith("Visitor"):
            continue
        inv = holder.matrix_world.inverted()
        body_ = [o for o in objs if o.type == "MESH" and o.parent == rig]
        P = np.array([tuple(inv @ (o.evaluated_get(dg).matrix_world @ v.co)) for o in body_ for v in o.evaluated_get(dg).data.vertices])
        me = max(body_, key=lambda o: len(o.data.vertices)).evaluated_get(dg)
        skin = np.array([tuple(inv @ (me.matrix_world @ v.co)) for v in me.data.vertices])
        R0 = np.array([tuple(v.co) for o in body_ for v in o.data.vertices])      # where each point sits in the rest pose
        hands = P[(np.abs(R0[:, 0]) > .50)]
        under = P[(R0[:, 2] > .60) & (R0[:, 2] < .72) & (np.abs(R0[:, 0]) < .19)]
        knees = P[(R0[:, 2] > .45) & (R0[:, 2] < .66)]
        print(f"{label}: soles {P[:, 2].min():+.3f}, underside {under[:, 2].min() if len(under) else 0:.3f} (cushion .455), hands lowest {hands[:, 2].min() if len(hands) else 0:.3f}, knee top {knees[:, 2].max() if len(knees) else 0:.3f} (desk underside .60 to .665), head {P[:, 2].max():.2f}")
for x, y, z, e, w in ((0, .8, 3.2, 230, 2.6), (4.4, -.4, 2.9, 90, 1.6), (-4.4, -.4, 2.9, 90, 1.6), (3.3, 4.0, 2.9, 80, 1.4), (-3.3, 4.0, 2.9, 80, 1.4)):
    light("AREA", (x, y, z), e, (1, .88, .74), target=(x, y + .001, 0), size=w).data.specular_factor = 0
for x, y in ((0, .6), (3.6, 1.6), (-3.6, 1.6), (0, -3.0)):       # soft bounce from floor and walls, no shadows
    d = light("POINT", (x, y, 1.25), 60, (1, .90, .80), size=1.0).data
    d.use_shadow, d.specular_factor = False, 0   # no discs mirrored in the windows
light("POINT", (0, REAR + 1.6, 2.2), 60, (1, .86, .7), size=.3).data.specular_factor = 0
sys.path.insert(0, os.path.join(HERE, "..", "tools"))
import world_look
BODIES = os.path.join(HERE, "home-system", "bodies")     # Verity outside the windows, for the pictures only
AWAY = Vector((130, -362, 47.5))
verity, parts = bring(os.path.join(BODIES, "verity.glb"), "Verity", Matrix.Translation(AWAY) @ Matrix.Rotation(math.radians(200), 4, "Z") @ Matrix.Scale(105, 4))
world_look.dress(BODIES)
TO_SUN = Vector((-.86, .40, .32)).normalized()           # two thirds of the disc in daylight, seen from the bridge
world_look.sun(TO_SUN)
sky, room_only = bpy.data.collections.new("Verity sunlight"), bpy.data.collections.new("Room sunlight")
for o in parts:
    if o.type == "MESH":
        o.visible_shadow = False
        sky.objects.link(o)
        room_only.objects.link(o)
for o in room_only.collection_objects:                   # the lights of the room leave the planet alone
    o.light_linking.link_state = "EXCLUDE"
for o in list(scene.objects):
    if o.type == "LIGHT":
        o.light_linking.receiver_collection = room_only
day = light("SUN", (0, 0, 0), 7.5, (1, .97, .92), target=-TO_SUN, angle=.5)
day.light_linking.receiver_collection = sky
cam.data.clip_start = .1
pose("Door_01_Open")
shot("12_bridge_wide", (1.9, 4.9, 2.45), (-.25, -2.6, 1.25), 17)
shot("12_bridge_wide_front", (-3.0, -3.7, 1.75), (1.2, 2.8, .95), 17)
pose("Door_01_Open", 0)
p, face = STATIONS["Sciences"]
shot("13_bridge_station", (4.45, -3.62, 1.62), (4.62, -2.15, .92), 24)
p, face = STATIONS["Helm"]
shot("13_bridge_helm", (p.x + 1.55, p.y - .35, 1.42), (p.x + .0, p.y - .30, .84), 30)
for o in crew.get("Command", (0, 0, []))[2]:
    o.hide_render = True
shot("14_bridge_view", (0, CMD.y - .08, CMD.z + 1.274), (0, -6.4, CMD.z + 1.20), 18)
shot("14_bridge_view_visitor", (.55, deck_edge(.55) + .30, STEP + 1.66), (.3, -6, 1.30), 26)
for o in crew.get("Helm", (0, 0, []))[2]:
    o.hide_render = True
shot("14_bridge_view_helm", (p.x, p.y - .03, 1.25), (p.x + .5, -6.4, 1.32), 20)
print("DONE")
