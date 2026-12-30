"""Builds the Bright Commons, an original flagship for a hopeful human future.

Run:  blender --background --factory-startup --python build_ship.py

Writes bright_commons.blend, bright_commons.glb and renders/*.png next to this
script. Units are metres. The bow points along -Y in Blender, which the glTF
exporter turns into +Z forward, Y up.

Layout, bow to stern: terraced living decks under a glazed garden, an open
frame carrying propellant tanks and radiators, then the engine block.
"""
import math
import os
import random

import bmesh
import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
FRAMES = 150
random.seed(21)

# Decks: name, bow y, aft y, half width, bow curve length, bottom z, top z
DECKS = [
    ("KeelDeck", -58, 25, 7.5, 30, -8.4, -4.9),
    ("ServiceDeck", -76, 27, 12.6, 38, -4.9, -1.5),
    ("MainDeck", -90, 29, 17.0, 48, -1.5, 2.1),
    ("ResidenceDeck", -77, 28, 14.0, 42, 2.1, 5.5),
    ("CommonsDeck", -64, 27, 11.0, 36, 5.5, 8.9),
    ("Bridge", -57, -43, 5.6, 8, 8.9, 12.0),
]
GARDEN = (-40.0, 23.0, 6.6, 5.0, 8.9)        # y start, y end, half width, height, floor z
ENGINES = [(x, z) for z in (-4.4, 4.4) for x in (-9.4, 0, 9.4)]


# ---------------------------------------------------------------- helpers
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


def finish(bm, name, parent, bevel=0.0, smooth_angle=None):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    for m in MATS:
        mesh.materials.append(m)
    ob = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(ob)
    ob.parent = parent
    if smooth_angle:
        for p in mesh.polygons:
            p.use_smooth = True
        mesh.set_sharp_from_angle(angle=math.radians(smooth_angle))
    if bevel:
        mod = ob.modifiers.new("Bevel", "BEVEL")
        mod.width, mod.segments, mod.limit_method = bevel, 2, "ANGLE"
    return ob


def paint(geo, mat):
    for f in {f for v in geo["verts"] for f in v.link_faces}:
        f.material_index = mat


def box(bm, center, size, mat, rot=None):
    m = Matrix.Translation(center) @ (rot or Matrix()) @ Matrix.Diagonal((*size, 1))
    paint(bmesh.ops.create_cube(bm, size=1, matrix=m), mat)


def beam(bm, a, b, thick, mat):
    a, b = Vector(a), Vector(b)
    m = (b - a).to_track_quat("Z", "Y").to_matrix().to_4x4()
    m.translation = (a + b) / 2
    paint(bmesh.ops.create_cube(bm, size=1, matrix=m @ Matrix.Diagonal((thick, thick, (b - a).length, 1))), mat)


def ball(bm, center, r, mat, seg=32, scale=(1, 1, 1)):
    paint(bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=seg // 2, radius=r,
                                    matrix=Matrix.Translation(center) @ Matrix.Diagonal((*scale, 1))), mat)


def tube(bm, a, b, r, mat, seg=24):
    a, b = Vector(a), Vector(b)
    m = (b - a).to_track_quat("Z", "Y").to_matrix().to_4x4()
    m.translation = (a + b) / 2
    paint(bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r, depth=(b - a).length, matrix=m), mat)


def revolve(bm, profile, mats, center, seg=48):
    """Closed (radius, y) profile turned around an axis parallel to Y."""
    c = Vector(center)
    rings = [[bm.verts.new(c + Vector((r * math.cos(a), y, r * math.sin(a)))) for r, y in profile]
             for a in (2 * math.pi * s / seg for s in range(seg))]
    n = len(profile)
    for s in range(seg):
        for k in range(n):
            f = bm.faces.new((rings[s][k], rings[s][(k + 1) % n], rings[(s + 1) % seg][(k + 1) % n], rings[(s + 1) % seg][k]))
            f.material_index = mats[k]


def half_width(deck, y):
    _, a, b, w, nose, _, _ = deck
    s = min(max((y - a) / nose, 0), 1)
    f = math.sin(math.acos(1 - s)) ** 1.25 if s > 0 else 0
    aft = max((y - (b - 34)) / 34, 0)
    return w * f * (1 - (.13 * aft * aft if nose > 10 else 0))


