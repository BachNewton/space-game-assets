"""Builds the Unspoken Answer, a low-observable intelligence ship, and its launch, the Sealed Note.

Run:  blender --background --factory-startup --python-exit-code 1 --python build_ship.py

Writes unspoken_answer.blend/.glb, sealed_note.glb and renders/ next to this script.
Units are metres. The bow points along -Y in Blender (+Z forward, Y up in glTF).

Each hull block is a set of planes. The planes meet in facets that scatter sensor returns, and
neighbouring facets are kept apart by a deep joint. Joints carry the windows and guide lights, so
from most angles the ship looks unoccupied. Equipment sits in bays cut into the facets, and the
faster-than-light drive hides amidships behind a belt of heavy doors.
Every mechanism is its own one-shot clip that starts closed. No clip moves a whole vehicle.
Set SHIP_VIEWS="1_hero 7_launch" to render only some views ("none" skips rendering).

Everything above the KIT END line is also used by the other build scripts in this folder.
"""
import itertools
import math
import os
import random

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
rng = random.Random(23)


# ---------------------------------------------------------------- materials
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
MATS = [
    material("Violet black composite", (0.046, 0.032, 0.072), .3, .46),
    material("Smoked plum composite", (0.090, 0.046, 0.096), .3, .42),
    material("Dull silver alloy", (0.30, 0.29, 0.33), .92, .36),
    material("Joint shadow", (0.014, 0.011, 0.020), .3, .65),
    material("Guide light", (1.0, 0.07, 0.36), glow=1.8),
    material("Cabin light", (1.0, 0.72, 0.42), glow=2.0),
    material("Sensor glass", (0.020, 0.016, 0.034), .4, .06),
    material("Drive emitter", (1.0, 0.13, 0.40), glow=4.0),
    material("Running light red", (1.0, 0.03, 0.02), glow=3.0),
    material("Running light green", (0.02, 1.0, 0.12), glow=3.0),
    material("Collision (invisible)", (1, 0, 1), 0, 1, alpha=0),
]
BLACK, PLUM, SILVER, SHADOW, LIGHT, CABIN, GLASS, DRIVE, RED, GREEN, COLLIDE = range(11)
X, Y, Z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))
T = lambda *v: Matrix.Translation(v)
R = lambda deg, axis: Matrix.Rotation(math.radians(deg), 4, axis)


# ---------------------------------------------------------------- mesh helpers
def poly(bm, pts, mat):
    f = bm.faces.new([bm.verts.new(p) for p in pts])
    f.material_index = mat


def bridge(bm, a, b, mat):
    n = len(a)
    for i in range(n):
        poly(bm, (a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]), mat)


def loft(bm, rings, mat, caps=True):
    for a, b in zip(rings, rings[1:]):
        bridge(bm, a, b, mat)
    if caps:
        poly(bm, rings[0][::-1], mat)
        poly(bm, rings[-1], mat)


def box(bm, fr, size, mat, bottom=True):
    x, y, z = (s / 2 for s in size)
    c = [fr @ Vector(p) for p in ((-x, -y, -z), (x, -y, -z), (x, y, -z), (-x, y, -z),
                                  (-x, -y, z), (x, -y, z), (x, y, z), (-x, y, z))]
    for q in ((4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)) + (((3, 2, 1, 0),) if bottom else ()):
        poly(bm, [c[i] for i in q], mat)


def basis(x, z, origin=(0, 0, 0)):
    x = Vector(x).normalized()
    z = Vector(z)
    z = (z - x * x.dot(z)).normalized()
    m = Matrix((x, z.cross(x), z)).transposed().to_4x4()
    m.translation = origin
    return m


def turned(bm, fr, rows, mat, sides=20, caps=True):
    """A body of revolution about local Z; rows are (z, radius)."""
    loft(bm, [[fr @ Vector((r * math.cos(2 * math.pi * k / sides), r * math.sin(2 * math.pi * k / sides), z))
               for k in range(sides)] for z, r in rows], mat, caps)


def rod(bm, a, b, r, mat, sides=8):
    a, b = Vector(a), Vector(b)
    d = b - a
    turned(bm, basis(d.orthogonal(), d, a), ((0, r), (d.length, r)), mat, sides)


def pipe(bm, pts, r, mat, sides=8):
    for a, b in zip(pts, pts[1:]):
        rod(bm, a, b, r, mat, sides)
    for p in pts[1:-1]:
        turned(bm, T(*p), ((-r * 1.3, r * .7), (-r * .6, r * 1.35), (r * .6, r * 1.35), (r * 1.3, r * .7)), mat, sides)


def new_empty(name, parent, matrix=None, size=1.0, shape="PLAIN_AXES"):
    ob = bpy.data.objects.new(name, None)
    ob.empty_display_size, ob.empty_display_type = size, shape
    bpy.context.collection.objects.link(ob)
    ob.parent = parent
    if matrix is not None:
        ob.matrix_basis = matrix
    return ob


def finish(bm, name, parent, matrix=None):
    used = sorted({f.material_index for f in bm.faces})
    for f in bm.faces:
        f.material_index = used.index(f.material_index)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    mesh.shade_smooth()
    mesh.set_sharp_from_angle(angle=math.radians(33))
    for i in used:
        mesh.materials.append(MATS[i])
    return place(mesh, name, parent, matrix)


def place(mesh, name, parent, matrix=None):
    ob = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(ob)
    ob.parent = parent
    if matrix is not None:
        ob.matrix_basis = matrix
    return ob


# ---- 2D convex polygons, counter-clockwise, each edge carrying a tag
def clip(pts, tags, p, d, tag):
    side = lambda q: d[0] * (q[1] - p[1]) - d[1] * (q[0] - p[0])
    op, ot = [], []
    n = len(pts)
    for i in range(n):
        a, b = pts[i], pts[(i + 1) % n]
        sa, sb = [0 if abs(s) < 1e-6 else s for s in (side(a), side(b))]
        if sa >= 0:
            op.append(a)
            ot.append(tags[i] if sa > 0 or sb >= 0 else tag)
        if sa * sb < 0:
            t = sa / (sa - sb)
            op.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
            ot.append(tag if sa > 0 else tags[i])
    return op, ot


def area(pts):
    return .5 * sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, pts[1:] + pts[:1])) if len(pts) > 2 else 0


def inset(pts, w):
    out, tags = list(pts), [0] * len(pts)
    for a, b in zip(pts, pts[1:] + pts[:1]):
        l = math.dist(a, b)
        if l > 1e-6:
            dx, dy = (b[0] - a[0]) / l, (b[1] - a[1]) / l
            out, tags = clip(out, tags, (a[0] - dy * w, a[1] + dx * w), (dx, dy), 0)
            if area(out) < 1e-3:
                return []
    return out


def plates(bm, fr, pts, z, h, cell, seam, tone):
    """Composite panels between frames (across x) and stringers (across y), laid in courses."""
    cx, cy = cell
    x0, x1 = min(p[0] for p in pts), max(p[0] for p in pts)
    y0, y1 = min(p[1] for p in pts), max(p[1] for p in pts)
    for j in range(math.floor(y0 / cy), math.ceil(y1 / cy)):
        shift = .5 * cx * (j % 2)
        for i in range(math.floor((x0 - shift) / cx), math.ceil((x1 - shift) / cx)):
            q, t = list(pts), [0] * len(pts)
            for p, d in (((i * cx + shift, 0), (0, -1)), (((i + 1) * cx + shift, 0), (0, 1)), ((0, j * cy), (1, 0)), ((0, (j + 1) * cy), (-1, 0))):
                q, t = clip(q, t, p, d, 0)
                if len(q) < 3:
                    break
            q = inset(q, seam / 2) if area(q) > cx * cy * .01 else []
            if len(q) < 3:
                continue
            m = tone if rng.random() < .8 else rng.choice((BLACK, PLUM))
            low, top = [[fr @ Vector((*p, zz)) for p in q] for zz in (z, z + h)]
            bridge(bm, low, top, SHADOW)
            poly(bm, top, m)


# ---------------------------------------------------------------- hull blocks
class Facet:
    pass


class Shell:
    """A convex block given by planes. k scales all joint and edge sizes."""

    def __init__(self, planes, gap, depth, k, cell, skip=()):
        self.gap, self.depth, self.k, self.cell = gap, depth, k, cell
        self.n = {a: Vector(v[0]).normalized() for a, v in planes.items()}
        self.d = {a: self.n[a].dot(Vector(planes[a][1])) for a in planes}
        self.verts = corners_of(self.n, self.d)
        self.facets, self.edges = {}, {}
        for a in planes:
            f = Facet()
            f.name, f.n = a, self.n[a]
            vs = [(t, p) for t, p in self.verts if a in t]
            assert len(vs) > 2, a
            head = X if abs(f.n.y) > .75 else Y
            ex = head if abs(f.n.z) > .8 or abs(f.n.y) > .999 else Z.cross(f.n)
            if ex.dot(head) < 0:
                ex = -ex
            f.fr = basis(ex - f.n * ex.dot(f.n), f.n, f.n * self.d[a])
            f.inv = f.fr.inverted()
            c2 = f.inv @ (sum((p for _, p in vs), Vector()) / len(vs))
            vs.sort(key=lambda v: math.atan2(*(((f.inv @ v[1]) - c2).yx)))
            f.pts = [tuple((f.inv @ p).xy) for _, p in vs]
            f.tags = []
            for (t0, p0), (t1, p1) in zip(vs, vs[1:] + vs[:1]):
                b = next(iter((t0 & t1) - {a}))
                f.tags.append(b)
                self.edges[frozenset((a, b))] = (p0, p1, t0, t1)
            f.pieces = [(f.pts, f.tags)]
            f.skip = a in skip
            self.facets[a] = f

    def inside(self, p, margin=0.0):
        return all(self.n[a].dot(p) < self.d[a] - margin for a in self.n)

    def inner(self, t, depth=None):
        t = list(t)
        depth = self.depth if depth is None else depth
        return Vector(np.linalg.lstsq(np.array([self.n[a] for a in t]), np.array([self.d[a] - depth for a in t]), rcond=None)[0])

    def frame(self, name, p, up=0.0):
        """Surface frame on a facet nearest to a point: x along the ship, z outward."""
        f = self.facets[name]
        q = f.inv @ Vector(p)
        return f.fr @ T(q.x, q.y, up)

    def carve(self, name, p, lx, ly):
        """Cuts a rectangular opening and returns the frame at its middle."""
        f = self.facets[name]
        c = f.inv @ Vector(p)
        self.claim(name, p, lx / 2, ly / 2, False)
        for i, (pts, tags) in enumerate(f.pieces):
            if len(pts) > 2 and all((b[0] - a[0]) * (c.y - a[1]) - (b[1] - a[1]) * (c.x - a[0]) > 0 for a, b in zip(pts, pts[1:] + pts[:1])):
                break
        else:
            print(f"MISFIT {name}: opening centre {tuple(round(v, 1) for v in c)} is off the facet {[tuple(round(v, 1) for v in p) for p in f.pts]}")
            Shell.misfit = True
            return f.fr @ T(c.x, c.y, 0)
        f.pieces.pop(i)
        rest = (pts, tags)
        lines = (((c.x - lx / 2, 0), (0, -1)), ((c.x + lx / 2, 0), (0, 1)), ((0, c.y - ly / 2), (1, 0)), ((0, c.y + ly / 2), (-1, 0)))
        for p2, d in lines:
            off = clip(*rest, p2, (-d[0], -d[1]), "cut")
            rest = clip(*rest, p2, d, "cut")
            if area(off[0]) > .01:
                f.pieces.append(off)
        q = inset(f.pts, self.gap / 2 + .42 * self.k)
        t = [0] * len(q)
        for p2, d in lines:
            q, t = clip(q, t, p2, d, 0)
        if abs(area(q) - lx * ly) > .02 or abs(area(rest[0]) - lx * ly) > .02:
            print(f"MISFIT {name}: opening {lx}x{ly} has {area(q):.1f} of {lx * ly:.1f}, piece {area(rest[0]):.1f}; facet "
                  f"{[tuple(round(v, 1) for v in p) for p in f.pts]} at {c.x:.1f} {c.y:.1f}")
            Shell.misfit = True
        return f.fr @ T(c.x, c.y, 0)

    misfit = False
    panes = 0                                        # how many cabin windows have been fitted

    def claim(self, name, p, hx, hy, inside=True):
        """Reserves a rectangle on a facet, so no two fittings overlap. Returns the surface frame."""
        f = self.facets[name]
        q = f.inv @ Vector(p)
        field = [tuple((f.inv @ r).xy) for r in self.rings(f, f.pts, f.tags, ((0, .4 * self.k, 0),))[0]]
        fits = lambda c: all((b[0] - a[0]) * (c.y + y - a[1]) - (b[1] - a[1]) * (c.x + x - a[0]) >= 0
                             for x, y in ((-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy)) for a, b in zip(field, field[1:] + field[:1]))
        c0, mid = q.copy(), Vector((sum(r[0] for r in field) / len(field), sum(r[1] for r in field) / len(field), 0))
        q.z = 0
        while inside and not fits(q) and (mid - q).length > .2:      # slide towards the middle until it fits
            q += (mid - q).normalized() * .1
        if (q - c0).xy.length > 2 or inside and not fits(q):
            print(f"CLAIM {name} {tuple(round(v, 1) for v in p)}: moved {(q - c0).xy.length:.1f} m")
        used = f.__dict__.setdefault("used", [])
        for r in used:
            if abs(r[0] - q.x) < r[2] + hx - .01 and abs(r[1] - q.y) < r[3] + hy - .01:
                print(f"CLAIM {name} {tuple(round(v, 1) for v in p)}: overlaps the fitting at {tuple(round(v, 1) for v in r[4])}")
        used.append((q.x, q.y, hx, hy, tuple(p)))
        return f.fr @ T(q.x, q.y, 0)

    def rings(self, f, pts, tags, specs, gap=None):
        """Corner loops of a facet piece. specs: (depth, extra inset at joints, inset at cuts)."""
        g = self.gap if gap is None else gap
        n = len(pts)
        W = [f.fr @ Vector((*p, 0)) for p in pts]
        mid = sum(W, Vector()) / n
        walls = []
        for i in range(n):
            t = (W[(i + 1) % n] - W[i])
            if tags[i] == "cut":
                m = f.n.cross(t).normalized()
            else:
                m = t.cross(f.n + self.n[tags[i]]).normalized()
                if m.dot(mid - W[i]) < 0:
                    m.negate()
            walls.append((m, m.dot(W[i]), math.sqrt(max(.1, 1 - m.dot(f.n) ** 2))))
        out = []
        for depth, extra, cut in specs:
            loop = []
            for i in range(n):
                rows, rhs = [f.n], [f.n.dot(W[0]) - depth]
                for e in ((i - 1) % n, i):
                    m, c, s = walls[e]
                    rows.append(m)
                    rhs.append(c + (cut if tags[e] == "cut" else g / 2 + extra / s))
                loop.append(Vector(np.linalg.solve(np.array(rows), rhs)))
            out.append(loop)
        return out

    def build(self, parent, prefix, tones, windows=False, buried=lambda p: False):
        k = self.k
        for f in self.facets.values():
            if f.skip:
                continue
            bm = bmesh.new()
            tone = tones.get(f.name, BLACK)
            for pts, tags in f.pieces:
                n = len(pts)
                rings = self.rings(f, pts, tags, ((self.depth, 0, 0), (.22 * k, 0, 0), (0, .2 * k, 0), (0, .38 * k, 0), (.1 * k, .38 * k, 0), (0, .40 * k, .02 * k)))
                for a, b, m in zip(rings, rings[1:5], (SHADOW, SILVER, SILVER, SHADOW)):
                    for i in range(n):
                        if tags[i] != "cut":
                            j = (i + 1) % n
                            poly(bm, (a[i], a[j], b[j], b[i]), SHADOW if self.facets[tags[i]].skip else m)
                poly(bm, rings[4], SHADOW)
                field = [tuple((f.inv @ p).xy) for p in rings[5]]
                if area(field) > .2 * k * k:
                    plates(bm, f.fr, field, -.1 * k, .1 * k, self.cell, .09 * k, tone)
                if windows:
                    for i in range(n):
                        if tags[i] != "cut":
                            self.wall_details(bm, rings[0], rings[1], i, buried)
            finish(bm, f"{prefix}_{f.name}", parent)

    def wall_details(self, bm, lo, hi, i, buried):
        """One deck of recessed windows, a service conduit and pressure hatches along a joint wall."""
        j = (i + 1) % len(lo)
        a0, b0, a1, b1 = lo[i], lo[j], hi[i], hi[j]
        along = (b0 - a0).normalized()
        if abs(along.z) > .34:
            return
        up = ((a1 + b1) - (a0 + b0)).normalized()
        out = along.cross(up).normalized()
        length = min((b0 - a0).length, (b1 - a1).length)
        m0, m1 = (a0 + b0) / 2, (a1 + b1) / 2
        x = -length / 2 + 3
        run, state = 0, True
        while x < length / 2 - 3:
            fr = basis(along, out, m0.lerp(m1, .55) + along * x)
            if run <= 0:
                run, state = rng.randint(3, 11), not state
            run -= 1
            if buried(fr.translation):
                x += 1.5
                continue
            if rng.random() < .03 and self.depth > 2:
                box(bm, fr, (1.35, 2.15, .12), SILVER, False)
                box(bm, fr, (1.1, 1.9, .2), PLUM, False)
                box(bm, fr @ T(.35, 0, .12), (.08, .5, .1), SILVER, False)
                x += 2.4
                continue
            Shell.panes += 1
            box(bm, fr, (.70, 1.08, .08), SILVER if state else BLACK, False)
            box(bm, fr, (.5, .9, .12), CABIN if state and rng.random() < .8 else GLASS, False)
            box(bm, fr @ T(.05, -.80, 0), (1.45, .09, .16), SILVER, False)
            x += 1.5

    def joints(self, parent, name, buried=lambda p: False, lit=lambda a, b: True):
        """Frame members at the bottom of the joints, with a thin guide light on each."""
        bm = bmesh.new()
        k, lines = self.k, []
        for key, (p0, p1, t0, t1) in self.edges.items():
            a, b = key
            if self.facets[a].skip or self.facets[b].skip:
                continue
            p, q, up = self.inner(t0), self.inner(t1), (self.n[a] + self.n[b]).normalized()
            ln = (q - p).length
            if ln < .05:
                continue
            fr = basis(q - p, up, (p + q) / 2)
            box(bm, fr @ T(0, 0, -.45 * k), (ln, self.gap + 1.2 * k, .9 * k), SHADOW)
            if ln < 3.5 * k or not lit(a, b):
                continue
            box(bm, fr @ T(0, 0, .04 * k), (ln - 2.4 * k, .14 * k, .14 * k), LIGHT, False)
            for s in (-1, 1):
                box(bm, fr @ T(0, s * .34 * k, .04 * k), (ln - 2.4 * k, .1 * k, .22 * k), SILVER, False)
            c = int(ln / (3 * k))
            for j in range(c):
                box(bm, fr @ T((j + .5) / c * (ln - 3 * k) - (ln - 3 * k) / 2, 0, .01), (.25 * k, self.gap * .9, .1 * k), BLACK, False)
            if not buried(fr.translation + up * self.depth):
                lines.append((t0, t1, p, q, fr.col[2].xyz.copy()))
        for t, p in self.verts:
            if not any(self.facets[a].skip for a in t):
                turned(bm, basis(X, sum((self.n[a] for a in t), Vector()), self.inner(t)),
                       ((-.9 * k, .8 * k), (-.2 * k, 1.25 * k), (.25 * k, 1.0 * k), (.45 * k, .45 * k)), BLACK, 8)
        finish(bm, name, parent)
        return lines


def corners_of(ns, ds):
    out = []
    for t in itertools.combinations(ns, 3):
        m = np.array([ns[a] for a in t])
        if abs(np.linalg.det(m)) > 1e-5:
            p = Vector(np.linalg.solve(m, [ds[a] for a in t]))
            if all(ns[a].dot(p) <= ds[a] + 1e-4 for a in ns):
                for i, (u, q) in enumerate(out):     # more than three planes can share a corner
                    if (p - q).length < 1e-3:
                        out[i] = (u | set(t), q)
                        break
                else:
                    out.append((frozenset(t), p))
    return out


def collision(name, parent, pts, matrix=None):
    """A convex collision mesh around some points."""
    bm = bmesh.new()
    for p in pts:
        bm.verts.new(p)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=.001)
    bmesh.ops.convex_hull(bm, input=bm.verts)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.material_index = COLLIDE
    ob = finish(bm, f"Collision_{name}", parent, matrix)
    ob.display_type, ob.hide_render = "WIRE", True
    return ob


