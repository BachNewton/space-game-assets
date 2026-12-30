"""Builds the Second Memory, archive ship of the Palimpsest College, and its cutter, the Margin Note.

Run:  blender --background --factory-startup --python build_ship.py [-- --draft]

Writes second_memory.blend, second_memory.glb, margin_note.glb and renders/ next to this script.
Units are metres. The bow points along -Y in Blender, which the glTF exporter turns into +Z forward, Y up.

Purpose: knowledge, and the diplomacy of sharing it. The two archive hulls are by far the largest spaces;
the data cores ride in the most protected place aboard, and the weapons stow out of sight.

Layout: two broad ribbon hulls, moss outside and cream inside, wind one and a quarter turns round an open,
lit archive shaft. Their bows are the ship's two prows: the bridge above, the hangar below. Library galleries
bridge from the shaft to each ribbon. Aft come the shielded data cores, then the reactor hull with flush
radiators, wrapped by the three hinged copper field covers of the faster-than-light drive.
Port is +X and starboard is -X.
"""
import json
import math
import os
import re
import struct
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
DRAFT = "--draft" in sys.argv
VIEWS = [a for a in sys.argv[sys.argv.index("--") + 1:] if a[0].isdigit()] if "--" in sys.argv else []     # e.g. 1_hero 7_launch; none means all
NAME = "second_memory"
IDLE_LEN, SIG_LEN = 180, 210                  # clip lengths in frames at 30 fps; every clip starts at frame 1
I = Matrix()


# ---------------------------------------------------------------- mesh helpers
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


HULL, MOSS, COPPER, FRAME, SEAM, GLASS, LAMP, LILAC, RED, GREEN, NONE, GLOW, VEIL, FIELD, FLOW, EDGE = range(16)
RAD = SEAM
MATS = []


def noise2(h, w, scale, seed, shear=0.0):
    """Seamless soft noise, zero mean and unit spread, optionally drawn out along a diagonal."""
    v, u = np.meshgrid(np.fft.fftfreq(h) * h, np.fft.fftfreq(w) * w, indexing="ij")
    f = np.hypot(u, v + shear * u)
    amp = np.where(f > 0, (1 + (f / scale) ** 2) ** -1.3, 0)
    n = np.fft.ifft2(amp * np.exp(2j * np.pi * np.random.default_rng(seed).random((h, w)))).real
    return (n - n.mean()) / n.std()


def script_currents(h, w, seed):
    """The College's field: long flowing strands that bunch and part like lines of handwriting seen from far off."""
    veil = np.clip(.45 + .5 * noise2(h, w, 4, seed, 1), 0, 1)
    v = np.linspace(0, 1, h, endpoint=False)[:, None]
    u = np.linspace(0, 1, w, endpoint=False)[None, :]
    drift = noise2(h, w, 3, seed + 1) * .022
    strands = np.exp(-((np.sin(2 * np.pi * (11 * v + 2 * u + 11 * drift))) / .075) ** 2)
    fine = np.exp(-((np.sin(2 * np.pi * (16 * v + 3 * u + 13 * noise2(h, w, 3, seed + 2) * .022))) / .12) ** 2)
    broken = np.clip(noise2(h, w, 12, seed + 3, 1) * .7 + .35, 0, 1)
    return veil, strands * veil * broken + .5 * fine * veil ** 2 * (1 - broken)


def energy_material(name, w, h, alpha, glow, tint=((.40, .84), (.13, .66), (.92, 1.0))):
    """Lilac energy whose colour and opacity follow an h by w array, packed as a small PNG so glTF carries it."""
    a = np.clip(alpha, 0, 1)
    px = np.empty((h, w, 4), np.float32)
    for c, (low, high) in enumerate(tint):
        px[..., c] = low + (high - low) * a ** 1.4
    px[..., 3] = a
    img = bpy.data.images.new(name, w, h, alpha=True)
    img.pixels.foreach_set(px.ravel())
    img.file_format = "PNG"
    img.pack()
    m = material(name, (0, 0, 0), glow=glow)
    nt = m.node_tree
    b, tex = nt.nodes["Principled BSDF"], nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    for a_, b_ in (("Color", "Base Color"), ("Color", "Emission Color"), ("Alpha", "Alpha")):
        nt.links.new(tex.outputs[a_], b.inputs[b_])
    m.surface_render_method = "BLENDED"
    return m


def make_materials():
    MATS.extend([
        material("Cream plating", (0.64, 0.57, 0.43), 0.22, 0.46),
        material("Moss plating", (0.115, 0.180, 0.070), 0.25, 0.46),
        material("Aged copper", (0.50, 0.245, 0.135), 0.92, 0.36),
        material("Frame alloy", (0.20, 0.205, 0.20), 0.90, 0.40),
        material("Seams", (0.016, 0.018, 0.018), 0.3, 0.55),
        material("Smoked glass", (0.030, 0.027, 0.036), 0.4, 0.08),
        material("Cabin light", (1.0, 0.72, 0.42), glow=2.0),
        material("Lilac light", (0.36, 0.12, 1.0), glow=2.2),
        material("Port light", (1.0, 0.05, 0.03), glow=4.0),
        material("Starboard light", (0.03, 1.0, 0.15), glow=3.0),
        material("Collision (invisible)", (.3, .8, .3), alpha=0),
        material("Field glow", (0.42, 0.17, 1.0), glow=1.6, alpha=.22),
        material("Field veil", (0.42, 0.17, 1.0), glow=.7, alpha=.05),
    ])
    y, x = np.meshgrid(np.linspace(0, 1, 256), np.linspace(0, 1, 512), indexing="ij")
    rim = np.minimum(np.minimum(x, 1 - x) * 14, np.minimum(y, 1 - y) * 7)
    veil, wisps = script_currents(256, 512, 5)
    MATS.append(energy_material("Force field", 512, 256, .04 + .05 * veil + .10 * wisps + .55 * np.exp(-rim / .16), 1.5))
    veil, wisps = script_currents(1024, 1024, 21)
    PALE = ((.74, .97), (.56, .90), (.94, 1.0))
    MATS.append(energy_material("Shield flow", 1024, 1024, .012 * veil + .36 * wisps, 1.3, PALE))
    y = np.linspace(-1, 1, 64)[:, None] * np.ones((1, 256))
    MATS.append(energy_material("Shield edge", 256, 64, .34 * np.exp(-(np.abs(y) / .26) ** 1.2) * np.clip((1 - np.abs(y)) * 4, 0, 1), 1.3, PALE))


def box(bm, m, center, size, mat, bevel=0.0):
    geo = bmesh.ops.create_cube(bm, size=1, matrix=m @ Matrix.Translation(center) @ Matrix.Diagonal((*size, 1)))
    faces = {f for v in geo["verts"] for f in v.link_faces}
    for f in faces:
        f.material_index = mat
    if bevel:
        bmesh.ops.bevel(bm, geom=list({e for f in faces for e in f.edges}), offset=bevel, segments=1,
                        affect="EDGES", material=mat)


def beam(bm, m, p, q, w, mat):
    """Square strut from p to q."""
    p, q = Vector(p), Vector(q)
    d = q - p
    box(bm, m @ Matrix.Translation((p + q) / 2) @ d.to_track_quat("Z", "Y").to_matrix().to_4x4(),
        (0, 0, 0), (w, w, d.length), mat)


def lathe(bm, m, profile, seg, mat, ring=False, phase=0.0):
    """Turns (radius, height) pairs round local Z. ring=True closes the profile into a hollow collar."""
    loops = [[bm.verts.new(m @ Vector((r * math.cos(phase + 2 * math.pi * k / seg),
                                       r * math.sin(phase + 2 * math.pi * k / seg), z))) for k in range(seg)]
             for r, z in profile]
    pairs = list(zip(loops, loops[1:]))
    if ring:
        pairs.append((loops[-1], loops[0]))
    for a, b in pairs:
        for k in range(seg):
            bm.faces.new((a[k], a[(k + 1) % seg], b[(k + 1) % seg], b[k])).material_index = mat
    if not ring:
        for end in (loops[0], loops[-1]):
            bm.faces.new(end).material_index = mat


def extrude(bm, profile, x0, x1, mat):
    """Extrudes a (y, z) outline along X."""
    a, b = ([bm.verts.new((x, y, z)) for y, z in profile] for x in (x0, x1))
    for k in range(len(a)):
        bm.faces.new((a[k], a[(k + 1) % len(a)], b[(k + 1) % len(a)], b[k])).material_index = mat
    for end in (a, b):
        bm.faces.new(end).material_index = mat


def axis(x, y, z, direction):
    """Frame at a point whose local Z looks along `direction`."""
    return Matrix.Translation((x, y, z)) @ Vector(direction).to_track_quat("Z", "Y").to_matrix().to_4x4()


def flank(e, y=0, z=0, x=0):
    """Frame on a side wall: local Z points outboard, local X runs along -e * ship Z, local Y aft."""
    return Matrix.Translation((e * x, y, z)) @ Matrix.Rotation(e * math.pi / 2, 4, "Y")


ALONG = Matrix(((1, 0, 0, 0), (0, 0, 1, 0), (0, -1, 0, 0), (0, 0, 0, 1)))     # local Z runs aft along ship Y


def link(ob, parent=None, matrix=None):
    bpy.context.collection.objects.link(ob)
    ob.parent = parent
    if matrix:
        ob.matrix_basis = matrix
    return ob


def empty(name, parent=None, location=(0, 0, 0)):
    return link(bpy.data.objects.new(name, None), parent, Matrix.Translation(location))


def finish(bm, name, parent, matrix=None, unwrap=True):
    """Turns a bmesh into an unwrapped object that keeps only the materials it uses."""
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    used = sorted({f.material_index for f in bm.faces})
    for f in bm.faces:
        f.material_index = used.index(f.material_index)
        f.smooth = True
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    for i in used:
        mesh.materials.append(MATS[i])
    mesh.set_sharp_from_angle(angle=math.radians(20))
    ob = link(bpy.data.objects.new(name, mesh), parent, matrix)
    if not unwrap:
        return ob
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=.002)
    bpy.ops.object.mode_set(mode="OBJECT")
    return ob


def animate(ob, prop, keys, clip, interpolation="BEZIER"):
    """Keys one property and files it on an NLA track; same-named tracks export as one clip. Keys count from 0."""
    rest = getattr(ob, prop).copy()
    if "rest_" + prop not in ob:                          # kept on the object: the exporter leaves parts wherever its last clip ended
        ob["rest_" + prop] = list(rest)
    for f, value in keys:
        setattr(ob, prop, value)
        ob.keyframe_insert(prop, frame=f + 1)
    setattr(ob, prop, rest)
    ad = ob.animation_data
    act, slot = ad.action, ad.action_slot
    act.name = f"{clip}_{ob.name}"
    for fc in act.fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = interpolation
            kp.handle_left_type = kp.handle_right_type = "AUTO_CLAMPED"
    track = ad.nla_tracks.new()
    track.name = clip
    st = track.strips.new(clip, 1, act)
    if st.action_slot is None:
        st.action_slot = slot
    ad.action = None


def rest_pose(top):
    """Puts every animated part back where it rests, and returns those poses in glTF's axes."""
    poses = {}
    for ob in [top, *top.children_recursive]:
        for prop in ("location", "rotation_euler", "rotation_quaternion", "scale"):
            if "rest_" + prop not in ob:
                continue
            v = list(ob["rest_" + prop])
            setattr(ob, prop, v)
            pose = poses.setdefault(ob.name, {})
            if prop == "location":
                pose["translation"] = [v[0], v[2], -v[1]]
            elif prop == "scale":
                pose["scale"] = [v[0], v[2], v[1]]
            else:
                w, x, y, z = Euler(v, ob.rotation_mode).to_quaternion() if len(v) == 3 else Quaternion(v).normalized()
                pose["rotation"] = [x, z, -y, w]
    return poses


def export(top, filename):
    poses = rest_pose(top)
    bpy.ops.object.select_all(action="DESELECT")
    for ob in [top, *top.children_recursive]:
        ob.select_set(True)
    bpy.ops.export_scene.gltf(filepath=os.path.join(HERE, filename), export_format="GLB", use_selection=True,
                              export_apply=True, export_animations=True, export_animation_mode="NLA_TRACKS")
    plain_names(os.path.join(HERE, filename), poses)
    rest_pose(top)


def plain_names(path, poses={}):
    """Writes the true rest poses, then the names. Two models in one scene can't share a name, so Blender adds .001 to one of them. The game needs the plain names back."""
    data = open(path, "rb").read()
    size = struct.unpack("<I", data[12:16])[0]
    doc = json.loads(data[20:20 + size])
    names = {n.get("name") for n in doc["nodes"]}
    for n in doc["nodes"]:
        n.update(poses.get(n.get("name"), {}))
        m = re.fullmatch(r"(.+)\.\d{3}", n.get("name", ""))
        if m and m[1] not in names:
            n["name"] = m[1]
            names.add(m[1])
    text = json.dumps(doc, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    body = struct.pack("<I", len(text)) + b"JSON" + text + data[20 + size:]
    with open(path, "wb") as f:
        f.write(data[:8] + struct.pack("<I", 12 + len(body)) + body)


def marker(name, parent, location, forward):
    """Docking empty: its -Y points along `forward`, its +Z is up (aft for a port that faces up)."""
    f = Vector(forward)
    z = Vector((0, 0, 1)) if abs(f.z) < .9 else Vector((0, 1, 0))
    ob = link(bpy.data.objects.new(name, None), parent,
              Matrix.Translation(location) @ Matrix(((-f).cross(z), -f, z)).transposed().to_4x4())
    ob.empty_display_type = "ARROWS"
    return ob


def box_minus(solid, hole, least=.25):
    """Cuts one axis-aligned box out of another: up to six boxes are left. Each box is three (low, high) pairs."""
    if any(h[1] <= s_[0] or h[0] >= s_[1] for s_, h in zip(solid, hole)):
        return [solid]
    out, rest = [], list(solid)
    for i in range(3):
        low, high = rest[i]
        if hole[i][0] - low > least:
            out.append(tuple(rest[:i]) + ((low, hole[i][0]),) + tuple(rest[i + 1:]))
        if high - hole[i][1] > least:
            out.append(tuple(rest[:i]) + ((hole[i][1], high),) + tuple(rest[i + 1:]))
        rest[i] = (max(low, hole[i][0]), min(high, hole[i][1]))
    return out


def racked_suit(target=1380):
    """The crew's real suit, empty, arms hanging, thinned out for the airlock racks. Returns the mesh and how far its pack reaches back."""
    before = set(bpy.data.objects)
    actions = set(bpy.data.actions)
    bpy.ops.import_scene.gltf(filepath=os.path.join(HERE, "lorune_eva.glb"))
    new = [o for o in bpy.data.objects if o not in before]
    rig = next(o for o in new if o.type == "ARMATURE")
    rig.animation_data.action = None
    for t in rig.animation_data.nla_tracks:
        t.is_solo, t.mute = False, t.name != "Idle"
    bpy.context.scene.frame_set(2)
    body = max((o for o in new if o.type == "MESH" and o.find_armature()), key=lambda o: len(o.data.polygons))
    mesh = bpy.data.meshes.new_from_object(body.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    mesh.transform(body.matrix_world)
    look = {"Moss shell": MOSS, "Joint fabric": SEAM, "Cream suit": HULL, "Lilac light": LILAC, "Aged copper": COPPER, "Clear visor": GLASS}
    kinds = [look.get(m.name.split(".")[0]) for m in mesh.materials]
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if kinds[f.material_index] is None], context="FACES")       # nobody inside
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=.0005)
    for f in bm.faces:
        f.material_index = kinds[f.material_index]
    mesh.materials.clear()
    for m in MATS:
        mesh.materials.append(m)
    bm.to_mesh(mesh)
    bm.free()
    ob = link(bpy.data.objects.new("Racked suit", mesh))
    mod = ob.modifiers.new("Thin", "DECIMATE")
    mesh.calc_loop_triangles()
    mod.ratio = target / len(mesh.loop_triangles)
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.modifier_apply(modifier=mod.name)
    for o in new:
        bpy.data.objects.remove(o)
    for a in set(bpy.data.actions) - actions:
        bpy.data.actions.remove(a)
    mesh = ob.data
    while mesh.uv_layers:
        mesh.uv_layers.remove(mesh.uv_layers[0])
    bpy.data.objects.remove(ob)
    mesh.transform(Matrix.Translation((0, 0, -min(v.co.z for v in mesh.vertices))))
    back = max(v.co.y for v in mesh.vertices)
    print("RACKED SUIT triangles", sum(len(p.vertices) - 2 for p in mesh.polygons), "back %.2f" % back)
    bpy.context.scene.frame_set(1)
    return mesh, back


