"""Builds Open Door, the home station of the Common Resolve.

Run through the queue:  python ..\\tools\\run_blender.py build_station.py [draft] [views=15,17] [fit] [norender]

One flowing hull: a broad harbour hall whose four arms reach out in pairs, each pair cradling the bow of one 240 m ship.
Berth 1 opens aft (+Y), berth 2 is the same berth turned half a circle. Each ship docks at both of its collars, so families
and cargo use separate gangways. Shuttles land in two hangars in the hall's sides, two pads each.
Metres, origin at the centre, Z up. Vehicles are not in the .glb. Docking is flown by the player: this file supplies
Dock_nn nodes, triggers, collision and one-shot mechanism clips only.
Writes open_door.blend, open_door.glb and renders 15 to 18.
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


# ================================================================ sizes that come from the real ship
SHIP_W = [(-120, 9), (-112, 13.5), (-90, 23), (-60, 34.5), (-25, 45), (10, 50), (30, 51), (60, 49), (90, 45), (120, 39)]   # half width
BERTH_Y = 178.0                                  # where the ship's origin rests; bow towards the hall
COLLAR = (49.12, BERTH_Y - 4.0)                  # the ship's Port_01 and Port_02 when docked
GAP = 14.0                                       # room left around the ship
EDGE = 4.3                                       # half height of the deep blue band around the hall
new_root("OpenDoor")
displays(1.3)
LEAF = extra("Leaves", (.045, .16, .040), 0, .7)

# ================================================================ the hull, one smooth field: hall plus four arms
A, B = 67.0, 46.0


def ship_edge(y):                                # inner side of an arm, following the ship's flank
    return curve(SHIP_W, y - BERTH_Y) + GAP


ARM = []                                         # (x, y, radius) along the spine of one arm
for y, r in ((36, 23), (60, 20.5), (84, 18.0), (108, 15.6), (132, 13.8), (156, 12.4), (180, 10.4), (200, 8.0), (214, 5.6)):
    ARM.append((max(ship_edge(y + 6), ship_edge(y) if y > 60 else 27) + r, y, r))
ARM[0] = (36, 30, 24)
ARM[1] = (47, 60, 20.5)
SPINE = np.array(smooth(ARM, 6))


def field(p):
    """0 on the outline, 1 on the spine; and the height the hull reaches there. p: (n, 2)."""
    p = np.atleast_2d(np.abs(np.asarray(p, float)))
    hall = 1 - np.sqrt((p[:, 0] / A) ** 2.3 + (p[:, 1] / B) ** 2.3) ** (2 / 2.3)
    best = np.full(len(p), -9.0)
    a, b = SPINE[:-1], SPINE[1:]
    ab = b[:, :2] - a[:, :2]
    rel = p[:, None, :] - a[None, :, :2]
    t = np.clip((rel * ab).sum(2) / (ab ** 2).sum(1), 0, 1)
    d = np.linalg.norm(rel - t[..., None] * ab, axis=2)
    r = a[None, :, 2] + t * (b[:, 2] - a[:, 2])
    val = 1 - d / r
    k = val.argmax(1)
    best = val[np.arange(len(p)), k]
    rr = r[np.arange(len(p)), k]
    s = .14                                      # how softly arms and hall run together
    m = np.maximum(hall, best)
    wa, wb = np.exp((hall - m) / s), np.exp((best - m) / s)
    g = m + s * np.log(wa + wb) * np.clip(1.6 * np.minimum(hall, best) + 1.0, 0, 1)
    rise = (11.0 * wa + (1.5 + .36 * rr) * wb) / (wa + wb)
    return g, rise


def height(p):
    g, rise = field(p)
    g = np.clip(g, 0, 1)
    return EDGE * lip(p) + rise * (1 - (1 - g) ** 2.0) ** .62


def lip(p):                                      # the band thins towards the arm tips
    y = np.abs(np.atleast_2d(p)[:, 1])
    t = np.clip((y - 60) / 155, 0, 1)
    return 1 - .55 * t * t * (3 - 2 * t)


def slope(p):
    e = .05
    q = np.array([[p[0] + e, p[1]], [p[0] - e, p[1]], [p[0], p[1] + e], [p[0], p[1] - e]])
    g = field(q)[0]
    return np.array([(g[0] - g[1]) / (2 * e), (g[2] - g[3]) / (2 * e)])


def settle(p, level=0.0):
    p = np.array(p, float)
    for _ in range(12):
        s = slope(p)
        p -= s * (field(p)[0][0] - level) / max(s @ s, 1e-9)
    return p


def trace(level, step, start=(60.0, 0.01)):
    """Walk once around the line where the field equals `level`."""
    p = settle(start, level)
    first, out = p.copy(), [p.copy()]
    for n in range(6000):
        s = slope(p)
        t = np.array([-s[1], s[0]]) / np.linalg.norm(s)
        t = -t if n == 0 and t[1] < 0 else t if n == 0 or t @ last > 0 else -t
        last = t
        p = settle(p + t * step, level)
        if n > 8 and np.linalg.norm(p - first) < step * .75:
            break
        out.append(p.copy())
    return np.array(out)


OUT = trace(0.0, 1.0)
seglen = np.linalg.norm(np.roll(OUT, -1, 0) - OUT, axis=1)
print(f"outline {seglen.sum():.0f} m, {np.abs(OUT[:, 0]).max() * 2:.0f} x {np.abs(OUT[:, 1]).max() * 2:.0f} m")
# bay openings are flat faces in the band, on the outline at x = +-A
BAY_W, BAY_X, BAY_D = 17.0, A - 1.9, 29.0         # half width, face, depth
keep = ~((np.abs(OUT[:, 0]) > 40) & (np.abs(OUT[:, 1]) < BAY_W + 1.2))
rough = [tuple(p) for p in OUT[keep]][::3]
for s in (1, -1):
    for k in (-1, -.5, 0, .5, 1):
        rough.append((s * BAY_X, k * BAY_W))
order = np.concatenate([[0], np.cumsum(seglen)])[:-1]


def along(p):                                    # position along the traced outline, for sorting
    return order[np.argmin(((OUT - np.array(p)) ** 2).sum(1))]


rough = np.array(sorted(rough, key=along))
RIM = rough


def top_point(y, x):
    z = height((x, y))[0]
    return Vector((x, y, z))


xs = np.linspace(-96, 96, 45)
ys = np.linspace(-226, 226, 107)
deck_fn = lambda u, v: top_point(u, v)
SEAMS_Y = (62, 92, 122, 152, 182, 202)


hull = Skin(deck_fn, ys, xs, 1.0, PEARL, closed=False, sign=1)
hull.area("Body", [(y, x) for x, y in RIM], PEARL)
for k, y in enumerate((77, 107, 137, 167, 192)):  # paler and darker plates along the arms, clear of the seams
    for sx in (1, -1):
        for sy in (1, -1):
            for o in (1, -1):
                x, w = np.interp(y, SPINE[:, 1], SPINE[:, 0]), np.interp(y, SPINE[:, 1], SPINE[:, 2])
                if (k + (o > 0) + (sx * sy > 0)) % 3:
                    hull.area(f"Plate{k}{sx}{sy}{o}", hull.shape(sy * y, sx * (x + o * .56 * w), 14 if y > 180 else 24, .42 * w, 9, 20), SHADE if (k + (sx > 0)) % 2 else PALE)
RADIATORS = []                                   # edges of the four radiator strips
GARDEN = (17.0, 31.0)                            # glazed ring around the tower: inner and outer radius
circle = lambda r, n: [(r * math.sin(t), r * math.cos(t)) for t in np.linspace(0, 2 * math.pi, n, endpoint=False)]
hull.area("Garden", circle(GARDEN[1], 48), None)
hull.area("Tower", circle(GARDEN[0], 48), PALE)
for sx in (1, -1):
    for sy in (1, -1):
        spine = [(sy * y, sx * (x + .10 * r)) for x, y, r in SPINE if 66 <= y <= 176]
        wide = [r for x, y, r in SPINE if 66 <= y <= 176]
        l = [(y, x - sx * .20 * r) for (y, x), r in zip(spine, wide)]
        h = [(y, x + sx * .24 * r) for (y, x), r in zip(spine, wide)]
        hull.area(f"Heat{sx}{sy}", l + h[::-1], DARK)
        RADIATORS.append((l, h))
        for y in SEAMS_Y:
            c = np.array([np.interp(y, SPINE[:, 1], SPINE[:, 0]), y])
            r = np.interp(y, SPINE[:, 1], SPINE[:, 2])
            hull.seam([(sy * (y + .10 * t * t * r), sx * (c[0] + t * r * .985)) for t in np.linspace(-1, 1, 9)], .34, .22)
        hull.seam([(sy * y, sx * (x - .52 * r)) for x, y, r in SPINE[6::4]], .28, .18)
hull.seam(circle(36.5, 48), .32, .2, loop=True)
for t in np.arange(0, 2 * math.pi, math.pi / 4) + math.pi / 8:
    hull.seam([(r * math.sin(t), r * math.cos(t)) for r in (37, 39.5, 42, 43)], .3, .2)
hull.solve()
hull.names[[n == "Body" or n.startswith(("Heat", "Tower", "Plate")) for n in hull.names]] = "Body"
bm = bmesh.new()
hull.emit(bm, pick=["Body"])
for l, h in RADIATORS:                           # raised fins across each strip
    l, h = (np.array(sorted(e, key=lambda p: abs(p[0]))) for e in (l, h))
    sy = np.sign(l[0][0])
    for y in np.arange(68.5, 174.5, 3.0):
        x0, x1 = (float(np.interp(y, np.abs(e[:, 0]), e[:, 1])) for e in (l, h))
        rows = []
        for t in np.linspace(.06, .94, 6):
            p = top_point(sy * y, x0 + (x1 - x0) * t)
            rows.append([p + Vector((0, dy, dz)) for dy, dz in ((-.85, -.4), (-.55, .55), (.55, .55), (.85, -.4))])
        loft(bm, rows, HEAT)
low = Skin(lambda u, v: top_point(u, v), ys[::2], xs[::2], 1.0, PEARL, closed=False, sign=1)
low.areas = [a for a in hull.areas if a[0] == "Body" or a[0].startswith("Plate")]
low.lines = [ln for ln in hull.lines if not ln[4]]
low.solve()
low.names[:] = np.where(low.names == "", "", "Body")
verts0 = set(bm.verts)
low.emit(bm, pick=["Body"])
for v in [v for v in bm.verts if v not in verts0]:
    v.co.z = -v.co.z * .86 if v.co.z > EDGE + .01 else -v.co.z
# the band between the two shells, bowed out a little, left open at the hangars
n = len(RIM)
norm = []
for p in RIM:
    s = slope(p)
    norm.append(-s / np.linalg.norm(s))
for i in range(n):
    a, b = RIM[i], RIM[(i + 1) % n]
    if abs(a[0]) > 60 and abs(b[0]) > 60 and abs(a[1]) < BAY_W + .1 and abs(b[1]) < BAY_W + .1:
        continue
    rows = []
    for p, nn in ((a, norm[i]), (b, norm[(i + 1) % n])):
        h, g = height(p)[0], height(p)[0] * .86 if height(p)[0] > EDGE + .01 else height(p)[0]
        bow = 0 if abs(p[0]) > 60 and abs(p[1]) < BAY_W + .1 else 1.0
        rows.append([Vector((p[0] + nn[0] * o * bow, p[1] + nn[1] * o * bow, z)) for o, z in ((0, h), (.55, h * .72), (.9, h * .66), (.9, -h * .66), (.55, -h * .72), (0, -g))])
    tipy = abs((a[1] + b[1]) / 2) > 206
    loft(bm, rows, lambda _, k: (SHADE, BRONZE, BRONZE if tipy else BLUE, BRONZE, SHADE)[k], closed=False, cap=False)
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=.02)
finish(bm, "Hull", sharp=40)


# ================================================================ garden under framed armoured glass
bm = bmesh.new()
gz = lambda r, t: height((r * math.cos(t), r * math.sin(t)))[0]
SEG = 48
TT = [2 * math.pi * k / SEG for k in range(SEG)]
P = lambda r, t, z: Vector((r * math.cos(t), r * math.sin(t), z))
ground = 7.6
loft(bm, [[P(GARDEN[1], t, gz(GARDEN[1], t)) for t in TT], [P(GARDEN[1], t, ground) for t in TT]], PALE, cap=False)
loft(bm, [[P(GARDEN[0], t, gz(GARDEN[0], t)) for t in TT], [P(GARDEN[0], t, ground) for t in TT]], PALE, cap=False)
for r0, r1, m, z in ((17, 19.5, PALE, ground), (19.5, 23.3, LEAF, ground + .1), (23.3, 25.0, BRONZE, ground), (25.0, 28.6, LEAF, ground + .1), (28.6, 31, PALE, ground)):
    loft(bm, [[P(r0, t, z) for t in TT], [P(r1, t, z) for t in TT]], m, cap=False)
rng = np.random.default_rng(4)
for k in range(64):                              # trees and houses along the garden path
    t = 2 * math.pi * (k + rng.uniform(-.3, .3)) / 64
    r = rng.choice((21.0, 22.2, 26.0, 27.4))
    if k % 9 == 4:
        box(bm, Matrix.Translation(P(r, t, ground + 1.0)) @ Matrix.Rotation(t, 4, "Z"), (2.6, 3.6, 2.0), PALE, .3)
        box(bm, Matrix.Translation(P(r, t, ground + 1.2)) @ Matrix.Rotation(t, 4, "Z"), (2.7, 2.4, .7), LIT)
        continue
    h = rng.uniform(1.6, 2.6)
    tube(bm, P(r, t, ground), P(r, t, ground + h * .5), .14, .10, BRONZE, 5)
    ball(bm, P(r, t, ground + h * .72), (h * .40, h * .40, h * .36), LEAF, 7)
finish(bm, "Garden")
bm = bmesh.new()
gl = [[P(r, t, gz(r, t) + .25 * math.sin((r - 17) / 14 * math.pi) + .05) for t in TT] for r in np.linspace(17, 31, 5)]
loft(bm, gl, GLASS, cap=False)
finish(bm, "GardenGlass")
bm = bmesh.new()
for k in range(24):
    t = 2 * math.pi * k / 24
    rows = []
    for r in np.linspace(16.7, 31.3, 7):
        z = gz(r, t) + .25 * math.sin(np.clip((r - 17) / 14, 0, 1) * math.pi)
        o = Vector((-math.sin(t), math.cos(t), 0)) * .22
        rows.append([P(r, t, z - .25) - o, P(r, t, z + .28) - o * .7, P(r, t, z + .28) + o * .7, P(r, t, z - .25) + o])
    loft(bm, rows, PALE if k % 6 else BRONZE)
for r in (17, 24, 31):
    z = [gz(r, t) + (.25 if r == 24 else 0) for t in TT]
    ringm = [[P(r + a, t, zz + b) for a, b in ((-.3, -.2), (-.22, .32), (.22, .32), (.3, -.2))] for t, zz in zip(TT, z)]
    loft(bm, ringm, PALE, ring=True)
finish(bm, "GardenFrames")

# ================================================================ tower above, reactor below
bm = bmesh.new()
up = [(17.2, 14.6), (13.5, 16.2), (10.6, 19.5), (9.0, 25), (8.2, 33), (7.9, 42), (8.3, 48), (10.2, 52.5), (14.6, 55.6), (17.6, 57.2)]
fine = [(float(r), float(z)) for r, z in smooth(up, 4)]
revolve(bm, fine, [PEARL if z < 24 or 30 < z < 46 else PALE for _, z in fine], Matrix(), 48, closed=False)
revolve(bm, [(17.6, 57.2), (18.0, 57.7), (18.0, 58.4), (17.5, 58.8)], [BRONZE, BLUE, BRONZE], Matrix(), 48, closed=False)
revolve(bm, [(17.5, 58.8), (16.4, 62.4)], [LIT], Matrix(), 48, closed=False)         # traffic control, glazed all round
revolve(bm, [(16.4, 62.4), (16.8, 62.8), (16.6, 63.4), (13.5, 65.8), (8.0, 67.6), (3.2, 68.4), (2.2, 69.5), (1.4, 76), (.9, 84), (.01, 84.4)],
        [BRONZE, PEARL, PEARL, PEARL, PALE, SHADE, SHADE, DARK, BRONZE], Matrix(), 48, closed=False)
for k in range(24):
    t = 2 * math.pi * k / 24
    tube(bm, P(17.62, t, 58.7), P(16.52, t, 62.5), .16, .16, DARK, 6)
for z in (30.0, 46.2):
    r = float(np.interp(z, [q[1] for q in fine], [q[0] for q in fine]))
    revolve(bm, [(r + .02, z - .5), (r + .25, z - .3), (r + .25, z + .3), (r + .02, z + .5)], BRONZE, Matrix(), 48, closed=False)
finish(bm, "Tower")
bot = -height((0, 0))[0] * .86
bm = bmesh.new()
revolve(bm, [(27, bot + 1.8), (21, bot - .6), (14, bot - 3.0), (10.4, bot - 6), (9.6, bot - 8)], [SHADE, PEARL, PEARL, BRONZE], Matrix(), 48, closed=False)
CELL0, CELLS, PITCH = bot - 8, 5, 10.4
for k in range(CELLS + 1):
    z = CELL0 - k * PITCH
    r = 9.8 - .35 * k
    revolve(bm, [(5, z + 1.3), (r - .8, z + 1.2), (r, z + .6), (r, z - .6), (r - .8, z - 1.2), (5, z - 1.3)], [PALE, BRONZE, PALE, BRONZE, PALE, PALE], Matrix(), 48)
for a in range(8):
    t = a * math.pi / 4 + math.pi / 8
    pts_ = [P(9.4 - .35 * j / 2, t, CELL0 - j * PITCH / 2) for j in range(2 * CELLS + 1)]
    o = Vector((-math.sin(t), math.cos(t), 0)) * .75
    d = Vector((math.cos(t), math.sin(t), 0))
    loft(bm, [[p - o - d * 1.3, p - o, p + o, p + o - d * 1.3] for p in pts_], SHADE)
zb = CELL0 - CELLS * PITCH
revolve(bm, [(8.0, zb - 1), (8.2, zb - 3), (7.0, zb - 7), (4.2, zb - 10.5), (2.0, zb - 12), (1.2, zb - 18), (.01, zb - 18.5)], [SHADE, PEARL, PEARL, BRONZE, DARK, BRONZE], Matrix(), 40, closed=False)
finish(bm, "Reactor")
for k in range(CELLS):
    b = bmesh.new()
    r = 7.2 - .3 * k
    tube(b, (0, 0, PITCH / 2 - 1.5), (0, 0, -PITCH / 2 + 1.5), r, r, FIELD, 32)
    c = finish(b, f"ReactorCell_{k + 1:02d}", loc=(0, 0, CELL0 - (k + .5) * PITCH))
    clip("Idle", c, "scale", [(1, (1, 1, 1)), (45 + 10 * k, (1.05, 1.05, 1)), (120 + 10 * k, (.97, .97, 1)), (240, (1, 1, 1))])
ringp = pivot("SensorRing", (0, 0, 73))
bm = bmesh.new()
revolve(bm, [(9.2, -.35), (9.7, 0), (9.2, .35), (8.7, 0)], PALE, Matrix(), 48)
for k in range(3):
    t = 2 * math.pi * k / 3
    sweep(bm, [P(1.6, t, -.6), P(5, t, -.3), P(8.9, t, 0)], .22, SHADE, 8)
    box(bm, Matrix.Translation(P(9.4, t + 1.05, 0)) @ Matrix.Rotation(t + 1.05, 4, "Z"), (1.2, 4.2, 1.7), DARK, .3)
    box(bm, Matrix.Translation(P(10.02, t + 1.05, 0)) @ Matrix.Rotation(t + 1.05, 4, "Z"), (.12, 3.4, 1.0), BRONZE)
revolve(bm, [(2.2, -1.2), (2.4, 0), (2.2, .6), (1.5, .6), (1.5, -1.2)], BRONZE, Matrix(), 24)
finish(bm, "SensorRing_Mesh", ringp)
clip("Idle", ringp, "rotation_euler", [(1, (0, 0, 0)), (240, (0, 0, 2 * math.pi / 3))], linear=True)

# ================================================================ one berth: gangways, clamps, service arms, lights. Berth 2 is the same, turned
half_turn = pivot("Berth_02", (0, 0, 0), rot=(0, 0, math.pi))
berth1 = pivot("Berth_01", (0, 0, 0))
master = {}


def twin(name, bm_fn, loc, **kw):
    """Build once, place in both berths."""
    out = []
    for i, holder in ((1, berth1), (2, half_turn)):
        label = f"Berth_{i:02d}_{name}"
        if name not in master:
            b = bmesh.new()
            bm_fn(b)
            master[name] = finish(b, label, holder, loc, **kw)
            out.append(master[name])
        else:
            out.append(instance(master[name], label, loc, parent=holder))
    return out


def edge_at(y):
    """x of the arm's inner side at height 0 for this y."""
    best = 200
    lo, hi = 1.0, float(np.interp(y, SPINE[:, 1], SPINE[:, 0]))
    for _ in range(40):
        m = (lo + hi) / 2
        lo, hi = (lo, m) if field((m, y))[0][0] > 0 else (m, hi)
    return hi - .9


