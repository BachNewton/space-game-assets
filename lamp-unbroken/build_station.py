"""Builds the Returning Place, home port of the Kindled: a settlement grown over decades around one long commons.

Run:  python ../tools/run_blender.py build_station.py [--views 15,18 --draft]

Writes returning_place.blend, returning_place.glb and renders/15 to 18.
Life aboard: 150 residents, room for two full ships' crews (24) and 76 people brought out of danger. 24 lifeboats of
12 places hold all 250 and 15% more. Habitat modules of three eras stand around the commons, farms run along both
sides, and six patched bands shield the whole. A ship berths under an arm at each end; craft fly into two bays below.
Metres. Origin at the centre, long axis along Y. Dock_ empties give the docking vehicle's own pose, -Y its bow.
Clips: Berth_01_Gangway, Berth_01_Clamps, Bay_01_Door_Open (and 02), Airlock_01_Open, Idle.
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


ports, airlocks, locks, grabs = [], [], [], []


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
    box(bm, at(0, 1.15, -depth + .06), (1.32, 2.32, .12), ALLOY)               # inner door, with its own port
    box(bm, at(0, 1.55, -depth + .13), (.42, .42, .06), LIGHT)
    box(bm, at(0, .9, -depth + .14), (.7, .08, .08), GOLD)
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


rng = random.Random(23)
root = empty("ReturningPlace")
FARM = material("Farm light", (.75, 1.0, .45), 0, .5, 1.25, (.66, 1.0, .30))
CROP = material("Growing crops", (.045, .17, .030), 0, .8, .10, (.05, .30, .03))
CR, CL = 11.0, 70.0                              # commons radius and half length
DOCK_TOP = Vector((0, -2.5, 18.85))              # where a Lamp Unbroken's upper collar sits from its own origin


def seamed(r, y0, y1, n, end=.45, tone=None):
    """Profile of a pressure hull along Y: domed ends, recessed seams."""
    L = y1 - y0
    prof = [(r * .30, y0), (r * .62, y0 + L * .012 + r * .05), (r * .88, y0 + r * .20), (r, y0 + r * end)]
    for q in range(1, n):
        s = y0 + r * end + (L - 2 * r * end) * q / n
        prof += [(r, s - .16), (r - .16, s), (r, s + .16)]
    return prof + [(r, y1 - r * end), (r * .88, y1 - r * .20), (r * .62, y1 - L * .012 - r * .05), (r * .30, y1)]


def on_hull(c, r, a, y):
    n = Vector((math.cos(a), 0, math.sin(a)))
    return facing(Vector((c.x, y, c.z)) + n * r, n)


# ---------------------------------------------------------------- the commons: one long hall, three decks of windows
core = empty("Commons", root)
bm = bmesh.new()
prof, sides = seamed(CR, -CL, CL, 10), 40
tone = lambda i, k: DARK if min(prof[i][0], prof[i + 1][0]) == CR - .16 else ALLOY if i < 1 or i > len(prof) - 3 else (TERRA if (i // 3) in (4,) else INDIGO if (i // 3) == 8 else HULL if (k * 7 + i) % 11 else ALLOY)
lathe(bm, AFT, prof, sides, tone)
flat = CR * math.cos(math.pi / sides)
for a in [math.radians(q) for q in (22.5, 157.5, 58.5, 121.5)]:
    for y in range(-60, 61, 4):
        if abs(y % 13) > 1 and rng.random() < .85:
            window(bm, on_hull(Vector(), flat, a, y), .95, .62, rng.random() < .88)
for y in (-46, -16, 16, 46):                     # great shared windows, ribbed and shuttered
    for a in (math.radians(76.5), math.radians(103.5)):
        m = on_hull(Vector(), flat, a, y)
        box(bm, m, (3.1, 9.6, .22), ALLOY)
        for q in range(6):
            window(bm, m @ Matrix.Translation((0, (q - 2.5) * 1.5, .12)), 2.1, 1.05, True, .22, .20, GOLD if q == 3 else DARK)
        for e in (-1, 1):
            box(bm, m @ Matrix.Translation((0, e * 4.95, .25)), (2.9, .6, .6), HULL)
finish(bm, "Commons_Hull", core)

pods = []
for s in (-1, 1):                                # two rings of lifeboats, twelve places each
    for k in range(12):
        a = TAU * (k + .5) / 12
        m = on_hull(Vector(), CR - .05, a, s * 63.4)
        bm = bmesh.new()
        lathe(bm, Matrix(), [(1.66, -.5), (1.66, .28), (1.52, .36), (1.34, .36), (1.34, -.1)], 14, lambda i, q: GOLD if i == 2 else ALLOY)
        lathe(bm, Matrix(), [(1.28, -.3), (1.28, .22), (1.10, .44), (.66, .58), (.02, .60)], 14, lambda i, q: TERRA if i in (1, 2) and q % 5 else HULL)
        box(bm, Matrix.Translation((0, .12, .60)), (.34, .34, .08), GLASS)
        n = len(pods) + 1
        pods.append(finish(bm, f"Lifeboat_{n:02d}", core, m.translation, m.to_euler()))
        pointer(f"Escape_{n:02d}", core, m @ Vector((0, 0, .65)), m.to_3x3() @ Vector((0, 0, 1)))

# ---------------------------------------------------------------- habitat modules of three eras, standing round the commons
hab = empty("Habitats", root)
MOD = 21.5


def trunk(bm, th, y, r1, w=1.7):
    n = Vector((math.cos(th), 0, math.sin(th)))
    m = facing(n * (CR - .6) + Vector((0, y, 0)), n)
    L = r1 - CR + 1.0
    lathe(bm, m, [(w + .5, 0), (w + .5, .9), (w, 1.1), (w, L * .5 - .1), (w - .12, L * .5), (w, L * .5 + .1), (w, L)], 14, lambda i, k: GOLD if i == 1 else DARK if i in (3, 4) else HULL)


def lights(bm, c, r, th, y0, y1, step=1.9):
    for off in (-.55, 0, .55):
        y = y0
        while y < y1:
            window(bm, on_hull(c, r, th + off, y), .86, .52, rng.random() < .85)
            y += step


eras, i = ["plain", "shell", "ship"], 0
for th in [math.radians(q) for q in (38, 90, 142)]:
    for y in (-49, -17, 17, 49):
        kind = eras[(i * 2 + i // 4) % 3]
        c = polar(MOD, th, 0)
        accent = (TERRA, INDIGO, HULL, GOLD)[(i * 3) % 4] if i != 5 else TERRA
        bm = bmesh.new()
        trunk(bm, th, y, MOD - 3.5)
        up = Vector((math.cos(th), 0, math.sin(th)))
        if kind == "plain":                      # the first years: standard cylinders
            p = seamed(5.0, y - 11.5, y + 11.5, 4)
            lathe(bm, Matrix.Translation(c) @ AFT, p, 22, lambda q, k: DARK if min(p[q][0], p[q + 1][0]) == 5.0 - .16 else accent if 7 <= q <= 9 else ALLOY if q < 1 or q > len(p) - 3 else HULL)
            lights(bm, c, 5.0 * math.cos(math.pi / 22), th, y - 8, y + 8)
        elif kind == "shell":                    # later: two broad drums under a curved weather shell
            for dy in (-5.6, 5.6):
                m = facing(c + Vector((0, y + dy, 0)) - up * 3.6, up)
                lathe(bm, m, [(3.6, 0), (5.1, .7), (5.1, 2.9), (4.95, 3.0), (4.95, 3.3), (5.1, 3.4), (5.1, 6.2), (4.2, 7.3), (2.2, 7.9), (.1, 8.0)], 22, lambda q, k: DARK if q in (2, 3, 4) else accent if q == 6 else ALLOY if q in (0, 8) else HULL)
                for h in (1.8, 4.8):
                    for k in range(11):
                        a = TAU * k / 11 + .14
                        window(bm, m @ Matrix.Rotation(a, 4, "Z") @ Matrix.Translation((5.06, 0, h)) @ Matrix.Rotation(math.pi / 2, 4, "Y") @ Matrix.Rotation(math.pi / 2, 4, "Z"), .6, .95, rng.random() < .85)
        else:                                    # the hull of an old ship that never needed to leave again
            p = [(.5, y - 13), (2.2, y - 12.4), (3.9, y - 10.2), (4.8, y - 6.5), (4.8, y - 1.6), (4.6, y - 1.5), (4.6, y - 1.1), (4.8, y - 1), (4.8, y + 5.5), (4.3, y + 8.6), (4.3, y + 10.4), (3.4, y + 11.2), (1, y + 11.6)]
            lathe(bm, Matrix.Translation(c) @ AFT, p, 20, lambda q, k: DARK if q in (4, 5, 6) else accent if q == 3 and k % 10 < 7 else ALLOY if q > 8 or q < 1 else HULL)
            lights(bm, c, 4.8 * math.cos(math.pi / 20), th, y - 5.6, y + 5)
            for s in (-1, 1):                    # its engine mounts carry finned radiators now
                side = Vector((-math.sin(th), 0, math.cos(th))) * s
                for q in range(6):
                    box(bm, facing(c + side * 5.5 + Vector((0, y - 4 + q * 1.5, 0)), up, side), (.14, 1.9, 5.2), ALLOY)
                tube(bm, [c + side * 4.5 + Vector((0, y - 4.6, 0)), c + side * 5.6 + Vector((0, y - 4.6, 0)), c + side * 5.6 + Vector((0, y + 4.2, 0)), c + side * 4.5 + Vector((0, y + 4.2, 0))], .22, GOLD, 6)
        for q in range(2):                       # tie bars to the next module
            if y < 40:
                d = Vector((-math.sin(th), 0, math.cos(th))) * (2.4 if q else -2.4)
                tube(bm, [c + d + Vector((0, y + 9.5, 0)), c + d + Vector((0, y + 23, 0))], .22, DARK, 5)
        finish(bm, f"Habitat_{i + 1:02d}_{kind.title()}", hab)
        i += 1

# ---------------------------------------------------------------- farms along both sides: ribbed vaults with louvred light
farms = empty("Farms", root)
for s in (-1, 1):
    for j, y in enumerate((-36, 36)):
        bm = bmesh.new()
        c = Vector((s * 20.2, 0, -2.0))
        th = 0 if s > 0 else math.pi
        for dy in (-12, 12):
            m = facing((s * (CR - .6), y + dy, -2.0), (s, 0, 0))
            lathe(bm, m, [(1.9, 0), (1.9, .8), (1.5, 1), (1.5, 4.6)], 12, lambda q, k: GOLD if q == 1 else HULL)
        p = seamed(5.4, y - 22, y + 22, 7, .4)
        lathe(bm, Matrix.Translation(c) @ AFT, p, 24, lambda q, k: DARK if min(p[q][0], p[q + 1][0]) == 5.4 - .16 else ALLOY if q < 3 or q > len(p) - 5 else TERRA if (j + (s > 0)) % 2 and 12 <= q <= 14 else HULL)
        for q in range(7):                       # each bay of the vault: narrow panes deep between armoured louvres
            yy = y - 22 + 5.4 * .4 + (44 - 5.4 * .8) * (q + .5) / 7
            for a in (th + s * .42, th + s * 1.05):
                m = on_hull(c, 5.4 * math.cos(math.pi / 24), a, yy)
                box(bm, m, (2.6, 4.5, .20), HULL)
                for k in range(3):               # lit from inside, with the crop rows standing against the light
                    fr = m @ Matrix.Translation((0, (k - 1) * 1.42, .10))
                    window(bm, fr, 2.0, 1.06, True, .24, .14, HULL).material_index = FARM
                    for row in (-.62, .02):
                        for g in range(5):
                            px, hgt = row + .06 * (g % 2), .40 + .16 * ((g * 3 + k + q) % 3)
                            py = -.42 + g * .21
                            for w0, w1, lean in ((-.09, .0, -.10), (0, .09, .10)):
                                vs = [bm.verts.new(fr @ Vector(c_)) for c_ in ((px, py - .03, .035), (px + hgt * .55, py + (w0 + w1) / 2 + lean, .04), (px + hgt, py + lean * 1.6, .035), (px + hgt * .45, py + (w0 + w1) / 2 + lean * .1 + .03, .038))]
                                bm.faces.new(vs if lean < 0 else vs[::-1]).material_index = CROP
                for k in range(4):
                    box(bm, m @ Matrix.Translation((0, (k - 1.5) * 1.42, .22)), (2.3, .10, .24), GOLD if k == 0 else HULL)
        finish(bm, f"Farm_{'Port' if s > 0 else 'Stbd'}_{j + 1}", farms)

# ---------------------------------------------------------------- six long bands, patched for forty years
cage = empty("Bands", root)
BL, TWIST = 60.0, math.radians(38)
bandr = lambda y: 34.5 - 4.5 * (y / BL) ** 2 - 2.5 * (y / BL) ** 4
SEC = [(-1, -.22), (-1, .24), (-.92, .46), (.92, .46), (1, .24), (1, -.22), (.9, 0), (-.9, 0)]
band_tone = [HULL, TERRA, HULL, INDIGO, HULL, TERRA]
nodes = []
for k in range(6):
    a0 = math.radians(60 * k)                    # at the middle the gaps face the two craft bays

    def at(t, v, up):
        y = -BL + 2 * BL * t
        half = 4.4 * (.35 + .65 * math.sin(math.pi * min(max(t, .02), .98)) ** .45)
        g = bandr(y) * TWIST / BL
        n = math.hypot(1, g)
        yy = y - v * half * g / n
        return polar(bandr(yy) + up, a0 + TWIST * y / BL + v * half / n / bandr(y), yy)
    bm = bmesh.new()
    swaps = {q: rng.choice((HULL, ALLOY, TERRA, INDIGO, HULL)) for q in range(6)}
    N = 36
    loft(bm, [[at(q / N, v, u) for v, u in SEC] for q in range(N + 1)], lambda q, j: (swaps[q // 6] if (q // 6 + k) % 3 == 0 else band_tone[k]) if j == 2 else ALLOY if j in (1, 3) else DARK)

    def line(path, half, rise, mat):
        pts, loops = [at(t, v, .46) for t, v in path], []
        for q, p in enumerate(pts):
            d = (pts[min(q + 1, len(pts) - 1)] - pts[max(q - 1, 0)]).normalized()
            up = Vector((p.x, 0, p.z)).normalized()
            w = d.cross(up).normalized() * half
            loops.append([p - w - up * .06, p + w - up * .06, p + w * .75 + up * rise, p - w * .75 + up * rise])
        loft(bm, loops, mat)
    for q in range(1, 18):                       # plate joints; gold where a length was joined on
        line([(q / 18, v) for v in (-.86, -.4, 0, .4, .86)], .14 if q % 3 == 0 else .07, .10 if q % 3 == 0 else .04, GOLD if q % 3 == 0 else DARK)
    line([(.05 + .90 * q / 24, 0) for q in range(25)], .62, .06, DARK)
    for v in (-.18, .18):
        line([(.05 + .90 * q / 24, v) for q in range(25)], .10, .16, GOLD)
    for q in range(4):                           # repair plates
        t, v = rng.uniform(.12, .88), rng.choice((-.55, .55))
        line([(t - .014, v), (t + .014, v)], 1.1, .10, rng.choice((TERRA, INDIGO, ALLOY, HULL)))
    for q in range(9):                           # shield conductors along the crown
        t = .10 + .80 * q / 8
        p, d = at(t, 0, .54), (at(t + .01, 0, .54) - at(t - .01, 0, .54)).normalized()
        o = Vector((p.x, 0, p.z)).normalized()
        m = facing(p, o - d * d.dot(o), d)
        loft(bm, [[m @ Vector((x * w, yy, z)) for x, z in ((-.34, 0), (-.17, .18), (.17, .18), (.34, 0))] for yy, w in ((-1.9, .25), (-1.4, 1), (1.4, 1), (1.9, .25))], lambda i_, j_: DRIVE if j_ == 1 else FIELD)
    finish(bm, f"Band_{k + 1}", cage)
bm = bmesh.new()                                 # four ring frames hold the bands; the middle pair stands clear of the craft bays' approach
for y in (-46, -19, 19, 46):
    r = bandr(y) - 1.4
    loft(bm, [[polar(r + dr, TAU * q / 60, y + dy) for dr, dy in ((-.6, -.7), (.6, -.7), (.6, .7), (-.6, .7))] for q in range(60)], lambda q, j: ALLOY if j == 1 else HULL if j in (0, 2) and q % 10 < 8 else DARK, closed=True)
    for q in (12, 64, 116, 168, 270 - 26, 270 + 26, 348):
        th = math.radians(q)
        tube(bm, [polar(CR - .5, th, y), polar(r, th, y)], .45, ALLOY, 7)
        tube(bm, [polar(CR + 2, th, y), polar(r - 6, th, y + 7), polar(bandr(y + 9) - 1, th, y + 9)], .22, DARK, 5)
finish(bm, "RingFrames", cage)

# ---------------------------------------------------------------- reactor, tanks and finned radiators under the commons
bm = bmesh.new()
for s in (-1, 1):
    m = facing((0, s * 38, -CR + .8), (0, 0, -1))
    lathe(bm, m, [(3.4, 0), (3.4, 2.2), (4.6, 3.0), (4.6, 7.0), (4.4, 7.1), (4.4, 7.5), (4.6, 7.6), (4.6, 10.2), (3.2, 11.4), (.6, 11.8)], 24, lambda i, k: DARK if i in (4, 5, 6) else GOLD if i == 1 else (TERRA if s > 0 else INDIGO) if i == 7 else HULL if i == 3 else ALLOY)
    for k in range(8):
        a = TAU * (k + .5) / 8
        for z in (4.6, 6.0):
            box(bm, m @ Matrix.Rotation(a, 4, "Z") @ Matrix.Translation((4.65, 0, z)), (.3, 1.6, .5), DRIVE if z < 5 else FIELD)
    for k in range(4):                           # propellant and water spheres
        c, r = Vector(((k % 2 - .5) * 9.4, s * (52 + (k // 2) * 7.4), -CR - 2.9)), 3.0
        lathe(bm, Matrix.Translation(c) @ AFT, [(r * math.sin(math.pi * q / 12) + .02, -r * math.cos(math.pi * q / 12)) for q in range(13)], 18, lambda i, q: ALLOY if i in (5, 6) else (HULL, TERRA, HULL, INDIGO)[k])
        tube(bm, [c + Vector((0, 0, 2.4)), Vector((c.x * .6, c.y, -CR * .8))], .4, DARK, 6)
    for x in (-1, 1):                            # radiators: upright pale fins on a coolant pipe
        for q in range(14):
            box(bm, Matrix.Translation((x * 11.4, s * (24 + q * 1.35), -13.2)) @ Matrix.Rotation(x * .55, 4, "Y"), (6.2, .12, 3.0), HULL if q % 5 else ALLOY)
        tube(bm, [(x * 7.2, s * 22, -9.4), (x * 11.4, s * 23, -13.2), (x * 11.4, s * 43, -13.2), (x * 7.2, s * 44, -9.4)], .38, GOLD, 8)
finish(bm, "PowerAndStores", root)

# ---------------------------------------------------------------- two craft bays in one hangar deck below, opening to port and starboard
BZ, HW, HD = -17.2, 9.6, 5.4                     # deck centre height, half width along Y, half height
OY, OZ, BX0, BX1 = 7.6, 3.75, 2.2, 21.0          # half opening 15.2 by 7.5 m; bay runs from BX0 to BX1
FLOOR = BZ - OZ
hang = empty("HangarDeck", root)


def section(w, h, e, x, n=40):
    out = []
    for k in range(n):
        a = TAU * (k + .5) / n
        c, s = math.cos(a), math.sin(a)
        d = (abs(c) ** e + abs(s) ** e) ** (-1 / e)
        out.append(Vector((x, w * c * d, BZ + h * s * d)))
    return out


bay_doors, clamps = [], []
veil = flames(256, 512, 5, 9, .5)
gy, gx = np.meshgrid(np.linspace(-1, 1, 256), np.linspace(-1, 1, 512), indexing="ij")
edge = 1 - (np.abs(gx) ** 8 + np.abs(gy) ** 8) ** (1 / 8)
FORCE = energy("Force field", energy_image("force_field", .014 + .025 * veil[0] + .045 * veil[1] + .55 * np.exp(-np.clip(edge, 0, 1) / .035), (1.0, .36, .07), (1.0, .60, .24)), 1.2)
bm = bmesh.new()
outer = [(-BX1 - 1.4, HW - .5, HD - .5, 4.5, GOLD), (-BX1 - 1.1, HW, HD, 4.5, HULL), (-15, HW, HD, 4.5, DARK), (-14.7, HW - .15, HD - .15, 4.5, DARK), (-14.4, HW, HD, 4.5, TERRA), (-9, HW, HD, 4.5, DARK), (-8.7, HW - .15, HD - .15, 4.5, DARK),
         (-8.4, HW, HD, 4.5, HULL), (-2.8, HW, HD, 4.5, DARK), (-2.5, HW - .15, HD - .15, 4.5, DARK), (-2.2, HW, HD, 4.5, ALLOY)]
outer += [(-x, w, h, e, t) for x, w, h, e, t in reversed(outer)]
skin = lambda x: GOLD if abs(x) > 22.1 else DARK if any(abs(abs(x) - s) < .32 for s in (14.7, 8.7, 2.5)) else (TERRA if x > 0 else INDIGO) if 8.9 < abs(x) < 14.5 else HULL
loft(bm, [section(w, h, e, x) for x, w, h, e, _ in outer], lambda i, k: skin((outer[i][0] + outer[i + 1][0]) / 2), caps=False)
for s in (-1, 1):
    x0 = s * (BX1 + 1.4)
    loft(bm, [section(HW - .5, HD - .5, 4.5, x0), section(HW - .7, HD - .7, 4.5, s * (BX1 + 1.2)), section(HW - .7, HD - .7, 4.5, s * BX1), section(OY, OZ, 8, s * BX1), section(OY, OZ, 8, s * (BX0 + .5)), section(OY - 1.4, OZ, 6, s * BX0)],
         lambda i, k: (GOLD, ALLOY, DARK, HULL, HULL)[i], caps=False)
    f = bm.faces.new([bm.verts.new(p) for p in section(OY - 1.4, OZ, 6, s * BX0)])
    f.material_index = HULL
    for y in (-6.6, -5.4, 5.4, 6.6):
        window(bm, facing((s * 11.7, math.copysign(HW - .02, y), BZ + (1.6 if abs(y) < 6 else -1.2)), (0, math.copysign(1, y), 0)), .55, .9)
for y in (-5.6, 5.6):                            # lifts and struts up to the commons
    for x in (-5, 5):
        tube(bm, [(x, y, BZ + HD - .4), (x * .7, y, -CR * .85)], .8, HULL, 12)
        tube(bm, [(x, y, BZ + HD - .1), (x, y, BZ + HD + .35)], 1.1, GOLD, 12)
finish(bm, "HangarDeck_Hull", hang)

for n, s in ((1, 1), (2, -1)):                   # a furnished working room each side
    bay = empty(f"Bay_{n:02d}", hang)
    X = lambda x: s * x
    bm = bmesh.new()
    PADX = 12.6
    block(bm, (X(BX0 + .9), -6.0, FLOOR - .02), (X(BX1 - .3), 6.0, FLOOR + .06), DARK)
    for y in (-3.9, 3.9):
        block(bm, (X(PADX - 5.2), y - .08, FLOOR), (X(PADX + 5.2), y + .08, FLOOR + .085), GOLD)
    for x in (PADX - 5.2, PADX + 5.2):
        block(bm, (X(x) - .08, -3.98, FLOOR), (X(x) + .08, 3.98, FLOOR + .085), GOLD)
    block(bm, (X(PADX - 4), -.06, FLOOR), (X(BX1 - .5), .06, FLOOR + .085), LIGHT)
    for q in range(10):
        block(bm, (X(BX1 - .8), -5.9 + q * 1.25, FLOOR), (X(BX1 - .45), -5.2 + q * 1.25, FLOOR + .085), TERRA)
    for q in range(7):                           # frames and strip lights
        x = BX0 + 1.6 + q * 2.75
        for e in (-1, 1):
            block(bm, (X(x) - .16, e * (OY - .26), FLOOR + .4), (X(x) + .16, e * (OY + .02), BZ + 3.1), ALLOY)
            if q < 6:
                block(bm, (X(x + .6), e * (OY - .14), BZ + 2.1), (X(x + 2.2), e * (OY - .02), BZ + 2.4), LIGHT)
                block(bm, (X(x + .6), e * 2.3 - .22, BZ + OZ - .14), (X(x + 2.2), e * 2.3 + .22, BZ + OZ - .02), LIGHT)
    for e in (-1, 1):                            # gantry crane on rails
        block(bm, (X(BX0 + .8), e * 4.2 - .12, BZ + OZ - .36), (X(BX1 - 1), e * 4.2 + .12, BZ + OZ - .02), DARK)
    block(bm, (X(4.2), -4.3, BZ + OZ - .55), (X(4.7), 4.3, BZ + OZ - .34), TERRA if s > 0 else INDIGO)
    lathe(bm, Matrix.Translation((X(4.45), 1.4, BZ + OZ - .82)), [(.12, -.2), (.32, -.08), (.32, .22), (.18, .28)], 12, HULL)
    # control room, high on the inner wall, with a slanted window
    back = BX0 + .05
    loft(bm, [[Vector((X(x), y, z)) for x, z in ((back, BZ + .3), (back + 1.6, BZ + .3), (back + 1.9, BZ + 1.0), (back + 1.45, BZ + 2.7), (back, BZ + 3.1))] for y in (.8, 5.9)], HULL)
    gm = facing((X(back + 1.70), 3.35, BZ + 1.82), (s * 1.7, 0, .45), (0, 0, 1))
    for q in range(4):
        window(bm, gm @ Matrix.Translation(((q - 1.5) * 1.15, 0, 0)), .95, 1.0, True, .12, .09, DARK)
    block(bm, (X(back + 1.4), .7, BZ + .12), (X(back + 2.0), 6.0, BZ + .32), INDIGO if s > 0 else TERRA)
    for q in range(9):
        block(bm, (X(back + .35), .25, FLOOR + .3 + q * .42), (X(back + .41), .72, FLOOR + .36 + q * .42), GOLD)
    hatch(bm, facing((X(back + .02), -2.6, FLOOR + 1.35), (s, 0, 0), (0, 0, 1)))
    for e, x in ((-1, 5.4), (1, 7.2)):
        hatch(bm, facing((X(x), e * (OY - .02), FLOOR + 1.35), (0, -e, 0), (0, 0, 1)))
    for q in range(4):                           # relief stores on racks to one side, a bench and lockers on the other
        for z in (.62, 1.55):
            lathe(bm, Matrix.Translation((X(9.6 + q * 1.05), -6.7, FLOOR + z)) @ AFT, [(.2, -.62), (.40, -.5), (.40, .4), (.2, .5)], 10, (HULL, TERRA, HULL, INDIGO)[(q + (z > 1)) % 4])
    block(bm, (X(9.0), -7.3, FLOOR + 1.02), (X(13.4), -6.1, FLOOR + 1.10), DARK)
    for x in (9.0, 11.2, 13.4):
        block(bm, (X(x) - .05, -7.3, FLOOR), (X(x) + .05, -6.1, FLOOR + 2.0), DARK)
    block(bm, (X(10.6), 6.2, FLOOR), (X(13.6), 7.1, FLOOR + .95), ALLOY)
    block(bm, (X(10.5), 6.1, FLOOR + .95), (X(13.7), 7.1, FLOOR + 1.04), TERRA)
    for q in range(3):
        block(bm, (X(14.6 + q * .95), 6.3, FLOOR), (X(15.45 + q * .95), 7.1, FLOOR + 2.2), (INDIGO, HULL, TERRA)[q])
        block(bm, (X(14.7 + q * .95), 6.25, FLOOR + 1.3), (X(15.35 + q * .95), 6.32, FLOOR + 1.9), GLASS)
    lathe(bm, facing((X(16.4), -6.9, FLOOR + 1.9), (0, 1, 0)), [(.55, -.2), (.62, -.16), (.40, -.10), (.40, .10), (.62, .16), (.55, .2)], 16, lambda i, k: DARK if i in (1, 2, 3) else TERRA)
    tube(bm, [(X(16.4), -6.7, FLOOR + 1.5), (X(16.1), -6.3, FLOOR + .3), (X(15.4), -5.6, FLOOR + .14), (X(14.4), -5.3, FLOOR + .14)], .07, GOLD, 6)
    finish(bm, f"Bay_{n:02d}_Interior", bay)
    bm = bmesh.new()                             # emitter frame, then the field itself
    FX = BX1 - .25
    ring = [[Vector((X(FX + dx), p.y, p.z)) for p in section(OY + a, OZ + a, 8, 0)] for a, dx in ((.02, -.18), (-.18, -.13), (-.18, .13), (.02, .18))]
    loft(bm, [list(q) for q in zip(*ring)], lambda i, k: DARK if k != 1 else DRIVE if i % 2 else INDIGO, closed=True)
    finish(bm, f"Bay_{n:02d}_FieldFrame", bay)
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    rv = [bm.verts.new((0, p.y, p.z)) for p in section(OY - .14, OZ - .14, 8, 0)]
    mid = bm.verts.new((0, 0, BZ))
    for a, b in zip(rv, rv[1:] + rv[:1]):
        f = bm.faces.new((mid, a, b))
        f.material_index = FORCE
        for lp in f.loops:
            lp[uv].uv = (lp.vert.co.y / OY / 2 + .5, (lp.vert.co.z - BZ) / OZ / 2 + .5)
    fld = finish(bm, f"BayField_{n:02d}", bay, (X(FX), 0, 0))
    MATS[FORCE].use_backface_culling = False
    for e in (-1, 1):                            # doors: two shutters a side that nest beside the mouth
        for q in range(2):
            b = bmesh.new()
            w = OY / 2 + .15
            block(b, (-.10, -w / 2, -OZ - .1), (.10, w / 2, OZ + .1), (HULL, TERRA if n == 1 else INDIGO)[q])
            for z in (-2.5, 0, 2.5):
                block(b, (-.14, -w / 2 + .1, z - .14), (.14, w / 2 - .1, z + .14), ALLOY)
            block(b, (-.13, -e * w / 2 - .06, -OZ - .1), (.13, -e * w / 2 + .10, OZ + .1), GOLD if q == 0 else DARK)
            shut = Vector((X(BX1 + .28 + q * .32), e * (w / 2 + q * (w - .25)), BZ))
            ob = finish(b, f"Bay_{n:02d}_Door_{'A' if e < 0 else 'B'}{q + 1}", bay, shut)
            bay_doors.append((ob, n, shut, e * (OY + w / 2 + .05)))
            hull_box(f"Collision_Bay_{n:02d}_Door_{'A' if e < 0 else 'B'}{q + 1}", (-.14, -w / 2, -OZ - .1), (.14, w / 2, OZ + .1), ob)
    # docking data: nose in, straight along X
    rest = Vector((X(PADX), 0, FLOOR + 3.03))
    for nm, p in (("Rest", rest), ("Approach", Vector((X(44), 0, BZ - .1))), ("Hold", Vector((X(75), 0, BZ - .1)))):
        pointer(f"Dock_{n + 2:02d}_{nm}", root, p, (-s, 0, 0))
    hull_box(f"Trigger_{n + 2:02d}", (min(X(6.5), X(19)), -6, FLOOR + .1), (max(X(6.5), X(19)), 6, BZ + OZ - .6), root)
    lo, hi = min(X(BX0), X(BX1 + 1.2)), max(X(BX0), X(BX1 + 1.2))
    hull_box(f"Collision_Bay_{n:02d}_Floor", (lo, -HW, BZ - HD), (hi, HW, FLOOR + .06), bay)
    hull_box(f"Collision_Bay_{n:02d}_Roof", (lo, -HW, BZ + OZ), (hi, HW, BZ + HD), bay)
    hull_box(f"Collision_Bay_{n:02d}_Fore", (lo, -HW, FLOOR), (hi, -OY, BZ + OZ), bay)
    hull_box(f"Collision_Bay_{n:02d}_Aft", (lo, OY, FLOOR), (hi, HW, BZ + OZ), bay)
    hull_box(f"Collision_Bay_{n:02d}_Back", (min(0, X(BX0 + .1)), -OY, FLOOR), (max(0, X(BX0 + .1)), OY, BZ + OZ), bay)

# ---------------------------------------------------------------- ship berths: an arm at each end, the ship hanging below it
ARM_Z, DROP = 6.0, 13.0
gang, jaws = [], []
for n, s in ((1, -1), (2, 1)):
    berth = empty(f"Berth_{n:02d}", root)
    CY = s * 131.0                               # where the ship's collar meets the station's
    bm = bmesh.new()
    lathe(bm, AFT if s > 0 else AFT.inverted(), [(4.6, CL - 1.0), (4.6, CL + 2.0), (3.6, CL + 3.4), (3.0, CL + 5.0)], 24, lambda i, k: GOLD if i == 1 else HULL)
    path = [(0, s * (CL + 3), 0), (0, s * (CL + 10), 1.6), (0, s * (CL + 18), ARM_Z)]
    tube(bm, path + [(0, CY + s * 3.6, ARM_Z)], 2.1, lambda i, k: HULL if k % 4 else ALLOY, 16)      # pressurised transfer trunk
    for q in range(7):                           # collars along it, one of them a mend
        y = s * (CL + 19 + q * 6.6)
        tube(bm, [(0, y - .35, ARM_Z), (0, y + .35, ARM_Z)], 2.32, GOLD if q == 3 else DARK, 16)
        for a in (0, math.pi):
            if q < 6:
                window(bm, on_hull(Vector((0, 0, ARM_Z)), 2.08, a + .2 * math.copysign(1, math.cos(a)), y + s * 3.3), .9, .55)
    for e in (-1, 1):                            # truss that carries the load
        for z in (ARM_Z + 3.6,):
            tube(bm, [(e * 2.4, s * (CL + 1), 7.6), (e * 2.4, s * (CL + 18), z), (e * 2.0, CY, z)], .32, ALLOY, 6)
        for q in range(8):
            y = s * (CL + 18 + q * 5.2)
            tube(bm, [(e * 2.2, y, ARM_Z + 3.6), (e * 1.4, y + s * 2.6, ARM_Z + 1.5), (e * 2.2, y + s * 5.2, ARM_Z + 3.6)], .14, DARK, 5)
            tube(bm, [(-2.2, y, ARM_Z + 3.6), (2.2, y, ARM_Z + 3.6)], .14, DARK, 5)
    down = facing((0, CY, ARM_Z), (0, 0, -1))
    lathe(bm, down, [(2.9, -2.6), (3.2, -1.8), (3.2, 2.2), (2.5, 3.0), (2.5, 8.2), (2.7, 8.3), (2.7, 9.0), (2.2, 9.1)], 22, lambda i, k: (TERRA if n == 1 else INDIGO) if i == 1 else GOLD if i in (5, 6) else HULL)
    for k in range(6):
        window(bm, down @ Matrix.Rotation(TAU * k / 6, 4, "Z") @ Matrix.Translation((2.46, 0, 5.4)) @ Matrix.Rotation(math.pi / 2, 4, "Y"), .9, .5)
    for k in range(3):                           # approach lights: three across, so a pilot can level by eye
        for e in (-1, 1):
            box(bm, down @ Matrix.Translation((e * 3.3, 0, -.6 + k)), (.3, .5, .4), LIGHT)
    finish(bm, f"Berth_{n:02d}_Arm", berth)
    bm = bmesh.new()                             # telescoping gangway with the shared docking collar
    lathe(bm, Matrix(), [(1.95, -4.4), (1.95, -.9), (2.05, -.8), (2.05, -.35), (1.3, -.25)], 20, lambda i, k: GOLD if i == 2 else ALLOY if i else HULL)
    collar(bm, Matrix.Translation((0, 0, -.30)))
    seat = down @ Vector((0, 0, DROP))
    g = finish(bm, f"Berth_{n:02d}_Gangway", berth, seat + Vector((0, 0, 3.0)), down.to_euler())
    gang.append((g, n, seat))
    pointer(f"Port_{n:02d}", g, (0, 0, 0), (0, 0, 1), (0, 1, 0))
    for k in range(3):                           # clamps: jaws that swing in under the ship's collar
        a = TAU * k / 3 + math.pi / 2
        b = bmesh.new()
        block(b, (-.35, -.25, -.3), (.35, .25, 1.5), ALLOY)
        block(b, (-1.0, -.22, 1.2), (.35, .22, 1.62), GOLD)
        tube(b, [(0, -.45, 0), (0, .45, 0)], .30, DARK, 10)
        j = finish(b, f"Berth_{n:02d}_Clamp_{k + 1}", g, (2.35 * math.cos(a), 2.35 * math.sin(a), -.55), (0, 0, a))
        jaws.append((j, n, a))
    rest = seat - DOCK_TOP                       # a Lamp Unbroken hanging from its own upper collar
    turn_ = (0, -1, 0)
    for nm, dz in (("Rest", 0), ("Approach", -40), ("Hold", -90)):
        pointer(f"Dock_{n:02d}_{nm}", root, rest + Vector((0, 0, dz)), turn_)
    hull_box(f"Trigger_{n:02d}", (-5, CY - 5, seat.z - 8), (5, CY + 5, seat.z + .5), root)
    hull_box(f"Collision_Berth_{n:02d}_Arm", (-3.2, min(s * (CL + 2), CY + s * 4), ARM_Z - 2.3), (3.2, max(s * (CL + 2), CY + s * 4), ARM_Z + 3.9), berth)
    hull_box(f"Collision_Berth_{n:02d}_Gangway", (-2.1, -2.1, -4.4), (2.1, 2.1, -.05), g)

# ---------------------------------------------------------------- outside: airlock with a walkway on top, projectors, thrusters, antennas, lights
bm = bmesh.new()
TOPZ = CR + .1
airlock(bm, facing((0, -4.6, TOPZ + .06), (0, -1, 0), (0, 0, 1)), root, 2.4)
block(bm, (-1.2, -4.5, TOPZ - 1.0), (1.2, -1.9, TOPZ + .06), ALLOY)


def arch(y, w, h, c):
    """Round-shouldered outline of the airlock's pressure shell at one station along the hull."""
    pts = [(w, -.6)] + [(w - c + c * math.cos(math.pi / 2 * q / 6), h - c + c * math.sin(math.pi / 2 * q / 6)) for q in range(7)]
    return [Vector((x, y, TOPZ + z)) for x, z in pts + [(-x, z) for x, z in reversed(pts)]]


