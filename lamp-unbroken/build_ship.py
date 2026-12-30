"""Builds the Lamp Unbroken, an original rescue and settlement ship of the Kindled, and its craft, the Carried Ember.

Run:  blender --background --factory-startup --python-exit-code 1 --python build_ship.py [-- --views 1,3 --draft]

Writes lamp_unbroken.blend, lamp_unbroken.glb, carried_ember.glb and renders/ next to this script.
Units are metres. The bow points along -Y in Blender, +Z forward in glTF.

The idea: a light carried through the dark. The Kindled build ships to bring people out of danger, so the
largest spaces are refuge modules, a wide craft bay and a docking tower, and seven long armoured bands sweep
around them. Seven radiator bands sweep the other way beneath. The outer bands are hinged at their forward
ends for docking and maintenance; they carry the shield emitters and the field conductors of the
faster-than-light drive, fed by the reactor and field generator aft, so the whole cage takes the charge.

Empties: Main_, RCS_ and FTL_ point -Y along the exhaust, Muzzle_ along the shot, Port_ out of a collar.
Escape_ marks a lifeboat, Airlock_ a crew airlock, Grab_ a handhold; -Y points out of each.
Dock_ gives the docking vehicle's own pose, -Y its bow. Mechanism clips start closed or stowed at frame 1.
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


rng = random.Random(41)
HULL = material("Hull linen", (.60, .53, .42), .25, .46)
ALLOY = material("Worn alloy", (.34, .32, .30), .92, .36)
TERRA = material("Terracotta coating", (.36, .085, .035), .22, .48)
INDIGO = material("Indigo coating", (.045, .075, .270), .25, .42)
DARK = material("Structural dark", (.050, .050, .055), .40, .52)
GOLD = material("Gold weld and sealant", (.95, .58, .15), .95, .28)
GLASS = material("Dark glazed panel", (.014, .020, .042), .30, .16)
LIGHT = material("Cabin light", (1.0, .72, .42), 0, .5, 1.8, (1.0, .64, .32))
DRIVE = material("Candle glow", (1.0, .30, .04), 0, .5, 2.6, (1.0, .22, .018))
FIELD = material("Indigo edge glow", (.06, .05, .85), 0, .5, 1.6, (.045, .035, 1.0))
RED = material("Running light port", (1.0, .05, .03), 0, .5, 3.0)
GREEN = material("Running light starboard", (.04, 1.0, .20), 0, .5, 2.4)
WHITE = material("Running light stern", (1.0, 1.0, 1.0), 0, .5, 2.4)

RINGS = [-34, -13, 8, 29]                       # ring frames of the cage
PROFILE = [(-46, 11.2), (-38, 12.8), (-30, 14.8), (-14, 17.0), (2, 16.9), (16, 15.3), (28, 13.1), (40, 11.6)]
LINES = 7
STEP = 360 / LINES
SPOKES = [math.radians(54 + 72 * k) for k in range(5)]
BERTHS = [math.radians(90 + 72 * k) for k in range(5)]
TOWER_Y = -2.5
gap_dir = lambda q: polar(1, math.radians(90 + STEP * q), 0)   # q = n + .5 falls between two band ends at a ring


def radius(y):
    y = min(max(y, PROFILE[0][0]), PROFILE[-1][0] - 1e-6)
    i = 0
    while y >= PROFILE[i + 1][0]:
        i += 1
    p = lambda k: PROFILE[min(max(k, 0), len(PROFILE) - 1)]
    slope = lambda k: (p(k + 1)[1] - p(k - 1)[1]) / (p(k + 1)[0] - p(k - 1)[0])
    (y0, r0), (y1, r1) = p(i), p(i + 1)
    h = y1 - y0
    u = (y - y0) / h
    return ((2 * u**3 - 3 * u * u + 1) * r0 + (u**3 - 2 * u * u + u) * h * slope(i)
            + (3 * u * u - 2 * u**3) * r1 + (u**3 - u * u) * h * slope(i + 1))


# ---------------------------------------------------------------- fittings
def window(bm, m, w=.5, h=.9, lit=True, corner=.12, frame=.13, frame_mat=DARK):
    """Thick armoured window: a proud frame with the pane set back inside it."""
    def ring(a, b, c, z):
        return [m @ Vector((x, y, z)) for x, y in ((a, -b + c), (a, b - c), (a - c, b), (-a + c, b), (-a, b - c), (-a, -b + c), (-a + c, -b), (a - c, -b))]
    a, b = w / 2, h / 2
    loft(bm, [ring(a + frame, b + frame, corner + .06, -.05), ring(a + frame * .35, b + frame * .35, corner + .02, .13), ring(a, b, corner, .02)], frame_mat, caps=False)
    pane = bm.faces.new([bm.verts.new(p) for p in ring(a, b, corner, .02)])
    pane.material_index = LIGHT if lit else GLASS
    return pane


def rail(bm, a, b, out, lift=.28):
    out = Vector(out).normalized() * lift
    tube(bm, [a, a + out, b + out, b], .035, GOLD, 4)


def hatch(bm, m, w=1.1, h=2.0):
    """EVA hatch: coaming, door, port, dogging bar and grab rails."""
    box(bm, m, (w + .42, h + .42, .16), DARK)
    box(bm, m, (w + .14, h + .14, .24), GOLD)
    box(bm, m, (w, h, .32), ALLOY)
    box(bm, m @ Matrix.Translation((0, h * .27, 0)), (.30, .30, .36), GLASS)
    box(bm, m @ Matrix.Translation((0, -h * .1, .16)), (w * .6, .08, .10), DARK)
    for s in (-1, 1):
        x = s * (w / 2 + .42)
        rail(bm, m @ Vector((x, -h / 2, 0)), m @ Vector((x, h / 2, 0)), m.to_3x3() @ Vector((0, 0, 1)))


def collar(bm, m):
    """Shared-standard docking collar: 2.4 m across, 1.6 m clear, 12 bolts. The mating face is at +0.30."""
    lathe(bm, m, [(1.2, -.25), (1.2, .18), (1.12, .30), (.80, .30), (.80, .06), (.02, .06)], 18, lambda i, k: (ALLOY, GOLD, ALLOY, DARK, HULL)[i])
    for k in range(12):
        lathe(bm, m @ Matrix.Rotation(TAU * (k + .5) / 12, 4, "Z") @ Matrix.Translation((.97, 0, .28)), [(.06, 0), (.06, .05)], 4, DARK)


jets = []


def thrusters(bm, m, s, nozzles):
    """Attitude thruster pod standing on local Z. nozzles are quarter turns in the tangent plane from local X."""
    lathe(bm, m, [(.50 * s, -.1), (.50 * s, .25 * s), (.36 * s, .55 * s)], 8, lambda i, k: TERRA if i == 1 else HULL)
    for k in nozzles:
        n = m @ Matrix.Rotation(TAU * k / 4, 4, "Z") @ Matrix.Translation((.34 * s, 0, .30 * s)) @ Matrix.Rotation(math.pi / 2, 4, "Y")
        lathe(bm, n, [(.09 * s, 0), (.13 * s, .18 * s), (.23 * s, .50 * s), (.19 * s, .50 * s), (.05 * s, .20 * s)], 6, DARK)
        jets.append((n @ Vector((0, 0, .5 * s)), n.to_3x3() @ Vector((0, 0, 1))))


def engine(bm, m, s, tone):
    """One drive unit along local Z: gimbal, power housing, coolant lines, bell. Returns throat and exit positions."""
    lathe(bm, m, [(.45 * s, -.2), (.45 * s, .5 * s), (.30 * s, .55 * s), (.30 * s, .9 * s)], 10, DARK)
    lathe(bm, m, [(.60 * s, .85 * s), (1.12 * s, 1.05 * s), (1.12 * s, 1.65 * s), (1.05 * s, 1.68 * s), (1.05 * s, 1.82 * s), (1.12 * s, 1.85 * s),
                  (1.12 * s, 2.7 * s), (.80 * s, 3.0 * s), (.60 * s, 3.05 * s)], 10,
          lambda i, k: DARK if i in (2, 3, 4) else tone if i in (1, 5) else ALLOY)
    for k in range(2):
        a = TAU * k / 2 + .4
        c, d = math.cos(a), math.sin(a)
        tube(bm, [m @ Vector((c * q * s, d * q * s, z * s)) for q, z in ((.42, .1), (1.22, .9), (1.24, 2.6), (.78, 3.25))], .075 * s, GOLD, 4)
        box(bm, m @ Matrix.Rotation(a + 1.05, 4, "Z") @ Matrix.Translation((1.12 * s, 0, 2.25 * s)), (.16 * s, .5 * s, .55 * s), DARK)
    lathe(bm, m, [(.55 * s, 3.0 * s), (.62 * s, 3.3 * s), (1.0 * s, 3.9 * s), (1.35 * s, 4.7 * s), (1.58 * s, 5.8 * s), (1.50 * s, 5.8 * s),
                  (1.26 * s, 4.75 * s), (.90 * s, 3.95 * s), (.50 * s, 3.42 * s)], 12,
          lambda i, k: ALLOY if i in (0, 1) else GOLD if i == 4 else DARK)
    return m @ Vector((0, 0, 3.50 * s)), m @ Vector((0, 0, 5.8 * s))


def shared(build, name, angle=60):
    """A mesh used by many objects."""
    b = bmesh.new()
    build(b)
    ob = finish(b, name, None, angle=angle)
    mesh = ob.data
    bpy.data.objects.remove(ob)
    return mesh


exhaust = shared(lambda b: lathe(b, AFT, [(.44, 0), (.66, .35), (.80, 1.0), (.62, 1.75), (.30, 2.4), (.03, 2.9)], 10, lambda i, k: FIELD if i == 2 else DRIVE), "Exhaust")
node_mesh = shared(lambda b: loft(b, [[Vector((x * w, y, z)) for x, z in ((-.24, 0), (-.12, .14), (.12, .14), (.24, 0))]
                                      for y, w in ((-1.45, .25), (-1.1, 1), (1.1, 1), (1.45, .25))], lambda i, j: DRIVE if j == 1 else FIELD), "FieldNode")
beacon_meshes = [shared(lambda b: lathe(b, Matrix(), [(.15, 0), (.15, .14), (.07, .24)], 8, c), "RunningLight_" + nm)
                 for c, nm in ((RED, "Red"), (GREEN, "Green"), (WHITE, "White"))]

root = empty("LampUnbroken")

# ---------------------------------------------------------------- the bands
cage = empty("Bands", root)
SECTION = [(-1, -.12), (-1, .16), (-.94, .28), (-.80, .28), (.80, .28), (.94, .28), (1, .16), (1, -.12), (.92, 0), (-.92, 0)]


class Band:
    """A curved metal band from ring k to ring k+1. skew is its turn around the ship in degrees."""

    def __init__(self, k, start, skew, width, lift0, lift1, lead, lap, tips=(None, None)):
        self.y0, self.y1 = RINGS[k] - lead, RINGS[k + 1] + lap
        self.ya, self.yb = RINGS[k], RINGS[k + 1]
        self.a, self.skew = math.radians(start), math.radians(skew)
        self.w, self.l0, self.l1, self.tips = width, lift0, lift1, tips

    def angle(self, y):
        return self.a + self.skew * (y - self.ya) / (self.yb - self.ya)

    def half(self, y):
        w = self.w / 2 * (radius(y) / 16) ** .6
        if self.tips[0]:
            w *= .30 + .70 * math.sin(math.pi / 2 * min(max((y - self.y0) / self.tips[0], 0), 1))
        if self.tips[1]:
            w *= .26 + .74 * math.sin(math.pi / 2 * min(max((self.y1 - y) / self.tips[1], 0), 1))
        return w

    def point(self, t, v, up):
        y = self.y0 + (self.y1 - self.y0) * t
        g = radius(y) * self.skew / (self.yb - self.ya)
        n = math.hypot(1, g)
        hw = self.half(y)
        yy = y - v * hw * g / n
        th = self.angle(y) + v * hw / n / radius(y)
        return polar(radius(yy) + self.l0 + (self.l1 - self.l0) * smooth(.1, .95, t) + up, th, yy)


def stripe(bm, band, path, half, rise, mat, inner=False):
    """Bead or batten laid on a band along (t, v) points."""
    pts = [band.point(t, v, 0 if inner else .28) for t, v in path]
    loops = []
    for i, p in enumerate(pts):
        d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        up = Vector((p.x, 0, p.z)).normalized() * (-1 if inner else 1)
        side = d.cross(up).normalized() * half
        loops.append([p - side - up * .04, p + side - up * .04, p + side * .75 + up * rise, p - side * .75 + up * rise])
    loft(bm, loops, mat)


def patch(bm, band, t, v, dt, dv, tone):
    """A repair plate with a sealant bead around it."""
    stripe(bm, band, [(t - dt, v), (t, v), (t + dt, v)], dv * band.half(0), .045, tone)
    edge = [(t - dt, v - dv), (t, v - dv), (t + dt, v - dv), (t + dt, v + dv), (t, v + dv), (t - dt, v + dv), (t - dt, v - dv)]
    for a, b in zip(edge, edge[1:]):
        stripe(bm, band, [a, b], .075, .085, GOLD)


hinges = bmesh.new()
shields, nodes = [], []
line_tone = [HULL, TERRA, HULL, INDIGO, HULL, TERRA, HULL]                 # each line keeps its colour the length of the ship,
swapped = {(1, 0): (.44, TERRA), (0, 3): (.62, HULL), (2, 1): (.30, HULL), (1, 4): (.56, INDIGO), (0, 6): (.52, TERRA), (2, 5): (.42, INDIGO),
           (1, 2): (.66, ALLOY)}                                          # except where a length has been replaced
plates = {(0, 0): (.58, .46, HULL), (0, 1): (.5, -.45, ALLOY), (1, 6): (.36, -.45, TERRA), (2, 0): (.34, .45, ALLOY), (1, 5): (.6, .45, HULL),
          (2, 4): (.4, -.45, HULL), (0, 4): (.42, .45, ALLOY), (2, 2): (.5, .45, TERRA), (1, 3): (.3, .45, HULL)}
SEG = 14
for k in range(3):
    for s in range(LINES):
        start = 90 + STEP * (s + k)
        band = Band(k, start, STEP, 6.2, .40, 1.0 if k < 2 else 1.5, 5.5 if k == 0 else .9, 1.7 if k < 2 else 9.0,
                    (6.5 if k == 0 else None, 10 if k == 2 else None))
        tone = line_tone[s]
        cut, swap = swapped.get((k, s), (None, None))
        ts = [i / SEG for i in range(SEG + 1)]
        if cut:
            ts[min(range(1, SEG), key=lambda q: abs(ts[q] - cut))] = cut
        bm = bmesh.new()
        loft(bm, [[band.point(t, v, up) for v, up in SECTION] for t in ts],
             lambda i, j: (swap if cut and ts[i] >= cut - 1e-6 else tone) if j == 3 else DARK if j in (7, 8, 9) else ALLOY)
        for q in (.17, .33, .5, .67, .83):                  # plate joints outside, frames inside
            if not cut or abs(q - cut) > .05:
                stripe(bm, band, [(q, v) for v in (-.80, 0, .80)], .05, .02, DARK)
            if q in (.33, .67):
                stripe(bm, band, [(q, v) for v in (-.90, 0, .90)], .17, .28, DARK, inner=True)
        t0, t1 = (.10 if k == 0 else .03), (.88 if k == 2 else .97)
        run = [t0 + (t1 - t0) * q / 8 for q in range(9)]
        stripe(bm, band, [(t, 0) for t in run], .52, .035, DARK)          # conductor channel along the crown
        for v in (-.60, .60):
            stripe(bm, band, [(t, v / band.half(band.y0 + (band.y1 - band.y0) * t)) for t in run], .07, .10, GOLD)
        if cut:
            stripe(bm, band, [(cut, v) for v in (-.98, -.5, 0, .5, .98)], .13, .07, GOLD)
            for v in (-.68, -.34, .34, .68):                              # doubler straps over the weld
                stripe(bm, band, [(cut - .03, v), (cut + .03, v)], .16, .11, ALLOY)
        if (k, s) in plates:
            t, v, c = plates[k, s]
            patch(bm, band, t, v, .045, .22, c)
        for t, v in ((.19, .52), (.81, -.52)) if k == 1 else ((.30, .52),) if k == 0 else ((.62, -.52),):       # shield emitter
            p = band.point(t, v, .26)
            lathe(bm, facing(p, (p.x, 0, p.z)), [(1.0, -.05), (.94, .16), (.74, .18), (.70, .10), (.52, .10), (.40, .26), (.05, .32)], 10,
                  lambda i, j: (ALLOY, GOLD, DARK, FIELD, DARK, DRIVE)[i])
        # hinge: axis tangent to the hull at the band's mean angle, so the band lifts straight out
        mean = math.radians(start + STEP / 2)
        pivot = polar(radius(RINGS[k]) - .02, math.radians(start), RINGS[k])
        turn = Matrix.Translation(pivot) @ Matrix.Rotation(math.pi / 2 - mean, 4, "Y")
        axis = turn.to_3x3() @ Vector((1, 0, 0))
        tq = (RINGS[k] - band.y0 + 1.6) / (band.y1 - band.y0)
        for d in (-1.1, 1.1):
            tube(bm, [pivot + axis * d, band.point(tq, d / 3, .05)], .19, ALLOY, 6)
        tube(bm, [pivot - axis * 1.35, pivot + axis * 1.35], .20, GOLD, 6)
        tube(hinges, [polar(radius(RINGS[k]) - .97, math.radians(start), RINGS[k]), pivot], [.55, .30], DARK, 6)
        tube(hinges, [pivot - axis * .6, pivot + axis * .6], .30, DARK, 6)
        inv = turn.inverted()
        bmesh.ops.transform(bm, matrix=inv, verts=bm.verts)
        ob = finish(bm, f"ShieldBand_{k + 1}{'ABCDEFG'[s]}", cage, pivot, (0, math.pi / 2 - mean, 0))
        shields.append((ob, k, s))
        for i in range(4):                                                # field conductors, seated in the channel
            t = t0 + (t1 - t0) * (i + .5) / 4
            p = band.point(t, 0, .31)
            along = (band.point(t + .02, 0, .31) - band.point(t - .02, 0, .31)).normalized()
            out = Vector((p.x, 0, p.z)).normalized()
            m = facing(p, out - along * along.dot(out), along)
            nodes.append((instance(f"FieldNode_{k + 1}{'ABCDEFG'[s]}{i + 1}", node_mesh, ob, inv @ m), p.y))
        # radiator band beneath, swept the other way; two are left out so the docking towers can pass
        if k == 1 and s in (0, 4):
            continue
        rb = Band(k, 90 + STEP / 2 + STEP * s, -STEP, 3.8, -.56, -.56, .5, .5)
        bm = bmesh.new()
        loft(bm, [[rb.point(q / 8, v, up * .8) for v, up in SECTION] for q in range(9)],
             lambda i, j: HULL if j == 3 else ALLOY if j in (2, 4) else DARK)
        for v in (-.6, -.3, 0, .3, .6):                       # upright cooling fins
            stripe(bm, rb, [(.10 + .80 * q / 3, v) for q in range(4)], .055, .26, ALLOY)
        for t in (.06, .5, .94):                                          # manifolds
            stripe(bm, rb, [(t, -.7), (t, 0), (t, .7)], .17, .14, GOLD if rng.random() < .3 else ALLOY)
        for t, y in ((.024, RINGS[k]), (.976, RINGS[k + 1])):
            p = rb.point(t, 0, 0)
            tube(bm, [p, polar(radius(y) - 1.0, math.atan2(p.z, p.x), y)], .18, DARK, 6)
        finish(bm, f"RadiatorBand_{k + 1}{'ABCDEFG'[s]}", cage)
finish(hinges, "BandHinges", cage)

# ---------------------------------------------------------------- frame: rings, longerons, spokes, keel truss
bm = bmesh.new()
for y in RINGS:
    r, n = radius(y) - 1.35, 40
    loft(bm, [[polar(r + dr, TAU * i / n, y + dy) for dr, dy in ((-.38, -.45), (.38, -.45), (.38, .45), (-.38, .45))] for i in range(n)],
         lambda i, k: ALLOY if k == 1 else HULL if k in (0, 2) and i % 8 < 6 else DARK, closed=True)
for th in SPOKES:
    tube(bm, [polar(radius(y) - 1.45, th, y) for y in [RINGS[0] + 63 * i / 12 for i in range(13)]], .25, ALLOY, 6)
    for y in RINGS[1:]:
        tube(bm, [polar(2.2, th, y), polar(radius(y) - 1.6, th, y)], .27, ALLOY, 6)
        for s in (-1, 1) if y < 20 else (-1,):
            tube(bm, [polar(radius(y) * .72, th, y), polar(radius(y + s * 3) - 1.45, th, y + s * 3)], .13, DARK, 5)
    tube(bm, [polar(11.0, th, 24.0), polar(11.3, th, 20), polar(radius(8) - 2.3, th, 8.3)], .20, GOLD, 6)     # power feeds, generator to bands
    tube(bm, [polar(11.0, th, 24.0), polar(radius(29) - 2.0, th, 28.8)], .20, GOLD, 6)
T0, T1, TH, BAYS = -27.5, 13.2, 1.9, 10          # keel truss
corner = [(-TH, -TH), (TH, -TH), (TH, TH), (-TH, TH)]
for x, z in corner:
    tube(bm, [(x, T0, z), (x, T1, z)], .20, ALLOY, 6)
for i in range(BAYS + 1):
    y, y2 = T0 + (T1 - T0) * i / BAYS, T0 + (T1 - T0) * (i + 1) / BAYS
    for c in range(4):
        (x0, z0), (x1, z1) = corner[c], corner[(c + 1) % 4]
        if not (abs(y - TOWER_Y) < 1.9 and c == 2):
            tube(bm, [(x0, y, z0), (x1, y, z1)], .12, DARK, 4)
        if i < BAYS and not (c == 2 and y < TOWER_Y + 1.9 and y2 > TOWER_Y - 1.9):
            tube(bm, [(x0, y, z0), (x1, y2, z1)] if (i + c) % 2 else [(x1, y, z1), (x0, y2, z0)], .09, ALLOY, 4)
tube(bm, [(0, -28.5, 0), (0, 13.2, 0)], 1.25, HULL, 14)                   # pressurised spine corridor
finish(bm, "Frame", root)

# ---------------------------------------------------------------- habitat modules
hab = empty("Habitat", root)
MR = 6.35                                        # berth radius
ports, airlocks, locks, grabs = [], [], [], []


def doorway(bm, m, depth, lo=None, hi=None, keep=None):
    """Cuts whatever skin crosses the way in, from the sill to the inner door, so a person can walk through.
    lo and hi give another box to clear, in the frame m; keep is a mesh that receives the pieces taken out."""
    inv = m.inverted()
    lo, hi = Vector(lo or (-.645, .012, .10 - depth)), Vector(hi or (.645, 2.335, .04))
    for i in range(3):
        for v, s in ((lo[i], -1), (hi[i], 1)):
            near = [f for f in bm.faces if all(max((inv @ p.co)[k] for p in f.verts) > lo[k] and min((inv @ p.co)[k] for p in f.verts) < hi[k] for k in range(3))]
            n = Vector([s if k == i else 0 for k in range(3)])
            at = Vector([v if k == i else 0 for k in range(3)])
            geom = near + list({e for f in near for e in f.edges}) + list({p for f in near for p in f.verts})
            bmesh.ops.bisect_plane(bm, geom=geom, dist=1e-4, plane_co=m @ at, plane_no=m.to_3x3() @ n)
    e = 2e-3
    gone = [f for f in bm.faces if all(lo[k] - e < (inv @ p.co)[k] < hi[k] + e for p in f.verts for k in range(3))
            and all(lo[k] < (inv @ f.calc_center_median())[k] < hi[k] for k in range(3))]
    if keep is not None:
        for f in gone:
            keep.faces.new([keep.verts.new(p.co) for p in f.verts]).material_index = f.material_index
    bmesh.ops.delete(bm, geom=gone, context="FACES")
    print("CHECK doorway cut, faces removed:", len(gone))


def airlock(bm, m, parent, depth, way=1):
    """Crew airlock seen from outside: a deep coaming around a 1.3 by 2.3 m opening, lit inside, with a door that slides aside on rails.
    m has X across, Y up and Z out, with its origin on the sill."""
    at = lambda x, y, z: m @ Matrix.Translation((x, y, z))
    for s in (-1, 1):
        box(bm, at(s * .90, 1.2, -depth / 2), (.50, 2.9, depth), HULL)
        box(bm, at(s * .68, 1.15, -.03), (.08, 2.34, .10), GOLD)
        box(bm, at(s * .90, 2.35, .03), (.22, .22, .08), LIGHT)
        a, b = m @ Vector((s * 1.0, .5, 0)), m @ Vector((s * 1.0, 1.9, 0))
        rail(bm, a, b, m.to_3x3() @ Vector((0, 0, 1)), .16)
        grabs.append(((a + b) / 2 + m.to_3x3() @ Vector((0, 0, .16)), m.to_3x3() @ Vector((0, 0, 1))))
    box(bm, at(0, 2.50, -depth / 2), (1.32, .32, depth), HULL)
    box(bm, at(0, -.12, -depth / 2), (1.32, .26, depth), ALLOY)
    stub = bmesh.new()                           # plain inner door that closes the view; hide it where the airlock interior is placed
    box(stub, at(0, 1.15, -depth + .06), (1.32, 2.32, .12), ALLOY)
    box(stub, at(0, 1.55, -depth + .13), (.42, .42, .06), LIGHT)
    box(stub, at(0, .9, -depth + .14), (.7, .08, .08), GOLD)
    stub = finish(stub, f"AirlockStub_{len(locks) + 1:02d}", parent)
    hull(f"Collision_AirlockStub_{len(locks) + 1:02d}", [m @ Vector((x, y, z)) for x in (-.66, .66) for y in (0, 2.31) for z in (-depth, .12 - depth)], stub)
    for y in (-.06, 2.42):                       # door rails
        box(bm, at(way * .72, y, .10), (3.0, .09, .10), DARK)
    b = bmesh.new()
    box(b, Matrix.Translation((0, 0, 0)), (1.44, 2.40, .10), TERRA)
    box(b, Matrix.Translation((0, 0, .03)), (1.20, 2.14, .10), HULL)
    box(b, Matrix.Translation((0, .45, .05)), (.38, .38, .10), GLASS)
    box(b, Matrix.Translation((-.44, -.15, .12)), (.07, .7, .07), GOLD)
    n = len(locks) + 1
    shut = m @ Vector((0, 1.17, .13))
    ob = finish(b, f"AirlockDoor_{n}", parent, shut, m.to_euler())
    hull_box(f"Collision_AirlockDoor_{n}", (-.72, -1.2, -.06), (.72, 1.2, .1), ob)
    pointer(f"Airlock_{n:02d}", parent, m @ Vector((0, 0, .1)), m.to_3x3() @ Vector((0, 0, 1)), m.to_3x3() @ Vector((0, 1, 0)))
    locks.append((ob, shut, m.to_3x3() @ Vector((way * 1.46, 0, 0))))


def handline(bm, points, out):
    """A run of handrail with a Grab_ point in the middle of every length."""
    out = Vector(out).normalized()
    for a, b in zip(points, points[1:]):
        a, b = Vector(a), Vector(b)
        rail(bm, a, b, out, .2)
        grabs.append(((a + b) / 2 + out * .2, out))




def on_module(c, r, a, y):
    n = Vector((math.cos(a), 0, math.sin(a)))
    return facing(Vector((c.x, y, c.z)) + n * r, n)


MODS = []


def side_window(bm, c, r, s, y0, y1, a0=5, a1=45, n=4):
    """Curved window in a module's side, the outside of the bridge's own side windows."""
    def ring(grow, k, d):
        lo, hi, out = 3.05 * math.radians(a0) + grow, 3.05 * math.radians(a1) - grow, []
        for sy, sa, q0 in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)):
            for q in range(n + 1):
                t = math.radians(q0 + 90 * q / n)
                y = (y0 + y1) / 2 + sy * ((y1 - y0) / 2 - grow - k) + k * math.cos(t)
                a = ((lo + hi) / 2 + sa * ((hi - lo) / 2 - k) + k * math.sin(t)) / 3.05
                a = a if s > 0 else math.pi - a
                out.append(Vector((c.x + (r + d) * math.cos(a), y, c.z + (r + d) * math.sin(a))))
        return out
    loft(bm, [ring(*q) for q in ((.05, .30, -.10), (.07, .29, .13), (.15, .23, .13), (.20, .20, .02))], lambda i, k: GOLD if i == 1 and s > 0 and y0 < -33 and y1 > -31 else DARK, caps=False)
    lo, hi = 3.05 * math.radians(a0) + .19, 3.05 * math.radians(a1) - .19
    for q in range(5):
        u = [(lo + (hi - lo) * e / 5) / 3.05 for e in (q, q + 1)]
        u = u if s > 0 else [math.pi - e for e in u]
        f = bm.faces.new([bm.verts.new((c.x + (r + .02) * math.cos(a), y, c.z + (r + .02) * math.sin(a))) for a, y in ((u[0], y0 + .19), (u[0], y1 - .19), (u[1], y1 - .19), (u[1], y0 + .19))])
        f.material_index = LIGHT


def module(name, th, y0, y1, r, main, accent, sides=18, features=(), bridge=False):
    bm = bmesh.new()
    c = polar(MR, th, 0)
    MODS.append((name, c, r, -27.5 if bridge else y0, y1))
    low = lambda y, z: max(z, 4.3) if bridge and y < -27.6 else z       # over the craft bay the bridge is a half barrel sunk into its roof
    L = y1 - y0
    seams = [y0 + 1.5 + (L - 3.0) * q / 4 for q in range(5)]
    prof = [(1.0, y0), (r * .62, y0 + .12), (r * .88, y0 + .62), (r, y0 + 1.35)]
    if bridge:                                   # blunt armoured face for the bridge windows
        prof = [(1.0, y0), (r * .55, y0), (r * .87, y0), (r * .95, y0 + .35), (r, y0 + 1.1)]
    for q, s in enumerate(seams):
        ring = [(r, s - .07), (r - .07, s), (r, s + .07)]
        prof += ring if q else ring[1:]
    prof += [(r, y1 - 1.35), (r * .88, y1 - .62), (r * .62, y1 - .12), (1.0, y1)]
    alt = {(q, k): rng.choice((main, main, main, main, ALLOY)) for q in range(9) for k in range(8)}

    def mat(i, k):
        if min(prof[i][0], prof[i + 1][0]) == r - .07:
            return DARK
        if i < 3 or i >= len(prof) - 4:
            return HULL if bridge and i < 3 else ALLOY
        q = sum((prof[i][1] + prof[i + 1][1]) / 2 > s for s in seams)
        return accent if q == 1 else alt[q, k * 8 // sides]
    loft(bm, [[Vector((c.x + rr * math.cos(TAU * k / sides), y, low(y, c.z + rr * math.sin(TAU * k / sides)))) for k in range(sides)]
              for rr, y in prof], mat)
    flat = r * math.cos(math.pi / sides)
    outward = Vector((math.cos(th), 0, math.sin(th)))
    for dz in (1.5, -1.5):                       # two decks, three metres apart
        a0 = math.asin(dz / r)
        for a in (a0, math.pi - a0):
            n = Vector((math.cos(a), 0, math.sin(a)))
            if n.dot(outward) < -.15:
                continue
            y = y0 + 2.2
            if bridge and dz > 0:                # the bridge has its own windows here
                y = y0 + 8.8
            while y < y1 - 2.0:
                clear = all(abs(y - fy) > (3.1 if f == "gallery" else 1.7) or n.dot(Vector((math.cos(th + ft), 0, math.sin(th + ft)))) < .66
                            for f, fy, ft in features)
                if clear and all(abs(y - s) > .50 for s in seams):
                    window(bm, on_module(c, flat, a, y), .86, .5, lit=rng.random() < .86)
                y += 1.12
    for f, y, turn_ in features:
        m = on_module(c, flat, th + turn_, y)
        if f == "hatch":
            hatch(bm, m)
        elif f == "airlock":
            airlocks.append((c.x, y, c.z, r))
        elif f == "port":
            lathe(bm, m, [(1.7, -.4), (1.7, .25), (1.4, .5), (1.4, .8)], 20, HULL)
            collar(bm, m @ Matrix.Translation((0, 0, 1.0)))
            ports.append((m @ Vector((0, 0, 1.30)), m.to_3x3() @ Vector((0, 0, 1))))
        elif f == "gallery":                     # shared window: armoured panes in a deep frame, shutter housings at both ends
            box(bm, m, (2.7, 5.4, .12), ALLOY)
            for q in range(4):
                window(bm, m @ Matrix.Translation((0, (q - 1.5) * 1.12, .05)), 1.75, .82, True, .16, .13, GOLD if q == 2 else DARK)
            for e in (-1, 1):
                box(bm, m @ Matrix.Translation((0, e * 2.52, .10)), (2.2, .34, .34), HULL)
        elif f == "tanks":
            for d in (-.5, .5):
                q = m @ Matrix.Translation((d, 0, .35)) @ Matrix.Rotation(math.pi / 2, 4, "X")
                lathe(bm, q, [(.1, -1.3), (.32, -1.1), (.38, -.8), (.38, .8), (.32, 1.1), (.1, 1.3)], 10, GOLD if d > 0 else HULL)
        elif f == "patch":
            window(bm, m, 1.6, 2.0, False, .3, .07, GOLD).material_index = rng.choice((TERRA, INDIGO, ALLOY))
        elif f == "scopes":                      # periscope heads that look out past the bands
            for d in (-1.5, 0, 1.5):
                foot = on_module(c, flat, th + turn_, y + d).translation
                head = polar(radius(y) + 3.0, th + .13, y + d)
                line = (head - foot).normalized()
                tube(bm, [foot - line * .3, foot + line * .5], .36, DARK, 10)
                tube(bm, [foot, foot.lerp(head, .6)], .22, HULL, 10)
                tube(bm, [foot.lerp(head, .55), head], .15, ALLOY, 10)
                hd = facing(head, (0, -1, 0), line)
                lathe(bm, hd @ Matrix.Rotation(math.pi / 8, 4, "Z"), [(.28, -.42), (.46, -.25), (.46, .30), (.38, .42), (.30, .42), (.28, .30)], 8,
                      lambda i, k: GOLD if i == 0 else DARK if i > 2 else HULL)
                lathe(bm, hd, [(.27, .25), (.27, .33), (.02, .36)], 12, GLASS)
    if bridge:                                   # three windows looking over the bay, and three down each side
        for x, z, w, h in ((-1.58, 1.22, 1.12, 1.20), (0, 1.58, 1.72, 1.66), (1.58, 1.22, 1.12, 1.20)):
            window(bm, facing((c.x + x, y0 - .02, c.z + z), (0, -1, 0), (0, 0, 1)), w, h, True, .32, .085, GOLD if x == 0 else DARK)
        block(bm, (c.x - 2.0, y0 - .22, c.z + .34), (c.x + 2.0, y0 + .1, c.z + .50), DARK)
        for s in (-1, 1):
            for q in range(3):
                side_window(bm, c, r, s, -34.25 + 1.7 * q, -32.55 + 1.7 * q)
    p = on_module(c, flat, th + .42, 0)
    n, q = p.to_3x3() @ Vector((0, 0, 1)), p.translation
    for a, b in zip(seams, seams[1:]):           # handrail line for crews outside
        if not any(f in ("scopes", "gallery") and a - 2.8 < y < b + 2.8 for f, y, _ in features):
            rail(bm, Vector((q.x, a + .4, q.z)), Vector((q.x, b - .4, q.z)), n)
    ym = -15.5 if bridge else (y0 + y1) / 2                           # berthing tunnel to the spine corridor
    tube(bm, [polar(1.0, th, ym), polar(MR - r + .35, th, ym)], .85, HULL, 12)
    tube(bm, [polar(MR - r - .25, th, ym), polar(MR - r + .15, th, ym)], 1.05, GOLD, 12)
    for y in (-22.6 if bridge else y0 + 2.0, y1 - 2.0):               # saddles onto the keel truss
        for s in (-1, 1):
            side = Vector((-math.sin(th), 0, math.cos(th))) * s
            tube(bm, [polar(1.7, th, y) + side * .9, polar(MR - r + .7, th, y) + side * 1.7], .15, DARK, 5)
    return finish(bm, name, hab)


F1, F2, S1, S2 = -24.6, -6.4, -.5, 11.6
module("Module_Command", BERTHS[0], -36.0, F2, 3.25, HULL, TERRA, features=(("scopes", -20.0, 0), ("hatch", -10.4, 0)), bridge=True)
module("Module_Refuge_A", BERTHS[1], F1, F2 - 1, 3.2, HULL, INDIGO, features=(("patch", -20.4, .1),))
module("Module_Infirmary", BERTHS[2], F1 + 1, F2, 3.1, ALLOY, HULL, 8, features=(("hatch", -15.0, 0), ("tanks", -19.8, 0), ("patch", -10.0, 0)))
module("Module_Growing_Hall", BERTHS[3], F1, F2, 3.25, HULL, HULL, features=(("gallery", -17.6, 0), ("tanks", -11.0, 0)))
module("Module_Refuge_B", BERTHS[4], F1, F2 - .6, 3.2, HULL, TERRA, features=(("gallery", -18.4, 0),))
module("Module_Commons", BERTHS[0], S1, S2, 3.2, HULL, INDIGO, features=(("gallery", 5.6, 0),))
module("Module_Workshop", BERTHS[1], S1, S2 - .6, 3.1, ALLOY, TERRA, 8, features=(("airlock", 2.6, math.pi - BERTHS[1]), ("tanks", 7.6, .25)))
module("Module_School", BERTHS[2], S1, S2, 3.2, HULL, TERRA, features=(("gallery", 5.6, 0),))
module("Module_Refuge_C", BERTHS[4], S1, S2, 3.2, TERRA, HULL, features=(("hatch", 5.6, 0), ("patch", 9.0, 0)))

bm = bmesh.new()                                 # fourth aft berth: relief stores in pressure capsules
th = BERTHS[3]
fr = facing(polar(MR, th, 0), (math.cos(th), 0, math.sin(th)))
for x, z, tone in ((-1.62, .75, TERRA), (1.62, .75, HULL), (0, -1.55, HULL)):
    r = 1.5
    prof = [(.3, S1 + .2), (r * .7, S1 + .4), (r, S1 + 1.2), (r, 2.4), (r - .06, 2.45), (r - .06, 2.6), (r, 2.65), (r, 5.4), (r + .08, 5.4), (r + .08, 6.0), (r, 6.0),
            (r, 8.5), (r - .06, 8.55), (r - .06, 8.7), (r, 8.75), (r, 10.2), (r * .7, 11.0), (.3, 11.2)]
    lathe(bm, fr @ Matrix.Translation((x, 0, z)) @ AFT, prof, 12, lambda i, k: DARK if i in (3, 4, 5, 11, 12, 13) else GOLD if i in (7, 8, 9) else ALLOY if i < 2 or i > 14 else tone)
for y in (1.8, 5.7, 9.6):
    q = [fr @ Vector((a, y, b)) for a, b in ((-1.62, .75), (1.62, .75), (0, -1.55))]
    for a, b in zip(q, q[1:] + q[:1]):
        tube(bm, [a, b], .2, DARK, 6)
    for s in (-1, 1):
        tube(bm, [fr @ Vector((s * .6, y, -2.6)), polar(1.75, th, y) + (fr.to_3x3() @ Vector((s * .9, 0, 0)))], .16, DARK, 5)
finish(bm, "StoresCapsules", hab)

bm = bmesh.new()                                 # workshop airlock and the balcony that runs along the starboard modules
x, y, z, r = airlocks[0]
DECK = z + .10
way_in = facing((-9.75, y, DECK + .02), (-1, 0, 0), (0, 0, 1))
airlock(bm, way_in, hab, 1.7)
shop = bpy.data.objects["Module_Workshop"]
skin = bmesh.new()
skin.from_mesh(shop.data)
doorway(skin, way_in, 1.7)
away = bmesh.new()                               # the hull where the suit room stands; it hides together with AirlockStub_01
doorway(skin, way_in, 1.7, (-1.62, -.20, -6.20), (1.62, 2.60, .10), away)
skin.to_mesh(shop.data)
skin.free()
stub_ = bpy.data.objects["AirlockStub_01"]
finish(away, "AirlockStub_01_Hull", stub_)
fair = bmesh.new()                               # raised hood over the suit room, where its ceiling stands clear of the round hull
hood = lambda x, d: [Vector((x, y + s * d, z_ - (d if z_ > 3 else 0))) for s, y, z_ in ((-1, y - 1.74, DECK + .9), (-1, y - 1.74, DECK + 2.36), (-1, y - 1.40, DECK + 2.70), (1, y + 1.40, DECK + 2.70), (1, y + 1.74, DECK + 2.36), (1, y + 1.74, DECK + .9))]
loft(fair, [hood(-8.05, .0), hood(-8.12, .10), [Vector((-8.12, y + a, DECK + b)) for a, b in ((-.70, .9), (-.70, 2.38), (-.69, 2.41), (.69, 2.41), (.70, 2.38), (.70, .9))]], lambda i, k: HULL if i else GOLD, caps=False)
loft(fair, [hood(-8.05, .0), hood(-6.1, .0)], lambda i, k: HULL if k != 2 else TERRA, caps=False)
finish(fair, "SuitRoomHood", hab)
BX0, BX1, BA, BB = -11.3, -9.85, -11.5, 12.6
for i in range(12):                              # floor plates: steel, so magnetic boots hold
    a, b = BA + (BB - BA) * i / 12, BA + (BB - BA) * (i + 1) / 12
    block(bm, (BX0, a + .04, DECK - .10), (BX1, b - .04, DECK), TERRA if i == 4 else ALLOY if i % 2 else DARK)
    if i % 3 == 0:
        tube(bm, [(BX0 + .2, a + .5, DECK - .2), (BX1, a + .5, DECK - .2), (-8.6, a + .5, DECK - 1.0)], .11, DARK, 5)
for x in (BX0, BX1):
    block(bm, (x - .05, BA, DECK - .16), (x + .05, BB, DECK - .02), GOLD if x == BX0 else DARK)
for i in range(9):                               # stanchions and handrail on the outer edge
    a = BA + .2 + (BB - BA - .4) * i / 8
    tube(bm, [(BX0, a, DECK - .05), (BX0, a, DECK + 1.05)], .04, GOLD, 4)
    if i < 8:
        b = BA + .2 + (BB - BA - .4) * (i + 1) / 8
        tube(bm, [(BX0, a, DECK + 1.05), (BX0, b, DECK + 1.05)], .045, GOLD, 5)
        grabs.append((Vector((BX0, (a + b) / 2, DECK + 1.05)), Vector((1, 0, 0))))
th = SPOKES[2]                                   # from its aft end a line of handholds follows a longeron to the drive
line = [polar(radius(q) - 1.72, th, q) for q in (13.5, 17, 20.5, 24, 27.5)]
handline(bm, [Vector((BX0, BB - .1, DECK + .2)), *line], -polar(1, th, 0))
finish(bm, "Balcony", hab)
hull_box("Collision_Balcony", (BX0, BA, DECK - .12), (BX1, BB, DECK), hab)

for i, th in enumerate((math.pi / 2, math.pi / 2 + 4 * math.radians(STEP))):      # two docking towers: transfer trunks from the spine out through matching gaps in the bands
    bm = bmesh.new()
    out = Vector((math.cos(th), 0, math.sin(th)))
    up = facing((0, TOWER_Y, 0), out, (0, -1, 0))
    prof = [(1.5, .3), (1.95, .9), (1.95, 2.6), (1.5, 3.1), (1.5, 6.4), (1.42, 6.43), (1.42, 6.57), (1.5, 6.6), (1.5, 11.2), (1.42, 11.23), (1.42, 11.37),
            (1.5, 11.4), (1.5, 16.6), (1.8, 17.1), (1.8, 18.0), (1.3, 18.35)]
    lathe(bm, up, prof, 16, lambda q, k: DARK if q in (4, 5, 6, 8, 9, 10) else (INDIGO if i else TERRA) if q in (3, 13) else HULL)
    collar(bm, up @ Matrix.Translation((0, 0, 18.55)))
    ports.append((up @ Vector((0, 0, 18.85)), out))
    for z in (8.6, 14.4):
        for k in range(4):
            window(bm, up @ Matrix.Rotation(TAU * k / 4, 4, "Z") @ Matrix.Translation((1.48, 0, z)) @ Matrix.Rotation(math.pi / 2, 4, "Y"), .86, .46)
    for k in range(4):
        lathe(bm, up @ Matrix.Rotation(TAU * (k + .5) / 4, 4, "Z") @ Matrix.Translation((1.76, 0, 17.55)) @ Matrix.Rotation(math.pi / 2, 4, "Y"), [(.17, 0), (.15, .12), (.02, .14)], 8, LIGHT)
    rail(bm, up @ Vector((1.06, 1.06, 11.8)), up @ Vector((1.06, 1.06, 16.4)), up.to_3x3() @ Vector((1, 1, 0)))
    finish(bm, f"DockingTower_{i + 1}", hab)

# ---------------------------------------------------------------- reactor and field generator: eight great coils on a core
bm = bmesh.new()
lathe(bm, AFT, [(2.2, 12.9), (3.7, 13.5), (3.7, 14.6), (3.42, 14.9), (3.42, 16.2), (3.6, 16.3), (3.6, 23.7), (3.42, 23.8), (3.42, 25.1), (3.7, 25.4), (3.7, 26.7),
                (2.2, 27.4)], 32, lambda i, k: (GOLD if k % 3 == 0 else ALLOY) if i == 6 else HULL if i in (1, 9) else DARK)
rods, D0, D1, DI, DO = [], 14.0, 26.0, 4.25, 10.5
for k in range(8):
    th = TAU * (k + .5) / 8
    side = Vector((-math.sin(th), 0, math.cos(th)))
    path = []
    for i in range(20):                          # D-shaped winding, straight at the core and bowed outside
        cx, cy = math.cos(TAU * i / 20), math.sin(TAU * i / 20)
        path.append(((DI + DO) / 2 + (DO - DI) / 2 * math.copysign(abs(cx) ** (.55 if cx < 0 else .8), cx),
                     (D0 + D1) / 2 + (D1 - D0) / 2 * math.copysign(abs(cy) ** .7, cy)))
    tone = TERRA if k == 1 else HULL
    loops, n = [], len(path)
    for i, (r, y) in enumerate(path):
        (r0, y0), (r1, y1) = path[i - 1], path[(i + 1) % n]
        d = math.hypot(r1 - r0, y1 - y0)
        nr, ny = (y1 - y0) / d, -(r1 - r0) / d
        loops.append([polar(r + nr * o, th, y + ny * o) + side * w
                      for o, w in ((-.42, -.38), (.30, -.52), (.46, -.36), (.46, .36), (.30, .52), (-.42, .38))])
    loft(bm, loops, lambda i, j: GOLD if j == 2 and i % 5 else ALLOY if i % 5 == 0 else DARK if j == 5 else tone, closed=True)
    for y in (15.6, 20, 24.4):                   # mounts to the core
        tube(bm, [polar(3.3, th, y), polar(DI + .1, th, y)], .32, ALLOY, 6)
    th2, mid = TAU * (k + 1.5) / 8, TAU * (k + 1) / 8
    for y in (D0 + .2, D1 - .2):                 # shear struts, coil to coil
        tube(bm, [polar(6.2, th, y), polar(6.2, th2, y)], .15, DARK, 5)
    for y in (15.4, 24.6):                       # brackets carrying the field emitters
        tube(bm, [polar(9.4, th, y), polar(9.7, mid, y), polar(9.4, th2, y)], .14, ALLOY, 5)
        lathe(bm, Matrix.Translation(polar(9.7, mid, 0)) @ AFT, [(.2, y - .5), (.42, y - .35), (.42, y + .35), (.2, y + .5)], 10, GOLD)
    rods.append(polar(9.7, mid, 20))
finish(bm, "FieldGenerator", root)
pointer("Room_Engine", root, (0, 13.6, -.98), (0, -1, 0))         # where the two separate room files stand
pointer("Room_Medical", hab, (*(lambda c: (c.x, -7.8, c.z - 1.35))(polar(MR, BERTHS[2], 0)),), (0, 1, 0))
drive = empty("Drives", root)
rod_mesh = shared(lambda b: lathe(b, AFT, [(.05, -4.3), (.26, -4.0), (.34, -2.6), (.34, 2.6), (.26, 4.0), (.05, 4.3)], 10, lambda i, k: DRIVE if i == 2 else FIELD), "FieldEmitter")
emitters = []
for i, p in enumerate(rods):
    ob = link(bpy.data.objects.new(f"FieldEmitter_{i + 1}", rod_mesh), drive)
    ob.location = p
    emitters.append(ob)
    pointer(f"FTL_{i + 1:02d}", root, p + Vector((0, 4.6, 0)), (0, 1, 0))

# ---------------------------------------------------------------- propellant spheres, thrust plate, engines
bm = bmesh.new()
PLATE = 35.4
for i, th in enumerate(BERTHS):
    c, r = polar(6.3, th, 31.0), 2.7
    tone = (HULL, HULL, TERRA, HULL, INDIGO)[i]
    lathe(bm, Matrix.Translation(c) @ AFT, [(r * math.sin(math.pi * q / 11) + .02, -r * math.cos(math.pi * q / 11)) for q in range(12)], 14,
          lambda q, k: ALLOY if q == 5 else tone)
    tube(bm, [c + Vector((r * math.cos(a) * 1.02, 0, r * math.sin(a) * 1.02)) for a in [TAU * q / 14 for q in range(14)]], .14, GOLD, 4, closed=True)
    side = Vector((-math.sin(th), 0, math.cos(th)))
    for s in (-1, 1):
        tube(bm, [polar(1.9, th, 31.0) + side * s * .7, c + side * s * 2.0 - polar(1.7, th, 0)], .17, DARK, 5)
        tube(bm, [c + side * s * 1.9 + Vector((0, 1.8, 0)), c + side * s * 2.2 + Vector((0, PLATE - 31.4, 0))], .17, DARK, 5)
    tube(bm, [c + Vector((0, 2.6, 0)), c + Vector((0, 3.4, 0)), polar(4.2, th, PLATE - .6)], .20, GOLD, 6)
finish(bm, "PropellantSpheres", root)

bm = bmesh.new()
lathe(bm, AFT, [(8.2, PLATE - .5), (8.7, PLATE - .3), (8.7, PLATE + .3), (8.2, PLATE + .5)], 30, lambda i, k: HULL if i == 1 and k % 6 else ALLOY)
for rr in (3.9, 7.6):
    tube(bm, [polar(rr, TAU * k / 20, PLATE - .55) for k in range(20)], .22, DARK, 4, closed=True)
for k in range(10):
    th = TAU * k / 10 + SPOKES[0]
    tube(bm, [polar(.6, th, PLATE - .62), polar(8.0, th, PLATE - .62)], .20, DARK, 4)
    if k % 2 == 0:
        tube(bm, [polar(radius(29) - 1.5, th, 29.3), polar(8.0, th, PLATE - .4)], .30, ALLOY, 6)
        tube(bm, [polar(2.3, th, 28.8), polar(5.6, th, PLATE - .5)], .28, ALLOY, 6)
lathe(bm, AFT, [(1.9, 27.3), (2.4, 27.9), (2.4, 29.6), (1.9, 30.1), (1.9, 34.0), (2.6, PLATE - .5)], 16, lambda i, k: HULL if i == 1 else DARK if i == 3 else ALLOY)
glows = []
for i, (r, deg) in enumerate([(2.25, 120 * k + 30) for k in range(3)] + [(6.25, 40 * k + 10) for k in range(9)]):
    throat, mouth = engine(bm, Matrix.Translation(polar(r, math.radians(deg), PLATE + .5)) @ AFT, 1.0, {1: TERRA, 5: TERRA, 9: INDIGO}.get(i, HULL))
    ob = link(bpy.data.objects.new(f"MainGlow_{i + 1:02d}", exhaust), drive)
    ob.location = throat
    glows.append(ob)
    pointer(f"Main_{i + 1:02d}", root, mouth, (0, 1, 0))
finish(bm, "ThrustPlate", root)

# ---------------------------------------------------------------- craft bay: a flared barrel, round at the spine and wide at the mouth
bay = empty("Bay", root)
BY0, BY1 = -43.0, -28.0
OPX, OPZ = 7.1, 3.6                              # half opening: 14.2 m by 7.2 m
W, H = 10.3, 5.6
FLOOR, BSIDES = -OPZ, 32


def oval(w, h, e, y):
    """Superellipse section; e = 2 is round, larger is squarer."""
    out = []
    for k in range(BSIDES):
        a = TAU * (k + .5) / BSIDES
        c, s = math.cos(a), math.sin(a)
        d = (abs(c) ** e + abs(s) ** e) ** (-1 / e)
        out.append(Vector((w * c * d, y, h * s * d)))
    return out


def bay_size(y):
    u = math.sin(math.pi / 2 * min(max((BY1 + .1 - y) / 6.5, 0), 1))
    return 3.2 + (W - 3.2) * u, 3.2 + (H - 3.2) * u, 2 + 3 * u


bm = bmesh.new()
loops, tags, prev = [], [], BY1
stations = [(BY1 + .1, 0, ALLOY)]
for s in (-30.4, -33.0, -36, -39.4):             # outside, stern to bow, with recessed seams
    stations += [((prev + s) / 2, 0, HULL), (s + .08, 0, DARK), (s, .08, DARK), (s - .08, 0, TERRA if s == -39.4 else HULL)]
    prev = s
stations += [(BY0 + .5, 0, ALLOY)]
for y, d, t in stations:
    w, h, e = bay_size(y)
    loops.append(oval(w - d, h - d, e, y))
    tags.append(t)
LIP = BY0 - 1.75                                 # the hull runs on past the doors as an armoured lip
loops += [oval(W, H, 5, LIP + .35), oval(W - .16, H - .16, 5, LIP), oval(W - .34, H - .34, 5, LIP + .12), oval(W - .34, H - .34, 5, BY0), oval(OPX, OPZ, 8, BY0), oval(OPX, OPZ, 8, -30.85), oval(4.9, OPZ, 6, -30.05)]
tags += [HULL, GOLD, ALLOY, DARK, ALLOY, HULL, HULL, HULL]
loft(bm, loops, lambda i, k: HULL if tags[i] == TERRA and abs(math.sin(TAU * (k + .5) / BSIDES)) > .45 else tags[i])


def on_bay(y, z, s):
    """Frame on the bay's side skin."""
    def at(y, z):
        w, h, e = bay_size(y)
        return Vector((s * w * (1 - min(abs(z) / h, .99) ** e) ** (1 / e), y, z))
    along, rise = at(y - .1, z) - at(y + .1, z), at(y, z + .1) - at(y, z - .1)
    n = along.cross(rise)
    if n.x * s < 0:
        n.negate()
    return facing(at(y, z), n, (0, 0, 1))


