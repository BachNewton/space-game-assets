"""Builds the bridge of the Lamp Unbroken: a habitat module converted by hand, set out for people who decide together.

Run:  python ../tools/run_blender.py build_bridge.py [--views 12,14 --draft]

Writes lamp_unbroken_bridge.blend, lamp_unbroken_bridge.glb and renders/12 to 14.
The helm sits up at the middle of three bow windows with a lookout standing on either side. Four bench seats share a
horseshoe left open toward the bow, each with a periscope visor, and look out through curved windows along both sides.
The watchkeeper's seat has the gold-mended back; it is no higher than the rest.
Metres. Origin on the floor at the centre, forward along -Y. In the ship the origin sits at (0, -31.7, 5.75); Ship_Origin marks the ship's own origin.
Clips: Door_Open, Visors_Lower, Shutters_Close. Seat_ empties mark the floor under the hips, Stand_ the feet, -Y ahead.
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
FLOORM = material("Floor plate", (.13, .115, .105), .3, .68)
GLASS = material("Window glass", (.20, .24, .28), 0, .04, alpha=.03)
MATS[GLASS].node_tree.nodes["Principled BSDF"].inputs["Specular IOR Level"].default_value = 0
WARM = material("Cabin light", (1.0, .72, .42), 0, .5, 3.2, (1.0, .64, .32))
AMBER = material("Display candle", (1.0, .36, .07), 0, .5, 1.7, (1.0, .34, .06))
BLUE = material("Display indigo", (.12, .14, 1.0), 0, .5, 1.5, (.14, .16, 1.0))
CLOTH = LINEN                                    # rugs and wall panels share one weave of paint and cloth
SOILM = material("Seedling green", (.07, .17, .035), 0, .8)
LEAF = SOILM
lerp_ = lambda a, b, u: a + (b - a) * u

R, CZ, SIDES = 3.05, .60, 36                     # module inside radius, axis height over the floor
Y0, Y1 = -4.30, 4.20
room = empty("Bridge")
ANG = [TAU * (k + .5) / SIDES for k in range(SIDES)]
wall = lambda a, y, d=0: Vector(((R - d) * math.cos(a), y, CZ + (R - d) * math.sin(a)))

# ---------------------------------------------------------------- shell: ring frames, mixed wall panels, floor
bm = bmesh.new()
FRAMES = [Y0 + .1, -2.55, -.85, .85, 2.55, Y1 - .1]
tones = [LINEN, LINEN, TERRA, LINEN, LINEN, STEEL]
rng = random.Random(9)
for i, (a, b) in enumerate(zip(FRAMES, FRAMES[1:])):
    for k in range(SIDES):
        p, q = ANG[k], ANG[(k + 1) % SIDES] + (TAU if k == SIDES - 1 else 0)
        if math.sin((p + q) / 2) * R + CZ < -.12:
            continue
        if 1 <= i <= 3 and (5 <= round(math.degrees(p)) and round(math.degrees(q)) <= 45 or 135 <= round(math.degrees(p)) and round(math.degrees(q)) <= 175):
            continue                             # the side windows go here
        tone = LINEN if k % 6 else STEEL
        if (i, k // 3) in ((1, 0), (3, 5), (2, 4)):
            tone = TERRA                         # panels brought from three other ships
        inset = lambda t, y, d: wall(t, y, d)
        g, h = .012, .05
        vs = [inset(p + g, a + h, .02), inset(q - g, a + h, .02), inset(q - g, b - h, .02), inset(p + g, b - h, .02)]
        ov = [inset(p, a, -.02), inset(q, a, -.02), inset(q, b, -.02), inset(p, b, -.02)]
        loft(bm, [ov, vs], tone)
for y in FRAMES:                                 # frames people can hold on to
    loop = [[wall(t, y + dy, d) for d, dy in ((-.02, -.09), (.10, -.07), (.14, -.03), (.14, .03), (.10, .07), (-.02, .09))] for t in [math.radians(-14 + 208 * q / 40) for q in range(41)]]
    loft(bm, loop, lambda i, k: GOLD if k == 2 and y == FRAMES[2] and 8 < i < 15 else DARK if k in (1, 2, 3) else STEEL)
for y in FRAMES:                                 # bolts, two by two along each frame
    for q in range(0, 41, 4):
        t = math.radians(-6 + 192 * q / 40)
        for dy in (-.085, .085):
            lathe(bm, facing(wall(t, y + dy * .55, .135), -polar(1, t, 0)), [(.017, 0), (.017, .010), (.009, .015)], 6, GOLD if y == FRAMES[2] and 6 < q < 16 else STEEL)
def arc_ring(s, y0, y1, grow, c, d, a0=5, a1=45, n=5):
    """Rounded rectangle laid on the curved wall: grow moves its edges in, d is its depth into the room."""
    lo, hi = R * math.radians(a0) + grow, R * math.radians(a1) - grow
    out = []
    for sy, sa, q0 in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)):
        for q in range(n + 1):
            t = math.radians(q0 + 90 * q / n)
            y = (y0 + y1) / 2 + sy * ((y1 - y0) / 2 - grow - c) + c * math.cos(t)
            a = ((lo + hi) / 2 + sa * ((hi - lo) / 2 - c) + c * math.sin(t)) / R
            out.append(wall(a if s > 0 else math.pi - a, y, d))
    return out


SIDE = list(zip(FRAMES[1:-1], FRAMES[2:-1]))     # three windows a side, one between each pair of ring frames
for s in (-1, 1):
    for i, (a, b) in enumerate(SIDE):
        loft(bm, [arc_ring(s, a, b, g, c, d) for g, c, d in ((0, .01, -.02), (.01, .01, .02), (.12, .26, .02), (.12, .26, .06), (.17, .22, .06), (.20, .20, -.02), (.20, .20, -.26))],
             lambda q, k: LINEN if q < 2 else GOLD if q in (2, 3) and (s, i) == (1, 1) else STEEL if q in (2, 3) else DARK, caps=False)
finish(bm, "Bridge_Shell", room)

bm = bmesh.new()
hw = lambda z: math.sqrt(max(R * R - (z - CZ) ** 2, 0))
FW = hw(0) - .02
block(bm, (-FW, Y0, -.16), (FW, Y1, -.03), DARK)
for i in range(7):                               # floor plates with seams
    for j in range(5):
        a, b = Y0 + (Y1 - Y0) * i / 7, Y0 + (Y1 - Y0) * (i + 1) / 7
        x0, x1 = -FW + 2 * FW * j / 5, -FW + 2 * FW * (j + 1) / 5
        block(bm, (x0 + .012, a + .012, -.03), (x1 - .012, b - .012, 0), TERRA if (i, j) == (5, 1) else STEEL if (i, j) in ((1, 4), (4, 0)) else FLOORM)
lathe(bm, Matrix.Translation((0, .35, 0)), [(.98, -.01), (.98, .010), (.94, .014), (.02, .014)], 40, lambda i, k: GOLD if i == 1 else CLOTH if k % 4 else INDIGO)          # woven mat at the centre
finish(bm, "Bridge_Floor", room)

# ---------------------------------------------------------------- end walls: two windows ahead, the pressure door aft
bm = bmesh.new()


def rounded(cx, cz, w, h, c, y, n=5):
    """Counter-clockwise rounded rectangle in the XZ plane."""
    out = []
    for sx, sz, a0 in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)):
        for q in range(n + 1):
            a = math.radians(a0 + 90 * q / n)
            out.append(Vector((cx + sx * (w / 2 - c) + c * math.cos(a), y, cz + sz * (h / 2 - c) + c * math.sin(a))))
    return out


def bulkhead(bm, y, holes, inward, tone):
    """Flat wall with real openings: the outline is filled around the hole loops, front and back."""
    top = [p for p in [wall(math.radians(q), y, 0) for q in [-11.4 + 202.8 * t / 40 for t in range(41)]]]
    for dy, m in ((0, tone), (-.14 * inward, DARK)):
        edges = []
        for lp in [top, *holes]:
            vs = [bm.verts.new((p.x, y + dy, p.z)) for p in lp]
            edges += [bm.edges.new((a, b)) for a, b in zip(vs, vs[1:] + vs[:1])]
        geo = bmesh.ops.triangle_fill(bm, use_beauty=True, use_dissolve=False, edges=edges)
        inside = lambda p, lp: sum((a.z > p.z) != (b.z > p.z) and p.x < (b.x - a.x) * (p.z - a.z) / (b.z - a.z) + a.x for a, b in zip(lp, lp[1:] + lp[:1])) % 2
        drop = []
        for f in geo["geom"]:
            if isinstance(f, bmesh.types.BMFace):
                f.material_index = m
                if any(inside(f.calc_center_median(), lp) for lp in holes):
                    drop.append(f)
        bmesh.ops.delete(bm, geom=drop, context="FACES_ONLY")


WIN = [(-1.58, 1.82, 1.12, 1.20), (0, 2.18, 1.72, 1.66), (1.58, 1.82, 1.12, 1.20)]                       # the same openings as on the hull
bulkhead(bm, Y0, [rounded(x, z, w, h, .32, 0) for x, z, w, h in WIN], 1, LINEN)
for i, (x, z, w, h) in enumerate(WIN):           # deep armoured frames
    prof = [(.00, -.16), (.00, .02), (.03, .06), (.07, .06), (.085, .0)]
    loft(bm, [rounded(x, z, w + 2 * d, h + 2 * d, .32 + d, Y0 + t) for d, t in prof], lambda q, k: GOLD if q == 2 and i == 1 else DARK if q else STEEL, caps=False)
    for q in range(8):
        a = rounded(x, z, w + .10, h + .10, .37, Y0 + .06, 1)[q]
        lathe(bm, Matrix.Translation(a) @ AFT, [(.018, 0), (.018, .012), (.010, .018)], 8, STEEL)
    if i == 1:                                   # the helm has its own console
        continue
    box(bm, Matrix.Translation((x, Y0 + .08, z - h / 2 - .22)), (w, .20, .08), DARK)             # sill rail with controls
    box(bm, Matrix.Translation((x, Y0 + .13, z - h / 2 - .16)) @ Matrix.Rotation(-.5, 4, "X"), (w - .1, .18, .05), LINEN)
    for q in range(5):
        lathe(bm, Matrix.Translation((x - .36 + q * .18, Y0 + .15, z - h / 2 - .135)) @ Matrix.Rotation(-.5, 4, "X"), [(.028, 0), (.028, .03), (.018, .036)], 10, (GOLD, AMBER, STEEL, BLUE, TERRA)[(q + i) % 5])
    tube(bm, [(x - .50, Y0 + .10, z - h / 2 - .24), (x - .50, Y0 + .32, z - h / 2 - .22), (x + .50, Y0 + .32, z - h / 2 - .22), (x + .50, Y0 + .10, z - h / 2 - .24)], .022, GOLD, 8)      # lean rail
for x, z, w, h in WIN:                           # shutter housings under the sills
    block(bm, (x - w / 2 - .12, Y0 + .02, z - h / 2 - .27), (x + w / 2 + .12, Y0 + .16, z - h / 2 - .14), STEEL)
bulkhead(bm, Y1, [rounded(0, 1.04, 1.16, 2.06, .28, 0)], -1, LINEN)
loft(bm, [rounded(0, 1.04, 1.16 + 2 * d, 2.06 + 2 * d, .28 + d, Y1 + t) for d, t in ((0, .16), (0, -.02), (.05, -.08), (.15, -.08), (.18, 0))], lambda q, k: DARK if q in (1, 3) else GOLD if q == 2 else STEEL, caps=False)
finish(bm, "Bridge_Bulkheads", room)
bm = bmesh.new()
for x, z, w, h in WIN:
    f = bm.faces.new([bm.verts.new(p) for p in rounded(x, z, w, h, .32, Y0 - .08)])
    f.material_index = GLASS
for s in (-1, 1):
    for a, b in SIDE:                            # curved panes in five strips
        lo, hi = R * math.radians(5) + .20, R * math.radians(45) - .20
        for q in range(5):
            u = [(lo + (hi - lo) * e / 5) / R for e in (q, q + 1)]
            u = u if s > 0 else [math.pi - e for e in u]
            f = bm.faces.new([bm.verts.new(p) for p in (wall(u[0], a + .2, -.12), wall(u[0], b - .2, -.12), wall(u[1], b - .2, -.12), wall(u[1], a + .2, -.12))])
            f.material_index = GLASS
finish(bm, "Bridge_WindowGlass", room)

bm = bmesh.new()                                 # the bow platform, two easy steps up, and the helm's own step
DAIS, HELM, EDGE_Y = .50, .85, -2.55
block(bm, (-hw(DAIS) + .16, Y0, DAIS - .10), (hw(DAIS) - .16, EDGE_Y, DAIS - .01), DARK)
for j in range(5):
    x0, x1 = -2.72 + 5.44 * j / 5, -2.72 + 5.44 * (j + 1) / 5
    block(bm, (x0 + .01, Y0 + .01, DAIS - .02), (x1 - .01, EDGE_Y - .01, DAIS), STEEL if j == 4 else FLOORM)
block(bm, (-2.72, EDGE_Y - .06, .0), (2.72, EDGE_Y - .02, DAIS - .10), LINEN)
block(bm, (-2.72, EDGE_Y - .03, DAIS - .05), (2.72, EDGE_Y + .02, DAIS + .004), GOLD)
for z, y in ((.25, EDGE_Y + .36),):
    block(bm, (-1.45, EDGE_Y, 0), (1.45, y, z - .02), DARK)
    block(bm, (-1.45, EDGE_Y, z - .02), (1.45, y, z), FLOORM)
    block(bm, (-1.45, y - .05, z - .05), (1.45, y + .01, z + .004), GOLD)
loft(bm, [rounded_floor for rounded_floor in ([Vector((sx * .56 * k, y, z)) for sx, y in ((1, Y0 + .16), (1, -2.92), (-1, -2.92), (-1, Y0 + .16))] for k, z in ((1, DAIS), (1, HELM - .03), (.97, HELM)))], lambda i, k: TERRA if i else LINEN)
block(bm, (-.50, -2.93, DAIS), (.50, -2.68, DAIS + .17), STEEL)
block(bm, (-.50, -2.71, DAIS + .13), (.50, -2.67, DAIS + .174), GOLD)
for s in (-1, 1):                                # warm light under the step edge
    block(bm, (min(s * 1.5, s * 2.6), EDGE_Y + .015, .30), (max(s * 1.5, s * 2.6), EDGE_Y + .03, .34), WARM)
finish(bm, "Bridge_Platform", room)

bm = bmesh.new()                                 # corridor beyond the door, so it opens onto something finished
loft(bm, [rounded(0, 1.10, 1.7, 2.25, .5, y) for y in (Y1 + .15, Y1 + 2.5)], lambda i, k: FLOORM if 12 <= k < 23 and k == 17 else LINEN if k % 6 == 5 else STEEL, caps=False)
f = bm.faces.new([bm.verts.new(p) for p in rounded(0, 1.10, 1.7, 2.25, .5, Y1 + 2.5)])
f.material_index = TERRA
for s in (-1, 1):
    block(bm, (s * .60 - .05, Y1 + .4, 2.10), (s * .60 + .05, Y1 + 2.3, 2.15), WARM)
finish(bm, "Bridge_Corridor", room)

bm = bmesh.new()                                 # sliding pressure door
loft(bm, [rounded(0, 0, w, h, c, y) for w, h, c, y in ((1.20, 2.10, .30, -.05), (1.26, 2.16, .33, -.02), (1.26, 2.16, .33, .03), (1.20, 2.10, .30, .06))], lambda i, k: GOLD if i == 1 else TERRA)
loft(bm, [rounded(0, .48, w, h, c, y) for w, h, c, y in ((.40, .40, .19, -.085), (.32, .32, .15, -.085), (.32, .32, .15, -.055))], lambda i, k: GLASS if i > 1 else DARK)
for z in (-.10, -.55):
    box(bm, Matrix.Translation((0, -.07, z)), (.85, .04, .07), LINEN)
tube(bm, [(-.36, -.06, -.33), (-.36, -.15, -.33), (.10, -.15, -.33), (.10, -.06, -.33)], .020, GOLD, 8)
door = finish(bm, "Bridge_Door", room, (0, Y1 + .10, 1.04))

# ---------------------------------------------------------------- the circle: five benches, consoles and visors
SEAT_H, CIRCLE, RC = .40, Vector((0, .35, 0)), 1.72
names = ("Watchkeeper", "Helm", "Systems", "Shield", "Rescue")
bearing = [math.radians(q) for q in (63, 90, 171, 9, 117)]                # measured from +X, bow at 270; four share a horseshoe open to the bow, the helm has the window
visors, seats = [], []
for n, (who, a) in enumerate(zip(names, bearing)):
    out = Vector((math.cos(a), math.sin(a), 0))
    spot = Vector((0, -3.30, .85)) if n == 1 else CIRCLE + out * RC
    m = Matrix.Translation(spot) @ Matrix.Rotation(a - math.pi / 2, 4, "Z")          # local -Y faces the centre
    t = lambda x, y, z: m @ Matrix.Translation((x, y, z))
    bm = bmesh.new()
    curve = lambda r, z0, z1, h0, h1, mat: loft(bm, [[m @ Vector((x, y, z)) for y, z in ((h0, z0), (h1, z0), (h1, z1), (h0, z1))] for x in [(-.38 + .76 * q / 8) for q in range(9)]], mat)
    for s in (-1, 1):                            # frame of an old shuttle bench
        tube(bm, [m @ Vector((s * .30, -.18, 0)), m @ Vector((s * .30, -.16, .28)), m @ Vector((s * .30, .20, .28)), m @ Vector((s * .30, .24, 0))], .024, DARK, 8)
        lathe(bm, t(s * .30, -.18, 0), [(.06, 0), (.06, .012), (.03, .02)], 10, STEEL)
        lathe(bm, t(s * .30, .24, 0), [(.06, 0), (.06, .012), (.03, .02)], 10, STEEL)
        tube(bm, [m @ Vector((s * .36, .22, .30)), m @ Vector((s * .39, .20, .56)), m @ Vector((s * .39, -.06, .60))], .020, STEEL, 8)       # arm rest
        loft(bm, [[m @ Vector((s * .39 + x, y, z)) for x, z in ((-.035, .60), (.035, .60), (.030, .635), (-.030, .635))] for y in (-.10, -.08, .16, .18)], INDIGO)
        tube(bm, [m @ Vector((s * .20, .185, .70)), m @ Vector((s * .17, .16, .46)), m @ Vector((s * .06, .06, .412))], .014, TERRA, 6)      # restraint straps
    pad = lambda x0, x1, y0, y1, z0, z1, c: loft(bm, [[m @ Vector((x, y, z)) for x, y in ((x0 + d, y0 + d), (x1 - d, y0 + d), (x1 - d, y1 - d), (x0 + d, y1 - d))] for z, d in ((z0, c), (z0 + c, 0), (z1 - c, 0), (z1, c))], INDIGO if n % 2 else TERRA)
    box(bm, t(0, .0, .295), (.74, .50, .035), STEEL)
    pad(-.36, -.005, -.24, .22, .310, SEAT_H, .03)
    pad(.005, .36, -.24, .22, .310, SEAT_H, .03)
    for z0, z1, y in ((.47, .70, .262), (.715, .95, .285)):                # back cushions, held on a curved band
        loft(bm, [[m @ Vector((x * k, y + d, lerp_(z0, z1, u))) for x, u in ((-.34, .06), (.34, .06), (.36, .5), (.34, .94), (-.34, .94), (-.36, .5))] for d, k in ((-.055, .95), (-.03, 1), (.02, 1))], INDIGO if n % 2 else TERRA)
    band = [m @ Vector((.40 * math.sin(q), .335 - .10 * (1 - math.cos(q)) , 0)) for q in [math.radians(-80 + 160 * i / 10) for i in range(11)]]
    for z in (.56, .86):
        loft(bm, [[p + Vector((0, 0, z + dz)) + (p - m.translation).normalized() * d for dz, d in ((-.03, 0), (.03, 0), (.03, .012), (-.03, .012))] for p in band], GOLD if n == 0 else STEEL)
    if n == 0:                                   # the mend that marks the watchkeeper's seat
        pts = [(-.30, .93), (-.17, .86), (-.10, .75), (.04, .69), (.10, .58), (.26, .52)]
        for (x0, z0), (x1, z1) in zip(pts, pts[1:]):
            tube(bm, [m @ Vector((x0, .195 + .02 * (z0 < .7) * -1, z0)), m @ Vector((x1, .195 + .02 * (z1 < .7) * -1, z1))], .007, GOLD, 6)
    # small console in front, open at the knees, each rebuilt from something else
    cy = -.66
    tone = (LINEN, TERRA, LINEN, STEEL, INDIGO)[n]
    lathe(bm, t(0, cy - .06, 0), [(.15, 0), (.15, .02), (.055, .05), (.050, .56), (.10, .62)], 14, lambda i, k: DARK if i != 3 else STEEL)
    face = m @ Matrix.Translation((0, cy, .70)) @ Matrix.Rotation(math.radians(24), 4, "X")
    loft(bm, [[face @ Vector((x * k, y * k, z)) for x, y in [(p.x, p.z) for p in rounded(0, 0, .74, .34, .11, 0, 4)]] for k, z in ((.80, -.10), (1, -.02), (1, .015), (.95, .03))], lambda i, k: GOLD if i == 1 and n in (0, 3) else DARK if i == 0 else tone)
    box(bm, face @ Matrix.Translation((0, .055, .034)), (.40, .17, .012), DARK)
    for q in range(6):                           # simple level bars, no text
        h = rng.uniform(.03, .12)
        box(bm, face @ Matrix.Translation((-.15 + q * .06, -.015 + h / 2, .042)), (.032, h, .006), AMBER if q % 3 else BLUE)
    lathe(bm, face @ Matrix.Translation((.275, .055, .03)), [(.055, 0), (.055, .012), (.040, .014), (.004, .014)], 18, lambda i, k: BLUE if i > 1 else STEEL)
    for q in range(4):
        lathe(bm, face @ Matrix.Translation((-.285 + (q % 2) * .055, .02 + (q // 2) * .06, .03)), [(.016, 0), (.016, .022), (.010, .026)], 8, (GOLD, STEEL, TERRA, AMBER)[(q + n) % 4])
    for x in (-.12, .12):                        # two levers with cloth-wrapped handles
        tube(bm, [face @ Vector((x, -.105, .02)), face @ Vector((x, -.115, .085))], .008, STEEL, 6)
        tube(bm, [face @ Vector((x, -.115, .08)), face @ Vector((x, -.120, .135))], .016, INDIGO, 8)
    tube(bm, [face @ Vector((-.36, -.14, 0)), face @ Vector((-.36, -.19, .05)), face @ Vector((.36, -.19, .05)), face @ Vector((.36, -.14, 0))], .012, GOLD, 6)
    finish(bm, f"Station_{n + 1}_{who}", room)
    pointer(f"Seat_{n + 1:02d}", room, m @ Vector((0, .02, 0)), -out)
    seats.append((m, out))
    hull(f"Collision_Station_{n + 1}", [m @ Vector(p) for p in [(x, y, z) for x in (-.40, .40) for y in (-.24, .36) for z in (0, .95)]], room)
    hull(f"Collision_Console_{n + 1}", [m @ Vector(p) for p in [(x, y, z) for x in (-.37, .37) for y in (cy - .20, cy + .18) for z in (.5, .80)]], room)
    if n == 1:                                   # the helm looks out for itself
        continue
    # visor: hood on a telescoping mast from the ceiling, joined to the periscopes on the hull
    top = CZ + math.sqrt(max((R - .14) ** 2 - (CIRCLE + out * (RC - .36)).x ** 2, 0))
    base = CIRCLE + out * (RC - .36)
    bm = bmesh.new()
    lathe(bm, Matrix.Translation(base), [(.10, top + .05), (.10, top - .10), (.062, top - .13), (.062, top - .55), (.068, top - .56), (.068, top - .60), (.050, top - .61)], 14, lambda i, k: GOLD if i in (4, 5) else DARK if i < 2 else LINEN)
    finish(bm, f"VisorMast_{n + 1}", room)
    EYE = 1.175                                  # eye height of a seated Amarit
    bm = bmesh.new()
    turn_ = Matrix.Rotation(a - math.pi / 2, 4, "Z")
    v = lambda x, y, z: turn_ @ Vector((x, y, z))
    lathe(bm, Matrix(), [(.045, .16), (.045, top - .58 - EYE + .30)], 12, STEEL)
    hood = [[v(p.x, y, p.z) for p in rounded(0, 0, w, h, c, 0, 4)] for w, h, c, y in ((.20, .13, .06, -.13), (.25, .17, .08, -.10), (.25, .17, .08, .02), (.23, .125, .055, .085), (.215, .105, .045, .085), (.19, .085, .04, .03))]
    loft(bm, hood, lambda i, k: INDIGO if i in (2, 3) else BLUE if i == 5 else TERRA if n in (1, 4) else LINEN if i < 2 else DARK)
    lathe(bm, Matrix.Translation((0, 0, .08)), [(.075, 0), (.075, .05), (.045, .09)], 12, GOLD)
    for s in (-1, 1):
        tube(bm, [v(s * .125, -.04, 0), v(s * .19, -.03, -.01), v(s * .20, .03, -.03)], .013, STEEL, 8)
        tube(bm, [v(s * .20, .025, -.02), v(s * .205, .05, -.09)], .018, INDIGO, 8)
    visors.append((finish(bm, f"Visor_{n + 1}", room, base + out * -.02 + Vector((0, 0, EYE + .46))), base + out * -.02))

for i, s in enumerate((-1, 1)):                  # two lookouts: heading straight ahead at the windows
    pointer(f"Stand_{i + 1:02d}", room, (s * 1.58, Y0 + .58, .50), (0, -1, 0))
pointer("Ship_Origin", room, (0, 31.7, -5.75), (0, -1, 0))

# ---------------------------------------------------------------- lived-in fittings along the walls
bm = bmesh.new()
for s in (-1, 1):
    for y0, y1 in ((-2.35, -1.05), (1.05, 2.35)):                          # wall cabinets with rounded edges
        x0 = hw(1.2) - .02
        loft(bm, [[Vector((s * (x0 - d), y, z)) for d, z in ((.0, .10), (.36, .10), (.42, .16), (.42, .86), (.36, .92), (.02, .92))] for y in (y0, y0 + .03, y1 - .03, y1)], TERRA if (s, y0 < 0) == (1, True) else LINEN)
        for q in range(3):
            y = y0 + .22 + q * .43
            box(bm, Matrix.Translation((s * (x0 - .425), y, .52)), (.014, .36, .60), STEEL if q % 2 else LINEN)
            box(bm, Matrix.Translation((s * (x0 - .44), y, .74)), (.022, .16, .028), GOLD)
    for y in FRAMES[1:-1]:                       # warm strips along the frames
        loft(bm, [[wall(t, y + .10 + dy, .035) for dy in (0, .05)] + [wall(t, y + .10 + dy, .005) for dy in (.05, 0)] for t in [math.radians((90 - s * (28 + 34 * q / 6))) for q in range(7)]], WARM)
    tube(bm, [wall(math.radians(90 - s * 87.5), -2.45, .17), wall(math.radians(90 - s * 87.5), 2.45, .17)], .020, GOLD, 8)       # hand line under the windows
    tube(bm, [wall(math.radians(90 - s * 14), Y0 + .2, .22), wall(math.radians(90 - s * 14), Y1 - .2, .22)], .075, STEEL if s > 0 else TERRA, 12)          # air duct and conduit
    tube(bm, [wall(math.radians(90 - s * 20), Y0 + .2, .20), wall(math.radians(90 - s * 20), Y1 - .2, .20)], .030, GOLD, 8)
    for y in (-3.4, -1.7, 0, 1.7, 3.4):          # duct outlets
        c = wall(math.radians(90 - s * 14), y, .30)
        lathe(bm, facing(c, (0, 0, -1)), [(.05, -.04), (.085, 0), (.085, .02), (.06, .02), (.03, .0)], 12, DARK)
for y, w in ((3.32, .9),):                       # large wall repeaters
    for s in (-1, 1):
        a = math.radians(18) if s > 0 else math.radians(162)
        fr = facing(wall(a, y, .07), -polar(1, a, 0), (0, 0, 1))
        loft(bm, [[fr @ Vector((p.x, p.z, z)) for p in rounded(0, 0, 1.15 * k, .62 * k, .10, 0, 3)] for k, z in ((1, -.05), (1, .02), (.95, .03), (.93, .015))], lambda i, k: STEEL if i == 0 else GOLD if i == 1 else DARK)
        cx = [(.20 * math.cos(q), .20 * math.sin(q)) for q in [TAU * i / 28 for i in range(28)]]
        for r_, m_ in ((1.0, AMBER), (.62, BLUE)):                         # course rings
            tube(bm, [fr @ Vector((-.22 + x * r_, z * r_, .028)) for x, z in cx], .006, m_, 5, closed=True)
        for q in range(7):
            h = rng.uniform(.05, .34)
            box(bm, fr @ Matrix.Translation((.10 + q * .062, -.20 + h / 2, .024)), (.034, h, .008), AMBER if q % 3 else BLUE)
for i in range(4):                               # shelf of tended seedlings, and a rack of cups that lock in place
    c = Vector((-(hw(1.2) - .22), 1.2 + i * .30, .92))
    lathe(bm, Matrix.Translation(c), [(.055, 0), (.075, .03), (.080, .13), (.066, .13), (.060, .10), (.01, .10)], 12, lambda q, k: SOILM if q == 4 else TERRA)
    for q in range(6):
        d = Vector((math.cos(q * 1.05 + i), math.sin(q * 1.05 + i), 0))
        loft(bm, [[c + Vector((0, 0, .10)) + d * r_ + Vector((0, 0, z)) + d.cross(Vector((0, 0, 1))) * w_ for w_ in (-w2, w2)] + [c + Vector((0, 0, .098)) + d * r_ + Vector((0, 0, z))] for r_, z, w2 in ((.0, 0, .004), (.04, .08, .016), (.09, .11, .003))], LEAF)
    c = Vector((hw(1.2) - .22, 1.25 + i * .22, .92))
    lathe(bm, Matrix.Translation(c), [(.050, 0), (.055, .010), (.040, .012), (.043, .10), (.037, .10), (.034, .02)], 12, lambda q, k: DARK if q < 2 else (LINEN, TERRA, INDIGO, GOLD)[i])
finish(bm, "Bridge_Fittings", room)

# shutters, stowed in their housing above the windows
finish_shutters = []
for i, (x, z, w, h) in enumerate(WIN):
    b = bmesh.new()
    L_ = h + .20
    for q in range(6):                           # slats stand on the sill and unroll upward
        zz = L_ * q / 6
        loft(b, [[Vector((sx * (w / 2 + .09), y, zz + dz)) for y, dz in ((0, 0), (.022, .03), (.022, L_ / 6 - .03), (0, L_ / 6))] for sx in (-1, 1)], TERRA if (q + i) % 4 == 0 else STEEL)
    ob = finish(b, f"Shutter_{i + 1}", room, (x, Y0 + .10, z - h / 2 - .10))
    ob.scale = (1, 1, .03)
    finish_shutters.append(ob)
side_shutters = []                               # curved shutters, parked under the ceiling and turned down over the side windows
for s in (-1, 1):
    b = bmesh.new()
    for i, (a, c) in enumerate(SIDE):
        for q in range(6):
            t0, t1 = math.radians(6.5 + 6.2 * q), math.radians(6.5 + 6.2 * (q + 1) - .5)
            loft(b, [[Vector((s * r * math.cos(t), y, r * math.sin(t))) for r, t in ((R - .075, t0), (R - .095, t0), (R - .095, t1), (R - .075, t1))] for y in (a + .10, c - .10)], TERRA if (q + i) % 4 == 0 else STEEL)
    ob = finish(b, f"Shutter_Side_{'Stbd' if s < 0 else 'Port'}", room, (0, 0, CZ))
    ob.rotation_mode = "XYZ"
    ob.rotation_euler = (0, -s * math.radians(43), 0)
    side_shutters.append((ob, -s * math.radians(43)))

hull_box("Collision_Bridge_Floor", (-FW, Y0, -.15), (FW, Y1 + 2.4, 0), room)
for s, nm in ((-1, "Stbd"), (1, "Port")):
    hull(f"Collision_Bridge_Wall_{nm}", [(s * x, y, z) for x, z in ((FW - .30, 0), (FW - .30, .95), (R - .02, .95), (R, 0), (2.4, 2.45), (2.8, 2.6)) for y in (Y0, Y1)], room)
hull_box("Collision_Bridge_Fore", (-R, Y0 - .2, 0), (R, Y0 + .12, .95), room)
hull_box("Collision_Bridge_Glass", (-2.4, Y0 - .2, .95), (2.4, Y0 - .02, 3.2), room)
hull_box("Collision_Bridge_Platform", (-2.72, Y0, 0), (2.72, EDGE_Y, DAIS), room)
hull_box("Collision_Bridge_Step", (-1.45, EDGE_Y, 0), (1.45, EDGE_Y + .36, .25), room)
hull("Collision_Bridge_HelmStep", [(x, y, z) for x in (-.56, .56) for y, z in ((Y0, DAIS), (Y0, HELM), (-2.92, HELM), (-2.68, DAIS + .17), (-2.68, DAIS))], room)
for s in (-1, 1):
    hull_box(f"Collision_Bridge_Aft_{'Stbd' if s < 0 else 'Port'}", (min(s * .60, s * R), Y1 - .05, 0), (max(s * .60, s * R), Y1 + .15, 2.6), room)
hull_box("Collision_Bridge_Door", (-.6, -.06, -1.03), (.6, .06, 1.05), door)

unwrap(tree(room))
keys(door, "Door_Open", "location", range(1, 32, 3), lambda f: Vector((1.30 * smooth(1, 31, f), Y1 + .10, 1.04)))
for i, (ob, base) in enumerate(visors):
    keys(ob, "Visors_Lower", "location", range(1, 50, 3), lambda f: Vector((base.x, base.y, EYE + .46 * (1 - smooth(1 + i * 3, 36 + i * 3, f)))))
for ob in finish_shutters:
    keys(ob, "Shutters_Close", "scale", range(1, 38, 3), lambda f: Vector((1, 1, .03 + .97 * smooth(1, 37, f))))
for ob, up in side_shutters:
    keys(ob, "Shutters_Close", "rotation_euler", range(1, 38, 3), lambda f: Vector((0, up * (1 - smooth(1, 37, f)), 0)))
export("lamp_unbroken_bridge.glb", room)
print("BUILD OK triangles:", triangles(tree(room)), "materials:", len({m.name for o in tree(room) if o.type == "MESH" for m in o.data.materials}))

# ---------------------------------------------------------------- crew in their places, for the pictures and the fit check
source = open(os.path.join(HERE, "build_character.py"), encoding="utf8").read()
source = source[:source.index("# ---------------------------------------------------------------- export")].replace("bpy.ops.wm.read_factory_settings(use_empty=True)", "")
crew = {"__file__": os.path.join(HERE, "build_character.py"), "__name__": "crew"}
exec(compile(source, "build_character.py", "exec"), crew)
arm, body, head = crew["arm"], crew["body"], crew["head"]
for t in head.data.shape_keys.animation_data.nla_tracks:
    t.mute = True
people, looks = [], {}
for tone in crew["TONES"]["amarit"]:             # the four skin tones, for face and hands
    skin = crew["MATS"][crew["SKIN"]].copy()
    skin.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*crew["TONES"]["amarit"][tone][0], 1)
    looks[tone] = skin, crew["palette"]("face_" + tone, crew["colors"](crew["dressed"]("amarit", tone)), False)[0]


def seat_person(label, spot, pose_, bob=0.0, tone="gold"):
    """Copies the crew member onto a station, holding a pose."""
    e = bpy.data.objects[spot]
    crew["pose"](1, pose_, bob)
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    for part, paint in ((body, looks[tone][0]), (head, looks[tone][1])):
        me = bpy.data.meshes.new_from_object(part.evaluated_get(dg), depsgraph=dg)
        me.materials[crew["SKIN"] if part is body else 0] = paint
        ob = link(bpy.data.objects.new(label, me), None)
        ob.matrix_world = e.matrix_world.copy()
        people.append(ob)
    return ob


def working(tag_shift=0.0, look=0.0):
    p = crew["seated"](0, look)
    lift = (0, 0, crew["SIT"])
    for tag, sx in (("L", 1), ("R", -1)):        # hands on the two levers of the console
        p.update(crew["reach"](tag, (sx * .135, -.375 + tag_shift * sx, .800), (sx * 1, .4, -.5), (-sx * .05, -1, -.10), (0, -.10, -1), p["chest"], crew["BONES"]["chest"][0], 24, lift))
    return p


for i in range(5):
    seat_person(f"Crew_{i + 1}", f"Seat_{i + 1:02d}", working(.02 * (i % 2), (0, 14, -10, 8, -16)[i]), crew["SIT"], ("bronze", "gold", "pearl", "night", "gold")[i])
seat_person("Lookout_1", "Stand_01", crew["stand"](1, 6), 0, "night")
seat_person("Lookout_2", "Stand_02", crew["stand"](0, -10), 0, "bronze")
arm.hide_render = body.hide_render = head.hide_render = True
crew["pose"](1, crew["stand"](0))

studio(stars=True, bloom=.16)
sun("Starlight", (-.55, .45, -.60), 3.2, (1, .90, .78))
sun("Skylight", (.5, .5, -.6), .7, (.55, .66, 1), 30, False)
for y in (-2.9, -.6, 1.6, 3.4):
    lamp("Cabin", (0, y, 3.05), 150, (1, .74, .48), .7)
lamp("Centre", (0, .35, 2.6), 110, (1, .80, .58), .6)
for s in (-1, 1):
    lamp("Side", (s * 2.2, -1.7, 1.7), 26, (1, .70, .44), .4)
    lamp("Side", (s * 2.2, 1.7, 1.7), 26, (1, .70, .44), .4)
lamp("Corridor", (0, Y1 + 1.3, 1.9), 40, (1, .72, .46), .3)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "lamp_unbroken_bridge.blend"))

# outside the glass: the bay roof and the bow bands, simply sketched from the real ship file
with bpy.data.libraries.load(os.path.join(HERE, "lamp_unbroken.blend")) as (src, dst):
    dst.objects = [n for n in src.objects if n.startswith(("BayHull", "ShieldBand_1", "RadiatorBand_1", "Frame", "RingEquipment", "TubesAndTractor", "BandHinges", "LampUnbroken", "Bands", "Bay", "FieldNode_1", "BeamProjector", "AirlockDoor", "Lifeboat", "Habitat", "Module_Commons", "Module_Refuge", "Spine", "Keel"))
                   and not n.startswith(("BayDoor", "BayInterior", "BayField", "BayClamp", "BayLight", "Baylight"))]
outside = [o for o in dst.objects if o]
for ob in outside:
    scene.collection.objects.link(ob)
    if ob.parent is None:
        ob.location = Vector((0, 31.7, -5.75))
    if ob.animation_data:
        for t in ob.animation_data.nla_tracks:
            t.mute = True

show("Visors_Lower")
shoot("12_bridge_wide", (1.35, 3.95, 2.45), (-.25, -1.6, 1.05), 1, 17)
shoot("13_bridge_station", (1.75, -1.65, 1.95), (-.15, -3.75, 1.45), 1, 22)
for o in people:
    if o.name.split(".")[0] in ("Lookout_1", "Crew_2"):
        o.hide_render = True
shoot("14_bridge_view", (0, -3.38, 2.01), (0, -30, 1.4), 1, 20)
shoot("check_side", (1.15, 1.2, 1.35), (-3, -1.1, 1.75), 1, 20)
shoot("check_top", (0, .35, 2.9), (0, .3499, 0), 49, 12)
show("Shutters_Close")
shoot("check_shutters", (1.3, 1.6, 1.9), (-1.2, -3.0, 1.7), 37, 17)
shoot("check_door", (-1.7, 1.9, 1.7), (.1, Y1, 1.0), 31, 20)