CY = COLLAR[1]
GX = edge_at(CY)
REACH = GX - 1.2 - COLLAR[0]
print(f"gangway reaches {REACH:.1f} m from the arm to the ship's collar")


def gang_frame(b):
    for s in (1, -1):
        m = Matrix.Translation((s * (GX + .6), CY, 0)) @ Matrix.Rotation(-s * math.pi / 2, 4, "Y")
        revolve(b, [(2.15, -2.5), (2.9, -1.2), (2.9, .6), (2.55, 1.15), (2.05, 1.15), (2.0, -2.5)], [PALE, PALE, BRONZE, BRONZE, DARK, DARK], m, 40)
        for k in range(8):
            a = 2 * math.pi * k / 8
            tube(b, m @ Vector((2.72 * math.cos(a), 2.72 * math.sin(a), .55)), m @ Vector((2.72 * math.cos(a), 2.72 * math.sin(a), .75)), .12, .12, FIELD if k % 2 else DARK, 8)


twin("GangwayFrames", gang_frame, (0, 0, 0))


def tunnel(b):                                   # collar face at the origin, tunnel running back along -X
    m = Matrix.Rotation(-math.pi / 2, 4, "Y")
    L = REACH + 3.0
    prof = [(1.2, 0), (1.2, .45), (1.45, .75), (1.80, 1.0)]
    z = 1.0
    while z < L - 1.4:
        prof += [(1.80, z + 1.1), (1.88, z + 1.2), (1.88, z + 1.4), (1.80, z + 1.5)]
        z += 1.5
    prof += [(1.80, L), (1.5, L), (1.5, .6), (.8, .5), (.8, 0)]
    mats = [BRONZE, BRONZE, SHADE] + [PALE if r0 == r1 == 1.80 else DARK for (r0, _), (r1, _) in zip(prof[3:-5], prof[4:-4])] + [DARK, PALE, DARK, DARK, BRONZE]
    revolve(b, prof, (mats + [BRONZE] * 9)[:len(prof)], m, 32)
    for k in range(12):
        a = 2 * math.pi * k / 12
        tube(b, m @ Vector((1.0 * math.cos(a), 1.0 * math.sin(a), -.0)), m @ Vector((1.0 * math.cos(a), 1.0 * math.sin(a), .07)), .05, .05, DARK, 8)
    for a in (.7, 2.44, 3.84, 5.58):             # guide rails and small windows
        q = lambda z_: m @ Vector((1.86 * math.cos(a), 1.86 * math.sin(a), z_))
        tube(b, q(1.2), q(L - .2), .07, .07, BRONZE, 6)
    for z_ in np.arange(2.05, L - 3.2, 3.0):
        for a in (math.pi / 2, -math.pi / 2):
            c = m @ Vector((1.80 * math.cos(a), 1.80 * math.sin(a), z_ + .1))
            box(b, c, (.7, .10, .5), LIT)
    e = REACH + 1.4                              # level deck inside, and a closed pressure door at the arm's end
    box(b, (-(e + 1.0) / 2, 0, -1.26), (e - 1.0, 1.7, .12), SHADE, .02)
    revolve(b, [(1.55, e - .05), (1.55, e + .15), (0, e + .15), (0, e - .05)], [DARK, SHADE, SHADE, SHADE], m, 32)
    for t in (1, -1):
        box(b, (-e + .08, t * .46, -.12), (.10, .90, 2.10), PALE, .03)
        box(b, (-e + .02, t * .46, .35), (.04, .30, .50), LIT, .01)
        box(b, (-e + .02, t * .97, -.12), (.14, .10, 2.20), BRONZE, .02)
    box(b, (-e + .02, 0, .98), (.14, 2.04, .10), BRONZE, .02)


