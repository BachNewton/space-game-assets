"""Builds Compound Interest, treasury and trading house of the Ledger Houses, and its tender Petty Cash.

Run:  blender --background --factory-startup --python build_ship.py [-- --check | --only 1_hero,7_launch]

Writes compound_interest.blend, compound_interest.glb, petty_cash.glb, effects/
and renders/ next to this script. --check skips the renders and tests
clearances, thruster authority, exhaust paths, firing lines and the shield.
The modelling helpers at the top are also imported by the other build scripts
in this folder.

Units are metres, bow along -Y in Blender (+Z forward in glTF), port is +X,
origin on the thrust line at the middle of the ship.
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
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
CHECK = "--check" in sys.argv
DRAFT = "--draft" in sys.argv
ONLY = sys.argv[sys.argv.index("--only") + 1].split(",") if "--only" in sys.argv else None
TAN, SEC = math.tan(math.pi / 8), 1 / math.cos(math.pi / 8)
BURG, SHADE, BRASS, CREAM, STEEL, GLASS, LIGHT, GOLD, RED, GREEN = range(10)
MATS = []
I = Matrix()


# ---------------------------------------------------------------- scene and materials
def material(name, color, metallic=0.0, rough=0.5, glow=0.0, alpha=1.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Metallic"].default_value = metallic
    b.inputs["Roughness"].default_value = rough
    b.inputs["Alpha"].default_value = alpha
    if glow:
        b.inputs["Emission Color"].default_value = (*color, 1)
        b.inputs["Emission Strength"].default_value = glow
    return m


def setup(seed=7):
    """Empty scene plus the Ledger Houses material set."""
    random.seed(seed)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.render.fps = 30
    MATS[:] = [
        material("Burgundy hull", (.135, .009, .027), .30, .38),
        material("Burgundy shadow", (.045, .006, .012), .30, .48),
        material("Polished brass", (.76, .47, .17), 1.0, .27),
        material("Cream armor", (.60, .53, .41), .20, .45),
        material("Structural alloy", (.190, .182, .178), .90, .38),
        material("Armored glass", (.20, .20, .16), .0, .04, alpha=.16),
        material("Cabin light", (1.0, .72, .42), .0, .5, glow=2.0),
        material("Ledger gold light", (1.0, .50, .045), .0, .5, glow=3.0),
        material("Running light port", (1.0, .03, .02), .0, .5, glow=4.0),
        material("Running light starboard", (.02, 1.0, .10), .0, .5, glow=3.0),
    ]
    return bpy.context.scene


# ---------------------------------------------------------------- mesh helpers
def T(x, y, z):
    return Matrix.Translation((x, y, z))


def R(deg, axis):
    return Matrix.Rotation(math.radians(deg), 4, axis)


def face_rot(k):
    """Frame of octagon face k: x along the face, y outward, z up. Face 0 is the bow, 2 is port, 4 the stern."""
    return R(-180 + 45 * k, "Z")


def corner_rot(k):
    return R(-157.5 + 45 * k, "Z")


def frame_of(x, y, z, origin):
    """Matrix from three axes and an origin."""
    M = Matrix((x, y, z)).transposed().to_4x4()
    M.translation = origin
    return M


def quads(bm, v, idx, mat):
    for q in idx:
        bm.faces.new([v[i] for i in q]).material_index = mat


def box(bm, M, center, size, mat):
    sx, sy, sz = (s / 2 for s in size)
    c = Vector(center)
    v = [bm.verts.new(M @ (c + Vector((x * sx, y * sy, z * sz)))) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]
    quads(bm, v, ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)), mat)


def slab(bm, pts, t, mat, inset=.07):
    """Armor plate on four corner points: stands t proud along their normal, with a chamfered rim."""
    p = [Vector(q) for q in pts]
    n = (p[2] - p[0]).cross(p[3] - p[1]).normalized()
    mid = sum(p, Vector()) / 4
    v = [bm.verts.new(q - n * .03) for q in p] + [bm.verts.new(q + (mid - q).normalized() * inset * 1.4 + n * t) for q in p]
    quads(bm, v, ((3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)), mat)


def plate(bm, M, x0, x1, z0, z1, y, t, mat, bevel=.07):
    slab(bm, [M @ Vector((x, y, z)) for x, z in ((x1, z0), (x0, z0), (x0, z1), (x1, z1))], t, mat, bevel)


def window(bm, M, w, h, lit, proud=.20, back=.05, rim=.13, frame=STEEL):
    """Thick recessed port: a frame standing proud of local y = 0 with the pane set deep inside it."""
    def ring(a, b, y):
        return [bm.verts.new(M @ Vector((x, y, z))) for x, z in ((-a, -b), (a, -b), (a, b), (-a, b))]
    o0, o1 = ring(w / 2 + rim, h / 2 + rim, -.03), ring(w / 2 + rim * .8, h / 2 + rim * .8, proud)
    i1, i0 = ring(w / 2 + .03, h / 2 + .03, proud), ring(w / 2 - .03, h / 2 - .03, back)
    for a, b, m in ((o0, o1, frame), (o1, i1, frame), (i1, i0, SHADE)):
        for i in range(4):
            bm.faces.new((a[i], a[(i + 1) % 4], b[(i + 1) % 4], b[i])).material_index = m
    bm.faces.new(i0).material_index = LIGHT if lit else SHADE


def beam(bm, M, p, q, w, mat, w2=None):
    """Square bar between two points; w2 tapers the far end."""
    p, q = Vector(p), Vector(q)
    d = q - p
    N = M @ Matrix.Translation(p) @ d.to_track_quat("Z", "Y").to_matrix().to_4x4()
    v = [bm.verts.new(N @ Vector((x * s / 2, y * s / 2, z))) for z, s in ((0, w), (d.length, w2 or w)) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    quads(bm, v, ((3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)), mat)


def prism(bm, M, pts, y0, y1, mat, front=None):
    """Extrudes an x-z outline from y0 to y1. front recolours the y1 cap."""
    a = [bm.verts.new(M @ Vector((x, y0, z))) for x, z in pts]
    b = [bm.verts.new(M @ Vector((x, y1, z))) for x, z in pts]
    n = len(pts)
    for i in range(n):
        bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i])).material_index = mat
    bm.faces.new(a[::-1]).material_index = mat
    bm.faces.new(b).material_index = mat if front is None else front


def lathe(bm, prof, mats, seg=8, M=None, closed=False):
    """Turns (apothem, z) points into a prism. closed makes a ring; otherwise the ends are capped."""
    M = M or Matrix()
    if isinstance(mats, int):
        mats = [mats] * len(prof)
    k = 1 / math.cos(math.pi / seg)
    off = -math.pi / 2 + math.pi / seg
    loops = [[bm.verts.new(M @ Vector((a * k * math.cos(off + 2 * math.pi * i / seg),
                                       a * k * math.sin(off + 2 * math.pi * i / seg), z))) for i in range(seg)]
             for a, z in prof]
    pairs = list(zip(loops, loops[1:]))
    if closed:
        pairs.append((loops[-1], loops[0]))
    for j, (lo, hi) in enumerate(pairs):
        for i in range(seg):
            bm.faces.new((lo[i], lo[(i + 1) % seg], hi[(i + 1) % seg], hi[i])).material_index = mats[j]
    if not closed:
        bm.faces.new(loops[0][::-1]).material_index = mats[0]
        bm.faces.new(loops[-1]).material_index = mats[len(pairs) - 1]


def disc(r, n=20):
    return [(r * math.cos(2 * math.pi * i / n), r * math.sin(2 * math.pi * i / n)) for i in range(n)]


def chamfered(w, h, c):
    return [(-w + c, -h), (w - c, -h), (w, -h + c), (w, h - c), (w - c, h), (-w + c, h), (-w, h - c), (-w, -h + c)]


def skin(bm, loops, mats, cap=STEEL):
    """Skins a list of point loops. mats: one index, or one per band, or one per band and side."""
    vs = [[bm.verts.new(p) for p in lp] for lp in loops]
    n = len(vs[0])
    if isinstance(mats, int):
        mats = [mats] * len(vs)
    grid = []
    for j, (a, b) in enumerate(zip(vs, vs[1:])):
        row = []
        for i in range(n):
            f = bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
            f.material_index = mats[j] if isinstance(mats[j], int) else mats[j][i]
            row.append(f)
        grid.append(row)
    bm.faces.new(vs[0][::-1]).material_index = cap
    bm.faces.new(vs[-1]).material_index = cap
    return grid


def loft_y(bm, stations, mats, M=None, cap=STEEL):
    """Skins x-z outlines along y. stations: [(y, outline)]."""
    M = M or Matrix()
    return skin(bm, [[M @ Vector((x, y, z)) for x, z in pts] for y, pts in stations], mats, cap)


def curve(table, x):
    """Smooth, non-overshooting interpolation through rows (x, a, b, ...)."""
    n = len(table)
    i = max(0, min(n - 2, sum(x >= r[0] for r in table) - 1))
    h = [table[j + 1][0] - table[j][0] for j in range(n - 1)]
    t = min(max((x - table[i][0]) / h[i], 0), 1)
    out = []
    for c in range(1, len(table[0])):
        d = [(table[j + 1][c] - table[j][c]) / h[j] for j in range(n - 1)]

        def slope(j):
            if j == 0 or j == n - 1:
                return d[0] if j == 0 else d[-1]
            return 0 if d[j - 1] * d[j] <= 0 else 2 * d[j - 1] * d[j] / (d[j - 1] + d[j])
        p0, p1, m0, m1 = table[i][c], table[i + 1][c], slope(i) * h[i], slope(i + 1) * h[i]
        out.append(p0 * (2 * t ** 3 - 3 * t * t + 1) + m0 * (t ** 3 - 2 * t * t + t) + p1 * (3 * t * t - 2 * t ** 3) + m1 * (t ** 3 - t * t))
    return out


def offset(p, d, wrap=True):
    """Moves a horizontal outline outward by d with mitred corners."""
    n = len(p)
    out = []
    for i in range(n):
        a = p[(i + 1) % n] - p[i] if wrap or i < n - 1 else p[i] - p[i - 1]
        b = p[i] - p[i - 1] if wrap or i > 0 else a
        na, nb = (Vector((v.y, -v.x, 0)).normalized() for v in (a, b))
        m = (na + nb).normalized()
        out.append(p[i] + m * d / max(m.dot(na), .3))
    return out


def dent(bm, face, depth_vec, sides, back):
    """Replaces a quad with a recessed pocket."""
    vs = list(face.verts)
    bm.faces.remove(face)
    inner = [bm.verts.new(v.co + depth_vec) for v in vs]
    for i in range(4):
        bm.faces.new((vs[i], vs[(i + 1) % 4], inner[(i + 1) % 4], inner[i])).material_index = sides
    bm.faces.new(inner).material_index = back


def pane(bm, pts, inside, mat=GLASS):
    """Single glass face, wound so its normal points away from inside."""
    f = bm.faces.new([bm.verts.new(p) for p in pts])
    f.material_index = mat
    f.normal_update()
    if f.normal.dot(f.calc_center_median() - Vector(inside)) < 0:
        f.normal_flip()


def place(name, mesh, parent, loc, rz=0.0):
    ob = bpy.data.objects.new(name, mesh)
    ob.location = loc
    ob.rotation_euler = (0, 0, rz)
    ob.parent = parent
    bpy.context.collection.objects.link(ob)
    return ob


def finish(bm, name, parent, pivot=(0, 0, 0), normals=True):
    """Turns a bmesh into an object whose origin is pivot, with only the materials it uses."""
    pivot = Vector(pivot)
    bmesh.ops.translate(bm, verts=bm.verts, vec=-pivot)
    if normals:
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    used = sorted({f.material_index for f in bm.faces})
    for f in bm.faces:
        f.material_index = used.index(f.material_index)
        f.smooth = True
    for e in bm.edges:
        e.smooth = len(e.link_faces) == 2 and e.calc_face_angle(0) < math.radians(32)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    for i in used:
        mesh.materials.append(MATS[i])
    return place(name, mesh, parent, pivot)


def empty(name, parent=None, size=5, loc=(0, 0, 0), rz=0.0, forward=None):
    """Marker. forward, if given, is the direction its -Y axis points."""
    ob = place(name, None, parent, loc, rz)
    if forward is not None:
        ob.rotation_euler = Vector(forward).to_track_quat("-Y", "Z").to_euler()
    ob.empty_display_size = size
    ob.empty_display_type = "ARROWS" if parent else "PLAIN_AXES"
    return ob


def hull(name, parent, points, loc=(0, 0, 0)):
    """Convex helper mesh (Collision_ or Trigger_) from points in the parent's space; never rendered."""
    bm = bmesh.new()
    for p in points:
        bm.verts.new(Vector(p) - Vector(loc))
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=.001)
    res = bmesh.ops.convex_hull(bm, input=bm.verts)
    junk = {v for v in res["geom_interior"] + res["geom_unused"] if isinstance(v, bmesh.types.BMVert)}
    bmesh.ops.delete(bm, geom=list(junk), context="VERTS")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    ob = place(name, mesh, parent, loc)
    ob.hide_render = True
    ob.display_type = "WIRE"
    return ob


def corners(x0, x1, y0, y1, z0, z1, M=None):
    M = M or Matrix()
    return [M @ Vector((x, y, z)) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]


def octa(a0, z0, a1, z1):
    return [corner_rot(k) @ Vector((0, a * SEC, z)) for k in range(8) for a, z in ((a0, z0), (a1, z1))]


# ---------------------------------------------------------------- the ship's form: one armored hull drawn as eight-sided plans stacked up its height
# height, bow reach, stern reach, half width, forward knuckle, aft knuckle, bow half width, stern half width
FORM = [(-19, 17, 16, 15, 7, 7, 7.5, 7), (-17.5, 20.5, 18.5, 17.8, 8, 8, 8.9, 7.8), (-15, 22.8, 20, 19.5, 8.6, 8.5, 9.5, 8.2),
        (-12, 23.5, 20.5, 20, 8.8, 8.6, 9.6, 8.4), (5, 23.5, 21, 20, 8.8, 8.6, 9.6, 8.4), (13.6, 23.8, 23.3, 19.4, 9.0, 9.0, 9.5, 8.4),
        (16.2, 29.5, 26.2, 19.1, 9.6, 9.4, 9.3, 8.4), (19, 39.5, 30, 19, 10, 10, 8.9, 8.3), (22, 53.5, 33.8, 19.1, 10.6, 10.6, 8.4, 8.2),
        (24.6, 62.5, 36, 19.5, 11, 11, 8.0, 8.2), (26.4, 66, 36.8, 19.8, 11, 11, 7.8, 8.2), (37.4, 66, 35.6, 19.8, 11, 11, 7.8, 8.0),
        (40.6, 64.5, 33, 19, 11, 10.5, 7.6, 7.6), (42.4, 53, 28.5, 17.2, 10.5, 9.6, 7.2, 7), (44.2, 39, 22, 14.4, 9, 8, 6.7, 6.2),
        (45.8, 22, 15, 11.4, 6.2, 5.8, 5.6, 5), (46.9, 9.8, 9.8, 9.8, 4.06, 4.06, 4.06, 4.06)]


def plan(z, grow=0.0):
    """Eight corners of the hull at height z, starboard bow corner first, running round by port."""
    f, a, w, m, n, bw, sw = curve(FORM, z)
    p = [Vector(q) for q in ((-bw, -f, z), (bw, -f, z), (w, -m, z), (w, n, z), (sw, a, z), (-sw, a, z), (-w, n, z), (-w, -m, z))]
    return offset(p, grow) if grow else p


def spot(k, u, z, out=0.0):
    """Frame on hull facet k at fraction u and height z: x along the facet, y outward, z up the plate."""
    def P(uu, zz):
        q = plan(zz)
        return q[k].lerp(q[(k + 1) % 8], uu)
    x = (P(u - .01, z) - P(u + .01, z)).normalized()
    up = (P(u, z + .05) - P(u, z - .05)).normalized()
    y = up.cross(x).normalized()
    if y.dot(P(u, z) - Vector((0, 0, z))) < 0:
        x, y = -x, -y
    return frame_of(x, y, x.cross(y).normalized(), P(u, z) + y * out)


def upright(M):
    """The same spot on the hull with its z axis plumb, so doorways and the rooms behind them stand level."""
    y = M.to_3x3() @ Vector((0, 1, 0))
    y = Vector((y.x, y.y, 0)).normalized()
    return frame_of(y.cross(Vector((0, 0, 1))), y, Vector((0, 0, 1)), M.translation)


def minus(polys, cut):
    """Convex outlines left over when a convex outline is taken out of each of polys. Points are (x, y), either winding."""
    area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(cut, cut[1:] + cut[:1]))
    cut = cut if area > 0 else cut[::-1]

    def half(poly, a, b, inside):
        d = [((b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])) * (1 if inside else -1) for p in poly]
        out = []
        for p, q, s, t in zip(poly, poly[1:] + poly[:1], d, d[1:] + d[:1]):
            if s >= 0:
                out.append(p)
            if s * t < 0:
                k = s / (s - t)
                out.append((p[0] + (q[0] - p[0]) * k, p[1] + (q[1] - p[1]) * k))
        size = abs(sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(out, out[1:] + out[:1]))) / 2 if len(out) > 2 else 0
        return out if size > .02 else []
    done = []
    for poly in polys:
        rest, parts = poly, []
        for a, b in zip(cut, cut[1:] + cut[:1]):
            if rest:
                parts.append(half(rest, a, b, False))
                rest = half(rest, a, b, True)
        done += [p for p in parts if p] if rest else [poly]                      # untouched outlines stay whole
    return done


# ---------------------------------------------------------------- shared hardware
def handrail(bm, M, x, y, z0, z1, off=.22):
    for z in (z0, z1):
        box(bm, M, (x, y + off / 2, z), (.06, off, .06), BRASS)
    box(bm, M, (x, y + off, (z0 + z1) / 2), (.07, .07, z1 - z0 + .06), BRASS)


