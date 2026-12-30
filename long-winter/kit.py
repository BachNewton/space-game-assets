"""Shared Rimewatch build kit: materials, mesh helpers, docking data, clips, export and render staging.

Imported by every build_*.py here. Units are metres; the bow points along -Y in Blender (+Z forward in glTF).
"""
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
S3 = math.sqrt(3)
MATS = []
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
FINAL = "final" in ARGS                               # full size and 48 samples; otherwise quick 800x450 drafts
PICK = [a for a in ARGS if a != "final"]              # render numbers or part names; none given means all
FROST, GREY, SLATE, DARK, CORAL, HEARTH, CABIN, SIGNAL, GLASS, RED, GREEN, WHITE = range(12)


def material(name, color, metallic=0.0, rough=0.5, glow=0.0, emit=None, alpha=1.0):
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
    m.use_backface_culling = True
    return m


def fresh(seed=7):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.render.fps = 30
    random.seed(seed)
    MATS.clear()
    MATS.extend([
        material("Frost armor", (.70, .69, .67), .25, .42),
        material("Pale grey composite", (.36, .355, .35), .30, .46),
        material("Slate metal", (.17, .168, .175), .92, .36),
        material("Deep recess", (.018, .017, .019), .2, .6),
        material("Coral red marking", (.58, .070, .050), .2, .45),
        material("Lit interior wall", (.42, .24, .12), .0, .6, .55, (1.0, .46, .15)),
        material("Cabin light", (1.0, .72, .42), .0, .5, 1.45, (1.0, .50, .16)),
        material("Rimewatch signal light", (1.0, .28, .32), .0, .5, 2.6, (1.0, .13, .17)),
        material("Armored glass", (.10, .085, .075), .0, .06, alpha=.30),
        material("Port light", (1.0, .05, .04), .0, .5, 3, (1.0, .02, .015)),
        material("Starboard light", (.05, 1.0, .20), .0, .5, 2.5, (.02, 1.0, .12)),
        material("Stern light", (1, 1, 1), .0, .5, 2.5),
    ])
    return bpy.context.scene


# ---------------------------------------------------------------- mesh helpers
def tile(bm, m, quad, h0, h1, inset, mat, side=None):
    """Raised tile on a local frame: quad is counter-clockwise in local XY, Z is outward. No hidden bottom."""
    cx, cy = sum(p[0] for p in quad) / len(quad), sum(p[1] for p in quad) / len(quad)
    hi = []
    for x, y in quad:
        dx, dy = cx - x, cy - y
        hi.append((x + math.copysign(min(inset, abs(dx)), dx), y + math.copysign(min(inset, abs(dy)), dy), h1))
    lo = [bm.verts.new(m @ Vector((*p, h0))) for p in quad]
    hi = [bm.verts.new(m @ Vector(p)) for p in hi]
    bm.faces.new(hi).material_index = mat
    for i in range(len(quad)):
        k = (i + 1) % len(quad)
        bm.faces.new((lo[i], lo[k], hi[k], hi[i])).material_index = mat if side is None else side


def flat(bm, m, quad, h, mat):
    bm.faces.new([bm.verts.new(m @ Vector((*p, h))) for p in quad]).material_index = mat


def rect(x, y, lx, ly):
    return [(x - lx / 2, y - ly / 2), (x + lx / 2, y - ly / 2), (x + lx / 2, y + ly / 2), (x - lx / 2, y + ly / 2)]


def panel(bm, m, x0, x1, t0, t1, mat, h=.18):
    tile(bm, m, [(x0, t0), (x1, t0), (x1, t1), (x0, t1)], 0, h, .06, mat)