for i, holder in ((1, berth1), (2, half_turn)):
    for s, tag in ((1, "P"), (-1, "S")):         # the ship's port side is +X when it lies in berth 1
        p = pivot(f"Berth_{i:02d}_Gangway_{tag}", (s * (COLLAR[0] + REACH), CY, 0), holder)
        if "Tunnel" not in master:
            b = bmesh.new()
            tunnel(b)
            master["Tunnel"] = finish(b, p.name + "_Tunnel", p, rot=(0, 0, math.pi if s > 0 else 0))
        else:
            instance(master["Tunnel"], p.name + "_Tunnel", rot=(0, 0, math.pi if s > 0 else 0), parent=p)
        empty(f"Port_{(i - 1) * 2 + (1 if s > 0 else 2):02d}", (0, 0, 0), (-s, 0, 0), p)
        e = REACH + 1.4                          # hollow, so that people can walk through
        for nm, c, sz in (("Floor", (s * (e + 1) / 2, 0, -1.52), (e - 1, 3.4, .64)), ("Roof", (s * (e + 1) / 2, 0, 1.70), (e - 1, 3.4, .40)),
                          ("WallA", (s * (e + 1) / 2, 1.70, 0), (e - 1, .40, 3.0)), ("WallB", (s * (e + 1) / 2, -1.70, 0), (e - 1, .40, 3.0)),
                          ("Sill", (s * .5, 0, -1.30), (1.0, 2.4, .90)), ("Lintel", (s * .5, 0, 1.30), (1.0, 2.4, .90)),
                          ("Door", (s * (e + .05), 0, 0), (.2, 3.0, 3.0))):
            solid(f"Collision_{p.name}_{nm}", c, sz, p)
        clip(f"Berth_{i:02d}_Gangway_{tag}_Extend", p, "location", [(1, (s * (COLLAR[0] + REACH), CY, 0)), (10, (s * (COLLAR[0] + REACH), CY, 0)), (110, (s * COLLAR[0], CY, 0))])

