"""Builds the Common Resolve, an original explorer that can defend itself.

Run:  blender --background --factory-startup --python build_ship.py

One smooth armored hull divides aft into two arms, with the faster-than-light
core carried in the gap between them. Units are metres, bow along -Y (+Z in glTF).
Writes common_resolve.blend, common_resolve.glb and renders/*.png beside this script.
"""
import math
import os
import random

import bmesh
import bpy
import numpy as np
from mathutils import Quaternion, Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
FRAMES = 150
random.seed(5)

# Hull lines, as (y, value)
OUTER = [(-120, 9), (-112, 13.5), (-90, 23), (-60, 34.5), (-25, 45), (10, 50), (30, 51), (60, 49), (90, 45), (120, 39)]
INNER = [(5, 0), (8, 3.8), (14, 7.2), (24, 11), (40, 14.5), (90, 20), (120, 23)]
TOP = [(-120, 2.0), (-104, 4.0), (-74, 7.6), (-35, 10.8), (0, 11.4), (40, 9.8), (80, 8.2), (120, 5.8)]
BOTTOM = [(-120, 1.6), (-104, 3.0), (-74, 5.4), (-35, 7.4), (0, 7.8), (40, 7.4), (80, 6.4), (120, 4.8)]
RISE = [(-66, 0), (-57, 3.0), (-48, 4.0), (-34, 3.6), (-12, 0)]      # how far the shield skin lifts over the bridge
SPINE = [(-45, 0), (-38, 2.4), (-30, 3.0), (-12, 0)]                  # the hull's own rise, aft of the bridge crown
BAY0, BAY1, BAY_U = 22.0, 40.0, .82          # hangar opening along y, and how far in from the edge
LOCKS = (-12.0, 76.0)                            # crew airlocks, 1.6 m wide, in the edge band on both sides
LOCK_W = 1.6
SEAMS = [-98, -78, -57, -36, -14, 12, 46, 70, 94, 110]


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


def hull(y, u, top, side=1, sink=0.0):
    """u runs from the inner edge (0) to the outer edge (1) of one half of the ship."""
    xi, xo = curve(INNER, y), curve(OUTER, y)
    edge = .15 + .85 * ease(-121, -96, y)
    height = curve(TOP if top else BOTTOM, y)
    split = ease(-30, 6, y)
    outer = max(1 - u ** 2.2, 0) ** .72
    inner = max(1 - (1 - min(u / .42, 1)) ** 2.4, 0) ** (1 / 2.2)
    z = edge + max(height - edge, 0) * outer * (1 - split + split * inner) - sink
    if top and -45 < y < -12:
        z += curve(SPINE, y) * (1 - ease(4.5, 12, xo * u))
    return Vector((side * (xi + (xo - xi) * u), y, z if top else -z))


def surface(y, u, top, side=1):
    """Frame on the hull: Z out of the surface, Y aft."""
    p = hull(y, u, top, side)
    aft = (hull(y + .3, u, top, side) - hull(y - .3, u, top, side)).normalized()
    across = (hull(y, min(u + .01, 1), top, side) - hull(y, max(u - .01, 0), top, side)).normalized()
    n = across.cross(aft).normalized()
    if (n.z > 0) != top:
        n.negate()
    return Matrix.Translation(p) @ Matrix((aft.cross(n), aft, n)).transposed().to_4x4()


# ---------------------------------------------------------------- mesh helpers
def material(name, color, metallic=0.0, rough=0.5, glow=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Metallic"].default_value = metallic
    b.inputs["Roughness"].default_value = rough
    if glow:
        b.inputs["Emission Color"].default_value = (*color, 1)
        b.inputs["Emission Strength"].default_value = glow
    return m


bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.fps = 30
scene.frame_start, scene.frame_end = 1, FRAMES
MATS = [material("Armor pearl", (.45, .48, .52), .3, .46), material("Armor pale", (.56, .58, .60), .3, .48),
        material("Armor shade", (.33, .37, .42), .35, .44), material("Deep blue", (.022, .070, .17), .35, .32),
        material("Dark machinery", (.028, .032, .040), .6, .45), material("Bronze fittings", (.46, .27, .13), .95, .30),
        material("Window glass", (.015, .03, .05), .2, .08), material("Cabin light", (1.0, .72, .42), glow=2.2),
        material("Heat panels", (.10, .030, .018), .3, .6), material("Field light", (.015, .085, 1.0), glow=2.4),
        material("Engine light", (1.0, .30, .05), glow=2.6)]
PEARL, PALE, SHADE, BLUE, DARK, BRONZE, GLASS, LIT, HEAT, FIELD, ENGINE = range(11)
MATS += [material("Status air", (.05, 1, .30), glow=2.5), material("Status vacuum", (.16, .006, .004), rough=.3)]
SAFE, UNSAFE = 11, 12
root = bpy.data.objects.new("CommonResolve", None)
bpy.context.collection.objects.link(root)


def finish(bm, name, parent=None, loc=(0, 0, 0), sharp=35):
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
    return ob


def pivot(name, loc, parent=None):
    ob = bpy.data.objects.new(name, None)
    ob.location, ob.parent = loc, parent or root
    bpy.context.collection.objects.link(ob)
    return ob


def paint(geo, mat):
    for f in {f for v in geo["verts"] for f in v.link_faces}:
        f.material_index = mat


def box(bm, m, size, mat):
    if not isinstance(m, Matrix):
        m = Matrix.Translation(m)
    paint(bmesh.ops.create_cube(bm, size=1, matrix=m @ Matrix.Diagonal((*size, 1))), mat)


def tube(bm, a, b, r0, r1, mat, seg=24):
    a, b = Vector(a), Vector(b)
    m = (b - a).to_track_quat("Z", "Y").to_matrix().to_4x4()
    m.translation = (a + b) / 2
    paint(bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r0, radius2=r1, depth=(b - a).length, matrix=m), mat)


def revolve(bm, profile, mats, center=(0, 0, 0), seg=40, closed=True):
    c = Vector(center)
    rings = [[bm.verts.new(c + Vector((r * math.cos(a), y, r * math.sin(a)))) for r, y in profile]
             for a in (2 * math.pi * s / seg for s in range(seg))]
    n = len(profile)
    for s in range(seg):
        for k in range(n if closed else n - 1):
            bm.faces.new((rings[s][k], rings[s][(k + 1) % n], rings[(s + 1) % seg][(k + 1) % n],
                          rings[(s + 1) % seg][k])).material_index = mats[k]


# ---------------------------------------------------------------- hull plating
us = [(1 - math.cos(math.pi * i / 26)) / 2 for i in range(27)]
fixed = [.298, .304, .640, .646, BAY_U]
us = sorted([u for u in us if all(abs(u - f) > .012 for f in fixed)] + fixed)
ys = {-120 + 240 * i / 110 for i in range(111)} | {-119, -118, 5.0, 5.6, 6.6, 8, 10, 12.5}
ys = {y for y in ys if all(abs(y - s) > .7 for s in SEAMS) and all(abs(y - b) > .7 for b in (BAY0, BAY1, 31))}
ys = {y for y in ys if all(abs(y - e) > .6 and not a < y < a + LOCK_W for a in LOCKS for e in (a, a + LOCK_W))}
ys |= {e for a in LOCKS for e in (a, a + LOCK_W)}
ys |= {BAY0, BAY1, 31.0} | {s + d for s in SEAMS for d in (-.22, -.12, .12, .22)}
ys = sorted(ys)
LOCK_U = max(u for u in us if u < 1 - 1e-6)
shade = {(c, k, t): random.choice((PEARL, PEARL, PEARL, PALE, SHADE)) for c in range(14) for k in range(3) for t in (0, 1)}

bm = bmesh.new()
doors, lock_doors = {}, {}
for side in (1, -1):
    grid = []
    for y in ys:
        groove = .16 if any(abs(y - s) < .2 for s in SEAMS) else 0
        loop = []
        for top in (True, False):
            for u in us if top else reversed(us):
                line = .12 if .297 < u < .305 or .639 < u < .647 else 0
                loop.append((hull(y, u, top, side, max(groove, line) if .02 < u < .98 else 0), u, top))
        grid.append((y, loop, [bm.verts.new(p) for p, _, _ in loop]))
    n = len(us)
    for (y0, la, va), (y1, lb, vb) in zip(grid, grid[1:]):
        y = (y0 + y1) / 2
        course = sum(y > s for s in SEAMS)
        seam = any(abs(y - s) < .2 for s in SEAMS)
        for k in range(2 * n):
            q = (k + 1) % (2 * n)
            if k == 2 * n - 1 and curve(INNER, y1) == 0:
                continue                         # the two halves meet here
            u, top = (la[k][1] + la[q][1]) / 2, la[k][2]
            if BAY0 <= y0 and y1 <= BAY1 and min(la[k][1], la[q][1]) >= BAY_U - 1e-6:
                doors.setdefault((side, y > 31), []).append([la[k][0], la[q][0], lb[q][0], lb[k][0]])
                continue
            lock = next((i for i, a in enumerate(LOCKS) if a - 1e-6 <= y0 and y1 <= a + LOCK_W + 1e-6), None)
            if lock is not None and min(la[k][1], la[q][1]) >= LOCK_U - 1e-6:
                lock_doors.setdefault((side, lock), []).append([la[k][0], la[q][0], lb[q][0], lb[k][0]])
                continue
            if k == n - 1:
                mat = BLUE if -110 < y else BRONZE
            elif k == 2 * n - 1:
                mat = DARK
            elif seam or .297 < u < .305 or .639 < u < .647:
                mat = DARK
            elif top and .305 < u < .639 and 46.3 < y < 93.7:
                mat = HEAT if int((y - 46) / 2.2) % 2 == 0 else DARK
            elif top and 94 < y < 110 and u > .3:
                mat = BLUE
            else:
                mat = shade[(course, 0 if u < .3 else 1 if u < .64 else 2, int(top))]
            bm.faces.new((va[k], va[q], vb[q], vb[k])).material_index = mat
    bm.faces.new(grid[0][2]).material_index = DARK
    bm.faces.new(grid[-1][2]).material_index = DARK
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
finish(bm, "Hull")

keep_clear = []                                  # places windows may not go: (point, radius)

# ---------------------------------------------------------------- hangars, one in each flank
helpers, movers = [], []


def empty(name, loc, forward=(0, -1, 0)):
    """The empty's -Y axis points along `forward`."""
    ob = pivot(name, loc)
    ob.rotation_euler = Vector(forward).to_track_quat("-Y", "Z").to_euler()
    helpers.append(ob)


def solid(name, center, size, parent=None):
    b = bmesh.new()
    box(b, center, size, DARK)
    ob = finish(b, name, parent)
    ob.display_type, ob.hide_render = "WIRE", True
    helpers.append(ob)


BACK, ROOM0, ROOM1 = 22.0, 17.0, 45.0            # the room is wider than its door
bay_ys = [y for y in ys if BAY0 - 1e-6 <= y <= BAY1 + 1e-6]
room = [ROOM0 + (ROOM1 - ROOM0) * i / 20 for i in range(21)]
ROOF = min(hull(y, BAY_U, True).z for y in room) - .15
FLOOR = max(hull(y, BAY_U, False).z for y in room) + .15
FRONT = min(hull(y, BAY_U, True).x for y in room) - 1.0
yc, zc = 31, (FLOOR + ROOF) / 2