pods = []
for s in (-1, 1):                                # side hatches, windows, rails, flush roof radiators
    hatch(bm, on_bay(-34.5, 0, s))
    for y in (-38.4, -37.4):
        window(bm, on_bay(y, 1.0, s), .5, .86)
    handline(bm, [on_bay(-39.0, z, s).translation for z in (4.2, 2.6, 1.0, -.6, -2.2, -3.8)], (s, 0, 0))      # down the flank to the chin sensor and tubes
    for z in (1.62, -1.62):                      # lifeboat silos: twelve places each, launching straight out ahead of the bands
        c = Vector((s * 10.28, -41.55, z))
        m = facing(c, (s, 0, 0), (0, 0, 1))
        lathe(bm, m, [(1.62, -.4), (1.62, .10), (1.50, .20), (1.36, .20), (1.36, -.2), (.02, -.2)], 20, lambda i, k: DARK if i > 2 else GOLD if i == 2 else ALLOY)
        b = bmesh.new()
        lathe(b, Matrix(), [(.70, -2.75), (1.22, -2.5), (1.30, -2.0), (1.30, -.55), (1.24, -.5), (1.24, -.35), (1.30, -.3), (1.30, .02), (1.12, .22), (.70, .34), (.68, .30), (.02, .34)], 14,
              lambda i, k: (ALLOY, ALLOY, HULL, DARK, DARK, DARK, HULL, TERRA if k % 6 else HULL, TERRA if k % 6 else HULL, GOLD, HULL)[i])
        box(b, Matrix.Translation((0, .12, .36)), (.34, .34, .08), GLASS)
        box(b, Matrix.Translation((0, -.28, .38)), (.62, .08, .08), GOLD)
        n = len(pods) + 1
        ob = finish(b, f"Lifeboat_{n}", bay, c, m.to_euler())
        pods.append(ob)
        hull(f"Collision_Lifeboat_{n}", [Vector((1.3 * math.cos(TAU * q / 10), 1.3 * math.sin(TAU * q / 10), h)) for q in range(10) for h in (-2.7, .3)], ob)
        pointer(f"Escape_{n:02d}", bay, c + Vector((s * .36, 0, 0)), (s, 0, 0))
    for q in range(3):
        x = s * (1.75 + q * .95)                 # pale rounded coolant vessels lying along the roof, warm at their collars
        lathe(bm, Matrix.Translation((x, 0, H + .02 - q * .02)) @ AFT, [(.05, -42.3), (.22, -42.2), (.34, -41.9), (.34, -40.6), (.39, -40.6), (.39, -40.35), (.34, -40.35), (.34, -38.6), (.39, -38.6), (.39, -38.35), (.34, -38.35), (.34, -37.1), (.22, -36.8), (.05, -36.7)], 14,
              lambda i, k: DRIVE if i in (4, 8) else (TERRA if q == 1 and s > 0 else HULL))