def hollow(name, parent, shell, rooms):
    """Convex collision pieces for a hull block with walkable rooms left empty. rooms: (frame, (x0, x1, y0, y1, z0, z1))."""
    pieces = [(dict(shell.n), dict(shell.d))]
    for r, (fr, b) in enumerate(rooms):
        walls = [(fr.col[i].xyz * s, (fr.col[i].xyz * s).dot(fr.translation) + s * b[i * 2 + (s > 0)]) for i in range(3) for s in (-1, 1)]
        out = []
        for ns, ds in pieces:
            inside = corners_of({**ns, **{f"r{r}w{i}": w[0] for i, w in enumerate(walls)}}, {**ds, **{f"r{r}w{i}": w[1] for i, w in enumerate(walls)}})
            if len(inside) < 4:                      # the room doesn't touch this piece
                out.append((ns, ds))
                continue
            for i, (n, d) in enumerate(walls):       # what lies beyond wall i, but within the walls before it
                n2, d2 = {**ns, f"r{r}o{i}": -n}, {**ds, f"r{r}o{i}": -d}
                for j in range(i):
                    n2[f"r{r}w{j}"], d2[f"r{r}w{j}"] = walls[j]
                out.append((n2, d2))
        pieces = [(n, d) for n, d in out if len(corners_of(n, d)) > 3]
    for i, (n, d) in enumerate(pieces):
        pts = [p for _, p in corners_of(n, d)]
        if min(max(p[k] for p in pts) - min(p[k] for p in pts) for k in range(3)) > .02:
            collision(f"{name}_{i + 1:02d}" if len(pieces) > 1 else name, parent, pts)


def lock_rooms(rm):
    """The empty spaces of a crew airlock: hatch sleeve, chamber, inner doorway and corridor."""
    return [(rm, b) for b in ((-.75, .75, -3, .45, -.02, 2.5), (-1.75, 1.75, .42, 3.30, 0, 2.55), (-.62, .62, 3.28, 3.44, 0, 2.3), (-.92, .92, 3.42, 6.85, 0, 2.42))]


def box_points(fr, size):
    return [fr @ Vector((x * size[0] / 2, y * size[1] / 2, z * size[2] / 2)) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]


def trigger(name, parent, fr, size):
    ob = collision(name, parent, box_points(Matrix(), size), fr)
    ob.name = ob.data.name = name
    return ob


# ---------------------------------------------------------------- clips
CLIPS = {}                                           # clip name -> [(object, channel, [(frame, value)], interpolation)]


def keys(clip_name, ob, channel, ks, mode="BEZIER"):
    CLIPS.setdefault(clip_name, []).append((ob, channel, ks, mode))


def ease(t, t0, t1):
    u = min(max((t - t0) / (t1 - t0), 0), 1)
    return u * u * (3 - 2 * u)


def make_track(clip_name, rest):
    """Turns collected keys into one NLA track per object; same-named tracks export as one clip."""
    by = {}
    for ob, ch, ks, mode in CLIPS[clip_name]:
        by.setdefault(ob, []).append((ch, ks, mode))
    for ob, chans in by.items():
        ad = ob.animation_data or ob.animation_data_create()
        act = bpy.data.actions.new(f"{clip_name}_{ob.name}")
        ad.action = act
        for ch, ks, mode in chans:
            for t, v in ks:
                setattr(ob, ch, v)
                ob.keyframe_insert(ch, frame=t)
            for fc in act.fcurves:
                if fc.data_path == ch:
                    for kp in fc.keyframe_points:
                        kp.interpolation = mode
        slot = ad.action_slot
        track = ad.nla_tracks.new()
        track.name = clip_name
        st = track.strips.new(clip_name, 1, act)
        if st.action_slot is None:
            st.action_slot = slot
        ad.action = None
        track.mute = True
        ob.matrix_basis = rest[ob]


def show(rest, *names):
    """Leaves only the named clips active and everything else at rest."""
    for o, m in rest.items():
        o.matrix_basis = m
        if o.animation_data:
            for tr in o.animation_data.nla_tracks:
                tr.mute = tr.name not in names


def settle(rest, *names):
    """Puts every part where the named clips leave it, without playing them, so that positions can be measured."""
    show(rest)
    for c in names:
        for ob, ch, ks, _ in CLIPS[c]:
            setattr(ob, ch, ks[-1][1])
    bpy.context.view_layer.update()


def export(path, objects, rest):
    bpy.ops.object.select_all(action="DESELECT")
    hidden = [ob for ob in objects if ob.hide_render]
    for ob in objects:
        ob.hide_render = False
        ob.select_set(True)
    show(rest)
    for o in objects:
        if o.animation_data:
            for tr in o.animation_data.nla_tracks:
                tr.mute = False
    bpy.ops.export_scene.gltf(filepath=os.path.join(HERE, path), export_format="GLB", use_selection=True,
                              export_apply=True, export_animations=True, export_animation_mode="NLA_TRACKS", export_force_sampling=False)
    show(rest)
    for ob in hidden:
        ob.hide_render = True


def unwrap(objects):
    done = set()
    for ob in objects:
        if ob.type != "MESH" or ob.data in done or ob.data.uv_layers:
            continue
        done.add(ob.data)
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=.002)
        bpy.ops.object.mode_set(mode="OBJECT")


def count_tris(objects):
    n = 0
    for ob in objects:
        if ob.type == "MESH":
            ob.data.calc_loop_triangles()
            n += len(ob.data.loop_triangles)
    return n


def clip_lengths():
    return {c: round(max(k[-1][0] for _, _, k, _ in v)) for c, v in CLIPS.items()}


import time
T0 = time.time()


def stamp(what):
    print(f"TIME {what}: {time.time() - T0:.0f} s", flush=True)


# ---------------------------------------------------------------- bays, doors, actuators
def bay_box(bm, fr, lx, ly, depth, k=1.0, into=None, lip=.3, sill=.55, mat=BLACK, lamps=True, frames=True):
    """Lining, door sill, wall frames and lamps. fr is the opening frame; into is a world direction."""
    into = -fr.col[2].xyz if into is None else Vector(into)
    step = into / -into.dot(fr.col[2].xyz)           # travel per metre of depth
    rect = [(-lx / 2, -ly / 2), (lx / 2, -ly / 2), (lx / 2, ly / 2), (-lx / 2, ly / 2)]
    at = lambda q, d: fr @ Vector((*q, 0)) + step * d
    rings = [[at(q, d) for q in rect] for d in (.02 * k, depth)]
    for i in range(4):
        j = (i + 1) % 4
        poly(bm, (rings[0][j], rings[0][i], rings[1][i], rings[1][j]), mat)
    poly(bm, rings[1], SHADOW)
    small = [(q[0] - math.copysign(lip, q[0]), q[1] - math.copysign(lip, q[1])) for q in rect]
    A, B, C = ([at(q, sill) for q in rect], [at(q, sill) for q in small], [at(q, sill + .22 * k) for q in small])
    D = [at(q, sill + .22 * k) for q in rect]
    for a, b, m in ((A, B, SILVER), (B, C, SILVER), (C, D, SHADOW)):
        bridge(bm, a, b, m)
    for i in range(4):                               # wall frames and lamps
        a, b = Vector(rect[i]), Vector(rect[(i + 1) % 4])
        ln = (b - a).length
        inward = Vector((-(b - a).y, (b - a).x)).normalized()
        n = max(1, round(ln / (1.9 * k)))
        run = step * (depth - sill - .4 * k)
        for j in range(n + 1 if frames else 0):
            q = a.lerp(b, min(max(j / n, .01), .99)) + inward * .06 * k
            top = at(q, sill + .3 * k)
            box(bm, basis(run, fr.to_3x3() @ Vector((*inward, 0)), top + run / 2), (run.length, .12 * k, .14 * k), PLUM if j % 2 else SILVER)
        if lamps:
            q = a.lerp(b, .5) + inward * .16 * k
            box(bm, basis(fr.to_3x3() @ Vector((*(b - a), 0)), fr.col[2].xyz, at(q, sill + .34 * k)), (ln * .8, .12 * k, .12 * k), CABIN)
    return step


def rams(base, name, clip_name, frames, swing, A, B0, xs, k=1.0, fat=1.0, bm=None):
    """Three-stage telescoping actuators. base has the hinge along X; A is the fixed foot, B0 the lug on the leaf."""
    A, B0 = Vector(A), Vector(B0)

    def link(t):
        b = Matrix.Rotation(swing(t), 3, "X") @ B0
        return math.atan2(-(b - A).y, (b - A).z), (b - A).length

    ang0, l0 = link(1)
    r_ = k * fat
    for i, x in enumerate(xs):
        if bm is not None:
            box(bm, T(x, A.y, A.z - .12 * r_), (.34 * r_, .5 * r_, .3 * r_), SILVER)
            for s in (-1, 1):
                box(bm, T(x + s * .2 * r_, A.y, A.z + .05 * r_), (.07 * r_, .36 * r_, .4 * r_), SILVER)
        tag = f"{name}_Actuator{i + 1}"
        cyl = new_empty(tag, base, T(x, A.y, A.z) @ Matrix.Rotation(ang0, 4, "X"), .3)
        stage = []
        for s, (r, m) in enumerate(((.13, BLACK), (.095, SILVER), (.062, SILVER))):
            b2 = bmesh.new()
            r *= r_
            turned(b2, Matrix(), ((0, r * .8), (.06 * k, r), (l0 * .93, r), (l0 * .93 + .05 * k, r * 1.15), (l0 * (1 if s == 2 else .97), r * .9)), m, 7)
            if s == 2:
                rod(b2, (-.14 * r_, 0, l0), (.14 * r_, 0, l0), .09 * r_, SILVER, 6)
            stage.append(finish(b2, f"{tag}_Stage{s + 1}", cyl))
        keys(clip_name, cyl, "rotation_euler", [(t, (link(t)[0], 0, 0)) for t in frames], "LINEAR")
        keys(clip_name, stage[1], "location", [(t, (0, 0, (link(t)[1] - l0) / 2)) for t in frames], "LINEAR")
        keys(clip_name, stage[2], "location", [(t, (0, 0, link(t)[1] - l0)) for t in frames], "LINEAR")


def swing_keys(times, angle):
    t0, t1 = times
    return sorted({1, *range(t0, t1 + 1, 4), t1}), lambda t: math.radians(angle) * ease(t, t0, t1)


def hinged_door(parent, name, fr, side, lx, ly, clip_name, times, angle, k=1.0, thick=.36, tone=BLACK, actuators=True):
    """A door leaf on its own pivot, with knuckles and actuators.
    fr sits on the hinged edge with the opening's axes; lx/ly is the leaf along those axes.
    times is (start, end) of the opening swing."""
    ex, ey, n = (fr.col[i].xyz for i in range(3))
    ax, ln, wide = {"-y": (ex, lx, ly), "+y": (-ex, lx, ly), "-x": (-ey, ly, lx), "+x": (ey, ly, lx)}[side]
    base = new_empty(f"{name}_Mount", parent, basis(ax, n, fr.translation), .5)
    g = .06 * k
    bm = bmesh.new()
    rect = [(-ln / 2 + g, g), (ln / 2 - g, g), (ln / 2 - g, wide - g), (-ln / 2 + g, wide - g)]
    ring = lambda q, z: [Vector((*p, z)) for p in q]
    loft(bm, [ring(rect, -thick), ring(rect, -.1 * k)], SILVER)
    plates(bm, Matrix(), rect, -.1 * k, .1 * k, (min(3.6 * k, ln / 2), min(2.4 * k, wide / 2)), .08 * k, tone)
    ribs = max(2, round(ln / (1.6 * k)))
    for i in range(ribs + 1):
        box(bm, T((i / ribs - .5) * (ln - 1.1 * k), wide / 2, -thick - .05 * k), (.12 * k, wide - .9 * k, .12 * k), SILVER)
    for y in (.55, .5 * wide / k, wide / k - .55):
        box(bm, T(0, y * k, -thick - .04 * k), (ln - .9 * k, .14 * k, .1 * k), PLUM)
    kn = max(2, round(ln / (1.4 * k)))
    for i in range(kn):                              # hinge knuckles on the leaf
        x = ((i + .5) / kn - .5) * (ln - .6 * k)
        rod(bm, (x - .2 * k, .02 * k, .03 * k), (x + .2 * k, .02 * k, .03 * k), .11 * k, SILVER, 7)
        box(bm, T(x, .26 * k, .02 * k), (.3 * k, .5 * k, .05 * k), SILVER)
    for i in (-1, 0, 1):                             # latches on the free edge
        box(bm, T(i * ln * .34, wide - .3 * k, -thick - .04 * k), (.4 * k, .22 * k, .14 * k), SILVER)
    door = finish(bm, name, base)
    collision(name, door, box_points(T(0, wide / 2, -thick / 2), (ln - 2 * g, wide - 2 * g, thick + .1 * k)))
    bm = bmesh.new()                                 # fixed knuckles between them
    for i in range(kn + 1):
        x = min(max((i / kn - .5) * (ln - .6 * k), -ln / 2 + .2 * k), ln / 2 - .2 * k)
        box(bm, T(x, -.2 * k, .015 * k), (.26 * k, .4 * k, .05 * k), SILVER)
        rod(bm, (x - .13 * k, 0, .03 * k), (x + .13 * k, 0, .03 * k), .10 * k, SILVER, 7)
    frames, swing = swing_keys(times, angle)
    keys(clip_name, door, "rotation_euler", [(t, (swing(t), 0, 0)) for t in frames], "LINEAR")
    if actuators:
        rams(base, name, clip_name, frames, swing, (0, .34 * wide, -.95 * wide if wide < 3 else -.62 * wide),
             (0, .58 * wide, -thick - .12 * k), [s * (ln / 2 - .55 * k) for s in (-1, 1)], k, 1, bm)
    finish(bm, f"{name}_HingeMount", base)
    return door


def edge(fr, side, lx, ly):
    """Moves an opening frame to one of its edges."""
    s = {"-y": (0, -ly / 2), "+y": (0, ly / 2), "-x": (-lx / 2, 0), "+x": (lx / 2, 0)}[side]
    return fr @ T(*s, 0)


# ---------------------------------------------------------------- small surface equipment
def grab_rail(bm, fr, h, k=1.0):
    rod(bm, fr @ Vector((0, -h / 2, .16 * k)), fr @ Vector((0, h / 2, .16 * k)), .03 * k, SILVER, 6)
    for y in (-h / 2, 0, h / 2):
        rod(bm, fr @ Vector((0, y, 0)), fr @ Vector((0, y, .16 * k)), .025 * k, SILVER, 6)


def access_hatch(bm, fr, w=1.4, h=2.0, k=1.0):
    box(bm, fr, (w + .3 * k, h + .3 * k, .08 * k), SILVER, False)
    box(bm, fr, (w, h, .13 * k), PLUM, False)
    box(bm, fr @ T(w * .3, 0, .08 * k), (.08 * k, .45 * k, .08 * k), SILVER, False)
    for s in (-1, 1):
        grab_rail(bm, fr @ T(s * (w / 2 + .42 * k), 0, 0), h, k)


def exhaust_empty(name, parent, p, direction, size=1.0):
    """An empty whose -Y axis points along the exhaust or line of fire."""
    d = Vector(direction).normalized()
    up = Z if abs(d.z) < .9 else X
    x = (-d).cross(up).normalized()
    m = Matrix((x, -d, x.cross(-d))).transposed().to_4x4()
    m.translation = p
    return new_empty(name, parent, m, size, "SINGLE_ARROW")


def thruster_port(shell, facet, p, parent, tag, start, k=1.0, clip_name="RCS_Shutters_Open", cant=24):
    """A flush attitude cluster: four canted nozzles in a well behind two sliding shutters."""
    s = 2.0 * k
    fr = shell.carve(facet, p, s, s)
    bm = bmesh.new()
    bay_box(bm, fr, s, s, .95 * k, k=.3 * k, lip=.05 * k, sill=.24 * k, lamps=False, frames=False)
    names = []
    for i, (x, y) in enumerate(((-.35, -.35), (.35, -.35), (.35, .35), (-.35, .35))):
        f = fr @ T(x * k, y * k, -.88 * k) @ R(cant * math.copysign(1, x), "Y") @ R(-cant * math.copysign(1, y), "X")
        turned(bm, f, ((0, .16 * k), (.14 * k, .16 * k), (.16 * k, .10 * k), (.24 * k, .11 * k), (.52 * k, .27 * k), (.52 * k, .235 * k), (.26 * k, .08 * k)), SILVER, 9, False)
        turned(bm, f, ((.24 * k, .02 * k), (.25 * k, .09 * k)), DRIVE, 6)
        names.append(exhaust_empty(f"RCS_{start + i:02d}", parent, f @ Vector((0, 0, .52 * k)), f.col[2].xyz, .8 * k))
    finish(bm, f"ThrusterWell_{tag}", parent)
    for sx in (-1, 1):
        leaf = new_empty(f"ThrusterShutter_{tag}_{'A' if sx < 0 else 'B'}", parent, fr @ T(sx * s / 4, 0, -.13 * k), .3 * k)
        bm = bmesh.new()
        box(bm, Matrix(), (s / 2 - .02 * k, s - .04 * k, .09 * k), PLUM)
        for y in (-.5, 0, .5):
            box(bm, T(0, y * k, .05 * k), (s / 2 - .2 * k, .08 * k, .03 * k), SILVER, False)
        finish(bm, f"ShutterLeaf_{tag}_{'A' if sx < 0 else 'B'}", leaf)
        p0 = leaf.matrix_basis.translation.copy()
        keys(clip_name, leaf, "location", [(t, tuple(p0 + fr.col[0].xyz * sx * h)) for t, h in ((1, 0), (24, s / 2 - .06 * k))])
    return names


def aperture(bm, fr, pts, k=1.0):
    """Flush sensor window in a thin alloy frame."""
    inner = inset(pts, .16 * k)
    lift = lambda q, z: [fr @ Vector((*p, z)) for p in q]
    bridge(bm, lift(pts, 0), lift(pts, .06 * k), SILVER)
    bridge(bm, lift(pts, .06 * k), lift(inner, .06 * k), SILVER)
    bridge(bm, lift(inner, .06 * k), lift(inner, .02 * k), SHADOW)
    poly(bm, lift(inner, .02 * k), GLASS)


def docking_port(bm, fr):
    """The shared collar: 2.4 m across, 1.6 m clear opening, twelve bolts. Its face is .26 m out."""
    turned(bm, fr, ((0, 1.2), (.20, 1.2), (.26, 1.14), (.26, .84), (.22, .80), (.03, .80)), SILVER, 28, False)
    turned(bm, fr, ((.02, .1), (.05, .80)), PLUM, 28)
    for i in range(12):
        turned(bm, fr @ R(i * 30 + 15, "Z") @ T(.99, 0, .25), ((0, .055), (.05, .055)), SHADOW, 6)
    for i in range(3):
        box(bm, fr @ R(i * 120, "Z") @ T(1.5, 0, .02), (.12, .5, .1), LIGHT, False)
    box(bm, fr @ T(0, 0, .06), (.4, .4, .05), GLASS, False)


# ---------------------------------------------------------------- presentation helpers, never exported
def sun(name, energy, color, angle=2):
    d = bpy.data.lights.new(name, "SUN")
    d.energy, d.color, d.angle = energy, color, math.radians(angle)
    o = bpy.data.objects.new(name, d)
    bpy.context.collection.objects.link(o)
    return o


def lamp(name, p, energy, color=(1, .72, .62), size=.5):
    d = bpy.data.lights.new(name, "POINT")
    d.energy, d.color, d.shadow_soft_size = energy, color, size
    o = bpy.data.objects.new(name, d)
    o.location = p
    bpy.context.collection.objects.link(o)
    return o