def energy_image(name, w, h, alpha):
    """Blue energy whose colour and opacity both follow `alpha` (an h by w array)."""
    a = np.clip(alpha, 0, 1)
    px = np.empty((h, w, 4), np.float32)
    for c, (low, high) in enumerate(((.04, .62), (.24, .86), (.95, 1.0))):
        px[..., c] = low + (high - low) * a ** 1.4
    px[..., 3] = a
    img = bpy.data.images.new(name, w, h, alpha=True)
    img.pixels.foreach_set(px.ravel())
    img.file_format = "PNG"
    img.pack()
    return img


def energy_material(name, img, glow):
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


def flow(h, w, scale, seed, stretch=1.0):
    """Seamless noise, zero mean and unit spread."""
    fy, fx = np.meshgrid(np.fft.fftfreq(h) * h, np.fft.fftfreq(w) * w, indexing="ij")
    f = np.hypot(fy * stretch, fx)
    amp = np.where(f > 0, 1 / (1 + (f / scale) ** 2) ** 1.25, 0)
    phase = np.random.default_rng(seed).uniform(0, 2 * np.pi, (h, w))
    n = np.fft.ifft2(amp * np.exp(1j * phase)).real
    return (n - n.mean()) / n.std()


def currents(h, w, seed, scale, stretch):
    """Drifting veils with fine bright filaments, seamless in both directions."""
    wy, wx = flow(h, w, 3, seed), flow(h, w, 3, seed + 1)
    iy, ix = np.meshgrid(np.arange(h), np.arange(w), indexing="ij")
    iy, ix = (iy + wy * h * .025).astype(int) % h, (ix + wx * w * .025).astype(int) % w
    a, b = flow(h, w, scale, seed + 2, stretch)[iy, ix], flow(h, w, scale * 2.2, seed + 3, stretch)[iy, ix]
    veil = np.clip(flow(h, w, 4, seed + 4, stretch) * .5 + .45, 0, 1)
    return veil, np.exp(-(a / .10) ** 2) * veil + .5 * np.exp(-(b / .10) ** 2) * veil ** 2


gy, gx = np.meshgrid(np.linspace(0, 1, 256), np.linspace(0, 1, 512), indexing="ij")
rim = np.minimum(np.minimum(gx, 1 - gx) * 18, np.minimum(gy, 1 - gy) * 9)
veil, wisps = currents(256, 512, 11, 7, 1)
BAYFIELD = energy_material("Force field", energy_image("force_field", 512, 256, .012 + .018 * veil + .05 * wisps + .55 * np.exp(-rim / .13)), 1.6)

bm = bmesh.new()                                 # shell of the two rooms
for s in (1, -1):
    tag, d = ("P", 1) if s > 0 else ("S", 2)

    def face(points, mat):
        bm.faces.new([bm.verts.new((s * x, y, z)) for x, y, z in points]).material_index = mat

    for z, m in ((FLOOR, SHADE), (ROOF, PEARL)):
        face([(BACK, ROOM0, z), (FRONT, ROOM0, z), (FRONT, ROOM1, z), (BACK, ROOM1, z)], m)
    for y in (ROOM0, ROOM1):
        face([(BACK, y, FLOOR), (FRONT, y, FLOOR), (FRONT, y, ROOF), (BACK, y, ROOF)], PALE)
    for a, b in ((ROOM0, BAY0), (BAY1, ROOM1)):
        face([(FRONT, a, FLOOR), (FRONT, b, FLOOR), (FRONT, b, ROOF), (FRONT, a, ROOF)], PALE)
    for z, w0, w1, m in ((FLOOR, FLOOR, FLOOR + 4.7, PALE), (0, FLOOR + 7.3, ROOF, PALE)):
        face([(BACK, ROOM0, w0), (BACK, ROOM1, w0), (BACK, ROOM1, w1), (BACK, ROOM0, w1)], m)
    for a, b in ((ROOM0, 26), (36, ROOM1)):
        face([(BACK, a, FLOOR + 4.7), (BACK, b, FLOOR + 4.7), (BACK, b, FLOOR + 7.3), (BACK, a, FLOOR + 7.3)], PALE)
    for ya, yb in zip(bay_ys, bay_ys[1:]):       # sill and lintel out to the hull
        for top, z in ((True, ROOF), (False, FLOOR)):
            p, q = hull(ya, BAY_U, top), hull(yb, BAY_U, top)
            face([(FRONT, ya, z), (FRONT, yb, z), tuple(q), tuple(p)], SHADE)
    for y in (BAY0, BAY1):
        t, b = hull(y, BAY_U, True), hull(y, BAY_U, False)
        face([(FRONT, y, FLOOR), (FRONT, y, ROOF), tuple(t), tuple(b)], SHADE)
        rim_u = [u for u in us if u >= BAY_U - 1e-6]
        face([tuple(hull(y, u, True)) for u in rim_u] + [tuple(hull(y, u, False)) for u in reversed(rim_u)], SHADE)
    solid(f"Collision_Bay{tag}_Floor", (s * 34, yc, FLOOR - .3), (26, 28, .6))
    solid(f"Collision_Bay{tag}_Roof", (s * 34, yc, ROOF + .3), (26, 28, .6))
    solid(f"Collision_Bay{tag}_Gallery", (s * (BACK + 1.1), yc, FLOOR + 3.9), (2.2, 28, .25))
    for k, y in enumerate((ROOM0 + 1.2, ROOM1 - 1.2)):
        solid(f"Collision_Bay{tag}_Side{k + 1}", (s * 33, y, zc), (22, 2.4, ROOF - FLOOR))
    for k, (a, b) in enumerate(((ROOM0, BAY0), (BAY1, ROOM1))):
        solid(f"Collision_Bay{tag}_Front{k + 1}", (s * (FRONT + 3), (a + b) / 2, zc), (6, b - a, ROOF - FLOOR))
    solid(f"Trigger_{d:02d}", (s * 34, yc, zc), (16, 15, ROOF - FLOOR - .8))
    for t, x in (("Rest", 33.5), ("Approach", 90), ("Hold", 160)):
        empty(f"Dock_{d:02d}_{t}", (s * x, yc, FLOOR + 2.3), (-s, 0, 0))
    keep_clear.append((Vector((s * 48, yc, 0)), 15))
    b = bmesh.new()                              # force field: its own part, so the game can switch or fade it
    uv = b.loops.layers.uv.new("UVMap")
    f = b.faces.new([b.verts.new((0, dy, z)) for dy, z in ((-9, FLOOR), (9, FLOOR), (9, ROOF), (-9, ROOF))])
    f.material_index = BAYFIELD
    for loop, c in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
        loop[uv].uv = c
    finish(b, f"BayField_{d:02d}", loc=(s * (FRONT + .25), yc, 0))
finish(bm, "HangarShell")

# furnishings, built once with y measured from the middle of the room and shared by both hangars
bm = bmesh.new()
F, R = FLOOR, ROOF


def block(x0, x1, y0, y1, z0, z1, mat):
    box(bm, ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), (abs(x1 - x0), abs(y1 - y0), abs(z1 - z0)), mat)


def rail(points, height=1.05):
    for a, b in zip(points, points[1:]):
        a, b = Vector(a), Vector(b)
        for h in (height, height * .55):
            tube(bm, a + Vector((0, 0, h)), b + Vector((0, 0, h)), .035, .035, BRONZE, 8)
        n = max(1, round((b - a).length / 1.8))
        for i in range(n + 1):
            q = a.lerp(b, i / n)
            tube(bm, q, q + Vector((0, 0, height)), .03, .03, DARK, 8)


for x in (26.2, 31, 35.8, 40.6):                 # frames and ceiling lights
    block(x - .25, x + .25, -14, 14, R - .45, R, SHADE)
    for s in (1, -1):
        block(x - .25, x + .25, s * 13.65, s * 14, F, R, SHADE)
for x in (28.6, 33.4, 38.2):
    for y in (-10.5, -3.6, 3.6, 10.5):
        block(x - .3, x + .3, y - 2.4, y + 2.4, R - .16, R - .04, LIT)
for s in (1, -1):                                # painted band and lights on the side walls
    block(BACK, FRONT, s * 13.93, s * 14, F, F + 1.2, BLUE)
    for x in (28.6, 33.4, 38.2):
        block(x - 1.3, x + 1.3, s * 13.9, s * 14, F + 5.6, F + 5.8, LIT)
block(BACK, BACK + .07, -14, 14, F, F + 1.2, BLUE)

block(19.4, 19.5, -5, 5, F + 4.0, F + 7.3, PALE)  # control room behind the window
block(19.5, 22, -5, 5, F + 3.9, F + 4.0, SHADE)
block(19.5, 22, -5, 5, F + 7.3, F + 7.4, PALE)
for s in (1, -1):
    block(19.5, 22, s * 5, s * 5.1, F + 4.0, F + 7.3, PALE)
block(20.2, 21.6, -4.2, 4.2, F + 7.18, F + 7.28, LIT)
block(20.9, 21.6, -4.4, 4.4, F + 4.0, F + 4.95, SHADE)
for y in (-3.2, -1.1, 1.1, 3.2):
    box(bm, Matrix.Translation((21.1, y, F + 5.25)) @ Matrix.Rotation(-.35, 4, "Y"), (.07, 1.4, .6), DARK)
    box(bm, Matrix.Translation((21.05, y, F + 5.25)) @ Matrix.Rotation(-.35, 4, "Y"), (.07, 1.2, .45), FIELD)
for y in (-5, -1.67, 1.67, 5):
    block(21.9, 22.15, y - .1, y + .1, F + 4.7, F + 7.3, DARK)
for z in (4.7, 7.3):
    block(21.9, 22.15, -5.1, 5.1, F + z - .1, F + z + .1, DARK)

block(BACK, BACK + 2.2, -13.6, 13.6, F + 3.8, F + 4.0, SHADE)   # gallery, with stairs down one side
for y in range(-12, 13, 4):
    beam_top = Vector((BACK + 2.0, y, F + 3.8))
    tube(bm, (BACK + .05, y, F + 2.3), beam_top, .09, .09, DARK, 8)
rail([(BACK + 2.15, -13.5, F + 4), (BACK + 2.15, 12.0, F + 4)])
for i in range(16):
    x = BACK + 2.35 + i * .33
    block(x - .17, x + .17, 12.35, 13.55, F + 3.75 - i * .25 - .06, F + 3.75 - i * .25, PALE)
for y in (12.32, 13.58):
    tube(bm, (BACK + 2.2, y, F + 3.75), (BACK + 7.5, y, F), .09, .09, DARK, 8)
rail([(BACK + 2.2, 12.32, F + 3.9), (BACK + 7.5, 12.32, F + .05)])

for y, z in ((-9.5, F), (9.5, F), (-9.0, F + 4), (9.0, F + 4)):  # crew pressure doors
    block(BACK, BACK + .16, y - .95, y + .95, z, z + 2.5, DARK)
    block(BACK, BACK + .22, y - .7, y - .02, z + .12, z + 2.25, PEARL)
    block(BACK, BACK + .22, y + .02, y + .7, z + .12, z + 2.25, PEARL)
    block(BACK, BACK + .24, y - .5, y + .5, z + 2.32, z + 2.42, LIT)
    block(BACK, BACK + .2, y + 1.15, y + 1.4, z + 1.1, z + 1.5, FIELD)

