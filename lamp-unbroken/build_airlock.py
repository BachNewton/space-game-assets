"""Builds the inside of a Lamp Unbroken crew airlock: a suit room two people can work in, and the corridor behind it.

Run:  python ../tools/run_blender.py build_airlock.py [--views 28 --draft]

Writes lamp_unbroken_airlock.blend, lamp_unbroken_airlock.glb and renders/28_airlock_inside.png.
Metres. The origin is the ship's Airlock_01 (or Airlock_02) empty: on the outer sill, -Y out of the ship. Place the file
on that empty and hide the ship's AirlockStub_01 (or _02), the plain wall that closes the opening when no interior is loaded.
Clips: Airlock_01_Inner_Open, Airlock_02_Inner_Open (the same movement for either place), Airlock_Cycle (the pressure needle
climbs while the status lamp changes from the crossed red bars, unsafe, to the upright green bars, safe).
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



LINEN = material("Painted panel linen", (.46, .40, .30), .1, .6)
TERRA = material("Painted panel terracotta", (.34, .085, .035), .1, .58)
INDIGO = material("Cushion indigo", (.030, .040, .130), 0, .85)
DARK = material("Dark metal", (.045, .043, .046), .8, .42)
STEEL = material("Worn alloy", (.36, .34, .32), .9, .36)
GOLD = material("Gold seam", (.62, .38, .12), .8, .34)
WARM = material("Cabin light", (1.0, .72, .42), 0, .5, 3.0, (1.0, .64, .32))
RED = material("Unsafe red", (1.0, .05, .03), 0, .5, 3.0)
GREEN = material("Safe green", (.04, 1.0, .20), 0, .5, 2.4)
GLASS = material("Visor glass", (.75, .82, .90), 0, .05, alpha=.10)
top = empty("Airlock")
Y0, Y1, Y2 = 1.72, 4.42, 6.05                    # outer throat, suit room, corridor
W, H = 1.52, 2.46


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


# ---------------------------------------------------------------- shell
bm = bmesh.new()
loft(bm, [arch(.645, 2.30, .10, y) for y in (.06, Y0)], lambda i, k: DARK if 13 <= k <= 26 else STEEL, caps=False)       # throat inside the ship's coaming
for y in (.5, 1.1):
    loft(bm, [arch(.645 - d, 2.30 - d, .10, y + t, d * .2) for d, t in ((0, -.07), (.03, -.05), (.03, .05), (0, .07))], WARM if y < 1 else GOLD, caps=False)

for a, b in ((Y0, Y0 + .86), (Y0 + .92, Y1 - .92), (Y1 - .86, Y1)):         # three courses of wall, padded between frames
    loft(bm, [arch(W - d, H - d, .62, y) for y, d in ((a, .0), (a + .03, .035), (b - .03, .035), (b, .0))], lambda i, k: DARK if i != 1 or 13 < k < 27 else TERRA if (a > Y0 + 1.5 and k in (6, 7)) else LINEN if k not in (3, 9) else STEEL, caps=False)
for y in (Y0 + .06, Y0 + .89, Y1 - .89, Y1 - .06):
    loft(bm, [arch(W - d, H - d, .60, y + t) for d, t in ((-.01, -.06), (.07, -.045), (.07, .045), (-.01, .06))], lambda i, k: GOLD if i == 1 and k in (6, 13) else DARK, caps=False)
wall_with_hole(bm, arch(W, H, .62, Y0), arch(.645, 2.30, .10, Y0), LINEN)
wall_with_hole(bm, arch(W, H, .62, Y1), arch(.56, 2.10, .24, Y1, .02), LINEN)
loft(bm, [arch(.56 + d, 2.10 + d, .24 + d, Y1 + t, .02 - d * .0) for d, t in ((0, .16), (0, -.05), (.05, -.09), (.13, -.09), (.15, 0))], lambda i, k: GOLD if i == 2 else DARK if i == 1 else STEEL, caps=False)
loft(bm, [arch(.70 + d, 2.36 + d, .16 + d, Y0 + t) for d, t in ((0, -.02), (0, .06), (.10, .06), (.12, 0))], lambda i, k: GOLD if i == 1 else DARK, caps=False)
for a, b in ((Y1 + .14, Y1 + .86), (Y1 + .90, Y2)):                         # corridor
    loft(bm, [arch(.92 - d, 2.34 - d, .50, y) for y, d in ((a, 0), (a + .03, .03), (b - .03, .03), (b, 0))], lambda i, k: DARK if i != 1 or 13 < k < 27 else TERRA if k in (3, 9) else LINEN, caps=False)
wall_with_hole(bm, arch(.92, 2.34, .50, Y1 + .14), arch(.56, 2.10, .24, Y1 + .14, .02), STEEL)
loft(bm, [arch(.86 - d, 2.28 - d, .46, Y2 - t) for d, t in ((0, 0), (.04, .04), (.10, .04), (.13, .02))], lambda i, k: STEEL if i != 1 else GOLD)              # the ship's own corridor door, closed
box(bm, Matrix.Translation((0, Y2 - .05, 1.62)), (.34, .05, .34), WARM)
box(bm, Matrix.Translation((0, Y2 - .08, 1.05)), (.60, .05, .07), GOLD)
finish(bm, "Airlock_Shell", top)

# ---------------------------------------------------------------- floor: grating with raised treads, drains and boot plates
bm = bmesh.new()
block(bm, (-.62, .06, -.03), (.62, Y0, .004), DARK)
block(bm, (-W + .04, Y0, -.03), (W - .04, Y1, .004), DARK)
block(bm, (-.88, Y1, -.03), (.88, Y2, .004), DARK)
y = .20
while y < Y2 - .1:                               # bars across, close enough for a boot, open enough to shed grit
    w = .56 if y < Y0 + .05 else W - .10 if y < Y1 - .05 else .52 if y < Y1 + .16 else .84
    block(bm, (-w, y - .012, 0), (w, y + .012, .020), STEEL)
    y += .070
for x in (-.42, 0, .42):
    block(bm, (x - .012, .10, 0), (x + .012, Y2 - .06, .014), DARK)
for s in (-1, 1):
    block(bm, (s * .60 - .02, Y0 + .10, 0), (s * .60 + .02, Y1 - .14, .024), GOLD)       # the clear way through
finish(bm, "Airlock_Floor", top)

# ---------------------------------------------------------------- port side: bench over lockers. starboard: the suit rack
bm = bmesh.new()
for a, b, t in ((Y0 + .20, Y0 + 1.28, INDIGO), (Y0 + 1.32, Y1 - .20, TERRA)):
    loft(bm, [[Vector((x, y, z)) for x, z in ((.96 + d, .38), (.94 + d, .41), (.96 + d, .45), (1.40, .45), (1.42, .41), (1.40, .38))] for y, d in ((a, .02), (a + .03, 0), (b - .03, 0), (b, .02))], t)
    loft(bm, [[Vector((x, y, z)) for x, z in ((1.03, .06), (1.03, .37), (1.45, .37), (1.45, .06))] for y in (a + .02, b - .02)], LINEN if t == INDIGO else STEEL)
    box(bm, Matrix.Translation((1.02, (a + b) / 2, .22)), (.02, b - a - .16, .22), DARK)
    box(bm, Matrix.Translation((1.00, (a + b) / 2, .28)), (.03, .20, .03), GOLD)
    loft(bm, [[Vector((x, y, z)) for x, z in ((1.36, .60), (1.33, .66), (1.33, .90), (1.36, .96), (1.44, .96), (1.44, .60))] for y in (a + .04, b - .04)], t)      # back rest
for q in range(3):                               # gloves, lamps and repair kit on a shelf
    c = Vector((1.26, Y0 + .42 + q * .24, 1.42))
    lathe(bm, Matrix.Translation(c), [(.07, 0), (.085, .02), (.085, .16), (.06, .19), (.02, .20)], 14, lambda i, k: (TERRA, INDIGO, LINEN)[q] if i == 1 else STEEL)
block(bm, (1.12, Y0 + .22, 1.38), (1.46, Y0 + 1.10, 1.42), DARK)
tube(bm, [(1.13, Y0 + .24, 1.40), (1.13, Y0 + .24, 1.50), (1.13, Y0 + 1.08, 1.50), (1.13, Y0 + 1.08, 1.40)], .010, GOLD, 6)
for q in range(4):                               # coiled safety lines on hooks
    c = Vector((1.38, Y1 - .35 - q * .19, 1.72))
    for z in range(3):
        tube(bm, [c + Vector((-.02 * z, .075 * math.cos(TAU * k / 14), -.10 + .13 * math.sin(TAU * k / 14))) for k in range(14)], .011, (GOLD, TERRA, INDIGO, LINEN)[q], 5, closed=True)
    tube(bm, [c + Vector((.06, 0, .03)), c + Vector((-.08, 0, .03)), c + Vector((-.09, 0, .07))], .010, STEEL, 6)
RACK = (Y0 + .72, Y0 + 1.86)
for y in RACK:                                   # curved cradle bands that hold a suit upright by its pack
    for z in (.92, 1.30):
        for s in (-1, 1):
            tube(bm, [(-1.48, y + s * .20, z), (-1.40, y + s * .235, z), (-1.31, y + s * .235, z), (-1.27, y + s * .20, z)], .020, GOLD, 8)
    loft(bm, [[Vector((x, yy, z)) for x, z in ((-1.48, .03), (-1.48, .07), (-.92, .07), (-.88, .03))] for yy in (y - .30, y + .30)], STEEL)             # boot plate
    box(bm, Matrix.Translation((-1.46, y, 1.02)), (.05, .46, 1.36), INDIGO if y == RACK[0] else TERRA)
    for z in (.55, 1.62):                        # air and power couplings
        lathe(bm, facing((-1.44, y + .40, z), (1, 0, 0), (0, 0, 1)), [(.045, 0), (.045, .03), (.028, .035), (.028, .07)], 10, STEEL)
    tube(bm, [(-1.38, y + .40, 1.62), (-1.24, y + .44, 1.42), (-1.26, y + .42, 1.10), (-1.34, y + .24, 1.16)], .018, TERRA, 8)
    box(bm, Matrix.Translation((-1.40, y, 2.02)) @ Matrix.Rotation(-.6, 4, "Y"), (.04, .42, .05), WARM)
for s in (-1, 1):                                # hand rails run from one door to the other
    x = s * 1.36
    tube(bm, [(x, Y0 + .12, 1.98), (x - s * .07, Y0 + .16, 1.98), (x - s * .07, Y1 - .16, 1.98), (x, Y1 - .12, 1.98)], .020, GOLD, 8)
    tube(bm, [(s * .60, .30, 1.20), (s * .55, .34, 1.20), (s * .55, 1.40, 1.20), (s * .60, 1.44, 1.20)], .018, GOLD, 8)
    tube(bm, [(s * .74, Y1 - .10, .80), (s * .74, Y1 - .18, .84), (s * .74, Y1 - .18, 1.52), (s * .74, Y1 - .10, 1.56)], .018, GOLD, 8)
    for a, b in ((Y0 + .16, Y0 + .80), (Y0 + 1.0, Y1 - 1.0), (Y1 - .80, Y1 - .16)):
        block(bm, (s * .62 - .05, a, H - .075), (s * .62 + .05, b, H - .040), WARM)
    block(bm, (s * .55 - .04, Y1 + .30, 2.27), (s * .55 + .04, Y2 - .20, 2.30), WARM)
    lathe(bm, facing((s * .30, Y0 + 1.35, H - .03), (0, 0, -1)), [(.10, -.02), (.10, .03), (.075, .03), (.03, .01)], 14, DARK)                          # air vents
for a in (Y0 + .5, Y1 - .5):
    tube(bm, [(-.18, a, H - .05), (.18, a, H - .05)], .05, STEEL, 10)
finish(bm, "Airlock_Fittings", top)

# ---------------------------------------------------------------- pressure controls beside the inner door, and a repeat by the outer one
bm = bmesh.new()
pan = facing((1.02, Y1 - .09, 1.30), (0, -1, 0), (0, 0, 1))
out = lambda w, h, c, z, m: [m @ Vector((p.x, p.z, z)) for p in arch(w, h, c, 0, -h / 2, 3)]
loft(bm, [out(.21 * k, .60 * k, .09, z, pan) for k, z in ((1, 0), (1, .05), (.94, .07))], lambda i, k: STEEL if i == 0 else LINEN)
DIAL = pan @ Matrix.Translation((0, .15, .07))
lathe(bm, DIAL, [(.125, 0), (.125, .022), (.105, .028), (.102, .012), (.004, .012)], 28, lambda i, k: GOLD if i < 2 else DARK)
for q in range(11):                              # pressure scale: red below, green above
    a = math.radians(225 - 27 * q)
    box(bm, DIAL @ Matrix.Rotation(a, 4, "Z") @ Matrix.Translation((.084, 0, .015)), (.024, .008, .006), RED if q < 4 else GOLD if q < 7 else GREEN)
for s, m in ((-1, TERRA), (1, INDIGO)):          # two big levers a gloved hand can throw: vent and fill
    tube(bm, [pan @ Vector((s * .10, -.10, .06)), pan @ Vector((s * .10, -.12, .15))], .013, STEEL, 8)
    tube(bm, [pan @ Vector((s * .10, -.12, .14)), pan @ Vector((s * .10, -.20, .17))], .024, m, 10)
lathe(bm, pan @ Matrix.Translation((0, -.23, .065)), [(.055, 0), (.055, .02), (.042, .028), (.042, .042), (.02, .050)], 16, lambda i, k: GOLD if i < 2 else TERRA)          # stop
rep = facing((-1.00, Y0 + .09, 1.36), (0, 1, 0), (0, 0, 1))
loft(bm, [out(.14 * k, .34 * k, .06, z, rep) for k, z in ((1, 0), (1, .04), (.93, .055))], lambda i, k: STEEL if i == 0 else LINEN)
lathe(bm, rep @ Matrix.Translation((0, .06, .055)), [(.05, 0), (.05, .018), (.038, .026), (.01, .028)], 14, lambda i, k: GOLD if i == 0 else DARK)
lathe(bm, rep @ Matrix.Translation((0, -.08, .055)), [(.05, 0), (.05, .018), (.038, .026), (.01, .028)], 14, lambda i, k: GOLD if i == 0 else DARK)
LAMPS = [facing((0, Y1 - .10, 2.27), (0, -1, 0), (0, 0, 1)), facing((0, Y0 + .08, 2.41), (0, 1, 0), (0, 0, 1))]
for m in LAMPS[:1]:
    loft(bm, [out(.30 * k, .17 * k, .06, z, m) for k, z in ((1, -.02), (1, .02), (.95, .035))], lambda i, k: DARK)
finish(bm, "Airlock_Controls", top)
bm = bmesh.new()
block(bm, (-.006, -.02, -.003), (.006, .085, .003), LINEN)
lathe(bm, Matrix(), [(.014, -.004), (.014, .008), (.006, .012)], 10, GOLD)
needle = finish(bm, "Pressure_Needle", top, (DIAL @ Vector((0, 0, .022))), DIAL.to_euler())
bm = bmesh.new()                                 # colour and shape both tell: two upright bars are safe, crossed bars are not
for x in (-.05, .05):
    box(bm, Matrix.Translation((x, 0, .045)), (.045, .12, .02), GREEN)
lens = lambda y, m: lathe(bm, LAMPS[0].inverted() @ rep @ Matrix.Translation((0, y, .055)), [(.040, .020), (.034, .034), (.01, .038)], 14, m)      # the same news on the panel by the outer door
lens(.06, GREEN)
safe = finish(bm, "Airlock_01_Light_Safe", top, LAMPS[0].translation, LAMPS[0].to_euler())
bm = bmesh.new()
for a in (-.9, .9):
    box(bm, Matrix.Translation((0, 0, .046 + .001 * a)) @ Matrix.Rotation(a, 4, "Z"), (.040, .16, .02), RED)
lens(-.08, RED)
unsafe = finish(bm, "Airlock_01_Light_Unsafe", top, LAMPS[0].translation, LAMPS[0].to_euler())
twins = []                                       # one room serves both airlocks, so each finds its lamps under its own name
for ob, n in ((safe, "Safe"), (unsafe, "Unsafe")):
    twins.append(link(bpy.data.objects.new(f"Airlock_02_Light_{n}", ob.data), top))
    twins[-1].matrix_local = ob.matrix_local.copy()
    twins[-1].location, twins[-1].rotation_euler = ob.location, ob.rotation_euler

bm = bmesh.new()                                 # inner door, sliding to port behind the wall
loft(bm, [arch(.60 - d, 2.16 - d, .27, t, -1.06) for d, t in ((.03, -.035), (0, -.01), (0, .02), (.03, .045))], lambda i, k: GOLD if i == 1 else TERRA)
for z, m in ((-.62, LINEN), (-.18, LINEN)):
    box(bm, Matrix.Translation((0, -.045, z)), (.84, .03, .09), m)
lathe(bm, facing((0, -.035, .52), (0, -1, 0), (0, 0, 1)), [(.20, 0), (.20, .03), (.15, .035), (.15, .005), (.01, .004)], 24, lambda i, k: STEEL if i < 2 else DARK if i == 2 else WARM)
tube(bm, [(-.30, -.03, .02), (-.30, -.10, .02), (.10, -.10, .02), (.10, -.03, .02)], .018, GOLD, 8)
door = finish(bm, "Airlock_InnerDoor", top, (0, Y1 + .07, 1.07))
hull_box("Collision_Airlock_InnerDoor", (-.6, -.05, -1.06), (.6, .05, 1.10), door)

# ---------------------------------------------------------------- the crew's own suits, empty, on the rack
with bpy.data.libraries.load(os.path.join(HERE, "amarit_eva.blend")) as (src, dst):
    dst.objects = [n for n in src.objects if not n.startswith(("Floor", "Key", "Cool", "Rim", "Fill", "Camera", "Collision"))]
parts = [o for o in dst.objects if o]
for ob in parts:
    scene.collection.objects.link(ob)
arm = next(o for o in parts if o.type == "ARMATURE")
suit = max((o for o in parts if o.type == "MESH"), key=lambda o: len(o.data.polygons))
for t in arm.animation_data.nla_tracks:
    t.mute = True
arm.animation_data.action = None
for pb in arm.pose.bones:
    pb.matrix_basis = Matrix()
arm.location, arm.rotation_euler = (0, 0, 0), (0, 0, 0)
bpy.context.view_layer.update()
for tag, q in (("L", 17), ("R", -17)):           # sleeves hang close to the body
    pb = arm.pose.bones["upper_arm_" + tag]
    h = pb.head.copy()
    pb.matrix = Matrix.Translation(h) @ Matrix.Rotation(math.radians(q), 4, "Y") @ Matrix.Translation(-h) @ pb.matrix
bpy.context.view_layer.update()
print("CHECK suit materials", [m.name for m in suit.data.materials])
full = bpy.data.meshes.new_from_object(suit.evaluated_get(bpy.context.evaluated_depsgraph_get()), depsgraph=bpy.context.evaluated_depsgraph_get())
b = bmesh.new()
b.from_mesh(full)
person = [i for i, m in enumerate(full.materials) if any(w in m.name.lower() for w in ("skin", "hair"))]
bmesh.ops.delete(b, geom=[f for f in b.faces if f.material_index in person], context="FACES")
hung_mesh = bpy.data.meshes.new("Suit_Hung")
b.verts.index_update()
edges_between = [tuple(v.index for v in e.verts) for e in b.edges if len(e.link_faces) != 2 or e.link_faces[0].material_index != e.link_faces[1].material_index]
b.to_mesh(hung_mesh)
b.free()
ours = {"linen": LINEN, "terracotta": TERRA, "indigo": INDIGO, "dark": DARK, "gold": GOLD, "lamps": WARM, "glass": GLASS}
for m in full.materials:                         # the room's own paints, so the file stays light
    hung_mesh.materials.append(MATS[next((i for w, i in ours.items() if w in m.name.lower()), DARK)])
for i, y in enumerate(RACK):
    ob = link(bpy.data.objects.new(f"Suit_{i + 1:02d}", hung_mesh), top)
    ob.location, ob.rotation_euler = (-1.12, y, .07), (0, 0, math.pi / 2)
    if i == 0:                                   # light enough that two hang in every airlock
        mod = ob.modifiers.new("Lighter", "DECIMATE")
        mod.ratio = .46
        cuts = {v for e in edges_between for v in e}           # the borders between colours stay exactly as they are
        inner = ob.vertex_groups.new(name="inner")
        inner.add([v.index for v in hung_mesh.vertices if v.index not in cuts], 1.0, "REPLACE")
        mod.vertex_group = "inner"
        bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get()
        light = bpy.data.meshes.new_from_object(ob.evaluated_get(dg), depsgraph=dg)
        ob.modifiers.clear()
        hung_mesh = light
        ob.data = light
    pointer(f"SuitRack_{i + 1:02d}", top, (-.62, y, .02), (1, 0, 0))

for i, (p, d) in enumerate((((-.55, .87, 1.20), (1, 0, 0)), ((.55, .87, 1.20), (-1, 0, 0)), ((-1.29, 3.07, 1.98), (1, 0, 0)), ((1.29, 3.07, 1.98), (-1, 0, 0)), ((-.74, Y1 - .18, 1.18), (0, -1, 0)), ((.74, Y1 - .18, 1.18), (0, -1, 0)))):
    pointer(f"Grab_{i + 1:02d}", top, p, d)
pointer("Bench_01", top, (1.16, Y0 + .74, 0), (-1, 0, 0))
pointer("Bench_02", top, (1.16, Y0 + 1.86, 0), (-1, 0, 0))
pointer("Controls_01", top, (1.02, Y1 - .55, 0), (0, 1, 0))
hull_box("Collision_Airlock_Floor", (-W, 0, -.10), (W, Y2, .015), top)
hull_box("Collision_Airlock_Bench", (.94, Y0 + .1, 0), (W, Y1 - .15, .45), top)
hull_box("Collision_Airlock_Rack", (-W, Y0 + .1, 0), (-.80, Y1 - .15, 1.9), top)
hull_box("Collision_Airlock_WallPort", (W - .05, Y0, 0), (W + .1, Y1, H), top)
hull_box("Collision_Airlock_WallStbd", (-W - .1, Y0, 0), (-W + .05, Y1, H), top)
for s, n in ((-1, "Stbd"), (1, "Port")):
    hull_box(f"Collision_Airlock_Throat{n}", (min(s * .62, s * .75), 0, 0), (max(s * .62, s * .75), Y0, 2.3), top)
    hull_box(f"Collision_Airlock_Aft{n}", (min(s * .58, s * W), Y1 - .05, 0), (max(s * .58, s * W), Y1 + .15, H), top)
    hull_box(f"Collision_Airlock_Corridor{n}", (min(s * .88, s * 1.0), Y1 + .15, 0), (max(s * .88, s * 1.0), Y2, 2.3), top)
hull_box("Collision_Airlock_End", (-.9, Y2 - .06, 0), (.9, Y2 + .05, 2.3), top)

unwrap(tree(top))
base = door.location.copy()
for n in ("Airlock_01_Inner_Open", "Airlock_02_Inner_Open"):
    keys(door, n, "location", range(1, 38, 4), lambda f: base + Vector((1.16 * smooth(1, 37, f), 0, 0)))
turn0 = needle.rotation_euler.to_matrix()

needle.rotation_mode = "QUATERNION"
needle.rotation_quaternion = (turn0 @ Matrix.Rotation(math.radians(135), 3, "Z")).to_quaternion()
keys(needle, "Airlock_Cycle", "rotation_quaternion", range(1, 122, 6), lambda f: (turn0 @ Matrix.Rotation(math.radians(135 - 250 * smooth(1, 115, f)), 3, "Z")).to_quaternion())
for ob in (safe, twins[0]):
    ob.scale = (.001, .001, .001)
    keys(ob, "Airlock_Cycle", "scale", (1, 114, 118, 121), lambda f: Vector((1, 1, 1)) * (1 if f > 116 else .001))
for ob in (unsafe, twins[1]):
    keys(ob, "Airlock_Cycle", "scale", (1, 112, 114, 121), lambda f: Vector((1, 1, 1)) * (.001 if f > 113 else 1))
export("lamp_unbroken_airlock.glb", top)
print("BUILD OK triangles:", triangles(tree(top)), "materials:", len({m.name for o in tree(top) if o.type == "MESH" for m in o.data.materials}))

# ---------------------------------------------------------------- presentation: one crew member suited up, on the way out
studio(back=(.02, .02, .025), stars=False, bloom=.14)
for y, x, e in ((Y0 + .7, 0, 46), (Y1 - .7, 0, 46), (Y1 + .8, 0, 26), (.9, 0, 9)):
    lamp("Cabin", (x, y, 2.18 if y > 1 else 1.9), e, (1, .80, .58), .35)
lamp("Fill", (.2, Y0 + .1, 1.4), 22, (.75, .83, 1), .5)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "lamp_unbroken_airlock.blend"))
arm.location, arm.rotation_euler = (.12, Y1 - .55, .02), (0, 0, math.radians(8))
for t in arm.animation_data.nla_tracks:
    t.mute = t.name != "EVA_Walk"
arms_ = [o for o in parts if o.type == "MESH" and o is not suit and "Head" not in o.name]
for o in arms_:
    o.hide_render = True


def play(*names):
    show(*names)
    for t in arm.animation_data.nla_tracks:
        t.mute = t.name != "EVA_Walk"


play("Airlock_01_Inner_Open", "Airlock_Cycle")
shoot("28_airlock_inside", (.10, 1.36, 1.60), (-.06, Y1 - .3, 1.12), 121, 17.5)
shoot("check_controls", (.35, Y0 + 1.0, 1.55), (.95, Y1, 1.42), 60, 26)
shoot("check_rack", (.8, Y0 + .3, 1.5), (-1.2, Y0 + 1.35, 1.0), 1, 20)