CLAMPS = (-28.0, -48.0)
for ci, cy in enumerate(CLAMPS):
    y = BERTH_Y + cy
    xs_, xe = curve(SHIP_W, cy), edge_at(y)
    run = xe - 1.0 - xs_ - .05
    slope_a = math.atan((curve(SHIP_W, cy + 1) - curve(SHIP_W, cy - 1)) / 2)

    def jaw(b, run=run, slope_a=slope_a):        # telescoping beam with a cushioned pad, pad face at the origin, beam along +X
        m = Matrix.Rotation(-slope_a, 4, "Z")
        box(b, m @ Matrix.Translation((.35, 0, 0)), (.7, 5.2, 2.6), DARK, .25)
        box(b, m @ Matrix.Translation((.95, 0, 0)), (.6, 5.6, 3.0), BRONZE, .2)
        ball(b, (1.7, 0, 0), (1.0, 1.0, 1.0), SHADE, 16)
        sweep(b, [(1.6, 0, 0), (run * .5 + 1.6, 0, 0), (run + 3.6, 0, 0)], .85, PALE, 20)
        for e in (-1, 1):
            tube(b, (2.0, e * 1.7, 0), (run + 3.4, e * 1.7, 0), .22, .22, BRONZE, 10)
            tube(b, (1.1, e * 1.7, 0), (2.4, e * 1.7, 0), .34, .34, SHADE, 10)

    def socket(b, y=y, xe=xe):
        for s in (1, -1):
            m = Matrix.Translation((s * (xe + .5), y, 0)) @ Matrix.Rotation(-s * math.pi / 2, 4, "Y")
            loops = []
            for z_, k_ in ((-2.2, 1.0), (.4, 1.0), (.9, .92), (.9, .8), (-2.2, .78)):
                loops.append([m @ Vector((1.75 * k_ * math.copysign(abs(math.cos(a)) ** .5, math.cos(a)), 2.9 * k_ * math.copysign(abs(math.sin(a)) ** .5, math.sin(a)), z_)) for a in np.linspace(0, 2 * math.pi, 28, endpoint=False)])
            loft(b, loops, lambda i, k: (SHADE, BRONZE, BRONZE, DARK)[i], cap=False)

    twin(f"ClampSocket_{ci + 1}", socket, (0, 0, 0))
    for i, holder in ((1, berth1), (2, half_turn)):
        for s, tag in ((1, "P"), (-1, "S")):
            p = pivot(f"Berth_{i:02d}_Clamp_{ci * 2 + (1 if s > 0 else 2)}", (s * (xs_ + .05 + run), y, 0), holder)
            key = f"Jaw{ci}{tag}"
            if key not in master:
                b = bmesh.new()
                jaw(b)
                if s < 0:
                    bmesh.ops.transform(b, matrix=Matrix.Scale(-1, 4, X), verts=b.verts)
                master[key] = finish(b, p.name + "_Jaw", p)
            else:
                instance(master[key], p.name + "_Jaw", parent=p)
            solid(f"Collision_{p.name}", (s * run / 2, 0, 0), (run, 5.6, 3), p)
            clip(f"Berth_{i:02d}_Clamps", p, "location", [(1, (s * (xs_ + .05 + run), y, 0)), (20 + ci * 15, (s * (xs_ + .05 + run), y, 0)), (90 + ci * 15, (s * (xs_ + .05), y, 0)), (110, (s * (xs_ + .05), y, 0))])

# service arms: jointed booms that swing from the arm's side to a point just clear of the hull, for power, air and water
for i, holder in ((1, berth1), (2, half_turn)):
    for s, tag in ((1, "P"), (-1, "S")):
        cy = -66.0
        y = BERTH_Y + cy
        xe, xt = edge_at(y), curve(SHIP_W, cy) + .5
        L = xe + .2 - xt
        p = pivot(f"Berth_{i:02d}_ServiceArm_{tag}", (s * (xe + .2), y, 2.4), holder)
        key = f"Service{tag}"
        if key not in master:
            b = bmesh.new()
            tube(b, (0, 0, -1.0), (0, 0, .9), .9, .8, BRONZE, 20)
            for e in (-.35, .35):
                sweep(b, [(0, e, 0), (-s * L * .5, e * .8, .9), (-s * (L - 1.2), e * .6, -.6)], .20, PALE, 10)
            for q in (.25, .5, .75):
                box(b, (-s * L * q, 0, .9 * (1 - (2 * q - 1) ** 2) - .35 * max(q - .5, 0) * 2), (.25, 1.1, .5), SHADE, .06)
            tube(b, (-s * (L - 1.4), 0, -.7), (-s * L, 0, -2.0), .62, .5, SHADE, 16)
            tube(b, (-s * (L - .3), 0, -1.72), (-s * L, 0, -2.0), .56, .44, BRONZE, 16)
            for e, c in ((-.62, BLUE), (0, DARK), (.62, HEAT)):
                sweep(b, [(0, e, -.7), (-s * L * .3, e, -1.6), (-s * L * .65, e * .7, -.5), (-s * (L - 1.0), e * .5, -1.2)], .11, c, 6)
            master[key] = finish(b, p.name + "_Boom", p)
        else:
            instance(master[key], p.name + "_Boom", parent=p)
        solid(f"Collision_{p.name}", (-s * L / 2, 0, -.4), (L, 1.4, 2.6), p)
        fold = math.radians(s * 96)
        clip(f"Berth_{i:02d}_Service_Extend", p, "rotation_euler", [(1, (0, 0, fold)), (70, (0, 0, 0))])