def outline(deck, step=1.3):
    """Evenly spaced points around a deck plan, with outward normals and an is-aft-edge flag."""
    _, a, b, w, nose, _, _ = deck
    side = [Vector((0, a))]
    for i in range(1, 161):
        y = a + nose * (1 - math.cos(math.pi / 2 * i / 160))
        side.append(Vector((half_width(deck, y), y)))
    for i in range(1, 61):
        y = a + nose + (b - a - nose) * i / 60
        side.append(Vector((half_width(deck, y), y)))
    lengths = [0]
    for p, q in zip(side, side[1:]):
        lengths.append(lengths[-1] + (q - p).length)
    count = round(lengths[-1] / step)
    pts, j = [], 0
    for i in range(count + 1):
        d = lengths[-1] * i / count
        while j < len(side) - 2 and lengths[j + 1] < d:
            j += 1
        pts.append(side[j].lerp(side[j + 1], (d - lengths[j]) / max(lengths[j + 1] - lengths[j], 1e-9)))
    end = pts[-1].x
    n = max(round(2 * end / step), 2)
    back = [Vector((end - 2 * end * i / n, b)) for i in range(1, n)]
    loop = pts + back + [Vector((-p.x, p.y)) for p in reversed(pts[1:])]
    aft = [False] * (len(pts) - 1) + [True] * n + [False] * (len(pts) - 1)
    normals = []
    for i, p in enumerate(loop):
        t = (loop[(i + 1) % len(loop)] - loop[i - 1]).normalized()
        normals.append(Vector((t.y, -t.x)))
    return loop, normals, aft


# ---------------------------------------------------------------- scene and materials
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.fps = 30
scene.frame_start, scene.frame_end = 1, FRAMES
MATS = [material("Hull warm white", (.68, .65, .59), .1, .42), material("Hull pale grey", (.50, .51, .51), .2, .45),
        material("Sky blue", (.075, .27, .50), .15, .40), material("Soft gold", (.60, .40, .17), .9, .32),
        material("Dark fittings", (.03, .035, .042), .4, .55), material("Tinted glass", (.02, .045, .07), .2, .08),
        material("Lit windows", (1.0, .68, .36), glow=1.7), material("Garden glass", (.62, .82, .90), 0, .05, alpha=.16),
        material("Planting", (.060, .17, .045), 0, .85), material("Garden paths", (.42, .34, .24), 0, .85),
        material("Drive light", (.06, .36, 1.0), glow=3.2)]
WHITE, GREY, BLUE, GOLD, DARK, GLASS, LIT, CLEAR, LEAF, PATH, DRIVE = range(11)

root = bpy.data.objects.new("BrightCommons", None)
bpy.context.collection.objects.link(root)

# ---------------------------------------------------------------- living decks
for deck in DECKS:
    name, a, b, w, nose, z0, z1 = deck
    loop, normals, aft = outline(deck, 1.3 if name != "Bridge" else 1.0)
    upper = z0 >= -2
    if upper:                                # full-height glazing under a shading eave
        profile = [(z0, -.10), (z0 + .55, .0), (z0 + .65, -.45), (z1 - .75, -.45), (z1 - .60, .05), (z1 - .32, .18),
                   (z1 - .06, .18), (z1, .02)]
        bands = [WHITE, GREY, "window", WHITE, WHITE, GOLD, WHITE]
    else:                                    # service decks: solid hull with a small porthole band
        profile = [(z0, -1.5), (z0 + .9, -.35), (z0 + 1.45, -.05), (z0 + 1.50, -.18), (z0 + 2.15, -.18),
                   (z0 + 2.20, .05), (z1, .15)]
        bands = [GREY, WHITE, WHITE, "port", WHITE, WHITE]
    if name == "MainDeck":
        bands[0] = BLUE
        profile[1] = (z0 + .75, .05)
    bm = bmesh.new()
    rings = [[bm.verts.new((p.x + n.x * g, p.y + n.y * g, z)) for p, n in zip(loop, normals)] for z, g in profile]
    N = len(loop)
    for r, band in enumerate(bands):
        lit = "lit"
        for i in range(N):
            f = bm.faces.new((rings[r][i], rings[r][(i + 1) % N], rings[r + 1][(i + 1) % N], rings[r + 1][i]))
            if band == "window":
                if i % 4 == 0:
                    lit = random.choices(("lit", "dark", "solid"), (.42, .20, .38))[0]
                f.material_index = WHITE if aft[i] or lit == "solid" else LIT if lit == "lit" else GLASS
            elif band == "port":
                f.material_index = WHITE if aft[i] or i % 3 == 0 else LIT if random.random() < .5 else GLASS
            else:
                f.material_index = band
    bm.faces.new(rings[-1]).material_index = WHITE
    bm.faces.new(rings[0]).material_index = GREY
    if upper:                                # window posts, one per bay
        for i in range(N):
            if aft[i] or aft[i - 1]:
                continue
            p, n = loop[i], normals[i]
            rot = Matrix.Rotation(math.atan2(n.y, n.x), 4, "Z")
            thick = .26 if i % 4 == 0 else .09
            box(bm, (p.x - n.x * .30, p.y - n.y * .30, (z0 + z1) / 2), (.34, thick, z1 - z0 - 1.25), WHITE, rot)
    finish(bm, name, root)

