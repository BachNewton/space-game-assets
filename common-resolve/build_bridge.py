"""Builds the bridge of the Common Resolve as a walkable room, true to scale.

Run through the queue:  python ..\\tools\\run_blender.py build_bridge.py [draft] [views=12,13] [norender]

Seven stations (crew-profile.md): command two steps up in the middle, helm and operations low and to either
side of the view ahead, and sciences, communications, tactical and engineering turned inwards, so the crew see each other.
Visitors stand behind the rail. Nine tall windows sweep round the front inside the crown that build_ship.py puts over the room.
Origin on the floor in the middle of the room, forward along -Y, metres. Ship position: see SHIP_AT below.
What the surfaces are made of comes from tools/materials.py, and what the screens show from console_pictures.py.
Writes common_resolve_bridge.blend, common_resolve_bridge.glb and renders 12 to 14.
"""
import math
import os
import random
import subprocess
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import delaunay_2d_cdt

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
OFFICERS = os.path.join(HERE, "crew")
sys.path.insert(0, os.path.join(HERE, "..", "tools"))
import materials
import room_lamps
import solid_room
from console_pictures import RECTS, SIZE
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
    if not name.startswith(("Collision", "Trigger")):          # broad faces stay flat, their bevels take the bend
        m = ob.modifiers.new("Normals", "WEIGHTED_NORMAL")
        m.keep_sharp = True
        bpy.context.view_layer.update()
        ob.data = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        ob.modifiers.clear()
        bpy.data.meshes.remove(mesh)
        ob.data.name = name
    return ob


def soften(bm, width=.003, segments=2, angle=40):
    """Rounds every sharp edge added since the last call, so that edges catch the light."""
    bmesh.ops.recalc_face_normals(bm, faces=[f for f in bm.faces if not f.tag])
    bm.normal_update()
    edges = [e for e in bm.edges if len(e.link_faces) == 2 and not any(f.tag for f in e.link_faces) and e.calc_face_angle(0) > math.radians(angle)]
    if edges and width:
        bmesh.ops.bevel(bm, geom=edges, offset=width, offset_type="OFFSET", segments=segments, profile=.5, affect="EDGES", clamp_overlap=True, material=-1, loop_slide=True)
    for f in bm.faces:
        f.tag = True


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
        out = bmesh.ops.bevel(bm, geom=edges, offset=min(bevel, min(size) * .48), segments=2 if max(size) > 2 or bevel > .002 else 1, profile=.6, affect="EDGES")
        for f in out["faces"]:
            f.material_index = mat


def tube(bm, a, b, r0, r1, mat, seg=32, cap=True):
    a, b = Vector(a), Vector(b)
    m = (b - a).to_track_quat("Z", "Y").to_matrix().to_4x4()
    m.translation = (a + b) / 2
    paint(bmesh.ops.create_cone(bm, cap_ends=cap, segments=seg, radius1=r0, radius2=r1, depth=(b - a).length, matrix=m), mat)


def ball(bm, m, size, mat, seg=16):
    if not isinstance(m, Matrix):
        m = Matrix.Translation(m)
    paint(bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=max(seg // 2, 4), radius=1, matrix=m @ Matrix.Diagonal((*size, 1))), mat)


def loft(bm, loops, mat, closed=True, cap=True, ring=False, uv=True):
    """Skin a list of equal-length point loops. `mat` is an index or a function of (row, column).
    UVs are drawn in meters, U along the list of loops and V around each, so grain and weave follow the part."""
    lay, drawn = bm.loops.layers.uv.verify(), bm.faces.layers.int.get("drawn") or bm.faces.layers.int.new("drawn")
    P = np.array([[tuple(p) for p in loop] for loop in loops], float)
    n = P.shape[1]
    along = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(np.concatenate([P, P[:1]]) if ring else P, axis=0), axis=2).mean(1))])
    around = np.concatenate([[0], np.cumsum(np.linalg.norm(np.roll(P, -1, 1) - P, axis=2).mean(0))])
    vs = [[bm.verts.new(p) for p in loop] for loop in loops]
    pairs = list(zip(vs, vs[1:])) + ([(vs[-1], vs[0])] if ring else [])
    for i, (a, b) in enumerate(pairs):
        for k in range(n if closed else n - 1):
            f = bm.faces.new((a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]))
            f.material_index = mat(i, k) if callable(mat) else mat
            if uv:
                f[drawn] = 1
                for l, (g, h) in zip(f.loops, ((i, k), (i, k + 1), (i + 1, k + 1), (i + 1, k))):
                    l[lay].uv = along[g], around[h]
    if cap and not ring:
        for i, end in ((0, vs[0]), (len(vs) - 2, vs[-1])):
            bm.faces.new(end).material_index = mat(i, 0) if callable(mat) else mat


def sweep(bm, path, r, mat, seg=14, cap=True):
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


def revolve(bm, profile, mats, m=Matrix(), seg=64, closed=True, arc=(0, 2 * math.pi)):
    """profile: (radius, height along Z of m). UVs run round the part in meters, except on deck covering."""
    lay, drawn = bm.loops.layers.uv.verify(), bm.faces.layers.int.get("drawn") or bm.faces.layers.int.new("drawn")
    up = np.concatenate([[0], np.cumsum([math.dist(p, q) for p, q in zip(profile, profile[1:] + profile[:1])])])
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
            if MATS[f.material_index].name != "Deck covering":
                f[drawn] = 1
                r = (profile[k][0] + profile[(k + 1) % n][0]) / 2 * (arc[1] - arc[0]) / seg
                for l, (g, h) in zip(f.loops, ((s, k), (s, k + 1), (s + 1, k + 1), (s + 1, k))):
                    l[lay].uv = g * r, up[h]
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
        self.areas, self.lines, self.sign, self.meters = [], [], 1, None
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
        n = 200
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
        n = max(4, round(200 * (b - a) / (self.vs[-1] - self.vs[0])))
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
        lay, drawn = bm.loops.layers.uv.verify(), bm.faces.layers.int.get("drawn") or bm.faces.layers.int.new("drawn")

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
                face = bm.faces.new(q)
                face.material_index = use(*c) if callable(use) else use
                if self.meters:
                    face[drawn] = 1
                    for l, i in zip(face.loops, f):
                        l[lay].uv = self.meters(*self.p2[i])
            except ValueError:
                pass

    def jamb(self, bm, name, mat, a=0.0, b=None):
        """Walls of a hole, from offset a to offset b."""
        b = -self.thick if b is None else b
        for n, outline, _ in self.areas:
            if n == name:
                at = lambda o: [self.fn(*p) + self.normal(*p) * o for p in outline]
                loft(bm, [at(a), at(b)], mat, cap=False)

    def trim(self, bm, name, mat, w=.05, h=.03, seg=12):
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


def unwrap(ob):
    """UVs at true scale: one repeat covers tile_m of the face's material. Faces with drawn UVs (in meters) keep their direction, screens
    keep their picture, and everything else is projected along its main axis."""
    me = ob.data
    nl, np_ = len(me.loops), len(me.polygons)
    lay = me.uv_layers[0] if me.uv_layers else me.uv_layers.new(name="UVMap")
    old, co, idx, nrm, tot, mi = np.empty(nl * 2), np.empty(len(me.vertices) * 3), np.empty(nl, int), np.empty(np_ * 3), np.empty(np_, int), np.empty(np_, int)
    lay.data.foreach_get("uv", old)
    me.vertices.foreach_get("co", co)
    me.loops.foreach_get("vertex_index", idx)
    me.polygons.foreach_get("normal", nrm)
    me.polygons.foreach_get("loop_total", tot)
    me.polygons.foreach_get("material_index", mi)
    own = np.zeros(np_, int)
    if "drawn" in me.attributes:
        me.attributes["drawn"].data.foreach_get("value", own)
        me.attributes.remove(me.attributes["drawn"])
    lay = me.uv_layers[0]
    each = lambda per_face: np.repeat(per_face, tot)     # noqa: E731
    size = np.array([m.get("tile_m", 1.0) if m else 1.0 for m in me.materials] or [1.0])
    axis = np.abs(nrm.reshape(-1, 3)).argmax(1)
    out = np.take_along_axis(co.reshape(-1, 3)[idx], np.array([[1, 2], [0, 2], [0, 1]])[each(axis)], 1)
    keep = each(own) == 1
    old = old.reshape(-1, 2)
    out[keep] = old[keep]
    out /= size[each(mi)][:, None]
    show = np.array([bool(m) and m.name.startswith("Display") for m in me.materials] or [False])[each(mi)]
    out[show] = old[show]
    lay.data.foreach_set("uv", out.ravel())


def tidy(top):
    """UVs on everything and no unused material slots."""
    for ob in {o.data.name: o for o in top.children_recursive if o.type == "MESH"}.values():
        me = ob.data
        unwrap(ob)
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
                              export_animations=bool(CLIPS), export_animation_mode="NLA_TRACKS", export_lights=True, export_extras=True)
    for name in CLIPS:
        for ob, prop, keys in CLIPS[name]:
            for tr in ob.animation_data.nla_tracks:
                tr.mute = True
    print("EXPORTED", os.path.basename(path), "triangles, each mesh once:", triangles(top),
          "in scene:", sum(len(p.vertices) - 2 for o in top.children_recursive if o.type == "MESH" and not o.name.startswith(("Collision", "Trigger")) for p in o.data.polygons),
          "clips:", sorted(CLIPS))


# ================================================================ screens
DISPLAY = None


def displays(glow=1.5):
    """One material for every screen: dark glass over the pictures of console_pictures.py."""
    global DISPLAY
    sheet, source = os.path.join(HERE, "console_pictures.jpg"), os.path.join(HERE, "console_pictures.py")
    if not os.path.exists(sheet) or os.path.getmtime(sheet) < os.path.getmtime(source):
        subprocess.run(["python", source], check=True)
    DISPLAY = extra("Displays", (.006, .008, .012), 0, .16, glow=glow)
    nt = MATS[DISPLAY].node_tree
    tex, b = nt.nodes.new("ShaderNodeTexImage"), nt.nodes["Principled BSDF"]
    tex.image = bpy.data.images.load(sheet)
    nt.links.new(tex.outputs["Color"], b.inputs["Emission Color"])


def picture_uv(k, u, v):
    x, y, w, h = RECTS[k]
    return (x + 3 + (w - 6) * u) / SIZE, 1 - (y + h - 3 - (h - 6) * v) / SIZE


def ring_of(at, u0, u1, v0, v1, grow, lift, r, n=9, m=10):
    """A rounded rectangle on a surface at(u, v, lift), all in meters, grown outward by `grow`."""
    pts = []
    for cu, cv, a0 in ((u1 - r, v1 - r, 0), (u0 + r, v1 - r, 90), (u0 + r, v0 + r, 180), (u1 - r, v0 + r, 270)):
        pts += [(cu + (r + grow) * math.cos(math.radians(a0 + 90 * k / n)), cv + (r + grow) * math.sin(math.radians(a0 + 90 * k / n))) for k in range(n + 1)]
    out = []
    for a, b in zip(pts, pts[1:] + pts[:1]):     # long sides follow the bend of the surface
        k = m if math.hypot(b[0] - a[0], b[1] - a[1]) > 3 * r else 1
        out += [(a[0] + (b[0] - a[0]) * j / k, a[1] + (b[1] - a[1]) * j / k) for j in range(k)]
    return [at(u, v, lift) for u, v in out]