def block(bm, center, size, mat, m=None, bevel=0.0):
    """Closed box, optionally with softened top and bottom edges."""
    m = (m or Matrix()) @ Matrix.Translation(center)
    x, y, z = (s / 2 for s in size)
    b = min(bevel, x * .9, y * .9, z * .9)
    rings = [(x - b, y - b, -z), (x, y, -z + b), (x, y, z - b), (x - b, y - b, z)] if b else [(x, y, -z), (x, y, z)]
    loops = [[bm.verts.new(m @ Vector((sx * a, sy * c, h))) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for a, c, h in rings]
    faces = [bm.faces.new(loops[0][::-1]), bm.faces.new(loops[-1])]
    for lo, hi in zip(loops, loops[1:]):
        faces += [bm.faces.new((lo[i], lo[(i + 1) % 4], hi[(i + 1) % 4], hi[i])) for i in range(4)]
    for f in faces:
        f.material_index = mat


def sweep(bm, rings, mats, caps=(None, None)):
    """Joins rings of points. Bow to stern with the angle rising from +X to +Z gives outward normals."""
    loops = [[bm.verts.new(p) for p in r] for r in rings]
    n = len(rings[0])
    for a, b, mat in zip(loops, loops[1:], mats):
        for k in range(n):
            bm.faces.new((a[k], b[k], b[(k + 1) % n], a[(k + 1) % n])).material_index = mat
    if caps[0] is not None:
        bm.faces.new(loops[0]).material_index = caps[0]
    if caps[1] is not None:
        bm.faces.new(loops[-1][::-1]).material_index = caps[1]


def lathe(bm, m, prof, mats, caps=(None, None), n=16):
    """Revolves (height, radius) pairs about the local Z axis."""
    rings = [[m @ Vector((r * math.cos(2 * math.pi * k / n), -r * math.sin(2 * math.pi * k / n), h)) for k in range(n)]
             for h, r in prof]
    sweep(bm, rings, mats if isinstance(mats, list) else [mats] * (len(prof) - 1), caps)


def pointing(at, direction):
    """Frame at a point with local Z along a direction."""
    return Matrix.Translation(at) @ Vector(direction).normalized().to_track_quat("Z", "Y").to_matrix().to_4x4()


def tube(bm, a, b, r, mat, n=6):
    a, b = Vector(a), Vector(b)
    lathe(bm, pointing(a, b - a), [(0, r), ((b - a).length, r)], mat, (mat, mat), n)


def truss(bm, a, b, w, r, mat, step=None):
    """Square lattice beam from a to b."""
    a, b = Vector(a), Vector(b)
    m, length = pointing(a, b - a), (b - a).length
    cs = [(w / 2, w / 2), (-w / 2, w / 2), (-w / 2, -w / 2), (w / 2, -w / 2)]
    bays = max(1, round(length / (step or w * 1.3)))
    for x, y in cs:
        tube(bm, m @ Vector((x, y, 0)), m @ Vector((x, y, length)), r, mat, 6)
    for i in range(bays + 1):
        h = length * i / bays
        for k in range(4):
            p, q = cs[k], cs[(k + 1) % 4]
            tube(bm, m @ Vector((*p, h)), m @ Vector((*q, h)), r * .7, mat, 4)
            if i < bays:
                if (i + k) % 2:
                    p, q = q, p
                tube(bm, m @ Vector((*p, h)), m @ Vector((*q, h + length / bays)), r * .6, mat, 4)


def pane(bm, pts, shrink, h, mat, side=None):
    """Tile laid on a flat facet given by its outward counter-clockwise corners."""
    c = sum(pts, Vector()) / len(pts)
    n = (pts[1] - pts[0]).cross(pts[2] - pts[1]).normalized()
    x = (pts[1] - pts[0]).normalized()
    m = Matrix.Translation(c) @ Matrix((x, n.cross(x), n)).transposed().to_4x4()
    inv = m.inverted()
    quad = []
    for p in pts:
        q = inv @ p
        k = 1 - shrink / max(q.length, .01)
        quad.append((q.x * k, q.y * k))
    tile(bm, m, quad, 0, h, .02, mat, side)


# ---------------------------------------------------------------- fittings
def handrail(bm, m, x0, x1, y, h=.22, r=.035):
    for x in (x0, x1):
        tube(bm, m @ Vector((x, y, 0)), m @ Vector((x, y, h)), r, GREY, 5)
    tube(bm, m @ Vector((x0 - .08, y, h)), m @ Vector((x1 + .08, y, h)), r, CORAL, 5)


def thrusters(bm, m, dirs, k=1.0):
    """Attitude thruster cluster on frame m, one nozzle per local direction. Returns [(exit point, exhaust direction)]."""
    tile(bm, m, rect(0, 0, 1.5 * k, 1.3 * k), 0, .55 * k, .12 * k, SLATE)
    out = []
    for d in dirs:
        d = Vector(d).normalized()
        flat = d.z < .8
        at = Vector((d.x * .55 * k, d.y * .45 * k, .34 * k if flat else .5 * k))
        lathe(bm, m @ pointing(at, d), [(0, .11 * k), (.34 * k, .21 * k), (.33 * k, .17 * k), (.1 * k, .08 * k)],
              [GREY, GREY, DARK], (None, DARK), 8)
        out.append((m @ (at + d * .34 * k), (m.to_3x3() @ d).normalized()))
    return out


COLLAR = .60                                          # height of the collar's mating face above its base


def docking_port(bm, m, plinth=1.5, way_through=False):
    """The shared docking collar: 2.4 m across, 1.6 m clear, 12 bolts. Mating face at local z = COLLAR."""
    lathe(bm, m, [(0, plinth), (.22, plinth - .04), (.26, 1.06), (.40, 1.06), (.42, 1.2), (COLLAR, 1.2), (COLLAR, .80), (-.10 if way_through else .30, .80)],
          [SLATE, GREY, SLATE, GREY, FROST, SLATE, DARK], (None, None if way_through else GREY), 24)
    for i in range(12):
        a = 2 * math.pi * (i + .5) / 12
        lathe(bm, m @ Matrix.Translation((math.cos(a), math.sin(a), COLLAR)), [(-.02, .055), (.03, .05)], CORAL if i % 4 == 0 else GREY, (None, GREY), 6)
    for i in range(0 if way_through else 3):      # latch marks on the closed hatch
        tile(bm, m @ Matrix.Rotation(2 * math.pi * i / 3, 4, "Z"), rect(.45, 0, .4, .12), .29, .33, .02, CORAL)


def hatch(bm, m, x, y, h=.18):
    """Two-metre service hatch with handrails and a work light."""
    tile(bm, m, rect(x, y, 2.3, 1.45), h - .02, h + .08, .05, SLATE)
    tile(bm, m, rect(x, y, 2.0, 1.15), h + .06, h + .14, .06, GREY)
    tile(bm, m, rect(x, y, .5, .3), h + .13, h + .17, .02, GLASS)
    for s in (-1, 1):
        handrail(bm, m, x - .9, x + .9, y + s * .95, h + .2)
    tile(bm, m, rect(x + 1.45, y, .2, .5), h - .02, h + .12, .02, CABIN)


def escape_hatch(bm, m):
    """Lifeboat door: coral frame, arrowed from both sides, lit so it can be found in smoke. Frame Z points out."""
    tile(bm, m, rect(0, 0, 1.9, 2.7), .10, .34, .08, CORAL)
    tile(bm, m, rect(0, 0, 1.4, 2.2), .33, .42, .06, FROST)
    tile(bm, m, rect(0, .55, .7, .35), .41, .45, .03, GLASS)
    for s in (-1, 1):
        for k in range(2):
            x = s * (1.16 + k * .24)
            q = [(x, -.45), (x + s * .13, -.45), (x - s * .12, 0), (x + s * .13, .45), (x, .45), (x - s * .25, 0)]
            for part in ([q[0], q[1], q[2], q[5]], [q[5], q[2], q[3], q[4]]):
                flat(bm, m, part if s > 0 else part[::-1], .20, SIGNAL)
        handrail(bm, m @ Matrix.Rotation(math.pi / 2, 4, "Z"), -1.1, 1.1, s * .84, .56)


def airlock(bm, m):
    """Upright airlock porch standing out of a sloping flank. Frame m: X level, Y up, Z out, origin 1.25 m behind the door.
    The 1.3 by 2.3 m opening goes right through; the room behind it is in airlock_interiors.glb."""
    W, lo, top, back, face = 1.97, -1.55, 1.42, -.42, 1.25
    v = lambda x, y, z: bm.verts.new(m @ Vector((x, y, z)))

    def quad(mat, *pts):
        bm.faces.new([v(*p) for p in pts]).material_index = mat

    a, b = .65, 1.15
    quad(FROST, (-W, lo, face), (W, lo, face), (a, -b, face), (-a, -b, face))
    quad(FROST, (W, lo, face), (W, top - .25, face), (a, b, face), (a, -b, face))
    quad(FROST, (W, top - .25, face), (-W, top - .25, face), (-a, b, face), (a, b, face))
    quad(FROST, (-W, top - .25, face), (-W, lo, face), (-a, -b, face), (-a, b, face))
    quad(CORAL, (-W, top - .25, face), (W, top - .25, face), (W, top, face - .25), (-W, top, face - .25))
    quad(GREY, (-W, top, face - .25), (W, top, face - .25), (W, top, back), (-W, top, back))
    for s in (-1, 1):
        side = [(s * W, lo, face), (s * W, lo, face - .3), (s * W, top, back), (s * W, top, face - .25), (s * W, top - .25, face)]
        quad(GREY, *(side if s > 0 else side[::-1]))
    rim = [(-a, -b), (a, -b), (a, b), (-a, b)]        # reveal of the opening
    for i in range(4):
        p, q = rim[i], rim[(i + 1) % 4]
        quad(HEARTH, (*p, face), (*q, face), (*q, face - .30), (*p, face - .30))
    for s in (-1, 1):
        tile(bm, m, rect(.75, s * 1.27, 2.4, .10), face - .02, face + .16, .02, SLATE)      # runners for the sliding door
        tile(bm, m, rect(s * .74, 0, .10, 2.3), face, face + .035, .02, CORAL)
    handrail(bm, m @ Matrix.Rotation(math.pi / 2, 4, "Z") @ Matrix.Translation((0, 0, face)), -1.0, 1.0, 1.05, .16)
    tile(bm, m, rect(0, 1.335, .6, .08), face - .16, face + .12, .02, SIGNAL)


def airlock_door(bm):
    """Outer door, drawn on the airlock's own frame; it slides 1.6 m along +X."""
    m = Matrix.Translation((0, 0, 1.27))
    tile(bm, m, rect(0, 0, 1.46, 2.40), 0, .11, .06, FROST)
    tile(bm, m, rect(0, .55, .6, .4), .10, .13, .03, GLASS)
    tile(bm, m, rect(0, -.35, 1.3, .22), .10, .13, .02, CORAL)
    bm.faces.new([bm.verts.new(Vector((*p, 1.27))) for p in rect(0, 0, 1.46, 2.40)[::-1]]).material_index = SLATE


def safety_rail(bm, pts, outs, h=.32):
    """Continuous handrail for spacewalkers through a list of points, with a stanchion at each."""
    tops = [p + n * h for p, n in zip(pts, outs)]
    for p, q in zip(pts, tops):
        tube(bm, p, q, .035, GREY, 4)
    for a, b in zip(tops, tops[1:]):
        tube(bm, a, b, .04, CORAL, 4)
    return tops


def window_run(bm, m, x0, x1, t, lit=.85):
    """Recessed armored strip of half-metre by nine-tenths windows on one deck line."""
    flat(bm, m, rect((x0 + x1) / 2, t, x1 - x0, .88), .05, DARK)
    count = int((x1 - x0) / 1.35)
    for i in range(count):
        x = (x0 + x1) / 2 + (i - (count - 1) / 2) * 1.35
        if random.random() < lit:
            flat(bm, m, rect(x, t, .90, .50), .08, CABIN)


def running_light(bm, m, mat):
    lathe(bm, m, [(0, .26), (.10, .24), (.12, .15), (.26, .10)], [SLATE, SLATE, mat], (None, mat), 12)


def radiator(bm, m, x0, x1, half):
    """Heat radiator: one bank of tall pale fins standing across the hull, with the reactor's warmth glowing between them."""
    flat(bm, m, rect((x0 + x1) / 2, 0, x1 - x0, half * 2), .05, HEARTH)
    count = round((x1 - x0) / .95)
    step = (x1 - x0) / count
    for i in range(count):
        tile(bm, m, rect(x0 + (i + .5) * step, 0, .50, half * 1.86), .03, .30, .14, FROST if i % 5 else CORAL)
    for e in (-1, 1):
        tile(bm, m, rect((x0 + x1) / 2, e * half * .97, x1 - x0, half * .07), 0, .22, .05, GREY)


def hexagon(r):
    return [(r * math.cos(math.radians(60 * i)), r * math.sin(math.radians(60 * i))) for i in range(6)]


def shield_node(bm, m, r=.8):
    """Flat shield emitter: armored hexagonal seat round a glowing field coil."""
    tile(bm, m, hexagon(r * 1.3), 0, .24, .14, SLATE)
    lathe(bm, m, [(.23, r), (.36, r * .95), (.36, r * .72), (.28, r * .70), (.28, r * .45), (.42, r * .30)],
          [FROST, FROST, SIGNAL, SIGNAL, GREY], (None, GREY), 18)


def tractor(bm, m, r=1.7):
    """Tractor emitter: a broad hexagonal dish of nested field rings. Pulls along local +Z. Returns [(point, direction)]."""
    tile(bm, m, hexagon(r * 1.22), 0, .35, .20, SLATE)
    ring = lambda f, h: [m @ Vector((f * math.cos(math.radians(60 * i)), -f * math.sin(math.radians(60 * i)), h)) for i in range(6)]
    sweep(bm, [ring(r * 1.05, .34), ring(r, .85), ring(r * .90, .85), ring(r * .58, .42)], [FROST, CORAL, DARK], (None, GREY))
    for a, b, h in ((.84, .77, .78), (.70, .64, .62)):
        sweep(bm, [ring(r * a, h - .1), ring(r * a, h), ring(r * b, h), ring(r * b, h - .1)], [SIGNAL] * 3)
    lathe(bm, m, [(.4, r * .34), (.75, r * .24), (1.0, r * .07)], [SLATE, SIGNAL], (None, SIGNAL), 12)
    for i in range(6):
        a = math.radians(60 * i)
        tube(bm, m @ Vector((r * .92 * math.cos(a), r * .92 * math.sin(a), .8)), m @ Vector((r * .25 * math.cos(a), r * .25 * math.sin(a), .72)), .05, SLATE, 5)
    return [(m @ Vector((0, 0, 1.1)), (m.to_3x3() @ Vector((0, 0, 1))).normalized())]


def turret(bm, m, k=1.0):
    """Ward lance: a low twin-emitter beam turret firing toward local -X, raised to clear the hull. Returns [(muzzle, direction)]."""
    lathe(bm, m, [(0, 1.5 * k), (.28 * k, 1.4 * k), (.30 * k, 1.12 * k), (.55 * k, 1.08 * k)], [SLATE, GREY, DARK], (None, GREY), 24)
    lathe(bm, m, [(.55 * k, 1.02 * k), (1.05 * k, .9 * k), (1.4 * k, .5 * k)], [FROST, FROST], (None, CORAL), 6)
    d = Vector((-1, 0, .14)).normalized()
    for t in (-.42, .42):
        q = m @ pointing(Vector((-.5 * k, t * k, .92 * k)), d)
        lathe(bm, q, [(0, .20 * k), (1.0 * k, .20 * k), (1.05 * k, .12 * k), (2.5 * k, .10 * k), (2.52 * k, .17 * k), (2.85 * k, .17 * k),
                      (2.85 * k, .09 * k), (2.6 * k, .08 * k)], [SLATE, GREY, SLATE, SLATE, CORAL, SLATE, DARK], (None, SIGNAL), 12)
    return [(m @ (Vector((-.5 * k, 0, .92 * k)) + d * 2.95 * k), (m.to_3x3() @ d).normalized())]


# ---------------------------------------------------------------- energy: polar-light curtains
def curtains(h, w, folds, seed, reach=.34, wander=.045):
    """Seamless drifting curtains: each has a crisp bright hem, rays above it, and fades out upward. h by w, 0 to 1."""
    import numpy as np
    rng = np.random.default_rng(seed)
    x, y = np.arange(w) / w, np.arange(h)[:, None] / h
    out = np.zeros((h, w))
    for i in range(folds):
        hem = (i + rng.uniform(-.2, .2)) / folds + sum(wander / f ** .8 * np.sin(2 * np.pi * (f * x + rng.random())) for f in (1, 2, 3, 5))
        d = (y - hem) % 1.0
        rays = .55 + .45 * np.clip(sum(np.sin(2 * np.pi * (f * x + rng.random()) + 2.2 * np.sin(2 * np.pi * (x + rng.random()))) / k
                                       for k, f in enumerate((9, 17, 29, 43), 1)) / 1.6, -1, 1)
        strength = .55 + .45 * np.sin(2 * np.pi * (x * rng.integers(1, 4) + rng.random()))
        body = np.exp(-d / (reach * (.35 + .65 * rays))) * np.clip((1 - d) * 6, 0, 1)
        out += strength * (body * rays * .75 + np.exp(-(d / .012) ** 2) * .45 + np.exp(-((1 - d) / .02) ** 2) * .3)
    return np.clip(out, 0, 1)


def energy_material(name, alpha, glow):
    """Coral-pink light whose color and opacity follow an h by w array, packed as a PNG so it travels in the glTF."""
    import numpy as np
    a = np.clip(alpha, 0, 1)
    px = np.empty((*a.shape, 4), np.float32)
    for c, (low, high) in enumerate(((1.0, 1.0), (.50, .80), (.54, .78))):
        px[..., c] = low + (high - low) * a ** 1.6
    px[..., 3] = a
    img = bpy.data.images.new(name, a.shape[1], a.shape[0], alpha=True)
    img.pixels.foreach_set(px.ravel())
    img.file_format = "PNG"
    img.pack()
    m = material(name, (0, 0, 0), glow=glow)
    nt, b = m.node_tree, m.node_tree.nodes["Principled BSDF"]
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    nt.links.new(tex.outputs["Color"], b.inputs["Base Color"])
    nt.links.new(tex.outputs["Color"], b.inputs["Emission Color"])
    nt.links.new(tex.outputs["Alpha"], b.inputs["Alpha"])
    m.surface_render_method = "BLENDED"
    m.use_backface_culling = False
    MATS.append(m)
    return len(MATS) - 1


def bay_field(name, parent, outline, mat, across=26.0):
    """Force field over an opening: a flat sheet with its own UVs, V running from the glowing rim to the clear middle."""
    c = sum(outline, Vector()) / len(outline)
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    n, steps = len(outline), 8
    pts = [outline[i].lerp(outline[(i + 1) % n], k / steps) for i in range(n) for k in range(steps)]
    levels = (0, .04, .12, .3, .6, 1)
    grid = [[bm.verts.new(p.lerp(c, v * .995)) for p in pts] for v in levels]
    for i in range(len(levels) - 1):
        for k in range(len(pts)):
            f = bm.faces.new((grid[i][k], grid[i][(k + 1) % len(pts)], grid[i + 1][(k + 1) % len(pts)], grid[i + 1][k]))
            f.material_index = mat
            for loop, (u, v) in zip(f.loops, ((k, i), (k + 1, i), (k + 1, i + 1), (k, i + 1))):
                loop[uv].uv = (u / len(pts) * 3, levels[v])
    return finish(bm, name, parent)


def field_material():
    import numpy as np
    v = np.linspace(0, 1, 256)[:, None]
    return energy_material("Bay force field", .03 + .15 * curtains(256, 512, 3, 21) * (1 - v * .6) + .75 * np.exp(-v / .022) + .22 * np.exp(-v / .10), 1.6)


# ---------------------------------------------------------------- hexagon maths (flat top and bottom)
def hexring(f, y, cx=0, cz=0, chamfer=.06):
    """Twelve points: a hexagon of flat-to-flat width f with small corner chamfers."""
    R, pts = f / S3, []
    for k in range(6):
        v = [Vector((math.cos(math.radians(60 * (k + d))), 0, math.sin(math.radians(60 * (k + d))))) * R for d in (-1, 0, 1)]
        for q in (v[0], v[2]):
            p = v[1] + (q - v[1]) * chamfer
            pts.append(Vector((p.x + cx, y, p.z + cz)))
    return pts


def hexface(f, j, cx=0, cz=0):
    """Frame of long face j: X runs aft, Y across, Z outward. Face normals sit at 30, 90, 150... degrees."""
    a = math.radians(30 + 60 * j)
    n, t = Vector((math.cos(a), 0, math.sin(a))), Vector((-math.sin(a), 0, math.cos(a)))
    return Matrix.Translation(n * f / 2 + Vector((cx, 0, cz))) @ Matrix((Vector((0, 1, 0)), t, n)).transposed().to_4x4()


def endframe(y, stern=False):
    """Frame on a flat module end: X level, Y up, Z outward."""
    n = Vector((0, 1 if stern else -1, 0))
    h = Vector((0, 0, 1)).cross(n)
    return Matrix.Translation((0, y, 0)) @ Matrix((h, Vector((0, 0, 1)), n)).transposed().to_4x4()


# ---------------------------------------------------------------- objects
def link(ob, parent, location=(0, 0, 0)):
    bpy.context.scene.collection.objects.link(ob)
    ob.parent = parent
    ob.location = location
    return ob


def finish(bm, name, parent, location=(0, 0, 0)):
    mesh = bpy.data.meshes.new(name)
    used = sorted({f.material_index for f in bm.faces})
    for f in bm.faces:
        f.material_index = used.index(f.material_index)
    bm.to_mesh(mesh)
    bm.free()
    for u in used:
        mesh.materials.append(MATS[u])
    return link(bpy.data.objects.new(name, mesh), parent, location)


def empty(name, parent, location=(0, 0, 0), turn=0.0, size=.5):
    """turn is the heading in degrees about Z; at 0 the empty's forward is -Y."""
    ob = bpy.data.objects.new(name, None)
    ob.empty_display_size, ob.empty_display_type = size, "ARROWS"
    link(ob, parent, location)
    ob.rotation_euler = (0, 0, math.radians(turn))
    return ob


def nozzle_empty(name, parent, at, exhaust):
    """Marks a nozzle exit; the empty's -Y axis points along the exhaust."""
    ob = empty(name, parent, at)
    ob.rotation_euler = Vector(exhaust).to_track_quat("-Y", "Z").to_euler()
    return ob


def nnls(A, b):
    """Lawson-Hanson non-negative least squares. Returns the residual."""
    import numpy as np
    n = A.shape[1]
    x, used = np.zeros(n), np.zeros(n, bool)
    for _ in range(6 * n):
        w = A.T @ (b - A @ x)
        w[used] = -1
        if used.all() or w.max() < 1e-9:
            break
        used[w.argmax()] = True
        while True:
            z = np.zeros(n)
            z[used] = np.linalg.lstsq(A[:, used], b, rcond=None)[0]
            if z[used].min() > 0:
                break
            bad = used & (z <= 0)
            step = min(x[bad] / (x[bad] - z[bad] + 1e-15))
            x = x + step * (z - x)
            used &= x > 1e-10
            if not used.any():
                break
        x = z if used.any() else np.zeros(n)
    return float(np.linalg.norm(A @ x - b))


def check_propulsion(root, arm):
    """Proves the marked nozzles can push and turn the vessel both ways on every axis, pure in each case."""
    import numpy as np
    bpy.context.view_layer.update()
    cols = {"RCS": [], "Main": []}
    for ob in root.children_recursive:
        kind = ob.name.split("_")[0]
        if ob.type == "EMPTY" and kind in cols:
            push = ob.matrix_world.to_3x3().normalized() @ Vector((0, 1, 0))     # thrust opposes the exhaust
            cols[kind].append([*push, *((ob.matrix_world.translation - root.matrix_world.translation).cross(push) / arm)])
    for label, use in (("RCS alone", cols["RCS"]), ("RCS and Main", cols["RCS"] + cols["Main"])):
        A = np.array(use).T
        worst = max(nnls(A, s * np.eye(6)[i]) for i in range(6) for s in (1, -1))
        print(f"CHECK propulsion {label}: {A.shape[1]} nozzles, worst residual {worst:.1e}", "OK" if worst < 1e-6 else "FAIL")


def collider(name, parent, points, location=(0, 0, 0)):
    """Convex hull mesh for physics. Hidden in renders, exported with everything else."""
    bm = bmesh.new()
    for p in points:
        bm.verts.new(p)
    bmesh.ops.convex_hull(bm, input=bm.verts)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    ob = link(bpy.data.objects.new(name, mesh), parent, location)
    ob.hide_render = True
    ob.display_type = "WIRE"
    return ob


def hull_block(name, parent, points, *cuts):
    """Collider for part of a convex solid, trimmed to one side of each cut: point on the cut, direction to keep."""
    bm = bmesh.new()
    for q in points:
        bm.verts.new(q)
    bmesh.ops.convex_hull(bm, input=bm.verts)
    for co, keep in cuts:
        cut = bmesh.ops.bisect_plane(bm, geom=[*bm.verts, *bm.edges, *bm.faces], plane_co=co, plane_no=keep, clear_inner=True)
        bmesh.ops.contextual_create(bm, geom=[e for e in cut["geom_cut"] if isinstance(e, bmesh.types.BMEdge)])
    pts = [v.co.copy() for v in bm.verts]
    bm.free()
    return collider(name, parent, pts)


def box_points(center, size, m=None):
    m = m or Matrix()
    return [m @ (Vector(center) + Vector((sx * size[0] / 2, sy * size[1] / 2, sz * size[2] / 2)))
            for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)]


