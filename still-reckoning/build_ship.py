"""Still Reckoning, a deep-survey ship of the Quiet Order, and its launch, Small Proof.

Builds both from nothing, exports still_reckoning.glb and small_proof.glb, saves still_reckoning.blend, renders.
Run: python ../tools/run_blender.py build_ship.py [options]
Options: view names to render only those (1_hero 6_craft), "none" for no renders, "draft" for small quick ones.
The other build scripts in this folder import the helpers in the first half of this file.

Meters. Bow along -Y, up +Z, port +X, origin at the ship's center. The ship thrusts along its long axis, so its decks
are stacked along Y like the floors of a tower, 3 m apart.

Purpose: science. The Order builds ships to measure one thing for years without error, so the best place on the hull,
the clear port bow, belongs to the seven apertures of the long-baseline array.

Five tall blades of unequal length, all cut at the bow to the same rake. Two are hulls: flat walls facing each other,
one long convex curve outside. The channel between them holds the field plates of the faster-than-light drive and one
unbroken line of light from bow to stern. Three are armored radiators that move outward on struts. The hulls sit at different heights, so the
line shows along the crown from port and along the keel from starboard.
"""
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
DRAFT = "draft" in ARGS
VIEWS = [a for a in ARGS if a != "draft"]
random.seed(11)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.fps = 30


# ---------------------------------------------------------------- materials
def material(name, color, metallic=0.0, rough=0.5, glow=0.0, alpha=1.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Metallic"].default_value = metallic
    b.inputs["Roughness"].default_value = rough
    b.inputs["Alpha"].default_value = alpha
    if glow:
        b.inputs["Emission Color"].default_value = (*color, 1)
        b.inputs["Emission Strength"].default_value = glow
    return m


IVORY_LIGHT = (1.0, .78, .47)              # the Order's signature light
MATS = [
    material("Charcoal ceramic", (.034, .034, .038), .25, .40),
    material("Charcoal hull", (.105, .103, .106), .3, .40),
    material("Warm grey hull", (.36, .33, .295), .25, .42),
    material("Pale gold", (.86, .68, .40), 1.0, .28),
    material("Armored glass", (.015, .02, .03), .3, .06),
    material("Cabin light", (1.0, .72, .42), 0, .5, 1.7),
    material("Ivory light", IVORY_LIGHT, 0, .5, 1.9),
    material("Port light", (1.0, .05, .03), 0, .5, 4.0),
    material("Starboard light", (.05, 1.0, .25), 0, .5, 4.0),
    material("Stern light", (1.0, 1.0, 1.0), 0, .5, 3.0),
    material("Port light, unlit", (.075, .008, .006), 0, .22),
]
CHAR, COMP, HULL, GOLD, GLASS, CABIN_LIGHT, DRIVE, RED, GREEN, WHITE, RED_OFF = range(11)


# ---------------------------------------------------------------- mesh helpers
def empty(name, parent=None, size=5, at=(0, 0, 0), exhaust=None):
    """Marker. With exhaust given, its -Y axis points along that direction."""
    ob = bpy.data.objects.new(name, None)
    ob.empty_display_size = size
    bpy.context.collection.objects.link(ob)
    ob.parent, ob.location = parent, at
    if exhaust is not None:
        d = Vector(exhaust).normalized()
        q = Matrix.Rotation(math.pi, 3, "Z").to_quaternion() if d.y > .999 else Vector((0, -1, 0)).rotation_difference(d)
        ob.rotation_euler = q.to_euler()
    return ob


def finish(bm, name, parent, origin=(0, 0, 0), bevel=0.0, smooth_shade=False):
    """Origin is in the parent's space; the mesh was modelled in that space too."""
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bmesh.ops.translate(bm, verts=bm.verts, vec=-Vector(origin))
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    used = sorted({p.material_index for p in mesh.polygons})
    for p in mesh.polygons:
        p.material_index = used.index(p.material_index)
        p.use_smooth = smooth_shade
    for i in used:
        mesh.materials.append(MATS[i])
    if smooth_shade:
        mesh.set_sharp_from_angle(angle=math.radians(30))
    ob = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(ob)
    ob.parent = parent
    ob.location = origin
    if bevel:
        mod = ob.modifiers.new("Bevel", "BEVEL")
        mod.width, mod.segments, mod.limit_method = bevel, 1, "ANGLE"
    return ob


def ghost(ob):
    """Game volume: no material, wireframe in the viewport, never rendered."""
    ob.data.materials.clear()
    ob.hide_render, ob.display_type = True, "WIRE"
    return ob


def solid(name, parent, lo, hi, m=None):
    """Collision_ or Trigger_ box given by two corners in the parent's space."""
    bm = bmesh.new()
    box(bm, lo, hi, 0, m)
    return ghost(finish(bm, name, parent))


def convex(name, parent, points):
    """Collision_ mesh: the convex hull of some points."""
    bm = bmesh.new()
    for p in points:
        bm.verts.new(p)
    geo = bmesh.ops.convex_hull(bm, input=list(bm.verts))
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    return ghost(finish(bm, name, parent))


def is_solid(ob):
    return ob.name.startswith(("Collision_", "Trigger_"))


def box(bm, lo, hi, mat, m=None):
    lo, hi = Vector(lo), Vector(hi)
    a = Vector(map(min, lo, hi))
    b = Vector(map(max, lo, hi))
    t = Matrix.Translation((a + b) / 2) @ Matrix.Diagonal((*(b - a), 1))
    geo = bmesh.ops.create_cube(bm, size=1, matrix=(m @ t) if m else t)
    for f in {f for v in geo["verts"] for f in v.link_faces}:
        f.material_index = mat


def along(p, q):
    """Matrix at p with Z toward q."""
    d = Vector(q) - Vector(p)
    m = d.to_track_quat("Z", "X").to_matrix().to_4x4()
    m.translation = p
    return m, d.length


def beam(bm, p, q, w, mat, m=None, h=None):
    t, n = along(p, q)
    box(bm, (-w / 2, -(h or w) / 2, 0), (w / 2, (h or w) / 2, n), mat, (m @ t) if m else t)


def lathe(bm, p, q, rows, m=None, seg=16):
    """Round part along p to q. rows: (distance, radius, material of the band that follows)."""
    t, _ = along(p, q)
    t = (m @ t) if m else t
    rot = math.pi / seg
    rings = [[bm.verts.new(t @ Vector((r * math.cos(rot + k * math.tau / seg), r * math.sin(rot + k * math.tau / seg), z)))
              for k in range(seg)] for z, r, _ in rows]
    for a, b, row in zip(rings, rings[1:], rows):
        for k in range(seg):
            bm.faces.new((a[k], a[(k + 1) % seg], b[(k + 1) % seg], b[k])).material_index = row[2]
    bm.faces.new(rings[0]).material_index = rows[0][2]
    bm.faces.new(rings[-1]).material_index = rows[-1][2]


def tube(bm, p, q, r0, r1, mat, m=None, seg=12, inner=None):
    n = (Vector(q) - Vector(p)).length
    lathe(bm, p, q, [(0, r0, mat), (n, r1, mat if inner is None else inner)], m, seg)


def ring_loft(bm, rings, mats, caps=True):
    """Closed skin through rings of points; mats gives the material of each band."""
    loops = [[bm.verts.new(p) for p in r] for r in rings]
    n = len(loops[0])
    for a, b, mat in zip(loops, loops[1:], mats):
        for k in range(n):
            bm.faces.new((a[k], a[(k + 1) % n], b[(k + 1) % n], b[k])).material_index = mat
    if caps:
        bm.faces.new(loops[0]).material_index = mats[0]
        bm.faces.new(loops[-1]).material_index = mats[-1]


def curve(knots, y):
    """Smooth monotone curve through (y, value...) knots; returns the values at y."""
    if y <= knots[0][0]:
        return list(knots[0][1:])
    for i in range(len(knots) - 1):
        a, b = knots[i], knots[i + 1]
        if y <= b[0]:
            h = b[0] - a[0]
            u = (y - a[0]) / h
            out = []
            for k in range(1, len(a)):
                d = (b[k] - a[k]) / h
                before = (a[k] - knots[i - 1][k]) / (a[0] - knots[i - 1][0]) if i else d
                after = (knots[i + 2][k] - b[k]) / (knots[i + 2][0] - b[0]) if i + 2 < len(knots) else d
                m0 = 0 if before * d <= 0 else 2 * before * d / (before + d)
                m1 = 0 if after * d <= 0 else 2 * after * d / (after + d)
                out.append((2 * u ** 3 - 3 * u * u + 1) * a[k] + (u ** 3 - 2 * u * u + u) * h * m0
                           + (3 * u * u - 2 * u ** 3) * b[k] + (u ** 3 - u * u) * h * m1)
            return out
    return list(knots[-1][1:])


def frame_on(surf, u, v, out):
    """Matrix on a surface surf(u, v): Y along +u, Z outward (toward the hint vector out)."""
    e = .02
    p = surf(u, v)
    tu, tv = (surf(u + e, v) - surf(u - e, v)).normalized(), (surf(u, v + e) - surf(u, v - e)).normalized()
    n = tu.cross(tv).normalized()
    if n.dot(Vector(out)) < 0:
        n = -n
    m = Matrix((tu.cross(n), tu, n)).transposed().to_4x4()
    m.translation = p
    return m


def patch(bm, surf, us, v_range, nv, off, thick, mat, out, edge=None):
    """Plate that follows surf over the stations us; v_range(u) gives its two edges. A closed shell."""
    grid = []
    for u in us:
        v0, v1 = v_range(u)
        row = []
        for j in range(nv + 1):
            m = frame_on(surf, u, v0 + (v1 - v0) * j / nv, out)
            row.append((bm.verts.new(m @ Vector((0, 0, off))), bm.verts.new(m @ Vector((0, 0, off - thick)))))
        grid.append(row)
    edge = mat if edge is None else edge
    for i in range(len(us) - 1):
        for j in range(nv):
            for side in (0, 1):
                bm.faces.new([grid[a][b][side] for a, b in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))]).material_index = mat
        for j in (0, nv):
            bm.faces.new((grid[i][j][0], grid[i + 1][j][0], grid[i + 1][j][1], grid[i][j][1])).material_index = edge
    for i in (0, len(us) - 1):
        for j in range(nv):
            bm.faces.new((grid[i][j][0], grid[i][j + 1][0], grid[i][j + 1][1], grid[i][j][1])).material_index = edge


def span(a, b, n):
    return [a + (b - a) * i / n for i in range(n + 1)]


def window(bm, m, w=.5, l=.9):
    """Small armored window: raised frame, glass sunk behind it."""
    for s in (-1, 1):
        box(bm, (s * w / 2, -l / 2 - .13, -.12), (s * (w / 2 + .13), l / 2 + .13, .09), CHAR, m)
        box(bm, (-w / 2, s * l / 2, -.12), (w / 2, s * (l / 2 + .13), .09), CHAR, m)
    box(bm, (-w / 2, -l / 2, -.12), (w / 2, l / 2, .015), CABIN_LIGHT, m)


def rail(bm, m, p, q, posts=None, high=.2):
    p, q = Vector(p), Vector(q)
    up = Vector((0, 0, high))
    n = posts or 2
    beam(bm, p + up, q + up, .06, GOLD, m)
    for i in range(n):
        c = p.lerp(q, (i + .02) / (n - 1 + .04))
        beam(bm, c - Vector((0, 0, .15)), c + up, .06, GOLD, m)


def hatch(bm, m, w=1.1, l=2.0, mat=COMP):
    """Pressure door: frame, leaf, port, grab bars, hinges."""
    box(bm, (-w / 2 - .22, -l / 2 - .22, -.2), (w / 2 + .22, l / 2 + .22, .10), HULL, m)
    box(bm, (-w / 2 - .05, -l / 2 - .05, 0), (w / 2 + .05, l / 2 + .05, .12), CHAR, m)
    box(bm, (-w / 2, -l / 2, 0), (w / 2, l / 2, .17), mat, m)
    box(bm, (-.14, -l / 2 + .3, .1), (.14, -l / 2 + .6, .2), GLASS, m)
    for s in (-1, 1):
        rail(bm, m, (s * (w / 2 + .45), -l / 2, 0), (s * (w / 2 + .45), l / 2, 0), 2)
        box(bm, (w / 2 - .02, s * l * .3 - .12, 0), (w / 2 + .15, s * l * .3 + .12, .23), GOLD, m)


COLLAR = .60                               # height of the mating face above the surface it stands on


def docking_collar(bm, m, skirt=1.75):
    """The shared docking standard: 2.4 m across, 1.6 m clear opening, 12 bolts, round inner door."""
    lathe(bm, (0, 0, -.6), (0, 0, 1), [(0, skirt, HULL), (.66, skirt - .08, HULL), (.82, 1.2, COMP), (1.2, 1.2, GOLD), (1.2, 1.02, HULL),
                                       (1.2, .80, CHAR), (.72, .80, CHAR), (.72, .74, HULL), (.80, .66, HULL)], m, 32)
    box(bm, (-.2, -.2, .1), (.2, .2, .23), GLASS, m)
    for k in range(12):
        a = math.tau * (k + .5) / 12
        c = Vector((math.cos(a) * 1.11, math.sin(a) * 1.11, .56))
        tube(bm, c, c + Vector((0, 0, .07)), .05, .05, GOLD, m, 6)


class Thrusters:
    """Edge pods whose nozzles only point away from the vehicle; each nozzle gets an RCS_nn marker."""

    def __init__(self, bm, parent):
        self.bm, self.parent, self.n = bm, parent, 0

    def pod(self, p, dirs, s):
        p = Vector(p)
        lathe(self.bm, p - Vector((0, .75 * s, 0)), p + Vector((0, .75 * s, 0)),
              [(0, .3 * s, COMP), (.25 * s, .55 * s, COMP), (1.25 * s, .55 * s, COMP), (1.5 * s, .3 * s, COMP)], None, 12)
        for d in dirs:
            d = Vector(d).normalized()
            tube(self.bm, p + d * .4 * s, p + d * 1.05 * s, .16 * s, .36 * s, HULL, None, 12, CHAR)
            self.n += 1
            empty(f"RCS_{self.n:02d}", self.parent, s, p + d * 1.05 * s, exhaust=d)


UNWRAPPED = set()