def berth_lights(b):                             # guide lamps along both inner sides, brighter near the stop line
    for s in (1, -1):
        for y in np.arange(92, 214, 6.0):
            if any(abs(y - q) < 4.4 for q in (CY, *(BERTH_Y + c for c in CLAMPS), BERTH_Y - 66)):
                continue
            x = edge_at(y)
            lo = x + .02
            yaw = math.atan2(edge_at(y + 1) - edge_at(y - 1), 2)
            m = Matrix.Translation((s * lo, y, 0)) @ Matrix.Rotation(-s * yaw, 4, "Z")
            box(b, m, (.22, 2.6, .55), DARK)
            box(b, m, (.32, 2.2, .26), FIELD)
    for x in (-6, 0, 6):                         # stop marks on the hall's face, seen over the bow
        q = settle((x, 52.0))
        box(b, (x, q[1] + .95, 0), (2.6, .3, 1.1), DARK, .1)
        box(b, (x, q[1] + 1.05, 0), (2.0, .3, .6), LIT if x else FIELD)


twin("GuideLights", berth_lights, (0, 0, 0))
for i, holder in ((1, berth1), (2, half_turn)):
    for t, y in (("Rest", BERTH_Y), ("Approach", BERTH_Y + 190), ("Hold", BERTH_Y + 420)):
        empty(f"Dock_{i:02d}_{t}", (0, y, 0), (0, -1, 0), holder)
    solid(f"Trigger_{i:02d}", (0, BERTH_Y + 10, 0), (104, 240, 30), holder)

# ================================================================ two hangars in the hall's sides, two pads each
F, R = -3.75, 4.9
FX, BX = BAY_X - 1.6, BAY_X - BAY_D              # field plane, back wall
HW = 21.0
bm = bmesh.new()


def quad(points, mat):
    f = bm.faces.new([bm.verts.new(p) for p in points])
    f.material_index = mat


quad([(BX, -HW, F), (FX, -HW, F), (FX, HW, F), (BX, HW, F)], SHADE)
quad([(BX, -HW, R), (FX, -HW, R), (FX, HW, R), (BX, HW, R)], PEARL)
for s in (1, -1):
    quad([(BX, s * HW, F), (FX, s * HW, F), (FX, s * HW, R), (BX, s * HW, R)], PALE)
    quad([(FX, s * HW, F), (FX, s * BAY_W, F), (FX, s * BAY_W, R), (FX, s * HW, R)], PALE)
quad([(BX, -HW, F), (BX, HW, F), (BX, HW, F + 4.7), (BX, -HW, F + 4.7)], PALE)
quad([(BX, -HW, F + 7.3), (BX, HW, F + 7.3), (BX, HW, R), (BX, -HW, R)], PALE)
for a, b in ((-HW, -6), (6, HW)):
    quad([(BX, a, F + 4.7), (BX, b, F + 4.7), (BX, b, F + 7.3), (BX, a, F + 7.3)], PALE)
ht, hb = height((BAY_X, 0))[0], -height((BAY_X, 0))[0]
for ya, yb in zip(np.linspace(-BAY_W, BAY_W, 5), np.linspace(-BAY_W, BAY_W, 5)[1:]):      # lintel and sill to the hull skin
    ta, tb = height((BAY_X, ya))[0], height((BAY_X, yb))[0]
    quad([(FX, ya, R), (FX, yb, R), (BAY_X, yb, tb), (BAY_X, ya, ta)], SHADE)
    quad([(FX, ya, F), (FX, yb, F), (BAY_X, yb, -(tb * .86 if tb > EDGE + .01 else tb)), (BAY_X, ya, -(ta * .86 if ta > EDGE + .01 else ta))], SHADE)
for s in (1, -1):
    t = height((BAY_X, s * BAY_W))[0]
    quad([(FX, s * BAY_W, F), (FX, s * BAY_W, R), (BAY_X, s * BAY_W, t), (BAY_X, s * BAY_W, -(t * .86 if t > EDGE + .01 else t))], SHADE)


def block(x0, x1, y0, y1, z0, z1, mat, bevel=0.0):
    box(bm, ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), (abs(x1 - x0), abs(y1 - y0), abs(z1 - z0)), mat, bevel)


for x in np.linspace(BX + 3, FX - 1.5, 5):       # arched frames and light lines
    rows = [Vector((x, y, z)) for y, z in ((-HW + .1, F), (-HW + .1, R - 1.8), (-HW + .6, R - .6), (-HW + 1.8, R - .1), (HW - 1.8, R - .1), (HW - .6, R - .6), (HW - .1, R - 1.8), (HW - .1, F))]
    sweep(bm, rows, .24, SHADE, 8)
for y in (-13, -4.5, 4.5, 13):
    for x0 in np.linspace(BX + 3.8, FX - 8, 4):
        block(x0, x0 + 4.2, y - .28, y + .28, R - .16, R - .04, LIT)
for s in (1, -1):
    block(BX, FX, s * (HW - .07), s * HW, F, F + 1.2, BLUE)
block(BX, BX + .07, -HW, HW, F, F + 1.2, BLUE)
block(BX - 2.6, BX - 2.5, -6, 6, F + 3.9, F + 7.4, PALE)        # traffic control room over the hangar
block(BX - 2.5, BX, -6, 6, F + 3.8, F + 3.95, SHADE)
block(BX - 2.5, BX, -6, 6, F + 7.35, F + 7.45, PALE)
for s in (1, -1):
    block(BX - 2.5, BX, s * 6, s * 6.1, F + 3.9, F + 7.4, PALE)
block(BX - 1.9, BX - .5, -5, 5, F + 7.22, F + 7.32, LIT)
block(BX - 1.1, BX - .4, -5.2, 5.2, F + 3.95, F + 4.85, SHADE, .06)
for k, y in enumerate((-4, -2, 0, 2, 4)):
    m = Matrix.Translation((BX - .72, y, F + 5.25)) @ Matrix((Y, Z, X)).transposed().to_4x4() @ Matrix.Rotation(-.3, 4, "X") @ Matrix.Rotation(math.pi, 4, "Y")
    box(bm, m @ Matrix.Translation((0, 0, -.03)), (1.3, .62, .05), DARK, .02)
    screen(bm, m, 1.2, .52, (13, 4, 1, 0, 11)[k], (0, .28, 1, .72))
for y in (-6, -3, 0, 3, 6):
    block(BX - .1, BX + .15, y - .1, y + .1, F + 4.7, F + 7.3, DARK)
for z in (4.7, 7.3):
    block(BX - .1, BX + .15, -6.1, 6.1, F + z - .1, F + z + .1, DARK)
for y in (-16, -8.5, 8.5, 16):                   # crew doors, the outer pair leads to the garden
    block(BX, BX + .16, y - 1.05, y + 1.05, F, F + 2.55, DARK, .04)
    for e in (-1, 1):
        block(BX, BX + .22, y + e * .42 - .36, y + e * .42 + .36, F + .12, F + 2.25, PEARL, .03)
    block(BX, BX + .24, y - .5, y + .5, F + 2.34, F + 2.44, LIT)
    block(BX, BX + .2, y + 1.25, y + 1.5, F + 1.1, F + 1.5, FIELD)
PADS = (-9.0, 9.0)
for y0 in PADS:                                  # the same landing circle and clamps as aboard the ship
    cx = FX - 8.7
    for k in range(40):
        a = 2 * math.pi * k / 40
        if k % 5:
            box(bm, Matrix.Translation((cx + 6.3 * math.cos(a), y0 + 6.3 * math.sin(a), F + .015)) @ Matrix.Rotation(a, 4, "Z"), (.28, .85, .03), BRONZE)
    for x in np.arange(cx - 6, FX - 1, 2.0):
        block(x, x + 1.1, y0 - .12, y0 + .12, F, F + .03, PALE)
    for x in (cx - 2.5, cx + 2.5):
        for y in (y0 - 2.2, y0 + 2.2):
            block(x - .55, x + .55, y - .55, y + .55, F, F + .04, DARK)
            for d in (-.32, .32):
                block(x - .4, x + .4, y + d - .07, y + d + .07, F, F + .12, SHADE)
for k in range(int(BAY_W * 2)):
    block(FX - 1.0, FX - .4, -BAY_W + k, -BAY_W + k + .55, F, F + .03, BRONZE)
