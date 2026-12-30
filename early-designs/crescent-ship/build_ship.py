"""Builds the Halcyon Arc, an original crescent-hulled exploration ship.

Run:  blender --background --factory-startup --python build_ship.py [-- --movie]

Writes halcyon_arc.blend, halcyon_arc.glb and renders/ next to this script.
Units are metres. The bow points along -Y in Blender, which the glTF exporter
turns into +Z forward, Y up.
"""
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
MOVIE = "--movie" in sys.argv
FRAMES = 120
random.seed(11)

# Crescent centreline, bow to starboard tip: x, y, z, half chord, half thickness
HALF = [
    (0.0, -27.0, 0.0, 8.6, 2.30),
    (8.5, -25.8, 0.0, 7.6, 2.20),
    (16.0, -21.5, -0.1, 6.0, 1.95),
    (21.5, -14.0, -0.3, 4.5, 1.70),
    (24.4, -4.0, -0.6, 3.4, 1.45),
    (25.2, 7.0, -0.9, 2.6, 1.20),
    (24.8, 18.0, -1.2, 1.8, 0.90),
    (23.6, 28.0, -1.5, 0.7, 0.40),
]
NODES = [(-x, y, z, c, t) for x, y, z, c, t in reversed(HALF[1:])] + HALF

# Cross-section, outer edge over the top to the inner edge and back underneath
SECTION = [(1.0, .20), (.93, .42), (.80, .64), (.64, .81), (.52, .89), (.51, .85), (.42, .88), (.41, .94),
           (.22, .99), (0, 1.0), (-.25, .95), (-.5, .80), (-.72, .58), (-.9, .30), (-1, 0),
           (-.92, -.22), (-.7, -.42), (-.4, -.56), (0, -.62), (.4, -.58), (.7, -.46), (.9, -.32), (1, -.20),
           (.95, -.16), (.95, .16)]

# Spine stations: y, half width, half height, centre height
SPINE = [(-32, .5, .15, 1.75), (-29, 2.1, .75, 1.75), (-23, 3.3, 1.7, 1.25), (-13, 3.4, 2.4, .55), (0, 2.9, 2.5, .1),
         (13, 2.6, 2.3, 0), (25, 2.9, 2.35, 0), (33, 2.7, 1.9, .05), (38, 2.1, 1.35, .1)]


def catmull(p0, p1, p2, p3, u):
    return [0.5 * (2 * b + (c - a) * u + (2 * a - 5 * b + 4 * c - d) * u * u + (3 * b - a - 3 * c + d) * u ** 3)
            for a, b, c, d in zip(p0, p1, p2, p3)]


def smooth(a, b, x):
    x = min(max((x - a) / (b - a), 0), 1)
    return x * x * (3 - 2 * x)


# ---------------------------------------------------------------- crescent maths
def curve(s):
    """s runs from -1 (port tip) through 0 (bow) to 1 (starboard tip)."""
    f = (min(max(s, -1), 1) + 1) / 2 * (len(NODES) - 1)
    i = min(int(f), len(NODES) - 2)
    ext = lambda k: NODES[min(max(k, 0), len(NODES) - 1)]
    return catmull(ext(i - 1), ext(i), ext(i + 1), ext(i + 2), f - i)


def frame(s):
    x, y, z, chord, thick = curve(s)
    a, b = curve(s - .004), curve(s + .004)
    tan = Vector((b[0] - a[0], b[1] - a[1], 0)).normalized()
    return Vector((x, y, z)), Vector((tan.y, -tan.x, 0)), tan, chord, thick


def lip(s):
    return .20 + .22 * smooth(.40, .58, abs(s))


def shaped(s, a, b):
    """Opens the outer edge channel wider along the arms."""
    if a < 0:
        return b
    k = lip(s)
    if abs(b) < .2:
        return b * (k / .2) * .96
    return k + (b - .2) * (1 - k) / .8 if b > 0 else -k + (b + .2) * (.62 - k) / .42


