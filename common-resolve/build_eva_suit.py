"""Builds the Common Resolve crew's EVA suit: sealed, rigged and animated.

Run:  python ..\\tools\\run_blender.py build_eva_suit.py

Through the queue, add `build` or `pictures` after the name to do only one part (pictures use the finished human_eva.glb).
The skeleton and modelling helpers come from build_officer.py, so the suit fits the officer and shares its bone names.
Tools/new_head.py then puts on the crew's head and tools/movement.py adds the shared clips. Writes human_eva.glb and
renders/22_eva_front, 23_eva_back and 24_eva_spacewalk. The spacewalk picture uses common_resolve.blend, so build the
ship first. Clips stay in place: the player controls all movement.
"""
import os
import runpy
import sys
import tempfile

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.normpath(os.path.join(HERE, "..", "tools"))
sys.dont_write_bytecode = True
sys.path[:0] = [TOOLS, os.path.join(HERE, "crew")]
import pictures

GLB = os.path.join(HERE, "human_eva.glb")
ONLY = [a for a in pictures.args if a in ("build", "pictures")] or ["build", "pictures"]


def take_pictures():
    """The suit in the studio, then beside the real ship."""
    import math

    import bpy
    from mathutils import Matrix, Vector
    pictures.studio((900, 1200))
    pictures.load(GLB, clip="Idle", part=.1, smile=.4)
    pictures.shoot("22_eva_front", (1.4, -4.4, 1.5), (0, .03, .95), 74)
    pictures.studio((900, 1200), behind=-1)
    pictures.load(GLB, clip="Idle", part=.1, smile=.4)
    pictures.shoot("23_eva_back", (-1.9, 4.2, 1.7), (0, .03, .95), 74)
    bpy.ops.wm.open_mainfile(filepath=os.path.join(HERE, "common_resolve.blend"))
    scene = bpy.context.scene
    scene.frame_set(scene.frame_end)
    bpy.context.view_layer.update()
    lock = bpy.data.objects["Airlock_01"].matrix_world.translation.copy()
    hull = bpy.data.objects["Hull"]

    def walker(loc, matrix, only, frame):
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=GLB)
        new = set(bpy.data.objects) - before
        pictures.quiet_face(new, smile=.4)
        rig = next(o for o in new if o.type == "ARMATURE")
        for o in new:
            if o.name.startswith(("Icosphere", "Collision")):
                o.hide_render = True
        rig.animation_data.action = None
        for pb in rig.pose.bones:
            pb.matrix_basis = Matrix()
        for t in rig.animation_data.nla_tracks:
            t.mute = t.name.split(".")[0] != only
            for st in t.strips:                  # hold the wanted moment at the picture's frame
                st.frame_start += scene.frame_end - frame
                st.frame_end = st.frame_start + st.action_frame_end - st.action_frame_start
        rig.rotation_mode = "QUATERNION"
        rig.location, rig.rotation_quaternion = loc, matrix.to_quaternion()

    ok, spot, normal, _ = hull.ray_cast(Vector((lock.x - 2.0, lock.y - 1.4, 60)), Vector((0, 0, -1)))
    up, ahead = normal.normalized(), Vector((.35, -1, 0))
    back = -(ahead - up * ahead.dot(up)).normalized()
    walker(spot, Matrix((back.cross(up), back, up)).transposed(), "EVA_Walk", 14)
    walker(lock + Vector((2.3, -.5, -.9)), Matrix.Rotation(math.radians(-62), 3, "Z") @ Matrix.Rotation(math.radians(20), 3, "X"), "EVA_Float", 40)
    scene.camera = bpy.data.objects["Camera"]
    scene.camera.data.clip_start = .1
    scene.render.resolution_x, scene.render.resolution_y = 1600, 900
    scene.render.resolution_percentage = 50 if pictures.DRAFT else 100
    pictures.shoot("24_eva_spacewalk", lock + Vector((9.0, -9.5, 5.6)), lock + Vector((-.5, -.45, 1.15)), 40)

if "build" not in ONLY:
    take_pictures()
    sys.exit()
SOURCE = open(os.path.join(HERE, "..", "early-designs", "crescent-ship", "build_officer.py"), encoding="utf-8").read()