for s in (1, -1):                                # cargo, workbench, loader along the side walls
    for k, (sx, sz, c) in enumerate(((2.4, 1.9, BLUE), (2.4, 1.9, PEARL), (2.4, 1.6, SHADE), (1.4, 1.1, BLUE))):
        x = BX + 3.6 + k * 2.9
        block(x - sx / 2, x + sx / 2, s * (HW - 2.4), s * (HW - .5), F + .1, F + sz, c, .08)
        for e in (-1, 1):
            block(x + e * sx * .36 - .06, x + e * sx * .36 + .06, s * (HW - 2.45), s * (HW - .45), F, F + sz + .03, DARK)
        block(x - .22, x + .22, s * (HW - 2.45), s * (HW - .45), F + sz * .45, F + sz * .62, BRONZE)
for s in (1, -1):                                # emitter frame around the force field
    block(FX - .1, FX + .5, s * (BAY_W - .3), s * BAY_W, F, R, DARK)
    block(FX + .1, FX + .4, s * (BAY_W - .36), s * (BAY_W - .29), F + .2, R - .2, FIELD)
block(FX - .1, FX + .5, -BAY_W, BAY_W, F, F + .10, DARK)
block(FX + .1, FX + .4, -BAY_W + .3, BAY_W - .3, F + .10, F + .14, FIELD)
block(FX - .1, FX + .5, -BAY_W, BAY_W, R - .28, R, DARK)
block(FX + .1, FX + .4, -BAY_W + .3, BAY_W - .3, R - .34, R - .27, FIELD)
hangar = finish(bm, "Hangar_01", recalc=False)
instance(hangar, "Hangar_02", rot=(0, 0, math.pi))


def energy_sheet(w=512, h=256):
    gy, gx = np.meshgrid(np.linspace(0, 1, h), np.linspace(0, 1, w), indexing="ij")
    rim = np.minimum(np.minimum(gx, 1 - gx) * 34, np.minimum(gy, 1 - gy) * 9)
    fy, fx = np.meshgrid(np.fft.fftfreq(h) * h, np.fft.fftfreq(w) * w, indexing="ij")
    f = np.hypot(fy, fx)
    no = np.fft.ifft2(np.where(f > 0, 1 / (1 + (f / 7) ** 2) ** 1.25, 0) * np.exp(1j * np.random.default_rng(11).uniform(0, 6.283, (h, w)))).real
    no /= no.std()
    a = np.clip(.014 + .05 * np.exp(-(no / .10) ** 2) + .55 * np.exp(-rim / .13), 0, 1)
    px = np.empty((h, w, 4), np.float32)
    for c, (l, hi) in enumerate(((.04, .62), (.24, .86), (.95, 1.0))):
        px[..., c] = l + (hi - l) * a ** 1.4
    px[..., 3] = a
    img = bpy.data.images.new("force_field", w, h, alpha=True)
    img.pixels.foreach_set(px.ravel())
    img.file_format = "PNG"
    img.pack()
    k = extra("Display force field", (0, 0, 0), glow=1.6)
    nt, b = MATS[k].node_tree, MATS[k].node_tree.nodes["Principled BSDF"]
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    nt.links.new(tex.outputs["Color"], b.inputs["Base Color"])
    nt.links.new(tex.outputs["Color"], b.inputs["Emission Color"])
    nt.links.new(tex.outputs["Alpha"], b.inputs["Alpha"])
    MATS[k].surface_render_method = "BLENDED"
    return k


FF = energy_sheet()
fieldmesh = None
for i, s in ((1, 1), (2, -1)):
    if fieldmesh is None:
        b = bmesh.new()
        uv = b.loops.layers.uv.new("UVMap")
        f = b.faces.new([b.verts.new((0, y, z)) for y, z in ((-BAY_W, F), (BAY_W, F), (BAY_W, R), (-BAY_W, R))])
        f.material_index = FF
        for loop, c in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
            loop[uv].uv = c
        fieldmesh = finish(b, f"BayField_{i:02d}", loc=(s * (FX + .25), 0, 0), recalc=False)
    else:
        instance(fieldmesh, f"BayField_{i:02d}", (s * (FX + .25), 0, 0))
    side = pivot(f"HangarNodes_{i:02d}", rot=(0, 0, 0 if s > 0 else math.pi))
    for k, y0 in enumerate(PADS):
        n_ = 3 + (i - 1) * 2 + k
        for t, x in (("Rest", FX - 8.7), ("Approach", FX + 55), ("Hold", FX + 130)):
            empty(f"Dock_{n_:02d}_{t}", (x, y0, F + 2.3), (-1, 0, 0), side)
        solid(f"Trigger_{n_:02d}", (FX - 8.7, y0, (F + R) / 2), (15, 14, R - F - .8), side)
    for nm, c, sz in (("Floor", ((BX + FX) / 2, 0, F - .3), (FX - BX + 2, 2 * HW, .6)), ("Roof", ((BX + FX) / 2, 0, R + .3), (FX - BX + 2, 2 * HW, .6)),
                      ("Back", (BX - .5, 0, (F + R) / 2), (1, 2 * HW, R - F)), ("Side1", ((BX + FX) / 2, HW + .5, .5), (FX - BX, 1, R - F)), ("Side2", ((BX + FX) / 2, -HW - .5, .5), (FX - BX, 1, R - F)),
                      ("Front1", (FX + .6, (HW + BAY_W) / 2, .5), (1.6, HW - BAY_W, R - F)), ("Front2", (FX + .6, -(HW + BAY_W) / 2, .5), (1.6, HW - BAY_W, R - F))):
        solid(f"Collision_Hangar_{i:02d}_{nm}", c, sz, side)

# ================================================================ windows on level decks, skylights, plates, aerials, running lights
bm = bmesh.new()


