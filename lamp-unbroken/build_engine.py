"""Builds the engine room of the Lamp Unbroken: the inside of the field generator's core, seen from the people who tend it.

Run:  python ../tools/run_blender.py build_engine.py [--views 62,63 --draft]

Writes lamp_unbroken_engine_room.blend, lamp_unbroken_engine_room.glb and renders/62 and 63.
Metres. The origin is the ship's Room_Engine empty: on the sill of the door at the end of the spine corridor, +Y aft.
The eight ribs along the wall are the inner legs of the eight coils seen outside, at the same angles.
Clips: Door_Open, Core_Idle (loops), Core_Charge, Core_Shutdown, Core_Breach_Warning (loops).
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


LINEN = material("Painted panel linen", (.46, .40, .30), .1, .6)
TERRA = material("Painted panel terracotta", (.34, .085, .035), .1, .58)
INDIGO = material("Painted panel indigo", (.030, .045, .160), .1, .55)
DARK = material("Dark metal", (.045, .043, .046), .8, .42)
STEEL = material("Worn alloy", (.36, .34, .32), .9, .36)
GOLD = material("Gold seam", (.62, .38, .12), .8, .34)
COPPER = material("Coolant copper", (.55, .22, .10), .9, .34)
WARM = material("Cabin light", (1.0, .72, .42), 0, .5, 3.0, (1.0, .64, .32))
CANDLE = material("Candle glow", (1.0, .55, .20), 0, .5, 4.2, (1.0, .46, .13))
DECK = material("Worn deck", (.20, .185, .165), .3, .62)
EDGE = material("Indigo edge glow", (.25, .22, 1.0), 0, .5, 5.0, (.24, .20, 1.0))
RED = material("Unsafe red", (1.0, .05, .03), 0, .5, 4.0)
top = empty("EngineRoom")
R, AX, LEN, LOW, UP = 3.2, .98, 12.3, -1.15, 1.02            # wall radius, height of the drive axis, length, two decks
ring = lambda r, y, n=40, a0=0.0: [Vector((r * math.cos(a0 + TAU * k / n), y, AX + r * math.sin(a0 + TAU * k / n))) for k in range(n)]
axis = Matrix.Translation((0, 0, AX)) @ AFT
half = lambda z: math.sqrt(max(R * R - (z - AX) ** 2, 0))    # half width of the room at a height

# ---------------------------------------------------------------- shell, frames and the eight coil legs
bm = bmesh.new()
cuts = [0, 1.95, 4.0, 6.05, 8.1, 10.15, LEN]
for i, (a, b) in enumerate(zip(cuts, cuts[1:])):
    loft(bm, [ring(r, y) for r, y in ((R + .06, a), (R, a + .07), (R, b - .07), (R + .06, b))], lambda q, k: DARK if q != 1 else (TERRA if i == 3 and k in (7, 8) else INDIGO if i == 1 and k in (13, 14) else LINEN if 1 < k < 19 else STEEL), caps=False)
for y in cuts[1:-1]:
    loft(bm, [ring(r, y + d) for r, d in ((R + .05, -.09), (R - .10, -.07), (R - .10, .07), (R + .05, .09))], lambda q, k: GOLD if q == 1 and k % 5 == 2 else DARK, caps=False)
door_hole = arch(.60, 2.02, .24, 0)
wall_with_hole(bm, ring(R + .06, 0), door_hole, LINEN)
cap_face(bm, ring(R + .06, LEN), STEEL)
loft(bm, [arch(.60 + d, 2.02 + d, .24 + d, y) for d, y in ((0, -.22), (0, .05), (.10, .05), (.12, 0))], lambda i, k: GOLD if i == 1 else DARK, caps=False)
for r, m in ((2.75, DARK), (1.9, GOLD), (1.3, DARK)):       # the aft bulkhead steps in toward the drive
    lathe(bm, axis, [(r, LEN), (r, LEN - .10 - (2.75 - r) * .12), (r - .18, LEN - .16 - (2.75 - r) * .12)], 32, m)
RIBS = [TAU * (k + .5) / 8 for k in range(8)]
for q, th in enumerate(RIBS):
    side = Vector((-math.sin(th), 0, math.cos(th)))
    at = lambda r, y: Vector((r * math.cos(th), y, AX + r * math.sin(th)))
    loft(bm, [[at(r, y) + side * w for r, w in ((R + .02, -.26), (R - .13, -.20), (R - .13, .20), (R + .02, .26))] for y in (.30, LEN - .25)], TERRA if q == 1 else LINEN)
    for w in (-.09, .09):
        tube(bm, [at(R - .14, .42) + side * w, at(R - .14, LEN - .4) + side * w], .028, COPPER, 6)
    for y in cuts[1:-1]:
        box(bm, Matrix.Translation(at(R - .13, y + .0)) @ Matrix.Rotation(-th, 4, "Y"), (.12, .22, .46), GOLD)
finish(bm, "Engine_Shell", top)

# ---------------------------------------------------------------- decks, stairs and railings
bm = bmesh.new()
LAND, Y0, Y1 = 1.9, 4.45, 10.45                  # end of the entry landing; first and last collar of the drive


def deck(x0, x1, a, b, z, mat=DECK, edge=GOLD):
    n = max(1, round((b - a) / .62))
    for i in range(n):
        block(bm, (x0, a + (b - a) * i / n + .008, z - .05), (x1, a + (b - a) * (i + 1) / n - .008, z), STEEL if i % 4 == 1 else mat)
    block(bm, (x0, a, z - .13), (x0 + .05, b, z - .01), edge)
    block(bm, (x1 - .05, a, z - .13), (x1, b, z - .01), edge)


def railing(points, h=1.02):
    pts = [Vector(p) for p in points]
    for a, b in zip(pts, pts[1:]):
        n = max(1, round((b - a).length / 1.0))
        for i in range(n + 1):
            p = a.lerp(b, i / n)
            tube(bm, [p, p + Vector((0, 0, h))], .019, STEEL, 6)
        for z, m, r in ((h, GOLD, .026), (h * .55, STEEL, .014)):
            tube(bm, [a + Vector((0, 0, z)), b + Vector((0, 0, z))], r, m, 8)


def steps(x0, x1, a, b, za, zb, n):
    for i in range(n):
        y, z = a + (b - a) * i / n, za + (zb - za) * (i + 1) / n
        block(bm, (x0, y, z - .045), (x1, y + (b - a) / n + .03, z), STEEL)
        block(bm, (x0, y, z - .012), (x1, y + .035, z + .003), GOLD)
    for x in (x0, x1):
        tube(bm, [(x, a, za - .06), (x, b, zb - .06)], .035, DARK, 6)
        tube(bm, [(x, a, za), (x, a, za + .95), (x, b, zb + .95), (x, b, zb)], .021, GOLD, 8)


W0, WL, WU = half(0) - .16, half(LOW) - .06, half(UP) - .20
deck(-W0, W0, .02, LAND, 0)
steps(-2.50, -1.60, LAND, 3.45, 0, UP, 5)        # up to the gallery, starboard
steps(-.50, .50, LAND, 3.12, 0, LOW, 6)          # down to the service deck, middle
deck(-WL, WL, 1.95, LEN - .05, LOW)
deck(-WU, -1.52, 3.45, LEN - .05, UP)
deck(1.52, WU, 3.0, LEN - .05, UP)
deck(-1.52, 1.52, 11.25, LEN - .05, UP)
railing([(-1.56, 3.55, UP), (-1.56, 11.28, UP), (1.56, 11.28, UP), (1.56, 3.04, UP), (WU - .08, 3.04, UP)])
railing([(-.58, LAND - .04, 0), (-1.52, LAND - .04, 0)])
railing([(.58, LAND - .04, 0), (W0 - .15, LAND - .04, 0)])
railing([(-W0 + .12, LAND - .04, 0), (-2.56, LAND - .04, 0)])
for s in (-1, 1):                                # brackets carry the gallery from the wall frames
    for y in cuts[2:-1]:
        tube(bm, [(s * 1.6, y, UP - .10), (s * 2.2, y, UP - .16), (s * (half(UP - .75) - .02), y, UP - .75)], .05, DARK, 6)
tube(bm, [(2.05, 11.75, LOW), (2.05, 11.75, UP + 1.0)], .024, GOLD, 8)
tube(bm, [(2.45, 11.75, LOW), (2.45, 11.75, UP + 1.0)], .024, GOLD, 8)
for q in range(8):
    tube(bm, [(2.05, 11.75, LOW + .27 * (q + 1)), (2.45, 11.75, LOW + .27 * (q + 1))], .016, STEEL, 6)
finish(bm, "Engine_Decks", top)

# ---------------------------------------------------------------- the drive: fixed parts
bm = bmesh.new()
for y, d in ((Y0 - .42, 1), (Y1 + .42, -1)):     # end hubs, bolted to the coil legs by four arms each
    lathe(bm, Matrix.Translation((0, 0, AX)) @ AFT, [(.80, y + d * .04), (.82, y - d * .12), (.88, y - d * .15), (1.02, y - d * .13), (1.12, y), (1.12, y + d * .12), (.80, y + d * .16), (.66, y + d * .20)], 32,
          lambda i, k: GOLD if i in (1, 4) else TERRA if i == 3 and k % 8 < 6 else LINEN if i == 2 else DARK)
    lathe(bm, axis, [(.28, y - d * .02), (.40, y - d * .07), (.60, y - d * .07), (.83, y), (.83, y + d * .1), (.28, y + d * .1)], 32, lambda i, k: CANDLE if i < 2 else EDGE, closed=True)      # open face: the light between eight swept vanes
    for q in range(8):
        a = TAU * q / 8
        tube(bm, [polar(r, a + t, y - d * o) + Vector((0, 0, AX)) for r, t, o in ((.26, 0, .16), (.45, .10, .15), (.66, .28, .13), (.86, .50, .10))], [.060, .050, .045, .060], TERRA if q == 1 else LINEN, 8)
    lathe(bm, facing((0, y - d * .10, AX), (0, -d, 0), (0, 0, 1)), [(.31, -.12), (.31, .06), (.25, .13), (.15, .16), (.13, .12), (.01, .12)], 24, lambda i, k: GOLD if i in (1, 3) else DARK if i in (0, 2) else CANDLE)
    for th in (RIBS[1], RIBS[2], RIBS[5], RIBS[6]):
        a, b = polar(1.0, th, y) + Vector((0, 0, AX)), polar(R - .16, th, y) + Vector((0, 0, AX))
        tube(bm, [a, a.lerp(b, .25), a.lerp(b, .75), b], [.15, .10, .10, .16], COPPER, 10)
        for t in (.25, .5, .75):
            lathe(bm, facing(a.lerp(b, t), b - a, (0, 1, 0)), [(.10, -.05), (.15, -.04), (.15, .04), (.10, .05)], 12, GOLD)
lathe(bm, axis, [(.47, Y0 - .3), (.47, Y1 + .3)], 24, EDGE)        # the thread of light that never quite goes out
for k in range(3):                               # saddles down to the service deck
    y = Y0 + .5 + k * 2.5
    for s in (-1, 1):
        loft(bm, [[Vector((s * x, y + t, z)) for x, z in ((.62, AX - .92), (.86, AX - .74), (1.02, LOW + .10), (1.10, LOW), (.55, LOW), (.55, LOW + .3))] for t in (-.16, .16)], STEEL)
        tube(bm, [(s * .80, y - .18, AX - 1.05), (s * .80, y + .18, AX - 1.05)], .06, GOLD, 10)
    loft(bm, [[Vector((r * math.cos(a), y + t, AX + r * math.sin(a))) for r, a in [(1.18, math.pi * (1.18 + .64 * q / 8)) for q in range(9)] + [(1.04, math.pi * (1.82 - .64 * q / 8)) for q in range(9)]] for t in (-.13, .13)], DARK)
for s in (-1, 1):                                # keel rails along the drive
    tube(bm, [(s * .55, Y0 - .3, AX - 1.22), (s * .55, Y1 + .3, AX - 1.22)], .07, STEEL, 8)
finish(bm, "Drive_Frame", top)

collars, sleeves, cells = [], [], []
for k in range(7):                               # turning collars, each repaired in its own colours
    bm = bmesh.new()
    tone = (LINEN, TERRA, LINEN, INDIGO, LINEN, LINEN, TERRA)[k]
    lathe(bm, AFT, [(.78, -.25), (1.02, -.24), (1.10, -.17), (1.10, .17), (1.02, .24), (.78, .25)], 32, lambda i, q: (STEEL if q % 4 == 0 else tone) if i == 2 else GOLD if i in (1, 3) else DARK)
    for q in range(8):
        a = TAU * (q + .5) / 8
        box(bm, Matrix.Rotation(-a, 4, "Y") @ Matrix.Translation((1.115, 0, 0)), (.05, .26, .13), GOLD if q % 2 else DARK)
        tube(bm, [polar(1.09, a - .14, 0), polar(1.17, a - .10, 0), polar(1.17, a + .10, 0), polar(1.09, a + .14, 0)], .022, COPPER, 6)
    ob = finish(bm, f"Drive_Collar_{k + 1}", top, (0, Y0 + k, AX))
    ob.rotation_mode = "XYZ"
    collars.append(ob)
    if k == 6:
        continue
    bm = bmesh.new()                             # the light between two collars: candle in the middle, indigo at its edges
    lathe(bm, AFT, [(.52, -.25), (.60, -.20), (.66, -.10), (.69, 0), (.66, .10), (.60, .20), (.52, .25)], 32, lambda i, q: CANDLE if i in (1, 2, 3, 4) else EDGE)
    cells.append(finish(bm, f"Core_Glow_{k + 1}", top, (0, Y0 + k + .5, AX), angle=80))
    bm = bmesh.new()                             # shutter sleeve, parked under its collar
    lathe(bm, AFT, [(.70, -.24), (.755, -.24), (.755, .24), (.70, .24)], 32, lambda i, q: (DARK if q % 8 == 0 else STEEL) if i == 1 else GOLD, closed=True)
    sleeves.append(finish(bm, f"Core_Shutter_{k + 1}", top, (0, Y0 + k, AX)))

# ---------------------------------------------------------------- where the heat, power and coolant go
bm = bmesh.new()
for s in (-1, 1):
    for k in range(3):
        y = Y0 + .5 + k * 2.5
        x = half(LOW + .75) - .30
        lathe(bm, Matrix.Translation((s * (x - .02), y + .85, LOW)), [(.24, .02), (.27, .10), (.27, 1.05), (.20, 1.22), (.06, 1.28)], 16, lambda i, q: GOLD if i == 0 else (TERRA if (k + s) % 3 == 0 else INDIGO if k == 1 else LINEN) if i == 1 else STEEL)      # coolant tanks
        tube(bm, [(s * .80, y, AX - 1.05), (s * 1.25, y, LOW + .10), (s * (x - .35), y + .30, LOW + .10), (s * (x - .02), y + .55, LOW + .10), (s * (x - .02), y + .62, LOW + .3)], .055, COPPER, 8)
        tube(bm, [(s * (x - .02), y + .85, LOW + 1.25), (s * (x - .02), y + .85, UP - .28), (s * (half(UP - .4) - .14), y + .85, UP - .20), (s * (half(UP + .7) - .10), y + .85, UP + .7), (s * (half(UP + 1.6) - .10), y + .85, UP + 1.6), (s * (half(UP + 2.0) - .02), y + .85, UP + 2.0)], .055, COPPER, 8)
        for z in (.55, 1.45):                    # flow marks point the way out to the radiator bands
            w = half(UP + z) - .16
            lathe(bm, facing((s * w, y + .85, UP + z), (-s * .5 * z / 1.5, 0, 1), (0, 1, 0)), [(.10, -.07), (.10, .02), (.02, .13)], 10, GOLD)
for s in (-1, 1):                                # heat exchanger fins high on the walls
    for k in range(3):
        for q in range(9):
            y = 4.35 + k * 2.05 + q * .17
            a = math.radians(48)
            m = Matrix.Translation((s * (R - .13) * math.cos(a), y, AX + (R - .13) * math.sin(a))) @ Matrix.Rotation(-a if s > 0 else a - math.pi, 4, "Y")
            box(bm, m, (.22, .035, .62), STEEL if q % 4 else GOLD)
finish(bm, "Coolant", top)

# ---------------------------------------------------------------- control station on the landing, hand shutdown, tools and spares
bm = bmesh.new()
con = [Vector((x, 0, z)) for x, z in ((0, 0), (0, .74), (.05, .80), (.42, .92), (.46, .90), (.46, .60), (.34, .10), (.34, 0))]
loft(bm, [[Vector((x, 1.30 + p.x, p.z)) for p in con] for x in (.95, 1.0, 2.50, 2.55)], lambda i, k: GOLD if i != 1 else LINEN if k in (0, 5, 6) else DARK)
face = facing((1.75, 1.49, .855), (0, -.31, .95), (0, 1, 0))
for i, (x, m) in enumerate(((-.55, EDGE), (0, CANDLE), (.55, EDGE))):
    box(bm, face @ Matrix.Translation((x, .03, .012)), (.42, .20, .012), DARK)
    for q in range(7):
        box(bm, face @ Matrix.Translation((x - .165 + q * .055, -.05 + .02 * (3 - abs(q - 3)) + .03, .020)), (.030, .04 + .035 * (3 - abs(q - 3)), .008), m)
for q in range(9):
    lathe(bm, face @ Matrix.Translation((-.64 + q * .16, -.13, .008)), [(.022, 0), (.022, .014), (.012, .022)], 10, (GOLD, WARM, TERRA)[q % 3])
box(bm, Matrix.Translation((2.0, .20, 1.72)), (1.10, .05, .62), DARK)                    # diagram of the drive on the forward wall
for q in range(7):
    lathe(bm, facing((1.58 + q * .14, .235, 1.72), (0, 1, 0), (0, 0, 1)), [(.05, 0), (.05, .012)], 10, WARM if q != 3 else EDGE)
tube(bm, [(1.52, .24, 1.72), (2.48, .24, 1.72)], .012, GOLD, 6)
for s in (-1, 1):
    lathe(bm, facing((s * 1.05, .06, 2.25), (0, 1, 0), (0, 0, 1)), [(.13, 0), (.13, .05), (.10, .08)], 14, lambda i, k: GOLD if i == 0 else WARM)
SX = -2.05                                       # hand shutdown: a pillar with a wheel anyone can turn, beside the door
lathe(bm, Matrix.Translation((SX, .62, 0)), [(.20, 0), (.20, .05), (.11, .10), (.11, .92), (.17, .98), (.17, 1.10), (.05, 1.14)], 16, lambda i, k: GOLD if i in (0, 4) else TERRA)
tube(bm, [(SX, .50, .30), (SX, .30, .26), (SX - .10, .16, .10), (SX - .10, .16, -.04)], .045, STEEL, 8)
box(bm, Matrix.Translation((SX, .10, 1.72)), (.62, .04, .34), TERRA)
for q in range(3):
    box(bm, Matrix.Translation((SX - .18 + q * .18, .13, 1.72)) @ Matrix.Rotation(.5, 4, "Y"), (.05, .02, .26), LINEN)
BX, BY = -1.95, 11.55                            # bench, tools and spares on the service deck
block(bm, (-WL + .10, 10.95, LOW + .84), (-1.15, 12.15, LOW + .90), GOLD)
block(bm, (-WL + .12, 10.97, LOW), (-1.75, 12.13, LOW + .84), LINEN)
for q in range(3):
    block(bm, (-1.76, 11.02 + q * .37, LOW + .12), (-1.735, 11.34 + q * .37, LOW + .74), (TERRA, INDIGO, LINEN)[q])
    tube(bm, [(-1.72, 11.10 + q * .37, LOW + .6), (-1.70, 11.18 + q * .37, LOW + .6), (-1.72, 11.26 + q * .37, LOW + .6)], .012, GOLD, 6)
box(bm, Matrix.Translation((-1.45, 11.28, LOW + .95)), (.16, .22, .10), STEEL)
tube(bm, [(-1.45, 11.12, LOW + .98), (-1.45, 11.02, LOW + .98)], .02, GOLD, 8)
box(bm, Matrix.Translation((-1.1, LEN - .10, LOW + 1.35)), (1.5, .04, .72), INDIGO)
for q in range(6):                               # tools on their own painted outlines
    x = -1.70 + q * .24
    tube(bm, [(x, LEN - .16, LOW + 1.10), (x, LEN - .16, LOW + 1.45 + .05 * (q % 3))], .016, GOLD, 8)
    lathe(bm, facing((x, LEN - .16, LOW + 1.52 + .05 * (q % 3)), (0, -1, 0), (0, 0, 1)), [(.055, -.012), (.055, .012), (.028, .014)], 6 + q % 3 * 3, STEEL)
for q in range(2):                               # spare collar segments in a rack
    for w in range(3):
        a = [math.radians(28 + 60 * z / 6) for z in range(7)]
        o = Vector((.95 + q * .02, 11.55 + w * .20, LOW + .10 + q * .52))
        loft(bm, [[o + Vector((r * math.cos(t) - .4, dy, r * math.sin(t) - .35)) for r, dy in ((.85, -.06), (.97, -.06), (.97, .06), (.85, .06))] for t in a], (LINEN, TERRA, INDIGO)[(q + w) % 3])
for z in (.05, .57, 1.09):
    block(bm, (.45, 11.42, LOW + z), (1.45, 12.12, LOW + z + .035), DARK)
for x in (.47, 1.43):
    for y in (11.44, 12.10):
        tube(bm, [(x, y, LOW), (x, y, LOW + 1.12)], .022, STEEL, 6)
for i, y in enumerate((1.0, 3.0, 5.0, 7.1, 9.1, 11.2)):    # lights: overhead strips and lamps under the gallery
    for s in (-1, 1):
        a = math.radians(74)
        box(bm, Matrix.Translation((s * (R - .16) * math.cos(a), y, AX + (R - .16) * math.sin(a))) @ Matrix.Rotation(s * math.radians(16), 4, "Y"), (.20, 1.1, .05), WARM)
        if y > 4:
            box(bm, Matrix.Translation((s * 1.95, y, UP - .115)), (.12, .7, .03), WARM)
seat = Matrix.Translation((2.52, .55, 0))
lathe(bm, seat, [(.17, 0), (.17, .03), (.035, .05), (.035, .34), (.19, .37), (.20, .40), (.16, .42), (.01, .425)], 20, lambda i, k: INDIGO if i > 4 else GOLD if i == 4 else STEEL)
finish(bm, "Engine_Fittings", top)
bm = bmesh.new()
tube(bm, [Vector((.24 * math.cos(TAU * k / 20), .24 * math.sin(TAU * k / 20), 0)) for k in range(20)], .024, GOLD, 8, closed=True)
for k in range(3):
    tube(bm, [(0, 0, -.03), (.23 * math.cos(TAU * k / 3), .23 * math.sin(TAU * k / 3), 0)], .017, TERRA, 6)
lathe(bm, Matrix(), [(.05, -.06), (.05, .02), (.02, .04)], 12, GOLD)
wheel = finish(bm, "Hand_Shutdown", top, (SX, .62, 1.18))
alarms, vents = [], []
for i, (x, y, z) in enumerate(((-1.35, .10, 2.35), (1.35, .10, 2.35), (-2.25, 6.05, 3.05), (2.25, 6.05, 3.05), (-2.25, 10.15, 3.05), (2.25, 10.15, 3.05))):
    bm = bmesh.new()
    lathe(bm, Matrix(), [(.10, 0), (.10, .05), (.07, .12), (.01, .14)], 14, RED)
    d = Vector((0, 1, 0)) if y < 1 else Vector((-x, 0, AX - z))
    alarms.append(finish(bm, f"Alarm_{i + 1}", top, (x, y, z), facing((0, 0, 0), d, (0, 0, 1) if y < 1 else (0, 1, 0)).to_euler()))
for i, (s, y) in enumerate(((-1, 5.0), (1, 5.0), (-1, 7.1), (1, 7.1), (-1, 9.1), (1, 9.1))):          # relief flaps at the crown
    bm = bmesh.new()
    box(bm, Matrix.Translation((s * .17, 0, 0)), (.32, .9, .03), TERRA if i == 2 else STEEL)
    box(bm, Matrix.Translation((s * .30, 0, -.03)), (.05, .5, .03), GOLD)
    vents.append((finish(bm, f"Relief_Flap_{i + 1}", top, (s * .05, y, AX + R - .10)), s))

strips = []                                      # red lines along both walls, dark until the warning
for s in (-1, 1):
    bm = bmesh.new()
    tube(bm, [(0, -5.6, 0), (0, 5.6, 0)], .030, RED, 8)
    a = math.radians(33)
    strips.append(finish(bm, f"Alarm_Strip_{len(strips) + 1}", top, (s * (R - .17) * math.cos(a), 6.2, AX + (R - .17) * math.sin(a))))
bm = bmesh.new()                                 # the door, sliding to port
loft(bm, [arch(.64 - d, 2.06 - d, .26, t, -1.0) for d, t in ((.03, -.035), (0, -.01), (0, .02), (.03, .045))], lambda i, k: GOLD if i == 1 else TERRA)
for z in (-.55, -.12):
    box(bm, Matrix.Translation((0, .055, z)), (.86, .03, .08), LINEN)
lathe(bm, facing((0, .045, .50), (0, 1, 0), (0, 0, 1)), [(.18, 0), (.18, .03), (.13, .035), (.13, .005), (.01, .004)], 24, lambda i, k: STEEL if i < 2 else DARK if i == 2 else WARM)
door = finish(bm, "Engine_Door", top, (0, -.10, 1.0))
hull_box("Collision_Engine_Door", (-.64, -.05, -1.0), (.64, .05, 1.06), door)

# ---------------------------------------------------------------- collision and places to stand
hull_box("Collision_Landing", (-W0, .02, -.12), (W0, LAND, 0), top)
hull_box("Collision_LowDeck", (-WL, 1.95, LOW - .1), (WL, LEN, LOW), top)
hull_box("Collision_Gallery_Stbd", (-WU, 3.45, UP - .12), (-1.52, LEN, UP), top)
hull_box("Collision_Gallery_Port", (1.52, 3.0, UP - .12), (WU, LEN, UP), top)
hull_box("Collision_Gallery_Aft", (-1.52, 11.25, UP - .12), (1.52, LEN, UP), top)
hull("Collision_Stair_Up", [(x, y, z) for x in (-2.5, -1.6) for y, z in ((LAND, -.12), (LAND, .02), (3.45, UP), (3.45, UP - .14))], top)
hull("Collision_Stair_Down", [(x, y, z) for x in (-.5, .5) for y, z in ((LAND, 0), (LAND, -.14), (3.12, LOW), (3.12, LOW - .1))], top)
hull("Collision_Drive", [Vector((1.17 * math.cos(TAU * k / 12), y, AX + 1.17 * math.sin(TAU * k / 12))) for y in (Y0 - .65, Y1 + .65) for k in range(12)], top)
hull_box("Collision_Drive_Saddles", (-1.05, Y0 + .3, LOW), (1.05, Y1 - .3, AX - .8), top)
hull_box("Collision_Console", (.95, 1.30, 0), (2.55, 1.76, .92), top)
hull_box("Collision_Shutdown", (SX - .2, .42, 0), (SX + .2, .82, 1.15), top)
hull_box("Collision_Bench", (-WL, 10.95, LOW), (-1.15, 12.2, LOW + .9), top)
hull_box("Collision_Spares", (.45, 11.42, LOW), (1.45, 12.2, LOW + 1.12), top)
hull_box("Collision_Aft", (-R, LEN - .06, LOW), (R, LEN + .1, AX + R), top)
for s, n in ((-1, "Stbd"), (1, "Port")):
    hull_box(f"Collision_Front{n}", (min(s * .62, s * R), -.1, -.1), (max(s * .62, s * R), .03, AX + R), top)
    for i in range(6):                           # the round wall in flat lengths
        a, b = math.radians(-48 + 20 * i), math.radians(-28 + 20 * i)
        hull(f"Collision_Wall_{n}_{i + 1}", [(s * r * math.cos(t), y, AX + r * math.sin(t)) for r in (R - .04, R + .15) for t in (a, b) for y in (0, LEN)], top)
    for i in range(3):
        y = Y0 + 1.35 + i * 2.5
        hull_box(f"Collision_Tank_{n}_{i + 1}", (min(s * 1.75, s * 2.4), y - .27, LOW), (max(s * 1.75, s * 2.4), y + .27, LOW + 1.25), top)
    hull_box(f"Collision_Rail_{n}", (min(s * 1.52, s * 1.60), 3.5, UP), (max(s * 1.52, s * 1.60), 11.28, UP + 1.02), top)
hull_box("Collision_Rail_Aft", (-1.6, 11.25, UP), (1.6, 11.32, UP + 1.02), top)
hull_box("Collision_Rail_Land_Port", (.58, LAND - .08, 0), (W0, LAND, 1.02), top)
hull_box("Collision_Rail_Land_Stbd", (-1.52, LAND - .08, 0), (-.58, LAND, 1.02), top)
pointer("Entry_01", top, (0, 0, 0), (0, -1, 0))
for i, (p, d) in enumerate((((1.75, .95, 0), (0, 1, 0)), ((SX, 1.05, 0), (0, -1, 0)), ((-1.50, 10.62, LOW), (0, 1, 0)), ((-2.1, 7.45, UP), (1, 0, 0)), ((0, 11.62, UP), (0, -1, 0)))):
    pointer(f"Interact_{i + 1:02d}", top, p, d)  # console, hand shutdown, bench, gallery, aft bridge
pointer("Seat_01", top, (2.52, .55, 0), (0, 1, 0))

# ---------------------------------------------------------------- clips
unwrap(tree(top))
at0 = door.location.copy()
keys(door, "Door_Open", "location", range(1, 32, 3), lambda f: at0 + Vector((1.26 * smooth(1, 31, f), 0, 0)))
one = Vector((1, 1, 1))
for i, ob in enumerate(collars):
    w = 1 if i % 2 else -1
    keys(ob, "Core_Idle", "rotation_euler", (1, 241), lambda f: Vector((0, w * TAU / 8 * (f - 1) / 240 * 2, 0)))
    keys(ob, "Core_Charge", "rotation_euler", range(1, 122, 4), lambda f: Vector((0, w * TAU * 1.5 * ((f - 1) / 120) ** 2.2, 0)))
    keys(ob, "Core_Shutdown", "rotation_euler", range(1, 122, 4), lambda f: Vector((0, w * TAU / 8 * (1 - (1 - min(1, (f - 1) / 100)) ** 2.2), 0)))
    keys(ob, "Core_Breach_Warning", "rotation_euler", range(1, 122, 3), lambda f: Vector((0, w * .10 * math.sin(TAU * 4 * (f - 1) / 120 + i * 1.3) - w * .10 * math.sin(i * 1.3), 0)))
for i, ob in enumerate(cells):
    grow = lambda k: Vector((k, 1, k))
    keys(ob, "Core_Idle", "scale", range(1, 242, 8), lambda f: grow(1 + .045 * math.sin(TAU * (2 * (f - 1) / 240 - i / 6))))
    keys(ob, "Core_Charge", "scale", range(1, 122, 4), lambda f: grow(1 + .13 * smooth(1, 100, f) + .05 * math.sin(TAU * (((f - 1) / 60) ** 2 - i / 6)) * smooth(1, 60, f)))
    keys(ob, "Core_Shutdown", "scale", (1, 20 + i * 12, 46 + i * 12, 121), lambda f: grow(1 if f <= 20 + i * 12 else .70))
    keys(ob, "Core_Breach_Warning", "scale", range(1, 122, 3), lambda f: grow(1 + .09 * abs(math.sin(TAU * 3 * (f - 1) / 120 + i))))
for i, ob in enumerate(sleeves):
    p0 = ob.location.copy()
    keys(ob, "Core_Shutdown", "location", range(1, 122, 4), lambda f: p0 + Vector((0, .5 * smooth(12 + i * 12, 42 + i * 12, f), 0)))
    keys(ob, "Core_Breach_Warning", "location", range(1, 122, 3), lambda f: p0 + Vector((0, .15 + .06 * math.sin(TAU * 2 * (f - 1) / 120 + i), 0)))
t0 = wheel.rotation_euler.copy()
keys(wheel, "Core_Shutdown", "rotation_euler", range(1, 122, 6), lambda f: Vector((t0.x, t0.y, -TAU * 1.25 * smooth(1, 61, f))))
for i, ob in enumerate(alarms):
    ob.scale = one * .001
    keys(ob, "Core_Breach_Warning", "scale", range(1, 122, 3), lambda f: one * (.45 + .75 * max(0, math.sin(TAU * 2 * (f - 1) / 120 + (i % 2) * math.pi))))
for i, ob in enumerate(strips):
    ob.scale = one * .001
    keys(ob, "Core_Breach_Warning", "scale", range(1, 122, 3), lambda f: one * (1 if ((f - 1) // 15 + i) % 2 == 0 else .001))
for ob, s in vents:
    keys(ob, "Core_Breach_Warning", "rotation_euler", range(1, 122, 6), lambda f: Vector((0, s * math.radians(38 + 6 * math.sin(TAU * (f - 1) / 120)), 0)))
export("lamp_unbroken_engine_room.glb", top)
print("BUILD OK engine triangles:", triangles(tree(top)), "materials:", len({m.name for o in tree(top) if o.type == "MESH" for m in o.data.materials}))

# ---------------------------------------------------------------- presentation
studio(back=(.012, .012, .016), stars=False, bloom=.20)
for y in (1.0, 3.6, 6.2, 8.8, 11.4):
    lamp("Cabin", (0, y, AX + 2.55), 150, (1, .86, .70), .8)
for y in (5.2, 7.6, 10.0):
    for s in (-1, 1):
        lamp("Low", (s * 1.85, y, UP - .30), 42, (1, .74, .48), .4)
        lamp("Core", (s * 1.35, y, AX + .3), 22, (1, .60, .28), .5)
lamp("Landing", (.6, .6, 2.6), 80, (.92, .90, 1), .6)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "lamp_unbroken_engine_room.blend"))
import_person("amarit_crew.glb", "Console", 30, (1.75, .80, .0), 180, tone="pearl")
import_person("amarit_crew.glb", "Idle", 40, (-2.05, 5.6, UP), 70, tone="night")
import_person("amarit_crew.glb", "Walk", 8, (2.05, 6.9, UP), 0, tone="bronze")
show("Core_Idle")
shoot("check_aft", (-2.2, 10.75, 2.78), (.35, 4.2, .25), 41, 17)
shoot("62_engine_room", (-.55, .25, 2.45), (.10, 7.0, .80), 41, 18)
show("Core_Charge")
shoot("63_engine_core", (2.35, 4.0, 2.72), (-.35, 8.4, .80), 104, 22)
show("Core_Breach_Warning")
shoot("check_breach_warning", (-2.2, 10.75, 2.78), (.35, 4.2, .25), 22, 17)
show("Core_Shutdown", "Door_Open")
shoot("check_shutdown", (-1.95, 11.6, 2.75), (.5, 4.5, .35), 121, 18)
shoot("check_low", (-1.75, 3.5, .35), (.6, 10.8, -.5), 1, 18)