def space_scene(samples=48):
    """Starfield, camera-relative suns, bloom and camera. Returns the lights and the camera."""
    world = bpy.data.worlds.new("Space")
    scene.world = world
    world.use_nodes = True
    N, L = world.node_tree.nodes, world.node_tree.links
    coord, vor, stars, noise, cloud, add = (N.new(f"ShaderNode{t}") for t in ("TexCoord", "TexVoronoi", "ValToRGB", "TexNoise", "ValToRGB", "MixRGB"))
    vor.inputs["Scale"].default_value = 130
    e = stars.color_ramp.elements
    e[0].position, e[0].color, e[1].position, e[1].color = .025, (.8, .82, 1, 1), .065, (0, 0, 0, 1)
    noise.inputs["Scale"].default_value, noise.inputs["Detail"].default_value = 1.7, 7
    e = cloud.color_ramp.elements
    e[0].position, e[0].color, e[1].position, e[1].color = .36, (.003, .0045, .011, 1), .72, (.018, .025, .046, 1)
    add.blend_type, add.inputs["Fac"].default_value = "ADD", 1
    L.new(coord.outputs["Generated"], vor.inputs["Vector"])
    L.new(coord.outputs["Generated"], noise.inputs["Vector"])
    L.new(vor.outputs["Distance"], stars.inputs["Fac"])
    L.new(noise.outputs["Fac"], cloud.inputs["Fac"])
    L.new(stars.outputs["Color"], add.inputs[1])
    L.new(cloud.outputs["Color"], add.inputs[2])
    L.new(add.outputs["Color"], N["Background"].inputs["Color"])
    lights = [sun("Key", 5.0, (1, .90, .80)), sun("Rim", 3.6, (.50, .66, 1)), sun("Fill", 1.1, (.70, .62, 1), 40)]
    scene.use_nodes = True
    ct = scene.node_tree
    layers = next((n for n in ct.nodes if n.type == "R_LAYERS"), None) or ct.nodes.new("CompositorNodeRLayers")
    comp = next((n for n in ct.nodes if n.type == "COMPOSITE"), None) or ct.nodes.new("CompositorNodeComposite")
    glare = ct.nodes.new("CompositorNodeGlare")
    glare.glare_type = "BLOOM"
    for key, val in (("Threshold", 1.0), ("Strength", .3), ("Size", .4)):
        if key in glare.inputs:
            glare.inputs[key].default_value = val
    ct.links.new(layers.outputs["Image"], glare.inputs["Image"])
    ct.links.new(glare.outputs["Image"], comp.inputs["Image"])
    cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
    cam.data.lens, cam.data.clip_end = 50, 6000
    bpy.context.collection.objects.link(cam)
    scene.camera = cam
    scene.render.engine = "BLENDER_EEVEE_NEXT"
    scene.eevee.taa_render_samples = 16 if "SHIP_FAST" in os.environ else samples
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.render.resolution_x, scene.render.resolution_y = 1600, 900
    scene.render.resolution_percentage = 50 if "SHIP_FAST" in os.environ else 100
    return lights, cam


def shoot(cam, lights, direction, up, fill, pts, rig=((.75, -.62, -.55), (-.65, .35, .75), (-.5, .3, -.8))):
    """Looks along -direction and backs off until every point is in frame; lights follow the camera."""
    d = Vector(direction).normalized()
    x = Vector(up).cross(d).normalized()
    y = d.cross(x)
    rot = Matrix((x, y, d)).transposed()
    tx = 18 / cam.data.lens * fill
    ty = tx * scene.render.resolution_y / scene.render.resolution_x

    def solve(axis, t):
        hi = max(p.dot(axis) + p.dot(d) * t for p in pts)
        lo = min(p.dot(axis) - p.dot(d) * t for p in pts)
        return (hi + lo) / 2, (hi - lo) / 2 / t
    (cx, dx), (cy, dy) = solve(x, tx), solve(y, ty)
    cam.matrix_world = T(*(x * cx + y * cy + d * max(dx, dy))) @ rot.to_4x4()
    for o, v in zip(lights, rig):
        o.rotation_euler = (rot @ Vector(v)).to_track_quat("-Z", "Y").to_euler()


def bounds(objects):
    return [o.matrix_world @ Vector(c) for o in objects if o.type == "MESH" and not o.name.startswith(("Collision_", "Trigger_")) for c in o.bound_box]


def wanted(name):
    only = os.environ.get("SHIP_VIEWS", "").split()
    return not only or name in only


def render(name):
    scene.render.filepath = os.path.join(os.environ["TEMP"] if name.startswith("test") else os.path.join(HERE, "renders"), name + ".png")
    bpy.ops.render.render(write_still=True)


# ======================== KIT END ========================
# ---------------------------------------------------------------- energy: textures and force fields
def flow(h, w, scale, seed, stretch=1.0):
    """Seamless noise with zero mean and unit spread. stretch > 1 draws it out along the width."""
    fy, fx = np.meshgrid(np.fft.fftfreq(h) * h, np.fft.fftfreq(w) * w, indexing="ij")
    f = np.hypot(fy, fx * stretch)
    amp = np.where(f > 0, 1 / (1 + (f / scale) ** 2) ** 1.3, 0)
    phase = np.random.default_rng(seed).uniform(0, 2 * np.pi, (h, w))
    n = np.fft.ifft2(amp * np.exp(1j * phase)).real
    return (n - n.mean()) / n.std()


def currents(h, w, seed, scale, stretch):
    """Soft veils and the thin bright threads that drift inside them."""
    warp = flow(h, w, 3, seed)
    iy, ix = np.meshgrid(np.arange(h), np.arange(w), indexing="ij")
    iy = (iy + warp * h * .02).astype(int) % h
    a = flow(h, w, scale, seed + 1, stretch)[iy, ix]
    veil = np.clip(flow(h, w, 4, seed + 2, stretch) * .5 + .4, 0, 1)
    return veil, np.exp(-(a / .12) ** 2) * veil


def energy_material(name, alpha, glow):
    """Rose light whose colour and opacity follow alpha, an (h, w) array, stored as an embedded PNG."""
    h, w = alpha.shape
    a = np.clip(alpha, 0, 1)
    px = np.empty((h, w, 4), np.float32)
    for c, (low, high) in enumerate(((.90, 1.0), (.10, .46), (.52, .78))):
        px[..., c] = low + (high - low) * a ** 1.5
    px[..., 3] = a
    img = bpy.data.images.new(name, w, h, alpha=True)
    img.pixels.foreach_set(px.ravel())
    img.file_format = "PNG"
    img.pack()
    m = material(name, (0, 0, 0), glow=glow)
    nt, b = m.node_tree, m.node_tree.nodes["Principled BSDF"]
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    nt.links.new(tex.outputs["Color"], b.inputs["Base Color"])
    nt.links.new(tex.outputs["Color"], b.inputs["Emission Color"])
    nt.links.new(tex.outputs["Alpha"], b.inputs["Alpha"])
    m.surface_render_method = "BLENDED"
    MATS.append(m)
    return len(MATS) - 1


FIELD = None


def energy_quad(name, parent, pts):
    """A force field that holds air in a bay: nearly clear, brighter at its rim, its own part, no collision."""
    global FIELD
    if FIELD is None:
        gy, gx = np.meshgrid(np.linspace(0, 1, 256), np.linspace(0, 1, 512), indexing="ij")
        rim = np.minimum(np.minimum(gx, 1 - gx) * 14, np.minimum(gy, 1 - gy) * 7)
        veil, threads = currents(256, 512, 11, 9, 3)
        FIELD = energy_material("Bay force field", .010 + .018 * veil + .05 * threads + .55 * np.exp(-rim / .16), 1.8)
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    f = bm.faces.new([bm.verts.new(p) for p in pts])
    f.material_index = FIELD
    for loop, c in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
        loop[uv].uv = c
    return finish(bm, name, parent)


# ---------------------------------------------------------------- hull geometry
# Five corners of the midships section as (x, z): a tall wall on the +X side and a long blade on the -X side.
Y0, Y1 = 3.0, 19.0                                   # the drive chamber lies between these frames
SECTION = [("TopPort", (3, 10.0), (15, 5.8)), ("FlankPort", (15, 5.8), (14.6, -5.8)), ("BellyPort", (14.6, -5.8), (2, -9.2)),
           ("BellyStbd", (2, -9.2), (-22, 0)), ("TopStbd", (-22, 0), (3, 10.0))]
TIP = Vector((8, -51.5, -1.5))


def through(a, b, c, inside=Vector((1, 10, 0))):
    n = (b - a).cross(c - a).normalized()
    return tuple(n if n.dot(inside - a) < 0 else -n), tuple(a)


FORE, WAIST, AFT = {}, {}, {}
for tag, p, q in SECTION:
    f0, f1 = [Vector((c[0], Y0, c[1])) for c in (p, q)]
    a0, a1 = [Vector((c[0], Y1, c[1])) for c in (p, q)]
    FORE[tag] = through(f0, f1, Vector((13, -130, -1)))
    m = (f0 + f1) / 2
    FORE["Prow" + tag] = through(TIP, TIP + (f1 - f0), Vector((m.x, -14, m.z)))
    WAIST[tag] = through(f0, f1, a0)
    AFT[tag] = through(a0, a1, Vector((3, 150, 1)))
FORE["Bulkhead"] = ((0, 1, 0), (0, Y0, 0))
WAIST["Fwd"], WAIST["Aft"] = ((0, -1, 0), (0, Y0, 0)), ((0, 1, 0), (0, Y1, 0))
AFT["Bulkhead"] = ((0, -1, 0), (0, Y1, 0))
AFT["Stern"] = ((.07, 1, -.03), (0, 49.5, 0))
CITADEL = {
    "Brow": ((.12, -.78, 1), (4, -21.5, 7.6)), "Roof": ((-.09, -.12, 1), (4, -4, 14.4)), "Rear": ((0, 1, .35), (2, -1.5, 12)),
    "Stbd": ((-1, -.30, .5), (-2.5, -6, 11)), "Port": ((1, -.10, .40), (10, -8, 11)), "Base": ((0, 0, -1), (0, 0, 4.0)),
}
ENGINE_HOUSE = {
    "Ramp": ((.05, -.6, 1.5), (0, 25, 9.4)), "Roof": ((-.10, .12, 1), (1, 30, 11.4)), "Rear": ((.1, 1, .7), (0, 43, 9)),
    "Stbd": ((-1, .16, .8), (-4.5, 30, 9)), "Port": ((1, .12, .8), (8.5, 30, 9)), "Base": ((0, 0, -1), (0, 0, 5)),
}
NOTE = {
    "Top": ((-.10, -.05, 1), (0, 0, 1.85)), "Glacis": ((.10, -.62, 1), (0, -2.6, 1.5)), "AftTop": ((.09, .30, 1), (0, 2.6, 1.72)),
    "Stbd": ((-1, -.10, .16), (-2.3, 0, 0)), "PortUpper": ((1, -.20, .62), (2.3, .5, .2)), "PortLower": ((1, -.12, -.5), (2.4, .5, -.2)),
    "BowStbd": ((-1, -1.1, -.05), (-1.7, -4.2, 0)), "BowPort": ((.8, -1, -.1), (1.2, -4.4, 0)),
    "Chin": ((-.05, -.75, -1), (0, -4.2, -1.2)), "Belly": ((0, 0, -1), (0, 0, -1.7)), "Stern": ((.12, 1, -.28), (0, 5.4, 0)),
}
IDLE = 240

# ================================================================ the ship
root = new_empty("UnspokenAnswer", None, size=6)
CELL = (7.2, 4.4)
fore, aft = Shell(FORE, 1.4, 2.6, 1.0, CELL), Shell(AFT, 1.4, 2.6, 1.0, CELL)
waist = Shell(WAIST, 1.4, 2.6, 1.0, CELL)
citadel = Shell(CITADEL, 1.4, 2.6, 1.0, CELL, skip=("Base",))
reactor = Shell(ENGINE_HOUSE, 1.4, 2.6, 1.0, CELL, skip=("Base",))
BLOCKS = (fore, waist, aft, citadel, reactor)
HULL = [p for s in BLOCKS for _, p in s.verts]
print("SIZE", [(round(min(p[i] for p in HULL), 1), round(max(p[i] for p in HULL), 1)) for i in range(3)])
total, moment = 0, Vector()                          # center of mass, taking the hull as evenly filled
for x_, y_, z_ in itertools.product(np.arange(-22, 16, .8), np.arange(-52, 51, 1.0), np.arange(-10, 18, .8)):
    v = Vector((x_, y_, z_))
    if any(s.inside(v) for s in BLOCKS):
        total, moment = total + 1, moment + v
COM = moment / total
print("CITADEL BASE BURIED", [(t, tuple(round(c, 1) for c in p), fore.inside(p)) for t, p in citadel.verts if "Base" in t])
print("COM", tuple(round(c, 2) for c in COM))

# ---- openings
HL, HH, HD = 14.5, 7.45, 15.4                        # the hangar takes visiting craft: 14 by 7 m clear
listen = fore.carve("TopStbd", (-11.6, -6.2, 4), 13, 7.4)
belly = fore.carve("BellyStbd", (-4.4, -18.0, -6), 7.6, 5.0)
hangar = fore.carve("FlankPort", (14.8, -6.2, 0), HL, HH)
roof = citadel.carve("Roof", (4.6, -8.6, 15), 6.6, 4.4)
VIEW_W, VIEW_H = 5.9, 3.5                            # the bridge window, seen from inside in build_bridge.py
view = citadel.carve("Brow", (5.35, -19.01, 9.38), VIEW_W, VIEW_H)
stern = aft.carve("Stern", (3.75, 49, 0), 14.2, 5.6)

# ---- attitude thrusters: four clusters round the bow, five round the stern, all behind shutters
THRUSTERS = [("BowTopStbd", fore, "ProwTopStbd", (2.5, -34.5, 3)), ("BowBellyStbd", fore, "ProwBellyStbd", (3.0, -34, -3)),
             ("BowPort", fore, "ProwFlankPort", (11, -31, -1)), ("BowBellyPort", fore, "ProwBellyPort", (8.8, -32.5, -4.5)),
             ("SternTopStbd", aft, "TopStbd", (-9.0, 44, 2)), ("SternBellyStbd", aft, "BellyStbd", (-8.0, 44, -3)),
             ("SternPort", aft, "FlankPort", (12.6, 43, 0)), ("SternTopPort", aft, "TopPort", (8.8, 45.5, 6)), ("SternBellyPort", aft, "BellyPort", (7.5, 43, -6))]
for i, (tag, shell, f, p) in enumerate(THRUSTERS):
    thruster_port(shell, f, p, root, tag, i * 4 + 1)


# ================================================================ weapons, all behind sliding facet plates
def shutters(fr, sx_, sy_, tag, clip_name, tone=BLACK):
    """Two armoured plates that slide apart under the skin."""
    for side in (-1, 1):
        ab = "A" if side < 0 else "B"
        leaf = new_empty(f"{tag}_Shutter_{ab}", root, fr @ T(side * sx_ / 4, 0, -.22), .4)
        bm = bmesh.new()
        box(bm, Matrix(), (sx_ / 2 - .03, sy_ - .06, .16), tone)
        for y in (-.32, 0, .32):
            box(bm, T(0, y * sy_, .09), (sx_ / 2 - .3, .14, .05), SILVER, False)
        finish(bm, f"{tag}_ShutterLeaf_{ab}", leaf)
        p0 = leaf.matrix_basis.translation.copy()
        keys(clip_name, leaf, "location", [(t, tuple(p0 + fr.col[0].xyz * side * h)) for t, h in ((1, 0), (25, sx_ / 2 - .08))])


hexa = lambda r, z, sx=1.0: [Vector((r * sx * math.cos(math.pi * (k + .5) / 3), r * math.sin(math.pi * (k + .5) / 3), z)) for k in range(6)]


def rebuttal(shell, facet, p, tag, index, aim):
    """Rebuttal beam turret: twin emitters under a faceted hood, lifting out of a well."""
    s = 3.2
    fr = shell.carve(facet, p, s, s)
    bm = bmesh.new()
    bay_box(bm, fr, s, s, 2.7, k=.5, lip=.08, sill=.4, lamps=False)
    turned(bm, fr, ((-2.65, 1.0), (-2.3, 1.0), (-2.3, .7), (-2.0, .7)), PLUM, 16)
    finish(bm, f"BeamTurret_{tag}_Well", root)
    shutters(fr, s, s, f"BeamTurret_{tag}", "Weapons_Deploy")
    d = Vector(aim)
    d = (d - fr.col[2].xyz * d.dot(fr.col[2].xyz)).normalized()
    lift = new_empty(f"BeamTurret_{tag}", root, basis(d, fr.col[2].xyz, fr @ Vector((0, 0, -1.9))), 1)   # local X is the line of fire
    bm = bmesh.new()
    turned(bm, Matrix(), ((-.3, .62), (.55, .62)), SILVER, 16)
    loft(bm, [hexa(1.0, .5), hexa(1.12, .7), hexa(.95, 1.15), hexa(.6, 1.4)], PLUM)
    for y in (-.42, .42):
        rod(bm, (.5, y, .85), (.95, y, .85), .19, BLACK, 12)
        rod(bm, (.95, y, .85), (1.36, y, .85), .11, SILVER, 12)
        turned(bm, basis(Y, X, (1.36, y, .85)), ((0, .11), (.04, .15), (.10, .15), (.10, .06), (.02, .05)), SILVER, 12, False)
        turned(bm, basis(Y, X, (1.37, y, .85)), ((0, .01), (.03, .06)), DRIVE, 8)
        box(bm, T(.72, y, 1.06), (.5, .1, .06), LIGHT, False)
    box(bm, T(.55, 0, 1.12) @ R(20, "Y"), (.3, .4, .2), GLASS)
    finish(bm, f"BeamTurret_{tag}_Hood", lift)
    for j, y in enumerate((-.42, .42)):
        exhaust_empty(f"Muzzle_{index * 2 + j + 1:02d}", lift, (1.5, y, .85), X, .6)
    p0 = lift.matrix_basis.translation.copy()
    keys("Weapons_Deploy", lift, "location", [(t, tuple(p0 + fr.col[2].xyz * h)) for t, h in ((1, 0), (22, 0), (55, 1.75))])
    collision(f"BeamTurret_{tag}", lift, [p_ for z in (-.3, 1.4) for p_ in hexa(1.1, z)])


rebuttal(fore, "ProwTopStbd", (.4, -27.5, 5), "DorsalFwd", 0, (-.4, -1, 0))
rebuttal(fore, "BellyPort", (8.8, -14.4, -7), "VentralFwd", 1, (.2, -1, 0))
rebuttal(aft, "TopStbd", (-9.5, 34, 4), "DorsalAft", 2, (-1, .5, 0))
rebuttal(aft, "BellyStbd", (-5.0, 34, -5), "VentralAft", 3, (-.3, 1, 0))


def postscript(shell, facet, p, tag, index):
    """Postscript launcher: twin cold-launch tubes that eject torpedoes straight out through the facet."""
    lx, ly = 3.4, 1.9
    fr = shell.carve(facet, p, lx, ly)
    bm = bmesh.new()
    bay_box(bm, fr, lx, ly, 4.5, k=.5, lip=.08, sill=.4, lamps=False)
    for j, x in enumerate((-.8, .8)):
        e = fr @ T(x, 0, 0)
        turned(bm, e, ((-4.4, .68), (-.75, .68), (-.7, .74), (-.55, .74), (-.55, .55), (-4.2, .55)), SILVER, 12, False)
        turned(bm, e, ((-4.25, .05), (-4.2, .55)), SHADOW, 12)
        turned(bm, e, ((-3.98, .10), (-3.4, .33), (-1.4, .33), (-.95, .18), (-.82, .04)), PLUM, 12)   # a round in the tube
        turned(bm, e, ((-1.6, .345), (-1.5, .345)), LIGHT, 12)
        for z in (-3.6, -2.4, -1.3):
            turned(bm, e, ((z - .07, .75), (z + .07, .75)), BLACK, 12)
        exhaust_empty(f"Launcher_{index * 2 + j + 1:02d}", root, e @ Vector((0, 0, -.55)), fr.col[2].xyz, 1)
    finish(bm, f"TorpedoLauncher_{tag}", root)
    shutters(fr, lx, ly, f"TorpedoLauncher_{tag}", "Weapons_Deploy", PLUM)


postscript(fore, "ProwBellyPort", (9.0, -25.8, -6), "Fwd", 0)
postscript(fore, "ProwBellyStbd", (-3.0, -26.7, -5), "Blade", 1)

# ---- Summons tractor emitter: four nested field frames on a tilting head, beside the hangar
fr = fore.carve("BellyPort", (8.8, -4.6, -7.5), 3.4, 3.4)
bm = bmesh.new()
bay_box(bm, fr, 3.4, 3.4, 2.6, k=.5, lip=.08, sill=.4, lamps=False)
box(bm, fr @ T(0, 0, -2.4), (1.6, 1.6, .4), SILVER)
finish(bm, "TractorWell", root)
shutters(fr, 3.4, 3.4, "Tractor", "Tractor_Deploy", PLUM)
pull = Vector((.72, 0, -.70)).normalized()
stem = new_empty("TractorStem", root, basis(Y, fr.col[2].xyz, fr @ Vector((0, 0, -1.55))), 1)
if (stem.matrix_basis.to_3x3() @ Y).x < 0:
    stem.matrix_basis = basis(-Y, fr.col[2].xyz, fr @ Vector((0, 0, -1.55)))
