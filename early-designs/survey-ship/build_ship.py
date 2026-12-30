"""Builds the Wayfarer's Lantern, an original small survey ship.

Run:  blender --background --factory-startup --python build_ship.py

Writes wayfarers_lantern.blend, wayfarers_lantern.glb and renders/*.png next to
this script. Units are metres. The nose points along -Y in Blender, which the
glTF exporter turns into +Z forward, Y up.
"""
import math
import os
import random

import bmesh
import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
LENGTH = 34.0
RING_T = 0.52          # where the ring drive sits along the hull, 0 nose to 1 tail
RING_RADIUS = 7.2
LOOP_FRAMES = 120
random.seed(7)

# Hull stations: t, half width, half height, centre height
STATIONS = [
    (0.000, 0.25, 0.18, -0.55),
    (0.015, 0.95, 0.70, -0.50),
    (0.050, 1.75, 1.30, -0.38),
    (0.110, 2.50, 1.90, -0.20),
    (0.200, 3.10, 2.45, 0.00),
    (0.320, 3.35, 2.75, 0.10),
    (0.450, 3.15, 2.65, 0.12),
    (0.600, 2.55, 2.20, 0.20),
    (0.740, 1.80, 1.60, 0.42),
    (0.860, 1.15, 1.05, 0.72),
    (0.950, 0.80, 0.75, 0.95),
    (1.000, 0.70, 0.65, 1.02),
]


# ---------------------------------------------------------------- helpers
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


def catmull(p0, p1, p2, p3, u):
    return 0.5 * (2 * p1 + (p2 - p0) * u + (2 * p0 - 5 * p1 + 4 * p2 - p3) * u * u
                  + (3 * p1 - p0 - 3 * p2 + p3) * u ** 3)


def hull_section(t):
    t = min(max(t, 0.0), 1.0)
    i = 0
    while i < len(STATIONS) - 2 and t > STATIONS[i + 1][0]:
        i += 1
    a, b = STATIONS[i], STATIONS[i + 1]
    before, after = STATIONS[max(i - 1, 0)], STATIONS[min(i + 2, len(STATIONS) - 1)]
    u = (t - a[0]) / (b[0] - a[0])
    return [catmull(before[k], a[k], b[k], after[k], u) for k in (1, 2, 3)]


def y_at(t):
    return (t - 0.5) * LENGTH


def hull_point(t, angle, scale=1.0):
    """Angle 0 is starboard, 90 degrees is the top."""
    w, h, z = hull_section(t)
    c, s = math.cos(angle), math.sin(angle)
    e = 2 / 2.35           # slightly squared oval
    x = math.copysign(abs(c) ** e, c) * w * scale
    zz = math.copysign(abs(s) ** e, s) * h * scale
    if s < 0:
        zz *= 0.86         # flatter belly
    return Vector((x, y_at(t), z + zz))


def hull_frame(t, angle):
    """Position plus a rotation whose Z is the surface normal and Y runs aft."""
    p = hull_point(t, angle)
    aft = (hull_point(t + 0.004, angle) - hull_point(t - 0.004, angle)).normalized()
    around = (hull_point(t, angle + 0.02) - hull_point(t, angle - 0.02)).normalized()
    n = aft.cross(around).normalized()
    if n.dot(p - Vector((0, p.y, hull_section(t)[2]))) < 0:
        n.negate()
    x = aft.cross(n).normalized()
    return Matrix.Translation(p) @ Matrix((x, aft, n)).transposed().to_4x4()


def finish(bm, name, mats, smooth=True, bevel=0.0, parent=None):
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
    if smooth:
        for p in mesh.polygons:
            p.use_smooth = True
        mod = ob.modifiers.new("Edge split", "EDGE_SPLIT")
        mod.split_angle = math.radians(38)
    return ob


def add_box(bm, matrix, size, mat=0):
    geo = bmesh.ops.create_cube(bm, size=1, matrix=matrix @ Matrix.Diagonal((*size, 1)))
    for f in {f for v in geo["verts"] for f in v.link_faces}:
        f.material_index = mat


def revolve(bm, profile, mat_of, segments=96, y0=0.0):
    """Closed (radius, y) profile spun around the Y axis."""
    rings = []
    for s in range(segments):
        a = 2 * math.pi * s / segments
        rings.append([bm.verts.new((r * math.cos(a), y0 + y, r * math.sin(a))) for r, y in profile])
    n = len(profile)
    for s in range(segments):
        for k in range(n):
            f = bm.faces.new((rings[s][k], rings[s][(k + 1) % n],
                              rings[(s + 1) % segments][(k + 1) % n], rings[(s + 1) % segments][k]))
            f.material_index = mat_of(s, k)