loft(bm, [arch(-4.57, 1.12, 2.72, .50), arch(-4.57, 1.38, 3.02, .66), arch(-4.40, 1.44, 3.08, .70), arch(-2.6, 1.44, 3.08, .74), arch(-1.5, 1.34, 2.75, .90), arch(-.6, 1.10, 1.9, .85), arch(.2, .75, .7, .5)],
     lambda i, k: GOLD if i == 1 else TERRA if i == 3 and 3 < k < 12 else HULL, caps=False)
for q in range(4):
    block(bm, (-1.3, -10.6 + q * 1.5, TOPZ - .5), (1.3, -9.2 + q * 1.5, TOPZ + .04), TERRA if q == 1 else ALLOY)
handline(bm, [Vector((1.5, -10.6 + q * 2.0, TOPZ)) for q in range(4)], (0, 0, 1))
for s in (-1, 1):
    for k, th in enumerate((math.radians(64), math.radians(116))):         # beam projectors on the outer frames
        n_ = polar(1, th, 0)
        c = n_ * (bandr(46) + 1.0) + Vector((0, s * 46, 0))
        tube(bm, [n_ * (bandr(46) - 1.4) + Vector((0, s * 46, 0)), c], .5, HULL, 10)
        m = facing(c, n_, (0, s, 0))
        lathe(bm, m, [(.6, -.4), (1.4, 0), (1.5, .9), (1.0, 1.6), (.1, 1.8)], 16, lambda i, q: GOLD if i == 1 else HULL)
        lathe(bm, m @ Matrix.Translation((0, .8, .8)) @ AFT, [(.6, 0), (.6, 1.1), (.46, 1.2), (.46, 2.4), (.58, 2.5), (.58, 3.0), (.44, 3.0), (.40, 2.8), (.02, 2.85)], 14, lambda i, q: (DARK, DARK, ALLOY, GOLD, HULL, FIELD, DARK, DRIVE)[i])
        pointer(f"Muzzle_{(s > 0) * 2 + k + 1:02d}", root, m @ Vector((0, 3.95, .8)), m.to_3x3() @ Vector((0, 1, 0)))
    for th in (math.radians(20), math.radians(160), math.radians(200), math.radians(340)):      # station-keeping thrusters
        n_ = polar(1, th, 0)
        thrusters(bm, facing(n_ * (CR - .2) + Vector((0, s * 67.4, 0)), n_), 2.2, (0, 1, 2) if s > 0 else (0, 2, 3))
    tube(bm, [(0, s * 58, CR - .3), (0, s * 58, CR + 13)], .30, ALLOY, 8)
    tube(bm, [(0, s * 58, CR + 13), (0, s * 58, CR + 25)], [.16, .05], DARK, 6)
    for z in (4, 8, 12):
        tube(bm, [(-2.2, s * 58, CR + z), (2.2, s * 58, CR + z)], .09, GOLD, 5)
