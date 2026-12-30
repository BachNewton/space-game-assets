"""Builds two later states of the Lamp Unbroken from the finished ship: hurt but flying, and broken apart.

Run after build_ship.py:  python ../tools/run_blender.py build_damage.py [--views 31,32 --draft]

damage/lamp_unbroken_damaged.glb  same origin, part names and clips as the intact ship, so an engine can swap one for the
                                  other. One refuge module lies open, bands are torn, one drive is out, half the lights are dark.
damage/lamp_unbroken_wreck.glb    Piece_01 to Piece_07, each with its own pivot at its middle and its own collision, laid out
                                  as they would drift shortly after the break. Breach_nn empties face out of the openings.
Also writes damage/damage_states.blend and renders/31 and 32. Metres, bow along -Y, up +Z.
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
bpy.ops.wm.open_mainfile(filepath=os.path.join(HERE, "lamp_unbroken.blend"))
scene = bpy.context.scene
bpy.context.view_layer.update()
MATS = []
SCORCH = material("Scorched metal", (.016, .013, .012), .35, .85)
TORN = material("Torn bright edge", (.42, .38, .34), .95, .38)
RIB = material("Inner frame", (.24, .20, .15), .55, .55)
LINING = material("Inner lining", (.40, .33, .24), .05, .75)
COPPER = material("Pipes and wiring", (.45, .20, .075), .85, .40)
BLANKET = material("Cloth indigo", (.035, .045, .16), 0, .9)
HOT = material("Cooling metal", (1.0, .16, .02), .2, .7, 1.4, (1.0, .10, .01))
EMERG = material("Emergency light", (1.0, .10, .04), 0, .5, 3.0)
DEAD = material("Lights out", (.045, .040, .038), .2, .35)
SHIP = {m.name: m for m in bpy.data.materials}
MR = 6.35                                        # distance of the module axes from the spine
BERTH = lambda k: math.radians(90 + 72 * k)
rng = random.Random(12)
rough = lambda p, s, seed: mnoise.noise(Vector(p) * s + Vector((seed * 7.3, seed * 1.7, -seed * 3.1)))


def lineage(o):
    while o:
        yield o
        o = o.parent


root0 = bpy.data.objects["LampUnbroken"]
for ob in list(scene.objects):                   # only the ship itself is needed
    if root0 not in lineage(ob):
        bpy.data.objects.remove(ob, do_unlink=True)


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


def swap(ob, old, new):
    for i, m in enumerate(ob.data.materials):
        if m and m.name == old:
            ob.data.materials[i] = new


def inside_module(bm, th, r, y0, y1, seed, lit=True):
    """What a breach shows: a lined shell between ring frames, two decks, bulkheads, bunks, pipes and loose wiring."""
    c = polar(MR, th, 0)
    m = Matrix.Translation(c)
    lr = r - .20
    n = max(3, round((y1 - y0) / 1.25))
    ys = [y0 + (y1 - y0) * i / n for i in range(n + 1)]
    for a, b in zip(ys, ys[1:]):                 # inner lining, set in from the frames
        loft(bm, [[m @ Vector((lr * math.cos(TAU * k / 20), y, lr * math.sin(TAU * k / 20))) for k in range(20)] for y in (a + .10, b - .10)], lambda i, k: LINING if (k + seed) % 7 else RIB, caps=False)
    for y in ys:
        loft(bm, [[m @ Vector(((lr + o) * math.cos(TAU * k / 24), y + dy, (lr + o) * math.sin(TAU * k / 24))) for o, dy in ((.16, -.05), (-.10, -.09), (-.10, .09), (.16, .05))] for k in range(24)], RIB, closed=True)
    floor = lambda z, t: math.sqrt(max(lr * lr - z * z, 0)) - t
    for z in (-1.35, 1.10):                      # decks on beams
        w = floor(z, .06)
        for a, b in zip(ys, ys[1:]):
            block(bm, c + Vector((-w, a + .02, z - .05)), c + Vector((w, b - .02, z)), RIB if (a * 7) % 2 < 1 else LINING)
        for s in (-.6, 0, .6):
            block(bm, c + Vector((s * w - .05, y0, z - .22)), c + Vector((s * w + .05, y1, z - .05)), RIB)
    for y in (ys[1], ys[-2]):                    # bulkheads with doorways
        for s in (-1, 1):
            w = floor(0, .25)
            block(bm, c + Vector((min(s * .55, s * w), y - .04, -1.35)), c + Vector((max(s * .55, s * w), y + .04, .85)), LINING)
        block(bm, c + Vector((-.60, y - .06, .72)), c + Vector((.60, y + .06, .90)), RIB)
    mid = [y for y in ys[1:-2]]
    for i, y in enumerate(mid):                  # bunks and lockers along both sides
        for s in (-1, 1):
            x = s * 1.75
            if (i + (s > 0)) % 3 == 2:
                block(bm, c + Vector((x - .35, y + .15, -1.35)), c + Vector((x + .35, y + 1.05, .35)), RIB)
                block(bm, c + Vector((x - s * .37 - .02, y + .22, -1.2)), c + Vector((x - s * .37 + .02, y + .98, .25)), LINING)
                continue
            for z in (-1.0, -.05):
                block(bm, c + Vector((x - .42, y + .10, z)), c + Vector((x + .42, y + 1.12, z + .08)), RIB)
                block(bm, c + Vector((x - .38, y + .14, z + .08)), c + Vector((x + .38, y + 1.08, z + .20)), BLANKET if (i + (z > -.5)) % 2 else LINING)
    for q, (a, rr) in enumerate(((1.05, .09), (1.30, .06), (1.85, .11), (2.15, .05), (4.0, .08), (5.3, .08))):
        p = Vector((math.cos(a) * (lr - .22), 0, math.sin(a) * (lr - .22)))
        tube(bm, [c + p + Vector((0, y0 + .1, 0)), c + p + Vector((0, y1 - .1, 0))], rr, COPPER if q % 2 == 0 else RIB, 8)
    if lit:
        for y in ys[1:-1:2]:
            block(bm, c + Vector((-.25, y + .3, .98)), c + Vector((.25, y + .42, 1.04)), EMERG)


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


def put(bm, name, parent):
    ob = finish(bm, name, parent)
    unwrap([ob])
    return ob


def bake_tree(copy_from):
    """Real copy of the whole ship tree, so each state can be changed on its own."""
    twin = {}
    for ob in tree(copy_from):
        o = ob.copy()
        if ob.data:
            o.data = ob.data.copy()
        scene.collection.objects.link(o)
        twin[ob] = o
    for ob, o in twin.items():
        o.parent = twin.get(ob.parent)
        o.matrix_parent_inverse = ob.matrix_parent_inverse.copy()
    return twin


plain = lambda o: o.name.split(".")[0]
bpy.context.view_layer.update()

# ================================================================ hurt but flying
twin = bake_tree(root0)
bpy.context.view_layer.update()
hurt = {k.name: v for k, v in twin.items()}
HULL_AT = polar(MR, BERTH(4), 0)                 # the open refuge module lies on the port side
OUT = Vector((math.cos(BERTH(4)), 0, math.sin(BERTH(4))))
rband = 16.6
bites = [Bite(HULL_AT + OUT * 2.4 + Vector((0, -15.2, .9)), 3.3, 1, (1, 1.4, 1)),
         Bite(polar(rband, math.radians(25), -20.0), 6.2, 2, (1, 1.1, 1), .22),
         Bite(polar(rband - 1.0, math.radians(64), 9.5), 2.6, 4),
         Bite(polar(14.4, math.radians(8), 24.0), 3.0, 6),
         Bite(Vector((6.6, -37.5, 6.6)), 1.7, 8)]
torn = {}
for name, ob in hurt.items():
    if ob.type == "MESH" and not name.startswith(("Collision", "Trigger")):
        n = tear(ob.data, ob.matrix_world.copy(), bites)
        if n:
            torn[name] = n
print("CHECK torn, damaged ship:", torn)
bm = bmesh.new()
inside_module(bm, BERTH(4), 3.2, -21.5, -9.0, 1)
fill = put(bm, "Breach_Interior", hurt["Habitat"])
tear(fill.data, fill.matrix_world.copy(), [Bite(HULL_AT + OUT * 3.0 + Vector((0, -15.2, .9)), 2.7, 1, (1, 1.4, 1))], fine=.5, mark=.5, curl=.08)
bm = bmesh.new()
loose(bm, HULL_AT + OUT * 2.2 + Vector((0, -15.4, .4)), OUT, 3, 10, 1.1)
bay_in = Vector((6.4, -37.5, 6.2))
loose(bm, bay_in, (.7, 0, .7), 5, 7, .8)
for q in range(4):                               # frames under the bay roof show through its hole
    tube(bm, [(4.4, -39.2 + q * 1.1, 6.5), (6.6, -39.2 + q * 1.1, 6.3), (7.9, -39.2 + q * 1.1, 4.4)], .13, RIB, 6)
tube(bm, [(5.4, -40, 6.2), (5.4, -35, 6.2)], .16, COPPER, 8)
tube(bm, [(6.4, -40, 5.8), (6.4, -35, 5.8)], .10, COPPER, 8)
put(bm, "Breach_Cables", hurt["LampUnbroken"])
for i, b in enumerate(bites[:1] + bites[4:]):
    pointer(f"Breach_{i + 1:02d}", hurt["LampUnbroken"], b.c, OUT if i == 0 else (.7, 0, .7))
dark = ("MainGlow_04", "MainGlow_05", "FieldEmitter_8", "FieldEmitter_1", "RunningLight_4")
for name, ob in hurt.items():                    # systems down on the wounded side
    if ob.type != "MESH":
        continue
    if name in dark or name.startswith("FieldNode") and (ob.matrix_world.translation.x > 3 or rng.random() < .2):
        for m in ("Candle glow", "Indigo edge glow", "Running light port"):
            swap(ob, m, MATS[DEAD])
    if name in ("Module_Refuge_B", "Module_Growing_Hall", "Module_Refuge_C") or name.startswith("ShieldBand") and ob.matrix_world.translation.x > 6:
        for m in ("Cabin light", "Candle glow", "Indigo edge glow"):
            swap(ob, m, MATS[DEAD])
hurt_root = hurt["LampUnbroken"]


def out_file(name, top, clips=True):
    renamed = []
    for ob in tree(top):                         # copies carry the original names in the file
        p = plain(ob)
        if ob.name != p:
            other = bpy.data.objects.get(p)
            if other:
                other.name = "held_" + p
            ob.name = p
            renamed.append((ob, other, p))
    for ob in tree(top):
        soot_ready(ob)
    export(name, top)
    for ob, other, p in renamed:
        ob.name = p + ".state"
        if other:
            other.name = p


scene.frame_set(1)
out_file("damage/lamp_unbroken_damaged.glb", hurt_root)
print("BUILD OK damaged triangles:", triangles(tree(hurt_root)), "materials:", len({m.name for o in tree(hurt_root) if o.type == "MESH" for m in o.data.materials if m}))

# ================================================================ broken apart
twin = bake_tree(root0)
bpy.context.view_layer.update()
CUT_BOW, CUT_MID, CUT_AFT = -28.6, -3.6, 28.6
PLAN = {1: "bow bay", 2: "forward cage with command module", 3: "port bands and growing hall", 4: "generator and middle", 5: "drive section", 6: "loose bands", 7: "loose refuge module"}
at_line = lambda p, y, s: y + 2.6 * rough(p, .30, s) + 1.0 * rough(p, 1.1, s + 1)
SOLID = {"Module_Refuge_B": 7, "Module_Command": 2, "Module_Refuge_A": 2, "Module_Infirmary": 2, "Module_Growing_Hall": 3, "Module_Commons": 4, "Module_Workshop": 4, "Module_School": 4, "Module_Refuge_C": 4,
         "Balcony": 4, "FieldGenerator": 4, "ThrustPlate": 5, "PropellantSpheres": 5, "DockingTower_1": 4, "DockingTower_2": 4, "HighGainDish": 1, "SurveySensor": 1, "TubesAndTractor": 1, "BayHull": 1, "BayInterior": 1, "BayFieldFrame": 1, "BayDoorTrack": 1}


def piece_at(p):
    """Which fragment a spot on the cage belongs to."""
    if p.y < at_line(p, CUT_BOW, 31):
        return 1
    ang = math.degrees(math.atan2(p.z, p.x)) % 360
    if p.y < at_line(p, CUT_MID, 33):
        return 3 if ang > 292 + 14 * rough(p, .3, 35) or ang < 34 + 14 * rough(p, .3, 36) else 2
    if p.y < at_line(p, CUT_AFT, 37):
        return 6 if 34 < ang < 128 and p.y < 23 and math.hypot(p.x, p.z) > 11.5 else 4
    return 5


bins = {k: bmesh.new() for k in PLAN}
for b in bins.values():
    b.loops.layers.color.new("Soot")
slots = {k: [] for k in PLAN}
wound = [Bite(polar(MR, BERTH(4), 0) + Vector((1.6, -19.6, 1.4)), 3.3, 41, (1, 1.2, 1)), Bite(polar(MR, BERTH(4), 0) + Vector((-.6, -7.6, 1.2)), 2.8, 42),
         Bite(polar(MR, BERTH(3), 0) + Vector((1.2, -22.5, -.6)), 3.0, 43), Bite(polar(MR, BERTH(0), 0) + Vector((.6, -7.4, .8)), 2.9, 44),
         Bite(polar(MR, BERTH(0), 0) + Vector((1.0, 1.6, 1.4)), 3.1, 45), Bite(Vector((6.6, -35.0, 5.4)), 3.0, 46), Bite(polar(7.6, .2, 22), 3.4, 47),
         Bite(polar(6.2, 1.6, 39), 2.6, 48), Bite(polar(MR, BERTH(1), 0) + Vector((-1.6, -8.4, 0)), 2.6, 49)]
for ob0, ob in twin.items():
    name = ob0.name
    if ob.type != "MESH" or name.startswith(("Collision", "Trigger", "BayField_", "MainGlow", "FieldEmitter")):
        continue
    if name in ("BayDoor_Port_2", "BayDoor_Port_3", "Lifeboat_3", "Lifeboat_1", "TubeDoor_2", "AirlockStub_01", "AirlockStub_02"):
        continue                                 # lifeboats got away, doors torn off
    mw = ob.matrix_world.copy()
    for m, d in (("Cabin light", DEAD), ("Candle glow", DEAD), ("Indigo edge glow", DEAD), ("Force field", DEAD), ("Running light port", DEAD), ("Running light starboard", DEAD), ("Running light stern", DEAD)):
        swap(ob, m, MATS[d])
    tear(ob.data, mw, wound, fine=.6)
    whole = SOLID.get(name)
    if name.startswith(("Lifeboat", "BayDoor", "BayClamp", "TubeDoor", "AirlockDoor_2")):
        whole = 1
    if name.startswith("AirlockDoor_1"):
        whole = 4
    b = bmesh.new()
    b.from_mesh(ob.data)
    b.transform(mw)
    mats = list(ob.data.materials)
    if whole is None:                            # frames, bands and pipes tear where the fragments part
        for limit in (3.0, 1.3):
            cut = []
            for e in b.edges:
                if e.calc_length() > limit:
                    p, q = e.verts[0].co, e.verts[1].co
                    if piece_at(p) != piece_at(q) or piece_at((p + q) / 2) != piece_at(p):
                        cut.append(e)
            if cut:
                bmesh.ops.subdivide_edges(b, edges=cut, cuts=2, use_grid_fill=True)
                bmesh.ops.triangulate(b, faces=[f for f in b.faces if len(f.verts) > 4])
    groups = {}
    for f in b.faces:
        k = whole or piece_at(f.calc_center_median())
        groups.setdefault(k, []).append(f)
    for k, faces in groups.items():
        dst, names, vmap = bins[k], slots[k], {}
        edge_v = {v for f in faces for v in f.verts if any((whole or piece_at(g.calc_center_median())) != k for g in v.link_faces)} if whole is None else set()
        for f in faces:
            vs = []
            for v in f.verts:
                if v not in vmap:
                    p = v.co.copy()
                    if v in edge_v:
                        p += Vector((rough(p, .9, k), rough(p, .9, k + 9), rough(p, .9, k + 17))) * .55
                    vmap[v] = dst.verts.new(p)
                vs.append(vmap[v])
            try:
                nf = dst.faces.new(vs)
            except ValueError:
                continue
            m = mats[f.material_index] if f.material_index < len(mats) else MATS[SCORCH]
            at_break = any(v in edge_v for v in f.verts)
            if at_break and rng.random() < .12:
                m = MATS[TORN]
            if m not in names:
                names.append(m)
            nf.material_index = names.index(m)
            nf.smooth = f.smooth
            old_soot, new_soot = b.loops.layers.color.get("Soot"), dst.loops.layers.color.get("Soot")
            for l, nl in zip(f.loops, nf.loops):  # breaks are sooted at the edge and clear within a facet
                c = l[old_soot] if old_soot else (1, 1, 1, 1)
                nl[new_soot] = (c[0] * .22, c[1] * .21, c[2] * .20, 1) if l.vert in edge_v else c
    b.free()
for o in twin.values():
    bpy.data.objects.remove(o, do_unlink=True)

wreck = empty("LampUnbroken_Wreck")
DRIFT = {1: ((-3, -19, -4), (10, -14, 9)), 2: ((-9, -5, 6), (-7, 12, -6)), 3: ((15, -7, -9), (12, 26, 10)), 4: ((0, 5, 0), (4, -9, 5)), 5: ((4, 21, 3), (-9, 17, -13)), 6: ((7, 6, 17), (20, 11, -16)), 7: ((21, -13, 9), (28, -10, 38))}
pieces = {}
extra = {k: bmesh.new() for k in PLAN}
inside_module(extra[7], BERTH(4), 3.2, -23.0, -8.6, 1, False)
inside_module(extra[3], BERTH(3), 3.25, -23.4, -8.0, 2, False)
inside_module(extra[2], BERTH(0), 3.25, -13.0, -7.9, 3, False)
inside_module(extra[2], BERTH(1), 3.2, -14.0, -8.6, 4, False)
inside_module(extra[4], BERTH(0), 3.2, .6, 7.0, 5, False)
for q in range(5):                               # the bay's rear neck shows its frames, a deck and the lines that ran aft
    y = -31.5 + q * .9
    loft(extra[1], [[polar(2.5 - o, TAU * k / 20, y + dy) for o, dy in ((0, -.07), (.28, -.10), (.28, .10), (0, .07))] for k in range(20)], RIB, closed=True)
block(extra[1], (-2.0, -31.8, -1.35), (2.0, -27.4, -1.2), LINING)
for a in (.6, 1.2, 2.1, 3.9, 5.2):
    tube(extra[1], [polar(2.0, a, -31.8), polar(2.0, a, -27.6), polar(2.3, a + .1, -26.7)], .12, COPPER, 8)
for a in (.3, 1.5, 2.6, 3.8, 5.0):               # the spine lines torn out between generator and drives
    tube(extra[5], [polar(1.4, a, 29.5), polar(1.5, a, 27.4), polar(2.0, a + .2, 26.2)], .16, COPPER, 8)
loose(extra[1], (6.2, -35, 5.0), (.7, 0, .7), 61, 9, 1.2)
loose(extra[2], (0, -5.2, 0), (0, 1, 0), 62, 10, 1.6)
loose(extra[4], (0, -2.6, 0), (0, -1, 0), 63, 10, 1.6)
loose(extra[5], (0, 27.4, 0), (0, -1, 0), 64, 10, 1.4)
loose(extra[7], polar(MR, BERTH(4), -21.5), (.5, -1, .4), 65, 8, 1.0)
loose(extra[3], polar(MR, BERTH(3), -23), (.5, -1, -.2), 66, 8, 1.0)
for k in PLAN:
    tmp = finish(extra[k], "tmp", None) if extra[k].faces else None
    if tmp is None:
        continue
    tear(tmp.data, Matrix(), [Bite(w.c, w.r * .82, w.seed, w.q) for w in wound], fine=.6, mark=.5, curl=.08)
    off = {}
    for i, m in enumerate(tmp.data.materials):
        if m not in slots[k]:
            slots[k].append(m)
        off[i] = slots[k].index(m)
    n0 = len(bins[k].faces)
    look = bmesh.new()                           # the lining's own soot, face by face
    look.from_mesh(tmp.data)
    own = look.loops.layers.color.get("Soot")
    tint = [[tuple(l[own]) if own else (1, 1, 1, 1) for l in f.loops] for f in look.faces]
    look.free()
    bins[k].from_mesh(tmp.data)
    bins[k].faces.index_update()
    bins[k].faces.ensure_lookup_table()
    for f in bins[k].faces[n0:]:
        f.material_index = off[f.material_index]
        for l, c in zip(f.loops, tint[f.index - n0]):
            l[bins[k].loops.layers.color.get("Soot")] = c
    bpy.data.objects.remove(tmp, do_unlink=True)
for k, b in bins.items():
    lo = Vector([min(v.co[i] for v in b.verts) for i in range(3)])
    hi = Vector([max(v.co[i] for v in b.verts) for i in range(3)])
    mid = (lo + hi) / 2
    b.transform(Matrix.Translation(-mid))
    me = bpy.data.meshes.new(f"Piece_{k:02d}")
    b.to_mesh(me)
    for m in slots[k]:
        me.materials.append(m)
    ob = link(bpy.data.objects.new(f"Piece_{k:02d}", me), wreck)
    d, r3 = DRIFT[k]
    ob.location, ob.rotation_euler = mid + Vector(d), [math.radians(q) for q in r3]
    pieces[k] = ob
    vs = [v.co.copy() for v in b.verts]
    parts = 3 if k in (2, 4) else 2 if k in (1, 3, 5) else 1                 # a few convex shells follow each fragment along its length
    span = (hi.y - lo.y) / parts
    for q in range(parts):
        inside = [p for p in vs if -.5 <= (p.y + (hi.y - lo.y) / 2) / span - q <= 1.05]
        step = max(1, len(inside) // 900)
        c = hull(f"Collision_Piece_{k:02d}_{q + 1}", inside[::step], ob)
        dec = c.modifiers.new("Simple", "DECIMATE")
        dec.ratio = min(1, 60 / max(len(c.data.polygons), 1))
    b.free()
for o in [o for o in bpy.data.objects if o.name.startswith("Breach_") and o.type == "EMPTY"]:
    o.name = "flying_" + o.name                  # the wreck numbers its own breaches from 01
for i, (k, w, d) in enumerate(((7, wound[0], (.5, 0, .8)), (3, wound[2], (.7, 0, -.3)), (2, wound[3], (0, 0, 1)), (4, wound[4], (0, 0, 1)), (1, wound[5], (.7, 0, .7)))):
    mid = pieces[k].location - Vector(DRIFT[k][0])
    pointer(f"Breach_{i + 1:02d}", pieces[k], w.c - mid, d)
unwrap(pieces.values())
scene.frame_set(1)
for ob in tree(wreck):
    soot_ready(ob)
export("damage/lamp_unbroken_wreck.glb", wreck)
print("BUILD OK wreck triangles:", triangles(tree(wreck)), {f"Piece_{k:02d}": (PLAN[k], triangles([o]), tuple(round(v, 1) for v in o.dimensions)) for k, o in pieces.items()})

# ================================================================ pictures
for ob in tree(root0):
    ob.hide_render = True
studio()
for ob in list(scene.objects):
    if ob.type == "LIGHT":
        bpy.data.objects.remove(ob, do_unlink=True)
sun("Key", (-.62, .62, -.55), 4.0, (1, .92, .82))
sun("Side", (-.35, .85, -.1), .8, (.80, .84, 1), 20, False)
sun("Rim", (.45, -.75, .15), .45, (.45, .62, 1))
sun("Fill", (-.8, .3, .2), .9, (.70, .76, 1), 30, False)
lamp("Fire", HULL_AT + OUT * 1.2 + Vector((0, -15.2, .2)), 900, (1, .30, .10), .5)
lamp("Inside", HULL_AT + Vector((0, -12.0, .3)), 420, (1, .55, .30), .4)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "damage", "damage_states.blend"))
for ob in tree(wreck):
    ob.hide_render = True
show("Idle")
shoot("31_damaged", (66, -70, 34), (0, -7, -.5), 40, 36)
shoot("check_breach", (31, -36, 15), HULL_AT + Vector((2, -15, .5)), 40, 44)
for ob in tree(hurt_root):
    ob.hide_render = True
for ob in tree(wreck):
    ob.hide_render = ob.name.startswith("Collision")
for l in ("Fire", "Inside"):
    bpy.data.objects[l].hide_render = True
for k, (o, e) in {7: ((2, -5, 2), 700), 3: ((3, -6, 1), 600), 2: ((0, 10, 4), 700), 4: ((0, -8, 6), 900), 1: ((2, 5, 2), 600)}.items():
    lamp("Glow", pieces[k].matrix_world @ Vector(o), e, (1, .74, .52), .8)
shoot("32_wreck", (98, -94, 46), (3, -7, 1.5), 1, 34)
shoot("check_wreck", (62, -48, 22), (12, -16, 2), 1, 38)