def blade(bm, sections, mat=0, tip_mat=None):
    """Loft of lens-shaped sections: (leading edge, trailing edge, thickness axis, thickness)."""
    loops = []
    for lead, trail, axis, thick in sections:
        loop = []
        for u, side in ((0, 0), (.12, .6), (.35, 1), (.7, .7), (1, .08), (1, -.08), (.7, -.7), (.35, -1), (.12, -.6)):
            loop.append(bm.verts.new(lead.lerp(trail, u) + axis * side * thick / 2))
        loops.append(loop)
    n = len(loops[0])
    for i in range(len(loops) - 1):
        for k in range(n):
            f = bm.faces.new((loops[i][k], loops[i][(k + 1) % n], loops[i + 1][(k + 1) % n], loops[i + 1][k]))
            f.material_index = tip_mat if tip_mat is not None and i == len(loops) - 2 else mat
    for loop, m in ((loops[0], mat), (loops[-1], tip_mat if tip_mat is not None else mat)):
        bm.faces.new(loop).material_index = m


# ---------------------------------------------------------------- scene
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.fps = 30
scene.frame_start, scene.frame_end = 1, LOOP_FRAMES

TEAL = material("Hull teal", (0.018, 0.115, 0.125), 0.45, 0.38)
TEAL_LIGHT = material("Hull teal light", (0.032, 0.17, 0.175), 0.45, 0.42)
COPPER = material("Copper", (0.72, 0.27, 0.11), 0.95, 0.28)
CREAM = material("Belly ivory", (0.62, 0.55, 0.43), 0.1, 0.5)
DARK = material("Seams", (0.012, 0.016, 0.02), 0.6, 0.55)
GLASS = material("Canopy glass", (0.01, 0.018, 0.03), 0.2, 0.06)
WINDOW = material("Cabin light", (1.0, 0.50, 0.14), glow=1.6)
DRIVE = material("Drive glow", (1.0, 0.20, 0.025), glow=2.2)

root = bpy.data.objects.new("WayfarersLantern", None)
bpy.context.collection.objects.link(root)

# ---- hull, with recessed seams between plating courses
SEAMS = [0.075, 0.155, 0.235, 0.315, 0.40, 0.47, 0.57, 0.645, 0.72, 0.80, 0.88]
COPPER_BANDS = [(0.40, 0.47), (0.57, 0.645)]
stops = {round(i / 84, 5): 1.0 for i in range(85)}
for s in SEAMS:
    for t in [t for t in stops if abs(t - s) < 0.006]:
        del stops[t]
    for off, sc in ((-0.0024, 1.0), (-0.0014, 0.978), (0.0014, 0.978), (0.0024, 1.0)):
        stops[s + off] = sc
