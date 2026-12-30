"""Parts shared by the ship's rooms (build_engine_room.py, build_medical_bay.py): doors, rails, pipes, chairs, posed
crew and picture settings. Importing it starts an empty Blender scene with the ship's materials.

Rooms are in metres, bow along -Y, origin on the floor at the centre.
"""
import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import build_ship as kit
from build_ship import box, beam, lathe, finish, animate, collider, empty, export, link, axis, I, ALONG
from build_ship import HULL, MOSS, COPPER, FRAME, SEAM, LAMP, LILAC, RED

FULL = "--final" in sys.argv
T, R, rad = Matrix.Translation, Matrix.Rotation, math.radians
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.fps = 30
kit.make_materials()
kit.MATS += [kit.material("Seat cloth", (.16, .20, .09), rough=.9), kit.material("Window glass", (.30, .34, .42), rough=.05, alpha=.12),
             kit.material("Linen", (.62, .57, .46), rough=.95)]
CLOTH, CLEAR, LINEN = range(len(kit.MATS) - 3, len(kit.MATS))


def at(x, y, z=0, deg=0):
    return T((x, y, z)) @ R(rad(deg), 4, "Z")


def spot(name, parent, m):
    e = empty(name, parent)
    e.matrix_basis = m
    e.empty_display_type = "ARROWS"
    return e


def pressure_door(room, n, x, y, z, deg, width=1.22):
    """Two leaves that part behind the wall, with a short passage outside. Local -Y looks into the room."""
    top = empty(f"DoorWay_{n:02d}", room)
    top.matrix_basis = at(x, y, z, deg)
    h = w = width / 2
    bm = bmesh.new()
    for e in (-1, 1):
        box(bm, I, (e * (h + .06), -.03, 1.12), (.12, .22, 2.36), COPPER, .02)
    box(bm, I, (0, -.03, 2.27), (width + .24, .22, .14), COPPER, .02)
    box(bm, I, (0, -.15, 2.27), (.8, .03, .05), LAMP)
    box(bm, I, (h + .25, -.12, 1.15), (.12, .06, .18), FRAME, .01)
    box(bm, I, (h + .25, -.155, 1.18), (.07, .02, .05), LILAC)
    finish(bm, f"DoorFrame_{n:02d}", top)
    bm = bmesh.new()
    box(bm, I, (0, .87, -.05), (width + .1, 1.30, .10), SEAM)
    box(bm, I, (0, .87, 2.29), (width + .1, 1.30, .08), HULL)
    for e in (-1, 1):
        box(bm, I, (e * (h + .10), .92, 1.12), (.08, 1.20, 2.36), HULL)
        box(bm, I, (e * (h + .05), .92, 1.0), (.03, 1.2, .06), COPPER)
    box(bm, I, (0, 1.52, 1.12), (width + .1, .06, 2.36), MOSS)
    box(bm, I, (0, .9, 2.24), (.5, .8, .03), LAMP)
    finish(bm, f"Passage_{n:02d}", top)
    for e, side in ((-1, "A"), (1, "B")):
        bm = bmesh.new()
        box(bm, I, (e * w / 2, 0, 1.1), (w, .07, 2.2), HULL, .02)
        box(bm, I, (e * w * .52, -.04, 1.1), (w * .66, .02, 1.9), MOSS, .008)
        box(bm, I, (e * .035, -.04, 1.1), (.05, .03, 2.16), COPPER)
        box(bm, I, (e * w * .52, -.055, 1.62), (.18, .02, .30), FRAME)
        box(bm, I, (e * w * .52, -.061, 1.62), (.13, .02, .25), LAMP)
        leaf = finish(bm, f"Door_{n:02d}{side}", top, T((0, .18, 0)))
        p = leaf.location.copy()
        animate(leaf, "location", [(0, p), (24, p + Vector((e * (w - .01), 0, 0)))], f"Door_{n:02d}_Open")
        collider(f"Collision_Door_{n:02d}{side}", leaf, (e * w / 2, 0, 1.1), (w, .10, 2.2))
    collider(f"Collision_Passage_{n:02d}_Floor", top, (0, .82, -.05), (width + .1, 1.36, .10))
    for e, side in ((-1, "A"), (1, "B")):
        collider(f"Collision_Passage_{n:02d}_{side}", top, (e * (h + .10), .92, 1.12), (.08, 1.2, 2.3))
    spot(f"Entry_{n:02d}", top, at(0, .8))
    return top


