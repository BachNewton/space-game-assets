"""Builds three hand tools of the Kindled, each kept working for generations.

Run:  python ../tools/run_blender.py build_equipment.py [--views 19,20 --draft]

furrow_staff.glb      a field staff: folding hoe blade, a guard band over the hand, a break mended in gold. Clip Blade_Extend
crank_thrower.glb     a two-handed coil thrower charged by hand crank; it throws a ring of light. Clip Crank_Turn
threefold_tester.glb  soil, air and water in three glass tubes in a curved band frame. Clip Sensor_Open
Also writes equipment.blend and renders/19 and 20. Metres. Origin on the main grip, forward -Y, up +Z.
Put Grip_Main on the character's Hand_R and Grip_Off on Hand_L.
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



LINEN = material("Enamel linen", (.50, .43, .32), .15, .5)
TERRA = material("Enamel terracotta", (.36, .085, .035), .15, .5)
INDIGO = material("Wrap indigo", (.028, .034, .105), 0, .8)
DARK = material("Dark metal", (.050, .046, .046), .9, .38)
STEEL = material("Worn steel", (.42, .40, .38), .95, .30)
GOLD = material("Gold seam", (.62, .38, .12), .8, .32)
GLASS = material("Sample glass", (.80, .88, .92), 0, .06, alpha=.22)
LAMP = material("Candle light", (1.0, .30, .04), 0, .5, 3.0, (1.0, .30, .035))
FWD = AFT.inverted()                             # local Z becomes -Y


def rod(bm, prof, sides, mat, at=(0, 0, 0)):
    """Turned part along -Y; prof is (radius, distance forward)."""
    lathe(bm, Matrix.Translation(at) @ FWD, prof, sides, mat)


def strap(bm, pts, half, thick, mat, side=(1, 0, 0)):
    """Flat curved band through points; `side` is its width direction."""
    pts, s = [Vector(p) for p in pts], Vector(side).normalized()
    loops = []
    for i, p in enumerate(pts):
        t = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        n = s.cross(t).normalized()
        loops.append([p + s * a * half + n * b * thick for a, b in ((-1, -.6), (-.85, -1), (.85, -1), (1, -.6), (1, .6), (.85, 1), (-.85, 1), (-1, .6))])
    loft(bm, loops, mat)


def wrap(bm, r, y0, y1, n, mat):
    """Cord wound round a grip."""
    prof = []
    for i in range(n * 2 + 1):
        prof.append((r - (.0022 if i % 2 else 0), y0 + (y1 - y0) * i / (n * 2)))
    rod(bm, [(r - .004, y0 - .001), *prof, (r - .004, y1 + .001)], 14, mat)


arc = lambda c, r, a0, a1, n, x=0: [Vector((x, c[0] - r * math.cos(math.radians(a0 + (a1 - a0) * i / n)), c[1] + r * math.sin(math.radians(a0 + (a1 - a0) * i / n)))) for i in range(n + 1)]
UP_STAFF = (0, 0, 1)

# ================================================================ furrow staff: 1.3 m, grip a third of the way along
staff = empty("FurrowStaff")
bm = bmesh.new()
rod(bm, [(.010, -.462), (.021, -.455), (.024, -.430), (.024, -.372), (.021, -.366), (.021, -.360), (.0155, -.352), (.0155, -.075)], 16, lambda i, k: GOLD if i in (4, 5) else LINEN if i in (1, 2) and k % 4 else DARK if i < 5 else STEEL)
rod(bm, [(.0240, -.418), (.0252, -.414), (.0252, -.404), (.0240, -.400)], 16, LAMP)                     # charge ring on the pommel cell
wrap(bm, .0175, -.075, .085, 14, INDIGO)
rod(bm, [(.0155, .085), (.0155, .330)], 14, STEEL)
rod(bm, [(.0158, .325), (.0190, .330), (.0205, .345), (.0195, .362), (.0212, .380), (.0190, .398), (.0158, .404)], 14, GOLD)       # the mend: a collar run over the old break
for a in (.4, 2.5, 4.4):
    tube(bm, [Vector((.0168 * math.cos(a), -.395 - i * .016, .0168 * math.sin(a + i * .22))) for i in range(6)], .0022, GOLD, 5)
rod(bm, [(.0155, .400), (.0155, .640), (.021, .650), (.023, .668), (.023, .700), (.020, .708)], 14, lambda i, k: LINEN if i == 0 else DARK)
hand_guard = [(0, .098, .016), (0, .094, .052), (0, .060, .078), (0, .010, .086), (0, -.045, .080), (0, -.086, .056), (0, -.094, .016)]
fine = []
for i in range(len(hand_guard) - 1):             # smooth the guard band
    g = [Vector(hand_guard[max(min(i + q, len(hand_guard) - 1), 0)]) for q in (-1, 0, 1, 2)]
    for j in range(4):
        u = j / 4
        fine.append(.5 * (2 * g[1] + (g[2] - g[0]) * u + (2 * g[0] - 5 * g[1] + 4 * g[2] - g[3]) * u * u + (3 * g[1] - g[0] - 3 * g[2] + g[3]) * u ** 3))
fine = [Vector((p.x, -p.y, p.z)) for p in fine + [Vector(hand_guard[-1])]]
strap(bm, fine, .016, .0022, TERRA)
strap(bm, [p + Vector((0, 0, .0026)) if 3 < i < 21 else p for i, p in enumerate(fine)][4:21], .0045, .0014, GOLD)
for y in (-.098, .094):
    rod(bm, [(.0165, -y - .012), (.0205, -y - .010), (.0205, -y + .010), (.0165, -y + .012)], 14, DARK)
for s in (-1, 1):                                # fork that carries the blade's hinge
    block(bm, (s * .012, -.752, -.012), (s * .019, -.690, .012), DARK)
finish(bm, "Staff_Shaft", staff)
bm = bmesh.new()                                 # blade: a worn hoe head, folded back along the shaft at rest, pivot at its hinge
tube(bm, [(-.023, 0, 0), (.023, 0, 0)], .0085, GOLD, 12)
strap(bm, [(0, -.004, 0), (0, -.040, .003), (0, -.080, .004)], .010, .0045, DARK)
face = [(-.075, .022), (-.085, .046), (-.110, .064), (-.160, .070), (-.205, .062), (-.222, .040)]
out = [(y, w) for y, w in face] + [(-.228, 0)] + [(y, -w) for y, w in reversed(face)]
curl = lambda y, w: .006 + .55 * (w * w) + .9 * max(0, -.13 - y) ** 2
loft(bm, [[Vector((w * k, y if k > .9 else y * .97 - .004, curl(y, w) + t)) for y, w in out] for k, t in ((.90, .0), (1.0, .0022), (1.0, .0036), (.90, .0062))], lambda i, k: STEEL if i == 1 else TERRA)
strap(bm, [(-.050, -.112, curl(-.112, .05) + .0065), (0, -.124, curl(-.124, 0) + .0068), (.046, -.108, curl(-.108, .046) + .0065)], .0035, .0012, GOLD, (0, 1, 0))
for x in (-.012, .012):
    lathe(bm, Matrix.Translation((x, -.088, .008)), [(.0050, 0), (.0050, .0045), (.0030, .0060)], 8, GOLD)
blade = finish(bm, "Staff_Blade", staff, (0, -.735, 0))
pointer("Grip_Main", staff, (0, 0, 0), (0, 0, -1), (0, -1, 0))      # the shaft lies across the palm, blade on the thumb side
pointer("Grip_Off", staff, (0, .300, 0), (0, 0, -1), (0, -1, 0))
pointer("Holster", staff, (0, -.250, -.018), (0, -1, 0))
pointer("Tip", staff, (0, -.960, .010), (0, -1, 0))
hull_box("Collision_FurrowStaff", (-.03, -.76, -.03), (.03, .46, .09), staff)
hull_box("Collision_FurrowStaff_Blade", (-.07, -.23, -.01), (.07, .01, .03), blade)

# ================================================================ crank thrower: 0.74 m, two-handed
thrower = empty("CrankThrower")
AX = .075                                        # height of the coil axis over the grip
bm = bmesh.new()
rod(bm, [(.020, -.150), (.034, -.140), (.040, -.110), (.040, .030), (.034, .040), (.022, .046), (.022, .400), (.027, .404), (.034, .440), (.046, .470), (.046, .482), (.036, .482), (.024, .440), (.004, .436)], 20,
    lambda i, k: DARK if i in (0, 4, 5, 6) else GOLD if i in (9, 10) else (TERRA if k % 10 < 5 else LINEN) if i in (1, 2, 3) else LAMP if i == 12 else STEEL, (0, 0, AX))
for i, y in enumerate((.085, .175, .265, .355)): # field coils: wire on spools between banded flanges
    r = .046 - i * .002
    rod(bm, [(.022, y - .030), (r, y - .028), (r, y - .022), (r - .008, y - .020), (r - .005, y - .012), (r - .008, y - .006), (r - .005, y), (r - .008, y + .006), (r - .005, y + .012), (r - .008, y + .020), (r, y + .022), (r, y + .028), (.022, y + .030)], 18,
        lambda q, k: GOLD if 2 < q < 9 else (TERRA if i == 2 else DARK), (0, 0, AX))
for a in (90, 215, 325):                         # three curved bands hold the coils from breech to muzzle
    c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
    knots = ((-.030, .0405), (.010, .0425), (.050, .0525), (.110, .0565), (.220, .0555), (.330, .0525), (.400, .0465), (.455, .0430))
    pts = []
    for q in range(33):
        y = -.030 + .485 * q / 32
        w = [math.exp(-((y - yk) / .030) ** 2) for yk, _ in knots]
        pts.append(Vector((c * 1, -y, s * 1)) * 1.0)
        rr = max(sum(a_ * b_ for a_, (_, b_) in zip(w, knots)) / sum(w), .0418 if y < .03 else .0)
        pts[-1] = Vector((c * rr, -y, AX + s * rr))
    strap(bm, pts, .011, .0022, INDIGO if a == 215 else LINEN, (-s, 0, c))
    if a == 90:
        strap(bm, [p + Vector((0, 0, .0022)) for p in pts[9:24]], .0035, .0014, GOLD)
# grip, safety band and frame
strap(bm, [(0, .000, .040), (0, -.003, .022), (0, -.004, .005), (0, -.003, -.012), (0, .000, -.028), (0, .005, -.044), (0, .011, -.057), (0, .016, -.066)], .0145, .0165, INDIGO)
strap(bm, [(0, .018, -.062), (0, .022, -.074)], .0165, .0190, DARK)
strap(bm, [(0, -.046 * math.sin(math.pi * q / 14) ** .8 - .018 + .022 * q / 14, .040 - .104 * q / 14) for q in range(15)], .0085, .0020, GOLD)          # hand guard
strap(bm, [(0, -.022, .026), (0, -.029, .012), (0, -.026, .000)], .005, .0025, STEEL)                    # release lever
block(bm, (-.016, -.045, .030), (.016, .030, .046), DARK)
strap(bm, [(0, .120, AX + .010), (0, .190, AX + .012), (0, .235, AX - .010), (0, .252, AX - .055), (0, .238, AX - .100)], .0155, .0055, LINEN)          # shoulder band
strap(bm, [(0, .130, AX - .026), (0, .185, AX - .040), (0, .226, AX - .076), (0, .240, AX - .098)], .0100, .0040, DARK)
strap(bm, [(0, .246, AX + .006), (0, .262, AX - .050), (0, .248, AX - .108)], .0200, .0060, INDIGO)
strap(bm, [(0, -.225, AX - .052), (0, -.228, AX - .085), (0, -.236, AX - .140)], .0140, .0150, INDIGO)     # fore grip
strap(bm, [(0, -.238, AX - .142), (0, -.240, AX - .152)], .0160, .0170, GOLD)
block(bm, (-.018, -.262, AX - .058), (.018, -.188, AX - .044), DARK)
rod(bm, [(.0150, -.075), (.0195, -.070), (.0195, .010), (.0150, .015)], 14, lambda i, k: LAMP if i == 1 and k % 7 == 0 else DARK, (0, 0, AX + .052))       # charge store with a level light
for y, h in ((-.002, .092), (-.062, .092)):       # open sights
    strap(bm, [(-.012, -y, AX + h - .018), (-.012, -y, AX + h), (.012, -y, AX + h), (.012, -y, AX + h - .018)], .003, .0018, STEEL, (0, 1, 0))
CR = Vector((.040, .055, AX))                    # crank gearbox on her left side
lathe(bm, facing(CR, (1, 0, 0), (0, 0, 1)), [(.040, -.010), (.043, 0), (.043, .012), (.036, .018), (.020, .019), (.012, .024)], 20, lambda i, k: GOLD if i == 2 else TERRA if i == 3 else DARK)
finish(bm, "Thrower_Body", thrower)
bm = bmesh.new()                                 # crank: arm and knob, turning about X
lathe(bm, facing((0, 0, 0), (1, 0, 0), (0, 0, 1)), [(.013, 0), (.013, .010), (.008, .013)], 14, GOLD)
strap(bm, [(.006, 0, 0), (.007, .030, 0), (.010, .062, 0)], .0065, .0030, STEEL, (0, 0, 1))
lathe(bm, facing((.010, .062, 0), (1, 0, 0), (0, 0, 1)), [(.006, 0), (.010, .004), (.0125, .018), (.0115, .034), (.006, .040)], 14, lambda i, k: INDIGO if 0 < i < 3 else GOLD)
crank = finish(bm, "Thrower_Crank", thrower, CR + Vector((.022, 0, 0)))
bm = bmesh.new()                                 # flywheel seen through the breech cap
lathe(bm, AFT, [(.012, 0), (.030, .002), (.032, .010), (.026, .016), (.012, .018)], 18, lambda i, k: GOLD if k % 3 == 0 else STEEL)
wheel = finish(bm, "Thrower_Flywheel", thrower, (0, .148, AX))
pointer("Grip_Main", thrower, (0, 0, -.006), (0, -1, 0))
pointer("Grip_Off", thrower, (0, -.230, AX - .100), (0, -1, 0))
pointer("Holster", thrower, (0, .02, AX + .05), (0, -1, 0))
pointer("Muzzle", thrower, (0, -.490, AX), (0, -1, 0))
hull_box("Collision_CrankThrower", (-.055, -.485, -.075), (.08, .26, .165), thrower)

# ================================================================ threefold tester: 0.3 m, one hand
tester = empty("ThreefoldTester")
bm = bmesh.new()
strap(bm, [(0, .004, .046), (0, .000, .010), (0, .004, -.034), (0, .012, -.062)], .0150, .0160, INDIGO)
strap(bm, [(0, .014, -.058), (0, .018, -.072)], .0170, .0190, GOLD)
ZC = .152                                        # the frame: two bands, open at the top, round three upright tubes
ring = [math.radians(q) for q in range(-236, 57, 8)]
frame = [Vector((.090 * math.cos(q), 0, ZC + .078 * math.sin(q))) for q in ring]
for y, m in ((-.040, LINEN), (.022, TERRA)):
    strap(bm, [p + Vector((0, y, 0)) for p in frame], .0095, .0026, m, (0, 1, 0))
    for i in (0, -1):
        tube(bm, [frame[i] + Vector((0, y - .0105, 0)), frame[i] + Vector((0, y + .0105, 0))], .0045, GOLD, 10)
strap(bm, [p + Vector((0, -.040, 0)) + (p - Vector((0, 0, ZC))).normalized() * .0030 for p in frame[22:31]], .0035, .0012, GOLD, (0, 1, 0))      # mended length
for i in (4, 12, 24, 32):
    tube(bm, [frame[i] + Vector((0, -.040, 0)), frame[i] + Vector((0, .022, 0))], .0048, INDIGO, 8)
loft(bm, [[Vector((x * k, y, z)) for x, y in ((-.024, -.046), (.024, -.046), (.030, -.036), (.030, .020), (.024, .030), (-.024, .030), (-.030, .020), (-.030, -.036))] for z, k in ((.040, .85), (.048, 1), (.066, 1), (.080, .8))], INDIGO)
for i, x in enumerate((-.046, 0, .046)):         # soil, air, water: glass between two caps, lit from below
    z0 = ZC + (-.014 if i == 1 else -.004)
    m, tone = Matrix.Translation((x, -.009, z0)), (TERRA, LINEN, INDIGO)[i]
    lathe(bm, m, [(.0120, -.049), (.0185, -.046), (.0200, -.041), (.0200, -.031), (.0170, -.028)], 18, lambda q, k: GOLD if q == 2 and i == 1 else tone)
    lathe(bm, m, [(.0170, .042), (.0200, .045), (.0200, .057), (.0150, .062), (.0075, .064), (.0075, .071), (.0050, .073)], 18, lambda q, k: GOLD if q > 3 else tone)
    lathe(bm, m, [(.0158, -.029), (.0158, .043)], 18, GLASS)
    lathe(bm, m, [(.0140, -.0282), (.0140, -.0262)], 14, LAMP)
    if i == 0:
        lathe(bm, m, [(.0135, -.026), (.0138, .004), (.0110, .014), (.0040, .019)], 12, TERRA)
    elif i == 2:
        lathe(bm, m, [(.0136, -.026), (.0136, .024)], 16, INDIGO)
    else:                                        # air: a small three-bladed fan
        lathe(bm, m, [(.0022, -.026), (.0022, .041)], 6, GOLD)
        for q in range(3):
            box(bm, m @ Matrix.Rotation(TAU * q / 3, 4, "Z") @ Matrix.Translation((.0070, 0, .006)) @ Matrix.Rotation(.6, 4, "X"), (.0115, .0095, .0014), GOLD)
    tube(bm, [Vector((x, -.009, z0 - .047)), Vector((x * .72, -.009, .086)), Vector((x * .35, -.008, .070))], .0042, INDIGO, 8)
SC = facing((0, .046, .070), (0, .72, .69), (0, -.69, .72))           # readout over the grip, tilted to the user
loft(bm, [[SC @ Vector((x * k, y * k, z)) for x, y in ((-.050, -.018), (-.044, -.024), (.044, -.024), (.050, -.018), (.050, .018), (.044, .024), (-.044, .024), (-.050, .018))] for k, z in ((.85, -.012), (1, -.006), (1, .003), (.94, .006))], INDIGO)
for i, h in enumerate((.026, .016, .032)):       # three level bars, no text
    box(bm, SC @ Matrix.Translation(((i - 1) * .029, -.017 + h / 2, .0068)), (.015, h, .0020), (TERRA, LAMP, LINEN)[i])
    box(bm, SC @ Matrix.Translation(((i - 1) * .029, -.0195, .0066)), (.021, .0018, .0022), GOLD)
finish(bm, "Tester_Body", tester)
bm = bmesh.new()                                 # probe head: slides forward out of the frame
rod(bm, [(.0045, -.090), (.0045, .030)], 10, STEEL)
rod(bm, [(.0050, .020), (.0140, .026), (.0160, .034), (.0160, .046), (.0100, .056), (.0030, .078)], 14, lambda i, k: GOLD if i == 1 else LINEN if i == 2 else LAMP if i == 3 else STEEL)
probe = finish(bm, "Tester_Probe", tester, (0, -.055, .060))
lids = []
for s in (-1, 1):                                # two sampling doors on the front, hinged at the outer edge
    bm = bmesh.new()
    loft(bm, [[Vector((-s * a, y, z)) for a, z in ((0, -.026), (.030, -.036), (.038, -.030), (.040, 0), (.038, .030), (.030, .036), (0, .026))] for y in (-.0025, .0025)], TERRA if s < 0 else INDIGO)
    tube(bm, [(0, 0, -.022), (0, 0, .022)], .0042, GOLD, 8)
    lids.append((finish(bm, f"Tester_Door_{'R' if s < 0 else 'L'}", tester, (s * .064, -.054, ZC - .010)), s))
pointer("Grip_Main", tester, (0, 0, -.008), (0, -1, 0))
pointer("Holster", tester, (0, .045, .11), (0, -1, 0))
pointer("Sensor", probe, (0, -.080, 0), (0, -1, 0))
hull_box("Collision_ThreefoldTester", (-.095, -.14, -.075), (.095, .07, .235), tester)

tools = (staff, thrower, tester)
for top, swap in ((staff, {DARK: STEEL}), (thrower, {STEEL: DARK}), (tester, {DARK: INDIGO, STEEL: GOLD})):
    for ob in tree(top):                         # at most six materials each
        if ob.type == "MESH":
            for i, m in enumerate(ob.data.materials):
                for a, b in swap.items():
                    if m == MATS[a]:
                        ob.data.materials[i] = MATS[b]
for t in tools:
    unwrap(tree(t))
blade.rotation_euler = (math.radians(180), 0, 0)
keys(blade, "Blade_Extend", "rotation_euler", range(1, 26, 3), lambda f: Vector((math.radians(180) * (1 - smooth(1, 25, f)), 0, 0)))
keys(crank, "Crank_Turn", "rotation_euler", range(1, 32, 3), lambda f: Vector((-TAU * (f - 1) / 30, 0, 0)))
keys(wheel, "Crank_Turn", "rotation_euler", range(1, 32, 2), lambda f: Vector((0, TAU * 3 * (f - 1) / 30, 0)))
rest = probe.location.copy()
keys(probe, "Sensor_Open", "location", range(1, 32, 3), lambda f: rest + Vector((0, -.075 * smooth(10, 31, f), 0)))
for ob, s in lids:
    keys(ob, "Sensor_Open", "rotation_euler", range(1, 32, 3), lambda f: Vector((0, 0, -s * math.radians(105) * smooth(1, 16, f))))


def export_tool(name, top):
    """Attachment points carry their plain names in every file, although Blender numbers repeats."""
    renamed = []
    for ob in tree(top):
        plain = ob.name.split(".")[0]
        if ob.type == "EMPTY" and ob.name != plain:
            other = bpy.data.objects[plain]
            other.name = "swap"
            ob.name = plain
            renamed.append((ob, other, plain))
    export(name, top)
    for ob, other, plain in renamed:
        ob.name = plain + ".tool"
        other.name = plain


export_tool("furrow_staff.glb", staff)
export_tool("crank_thrower.glb", thrower)
export_tool("threefold_tester.glb", tester)
print("BUILD OK triangles:", {t.name: triangles(tree(t)) for t in tools}, "materials:", {t.name: len({m.name for o in tree(t) if o.type == "MESH" for m in o.data.materials}) for t in tools})

# ---------------------------------------------------------------- the crew member, to test the grips on real hands
source = open(os.path.join(HERE, "build_character.py"), encoding="utf8").read()
source = source[:source.index("# ---------------------------------------------------------------- export")].replace("bpy.ops.wm.read_factory_settings(use_empty=True)", "")
crew = {"__file__": os.path.join(HERE, "build_character.py"), "__name__": "crew"}
exec(compile(source, "build_character.py", "exec"), crew)
person = [crew["arm"], crew["body"], crew["head"]]
for t in crew["head"].data.shape_keys.animation_data.nla_tracks:
    t.mute = True


def hold(tag, at, along, thumb, elbow, curl, p):
    """Arm pose that brings the palm's attachment point to a grip."""
    along, thumb = Vector(along).normalized(), Vector(thumb).normalized()
    palm = thumb.cross(along) if tag == "R" else along.cross(thumb)
    wrist = Vector(at) - along * .078 - palm * .030
    p.update(crew["reach"](tag, wrist, elbow, along, palm, p["chest"], crew["BONES"]["chest"][0], curl))


