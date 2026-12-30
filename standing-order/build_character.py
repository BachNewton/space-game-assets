"""Builds a Stelk official of the Directorate, crew of the Standing Order.

Run:  python ../tools/run_blender.py build_character.py [--draft]

Writes stelk_crew.blend, stelk_crew.glb, its skin tones and renders/8 to 11. Metres, feet at z = 0, facing -Y.
Run ../tools/movement.py on the .glb afterwards with movement.json.
The Stelk stand very straight: square shoulders, a square-chinned head with hard plates on cheekbone and jaw, grey-green skin.
The head comes from ../tools/head_model.py. build_eva_suit.py and build_civilians.py reuse everything above the CREW line:
skeleton, weights, head, clips and studio.
"""
import json
import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Quaternion, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
DRAFT = "--draft" in sys.argv
sys.path.insert(0, os.path.join(HERE, "..", "tools"))
os.makedirs(os.path.join(HERE, "renders"), exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.fps = 30
X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)
MATS = []


def material(name, color, metallic=0.0, rough=0.6, glow=0.0, alpha=1.0):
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
    m.use_backface_culling = False
    MATS.append(m)
    return len(MATS) - 1


SKIN = material("Stelk skin", (.33, .40, .35), 0, .6)
EYE = material("Black glass", (.012, .013, .016), 0, .15)
OCHRE = material("Ochre", (.62, .30, .035), .1, .5)
STEEL = material("Dull steel", (.42, .43, .42), .9, .35)

# ---------------------------------------------------------------- skeleton: head, tail, parent
SHOULDER, ARM = Vector((.206, .006, 1.440)), Vector((.085, 0, -1)).normalized()
at_arm = lambda t: tuple(SHOULDER + ARM * t)
BONES = {
    "hips": ((0, 0, .97), (0, 0, 1.09), None),
    "spine": ((0, 0, 1.09), (0, 0, 1.28), "hips"),
    "chest": ((0, 0, 1.28), (0, .006, 1.505), "spine"),
    "neck": ((0, .006, 1.505), (0, .004, 1.585), "chest"),
    "head": ((0, .004, 1.585), (0, .004, 1.85), "neck"),
    "shoulder_L": ((.05, .006, 1.45), tuple(SHOULDER), "chest"),
    "upper_arm_L": (tuple(SHOULDER), at_arm(.29), "shoulder_L"),
    "forearm_L": (at_arm(.29), at_arm(.555), "upper_arm_L"),
    "hand_L": (at_arm(.555), at_arm(.655), "forearm_L"),
    "fingers_L": (at_arm(.655), at_arm(.700), "hand_L"),
    "fingertips_L": (at_arm(.700), at_arm(.745), "fingers_L"),
    "finger_index_L": ((at_arm(.655)[0], SHOULDER.y - .030, at_arm(.655)[2]), (at_arm(.740)[0], SHOULDER.y - .034, at_arm(.740)[2]), "hand_L"),
    "thigh_L": ((.100, 0, .95), (.106, -.004, .52), "hips"),
    "shin_L": ((.106, -.004, .52), (.110, .012, .10), "thigh_L"),
    "foot_L": ((.110, .012, .10), (.110, -.14, .03), "shin_L"),
}
for b, (h, t, p) in list(BONES.items()):
    if b.endswith("_L"):
        BONES[b[:-1] + "R"] = ((-h[0], *h[1:]), (-t[0], *t[1:]), p[:-1] + "R" if p.endswith("_L") else p)
BONES = {b: (Vector(h), Vector(t), p) for b, (h, t, p) in BONES.items()}

# ---------------------------------------------------------------- skinned shapes
bm = bmesh.new()
owners = []


def smooth_rows(rows, per):
    """Catmull-Rom through the rows, so few numbers give a smooth profile."""
    out, ext = [], lambda k: rows[min(max(k, 0), len(rows) - 1)]
    for i in range(len(rows) - 1):
        for j in range(per):
            u = j / per
            out.append([.5 * (2 * b + (c - a) * u + (2 * a - 5 * b + 4 * c - d) * u * u + (3 * b - a - 3 * c + d) * u ** 3)
                        for a, b, c, d in zip(ext(i - 1), ext(i), ext(i + 1), ext(i + 2))])
    return out + [list(rows[-1])]