def is_helper(ob):
    return ob.name.startswith(("Collision_", "Trigger_"))


def visible_meshes(root):
    return [o for o in root.children_recursive if o.type == "MESH" and not is_helper(o)]


def smart_uv(ob, margin=.001):
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=margin)
    bpy.ops.object.mode_set(mode="OBJECT")


def unwrap(root):
    done = set()
    for ob in [o for o in root.children_recursive if o.type == "MESH"]:
        if ob.data.name not in done and not ob.data.uv_layers:
            done.add(ob.data.name)
            smart_uv(ob)


def triangles(root):
    total = 0
    for ob in visible_meshes(root):
        ob.data.calc_loop_triangles()
        total += len(ob.data.loop_triangles)
    return total


# ---------------------------------------------------------------- clips
def animate(ob, clip, path, keys):
    """Keys one channel and stores it on an NLA track; same-named tracks export as one clip."""
    home = getattr(ob, path).copy()
    for f, v in keys:
        setattr(ob, path, v)
        ob.keyframe_insert(path, frame=f)
    setattr(ob, path, home)
    ad = ob.animation_data
    act = ad.action
    act.name = f"{clip}_{ob.name}"
    for fc in act.fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = "BEZIER"
            kp.handle_left_type = kp.handle_right_type = "AUTO_CLAMPED"
    slot = ad.action_slot
    track = ad.nla_tracks.new()
    track.name = clip
    st = track.strips.new(clip, int(keys[0][0]), act)
    if st.action_slot is None:
        st.action_slot = slot
    ad.action = None


