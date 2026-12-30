"""Builds the medical bay of the Lamp Unbroken, inside the Infirmary module: six ordinary beds, a wide one, and an isolation room.

Run:  python ../tools/run_blender.py build_medical.py [--views 64,65 --draft]

Writes lamp_unbroken_medical_bay.blend, lamp_unbroken_medical_bay.glb and renders/64 and 65.
Metres. The origin is the ship's Room_Medical empty: on the sill of the door at the module's aft end, +Y into the room.
Bed_nn empties lie on the mattress, -Y toward the feet. Clips: Door_Open, Isolation_Door_Open, Scanner_Sweep.
"""
import math
import os
import random
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
VIEWS = sys.argv[sys.argv.index("--views") + 1].split(",") if "--views" in sys.argv else None
DRAFT = "--draft" in sys.argv                    # half size and few samples
TAU = 2 * math.pi

# ================================================================ kit: meshes, clips, docking data, studio
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.fps = 30
MATS = []


def material(name, color, metallic=0.0, rough=0.5, glow=0.0, emit=None, alpha=1.0):
    """Adds a plain Principled material and returns its index."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Metallic"].default_value = metallic
    b.inputs["Roughness"].default_value = rough
    if glow:
        b.inputs["Emission Color"].default_value = (*(emit or color), 1)
        b.inputs["Emission Strength"].default_value = glow
    if alpha < 1:
        b.inputs["Alpha"].default_value = alpha
        m.surface_render_method = "BLENDED"
    MATS.append(m)
    return len(MATS) - 1


def energy_image(name, alpha, low, high):
    """Glow picture whose colour runs from low to high with opacity; alpha is a height by width array."""
    a = np.clip(alpha, 0, 1).astype(np.float32)
    px = np.empty((*a.shape, 4), np.float32)
    for c in range(3):
        px[..., c] = low[c] + (high[c] - low[c]) * a ** 1.3
    px[..., 3] = a
    img = bpy.data.images.new(name, a.shape[1], a.shape[0], alpha=True)
    img.pixels.foreach_set(px.ravel())
    img.file_format = "PNG"
    img.pack()
    return img


def energy(name, img, glow):
    """Transparent emissive material driven by an embedded picture; returns its index."""
    i = material(name, (0, 0, 0), glow=glow)
    nt = MATS[i].node_tree
    b, tex = nt.nodes["Principled BSDF"], nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    nt.links.new(tex.outputs["Color"], b.inputs["Base Color"])
    nt.links.new(tex.outputs["Color"], b.inputs["Emission Color"])
    nt.links.new(tex.outputs["Alpha"], b.inputs["Alpha"])
    MATS[i].surface_render_method = "BLENDED"
    MATS[i].use_backface_culling = True
    return i


def noise(h, w, cells, seed, stretch=1.0):
    """Seamless smooth noise with zero mean and unit spread; stretch above 1 draws it out along the height."""
    fy, fx = np.meshgrid(np.fft.fftfreq(h) * h, np.fft.fftfreq(w) * w, indexing="ij")
    amp = np.exp(-((np.hypot(fy * stretch, fx) / cells) ** 2))
    amp[0, 0] = 0
    n = np.fft.ifft2(amp * np.exp(1j * np.random.default_rng(seed).uniform(0, TAU, (h, w)))).real
    return n / n.std()


def flames(h, w, seed, cells, stretch):
    """Slow tongues of light: soft bodies with a few brighter threads, seamless both ways."""
    iy, ix = np.meshgrid(np.arange(h), np.arange(w), indexing="ij")
    ix = (ix + noise(h, w, 4, seed) * w * .03).astype(int) % w
    body = np.clip(noise(h, w, cells, seed + 1, stretch)[iy, ix] * .5 + .35, 0, 1) ** 1.5
    thread = np.exp(-(noise(h, w, cells * 1.6, seed + 2, stretch)[iy, ix] / .16) ** 2)
    return body, thread * np.clip(noise(h, w, 5, seed + 3, stretch) * .6 + .4, 0, 1)


def smooth(a, b, x):
    x = min(max((x - a) / (b - a), 0), 1)
    return x * x * (3 - 2 * x)


def polar(r, th, y):
    return Vector((r * math.cos(th), y, r * math.sin(th)))


def link(ob, parent):
    bpy.context.collection.objects.link(ob)
    ob.parent = parent
    return ob


def empty(name, parent=None, loc=(0, 0, 0), rot=None, size=1.0):
    ob = link(bpy.data.objects.new(name, None), parent)
    ob.location = loc
    ob.empty_display_size = size
    if rot is not None:
        ob.rotation_euler = rot
    return ob


def pointer(name, parent, loc, forward, up=(0, 0, 1)):
    """Empty whose -Y axis points along forward, with +Z near up."""
    y = -Vector(forward).normalized()
    z = Vector(up) - y * Vector(up).dot(y)
    if z.length < 1e-4:
        z = y.orthogonal()
    z.normalize()
    return empty(name, parent, loc, Matrix((y.cross(z), y, z)).transposed().to_euler())


def finish(bm, name, parent, loc=(0, 0, 0), rot=(0, 0, 0), angle=35):
    """Turns a bmesh into an object, keeping only the materials it uses."""
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    used = sorted({f.material_index for f in bm.faces})
    for f in bm.faces:
        f.material_index = used.index(f.material_index)
        f.smooth = True
    sharp = [e for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle(0) > math.radians(angle)]
    bmesh.ops.split_edges(bm, edges=sharp)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    for i in used:
        mesh.materials.append(MATS[i])
    ob = link(bpy.data.objects.new(name, mesh), parent)
    ob.location, ob.rotation_euler = loc, rot
    return ob


def instance(name, mesh, parent, matrix):
    ob = link(bpy.data.objects.new(name, mesh), parent)
    ob.matrix_local = matrix
    return ob


def hull(name, points, parent, loc=(0, 0, 0)):
    """Convex helper mesh for collision or triggers: never rendered, no material."""
    bm = bmesh.new()
    vs = [bm.verts.new(p) for p in points]
    bmesh.ops.convex_hull(bm, input=vs)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    ob = link(bpy.data.objects.new(name, mesh), parent)
    ob.location = loc
    ob.hide_render = True
    ob.display_type = "WIRE"
    return ob


def hull_box(name, lo, hi, parent, loc=(0, 0, 0)):
    return hull(name, [(x, y, z) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])], parent, loc)


def box(bm, matrix, size, mat):
    geo = bmesh.ops.create_cube(bm, size=1, matrix=matrix @ Matrix.Diagonal((*size, 1)))
    for f in {f for v in geo["verts"] for f in v.link_faces}:
        f.material_index = mat


def block(bm, lo, hi, mat):
    lo, hi = Vector(lo), Vector(hi)
    d = hi - lo
    box(bm, Matrix.Translation((lo + hi) / 2), (abs(d.x), abs(d.y), abs(d.z)), mat)


def loft(bm, loops, mat, caps=True, closed=False):
    """Skins vertex loops. mat is an index or a function of (ring, side)."""
    vs = [[bm.verts.new(p) for p in lp] for lp in loops]
    n = len(vs[0])
    rings = list(zip(vs, vs[1:] + vs[:1])) if closed else list(zip(vs, vs[1:]))
    for i, (a, b) in enumerate(rings):
        for k in range(n):
            f = bm.faces.new((a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]))
            f.material_index = mat(i, k) if callable(mat) else mat
    if caps and not closed:
        for i, e in ((0, vs[0]), (len(rings) - 1, vs[-1])):
            bm.faces.new(e).material_index = mat(i, 0) if callable(mat) else mat


def tube(bm, pts, r, mat, sides=6, closed=False):
    """Pole through points; r is a number or one radius per point."""
    pts = [Vector(p) for p in pts]
    loops, n, ref = [], len(pts), None
    for i, p in enumerate(pts):
        a = pts[(i - 1) % n] if closed or i else p
        b = pts[(i + 1) % n] if closed or i < n - 1 else p
        t = (b - a).normalized()
        if ref is None:
            ref = t.orthogonal().normalized()
        ref = (ref - t * ref.dot(t)).normalized()
        q = t.cross(ref)
        rr = r[i] if isinstance(r, (list, tuple)) else r
        loops.append([p + (ref * math.cos(TAU * k / sides) + q * math.sin(TAU * k / sides)) * rr for k in range(sides)])
    loft(bm, loops, mat, closed=closed)


def lathe(bm, matrix, prof, sides, mat, closed=False):
    """Revolves (radius, height) pairs around local Z."""
    loft(bm, [[matrix @ Vector((r * math.cos(TAU * k / sides), r * math.sin(TAU * k / sides), h))
               for k in range(sides)] for r, h in prof], mat, closed=closed)


def facing(p, normal, up=(0, 1, 0)):
    """Frame at p with local Z along normal and local Y as close to up as possible."""
    z = Vector(normal).normalized()
    x = Vector(up).cross(z).normalized()
    m = Matrix((x, z.cross(x), z)).transposed().to_4x4()
    m.translation = p
    return m


AFT = Matrix.Rotation(-math.pi / 2, 4, "X")    # local Z becomes +Y


def unwrap(objects):
    bpy.context.view_layer.update()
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
        bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=.002)
        bpy.ops.object.mode_set(mode="OBJECT")


RESTS = []


def keys(ob, clip, path, frames, value):
    """Keyframes value(frame) as a linear track; same-named tracks export as one clip. Rest pose is restored."""
    rest = getattr(ob, path).copy()
    RESTS.append((ob, path, rest))
    for f in sorted(set(frames)):
        setattr(ob, path, value(f))
        ob.keyframe_insert(path, frame=f)
    ad = ob.animation_data
    act = ad.action
    act.name = f"{clip}_{ob.name}"
    for fc in act.fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR"
    slot = ad.action_slot
    track = ad.nla_tracks.new()
    track.name = clip
    st = track.strips.new(clip, 1, act)
    if st.action_slot is None:
        st.action_slot = slot
    ad.action = None
    setattr(ob, path, rest)


def tree(top):
    return [top, *top.children_recursive]


def export(name, top):
    """Writes one asset with its clips; the asset sits at the world origin."""
    last = max([int(st.frame_end) for o in tree(top) if o.animation_data for tr in o.animation_data.nla_tracks for st in tr.strips], default=1)
    scene.frame_start, scene.frame_end = 1, last
    scene.frame_set(1)
    mine, lent = set(tree(top)), []             # exact names in every file, even when another asset in the scene uses them too
    for ob in tree(top):
        plain = ob.name.rsplit(".", 1)[0] if ob.name[-4:-3] == "." and ob.name[-3:].isdigit() else ob.name
        other = bpy.data.objects.get(plain)
        if plain != ob.name and other not in mine:
            if other:
                other.name = plain + "~"
            lent.append((ob, ob.name, other, plain))
            ob.name = plain
    bpy.ops.object.select_all(action="DESELECT")
    for ob in tree(top):
        ob.select_set(True)
    bpy.ops.export_scene.gltf(filepath=os.path.join(HERE, name), export_format="GLB", use_selection=True, export_apply=True,
                              export_animations=True, export_animation_mode="NLA_TRACKS")
    for ob, was, other, plain in lent:
        ob.name = was
        if other:
            other.name = plain


def show(*clips):
    """Plays only the named clips by muting every other track; everything else goes back to its rest pose."""
    for ob, path, rest in RESTS:
        setattr(ob, path, rest)
    for ob in scene.objects:
        if ob.animation_data:
            for tr in ob.animation_data.nla_tracks:
                tr.mute = tr.name not in clips


def triangles(objects):
    n = 0
    for ob in objects:
        if ob.type == "MESH" and not ob.name.startswith(("Collision_", "Trigger_")):
            ob.data.calc_loop_triangles()
            n += len(ob.data.loop_triangles)
    return n


def sun(name, toward, energy, color, angle=2, shadow=True):
    d = bpy.data.lights.new(name, "SUN")
    d.energy, d.color, d.angle = energy, color, math.radians(angle)
    d.use_shadow = shadow
    o = link(bpy.data.objects.new(name, d), None)
    o.rotation_euler = Vector(toward).to_track_quat("-Z", "Y").to_euler()


def lamp(name, loc, power, color=(1, .62, .32), size=.6):
    d = bpy.data.lights.new(name, "POINT")
    d.energy, d.color, d.shadow_soft_size = power, color, size
    o = link(bpy.data.objects.new(name, d), None)
    o.location = loc
    return o


def area(name, loc, target, power, size, color=(1, .95, .88)):
    d = bpy.data.lights.new(name, "AREA")
    d.energy, d.size, d.color = power, size, color
    o = link(bpy.data.objects.new(name, d), None)
    o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return o


def studio(stars=True, back=(.16, .18, .21), bloom=.30, res=(1600, 900)):
    """Presentation only: background, bloom, camera and render settings. Nothing here is exported."""
    world = bpy.data.worlds.new("Space")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    bg = nt.nodes["Background"]
    if stars:
        coord = nt.nodes.new("ShaderNodeTexCoord")
        vor = nt.nodes.new("ShaderNodeTexVoronoi")
        vor.inputs["Scale"].default_value = 150
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[0].color = .02, (.85, .90, 1, 1)
        ramp.color_ramp.elements[1].position, ramp.color_ramp.elements[1].color = .060, (.0065, .0075, .015, 1)
        nt.links.new(coord.outputs["Generated"], vor.inputs["Vector"])
        nt.links.new(vor.outputs["Distance"], ramp.inputs["Fac"])
        nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    else:
        bg.inputs[0].default_value = (*back, 1)
    scene.use_nodes = True
    ct = scene.node_tree
    layers = next((n for n in ct.nodes if n.type == "R_LAYERS"), None) or ct.nodes.new("CompositorNodeRLayers")
    comp = next((n for n in ct.nodes if n.type == "COMPOSITE"), None) or ct.nodes.new("CompositorNodeComposite")
    glare = ct.nodes.new("CompositorNodeGlare")
    glare.glare_type = "BLOOM"
    for key, val in (("Threshold", 1.2), ("Strength", bloom), ("Size", .40)):
        if key in glare.inputs:
            glare.inputs[key].default_value = val
    ct.links.new(layers.outputs["Image"], glare.inputs["Image"])
    ct.links.new(glare.outputs["Image"], comp.inputs["Image"])
    cam = link(bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera")), None)
    cam.data.clip_start, cam.data.clip_end = .02, 6000
    scene.camera = cam
    scene.render.engine = "BLENDER_EEVEE_NEXT"
    scene.eevee.taa_render_samples = 16 if DRAFT else 48
    scene.eevee.shadow_pool_size = "1024"
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.render.resolution_x, scene.render.resolution_y = res


def shoot(name, loc, target, frame=1, lens=50, flat=False, res=None):
    """Renders one picture; name starts with its number, which --views can select."""
    if name not in VIEWS and name.split("_")[0] not in VIEWS if VIEWS else name.startswith("check"):
        return
    cam = scene.camera
    scene.frame_set(frame)
    cam.data.lens = lens
    cam.location = loc
    cam.rotation_euler = (0, 0, math.pi / 2) if flat else (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    if res:
        scene.render.resolution_x, scene.render.resolution_y = res
    scene.render.resolution_percentage = 50 if DRAFT else 100
    scene.render.filepath = os.path.join(os.environ.get("TEMP", HERE) if DRAFT else os.path.join(HERE, "renders"), name + ".png")
    bpy.ops.render.render(write_still=True)


def arch(w, h, c, y, z=0.0, n=6):
    """Rounded outline in the XZ plane standing on z, counter-clockwise."""
    out = []
    for sx, sz, a0 in ((1, 1, 0), (-1, 1, 90), (-1, 0, 180), (1, 0, 270)):
        cc = c if sz else min(c, .16)
        for q in range(n + 1):
            a = math.radians(a0 + 90 * q / n)
            out.append(Vector((sx * (w - cc) + cc * math.cos(a), y, z + (h - cc if sz else cc) + cc * math.sin(a))))
    return out


def wall_with_hole(bm, outline, hole, mat):
    edges = []
    for lp in (outline, hole):
        vs = [bm.verts.new(p) for p in lp]
        edges += [bm.edges.new((a, b)) for a, b in zip(vs, vs[1:] + vs[:1])]
    inside = lambda p: sum((a.z > p.z) != (b.z > p.z) and p.x < (b.x - a.x) * (p.z - a.z) / (b.z - a.z) + a.x for a, b in zip(hole, hole[1:] + hole[:1])) % 2
    drop = []
    for f in bmesh.ops.triangle_fill(bm, use_beauty=True, use_dissolve=False, edges=edges)["geom"]:
        if isinstance(f, bmesh.types.BMFace):
            f.material_index = mat
            if inside(f.calc_center_median()):
                drop.append(f)
    bmesh.ops.delete(bm, geom=drop, context="FACES_ONLY")


def cap_face(bm, points, mat):
    bm.faces.new([bm.verts.new(p) for p in points]).material_index = mat


def import_person(glb, clip, frame, loc, turn=0.0, tilt=None, tone=None):
    """Presentation: one of our own finished people, held at a frame of one of their clips."""
    have = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(HERE, glb))
    new = [o for o in bpy.data.objects if o not in have]
    rig = next(o for o in new if o.type == "ARMATURE")
    for t in rig.animation_data.nla_tracks:
        t.mute = True
        if t.name.split(".")[0] == clip:
            rig.animation_data.action = t.strips[0].action
            rig.animation_data.action_slot = t.strips[0].action_slot
    for o in new:
        if o.type == "MESH" and o.data.shape_keys and o.data.shape_keys.animation_data:
            for t in o.data.shape_keys.animation_data.nla_tracks:
                t.mute = True
    if tone:                                     # another skin tone: the face's picture and the hands' color
        import json
        look = json.load(open(os.path.join(HERE, "amarit_crew.tones.json")))[tone]
        for m in {m for o in new if o.type == "MESH" for m in o.data.materials if m}:
            for n in m.node_tree.nodes:
                if "Face" in m.name and n.type == "TEX_IMAGE" and n.image.colorspace_settings.name == "sRGB":
                    n.image = bpy.data.images.load(os.path.join(HERE, look["face_picture"]))
                if m.name.startswith("Skin") and n.type == "BSDF_PRINCIPLED":
                    n.inputs["Base Color"].default_value = (*look["skin_linear"], 1)
    act = rig.animation_data.action
    for fc in act.fcurves:                       # hold the pose whatever frame the room is on
        v = fc.evaluate(frame)
        fc.keyframe_points.clear()
        fc.keyframe_points.insert(1, v)
    hold = empty("Stand_" + clip, None, loc)
    hold.rotation_euler = (0, 0, math.radians(turn))
    for o in new:
        if o.parent is None:
            o.parent = hold
        if o.type == "MESH" and o.name.startswith("Icosphere"):
            o.hide_render = True
    return hold


LINEN = material("Painted panel linen", (.56, .50, .40), 0, .62)
TERRA = material("Cloth terracotta", (.38, .105, .045), 0, .80)
INDIGO = material("Cloth indigo", (.045, .065, .170), 0, .82)
SHEET = material("Bed linen", (.72, .69, .62), 0, .85)
DARK = material("Dark metal", (.060, .058, .060), .6, .48)
STEEL = material("Worn alloy", (.42, .41, .39), .8, .38)
GOLD = material("Gold seam", (.62, .38, .12), .8, .34)
WARM = material("Cabin light", (1.0, .80, .56), 0, .5, 2.6, (1.0, .74, .46))
EDGE = material("Indigo edge glow", (.25, .30, 1.0), 0, .5, 3.4, (.26, .30, 1.0))
DAY = material("Day lamp", (1.0, .86, .70), 0, .5, 1.5, (1.0, .80, .58))
LEAF = material("Healing herbs", (.10, .20, .055), 0, .75)
GLASS = material("Quiet glass", (.72, .82, .86), 0, .08, alpha=.16)
top = empty("MedicalBay")
LEN, ISO = 14.2, 10.7                            # room length; where the isolation room begins
SECTION = [(2.28, 0), (2.84, 1.35), (2.02, 3.35), (.92, 3.74), (-.92, 3.74), (-2.02, 3.35), (-2.84, 1.35), (-2.28, 0)]
outline = lambda y, d=0.0: [Vector((x * (1 - d / 2.6), y, d * .4 + z * (1 - d / 2.4) if z else -.06)) for x, z in SECTION]
wall_x = lambda z: 2.28 + .56 * z / 1.35 if z < 1.35 else 2.84 - .82 * (z - 1.35) / 2.0
C = Vector((0, 0, 1.35))

# ---------------------------------------------------------------- shell: padded panels between slim frames, one patched, high windows with inner shutters
bm = bmesh.new()
cuts = [0, 2.35, 4.7, 7.05, 9.4, ISO, 12.45, LEN]
for i, (a, b) in enumerate(zip(cuts, cuts[1:])):
    loft(bm, [outline(y, d) for y, d in ((a, -.03), (a + .06, .03), (b - .06, .03), (b, -.03))], lambda q, k: DARK if q != 1 and k != 7 else (STEEL if k == 7 else TERRA if (i, k) in ((3, 1),) else LINEN), caps=False)
for y in cuts[1:-1]:
    loft(bm, [outline(y + t, d) for t, d in ((-.05, -.03), (-.04, .10), (.04, .10), (.05, -.03))], lambda q, k: STEEL if k != 7 else DARK, caps=False)
hole = arch(.60, 2.02, .24, 0)
wall_with_hole(bm, outline(0, -.03), hole, LINEN)
cap_face(bm, outline(LEN, -.03), LINEN)
loft(bm, [arch(.60 + d, 2.02 + d, .24 + d, y) for d, y in ((0, -.20), (0, .05), (.09, .05), (.11, 0))], lambda i, k: GOLD if i == 1 else STEEL, caps=False)
for s in (-1, 1):                                # day lamps shaped like windows: morning light for people who have been long without a sun
    n = Vector((-s * 2.0, 0, -.82)).normalized()
    for y in (1.2, 3.5, 5.9, 8.2, 11.6, 13.3):
        z = 2.35
        m = facing((s * (wall_x(z) - .055), y, z), n, (0, 0, 1))
        rim = lambda w, h, c, t: [m @ Vector((p.x, p.z, t)) for p in arch(w, h, c, 0, -h / 2, 4)]
        loft(bm, [rim(.44, .56, .24, -.02), rim(.44, .56, .24, .05), rim(.37, .42, .18, .06), rim(.36, .40, .17, -.01)], lambda i, k: GOLD if i == 1 else STEEL, caps=False)
        cap_face(bm, rim(.36, .40, .17, .0), DAY)
    for a, b in ((.4, 2.2), (2.6, 4.5), (4.95, 6.85), (7.3, 9.2), (ISO + .2, 12.3), (12.6, 14.0)):          # soft light along the cornice
        tube(bm, [(s * .98, a, 3.60), (s * .98, b, 3.60)], .045, WARM, 8)
        block(bm, (s * 1.03 - .03, a, 3.56), (s * 1.03 + .03, b, 3.66), STEEL)
finish(bm, "Medical_Shell", top)
bm = bmesh.new()                                 # floor: warm planks of composite with an inlaid path from the door to every bed
for i in range(20):
    y0, y1 = LEN * i / 20, LEN * (i + 1) / 20
    block(bm, (-2.26, y0 + .006, -.05), (2.26, y1 - .006, .0), LINEN if i % 5 else STEEL)
block(bm, (-.03, .2, -.01), (.03, LEN - .8, .006), GOLD)
for y in (3.0, 6.55, 9.05):
    for s in (-1, 1):
        tube(bm, [(0, y - .35, .0), (s * .12, y - .10, .0), (s * .35, y, .0), (s * .95, y, .0)], .012, GOLD, 5)
finish(bm, "Medical_Floor", top)

# ---------------------------------------------------------------- beds
beds = []


def pill(w, l, r, z, n=5):
    return [Vector((sx * (w - r) + r * math.cos(math.radians(a + 90 * q / n)), sy * (l - r) + r * math.sin(math.radians(a + 90 * q / n)), z)) for sx, sy, a in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)) for q in range(n + 1)]


def bed(name, x, y, turn, w=.46, l=1.0, h=.62, quilt=TERRA, patch=INDIGO, bare=False):
    """Head toward local +Y. The mattress top is at h."""
    bm = bmesh.new()
    m = Matrix.Translation((x, y, 0)) @ Matrix.Rotation(math.radians(turn), 4, "Z")
    q = lambda lp: [m @ v for v in lp]
    loft(bm, [q(pill(w * .55, l * .62, .14, z)) for z in (0, .05)], DARK)
    loft(bm, [q(pill(w * .30, l * .45, .12, z)) for z in (.05, h - .24)], STEEL)
    loft(bm, [q(pill(w * k, l * k2, .20, z)) for k, k2, z in ((.90, .96, h - .26), (1.05, 1.03, h - .20), (1.05, 1.03, h - .13), (.98, 1.0, h - .12))], lambda i, k: GOLD if i == 1 else LINEN)
    loft(bm, [q(pill(w * k, l * k, .16, z)) for k, z in ((.96, h - .12), (1.0, h - .08), (1.0, h - .035), (.95, h))], SHEET)
    pw = w * .74
    loft(bm, [q([v + Vector((0, l * .74, 0)) for v in pill(pw * k, .15 * k, .10 * k, z)]) for k, z in ((.90, h - .01), (1.0, h + .03), (.96, h + .065), (.7, h + .08))], SHEET)
    if not bare:                                 # a quilt pieced from cloth people brought with them, turned down at the chest
        rows = [(-.98, .012), (-.60, .018), (-.20, .020), (.18, .022), (.30, .030)]
        for i, ((a, za), (b, zb)) in enumerate(zip(rows, rows[1:])):
            n = 4
            for j in range(n):
                u0, u1 = (-w * 1.01 + 2.02 * w * j / n, -w * 1.01 + 2.02 * w * (j + 1) / n)
                c = SHEET if i == 3 else patch if (i + j) % 3 == 0 else quilt if (i + j) % 3 == 1 else LINEN
                block_m = [m @ Vector(p) for p in ((u0, a * l, h + za), (u1, a * l, h + za), (u1, b * l, h + zb), (u0, b * l, h + zb))]
                cap_face(bm, block_m, c)
        for s in (-1, 1):
            vs = [bm.verts.new(m @ Vector(p)) for p in ((s * w * 1.01, -.98 * l, h + .012), (s * w * 1.01, .30 * l, h + .030), (s * w * 1.05, .30 * l, h - .16), (s * w * 1.05, -.98 * l, h - .16))]
            bm.faces.new(vs).material_index = quilt
        for t in (-.60, -.20, .18):
            tube(bm, [m @ Vector((-w * 1.0, t * l, h + .022)), m @ Vector((w * 1.0, t * l, h + .022))], .006, GOLD, 5)
    for s in (-1, 1):                            # low side rails and a head board
        tube(bm, [m @ Vector(p) for p in ((s * w * 1.08, .15 * l, h - .15), (s * w * 1.12, .20 * l, h + .13), (s * w * 1.12, .70 * l, h + .13), (s * w * 1.08, .75 * l, h - .15))], .014, GOLD, 7)
    loft(bm, [q([Vector((v.x, l * 1.05 + t, h + .10 + v.y)) for v in pill(w * .95, .26, .16, 0)]) for t in (0, .04)], TERRA if quilt == INDIGO else LINEN)
    finish(bm, name, top)
    pointer(f"Bed_{len(beds) + 1:02d}", top, m @ Vector((0, 0, h)), m.to_3x3() @ Vector((0, -1, 0)))
    e = [m @ Vector((sx * w * 1.1, sy * l * 1.05, z)) for sx in (-1, 1) for sy in (-1, 1) for z in (0, h)]
    hull(f"Collision_{name}", e, top)
    beds.append(m)


def chair(bm, x, y, turn, cloth):
    m = Matrix.Translation((x, y, 0)) @ Matrix.Rotation(math.radians(turn), 4, "Z")
    for sx in (-1, 1):
        tube(bm, [m @ Vector(p) for p in ((sx * .20, -.20, .0), (sx * .21, -.20, .36), (sx * .21, .20, .36), (sx * .20, .26, .0))], .016, GOLD, 6)
        tube(bm, [m @ Vector(p) for p in ((sx * .21, .18, .36), (sx * .21, .27, .84))], .016, GOLD, 6)
    loft(bm, [[m @ v for v in pill(.235 * k, .225 * k, .09, z)] for k, z in ((.94, .345), (1, .365), (1, .385), (.9, .402))], cloth)
    loft(bm, [[m @ Vector((v.x, .215 + (v.y + .16) * .19 + t, .66 + v.y)) for v in pill(.22, .17, .09, 0)] for t in (0, .045)], cloth)


bed("Bed_Treatment", -1.18, 3.55, 180, w=.44, h=.80, bare=True)
bed("Bed_Wide", 1.42, 3.80, 0, w=.66, l=1.22, h=.50, quilt=INDIGO, patch=TERRA)
for i, (s, y) in enumerate(((-1, 6.75), (1, 6.75), (-1, 9.30), (1, 9.30))):
    bed(f"Bed_Ward_{i + 1}", s * 1.72, y, 0, quilt=TERRA if i in (0, 3) else INDIGO, patch=INDIGO if i in (0, 3) else TERRA)
bed("Bed_Isolation", 0, 12.75, 0, h=.80, bare=True)

# ---------------------------------------------------------------- scanner: a hoop on rails that passes over the treatment bed
bm = bmesh.new()
TX, TY = -1.18, 3.55
for s in (-1, 1):
    tube(bm, [(TX + s * .66, TY - 1.12, .05), (TX + s * .66, TY + 1.12, .05)], .035, STEEL, 8)
    for e in (-1, 1):
        lathe(bm, Matrix.Translation((TX + s * .66, TY + e * 1.12, 0)), [(.06, 0), (.06, .09), (.03, .11)], 12, GOLD)
pan = facing((-2.50, TY - .2, 1.62), (1, 0, -.12), (0, 0, 1))
scr = lambda w, h, c, t, m: [m @ Vector((p.x, p.z, t)) for p in arch(w, h, c, 0, -h / 2, 3)]
loft(bm, [scr(.66, .62, .12, t, pan) for t in (-.10, .02)], lambda i, k: STEEL)
loft(bm, [scr(.62, .54, .10, t, pan) for t in (.02, .025)], DARK)
for q in range(17):                              # a calm trace, not an alarm
    x = -.52 + q * .065
    box(bm, pan @ Matrix.Translation((x, .10 + .05 * math.sin(q * .8), .032)), (.045, .012, .006), EDGE)
    if q % 2 == 0:
        box(bm, pan @ Matrix.Translation((x, -.12, .032)), (.040, .05 + .05 * abs(math.sin(q * 1.3)), .006), WARM)
finish(bm, "Scanner_Base", top)
bm = bmesh.new()
hoop = [(.66 * math.cos(a), .34 + .66 * math.sin(a) + .72) for a in [math.pi * q / 14 for q in range(15)]]
hoop = [(.66, .06)] + hoop + [(-.66, .06)]
tube(bm, [(x, 0, z) for x, z in hoop], [.06] + [.055] * 15 + [.06], LINEN, 10)
tube(bm, [(x * .925, 0, z - .04 if 1 < i < 15 else z) for i, (x, z) in enumerate(hoop[1:-1])], .018, EDGE, 6)
for i in (4, 8, 12):
    x, z = hoop[i]
    lathe(bm, facing((x, 0, z), (0, 1, 0)), [(.075, -.07), (.085, -.05), (.085, .05), (.075, .07)], 14, TERRA if i == 8 else GOLD)
scan = finish(bm, "Scanner", top, (TX, TY + .95, 0))

# ---------------------------------------------------------------- medic's station, supplies, washing, seats, herbs, isolation wall
bm = bmesh.new()
desk = [Vector(p) for p in ((0, 0, 0), (0, 0, .70), (.04, 0, .74), (.58, 0, .74), (.58, 0, .68), (.40, 0, .60), (.40, 0, 0))]
loft(bm, [[Vector((1.55 + p.x, y, p.z)) for p in desk] for y in (.55, .60, 1.95, 2.0)], lambda i, k: GOLD if i != 1 else LINEN if k > 1 else STEEL)
m1 = facing((2.38, 1.28, 1.18), (-1, 0, .10), (0, 0, 1))
loft(bm, [scr(.58, .46, .10, t, m1) for t in (-.08, .02)], STEEL)
loft(bm, [scr(.54, .39, .08, t, m1) for t in (.02, .025)], DARK)
for q in range(7):                               # one line for each bed
    box(bm, m1 @ Matrix.Translation((-.10, .15 - q * .05, .032)), (.62 - .04 * (q * 3 % 5), .018, .006), EDGE if q % 3 else WARM)
    lathe(bm, m1 @ Matrix.Translation((.40, .15 - q * .05, .028)), [(.014, 0), (.014, .008)], 8, GOLD)
for q, c in enumerate((TERRA, INDIGO, LINEN)):   # cups for tea and a stack of folded cloth
    lathe(bm, Matrix.Translation((1.72, .72 + q * .13, .74)), [(.030, 0), (.038, .07), (.032, .07), (.026, .01), (.002, .01)], 12, c)
    block(bm, (1.66, 1.62, .745 + q * .04), (1.90, 1.90, .78 + q * .04), (SHEET, TERRA, SHEET)[q])
for q in range(3):                               # supplies: rounded doors with a band of colour each, so they are found by eye and by hand
    y = .30 + q * .66
    loft(bm, [[Vector((x, y + .02 + (v.x + .30), 1.12 + v.y)) for v in pill(.30, 1.02, .08, 0)] for x in (-2.52, -2.02, -2.0)], lambda i, k: STEEL if i == 0 else LINEN)
    block(bm, (-2.0, y + .06, 1.52), (-1.985, y + .58, 1.62), (TERRA, INDIGO, GOLD)[q])
    tube(bm, [(-2.0, y + .52, 1.0), (-1.95, y + .52, 1.02), (-1.95, y + .52, 1.30), (-2.0, y + .52, 1.32)], .012, GOLD, 6)
lathe(bm, Matrix.Translation((2.02, 2.42, 0)), [(.10, 0), (.10, .60), (.24, .74), (.25, .80), (.21, .80), (.12, .69), (.01, .68)], 20, lambda i, k: STEEL if i > 2 else LINEN)        # wash basin
tube(bm, [(2.26, 2.42, .80), (2.26, 2.42, 1.04), (2.18, 2.42, 1.10), (2.08, 2.42, 1.05)], .016, GOLD, 8)
SEATS = [(1.25, 1.28, 90, INDIGO), (-.44, 2.22, 248, TERRA), (.50, 4.60, 270, INDIGO), (-.92, 8.02, 20, INDIGO), (.92, 8.02, -20, TERRA), (-1.85, 8.03, 0, TERRA), (1.0, 13.55, -60, INDIGO)]
for x, y, t, c in SEATS:
    chair(bm, x, y, t, c)
for s in (-1, 1):                                # bedside tables, reading lamps, herbs under the windows
    for y in (7.62, 10.17):
        x = s * 2.12
        if (s, y) == (-1, 7.62):
            x = -2.24
        lathe(bm, Matrix.Translation((x, y + .28, 0)), [(.12, 0), (.03, .03), (.03, .50), (.17, .53), (.17, .56), (.01, .56)], 16, lambda i, k: GOLD if i in (0, 3) else STEEL if i < 3 else LINEN)
        lathe(bm, Matrix.Translation((x, y + .28, .56)), [(.035, 0), (.045, .09), (.010, .10)], 10, TERRA if s > 0 else INDIGO)
        for q in range(7):
            a = TAU * q / 7
            tube(bm, [(x, y + .28, .64), (x + .06 * math.cos(a), y + .28 + .06 * math.sin(a), .76), (x + .12 * math.cos(a), y + .28 + .12 * math.sin(a), .78 + .02 * (q % 3))], [.006, .018, .004], LEAF, 5)
    for y in (6.75, 9.30, 3.80 if s > 0 else 6.75):
        lathe(bm, facing((s * 2.50, y + .75, 1.92), (-s, -.35, -.35), (0, 0, 1)), [(.04, -.05), (.04, .03), (.10, .10), (.09, .11), (.01, .08)], 14, lambda i, k: GOLD if i < 3 else WARM)
    for y in (5.9, 8.2):                         # planted sill
        m = Matrix.Translation((s * 2.36, y, 1.98))
        loft(bm, [[m @ Vector((v.x, v.y, z)) for v in pill(.10 * k, .42 * k, .08 * k, 0)] for k, z in ((.8, -.10), (1, .02), (.86, .02), (.84, -.01))], TERRA)
        for q in range(15):
            yy = -.34 + q * .049
            tube(bm, [m @ Vector((0, yy, 0)), m @ Vector((-s * .03 * (q % 3), yy + .02, .08)), m @ Vector((-s * (.05 + .03 * (q % 2)), yy + .03 * (q % 3 - 1), .13 + .03 * (q % 4)))], [.008, .024, .004], LEAF, 5)
loft(bm, [[Vector((x, 5.42 + v.x, 1.35 + v.y)) for v in pill(.40, .40, .10, 0)] for x in (-2.66, -2.62)], INDIGO)      # a mended hanging: seven bands round a light
for q in range(7):
    a = TAU * q / 7
    tube(bm, [(-2.60, 5.42 + r * math.cos(a + t), 1.35 + r * math.sin(a + t)) for r, t in ((.14, 0), (.22, .35), (.30, .55))], .016, (LINEN, TERRA, GOLD)[q % 3], 6)
lathe(bm, facing((-2.60, 5.42, 1.35), (1, 0, 0), (0, 0, 1)), [(.05, -.02), (.05, .02), (.01, .03)], 14, GOLD)
iw = outline(ISO, -.02)
wall_with_hole(bm, iw, arch(1.86, 2.70, .30, ISO, .10), LINEN)
loft(bm, [arch(1.86 + d, 2.70 + d, .30, ISO + t, .10 - d * .4) for d, t in ((0, -.05), (-.05, -.05), (-.05, .05), (0, .05))], GOLD, caps=False)
for x in (-.60, .60):
    block(bm, (x - .035, ISO - .05, 0), (x + .035, ISO + .05, 2.72), STEEL)
block(bm, (-.62, ISO - .06, 2.16), (.62, ISO + .06, 2.26), STEEL)
block(bm, (-.60, ISO - .03, 0), (.60, ISO + .03, .012), GOLD)
lathe(bm, Matrix.Translation((0, 12.75, 2.45)), [(.62, .06), (.62, -.02), (.52, -.06), (.44, -.02), (.44, .06)], 32, lambda i, k: WARM if i == 2 else STEEL, closed=True)      # surgery light, a ring that throws no hard shadow
for k in range(3):
    a = TAU * k / 3 + .5
    tube(bm, [(.52 * math.cos(a), 12.75 + .52 * math.sin(a), 2.50), (.18 * math.cos(a), 12.75 + .18 * math.sin(a), 3.72)], .022, GOLD, 6)
for s in (-1, 1):
    loft(bm, [[Vector((s * (2.32 - d), 12.6 + v.x, .56 + v.y)) for v in pill(.62, .50, .08, 0)] for d in (0, .42, .44)], lambda i, k: STEEL if i == 0 else LINEN)
    block(bm, (min(s * 1.86, s * 1.875), 12.05, .72), (max(s * 1.86, s * 1.875), 13.15, .80), TERRA if s > 0 else INDIGO)
for q in range(5):
    lathe(bm, Matrix.Translation((-2.06, 12.20 + q * .19, 1.06)), [(.05, 0), (.05, .12 + .02 * (q % 2)), (.03, .14), (.03, .17)], 12, lambda i, k: GOLD if i > 1 else (LINEN, TERRA, INDIGO)[q % 3])
finish(bm, "Medical_Fittings", top)
bm = bmesh.new()
for x0, x1 in ((-1.82, -.64), (.64, 1.82)):
    block(bm, (x0, ISO - .012, .12), (x1, ISO + .012, 2.76), GLASS)
block(bm, (-.60, ISO - .012, 2.27), (.60, ISO + .012, 2.76), GLASS)
finish(bm, "Isolation_Glass", top)


def sliding(name, y, face, tone):
    bm = bmesh.new()
    loft(bm, [arch(.63 - d, 2.10 - d, .20, t, -1.02) for d, t in ((.03, -.03), (0, -.01), (0, .015), (.03, .035))], lambda i, k: GOLD if i == 1 else tone)
    box(bm, Matrix.Translation((0, face * .045, -.25)), (.86, .025, .08), LINEN if tone != LINEN else TERRA)
    lathe(bm, facing((0, face * .035, .50), (0, face, 0), (0, 0, 1)), [(.19, 0), (.19, .03), (.14, .035), (.14, .005), (.01, .004)], 24, lambda i, k: STEEL if i < 2 else DARK if i == 2 else WARM)
    ob = finish(bm, name, top, (0, y, 1.03))
    hull_box(f"Collision_{name}", (-.63, -.05, -1.02), (.63, .05, 1.08), ob)
    return ob


door = sliding("Medical_Door", -.09, 1, TERRA)
idoor = sliding("Isolation_Door", ISO - .11, -1, LINEN)

# ---------------------------------------------------------------- collision and places
hull_box("Collision_Medical_Floor", (-2.3, 0, -.1), (2.3, LEN, 0), top)
for s, n in ((-1, "Stbd"), (1, "Port")):
    hull(f"Collision_Wall_{n}_Low", [(s * x, y, z) for y in (0, LEN) for x, z in ((2.24, 0), (2.80, 1.35), (2.98, 1.35), (2.45, 0))], top)
    hull(f"Collision_Wall_{n}_High", [(s * x, y, z) for y in (0, LEN) for x, z in ((2.80, 1.35), (1.98, 3.35), (2.15, 3.45), (2.98, 1.35))], top)
    hull_box(f"Collision_Medical_Front{n}", (min(s * .62, s * 2.8), -.1, 0), (max(s * .62, s * 2.8), .03, 3.7), top)
    hull_box(f"Collision_Isolation_{n}", (min(s * .60, s * 2.8), ISO - .05, 0), (max(s * .60, s * 2.8), ISO + .05, 3.7), top)
    hull_box(f"Collision_Isolation_Cabinet_{n}", (min(s * 1.86, s * 2.4), 11.98, 0), (max(s * 1.86, s * 2.4), 13.22, 1.06), top)
hull_box("Collision_Medical_End", (-2.8, LEN - .03, 0), (2.8, LEN + .1, 3.7), top)
hull_box("Collision_Desk", (1.55, .55, 0), (2.5, 2.0, .74), top)
hull_box("Collision_Supplies", (-2.6, .25, 0), (-1.98, 2.3, 2.2), top)
hull_box("Collision_Basin", (1.8, 2.2, 0), (2.4, 2.64, .8), top)
pointer("Entry_01", top, (0, 0, 0), (0, -1, 0))
for i, (p, d) in enumerate((((1.20, 1.28, 0), (1, 0, 0)), ((-.45, 3.55, 0), (-1, 0, 0)), ((-1.45, 1.28, 0), (-1, 0, 0)), ((1.45, 2.18, 0), (1, 0, 0)), ((.75, 12.75, 0), (-1, 0, 0)))):
    pointer(f"Interact_{i + 1:02d}", top, p, d)  # station, treatment bed, supplies, basin, isolation bed
for i, (x, y, t, c) in enumerate(SEATS):
    pointer(f"Seat_{i + 1:02d}", top, (x, y, 0), Matrix.Rotation(math.radians(t), 3, "Z") @ Vector((0, -1, 0)))

unwrap(tree(top))
for ob, clip in ((door, "Door_Open"), (idoor, "Isolation_Door_Open")):
    p0 = ob.location.copy()
    keys(ob, clip, "location", range(1, 32, 3), lambda f: p0 + Vector((1.22 * smooth(1, 31, f), 0, 0)))
s0 = scan.location.copy()
keys(scan, "Scanner_Sweep", "location", range(1, 182, 5), lambda f: s0 + Vector((0, -1.9 * (smooth(1, 91, f) - smooth(91, 181, f)), 0)))
export("lamp_unbroken_medical_bay.glb", top)
print("BUILD OK medical triangles:", triangles(tree(top)), "materials:", len({m.name for o in tree(top) if o.type == "MESH" for m in o.data.materials}))

# ---------------------------------------------------------------- presentation
studio(back=(.02, .02, .025), stars=False, bloom=.12)
for y in (1.2, 3.8, 6.4, 9.0, 12.4):
    lamp("Cabin", (0, y, 3.30), 125, (1, .88, .72), 1.1)
for s in (-1, 1):
    lamp("Fill", (s * .9, 5.4, 2.3), 34, (.82, .88, 1), .8)
    lamp("Isolation", (s * 1.1, 12.2, 2.6), 45, (1, .93, .84), .7)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "lamp_unbroken_medical_bay.blend"))
crew = import_person("amarit_crew.glb", "Talk", 60, (-.38, 3.35, 0), -80, tone="bronze")
lying = import_person("amarit_crew.glb", "Idle", 1, (0, 0, 0), 0)
lying.matrix_world = Matrix(((-1, 0, 0, TX), (0, 0, -1, TY + .82), (0, -1, 0, .80 + .125), (0, 0, 0, 1)))
friend = import_person("civilians/amarit_resident.glb", "Sit", 49, (-.44, 2.22, 0), 248)
elder = import_person("civilians/amarit_elder.glb", "Sit", 49, (.92, 8.02, 0), -20)
show("Scanner_Sweep")
shoot("64_medical_bay", (.62, .28, 1.98), (-.12, 6.6, 1.02), 40, 18)
shoot("65_medical_bed", (.62, 5.35, 1.78), (-1.05, 3.05, .88), 48, 23)
show("Isolation_Door_Open")
shoot("check_isolation", (0, 8.6, 1.75), (.0, 12.6, 1.0), 31, 20)
shoot("check_ward", (.0, 10.3, 1.9), (.2, 5.5, .8), 1, 18)
