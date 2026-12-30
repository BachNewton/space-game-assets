"""The Pellin body: skeleton, proportions, skinning and posing. build_character.py, build_eva_suit.py and the pictures
that need a crew member import it. Feet at the origin, facing -Y, 1.46 m tall, +X is the left side."""
import json
import sys

from loose_tide_kit import *                     # noqa: F403
sys.path.append(os.path.join(HERE, "..", "tools"))
import face_species                              # noqa: E402
import head_model                                # noqa: E402
from mathutils import Quaternion

HIP, KNEE, ANKLE = .72, .385, .065
SHOULDER, ARM = V((.124, 0, 1.072)), V((.7071, 0, -.7071))           # arms rest at 45 degrees
UPPER, FORE, PALM = .255, .250, .092                                 # segment lengths
X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)
ELBOW, TWIST = (-.7071, 0, -.7071), tuple(ARM)                       # flexing forwards; turning the palm (left arm)

BONES = {"hips": ((0, 0, HIP), (0, 0, .82), None), "spine": ((0, 0, .82), (0, 0, .94), "hips"),
         "chest": ((0, 0, .94), (0, 0, 1.12), "spine"), "neck": ((0, 0, 1.12), (0, 0, 1.205), "chest"),
         "head": ((0, 0, 1.205), (0, 0, 1.44), "neck")}
for _t, _s in (("L", 1), ("R", -1)):
    def _p(v, s=_s):
        return (s * v[0], v[1], v[2])
    _j = [SHOULDER + ARM * k for k in (0, UPPER, UPPER + FORE, UPPER + FORE + PALM, UPPER + FORE + PALM + .045, UPPER + FORE + PALM + .095)]
    BONES[f"shoulder_{_t}"] = (_p((.03, 0, 1.075)), _p(SHOULDER), "chest")
    for _n, _a, _b, _q in (("upper_arm", 0, 1, "shoulder"), ("forearm", 1, 2, "upper_arm"), ("hand", 2, 3, "forearm"),
                           ("fingers", 3, 4, "hand"), ("fingertips", 4, 5, "fingers")):
        BONES[f"{_n}_{_t}"] = (_p(_j[_a]), _p(_j[_b]), f"{_q}_{_t}")
    BONES[f"thigh_{_t}"] = (_p((.074, 0, HIP)), _p((.080, -.006, KNEE)), "hips")
    BONES[f"shin_{_t}"] = (_p((.080, -.006, KNEE)), _p((.083, .008, ANKLE)), f"thigh_{_t}")
    BONES[f"foot_{_t}"] = (_p((.083, .008, ANKLE)), _p((.086, -.13, .02)), f"shin_{_t}")

# cross sections: height, half width, half depth, depth offset
TORSO = [(.650, .070, .066, .006), (.668, .112, .086, .006), (.72, .137, .096, .005), (.80, .122, .087, .003), (.87, .110, .079, 0),
         (.95, .122, .083, -.002), (1.03, .140, .087, 0), (1.080, .142, .078, .004), (1.110, .098, .064, .006), (1.135, .052, .050, .006)]