def arc_slab(bm, m, y0, y1, a0, a1, r0, r1, mat, n=16):
    """Curved plate round the Y axis; angles in degrees from +X toward +Z."""
    rows = []
    for k in range(n + 1):
        a = rad(a0 + (a1 - a0) * k / n)
        rows.append([bm.verts.new(m @ Vector((r * math.cos(a), y, r * math.sin(a)))) for r, y in ((r0, y0), (r0, y1), (r1, y1), (r1, y0))])
    for a, b in zip(rows, rows[1:]):
        for k in range(4):
            bm.faces.new((a[k], a[(k + 1) % 4], b[(k + 1) % 4], b[k])).material_index = mat
    for end in (rows[0], rows[-1]):
        bm.faces.new(end).material_index = mat


def pipe(bm, pts, r, mat, collars=COPPER, every=.9):
    """Round pipe through points, with a joint at each corner and collars along the runs."""
    pts = [Vector(p) for p in pts]
    for a, b in zip(pts, pts[1:]):
        length = (b - a).length
        q = axis(*a, b - a)
        lathe(bm, q, [(r, 0), (r, length)], 14, mat)
        n = max(2, int(length / every) + 1)
        for k in range(1, n):
            z = length * k / n
            lathe(bm, q, [(r * .9, z - .03), (r * 1.18, z - .03), (r * 1.18, z + .03), (r * .9, z + .03)], 14, collars, ring=True)
    for p in pts[1:-1]:
        lathe(bm, T(p), [(.001, -r * 1.16), (r * .82, -r * .82), (r * 1.16, 0), (r * .82, r * .82), (.001, r * 1.16)], 14, collars)


def rail(bm, a, b, z, gap=1.1):
    a, b = Vector((*a, z)), Vector((*b, z))
    n = max(1, round((b - a).length / gap))
    for h, w in ((1.05, .045), (.55, .03)):
        beam(bm, I, a + Vector((0, 0, h)), b + Vector((0, 0, h)), w, COPPER)
    for k in range(n + 1):
        p = a.lerp(b, k / n)
        beam(bm, I, p, p + Vector((0, 0, 1.05)), .04, FRAME)
    beam(bm, I, a + Vector((0, 0, .06)), b + Vector((0, 0, .06)), .05, HULL)


def chair(room, name, m):
    bm = bmesh.new()
    lathe(bm, I, [(.24, 0), (.24, .03), (.07, .06), (.06, .33), (.16, .36)], 20, FRAME)
    box(bm, I, (0, -.03, .385), (.46, .46, .07), CLOTH, .03)
    back = T((0, .205, .74)) @ R(rad(-6), 4, "X")
    box(bm, back, (0, 0, 0), (.42, .06, .62), CLOTH, .025)
    box(bm, back, (0, .045, 0), (.46, .04, .68), HULL, .02)
    box(bm, back, (0, .07, .10), (.10, .02, .30), COPPER, .008)
    beam(bm, I, (0, .19, .36), (0, .24, .56), .07, FRAME)
    finish(bm, name, room, m)
    collider("Collision_" + name, room, (0, .05, .45), (.48, .56, .90), m)


def lines(bm, m, n, width, seed=1):
    """The College's layered writing, as abstract strokes on a panel facing local Z."""
    for k in range(n):
        w = width * (.45 + .5 * (((k * 7 + seed * 3) % 5) / 5))
        box(bm, m, (-width / 2 + w / 2, -.05 * k, 0), (w, .010, .006), LILAC if (k + seed) % 4 else LAMP)