def take(tool, at, forward=(0, -1, 0), up=(0, 0, 1)):
    y = -Vector(forward).normalized()
    z = (Vector(up) - y * Vector(up).dot(y)).normalized()
    tool.matrix_world = Matrix.Translation(at) @ Matrix((y.cross(z), y, z)).transposed().to_4x4()
    bpy.context.view_layer.update()


def grip(tool, name):
    e = next(o for o in tool.children if o.name.split(".")[0] == name)
    m = e.matrix_world.to_3x3()
    return e.matrix_world.translation, m @ Vector((0, -1, 0)), m @ Vector((0, 0, 1))


scene.world = None
studio(stars=False, back=(.17, .17, .175), bloom=.12)
bpy.ops.mesh.primitive_plane_add(size=60)
bpy.context.object.name = "Floor"
floor = material("Studio", (.30, .30, .305), 0, .8, 1.0, (.105, .105, .108))
bpy.context.object.data.materials.append(MATS[floor])
area("Key", (-1.8, -2.6, 2.7), (0, 0, 1), 125, 1.4, (1, .92, .80))
area("Cool", (2.6, -1.6, 1.5), (0, 0, 1), 42, 2, (.70, .80, 1))
area("Rim", (1.3, 2.5, 2.5), (0, 0, 1), 140, 1.2, (.62, .74, 1))
near = []
for args in (("Table key", (-1.0, -1.2, 1.6), (0, 0, 0), 19, .8, (1, .93, .84)), ("Table fill", (1.4, -.6, 1.0), (0, 0, 0), 7, 1.0, (.72, .82, 1)), ("Table rim", (.4, 1.4, 1.1), (0, 0, 0), 18, .6, (.7, .8, 1))):
    near.append(area(*args))
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "equipment.blend"))