def rounded(k, n, power):
    """Point k of n round a unit circle squared off by power: 2 is a circle, 4 a soft square."""
    a = 2 * math.pi * k / n
    c, s = math.cos(a), math.sin(a)
    r = (abs(c) ** power + abs(s) ** power) ** (-1 / power)
    return c * r, s * r


def loops_to_skin(loops, mat, bones, cap=True, closed=True):
    vs = [[bm.verts.new(p) for p in loop] for loop in loops]
    n = len(vs[0])
    for a, b in zip(vs, vs[1:]):
        for k in range(n if closed else n - 1):
            f = bm.faces.new((a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]))
            f.material_index, f.smooth = mat, True
    if cap:
        for end in (vs[0], vs[-1]):
            f = bm.faces.new(end)
            f.material_index, f.smooth = mat, True
    owners.append(([v for loop in vs for v in loop], bones))
    return vs


def stack(rows, mat, bones, x=0.0, sides=32, per=3, power=2.0, cap=True):
    """Upright form. rows: height, half width, half depth, y of the centre."""
    ring = [rounded(k, sides, power) for k in range(sides)]
    return loops_to_skin([[Vector((x + rx * c, yc + ry * s, z)) for c, s in ring] for z, rx, ry, yc in smooth_rows(rows, per)], mat, bones, cap)


def tube(origin, direction, rows, mat, bones, wide=Vector(Y), sides=18, per=3, power=2.0, cap=True):
    """Form along a direction. rows: distance, radius along wide, radius across it."""
    d = Vector(direction).normalized()
    v = d.cross(wide).normalized()
    ring = [rounded(k, sides, power) for k in range(sides)]
    return loops_to_skin([[origin + d * t + wide * (a * c) + v * (b * s) for c, s in ring] for t, a, b in smooth_rows(rows, per)], mat, bones, cap)


def blob(center, size, mat, bones, rot=Matrix(), u=18, v=10):
    geo = bmesh.ops.create_uvsphere(bm, u_segments=u, v_segments=v, radius=1,
                                    matrix=Matrix.Translation(center) @ rot @ Matrix.Diagonal((*size, 1)))
    for f in {f for q in geo["verts"] for f in q.link_faces}:
        f.material_index, f.smooth = mat, True
    owners.append((geo["verts"], bones))


def block(center, size, mat, bones, rot=Matrix(), bevel=0.0):
    geo = bmesh.ops.create_cube(bm, size=1, matrix=Matrix.Translation(center) @ rot @ Matrix.Diagonal((*size, 1)))
    vs = geo["verts"]
    if bevel:
        out = bmesh.ops.bevel(bm, geom=list({e for v in vs for e in v.link_edges}), offset=bevel, segments=2, affect="EDGES", profile=.5)
        vs = list({v for f in out["faces"] for v in f.verts} | {v for v in vs if v.is_valid})
    for f in {f for q in vs for f in q.link_faces}:
        f.material_index = mat
    owners.append((vs, bones))


def side_rows(rows, z):
    fine = smooth_rows(rows, 12)
    z = min(max(z, fine[0][0]), fine[-1][0])
    for a, b in zip(fine, fine[1:]):
        if a[0] <= z <= b[0]:
            u = (z - a[0]) / max(b[0] - a[0], 1e-9)
            return [p + (q - p) * u for p, q in zip(a, b)]
    return fine[-1]


def limb_weight(p, name):
    a, b, _ = BONES[name]
    ab = b - a
    t = min(max((p - a).dot(ab) / ab.length_squared, 0), 1)
    return 1 / max((p - (a + ab * t)).length, .004) ** 5


def finger_weight(p, bones):
    """Fingers fold at two knuckles, measured along the hand however far a finger sits to the side."""
    a = Vector((abs(p.x), p.y, p.z)) - SHOULDER
    s, out, left = a.dot(ARM), {}, 1.0
    for bone, joint in zip(bones, (.658, .700)):
        past = min(max((s - joint) / .014 + .5, 0), 1)
        out[bone] = left * (1 - past)
        left *= past
    out[bones[-1]] = out.get(bones[-1], 0) + left
    return {b: w + 1e-6 for b, w in out.items()}