for th in SPOKES:
    v = polar(1, th, 0)
    for y, r in ((-34, .32), (-31.2, .16)):
        w, h, e = bay_size(y)
        k = ((abs(v.x) / w) ** e + (abs(v.z) / h) ** e) ** (-1 / e) - .15
        tube(bm, [polar(k, th, y), polar(radius(-34) - 1.55, th, -34)], r, ALLOY if r > .2 else DARK, 6)
tube(bm, [(0, -28.4, 0), (0, -27.2, 0)], 2.7, HULL, 16)
airlock(bm, facing((6.7, -33.45, 5.64), (0, -1, 0), (0, 0, 1)), bay, 1.7, -1)  # deckhouse on the roof, long enough for a suit room
house = lambda k, y: [Vector((6.7 + x * k, y, 6.85 + z * k)) for x, z in ((1.25, -1.5), (1.72, -1.1), (1.72, .55), (1.45, 1.10), (.85, 1.40), (-.85, 1.40), (-1.45, 1.10), (-1.72, .55), (-1.72, -1.1), (-1.25, -1.5))]
loft(bm, [house(k, y) for k, y in ((.80, -32.9), (1, -32.3), (1, -30.7), (.97, -30.65), (.97, -30.5), (1, -30.45), (1, -27.9), (.86, -27.3), (.60, -27.1))], lambda i, k: DARK if i in (2, 3, 4) else TERRA if i == 5 and 2 <= k <= 6 else ALLOY if i in (0, 7) else HULL)
for y in (-31.2, -28.8):
    tube(bm, [(6.7, y, 5.26), (4.0, y - .8, 3.0)], .26, ALLOY, 6)