# deck-top equipment: solar panels and skylights along the setbacks
bm = bmesh.new()
for lower, upper_deck in ((DECKS[2], DECKS[3]), (DECKS[3], DECKS[4])):
    z = lower[6]
    y = -34.0
    while y < 22:
        mid = (half_width(lower, y) + half_width(upper_deck, y)) / 2 + .1
        room = half_width(lower, y) - half_width(upper_deck, y)
        for sx in (-1, 1):
            box(bm, (sx * mid, y, z + .10), (room * .55, 4.4, .16), DARK)
            for d in (-1.1, 0, 1.1):
                box(bm, (sx * mid, y + d, z + .12), (room * .55, .07, .16), GREY)
            box(bm, (sx * mid, y, z + .05), (room * .62, 4.7, .14), GREY)
        y += 6.2
finish(bm, "SolarStrips", root)

# pressure frames: ribs that tie the decks together into one structure
bm = bmesh.new()
for y in (-46, -34, -22, -10, 2, 26):
    for sx in (-1, 1):
        pts = []
        for d in (DECKS[1], DECKS[2], DECKS[3], DECKS[4]):
            pts += [Vector((sx * (half_width(d, y) + .28), y, d[5])), Vector((sx * (half_width(d, y) + .28), y, d[6] + .1))]
        for q, r in zip(pts, pts[1:]):
            beam(bm, q, r, .62, WHITE)
finish(bm, "PressureFrames", root)

# ---------------------------------------------------------------- hangar: a real, open bay facing the bow
HX, HY0, HY1, HZ0, HZ1 = 8.0, -26.0, 4.0, -16.6, -8.9
bm = bmesh.new()
cy, cz, ly, lz = (HY0 + HY1) / 2, (HZ0 + HZ1) / 2, HY1 - HY0, HZ1 - HZ0
box(bm, (0, cy, HZ0 - .3), (2 * HX + 1.2, ly, .6), WHITE)
box(bm, (0, cy, HZ1 + .35), (2 * HX + 1.2, ly, .7), WHITE)
box(bm, (0, HY1 + .3, cz), (2 * HX + 1.2, .6, lz + 1.2), WHITE)
for sx in (-1, 1):
    box(bm, (sx * (HX + .3), cy, cz), (.6, ly, lz), WHITE)
    box(bm, (sx * (HX + .3), HY0 + .4, cz), (1.0, .8, lz + 1.4), BLUE)
    box(bm, (sx * (HX - .08), cy, HZ1 - 1.0), (.16, ly - 3, .22), LIT)
    box(bm, (sx * 5.6, cy, HZ0 + .02), (.18, ly - 1, .04), GOLD)
    box(bm, (sx * (HX - .1), HY1 - 5, HZ0 + 1.15), (.2, 1.5, 2.3), GREY)
    for y in range(int(HY0) + 4, int(HY1), 5):
        box(bm, (sx * (HX - .12), y, cz), (.24, .4, lz), GREY)
        box(bm, (sx * (HX + .7), y, cz), (.3, .5, lz + .8), GREY)
for z in (HZ0 - .3, HZ1 + .35):
    box(bm, (0, HY0 + .3, z), (2 * HX + 2.0, .9, 1.0), BLUE)
    box(bm, (0, HY0 - .55, z), (4 * HX + 1.2, .5, .45), GREY)     # door tracks
for y in range(int(HY0) + 2, int(HY1) - 2, 3):
    box(bm, (0, y, HZ0 + .02), (.25, 1.6, .04), GOLD)
for y in range(int(HY0) + 3, int(HY1), 5):
    for x in (-4, 0, 4):
        box(bm, (x, y, HZ1 - .06), (2.6, .5, .14), LIT)
wedge = [bm.verts.new(v) for v in ((-HX - .6, HY1 + .6, HZ0 - .6), (HX + .6, HY1 + .6, HZ0 - .6), (HX + .6, HY1 + .6, HZ1 + .7),
                                   (-HX - .6, HY1 + .6, HZ1 + .7), (-HX + 1.5, HY1 + 17, HZ1 + .7), (HX - 1.5, HY1 + 17, HZ1 + .7))]
for ids, m in (((0, 1, 2, 3), WHITE), ((0, 1, 5, 4), WHITE), ((3, 2, 5, 4), WHITE), ((1, 2, 5), WHITE), ((0, 3, 4), WHITE)):
    bm.faces.new([wedge[q] for q in ids]).material_index = m
box(bm, (0, HY1 - .06, cz + 1.4), (7, .14, 1.4), GLASS)           # control room window
finish(bm, "Hangar", root)
doors = []
for sx, label in ((-1, "Port"), (1, "Starboard")):
    ob = bpy.data.objects.new(f"BayDoor_{label}", None)
    ob.location = (sx * HX / 2, HY0 - .42, cz)
    ob.parent = root
    bpy.context.collection.objects.link(ob)
    bm = bmesh.new()
    box(bm, (0, 0, 0), (HX - .04, .28, lz + .3), GREY)
    for k in range(4):
        box(bm, (0, -.17, -lz / 2 + .95 + k * 1.93), (HX - .6, .10, 1.55), WHITE)
    box(bm, (-sx * (HX / 2 - .2), -.20, 0), (.28, .14, lz), GOLD)
    finish(bm, f"BayDoorLeaf_{label}", ob)
    doors.append((ob, sx))