def unwrap(ob):
    if ob.data.name in UNWRAPPED:
        return
    UNWRAPPED.add(ob.data.name)
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=.002)
    bpy.ops.object.mode_set(mode="OBJECT")


def cut(ob, lo, hi):
    """Real opening: subtracts a box from the mesh."""
    bm = bmesh.new()
    box(bm, lo, hi, 0)
    tool = finish(bm, "cutter", None)
    mod = ob.modifiers.new("Cut", "BOOLEAN")
    mod.object, mod.operation, mod.solver = tool, "DIFFERENCE", "EXACT"
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.modifier_apply(modifier="Cut")
    bpy.data.objects.remove(tool)
    ob.data.set_sharp_from_angle(angle=math.radians(30))


def energy_material(name, image, glow):
    """Transparent light driven by an RGBA image: plain alpha, so glTF carries it."""
    m = material(name, IVORY_LIGHT, 0, .5, glow)
    nt, b = m.node_tree, m.node_tree.nodes["Principled BSDF"]
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = image
    nt.links.new(tex.outputs["Color"], b.inputs["Base Color"])
    nt.links.new(tex.outputs["Color"], b.inputs["Emission Color"])
    nt.links.new(tex.outputs["Alpha"], b.inputs["Alpha"])
    m.surface_render_method = "BLENDED"
    m.use_backface_culling = False
    return m


def make_image(name, alpha):
    """Embedded RGBA picture in the signature color from a 2D numpy array of alpha values."""
    import numpy as np
    h, w = alpha.shape
    img = bpy.data.images.new(name, w, h, alpha=True)
    img.alpha_mode = "STRAIGHT"
    px = np.empty((h, w, 4), dtype=np.float32)
    px[..., 0], px[..., 1], px[..., 2] = 1.0, .90, .73
    px[..., 3] = np.clip(alpha, 0, 1)
    img.pixels.foreach_set(px.ravel())
    img.pack()
    return img


def sheet(name, parent, grid, mat, closed=False):
    """Single-sided skin over a grid of points with a 0 to 1 UV map (u along rows, v across)."""
    rows, cols = len(grid), len(grid[0])
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    vs = [[bm.verts.new(p) for p in row] for row in grid]
    for i in range(rows - 1):
        for j in range(cols if closed else cols - 1):
            f = bm.faces.new((vs[i][j], vs[i + 1][j], vs[i + 1][(j + 1) % cols], vs[i][(j + 1) % cols]))
            f.smooth = True
            n = cols if closed else cols - 1
            for l, (a, b) in zip(f.loops, ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))):
                l[uv].uv = (a / (rows - 1), b / n)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(mat)
    UNWRAPPED.add(mesh.name)
    ob = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(ob)
    ob.parent = parent
    return ob


def smooth(a, b, x):
    t = min(1, max(0, (x - a) / (b - a)))
    return t * t * t * (t * (6 * t - 15) + 10)


ANIMATED, REST = [], {}


def clip(ob, name, end, pose, step=4):
    """Samples pose(frame) -> {channel: value} into a clip of plain linear keys, then restores the rest pose."""
    rest = ob.location.copy(), ob.rotation_euler.copy(), ob.scale.copy()
    for f in sorted({*range(1, end + 1, step), end}):
        for ch, v in pose(f).items():
            setattr(ob, ch, v)
            ob.keyframe_insert(ch, frame=f)
    ad = ob.animation_data
    act = ad.action
    act.name = f"{name}_{ob.name}"
    for fc in act.fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR"
    slot = ad.action_slot
    track = ad.nla_tracks.new()
    track.name = name                      # same-named tracks export as one clip
    st = track.strips.new(name, 1, act)
    if st.action_slot is None:
        st.action_slot = slot
    ad.action = None
    ob.location, ob.rotation_euler, ob.scale = rest
    REST[ob] = rest
    if ob not in ANIMATED:
        ANIMATED.append(ob)


def show(*names):
    """Leaves only these clips active; past its last frame a clip holds its end pose."""
    for ob in ANIMATED:
        for t in ob.animation_data.nla_tracks:
            t.mute = t.name not in names
        ob.location, ob.rotation_euler, ob.scale = REST[ob]
        ob.update_tag()


def export(top, filename, end):
    for ob in ANIMATED:
        for t in ob.animation_data.nla_tracks:
            t.mute = False
    scene.frame_start, scene.frame_end = 1, end
    scene.frame_set(1)
    bpy.ops.object.select_all(action="DESELECT")
    for ob in [top, *top.children_recursive]:
        ob.select_set(True)
    bpy.ops.export_scene.gltf(filepath=os.path.join(HERE, filename), export_format="GLB", use_selection=True,
                              export_apply=True, export_animations=True, export_animation_mode="NLA_TRACKS")


def triangles(obs):
    deps = bpy.context.evaluated_depsgraph_get()
    n = 0
    for ob in obs:
        if ob.type == "MESH" and not is_solid(ob):
            me = ob.evaluated_get(deps).to_mesh()
            me.calc_loop_triangles()
            n += len(me.loop_triangles)
    return n


# ---------------------------------------------------------------- presentation, never exported
def sun(name, toward, energy, color, angle=2):
    d = bpy.data.lights.new(name, "SUN")
    d.energy, d.color, d.angle = energy, color, math.radians(angle)
    o = bpy.data.objects.new(name, d)
    o.rotation_euler = Vector(toward).to_track_quat("-Z", "Y").to_euler()
    bpy.context.collection.objects.link(o)
    return o


def space_scene(suns=True):
    world = bpy.data.worlds.new("Space")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    coord = nt.nodes.new("ShaderNodeTexCoord")
    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.inputs["Scale"].default_value = 170
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[0].color = .02, (.75, .8, .9, 1)
    ramp.color_ramp.elements[1].position, ramp.color_ramp.elements[1].color = .06, (.0035, .005, .010, 1)
    path = nt.nodes.new("ShaderNodeLightPath")
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    sock = [i for i in mix.inputs if i.type == "RGBA"]
    sock[0].default_value = (.022, .026, .036, 1)          # what the hull sees: an even, dim sky
    nt.links.new(coord.outputs["Generated"], vor.inputs["Vector"])
    nt.links.new(vor.outputs["Distance"], ramp.inputs["Fac"])
    nt.links.new(path.outputs["Is Camera Ray"], mix.inputs[0])
    nt.links.new(ramp.outputs["Color"], sock[1])
    nt.links.new([o for o in mix.outputs if o.type == "RGBA"][0], nt.nodes["Background"].inputs["Color"])
    if suns:
        sun("Key", (-.62, .55, -.62), 5.0, (1, .91, .78))
        sun("Rim", (.8, -.55, -.10), 2.8, (.50, .68, 1))
        sun("Fill", (-.6, .3, .35), .7, (.75, .82, 1), 40)
        sun("Under", (.1, .3, 1), .9, (.60, .70, .95), 40)
    scene.use_nodes = True
    ct = scene.node_tree
    layers = next((n for n in ct.nodes if n.type == "R_LAYERS"), None) or ct.nodes.new("CompositorNodeRLayers")
    comp = next((n for n in ct.nodes if n.type == "COMPOSITE"), None) or ct.nodes.new("CompositorNodeComposite")
    glare = ct.nodes.new("CompositorNodeGlare")
    glare.glare_type = "BLOOM"
    for key, val in (("Threshold", 1.3), ("Strength", .3), ("Size", .4)):
        if key in glare.inputs:
            glare.inputs[key].default_value = val
    ct.links.new(layers.outputs["Image"], glare.inputs["Image"])
    ct.links.new(glare.outputs["Image"], comp.inputs["Image"])
    cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
    cam.data.lens, cam.data.clip_start, cam.data.clip_end = 60, .05, 6000
    bpy.context.collection.objects.link(cam)
    scene.camera = cam
    scene.render.engine = "BLENDER_EEVEE_NEXT"
    scene.eevee.taa_render_samples = 16 if DRAFT else 48
    scene.eevee.shadow_pool_size = "1024"  # rooms with many lamps need it, or shadows go missing in squares
    scene.eevee.use_raytracing = True      # lets the line of light fall on the hulls beside it
    scene.eevee.ray_tracing_method = "SCREEN"
    scene.render.resolution_percentage = 50 if DRAFT else 100
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.render.resolution_x, scene.render.resolution_y = 1600, 900
    return cam


def aim(cam, azimuth, elevation, dist, target=(0, 0, 0)):
    """Azimuth 0 looks at the bow; positive swings to port."""
    a, e = math.radians(azimuth), math.radians(elevation)
    t = Vector(target)
    cam.location = t + dist * Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))
    cam.rotation_euler = (t - cam.location).to_track_quat("-Z", "Y").to_euler()


def save_blend(filename):
    path = os.path.join(HERE, filename)
    bpy.ops.wm.save_as_mainfile(filepath=path)
    if os.path.exists(path + "1"):
        os.remove(path + "1")


def shoot(name):
    scene.render.filepath = os.path.join(HERE, "renders", name + ".png")
    bpy.ops.render.render(write_still=True)


# ---------------------------------------------------------------- the ship's two hull curves, shared with the damage states
GAP, POWER, RAKE = 2.2, 2.5, 5.0           # half width of the drive channel; fullness of the hull curve; bow cut


class Hull:
    """One blade: flat wall toward the channel, one convex curve outside. Knots: y, keel z, crown z, thickness."""

    def __init__(self, side, knots):
        self.side, self.knots, self.out = side, knots, Vector((side, 0, 0))

    def at(self, y):
        return curve(self.knots, y)

    def lean(self, y):
        """How far the crown leads the center line at station y: the rake of the bow, fading out amidships."""
        return RAKE * (1 - smooth(self.knots[0][0], self.knots[0][0] + 45, y))

    def edge(self, q, s):
        """Height of the crown (s=1) or keel (s=-1) line at true position q."""
        y = q
        for _ in range(12):
            y = q + s * self.lean(y)
        return self.at(y)[1 if s > 0 else 0]

    def skin(self, y, v, inset=0.0):
        """Outer skin at station y; v runs from -1 at the keel to 1 at the crown."""
        lo, hi, th = self.at(y)
        w = min(1, max(-1, v))
        x = GAP + inset + max(.02, th - 2 * inset) * max(0, 1 - abs(w) ** POWER) ** (1 / POWER)
        return Vector((self.side * x, y - v * self.lean(y), (lo + hi) / 2 + v * ((hi - lo) / 2 - inset)))

    def v(self, y, z):
        lo, hi, _ = self.at(y)
        return (z - (lo + hi) / 2) / ((hi - lo) / 2)

    def ring(self, y, inset=0.0, n=30):
        pts = [self.skin(y, math.sin(math.pi / 2 * (2 * i / n - 1)), inset) for i in range(n + 1)]
        a, b = pts[-1], pts[0]             # back down the flat channel wall
        return pts + [a.lerp(b, k / 6) for k in range(1, 6)]

    def body(self, bm, ys, seams, mat, tip):
        st = [(y, 0, tip if y < seams[0] - .01 else mat) for y in ys if all(abs(y - s) > .4 for s in seams)]
        for s in seams:
            st += [(s - .08, 0, CHAR), (s - .05, .1, CHAR), (s + .05, .1, CHAR), (s + .08, 0, mat)]
        st.sort(key=lambda i: i[0])
        ring_loft(bm, [self.ring(y, i) for y, i, _ in st], [m for *_, m in st])

    def on(self, y, v):
        """Frame on the skin: Y toward the stern, Z outward."""
        return frame_on(self.skin, y, v, (self.side, 0, v * .8))


CREW = Hull(-1, [(-65, -4.4, 7.6, 2.2), (-42, -8.0, 10.6, 4.6), (-18, -10.2, 12.1, 6.0), (10, -11.0, 12.6, 6.3), (57, -11.0, 12.6, 5.8)])
WORKS = Hull(1, [(-56.5, -5.6, 3.0, 2.8), (-38, -9.4, 6.4, 6.4), (-14, -12.0, 8.4, 8.6), (12, -12.5, 8.8, 8.6), (57, -12.5, 8.8, 7.2)])