def finish(name, rig_name, skirt=None):
    """Turns the shapes into one skinned mesh on the shared skeleton. skirt: (top, bottom) heights of a coat hem."""
    global bm
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.verts.index_update()
    groups = {}
    for verts, bones in owners:
        for v in verts:
            if not v.is_valid:
                continue
            if bones == ["skirt"]:             # the hem travels with both thighs, so it folds when seated
                back = min(max(.5 + v.co.y / .12, 0), 1)                          # a sharp fold in the lap, a soft one behind
                foot_ = skirt[0] - .045 + (skirt[1] - skirt[0] + .045) * back * back * (3 - 2 * back)
                u = min(max((skirt[0] - .01 - v.co.z) / (skirt[0] - .01 - foot_), 0), 1)
                side = min(max(.5 + v.co.x / .12, 0), 1)
                w = {"hips": 1 - u, "thigh_L": u * side, "thigh_R": u * (1 - side)}
                if v.co.z > 1.04:
                    w = {b: limb_weight(v.co, b) for b in ("hips", "spine", "chest")}
            elif any(b.startswith("finger") for b in bones):
                w = finger_weight(v.co, bones)
            else:
                w = {b: limb_weight(v.co, b) for b in bones}
            top = sorted(w.items(), key=lambda i: -i[1])[:4]
            total = sum(x for _, x in top)
            for b, x in top:
                if x / total > .01:
                    groups.setdefault(b, []).append((v.index, x / total))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    bm = bmesh.new()
    owners.clear()
    me.set_sharp_from_angle(angle=math.radians(40))
    for m in MATS:
        me.materials.append(m)
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    for b, items in groups.items():
        g = ob.vertex_groups.new(name=b)
        for i, x in items:
            g.add([i], x, "REPLACE")
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=.003)
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.material_slot_remove_unused()
    rig = bpy.data.objects.get(rig_name)
    if not rig:
        rig = bpy.data.objects.new(rig_name, bpy.data.armatures.new(rig_name))
        bpy.context.collection.objects.link(rig)
        bpy.context.view_layer.objects.active = rig
        bpy.ops.object.mode_set(mode="EDIT")
        for b, (h, t, p) in BONES.items():
            eb = rig.data.edit_bones.new(b)
            eb.head, eb.tail = h, t
            if p:
                eb.parent = rig.data.edit_bones[p]
        bpy.ops.object.mode_set(mode="OBJECT")
        rig.animation_data_create()
    ob.parent = rig
    ob.modifiers.new("Armature", "ARMATURE").object = rig
    return rig, ob


def socket(rig, name, bone, p, turn=Quaternion()):
    """Empty that follows a bone; p is in the rest pose."""
    ob = bpy.data.objects.new(name, None)
    ob.empty_display_size = .08
    bpy.context.collection.objects.link(ob)
    ob.parent, ob.parent_type, ob.parent_bone = rig, "BONE", bone
    bpy.context.view_layer.update()
    ob.matrix_world = Matrix.Translation(p) @ turn.to_matrix().to_4x4()
    return ob


def hand_sockets(rig):
    """Grip centre inside the closed hand, turned as the equipment is: -Y runs out along the hand, +Z to the thumb side."""
    for t, s in (("L", 1), ("R", -1)):
        out, palm, thumb = Vector((s * ARM.x, 0, ARM.z)), Vector((s * ARM.z, 0, -ARM.x)), Vector((0, -1, 0))
        p = Vector((s * SHOULDER.x, SHOULDER.y, SHOULDER.z)) + out * (.555 + .072) + palm * .029
        turn = Matrix(((-out).cross(thumb), -out, thumb)).transposed().to_quaternion()
        socket(rig, f"Hand_{t}", f"hand_{t}", p, turn)