helpers = []


def empty(name, loc, heading=0.0):
    """Docking data: -Y is the docking vehicle's forward, +Z its up."""
    ob = bpy.data.objects.new(name, None)
    ob.location, ob.rotation_euler = loc, (0, 0, math.radians(heading))
    ob.parent = root
    bpy.context.collection.objects.link(ob)
    helpers.append(ob)


def helper_box(name, center, size, parent=None):
    bm = bmesh.new()
    box(bm, center, size, GREY)
    ob = finish(bm, name, parent or root)
    ob.display_type, ob.hide_render = "WIRE", True
    helpers.append(ob)


for name, y in (("Dock_01_Rest", -9.0), ("Dock_01_Approach", -58.0), ("Dock_01_Hold", -130.0)):
    empty(name, (0, y, HZ0 + 2.2 if y > -100 else HZ0 - 4), 180)
helper_box("Trigger_01", (0, cy + 3, cz), (2 * HX - 1, ly - 8, lz - .6))
helper_box("Collision_BayFloor", (0, cy, HZ0 - .3), (2 * HX + 1.2, ly, .6))
helper_box("Collision_BayRoof", (0, cy, HZ1 + .35), (2 * HX + 1.2, ly, .7))
helper_box("Collision_BayBack", (0, HY1 + .3, cz), (2 * HX + 1.2, .6, lz + 1.2))
for ob, sx in doors:
    label = "Port" if sx < 0 else "Starboard"
    helper_box(f"Collision_BayWall_{label}", (sx * (HX + .4), cy, cz), (.9, ly, lz))
    helper_box(f"Collision_BayDoor_{label}", (0, 0, 0), (HX, .4, lz + .3), ob)
helper_box("Collision_LivingDecksAft", (0, -11, 1), (34.5, 80, 22))
helper_box("Collision_LivingDecksBow", (0, -70.5, 0), (26, 40, 11))
helper_box("Collision_TanksAndFrame", (0, 45, 0), (29, 37, 11.5))
helper_box("Collision_EngineBlock", (0, 74, 0), (31, 25, 19))
sx = 1
for i, sx in enumerate((-1, 1)):
    x = sx * (half_width(DECKS[2], 14) + 1.45)
    empty(f"Port_{i + 1:02d}", (x, 14, .3), 90 * sx)

# ---------------------------------------------------------------- garden under glass
y0, y1, gw, gh, gz = GARDEN
bm = bmesh.new()
box(bm, (0, (y0 + y1) / 2, gz + .10), (gw * 2 + .8, y1 - y0 + .8, .30), WHITE)
for sx in (-1, 1):
    box(bm, (sx * 3.7, (y0 + y1) / 2, gz + .30), (4.6, y1 - y0 - 1.6, .22), LEAF)
box(bm, (0, (y0 + y1) / 2, gz + .27), (2.4, y1 - y0 - 1.6, .10), PATH)
for y in range(int(y0) + 8, int(y1) - 4, 12):
    box(bm, (0, y, gz + .29), (11.4, 2.0, .10), PATH)
y = y0 + 3.0
while y < y1 - 2.5:
    for sx in (-1, 1):
        if random.random() < .86:
            x, h = sx * random.uniform(2.6, 4.4), random.uniform(1.2, 1.9)
            yy = y + random.uniform(-.6, .6)
            tube(bm, (x, yy, gz + .3), (x, yy, gz + .4 + h), .10, PATH, 6)
            for _ in range(3):
                r = random.uniform(.55, .85)
                q = (x + random.uniform(-.45, .45), yy + random.uniform(-.5, .5), gz + .6 + h + random.uniform(-.2, .35))
                paint(bmesh.ops.create_icosphere(bm, subdivisions=2, radius=r, matrix=Matrix.Translation(q)), LEAF)
    y += 2.7
finish(bm, "Garden", root, smooth_angle=50)


def arch(y, grow=0.0, n=16):
    return [Vector((math.cos(math.pi * i / n) * (gw + grow), y, gz + .25 + math.sin(math.pi * i / n) * (gh + grow)))
            for i in range(n + 1)]


bm = bmesh.new()
rows = [[bm.verts.new(p) for p in arch(y0 + (y1 - y0) * k / 21)] for k in range(22)]
for p, q in zip(rows, rows[1:]):
    for i in range(16):
        bm.faces.new((p[i], p[i + 1], q[i + 1], q[i])).material_index = CLEAR
bm.faces.new(rows[0]).material_index = CLEAR
bm.faces.new(rows[-1]).material_index = CLEAR
finish(bm, "GardenGlass", root, smooth_angle=40)
bm = bmesh.new()
for k in range(22):
    pts = arch(y0 + (y1 - y0) * k / 21, .05)
    for p, q in zip(pts, pts[1:]):
        beam(bm, p, q, .24 if k in (0, 21) else .15, WHITE)