def framed(bm, at, w, h, k=None, r=.008, rim=.009, high=.007, mat=None, bend=11, crop=(0, 0, 1, 1), fill=None):
    """A screen set in its frame: a rounded metal rim stands around glass that lies a little lower. at(u, v, lift) gives points, u 0 to w to
    the viewer's right, v 0 to h upward. crop shows part of picture k; without k it is a plate of material `fill`."""
    rows = [ring_of(at, 0, w, 0, h, g, l, r, m=bend) for g, l in ((-.0005, .0005), (.0005, high - .0015), (.002, high), (rim - .002, high), (rim, high - .002), (rim + .0005, -.006))]
    loft(bm, rows, SHADE if mat is None else mat, cap=False)
    lay = bm.loops.layers.uv.verify()
    us, vs = np.linspace(0, w, bend + 1), np.linspace(0, h, 3 if bend < 20 else 9)
    grid = [[bm.verts.new(at(u, v, .0015)) for v in vs] for u in us]
    for i in range(len(us) - 1):
        for j in range(len(vs) - 1):
            f = bm.faces.new((grid[i][j], grid[i + 1][j], grid[i + 1][j + 1], grid[i][j + 1]))
            f.material_index = DISPLAY if k is not None else fill
            for l, (a, b) in zip(f.loops, ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))):
                if k is not None:
                    l[lay].uv = picture_uv(k, crop[0] + (crop[2] - crop[0]) * us[a] / w, crop[1] + (crop[3] - crop[1]) * vs[b] / h)


def fastener(bm, m, r=.008):
    """A quarter-turn fastener: collar, sunk head and slot. m: Z out of the surface."""
    revolve(bm, [(r * 1.35, -.002), (r * 1.35, .0008), (r * 1.2, .0016), (r * 1.02, .0016), (r, .0004), (0, .0016)], SHADE, m, 12, closed=False)
    box(bm, m @ Matrix.Rotation(.6, 4, "Z") @ Matrix.Translation((0, 0, .0017)), (r * 1.3, r * .22, .0008), DARK)


def button(bm, m, r=.0075, cap=None):
    """A push button in a metal collar."""
    cap = PALE if cap is None else cap
    revolve(bm, [(r * 1.4, -.001), (r * 1.4, .002), (r * 1.25, .003), (r * 1.08, .003), (r * 1.05, .001)], SHADE, m, 18 if r < .01 else 48, closed=False)
    revolve(bm, [(r, .0), (r, .0045), (r * .86, .0058), (0, .0062)], cap, m, 18 if r < .01 else 48, closed=False)


def knob(bm, m, r=.014, high=.016):
    """A turning control with a fluted grip and a pointer."""
    revolve(bm, [(r * 1.35, -.001), (r * 1.35, .0015), (r * 1.2, .0025), (r * .9, .0025)], SHADE, m, 32, closed=False)
    n = 48
    rows = [[m @ Vector(((r * s_ - f * .0009 * (k % 4 < 2)) * math.cos(math.tau * k / n), (r * s_ - f * .0009 * (k % 4 < 2)) * math.sin(math.tau * k / n), z)) for k in range(n)]
            for z, s_, f in ((.002, 1, 1), (high - .003, .95, 1), (high - .001, .90, .3), (high, .80, 0))]
    loft(bm, rows, DARK)
    box(bm, m @ Matrix.Translation((0, r * .45, high + .0002)), (.0016, r * .6, .0008), LIT)


def rocker(bm, m, on=True):
    """A two-way switch in its frame, with a light that shows its state."""
    box(bm, m @ Matrix.Translation((0, 0, .001)), (.020, .034, .003), SHADE, .001)
    box(bm, m @ Matrix.Translation((0, 0, .0045)) @ Matrix.Rotation(.16 if on else -.16, 4, "X"), (.013, .024, .006), DARK, .0015)
    box(bm, m @ Matrix.Translation((0, .0225, .0012)), (.010, .004, .0020), LIT if on else SHADE)


def vent(bm, at, w, h, slats=5):
    """An air outlet: a rounded metal frame with angled slats over a dark opening. at(u, v, lift) as in framed()."""
    framed(bm, at, w, h, r=.012, rim=.012, high=.010, fill=DARK, bend=8)
    c, s, half = math.cos(.7), math.sin(.7), h / slats * .36
    for k in range(slats):
        y = h * (k + .5) / slats
        loft(bm, [[at(x, y + c * a - s * b, .006 + -s * a - c * b) for a, b in ((-half, -.0011), (half - .0008, -.0011), (half, 0), (half - .0008, .0011), (-half, .0011))] for x in np.linspace(.001, w - .001, 9)], SHADE)


def plate(bm, at, w, h, mat, thick=.006, r=.018, pull=True):
    """A cover that comes off: a rounded plate on four fasteners, with a small pull. at(u, v, lift) as in framed()."""
    rows = [ring_of(at, 0, w, 0, h, g, l, r, m=8) for g, l in ((0, -.02), (0, thick - .002), (-.0006, thick - .0006), (-.002, thick))]
    loft(bm, rows, mat, uv=False, cap=False)
    us, inner = np.linspace(r, w - r, 9), [bm.verts.new(p) for p in rows[-1]]
    bmesh.ops.triangle_fill(bm, use_beauty=True, edges=[bm.edges.new((a, b)) for a, b in zip(inner, inner[1:] + inner[:1])])
    for f in {f for v in inner for f in v.link_faces}:
        f.material_index = mat
    for x in (.028, w - .028):
        for y in (.028, h - .028):
            fastener(bm, spot(at, x, y, thick), .007)
    if pull:
        m = spot(at, w / 2, h - .072, thick)
        framed(bm, flat_at(m @ Matrix.Translation((-.05, -.013, .0016))), .10, .026, r=.010, rim=.004, high=.003, fill=DARK, bend=1)
        sweep(bm, [m @ Vector(p) for p in ((-.040, 0, 0), (-.034, 0, .008), (.034, 0, .008), (.040, 0, 0))], .0035, BRONZE, 10)


def flat_at(m):
    """at() for a flat screen: m is the frame of its lower left corner."""
    return lambda u, v, lift: m @ Vector((u, v, lift))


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


def officer(color, loc, turn=0.0, clip="Idle", rank=3):
    """A bridge officer in the first frame of a clip, hips over `loc` when seated."""
    holder, new = bring(os.path.join(OFFICERS, f"officer_{color}.glb"), "Officer", Matrix.Translation(loc) @ Matrix.Rotation(math.radians(turn), 4, "Z"))
    rig = next(o for o in new if o.type == "ARMATURE")
    track = next(t for t in rig.animation_data.nla_tracks if t.name.split(".")[0] == clip)
    track.mute, now = False, bpy.context.scene.frame_current
    bpy.context.scene.frame_set(int(track.strips[0].frame_start) + 1)
    held = {pb.name: pb.matrix_basis.copy() for pb in rig.evaluated_get(bpy.context.evaluated_depsgraph_get()).pose.bones}
    track.mute = True
    bpy.context.scene.frame_set(now)
    for pb in rig.pose.bones:
        pb.matrix_basis = held[pb.name]
    bpy.context.view_layer.update()
    if clip == "Seated":
        off = rig.matrix_world @ rig.pose.bones["hips"].head - Vector(loc)
        holder.location -= Vector((off.x, off.y, 0))
    for o in new:
        if o.type == "MESH" and o.data.shape_keys:                            # a resting face with a slight smile
            o.data.shape_keys.animation_data_clear()
            for key in o.data.shape_keys.key_blocks[1:]:
                key.value = .35 if key.name == "smile" else 0
        if o.name.startswith("RankBar_") and int(o.name[8]) > rank:
            o.hide_render = True
    bpy.context.view_layer.update()
    return holder, rig, new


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
displays(1.7)
CLOTH = extra("Seat cloth", (.030, .055, .10), 0, .8)
WOOD = extra("Warm composite", (.21, .105, .052), 0, .5)
SOIL = extra("Soil", (.045, .030, .020), 0, .95)
LEAF = extra("Leaves", (.045, .16, .040), 0, .65)
DECK = extra("Deck covering", (.13, .15, .18), 0, .75)
CARPET = extra("Carpet", (.022, .060, .135), 0, .93)
PANEL = extra("Wall panels", (.56, .58, .60), 0, .46)
CEIL = extra("Ceiling panels", (.56, .57, .58), 0, .62)
TINT = extra("Tinted glass", (.012, .018, .026), 0, .07)
for k_, set_, color_, rough_, metal_ in (             # what each surface is made of: materials.py
        (PEARL, "painted", (.45, .48, .52), .44, 0), (PALE, "painted", (.56, .58, .60), .44, 0), (SHADE, "cast", (.33, .37, .42), .42, .75),
        (BLUE, "painted", (.022, .070, .17), .36, 0), (DARK, "composite", (.028, .032, .040), .55, 0), (BRONZE, "brushed", (.60, .42, .26), .30, 1),
        (CLOTH, "cloth", (.060, .105, .19), .85, 0), (WOOD, "wood", (.20, .098, .048), .42, 0), (LEAF, "leaf", (.050, .17, .040), .46, 0),
        (DECK, "deck", (.13, .15, .18), .84, 0), (CARPET, "carpet", (.022, .060, .135), .93, 0), (PANEL, "wall_panel", (.56, .58, .60), .46, 0),
        (SOIL, "cast", (.045, .030, .020), .95, 0), (CEIL, "ceiling", (.56, .57, .58), .62, 0)):
    materials.dress(MATS[k_], set_, color_, rough_, metal_)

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
BACK_V = [round(float(np.interp(a, AB, VB)), 5) for a in np.linspace(0, AB[-1], 81)]
SWEEP = [round(q, 5) for v in np.linspace(.5035, .5345, 14) for q in (v, 1.5 - v)]
ROUND = sorted({*np.linspace(0, 1, 201), *np.linspace(.5, .54, 41), *np.linspace(.96, 1, 41)})
room = Skin(wall, [0, .08, .16, .24, .28, .32, .39, .46, .53, .60, .67, .74, .80, .86, .90, .95, 1.0],
            sorted(set([round(v_arc(a), 5) for a in np.linspace(0, ARC[-1], 91)] + BACK_V + SWEEP)),
            9, PALE, thick=SKIN, sign=1)
UP = np.concatenate([[0], np.cumsum([(wall(b_, .25) - wall(a_, .25)).length for a_, b_ in zip(np.linspace(0, .99, 100), np.linspace(.01, 1, 100))])])
room.meters = lambda u, v: (float(np.interp(v, VB, AB)) if v <= .5 else AB[-1] + float(np.interp(v, VS, ARC)), float(np.interp(u, np.linspace(0, 1, 101), UP)))
if room.normal(.1, 0.02).x < 0:
    room.sign = -1