finish(bm, "OutsideFittings", root)
for i, (p, d) in enumerate(jets):
    pointer(f"RCS_{i + 1:02d}", root, p, d)
for i, (p, d) in enumerate(grabs):
    pointer(f"Grab_{i + 1:02d}", root, p, d, (0, 1, 0)).empty_display_size = .2
beacons = []
for i, (x, y, z, c) in enumerate(((3.4, -134, ARM_Z, RED), (-3.4, -134, ARM_Z, GREEN), (3.4, 134, ARM_Z, RED), (-3.4, 134, ARM_Z, GREEN), (0, -58, CR + 25, WHITE), (0, 58, CR + 25, WHITE))):
    b = bmesh.new()
    lathe(b, Matrix(), [(.15, -.2), (.42, 0), (.42, .3), (.2, .55)], 10, c)
    beacons.append(finish(b, f"Beacon_{i + 1}", root, (x, y, z), (0, math.copysign(math.pi / 2, x) if x else 0, 0)))
dishes = []
for s in (-1, 1):
    b = bmesh.new()
    lathe(b, Matrix(), [(.5, -1.0), (.5, .3)], 10, DARK)
    t = Matrix.Translation((0, 0, .8)) @ Matrix.Rotation(math.radians(50), 4, "X")
    lathe(b, t, [(.5, -.6), (.8, -.1), (2.4, .4), (3.7, 1.25), (3.8, 1.35), (3.6, 1.35), (2.3, .6), (.3, .2)], 24, lambda i, k: HULL if i < 4 else ALLOY)
    for k in range(3):
        a = TAU * k / 3
        tube(b, [t @ Vector((3.1 * math.cos(a), 3.1 * math.sin(a), 1.0)), t @ Vector((0, 0, 3.2))], .07, DARK, 4)
    lathe(b, t, [(.2, 3.0), (.4, 3.2), (.4, 3.6), (.15, 3.8)], 10, GOLD)
    dishes.append(finish(b, f"Dish_{1 if s < 0 else 2}", root, (0, s * 31, CR + 20.2 + 6), (0, 0, 0)))