for k in range(40):                              # landing circle, guide line, sill stripes
    a = 2 * math.pi * k / 40
    m = Matrix.Translation((33.5 + 6.3 * math.cos(a), 6.3 * math.sin(a), F + .015)) @ Matrix.Rotation(a, 4, "Z")
    if k % 5 != 0:
        box(bm, m, (.28, .85, .03), BRONZE)
for x in range(27, 43, 2):
    block(x, x + 1.1, -.12, .12, F, F + .03, PALE)
for k in range(18):
    block(FRONT - 1.0, FRONT - .3, -9 + k, -8.45 + k, F, F + .03, BRONZE)
for x in (31, 36):                               # recessed landing clamps
    for y in (-2.2, 2.2):
        block(x - .55, x + .55, y - .55, y + .55, F, F + .04, DARK)
        for d in (-.32, .32):
            block(x - .4, x + .4, y + d - .07, y + d + .07, F, F + .12, SHADE)
for x in range(25, 43, 4):                       # deck plate seams
    block(x - .03, x + .03, -11.4, 11.4, F, F + .012, DARK)

for s in (1, -1):                                # overhead crane, parked at the back
    block(BACK + .5, FRONT - .8, s * 8.2 - .15, s * 8.2 + .15, R - .85, R - .45, DARK)
block(26.4, 27.2, -8.3, 8.3, R - 1.2, R - .7, BLUE)
block(26.2, 27.4, -.9, .9, R - 1.45, R - 1.15, SHADE)
tube(bm, (26.8, 0, R - 1.45), (26.8, 0, R - 1.75), .05, .05, DARK, 8)
tube(bm, (26.8, 0, R - 1.75), (26.8, 0, R - 2.0), .22, .12, BRONZE, 12)


def crate(x, y, z, sx, sy, sz, mat):
    block(x - sx / 2, x + sx / 2, y - sy / 2, y + sy / 2, z + .1, z + sz, mat)
    for e in (-1, 1):
        block(x + e * sx * .36 - .06, x + e * sx * .36 + .06, y - sy / 2 - .04, y + sy / 2 + .04, z, z + sz + .03, DARK)
    block(x - .22, x + .22, y - sy / 2 - .05, y + sy / 2 + .05, z + sz * .45, z + sz * .62, BRONZE)


for x, y, z, size, m in ((27.6, -12.2, 0, (2.4, 1.9, 1.9), BLUE), (30.4, -12.2, 0, (2.4, 1.9, 1.9), PEARL), (33.2, -12.2, 0, (2.4, 1.9, 1.9), SHADE),
                         (27.7, -12.3, 1.95, (2.3, 1.7, 1.5), PEARL), (30.3, -12.3, 1.95, (2.3, 1.7, 1.5), BLUE), (35.4, -12.7, 0, (1.2, 1.1, 1.0), BLUE)):
    crate(x, y, F + z, *size, m)
block(37.2, 40.0, -13.0, -11.4, F + .35, F + .62, BLUE)           # cargo loader
block(39.2, 40.0, -12.9, -11.5, F + .62, F + 1.35, SHADE)
block(39.05, 39.2, -12.6, -11.8, F + 1.2, F + 1.6, DARK)
for x in (37.7, 39.5):
    for y in (-13.0, -11.4):
        tube(bm, (x, y - .12, F + .28), (x, y + .12, F + .28), .28, .28, DARK, 16)
for y in (-12.6, -11.8):
    block(35.95 + .2, 37.2, y - .09, y + .09, F + .3, F + .38, BRONZE)

block(31.6, 35.6, 12.6, 13.6, F + .85, F + .97, BRONZE)           # workbench, tool board, lockers
for x in (31.8, 35.4):
    block(x - .1, x + .1, 12.7, 13.5, F, F + .85, DARK)
block(32.6, 34.2, 12.8, 13.5, F + .1, F + .8, BLUE)
block(31.7, 35.5, 13.8, 13.92, F + 1.4, F + 2.6, DARK)
for k in range(9):
    block(32.0 + k * .4, 32.12 + k * .4, 13.72, 13.8, F + 1.6, F + 2.0 + .12 * (k % 4), PALE if k % 2 else BRONZE)
block(33.0, 33.9, 13.0, 13.4, F + .97, F + 1.25, PEARL)
for k in range(4):
    block(36.7 + k * .75, 37.38 + k * .75, 13.0, 13.7, F, F + 2.1, PEARL if k % 2 else SHADE)
    block(37.2 + k * .75, 37.27 + k * .75, 12.95, 13.0, F + .9, F + 1.3, DARK)
for y in (-10.4, 10.4):                          # charging posts with coiled supply lines
    tube(bm, (28.0, y, F), (28.0, y, F + .15), .55, .5, DARK, 20)
    tube(bm, (28.0, y, F + .15), (28.0, y, F + 1.7), .30, .26, PEARL, 20)
    tube(bm, (28.0, y, F + 1.3), (28.0, y, F + 1.45), .31, .31, FIELD, 20)
    for k in range(3):
        revolve(bm, [(.42, .30 + k * .12), (.47, .36 + k * .12), (.42, .42 + k * .12), (.37, .36 + k * .12)], [BRONZE] * 4,
                (28.0, y - .1 if y > 0 else y - .75, F + .8), 20)
for s in (1, -1):                                # emitter frame around the force field
    block(FRONT - .1, FRONT + .5, s * 8.72, s * 9.0, F, R, DARK)
    block(FRONT + .1, FRONT + .4, s * 8.66, s * 8.73, F + .2, R - .2, FIELD)
for z0, z1, g0, g1 in ((F, F + .10, F + .10, F + .14), (R - .28, R, R - .34, R - .27)):
    block(FRONT - .1, FRONT + .5, -9, 9, z0, z1, DARK)
    block(FRONT + .1, FRONT + .4, -8.7, 8.7, g0, g1, FIELD)
blocked = sum(26 < v.co.x < FRONT + 1 and abs(v.co.y) < 7 and F + .25 < v.co.z < F + 6.5 for v in bm.verts)
print("flight path through the bay:", "clear" if not blocked else f"BLOCKED by {blocked} points")
high = min(hull(y, u, t).z * (1 if t else -1) - (ROOF if t else -FLOOR) for t in (True, False) for y in room for u in us if hull(y, u, t).x > 19.4 and u <= BAY_U)
print(f"room {FRONT - BACK:.1f} x {ROOM1 - ROOM0:.0f} x {ROOF - FLOOR:.1f} m, hull clears it by {high:.2f} m")
kit = finish(bm, "HangarFittings_01", loc=(0, 31, 0))
kit2 = bpy.data.objects.new("HangarFittings_02", kit.data)
kit2.location, kit2.rotation_euler, kit2.parent = (0, 31, 0), (0, 0, math.pi), root
bpy.context.collection.objects.link(kit2)
for (side, aft), quads in doors.items():
    base = Vector((side * 48, 31, 0))
    b = bmesh.new()
    for quad in quads:
        b.faces.new([b.verts.new(p - base) for p in quad]).material_index = BLUE if abs(quad[0].z - quad[1].z) > 1.8 and abs(quad[0].x - quad[1].x) < .01 else PALE
    bmesh.ops.remove_doubles(b, verts=b.verts, dist=1e-4)
    geo = bmesh.ops.solidify(b, geom=b.faces[:], thickness=.25)
    piv = pivot(f"BayDoor_{'P' if side > 0 else 'S'}_{'Aft' if aft else 'Fore'}", base)
    finish(b, piv.name + "_Panel", piv)
    solid("Collision_" + piv.name, (0, 4.5 if aft else -4.5, 0), (8, 9, 8), piv)
    movers.append((piv, side, 1 if aft else -1))