bm = bmesh.new()
turned(bm, Matrix(), ((-.6, .4), (.45, .4)), SILVER, 14)
for s in (-1, 1):
    box(bm, T(s * .5, 0, .55), (.16, .5, .7), SILVER)
box(bm, T(0, 0, .3), (1.2, .5, .2), SILVER)
finish(bm, "TractorStemPost", stem)
head = new_empty("TractorHeadPivot", stem, T(0, 0, .75), .6)
bm = bmesh.new()
rod(bm, (-.62, 0, 0), (.62, 0, 0), .13, SILVER, 10)
sq = lambda w, z: [Vector((x * w, y * w, z)) for x, y in ((-1, -.55), (-.55, -1), (.55, -1), (1, -.55), (1, .55), (.55, 1), (-.55, 1), (-1, .55))]
loft(bm, [sq(.5, -.12), sq(.95, .12), sq(1.05, .3)], PLUM)
for i, w in enumerate((1.0, .74, .48, .24)):
    z = .3 + .05 * i
    loft(bm, [sq(w, z), sq(w, z + .12), sq(w - .09, z + .12), sq(w - .09, z)], SILVER, False)
    loft(bm, [sq(w - .10, z + .02), sq(w - .10, z + .08), sq(w - .17, z + .08), sq(w - .17, z + .02)], LIGHT, False)
head_ob = finish(bm, "TractorHead", head)
tilt = math.atan2(-(stem.matrix_basis.inverted().to_3x3() @ pull).y, (stem.matrix_basis.inverted().to_3x3() @ pull).z)
exhaust_empty("Tractor_01", head_ob, (0, 0, .6), Z, 1)
p0 = stem.matrix_basis.translation.copy()
keys("Tractor_Deploy", stem, "location", [(t, tuple(p0 + fr.col[2].xyz * h)) for t, h in ((1, 0), (22, 0), (50, 1.7))])
keys("Tractor_Deploy", head_ob, "rotation_euler", [(t, (a, 0, 0)) for t, a in ((1, 0), (46, 0), (70, tilt))])


# -------- SHARED AIRLOCK
# rooms for two suited people
def clear_rooms(rm, prefixes, pad=.11):
    """Cuts beams and plating of neighbouring hull blocks out of an airlock's chamber, inner doorway and corridor."""
    bpy.context.view_layer.update()
    for ob in [o for o in bpy.context.scene.objects if o.type == "MESH" and o.name.startswith(prefixes)]:
        into_room = rm.inverted() @ ob.matrix_world
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        bm.transform(into_room)
        gone = 0
        for _, (x0, x1, y0, y1, z0, z1) in lock_rooms(rm)[1:]:
            lo, hi = Vector((x0 - pad, y0, z0 - pad)), Vector((x1 + pad, y1, z1 + pad))
            near = {f for f in bm.faces if all(max(v.co[k] for v in f.verts) > lo[k] and min(v.co[k] for v in f.verts) < hi[k] for k in range(3))}
            for k in range(3):
                for val in (lo[k], hi[k]):
                    if not near:
                        break
                    co, no = Vector((0, 0, 0)), Vector((0, 0, 0))
                    co[k], no[k] = val, 1
                    old = set(bm.faces)
                    bmesh.ops.bisect_plane(bm, geom=list(near) + list({e for f in near for e in f.edges}) + list({v for f in near for v in f.verts}), dist=1e-5, plane_co=co, plane_no=no)
                    near = {f for f in near if f.is_valid} | (set(bm.faces) - old)
            inside = [f for f in near if all(lo[k] < f.calc_center_median()[k] < hi[k] for k in range(3))]
            gone += len(inside)
            bmesh.ops.delete(bm, geom=inside, context="FACES")
        if gone:
            bm.transform(into_room.inverted())
            bm.to_mesh(ob.data)
            print("CLEARED", ob.name, gone, "faces out of an airlock")
        bm.free()


def suit_rack(bm, e):
    """An empty rack for one spacewalk suit, which would stand on it facing local -Y with its feet at the origin."""
    for x in (-.17, .17):                            # shoulder yoke, hip ring and boot plates
        rod(bm, e @ Vector((x, .14, 1.45)), e @ Vector((x, .42, 1.42)), .020, SILVER, 6)
        box(bm, e @ T(x * .7, -.02, .012), (.15, .32, .024), SILVER)
    rod(bm, e @ Vector((-.17, .40, 1.42)), e @ Vector((.17, .40, 1.42)), .024, SILVER, 6)
    rod(bm, e @ Vector((0, .40, .02)), e @ Vector((0, .40, 1.66)), .030, SILVER, 6)
    rod(bm, e @ Vector((0, .40, .98)), e @ Vector((0, .22, .98)), .022, SILVER, 6)
    box(bm, e @ T(0, .40, 1.68), (.24, .05, .06), LIGHT, False)


ROOMS = {}


def crew_airlock(root, i, shell, f, p, end=True):
    """Cuts the hatch into a facet and builds the furnished room and corridor behind it."""
    tag, lx, ly = f"Airlock_{i + 1:02d}", 1.5, 2.6
    fr = shell.carve(f, p, lx, ly)
    out = fr.col[2].xyz
    inward = -Vector((out.x, out.y, 0)).normalized()
    foot = min((fr @ Vector((0, s * ly / 2, 0)) for s in (-1, 1)), key=lambda q: q.z)
    rm = basis(inward.cross(Z), Z, foot + inward * .30 + Z * .06)       # room axes: x across, y inboard, z up
    ROOMS[tag] = rm
    bm = bmesh.new()
    bay_box(bm, fr, lx, ly, .75, k=.3, into=inward, lip=.05, sill=.2, lamps=False, frames=False)
    bm.faces.ensure_lookup_table()
    bm.faces.remove(bm.faces[4])                     # the sleeve is open at its inner end
    b_ = lambda x, y, z, sx, sy, sz, m, rot=Matrix(): box(bm, rm @ T(x, y, z) @ rot, (sx, sy, sz), m)
    W3, Y0_, Y1_, H3 = 1.75, .42, 3.30, 2.55
    for x in (-1, 1):                                # outer wall either side of the hatch, side walls, inner wall
        b_(x * (W3 + .75) / 2, Y0_ - .05, H3 / 2, W3 - .75, .10, H3, PLUM)
        b_(x * (W3 + .05), (Y0_ + Y1_) / 2, H3 / 2, .10, Y1_ - Y0_, H3, PLUM)
        b_(x * (W3 + .62) / 2, Y1_ + .06, H3 / 2, W3 - .62, .12, H3, PLUM)
        for y in (1.05, 1.75, 2.45):                 # frames and handholds
            b_(x * (W3 - .03), y, H3 / 2, .08, .07, H3, SILVER)
        rod(bm, rm @ Vector((x * .92, Y0_ + .10, .75)), rm @ Vector((x * .92, Y0_ + .10, 1.75)), .022, SILVER, 6)
        rod(bm, rm @ Vector((x * .80, Y1_ - .10, .75)), rm @ Vector((x * .80, Y1_ - .10, 1.75)), .022, SILVER, 6)
        b_(x * 1.15, 1.85, H3 - .05, .16, 2.3, .06, CABIN)
    b_(0, Y1_ + .06, 2.42, 1.26, .12, .26, SILVER)
    hz = ly * abs(fr.col[1].z) - .10                 # top of the hatch, as seen from the room
    upward = fr.col[1].xyz * (1 if fr.col[1].z > 0 else -1)
    lean = upward.dot(inward) / upward.z
    if lean > .1:                                    # the hull leans in over the room: panel its slope, beside and over the hatch
        yw = lambda z: lean * z - .06
        for x0, x1, z0 in ((-W3, -.75, (Y0_ + .06) / lean), (.75, W3, (Y0_ + .06) / lean), (-.75, .75, hz)):
            ends = [[rm @ Vector((x, yw(z) + d, z)) for z, d in ((z0, 0), (H3, 0), (H3, -.06), (z0, -.06))] for x in (x0, x1)]
            loft(bm, ends, PLUM)
            box(bm, rm @ T((x0 + x1) / 2, yw(z0) + .02, z0) , (x1 - x0, .06, .06), SILVER)
    elif hz < H3 - .06:
        b_(0, Y0_ - .05, (hz + H3) / 2, 1.5, .10, H3 - hz, PLUM)
        b_(0, Y0_ + .02, hz + .03, 1.4, .05, .05, SILVER)
    b_(0, (Y0_ + Y1_) / 2, -.04, W3 * 2, Y1_ - Y0_, .08, BLACK)
    b_(0, (Y0_ + Y1_) / 2, H3 + .04, W3 * 2, Y1_ - Y0_, .08, BLACK)
    for j in range(7):                               # steel tread strips for magnetic boots
        b_(0, Y0_ + .25 + j * .38, .006, 1.5, .20, .02, SILVER)
    rack = rm @ T(-1.34, 2.15, .10) @ R(90, "Z")     # one suit stands ready here, placed by the game; one is shut away in its locker
    suit_rack(bm, rack)
    new_empty(f"{tag}_SuitRack_01", root, rack, .5, "ARROWS")
    b_(-1.45, 1.15, 1.10, .54, .84, 2.0, BLACK)
    for z, h in ((.62, .96), (1.60, .92)):
        box(bm, rm @ T(-1.175, 1.15, z), (.04, .74, h), PLUM)
    box(bm, rm @ T(-1.150, 1.15, 1.72), (.02, .42, .16), GLASS, False)
    box(bm, rm @ T(-1.145, .86, 1.15), (.03, .04, .34), SILVER, False)
    box(bm, rm @ T(-1.150, 1.15, 1.95), (.02, .42, .03), LIGHT, False)
    for y in (1.15, 2.15):                           # stands and lamps, port side of the room
        b_(-1.36, y, .05, .62, .72, .10, SILVER)
        b_(-W3 + .04, y, 2.18, .10, .60, .05, LIGHT)
    b_(1.50, 1.65, .45, .46, 1.7, .08, PLUM)         # folding bench with tool lockers over it
    for y in (.95, 2.35):
        b_(1.55, y, .22, .30, .06, .44, SILVER)
    for j in range(3):
        b_(1.58, 1.08 + j * .57, 1.95, .30, .52, .50, BLACK)
        b_(1.42, 1.08 + j * .57, 1.95, .02, .40, .06, LIGHT if j == 1 else SILVER)
    for y, m in ((.95, SILVER), (1.65, SILVER), (2.35, SILVER)):     # breathing-gas bottles under the lockers
        rod(bm, rm @ Vector((1.62, y - .22, 1.32)), rm @ Vector((1.62, y + .22, 1.32)), .075, m, 8)
    b_(1.02, Y1_ - .05, 1.35, .34, .10, .56, BLACK)  # pressure controls beside the inner door
    b_(1.02, Y1_ - .11, 1.48, .26, .03, .16, GLASS)
    b_(1.02, Y1_ - .13, 1.48, .18, .02, .03, LIGHT)
    for j in range(3):
        b_(.93 + j * .09, Y1_ - .12, 1.26, .05, .05, .09, SILVER if j else RED)
    turned(bm, rm @ T(1.02, Y1_ - .10, 1.02) @ R(90, "X"), ((0, .11), (.04, .11), (.04, .08), (0, .08)), SILVER, 12, False)       # manual valve
    # a finished stretch of corridor behind the inner door
    C0, C1 = Y1_ + .12, Y1_ + 3.6
    for x in (-1, 1):
        b_(x * 1.05, (C0 + C1) / 2, .60, .12, C1 - C0, 1.2, BLACK)
        box(bm, rm @ T(x * .93, (C0 + C1) / 2, 1.80) @ R(-x * 12, "Y"), (.12, C1 - C0, 1.36), PLUM)
        b_(x * .97, (C0 + C1) / 2, 1.17, .05, C1 - C0, .05, LIGHT)
        rod(bm, rm @ Vector((x * .90, C0 + .2, 1.0)), rm @ Vector((x * .90, C1 - .2, 1.0)), .022, SILVER, 6)
        for j in range(3):
            b_(x * .96, C0 + .5 + j * 1.2, 1.25, .10, .10, 2.5, SILVER)
    b_(0, (C0 + C1) / 2, -.04, 2.0, C1 - C0, .08, PLUM)
    b_(0, (C0 + C1) / 2, 2.46, 1.7, C1 - C0, .08, BLACK)
    b_(0, (C0 + C1) / 2, 2.41, .30, C1 - C0 - .4, .04, CABIN)
    if end:                                          # a closed door to the rest of the ship
        b_(0, C1, 1.25, 2.0, .10, 2.5, PLUM)
        b_(0, C1 - .07, 1.10, 1.0, .06, 2.2, SILVER)
        b_(0, C1 - .11, 1.10, .84, .06, 2.04, BLACK)
        b_(0, C1 - .15, 1.35, .30, .03, .10, LIGHT)
    for s in (-1, 1):                                # status lights outside, by the hatch
        box(bm, fr @ T(s * .95, 0, .03), (.10, .7, .08), LIGHT, False)
    finish(bm, f"{tag}_Room", root)
    for word_, m, x in (("Safe", GREEN, -.34), ("Unsafe", GLASS, .34)):  # one lit, one dark; the game swaps the two when the room is emptied
        bm = bmesh.new()
        box(bm, rm @ T(x, Y1_ - .02, 2.42), (.50, .06, .10), m)
        box(bm, rm @ T(x, Y0_ + .02, 2.72 - .30), (.50, .06, .10), m)
        finish(bm, f"{tag}_Light_{word_}", root)
    for s in (-1, 1):                                # inner door: two leaves that part sideways into the wall
        ab = "A" if s < 0 else "B"
        leaf = new_empty(f"{tag}_InnerLeaf_{ab}", root, rm @ T(s * .31, Y1_ + .06, 1.14), .3)
        bm = bmesh.new()
        box(bm, Matrix(), (.61, .07, 2.28), PLUM)
        for z in (-.75, 0, .75):
            box(bm, T(0, 0, z), (.50, .10, .10), SILVER)
        box(bm, T(-s * .22, 0, .38), (.05, .11, .5), LIGHT)
        finish(bm, f"{tag}_InnerDoor_{ab}", leaf)
        collision(f"{tag}_InnerDoor_{ab}", leaf, box_points(Matrix(), (.61, .1, 2.28)))
        p0 = leaf.matrix_basis.translation.copy()
        keys(f"{tag}_Inner_Open", leaf, "location", [(t, tuple(p0 + rm.col[0].xyz * s * h)) for t, h in ((1, 0), (6, 0), (36, .60))])
    exhaust_empty(tag, root, fr.translation, out, 1)
    trigger(f"Trigger_{tag}", root, rm @ T(0, (Y0_ + Y1_) / 2, 1.25), (3.2, 2.6, 2.4))
    hinged_door(root, f"{tag}_Door", edge(fr, "-x", lx, ly), "-x", lx, ly, f"{tag}_Open", (1, 45), 112, k=.28, thick=.12, tone=PLUM, actuators=False)


# -------- END SHARED AIRLOCK
crew_airlock(root, 0, citadel, "Port", (10.94, -7.6, 8.8))       # one from the citadel onto the hull, one aft by the drive
crew_airlock(root, 1, aft, "FlankPort", (14, 27.3, 0))

in_citadel = lambda p: citadel.inside(p, -.3) or reactor.inside(p, -.3)
in_hull = lambda p: fore.inside(p, -.3) or aft.inside(p, -.3)
fore.build(root, "Fore", {"TopStbd": PLUM, "ProwBellyStbd": PLUM, "FlankPort": PLUM}, True, in_citadel)
aft.build(root, "Aft", {"TopStbd": PLUM, "BellyPort": PLUM}, True, in_citadel)
citadel.build(root, "Citadel", {"Brow": PLUM, "Port": PLUM}, True, in_hull)
reactor.build(root, "ReactorHouse", {"Ramp": PLUM}, True, in_hull)
guide = []
for shell, tag, buried in ((fore, "Fore", in_citadel), (aft, "Aft", in_citadel), (citadel, "Citadel", in_hull), (reactor, "ReactorHouse", in_hull)):
    guide += shell.joints(root, f"JointFrames_{tag}", buried)

# ================================================================ faster-than-light drive
# Angular field coils around a central core, hung on five longerons that also carry the hull loads.
corners = sorted((t for t, p in waist.verts if "Fwd" in t), key=lambda t: math.atan2(waist.inner(t, 0).z, waist.inner(t, 0).x))


def loop(depth, y):
    """The five corners of the midships section moved in by depth."""
    pts = []
    for t in corners:
        a, b = sorted(t - {"Fwd"})
        pts.append(Vector(np.linalg.solve(np.array([waist.n[a], waist.n[b], Y]), np.array([waist.d[a] - depth, waist.d[b] - depth, y]))))
    return pts


def frame_ring(bm, d_out, d_in, y, half, mat, bevel=.18):
    """A closed box-section frame following the hull section."""
    sect = [(d_out + bevel, -half), (d_out, -half + bevel), (d_out, half - bevel), (d_out + bevel, half), (d_in - bevel, half),
            (d_in, half - bevel), (d_in, -half + bevel), (d_in - bevel, -half)]
    loops = [loop(d, y + dy) for d, dy in sect]
    for a, b in zip(loops, loops[1:] + loops[:1]):
        bridge(bm, b, a, mat)


COILS = [5.7, 8.5, 11.3, 14.1]
AXIS_AT = lambda y: sum(loop(3.4, y), Vector()) / 5 * 1.0
bm = bmesh.new()
for y in COILS:
    frame_ring(bm, 2.45, 4.25, y, .75, BLACK)
    for dy in (-.86, .86):                           # pole shoes either side of each coil
        frame_ring(bm, 2.75, 3.95, y + dy, .14, SILVER, .05)
frame_ring(bm, 3.0, 4.2, 16.4, .35, PLUM)
frame_ring(bm, 1.9, 4.6, 18.3, .35, SILVER)
frame_ring(bm, 1.9, 4.6, 3.7, .35, SILVER)
for a, b in zip(loop(4.5, 3.2), loop(4.5, 18.8)):    # longerons at the five corners
    rod(bm, a, b, .42, SILVER, 8)
for a, b in zip(loop(5.3, 3.2), loop(5.3, 18.8)):
    rod(bm, a, b, .16, PLUM, 6)
for y0, y1 in zip([3.9] + COILS, COILS + [18.1]):    # diagonal bracing between the frames
    A, B = loop(4.5, y0 + .5), loop(4.5, y1 - .5)
    for i in range(5):
        rod(bm, A[i], B[(i + 1) % 5], .11, SILVER, 5)
for y in COILS:                                      # radial emitters pointing at the core
    P4, c = loop(4.2, y), AXIS_AT(y)
    for i in range(5):
        for u in (.25, .5, .75):
            p = P4[i].lerp(P4[(i + 1) % 5], u)
            if (c - p).length < 3.2:
                continue
            turned(bm, basis(Y, c - p, p), ((-.1, .34), (.35, .34), (.5, .2), (1.0, .14)), SILVER, 4)
for y in (4.9, 17.4):                                # capacitor banks against both bulkheads
    P5 = loop(5.0, y)
    for i in range(5):
        for u in (.2, .4, .6, .8):
            p = P5[i].lerp(P5[(i + 1) % 5], u)
            if (p - AXIS_AT(y)).length > 2.2:
                rod(bm, p - Y * .7, p + Y * .7, .28, PLUM, 5)
finish(bm, "FTL_CoilFrame", root)
c0, c1 = AXIS_AT(3.4), AXIS_AT(18.6)
bm = bmesh.new()
rod(bm, c0, c0 + Y * 1.6, 1.5, BLACK, 10)
rod(bm, c1, c1 - Y * 1.6, 1.5, BLACK, 10)
for i in range(5):
    a = 2 * math.pi * i / 5
    o = Vector((math.cos(a), 0, math.sin(a))) * 1.15
    rod(bm, c0 + o + Y * 1.4, c1 + o - Y * 1.4, .13, SILVER, 8)
for y in np.arange(5.6, 17, 1.4):
    turned(bm, basis(X, Y, AXIS_AT(float(y))), ((-.1, 1.0), (-.1, 1.3), (.1, 1.3), (.1, 1.0), (-.1, 1.0)), SILVER, 10, False)
