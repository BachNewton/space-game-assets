"""Builds the medical bay of the Common Resolve as a walkable room, true to scale.

Run through the queue:  python ..\\tools\\run_blender.py build_medical_bay.py [draft] [views=64,65] [norender]

Six ward beds and one in the closed care room serve 310 people, with a wide low bed for visitors of other shapes, a treatment
bed under a travelling scanner, and a chair for a friend beside every ward bed.
The counselor's room, with its own door on the cross street, is part of this model: build_counsel.py, nodes Counsel_*.
Origin on the floor in the middle of the room, forward along -Y, metres. Ship position: see SHIP_AT below.
What the surfaces are made of comes from tools/materials.py, and what the screens show from medical_pictures.py.
Writes common_resolve_medical_bay.blend, common_resolve_medical_bay.glb and renders 64 and 65.
"""
import math
import os
import random
import subprocess
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.geometry import delaunay_2d_cdt

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.environ.get("ROOMS_OUT", HERE)
sys.path.insert(0, HERE)
OFFICERS = os.path.join(HERE, "crew")
sys.path.insert(0, os.path.join(HERE, "..", "tools"))
import build_counsel as counsel                  # the counselor's room beside the bay is part of this model. It is built first, in a scene of its own
for name_ in [n_ for n_, m_ in sys.modules.items() if m_ is not counsel and n_ != "__main__" and os.path.dirname(os.path.abspath(getattr(m_, "__file__", None) or "-")) in (HERE, os.path.abspath(os.path.join(HERE, "..", "tools")))]:
    del sys.modules[name_]                       # the tools start afresh, without the materials of that scene
import clay_bed
import lamp_priority
import materials
import duty_kit
import glass
import room_lamps
import solid_room
from medical_pictures import DAYLIGHT, DRAWN, RECTS, SHEET
from medical_pictures import SHAPE as PICTURE  # noqa: E402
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
        material("Window glass", (.02, .04, .06), .1, .06, alpha=.22), material("Cabin light", (1.0, .86, .70), glow=2.2),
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
    seg = max(seg, 16)
    path = [Vector(p) for p in path]
    loops, up = [], None
    for i, p in enumerate(path):
        t = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized()
        up = (up - t * up.dot(t)).normalized() if up else t.orthogonal().normalized()
        w = t.cross(up)
        q = r(i / (len(path) - 1)) if callable(r) else r
        loops.append([p + up * (q * math.cos(2 * math.pi * k / seg)) + w * (q * math.sin(2 * math.pi * k / seg)) for k in range(seg)])
    loft(bm, loops, mat, cap=cap)


def revolve(bm, profile, mats, m=Matrix(), seg=64, closed=True, arc=(0, 2 * math.pi), exact=False):
    """profile: (radius, height along Z of m). UVs run round the part in meters, except on deck covering. exact: with just as many sides as seg says."""
    seg = seg if exact else max(seg, 28)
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
            stop = np.minimum(*(np.linalg.norm(co - e, axis=1) for e in (path[0], path[-1]))) < width * .6      # a groove closes at its ends
            for a, b in zip(path, path[1:]):
                ab = b - a
                t = np.clip(((co - a) @ ab) / max(ab @ ab, 1e-12), 0, 1)
                d = np.linalg.norm(co - a - t[:, None] * ab, axis=1)
                sink[(d < width * .36) & ~stop] = depth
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

    def trim(self, bm, name, mat, w=.05, h=.03, seg=12, out=0):
        """A rounded frame around an outline. out: how far its middle lies outside it, so that the frame of a door leaves the whole width free."""
        for n, outline, _ in self.areas:
            if n == name:
                pts = [(self.fn(*p), self.normal(*p)) for p in outline]
                middle = sum((p for p, _ in pts), Vector()) / len(pts)
                loops = []
                for i, (p, nn) in enumerate(pts):
                    t = (pts[(i + 1) % len(pts)][0] - pts[i - 1][0]).normalized()
                    o = t.cross(nn)
                    side = out if o.dot(p - middle) > 0 else -out
                    loops.append([p + o * (side + w * math.cos(2 * math.pi * k / seg)) + nn * (h * math.sin(2 * math.pi * k / seg)) for k in range(seg)])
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
    show = np.array([bool(m) and m.name.startswith(("Display", "Daylight")) for m in me.materials] or [False])[each(mi)]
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
    lamp_priority.rank(path)
    for name in CLIPS:
        for ob, prop, keys in CLIPS[name]:
            for tr in ob.animation_data.nla_tracks:
                tr.mute = True
    print("EXPORTED", os.path.basename(path), "triangles, each mesh once:", triangles(top),
          "in scene:", sum(len(p.vertices) - 2 for o in top.children_recursive if o.type == "MESH" and not o.name.startswith(("Collision", "Trigger")) for p in o.data.polygons),
          "clips:", sorted(CLIPS))


# ================================================================ screens
DISPLAY = LABEL = None


def displays(glow=1.5):
    """Dark glass over the pictures of medical_pictures.py: one material for the panes that a game draws on, and one for lit labels and keys that stay as they are."""
    global DISPLAY, LABEL, SHEET_IMAGE
    sheet, source = os.path.join(HERE, "medical_pictures.jpg"), os.path.join(HERE, "medical_pictures.py")
    if not os.path.exists(sheet) or os.path.getmtime(sheet) < max(os.path.getmtime(q) for q in (source, *DRAWN)):
        subprocess.run(["python", source], check=True)
    SHEET_IMAGE = bpy.data.images.load(sheet)
    DISPLAY, LABEL = (extra(n, (.006, .008, .012), 0, .16, glow=glow) for n in ("Displays", "Lit labels"))
    show(DISPLAY)
    show(LABEL)


def show(k):
    """Light from the sheet of pictures instead of one color."""
    nt = MATS[k].node_tree
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = SHEET_IMAGE
    nt.links.new(tex.outputs["Color"], nt.nodes["Principled BSDF"].inputs["Emission Color"])


def picture_uv(k, u, v):
    x, y, w, h = RECTS[k] if isinstance(k, str) else k
    return (x + 3 + (w - 6) * u) / SHEET[0], 1 - (y + h - 3 - (h - 6) * v) / SHEET[1]


def ring_of(at, u0, u1, v0, v1, grow, lift, r, n=None, m=10):
    """A rounded rectangle on a surface at(u, v, lift), all in meters, grown outward by `grow`."""
    pts, n = [], n or max(3, min(10, round(2 + r * 130)))
    for cu, cv, a0 in ((u1 - r, v1 - r, 0), (u0 + r, v1 - r, 90), (u0 + r, v0 + r, 180), (u1 - r, v0 + r, 270)):
        pts += [(cu + (r + grow) * math.cos(math.radians(a0 + 90 * k / n)), cv + (r + grow) * math.sin(math.radians(a0 + 90 * k / n))) for k in range(n + 1)]
    out = []
    for a, b in zip(pts, pts[1:] + pts[:1]):     # long sides follow the bend of the surface
        k = m if math.hypot(b[0] - a[0], b[1] - a[1]) > 3 * r else 1
        out += [(a[0] + (b[0] - a[0]) * j / k, a[1] + (b[1] - a[1]) * j / k) for j in range(k)]
    return [at(u, v, lift) for u, v in out]


def framed(bm, at, w, h, k=None, r=.008, rim=.009, high=.007, mat=None, bend=11, crop=None, fill=None, pane=True):
    """A screen set in its frame: a rounded metal rim stands around glass that lies a little lower. at(u, v, lift) gives points, u 0 to w to
    the viewer's right, v 0 to h upward. crop shows part of picture k, or else a narrow screen loses the empty ends, so that circles stay round;
    pane=False: lit keys that no game draws on. Without k it is a plate of material `fill`."""
    if k is not None and crop is None:
        lost = max(0, 1 - w / h / PICTURE[k]) / 2
        crop = (lost, 0, 1 - lost, 1)
    rows = [ring_of(at, 0, w, 0, h, g, l, r, m=bend) for g, l in ((-.0005, .0005), (.001, high - .0005), (rim - .0015, high), (rim, high - .002), (rim + .0005, -.006))]
    loft(bm, rows, SHADE if mat is None else mat, cap=False)
    lay = bm.loops.layers.uv.verify()
    us, vs = np.linspace(0, w, bend + 1), np.linspace(0, h, 3 if bend < 20 else 9)
    grid = [[bm.verts.new(at(u, v, .0015)) for v in vs] for u in us]
    for i in range(len(us) - 1):
        for j in range(len(vs) - 1):
            f = bm.faces.new((grid[i][j], grid[i + 1][j], grid[i + 1][j + 1], grid[i][j + 1]))
            f.material_index = fill if k is None else DISPLAY if pane else LABEL
            for l, (a, b) in zip(f.loops, ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))):
                if k is not None:
                    l[lay].uv = picture_uv(k, crop[0] + (crop[2] - crop[0]) * us[a] / w, crop[1] + (crop[3] - crop[1]) * vs[b] / h)


def fastener(bm, m, r=.008):
    """A quarter-turn fastener: collar, sunk head and slot. m: Z out of the surface."""
    revolve(bm, [(r * 1.35, -.001), (r * 1.28, .0014), (r * 1.0, .0015), (0, .0006)], SHADE, m, 28, closed=False)
    box(bm, m @ Matrix.Rotation(.6, 4, "Z") @ Matrix.Translation((0, 0, .0017)), (r * 1.3, r * .22, .0008), DARK)


def button(bm, m, r=.0075, cap=None):
    """A push button in a metal collar."""
    cap = PALE if cap is None else cap
    revolve(bm, [(r * 1.4, -.001), (r * 1.4, .002), (r * 1.25, .003), (r * 1.08, .003), (r * 1.05, .001)], SHADE, m, 16 if r < .01 else 28, closed=False)
    revolve(bm, [(r, .0), (r, .0045), (r * .86, .0058), (0, .0062)], cap, m, 16 if r < .01 else 28, closed=False)


def knob(bm, m, r=.014, high=.016):
    """A turning control with a fluted grip and a pointer."""
    revolve(bm, [(r * 1.35, -.001), (r * 1.35, .0015), (r * 1.2, .0025), (r * .9, .0025)], SHADE, m, 32, closed=False)
    n = 32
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
    framed(bm, at, w, h, r=.012, rim=.012, high=.010, fill=DARK, bend=4)
    c, s, half = math.cos(.7), math.sin(.7), h / slats * .36
    for k in range(slats):
        y = h * (k + .5) / slats
        loft(bm, [[at(x, y + c * a - s * b, .006 + -s * a - c * b) for a, b in ((-half, -.0011), (half - .0008, -.0011), (half, 0), (half - .0008, .0011), (-half, .0011))] for x in np.linspace(.001, w - .001, 5)], SHADE)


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


# ================================================================ parts that this room uses again and again
def facing(p, n, up=Z):
    """A frame at p: Z out along n, Y up, X to the viewer's right."""
    n = Vector(n).normalized()
    y = (Vector(up) - n * n.dot(Vector(up))).normalized()
    return Matrix.Translation(p) @ Matrix((y.cross(n), y, n)).transposed().to_4x4()


T3 = lambda x=0, y=0, z=0: Matrix.Translation((x, y, z))     # noqa: E731
sub = lambda at, x, y, up=0.0: (lambda u, v, lift: at(x + u, y + v, up + lift))     # noqa: E731


def middle(bm, m, w, h, k=None, **kw):
    """framed() with its middle on the frame m."""
    framed(bm, flat_at(m @ T3(-w / 2, -h / 2)), w, h, k, **{"bend": 1, **kw})


def squircle(n, e):
    """A rounded rectangle from -1 to 1 whose n points lie evenly."""
    pts = [(math.copysign(abs(math.cos(t)) ** (2 / e), math.cos(t)), math.copysign(abs(math.sin(t)) ** (2 / e), math.sin(t))) for t in np.linspace(0, math.tau, 720, endpoint=False)]
    return even(pts, n)


def field(bm, at, outline, mat, lift=0.0, holes=(), step=.15, pic=None):
    """Fills an outline on a surface with even triangles that follow its bend. pic: a picture and the box (u0, v0, u1, v1) it is stretched over."""
    coords, edges = [], []
    for chain in (outline, *holes):
        k = len(coords)
        coords += [tuple(p) for p in chain]
        edges += [(k + i, k + (i + 1) % len(chain)) for i in range(len(chain))]
    P = np.array(outline)
    (x0, y0), (x1, y1) = P.min(0), P.max(0)
    grid = np.array([(x, y) for x in np.arange(x0 + step / 2, x1, step) for y in np.arange(y0 + step / 2, y1, step)]).reshape(-1, 2)
    if len(grid):
        rim = np.array(coords)
        ok = inside(P, grid) & (np.min(np.hypot(*(grid[:, None] - rim[None]).transpose(2, 0, 1)), axis=1) > step * .35)
        for h in holes:
            ok &= ~inside(np.array(h), grid)
        coords += [tuple(p) for p in grid[ok]]
    res = delaunay_2d_cdt([Vector(c) for c in coords], edges, [], 0, 1e-7, False)
    pts = [tuple(p) for p in res[0]]
    c = np.array([np.mean([pts[i] for i in f], 0) for f in res[2]])
    keep = inside(P, c)
    for h in holes:
        keep &= ~inside(np.array(h), c)
    vs, lay = {}, bm.loops.layers.uv.verify()
    for f, ok in zip(res[2], keep):
        if ok:
            for i in f:
                if i not in vs:
                    vs[i] = bm.verts.new(at(*pts[i], lift))
            face = bm.faces.new([vs[i] for i in f])
            face.material_index = mat
            if pic is not None:
                u0, v0, u1, v1 = pic[1]
                for l, i in zip(face.loops, f):
                    l[lay].uv = picture_uv(pic[0], (pts[i][0] - u0) / (u1 - u0), (pts[i][1] - v0) / (v1 - v0))


def flat_ring(w, h, r, grow=0.0, x=0.0, y=0.0, n=None):
    """The 2D outline of a rounded rectangle, w by h, with its middle at (x, y)."""
    return [tuple(p) for p in ring_of(lambda u, v, l: (u, v), x - w / 2, x + w / 2, y - h / 2, y + h / 2, grow, 0, r, n=n, m=1)]


def slab(bm, m, w, h, thick, mat, r=.02, holes=(), edge=.008, back=True, step=.4):
    """A board with round corners and rounded edges. m: the middle of its top, Z out. holes: 2D outlines, lined with the same material."""
    at = flat_at(m)
    turn = [(edge * (math.cos(q) - 1), edge * (math.sin(q) - 1)) for q in np.linspace(0, math.pi / 2, 3)]
    rows = [(-edge if back else 0, -thick), (0, -thick + (edge if back else 0))] + turn
    loft(bm, [[at(*p, z) for p in flat_ring(w, h, r, g)] for g, z in rows], mat, cap=False, uv=False)
    field(bm, at, flat_ring(w, h, r, -edge), mat, 0, holes, step)
    if back:
        field(bm, at, flat_ring(w, h, r, -edge), mat, -thick, holes, step)
    for hole in holes:
        loft(bm, [[at(*p, z) for p in hole] for z in (0, -thick)], mat, cap=False, uv=False)


def rounded(bm, m, size, mat, bevel=.01, seg=2):
    """A box with well rounded edges, its middle on m."""
    geo = bmesh.ops.create_cube(bm, size=1, matrix=(m if isinstance(m, Matrix) else T3(*m)) @ Matrix.Diagonal((*size, 1)))
    paint(geo, mat)
    out = bmesh.ops.bevel(bm, geom=list({e for v in geo["verts"] for e in v.link_edges}), offset=min(bevel, min(size) * .49), segments=seg, profile=.5, affect="EDGES")
    for f in out["faces"]:
        f.material_index = mat


def pull(bm, m, w=.16, r=.0055, out=.028):
    """A drawer or door handle: a bronze bar that turns back into the front at both ends."""
    sweep(bm, smooth([m @ Vector(p) for p in ((-w / 2, 0, -.002), (-w / 2, 0, out * .55), (-w / 2 + .012, 0, out), (w / 2 - .012, 0, out), (w / 2, 0, out * .55), (w / 2, 0, -.002))], 2), r, BRONZE, 8)
    for s in (1, -1):
        revolve(bm, [(r * 1.9, -.001), (r * 1.8, .0025), (0, .0035)], BRONZE, m @ T3(s * w / 2), 12, closed=False)


def label(bm, m, n, w=.105, h=.026):
    """A small lit label with the ship's script, one of 32."""
    n %= 32
    middle(bm, m, w, h, "labels", pane=False, r=.004, rim=.003, high=.0025, crop=(n % 4 / 4, 1 - (n // 4 + 1) / 8, (n % 4 + .98) / 4, 1 - n // 4 / 8))


def cloth(bm, P, thick, mat, hem=.6):
    """A piece of cloth with thickness and a soft hem. P: rows of points; mat: an index or a function of (row, column)."""
    P = np.asarray([[tuple(q) for q in row] for row in P], float)
    n = np.cross(np.gradient(P, axis=0), np.gradient(P, axis=1))
    n /= np.maximum(np.linalg.norm(n, axis=2, keepdims=True), 1e-9)
    a, b = P.shape[:2]
    lay, drawn = bm.loops.layers.uv.verify(), bm.faces.layers.int.get("drawn") or bm.faces.layers.int.new("drawn")
    U = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=2).mean(1))])
    V = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=1), axis=2).mean(0))])
    layers = [[[bm.verts.new(P[i, j] + n[i, j] * d) for j in range(b)] for i in range(a)] for d in (thick / 2, -thick / 2)]

    def quad(vs, uvs, k):
        f = bm.faces.new(vs)
        f.material_index, f[drawn] = k, 1
        for l, q in zip(f.loops, uvs):
            l[lay].uv = q

    pick = (lambda i, j: mat(i, j)) if callable(mat) else (lambda i, j: mat)
    for i in range(a - 1):
        for j in range(b - 1):
            uv = ((U[i], V[j]), (U[i + 1], V[j]), (U[i + 1], V[j + 1]), (U[i], V[j + 1]))
            t, u = layers
            quad((t[i][j], t[i + 1][j], t[i + 1][j + 1], t[i][j + 1]), uv, pick(i, j))
            quad((u[i][j], u[i][j + 1], u[i + 1][j + 1], u[i + 1][j]), (uv[0], uv[3], uv[2], uv[1]), pick(i, j))
    rim = [(i, 0) for i in range(a)] + [(a - 1, j) for j in range(1, b)] + [(i, b - 1) for i in range(a - 2, -1, -1)] + [(0, j) for j in range(b - 2, 0, -1)]
    out = {}
    for i, j in rim:
        d = (P[i, j] - P[1 if i == 0 else a - 2 if i == a - 1 else i, 1 if j == 0 else b - 2 if j == b - 1 else j])
        out[i, j] = bm.verts.new(P[i, j] + d / max(np.linalg.norm(d), 1e-9) * thick * hem)
    for p, q in zip(rim, rim[1:] + rim[:1]):
        k = pick(min(p[0], q[0], a - 2), min(p[1], q[1], b - 2))
        for lay_ in layers:
            e = (lay_[p[0]][p[1]], lay_[q[0]][q[1]], out[q], out[p])
            quad(e, ((U[p[0]], V[p[1]]), (U[q[0]], V[q[1]]), (U[q[0]] + thick, V[q[1]] + thick), (U[p[0]] + thick, V[p[1]] + thick)), k)