def section(start, end):
    i = SOURCE.index(start)
    return SOURCE[i:SOURCE.index(end, i)]


exec(SOURCE[:SOURCE.index("# ---------------------------------------------------------------- coat")])

CENTER = Vector((0, 0, 1.672))                   # middle of the helmet, and the sun visor's hinge line
BONES["visor"] = (CENTER, CENTER + Vector((0, 0, .1)), "head")
MATS = [material("Skin", (.40, .21, .125), 0, .6), material("Hair", (.022, .012, .010), 0, .75),
        material("Suit pearl", (.52, .55, .59), 0, .72), material("Suit blue", (.022, .070, .17), .1, .55),
        material("Joint rubber", (.028, .032, .040), 0, .7), material("Bronze fittings", (.46, .27, .13), .9, .32),
        material("Clear visor", (.55, .75, .95), 0, .05), material("Sun visor", (.62, .36, .12), .8, .15),
        material("Suit light", (.10, .32, 1.0), glow=3)]
SKIN, HAIR, SUIT, BLUE, DARK, BRONZE, CLEAR, SUN, LIGHT = range(9)
EYE, INSIGNIA = HAIR, BRONZE
for i, a in ((CLEAR, .10), (SUN, .80)):
    MATS[i].node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = a
    MATS[i].surface_render_method = "BLENDED"
lerp = lambda a, b, u: a + (b - a) * u


def rbox(center, size, mat, bones, bevel=.015, rot=None):
    before = set(bm.verts)
    m = Matrix.Translation(center) @ (rot or Matrix()) @ Matrix.Diagonal((*size, 1))
    geo = bmesh.ops.create_cube(bm, size=1, matrix=m)
    edges = list({e for v in geo["verts"] for e in v.link_edges})
    bmesh.ops.bevel(bm, geom=edges, offset=bevel, segments=2, affect="EDGES", profile=.6)
    new = [v for v in bm.verts if v not in before]
    for f in {f for v in new for f in v.link_faces}:
        f.material_index, f.smooth = mat, True
    owners.append((new, bones))
    return new


def ring(center, normal, radius, thick, mat, bones, squash=1.0, sides=28):
    """A collar: `squash` narrows it along the depth axis."""
    n = Vector(normal).normalized()
    a = n.cross(Vector((0, 1, 0))).normalized() if abs(n.y) < .9 else Vector((1, 0, 0))
    b = n.cross(a).normalized()
    loops = []
    for k in range(sides):
        t = 2 * math.pi * k / sides
        out = a * math.cos(t) + b * math.sin(t) * squash
        loops.append([Vector(center) + out * (radius + thick * math.cos(p)) + n * (thick * 1.3 * math.sin(p))
                      for p in (2 * math.pi * j / 6 for j in range(6))])
    skin_loops(loops + [loops[0]], mat, bones, cap=False)


# ---------------------------------------------------------------- body: soft suit with a hard chest shell
TRUNK = ["hips", "spine", "chest"]
TORSO = [(.80, .150, .125, .004), (.84, .186, .158, .004), (.92, .200, .165, .004), (1.02, .190, .152, .002), (1.12, .180, .142, 0),
         (1.22, .192, .150, 0), (1.32, .208, .158, 0), (1.40, .208, .150, .003), (1.455, .180, .132, .006), (1.495, .135, .125, .004)]
stack(TORSO, SUIT, TRUNK, sides=32, per=2)
shell = [(z, *at_z(TORSO, z)[1:]) for z in (1.16, 1.18, 1.25, 1.33, 1.40, 1.45, 1.475)]
stack([(z, rx + g, ry + g, yc) for (z, rx, ry, yc), g in zip(shell, (.002, .013, .015, .015, .015, .014, .004))], SUIT, ["chest"], sides=32, per=1)
for z, g in ((1.055, .010), (1.085, .012), (1.115, .010)):        # flexing waist
    _, rx, ry, yc = at_z(TORSO, z)
    ring((0, yc, z), (0, 0, 1), rx + g - .008, .010, DARK, ["hips", "spine"], squash=(ry + g) / (rx + g), sides=32)