def arc_point(s, a, b, scale=1.0):
    c, out, _, chord, thick = frame(s)
    return c + out * (a * chord * scale) + Vector((0, 0, shaped(s, a, b) * thick * scale))


def top_b(a):
    pts = SECTION[:15]
    for (a0, b0), (a1, b1) in zip(pts, pts[1:]):
        if a1 <= a <= a0:
            return b0 + (b1 - b0) * (a0 - a) / max(a0 - a1, 1e-6)
    return 0


def arc_top_frame(s, a):
    p = arc_point(s, a, top_b(a))
    along = (arc_point(s + .003, a, top_b(a)) - arc_point(s - .003, a, top_b(a))).normalized()
    across = (arc_point(s, a + .02, top_b(a + .02)) - arc_point(s, a - .02, top_b(a - .02))).normalized()
    n = across.cross(along).normalized()
    across = along.cross(n)
    return Matrix.Translation(p) @ Matrix((across, along, n)).transposed().to_4x4()


# ---------------------------------------------------------------- spine maths
def spine_section(y):
    i = 0
    while i < len(SPINE) - 2 and y > SPINE[i + 1][0]:
        i += 1
    ext = lambda k: SPINE[min(max(k, 0), len(SPINE) - 1)]
    u = (y - SPINE[i][0]) / (SPINE[i + 1][0] - SPINE[i][0])
    return catmull(ext(i - 1), ext(i), ext(i + 1), ext(i + 2), u)[1:]


def spine_point(y, ang, scale=1.0):
    w, h, z = spine_section(min(max(y, SPINE[0][0]), SPINE[-1][0]))
    c, s = math.cos(ang), math.sin(ang)
    e = 2 / 2.7
    return Vector((math.copysign(abs(c) ** e, c) * w * scale, y, z + math.copysign(abs(s) ** e, s) * h * scale))


def spine_frame(y, ang):
    p = spine_point(y, ang)
    aft = (spine_point(y + .05, ang) - spine_point(y - .05, ang)).normalized()
    around = (spine_point(y, ang + .02) - spine_point(y, ang - .02)).normalized()
    n = around.cross(aft).normalized()
    if n.dot(p - Vector((0, y, spine_section(y)[2]))) < 0:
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


def finish(bm, name, mats, parent, smooth_shade=True, bevel=0.0):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    for m in mats:
        mesh.materials.append(m)
    ob = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(ob)
    ob.parent = parent
    if bevel:
        mod = ob.modifiers.new("Bevel", "BEVEL")
        mod.width, mod.segments, mod.limit_method = bevel, 2, "ANGLE"
    if smooth_shade:
        for p in mesh.polygons:
            p.use_smooth = True
        ob.modifiers.new("Edge split", "EDGE_SPLIT").split_angle = math.radians(32)
    return ob


def add_box(bm, matrix, size, mat=0):
    geo = bmesh.ops.create_cube(bm, size=1, matrix=matrix @ Matrix.Diagonal((*size, 1)))
    for f in {f for v in geo["verts"] for f in v.link_faces}:
        f.material_index = mat


def strip(bm, frames, half, height, mat=0):
    """Continuous raised rib through a list of surface frames."""
    loops = [[bm.verts.new(fr @ Vector(c)) for c in ((-half, 0, -.08), (half, 0, -.08), (half, 0, height), (-half, 0, height))]
             for fr in frames]
    for a, b in zip(loops, loops[1:]):
        for k in range(4):
            bm.faces.new((a[k], a[(k + 1) % 4], b[(k + 1) % 4], b[k])).material_index = mat
    for end in (loops[0], loops[-1]):
        bm.faces.new(end).material_index = mat


def with_seams(stops, seams, half, depth):
    """Adds a narrow recessed groove at every seam position."""
    out = {p: 1.0 for p in stops if all(abs(p - s) > half * 2.2 for s in seams)}
    for s in seams:
        for off, sc in ((-half, 1), (-half * .6, depth), (half * .6, depth), (half, 1)):
            out[s + off] = sc
    return sorted(out.items())