ripple = lambda x, y, k=0: math.sin(7.1 * x + 2.3 * y + k) * .5 + math.sin(-4.3 * x + 9.7 * y + 1.7 * k) * .3 + math.sin(17 * x + 11 * y + 2.9 * k) * .2     # noqa: E731


def cushion(bm, m, w, l, h, mat, pinch=.05, seed=0, nx=18, ny=15, soft=.42, pipe=None):
    """A stuffed cushion lying on m: two faces that meet in a seam, fuller in the middle, with a few creases from use."""
    grids = []
    for side in (1, -1):
        rows = []
        for u in np.sin(np.linspace(-1, 1, nx) * math.pi / 2):
            row = []
            for v in np.sin(np.linspace(-1, 1, ny) * math.pi / 2):
                full = (max(0, 1 - abs(u) ** 2.6) * max(0, 1 - abs(v) ** 2.6)) ** soft
                z = side * h / 2 * full * (1 + .10 * ripple(u * 1.3, v * 1.3, seed + side)) + (.0 if side > 0 else 0)
                row.append(m @ Vector((w / 2 * u * (1 - pinch * (1 - v * v)), l / 2 * v * (1 - pinch * (1 - u * u)), h / 2 + z)))
            rows.append(row)
        grids.append(rows)
        loft(bm, rows, mat, closed=False, cap=False)
    g = grids[0]
    seam = [r[0] for r in g] + g[-1][1:] + [r[-1] for r in g[-2::-1]] + g[0][-2:0:-1]
    r = .0035
    rows = []
    for i, p in enumerate(seam):
        t = (seam[(i + 1) % len(seam)] - seam[i - 1]).normalized()
        o = t.cross(m.to_3x3() @ Z).normalized()
        q = o.cross(t)
        rows.append([p + o * (r * math.cos(a)) + q * (r * math.sin(a)) for a in np.linspace(0, math.tau, 6, endpoint=False)])
    loft(bm, rows, mat if pipe is None else pipe, ring=True)


def morning(bm, at, w, h, r, box_, posts=()):
    """A large soft light that shows a morning at home. box_: where the whole picture would lie; posts: shares of the width."""
    loft(bm, [ring_of(at, 0, w, 0, h, g, l, r, m=24) for g, l in ((.055, -.02), (.055, .082), (.052, .092), (.044, .098), (.008, .098), (.000, .092), (-.003, .082), (-.003, .015))], EDGE, cap=False)
    field(bm, at, [tuple(q) for q in ring_of(lambda u, v, l: (u, v), 0, w, 0, h, 0, 0, r, m=24)], SKYLIT, .022, step=.22, pic=(DAYLIGHT, box_))
    for u in posts:
        loft(bm, [[at(w * u + a, v, d) for a, d in ((-.021, .015), (-.021, .066), (-.017, .072), (.017, .072), (.021, .066), (.021, .015))] for v in np.linspace(0, h, 7)], EDGE)
    soften(bm, 0)


def slats(bm, at, w, h, n_=3):
    """Upright slats over dark felt: they take the echo out of the room. n_: points along a slat, 2 where the wall is flat."""
    loft(bm, [[at(u, v, l) for v, l in ((0, -.01), (0, .006), (h, .006), (h, -.01))] for u in np.linspace(0, w, 25)], DARK)
    n = round(w / .058)
    for k in range(n):
        u = w * (k + .5) / n
        loft(bm, [[at(u + a, v, l) for a, l in ((-.0165, .004), (-.0165, .021), (-.0125, .026), (.0125, .026), (.0165, .021), (.0165, .004))] for v in np.linspace(.012, h - .012, n_)], SHADE)
    for v in (.0, h):
        loft(bm, [[at(u, v + b, l) for b, l in ((-.012, -.01), (-.012, .032), (-.008, .036), (.008, .036), (.012, .032), (.012, -.01))] for u in np.linspace(-.006, w + .006, 25)], BRONZE)
    soften(bm, 0)


def cup(bm, p, mat, turn=0.0, k=1.0):
    m = T3(*p) @ Matrix.Rotation(turn, 4, "Z") @ Matrix.Scale(k, 4)
    revolve(bm, [(0, .002), (.026, .002), (.029, .004), (.036, .030), (.038, .080), (.0375, .084), (.0355, .084), (.034, .078), (.032, .030), (.024, .010), (0, .010)], mat, m, 26, closed=False)
    sweep(bm, smooth([m @ Vector(q) for q in ((.034, 0, .070), (.052, 0, .072), (.062, 0, .056), (.054, 0, .032), (.034, 0, .026))], 4), .0042, mat, 8)


def bottle(bm, p, r, h, mat, cap_=None, n=0):
    """A stoppered bottle with a label band."""
    m = T3(*p)
    revolve(bm, [(0, 0), (r * .92, 0), (r, r * .08), (r, h * .66), (r * .96, h * .72), (r * .52, h * .82), (r * .48, h * .85)], mat, m, 20, closed=False)
    revolve(bm, [(r * .62, h * .85), (r * .62, h * .975), (r * .54, h), (0, h)], BRONZE if cap_ is None else cap_, m, 20, closed=False)
    lay = bm.loops.layers.uv.verify()
    a, r_ = np.linspace(-1.1, 1.1, 19) - math.pi / 2, r + .0014
    u0, v0 = n % 4 / 4, 1 - (n // 4 + 1) / 8
    vs = [[bm.verts.new(m @ Vector((r_ * math.cos(q), r_ * math.sin(q), h * z))) for z in (.20, .52)] for q in a]
    for i in range(18):
        f = bm.faces.new((vs[i][0], vs[i + 1][0], vs[i + 1][1], vs[i][1]))
        f.material_index = LABEL
        for l, (s, t) in zip(f.loops, ((i, 0), (i + 1, 0), (i + 1, 1), (i, 1))):
            l[lay].uv = picture_uv("labels", u0 + s / 18 * .245, v0 + t / 8)


def case(bm, m, w, d, h, mat, n=0):
    """A storage case: body, lid with a shadow line between them, two latches, a label. m: middle of its foot, front along -Y."""
    rounded(bm, m @ T3(0, 0, h * .36), (w, d, h * .72), mat, .010)
    rounded(bm, m @ T3(0, 0, h * .735), (w - .012, d - .012, .012), DARK, .002, 1)
    rounded(bm, m @ T3(0, 0, h * .875), (w, d, h * .25), mat, .010)
    f = facing(m @ Vector((0, -d / 2, 0)), m.to_3x3() @ -Y)
    for s in (1, -1):
        rounded(bm, f @ T3(s * w * .36, h * .74, .003), (.018, h * .22, .008), BRONZE, .002, 1)
    if w > .15:
        label(bm, f @ T3(0, h * .34, .0005), n, min(.105, w * .5), .024)


def towel(bm, p, r, l, k=0):
    """A rolled towel, its end towards -Y."""
    m = facing(p, -Y)
    prof = [(0, 0)]
    for j in range(3):
        q = r * (j + 1) / 3
        prof += [(q - r * .06, .004), (q, -.004)]
    revolve(bm, prof + [(r * 1.0, -.012), (r * 1.02, -l * .5), (r, -l)], LINEN if k % 3 else BLANKET, m, 13, closed=False)


def plant(bm, heart, broad, rng, k=1.0, lean=None):
    """One plant grown from its own heart: 30 long leaves or 20 broad ones; the outer leaves are older, longer and hang lower."""
    count = 20 if broad else 30
    for i in range(count):
        a, age = i * 2.399963 + rng.uniform(-.25, .25), (i + 1) / count
        out = Vector((math.cos(a), math.sin(a), 0))
        reach_, tall = (.10 + .17 * age, .40 - .14 * age) if broad else (.05 + .23 * age, .60 - .24 * age)
        reach_, tall = k * reach_ * rng.uniform(.85, 1.15), k * tall * rng.uniform(.85, 1.15)
        wide = k * (.036 if broad else .0165) * rng.uniform(.85, 1.15)
        side_, rows = Vector((-out.y, out.x, 0)), []
        for t in 1 - (1 - np.linspace(0, 1, 20 if broad else 15)) ** 1.25:
            c = heart + out * (.010 + reach_ * t ** 1.6) + Z * (tall * (math.sin(t * 1.9) / math.sin(1.571)) * (1 - .25 * age * t ** 3))
            if lean:
                c = lean(c)
            shape = (max(0, (t - .42) / .58) ** .55 * max(0, 1 - ((t - .42) / .58) ** 3.2) ** .8 * 1.3 + .07 if t > .42 else .07) if broad else (.55 + .45 * math.sin(min(t * 1.6, 1.57))) * (1 - t ** 5) + .02
            w = wide * shape
            twist = side_ * math.cos(.5 * t * (1 if i % 2 else -1)) + Z * math.sin(.5 * t * (1 if i % 2 else -1)) * .5
            rows.append([c + twist * w * u_ + Z * (.32 * w * abs(u_)) for u_ in (-1, 0, 1)])
        loft(bm, rows, LEAF, closed=False, cap=False)


# ================================================================ the room and where it lies
SHIP_AT = Vector((9.7, -72.15, -1.0))            # port side of the main street, on the upper deck
A, B = 8.0, 6.5                                  # half width and half length
TOP_Z = 3.22                                     # height of the ceiling over the middle
new_root("CommonResolveMedicalBay")
displays(1.5)
CLOTH = extra("Seat cloth", (.030, .055, .10), 0, .8)
EDGE = extra("Warm composite", (.013, .022, .040), 0, .40)          # deep blue-black, where hands and arms rest
RED = extra("Warning red", (.32, .024, .016), 0, .40)
SIGNAL = extra("Signal light", (.30, .52, 1), glow=1.6)
EMERGENCY = extra("Emergency light", (.70, .84, 1), glow=2.2 * room_lamps.STANDBY)
LEAF = extra("Leaves", (.045, .16, .040), 0, .65)
DECK = extra("Deck covering", (.20, .20, .19), 0, .75)
LINEN = extra("Linen", (.62, .60, .55), 0, .85)
BLANKET = extra("Blanket", (.10, .24, .28), 0, .9)
SKYLIT = extra("Daylight panel", (.55, .74, .95), glow=1.25)
SOFT = extra("Soft cover", (.20, .30, .36), 0, .5)
CLEAN = extra("Clean floor", (.34, .35, .35), 0, .5)
INLAY = extra("Blue deck", (.030, .080, .16), 0, .8)
SOIL = extra("Bed of pebbles", (.215, .108, .064), 0, .93)
CLAY = extra("Fired clay", (.235, .118, .070), 0, .93)
WET = extra("Wet clay", (.072, .034, .021), 0, .34)
CLEAR = extra("Clear glass", (.70, .80, .84), 0, .05, alpha=.16)
CEIL = extra("Ceiling panels", (.56, .57, .58), 0, .62)
TINT = extra("Tinted glass", (.012, .018, .026), 0, .07)
show(SKYLIT)
MATS[SKYLIT].node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (.02, .025, .03, 1)
for k_, set_, color_, rough_, metal_, relief_ in (    # what each surface is made of: materials.py
        (PEARL, "painted", (.45, .48, .52), .44, 0, 1), (PALE, "painted", (.46, .49, .52), .44, 0, 1), (SHADE, "cast", (.33, .37, .42), .42, .75, 1),
        (BLUE, "painted", (.022, .070, .17), .36, 0, 1), (DARK, "composite", (.028, .032, .040), .55, 0, 1), (BRONZE, "brushed", (.62, .455, .295), .32, 1, 0),
        (CLOTH, "cloth", (.040, .070, .135), .85, 0, 1), (EDGE, "composite", (.013, .022, .040), .40, 0, 1), (RED, "painted", (.32, .024, .016), .40, 0, 1), (LEAF, "leaf", (.050, .17, .040), .46, 0, 1),
        (DECK, "deck", (.16, .175, .195), .84, 0, 1), (INLAY, "deck", (.030, .075, .150), .84, 0, 1), (CLEAN, "composite", (.40, .405, .40), .42, 0, .5),
        (LINEN, "cloth", (.66, .645, .60), .88, 0, .55), (BLANKET, "cloth", (.105, .235, .275), .90, 0, 1), (SOFT, "composite", (.17, .27, .33), .50, 0, .8),
        (SOIL, "pebbles", (.215, .108, .064), .93, 0, 1), (CLAY, "cast", (.235, .118, .070), .93, 0, 1), (WET, "cast", (.072, .034, .021), .34, 0, 1), (CEIL, "ceiling", (.34, .365, .39), .62, 0, 1)):
    materials.dress(MATS[k_], set_, color_, rough_, metal_, relief_)
MATS[LINEN]["tile_m"] = .10                      # sheets are woven finer than seats

KEYS = (0, .24, .32, .60, .80, 1.0)              # the wall runs on below the floor, so that the doorway cuts it cleanly
INSET, HEIGHT = (0, 0, 0, .05, .30, 1.1), (-.10, .96, 1.10, 2.15, 2.85, 3.10)


def plan(v):
    c, s = math.cos(2 * math.pi * v), math.sin(2 * math.pi * v)
    rho = (abs(c) ** 5 + abs(s) ** 5) ** (-1 / 5)
    return Vector((A * c * rho, B * s * rho, 0))


INSET_, HEIGHT_ = list(zip(KEYS, INSET)), list(zip(KEYS, HEIGHT))


def wall(u, v):
    p = plan(v % 1.0)
    q = p * (1 - curve(INSET_, u) / p.length)
    return Vector((q.x, q.y, curve(HEIGHT_, u)))


VS = np.linspace(0, 1, 4001)                     # equal steps round the room, so the corners stay round
RIM = np.array([plan(v)[:2] for v in VS])
ARC = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(RIM, axis=0), axis=1))])
turn_at = lambda s_: float(np.interp(s_, ARC, VS))     # noqa: E731
near = lambda x, y: float(VS[np.argmin(np.hypot(RIM[:-1, 0] - x, RIM[:-1, 1] - y))])     # noqa: E731
UZ = np.linspace(0, 1, 801)
ZU = np.array([curve(HEIGHT_, u) for u in UZ])
u_at = lambda z: float(np.interp(z, ZU, UZ))     # noqa: E731
UP = np.concatenate([[0], np.cumsum(np.hypot(np.diff(ZU), np.diff([curve(INSET_, u) for u in UZ])))])
ROUND = [turn_at(a) for a in np.linspace(0, ARC[-1], 241)]
room = Skin(wall, [0, .08, .16, .24, .28, .32, .39, .46, .53, .60, .67, .74, .80, .86, .90, .95, 1.0],
            [round(turn_at(a), 5) for a in np.linspace(0, ARC[-1], 145)], 12, PALE, thick=.25, sign=1)
room.meters = lambda u, v: (float(np.interp(v % 1.0, VS, ARC)), float(np.interp(u, UZ, UP)))
if room.normal(.1, .02).x < 0:
    room.sign = -1


def wall_frame(u, v, lift):
    p, n = wall(u, v), -room.normal(u, v)
    up = (Z - n * Z.dot(n)).normalized()
    return Matrix.Translation(p + n * lift) @ Matrix((up.cross(n), up, n)).transposed().to_4x4()


def on_wall(z0, v0, w, h, lift=0.0):
    """at(u, v, lift) in meters for a field w by h whose middle lies on the wall at height z0; it bends with the wall."""
    u0 = u_at(z0)
    s0, h0 = float(np.interp(v0 % 1.0, VS, ARC)), float(np.interp(u0, UZ, UP))
    m = wall_frame(u0, v0, 0).inverted()
    way_ = 1 if (m @ wall(u0, v0 + .01)).x > 0 else -1

    def at(x, y, up=0.0):
        u, v = float(np.interp(h0 + y - h / 2, UP, UZ)), turn_at((s0 + (x - w / 2) * way_) % ARC[-1])
        return wall(u, v) - room.normal(u, v) * (lift + up)
    return at


DOOR_W, DOOR_H = 1.8, 2.15
HW, r_ = DOOR_W / 2, .17
way = [(HW, z) for z in np.linspace(-.07, DOOR_H - r_, 24)] + [(HW - r_ + r_ * math.cos(a), DOOR_H - r_ + r_ * math.sin(a)) for a in np.linspace(0, math.pi / 2, 14)[1:]]      # round corners above, straight legs that run down past the floor
way = way + [(x, DOOR_H) for x in np.linspace(HW - r_, r_ - HW, 15)[1:-1]] + [(-x, z) for x, z in reversed(way)] + [(x, -.07) for x in np.linspace(-HW, HW, 19)[1:-1]]
room.area("Dado", [(0, v) for v in ROUND] + [(.245, v) for v in reversed(ROUND)], BLUE)
room.area("Door", [(u_at(z), near(x, B)) for x, z in way], None)
room.area("Cove", [(.938, v) for v in ROUND] + [(.952, v) for v in reversed(ROUND)], SIGNAL)
RIBS_AT = [(8, 4.92), (8, 2.02), (8, -.42), (8, -2.83), (8, -5.35), (5.35, -6.5), (2.55, -6.5), (-8, 4.75), (-8, 2.20), (-8, -.42), (-1.42, 6.5), (1.42, 6.5), (5.78, 6.5), (-5.78, 6.5), (-8, -4.90), (-3.9, -6.5)]
RIBS = sorted(near(*q) for q in RIBS_AT)
for a, b in zip(RIBS, RIBS[1:] + [RIBS[0] + 1]):  # a joint halfway between two ribs, and one all round above head height
    sa, sb = (float(np.interp(v % 1.0, VS, ARC)) + (ARC[-1] if v >= 1 else 0) for v in (a, b))
    v = turn_at((sa + sb) / 2 % ARC[-1])
    if abs(v - .25) > .03:
        room.seam([(u, v) for u in np.linspace(.247, .921, 24)], .012, .012)
        room.seam([(u, v) for u in np.linspace(.03, .243, 6)], .010, .010)
for a, b in ((0, near(1.42, B)), (near(-1.42, B), 1)):
    room.seam([(u_at(2.22), turn_at(s_)) for s_ in np.linspace(*np.interp((a, b), VS, ARC), 90)], .012, .012)
room.solve()
bm = bmesh.new()
room.emit(bm)
room.jamb(bm, "Door", BRONZE, 0, .30)
room.trim(bm, "Door", BRONZE, .05, .035, 14, out=.048)
ends = [wall(1.0, v) for v in room.vs[:-1]]      # ceiling, rising to a calm oval over the middle
centre = Vector((0, 0, 0))