for i in range(5):                               # marked walkway: from the deckhouse forward along the port side of the roof to the tractor projector
    block(bm, (6.15, -39.75 + i * 1.15, H - .22), (7.25, -38.80 + i * 1.15, H - .02), HULL)
    for e in range(5):                           # ribbed grip
        block(bm, (6.25, -39.68 + i * 1.15 + e * .19, H - .03), (7.15, -39.62 + i * 1.15 + e * .19, H + .03), HULL)
    for s in (-1, 1):
        block(bm, (6.7 + s * .72 - .05, -39.75 + i * 1.15, H - .22), (6.7 + s * .72 + .05, -38.80 + i * 1.15, H + .03), TERRA if i == 2 else HULL)
block(bm, (5.9, -34.8, H - .22), (7.5, -33.75, H + .04), HULL)
handline(bm, [Vector((5.35, y, H - .04)) for y in (-35.2, -37.4, -39.6, -41.6)], (0, 0, 1))
handline(bm, [Vector((x, -42.4, H - .06)) for x in (-7.6, -6.0, -4.2)], (0, 0, 1))
doorway(bm, facing((6.7, -33.45, 5.64), (0, -1, 0), (0, 0, 1)), 1.7)
finish(bm, "BayHull", bay)
for part, lo, hi in (("Floor", (4.98, -33.4, 5.3), (8.42, -27.1, 5.62)), ("Roof", (4.98, -33.1, 8.12), (8.42, -27.1, 8.26)), ("Stbd", (4.98, -33.1, 5.62), (5.10, -27.1, 8.12)),
                     ("Port", (8.30, -33.1, 5.62), (8.42, -27.1, 8.12)), ("Aft", (5.10, -27.32, 5.62), (8.30, -27.1, 8.12)),
                     ("FrontStbd", (5.10, -33.4, 5.62), (6.05, -31.8, 8.12)), ("FrontPort", (7.35, -33.4, 5.62), (8.30, -31.8, 8.12))):
    hull_box(f"Collision_Deckhouse_{part}", lo, hi, bay)   # hollow, so the suit room can be entered