bm = bmesh.new()
for s in (-1, 1):
    tube(bm, [(0, s * 31, CR - .4), (0, s * 31, CR + 25.4)], .42, ALLOY, 8)
finish(bm, "DishMasts", root)

hull("Collision_Commons", [polar(CR, TAU * k / 14, y) for y in (-CL, CL) for k in range(14)], root)
for i, th in enumerate((38, 90, 142)):
    for j, y in enumerate((-49, -17, 17, 49)):
        c = polar(MOD, math.radians(th), y)
        hull(f"Collision_Habitat_{i * 4 + j + 1:02d}", [c + Vector((5.4 * math.cos(TAU * k / 8), e * 12.6, 5.4 * math.sin(TAU * k / 8))) for e in (-1, 1) for k in range(8)], root)
for s in (-1, 1):
    for j, y in enumerate((-36, 36)):
        hull(f"Collision_Farm_{'Port' if s > 0 else 'Stbd'}_{j + 1}", [Vector((s * 20.2 + 5.8 * math.cos(TAU * k / 8), y + e * 22, -2 + 5.8 * math.sin(TAU * k / 8))) for e in (-1, 1) for k in range(8)], root)
for k in range(6):                               # each band in five short convex pieces
    a0 = math.radians(60 * k)
    for q in range(5):
        pts = []
        for t in (q / 5, (q + .5) / 5, (q + 1) / 5):
            y = -BL + 2 * BL * t
            for v in (-1, 1):
                for u in (-.5, .8):
                    pts.append(polar(bandr(y) + u, a0 + TWIST * y / BL + v * .125, y - v * 2.2))
        hull(f"Collision_Band_{k + 1}_{q + 1}", pts, root)