# ================================================================ pictures
def person(clip, part, m, path="lorune_crew.glb", resting=False):
    """One posed figure, baked to a plain mesh from the finished character file. Resting lays the arms along the sides."""
    old = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(HERE, path))
    new = [o for o in bpy.data.objects if o not in old]
    rig = next(o for o in new if o.type == "ARMATURE")
    bodies = [o for o in rig.children_recursive if o.type == "MESH" and o.find_armature()]      # body and head
    rig.animation_data.action = None
    track = next(t for t in rig.animation_data.nla_tracks if t.name == clip)
    for t in rig.animation_data.nla_tracks:
        t.mute, t.is_solo = t != track, False
    a, b = track.strips[0].frame_start, track.strips[0].frame_end
    scene.frame_set(round(a + (b - a) * part))
    bpy.context.view_layer.update()
    if resting:
        held = {b.name: b.matrix_basis.copy() for b in rig.pose.bones}
        for t in rig.animation_data.nla_tracks:
            t.mute = True
        for b in rig.pose.bones:
            b.matrix_basis = held[b.name]
        bpy.context.view_layer.update()
        turn, bones = rig.matrix_world.to_3x3().inverted(), rig.pose.bones
        for e, side in ((1, "L"), (-1, "R")):
            for name, nxt, way in (("upper_arm", "forearm", (e * .22, .02, -1)), ("forearm", "hand", (e * .02, -.02, -1)), ("hand", "fingers", (0, -.03, -1))):
                b, c = bones[f"{name}_{side}"], bones[f"{nxt}_{side}"]
                q = (c.head - b.head).rotation_difference(turn @ Vector(way)).to_matrix().to_4x4()
                b.matrix = T(b.head) @ q @ T(-b.head) @ b.matrix
                bpy.context.view_layer.update()
    made = []
    for body in bodies:
        if body.data.shape_keys and body.data.shape_keys.animation_data:
            for t in body.data.shape_keys.animation_data.nla_tracks:
                t.mute = True
        ev = body.evaluated_get(bpy.context.evaluated_depsgraph_get())
        me = bpy.data.meshes.new_from_object(ev)
        me.transform(ev.matrix_world)
        made.append(link(bpy.data.objects.new("Person " + clip, me), matrix=m))
    for o in new:
        bpy.data.objects.remove(o)
    bpy.ops.object.select_all(action="DESELECT")
    for o in made:
        o.select_set(True)
    bpy.context.view_layer.objects.active = made[0]
    if len(made) > 1:
        bpy.ops.object.join()
    return made[0]


def light(loc, energy, size, color, toward=(0, 0, -1)):
    d = bpy.data.lights.new("Lamp", "AREA")
    d.energy, d.size, d.color = energy, size, color
    o = link(bpy.data.objects.new("Lamp", d))
    o.location, o.rotation_euler = loc, Vector(toward).to_track_quat("-Z", "Y").to_euler()
    return o


def play(room, clip=None, frame=0):
    """Shows one clip of the room at a frame; everything else rests."""
    for o in room.children_recursive:
        if o.animation_data:
            for t in o.animation_data.nla_tracks:
                t.mute = t.name != clip
    kit.rest_pose(room)
    scene.frame_set(frame + 1)


def studio(gray):
    w = bpy.data.worlds.new("Room")
    scene.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (*gray, 1)
    scene.camera = link(bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera")))
    scene.camera.data.clip_start = .03
    scene.render.engine = "BLENDER_EEVEE_NEXT"
    scene.eevee.taa_render_samples = 48 if FULL else 16
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.render.resolution_x, scene.render.resolution_y = (1600, 900) if FULL else (800, 450)


def shoot(name, loc, target, lens):
    cam = scene.camera
    cam.location, cam.data.lens = loc, lens
    cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = os.path.join(HERE, "renders", name + ".png")
    bpy.ops.render.render(write_still=True)


def tree(o, lift=0.0):
    return BVHTree.FromPolygons([o.matrix_world @ v.co + Vector((0, 0, lift)) for v in o.data.vertices], [p.vertices[:] for p in o.data.polygons])


def report(room, people):
    parts = [o for o in room.children_recursive if o.type == "MESH" and not o.hide_render]
    total = 0
    for o in parts:
        o.data.calc_loop_triangles()
        total += len(o.data.loop_triangles)
    print("TRIANGLES", room.name, total, "materials", len({m.name for o in parts for m in o.data.materials}))
    print("LARGEST", sorted(((len(o.data.loop_triangles), o.name) for o in parts), reverse=True)[:6])
    bpy.context.view_layer.update()
    solid = {o.name: tree(o) for o in parts}       # soles rest exactly on the floor, so people are tested 4 mm above it
    print("FIT", sorted((k.name, n) for k in people for n, s in solid.items() if s.overlap(tree(k, .004))) or "no contact")