finish(bm, "FTL_CoreCage", root)
core = new_empty("FTL_CoreGlow", root, T(*AXIS_AT(11)), 1)
bm = bmesh.new()
turned(bm, R(-90, "X"), ((-5.4, .08), (-4.6, .5), (-2.4, .72), (0, .82), (2.4, .72), (4.6, .5), (5.4, .08)), DRIVE, 10)
core_glow = finish(bm, "FTL_CoreGlowBody", core, Matrix.Diagonal((.22, 1, .22, 1)))
keys("FTL_Charge", core_glow, "scale", [(1, (.22, 1, .22)), (40, (.35, 1, .35)), (100, (.8, 1, .8)), (120, (1.0, 1, 1.0))])
for i, y in enumerate(COILS):                        # light rises out of the coil faces, bow to stern, in growing pulses
    c = AXIS_AT(y)
    e = new_empty(f"FTL_CoilGlow_{i + 1}", root, T(*c), 1)
    bm = bmesh.new()
    frame_ring(bm, 2.40, 4.30, y, .30, DRIVE, .02)
    bm.transform(T(*-c))
    dim, full = (.97, .5, .97), (1.0, 1.0, 1.0)      # the dim band sits inside the coil housing
    ob = finish(bm, f"FTL_CoilGlowBand_{i + 1}", e, Matrix.Diagonal((*dim, 1)))
    ks = [(1, dim)]
    for start in (6, 40):
        t = start + i * 6
        ks += [(t, dim), (t + 8, full), (t + 20, dim)]
    ks += [(80 + i * 5, dim), (92 + i * 5, full), (120, full)]
    keys("FTL_Charge", ob, "scale", ks)
    exhaust_empty(f"FTL_{i + 1:02d}", root, c, Y, 2)

# ---- the belt of heavy doors
FTL_ANGLE = 25                                       # wide enough to bare the coils, low enough to stay inside the shield
for name, f in waist.facets.items():
    if name in ("Fwd", "Aft"):
        continue
    pts, tags = f.pts, ["cut" if t in ("Fwd", "Aft") else t for t in f.tags]
    parts = [(pts, tags)]
    lo_y, hi_y = min(p[1] for p in pts), max(p[1] for p in pts)
    if hi_y - lo_y > 20:                             # the two blade facets carry a pair of doors each
        parts = [clip(pts, tags, (0, (lo_y + hi_y) / 2), d, "cut") for d in ((1, 0), (-1, 0))]
    for pts, tags in parts:
        tag = name if len(parts) == 1 else name + ("_Outer" if sum((f.fr @ Vector((*p, 0))).x for p in pts) / len(pts) < -9.5 else "_Inner")
        low, wall, rim, lip_, bed, field = waist.rings(f, pts, tags, ((1.0, 0, .26), (.24, 0, .26), (0, .2, .46), (0, .4, .66), (.1, .4, .66), (0, .42, .68)), gap=.5)
        a, b = [Vector((p.x, Y1 - .26, p.z)) - f.n * .45 for p in sorted(rim, key=lambda p: -p.y)[:2]]
        base = new_empty(f"FTLDoor_{tag}_Mount", root, basis(f.n.cross(Y), f.n, (a + b) / 2), 1)   # local y points forward along the leaf
        inv = base.matrix_basis.inverted()
        L_ = lambda ps: [inv @ p for p in ps]
        bm = bmesh.new()
        for q0, q1, m in ((low, wall, SHADOW), (wall, rim, SILVER), (rim, lip_, SILVER), (lip_, bed, SHADOW)):
            bridge(bm, L_(q0), L_(q1), m)
        poly(bm, L_(bed), SHADOW)
        poly(bm, L_(low)[::-1], BLACK)
        plates(bm, inv @ f.fr, [tuple((f.inv @ p).xy) for p in field], -.1, .1, CELL, .09, BLACK if name in ("TopPort", "BellyStbd") else PLUM)
        lows = L_(low)
        ys, z0 = max(p.y for p in lows), lows[0].z
        x0, x1 = max(p.x for p in lows if p.x < 0), min(p.x for p in lows if p.x > 0)
        xc, inner_w = (x0 + x1) / 2, x1 - x0
        for j in (-1, 0, 1):                         # three deep girders, tapering away from the hinge
            gx = xc + j * (inner_w / 2 - 1.0)
            loft(bm, [[Vector((gx + sx * w, y, z)) for sx, z in ((-1, z0 + .02), (-1, z0 - h), (1, z0 - h), (1, z0 + .02))][::-1]
                      for y, w, h in ((.5, .26, .75), (ys * .55, .22, .50), (ys - .7, .14, .22))], SILVER)
        for j in (-1, 1):                            # field mirrors: thick bevelled plates that throw the pulse back at the coils
            mx, mw = xc + j * (inner_w / 2 - 1.0) / 2, (inner_w / 2 - 1.0) / 2 - .55
            pad = lambda c, z: [Vector((mx + sx * (mw - c), y, z)) for sx, y in ((-1, 1.5 + c), (0, .9 + c), (1, 1.5 + c), (1, ys - 1.4 - c), (0, ys - .8 - c), (-1, ys - 1.4 - c))][::-1]
            loft(bm, [pad(0, z0 + .02), pad(0, z0 - .16), pad(.35, z0 - .34)], PLUM)
            box(bm, T(mx, ys / 2 + .1, z0 - .36), (.26, ys - 4.6, .10), LIGHT)
        kn = max(2, round(inner_w / 3))
        for j in range(kn):                          # hinge arms
            x = xc + ((j + .5) / kn - .5) * (inner_w - 1.0)
            rod(bm, (x - .45, 0, 0), (x + .45, 0, 0), .36, SILVER, 12)
            box(bm, T(x, .75, -.25), (.7, 1.5, .5), SILVER)
        frames, swing = swing_keys((1, 90), FTL_ANGLE)
        rams_x = [xc + s * (inner_w / 2 - 1.4) for s in (-1, 1)]
        for x in rams_x:
            box(bm, T(x, 6.8, z0 - .3), (.55, .8, .6), SILVER)
        door = finish(bm, f"FTLDoor_{tag}", base)
        collision(f"FTLDoor_{tag}", door, lows + L_(rim))
        keys("FTL_Doors_Open", door, "rotation_euler", [(t, (swing(t), 0, 0)) for t in frames], "LINEAR")
        bm = bmesh.new()
        for j in range(kn + 1):
            x = xc + min(max((j / kn - .5) * (inner_w - 1.0), -inner_w / 2 + .6), inner_w / 2 - .6)
            rod(bm, (x - .35, 0, 0), (x + .35, 0, 0), .32, BLACK, 12)
            box(bm, T(x, -.25, -.75), (.6, .55, 1.4), BLACK)
        rams(base, f"FTLDoor_{tag}", "FTL_Doors_Open", frames, swing, (0, 2.6, -2.9), (0, 6.8, z0 - .5), rams_x, 1.0, 1.7, bm)
        finish(bm, f"FTLDoor_{tag}_HingeMount", base)

# ================================================================ sensor bays
rise = lambda ob, fr, ks: [(t, tuple(ob.matrix_basis.translation + fr.col[2].xyz * h)) for t, h in ks]
# ---- the listening array, the reason the ship exists, fills the blade
bm = bmesh.new()
bay_box(bm, listen, 13, 7.4, 3.6)
for s in (-1, 1):
    for x in (-4.9, -3.2, 3.2, 4.9):
        box(bm, listen @ T(x, s * 2.8, -3.05), (1.3, 1.0, 1.0), PLUM)
        for j in range(4):
            box(bm, listen @ T(x - .45 + j * .3, s * 2.8, -2.5), (.12, .8, .14), SILVER, False)
    pipe(bm, [listen @ Vector(p) for p in ((-6.1, s * 1.9, -3.3), (6.1, s * 1.9, -3.3))], .09, SILVER)
box(bm, listen @ T(0, 0, -3.35), (2.6, 2.6, .5), SILVER)
finish(bm, "ListeningBay", root)
for s in ("-y", "+y"):
    inboard = ((s == "+y") == (listen.col[1].x > 0))
    hinged_door(root, f"ListeningBayDoor_{'Inboard' if inboard else 'Outboard'}", edge(listen, s, 13, 7.4), s, 13, 3.7, "ListeningArray_Deploy", (1, 70), 114, tone=PLUM)
sleeve = new_empty("ListeningMastSleeve", root, listen @ T(0, 0, -1.55))
bm = bmesh.new()
turned(bm, Matrix(), ((-1.6, .85), (-.05, .85), (0, .74)), PLUM, 16)
finish(bm, "ListeningMastSleeveTube", sleeve)
mast = new_empty("ListeningMast", root, listen @ T(0, 0, -1.5))
bm = bmesh.new()
turned(bm, Matrix(), ((-1.6, .66), (0, .66), (.05, .8), (.2, .8)), SILVER, 16)
for s in (-1, 1):
    box(bm, T(0, s * .55, .32), (.6, .18, .5), SILVER)
finish(bm, "ListeningMastTube", mast)
pivot = new_empty("ListeningArrayPivot", mast, T(0, 0, .42))
bm = bmesh.new()
rod(bm, (0, -.75, 0), (0, .75, 0), .16, SILVER, 12)
oct_ = lambda w, h, z, c=1.3: [Vector((x, y, z)) for x, y in ((-w + c, -h), (w - c, -h), (w, -h + c), (w, h - c), (w - c, h), (-w + c, h), (-w, h - c), (-w, -h + c))]
loft(bm, [oct_(5.6, 2.9, -.02), oct_(5.75, 3.05, .12), oct_(5.6, 2.9, .30)], SILVER)
loft(bm, [oct_(4.6, 2.0, -.16, 1.0), oct_(4.8, 2.2, -.02, 1.0)], PLUM)
for x, y, rr in ((0, 0, 1.75), (-3.0, .95, 1.15), (3.0, -.95, 1.15), (-2.75, -1.45, .85), (2.75, 1.45, .85), (-4.75, -.45, .72), (4.75, .45, .72)):
    turned(bm, T(x, y, .30), ((0, rr), (.34, rr), (.36, rr * .94), (.22, rr * .7), (.12, rr * .4), (.08, rr * .12)), PLUM, 20, False)     # nested receiver horns
    turned(bm, T(x, y, .30), ((.33, rr * 1.03), (.38, rr * 1.03), (.38, rr * .95)), SILVER, 20, False)
    turned(bm, T(x, y, .30), ((.05, rr * .13), (.55, rr * .10), (.62, rr * .20), (.68, rr * .06)), SILVER, 10)
    turned(bm, T(x, y, .30), ((.21, rr * .60), (.23, rr * .52)), LIGHT, 20, False)
array = finish(bm, "ListeningArray", pivot)
collision("ListeningArray", array, oct_(5.75, 3.05, -.1) + oct_(5.75, 3.05, .4))
keys("ListeningArray_Deploy", mast, "location", rise(mast, listen, ((1, 0), (62, 0), (110, 3.0))))
keys("ListeningArray_Deploy", sleeve, "location", rise(sleeve, listen, ((1, 0), (62, 0), (110, 1.5))))
keys("ListeningArray_Deploy", array, "rotation_euler", [(t, (0, math.radians(a), 0)) for t, a in ((1, 0), (100, 0), (135, -28))])

# ---- ventral survey telescope in a trunnion
bm = bmesh.new()
bay_box(bm, belly, 7.6, 5.0, 3.6)
for s in (-1, 1):
    box(bm, belly @ T(-1.4, s * 1.55, -2.6), (1.0, .35, 2.2), SILVER)
    turned(bm, belly @ T(-1.4, s * 1.34, -1.7) @ R(90, "X"), ((-.42, .36), (.42, .36)), PLUM, 16)
    for x in (1.7, 2.9):
        box(bm, belly @ T(x, s * 1.95, -3.05), (1.0, .8, 1.2), PLUM)
finish(bm, "SurveyBay", root)
for s, tag in (("-y", "A"), ("+y", "B")):
    hinged_door(root, f"SurveyBayDoor_{tag}", edge(belly, s, 7.6, 5.0), s, 7.6, 2.5, "SurveyTelescope_Deploy", (1, 70), 100)
scope = new_empty("SurveyTelescope", root, belly @ T(-1.4, 0, -1.7))
bm = bmesh.new()
f = R(90, "Y")
turned(bm, f, ((-1.9, .45), (-1.7, .7), (-.5, .74), (-.5, .88), (.5, .88), (.5, .78), (3.9, .78), (3.9, .68), (3.2, .64)), SILVER, 28, False)
turned(bm, f, ((-1.95, .2), (-1.9, .45)), PLUM, 28)
turned(bm, f, ((3.15, .3), (3.2, .64)), GLASS, 28)
for z in (1.2, 2.1, 3.0):
    turned(bm, f, ((z - .05, .82), (z + .05, .82)), BLACK, 28)
rod(bm, (0, -1.25, 0), (0, 1.25, 0), .2, SILVER, 14)
barrel = finish(bm, "TelescopeBarrel", scope)
keys("SurveyTelescope_Deploy", barrel, "rotation_euler", [(t, (0, math.radians(a), 0)) for t, a in ((1, 0), (72, 0), (120, -48))])

# ---- citadel roof: relay dish
bm = bmesh.new()
bay_box(bm, roof, 6.8, 4.6, 2.9)
box(bm, roof @ T(-.3, 0, -2.65), (1.8, 1.8, .4), SILVER)
for s in (-1, 1):
    box(bm, roof @ T(2.6, s * 1.4, -2.4), (1.0, 1.0, .9), PLUM)
finish(bm, "RelayBay", root)
for s in ("-y", "+y"):
    hinged_door(root, f"RelayBayDoor_{'A' if s == '-y' else 'B'}", edge(roof, s, 6.8, 4.6), s, 6.8, 2.3, "RelayDish_Deploy", (1, 70), 112, k=.8)
sleeve = new_empty("RelayMastSleeve", root, roof @ T(-.3, 0, -1.65))
bm = bmesh.new()
turned(bm, Matrix(), ((-1.15, .46), (-.05, .46), (0, .40)), BLACK, 16)
finish(bm, "RelayMastSleeveTube", sleeve)
dish_m = new_empty("RelayMast", root, roof @ T(-.3, 0, -1.6))
bm = bmesh.new()
turned(bm, Matrix(), ((-1.15, .36), (.05, .36), (.1, .45), (.22, .45)), SILVER, 16)
finish(bm, "RelayMastTube", dish_m)
pivot = new_empty("RelayDishPivot", dish_m, T(0, 0, .32))
bm = bmesh.new()
rod(bm, (0, -.5, 0), (0, .5, 0), .11, SILVER, 12)
prof = [(.10 + .15 * r * r, r) for r in (.2, .6, 1.0, 1.4, 1.75, 1.95)]
turned(bm, Matrix(), prof + [(z - .05, r) for z, r in prof[::-1]], PLUM, 28, False)
for i in range(12):
    f = R(i * 30, "Z")
    rod(bm, f @ Vector((.25, 0, -.02)), f @ Vector((1.9, 0, .56)), .03, SILVER, 5)
for i in range(3):
    f = R(i * 120, "Z")
    rod(bm, f @ Vector((1.3, 0, .36)), Vector((0, 0, .95)), .025, SILVER, 6)
turned(bm, T(0, 0, .85), ((0, .1), (.1, .18), (.25, .13)), GLASS, 12)
dish = finish(bm, "RelayDish", pivot)
keys("RelayDish_Deploy", dish_m, "location", rise(dish_m, roof, ((1, 0), (62, 0), (100, 2.3))))
keys("RelayDish_Deploy", sleeve, "location", rise(sleeve, roof, ((1, 0), (62, 0), (100, 1.15))))
keys("RelayDish_Deploy", dish, "rotation_euler", [(t, (0, math.radians(a), 0)) for t, a in ((1, 0), (92, 0), (120, 42))])

# ---- bridge window behind an armoured shutter in the citadel brow: three panes, as in build_bridge.py
bm = bmesh.new()
bay_box(bm, view, VIEW_W, VIEW_H, 1.0, k=.6, lip=.15, sill=.42, lamps=False)
for x, w in ((-1.8, 1.9), (0, 1.3), (1.8, 1.9)):
    box(bm, view @ T(x, 0, -.9), (w, 2.9, .08), GLASS)
for x in (-2.80, -.75, .75, 2.80):
    box(bm, view @ T(x, 0, -.8), (.2, 3.1, .3), SILVER)
for y in (-1.5, 1.5):
    box(bm, view @ T(0, y, -.8), (5.7, .18, .3), SILVER)
finish(bm, "BridgeWindow", root)
low_side = min(("-y", "+y"), key=lambda s: edge(view, s, VIEW_W, VIEW_H).translation.z)
hinged_door(root, "BridgeShutter", edge(view, low_side, VIEW_W, VIEW_H), low_side, VIEW_W, VIEW_H, "BridgeShutter_Open", (1, 60), 156, k=.7, thick=.26, tone=PLUM, actuators=False)

# ================================================================ main engines: three emitter engines behind louvres
E = .78
bm = bmesh.new()
bay_box(bm, stern, 14.2, 5.6, 6.6, lip=.25)
square = lambda f, w, z, c=.22: [f @ Vector((x * w / 2 * E, y * w / 2 * E, z * E)) for x, y in
                                 ((-1 + c, -1), (1 - c, -1), (1, -1 + c), (1, 1 - c), (1 - c, 1), (-1 + c, 1), (-1, 1 - c), (-1, -1 + c))]
g = bmesh.new()                                      # shared glow block: emitter tiles and a throat ring
for a in range(4):
    for b in range(4):
        box(g, T((a - 1.5) * .68 * E, (b - 1.5) * .68 * E, 0), (.60 * E, .60 * E, .3), DRIVE, False)
loft(g, [square(Matrix(), 3.35, .85), square(Matrix(), 3.45, 1.0), square(Matrix(), 3.2, 1.0), square(Matrix(), 3.1, .85)], DRIVE, False)
proto = finish(g, "DriveGlow", None)
glow_mesh = proto.data
bpy.data.objects.remove(proto)
for i in (-1, 0, 1):
    e = stern @ T(i * 4.55, 0, 0)
    q = lambda *v: e @ (Vector(v) * E)
    loft(bm, [square(e, w, z) for w, z in ((2.2, -8.1), (3.0, -7.5), (3.9, -7.0), (3.9, -5.6), (3.5, -5.4))], PLUM)
    loft(bm, [square(e, w, z) for w, z in ((3.7, -5.75), (3.7, -5.0), (3.0, -4.7), (3.0, -4.4))], SILVER, False)
    loft(bm, [square(e, w, z) for w, z in ((3.0, -4.4), (3.5, -3.6), (4.3, -2.2), (4.7, -1.5), (4.45, -1.5), (4.05, -2.2), (3.3, -3.6), (2.9, -4.3))], SILVER, False)
    poly(bm, square(e, 3.0, -4.3), SHADOW)
    for a in range(4):
        for b in range(4):
            box(bm, e @ T((a - 1.5) * .68 * E, (b - 1.5) * .68 * E, -4.24 * E), (.55 * E, .55 * E, .12), LIGHT if (a + b) % 5 == 0 else PLUM, False)
    for w, z in ((4.0, -3.0), (4.45, -2.2)):         # stiffening bands
        loft(bm, [square(e, w - .1, z - .12), square(e, w + .3, z - .12), square(e, w + .3, z + .12), square(e, w - .1, z + .12)], BLACK, False)
    for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1)):    # gimbal rams and thrust struts
        rod(bm, q(x * 1.75, y * 1.75, -5.2), q(x * 1.95, y * 1.95, -2.7), .11, SILVER, 6)
        rod(bm, q(x * 1.2, y * 1.2, -7.2), q(x * 2.6, y * 3.2, -8.3), .16, SILVER, 6)
    for x in (-1.2, 1.2):
        for y in (-1, 1):
            pipe(bm, [q(x, y * 1.9, -6.4), q(x, y * 2.7, -6.4), q(x, y * 2.7, -8.3)], .12, PLUM)
    ob = place(glow_mesh, f"DriveGlow_{i + 2}", root, e @ T(0, 0, -4.24 * E + .06) @ Matrix.Diagonal((.5, .5, .02, 1)))
    keys("Drive_Ignite", ob, "scale", [(1, (.5, .5, .02)), (12 + (i + 1) * 4, (.5, .5, .02)), (26 + (i + 1) * 4, (1, 1, .5)), (60, (1, 1, 1))])
    exhaust_empty(f"Main_{i + 2:02d}", root, e @ Vector((0, 0, -1.4 * E)), stern.col[2].xyz, 2)
for x in (-2.275, 2.275):
    box(bm, stern @ T(x, 0, -.8), (.22, 5.2, 1.2), BLACK)
for y in (-1.95, 1.95):                              # louvres hide the emitters from above and below
    v = stern @ T(0, y, -.6) @ Matrix.Rotation(math.copysign(.35, y), 4, "X")
    box(bm, v, (13.7, .18, 1.1), PLUM)
    box(bm, v @ T(0, 0, .56), (13.7, .24, .1), SILVER)