for i in (0, 4, 8, 12, 16):
    beam(bm, arch(y0, .05)[i], arch(y1, .05)[i], .17, GOLD if i == 8 else WHITE)
finish(bm, "GardenFrame", root)

# ---------------------------------------------------------------- open frame, tanks, transfer tunnel
FY0, FY1 = 26.5, 63.0
bm = bmesh.new()
corners = [(4.0, 4.6), (-4.0, 4.6), (-4.0, -4.6), (4.0, -4.6)]
for x, z in corners:
    beam(bm, (x, FY0, z), (x, FY1, z), .60, WHITE)
bays = 6
for i in range(bays + 1):
    y = FY0 + 1.2 + (FY1 - FY0 - 2.4) * i / bays
    for k in range(4):
        (xa, za), (xb, zb) = corners[k], corners[(k + 1) % 4]
        beam(bm, (xa, y, za), (xb, y, zb), .36, WHITE)
        if i < bays:
            yn = FY0 + 1.2 + (FY1 - FY0 - 2.4) * (i + 1) / bays
            beam(bm, (xa, y, za), (xb, yn, zb), .22, GREY)
tube(bm, (0, FY0, 0), (0, FY1, 0), 1.7, GREY, 32)
for y in range(30, 62, 5):
    tube(bm, (0, y - .25, 0), (0, y + .25, 0), 1.9, GOLD, 32)
finish(bm, "CentralFrame", root, smooth_angle=30)

bm = bmesh.new()
for y in (33.5, 44.5, 55.5):
    for sx in (-1, 1):
        c = Vector((sx * 9.5, y, 0))
        ball(bm, c, 4.7, WHITE, 40)
        revolve(bm, [(4.66, -.32), (4.86, -.32), (4.86, .32), (4.66, .32)], [GOLD] * 4, c, 48)
        for dz in (-1, 1):
            beam(bm, (sx * 4.0, y - 2.2, dz * 4.4), c + Vector((-sx * 1.6, -1.6, dz * 3.95)), .34, GREY)
            beam(bm, (sx * 4.0, y + 2.2, dz * 4.4), c + Vector((-sx * 1.6, 1.6, dz * 3.95)), .34, GREY)
        tube(bm, (sx * 1.5, y, 0), (sx * 5.0, y, 0), .38, GOLD, 16)
finish(bm, "PropellantTanks", root, smooth_angle=35)

# ---------------------------------------------------------------- engine block
bm = bmesh.new()


def slab(y, w, h, c):
    return [Vector((x, y, z)) for x, z in ((w - c, -h), (w, -h + c), (w, h - c), (w - c, h), (-w + c, h), (-w, h - c),
                                          (-w, -h + c), (-w + c, -h))]


stations = [(62.0, 9.0, 5.6, 2.2, GREY), (64.0, 14.6, 8.9, 3.0, WHITE), (67.6, 15.2, 9.3, 3.0, DARK),
            (67.9, 15.0, 9.1, 3.0, DARK), (68.3, 15.2, 9.3, 3.0, BLUE), (69.8, 15.2, 9.3, 3.0, WHITE),
            (74.5, 15.0, 9.1, 3.0, GOLD), (75.2, 14.2, 8.5, 2.8, DARK)]
rings = [[bm.verts.new(p) for p in slab(y, w, h, c)] for y, w, h, c, _ in stations]
for (p, q), st in zip(zip(rings, rings[1:]), stations):
    for k in range(8):
        bm.faces.new((p[k], p[(k + 1) % 8], q[(k + 1) % 8], q[k])).material_index = st[4]
bm.faces.new(rings[0]).material_index = GREY
bm.faces.new(rings[-1]).material_index = DARK
for sx in (-1, 1):                           # service hatches and vents on the block's flanks
    for z in (-3.6, 0, 3.6):
        box(bm, (sx * 15.15, 72.0, z), (.22, 2.6, 2.4), GREY)
        for k in range(4):
            box(bm, (sx * 15.27, 71.2 + k * .55, z), (.10, .28, 1.9), DARK)
for sz in (-1, 1):
    for x in (-8, 0, 8):
        box(bm, (x, 72.0, sz * 9.2), (4.4, 2.4, .22), GREY)
        box(bm, (x, 72.0, sz * 9.3), (3.6, 1.7, .16), DARK)
finish(bm, "EngineBlock", root, bevel=.06)