_, rx, ry, yc = at_z(TORSO, .97)
skin_loops([[Vector(((rx + g) * math.cos(a), yc + (ry + g) * math.sin(a), z)) for a in (2 * math.pi * k / 48 for k in range(48))]
            for z, g in ((.945, -.004), (.950, .014), (.990, .014), (.995, -.004))], BLUE, ["hips"], cap=False)


def emblem_strip(path, half):
    loops = []
    for i, (u, w) in enumerate(path):
        a, b = path[max(i - 1, 0)], path[min(i + 1, len(path) - 1)]
        n = Vector((-(b[1] - a[1]), b[0] - a[0])).normalized() * half
        at = lambda k, g: surf(TORSO, 1.385 + w + n.y * k, math.radians(-90) + (u + n.x * k) / .19, g + .015)
        loops.append([at(-1, -.004), at(-1, .0035), at(1, .0035), at(1, -.004)])
    skin_loops(loops, INSIGNIA, ["chest"])


emblem_strip([(.021 * math.cos(math.pi * i / 24), .021 * math.sin(math.pi * i / 24)) for i in range(25)], .0028)
emblem_strip([(-.031 + .062 * i / 10, -.0075) for i in range(11)], .0021)
rbox((0, -.178, 1.265), (.150, .050, .110), SUIT, ["chest"])      # chest controls
rbox((0, -.206, 1.285), (.104, .010, .044), LIGHT, ["chest"], .004)
for x in (-.045, -.015, .015, .045):
    rbox((x, -.206, 1.236), (.018, .014, .018), BRONZE if x < 0 else BLUE, ["chest"], .004)

# ---------------------------------------------------------------- arms, gloves, legs, boots
for tag, sx in (("L", 1), ("R", -1)):
    mirror = lambda v, sx=sx: Vector((sx * v.x, v.y, v.z))
    d, o = mirror(ARM_DIR), mirror(SHOULDER)
    up, fore, hand = f"upper_arm_{tag}", f"forearm_{tag}", [f"hand_{tag}"]
    blob(o + d * -.004, (.086, .080, .082), SUIT, [f"shoulder_{tag}", up])
    ring(o + d * .050, d, .066, .011, DARK, [up])
    tube(o, d, [(.03, .060, .058), (.07, .069, .066), (.15, .066, .063), (.23, .060, .059), (.29, .060, .060), (.35, .061, .058),
                (.45, .055, .052), (.525, .049, .047)], SUIT, [up, fore])
    skin_loops([[o + d * t + Vector((0, 1, 0)) * ((.0685 + g) * math.cos(a)) + d.cross(Vector((0, 1, 0))) * ((.0655 + g) * math.sin(a))
                 for a in (2 * math.pi * k / 22 for k in range(22))] for t, g in ((.125, -.004), (.127, .003), (.163, .003), (.165, -.004))],
               BLUE, [up], cap=False)
    for t in (.265, .29, .315):
        ring(o + d * t, d, .056, .009, DARK, [up, fore], sides=22)
    ring(o + d * .530, d, .046, .009, BRONZE, [fore], sides=22)
    tube(o, d, [(.525, .040, .038), (.56, .037, .026), (.60, .044, .022), (.645, .046, .020), (.668, .041, .016)], DARK, hand)
    for i, length in enumerate((.072, .082, .078, .062)):
        base = o + d * .652 + Vector((0, -.033 + i * .022, 0))
        fan = (d + Vector((0, (i - 1.5) * .05, 0))).normalized()
        tube(base, fan, [(0, .0125, .0125), (length * .5, .012, .012), (length * .92, .0105, .010), (length + .004, .005, .005)],
             DARK, [f"hand_{tag}", f"fingers_{tag}"], sides=9)
    tube(o + d * .575 + Vector((0, -.026, 0)), (d + Vector((0, -.75, 0))).normalized(),
         [(0, .017, .017), (.03, .0155, .015), (.06, .013, .0125), (.072, .006, .006)], DARK, hand,
         wide=Vector((0, 1, 0)).cross(d).normalized(), sides=9)

    thigh, shin, foot = f"thigh_{tag}", f"shin_{tag}", f"foot_{tag}"
    stack([(.30, .066, .072, .008), (.40, .076, .082, .004), (.51, .074, .080, -.002), (.65, .086, .094, 0), (.78, .096, .108, .002),
           (.88, .090, .108, .003), (.95, .066, .090, .003)], SUIT, [thigh, shin], x=sx * .108, sides=22)
    for z in (.485, .515, .545):
        ring((sx * .106, 0, z), (0, 0, 1), .070, .010, DARK, [thigh, shin], squash=1.08, sides=22)
    rbox((sx * .106, -.092, .515), (.092, .032, .125), SUIT, [shin], .012)
    stack([(.690, .087, .095, 0), (.692, .094, .102, 0), (.728, .096, .105, .001), (.730, .089, .098, .001)], BLUE, [thigh], x=sx * .108, sides=22, per=1, cap=False)
    ring((sx * .108, .006, .335), (0, 0, 1), .070, .010, BRONZE, [shin], squash=1.06, sides=22)
    stack([(.022, .060, .146, -.042), (.040, .062, .148, -.042), (.070, .060, .134, -.034), (.100, .058, .104, -.014), (.135, .060, .080, .006),
           (.200, .066, .073, .010), (.330, .071, .077, .007)], SUIT, [shin, foot], x=sx * .110, sides=22)
    stack([(0, .060, .146, -.042), (.006, .066, .153, -.042), (.026, .066, .153, -.042), (.032, .060, .147, -.042)], DARK, [foot], x=sx * .110, sides=22, per=1)
    for y in (-.150, .075):                      # boot magnets
        rbox((sx * .110, y, .017), (.090, .030, .020), LIGHT, [foot], .004)