finish(bm, "MainEngines", root)
o, d = stern.translation, stern.col[2].xyz
print("THRUST LINE MISSES COM BY", round(((COM - o) - d * (COM - o).dot(d)).length, 2))

# ================================================================ surface equipment
bm = bmesh.new()


def flush_radiator(bm, fr, lx, ly):
    """Armoured radiator: slats set in a heavy frame, flush with the skin."""
    for s in (-1, 1):
        box(bm, fr @ T(0, s * (ly / 2 - .12), 0), (lx, .24, .12), SILVER, False)
        box(bm, fr @ T(s * (lx / 2 - .12), 0, 0), (.24, ly - .48, .12), SILVER, False)
    box(bm, fr, (lx - .4, ly - .4, .04), SHADOW, False)
    n = int((lx - .6) / .42)
    for i in range(n):
        box(bm, fr @ T((i - (n - 1) / 2) * .42, 0, .03) @ R(28, "Y"), (.30, ly - .55, .05), PLUM)
    box(bm, fr @ T(0, 0, .04), (lx - .4, .16, .12), SILVER, False)
    for s in (-1, 1):                                # the working fluid glows through between the fins
        box(bm, fr @ T(0, s * ly * .24, .035), (lx - .8, .10, .05), LIGHT, False)


def shield_node(bm, fr):
    turned(bm, fr, ((0, .85), (.10, .80), (.10, .55), (.22, .45), (.22, .28), (.12, .24)), SILVER, 6, False)
    turned(bm, fr, ((.06, .1), (.12, .24)), DRIVE, 6)


for shell, f, p, lx, ly in ((aft, "FlankPort", (13.5, 34.8, -.4), 10.4, 4.2), (aft, "BellyStbd", (-9, 25.5, -4.5), 8, 5),
                            (aft, "TopStbd", (-13.0, 26, 3), 8, 5), (reactor, "Roof", (1, 34.8, 11), 7.5, 4.0)):
    flush_radiator(bm, shell.claim(f, p, lx / 2, ly / 2), lx, ly)
NODES = [(fore, "ProwTopPort", (9.5, -26.5, 4)), (fore, "ProwBellyStbd", (-9, -25.6, -3)), (fore, "ProwTopStbd", (-7.5, -26, 3)), (fore, "BellyPort", (8, .3, -7.8)),
         (aft, "BellyPort", (9, 25, -7)), (aft, "TopStbd", (-14.5, 38, 2)), (aft, "BellyStbd", (-12.5, 37, -2)), (aft, "TopPort", (12.6, 30, 6)),
         (citadel, "Stbd", (-3, -5.5, 10.5)), (fore, "ProwFlankPort", (12.4, -21, -2.5))]
for shell, f, p in NODES:
    shield_node(bm, shell.claim(f, p, .85, .85))
for shell, f, p in ((fore, "ProwTopStbd", (5.2, -40.0, 1)), (aft, "BellyStbd", (-1.5, 25, -8)), (aft, "TopStbd", (-7.0, 40, 5))):
    access_hatch(bm, shell.claim(f, p, 1.3, 1.2))
PORT1, PORT2 = aft.claim("FlankPort", (14.6, 23.4, 0), 1.6, 1.6), aft.claim("BellyPort", (7.5, 33, -7), 1.6, 1.6)

# ---- escape pods: eight people each, behind blow-off hatches
hexr = lambda r, z: [Vector((r * math.cos(math.pi * (k + .5) / 3), r * math.sin(math.pi * (k + .5) / 3), z)) for k in range(6)]
for i, (shell, f, p) in enumerate(((fore, "BellyStbd", (-1.0, -.8, -8)), (fore, "BellyStbd", (-5.0, -.8, -7)), (fore, "BellyStbd", (-9.0, -.8, -5)),
                                   (aft, "TopPort", (10.9, 22.8, 7)), (aft, "TopPort", (10.9, 26.2, 7)), (aft, "BellyStbd", (-1.4, 40.6, -7)))):
    e = shell.claim(f, p, 1.45, 1.4)
    at = lambda q: [e @ v for v in q]
    loft(bm, [at(hexr(1.45, 0)), at(hexr(1.40, .10)), at(hexr(1.18, .10)), at(hexr(1.18, .01))], SILVER, False)
    loft(bm, [at(hexr(1.10, .01)), at(hexr(1.10, .10)), at(hexr(1.0, .15))], PLUM)
    loft(bm, [at(hexr(.62, .15)), at(hexr(.62, .19)), at(hexr(.50, .19)), at(hexr(.50, .15))], LIGHT, False)
    for a in range(6):                               # explosive bolts and hand holds
        turned(bm, e @ R(a * 60 + 30, "Z") @ T(1.29, 0, .10), ((0, .08), (.06, .06)), BLACK, 4)
    box(bm, e @ T(0, 0, .19), (.5, .09, .08), SILVER, False)
    exhaust_empty(f"Escape_{i + 1:02d}", root, e.translation, e.col[2].xyz, 1)

# ---- spacewalk rails, leading from the airlocks to the weapons, the drive, the sensors and the bay
grabs = 0
for shell, f, p, ln, turn in ((fore, "ProwFlankPort", (11.8, -28.6, .2), 3.0, 0), (fore, "ProwFlankPort", (12.6, -23.0, .9), 3.0, 0), (citadel, "Port", (10.4, -10.6, 8.9), 2.6, 0), (citadel, "Port", (10.4, -4.4, 8.9), 2.6, 0), (fore, "TopPort", (13.4, -7.6, 6.2), 9.0, 0),
                              (fore, "ProwTopPort", (7.6, -31.5, 3), 7.0, 0), (aft, "FlankPort", (14, 33.5, 3.2), 9.0, 0), (aft, "TopPort", (12.6, 22.5, 6), 5.0, 0), (aft, "FlankPort", (14, 25.6, .6), 2.0, 90),
                              (aft, "TopStbd", (-5.4, 27.6, 7), 4.6, 0), (aft, "TopStbd", (-6.6, 34.0, 6), 5.0, 0), (aft, "TopStbd", (-8.6, 21.3, 5), 3.6, 90), (aft, "TopStbd", (-15.4, 21.3, 3), 3.6, 90),
                              (fore, "TopStbd", (-3.6, -4.0, 7), 9.0, 0), (fore, "TopStbd", (-11.6, 1.3, 4), 10.0, 90), (fore, "ProwTopStbd", (-1.9, -23.2, 6), 2.6, 0),
                              (fore, "BellyStbd", (-13.0, -8.8, -3), 3.4, 0), (fore, "BellyStbd", (-9.4, -7.4, -5), 8.0, 0), (fore, "BellyStbd", (-13.0, .6, -4), 3.4, 90),
                              (fore, "BellyPort", (6.0, -5.4, -8), 9.0, 0), (fore, "BellyPort", (12.4, -5.4, -6), 10.0, 0),
                              (aft, "BellyPort", (9.9, 33, -7), 6.0, 0), (aft, "BellyStbd", (-3.8, 28.6, -7), 4.0, 0)):
    e = shell.claim(f, p, *((ln / 2, .12) if turn == 0 else (.12, ln / 2))) @ R(turn, "Z")
    n = max(2, round(ln / 1.5))
    a, b = e @ Vector((-ln / 2, 0, .2)), e @ Vector((ln / 2, 0, .2))
    rod(bm, a, b, .035, SILVER, 5)
    for i in range(n + 1):
        q = a.lerp(b, i / n)
        rod(bm, q - e.col[2].xyz * .2, q, .03, SILVER, 4)
    for q in (a.lerp(b, .08), a.lerp(b, .92)):
        grabs += 1
        exhaust_empty(f"Grab_{grabs:02d}", root, q, e.col[2].xyz, .4)

# ---- a one-piece armoured prow closes the point where all the facets meet
CAP = -45.4
ns = {a: v for a, v in fore.n.items() if a.startswith("Prow")}
ds = {a: fore.d[a] + .07 for a in ns}
ns["cut"], ds["cut"] = Y, CAP
cap_pts = corners_of(ns, ds)
middle = sum((p for _, p in cap_pts), Vector()) / len(cap_pts)
for a in ns:
    face = [p for t, p in cap_pts if a in t]
    if len(face) > 2:
        u = ns[a].cross(X if abs(ns[a].x) < .8 else Y).normalized()
        w, o = ns[a].cross(u), sum(face, Vector()) / len(face)
        face.sort(key=lambda p: math.atan2((p - o).dot(w), (p - o).dot(u)))
        poly(bm, face, SHADOW if a == "cut" else PLUM if "Top" in a else BLACK)
        if a == "cut":
            ring_, big = face, [o + (p - o) * 1.012 for p in face]
            loft(bm, [big, [p + Y * .5 for p in big]], SILVER)
docking_port(bm, PORT1)
docking_port(bm, PORT2)
aperture(bm, fore.frame("ProwFlankPort", (10.6, -36.6, -1)), [(-2.4, -.75), (2.4, -1.1), (2.4, 1.1), (-2.4, .75)])
aperture(bm, fore.frame("ProwBellyStbd", (4.0, -40.5, -3)), [(-2.0, -.8), (2.0, -1.3), (2.0, 1.3), (-2.0, .8)])
aperture(bm, citadel.frame("Stbd", (-3, -10, 11)), [(-3.2, -.9), (3.2, -.9), (2.4, .9), (-2.4, .9)])
aperture(bm, citadel.claim("Port", (10, -13.4, 10.2), 2.4, .8), [(-2.4, -.8), (2.4, -.8), (1.8, .8), (-1.8, .8)])
aperture(bm, citadel.frame("Rear", (3, -1, 12.4)), [(-1.9, -.7), (1.9, -.7), (1.4, .7), (-1.4, .7)])
for shell, f, p, m in ((fore, "TopStbd", (-18.6, .4, 1), GREEN), (fore, "BellyStbd", (-18.6, .4, -1), GREEN), (fore, "ProwFlankPort", (12.8, -24.5, 2.5), RED), (aft, "FlankPort", (12.4, 46, 2.2), RED),
                       (aft, "Stern", (-6.5, 49.5, .5), CABIN), (aft, "Stern", (4, 49.5, 4.5), CABIN), (citadel, "Roof", (6.6, -4.4, 16), RED), (citadel, "Roof", (1.0, -4.4, 16), GREEN)):
    e = shell.frame(f, p)                            # flush running lights
    turned(bm, e, ((0, .30), (.08, .30), (.08, .17)), SILVER, 12, False)
    turned(bm, e, ((.03, .17), (.10, .14), (.14, .06)), m, 12)
finish(bm, "SurfaceEquipment", root)

# ================================================================ the hangar
# -------- SHARED HANGAR
CRAFT_Y = 8.0                                        # craft centre inboard of the sill
LIFT = 0.6                                           # a craft rises this far off the deck before it moves out


def clear_opening(root, deck, HL, HH):
    """Presses the frame members behind the joints out of the bay's opening: under the deck or above the ceiling."""
    inv = deck.inverted()
    half = HL / 2 + .25
    for ob in root.children_recursive:
        if ob.type != "MESH" or not ob.name.startswith("JointFrames_"):
            continue
        m = inv @ ob.matrix_basis
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        bm.transform(m)
        near = lambda v: abs(v.co.x) <= half + 6 and -3 < v.co.y < 5 and -.06 < v.co.z < HH + .06
        if any(near(v) for v in bm.verts):
            for x in (-half, half):
                bmesh.ops.bisect_plane(bm, geom=[*bm.verts, *bm.edges, *bm.faces], plane_co=(x, 0, 0), plane_no=(1, 0, 0), dist=1e-4)
            for v in bm.verts:
                if abs(v.co.x) <= half + 1e-3 and -3 < v.co.y < 5 and -.06 < v.co.z < HH + .06:
                    v.co.z = -.06 if v.co.z < HH / 2 else HH + .06
            bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-4)
            bm.transform(m.inverted())
            bm.to_mesh(ob.data)
        bm.free()