class Skin:
    """Collects smooth closed shapes, each tied to the bones allowed to move it."""

    def __init__(self, mats):
        self.bm, self.owners, self.mats = bmesh.new(), [], mats

    def loops(self, rows, mat, bones, cap=True, closed=True):
        vs = [[self.bm.verts.new(p) for p in row] for row in rows]
        n = len(vs[0])
        for a, b in zip(vs, vs[1:]):
            for k in range(n if closed else n - 1):
                f = self.bm.faces.new((a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]))
                f.material_index, f.smooth = mat, True
        if cap:
            for end in (vs[0], vs[-1]):
                f = self.bm.faces.new(end)
                f.material_index, f.smooth = mat, True
        self.owners.append(([v for row in vs for v in row], bones))

    def stack(self, rows, mat, bones, x=0.0, sides=28, per=4, cap=True, grow=0.0):
        self.loops([[V((x + (a + grow) * math.cos(t), c + (b + grow) * math.sin(t), z)) for t in turn(sides)] for z, a, b, c in smooth(rows, per)],
                   mat, bones, cap)

    def tube(self, o, d, rows, mat, bones, wide=(0, 1, 0), sides=16, per=3, cap=True):
        """rows: distance along d, radius along wide, radius across it."""
        d, wide = V(d).normalized(), V(wide)
        w = d.cross(wide).normalized()
        self.loops([[V(o) + d * t + wide * (a * math.cos(k)) + w * (b * math.sin(k)) for k in turn(sides)] for t, a, b in smooth(rows, per)],
                   mat, bones, cap)

    def blob(self, c, size, mat, bones, rot=None, u=18, v=11):
        m = Matrix.Translation(c) @ (rot or Matrix()) @ Matrix.Diagonal((*size, 1))
        geo = bmesh.ops.create_uvsphere(self.bm, u_segments=u, v_segments=v, radius=1, matrix=m)
        for f in {f for q in geo["verts"] for f in q.link_faces}:
            f.material_index, f.smooth = mat, True
        self.owners.append((geo["verts"], bones))

    def part(self, make, bones):
        """Adds hard parts drawn by any kit function: make(bm)."""
        self.bm.verts.index_update()
        old = set(self.bm.verts)
        make(self.bm)
        self.owners.append(([v for v in self.bm.verts if v not in old], bones))

    def build(self, name, rig):
        """Mesh with UVs, at most four influences per vertex, bound to rig."""
        bm = self.bm
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.verts.index_update()
        groups = {}
        for verts, bones in self.owners:
            co = np.array([v.co for v in verts])
            w = np.empty((len(verts), len(bones)))
            for j, b in enumerate(bones):
                a, c = (np.array(q) for q in BONES[b][:2])
                ab = c - a
                t = np.clip((co - a) @ ab / (ab @ ab), 0, 1)
                w[:, j] = 1 / np.maximum(np.linalg.norm(co - (a + t[:, None] * ab), axis=1), .004) ** 5
            if len(bones) > 4:
                w[w < np.sort(w, 1)[:, -4][:, None]] = 0
            w /= w.sum(1)[:, None]
            w[w < .01] = 0
            for v, row in zip(verts, w):
                for b, x in zip(bones, row):
                    if x:
                        groups.setdefault(b, []).append((v.index, x))
        mesh = bpy.data.meshes.new(name)
        bm.to_mesh(mesh)
        bm.free()
        mesh.set_sharp_from_angle(angle=math.radians(42))
        for m in self.mats:
            mesh.materials.append(m)
        ob = link(bpy.data.objects.new(name, mesh), rig)
        for b, items in groups.items():
            g = ob.vertex_groups.new(name=b)
            for i, x in items:
                g.add([i], x, "REPLACE")
        bpy.ops.object.select_all(action="DESELECT")
        bpy.context.view_layer.objects.active = ob
        ob.select_set(True)
        bpy.ops.object.material_slot_remove_unused()
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=.003)
        bpy.ops.object.mode_set(mode="OBJECT")
        ob.modifiers.new("Armature", "ARMATURE").object = rig
        return ob


def turn(n):
    return [2 * math.pi * k / n for k in range(n)]


def smooth(rows, per):
    out = []
    for i in range(len(rows) - 1):
        q = [rows[min(max(k, 0), len(rows) - 1)] for k in (i - 1, i, i + 1, i + 2)]
        out += [catmull(*q, j / per) for j in range(per)]
    return out + [list(rows[-1])]


def on(rows, z, ang, grow=0.0):
    """Point on a stack of cross sections; ang -90 degrees is the front."""
    fine = smooth(rows, 12)
    for a, b in zip(fine, fine[1:]):
        if a[0] <= z <= b[0]:
            u = (z - a[0]) / max(b[0] - a[0], 1e-9)
            _, rx, ry, c = [p + (q - p) * u for p, q in zip(a, b)]
            return V(((rx + grow) * math.cos(ang), c + (ry + grow) * math.sin(ang), z))
    raise ValueError(z)


def rig(name):
    arm = link(bpy.data.objects.new(name, bpy.data.armatures.new(name)), None)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    for n, (h, t, parent) in BONES.items():
        eb = arm.data.edit_bones.new(n)
        eb.head, eb.tail = h, t
        if parent:
            eb.parent = arm.data.edit_bones[parent]
    bpy.ops.object.mode_set(mode="OBJECT")
    arm.animation_data_create()
    offset[arm] = V()
    return arm


def attach(rig_ob, bone, name, loc, fwd, up=(0, 0, 1), size=.08):
    """Empty riding on a bone, placed in the rest pose: -Y along fwd, +Z towards up."""
    ob = link(bpy.data.objects.new(name, None), rig_ob)
    ob.empty_display_type, ob.empty_display_size = "ARROWS", size
    f, u = V(fwd).normalized(), V(up)
    x = (-f).cross(u).normalized()
    ob.parent_type, ob.parent_bone = "BONE", bone
    bpy.context.view_layer.update()
    ob.matrix_world = rig_ob.matrix_world @ basis(loc, x, -f, x.cross(-f))
    return ob


def hands(rig_ob):
    """Hand_L and Hand_R sit in the palm: -Y points where the hand points, +Z to the thumb side."""
    for t, s in (("L", 1), ("R", -1)):
        d = V((s * ARM.x, 0, ARM.z))
        n = V((-s * .7071, 0, -.7071))
        attach(rig_ob, f"hand_{t}", f"Hand_{t}", V((s * SHOULDER.x, 0, SHOULDER.z)) + d * (UPPER + FORE + .072) + n * .030, d, (0, -1, 0))