def ceiling(t, p):
    """A point of the ceiling: t runs from the wall (0) to the middle (1), p is where it starts on the wall."""
    return Vector((p.x * (1 - t), p.y * (1 - t), p.z + (TOP_Z - p.z) * math.sin(min(t, .5) * math.pi) ** .9))


loops = []                                       # one shaped surface: joints are real grooves, and a light ring lies in a step
for t, up in ((0, 0), (.06, 0), (.12, 0), (.178, 0), (.180, .012), (.1825, .012), (.1845, 0), (.24, 0), (.30, 0), (.355, 0), (.36, -.012), (.375, -.012), (.38, .05), (.394, .05), (.416, .05), (.43, .05), (.435, -.012),
              (.45, -.012), (.455, 0), (.52, 0), (.75, 0), (.97, 0)):
    loops.append([p if t == 0 else ceiling(t, p) + Z * up for p in ends])
CEILS = [PALE, PALE, PALE, PALE, DARK, PALE, PALE, PALE, PALE, BRONZE, BRONZE, SHADE, DARK, LIT, DARK, SHADE, BRONZE, BRONZE, CEIL, CEIL, CEIL]
loft(bm, loops, lambda i, k: CEILS[i], cap=False, uv=False)
hub = [v for v in bm.verts if v.co.z > TOP_Z - .01 and Vector(v.co[:2]).length < .4 and any(e.is_boundary for e in v.link_edges)]
bmesh.ops.contextual_create(bm, geom=list({e for v in hub for e in v.link_edges if e.is_boundary}), mat_nr=CEIL)
finish(bm, "Walls", recalc=False, sharp=40)

CX, CY = -3.15, -1.35                            # the two inner walls of the care room
D0, D1, D_H = -3.55, -2.25, 2.12                 # doorway in the wall towards the treatment bed
CARE_Z = 2.90                                    # its own lower ceiling, which holds the clean air
in_care = lambda p: p.x < CX and p.y < CY     # noqa: E731
bm = bmesh.new()                                 # ribs carry the ceiling from the walls to the light ring; a lamp between each two
for v in RIBS:
    p = wall(1.0, v)
    if in_care(p):
        continue
    side = Vector((-(centre - p).y, (centre - p).x, 0)).normalized()
    rows = []
    for t in np.linspace(.004, .352, 14):
        q, w = ceiling(t, p), .050 - .045 * t
        rows.append([q + side * w + Z * .02, q + side * w * .86 - Z * .045, q - side * w * .86 - Z * .045, q - side * w + Z * .02])
    loft(bm, rows, SHADE)
soften(bm, .006)


def downlight(bm, m):
    """A deep round work light: a collar, a dark throat and the lamp at its end."""
    revolve(bm, [(.100, -.01), (.100, .016), (.094, .022), (.080, .022), (.072, .014), (.060, .002)], [SHADE, SHADE, BRONZE, DARK, DARK], m, 48, closed=False)
    revolve(bm, [(.064, .003), (.030, .005), (0, .005)], LIT, m, 48, closed=False)


for a, b in zip(RIBS, RIBS[1:] + [RIBS[0] + 1]):
    sa, sb = (float(np.interp(v % 1.0, VS, ARC)) + (ARC[-1] if v >= 1 else 0) for v in (a, b))
    p = wall(1.0, turn_at((sa + sb) / 2 % ARC[-1]))
    q, r = ceiling(.27, p), ceiling(.275, p) - ceiling(.265, p)
    if q.x < CX + .3 and q.y < CY + .3:
        continue
    n = r.cross(Vector((-p.y, p.x, 0)))
    downlight(bm, T3(*q) @ (-n if n.z > 0 else n).normalized().to_track_quat("Z", "Y").to_matrix().to_4x4())
finish(bm, "CeilingFittings")

bm = bmesh.new()                                 # the same ribs run down the walls to the bronze rail
for v in RIBS:
    rows = []
    for u in np.concatenate([np.linspace(.255, .32, 6), np.linspace(.36, .915, 18)]):
        p, n = wall(u, v), room.normal(u, v)
        t = (wall(u + .01, v) - wall(u - .01, v)).normalized()
        o = t.cross(n)
        e = .010 + .050 * ease(.255, .30, u) ** .7
        rows.append([p + o * .045 + n * .02, p + o * .036 - n * e, p - o * .036 - n * e, p - o * .045 + n * .02])
    loft(bm, rows, SHADE)
soften(bm, .008)
rows = []                                        # a bronze rail where the blue ends, from one side of the door round to the other
s0, s1 = (float(np.interp(near(x, B), VS, ARC)) for x in (HW + .035, -HW - .035))
RUN = [turn_at(a % ARC[-1]) for a in np.linspace(s1, s0 + ARC[-1], 150)]
for v in RUN:
    p, n = wall(.245, v), room.normal(.245, v)
    t = (wall(.25, v) - wall(.24, v)).normalized()
    rows.append([p + t * a - n * b for a, b in ((-.021, -.006), (-.021, .007), (-.019, .0105), (-.015, .012), (.015, .012), (.019, .0105), (.021, .007), (.021, -.006))])
loft(bm, rows, BRONZE)
finish(bm, "Frames")

# ================================================================ floor, skirting and door
floor = Skin(lambda u, v: Vector((v, u, 0)), list(np.linspace(-B, B, 14)), list(np.linspace(-A, A, 17)), 1.0, DECK, closed=False, sign=1)
flip = lambda pts: [(y, x) for x, y in pts]     # noqa: E731
floor.area("Room", flip([plan(v)[:2] for v in ROUND[:-1]]), DECK)
RING = (0, 1.2)                                  # a quiet blue ring round the medics' desk, and the way to it from the door
circle = lambda r, n=140: [(RING[0] + r * math.cos(t), RING[1] + r * math.sin(t)) for t in np.linspace(0, math.tau, n, endpoint=False)]     # noqa: E731
path_ = lambda w, r: [(x, RING[1] + math.sqrt(r * r - x * x)) for x in np.linspace(-w, w, 24)] + [(w, B - .05), (-w, B - .05)]     # noqa: E731
floor.area("PathEdge", flip(path_(.625, 2.40)), BRONZE)
floor.area("RingEdge", flip(circle(2.445)), BRONZE)
floor.area("Ring", flip(circle(2.42)), INLAY)
floor.area("Path", flip(path_(.60, 2.36)), INLAY)
floor.area("RingInner", flip(circle(2.025)), BRONZE)
floor.area("Middle", flip(circle(2.0)), DECK)


def wet(g):
    """Where the floor is smooth and closed, so it can be washed: the care room and round the treatment bed. g grows it."""
    x, y, r = 1.52 + g, CY + g, .45 + g
    return [(-8.2, y), (-5.5, y), (-3.0, y), (-1.0, y)] + [(x - r + r * math.sin(a), y - r + r * math.cos(a)) for a in np.linspace(0, math.pi / 2, 16)] + [(x, -3), (x, -5), (x, -6.8), (-3, -6.8), (-8.2, -6.8)]


for name, g, mat in (("CleanEdge", .025, BRONZE), ("Clean", 0, CLEAN)):
    P = np.array([plan(v)[:2] for v in ROUND[:-1]])
    line_ = np.array(wet(g))                     # cut to the room's own outline
    keep = [tuple(p) for p in line_ if inside(P, p[None])[0]]
    a = (-A, CY + g)
    edge = [tuple(plan(v)[:2]) for v in ROUND[:-1] if plan(v).y < CY + g and plan(v).x < 1.52 + g and inside(line_, np.array([plan(v)[:2]]) * .9999)[0]]
    edge.sort(key=lambda q: -math.atan2(q[1], q[0]) % math.tau)      # clockwise from the port end of the south wall round to the starboard wall
    floor.area(name, flip([a] + keep + [(1.52 + g, -B)] + edge), mat)
for x in (-7.05, -5.0, -1.55, .45):             # welded joints between its sheets
    floor.seam([(y, x) for y in np.linspace(-6.2 if abs(x) < 6 else -5.4, CY - .03, 12)], .006, .0008, SHADE)
floor.solve()
bm = bmesh.new()
floor.emit(bm, pick=["Room", "PathEdge", "RingEdge", "Ring", "Path", "RingInner", "Middle", "CleanEdge", "Clean"])
finish(bm, "Floor", recalc=False)
bm = bmesh.new()                                 # skirting, hollow at the foot so that no dirt stays in the corner
rows = []
for v in RUN:
    p, n = plan(v), -room.normal(.1, v)
    n = Vector((n.x, n.y, 0)).normalized()
    rows.append([p + n * d + Z * z for d, z in ((-.03, -.01), (.050, -.01), (.050, .002), (.034, .008), (.022, .022), (.017, .045), (.016, .085), (.010, .092), (-.03, .092))])
loft(bm, rows, DARK)
finish(bm, "Skirting")


def leaf_dressing(b, m, s):
    """What a sliding door carries on its face, as on the bridge: a dark window, blue bands, pressed ribs and a grip. s: the side it slides to."""
    framed(b, flat_at(m @ T3(-.17, 1.06)), .34, .60, r=.05, rim=.022, high=.014, fill=TINT, bend=1)
    for y in (.38, .42, .46):
        box(b, m @ T3(0, y, .002), (.66, .020, .010), BLUE, .002)
    for y in (.20, .72, 1.92):
        box(b, m @ T3(0, y, .001), (.70, .012, .006), SHADE, .001)
    sweep(b, smooth([m @ Vector((-s * .345, y, z)) for y, z in ((.80, 0), (.805, .030), (.83, .042), (1.13, .042), (1.155, .030), (1.16, 0))], 5), .011, BRONZE, 16)
    for y in (.80, 1.16):
        revolve(b, [(.022, -.002), (.022, .004), (.018, .007), (0, .007)], BRONZE, m @ T3(-s * .345, y), 28, closed=False)


for s in (1, -1):
    p = pivot(f"Door_01_{'P' if s > 0 else 'S'}", (0, B + .12, 0))
    b = bmesh.new()
    box(b, (s * .4585, .05, DOOR_H / 2 + .005), (.907, .09, DOOR_H + .03), PALE)
    soften(b, .006, 3)
    box(b, (s * .005, .05, DOOR_H / 2), (.010, .070, DOOR_H + .02), DARK)      # rubber where the leaves meet
    leaf_dressing(b, facing((s * .455, .005, 0), -Y), s)
    finish(b, p.name + "_Leaf", p)
    solid(f"Collision_{p.name}", (s * DOOR_W / 4, 0, DOOR_H / 2), (DOOR_W / 2, .12, DOOR_H), p)
    clip("Door_01_Open", p, "location", [(1, (0, B + .12, 0)), (24, (s * (DOOR_W / 2 + .035), B + .12, 0))])

# ================================================================ consoles, the same as on the bridge
NOSE = [(-.018 * math.cos(q), .7275 + .0225 * math.sin(q)) for q in np.linspace(-math.pi / 2, math.pi / 2, 11)]
TOP_RAIL = [tuple(p) for p in smooth([(.60, .985), (.622, .999), (.66, 1.004), (.698, .999), (.713, .984), (.713, .970)], 3)]
SEATED_PROFILE = NOSE + [(.30, .765), (.33, .785)] + TOP_RAIL + [(.705, .50), (.702, .47), (.69, .10),
                  (.62, .10), (.60, .60), (.10, .665)]
DESK_MATS = [EDGE] * 4 + [BRONZE] * 2 + [EDGE] * 4 + [SHADE, DARK, DARK] + [EDGE] * 15 + [DARK, BRONZE, DARK, DARK, SHADE, SHADE, SHADE]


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


def dress(bm, K, R, face, spots, lift=0.0, squeeze=1.0):
    """spots: (angle, half its width in degrees, picture on the slope, pictures side by side on the flat part, which is a bare plate without any)."""
    for a, half, top, flat in spots:
        w, h, at = top_at(K, R, face, a - half, a + half, .352, .8013, .583, .9724, lift, squeeze)
        framed(bm, at, w, h, top, fill=SOFT)
        half *= .86
        w, h, at = top_at(K, R, face, a - half, a + half, .086, .7543, .282, .7641, lift, squeeze)
        if not flat:
            framed(bm, at, w, h, fill=SOFT)
        gap = .030
        x = (w - sum(h * PICTURE[k] for k in flat) - gap * (len(flat) - 1)) / 2
        for k in flat:
            framed(bm, sub(at, x, 0, 0), h * PICTURE[k], h, k)
            x += h * PICTURE[k] + gap
    for (a, ha, *_), (b, hb, *_) in zip(spots, spots[1:]):       # between two screens: switches on the slope, turning controls on the flat
        w, h, at = top_at(K, R, face, a + ha, b - hb, .352, .8013, .583, .9724, lift, squeeze)
        for k in range(6):
            button(bm, spot(at, w / 2, h * (.10 + .16 * k), .0002), .0058, (LIT, PALE, PALE, PALE, BRONZE, LIT)[(k + int(a > -20)) % 6])
        w, h, at = top_at(K, R, face, a + ha * .86, b - hb * .86, .086, .7543, .282, .7641, lift, squeeze)
        for k in range(2):
            rocker(bm, spot(at, w * (.34 + .32 * k), h * .24, 0), k == 0)
            knob(bm, spot(at, w / 2, h * (.55 + .30 * k), 0) @ Matrix.Rotation(.9 - 1.5 * k, 4, "Z"), .0135)


duty_kit.use(globals())


# ================================================================ beds
def bed(bm, m, wide=.92, long=2.10, top=.62, treat=False):
    """A bed on a lifting column. Head towards +Y of m; the mattress top lies at `top`. treat: firm sections and rails for clamps."""
    S1 = squircle(64, 7)
    ring_ = lambda w, l, z, y=0: [m @ Vector((w / 2 * p, y + l / 2 * q, z)) for p, q in S1]     # noqa: E731
    base = top - .16 if not treat else top - .13
    loft(bm, [ring_(.60, 1.26, -.002), ring_(.60, 1.26, .018), ring_(.594, 1.254, .024), ring_(.57, 1.23, .026)], DARK)                 # foot, bolted down
    for x in (-.255, .255):
        for y in (-.55, 0, .55):
            fastener(bm, m @ T3(x, y, .0255), .010)
    loft(bm, [ring_(.52, 1.12, .02), ring_(.52, 1.12, .070), ring_(.51, 1.10, .082), ring_(.44, .96, .10), ring_(.385, .82, .125), ring_(.365, .76, .16), ring_(.360, .75, base - .20)], SHADE)
    fold = []                                    # a pleated skirt closes the gap that opens when the column lifts
    for k in range(9):
        fold += [ring_(.330 - .012 * (k % 2), .70 - .012 * (k % 2), base - .21 + .09 * k / 8)]
    loft(bm, fold, DARK)
    loft(bm, [ring_(.40, .86, base - .125), ring_(.46, 1.1, base - .115), ring_(wide - .16, long - .22, base - .070), ring_(wide - .05, long - .08, base - .052), ring_(wide - .02, long - .04, base - .045)], SHADE)
    loft(bm, [ring_(wide - .03, long - .05, base - .048), ring_(wide, long - .02, base - .042), ring_(wide + .008, long - .012, base - .034), ring_(wide + .008, long - .012, base + .010), ring_(wide, long - .02, base + .018), ring_(wide - .04, long - .06, base + .018)], PALE)
    if not treat:                                # a bumper all round takes the knocks
        loft(bm, [[m @ Vector(((wide / 2 + g) * p, (long / 2 - .006 + g) * q, base - .012 + z)) for p, q in S1] for g, z in ((.0, -.018), (.012, -.018), (.018, -.013), (.020, 0), (.018, .013), (.012, .018), (.0, .018))], EDGE, cap=False)
    else:                                        # a steel rail along both sides, for lamps, trays and clamps
        for s in (1, -1):
            box(bm, m @ T3(s * (wide / 2 + .034), 0, base - .012), (.010, long - .34, .028), BRONZE, .002)
            for y in np.linspace(-.8, .8, 5):
                tube(bm, m @ Vector((s * wide / 2, y, base - .012)), m @ Vector((s * (wide / 2 + .032), y, base - .012)), .009, .009, SHADE, 14)
                fastener(bm, facing(m @ Vector((s * (wide / 2 + .039), y, base - .012)), m.to_3x3() @ (X * s)), .0055)
    parts, gap = [(-long / 2, -.42), (-.42, .30), (.30, long / 2)] if treat else [(-long / 2, long / 2)], .003
    for a, b in parts:                           # mattress: rounded, a little fuller in the middle, with a seam round its foot
        l, y, w = b - a - 2 * gap, (a + b) / 2, wide - .012
        h0, rows = base + .016, []
        e = squircle(48, 9) if treat else squircle(64, 7)
        for g, z in ((-.030, 0), (-.008, .006), (0, .020), (.0015, .030), (-.001, .034), (.0015, .038), (0, (top - h0) - .038), (-.004, (top - h0) - .022), (-.013, (top - h0) - .009), (-.028, (top - h0) - .002), (-.050, top - h0)):
            rows.append([m @ Vector(((w / 2 + g) * p, y + (l / 2 + g) * q, h0 + z)) for p, q in e])
        for f in (.78, .50, .20):
            rows.append([m @ Vector(((w / 2 - .05) * p * f, y + (l / 2 - .05) * q * f, top + .004 * (1 - f) + (0 if treat else .0022 * ripple(p * f * 2, q * f * 5)))) for p, q in e])
        loft(bm, rows, SOFT if treat else LINEN, uv=False)


def blanket(bm, m, wide=.92, y0=-1.035, y1=.12, top=.62, drop=.17):
    """A blanket over the foot of the bed: it hangs in soft folds at the sides, and the sheet is turned back over it at the chest."""
    half, r = wide / 2 + .004, .035
    flat = half - r
    span = flat + r * math.pi / 2 + drop
    P = []
    ys = np.concatenate([np.linspace(y0, y1 - .24, 38), np.linspace(y1 - .235, y1, 9)])
    for y in ys:
        row = []
        t = ease(y1 - .240, y1 - .228, y)        # the turned back sheet lies on top
        end = 1 - ease(y0, y0 + .05, y)
        for s_ in np.concatenate([-np.linspace(1, .72, 12), np.linspace(-.70, .70, 18), np.linspace(.72, 1, 12)]):
            d = abs(s_) * span
            sg = math.copysign(1, s_)
            fall = max(0, d - flat - r * math.pi / 2) / drop
            if d < flat:
                x, z = d, 0
            elif d < flat + r * math.pi / 2:
                q = (d - flat) / r
                x, z = flat + r * math.sin(q), -r * (1 - math.cos(q))
            else:
                x, z = half, -r - (d - flat - r * math.pi / 2)
            wave = fall ** .8 * (.020 + .017 * math.sin(y * 14 + sg * 1.3) + .010 * math.sin(y * 33 + sg))
            lift = .012 + .0050 * (1 + ripple(s_ * 1.6, y * 1.7, 2) + .35 * math.sin(s_ * 9 + y * 13)) * (1 - fall) + .008 * t
            row.append(m @ Vector((sg * (x + (lift if fall else 0) * min(1, fall * 4) + wave), y - .004 * math.sin(s_ * 9) * end, top + z + (lift * (1 - min(1, fall * 2))) + fall * .012 * math.sin(y * 9 + sg) - .03 * end * (1 - fall))))
        P.append(row)
    cut_ = int(np.argmax(ys >= y1 - .2295))
    cloth(bm, P, .009, lambda i, j: LINEN if i >= cut_ else BLANKET)