# ---------------------------------------------------------------- airlock chambers and doors
bm = bmesh.new()
lock_movers, inner_doors, racks, lock_rooms, room_gap = [], [], [], {}, []
for (side, i), quads in sorted(lock_doors.items(), key=lambda item: (item[0][1], -item[0][0])):
    n = 2 * i + (1 if side > 0 else 2)
    a, b = LOCKS[i], LOCKS[i] + LOCK_W
    ring = {y: [hull(y, LOCK_U, True, side), hull(y, 1, True, side), hull(y, 1, False, side), hull(y, LOCK_U, False, side)] for y in (a, b)}
    xf = min(abs(q[0].x) for q in ring.values()) - .35
    t, d = min(q[0].z for q in ring.values()), max(q[3].z for q in ring.values())
    at = lambda inward, y, z: Vector((side * (xf - inward), y, z))
    y0, y1, DEEP, HALL = a - .9, b + .9, 3.6, 3.0
    ym, zm, high = (a + b) / 2, (t + d) / 2, t - d
    lock_rooms[side, i] = xf - DEEP - HALL - .3
    for inward in (0, .3, 1, 2, 3.6):            # the hull must clear the room
        for y in (y0, y1):
            u = min((k / 200 for k in range(201)), key=lambda k: abs(abs(hull(y, k, True).x) - (xf - inward)))
            room_gap.append(min(hull(y, u, True).z - t, d - hull(y, u, False).z))
    for z, r0, r1, m in ((t, 0, 0, SHADE), (d, 3, 3, SHADE)):    # passage from the hull to the room
        bm.faces.new([bm.verts.new(q) for q in (ring[a][r0], ring[b][r1], at(0, b, z), at(0, a, z))]).material_index = m
    for y in (a, b):
        bm.faces.new([bm.verts.new(q) for q in (*ring[y], at(0, y, d), at(0, y, t))]).material_index = PALE
    # room and corridor shell
    for lo, hi, w0, w1, m in ((0, DEEP, y0, y1, PALE), (DEEP + .12, DEEP + HALL, ym - .95, ym + .95, PALE)):
        L, W = hi - lo, w1 - w0
        box(bm, at((lo + hi) / 2, (w0 + w1) / 2, d - .03), (L, W, .06), DARK)
        box(bm, at((lo + hi) / 2, (w0 + w1) / 2, t + .03), (L, W, .06), SHADE)
        for w, g in ((w0, -1), (w1, 1)):
            box(bm, at((lo + hi) / 2, w + g * .04, zm), (L, .08, high), m)
            box(bm, at((lo + hi) / 2, w - g * .015, d + .30), (L, .03, .60), BLUE)
            box(bm, at((lo + hi) / 2, w - g * .03, d + .62), (L, .05, .04), BRONZE)
    for y, g in ((y0, 1), (y1, -1)):
        box(bm, at(.04, y + g * .45, zm), (.08, .9, high), PALE)
        box(bm, at(DEEP + .06, y + g * (y1 - y0 - 1.24) / 4, zm), (.12, (y1 - y0 - 1.24) / 2, high), PALE)
    box(bm, at(DEEP + .06, ym, t - .12), (.12, 1.24, .24), PALE)
    for g in (-1, 1):                            # inner door frame
        box(bm, at(DEEP + .06, ym + g * .66, zm), (.22, .10, high), BRONZE)
    box(bm, at(DEEP + HALL + .04, ym, zm), (.08, 1.9, high), SHADE)      # corridor ends at a closed ship door
    for g in (-1, 1):
        box(bm, at(DEEP + HALL - .03, ym + g * .34, d + 1.05), (.06, .64, 2.05), PALE)
        box(bm, at(DEEP + HALL - .05, ym + g * .72, zm), (.12, .10, high), BRONZE)
    box(bm, at(DEEP + HALL - .07, ym + .11, d + 1.05), (.04, .05, .30), BRONZE)
    # floor strips that boots can grip
    for k in range(9):
        box(bm, at(.3 + k * .38, ym, d + .008), (.12, 1.1, .016), SHADE)
    for k in range(6):
        box(bm, at(DEEP + .4 + k * .45, ym, d + .008), (.10, .9, .016), SHADE)
    # lights: ceiling panels, corridor strip
    for w in (-.85, .85):
        box(bm, at(DEEP / 2, ym + w, t - .03), (2.6, .16, .06), LIT)
    box(bm, at(DEEP + HALL / 2, ym, t - .03), (2.2, .22, .06), LIT)
    # suit side: two bays with yokes, boot blocks and air hoses
    for k, inward in enumerate((.95, 2.45)):
        box(bm, at(inward, y0 + .03, d + 1.20), (1.22, .06, 2.1), SHADE)
        box(bm, at(inward, y0 + .07, d + 1.35), (.40, .03, 1.1), BLUE)
        for g in (-1, 1):
            box(bm, at(inward + g * .63, y0 + .20, d + 1.15), (.05, .40, 2.2), BRONZE)
            tube(bm, at(inward + g * .34, y0 + .06, d + 1.12), at(inward + g * .34, y0 + .30, d + 1.12), .022, .022, BRONZE, 8)
        box(bm, at(inward, y0 + .20, d + 2.28), (1.30, .40, .06), PALE)
        box(bm, at(inward, y0 + .30, d + 2.24), (.9, .08, .03), LIT)
        box(bm, at(inward, y0 + .36, d + .02), (.62, .52, .04), BRONZE)
        empty(f"SuitRack_{2 * (n - 1) + k + 1:02d}", at(inward, y0 + .42, d + .04), (0, 1, 0))
        racks.append(helpers[-1])
    # bench side: seat, helmet shelf, folded tool cases, tether reels
    box(bm, at(1.55, y1 - .22, d + .46), (1.9, .44, .07), BRONZE)
    box(bm, at(1.55, y1 - .22, d + .52), (1.84, .40, .06), BLUE)
    for g in (.75, 2.35):
        box(bm, at(g, y1 - .20, d + .22), (.07, .36, .44), SHADE)
    box(bm, at(1.55, y1 - .02, d + 1.0), (1.9, .05, .55), BLUE)
    box(bm, at(1.55, y1 - .17, d + 1.78), (1.9, .34, .05), BRONZE)
    for g, w, c in ((.90, .42, BRONZE), (1.45, .50, PALE), (2.08, .46, SHADE)):
        box(bm, at(g, y1 - .17, d + 1.93), (w, .26, .25), c)
        box(bm, at(g, y1 - .31, d + 1.93), (w * .4, .03, .04), DARK)
    for g in (.12, .40):
        tube(bm, at(g + .12, y1, d + 1.30), at(g + .12, y1 - .10, d + 1.30), .11, .11, DARK, 16)
        tube(bm, at(g + .12, y1 - .10, d + 1.30), at(g + .12, y1 - .13, d + 1.30), .07, .07, BRONZE, 16)
    # pressure panel by the inner door: gauge, screen, two guarded handles
    box(bm, at(3.10, y1 - .06, d + 1.42), (.62, .12, .85), DARK)
    box(bm, at(3.10, y1 - .13, d + 1.62), (.46, .03, .26), FIELD)
    for g in (-.13, .13):
        tube(bm, at(3.10 + g, y1 - .11, d + 1.33), at(3.10 + g, y1 - .15, d + 1.33), .075, .075, PALE, 20)
        box(bm, at(3.10 + g + .02, y1 - .155, d + 1.35), (.055, .012, .012), DARK)
        box(bm, at(3.10 + g, y1 - .15, d + 1.13), (.05, .07, .16), BRONZE)
    empty(f"Interact_Airlock_{n:02d}", at(3.10, y1 - .2, d + 1.4), (0, -1, 0))
    # handholds beside both doors, and status lights over them: green for air, red for vacuum
    for inward, g in ((.16, -1), (.16, 1), (DEEP - .10, -1), (DEEP - .10, 1)):
        y = ym + g * (.98 if inward < 1 else .82)
        tube(bm, at(inward, y, d + .85), at(inward, y, d + 1.55), .022, .022, BRONZE, 10)
        for z in (.87, 1.53):
            tube(bm, at(inward, y, d + z), at(inward - .09 if inward < 1 else inward + .10, y, d + z), .018, .018, DARK, 8)
    for inward in (.02, DEEP - .02):
        box(bm, at(inward + (.03 if inward < 1 else -.03), ym, t - .10), (.06, .74, .12), DARK)
    for word, w, m in (("Safe", -.18, SAFE), ("Unsafe", .18, UNSAFE)):     # one part each, so a game can switch them
        g = bmesh.new()
        for inward in (.09, DEEP - .09):
            box(g, at(inward, ym + w, t - .10), (.02, .30, .07), m)
        finish(g, f"Airlock_{n:02d}_Light_{word}")
    # inner door, sliding into the wall
    g = bmesh.new()
    box(g, (0, 0, 0), (.08, 1.24, high - .24), PALE)
    box(g, (side * .0, 0, .42), (.10, .52, .50), DARK)
    box(g, (0, 0, .42), (.11, .42, .40), GLASS)
    box(g, (0, 0, -.62), (.095, 1.24, .30), BLUE)
    for q in (-1, 1):
        box(g, (q * .06, -.46, -.05), (.05, .05, .36), BRONZE)
    inner = pivot(f"AirlockInnerDoor_{n:02d}", at(DEEP + .06, ym, d + (high - .24) / 2))
    finish(g, inner.name + "_Panel", inner)
    inner_doors.append((inner, n))
    solid(f"Collision_AirlockInnerDoor_{n:02d}", (0, 0, 0), (.12, 1.24, high - .24), inner)
    L = DEEP + HALL
    solid(f"Collision_AirlockFloor_{n:02d}", at(L / 2 - .3, ym, d - .15), (L + .6, y1 - y0, .3))
    for w, g in ((y0, -1), (y1, 1)):
        solid(f"Collision_AirlockWall{'A' if g < 0 else 'B'}_{n:02d}", at(DEEP / 2, w + g * .1, zm), (DEEP, .2, high))
        solid(f"Collision_AirlockBack{'A' if g < 0 else 'B'}_{n:02d}", at(DEEP + HALL / 2, ym + g * 1.16, zm), (HALL, 1.08, high))
    edge = (ring[b][1] - ring[a][1]).normalized()
    for ye, sgn in ((a, -1), (b, 1)):                # outer frame and grab bars
        q = ring[ye][1] + edge * (sgn * .16)
        box(bm, Matrix.Translation((q.x + side * .06, q.y, 0)), (.16, .18, t - d + .1), BRONZE)
    q = ring[a][1] - edge * .5
    tube(bm, (q.x + side * .22, q.y, -.8), (q.x + side * .22, q.y, .8), .035, .035, BRONZE, 8)
    for z in (-.75, .75):
        tube(bm, (q.x - side * .1, q.y, z), (q.x + side * .22, q.y, z), .03, .03, DARK, 8)
    base = (ring[a][1] + ring[b][2]) / 2
    g = bmesh.new()
    for quad in quads:
        g.faces.new([g.verts.new(q - base) for q in quad]).material_index = PALE
    bmesh.ops.remove_doubles(g, verts=g.verts, dist=1e-4)
    bmesh.ops.solidify(g, geom=g.faces[:], thickness=.10)
    piv = pivot(f"AirlockDoor_{n:02d}", base)
    finish(g, piv.name + "_Panel", piv)
    lock_movers.append((piv, n, Vector((side, 0, 0)), edge))
    empty(f"Airlock_{n:02d}", base, (side, 0, 0))
    solid(f"Collision_AirlockDoor_{n:02d}", (0, 0, 0), (.3, LOCK_W, t - d), piv)
    keep_clear.append((base, 3.6))
finish(bm, "Airlocks")
print("airlock opening:", f"{LOCK_W} m wide, {t - d:.2f} m high; hull clears the room by {min(room_gap):.2f} m", "OK" if min(room_gap) > .05 else "FAILS")

# one low-detail suit, shared by every rack
if os.path.exists(os.path.join(HERE, "human_eva.glb")):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(HERE, "human_eva.glb"))
    new = [o for o in bpy.data.objects if o not in before]
    rig = next(o for o in new if o.type == "ARMATURE")
    rig.animation_data_clear()
    for tag, sgn in (("L", 1), ("R", -1)):       # arms down so the suit fits its bay
        pb = rig.pose.bones[f"upper_arm_{tag}"]
        rest = pb.bone.matrix_local.to_quaternion()
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = rest.inverted() @ Quaternion((0, 1, 0), math.radians(24 * sgn)) @ rest
    bpy.context.view_layer.update()
    graph = bpy.context.evaluated_depsgraph_get()
    b = bmesh.new()
    slots = []
    for o in new:
        if o.type == "MESH" and o.name.startswith("EvaSuit") and o.find_armature():
            ev = o.evaluated_get(graph)
            me = ev.to_mesh()
            me.transform(o.matrix_world)
            keep = [f.material_index for f in me.polygons]
            start = len(b.faces)
            b.from_mesh(me)
            b.faces.ensure_lookup_table()
            names = [m.name for m in o.data.materials]
            for k, f in enumerate(b.faces[start:]):
                m = o.data.materials[keep[k]]
                if m not in slots:
                    slots.append(m)
                f.material_index = slots.index(m)
            ev.to_mesh_clear()
    gone = [f for f in b.faces if slots[f.material_index].name.startswith(("Skin", "Hair")) or (f.calc_center_median() - Vector((0, 0, 1.672))).length < .148]
    bmesh.ops.delete(b, geom=gone, context="FACES")
    me = bpy.data.meshes.new("SuitOnRack")
    b.to_mesh(me)
    b.free()
    for m in slots:
        me.materials.append(m)
    for o in new:
        bpy.data.objects.remove(o, do_unlink=True)
    ob = bpy.data.objects.new("SuitOnRack", me)
    bpy.context.collection.objects.link(ob)
    mod = ob.modifiers.new("Reduce", "DECIMATE")
    mod.ratio = 13000 / max(sum(len(p.vertices) - 2 for p in me.polygons), 13000)
    bpy.context.view_layer.update()
    low = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(ob, do_unlink=True)
    low.name = "SuitOnRack"
    for k, rack in enumerate(racks):
        o = bpy.data.objects.new(f"SuitOnRack_{k + 1:02d}", low)
        o.parent, o.location = root, rack.location
        o.rotation_euler.z = math.pi             # facing into the room, back to the wall
        bpy.context.collection.objects.link(o)
    print("rack suit triangles:", sum(len(p.vertices) - 2 for p in low.polygons), "materials:", [m.name for m in slots])