def pair(**turns):
    """Mirrors turns given for the left limb: upper_arm=[(axis, degrees)] gives upper_arm_L and upper_arm_R."""
    out = {}
    for b, items in turns.items():
        out[b + "_L"] = items
        out[b + "_R"] = [((a[0], -a[1], -a[2]), deg) for a, deg in items]
    return out


def pose(arm, turns, frame=None, move=(0, 0, 0)):
    """turns: bone -> [(rest-pose axis, degrees), ...], applied in order. move shifts the hips, in metres."""
    for pb in arm.pose.bones:
        pb.rotation_mode = "QUATERNION"
        rest = pb.bone.matrix_local.to_quaternion()
        q = Quaternion()
        for axis, deg in turns.get(pb.name, ()):
            q = Quaternion(axis, math.radians(deg)) @ q
        pb.rotation_quaternion = rest.inverted() @ q @ rest
        if frame is not None:
            pb.keyframe_insert("rotation_quaternion", frame=frame)
    hips = arm.pose.bones["hips"]
    hips.location = hips.bone.matrix_local.to_3x3().inverted() @ V(move)
    if frame is not None:
        hips.keyframe_insert("location", frame=frame)


def body_clip(arm, name, keys):
    """keys: (frame, turns) or (frame, turns, hip shift)."""
    act = arm.animation_data.action = bpy.data.actions.new(name)
    for f, turns, *move in keys:
        pose(arm, turns, f, *move)
    slot = arm.animation_data.action_slot
    track = arm.animation_data.nla_tracks.new()
    track.name = name
    st = track.strips.new(name, 1, act)
    if st.action_slot is None:
        st.action_slot = slot
    track.mute = True
    arm.animation_data.action = None


def stand(breath=0.0, look=0.0, sway=0.0):
    return {**pair(upper_arm=[(Y, 35 - breath)], forearm=[(ELBOW, 20)], fingers=[(Y, 18)], fingertips=[(Y, 18)], shoulder=[(Y, -breath * .8)]),
            "chest": [(X, breath * .7), (Y, sway)], "hips": [(Y, -sway * .6)], "head": [(X, -breath * .5), (Z, look)]}


GRIP = {"fingers": [(Y, 78)], "fingertips": [(Y, 88)]}


def seated(lean=0.0, reach=0.0, look=0.0, tap=0.0):
    """At a console, hands on the controls. The seat cushion is .40 m up."""
    return {**pair(thigh=[(X, -88)], shin=[(X, 84)], foot=[(X, 4)], upper_arm=[(Y, 33), (X, -30 - reach)], forearm=[(TWIST, 45), (ELBOW, 48)],
                   hand=[(TWIST, 40)], fingers=[(Y, 10 + tap)], fingertips=[(Y, 16)]),
            "spine": [(X, 3 + lean)], "neck": [(X, 4)], "head": [(X, 3), (Z, look)]}


SIT = (0, .02, -.262)                            # hip shift that goes with seated()


CHIN, GROWN = 1.196, 1.08                                            # height of the chin; size of the fleet's Pellin head on this body


def new_head(arm, tone="brick", tweaks=None, hair=None, clips=False):
    """The fleet's Pellin head with 27 morph targets, bound to the rig. tweaks change one person's face (guide, section 18).
    clips adds Mouth_Talk and Blink, for export only: leave them out where a picture sets the expression itself."""
    spec = face_species.dressed("pellin", tone, hair)
    spec["head"] = dict(spec["head"])
    for k, v in (tweaks or {}).items():
        spec["head"][k] = {**spec["head"].get(k, {}), **v} if isinstance(v, dict) else v
    half = spec["head"]["height"]
    middle = CHIN + half * GROWN
    ob = head_model.build("pellin", spec, floor=-(middle - 1.075) / GROWN, clips=clips)        # the neck ends inside the collar
    top = middle + max(v.co.z for v in ob.data.vertices) * GROWN
    head_model.attach(ob, arm, top, CHIN, y=-.006)
    ob.name = arm.name + "_Head"
    return ob


def skin_of(tone):
    return face_species.TONES["pellin"][tone][0]


def express(arm, **values):
    """Holds an expression for a picture, such as smile=.6 or viseme_aa=1, and stops the head's own clips."""
    for ob in arm.children_recursive:
        keys = ob.data.shape_keys if ob.type == "MESH" else None
        if keys:
            for t in keys.animation_data.nla_tracks if keys.animation_data else ():
                t.mute = True
            for k in keys.key_blocks[1:]:
                k.value = values.get(k.name, 0)