wrist = SHOULDER + ARM_DIR * .44                 # wrist display on the left forearm
out = ARM_DIR.cross(Vector((0, 1, 0))).normalized()
out = out if out.z > 0 else -out
frame = Matrix((ARM_DIR, Vector((0, 1, 0)), ARM_DIR.cross(Vector((0, 1, 0))))).transposed().to_4x4()
rbox(wrist + out * .056, (.090, .064, .022), DARK, ["forearm_L"], .006, frame)
rbox(wrist + out * .068, (.066, .044, .008), LIGHT, ["forearm_L"], .003, frame)
rbox((-.215, .01, .90), (.050, .110, .110), BLUE, ["hips"])       # tool pouch, tether ring
ring((.222, -.02, .965), (1, .0, 0), .026, .006, BRONZE, ["hips"], sides=20)

# ---------------------------------------------------------------- head and helmet
exec(section("H = [\"head\"]", "# ---------------------------------------------------------------- mesh, armature"))
RX, RYZ = .158, .186
VIEW = lambda az, el: abs(az) < 72 and -34 < el < 44


def helmet_point(az, el, grow=0.0, tilt=0.0):
    """az 0 is straight ahead; el is up from the horizon; tilt swings the point back over the head."""
    a, e = math.radians(az), math.radians(el)
    p = Vector((math.sin(a) * math.cos(e) * (RX + grow), -math.cos(a) * math.cos(e) * (RYZ + grow), math.sin(e) * (RYZ + grow)))
    return CENTER + Quaternion((1, 0, 0), math.radians(-tilt)) @ p


def patch(az_range, el_range, na, ne, mat, bones, grow=0.0, tilt=0.0, keep=lambda az, el: True):
    grid = [[bm.verts.new(helmet_point(lerp(*az_range, i / na), lerp(*el_range, j / ne), grow, tilt)) for i in range(na + 1)] for j in range(ne + 1)]
    for j in range(ne):
        for i in range(na):
            if keep(lerp(*az_range, (i + .5) / na), lerp(*el_range, (j + .5) / ne)):
                f = bm.faces.new((grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]))
                f.material_index, f.smooth = mat, True
    loose = [v for row in grid for v in row if not v.link_faces]
    bmesh.ops.delete(bm, geom=loose, context="VERTS")
    verts = [v for row in grid for v in row if v.is_valid]
    owners.append((verts, bones))
    return verts