# ---------------------------------------------------------------- poses and clips
def pose(rig, frame, aims=None, turns=None, drop=0.0, shift=(0, 0)):
    """aims: bone -> world direction it should point along. turns: bone -> [(world axis, degrees)] added to its parent's turn.
    drop lowers the hips; shift moves them sideways and fore-aft."""
    world, aims = {}, dict(aims or {})
    for t in "LR":                             # the index finger goes with the others unless it is aimed on its own
        if f"fingers_{t}" in aims:
            aims.setdefault(f"finger_index_{t}", aims[f"fingers_{t}"])
    for name, (h, t, parent) in BONES.items():
        up = world.get(parent, Quaternion())
        if aims and name in aims:
            q = (up @ (t - h)).normalized().rotation_difference(Vector(aims[name]).normalized()) @ up
        else:
            q = up
        for axis, deg in (turns or {}).get(name, ()):
            q = Quaternion(axis, math.radians(deg)) @ q
        world[name] = q
        pb = rig.pose.bones[name]
        pb.rotation_mode = "QUATERNION"
        rest = pb.bone.matrix_local.to_quaternion()
        pb.rotation_quaternion = rest.inverted() @ (up.inverted() @ q) @ rest
        pb.keyframe_insert("rotation_quaternion", frame=frame)
    hips = rig.pose.bones["hips"]
    hips.location = hips.bone.matrix_local.to_quaternion().inverted() @ Vector((shift[0], shift[1], -drop))
    hips.keyframe_insert("location", frame=frame)


def clip(rig, name, keys):
    """keys: [(frame, dict of pose arguments)]"""
    rig.animation_data.action = bpy.data.actions.new(name)
    for f, k in keys:
        pose(rig, f, **k)
    act, slot = rig.animation_data.action, rig.animation_data.action_slot
    track = rig.animation_data.nla_tracks.new()
    track.name = name
    st = track.strips.new(name, 1, act)
    if st.action_slot is None:
        st.action_slot = slot
    track.mute = True
    rig.animation_data.action = None
    return act, slot


def show(rig, which, frame):
    rig.animation_data.action, rig.animation_data.action_slot = which
    scene.frame_set(frame)


def both(name, x, y, z):
    """The same aim for left and right, mirrored."""
    return {f"{name}_L": (x, y, z), f"{name}_R": (-x, y, z)}


def export_rig(rig, filename, last):
    rig.animation_data.action = None
    tracks = [t for ob in [rig, *[o.data.shape_keys for o in rig.children if o.type == "MESH" and o.data.shape_keys]]
              for t in ob.animation_data.nla_tracks]
    for t in tracks:
        t.mute = False
    bpy.ops.object.select_all(action="DESELECT")
    for ob in [rig, *rig.children_recursive]:
        ob.select_set(True)
    scene.frame_start, scene.frame_end = 1, last
    scene.frame_set(1)
    bpy.ops.export_scene.gltf(filepath=os.path.join(HERE, filename), export_format="GLB", use_selection=True,
                              export_animations=True, export_animation_mode="NLA_TRACKS",
                              export_morph=True, export_apply=False, export_optimize_animation_size=False)
    for t in tracks:
        t.mute = True


def count(rig):
    n = 0
    for ob in rig.children_recursive:
        if ob.type == "MESH":
            ob.data.calc_loop_triangles()
            n += len(ob.data.loop_triangles)
            worst = max(len([g for g in v.groups if g.weight > 0]) for v in ob.data.vertices)
            print("PART", ob.name, len(ob.data.loop_triangles), "influences", worst)
    return n


# ---------------------------------------------------------------- the Stelk head: talking face from the shared tools
def stelk_head(rig, tone=None, tweaks=None, top=1.862, chin=1.600, low=1.462, y=0.0):
    """Adds the head to a rig. top: crown with hair, low: where the neck ends inside the collar. tweaks change one person's face."""
    from face_species import dressed
    from head_model import attach, build
    spec = dressed("stelk", tone)
    head = spec["head"] = dict(spec["head"])
    for k, v in (tweaks or {}).items():
        if k == "hair_color":
            spec["hair"] = v
        else:
            head[k] = head.get(k, {}) | v if isinstance(v, dict) and isinstance(head.get(k), dict) else v
    size = (top - chin) / (2 * head["height"] + head["hair"]["thick"])
    ob = build("stelk", spec, floor=-(chin + head["height"] * size - low) / size)
    ob.name = "StelkHead"
    attach(ob, rig, top, chin, y=y)
    MATS[SKIN].node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*spec["skin"], 1)
    for t in ob.data.shape_keys.animation_data.nla_tracks:
        t.mute = True
    return ob


def face(ob, **shapes):
    """Holds an expression for a picture: face(head, smile=.4, viseme_aa=.5)."""
    for k in ob.data.shape_keys.key_blocks[1:]:
        k.value = shapes.get(k.name, 0)