def side_rail(bm, m, s, wide, base, top):
    """A guard beside the shoulders, on two arms that fold it down, with the bed's controls where the hand lies."""
    x = s * (wide / 2 + .040)
    r, path = .013, []
    y0, y1, z0, z1, c = .17, .80, base + .045, top + .235, .07
    for cy, cz, a0 in ((y1 - c, z1 - c, 0), (y0 + c, z1 - c, 90), (y0 + c, z0 + c, 180), (y1 - c, z0 + c, 270)):
        path += [m @ Vector((x, cy + c * math.cos(math.radians(a0 + 90 * k / 6)), cz + c * math.sin(math.radians(a0 + 90 * k / 6)))) for k in range(7)]
    rows = []
    for i, p in enumerate(path):
        t = (path[(i + 1) % len(path)] - path[i - 1]).normalized()
        o = m.to_3x3() @ X
        q = o.cross(t)
        rows.append([p + o * (r * math.cos(a)) + q * (r * math.sin(a)) for a in np.linspace(0, math.tau, 14, endpoint=False)])
    loft(bm, rows, PALE, ring=True)
    sweep(bm, [m @ Vector((x, y, z1)) for y in np.concatenate([[y0 + .085, y0 + .088, y0 + .096], np.linspace(y0 + .12, y1 - .12, 6), [y1 - .096, y1 - .088, y1 - .085]])], lambda t: .0195 if .02 < t < .98 else .0135, DARK, 18)      # soft grip
    for y in (y0 + .22, y1 - .22):
        tube(bm, m @ Vector((x, y, z0)), m @ Vector((x, y, z1)), .0075, .0075, PALE, 14)
    mid = m @ T3(x, (y0 + y1) / 2, (z0 + z1) / 2)
    rounded(bm, mid, (.026, .200, .150), PALE, .009)
    for side in (1, -1):                         # both sides, so patient and medic can reach it
        f = facing(mid @ Vector((side * .013, 0, 0)), m.to_3x3() @ (X * side))
        middle(bm, f, .1416, .118, "keys_bed", pane=False, rim=.004, high=.003, r=.007)
    for y in (y0 + .11, y1 - .11):
        f = m @ T3(s * (wide / 2 + .018), y, base - .010)
        loft(bm, [[f @ Vector((dx, dy, dz)) for dx, dy in ((-.008, -.016), (.010, -.016), (.010, .016), (-.008, .016))] for dz in (-.012, .030, .075)], SHADE)
        for z in (.0, .055):
            tube(bm, f @ Vector((-.012, 0, z)), f @ Vector((.036, 0, z)), .012, .012, BRONZE, 20)


WARD = [(6.62, y) for y in (-4.05, -1.62, .78, 3.25)] + [(-6.62, y) for y in (1.05, 3.35)]
bm = bmesh.new()
M1, base = Matrix(), .46
bed(bm, M1)
for s in (1, -1):
    side_rail(bm, M1, s, .92, base, .62)
soften(bm, 0)
for y, z1, out in ((-1.062, .80, -1), (1.052, .84, 1)):      # boards at foot and head
    f = facing((0, y, (z1 + .43) / 2), Y * out)
    slab(bm, f @ T3(0, 0, .013), .80, z1 - .43, .026, EDGE, .06, edge=.010)
    slab(bm, f @ T3(0, .055, .0165), .62, .20, .004, PALE, .03, edge=.002, back=False)
    for x in (-.30, .30):
        tube(bm, (x, y - out * .002, .44), (x, y - out * .050, .44), .014, .014, BRONZE, 18)
f = facing((0, -1.0785, .678), -Y)
middle(bm, f, .1344, .112, "keys_bed", pane=False, rim=.006, high=.005)
pillow = lambda bm, m, w, l, h, k=0: cushion(bm, m, w, l, h, LINEN, seed=k)     # noqa: E731
pillow(bm, T3(0, .77, .615) @ Matrix.Rotation(.10, 4, "X"), .64, .42, .19)
blanket(bm, M1)
first = finish(bm, "Bed_01_Frame", loc=(*WARD[0], 0), rot=(0, 0, math.radians(-90)))
for n, (x, y) in enumerate(WARD, 1):             # heads to the wall, so people see the room and each other
    s = 1 if x > 0 else -1
    if n > 1:
        instance(first, f"Bed_{n:02d}_Frame", (x, y, 0), (0, 0, math.radians(-90 * s)))
    empty(f"Bed_{n:02d}", (x, y, .62), (-s, 0, 0))


def coupling(bm, m, mat):
    """A round outlet for air, oxygen or suction: a bronze collar, a colored ring that says which, and a spring cap."""
    revolve(bm, [(.030, -.001), (.030, .005), (.027, .008), (.023, .008), (.022, .005)], SHADE, m, 22, closed=False)
    revolve(bm, [(.022, .005), (.020, .0085), (.016, .0085), (.015, .006)], mat, m, 22, closed=False)
    revolve(bm, [(.015, .003), (.0145, .011), (.012, .013), (.005, .013), (.0045, .010), (0, .010)], BRONZE, m, 22, closed=False)


head_wall = bmesh.new()
W_, H_ = 2.04, 1.04
for n, (x, y) in enumerate(WARD, 1):             # at the head of each bed: readings, controls, a lamp, a shelf, and what a patient may need
    at = on_wall(1.45, near(8 * math.copysign(1, x), y), W_, H_, .004)
    b = bmesh.new()
    rows = [ring_of(at, 0, W_, 0, H_, g, l, .17, m=10) for g, l in ((0, -.01), (0, .072), (-.003, .082), (-.010, .088), (-.036, .088), (-.043, .082), (-.046, .072), (-.046, .034))]
    loft(b, rows, EDGE, cap=False)
    inner = [(p[0], p[1]) for p in ring_of(lambda u, v, l: (u, v), 0, W_, 0, H_, -.050, 0, .17, m=10)]
    loft(b, [ring_of(at, 0, W_, 0, H_, g, l, .17, m=10) for g, l in ((-.0465, .034), (-.049, .040))], PALE, cap=False)
    field(b, at, inner, PALE, .0405, step=.17)
    framed(b, sub(at, .13, .455, .041), .98, .467, "heart", bend=7, r=.014, rim=.014, high=.010)
    framed(b, sub(at, 1.19, .62, .041), .335, .279, "keys_bed", bend=4, r=.010, rim=.009, high=.007)
    for k in range(4):                           # keys that work without the screen
        button(b, spot(at, 1.225 + k * .088, .528, .041), .012, (PALE, PALE, BLUE, LIT)[k])
    prof_ = [(.040, .328), (.186, .328), (.194, .332), (.197, .3415), (.194, .351), (.186, .355), (.040, .355)]
    loft(b, [[at(u, v, d) for d, v in prof_] for u in np.concatenate([[.095, .098, .106], np.linspace(.20, W_ - .20, 7), [W_ - .106, W_ - .098, W_ - .095]])], EDGE)      # shelf
    for u in (.30, W_ / 2, W_ - .30):
        sweep(b, smooth([at(u, .215, .042), at(u, .222, .070), at(u, .262, .130), at(u, .318, .165), at(u, .329, .168)], 3), .0065, BRONZE, 8)
        revolve(b, [(.016, -.002), (.016, .003), (.012, .005), (0, .005)], BRONZE, spot(at, u, .215, .041), 20, closed=False)
    soften(b, .0025)
    framed(b, sub(at, .42, .105, .041), .60, .110, fill=SHADE, bend=6, r=.020, rim=.006, high=.004)       # outlets, low down beside the pillow
    for k, mat in enumerate((LINEN, BLUE, BRONZE, SOFT)):
        coupling(b, spot(at, .495 + k * .15, .160, .043), mat)
    vent(b, sub(at, 1.22, .110, .041), .40, .10, 5)
    lamp = spot(at, 1.735, .885, .041)           # reading lamp on a bent arm
    revolve(b, [(.038, -.002), (.038, .006), (.034, .011), (.012, .014), (.011, .020)], BRONZE, lamp, 36, closed=False)
    sweep(b, smooth([lamp @ Vector(q) for q in ((0, 0, .012), (0, .004, .050), (0, .020, .090), (0, .026, .125), (0, .008, .152), (0, -.035, .158))], 4), .0068, BRONZE, 10)
    shade = lamp @ T3(0, -.035, .158) @ Matrix.Rotation(math.radians(100), 4, "X")
    revolve(b, [(.012, -.016), (.018, -.014), (.022, 0), (.034, .020), (.055, .080), (.0615, .118), (.0600, .1195), (.0575, .117), (.050, .080), (.030, .022), (.0, .018)], [BRONZE, BRONZE, PALE, PALE, PALE, PALE, PALE, PALE, PALE, PALE], shade, 30, closed=False)
    revolve(b, [(0, .100), (.030, .098), (.046, .088), (.0515, .082)], LIT, shade, 32, closed=False)
    top_ = lambda u, d=.115: at(u, .3555, d)     # noqa: E731
    cup(b, top_(1.62), (BLUE, PALE, BLANKET)[n % 3], n * 1.1)
    revolve(b, [(0, .001), (.038, .001), (.043, .006), (.044, .10), (.040, .135), (.030, .165), (.031, .185), (.036, .198), (.034, .199), (.028, .186)], CLEAR, T3(*top_(1.76)), 26, closed=False)       # water
    me = bpy.data.meshes.new("unit")
    b.to_mesh(me)
    b.free()
    head_wall.from_mesh(me)
    bpy.data.meshes.remove(me)
finish(head_wall, "BedsideWalls")
b = bmesh.new()                                  # somebody brought a flower. Beside a sickbed it stands in a closed glass, held by a ring
x, y = WARD[2]
at = on_wall(1.45, near(8 * math.copysign(1, x), y), W_, H_, .004)
foot = Vector(at(1.885, .3555, .115))
revolve(b, [(.0445, .004), (.0480, .004), (.0480, .012), (.0445, .012)], BRONZE, T3(*foot), 36)
finish(b, "FlowerRing")
for name_, shape in (("Glass_daisy_01", "glass_daisy"), ("Plant_daisy_01", "daisy_cut_fresh")):
    pivot(name_, foot, rot=(0, 0, math.radians(-75)))["plant"] = shape          # both share the middle of the glass's foot. tools/plant_in.py puts them in
CHAIRS = [(s * 6.75, y, s) for s, y in ((1, -2.83), (1, -.42), (1, 2.02), (1, 4.45), (-1, 2.2), (-1, .02))]


def easy_chair(bm):
    """A soft low chair, facing -Y: bent composite sides, a sprung seat and back between them."""
    for s in (1, -1):                            # one long bend: front leg, arm, back leg
        line = smooth([(-.335, .0), (-.330, .30), (-.318, .52), (-.285, .600), (-.215, .628), (-.05, .632), (.14, .618), (.235, .585), (.290, .50), (.335, .28), (.375, .0)], 4)
        rows = []
        for i, q in enumerate(line):
            a, b = line[max(i - 1, 0)], line[min(i + 1, len(line) - 1)]
            t = Vector((0, b[0] - a[0], b[1] - a[1])).normalized()
            up = Vector((0, -t.z, t.y))
            arm = ease(.45, .60, q[1])
            w, h = .017 + .012 * arm, .015 - .002 * arm
            rows.append([Vector((s * .335, q[0], q[1])) + X * (w * math.copysign(abs(math.cos(c)) ** .7, math.cos(c))) + up * (h * math.copysign(abs(math.sin(c)) ** .7, math.sin(c))) for c in np.linspace(0, math.tau, 16, endpoint=False)])
        loft(bm, rows, EDGE)
        for y in (-.335, .375):
            revolve(bm, [(.0, -.0005), (.020, -.0005), (.020, .006), (.018, .008)], DARK, T3(s * .335, y), 20, closed=False)
    for y, z in ((-.300, .335), (.285, .300)):   # cross bars under the seat
        sweep(bm, [(x, y, z) for x in (-.325, .325)], .011, BRONZE, 16)
        for s in (1, -1):
            revolve(bm, [(.017, 0), (.017, .004), (.013, .007), (0, .007)], BRONZE, facing((s * .3185, y, z), -X * s), 20, closed=False)
    pan = Matrix.Rotation(math.radians(-4), 4, "X")
    slab(bm, T3(0, -.01, .345) @ pan, .60, .62, .022, EDGE, .05, edge=.007)
    back = T3(0, .245, .40) @ Matrix.Rotation(math.radians(74), 4, "X")
    slab(bm, back @ T3(0, .30, -.075), .58, .62, .018, EDGE, .10, edge=.006)
    for s in (1, -1):                            # the back is held by the same bars that join the arms
        sweep(bm, smooth([(s * .270, .285, .300), (s * .270, .345, .40), (s * .270, .40, .56), (s * .270, .43, .68)], 5), .009, BRONZE, 14)
    block = lambda m, w, l, h, k: cushion(bm, m, w, l, h, CLOTH, .01, k, 20, 19, .27, CLOTH)     # noqa: E731
    block(T3(0, -.030, .350) @ pan, .60, .62, .130, 1)
    block(back @ T3(0, .335, -.074), .58, .58, .125, 5)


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
bed(bm, T3(*TB), .78, 2.12, TOP, True)
soften(bm, 0)
cushion(bm, T3(*(TB + Vector((0, .84, TOP - .004)))), .46, .28, .075, LINEN, .03, 4)
P = [[TB + Vector((x, -.98 + y, TOP + .008 + .0016 * ripple(x * 4, y * 3))) for x in np.linspace(-.24, .24, 14)] for y in np.linspace(0, .22, 8)]      # folded cover at the feet
for k in range(4):
    cloth(bm, [[q + Z * (.0145 * k + .002) + X * .003 * math.sin(k * 5) for q in row] for row in P], .013, BLANKET, .8)
for s in (1, -1):                                # tracks for the scanner, let into the floor plate
    f = T3(*TB) @ T3(s * .70)
    sect = [(-.105, -.001), (-.100, .010), (-.078, .020), (-.066, .060), (-.060, .070), (-.050, .074), (.050, .074), (.060, .070), (.066, .060), (.078, .020), (.100, .010), (.105, -.001)]
    loft(bm, [[f @ Vector((x * k, y, z * k)) for x, z in sect] for y, k in ((-1.50, .90), (-1.49, 1), (1.49, 1), (1.50, .90))], PEARL)
    soften(bm, .002)
    for x in (-.030, .030):                      # two bright running rails with a cable slot between them
        loft(bm, [[f @ Vector((x + dx, y, z)) for dx, z in ((-.009, .072), (-.009, .083), (-.006, .086), (.006, .086), (.009, .083), (.009, .072))] for y in (-1.44, 1.44)], BRONZE)
    box(bm, f @ T3(0, 0, .0735), (.028, 2.86, .003), DARK)
    for y in (-1.455, 1.455):                    # rubber stops
        rounded(bm, f @ T3(0, y, .090), (.092, .026, .034), DARK, .007)
    for y in np.linspace(-1.3, 1.3, 5):
        for q in (1, -1):
            fastener(bm, f @ T3(q * .089, y, .0135) @ Matrix.Rotation(q * .42, 4, "Y"), .0062)
finish(bm, "TreatmentBed")
p0, p1 = TB + Vector((0, 1.22, 0)), TB + Vector((0, -1.22, 0))
scan = pivot("Scanner", p0)
half = [(.700, z) for z in np.linspace(.20, .84, 12)] + [(.72 * math.cos(a) * (1 - .0278 * (1 - min(1, a / .3))), .90 + .80 * math.sin(a)) for a in np.linspace(.02, math.pi / 2, 30)]
path = half + [(-x, z) for x, z in half[-2::-1]]
LEN = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(np.array(path), axis=0).T))])
cuts = [.40, LEN[-1] * .315, LEN[-1] * .5 - .17, LEN[-1] * .5 + .17, LEN[-1] * .685, LEN[-1] - .40]      # joints between its covers
fine = sorted({*LEN, *(c + d for c in cuts for d in (-.0035, -.003, .003, .0035))})
O_OUT = [(.050, -.128), (.070, -.120), (.084, -.100), (.090, -.070), (.090, .070), (.084, .100), (.070, .120), (.050, .128)]      # how far out, and along the bed
SECT = O_OUT + [(-.030, .110), (-.046, .100), (-.052, .086), (-.052, .062), (-.040, .055), (-.040, -.055), (-.052, -.062), (-.052, -.086), (-.046, -.100), (-.030, -.110)]


def arch(d):
    """Middle of the arch and its outward direction, d meters along it."""
    c = Vector((float(np.interp(d, LEN, [q[0] for q in path])), 0, float(np.interp(d, LEN, [q[1] for q in path]))))
    a, b = (Vector((float(np.interp(d + e, LEN, [q[0] for q in path])), 0, float(np.interp(d + e, LEN, [q[1] for q in path])))) for e in (-.03, .03))
    t = (b - a).normalized()
    return c, Vector((t.z, 0, -t.x))


b = bmesh.new()
rows = []
for d in fine:
    c, o = arch(d)
    k = .985 if any(abs(d - q) < .0032 for q in cuts) else 1
    rows.append([c + o * p * k + Y * q * k for p, q in SECT])
joint = lambda i: any(abs((fine[i] + fine[i + 1]) / 2 - q) < .003 for q in cuts)     # noqa: E731
loft(b, rows, lambda i, k: DARK if joint(i) or 10 < k < 14 else PEARL)
soften(b, 0)
for s in (1, -1):                                # carriages that ride on the tracks
    f = T3(s * .70, 0, 0)
    rounded(b, f @ T3(0, 0, .155), (.158, .46, .118), PEARL, .022, 4)
    rounded(b, f @ T3(0, 0, .100), (.128, .43, .020), DARK, .004, 1)
    for y in (-.19, .19):
        tube(b, f @ Vector((-.052, y, .110)), f @ Vector((.052, y, .110)), .023, .023, SHADE, 24)
        for q in (.055, -.055):
            fastener(b, f @ T3(q, y, .2140), .0068)
    side = facing(f @ Vector((s * .079, 0, .158)), X * s)
    vent(b, flat_at(side @ T3(-.09, -.026)), .18, .052, 4)
    for face_ in (1, -1):                        # grab handles, front and back, to push it by hand if the drive fails
        g = facing(Vector((s * .715, face_ * .126, .86)), Y * face_)
        pull(b, g @ Matrix.Rotation(math.pi / 2, 4, "Z"), .20, .0085, .040)