# ---------------------------------------------------------------- scene
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.fps = 30
scene.frame_start, scene.frame_end = 1, FRAMES

PEARL = material("Pearl plating", (0.62, 0.64, 0.65), 0.25, 0.36)
PEARL_B = material("Pearl plating cool", (0.48, 0.52, 0.55), 0.3, 0.40)
PEARL_C = material("Pearl plating warm", (0.66, 0.63, 0.58), 0.25, 0.33)
BRONZE = material("Soft bronze", (0.50, 0.29, 0.14), 0.95, 0.30)
DARK = material("Seams", (0.02, 0.025, 0.03), 0.5, 0.55)
GLASS = material("Observation glass", (0.012, 0.025, 0.04), 0.3, 0.05)
WINDOW = material("Cabin light", (1.0, 0.60, 0.25), glow=2.5)
CHANNEL = material("Drive channel", (0.01, 0.34, 0.28), glow=1.2)
DRIVE = material("Drive light", (0.02, 0.80, 0.55), glow=1.9)
MATS = [PEARL, PEARL_B, PEARL_C, BRONZE, DARK, GLASS, CHANNEL, WINDOW, DRIVE]

root = bpy.data.objects.new("HalcyonArc", None)
bpy.context.collection.objects.link(root)

# ---- crescent hull
SEAMS = [m * s for m in (-1, 1) for s in (.07, .16, .25, .34, .43, .52, .64, .76, .88)]
stops = with_seams([i / 90 - 1 for i in range(181)], SEAMS, .0028, .984)
bm = bmesh.new()
loops = [[bm.verts.new(arc_point(s, a, b, sc)) for a, b in SECTION] for s, sc in stops]
shade = {(c, k): random.choice((0, 0, 0, 1, 2)) for c in range(20) for k in range(8)}
N = len(SECTION)
for i in range(len(loops) - 1):
    (s0, c0), (s1, c1) = stops[i], stops[i + 1]
    mid = abs(s0 + s1) / 2
    course = sum((s0 + s1) / 2 > s for s in SEAMS)
    for k in range(N):
        f = bm.faces.new((loops[i][k], loops[i][(k + 1) % N], loops[i + 1][(k + 1) % N], loops[i + 1][k]))
        if k == 23:
            m = 5 if mid < .43 else 6 if mid > .52 else 4
        elif k == 5:
            m = 6 if mid > .52 else 4
        elif k in (4, 6, 22, 24):
            m = 4
        elif c0 < 1 or c1 < 1:
            m = 4
        elif k in (0, 21) or (k == 13 and mid < .9):
            m = 3
        elif .43 < mid < .52:
            m = 3
        else:
            m = shade[(course, k // 3 % 8)]
        f.material_index = m
for end in (loops[0], loops[-1]):
    bm.faces.new(end).material_index = 3
finish(bm, "CrescentHull", MATS, root)

# ---- spine
YSEAMS = [-19, -11, -3, 5, 13, 21, 29]
stops = with_seams([-32 + i * 70 / 90 for i in range(91)], YSEAMS, .13, .975)
SIDES = 56
bm = bmesh.new()
loops = [[bm.verts.new(spine_point(y, 2 * math.pi * k / SIDES, sc)) for k in range(SIDES)] for y, sc in stops]
for i in range(len(loops) - 1):
    (y0, c0), (y1, c1) = stops[i], stops[i + 1]
    y = (y0 + y1) / 2
    course = sum(y > s for s in YSEAMS)
    for k in range(SIDES):
        deg = 360 * (k + .5) / SIDES
        f = bm.faces.new((loops[i][k], loops[i][(k + 1) % SIDES], loops[i + 1][(k + 1) % SIDES], loops[i + 1][k]))
        if -28.5 < y < -12 and 58 < deg < 122:
            m = 5
        elif c0 < 1 or c1 < 1:
            m = 4
        elif 29 < y < 34:
            m = 3
        else:
            m = shade[(course, k // 7)]
        f.material_index = m
for end in (loops[0], loops[-1]):
    bm.faces.new(end).material_index = 4
finish(bm, "Spine", MATS, root)

# ---- trim, ribs, windows
bm = bmesh.new()
for deg in (57, 90, 123):
    strip(bm, [spine_frame(-28.8 + j * 17 / 40, math.radians(deg)) for j in range(41)], .07, .09)
for y in range(-27, -11, 2):
    strip(bm, [spine_frame(y, math.radians(57 + j * 5.5)) @ Matrix.Rotation(math.pi / 2, 4, "Z") for j in range(13)], .05, .08)
for i in range(-33, 34):                       # mullions of the bow observation deck
    s = i * .0125
    c, out, tan, chord, thick = frame(s)
    m = Matrix((out, tan, Vector((0, 0, 1)))).transposed().to_4x4()
    m.translation = c + out * chord * .965
    add_box(bm, m, (.36, .09, thick * .40), 0)
finish(bm, "Trim", [BRONZE], root, smooth_shade=False)

bm = bmesh.new()


def window(fr, length, height):
    add_box(bm, fr, (height + .1, length + .1, .05), 0)
    add_box(bm, fr, (height, length, .08), 1 if random.random() < .72 else 2)


for a in (.72, .30, -.42, -.62):               # decks following the crescent
    for sign in (-1, 1):
        s = .02 if a > 0 else .13
        while s < .42:
            if all(abs(s - q) > .008 for q in SEAMS) and random.random() < .82 and not (a < .5 and s < .13):
                window(arc_top_frame(sign * s, a), .55, .20)
            step = (arc_point(s + .002, a, top_b(a)) - arc_point(s, a, top_b(a))).length / .002
            s += .95 / step
for deg in (24, 4, -18):                       # decks along the spine
    for side in (0, 1):
        y = -9.5
        while y < 28:
            if all(abs(y - q) > .6 for q in YSEAMS) and random.random() < .8:
                window(spine_frame(y, math.radians(180 - deg if side else deg)), .55, .20)
            y += .95
finish(bm, "Windows", [DARK, WINDOW, GLASS], root, smooth_shade=False)

# ---- roof modules along the spine
bm = bmesh.new()
for y in (-7, 1, 9, 17, 25):
    fr = spine_frame(y, math.pi / 2)
    add_box(bm, fr, (1.7, 4.2, .26), 0)
    add_box(bm, fr, (1.1, 3.4, .44), 1)
    for d in (-1, 0, 1):
        add_box(bm, fr @ Matrix.Translation((0, d, 0)), (.8, .5, .54), 2)
finish(bm, "RoofModules", [PEARL_B, BRONZE, DARK], root, smooth_shade=False, bevel=.05)

# ---- stern engine: three stacked light slots in a bronze frame
bm = bmesh.new()
z = SPINE[-1][3]
add_box(bm, Matrix.Translation((0, 38.1, z)), (4.3, 1.4, 2.5), 0)
for dz in (-.72, 0, .72):
    add_box(bm, Matrix.Translation((0, 38.65, z + dz)), (3.7, .5, .50), 1)
    add_box(bm, Matrix.Translation((0, 38.70, z + dz)), (3.4, .5, .26), 2)
finish(bm, "SternEngine", [BRONZE, DARK, DRIVE], root, smooth_shade=False, bevel=.06)

# ---- ventral survey array: a slowly turning ring under the bow
array = bpy.data.objects.new("SurveyArray", None)
array.location = (0, -26, -1.55)
array.parent = root
bpy.context.collection.objects.link(array)
bm = bmesh.new()
for r, h, m in ((3.3, .5, 0), (2.9, .75, 1), (1.5, 1.0, 0), (1.1, 1.15, 2)):
    geo = bmesh.ops.create_cone(bm, cap_ends=True, segments=64, radius1=r * .94, radius2=r, depth=h)
    for f in {f for v in geo["verts"] for f in v.link_faces}:
        f.material_index = m
for i in range(12):
    rot = Matrix.Rotation(2 * math.pi * i / 12, 4, "Z")
    add_box(bm, rot @ Matrix.Translation((2.2, 0, -.40)), (.9, .22, .12), 0 if i % 3 else 3)
finish(bm, "ArrayRing", [BRONZE, DARK, GLASS, CHANNEL], array)

# ---- working structure: braces, radiators, ports, thrusters, antennas
def beam(bm, a, b, thick, mat=0):
    a, b = Vector(a), Vector(b)
    m = (b - a).to_track_quat("Z", "Y").to_matrix().to_4x4()
    m.translation = (a + b) / 2
    add_box(bm, m, (thick, thick, (b - a).length), mat)


def truss(bm, a, b, width, bays, mat=0):
    """Square lattice girder with four chords, frames and diagonals."""
    a, b = Vector(a), Vector(b)
    side = (b - a).cross(Vector((0, 0, 1))).normalized() * width / 2
    up = Vector((0, 0, width / 2))
    corners = [side + up, -side + up, -side - up, side - up]
    for c in corners:
        beam(bm, a + c, b + c, .20, mat)
    for i in range(bays + 1):
        q = a.lerp(b, i / bays)
        for k in range(4):
            beam(bm, q + corners[k], q + corners[(k + 1) % 4], .12, mat)
            if i < bays:
                n = a.lerp(b, (i + 1) / bays)
                beam(bm, q + corners[k], n + corners[(k + 1) % 4], .09, mat)


bm = bmesh.new()
for sx in (-1, 1):
    for y0, y1, s in ((-8, -5, .55), (4, 9, .72)):       # carry the arms' thrust into the spine
        w, h, z = spine_section(y0)
        c, out, tan, chord, thick = frame(sx * s)
        inner = c - out * chord * .82
        truss(bm, (sx * (w - .3), y0, z), inner, 1.15, 8, 0)
        add_box(bm, Matrix.Translation((sx * (w + .02), y0, z)), (.35, 2.3, 1.9), 1)
        m = Matrix((out, tan, Vector((0, 0, 1)))).transposed().to_4x4()
        m.translation = inner
        add_box(bm, m, (.8, 2.2, min(1.5, thick * 1.3)), 1)
finish(bm, "ArmBraces", [BRONZE, PEARL_B], root, smooth_shade=False)

bm = bmesh.new()
for sx in (-1, 1):                                        # heat radiators on fixed booms, aft
    w, h, z = spine_section(22)
    for y in (15.5, 21.5, 27.5):
        beam(bm, (sx * (w - .3), y, z), (sx * 11.2, y, z), .26, 1)
        add_box(bm, Matrix.Translation((sx * (w + .1), y, z)), (.5, 1.1, 1.1), 1)
        for x in (4.9, 7.2, 9.5):
            add_box(bm, Matrix.Translation((sx * x, y, z)), (2.05, 5.0, .10), 0)
            for d in (-1.6, -.8, .8, 1.6):
                add_box(bm, Matrix.Translation((sx * x, y + d, z)), (1.95, .07, .20), 2)
finish(bm, "Radiators", [PEARL_B, BRONZE, DARK], root, smooth_shade=False)

bm = bmesh.new()
for ang, y in ((0, -13.6), (math.pi, -13.6), (-math.pi / 2, -4), (-math.pi / 2, 12)):   # docking ports
    fr = spine_frame(y, ang)
    for r, depth, m in ((1.45, .5, 0), (1.15, .8, 1), (.85, .86, 2)):
        geo = bmesh.ops.create_cone(bm, cap_ends=True, segments=32, radius1=r, radius2=r, depth=depth, matrix=fr)
        for f in {f for v in geo["verts"] for f in v.link_faces}:
            f.material_index = m
    for k in range(4):
        rot = fr @ Matrix.Rotation(math.pi / 2 * k + math.pi / 4, 4, "Z") @ Matrix.Translation((1.28, 0, .42))
        add_box(bm, rot, (.22, .34, .22), 1)
finish(bm, "DockingPorts", [PEARL_B, BRONZE, DARK], root)

bm = bmesh.new()


def thruster_block(fr):
    add_box(bm, fr, (1.0, 1.0, .5), 0)
    for ax, ay in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        rot = Matrix.Rotation(math.pi / 2, 4, "Y") if ax else Matrix.Rotation(math.pi / 2, 4, "X")
        geo = bmesh.ops.create_cone(bm, cap_ends=True, segments=16, radius1=.17, radius2=.17, depth=.26,
                                    matrix=fr @ Matrix.Translation((ax * .58, ay * .58, .1)) @ rot)
        for f in {f for v in geo["verts"] for f in v.link_faces}:
            f.material_index = 1


for sx in (-1, 1):
    for s in (.20, .47, .84):
        thruster_block(arc_top_frame(sx * s, .10))
    thruster_block(spine_frame(31.5, math.radians(90 + sx * 48)))
    thruster_block(spine_frame(31.5, math.radians(-90 + sx * 48)))
finish(bm, "AttitudeThrusters", [PEARL_C, DARK], root, smooth_shade=False)

bm = bmesh.new()
for y, height in ((-10, 3.4), (5, 2.4), (21, 4.2)):       # antenna masts between the roof modules
    base = spine_frame(y, math.pi / 2).translation
    add_box(bm, Matrix.Translation(base), (.7, .7, .5), 0)
    beam(bm, base, base + Vector((0, 0, height)), .14, 1)
    for k, half in ((.55, .9), (.75, .65), (.95, .4)):
        q = base + Vector((0, 0, height * k))
        beam(bm, q - Vector((half, 0, 0)), q + Vector((half, 0, 0)), .07, 1)
z = SPINE[-1][3]
for sx in (-1, 1):                                        # engine mount: longerons from spine to engine block
    for sz in (-1, 1):
        beam(bm, (sx * 2.45, 32.5, z + sz * 1.0), (sx * 2.05, 38.6, z + sz * 1.0), .32, 1)
finish(bm, "MastsAndEngineMount", [PEARL_B, BRONZE], root, smooth_shade=False)

# ---- drive light bars: separate objects so a jump is plain transform animation
bar_mesh = bpy.data.meshes.new("DriveBar")
bm = bmesh.new()
bmesh.ops.create_cube(bm, size=1)
bm.to_mesh(bar_mesh)
bm.free()
bar_mesh.materials.append(DRIVE)
bars = []
COUNT = 16
for sign, label in ((-1, "Port"), (1, "Stbd")):
    for i in range(COUNT):
        s = sign * (.535 + i * .0265)
        c, out, tan, chord, thick = frame(s)
        m = Matrix((out, tan, Vector((0, 0, 1)))).transposed().to_4x4()
        m.translation = c + out * chord * .955
        ob = bpy.data.objects.new(f"DriveBar_{label}_{i + 1:02d}", bar_mesh)
        ob.matrix_world = m
        ob.parent = root
        length = (frame(s + .0095)[0] - frame(s - .0095)[0]).length
        full = 2 * lip(s) * thick
        ob["rest"] = (min(.12, chord * .08), length, full * .30)
        ob["surge"] = (min(.12, chord * .08) * 3.5, length * 1.3, full * .92)
        ob.scale = ob["rest"]
        bpy.context.collection.objects.link(ob)
        bars.append((ob, i))

# ---------------------------------------------------------------- UVs
for ob in [o for o in root.children_recursive if o.type == "MESH"]:
    if ob.data.uv_layers:
        continue
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=.003)
    bpy.ops.object.mode_set(mode="OBJECT")


# ---------------------------------------------------------------- animation
def to_track(ob, name, interpolation):
    ad = ob.animation_data
    act = ad.action
    act.name = f"{name}_{ob.name}"
    for fc in act.fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = interpolation
    slot = ad.action_slot
    track = ad.nla_tracks.new()
    track.name = name                      # same-named tracks export as one clip
    st = track.strips.new(name, 1, act)
    if st.action_slot is None:
        st.action_slot = slot
    ad.action = None


for ob, i in bars:                         # a wave of light, bow to stern, twice then hold
    rest, surge = Vector(ob["rest"]), Vector(ob["surge"])
    keys = [(1, 0)]
    for start, peak in ((8, .55), (36, .75)):
        t = start + i * 1.4
        keys += [(t, 0), (t + 5, peak), (t + 13, 0)]
    keys += [(68 + i * .5, 0), (76 + i * .5, 1), (96, 1), (112, 0), (FRAMES, 0)]
    for t, k in keys:
        ob.scale = rest.lerp(surge, k)
        ob.keyframe_insert("scale", frame=t)
    to_track(ob, "JumpSurge", "BEZIER")
for t, turn in ((1, 0), (FRAMES + 1, math.pi / 2)):   # 12 spokes, every 3rd lit: 90 degrees loops
    array.rotation_euler = (0, 0, turn)
    array.keyframe_insert("rotation_euler", index=2, frame=t)
to_track(array, "ArrayTurn", "LINEAR")

# ---------------------------------------------------------------- export
bpy.ops.object.select_all(action="DESELECT")
for ob in [root, *root.children_recursive]:
    ob.select_set(True)
scene.frame_end = FRAMES + 1
bpy.ops.export_scene.gltf(filepath=os.path.join(HERE, "halcyon_arc.glb"), export_format="GLB", use_selection=True,
                          export_apply=True, export_animations=True, export_animation_mode="NLA_TRACKS")
scene.frame_end = FRAMES

# ---------------------------------------------------------------- presentation scene, not exported
world = bpy.data.worlds.new("Space")
scene.world = world
world.use_nodes = True
nt = world.node_tree
bg = nt.nodes["Background"]
coord = nt.nodes.new("ShaderNodeTexCoord")
vor = nt.nodes.new("ShaderNodeTexVoronoi")
vor.inputs["Scale"].default_value = 130
ramp = nt.nodes.new("ShaderNodeValToRGB")
ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[0].color = .03, (.9, .95, 1, 1)
ramp.color_ramp.elements[1].position, ramp.color_ramp.elements[1].color = .075, (.010, .014, .026, 1)
nt.links.new(coord.outputs["Generated"], vor.inputs["Vector"])
nt.links.new(vor.outputs["Distance"], ramp.inputs["Fac"])
nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])


def sun(name, toward, energy, color, angle=2):
    d = bpy.data.lights.new(name, "SUN")
    d.energy, d.color, d.angle = energy, color, math.radians(angle)
    o = bpy.data.objects.new(name, d)
    o.rotation_euler = Vector(toward).to_track_quat("-Z", "Y").to_euler()
    bpy.context.collection.objects.link(o)


sun("Key", (-.75, .35, -.62), 3.6, (1, .95, .88))
sun("Rim", (.7, -.75, -.25), 1.6, (.55, .75, 1))
sun("Bounce", (-.1, .3, 1), .55, (.45, .65, .9), 30)
sun("Fill", (.4, .8, -.2), .35, (.7, .8, 1), 30)

bpy.ops.mesh.primitive_uv_sphere_add(segments=128, ring_count=64, radius=430, location=(-620, 700, -430))
planet = bpy.context.object
planet.name = "Backdrop planet"
bpy.ops.object.shade_smooth()
pm = material("Planet", (.05, .12, .2), 0, .8)
noise = pm.node_tree.nodes.new("ShaderNodeTexNoise")
noise.inputs["Scale"].default_value, noise.inputs["Detail"].default_value = 2.6, 12
noise.inputs["Distortion"].default_value = 1.1
pr = pm.node_tree.nodes.new("ShaderNodeValToRGB")
pr.color_ramp.elements[0].position, pr.color_ramp.elements[0].color = .42, (.02, .07, .14, 1)
pr.color_ramp.elements[1].position, pr.color_ramp.elements[1].color = .66, (.42, .40, .40, 1)
tc = pm.node_tree.nodes.new("ShaderNodeTexCoord")
pm.node_tree.links.new(tc.outputs["Generated"], noise.inputs["Vector"])
pm.node_tree.links.new(noise.outputs["Fac"], pr.inputs["Fac"])
pm.node_tree.links.new(pr.outputs["Color"], pm.node_tree.nodes["Principled BSDF"].inputs["Base Color"])
planet.data.materials.append(pm)

scene.use_nodes = True
ct = scene.node_tree
layers = next(n for n in ct.nodes if n.type == "R_LAYERS") if any(n.type == "R_LAYERS" for n in ct.nodes) else ct.nodes.new("CompositorNodeRLayers")
comp = next((n for n in ct.nodes if n.type == "COMPOSITE"), None) or ct.nodes.new("CompositorNodeComposite")
glare = ct.nodes.new("CompositorNodeGlare")
glare.glare_type = "BLOOM"
for key, val in (("Threshold", 1.1), ("Strength", .45), ("Size", .45)):
    if key in glare.inputs:
        glare.inputs[key].default_value = val
ct.links.new(layers.outputs["Image"], glare.inputs["Image"])
ct.links.new(glare.outputs["Image"], comp.inputs["Image"])

cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
cam.data.lens, cam.data.clip_end = 50, 4000
bpy.context.collection.objects.link(cam)
scene.camera = cam
scene.render.engine = "BLENDER_EEVEE_NEXT"
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Medium High Contrast"


def aim(loc, target=(0, 0, -1)):
    cam.location = loc
    cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()


aim((58, -74, 30))
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "halcyon_arc.blend"))
if MOVIE:
    for f, deg in ((1, -62), (FRAMES, -28)):
        a = math.radians(deg)
        aim((116 * math.cos(a), 116 * math.sin(a), 42))
        cam.keyframe_insert("location", frame=f)
        cam.keyframe_insert("rotation_euler", frame=f)
    scene.render.resolution_x, scene.render.resolution_y = 1280, 720
    scene.eevee.taa_render_samples = 24
    scene.render.image_settings.file_format = "FFMPEG"
    scene.render.ffmpeg.format = "MPEG4"
    scene.render.ffmpeg.codec = "H264"
    scene.render.ffmpeg.constant_rate_factor = "HIGH"
    scene.render.filepath = os.path.join(HERE, "renders", "jump_surge.mp4")
    bpy.ops.render.render(animation=True)
else:
    scene.render.resolution_x, scene.render.resolution_y = 1600, 900
    for name, loc, f in (("1_hero", (72, -84, 44), 1), ("2_top", (0, 1, 158), 1), ("3_side", (124, 0, 10), 1),
                         ("4_rear", (-72, 92, 46), 86), ("5_below", (66, -84, -48), 1)):
        scene.frame_set(f)
        aim(loc)
        if name == "2_top":
            cam.rotation_euler = (0, 0, math.pi / 2)
        scene.render.filepath = os.path.join(HERE, "renders", name + ".png")
        bpy.ops.render.render(write_still=True)

deps = bpy.context.evaluated_depsgraph_get()
tris = 0
for ob in root.children_recursive:
    if ob.type == "MESH":
        me = ob.evaluated_get(deps).to_mesh()
        me.calc_loop_triangles()
        tris += len(me.loop_triangles)
print("BUILD OK triangles:", tris)