def collar(bm, M):
    """The docking collar every culture shares: 2.4 m across, 1.6 m clear, 12 bolts. Mates at local y = 0, facing +y."""
    N = M @ R(-90, "X")
    lathe(bm, [(1.2, -.55), (1.2, -.12), (1.12, 0), (.88, 0), (.8, -.08), (.8, -.45)], [STEEL, BRASS, STEEL, STEEL, SHADE], 20, N)
    lathe(bm, [(.78, -.5), (.78, -.34), (.6, -.30)], [CREAM, CREAM], 20, N)      # pressure hatch inside the ring
    box(bm, N, (0, 0, -.28), (.9, .10, .08), BRASS)
    for j in range(12):
        lathe(bm, [(.055, -.02), (.055, .035)], BRASS, 6, N @ R(30 * j, "Z") @ T(1.0, 0, 0))


def lock_lamps(name, M, parent, bm, lit="Unsafe"):
    """Status lamps facing local +y: a green ring for safe, two red bars for unsafe, so shape tells as well as color.

    The lamp that is off stays in the file at a hundredth of its size, inside its dark housing; scale 1 switches it on.
    """
    box(bm, M, (0, .03, 0), (.28, .10, .56), SHADE)
    out = []
    for tag, z in (("Safe", .13), ("Unsafe", -.13)):
        c = bmesh.new()
        if tag == "Safe":
            lathe(c, [(.055, 0), (.095, 0), (.095, .05), (.055, .05)], GREEN, 8, R(-90, "X"), closed=True)
        else:
            for x in (-.05, .05):
                box(c, I, (x, .025, 0), (.05, .05, .18), RED)
        ob = finish(c, f"{name}_{tag}", parent)
        ob.matrix_basis = M @ T(0, .075, z)
        if tag != lit:
            ob.matrix_basis = M @ T(0, .03, z) @ Matrix.Scale(.01, 4)
        out.append(ob)
    return out


def airlock(bm, M, n, parent):
    """Walk-in crew lock on local y = 0, origin at its sill: a 1.4 x 2.4 m doorway for suited crew and a sliding door."""
    N = M @ T(0, 0, 1.45)
    ring = [chamfered(1.15, 1.55, .35), chamfered(1.15, 1.55, .35), chamfered(.70, 1.20, .2), chamfered(.70, 1.20, .2)]
    tube = [[bm.verts.new(N @ Vector((x, y, z))) for x, z in p] for y, p in zip((-.3, 1.7, 1.7, -.3), ring)]
    for a, b, m in zip(tube, tube[1:] + tube[:1], (CREAM, BRASS, STEEL, STEEL)):   # an open passage through the hull
        for i in range(8):
            bm.faces.new((a[i], a[(i + 1) % 8], b[(i + 1) % 8], b[i])).material_index = m
    box(bm, N, (0, -.28, -1.75), (2.3, .54, .5), STEEL)
    c = bmesh.new()                                  # blank that closes the passage until the room behind it is loaded
    prism(c, I, chamfered(.70, 1.20, .2), -.28, .0, SHADE)
    prism(c, I, chamfered(.5, 1.0, .15), .0, .08, BURG)
    box(c, I, (0, .5, 1.17), (.5, .7, .05), LIGHT)
    finish(c, f"AirlockBlank_{n:02d}", parent).matrix_basis = N
    for z in (-1.42, 1.42):
        box(bm, N, (.75, 1.78, z), (3.2, .10, .10), STEEL)                       # door rails
    box(bm, N, (0, 1.75, 1.68), (.5, .16, .12), LIGHT)
    lock_lamps(f"Airlock_{n:02d}_Light", N @ T(-.92, 1.70, .75), parent, bm)
    handrail(bm, M, -1.0, 1.7, .8, 2.1)
    d = bmesh.new()
    prism(d, I, chamfered(.80, 1.30, .22), -.05, .05, BURG)
    prism(d, T(0, 0, .5), disc(.2, 8), 0, .09, LIGHT)
    box(d, I, (-.55, .1, -.1), (.08, .1, .6), BRASS)
    door = finish(d, f"AirlockDoor_{n:02d}", parent)
    door.matrix_basis = N @ T(0, 1.80, 0)
    hull(f"Collision_AirlockDoor_{n:02d}", door, corners(-.8, .8, -.06, .1, -1.3, 1.3))
    for q, c in enumerate((corners(-1.15, -.70, -.3, 1.7, -1.55, 1.55, N), corners(.70, 1.15, -.3, 1.7, -1.55, 1.55, N),
                           corners(-.7, .7, -.3, 1.7, 1.20, 1.55, N), corners(-.7, .7, -.3, 1.7, -1.55, -1.20, N))):
        hull(f"Collision_Airlock_{n:02d}_{q + 1}", parent, c)
    empty(f"Airlock_{n:02d}", parent, 1.5, N @ Vector((0, 1.7, -1.2)), forward=N.to_3x3() @ Vector((0, 1, 0)))
    return door


def eva_rail(bm, pts, parent, tally, every=2, off=.34):
    """Handrail for spacewalks through (point, outward normal) pairs, on posts, with Grab markers along it."""
    top = [Vector(p) + Vector(n).normalized() * off for p, n in pts]
    for a, b in zip(top, top[1:]):
        beam(bm, I, a, b, .08, BRASS)
    for i, ((p, n), q) in enumerate(zip(pts, top)):
        beam(bm, I, Vector(p) - Vector(n).normalized() * .1, q, .07, STEEL)
        if i % every == 0:
            tally.append(q)
            empty(f"Grab_{len(tally):02d}", parent, .4, q, forward=n)


def rcs(bm, pos, dirs, s, parent, tally):
    """Thruster block with one nozzle per direction, each marked by an RCS_ empty at its mouth."""
    P = Vector(pos)
    box(bm, Matrix.Translation(P), (0, 0, 0), (s, s, s), STEEL)
    for d in dirs:
        d = Vector(d).normalized()
        M = Matrix.Translation(P + d * s * .48) @ d.to_track_quat("Z", "Y").to_matrix().to_4x4()
        box(bm, M, (0, 0, .04 * s), (.72 * s, .72 * s, .08 * s), BRASS)
        lathe(bm, [(.14 * s, 0), (.32 * s, .55 * s), (.26 * s, .55 * s), (.09 * s, .15 * s)], [CREAM, STEEL, SHADE], 8, M)
        tally.append((P + d * s * 1.03, d))
        empty(f"RCS_{len(tally):02d}", parent, s, P + d * s * 1.03, forward=d)


def shield_node(bm, M, s=1.0):
    """Shield emitter on local z = 0: a gold lens held in eight brass petals."""
    lathe(bm, [(1.25 * s, -.1), (1.25 * s, .25 * s), (.95 * s, .5 * s), (.6 * s, .5 * s)], [STEEL, BRASS, BRASS], 8, M)
    lathe(bm, [(.72 * s, .45 * s), (.62 * s, .85 * s), (.28 * s, 1.08 * s)], GOLD, 8, M)
    for k in range(0, 8, 2):
        beam(bm, M @ corner_rot(k), (0, 1.05 * s, .4 * s), (0, .55 * s, 1.2 * s), .22 * s, BRASS, .1 * s)