stops = sorted(stops.items())
SIDES = 64
bm = bmesh.new()
rings = [[bm.verts.new(hull_point(t, 2 * math.pi * k / SIDES, sc)) for k in range(SIDES)] for t, sc in stops]
plate_shade = {(c, p): random.random() < 0.3 for c in range(20) for p in range(16)}
for i in range(len(rings) - 1):
    (t0, s0), (t1, s1) = stops[i], stops[i + 1]
    mid = (t0 + t1) / 2
    course = sum(mid > s for s in SEAMS)
    for k in range(SIDES):
        deg = 360 * (k + 0.5) / SIDES
        f = bm.faces.new((rings[i][k], rings[i][(k + 1) % SIDES], rings[i + 1][(k + 1) % SIDES], rings[i + 1][k]))
        if s0 < 1 or s1 < 1:
            m = 4
        elif any(a < mid < b for a, b in COPPER_BANDS):
            m = 2
        elif 0.085 < mid < 0.147 and 28 < deg < 152:
            m = 5
        elif 205 < deg < 335 and mid < 0.88:
            m = 3
        else:
            m = 1 if plate_shade[(course, k // 4)] else 0
        f.material_index = m
bm.faces.new(rings[0]).material_index = 2
bm.faces.new(rings[-1]).material_index = 4
finish(bm, "Hull", [TEAL, TEAL_LIGHT, COPPER, CREAM, DARK, GLASS], parent=root)

# ---- canopy ribs, cabin windows, hatches, sensor blisters
bm = bmesh.new()
for deg in (50, 70, 90, 110, 130):
    loops = []
    for j in range(13):
        fr = hull_frame(0.085 + j * 0.062 / 12, math.radians(deg))
        loops.append([bm.verts.new(fr @ Vector(c)) for c in ((-.05, 0, -.05), (.05, 0, -.05), (.05, 0, .06), (-.05, 0, .06))])
    for a, b in zip(loops, loops[1:]):
        for k in range(4):
            bm.faces.new((a[k], a[(k + 1) % 4], b[(k + 1) % 4], b[k]))
    bm.faces.new(loops[0])
    bm.faces.new(loops[-1])
for side in (0, 180):
    for row, start, count in ((14, 0.175, 15), (-4, 0.185, 13)):
        ang = math.radians(row if side == 0 else 180 - row)
        for j in range(count):
            t = start + j * 0.0145
            if any(abs(t - s) < 0.008 for s in SEAMS) or j % 5 == 4:
                continue
            fr = hull_frame(t, ang)
            add_box(bm, fr, (0.36, 0.30, 0.05), 1)
            add_box(bm, fr, (0.24, 0.19, 0.09), 2)
    hatch = hull_frame(0.355, math.radians(-14 if side == 0 else 194))
    add_box(bm, hatch, (1.25, 1.0, 0.10), 0)
    add_box(bm, hatch, (1.02, 0.78, 0.15), 1)
for t in (0.20, 0.275, 0.355):
    fr = hull_frame(t, math.pi / 2)
    add_box(bm, fr, (0.9, 1.5, 0.22), 1)
    add_box(bm, fr, (0.6, 1.15, 0.34), 0)
finish(bm, "HullDetails", [COPPER, DARK, WINDOW], smooth=False, bevel=0.02, parent=root)

bm = bmesh.new()
for t, r in ((0.19, 0.95), (0.29, 0.7)):
    fr = hull_frame(t, -math.pi / 2)
    bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=16, radius=r,
                              matrix=fr @ Matrix.Diagonal((1, 1.35, 0.55, 1)))
finish(bm, "SensorBlisters", [GLASS], parent=root)
bm = bmesh.new()
for t, r in ((0.19, 0.95), (0.29, 0.7)):
    fr = hull_frame(t, -math.pi / 2)
    bmesh.ops.create_cone(bm, cap_ends=True, segments=48, radius1=r * 1.18, radius2=r * 1.08, depth=0.2,
                          matrix=fr @ Matrix.Diagonal((1, 1.35, 1, 1)))
finish(bm, "BlisterCollars", [COPPER], parent=root)

# ---- ring drive housing, fixed to the hull
ry = y_at(RING_T)
rz = hull_section(RING_T)[2]
drive = bpy.data.objects.new("RingDrive", None)
drive.location = (0, ry, rz)
drive.parent = root
bpy.context.collection.objects.link(drive)

R = RING_RADIUS
profile = [(R - .42, -.85), (R - .10, -1.25), (R + .22, -1.05), (R + .42, -.45), (R + .42, .45),
           (R + .22, 1.05), (R - .10, 1.25), (R - .42, .85), (R - .42, .32), (R - .22, .26),
           (R - .22, -.26), (R - .42, -.32)]


def ring_mat(s, k):
    if k == 9:
        return 3                       # glowing channel facing the hull
    if k in (8, 10):
        return 2
    if k in (0, 6):
        return 1
    if s % 16 == 0 and k in (1, 2, 3, 4, 5):
        return 2
    return 1 if k == 3 and s % 16 in (1, 15) else 0


bm = bmesh.new()
revolve(bm, profile, ring_mat)
finish(bm, "RingHousing", [TEAL, COPPER, DARK, DRIVE], parent=drive)

bm = bmesh.new()
for i in range(12):
    a = 2 * math.pi * (i + 0.5) / 12
    rot = Matrix.Rotation(-a, 4, "Y")
    add_box(bm, rot @ Matrix.Translation((R + .44, 0, 0)), (0.16, 1.15, 0.9), 0)
    add_box(bm, rot @ Matrix.Translation((R + .50, 0, 0)), (0.12, 0.75, 0.16), 1)
finish(bm, "RingEmitters", [COPPER, DRIVE], smooth=False, bevel=0.04, parent=drive)

# ---- three swept pylons
bm = bmesh.new()
for deg in (90, 210, 330):
    a = math.radians(deg)
    out = Vector((math.cos(a), 0, math.sin(a)))
    axis = Vector((-math.sin(a), 0, math.cos(a)))
    secs = []
    for r, lead, trail, th in ((1.7, -3.9, 1.9, .95), (3.2, -2.7, 1.5, .62), (5.0, -1.5, 1.15, .44), (R - .3, -.95, .95, .5)):
        secs.append((out * r + Vector((0, lead, 0)), out * r + Vector((0, trail, 0)), axis, th))
    blade(bm, secs, 0, 1)
finish(bm, "Pylons", [TEAL_LIGHT, COPPER], parent=drive)

# ---- rotor: the part that spins inside the ring
rotor = bpy.data.objects.new("RingRotor", None)
rotor.parent = drive
rotor.location = (0, 1.43, 0)
bpy.context.collection.objects.link(rotor)
RR = R - 0.12
bm = bmesh.new()
revolve(bm, [(RR - .13, -.16), (RR + .13, -.16), (RR + .13, .16), (RR - .13, .16)], lambda s, k: 0)
for i in range(18):
    a = 2 * math.pi * i / 18
    m = Matrix.Rotation(-a, 4, "Y") @ Matrix.Translation((RR - .42, 0, 0)) @ Matrix.Rotation(math.radians(28), 4, "X")
    add_box(bm, m, (0.62, 0.10, 0.42), 1 if i % 3 == 0 else 0)
finish(bm, "Rotor", [COPPER, DRIVE], smooth=False, bevel=0.02, parent=rotor)

# ---- tail flukes and dorsal fin
bm = bmesh.new()
up = Vector((0, 0, 1))
tz = hull_section(0.93)[2]
for sx in (1, -1):
    secs = []
    for x, lead, trail, z, th in ((.3, .845, .985, 0, .55), (1.7, .885, 1.0, .10, .38), (3.4, .945, 1.045, .34, .24),
                                  (4.7, 1.005, 1.085, .66, .14), (5.3, 1.05, 1.10, .84, .07)):
        secs.append((Vector((sx * x, y_at(lead), tz + z)), Vector((sx * x, y_at(trail), tz + z)), up, th))
    blade(bm, secs, 0, 1)
side = Vector((1, 0, 0))
secs = []
for z, lead, trail, th in ((1.0, .70, .83, .40), (2.6, .755, .845, .24), (3.7, .80, .862, .10)):
    secs.append((Vector((0, y_at(lead), z)), Vector((0, y_at(trail), z)), side, th))
blade(bm, secs, 0, 1)
finish(bm, "Flukes", [TEAL_LIGHT, COPPER], parent=root)

# ---- tail thruster
bm = bmesh.new()
revolve(bm, [(.52, -.5), (.82, -.5), (.92, .1), (.78, .75), (.66, .75), (.56, .1)], lambda s, k: 0, 48, y_at(1.0))
for v in bm.verts:
    v.co.z += STATIONS[-1][3]
finish(bm, "Nozzle", [COPPER], parent=root)
bm = bmesh.new()
bmesh.ops.create_cone(bm, cap_ends=True, segments=48, radius1=.6, radius2=.6, depth=.08,
                      matrix=Matrix.Translation((0, y_at(1.0) + .3, STATIONS[-1][3])) @ Matrix.Rotation(math.pi / 2, 4, "X"))
finish(bm, "NozzleGlow", [DRIVE], parent=root)

# ---------------------------------------------------------------- animation
rotor.rotation_mode = "XYZ"
for frame, turn in ((1, 0), (LOOP_FRAMES + 1, 2 * math.pi)):
    rotor.rotation_euler = (0, turn, 0)
    rotor.keyframe_insert("rotation_euler", index=1, frame=frame)
rotor.animation_data.action.name = "DriveSpin"
for fc in rotor.animation_data.action.fcurves:
    for kp in fc.keyframe_points:
        kp.interpolation = "LINEAR"

# ---------------------------------------------------------------- UVs
for ob in root.children_recursive:
    if ob.type == "MESH":
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.004)
        bpy.ops.object.mode_set(mode="OBJECT")