# ---------------------------------------------------------------- bridge crown: nine tall windows sweeping round the front of the room
CROWN_AT = Vector((0, -55.0, 10.2))               # the bridge floor, see SHIP_AT in build_bridge.py
CROWN_X, CROWN_BOW, CROWN_AFT = 7.95, 7.1, 20.0  # half width, reach forward and reach aft of CROWN_AT
CROWN = [(1.06, -2.0), (1.02, -.4), (1.0, .10), (.99, .28), (.86, 3.34), (.835, 3.62), (.76, 3.95), (.62, 4.13), (.30, 4.24), (.02, 4.25)]
EDGES = [.53696, .58007, .62554, .67115, .71923, .78077, .82885, .87446, .91993, .96304]      # turns at which the window pillars stand


def crown(k, v, out=0.0):
    """Level k (may lie between two levels), once round for v in 0..1, starting to port; v = .75 is dead ahead."""
    c, s = math.cos(2 * math.pi * v), math.sin(2 * math.pi * v)
    n, b = (2.6, CROWN_BOW) if s < 0 else (3.0, CROWN_AFT)
    rho = (abs(c) ** n + abs(s) ** n) ** (-1 / n)
    x, y = CROWN_X * c * rho, b * s * rho
    i = min(int(k), len(CROWN) - 2)
    f, z = (a + (b_ - a) * (k - i) for a, b_ in zip(CROWN[i], CROWN[i + 1]))
    t = ease(.2, 1.4, -y)
    z = z if k <= 1 else 4.25 * (1 - min(f, 1) ** 9) * (1 - t) + z * t
    p = Vector((x * f, y * f, z))
    d = Vector((x, y, 0)).normalized()
    return CROWN_AT + p + d * out


def patch(bm, ks, vs, out, mat, thick=.12):
    """A curved plate between levels ks and turns vs, its outer face `out` metres proud of the shell."""
    grid = [[(crown(k, v, out), crown(k, v, out - thick)) for v in vs] for k in ks]
    front = [[bm.verts.new(q[0]) for q in row] for row in grid]
    back = [[bm.verts.new(q[1]) for q in row] for row in grid]
    n, m = len(ks) - 1, len(vs) - 1
    quads = [(front[i][j], front[i][j + 1], front[i + 1][j + 1], front[i + 1][j]) for i in range(n) for j in range(m)]
    quads += [(a[i][0], b[i][0], b[i + 1][0], a[i + 1][0]) for i in range(n) for a, b in ((front, back),)]
    quads += [(front[i][m], back[i][m], back[i + 1][m], front[i + 1][m]) for i in range(n)]
    quads += [(front[0][j], front[0][j + 1], back[0][j + 1], back[0][j]) for j in range(m)]
    quads += [(front[n][j], front[n][j + 1], back[n][j + 1], back[n][j]) for j in range(m)]
    for q in quads:
        bm.faces.new(q).material_index = mat


bm = bmesh.new()
turn = [k / 96 for k in range(96)]
for ks, mat in (((0, 1), PEARL), ((1, 2), BLUE), ((2, 3), PEARL), ((4, 5, 6, 7, 8, 9), PEARL)):      # skirt, blue line, sill, roof
    rows = [[bm.verts.new(crown(k, v)) for v in turn] for k in ks]
    for a, b in zip(rows, rows[1:]):
        for j in range(96):
            bm.faces.new((a[j], a[(j + 1) % 96], b[(j + 1) % 96], b[j])).material_index = mat
bm.faces.new(rows[-1]).material_index = PEARL
between = lambda a, b, n: [a + (b - a) * k / n for k in range(n + 1)]
patch(bm, between(3, 4, 4), between(EDGES[-1], 1 + EDGES[0], 48), 0, PEARL)      # solid wall behind the windows
for a, b in zip(EDGES, EDGES[1:]):
    patch(bm, between(3, 4, 4), between(a, b, 6), -.10, GLASS, .04)
for v in EDGES:                                  # armored pillars, and the thick rims above and below the band
    w = .0045 if .55 < v < .95 else .0032
    patch(bm, between(2.85, 4.15, 6), (v - w, v - w * .6, v + w * .6, v + w), .10, SHADE, .26)
patch(bm, (3.96, 4.0, 4.5, 4.9), between(EDGES[0] - .004, EDGES[-1] + .004, 54), .10, SHADE, .24)
patch(bm, (2.4, 2.9, 3.04), between(EDGES[0] - .004, EDGES[-1] + .004, 54), .08, SHADE, .24)
for s in (1, -1):                                # sensor masts folded flat behind the bridge
    m = surface(-31, 3 / curve(OUTER, -31), True, s)
    box(bm, m, (1.2, 9, .5), SHADE)
    box(bm, m, (.5, 7.5, .7), BRONZE)
finish(bm, "Bridge")
keep_clear += [(Vector((0, -42, 13)), 15), (Vector((0, -54, 12)), 12)]

# ---------------------------------------------------------------- faster-than-light core between the arms
bm = bmesh.new()
CORE0, CORE1, CELLS = 17.0, 113.0, 9
pitch = (CORE1 - CORE0) / CELLS
revolve(bm, [(.2, 10), (1.6, 11.5), (2.5, 15), (2.5, CORE1 + 1), (1.5, CORE1 + 5), (.2, CORE1 + 6.5)], [BRONZE, DARK, DARK, BRONZE, BRONZE], closed=False)
for k in range(CELLS + 1):
    y = CORE0 + k * pitch
    r = 5.6 if k in (0, CELLS) else 5.1
    revolve(bm, [(2.4, y - 1.5), (r - .5, y - 1.3), (r, y - .7), (r, y + .7), (r - .5, y + 1.3), (2.4, y + 1.5)],
            [PALE, BRONZE, PALE, BRONZE, PALE, PALE])
    if k % 2 == 1:                               # swept mounts carrying the core
        for s in (1, -1):
            x1 = curve(INNER, y - 3) + 1.6
            pts = [(3.6, y - 1.2, .8), (3.6, y + 1.2, .8), (x1, y - 1.6, 1.0), (x1, y - 5.4, 1.0)]
            up = [bm.verts.new((s * x, yy, z)) for x, yy, z in pts]
            dn = [bm.verts.new((s * x, yy, -z)) for x, yy, z in pts]
            for f in (up, dn, *[[up[i], up[(i + 1) % 4], dn[(i + 1) % 4], dn[i]] for i in range(4)]):
                bm.faces.new(f).material_index = PEARL
for a in range(6):                              # armored strakes tie the coil rings together
    ang = math.pi / 6 + a * math.pi / 3
    m = Matrix.Translation((4.5 * math.cos(ang), (CORE0 + CORE1) / 2, 4.5 * math.sin(ang))) @ Matrix.Rotation(-ang, 4, "Y")
    box(bm, m, (.9, CORE1 - CORE0, 1.5), SHADE)