unwrap(tree(root))
for i, ob in enumerate(beacons):
    keys(ob, "Idle", "scale", range(1, 242, 6), lambda f: Vector((1, 1, 1)) * (.7 + .8 * max(0, math.sin(TAU * 2 * (f - 1) / 240 + (i % 2) * math.pi)) ** 3))
for i, ob in enumerate(dishes):
    keys(ob, "Idle", "rotation_euler", range(1, 242, 12), lambda f: Vector((0, 0, math.radians(30) * math.sin(TAU * (f - 1) / 240 + i))))
for ob, n, seat in gang:
    keys(ob, f"Berth_{n:02d}_Gangway", "location", range(1, 62, 5), lambda f: seat + Vector((0, 0, 3.0 * (1 - smooth(1, 61, f)))))
for ob, n, a in jaws:
    ob.rotation_euler = (0, math.radians(-62), a)
    keys(ob, f"Berth_{n:02d}_Clamps", "rotation_euler", range(1, 38, 4), lambda f: Vector((0, math.radians(62) * (smooth(1, 37, f) - 1), a)))
for ob, n, shut, wide in bay_doors:
    keys(ob, f"Bay_{n:02d}_Door_Open", "location", range(1, 62, 5), lambda f: shut.lerp(Vector((shut.x, wide, shut.z)), smooth(1, 61, f)))