def write_tones(filename):
    """Every skin tone as a face picture with matching hand and hair colors, so a game can vary people."""
    from face_species import TONES, dressed
    from head_model import colors, palette
    stem, info = os.path.join(HERE, os.path.splitext(filename)[0]), {}
    os.makedirs(stem + "_tones", exist_ok=True)
    for t in TONES["stelk"]:
        d = dressed("stelk", t)
        m, _ = palette("t", colors(d), False)
        im = next(n.image for n in m.node_tree.nodes if n.type == "TEX_IMAGE" and n.image.colorspace_settings.name == "sRGB")
        im.filepath_raw, im.file_format = os.path.join(stem + "_tones", t + ".png"), "PNG"
        im.save()
        info[t] = dict(face_picture=f"{os.path.basename(stem)}_tones/{t}.png", skin_linear=[round(c, 4) for c in d["skin"]], hair_linear=[round(c, 4) for c in d["hair"]])
        bpy.data.materials.remove(m)
    json.dump(info, open(stem + ".tones.json", "w"), indent=1)


def cloth_hip(mat, half=.172, r=.108, at=(0, -.004, .945)):
    """A rounded hip inside a coat, centred on the leg joint: it keeps the coat full where cloth folds in on a seated person."""
    n, loops = 14, []
    for i in range(n + 1):
        u = -1 + 2 * i / n
        k = r * max(1 - abs(u) ** 5, .02) ** .5
        loops.append([Vector((at[0] + half * u, at[1] + k * math.cos(t), at[2] + k * math.sin(t))) for t in (2 * math.pi * j / 28 for j in range(28))])
    loops_to_skin(loops, mat, ["hips"])


def stelk_hand(mat, tag, sx, grow=0.0, start=.545):
    """Palm, four fingers and thumb. grow thickens everything for a glove."""
    m = lambda v: Vector((sx * v.x, v.y, v.z))
    o, d = m(SHOULDER), m(ARM)
    g = grow
    tube(o, d, [(start, .026 + g, .020 + g), (.585, .032 + g, .018 + g), (.62, .040 + g, .0165 + g), (.655, .041 + g, .0145 + g), (.672, .038 + g, .012 + g)],
         mat, [f"hand_{tag}"], sides=16, per=2, power=2.6)
    for i, length in enumerate((.070, .080, .077, .062)):
        base = o + d * .662 + Vector((0, (-.030 + i * .020) * (1 + g * 9), 0))
        tube(base, d + Vector((0, (i - 1.5) * .04, 0)), [(0, .0098 + g * .8, .0098 + g * .8), (length * .55, .0092 + g * .8, .0092 + g * .8), (length * .92, .008 + g * .7, .0078 + g * .7), (length + g, .004, .004)],
             mat, [f"hand_{tag}", f"finger_index_{tag}"] if i == 0 else [f"hand_{tag}", f"fingers_{tag}", f"fingertips_{tag}"], sides=10, per=2)
    tube(o + d * .585 + Vector((0, -.024 - g * .6, 0)), d + Vector((0, -.70, 0)),
         [(0, .014 + g, .014 + g), (.032, .0122 + g * .9, .0118 + g * .9), (.060, .010 + g * .8, .0095 + g * .8), (.070 + g, .004, .004)],
         mat, [f"hand_{tag}"], wide=Vector(Y).cross(d).normalized(), sides=10, per=2)


# ---------------------------------------------------------------- studio, not exported
def area(loc, energy, size, color, target=(0, 0, 1.1)):
    o = bpy.data.objects.new("Area", bpy.data.lights.new("Area", "AREA"))
    o.data.energy, o.data.size, o.data.color, o.location = energy, size, color, loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.collection.objects.link(o)
    return o


def studio():
    world = bpy.data.worlds.new("Studio")
    scene.world, world.use_nodes = world, True
    world.node_tree.nodes["Background"].inputs[0].default_value = (.15, .15, .15, 1)
    area((-1.9, -2.8, 2.9), 92, 1.3, (1, .95, .84))
    area((2.6, -1.6, 1.7), 24, 2, (.75, .86, 1))
    area((1.2, 2.6, 2.7), 90, 1.4, (.95, 1, .88))
    bpy.ops.mesh.primitive_plane_add(size=60)
    bpy.context.object.name = "Studio floor"
    bpy.context.object.data.materials.append(MATS[material("Floor", (.12, .12, .12), 0, .85, 1.6)])
    MATS.pop()
    cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
    bpy.context.collection.objects.link(cam)
    scene.camera = cam
    scene.render.engine = "BLENDER_EEVEE_NEXT"
    scene.eevee.taa_render_samples = 16 if DRAFT else 48
    scene.render.resolution_percentage = 50 if DRAFT else 100
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"