def collider(name, parent, center, size, matrix=None):
    """Convex box for physics or a trigger zone. Its material is fully transparent, so it never shows."""
    bm = bmesh.new()
    box(bm, I, (0, 0, 0), size, NONE)
    ob = finish(bm, name, parent, (matrix or I) @ Matrix.Translation(center))
    ob.hide_render = True
    ob.display_type = "WIRE"
    return ob


# ---------------------------------------------------------------- shared fittings
def window(bm, m, center, size, lit=True):
    """Pane in a dark frame. `size` is in the local XY plane, facing local Z."""
    x, y, z = center
    box(bm, m, (x, y, z), (size[0] + .16, size[1] + .16, .08), SEAM)
    box(bm, m, (x, y, z + .03), (size[0], size[1], .08), LAMP if lit else GLASS)


def hatch(bm, m, w=1.5, h=2.0):
    """Maintenance hatch about 2 m tall with a handrail each side, facing local Z."""
    box(bm, m, (0, 0, .03), (w + .3, h + .3, .10), COPPER)
    box(bm, m, (0, 0, .07), (w + .1, h + .1, .08), SEAM)
    box(bm, m, (0, 0, .11), (w - .06, h - .06, .10), HULL, .03)
    box(bm, m, (0, 0, .17), (.5, .10, .06), FRAME)
    for e in (-1, 1):
        x = e * (w / 2 + .42)
        beam(bm, m, (x, -h / 2, .22), (x, h / 2, .22), .07, COPPER)
        for y in (-h / 2 + .05, h / 2 - .05):
            beam(bm, m, (x, y, -.03), (x, y, .22), .06, COPPER)


def port(bm, m, lid=True):
    """Shared docking collar: 2.4 m across, 1.6 m clear, 12 bolts. Faces local Z, with its mating face at z = 0. A gangway's has no lid."""
    lathe(bm, m, [(1.2, -.62), (1.2, 0), (1.14, .04), (.86, .04), (.8, 0), (.8, -.62)], 30, COPPER, ring=True)
    if lid:
        lathe(bm, m, [(.81, -.55), (.81, -.30)], 28, FRAME)
        lathe(bm, m, [(.60, -.32), (.60, -.22), (.52, -.18)], 28, HULL)
        box(bm, m, (0, 0, -.17), (.62, .09, .06), COPPER)
    for k in range(12):
        lathe(bm, m @ Matrix.Rotation(math.pi * (k + .5) / 6, 4, "Z") @ Matrix.Translation((1.0, 0, 0)), [(.055, .02), (.055, .08)], 8, FRAME)


def cluster(bm, parent, log, pos, normal, directions, s=1.0):
    """Manoeuvring thruster cluster: a pedestal with canted nozzles, each marked by an RCS_ empty along its exhaust."""
    m = axis(*pos, normal)
    box(bm, m, (0, 0, .28 * s), (.95 * s, .95 * s, .70 * s), FRAME, .1 * s)
    box(bm, m, (0, 0, .02), (1.25 * s, 1.25 * s, .10 * s), COPPER)
    for d in directions:
        d = Vector(d).normalized()
        o = Vector(pos) + Vector(normal) * .38 * s + d * .36 * s
        lathe(bm, axis(*o, d), [(.13 * s, 0), (.26 * s, .46 * s), (.21 * s, .46 * s), (.07 * s, .06 * s)], 9, COPPER, ring=True)
        log.append((o + d * .5 * s, d))
        marker(f"RCS_{len(log):02d}", parent, log[-1][0], d)


def nnls(a, b):
    """Lawson-Hanson non-negative least squares; returns the residual."""
    x, active = np.zeros(a.shape[1]), np.zeros(a.shape[1], bool)
    for _ in range(300):
        w = a.T @ (b - a @ x)
        w[active] = -1
        if w.max() < 1e-9:
            break
        active[w.argmax()] = True
        while True:
            z = np.zeros_like(x)
            z[active] = np.linalg.lstsq(a[:, active], b, rcond=None)[0]
            if z[active].min() > 1e-12:
                x = z
                break
            bad = active & (z <= 1e-12)
            x += min(x[bad] / (x[bad] - z[bad])) * (z - x)
            active &= x > 1e-12
    return np.linalg.norm(b - a @ x)


def check_control(label, nozzles):
    """Thrust is opposite the exhaust. Every pure push and pure turn, both ways, must be reachable."""
    a = np.array([[*-d, *Vector(p).cross(-d)] for p, d in nozzles]).T
    a[3:] /= np.abs(a[3:]).max()
    worst = max(nnls(a, np.eye(6)[k] * sg) for k in range(6) for sg in (-1, 1))
    print(f"CONTROL {label}: {len(nozzles)} nozzles, worst residual {worst:.1e}", "ok" if worst < 1e-6 else "FAILED")


def check_plumes(label, nozzles, obs, reach=40.0, spread=10):
    """Casts a cone from every nozzle and lists anything the exhaust would strike."""
    trees = [(o.name, BVHTree.FromPolygons([o.matrix_world @ v.co for v in o.data.vertices],
                                           [p.vertices[:] for p in o.data.polygons])) for o in obs]
    struck = set()
    for n, (p, d) in enumerate(nozzles):
        q = axis(0, 0, 0, d).to_3x3()
        for k in range(9):
            t = math.radians(spread) if k else 0
            ray = q @ Vector((math.sin(t) * math.cos(k * math.pi / 4), math.sin(t) * math.sin(k * math.pi / 4), math.cos(t)))
            struck |= {(n + 1, name) for name, tr in trees if tr.ray_cast(p + d * .05, ray, reach)[0]}
    print(f"PLUMES {label}:", sorted(struck) or "clear")


# ---------------------------------------------------------------- shaped hulls
def catmull(rows, per):
    out, ext = [], lambda k: rows[min(max(k, 0), len(rows) - 1)]
    for i in range(len(rows) - 1):
        for j in range(per):
            u = j / per
            out.append([.5 * (2 * b + (c - a) * u + (2 * a - 5 * b + 4 * c - d) * u * u + (3 * b - a - 3 * c + d) * u ** 3)
                        for a, b, c, d in zip(ext(i - 1), ext(i), ext(i + 1), ext(i + 2))])
    return out + [list(rows[-1])]


class Hull:
    """Superellipse loft along Y. Rows are y, half width, half height, centre x, centre z."""

    def __init__(self, rows, power, per=6):
        self.rows, self.power = catmull([(*r, 0, 0)[:5] for r in rows], per), power

    def row(self, y):
        for a, b in zip(self.rows, self.rows[1:]):
            if a[0] <= y <= b[0]:
                u = (y - a[0]) / max(b[0] - a[0], 1e-9)
                return [p + (q - p) * u for p, q in zip(a, b)]
        return self.rows[0] if y < self.rows[0][0] else self.rows[-1]

    def point(self, y, ang, scale=1.0):
        _, w, h, cx, cz = self.row(y)
        c, s_, e = math.cos(ang), math.sin(ang), 2 / self.power
        return Vector((cx + math.copysign(abs(c) ** e, c) * w * scale, y, cz + math.copysign(abs(s_) ** e, s_) * h * scale))

    def mesh(self, bm, seg, paint, seams=(), depth=.975, half=.07):
        """`paint(y, angle)` picks each face's material; seams are recessed grooves at the given y."""
        stops = {r[0]: 1.0 for r in self.rows if all(abs(r[0] - q) > half * 2 for q in seams)}
        for q in seams:
            stops.update({q - half: 1, q: depth, q + half: 1})
        stops = sorted(stops.items())
        loops = [[bm.verts.new(self.point(y, 2 * math.pi * (k + .5) / seg, sc)) for k in range(seg)] for y, sc in stops]
        faces = []
        for i in range(len(loops) - 1):
            y = (stops[i][0] + stops[i + 1][0]) / 2
            for k in range(seg):
                f = bm.faces.new((loops[i][k], loops[i][(k + 1) % seg], loops[i + 1][(k + 1) % seg], loops[i + 1][k]))
                ang = 2 * math.pi * (k + 1) / seg
                f.material_index = SEAM if min(stops[i][1], stops[i + 1][1]) < 1 else paint(y, ang)
                faces.append((f, y, ang))
        for end, y in ((loops[0], stops[0][0]), (loops[-1], stops[-1][0])):
            bm.faces.new(end).material_index = paint(y, 0)
        return faces

    def frame(self, y, ang):
        """Surface frame: local Z outward, local Y aft along the hull."""
        p = self.point(y, ang)
        aft = (self.point(y + .05, ang) - self.point(y - .05, ang)).normalized()
        n = aft.cross(self.point(y, ang + .02) - self.point(y, ang - .02)).normalized()
        _, _, _, cx, cz = self.row(y)
        if n.dot(p - Vector((cx, y, cz))) < 0:
            n.negate()
        return Matrix.Translation(p) @ Matrix((aft.cross(n), aft, n)).transposed().to_4x4()

    def flank(self, e, y, z):
        """Surface frame on the side `e` at height z."""
        _, _, h, _, cz = self.row(y)
        a = math.asin(math.copysign(min(abs(z - cz) / h, 1) ** (self.power / 2), z - cz))
        return self.frame(y, a if e > 0 else math.pi - a)


def recess(bm, faces, rim, depth, mat, frame_mat):
    """Sinks a group of faces behind a raised frame: armoured glass, radiators, sensor bands."""
    faces = list(faces)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ring = bmesh.ops.inset_region(bm, faces=faces, thickness=rim, depth=0, use_even_offset=True)["faces"]
    wall = bmesh.ops.inset_region(bm, faces=faces, thickness=.02, depth=-depth, use_even_offset=True)["faces"]
    for f in ring + wall:
        f.material_index = frame_mat
    for f in faces:
        f.material_index = mat