bm = bmesh.new()                                 # inside the bay: a working room around a clear landing pad
back = -30.05
block(bm, (-5.6, BY0 + .3, FLOOR - .02), (5.6, back - .8, FLOOR + .06), DARK)
PAD = -36.37
for s in (-1, 1):                                # pad outline, taxi line, threshold hazard bars
    block(bm, (s * 3.75 - .07, PAD - 4.7, FLOOR), (s * 3.75 + .07, PAD + 4.7, FLOOR + .085), GOLD)
    block(bm, (-3.82, PAD + s * 4.7 - .07, FLOOR), (3.82, PAD + s * 4.7 + .07, FLOOR + .085), GOLD)
block(bm, (-.06, BY0 + .5, FLOOR), (.06, PAD + 3.6, FLOOR + .085), LIGHT)
for i in range(9):
    block(bm, (-5.2 + i * 1.3 - .4, BY0 + .45, FLOOR), (-5.2 + i * 1.3 + .4, BY0 + .75, FLOOR + .085), TERRA)
for s in (-1, 1):
    for i in range(5):                           # frames and light strips
        y = -42.2 + i * 2.35
        block(bm, (s * 6.85, y - .15, -2.9), (s * 7.12, y + .15, 2.9), ALLOY)
        if i < 4:
            block(bm, (s * 6.92 - .10, y + .45, 1.9), (s * 6.92 + .10, y + 1.9, 2.2), LIGHT)
            for x in (1.7, 5.2):
                block(bm, (s * x - .20, y + .45, OPZ - .07), (s * x + .20, y + 1.9, OPZ - .01), LIGHT)
    block(bm, (s * 3.4 - .12, BY0 + .6, OPZ - .24), (s * 3.4 + .12, back - .7, OPZ - .02), DARK)            # crane rails
block(bm, (-3.55, -31.4, OPZ - .38), (3.55, -31.0, OPZ - .22), TERRA)                                       # travelling gantry, parked aft
lathe(bm, Matrix.Translation((-1.2, -31.2, OPZ - .46)), [(.10, -.12), (.26, -.05), (.26, .18), (.16, .24)], 12, HULL)
hatch(bm, facing((-1.7, back, FLOOR + 1.35), (0, -1, 0), (0, 0, 1)))                                        # crew door aft
hatch(bm, facing((-7.05, -33.9 - .1, FLOOR + 1.35), (1, 0, 0), (0, 0, 1)))                                  # crew door to starboard
loft(bm, [[Vector((x, y, z)) for y, z in ((back + .1, .30), (back - .12, .38), (back - .12, 2.72), (back + .1, 2.85))] for x in (.6, 4.55)], HULL)   # control room, set into the back wall
gx = facing((2.575, back - .13, 1.62), (0, -1, 0), (0, 0, 1))
for i in range(3):
    window(bm, gx @ Matrix.Translation(((i - 1) * 1.2, 0, 0)), 1.0, .95, True, .12, .09, DARK)
block(bm, (.55, back - .22, .22), (4.6, back, .38), INDIGO)
for i in range(9):                               # ladder to the control room
    block(bm, (4.62, back - .20, FLOOR + .3 + i * .42), (5.08, back - .14, FLOOR + .36 + i * .42), GOLD)
for x in (4.62, 5.08):
    tube(bm, [(x, back - .17, FLOOR), (x, back - .17, .6)], .035, GOLD, 5)
for i, (y, tone) in enumerate(((-41.4, HULL), (-40.5, TERRA), (-39.6, HULL))):                               # port side: relief canisters in a rack
    for z in (-3.05, -2.2):
        lathe(bm, Matrix.Translation((6.25, y, z)) @ Matrix.Rotation(math.pi / 2, 4, "Y"), [(.2, -.62), (.38, -.52), (.38, .4), (.2, .5)], 10, tone if z < -3 else HULL if i == 1 else INDIGO)
for y in (-41.9, -39.1):
    block(bm, (5.7, y - .05, FLOOR), (6.85, y + .05, -1.7), DARK)
block(bm, (5.7, -41.95, -2.68), (6.85, -39.05, -2.60), DARK)
block(bm, (5.95, -37.9, FLOOR), (6.85, -35.4, FLOOR + .95), ALLOY)                                            # workbench with tool wall
block(bm, (5.85, -38.0, FLOOR + .95), (6.85, -35.3, FLOOR + 1.03), TERRA)
for i in range(5):
    block(bm, (6.78, -37.7 + i * .48, -1.9), (6.86, -37.5 + i * .48, -1.3 + .12 * (i % 3)), GOLD if i % 2 else DARK)
lathe(bm, Matrix.Translation((-6.45, -40.4, -1.7)) @ Matrix.Rotation(math.pi / 2, 4, "Y"), [(.55, -.2), (.62, -.16), (.40, -.10), (.40, .10), (.62, .16), (.55, .2)], 16,
      lambda i, k: DARK if i in (1, 2, 3) else TERRA)                                                         # fuelling reel
tube(bm, [(-6.45, -40.4, -2.1), (-6.3, -40.1, -3.3), (-5.6, -39.4, -3.48), (-5.3, -38.4, -3.48)], .07, GOLD, 6)
for y in (-38.6, -37.7):                         # suit lockers
    block(bm, (-6.9, y, FLOOR), (-6.25, y + .82, FLOOR + 2.2), INDIGO if y < -38 else HULL)
    block(bm, (-6.27, y + .12, FLOOR + 1.3), (-6.20, y + .70, FLOOR + 1.9), GLASS)
lathe(bm, Matrix.Translation((-6.2, -36.2, FLOOR)), [(.42, 0), (.45, .1), (.45, 1.1), (.3, 1.3)], 12, HULL)
finish(bm, "BayInterior", bay)

# ---- force field: holds the air in while the doors stand open; its emitter frame lines the mouth
FY = BY0 + .22
bm = bmesh.new()
ring = [oval(OPX + a, OPZ + a, 8, FY + b) for a, b in ((.02, -.16), (-.16, -.12), (-.16, .12), (.02, .16))]
loft(bm, [list(q) for q in zip(*ring)], lambda i, k: DARK if k != 1 else DRIVE if i % 2 else INDIGO, closed=True)
finish(bm, "BayFieldFrame", bay)
gy, gx = np.meshgrid(np.linspace(-1, 1, 256), np.linspace(-1, 1, 512), indexing="ij")
edge = 1 - (np.abs(gx) ** 8 + np.abs(gy) ** 8) ** (1 / 8)
body, thread = flames(256, 512, 5, 9, .5)
FORCE = energy("Force field", energy_image("force_field", .020 + .035 * body + .065 * thread + .55 * np.exp(-np.clip(edge, 0, 1) / .035), (1.0, .36, .07), (1.0, .60, .24)), 1.2)
bm = bmesh.new()
uv = bm.loops.layers.uv.new("UVMap")
rim_ = [Vector((p.x, 0, p.z)) for p in oval(OPX - .12, OPZ - .12, 8, 0)]
mid_ = bm.verts.new((0, 0, 0))
rv = [bm.verts.new(p) for p in rim_]
for a, b in zip(rv, rv[1:] + rv[:1]):
    f = bm.faces.new((mid_, b, a))
    f.material_index = FORCE
    for lp in f.loops:
        lp[uv].uv = (lp.vert.co.x / OPX / 2 + .5, lp.vert.co.z / OPZ / 2 + .5)
finish(bm, "BayField_01", bay, (0, FY, 0))

bm = bmesh.new()                                 # door track across the bay face
for s in (-1, 1):
    for y0_, y1_, half, z, t in ((-1.22, .02, 8.7, .15, DARK), (-1.26, -1.17, 7.6, .06, GOLD)):
        block(bm, (-half, BY0 + y0_, s * 3.95 - z), (half, BY0 + y1_, s * 3.95 + z), t)
    for t in (-1, 1):                            # approach lamps
        lathe(bm, Matrix.Translation((t * 6.2, BY0 + .3, s * 4.45)) @ Matrix.Rotation(math.pi / 2, 4, "X"), [(.32, 0), (.32, .75), (.25, .75), (.23, .66)], 12, lambda i, k: ALLOY if i < 2 else LIGHT)
finish(bm, "BayDoorTrack", bay)

doors, PW, SP, PARK_X = [], 1.86, 1.75, 8.06
for s, label in ((-1, "Stbd"), (1, "Port")):
    for i in range(4):                           # four overlapping armoured leaves a side, nesting when open
        b = bmesh.new()
        block(b, (-PW / 2, -.09, -3.78), (PW / 2, .09, 3.78), (HULL, TERRA, HULL, HULL)[i])
        for z in (-2.6, 0, 2.6):
            block(b, (-PW / 2 + .1, -.12, z - .10), (PW / 2 - .1, .11, z + .10), ALLOY)
        for e in (-1, 1):
            x = e * (PW / 2 - .07)
            block(b, (x - .07, -.115, -3.78), (x + .07, .105, 3.78), GOLD if i == 0 and e == -s else DARK)
        shut = Vector((s * (PW / 2 + i * SP), BY0 - 1.04 + i * .27, 0))
        ob = finish(b, f"BayDoor_{label}_{i + 1}", bay, shut)
        doors.append((ob, shut, PARK_X * s))
        hull_box(f"Collision_BayDoor_{label}_{i + 1}", (-PW / 2, -.12, -3.78), (PW / 2, .12, 3.78), ob)

# ---------------------------------------------------------------- torpedo tubes and tractor emitter around the bay mouth
tube_doors = []
bm = bmesh.new()
for i, s in enumerate((-1, 1)):                  # tubes slung under the bay, one of them a visible rebuild
    c = Vector((s * 5.0, 0, -H - .32))
    lathe(bm, Matrix.Translation((c.x, LIP - .1, c.z)) @ AFT, [(.50, 0), (.80, 0), (.86, .15), (.86, 2.2), (.92, 2.2), (.92, 2.7), (.86, 2.7), (.86, 7.0), (.5, 8.2), (.1, 8.4)], 18,
          lambda q, k: DARK if q < 1 else GOLD if q in (3, 4, 5) else (TERRA if s > 0 else HULL) if q == 6 else HULL if q < 7 else ALLOY)
    lathe(bm, Matrix.Translation((c.x, LIP - .12, c.z)) @ AFT, [(.50, -.02), (.50, .1), (.02, .1)], 18, DARK)
    for y in (-40.6, -37.4):                     # saddles up into the bay hull
        block(bm, (c.x - .35, y - .3, -H - .1), (c.x + .35, y + .3, -H + .7), ALLOY)
    pointer(f"Launcher_{i + 1:02d}", root, (c.x, LIP - .3, c.z), (0, -1, 0))
    b = bmesh.new()                              # muzzle door, hinged at its outer edge
    lathe(b, Matrix.Translation((-s * .74, -.04, 0)) @ AFT, [(.05, -.10), (.60, -.08), (.72, 0), (.72, .03)], 18, lambda q, k: TERRA if q == 0 else HULL)
    tube_doors.append((finish(b, f"TubeDoor_{i + 1}", root, (c.x + s * .74, LIP - .16, c.z)), s))
m = Matrix.Translation((6.7, BY0 + 1.1, H + .68))     # on the port side of the roof, clear of the view from the helm @ Matrix.Rotation(math.radians(90 - 5), 4, "X")
lathe(bm, m, [(.5, -1.6), (1.0, -1.1), (1.15, -.2), (1.15, .5), (1.0, .6), (.86, .3), (.62, .02), (.60, .10), (.40, .10), (.30, .22), (.02, .26)], 24,
      lambda i, k: (HULL, HULL, INDIGO, ALLOY, GOLD, DARK, FIELD, DARK, DRIVE, DRIVE)[i])
for s in (-1, 1):                                # yoke
    block(bm, (6.7 + s * 1.2 - .15, BY0 + .7, H - .60), (6.7 + s * 1.2 + .15, BY0 + 1.5, H + .93), ALLOY)