# ---------------------------------------------------------------- export
bpy.ops.object.select_all(action="DESELECT")
for ob in [root, *root.children_recursive]:
    ob.select_set(True)
scene.frame_end = LOOP_FRAMES + 1      # include the closing key
bpy.ops.export_scene.gltf(filepath=os.path.join(HERE, "wayfarers_lantern.glb"), export_format="GLB",
                          use_selection=True, export_apply=True, export_animations=True)
scene.frame_end = LOOP_FRAMES

# ---------------------------------------------------------------- renders
world = bpy.data.worlds.new("Space")
scene.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (0.035, 0.05, 0.08, 1)


def area(name, loc, energy, size, color):
    d = bpy.data.lights.new(name, "AREA")
    d.energy, d.size, d.color = energy, size, color
    o = bpy.data.objects.new(name, d)
    o.location = loc
    o.rotation_euler = (-Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.collection.objects.link(o)


area("Key", (24, -26, 24), 26000, 14, (1.0, 0.93, 0.84))
area("Fill", (-30, -14, 4), 9000, 22, (0.6, 0.78, 1.0))
area("Rim", (-10, 32, 20), 20000, 12, (0.7, 0.85, 1.0))
area("Under", (6, -4, -28), 5000, 20, (0.8, 0.85, 1.0))

cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
cam.data.lens = 60
bpy.context.collection.objects.link(cam)
scene.camera = cam
scene.render.engine = "BLENDER_EEVEE_NEXT"
scene.render.resolution_x, scene.render.resolution_y = 1600, 900
scene.view_settings.view_transform = "AgX"
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "wayfarers_lantern.blend"))
for name, loc in (("hero", (34, -44, 15)), ("side", (84, 0, 2)), ("rear", (-38, 58, 22)), ("below", (26, -42, -24))):
    cam.location = loc
    cam.rotation_euler = (Vector((0, 0, 0.3)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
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