def shoot(name, loc, target, lens, size=(1200, 1200)):
    cam = scene.camera
    cam.location, cam.data.lens = loc, lens
    cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    scene.render.resolution_x, scene.render.resolution_y = size
    scene.render.filepath = os.path.join(HERE, "renders", name + ".png")
    bpy.ops.render.render(write_still=True)


# ================================================================ CREW
COAT = material("Coat olive", (.072, .082, .056), 0, .72)
DARK = material("Trousers and shoes", (.045, .050, .050), 0, .62)
PANEL = material("Coat panel grey", (.21, .22, .205), 0, .7)

TORSO = [(.70, .204, .150, .006), (.80, .196, .144, .004), (.92, .182, .134, .002), (1.04, .158, .122, 0), (1.12, .157, .120, 0), (1.24, .172, .126, 0),
         (1.36, .192, .130, .002), (1.43, .204, .124, .004), (1.462, .206, .104, .006), (1.482, .185, .084, .008), (1.503, .085, .070, .010)]
stack(TORSO, COAT, ["skirt"], sides=44, per=3, power=3.0)


def on_coat(x, z, grow=0.0):
    """Point on the front of the coat at x and z."""
    _, rx, ry, yc = side_rows(TORSO, z)
    return Vector((x, yc - (ry + grow) * (1 - min(abs(x) / rx, 1) ** 3) ** (1 / 3), z))


def coat_strip(x0, x1, z0, z1, grow, mat, bones=("skirt",), n=12):
    """Cloth panel or trim lying on the front of the coat."""
    loops = []
    for i in range(n + 1):
        z = z0 + (z1 - z0) * i / n
        loops.append([on_coat(x0, z, -.004), on_coat(x0, z, grow), on_coat((x0 + x1) / 2, z, grow), on_coat(x1, z, grow), on_coat(x1, z, -.004)])
    loops_to_skin(loops, mat, list(bones), cap=False, closed=False)


cloth_hip(COAT)
coat_strip(-.075, .030, .702, 1.472, .0045, PANEL, n=26)                       # wide plain front panel, closed on one side
for i in range(4):                                                            # flat square buttons down the closing edge
    p = on_coat(-.056, 1.38 - i * .125, .006)
    block(p, (.015, .006, .015), STEEL, ["skirt"], bevel=.002)
coat_strip(.080, .128, 1.335, 1.358, .005, OCHRE, n=2)                         # the one spot of color: a small registry tab
stack([(1.478, .071, .073, .010), (1.500, .066, .069, .010), (1.535, .063, .066, .009), (1.541, .058, .061, .009)], COAT, ["chest", "neck"], sides=32, per=2, power=2.6)
for tag, sx in (("L", 1), ("R", -1)):
    m = lambda v: Vector((sx * v.x, v.y, v.z))
    o, d = m(SHOULDER), m(ARM)
    arm = [f"upper_arm_{tag}", f"forearm_{tag}"]
    tube(o, d, [(-.030, .028, .026), (-.020, .050, .043), (.004, .060, .051), (.05, .061, .052), (.14, .055, .050), (.24, .050, .047), (.29, .048, .046),
                (.35, .048, .045), (.46, .043, .040), (.530, .042, .038), (.552, .042, .038)], COAT, [f"shoulder_{tag}", *arm], sides=22, power=2.7)
    tube(o, d, [(.505, .0445, .0405), (.510, .0465, .0425), (.548, .0465, .0425), (.555, .043, .039)], COAT, [f"forearm_{tag}"], sides=22, per=1, power=2.7)    # turned cuff
    for i in range(3):                         # grade marks: three small steel squares on the cuff
        p = o + d * .529 + Vector((sx * .0425, -.020 + i * .020, 0))
        block(p, (.004, .010, .010), STEEL, [f"forearm_{tag}"], bevel=.001)
    stelk_hand(SKIN, tag, sx)
    leg = [f"thigh_{tag}", f"shin_{tag}"]
    stack([(.075, .056, .064, .008), (.10, .055, .062, .010), (.24, .055, .060, .010), (.40, .060, .065, .004), (.52, .062, .067, -.002), (.66, .070, .078, 0), (.82, .072, .088, .002), (.95, .058, .080, .002)],
          DARK, leg, x=sx * .104, sides=22, power=2.4)
    stack([(0, .048, .130, -.046), (.010, .050, .134, -.046), (.030, .050, .132, -.045), (.055, .048, .114, -.035), (.085, .045, .080, -.012), (.120, .044, .054, .008)],
          DARK, [f"shin_{tag}", f"foot_{tag}"], x=sx * .110, sides=26, per=2, power=2.5)