finish(bm, "TubesAndTractor", root)
pointer("Tractor_01", root, m @ Vector((0, 0, .6)), m.to_3x3() @ Vector((0, 0, 1)))

# ---------------------------------------------------------------- outboard equipment: each item has its own gap between band ends
bm = bmesh.new()


def outrigger(q, y, r, mat=ALLOY):
    """Post from an end ring out between two band tips; returns its head position and outward direction."""
    n, dy = gap_dir(q), (1 if y > 0 else -1)
    ring = radius(y) - 1.35
    top = n * r + Vector((0, y + dy * 1.6, 0))
    tube(bm, [n * ring + Vector((0, y + dy * .3, 0)), n * (ring + .1) + Vector((0, y + dy * 1.3, 0)), top], .30, mat, 8)
    return top, n


for y, nozzles in ((-34, (0, 2, 3)), (29, (0, 1, 2))):
    for q in (.5, 6.5, 2.5, 4.5):                # thruster pods, two above and two below
        top, n = outrigger(q, y, 14.3)
        thrusters(bm, facing(top, n), 1.3, nozzles)
turrets, beacons = [], []
for i, (q, y) in enumerate(((1.5, -34), (5.5, -34), (1.5, 29), (5.5, 29))):       # beam projectors on both flanks, bow and stern
    top, n = outrigger(q, y, 14.2, HULL)
    dy = 1 if y > 0 else -1
    m = facing(top, n, (0, dy, 0))
    lathe(bm, m, [(.55, -.3), (1.05, -.1), (1.05, .30), (.80, .36), (.78, .1)], 16, lambda k, j: DARK if k == 3 else ALLOY)
    b = bmesh.new()                              # head: lamp-like housing with one lens, barrel along local +Y, rebuilt with mismatched plates
    lathe(b, Matrix(), [(.55, -.95), (.74, .05), (1.0, .14), (.95, .58), (.60, .92), (.05, 1.0)], 12, lambda k, j: TERRA if k == 2 and j % 8 < 3 else GOLD if k == 1 else HULL)
    lathe(b, Matrix.Translation((0, .55, .52)) @ AFT, [(.44, 0), (.44, .7), (.34, .8), (.34, 1.5), (.42, 1.55), (.42, 1.95), (.33, 1.95), (.30, 1.80), (.02, 1.84)], 12,
          lambda k, j: (DARK, DARK, ALLOY, GOLD, HULL, FIELD, DARK, DRIVE)[k])
    for a in range(4):                           # lens cooling bars
        o = Vector((.38 * math.cos(TAU * a / 4 + .8), 0, .52 + .38 * math.sin(TAU * a / 4 + .8)))
        tube(b, [o + Vector((0, 1.25, 0)), o + Vector((0, 2.2, 0))], .045, ALLOY, 5)
    head = finish(b, f"BeamProjector_{i + 1}", root, m @ Vector((0, 0, .15)), m.to_euler())
    turrets.append((head, n))
    pointer(f"Muzzle_{i + 1:02d}", head, (0, 2.55, .52), (0, 1, 0))
    p = n * (radius(y) - .9) + Vector((0, y + dy * 1.75, 0))
    ob = link(bpy.data.objects.new(f"RunningLight_{len(beacons) + 1}", beacon_meshes[0 if n.x > 0 else 1]), root)
    ob.location, ob.rotation_euler = p, facing(p, (0, dy, 0), n).to_euler()
    beacons.append(ob)
top, n = outrigger(3.5, 29, 12.6)
ob = link(bpy.data.objects.new("RunningLight_5", beacon_meshes[2]), root)
ob.location, ob.rotation_euler = top, facing(top, n).to_euler()
beacons.append(ob)
n = Vector((0, 0, -1))
mast = n * 13.9 + Vector((0, -36.0, 0))
tube(bm, [n * (radius(-34) - 1.35) + Vector((0, -34.3, 0)), n * (radius(-34) - .9) + Vector((0, -36.0, 0)), mast], .22, ALLOY, 8)
for x, ln in ((-1.6, 3.4), (1.6, 2.6)):          # whip antennas beside the dish mast
    q = Vector((x, -34.3, -radius(-34) + 1.35))
    tube(bm, [q, q + Vector((x * .2, -.9, -.4)), q + Vector((x * .9, -2.2, -ln))], [.14, .11, .035], ALLOY, 6)
sens = Vector((0, -38.6, -H - .05))              # chin sensor mount
lathe(bm, facing(sens, (0, 0, -1)), [(1.5, -.1), (1.5, .4), (1.2, .6)], 16, ALLOY)
finish(bm, "RingEquipment", root)

bm = bmesh.new()                                 # steerable high-gain dish, facing forward
lathe(bm, Matrix(), [(.32, -.1), (.32, .5)], 10, DARK)
tilt = Matrix.Translation((0, 0, .8)) @ Matrix.Rotation(math.radians(-68), 4, "X")
lathe(bm, tilt, [(.35, -.45), (.5, -.1), (1.3, .18), (2.0, .62), (2.05, .70), (1.95, .70), (1.25, .30), (.2, .10)], 24, lambda i, k: HULL if i < 4 else ALLOY)
for k in range(3):
    a = TAU * k / 3
    tube(bm, [tilt @ Vector((1.7 * math.cos(a), 1.7 * math.sin(a), .5)), tilt @ Vector((0, 0, 1.75))], .045, DARK, 4)
lathe(bm, tilt, [(.12, 1.6), (.22, 1.75), (.22, 1.95), (.1, 2.05)], 8, GOLD)
dish = finish(bm, "HighGainDish", root, mast, facing(mast, n, (0, -1, 0)).to_euler())
bm = bmesh.new()                                 # rotating survey sensor
lathe(bm, Matrix(), [(1.05, 0), (1.1, .5), (.8, .95), (.2, 1.05)], 16, HULL)
for a, w, t in ((math.pi / 2, .42, GLASS), (-math.pi / 2, .26, GOLD)):
    lathe(bm, Matrix.Rotation(a, 4, "Z") @ Matrix.Translation((.9, 0, .5)) @ Matrix.Rotation(math.pi / 2, 4, "Y"), [(w + .08, 0), (w + .08, .28), (w, .28), (w, .2)], 12,
          lambda i, k: DARK if i < 2 else t)
sensor = finish(bm, "SurveySensor", root, sens + Vector((0, 0, -.6)), (math.pi, 0, 0))

for i, (p, d) in enumerate(jets):
    pointer(f"RCS_{i + 1:02d}", root, p, d)
for i, (p, d) in enumerate(ports):
    pointer(f"Port_{i + 1:02d}", root, p, d, (0, -1, 0) if abs(d.z) > .9 else (0, 0, 1))
for i, (p, d) in enumerate(grabs):
    pointer(f"Grab_{i + 1:02d}", root, p, d, (0, 1, 0) if abs(d.z) > .7 else (0, 0, 1)).empty_display_size = .2
jets.clear()

# ================================================================ companion craft: Carried Ember
craft = empty("CarriedEmber")
CO = Vector((0, -.95, .35))                      # brings the craft's bounding centre to its origin
HX, HZ = 2.75, 2.42                              # half width and height of the carrying bands
bm = bmesh.new()
cab = Matrix.Translation(Vector((0, -1.2, 0)) + CO)
CR, SIDES = 2.3, 32
prof = [(.9, -1.95), (1.75, -1.85), (2.12, -1.55), (CR, -1.15), (CR, -.42), (CR - .05, -.40), (CR - .05, -.32), (CR, -.30), (CR, .18), (CR - .16, .24),
        (CR - .26, 1.00), (CR - .20, 1.06), (CR - .22, 1.30), (1.75, 1.72), (1.25, 1.92)]


def cab_mat(i, k):
    d = abs(((k + .5) / SIDES * 360 - 270 + 180) % 360 - 180)
    if i == 9 and d < 74:
        return GLASS
    if i in (4, 5, 6):
        return DARK
    if i == 7:
        return TERRA
    if i in (8, 9, 10):
        return DARK if d < 80 else HULL
    return ALLOY if i in (0, 1, 13) else HULL


lathe(bm, cab, prof, SIDES, cab_mat)
for q in range(-3, 4):                           # cockpit mullions
    a = math.radians(270 + q * 24)
    tube(bm, [cab @ Vector((math.cos(a) * r, math.sin(a) * r, z)) for r, z in ((CR - .13, .2), (CR - .22, 1.02))], .055, HULL, 4)
for a in (20, -22, 212):                         # cabin side windows
    n = Vector((math.cos(math.radians(a)), math.sin(math.radians(a)), 0))
    window(bm, facing(cab @ (n * (CR - .22) + Vector((0, 0, .62))), n, (0, 0, 1)), .4, .55, frame=.09)
collar(bm, cab @ Matrix.Translation((0, 0, 2.05)))
hm = facing(cab @ Vector((-CR + .02, 0, -.10)), (-1, 0, 0), (0, 0, 1))     # hatch frame with the lit airlock behind the door
doorway(bm, hm, 0, (-.57, -1.02, -.86), (.57, 1.02, .30))
hr = lambda w, h, z: [hm @ Vector((x, y, z)) for x, y in ((w, -h + .1), (w, h - .1), (w - .1, h), (-w + .1, h), (-w, h - .1), (-w, -h + .1), (-w + .1, -h), (w - .1, -h))]
loft(bm, [hr(.68, 1.13, -.12), hr(.68, 1.13, .08), hr(.57, 1.02, .08), hr(.57, 1.02, -.80)], lambda i, k: GOLD if i < 2 else DARK if k in (6,) else HULL, caps=False)          # frame and a shallow entry with floor, walls and ceiling
bm.faces.new([bm.verts.new(p) for p in hr(.57, 1.02, -.80)]).material_index = ALLOY
for e in range(4):                               # floor treads
    box(bm, hm @ Matrix.Translation((0, -1.005, -.12 - e * .17)), (.96, .03, .05), ALLOY)
box(bm, hm @ Matrix.Translation((0, -.04, -.78)), (.84, 1.80, .06), TERRA)                               # inner door with its port, bar and frame
box(bm, hm @ Matrix.Translation((0, -.04, -.79)), (.94, 1.90, .04), GOLD)
box(bm, hm @ Matrix.Translation((0, .42, -.74)), (.30, .30, .04), DARK)
box(bm, hm @ Matrix.Translation((0, .42, -.725)), (.22, .22, .04), LIGHT)
box(bm, hm @ Matrix.Translation((0, -.12, -.72)), (.50, .06, .06), GOLD)
box(bm, hm @ Matrix.Translation((0, .985, -.40)), (.60, .04, .12), LIGHT)
for s in (-1, 1):
    tube(bm, [hm @ Vector((s * .56, -.35, -.40)), hm @ Vector((s * .50, -.35, -.40)), hm @ Vector((s * .50, .35, -.40)), hm @ Vector((s * .56, .35, -.40))], .022, GOLD, 6)

HOOPS, HN = [-2.68, .42], 30
hoop = lambda a, y, u=0: Vector(((HX + u) * math.cos(a), y + CO.y, (HZ + u) * math.sin(a) + CO.z))
for y in HOOPS:                                  # carrying bands: open at the top, faced with radiator panel
    loops = [[hoop(math.radians(-218 + 256 * i / HN), y + dy, u) for dy, u in ((-.45, 0), (-.45, .12), (-.33, .17), (.33, .17), (.45, .12), (.45, 0))]
             for i in range(HN + 1)]
    loft(bm, loops, lambda i, k: (GOLD if i == 12 and y > 0 else TERRA if i < 5 or i > HN - 6 else HULL if i % 6 else ALLOY)
         if k == 2 else ALLOY if k in (1, 3) else DARK)
    for deg in (-200, -160, -115, -65, -20, 20):
        a = math.radians(deg)
        q = cab @ (Vector((1.98 * math.cos(a), -.85, 1.55 * math.sin(a))) if y < 0 else Vector((1.75 * math.cos(a), 1.0, 1.5 * math.sin(a))))
        tube(bm, [hoop(a, y), q], .09, ALLOY, 6)
    for deg in (32, 148, 212, -32):              # thruster pods, upper and lower on both sides
        a = math.radians(deg)
        thrusters(bm, facing(hoop(a, y, .16), Vector((math.cos(a) / HX, 0, math.sin(a) / HZ))), .44, (0, 2, 3) if y < 0 else (0, 1, 2))
for s in (-1, 1):                                # head lamps under the cockpit, grab rails by the hatch
    p = Vector((s * .95, -3.40, -.72)) + CO
    lathe(bm, Matrix.Translation(p) @ Matrix.Rotation(math.pi / 2, 4, "X"), [(.24, -.3), (.24, .10), (.19, .10), (.17, .04)], 12, lambda i, k: DARK if i < 2 else LIGHT)
    rail(bm, cab @ Vector((-CR * .92, s * .92, -1.0)), cab @ Vector((-CR * .92, s * .92, .1)), (-1, s * .4, 0), .2)

Y = lambda y: y + CO.y
z0 = CO.z
lathe(bm, Matrix.Translation((0, 0, z0)) @ AFT, [(1.55, Y(.5)), (1.62, Y(.95)), (1.55, Y(1.0)), (1.55, Y(1.1)), (1.62, Y(1.15)), (1.5, Y(1.5)), (.6, Y(1.62))], 20,
      lambda i, k: DARK if i in (1, 2, 3) else ALLOY if i == 5 else HULL)      # service section
tube(bm, [(0, Y(1.4), z0), (0, Y(3.4), z0)], .42, ALLOY, 10)
for sx in (-1, 1):
    for sz in (-1, 1):                           # propellant spheres in a strut frame
        c, r = Vector((sx * 1.02, Y(2.45), z0 + sz * .98)), .78
        tone = GOLD if sx > 0 and sz > 0 else HULL
        lathe(bm, Matrix.Translation(c) @ AFT, [(r * math.sin(math.pi * q / 10) + .01, -r * math.cos(math.pi * q / 10)) for q in range(11)], 16,
              lambda i, k: ALLOY if i in (4, 5) else tone)
        tube(bm, [(sx * 1.15, Y(1.45), z0 + sz * .1), (sx * 1.9, Y(2.45), z0), (sx * 1.5, Y(3.35), z0)], .07, DARK, 5)
    tube(bm, [(0, Y(1.45), z0 + sx * 1.1), (0, Y(2.45), z0 + sx * 1.85), (0, Y(3.35), z0 + sx * 1.5)], .07, DARK, 5)