finish(bm, "FTLCore")
field = []
for k in range(CELLS):
    y = CORE0 + (k + .5) * pitch
    b = bmesh.new()
    tube(b, (0, -pitch / 2 + 1.6, 0), (0, pitch / 2 - 1.6, 0), 3.2, 3.2, FIELD, 32)
    field.append((finish(b, f"FTLCell_{k + 1:02d}", loc=(0, y, 0)), k))
    for s in (1, -1):
        b = bmesh.new()
        x0, x1 = curve(INNER, y - 3.4), curve(INNER, y + 3.4)
        vs = [b.verts.new((s * (x - curve(INNER, y) - o), dy, z)) for x, dy in ((x0, -3.4), (x1, 3.4)) for o, z in ((-.3, -.62), (.22, -.45), (.22, .45), (-.3, .62))]
        for f in ((0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
            b.faces.new([vs[i] for i in f]).material_index = FIELD
        field.append((finish(b, f"FTLRail_{'P' if s > 0 else 'S'}_{k + 1:02d}", loc=(s * curve(INNER, y), y, 0)), k))
empty("FTL_01", (0, CORE1 + 6.5, 0), (0, 1, 0))

# ---------------------------------------------------------------- sublight engines, two at the end of each arm
bm = bmesh.new()
flames = []
for s in (1, -1):
    for x in (27.8, 34.4):
        n = len(flames) + 1
        z = .4
        revolve(bm, [(2.0, 117.5), (3.0, 117.5), (3.15, 121), (2.95, 124.5), (2.75, 124.5), (2.5, 121.5), (1.9, 119.5)],
                [DARK, PEARL, BRONZE, BRONZE, DARK, DARK, DARK], (s * x, 0, z), 40)
        b = bmesh.new()
        tube(b, (0, 0, 0), (0, 4.6, 0), 2.3, 1.7, ENGINE, 32)
        flames.append(finish(b, f"EngineLight_{n}", loc=(s * x, 119.2, z)))
        empty(f"Main_{n:02d}", (s * x, 124.5, z), (0, 1, 0))
finish(bm, "MainEngines")

# ---------------------------------------------------------------- maneuvering thrusters in armored pods, well away from windows
bm = bmesh.new()
jets = []


def thruster(point, dirs, long=(0, 1, 0)):
    p = Vector(point)
    pod = Matrix.Translation(p) @ Matrix.Diagonal((1.9, 3.1, 1.25, 1))
    paint(bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=12, radius=1, matrix=pod), SHADE)
    for d in dirs:
        d = Vector(d).normalized()
        reach = 1 / math.sqrt((d.x / 1.9) ** 2 + (d.y / 3.1) ** 2 + (d.z / 1.25) ** 2)
        for o in (-.95, .95):
            off = Vector((0, o, 0)) if abs(d.y) < .5 else Vector((o * .8, 0, 0))
            q = p + off + d * (reach * .72)
            tube(bm, q, q + d * .75, .42, .55, BRONZE, 16)
            tube(bm, q + d * .5, q + d * .78, .44, .44, DARK, 16)
        jets.append((p + d * (reach + .3), d))
    keep_clear.append((p, 8.0))


for s in (1, -1):
    for y, u in ((-90, .5), (103, .5)):
        for top in (True, False):
            thruster(hull(y, u, top, s), [(0, 0, 1 if top else -1)])
    thruster((s * (curve(OUTER, -72) + .3), -72, 0), [(s, 0, 0), (0, -1, 0)])
    thruster((s * (curve(OUTER, 99) + .3), 99, 0), [(s, 0, 0), (0, 1, 0)])
finish(bm, "ThrusterPods")
for i, (p, d) in enumerate(jets):
    empty(f"RCS_{i + 1:02d}", p, d)

# ---------------------------------------------------------------- weapons: retracting turrets, prow launchers, point defense
bm = bmesh.new()
turrets = []
for top, spots in ((True, ((-66, .42), (-8, .72), (62, .82))), (False, ((-62, .40), (60, .5)))):
    for y, u in spots:
        for s in (1, -1):
            m = surface(y, u, top, s)
            paint(bmesh.ops.create_cone(bm, cap_ends=True, segments=48, radius1=4.3, radius2=4.0, depth=.34, matrix=m), SHADE)
            paint(bmesh.ops.create_cone(bm, cap_ends=True, segments=48, radius1=3.75, radius2=3.75, depth=.38, matrix=m), DARK)
            t = pivot(f"Turret_{len(turrets) + 1:02d}", m.translation)
            t.rotation_euler = m.to_euler()
            b = bmesh.new()
            tube(b, (0, 0, .20), (0, 0, .75), 3.65, 2.7, PALE, 10)
            tube(b, (0, 0, .75), (0, 0, .95), 1.5, 1.2, SHADE, 10)
            tube(b, (0, .45, -1.9), (0, .45, .20), 2.9, 3.1, SHADE, 10)
            for x in (-1.0, 1.0):
                box(b, (x, -1.6, -.55), (1.1, 1.8, .9), SHADE)
                tube(b, (x, -2.4, -.55), (x, -3.45, -.55), .34, .28, BRONZE, 16)
                tube(b, (x, -3.40, -.55), (x, -3.50, -.55), .18, .18, FIELD, 12)
            finish(b, t.name + "_Gun", t)
            n = len(turrets) + 1
            turrets.append((t, m.to_3x3() @ Vector((0, 0, 1))))
            empty(f"Muzzle_{n:02d}", m @ Vector((0, -3.6, .80)), m.to_3x3() @ Vector((0, -1, 0)))
            keep_clear.append((m.translation, 6.5))
for s in (1, -1):
    for x in (2.6, 5.4):                         # launch tubes in the blunt prow
        tube(bm, (s * x, -120.2, .15), (s * x, -117, .15), 1.0, 1.15, SHADE, 28)
        tube(bm, (s * x, -120.3, .15), (s * x, -119, .15), .72, .72, DARK, 28)
        empty(f"Launcher_{(1 if s > 0 else 3) + (x > 4):02d}", (s * x, -120.5, .15))
    for y, u, top in ((-40, .9, True), (54, .9, True), (76, .28, True), (-20, .75, False), (84, .75, False)):
        p = surface(y, u, top, s)
        paint(bmesh.ops.create_uvsphere(bm, u_segments=20, v_segments=10, radius=.95, matrix=p), DARK)
        tube(bm, p.translation, p @ Vector((0, -1.5, .9)), .16, .16, BRONZE, 10)
        keep_clear.append((p.translation, 3))
for y in range(-119, -96, 1):                    # sensor strip under the prow lip
    if y % 3 == 0:
        box(bm, surface(y, .08, False), (1.1, 1.6, .3), DARK)
finish(bm, "WeaponMounts")

# ---------------------------------------------------------------- tractor emitters: one under the bow, one beside each bay
spinners = []
for n, (y, u, s) in enumerate(((-84, .001, 1), (53, .60, 1), (53, .60, -1)), 1):
    m = surface(y, u, False, s)
    b = bmesh.new()
    for r0, r1, z0, z1, c in ((3.0, 2.7, -.3, .5, BRONZE), (2.4, 2.4, -.3, .55, DARK), (.75, .45, .4, 1.3, FIELD)):
        tube(b, m @ Vector((0, 0, z0)), m @ Vector((0, 0, z1)), r0, r1, c, 40)
    finish(b, f"TractorBase_{n:02d}")
    hold = pivot(f"TractorMount_{n:02d}", m @ Vector((0, 0, .75)))
    hold.rotation_euler = m.to_euler()
    b = bmesh.new()
    for k in range(6):
        r = Matrix.Rotation(k * math.pi / 3, 4, "Z")
        box(b, r @ Matrix.Translation((1.5, 0, 0)) @ Matrix.Rotation(.5, 4, "X"), (1.3, .55, .16), PALE)
    spinners.append(finish(b, f"TractorVanes_{n:02d}", hold))
    empty(f"Tractor_{n:02d}", m @ Vector((0, 0, 1.4)), m.to_3x3() @ Vector((0, 0, 1)))
    keep_clear.append((m.translation, 5))

# ---------------------------------------------------------------- access plates, so the calm areas still show scale
bm = bmesh.new()
for _ in range(400):
    y, u, top, s = random.uniform(-104, 90), random.uniform(.06, .60), random.random() < .5, random.choice((1, -1))
    m = surface(y, u, top, s)
    size = random.choice(((2.4, 3.6), (1.6, 1.6), (3.2, 1.8), (1.2, 4.6)))
    if any((m.translation - c).length < r + 1.5 for c, r in keep_clear) or any(abs(y - q) < 3 for q in SEAMS):
        continue
    if abs(u - .301) < .07 or abs(u - .643) < .07 or (top and u > .22 and 43 < y < 97) or (2 < y < 20 and u < .3):
        continue
    box(bm, m, (*size, .16), random.choice((SHADE, PALE, PEARL)))
    box(bm, m @ Matrix.Translation((0, -size[1] / 2 + .3, 0)), (size[0] * .5, .16, .22), DARK)
    keep_clear.append((m.translation, 2.8))
finish(bm, "AccessPlates")

# ---------------------------------------------------------------- crew docking collars, shield nodes
bm = bmesh.new()
for i, s in enumerate((1, -1)):
    x = curve(OUTER, -4)
    tube(bm, (s * (x - 1), -4, 0), (s * (x + .5), -4, 0), 1.2, 1.2, BRONZE, 36)
    tube(bm, (s * x, -4, 0), (s * (x + .6), -4, 0), .8, .8, DARK, 36)
    empty(f"Port_{i + 1:02d}", (s * (x + .6), -4, 0), (s, 0, 0))
    keep_clear.append((Vector((s * x, -4, 0)), 5))
    for y in (-100, -84, -58, -38, -18, 6, 54, 68, 84):
        x = curve(OUTER, y)
        box(bm, (s * (x + .02), y, 0), (.25, 2.6, .8), BRONZE)
        box(bm, (s * (x + .08), y, 0), (.25, 2.0, .42), FIELD)
finish(bm, "PortsAndShieldNodes")

# ---------------------------------------------------------------- the commons: shared living space under armored skylights
bm = bmesh.new()
for s in (1, -1):
    for y in (-32.5, -29.3, -26.1, -22.9, -19.7):
        for u in (.40, .475):
            m = surface(y, u, True, s)
            box(bm, m, (2.1, 2.7, .20), PALE)
            box(bm, m, (1.6, 2.2, .28), LIT)
            box(bm, m, (.14, 2.3, .40), SHADE)
            box(bm, m, (1.7, .14, .40), SHADE)
            keep_clear.append((m.translation, 2.2))
finish(bm, "CommonsSkylights")

# ---------------------------------------------------------------- lifeboats: 26 hatches, 14 places each
bm = bmesh.new()
boats = 0
for s in (1, -1):
    found = 0
    for u in (.56, .74, .20):
        y = -76.0
        while y < 92 and found < 13:
            y += 1
            m = surface(y, u, False, s)
            if any((m.translation - c).length < r + 2.4 for c, r in keep_clear) or any(abs(y - q) < 2.4 for q in SEAMS):
                continue
            if hull(y, u, True).z - hull(y, u, False).z < 7 or ROOM0 - 3 < y < ROOM1 + 3 and abs(m.translation.x) > BACK - 4:
                continue
            for r, h, c in ((1.95, .22, BRONZE), (1.70, .30, PALE), (.42, .38, BLUE)):
                tube(bm, m @ Vector((0, 0, -.1)), m @ Vector((0, 0, h)), r, r, c, 20)
            for k in range(4):
                a = math.pi / 4 + k * math.pi / 2
                tube(bm, m @ Vector((1.3 * math.cos(a), 1.3 * math.sin(a), 0)), m @ Vector((1.3 * math.cos(a), 1.3 * math.sin(a), .40)), .14, .14, DARK, 8)
            found, boats = found + 1, boats + 1
            empty(f"Escape_{boats:02d}", m @ Vector((0, 0, .4)), m.to_3x3() @ Vector((0, 0, 1)))
            keep_clear.append((m.translation, 2.4))
finish(bm, "LifeboatHatches")

# ---------------------------------------------------------------- handrails from the airlocks to places worth exploring
bm = bmesh.new()
grabs = 0
for s in (1, -1):
    for route in (((-14.6, .985), (-14.6, .84), (-50, .84), (-50, .22)),       # forward airlock to the bridge
                  ((-14.6, .93), (10.5, .93)),                                  # forward airlock to the hangar
                  ((79.5, .985), (79.5, .68), (97.5, .68), (97.5, .06))):       # aft airlock to the drive
        pts = []
        for (y0, u0), (y1, u1) in zip(route, route[1:]):
            steps = max(2, round((hull(y1, u1, True) - hull(y0, u0, True)).length / 1.6))
            pts += [(y0 + (y1 - y0) * i / steps, u0 + (u1 - u0) * i / steps) for i in range(steps)]
        pts.append(route[-1])
        prev = None
        for i, (y, u) in enumerate(pts):
            m = surface(y, u, True, s)
            top = m @ Vector((0, 0, .34))
            if any((m.translation - c).length < r - 2.3 for c, r in keep_clear if r > 4.5):
                prev = None
                continue
            tube(bm, m.translation, top, .045, .045, DARK, 6)
            if prev:
                tube(bm, prev, top, .04, .04, BRONZE, 6)
            prev = top
            if i % 5 == 0:
                grabs += 1
                empty(f"Grab_{grabs:02d}", top, m.to_3x3() @ Vector((0, 0, 1)))
            keep_clear.append((m.translation, 1.5))
finish(bm, "Handrails")

COMPLEMENT = 310                                 # see crew-profile.md
section = [sum((hull(y, (k + .5) / 60, True).z - hull(y, (k + .5) / 60, False).z) * (curve(OUTER, y) - curve(INNER, y)) / 60
               for k in range(60)) * 2 for y in range(-119, 121, 2)]
volume = 2 * sum(section)
print(f"hull {volume:,.0f} m3, about {volume / 2:,.0f} pressurized, {volume / 2 / COMPLEMENT:.0f} m3 a person;",
      f"lifeboats {boats} x 14 = {boats * 14} places for {COMPLEMENT};", f"handholds {grabs};", "OK" if boats * 14 >= COMPLEMENT * 1.15 else "FAILS")

# ---------------------------------------------------------------- windows: small, recessed, on level decks
bm = bmesh.new()
count = 0
for top, levels in ((True, (2.6, 4.9, 7.2)), (False, (2.5, 4.4))):
    for level in levels:
        for s in (1, -1):
            y, run = -98.0, 0
            while y < 112:
                y += 1.9
                if run <= 0:
                    run, on = random.randint(3, 9), random.random() < .74
                run -= 1
                if not on or any(abs(y - q) < 1.1 for q in SEAMS) or abs(hull(y, .43, top).z) < level + .5:
                    continue
                lo, hi = .43, 1.0
                for _ in range(24):
                    mid = (lo + hi) / 2
                    lo, hi = (mid, hi) if abs(hull(y, mid, top).z) > level else (lo, mid)
                if abs(lo - .643) < .02 or (top and lo < .65 and 44 < y < 96):
                    continue
                m = surface(y, lo, top, s)
                if any((m.translation - c).length < r for c, r in keep_clear):
                    continue
                box(bm, m, (.72, 1.15, .06), DARK)
                box(bm, m, (.46, .86, .10), LIT if random.random() < .8 else GLASS)
                count += 1
finish(bm, "Windows")
print("windows:", count)

RED, GREEN, WHITE = len(MATS), len(MATS) + 1, len(MATS) + 2
MATS += [material("Port light", (1, .02, .02), glow=3), material("Starboard light", (.02, 1, .10), glow=3), material("Stern light", (1, 1, 1), glow=2)]
bm = bmesh.new()
for s, c in ((1, RED), (-1, GREEN)):             # facing -Y, port is +X
    for y in (-70, 12.0):
        box(bm, (s * (curve(OUTER, y) + .05), y, .75), (.4, .5, .35), c)
    box(bm, (s * 31, 120.2, 4.0), (.5, .4, .35), WHITE)
finish(bm, "RunningLights")


def convex(name, points):
    b = bmesh.new()
    for q in points:
        b.verts.new(q)
    out = bmesh.ops.convex_hull(b, input=b.verts[:])
    bmesh.ops.delete(b, geom=list({g for g in out["geom_interior"] + out["geom_unused"] if isinstance(g, bmesh.types.BMVert)}), context="VERTS")
    ob = finish(b, name)
    ob.display_type, ob.hide_render = "WIRE", True
    helpers.append(ob)


def sample(y0, y1, sides, u1=1.0):
    return [hull(y0 + (y1 - y0) * i / 3, u1 * k / 5, t, s) for i in range(4) for k in range(6) for t in (True, False) for s in sides]


convex("Collision_Bow", sample(-120, -70, (1, -1)))
convex("Collision_Mid", sample(-70, -25, (1, -1)))
def around_lock(name, y0, y1, sides, i):
    a, b = LOCKS[i] - 1.1, LOCKS[i] + LOCK_W + 1.1
    lim = min(lock_rooms[s, i] for s in sides)
    u = max(k / 200 for k in range(201) if max(abs(hull(y, k / 200, True).x) for y in (a, (a + b) / 2, b)) < lim)
    convex(name + "_Fore", sample(y0, a, sides))
    convex(name + "_Lock", sample(a, b, sides, u))
    convex(name + "_Aft", sample(b, y1, sides))


around_lock("Collision_Shoulder", -25, 7, (1, -1), 0)
for s, tag in ((1, "P"), (-1, "S")):
    convex(f"Collision_Arm{tag}_1", sample(7, ROOM0, (s,)))
    convex(f"Collision_Arm{tag}_2", [q for q in sample(ROOM0, ROOM1, (s,)) if abs(q.x) < BACK])
    around_lock(f"Collision_Arm{tag}_3", ROOM1, 80, (s,), 1)
    convex(f"Collision_Arm{tag}_4", sample(80, 120, (s,)))
solid("Collision_Core", (0, 66, 0), (11, 106, 11))


def unwrap(ob, project=True):
    bpy.ops.object.select_all(action="DESELECT")
    ob.hide_set(False)
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    if project:
        bpy.ops.uv.cube_project(cube_size=10)
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.material_slot_remove_unused()


for ob in [o for o in root.children_recursive if o.type == "MESH"]:
    if ob is not kit2 and not ob.name.startswith("SuitOnRack"):
        unwrap(ob, not ob.name.startswith("BayField"))


# ---------------------------------------------------------------- mechanism clips; ship movement is left to the game
def to_track(ob, name, interpolation="BEZIER"):
    ad = ob.animation_data
    act, slot = ad.action, ad.action_slot
    act.name = f"{name}_{ob.name}"
    for fc in act.fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = interpolation
    track = ad.nla_tracks.new()
    track.name = name
    st = track.strips.new(name, 1, act)
    if st.action_slot is None:
        st.action_slot = slot
    ad.action = None


for ob, side, way in movers:
    base = ob.location.copy()
    for t, out, along in ((1, 0, 0), (12, 1.4, 0), (50, 1.4, 9.4)):
        ob.location = base + Vector((side * out, way * along, 0))
        ob.keyframe_insert("location", frame=t)
    to_track(ob, "BayDoor_P_Open" if side > 0 else "BayDoor_S_Open")
for ob, n, out, along in lock_movers:
    base = ob.location.copy()
    for t, o, a in ((1, 0, 0), (10, .30, 0), (32, .30, 2.0)):
        ob.location = base + out * o + along * a
        ob.keyframe_insert("location", frame=t)
    to_track(ob, f"Airlock_{n:02d}_Open")
for ob, n in inner_doors:
    base = ob.location.copy()
    for t, v in ((1, 0), (26, 1.20)):
        ob.location = base + Vector((0, v, 0))
        ob.keyframe_insert("location", frame=t)
    to_track(ob, f"Airlock_{n:02d}_Inner_Open")
for ob, n in turrets:
    base = ob.location.copy()
    for t, h in ((1, 0), (40, 1.35)):
        ob.location = base + n * h
        ob.keyframe_insert("location", frame=t)
    to_track(ob, "Weapons_Deploy")
for ob in spinners:
    for t, a in ((1, 0), (61, math.pi)):         # six vanes, so half a turn loops cleanly
        ob.rotation_euler.z = a
        ob.keyframe_insert("rotation_euler", frame=t)
    to_track(ob, "Tractor_Spin", "LINEAR")
for ob, k in field:
    size = (lambda v: (v, 1, v)) if "Cell" in ob.name else (lambda v: (1, 1, v))
    for t, v in ((1, .8), (6 + k * 5, .8), (14 + k * 5, 1.15), (26 + k * 5, .9), (86, .9), (100, 1.2), (130, 1.2)):
        ob.scale = size(v)
        ob.keyframe_insert("scale", frame=t)
    to_track(ob, "FTL_Charge")
for ob in flames:
    for t, v in ((1, .05), (18, 1.25), (34, 1.0)):
        ob.scale = (.6 + .4 * v, v, .6 + .4 * v)
        ob.keyframe_insert("scale", frame=t)
    to_track(ob, "Drive_Ignite")

bpy.ops.object.select_all(action="DESELECT")
for ob in [root, *root.children_recursive]:
    ob.select_set(True)
bpy.ops.export_scene.gltf(filepath=os.path.join(HERE, "common_resolve.glb"), export_format="GLB", use_selection=True,
                          export_apply=True, export_animations=True, export_animation_mode="NLA_TRACKS")

# ---------------------------------------------------------------- effect models, one file each
def ghost(name, color, alpha, glow):
    m = material(name, color, glow=glow)
    m.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = alpha
    m.surface_render_method = "BLENDED"
    MATS.append(m)
    return len(MATS) - 1


BEAM_HALO, TRACTOR, SHELL, WEB = (ghost("Beam halo", (.02, .12, 1), .28, 2.5), ghost("Tractor field", (.10, .55, 1), .10, 1.0),
                                 ghost("Shield film", (.03, .16, 1), .035, .8), ghost("Shield web", (.05, .25, 1), .30, 1.2))
CORE_LIGHT = len(MATS)
MATS.append(material("Beam core", (.25, .50, 1), glow=6))
os.makedirs(os.path.join(HERE, "effects"), exist_ok=True)
effects = {}


def effect(name, bm, extra=(), parts=()):
    top = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(top)
    ob = finish(bm, name + "_Mesh", top)
    unwrap(ob, not parts)
    for part, mesh in parts:
        unwrap(finish(mesh, part, top, sharp=180), False)
    for label, loc, forward in extra:
        e = pivot(label, loc, top)
        e.rotation_euler = Vector(forward).to_track_quat("-Y", "Z").to_euler()
    bpy.ops.object.select_all(action="DESELECT")
    for o in (top, *top.children):
        o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=os.path.join(HERE, "effects", name + ".glb"), export_format="GLB", use_selection=True,
                              export_apply=True, export_animations=False)
    for o in (top, *top.children):
        o.hide_render = True
    effects[name] = ob