# ---------------------------------------------------------------- energy: textured, transparent, seamless
def silk(h, w, folds, seed, along=.35):
    """Layered silk: soft sheets of light folded over each other, with a bright hem on each fold. Tiles both ways."""
    rng = np.random.default_rng(seed)
    v, u = np.meshgrid(np.arange(h) / h, np.arange(w) / w, indexing="ij")
    warp = np.zeros((h, w))
    for _ in range(14):                              # whole-number waves keep the picture seamless
        a, b = rng.integers(-3, 4), rng.integers(-3, 4)
        warp += np.sin(2 * np.pi * (a * u + b * v) + rng.uniform(0, 6.28)) / (1.5 + math.hypot(a, b))
    out = np.zeros((h, w))
    for i in range(3):
        a, b = int(rng.integers(1, 3)), folds + i * 2
        phase = (a * along * 3 // 1) * u + b * v + warp * (.55 + .25 * i) + rng.uniform(0, 1)
        saw = phase % 1.0
        body, hem = saw ** 2.5, np.exp(-((1 - saw) / .07)) + np.exp(-(saw / .03))
        fade = .5 + .5 * np.sin(2 * np.pi * (rng.integers(1, 3) * u - rng.integers(1, 3) * v) + warp * 1.5 + rng.uniform(0, 6.28))
        out += (.70 * body + .55 * hem) * fade ** 1.6 / (1 + .45 * i)
    return np.clip(out, 0, 1)


def energy_material(name, alpha, glow):
    """Gold energy whose colour and opacity both follow alpha, an h by w array, stored as an embedded PNG."""
    a = np.clip(alpha, 0, 1)
    px = np.empty((*a.shape, 4), np.float32)
    for c, (low, high) in enumerate(((1.0, 1.0), (.58, .88), (.10, .50))):
        px[..., c] = low + (high - low) * a ** 1.3
    px[..., 3] = a
    img = bpy.data.images.new(name, a.shape[1], a.shape[0], alpha=True)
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


def field_material():
    """Bay force field: nearly clear, faint silk, bright where it meets its emitter frame."""
    v, u = np.meshgrid(np.linspace(0, 1, 256), np.linspace(0, 1, 512), indexing="ij")
    rim = np.minimum(np.minimum(u, 1 - u) * 14.6, np.minimum(v, 1 - v) * 7.8)
    return energy_material("Bay force field", .02 + .08 * silk(256, 512, 2, 5) + .55 * np.exp(-rim / .22), 1.6)


def field_pane(name, parent, mat, w, h, center, rz=0.0):
    """Force field sheet facing local -y, with the texture stretched once across it."""
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    f = bm.faces.new([bm.verts.new((x * w / 2, 0, z * h / 2)) for x, z in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
    f.material_index = mat
    for loop, q in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
        loop[uv].uv = q
    ob = finish(bm, name, parent, normals=False)
    ob.location, ob.rotation_euler = center, (0, 0, rz)
    return ob


# ---------------------------------------------------------------- UVs, clips, export, checks
def unwrap(objects):
    seen = set()
    for ob in objects:
        if ob.type != "MESH" or ob.data.name in seen or ob.data.uv_layers:
            continue
        seen.add(ob.data.name)
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=.001)
        bpy.ops.object.mode_set(mode="OBJECT")


def to_track(ob, name, interpolation="CUBIC"):
    """Files the keys just set as a clip on its own NLA track."""
    ad = ob.animation_data
    act = ad.action
    act.name = f"{name}_{ob.name}"
    for fc in act.fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = interpolation
            kp.easing = "EASE_IN_OUT"
    slot = ad.action_slot
    track = ad.nla_tracks.new()
    track.name = name                                # same-named tracks export as one clip
    st = track.strips.new(name, 1, act)
    if st.action_slot is None:
        st.action_slot = slot
    ad.action = None
    track.mute = True


def move_clip(name, ob, keys, interpolation="CUBIC", axis=2):
    """keys: (frame, offset or None, turn in degrees or None[, scale]) relative to the rest pose."""
    l0, r0, s0 = ob.location.copy(), ob.rotation_euler.copy(), ob.scale.copy()
    for f, off, turn, *sc in keys:
        if off is not None:
            ob.location = l0 + Vector(off)
            ob.keyframe_insert("location", frame=f)
        if turn is not None:
            e = r0.copy()
            e[axis] += math.radians(turn)
            ob.rotation_euler = e
            ob.keyframe_insert("rotation_euler", frame=f)
        if sc:
            ob.scale = sc[0]
            ob.keyframe_insert("scale", frame=f)
    to_track(ob, name, interpolation)
    ob.location, ob.rotation_euler, ob.scale = l0, r0, s0


REST_POSE = {}


def pose(objects, **clips):
    """Shows the given clips, each at its own frame (Name=frame); everything else goes to its rest pose."""
    for ob in objects:
        if ob not in REST_POSE:
            continue
        ob.matrix_basis = REST_POSE[ob]
        for tr in ob.animation_data.nla_tracks:
            if tr.name in clips:
                vals = {}
                for fc in tr.strips[0].action.fcurves:
                    vals.setdefault(fc.data_path, {})[fc.array_index] = fc.evaluate(clips[tr.name])
                for path, v in vals.items():
                    setattr(ob, path, [v[i] for i in range(len(v))])
    bpy.context.view_layer.update()


def plain_names(path):
    """Drops the .001 endings Blender adds when two files are built in one scene, so markers keep their agreed names."""
    raw = open(path, "rb").read()
    n = struct.unpack("<I", raw[12:16])[0]
    data = json.loads(raw[20:20 + n])
    taken = {d.get("name") for d in data["nodes"]}
    for d in data["nodes"]:
        stem, dot, end = d.get("name", "").rpartition(".")
        if dot and end.isdigit() and len(end) == 3 and stem not in taken:
            d["name"] = stem
            taken.add(stem)
    js = json.dumps(data, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)
    rest = raw[20 + n:]
    with open(path, "wb") as f:
        f.write(struct.pack("<4sII", b"glTF", 2, 20 + len(js) + len(rest)) + struct.pack("<I4s", len(js), b"JSON") + js + rest)


def export(path, objects, colors="MATERIAL"):
    """Writes the objects and all their clips. Afterwards the tracks stay muted and pose() drives the scene."""
    bpy.ops.object.select_all(action="DESELECT")
    for ob in objects:
        ob.select_set(True)
        if ob.animation_data:
            REST_POSE[ob] = ob.matrix_basis.copy()
            for tr in ob.animation_data.nla_tracks:
                tr.mute = False
    bpy.ops.export_scene.gltf(filepath=os.path.join(HERE, path), export_format="GLB", use_selection=True, export_apply=True,
                              export_animations=True, export_animation_mode="NLA_TRACKS", export_vertex_color=colors)
    plain_names(os.path.join(HERE, path))
    for ob in objects:
        if ob.animation_data:
            for tr in ob.animation_data.nla_tracks:
                tr.mute = True
    pose(objects)


def helper(ob):
    return ob.name.startswith(("Collision_", "Trigger_"))


def solids(objects):
    return [o for o in objects if o.type == "MESH" and not helper(o)]


def count(objects):
    n = 0
    for ob in solids(objects):
        ob.data.calc_loop_triangles()
        n += len(ob.data.loop_triangles)
    return n


def tree(ob):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.transform(ob.matrix_world)
    t = BVHTree.FromBMesh(bm)
    bm.free()
    return t


def clearance(movers, trees):
    """Smallest vertex-to-surface distance from movers to the named trees, and any overlapping pairs."""
    best, who, hits = 1e9, None, []
    for m in movers:
        mt = tree(m)
        for name, t in trees.items():
            if mt.overlap(t):
                hits.append((m.name, name))
            for v in m.data.vertices:
                d = t.find_nearest(m.matrix_world @ v.co, best)[3]
                if d is not None and d < best:
                    best, who = d, name
    return round(best, 2), who, hits


def authority(jets):
    """Twelve pushes and turns: can a non-negative mix of (position, exhaust direction) jets make each one?"""
    L = max(p.length for p, _ in jets)
    W = np.array([[*(-d), *((p / L).cross(-d))] for p, d in jets]).T
    out = {}
    for ax, name in enumerate(("x", "y", "z", "turn x", "turn y", "turn z")):
        for s in (1, -1):
            b = np.zeros(6)
            b[ax] = s
            act, x = [], np.zeros(W.shape[1])        # Lawson-Hanson non-negative least squares
            for _ in range(200):
                g = W.T @ (b - W @ x)
                g[act] = -1
                j = int(np.argmax(g))
                if g[j] < 1e-9:
                    break
                act.append(j)
                while act:
                    z = np.zeros_like(x)
                    z[act] = np.linalg.lstsq(W[:, act], b, rcond=None)[0]
                    if min(z[act]) > 1e-12:
                        x = z
                        break
                    bad = [i for i in act if z[i] <= 1e-12]
                    t = min(x[i] / (x[i] - z[i]) if x[i] != z[i] else 0 for i in bad)
                    x = x + t * (z - x)
                    act = [i for i in act if x[i] > 1e-12]
            out[("+" if s > 0 else "-") + name] = bool(np.linalg.norm(W @ x - b) < 1e-6)
    return out


# ---------------------------------------------------------------- presentation, never exported
def sun(name, toward, energy, color, angle=2):
    d = bpy.data.lights.new(name, "SUN")
    d.energy, d.color, d.angle = energy, color, math.radians(angle)
    o = bpy.data.objects.new(name, d)
    o.rotation_euler = Vector(toward).to_track_quat("-Z", "Y").to_euler()
    bpy.context.collection.objects.link(o)


def lamp(kind, loc, energy, color=(1, .8, .58), size=1.0, size_y=None, toward=None):
    d = bpy.data.lights.new("Lamp", kind)
    d.energy, d.color = energy, color
    if kind == "AREA":
        d.shape, d.size, d.size_y = "RECTANGLE", size, size_y or size
    else:
        d.shadow_soft_size = size
    o = bpy.data.objects.new("Lamp", d)
    o.location = loc
    if toward:
        o.rotation_euler = Vector(toward).to_track_quat("-Z", "Y").to_euler()
    bpy.context.collection.objects.link(o)
    return o


def studio(suns=1.0):
    """Starfield, suns, bloom and camera."""
    scene = bpy.context.scene
    world = bpy.data.worlds.new("Space")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    N, link = nt.nodes.new, nt.links.new
    coord, vor, ramp = N("ShaderNodeTexCoord"), N("ShaderNodeTexVoronoi"), N("ShaderNodeValToRGB")
    vor.inputs["Scale"].default_value = 150
    ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[0].color = .02, (.95, .93, .9, 1)
    ramp.color_ramp.elements[1].position, ramp.color_ramp.elements[1].color = .06, (0, 0, 0, 1)
    link(coord.outputs["Generated"], vor.inputs["Vector"])
    link(vor.outputs["Distance"], ramp.inputs["Fac"])
    noise, haze, mix = N("ShaderNodeTexNoise"), N("ShaderNodeValToRGB"), N("ShaderNodeMixRGB")
    noise.inputs["Scale"].default_value, noise.inputs["Detail"].default_value = 2.2, 8
    haze.color_ramp.elements[0].position, haze.color_ramp.elements[0].color = .40, (.005, .007, .015, 1)
    haze.color_ramp.elements[1].position, haze.color_ramp.elements[1].color = .75, (.013, .022, .045, 1)
    link(coord.outputs["Generated"], noise.inputs["Vector"])
    link(noise.outputs["Fac"], haze.inputs["Fac"])
    mix.blend_type = "ADD"
    mix.inputs[0].default_value = 1
    link(haze.outputs["Color"], mix.inputs[1])
    link(ramp.outputs["Color"], mix.inputs[2])
    cam_bg, env_bg, pick, path = nt.nodes["Background"], N("ShaderNodeBackground"), N("ShaderNodeMixShader"), N("ShaderNodeLightPath")
    link(mix.outputs["Color"], cam_bg.inputs["Color"])
    # reflections see a soft gradient, so metal reads as metal
    sep, grad = N("ShaderNodeSeparateXYZ"), N("ShaderNodeValToRGB")
    link(coord.outputs["Generated"], sep.inputs["Vector"])
    link(sep.outputs["Z"], grad.inputs["Fac"])
    cr = grad.color_ramp.elements
    cr[0].position, cr[0].color = 0, (.05, .08, .12, 1)
    cr[1].position, cr[1].color = 1, (.36, .33, .30, 1)
    cr.new(.5).color = (.11, .12, .15, 1)
    link(grad.outputs["Color"], env_bg.inputs["Color"])
    link(path.outputs["Is Camera Ray"], pick.inputs["Fac"])
    link(env_bg.outputs[0], pick.inputs[1])
    link(cam_bg.outputs[0], pick.inputs[2])
    link(pick.outputs[0], nt.nodes["World Output"].inputs["Surface"])

    sun("Key", (.25, .80, -.55), 4.2 * suns, (1, .92, .80))
    sun("Rim", (-.75, -.60, -.10), 2.6 * suns, (.50, .72, 1))
    sun("Under", (-.2, .4, 1), .9 * suns, (.72, .78, .95), 30)
    sun("SideFill", (-1, .15, -.1), 1.1 * suns, (.85, .88, 1), 20)

    scene.use_nodes = True
    ct = scene.node_tree
    layers = next((n for n in ct.nodes if n.type == "R_LAYERS"), None) or ct.nodes.new("CompositorNodeRLayers")
    comp = next((n for n in ct.nodes if n.type == "COMPOSITE"), None) or ct.nodes.new("CompositorNodeComposite")
    glare = ct.nodes.new("CompositorNodeGlare")
    glare.glare_type = "BLOOM"
    for name, val in (("Threshold", 1.3), ("Strength", .25), ("Size", .4)):
        if name in glare.inputs:
            glare.inputs[name].default_value = val
    ct.links.new(layers.outputs["Image"], glare.inputs["Image"])
    ct.links.new(glare.outputs["Image"], comp.inputs["Image"])

    cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
    cam.data.clip_end = 5000
    bpy.context.collection.objects.link(cam)
    scene.camera = cam
    scene.render.engine = "BLENDER_EEVEE_NEXT"
    scene.eevee.taa_render_samples = 48
    scene.eevee.use_raytracing = True
    scene.eevee.shadow_pool_size = "1024"            # rooms with many lamps lose shadows at the default size
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.render.resolution_x, scene.render.resolution_y = 1600, 900
    return cam


def aim(loc, target, lens=50, spin=None):
    """spin: for straight-down views, the camera's turn about the vertical in degrees."""
    cam = bpy.context.scene.camera
    cam.data.lens = lens
    cam.location = loc
    cam.rotation_euler = (0, 0, math.radians(spin)) if spin is not None else \
        (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()


def shoot(name):
    if DRAFT:
        bpy.context.scene.eevee.taa_render_samples = 16
        bpy.context.scene.render.resolution_percentage = 50
    bpy.context.scene.render.filepath = os.path.join(HERE, "renders", name + ".png")
    bpy.ops.render.render(write_still=True)


def build():
    scene = setup()
    IDLE_END, LOCK_END = 241, 331


    # ================================================================ PETTY CASH
    def build_craft():
        """Four-seat armored tender: faceted octagonal cabin ahead of a strongroom frame, with four square drives."""
        croot = empty("PettyCash", None, 2)
        outline = [(-1.1, -1.7), (1.1, -1.7), (1.8, -1.0), (1.8, 1.0), (1.1, 1.7), (-1.1, 1.7), (-1.8, 1.0), (-1.8, -1.0)]
        jets, mains, glows = [], [], []

        def sec(sx, sz, dz=0):
            return [(x * sx, z * sz + dz) for x, z in outline]

        bm = bmesh.new()
        st = [(-5.05, sec(.30, .16, -.80)), (-4.75, sec(.48, .30, -.68)), (-4.35, sec(.64, .47, -.50)), (-3.05, sec(.96, .97, -.02)), (-2.85, sec(1, 1)),
              (-1.75, sec(1, 1)), (-.62, sec(1, 1)), (.35, sec(1, 1)), (.60, sec(.93, .93))]
        side = [CREAM, CREAM, BURG, BURG, BURG, CREAM, BURG, BURG]
        grid = loft_y(bm, st, [CREAM, CREAM, [CREAM, CREAM, BURG, BURG, BURG, BURG, BURG, CREAM], BRASS, side, side, side, STEEL], cap=CREAM)
        glazed = [grid[2][i] for i in (2, 3, 4, 5, 6)]   # flank, shoulder and roof panes of the cockpit
        panes = [[v.co.copy() for v in f.verts] for f in glazed]
        for f in glazed:
            bm.faces.remove(f)
        dent(bm, grid[5][2], Vector((-1.0, 0, 0)), CREAM, STEEL)
        # cockpit interior: bulkhead, deck, seats and console
        box(bm, I, (0, -2.75, 0), (2.9, .08, 2.9), CREAM)
        box(bm, I, (0, -3.40, -1.02), (2.0, 1.2, .08), STEEL)
        for s in (-1, 1):
            box(bm, I, (s * .55, -3.05, -.6), (.6, .55, .14), SHADE)
            box(bm, I, (s * .55, -2.84, -.15), (.6, .12, .9), SHADE)
        box(bm, I, (0, -3.85, -.62), (1.3, .3, .4), SHADE)
        box(bm, I, (0, -3.74, -.45), (1.1, .1, .16), GOLD)
        box(bm, I, (0, -2.95, 1.1), (1.2, .3, .06), LIGHT)
        for q in panes:                                  # thick window frames
            for a, b in zip(q, q[1:] + q[:1]):
                beam(bm, I, a, b, .15, BRASS)
        # airlock vestibule behind the hatch, and the hatch frame
        box(bm, I, (1.2, -1.18, .96), (.5, .7, .06), LIGHT)
        box(bm, I, (.84, -1.18, -.05), (.06, .7, 1.5), SHADE)
        for y in (-1.75, -.62):
            box(bm, I, (1.80, y, 0), (.10, .10, 2.1), BRASS)
        for z in (-1.0, 1.0):
            box(bm, I, (1.80, -1.185, z), (.10, 1.2, .10), BRASS)
        handrail(bm, R(-90, "Z"), .32, 1.8, -.5, .5, .16)
        for y in (-1.9, -1.0, -.1):                      # starboard ports
            window(bm, R(90, "Z") @ T(y, 1.8, .30), .42, .62, True, .12, .03, .08)
        for y in (-2.45, .1):
            box(bm, I, (0, y, 1.7), (2.1, .05, .03), SHADE)
        collar(bm, T(0, -1.2, 2.02) @ R(90, "X"))        # roof docking collar on its plinth
        lathe(bm, [(1.28, 1.45), (1.28, 1.62), (1.18, 1.72)], [BURG, BRASS], 24, T(0, -1.2, 0))
        for s in (-1, 1):
            for u in (-1, 1):                            # attitude thrusters, each on its own clear corner
                rcs(bm, (s * 1.62, -2.45, u * 1.50), [(s, 0, 0), (0, 0, u)], .30, croot, jets)
                rcs(bm, (s * 3.25, 3.1, u * 1.62), [(s, 0, 0)], .30, croot, jets)
                rcs(bm, (s * 2.5, 1.6, u * 2.36), [(0, 0, u)], .30, croot, jets)
                rcs(bm, (s * 2.5, .62, u * 1.62), [(0, -1, 0)], .34, croot, jets)
            box(bm, I, (s * 3.22, 2.3, 1.62), (.12, .3, .16), RED if s > 0 else GREEN)
            box(bm, I, (s * .72, -4.88, -.70), (.26, .2, .16), LIGHT)
            shield_node(bm, T(s * 1.42, .15, -1.32) @ R(135 * s, "Y"), .22)
        # strongroom frame: longerons, rings and two sealed lockers
        for sx in (-1, 1):
            for sz in (-1, 1):
                box(bm, I, (sx * 1.25, 2.55, sz * 1.25), (.22, 4.1, .22), STEEL)
                for y in (1.2, 3.4):
                    beam(bm, I, (sx * 1.25, y - .3, sz * 1.25), (sx * 2.3, y, sz * 1.62), .24, STEEL)
        for y in (.75, 2.45, 4.45):
            for s in (-1, 1):
                box(bm, I, (0, y, s * 1.25), (2.5, .2, .22), STEEL)
                box(bm, I, (s * 1.25, y, 0), (.22, .2, 2.5), STEEL)
        for y in (1.6, 3.3):
            prism(bm, T(0, y, 0), chamfered(1.12, 1.12, .3), -.72, .72, BURG)
            for s in (-1, 1):
                S = R(-90 * s, "Z") @ T(-s * y, 0, 0)
                prism(bm, S, chamfered(.5, .85, .12), 1.1, 1.18, CREAM)
                prism(bm, S, disc(.26, 12), 1.1, 1.26, BRASS)
        prism(bm, T(0, 4.3, 0), chamfered(1.0, 1.0, .25), -.2, .45, STEEL)           # reactor pack
        for z in (-.5, 0, .5):
            box(bm, I, (0, 4.77, z), (1.5, .08, .2), SHADE)
        box(bm, I, (0, 4.80, .85), (.3, .1, .16), LIGHT)
        for s in (-1, 1):                                # flush armored radiators, roof and belly
            for x in (-.62, .62):
                box(bm, I, (x, 2.5, s * 1.44), (1.16, 3.5, .10), STEEL)
                for j in range(9):
                    box(bm, I, (x, .95 + j * .39, s * 1.56), (1.1, .10, .18), BRASS if j % 4 == 0 else CREAM)
        for sx in (-1, 1):                               # four square drive units
            for sz in (-1, 1):
                M = T(sx * 2.5, 0, sz * 1.62)
                loft_y(bm, [(.72, chamfered(.36, .36, .08)), (.95, chamfered(.58, .58, .12)), (1.7, chamfered(.68, .68, .14)), (2.8, chamfered(.68, .68, .14)),
                            (3.75, chamfered(.62, .62, .12)), (4.0, chamfered(.54, .54, .1)), (4.35, chamfered(.54, .54, .1))],
                       [STEEL, CREAM, BURG, BURG, BRASS, STEEL], M, SHADE)
                wall = [chamfered(w, w, .1) for w in (.54, .70, .64, .46)]           # open nozzle
                loft_y(bm, [(4.33, wall[0]), (5.0, wall[1]), (5.0, wall[2]), (4.45, wall[3])], [CREAM, BRASS, SHADE], M, SHADE)
                for u in (-.24, .24):
                    box(bm, M, (u, 4.72, 0), (.05, .08, 1.04), STEEL)
                    box(bm, M, (0, 4.72, u), (1.04, .08, .05), STEEL)
                g = bmesh.new()
                box(g, M, (0, 4.58, 0), (.90, .12, .90), GOLD)
                mains.append((M @ Vector((0, 5.05, 0)), Vector((0, 1, 0))))
                ob = finish(g, f"PettyCash_DriveGlow_{len(mains)}", croot, M @ Vector((0, 4.52, 0)))
                ob.scale = (.12, .3, .12)
                glows.append(ob)
                empty(f"Main_{len(mains):02d}", croot, .6, mains[-1][0], forward=(0, 1, 0))
        prism(bm, T(0, -3.9, -1.32), chamfered(.34, .20, .08), -.5, .9, STEEL)       # chin emitter for self-defence
        lathe(bm, [(.11, 0), (.09, .55), (.12, .58), (.12, .68), (.06, .68)], [STEEL, BRASS, BRASS, GOLD], 10, T(0, -4.4, -1.32) @ R(90, "X"))
        empty("Muzzle_01", croot, .5, (0, -5.1, -1.32), forward=(0, -1, 0))
        for s in (-1, 1):                                # sleeves for the landing legs
            box(bm, I, (s * .95, -2.0, -1.74), (.5, .5, .25), STEEL)
            box(bm, I, (s * 2.5, 2.9, -2.32), (.5, .5, .20), STEEL)
        lathe(bm, [(.09, 1.4), (.05, 2.3), (.02, 2.5)], STEEL, 6, T(1.0, .55, 0))
        finish(bm, "PettyCash_Hull", croot)

        bm = bmesh.new()
        for q in panes:
            pane(bm, q, (0, -3.6, -.4))
        finish(bm, "PettyCash_CockpitGlass", croot, normals=False)

        bm = bmesh.new()                                 # hatch, hinged at its forward edge
        box(bm, I, (1.86, -1.185, 0), (.12, 1.0, 1.86), CREAM)
        box(bm, I, (1.94, -1.185, .45), (.06, .30, .30), LIGHT)
        box(bm, I, (1.95, -.85, -.1), (.08, .08, .5), BRASS)
        for z in (-.6, .6):
            box(bm, I, (1.96, -1.62, z), (.14, .30, .22), STEEL)
        hatch = finish(bm, "PettyCash_Hatch", croot, (1.98, -1.75, 0))
        hull("Collision_PettyCash_Hatch", hatch, corners(-.18, .05, .06, 1.07, -.93, .93))

        feet = []                                        # modelled down, then stowed: the file rests with its gear up
        for name, x, y, top, up in (("FwdStbd", -.95, -2.0, -1.62, .72), ("FwdPort", .95, -2.0, -1.62, .72),
                                    ("AftStbd", -2.5, 2.9, -2.22, .50), ("AftPort", 2.5, 2.9, -2.22, .50)):
            bm = bmesh.new()
            M = T(x, y, 0)
            lathe(bm, [(.13, -2.85), (.13, top + .12)], STEEL, 8, M)
            lathe(bm, [(.44, -3.0), (.44, -2.90), (.2, -2.78), (.16, -2.62)], [SHADE, STEEL, BRASS], 8, M)
            ob = finish(bm, f"PettyCash_Foot_{name}", croot, (x, y, top))
            ob.location.z += up
            hull(f"Collision_PettyCash_Foot_{name}", ob, corners(-.44, .44, -.44, .44, -3.0 - top, -2.75 - top))
            feet.append((ob, up))
        for part, pts in (("Nose", [(x, y, z) for y, o in st[:6] for x, z in o]), ("Aft", [(x, y, z) for y, o in st[6:] for x, z in o]),
                          ("Core", [(min(x, .80), y, z) for y, o in st[5:7] for x, z in o]),               # inboard of the hatch vestibule
                          ("Sill", [(x, y, max(min(z, -1.0), -1.7)) for y, o in st[5:7] for x, z in o if z < 0]),
                          ("Lintel", [(x, y, max(z, 1.0)) for y, o in st[5:7] for x, z in o if z > 0])):
            hull(f"Collision_PettyCash_{part}", croot, pts)
        hull("Collision_PettyCash_Frame", croot, corners(-1.4, 1.4, .6, 4.8, -1.55, 1.55))
        for sx in (-1, 1):
            for sz in (-1, 1):
                hull(f"Collision_PettyCash_Drive_{'Port' if sx > 0 else 'Stbd'}{'Up' if sz > 0 else 'Low'}", croot,
                     corners(sx * 2.5 - .7, sx * 2.5 + .7, .62, 5.08, sz * 1.62 - .7, sz * 1.62 + .7))
        empty("Gear_Contact", croot, 1, (0, 0, -3.0))       # landing gear footprint, gear down
        empty("Port_01", croot, 1, (0, -1.2, 2.02), forward=(0, 0, 1))               # roof docking collar
        empty("Port_02", croot, 1, (1.92, -1.185, -.95), forward=(1, 0, 0))          # crew hatch sill
        return croot, hatch, feet, glows, jets, mains


    craft, hatch, feet, craft_glows, craft_jets, craft_mains = build_craft()

    # ================================================================ COMPOUND INTEREST
    root = empty("CompoundInterest", None, 20)
    JETS, MAINS, TUBES, GRABS, LOCKS = [], [], [], [], []

    HALL0, HALL1 = 26.4, 37.4                            # the trading hall's glazed storeys
    BOW = 23.5                                           # bow face at the bay
    FLOOR, CEIL, BW, BD = -7.6, 1.3, 14.6, 15.0           # launch bay floor, ceiling, width, depth
    hw = BW / 2


    # ---------------------------------------------------------------- hull shell: lower form, solid after body, roof
    bm = bmesh.new()
    lo = [-19, -18.2, -17.5, -16.2, -15, -14.6, -13.4, FLOOR - 3.9, FLOOR - .7, CEIL + .6, 5, 8, 11, 13.6, 14.9, 16.2, 17.6, 19, 20.5, 22, 23.3, 24.6, 25.6, HALL0]
    grid = skin(bm, [plan(z) for z in lo], STEEL, cap=CREAM)


    def passage(f, k, z0, z1):
        """Opens the middle 2.2 m of a hull panel for a crew lock."""
        mat = f.material_index
        a, b = [next(v for v in f.verts if (v.co - plan(z0)[q % 8]).length < 1e-4) for q in (k, k + 1)]
        c, d = [next(v for v in f.verts if (v.co - plan(z1)[q % 8]).length < 1e-4) for q in (k + 1, k)]
        cut = [bm.verts.new(p.co.lerp(q.co, .5 + s * 1.1 / (p.co - q.co).length)) for p, q, s in ((a, b, -1), (a, b, 1), (d, c, 1), (d, c, -1))]
        bm.faces.remove(f)
        bm.faces.new((a, cut[0], cut[3], d)).material_index = mat
        bm.faces.new((cut[1], b, c, cut[2])).material_index = mat


    for k in (1, 3, 5, 7):                               # the four crew locks on the diagonals
        for j in (5, 6):
            passage(grid[j][k], k, lo[j], lo[j + 1])
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    bow = grid[8][0]                                     # cut the launch bay into the bow face
    corner = {(v.co.x > 0, v.co.z > -4): v for v in bow.verts}
    bm.faces.remove(bow)
    cut = {(sx, top): bm.verts.new((hw if sx else -hw, -BOW, CEIL if top else FLOOR)) for sx in (False, True) for top in (False, True)}
    ring = [(False, False), (True, False), (True, True), (False, True)]
    for i in range(4):
        bm.faces.new((corner[ring[i]], corner[ring[(i + 1) % 4]], cut[ring[(i + 1) % 4]], cut[ring[i]])).material_index = STEEL
    WIDE, THROAT, yb = 10.2, -20.2, -BOW + BD            # behind the doors the room opens out to a full workshop
    room = [(hw, THROAT), (WIDE, THROAT + .5), (WIDE, yb), (-WIDE, yb), (-WIDE, THROAT + .5), (-hw, THROAT)]
    rows = [[cut[(True, up)]] + [bm.verts.new((x, y, CEIL if up else FLOOR)) for x, y in room] + [cut[(False, up)]] for up in (False, True)]
    for i in range(7):
        bm.faces.new((rows[0][i], rows[0][i + 1], rows[1][i + 1], rows[1][i])).material_index = CREAM
    bm.faces.new(rows[0]).material_index = STEEL
    bm.faces.new(rows[1][::-1]).material_index = CREAM
    hi = [HALL1, 38.5, 39.6, 40.6, 41.5, 42.4, 43.3, 44.2, 45, 45.8, 46.4, 46.9]
    skin(bm, [plan(z) for z in hi], [BURG if j < 9 else BRASS for j in range(len(hi))], cap=CREAM)
    AFT = [HALL0, 32, 33.95, 37.05, HALL1]
    passage(skin(bm, [plan(z)[2:8] for z in AFT], STEEL)[2][2], 4, AFT[2], AFT[3])    # after body behind the hall, with the stern lock
    Z = 46.9                                             # control room drum
    lathe(bm, [(9.0, Z - .2), (8.4, Z + .3), (8.4, Z + 1.1), (8.4, Z + 3.2), (9.1, Z + 3.4), (9.1, Z + 4.0), (7.4, Z + 4.8), (3.2, Z + 5.1), (3.0, Z + 5.6), (2.0, Z + 5.9)],
          [BRASS, CREAM, STEEL, BRASS, CREAM, BURG, BURG, BRASS, STEEL])
    for i in range(8):                                   # brass sheer lines follow every corner of the form
        for zs, w in ((lo[1:] + ([32, HALL1] if i > 1 else []), .42), (hi[3:], .32)):
            pts = [plan(z, .09)[i] for z in zs]
            for a, b in zip(pts, pts[1:]):
                beam(bm, I, a, b, w, BRASS)
    finish(bm, "CoreHull", root)

    # ---------------------------------------------------------------- armor plates and recessed windows, deck by deck
    wins_count, pods = [], 0
    plates, wins, gear = bmesh.new(), bmesh.new(), bmesh.new()
    # Piers: side, centre height, label
    PIERS = [(1, 21.0, "PortUpper"), (1, -9.4, "PortLower"), (-1, 16.6, "StbdUpper"), (-1, -3.0, "StbdLower")]
    # clear zones on each facet: x range (metres from the facet's middle), z range
    KEEP = {0: [(-9, 9, FLOOR - 4.6, CEIL + 4.6), (-3, 3, 5.4, 10.5)], 4: [(-8.6, 8.6, -10.4, 10.4), (-6.2, 6.2, 30.0, 33.8), (-2.3, 2.3, 33.3, 37.4)],
            1: [(-2.2, 2.2, -15, -11), (-7.2, 7.2, 5.9, 9.1)], 7: [(-2.2, 2.2, -15, -11), (-7.2, 7.2, 5.9, 9.1)], 3: [(-2.2, 2.2, -15, -11), (-7.2, 7.2, 5.9, 9.1)], 5: [(-2.2, 2.2, -15, -11), (-7.2, 7.2, 5.9, 9.1)]}
    for s, z, _ in PIERS:
        KEEP.setdefault(2 if s > 0 else 6, []).append((-4.4, 4.4, z - 3.7, z + 3.7))


    def clear(k, x0, x1, z0, z1):
        return all(x1 <= a or x0 >= b or z1 <= c or z0 >= d for a, b, c, d in KEEP.get(k, []))


    def course(k, z0, z1, cols, tone, glazed=True, t=.18):
        """One deck of facet k: a course of armor with a strip of ports above it."""
        top = z1 - 1.36 if glazed else z1 - .08
        p0, p1 = plan(z0 + .04), plan(top)
        a0, b0, a1, b1 = p0[k], p0[(k + 1) % 8], p1[k], p1[(k + 1) % 8]
        L = (b0 - a0).length
        e, g = .45 / L, .05 / L
        for i in range(cols):
            u0, u1 = e + (1 - 2 * e) * i / cols + g, e + (1 - 2 * e) * (i + 1) / cols - g
            if clear(k, (u0 - .5) * L, (u1 - .5) * L, z0, z1):
                slab(plates, [a0.lerp(b0, u0), a0.lerp(b0, u1), a1.lerp(b1, u1), a1.lerp(b1, u0)], t, random.choice(tone))
        if not glazed:
            return
        zc = z1 - .68
        n = int((L - 2.4) / 2.5)
        lit = True
        for i in range(n):
            x = (i + .5 - n / 2) * 2.5
            if not clear(k, x - .6, x + .6, zc - .6, zc + .6):
                continue
            if random.random() < .25:                    # rooms run in groups, lit or dark together
                lit = random.random() < .82
            window(wins, spot(k, .5 + x / L, zc), .5, .9, lit)
            wins_count.append(k)


    MAIN = (BURG,)
    for k in range(8):
        wide = k in (1, 7)
        aft = k in (3, 5)
        course(k, -18.9, -15.05, 3, (CREAM,), False, .26)
        for j in range(9):
            z = -15 + 3 * j if j < 9 else 0
            course(k, z, z + 3, (4, 3)[j % 2], MAIN if j % 4 != 3 else (BURG, BURG, CREAM), j in (1, 2, 4, 5, 7, 8))
        for j, z in enumerate((12.1, 15.1, 18.1, 21.1)):
            if aft and j > 0:                            # flush armored radiators on both quarters
                for f in range(4):
                    course(k, z + .75 * f, z + .75 * f + .5, 1, (BRASS if f % 2 else STEEL,), False, .42)
            else:
                course(k, z, z + 3, ((4, 6, 8, 10)[j] if wide else (4, 3)[j % 2]), MAIN, j in (1, 2))
        course(k, 24.1, HALL0 - .05, 12 if wide else 7 if aft else 4, (CREAM,), False, .30)
        if k in (2, 3, 4, 5, 6):
            for z in (26.5, 30.1, 33.7):
                course(k, z, z + 3.6, 6 if aft else 4 if k == 4 else 5, MAIN)
            course(k, 37.45, 40.55, 6 if aft else 4, (CREAM,), False, .26)
        else:
            course(k, 41.6, 43.25, 9 if wide else 3, MAIN, False)
        F = face_rot(k)
        for i in (-1, 0, 1):                             # control room: three armored panes on every face
            window(wins, F @ T(i * 2.16, 8.4, Z + 2.15), 1.72, 1.62, True, .34, .06, .16, BRASS)
        if k % 2:                                        # crew locks low on the diagonals
            LOCKS.append(airlock(gear, upright(spot(k, .5, -13.0)) @ T(0, 0, -1.45), len(LOCKS) + 1, root))
            for x in (-5.2, 0, 5.2):                     # escape deck: twelve 24-seat pods behind octagonal hatches
                M = spot(k, .5, 7.5) @ T(x, 0, 0)
                prism(gear, M, chamfered(1.75, 1.6, .7), -.1, .22, STEEL)
                prism(gear, M, chamfered(1.42, 1.42, .59), .1, .34, CREAM)
                prism(gear, M, chamfered(.62, .62, .26), .3, .46, BRASS)
                box(gear, M, (0, .34, -1.02), (1.1, .1, .16), GOLD)
                pods += 1
                empty(f"Escape_{pods:02d}", root, 2, M @ Vector((0, .5, 0)), forward=M.to_3x3() @ Vector((0, 1, 0)))
    M = spot(4, .5, 31.9)                                # the House gallery: family commons looking out over the stern
    for x in (-3.9, 0, 3.9):
        window(wins, M @ T(x, 0, 0), 3.2, 2.5, True, .34, .06, .2, BRASS)
        for q in (-.55, .55):
            box(wins, M, (x + q, .2, 0), (.10, .2, 2.5), BRASS)
    finish(plates, "ArmorPlating", root)
    finish(wins, "RecessedWindows", root)

    # ---------------------------------------------------------------- the trading hall: three storeys of framed armored glass in the prow
    PROW = [Vector((p.x, p.y, 0)) for p in (plan(32)[i] for i in (7, 0, 1, 2))]      # starboard shoulder, bow corners, port shoulder
    SHOULDER = -PROW[0].y


    def lift(p, z):
        return Vector((p.x, p.y, z))


    def sweep(bm, prof, mats, cap=STEEL):
        """Runs a closed (offset, height) profile round the prow."""
        lines = [offset(PROW, d, wrap=False) for d, _ in prof]
        skin(bm, [[lift(lines[j][i], z) for j, (_, z) in enumerate(prof)] for i in range(4)],
             [mats if isinstance(mats, int) else list(mats)] * 4, cap)


    def edge_frame(a, b, origin):
        d = (b - a).normalized()
        return frame_of(d, Vector((d.y, -d.x, 0)), Vector((0, 0, 1)), origin)


    glass, frame = bmesh.new(), bmesh.new()
    INSET = offset(PROW, -.42, wrap=False)               # panes sit deep in their frames
    for a, b in zip(INSET, INSET[1:]):
        pane(glass, [lift(a, HALL0), lift(b, HALL0), lift(b, HALL1), lift(a, HALL1)], (0, -25, 32))
    finish(glass, "TradingHallGlass", root, normals=False)
    G1, G2 = HALL0 + 3.6, HALL0 + 7.3
    for z0, z1 in ((HALL0, HALL0 + 1.35), (G1 - .45, G1 + 1.15), (G2 - .45, G2 + 1.15), (HALL1 - .6, HALL1)):       # armor belts at every gallery
        sweep(frame, [(-.75, z0), (.10, z0), (.17, z0 + .12), (.17, z1 - .12), (.10, z1), (-.75, z1)], [STEEL, BRASS, BURG, BRASS, STEEL, SHADE])
    for z in (HALL0 + 2.25, G1 + 2.2, G2 + 2.0):         # each belt of ports is split once across
        sweep(frame, [(-.70, z - .13), (.06, z - .13), (.06, z + .13), (-.70, z + .13)], STEEL)
    for a, b in zip(PROW, PROW[1:]):
        L = (b - a).length
        n = round(L / 1.75)
        M = edge_frame(a, b, a)
        for i in range(n + 1):
            big = i % 6 == 0 or i == n
            w = .95 if big else .52
            box(frame, M, (min(max(L * i / n, .3), L - .3), -.33, (HALL0 + HALL1) / 2), (w, .92 if big else .80, 10.9), BRASS if i in (0, n) else BURG if big else STEEL)
    for z, w0 in ((G1 - .17, -5.4), (G2 - .17, -4.4)):   # galleries follow the glass; the middle stays open
        sweep(frame, [(w0, z), (-.7, z), (-.7, z + .35), (w0, z + .35)], [CREAM, STEEL, SHADE, BRASS])
        sweep(frame, [(w0 - .06, z + 1.32), (w0 + .06, z + 1.32), (w0 + .06, z + 1.44), (w0 - .06, z + 1.44)], BRASS)
        sweep(frame, [(w0 + .25, z - .1), (w0 + .6, z - .1), (w0 + .6, z + .02), (w0 + .25, z + .02)], LIGHT)
        rim = offset(PROW, w0 + .6, wrap=False)
        for a, b in zip(rim, rim[1:]):
            n = round((b - a).length / 4.4)
            M = edge_frame(a, b, a)
            for i in range(n + 1):
                x = (b - a).length * i / n
                box(frame, M, (x, 0, z - 1.7), (.34, .34, 3.4), CREAM)               # columns, tables and screens
                if i < n:
                    x += (b - a).length / n / 2
                    box(frame, M, (x, 1.2, z + .9), (2.3, .9, 1.1), BURG if i % 2 else CREAM)
                    box(frame, M, (x, .9, z + 1.8), (1.7, .08, .6), GOLD if i % 3 == 0 else LIGHT)
    sweep(frame, [(-2.4, HALL1 - .12), (-1.7, HALL1 - .12), (-1.7, HALL1 + .02), (-2.4, HALL1 + .02)], LIGHT)
    BOARD = -34.0
    for j in range(12):                                  # trading floor: facing desks, ceiling lights, aisle down the middle
        y = -SHOULDER - 5 - 3.9 * j
        w = 19.8 - 12.0 * (-SHOULDER - y) / (66 - SHOULDER)
        box(frame, I, (0, y, HALL1 - .06), (w * .8, .9, .14), LIGHT)
        for s in (-1, 1):
            for x in (2.7, 5.6, 8.5):
                if x < w - 6.3 and abs(y - BOARD) > 6.2:
                    box(frame, I, (s * x, y, HALL0 + .55), (1.5, 2.3, 1.1), CREAM if x != 5.6 else BURG)
                    box(frame, I, (s * x, y, HALL0 + 1.4), (.10, 1.7, .6), LIGHT)
    box(frame, I, (0, -SHOULDER - .1, (HALL0 + HALL1) / 2), (2 * PROW[3].x - 1, .3, 10.8), BURG)     # aft wall of the hall
    for i in range(-3, 4):
        for z in (28.2, 31.9, 35.5):
            box(frame, I, (i * 4.2, -SHOULDER - .3, z), (3.1, .2, 1.9), LIGHT if (i + round(z)) % 2 else BRASS)
    for r, z, hh in ((4.6, 34.2, 1.4), (3.5, 32.3, 1.4), (2.4, 30.4, 1.4)):          # the board: live prices, hung where everyone can see
        M = T(0, BOARD, 0)
        lathe(frame, [(r - .35, z), (r, z), (r, z + hh), (r - .35, z + hh)], [BRASS, GOLD, BRASS, SHADE], 8, M, closed=True)
        for zz in (z - .1, z + hh):
            lathe(frame, [(r - .45, zz), (r + .12, zz), (r + .12, zz + .14), (r - .45, zz + .14)], BRASS, 8, M, closed=True)
        for k in range(0, 8, 2):
            beam(frame, M @ corner_rot(k), (0, r - .1, z + hh), (0, 1.6, HALL1), .10, BRASS)
    lathe(frame, [(5.6, HALL0), (5.6, HALL0 + .5), (3.6, HALL0 + .5), (3.6, HALL0 + 1.0)], [BRASS, CREAM, BRASS], 8, T(0, BOARD, 0))
    finish(frame, "TradingHallFrame", root)

    # armored brow: three nested shutter leaves per face drop out of it to cover the glass
    bm = bmesh.new()
    B0 = HALL1 - .7
    sweep(bm, [(1.22, B0), (1.62, B0 + .2), (1.62, B0 + 3.0), (1.1, B0 + 4.2), (-.6, B0 + 5.0), (-.6, B0 + 4.5), (.9, B0 + 3.9), (1.22, B0 + 3.3)],
          [BRASS, BURG, CREAM, CREAM, STEEL, SHADE, SHADE, SHADE])
    for a, b in zip(PROW, PROW[1:]):                     # brass ribs brace the brow
        L = (b - a).length
        n = round(L / 7)
        for i in range(1, n):
            box(bm, edge_frame(a, b, a), (L * i / n, 1.64, B0 + 1.6), (.4, .16, 2.7), BRASS)
    finish(bm, "ShutterBrow", root)
    leaves = []
    for f in range(3):
        for j in range(3):
            line = offset(PROW, .32 + .29 * j, wrap=False)
            p, q = line[f], line[f + 1]
            M = edge_frame(p, q, (p + q) / 2)
            ends = (.08 if f != 0 else .75, .08 if f != 2 else .75)                   # clear of the hull at the shoulders
            a, b = p + (q - p).normalized() * ends[0], q - (q - p).normalized() * ends[1]
            M = edge_frame(a, b, (a + b) / 2)
            L = (b - a).length
            z0, z1 = B0 + .25, B0 + (3.75, 3.75, 3.2)[j]
            bm = bmesh.new()
            prism(bm, M, [(-L / 2, z0), (L / 2, z0), (L / 2, z1), (-L / 2, z1)], -.08, .07, BURG)
            box(bm, M, (0, .08, z0 + .12), (L, .06, .22), BRASS)
            for i in range(1, round(L / 7)):
                box(bm, M, (-L / 2 + L * i / round(L / 7), .08, (z0 + z1) / 2), (.10, .05, z1 - z0 - .5), SHADE)
            leaves.append((finish(bm, f"HallShutter_{('Stbd', 'Bow', 'Port')[f]}_{j + 1}", root, (p + q) / 2 + Vector((0, 0, z0))), (-9.4, -6.2, -3.0)[j]))

    # ---------------------------------------------------------------- launch bay: frame, interior, split armored shutter
    bm = bmesh.new()
    F = face_rot(0)
    zm, HH = (FLOOR + CEIL) / 2, (CEIL - FLOOR) / 2
    REST_Y = BOW - BD + .3 + 2.2 + 5.1                   # craft origin when parked nose-in, measured from the core axis
    BB = BOW - BD                                        # back wall, measured outward from the core axis like y below
    for s in (-1, 1):
        box(bm, F, (s * (hw + .42), BOW + .30, zm), (.40, .50, 4 * HH + .8), STEEL)               # vertical door rails
        box(bm, F, (s * (hw + .42), BOW + .60, zm), (.12, .10, 4 * HH + .6), BRASS)
        box(bm, F, (s * (hw + 1.1), BOW + .22, zm), (.3, .3, 2.6), GREEN if s > 0 else RED)       # threshold lights
        box(bm, F, (0, BOW + .10, (CEIL + .16) if s > 0 else (FLOOR - .16)), (BW + .4, .24, .3), BRASS)
        # emitter frame that holds the force field
        box(bm, F, (s * (hw - .07), BOW - .35, zm), (.14, .7, 2 * HH), BRASS)
        box(bm, F, (s * (hw - .15), BOW - .35, zm), (.05, .16, 2 * HH - .3), GOLD)
        box(bm, F, (0, BOW - .35, zm + s * (HH - .04)), (BW - .3, .7, .08), BRASS)
        box(bm, F, (0, BOW - .35, zm + s * (HH - .09)), (BW - .4, .16, .04), GOLD)
        for j in range(4):                               # wall frames and light strips in the wide part
            y = BB + .3 + j * 3.6
            box(bm, F, (s * (WIDE - .1), y, zm), (.2, .4, 2 * HH), STEEL)
            if j < 3:
                box(bm, F, (s * (WIDE - .05), y + 1.8, CEIL - 1.1), (.1, 2.6, .26), LIGHT)
        for j in range(13):                              # guide lights and painted edge down both sides of the landing lane
            box(bm, F, (s * 5.2, BOW - 1.2 - j * 1.1, FLOOR + .03), (.22, .45, .07), GOLD)
        box(bm, F, (s * 4.8, BOW - 7.4, FLOOR + .02), (.14, 13.2, .05), BRASS)
        box(bm, F, (s * 7.2, BB + 5.6, FLOOR + .02), (.10, 10.4, .05), CREAM)
    box(bm, F, (0, BOW - 7.4, FLOOR + .02), (.16, 13.2, .05), CREAM)                 # centreline to fly down
    for j in range(4):                                   # ceiling frames and light panels
        y = BB + 1.4 + j * 3.6
        box(bm, F, (0, y, CEIL - .05), (2 * WIDE if j < 3 else BW, .4, .1), STEEL)
        if j < 3:
            for x in (-6.2, 6.2):
                box(bm, F, (x, y + 1.8, CEIL - .05), (.6, 2.6, .1), LIGHT)
    for x, y in ((-.95, REST_Y - 2.0), (.95, REST_Y - 2.0), (-2.5, REST_Y + 2.9), (2.5, REST_Y + 2.9)):      # landing pads
        lathe(bm, [(.75, FLOOR - .02), (.75, FLOOR + .04)], BRASS, 8, F @ T(x, y, 0))
        lathe(bm, [(.6, FLOOR - .02), (.6, FLOOR + .06)], SHADE, 8, F @ T(x, y, 0))
    # control room: a bay window over the back wall, desk and screens behind the glass
    box(bm, F, (0, BB + .45, FLOOR + 3.9), (7.6, .9, .3), BURG)
    box(bm, F, (0, BB + .45, FLOOR + 6.4), (7.6, .9, .5), BURG)
    for x in (-3.7, -1.25, 1.25, 3.7):
        box(bm, F, (x, BB + .45, FLOOR + 5.1), (.2, .9, 2.2), BRASS)
    box(bm, F, (0, BB + .05, FLOOR + 5.1), (7.2, .06, 2.1), CREAM)
    box(bm, F, (0, BB + .35, FLOOR + 4.3), (6.8, .5, .5), SHADE)
    for x in (-2.5, 0, 2.5):
        box(bm, F, (x, BB + .3, FLOOR + 4.8), (1.5, .06, .5), GOLD)
    box(bm, F, (0, BB + .45, FLOOR + 6.1), (6.8, .3, .06), LIGHT)
    for s in (-1, 1):                                    # crew doors either side, with a lit surround
        box(bm, F, (s * 5.6, BB + .08, FLOOR + 1.3), (2.0, .16, 2.6), STEEL)
        for q in (-1, 1):
            box(bm, F, (s * 5.6 + q * .42, BB + .14, FLOOR + 1.12), (.8, .16, 2.2), BURG)
        box(bm, F, (s * 5.6, BB + .16, FLOOR + 2.45), (1.2, .1, .12), LIGHT)
        handrail(bm, F, s * 6.95, BB, FLOOR + .6, FLOOR + 1.7)
    # service gantry: rails along both walls, a bridge parked over the back of the lane, hoist and hook
    for s in (-1, 1):
        box(bm, F, (s * (WIDE - .45), BB + 5.6, CEIL - 1.75), (.3, 10.6, .3), STEEL)
        for j in range(4):
            box(bm, F, (s * (WIDE - .3), BB + .3 + j * 3.6, CEIL - 1.95), (.5, .3, .3), BRASS)
        box(bm, F, (s * (WIDE - .5), BB + .65, CEIL - 1.45), (.6, 1.4, .36), BRASS)
    for y in (.35, .95):
        box(bm, F, (0, BB + y, CEIL - 1.1), (2 * WIDE - .5, .24, .5), BURG)
    box(bm, F, (7.6, BB + .65, CEIL - 1.05), (1.0, 1.1, .7), STEEL)
    beam(bm, F, (7.6, BB + 1.0, CEIL - 1.3), (7.6, BB + 1.0, CEIL - 3.4), .06, STEEL)
    box(bm, F, (7.6, BB + 1.0, CEIL - 3.5), (.4, .3, .3), BRASS)
    # port side, workshop: bench, tool wall, spare drive unit on a stand, tool trolley
    x = -8.9
    box(bm, F, (x - .5, BB + 4.2, FLOOR + .92), (.9, 3.4, .1), BRASS)
    for q in (-1.5, 1.5):
        box(bm, F, (x - .5, BB + 4.2 + q, FLOOR + .45), (.8, .3, .9), CREAM)
    box(bm, F, (-WIDE + .1, BB + 4.2, FLOOR + 2.1), (.12, 3.4, 1.5), SHADE)
    for j in range(8):
        box(bm, F, (-WIDE + .2, BB + 2.8 + j * .4, FLOOR + 2.1 + .3 * (j % 2)), (.08, .1, .5 + .15 * (j % 3)), BRASS if j % 2 else STEEL)
    box(bm, F, (x - .4, BB + 3.4, FLOOR + 1.2), (.3, .6, .4), GOLD)
    box(bm, F, (x, BB + 8.0, FLOOR + .35), (1.4, 2.6, .3), STEEL)
    loft_y(bm, [(-1.6, chamfered(.4, .4, .08)), (-1.2, chamfered(.66, .66, .14)), (.8, chamfered(.66, .66, .14)), (1.1, chamfered(.5, .5, .1)), (1.7, chamfered(.68, .68, .1))],
           [CREAM, BURG, BRASS, STEEL], F @ T(x, BB + 8.0, FLOOR + 1.2))
    box(bm, F, (-7.9, BB + 5.6, FLOOR + .5), (.6, .9, .8), BURG)
    # starboard side, cargo: strapped crates on pallets, a strongbox cage, propellant hose reel
    for y, n in ((2.6, 3), (4.9, 2), (7.2, 3)):
        box(bm, F, (8.9, BB + y, FLOOR + .1), (2.0, 2.0, .2), STEEL)
        for q in range(n):
            s0 = 1.75 - .25 * q
            z = FLOOR + .2 + sum(1.2 - .15 * w for w in range(q))
            box(bm, F, (8.9, BB + y, z + (1.2 - .15 * q) / 2), (s0, s0, 1.18 - .15 * q), (BURG, CREAM, SHADE)[(q + n) % 3])
            box(bm, F, (8.9, BB + y, z + (1.2 - .15 * q) / 2), (s0 + .06, .16, 1.2 - .15 * q), BRASS)
    lathe(bm, [(.75, -.3), (.75, -.2), (.45, -.2), (.45, .2), (.75, .2), (.75, .3)], [BRASS, BRASS, SHADE, BRASS, BRASS], 12, F @ T(9.8, BB + 9.6, FLOOR + 2.0) @ R(90, "Y"))
    box(bm, F, (9.9, BB + 9.6, FLOOR + 1.0), (.4, .5, 2.0), STEEL)
    finish(bm, "LaunchBay", root)
    bm = bmesh.new()
    for x in (-2.48, 0, 2.48):
        pane(bm, [F @ Vector((x + q * 1.15, BB + .84, FLOOR + 5.1 + w * 1.05)) for q, w in ((-1, -1), (1, -1), (1, 1), (-1, 1))], (0, -5, FLOOR + 5))
    finish(bm, "BayControlGlass", root, normals=False)
    FIELD_MAT = field_material()
    field = field_pane("BayField_01", root, FIELD_MAT, BW - .3, 2 * HH - .1, (0, -BOW + .35, zm))
    doors = []
    for s, label in ((1, "Upper"), (-1, "Lower")):
        bm = bmesh.new()
        z0, z1 = sorted((zm + s * .02, zm + s * (HH + .06)))
        box(bm, F, (0, BOW + .36, (z0 + z1) / 2), (BW + .36, .20, z1 - z0), STEEL)
        for i in range(5):
            w = (BW + .3) / 5
            plate(bm, F, -2.5 * w + i * w + .06, -2.5 * w + (i + 1) * w - .06, z0 + .1, z1 - .1, BOW + .46, .10, CREAM if i == 2 else BURG)
        box(bm, F, (0, BOW + .50, zm + s * .16), (BW + .2, .2, .2), BRASS)
        ob = finish(bm, f"BayDoor_{label}", root, F @ Vector((0, BOW + .36, (z0 + z1) / 2)))
        hull(f"Collision_BayDoor_{label}", ob, corners(-hw - .18, hw + .18, -.22, .12, (z0 - z1) / 2, (z1 - z0) / 2))
        doors.append((ob, s))

    # ---------------------------------------------------------------- faster-than-light drive: eight coil columns in an octagonal cage
    CA = 27.1
    CR = CA * SEC
    Z0, Z1, YOKE = -15.0, 10.0, 2.6
    bm = bmesh.new()
    for z0, z1 in ((Z0 - YOKE, Z0), (Z1, Z1 + YOKE)):    # yokes: the ring the piers and guns stand on
        zc = (z0 + z1) / 2
        lathe(bm, [(CA - 1.3, z0), (CA + .9, z0), (CA + 1.6, z0 + .8), (CA + 1.6, z1 - .8), (CA + .9, z1), (CA - 1.3, z1)],
              [STEEL, BRASS, BURG, BRASS, STEEL, STEEL], closed=True)
        for k in range(8):
            C, F = corner_rot(k), face_rot(k)
            if (k, z0 > 0) not in ((0, True), (4, False)):
                for u in (-4.3, 0, 4.3):
                    plate(bm, F, u - 2.0, u + 2.0, z0 + .85, z1 - .85, CA + 1.6, .14, CREAM if u == 0 else BURG)
            lathe(bm, [(3.0, z0 - .5), (3.3, z0 - .1), (3.3, z1 + .1), (3.0, z1 + .5)], [BRASS, CREAM, BRASS], 8, C @ T(0, CR, 0))
            top = z0 > 0
            shield_node(bm, C @ T(0, CR, z1 + .5 if top else z0 - .5) @ (I if top else R(180, "X")), 1.15)
            a_in = 21.5 if top else 19.4                 # heavy radial mounts to the core
            for s in (-1, 1):
                beam(bm, C, (s * .9, a_in, zc), (s * .9, CR - 3, zc), 1.0, STEEL)
            box(bm, C, (0, (a_in + CR - 3) / 2, zc), (.7, CR - 3 - a_in, 1.7), BRASS)
    PACK, GAP = 3.2, (Z1 - Z0 - 6 * 3.2) / 7             # six coil packs, seven glowing gaps
    for k in range(8):
        C = corner_rot(k)
        M = C @ T(0, CR, 0)
        lathe(bm, [(1.5, Z0 - .2), (1.5, Z1 + .2)], STEEL, 12, M)
        for j in range(6):
            z = Z0 + GAP + j * (PACK + GAP)
            lathe(bm, [(1.4, z), (2.4, z), (2.8, z + .3), (2.8, z + .9), (2.4, z + 1.1), (2.4, z + 2.1), (2.8, z + 2.3), (2.8, z + 2.9), (2.4, z + 3.2), (1.4, z + 3.2)],
                  [CREAM, BRASS, BRASS, SHADE, BURG, SHADE, BRASS, BRASS, CREAM], 8, M)
        box(bm, M, (0, 2.85, (Z0 + Z1) / 2), (1.7, .5, Z1 - Z0), BURG)               # armored spine outboard, power feeds inboard
        box(bm, M, (0, 3.12, (Z0 + Z1) / 2), (.34, .10, Z1 - Z0 - 2), BRASS)
        box(bm, M, (0, -2.8, (Z0 + Z1) / 2), (.9, .4, Z1 - Z0 - .4), STEEL)
        for z in (-10.5, -2.4, 5.6):
            beam(bm, C, (0, 21.2, z), (0, CR - 2.8, z), .55, BRASS)
        hull(f"Collision_Coil_{k + 1}", root, corners(-3.3, 3.3, CR - 3.3, CR + 3.3, Z0 - 4.4, Z1 + 4.4, C))
    finish(bm, "FTLCage", root)
    bm = bmesh.new()
    for j in range(7):
        z = j * (PACK + GAP) - (Z1 - Z0) / 2
        lathe(bm, [(2.1, z), (2.36, z + .18), (2.36, z + GAP - .18), (2.1, z + GAP)], GOLD, 8)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if len(f.verts) == 8], context="FACES")      # the ends are always inside the coil packs
    coil = finish(bm, "FTL_Glow_1", root)
    coil.data.name = "FTL_Glow"
    coils = []
    for k in range(8):
        ob = coil if k == 0 else place(f"FTL_Glow_{k + 1}", coil.data, root, (0, 0, 0))
        ob.location = corner_rot(k) @ Vector((0, CR, (Z0 + Z1) / 2))
        ob.scale = (.55, .55, 1)                         # at rest the field rings sit inside the column shaft
        empty(f"FTL_{k + 1:02d}", root, 6, ob.location, forward=(0, 1, 0))
        coils.append(ob)

    # ---------------------------------------------------------------- sublight drive: eight square engines round a service core
    bm = bmesh.new()
    NECK = [(20.0, 7.8, 9.4, 2.5), (24, 7.6, 9.2, 2.5), (29, 7.4, 9.0, 2.4), (34, 7.9, 9.4, 2.6), (38, 9.2, 10.4, 2.8), (41.5, 11.2, 11.8, 3.1), (44.5, 12.7, 12.8, 3.4),
            (47, 13.2, 13.2, 3.5), (51.4, 13.2, 13.2, 3.5), (53, 12.2, 12.2, 3.2)]
    grid = loft_y(bm, [(y, chamfered(w, h, c)) for y, w, h, c in NECK], [SHADE, SHADE, SHADE, BURG, BURG, BURG, BURG, STEEL, BRASS])
    sect = [chamfered(w, h, c) for _, w, h, c in NECK]
    for i in range(8):                                   # sheer lines run on aft along the drive section
        for (y0, *_), (y1, *_), p, q in zip(NECK, NECK[1:-1], sect, sect[1:]):
            beam(bm, I, (p[i][0], y0, p[i][1]), (q[i][0], y1, q[i][1]), .4, BRASS)
    for y in (22.0, 24.5, 27.0, 29.5, 32.0):             # flush radiator fins along the neck
        w, h, c = curve([r for r in NECK], y)
        prism(bm, I, chamfered(w + .16, h + .16, c), y - .14, y + .14, BRASS)
    for j in range(4):                                   # armor round the engine block
        S = R(90 * j, "Y")
        for i in (-1, 0, 1):
            box(bm, S, (i * 6.2, 49.2, 13.22), (5.9, 4.0, .24), CREAM if i == 0 else BURG)
    skin(bm, [[Vector((x * w, y, z)) for x, y in ((-1, y0), (1, y0), (1, y1), (-1, y1))] for z, w, y0, y1 in
              ((8.0, 2.4, 31.5, 40), (13, 2.3, 30.6, 37.5), (17, 3.2, 28.5, 35), (21.5, 5.2, 24, 33))], BURG)        # stern post up to the hull
    for s in (-1, 1):
        beam(bm, I, (s * 2.4, 40, 9), (s * 2.3, 37.5, 13), .35, BRASS)
        beam(bm, I, (s * 2.3, 37.5, 13), (s * 3.2, 35, 17), .35, BRASS)
    prism(bm, I, chamfered(3.5, 3.5, 1.0), 53.0, 55.2, CREAM)                        # service core and aft docking port
    prism(bm, I, disc(1.7, 20), 55.2, 56.0, STEEL)
    collar(bm, T(0, 56.5, 0))
    for s in (-1, 1):
        handrail(bm, I, s * 2.4, 55.2, -.5, .5)
    box(bm, I, (0, 55.3, 2.9), (.5, .3, .3), LIGHT)
    finish(bm, "EngineBlock", root)
    bm = bmesh.new()                                     # one engine, thrust axis along y, origin at its mount
    loft_y(bm, [(0, chamfered(3.0, 3.0, .5)), (.8, chamfered(3.7, 3.7, .6)), (2.4, chamfered(3.7, 3.7, .6)), (3.0, chamfered(3.0, 3.0, .5))],
           [STEEL, BURG, BRASS], cap=SHADE)
    loft_y(bm, [(2.9, chamfered(2.75, 2.75, .4)), (4.6, chamfered(3.0, 3.0, .4)), (6.2, chamfered(3.5, 3.5, .45)), (7.2, chamfered(3.95, 3.95, .5)),
                (7.2, chamfered(3.7, 3.7, .45)), (5.4, chamfered(2.9, 2.9, .4)), (3.6, chamfered(2.45, 2.45, .3))],
           [CREAM, CREAM, BURG, BRASS, SHADE, SHADE], cap=SHADE)
    for j in range(4):
        S = R(90 * j, "Y")
        box(bm, S, (0, 1.6, 3.72), (4.6, 1.1, .2), CREAM)
        for x in (-2.1, 2.1):                            # nozzle actuators
            beam(bm, S, (x, 2.2, 3.6), (x, 6.0, 3.6), .3, STEEL)
    for u in (-1.5, 0, 1.5):                             # emitter grid
        box(bm, I, (u, 4.95, 0), (.18, .3, 5.4), STEEL)
        box(bm, I, (0, 4.95, u), (5.4, .3, .18), STEEL)
    eng = finish(bm, "MainEngine_1", root)
    eng.data.name = "MainEngine"
    bm = bmesh.new()
    box(bm, I, (0, .35, 0), (4.8, .5, 4.8), GOLD)
    glow = finish(bm, "DriveGlow_1", root)
    glow.data.name = "DriveGlow"
    glows = []
    for n, (ix, iz) in enumerate((x, z) for z in (1, 0, -1) for x in (-1, 0, 1) if x or z):
        p = Vector((ix * 8.3, 53.0, iz * 8.3))
        e = eng if n == 0 else place(f"MainEngine_{n + 1}", eng.data, root, p)
        g = glow if n == 0 else place(f"DriveGlow_{n + 1}", glow.data, root, p)
        e.location, g.location = p, p + Vector((0, 3.9, 0))
        g.scale = (.10, .3, .10)
        glows.append(g)
        MAINS.append((p + Vector((0, 7.2, 0)), Vector((0, 1, 0))))
        empty(f"Main_{n + 1:02d}", root, 4, MAINS[-1][0], forward=(0, 1, 0))
        hull(f"Collision_MainEngine_{n + 1}", e, corners(-3.95, 3.95, 0, 7.25, -3.95, 3.95))

    # ---------------------------------------------------------------- docking piers
    BARGES = []
    PIN = 3.55                                           # guide rail distance from the pier centreline
    HEAD = 50.0                                          # mating face of every pier-head docking collar
    thrusters = bmesh.new()
    for n, (side, zc, label) in enumerate(PIERS):
        k = 2 if side > 0 else 6
        wall = curve(FORM, zc)[2]
        lamp_mat = RED if side > 0 else GREEN
        bm = bmesh.new()
        PIER = [(wall - .6, 4.3, 3.4, 1.2), (wall + 1.5, 3.5, 2.8, 1.0), (wall + 4.5, 2.8, 2.25, .8), (wall + 8, 2.5, 2.0, .7), (45.5, 2.5, 2.0, .7),
                (47.2, 2.9, 2.4, .8), (48.3, 2.7, 2.2, .8), (48.9, 1.7, 1.6, .7)]
        side_m = [SHADE, BURG, BURG, BURG, CREAM, BURG, BURG, BURG]
        loft_y(bm, [(y, chamfered(w, h, c)) for y, w, h, c in PIER], [CREAM, BURG, side_m, side_m, side_m, BRASS, STEEL])
        collar(bm, T(0, HEAD, 0))
        prism(bm, I, disc(1.25, 20), 48.6, 49.5, STEEL)
        frames = [wall + 5 + 4.2 * j for j in range(9) if wall + 5 + 4.2 * j < 45]
        for y in frames:
            w, h, c = curve(PIER, y)
            prism(bm, I, chamfered(w + .16, h + .16, c), y - .16, y + .16, BRASS)
        for a, b in zip(frames, frames[1:]):
            if not 32.5 < (a + b) / 2 < 42:              # no ports behind a moored barge
                for s in (-1, 1):
                    for q in (-1.1, 0, 1.1):
                        window(bm, R(-90 * s, "Z") @ T(-s * ((a + b) / 2 + q), 2.52, .2), .5, .9, True)
        for s in (-1, 1):                                # EVA rail along the roof
            box(bm, I, (s * 1.45, (wall + 52) / 2, 2.5), (.08, 38 - wall, .08), BRASS)
            for y in frames[1:]:
                box(bm, I, (s * 1.45, y, 2.35), (.08, .08, .3), BRASS)
            box(bm, I, (s * 2.75, 47.6, .9), (.3, .4, .4), lamp_mat)
            lathe(bm, [(.45, 2.3), (.45, 3.1), (.62, 3.1), (.62, 3.3)], [STEEL, BRASS, BRASS], 12, T(0, 47.4, 0) @ R(90 + 90 * s, "X"))     # clamp trunnions
        foot = (Z1 + YOKE - .1 if zc > 14 else Z0) - zc  # posts stand on the cage yokes
        for s in (-1, 1):
            beam(bm, I, (s * 1.6, CA, foot), (s * 1.6, CA, -1.8), .7, STEEL)
            beam(bm, I, (s * 1.6, CA, foot + .3), (s * 1.6, CA + (-1.9 - foot) * .6, -1.9), .45, STEEL)
        PM = T(0, 0, zc) @ face_rot(k)
        for s in (1, -1) if zc > 14 else (1,):           # barge berths; the lower piers keep one side free for visitors
            y = 37.2
            S = R(-90 * s, "Z")                          # local y now points away from the pier flank
            prism(bm, S @ T(-s * y, 0, 0), chamfered(1.35, 1.35, .4), 2.4, 2.95, STEEL)
            prism(bm, S @ T(-s * y, 0, 0), disc(1.0, 16), 2.9, 3.2, BRASS)
            for dy in (-3.6, 3.6):
                for z in (-1.75, 1.75):
                    box(bm, I, (s * 2.95, y + dy, z), (1.4, .5, .3), STEEL)
                box(bm, I, (s * PIN, y + dy, 0), (.22, .22, 3.8), CREAM)
            BARGES.append((k, zc, s, y, label))
            rcs(thrusters, PM @ Vector((s * 3.2, 45.9, 0)), [PM.to_3x3() @ Vector((s, 0, 0))], 1.3, root, JETS)
        finish(bm, f"DockingPier_{label}", root).data.transform(PM)
        hull(f"Collision_Pier_{label}", root, corners(-3.7, 3.7, wall, HEAD, -2.6, 2.6, PM))
        empty(f"Port_{n + 1:02d}", root, 4, PM @ Vector((0, HEAD, 0)), forward=PM.to_3x3() @ Vector((0, 1, 0)))
    empty("Port_05", root, 4, (0, 56.5, 0), forward=(0, 1, 0))


    # ---------------------------------------------------------------- cargo barges: cab along -y, clamp shoes toward -x
    def barge_mesh(kind):
        bm = bmesh.new()
        box(bm, I, (0, .6, 0), (1.1, 8.6, 1.1), STEEL)                               # spine
        for y in (-2.4, .2, 2.8):
            box(bm, I, (0, y, -.1), (4.5, .3, .5), STEEL)
            box(bm, I, (0, y, .3), (.3, .3, 2.6), STEEL)
        loft_y(bm, [(-6.4, chamfered(.9, .5, .25)), (-6.0, chamfered(1.4, 1.0, .4)), (-5.3, chamfered(1.7, 1.45, .45)), (-3.6, chamfered(1.7, 1.45, .45)),
                    (-3.1, chamfered(1.2, 1.1, .4))], [CREAM, [CREAM, CREAM, SHADE, SHADE, SHADE, SHADE, SHADE, CREAM], CREAM if kind else BURG, STEEL], cap=CREAM)
        for s in (-1, 1):
            window(bm, R(-90 * s, "Z") @ T(s * 4.5, 1.7, .35), .9, .5, True, .1, .03, .08)
            lathe(bm, [(.08, 0), (.17, .26), (.05, .1)], [STEEL, SHADE], 6, T(s * 1.0, -4.2, 1.4))
            box(bm, I, (s * .7, -6.42, -.1), (.25, .1, .16), LIGHT)
        if kind == 0:                                    # boxed freight, clipped to the cross members
            tone = [BURG, CREAM, BURG, STEEL, CREAM, BURG, SHADE, BURG, CREAM, STEEL, BURG, CREAM]
            for j in range(3):
                y = -1.1 + j * 2.6
                for i, (x, z) in enumerate(((-1.45, .95), (1.45, .95), (-1.45, -1.05), (1.45, -1.05))):
                    m = tone[j * 4 + i]
                    box(bm, I, (x, y, z), (1.65, 2.25, 1.6), m)
                    box(bm, I, (x, y, z), (1.72, .2, 1.67), BRASS if m == BURG else STEEL)
        else:                                            # pressurised bulk tanks
            for x, z in ((-1.3, .95), (1.3, .95), (-1.3, -1.0), (1.3, -1.0)):
                M = T(x, 1.4, z) @ R(90, "X")
                lathe(bm, [(.4, -3.8), (.95, -3.3), (.95, 3.3), (.4, 3.8)], CREAM, 10, M)
                for q in (-2.4, 2.4):
                    lathe(bm, [(.9, q - .12), (1.02, q - .12), (1.02, q + .12), (.9, q + .12)], BRASS, 12, M, closed=True)
        box(bm, I, (0, 4.9, 0), (2.5, 1.0, 2.5), STEEL)                              # drive block
        box(bm, I, (0, 4.9, 1.28), (2.0, .9, .1), SHADE)
        for x in (-.62, .62):
            lathe(bm, [(.42, 0), (.58, .9), (.5, .9), (.36, .3)], [CREAM, BRASS, SHADE], 4, T(x, 5.4, 0) @ R(-90, "X"))
        # soft-dock gear: tunnel to the pier port and two shoes sliding on the guide rails
        prism(bm, R(90, "Z"), disc(.85, 12), .5, 3.30, STEEL)
        prism(bm, R(90, "Z"), disc(1.0, 12), 3.0, 3.42, BRASS)
        for dy in (-3.6, 3.6):
            box(bm, I, (-1.6, dy, -.1), (2.5, .3, .4), STEEL)
            x = -(6.7 - PIN)
            for q in (-.2, .2):
                box(bm, I, (x, dy + q, 0), (.5, .14, .7), STEEL)
            box(bm, I, (x + .24, dy, 0), (.12, .54, .7), BRASS)
        ob = finish(bm, f"CargoBarge_{'Freight' if kind == 0 else 'Bulk'}", root)
        me = ob.data
        bpy.data.objects.remove(ob)
        return me


    meshes = [barge_mesh(0), barge_mesh(1)]
    barges = []
    for i, (k, zc, s, y, label) in enumerate(BARGES):
        p = face_rot(k) @ Vector((s * 6.7, y, zc))
        rz = math.radians(-180 + 45 * k) + (0 if s > 0 else math.pi)
        ob = place(f"CargoBarge_{label}_{'A' if s > 0 else 'B'}", meshes[(i + i // 2) % 2], root, p, rz)
        hull(f"Collision_Barge_{label}_{'A' if s > 0 else 'B'}", ob, corners(-3.4, 2.4, -6.45, 6.3, -2.0, 2.0))
        barges.append(ob)

    # ---------------------------------------------------------------- maneuvering thrusters at bow and stern
    bm = thrusters
    for s in (-1, 1):
        rcs(bm, (s * 4.4, -50, 43.35), [(s, 0, 0), (0, 0, 1)], 1.6, root, JETS)
        rcs(bm, (s * 5.0, -50, 20.4), [(s, 0, 0), (0, 0, -1)], 1.6, root, JETS)
        for u in (-1, 1):
            rcs(bm, (s * 13.9, 49.2, u * 11.0 * .7), [(s, 0, 0)], 1.6, root, JETS)
            rcs(bm, (s * 11.0 * .7, 49.2, u * 13.9), [(0, 0, u)], 1.6, root, JETS)
    finish(bm, "ManeuveringThrusters", root)

    # ---------------------------------------------------------------- defenses: Guarantor beam turrets, Final Notice torpedo tubes, tractor
    bm = gear
    barrels, turrets = [], []
    for up in (1, -1):
        for k in (1, 7, 3, 5):
            M = face_rot(k) @ T(0, CA + .1, Z1 + YOKE if up > 0 else Z0 - YOKE) @ (I if up > 0 else R(180, "Y"))
            lathe(bm, [(2.5, -.1), (2.5, .45), (2.1, .8)], [BRASS, STEEL], 16, M)
            h = bmesh.new()
            lathe(h, [(1.9, .75), (2.15, 1.1), (2.05, 1.9), (1.5, 2.6), (.8, 2.8)], [BRASS, CREAM, BURG, BRASS], 8, I)
            for x in (-.62, .62):
                prism(h, T(x, 0, 1.5), chamfered(.46, .46, .14), 1.7, 2.3, STEEL)
            n = len(turrets) + 1
            ob = finish(h, f"BeamTurret_{n}", root)
            ob.matrix_basis = M
            h = bmesh.new()
            for x in (-.62, .62):                        # emitters stow inside the armored dome
                lathe(h, [(.30, -1.0), (.30, 1.2), (.38, 1.3), (.38, 1.7), (.30, 1.8), (.30, 2.2)], [STEEL, BRASS, BRASS, BRASS, STEEL], 8, T(x, 0, 1.5) @ R(-90, "X"))
                lathe(h, [(.24, 2.1), (.18, 2.32)], GOLD, 8, T(x, 0, 1.5) @ R(-90, "X"))
            b = finish(h, f"BeamEmitters_{n}", ob)
            empty(f"Muzzle_{n:02d}", b, 2, (0, 2.4, 1.5), forward=(0, 1, 0))
            hull(f"Collision_BeamTurret_{n}", ob, octa(2.2, .7, 1.4, 2.8))
            barrels.append(b)
            turrets.append(ob)
    for x0, M in ((-4.4, face_rot(0) @ T(0, CA + 1.5, Z1 + 1.3)), (4.4, face_rot(0) @ T(0, CA + 1.5, Z1 + 1.3)), (0, face_rot(4) @ T(0, CA + 1.5, Z0 - 1.3))):
        loft_y(bm, [(-.3, chamfered(2.7, 1.28, .4)), (1.8, chamfered(2.7, 1.28, .4)), (3.0, chamfered(2.35, 1.1, .35))], [BURG, CREAM], M @ T(x0, 0, 0), cap=STEEL)
        for x in (-1.15, 1.15):
            N = M @ T(x0 + x, 3.0, 0) @ R(-90, "X")
            lathe(bm, [(1.05, -.2), (1.05, .35), (.86, .35), (.84, -.0)], [BRASS, BRASS, SHADE], 16, N)
            lathe(bm, [(.80, 0), (.80, .06)], SHADE, 16, N)
            lathe(bm, [(.16, .05), (.16, .12)], GOLD, 8, N)
            TUBES.append((M @ Vector((x0 + x, 3.4, 0)), M.to_3x3() @ Vector((0, 1, 0))))
            empty(f"Launcher_{len(TUBES):02d}", root, 2, TUBES[-1][0], forward=TUBES[-1][1])
    M = face_rot(0) @ T(0, BOW, 8.0) @ R(-14, "X")      # tractor projector over the bay doors, tilted down the approach
    loft_y(bm, [(-.8, chamfered(2.8, 1.75, .7)), (.7, chamfered(2.8, 1.75, .7)), (1.2, chamfered(2.4, 1.4, .6))], [CREAM, BRASS], M, cap=STEEL)
    for x in (-1.45, 0, 1.45):
        lathe(bm, [(.62, 1.1), (.62, 1.55), (.46, 1.55), (.30, 1.25)], [BRASS, BRASS, SHADE], 8, M @ T(x, 0, 0) @ R(-90, "X"))
        lathe(bm, [(.34, 1.2), (.12, 1.5)], GOLD, 8, M @ T(x, 0, 0) @ R(-90, "X"))
    empty("Tractor_01", root, 3, M @ Vector((0, 1.7, 0)), forward=M.to_3x3() @ Vector((0, 1, 0)))
    for s in (-1, 1):                                    # four more shield nodes: roof and engine block, twenty in all
        shield_node(bm, spot(1 if s > 0 else 7, .5, 43) @ T(0, .1, 0) @ R(-90, "X"), 1.3)
        shield_node(bm, T(0, 47.2, s * 13.1) @ (I if s > 0 else R(180, "X")), 1.3)

    # ---------------------------------------------------------------- roof: sensors, antennas, mast
    Z = 46.9 + 4.6
    for k in range(8):
        F = face_rot(k)
        if k % 2:
            lathe(bm, [(.9, Z - .3), (.9, Z + .3), (.75, Z + .8), (.35, Z + 1.05)], [STEEL, CREAM, CREAM], 12, F @ T(0, 5.7, 0))
        else:
            box(bm, F, (0, 5.9, Z + .2), (2.4, 1.2, .9), CREAM)
            box(bm, F, (0, 6.45, Z + .25), (1.8, .2, .5), SHADE)
    lathe(bm, [(1.6, Z + 1.0), (1.6, Z + 1.4), (.9, Z + 1.5), (.9, Z + 5.4), (1.5, Z + 5.5), (1.5, Z + 5.9), (.5, Z + 6.3), (.4, Z + 8.0), (.08, Z + 8.2), (.06, Z + 10)],
          [BRASS, STEEL, STEEL, BRASS, CREAM, STEEL, STEEL, BRASS, STEEL], 12)
    box(bm, I, (0, 0, Z + 8.1), (.5, .5, .35), LIGHT)
    box(bm, spot(4, .5, 29.2) @ T(0, .4, 0), (0, 0, 0), (.4, .4, .4), LIGHT)
    # spacewalk routes: every low lock opens onto a bridge to the cage's yoke ring, with rails on to the working parts
    for k in (1, 3, 5, 7):
        F = face_rot(k)
        out3 = F.to_3x3()
        sill = spot(k, .5, -13.0)
        n = sill.to_3x3() @ Vector((0, 1, 0))
        n = Vector((n.x, n.y, 0)).normalized()
        B = frame_of(n.cross(Vector((0, 0, 1))), n, Vector((0, 0, 1)), Vector((sill.translation.x, sill.translation.y, 0)))     # square to the lock's doorway
        ring_n = out3 @ Vector((0, 1, 0))
        span = (26.7 - B.translation.dot(ring_n)) / n.dot(ring_n)
        box(bm, B, (0, span / 2, Z0 - .10), (1.6, span, .2), STEEL)
        for x in (-.74, .74):
            box(bm, B, (x, span / 2, Z0 + .03), (.10, span, .08), BRASS)
        hull(f"Collision_ServiceBridge_{k // 2 + 1}", root, corners(-.8, .8, 0, span, Z0 - .2, Z0, B))
        eva_rail(bm, [(B @ Vector((1.0, r, Z0 - .05)), (0, 0, 1)) for r in (2.4, span / 2 + 1.1, span - .2)], root, GRABS, 2, 1.0)
        eva_rail(bm, [(F @ Vector((x, CA + 1.2, Z0 - .1)), (0, 0, 1)) for x in (1.2, 4.2, 7.2)], root, GRABS, 2, 1.0)            # along the ring to the coils
        eva_rail(bm, [(F @ Vector((2.9, CA + 1.65, z)), out3 @ Vector((0, 1, 0))) for z in (Z0 - .4, Z0 - 2.2)], root, GRABS)    # over the edge to the lower turret


    def on_hull(k, u, z):
        M = spot(k, u, z)
        return M.translation, M.to_3x3() @ Vector((0, 1, 0))


    for a, u, s in ((1, .95, 1), (7, .05, -1)):          # forward locks: to the bay doors, and up to the shoulder of the hall
        far = 1 - u
        eva_rail(bm, [on_hull(a, .5 + (far - .5) * q, -13.6) for q in (.44, .7, .97)] + [on_hull(0, .5 + s * q, -13.6) for q in (.44, .30)], root, GRABS)
        eva_rail(bm, [on_hull(a, .5 + (u - .5) * q, -13.6) for q in (.44, .7)] + [on_hull(a, u, z) for z in (-13.2, -9, -4.5, 0, 4.5, 9, 13.2, 16.2, 19, 22, 24)], root, GRABS)
    for a, u, s in ((3, .95, 1), (5, .05, -1)):          # after locks: to the drive section
        eva_rail(bm, [on_hull(a, .5 + (u - .5) * q, -13.6) for q in (.44, .7, 1)] + [on_hull(a, u, -7)]
                 + [((s * curve(NECK, y)[0], y, -6), (s, 0, 0)) for y in (23.2, 28, 33, 38, 42)], root, GRABS)
    LOCKS.append(airlock(bm, upright(spot(4, .5, 35.5)) @ T(0, 0, -1.45), 5, root))    # stern lock over the House gallery: up to the sensors, brow and mast
    eva_rail(bm, [on_hull(4, .5 - 1.9 / 16, z) for z in (35.0, 36.8, 38.6, 40.4, 42.3, 44.1, 45.7)] + [(corner_rot(k) @ Vector((0, 10.2, 46.8)), (0, 0, 1)) for k in (3, 2, 1)]
             + [on_hull(0, .82, z) for z in (46.0, 45, 44.2, 43.3, 42.5)], root, GRABS, 2, .9)
    C = corner_rot(3)
    eva_rail(bm, [(C @ Vector((0, r, z)), C.to_3x3() @ Vector(n)) for r, z, n in ((9.15, 47.5, (0, 1, 0)), (9.15, 49.8, (0, 1, 0)), (9.95, 50.6, (0, 1, 0)),
                                                                                 (7.4, 51.8, (0, 0, 1)), (4, 52, (0, 0, 1)))], root, GRABS)
    finish(bm, "ExternalGear", root)
    bm = bmesh.new()                                     # rotating sensor drum with four flat arrays
    lathe(bm, [(1.1, Z + 1.8), (3.2, Z + 1.8), (3.5, Z + 2.0), (3.5, Z + 2.3), (3.1, Z + 2.4), (3.1, Z + 4.5), (3.5, Z + 4.6), (3.5, Z + 4.9), (3.2, Z + 5.1), (1.1, Z + 5.1)],
          [STEEL, STEEL, BRASS, STEEL, SHADE, STEEL, BRASS, CREAM, CREAM, SHADE], closed=True)
    for k in range(0, 8, 2):
        F = face_rot(k) @ T(0, 0, Z + 3.45)
        prism(bm, F, chamfered(1.45, 1.4, .25), 3.0, 3.8, CREAM)
        prism(bm, F, chamfered(1.25, 1.2, .2), 3.0, 3.88, SHADE)
        for i in range(5):                               # ribbed receiver face
            box(bm, F, (0, 3.93, (i - 2) * .48), (2.3, .16, .2), CREAM)
    drum = finish(bm, "SensorDrum", root, (0, 0, Z + 3.45))

    # ---------------------------------------------------------------- secure vaults on the rotating transfer ring
    bm = bmesh.new()                                     # fixed race and roller cage under the core
    lathe(bm, [(13.4, -19.5), (15.0, -19.5), (15.0, -18.9), (13.4, -18.9)], [STEEL, BRASS, STEEL, STEEL], 32, closed=True)
    for j in range(16):
        lathe(bm, [(.30, 13.5), (.30, 14.9)], CREAM, 6, R(22.5 * j, "Z") @ T(0, 0, -19.82) @ R(-90, "X"))
    finish(bm, "TransferBearing", root)
    # wall apothem, top, bottom, trunk radius, bore for the next trunk, face carrying the transfer hatch at rest
    VAULTS = [(17.8, -20.2, -29.4, 9.9, 8.7, 3), (14.2, -29.7, -38.6, 7.9, 6.7, 1), (10.4, -38.9, -46.6, 5.9, 0, 6)]
    vaults = []
    for i, (a, zt, zb, trunk, bore, door) in enumerate(VAULTS):
        bm = bmesh.new()
        pr, ms = [(bore or 1.0, zt - 1.0 if bore else zb)], []
        for r, z, m in ((bore, zb, SHADE), (a - 2.4, zb, STEEL), (a - .7, zb + .7, CREAM), (a, zb + 1.6, CREAM), (a, zb + 2.0, BRASS), (a - .5, zb + 2.0, STEEL),
                        (a - .5, zt - 1.7, STEEL), (a, zt - 1.7, STEEL), (a, zt - 1.3, BRASS), (a - .6, zt - .5, CREAM), (a - 1.6, zt, CREAM), (trunk, zt, STEEL)):
            if r:
                pr.append((r, z))
                ms.append(m)
        lathe(bm, pr, ms)
        if i == 0:                                       # moving race, and the hub that turns against the core
            lathe(bm, [(13.4, zt - .05), (15.0, zt - .05), (15.0, zt + .06), (13.4, zt + .06)], BRASS, 32, closed=True)
            lathe(bm, [(trunk, zt - .1), (trunk, -19.05)], STEEL, 32)
        else:                                            # telescoping trunk with guide rails, stowed in the tier above
            top = zt + 7.6
            lathe(bm, [(trunk - .35, zt - .2), (trunk - .35, top - .5), (trunk - .1, top - .5), (trunk - .1, top)], [STEEL, BRASS, STEEL], 32)
            for j in range(8):
                M = R(45 * j, "Z")
                box(bm, M, (0, trunk - .33, (zt + top) / 2 - .3), (.55, .4, top - zt - .5), BRASS if j % 2 else STEEL)
                if j % 2 == 0:
                    box(bm, M, (0, trunk - .22, (zt + top) / 2 - .3), (.3, .3, top - zt - .6), GOLD)
            lathe(bm, [(trunk + .1, zt - .1), (trunk + 1.0, zt - .1), (trunk + 1.0, zt + .14), (trunk + .1, zt + .14)], BRASS, 32, closed=True)
        zc, hh = (zt - 1.7 + zb + 2.0) / 2, (zt - zb) - 3.7
        face = a - .5
        for k in range(8):
            F, C = face_rot(k), corner_rot(k)
            w = face * TAN
            box(bm, C, (0, face * SEC - .05, zc), (1.0, .8, hh + .1), STEEL)
            box(bm, C, (0, face * SEC + .36, zc), (.3, .10, hh - .2), BRASS)
            if (k - door) % 8 == 0:                      # round transfer hatch with locking lugs
                r = min(hh * .50, w * .86)
                M = F @ T(0, 0, zc)
                prism(bm, M, chamfered(w - .8, hh / 2 - .05, .6), face - .1, face + .2, CREAM)
                for q, t, m in ((.97, .50, BRASS), (.86, .56, SHADE), (.80, .72, BURG), (.42, .86, BRASS), (.34, .94, SHADE), (.14, 1.05, GOLD)):
                    prism(bm, M, disc(r * q, 24), face, face + t, m)
                for j in range(12):
                    N = M @ R(30 * j + 15, "Y")
                    box(bm, N, (0, face + .62, r * .83), (.45, .34, .55), BRASS)
                    if j % 2:
                        box(bm, N, (0, face + .76, r * .58), (.22, .18, r * .36), CREAM)
            else:                                        # sealed cargo cells, one hatch each
                ww = w - .75
                nx, nz = max(round(2 * ww / 2.6), 1), 2
                cw, ch = 2 * ww / nx, hh / nz
                for x in range(nx):
                    for y in range(nz):
                        x0, z0 = -ww + x * cw, zc - hh / 2 + y * ch
                        m = CREAM if random.random() < .12 else BURG
                        plate(bm, F, x0 + .07, x0 + cw - .07, z0 + .07, z0 + ch - .07, face, .22, m, .1)
                        box(bm, F, (x0 + cw * .78, face + .22, z0 + ch / 2), (.12, .16, ch * .5), BRASS)
                        if random.random() < .3:
                            box(bm, F, (x0 + cw * .3, face + .21, z0 + ch * .76), (cw * .3, .06, .14), GOLD)
        ob = finish(bm, f"VaultTier_{i + 1}", root, (0, 0, zt))
        if not bore:                                     # nadir cargo tractor and docking collar
            bm = bmesh.new()
            lathe(bm, [(4.6, zb + .2), (4.6, zb - .5), (3.2, zb - 1.5), (1.7, zb - 1.7), (1.7, zb - 2.3)], [BRASS, CREAM, BURG, STEEL], 16)
            collar(bm, T(0, 0, zb - 2.8) @ R(-90, "X"))
            for k in range(0, 8, 2):
                N = corner_rot(k) @ T(0, 3.5, zb - .9) @ R(180, "X")
                lathe(bm, [(.55, -.6), (.55, .55), (.4, .55), (.3, .3)], [STEEL, BRASS, SHADE], 8, N)
                lathe(bm, [(.3, .25), (.1, .5)], GOLD, 8, N)
            nd = finish(bm, "NadirPort", root, (0, 0, zt))
            nd.parent, nd.location = ob, (0, 0, 0)
            empty("Tractor_02", ob, 3, (0, 0, zb - 2.9 - zt), forward=(0, 0, -1))
            empty("Port_06", ob, 3, (0, 0, zb - 2.8 - zt), forward=(0, 0, -1))
        hull(f"Collision_VaultTier_{i + 1}", ob, octa(a, 0, a, zb - zt))
        vaults.append(ob)

    # ---------------------------------------------------------------- hull collision, docking data
    def with_rooms(name, below, above, outline, locks):
        """Hull collision between two heights, split around the rooms behind some crew locks: solid under them, solid over
        them, and between those the convex pieces of the outline that the rooms and their doorways leave free."""
        marks = [next(o for o in root.children if o.name == f"Airlock_{n:02d}").matrix_basis for n in locks]
        z0, z1 = marks[0].translation.z - .15, marks[0].translation.z + 2.95
        hull(f"Collision_{name}_Under", root, below + [lift(p, z0) for p in outline(z0)])
        hull(f"Collision_{name}_Over", root, [lift(p, z1) for p in outline(z1)] + above)
        polys = [[(p.x, p.y) for p in outline((z0 + z1) / 2)]]
        for m in marks:                                  # room measures come from build_airlock.py; +y runs into the ship
            for x0, x1, y0, y1 in ((-1.15, 1.15, -4, 1.86), (-2.12, 3.14, 1.86, 10.62)):
                polys = minus(polys, [tuple((m @ Vector(q)).to_2d()) for q in ((x0, y0, 0), (x1, y0, 0), (x1, y1, 0), (x0, y1, 0))])
        for i, poly in enumerate(polys):
            hull(f"Collision_{name}_{i + 1}", root, [(x, y, z) for x, y in poly for z in (z0, z1)])


    with_rooms("LowerHub", [p for z in (-19, -15) for p in plan(z)], plan(FLOOR - .7), plan, (1, 2, 3, 4))
    with_rooms("HallAft", plan(HALL0)[2:8], plan(HALL1)[2:8], lambda z: plan(z)[2:8], (5,))
    for name, zs, pick in (("LowerHub_Above", (CEIL + .6, 13.6), None), ("Flare_1", (13.6, 17.6), None),
                           ("Flare_2", (17.6, 21), None), ("Flare_3", (21, HALL0), None), 
                           ("HallProw", (HALL0, HALL1 + 3), (7, 0, 1, 2)), ("Roof_1", (HALL1, 42.4), None), ("Roof_2", (42.4, 46.9), None)):
        pts = [p for z in zs for i, p in enumerate(plan(z)) if pick is None or i in pick]
        if name == "HallProw":
            pts = [lift(p, z) for z in (HALL0, HALL1 + 3.5) for p in offset(PROW, 1.62, wrap=False)]
        hull(f"Collision_{name}", root, pts)
    hull("Collision_ControlRoom", root, octa(9.2, 46.9, 9.2, 51.8))
    hull("Collision_Mast", root, octa(3.6, 51.8, 3.6, 57.5))
    hull("Collision_EngineNeck", root, corners(-8.2, 8.2, 19.5, 38, -9.8, 9.8))
    hull("Collision_EngineBlock", root, corners(-13.4, 13.4, 38, 53, -13.4, 13.4))
    hull("Collision_SternPost", root, corners(-3.5, 3.5, 28, 38, 9.8, 22))
    for k in range(8):
        for z0, z1, label in ((Z0 - YOKE, Z0, "Lower"), (Z1, Z1 + YOKE, "Upper")):
            hull(f"Collision_Yoke_{label}_{k + 1}", root, corners(-11, 11, CA - 1.4, CA + 1.8, z0, z1, face_rot(k)))
    zz = (FLOOR - .7, CEIL + .6)                         # the bay deck, split around the opening
    mid = plan(-3)
    hull("Collision_BayDeck_Aft", root, [lift(p, z) for z in zz for p in mid[2:] if p.y > yb] + corners(-20, 20, yb, yb + .1, *zz))
    for s, label in ((1, "Port"), (-1, "Stbd")):
        a, b = mid[1], mid[2]
        edge = a.lerp(b, (THROAT - a.y) / (b.y - a.y)).x
        for part, pts2 in (("Throat", [(hw, -BOW), (a.x, -BOW), (edge, THROAT), (hw, THROAT)]), ("Wall", [(WIDE, THROAT + .5), (edge, THROAT), (b.x, yb), (WIDE, yb)])):
            hull(f"Collision_Bay_{label}{part}", root, [(s * x, y, z) for x, y in pts2 for z in zz])
        hull(f"Collision_Bay_{label}Gear", root, corners(*sorted((s * 7.5, s * WIDE)), yb + .2, yb + 9.8, FLOOR, FLOOR + 3.4))
    hull("Collision_Bay_ControlRoom", root, corners(-3.9, 3.9, yb, yb + 1, FLOOR + 3.7, CEIL))
    hull("Collision_Bay_Floor", root, corners(-WIDE, WIDE, THROAT, yb, zz[0], FLOOR) + corners(-hw, hw, -BOW, yb, zz[0], FLOOR))
    hull("Collision_Bay_Ceiling", root, corners(-WIDE, WIDE, THROAT, yb, CEIL, zz[1]) + corners(-hw, hw, -BOW, yb, CEIL, zz[1]))
    hull("Trigger_01", root, corners(-hw + .3, hw - .3, -BOW - 1, yb, FLOOR + .1, CEIL - .1))
    REST = Vector((0, -REST_Y, FLOOR + .06 + 3.0))
    OVER, APPROACH, HOLD = REST + Vector((0, 0, 1.5)), REST + Vector((0, -34, 1.5)), REST + Vector((0, -85, 3.75))
    for name, p in (("Rest", REST), ("Over", OVER), ("Approach", APPROACH), ("Hold", HOLD)):         # nose-in, so forward is +Y; level in to Over, then down to Rest
        empty(f"Dock_01_{name}", root, 3, p, math.pi)

    unwrap(craft.children_recursive)
    unwrap(root.children_recursive)

    # ---------------------------------------------------------------- clips
    scene.frame_start, scene.frame_end = 1, LOCK_END
    move_clip("Hatch_Open", hatch, [(1, None, 0), (45, None, 105)])
    for ob, up in feet:
        move_clip("Gear_Deploy", ob, [(1, (0, 0, 0), None), (50, (0, 0, -up), None)])
    for ob in craft_glows:
        move_clip("Drive_Ignite", ob, [(1, None, None, (.12, .3, .12)), (12, None, None, (.4, .3, .4)), (20, None, None, (.3, .3, .3)), (40, None, None, (1, 1, 1))])
    CRAFT, SHIP = [craft, *craft.children_recursive], [root, *root.children_recursive]
    export("petty_cash.glb", CRAFT)

    for i, ob in enumerate(barges):                      # Idle, 8 s loop: moored barges ride their guide rails
        wave = lambda u: .12 * (math.sin(u + i * 2.4) - math.sin(i * 2.4)) + .07 * math.sin(2 * u)
        move_clip("Idle", ob, [(f, (0, 0, wave(2 * math.pi * (f - 1) / (IDLE_END - 1))), None) for f in range(1, IDLE_END + 1, 10)], "BEZIER")
    move_clip("Idle", drum, [(1, None, 0), (IDLE_END, None, 90)], "LINEAR")          # the drum repeats every quarter turn
    for ob, s in doors:
        move_clip("BayDoor_Open", ob, [(1, (0, 0, 0), None), (60, (0, 0, s * (HH + .05)), None)])
    for ob, drop in leaves:
        move_clip("HallShutters_Close", ob, [(1, (0, 0, 0), None), (70, (0, 0, drop), None)])
    for n, ob in enumerate(LOCKS):
        slide = ob.matrix_basis.to_3x3() @ Vector((1.62, 0, 0))
        move_clip(f"Airlock_{n + 1:02d}_Open", ob, [(1, (0, 0, 0), None), (30, tuple(slide), None)])
    for i, ob in enumerate(barrels):
        move_clip("Weapons_Deploy", ob, [(1, (0, 0, 0), None), (6 + i, (0, 0, 0), None), (36 + i, (0, 2.3, 0), None), (45, (0, 2.3, 0), None)])
    for i, ob in enumerate(glows):
        move_clip("Drive_Ignite", ob, [(1, None, None, (.10, .3, .10)), (10 + i, None, None, (.10, .3, .10)), (28 + i, None, None, (.5, .5, .5)),
                                       (38 + i, None, None, (.38, .4, .38)), (70, None, None, (1, 1, 1)), (80, None, None, (1, 1, 1))])
    for k, ob in enumerate(coils):                       # opposite pairs strike in turn, pulse, then all hold together
        t = 1 + (k % 4) * 18
        low, high, half = (.55, .55, 1), (1.06, 1.06, 1), (.74, .74, 1)
        keys = [(1, None, None, low)] + ([(t, None, None, low)] if t > 1 else [])
        keys += [(t + 12, None, None, high), (t + 30, None, None, half), (100, None, None, half), (125, None, None, high), (150, None, None, high)]
        move_clip("FTL_Charge", ob, keys)
    # VaultUnlock: the tiers turn in three steps until every transfer hatch faces the bow, hold, then stow
    EXT, TURN = [0, 6.0, 6.0], [-135, 315, -270]
    BEATS = [(1, 0, 0), (12, 0, 0), (52, .30, .33), (62, .30, .33), (102, .62, .67), (112, .62, .67), (150, 1, 1), (196, 1, 1),
             (240, .5, .5), (248, .5, .5), (300, 0, 0), (LOCK_END, 0, 0)]
    for i, ob in enumerate(vaults):
        move_clip("VaultUnlock", ob, [(f, (0, 0, -sum(EXT[:i + 1]) * e), round(r * TURN[i] / 45) * 45) for f, e, r in BEATS])
    export("compound_interest.glb", SHIP)
    bpy.context.view_layer.update()
    pts = [ob.matrix_world @ v.co for ob in solids(SHIP) for v in ob.data.vertices]
    print("BUILD OK triangles: ship", count(SHIP), "craft", count(CRAFT), "size", [round(max(p[i] for p in pts) - min(p[i] for p in pts), 1) for i in range(3)],
          "z", round(min(p.z for p in pts), 1), round(max(p.z for p in pts), 1), "y", round(min(p.y for p in pts), 1), round(max(p.y for p in pts), 1))
    for ob in solids(SHIP + CRAFT):
        print("PART", ob.name, count([ob]))

    # ---------------------------------------------------------------- effect models
    MATS.extend((material("Beam sheath", (1.0, .50, .045), 0, .5, 1.5, alpha=.28), material("Tractor field", (1.0, .62, .20), 0, .5, .8, alpha=.14)))
    SHEATH, FIELDM = len(MATS) - 2, len(MATS) - 1


    def effect(name, bm, normals=True):
        ob = finish(bm, name, None, normals=normals)
        unwrap([ob])
        return ob


    along = R(90, "X")                                   # turns a lathe's z axis onto -Y
    bm = bmesh.new()
    lathe(bm, [(.16, 0), (.16, 1)], GOLD, 8, along)
    lathe(bm, [(.42, 0), (.42, 1)], SHEATH, 8, along)
    fx_beam = effect("GuarantorBeam", bm)
    export("effects/beam.glb", [fx_beam])
    bm = bmesh.new()                                     # Final Notice: a polished 4.4 m guided round, nose along -Y
    lathe(bm, [(.30, -2.2), (.42, -2.0), (.42, -1.75), (.62, -1.6), (.70, -1.3), (.70, 1.0), (.62, 1.5), (.40, 1.95), (.12, 2.2)],
          [SHADE, BRASS, STEEL, BRASS, BURG, CREAM, BRASS, GOLD], 16, along)
    for z in (-.9, .3, .95):
        lathe(bm, [(.68, z), (.735, z), (.735, z + .12), (.68, z + .12)], BRASS, 16, along, closed=True)
    lathe(bm, [(.26, -2.26), (.26, -2.1)], GOLD, 12, along)
    for j in range(4):                                   # steering jets and service panels
        S = R(90 * j + 45, "Y")
        box(bm, S, (0, -1.15, .70), (.26, .34, .08), STEEL)
        box(bm, S, (0, 1.05, .70), (.20, .20, .08), STEEL)
        box(bm, S, (0, 0, .70), (.30, .70, .05), CREAM)
    fx_torp = effect("FinalNoticeTorpedo", bm)
    ex = empty("Exhaust", fx_torp, .5, (0, 2.26, 0), forward=(0, 1, 0))
    export("effects/torpedo.glb", [fx_torp, ex])
    bm = bmesh.new()                                     # tractor: square shafts of light with rings, opening out
    for w0, w1 in ((.30, 1.0), (.18, .62)):
        lathe(bm, [(w0, 0), (w1, 1)], FIELDM, 8, along)
    for j in range(6):
        t = (j + .5) / 6
        w = .30 + .70 * t
        lathe(bm, [(w - .03, t - .012), (w + .02, t - .012), (w + .02, t + .012), (w - .03, t + .012)], SHEATH, 8, along, closed=True)
    fx_tractor = effect("TractorField", bm)
    export("effects/tractor_beam.glb", [fx_tractor])
    # the shield: one skin of folded gold silk, drawn a few metres out from the hull itself
    bm = bmesh.new()
    for ob in SHIP:
        if ob.name.startswith("Collision_") and "BayDoor" not in ob.name:
            bmesh.ops.convex_hull(bm, input=[bm.verts.new(ob.matrix_world @ v.co) for v in ob.data.vertices])
    down = 0                                             # and round the whole travel of the vaults, so they can open under fire
    for i, ob in enumerate(vaults):
        down += EXT[i]
        a, zt, zb = VAULTS[i][:3]
        bmesh.ops.convex_hull(bm, input=[bm.verts.new(p) for p in octa(a, zt, a, zb - down)])
    bmesh.ops.convex_hull(bm, input=[bm.verts.new(p) for p in octa(8.5, -44, 8.5, VAULTS[2][2] - down - 5.0)])
    bmesh.ops.convex_hull(bm, input=[bm.verts.new(p) for p in octa(4.5, 50, 4.5, 62.5)])
    skin_ob = finish(bm, "ShieldFlow", None)
    for kind, args in (("REMESH", dict(mode="VOXEL", voxel_size=2.2)), ("DISPLACE", dict(strength=6.4, mid_level=0)), ("REMESH", dict(mode="VOXEL", voxel_size=2.2)),
                       ("SMOOTH", dict(factor=.8, iterations=14)), ("DECIMATE", dict(ratio=.1))):
        mod = skin_ob.modifiers.new(kind, kind)
        for q, v in args.items():
            setattr(mod, q, v)
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    skin_ob.modifiers["DECIMATE"].show_viewport = False
    dg.update()
    full = len(skin_ob.evaluated_get(dg).data.polygons) * 2
    skin_ob.modifiers["DECIMATE"].ratio = 2300 / full
    skin_ob.modifiers["DECIMATE"].show_viewport = True
    dg.update()
    bm = bmesh.new()
    bm.from_mesh(skin_ob.evaluated_get(dg).data)
    bpy.data.objects.remove(skin_ob)
    edge_bm = bmesh.new()                                # soft bright line where the skin turns away in each main view
    edge_uv = edge_bm.loops.layers.uv.new("UVMap")
    for axis, at in ((0, 0), (1, 0), (2, 27)):
        cutter = bm.copy()
        n = Vector((axis == 0, axis == 1, axis == 2))
        for s in (-1, 1):
            geom = cutter.verts[:] + cutter.edges[:] + cutter.faces[:]
            bmesh.ops.bisect_plane(cutter, geom=geom, plane_co=n * (at + s * 2.2), plane_no=n * s, clear_outer=True)
        for f in cutter.faces:
            g = edge_bm.faces.new([edge_bm.verts.new(v.co * 1.003) for v in f.verts])
            for loop, v in zip(g.loops, f.verts):
                o = v.co
                loop[edge_uv].uv = (math.atan2(o[(axis + 1) % 3], o[(axis + 2) % 3]) / (2 * math.pi) + .5, (o[axis] - at) / 4.4 + .5)
        cutter.free()
    v, u = np.meshgrid(np.linspace(-1, 1, 64), np.linspace(0, 1, 64), indexing="ij")
    EDGE_M = energy_material("Shield edge", .42 * np.exp(-(np.abs(v) / .28) ** 1.2) * np.clip((1 - np.abs(v)) * 4, 0, 1), 1.5)
    FLOW_M = energy_material("Shield flow", .010 + .24 * silk(1024, 1024, 3, 23), 1.4)
    uv = bm.loops.layers.uv.new("UVMap")
    for f in bm.faces:                                   # wrap the silk round the ship, sliding outward along the piers
        f.material_index = FLOW_M
        base = None
        for loop in f.loops:
            c = loop.vert.co
            q = math.atan2(c.x, -c.y) / (2 * math.pi)
            base = q if base is None else base
            q += round(base - q)
            loop[uv].uv = (q * 2, (c.z + .55 * math.hypot(c.x, c.y)) / 95)
    for f in edge_bm.faces:
        f.material_index = EDGE_M
    fx_shield, fx_edge = finish(bm, "ShieldFlow", None), finish(edge_bm, "ShieldEdge", None)
    export("effects/shield.glb", [fx_shield, fx_edge])
    FX = [fx_beam, fx_torp, fx_tractor, fx_shield, fx_edge]
    print("BUILD effects", [(o.name, count([o])) for o in FX])


    def craft_at(p, **clips):
        craft.location, craft.rotation_euler = p, (0, 0, math.pi)
        pose(CRAFT, **clips)


    if CHECK:
        shell = tree(fx_shield)
        for label, state in (("stowed", {}), ("weapons out", dict(Weapons_Deploy=45)), *((f"vaults at frame {f}", dict(VaultUnlock=f)) for f in range(12, 300, 15))):
            pose(SHIP, **state)
            out_, near = [], []
            for ob in solids(SHIP):
                for v in ob.data.vertices:
                    p = ob.matrix_world @ v.co
                    co, no, _, d = shell.find_nearest(p)
                    (out_ if (p - co).dot(no) > 0 else near).append((d, ob.name))
            print("CHECK shield", label, "outside:", sorted({n for _, n in out_}) or "nothing", "closest", min(near))
        gaps = sorted(shell.find_nearest(o.matrix_world @ v.co)[3] for o in SHIP if o.name in ("ArmorPlating", "ShutterBrow", "EngineBlock") for v in o.data.vertices)
        print("CHECK shield gap over main hull: 10%/50%/90%", [round(gaps[int(len(gaps) * q)], 1) for q in (.1, .5, .9)])
        pose(SHIP)
        for name, jets, mains in (("ship", JETS, MAINS), ("craft", craft_jets, craft_mains)):
            res, both = authority(jets), authority(jets + mains)
            print("CHECK authority", name, len(jets), "RCS alone lacks:", [k for k, v in res.items() if not v] or "nothing", "| with mains lacks:",
                  [k for k, v in both.items() if not v] or "nothing")
        solid, mine = [o for o in solids(SHIP) if o is not field], solids(CRAFT)
        pose(SHIP, BayDoor_Open=60, Weapons_Deploy=45)
        trees = {o.name: tree(o) for o in solid}
        boxes = {o.name: tree(o) for o in SHIP if o.name.startswith("Collision_")}
        ray = lambda p, d, L: [(n, round(h[3], 1)) for n, t in trees.items() if (h := t.ray_cast(p + d * .3, d, L))[0]]
        for what, lines in (("plume", JETS + MAINS), ("tube", TUBES)):
            for p, d in lines:
                if hit := ray(p, d, 200):
                    print("CHECK", what, [round(v, 1) for v in p], hit)
        for e in SHIP:
            if e.type == "EMPTY" and e.name.startswith(("Muzzle_", "Tractor_", "Port_", "Escape_", "Airlock_")):
                M = e.matrix_world
                if hit := ray(M.translation, -(M.to_3x3() @ Vector((0, 1, 0))), 200):
                    print("CHECK line", e.name, hit)
        for n, t in enumerate(turrets):                  # how far each turret can swing before its own hull is in the way
            free = [yaw for yaw in range(-180, 180, 10) if not ray((t.matrix_world @ R(yaw, "Z")) @ Vector((0, 4.7, 1.5)), (t.matrix_world @ R(yaw, "Z")).to_3x3() @ Vector((0, 1, 0)), 200)]
            print("CHECK arc turret", n + 1, len(free) * 10, "degrees clear")
        print("CHECK lines done")
        room = [t for n, t in trees.items()]
        for u in (0, .3, .7, 1, 1.05, 1.1, 1.2, 1.3, 1.4, 1.5, 1.6, 1.8, 2):
            craft_at(REST.lerp(OVER, u) if u <= 1 else OVER.lerp(APPROACH, u - 1), Gear_Deploy=50)
            body = [m for m in mine if "Foot" not in m.name]
            legs = [m for m in mine if "Foot" in m.name]
            reach = {}
            for m in mine:                               # free distance from the craft's own skin in each direction
                for v in m.data.vertices:
                    p = m.matrix_world @ v.co
                    for way, d in (("port", (1, 0, 0)), ("starboard", (-1, 0, 0)), ("above", (0, 0, 1)), ("below", (0, 0, -1)), ("ahead", (0, 1, 0))):
                        for t in room:
                            h = t.ray_cast(p, Vector(d), reach.get(way, 60))
                            if h[0]:
                                reach[way] = h[3]
            print("CHECK free space", u, {k: round(v, 2) for k, v in reach.items()})
            print("CHECK approach", u, clearance(body, trees), "legs", clearance(legs, trees)[::2],
                  "collision", [n for n, t in boxes.items() if any(tree(m).overlap(t) for m in mine)])
        craft_at(HOLD)
        print("CHECK hold", clearance(mine, trees))
        for clip, movers, frames in (("VaultUnlock", vaults, range(1, LOCK_END, 10)), ("Idle", barges + [drum], range(1, IDLE_END, 20)),
                                     ("BayDoor_Open", [d for d, _ in doors], range(1, 61, 10)), ("HallShutters_Close", [o for o, _ in leaves], range(1, 71, 10)),
                                     ("Weapons_Deploy", barrels, (1, 45)), *((f"Airlock_{n + 1:02d}_Open", [o], (1, 15, 30)) for n, o in enumerate(LOCKS))):
            hits = {}
            for f in frames:
                pose(SHIP, **{clip: f})
                trees = {o.name: tree(o) for o in solid}
                for m in movers:
                    for n, t in trees.items():
                        if n != m.name and trees[m.name].overlap(t):
                            hits.setdefault(tuple(sorted((m.name, n))), set()).add(f)
            print("CHECK", clip, "movers:", hits or "none")
        pose(SHIP)
        area = lambda q: abs(sum(q[i].x * q[(i + 1) % len(q)].y - q[(i + 1) % len(q)].x * q[i].y for i in range(len(q)))) / 2
        print("CHECK volume m3: hull", round(sum(area(plan(z + .5)) for z in range(-19, 47))), "hall", round(area(PROW) * (HALL1 - HALL0)),
              "bay", round(2 * WIDE * BD * (CEIL - FLOOR)), "windows", len(wins_count), "grabs", len(GRABS), "pods", pods)

    # ---------------------------------------------------------------- presentation scene, not exported
    studio()
    for x in (-3.6, 3.6):                                # the bay's ceiling strips
        lamp("AREA", (x, -15, CEIL - .25), 900, size=.8, size_y=10)
    for y in (-54, -44, -34, -22):                       # light spilling from the hall
        lamp("POINT", (0, y, 32), 9000 if y > -50 else 4000, size=2)
    UNDERWAY = dict(Drive_Ignite=80, FTL_Charge=150)
    craft_at(REST, Gear_Deploy=50)
    pose(SHIP, **UNDERWAY)
    for o in FX:
        o.hide_render = True
        o.hide_set(True)
    HERO = ((175, -225, 100), (0, -4, 4))
    aim(*HERO)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "compound_interest.blend"))
    if not CHECK:
        for name, loc, target, lens, spin, clips in (
                ("1_hero", *HERO, 49, None, UNDERWAY), ("2_top", (0, -1, 300), (0, 0, 0), 50, 90, UNDERWAY),
                ("3_side", (355, -1, 3), (0, -1, 3), 50, None, UNDERWAY),
                ("4_rear", (175, 245, 80), (0, 0, 2), 50, None, UNDERWAY),
                ("5_below", (175, -235, -110), (0, -4, 0), 44, None, dict(VaultUnlock=170, FTL_Charge=100)),
                ("6_craft", (10.5, -315.5, 5.6), (0, -299.7, -.3), 50, None, {}),
                ("7_launch", (30, -74, 8), (0, -34, -1.5), 40, None, dict(BayDoor_Open=60, FTL_Charge=60)),
                ("22_bay", (5.5, -36, -2.2), (-.6, -12, -4.4), 30, None, dict(BayDoor_Open=60)),
                ("draft_lock", (31, -31, -8.5), (16, -17.5, -13), 32, None, dict(Airlock_01_Open=30)),
                ("draft_sternlock", (14, 62, 44), (0, 34, 36), 40, None, dict(Airlock_05_Open=30)),
                ("draft_shutters", (30, -92, 40), (6, -60, 33), 45, None, dict(HallShutters_Close=70)),
                ("draft_shield", (300, -120, -30), (0, 0, -10), 40, None, dict(VaultUnlock=170)),
                ("21_combat", (215, -275, 80), (0, -14, 4), 50, None, dict(HallShutters_Close=70, Weapons_Deploy=45, Drive_Ignite=80, FTL_Charge=60)),
                ("23_hall", (62, -112, 44), (7, -42, 31), 50, None, UNDERWAY), ("detail_b", (75, 70, 10), (12, 25, 2), 40, None, UNDERWAY)):
            if ONLY and name not in ONLY or not ONLY and name.startswith(("detail", "draft")):
                continue
            pose(SHIP, **clips)
            extra = []
            if name == "6_craft":
                craft_at((0, -300, 0), Gear_Deploy=50, Drive_Ignite=40)
                craft.rotation_euler = (0, 0, 0)
            elif name == "22_bay":
                craft_at(HOLD + Vector((0, -200, 0)))
            elif name == "7_launch":
                craft_at(REST.lerp(APPROACH, .80), Drive_Ignite=12)
            else:
                craft_at(REST, Gear_Deploy=50)
            if name in ("21_combat", "draft_shield"):
                for n in (1, 2):
                    m = bpy.data.objects[f"Muzzle_{n:02d}"].matrix_world
                    for x in (-.62, .62):
                        b = place("shot", fx_beam.data, None, (0, 0, 0))
                        b.matrix_world = m @ T(x, 0, 0) @ Matrix.Diagonal((1.6, 260, 1.6, 1))
                        extra.append(b)
                for n, reach in ((0, 24), (3, 46)):
                    p, d = TUBES[n]
                    extra.append(place("round", fx_torp.data, None, p + d * reach))
                extra += [place("shell", o.data, None, (0, 0, 0)) for o in (fx_shield, fx_edge)]
            for ob in SHIP:
                ob.hide_render = name == "6_craft" or helper(ob)
            aim(loc, target, lens, spin)
            shoot(name)
            for o in extra:
                bpy.data.objects.remove(o)


if __name__ == "__main__":
    build()