def main():
    # ================================================================ SMALL PROOF, the launch
    craft = empty("SmallProof", None, 2)
    CABIN = [(-4.9, .10, 1.02, -.04), (-4.45, .52, 1.14, -.02), (-3.5, 1.02, 1.32, 0), (-1.8, 1.25, 1.42, 0), (.9, 1.25, 1.42, 0),
             (2.4, 1.05, 1.22, 0), (3.9, .84, 1.0, 0)]     # y, half width, half height, center z


    def cabin(y, a, k=2 / 3.0):
        """Cabin skin at station y and angle a in degrees: 0 port, 90 crown."""
        w, h, c = curve(CABIN, y)
        co, si = math.cos(math.radians(a)), math.sin(math.radians(a))
        return Vector((math.copysign(abs(co) ** k, co) * w, y, c + math.copysign(abs(si) ** k, si) * h))


    def around(a):
        return Vector((math.cos(math.radians(a)), 0, math.sin(math.radians(a))))


    bm = bmesh.new()
    ys = span(-4.9, 3.9, 36)
    ring_loft(bm, [[cabin(y, 360 * k / 40) for k in range(40)] for y in ys], [HULL if y < 1.4 else COMP for y in ys[:-1]])
    finish(bm, "SmallProof_Cabin", craft, smooth_shade=True)

    bm = bmesh.new()                           # armored glazing: raked panes either side of the upright stem
    for a0, a1 in ((13, 42), (47, 78), (102, 133), (138, 167)):
        patch(bm, cabin, span(-4.62, -3.05, 7), lambda y: (a0, a1), 5, .03, .1, GLASS, around((a0 + a1) / 2), COMP)
    for a0, a1 in ((-14, 9), (171, 194)):
        patch(bm, cabin, span(-4.55, -3.35, 6), lambda y: (a0, a1), 4, .03, .1, GLASS, around((a0 + a1) / 2), COMP)
    finish(bm, "SmallProof_Glazing", craft, smooth_shade=True)

    bm = bmesh.new()                           # skids, propellant bottles, drive housing, fittings
    for s in (-1, 1):
        box(bm, (s * .62 - .11, -2.6, -1.62), (s * .62 + .11, 2.6, -1.2), COMP)
    for y in (-2.75, 1.42):                    # frame seams
        ring_loft(bm, [[cabin(q, 9 * k) + around(9 * k) * .012 for k in range(40)] for q in (y - .03, y + .03)], [CHAR, CHAR])
    for x in (-1, 1):
        for z in (-1, 1):
            lathe(bm, (x * .74, 1.6, z * 1.12), (x * .74, 3.7, z * 1.12), [(0, .12, HULL), (.12, .28, HULL), (1.9, .28, HULL), (2.05, .12, HULL)], None, 12)
            for y in (2.0, 3.1):
                tube(bm, (x * .74, y, z * 1.12), (x * .74, y + .09, z * 1.12), .31, .31, GOLD)


    def nozzle(y, a, inset=0.0):
        w, h = curve([(3.7, .62, .8), (4.2, .74, .92), (5.0, .98, 1.16)], y)
        co, si = math.cos(math.radians(a)), math.sin(math.radians(a))
        return Vector((math.copysign(abs(co) ** .6, co) * (w - inset), y, math.copysign(abs(si) ** .6, si) * (h - inset)))


    ring_loft(bm, [[nozzle(y, 9 * k, i) for k in range(40)] for y, i in ((3.7, 0), (4.2, 0), (4.6, 0), (5.0, 0), (5.0, .09), (4.5, .1), (4.12, .12))],
              [COMP, COMP, COMP, GOLD, CHAR, CHAR, CHAR])
    for z in (-.3, .3):
        box(bm, (-.62, 4.1, z - .04), (.62, 4.6, z + .04), HULL)
    box(bm, (-.04, 4.1, -.78), (.04, 4.62, .78), HULL)
    docking_collar(bm, Matrix.Translation((0, -.6, 1.40)), 1.22)
    beam(bm, (.5, 1.2, 1.35), (.5, 1.2, 2.2), .05, HULL)
    beam(bm, (.5, 1.2, 1.35), (.5, 1.6, 1.9), .04, HULL)
    for z in (-1.0, .98):                      # hatch track
        box(bm, (1.18, -2.3, z - .04), (1.31, .98, z + .04), GOLD)
    box(bm, (-.055, -4.96, -.86), (.055, -4.88, .78), DRIVE)      # one line of light down the stem
    for y in (-2.1, -1.0):
        window(bm, frame_on(cabin, y, 171, (-1, 0, 0)), .42, .5)

    # two unequal curved leaves: armored radiator outside, debris shield for the cabin inside
    rcs = Thrusters(bm, craft)
    for s, label, y0, y1, zl, zh in ((-1, "Starboard", -2.9, 4.4, -1.15, 1.95), (1, "Port", -.1, 4.4, -1.15, 1.65)):
        yc, half, zc, hz = (y0 + y1) / 2, (y1 - y0) / 2, (zl + zh) / 2, (zh - zl) / 2

        def leaf(y, v):
            u = (y - yc) / half
            return Vector((s * (1.60 + .30 * (1 - v * v) * (1 - .25 * u * u)), y, zc + v * hz))

        def reach(y):
            e = .55 + .45 * max(0, 1 - abs((y - yc) / half) ** 5) ** .2
            return -e, e

        sb = bmesh.new()
        us = [yc - half * math.cos(math.pi * i / 22) for i in range(23)]
        patch(sb, leaf, us, reach, 12, .12, .24, COMP, (s, 0, 0), GOLD)
        inner = [yc + (y - yc) * .95 for y in us]
        patch(sb, leaf, inner, lambda y: (reach(y)[0] * .93, reach(y)[1] * .93), 12, .15, .1, CHAR, (s, 0, 0))
        for y in (y0 + 1.75, y1 - .9) if s > 0 else (y0 + .7, yc + .2, y1 - .9):          # stand-off arms and coolant lines
            for z in (-.6, .6):
                beam(sb, (s * .8, y, z), (s * 1.76, y, z), .17, HULL)
                tube(sb, (s * .8, y + .22, z), (s * 1.76, y + .22, z), .05, .05, GOLD)
        finish(sb, f"SmallProof_Leaf_{label}", craft, smooth_shade=True)
        solid(f"Collision_SmallProof_Leaf_{label}", craft, (s * 1.55, y0, zl), (s * 2.06, y1, zh + .05))
        for y, fy in ((y0 + .45, -1), (y1 - .4, 1)):
            for k, fz in ((0, -1), (1, 1)):    # the short leaf sits behind the hatch, so its front pods do not fire forward
                rcs.pod(leaf(y, reach(y)[k]), [(s, 0, 0), (0, 0, fz)] + ([(0, fy, 0)] if fy > 0 or s < 0 else []), .24)
    rcs.pod((.86, -2.72, -1.42), [(.2, -.95, -.2)], .2)       # port braking jet, low and clear of hatch and glass
    box(bm, (-1.80, -2.3, 1.78), (-1.6, -2.05, 1.9), GREEN)
    box(bm, (1.6, .6, 1.52), (1.80, .85, 1.64), RED)
    box(bm, (-.1, 4.86, 1.14), (.1, 4.98, 1.26), WHITE)
    finish(bm, "SmallProof_Systems", craft, smooth_shade=True)
    bm = bmesh.new()
    for x in (-.32, .32):
        for z in (-.55, 0, .55):
            box(bm, (x - .24, -.1, z - .2), (x + .24, .1, z + .2), DRIVE)
    glow = finish(bm, "SmallProof_DriveGlow", craft)
    glow.location = (0, 4.10, 0)
    empty("Main_01", craft, 1, (0, 5.0, 0), exhaust=(0, 1, 0))

    bm = bmesh.new()                           # the crew hatch, 2 m tall, slides aft behind the short leaf
    patch(bm, cabin, span(-2.2, -1.18, 4), lambda y: (-38, 38), 10, .10, .11, COMP, (1, 0, 0), GOLD)
    box(bm, (1.3, -1.95, .3), (1.375, -1.43, .72), GLASS)
    beam(bm, (1.43, -2.06, -.35), (1.43, -2.06, .15), .05, GOLD)
    for z in (-.33, .13):
        beam(bm, (1.3, -2.06, z), (1.43, -2.06, z), .05, GOLD)
    hatch_ob = finish(bm, "SmallProof_Hatch", craft, (1.25, -1.69, 0), smooth_shade=True)
    bm = bmesh.new()                           # lit lock behind it
    patch(bm, cabin, [-2.1, -1.28], lambda y: (-32, 32), 8, .006, .05, CHAR, (1, 0, 0))
    box(bm, (1.15, -2.0, .74), (1.266, -1.38, .84), CABIN_LIGHT)
    finish(bm, "SmallProof_Lock", craft)

    # boarding ladder: four nested sections on the sill below the hatch, sliding down and slightly outward to the landing plane
    LEAN, SECTION = math.radians(12), .66
    SLOPE = Vector((math.sin(LEAN), 0, -math.cos(LEAN)))
    STEP_TOP = Vector((1.33, -1.69, -1.07))
    STEP_OUT = ((3.22 + STEP_TOP.z) / math.cos(LEAN) - SECTION) / 3
    tilt = Matrix.Translation(STEP_TOP) @ Matrix(((math.cos(LEAN), 0, -math.sin(LEAN)), (0, 1, 0), (math.sin(LEAN), 0, math.cos(LEAN)))).to_4x4()
    steps = []
    for i in range(4):
        bm = bmesh.new()
        w, d = .285, -.060 + i * .040          # half width; the sections stack one in front of the next
        for s in (-1, 1):
            box(bm, (d - .019, s * w - .016, -SECTION), (d + .019, s * w + .016, 0), COMP if i % 2 else HULL, tilt)
            if i == 3:
                box(bm, (d - .040, s * w - .034, -SECTION), (d + .040, s * w + .034, -SECTION + .035), CHAR, tilt)
        for j in range(2):                     # flat treads, evenly spaced once the ladder is out
            z = -.075 - i * .058 - j * .288
            box(bm, (d - .019, -w, z - .014), (d + .019, w, z + .014), GOLD if j == 0 and i == 0 else HULL, tilt)
            box(bm, (d - .017, -w + .03, z + .012), (d + .017, w - .03, z + .018), CHAR, tilt)
        if i == 0:                             # it hangs on two brackets and a threshold plate
            for s in (-1, 1):
                box(bm, (1.00, -1.69 + s * .24 - .03, -1.20), (1.32, -1.69 + s * .24 + .03, -1.10), COMP)
            box(bm, (1.02, -2.02, -1.085), (1.44, -1.36, -1.045), CHAR)
            box(bm, (1.42, -2.02, -1.090), (1.45, -1.36, -1.040), GOLD)
        steps.append(finish(bm, f"SmallProof_Steps_{i + 1}", craft, STEP_TOP, bevel=.004))
    bm = bmesh.new()                           # handrail on the side the hatch slides away from
    beam(bm, (1.40, -2.38, -.72), (1.42, -2.38, .55), .035, GOLD)
    for z in (-.66, .49):
        beam(bm, (1.15, -2.38, z), (1.41, -2.38, z), .035, GOLD)
    finish(bm, "SmallProof_Handrail", craft)

    feet = []
    for sx, sy, label in ((1, -1, "PortFwd"), (-1, -1, "StbdFwd"), (1, 1, "PortAft"), (-1, 1, "StbdAft")):
        px, py, pz = sx * 1.10, (-2.55 if sy < 0 else 1.15), -1.54
        bm = bmesh.new()                       # stowed: lies along the keel edge, pointing at midships
        d = -sy
        tube(bm, (px, py, pz), (px, py + d * 1.35, pz), .085, .07, HULL)
        tube(bm, (px, py + d * 1.15, pz), (px, py + d * 1.62, pz), .045, .045, GOLD)
        tube(bm, (px, py + d * 1.58, pz), (px, py + d * 1.68, pz), .12, .21, COMP, None, 16)
        tube(bm, (px - .13, py, pz), (px + .13, py, pz), .13, .13, COMP)
        feet.append((finish(bm, f"SmallProof_Foot_{label}", craft, (px, py, pz), smooth_shade=True), sy))
    bm = bmesh.new()
    for leg, sy in feet:
        p = leg.location
        for t in (-.2, .2):
            box(bm, (p.x + t - .04, p.y - .16, p.z - .12), (p.x + t + .04, p.y + .16, p.z + .55), COMP)
    finish(bm, "SmallProof_FootMounts", craft, bevel=.01)

    solid("Collision_SmallProof_Cabin", craft, (-1.25, -4.9, -1.62), (1.25, 1.6, 1.45))
    solid("Collision_SmallProof_Drive", craft, (-1.0, 1.6, -1.4), (1.0, 5.0, 1.4))
    empty("Port_01", craft, 1, (0, -.6, 1.40 + COLLAR), (0, 0, 1))        # dorsal docking collar
    empty("Clamp_Point_01", craft, 1, (0, 0, -1.62))                  # keel skids, held by clamps
    empty("Gear_Contact", craft, 1, (0, -.7, -3.22))                # ground plane when the feet are down

    for ob in [o for o in craft.children_recursive if o.type == "MESH"]:
        unwrap(ob)
    h0 = hatch_ob.location.copy()
    clip(hatch_ob, "Hatch_Open", 46, lambda f: {"location": h0 + Vector((.05 * smooth(1, 12, f), 1.25 * smooth(10, 46, f), 0))}, 2)
    for leg, sy in feet:
        turn, late = math.radians(90) * sy, (8 if sy > 0 else 0)
        clip(leg, "Gear_Deploy", 76, lambda f: {"rotation_euler": (turn * smooth(1 + late, 68 + late, f), 0, 0)}, 2)
    for i, ob in enumerate(steps[1:]):         # all three slide together, evenly spread
        p = ob.location.copy()
        clip(ob, "Steps_Deploy", 61, lambda f: {"location": p + SLOPE * STEP_OUT * (i + 1) * smooth(1, 61, f)}, 3)
    foot_at = STEP_TOP + SLOPE * (SECTION + 3 * STEP_OUT)
    solid("Trigger_Steps", craft, (1.2, -2.0, -3.22), (2.6, -1.38, 1.0))
    empty("Steps_Foot", craft, .3, foot_at)
    print("BUILD ladder foot", [round(c, 3) for c in foot_at], "travel per section", round(STEP_OUT, 3))
    clip(glow, "Drive_Ignite", 46, lambda f: {"location": (0, 4.10 + .40 * smooth(1, 46, f), 0)}, 3)
    export(craft, "small_proof.glb", 76)
    craft_tris = triangles(craft.children_recursive)
    for ob in craft.children_recursive:        # frees the shared marker names for the ship
        if ob.type == "EMPTY":
            ob.name = "SmallProof_" + ob.name

    # ================================================================ STILL RECKONING
    root = empty("StillReckoning", None, 10)
    BY0, BY1, BC, BH = -18.2, -3.8, -1.8, 3.95         # bay: ends, center height, half height
    XI = 2.7                                           # bay back wall

    bm = bmesh.new()
    CREW.body(bm, span(-65, 57, 62), [-59, -42, -27, 6, 30, 53], HULL, CHAR)
    print("BUILD volume: crew hull", round(abs(bm.calc_volume())))
    crew_ob = finish(bm, "CrewHull", root, smooth_shade=True)
    bm = bmesh.new()
    WORKS.body(bm, span(-56.5, 57, 58), [-51.6, -22.6, 6, 30, 53], COMP, CHAR)
    print("BUILD volume: works hull", round(abs(bm.calc_volume())))
    works_ob = finish(bm, "WorksHull", root, smooth_shade=True)
    cut(works_ob, (XI, BY0, BC - BH), (14, BY1, BC + BH))
    cut(works_ob, (3.3, BY0 - 2.6, BC + .1), (8.0, BY0 + .1, BC + 3.0))        # control room behind the forward bay wall
    LOCKS = []
    for ob, hull, y, v in ((crew_ob, CREW, -10.5, -.42), (works_ob, WORKS, 3.3, .30)):     # crew airlock chambers
        p = hull.skin(y, v)
        # room frame: X across, Y toward the bow (up, for people inside), Z outward; origin on the floor at the outer wall
        x0 = min(abs(hull.skin(y, hull.v(y, p.z + e)).x) for e in (-1.35, 1.35)) - .30
        up, out = Vector((0, -1, 0)), hull.out
        room = Matrix((up.cross(out), up, out)).transposed().to_4x4()
        room.translation = Vector((hull.side * x0, y + 1.15, p.z))
        cut(ob, (hull.side * (x0 - .1), y - 1.1, p.z - .65), (p.x + hull.side * 1.5, y + 1.1, p.z + .65))
        cut(ob, (hull.side * (x0 - 3.0), y - 1.45, p.z - 1.35), (hull.side * x0, y + 1.15, p.z + 1.35))
        cut(ob, (hull.side * (x0 - 5.7), y - 1.35, p.z - 1.0), (hull.side * (x0 - 2.9), y + 1.15, p.z + 1.0))
        LOCKS.append((hull, y, v, p, room))

    # ---- ruled lines of windows that follow the hull curve, one window per deck
    wins, det = bmesh.new(), bmesh.new()
    y = -57
    while y < 50:
        if y < -26:                            # crew decks, forward of the bridge
            for v in (.40, .28, -.28, -.40) if y > -50 else (.32, -.32):
                window(wins, CREW.on(y, v))
        if y > -50 and not -26 < y < -14:
            window(wins, CREW.on(y, .78))
        if y > -46 and not -21 < y < -1:      # none where the open bay door parks
            window(wins, WORKS.on(y, .76))
        y += 3

    window(wins, CREW.on(-7.35, CREW.v(-7.35, -1.75)))          # the medical bay, between the beds, clear of the airlock door

    # ---- one thin gold line drawn the length of each hull
    for hull, v, a, b in ((CREW, 0, -58.6, -46.5), (CREW, .66, -58.6, 56.5), (WORKS, .64, -51.2, 56.5), (WORKS, -.80, -51.2, 56.5)):
        patch(det, hull.skin, span(a, b, 36), lambda y: (v - .0045, v + .0045), 1, .05, .15, GOLD, hull.on(0, v).col[2].xyz)

    # ---- the long-baseline array: seven armored apertures along the clear port bow, on one straight datum
    arr = bmesh.new()
    for i in range(7):
        y = -48.2 + i * 3.95
        r = 1.0 + .11 * min(i, 4)
        m = WORKS.on(y, 0)
        lathe(arr, (0, 0, -.5), (0, 0, 1), [(0, r * 1.28, HULL), (.62, r * 1.24, HULL), (.80, r * 1.06, GOLD), (.80, r, CHAR), (.30, r * .92, CHAR),
                                            (.30, r * .9, GLASS), (.42, r * .55, GLASS), (.46, r * .12, GLASS)], m, 32)
        for k in range(6):                     # armored iris leaves, parked round the rim
            a = math.tau * k / 6 + .2
            d = Vector((math.cos(a), math.sin(a), 0))
            beam(arr, d * r * .99 + Vector((0, 0, .1)), d * r * .80 + Vector((0, 0, .1)), r * .5, COMP, m, .06)
    patch(arr, WORKS.skin, span(-50.6, -22.9, 14), lambda y: (-.012, .012), 1, .09, .2, HULL, (1, 0, 0))
    finish(arr, "LongBaselineArray", root, smooth_shade=True)

    # ---- bridge, on the starboard side of the crew hull. Its floor is at y = -17.4 and its ceiling at -22.8 (thrust
    # pushes toward +Y). A tall framed window for the two lecterns, a wide one for the helm and one slit for each other alcove.
    g = bmesh.new()
    BZ = 2.0
    patch(det, CREW.skin, span(-23.1, -17.1, 4), lambda y: (CREW.v(y, BZ - 5.9), CREW.v(y, BZ + 5.9)), 14, .10, .25, COMP, (-1, 0, 0), GOLD)
    for dz, half, y0, y1 in ((0, 1.2, -22.3, -17.8), (-2.6, .72, -20.46, -18.26), (2.6, .24, -20.6, -18.5), (-4.4, .24, -20.6, -18.5), (4.4, .24, -20.6, -18.5)):
        m = CREW.on((y0 + y1) / 2, CREW.v(-20, BZ + dz))
        l = (y1 - y0) / 2
        for s in (-1, 1):                      # deep armored frame; shutter leaves are stowed inside it
            box(det, (s * half, -l - .28, 0), (s * (half + .28), l + .28, .34), HULL, m)
            box(det, (-half, s * l, 0), (half, s * (l + .28), .34), HULL, m)
        if half > 1:
            for yy in (-.45, 1.35):            # clear of the crew's eye line inside
                box(det, (-half, yy - .06, 0), (half, yy + .06, .28), HULL, m)
            box(det, (-.05, -l, 0), (.05, l, .28), HULL, m)
        box(g, (-half, -l, 0), (half, l, .14), GLASS, m)
        box(g, (-half * .9, l - .1, .1), (half * .9, l - .02, .2), CABIN_LIGHT, m)
    finish(g, "BridgeGlazing", root)
    BOW_EYE = Vector((-2.9, -69.9, 6.7))      # the lens behind the helm's live view over the bow
    lathe(det, (BOW_EYE.x, -68.9, BOW_EYE.z), (BOW_EYE.x, -69.9, BOW_EYE.z), [(0, .34, HULL), (.62, .34, HULL), (.72, .30, GOLD), (.72, .24, CHAR), (.66, .22, GLASS), (.74, .01, GLASS)], None, 24)
    empty("Camera_Bow", root, 1.5, BOW_EYE)

    # ---- hull fittings, kept few and in line
    P1 = CREW.on(-10.5, 0)
    docking_collar(det, P1)
    hatch(det, CREW.on(-33, 0))
    hatch(det, WORKS.on(-33, -.55))

    # crew airlocks: a room 2.7 m wide, 3.0 m deep and 2.6 m high behind an outer door that slides toward the stern,
    # then an inner door in two leaves and a short corridor. Everything is modelled in the room's own frame.
    airlocks, inner, grabs = [], [], []


    def hanging_suit():
        """The crew's own suit, empty and simplified, for the racks."""
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=os.path.join(HERE, "oshene_eva.glb"))
        new = [o for o in bpy.data.objects if o not in before]
        for arm in (o for o in new if o.type == "ARMATURE"):       # arms hang at the sides
            for tag, s in (("L", 1), ("R", -1)):
                pb = arm.pose.bones[f"upper_arm_{tag}"]
                p = Matrix.Translation(pb.head)
                pb.matrix = p @ Matrix.Rotation(math.radians(s * 31), 4, "Y") @ p.inverted() @ pb.matrix
        bpy.context.view_layer.update()
        deps = bpy.context.evaluated_depsgraph_get()
        bm = bmesh.new()
        where = {"Suit fabric": HULL, "Suit shell": COMP, "Pale gold": GOLD, "Seals": CHAR, "Clear visor": GLASS, "Ivory light": DRIVE}
        for o in new:
            if o.type != "MESH" or not o.data.materials or o.name.startswith(("Collision_", "SunShield")):
                continue
            me = bpy.data.meshes.new_from_object(o.evaluated_get(deps))
            me.transform(o.matrix_world)
            slots = [where.get((m.name if m else "").split(".")[0]) for m in me.materials]
            part = bmesh.new()
            part.from_mesh(me)
            bmesh.ops.delete(part, geom=[f for f in part.faces if slots[f.material_index] is None], context="FACES")     # nobody inside
            for f in part.faces:
                f.material_index = slots[f.material_index]
            tmp = bpy.data.meshes.new("tmp")
            part.to_mesh(tmp)
            part.free()
            bm.from_mesh(tmp)
        for o in new:
            bpy.data.objects.remove(o)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=.0004)
        ob = finish(bm, "SuitOnRack", None, smooth_shade=True)
        mod = ob.modifiers.new("Less", "DECIMATE")
        glass = {i for p in ob.data.polygons if ob.data.materials[p.material_index] == MATS[GLASS] for i in p.vertices}
        keep = ob.vertex_groups.new(name="NotGlass")               # the visor keeps its curve; everything else may lose detail
        keep.add([v.index for v in ob.data.vertices if v.index not in glass], 1, "REPLACE")
        mod.vertex_group = keep.name
        mod.ratio = min(1, 5600 / triangles([ob]))
        me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        me.name = "SuitOnRack"
        bpy.data.objects.remove(ob)
        return me


    def airlock_room(n, m, suit):
        W, H, L = 1.35, 2.6, 3.0
        bm = bmesh.new()
        for s in (-1, 1):                      # lining: pale panels with dark joints, a gold line at hand height
            for a, b in ((-.02, -1.0), (-1.04, -2.0), (-2.04, -L)):
                box(bm, (s * (W - .07), .06, b), (s * W, 1.18, a), COMP, m)
                box(bm, (s * (W - .06), 1.23, b), (s * W, H - .02, a), HULL, m)
            box(bm, (s * (W - .10), 1.18, -L), (s * W, 1.23, 0), GOLD, m)
            box(bm, (s * .65, 0, -.10), (s * W, H, 0), COMP, m)                                  # inside of the outer wall
            box(bm, (s * .62, 0, -L - .22), (s * W, H, -L - .16), COMP, m)                       # the two skins the door leaves run between
            box(bm, (s * .62, 0, -L), (s * W, H, -L + .06), HULL, m)
            box(bm, (s * .60, 0, -L + .04), (s * .68, 2.28, -L + .12), GOLD, m)
        box(bm, (-.65, 2.25, -.10), (.65, H, 0), COMP, m)
        box(bm, (-.62, 2.2, -L), (.62, H, -L + .06), HULL, m)
        box(bm, (-.62, 2.2, -L - .22), (.62, H, -L - .16), COMP, m)
        box(bm, (-W, H - .06, -L), (W, H, 0), COMP, m)
        box(bm, (-W, 0, -L), (W, .045, 0), CHAR, m)                                              # steel grip floor for magnetic boots
        for k in range(14):
            box(bm, (-.62, .045, -.20 - k * .205), (.72, .062, -.29 - k * .205), COMP, m)
        for s in (-1, 1):
            box(bm, (s * .70 + .04, .045, -L + .1), (s * .70 + .09, .064, -.1), GOLD, m)
            box(bm, (s * .78 - .07, H - .085, -L + .3), (s * .78 + .07, H - .055, -.3), CABIN_LIGHT, m)
        for z in (-.86, -2.08):                # suit racks on one side: shoulder bar, boot plate, partitions, lamp
            box(bm, (-W + .07, .045, z - .30), (-W + .62, .12, z + .30), COMP, m)
            box(bm, (-W + .06, 1.62, z - .30), (-W + .14, 1.70, z + .30), GOLD, m)
            for e in (-1, 1):
                box(bm, (-W + .05, .06, z + e * .54 - .025), (-W + .26, 2.32, z + e * .54 + .025), COMP, m)
            box(bm, (-W + .05, 2.32, z - .56), (-W + .52, 2.38, z + .56), COMP, m)
            box(bm, (-W + .46, 2.30, z - .30), (-W + .50, 2.325, z + .30), CABIN_LIGHT, m)
        box(bm, (W - .52, .44, -2.35), (W - .07, .50, -.75), HULL, m)                            # bench
        for z in (-2.2, -.9):
            box(bm, (W - .46, .045, z - .04), (W - .10, .44, z + .04), COMP, m)
        for z in (-1.15, -1.95):               # boot and glove lockers over it, with latches
            box(bm, (W - .30, 1.55, z - .36), (W - .06, 2.15, z + .36), COMP, m)
            box(bm, (W - .32, 1.80, z - .06), (W - .29, 1.90, z + .06), GOLD, m)
        # pressure controls by the inner door: sloped panel, screen, three keys and one long manual lever
        box(bm, (.76, 1.02, -L + .05), (1.24, 1.62, -L + .16), COMP, m)
        box(bm, (.80, 1.30, -L + .15), (1.20, 1.57, -L + .175), GLASS, m)
        for k in range(4):                     # pressure shown as a ruled scale
            box(bm, (.84, 1.335 + k * .055, -L + .17), (.92 + .07 * k, 1.352 + k * .055, -L + .182), DRIVE, m)
        for k in range(3):
            tube(bm, (.86 + k * .13, 1.18, -L + .14), (.86 + k * .13, 1.18, -L + .19), .035, .030, GOLD, m)
        tube(bm, (1.0, .84, -L + .05), (1.0, .84, -L + .22), .05, .05, GOLD, m)
        beam(bm, (1.0, .84, -L + .20), (.78, .60, -L + .20), .035, GOLD, m)
        for zc, face in ((-L + .06, 1), (-.10, -1)):                                             # over both doors: green is safe, red is vacuum
            box(bm, (-.34, 2.30, zc), (.34, 2.48, zc + face * .06), CHAR, m)
            for x in (-.17, .17):
                tube(bm, (x, 2.39, zc + face * .055), (x, 2.39, zc + face * .070), .076, .072, HULL, m, 20)
        for s in (-1, 1):                      # handholds beside the outer door and across the ceiling
            for a, b in (((s * .80, .80, -.18), (s * .80, 1.75, -.18)), ((s * .42, H - .20, -.5), (s * .42, H - .20, -2.5))):
                beam(bm, a, b, .035, GOLD, m)
                for q in (.06, .94):
                    p = Vector(a).lerp(Vector(b), q)
                    beam(bm, p, p + (Vector((0, 0, .09)) if abs(a[2] - b[2]) < .1 else Vector((0, .15, 0))), .03, GOLD, m)
            lathe(bm, (s * 1.08, 1.45, -.10), (s * 1.08, 1.45, -.3), [(0, .13, COMP), (.03, .14, GOLD), (.05, .10, CHAR), (.10, .10, CHAR), (.12, .14, GOLD), (.14, .05, COMP)], m, 18)   # tether reels
        # corridor: rounded shoulders, ruled wall line, door at the far end
        C0, C1 = -L - .22, -5.66
        box(bm, (-1.0, 0, C1), (1.0, .04, C0), COMP, m)
        box(bm, (-1.0, 2.44, C1), (1.0, 2.5, C0), HULL, m)
        box(bm, (-1.0, 0, C1), (1.0, 2.5, C1 + .05), COMP, m)
        for s in (-1, 1):
            box(bm, (s * .95, .04, C1), (s * 1.0, 1.05, C0), COMP, m)
            box(bm, (s * .96, 1.10, C1), (s * 1.0, 2.1, C0), HULL, m)
            box(bm, (s * .92, 1.05, C1), (s * 1.0, 1.10, C0), GOLD, m)
            beam(bm, (s * .90, 2.12, (C0 + C1) / 2), (s * .72, 2.46, (C0 + C1) / 2), abs(C1 - C0) * .98, HULL, m, .04)
            box(bm, (s * .60 - .05, 2.42, C1 + .2), (s * .60 + .05, 2.445, C0 - .2), CABIN_LIGHT, m)
        box(bm, (-.55, .04, C1 + .04), (.55, 2.15, C1 + .09), HULL, m)
        box(bm, (-.012, .04, C1 + .08), (.012, 2.15, C1 + .10), CHAR, m)
        box(bm, (.62, 1.1, C1 + .04), (.78, 1.35, C1 + .08), GLASS, m)
        finish(bm, f"Airlock_{n:02d}_Room", root, bevel=.008)
        # the lamps are parts of their own, one over each door: at rest the lock is safe, so only that one is lit
        for x, mat, word in ((-.17, GREEN, "Safe"), (.17, RED_OFF, "Unsafe")):
            lb = bmesh.new()
            for zc, face in ((-L + .06, 1), (-.10, -1)):
                tube(lb, (x, 2.39, zc + face * .05), (x, 2.39, zc + face * .095), .062, .050, mat, m, 20)
            ob = finish(lb, f"Airlock_{n:02d}_Light_{word}", root, m @ Vector((x, 2.39, -L / 2)))
            ob["lit"] = word == "Safe"
            ob["lit_material"], ob["unlit"] = ("Starboard light", "swap to a dark material or hide") if word == "Safe" else ("Port light", "as delivered")
        for k, z in enumerate((-.86, -2.08)):  # two suits, standing back against the wall
            ob = bpy.data.objects.new(f"SuitRack_{n:02d}_{k + 1}", suit)
            bpy.context.collection.objects.link(ob)
            ob.parent = root
            ob.matrix_local = m @ Matrix(((0, -1, 0, -W + .48), (0, 0, 1, .12), (-1, 0, 0, z), (0, 0, 0, 1)))
        for s in (-1, 1):                      # inner door
            db = bmesh.new()
            box(db, (0, .05, -L - .13), (s * .66, 2.24, -L - .03), COMP, m)
            box(db, (s * .02, .05, -L - .14), (s * .05, 2.24, -L - .02), GOLD, m)
            box(db, (s * .20, 1.35, -L - .14), (s * .42, 1.95, -L - .02), GLASS, m)
            box(db, (s * .10, .95, -L - .15), (s * .16, 1.20, -L - .01), GOLD, m)
            inner.append((finish(db, f"Airlock_{n:02d}_InnerDoor_{'L' if s < 0 else 'R'}", root, m.translation, bevel=.008), m.col[0].xyz * s * .63, n))
        solid(f"Trigger_Airlock_{n:02d}", root, (-W, 0, -L), (W, H, 0), m)


    SUIT = hanging_suit()
    for i, (hull, y, v, p, room) in enumerate(LOCKS):
        n = i + 1
        airlock_room(n, room, SUIT)
        m = hull.on(y, v)
        for e in (-1, 1):                      # raised frame, and the track the door runs on
            box(det, (e * .68, -1.35, -.2), (e * .90, 3.75, .13), HULL, m)
            box(det, (-.9, e * 1.14, -.2), (.9, e * 1.36, .10), HULL, m)
        db = bmesh.new()
        box(db, (-.67, -1.18, .16), (.67, 1.18, .28), COMP, m)
        box(db, (-.18, -.75, .2), (.18, -.35, .31), GLASS, m)
        for e in (-1, 1):
            rail(db, m, (e * .45, -.1, .33), (e * .45, .9, .33), 2, .10)
        ob = finish(db, f"AirlockDoor_{n:02d}", root, p, bevel=.02)
        airlocks.append((ob, m.col[1].xyz.copy()))
        empty(f"Airlock_{n:02d}", root, 1.5, m @ Vector((0, 0, .3)), exhaust=(hull.side, 0, 0))


    def handrail(hull, route, step=2.4):
        """Continuous rail that follows the hull through (y, v) points, with a marked hold every few meters."""
        pts = [route[0]]
        for a, b in zip(route, route[1:]):
            k = max(1, round((hull.skin(*b) - hull.skin(*a)).length / step))
            pts += [(a[0] + (b[0] - a[0]) * j / k, a[1] + (b[1] - a[1]) * j / k) for j in range(1, k + 1)]
        ms = [hull.on(*q) for q in pts]
        for a, b in zip(ms, ms[1:]):
            beam(det, a @ Vector((0, 0, .22)), b @ Vector((0, 0, .22)), .06, GOLD)
        for j, m in enumerate(ms):
            beam(det, m @ Vector((0, 0, -.05)), m @ Vector((0, 0, .22)), .06, GOLD)
            if j % 4 == 1:
                grabs.append(m @ Vector((0, 0, .22)))
                ob = empty(f"Grab_{len(grabs):02d}", root, .4, grabs[-1])
                ob.rotation_euler = m.to_euler()


    handrail(CREW, [(-12.4, -.42), (-13.2, -.2), (-13.2, .55), (-13.2, .88), (52, .88)])       # to the crown, lance and drive
    handrail(CREW, [(-13.2, .88), (-29, .88)])                                                 # forward to the bow lance
    handrail(CREW, [(-12.4, -.42), (-24.5, -.60), (-37, -.52)])                                # to the torpedo tube
    handrail(WORKS, [(1.6, .34), (1.2, .70), (1.2, .88), (52, .88)])                           # to the crown and drive
    handrail(WORKS, [(1.2, .88), (-22, .88), (-22, .3), (-22, -.05)])                     # over the bay to the array
    handrail(WORKS, [(1.6, .34), (2.9, .06), (2.9, -.70), (4.5, -.86), (37, -.86)])            # to the tractor, tanks and keel lance

    finish(wins, "Windows", root)

    # lifeboats: nine round pods of six places, on one line where the crew hull is clear
    for i in range(9):
        m = CREW.on(9.5 + i * 5, -.74)
        lathe(det, (0, 0, -.5), (0, 0, 1), [(0, 1.38, HULL), (.62, 1.32, HULL), (.62, 1.16, GOLD), (.54, 1.10, CHAR), (.70, 1.04, COMP), (.84, .80, COMP), (.88, .2, COMP)], m, 20)
        for a in (0, 1, 2):
            d = Vector((math.cos(a * math.tau / 3), math.sin(a * math.tau / 3), 0))
            beam(det, d * .62 + Vector((0, 0, .32)), d * 1.22 + Vector((0, 0, .16)), .16, GOLD, m, .1)
        empty(f"Escape_{i + 1:02d}", root, 1.5, m @ Vector((0, 0, .4)), exhaust=m.col[2].xyz)
    for hull, ys in ((CREW, (-61.5,)), (WORKS, (-53.6,))):       # navigation cameras behind the bow shield
        for y in ys:
            for v in (.62, -.62):
                lathe(det, (0, 0, -.2), (0, 0, 1), [(0, .42, COMP), (.35, .36, COMP), (.35, .24, GLASS), (.42, .1, GLASS)], hull.on(y, v), 16)
    m = CREW.on(-42.0, 0)                      # signal lens for ship-to-ship traffic: one long bar of stacked rings
    for i in range(4):
        lathe(det, (0, -1.8 + i * 1.2, -.2), (0, -1.8 + i * 1.2, 1), [(0, .52, HULL), (.34, .47, HULL), (.34, .36, GOLD), (.42, .28, HULL), (.30, .2, GLASS), (.36, .04, GLASS)], m, 16)
    for y, k in ((-44, 5.5), (-40, 4.5)):      # whip aerials under the crew keel
        p = CREW.skin(y, -.97)
        beam(det, p, p + Vector((-.4, .6, -k * .55)), .09, GOLD)
    for a in (9, 19.5, 30):                    # propellant: armored tank covers with fill points, low on the works hull
        patch(det, WORKS.skin, span(a, a + 9.3, 5), lambda y: (-.78, -.60), 3, .14, .3, HULL, (1, 0, -.6), GOLD)
        lathe(det, (0, 0, 0), (0, 0, 1), [(0, .4, COMP), (.36, .34, GOLD), (.36, .2, CHAR)], WORKS.on(a + 1.2, -.69), 16)

    # ---- armor joints: hairlines that run with the curve between the frame seams
    for hull, rows in ((CREW, ((-.86, -26.5, 52.5), (.60, 6.5, 52.5), (-.60, 6.5, 52.5), (.14, -41.5, -27.5), (-.80, -58, -27.5))),
                       (WORKS, ((-.34, -51, -23), (.40, -51, -23), (.58, 6.5, 52.5), (-.56, 6.5, 52.5)))):
        for v, a, b in rows:
            patch(det, hull.skin, span(a, b, max(2, int((b - a) / 5))), lambda y: (v - .0028, v + .0028), 1, .012, .1, CHAR, hull.on((a + b) / 2, v).col[2].xyz)

    # ---- shield emitters: twelve low domes where the hull curve is fullest, each with a clear view outward
    for hull, spots in ((CREW, ((-30.5, .56), (-29, -.72), (-9.5, .5), (-7, -.66), (55, .4), (55, -.4))),
                        (WORKS, ((-26.5, .48), (-26.5, -.48), (-1, .5), (-1, -.62), (55, .4), (55, -.4)))):
        for y, v in spots:
            lathe(det, (0, 0, -.3), (0, 0, 1), [(0, .75, HULL), (.40, .66, HULL), (.40, .50, GOLD), (.56, .40, GOLD), (.56, .32, DRIVE), (.66, .1, DRIVE)],
                  hull.on(y, v), 20)

    # ---- main weapon, the gauge lances: four slim emitters lying flush in the blade edges, raised on a mast to fire
    weapons = []
    for i, (hull, y, s, face) in enumerate(((CREW, -34, 1, -1), (CREW, 44, 1, 1), (WORKS, -34, -1, -1), (WORKS, 41, -1, 1))):
        x = hull.side * (GAP + 1.25)

        def edge(q):
            return hull.edge(q, s) - s * .12

        bm = bmesh.new()
        rows = []
        for t in span(-1, 1, 14):              # long fairing that continues the line of the edge
            k = max(.10, (1 - abs(t) ** 2.6)) ** .5
            q = y + t * 2.9
            rows.append([Vector((x + .62 * k * math.cos(a), q, edge(q) + s * (.05 + .50 * k * math.sin(a)))) for a in (math.tau * j / 16 for j in range(16))])
        ring_loft(bm, rows, [COMP] * 14)
        tip = Vector((x, y + face * 2.6, edge(y + face * 2.6) + s * .10))
        d = Vector((0, face, 0))
        lathe(bm, tip - d * 1.2, tip + d, [(0, .34, HULL), (1.2, .34, HULL), (1.35, .30, GOLD), (1.60, .27, GOLD), (1.60, .20, DRIVE), (1.52, .08, DRIVE)], None, 16)
        c = Vector((x, y, edge(y)))
        tube(bm, c - Vector((0, 0, s * 2.6)), c, .34, .34, GOLD, None, 16)
        ob = finish(bm, f"GaugeLance_{i + 1:02d}", root, c, smooth_shade=True)
        empty(f"Muzzle_{i + 1:02d}", ob, 1.5, tip + d * .45 - c, exhaust=d)
        weapons.append((ob, s))

    # ---- torpedo launchers: one per hull, under a long fairing, firing past the narrowing bow
    for i, (hull, y, v) in enumerate(((CREW, -43.5, -.62), (WORKS, -39, -.64))):
        m = hull.on(y, v)
        p = m.translation + m.col[2].xyz * .25
        rows = [(0, .62, CHAR), (0, .50, CHAR)]
        lathe(det, p, p + Vector((0, 1, 0)), [(-3.2, .48, CHAR), (-3.4, .50, GOLD), (-3.4, .74, GOLD), (-3.2, .80, HULL), (-1, .92, HULL), (2, .86, HULL),
                                              (4.5, .5, HULL), (6, .12, HULL)], None, 24)
        lathe(det, p + Vector((0, -3.42, 0)), p + Vector((0, 1, 0)), [(0, .44, CHAR), (.05, .42, CHAR)], None, 24)
        empty(f"Launcher_{i + 1:02d}", root, 2, p + Vector((0, -3.5, 0)))

    # ---- tractor emitter: a fan of upright vanes just aft of the bay mouth
    m = WORKS.on(-.6, 0)
    lathe(det, (0, 0, -.4), (0, 0, 1), [(0, 1.75, HULL), (.6, 1.6, HULL), (.75, 1.35, GOLD), (.75, 1.25, CHAR), (.5, 1.2, CHAR)], m, 24)
    for k in range(-2, 3):
        box(det, (-1.02, k * .40 - .07, .05), (1.02, k * .40 + .07, .62 - .07 * abs(k)), COMP, m)
        if k < 2:
            box(det, (-.9, k * .40 + .13, .05), (.9, k * .40 + .27, .20), DRIVE, m)
    empty("Tractor_01", root, 2, m @ Vector((0, 0, .65)), exhaust=(1, 0, 0))


    # ---- the faster-than-light drive: field plates that also tie the hulls together, and the line of light
    def channel(y):
        """The channel is as deep as the shorter hull on each edge."""
        return CREW.edge(y, -1), WORKS.edge(y, 1)


    bm = bmesh.new()
    line = []
    for y in span(-55.8, 57, 58):              # it stands half a meter proud of the shorter hull, and shares the bow rake
        k = WORKS.lean(y)
        z0, z1 = channel(y + k)[0] - .5, channel(y - k)[1] + .5
        line.append([Vector((-.2, y + k, z0)), Vector((.2, y + k, z0)), Vector((.2, y - k, z1)), Vector((-.2, y - k, z1))])
    ring_loft(bm, line, [DRIVE] * 59)
    finish(bm, "FTL_Line", root)
    plates = [-49 + 4 * i for i in range(27)]
    bm = bmesh.new()
    for y in plates:
        z0, z1 = channel(y)
        z0, z1 = z0 + .7, z1 - .7
        box(bm, (-GAP - .1, y - .42, z0), (GAP + .1, y + .42, z1), CHAR)
        for a, b in ((z0 - .14, z0 + .1), (z1 - .1, z1 + .14)):        # gold field coil on the exposed edges
            box(bm, (-1.6, y - .30, a), (1.6, y + .30, b), GOLD)
        for s in (-1, 1):                      # heavy mounts, power feeds and coolant into each hull
            for z in (z0 + 1.5, z1 - 1.5):
                box(bm, (s * 1.5, y - .8, z - .38), (s * (GAP + .2), y + .8, z + .38), HULL)
                tube(bm, (s * 1.9, y + .8, z), (s * 1.9, y + 3.2, z), .13, .13, GOLD, None, 8)
    finish(bm, "FTL_FieldPlates", root)
    cells = []
    for i, (a, b) in enumerate(zip(plates, plates[1:])):
        y = (a + b) / 2
        z0, z1 = channel(y)
        bm = bmesh.new()
        box(bm, (-1.35, -1.1, z0 + .9), (1.35, 1.1, z1 - .9), DRIVE)
        ob = finish(bm, f"FTL_Cell_{i + 1:02d}", root)
        ob.location = (0, y, 0)
        ob.scale = (.12, 1, 1)                 # at rest each cell is hidden inside the line
        cells.append(ob)
    empty("FTL_01", root, 4, (0, 57.2, 0), exhaust=(0, 1, 0))
    empty("FTL_02", root, 4, (0, -61, 0), exhaust=(0, -1, 0))

    # ---- sublight engines: each hull ends in one tall drive with the same curved section
    bm = bmesh.new()
    flames, tails = [], {}
    for hull, label in ((CREW, "Crew"), (WORKS, "Works")):
        lo, hi, th = hull.at(57)
        skin = HULL if hull is CREW else COMP
        tail = Hull(hull.side, [(56, lo + .7, hi - .7, th - .8), (59.6, lo + .7, hi - .7, th - .8), (60.4, lo + .12, hi - .12, th - .2), (70, lo + .5, hi - .5, th - .5)])
        tail.lean = lambda y: 0
        ring_loft(bm, [tail.ring(y, i) for y, i in ((56, 0), (57.6, 0), (59, 0), (59.7, 0), (60.4, 0), (63, 0), (66.5, 0), (70, 0),
                                                   (70, .28), (67, .3), (64, .32), (62.4, .34))],
                  [COMP, COMP, CHAR, skin, skin, skin, skin, GOLD, CHAR, CHAR, CHAR, CHAR])
        for y in (57.6, 58.4, 59.2):           # cooling rings round the neck
            ring_loft(bm, [tail.ring(y - .1, -.12), tail.ring(y + .1, -.12)], [GOLD, GOLD])
        tails[hull] = tail
        zc, hz = (tail.at(63)[0] + tail.at(63)[1]) / 2, (tail.at(63)[1] - tail.at(63)[0]) / 2
        fb = bmesh.new()
        n = 9
        for i in range(n):                     # emitter cells, each as wide as the curve allows
            v = -.86 + 1.72 * (i + .5) / n
            x1 = abs(tail.skin(63, abs(v) + .06).x) - .55
            z, dz = zc + v * hz, 1.72 * hz / n / 2
            box(fb, (hull.side * (GAP + .55), 64.3, z - dz + .14), (hull.side * x1, 64.55, z + dz - .14), DRIVE)
            box(bm, (hull.side * (GAP + .3), 62.4, z + dz - .1), (hull.side * (x1 + .25), 65.6, z + dz + .1), HULL)
        cx = hull.side * (GAP + (th - 1.4) * .47)
        for x in (.34, .66):                   # steering vanes, the full height of the drive
            x = hull.side * (GAP + th * x)
            v1 = .80 if abs(x) < GAP + th * .5 else .62
            box(bm, (x - .09, 68.2, zc - hz * v1), (x + .09, 69.7, zc + hz * v1), HULL)
        for v in (-.62, 0, .62):               # service hatches with coolant couplings
            m = frame_on(tail.skin, 62.6, v, (hull.side, 0, v))
            box(bm, (-1.1, -1.2, -.1), (1.1, 1.2, .07), COMP if hull is CREW else HULL, m)
            for s in (-.6, .6):
                tube(bm, (s, -4.9, .3), (s, -.9, .16), .13, .13, GOLD, m)
        flames.append(finish(fb, f"DriveGlow_{label}", root, (cx, 64.3, zc)))
        empty(f"Main_{len(flames):02d}", root, 4, (cx, 70, zc), exhaust=(0, 1, 0))
        p = tail.skin(66.5, .985)
        lathe(bm, p - Vector((0, 0, .1)), p + Vector((0, 0, 1)), [(0, .24, HULL), (.25, .2, WHITE), (.42, .1, WHITE)], None, 12)
    finish(bm, "SublightEngines", root, smooth_shade=True)

    # ---- maneuvering pods: bow and stern, crown and keel, on the outside of both hulls
    rcs = Thrusters(det, root)
    for hull, bow in ((CREW, -57.5), (WORKS, -50.2)):
        for y, fy in ((bow, -1), (69.1, 1)):
            for v in (-.95, .95):
                m = hull.on(y, v) if fy < 0 else frame_on(tails[hull].skin, y, v, (hull.side, 0, v))
                rcs.pod(m @ Vector((0, 0, .3)), [(hull.side, 0, 0), (0, fy, 0), (0, 0, math.copysign(1, v))], .85)

    # ---- berthing hard points on the works keel, fore and aft of the tank covers
    for y in (3, 47.5):
        z = WORKS.at(y)[0] + .1
        box(det, (2.5, y - 1.5, z - .30), (5.3, y + 1.5, z + 1.4), HULL)
        box(det, (2.8, y - 1.1, z - .42), (5.0, y + 1.1, z - .2), GOLD)

    # ---- bay interior: lining, lights, painted guide lines, lock, clamp wells
    XO = WORKS.skin(-10, 0).x
    CX, CY, CZ = 6.6, (BY0 + BY1) / 2 - .11, BC - .2           # where the craft's origin rests
    Z0, Z1 = BC - BH, BC + BH
    bm = bmesh.new()
    box(bm, (XI - .1, BY0, Z0), (XI + .05, BY1, Z1), HULL)
    box(bm, (XI, BY0, Z0 - .1), (XO - 1.3, BY1, Z0 + .06), CHAR)
    for x in (3.7, 5.5, 7.3, 9.0):
        box(bm, (x - .1, BY0 + .6, Z1 - .08), (x + .1, BY1 - .6, Z1 + .05), CABIN_LIGHT)
    for s, y in ((1, BY0), (-1, BY1)):
        for z in (BC - 2.2, BC + 2.4):
            box(bm, (XI + .4, y - .05 * s, z - .09), (XO - 1.2, y + s * .07, z + .09), CABIN_LIGHT)
        for x in (3.0, 6.0, 9.2):
            box(bm, (x - .14, y - .05 * s, Z0), (x + .14, y + s * .13, Z1), HULL)
    for y in (CY - 4.9, CY, CY + 5.1):
        box(bm, (XI + .3, y - .06, Z0), (XO - 1.4, y + .06, Z0 + .09), GOLD)
    box(bm, (CX - .06, BY0 + .6, Z0), (CX + .06, BY1 - .6, Z0 + .09), GOLD)
    box(bm, (XI, CY - .1, CZ - .5), (XI + .08, CY + .1, CZ + 2.6), GOLD)      # alignment bar on the back wall
    hatch(bm, Matrix(((1, 0, 0, 4.5), (0, 0, -1, BY1), (0, 1, 0, Z0 + 1.35), (0, 0, 0, 1))), 1.2, 2.1)
    for y in (CY - 1.6, CY + 1.6):
        box(bm, (CX - 1.1, y - .5, Z0), (CX + 1.1, y + .5, Z0 + .11), HULL)
    # control room, seen through a window in the forward wall: console, two seats, lit back panel
    RY = BY0 - 2.6
    box(bm, (3.35, RY, BC + .1), (7.95, RY + .06, BC + 3.0), COMP)
    box(bm, (3.3, RY, BC + .05), (8.0, BY0, BC + .16), CHAR)
    box(bm, (3.6, RY + .3, BC + 2.88), (7.7, RY + .5, BC + 2.96), CABIN_LIGHT)
    box(bm, (3.8, BY0 - .95, BC + .15), (7.5, BY0 - .40, BC + .95), HULL)
    for x in (4.5, 5.65, 6.8):
        box(bm, (x - .42, BY0 - .85, BC + .95), (x + .42, BY0 - .55, BC + 1.18), GLASS)
        box(bm, (x - .32, BY0 - .87, BC + 1.0), (x + .32, BY0 - .85, BC + 1.12), DRIVE)
    for x in (4.9, 6.4):
        box(bm, (x - .25, BY0 - 1.75, BC + .15), (x + .25, BY0 - 1.3, BC + .62), COMP)
        box(bm, (x - .25, BY0 - 1.82, BC + .6), (x + .25, BY0 - 1.72, BC + 1.3), COMP)
    box(bm, (3.3, BY0 - .10, BC + .1), (8.0, BY0 + .06, BC + .95), HULL)                       # sill, mullions and glass
    box(bm, (3.3, BY0 - .10, BC + 2.55), (8.0, BY0 + .06, BC + 3.0), HULL)
    for x in (3.3, 4.82, 6.34, 7.86):
        box(bm, (x, BY0 - .10, BC + .9), (x + .14, BY0 + .06, BC + 2.6), HULL)
    # second crew door under it, and lockers and a bench along the walls
    hatch(bm, Matrix(((1, 0, 0, 4.4), (0, 0, 1, BY0), (0, 1, 0, Z0 + 1.35), (0, 0, 0, 1))), 1.2, 2.1)
    box(bm, (6.0, BY0, Z0), (8.8, BY0 + .55, Z0 + .95), HULL)
    box(bm, (5.95, BY0, Z0 + .95), (8.85, BY0 + .60, Z0 + 1.02), GOLD)
    for x in (6.3, 7.1, 7.9):
        box(bm, (x, BY0 + .1, Z0 + 1.02), (x + .4, BY0 + .4, Z0 + 1.25), COMP)
    for i in range(4):
        box(bm, (6.0 + i * .75, BY1 - .5, Z0), (6.7 + i * .75, BY1, Z0 + 2.1), COMP)
        box(bm, (6.25 + i * .75, BY1 - .53, Z0 + 1.1), (6.45 + i * .75, BY1 - .49, Z0 + 1.35), GOLD)
    # strapped cargo in the two back corners, fuel and power points on the back wall
    for y0, y1, z0, z1, mat in ((BY0 + .1, BY0 + 1.2, 0, 1.1, HULL), (BY0 + .1, BY0 + 1.2, 1.15, 2.1, COMP), (BY1 - 1.35, BY1 - .15, 0, 1.2, HULL)):
        box(bm, (XI + .1, y0, Z0 + .05 + z0), (XI + (1.2 if y0 < CY else .95), y1, Z0 + .05 + z1), mat)
        for q in (.3, .7):
            yy = y0 + (y1 - y0) * q
            box(bm, (XI + .1, yy - .04, Z0 + .04 + z0), (XI + (1.22 if y0 < CY else .97), yy + .04, Z0 + .07 + z1), GOLD)
    for y in (CY - 2.6, CY + 2.6):
        box(bm, (XI, y - .5, Z0 + .7), (XI + .28, y + .5, Z0 + 1.9), COMP)
        for z in (1.0, 1.55):
            tube(bm, (XI + .2, y - .2, Z0 + z), (XI + .38, y - .2, Z0 + z), .13, .13, GOLD)
        tube(bm, (XI + .2, y + .25, Z0 + 1.3), (XI + .34, y + .25, Z0 + 1.3), .26, .26, CHAR)
    # overhead gantry: two rails across the bay with a hoist trolley, parked at the back
    for y in (CY - 3.6, CY + 3.6):
        box(bm, (XI + .1, y - .09, Z1 - .30), (9.4, y + .09, Z1 - .08), HULL)
    box(bm, (XI + .5, CY - 3.7, Z1 - .42), (XI + .95, CY + 3.7, Z1 - .22), GOLD)
    box(bm, (XI + .35, CY - .5, Z1 - .62), (XI + 1.1, CY + .5, Z1 - .36), COMP)
    tube(bm, (XI + .72, CY, Z1 - .95), (XI + .72, CY, Z1 - .6), .07, .07, GOLD)
    finish(bm, "BayInterior", root, bevel=.02)
    bm = bmesh.new()                           # emitter frame round the mouth, under the closed doors
    for za, zb in ((Z0 - .32, Z0 + .02), (Z1 - .02, Z1 + .32)):
        patch(bm, WORKS.skin, span(BY0 - .3, BY1 + .3, 8), lambda y: (WORKS.v(y, za), WORKS.v(y, zb)), 2, .07, .3, HULL, (1, 0, 0))
        zm = Z0 - .05 if za < BC else Z1 + .05
        patch(bm, WORKS.skin, span(BY0, BY1, 8), lambda y: (WORKS.v(y, zm - .04), WORKS.v(y, zm + .04)), 1, .09, .1, DRIVE, (1, 0, 0))
    for ya, yb in ((BY0 - .32, BY0 + .02), (BY1 - .02, BY1 + .32)):
        patch(bm, WORKS.skin, [ya, yb], lambda y: (WORKS.v(y, Z0), WORKS.v(y, Z1)), 10, .07, .3, HULL, (1, 0, 0))
        ym = BY0 - .05 if ya < CY else BY1 + .05
        patch(bm, WORKS.skin, [ym - .04, ym + .04], lambda y: (WORKS.v(y, Z0), WORKS.v(y, Z1)), 10, .09, .1, DRIVE, (1, 0, 0))
    finish(bm, "BayFieldFrame", root, smooth_shade=True)
    import numpy as np
    gy, gx = np.mgrid[0:256, 0:256] / 255.0
    rim = np.minimum(np.minimum(gx, 1 - gx) * 14.4, np.minimum(gy, 1 - gy) * 7.9)              # meters from the edge
    veil = .010 + .50 * np.exp(-rim / .16) + .05 * np.exp(-rim / .8) + .035 * (.5 + .5 * np.sin(gy * 40 + 2.0 * np.sin(gx * 7))) ** 14 * (.5 + .5 * np.sin(gx * 5 + 1))
    sheet("BayField_01", root, [[WORKS.skin(y, WORKS.v(y, z)) - Vector((.12, 0, 0)) for z in span(Z0, Z1, 10)] for y in span(BY0, BY1, 12)],
          energy_material("Bay field", make_image("bay_field", veil), 1.0))
    # boarding platform under the craft's ladder: it brings the floor up to the height of a landing pad
    fx, fy, fz = CX + foot_at.x, CY + foot_at.y, CZ + foot_at.z
    bm = bmesh.new()
    box(bm, (fx - .42, fy - .50, Z0), (fx + .62, fy + .50, fz - .02), COMP)
    box(bm, (fx - .40, fy - .48, fz - .03), (fx + .60, fy + .48, fz), CHAR)
    box(bm, (fx - .42, fy - .82, Z0), (fx + .62, fy - .50, Z0 + (fz - Z0) / 2), HULL)
    box(bm, (fx - .40, fy - .80, Z0 + (fz - Z0) / 2 - .01), (fx + .60, fy - .50, Z0 + (fz - Z0) / 2 + .01), CHAR)
    for y, z in ((fy - .50, fz), (fy - .82, Z0 + (fz - Z0) / 2)):
        box(bm, (fx - .42, y - .015, z - .03), (fx + .62, y + .015, z + .012), GOLD)
    beam(bm, (fx - .38, fy + .46, fz), (fx - .38, fy + .46, fz + 1.0), .05, GOLD)            # one rail, clear of the craft
    beam(bm, (fx + .58, fy + .46, fz), (fx + .58, fy + .46, fz + 1.0), .05, GOLD)
    beam(bm, (fx - .38, fy + .46, fz + 1.0), (fx + .58, fy + .46, fz + 1.0), .05, GOLD)
    finish(bm, "BayBoardingPlatform", root, bevel=.012)
    solid("Collision_BayBoardingPlatform", root, (fx - .42, fy - .50, Z0), (fx + .62, fy + .50, fz))
    solid("Collision_BayBoardingStep", root, (fx - .42, fy - .82, Z0), (fx + .62, fy - .50, Z0 + (fz - Z0) / 2))
    print("BUILD platform top", round(fz, 2), "floor", Z0, "outer edge", round(fx + .62, 2), "hull there", round(WORKS.skin(fy, WORKS.v(fy, Z0)).x, 2))
    lifts = []
    for i, y in enumerate((CY - 1.6, CY + 1.6)):               # stowed flush; they rise to hold the keel skids
        bm = bmesh.new()
        top = Z0 + .22
        box(bm, (CX - .80, y - .32, top - .2), (CX + .80, y + .32, top), COMP)
        for x in (-.62, .62):
            tube(bm, (CX + x, y, top - 2.05), (CX + x, y, top - .15), .17, .17, GOLD)
            for e in (-.18, .18):              # jaws either side of each skid
                box(bm, (CX + x + e - .045, y - .26, top - .05), (CX + x + e + .045, y + .26, top + .12), HULL)
        ob = finish(bm, f"BayClamp_{i + 1}", root, (CX, y, top), bevel=.015)
        solid(f"Collision_BayClamp_{i + 1}", ob, (-.80, -.32, -.2), (.80, .32, 0))
        lifts.append((ob, CZ - 1.64 - top))
    doors = []
    for s, label in ((1, "Upper"), (-1, "Lower")):             # curved leaves that slide over the hull as it falls away
        bm = bmesh.new()
        patch(bm, WORKS.skin, span(BY0 - .25, BY1 + .25, 8), lambda y: sorted((WORKS.v(y, BC + s * .02), WORKS.v(y, BC + s * 4.05))), 8, .34, .24, COMP, (1, 0, 0), HULL)
        patch(bm, WORKS.skin, span(BY0 - .1, BY1 + .1, 8), lambda y: sorted((WORKS.v(y, BC + s * .03), WORKS.v(y, BC + s * .17))), 1, .40, .1, GOLD, (1, 0, 0))
        ob = finish(bm, f"BayDoor_{label}", root, (XO + .2, CY, BC + s * 2.0), smooth_shade=True)
        solid(f"Collision_BayDoor_{label}", ob, (-.3, BY0 - .25 - CY, -2.05), (.3, BY1 + .25 - CY, 2.05))
        doors.append((ob, s))
    lamps = bmesh.new()
    for y in (BY0 - .55, BY1 + .55):           # door rails and approach lights
        patch(det, WORKS.skin, [y - .2, y + .2], lambda q: (WORKS.v(q, BC - 8), WORKS.v(q, BC + 8)), 16, .40, .6, HULL, (1, 0, 0))
        for z in (-3, -1, 1, 3):
            box(lamps, (-.1, -.09, .3), (.1, .09, .46), DRIVE, WORKS.on(y, WORKS.v(y, BC + z)))
    finish(lamps, "BayApproachLights", root)

    # ---- radiators: three armored leaves, each following the hull it covers, on telescoping struts
    sleeves = bmesh.new()
    panels = []
    for label, hull, y0, y1, vm, reach, off, rod, travel, stations in (
            ("Starboard_Inner", CREW, 0, 52.5, .02, .54, .95, 5.6, 3.6, (8, 27, 46)),
            ("Starboard_Outer", CREW, 15, 47, .02, .38, 1.95, 5.6, 7.2, (23, 40)),
            ("Port", WORKS, 10, 52.5, .0, .50, .95, 6.6, 4.4, (16, 27, 38))):
        bm = bmesh.new()
        yc, half = (y0 + y1) / 2, (y1 - y0) / 2

        def edges(y, k=1.0):                   # straight edges, narrowing slightly to the bow, corners just eased
            u = (y - yc) / half
            e = (.94 + .06 * max(0, 1 - abs(u) ** 24)) * (.89 + .11 * smooth(-1, .2, u))
            return vm - reach * e * k, vm + reach * e * k

        def raked(y, v):                       # the same bow cut as the hulls
            return hull.skin(y - 4.2 * (v - vm) / reach * (.5 - .5 * (y - yc) / half), v)

        us = [yc - half * math.cos(math.pi * i / 28) for i in range(29)]
        patch(bm, raked, us, edges, 14, off, .55, COMP, (hull.side, 0, 0), GOLD)
        face_us = [yc + (y - yc) * .965 for y in us]
        patch(bm, raked, face_us, lambda y: edges(y, .955), 14, off + .03, .1, HULL, (hull.side, 0, 0))
        for i in range(13):                    # long cooling fins, standing proud, with glowing coolant channels between some
            c = -.88 + 1.76 * i / 12
            for o, t in ((off + .20, .26), (off - .42, .2)):
                patch(bm, raked, face_us[1:-1:2] + [face_us[-2]], lambda y: (vm + (edges(y)[1] - vm) * (c - .022), vm + (edges(y)[1] - vm) * (c + .022)), 1, o, t, HULL, (hull.side, 0, 0))
            if i % 4 == 1:
                patch(bm, raked, face_us[1:-1:3], lambda y: (vm + (edges(y)[1] - vm) * (c + .066), vm + (edges(y)[1] - vm) * (c + .080)), 1, off + .05, .08, DRIVE, (hull.side, 0, 0))
        for y in stations:
            for v in (vm - reach * .5, vm + reach * .5):
                p = hull.skin(y, v)

                def at(x):
                    return p + hull.out * x

                tube(bm, at(off - rod), at(off - .4), .24, .24, GOLD)
                tube(bm, at(off - .75), at(off - .3), .42, .75, COMP, None, 16)
                if off < 1:                    # fixed sleeve in the hull
                    tube(sleeves, at(-.6), at(.22), .85, .62, HULL, None, 16)
        ob = finish(bm, f"Radiator_{label}", root, hull.skin(yc, vm) + hull.out * off, smooth_shade=True)
        c = ob.location
        lo, hi = hull.skin(yc, vm - reach).z, hull.skin(yc, vm + reach).z
        solid(f"Collision_Radiator_{label}", ob, (-.9 if hull.side > 0 else -.12, y0 - c.y, lo - c.z), (.12 if hull.side > 0 else .9, y1 - c.y, hi - c.z))
        panels.append((ob, hull.side, travel))
    finish(sleeves, "RadiatorSleeves", root, smooth_shade=True)
    for hull, mat, ys in ((CREW, GREEN, (-14.8, 55)), (WORKS, RED, (-2.2, 55))):            # running lights
        for y in ys:
            lathe(det, (0, 0, -.1), (0, 0, 1), [(0, .26, HULL), (.2, .22, mat), (.36, .12, mat)], hull.on(y, .05 if y > 0 or hull is CREW else .27), 12)
    finish(det, "HullSystems", root, smooth_shade=True)

    # ---- game data: collision, docking points, triggers
    for name, hull, a, b in (("CrewHull_Bow", CREW, -65, -46), ("CrewHull_Fore", CREW, -46, -18), ("CrewHull_Mid", CREW, -18, LOCKS[0][1] - 1.45), ("CrewHull_Main", CREW, LOCKS[0][1] + 1.15, 57),
                             ("WorksHull_Bow", WORKS, -56.5, -42), ("WorksHull_Fore", WORKS, -42, BY0), ("WorksHull_Mid", WORKS, BY1, LOCKS[1][1] - 1.45), ("WorksHull_Main", WORKS, LOCKS[1][1] + 1.15, 57)):
        convex(f"Collision_{name}", root, [p for y in span(a, b, 4) for p in hull.ring(y, 0, 8)])
    for i, (hull, y, v, p, room) in enumerate(LOCKS):      # above, below and behind each airlock
        for part, keep in (("Above", lambda q: q.z >= p.z + 1.35), ("Below", lambda q: q.z <= p.z - 1.35)):
            edge = p.z + (1.35 if part == "Above" else -1.35)
            pts = [q for yy in (y - 1.45, y + 1.15) for q in hull.ring(yy, 0, 24) if keep(q)]
            pts += [q for yy in (y - 1.45, y + 1.15) for q in (hull.skin(yy, hull.v(yy, edge)), Vector((hull.side * GAP, yy, edge)))]
            convex(f"Collision_Airlock_{i + 1:02d}_{part}", root, pts)
        solid(f"Collision_Airlock_{i + 1:02d}_End", root, (-1.35, 0, -abs(room.translation.x) + GAP), (1.35, 2.6, -5.6), room)
    for name, lo, hi in (("Bay_Back", (GAP, BY0, Z0), (XI, BY1, Z1)), ("Bay_Floor", (GAP, BY0, -12), (XO - 1, BY1, Z0)),
                         ("Bay_Roof", (GAP, BY0, Z1), (XO - 1, BY1, 8.4)), ("FTL", (-GAP, -57, -9), (GAP, 57, 9)),
                         ("Engine_Crew", (-7.6, 57, -10.6), (-GAP, 70, 12.2)), ("Engine_Works", (GAP, 57, -12.1), (9.0, 70, 8.4))):
        solid(f"Collision_{name}", root, lo, hi)
    solid("Trigger_01", root, (XI + .2, BY0 + .2, Z0 + .2), (XO + 5, BY1 - .2, Z1 - .2))
    empty("Dock_01_Rest", root, 2, (CX, CY, CZ))
    empty("Dock_01_Approach", root, 2, (CX + 30, CY, CZ))
    empty("Dock_01_Hold", root, 2, (CX + 45, CY - 30, CZ))
    empty("Port_01", root, 2, P1.translation + Vector((-COLLAR, 0, 0)), (-1, 0, 0))        # crew hull docking collar
    empty("Clamp_Point_01", root, 2, (3.9, 3, WORKS.at(3)[0] - .42))                  # berthing hard points under the works hull
    empty("Clamp_Point_02", root, 2, (3.9, 47.5, WORKS.at(47.5)[0] - .42))

    for ob in [o for o in root.children_recursive if o.type == "MESH"]:
        unwrap(ob)
    ship_tris = triangles(root.children_recursive)

    # ---------------------------------------------------------------- clips: one loop, then one-shot mechanisms
    IDLE = 301
    for i, (ob, side, travel) in enumerate(panels):            # thermal trim: a few centimeters, one leaf after another
        r, t = ob.location.copy(), 1 + i * 60
        clip(ob, "Idle", IDLE, lambda f: {"location": r + Vector((side * .09 * (smooth(t, t + 80, f) - smooth(t + 90, t + 175, f)), 0, 0))})
        clip(ob, "Radiators_Deploy", 121, lambda f: {"location": r + Vector((side * travel * smooth(1, 121, f), 0, 0))})
    n = len(cells)
    CHARGED = 1 + (n - 1) * 5 + 14
    for i, ob in enumerate(cells):             # one plate at a time, stern to bow
        a = 1 + (n - 1 - i) * 5
        clip(ob, "FTL_Charge", CHARGED, lambda f: {"scale": (.12 + .88 * smooth(a, a + 14, f), 1, 1)}, 2)
    for ob in flames:
        clip(ob, "Drive_Ignite", 61, lambda f: {"scale": (1, 1 + 13 * smooth(1, 61, f), 1)})
    for ob, s in weapons:
        r = ob.location.copy()
        clip(ob, "Weapons_Deploy", 46, lambda f: {"location": r + Vector((0, 0, s * 1.7 * smooth(1, 46, f)))}, 3)
    for ob, s in doors:
        r = ob.location.copy()
        z0 = BC + s * 2.0
        m0 = WORKS.on(CY, WORKS.v(CY, z0))

        def slide(f):                          # the leaf turns as it goes, so it stays laid along the hull curve
            m = WORKS.on(CY, WORKS.v(CY, z0 + s * 3.95 * smooth(6, 76, f)))
            n, n0 = m.col[2], m0.col[2]
            p = m.translation + n.xyz * (.12 * smooth(1, 14, f)) - m0.translation
            return {"location": r + Vector((p.x, 0, p.z)), "rotation_euler": (0, math.atan2(n0.z, n0.x) - math.atan2(n.z, n.x), 0)}

        clip(ob, "BayDoor_Open", 76, slide)
    for i, (ob, aft) in enumerate(airlocks):
        r = ob.location.copy()
        clip(ob, f"Airlock_{i + 1:02d}_Open", 46, lambda f: {"location": r + aft * 2.42 * smooth(1, 46, f)}, 3)
    for ob, shift, n in inner:
        r = ob.location.copy()
        clip(ob, f"Airlock_{n:02d}_Inner_Open", 46, lambda f: {"location": r + shift * smooth(1, 46, f)}, 3)
    for ob, rise in lifts:
        r = ob.location.copy()
        clip(ob, "BayClamps_Close", 61, lambda f: {"location": r + Vector((0, 0, rise * smooth(1, 61, f)))})
    export(root, "still_reckoning.glb", IDLE)
    # ================================================================ effect models, each its own file in effects/
    os.makedirs(os.path.join(HERE, "effects"), exist_ok=True)
    TAU = math.tau


    def periodic(h, w, waves, seed):
        """Smooth noise that tiles in both directions, about -1 to 1."""
        r = np.random.default_rng(seed)
        y, x = np.mgrid[0:h, 0:w]
        out = np.zeros((h, w))
        for _ in range(14):
            a, b = r.integers(1, waves[0] + 1), r.integers(-waves[1], waves[1] + 1)
            out += np.sin(TAU * (a * x / w + b * y / h) + r.uniform(0, TAU)) / 14 ** .5
        return out


    def currents(h, w, seed):
        """Slow, thin, even currents running from bow to stern; they swell, thin out and vanish. Tiles both ways."""
        y = np.mgrid[0:h, 0:w][0] / h
        out = np.zeros((h, w))
        for k, (count, sharp, gain) in enumerate(((7, 60, 1.0), (13, 90, .6))):
            drift = .035 * periodic(h, w, (2, 2), seed + k) + .010 * periodic(h, w, (5, 3), seed + 10 + k)
            line = (.5 + .5 * np.cos(TAU * count * (y + drift))) ** sharp
            out += gain * line * np.clip(.42 + .62 * periodic(h, w, (4, 5), seed + 20 + k), 0, 1)
        return out


    flow = currents(512, 1024, 5)
    haze = np.clip(.5 + .5 * periodic(512, 1024, (3, 3), 77), 0, 1)
    FLOW = energy_material("Shield flow", make_image("shield_flow", .004 + .006 * haze + .17 * flow), 1.1)
    across = np.abs(np.linspace(-1, 1, 64))[:, None] * np.ones((1, 256))
    EDGE = energy_material("Shield edge", make_image("shield_edge", .11 * np.exp(-(across / .34) ** 2) * np.clip((1 - across) * 3, 0, 1)), 1.2)
    CORE = material("Beam core", (1.0, .90, .72), 0, .5, 4.0)
    HALO = energy_material("Beam halo", make_image("beam_halo", np.full((8, 8), .16)), 1.6)
    fan_u = np.linspace(0, 1, 128)[None, :] * np.ones((64, 1))
    FAN = energy_material("Tractor light", make_image("tractor_light", (.34 - .24 * fan_u) * (.55 + .45 * np.exp(-(across[:, :128] / .8) ** 4))), 1.3)
    SHIELD_OFF = 4.6                           # distance of the shield from the hulls


    def shield_ring(y, off, n, scale=1.0, dy=0.0):
        """Cross-section of the shield: both hulls wrapped as one, pushed outward by off, points evenly spaced."""
        pts = [CREW.ring(y, 0, 16), WORKS.ring(y, 0, 16)]
        k = smooth(-72, -61, y)                # ahead of the shorter hull the skin closes in on the longer one
        pts = [(p.x, p.z) for p in pts[0]] + [(-GAP + (p.x + GAP) * k, p.z) for p in pts[1]]
        zc = (max(p[1] for p in pts) + min(p[1] for p in pts)) / 2
        hz = max(p[1] for p in pts) - zc
        loop = []
        for i in range(240):
            a = TAU * i / 240 - math.pi / 2
            c, s = math.cos(a), math.sin(a)
            p = max(pts, key=lambda q: q[0] * c + q[1] * s)
            loop.append((p[0] + off * c, p[1] + off * s))
        dist = [0]
        for a, b in zip(loop, loop[1:] + loop[:1]):
            dist.append(dist[-1] + math.dist(a, b))
        out, j = [], 0
        xc = sum(p[0] for p in loop) / 240
        for i in range(n):
            t = dist[-1] * i / n
            while dist[j + 1] < t:
                j += 1
            u = (t - dist[j]) / max(1e-6, dist[j + 1] - dist[j])
            a, b = loop[j], loop[(j + 1) % 240]
            x, z = a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u
            z = zc + (z - zc) * scale
            lean = RAKE * (1 - smooth(-65, -20, y)) * max(-1.15, min(1.15, (z - zc) / hz))
            out.append(Vector((xc + (x - xc) * scale, y - lean + dy, z)))
        return out


    def shell(n, extra=0.0):
        o, rows = SHIELD_OFF + extra, []
        ends = [(.02, 0), (.45, 0), (.82, 0), (1, 0), (1, 28), (1, 58)]
        for sc, deg in ends:
            a = math.radians(deg)
            rows.append(shield_ring(-65, max(.05, o * math.sin(a)), n, sc, -o * math.cos(a)))
        rows += [shield_ring(y, o, n) for y in (-65, -59, -52, -44, -34, -22, -8, 8, 24, 40, 55, 70)]
        for sc, deg in reversed(ends):
            a = math.radians(deg)
            rows.append(shield_ring(70, max(.05, o * math.sin(a)), n, sc, o * math.cos(a)))
        return rows


    def effect(filename, obs, markers=()):
        top = empty(filename.capitalize(), None, 1)
        for ob in obs:
            ob.parent = top
        for m in markers:
            m.parent = top
        for ob in obs:
            unwrap(ob)
        bpy.ops.object.select_all(action="DESELECT")
        for ob in [top, *top.children_recursive]:
            ob.select_set(True)
        bpy.ops.export_scene.gltf(filepath=os.path.join(HERE, "effects", filename + ".glb"), export_format="GLB", use_selection=True, export_apply=True, export_animations=False)
        print("BUILD effect", filename, triangles(obs))
        return top


    rows = shell(28)
    flow_ob = sheet("ShieldFlow", None, rows, FLOW, closed=True)
    for l in flow_ob.data.uv_layers[0].data:   # one tile is about 70 m long, so the currents stay thin
        l.uv.x *= 2
    outer = shell(56, .06)                     # soft light along crown and keel, and round the bow and stern outline
    bands = []
    for j0 in (14, 42):
        j0 = max(range(56), key=lambda j: outer[11][j].z * (1 if j0 == 42 else -1))
        bands.append([[r[(j0 + k) % 56] for k in range(-3, 4)] for r in outer])
    edge_a = [sheet(f"EdgeBand{i}", None, b, EDGE) for i, b in enumerate(bands)]
    for i, (a, b) in enumerate(((1, 6), (17, 22))):
        edge_a.append(sheet(f"EdgeCap{i}", None, [list(c) for c in zip(*[r + [r[0]] for r in outer[a:b + 1]])], EDGE))
    bpy.ops.object.select_all(action="DESELECT")
    for ob in edge_a:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = edge_a[0]
    bpy.ops.object.join()
    edge_ob = edge_a[0]
    edge_ob.name = edge_ob.data.name = "ShieldEdge"
    UNWRAPPED.add("ShieldEdge")
    fx_shield = effect("shield", [flow_ob, edge_ob])


    def rod(name, r, mat, seg=12):
        return sheet(name, None, [[Vector((r * math.cos(TAU * k / seg), y, r * math.sin(TAU * k / seg))) for k in range(seg)] for y in (0, -.5, -1)], mat, True)


    fx_beam = effect("beam", [rod("BeamCore", .11, CORE), rod("BeamHalo", .30, HALO, 16)])
    fan = []                                   # five flat sheets of light, one from each gap in the emitter vanes
    for k in range(-2, 3):
        fan.append(sheet(f"TractorSheet_{k + 3}", None, [[Vector((k * (.20 + .55 * t), -t, h * (.9 + 1.9 * t))) for h in (-1, -.5, 0, .5, 1)] for t in (0, .5, 1)], FAN))
    fx_tractor = effect("tractor_beam", fan)

    bm = bmesh.new()                           # the Corollary, a guided torpedo: slim body, cruciform vanes, side jets
    lathe(bm, (0, -1.8, 0), (0, 1.8, 0), [(0, .05, GLASS), (.10, .16, GLASS), (.30, .27, CHAR), (.62, .33, COMP), (2.55, .33, GOLD), (2.62, .33, COMP), (3.2, .30, HULL),
                                          (3.3, .20, HULL), (3.6, .27, CHAR), (3.45, .20, DRIVE), (3.42, .02, DRIVE)], None, 20)
    for k in range(4):
        m = Matrix.Rotation(math.radians(45 + 90 * k), 4, "Y")
        box(bm, (-.025, .55, .28), (.025, 1.5, .42), HULL, m)
        box(bm, (-.03, -.9, .30), (.03, .3, .345), GOLD, m)
        box(bm, (-.06, -1.05, .28), (.06, -.92, .36), CHAR, m)
    fx_torpedo = effect("torpedo", [finish(bm, "Torpedo", None, smooth_shade=True)], [empty("Exhaust", None, .5, (0, 1.8, 0), exhaust=(0, 1, 0))])

    print("BUILD triangles: ship", ship_tris, "craft", craft_tris)

    # ---------------------------------------------------------------- renders
    cam = space_scene()
    d = bpy.data.lights.new("BayLamp", "AREA")                 # stands in for the bay's own ceiling strips
    d.energy, d.color, d.size = 420, (1, .80, .56), 6
    lamp = bpy.data.objects.new("BayLamp", d)
    lamp.location = (6, CY, Z1 - .5)
    bpy.context.collection.objects.link(lamp)
    cam.data.clip_start = .5
    SHOTS = {  # clips held, frame, azimuth, elevation, distance, target
        "1_hero": (("Radiators_Deploy", "FTL_Charge", "Drive_Ignite"), 78, 27, 21, 215, (1, -3, 0)),
        "2_top": (("Idle",), 1, 0, 90, 262, (0, 0, 0)),
        "3_side": (("Idle",), 1, 90, 0, 262, (0, 0, 0)),
        "4_rear": (("Radiators_Deploy", "Drive_Ignite"), 121, 157, 17, 235, (0, 14, -1)),
        "5_below": (("Idle",), 1, -48, -30, 215, (0, -3, 0)),
        "6_craft": (("Gear_Deploy", "Steps_Deploy"), 76, 46, 15, 23, (0, .1, -.5)),
        "7_launch": (("BayDoor_Open",), 76, 52, 15, 62, (14, -12, -2)),
    }
    if not VIEWS or "28_airlock_inside" in VIEWS:          # standing just inside the open outer door, looking in
        m = LOCKS[0][4]
        d = bpy.data.lights.new("AirlockLamp", "AREA")
        d.energy, d.color, d.shape, d.size, d.size_y = 120, (1, .86, .68), "RECTANGLE", 1.6, 2.6
        lamp = bpy.data.objects.new("AirlockLamp", d)
        lamp.matrix_world = m @ Matrix.Translation((0, 2.45, -1.5)) @ Matrix.Rotation(-math.pi / 2, 4, "X")
        bpy.context.collection.objects.link(lamp)
        d2 = d.copy()
        d2.energy, d2.size, d2.size_y = 60, 1.2, 1.8
        lamp2 = bpy.data.objects.new("CorridorLamp", d2)
        lamp2.matrix_world = m @ Matrix.Translation((0, 2.38, -4.4)) @ Matrix.Rotation(-math.pi / 2, 4, "X")
        bpy.context.collection.objects.link(lamp2)
        show("Airlock_01_Open", "Airlock_01_Inner_Open")
        scene.frame_set(46)
        cam.data.lens, cam.data.clip_start = 19, .05
        eye, look = Vector((.42, 1.62, .55)), Vector((-.16, 1.12, -2.6))
        back = (eye - look).normalized()
        side = Vector((0, 1, 0)).cross(back).normalized()
        cam.matrix_world = m @ Matrix.Translation(eye) @ Matrix((side, back.cross(side), back)).transposed().to_4x4()
        shoot("28_airlock_inside")
        cam.data.lens, cam.data.clip_start = 60, .5
        for o in (lamp, lamp2):
            o.hide_render = True
    show("Idle")
    aim(cam, *SHOTS["1_hero"][2:])
    craft.location = (CX, CY, CZ)              # in the .blend the craft is parked in its bay
    effects = [fx_shield, fx_beam, fx_tractor, fx_torpedo]
    for top in effects:                        # and the effect models are hidden
        for ob in top.children_recursive:
            ob.hide_render = True
            ob.hide_set(True)
    scene.frame_end = 300
    save_blend("still_reckoning.blend")
    ship_parts = [o for o in root.children_recursive if not is_solid(o)]
    craft_parts = [o for o in craft.children_recursive if not is_solid(o)]
    for name, (clips, f, az, el, dist, target) in SHOTS.items():
        if VIEWS and name not in VIEWS:
            continue
        show(*clips)
        scene.frame_set(f)
        for ob in ship_parts:
            ob.hide_render = name == "6_craft"
        for ob in craft_parts:
            ob.hide_render = name not in ("6_craft", "7_launch")
        craft.location = (0, 0, 0) if name == "6_craft" else (CX + 19, CY - 1, CZ)
        aim(cam, az, el, dist, target)
        if name == "2_top":
            cam.rotation_euler = (0, 0, math.pi / 2)
        shoot(name)
    if "test_bay" in VIEWS or "29_boarding" in VIEWS or not VIEWS:          # parked on the raised clamps, hatch open, ladder down
        show("BayClamps_Close", "Hatch_Open", "Steps_Deploy", "BayDoor_Open")
        scene.frame_set(76)
        craft.location = (CX, CY, CZ)
        for ob in ship_parts + craft_parts:
            ob.hide_render = False
        keep = cam.data.lens, cam.data.clip_start
        cam.data.lens, cam.data.clip_start = 26, .05                    # from outside the mouth, square enough that the field stays clear
        eye, look = Vector((XO + 6.5, CY - 6.2, Z0 + 3.6)), Vector((CX + .4, CY + .1, CZ - .75))
        cam.location = eye
        cam.rotation_euler = (look - eye).to_track_quat("-Z", "Y").to_euler()
        shoot("29_boarding")
        cam.data.lens, cam.data.clip_start = keep
    if not VIEWS or "21_combat" in VIEWS:
        show("Weapons_Deploy", "Drive_Ignite")
        scene.frame_set(61)
        for ob in craft_parts:
            ob.hide_render = True
        for top in (fx_shield, fx_beam, fx_torpedo):
            for ob in top.children_recursive:
                ob.hide_render = False
                ob.hide_set(False)
        muzzle = bpy.data.objects["Muzzle_01"].matrix_world
        fx_beam.matrix_world = muzzle @ Matrix.Diagonal((2.2, 260, 2.2, 1))
        launcher = bpy.data.objects["Launcher_02"].matrix_world
        fx_torpedo.matrix_world = launcher @ Matrix.Translation((0, -30, 0))
        aim(cam, 50, 20, 235, (6, -10, 0))
        shoot("21_combat")
    print("BUILD OK")


if __name__ == "__main__":
    main()