b = bmesh.new()
tube(b, (0, 0, 0), (0, -1, 0), .22, .22, CORE_LIGHT, 16)
tube(b, (0, 0, 0), (0, -1, 0), .55, .55, BEAM_HALO, 24)
effect("beam", b)
b = bmesh.new()                                  # guided torpedo, 4.6 m, fits the 1.44 m tube
tube(b, (0, -1.5, 0), (0, 1.5, 0), .42, .42, PALE, 8)
tube(b, (0, -1.5, 0), (0, -2.3, 0), .42, .16, DARK, 8)
for y in (-1.45, .35, 1.4):
    tube(b, (0, y - .09, 0), (0, y + .09, 0), .47, .47, BRONZE, 8)
tube(b, (0, 1.5, 0), (0, 2.1, 0), .30, .40, SHADE, 16)
tube(b, (0, 2.0, 0), (0, 2.25, 0), .30, .22, FIELD, 16)
for k in range(4):
    r = Matrix.Rotation(k * math.pi / 2 + math.pi / 4, 4, "Y")
    box(b, r @ Matrix.Translation((.42, -.6, 0)), (.10, .9, .16), FIELD)
    box(b, r @ Matrix.Translation((.50, 1.15, 0)), (.26, .55, .07), SHADE)
effect("torpedo", b, [("Exhaust", (0, 2.3, 0), (0, 1, 0))])
b = bmesh.new()
for r0, r1 in ((.05, .30), (.03, .17)):
    tube(b, (0, 0, 0), (0, -1, 0), r0, r1, TRACTOR, 32)
for k in range(5):                               # flat bands, so it never reads as a weapon
    y, r = -.15 - k * .19, .05 + .25 * (.15 + k * .19)
    revolve(b, [(r, y - .012), (r + .008, y), (r, y + .012), (r - .008, y)], [WEB] * 4, seg=32)
effect("tractor_beam", b)
# ---- shield: a skin of energy that follows the hull a few metres out
S0, S1, OUT = -129.5, 138.5, 8.6


def shell_size(y):
    f = 1.0
    if y < -112:
        f = math.sqrt(max(1 - ((-112 - y) / (-112 - S0)) ** 2, 0))
    elif y > 114:
        f = math.sqrt(max(1 - ((y - 114) / (S1 - 114)) ** 2, 0))
    lift = curve(RISE, y) if -66 < y < -12 else 0
    return f * (curve(OUTER, y) + OUT), f * (curve(TOP, y) + lift + 7.0), f * (curve(BOTTOM, y) + 7.0)


def shell_z(x, y, top=True):
    w, t, b = shell_size(y)
    return (t if top else b) * max(1 - min(abs(x) / max(w, 1e-6), 1) ** 2.2, 0) ** .72