lathe(bm, Matrix.Translation((0, 0, z0)) @ AFT, [(1.80, Y(3.3)), (1.95, Y(3.38)), (1.95, Y(3.55)), (1.80, Y(3.63))], 16, lambda i, k: HULL if i == 1 else ALLOY)
ember_glows = []
for i, (r, deg) in enumerate([(0, 0)] + [(1.27, 72 * k + 90) for k in range(5)]):
    throat, mouth = engine(bm, Matrix.Translation(polar(r, math.radians(deg), Y(3.62)) + Vector((0, 0, z0))) @ AFT, .375, TERRA if i == 2 else HULL)
    ob = link(bpy.data.objects.new(f"Ember_MainGlow_{i + 1}", exhaust), craft)
    ob.location = throat
    ember_glows.append(ob)
    pointer(f"Main_{i + 1:02d}", craft, mouth, (0, 1, 0)).empty_display_size = .3
for i, (p, d) in enumerate(jets):
    pointer(f"RCS_{i + 1:02d}", craft, p, d).empty_display_size = .3
for i, (x, y, z, c) in enumerate(((HX + .16, HOOPS[1] + .5, 0, 0), (-HX - .16, HOOPS[1] + .5, 0, 1))):
    ob = link(bpy.data.objects.new(f"Ember_RunningLight_{i + 1}", beacon_meshes[c]), craft)
    ob.location, ob.scale = Vector((x, y - .5, z)) + CO, (.5,) * 3
    ob.rotation_euler = facing((0, 0, 0), (x, 0, 0)).to_euler()

b = bmesh.new()                                  # hatch door: hinged on its aft edge
box(b, Matrix.Translation((0, -.60, 0)), (.12, 1.18, 2.06), HULL)
box(b, Matrix.Translation((-.05, -.60, 0)), (.08, .96, 1.84), ALLOY)
box(b, Matrix.Translation((-.07, -.60, .52)), (.09, .34, .34), GLASS)
box(b, Matrix.Translation((-.12, -.60, -.25)), (.08, .60, .07), GOLD)
for z in (-.7, .7):
    tube(b, [(0, .02, z - .16), (0, .02, z + .16)], .075, GOLD, 6)
door = finish(b, "Ember_Hatch", craft, Vector((-CR - .16, -.60, -.10)) + CO)
hull_box("Collision_Ember_Hatch", (-.15, -1.19, -1.03), (.06, 0, 1.03), door)

legs, FX = [], 1.40
for y, fold, tag in ((HOOPS[0], 1, "Fwd"), (HOOPS[1], -1, "Aft")):           # forward legs fold aft, aft legs fold forward
    for s, side in ((-1, "Stbd"), (1, "Port")):
        b = bmesh.new()
        tube(b, [(-.22, 0, 0), (.22, 0, 0)], .13, GOLD, 8)
        tube(b, [(0, 0, 0), (0, 0, -.42)], .11, ALLOY, 8)
        tube(b, [(0, 0, -.38), (0, 0, -.62)], .075, GOLD, 8)
        lathe(b, Matrix.Translation((0, 0, -.72)), [(.36, 0), (.36, .06), (.14, .14)], 12, DARK)
        p = Vector((s * FX, y, -HZ * math.cos(math.asin(FX / HX)) - .40)) + CO
        legs.append((finish(b, f"Ember_Leg_{tag}_{side}", craft, p), fold))
        for d in (-.17, .17):                    # lugs, fixed to the band
            block(bm, (p.x + d - .04, p.y - .13, p.z - .10), (p.x + d + .04, p.y + .13, p.z + .55), DARK)
FOOT = legs[0][0].location.z - .72
finish(bm, "Ember_Hull", craft)
pointer("Port_01", craft, cab @ Vector((0, 0, 2.35)), (0, 0, 1), (0, -1, 0))
gear_y = sum(HOOPS) / 2 + CO.y
pointer("Port_02_Gear", craft, (0, gear_y, FOOT), (0, -1, 0))
hull("Collision_Ember_Cabin", [cab @ Vector((r * math.cos(TAU * k / 12), r * math.sin(TAU * k / 12), z)) for k in range(12) for r, z in ((1.9, -1.95), (2.4, -1.1), (2.4, .3), (1.3, 2.4))], craft)
for i, y in enumerate(HOOPS):
    hull(f"Collision_Ember_Band_{i + 1}", [hoop(math.radians(a), y + dy, .4) for a in range(-212, 34, 20) for dy in (-.45, .45)], craft)
hull("Collision_Ember_Drive", [polar(2.05, TAU * k / 10, y) + Vector((0, 0, z0)) for k in range(10) for y in (Y(.6), Y(5.8))], craft)

# ---------------------------------------------------------------- docking data and collision for the ship
REST = Vector((0, PAD, FLOOR + .06 - FOOT))    # nose in: the craft's bow points aft along the ship
for nm, p in (("Rest", REST), ("Approach", Vector((0, -58, REST.z + .5))), ("Hold", Vector((0, -84, REST.z + .5)))):
    pointer(f"Dock_01_{nm}", root, p, (0, 1, 0))
clamps = []
for i, y in enumerate(HOOPS):                    # floor clamps slide in over the landing feet
    for s, label in ((-1, "Stbd"), (1, "Port")):
        b = bmesh.new()
        block(b, (0, -.42, 0), (s * .55, .42, .30), GOLD)
        block(b, (-s * .28, -.30, .10), (s * .1, .30, .22), DARK)
        block(b, (s * .12, -.46, 0), (s * .42, .46, .24), ALLOY)
        p = Vector((s * (FX + .85), REST.y - (y + CO.y), FLOOR + .06))
        clamps.append((finish(b, f"BayClamp_{i + 1}_{label}", bay, p), p, -s * .40))
hull_box("Trigger_01", (-6.8, BY0 + .2, FLOOR + .1), (6.8, -31.1, OPZ - .1), root)
hull_box("Collision_Bay_Floor", (-W, BY0, -H), (W, BY1, FLOOR + .06), bay)
hull_box("Collision_Bay_Roof", (-W, BY0, OPZ), (W, BY1, H), bay)
hull_box("Collision_Bay_Stbd", (-W, BY0, FLOOR), (-6.85, BY1, OPZ), bay)
hull_box("Collision_Bay_Port", (6.85, BY0, FLOOR), (W, BY1, OPZ), bay)
hull_box("Collision_Bay_Back", (-6.85, back - .1, FLOOR), (6.85, BY1, OPZ), bay)
for ob in [o for o in cage.children_recursive if o.type == "MESH" and o.name.startswith(("ShieldBand_", "RadiatorBand_"))]:
    ys = sorted(v.co.y for v in ob.data.vertices)    # each band in short lengths that follow its curve and move with it
    cuts = 5 if ob.name[0] == "S" else 4
    for q in range(cuts):
        a, b = (ys[0] + (ys[-1] - ys[0]) * w / cuts for w in (q, q + 1))
        near = [v.co for v in ob.data.vertices if a - .3 <= v.co.y <= b + .3]
        far = {max(range(len(near)), key=lambda n: near[n].dot(Vector((math.cos(t) * c, s, math.sin(t) * c)))) for t in [TAU * w / 8 for w in range(8)] for s, c in ((-.7, .7), (0, 1), (.7, .7))}
        if len(far) > 3:
            hull(f"Collision_{ob.name}_{q + 1}", [near[n] for n in far], ob)
tubular = lambda nm, c, r, y0, y1, parent, sides=12: hull(f"Collision_{nm}", [Vector((c.x + r * math.cos(TAU * k / sides), y, c.z + r * math.sin(TAU * k / sides))) for y in (y0, y1) for k in range(sides)], parent)
for nm, c, r, y0, y1 in MODS:
    if nm != "Module_Workshop":
        tubular(nm, c, r, y0 + .3, y1 - .3, root)
        continue
    sill = airlocks[0][2] + .10                  # the workshop is hollow where its suit room stands
    tubular(nm + "_Fwd", c, r, y0 + .3, airlocks[0][1] - 1.62, root)
    tubular(nm + "_Aft", c, r, airlocks[0][1] + 1.62, y1 - .3, root)
    hull(f"Collision_{nm}_Under", [Vector((c.x + r * math.cos(TAU * k / 24), y, c.z + r * math.sin(TAU * k / 24))) for y in (airlocks[0][1] - 1.62, airlocks[0][1] + 1.62) for k in range(24)
                                   if c.z + r * math.sin(TAU * k / 24) < sill - .02], root)
hull("Collision_Module_Command_Nose", [Vector((3.2 * math.cos(TAU * k / 18), y, max(4.4, 6.35 + 3.2 * math.sin(TAU * k / 18)))) for y in (-35.9, -27.4) for k in range(18)], root)
hull("Collision_Stores", [v.co for v in bpy.data.objects["StoresCapsules"].data.vertices][::7], root)
O = Vector((0, 0, 0))
tubular("Spine", O, 1.3, -28.5, 13.2, root, 10)
tubular("Generator", O, 10.2, 13.2, 27.4, root, 16)
tubular("Tanks", O, 11.0, 27.4, 35, root, 16)
for i, y in enumerate(RINGS):                    # ring frames in short lengths, so the cage stays open between them
    for k in range(14):
        hull(f"Collision_Ring_{i + 1}_{k + 1:02d}", [polar(radius(y) - 1.45 + dr, TAU * (k + w) / 14, y + dy) for w in (0, 1) for dr in (-.35, .45) for dy in (-.35, .35)], root)
hull("Collision_Engines", [polar(8.8, TAU * k / 12, y) for y in (35, 42) for k in range(12)], root)
for i, th in enumerate((math.pi / 2, math.pi / 2 + 4 * math.radians(STEP))):
    m = facing((0, TOWER_Y, 0), (math.cos(th), 0, math.sin(th)), (0, -1, 0))
    hull(f"Collision_DockingTower_{i + 1}", [m @ Vector((2 * math.cos(TAU * k / 10), 2 * math.sin(TAU * k / 10), z)) for z in (1.4, 18.85) for k in range(10)], root)

# ================================================================ effect models, one file each
CORE = material("Beam core", (1.0, .55, .20), 0, .5, 3.0, (1.0, .26, .025))
HALO = material("Beam edge", (.12, .12, 1.0), 0, .5, 1.8, (.045, .035, 1.0), .34)
WARM = material("Tractor ring", (1.0, .30, .04), 0, .5, 1.4, (1.0, .22, .018), .22)
COOL = material("Tractor sleeve", (.06, .05, .85), 0, .5, 1.4, (.045, .035, 1.0), .16)
fx = {n: empty(n) for n in ("Beam", "Torpedo", "TractorBeam", "Shield")}
bm = bmesh.new()
lathe(bm, AFT.inverted(), [(.13, 0), (.13, 1)], 12, CORE)
finish(bm, "Beam_Core", fx["Beam"])
bm = bmesh.new()
lathe(bm, AFT.inverted(), [(.34, 0), (.34, 1)], 16, HALO)
finish(bm, "Beam_Edge", fx["Beam"])
bm = bmesh.new()                                 # a guided flare: seeker nose, patched body, shrouded drive, nose along -Y
NOSE = AFT.inverted()
lathe(bm, NOSE, [(.10, -1.62), (.24, -1.6), (.33, -1.35), (.35, -1.3), (.35, -.62), (.33, -.60), (.33, -.54), (.35, -.52), (.35, .40), (.37, .40), (.37, .56), (.35, .56),
                 (.35, .95), (.29, 1.30), (.17, 1.55), (.02, 1.66)], 20,
      lambda i, k: (DARK, ALLOY, ALLOY, HULL, DARK, DARK, DARK, TERRA if k < 7 else HULL, GOLD, GOLD, GOLD, INDIGO, HULL, GLASS, GLASS)[i])
for k in range(4):                               # steering vanes joined by a ring shroud
    a = TAU * (k + .5) / 4
    r = NOSE @ Matrix.Rotation(a, 4, "Z")
    loft(bm, [[r @ Vector((x, w, z)) for x, z in ((.30, -.75), (.46, -.95), (.46, -1.35), (.30, -1.35))] for w in (-.022, .022)], ALLOY)
    lathe(bm, NOSE @ Matrix.Rotation(a, 4, "Z") @ Matrix.Translation((.34, 0, .75)) @ Matrix.Rotation(math.pi / 2, 4, "Y"), [(.05, 0), (.04, .05)], 6, DARK)
loft(bm, [[NOSE @ Vector((r * math.cos(TAU * k / 20), r * math.sin(TAU * k / 20), z)) for k in range(20)] for r, z in ((.45, -.98), (.48, -1.0), (.48, -1.32), (.45, -1.34))], TERRA, closed=True)
for i in range(4):
    a = TAU * i / 4
    stitch = NOSE @ Matrix.Rotation(a, 4, "Z") @ Matrix.Translation((.35, 0, -.05))
    box(bm, stitch, (.03, .05, .7), GOLD)
finish(bm, "Torpedo_Body", fx["Torpedo"])
bm = bmesh.new()
lathe(bm, AFT, [(.20, 1.58), (.24, 1.75), (.13, 2.1), (.02, 2.4)], 14, lambda i, k: DRIVE if i < 2 else FIELD)
finish(bm, "Torpedo_Glow", fx["Torpedo"])
pointer("Exhaust", fx["Torpedo"], (0, 1.62, 0), (0, 1, 0)).empty_display_size = .3
bm = bmesh.new()                                 # tractor: widening indigo sleeve with drifting candle rings
for r0, r1, c in ((.28, .80, HALO), (.16, .50, COOL)):
    loft(bm, [[NOSE @ Vector(((r0 + (r1 - r0) * z) * math.cos(TAU * k / 24), (r0 + (r1 - r0) * z) * math.sin(TAU * k / 24), z)) for k in range(24)] for z in (0, .5, 1)], c, caps=False)
finish(bm, "Tractor_Sleeve", fx["TractorBeam"])
bm = bmesh.new()
for z in (.12, .34, .56, .78, .98):
    r = .28 + .52 * z
    loft(bm, [[NOSE @ Vector((q * math.cos(TAU * k / 24), q * math.sin(TAU * k / 24), h)) for k in range(24)] for q, h in ((r * .93, z), (r, z + .012), (r * 1.03, z), (r, z - .012))], WARM, closed=True)
finish(bm, "Tractor_Rings", fx["TractorBeam"])
# shield: a thin skin over the bands. The flow is candle light drawn out along the sweep of the bands; the outline cools to indigo
S0, S1 = -51.0, 49.5
SKIN = [(-46, 18.4), (-38, 19.4), (-30, 21.4), (-20, 23.6), (-10, 24.9), (2, 24.4), (14, 23.7), (24, 22.8), (34, 21.8), (42, 20.9)]          # clears every band, mast and projector by 2 m at every point of its travel