bm = bmesh.new()
for x, z in ENGINES:
    outer = [(1.5, 75.0), (2.2, 75.0), (2.35, 76.6), (2.0, 77.4), (2.55, 79.6), (3.25, 82.4), (3.75, 85.6), (3.78, 86.1)]
    inner = [(3.62, 86.1), (3.55, 85.4), (3.05, 82.4), (2.35, 79.6), (1.75, 77.6), (1.4, 77.2)]
    mats = [GREY, GOLD, GREY, WHITE, WHITE, WHITE, GOLD, GOLD, DARK, DARK, DARK, DARK, DARK, GREY]
    revolve(bm, outer + inner, mats, (x, 0, z), 48)
    for k in range(8):                       # actuator struts holding each nozzle
        a = math.pi / 4 * k + math.pi / 8
        d = Vector((math.cos(a), 0, math.sin(a)))
        beam(bm, Vector((x, 75.1, z)) + d * 3.1, Vector((x, 79.2, z)) + d * 2.55, .20, GOLD)
finish(bm, "Nozzles", root, smooth_angle=35)

glows = []
for i, (x, z) in enumerate(ENGINES):
    bm = bmesh.new()
    paint(bmesh.ops.create_cone(bm, cap_ends=True, segments=40, radius1=2.0, radius2=1.1, depth=10.0,
                                matrix=Matrix.Translation((0, 5.0, 0)) @ Matrix.Rotation(-math.pi / 2, 4, "X")), DRIVE)
    ob = finish(bm, f"DriveLight_{i + 1}", root, smooth_angle=40)
    ob.location = (x, 77.6, z)
    glows.append(ob)

# ---------------------------------------------------------------- radiators on hinged booms
radiators = []
for sx, label in ((-1, "Port"), (1, "Starboard")):
    hinge = bpy.data.objects.new(f"RadiatorHinge_{label}", None)
    hinge.location = (sx * 4.4, 0, 5.4)
    hinge.parent = root
    bpy.context.collection.objects.link(hinge)
    bm = bmesh.new()
    for y in (32, 44.5, 57):
        beam(bm, (0, y, 0), (sx * 27.5, y, 0), .42, WHITE)
    for k in range(4):
        x = sx * (6.4 + k * 6.0)
        for y in (38.25, 50.75):
            box(bm, (x, y, 0), (5.6, 11.6, .14), GREY)
            for d in range(-4, 5, 2):
                box(bm, (x, y + d * 1.15, 0), (5.5, .14, .26), GOLD if d == 0 else WHITE)
    tube(bm, (0, 31, 0), (0, 58, 0), .42, GOLD, 16)
    finish(bm, f"Radiator_{label}", hinge)
    radiators.append((hinge, sx))
bm = bmesh.new()
for sx in (-1, 1):
    for y in (31.2, 38.2, 51, 57.8):
        box(bm, (sx * 4.2, y, 5.0), (1.1, .7, 1.2), DARK)
finish(bm, "RadiatorBearings", root)

# ---------------------------------------------------------------- docking, hangar, thrusters, sensors
bm = bmesh.new()
main = DECKS[2]
for sx in (-1, 1):
    x = sx * (half_width(main, 14) + .15)
    box(bm, (x, 14, .3), (1.0, 5.2, 3.0), WHITE)
    for r, d, m in ((1.35, 1.1, GOLD), (1.05, 1.3, DARK)):
        tube(bm, (x, 14, .3), (x + sx * d, 14, .3), r, m, 32)
thrusters = []


def rcs(center, dirs):
    """Thruster block; each direction is where the exhaust goes."""
    c = Vector(center)
    box(bm, c, (1.7, 1.7, 1.5), WHITE)
    for d in map(Vector, dirs):
        tube(bm, c, c + d * 1.15, .40, GREY, 16)
        tube(bm, c + d * 1.0, c + d * 1.25, .32, DARK, 16)
        thrusters.append((c + d * 1.25, d))


for sx in (-1, 1):
    rcs((sx * (half_width(DECKS[2], -68) + .5), -68, .3), ((sx, 0, 0), (0, 0, 1), (0, 0, -1), (0, -1, 0)))
    rcs((sx * (half_width(DECKS[2], 24) + .5), 24, .3), ((0, 0, 1), (0, 0, -1)))
    for sz in (-1, 1):
        rcs((sx * 14.6, 65.4, sz * 8.4), ((sx, 0, 0), (0, 0, sz), (0, -1, 0)))
for x, h in ((-3.2, 4.2), (3.2, 5.4)):       # antenna masts behind the bridge
    beam(bm, (x, -44.4, 11.8), (x, -44.4, 11.8 + h), .16, GREY)
    for k in (.6, .85):
        beam(bm, (x - 1.1 * k, -44.4, 11.8 + h * k), (x + 1.1 * k, -44.4, 11.8 + h * k), .09, GOLD)
finish(bm, "PortsAndThrusters", root, smooth_angle=30)


def nozzle_empty(name, loc, d):
    empty(name, loc)
    helpers[-1].rotation_euler = Vector(d).to_track_quat("-Y", "Z").to_euler()


for n, (loc, d) in enumerate(thrusters):
    nozzle_empty(f"RCS_{n + 1:02d}", loc, d)
for n, (x, z) in enumerate(ENGINES):
    nozzle_empty(f"Main_{n + 1:02d}", (x, 86.1, z), (0, 1, 0))