def pane(m, w, h, mat):
    for ww, hh, lift, c in ((w + .3, h + .3, .05, DARK), (w, h, .15, mat)):
        f = bm.faces.new([bm.verts.new(m @ Vector((x * ww / 2, y * hh / 2, lift))) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
        f.material_index = c


count = 0
shell = world_tree([bpy.data.objects["Hull"]])
keepers = [(np.array([s * COLLAR[0] + s * 14, t * CY]), 5) for s in (1, -1) for t in (1, -1)] + [(np.array([s * edge_at(BERTH_Y + c), t * (BERTH_Y + c)]), 5) for s in (1, -1) for t in (1, -1) for c in (*CLAMPS, -66)]
z_of = lambda q: height(q)[0]
for g_level in (.055, .19):                 # rows follow the hull at two heights
    line = trace(g_level, 2.5)
    run, on = 0, True
    for k, p in enumerate(line):
        if run <= 0:
            run, on = random.randint(4, 9), random.random() < .62
        run -= 1
        if not on or abs(p[1]) > 200 or np.hypot(*p) < 38 or (abs(p[0]) > 46 and abs(p[1]) < BAY_W + 8):
            continue
        if any(abs(abs(p[1]) - q) < 1.6 for q in SEAMS_Y) or (g_level > .2 and abs(p[1]) > 120):
            continue
        c, n3 = shell.ray_cast(Vector((p[0], p[1], 60)), -Z)[:2]      # flat against the real plating
        if c is None or abs(n3.z) < .2:
            continue
        n3 = n3 if n3.z > 0 else -n3
        t = Vector((-n3.y, n3.x, 0)).normalized()
        upv = n3.cross(t)
        mat = LIT if random.random() < .8 else GLASS
        pane(Matrix.Translation(c) @ Matrix((t, upv, n3)).transposed().to_4x4(), .8, 1.2, mat)
        count += 1
        if g_level < .2:                         # and the same on the underside
            c2, n2 = shell.ray_cast(Vector((c.x, c.y, -60)), Z)[:2]
            if c2 is None or abs(n2.z) < .2:
                continue
            n2 = n2 if n2.z < 0 else -n2
            t = Vector((-n2.y, n2.x, 0)).normalized()
            pane(Matrix.Translation(c2) @ Matrix((t, n2.cross(t), n2)).transposed().to_4x4(), .8, 1.2, mat)
            count += 1
i = 0
while i < len(OUT):                              # two decks of windows along the blue band
    p = OUT[i]
    i += 3
    if abs(p[1]) > 196 or (abs(p[0]) > 55 and abs(p[1]) < BAY_W + 3) or any(np.linalg.norm(p - c) < r for c, r in keepers):
        continue
    if (i // 15) % 4 == 0:
        continue
    s_ = slope(p)
    nn = -s_ / np.linalg.norm(s_)
    m2 = Matrix.Translation((p[0] + nn[0] * .9, p[1] + nn[1] * .9, 0)) @ Matrix((Vector((-nn[1], nn[0], 0)), Z, Vector((nn[0], nn[1], 0)))).transposed().to_4x4()
    h = height(p)[0] * .66
    inner_side = abs(p[0]) < np.interp(abs(p[1]), SPINE[:, 1], SPINE[:, 0]) and abs(p[1]) > 88
    for dz in ((1.55, -1.55) if h > 2.4 and not inner_side else (1.45,) if inner_side and h > 2.2 else ()):
        pane(m2 @ Matrix.Translation((0, dz, 0)), .8, 1.1, LIT if random.random() < .82 else GLASS)
        count += 1
for z in np.arange(20.5, 46, 3.0):               # tower decks
    r = float(np.interp(z, [q[1] for q in fine], [q[0] for q in fine]))
    r2 = float(np.interp(z + .5, [q[1] for q in fine], [q[0] for q in fine]))
    if abs(z - 30) < 1.4:
        continue
    for k in range(32):
        if (k // 5 + int(z)) % 3 == 0:
            continue
        t = 2 * math.pi * k / 32
        d = Vector((math.cos(t), math.sin(t), (r - r2) / .5)).normalized()
        tt = Vector((-math.sin(t), math.cos(t), 0))
        pane(Matrix.Translation(P(r + .02, t, z)) @ Matrix((tt, d.cross(tt), d)).transposed().to_4x4(), .7, 1.2, LIT)
        count += 1
finish(bm, "Windows", recalc=False)
print("windows:", count)

bm = bmesh.new()
for sx in (1, -1):
    for sy in (1, -1):
        for y in (100, 104, 108, 112):           # shared rooms in the arms, under skylights like the ship's
            x0 = np.interp(y, SPINE[:, 1], SPINE[:, 0])
            r0 = np.interp(y, SPINE[:, 1], SPINE[:, 2])
            m = hull.frame(sy * y, sx * (x0 - .30 * r0))
            box(bm, m, (3.4, 2.6, .34), PALE, .08)
            box(bm, m, (2.9, 2.1, .46), LIT)
            box(bm, m, (.18, 2.2, .60), SHADE)
        for y in (74, 140, 168):                 # shield nodes and access plates
            x0 = np.interp(y, SPINE[:, 1], SPINE[:, 0])
            r0 = np.interp(y, SPINE[:, 1], SPINE[:, 2])
            m = hull.frame(sy * (y + 3), sx * (x0 - .34 * r0))
            box(bm, m, (3.2, 5.0, .24), SHADE, .06)
            box(bm, m @ Matrix.Translation((0, -1.9, 0)), (1.6, .3, .34), DARK)
            m = hull.frame(sy * (y - 4), sx * (x0 + .62 * r0))
            box(bm, m, (1.6, 3.4, .5), BRONZE, .1)
            box(bm, m, (.9, 2.6, .66), FIELD)
        m = hull.frame(sy * 196, sx * np.interp(196, SPINE[:, 1], SPINE[:, 0]))      # thruster pod on each arm
        ball(bm, m, (2.6, 3.8, 1.5), SHADE, 20)
        for e in (-1.2, 1.2):
            tube(bm, m @ Vector((0, e, 1.0)), m @ Vector((0, e, 1.95)), .55, .70, BRONZE, 14)
            tube(bm, m @ Vector((0, e, 1.7)), m @ Vector((0, e, 1.98)), .56, .56, DARK, 14)
for k in range(8):                               # dishes and masts around the hall's shoulder
    t = 2 * math.pi * k / 8 + math.pi / 8
    r = 40.0
    m = hull.frame(r * math.sin(t), r * math.cos(t))
    if k % 2:
        tube(bm, m @ Vector((0, 0, -.2)), m @ Vector((0, 0, 1.8)), .5, .3, SHADE, 12)
        revolve(bm, [(.2, 1.8), (2.4, 2.9), (2.55, 3.0), (2.4, 3.05), (.2, 2.1)], [PALE, BRONZE, BRONZE, PALE], m @ Matrix.Rotation(.45, 4, "X"), 24, closed=False)
        tube(bm, m @ Matrix.Rotation(.45, 4, "X") @ Vector((0, 0, 2.0)), m @ Matrix.Rotation(.45, 4, "X") @ Vector((0, 0, 3.7)), .08, .05, BRONZE, 6)
    else:
        box(bm, m, (4.4, 3.0, .5), SHADE, .12)
        box(bm, m, (1.2, 2.2, .8), DARK, .1)
finish(bm, "HullFittings")
RED, GREEN, WHITE = extra("Port light", (1, .02, .02), glow=3), extra("Starboard light", (.02, 1, .10), glow=3), LIT
bm = bmesh.new()
for sy in (1, -1):                               # seen by an arriving pilot: red on the ship's port side, green to starboard
    for sx in (1, -1):
        tip = settle((sx * SPINE[-1][0], sy * 224.0))
        m = Matrix.Translation((tip[0], tip[1] + sy * .8, 0))
        box(bm, m, (2.2, .8, 1.2), DARK, .15)
        box(bm, m, (1.6, 1.0, .7), RED if sx * sy > 0 else GREEN)
box(bm, (0, 0, 84.4), (.6, .6, .6), WHITE)
box(bm, (0, 0, zb - 18.6), (.6, .6, .6), WHITE)
finish(bm, "RunningLights")

# ================================================================ collision
for sx in (1, -1):
    for sy in (1, -1):
        cuts = [46, 78, 108, 138, 168, 196, 219]
        for k, (a, b) in enumerate(zip(cuts, cuts[1:])):
            q = []
            for y in np.linspace(a, b, 4):
                xa, xb = edge_at(y) if y > 62 else 14, np.interp(y, SPINE[:, 1], SPINE[:, 0]) + np.interp(y, SPINE[:, 1], SPINE[:, 2]) * (.99 if y < 214 else .7) + .9
                h = height((np.interp(y, SPINE[:, 1], SPINE[:, 0]), y))[0]
                e_ = height((xb - .9, y))[0]
                xa = max(xa, 9.0)
                q += [Vector((sx * xa, sy * y, s_ * e_ * .7)) for s_ in (1, -1)] + [Vector((sx * xb, sy * y, s_ * e_ * .7)) for s_ in (1, -1)] + [Vector((sx * (xa * .5 + xb * .5), sy * y, s_ * h)) for s_ in (1, -.86)]
            convex(f"Collision_Arm_{'P' if sx > 0 else 'S'}{'A' if sy > 0 else 'F'}_{k + 1}", q)
hall = lambda cond: [Vector((x, y, z)) for x in np.linspace(-66, 66, 23) for y in np.linspace(-46, 46, 17) if field((x, y))[0][0] > -.01 and cond(x, y) for z in (height((x, y))[0], -height((x, y))[0] * .86)]
convex("Collision_Hall_Core", hall(lambda x, y: abs(x) < BX - 3))
for s, tag in ((1, "P"), (-1, "S")):
    for e, t2 in ((1, "A"), (-1, "F")):
        convex(f"Collision_Hall_{tag}{t2}", hall(lambda x, y: x * s > BX - 4 and y * e > HW + .5) + [Vector((s * (BX - 3), e * (HW + 1), z)) for z in (-8, 8)])
    top_ = [p for p in hall(lambda x, y: x * s > BX - 4 and abs(y) < HW + 1) if p.z > 0]
    convex(f"Collision_Hall_{tag}Roof", top_ + [Vector((p.x, p.y, R + .4)) for p in top_])
    bot_ = [p for p in hall(lambda x, y: x * s > BX - 4 and abs(y) < HW + 1) if p.z < 0]
    convex(f"Collision_Hall_{tag}Keel", bot_ + [Vector((p.x, p.y, F - .4)) for p in bot_])
ringpts = lambda prof: [P(r, t, z) for r, z in prof for t in np.linspace(0, 2 * math.pi, 13)[:-1]]
convex("Collision_Tower_1", ringpts([(17, 14), (9, 26)]))
convex("Collision_Tower_2", ringpts([(9, 25), (8.4, 50)]))
convex("Collision_Tower_3", ringpts([(9, 50), (18, 57), (17, 63), (4, 69)]))
convex("Collision_Tower_4", ringpts([(10, 72), (10, 74), (1, 84)]))
convex("Collision_Reactor", ringpts([(20, bot - .5), (9.8, bot - 8), (8.4, zb - 3), (1, zb - 18)]))
tidy(root, 8.0)

# ================================================================ room for everyone, clear approach
gx, gy = np.meshgrid(np.arange(-95, 96, 2.0), np.arange(-225, 226, 2.0))
P2 = np.stack([gx.ravel(), gy.ravel()], 1)
inside_ = field(P2)[0] > 0
vol = (height(P2[inside_]) * 1.86).sum() * 4
people = 2 * 310 + 400
print(f"hull volume {vol:,.0f} m3; half pressurised gives {vol / 2 / people:.0f} m3 each for {people} people (two ships' companies of 310 and 400 residents)")
bpy.context.view_layer.update()
export(root, os.path.join(HERE, "open_door.glb"))

ships = []
if "fit" in ARGS or wanted_group("1"):
    first, parts = bring(os.path.join(HERE, "common_resolve.glb"), "Ship1")
    ships.append((first, parts))
if "fit" in ARGS:
    for c in list(CLIPS):
        if c != "Idle":
            pose(c, 0)
    stat = [o for o in root.children_recursive if o.type == "MESH" and not o.hide_render and not o.name.startswith("BayField")]
    names = {o.name: world_tree([o]) for o in stat}
    skin = world_points([o for o in parts if o.type == "MESH" and not o.hide_render and not o.name.startswith(("Bay", "Shield"))], 4)
    skin = np.unique(np.round(skin), axis=0)
    print("ship sample points:", len(skin))
    for label, y in (("Hold", BERTH_Y + 420), ("Approach", BERTH_Y + 190), ("+120", BERTH_Y + 120), ("+60", BERTH_Y + 60), ("+25", BERTH_Y + 25), ("+8", BERTH_Y + 8), ("Rest, everything stowed", BERTH_Y)):
        best = (99, "-", None)
        for q in skin + np.array([0, y, 0]):
            if q[1] > 300:
                continue
            for nm, t_ in names.items():
                h = t_.find_nearest(Vector(q), best[0])
                if h[0] and h[3] < best[0]:
                    best = (h[3], nm, tuple(q.round(0)))
        print(f"clearance around the ship at {label}: {best[0]:.1f} m, nearest {best[1]} {best[2]}")
    for c in CLIPS:
        if "Berth_01" in c:
            pose(c, 1)
    first.matrix_world = bpy.data.objects["Dock_01_Rest"].matrix_world
    bpy.context.view_layer.update()
    named = {o.name.split(".")[0]: o for o in parts}
    # my own port nodes come first in bpy.data, so read both sides from their own lists
    mine = {o.name: o for o in root.children_recursive}
    for a, b in (("Port_01", "Port_01"), ("Port_02", "Port_02")):
        ps = next(o for o in parts if o.name.split(".")[0] == b).matrix_world
        pm = mine[a].matrix_world
        print(f"gangway {a} meets the ship's {b}: {(ps.translation - pm.translation).length:.3f} m apart, facing {(ps.to_quaternion() @ Vector((0, -1, 0))).dot(pm.to_quaternion() @ Vector((0, -1, 0))):+.2f} (-1 is face to face)")
    hull_tree = world_tree([named["Hull"]])
    for o in root.children_recursive:
        if o.type == "MESH" and o.name.startswith("Berth_01_") and o.name.endswith(("_Jaw", "_Boom", "_Tunnel")):
            near = min((hull_tree.find_nearest(o.matrix_world @ v.co)[3], tuple(round(c, 1) for c in o.matrix_world @ v.co)) for v in o.data.vertices)
            print(f"  {o.name}: {near[0]:.2f} m from the hull at {near[1]}")
    shuttle, sp = bring(os.path.join(HERE, "good_errand.glb"), "Fit", end=("Gear_Deploy",))
    shuttle_pts = world_points([o for o in sp if o.type == "MESH" and not o.hide_render], 6)
    for nm in ("Dock_03", "Dock_04"):
        rest = np.array(mine[nm + "_Rest"].matrix_world)
        away = np.array(mine[nm + "_Approach"].matrix_world)[:3, 3] - rest[:3, 3]
        w = shuttle_pts @ rest[:3, :3].T + rest[:3, 3]
        near_h = {n_: t_ for n_, t_ in names.items() if n_ in ("Hangar_01", "Hull", "Windows", "HullFittings")}
        for f_ in (0, .1, .16, .22, .4, 1):
            best = (99, "-")
            for q in w[w[:, 2] > F + 1.0] + away * f_:
                for n_, t_ in near_h.items():
                    h = t_.find_nearest(Vector(q), best[0])
                    if h[0] and h[3] < best[0] and h[0].z > F + .3:
                        best = (h[3], n_)
            print(f"shuttle on {nm}, {f_:.0%} of the way out: {best[0]:.2f} m clear ({best[1]}), lowest point {w[:, 2].min() - F:+.3f} m from the deck")
    for o in sp + [shuttle]:
        bpy.data.objects.remove(o)

# ================================================================ pictures
suns = space(1.0)
camera()
scene.eevee.shadow_pool_size = "1024"
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "open_door.blend"))
for i, s in ((1, 1), (2, -1)):
    for x, y in ((BX + 4, -14), (BX + 4, 14), (FX - 9, 0), (FX - 3, -13), (FX - 3, 13)):
        light("POINT", (s * x, s * y, R - 1.6), 1300, (1, .86, .68), size=.6)
for k in range(8):
    light("POINT", P(24, k * math.pi / 4, 12), 700, (1, .88, .7), size=1.0)
for c in CLIPS:
    if c != "Idle":
        pose(c, 0)
if ships and wanted_group("1"):
    first, parts = ships[0]

    def place(name, m):
        h = bpy.data.objects.new(name, None)
        bpy.context.collection.objects.link(h)
        copies = {o: o.copy() for o in parts}
        for o, c in copies.items():
            bpy.context.collection.objects.link(c)
            c.parent = copies.get(o.parent, h)
            c.matrix_parent_inverse = o.matrix_parent_inverse
        h.matrix_world = m
        return h, list(copies.values())

    mine = {o.name: o for o in root.children_recursive}
    second = place("Ship2", mine["Dock_02_Rest"].matrix_world)
    first.matrix_world = mine["Dock_01_Approach"].matrix_world @ Matrix.Translation((0, -40, 0))
    small, sp = bring(os.path.join(HERE, "good_errand.glb"), "Errand", mine["Dock_04_Rest"].matrix_world, end=("Gear_Deploy", "Hatch_Open"))
    flying, sp2 = bring(os.path.join(HERE, "good_errand.glb"), "Errand2", mine["Dock_03_Approach"].matrix_world, end=())
    for c in CLIPS:
        if "Berth_02" in c:
            pose(c, 1)
    show2 = lambda on: [setattr(o, "hide_render", not on or o.name.startswith(("Collision", "Trigger", "Icosphere"))) for o in second[1] + parts]
    show2(False)
    shot("15_station_hero", (330, -430, 215), (-14, 0, -4), 43)
    shot("16_station_top", (-1, .01, 660), (0, 0, 0), 48)
    show2(True)
    for c in CLIPS:
        if "Berth_01" in c:
            pose(c, 1)
    first.matrix_world = mine["Dock_01_Rest"].matrix_world
    shot("17_station_docked", (400, -560, 300), (0, 0, -8), 45)
    shot("17_station_docked_top", (-1, .01, 900), (0, 0, 0), 46)
    for c in CLIPS:
        if "Berth_01" in c:
            pose(c, 0)
    show2(False)
    shot("18_station_berth", (34, 330, 34), (-4, 90, 2), 32)
    shot("18_station_hangar", (124, -19, 10), (52, 1.5, .4), 34)
    shot("18_station_hangar_inside", (BX + 1.5, 19.0, F + 5.4), (FX, -9, F + 1.0), 19)
    shot("18_station_garden", (52, -40, 47), (0, 0, 18), 40)
    show2(True)
    first.matrix_world = mine["Dock_01_Rest"].matrix_world
    for c in CLIPS:
        if "Berth_01" in c:
            pose(c, 1)
    shot("18_station_gangway", (74, 215, 19), (50, 172, 0), 36)
print("DONE")