room.area("Dado", [(0, v) for v in ROUND] + [(.245, v) for v in reversed(ROUND)], BLUE)
PANES = []
for i, (a, b) in enumerate(zip(EDGE_S, EDGE_S[1:])):
    PANES.append(f"Pane{i + 1}")
    mid, wide = (a + b) / 2, (b - a) / 2 - .075
    tall, r = (wall(.592, v_arc(mid)) - wall(.328, v_arc(mid))).length / 2, .13
    ring = [(sx * (wide - r) + r * math.cos(a0 + q), sy * (tall - r) + r * math.sin(a0 + q)) for sx, sy, a0 in ((1, 1, 0), (-1, 1, math.pi / 2), (-1, -1, math.pi), (1, -1, 1.5 * math.pi)) for q in np.linspace(0, math.pi / 2, 11)]
    full = []                                    # round corners, and sides that bend with the wall
    for p, q in zip(ring, ring[1:] + ring[:1]):
        k = max(1, round(math.dist(p, q) / .2))
        full += [(p[0] + (q[0] - p[0]) * j / k, p[1] + (q[1] - p[1]) * j / k) for j in range(k)]
    room.area(PANES[-1], [(.460 + y / tall * .132, v_arc(mid + x)) for x, y in full], None)
DOOR_W, DOOR_H, STEP = 1.7, 2.12, .16
z_rear = [(0, 0), (.24, .96), (.32, 1.10), (.60, 1.92), (.80, 2.62)]


def u_rear(z):
    lo, hi = 0, 1
    for _ in range(40):
        m = (lo + hi) / 2
        lo, hi = (m, hi) if wall(m, .25).z < z else (lo, m)
    return lo


sq = lambda k, n, e: [math.copysign(abs(t) ** (2 / e), t) for t in (math.cos(2 * math.pi * k / n), math.sin(2 * math.pi * k / n))]
way, r_ = [], .17                                  # the doorway: round corners above, straight legs that run down past the floor
for x, z in [(DOOR_W / 2, z) for z in np.linspace(STEP - .07, STEP + DOOR_H - r_, 24)] + [(DOOR_W / 2 - r_ + r_ * math.cos(a), STEP + DOOR_H - r_ + r_ * math.sin(a)) for a in np.linspace(0, math.pi / 2, 14)[1:]]:
    way.append((x, z))
top_ = [(x, STEP + DOOR_H) for x in np.linspace(DOOR_W / 2 - r_, -DOOR_W / 2 + r_, 15)[1:-1]]
low_ = [(x, STEP - .07) for x in np.linspace(-DOOR_W / 2, DOOR_W / 2, 19)[1:-1]]
way = way + top_ + [(-x, z) for x, z in reversed(way)] + low_
room.area("Door", [(u_rear(z), v_rear(x)) for x, z in way], None)
room.area("Cove", [(.925, v) for v in ROUND] + [(.965, v) for v in reversed(ROUND)], LIT)
PANEL_X = (-6.4, -4.6, -2.7, 2.7, 4.6, 6.4)          # joints between the wall panels
for x in PANEL_X:
    room.seam([(u, v_rear(x)) for u in np.linspace(.247, .921, 42)], .012, .012)
    room.seam([(u, v_rear(x)) for u in np.linspace(.012, .243, 16)], .010, .010)
for u in (.60, .80):
    for a, b in ((0, v_rear(.87)), (v_rear(-.87), .5)) if u < .7 else ((0, .5),):
        room.seam([(u, v) for v in np.linspace(a, b, 90)], .012, .012)
    for a, b in ((.5, v_arc(S0)), (v_arc(ARC[-1] - S0), 1)):
        room.seam([(u, v) for v in np.linspace(a, b, 44)], .012, .012)
room.solve()
bm = bmesh.new()
room.emit(bm)
for w in PANES:
    room.jamb(bm, w, SHADE, 0, SKIN)
    room.trim(bm, w, DARK, .028, .03, 12)
room.jamb(bm, "Door", BRONZE, 0, .30)
room.trim(bm, "Door", BRONZE, .05, .035, 14)
ends = [wall(1.0, v) for v in room.vs[:-1]]      # ceiling, rising to a calm oval over the middle
centre = Vector((0, .55, 0))


def ceiling(t, p):
    """A point of the ceiling: t runs from the wall (0) to the middle (1), p is where it starts on the wall."""
    return Vector((p.x + (centre.x - p.x) * t, p.y + (centre.y - p.y) * t, p.z + (3.66 - p.z) * math.sin(min(t, .5) * math.pi) ** .9))


loops = []                                       # one shaped surface: joints are real grooves, and a light ring lies in a step
for t, up in ((0, 0), (.06, 0), (.12, 0), (.178, 0), (.180, .012), (.1825, .012), (.1845, 0), (.24, 0), (.30, 0), (.355, 0), (.36, -.012), (.375, -.012), (.38, .05), (.43, .05), (.435, -.012),
              (.45, -.012), (.455, 0), (.52, 0), (.75, 0), (.97, 0)):
    loops.append([p if t == 0 else ceiling(t, p) + Z * up for p in ends])
CEILS = [PALE, PALE, PALE, PALE, DARK, PALE, PALE, PALE, PALE, BRONZE, BRONZE, SHADE, LIT, SHADE, BRONZE, BRONZE, CEIL, CEIL, CEIL]
loft(bm, loops, lambda i, k: CEILS[i], cap=False, uv=False)
middle = [v for v in bm.verts if v.co.z > 3.6 and (v.co - ceiling(.97, wall(1.0, .25))).length < 1.2 and any(e.is_boundary for e in v.link_edges)]
bmesh.ops.contextual_create(bm, geom=list({e for v in middle for e in v.link_edges if e.is_boundary}), mat_nr=CEIL)
finish(bm, "Walls", recalc=False, sharp=40)
bm = bmesh.new()
room.emit(bm, pick=PANES, offset=.16, mat=GLASS)
finish(bm, "WindowGlass", recalc=False)

bm = bmesh.new()                                 # ribs carry the ceiling from every pillar to the light ring; a lamp between each two
RIBS = [v_arc(s_) for s_ in EDGE_S] + [v_rear(x) for x in (5.6, 3.65, 1.7, -1.7, -3.65, -5.6)]
turn_ = lambda v: math.atan2(wall(1, v).y - centre.y, wall(1, v).x)     # noqa: E731
for v in RIBS:
    p = wall(1.0, v)
    side = Vector((-(centre - p).y, (centre - p).x, 0)).normalized()
    rows = []
    for t in np.linspace(.004, .352, 14):
        q, w = ceiling(t, p), .050 - .045 * t
        rows.append([q + side * w + Z * .02, q + side * w * .86 - Z * .045, q - side * w * .86 - Z * .045, q - side * w + Z * .02])
    loft(bm, rows, SHADE)
soften(bm, .006)
RIBS.sort(key=turn_)
for a, b in zip(RIBS, RIBS[1:] + RIBS[:1]):
    b = b if b > a or a - b > .5 else b
    pa, pb = wall(1.0, a), wall(1.0, b)
    best = min(np.linspace(0, .998, 500), key=lambda v: (wall(1.0, v) - (pa + pb) / 2).length)
    p = wall(1.0, best)
    q, r_ = ceiling(.27, p), ceiling(.275, p) - ceiling(.265, p)
    n = r_.cross(Vector((-(centre - p).y, (centre - p).x, 0)))
    n = -n.normalized() if n.z > 0 else n.normalized()
    m = Matrix.Translation(q) @ n.to_track_quat("Z", "Y").to_matrix().to_4x4()
    revolve(bm, [(.088, -.01), (.088, .006), (.082, .011), (.068, .011), (.060, .004), (.052, -.001)], [SHADE, SHADE, SHADE, SHADE, SHADE], m, 48, closed=False)
    revolve(bm, [(.060, .001), (.030, .003), (0, .003)], LIT, m, 48, closed=False)
finish(bm, "CeilingFittings")

# frames between the windows run on over the ceiling; lighter ones divide the side and back walls
bm = bmesh.new()
stations_v = [(v_arc(s_), .065, .15) for s_ in EDGE_S] + [(v, .045, .06) for v in (.03, .47)] + [(v_rear(x), .045, .06) for x in (-5.6, -3.65, -1.7, 1.7, 3.65, 5.6)]
for v, w, d in stations_v:
    rows = []
    for u in np.concatenate([np.linspace(.255, .36, 12), np.linspace(.385, .915, 24)]):
        p, n = wall(u, v), room.normal(u, v)
        t = (wall(u + .01, v) - wall(u - .01, v)).normalized()
        o = t.cross(n)
        e = .010 + (d - .010) * ease(.255, .36 if d > .08 else .30, u) ** .7
        rows.append([p + o * w + n * .02, p + o * w * .8 - n * e, p - o * w * .8 - n * e, p - o * w + n * .02])
    loft(bm, rows, SHADE if d < .08 else PALE)
soften(bm, .008)
rows = []                                        # a bronze rail where the blue ends, from one side of the door round to the other
for v in [v_rear(-.88)] + [v for v in ROUND if v > v_rear(-.88) + .001] + [v for v in ROUND if 0 < v < v_rear(.88) - .001] + [v_rear(.88)]:
    p, n = wall(.245, v), room.normal(.245, v)
    t = (wall(.25, v) - wall(.24, v)).normalized()
    rows.append([p + t * a - n * b for a, b in ((-.021, -.006), (-.021, .007), (-.019, .0105), (-.015, .012), (.015, .012), (.019, .0105), (.021, .007), (.021, -.006))])
loft(bm, rows, BRONZE)
finish(bm, "Frames")