for i, (ob, shut, slide) in enumerate(locks):
    keys(ob, f"Airlock_{i + 1:02d}_Open", "location", range(1, 38, 6), lambda f: shut + slide * smooth(1, 37, f))
export("returning_place.glb", root)
parts = {}
for ob in tree(root):
    if ob.type == "MESH" and not ob.name.startswith(("Collision_", "Trigger_")):
        ob.data.calc_loop_triangles()
        parts[ob.name.split("_")[0]] = parts.get(ob.name.split("_")[0], 0) + len(ob.data.loop_triangles)
print("CHECK parts", sorted(parts.items(), key=lambda q: -q[1])[:14])
print("BUILD OK triangles:", triangles(tree(root)), "materials:", len({m.name for o in tree(root) if o.type == "MESH" for m in o.data.materials}))

# ---------------------------------------------------------------- presentation: two ships and a craft from their own files
studio()
sun("Key", (-.30, .80, -.55), 3.9, (1, .92, .82))
sun("Rim", (.45, -.75, -.15), 1.3, (.45, .62, 1))
sun("Bounce", (-.1, .3, 1), .6, (.55, .62, .95), 30, False)
sun("Fill", (-.8, .1, -.1), .65, (.70, .76, 1), 30, False)
for y in (-44, -15, 15, 44):
    for deg in (64, 116, 14, 166):
        lamp("Worklight", polar(28.5, math.radians(deg), y), 5200, (1, .66, .38), 1.2)