# ---------------------------------------------------------------- faster-than-light drive: twin field-coil banks
FTL0, FTL1, COILS = 28.6, 61.0, 11
bm = bmesh.new()
coil_lights = []
pitch = (FTL1 - FTL0) / COILS
for sz in (-1, 1):
    zc = sz * 8.3
    for x in (-2.6, 2.6):                    # cradle carrying the bank on the central frame
        beam(bm, (x, FTL0, sz * 5.2), (x, FTL1, sz * 5.2), .55, DARK)
    for k in range(COILS + 1):
        y = FTL0 + k * pitch
        big = k in (0, COILS)
        hw, hh = (3.5, 2.9) if big else (3.25, 2.6)
        for x, z, w, h in ((0, hh - .4, 2 * hw, .8), (0, -hh + .4, 2 * hw, .8), (hw - .4, 0, .8, 2 * hh), (-hw + .4, 0, .8, 2 * hh)):
            box(bm, (x, y, zc + z), (w, 1.5 if big else 1.0, h), WHITE if big else GREY)
        if big:
            box(bm, (0, y, zc), (2 * hw - 1.4, 1.2, 2 * hh - 1.4), DARK)
        else:
            box(bm, (0, y, zc + sz * (hh + .05)), (2.4, 1.1, .22), GOLD)
    for x in (-2.2, 0, 2.2):                 # power feeds along the outer face
        beam(bm, (x, FTL0, zc + sz * 2.72), (x, FTL1, zc + sz * 2.72), .20, GOLD)
    nozzle_empty(f"FTL_{1 if sz > 0 else 2:02d}", (0, FTL1, zc), (0, 1, 0))
finish(bm, "FTLCoilBanks", root, bevel=.05)
for sz, label in ((1, "Dorsal"), (-1, "Ventral")):
    for k in range(COILS):
        bm = bmesh.new()
        box(bm, (0, 0, 0), (5.3, pitch - 1.05, 4.1), DRIVE)
        ob = finish(bm, f"FTLLight_{label}_{k + 1:02d}", root)
        ob.location = (0, FTL0 + (k + .5) * pitch, sz * 8.3)
        coil_lights.append((ob, k))

sensor = bpy.data.objects.new("SensorHead", None)
sensor.location = (0, -50, 12.0)
sensor.parent = root
bpy.context.collection.objects.link(sensor)
bm = bmesh.new()
tube(bm, (0, 0, 0), (0, 0, .7), 1.5, GREY, 32)
tube(bm, (0, 0, .7), (0, 0, 1.0), 1.1, GOLD, 32)
box(bm, (0, 0, 1.7), (4.4, .7, 1.3), WHITE)
box(bm, (0, -.38, 1.7), (4.0, .12, 1.0), GLASS)
finish(bm, "SensorBar", sensor, smooth_angle=30)

# ---------------------------------------------------------------- UVs, unused slots
for ob in [o for o in root.children_recursive if o.type == "MESH"]:
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.cube_project(cube_size=8.0)
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.material_slot_remove_unused()


# ---------------------------------------------------------------- animation
def to_track(ob, name, interpolation="BEZIER"):
    ad = ob.animation_data
    act, slot = ad.action, ad.action_slot
    act.name = f"{name}_{ob.name}"
    for fc in act.fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = interpolation
    track = ad.nla_tracks.new()
    track.name = name                        # same-named tracks export as one clip
    st = track.strips.new(name, 1, act)
    if st.action_slot is None:
        st.action_slot = slot
    ad.action = None


for t, turn in ((1, 0), (FRAMES + 1, 2 * math.pi)):
    sensor.rotation_euler = (0, 0, turn)
    sensor.keyframe_insert("rotation_euler", index=2, frame=t)
to_track(sensor, "SensorTurn", "LINEAR")
for hinge, sx in radiators:
    for t, deg in ((1, 82), (61, 0)):
        hinge.rotation_euler = (0, -sx * math.radians(deg), 0)
        hinge.keyframe_insert("rotation_euler", index=1, frame=t)
    to_track(hinge, "Radiators_Deploy")
for ob, sx in doors:
    for t, k in ((1, 0), (46, 1)):
        ob.location.x = sx * (HX / 2 + k * (HX + .1))
        ob.keyframe_insert("location", index=0, frame=t)
    to_track(ob, "BayDoor_Open")
for ob, k in coil_lights:                    # charge runs bow to stern, then every coil holds at full width
    for t, v in ((1, .62), (4 + k * 4, .62), (12 + k * 4, 1.12), (22 + k * 4, .80), (78, .80), (92, 1.22), (120, 1.22)):
        ob.scale = (v, 1, v)
        ob.keyframe_insert("scale", frame=t)
    to_track(ob, "FTL_Charge")
for i, ob in enumerate(glows):
    start = 5 + (i % 3) * 10
    for t, k in ((1, .04), (start, .04), (start + 14, 1.3), (start + 26, 1.0)):
        ob.scale = (.35 + .65 * k, k, .35 + .65 * k)
        ob.keyframe_insert("scale", frame=t)
    to_track(ob, "Drive_Ignite")

