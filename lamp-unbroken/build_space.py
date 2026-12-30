"""Builds what the Kindled have left between the stars: an abandoned ship, a beacon and two satellites.

Run:  python ../tools/run_blender.py build_space.py [--views 33,34,35 --draft]

space/derelict.glb     the Patient Hand, one of the first ships of the exile, dark for sixty years. One way in: Entry_01, the bow
                       door, hanging open onto a hall with its circle of seats. Clip Derelict_Idle: a last lamp falters, cups drift.
space/beacon.glb       a way-marker for people finding their way home. Clip Beacon_Pulse, a loop of 3 s. Panel at Interact_01.
space/satellite_a.glb  relay: two great ribbed dishes pass voices between the towns and the ships. Clip Idle.
space/satellite_b.glb  stone watcher: a shaded telescope and three ranging heads follow the fragments of the home world's ring.
                       Clip Idle.
All run on sealed reactor cells with finned radiators. Metres. Also writes space/space.blend and renders/33 to 35.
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


from mathutils import noise as mnoise
HULL = material("Faded linen", (.40, .37, .32), .2, .75)
ALLOY = material("Worn alloy", (.34, .32, .30), .92, .42)
TERRA = material("Terracotta coating", (.30, .085, .040), .2, .62)
INDIGO = material("Indigo coating", (.045, .070, .220), .2, .58)
DARK = material("Structural dark", (.050, .050, .055), .40, .55)
GOLD = material("Gold weld and sealant", (.85, .52, .15), .9, .36)
LINEN = material("Hull linen", (.60, .53, .42), .25, .46)
SCORCH = material("Scorched metal", (.030, .025, .022), .3, .85)
TORN = material("Torn bright edge", (.42, .38, .34), .95, .38)
RIB = material("Inner frame", (.24, .20, .15), .55, .55)
LINING = material("Inner lining", (.36, .31, .24), .05, .8)
COPPER = material("Pipes and wiring", (.45, .20, .075), .85, .40)
BLANKET = material("Cloth indigo", (.035, .045, .16), 0, .9)
DEAD = material("Lights out", (.045, .040, .038), .2, .35)
LIGHT = material("Cabin light", (1.0, .72, .42), 0, .5, 2.4, (1.0, .64, .32))
DRIVE = material("Candle glow", (1.0, .30, .04), 0, .5, 3.0, (1.0, .25, .025))
FIELD = material("Indigo edge glow", (.06, .05, .85), 0, .5, 1.8, (.045, .035, 1.0))
rng = random.Random(77)
rough = lambda p, s, seed: mnoise.noise(Vector(p) * s + Vector((seed * 7.3, seed * 1.7, -seed * 3.1)))


class Bite:
    """A rough hollow: true distance to the torn edge is roughly depth(p), negative inside."""

    def __init__(self, c, r, seed, squash=(1, 1, 1), jag=.30):
        self.c, self.r, self.seed, self.q, self.jag = Vector(c), r, seed, Vector(squash), jag

    def depth(self, p):
        d = Vector(((p.x - self.c.x) / self.q.x, (p.y - self.c.y) / self.q.y, (p.z - self.c.z) / self.q.z))
        return d.length - self.r * (1 + self.jag * rough(p, .55, self.seed) + self.jag * .55 * rough(p, 1.7, self.seed + 3))


def soot_ready(ob):
    """Every mesh carries a Soot colour, white where clean, that multiplies its paint; the game reads it as COLOR_0."""
    if ob.type != "MESH" or ob.name.startswith(("Collision", "Trigger")):
        return
    if "Soot" not in ob.data.color_attributes:
        c = ob.data.color_attributes.new("Soot", "BYTE_COLOR", "CORNER")
        c.data.foreach_set("color", [1.0] * (4 * len(c.data)))
    ob.data.color_attributes.active_color = ob.data.color_attributes["Soot"]
    for m in ob.data.materials:
        if not m or not m.use_nodes or "SootMix" in m.node_tree.nodes or "Principled BSDF" not in m.node_tree.nodes:
            continue
        t, b = m.node_tree, m.node_tree.nodes["Principled BSDF"].inputs["Base Color"]
        mix, col = t.nodes.new("ShaderNodeMix"), t.nodes.new("ShaderNodeVertexColor")
        mix.name, mix.data_type, mix.blend_type, col.layer_name = "SootMix", "RGBA", "MULTIPLY", "Soot"
        mix.inputs[0].default_value = 1
        if b.links:
            t.links.new(b.links[0].from_socket, mix.inputs[6])
        else:
            mix.inputs[6].default_value = b.default_value
        t.links.new(col.outputs["Color"], mix.inputs[7])
        t.links.new(mix.outputs[2], b)


def tear(mesh, matrix, bites, fine=.42, mark=1.5, curl=.16):
    """Removes everything inside the hollows, leaves torn, bent, scorched edges. Returns the number of faces removed."""
    bm = bmesh.new()
    bm.from_mesh(mesh)
    depth = lambda p: min(b.depth(p) for b in bites)
    co = lambda v: matrix @ v.co
    if not any(depth(co(v)) < mark + 3 for v in bm.verts):
        bm.free()
        return 0
    for limit in (2.6, 1.3):                         # facets small enough for the soot to fade across them
        cut = [e for e in bm.edges if e.calc_length() > limit and min(depth(co(v)) for v in e.verts) < limit * 1.6]
        if cut and len(cut) < 4000:
            bmesh.ops.subdivide_edges(bm, edges=cut, cuts=1, use_grid_fill=True)
            bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    for limit in (fine * 5, fine * 2.2, fine):       # finer and finer facets toward the edge only
        cut = [e for e in bm.edges if e.calc_length() > limit and min(abs(depth(matrix @ ((e.verts[0].co + e.verts[1].co) / 2))), abs(depth(co(e.verts[0]))), abs(depth(co(e.verts[1])))) < e.calc_length() * .8]
        if cut and len(cut) < 6000:
            bmesh.ops.subdivide_edges(bm, edges=cut, cuts=1, use_grid_fill=True)
            bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    gone = [f for f in bm.faces if depth(matrix @ f.calc_center_median()) < 0]
    n = len(gone)
    before = {e for e in bm.edges if e.is_boundary}
    bmesh.ops.delete(bm, geom=gone, context="FACES")
    slot = {}
    for m in (SCORCH, TORN):
        if MATS[m].name not in [q.name for q in mesh.materials]:
            mesh.materials.append(MATS[m])
        slot[m] = [q.name for q in mesh.materials].index(MATS[m].name)
    if n:
        inv = matrix.inverted().to_3x3()
        rim = {v for e in bm.edges if e.is_boundary and e not in before for v in e.verts}
        for f in bm.faces:
            if any(v in rim for v in f.verts) and depth(matrix @ f.calc_center_median()) < .30 and rng.random() < .22:
                f.material_index = slot[TORN]
        layer = bm.loops.layers.color.get("Soot") or bm.loops.layers.color.new("Soot")
        for f in bm.faces:
            for l in f.loops:                    # densest at the edge, then thinning outward with a slightly uneven reach
                p = co(l.vert)
                reach = mark * (1.15 + .35 * rough(p, .5, 5))
                k = 1 - .95 * math.exp(-(max(depth(p), 0) / reach) ** 1.3)
                l[layer] = (k, k * .985, k * .96, 1)
        for v in rim:                            # petals bent by the blast
            p = co(v)
            w = Vector((rough(p, .9, 21), rough(p, .9, 22), rough(p, .9, 23)))
            v.co += inv @ (w * curl * 2.2)
    bm.to_mesh(mesh)
    bm.free()
    return n


def loose(bm, at, out, seed, n=7, size=1.0):
    """Frayed cables, bent beams and pipe ends standing out of a hole."""
    r2, out = random.Random(seed), Vector(out).normalized()
    a = out.orthogonal().normalized()
    b = out.cross(a)
    for i in range(n):
        p = Vector(at) + (a * r2.uniform(-1, 1) + b * r2.uniform(-1, 1)) * 1.3 * size - out * .8 * size
        d = (out + a * r2.uniform(-.7, .7) + b * r2.uniform(-.7, .7)).normalized()
        L = r2.uniform(1.0, 2.3) * size
        pts = [p + d * L * t / 4 + (a * math.sin(i + t * 1.3) + b * math.cos(i * 2 + t)) * .10 * t * size for t in range(5)]
        if i % 3 == 0:
            for q, w in enumerate((.10, .07)):
                tube(bm, [pts[0], pts[2], pts[4]], [w * size * 1.3, w * size, w * size * .6], RIB if q else SCORCH, 4)
        else:
            tube(bm, pts, (.030 if i % 3 == 1 else .055) * size, COPPER, 5)


def sleeve(bm, matrix, prof, sides, mat):
    """A turned part that stays open at both ends."""
    loft(bm, [[matrix @ Vector((r * math.cos(TAU * k / sides), r * math.sin(TAU * k / sides), h)) for k in range(sides)] for r, h in prof], mat, caps=False)


def curved_band(bm, rad, y0, y1, a0, turn, half, tone, joints=6, n=24, rise=.16, axis="Y"):
    """A bowed metal band with raised edges, plate joints and one gold mend, like those of the great ships."""
    def at(t, v, up):
        y = y0 + (y1 - y0) * t
        h = half * (.45 + .55 * math.sin(math.pi * min(max(t, .03), .97)) ** .5)
        r = rad(t) + up
        p = polar(r, a0 + turn * t + v * h / r, y)
        return p if axis == "Y" else Vector((p.x, p.z, p.y))
    loft(bm, [[at(i / n, v, u) for v, u in ((-1, -rise * .4), (-1, rise * .5), (-.9, rise), (.9, rise), (1, rise * .5), (1, -rise * .4))] for i in range(n + 1)], lambda i, k: tone if k == 2 else ALLOY if k in (1, 3) else DARK)
    for q in range(1, joints):
        pts = [at(q / joints, v, rise) for v in (-.88, -.3, .3, .88)]
        gold = q == joints // 2
        loft(bm, [[p + (at(q / joints + d, 0, rise + u) - at(q / joints, 0, rise)) for d, u in ((-.006 * (2 if gold else 1), -.02), (.006 * (2 if gold else 1), -.02), (.004, rise * .3), (-.004, rise * .3))] for p in pts], GOLD if gold else DARK)
    return at


def cell(bm, m, r, h, fins=10, tone=LINEN):
    """Sealed reactor cell with upright radiator fins; m has Z along its axis."""
    lathe(bm, m, [(r * .55, 0), (r, h * .10), (r, h * .30), (r * .92, h * .32), (r * .92, h * .72), (r, h * .74), (r, h * .90), (r * .5, h)], 16, lambda i, k: GOLD if i in (2, 4) else DARK if i == 3 else tone)
    for k in range(fins):
        a = m @ Matrix.Rotation(TAU * k / fins, 4, "Z")
        loft(bm, [[a @ Vector((x, y, z)) for x, z in ((r * .9, h * .34), (r * 1.75, h * .42), (r * 1.75, h * .64), (r * .9, h * .70))] for y in (-.03 * r, .03 * r)], ALLOY)


def dish(bm, m, r, ribs=12, tone=LINEN):
    """Ribbed dish with feed; m has Z along the beam."""
    prof = [(r * .10, .0), (r * .35, r * .05), (r * .65, r * .17), (r * .92, r * .35), (r, r * .42), (r * .99, r * .45), (r * .90, r * .38), (r * .62, r * .20), (r * .30, r * .08), (r * .06, r * .04)]
    lathe(bm, m, prof, 28, lambda i, k: GOLD if i == 4 else ALLOY if i in (3, 8) else tone if i < 3 else (LINEN if k % 7 else ALLOY))
    for k in range(ribs):
        a = m @ Matrix.Rotation(TAU * k / ribs, 4, "Z")
        tube(bm, [a @ Vector((r * .12, 0, -.05 * r)), a @ Vector((r * .5, 0, r * .06)), a @ Vector((r * .97, 0, r * .37))], r * .014, DARK, 4)
    for k in range(3):
        a = m @ Matrix.Rotation(TAU * k / 3 + .3, 4, "Z")
        tube(bm, [a @ Vector((r * .70, 0, r * .24)), a @ Vector((r * .05, 0, r * .80))], r * .013, ALLOY, 5)
    lathe(bm, m, [(r * .04, r * .70), (r * .09, r * .74), (r * .09, r * .86), (r * .04, r * .90)], 12, TERRA)
    lathe(bm, m, [(r * .16, -r * .22), (r * .20, -r * .18), (r * .20, -r * .04), (r * .12, .0)], 14, DARK)


# ================================================================ the Patient Hand: 41 m, one hall, four plain bands, three engines
old = empty("Derelict")
R1, YA, YB = 3.7, -13.0, 5.0                     # main hull
FLOOR = -1.18
wounds = [Bite((2.6, 1.2, 2.7), 1.5, 3, jag=.35), Bite((-7.2, 9.5, 3.4), 2.4, 5), Bite((3.4, 19.5, -2.2), 1.5, 8), Bite((6.2, -6.0, -4.4), 1.8, 9)]
bm = bmesh.new()
prof = [(1.32, YA - .1), (2.2, YA + .12), (3.2, YA + .75), (R1, YA + 1.7)]
for q in range(1, 6):
    y = YA + 1.7 + (YB - YA - 3.4) * q / 6
    prof += [(R1, y - .08), (R1 - .09, y), (R1, y + .08)]
prof += [(R1, YB - 1.7), (3.2, YB - .75), (2.2, YB - .12), (1.0, YB)]
lathe(bm, AFT, prof, 30, lambda i, k: DARK if min(prof[i][0], prof[i + 1][0]) == R1 - .09 else ALLOY if i < 2 or i > len(prof) - 4 else TERRA if 6 <= i <= 8 and k % 15 < 11 else ALLOY if (i * 5 + k) % 17 == 0 else HULL)
bm.faces.ensure_lookup_table()                   # open the bow end: this is the way in
bmesh.ops.delete(bm, geom=[f for f in bm.faces if all(abs(v.co.y - (YA - .1)) < 1e-4 for v in f.verts)], context="FACES_ONLY")
for a in (.35, 2.8):                             # dark windows with their frames still whole
    for y in (-9.6, -7.9, -4.4, -2.6, -.9):
        n = Vector((math.cos(a), 0, math.sin(a)))
        m = facing(n * (R1 - .02) + Vector((0, y, 0)), n)
        loft(bm, [[m @ Vector((x * k, yy * k, z)) for x, yy in ((-.5, -.2), (-.36, -.34), (.36, -.34), (.5, -.2), (.5, .2), (.36, .34), (-.36, .34), (-.5, .2))] for k, z in ((1.2, -.05), (1.05, .13), (.86, .03))], lambda i, k: DEAD if i == 1 else DARK)
hull_ob = finish(bm, "Derelict_Hull", old)
bm = bmesh.new()                                 # bow door frame, twelve bolts, grab rails
sleeve(bm, AFT, [(1.15, YA + .30), (1.15, YA - .42), (1.32, YA - .50), (1.62, YA - .50), (1.70, YA - .34), (1.70, YA + .15)], 28, lambda i, k: DARK if i == 0 else GOLD if i == 2 else ALLOY)
for k in range(12):
    lathe(bm, Matrix.Translation(polar(1.47, TAU * k / 12, YA - .49)) @ AFT.inverted(), [(.06, 0), (.06, .06), (.03, .08)], 8, DARK)
for s in (-1, 1):
    tube(bm, [(s * 1.85, YA + .05, -.7), (s * 2.0, YA - .40, -.7), (s * 2.0, YA - .40, .7), (s * 1.85, YA + .05, .7)], .045, GOLD, 6)
finish(bm, "Derelict_EntryFrame", old)
bm = bmesh.new()                                 # the door itself, sprung and hanging by its hinge
lathe(bm, AFT, [(.30, -.16), (.95, -.12), (1.22, -.03), (1.22, .10), (.8, .16)], 24, lambda i, k: TERRA if i == 1 else GOLD if i == 2 else ALLOY)
box(bm, Matrix.Translation((0, -.17, 0)), (.9, .06, .10), DARK)
tube(bm, [(1.22, 0, -.25), (1.22, 0, .25)], .09, DARK, 8)
entry_door = finish(bm, "Derelict_Door", old, (-1.86, YA - 1.55, .05), (.10, -.08, math.radians(-74)))

bm = bmesh.new()                                 # the hall: lining, frames, deck, bulkhead with a doorway, dead circle of seats
IR = R1 - .24
ys = [YA + .9, -10.1, -7.9, -5.7, -3.5, -1.3, .9, 3.6]
rr = lambda y: IR - .75 if y < YA + 1 else IR - .1 if y > 3 else IR
for a, b in zip(ys, ys[1:]):
    loft(bm, [[polar(r_, TAU * (k + .5) / 26, y) for k in range(26)] for y, r_ in ((a + .08, rr(a)), (b - .08, rr(b)))], lambda i, k: RIB if k % 13 == 4 else TERRA if (k in (1, 11) and a > -6) else LINING, caps=False)
for y in ys:
    loft(bm, [[polar(rr(y) + o, TAU * k / 30, y + dy) for o, dy in ((.16, -.07), (-.10, -.10), (-.10, .10), (.16, .07))] for k in range(30)], RIB, closed=True)
wide = math.sqrt((IR - .05) ** 2 - FLOOR ** 2)
for q, (a, b) in enumerate(zip([-12.6, *ys[1:]], ys[1:])):
    for s in range(4):
        w = wide * (.60 if a < -12 else 1)
        if (q, s) == (4, 2):                     # one plate has lifted
            box(bm, Matrix.Translation((w * .28, (a + b) / 2 - .2, FLOOR + .35)) @ Matrix.Rotation(.5, 4, "X") @ Matrix.Rotation(.3, 4, "Y"), (w / 2 - .04, b - a - .1, .05), ALLOY)
            continue
        block(bm, (-w + w * s / 2 + .02, a + .02, FLOOR - .06), (-w + w * (s + 1) / 2 - .02, b - .02, FLOOR), ALLOY if (q + s) % 5 else TERRA)
for x in (-1.8, -.6, .6, 1.8):
    block(bm, (x - .06, -11.8, FLOOR - .32), (x + .06, 3.4, FLOOR - .06), RIB)
for s in (-1, 1):                                # aft bulkhead and doorway to the machinery room
    block(bm, (min(s * .62, s * 3.2), -1.35, FLOOR), (max(s * .62, s * 3.2), -1.25, 1.35), LINING)
    block(bm, (min(s * .62, s * .74), -1.42, FLOOR), (max(s * .62, s * .74), -1.18, 1.0), GOLD)
block(bm, (-3.0, -1.35, 1.0), (3.0, -1.25, 2.4), LINING)
HUB = Vector((0, -6.4, FLOOR))
lathe(bm, Matrix.Translation(HUB), [(.95, 0), (.95, .012), (.02, .014)], 28, lambda i, k: BLANKET if k % 4 == 0 else LINING)
for k in range(5):
    a = math.radians(90 + 72 * k)
    o = Vector((math.cos(a), math.sin(a), 0))
    m = Matrix.Translation(HUB + o * 1.75) @ Matrix.Rotation(a - math.pi / 2, 4, "Z")
    if k == 3:                                   # one seat tore loose
        m = Matrix.Translation(HUB + Vector((1.5, -.9, 1.25))) @ Matrix.Rotation(1.1, 4, "X") @ Matrix.Rotation(.7, 4, "Z")
    for s in (-1, 1):
        tube(bm, [m @ Vector(p) for p in ((s * .30, -.18, 0), (s * .30, -.16, .30), (s * .30, .20, .30), (s * .30, .24, 0))], .026, DARK, 7)
    loft(bm, [[m @ Vector((x * k_, y * k_, z)) for x, y in ((-.36, -.24), (.36, -.24), (.36, .24), (-.36, .24))] for z, k_ in ((.31, .94), (.34, 1), (.38, 1), (.41, .94))], TERRA if k % 2 else BLANKET)
    loft(bm, [[m @ Vector((x * k_, y, .68 + z * k_)) for x, z in ((-.34, -.24), (.34, -.24), (.34, .24), (-.34, .24))] for y, k_ in ((.20, .94), (.23, 1), (.27, 1), (.30, .94))], TERRA if k % 2 else BLANKET)
    if k == 0:
        tube(bm, [m @ Vector(p) for p in ((-.28, .195, .88), (-.1, .19, .76), (.02, .19, .70), (.12, .19, .56), (.27, .195, .50))], .010, GOLD, 6)
    c = Matrix.Translation(HUB + o * 1.05) @ Matrix.Rotation(a - math.pi / 2, 4, "Z")
    lathe(bm, c, [(.13, 0), (.05, .05), (.05, .58), (.12, .64)], 10, DARK)
    f = c @ Matrix.Translation((0, 0, .70)) @ Matrix.Rotation(.42, 4, "X")
    loft(bm, [[f @ Vector((x * k_, y * k_, z)) for x, y in ((-.34, -.08), (-.26, -.16), (.26, -.16), (.34, -.08), (.34, .08), (.26, .16), (-.26, .16), (-.34, .08))] for k_, z in ((.8, -.08), (1, 0), (.95, .03))], HULL if k % 2 else ALLOY)
    box(bm, f @ Matrix.Translation((0, .02, .035)), (.42, .18, .012), DEAD)
for s in (-1, 1):                                # bunks, lockers, frozen seedlings
    for i, y in enumerate((-10.9, -9.0, -3.2)):
        x = s * (2.45 if i else 2.15)
        for z in (FLOOR + .35, FLOOR + 1.30):
            block(bm, (x - .45, y - .85, z), (x + .45, y + .85, z + .08), RIB)
            block(bm, (x - .40, y - .80, z + .08), (x + .40, y + .80, z + .20), BLANKET if (i + s) % 2 else LINING)
        for yy in (y - .85, y + .85):
            block(bm, (x - s * .45 - .03, yy - .03, FLOOR), (x - s * .45 + .03, yy + .03, FLOOR + 1.9), GOLD if i == 1 else RIB)
    for i in range(4):
        c = Vector((s * 2.72, -7.6 + i * .42, FLOOR + .72))
        lathe(bm, Matrix.Translation(c), [(.06, 0), (.09, .14), (.07, .14), (.02, .10)], 10, TERRA)
        for q in range(4):
            d = Vector((math.cos(q * 1.6 + i), math.sin(q * 1.6 + i), 0))
            tube(bm, [c + Vector((0, 0, .1)), c + d * .05 + Vector((0, 0, .20)), c + d * .11 + Vector((0, 0, .15))], [.006, .005, .002], LINING, 4)
    block(bm, (min(s * 2.45, s * 3.05), -7.9, FLOOR), (max(s * 2.45, s * 3.05), -6.1, FLOOR + .72), HULL)
for q, (a, r_) in enumerate(((.95, .10), (1.25, .07), (1.62, .13), (2.0, .06), (2.3, .09))):
    p = polar(IR - .30, a, 0)
    tube(bm, [p + Vector((0, y, 0)) for y in (-11.6, -6, 3.2)], r_, COPPER if q % 2 == 0 else RIB, 8)
lathe(bm, Matrix.Translation((0, 1.4, FLOOR)), [(.85, 0), (.95, .1), (.95, 1.6), (.7, 1.9), (.2, 2.0)], 18, lambda i, k: DARK if i != 1 else TERRA if k % 6 == 0 else ALLOY)      # cold heart of the ship
for k in range(6):
    tube(bm, [Vector((0, 1.4, 0)) + Vector((math.cos(k * 1.05) * .9, math.sin(k * 1.05) * .9, -.4)), Vector((math.cos(k * 1.05) * 1.8, 1.4 + math.sin(k * 1.05) * 1.5, .3 + .3 * (k % 2))), polar(IR - .3, .6 + k * .36, 1.4)], .06, COPPER, 6)
finish(bm, "Derelict_Interior", old)
lamp_mesh = bmesh.new()
box(lamp_mesh, Matrix(), (.60, .14, .06), DRIVE)
last_lamp = finish(lamp_mesh, "Derelict_LastLamp", old, (0, -4.2, 2.72))
bm = bmesh.new()
box(bm, Matrix.Translation((0, -4.2, 2.80)), (.80, .26, .12), DARK)
finish(bm, "Derelict_LampHolder", old)
drifting = []
for i, p in enumerate(((.5, -7.6, .3), (-.8, -5.2, .7), (-.2, -9.2, -.1), (1.1, -3.4, .9), (-1.3, -7.0, .1))):
    b = bmesh.new()
    if i < 3:
        lathe(b, Matrix(), [(.045, 0), (.055, .01), (.043, .10), (.036, .10), (.034, .02)], 12, (LINEN, TERRA, INDIGO)[i])
    else:
        loft(b, [[Vector((x, y * .7, .03 * math.sin(x * 9 + y * 7) + z)) for x, y in ((-.22, -.2), (.22, -.24), (.25, .2), (-.2, .23))] for z in (0, .012)], BLANKET if i == 3 else LINING)
    drifting.append(finish(b, f"Derelict_Drift_{i + 1}", old, p, (i, i * .7, 0)))

bm = bmesh.new()                                 # frames, bands, engines, tanks
for y in (-8.5, 3.0, 14.0):
    r_ = 7.4 if y < 10 else 6.4
    loft(bm, [[polar(r_ + o, TAU * k / 40, y + dy) for o, dy in ((-.22, -.26), (.22, -.26), (.22, .26), (-.22, .26))] for k in range(40)], ALLOY, closed=True)
    for k in range(4):
        a = math.radians(45 + 90 * k)
        tube(bm, [polar(R1 - .1 if y < 5 else 1.2, a, min(y, 4)), polar(r_, a, y)], .20, ALLOY, 6)
        tube(bm, [polar(R1 - .1 if y < 5 else 1.2, a, min(y, 4) - 2.2 if y < 5 else y + 2), polar(r_, a, y)], .11, DARK, 5)
tube(bm, [(0, 4.6, 0), (0, 21.6, 0)], 1.25, lambda i, k: HULL if k % 3 else ALLOY, 14)
for y in (7, 10, 13.2, 17):
    lathe(bm, AFT, [(1.25, y - .3), (1.6, y - .2), (1.6, y + .2), (1.25, y + .3)], 16, GOLD if y == 10 else DARK)
for k in range(4):                               # tanks in a cluster round the spine
    a = math.radians(90 * k)
    c = polar(3.3, a, 8.6 + (k % 2) * .8)
    lathe(bm, Matrix.Translation(c) @ AFT, [(1.75 * math.sin(math.pi * q / 10) + .02, -1.75 * math.cos(math.pi * q / 10)) for q in range(11)], 18, (HULL, INDIGO, HULL, TERRA)[k])
    tube(bm, [c, polar(1.2, a, c.y - 1.2)], .16, COPPER, 6)
for k in range(8):                               # field coils of an early kind: plain hoops round the drive
    y = 15.6 + (k % 4) * 1.15
    if k < 4:
        loft(bm, [[polar(2.6 + o, TAU * q / 24, y + dy) for o, dy in ((-.2, -.2), (.2, -.2), (.2, .2), (-.2, .2))] for q in range(24)], TERRA if k == 1 else HULL, closed=True)
    tube(bm, [polar(1.2, TAU * k / 8, 15.4), polar(2.6, TAU * k / 8, 15.6), polar(2.6, TAU * k / 8, 19.1)], .10, DARK, 5)
lathe(bm, AFT, [(4.2, 21.2), (4.5, 21.35), (4.5, 21.7), (4.2, 21.85)], 26, lambda i, k: HULL if k % 5 else ALLOY)
for k in range(3):
    m = Matrix.Translation(polar(2.3, math.radians(90 + 120 * k), 21.8)) @ AFT
    lathe(bm, m, [(.7, 0), (.75, .5), (.50, .9), (.62, 1.4), (1.05, 2.5), (1.32, 3.6), (1.24, 3.6), (.95, 2.5), (.50, 1.4), (.3, 1.0)], 20, lambda i, q: GOLD if i == 5 else SCORCH if i > 5 else ALLOY if i < 2 else DARK)
for s in (-1, 1):                                # fins that once shed the reactor's heat
    for q in range(9):
        if (s, q) not in ((1, 3), (1, 4), (-1, 7)):
            box(bm, Matrix.Translation((s * 5.0, 5.6 + q * .85, 0)) @ Matrix.Rotation(s * (.02 if q % 4 else .10), 4, "Z"), (2.6, .09, 2.4), HULL if q % 3 else ALLOY)
    tube(bm, [(s * 1.2, 5.2, 0), (s * 4.0, 5.2, 0), (s * 4.0, 13.0, 0), (s * 1.2, 13.2, 0)], .18, GOLD, 7)
tube(bm, [(0, -8.0, R1 - .1), (0, -8.0, 9.5), (.9, -8.4, 12.4)], [.16, .12, .05], ALLOY, 6)
for z in (6.0, 7.6, 9.0):
    tube(bm, [(-1.4, -8, z), (1.4, -8, z)], .05, GOLD, 5)
finish(bm, "Derelict_Frame", old)
for k in range(4):
    b = bmesh.new()
    curved_band(b, lambda t: 7.7 + 1.3 * math.sin(math.pi * t) - 1.1 * t, -11.0, 17.0, math.radians(45 + 90 * k), math.radians(24), 1.75, (HULL, TERRA, HULL, INDIGO)[k], 7, 30)
    ob = finish(b, f"Derelict_Band_{k + 1}", old)
    if k == 2:                                   # sprung from its mounts
        ob.rotation_euler, ob.location = (math.radians(3.5), 0, math.radians(3)), (0, .5, -.7)
bpy.context.view_layer.update()
bites_n = {o.name: n for o in tree(old) if o.type == "MESH" and not o.name.startswith(("Derelict_Drift", "Derelict_Last")) for n in [tear(o.data, o.matrix_world.copy(), wounds, fine=.45, mark=.9)] if n}
print("CHECK derelict wounds", bites_n)
bm = bmesh.new()
loose(bm, (2.4, 1.2, 2.5), (.7, 0, .7), 5, 8, .7)
loose(bm, (-6.8, 9.5, 3.0), (-.9, 0, .4), 6, 6, .8)
finish(bm, "Derelict_Cables", old)
pointer("Entry_01", old, (0, YA - .5, 0), (0, -1, 0))
pointer("Breach_01", old, wounds[0].c, (.7, 0, .7))
hull_box("Collision_Derelict_Floor", (-3.2, -12.6, FLOOR - .1), (3.2, 3.4, FLOOR), old)
for k in range(12):                              # hull shell in convex staves, so people can walk inside
    a0, a1 = TAU * k / 12, TAU * (k + 1) / 12
    hull(f"Collision_Derelict_Hull_{k + 1:02d}", [polar(r_, a, y) for a in (a0, a1) for r_ in (R1 - .25, R1 + .12) for y in (-11.4, YB)], old)
    hull(f"Collision_Derelict_Bow_{k + 1:02d}", [polar(r_, a, y) for a in (a0, a1) for r_, y in ((1.15, YA - .5), (1.7, YA - .5), (R1 - .25, -11.4), (R1 + .1, -11.4))], old)
hull("Collision_Derelict_Aft", [polar(r_, TAU * k / 10, y) for k in range(10) for r_, y in ((3.0, 5), (5.2, 9), (4.5, 21.8), (2.6, 25.4))], old)
for k in range(4):
    for q in range(3):
        hull(f"Collision_Derelict_Band_{k + 1}_{q + 1}", [polar(7.7 + 1.3 * math.sin(math.pi * t) - 1.1 * t + u, math.radians(45 + 90 * k + 24 * t) + v * .2, -11 + 28 * t) for t in (q / 3, (q + 1) / 3) for u in (-.1, .3) for v in (-1, 1)], old)

# ================================================================ the way-marker: 14 m tall, pulsing from its foot to its crown
mark = empty("Beacon")
bm = bmesh.new()
lathe(bm, Matrix(), [(.55, -4.0), (.95, -3.7), (.95, -1.2), (.86, -1.15), (.86, -.95), (.95, -.9), (.95, 2.4), (.86, 2.45), (.86, 2.65), (.95, 2.7), (.95, 3.6), (.6, 4.0), (.34, 4.1), (.34, 5.4), (.18, 5.5), (.10, 7.6), (.02, 7.7)], 20,
      lambda i, k: DARK if i in (2, 3, 4, 7, 8) else TERRA if i == 6 and k % 10 < 6 else GOLD if i in (10, 13) else LINEN if i < 12 else ALLOY)
cell(bm, Matrix.Translation((0, 0, -4.0)) @ Matrix.Rotation(math.pi, 4, "X"), .95, 2.4, 12)
for z, r_ in ((-3.3, 2.05), (3.3, 2.05)):        # end rings hold the bands
    loft(bm, [[Vector(((r_ + o) * math.cos(TAU * k / 36), (r_ + o) * math.sin(TAU * k / 36), z + dz)) for o, dz in ((-.09, -.12), (.09, -.12), (.09, .12), (-.09, .12))] for k in range(36)], ALLOY, closed=True)
    for k in range(6):
        a = TAU * k / 6
        tube(bm, [(.9 * math.cos(a), .9 * math.sin(a), z), (r_ * math.cos(a), r_ * math.sin(a), z)], .07, DARK, 6)
for k, tone in enumerate((LINEN, TERRA, LINEN)):
    at = curved_band(bm, lambda t: 2.15 + .55 * math.sin(math.pi * t), -3.9, 3.9, TAU * k / 3 + math.pi / 3, math.radians(75), .72, tone, 6, 26, .10, "Z")
    for v in (-.62, .62):                        # raised stringers stiffen the band along its length
        tube(bm, [at(q / 24, v, .13) for q in range(25)], .055, ALLOY, 6)
    for q in range(5):                           # lamps along each band, set flush
        p, n_ = at(.14 + .18 * q, 0, .10), at(.14 + .18 * q, 0, 1.0) - at(.14 + .18 * q, 0, 0)
        lathe(bm, facing(p, n_, (0, 0, 1)), [(.15, 0), (.15, .05), (.11, .06), (.02, .06)], 12, lambda i, k_: GOLD if i < 2 else DRIVE)
for a in (.5, 2.6, 4.7):                         # crown aerials
    tube(bm, [(.3 * math.cos(a), .3 * math.sin(a), 4.8), (1.0 * math.cos(a), 1.0 * math.sin(a), 5.9), (1.15 * math.cos(a), 1.15 * math.sin(a), 6.9)], [.05, .035, .015], ALLOY, 6)
# service step and panel, between two bands on the -Y side
box(bm, Matrix.Translation((.0, -1.55, -1.75)), (1.5, .75, .07), DARK)
for q in range(8):
    box(bm, Matrix.Translation((0, -1.88 + q * .095, -1.70)), (1.46, .025, .04), ALLOY)
for s in (-1, 1):
    tube(bm, [(s * .72, -.90, -1.75), (s * .72, -1.92, -1.75), (s * .72, -1.92, -.70), (s * .72, -.92, -.60)], .035, GOLD, 8)
PM = facing((0, -.97, -.45), (0, -1, .15), (0, 0, 1))
loft(bm, [[PM @ Vector((x * k, y * k, z)) for x, y in ((-.36, -.22), (-.28, -.30), (.28, -.30), (.36, -.22), (.36, .22), (.28, .30), (-.28, .30), (-.36, .22))] for k, z in ((1, -.1), (1, .10), (.92, .13))], lambda i, k: ALLOY if i == 0 else LINEN)
box(bm, PM @ Matrix.Translation((0, .08, .135)), (.46, .22, .012), DEAD)
for q in range(5):
    h = (.06, .11, .15, .10, .05)[q]
    box(bm, PM @ Matrix.Translation((-.16 + q * .08, -.01 + h / 2, .144)), (.045, h, .008), DRIVE if q % 2 == 0 else FIELD)
for q in range(3):
    lathe(bm, PM @ Matrix.Translation((-.16 + q * .16, -.16, .12)), [(.05, 0), (.05, .05), (.035, .065)], 12, (TERRA, GOLD, INDIGO)[q])
finish(bm, "Beacon_Body", mark)
heads = []
for i, z in enumerate((-1.05, .25, 1.45, 2.55, 4.75)):                      # rings of light climb the core
    b = bmesh.new()
    r_ = 1.02 if i < 4 else .46
    loft(b, [[Vector(((r_ + o) * math.cos(TAU * k / 28), (r_ + o) * math.sin(TAU * k / 28), dz)) for o, dz in ((-.10, -.12), (.05, -.12), (.12, 0), (.05, .12), (-.10, .12))] for k in range(28)], DRIVE if i % 2 == 0 else FIELD, closed=True)
    heads.append(finish(b, f"Beacon_Light_{i + 1}", mark, (0, 0, z)))
b = bmesh.new()
lathe(b, Matrix(), [(.02, -.5), (.24, -.36), (.34, 0), (.24, .36), (.02, .5)], 16, DRIVE)
heads.append(finish(b, "Beacon_Crown", mark, (0, 0, 7.5)))
pointer("Interact_01", mark, (0, -1.62, -1.70), (0, 1, 0))
for i, s in enumerate((-1, 1)):
    pointer(f"Grab_{i + 1:02d}", mark, (s * .72, -1.92, -1.2), (0, -1, 0))
hull("Collision_Beacon_Core", [Vector((r_ * math.cos(TAU * k / 10), r_ * math.sin(TAU * k / 10), z)) for k in range(10) for r_, z in ((1.7, -6.2), (1.7, -4.4), (1.0, 4.0), (.3, 7.9))], mark)
for k in range(3):
    for q in range(3):
        hull(f"Collision_Beacon_Band_{k + 1}_{q + 1}", [Vector((r_ * math.cos(a), r_ * math.sin(a), -3.9 + 7.8 * t)) for t in (q / 3, (q + 1) / 3) for v in (-1, 1) for r_ in (2.1 + .55 * math.sin(math.pi * t), 2.3 + .55 * math.sin(math.pi * t)) for a in [TAU * k / 3 + math.pi / 3 + math.radians(75) * t + v * .28]], mark)

# ================================================================ relay: voices between towns and ships
relay = empty("Satellite_Relay")
bm = bmesh.new()
lathe(bm, AFT, [(.6, -2.6), (1.25, -2.2), (1.35, -1.6), (1.35, -.5), (1.25, -.45), (1.25, -.25), (1.35, -.2), (1.35, 1.6), (1.1, 2.1), (.6, 2.4)], 18, lambda i, k: DARK if i in (3, 4, 5) else TERRA if i == 6 and k % 9 < 5 else ALLOY if i in (0, 8) else LINEN)
cell(bm, Matrix.Translation((0, 4.4, 0)) @ AFT, .85, 2.6, 12, TERRA)
tube(bm, [(0, 2.2, 0), (0, 4.6, 0)], .32, ALLOY, 10)
for k in range(3):
    a = TAU * k / 3 + .5
    tube(bm, [polar(1.0, a, 1.9), polar(.75, a, 4.6)], .06, DARK, 5)
for s in (-1, 1):
    tube(bm, [(s * 1.2, -.9, 0), (s * 3.3, -.9, .5)], .20, ALLOY, 8)
    tube(bm, [(s * 1.1, .8, .5), (s * 3.2, -.7, .55)], .08, DARK, 5)
    lathe(bm, facing((s * 3.4, -.9, .5), (0, 0, 1)), [(.34, -.35), (.42, -.2), (.42, .2), (.34, .35)], 14, GOLD)
    for q in range(3):                           # horns toward the towns below
        m = facing((s * .55, -1.9 + q * 1.25, -1.22), (s * .25, 0, -1))
        lathe(bm, m, [(.16, -.1), (.16, .3), (.42, .95), (.38, .95), (.12, .3)], 14, lambda i, k: GOLD if i == 2 else INDIGO if i > 2 else ALLOY)
curved_band(bm, lambda t: 1.75 + .25 * math.sin(math.pi * t), -2.6, 2.2, math.radians(60), math.radians(60), .62, TERRA, 4, 14, .07)
curved_band(bm, lambda t: 1.75 + .25 * math.sin(math.pi * t), -2.6, 2.2, math.radians(235), math.radians(60), .62, LINEN, 4, 14, .07)
tube(bm, [(0, -2.4, 0), (0, -5.2, 0)], [.10, .04], ALLOY, 6)
for q in range(3):
    tube(bm, [(-.7 + q * .15, -3.2 - q * .6, 0), (.7 - q * .15, -3.2 - q * .6, 0)], .030, GOLD, 5)
for s in (-1, 1):
    for z in (-1, 1):
        thr = facing((s * 1.0, 1.2, z * .95), (s, 0, z))
        box(bm, thr, (.34, .34, .3), DARK)
        for d in ((0, 0, 1), (0, 1, 0)):
            lathe(bm, thr @ (Matrix() if d[2] else Matrix.Rotation(-math.pi / 2, 4, "X")), [(.05, .14), (.11, .34), (.09, .34)], 8, ALLOY)
finish(bm, "Relay_Body", relay)
relays = []
for s in (-1, 1):
    b = bmesh.new()
    dish(b, Matrix.Translation((0, 0, .55)), 2.9, 12, TERRA if s > 0 else LINEN)
    lathe(b, Matrix(), [(.22, -.2), (.30, .1), (.30, .45)], 12, DARK)
    ob = finish(b, f"Relay_Dish_{'Port' if s > 0 else 'Stbd'}", relay, (s * 3.4, -.9, .85), (math.radians(28), s * math.radians(34), 0))
    relays.append((ob, s))
hull_box("Collision_Relay_Body", (-1.9, -2.6, -2.2), (1.9, 7.1, 1.9), relay)
for ob, s in relays:
    hull(f"Collision_Relay_Dish_{'Port' if s > 0 else 'Stbd'}", [Vector((r_ * math.cos(TAU * k / 10), r_ * math.sin(TAU * k / 10), z)) for k in range(10) for r_, z in ((.6, .3), (2.95, 1.95))], ob)

# ================================================================ stone watcher: follows the fragments of the broken moon
watch = empty("Satellite_StoneWatcher")
bm = bmesh.new()
lathe(bm, AFT, [(.8, 1.2), (1.25, .8), (1.25, -3.2), (1.15, -3.25), (1.15, -3.45), (1.25, -3.5), (1.25, -5.6), (1.45, -5.8), (1.75, -8.2), (1.68, -8.3), (1.35, -6.0), (1.10, -5.6), (1.10, -4.6), (.30, -4.55), (.02, -4.7)], 26,
      lambda i, k: DARK if i in (2, 3, 4) else TERRA if i == 7 and k % 13 < 4 else GOLD if i in (6, 8) else DARK if i > 8 and i < 12 else FIELD if i >= 12 else LINEN)
for k in range(8):                               # ribs keep the sunshade round
    a = TAU * k / 8
    tube(bm, [polar(1.28, a, -5.5), polar(1.52, a, -5.9), polar(1.80, a, -8.15)], .045, ALLOY, 5)
for y in (-.6, -2.6):
    lathe(bm, AFT, [(1.26, y - .16), (1.40, y - .12), (1.40, y + .12), (1.26, y + .16)], 26, GOLD if y < -1 else ALLOY)
tube(bm, [(0, 1.0, 0), (0, 6.2, 0)], .22, ALLOY, 8)
for k in range(3):
    a = TAU * k / 3 + math.pi / 2
    tube(bm, [polar(1.0, a, .9), polar(.2, a, 4.6)], .07, DARK, 5)
cell(bm, Matrix.Translation((0, 6.0, 0)) @ AFT, .72, 2.1, 10, TERRA)
for k in range(3):                               # gyroscope drums that turn it without spending fuel
    a = TAU * (k + .5) / 3 + math.pi / 2
    c = polar(1.55, a, .1)
    lathe(bm, facing(c, polar(1, a, 0)), [(.30, -.4), (.52, -.3), (.52, .25), (.30, .35)], 14, lambda i, q: LINEN if i == 1 else DARK)
curved_band(bm, lambda t: 1.62 + .2 * math.sin(math.pi * t), -4.8, .4, math.radians(50), math.radians(70), .6, LINEN, 4, 14, .07)
curved_band(bm, lambda t: 1.62 + .2 * math.sin(math.pi * t), -4.8, .4, math.radians(230), math.radians(70), .6, TERRA, 4, 14, .07)
tube(bm, [(0, 3.2, .1), (0, 3.4, 2.2)], [.08, .05], ALLOY, 6)
dish(bm, facing((0, 3.4, 2.2), (.3, .5, 1)), .75, 8)
finish(bm, "Watcher_Body", watch)
rangers = []
for k in range(3):
    a = TAU * k / 3 + math.pi / 2
    b = bmesh.new()
    lathe(b, Matrix(), [(.14, -.55), (.14, .1), (.30, .14), (.30, .40)], 12, ALLOY)
    lathe(b, Matrix.Translation((0, 0, .62)) @ AFT.inverted(), [(.30, -.65), (.36, -.55), (.36, .35), (.44, .42), (.44, .75), (.36, .75), (.33, .5), (.02, .48)], 16, lambda i, q: GOLD if i in (2, 4) else DRIVE if i >= 6 else INDIGO if i == 1 else LINEN)
    p = polar(1.85, a, -1.6)
    rangers.append((finish(b, f"Watcher_Ranger_{k + 1}", watch, p, facing(p, polar(1, a, 0), (0, 1, 0)).to_euler()), k))
hull("Collision_Watcher", [polar(r_, TAU * k / 10, y) for k in range(10) for r_, y in ((1.8, -8.3), (2.0, -4.5), (2.0, .6), (.6, 3.0))], watch)
hull("Collision_Watcher_Boom", [polar(r_, TAU * k / 8, y) for k in range(8) for r_, y in ((.35, 2.8), (1.3, 6.4), (1.3, 7.6), (.4, 8.2))], watch)

# ---------------------------------------------------------------- clips
tops = {"derelict": old, "beacon": mark, "satellite_a": relay, "satellite_b": watch}
for t in tops.values():
    unwrap(tree(t))
falter = [1, .9, .15, .8, .1, .05, .05, .6, 1, 1, .95, 1, .3, .05, .7, 1, 1, .1, .05, .05, .05, .9, 1, 1, 1]
keys(last_lamp, "Derelict_Idle", "scale", range(1, 242, 10), lambda f: Vector((1, 1, 1)) * (falter[(f - 1) // 10] if f < 241 else 1))
for i, ob in enumerate(drifting):
    p0 = ob.location.copy()
    keys(ob, "Derelict_Idle", "location", range(1, 242, 12), lambda f: p0 + Vector((.05 * math.sin(TAU * (f - 1) / 240 + i), .07 * math.sin(TAU * (f - 1) / 240 + 2 * i), .06 * math.cos(TAU * (f - 1) / 240 + i))) - Vector((.05 * math.sin(i), .07 * math.sin(2 * i), .06 * math.cos(i))))
for i, ob in enumerate(heads):
    delay = i * .11
    keys(ob, "Beacon_Pulse", "scale", range(1, 92, 3), lambda f: Vector((1, 1, 1)) * (.80 + .45 * max(0, math.cos(math.pi * min(1, max(-1, ((((f - 1) / 90 - delay - .15) % 1 + .5) % 1 - .5) / .16))) * .5 + .5) ** 1.5))
for ob, s in relays:
    q0, r0 = ob.rotation_euler.to_matrix(), ob.rotation_euler.copy()
    keys(ob, "Idle", "rotation_euler", range(1, 362, 15), lambda f: (q0 @ Matrix.Rotation(math.radians(9) * math.sin(TAU * (f - 1) / 360) * s, 3, "X")).to_euler("XYZ", r0))
for ob, k in rangers:
    q0, r0 = ob.rotation_euler.to_matrix(), ob.rotation_euler.copy()
    keys(ob, "Idle", "rotation_euler", range(1, 362, 15), lambda f: (q0 @ Matrix.Rotation(math.radians(38) * math.sin(TAU * (f - 1) / 360 + k * TAU / 3), 3, "Z")).to_euler("XYZ", r0))
for n, t in tops.items():
    if n == "derelict":
        for ob in tree(t):
            soot_ready(ob)
    export(f"space/{n}.glb", t)
    lo = [min((o.matrix_world @ v.co)[i] for o in tree(t) if o.type == "MESH" and not o.name.startswith("Collision") for v in o.data.vertices) for i in range(3)]
    hi = [max((o.matrix_world @ v.co)[i] for o in tree(t) if o.type == "MESH" and not o.name.startswith("Collision") for v in o.data.vertices) for i in range(3)]
    print("BUILD OK", n, "triangles:", triangles(tree(t)), "size:", [round(b - a, 1) for a, b in zip(lo, hi)], "materials:", len({m.name for o in tree(t) if o.type == "MESH" for m in o.data.materials}))

# ---------------------------------------------------------------- pictures, over the home world where it belongs
studio()
sun("Key", (-.55, .62, -.50), 4.2, (1, .92, .80))
sun("Rim", (.55, -.70, .15), 1.2, (.45, .62, 1))
sun("Fill", (.5, .7, .25), .55, (.70, .76, 1), 30, False)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "space", "space.blend"))
suited = []
with bpy.data.libraries.load(os.path.join(HERE, "amarit_eva.blend")) as (src, dst):
    dst.objects = [n for n in src.objects if not n.startswith(("Floor", "Key", "Cool", "Rim", "Fill", "Camera", "Collision"))]
for ob in dst.objects:
    if ob and ob.type in ("MESH", "ARMATURE"):
        scene.collection.objects.link(ob)
        suited.append(ob)
person = next(o for o in suited if o.type == "ARMATURE")
world = []
planet = [f for f in os.listdir(os.path.join(HERE, "home-system", "bodies")) if "mendhome" in f.lower() and f.endswith(".glb")] if os.path.isdir(os.path.join(HERE, "home-system", "bodies")) else []
if planet and (not VIEWS or "35" in VIEWS):
    seen = set(scene.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(HERE, "home-system", "bodies", planet[0]))
    world = [o for o in scene.objects if o not in seen]
    anchor = empty("World")
    for ob in world:
        if ob.parent is None:
            ob.parent = anchor
    bpy.context.view_layer.update()
    big = max((max(o.dimensions) for o in world if o.type == "MESH"), default=1)
    print("CHECK world", planet[0], [(o.name, tuple(round(v, 2) for v in o.dimensions)) for o in world if o.type == "MESH"])
    anchor.scale = [2600 / big] * 3
    anchor.location, anchor.rotation_euler = (900, 1900, -1050), (math.radians(20), math.radians(12), math.radians(40))


def stage(*keep, clip, wearer=None, place=None):
    want = {o for t in keep for o in tree(t)}
    for ob in scene.objects:
        if ob.type == "MESH":
            ob.hide_render = ob.name.startswith("Collision") or not (ob in want or ob in suited and wearer or ob in world and place)
    show(clip)
    for t in person.animation_data.nla_tracks:
        t.mute = t.name != wearer


work = lamp("Hall", (-.7, -5.6, 1.0), 90, (.74, .82, 1), .4)
glow = lamp("Hall", (0, -5.5, 1.9), 210, (1, .52, .24), .3)
glow2 = lamp("Hall", (.4, -9.6, 1.4), 80, (1, .60, .34), .3)
person.location, person.rotation_euler = (1.9, YA - 4.4, -1.1), (math.radians(8), 0, math.radians(205))
stage(old, clip="Derelict_Idle", wearer="EVA_Float")
shoot("33_derelict", (28.6, -41.3, 13.8), (0, 2.6, -.2), 1, 40)
shoot("check_entry", (1.5, YA - 9, 1.4), (0, YA + 3, 0), 1, 34)
person.location, person.rotation_euler = (-1.0, -3.6, FLOOR), (0, 0, math.radians(20))
stage(old, clip="Derelict_Idle", wearer="EVA_Walk")
shoot("33b_derelict_hall", (.25, YA + .6, .55), (0, -4.6, -.25), 1, 20)
work.hide_render = glow.hide_render = glow2.hide_render = True
person.location, person.rotation_euler = (0, -1.62, -1.68), (0, 0, math.pi)
stage(mark, clip="Beacon_Pulse", wearer="EVA_Reach")
shoot("34_beacon", (9.5, -30.7, 5.4), (0, 0, .78), 40, 42)
for ob in tree(watch):
    if ob.parent is None:
        ob.location, ob.rotation_euler = (9.8, 4.5, -.6), (math.radians(-12), math.radians(8), math.radians(38))
relay.location, relay.rotation_euler = (-6.8, 0, 1.0), (math.radians(10), 0, math.radians(-32))
person.location = (0, 0, -500)
stage(relay, watch, clip="Idle", place=True)
shoot("35_satellites", (1.5, -34, 6.5), (1.0, 0, .3), 1, 34)