AROUND, ALONG = 32, 36
veil, wisps = currents(1024, 1024, 41, 9, .55)
FLOW = energy_material("Shield flow", energy_image("shield_flow", 1024, 1024, .015 + .10 * veil + .34 * wisps), 1.5)
gy, gx = np.meshgrid(np.linspace(-1, 1, 64), np.linspace(0, 1, 256), indexing="ij")
EDGE = energy_material("Shield edge", energy_image("shield_edge", 256, 64, .60 * np.exp(-(np.abs(gy) / .20) ** 1.2) * np.clip((1 - np.abs(gy)) * 4, 0, 1)), 1.6)
b, e = bmesh.new(), bmesh.new()
uvb, uve = b.loops.layers.uv.new("UVMap"), e.loops.layers.uv.new("UVMap")
rows, edge_rows = [], []
for i in range(ALONG + 1):
    t = (1 - math.cos(math.pi * i / ALONG)) / 2
    y = S0 + (S1 - S0) * (.45 * t + .55 * i / ALONG)
    w, _, _ = shell_size(y)
    pts = []
    for k in range(AROUND + 1):
        a = 2 * math.pi * k / AROUND
        x = w * math.cos(a)
        pts.append((x, y, shell_z(x, y, math.sin(a) >= 0) * (1 if math.sin(a) >= 0 else -1)))
    rows.append([b.verts.new(q) for q in pts])
    edge_rows.append([[e.verts.new(Vector(pts[(c + j) % AROUND]) * 1.002) for j in range(-2, 3)] for c in (0, AROUND // 2)])
for i in range(ALONG):
    for k in range(AROUND):
        f = b.faces.new((rows[i][k], rows[i][k + 1], rows[i + 1][k + 1], rows[i + 1][k]))
        f.material_index = FLOW
        for loop, (u, v) in zip(f.loops, ((k, i), (k + 1, i), (k + 1, i + 1), (k, i + 1))):
            loop[uvb].uv = (u / AROUND, v / ALONG)
    for c in (0, 1):
        for j in range(4):
            r0, r1 = edge_rows[i][c], edge_rows[i + 1][c]
            f = e.faces.new((r0[j], r0[j + 1], r1[j + 1], r1[j]))
            f.material_index = EDGE
            for loop, (u, v) in zip(f.loops, ((i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j))):
                loop[uve].uv = (u / ALONG, v / 4)
effect("shield", b, parts=[("ShieldEdge", e)])
effects["shield"].name = "ShieldFlow"
gaps = []
for frame in (1, FRAMES):                        # doors and turrets stowed, then open
    scene.frame_set(frame)
    bpy.context.view_layer.update()
    for o in root.children_recursive:
        if o.type == "MESH" and not o.hide_render:
            for v in o.data.vertices:
                q = o.matrix_world @ v.co
                w, _, _ = shell_size(q.y)
                gaps.append((min(shell_z(q.x, q.y, q.z >= 0) - abs(q.z), (w - abs(q.x)) if abs(q.z) < 2 else 99), o.name, tuple(round(c, 1) for c in q)))
scene.frame_set(1)
top_gap = [shell_z(x, y) - hull(y, u, True).z for y in range(-110, 111, 5) for u in (.3, .5, .7) for x in [hull(y, u, True).x]]
print(f"shield: smallest clearance {min(gaps)[0]:.2f} m at {min(gaps)[1]} {min(gaps)[2]}, typical gap above the hull {np.median(top_gap):.1f} m, largest {max(top_gap):.1f} m", "OK" if min(gaps)[0] > .3 else "FAILS")

# firing lines: nothing solid within 200 m of any muzzle, launcher or tractor
bpy.context.view_layer.update()
from mathutils.bvhtree import BVHTree
hull_ob = bpy.data.objects["Hull"]
tree = BVHTree.FromObject(hull_ob, bpy.context.evaluated_depsgraph_get())
for ob in helpers:
    if ob.name.startswith(("Muzzle_", "Launcher_", "Tractor_", "RCS_", "Main_")):
        d = ob.matrix_world.to_quaternion() @ Vector((0, -1, 0))
        hit = tree.ray_cast(ob.matrix_world.translation + d * .1, d, 200)
        if hit[0]:
            print("LINE BLOCKED", ob.name, f"at {hit[3]:.1f} m")
print("firing and thruster lines checked")

# ---------------------------------------------------------------- presentation scene, not exported
world = bpy.data.worlds.new("Space")
scene.world = world
world.use_nodes = True
nt = world.node_tree
coord, vor, ramp = (nt.nodes.new(k) for k in ("ShaderNodeTexCoord", "ShaderNodeTexVoronoi", "ShaderNodeValToRGB"))
vor.inputs["Scale"].default_value = 130
ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[0].color = .03, (.9, .95, 1, 1)
ramp.color_ramp.elements[1].position, ramp.color_ramp.elements[1].color = .07, (.010, .014, .026, 1)
nt.links.new(coord.outputs["Generated"], vor.inputs["Vector"])
nt.links.new(vor.outputs["Distance"], ramp.inputs["Fac"])
nt.links.new(ramp.outputs["Color"], nt.nodes["Background"].inputs["Color"])
for toward, energy, color, angle in (((-.75, .4, -.62), 2.7, (1, .94, .86), 2), ((.75, -.6, -.25), 1.6, (.5, .72, 1), 4),
                                     ((-.1, .3, 1), .7, (.45, .62, .95), 30), ((.4, .9, -.25), .5, (.75, .85, 1), 30)):
    d = bpy.data.lights.new("Sun", "SUN")
    d.energy, d.color, d.angle = energy, color, math.radians(angle)
    o = bpy.data.objects.new("Sun", d)
    o.rotation_euler = Vector(toward).to_track_quat("-Z", "Y").to_euler()
    bpy.context.collection.objects.link(o)
for s in (1, -1):                                # work lights inside the hangars, for the pictures only
    for x, y in ((28, 22), (28, 40), (35, 31), (40, 20), (40, 42)):
        d = bpy.data.lights.new("Bay", "POINT")
        d.energy, d.color, d.shadow_soft_size = 900, (1, .86, .68), .6
        o = bpy.data.objects.new("Bay", d)
        o.location = (s * x, y, ROOF - 1.6)
        bpy.context.collection.objects.link(o)
q = bpy.data.objects["SuitRack_01"].location
for dx, dy, dz, w in ((.2, 1.4, 1.95, 55), (-1.7, 1.4, 1.95, 55), (-4.3, 1.4, 1.95, 40)):
    d = bpy.data.lights.new("Lock", "POINT")
    d.energy, d.color, d.shadow_soft_size = w, (1, .90, .78), .35
    o = bpy.data.objects.new("Lock", d)
    o.location = q + Vector((dx, dy, dz))
    bpy.context.collection.objects.link(o)
scene.use_nodes = True
ct = scene.node_tree
layers = next((n for n in ct.nodes if n.type == "R_LAYERS"), None) or ct.nodes.new("CompositorNodeRLayers")
comp = next((n for n in ct.nodes if n.type == "COMPOSITE"), None) or ct.nodes.new("CompositorNodeComposite")
glare = ct.nodes.new("CompositorNodeGlare")
glare.glare_type = "BLOOM"
for key, val in (("Threshold", 1.2), ("Strength", .4), ("Size", .45)):
    if key in glare.inputs:
        glare.inputs[key].default_value = val
ct.links.new(layers.outputs["Image"], glare.inputs["Image"])
ct.links.new(glare.outputs["Image"], comp.inputs["Image"])
cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
cam.data.clip_end = 5000
bpy.context.collection.objects.link(cam)
scene.camera = cam
scene.render.engine = "BLENDER_EEVEE_NEXT"
scene.eevee.taa_render_samples = 32
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Medium High Contrast"
scene.render.resolution_x, scene.render.resolution_y = 1600, 900
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "common_resolve.blend"))
crew = []
for k, (color, x, y, z, turn) in enumerate((("plum", 30.0, 39.6, 0, 215), ("slate", 38.6, 21.0, 0, 60), ("moss", 23.3, 27.5, 4.0, 90))):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(HERE, "crew", f"officer_{color}.glb"))
    spot = pivot(f"Crew_{k}", (x, y, FLOOR + z))
    spot.rotation_euler.z = math.radians(turn)
    for o in set(bpy.data.objects) - before - {spot}:
        if o.name.startswith("Icosphere"):
            o.hide_render = True
        if o.parent is None:
            o.parent = spot
        if o.type == "MESH" and o.data.shape_keys:   # a resting face with a slight smile
            o.data.shape_keys.animation_data_clear()
            for key in o.data.shape_keys.key_blocks[1:]:
                key.value = .35 if key.name == "smile" else 0
        if o.animation_data:
            o.animation_data.action = None
            for tr in o.animation_data.nla_tracks:
                tr.mute = tr.name.split(".")[0] != "Idle"
only = os.environ.get("VIEWS", "").split(",") if os.environ.get("VIEWS") else None
for name, loc, target, frame in (("1_hero", (222, -262, 128), (0, -4, 0), FRAMES), ("2_top", (0, 2, 385), None, 1),
                                 ("3_side", (395, 2, 30), (0, 2, 0), 1), ("4_rear", (-180, 322, 128), (0, 14, 0), FRAMES),
                                 ("5_below", (202, -262, -140), (0, -4, 0), FRAMES), ("6_hangar", (118, 6, 17), (38, 31, 0), FRAMES), ("7_hangar_inside", (41.0, 23.0, FLOOR + 3.4), (24, 36.5, FLOOR + 2.6), FRAMES),
                                 ("8_hangar_view_out", (24.6, 18.6, FLOOR + 5.9), (41, 36, FLOOR + 1.6), FRAMES),
                                 ("28_airlock_inside", tuple(q + Vector((-2.35, 2.35, 1.72))), tuple(q + Vector((.55, .55, .95))), FRAMES),
                                 ("29_airlock_inner_door", tuple(q + Vector((1.15, 1.9, 1.66))), tuple(q + Vector((-3.0, 1.15, 1.0))), FRAMES),
                                 ("21_combat", (260, -345, 130), (0, -30, -4), FRAMES)):
    if only and name not in only:
        continue
    cam.data.lens = 20 if "hangar_" in name else 17 if "airlock" in name else 50
    cam.data.clip_start = .1
    if name == "21_combat":
        def show(kind, loc, rot, scale=(1, 1, 1), data=None):
            o = bpy.data.objects.new("Shot", data or effects[kind].data)
            o.location, o.rotation_mode, o.rotation_quaternion, o.scale = loc, "QUATERNION", rot, scale
            o.visible_shadow = False
            bpy.context.collection.objects.link(o)
        show("shield", (0, 0, 0), (1, 0, 0, 0))
        show("shield", (0, 0, 0), (1, 0, 0, 0), data=bpy.data.objects["ShieldEdge"].data)
        bpy.context.view_layer.update()
        for n in (1, 3):
            e = bpy.data.objects[f"Muzzle_{n:02d}"]
            show("beam", e.matrix_world.translation, Vector((.35, -1, .02)).to_track_quat("-Y", "Z"), (1, 400, 1))
        for n, far in ((1, 30), (3, 48)):
            show("torpedo", Vector(bpy.data.objects[f"Launcher_{n:02d}"].location) + Vector((0, -far, 0)), (1, 0, 0, 0))
    scene.frame_set(frame)
    cam.location = loc
    cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler() if target else (0, 0, math.pi / 2)
    scene.render.filepath = os.path.join(HERE, "renders", name + ".png")
    bpy.ops.render.render(write_still=True)

print("BUILD OK triangles, each mesh once:", sum(len(p.vertices) - 2 for d in {o.data for o in root.children_recursive if o.type == "MESH" and not o.name.startswith("Collision") and not any(q.name.startswith("Crew_") for q in [o.parent, getattr(o.parent, "parent", None), getattr(getattr(o.parent, "parent", None), "parent", None)] if q)} for p in d.polygons))
print("all in scene:", sum(len(p.vertices) - 2 for o in root.children_recursive if o.type == "MESH" for p in o.data.polygons))
cols = []
for ob in helpers:
    if ob.name.startswith(("RCS_", "Main_")):
        push = ob.matrix_world.to_quaternion() @ Vector((0, 1, 0))
        cols.append([*push, *(ob.matrix_world.translation.cross(push) / 80)])
A = np.array(cols).T
for axis, label in enumerate(("move X", "move Y", "move Z", "pitch", "roll", "yaw")):
    for sign in (1, -1):
        goal = np.zeros(6)
        goal[axis] = sign * .2
        x, step = np.zeros(A.shape[1]), 1 / np.linalg.norm(A, 2) ** 2
        for _ in range(15000):
            x = np.maximum(x - step * A.T @ (A @ x - goal), 0)
        miss = np.linalg.norm(A @ x - goal) / .2
        print("CONTROL", label, "+" if sign > 0 else "-", "OK" if miss < .02 else f"FAILS {miss:.2f}")