side = facing(Vector((.7905, 0, 1.03)), X)       # its own small screen on the outside, where whoever stands there can stop it
rounded(b, side @ T3(0, 0, .0035), (.150, .256, .014), PEARL, .006, 3)
middle(b, side @ T3(0, 0, .0105), .1155, .22, "sliders", r=.012, rim=.006, high=.005)
button(b, side @ T3(0, -.165, .0), .017, BRONZE)
for d in np.linspace(cuts[1], cuts[4], 9):       # small lights along both edges show where the scan has got to
    c, o = arch(d)
    for q in (1, -1):
        revolve(b, [(.0085, -.001), (.0085, .0016), (.0068, .0026), (.0055, .0014), (0, .0020)], [SHADE, SHADE, SHADE, LIT], Matrix.Translation(c + o * .0905 + Y * q * .052) @ o.to_track_quat("Z", "Y").to_matrix().to_4x4(), 18, closed=False)
finish(b, "Scanner_Arch", scan)
b = bmesh.new()
rows = []
for d in np.linspace(.62, LEN[-1] - .62, 60):
    c, o = arch(d)
    rows.append([c - o * (.0405 + e) + Y * w for w, e in ((-.024, -.002), (-.022, .003), (-.016, .005), (.016, .005), (.022, .003), (.024, -.002))])
loft(b, rows, FIELD)
finish(b, "Scanner_Light", scan)
clip("Scanner_Sweep", scan, "location", [(1, tuple(p0)), (10, tuple(p0)), (100, tuple(p1)), (115, tuple(p1)), (170, tuple(p0))])


def standing_screen(bm, foot, high, turn, tilt, w, k, tray=False):
    """A screen on a post that is bolted to the floor. turn: where it faces, in degrees; tilt: how far it leans back."""
    h = w / PICTURE[k]
    d = Vector((math.cos(math.radians(turn)), math.sin(math.radians(turn)), 0))
    f = T3(*foot)
    revolve(bm, [(.19, -.001), (.19, .010), (.184, .016), (.165, .020), (.075, .028), (.050, .040), (.040, .065), (.036, .10)], DARK, f, 64, closed=False)
    for a in range(6):
        fastener(bm, f @ T3(.145 * math.cos(math.tau * a / 6), .145 * math.sin(math.tau * a / 6), .0205), .0085)
    revolve(bm, [(.034, .09), (.034, high * .56), (.037, high * .56 + .004), (.037, high * .56 + .034), (.034, high * .56 + .038), (.026, high * .56 + .040), (.026, high - .03)], [SHADE, BRONZE, BRONZE, BRONZE, BRONZE, SHADE], f, 40, closed=False)
    knob(bm, facing(Vector(foot) + d * .036 + Z * (high * .56 + .019), d), .014, .022)
    hinge = Vector(foot) + Z * high
    across = Vector((-d.y, d.x, 0))
    tube(bm, hinge - across * .055 - Z * .02, hinge + across * .055 - Z * .02, .024, .024, SHADE, 28)
    for q in (1, -1):
        revolve(bm, [(.026, 0), (.026, .005), (.021, .009), (0, .009)], BRONZE, facing(hinge + across * q * .055 - Z * .02, across * q), 28, closed=False)
    m = facing(hinge + d * .065 + Z * .02, (d + Z * math.tan(math.radians(tilt))))
    rounded(bm, m @ T3(0, 0, -.052), (.13, .13, .05), SHADE, .012)
    slab(bm, m, w + .050, h + .050, .034, PEARL, .030, edge=.011, back=True)
    soften(bm, 0)
    middle(bm, m, w, h, k, r=.014, rim=.010, high=.006)
    vent(bm, flat_at(m @ T3(.11, -h * .30, -.034) @ Matrix.Rotation(math.pi, 4, "Y") @ T3(.0, 0)), .22, .07, 4)
    for q in (1, -1):                            # handles to turn it by
        pull(bm, facing(m @ Vector((q * (w / 2 + .025), 0, -.017)), m.to_3x3() @ (X * q), m.to_3x3() @ Z), .16, .0070, .032)
    if tray:                                     # touch controls at the height of the hands
        g = facing(Vector(foot) + d * .17 + Z * (high - .235), (Z + d * .30), d * -1)
        slab(bm, g, .40, .20, .022, PEARL, .025, edge=.008)
        soften(bm, 0)
        for x, w_, q in ((-.052, .1824, "keys_medical"), (.110, .0798, "sliders")):
            middle(bm, g @ T3(x, 0), w_, .152, q, r=.010, rim=.007, high=.004)
        rounded(bm, Vector(foot) + d * .055 + Z * (high - .262), (.075, .075, .050), SHADE, .012)
    sweep(bm, smooth([hinge - d * .05 - Z * .005, hinge - d * .085 - Z * .06, hinge - d * .055 - Z * .19, hinge - d * .031 - Z * .26, Vector(foot) - d * .033 + Z * (high * .45), Vector(foot) - d * .044 + Z * .10], 5), .0052, DARK, 10)      # its cable


def care_lamp(bm, c, r, top_z):
    """A treatment lamp on a jointed arm: eight lenses throw no shadow of the hands, and the grip in the middle can be cleaned."""
    root_ = c + Vector((.5, .3, 0))
    root_.z = top_z
    f = T3(*root_)
    down = Matrix.Rotation(math.pi, 4, "X")
    revolve(bm, [(.13, -.004), (.13, .012), (.122, .022), (.070, .034), (.050, .050), (.042, .075), (.040, .12)], PEARL, f @ down, 56, closed=False)
    for a in range(6):
        fastener(bm, f @ down @ T3(.106 * math.cos(math.tau * a / 6), .106 * math.sin(math.tau * a / 6), .0235), .0075)
    elbow = Vector((root_.x, root_.y, c.z + .48))
    tube(bm, root_ - Z * .10, elbow + Z * .04, .036, .036, PEARL, 36)
    flat = Vector((c.x - elbow.x, c.y - elbow.y, 0))
    out = flat.normalized()
    side_ = Vector((-out.y, out.x, 0))
    revolve(bm, [(0, .052), (.044, .052), (.050, .046), (.050, -.046), (.044, -.052), (0, -.052)], SHADE, T3(*elbow), 48, closed=False)
    revolve(bm, [(.0515, -.006), (.0515, .006)], BRONZE, T3(*elbow), 48, closed=False)
    wrist = c + out * .02 + Z * .21
    arm_ = smooth([elbow + out * .035, elbow + out * .12, elbow.lerp(wrist, .55) + Z * .035, wrist + Z * .04 - out * .06, wrist + Z * .015], 7)
    rows = []
    for i, p in enumerate(arm_):
        p, t = Vector(p), Vector(np.array(arm_[min(i + 1, len(arm_) - 1)]) - np.array(arm_[max(i - 1, 0)])).normalized()
        up, k = side_.cross(t), 1 - .30 * i / len(arm_)
        rows.append([p + side_ * (.026 * k * math.copysign(abs(math.cos(a)) ** .7, math.cos(a))) + up * (.034 * k * math.copysign(abs(math.sin(a)) ** .7, math.sin(a))) for a in np.linspace(0, math.tau, 24, endpoint=False)])
    loft(bm, rows, PEARL)
    revolve(bm, [(0, .045), (.028, .045), (.034, .038), (.034, -.030), (.030, -.036), (.024, -.15)], [SHADE, SHADE, SHADE, SHADE, BRONZE], T3(*wrist), 36, closed=False)
    f = T3(*c)
    revolve(bm, [(.024, .080), (.045, .076), (r * .45, .066), (r * .80, .048), (r * .95, .030), (r, .012), (r, -.004)], PEARL, f, 96, closed=False)
    revolve(bm, [(r, -.004), (r + .004, -.006), (r + .004, -.016), (r - .002, -.020), (r - .012, -.020), (r - .016, -.015)], BRONZE, f, 96, closed=False)
    holes = []
    ro = r * .185
    spots_ = [(r * .67 * math.cos(math.tau * k / 8 + .2), r * .67 * math.sin(math.tau * k / 8 + .2)) for k in range(8)]
    face_ = f @ down
    for x, y in spots_:
        holes.append([(x + ro * math.cos(a), y + ro * math.sin(a)) for a in np.linspace(0, math.tau, 24, endpoint=False)])
    holes.append([(.034 * math.cos(a), .034 * math.sin(a)) for a in np.linspace(0, math.tau, 24, endpoint=False)])
    field(bm, flat_at(face_), [((r - .015) * math.cos(a), (r - .015) * math.sin(a)) for a in np.linspace(0, math.tau, 96, endpoint=False)], DARK, .015, holes, .5)
    for x, y in spots_:                          # each lens lies in its own polished cup
        g = face_ @ T3(x, y, .015)
        revolve(bm, [(ro + .001, -.001), (ro + .0005, .002), (ro - .003, .002), (ro - .010, -.012), (ro - .014, -.020)], SHADE, g, 24, closed=False, exact=True)
        revolve(bm, [(ro - .013, -.020), (ro * .5, -.008), (0, -.004)], LIT, g, 24, closed=False, exact=True)
    revolve(bm, [(.034, .013), (.032, .020), (.022, .024), (.0185, .030), (.0195, .090), (.0215, .100), (.018, .112), (0, .115)], [SHADE, SHADE, PALE, PALE, PALE, PALE, PALE], face_, 32, closed=False)
    for a in (.9, .9 + math.pi):                 # and two handles on the rim
        g = f @ Matrix.Rotation(a, 4, "Z")
        sweep(bm, smooth([g @ Vector(q) for q in ((r - .004, -.075, .008), (r + .030, -.070, .008), (r + .046, -.045, .008), (r + .046, .045, .008), (r + .030, .070, .008), (r - .004, .075, .008))], 5), .0075, PALE, 14)


bm = bmesh.new()
S = TB + Vector((-1.35, .55, 0))
standing_screen(bm, S, 1.33, -10, 14, .76, "body", tray=True)
care_lamp(bm, TB + Vector((.95, .25, 2.22)), .30, 3.225)
care_lamp(bm, Vector((-5.75, -3.85, 2.25)), .34, CARE_Z)
finish(bm, "LampsAndReadings")

# ================================================================ wide low bed for visitors of other shapes
VB = Vector((3.35, -4.75, 0))
bm = bmesh.new()
S2 = squircle(96, 4)
out_ = lambda w, l, z: [VB + Vector((w / 2 * p, l / 2 * q, z)) for p, q in S2]     # noqa: E731
loft(bm, [out_(1.96, 1.36, -.002), out_(1.96, 1.36, .085), out_(1.98, 1.38, .092)], DARK)
loft(bm, [out_(2.02, 1.42, .080), out_(2.14, 1.54, .086), out_(2.24, 1.64, .104), out_(2.32, 1.72, .140), out_(2.36, 1.76, .190), out_(2.37, 1.77, .225), out_(2.36, 1.76, .232)], PEARL)
loft(bm, [out_(1.985, 1.385, .0855), out_(2.015, 1.415, .0855), out_(2.015, 1.415, .0795), out_(1.985, 1.385, .0795)], LIT, cap=False)       # a line of light under it, to find it by at night
loft(bm, [out_(w, w - .6, z) for w, z in ((2.36, .228), (2.410, .228), (2.428, .234), (2.436, .246), (2.436, .268), (2.428, .280), (2.410, .286), (2.340, .286))], EDGE, cap=False)
rows = []                                        # a shallow hollow that holds any shape; stitched rings and spokes keep the filling in place
E_ = [(2.330, .278), (2.352, .290), (2.362, .312), (2.360, .345), (2.346, .376), (2.316, .402), (2.270, .420), (2.200, .430), (2.120, .432)]
for w, z in E_:
    rows.append(out_(w, w - .6, z))
for t in np.linspace(0, 1, 31)[1:-1]:
    w, l = 2.12 * (1 - t) + .10 * t, 1.52 * (1 - t) + .06 * t
    z = .432 - .055 * ease(0, .75, t)
    stitch = max(0, 1 - abs(((t * 5) % 1) - .5) / .10) if t < .93 else 0
    rows.append([VB + Vector((w / 2 * p, l / 2 * q, z - .011 * stitch - .010 * (1 - stitch) * (max(0, 1 - abs(((i / 96 * 16) % 1) - .5) / .09) if .03 < t < .90 else 0))) for i, (p, q) in enumerate(S2)])
loft(bm, rows, LINEN, uv=False)
soften(bm, 0)
for k in range(3):                               # loose cushions of three sizes
    cushion(bm, T3(*(VB + Vector((-.74 + k * .62, .56 - .04 * abs(k - 1), .405)))) @ Matrix.Rotation((.22, -.08, -.30)[k], 4, "Z") @ Matrix.Rotation(-.22, 4, "X"), (.56, .50, .44)[k], (.38, .36, .34)[k], (.16, .15, .15)[k], (BLANKET, CLOTH, BLANKET)[k], .06, k)
V2 = VB + Vector((1.45, .5, 0))
standing_screen(bm, V2, 1.10, 110, 18, .34, "room")
finish(bm, "VisitorBed")
empty("Bed_Visitor", VB + Z * .40, (0, -1, 0))
empty("Bed_Treatment", TB + Z * TOP, (0, -1, 0))

# ================================================================ closed care room, for surgery or isolation
corner = [(CX, CY - .55), (CX - .05, CY - .28), (CX - .20, CY - .10), (CX - .50, CY)]
bm, gl = bmesh.new(), bmesh.new()
bend_ = [(CX - .50 + .50 * math.cos(a), CY - .50 + .50 * math.sin(a)) for a in np.linspace(0, math.pi / 2, 21)]


def run(line, stations, solid_=()):
    """A partition along a line of points: closed panels below and above, glass in rubber between them. stations: distances where posts stand;
    solid_: spans between two stations that are closed all the way up."""
    L = np.concatenate([[0], np.cumsum([math.dist(p, q) for p, q in zip(line, line[1:])])])
    xy = np.array(line)

    def at(d, o, z):
        e = .004
        p = Vector((np.interp(d, L, xy[:, 0]), np.interp(d, L, xy[:, 1]), 0))
        a, b = (Vector((np.interp(min(max(d + q, 0), L[-1]), L, xy[:, 0]), np.interp(min(max(d + q, 0), L[-1]), L, xy[:, 1]), 0)) for q in (-e, e))
        t = (b - a).normalized()
        return p + Vector((-t.y, t.x, 0)) * o + Z * z

    def bar(a, b, sect, mat, into=None):
        ds = sorted({a, b, *(q for q in L if a < q < b)})
        loft(into or bm, [[at(d, o, z) for o, z in sect] for d in ds], mat)

    ring = lambda w, z0, z1: ((-w, z0), (w, z0), (w, z1), (-w, z1))     # noqa: E731
    end = L[-1]
    bar(0, end, ring(.058, -.01, 1.0), DARK)
    bar(0, end, ring(.058, 2.18, 3.30), DARK)
    for a, b in zip(stations, stations[1:]):
        a, b, full = a + .002, b - .002, any(abs(a - q) < .01 for q in solid_)
        bar(a, b, ring(.070, .075, .880), BLUE)
        bar(a, b, ring(.070, .884, 1.000), PALE)
        if full:
            bar(a, b, ring(.070, 1.004, 2.196), PALE)
        else:
            bar(a, b, ((-.030, 1.03), (.030, 1.03), (.030, 1.058), (.012, 1.066), (-.012, 1.066), (-.030, 1.058)), DARK)
            bar(a, b, ((-.030, 2.19), (-.030, 2.160), (-.012, 2.152), (.012, 2.152), (.030, 2.160), (.030, 2.19)), DARK)
            bar(a, b, ring(.007, 1.05, 2.17), GLASS, gl)
        cut = [a, (a + b) / 2, b] if b - a > 1 else [a, b]
        for c, d in zip(cut, cut[1:]):
            bar(c + .0015 * (c > a), d - .0015 * (d < b), ring(.074, 2.200, 2.640), PALE)
            bar(c + .0015 * (c > a), d - .0015 * (d < b), ring(.074, 2.644, 3.30), PALE)
    soften(bm, .003)
    bar(0, end, ((-.066, -.01), (.066, -.01), (.082, 0), (.080, .012), (.077, .070), (.066, .078), (-.066, .078), (-.077, .070), (-.080, .012), (-.082, 0)), DARK)
    bar(0, end, [(.086 * math.copysign(abs(math.cos(q)) ** .55, math.cos(q)), 1.022 + .022 * math.copysign(abs(math.sin(q)) ** .55, math.sin(q))) for q in np.linspace(0, math.tau, 24, endpoint=False)], EDGE)      # a rail to lean on
    bar(0, end, ((-.078, 2.176), (.078, 2.176), (.081, 2.180), (.081, 2.196), (.078, 2.200), (-.078, 2.200), (-.081, 2.196), (-.081, 2.180)), BRONZE)
    soften(bm, 0)
    for a, b in zip(stations, stations[1:]):
        if b - a > .3:
            for d in (a + .05, b - .05):
                for z in (.13, .83, 2.26, 2.58):
                    for s in (1, -1):
                        w = .0704 if z < 2 else .0744
                        n = (at(d, s, z) - at(d, 0, z)).normalized()
                        fastener(bm, facing(at(d, s * w, z), n), .0065)
    for d in stations[1:-1]:                     # slim posts
        n = (at(d, 1, 0) - at(d, 0, 0)).normalized()
        f = facing(at(d, 0, 1.61), n)
        rounded(bm, f, (.046, 1.14, .100), SHADE, .010)
    return at


run([(CX, -6.44), (CX, D0)], [0, .90, 1.87, 2.89])
line_ = [(CX, D1), (CX, D1 + .34)] + bend_ + [(-7.95, CY)]
L_ = np.concatenate([[0], np.cumsum([math.dist(p, q) for p, q in zip(line_, line_[1:])])])
run(line_, [0, .34, float(L_[23]) + .04, float(L_[23]) + 1.32, float(L_[23]) + 2.60, float(L_[-1])], (0,))
mid_d = (D0 + D1) / 2
for y in (D0 + .02, D1 - .02):                   # door frame, the same bronze as the ward's own door
    rounded(bm, (CX, y, 1.08), (.176, .058, 2.17), BRONZE, .014, 4)
rounded(bm, (CX, mid_d, D_H + .045), (.176, D1 - D0 + .018, .058), BRONZE, .014, 4)
rounded(bm, (CX, mid_d, 2.69), (.148, D1 - D0 + .04, 1.02), PALE, .004, 1)
rounded(bm, (CX, mid_d, .000), (.150, D1 - D0 - .02, .014), BRONZE, .003, 2)
rounded(bm, (CX + .150, -3.57, D_H + .085), (.094, 2.62, .070), SHADE, .014, 3)       # the track that the door hangs from
for y in (-4.7, -4.1, -3.5, -2.9, -2.4):
    fastener(bm, facing((CX + .1972, y, D_H + .085), X), .0075)