def only(*clips):
    """Leaves just the named clips playing in the viewport and renders."""
    for ob in bpy.context.scene.objects:
        if ob.animation_data:
            for tr in ob.animation_data.nla_tracks:
                tr.mute = tr.name not in clips
    nudge = bpy.data.objects.new("Nudge", None)       # Blender only rereads which tracks are muted when its relations are rebuilt
    bpy.context.scene.collection.objects.link(nudge)
    bpy.context.view_layer.update()
    bpy.data.objects.remove(nudge)
    bpy.context.scene.frame_set(bpy.context.scene.frame_current)


def export(path, root):
    scene = bpy.context.scene
    scene.frame_set(1)                            # every clip starts at rest on frame 1
    for ob in scene.objects:
        if ob.animation_data:
            for tr in ob.animation_data.nla_tracks:
                tr.mute = False
    bpy.ops.object.select_all(action="DESELECT")
    for ob in [root, *root.children_recursive]:
        ob.select_set(True)
    bpy.ops.export_scene.gltf(filepath=os.path.join(HERE, path), export_format="GLB", use_selection=True, export_apply=True,
                              export_animations=True, export_animation_mode="NLA_TRACKS")
    only()


def bring_in(path):
    """Imports one of our .glb files for a render or fit check and returns its root."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(HERE, path))
    new = [o for o in bpy.data.objects if o not in before]
    for o in new:
        if is_helper(o):
            o.hide_render = True
        if o.animation_data:
            o.animation_data.action = None
            for tr in o.animation_data.nla_tracks:
                tr.mute = True
    bpy.context.view_layer.update()
    root = next(o for o in new if o.parent is None)
    root.rotation_mode = "XYZ"
    return root


# ---------------------------------------------------------------- render staging, never exported
class Stage:
    def __init__(self, lens=60, bloom=.3):
        s = self.scene = bpy.context.scene
        world = bpy.data.worlds.new("Space")
        s.world = world
        world.use_nodes = True
        nt = world.node_tree
        coord, vor, ramp = (nt.nodes.new(k) for k in ("ShaderNodeTexCoord", "ShaderNodeTexVoronoi", "ShaderNodeValToRGB"))
        vor.inputs["Scale"].default_value = 120
        a, b = ramp.color_ramp.elements
        a.position, a.color = .025, (.9, .88, .85, 1)
        b.position, b.color = .065, (.005, .008, .018, 1)
        nt.links.new(coord.outputs["Generated"], vor.inputs["Vector"])
        nt.links.new(vor.outputs["Distance"], ramp.inputs["Fac"])
        nt.links.new(ramp.outputs["Color"], nt.nodes["Background"].inputs["Color"])
        self.key = self.sun("Key", 3.2, (1, .94, .86))
        self.rim = self.sun("Rim", 1.8, (.76, .85, 1))
        self.fill = self.sun("Fill", .35, (.95, .94, 1), 40)
        s.use_nodes = True
        ct = s.node_tree
        layers = next((n for n in ct.nodes if n.type == "R_LAYERS"), None) or ct.nodes.new("CompositorNodeRLayers")
        comp = next((n for n in ct.nodes if n.type == "COMPOSITE"), None) or ct.nodes.new("CompositorNodeComposite")
        glare = ct.nodes.new("CompositorNodeGlare")
        glare.glare_type = "BLOOM"
        for k, val in (("Threshold", 1.2), ("Strength", bloom), ("Size", .4)):
            if k in glare.inputs:
                glare.inputs[k].default_value = val
        ct.links.new(layers.outputs["Image"], glare.inputs["Image"])
        ct.links.new(glare.outputs["Image"], comp.inputs["Image"])
        self.cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
        self.cam.data.lens, self.cam.data.clip_end = lens, 6000
        s.collection.objects.link(self.cam)
        s.camera = self.cam
        s.render.engine = "BLENDER_EEVEE_NEXT"
        s.eevee.taa_render_samples = 48 if FINAL else 16
        s.eevee.use_raytracing = True
        s.view_settings.view_transform = "AgX"
        s.view_settings.look = "AgX - Medium High Contrast"
        s.render.resolution_x, s.render.resolution_y = (1600, 900) if FINAL else (800, 450)
        os.makedirs(os.path.join(HERE, "renders"), exist_ok=True)

    def studio(self, portrait=True):
        """Plain mid-gray sweep for people and their equipment."""
        s = self.scene
        big, small = ((900, 1200) if portrait else (1600, 900)), ((450, 600) if portrait else (800, 450))
        s.render.resolution_x, s.render.resolution_y = big if FINAL else small
        nt = s.world.node_tree
        bg = nt.nodes["Background"]
        for l in list(bg.inputs["Color"].links):
            nt.links.remove(l)
        bg.inputs["Color"].default_value = (.20, .20, .205, 1)
        bm = bmesh.new()
        prof = [(-14, 0)] + [(5 + 4 * math.sin(a), 4 - 4 * math.cos(a)) for a in (math.pi / 24 * i for i in range(13))] + [(9, 16)]
        rows = [[bm.verts.new((x, y, z)) for y, z in prof] for x in (-30, 30)]
        for i in range(len(prof) - 1):
            bm.faces.new((rows[0][i], rows[1][i], rows[1][i + 1], rows[0][i + 1])).smooth = True
        mesh = bpy.data.meshes.new("StudioFloor")
        bm.to_mesh(mesh)
        bm.free()
        mesh.materials.append(material("Studio gray", (.21, .21, .215), 0, .9))
        self.floor = link(bpy.data.objects.new("StudioFloor", mesh), None)
        self.fill.data.energy = 1.0

    def person(self, view, key, rim, points, turn=0.0):
        """Whole figure at about 85% of the picture height, floor swept round behind them."""
        self.floor.rotation_euler.z = math.atan2(view[1], view[0]) + math.pi / 2
        self.frame_up(view, key, rim, points, 0)
        c = sum(points, Vector()) / len(points)
        self.cam.location = c + (self.cam.location - c) / .87

    def sun(self, name, energy, color, angle=2):
        d = bpy.data.lights.new(name, "SUN")
        d.energy, d.color, d.angle = energy, color, math.radians(angle)
        return link(bpy.data.objects.new(name, d), None)

    def point(self, loc, energy, color=(1, .62, .36), size=1.0):
        d = bpy.data.lights.new("Glow", "POINT")
        d.energy, d.color, d.shadow_soft_size = energy, color, size
        return link(bpy.data.objects.new("Glow", d), None, loc)

    def light(self, key, rim, fill):
        for lamp, d in ((self.key, key), (self.rim, rim), (self.fill, fill)):
            lamp.rotation_euler = (-Vector(d)).to_track_quat("-Z", "Y").to_euler()

    def frame_up(self, view, key, rim, points, margin=.05, roll=None):
        self.cam.rotation_euler = roll or (-Vector(view)).to_track_quat("-Z", "Y").to_euler()
        bpy.context.view_layer.update()
        loc, _ = self.cam.camera_fit_coords(bpy.context.evaluated_depsgraph_get(), [c for v in points for c in v])
        back = self.cam.matrix_world.to_3x3() @ Vector((0, 0, 1))
        self.cam.location = loc + back * (loc - sum(points, Vector()) / len(points)).length * margin
        self.light(key, rim, view)

    def look_from(self, loc, target, lens=None):
        self.cam.location = loc
        self.cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        if lens:
            self.cam.data.lens = lens

    def shoot(self, name):
        self.scene.render.filepath = os.path.join(HERE, "renders", name + ".png")
        bpy.ops.render.render(write_still=True)


def corners(objects):
    deps = bpy.context.evaluated_depsgraph_get()
    return [o.evaluated_get(deps).matrix_world @ Vector(v) for o in objects for v in o.bound_box]


def wanted(name):
    """Script arguments such as  1 7 final  limit which renders or parts are made."""
    return not PICK or name.split("_")[0] in PICK or name in PICK