def furnish_hangar(root, name, nn, door, clip_name, hangar, HL, HH, HD):
    """A working small-craft bay behind an opening: deck, launch control, stores, crane, force field and door.
    Returns the deck frame, the flight direction into the bay, the direction of the bay's own +Y along the hull and the edge rails."""
    n = hangar.col[2].xyz
    into = -Vector((n.x, n.y, 0)).normalized()
    bm = bmesh.new()
    step = bay_box(bm, hangar, HL, HH, HD + 1.9, into=into, lip=.17, sill=.55)
    low = min((hangar @ Vector((0, s * HH / 2, 0)) for s in (-1, 1)), key=lambda p: p.z)
    deck = basis(into.cross(Z), Z, low)                  # deck frame: x across, y inboard, z up
    DX = 1 if deck.col[0].xyz.dot(Y) > 0 else -1
    clear_opening(root, deck, HL, HH)
    for i in range(7):                                   # deck plates
        for j in range(7):
            box(bm, deck @ T((i - 3) * 2.0, 1.6 + j * 2.05, .02), (1.94, 1.99, .04), BLACK if (i + j) % 2 else PLUM, False)
    box(bm, deck @ T(0, 8, .05), (.12, 14.2, .03), LIGHT, False)     # centre line and stop bar
    for x in (-3.6, 3.6):
        for j in range(9):
            box(bm, deck @ T(x, 1.4 + j * 1.6, .05), (.14, .8, .03), CABIN, False)
    box(bm, deck @ T(0, CRAFT_Y + 6.4, .05), (4.5, .2, .03), LIGHT, False)
    for i in range(24):                                  # a dashed keep-clear outline round the landing area
        a = i * 15
        q = Vector((4.6 * math.cos(math.radians(a)), CRAFT_Y + 6.2 * math.sin(math.radians(a)), .05))
        box(bm, deck @ T(*q) @ R(a, "Z"), (.12, .8, .03), CABIN, False)

    def wall(x0, x1, z0, z1, m=PLUM, y=HD, t=.18):
        box(bm, deck @ T((x0 + x1) / 2, y + t / 2, (z0 + z1) / 2), (x1 - x0, t, z1 - z0), m)

    W2, TOP = HL / 2, HH - .1
    WX0, WX1, WZ0, WZ1 = -3.4, 3.4, 3.5, 5.5               # launch control: a real lit room behind the inboard wall
    wall(-W2, W2, 0, WZ0)
    wall(-W2, W2, WZ1, TOP)
    wall(-W2, WX0, WZ0, WZ1)
    wall(WX1, W2, WZ0, WZ1)
    for z in (WZ0, WZ1):
        wall(WX0 - .15, WX1 + .15, z - .1, z + .1, SILVER, HD - .08, .3)
    for i in range(5):
        x = WX0 + (WX1 - WX0) * i / 4
        wall(x - .06, x + .06, WZ0, WZ1, SILVER, HD - .04, .16)
    box(bm, deck @ T(0, HD + 1.0, WZ0 - .1), (7, 1.7, .1), BLACK)
    box(bm, deck @ T(0, HD + 1.0, WZ1 + .06), (6.6, 1.2, .08), CABIN)
    for x in (-2.3, 0, 2.3):                             # desks, displays and chairs
        box(bm, deck @ T(x, HD + .5, WZ0 + .45) @ R(-18, "X"), (1.7, .5, .1), BLACK)
        for i in (-1, 0, 1):
            box(bm, deck @ T(x + i * .5, HD + .5, WZ0 + .52) @ R(-18, "X"), (.4, .3, .04), LIGHT, False)
        box(bm, deck @ T(x, HD + 1.15, WZ0 + .45), (.5, .5, .1), PLUM)
        box(bm, deck @ T(x, HD + 1.4, WZ0 + .8), (.5, .1, .7), PLUM)
        box(bm, deck @ T(x, HD + 1.8, WZ0 + 1.2), (1.6, .06, .8), GLASS)
    for x, w in ((-5.2, 1.4), (5.2, 1.4)):               # crew doors either side
        wall(x - w / 2 - .16, x + w / 2 + .16, 0, 2.5, SILVER, HD - .06, .1)
        wall(x - w / 2, x - .02, .06, 2.3, BLACK, HD - .10, .08)
        wall(x + .02, x + w / 2, .06, 2.3, BLACK, HD - .10, .08)
        wall(x - .5, x + .5, 2.62, 2.74, LIGHT, HD - .08, .1)
        wall(x + w / 2 + .3, x + w / 2 + .55, 1.1, 1.5, LIGHT, HD - .06, .08)
    for i in range(6):                                   # suit lockers between the doors
        x = -2.75 + i * 1.1
        wall(x - .5, x + .5, .1, 2.2, BLACK, HD - .45, .45)
        wall(x - .4, x + .4, .25, 2.05, SILVER, HD - .49, .05)
        wall(x - .25, x + .25, 1.55, 1.75, CABIN if i % 2 else GLASS, HD - .52, .04)
    for sx in (-1, 1):
        X_ = sx * (W2 - .55)
        for y, h, m in ((12.6, 1.1, PLUM), (13.9, 1.1, BLACK)):          # cargo, strapped down in the inboard corners
            box(bm, deck @ T(X_ - sx * .1, y, h / 2 + .06), (1.1, 1.1, h), m)
            for d in (-.3, .3):
                box(bm, deck @ T(X_ - sx * .1, y + d, h / 2 + .07), (1.14, .08, h + .04), SILVER)
        box(bm, deck @ T(X_ - sx * .1, 12.6, 1.6), (.9, .9, .8), SILVER)
        box(bm, deck @ T(X_ + sx * .1, 4.4, .55), (.6, 2.2, 1.0), PLUM)  # service cabinets, hose reels and a tool rack
        box(bm, deck @ T(X_ + sx * .1, 4.4, 1.09), (.66, 2.3, .08), SILVER)
        for y in (3.7, 4.4, 5.1):
            box(bm, deck @ T(X_ - sx * .22, y, .6), (.05, .5, .7), BLACK)
        turned(bm, deck @ T(X_ + sx * .1, 7.4, 1.3) @ R(90, "Y"), ((-.25, .55), (-.2, .55), (-.2, .4), (.2, .4), (.2, .55), (.25, .55)), SILVER, 16)
        pipe(bm, [deck @ Vector(p) for p in ((X_, 7.4, .9), (X_ - sx * .1, 7.9, .3), (X_ - sx * .1, 8.9, .3), (X_ + sx * .1, 9.4, 1.0))], .07, BLACK)
        box(bm, deck @ T(X_ + sx * .4, 9.6, 1.6), (.14, 1.6, 1.4), BLACK)
        for i in range(5):
            rod(bm, deck @ Vector((X_ + sx * .28, 9.0 + i * .3, 1.2)), deck @ Vector((X_ + sx * .28, 9.0 + i * .3, 1.2 + .3 + .12 * (i % 3))), .04, SILVER, 6)
        box(bm, deck @ T(sx * 4.0, 8, HH - .20), (.4, 11, .10), CABIN)   # ceiling lamps
        box(bm, deck @ T(sx * 2.0, 8, HH - .17), (.18, 14, .2), SILVER)
    box(bm, deck @ T(0, 13.4, HH - .42), (4.6, .5, .3), PLUM)            # overhead crane parked inboard
    box(bm, deck @ T(.6, 13.4, HH - .68), (.8, .7, .3), SILVER)
    rod(bm, deck @ Vector((.6, 13.4, HH - 1.3)), deck @ Vector((.6, 13.4, HH - .8)), .05, SILVER, 6)
    turned(bm, deck @ T(.6, 13.4, HH - 1.45), ((0, .16), (.2, .16)), LIGHT, 8)
    finish(bm, name, root)
    rim_pts = [hangar @ Vector((x * (HL / 2 - .17), y * (HH / 2 - .17), 0)) + step * .66 for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    bm = bmesh.new()                                     # emitter strips round the sill, and the field itself
    for a, b in zip(rim_pts, rim_pts[1:] + rim_pts[:1]):
        box(bm, basis(b - a, hangar.col[2].xyz, (a + b) / 2), ((b - a).length - .3, .10, .16), LIGHT)
    finish(bm, f"BayFieldEmitters_{nn:02d}", root)
    energy_quad(f"BayField_{nn:02d}", root, rim_pts)
    bm = bmesh.new()                                     # approach lights under and beside the opening
    up_y = 1 if hangar.col[1].z > 0 else -1
    for s in (-1, 1):
        for i in range(6):
            box(bm, hangar @ T(s * (HL / 2 + .35), (i - 2.5) * 1.1, .02), (.16, .5, .1), LIGHT, False)
    for i in range(10):
        box(bm, hangar @ T((i - 4.5) * 1.35, -up_y * (HH / 2 + .35), .02), (.5, .14, .1), LIGHT, False)
    finish(bm, f"ApproachLights_{nn:02d}", root)
    up_side = "+y" if up_y > 0 else "-y"
    hinged_door(root, door, edge(hangar, up_side, HL, HH), up_side, HL, HH, clip_name, (1, 90), 100, tone=PLUM)
    return deck, into, DX, up_y


# -------- END SHARED HANGAR
deck, into, DX, up_y = furnish_hangar(root, "Hangar", 1, "BayDoor", "BayDoor_Open", hangar, HL, HH, HD)
low = deck.translation

# ---- collision: convex blocks around the open bay
from types import SimpleNamespace


def block(name, extra):
    ns, ds = dict(fore.n), dict(fore.d)
    for i, (n_, p) in enumerate(extra):
        ns[f"e{i}"], ds[f"e{i}"] = Vector(n_).normalized(), Vector(n_).normalized().dot(Vector(p))
    hollow(name, root, SimpleNamespace(n=ns, d=ds), lock_rooms(ROOMS["Airlock_01"]))


dx, dy_, lo_p = deck.col[0].xyz * DX, deck.col[1].xyz, deck.translation
side_a, side_b = lo_p - dx * HL / 2, lo_p + dx * HL / 2
strip = [(-dx, side_a), (dx, side_b)]
ceil_p = lo_p + Z * (HH * abs(hangar.col[1].z))
block("Fore_Prow", [(dx, side_a)])
block("Fore_Aft", [(-dx, side_b)])
block("Fore_UnderBay", strip + [(Z, lo_p)])
block("Fore_OverBay", strip + [(-Z, ceil_p)])
block("Fore_Inboard", strip + [(-dy_, lo_p + dy_ * (HD + .1)), (-Z, lo_p), (Z, ceil_p)])
collision("DriveChamber", root, loop(2.4, Y0) + loop(2.4, Y1))
collision("ReactorHouse", root, [p for _, p in reactor.verts])
clear_rooms(ROOMS["Airlock_01"], ("Fore_", "JointFrames_"))
clear_rooms(ROOMS["Airlock_02"], ("JointFrames_",))
ob = bpy.data.objects["Citadel_Port"]                # the opening's lower return wall slants up through the airlock's floor
to_room = ROOMS["Airlock_01"].inverted() @ ob.matrix_world
bm = bmesh.new()
bm.from_mesh(ob.data)
through = [f for f in bm.faces if (lambda q: max(v.z for v in q) > .02 and min(v.z for v in q) < -.5 and max(v.y for v in q) > 1.5 and max(abs(v.x) for v in q) < .9)([to_room @ v.co for v in f.verts])]
print("AIRLOCK floor cleared of", len(through), "faces")
bmesh.ops.delete(bm, geom=through, context="FACES")
bm.to_mesh(ob.data)
bm.free()
hollow("Citadel", root, citadel, lock_rooms(ROOMS["Airlock_01"]))
hollow("Aft", root, aft, lock_rooms(ROOMS["Airlock_02"]))
trigger("Trigger_01", root, deck @ T(0, HD / 2, 3.5), (HL - .6, HD - .6, 6.6))


def port_frame(fr, reach=.26):
    """The middle of a docking collar's face, and the way out of it."""
    return fr.translation + fr.col[2].xyz * reach, fr.col[2].xyz


exhaust_empty("Port_01", root, *port_frame(PORT1), 1.5)
exhaust_empty("Port_02", root, *port_frame(PORT2), 1.5)

# ================================================================ the Sealed Note
note_root = new_empty("SealedNote", None, size=1.5)
NK = .16
note = Shell(NOTE, .13, .2, NK, (1.7, 1.05))
visor = note.carve("Glacis", (-.35, -3.45, 1), 1.15, 2.2)
port_hatch = note.carve("Stbd", (-2.4, -.55, .15), 1.25, 2.35)
drive = note.carve("Stern", (.45, 5.3, .0), 3.4, 1.3)
wells = [note.carve("Belly", p, 2.2, .5) for p in ((-.45, -2.0, -1.7), (-1.5, 2.6, -1.7), (1.35, 2.6, -1.7))]
for i, (tag, f, p) in enumerate((("BowStbd", "BowStbd", (-1.5, -4.5, -.35)), ("BowPort", "BowPort", (1.2, -4.5, -.22)), ("BowTop", "Top", (.35, -.75, 1.9)), ("BowChin", "Chin", (-.6, -4.0, -1.1)),
                                  ("SternStbd", "Stbd", (-2.4, 4.7, .2)), ("SternPort", "PortLower", (2.3, 4.5, -.6)), ("SternTop", "AftTop", (1.6, 4.4, 1.3)), ("SternBelly", "Belly", (-.1, 4.15, -1.7)))):
    thruster_port(note, f, p, note_root, f"Note_{tag}", i * 4 + 1, .28)
note.build(note_root, "Note", {"Glacis": PLUM, "Stbd": PLUM, "PortLower": PLUM, "Belly": PLUM})
note.joints(note_root, "Note_JointFrames")

bm = bmesh.new()                                     # cockpit seen through the framed window
bay_box(bm, visor, 1.15, 2.2, 1.0, k=.2, lip=.05, sill=.13)
fwd = 1 if visor.col[0].y < 0 else -1                # local x that points to the bow
for y in (-.55, .55):
    box(bm, visor @ T(-fwd * .18, y, -.72), (.5, .5, .1), PLUM)
    box(bm, visor @ T(-fwd * .42, y, -.5), (.12, .5, .6), PLUM)
    box(bm, visor @ T(fwd * .42, y, -.5), (.18, .75, .18), BLACK)
    for j in range(3):
        box(bm, visor @ T(fwd * .40, y - .22 + j * .22, -.39), (.10, .16, .02), LIGHT)
for y in (-1.02, 0, 1.02):                           # window mullions
    box(bm, visor @ T(0, y, -.17), (1.08, .06, .05), SILVER)
for x in (-.49, .49):
    box(bm, visor @ T(x, 0, -.17), (.06, 2.1, .05), SILVER)
finish(bm, "Note_Cockpit", note_root)
bm = bmesh.new()                                     # airlock behind the side hatch
bay_box(bm, port_hatch, 1.25, 2.35, .9, k=.3, lip=.05, sill=.08)
box(bm, port_hatch @ T(0, 0, -.86), (.8, 1.7, .06), PLUM)
box(bm, port_hatch @ T(.25, 0, -.8), (.05, .4, .06), SILVER)
finish(bm, "Note_Airlock", note_root)
bm = bmesh.new()
bay_box(bm, drive, 3.4, 1.3, 1.1, k=.3, lip=.05, sill=.12, lamps=False)
rect8 = lambda e, w, h, z: [e @ Vector((x * w / 2, y * h / 2, z)) for x, y in ((-.86, -1), (.86, -1), (1, -.7), (1, .7), (.86, 1), (-.86, 1), (-1, .7), (-1, -.7))]
for i in (-1, 1):
    e = drive @ T(i * .85, 0, 0)
    loft(bm, [rect8(e, 1.1, .7, -1.08), rect8(e, 1.2, .8, -.95), rect8(e, 1.2, .8, -.7)], PLUM)
    loft(bm, [rect8(e, 1.1, .7, -.7), rect8(e, 1.3, .95, -.3), rect8(e, 1.42, 1.06, -.08), rect8(e, 1.34, .98, -.08), rect8(e, 1.2, .86, -.3), rect8(e, 1.0, .62, -.66)], SILVER, False)
    poly(bm, rect8(e, 1.0, .62, -.66), SHADOW)
    g = bmesh.new()
    for a in range(6):
        for b in range(4):
            box(bm, e @ T((a - 2.5) * .15, (b - 1.5) * .14, -.63), (.11, .1, .04), LIGHT, False)
            box(g, T((a - 2.5) * .15, (b - 1.5) * .14, 0), (.13, .12, .16), DRIVE, False)
    ob = finish(g, f"Note_DriveGlow_{(i + 3) // 2}", note_root, e @ T(0, 0, -.62) @ Matrix.Diagonal((.6, .6, .05, 1)))
    keys("Drive_Ignite", ob, "scale", [(1, (.6, .6, .05)), (30, (1, 1, 1))])
    exhaust_empty(f"Main_{(i + 3) // 2:02d}", note_root, e.translation, drive.col[2].xyz, .6)
    for x in (-.45, .45):
        for y in (-1, 1):
            rod(bm, e @ Vector((x, y * .42, -.95)), e @ Vector((x, y * .47, -.3)), .03, SILVER)
finish(bm, "Note_Drive", note_root)
bm = bmesh.new()
NOTE_PORT = note.frame("AftTop", (-.75, 3.0, 1.6))
docking_port(bm, NOTE_PORT)
f = note.frame("PortUpper", (2.2, 1.8, .7))          # flush armoured radiator
box(bm, f, (3.2, .95, .04), SILVER, False)
box(bm, f, (3.06, .80, .05), SHADOW, False)
for i in range(19):
    box(bm, f @ T((i - 9) * .155, 0, .025) @ R(28, "Y"), (.11, .78, .02), PLUM)
for s in (-1, 1):                                    # grab rails beside the hatch
    grab_rail(bm, port_hatch @ T(s * .86, 0, 0), 1.6, .55)
aperture(bm, note.frame("Chin", (.7, -4.3, -1.1)), [(-.5, -.22), (.5, -.22), (.4, .22), (-.4, .22)], .3)
aperture(bm, note.frame("PortLower", (2.3, -.3, -.7)), [(-.6, -.25), (.6, -.25), (.45, .25), (-.45, .25)], .3)
for p in ((.9, .3, 1.9), (1.2, .3, 1.9)):
    turned(bm, note.frame("Top", p), ((0, .07), (.05, .05), (.06, .014), (.55, .008)), SILVER, 8)
for f, p, m in (("Stbd", (-2.4, -2.6, 1.2), GREEN), ("PortUpper", (2.3, 4.6, .2), RED), ("Stern", (-1.6, 5.4, .8), CABIN)):
    f = note.frame(f, p)
    turned(bm, f, ((0, .10), (.03, .10), (.03, .06)), SILVER, 10, False)
    turned(bm, f, ((.01, .06), (.04, .04)), m, 10)
finish(bm, "Note_Equipment", note_root)
aft_side = "+x" if visor.col[0].y > 0 else "-x"
hinged_door(note_root, "Note_VisorShield", edge(visor, aft_side, 1.15, 2.2), aft_side, 1.15, 2.2, "Visor_Open", (1, 40), 78, k=.22, thick=.07, tone=PLUM, actuators=False)
fwd_side = "-x" if port_hatch.col[0].y > 0 else "+x"
hinged_door(note_root, "Note_CrewHatch", edge(port_hatch, fwd_side, 1.25, 2.35), fwd_side, 1.25, 2.35, "Hatch_Open", (1, 45), 105, k=.26, thick=.1, tone=PLUM, actuators=False)
pads = []
A75 = math.radians(75)
for i, w in enumerate(wells):                        # landing legs fold flat into belly wells
    bm = bmesh.new()
    bay_box(bm, w, 2.2, .5, .34, k=.2, lip=.02, sill=.05, lamps=False)
    finish(bm, f"Note_LegWell{i + 1}", note_root)
    s = 1 if w.col[0].y < 0 else -1                  # hinge at the forward end of the well
    leg = new_empty(f"Note_Leg{i + 1}", note_root, basis(X, -Z, (w @ T(s * .92, 0, -.15)).translation), .3)
    ys = 1 if (leg.matrix_basis.to_3x3() @ Y).y > 0 else -1     # the stowed strut lies along local y, towards the stern
    bm = bmesh.new()
    rod(bm, (-.2, 0, 0), (.2, 0, 0), .06, SILVER, 10)
    for x in (-.11, .11):
        rod(bm, (x, 0, 0), (x * .5, ys * .85, 0), .035, SILVER, 8)
    rod(bm, (0, ys * .7, 0), (0, ys * 1.5, 0), .05, PLUM, 12)
    normal = Vector((0, ys * math.sin(A75), math.cos(A75)))      # points straight down once the leg is out
    turned(bm, basis(X, normal, (0, ys * 1.52, 0)), ((-.05, .10), (.0, .19), (.045, .19)), SILVER, 16)
    strut = finish(bm, f"Note_LegStrut{i + 1}", leg)
    keys("Gear_Deploy", strut, "rotation_euler", [(t, (ys * math.radians(a), 0, 0)) for t, a in ((1, 0), (4, 0), (36, 75))])
    pads.append(leg.matrix_basis @ Matrix.Rotation(ys * A75, 4, "X") @ (Vector((0, ys * 1.52, 0)) + normal * .045))
print("PADS", [tuple(round(c, 3) for c in p) for p in pads])
new_empty("Gear_Contact", note_root, T(sum(p.x for p in pads) / 3, sum(p.y for p in pads) / 3, pads[0].z), .5, "ARROWS")
exhaust_empty("Port_01", note_root, *port_frame(NOTE_PORT), .5)
hollow("Note_Hull", note_root, note, [(port_hatch, (-.625, .625, -1.175, 1.175, -.80, 2))])     # the side lock stays open to walk into

# ---- docking data and deck clamps, placed from the landing gear. -Y is the vehicle's forward, +Z up
rest_m = basis((-into).cross(Z), Z, (deck @ Vector((0, CRAFT_Y, .045))) - Z * pads[0].z)
new_empty("Dock_01_Rest", root, rest_m, 2, "ARROWS")
new_empty("Dock_01_Lift", root, T(0, 0, LIFT) @ rest_m, 2, "ARROWS")
new_empty("Dock_01_Approach", root, T(*(-into * 30 + Z * LIFT)) @ rest_m, 2, "ARROWS")
new_empty("Dock_01_Hold", root, T(*(-into * 62 + Vector((0, -18, 6)))) @ rest_m, 2, "ARROWS")
for i, p in enumerate(pads):                         # a pair of jaws for each pad
    q = deck.inverted() @ (rest_m @ p)
    for s in (-1, 1):
        tag = f"{i + 1}{'A' if s < 0 else 'B'}"
        c = new_empty(f"BayClamp_{tag}", root, deck @ T(q.x + s * .62, q.y, .04), .3)
        bm = bmesh.new()
        box(bm, T(0, 0, .07), (.30, .5, .14), SILVER)
        box(bm, T(-s * .16, 0, .17), (.36, .42, .06), PLUM)
        box(bm, T(s * .02, 0, .21), (.1, .3, .04), LIGHT, False)
        finish(bm, f"BayClampJaw_{tag}", c)
        p0 = c.matrix_basis.translation.copy()
        keys("BayClamps_Close", c, "location", [(t, tuple(p0 - deck.col[0].xyz * s * h)) for t, h in ((1, 0), (30, .27))])

# ================================================================ guide lights: a line of light runs along the joints
bm = bmesh.new()
box(bm, Matrix(), (1, 1, 1), DRIVE)
proto = finish(bm, "GuidePulse", root)
pulse_mesh = proto.data
bpy.data.objects.remove(proto)
left = [g for g in guide if (g[3] - g[2]).length > 5]
trails = []
while left:                                          # chain joints into long runs, starting nearest the bow
    g = min(left, key=lambda g: min(g[2].y, g[3].y))
    left.remove(g)
    u = g[1] if g[2].y < g[3].y else g[0]
    trail = [(g[2], g[3], g[4]) if g[2].y < g[3].y else (g[3], g[2], g[4])]
    while True:
        nxt = [h for h in left if u in (h[0], h[1])]
        if not nxt:
            break
        g = max(nxt, key=lambda h: (h[3] - h[2]).length)
        left.remove(g)
        trail.append((g[2], g[3], g[4]) if g[0] == u else (g[3], g[2], g[4]))
        u = g[1] if g[0] == u else g[0]
    trails.append(trail)
count = 0
for ti, trail in enumerate(trails):
    speed, run = .95, 0.0
    t0 = (ti * 53) % IDLE
    for p, q, up in trail:
        d = (q - p).normalized()
        p, q = p + d * 1.2, q - d * 1.2
        ln = (q - p).length
        size = min(9.0, ln * .8)
        fr = basis(d, up, p + up * .12)
        count += 1
        ob = place(pulse_mesh, f"GuidePulse_{count:02d}", root, fr)
        start = t0 + run / speed
        times = {0.0, float(IDLE)} | {(start + h / speed) % IDLE for h in (0, size, ln, ln + size)}
        locs, scs = [], []
        for t in sorted(times):
            h = ((t + 1e-6 - start) % IDLE) * speed
            lo, hi = (max(0, h - size), min(ln, h)) if h <= ln + size + 1e-3 else (ln, ln)
            locs.append((1 + t, tuple(fr @ Vector(((lo + hi) / 2, 0, 0)))))
            scs.append((1 + t, (max(.001, hi - lo), .30, .24)))
        ob.location, ob.scale = locs[0][1], scs[0][1]
        keys("GuideLights_Idle", ob, "location", locs, "LINEAR")
        keys("GuideLights_Idle", ob, "scale", scs, "LINEAR")
        run += ln

# ================================================================ effect models
def effect_material(name, color, glow, alpha):
    MATS.append(material(name, color, 0, .5, glow, alpha))
    return len(MATS) - 1


FX_CORE = effect_material("Rebuttal core", (1.0, .30, .55), 4.0, 1)
FX_SOFT = effect_material("Rebuttal sheath", (1.0, .07, .36), 2.0, .28)
FX_PULL = effect_material("Summons field", (1.0, .10, .40), 1.5, .14)
FX_PULL2 = effect_material("Summons frame", (1.0, .14, .44), 2.0, .45)
to_y = R(90, "X")                                    # turns local Z into -Y
beam = new_empty("Beam", None)
bm = bmesh.new()
turned(bm, to_y, ((0, .07), (1, .07)), FX_CORE, 6)
finish(bm, "BeamCore", beam)
bm = bmesh.new()
turned(bm, to_y, ((0, .16), (1, .16)), FX_SOFT, 6)
finish(bm, "BeamSheath", beam)

torpedo = new_empty("Torpedo", None)                 # the Postscript: 3.2 m, faceted, four folding vanes
bm = bmesh.new()
turned(bm, to_y @ T(0, 0, -1.6), ((.0, .20), (.12, .28), (.5, .33), (2.35, .33), (2.8, .22), (3.12, .07), (3.2, .03)), PLUM, 8)
turned(bm, to_y @ T(0, 0, -1.6), ((2.30, .345), (2.42, .335)), LIGHT, 8)
turned(bm, to_y @ T(0, 0, -1.6), ((.9, .345), (1.0, .345)), SILVER, 8)
turned(bm, to_y @ T(0, 0, -1.6), ((1.7, .345), (1.76, .345)), SILVER, 8)
turned(bm, to_y @ T(0, 0, -1.6), ((-.22, .24), (0, .16), (.02, .10), (-.02, .10), (-.20, .20)), SILVER, 12, False)
turned(bm, to_y @ T(0, 0, -1.6), ((-.06, .02), (-.03, .15)), DRIVE, 12)
for i in range(4):
    f = to_y @ R(45 + 90 * i, "Z")
    loft(bm, [[f @ Vector((r, y, z)) for z, y in ((-1.5, -.02), (-.75 - (r - .3) * 1.2, -.02), (-.75 - (r - .3) * 1.2, .02), (-1.5, .02))] for r in (.28, .52)], SILVER)
    turned(bm, f @ T(.27, 0, .95) @ R(75, "Y"), ((0, .06), (.05, .06)), GLASS, 8)
finish(bm, "TorpedoBody", torpedo)
exhaust_empty("Exhaust", torpedo, (0, 1.82, 0), Y, .4)

tractor_fx = new_empty("TractorBeam", None)          # nested square shells with frames sliding down the line
bm = bmesh.new()
wide_ = lambda t, k=1.0: (.10 + .28 * t) * k
sq_ = lambda w, t: [to_y @ Vector((x * w, y * w, t)) for x, y in ((-1, -.55), (-.55, -1), (.55, -1), (1, -.55), (1, .55), (.55, 1), (-.55, 1), (-1, .55))]
loft(bm, [sq_(wide_(t), t) for t in (0, 1)], FX_PULL, False)
loft(bm, [sq_(wide_(t, .55), t) for t in (0, 1)], FX_PULL, False)
finish(bm, "TractorField", tractor_fx)
bm = bmesh.new()
for t in (.06, .2, .36, .54, .74, .96):
    w = wide_(t)
    loft(bm, [sq_(w, t - .006), sq_(w * 1.05, t), sq_(w, t + .006), sq_(w * .93, t), sq_(w, t - .006)], FX_PULL2, False)
finish(bm, "TractorFrames", tractor_fx)

# ---- the Hush: a skin of light four to five metres off the hull, all but invisible, glinting where the facets fold
from mathutils.bvhtree import BVHTree
OUT = 4.9
sv, sf = [], []
for s in BLOCKS:                                     # plain facets of the hull blocks, for measuring distance
    for f in s.facets.values():
        base = len(sv)
        sv += [f.fr @ Vector((*p, 0)) for p in f.pts]
        sf.append(tuple(range(base, base + len(f.pts))))
SKIN = BVHTree.FromPolygons(sv, sf)


SPARE = 2.5                                          # the least room between the shield and anything that opens
moved = {}
SHIP_PARTS = set(root.children_recursive)
for clip_, parts_ in CLIPS.items():                  # every place a moving part passes through on its way
    if parts_[0][0] not in SHIP_PARTS:
        continue
    old_ = {o: o.matrix_basis.copy() for o, *_ in parts_}
    movers = {c for o in old_ for c in (o, *o.children_recursive) if c.type == "MESH" and not c.name.startswith(("Collision_", "Trigger_"))}
    lo_, hi_ = min(k[0][0] for _, _, k, _ in parts_), max(k[-1][0] for _, _, k, _ in parts_)
    for step_ in range(13):
        t = lo_ + (hi_ - lo_) * step_ / 12
        for o, ch, ks, _ in parts_:
            a = max((k for k in ks if k[0] <= t), key=lambda k: k[0], default=ks[0])
            b = min((k for k in ks if k[0] >= t), key=lambda k: k[0], default=ks[-1])
            w = (t - a[0]) / (b[0] - a[0]) if b[0] > a[0] else 0
            setattr(o, ch, tuple(p + (q - p) * w for p, q in zip(a[1], b[1])))
        bpy.context.view_layer.update()
        for c in movers:
            vs_ = [c.matrix_world @ v.co for v in c.data.vertices]
            if any(SKIN.find_nearest(p)[3] > .5 for p in vs_[::7]):
                moved.setdefault(c.name, []).append((vs_, [tuple(p.vertices) for p in c.data.polygons]))
    for o, m in old_.items():
        o.matrix_basis = m
bpy.context.view_layer.update()
mv, mf = [], []
for shapes in moved.values():
    for vs_, fs_ in shapes:
        mf += [tuple(i + len(mv) for i in f) for f in fs_]
        mv += vs_
MOVING = BVHTree.FromPolygons(mv, mf)


def out_to_shield(o, d):
    """Walks in from open space along a ray until the hull is OUT metres away and every moving part at least SPARE."""
    t = 75.0
    for _ in range(160):
        p = o + d * t
        gap = min(SKIN.find_nearest(p)[3] - OUT, MOVING.find_nearest(p)[3] - SPARE)
        if gap < .01:
            break
        t -= gap
    return o + d * t


AROUND, ALONG = 32, 36
veil, threads = currents(1024, 1024, 41, 13, 5)
FLOW = energy_material("Shield flow", .001 + .007 * veil ** 2 + .050 * threads, 1.4)
gy, gx = np.meshgrid(np.linspace(-1, 1, 64), np.arange(1024) / 1024, indexing="ij")
spark = np.clip(flow(1, 1024, 26, 77)[0], 0, 3) ** 2 / 4       # brief glints with long dark gaps between
EDGE = energy_material("Shield edge glint", (.05 + .75 * np.clip(spark, 0, 1)) * np.exp(-(np.abs(gy) / (.10 + .22 * np.clip(spark, 0, 1))) ** 1.3) * np.clip((1 - np.abs(gy)) * 4, 0, 1), 2.2)
shield = new_empty("Shield", None, size=5)
bm = bmesh.new()
uv = bm.loops.layers.uv.new("UVMap")
bow_o, aft_o = Vector((7.0, -44, -1.2)), Vector((.6, 42, .8))
rays = []
for i in range(ALONG + 1):                           # rays fan round the bow, run down the hull and fan round the stern
    u = i / ALONG
    if u < .2:
        o, a = bow_o, math.pi / 2 * (u / .2)
    elif u > .8:
        o, a = aft_o, math.pi / 2 * (1 + (u - .8) / .2)
    else:
        o, a = bow_o.lerp(aft_o, (u - .2) / .6), math.pi / 2
    if i in (0, ALONG):
        d = Y * (-1 if i == 0 else 1)
        rays.append([[o, d, (out_to_shield(o, d) - o).length]] * AROUND)
        continue
    ring_v = [Vector((math.sin(a) * math.cos(b), -math.cos(a), math.sin(a) * math.sin(b))) for b in (2 * math.pi * k / AROUND for k in range(AROUND))]
    rays.append([[o, d, (out_to_shield(o, d) - o).length] for d in ring_v])
for _ in range(10):                                  # hollows fill up, so the skin swells softly over whatever opens
    far = [[max(rays[i][k][2], (rays[i - 1][k][2] + rays[i + 1][k][2] + rays[i][k - 1][2] + rays[i][(k + 1) % AROUND][2]) / 4) for k in range(AROUND)] for i in range(1, ALONG)]
    for i in range(1, ALONG):
        for k in range(AROUND):
            rays[i][k][2] = far[i - 1][k]
tips = [p for shapes in moved.values() for vs_, _ in shapes for p in {tuple(round(c, 2) for c in v) for v in vs_}]
tips = [p for p in map(Vector, set(tips)) if SKIN.find_nearest(p)[3] > 1.6]
for _ in range(25):                                  # flat triangles cut corners: push the skin out wherever a part still comes too close
    grid, owner, faces_ = [], [], []
    for i, ray_ in enumerate(rays):
        for k, (o, d, t) in enumerate(ray_):
            grid.append(o + d * t)
            owner.append((i, k))
    for i in range(ALONG):
        for k in range(AROUND):
            a, b, c, e = i * AROUND + k, i * AROUND + (k + 1) % AROUND, (i + 1) * AROUND + (k + 1) % AROUND, (i + 1) * AROUND + k
            faces_ += [(a, b, c), (a, c, e)]
    skin_, push = BVHTree.FromPolygons(grid, faces_), {}
    for p in tips:
        q, n_, f, dist_ = skin_.find_nearest(p)
        i, k = owner[faces_[f][0]]
        out_ = (q - p).dot(rays[i][k][1]) > 0
        short = 2.15 - (dist_ if out_ else -dist_)
        if short > 0:
            for g in faces_[f]:
                push[owner[g]] = max(push.get(owner[g], 0), short)
    if not push:
        break
    for (i, k), h in push.items():
        rays[i][k][2] += h * .7
    for i in range(1, ALONG):                        # neighbours follow, so no single point stands out
        for k in range(AROUND):
            rays[i][k][2] = max(rays[i][k][2], (rays[i - 1][k][2] + rays[i + 1][k][2] + rays[i][k - 1][2] + rays[i][(k + 1) % AROUND][2]) / 4)
rows = []
for i, ray_ in enumerate(rays):
    ring_v = [bm.verts.new(o + d * t) for o, d, t in (ray_[:1] if i in (0, ALONG) else ray_)]
    rows.append(ring_v * (AROUND + 1) if len(ring_v) == 1 else ring_v + ring_v[:1])
for i in range(ALONG):
    for k in range(AROUND):
        quad = [(rows[i][k], (i, k)), (rows[i][k + 1], (i, k + 1)), (rows[i + 1][k + 1], (i + 1, k + 1)), (rows[i + 1][k], (i + 1, k))]
        seen, corners_ = set(), []
        for v, c in quad:
            if v not in seen:
                seen.add(v)
                corners_.append((v, c))
        f = bm.faces.new([v for v, _ in corners_])
        f.material_index, f.smooth = FLOW, True
        for lp, (_, c) in zip(f.loops, corners_):
            lp[uv].uv = (c[0] / ALONG * 3, c[1] / AROUND * 3)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
OUTER = BVHTree.FromBMesh(bm)
spare_ = {}
for name_, shapes in moved.items():
    for vs_, _ in shapes:
        for p in vs_:
            q, n_, _, d_ = OUTER.find_nearest(p)
            spare_[name_] = min(spare_.get(name_, 99), d_ if (q - p).dot(n_) > 0 else -d_)
print("SHIELD spare to moving parts", sorted((round(v, 2), k) for k, v in spare_.items())[:12])
print("SHIELD to hull", round(min(SKIN.find_nearest(v.co)[3] for v in bm.verts), 2), "to", round(max(SKIN.find_nearest(v.co)[3] for v in bm.verts), 2))
finish(bm, "ShieldFlow", shield)
bm = bmesh.new()
uv = bm.loops.layers.uv.new("UVMap")
slide = 0.0
for s in BLOCKS:                                     # glints follow the real fold lines of the hull
    for key, (p, q, _, _) in s.edges.items():
        a, b = key
        ln = (q - p).length
        if ln < 6 or any(t in ("Bulkhead", "Fwd", "Aft", "Base") for t in key):
            continue
        d, up = (q - p) / ln, (s.n[a] + s.n[b]).normalized()
        if SKIN.ray_cast((p + q) / 2 + up * .2, up)[0] or any(o is not s and o.inside((p + q) / 2) for o in BLOCKS):
            continue
        side, m = d.cross(up), max(3, round(ln / 5))
        prev = None
        for i in range(m + 1):
            c = p.lerp(q, i / m)
            across = [bm.verts.new(OUTER.ray_cast(c, (up + side * w).normalized())[0] + up * .04) for w in (-.22, 0, .22)]
            if prev:
                for j in (0, 1):
                    f = bm.faces.new((prev[j], prev[j + 1], across[j + 1], across[j]))
                    f.material_index, f.smooth = EDGE, True
                    for lp, (h, v) in zip(f.loops, ((i - 1, j), (i - 1, j + 1), (i, j + 1), (i, j))):
                        lp[uv].uv = (slide + h * ln / m / 90, v / 2)
            prev = across
        slide += .37
finish(bm, "ShieldEdge", shield)
EFFECTS = {"beam": beam, "torpedo": torpedo, "tractor_beam": tractor_fx, "shield": shield}

# ================================================================ UVs, clips, export
assert "SHIP_FAST" in os.environ or not Shell.misfit, "an opening does not fit its facet"
print("ROOM hull volume", round(total * .8 * 1.0 * .8), "m3, cabin windows", Shell.panes)
stamp("built")
SHIP, CRAFT = [root, *root.children_recursive], [note_root, *note_root.children_recursive]
FX = {k: [o, *o.children_recursive] for k, o in EFFECTS.items()}
ALL = SHIP + CRAFT
unwrap(ALL + [o for g in FX.values() for o in g])
stamp("unwrapped")
bpy.context.view_layer.update()
REST = {o: o.matrix_basis.copy() for o in ALL}
for c in CLIPS:
    make_track(c, REST)
scene.frame_start, scene.frame_end = 1, IDLE + 1
scene.frame_set(1)
SHARED = ("Port_", "RCS_", "Main_")                  # both vehicles use these names; Blender needs unique ones
PLAIN = {o: o.name.split(".")[0] for o in ALL if o.name.startswith(SHARED)}
os.makedirs(os.path.join(HERE, "effects"), exist_ok=True)
os.makedirs(os.path.join(HERE, "renders"), exist_ok=True)
FAST = "SHIP_FAST" in os.environ                      # preview renders only: skips the exports
for path, group in (("sealed_note.glb", CRAFT), ("unspoken_answer.glb", SHIP)):
    for o in PLAIN:
        o.name = "tmp"
    for o in group:
        if o in PLAIN:
            o.name = PLAIN[o]
    if not FAST:
        export(path, group, REST)
for o in CRAFT:
    if o in PLAIN:
        o.name = "Note_" + PLAIN[o]
for k, group in FX.items():
    if not FAST:
        export(f"effects/{k}.glb", group, {})
stamp("exported")
top = sorted(((count_tris([o]), o.name) for o in ALL if o.type == "MESH"), reverse=True)[:22]
print("BIGGEST", top)
drawn = lambda g: count_tris([o for o in g if not o.name.startswith(("Collision_", "Trigger_"))])
print("TRIANGLES ship", drawn(SHIP), "craft", drawn(CRAFT), {k: count_tris(g) for k, g in FX.items()}, "parts", len(SHIP), len(CRAFT), "clips", clip_lengths())

# ================================================================ presentation scene, not exported
LIGHTS, cam = space_scene()
for tag, rm in ROOMS.items():
    lamp(tag + " lamp", rm @ Vector((.2, 1.9, 2.25)), 130, (1, .84, .70), .5)
    lamp(tag + " fill lamp", rm @ Vector((.5, 2.9, 1.5)), 40, (1, .84, .76), .6)
    lamp(tag + " corridor lamp", rm @ Vector((0, 5.2, 2.2)), 80, (1, .80, .62), .4)
for name, m, e, c in (("Hangar", deck @ T(-4.5, 5, 5.6), 1500, None), ("Hangar inner", deck @ T(-4.5, 12.0, 5.6), 1300, None), ("Hangar far", deck @ T(4.5, 5, 5.6), 1500, None), ("Hangar far inner", deck @ T(4.5, 12.0, 5.6), 1300, None), ("Launch control", deck @ T(0, HD + 1.0, 5.2), 120, None), ("Listening", listen @ T(4, 0, -.9), 300, None),
                      ("Survey", belly @ T(3, 0, -1), 300, None), ("Relay", roof @ T(2.4, 0, -1), 150, None), ("Stern", stern @ T(0, 0, -1.8), 150, (1, .2, .5)),
                      ("Drive fwd", T(*(AXIS_AT(7) + Z * 2.2)), 2500, (1, .2, .5)), ("Drive aft", T(*(AXIS_AT(15) - Z * 2.2)), 2500, (1, .2, .5))):
    lamp(name + " lamp", m.translation, e, c or (1, .72, .5))
drive_lamps = [o for o in bpy.data.objects if o.name.startswith("Drive ")]
note_root.matrix_basis = REST[note_root] = rest_m
for g in FX.values():
    for o in g:
        o.hide_render = o.hide_viewport = True
OPENED = ("FTL_Doors_Open", "FTL_Charge", "ListeningArray_Deploy", "SurveyTelescope_Deploy", "RelayDish_Deploy", "BridgeShutter_Open", "Weapons_Deploy", "Tractor_Deploy", "RCS_Shutters_Open", "Drive_Ignite")
show(REST, "GuideLights_Idle")
scene.frame_set(96)
HERO = (.86, -1, .46)
shoot(cam, LIGHTS, HERO, Z, .9, HULL)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "unspoken_answer.blend"))
CLOSED = ("GuideLights_Idle", "Drive_Ignite")