# ---------------------------------------------------------------- export
bpy.ops.object.select_all(action="DESELECT")
for ob in [root, *root.children_recursive]:
    ob.select_set(True)
scene.frame_end = FRAMES + 1
bpy.ops.export_scene.gltf(filepath=os.path.join(HERE, "bright_commons.glb"), export_format="GLB", use_selection=True,
                          export_apply=True, export_animations=True, export_animation_mode="NLA_TRACKS")
scene.frame_end = FRAMES

# ---------------------------------------------------------------- presentation scene, not exported
world = bpy.data.worlds.new("Space")
scene.world = world
world.use_nodes = True
nt = world.node_tree
coord, vor = nt.nodes.new("ShaderNodeTexCoord"), nt.nodes.new("ShaderNodeTexVoronoi")
ramp = nt.nodes.new("ShaderNodeValToRGB")
vor.inputs["Scale"].default_value = 130
ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[0].color = .03, (.9, .95, 1, 1)
ramp.color_ramp.elements[1].position, ramp.color_ramp.elements[1].color = .07, (.012, .017, .032, 1)
nt.links.new(coord.outputs["Generated"], vor.inputs["Vector"])
nt.links.new(vor.outputs["Distance"], ramp.inputs["Fac"])
nt.links.new(ramp.outputs["Color"], nt.nodes["Background"].inputs["Color"])


def sun(toward, energy, color, angle=2):
    d = bpy.data.lights.new("Sun", "SUN")
    d.energy, d.color, d.angle = energy, color, math.radians(angle)
    o = bpy.data.objects.new("Sun", d)
    o.rotation_euler = Vector(toward).to_track_quat("-Z", "Y").to_euler()
    bpy.context.collection.objects.link(o)


sun((-.75, .45, -.60), 3.6, (1, .94, .85))
sun((.75, -.6, -.3), 1.3, (.55, .75, 1))
sun((-.1, .3, 1), .7, (.5, .68, .95), 30)
sun((.3, .9, -.2), .5, (.8, .87, 1), 30)

scene.use_nodes = True
ct = scene.node_tree
layers = next((n for n in ct.nodes if n.type == "R_LAYERS"), None) or ct.nodes.new("CompositorNodeRLayers")
comp = next((n for n in ct.nodes if n.type == "COMPOSITE"), None) or ct.nodes.new("CompositorNodeComposite")
glare = ct.nodes.new("CompositorNodeGlare")
glare.glare_type = "BLOOM"
for key, val in (("Threshold", 1.2), ("Strength", .35), ("Size", .4)):
    if key in glare.inputs:
        glare.inputs[key].default_value = val
ct.links.new(layers.outputs["Image"], glare.inputs["Image"])
ct.links.new(glare.outputs["Image"], comp.inputs["Image"])

cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
cam.data.clip_end = 4000
bpy.context.collection.objects.link(cam)
scene.camera = cam
scene.render.engine = "BLENDER_EEVEE_NEXT"
scene.eevee.taa_render_samples = 48
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Medium High Contrast"
scene.render.resolution_x, scene.render.resolution_y = 1600, 900
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "bright_commons.blend"))
scene.frame_set(FRAMES)
for name, loc, target, lens in (("1_hero", (150, -168, 74), (0, -6, -2), 50), ("2_top", (0, 0, 270), (0, 0, 0), 50),
                                ("3_side", (260, 0, 14), (0, 0, 0), 50), ("4_rear", (-120, 205, 66), (0, 8, 0), 50),
                                ("5_below", (130, -170, -90), (0, -4, -2), 50), ("6_garden", (34, -62, 36), (0, -22, 7), 45), ("7_hangar", (17, -62, -9), (0, -20, -11.5), 38)):
    cam.location, cam.data.lens = loc, lens
    cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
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

# ---------------------------------------------------------------- maneuvering check
import numpy as np

columns = []
for ob in helpers:
    if ob.name.startswith(("RCS_", "Main_")):
        push = -(ob.matrix_world.to_quaternion() @ Vector((0, -1, 0)))
        at = ob.matrix_world.translation
        columns.append([*push, *(at.cross(push) / 60)])
A = np.array(columns).T
for axis, label in enumerate(("move X", "move Y", "move Z", "pitch X", "roll Y", "yaw Z")):
    for sign in (1, -1):
        goal = np.zeros(6)
        goal[axis] = sign * .2
        x, step = np.zeros(A.shape[1]), 1 / np.linalg.norm(A, 2) ** 2
        for _ in range(20000):
            x = np.maximum(x - step * A.T @ (A @ x - goal), 0)
        miss = np.linalg.norm(A @ x - goal) / .2
        print("CONTROL", label, "+" if sign > 0 else "-", "OK" if miss < .02 else f"FAILS ({miss:.2f})")