def skin(y):
    f = 1.0
    if y < -37:
        f = math.sqrt(max(1 - ((-37 - y) / (-37 - S0)) ** 2, 0))
    elif y > 32:
        f = math.sqrt(max(1 - ((y - 32) / (S1 - 32)) ** 2, 0))
    y = min(max(y, SKIN[0][0]), SKIN[-1][0] - 1e-6)
    i = max(q for q in range(len(SKIN) - 1) if SKIN[q][0] <= y)
    g = lambda k: SKIN[min(max(k, 0), len(SKIN) - 1)]
    slope = lambda k: (g(k + 1)[1] - g(k - 1)[1]) / (g(k + 1)[0] - g(k - 1)[0])
    (a, ra), (b_, rb) = g(i), g(i + 1)
    h, u = b_ - a, (y - a) / (b_ - a)
    return f * ((2 * u**3 - 3 * u * u + 1) * ra + (u**3 - 2 * u * u + u) * h * slope(i) + (3 * u * u - 2 * u**3) * rb + (u**3 - u * u) * h * slope(i + 1))


body, thread = flames(1024, 1024, 23, 9, .42)
FLOW = energy("Shield flow", energy_image("shield_flow", .008 + .055 * body + .13 * thread, (1.0, .36, .07), (1.0, .62, .26)), 1.3)
gy, gx = np.meshgrid(np.linspace(-1, 1, 64), np.linspace(0, 1, 64), indexing="ij")
EDGE = energy("Shield edge", energy_image("shield_edge", .15 * np.exp(-(np.abs(gy) / .42) ** 1.6) * np.clip((1 - np.abs(gy)) * 3, 0, 1), (.05, .03, .95), (.36, .30, 1.0)), 1.5)
NC, NS = 32, 30
sy = [S0 + (S1 - S0) * (.5 * (1 - math.cos(math.pi * i / NS)) / 2 + .5 * i / NS) for i in range(NS + 1)]


def sheet(rows, mat, uvs, name):
    b = bmesh.new()
    lay = b.loops.layers.uv.new("UVMap")
    vs = [[b.verts.new(p) for p in row] for row in rows]
    for i in range(len(rows) - 1):
        for k in range(len(rows[0]) - 1):
            f = b.faces.new((vs[i][k], vs[i][k + 1], vs[i + 1][k + 1], vs[i + 1][k]))
            f.material_index = mat
            for lp, (a, c) in zip(f.loops, ((i, k), (i, k + 1), (i + 1, k + 1), (i + 1, k))):
                lp[lay].uv = uvs(a, c)
    return finish(b, name, fx["Shield"], angle=180)


def flow_uv(i, k):
    """Wraps twice round the ship with a sweep; the rounded ends unroll like a dome, so the currents never bunch up."""
    v, a = (sy[i] - S0) / (S1 - S0), TAU * k / NC
    return 2 * k / NC - 1.5 * v, v


ends = 7                                         # rows of the rounded ends, mapped flat
body_rows = [[polar(skin(y), TAU * k / NC, y) for k in range(NC + 1)] for y in sy]
sheet(body_rows, FLOW, flow_uv, "ShieldFlow")
b = fx["Shield"].children[0].data
lay = b.uv_layers.active.data
for p in b.polygons:
    ys = [b.vertices[v].co.y for v in p.vertices]
    if min(ys) < sy[ends] - 1e-4 and max(ys) <= sy[ends] + 1e-4 or min(ys) >= sy[-1 - ends] - 1e-4:
        for li in p.loop_indices:
            co = b.vertices[b.loops[li].vertex_index].co
            lay[li].uv = (co.x / 56 + .5, co.z / 56 + .5)


def on_skin(r_, y):
    """The point at distance r_ from the axis on the rounded end nearest y."""
    lo, hi = (S0, -37) if y < 0 else (S1, 32)
    for _ in range(24):
        m_ = (lo + hi) / 2
        lo, hi = (m_, hi) if skin(m_) < r_ else (lo, m_)
    return lo
loop_ = [(skin(y), y) for y in sy] + [(-skin(y), y) for y in reversed(sy[1:-1])]                 # outline seen from above, and from the side
for nm, turn_ in (("ShieldEdge", 0), ("ShieldEdge_Side", math.pi / 2)):
    rows = []
    for r_, y in loop_ + loop_[:1]:
        u, side = Vector((math.cos(turn_), 0, math.sin(turn_))), Vector((-math.sin(turn_), 0, math.cos(turn_)))
        row = []
        for q in (-1, -.5, 0, .5, 1):
            d = 5.0 * q
            if abs(r_) > 11:
                p = u * math.copysign(math.sqrt(r_ * r_ - d * d), r_) + side * d + Vector((0, y, 0))
            else:
                p = u * r_ + side * d + Vector((0, on_skin(math.hypot(r_, d), y), 0))
            row.append(p + Vector((p.x, 0, p.z)).normalized() * .05 if p.x or p.z else p)
        rows.append(row)
    sheet(rows, EDGE, lambda i, k: (i / 4, k / 4), nm)
bpy.context.view_layer.update()
near = []
for o in root.children_recursive:
    if o.type == "MESH" and not o.hide_render:
        for v in o.data.vertices:
            q = o.matrix_world @ v.co
            near.append((skin(q.y) - math.hypot(q.x, q.z) if S0 < q.y < S1 else -9, o.name))
print(f"CHECK shield clearance, stowed: {min(near)[0]:.2f} m at {min(near)[1]}")

bpy.context.view_layer.update()
for top in (root, craft, *fx.values()):
    unwrap(tree(top))

# ---------------------------------------------------------------- clips: one per mechanism, closed or stowed at frame 1
for i, ob in enumerate(beacons):
    keys(ob, "Idle", "scale", range(1, 242, 6), lambda f: Vector((1, 1, 1)) * (.7 + .8 * max(0, math.sin(TAU * 2 * (f - 1) / 240 + (i % 2) * math.pi)) ** 3))
q0, dish_rest = dish.rotation_euler.to_matrix(), dish.rotation_euler.copy()
keys(dish, "Idle", "rotation_euler", range(1, 242, 10),
     lambda f: (q0 @ Matrix.Rotation(math.radians(24) * math.sin(TAU * (f - 1) / 240), 3, "Z")).to_euler("XYZ", dish_rest))
keys(sensor, "Idle", "rotation_euler", (1, 61, 121, 181, 241), lambda f: Vector((math.pi, 0, TAU * (f - 1) / 240)))
for ob, k, s in shields:                         # forward tier first, sweeping around the hull
    a, turn_y = 1 + k * 18 + s * 5, ob.rotation_euler.y
    keys(ob, "Bands_Open", "rotation_euler", [1, *[round(a + 52 * q / 8) for q in range(9)], 140],
         lambda f: Vector((math.radians(10) * smooth(a, a + 52, f), turn_y, 0)))


def surge(a, low):
    """Lights from low, overshoots, settles at full size."""
    return lambda f: Vector((1, 1, 1)) * (low + (1 - low) * smooth(a, a + 14, f) + .35 * smooth(a, a + 10, f) * (1 - smooth(a + 10, a + 26, f)))


for ob in emitters:                              # generator first, then the charge runs forward through the bands
    ob.scale = (.25, .5, .25)
    keys(ob, "FTL_Charge", "scale", range(1, 122, 5),
         lambda f: Vector((.25 + .75 * smooth(1, 30, f), .5 + .5 * smooth(1, 24, f), .25 + .75 * smooth(1, 30, f))))
for ob, y in nodes:
    ob.scale = (.22,) * 3
    a = 24 + 66 * (38 - y) / 78
    keys(ob, "FTL_Charge", "scale", [1, *[round(a + q) for q in (0, 5, 10, 14, 20, 26)], 121], surge(a, .22))
for i, ob in enumerate(glows):
    ob.scale = (.25, .10, .25)
    a = 4 + (i * 5) % 12 * 2
    keys(ob, "Drive_Ignite", "scale", [1, a, a + 6, a + 12, a + 20, a + 30, 61],
         lambda f: Vector((.25 + .75 * smooth(a, a + 14, f), .10 + .90 * smooth(a, a + 30, f) + .25 * smooth(a, a + 12, f) * (1 - smooth(a + 12, a + 30, f)), .25 + .75 * smooth(a, a + 14, f))))
for ob, shut, wide in doors:                     # inner leaves lead and gather up the outer ones
    span, reach = abs(wide - shut.x), PARK_X - PW / 2
    keys(ob, "BayDoor_Open", "location", range(1, 62, 4), lambda f: Vector((shut.x + math.copysign(max(0, smooth(1, 61, f) * reach - (reach - span)), wide), shut.y, 0)))
for ob, p, dx in clamps:
    keys(ob, "BayClamps_Close", "location", range(1, 32, 5), lambda f: p + Vector((dx * smooth(1, 31, f), 0, 0)))
for ob, n in turrets:                            # projectors rise clear of their armoured collars, tube doors swing away
    p = ob.location.copy()
    keys(ob, "Weapons_Deploy", "location", range(1, 42, 5), lambda f: p + n * (.6 * smooth(1, 36, f)))
for ob, s in tube_doors:
    keys(ob, "Weapons_Deploy", "rotation_euler", range(1, 42, 5), lambda f: Vector((0, 0, s * math.radians(112) * smooth(6, 41, f))))

for i, (ob, shut, slide) in enumerate(locks):
    keys(ob, f"Airlock_{i + 1:02d}_Open", "location", range(1, 38, 6), lambda f: shut + slide * smooth(1, 37, f))
keys(door, "Hatch_Open", "rotation_euler", range(1, 42, 4), lambda f: Vector((0, 0, math.radians(-105) * smooth(1, 41, f))))
for ob, fold in legs:
    ob.rotation_euler = (math.radians(90) * fold, 0, 0)
    keys(ob, "Gear_Deploy", "rotation_euler", range(1, 46, 4), lambda f: Vector((math.radians(90) * fold * (1 - smooth(1, 45, f)), 0, 0)))
for ob in ember_glows:
    ob.scale = (.10, .04, .10)
    keys(ob, "Drive_Ignite", "scale", range(1, 42, 5), lambda f: Vector((.10 + .275 * smooth(1, 20, f), .04 + .335 * smooth(1, 41, f), .10 + .275 * smooth(1, 20, f))))

export("carried_ember.glb", craft)
export("lamp_unbroken.glb", root)
for top, nm in (("Beam", "beam"), ("Torpedo", "torpedo"), ("TractorBeam", "tractor_beam"), ("Shield", "shield")):
    export(f"effects/{nm}.glb", fx[top])
by_part = {}
for ob in tree(root):
    if ob.type == "MESH" and not ob.name.startswith(("Collision_", "Trigger_")):
        ob.data.calc_loop_triangles()
        by_part[ob.name.split("_")[0]] = by_part.get(ob.name.split("_")[0], 0) + len(ob.data.loop_triangles)
print("CHECK triangles by part:", sorted(by_part.items(), key=lambda q: -q[1])[:18])
print("BUILD OK ship triangles:", triangles(tree(root)), "craft triangles:", triangles(tree(craft)), "effects:", {k: triangles(tree(v)) for k, v in fx.items()},
      "nodes:", len(tree(root)))

# ---------------------------------------------------------------- presentation, not exported
studio()
sun("Key", (-.30, .80, -.55), 3.9, (1, .92, .82))
sun("Rim", (.45, -.75, -.15), 1.3, (.45, .62, 1))
sun("Bounce", (-.1, .3, 1), .55, (.55, .62, .95), 30, False)
sun("Stern", (.55, -.75, -.40), 1.0, (.80, .84, 1), 20, False)
sun("Fill", (-.8, .1, -.1), .60, (.70, .76, 1), 30, False)
for y in (-25, -15, -3, 7):                      # work lights between modules and bands
    for deg in (18, 126, 234, 306):
        lamp("Worklight", polar(radius(y) - 3.8, math.radians(deg), y), 1900)
for y in (-41, -37, -33):
    lamp("Baylight", (0, y, 2.9), 750, (1, .78, .55), .8)
lamp("Drivelight", (0, 48, 0), 3500, (1, .42, .14), 3)
for a in (0, 2.1, 4.2):
    lamp("Fieldlight", polar(7.5, a, 20), 1500, (1, .45, .16), .8)

craft.location = (0, 30, -60)                    # parked beside the ship in the .blend
for i, top in enumerate(fx.values()):
    top.location = (60, -30 + 12 * i, -40) if top is not fx["Shield"] else (120, 0, 0)
show("Idle")
scene.frame_set(1)
scene.camera.location = (76, -96, 40)
scene.camera.rotation_euler = (Vector((0, 0, 0)) - Vector((76, -96, 40))).to_track_quat("-Z", "Y").to_euler()
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "lamp_unbroken.blend"))

groups = {"ship": set(tree(root)), "craft": set(tree(craft)), "fx": {o for t in fx.values() for o in tree(t)}}


def visible(*names):
    keep = set().union(*[groups[n] for n in names])
    for ob in scene.objects:
        if ob.type == "MESH":
            ob.hide_render = ob.name.startswith(("Collision_", "Trigger_")) or ob not in keep
        elif ob.type == "LIGHT" and ob.data.type == "POINT":
            ob.hide_render = "ship" not in names


visible("ship")
show("Drive_Ignite", "FTL_Charge", "BayDoor_Open")
shoot("1_hero", (84, -106, 46), (3, -4, -1), 130)
shoot("2_top", (0, -1, 132), None, 130, flat=True)
shoot("3_side", (134, -1, 7), (0, -1, 0), 130)
show("Drive_Ignite", "Bands_Open")
shoot("4_rear", (-114, 127, 54), (0, 3, -1.5), 145)
show("Drive_Ignite", "FTL_Charge")
shoot("5_below", (90, -110, -64), (2, -3, 1.5), 130)
visible("craft")
craft.location = (0, 0, 0)
show("Gear_Deploy", "Drive_Ignite")
shoot("6_craft", (12.4, -16.4, 5.6), (0, 0, -.85), 60)
visible("ship", "craft")
show("BayDoor_Open", "Drive_Ignite")
craft.location = (0, -60, REST.z + .4)
shoot("7_launch", (26, -86, 9.6), (.0, -50, -.5), 130)
visible("ship")
show("Airlock_01_Open", "Airlock_02_Open")
shoot("check_roof", (13, -52, 17), (2.5, -36, 5), 130)
shoot("check_balcony", (-12.4, -9.5, 5.2), (-10.3, 3.5, 2.6), 130, 26)
shoot("check_flank", (32, -56, 3), (9, -40, 0), 130)
visible("ship", "fx")                            # one projector and one tube firing ahead, shield up
show("Weapons_Deploy", "Drive_Ignite", "FTL_Charge")
scene.frame_set(130)
gun, tube_out = bpy.data.objects["Muzzle_02"], bpy.data.objects["Launcher_02"]
fx["Shield"].location = (0, 0, 0)
fx["Beam"].matrix_world = gun.matrix_world @ Matrix.Diagonal((2, 160, 2, 1))
fx["Torpedo"].location = tube_out.matrix_world.translation + Vector((0, -11, 0))
fx["TractorBeam"].location = (0, 0, -900)
shoot("21_combat", (88, -112, 42), (4, -10, 0), 130)