def lit_pane(bm, m, w, h, lit=True, low=-.05, top=.06, rim=.10):
    """Light window for long rows: a lit pane in a sloping armoured surround. Local X is `w`, local Y is `h`."""
    a, b = ([bm.verts.new(m @ Vector((x * (w / 2 + g), y * (h / 2 + g), z))) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            for g, z in ((rim, low), (0, top)))
    for k in range(4):
        bm.faces.new((a[k], a[(k + 1) % 4], b[(k + 1) % 4], b[k])).material_index = FRAME
    bm.faces.new(b).material_index = LAMP if lit else GLASS


def small_window(bm, m, lit=True, w=.46, h=.60, rim=.16):
    """Thick recessed port: armoured surround with the pane set well back."""
    for x, y, sx, sy in ((-(w + rim) / 2, 0, rim, h + 2 * rim), ((w + rim) / 2, 0, rim, h + 2 * rim), (0, -(h + rim) / 2, w, rim), (0, (h + rim) / 2, w, rim)):
        box(bm, m, (x, y, .0), (sx, sy, min(rim, .16)), FRAME)
    box(bm, m, (0, 0, -.02), (w + .02, h + .02, .08), LAMP if lit else GLASS)


def boolean(ob, cutter, operation="DIFFERENCE", keep=False):
    mod = ob.modifiers.new("Cut", "BOOLEAN")
    mod.object, mod.operation, mod.solver = cutter, operation, "EXACT"
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.modifier_apply(modifier=mod.name)
    ob.data.set_sharp_from_angle(angle=math.radians(24))
    if not keep:
        bpy.data.objects.remove(cutter)


def cutter(center, size, mat, bevel=0.0):
    bm = bmesh.new()
    box(bm, I, center, size, mat, bevel)
    return finish(bm, "Cutter", None)


def turret(bm, parent, log, m, s=1.0, tilt=0.0):
    """Point-defence mount facing local Z: armoured ring, dome and twin emitters, with a Muzzle_ empty."""
    lathe(bm, m, [(1.15 * s, -.15), (1.15 * s, .16), (.95 * s, .30)], 28, FRAME)
    lathe(bm, m, [(.86 * s, .2), (.86 * s, .42 * s), (.72 * s, .72 * s), (.42 * s, .92 * s), (.05, .98 * s)], 28, HULL)
    q = m @ Matrix.Translation((0, 0, .55 * s)) @ Matrix.Rotation(tilt, 4, "X")
    box(bm, q, (0, 0, .42 * s), (.92 * s, .34 * s, .5 * s), FRAME, .05)
    for x in (-.27, .27):
        lathe(bm, q @ Matrix.Translation((x * s, 0, 0)), [(.12 * s, .3 * s), (.12 * s, 1.6 * s), (.18 * s, 1.62 * s), (.18 * s, 1.95 * s), (.09 * s, 1.95 * s), (.09 * s, 1.7 * s)], 14, COPPER)
    d = (q.to_3x3() @ Vector((0, 0, 1))).normalized()
    p = q @ Vector((0, 0, 2.05 * s))
    log.append((p, d))
    marker(f"Muzzle_{len(log):02d}", parent, p, d)


def shield_emitter(bm, m, s=1.0):
    lathe(bm, m, [(.95 * s, -.1), (.95 * s, .14), (.74 * s, .26), (.70 * s, .10)], 18, COPPER, ring=True)
    lathe(bm, m, [(.66 * s, -.05), (.60 * s, .16), (.36 * s, .28), (.06, .32)], 18, LILAC)


def effects(ship, turn_at):
    """Effect models, each exported alone. The game stretches the one-metre beams and moves everything."""
    out = {}

    def save(name, bm, extra=None):
        top = empty(name)
        out[name] = finish(bm, name + "_Mesh", top)
        if extra:
            marker(*extra[:1], top, *extra[1:])
        export(top, os.path.join("effects", name.lower() + ".glb"))
        out[name].hide_render = True
        return top

    back = ALONG @ Matrix.Rotation(math.pi, 4, "X")                       # local Z runs forward along -Y
    bm = bmesh.new()
    lathe(bm, back, [(.045, 0), (.045, 1)], 16, LILAC)
    for r_ in (.10, .17):
        lathe(bm, back, [(r_, 0), (r_, 1)], 24, GLOW)
    save("Beam", bm)
    bm = bmesh.new()                                                     # the Courier: a guided torpedo carrying its own small library of targets
    lathe(bm, back, [(.20, -1.5), (.30, -1.42), (.36, -1.1), (.38, -.6), (.38, .7), (.33, 1.1), (.22, 1.42), (.10, 1.58), (.03, 1.62)], 32, HULL)
    for z in (-.95, -.1, .72):
        lathe(bm, back, [(.395, z), (.395, z + .07)], 32, COPPER)
    lathe(bm, back, [(.345, 1.02), (.30, 1.2), (.235, 1.41)], 32, GLASS)
    lathe(bm, back, [(.24, -1.72), (.27, -1.5), (.20, -1.46), (.17, -1.62)], 24, COPPER, ring=True)
    lathe(bm, back, [(.17, -1.60), (.17, -1.50)], 24, LILAC)
    for k in range(4):
        q = back @ Matrix.Rotation(math.pi * k / 2 + math.pi / 4, 4, "Z")
        box(bm, q, (.40, 0, -1.18), (.14, .05, .5), MOSS)
        box(bm, q, (.375, 0, .30), (.05, .10, .62), LILAC)
        lathe(bm, q @ axis(.33, 0, .92, (1, 0, .4)), [(.04, 0), (.06, .06)], 10, FRAME)
    save("Torpedo", bm, ("Exhaust", (0, 1.72, 0), (0, 1, 0)))
    bm = bmesh.new()                                                     # tractor: a widening sleeve with slow turning vanes inside
    lathe(bm, back, [(.42, 0), (.62, 1)], 28, VEIL)
    lathe(bm, back, [(.26, 0), (.40, 1)], 28, VEIL)
    for k in range(4):
        z = .12 + k * .25
        r_ = .42 + .2 * z
        lathe(bm, back, [(r_ - .05, z), (r_ + .01, z), (r_ + .01, z + .03), (r_ - .05, z + .03)], 28, GLOW, ring=True)
    for k in range(6):
        a = math.pi * k / 3
        beam(bm, back, (.28 * math.cos(a), .28 * math.sin(a), 0), (.42 * math.cos(a + .5), .42 * math.sin(a + .5), 1), .02, GLOW)
    save("Tractor_Beam", bm)
    around, along = 30, 38                                               # shield: a skin that winds round with the ribbons
    pts = np.array([o.matrix_world @ v.co for o in ship for v in o.data.vertices])
    rad, ang = np.hypot(pts[:, 0], pts[:, 2]), np.arctan2(pts[:, 2], pts[:, 0])
    y0, y1 = pts[:, 1].min() - 5, pts[:, 1].max() + 5
    ys = np.array([y0 + (y1 - y0) * (.5 * k / along + .25 * (1 - math.cos(math.pi * k / along))) for k in range(along + 1)])
    reach = np.zeros((along + 1, around))
    for k, y in enumerate(ys):
        near = np.abs(pts[:, 1] - y) < 3.8
        turn = turn_at(y)
        for j in range(around):
            d = (ang[near] - turn - 2 * np.pi * j / around + np.pi) % (2 * np.pi) - np.pi
            hit = np.abs(d) < .30
            reach[k, j] = (rad[near][hit] * np.cos(d[hit]).clip(.9)).max() if hit.any() else 0
    floor_ = np.maximum(reach, reach.max(axis=1, keepdims=True) * .60)
    for _ in range(3):
        floor_ = np.maximum(reach, (np.roll(floor_, 1, 1) + np.roll(floor_, -1, 1) + 2 * floor_) / 4)
        inner = floor_.copy()
        inner[1:-1] = np.maximum(reach[1:-1], (floor_[:-2] + floor_[2:] + 2 * floor_[1:-1]) / 4)
        floor_ = inner
    size = floor_ + 3.4
    size[0], size[-1] = .02, .02
    size[1] *= .74
    size[-2] *= .74
    clear = []
    for q, a, y in zip(rad[::3], ang[::3], pts[::3, 1]):
        k = min(max(int(np.searchsorted(ys, y)) - 1, 0), along - 1)
        u, j = (y - ys[k]) / (ys[k + 1] - ys[k]), ((a - turn_at(y)) % (2 * math.pi)) / (2 * math.pi) * around
        j0, v = int(j) % around, j - int(j)
        clear.append((1 - u) * ((1 - v) * size[k, j0] + v * size[k, (j0 + 1) % around]) + u * ((1 - v) * size[k + 1, j0] + v * size[k + 1, (j0 + 1) % around]) - q)
    print(f"SHIELD clearance: least {min(clear):.1f} m, typical {float(np.percentile(clear, 20)):.1f} m")
    top = empty("Shield")
    for name, cells, lift, mat in (("ShieldFlow", [range(around)], 0, FLOW), ("ShieldEdge", [range(-2, 2), range(around // 2 - 2, around // 2 + 2)], .15, EDGE)):
        bm = bmesh.new()
        uv = bm.loops.layers.uv.new("UVMap")
        grid = {}

        def vert(k, j):
            if (k, j % around) not in grid:
                a, q = turn_at(ys[k]) + 2 * math.pi * j / around, size[k, j % around] + lift
                grid[k, j % around] = bm.verts.new((q * math.cos(a), ys[k], q * math.sin(a)))
            return grid[k, j % around]
        for strip in cells:
            for k in range(along):
                for n, j in enumerate(strip):
                    f = bm.faces.new((vert(k, j), vert(k, j + 1), vert(k + 1, j + 1), vert(k + 1, j)))
                    f.material_index = mat
                    for loop, (a, b) in zip(f.loops, ((n, k), (n + 1, k), (n + 1, k + 1), (n, k + 1))):
                        loop[uv].uv = (b / along * 2, a / around) if mat == FLOW else (b / along, a / 4)
        out[name] = finish(bm, name, top, unwrap=False)
        out[name].hide_render = True
    export(top, os.path.join("effects", "shield.glb"))
    return out


# ================================================================ the bridge window, shared by the hull and the bridge
BRIDGE = (0, -57.3, 6.65)                          # where the bridge's own origin sits in the ship
WINDOW_POSTS, WINDOW_ZS = (-3.6, -1.2, 1.2, 3.6), (.22, .5, .95, 1.6, 2.4, 3.2, 3.85, 4.3, 4.58)


def bridge_x(z):
    """Inner face of the bow at height z above the bridge floor. The bridge is modelled looking along +X."""
    v = min(abs(z - 2.4) / 2.72, .999)
    return 5.0 - 7.4 * (1 - (1 - v ** 4.6) ** (1 / 4.6))


def bridge_window(frames, glass, m, mat, inside=True):
    """Four heavy posts and four bars, with panes set between them. The hull leaves out the trim nobody sees from there."""
    soft = .02 if inside else 0
    for a, b in zip(WINDOW_ZS, WINDOW_ZS[1:]):
        for y in WINDOW_POSTS:
            p, q = Vector((bridge_x(a) + .08, y, a)), Vector((bridge_x(b) + .08, y, b))
            d = q - p
            t = m @ Matrix.Translation((p + q) / 2) @ Matrix.Rotation(math.atan2(d.x, d.z), 4, "Y")
            box(frames, t, (0, 0, 0), (.36, .16, d.length + .02), FRAME, soft)
            if inside:
                box(frames, t, (-.19, 0, 0), (.03, .06, d.length + .02), COPPER)
            box(frames, t, (.185, 0, 0), (.03, .06, d.length + .02), COPPER)
        for y0, y1 in zip(WINDOW_POSTS, WINDOW_POSTS[1:]):
            glass.faces.new([glass.verts.new(m @ Vector((bridge_x(z) + .10, y, z))) for y, z in ((y0 + .08, a), (y1 - .08, a), (y1 - .08, b), (y0 + .08, b))]).material_index = mat
    w = 2 * WINDOW_POSTS[-1]
    for z in (.22, .95, 3.85, 4.58):
        box(frames, m, (bridge_x(z) + .06, 0, z), (.26, w, .12), FRAME, soft)
        if inside:
            box(frames, m, (bridge_x(z) - .08, 0, z), (.03, w, .05), COPPER)


# ================================================================ build
def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.fps = 30
    scene.frame_start, scene.frame_end = 1, SIG_LEN + 1
    make_materials()

    # ================================================================ Margin Note, the cutter
    # A wide cabin hull with a narrow drive hull docked behind it at a quarter turn.
    craft, craft_rcs = empty("MarginNote"), []
    CABIN = Hull([(-5.0, .95, .16, 0, -.42), (-4.75, 1.35, .42, 0, -.36), (-4.1, 1.78, .78, 0, -.22), (-3.1, 2.08, 1.10, 0, -.08),
                  (-1.8, 2.20, 1.25), (-.4, 2.20, 1.25), (.4, 2.0, 1.12), (.85, 1.5, .85)], 3.6, 7)
    TAIL = Hull([(.7, .62, 1.1), (1.05, .86, 1.62), (1.7, .98, 1.88), (2.7, 1.0, 1.92), (3.6, .96, 1.84), (4.2, .90, 1.70)], 3.6, 5)
    bm = bmesh.new()
    faces = CABIN.mesh(bm, 56, lambda y, a: GLASS if y < -4.98 else MOSS if -.42 < math.sin(a) < .30 and y > -4.2 else HULL, (-.95,), .985, .03)
    pane = [f for f, y, a in faces if -4.35 < y < -2.95 and 40 < math.degrees(a) < 140]
    recess(bm, pane, .07, .07, GLASS, FRAME)
    cabin = finish(bm, "MarginNote_Cabin", craft)
    for c, size in (((0, -1.225, -.03), (3.1, 2.75, 1.9)), ((0, -3.15, -.22), (2.4, 1.3, 1.42)), ((1.95, -1.5, 0), (1.0, 1.14, 1.84))):       # cabin, nose, doorway
        bpy.context.view_layer.update()
        boolean(cabin, cutter(c, size, HULL))
    bm = bmesh.new()                                   # inside: two pilots' seats, four more behind, all by the one door
    box(bm, I, (0, -1.225, -.95), (3.08, 2.73, .06), SEAM)
    box(bm, I, (0, -3.15, -.90), (2.38, 1.28, .06), SEAM)
    for k in range(4):
        box(bm, I, (.2, -2.4 + k * .75, -.915), (1.6, .05, .02), COPPER)
    box(bm, I, (0, -3.56, -.44), (2.3, .42, .60), MOSS, .05)
    box(bm, Matrix.Translation((0, -3.46, -.02)) @ Matrix.Rotation(math.radians(28), 4, "X"), (0, 0, 0), (2.2, .36, .05), FRAME)
    for x in (-.72, 0, .72):
        box(bm, Matrix.Translation((x, -3.455, .012)) @ Matrix.Rotation(math.radians(28), 4, "X"), (0, 0, 0), (.58, .26, .03), LILAC)
    for x in (-.65, .65):
        box(bm, I, (x, -3.775, .28), (1.05, .04, .42), FRAME)
        box(bm, I, (x, -3.75, .28), (.95, .03, .34), GLASS)
    for x, y, turn in ((-.62, -2.72, 0), (.62, -2.72, 0), (-1.20, -1.75, 90), (-1.20, -.98, 90), (-1.20, -.21, 90), (1.20, -.28, -90)):
        m = Matrix.Translation((x, y, -.92)) @ Matrix.Rotation(math.radians(turn), 4, "Z")
        box(bm, m, (0, 0, .20), (.20, .20, .40), FRAME)
        box(bm, m, (0, 0, .44), (.50, .48, .10), MOSS, .03)
        box(bm, m, (0, .25, .80), (.48, .09, .66), MOSS, .03)
        box(bm, m, (0, .25, 1.20), (.28, .09, .16), HULL, .03)
        for e in (-1, 1):
            box(bm, m, (e * .13, .195, .82), (.05, .02, .56), COPPER)
    for e in (-1, 1):
        box(bm, I, (e * 1.0, -1.2, .90), (.14, 2.4, .05), LAMP)
        beam(bm, I, (e * .75, -2.5, .84), (e * .75, .05, .84), .04, COPPER)
    for k in range(3):                                 # lockers across the aft wall
        box(bm, I, (-1.02 + k * 1.02, .08, -.25), (.98, .12, 1.3), HULL, .02)
        box(bm, I, (-1.02 + k * 1.02, .01, -.05), (.30, .03, .05), COPPER)
    finish(bm, "MarginNote_Interior", craft)
    bm = bmesh.new()
    TAIL.mesh(bm, 48, lambda y, a: MOSS if y < 1.5 else HULL, (1.6, 3.35), .97, .03)
    for x in (-.62, 0, .62):                       # windscreen posts
        pts = [CABIN.frame(y, math.acos(math.copysign(abs(x / CABIN.row(y)[1]) ** 1.8, x))) for y in (-4.33, -3.9, -3.45, -2.97)]
        for a, b in zip(pts, pts[1:]):
            beam(bm, I, a @ Vector((0, 0, -.02)), b @ Vector((0, 0, -.02)), .08, FRAME)
    for e in (-1, 1):
        for y in ((-3.05, .02) if e > 0 else (-3.05, -2.05, -1.35, .02)):
            small_window(bm, CABIN.flank(e, y, .22), True, .42, .46, .07)
        for y, x in ((-4.45, .85),):               # landing lamps
            q = CABIN.frame(y, math.radians(-58 if e > 0 else -122))
            box(bm, q, (0, 0, .01), (.44, .24, .06), FRAME)
            box(bm, q, (0, 0, .03), (.34, .15, .06), LAMP)
    port(bm, axis(0, -1.55, 1.44, (0, 0, 1)))
    lathe(bm, ALONG @ Matrix.Translation((0, 0, .62)), [(1.10, 0), (1.10, .34)], 28, COPPER)
    for e in (-1, 1):
        for z in (.92, -.86):                      # flush radiators above and below the tanks
            q = TAIL.flank(e, 2.45, z)
            box(bm, q, (0, 0, 0), (.62, 1.2, .06), RAD)
            for k in range(5):
                box(bm, q, (-.24 + k * .12, 0, .03), (.03, 1.12, .05), COPPER)
        tank = Matrix.Translation((e * 1.5, .95, .02)) @ ALONG
        lathe(bm, tank, [(.10, 0), (.36, .10), (.50, .30), (.54, .55), (.54, 2.0), (.48, 2.4), (.30, 2.72), (.08, 2.85)], 32, HULL)
        for z in (.62, 1.86):
            lathe(bm, tank, [(.57, z), (.57, z + .12)], 32, COPPER)
            box(bm, I, (e * 1.02, .95 + z + .06, .02), (.35, .12, .5), FRAME)
        q = TAIL.frame(3.75, e * math.pi / 2)
        cluster(bm, craft, craft_rcs, q.translation, (0, 0, e), ((0, 0, e), (0, 1, .5 * e)) + (((1, 0, .4), (-1, 0, .4)) if e > 0 else ()), .42)
        for z in (-1, 1):
            cluster(bm, craft, craft_rcs, (e * 1.42, -2.95, z * 1.10), (0, 0, z), ((0, 0, z), (e, 0, .4 * z), (0, -1, .6 * z)), .38)
    DRIVE = Hull([(4.1, .84, 1.62), (4.3, .98, 1.80), (4.85, 1.02, 1.86)], 3.6, 3)
    CUP = Hull([(4.32, .74, 1.55), (4.9, .90, 1.74)], 3.6, 2)
    SIDES = 40
    loops = [[bm.verts.new(h.point(y, 2 * math.pi * (k + .5) / SIDES)) for k in range(SIDES)]
             for h, y in ((DRIVE, 4.1), (DRIVE, 4.3), (DRIVE, 4.85), (CUP, 4.85), (CUP, 4.32))]
    for a, b in zip(loops, loops[1:]):
        for k in range(SIDES):
            bm.faces.new((a[k], a[(k + 1) % SIDES], b[(k + 1) % SIDES], b[k])).material_index = COPPER
    for end in (loops[0], loops[-1]):
        bm.faces.new(end).material_index = SEAM
    for k in range(1, 7):
        box(bm, I, (0, 4.62, -1.54 + k * .44), (1.66, .16, .06), SEAM)
    box(bm, I, (0, 4.62, 0), (.06, .18, 3.2), SEAM)
    beam(bm, I, (.5, .1, 1.1), (.5, .1, 1.85), .05, FRAME)                    # whip antenna
    shield_emitter(bm, CABIN.frame(-.1, math.radians(118)), .32)
    for z in (-1.08, 1.04):                                                  # hatch rails
        beam(bm, I, (2.2, -2.05, z * .9), (2.2, .30, z * .9), .09, COPPER)
    for e in (-1, 1):                                                        # door frame round an open way in
        box(bm, I, (2.12, -1.5 + e * .60, 0), (.22, .06, 1.92), COPPER)
        box(bm, I, (2.12, -1.5, e * .945), (.22, 1.26, .05), COPPER)
    for e, colour in ((1, RED), (-1, GREEN)):
        box(bm, CABIN.flank(e, -2.55, -.55), (0, 0, .02), (.12, .24, .08), colour)
    box(bm, I, (0, 4.3, 1.93), (.22, .22, .10), LAMP)
    finish(bm, "MarginNote_Hull", craft)
    bm = bmesh.new()
    for k in range(7):
        box(bm, I, (0, .04, -1.32 + k * .44), (1.34, .08, .30), LILAC)
    grid = finish(bm, "MarginNote_DriveGrid", craft, Matrix.Translation((0, 4.34, 0)))
    grid.scale = (.25, 1, 1)                           # every part rests where its first clip starts
    animate(grid, "scale", [(0, Vector((.25, 1, 1))), (30, Vector((1, 1, 1))), (45, Vector((1, 1.6, 1)))], "Drive_Ignite")
    marker("Main_01", craft, (0, 4.9, 0), (0, 1, 0))

    bm = bmesh.new()
    box(bm, I, (.05, 0, 0), (.12, 1.14, 1.82), HULL, .04)
    box(bm, I, (.11, 0, .45), (.05, .56, .56), SEAM)
    box(bm, I, (.13, 0, .45), (.05, .42, .42), LAMP)
    box(bm, I, (.13, 0, -.25), (.06, .5, .08), COPPER)
    door = finish(bm, "MarginNote_Hatch", craft, Matrix.Translation((2.24, -1.5, 0)))
    p = door.location.copy()
    GEAR, HATCH = "Gear_Deploy", "Hatch_Open"
    animate(door, "location", [(0, p), (12, p + Vector((.14, 0, 0))), (45, p + Vector((.14, 1.2, 0)))], HATCH)
    for label, x, y, aft in (("FrontStbd", -.95, -3.4, 1), ("FrontPort", .95, -3.4, 1), ("RearStbd", -1.32, 3.35, -1), ("RearPort", 1.32, 3.35, -1)):
        bm = bmesh.new()                                                     # folded flat along the keel until landing
        lathe(bm, axis(-.14, 0, 0, (1, 0, 0)), [(.13, 0), (.13, .28)], 12, FRAME)
        beam(bm, I, (0, 0, 0), (0, aft * 1.0, 0), .13, FRAME)
        beam(bm, I, (0, aft * .5, 0), (0, aft * 1.02, 0), .18, COPPER)
        lathe(bm, axis(0, aft * 1.0, 0, (0, aft, 0)), [(.14, 0), (.29, .06), (.29, .12)], 16, FRAME)
        leg = finish(bm, f"MarginNote_Leg_{label}", craft, Matrix.Translation((x, y, -1.6)))
        flat, down = Vector((0, 0, 0)), Vector((-aft * math.pi / 2, 0, 0))
        animate(leg, "rotation_euler", [(0, flat), (45, down)], GEAR)
    bm = bmesh.new()
    for x in (-.95, .95):
        for e in (-1, 1):
            box(bm, I, (x + e * .19, -3.4, -1.33), (.07, .3, .74), FRAME)
    for e in (-1, 1):
        box(bm, I, (e * 1.07, 3.35, -1.6), (.26, .34, .34), FRAME)
    finish(bm, "MarginNote_LegMounts", craft)
    marker("Port_01", craft, (0, -1.55, 1.44), (0, 0, 1))
    marker("Gear_Contact", craft, (0, 0, -2.72), (0, -1, 0))
    for part, c, size in (("Bow", (0, -4.35, -.25), (2.9, 1.1, 1.0)), ("Floor", (0, -1.95, -1.09), (4.0, 3.7, .30)), ("Roof", (0, -1.2, 1.12), (4.0, 2.9, .24)),
                          ("Windscreen", (0, -3.25, .72), (3.0, 1.2, .34)), ("Aft", (0, .45, 0), (4.0, .5, 2.2)), ("Stbd", (-1.97, -1.95, 0), (.44, 3.7, 2.2)),
                          ("PortFore", (1.97, -2.95, 0), (.44, 1.7, 2.2)), ("PortAft", (1.97, -.34, 0), (.44, 1.12, 2.2))):
        collider("Collision_Cabin" + part, craft, c, size)
    collider("Collision_ServiceSlab", craft, (0, 2.7, 0), (2.1, 4.2, 3.9))
    for e in (-1, 1):
        collider(f"Collision_Tank_{1 if e < 0 else 2}", craft, (e * 1.5, 2.4, .1), (1.2, 2.7, 1.2))
    export(craft, "margin_note.glb")

    # ================================================================ Second Memory
    root, rcs, guns = empty("SecondMemory"), [], []
    Y0, PITCH, STATIONS = -37.5, 8.6, 8
    TWIST, T0, T1 = 1.25, -45.0, 38.0          # turns, and where the twist begins and ends
    STAND = Matrix(((1, 0, 0, 0), (0, 0, 1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))       # hull lofts run along Y; this stands them along Z


    def sector(deg):
        """Local X outward at `deg` round the spine, Y aft, Z the way round."""
        return Matrix.Rotation(-math.radians(deg), 4, "Y")


    def twist(y):
        """The twist eases in and out, so prow and stern run straight."""
        u = min(max((y - T0) / (T1 - T0), 0), 1)
        ease = .16
        if u < ease:
            v = u * u / (2 * ease)
        elif u > 1 - ease:
            v = 1 - ease - (1 - u) ** 2 / (2 * ease)
        else:
            v = u - ease / 2
        return 2 * math.pi * TWIST * v / (1 - ease)


    class Ribbon(Hull):
        """A broad flat hull carried round the spine. Rows are y, radius, half width, half thickness."""

        def __init__(self, rows, start, power=4.6, per=8, nose=(.25, .6)):
            self.rows, self.power, self.start = catmull(rows, per), power, start
            a, b = self.rows[0][0], self.rows[-1][0]
            n = int((b - a) / 2.05)                # even steps, so the twist stays smooth
            ys = [a, *(a + k for k in nose)] + [a + (b - a) * k / n for k in range(1, n + 1) if (b - a) * k / n > nose[-1] + .3]
            self.rows = [self.row(y) for y in ys]

        def axes(self, y):
            lo, hi = max(y - .05, self.rows[0][0]), min(y + .05, self.rows[-1][0])

            def centre(q):
                a = self.start + twist(q)
                return Vector((math.cos(a), 0, math.sin(a))) * self.row(q)[1] + Vector((0, q, 0))
            a = self.start + twist(y)
            n = Vector((math.cos(a), 0, math.sin(a)))
            t = centre(hi) - centre(lo)
            t = (t - n * t.dot(n)).normalized()
            return centre(y), t.cross(n), n, t

        def point(self, y, ang, scale=1.0):
            _, _, w, h = self.row(y)
            c, b, n, _ = self.axes(y)
            e = 2 / self.power
            u, v = math.copysign(abs(math.cos(ang)) ** e, math.cos(ang)), math.copysign(abs(math.sin(ang)) ** e, math.sin(ang))
            return c + b * (u * w * scale) + n * (v * h * scale)

        def frame(self, y, ang):
            """Surface frame: local Z outward from the hull, local Y aft along the ribbon."""
            p = self.point(y, ang)
            aft = (self.point(y + .05, ang) - self.point(y - .05, ang)).normalized()
            n = aft.cross(self.point(y, ang + .02) - self.point(y, ang - .02)).normalized()
            if n.dot(p - self.axes(y)[0]) < 0:
                n.negate()
            return Matrix.Translation(p) @ Matrix((aft.cross(n), aft, n)).transposed().to_4x4()

        def on_face(self, y, across, outer=1):
            """Frame on the broad face, `across` metres from the centreline."""
            w = self.row(y)[2]
            a = math.acos(math.copysign(abs(across / w) ** (self.power / 2), across))
            return self.frame(y, a if outer > 0 else -a)


    UPPER = Ribbon([(-62.5, 9.05, 6.15, 1.45), (-62.4, 9.05, 6.22, 1.75), (-62.2, 9.05, 6.32, 2.16), (-61.9, 9.05, 6.42, 2.45), (-61.3, 9.05, 6.55, 2.67), (-60.1, 9.06, 6.75, 2.77),
                    (-58.5, 9.08, 6.95, 2.80), (-56, 9.1, 7.25, 2.82), (-51, 9.2, 7.7, 2.85),
                    (-46, 9.3, 7.4, 2.75), (-38, 9.4, 6.0, 2.35), (-28, 9.4, 5.4, 2.2), (10, 9.4, 5.4, 2.2), (24, 9.2, 5.0, 2.05),
                    (32, 8.6, 3.9, 1.6), (37, 7.7, 2.5, 1.0), (40.5, 7.0, 1.0, .35)], math.pi / 2, nose=(.1, .3, .6, 1.2, 2.4))
    LOWER = Ribbon([(-60.6, 9.9, 7.3, 3.2), (-59.9, 9.9, 8.1, 4.1), (-57.5, 9.9, 8.7, 4.7), (-53, 9.9, 8.9, 4.85), (-45.5, 9.9, 8.8, 4.8),
                    (-42, 9.7, 7.9, 4.0), (-37, 9.5, 6.4, 2.75), (-29, 9.4, 5.5, 2.2), (10, 9.4, 5.4, 2.2), (24, 9.2, 5.0, 2.05),
                    (32, 8.6, 3.9, 1.6), (37, 7.7, 2.5, 1.0), (40.5, 7.0, 1.0, .35)], -math.pi / 2)
    RIBBONS = ((UPPER, "Upper"), (LOWER, "Lower"))
    BAY_Z, BX, BH_, BAY_A = -9.9, 7.0, 3.5, -44.4           # hangar: 14 m by 7 m clear, 14 m deep
    REST_Y, FLOOR = -51.2, BAY_Z - BH_
    SEAMS_Y = [-57.2, -50.4, -44.0, -37.6, -31.2, -24.8, -18.4, -12.0, -5.6, .8, 7.2, 13.6, 20.0, 26.4, 32.4]


    LAYERS = (-.13, -.13, .02, .02, .17, .32, .32, .17, .02, -.13, -.28, -.28, -.13, .02, .17, .17)

    def ribbon_paint(rib):
        def paint(y, a):
            c, s_ = math.cos(a), math.sin(a)
            if y <= rib.rows[0][0]:
                return HULL
            if y < rib.rows[0][0] + .28 or y > 38.6:
                return COPPER
            if abs(s_) < .16:                      # the edge gallery, sunk below the two faces
                return SEAM
            if abs(c) > .955:
                return COPPER                      # trim either side of the gallery
            if s_ < 0:
                return HULL                        # inner face cream, outer face moss: the colours turn over as it twists
            # each generation's plating laid over the last: the cream course steps across the moss, bay by bay
            lay = LAYERS[sum(y > q for q in SEAMS_Y)]
            return HULL if lay < c < lay + .26 else MOSS
        return paint


    bow = empty("BowSection", root)
    hulls = {}
    DECK_A = math.asin(.16)
    for rib, label in RIBBONS:
        bm = bmesh.new()
        seams = [q for q in SEAMS_Y if q > rib.rows[0][0] + 1]
        faces = rib.mesh(bm, 34, ribbon_paint(rib), seams, .988, .05)
        if rib is UPPER:                           # the commons window, tall and framed, on the port edge behind the bridge
            glass = [f for f, y, a in faces if -50.15 < y < -44.45 and abs(math.sin(a)) < .62 and rib.point(y, a).x > 0]
            recess(bm, glass, .10, .16, GLASS, COPPER)
        gallery = [f for f, y, a in faces if f.is_valid and f.material_index == SEAM and abs(math.sin(a)) < .16
                   and rib.rows[0][0] + 3.5 < y < 34 and not (rib is UPPER and -50.3 < y < -44.1 and rib.point(y, a).x > 0)
                   and not (rib is LOWER and y < -44)]
        recess(bm, gallery, .03, .16, SEAM, COPPER)
        hulls[label] = finish(bm, f"Ribbon_{label}_Hull", root)
        if rib is UPPER:                           # opening for the bridge window, across the bow
            bpy.context.view_layer.update()
            boolean(hulls[label], cutter((0, -62.25, BRIDGE[2] + 2.4), (7.3, 1.7, 4.36), SEAM))

    bm = bmesh.new()                               # the lower prow is copied so the hangar doors are cut from the hull's own nose
    LOWER.mesh(bm, 34, ribbon_paint(LOWER), [q for q in SEAMS_Y if q > -59], .988, .05)
    nose = finish(bm, "Nose", None)
    boolean(hulls["Lower"], cutter((0, (BAY_A - 70) / 2, BAY_Z), (2 * BX, 70 + BAY_A, 2 * BH_), FRAME))

    for rib, label in RIBBONS:
        bm = bmesh.new()
        y = rib.rows[0][0] + 4.2
        n = 0
        while y < 33.5:                            # lit ports all along both edges, one deck, evenly spaced
            for e in (-1, 1):
                q = rib.frame(y, 0 if e > 0 else math.pi)
                bridge = rib is UPPER and -51.0 < y < -43.6 and q.translation.x > 0
                hangar = rib is LOWER and y < -43.6
                seam = min(abs(y - k) for k in SEAMS_Y) < .55 or (rib is UPPER and abs(y + 55) < .8)
                if not (bridge or hangar or seam):
                    lit = (n * 5 + (e > 0) * 3) % 9 < 7
                    lit_pane(bm, q, .84, .50, lit, -.17, -.08, .08)
            n += 1
            y += 1.5 * abs(rib.axes(y)[3].y)       # equal steps along the ribbon, not along the ship
        if rib is LOWER:
            for k in range(8):                     # family cabins on two decks, in the thick walls either side of the hangar
                for e in (-1, 1):
                    for z in (-1.55, 1.55):
                        a = math.asin((abs(z) / rib.row(-52)[3]) ** (rib.power / 2)) * math.copysign(1, z)
                        lit_pane(bm, rib.frame(-57.4 + k * 1.56 + (.4 if k > 3 else 0), a if e > 0 else math.pi - a), .86, .56, (k * 3 + (z > 0) * 4 + e) % 7 != 0)
        for y in (-28.0, -8.8, 10.4, 23.2):        # shield emitters
            shield_emitter(bm, rib.on_face(y, 0), .8)
        finish(bm, f"Ribbon_{label}_Fittings", root)

    # ---- lifeboats, crew airlocks and the spacewalk rails, all on the calm outer faces of the ribbons
    def sideways(rib, y, across):
        """Which way local X must point to move away from the ribbon's centreline."""
        q = rib.on_face(y, across)
        return q, math.copysign(1, (rib.on_face(y, across + 1).translation - q.translation).dot(q.to_3x3() @ Vector((1, 0, 0))))

    for n, (rib, label, y) in enumerate(((UPPER, "Upper", -21.6), (UPPER, "Upper", 16.8), (LOWER, "Lower", -21.6), (LOWER, "Lower", 16.8))):
        q = rib.on_face(y, 2.4)                    # nine-seat drum boats, thrown straight outward
        bm = bmesh.new()
        lathe(bm, I, [(1.42, -2.5), (1.42, .6)], 22, HULL)
        hole = finish(bm, "Cutter", None, q)
        bpy.context.view_layer.update()
        boolean(hulls[label], hole)
        bm = bmesh.new()
        lathe(bm, I, [(.9, -2.35), (1.34, -2.0), (1.34, -.02), (1.22, .10)], 22, HULL)
        lathe(bm, I, [(1.24, .06), (1.36, -.04), (1.36, -.30), (1.24, -.30)], 22, COPPER, ring=True)
        box(bm, I, (0, 0, .11), (1.0, 1.5, .08), SEAM)
        box(bm, I, (0, 0, .15), (.86, 1.36, .08), COPPER, .03)
        box(bm, I, (0, .2, .20), (.34, .34, .04), LAMP)
        for e in (-1, 1):
            beam(bm, I, (e * .72, -.6, .24), (e * .72, .6, .24), .06, FRAME)
            for z in (-.55, .55):
                beam(bm, I, (e * .72, z, .06), (e * .72, z, .24), .05, FRAME)
        pod = finish(bm, f"EscapePod_{n + 1:02d}", root, q)
        marker(f"Escape_{n + 1:02d}", pod, (0, 0, .2), (0, 0, 1))
        collider(f"Collision_EscapePod_{n + 1:02d}", pod, (0, 0, -1.1), (2.6, 2.6, 2.6))
    LOCKS, airlocks, inners, lock_rooms = ((UPPER, "Upper", -33.1), (LOWER, "Lower", .6)), [], [], []      # between two galleries
    suit, suit_back = racked_suit()
    for n, (rib, label, y) in enumerate(LOCKS):
        q, out = sideways(rib, y, 2.4)
        for c, size in (((0, .15, -1.60), (3.0, 2.6, 2.4)), ((0, 0, -.30), (1.2, 2.2, 1.2)),       # lock chamber, outer doorway
                        ((-out * .9, .15, -3.52), (5.0, 2.6, 1.0)), ((0, -.05, -2.9), (1.2, 2.1, .6))):       # corridor, inner doorway
            hole = cutter(c, size, HULL)
            hole.matrix_basis = q
            bpy.context.view_layer.update()
            boolean(hulls[label], hole)
            long = (1.2, 2.2, 3.0) if c[2] == -.30 else size                 # the way in stays open past the skin
            mid = Vector((c[0], c[1], c[2] + (.9 if c[2] == -.30 else 0)))
            lock_rooms.append([q @ (mid + Vector((x_ * long[0] / 2, y_ * long[1] / 2, z_ * long[2] / 2))) for x_ in (-1, 1) for y_ in (-1, 1) for z_ in (-1, 1)])
        far, near = -out * 3.4, out * 1.6                                    # corridor ends
        for part, c, size in (("Floor", (0, -1.26, -1.6), (3, .4, 2.4)), ("Roof", (0, 1.6, -1.6), (3, .3, 2.4)),
                              ("CorridorFloor", (-out * .9, -1.26, -3.4), (5, .4, 1.24)), ("CorridorRoof", (-out * .9, 1.6, -3.5), (5, .3, 1.1)),
                              ("SideA", (-1.6, .15, -1.6), (.2, 2.6, 2.4)), ("SideB", (1.6, .15, -1.6), (.2, 2.6, 2.4)),
                              ("FrontA", (-1.05, .15, -.3), (.9, 2.6, .2)), ("FrontB", (1.05, .15, -.3), (.9, 2.6, .2)),
                              ("InnerA", ((min(far, near) - .6) / 2, .15, -2.91), (-.6 - min(far, near), 2.6, .2)),
                              ("InnerB", ((max(far, near) + .6) / 2, .15, -2.91), (max(far, near) - .6, 2.6, .2)),
                              ("Back", (-out * .9, .15, -4.12), (5, 2.6, .2)),
                              ("EndA", (far - out * .1, .15, -3.52), (.2, 2.6, 1.0)), ("EndB", (near + out * .1, .15, -3.52), (.2, 2.6, 1.0))):
            collider(f"Collision_Airlock_{n + 1:02d}_{part}", root, c, size, q)
        bm = bmesh.new()
        FL = -1.15                                 # local -Y is down inside: the lock has its own floor field
        for e in (-1, 1):                          # surround and guide lamps of the outer door
            box(bm, q, (e * .72, 0, .05), (.22, 2.64, .22), COPPER)
            box(bm, q, (0, e * 1.21, .05), (1.22, .22, .22), COPPER)
        box(bm, q, (0, -1.21, .18), (.5, .12, .08), LAMP)
        finish(bm, f"Airlock_{n + 1:02d}_Frame", root)
        bm = bmesh.new()
        box(bm, I, (0, FL + .03, -1.60), (2.9, .06, 2.3), SEAM)
        for k in range(8):                         # bar floor that boots can grip
            box(bm, I, (0, FL + .075, -.62 - k * .28), (2.7, .03, .06), COPPER)
        box(bm, I, (-out * .9, FL + .03, -3.52), (4.9, .06, .9), SEAM)
        for e in (-1, 1):                          # one suit on each side, the crew's own, its pack clipped to the wall
            z = -2.12
            box(bm, I, (e * 1.46, .10, z), (.06, 2.2, .84), MOSS)
            stand = Matrix(((0, e, 0, e * (1.42 - suit_back)), (0, 0, 1, FL + .09), (e, 0, 0, z), (0, 0, 0, 1)))
            copy = suit.copy()
            copy.transform(stand)
            bm.from_mesh(copy)
            bpy.data.meshes.remove(copy)
            box(bm, I, (e * 1.40, .96, z), (.14, .05, .5), COPPER)
            box(bm, I, (e * 1.20, -.70, -1.12), (.48, .07, .62), MOSS, .02)                    # fold-down seat by each suit
            box(bm, I, (e * 1.44, -.36, -1.12), (.05, .48, .60), HULL, .02)
            beam(bm, I, (e * .78, .95, -.55), (e * .78, .95, -2.6), .05, COPPER)              # overhead handholds
            beam(bm, I, (e * .72, -.75, -.52), (e * .72, .55, -.52), .05, COPPER)
            box(bm, I, (e * .75, 1.42, -1.6), (.16, .05, 2.0), LAMP)
        for z, face in ((-.46, -1), (-2.74, 1)):   # pressure controls by both doors: green when safe, red when not
            for k in range(2):
                lathe(bm, axis(out * -.98, .38 - k * .16, z, (0, 0, face)), [(.075, 0), (.075, .02), (.055, .02)], 12, FRAME)
            box(bm, I, (out * -.98, .02, z), (.26, .28, .07), FRAME)
            box(bm, I, (out * -.98, .06, z + face * .04), (.18, .10, .03), LILAC)
            for k in range(6):
                box(bm, I, (out * -.98 - .075 + k * .03, -.06, z + face * .04), (.02, .05, .03), COPPER)
        for e in (-1, 1):                          # inner frame, corridor lamps, rail and the pressure door at its end
            box(bm, I, (e * .66, -.05, -2.76), (.10, 2.3, .10), COPPER)
        box(bm, I, (0, 1.06, -2.76), (1.42, .10, .10), COPPER)
        box(bm, I, (-out * .9, 1.42, -3.52), (4.2, .05, .22), LAMP)
        beam(bm, I, (-out * 3.3, -.10, -3.96), (out * 1.5, -.10, -3.96), .05, COPPER)
        for k in range(4):
            box(bm, I, (out * (1.2 - k * 1.2), .55, -3.99), (.9, 1.1, .05), MOSS if k % 2 else COPPER)
            box(bm, I, (out * (1.2 - k * 1.2), .55, -3.97), (.8, 1.0, .05), HULL)
        box(bm, I, (-out * 3.36, -.05, -3.52), (.08, 2.1, .85), MOSS)
        box(bm, I, (-out * 3.31, .45, -3.52), (.05, .4, .3), LAMP)
        finish(bm, f"Airlock_{n + 1:02d}_Interior", root, q).data.set_sharp_from_angle(angle=math.radians(58))      # soft suits, square fittings
        bm = bmesh.new()
        box(bm, I, (0, -.05, 0), (1.22, 2.12, .10), HULL, .03)
        for f_ in (-1, 1):
            box(bm, I, (0, .40, f_ * .05), (.40, .56, .03), LAMP)
            box(bm, I, (0, -.40, f_ * .06), (.5, .08, .05), COPPER)
        for k, (state, m_) in enumerate((("Safe", GREEN), ("Unsafe", RED))):      # one part for each, so only one is ever lit
            lens = bmesh.new()
            for z, face in ((-.46, -1), (-2.74, 1)):
                lathe(lens, axis(out * -.98, .38 - k * .16, z, (0, 0, face)), [(.055, .02), (.055, .06), (.03, .08), (.001, .08)], 12, m_)
            lens = finish(lens, f"Airlock_{n + 1:02d}_Light_{state}", root, q)
            lit = Vector((1, 1, 1)) if state == "Safe" else Vector((.001, .001, .001))
            lens.scale = lit
            animate(lens, "scale", [(0, lit), (4, lit), (5, Vector((.001, .001, .001)) if state == "Safe" else Vector((1, 1, 1))), (45, Vector((.001, .001, .001)) if state == "Safe" else Vector((1, 1, 1)))], f"Airlock_{n + 1:02d}_Open")
        inner = finish(bm, f"Airlock_{n + 1:02d}_InnerDoor", root, q @ Matrix.Translation((0, 0, -2.92)))
        collider(f"Collision_Airlock_{n + 1:02d}_InnerDoor", inner, (0, -.05, 0), (1.2, 2.1, .12))
        inners.append((inner, q, out))
        bm = bmesh.new()
        box(bm, I, (0, 0, .05), (1.18, 2.18, .10), HULL, .03)
        box(bm, I, (0, .45, .10), (.40, .56, .05), FRAME)
        box(bm, I, (0, .45, .12), (.28, .44, .05), LAMP)
        box(bm, I, (0, -.35, .13), (.5, .08, .07), COPPER)
        leaf = finish(bm, f"Airlock_{n + 1:02d}_Door", root, q)
        collider(f"Collision_Airlock_{n + 1:02d}_Door", leaf, (0, 0, .05), (1.18, 2.18, .12))
        door = marker(f"Airlock_{n + 1:02d}", root, (0, 0, 0), (0, -1, 0))    # -Y out of the door, +Z up inside the lock
        door.matrix_basis = q @ Matrix.Translation((0, 0, .1)) @ Matrix(((1, 0, 0, 0), (0, 0, 1, 0), (0, -1, 0, 0), (0, 0, 0, 1)))
        airlocks.append((leaf, q, out))
    RAIL, grabs = -2.0, 0
    for rib, label, y0 in ((UPPER, "Upper", -56.0), (LOWER, "Lower", -58.6)):
        bm, line, y = bmesh.new(), [], y0
        while y < 33.4:
            line.append(rib.on_face(y, RAIL))
            y += 2.7 * abs(rib.axes(y)[3].y)
        for a, b in zip(line, line[1:]):
            beam(bm, I, a @ Vector((0, 0, .26)), b @ Vector((0, 0, .26)), .07, COPPER)
        for a in line:
            beam(bm, I, a @ Vector((0, 0, -.06)), a @ Vector((0, 0, .26)), .06, COPPER)
        for lock_rib, _, y in LOCKS:               # a branch from the main rail to the airlock's edge
            if lock_rib is rib:
                pts = [rib.on_face(y + 1.62, x) for x in (RAIL, -.6, .9, 2.4)]
                for a, b in zip(pts, pts[1:]):
                    beam(bm, I, a @ Vector((0, 0, .26)), b @ Vector((0, 0, .26)), .07, COPPER)
                for a in pts:
                    beam(bm, I, a @ Vector((0, 0, -.06)), a @ Vector((0, 0, .26)), .06, COPPER)
        finish(bm, f"SpacewalkRail_{label}", root)
        for y in ((-55, -46.4, -32.8, -.6, 32.4) if rib is UPPER else (-57.6, -43.0, -.6, 6.2, 32.4)):     # sensors or bay, guns, airlock, drive
            grabs += 1
            q = rib.on_face(y, RAIL)
            marker(f"Grab_{grabs:02d}", root, q @ Vector((0, 0, .26)), q.to_3x3() @ Vector((0, 0, 1)))

    # ---- prow fittings
    bm = bmesh.new()
    for y in (-50.1, -48.7, -47.3, -45.9, -44.5):                            # armoured frames across the commons glass
        pts = [UPPER.frame(y, math.radians(a)) @ Vector((0, 0, -.03)) for a in (-37, -24, -12, 0, 12, 24, 37)]
        if pts[0].x < 0:
            pts = [UPPER.frame(y, math.radians(180 - a)) @ Vector((0, 0, -.03)) for a in (-37, -24, -12, 0, 12, 24, 37)]
        for a, b in zip(pts, pts[1:]):
            beam(bm, I, a, b, .20, FRAME)
    SIDE = 0 if UPPER.point(-47, 0).x > 0 else math.pi
    for a in (-14, 14):
        pts = [UPPER.frame(-50.05 + k * .7, SIDE + math.radians(a)) @ Vector((0, 0, -.05)) for k in range(9)]
        for p, q in zip(pts, pts[1:]):
            beam(bm, I, p, q, .14, FRAME)
    glass = bmesh.new()
    bridge_window(bm, glass, Matrix.Translation(BRIDGE) @ Matrix.Rotation(-math.pi / 2, 4, "Z"), GLASS, inside=False)
    finish(glass, "BridgeGlass", bow)
    for k in range(4):                             # table lamps showing through the glass
        q = UPPER.frame(-49.4 + k * 1.4, SIDE)
        box(bm, q, (0, 0, -.13), (.06, .9, .04), LAMP)
    for e in (-1, 1):                              # survey apertures under armoured glass, let into the top of the prow
        q = UPPER.on_face(-57.6, e * 2.4)
        box(bm, q, (0, 0, .01), (1.7, 1.9, .10), COPPER, .04)
        box(bm, q, (0, 0, .04), (1.4, 1.6, .08), GLASS)
        for rib, y, x, z in ((UPPER, -47.6, 5.4, 1), (LOWER, -48.2, 6.3, -1)):
            p = rib.on_face(y, x).translation
            p.x = e * abs(p.x)
            cluster(bm, root, rcs, p, (0, 0, z), ((0, 0, z), (e, 0, .4 * z), (0, -1, .6 * z)), 1.0)
        colour = RED if e > 0 else GREEN           # port is +X
        for y, rib in ((-55.0, UPPER), (-56.8, LOWER)):
            q = rib.frame(y, 0 if (rib.point(y, 0).x > 0) == (e > 0) else math.pi)
            box(bm, q, (0, 0, .03), (.34, .55, .16), FRAME, .03)
            box(bm, q, (0, 0, .10), (.20, .36, .12), colour)
        shield_emitter(bm, LOWER.on_face(-54.6, e * 5.6), .8)
        shield_emitter(bm, UPPER.on_face(-53.2, e * 4.6), .8)
    q = UPPER.on_face(-50.9, .001)                 # second docking collar, on top of the prow
    q.translation = q @ Vector((0, 0, .34))
    lathe(bm, q, [(1.55, -.6), (1.42, -.22), (1.24, -.12)], 30, HULL)
    port(bm, q)
    marker("Bridge_01", root, BRIDGE, (0, -1, 0))                    # where the bridge set's origin sits
    marker("Port_02", root, q.translation, q.to_3x3() @ Vector((0, 0, 1)))
    finish(bm, "Prow_Fittings", bow)

    # ---- forward core: carries the lifts between the two prows, the bow collar, the torpedo tubes and the tractor
    CORE = Hull([(-57.4, 1.55, 1.55), (-56.6, 2.0, 2.0), (-53, 2.8, 2.9), (-47, 3.2, 3.2), (-42.6, 3.2, 3.2), (-41.6, 2.95, 2.95)], 2.3, 3)
    bm = bmesh.new()
    CORE.mesh(bm, 28, lambda y, a: MOSS if y > -45 else HULL, (-54.6, -50.0, -45.0), .975, .05)
    core_hull = finish(bm, "Core_Hull", bow)
    bpy.context.view_layer.update()
    boolean(core_hull, cutter((0, -55.7, .02), (1.80, 2.9, 2.0), HULL))      # a short room behind the bow collar
    bm = bmesh.new()
    lathe(bm, axis(0, -56.6, 0, (0, -1, 0)), [(.80, 0), (.80, 1.6)], 30, FRAME)
    boolean(core_hull, finish(bm, "Cutter", None))
    bm = bmesh.new()
    box(bm, I, (0, -55.7, -.975), (1.78, 2.86, .05), SEAM)
    for e in (-1, 1):
        box(bm, I, (e * .87, -55.7, .0), (.05, 2.86, 1.96), HULL)
        box(bm, I, (e * .84, -55.5, -.55), (.03, 2.3, .75), MOSS)
        beam(bm, I, (e * .81, -56.5, .05), (e * .81, -54.4, .05), .04, COPPER)
        box(bm, I, (e * .80, -55.7, -.94), (.04, 2.6, .03), LILAC)
    box(bm, I, (0, -55.7, .99), (1.78, 2.86, .05), HULL)
    box(bm, I, (0, -55.7, .955), (.34, 2.3, .03), LAMP)
    box(bm, I, (0, -54.31, .02), (1.3, .08, 1.96), COPPER, .02)              # inner pressure door, to the lifts
    box(bm, I, (0, -54.36, .0), (1.06, .06, 1.84), HULL, .02)
    box(bm, I, (0, -54.40, .42), (.30, .03, .40), LAMP)
    finish(bm, "DockPort_Vestibule", bow)
    bm = bmesh.new()                                                         # the lid swings in and lies flat along the starboard wall
    q = axis(.78, .0, 0, (0, -1, 0))
    lathe(bm, q, [(.001, 0), (.77, 0), (.79, .05), (.77, .12), (.60, .14), (.52, .18), (.001, .18)], 28, HULL)
    lathe(bm, q, [(.60, .13), (.68, .13), (.68, .16), (.60, .16)], 28, MOSS, ring=True)
    box(bm, q, (0, 0, .20), (.62, .09, .05), COPPER)
    lid = finish(bm, "DockPort_Lid", bow, Matrix.Translation((-.78, -57.22, 0)))
    collider("Collision_DockPort_Lid", lid, (.78, -.07, 0), (1.5, .16, 1.5))
    animate(lid, "rotation_euler", [(0, Vector((0, 0, 0))), (45, Vector((0, 0, math.radians(93))))], "DockPort_Open")
    marker("DockPort_Entry", bow, (0, -55.2, -.95), (0, 1, 0))
    bm = bmesh.new()
    NECK = Hull([(1.2, 1.7, 5.2, 0, -48.6), (3.2, 1.35, 4.7, 0, -48.8), (4.8, 1.45, 4.9, 0, -49.0), (6.0, 2.3, 5.9, 0, -49.3), (6.9, 3.6, 7.2, 0, -49.6)], 2.6, 3)
    for z in (1, -1):                              # faired necks, long in the direction of flight
        part = bmesh.new()
        NECK.mesh(part, 32, lambda y, a: HULL if y < 5.2 else MOSS, (5.2,), .97, .05)
        bmesh.ops.transform(part, matrix=Matrix(((1, 0, 0, 0), (0, 0, 1, 0), (0, z * (1 if z > 0 else .86), 0, 0), (0, 0, 0, 1))), verts=part.verts)
        me = bpy.data.meshes.new("tmp")
        part.to_mesh(me)
        part.free()
        bm.from_mesh(me)
        bpy.data.meshes.remove(me)
    finish(bm, "Core_Necks", bow)
    bm = bmesh.new()
    port(bm, axis(0, -57.9, 0, (0, -1, 0)), lid=False)
    launchers = []
    for e in (-1, 1):
        q = Matrix.Translation((e * 3.25, -55.2, .9)) @ ALONG                 # torpedo tubes, faired into the core
        lathe(bm, q, [(.80, 0), (.92, .5), (.95, 3.0), (.80, 5.6), (.35, 7.6), (.05, 8.2)], 28, HULL)
        lathe(bm, q, [(.55, -.14), (.86, -.14), (.90, .12), (.55, .12)], 28, COPPER, ring=True)
        lathe(bm, q, [(.56, -.02), (.56, .06)], 28, SEAM)
        box(bm, I, (e * 2.7, -51.8, .7), (1.2, 4.2, .8), HULL, .1)
        lathe(bm, q, [(1.0, 2.0), (1.0, 2.25)], 28, COPPER)
        launchers.append((Vector((e * 3.25, -55.36, .9)), Vector((0, -1, 0))))
        marker(f"Launcher_{len(launchers):02d}", root, *launchers[-1])
        small_window(bm, CORE.flank(e, -46.6, 1.0), True, .5, .8)
        small_window(bm, CORE.flank(e, -46.6, -1.0), True, .5, .8)
    TRACTOR = Vector((0, -55.3, -3.72))
    q = axis(*TRACTOR, (0, -1, -.10)) @ Matrix.Scale(.92, 4)                                         # the tractor: a stack of focusing rings above the hangar mouth
    box(bm, q, (0, 0, -1.55), (1.5, 1.5, 2.9), HULL, .2)
    lathe(bm, q, [(.60, -.60), (1.05, -.42), (1.05, -.12), (.60, -.10)], 32, HULL, ring=True)
    for k in range(3):
        lathe(bm, q, [(.62 + .16 * k, -.1 + .22 * k), (.86 + .16 * k, -.1 + .22 * k), (.86 + .16 * k, .04 + .22 * k), (.62 + .16 * k, .04 + .22 * k)], 32, COPPER, ring=True)
    lathe(bm, q, [(.58, -.1), (.50, .02), (.25, .10), (.05, .12)], 28, LILAC)
    for k in range(4):
        a = math.pi / 4 + k * math.pi / 2
        beam(bm, q, (.8 * math.cos(a), .8 * math.sin(a), -.12), (1.12 * math.cos(a), 1.12 * math.sin(a), .5), .10, FRAME)
    marker("Tractor_01", root, q @ Vector((0, 0, .6)), (0, -1, -.10))
    finish(bm, "Core_Fittings", bow)

    # ---- hangar
    bm = bmesh.new()
    MID, DEEP = (BAY_A - 58.2) / 2, 58.2 + BAY_A
    for e in (-1, 1):
        for y in (-56.4, -53.8, -50.6, -47.4, -44.7):                        # ribs, wall lamps, ceiling lamps
            box(bm, I, (e * (BX + .04), y, BAY_Z), (.12, .32, 2 * BH_), COPPER)
            if y < -45 and y > -57.5:
                box(bm, I, (e * (BX + .03), y + 1.6, BAY_Z + 2.2), (.10, 2.2, .18), LAMP)
                for x in (1.6, 4.6):
                    box(bm, I, (e * x, y + 1.6, BAY_Z + BH_ - .03), (.28, 2.4, .10), LAMP)
        box(bm, I, (e * 2.2, REST_Y, FLOOR + .004), (.10, 6.75, .012), LAMP)
        box(bm, I, (e * 5.2, BAY_A - .05, BAY_Z + 1.4), (2.6, .08, 1.2), HULL)               # deck officer's gallery: a shallow lit room
        for z in (.82, 1.98):
            box(bm, I, (e * 5.2, BAY_A - .32, BAY_Z + z), (2.7, .60, .10), FRAME)
        for x in (3.88, 5.2, 6.52):
            box(bm, I, (e * x, BAY_A - (.32 if x != 5.2 else .58), BAY_Z + 1.4), (.10, .60 if x != 5.2 else .08, 1.2), FRAME)
        box(bm, I, (e * 5.2, BAY_A - .28, BAY_Z + 1.06), (2.2, .34, .36), MOSS)
        for x in (4.5, 5.2, 5.9):
            box(bm, Matrix.Translation((e * x, BAY_A - .30, BAY_Z + 1.27)) @ Matrix.Rotation(math.radians(-25), 4, "X"), (0, 0, 0), (.5, .28, .03), LILAC)
        for k in range(3):                                                   # stowage along the back wall
            box(bm, I, (e * (2.6 + k * 1.45), BAY_A - .4, FLOOR + .95), (1.3, .7, 1.9), (HULL, MOSS, HULL)[k], .06)
        for y, x in ((REST_Y + 3.4, 1.72), (REST_Y - 3.35, 2.09)):           # clamp slides
            box(bm, I, (e * (x + .2), y, FLOOR + .02), (.9, .30, .05), COPPER)
    box(bm, I, (0, MID, FLOOR + .004), (.16, DEEP - .6, .012), LILAC)        # lit centreline and touchdown box
    for y in (REST_Y - 3.35, REST_Y + 3.4):
        box(bm, I, (0, y, FLOOR + .004), (4.4, .10, .010), LAMP)
    box(bm, I, (0, BAY_A - .06, FLOOR + 1.1), (1.5, .14, 2.2), HULL, .04)    # way in from the ship
    box(bm, I, (0, BAY_A - .06, FLOOR + 2.4), (1.5, .16, .16), LILAC)
    FIELD_Y = -57.0
    for e in (-1, 1):                                                        # emitter frame of the force field
        box(bm, I, (e * (BX + .11), FIELD_Y, BAY_Z), (.26, .50, 2 * BH_), COPPER)
        box(bm, I, (0, FIELD_Y, BAY_Z + e * (BH_ + .06)), (2 * BX, .50, .16), COPPER)
        box(bm, I, (e * (BX + .005), FIELD_Y, BAY_Z), (.06, .16, 2 * BH_ - .3), LILAC)
        box(bm, I, (0, FIELD_Y, BAY_Z + e * BH_), (2 * BX - .3, .16, .05), LILAC)
        box(bm, I, (e * 6.35, -50.6, BAY_Z + BH_ - .34), (.24, 12.2, .30), FRAME)            # gantry rails
        box(bm, I, (e * 5.2, BAY_A - .11, BAY_Z + 1.80), (2.3, .04, .16), LAMP)
        small_window(bm, axis(e * 1.45, BAY_A - .02, BAY_Z + 1.4, (0, -1, 0)), True, .5, .8)
        for k, (y, h, m_) in enumerate(((-48.6, 1.3, MOSS), (-47.0, 1.3, HULL), (-47.8, .9, FRAME))):   # cargo cases lashed along the walls
            box(bm, I, (e * 6.1, y, FLOOR + h / 2 + (1.3 if k == 2 else 0)), (1.2, 1.4, h), m_, .07)
            box(bm, I, (e * 6.1, y, FLOOR + h / 2 + (1.3 if k == 2 else 0)), (1.24, .10, h + .03), COPPER)
        box(bm, I, (e * 6.75, -53.0, FLOOR + 1.0), (.12, .9, 2.0), HULL, .03)                # side crew doors
        box(bm, I, (e * 6.75, -53.0, FLOOR + 2.15), (.14, .9, .10), LAMP)
        box(bm, I, (e * 6.1, -55.2, FLOOR + .45), (.8, 1.5, .5), FRAME, .06)                 # tool carts
        box(bm, I, (e * 6.1, -55.2, FLOOR + .74), (.7, 1.3, .08), COPPER)
    box(bm, I, (0, -45.3, BAY_Z + BH_ - .42), (12.9, .5, .36), COPPER, .05)                  # gantry, parked at the back
    box(bm, I, (3.4, -45.3, BAY_Z + BH_ - .75), (1.0, .8, .45), FRAME, .06)
    beam(bm, I, (3.4, -45.3, BAY_Z + BH_ - .9), (3.4, -45.3, BAY_Z + BH_ - 1.7), .08, FRAME)
    box(bm, I, (3.4, -45.3, BAY_Z + BH_ - 1.8), (.7, .16, .24), COPPER)
    finish(bm, "Hangar_Interior", bow)
    bm = bmesh.new()                                                         # force field: its own part, so the game can fade it
    uv = bm.loops.layers.uv.new("UVMap")
    f = bm.faces.new([bm.verts.new((x, FIELD_Y, BAY_Z + z)) for x, z in ((-BX + .02, -BH_ + .02), (BX - .02, -BH_ + .02), (BX - .02, BH_ - .02), (-BX + .02, BH_ - .02))])
    f.material_index = FIELD
    for loop, c in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
        loop[uv].uv = c
    finish(bm, "BayField_01", bow, unwrap=False)

    doors = []
    HY = min(LOWER.point(-60.6 + .04 * k, math.radians(a)).y for k in range(100) for a in range(0, 90, 3)
             if abs(LOWER.point(-60.6 + .04 * k, math.radians(a)).x) >= BX) - .03
    for e, label in ((1, "Port"), (-1, "Stbd")):                             # curved leaves, hinged on their outer edges
        leaf = nose.copy()
        leaf.data = nose.data.copy()
        link(leaf)
        leaf.name = leaf.data.name = f"HangarDoor_{label}"
        boolean(leaf, cutter((e * BX / 2, -62, BAY_Z), (BX - .08, 12, 2 * BH_ - .08), HULL), "INTERSECT")
        back = nose.copy()
        back.data = nose.data.copy()
        centre = Matrix.Translation((0, .45, BAY_Z))
        link(back, None, centre @ Matrix.Diagonal((1.3, 1, 1.3, 1)) @ Matrix.Translation((0, 0, -BAY_Z)))
        bpy.context.view_layer.update()
        boolean(leaf, back)
        pivot = Matrix.Translation((e * (BX + .48), HY, BAY_Z))          # hinged outboard of the opening, so the open door stands clear of it
        leaf.data.transform(pivot.inverted())
        leaf.parent, leaf.matrix_basis = bow, pivot
        doors.append((leaf, e))
        bm = bmesh.new()                                                     # stiffening panels and guide lights on the outer face
        for z in (-1.75, 0, 1.75):
            box(bm, I, (e * 3.5, -60.62, BAY_Z + z), (5.6, .10, 1.45), MOSS if z else HULL, .04)
        box(bm, I, (e * .42, -60.64, BAY_Z), (.10, .10, 4.8), LILAC)
        for z in (-2.3, 0, 2.3):                                             # hinge arms
            beam(bm, I, (e * (BX - .5), HY - .16, BAY_Z + z), (e * (BX + .48), HY - .10, BAY_Z + z), .20, COPPER)
        box(bm, I, (e * 1.6, -60.70, BAY_Z), (.9, .06, .14), COPPER)
        finish(bm, f"HangarDoor_{label}_Panels", leaf, pivot.inverted())
    bpy.data.objects.remove(nose)
    clamps = []
    for n, (e, y, x) in enumerate(((-1, REST_Y + 3.4, .95), (1, REST_Y + 3.4, .95), (-1, REST_Y - 3.35, 1.32), (1, REST_Y - 3.35, 1.32))):
        bm = bmesh.new()                                                     # slides in over one landing pad
        box(bm, I, (e * .77, 0, .16), (.34, .56, .28), FRAME, .03)
        box(bm, I, (e * .50, 0, .20), (.40, .44, .10), COPPER)
        clamps.append((finish(bm, f"BayClamp_{n + 1}", bow, Matrix.Translation((e * (x + .45), y, FLOOR))), e))

    # ---- the lit archive shaft
    SHAFT_F, SHAFT_A, L = -42.4, 27.0, 1.84
    FRAMES = [Y0 + PITCH * (i / 2 - .5) for i in range(17)]
    bm = bmesh.new()
    for x in (-L, L):
        for z in (-L, L):
            box(bm, I, (x, (SHAFT_F + 35) / 2, z), (.26, 35 - SHAFT_F, .26), COPPER)
    for n, (a, b) in enumerate(zip(FRAMES, FRAMES[1:])):
        s_ = L if n % 2 else -L
        for e in (-L, L):
            beam(bm, I, (-L, a, e), (L, a, e), .17, FRAME)
            beam(bm, I, (e, a, -L), (e, a, L), .17, FRAME)
            beam(bm, I, (-s_, a, e), (s_, b, e), .11, FRAME)
            beam(bm, I, (e, a, -s_), (e, b, s_), .11, FRAME)
    finish(bm, "Shaft_Truss", root)
    bm = bmesh.new()
    yc, yl = (SHAFT_F - 1 + SHAFT_A) / 2, SHAFT_A - SHAFT_F + 1
    box(bm, I, (0, yc, 0), (.12, yl, 1.5), FRAME)                            # I-beam with running rails on each side
    for z in (-1, 1):
        box(bm, I, (0, yc, z * .75), (.5, yl, .12), FRAME)
        box(bm, I, (0, yc, z * .86), (.42, yl, .10), LILAC)                  # light rails the length of the shaft
        for x in (-1, 1):
            box(bm, I, (x * .14, yc, z * .36), (.16, yl, .14), COPPER)
            box(bm, I, (x * .08, yc, z * .56), (.05, yl, .14), LILAC)
        for y in FRAMES:
            beam(bm, I, (0, y, z * .9), (0, y, z * L), .16, FRAME)
    finish(bm, "Shaft_Rails", root)

    # ---- library galleries: faired bridges from the shaft to each ribbon
    galleries, panels = empty("Galleries", root), []
    half = math.pi / 24
    for i in range(STATIONS):
        y = Y0 + PITCH * i
        for flip, (rib, label) in enumerate(RIBBONS):
            d = rib.axes(y)[2]
            m = Matrix((Vector((0, 1, 0)).cross(d), Vector((0, 1, 0)), d)).transposed().to_4x4()
            m.translation = (0, y, 0)
            _, rad, _, thick = rib.row(y)
            end = rad - thick + .55
            neck = Hull([(2.7, 1.7, 1.75), (3.3, 1.5, 1.6), (4.3, 1.25, 1.4), (end - 1.3, 1.35, 1.5), (end - .5, 2.0, 2.2), (end, 3.1, 3.3)], 3.0, 1)
            bm = bmesh.new()
            neck.mesh(bm, 16, lambda q, a: MOSS if q < 3.7 else HULL, (3.7,), .96, .04)
            bmesh.ops.transform(bm, matrix=STAND, verts=bm.verts)
            for e in (-1, 1):
                for z in (4.35, 5.25):
                    lit_pane(bm, STAND @ neck.flank(e, z, 0), .5, .46)
            if flip == 0:                                                    # the collar both bridges stand on
                c = ALONG.copy()
                lathe(bm, c, [(2.72, -1.9), (3.06, -1.9), (3.06, 1.9), (2.72, 1.9)], 18, HULL, True, half)
                for z in (-1.8, 1.55):
                    lathe(bm, c, [(2.9, z), (3.2, z), (3.2, z + .25), (2.9, z + .25)], 18, COPPER, True, half)
            finish(bm, f"Gallery_{i + 1:02d}_{label}", galleries, m)
            bm = bmesh.new()                                                 # light panels fore and aft, hinged at the shaft end
            for e in (-1, 1):
                q = STAND @ neck.frame(4.8, e * math.pi / 2)
                box(bm, I, (0, q.translation.y + e * .02, 1.05), (.55, .16, 2.0), LILAC)
            panels.append((finish(bm, f"GalleryLight_{i + 1:02d}_{label}", galleries, m @ Matrix.Translation((0, 0, 3.8))), y, 2))
    strip_mesh = None
    for rib, label in RIBBONS:                                               # light travels down both ribbons in short panels
        y, n = -40.0, 0
        while y < 31:
            q = rib.on_face(y, -rib.row(y)[2] * .72)
            if strip_mesh is None:
                bm = bmesh.new()
                box(bm, I, (0, .8, .02), (.16, 1.6, .10), LILAC)
                proto = finish(bm, "RibbonLight", root)
                strip_mesh = proto.data
                bpy.data.objects.remove(proto)
            n += 1
            ob = link(bpy.data.objects.new(f"RibbonLight_{label}_{n:02d}", strip_mesh), galleries, q)
            panels.append((ob, y, 1))
            y += 2.0 * abs(rib.axes(y)[3].y)

    # ---- shielded data cores round a closed hub, which is also the aft carriage depot
    CORES, COVERS = (30, 150, 270), (90, 210, 330)
    bm = bmesh.new()
    hub = Matrix.Translation((0, 25.4, 0)) @ ALONG
    lathe(bm, hub, [(2.7, 0), (3.0, .3), (3.0, 9.0), (2.7, 9.3)], 22, HULL)
    for z in (.6, 4.4, 8.0):
        lathe(bm, hub, [(3.12, z), (3.12, z + .3)], 22, COPPER)
    for deg in CORES:
        r = sector(deg)
        q = r @ Matrix.Translation((4.55, 26.2, 0)) @ ALONG
        lathe(bm, q, [(.5, 0), (1.15, .2), (1.5, .7), (1.5, 6.4), (1.15, 6.9), (.5, 7.1)], 22, MOSS)
        for z in (1.0, 3.35, 5.7):
            lathe(bm, q, [(1.58, z), (1.58, z + .28)], 22, COPPER)
        box(bm, r, (6.04, 29.7, 0), (.10, 1.4, .4), LILAC)
    finish(bm, "DataCores", root)

    # ---- reactor hull: armoured, with radiators set flush between the drive covers; the ribbons fair into its shoulders
    AFT = Hull([(33.4, 2.8, 2.8), (34.2, 4.3, 4.3), (36.2, 5.8, 5.8), (39.5, 6.6, 6.6), (44, 6.8, 6.8), (49, 6.5, 6.5), (53, 5.7, 5.7), (55.2, 5.0, 5.0), (55.9, 4.2, 4.2)], 2.0, 2)


    def off(a, deg):
        return abs((math.degrees(a) - deg + 180) % 360 - 180)


    bm = bmesh.new()
    faces = AFT.mesh(bm, 46, lambda y, a: MOSS if y < 41.3 or y > 53.2 else HULL, (41.3, 53.2), .975, .06)
    for deg in CORES:
        recess(bm, [f for f, y, a in faces if 42.0 < y < 52.6 and off(a, deg) < 20], .20, .20, SEAM, FRAME)
    for deg in CORES:                                                        # copper cooling fins inside the recesses
        for j in range(9):
            for k in (-1.5, -.5, .5, 1.5):
                box(bm, AFT.frame(43.0 + j * 1.1, math.radians(deg + k * 8.6)), (0, 0, -.12), (1.0, .10, .16), COPPER)
        shield_emitter(bm, AFT.frame(39.4, math.radians(deg)), .8)
    for a in (62, 118, 242, 298):                                            # stern manoeuvring clusters ahead of the drive covers
        p = AFT.frame(38.2, math.radians(a)).translation
        x, z = math.copysign(1, p.x), math.copysign(1, p.z)
        cluster(bm, root, rcs, p, Vector((p.x, 0, p.z)).normalized(),
                ((0, 0, z), (x, 0, .4 * z)), .9)
    finish(bm, "ReactorHull", root)

    # ---- faster-than-light drive: three curved copper field covers, each hinged along one edge
    RI, RO, SPAN, PY0, PY1, OPEN = 8.3, 9.3, math.radians(38), 41.0, 60.2, math.radians(24)
    HR, HT = RI * math.cos(SPAN) + .25, -RI * math.sin(SPAN) - .25            # hinge axis, radially and round the spine
    POSTS = (44.2, 48.0, 51.8)
    ftl = empty("FTLDrive", root)
    bm = bmesh.new()
    for deg in COVERS:
        r = sector(deg)
        for y in POSTS:
            beam(bm, r, (4.4, y, -3.4), (HR, y, HT), .70, FRAME)             # hinge posts and landing rests
            beam(bm, r, (4.4, y, 3.2), (HR - .75, y, -HT - .75), .50, FRAME)
            box(bm, r @ Matrix.Translation((HR - .72, y, -HT - .72)) @ Matrix.Rotation(-SPAN, 4, "Y"), (0, 0, 0), (.36, 1.0, .9), COPPER)
            lathe(bm, r @ axis(HR, y - .7, HT, (0, 1, 0)), [(.42, 0), (.42, 1.4)], 18, COPPER)
            beam(bm, r, (4.9, y + .72, -3.2), (HR - .1, y + .72, HT + .1), .24, COPPER)       # power feed
        beam(bm, r, (HR, POSTS[0] - 1.4, HT), (HR, POSTS[-1] + 1.4, HT), .30, FRAME)
    finish(bm, "FTL_Mounts", ftl)
    covers, coils = [], []


    def cover_angle(y):
        """Half width of a cover: full along the middle, drawn in to a rounded end fore and aft."""
        u = abs((y - (PY0 + PY1) / 2) / ((PY1 - PY0) / 2))
        return SPAN * (max(1 - u ** 4.5, 0) ** (1 / 2.2) * .82 + .18)


    for n, deg in enumerate(COVERS):
        hinge = sector(deg) @ Matrix.Translation((HR, 0, HT))
        unhinge = Matrix.Translation((-HR, 0, -HT))
        bm = bmesh.new()
        hoops = [PY0 + (PY1 - PY0) * (k + .5) / 6 for k in range(6)]
        ends = [PY0 + (PY1 - PY0) * (1 - math.cos(math.pi * k / 18)) / 2 for k in range(19)]
        rows = sorted([(y, 0) for y in ends if all(abs(y - q) > .75 for q in hoops)]
                      + [(q + d, g) for q in hoops for d, g in ((-.62, 0), (-.50, -.24), (.50, -.24), (.62, 0))])
        CELLS, loops = 11, []
        for y, groove in rows:
            h, loop = cover_angle(y), []
            for j in range(CELLS + 1):
                a = -h + 2 * h * j / CELLS
                edge = min(1, (h - abs(a)) * RO / .6)
                loop.append((RO - groove - .42 * (1 - edge), a))
            loop += [(RI + .12, h), *((RI, h - 2 * h * j / 10) for j in range(1, 10)), (RI + .12, -h)]
            loops.append([bm.verts.new(unhinge @ Vector((q * math.cos(a), y, q * math.sin(a)))) for q, a in loop])
        M = len(loops[0])
        for k in range(len(loops) - 1):
            for j in range(M):
                f = bm.faces.new((loops[k][j], loops[k][(j + 1) % M], loops[k + 1][(j + 1) % M], loops[k + 1][j]))
                groove = min(rows[k][1], rows[k + 1][1]) < 0
                rim = j in (0, 1, CELLS - 2, CELLS - 1, CELLS, M - 1) or rows[k + 1][0] < PY0 + .7 or rows[k][0] > PY1 - .7
                f.material_index = FRAME if j > CELLS else COPPER if groove else HULL
        for end in (loops[0], loops[-1]):
            bm.faces.new(end).material_index = HULL
        for y in POSTS:                                                      # knuckles tie the cover to its hinge tube
            for d in (-1.0, 1.0):
                box(bm, I, (.12, y + d, .10), (.62, .45, .62), FRAME)
        cover = finish(bm, f"FTL_Cover_{n + 1}", ftl, hinge @ Matrix.Rotation(OPEN, 4, "Y"))
        covers.append((cover, hinge))
        marker(f"FTL_{n + 1:02d}", cover, unhinge @ Vector((RI + .5, PY1 + .2, 0)), (0, 1, 0))
        for c, a in enumerate((-23, 0, 23)):
            q = unhinge @ Matrix.Rotation(-math.radians(a), 4, "Y")
            collider(f"Collision_FTL_Cover_{n + 1}{c + 1}", cover, (8.8, (PY0 + PY1) / 2, 0), (1.3, PY1 - PY0, 4.0), q)
            bm = bmesh.new()                                                 # field coils, inside and out, growing from mid length
            for x, w in ((RI - .05, .46),):
                for k in range(5):
                    box(bm, I, (x, (PY1 - PY0 - 3) * (k - 2) / 5, 0), (.12, (PY1 - PY0 - 3) / 5 - .5, w), LILAC)
            coils.append((finish(bm, f"FTL_Coil_{n + 1}{c + 1}", cover, q @ Matrix.Translation((0, (PY0 + PY1) / 2, 0))), c))

    # ---- three main engines, balanced round the axis
    bm, E, mains, drives = bmesh.new(), 2.85, [], []
    for n, deg in enumerate(CORES):
        c = sector(deg) @ Vector((E, 54.6, 0))
        q = Matrix.Translation(c) @ ALONG
        for a, b, ra, rb in ((5.0, 5.35, 1.64, 1.77), (6.4, 6.75, 1.98, 2.05)):
            lathe(bm, q, [(ra + .03, a), (rb + .03, b), (rb - .05, b), (ra - .05, a)], 22, LILAC, ring=True)
        lathe(bm, q, [(1.9, 0), (2.2, .5), (2.3, 1.2), (2.3, 2.6), (2.1, 3.2), (1.7, 3.6)], 22, HULL)
        lathe(bm, q, [(2.38, 2.1), (2.38, 2.4)], 22, COPPER)
        lathe(bm, q, [(1.35, 3.5), (1.55, 4.0), (1.95, 5.1), (2.32, 6.9), (2.40, 7.8), (2.24, 7.8), (2.12, 6.8), (1.78, 5.2), (1.4, 4.3), (.2, 4.2), (.2, 3.5)], 22, COPPER, ring=True)
        for k in range(10):                                                  # actuators and stiffeners round the throat
            w = q @ Matrix.Rotation(2 * math.pi * k / 10, 4, "Z")
            beam(bm, w, (2.0, 0, 3.2), (2.0, 0, 5.5), .14, FRAME)
            beam(bm, w, (2.0, 0, 5.5), (2.24, 0, 6.8), .14, FRAME)
        mains.append((c + Vector((0, 7.85, 0)), Vector((0, 1, 0))))
        marker(f"Main_{n + 1:02d}", root, *mains[-1])
        g = bmesh.new()
        lathe(g, ALONG, [(1.38, 0), (1.55, .30)], 22, LILAC)
        lathe(g, ALONG, [(.70, .30), (.55, .9), (.30, 1.5), (.06, 1.8)], 24, LILAC)
        drives.append(finish(g, f"DriveGlow_{n + 1}", root, Matrix.Translation(c + Vector((0, 4.32, 0)))))
    lathe(bm, Matrix.Translation((0, 55.6, 0)) @ ALONG, [(1.1, 0), (.9, 3.2), (.5, 4.0)], 22, FRAME)
    lathe(bm, Matrix.Translation((0, 59.4, 0)) @ ALONG, [(.32, 0), (.32, .3), (.2, .4)], 20, LAMP)              # stern light
    finish(bm, "EngineSection", root)

    # ---- beam emitters that stow under the hull: two at the prow, one on each ribbon amidships
    turrets, bezels = [], bmesh.new()
    for n, (rib, y, across, tilt) in enumerate(((UPPER, -44.6, 0, 80), (LOWER, -41.2, 0, 80), (UPPER, 1.6, 0, 0), (LOWER, 5.6, 0, 0))):
        q = rib.on_face(y, across + .001)
        if tilt and (q.to_3x3() @ Vector((0, 1, 0))).y > 0 and (q.to_3x3() @ (Matrix.Rotation(math.radians(tilt), 3, "X") @ Vector((0, 0, 1)))).y > 0:
            tilt = -tilt
        lathe(bezels, q, [(1.12, -.2), (1.5, -.2), (1.42, .12), (1.12, .16)], 24, COPPER, ring=True)
        lathe(bezels, q, [(1.13, -.2), (1.13, .06)], 24, SEAM)
        bm = bmesh.new()
        lathe(bm, I, [(.98, -.6), (.98, .1), (.86, .22)], 28, FRAME)
        turret_log = []
        lathe(bm, I, [(.80, .1), (.80, .40), (.66, .70), (.36, .88), (.05, .92)], 28, HULL)
        w = Matrix.Translation((0, 0, .56)) @ Matrix.Rotation(math.radians(tilt), 4, "X")
        box(bm, w, (0, 0, .42), (.62, .40, .8), FRAME, .05)
        for k in range(4):                                                   # stacked copper focusing plates
            lathe(bm, w, [(.12, .75 + k * .24), (.34 - k * .04, .75 + k * .24), (.34 - k * .04, .85 + k * .24), (.12, .85 + k * .24)], 14, COPPER, ring=True)
        lathe(bm, w, [(.13, .5), (.13, 1.72), (.08, 1.80)], 16, LILAC)
        ob = finish(bm, f"BeamEmitter_{n + 1}", root, q)
        d = (w.to_3x3() @ Vector((0, 0, 1))).normalized()
        guns.append((q @ (w @ Vector((0, 0, 1.9))), (q.to_3x3() @ d).normalized()))
        marker(f"Muzzle_{n + 1:02d}", ob, w @ Vector((0, 0, 1.9)), d)
        collider(f"Collision_BeamEmitter_{n + 1}", ob, (0, 0, .5), (2.0, 2.0, 1.2))
        turrets.append((ob, q))
    finish(bezels, "BeamEmitter_Bezels", root)

    # ---- carriages: aft-bound on one side of the beam, bow-bound on the other
    bm = bmesh.new()
    box(bm, I, (0, 0, 0), (1.05, 3.0, 1.35), HULL, .22)
    for e in (-1, 1):
        box(bm, I, (0, e * 1.1, 0), (1.12, .2, 1.42), COPPER)
        box(bm, I, (0, e * 1.5, 0), (.5, .08, .5), LILAC)
        box(bm, I, (.54, e * .5, .1), (.06, .6, .6), LAMP)
        for y in (-.5, .5):
            box(bm, I, (0, y, e * .69), (.55, .55, .06), LAMP)
            box(bm, I, (-.60, y, e * .36), (.24, .5, .24), FRAME)            # bogies gripping the rail
    proto = finish(bm, "ArchiveCarriage", root)
    car_mesh = proto.data
    bpy.data.objects.remove(proto)
    carriages, PER_TRACK, RUN_A, RUN_B = [], 5, -44.4, 27.6
    STEP = (RUN_B - RUN_A) / PER_TRACK
    shaft = empty("ArchiveCarriages", root)
    for e, label in ((1, "Aft"), (-1, "Fore")):
        for k in range(PER_TRACK):
            y = RUN_A + k * STEP if e > 0 else RUN_B - k * STEP
            turn = Matrix() if e > 0 else Matrix.Rotation(math.pi, 4, "Y")
            carriages.append((link(bpy.data.objects.new(f"Carriage_{label}_{k + 1}", car_mesh), shaft,
                                   Matrix.Translation((e * .93, y, 0)) @ turn), e))

    # ---- docking data for the game: rest, approach and hold poses, trigger zones and collision shapes
    REST = Vector((0, REST_Y, FLOOR + 2.73))
    dock = empty("Dock_01", root)
    marker("Dock_01_Rest", dock, REST, (0, 1, 0))
    marker("Dock_01_Approach", dock, REST + Vector((0, -30, 3.0)), (0, 1, 0))
    marker("Dock_01_Hold", dock, REST + Vector((0, -75, 3.0)), (0, 1, 0))
    collider("Trigger_01", dock, (0, MID, BAY_Z), (13.6, DEEP - .4, 6.8))
    marker("Port_01", root, (0, -57.9, 0), (0, -1, 0))
    solid = empty("Collision", root)
    collider("Collision_Prow", solid, (0, -53, 9.1), (15.6, 18.6, 5.8))
    collider("Collision_Core", solid, (0, -47.95, .8), (8.4, 12.5, 11.6))    # the front of it leaves the way in through the bow collar free
    for part, c, size in (("Roof", (0, -55.85, 3.8), (8.4, 3.3, 5.6)), ("Floor", (0, -55.85, -2.95), (8.4, 3.3, 3.95)),
                          ("Port", (2.53, -55.85, .0), (3.34, 3.3, 2.0)), ("Star", (-2.53, -55.85, .0), (3.34, 3.3, 2.0))):
        collider("Collision_Core_" + part, solid, c, size)
    for e, label in ((1, "Port"), (-1, "Stbd")):
        collider(f"Collision_HangarWall_{label}", solid, (e * 8.0, -51.4, BAY_Z), (1.9, 15.2, 8.6))
    collider("Collision_HangarRoof", solid, (0, -51.0, BAY_Z + 4.2), (15.8, 14.6, 1.3))
    collider("Collision_HangarFloor", solid, (0, -51.0, BAY_Z - 4.2), (15.8, 14.6, 1.3))
    collider("Collision_HangarBack", solid, (0, -42.4, BAY_Z), (15.4, 3.8, 8.0))
    for rib, label in RIBBONS:                                               # short straight boxes following each ribbon
        for k in range(20):
            y = -40 + k * 4.0
            c, b, n, t = rib.axes(y)
            _, _, w, h = rib.row(y)
            q = Matrix((b, t, n)).transposed().to_4x4()
            q.translation = c
            run = 4.2 / max(abs(t.y), .3)
            pieces = [((-w, w), (-run / 2, run / 2), (-h - .1, h + .1))]
            for room in lock_rooms:                                          # leave the airlocks open to walk into
                pts = [q.inverted() @ p for p in room]
                pieces = [r for box_ in pieces for r in box_minus(box_, [(min(p[i] for p in pts), max(p[i] for p in pts)) for i in range(3)])]
            for part, sides in enumerate(pieces):
                name = f"Collision_Ribbon_{label}_{k + 1:02d}" + (chr(65 + part) if len(pieces) > 1 else "")
                collider(name, solid, [(a + b) / 2 for a, b in sides], [b - a for a, b in sides], q)
    collider("Collision_Shaft", solid, (0, -4, 0), (6.2, 76, 6.2))
    collider("Collision_ReactorHull", solid, (0, 44.6, 0), (12.8, 22.4, 12.8))
    collider("Collision_Engines", solid, (0, 59.0, 0), (10.4, 7.0, 10.4))
    for ob, e in doors:
        flat = [v.co for v in ob.data.vertices]
        for part, (a, b) in enumerate(((.4, 2.8), (2.8, 5.2), (5.2, 7.6))):  # three boxes, each only as deep as the door is there
            ys = [v.y for v in flat if a - .4 <= abs(v.x) <= b + .4]
            collider(f"Collision_{ob.name}_{part + 1}", ob, (-e * (a + b) / 2, (min(ys) + max(ys)) / 2, 0), (b - a, max(ys) - min(ys), 2 * BH_ - .1))
    for ob, e in clamps:
        collider("Collision_" + ob.name, ob, (e * .62, 0, .16), (.66, .58, .30))

    # ---------------------------------------------------------------- animation
    IDLE, WAKE, BAY, CLAMP = "Idle_ArchiveCarriages", "Signature_GalleryWake", "BayDoor_Open", "BayClamps_Close"
    IGNITE, CHARGE, ARM = "Drive_Ignite", "FTL_Charge", "Weapons_Deploy"
    for ob, e in carriages:                       # each carriage ends where the next one began
        p = ob.location.copy()
        animate(ob, "location", [(0, p), (IDLE_LEN, p + Vector((0, e * STEP, 0)))], IDLE, "LINEAR")
    DIM = .06
    for ob, y, ax in panels:                      # light wakes from bow to stern, holds, then dims in order
        u = (y + 42) / 74
        t, d = 6 + 92 * u, 158 + 24 * u
        ob.scale = [DIM if k == ax else 1 for k in range(3)]
        animate(ob, "scale", [(f, Vector([v if k == ax else 1 for k in range(3)])) for f, v in
                              ((0, DIM), (t, DIM), (t + 14, 1), (d, 1), (d + 14, DIM), (SIG_LEN, DIM))], WAKE)
    for ob in drives:
        ob.scale = (1, .35, 1)
        animate(ob, "scale", [(0, Vector((1, .35, 1))), (18, Vector((1, .35, 1))), (60, Vector((1, 1.9, 1)))], IGNITE)
    for ob, hinge in covers:                      # the covers fold down as the coils light outward from mid length
        ob.rotation_mode = "QUATERNION"
        animate(ob, "rotation_quaternion", [(f, (hinge @ Matrix.Rotation(OPEN * k, 4, "Y")).to_quaternion())
                                            for f, k in ((0, 1), (20, 1), (60, .6), (110, 0), (150, 0))], CHARGE)
    for ob, c in coils:
        ob.scale = (1, .06, 1)
        animate(ob, "scale", [(f, Vector((w, k, w))) for f, k, w in
                              ((0, .06, 1), (8 + c * 12, .06, 1), (50 + c * 14, 1, 1), (112, 1, 1), (126, 1, 1.03), (150, 1, 1.02))], CHARGE)
    for ob, e in doors:
        animate(ob, "rotation_euler", [(0, Vector((0, 0, 0))), (75, Vector((0, 0, e * math.radians(112))))], BAY)
    for ob, e in clamps:
        animate(ob, "location", [(0, ob.location.copy()), (30, ob.location - Vector((e * .45, 0, 0)))], CLAMP)
    for ob, q in turrets:
        up, down = q.translation.copy(), q @ Vector((0, 0, -1.75))
        ob.location = down
        animate(ob, "location", [(0, down), (40, up)], ARM)
    for n, (ob, q, out) in enumerate(airlocks):   # lifts clear of its seal, then slides aside along the hull
        turn = q.to_3x3()
        lift, aside = q.translation + turn @ Vector((0, 0, .20)), q.translation + turn @ Vector((out * 1.45, 0, .20))
        animate(ob, "location", [(0, q.translation.copy()), (12, lift), (45, aside)], f"Airlock_{n + 1:02d}_Open")
    for n, (ob, q, out) in enumerate(inners):     # slides into the wall between lock and corridor
        p = ob.location.copy()
        animate(ob, "location", [(0, p), (30, p + q.to_3x3() @ Vector((-out * 1.22, 0, 0)))], f"Airlock_{n + 1:02d}_Inner_Open")
    export(root, NAME + ".glb")
    os.makedirs(os.path.join(HERE, "effects"), exist_ok=True)
    bpy.context.view_layer.update()
    fx = effects([o for o in root.children_recursive if o.type == "MESH" and not o.hide_render], lambda y: math.pi / 2 + twist(y))

    # ---------------------------------------------------------------- presentation scene, not exported
    for ob in root.children_recursive:
        if ob.name.startswith("SpacewalkRail"):                              # a 4 cm rail casts only broken threads at this distance
            ob.visible_shadow = False
    world = bpy.data.worlds.new("Space")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    coord = nt.nodes.new("ShaderNodeTexCoord")


    def ramped(source, lo, hi):
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        for el, (pos, col) in zip(ramp.color_ramp.elements, (lo, hi)):
            el.position, el.color = pos, col
        nt.links.new(source, ramp.inputs["Fac"])
        return ramp.outputs["Color"]


    def plus(a, b):
        add = nt.nodes.new("ShaderNodeVectorMath")
        nt.links.new(a, add.inputs[0])
        nt.links.new(b, add.inputs[1])
        return add.outputs[0]


    stars = []
    for scale, size, col in ((150, .040, (.85, .88, 1, 1)), (75, .018, (1, .9, .95, 1))):
        vor = nt.nodes.new("ShaderNodeTexVoronoi")
        vor.inputs["Scale"].default_value = scale
        nt.links.new(coord.outputs["Generated"], vor.inputs["Vector"])
        stars.append(ramped(vor.outputs["Distance"], (size, col), (size * 2, (0, 0, 0, 1))))
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value, noise.inputs["Detail"].default_value = 2.2, 8
    nt.links.new(coord.outputs["Generated"], noise.inputs["Vector"])
    haze = ramped(noise.outputs["Fac"], (.42, (.005, .007, .012, 1)), (.75, (.026, .022, .045, 1)))
    nt.links.new(plus(plus(*stars), haze), nt.nodes["Background"].inputs["Color"])


    def sun(name, toward, energy, color, angle=2):
        d = bpy.data.lights.new(name, "SUN")
        d.energy, d.color, d.angle = energy, color, math.radians(angle)
        o = link(bpy.data.objects.new(name, d))
        o.rotation_euler = Vector(toward).to_track_quat("-Z", "Y").to_euler()


    sun("Key", (.10, .80, -.62), 4.2, (1, .93, .82))
    sun("Rim", (-.75, -.70, -.05), 2.2, (.55, .72, 1))
    sun("Bounce", (.1, -.2, 1), .9, (.55, .62, .95), 30)
    sun("Fill", (-.5, .1, -.1), .55, (.8, .82, 1), 30)
    for y in (-55.0, -51.0, -47.0):                # what the hangar's lamps would throw
        d = bpy.data.lights.new("Hangar lamp", "AREA")
        d.energy, d.color, d.size = 700, (1, .80, .58), 5
        link(bpy.data.objects.new("Hangar lamp", d), matrix=Matrix.Translation((0, y, BAY_Z + 3.3)))

    scene.use_nodes = True
    ct = scene.node_tree
    layers = next((n for n in ct.nodes if n.type == "R_LAYERS"), None) or ct.nodes.new("CompositorNodeRLayers")
    comp = next((n for n in ct.nodes if n.type == "COMPOSITE"), None) or ct.nodes.new("CompositorNodeComposite")
    glare = ct.nodes.new("CompositorNodeGlare")
    glare.glare_type = "BLOOM"
    for key, val in (("Threshold", 1.2), ("Strength", .25), ("Size", .4)):
        if key in glare.inputs:
            glare.inputs[key].default_value = val
    ct.links.new(layers.outputs["Image"], glare.inputs["Image"])
    ct.links.new(glare.outputs["Image"], comp.inputs["Image"])

    cam = link(bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera")))
    cam.data.lens, cam.data.clip_end = 60, 4000
    scene.camera = cam
    scene.render.engine = "BLENDER_EEVEE_NEXT"
    scene.eevee.taa_render_samples = 16 if DRAFT else 48
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.render.resolution_x, scene.render.resolution_y = (800, 450) if DRAFT else (1600, 900)
    CRAFT = [o for o in craft.children_recursive if o.type == "MESH" and not o.hide_render]
    SHIP = [o for o in root.children_recursive if o.type == "MESH" and not o.hide_render]
    NEAR = [o for o in SHIP if o.parent == bow or o.name.startswith("Ribbon_")]


    def fit(obs, direction, up=(0, 0, 1), margin=.92):
        """Looks from `direction`, as close as the frame allows, centred on the objects' silhouette."""
        bpy.context.view_layer.update()
        cloud = np.array([ob.matrix_world @ v.co for ob in obs for v in list(ob.data.vertices)[::2]])
        back = Vector(direction).normalized()
        right = Vector(up).cross(back).normalized()
        top = back.cross(right)
        rot = Matrix((right, top, back)).transposed()
        p = cloud @ np.array(rot)
        tx = cam.data.sensor_width / 2 / cam.data.lens * margin
        ty = tx * 9 / 16
        r, l = (p[:, 0] + tx * p[:, 2]).max(), (-p[:, 0] + tx * p[:, 2]).max()
        t, b = (p[:, 1] + ty * p[:, 2]).max(), (-p[:, 1] + ty * p[:, 2]).max()
        dist = max((r + l) / 2 / tx, (t + b) / 2 / ty)
        cam.matrix_world = Matrix.Translation(rot @ Vector(((r - l) / 2, (t - b) / 2, dist))) @ rot.to_4x4()


    RESTING = {o: o.matrix_basis.copy() for o in [*root.children_recursive, *craft.children_recursive] if o.animation_data}

    def solo(*clips):
        """Plays only the named clips; everything else goes back to its rest pose."""
        for ob in [root, *root.children_recursive, craft, *craft.children_recursive]:
            if ob.animation_data:
                ob.update_tag()
                for tr in ob.animation_data.nla_tracks:
                    tr.mute = tr.name not in clips
        for ob, basis in RESTING.items():
            ob.matrix_basis = basis


    # ---------------------------------------------------------------- docking check: fly the cutter from hold to rest
    def tree(ob):
        return BVHTree.FromPolygons([ob.matrix_world @ v.co for v in ob.data.vertices], [p.vertices[:] for p in ob.data.polygons])


    def overlaps(moving, fixed):
        a, b = [(o.name, tree(o)) for o in moving], [(o.name, tree(o)) for o in fixed]
        return {(m, f) for m, tm in a for f, tf in b if m != f and tm.overlap(tf)}


    def place(pose, shift=(0, 0, 0)):
        craft.matrix_world = Matrix.Translation(shift) @ pose
        bpy.context.view_layer.update()


    bpy.context.view_layer.update()
    rest, approach, hold = (bpy.data.objects[f"Dock_01_{n}"].matrix_world.copy() for n in ("Rest", "Approach", "Hold"))
    solo(BAY, GEAR)
    scene.frame_set(SIG_LEN)
    hits, SOLID = set(), [o for o in NEAR if not o.name.startswith("BayField")]      # craft fly through the field
    for a, b, n in ((hold, approach, 4), (approach, rest, 15)):
        for k in range(n + 1):
            place(a.lerp(b, k / n))
            hits |= {(round(k / n, 2), *h) for h in overlaps(CRAFT, SOLID)}
    for shift in ((1.45, 0, 0), (-1.45, 0, 0), (0, 1.45, 0), (0, -1.45, 0), (0, 0, 1.45)):
        place(rest, shift)                         # 1.5 m of room on every side but the floor
        hits |= {("room", shift, *h) for h in overlaps(CRAFT, [o for o in SOLID if not o.name.startswith("BayClamp")]) if "Leg" not in h[0]}
    place(rest)
    solo(BAY, GEAR, CLAMP)
    scene.frame_set(SIG_LEN)
    hits |= {("clamped", *h) for h in overlaps(CRAFT, NEAR)}
    solo(BAY)
    for f in range(1, 77, 5):
        scene.frame_set(f)
        hits |= {(f, *h) for h in overlaps([o for o, _ in doors], NEAR)}
    check_control("ship RCS + main", rcs + mains)
    check_control("craft RCS + main", craft_rcs + [(Vector((0, 4.9, 0)), Vector((0, 1, 0)))])
    solo()
    place(Matrix())
    check_plumes("craft", craft_rcs, CRAFT)
    place(approach)
    folded = [c for c, *_ in covers] + [c for c, _ in coils]
    fixed = [o for o in SHIP if o not in folded and o.name != "FTL_Mounts"]
    solo(CHARGE)
    for f in range(1, 152, 25):
        scene.frame_set(f)
        hits |= {(f, *h) for h in overlaps([c for c, *_ in covers], fixed)}
        if f in (1, 151):
            check_plumes(f"ship, FTL covers at frame {f}", rcs + mains, SHIP)
    solo(ARM)
    scene.frame_set(SIG_LEN)
    check_plumes("beam emitters", guns, SHIP, 120)
    check_plumes("torpedo tubes", [(p + Vector((x, 0, z)), d) for p, d in launchers for x, z in ((0, 0), (.6, 0), (-.6, 0), (0, .6), (0, -.6))], SHIP, 120, 1)
    print("DOCKING OVERLAPS:", sorted(map(str, hits)) or "none")

    place(approach)
    solo(WAKE)
    scene.frame_set(1)
    fit(SHIP, (.80, -.95, .42))
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, NAME + ".blend"))
    os.makedirs(os.path.join(HERE, "renders"), exist_ok=True)


    def shot(name, clips, frame, obs, direction, up=(0, 0, 1), margin=.92, show=None):
        if VIEWS and name not in VIEWS:
            return
        solo(*clips)
        scene.frame_set(frame)
        for ob in SHIP + CRAFT:
            ob.hide_render = ob not in (show or obs)
        fit(obs, direction, up, margin)
        scene.render.filepath = os.path.join(HERE, "renders", name + ".png")
        bpy.ops.render.render(write_still=True)


    shot("1_hero", [WAKE, IGNITE], 130, SHIP, (.80, -.95, .42))
    shot("2_top", [WAKE, IGNITE], 130, SHIP, (0, 0, 1), (1, 0, 0))
    shot("3_side", [WAKE], 62, SHIP, (1, 0, .04))
    shot("4_rear", [WAKE, IGNITE], 130, SHIP, (-.75, .95, .38))
    shot("5_below", [CHARGE], 151, SHIP, (.75, -.62, -.62))
    place(Matrix())
    lamps = []                                                               # what the cabin's light strips would cast
    for y in (-2.6, -.7):
        d = bpy.data.lights.new("Cabin lamp", "POINT")
        d.energy, d.color, d.shadow_soft_size = 70, (1, .84, .64), .3
        lamps.append(link(bpy.data.objects.new("Cabin lamp", d)))
        lamps[-1].location = (0, y, .70)
    shot("6_craft", [GEAR, HATCH], SIG_LEN, CRAFT, (1, -.55, .30), margin=.66)
    for ob in lamps:
        bpy.data.objects.remove(ob)
    place(Matrix.Translation((-1, -74, FLOOR + 3.6)))                          # outside the open bay, turned to leave
    shot("7_launch", [BAY], SIG_LEN, [o for o in NEAR if o.parent == bow] + CRAFT, (.62, -1, .16), show=SHIP + CRAFT)


    # ---- the ship in a fight: emitters up, one beam and one torpedo away, shield raised
    for ob in fx.values():
        ob.hide_render = True
    away = []
    for n, length in ((0, 400), (2, 400)):
        p, d = guns[n]
        ray = link(bpy.data.objects.new("Beam away", fx["Beam"].data), matrix=marker("Aim", None, p, d).matrix_basis @ Matrix.Diagonal((1.6, length, 1.6, 1)))
        away.append(ray)
    p, d = launchers[0]
    away.append(link(bpy.data.objects.new("Torpedo away", fx["Torpedo"].data), matrix=Matrix.Translation(p + d * 15)))
    away.append(link(bpy.data.objects.new("Torpedo trail", fx["Beam"].data), matrix=Matrix.Translation(p + d * 13.4) @ Matrix.Rotation(math.pi, 4, "Z") @ Matrix.Diagonal((.8, 4, .8, 1))))
    away.append(link(bpy.data.objects.new("Shield up", fx["ShieldFlow"].data)))
    away.append(link(bpy.data.objects.new("Shield outline", fx["ShieldEdge"].data)))
    torpedo = next(o for o in away if o.name.startswith("Torpedo away"))
    torpedo.scale = (1.6, 1.6, 1.6)                                           # a touch larger than life, to read at this distance
    shot("21_combat", [ARM, IGNITE], SIG_LEN, SHIP + [torpedo], (.95, -.80, .34), margin=.86, show=SHIP)
    for ob in away:
        bpy.data.objects.remove(ob)

    def triangles(obs):
        n = 0
        for ob in obs:
            ob.data.calc_loop_triangles()
            n += len(ob.data.loop_triangles)
        return n


    print("LARGEST:", sorted(((triangles([o]), o.name) for o in SHIP), reverse=True)[:14])
    print("BUILD OK triangles: ship", triangles(SHIP), "craft", triangles(CRAFT), {k: triangles([o]) for k, o in fx.items()})


if __name__ == "__main__":
    build()