def real_suit(m):
    """Stands the crew's spacewalk suit on a rack, for pictures only."""
    with bpy.data.libraries.load(os.path.join(HERE, "selvane_eva.blend")) as (src, dst):
        dst.objects = [n for n in src.objects if n.startswith("SelvaneSuit")]
    ob = dst.objects[0]
    rig_ = ob.find_armature() or ob.parent
    for o in {ob, rig_}:
        bpy.context.collection.objects.link(o)
    rig_.matrix_world = m
    worn = {i for i, s in enumerate(ob.data.materials) if s.name.split(".")[0] not in ("Suit black violet", "Suit plum shell", "Dull silver", "Guide light", "Clear visor", "Sun shield")}
    bm = bmesh.new()                                 # nobody is in it
    bm.from_mesh(ob.data)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index in worn], context="FACES")
    bm.to_mesh(ob.data)
    bm.free()
    return ob


VIEWS = [
    ("1_hero", HERO, Z, CLOSED, 96), ("1b_unsealed", HERO, Z, OPENED, 160), ("2_top", Z, X, CLOSED, 96),
    ("3_side", (1, 0, .10), Z, CLOSED, 96), ("4_rear", (-.62, 1, .30), Z, CLOSED, 96),
    ("5_below", (-.7, -.75, -.72), Z, CLOSED, 96), ("6_craft", (-.9, -1, .42), Z, ("Visor_Open", "Hatch_Open", "Gear_Deploy"), 60),
    ("7_launch", (1, -.75, .32), Z, ("BayDoor_Open", "Gear_Deploy"), 95),
    ("28_airlock_inside", None, Z, ("Airlock_01_Inner_Open", "Airlock_01_Open"), 60),
    ("test_corridor", None, Z, ("Airlock_02_Inner_Open",), 60),
    ("test_bay", None, Z, ("BayDoor_Open",), 95),
    ("7b_bay", None, Z, ("BayDoor_Open", "Gear_Deploy", "BayClamps_Close"), 95),
    ("21_combat", (-.75, -1, .55), Z, ("Weapons_Deploy", "Drive_Ignite", "RCS_Shutters_Open"), 96),
]
for name, d, up, clips, frame in VIEWS:
    if not wanted(name):
        continue
    out = name == "7_launch"
    REST[note_root] = T(0, 0, 400) if name == "test_bay" else Matrix.Identity(4) if name == "6_craft" else T(*(-into * 21)) @ rest_m if out else rest_m
    if name == "21_combat":                          # where the open turret and launcher point
        settle(REST, "Weapons_Deploy")
        muzzle, launcher = (bpy.data.objects[n].matrix_world.copy() for n in ("Muzzle_01", "Launcher_03"))
    show(REST, *clips)
    for o in ALL:                                    # the clip switches only count once the objects are marked as changed
        if o.animation_data:
            o.update_tag()
    scene.frame_set(1)
    scene.frame_set(frame)
    bpy.context.view_layer.update()
    for o in ALL:
        o.hide_render = o.name.startswith(("Collision_", "Trigger_")) or False or (name == "6_craft" and o in SHIP)
    for o in drive_lamps:
        o.hide_render = "FTL_Doors_Open" not in clips
    pts = HULL
    if name == "6_craft":
        pts = bounds(CRAFT)
    elif out:
        pts = bounds(CRAFT) + [hangar @ Vector((x, y, 0)) for x in (-9, 9) for y in (-5, 9)]
    elif name == "1b_unsealed":
        deps_ = bpy.context.evaluated_depsgraph_get()
        pts = HULL + [o.evaluated_get(deps_).matrix_world @ Vector(c) for o in SHIP if o.type == "MESH" and "Door" in o.name and not o.name.startswith("Collision_") for c in o.bound_box]
    elif name == "21_combat":
        for g in FX.values():
            for o in g:
                o.hide_render = o.hide_viewport = False
        for o in FX["tractor_beam"]:
            o.hide_render = True
        m = muzzle
        print("BEAM starts", round((fore.facets["ProwTopStbd"].inv @ m.translation).z, 2), "m above the hull")
        beam.matrix_basis = m @ Matrix.Diagonal((3, 160, 3, 1))
        q = launcher
        torpedo.matrix_basis = q @ T(0, -17, 0) @ Matrix.Diagonal((1.6, 1.6, 1.6, 1))
        pts = HULL + [q @ Vector((0, -22, 0))] + bounds(FX["shield"])
    if name == "7b_bay":                             # standing just inside the field, looking across the deck
        cam.data.lens = 19
        eye, at = deck @ Vector((-6.3 * DX, 14.4, 4.6)), deck @ Vector((1.2 * DX, 5.0, 1.7))
        cam.matrix_world = basis((at - eye).cross(Z), eye - at, eye)
    elif name == "28_airlock_inside":                # from the corridor side corner, past the suits, out through the open hatch
        cam.data.lens = 17
        rm = ROOMS["Airlock_01"]
        suit_ = real_suit(rm @ T(-1.34, 2.15, .12) @ R(90, "Z"))
        for word_, m_ in (("Safe", GLASS), ("Unsafe", RED)):     # the hatch is open, so the lamps have changed over
            me_ = bpy.data.objects[f"Airlock_01_Light_{word_}"].data
            for i_, s_ in enumerate(me_.materials):
                if s_ in (MATS[GREEN], MATS[GLASS]):
                    me_.materials[i_] = MATS[m_]
        eye, at = rm @ Vector((1.0, 3.12, 1.72)), rm @ Vector((-.42, .4, 1.05))
        cam.matrix_world = basis((at - eye).cross(Z), eye - at, eye)
    elif name == "test_bay":
        cam.data.lens = 24
        eye, at = deck @ Vector((0, -9, 6)), deck @ Vector((0, 8, 1.5))
        cam.matrix_world = basis((at - eye).cross(Z), eye - at, eye)
    elif name == "test_corridor":
        cam.data.lens = 17
        rm = ROOMS["Airlock_02"]
        eye, at = rm @ Vector((-.9, .7, 1.7)), rm @ Vector((.2, 4.5, 1.1))
        cam.matrix_world = basis((at - eye).cross(Z), eye - at, eye)
    else:
        cam.data.lens = 50
        shoot(cam, LIGHTS, d, up, .92, pts)
        for o, k in zip(LIGHTS, (5.0, 3.6, 1.1)):        # the belly is dark plating seen from below: it gets more light
            o.data.energy = k * (2.4 if name == "5_below" else 1)
    render(name)
    stamp(name)
print("BUILD OK")