patch((-180, 180), (-62, 88), 40, 20, SUIT, H, keep=lambda az, el: not VIEW(az, el))
parts["ClearVisor"] = patch((-72, 72), (-34, 44), 20, 11, CLEAR, H, grow=-.003)
edge = [(az, -34) for az in range(-72, 73, 6)] + [(72, el) for el in range(-28, 45, 6)] + [(az, 44) for az in range(72, -73, -6)] + [(-72, el) for el in range(38, -34, -6)]
loops = []
for i, (az, el) in enumerate(edge):
    c, n = helmet_point(az, el), (helmet_point(az, el) - CENTER).normalized()
    t = (helmet_point(*edge[(i + 1) % len(edge)]) - helmet_point(*edge[i - 1])).normalized()
    s = t.cross(n).normalized()
    loops.append([c + s * (.010 * math.cos(q)) + n * (.008 * math.sin(q)) for q in (2 * math.pi * k / 8 for k in range(8))])
skin_loops(loops + [loops[0]], BRONZE, H, cap=False)
ring((0, .002, 1.505), (0, 0, 1), .128, .015, BRONZE, ["chest"], squash=1.0, sides=36)
parts["SunVisor"] = patch((-66, 66), (-30, 40), 18, 10, SUN, ["visor"], grow=.014, tilt=96)
for sx in (-1, 1):                               # visor hinges with helmet lamps in front
    tube(CENTER + Vector((sx * .150, 0, 0)), Vector((sx, 0, 0)), [(0, .034, .034), (.024, .034, .034), (.030, .024, .024)], BLUE, H, sides=20, per=1)
    tube(CENTER + Vector((sx * .172, .020, .062)), Vector((0, -1, 0)), [(0, .010, .010), (.012, .019, .019), (.070, .021, .021)], SUIT, H,
         wide=Vector((1, 0, 0)), sides=16, per=1)
    tube(CENTER + Vector((sx * .172, -.049, .062)), Vector((0, -1, 0)), [(0, .017, .017), (.004, .017, .017)], LIGHT, H, wide=Vector((1, 0, 0)), sides=16, per=1)

# ---------------------------------------------------------------- life-support and thruster pack
C = ["chest"]
rbox((0, .225, 1.235), (.335, .150, .500), SUIT, C, .035)
rbox((0, .302, 1.300), (.200, .020, .240), BLUE, C, .008)
rbox((0, .314, 1.385), (.090, .012, .018), LIGHT, C, .003)
for x in (-.085, .085):
    tube(Vector((x, .305, 1.02)), Vector((0, 0, 1)), [(0, .020, .020), (.02, .036, .036), (.13, .036, .036), (.15, .020, .020)], BRONZE, C, wide=Vector((1, 0, 0)), per=1)
for sx in (-1, 1):                               # hoses round to the chest
    path = [Vector((sx * .10, .16, 1.46)), Vector((sx * .165, .06, 1.475)), Vector((sx * .168, -.125, 1.42)), Vector((sx * .128, -.172, 1.33)), Vector((sx * .070, -.186, 1.275))]
    fine = catmull([list(q) for q in path], 6)
    for a, b in zip(fine, fine[1:]):
        a, b = Vector(a), Vector(b)
        tube(a, b - a, [(0, .011, .011), ((b - a).length * 1.05, .011, .011)], DARK, C, wide=(b - a).cross(Vector((1, 0, .3))).normalized(), sides=8, per=1)
nozzles = []
for sx in (-1, 1):
    for z, y, dirs in ((1.560, .060, ((sx, 0, 0), (0, 0, 1), (0, -1, 0), (0, 1, 0))), (.985, .275, ((sx, 0, 0), (0, 0, -1), (0, 1, 0)))):
        c = Vector((sx * .262, y, z))
        rbox(c, (.052, .062, .052), SUIT, C, .010)
        start = Vector((sx * .150, .235, 1.44 if z > 1.2 else 1.03))
        tube(start, c - start, [(0, .015, .015), ((c - start).length, .013, .013)], DARK, C, wide=(c - start).cross(Vector((0, .3, 1))).normalized(), sides=10, per=1)
        for v in dirs:
            v = Vector(v)
            reach = .031 if abs(v.y) > .5 else .026
            side = Vector((0, 0, 1)) if abs(v.z) < .5 else Vector((1, 0, 0))
            tube(c + v * (reach - .004), v, [(0, .009, .009), (.022, .015, .015)], BRONZE, C, wide=side, sides=9, per=1)
            nozzles.append((c + v * (reach + .020), v))