rig, body = finish("StelkOfficial", "StelkRig", skirt=(.98, .80))
head = stelk_head(rig)
hand_sockets(rig)

# rigid stance; hands at the sides, breathing slow and shallow, one measured look each way
STAND = {**both("upper_arm", .10, .02, -1), **both("forearm", .07, -.05, -1), **both("hand", .05, -.06, -1)}
still = lambda b=0, l=0: dict(aims=STAND, turns={"chest": [(X, b * .8)], "neck": [(X, -b * .4)], "head": [(Z, l), (X, -b * .4)]})
idle = clip(rig, "Idle", [(1, still()), (31, still(1)), (46, still(.4, 9)), (68, still(.2, 9)), (91, still(1, -9)), (108, still(.3, -9)), (121, still())])
# hands go to the small of the back, then one short nod
BACK = {**both("upper_arm", .30, .40, -1), **both("forearm", -.95, .22, -.42), **both("hand", -1, .10, -.22), **both("fingers", -1, -.05, -.25)}
BACK["forearm_R"], BACK["hand_R"], BACK["fingers_R"] = (.95, .40, -.36), (1, .10, -.14), (1, -.12, -.2)
HALF = {**both("upper_arm", .50, .35, -1), **both("forearm", .25, .50, -1), **both("hand", .1, .4, -1)}
clasp = lambda n=0: dict(aims=BACK, turns={"chest": [(X, -1.5)], "neck": [(X, n * .3)], "head": [(X, n * .7)]})
greeting = clip(rig, "Greeting", [(1, still()), (13, dict(aims=HALF)), (26, clasp()), (36, clasp()), (44, clasp(17)), (54, clasp()), (68, clasp()), (80, dict(aims=HALF)), (92, still())])
# upright on a 0.46 m seat, forearms on the desk
SIT = {**both("thigh", .03, -1, -.02), **both("shin", .02, -.02, -1), **both("foot", .02, -1, -.45),
       **both("upper_arm", .16, -.42, -1), **both("forearm", -.12, -1, -.06), **both("hand", -.05, -1, -.10), **both("fingers", -.02, -1, -.22)}
sit = lambda b=0, l=0, t=0: dict(aims={**SIT, "hand_R": (.05, -1, -.10 + t)}, turns={"chest": [(X, b * .8)], "head": [(Z, l), (X, 5 - b * .4)]}, drop=.41)
seated = clip(rig, "Seated", [(1, sit()), (31, sit(1, 0, .10)), (45, sit(.7, 10)), (75, sit(.2, 10, .10)), (91, sit(1, -6)), (121, sit())])
export_rig(rig, "stelk_crew.glb", 121)
write_tones("stelk_crew.glb")

studio()
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "stelk_crew.blend"))
show(rig, idle, 1)
shoot("8_crew_front", (-1.35, -4.4, 1.40), (0, 0, .94), 74, (900, 1200))
shoot("10_crew_face", (-.42, -1.35, 1.74), (0, 0, 1.66), 70)
show(rig, greeting, 44)
shoot("11_crew_greeting", (-1.35, -4.4, 1.40), (0, 0, .94), 74, (900, 1200))
shoot("9_crew_back", (1.7, 4.2, 1.6), (0, 0, .94), 74, (900, 1200))
print("BUILD crew triangles", count(rig), "height", round(max(v.co.z for v in head.data.vertices), 3))
print("ALL DONE")