def only(*tops, crew_too=False):
    keep = {o for t in tops for o in tree(t)}
    for ob in scene.objects:
        if ob.type == "MESH" and ob.name != "Floor":
            ob.hide_render = ob.name.startswith("Collision_") or not (ob in keep or crew_too and ob in person)
        elif ob.type == "LIGHT":
            ob.hide_render = ob.name.startswith("Table") == crew_too


show("Blade_Extend", "Sensor_Open")
flat = (0, 0, 1)
take(staff, (.22, .50, .034), (-1, -.05, 0), (0, -.35, 1))
take(thrower, (.02, -.06, .078), (-1, -.12, 0))
take(tester, (.50, .02, .078), (-.45, -.89, 0))
only(*tools)
shoot("19_equipment", (-.02, -1.42, 1.42), (-.02, .17, .050), 31, 48, res=(1600, 900))
for i, (t, loc, tar) in enumerate(((staff, (-.65, -.45, .60), (-.40, .27, .03)), (thrower, (-.10, -1.05, .42), (-.09, -.08, .11)), (tester, (.33, -.63, .40), (.50, .02, .13)))):
    shoot(f"check_tool{i + 1}", loc, tar, 31, 50)

# held: one thrower, then the other two as checks
only(thrower, crew_too=True)
p = crew["stand"](1)
take(thrower, (-.135, -.235, 1.105), (.10, -1, .02))
at, along, up = grip(thrower, "Grip_Main")
hold("R", at, along, up, (-1, .5, -.8), 74, p)
at, along, up = grip(thrower, "Grip_Off")
hold("L", at, along, up, (.7, 0, -1), 74, p)
p["head"] = crew["rot"]((1, 0, 0), 5)
crew["pose"](1, p)
shoot("20_equipment_held", (-2.1, -3.8, 1.40), (0, -.12, .83), 1, 80, res=(900, 1200))
shoot("check_hands", (-.95, -1.05, 1.35), (-.08, -.32, 1.10), 1, 55, res=(900, 1200))
only(staff, crew_too=True)
show("Blade_Extend")
p = crew["stand"](1)
take(staff, (-.27, -.27, .98), (-.10, -.25, 1), (0, -1, -.2))
at, along, up = grip(staff, "Grip_Main")
hold("R", at, along, up, (-.6, .8, -.6), 74, p)
crew["pose"](1, p)
shoot("20b_staff_held", (-2.1, -3.8, 1.45), (0, -.12, 1.04), 31, 64, res=(900, 1200))
only(tester, crew_too=True)
p = crew["stand"](1)
take(tester, (-.13, -.36, 1.05), (.05, -1, 0))
at, along, up = grip(tester, "Grip_Main")
hold("R", at, along, up, (-.7, .4, -1), 74, p)
crew["pose"](1, p)
shoot("20c_tester_held", (-2.1, -3.8, 1.40), (0, -.12, .83), 31, 80, res=(900, 1200))