# ---------------------------------------------------------------- mesh, rig and weights, as for the officer
exec(section("bmesh.ops.recalc_face_normals(bm, faces=bm.faces)\nbm.verts.index_update()", "# ---------------------------------------------------------------- animation")
     .replace('"BridgeOfficer"', '"EvaSuit"'))

nodes = []


def node(name, loc, bone, forward=(0, -1, 0)):
    e = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(e)
    e.empty_display_size = .05
    e.parent, e.parent_type, e.parent_bone = arm, "BONE", bone
    bpy.context.view_layer.update()
    e.matrix_world = Matrix.Translation(loc) @ Vector(forward).to_track_quat("-Y", "Z").to_matrix().to_4x4()
    nodes.append(e)


for i, (c, v) in enumerate(nozzles):
    node(f"RCS_{i + 1:02d}", c, "chest", v)
node("Tether", (.232, -.02, .940), "hips", (1, 0, 0))
for tag, sx in (("L", 1), ("R", -1)):
    grip = SHOULDER + ARM_DIR * .63
    node(f"Hand_{tag}", (sx * grip.x, grip.y, grip.z - .02), f"hand_{tag}")
    node(f"Lamp_{tag}", CENTER + Vector((sx * .172, -.056, .062)), "head")
cb = bmesh.new()
bmesh.ops.create_uvsphere(cb, u_segments=12, v_segments=8, radius=.36)
for v in cb.verts:
    v.co.z += .95 + (.58 if v.co.z > 0 else -.58)
cm = bpy.data.meshes.new("Collision_Suit")
cb.to_mesh(cm)
cb.free()
capsule = bpy.data.objects.new("Collision_Suit", cm)
bpy.context.collection.objects.link(capsule)
capsule.parent, capsule.hide_render, capsule.display_type = arm, True, "WIRE"

# ---------------------------------------------------------------- clips
arm.animation_data_create()
X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)
MOVED = [b for b in BONES if b != "visor"]


def clip(name, keys, bones=MOVED, linear=False):
    act = arm.animation_data.action = bpy.data.actions.new(name)
    for f, turns in keys:
        for b in bones:
            pb = arm.pose.bones[b]
            pb.rotation_mode = "QUATERNION"
            rest, q = pb.bone.matrix_local.to_quaternion(), Quaternion()
            for axis, deg in turns.get(b, ()):
                q = Quaternion(axis, math.radians(deg)) @ q
            pb.rotation_quaternion = rest.inverted() @ q @ rest
            pb.keyframe_insert("rotation_quaternion", frame=f)
    slot = arm.animation_data.action_slot
    track = arm.animation_data.nla_tracks.new()
    track.name = name
    st = track.strips.new(name, 1, act)
    if st.action_slot is None:
        st.action_slot = slot
    arm.animation_data.action = None
    track.mute = True
    return act, slot


def drift(s, c):
    return {"upper_arm_L": [(Y, 4 + 3 * s), (X, -24 - 3 * c)], "upper_arm_R": [(Y, -4 + 3 * c), (X, -20 + 3 * s)],
            "forearm_L": [(X, -34 + 4 * s)], "forearm_R": [(X, -40 - 4 * c)], "fingers_L": [(Y, 22)], "fingers_R": [(Y, -22)],
            "thigh_L": [(X, -24 + 3 * c)], "thigh_R": [(X, -12 - 3 * s)], "shin_L": [(X, 40 - 4 * s)], "shin_R": [(X, 30 + 4 * c)],
            "foot_L": [(X, 16)], "foot_R": [(X, 16)], "chest": [(X, 3 + s)], "head": [(X, -4), (Z, 5 * s)]}