for s in (1, -1):                                # beside the door on both sides: a touch screen, and a button that works without it
    f = facing((CX + s * .0705, D1 + .19, 1.32), X * s)
    slab(bm, f @ T3(0, 0, .016), .190, .345, .018, PEARL, .022, edge=.006, back=False)
    middle(bm, f @ T3(0, .040, .0165), .1435, .205, "door", rim=.005, high=.004)
    button(bm, f @ T3(0, -.118, .0165), .016, LIT)
    f = facing((CX + s * .0705, D1 + .19, 2.02), X * s)
    slab(bm, f @ T3(0, 0, .010), .20, .046, .012, DARK, .020, edge=.004, back=False)
    slab(bm, f @ T3(0, 0, .014), .17, .020, .006, LIT, .009, edge=.002, back=False)
f = facing((CX - .50 + .50 * math.cos(.785) + .0745 * .707, CY - .50 + .50 * math.sin(.785) + .0745 * .707, 2.42), (1, 1, 0))      # on the corner, seen from the desk: the room's name over a light that says it is in use
slab(bm, f @ T3(0, 0, .030), .46, .19, .086, PEARL, .030, edge=.008, back=False)
label(bm, f @ T3(0, .022, .0305), 2, .38, .094)
slab(bm, f @ T3(0, -.062, .034), .36, .020, .008, LIT, .009, edge=.002, back=False)
side = lambda x, z, w, h, o: flat_at(facing((x, CY + o, z), Y) @ T3(-w / 2, -h / 2))     # noqa: E731
slats(bm, side(-5.72, 2.42, 3.5, .36, .0745), 3.5, .36, 2)         # the long side towards the ward: slats against echo, clean air out below, a way in to the pipes
vent(bm, side(-4.45, .30, .80, .13, .0705), .80, .13, 6)
plate(bm, side(-6.35, .46, .56, .40, .0705), .56, .40, BLUE)
finish(bm, "CareRoom_Walls")
finish(gl, "CareRoom_Glass")
shut = (CX + .15, mid_d, 0)
p = pivot("Door_02", shut)
b = bmesh.new()
W2 = D1 - D0
hole = flat_ring(.66, .86, .07, x=.03, y=1.46)
f = facing((.030, 0, 0), X)                      # X of the frame runs along +Y, and the leaf slides towards -Y
slab(b, f @ T3(0, 1.07), W2 + .10, D_H - .04, .060, PALE, .015, [[(x, y - 1.07) for x, y in hole]], .005)
for s in (1, -1):
    g = f if s > 0 else facing((-.030, 0, 0), -X)
    x0 = .03 * s
    loft(b, [[g @ Vector((*q, z)) for q in flat_ring(.66, .86, .07, k, x=x0, y=1.46)] for k, z in ((-.030, -.030), (-.030, .003), (-.026, .007), (.012, .007), (.016, .003), (.016, -.004))], SHADE, cap=False)
    for y in (.38, .42, .46):
        box(b, g @ T3(0, y, .001), (W2 - .22, .020, .007), BLUE, .002)
    for y in (.20, .72, 2.00):
        box(b, g @ T3(0, y, .0005), (W2 - .18, .012, .005), SHADE, .001)
    for q in (1, -1):
        for y in (.09, 1.98):
            fastener(b, g @ T3(q * (W2 / 2 - .01), y, 0), .0065)
gb = bmesh.new()
g = f @ T3(-.50, 1.02)                           # a sunk grip on both faces, so that the leaf can pass the wall
for m_, d_ in ((g, 1), (facing((-.030, -.50, 1.02), -X), -1)):
    framed(b, flat_at(m_ @ T3(-.030, -.13, -.0005)), .060, .26, r=.028, rim=.008, high=.005, fill=DARK, bend=1, mat=BRONZE)
    tube(b, m_ @ Vector((0, -.115, .006)), m_ @ Vector((0, .115, .006)), .0065, .0065, BRONZE, 14)
field(gb, flat_at(f), flat_ring(.66, .86, .07, -.004, x=.03, y=1.46), GLASS, -.030)
me = bpy.data.meshes.new("pane")
gb.to_mesh(me)
gb.free()
b.from_mesh(me)
bpy.data.meshes.remove(me)
finish(b, "Door_02_Leaf", p)
solid("Collision_Door_02", (0, 0, D_H / 2), (.10, W2, D_H), p)
clip("Door_02_Open", p, "location", [(1, shut), (24, (shut[0], shut[1] - W2 - .02, 0))])

SB = Vector((-5.75, -4.15, 0))
bm = bmesh.new()
bed(bm, T3(*SB), .80, 2.10, .84, True)
soften(bm, 0)
cushion(bm, T3(*(SB + Vector((0, .84, .836)))), .46, .28, .075, LINEN, .03, 6)
empty("Bed_07", SB + Z * .84, (0, -1, 0))
sheet_ = [[SB + Vector((x, y, .848 + .0025 * (1 + ripple(x * 3, y * 2, 5)))) if abs(x) < .375 else SB + Vector((math.copysign(.375 + .032 * math.sin(min(1, (abs(x) - .375) / .05) * 1.57) + (abs(x) - .375) * .10 * (1 + .8 * math.sin(y * 16)), x), y, .848 - .032 * (1 - math.cos(min(1, (abs(x) - .375) / .05) * 1.57)) - max(0, abs(x) - .425)))
           for x in np.concatenate([-np.linspace(.56, .385, 8), np.linspace(-.37, .37, 18), np.linspace(.385, .56, 8)])] for y in np.linspace(-1.0, .15, 25)]
cloth(bm, sheet_, .006, BLANKET)


def helping_arm(bm, h, s):
    """A steady hand on the ceiling, folded up: drums turn it, covers hide its drives, and at its end sit a light and a fine gripper."""
    down = Matrix.Rotation(math.pi, 4, "X")
    f = T3(*h)
    revolve(bm, [(.15, -.004), (.15, .012), (.142, .022), (.108, .030), (.094, .050), (.090, .115), (.084, .122), (0, .122)], PEARL, f @ down, 60, closed=False)
    revolve(bm, [(.0925, .070), (.0935, .072), (.0925, .084), (.0905, .086)], BRONZE, f @ down, 60, closed=False)
    for a in range(8):
        fastener(bm, f @ down @ T3(.126 * math.cos(math.tau * a / 8), .126 * math.sin(math.tau * a / 8), .0255), .0075)
    a, e, w = h - Z * .175, h + Vector((s * .12, -.38, -.335)), h + Vector((-s * .10, .04, -.47))

    def drum(p, axis, r, l):
        g = facing(p, axis, Vector((.3, .2, 1)))
        revolve(bm, [(0, l), (r * .80, l), (r * .92, l - .003), (r, l - .012), (r, .004), (r - .004, .002), (r - .004, -.002), (r, -.004), (r, .012 - l), (r * .92, .003 - l), (r * .80, -l), (0, -l)], [SHADE, SHADE, PEARL, PEARL, DARK, DARK, DARK, PEARL, PEARL, SHADE, SHADE], g, 44, closed=False)
        for q in (1, -1):
            revolve(bm, [(r * .52, l - .001), (r * .52, l + .003), (r * .44, l + .006), (0, l + .006)], BRONZE, g if q > 0 else g @ down, 32, closed=False)

    def link(p, q, r0, r1, axis):
        t = (q - p).normalized()
        o = axis.cross(t).normalized()
        rows = []
        for k in np.linspace(0, 1, 15):
            r = (r0 + (r1 - r0) * k) * (1 - .16 * math.sin(math.pi * k))
            c = p.lerp(q, k)
            rows.append([c + axis * (r * .78 * math.copysign(abs(math.cos(a)) ** .75, math.cos(a))) + o * (r * math.copysign(abs(math.sin(a)) ** .75, math.sin(a))) for a in np.linspace(0, math.tau, 28, endpoint=False)])
        loft(bm, rows, PEARL)
        for k in (.30, .70):                     # joints between its covers
            r = (r0 + (r1 - r0) * k) * (1 - .16 * math.sin(math.pi * k)) + .0012
            c = p.lerp(q, k)
            loft(bm, [[c + t * d + axis * (r * .78 * math.copysign(abs(math.cos(a)) ** .75, math.cos(a))) + o * (r * math.copysign(abs(math.sin(a)) ** .75, math.sin(a))) for a in np.linspace(0, math.tau, 28, endpoint=False)] for d in (-.004, .004)], BRONZE, cap=False)

    ax = (e - a).cross(Z).normalized()
    drum(a, ax, .062, .074)
    link(a, e, .050, .042, ax)
    ax2 = (w - e).cross(Z).normalized()
    drum(e, ax2, .054, .064)
    link(e, w, .042, .032, ax2)
    drum(w, ax2, .040, .046)
    n = (Vector((-s * .25, .05, -1))).normalized()
    g = facing(w + n * .035, n, Y)
    revolve(bm, [(.028, 0), (.028, .030), (.038, .036), (.040, .044), (.040, .062), (.037, .066), (.030, .066), (.029, .063)], [SHADE, SHADE, PEARL, PEARL, PEARL, PEARL, DARK], g, 40, closed=False)
    revolve(bm, [(.029, .063), (.020, .0645), (.019, .063)], LIT, g, 40, closed=False)
    revolve(bm, [(.019, .062), (.017, .085), (.012, .092), (0, .092)], SHADE, g, 32, closed=False)
    for k in range(3):
        q = g @ Matrix.Rotation(math.tau * k / 3, 4, "Z")
        sweep(bm, smooth([q @ Vector(v) for v in ((.010, 0, .084), (.022, 0, .102), (.020, 0, .124), (.006, 0, .146), (.003, 0, .160))], 4), lambda t: .0045 - .0026 * t, BRONZE, 10)
    slack = [a + ax * .080, a.lerp(e, .3) + ax * .075 - Z * .035, a.lerp(e, .75) + ax * .072 - Z * .03, e + ax2 * .080 - Z * .03, e.lerp(w, .4) + ax2 * .055 - Z * .045, w + ax2 * .045]
    sweep(bm, smooth(slack, 6), .0065, DARK, 10)


for s in (1, -1):
    helping_arm(bm, Vector((SB.x + s * .95, SB.y - .1, CARE_Z)), s)


def fronts(bm, m, w, n, high, base=.095, kinds=("drawers", "door"), k0=0):
    """Cupboards under a counter. m: middle of the foot of their fronts, X along them, -Y into the room."""
    step = w / n
    for k in range(n):
        x, kind = -w / 2 + (k + .5) * step, kinds[k % len(kinds)]
        cells = [(base + .004, .30), (base + .308, .24), (base + .552, high - base - .558)] if kind == "drawers" else [(base + .004, high - base - .010)]
        for j, (z, h) in enumerate(cells):
            f = facing(m @ Vector((x, -.020, z + h / 2)), m.to_3x3() @ -Y)
            slab(bm, f, step - .006, h - .006, .020, PALE, .006, edge=.0028, back=False)
            if kind == "drawers":
                pull(bm, f @ T3(0, h / 2 - .052), .18)
                label(bm, f @ T3(-step / 2 + .080, h / 2 - .050, .0004), k0 + k * 3 + j)
            else:
                pull(bm, f @ T3((step / 2 - .055) * (1 if k % 4 == 1 else -1), h / 2 - .20) @ Matrix.Rotation(math.pi / 2, 4, "Z"), .22)
                label(bm, f @ T3(0, h / 2 - .060, .0004), k0 + k * 3 + 1)


def counter(bm, m, w, n, d=.60, high=.93, basin=None, **kw):
    """A run of cupboards with a hard composite top. basin: where along it a bowl is let in."""
    rounded(bm, m @ T3(0, d / 2 + .001, (high + .055) / 2), (w, d, high - .145), PEARL, .004, 1)
    rounded(bm, m @ T3(0, d / 2 + .04, .048), (w - .06, d - .05, .098), DARK, .004, 1)
    fronts(bm, m, w, n, high - .035, **kw)
    holes = [[(basin + .19 * p, -.005 + .150 * q) for p, q in squircle(48, 2.6)]] if basin is not None else []
    top = m @ T3(0, d / 2 - .012, high)
    slab(bm, top, w + .03, d + .040, .034, EDGE, .018, holes, .010)
    for hole in holes:                           # an undermounted bowl with a drain
        c = np.mean(hole, 0)
        shape = lambda k, z: [top @ Vector((c[0] + (x - c[0]) * k, c[1] + (y - c[1]) * k, z)) for x, y in hole]     # noqa: E731
        loft(bm, [shape(1.03, -.034), shape(1.02, -.040), shape(.99, -.080), shape(.90, -.128), shape(.70, -.148), shape(.30, -.154), shape(.12, -.156)], PALE, cap=False)
        revolve(bm, [(.030, .000), (.028, .003), (.020, .002), (.018, -.006), (0, -.006)], BRONZE, top @ T3(c[0], c[1], -.156), 28, closed=False)
        tap = top @ T3(basin, .235)
        revolve(bm, [(.028, -.001), (.028, .006), (.024, .011), (.017, .014), (.0155, .030)], BRONZE, tap, 32, closed=False)
        sweep(bm, smooth([tap @ Vector(q) for q in ((0, 0, .02), (0, 0, .20), (0, -.015, .275), (0, -.070, .315), (0, -.135, .300), (0, -.160, .245))], 7), .0125, BRONZE, 20)
        revolve(bm, [(.0145, -.012), (.0145, .012), (.011, .014), (0, .012)], SHADE, facing(tap @ Vector((0, -.1615, .240)), -Z, Y), 24, closed=False)
        revolve(bm, [(.0085, -.001), (.0085, .002), (0, .0025)], LIT, facing(tap @ Vector((0, -.0148, .13)), m.to_3x3() @ -Y), 20, closed=False)      # it runs when a hand is near


NC = T3(-7.05, -3.2) @ Matrix.Rotation(math.pi / 2, 4, "Z")
soften(bm, 0)
counter(bm, NC, 2.6, 4, .62, .96, basin=-.80, k0=3)
at = on_wall(1.62, near(-8, -2.80), 1.98, .92, .004)       # readings above the counter, large enough for everyone round the bed
loft(bm, [ring_of(at, 0, 1.98, 0, .92, g, l, .14, m=10) for g, l in ((0, -.01), (0, .072), (-.003, .082), (-.010, .088), (-.036, .088), (-.043, .082), (-.046, .072), (-.046, .034))], EDGE, cap=False)
loft(bm, [ring_of(at, 0, 1.98, 0, .92, g, l, .14, m=10) for g, l in ((-.0465, .034), (-.049, .040))], PALE, cap=False)
field(bm, at, [tuple(q) for q in ring_of(lambda u, v, l: (u, v), 0, 1.98, 0, .92, -.050, 0, .14, m=10)], PALE, .0405, step=.17)
for x, q in ((.10, "heart"), (1.02, "body")):
    framed(bm, sub(at, x, .33, .041), .86, .41, q, bend=9, r=.014, rim=.014, high=.010)
for k in range(6):
    button(bm, spot(at, 1.36 + k * .088, .155, .041), .012, (LIT, PALE, PALE, PALE, BLUE, BRONZE)[k])
vent(bm, sub(at, .14, .105, .041), .50, .10, 5)
for k in range(3):
    coupling(bm, spot(at, .78 + k * .15, .155, .041), (LINEN, BLUE, BRONZE)[k])
for k, (c, w) in enumerate(((BLUE, .24), (PALE, .20), (PALE, .20), (SOFT, .24))):
    case(bm, NC @ T3(.12 + k * .285, .40, .9605) @ Matrix.Rotation((.03, -.05, .02, .06)[k], 4, "Z"), w, .19, .13, c, k * 5)
tray_ = NC @ T3(-.20, .27, .961)
slab(bm, tray_ @ T3(0, 0, .012), .34, .22, .012, SHADE, .02, edge=.004)
for k in range(5):                               # tools laid out on a cloth
    f = tray_ @ T3(-.12 + k * .06, 0, .0175)
    sweep(bm, [f @ Vector((0, y, 0)) for y in np.linspace(-.08, .08, 14)], (lambda t: .0050 - .0022 * t) if k % 2 else (lambda t: .0034 + .0030 * (t > .5)), (BRONZE, PALE, SHADE, PALE, BRONZE)[k], 12)
morning(bm, on_wall(1.70, near(-5.75, -B), 2.10, .84, .004), 2.10, .84, .16, (-1.75, -.38, 2.75, 1.41), (.5,))       # someone may have to stay here for days
P0 = np.array([tuple(wall(u_at(2.88), v)[:2]) for v in ROUND[:-1]])      # the clean-air ceiling: perforated panels, two light panels, a frame
in_ = [tuple(q) for q in P0 if q[0] < CX + .02 and q[1] < CY + .02]
ang = lambda q: math.atan2(q[1] + 4, q[0] + 5.5)     # noqa: E731
lid = sorted([(q[0] * 1.012, q[1] * 1.012) for q in in_] + [(CX, y) for y in np.linspace(-6.2, -1.9, 12)] + [(x, CY) for x in np.linspace(-7.7, -3.7, 12)] + bend_[1:-1], key=ang)
panes = [flat_ring(.34, 1.90, .04, x=x, y=-3.95) for x in (-6.72, -4.62)]
field(bm, lambda u, v, l: Vector((u, v, CARE_Z - l)), lid, CEIL, 0, panes, .5)
for x in (-6.72, -4.62):
    f = facing((x, -3.95, CARE_Z), -Z, Y)
    loft(bm, [[f @ Vector((*q, z)) for q in flat_ring(.34, 1.90, .04, g)] for g, z in ((.016, -.002), (.016, .006), (.012, .010), (-.004, .010), (-.008, .006), (-.012, -.016))], SHADE, cap=False)
    field(bm, flat_at(f), flat_ring(.34, 1.90, .04, -.011), LIT, -.015)
    for y in (-.633, 0, .633):
        box(bm, f @ T3(0, y, -.008), (.32, .012, .016), SHADE, .002)
finish(bm, "CareRoom_Fittings")

# ================================================================ medics' desk
MK, MR = Vector((0, .80, 0)), .72                # the medic stands inside the curve and sees door, ward and treatment bed
bm = bmesh.new()
desk(bm, MK, MR, 90, -78, 78, .10, n=61, sectors=5)
dress(bm, MK, MR, 90, [(-60, 12.1, None, ()), (-30, 12.1, "watches", ()), (0, 12.1, "ward", ("keys_medical", "sliders")), (30, 12.1, "heart", ()), (60, 12.1, None, ())], .10)
duty_kit.armour(bm, MK, MR, 90, -78, 78, .10)
finish(bm, "Console_Medics")
empty("Stand_01", MK + Vector((0, .42, 0)), (0, 1, 0))