for s in (-1, 1):
    for x in (6, 11, 16):
        lamp("Baylight", (s * x, 0, BZ + 3.1), 520, (1, .80, .58), .8)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "returning_place.blend"))


def bring(file, top_name, place, clips):
    """Loads a finished asset for the picture and sets which of its clips are shown."""
    with bpy.data.libraries.load(os.path.join(HERE, file)) as (src, dst):
        skip = ("Collision", "Trigger", "Camera", "Key", "Rim", "Bounce", "Fill", "Worklight", "Baylight", "Drivelight", "Fieldlight", "Stern", "Beam_C", "Beam_E", "Shield", "Torpedo", "Tractor_S", "Tractor_R", "TractorBeam")
        dst.objects = [n for n in src.objects if n.startswith("ShieldBand") or not n.startswith(skip)]
    out = []
    for ob in dst.objects:
        scene.collection.objects.link(ob)
        out.append(ob)
        if ob.animation_data:
            for t in ob.animation_data.nla_tracks:
                t.mute = t.name not in clips
        if ob.parent is None:
            ember = ob.name.startswith("CarriedEmber")
            for p, want in place:
                if ember == want:
                    ob.matrix_world = p
    return out


D1, D2 = bpy.data.objects["Dock_01_Rest"].matrix_world.copy(), bpy.data.objects["Dock_02_Rest"].matrix_world.copy()
show("Bay_01_Door_Open", "Bay_02_Door_Open", "Airlock_01_Open")
if not VIEWS or any(v in ("15", "17", "18", "16", "check_bay") for v in VIEWS):
    out1 = Matrix.Translation((46, -3, BZ + 1.5)) @ Matrix.Rotation(-math.pi / 2, 4, "Z")
    a = bring("lamp_unbroken.blend", "LampUnbroken", ((D1, False), (out1, True)), ("Idle",))
    b = bring("lamp_unbroken.blend", "LampUnbroken", ((D2, False), (Matrix.Translation((0, 0, -900)), True)), ("Idle",))
    ships = a + b
else:
    ships = []
for ob in ships:
    ob.hide_render = True
shoot("15_station_hero", (215, -246, 110), (6, -14, -4), 61, 47)
shoot("16_station_top", (0, 0, 370), None, 61, 44, flat=True)
for ob in ships:
    ob.hide_render = False
show("Bay_01_Door_Open", "Bay_02_Door_Open", "Berth_01_Gangway", "Berth_01_Clamps", "Berth_02_Gangway", "Berth_02_Clamps")
shoot("17_station_docked", (275, -262, 92), (0, -4, -16), 61, 37)
shoot("18_station_berth", (62, -186, 14), (0, -122, -10), 61, 32)
shoot("check_bay", (56, -17, -11), (12, 0, -16.8), 61, 54)
shoot("check_airlock", (9, -19, 20), (0, -6, 12.5), 61, 50)