def stride(t):
    """One full cycle for t in 0..1; the planted foot stays flat while the other peels off and swings."""
    p = {"spine": [(X, 5)], "head": [(X, -5)]}
    for tag, sx, ph in (("L", 1, t), ("R", -1, t + .5)):
        w = 2 * math.pi * ph
        swing = max(math.sin(w), 0)
        hip, knee = -6 - 17 * math.cos(w + math.pi), 10 + 34 * swing
        p[f"thigh_{tag}"], p[f"shin_{tag}"], p[f"foot_{tag}"] = [(X, hip)], [(X, knee)], [(X, -(hip + knee) * (1 - .35 * swing))]
        p[f"upper_arm_{tag}"] = [(Y, sx * 14), (X, -8 - 10 * math.cos(w))]
        p[f"forearm_{tag}"], p[f"fingers_{tag}"] = [(X, -24)], [(Y, sx * 18)]
    return p


def reach(u):
    p = drift(0, 1)
    p["upper_arm_R"] = [(Y, lerp(-4, -30, u)), (X, lerp(-20, -112, u))]
    p["forearm_R"], p["fingers_R"] = [(X, lerp(-40, -12, u))], [(Y, lerp(-22, -55, u))]
    p["chest"] = [(X, 3), (Z, 10 * u)]
    return p


CLIPS = {"EVA_Float": clip("EVA_Float", [(1 + 15 * k, drift(math.sin(math.pi * k / 4), math.cos(math.pi * k / 4))) for k in range(9)]),
         "EVA_Walk": clip("EVA_Walk", [(1 + 6 * k, stride(k / 10)) for k in range(11)]),
         "EVA_Reach": clip("EVA_Reach", [(1, reach(0)), (22, reach(1)), (40, reach(1)), (60, reach(0))]),
         "Visor_Close": clip("Visor_Close", [(1, {}), (24, {"visor": [(X, 96)]})], ["visor"])}
for t in arm.animation_data.nla_tracks:
    t.mute = False
for pb in arm.pose.bones:
    pb.rotation_quaternion = (1, 0, 0, 0)
bpy.ops.object.select_all(action="DESELECT")
for ob in (arm, capsule, *pieces, *nodes):
    ob.select_set(True)
raw = os.path.join(tempfile.mkdtemp(), "suit.glb")
bpy.ops.export_scene.gltf(filepath=raw, export_format="GLB", use_selection=True, export_animations=True, export_animation_mode="NLA_TRACKS")
print("BUILD OK suit triangles:", sum(len(p.vertices) - 2 for ob in pieces for p in ob.data.polygons), "parts:", [ob.name for ob in pieces])

mass = Vector((0, .04, 1.05))
A = np.array([[*-v, *((c - mass).cross(-v) / .4)] for c, v in nozzles]).T
for axis, label in enumerate(("move X", "move Y", "move Z", "pitch", "roll", "yaw")):
    for sign in (1, -1):
        goal = np.zeros(6)
        goal[axis] = sign * .2
        x, step = np.zeros(A.shape[1]), 1 / np.linalg.norm(A, 2) ** 2
        for _ in range(15000):
            x = np.maximum(x - step * A.T @ (A @ x - goal), 0)
        miss = np.linalg.norm(A @ x - goal) / .2
        print("SUIT CONTROL", label, "+" if sign > 0 else "-", "OK" if miss < .02 else f"FAILS {miss:.2f}")

# ---------------------------------------------------------------- head and movement
stay = ",".join(m.name for m in MATS[SUIT:])
sys.argv = ["blender", "--", raw, GLB, "human", "tone=tan", "drop=Hair", "keep=" + stay]
runpy.run_path(os.path.join(TOOLS, "new_head.py"))
import movement
movement.build(GLB, GLB, dict(stride=.95, cadence=.82, run_stride=.9, run_cadence=.88, bounce=.8, arm_swing=.45, arm_out=22, elbow=20, stance_width=1.2,
                              energy=.8, finger_curl=14, gesture_size=.8, clips=dict(Run=dict(arm_out=30), Fall=dict(arm_out=38))))
suit = movement.Glb(GLB)                          # only Visor_Close may move the sun visor, so it stays shut in any other clip
visor = next(i for i, n in enumerate(suit.j["nodes"]) if n["name"] == "visor")
for a in suit.j["animations"]:
    if a["name"] != "Visor_Close":
        a["channels"] = [c for c in a["channels"] if c["target"].get("node") != visor]
suit.save(GLB)
if "pictures" in ONLY:
    take_pictures()