# ================================================================ supplies, plants, daylight panel
def wall_cupboards(bm, m, w, n, z0=1.62, z1=2.34, d=.36, k0=0):
    """Cupboards on the wall: closed ones, and lit ones with a glass door that show what they hold. m as in fronts()."""
    step, h = w / n, z1 - z0
    for z, t in ((z0 + .010, .020), (z1 - .010, .020)):
        rounded(bm, m @ T3(0, d / 2, z), (w, d, t), PEARL, .003, 1)
    rounded(bm, m @ T3(0, d - .010, (z0 + z1) / 2), (w, .020, h), PEARL, .003, 1)
    for k in range(n + 1):
        rounded(bm, m @ T3(-w / 2 + k * step + (.009 if k == 0 else -.009 if k == n else 0), d / 2, (z0 + z1) / 2), (.018, d, h), PEARL, .003, 1)
    for k in range(n):
        x = -w / 2 + (k + .5) * step
        f = facing(m @ Vector((x, -.020, (z0 + z1) / 2)), m.to_3x3() @ -Y)
        if k % 2:
            slab(bm, f, step - .006, h - .004, .020, PALE, .006, edge=.0028, back=False)
            label(bm, f @ T3(0, h / 2 - .060, .0004), k0 + k)
            pull(bm, f @ T3((step / 2 - .05) * (1 if k % 4 == 1 else -1), -h / 2 + .17) @ Matrix.Rotation(math.pi / 2, 4, "Z"), .18)
            continue
        ww, hh = step - .006, h - .004           # glass door in a slim bronze frame
        loft(bm, [[f @ Vector((*q, z)) for q in flat_ring(ww, hh, .008, g, n=4)] for g, z in ((-.022, -.018), (-.002, -.018), (0, -.016), (0, -.002), (-.002, 0), (-.020, 0), (-.022, -.002))], BRONZE, ring=True)
        field(bm, flat_at(f), flat_ring(ww, hh, .008, -.021, n=4), CLEAR, -.010)
        revolve(bm, [(.007, -.001), (.006, .012), (.012, .018), (.012, .024), (.009, .027), (0, .027)], BRONZE, f @ T3((ww / 2 - .011) * (1 if k % 4 else -1), -hh / 2 + .16), 24, closed=False)
        shelf = z0 + .02 + h * .46
        rounded(bm, m @ T3(x, d / 2 + .02, shelf), (step - .022, d - .07, .010), EDGE, .002, 1)
        rounded(bm, m @ T3(x, .030, z1 - .026), (step - .10, .020, .008), LIT, .002, 1)
        g = lambda dx, dy, z: m @ Vector((x + dx, dy, z))     # noqa: E731
        if k % 4 == 0:
            for j, dx in enumerate((-.21, -.07, .07, .21)):
                towel(bm, g(dx, .075, z0 + .020 + .064), .062, .24, j)
            for j, dx in enumerate((-.14, 0, .14)):
                towel(bm, g(dx, .075, z0 + .020 + .176), .062, .24, j + 1)
            for j in range(5):
                bottle(bm, g(-.21 + j * .105, .13, shelf + .005), .036, .15 + .03 * (j % 2), (PALE, BLUE, SOFT)[j % 3], n=(k0 + j * 7) % 32)
        else:
            for j, dx in enumerate((-.145, .145)):
                case(bm, m @ T3(x + dx, .16, z0 + .0205), .26, .20, .15, (SOFT, PALE)[j], k0 + j * 3)
                case(bm, m @ T3(x + dx, .16, z0 + .171), .24, .18, .11, (PALE, BLUE)[j], k0 + j * 3 + 9)
            for j in range(4):
                bottle(bm, g(-.20 + j * .13, .14, shelf + .005), .046, .21, (BLUE, PALE, PALE, BRONZE)[j], n=(k0 + j * 5 + 2) % 32)
    strip = m @ T3(0, .06, z0 - .006)
    rounded(bm, strip, (w - .10, .034, .014), SHADE, .003, 2)
    rounded(bm, strip @ T3(0, 0, -.0065), (w - .13, .020, .006), LIT, .002, 1)


bm = bmesh.new()
for s, k0 in ((1, 0), (-1, 13)):
    m = T3(s * 3.65, B - .65)
    counter(bm, m, 3.8, 6, .60, .93, k0=k0)
    wall_cupboards(bm, m @ T3(0, .19), 3.8, 6, k0=k0 + 4)
    at = on_wall(1.02, near(s * 3.65, B), 3.8, .19, .004)
    loft(bm, [[at(u, v, l) for v, l in ((0, -.01), (0, .044), (.184, .044), (.189, .042), (.190, .037), (.190, -.01))] for u in np.linspace(0, 3.8, 21)], PALE)      # splashback, bent along the wall
soften(bm, 0)
top_z = .931
# port side: a bench that tells what is in a sample
f = T3(2.45, B - .37, top_z)
rounded(bm, f @ T3(0, .02, .022), (.62, .42, .030), DARK, .010, 2)
rounded(bm, f @ T3(0, .02, .175), (.60, .40, .275), PEARL, .040, 5)
g = facing(f @ Vector((-.085, -.183, .205)), (0, -1, .05))
middle(bm, g, .359, .171, "find", r=.012, rim=.008, high=.005)
framed(bm, flat_at(facing(f @ Vector((.205, -.1805, .185)), -Y) @ T3(-.065, -.075)), .13, .15, fill=TINT, r=.02, rim=.010, high=.008, bend=1)       # the window of its sample drawer
pull(bm, facing(f @ Vector((.205, -.1805, .080)), -Y), .10)
for k in range(4):
    button(bm, facing(f @ Vector((-.22 + k * .045, -.1805, .080)), -Y), .008, (LIT, PALE, PALE, BLUE)[k])
vent(bm, flat_at(facing(f @ Vector((0, .02, .3125)), Z, Y) @ T3(-.16, -.06)), .32, .12, 7)
rk = T3(3.02, B - .40, top_z)                    # a rack of sample tubes beside it
rounded(bm, rk @ T3(0, 0, .010), (.26, .11, .020), SHADE, .004)
rounded(bm, rk @ T3(0, 0, .062), (.26, .11, .008), SHADE, .003, 2)
for x in (-.122, .122):
    rounded(bm, rk @ T3(x, 0, .036), (.010, .10, .060), SHADE, .003, 2)
for i in range(7):
    for j in range(2):
        if (i * 5 + j * 3) % 8:
            q = rk @ T3(-.099 + i * .033, -.026 + j * .052, .021)
            revolve(bm, [(0, 0), (.007, .001), (.0092, .008), (.0092, .078)], (SOFT, LINEN, SOFT, BRONZE)[(i + j) % 4], q, 14, closed=False)
            revolve(bm, [(.0108, .076), (.0108, .092), (.009, .095), (0, .095)], (BLUE, PALE, BRONZE)[(i + j * 2) % 3], q, 14, closed=False)


def reader(bm, m):
    """A hand scanner, upright in the cradle that charges it: grip, head with a lens, a small screen."""
    rounded(bm, m @ T3(0, 0, .016), (.105, .095, .030), DARK, .010)
    revolve(bm, [(.0050, 0), (.0050, .002), (0, .0025)], LIT, facing(m @ Vector((.034, -.0475, .016)), m.to_3x3() @ -Y), 14, closed=False)
    f = m @ T3(0, .004, .022) @ Matrix.Rotation(-.16, 4, "X")
    rows = []
    for z, rx, ry, y in smooth([(0, .017, .015, 0), (.02, .0185, .017, 0), (.06, .017, .016, .001), (.10, .0185, .0165, .001), (.125, .024, .019, -.002), (.150, .031, .021, -.006), (.185, .033, .021, -.008), (.205, .030, .018, -.008), (.213, .020, .011, -.008)], 2):
        rows.append([f @ Vector((rx * math.copysign(abs(math.cos(q)) ** .75, math.cos(q)), y + ry * math.copysign(abs(math.sin(q)) ** .75, math.sin(q)), z)) for q in np.linspace(0, math.tau, 20, endpoint=False)])
    loft(bm, rows, PALE)
    middle(bm, facing(f @ Vector((0, -.0290, .170)), f.to_3x3() @ -Y, f.to_3x3() @ Z), .040, .046, fill=DARK, rim=.003, high=.002, r=.005)
    button(bm, facing(f @ Vector((0, -.0188, .118)), f.to_3x3() @ -Y, f.to_3x3() @ Z), .0055, BRONZE)
    tube(bm, f @ Vector((0, -.008, .210)), f @ Vector((0, -.008, .222)), .011, .009, DARK, 20)


for k in range(3):
    reader(bm, T3(3.40 + k * .15, B - .36, top_z))
for k, (x, r, h, c) in enumerate(((4.10, .045, .20, BLUE), (4.23, .038, .165, PALE), (4.33, .045, .22, SOFT), (4.47, .034, .14, PALE))):
    bottle(bm, (x, B - .30, top_z), r, h, c, n=k * 6 + 1)
case(bm, T3(5.05, B - .36, top_z), .40, .26, .20, SOFT, 8)
# starboard side: linen, a basin for hands is in the care room, and here the bags that go out with a call
for k in range(3):
    P = [[Vector((-2.42 + x, B - .42 + y, top_z + .018 + k * .034 + .002 * ripple(x * 5, y * 5, k))) for x in np.linspace(-.17, .17, 9)] for y in np.linspace(-.13, .13, 8)]
    cloth(bm, P, .031, (LINEN, BLANKET, LINEN)[k], .5)
for k, x in enumerate((-3.10, -3.66)):           # carry cases with a strap handle
    f = T3(x, B - .36, top_z)
    case(bm, f, .44, .24, .26, (BLUE, PALE)[k], 11 + k * 5)
    sweep(bm, smooth([f @ Vector(q) for q in ((-.10, 0, .258), (-.095, 0, .290), (-.070, 0, .305), (.070, 0, .305), (.095, 0, .290), (.10, 0, .258))], 5), .009, DARK, 14)
for k in range(2):
    reader(bm, T3(-4.20 - k * .15, B - .36, top_z))
for k, (x, r, h, c) in enumerate(((-4.62, .040, .19, PALE), (-4.73, .040, .19, PALE), (-4.84, .040, .19, BLUE))):
    bottle(bm, (x, B - .30, top_z), r, h, c, n=k * 9 + 3)
case(bm, T3(-5.22, B - .36, top_z), .36, .26, .22, RED, 19)              # the bag that goes first
finish(bm, "Supplies")

bm = bmesh.new()                                 # a morning at home over a planted ledge, in sight of the treatment bed
W3, H3 = 4.70, 1.48
morning(bm, on_wall(1.86, near(-.3, -B), W3, H3, .004), W3, H3, .30, (0, -.18, W3, H3 + .22), (.25, .5, .75))
prof_ = [(.02, .02), (.415, .02), (.420, .085), (.436, .092), (.482, .800), (.500, .806), (.510, .812), (.514, .822), (.514, .838), (.508, .848), (.496, .852), (.462, .852), (.452, .846), (.447, .770), (.02, .770)]
PM = [DARK, DARK, DARK, PEARL, EDGE, EDGE, EDGE, EDGE, EDGE, EDGE, EDGE, EDGE, DARK, DARK, DARK]
tro = bmesh.new()
loft(tro, [[Vector((x, -B + o, z)) for o, z in prof_] for x in np.linspace(-2.60, 2.00, 5)], lambda i, k: PM[k])
for x, s in ((-2.60, -1), (2.00, 1)):            # closed ends
    for pts, a, b, mat in (([(.02, .09), (.4365, .09), (.4825, .800), (.02, .800)], .0005, .016, PEARL), ([(.02, .803), (.510, .803), (.516, .812), (.516, .842), (.508, .854), (.02, .854)], .0005, .026, EDGE), ([(.02, .02), (.415, .02), (.420, .086), (.02, .086)], .0005, .003, DARK)):
        loft(tro, [[Vector((x + s * d, -B + o, z)) for o, z in pts] for d in (a, b)], mat)
soften(tro, .003)
me = bpy.data.meshes.new("trough")
tro.to_mesh(me)
tro.free()
bm.from_mesh(me)
bpy.data.meshes.remove(me)
front = lambda x: facing((x, -B + .436 + .046 * .5 + .0005, .446), Vector((0, .708, -.046)))     # noqa: E731
for x in (-1.68, -.76, .16, 1.08):               # joints between its panels, and the covers over water and light
    box(bm, front(x) @ T3(0, 0, -.0005), (.005, .700, .002), DARK)
    for d in (-.035, .035):
        for y in (-.31, .31):
            fastener(bm, front(x + d) @ T3(0, y), .0065)
plate(bm, flat_at(front(-.30) @ T3(-.26, -.16)), .52, .34, PALE)
vent(bm, flat_at(front(-2.14) @ T3(-.20, -.20)), .40, .13, 6)
vent(bm, flat_at(front(1.54) @ T3(-.20, -.20)), .40, .13, 6)
finish(bm, "GardenLedge", recalc=False)
rng = np.random.default_rng(12)
GROWN = [(0, -2.28), (1, 1.55), (2, -1.78), (2, -2.02), (1, -1.42), (0, -1.12), (2, -.84), (0, -.44), (1, -.12), (2, .20), (0, .46), (1, .80), (2, 1.14), (0, 1.80)]          # kind, and where along the ledge
GROWN = [(k, x, .25 + .012 * math.sin(x * 7)) for k, x in GROWN]
LEVEL = Vector((-2.59, -B + .02, .836))
hollows = [(x - LEVEL.x, y - .02) for _, x, y in GROWN]
b = bmesh.new()
print("STONES", clay_bed.bed(b, Matrix.Translation(LEVEL), 4.58, .43, hollows, SOIL, CLAY, WET, 3))
finish(b, "GardenLedge_Pebbles", recalc=False, sharp=70)
KIND, NUMBER, kinds = ("aspidistra", "lily", "aspidistra"), {}, {}
SHAPE = "aspidistra_b_fresh", "lily_b_fresh", "aspidistra_small_fresh"          # of plants/, for tools/plant_in.py
for (k, x, y), at_ in zip(GROWN, hollows):        # each kind of plant is made once and set out many times
    NUMBER[KIND[k]] = NUMBER.get(KIND[k], 0) + 1
    name_, loc = f"Plant_{KIND[k]}_{NUMBER[KIND[k]]:02d}", (x, y - B, LEVEL.z + clay_bed.height(*at_, hollows))
    if k in kinds:
        ob = instance(kinds[k], name_, loc)
    else:
        b = bmesh.new()
        plant(b, Vector((0, 0, 0)), k == 1, np.random.default_rng((3, 4, 9)[k]), (.82, 1.0, .66)[k])
        ob = kinds[k] = finish(b, name_, recalc=False, sharp=62, loc=loc)
    ob["plant"], ob.rotation_euler = SHAPE[k], (0, 0, math.pi + .25 * math.sin(x * 9))          # they look into the room


def standing(s_, out=0.0):
    """A frame at the foot of the wall, s_ meters round the room: X to the right of who faces it, Y up, Z into the room."""
    v = turn_at(s_ % ARC[-1])
    p, n = wall(u_at(.3), v), -room.normal(u_at(.3), v)
    n = Vector((n.x, n.y, 0)).normalized()
    return Matrix.Translation(Vector((p.x, p.y, 0)) + n * out) @ Matrix((Z.cross(n), Z, n)).transposed().to_4x4()


def stretcher(bm, m):
    """A folded stretcher in its clips: two poles with grips, the canvas rolled between them, three straps that open with one pull."""
    for dx in (-.046, .046):
        sweep(bm, [m @ Vector((dx, y, .085)) for y in (.13, 2.10)], .0155, EDGE, 20)
        for y in (.13, 1.95):
            sweep(bm, [m @ Vector((dx, y + d, .085)) for d in (0, .004, .146, .150)], lambda t: .0205 if .01 < t < .99 else .017, DARK, 20)
    rounded(bm, m @ T3(0, 1.11, .088), (.104, 1.58, .088), SOFT, .036, 5)
    for y in (.48, 1.11, 1.74):
        rounded(bm, m @ T3(0, y, .088), (.110, .040, .094), RED, .036, 5)
        rounded(bm, m @ T3(0, y, .137), (.050, .030, .010), BRONZE, .003)
    for y in (.37, 1.86):
        rounded(bm, m @ T3(0, y, .030), (.130, .036, .060), SHADE, .006)
        for dx in (-.063, .063):
            rounded(bm, m @ T3(dx, y, .075), (.010, .032, .060), SHADE, .003)


CORNERS = [(sum(float(np.interp(near(*q), VS, ARC)) for q in two) / 2) for two in (((A, 4.92), (5.78, B)), ((-5.78, B), (-A, 4.75)))]
LOCKERS = [(c, c + s * .31) for c in CORNERS for s in (1, -1)]
bm = bmesh.new()                                 # by the door, for the hour when beds run out: fire gear, air, and stretchers that come off the wall with one hand
for k, (c, s_) in enumerate(LOCKERS):
    duty_kit.locker(bm, standing(s_, .030), k % 2 == 0)
finish(bm, "EmergencyLockers")
bm = bmesh.new()
for c in CORNERS:
    for d in (.74, .92, 1.10):
        for s in (1, -1):
            stretcher(bm, standing(c + s * d, .004))
finish(bm, "Stretchers")
COTS = [(3.62, -1.15), (3.62, 1.15), (3.62, 3.45), (-3.72, 1.0), (-3.72, 3.3)]
bm = bmesh.new()                                 # where stretchers are set down when they come in: marked on the floor, with air and oxygen on reels above
for n, (x, y) in enumerate(COTS, 1):
    for sx in (1, -1):
        for sy in (1, -1):
            box(bm, (x + sx * (.40 - .11), y + sy * 1.02, .0006), (.22, .028, .0040), PEARL, .001)
            box(bm, (x + sx * .387, y + sy * (1.02 - .139), .0006), (.028, .248, .0040), PEARL, .001)
    for k in range(n):
        box(bm, (x - .05 * (n - 1) / 2 + .05 * k, y - .93, .0006), (.022, .060, .0040), PEARL, .001)
finish(bm, "FloorMarks")
bm = bmesh.new()
for x, y0, y1 in ((3.62, -2.0, 3.72), (-3.72, .2, 3.62)):
    rounded(bm, (x, (y0 + y1) / 2, 3.005), (.070, y1 - y0, .055), SHADE, .010)
    for s in (1, -1):
        box(bm, (x + s * .0345, (y0 + y1) / 2, 3.005), (.006, y1 - y0 - .04, .010), BRONZE, .002)
    for y in np.linspace(y0 + .15, y1 - .15, 4):
        tube(bm, (x, y, 3.02), (x, y, 3.30), .012, .012, SHADE, 20)