# armoured shutters: stowed in the hull below the sill, they rise like lower eyelids in the gap between wall and crown
shutters = []
for i, (a, b) in enumerate(zip(EDGE_S, EDGE_S[1:])):
    off = SKIN + (.112 if i % 2 else .06)        # neighbours overlap
    grid = [[wall(u, v_arc(s_)) + room.normal(u, v_arc(s_)) * off for s_ in np.linspace(a - .04, b + .04, 13)] for u in np.linspace(.312, .612, 6)]
    c = wall(.46, v_arc((a + b) / 2))
    t = (wall(.59, v_arc((a + b) / 2)) - wall(.33, v_arc((a + b) / 2))).normalized()
    n = room.normal(.46, v_arc((a + b) / 2))
    m = bmesh.new()
    loft(m, [[p - c for p in row] + [p - c + n * .045 for p in reversed(row)] for row in grid], SHADE)
    for row in grid[1:-1]:                       # ribs on the inner face
        sweep(m, [p - c - n * .005 for p in row], .022, DARK, 10)
    down, late = c - t * 3.55, abs(i - PANES_N // 2) * 3
    s = finish(m, f"Shutter_{i + 1:02d}", loc=down)
    shutters.append(s)
    clip("Shutters_Close", s, "location", [(1, tuple(down)), (6 + late, tuple(down)), (44 + late, tuple(c)), (60, tuple(c))])

# ================================================================ floor, visitors' deck, step, door and corridor
deck_edge = lambda x: 3.02 - .012 * x * x
CMD = Vector((0, -1.25, .36))                    # the captain's place, two steps up, so the crew ahead never hide the view
outline = [plan(k / 360)[:2] for k in range(360)]
floor = Skin(lambda u, v: Vector((v, u, 0)), list(np.linspace(-FRONT, REAR, 13)), list(np.linspace(-A, A, 15)), 1.0, DECK, closed=False, sign=1)
floor.area("Room", [(y, x) for x, y in outline], DECK)
oval = lambda a, b, cy: [(cy + b * math.sin(t), a * math.cos(t)) for t in np.linspace(0, 2 * math.pi, 160, endpoint=False)]
floor.area("CarpetOut", oval(1.86, 1.86, CMD.y), CARPET)
floor.area("Path", [(CMD.y + math.sqrt(4 - x * x), x) for x in np.linspace(-.55, .55, 24)] + [(deck_edge(0) + .1, .55), (deck_edge(0) + .1, -.55)], CARPET)
floor.solve()
bm = bmesh.new()
floor.emit(bm, pick=["Room", "CarpetOut", "Path"])
back = [(x, y) for x, y in outline if y > deck_edge(x) + .03]
back.sort(key=lambda q: -((math.atan2(q[1] - 3.0, q[0]) + math.pi / 2) % math.tau))
edge = [(x, deck_edge(x)) for x in np.linspace(back[-1][0], back[0][0], 80)]
upper = [Vector((x, y, STEP)) for x, y in edge] + [Vector((x, y, STEP)) for x, y in back]
f = bm.faces.new([bm.verts.new(p) for p in upper])
f.material_index = DECK
base = set(bm.faces)
loft(bm, [[Vector((x, y, 0)), Vector((x, y, STEP - .045))] for x, y in edge], SHADE, closed=False, cap=False)
loft(bm, [[Vector((x, y + o, STEP + z)) for o, z in ((.02, -.05), (-.021, -.046), (-.025, -.042), (-.025, -.002), (-.0235, .0025), (-.020, .005), (-.015, .006), (.046, .006), (.050, .003), (.050, -.02))] for x, y in edge], BRONZE)
loft(bm, [[Vector((x, y - .006, .06)), Vector((x, y - .006, .085))] for x, y in edge], LIT, closed=False, cap=False)
new = [g for g in bm.faces if g not in base]
bmesh.ops.recalc_face_normals(bm, faces=[g for g in new if g.material_index == BRONZE])
bm.normal_update()
for g in new:                                    # the riser and its light face the room
    if g.material_index != BRONZE and g.normal.y > 0:
        g.normal_flip()
finish(bm, "Floor", recalc=False)
bm = bmesh.new()
for r_, z0, z1 in ((1.62, 0, .18), (1.26, .18, .36)):
    revolve(bm, [(r_ - .05, z0), (r_ - .05, z1 - .105), (r_ - .05, z1 - .06), (r_, z1 - .05), (r_, z1 - .012), (r_ - .015, z1), (0, z1)], [SHADE, LIT if z0 == 0 else SHADE, SHADE, BRONZE, BRONZE, DECK], Matrix.Translation((0, CMD.y, 0)), 144, closed=False)
revolve(bm, [(1.978, -.002), (1.980, .0025), (1.984, .0035), (2.016, .0035), (2.020, .0025), (2.022, -.002)], BRONZE, Matrix.Translation((0, CMD.y, 0)), 180, closed=False)      # inlaid ring
finish(bm, "CommandDais")
bm = bmesh.new()                                 # skirting where wall meets floor, on both levels
run, runs, last = [], [], None
level = lambda v: STEP if wall(0, v % 1).y > deck_edge(wall(0, v % 1).x) - .02 else 0     # noqa: E731
for v in np.linspace(v_rear(-.905), v_rear(.905) + 1, 420):
    marks = [(v, level(v))]
    if last is not None and level(last) != level(v):               # where the visitors' deck begins
        lo, hi = last, v
        for _ in range(30):
            lo, hi = ((lo + hi) / 2, hi) if level((lo + hi) / 2) == level(last) else (lo, (lo + hi) / 2)
        marks = [(lo, level(last)), None, (hi, level(v)), (v, level(v))]
    for mark in marks:
        if mark is None:
            runs.append(run)
            run = []
            continue
        p, n = wall(0, mark[0] % 1), -room.normal(.02, mark[0] % 1)
        run.append((p, Vector((n.x, n.y, 0)).normalized(), mark[1]))
    last = v
for run in runs + [run]:
    loft(bm, [[p + n * d + Z * (up + z) for d, z in ((-.03, -.01), (.022, -.01), (.022, .070), (.014, .085), (-.03, .085))] for p, n, up in run], DARK)
soften(bm, .003)
finish(bm, "Skirting")

leaves = []
wall_y = REAR + .10
for s in (1, -1):
    p = pivot(f"Door_01_{'P' if s > 0 else 'S'}", (0, wall_y, STEP))
    b = bmesh.new()
    box(b, (s * .434, .05, DOOR_H / 2), (.858, .09, DOOR_H + .04), PALE)
    soften(b, .006, 3)
    box(b, (s * .005, .05, DOOR_H / 2), (.010, .070, DOOR_H + .03), DARK)      # rubber where the leaves meet
    face_ = Matrix.Translation((s * .43, .005, 0)) @ Matrix((X, Z, -Y)).transposed().to_4x4()          # X right, Y up, Z towards the room
    framed(b, flat_at(face_ @ Matrix.Translation((-.17, 1.06, 0))), .34, .60, r=.05, rim=.022, high=.014, fill=TINT, bend=1)
    for y in (.36, .40, .44):
        box(b, face_ @ Matrix.Translation((0, y + .02, .002)), (.66, .020, .010), BLUE)
    soften(b, .002)
    for y in (.20, .72, 1.92):                   # pressed ribs keep the leaf stiff
        box(b, face_ @ Matrix.Translation((0, y, .001)), (.70, .012, .006), SHADE)
    grip_ = [face_ @ Vector((-s * .345, y, z)) for y, z in ((.80, 0), (.805, .030), (.83, .042), (1.13, .042), (1.155, .030), (1.16, 0))]
    sweep(b, smooth(grip_, 5), .011, BRONZE, 16)
    for y in (.80, 1.16):
        revolve(b, [(.022, -.002), (.022, .004), (.018, .007), (0, .007)], BRONZE, face_ @ Matrix.Translation((-s * .345, y, 0)), 28, closed=False)
    finish(b, p.name + "_Leaf", p)
    solid(f"Collision_{p.name}", (s * .43, .05, DOOR_H / 2), (.86, .12, DOOR_H), p)
    clip("Door_01_Open", p, "location", [(1, (0, wall_y, STEP)), (24, (s * .84, wall_y, STEP))])
bm = bmesh.new()                                 # a finished stretch of corridor behind the door
y0, y1 = REAR + .22, REAR + 3.4
prof = [tuple(q) for q in smooth([(-1.27, 0), (-1.34, .5), (-1.35, 1.2), (-1.33, 1.75), (-1.14, 2.20), (-.72, 2.39), (-.30, 2.42), (.30, 2.42), (.72, 2.39), (1.14, 2.20), (1.33, 1.75), (1.35, 1.2), (1.34, .5), (1.27, 0)], 5)]
rows = [[Vector((x, y, STEP + z)) for x, z in prof] for y in np.linspace(y0, y1, 9)]


def lining(i, k):
    (xa, za), (xb, zb) = prof[k], prof[(k + 1) % len(prof)]
    if za == zb == 0:
        return DECK
    return LIT if abs(xa + xb) < .60 and za > 2 and i % 2 else BLUE if za + zb < 1.02 else PALE


loft(bm, rows, lining, cap=False)
f = bm.faces.new([bm.verts.new(p) for p in rows[-1]])
f.material_index = PALE
for s in (1, -1):                                # skirting, a handrail on brackets, and the next door, like the bridge's own
    box(bm, (s * 1.275, (y0 + y1) / 2 + .03, STEP + .040), (.030, y1 - y0 - .10, .10), DARK, .004)
    sweep(bm, smooth([(s * 1.36, y0 + .30, STEP + .95), (s * 1.275, y0 + .33, STEP + .95), (s * 1.265, y0 + .42, STEP + .95), (s * 1.265, y1 - .42, STEP + .95), (s * 1.275, y1 - .33, STEP + .95), (s * 1.36, y1 - .30, STEP + .95)], 5), .019, WOOD, 20)
    for y in np.linspace(y0 + .9, y1 - .9, 2):
        sweep(bm, smooth([(s * 1.36, y, STEP + .87), (s * 1.30, y, STEP + .87), (s * 1.268, y, STEP + .895), (s * 1.265, y, STEP + .935)], 5), .008, BRONZE, 12)
    box(bm, (s * .425, y1 - .045, STEP + 1.05), (.842, .06, 2.14), PALE, .006)
    box(bm, (s * .885, y1 - .050, STEP + 1.09), (.07, .09, 2.20), BRONZE, .012)
    m = Matrix.Translation((s * .425, y1 - .0752, STEP)) @ Matrix((X, Z, -Y)).transposed().to_4x4()
    framed(bm, flat_at(m @ Matrix.Translation((-.17, 1.06, 0))), .34, .60, r=.05, rim=.022, high=.014, fill=TINT, bend=1)
    for y in (.36, .40, .44):
        box(bm, m @ Matrix.Translation((0, y + .02, .002)), (.66, .020, .010), BLUE, .002)
box(bm, (0, y1 - .036, STEP + 1.05), (.03, .03, 2.13), DARK)
box(bm, (0, y1 - .050, STEP + 2.165), (1.84, .088, .07), BRONZE, .012)
box(bm, (0, y0 + .020, STEP + DOOR_H + .16), (1.68, .04, .30), SHADE)     # collar between the wall and the corridor
for s in (1, -1):
    box(bm, (s * 1.10, y0 + .020, STEP + 1.13), (.52, .04, 2.30), SHADE)
box(bm, (0, REAR + .0975, STEP - .006), (DOOR_W - .02, .235, .020), BRONZE, .003)      # threshold
finish(bm, "Corridor", recalc=False)

# ================================================================ consoles
NOSE = [(-.018 * math.cos(q), .7275 + .0225 * math.sin(q)) for q in np.linspace(-math.pi / 2, math.pi / 2, 11)]
TOP_RAIL = [tuple(p) for p in smooth([(.60, .985), (.622, .999), (.66, 1.004), (.698, .999), (.713, .984), (.713, .970)], 3)]
SEATED_PROFILE = NOSE + [(.30, .765), (.33, .785)] + TOP_RAIL + [(.705, .50), (.702, .47), (.69, .10),
                  (.62, .10), (.60, .60), (.10, .665)]
DESK_MATS = [WOOD] * 10 + [SHADE, DARK, DARK] + [WOOD] * 15 + [DARK, BRONZE, DARK, DARK, SHADE, SHADE, SHADE]


def turned(K, R, face, a, d, z, lift=0.0, squeeze=1.0):
    t = math.radians(face + a)
    return Vector(K).to_3d() + Vector((math.cos(t), math.sin(t), 0)) * (R + d * squeeze) + Z * (z + lift)


def top_at(K, R, face, a0, a1, d0, z0, d1, z1, lift=0.0, squeeze=1.0):
    """Width, height and at(u, v, lift) for the part of a desk top between two angles and two points of its profile, seen from the seat."""
    r = R + (d0 + d1) / 2 * squeeze
    w, h = math.radians(a1 - a0) * r, math.hypot((d1 - d0) * squeeze, z1 - z0)

    def at(u, v, up=0):
        a, k = a1 - (a1 - a0) * u / w, v / h
        t = math.radians(face + a)
        n = Vector((-math.cos(t) * (z1 - z0), -math.sin(t) * (z1 - z0), (d1 - d0) * squeeze)).normalized()
        return turned(K, R, face, a, d0 + (d1 - d0) * k, z0 + (z1 - z0) * k, lift, squeeze) + n * up
    return w, h, at


def spot(at, u, v, lift=0.0):
    """A frame on such a surface: X to the right, Y away from the seat, Z out."""
    p, x, y = at(u, v, lift), at(u + .002, v, lift) - at(u - .002, v, lift), at(u, v + .002, lift) - at(u, v - .002, lift)
    x.normalize()
    n = x.cross(y).normalized()
    return Matrix.Translation(p) @ Matrix((x, n.cross(x), n)).transposed().to_4x4()


def desk(bm, K, R, face, a0, a1, lift=0.0, squeeze=1.0, n=49, sectors=3):
    """Curved console around point K. face: angle of the middle, a0..a1: sweep either side (degrees)."""
    raise_ = lambda z: lift if z > .2 else 0     # noqa: E731
    loft(bm, [[turned(K, R, face, a, d, z + raise_(z), 0, squeeze) for d, z in SEATED_PROFILE] for a in np.linspace(a0, a1, n)], lambda i, k: DESK_MATS[k])
    loft(bm, [[turned(K, R, face, a, d, z, 0, squeeze) for d, z in ((.58, -.01), (.65, -.01), (.65, .12), (.58, .12))] for a in np.linspace(a0 + 2, a1 - 2, n)], DARK)      # plinth, set back from the feet
    soften(bm, .003)
    joint = math.degrees(.0035 / (R + .7 * squeeze))
    for k in range(sectors):                     # the outside is covered with panels, a finger's breadth of shadow between them
        b0, b1 = a0 + (a1 - a0) * k / sectors + joint, a0 + (a1 - a0) * (k + 1) / sectors - joint
        for z0, z1, mat in ((.115, .462 + lift / 2, BLUE), (.515 + lift / 2, .972 + lift, PALE)):
            lean = lambda z: .690 + .025 * (z - lift - .10) / .885 if lift == 0 else .690 + .025 * (z - .10) / (.885 + lift)     # noqa: E731
            loft(bm, [[turned(K, R, face, a, d, z, 0, squeeze) for d, z in ((lean(z0) - .01, z0), (lean(z0) + .012 / squeeze, z0), (lean(z1) + .012 / squeeze, z1), (lean(z1) - .01, z1))] for a in np.linspace(b0, b1, max(5, n // sectors))], mat)
    soften(bm, .003)
    arc_ = math.radians(a1 - a0) * (R + .7 * squeeze)
    if arc_ > 1:                                 # air for the electronics, low in the middle panel, and the fasteners of the covers
        t = math.radians(face)
        d = Vector((math.cos(t), math.sin(t), 0))
        x_ = Vector((-d.y, d.x, 0))
        m = Matrix.Translation(turned(K, R, face, 0, lean(.29) + .0085, .29)) @ Matrix((x_, d.cross(x_), d)).transposed().to_4x4()
        vent(bm, flat_at(m @ Matrix.Translation((-.17, -.065, 0))), .34, .13, 6)
        for k in range(sectors):
            for a in (a0 + (a1 - a0) * k / sectors + 2.2, a0 + (a1 - a0) * (k + 1) / sectors - 2.2):
                t = math.radians(face + a)
                d = Vector((math.cos(t), math.sin(t), 0))
                x_ = Vector((-d.y, d.x, 0))
                for z in (.155, .425 + lift / 2, .555 + lift / 2, .935 + lift):
                    fastener(bm, Matrix.Translation(turned(K, R, face, a, lean(z) + .0121, z)) @ Matrix((x_, d.cross(x_), d)).transposed().to_4x4(), .006)
    tip = math.degrees(.030 / (R + .036))          # a soft rest for the wrists, with round ends
    near = np.array([0, .03, .10, .22, .40, .65, 1]) * tip
    rows = []
    for a in np.concatenate([a0 + 2.5 + near, np.linspace(a0 + 2.5 + tip, a1 - 2.5 - tip, max(9, n * 2 // 3))[1:-1], a1 - 2.5 - near[::-1]]):
        p = turned(K, R, face, a, .036, .7535, lift, squeeze)
        out = (Vector((p.x, p.y, 0)) - Vector((K[0], K[1], 0))).normalized()
        f = max(.06, math.sqrt(1 - (1 - min(1, min(a - a0 - 2.5, a1 - 2.5 - a) / tip)) ** 2))
        rows.append([p + out * (.026 * squeeze * f * math.cos(q)) + Z * (.011 * f * math.sin(q)) for q in np.linspace(0, math.tau, 24, endpoint=False)])
    loft(bm, rows, DARK)


def stick(bm, m):
    """The pilot's right hand: a side stick for turning the ship. Its base is bolted down, a rubber boot covers the joint, and thumb and
    forefinger have their own controls. m: X right, Y away from the pilot, Z up."""
    revolve(bm, [(.050, -.002), (.050, .007), (.046, .010), (.041, .010), (.038, .007)], SHADE, m, 56, closed=False)
    for a in range(4):
        fastener(bm, m @ Matrix.Translation((.0445 * math.cos(math.radians(45 + 90 * a)), .0445 * math.sin(math.radians(45 + 90 * a)), .0098)), .0028)
    boot = []
    for k in range(25):                          # five soft folds
        t = k / 24
        boot.append((.038 - .021 * t + .0032 * math.cos(t * 5 * math.tau), .007 + .036 * t))
    revolve(bm, boot, DARK, m, 48, closed=False)
    m = m @ Matrix.Translation((0, 0, .040)) @ Matrix.Rotation(math.radians(-9), 4, "X")
    revolve(bm, [(.0135, -.006), (.0165, 0), (.0165, .010), (.0140, .013), (.012, .013)], BRONZE, m, 40, closed=False)
    rows = []
    keys = [(0, .0145, .0155, 0), (.012, .0185, .0210, -.001), (.030, .0165, .0200, -.002), (.050, .0175, .0222, -.001), (.070, .0165, .0205, .001), (.088, .0180, .0215, .004), (.102, .0215, .0240, .007), (.116, .0225, .0245, .009), (.125, .0190, .0205, .010), (.129, .0110, .0120, .010)]
    for z, rx, ry, y in smooth(keys, 5):         # a waist for the fingers, a broad head for the thumb
        rows.append([m @ Vector((rx * math.copysign(abs(math.cos(q)) ** .86, math.cos(q)), y + ry * math.copysign(abs(math.sin(q)) ** .9, math.sin(q)), .010 + z)) for q in np.linspace(0, math.tau, 40, endpoint=False)])
    loft(bm, rows, DARK)
    head = m @ Matrix.Translation((0, -.006, .1335)) @ Matrix.Rotation(math.radians(24), 4, "X")
    revolve(bm, [(.0075, -.003), (.0075, .001), (.006, .002)], SHADE, head, 24, closed=False)                        # thumb hat
    rows = [[head @ Vector((.0055 * s_ * math.copysign(abs(math.cos(q)) ** (.55), math.cos(q)), .0055 * s_ * math.copysign(abs(math.sin(q)) ** .55, math.sin(q)), z)) for q in np.linspace(0, math.tau, 32, endpoint=False)] for z, s_ in ((.001, .7), (.004, .75), (.006, 1), (.0085, .95), (.0078, .5))]
    loft(bm, rows, BRONZE)
    for x, mat in ((-.0135, PALE), (.0135, LIT)):
        button(bm, m @ Matrix.Translation((x, .008, .1365)) @ Matrix.Rotation(math.radians(x * 900), 4, "Y"), .0040, mat)
    trig = [m @ Vector((0, y, z)) for y, z in ((.024, .101), (.034, .097), (.037, .088), (.0345, .079), (.037, .073))]
    sweep(bm, smooth(trig, 5), lambda t: .0052 - .0018 * t, SHADE, 14)


def throttle(bm, m):
    """The pilot's left hand: two thrust levers that run in a curved gate, with a scale beside them."""
    prof = [(.062 * math.cos(q), .043 * math.sin(q)) for q in np.linspace(0, math.pi, 25)]
    body = lambda x, k=1.0: [m @ Vector((x, y * k, z * k)) for y, z in prof] + [m @ Vector((x, -.062 * k, -.004)), m @ Vector((x, .062 * k, -.004))]     # noqa: E731
    loft(bm, [body(x) for x in (-.044, .044)], SHADE)
    soften(bm, .003)
    for x in (-.018, .018):
        slot = [m @ Vector((x, .0628 * math.cos(q), .0436 * math.sin(q))) for q in np.linspace(.35, math.pi - .35, 24)]
        loft(bm, [[p - m.to_3x3() @ X * .004, p + m.to_3x3() @ X * .004] for p in slot], DARK, closed=False, cap=False)
        for k, q in enumerate(np.linspace(.5, math.pi - .5, 9)):
            p = m @ Vector((x + (.014 if x > 0 else -.014), .0626 * math.cos(q), .0434 * math.sin(q)))
            n = (m.to_3x3() @ Vector((0, math.cos(q) / .0626, math.sin(q) / .0434))).normalized()
            box(bm, Matrix.Translation(p) @ n.to_track_quat("Z", "X").to_matrix().to_4x4(), (.0012, .010 if k % 4 == 0 else .006, .0008), PALE)
        q = math.radians(68 if x < 0 else 74)
        d = Vector((0, .062 * math.cos(q), .043 * math.sin(q)))
        root_, tip = Vector((x, 0, 0)) + d * .94, Vector((x, 0, 0)) + d + Vector((0, math.cos(q), math.sin(q))) * .048
        rows = [[m @ (root_.lerp(tip, t) + Vector((sx * .0032, sy * .0065, 0))) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for t in (0, .5, 1)]
        loft(bm, rows, BRONZE)
        soften(bm, .001)
        bar = [m @ (tip + Vector((dx, 0, .004))) for dx in np.linspace(-.0165, .0165, 13)]
        sweep(bm, bar, lambda t: .0118 * (1 - abs(2 * t - 1) ** 5 * .35), WOOD, 28)


def dress(bm, K, R, face, spots, lift=0.0, squeeze=1.0):
    """spots: (angle, half its width in degrees, picture on the slope, what lies on the flat part: a picture, "stick" or "throttle")."""
    for a, half, top, flat in spots:
        w, h, at = top_at(K, R, face, a - half, a + half, .352, .8013, .583, .9724, lift, squeeze)
        framed(bm, at, w, h, top)
        w, h, at = top_at(K, R, face, a - half * .86, a + half * .86, .086, .7543, .282, .7641, lift, squeeze)
        if isinstance(flat, int):
            framed(bm, at, w, h, flat)
        else:                                    # a sunk plate carries the hand control
            framed(bm, at, w, h, fill=DARK, r=.02)
            (stick if flat == "stick" else throttle)(HANDS, spot(at, w * .5, h * .46, .0015))
            for x in (.10, .90):
                for y in (.14, .86):
                    fastener(bm, spot(at, w * x, h * y, .0015), .0045)
            for k in range(3):
                button(bm, spot(at, w * (.80 if flat == "throttle" else .20), h * (.32 + .18 * k), .0015), .006, (LIT, PALE, PALE)[k])
    for (a, ha, *_), (b, hb, *_) in zip(spots, spots[1:]):       # between two screens: switches on the slope, turning controls on the flat
        w, h, at = top_at(K, R, face, a + ha, b - hb, .352, .8013, .583, .9724, lift, squeeze)
        for k in range(6):
            button(bm, spot(at, w / 2, h * (.10 + .16 * k), .0002), .0058, (LIT, PALE, PALE, PALE, BRONZE, LIT)[(k + int(a > -20)) % 6])
        w, h, at = top_at(K, R, face, a + ha * .86, b - hb * .86, .086, .7543, .282, .7641, lift, squeeze)
        for k in range(2):
            rocker(bm, spot(at, w * (.34 + .32 * k), h * .24, 0), k == 0)
            knob(bm, spot(at, w / 2, h * (.55 + .30 * k), 0) @ Matrix.Rotation(.9 - 1.5 * k, 4, "Z"), .0135)


STATIONS = {}
def station(name, seat_at, face, screens, lift=0.0, gap=.31, R=.66, sweep_=50):
    f = Vector((math.cos(math.radians(face)), math.sin(math.radians(face)), 0))
    K = Vector((*seat_at, 0)) - f * (R - gap)
    b = bmesh.new()
    desk(b, K[:2], R, face, -sweep_, sweep_, lift)
    dress(b, K[:2], R, face, screens, lift)
    STATIONS[name] = Vector((*seat_at, 0)), face
    return finish(b, "Console_" + name)


HELM, HANDS = Vector((-2.40, -3.35, 0)), bmesh.new()
station("Helm", HELM[:2], -90, [(-33, 14.4, 13, "stick"), (0, 14.4, 9, 15), (33, 14.4, 10, "throttle")])
finish(HANDS, "HelmControls")
station("Operations", (-HELM.x, HELM.y), -90, [(-33, 14.4, 11, 14), (0, 14.4, 3, 15), (33, 14.4, 1, 14)])
SIDE = [(4.75, -2.05, 214), (4.95, .95, 200)]
station("Sciences", SIDE[0][:2], SIDE[0][2], [(-33, 14.4, 8, 14), (0, 14.4, 7, 15), (33, 14.4, 10, 14)])
station("Communications", SIDE[1][:2], SIDE[1][2], [(-33, 14.4, 11, 14), (0, 14.4, 6, 15), (33, 14.4, 2, 14)])
station("Tactical", (-SIDE[0][0], SIDE[0][1]), 180 - SIDE[0][2], [(-33, 14.4, 12, 14), (0, 14.4, 4, 15), (33, 14.4, 16, 14)])
station("Engineering", (-SIDE[1][0], SIDE[1][1]), 180 - SIDE[1][2], [(-33, 14.4, 2, 14), (0, 14.4, 5, 15), (33, 14.4, 1, 14)], lift=.30, gap=.27)
bm = bmesh.new()                                 # command: two small wings, nothing between the seat and the crew
for s in (1, -1):
    face = -90 + s * 62
    desk(bm, (0, CMD.y + .02, CMD.z), .47, face, -17, 17, squeeze=.62, n=17, sectors=1)
    dress(bm, (0, CMD.y + .02, CMD.z), .47, face, [(0, 13.5, 1 if s > 0 else 4, 14)], squeeze=.62)
finish(bm, "Console_Command")
STATIONS["Command"] = CMD, -90

bm = bmesh.new()                                 # plot table behind command, where talks and planning happen standing up
T = Vector((0, 1.65, 0))
mt = Matrix.Translation(T)
revolve(bm, [(.335, 0), (.335, .035), (.325, .046), (.30, .050), (.20, .052), (.155, .075), (.135, .13), (.125, .30), (.13, .55), (.16, .62), (.25, .675), (.42, .712), (.54, .735), (.560, .738), (.572, .747), (.577, .760), (.572, .773), (.560, .782), (.540, .785), (.500, .787), (.497, .790), (.488, .790), (.485, .786), (.484, .777), (.0, .777)],
        [DARK] * 4 + [SHADE] * 7 + [PALE, WOOD, WOOD, WOOD, WOOD, WOOD, WOOD, WOOD, SHADE, SHADE, SHADE, SHADE, DARK], mt, 144, closed=False)
for a in range(8):
    fastener(bm, mt @ Matrix.Translation((.27 * math.cos(math.tau * a / 8), .27 * math.sin(math.tau * a / 8), .063 - .013)), .010)
uvl = bm.loops.layers.uv.verify()
ringv = [bm.verts.new(T + Vector((.484 * math.cos(a), .484 * math.sin(a), .7785))) for a in np.linspace(0, 2 * math.pi, 144, endpoint=False)]
f = bm.faces.new(ringv)
f.material_index = DISPLAY
for loop in f.loops:
    d = (loop.vert.co - T) / .484
    loop[uvl].uv = picture_uv(0, .5 - d.x * .47, .5 - d.y * .47)      # bow up for whoever stands on the visitors' side
finish(bm, "PlotTable")


# ================================================================ seats
def seat(bm, M):
    """Shell seat with headrest, straps and arms. Cushion top is .46 m above the floor."""
    side = [(-.30, .36, .43), (-.29, .455, .44), (-.10, .455, .46), (.10, .44, .47), (.17, .50, .47), (.215, .75, .46), (.255, .97, .41), (.285, 1.15, .33), (.306, 1.27, .30), (.318, 1.345, .30), (.330, 1.42, .30)]
    path = np.array(smooth(side, 40))
    length = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(path[:, :2], axis=0).T))])
    L, pitch = length[-1], .088                    # rows of the skin: close together at the round ends and in every stitched channel
    chan = [.215 + pitch * k for k in range(int((L - .54) / pitch) + 1)]
    run = sorted({0, .002, .006, .012, .020, .030, .05, *(c + d for c in chan for d in (-.022, -.008, 0, .008, .022, .044)), *np.arange(.05, .15, .0055), *np.arange(.15, .21, .013), *np.arange(.45, .63, .012), *(L - d for d in (.30, .285, .27, .22, .18, .15, .13, .120, .112, .104, .096, .088, .080, .072, .064, .056, .048, .041, .034, .028, .022, .017, .0125, .0085, .0055, .003, .0014, 0))})
    run = np.array([a for a, b in zip(run, run[1:] + [9]) if b - a > .0013])
    crown = lambda d, r=.125: max(.14, (1 - (1 - min(1, d / r)) ** 2.5) ** .4)      # round at the head, and a little at the knees     # noqa: E731
    fine = [(*(np.interp(r, length, path[:, k]) for k in (0, 1)), np.interp(r, length, path[:, 2]) * crown(L - r) * (1 - .10 * (1 - min(1, r / .07)) ** 2)) for r in run]
    half_ = [.15, .30, .45, .57, .62, .66, .685, .70, .715, .74, .765, .79, .805, .82, .84, .86, .88, .90, .92, .94, .955, .97, .98, .99, 1]
    cross = [-x for x in reversed(half_)] + [0] + half_
    pan, shell, pipe = [], [], {1: [], -1: []}
    for i, (yy, zz, ww) in enumerate(fine):
        a, b = fine[max(i - 1, 0)], fine[min(i + 1, len(fine) - 1)]
        t = Vector((0, b[0] - a[0], b[1] - a[1])).normalized()
        nn = Vector((0, t.z, -t.y))              # away from the sitter
        d_ = min(run[i], run[-1] - run[i])
        end = max(.12, math.sqrt(1 - (1 - min(1, d_ / .030)) ** 2))
        pillow = abs(math.sin(math.pi * (run[i] - .215) / pitch)) ** .55 if chan[0] - .001 < run[i] < chan[-1] + .001 else 1      # stitched channels across the middle
        head = max(0, 1 - abs(run[i] - run[-1] + .285) / .014)
        row = []
        for px in cross:
            x = abs(px)
            bolster = ease(.66, .84, x) * (1 - ease(.84, 1.04, x) * 1.5) * (.25 + .75 * ease(.02, .20, L - run[i]))
            q = .010 * (1 - x) - .030 * bolster + .011 * (1 - pillow) * (1 - ease(.58, .68, x)) + .008 * max(0, 1 - abs(x - .70) / .05) + .009 * head * (1 - ease(.60, .70, x))
            row.append(M @ (Vector((px * ww / 2 * (.94 + .06 * end), yy, zz)) + nn * (.035 + (q - .035) * end)))
        row += [M @ (Vector((px * ww / 2 * (.94 + .06 * end), yy, zz)) + nn * (.035 + (.025 - .046 * (1 - ease(.13, .20, run[i]))) * end)) for px in (1, 0, -1)]      # it hangs free over the front edge
        pan.append(row)
        for s in (1, -1):
            pipe[s].append(M @ (Vector((s * .70 * ww / 2, yy, zz)) + nn * (.035 - .0285 * end)))
        w, up_ = ww + .05 * crown(L - run[i]), t * (.022 * (1 - min(1, (L - run[i]) / .115)))
        yy, zz = yy + up_.y, zz + up_.z
        shell.append([(px, q, nn, yy, zz, w) for px, q in ((-1.0, .010), (-1.0, -.020), (-.985, -.026), (-.965, -.020), (-.96, .004), (0, .004), (.96, .004), (.965, -.020), (.985, -.026), (1, -.020), (1, .010), (.98, .030),
                      (.92, .046), (.80, .056), (.40, .064), (0, .066), (-.40, .064), (-.80, .056), (-.92, .046), (-.98, .030))])

    def lip(row, t, out, thin):                    # the shell's front and top edge closes in a round lip
        rows_ = []
        for px, q, nn, yy, zz, w in row:
            px_, q_ = (math.copysign(.982, px), min(q, .030)) if abs(px) > .95 else (px, .034)
            rows_.append(M @ (Vector(((px_ + (px - px_) * thin) * w / 2, yy, zz)) + nn * (.065 + q_ + (q - q_) * thin) + t * out))
        return rows_

    t1 = Vector((0, fine[-1][0] - fine[-2][0], fine[-1][1] - fine[-2][1])).normalized()
    bulge = [(.012, .10), (.011, .42), (.008, .72), (.004, .92)]
    first = next(i for i, r in enumerate(run) if r > .175)
    shell = shell[first:]
    t0 = Vector((0, fine[first][0] - fine[first + 1][0], fine[first][1] - fine[first + 1][1])).normalized()
    shell = [lip(shell[0], t0, *b_) for b_ in bulge] + [lip(r, t0, 0, 1) for r in shell] + [lip(shell[-1], t1, out * .2, thin) for out, thin in reversed(bulge)]
    loft(bm, pan, CLOTH)
    loft(bm, shell, PALE)
    sweep(bm, pipe[1][5:] + pipe[-1][:4:-1], .0042, PALE, 10)
    # back: a cover plate, a handle for whoever walks past, fasteners
    i = min(range(len(fine)), key=lambda k: abs(fine[k][1] - 1.02))
    d = Vector((0, fine[i + 1][0] - fine[i - 1][0], fine[i + 1][1] - fine[i - 1][1])).normalized()
    back = M @ Matrix.Translation(Vector((0, fine[i][0], fine[i][1])) + Vector((0, d.z, -d.y)) * .131) @ Matrix((-X, d, Vector((0, d.z, -d.y)))).transposed().to_4x4()
    plate(bm, flat_at(back @ Matrix.Translation((-.11, -.27, 0))), .22, .30, SHADE, pull=False)
    sweep(bm, smooth([back @ Vector((x, .20 + y, z)) for x, y, z in ((-.075, 0, -.004), (-.073, .002, .022), (-.05, .006, .036), (.05, .006, .036), (.073, .002, .022), (.075, 0, -.004))], 6), .0085, BRONZE, 16)
    # foot, column and pan
    revolve(bm, [(.250, 0), (.250, .012), (.243, .020), (.225, .024), (.120, .032), (.095, .045), (.085, .07), (.0, .07)], DARK, M @ Matrix.Translation((0, .02, 0)), 72, closed=False)
    for a in range(6):
        fastener(bm, M @ Matrix.Translation((.20 * math.cos(math.tau * a / 6), .02 + .20 * math.sin(math.tau * a / 6), .0265)), .009)
    revolve(bm, [(.060, .06), (.060, .20), (.066, .205), (.074, .21), (.074, .30), (.082, .315), (.15, .335), (.16, .345), (.16, .372), (0, .372)], [BRONZE, BRONZE, SHADE, SHADE, SHADE, SHADE, DARK, DARK, DARK], M @ Matrix.Translation((0, .02, 0)), 56, closed=False)
    for s in (1, -1):                            # arms: a bent metal bracket under a shaped wooden rest
        sweep(bm, smooth([M @ Vector(p) for p in ((s * .235, .215, .445), (s * .285, .205, .455), (s * .312, .185, .50), (s * .316, .165, .58), (s * .316, .120, .632), (s * .316, .04, .640))], 7), .0135, SHADE, 16)
        rows = []
        for y in np.concatenate([.200 - .035 * np.array([0, .03, .10, .22, .40, .65]), np.linspace(.165, -.100, 9), -.135 + .035 * np.array([.65, .40, .22, .10, .03, 0])]):
            k = max(.08, (1 - (1 - min(1, min(.200 - y, y + .135) / .035)) ** 2.4) ** .5)
            rows.append([M @ Vector((s * .316 + .029 * k * math.copysign(abs(math.cos(q)) ** .6, math.cos(q)), y, .655 + .0145 * k * math.copysign(abs(math.sin(q)) ** .7, math.sin(q)))) for q in np.linspace(0, math.tau, 28, endpoint=False)])
        loft(bm, rows, WOOD)
        # harness, parked against the shell: webbing from the shoulder, a metal end that meets the buckle
        strap = []
        for k in range(len(fine)):
            if 1.17 > fine[k][1] > .62 and fine[k][0] > .15 and k % 2 == 0:
                a, b = fine[k - 1], fine[k + 1]
                t = Vector((0, b[0] - a[0], b[1] - a[1])).normalized()
                strap.append(M @ (Vector((s * (.075 + .03 * (1.17 - fine[k][1])), fine[k][0], fine[k][1])) - Vector((0, t.z, -t.y)) * (.004 if 1.13 > fine[k][1] else -.016)))
        rows = [[p + M.to_3x3() @ Vector((dx, dy, 0)) for dx, dy in ((-.019, 0), (.019, 0), (.019, .003), (-.019, .003))] for p in strap]
        loft(bm, rows, DARK)
        box(bm, Matrix.Translation(strap[1] + M.to_3x3() @ Vector((0, -.003, 0))) @ M.to_3x3().to_4x4() @ Matrix.Rotation(-.2, 4, "X"), (.050, .010, .036), BRONZE, .003)
        box(bm, Matrix.Translation(strap[1] + M.to_3x3() @ Vector((0, -.008, -.026))) @ M.to_3x3().to_4x4() @ Matrix.Rotation(-.2, 4, "X"), (.024, .004, .034), SHADE, .0015)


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
    clip(f"Seat_{n:02d}_Turn", hold, "rotation_euler", [(1, (0, 0, a0)), (30, (0, 0, a0 + turn))])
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
    line_ = lambda x, z: Vector((x, deck_edge(x) + .12, STEP + z))     # noqa: E731
    top = [line_(xs[0], .52), line_(xs[0], .80), line_(xs[0], .93), line_(xs[0] + s * .02, .975), line_(xs[0] + s * .07, 1.0)] + [line_(x, 1.0) for x in xs[1:-1]]
    top += [line_(xs[-1] - s * .07, 1.0), line_(xs[-1] - s * .02, .975), line_(xs[-1], .93), line_(xs[-1], .80), line_(xs[-1], .52)]
    sweep(bm, smooth(top, 4), .024, WOOD, 24)
    sweep(bm, [line_(x, .50) for x in xs], .011, BRONZE, 16)
    for x in np.linspace(s * .78, s * 4.55, 5):
        end = abs(x) < .8 or abs(x) > 4.5
        foot = Matrix.Translation(line_(x, 0))
        revolve(bm, [(.052, 0), (.052, .008), (.048, .012), (.030, .014), (.024, .022), (.020, .040), (.0185, .06), (.0185, .47), (.023, .475), (.023, .525), (.0185, .53)] + ([(.026, .531), (.026, .56), (.0245, .562)] if end else [(.0165, .92), (.0165, .9752)]), BRONZE, foot, 32, closed=False)
        for a in range(4):
            fastener(bm, foot @ Matrix.Translation((.040 * math.cos(math.radians(45 + 90 * a)), .040 * math.sin(math.radians(45 + 90 * a)), .0126)), .0045)
        if not end:                              # a saddle under the rail
            t = (line_(x + .01, 0) - line_(x - .01, 0)).normalized()
            m = Matrix.Translation(line_(x, .972)) @ Matrix((t, Z.cross(t), Z)).transposed().to_4x4()
            loft(bm, [[m @ Vector((dx, .030 * math.cos(q), .030 * math.sin(q) + .028)) for q in np.linspace(math.radians(200), math.radians(340), 12)] + [m @ Vector((dx, .0245 * math.cos(q), .0245 * math.sin(q) + .028)) for q in np.linspace(math.radians(340), math.radians(200), 12)] for dx in (-.045, -.04, .04, .045)], BRONZE)
finish(bm, "VisitorRail")
bm = bmesh.new()
rng = np.random.default_rng(8)
for s in (1, -1):                                # planters follow the back wall
    spots = []
    for x in np.linspace(1.75, 3.55, 40):
        v = v_rear(s * x)
        p, n = wall(.05, v), room.normal(.05, v)
        p.z = 0
        spots.append((p, Vector((n.x, n.y, 0)).normalized()))
    at_ = lambda q, o, z: spots[int(min(q, 38.999))][0].lerp(spots[int(min(q, 38.999)) + 1][0], min(q, 38.999) % 1) - spots[int(min(q, 38.999))][1] * o + Z * (STEP + z)     # noqa: E731
    trough = bmesh.new()
    loft(trough, [[p - n * o + Z * (STEP + z) for o, z in ((.03, .02), (.38, .02), (.385, .06), (.40, .06), (.455, .415), (.47, .415), (.47, .445), (.425, .445), (.415, .34), (.03, .34))] for p, n in spots], lambda i, k: (DARK, DARK, DARK, PALE, WOOD, WOOD, WOOD, WOOD, DARK, DARK)[k])
    for i, o_ in ((0, -1), (-1, 1)):             # closed ends
        (p, n), t = spots[i], (spots[i][0] - spots[1 if i == 0 else -2][0]).normalized()
        for prof_, thick, mat in (([(.03, .02), (.374, .02), (.379, .058), (.03, .058)], .004, DARK), ([(.03, .062), (.400, .062), (.4546, .413), (.03, .413)], .014, PALE), ([(.03, .415), (.47, .415), (.47, .445), (.03, .445)], .022, WOOD)):
            loft(trough, [[p + t * d - n * o + Z * (STEP + z) for o, z in prof_] for d in (.0008, thick)], mat)
    soften(trough, .004, 3)
    me = bpy.data.meshes.new("trough")
    trough.to_mesh(me)
    trough.free()
    bm.from_mesh(me)
    bpy.data.meshes.remove(me)
    bed = [[bm.verts.new(at_(q, o, .372 + .030 * math.sin(math.pi * (o - .02) / .41) + rng.normal(0, .0026))) for o in np.linspace(.03, .425, 26)] for q in np.linspace(0, 38.99, 110)]
    for a, b in zip(bed, bed[1:]):
        for k in range(25):
            bm.faces.new((a[k], a[k + 1], b[k + 1], b[k]) if s > 0 else (a[k], b[k], b[k + 1], a[k + 1])).material_index = SOIL
    for j, q in enumerate(np.linspace(2.5, 36.5, 7)):              # seven plants of two kinds, each grown from its own heart
        heart, broad = at_(q + rng.uniform(-.8, .8), rng.uniform(.18, .27), .385), j % 3 == 1
        for k in range(20 if broad else 30):
            a = k * 2.399963 + rng.uniform(-.25, .25)
            age = (k + 1) / (20 if broad else 30)                  # the outer leaves are older, longer and hang lower
            out = Vector((math.cos(a), math.sin(a), 0))
            out = (out - spots[int(q)][1] * .55 * max(0, out.dot(spots[int(q)][1]) + .3)).normalized()
            reach_, tall = (.10 + .17 * age, .40 - .14 * age) if broad else (.05 + .23 * age, .60 - .24 * age)
            reach_, tall = reach_ * rng.uniform(.85, 1.15), tall * rng.uniform(.85, 1.15)
            wide = (.036 if broad else .0165) * rng.uniform(.85, 1.15)
            side_, rows = Vector((-out.y, out.x, 0)), []
            for t in 1 - (1 - np.linspace(0, 1, 24 if broad else 18)) ** 1.25:
                c = heart + out * (.010 + reach_ * t ** 1.6) + Z * (tall * (math.sin(t * 1.9) / math.sin(1.571)) * (1 - .25 * age * t ** 3))
                shape = (max(0, (t - .42) / .58) ** .55 * max(0, 1 - ((t - .42) / .58) ** 3.2) ** .8 * 1.3 + .07 if t > .42 else .07) if broad else (.55 + .45 * math.sin(min(t * 1.6, 1.57))) * (1 - t ** 5) + .02
                w = wide * shape
                twist = side_ * math.cos(.5 * t * (1 if k % 2 else -1)) + Z * math.sin(.5 * t * (1 if k % 2 else -1)) * .5
                rows.append([c + twist * w * u_ + Z * (.32 * w * abs(u_)) for u_ in (-1, 0, 1)])
            loft(bm, rows, LEAF, closed=False, cap=False)
finish(bm, "Planters", recalc=False, sharp=62)
bm = bmesh.new()
for s in (1, -1):                                # benches for visitors
    spots = []
    for x in np.linspace(3.95, 5.55, 49):
        v = v_rear(s * x)
        p, n = wall(.05, v), room.normal(.05, v)
        p.z = 0
        spots.append((p, Vector((n.x, n.y, 0)).normalized()))
    for a, b in ((0, 16), (16, 32), (32, 48)):   # three places, each with its own seat and back cushion
        for prof_ in ([(.10, .355), (.44, .355), (.465, .37), (.478, .395), (.476, .425), (.462, .447), (.43, .455), (.28, .448), (.14, .440), (.10, .435)],
                      [(.035, .46), (.105, .455), (.122, .47), (.125, .50), (.105, .70), (.085, .80), (.07, .825), (.045, .83), (.03, .82)]):
            c = Vector((sum(o for o, _ in prof_) / len(prof_), sum(z for _, z in prof_) / len(prof_)))
            rows = []
            for i in range(a, b + 1):
                e = min(i - a, b - i)
                k = (.93, .985, 1)[min(e, 2)]
                p, n = spots[i]
                along_ = (spots[min(i + 1, 48)][0] - spots[max(i - 1, 0)][0]).normalized() * (.004 if i == a else -.004 if i == b else 0)
                rows.append([p + along_ - n * (c.x + (o - c.x) * k) + Z * (STEP + c.y + (z - c.y) * k) for o, z in prof_])
            loft(bm, rows, CLOTH)
    loft(bm, [[p - n * o + Z * (STEP + z) for o, z in ((.03, .325), (.44, .325), (.455, .335), (.455, .352), (.03, .352))] for p, n in spots], WOOD)
    for i in (6, 42):
        p = spots[i][0] - spots[i][1] * .25
        revolve(bm, [(.075, 0), (.075, .008), (.068, .012), (.035, .016), (.028, .03), (.026, .28), (.034, .30), (.075, .318), (.075, .326)], BRONZE, Matrix.Translation(p + Z * STEP), 36, closed=False)
finish(bm, "Benches")


def wall_frame(u, v, lift):
    p, n = wall(u, v), -room.normal(u, v)
    up = (Z - n * Z.dot(n)).normalized()
    return Matrix.Translation(p + n * lift) @ Matrix((up.cross(n), up, n)).transposed().to_4x4()


def on_wall(u0, v0, w, h, lift=0.0):
    """at(u, v, lift) in meters for a field w by h centered on the wall at (u0, v0); it bends with the wall."""
    vs, us = np.linspace(v0 - .06, v0 + .06, 241), np.linspace(max(u0 - .3, .005), min(u0 + .3, .95), 121)
    m = wall_frame(u0, v0, 0).inverted()
    a = np.concatenate([[0], np.cumsum([(wall(u0, q) - wall(u0, p)).length for p, q in zip(vs, vs[1:])])])
    b = np.concatenate([[0], np.cumsum([(wall(q, v0) - wall(p, v0)).length for p, q in zip(us, us[1:])])])
    a, b, way_ = a - np.interp(v0, vs, a), b - np.interp(u0, us, b), 1 if (m @ wall(u0, v0 + .01)).x > 0 else -1

    def at(x, y, up=0.0):
        u, v = float(np.interp(y - h / 2, b, us)), float(np.interp((x - w / 2) * way_, a, vs))
        return wall(u, v) - room.normal(u, v) * (lift + up)
    return at


bm = bmesh.new()
for pic, v in ((10, .10), (1, .40)):             # large displays the whole room can read
    at = on_wall(.46, v, 1.81, .86, .045)
    loft(bm, [ring_of(at, 0, 1.81, 0, .86, g, l, .03, m=30) for g, l in ((.012, -.060), (.034, -.060), (.040, -.052), (.040, -.006), (.036, .002), (.028, .004), (.012, .004))], DARK, cap=False)
    framed(bm, at, 1.81, .86, pic, r=.03, rim=.016, high=.012, bend=30)
for s in (1, -1):                                # door panels, both sides: touch screen over a real button that works without it
    m = wall_frame(.42, v_rear(s * 1.24), .03)
    box(bm, m, (.205, .345, .04), PALE)
    soften(bm, .008, 3)
    framed(bm, flat_at(m @ Matrix.Translation((-.080, -.085, .0216))), .160, .230, 14, crop=(.01, .01, .335, .99), rim=.006, high=.005)
    button(bm, m @ Matrix.Translation((0, -.130, .0195)), .017, LIT)
    for x in (-.075, .075):
        fastener(bm, m @ Matrix.Translation((x, -.130, .020)), .005)
for back in (False, True):                       # low on the side walls: air outlets, and covers over what the room runs on
    along = lambda s_: .5 - float(np.interp(s_, AB, VB)) if back else float(np.interp(s_, AB, VB))     # noqa: E731
    for s_ in (1.80, 3.70):
        vent(bm, on_wall(.12, along(s_), .80, .13, .002), .80, .13, 6)
    for s_ in (.80, 2.88, 4.76):
        plate(bm, on_wall(.135, along(s_), .60, .36, .002), .60, .36, BLUE)
for x in PANEL_X:                                # the wall panels hang on fasteners beside each joint
    for d in (-.05, .05):
        for u in (.285, .575, .625, .775, .825, .885):
            m = wall_frame(u, v_rear(x + d), .0014)
            if not any((m.translation - wall_frame(.46, v, .05).translation).length < 1.02 for v in (.10, .40)):
                fastener(bm, m, .0085)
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
solid_room.close(root, also=[(0, REAR + 1.6, STEP + 1.5)])
lamps, LAMP = room_lamps.Lamps(root), "Cabin light"
band, ring = sorted(room_lamps.glowing("Walls", LAMP)[:2], key=lambda p: p.middle[2])      # strengths: fitted to the light in the pictures
lamps.add("Ceiling", room_lamps.round_(ring, 8, centre), 410, alert="dim", lift=.09)
lamps.add("Cove", room_lamps.round_(band, 8, centre), 156, alert="red")
lamps.add("Spot", [p for p in room_lamps.glowing("CeilingFittings", LAMP) if p.area > .005], 37, shape="disc", alert="dim")
lamps.add("Dais", room_lamps.round_(room_lamps.glowing("CommandDais", LAMP)[0], 4, CMD), 3)
lamps.add("Step", room_lamps.row(room_lamps.glowing("Floor", LAMP)[0], 2), 6)
lamps.add("Corridor", room_lamps.joined(room_lamps.glowing("Corridor", LAMP)[:4]), 25)
lamps.report()

# ================================================================ checks
bpy.context.view_layer.update()
export(root, os.path.join(HERE, "common_resolve_bridge.glb"))
for ob, _ in lamps.made:                          # the pictures have lamps of their own, which shine on people and through windows too
    ob.hide_render = True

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
scene.render.engine, scene.cycles.device = "CYCLES", "GPU"           # traced, so that relief, metal and glass show as a good game would show them
prefs = bpy.context.preferences.addons["cycles"].preferences
prefs.compute_device_type = "OPTIX"
prefs.get_devices()
for d in prefs.devices:
    d.use = d.type == "OPTIX"
scene.cycles.samples, scene.cycles.use_denoising, scene.cycles.denoiser = 24 if DRAFT else 128, True, "OPENIMAGEDENOISE"
scene.cycles.max_bounces, scene.render.use_persistent_data = 6, True
scene.cycles.transparent_max_bounces = 32               # light passes every layer of hair
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "common_resolve_bridge.blend"))


crew = {}
if "norender" not in ARGS or "crew" in ARGS:
    for key in ("Command", "Sciences", "Helm"):  # the captain, at one place in each picture
        p, face = STATIONS[key]
        crew[key] = officer("plum", p, face + 90, "Seated", 4)
    dg = bpy.context.evaluated_depsgraph_get()
    for label, (holder, rig, objs) in crew.items():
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
for x, y, z, e, w in ((0, .6, 3.45, 200, 2.6), (4.4, -.4, 3.1, 90, 1.4), (-4.4, -.4, 3.1, 90, 1.4), (3.3, 3.8, 3.1, 80, 1.2), (-3.3, 3.8, 3.1, 80, 1.2), (0, -3.6, 3.3, 70, 1.6), (0, REAR + 1.6, 2.4, 25, .6)):
    lamp = light("AREA", (x, y, z), e, (1, .88, .74), target=(x, y + .001, 0), size=w)
    lamp.visible_camera = lamp.visible_glossy = False                # no squares mirrored in the windows
scene.view_settings.exposure = .35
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


def only(who):
    for label, (_, _, objs) in crew.items():
        for o in objs:
            if o.type == "MESH" and not o.name.startswith("Icosphere"):
                o.hide_render = label != who


only("Command")
pose("Door_01_Open")
shot("12_bridge_wide", (1.9, 4.9, 2.45), (-.25, -2.6, 1.25), 17)
shot("12_bridge_wide_front", (-3.0, -3.7, 1.75), (1.2, 2.8, .95), 17)
pose("Door_01_Open", 0)
only("Sciences")
shot("13_bridge_station", (4.45, -3.62, 1.62), (4.62, -2.15, .92), 24)
p, face = STATIONS["Helm"]
only("Helm")
shot("13_bridge_helm", (p.x + 1.55, p.y - .35, 1.42), (p.x + .0, p.y - .30, .84), 30)
only(None)
shot("14_bridge_view", (0, CMD.y - .08, CMD.z + 1.274), (0, -6.4, CMD.z + 1.20), 18)
shot("14_bridge_view_visitor", (.55, deck_edge(.55) + .30, STEP + 1.66), (.3, -6, 1.30), 26)
shot("14_bridge_view_helm", (p.x, p.y - .03, 1.25), (p.x + .5, -6.4, 1.32), 20)
print("DONE")