def write_tones(name):
    """Every Pellin skin tone as a face picture beside the model, with the matching hand and hair colors."""
    folder, info = os.path.join(HERE, name + "_tones"), {}
    os.makedirs(folder, exist_ok=True)
    for t in face_species.TONES["pellin"]:
        spec = face_species.dressed("pellin", t)
        m, _ = head_model.palette("t", head_model.colors(spec), False)
        im = next(n.image for n in m.node_tree.nodes if n.type == "TEX_IMAGE" and n.image.colorspace_settings.name == "sRGB")
        im.filepath_raw, im.file_format = os.path.join(folder, t + ".png"), "PNG"
        im.save()
        info[t] = dict(face_picture=f"{os.path.basename(folder)}/{t}.png", skin_linear=[round(c, 4) for c in spec["skin"]], hair_linear=[round(c, 4) for c in spec["hair"]])
        bpy.data.materials.remove(m)
    with open(os.path.join(HERE, name + ".tones.json"), "w", encoding="utf-8") as f:
        json.dump(info, f, indent=1)


def hand(s, t, sx, mat, fat=0.0, bones_to=("hand", "fingers", "fingertips")):
    """Large hand: palm, three fingers, thumb. fat thickens it for a glove."""
    d = V((sx * ARM.x, 0, ARM.z))
    o = V((sx * SHOULDER.x, 0, SHOULDER.z))
    h, f, e = (f"{b}_{t}" for b in bones_to)
    w0 = UPPER + FORE
    s.tube(o, d, [(w0 - .022, .022 + fat, .019 + fat), (w0 + .010, .029 + fat, .019 + fat), (w0 + .045, .043 + fat, .0185 + fat), (w0 + .078, .044 + fat, .0165 + fat),
                  (w0 + .098, .036 + fat, .011 + fat)], mat, [h])
    for i, L in enumerate((.088, .096, .084)):
        base = o + d * (w0 + .084) + V((0, (i - 1) * (.0285 + fat * 1.6), 0))
        s.tube(base, d + V((0, (i - 1) * .06, 0)), [(0, .0135 + fat, .0130 + fat), (L * .45, .0128 + fat, .0120 + fat), (L * .85, .0112 + fat, .0100 + fat), (L, .004 + fat, .004 + fat)],
               mat, [h, f, e], sides=12)
    s.tube(o + d * (w0 + .026) + V((0, -.026, 0)), d + V((0, -.85, 0)), [(0, .017 + fat, .015 + fat), (.030, .0148 + fat, .0138 + fat), (.062, .0122 + fat, .0110 + fat), (.075, .004 + fat, .004 + fat)],
           mat, [h], wide=V((0, 1, 0)).cross(d).normalized(), sides=12)


def studio(scene, aim_z=.75, portrait=True):
    """Plain mid-gray studio with soft lights for people and tools. Returns the camera."""
    w = scene.world = bpy.data.worlds.new("Studio")
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs["Color"].default_value = (.20, .205, .215, 1)
    w.node_tree.nodes["Background"].inputs["Strength"].default_value = .9
    m = material("Studio floor", (.20, .205, .215), 0, .95)
    rows = [(-30, 0), (2.4, 0), (3.0, .08), (3.5, .32), (3.8, .8), (3.9, 1.6), (3.9, 14)]             # floor curving up into a backdrop
    bm = bmesh.new()
    vs = [[bm.verts.new((x, y, z)) for x in (-30, 30)] for y, z in rows]
    for a, b in zip(vs, vs[1:]):
        bm.faces.new((a[0], a[1], b[1], b[0])).smooth = True
    mesh = bpy.data.meshes.new("StudioFloor")
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(m)
    link(bpy.data.objects.new("StudioFloor", mesh), None)
    for loc, e, size, col in (((-2.2, -3.0, 3.2), 150, 1.8, (1, .94, .87)), ((3.0, -2.0, 1.8), 35, 2.5, (.82, .89, 1)), ((1.6, 2.2, 3.0), 90, 1.2, (.75, .86, 1))):
        light("Studio", "AREA", e, col, loc, V((0, 0, aim_z)) - V(loc), size=size).parent = bpy.data.objects["StudioFloor"]
    cam = camera(scene)
    if portrait:
        scene.render.resolution_x, scene.render.resolution_y = 900, 1200
    return cam


def turn_backdrop(yaw):
    """Swings the backdrop round so it stays behind the subject; yaw 0 suits a camera on the -Y side."""
    bpy.data.objects["StudioFloor"].rotation_euler = (0, 0, yaw)


def look(cam, frm, at, lens=70):
    cam.data.lens = lens
    cam.location = frm
    if "StudioFloor" in bpy.data.objects:
        turn_backdrop(math.atan2(at[1] - frm[1], at[0] - frm[0]) - math.pi / 2)
    toward(cam, V(at) - V(frm))