for x, y in COTS:
    f = T3(x, y + .45, 2.90)
    rounded(bm, f, (.20, .30, .15), PEARL, .030, 4)
    rounded(bm, f @ T3(0, 0, -.080), (.17, .27, .014), DARK, .004)
    for dx, mat in ((-.045, LINEN), (.045, BLUE)):   # two lines on reels, their ends within reach of a raised hand
        end = [f @ Vector(q) for q in ((dx, .02, -.08), (dx, .02, -.30), (dx * 1.1, .02, -.52))]
        sweep(bm, smooth(end, 5), .0065, DARK, 16)
        revolve(bm, [(.008, .05), (.016, .045), (.019, .02), (.019, -.015), (.013, -.03), (0, -.03)], [BRONZE, BRONZE, mat, mat, BRONZE], T3(*end[-1]), 32, closed=False)
    sweep(bm, smooth([f @ Vector(q) for q in ((0, -.09, -.08), (0, -.09, -.34), (0, -.10, -.385), (0, -.13, -.39), (0, -.14, -.355))], 5), .0055, BRONZE, 16)      # a hook for a drip
    label(bm, facing(f @ Vector((0, -.1505, .01)), -Y), 5, .13, .032)
finish(bm, "CeilingSupply")

bm = bmesh.new()                                 # trolley by the treatment bed
C = TB + Vector((1.55, -.95, 0))
for z in (.35, .85):                             # trays with a raised lip
    f = T3(*C) @ T3(0, 0, z)
    loft(bm, [[f @ Vector((*q, h)) for q in flat_ring(.44, .64, .045, g)] for g, h in ((-.012, -.016), (0, -.010), (.002, 0), (.002, .024), (0, .027), (-.003, .024), (-.006, .004), (-.014, 0))], PEARL, cap=False)
    field(bm, flat_at(f), flat_ring(.44, .64, .045, -.014), PEARL, 0, step=.5)
    field(bm, flat_at(f), flat_ring(.44, .64, .045, -.012), PEARL, -.016, step=.5)
for a in (-.19, .19):                            # two bent tubes carry it and end in the handles
    turn_ = [(.335 - .07 + .07 * math.cos(q), .985 - .07 + .07 * math.sin(q)) for q in np.linspace(0, math.pi / 2, 7)]
    sweep(bm, [C + Vector((a, y, z)) for y, z in [(.335, .095)] + turn_ + [(-y, z) for y, z in reversed(turn_)] + [(-.335, .095)]], .0105, BRONZE, 16)
    for y in (-.335, .335):
        w = T3(*(C + Vector((a, y, 0))))
        revolve(bm, [(.0165, .115), (.0165, .096), (.024, .090), (.024, .082), (0, .080)], SHADE, w, 24, closed=False)
        for q in (1, -1):                        # castors: fork, wheel and tread
            rounded(bm, w @ T3(q * .0165, .010, .058), (.004, .034, .056), SHADE, .0015, 1)
        g = facing(w @ Vector((0, .014, .034)), X)
        revolve(bm, [(.010, .013), (.024, .011), (.026, .012), (.032, .012), (.034, .009), (.034, -.009), (.032, -.012), (.026, -.012), (.024, -.011), (.010, -.013)], [PALE, PALE, DARK, DARK, DARK, DARK, DARK, PALE, PALE], g, 32, closed=False)
        tube(bm, g @ Vector((0, 0, -.021)), g @ Vector((0, 0, .021)), .006, .006, BRONZE, 14)
        for z in (.35, .85):                     # clamps under the trays
            rounded(bm, C + Vector((a, y * .985, z - .004)), (.034, .032, .030), SHADE, .006, 2)
f = T3(*C) @ T3(0, 0, .8505)
case(bm, f @ T3(0, .16) @ Matrix.Rotation(-math.pi / 2, 4, "Z"), .28, .20, .13, BLUE, 6)
for k in range(3):
    bottle(bm, f @ Vector((-.13 + k * .10, -.03, .0)), .032, .125 + .02 * (k % 2), (PALE, SOFT, PALE)[k], n=k * 8 + 5)
slab(bm, f @ T3(0, -.19, .010), .36, .20, .009, SHADE, .02, edge=.003)
for k in range(5):
    g = f @ T3(-.13 + k * .065, -.19, .0155)
    sweep(bm, [g @ Vector((0, y, 0)) for y in np.linspace(-.075, .075, 14)], (lambda t: .0046 - .0020 * t) if k % 2 else (lambda t: .0030 + .0032 * (t > .55)), (PALE, BRONZE, PALE, SHADE, BRONZE)[k], 12)
for k in range(4):
    P = [[C + Vector((x, -.16 + y, .3515 + .016 + k * .030 + .002 * ripple(x * 5, y * 5, k))) for x in np.linspace(-.15, .15, 8)] for y in np.linspace(-.11, .11, 8)]
    cloth(bm, P, .027, BLANKET if k == 1 else LINEN, .5)
case(bm, T3(*C) @ T3(0, .15, .3505) @ Matrix.Rotation(-math.pi / 2, 4, "Z"), .26, .30, .20, PALE, 14)
finish(bm, "Trolley")

# ================================================================ what hangs on the walls
bm = bmesh.new()
for s in (1, -1):                                # beside the ward door: a touch screen over a real button, and clean hands for whoever comes in
    m = wall_frame(u_at(1.38), near(s * 1.165, B), .022)
    slab(bm, m, .205, .345, .030, PEARL, .024, edge=.008, back=False)
    middle(bm, m @ T3(0, .040), .154, .220, "door", rim=.006, high=.005)
    button(bm, m @ T3(0, -.128), .016, LIT)
m = wall_frame(u_at(1.30), near(1.60, B), .0)
rounded(bm, m @ T3(0, 0, .050), (.13, .24, .10), PALE, .022, 4)
rounded(bm, m @ T3(0, .040, .1005), (.070, .100, .006), TINT, .004, 2)
revolve(bm, [(.017, -.004), (.017, .010), (.011, .014), (.009, .026), (0, .026)], BRONZE, facing(m @ Vector((0, -.120, .060)), -Z, Y), 28, closed=False)
slab(bm, facing(m @ Vector((0, -.235, .060)), Z, m.to_3x3() @ -Z), .13, .11, .010, SHADE, .02, edge=.004)
rounded(bm, m @ T3(0, -.215, .006), (.060, .050, .012), SHADE, .004, 2)
label(bm, m @ T3(0, -.060, .1005), 9, .080, .022)
s_at = lambda x, y: float(np.interp(near(x, y), VS, ARC))     # noqa: E731
sa, sb = s_at(2.75, -B), s_at(A, -5.15)          # by the visitors' bed: a handrail, and the ward board
rail = [wall(u_at(.80), turn_at(q)) - room.normal(.2, turn_at(q)) * d for q, d in [(sa, -.01), (sa + .012, .035), (sa + .05, .062)] + [(q, .066) for q in np.linspace(sa + .12, sb - .12, 40)] + [(sb - .05, .062), (sb - .012, .035), (sb, -.01)]]
sweep(bm, rail, .019, EDGE, 20)
for q in np.linspace(sa + .45, sb - .45, 5):
    f = wall_frame(u_at(.72), turn_at(q), 0)
    revolve(bm, [(.024, -.002), (.024, .004), (.020, .008), (0, .008)], BRONZE, f, 28, closed=False)
    sweep(bm, smooth([f @ Vector(p) for p in ((0, 0, .004), (0, .004, .040), (0, .028, .062), (0, .063, .066))], 5), .0075, BRONZE, 12)
for a, b in (((5.35, -B), (A, -5.35)),):         # the round corner behind it takes the echo out of the ward
    a, b = s_at(*a) + .12, s_at(*b) - .12
    slats(bm, on_wall(1.66, turn_at((a + b) / 2), b - a, .94, .002), b - a, .94)
art = on_wall(1.66, turn_at((s_at(5.35, -B) + s_at(2.55, -B)) / 2), 1.72, .84, .004)
loft(bm, [ring_of(art, 0, 1.72, 0, .84, g, l, .05, m=14) for g, l in ((0, -.01), (0, .036), (-.003, .040), (-.014, .040), (-.017, .036), (-.017, .010))], EDGE, cap=False)
framed(bm, sub(art, .020, .020, .004), 1.68, .80, "ward", r=.035, rim=.014, high=.010, bend=14)       # who lies where, and who needs hands first
for x, y, z, w, h, kind in ((8, -5.0, .42, .60, .36, "plate"), (4.2, -B, .30, .80, .13, "vent"), (2.75, -B, .42, .50, .36, "plate"), (-8, 5.05, .30, .60, .13, "vent"), (-8, -.55, .42, .52, .36, "plate"), (6.1, B, .42, .46, .36, "plate"), (-4.4, -B, .30, .80, .13, "vent"), (-6.7, -B, .42, .50, .36, "plate"), (-8, -5.2, .30, .50, .13, "vent")):
    at = on_wall(z, near(x, y), w, h, .002)
    plate(bm, at, w, h, BLUE) if kind == "plate" else vent(bm, at, w, h, 6)
for v in RIBS:                                   # the wall panels hang on fasteners beside each rib
    for z in (1.16, 2.16, 2.80):
        for d in (-.085, .085):
            q = (float(np.interp(v, VS, ARC)) + d) % ARC[-1]
            p = wall(u_at(z), turn_at(q))
            if not (z < 2.4 and p.y > 5.6 and 1.7 < abs(p.x) < 5.8):
                fastener(bm, wall_frame(u_at(z), turn_at(q), .0014), .0085)
for x, y in ((A, -.42), (-A, 2.20), (1.60, -B), (A, 2.60)):       # battery lamps low on the wall
    duty_kit.battery_lamp(bm, on_wall(.70, near(x, y), .46, .060, .002))
for s in (1, -1):                                # and a handle beside the way out
    m = wall_frame(u_at(1.30), near(s * 1.035, B), 0)
    duty_kit.grab(bm, [m @ Vector(q) for q in ((0, -.26, .002), (0, -.25, .060), (0, .25, .060), (0, .26, .002))], .015)
finish(bm, "WallFittings")

# ================================================================ nodes and collision
empty("Entry_01", (0, B - .8, 0), (0, -1, 0))
empty("Entry_02", (CX + .9, (D0 + D1) / 2, 0), (-1, 0, 0))
for n, (x, y) in enumerate(WARD, 2):             # at the foot of each bed, before the glass over its head
    empty(f"Stand_{n:02d}", (x - math.copysign(1.55, x), y, 0), (math.copysign(1, x), 0, 0))
empty("Stand_08", TB + Vector((-.80, .47, 0)), (-1, .1, 0))                        # between the treatment bed and its glass
empty("Stand_09", (-6.60, -2.85, 0), (-1, 0, 0))                                   # at the counter of the care room
empty("Stand_10", V2 + Vector((math.cos(math.radians(110)), math.sin(math.radians(110)), 0)) * .80, (.34, -.94, 0))
empty("Stand_11", (2.40, B - 1.10, 0), (0, 1, 0))                                  # at the bench for samples
empty("Stand_12", p0 + Vector((1.45, 0, 0)), (-1, 0, 0))        # beside the scanner, where its own glass is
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
for n, (_, s_) in enumerate(LOCKERS, 1):
    m = standing(s_, .030) @ T3(0, .80, duty_kit.DEEP / 2)
    solid(f"Collision_Locker_{n}", m.translation, (duty_kit.BAY, 1.6, duty_kit.DEEP), rot=m.to_euler())
pts = [v.co for v in bpy.data.objects["Console_Medics"].data.vertices]
for k, a in enumerate((-58, -20, 20, 58), 1):
    convex(f"Collision_Console_{k}", [q for q in pts if abs((math.degrees(math.atan2(q.y - MK.y, q.x - MK.x)) - 90 - a + 180) % 360 - 180) < 22])
hidden(solid("Trigger_01", (0, B, 1.1), (1.8, 2.0, 2.2)))
hidden(solid("Trigger_02", (CX, (D0 + D1) / 2, 1.1), (2.0, W2, 2.2)))
tidy(root)
solid_room.close(root, also=[(0, B + 1.7, 1.5), (CX - 2, CY - 2, 1.5)])
panes = glass.part(root, {"Console_Medics": "Medics", "BedsideWalls": "Beds", "LampsAndReadings": "Treatment", "VisitorBed": "Visitor!", "Scanner_Arch": "Scanner!", "CareRoom_Walls": "Door",
                          "CareRoom_Fittings": "Care", "Supplies": "Bench!", "WallFittings": lambda shows: "Door" if shows == "door" else "Wall!"}, lambda u, v: glass.on_sheet(RECTS, 1, {k: k for k in RECTS})(u * SHEET[0], 1 - (1 - v) * SHEET[1]))
for o in [o for o in panes if o.name.startswith("Screen_Beds_")]:        # Screen_Bed_03 and Screen_Keys_03 belong to Bed_03
    mid = o.matrix_world @ (sum((Vector(c) for c in o.bound_box), Vector()) / 8)
    n = min(range(len(WARD)), key=lambda i: (Vector(WARD[i]) - mid.to_2d()).length) + 1
    o.name = o.data.name = f"Screen_{'Bed' if o['shows'] == 'heart' else 'Keys'}_{n:02d}"
lamps, LAMP = room_lamps.Lamps(root), "Cabin light"      # strengths: fitted to the light in the pictures
glow = lambda name, least=.004, mat=LAMP: [p for p in room_lamps.glowing(name, mat) if p.area > least]     # noqa: E731
WHITE = (1, .95, .89)
aims = [Vector((x - math.copysign(.15, x), y, .7)) for x, y in WARD] + [Vector((s * 3.65, B - .4, 1.0)) for s in (1, -1)] + [Vector((3.35, -4.75, .5)), Vector((1.0, -5.6, .9))]
nearest = lambda p: min((a - Vector(p.middle) for a in aims), key=lambda d: d.to_2d().length)     # noqa: E731
battery = dict(color=(.70, .84, 1), normal="off", alert="off", power_loss="on")
lamps.add("Ceiling", room_lamps.round_(glow("Walls")[0], 6), 380, color=WHITE, lift=.09, alert="dim")
lamps.add("Cove", room_lamps.round_(glow("Walls", mat="Signal light")[0], 12), 20, color=(.45, .65, 1), alert="red")
spots_ = glow("CeilingFittings")
lamps.add("Spot", spots_, len(spots_) * 75, color=WHITE, shape="disc", toward=nearest, cone=64)
lamps.add("CarePanel", glow("CareRoom_Fittings", .3), 64, color=WHITE, shape="panel", power_loss="dim")
lenses = glow("LampsAndReadings")
for s in (1, -1):
    lamps.add("Treatment", room_lamps.joined([p for p in lenses if (p.middle[0] > CX) == (s > 0)]), 60, color=WHITE, shape="disc", sizes=(.55, .55), cone=70, power_loss="same",
              toward=lambda p, s=s: (TB if s > 0 else SB) + Z * .9 - Vector(p.middle))
lamps.add("Bed", glow("BedsideWalls"), 18, shape="disc", cone=110, power_loss="dim")
lamps.add("Counter", [p.side(-Z) for p in glow("Supplies", .1)], 12, color=WHITE, power_loss="dim")
lamps.add("Daylight", glow("GardenLedge", .5, "Daylight panel") + glow("CareRoom_Fittings", .5, "Daylight panel"), 52, color=(.78, .88, 1), shape="panel", alert="dim")
lamps.add("VisitorBed", glow("VisitorBed")[0], 2, toward=-Z, sizes=(1.4, 2.0), shape="panel")
lamps.add("Scanner", glow("Scanner_Light", mat="Field light")[0], 2, color=(.12, .30, 1), toward=-Z, parent=scan, sizes=(.05, 1.3), power_loss="same")
screens = room_lamps.joined([p for o in panes if o.name.startswith("Screen_Medics_") for p in room_lamps.glowing(o.name, "Displays")])
lamps.add("Screens", screens, 6, surface="Screen_Medics_*/Displays", color=(.50, .70, 1), shape="panel", power_loss="dim", sizes=(.25, 1.6), toward=MK + Vector((0, .42, 1.5)) - Vector(screens.middle))
feet = glow("EmergencyLockers", mat="Emergency light")
for s in (1, -1):
    lamps.add("Emergency", room_lamps.joined([p for p in feet if p.middle[0] * s > 0]), 32, toward=(-s, -1, .3), sizes=(.03, 1.0), **battery)
lamps.add("Emergency", glow("WallFittings", mat="Emergency light"), 120, **battery)
lamps.report()
bpy.context.view_layer.update()
counsel.add_to(root, SHIP_AT)
export(root, os.path.join(OUT, "common_resolve_medical_bay.glb"))

# ================================================================ pictures
studio()
camera(bloom=.18)
scene.render.engine, scene.cycles.device = "CYCLES", "GPU"           # traced, so that relief, metal and glass show as a good game would show them
prefs = bpy.context.preferences.addons["cycles"].preferences
prefs.compute_device_type = "OPTIX"
prefs.get_devices()
for d in prefs.devices:
    d.use = d.type == "OPTIX"
scene.cycles.samples, scene.cycles.use_denoising, scene.cycles.denoiser = 24 if DRAFT else 160, True, "OPENIMAGEDENOISE"
scene.cycles.max_bounces, scene.render.use_persistent_data = 6, True
scene.cycles.transparent_max_bounces = 32               # light passes every layer of hair
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "common_resolve_medical_bay.blend"))
crew = {}
if "norender" not in ARGS:                       # one officer, at one place in each picture
    crew["desk"] = officer("plum", MK + Vector((0, .36, 0)), 180, "Console", 3)
    crew["friend"] = officer("plum", (CHAIRS[1][0] - .02, CHAIRS[1][1], 0), -90, "Seated", 3)
    crew["patient"] = officer("plum", (0, 0, 0), 0, "Idle", 3)
    crew["patient"][0].matrix_world = Matrix.Translation(TB + Vector((0, -.90, TOP + .070))) @ Matrix.Rotation(math.radians(-88.4), 4, "X")
room_lamps.as_area([ob for ob, _ in lamps.made])
room_lamps.glow_for_the_eye()
scene.view_settings.exposure = .35
cam.data.clip_start = .05


def only(who):
    for label_, (_, _, objs) in crew.items():
        for o in objs:
            if o.type == "MESH" and not o.name.startswith("Icosphere"):
                o.hide_render = label_ != who


pose("Scanner_Sweep", .42)
only("desk")
shot("64_medical_bay", (-5.3, 4.9, 2.10), (1.7, -1.8, .55), 18)
only("friend")
shot("64_medical_bay_ward", (.9, -5.3, 1.75), (3.6, 2.2, .85), 18)
only("patient")
shot("65_medical_bed", (1.65, -1.25, 1.75), (-.75, -3.55, 1.0), 25)
only(None)
shot("65_medical_bed_care_room", (-3.55, -1.95, 1.90), (-6.35, -4.0, 1.12), 17)
print("DONE")
