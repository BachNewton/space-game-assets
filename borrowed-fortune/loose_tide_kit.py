"""Shared parts kit of the Loose Tide: materials, mesh helpers, standard hardware, clips, docking data, lighting.

The build_*.py scripts beside this file import it. Units are metres, bow along -Y, +X port, +Z up.
"""
import math
import os
import random

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
V = Vector
rng = random.Random(23)
MATS = []
offset, pivots = {}, {}                          # per root: layout shift; per moving part: pivot in layout space
TURQ, PALE, CORAL, MUST, METAL, DARK, WARM, CYAN, RED, GREEN, WHITE = range(11)
RUST = GLASS = DARK                              # worn primer and unlit glass share the dark steel material


def start(last_frame):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.fps = 30
    scene.frame_start, scene.frame_end = 1, last_frame
    for args in (("Faded turquoise paint", (.075, .33, .32), .25, .50),
                 ("Weathered hull grey", (.36, .375, .355), .30, .50),
                 ("Faded coral paint", (.60, .175, .125), .22, .50),
                 ("Faded mustard paint", (.58, .33, .055), .22, .50),
                 ("Bare metal", (.44, .43, .41), .92, .36),
                 ("Dark steel", (.036, .040, .044), .45, .42),
                 ("Cabin light", (1.0, .64, .32), 0, .5, 1.5),
                 ("Cyan field light", (.005, .50, .95), 0, .5, 2.5),
                 ("Port running light", (1.0, .03, .02), 0, .5, 3.0),
                 ("Starboard running light", (.02, 1.0, .10), 0, .5, 3.0),
                 ("Stern running light", (1.0, 1.0, 1.0), 0, .5, 3.0)):
        MATS.append(material(*args))
    return scene


def material(name, color, metallic=0.0, rough=.5, glow=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Metallic"].default_value = metallic
    b.inputs["Roughness"].default_value = rough
    if glow:
        b.inputs["Emission Color"].default_value = (*color, 1)
        b.inputs["Emission Strength"].default_value = glow
    return m


# ---------------------------------------------------------------- energy: cyan light carried by an embedded texture
def noise(size, scale, seed, stretch=1.0):
    """Seamless square noise in -1..1. stretch > 1 draws the features out along the image's X."""
    f = np.fft.fftfreq(size) * size
    fx, fy = np.meshgrid(f * stretch, f)
    amp = 1 / (1 + (np.hypot(fx, fy) / scale) ** 2) ** 1.5
    amp[0, 0] = 0
    n = np.fft.ifft2(amp * np.exp(2j * math.pi * np.random.default_rng(seed).random((size, size)))).real
    return np.clip(n / (2.5 * n.std()), -1, 1)


def energy(name, alpha, glow):
    """Material whose colour and opacity both follow alpha, an array in 0..1. Plain alpha, so it survives glTF."""
    a = np.clip(alpha, 0, 1).astype(np.float32)
    px = np.empty((*a.shape, 4), np.float32)
    for c, (low, high) in enumerate(((.0, .55), (.62, 1.0), (.80, .95))):
        px[..., c] = low + (high - low) * a ** 1.3
    px[..., 3] = a
    img = bpy.data.images.new(name.replace(" ", "_"), a.shape[1], a.shape[0], alpha=True)
    img.pixels.foreach_set(px.ravel())
    img.file_format = "PNG"
    img.pack()
    m = material(name, (0, 0, 0), 0, .6, glow)
    nt, b = m.node_tree, m.node_tree.nodes["Principled BSDF"]
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    for a_, b_ in (("Color", "Base Color"), ("Color", "Emission Color"), ("Alpha", "Alpha")):
        nt.links.new(tex.outputs[a_], b.inputs[b_])
    m.surface_render_method = "BLENDED"
    m.use_backface_culling = False
    return m


def sheet(name, parent, rows, mat, closed=False, pivot=None):
    """Grid of points as one smooth surface with ready UVs, 0..1 both ways: U along the rows, V across them."""
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    vs = [[bm.verts.new(p) for p in row] for row in rows]
    n, m = len(rows) - 1, len(rows[0]) - (0 if closed else 1)
    for i in range(n):
        for k in range(m):
            j = (k + 1) % len(rows[0])
            f = bm.faces.new((vs[i][k], vs[i][j], vs[i + 1][j], vs[i + 1][k]))
            f.smooth = True
            for loop, (a, b) in zip(f.loops, ((i, k), (i, k + 1), (i + 1, k + 1), (i + 1, k))):
                loop[uv].uv = (a / n, b / m)
    ob = finish(bm, name, parent, pivot, mats=[mat])
    ob["ready_uv"] = 1
    return ob


def field_texture(name="Bay field"):
    """Air-holding force field: almost clear in the middle, brighter ripples towards its edges."""
    e = np.abs(np.linspace(-1, 1, 256))
    edge = np.maximum.outer(e, e)
    rip = np.abs(noise(256, 9, 5, .5))
    return energy(name, .03 + .035 * np.clip(1 - rip * 7, 0, 1) + .42 * np.clip((edge - .80) / .20, 0, 1) ** 2.4, 1.3)


# ---------------------------------------------------------------- frames
def T(x, y=0, z=0):
    return Matrix.Translation((x, y, z))


def basis(o, x, y, z):
    m = Matrix((V(x), V(y), V(z))).transposed().to_4x4()
    m.translation = V(o)
    return m


def facing(o, n, up=(0, 0, 1)):
    """Frame on a surface: local X across, Y up, Z out along the normal."""
    n, up = V(n).normalized(), V(up)
    x = up.cross(n).normalized()
    return basis(o, x, n.cross(x), n)


def aft_frame(x, y, z):
    return basis((x, y, z), (1, 0, 0), (0, 0, -1), (0, 1, 0))        # local Z runs aft, local -Y is up


# ---------------------------------------------------------------- primitives
def quadset(bm, verts, faces, mat, smooth=False):
    vs = [bm.verts.new(v) for v in verts]
    for f in faces:
        face = bm.faces.new([vs[i] for i in f])
        face.material_index = mat
        face.smooth = smooth


BOXF = ((3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7))


def box(bm, M, size, mat):
    a, b, c = (s / 2 for s in size)
    quadset(bm, [M @ V(p) for p in ((-a, -b, -c), (a, -b, -c), (a, b, -c), (-a, b, -c),
                                    (-a, -b, c), (a, -b, c), (a, b, c), (-a, b, c))], BOXF, mat)


SIGNS = [(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]


def cbox(bm, M, size, mat, ch=.08):
    """Box with every edge chamfered: 44 triangles. ch 0 gives a plain box of 12."""
    if not ch:
        return box(bm, M, size, mat)
    h = [s / 2 for s in size]
    ch = min(ch, min(h) * .6)
    idx, verts = {}, []
    for s in SIGNS:
        for ax in range(3):
            idx[(s, ax)] = len(verts)
            verts.append(M @ V([s[k] * (h[k] - (0 if k == ax else ch)) for k in range(3)]))
    faces = []
    for ax in range(3):
        u, w = (ax + 1) % 3, (ax + 2) % 3

        def corner(d, a, b):
            s = [0, 0, 0]
            s[ax], s[u], s[w] = d, a, b
            return tuple(s)
        for sg in (-1, 1):
            faces.append([idx[(corner(sg, a, b), ax)] for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))][::sg])
        for a in (-1, 1):                       # edges running along ax
            for b in (-1, 1):
                q = [idx[(corner(-1, a, b), u)], idx[(corner(1, a, b), u)],
                     idx[(corner(1, a, b), w)], idx[(corner(-1, a, b), w)]]
                faces.append(q if a * b < 0 else q[::-1])
    for s in SIGNS:
        faces.append([idx[(s, k)] for k in range(3)][::s[0] * s[1] * s[2]])
    quadset(bm, verts, faces, mat)


def span(bm, lo, hi, mat, ch=.08, M=None):
    """Chamfered box between two corners."""
    lo, hi = V([min(a, b) for a, b in zip(lo, hi)]), V([max(a, b) for a, b in zip(lo, hi)])
    cbox(bm, (M or Matrix()) @ Matrix.Translation((lo + hi) / 2), hi - lo, mat, ch)


def bar(bm, p, q, w, mat, h=None):
    p, q = V(p), V(q)
    d = (q - p).normalized()
    up = V((0, 0, 1)) if abs(d.z) < .95 else V((0, 1, 0))
    x = d.cross(up).normalized()
    box(bm, basis((p + q) / 2, x, d, x.cross(d)), (w, (q - p).length, h or w), mat)


def tube(bm, pts, r, mat, seg=8, bend=.6):
    """Pipe through a polyline with rounded corners and capped ends."""
    pts = [V(p) for p in pts]
    path = [pts[0]]
    for a, b, c in zip(pts, pts[1:], pts[2:]):
        k = min(bend, (a - b).length * .48, (c - b).length * .48)
        s, e = b + (a - b).normalized() * k, b + (c - b).normalized() * k
        path += [s.lerp(b, u).lerp(b.lerp(e, u), u) for u in (0, .25, .5, .75, 1)]
    path.append(pts[-1])
    tans = [(path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized() for i in range(len(path))]
    n = tans[0].orthogonal().normalized()
    rings = []
    for p, t in zip(path, tans):
        n = (n - t * n.dot(t)).normalized()
        b = t.cross(n)
        rings.append([bm.verts.new(p + (n * math.cos(a) + b * math.sin(a)) * r)
                      for a in (2 * math.pi * k / seg for k in range(seg))])
    for a, b in zip(rings, rings[1:]):
        for k in range(seg):
            f = bm.faces.new((a[k], a[(k + 1) % seg], b[(k + 1) % seg], b[k]))
            f.material_index, f.smooth = mat, True
    bm.faces.new(rings[0][::-1]).material_index = mat
    bm.faces.new(rings[-1]).material_index = mat


def lathe(bm, M, prof, mats, seg=20, smooth=True):
    """Solid of revolution about local Z; prof is (z, radius), one material per band."""
    rings = [[bm.verts.new(M @ V((r * math.cos(a), r * math.sin(a), z)))
              for a in (2 * math.pi * k / seg for k in range(seg))] for z, r in prof]
    for i, (a, b) in enumerate(zip(rings, rings[1:])):
        for k in range(seg):
            f = bm.faces.new((a[k], a[(k + 1) % seg], b[(k + 1) % seg], b[k]))
            f.material_index, f.smooth = mats[i % len(mats)], smooth
    if V(prof[0]) == V(prof[-1]):                # a profile that closes on itself is a ring: join it up, no end discs
        bmesh.ops.remove_doubles(bm, verts=rings[0] + rings[-1], dist=1e-5)
        return
    bm.faces.new(rings[0][::-1]).material_index = mats[0]
    bm.faces.new(rings[-1]).material_index = mats[-1]


def sector(bm, M, r0, r1, a0, a1, z0, z1, mat, steps=3, ch=0.0):
    """Block cut from a ring about local Z: radii r0..r1, angles a0..a1 (radians), height z0..z1."""
    prof = [(r0, z0), (r1 - ch, z0), (r1, z0 + ch), (r1, z1 - ch), (r1 - ch, z1), (r0, z1)] if ch else \
        [(r0, z0), (r1, z0), (r1, z1), (r0, z1)]
    loops = [[bm.verts.new(M @ V((r * math.cos(a), r * math.sin(a), z))) for r, z in prof]
             for a in (a0 + (a1 - a0) * i / steps for i in range(steps + 1))]
    n = len(prof)
    for a, b in zip(loops, loops[1:]):
        for k in range(n):
            bm.faces.new((a[k], a[(k + 1) % n], b[(k + 1) % n], b[k])).material_index = mat
    bm.faces.new(loops[0][::-1]).material_index = mat
    bm.faces.new(loops[-1]).material_index = mat


def cutrect(w, h, c):
    """Counter-clockwise rectangle with cut corners (one cut, or four from lower left)."""
    c = (c,) * 4 if isinstance(c, (int, float)) else c
    w, h = w / 2, h / 2
    return [(-w, -h + c[0]), (-w + c[0], -h), (w - c[1], -h), (w, -h + c[1]),
            (w, h - c[2]), (w - c[2], h), (-w + c[3], h), (-w, h - c[3])]


def loft(bm, M, levels, mats):
    """Closed loft through (z, polygon) levels; one material per band, then the two caps."""
    rings = [[bm.verts.new(M @ V((x, y, z))) for x, y in poly] for z, poly in levels]
    n = len(rings[0])
    for i, (a, b) in enumerate(zip(rings, rings[1:])):
        for k in range(n):
            bm.faces.new((a[k], a[(k + 1) % n], b[(k + 1) % n], b[k])).material_index = mats[i]
    bm.faces.new(rings[0][::-1]).material_index = mats[-2]
    bm.faces.new(rings[-1]).material_index = mats[-1]


# ---------------------------------------------------------------- plating and fittings
def plate(bm, M, x, y, w, h, mat, lift=.10, ch=.035):
    cbox(bm, M @ T(x, y, lift / 2 - .02), (w, h, lift + .04), mat, ch)


def patch(bm, M, x, y, w, h, mat, lift=.17):
    """Riveted repair plate."""
    plate(bm, M, x, y, w, h, mat, lift)
    for sx in (-1, 1):
        for sy in (-1, 1):
            box(bm, M @ T(x + sx * (w / 2 - .14), y + sy * (h / 2 - .14), lift + .02), (.09, .09, .06), DARK)


def paint(main, alt, odd=(METAL, RUST), pa=.13, po=.05):
    def pick(*_):
        r = rng.random()
        return main if r > pa + po else alt if r > po else rng.choice(odd)
    return pick


def plated(bm, M, poly, length, pitch, rows, pal, skip=(), core=DARK, caps=(), gap=.07):
    """Dark prism clad in separate plates, so the seams are real gaps. rows are breaks along local Z."""
    n = len(poly)
    flip = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(poly, poly[1:] + poly[:1])) < 0
    if flip:
        poly = poly[::-1]
    loft(bm, M, [(0, poly), (length, poly)], [core, core, core])
    for i, (a, b) in enumerate(zip(poly, poly[1:] + poly[:1])):
        edge = (n - 2 - i) % n if flip else i                        # edge number in the caller's order
        if edge in skip:
            continue
        a, b = V((*a, 0)), V((*b, 0))
        d = b - a
        W = d.length
        d.normalize()
        F = M @ basis(a, d, (0, 0, 1), (d.y, -d.x, 0))
        cols = max(1, round(W / pitch))
        for c in range(cols):
            for r, (z0, z1) in enumerate(zip(rows, rows[1:])):
                plate(bm, F, (c + .5) * W / cols, (z0 + z1) / 2, W / cols - gap, z1 - z0 - gap, pal(edge, c, r))
    cx, cy = sum(p[0] for p in poly) / n, sum(p[1] for p in poly) / n
    for end, mat in caps:
        small = [(cx + (x - cx) * .965, cy + (y - cy) * .965) for x, y in poly]
        z = (length - .02, length + .10) if end else (-.10, .02)
        loft(bm, M, [(z[0], small), (z[1], small)], [mat] * 3)


def window(bm, M, x, y, w=.5, h=.9, lit=None, lift=.06):
    """Small thick pane sunk inside a raised steel frame."""
    lit = rng.random() < .68 if lit is None else lit
    F = M @ T(x, y, lift)
    for s in (-1, 1):
        box(bm, F @ T(s * (w / 2 + .05), 0, 0), (.10, h + .2, .24), METAL)
        box(bm, F @ T(0, s * (h / 2 + .05), 0), (w, .10, .24), METAL)
    box(bm, F @ T(0, 0, -.03), (w, h, .16), WARM if lit else GLASS)


def grab(bm, M, a, b, off=.22):
    """EVA handrail standing off a surface."""
    a, b = V((*a, 0)), V((*b, 0))
    n = max(1, round((b - a).length / 1.6))
    bar(bm, M @ (a + V((0, 0, off))), M @ (b + V((0, 0, off))), .055, MUST)
    for i in range(n + 1):
        p = a.lerp(b, i / n * .94 + .03)
        bar(bm, M @ p, M @ (p + V((0, 0, off))), .05, MUST)


def hatch(bm, M, x, y, mat, w=1.05, h=2.0, lift=.10, rails=True):
    """Airlock door 2 m tall with a port, a lever and grab rails; y is its sill."""
    P = M @ T(x, y + h / 2, lift)
    cbox(bm, P, (w + .3, h + .3, .18), DARK, .05)
    cbox(bm, P @ T(0, 0, .08), (w, h, .14), mat, .05)
    box(bm, P @ T(0, h * .24, .14), (.30, .30, .08), WARM)
    box(bm, P @ T(w * .32, -.08, .18), (.09, .36, .08), METAL)
    if rails:
        for s in (-1, 1):
            grab(bm, P, (s * (w / 2 + .32), -.6), (s * (w / 2 + .32), .6))


def ladder(bm, M, x, y0, y1, lift=.32):
    for s in (-1, 1):
        bar(bm, M @ V((x + s * .25, y0, lift)), M @ V((x + s * .25, y1, lift)), .07, MUST)
        for y in (y0 + .15, y1 - .15):
            bar(bm, M @ V((x + s * .25, y, 0)), M @ V((x + s * .25, y, lift)), .07, MUST)
    for i in range(int((y1 - y0) / .35)):
        y = y0 + .2 + i * .35
        bar(bm, M @ V((x - .25, y, lift)), M @ V((x + .25, y, lift)), .05, MUST)


def clutter(bm, M, w, h, n, mats=(METAL, DARK, RUST), top=.6, smin=.35, smax=1.1):
    """Service boxes on a rectangle, none overlapping."""
    done = []
    for _ in range(n * 8):
        a, b = rng.uniform(smin, smax), rng.uniform(smin, smax)
        x, y = rng.uniform(-w / 2 + a / 2, w / 2 - a / 2), rng.uniform(-h / 2 + b / 2, h / 2 - b / 2)
        if any(abs(x - q[0]) < (a + q[2]) / 2 + .1 and abs(y - q[1]) < (b + q[3]) / 2 + .1 for q in done):
            continue
        done.append((x, y, a, b))
        t = rng.uniform(.25, 1) * top
        cbox(bm, M @ T(x, y, t / 2 + .03), (a, b, t + .1), rng.choice(mats), .05)
        if len(done) >= n:
            break


def truss(bm, M, L, a0, a1, bays, w, wd, mat, matd):
    """Box girder along local Y, tapering from section a0 to a1 (width, height)."""
    def c(t, sx, sz):
        return M @ V((sx * (a0[0] + (a1[0] - a0[0]) * t) / 2, L * t, sz * (a0[1] + (a1[1] - a0[1]) * t) / 2))
    ring = ((-1, -1), (1, -1), (1, 1), (-1, 1))
    for s in ring:
        bar(bm, c(0, *s), c(1, *s), w, mat)
    for i in range(bays + 1):
        for s, e in zip(ring, ring[1:] + ring[:1]):
            bar(bm, c(i / bays, *s), c(i / bays, *e), wd, matd)
            if i < bays:
                p, q = (s, e) if i % 2 else (e, s)
                bar(bm, c(i / bays, *p), c((i + 1) / bays, *q), wd * .8, matd)


def tank(bm, M, r, L, mat, bands=2, seg=24, band=METAL):
    """Pressure tank with domed ends along local Z, starting at the origin."""
    dome = [(r * .55 * (1 - math.cos(t)), r * math.sin(t)) for t in (.22, .6, .95, 1.25, math.pi / 2)]
    prof = dome + [(L - a, b) for a, b in reversed(dome)]
    lathe(bm, M, prof, [mat] * (len(prof) - 1), seg)
    for i in range(bands):
        z0 = L * (i + .5) / bands
        lathe(bm, M, [(z0 - .13, r + .045), (z0 + .13, r + .045)], [band], seg)
    for s in (0, 1):
        lathe(bm, M, [(L * s - .12, r * .22), (L * s + .12, r * .22)], [DARK], 10)


def thrusters(bm, M, s=1.0, dirs=((1, 0), (-1, 0), (0, 1), (0, -1)), log=None):
    """Attitude thruster cluster: a housing with one bell per direction in the mounting plane; (0, 0) fires straight
    out. Bells lean away from the hull. log collects (position, exhaust direction)."""
    cbox(bm, M @ T(0, 0, .06 * s), (.95 * s, .95 * s, .16 * s), METAL, .03)
    cbox(bm, M @ T(0, 0, .32 * s), (.56 * s, .56 * s, .44 * s), DARK, .06)
    for dx, dy in dirs:
        d = V((dx, dy, .38 if dx or dy else 1)).normalized()
        o = V((dx * .26 * s, dy * .26 * s, (.34 if dx or dy else .50) * s))
        N = M @ facing(o, d, (0, 0, 1) if dx or dy else (0, 1, 0))
        lathe(bm, N, [(0, .07 * s), (.26 * s, .15 * s), (.26 * s, .11 * s), (.12 * s, .05 * s)], [METAL, METAL, DARK], 10)
        if log is not None:
            log.append((N @ V((0, 0, .26 * s)), (N.to_3x3() @ V((0, 0, 1))).normalized()))


def radiator(bm, M, w, h, mat=PALE):
    """Flush armoured radiator: a framed recess with slats across it."""
    box(bm, M @ T(0, 0, .02), (w, h, .06), DARK)
    for s in (-1, 1):
        cbox(bm, M @ T(s * w / 2, 0, .06), (.16, h + .16, .20), METAL, .03)
        cbox(bm, M @ T(0, s * h / 2, .06), (w, .16, .20), METAL, .03)
    n = max(3, round(h / .34))
    for i in range(n):
        y = -h / 2 + (i + .5) * h / n
        box(bm, M @ T(0, y, .09) @ Matrix.Rotation(.5, 4, "X"), (w - .16, h / n * .72, .04), mat)


def shield_node(bm, M, r=.5):
    """Domed shield projector in an armoured ring."""
    lathe(bm, M, [(-.1, r * 1.3), (.10, r * 1.25), (.16, r * 1.05), (.08, r * .9), (.08, r * .6), (.26, r * .5), (.30, r * .15)],
          [METAL, METAL, DARK, CYAN, METAL, METAL], 12)


def collar(bm, M, depth=.5):
    """Standard docking collar: 2.4 m across, 1.6 m clear, 12 bolts. Local Z points out; the mating face is at 0."""
    lathe(bm, M, [(-depth, 1.32), (-.18, 1.32), (-.18, 1.2), (0, 1.2), (0, .8), (-.34, .8)], [PALE, METAL, METAL, METAL, DARK], 28)
    for k in range(12):
        a = 2 * math.pi * k / 12
        lathe(bm, M @ T(math.cos(a), math.sin(a), 0), [(-.02, .075), (.035, .075)], [DARK], 6)
    lathe(bm, M @ T(0, 0, -.36), [(0, .78), (.06, .74), (.06, .3), (.10, .26)], [CORAL, CORAL, METAL], 20)
    box(bm, M @ T(0, .52, -.28), (.34, .16, .05), WARM)


def running_light(bm, M, mat):
    lathe(bm, M, [(-.05, .20), (.06, .18), (.06, .15), (.18, .11), (.22, .04)], [METAL, METAL, mat, mat], 12)


def work_light(bm, p, d, mast=None, w=.7, lamps=None):
    """Flood lamp in a shrouded housing, aimed along d."""
    p, d = V(p), V(d).normalized()
    if mast:
        bar(bm, mast, p, .12, METAL)
    F = facing(p, d) if abs(d.z) < .95 else facing(p, d, (0, 1, 0))
    cbox(bm, F, (w, w * .6, .34), DARK, .05)
    box(bm, F @ T(0, 0, .15), (w * .82, w * .42, .08), WARM)
    if lamps is not None:
        lamps.append((p + d * .5, d))


def corrugated(bm, M, W, H, mat, pitch=.95, depth=.10):
    n = max(2, round(W / pitch))
    p = W / n
    pts = []
    for i in range(n):
        x = -W / 2 + i * p
        pts += [(x, 0), (x + .34 * p, 0), (x + .5 * p, depth), (x + .84 * p, depth)]
    pts += [(W / 2, 0), (W / 2, -.12), (-W / 2, -.12)]
    vs = [[bm.verts.new(M @ V((x, y, z))) for x, z in pts] for y in (-H / 2, H / 2)]
    for k in range(len(pts)):
        j = (k + 1) % len(pts)
        bm.faces.new((vs[0][k], vs[0][j], vs[1][j], vs[1][k])).material_index = mat
    bm.faces.new(vs[0]).material_index = mat
    bm.faces.new(vs[1][::-1]).material_index = mat


CW = CH = 3.8                                    # standard container section


def container(bm, M, L, mat, kind="dry", fm=None):
    """Standard frame with corner castings, centred on M and lying along Y, so any type clamps or stacks."""
    fm = mat if fm is None else fm
    w, l, h = CW / 2 - .15, L / 2 - .15, CH / 2 - .15
    for sx in (-1, 1):
        for sy in (-1, 1):
            box(bm, M @ T(sx * w, sy * l), (.3, .3, CH), fm)
            for sz in (-1, 1):
                cbox(bm, M @ T(sx * (w - .02), sy * (l - .02), sz * (h + .02)), (.40, .40, .34), METAL, .04)
            box(bm, M @ T(sx * w, sy * l, -CH / 2 - .1), (.24, .24, .24), DARK)
        for sz in (-1, 1):
            box(bm, M @ T(sx * w, 0, sz * h), (.26, L - .3, .26), fm)
    for sy in (-1, 1):
        for sz in (-1, 1):
            box(bm, M @ T(0, sy * l, sz * h), (CW - .3, .26, .26), fm)
    iw, il, ih = CW - .56, L - .56, CH - .52
    if kind != "tank":
        box(bm, M @ T(0, 0, -h), (iw + .1, il + .1, .16), PALE if mat == METAL else mat)      # painted floor: dark ones read as solar panels
    if kind in ("dry", "workshop"):
        corrugated(bm, M @ facing((0, 0, CH / 2 - .16), (0, 0, 1), (1, 0, 0)), il, iw, mat)
        for s in (-1, 1):
            corrugated(bm, M @ facing((s * (CW / 2 - .16), 0, 0), (s, 0, 0)), il, ih, mat)
            E = M @ facing((0, s * (L / 2 - .16), 0), (0, s, 0))
            box(bm, E @ T(0, 0, -.06), (iw, ih, .1), DARK)
            for d in (-1, 1):                                        # double doors with lock bars
                cbox(bm, E @ T(d * iw / 4, 0, .02), (iw / 2 - .08, ih - .08, .12), mat, .03)
                for b in (.14, .36):
                    bar(bm, E @ V((d * iw * b, -ih / 2 + .1, .13)), E @ V((d * iw * b, ih / 2 - .1, .13)), .07, METAL)
                    box(bm, E @ T(d * iw * b, -.3, .16), (.3, .1, .1), METAL)
    if kind == "tank":
        r = CH / 2 - .34
        tank(bm, M @ aft_frame(0, -L / 2 + .4, 0), r, L - .8, mat, 2)
        for y in (-L * .2, L * .2):
            for sx in (-1, 1):
                bar(bm, M @ V((sx * w, y, -h)), M @ V((sx * r * .6, y, -r * .78)), .2, fm)
    if kind == "rack":
        for s in (-1, 1):
            for a, b in ((-1, 1), (1, -1)):
                bar(bm, M @ V((s * w, a * l, -h)), M @ V((s * w, b * l, h)), .12, fm)
        y = -il / 2 + .1
        while y < il / 2 - 1.0:                                      # crates bolted to the deck
            s = min(rng.uniform(1.1, 1.7), il / 2 - y)
            for sx in (-1, 1):
                t = rng.uniform(.9, 2.3)
                c = M @ T(sx * .78, y + s / 2, -CH / 2 + .24 + t / 2)
                cbox(bm, c, (1.4, s - .12, t), rng.choice((CORAL, TURQ, RUST, METAL, PALE)), .08)
                cbox(bm, c, (1.46, .14, t + .06), DARK, .02)
            y += s
    if kind == "workshop":                                           # pressurised module with its own airlock
        for s in (-1, 1):
            F = M @ facing((s * (CW / 2 - .05), 0, 0), (s, 0, 0))
            hatch(bm, F, -1.5, -CH / 2 + .35, MUST, .95, 2.0, .02)
            for x in (.3, 1.5):
                window(bm, F, x, .2, .6, .6, None, .02)
        cbox(bm, M @ T(.7, -1.4, CH / 2 + .3), (1.2, 1.0, .75), METAL)
        cbox(bm, M @ T(-.7, 1.2, CH / 2 + .2), (1.4, 1.8, .55), DARK)


def catmull(p0, p1, p2, p3, u):
    return [.5 * (2 * b + (c - a) * u + (2 * a - 5 * b + 4 * c - d) * u * u + (3 * b - a - 3 * c + d) * u ** 3)
            for a, b, c, d in zip(p0, p1, p2, p3)]


class Hull:
    """Curved hull lofted along Y. stations: (y, x0, x1, z0, z1) bounding boxes; section: (u, v) points in -1..1."""

    def __init__(self, stations, section):
        self.st, self.sec = stations, section

    def extent(self, y):
        st = self.st
        i = 0
        while i < len(st) - 2 and y > st[i + 1][0]:
            i += 1

        def at(k):
            return st[min(max(k, 0), len(st) - 1)][1:]
        u = min(max((y - st[i][0]) / (st[i + 1][0] - st[i][0]), 0), 1)
        if at(i) == at(i + 1):                   # straight runs stay straight
            return list(at(i))
        return catmull(at(i - 1), at(i), at(i + 1), at(i + 2), u)

    def point(self, y, u, v, scale=1.0):
        x0, x1, z0, z1 = self.extent(y)
        return V(((x0 + x1) / 2 + u * (x1 - x0) / 2 * scale, y, (z0 + z1) / 2 + v * (z1 - z0) / 2 * scale))

    def ring(self, y, scale=1.0):
        return [self.point(y, u, v, scale) for u, v in self.sec]

    def frame(self, y, k, t=.5):
        """Surface frame on section edge k at fraction t: X along the hull, Y up the section, Z outward."""
        (u0, v0), (u1, v1) = self.sec[k], self.sec[(k + 1) % len(self.sec)]
        u, v = u0 + (u1 - u0) * t, v0 + (v1 - v0) * t
        along = (self.point(y + .1, u, v) - self.point(y - .1, u, v)).normalized()
        across = (self.point(y, u1, v1) - self.point(y, u0, v0)).normalized()
        n = along.cross(across).normalized()
        x0, x1, z0, z1 = self.extent(y)
        p = self.point(y, u, v)
        if n.dot(p - V(((x0 + x1) / 2, y, (z0 + z1) / 2))) < 0:
            n.negate()
        up = across if across.z >= 0 else -across
        return basis(p, up.cross(n).normalized(), up, n)

    def side(self, y, z, sign=1):
        """Surface frame where the port (+1) or starboard (-1) flank passes height z."""
        x0, x1, z0, z1 = self.extent(y)
        v = (z - (z0 + z1) / 2) / ((z1 - z0) / 2)
        best = None
        for k, (a, b) in enumerate(zip(self.sec, self.sec[1:] + self.sec[:1])):
            if min(a[1], b[1]) <= v <= max(a[1], b[1]) and a[1] != b[1]:
                t = (v - a[1]) / (b[1] - a[1])
                u = (a[0] + (b[0] - a[0]) * t) * sign
                if best is None or u > best[0]:
                    best = (u, k, t)
        return self.frame(y, best[1], best[2])

    def skin(self, bm, y0, y1, step, seams, mat, loop=None, groove=.985, caps=(DARK, DARK)):
        """Closed skin between y0 and y1 with recessed seams. mat(y, k) picks the paint; loop(y, scale) may replace the
        whole ring, as for a panel cut out of the hull."""
        loop = loop or self.ring
        n = max(1, round((y1 - y0) / step))
        stops = {round(y0 + (y1 - y0) * i / n, 3): 1.0 for i in range(n + 1)}
        for s in seams:
            if y0 + .2 < s < y1 - .2:
                stops = {y: c for y, c in stops.items() if abs(y - s) > .12 or y in (min(stops), max(stops))}
                stops.update({s - .05: 1.0, s - .03: groove, s + .03: groove, s + .05: 1.0})
        ys = sorted(stops)
        rings = [[bm.verts.new(p) for p in loop(y, stops[y])] for y in ys]
        N = len(rings[0])
        for i, (a, b) in enumerate(zip(rings, rings[1:])):
            y = (ys[i] + ys[i + 1]) / 2
            dark = stops[ys[i]] < 1 or stops[ys[i + 1]] < 1
            for k in range(N):
                f = bm.faces.new((a[k], a[(k + 1) % N], b[(k + 1) % N], b[k]))
                f.material_index, f.smooth = DARK if dark else mat(y, k), True
        bm.faces.new(rings[0][::-1]).material_index = caps[0]
        bm.faces.new(rings[-1]).material_index = caps[1]


# ---------------------------------------------------------------- objects
def link(ob, parent):
    bpy.context.collection.objects.link(ob)
    ob.parent = parent
    return ob


def new_root(name, shift=(0, 0, 0)):
    ob = link(bpy.data.objects.new(name, None), None)
    ob.empty_display_size = 3
    offset[ob] = V(shift)
    return ob


def place(ob, parent, pivot):
    if parent in pivots:
        ob.location = V(pivot) - pivots[parent]
    else:
        ob.location = V(pivot) + offset[parent]


def finish(bm, name, parent, pivot=None, warp=None, mats=None):
    """Turns bm into a named part. Static parts sit at their root's origin, moving parts on their own pivot.
    warp is an optional function applied to every vertex position first."""
    if warp:
        for v in bm.verts:
            v.co = warp(v.co)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    base = V(pivot) if pivot is not None else pivots[parent] if parent in pivots else -offset[parent]
    bmesh.ops.translate(bm, verts=bm.verts, vec=-base)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    mesh.set_sharp_from_angle(angle=math.radians(33))
    for m in mats or MATS:
        mesh.materials.append(m)
    ob = link(bpy.data.objects.new(name, mesh), parent)
    if pivot is not None:
        place(ob, parent, pivot)
        pivots[ob] = V(pivot)
    return ob


def carve(ob, M, size, mat):
    """Cuts a box-shaped chamber, given in layout space, out of a finished closed part. The new faces take mat."""
    bm = bmesh.new()
    box(bm, M, size, mat)
    rt = ob
    while rt not in offset:
        rt = rt.parent
    tool = finish(bm, "carver", rt)
    bpy.context.view_layer.update()
    mod = ob.modifiers.new("carve", "BOOLEAN")
    mod.object, mod.operation, mod.solver = tool, "DIFFERENCE", "EXACT"
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.data.objects.remove(tool)


ROOM_W, ROOM_H, HALL = 2.5, 2.35, 2.2            # airlock room and the stretch of corridor behind it


HUNG = {}


def hung_suit(name, rt):
    """Light rack copy of the Pellin EVA suit: same sizes and colours, about 1,500 triangles, nobody inside.
    Copies share one mesh. Feet at the origin, facing -Y. Needs a material named Clear visor in MATS."""
    if "mesh" in HUNG:
        return link(bpy.data.objects.new(name, HUNG["mesh"]), rt)
    clear = next(i for i, m in enumerate(MATS) if m.name == "Clear visor")
    bm = bmesh.new()

    def skin(rows, mats, seg):
        """rows: (centre, half width, half depth) from the bottom up; one material per band."""
        rings = [[bm.verts.new(V(c) + V((a * math.cos(t), b * math.sin(t), 0))) for t in (2 * math.pi * k / seg for k in range(seg))] for c, a, b in rows]
        for q, (lo, hi) in enumerate(zip(rings, rings[1:])):
            for k in range(seg):
                f = bm.faces.new((lo[k], lo[(k + 1) % seg], hi[(k + 1) % seg], hi[k]))
                f.material_index, f.smooth = mats[min(q, len(mats) - 1)], True
        for ring, m in ((rings[0][::-1], mats[0]), (rings[-1], mats[-1])):
            bm.faces.new(ring).material_index = m

    skin([((0, 0, z), a, b) for z, a, b in ((.66, .105, .090), (.72, .155, .118), (.815, .142, .108), (.822, .154, .120), (.856, .152, .118), (.863, .136, .106), (.925, .134, .106),
                                          (.935, .162, .130), (1.03, .178, .134), (1.085, .164, .122), (1.12, .126, .114))],
         [TURQ, TURQ, MUST, MUST, MUST, DARK, PALE], 14)
    skin([((0, .004, z), r, r) for z, r in ((1.115, .118), (1.128, .129), (1.172, .129), (1.184, .112))], [MUST], 14)
    for sx, thigh, sleeve in ((1, PALE, CORAL), (-1, MUST, PALE)):
        leg = ((.0, .058, .126, -.034), (.022, .058, .126, -.034), (.052, .054, .112, -.028), (.112, .053, .066, .006), (.205, .062, .070, .008), (.206, .057, .063, .008), (.345, .068, .072, 0),
               (.352, .080, .084, 0), (.412, .082, .086, 0), (.419, .072, .078, 0), (.470, .074, .080, 0), (.474, .082, .088, 0), (.585, .088, .098, .002), (.589, .080, .090, .002), (.70, .074, .096, .004))
        skin([((sx * .086, c, z), a, b) for z, a, b, c in leg], [DARK, PALE, PALE, PALE, TURQ, TURQ, DARK, DARK, DARK, TURQ, thigh, thigh, thigh, TURQ], 8)
        arm = ((.02, .048), (.075, .068), (.105, .062), (.109, .069), (.196, .064), (.200, .056), (.232, .056), (.238, .064), (.278, .064), (.284, .055), (.470, .046), (.474, .055), (.500, .055), (.503, .040))
        reach = V((sx * .20, -.10, -.975))
        skin([(V((sx * .165, 0, 1.115)) + reach * t, r, r) for t, r in reversed(arm)], [MUST, MUST, MUST, TURQ, DARK, DARK, DARK, TURQ, sleeve, sleeve, sleeve, TURQ], 8)
        hand = V((sx * .165, 0, 1.115)) + reach * .545
        skin([(hand + V((0, -.012, z)), a, b) for z, a, b in ((-.085, .012, .020), (-.060, .021, .036), (-.005, .026, .042), (.045, .026, .030))], [DARK], 6)
        bar(bm, hand + V((0, -.040, .010)), hand + V((-sx * .012, -.066, -.030)), .022, DARK)
    hc, hr = V((0, 0, 1.312)), .166
    ball = lambda a, e, r=hr: hc + V((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e))) * r
    NA, NE, FRONT = 18, 9, 8                                           # helmet ball: eight columns of its front are clear
    az = [math.radians(-82 + 164 * k / FRONT) for k in range(FRONT)] + [math.radians(82 + 196 * k / (NA - FRONT)) for k in range(NA - FRONT)]
    el = [math.radians(e) for e in (-64, -40, -20, 0, 20, 40, 58, 74)]
    grid = [[bm.verts.new(ball(a, e)) for a in az] for e in el]
    for r, (lo, hi) in enumerate(zip(grid, grid[1:])):
        for k in range(NA):
            f = bm.faces.new((lo[k], lo[(k + 1) % NA], hi[(k + 1) % NA], hi[k]))
            f.material_index, f.smooth = clear if k < FRONT and 1 <= r <= 5 else MUST if r > 5 else PALE, True
    f = bm.faces.new(grid[-1])
    f.material_index = MUST
    rim = [ball(az[k], el[1]) for k in range(FRONT + 1)] + [ball(az[FRONT], e) for e in el[2:7]] + [ball(az[k], el[6]) for k in range(FRONT - 1, -1, -1)] + [ball(az[0], e) for e in el[5:1:-1]]
    ring = []
    for q, p in enumerate(rim):                                      # rubber rim round the visor
        d, along = (p - hc).normalized(), (rim[(q + 1) % len(rim)] - rim[q - 1]).normalized()
        w = d.cross(along).normalized() * .009
        ring.append([bm.verts.new(p + o) for o in (w - d * .002, w + d * .008, -w + d * .008, -w - d * .002)])
    for a, b in zip(ring, ring[1:] + ring[:1]):
        for k in range(3):
            f = bm.faces.new((a[k], a[k + 1], b[k + 1], b[k]))
            f.material_index = DARK
    for sx in (-1, 1):
        lathe(bm, facing(hc + V((sx * .160, 0, 0)), (sx, 0, 0)), [(0, .036), (.022, .026)], [MUST], 10)
        box(bm, T(sx * .127, -.052, 1.434), (.044, .070, .036), TURQ)
    cbox(bm, T(0, .190, 1.000), (.280, .130, .330), PALE, .03)       # pack and its two bottles
    box(bm, T(0, .262, 1.010), (.180, .024, .200), TURQ)
    for x, m in ((-.062, CORAL), (.062, METAL)):
        lathe(bm, T(x, .190, .690), [(0, .030), (.022, .052), (.150, .052)], [m], 10)
    c = facing((0, -.140, 1.030), (0, -1, .12))
    box(bm, c, (.150, .090, .036), PALE)
    box(bm, c @ T(-.030, .012, .020), (.060, .034, .004), CYAN)
    for x, m in ((.030, CORAL), (.056, MUST)):
        box(bm, c @ T(x, .012, .020), (.018, .018, .012), m)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new("AirlockSuit")
    bm.to_mesh(me)
    bm.free()
    for m in MATS:
        me.materials.append(m)
    me.set_sharp_from_angle(angle=math.radians(50))
    HUNG["mesh"] = me
    return link(bpy.data.objects.new(name, me), rt)


def airlock_room(n, rt, M, w, h, deep, suits=2):
    """The working room behind an outer door: two suits on their rack, bench, controls, treaded deck, and an inner door
    that opens on a short corridor. Returns the inner door and the direction it slides."""
    R = M @ T(0, 0, -.30)                                            # just inside the hull; Z still points out
    W, H, D = ROOM_W, ROOM_H, deep
    f0 = -H / 2                                                      # deck height along local Y
    bm = bmesh.new()
    for s in (-1, 1):                                                # walls beside the outer door
        a, b = sorted((s * w / 2, s * W / 2))
        span(bm, (a, f0, -.05), (b, H / 2, 0), PALE, 0, R)
    span(bm, (-W / 2, h / 2, -.05), (W / 2, H / 2 + .02, 0), PALE, 0, R)
    span(bm, (-W / 2, f0 - .04, -.05), (W / 2, -h / 2, 0), MUST, 0, R)
    for i in range(6):                                               # treaded deck that boots can grip
        z = -D + (i + .5) * D / 6
        box(bm, R @ T(0, f0 + .02, z), (W - .06, .05, D / 6 - .03), METAL if i % 2 else DARK)
        box(bm, R @ T(0, f0 + .05, z), (W - .5, .02, .04), MUST if i in (0, 5) else METAL)
    for s in (-1, 1):                                                # lined side walls with light strips
        for y0, y1, m in ((f0 + .05, f0 + 1.0, TURQ), (f0 + 1.04, H / 2 - .05, PALE)):
            span(bm, (min(s * W / 2, s * (W / 2 - .04)), y0, -D + .05), (max(s * W / 2, s * (W / 2 - .04)), y1, -.07), m, 0, R)
        box(bm, R @ T(s * (W / 2 - .05), f0 + 1.02, -D / 2), (.03, .03, D - .3), WARM)
    box(bm, R @ T(0, H / 2 - .03, -D / 2), (.9, .04, .22), WARM)
    X0 = -W / 2 + .06                                                # suit rack: the Pellin's own suits, hung by the pack
    for q, z in enumerate((-D * .77, -D * .27)[:suits]):
        ob = hung_suit(f"AirlockSuit_{n:02d}_{q + 1}", rt)
        ob.matrix_basis = Matrix.Translation(offset[rt]) @ R @ T(X0 + .37, f0 + .06, z) @ basis((0, 0, 0), (0, 0, -1), (-1, 0, 0), (0, 1, 0))
        for y in (.92, 1.10):
            bar(bm, R @ V((X0 - .02, f0 + y, z)), R @ V((X0 + .12, f0 + y, z)), .05, MUST)
    bar(bm, R @ V((X0 + .03, f0 + 1.10, -D + .10)), R @ V((X0 + .03, f0 + 1.10, -.12)), .05, METAL)
    BX = W / 2 - .06                                                 # folding bench, boot hooks and hand tools opposite
    cbox(bm, R @ T(BX - .18, f0 + .43, -D * .60), (.36, .06, D * .62), CORAL, .02)
    for z in (-D * .84, -D * .36):
        bar(bm, R @ V((BX, f0 + .20, z)), R @ V((BX - .30, f0 + .40, z)), .035, METAL)
    P = R @ facing((BX - .02, f0 + 1.34, -D * .66), (-1, 0, 0), (0, 1, 0))
    cbox(bm, P, (.52, .44, .07), DARK, .02)                          # pressure panel: gauge, valve wheel, safe and unsafe lamps
    lathe(bm, P @ T(-.12, .07, .035), [(0, .085), (.02, .085), (.02, .070), (.012, .068)], [METAL, METAL, CYAN], 12)
    bar(bm, P @ V((-.12, .07, .05)), P @ V((-.075, .11, .05)), .010, CORAL)
    lathe(bm, P @ T(.13, .06, .04), [(0, .02), (.05, .02)], [METAL], 8)
    for k in range(8):
        a, b = math.pi * k / 4, math.pi * (k + 1) / 4
        bar(bm, P @ V((.13 + .075 * math.cos(a), .06 + .075 * math.sin(a), .09)), P @ V((.13 + .075 * math.cos(b), .06 + .075 * math.sin(b), .09)), .018, MUST)
        if k % 2 == 0:
            bar(bm, P @ V((.13, .06, .09)), P @ V((.13 + .075 * math.cos(a), .06 + .075 * math.sin(a), .09)), .012, METAL)
    for x, m in ((-.16, METAL), (-.08, MUST), (.08, METAL), (.16, MUST)):
        box(bm, P @ T(x, -.14, .04), (.055, .055, .02), m)
    for z in (-D * .30, -.18):                                       # tether reel and grab bars
        lathe(bm, R @ facing((BX, f0 + 1.25, z), (-1, 0, 0), (0, 1, 0)), [(0, .10), (.03, .10), (.03, .06), (.09, .06), (.09, .10), (.11, .10), (.11, .03)],
              [METAL, METAL, MUST, METAL, METAL, METAL], 12)
    for s in (-1, 1):
        bar(bm, R @ V((s * .72, f0 + .85, -.10)), R @ V((s * .72, f0 + 1.75, -.10)), .035, MUST)
        bar(bm, R @ V((s * .72, f0 + .85, -D + .12)), R @ V((s * .72, f0 + 1.75, -D + .12)), .035, MUST)
    bar(bm, R @ V((-.7, H / 2 - .16, -D / 2)), R @ V((.7, H / 2 - .16, -D / 2)), .035, MUST)
    IW, IH = 1.0, 1.95                                               # bulkhead round the inner door
    for s in (-1, 1):
        a, b = sorted((s * IW / 2, s * W / 2))
        span(bm, (a, f0, -D - .08), (b, H / 2, -D), PALE, 0, R)
        cbox(bm, R @ T(s * (IW / 2 + .04), f0 + IH / 2 + .05, -D + .03), (.08, IH + .1, .10), METAL, .015)
    span(bm, (-IW / 2, f0 + IH + .06, -D - .08), (IW / 2, H / 2, -D), PALE, 0, R)
    cbox(bm, R @ T(0, f0 + IH + .10, -D + .03), (IW + .16, .08, .10), METAL, .015)
    for x, m, word in ((-.14, CYAN, "Safe"), (.14, CORAL, "Unsafe")):                               # two lamps a game can switch
        cbox(bm, R @ T(x, f0 + IH + .20, -D + .02), (.20, .10, .05), DARK, .012)
        lamp = R @ T(x, f0 + IH + .20, -D + .05)
        glow_part(f"Airlock_{n:02d}_Light_{word}", rt, lamp, (.16, .06, .04), m)
    E = -D - .08                                                     # corridor beyond it
    span(bm, (-.62, f0 - .02, E - HALL), (.62, f0 + .04, E), DARK, 0, R)
    span(bm, (-.62, f0 + 2.15, E - HALL), (.62, f0 + 2.2, E), PALE, 0, R)
    for s in (-1, 1):
        for k in range(3):
            z1 = E - .02 - k * HALL / 3
            for y0, y1, m in ((f0 + .04, f0 + 1.0, (TURQ, CORAL, TURQ)[k] if s < 0 else TURQ), (f0 + 1.03, f0 + 2.15, PALE)):
                span(bm, (min(s * .58, s * .62), y0, z1 - HALL / 3 + .04), (max(s * .58, s * .62), y1, z1), m, 0, R)
        bar(bm, R @ V((s * .54, f0 + 1.02, E - .1)), R @ V((s * .54, f0 + 1.02, E - HALL + .1)), .035, MUST)
    box(bm, R @ T(0, f0 + 2.13, E - HALL / 2), (.3, .03, HALL - .5), WARM)
    tube(bm, [R @ V((.48, f0 + 2.04, E - .02)), R @ V((.48, f0 + 2.04, E - HALL))], .045, CORAL, 8)
    cbox(bm, R @ T(0, f0 + 1.08, E - HALL + .03), (1.2, 2.2, .06), PALE, .01)       # hatch to the cabins at the far end
    cbox(bm, R @ T(0, f0 + 1.02, E - HALL + .08), (.88, 1.9, .06), MUST, .03)
    box(bm, R @ T(0, f0 + 1.48, E - HALL + .12), (.26, .26, .03), WARM)
    finish(bm, f"AirlockRoom_{n:02d}", rt)
    bm = bmesh.new()
    I = R @ T(0, f0 + IH / 2 + .05, -D - .04)
    cbox(bm, I, (IW, IH, .07), TURQ, .02)
    box(bm, I @ T(0, -.30, .04), (IW * .7, .12, .03), METAL)
    box(bm, I @ T(0, .45, .04), (.26, .26, .02), WARM)
    bar(bm, I @ V((.34, -.05, .06)), I @ V((.34, .18, .06)), .03, MUST)
    ob = finish(bm, f"AirlockInner_{n:02d}", rt, tuple(I.translation))
    collider(f"Collision_AirlockInner_{n:02d}", ob, corners((-IW / 2, -IH / 2, -.05), (IW / 2, IH / 2, .05)), I)
    marker(f"AirlockRoom_{n:02d}_Floor", rt, R @ V((0, f0 + .05, -D / 2)), M.to_3x3() @ V((0, 0, 1)), M.to_3x3() @ V((0, 1, 0)), .4)
    return ob, M.to_3x3() @ V((IW * .98, 0, 0)), M.to_3x3() @ V((0, 0, -.09))


def airlock(n, rt, hull, M, w=1.2, h=2.2, deep=1.5, suits=2):
    """Crew airlock cut into hull. M sits at the middle of the doorway, Z outward, Y towards the head. The outer door
    pops out and slides along local X."""
    carve(hull, M @ T(0, 0, .1), (w + .24, h + .24, .84), DARK)      # cut back behind the frame all round
    carve(hull, M @ T(0, 0, -.30 - deep / 2), (ROOM_W, ROOM_H, deep + .02), DARK)
    carve(hull, M @ T(0, 0, -.30 - deep - HALL / 2), (1.26, 2.24, HALL + .2), DARK)
    bm = bmesh.new()
    for s in (-1, 1):
        cbox(bm, M @ T(s * (w / 2 + .10), 0, -.06), (.20, h + .4, .50), METAL, .03)
        cbox(bm, M @ T(0, s * (h / 2 + .10), -.06), (w, .20, .50), METAL if s > 0 else MUST, .03)
        box(bm, M @ T(s * (w / 2 - .02), 0, -.20), (.04, h - .5, .07), WARM)
        grab(bm, M, (s * (w / 2 + .42), -.7), (s * (w / 2 + .42), .7))
    box(bm, M @ T(0, h / 2 + .10, .20), (.5, .10, .06), CYAN)
    finish(bm, f"AirlockFrame_{n:02d}", rt)
    inner = airlock_room(n, rt, M, w, h, deep, suits)
    bm = bmesh.new()
    cbox(bm, M @ T(0, 0, .10), (w - .02, h - .02, .14), CORAL, .04)
    box(bm, M @ T(0, h * .22, .18), (.32, .32, .05), WARM)
    cbox(bm, M @ T(0, -.12, .20), (.7, .10, .08), METAL, .02)
    door = finish(bm, f"AirlockDoor_{n:02d}", rt, tuple(M.translation))
    m3 = M.to_3x3()
    marker(f"Airlock_{n:02d}", rt, M.translation, m3 @ V((0, 0, 1)), m3 @ V((0, 1, 0)))
    return door, m3 @ V((0, 0, .26)), m3 @ V((1, 0, 0)), inner


def handrail(bm, rt, pts, log, off=.24, every=4.0):
    """Rail along (point, normal) pairs with a post at each. Adds a Grab_ empty about every 4 m; log counts them."""
    ends = [V(p) + V(n).normalized() * off for p, n in pts]
    run = every
    for i, (e, (p, n)) in enumerate(zip(ends, pts)):
        bar(bm, V(p) - V(n).normalized() * .05, e, .05, MUST)
        if i:
            bar(bm, ends[i - 1], e, .06, MUST)
            run += (e - ends[i - 1]).length
        if run >= every:
            run = 0
            log.append(e)
            marker(f"Grab_{len(log):02d}", rt, e, n, (0, 1, 0) if abs(V(n).normalized().z) > .5 else (0, 0, 1), .4)


def halve(pts, co, no):
    """The part of a convex point cloud on the side of the plane that no points away from, as points."""
    bm = bmesh.new()
    for p in pts:
        bm.verts.new(p)
    out = bmesh.ops.convex_hull(bm, input=bm.verts)
    bmesh.ops.delete(bm, geom=list({e for e in out["geom_interior"] + out["geom_unused"] if isinstance(e, bmesh.types.BMVert)}), context="VERTS")
    bmesh.ops.bisect_plane(bm, geom=[*bm.verts, *bm.edges, *bm.faces], dist=1e-5, plane_co=co, plane_no=no, clear_outer=True)
    keep = [v.co.copy() for v in bm.verts]
    bm.free()
    deep = [(q - co).dot(no) for q in keep]
    return keep if len(keep) > 3 and max(deep) - min(deep) > .03 else []


def colliders_around(name, parent, pts, holes):
    """Convex colliders filling pts except the holes: (frame, low corner, high corner) boxes a person walks through."""
    parts = [[V(p) for p in pts]]
    for M, lo, hi in holes:
        R, done = M.to_3x3(), []
        for rest in parts:
            cut = []
            for k in range(3):
                for sign, edge in ((1, hi[k]), (-1, lo[k])):
                    if not rest:
                        break
                    co, no = M @ V([edge if i == k else 0 for i in range(3)]), R @ V([sign if i == k else 0 for i in range(3)])
                    outside, rest = halve(rest, co, -no), halve(rest, co, no)
                    if outside:
                        cut.append(outside)
            done += cut
        parts = done
    for i, part in enumerate(parts):
        collider(f"{name}_{i + 1:02d}" if len(parts) > 1 else name, parent, part)


def lock_holes(M, w=1.2, h=2.2, deep=1.5):
    """The spaces of an airlock() that collision must leave free: doorway, room and corridor."""
    return ((M, (-w / 2, -h / 2, -.32), (w / 2, h / 2, 1.5)), (M, (-ROOM_W / 2, -ROOM_H / 2, -.34 - deep), (ROOM_W / 2, ROOM_H / 2, -.30)),
            (M, (-.60, -ROOM_H / 2, -.36 - deep - HALL), (.60, 1.0, -.30 - deep)))


def glow_part(name, parent, M, size, mat):
    """Light-emitting block with its own pivot, so a drive can brighten by growing it."""
    bm = bmesh.new()
    box(bm, M, size, mat)
    return finish(bm, name, parent, tuple(M.translation))


def marker(name, parent, loc, fwd=(0, -1, 0), up=(0, 0, 1), size=1.0):
    """Empty whose local -Y is the forward (or exhaust) direction and +Z is up."""
    ob = link(bpy.data.objects.new(name, None), parent)
    ob.empty_display_type, ob.empty_display_size = "ARROWS", size
    f, u = V(fwd).normalized(), V(up)
    if abs(f.dot(u)) > .95:
        u = V((0, 1, 0))
    x = (-f).cross(u).normalized()
    ob.rotation_euler = basis((0, 0, 0), x, -f, x.cross(-f)).to_euler()
    place(ob, parent, loc)
    return ob


def corners(lo, hi):
    return [V((x, y, z)) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]


def collider(name, parent, pts, M=None):
    """Convex hull of pts, or of the box between two corners. Never rendered."""
    if len(pts) == 2:
        pts = corners(*pts)
    bm = bmesh.new()
    for p in pts:
        bm.verts.new((M or Matrix()) @ V(p))
    out = bmesh.ops.convex_hull(bm, input=bm.verts)
    junk = {e for e in out["geom_interior"] + out["geom_unused"] if isinstance(e, bmesh.types.BMVert)}
    bmesh.ops.delete(bm, geom=list(junk), context="VERTS")
    ob = finish(bm, name, parent)
    ob.data.materials.clear()
    ob.hide_render = True
    ob.display_type = "WIRE"
    return ob


def is_data(ob):
    return ob.name.startswith(("Collision_", "Trigger_"))


def visible(rt):
    return [o for o in rt.children_recursive if o.type == "MESH" and not is_data(o)]


def unwrap(rt):
    """UVs on every mesh and no unused material slots."""
    done = set()
    for ob in [o for o in rt.children_recursive if o.type == "MESH"]:
        if ob.data in done or ob.get("ready_uv"):
            continue
        done.add(ob.data)
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        if len(ob.data.materials) > 1 and ob.data.users == 1:
            bpy.ops.object.material_slot_remove_unused()
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=.002)
        bpy.ops.object.mode_set(mode="OBJECT")


# ---------------------------------------------------------------- clips and export
def clip(ob, name, path, keys, interpolation="BEZIER"):
    """One NLA track per clip; tracks with the same name on several parts export as one clip. Calling it again for the
    same part and clip adds a second motion, such as a turn, to the first."""
    ad = ob.animation_data
    old = next((t for t in ad.nla_tracks if t.name == name), None) if ad else None
    if old:
        act, slot = old.strips[0].action, old.strips[0].action_slot
        ad.nla_tracks.remove(old)
        ad.action = act
        ad.action_slot = slot
    for f, val in keys:
        setattr(ob, path, val)
        ob.keyframe_insert(path, frame=f)
    setattr(ob, path, keys[0][1])
    ad = ob.animation_data
    act = ad.action
    act.name = f"{name}_{ob.name}"
    for fc in act.fcurves:
        for kp in fc.keyframe_points if fc.data_path == path else ():
            kp.interpolation = interpolation
            kp.handle_left_type = kp.handle_right_type = "AUTO_CLAMPED"
    slot = ad.action_slot
    track = ad.nla_tracks.new()
    track.name = name
    st = track.strips.new(name, 1, act)
    if st.action_slot is None:
        st.action_slot = slot
    ad.action = None


def play(*names):
    """Leaves only the named clips active."""
    for ob in bpy.data.objects:
        if ob.animation_data and ob.type != "ARMATURE":
            for t in ob.animation_data.nla_tracks:
                t.mute = t.name not in names


def export(name, rt):
    bpy.ops.object.select_all(action="DESELECT")
    for ob in [rt, *rt.children_recursive]:
        ob.select_set(True)
    bpy.ops.export_scene.gltf(filepath=os.path.join(HERE, name + ".glb"), export_format="GLB", use_selection=True,
                              export_apply=not any(ob.type == "MESH" and ob.data.shape_keys for ob in rt.children_recursive),      # applying would lose moving faces
                              export_morph=True, export_animations=True, export_animation_mode="NLA_TRACKS",
                              export_anim_slide_to_zero=True)


def tally(label, rt):
    bpy.context.view_layer.update()
    obs = visible(rt)
    pts = [o.matrix_world @ v.co for o in obs for v in o.data.vertices]
    print("BUILD OK", label, "triangles:", sum(len(p.vertices) - 2 for o in obs for p in o.data.polygons), "bounds:",
          [(round(min(p[k] for p in pts), 2), round(max(p[k] for p in pts), 2)) for k in range(3)])


# ---------------------------------------------------------------- presentation, never exported
def space(scene, ambient=.32):
    world = bpy.data.worlds.new("Space")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    ln = nt.links.new
    bg = nt.nodes["Background"]
    coord, vor, ramp = (nt.nodes.new("ShaderNode" + n) for n in ("TexCoord", "TexVoronoi", "ValToRGB"))
    vor.inputs["Scale"].default_value = 120
    ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[0].color = .025, (.85, .92, 1, 1)
    ramp.color_ramp.elements[1].position, ramp.color_ramp.elements[1].color = .07, (0, 0, 0, 1)
    noise, haze, add = (nt.nodes.new("ShaderNode" + n) for n in ("TexNoise", "ValToRGB", "MixRGB"))
    noise.inputs["Scale"].default_value, noise.inputs["Detail"].default_value = 2.2, 6
    haze.color_ramp.elements[0].position, haze.color_ramp.elements[0].color = .40, (.004, .006, .012, 1)
    haze.color_ramp.elements[1].position, haze.color_ramp.elements[1].color = .80, (.022, .026, .045, 1)
    add.blend_type, add.inputs["Fac"].default_value = "ADD", 1
    ln(coord.outputs["Generated"], vor.inputs["Vector"])
    ln(coord.outputs["Generated"], noise.inputs["Vector"])
    ln(vor.outputs["Distance"], ramp.inputs["Fac"])
    ln(noise.outputs["Fac"], haze.inputs["Fac"])
    ln(ramp.outputs["Color"], add.inputs["Color1"])
    ln(haze.outputs["Color"], add.inputs["Color2"])
    ln(add.outputs["Color"], bg.inputs["Color"])
    amb, mix, lpath = (nt.nodes.new("ShaderNode" + n) for n in ("Background", "MixShader", "LightPath"))
    amb.inputs["Color"].default_value = (.20, .27, .40, 1)           # what surfaces see instead of black sky
    amb.inputs["Strength"].default_value = ambient
    ln(lpath.outputs["Is Camera Ray"], mix.inputs["Fac"])
    ln(amb.outputs["Background"], mix.inputs[1])
    ln(bg.outputs["Background"], mix.inputs[2])
    ln(mix.outputs["Shader"], nt.nodes["World Output"].inputs["Surface"])

    scene.use_nodes = True
    ct = scene.node_tree
    ct.nodes.clear()
    layers, glare, comp = (ct.nodes.new("CompositorNode" + n) for n in ("RLayers", "Glare", "Composite"))
    glare.glare_type = "BLOOM"
    for k, val in (("Threshold", 1.0), ("Strength", .32), ("Size", .4)):
        if k in glare.inputs:
            glare.inputs[k].default_value = val
    ct.links.new(layers.outputs["Image"], glare.inputs["Image"])
    ct.links.new(glare.outputs["Image"], comp.inputs["Image"])
    return camera(scene)


def camera(scene):
    cam = link(bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera")), None)
    cam.data.lens, cam.data.clip_start, cam.data.clip_end = 60, .05, 6000
    scene.camera = cam
    scene.render.engine = "BLENDER_EEVEE_NEXT"
    draft = os.environ.get("DRAFT")              # DRAFT=1: small, quick pictures while working
    scene.eevee.taa_render_samples = 16 if draft else 48
    scene.eevee.use_raytracing = not draft
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.render.resolution_x, scene.render.resolution_y = 1600, 900
    scene.render.resolution_percentage = 50 if draft else 100
    return cam


def light(name, kind, energy, color, loc=(0, 0, 0), aim=None, **kw):
    d = bpy.data.lights.new(name, kind)
    d.energy, d.color = energy, color
    for k, v in kw.items():
        setattr(d, k, v)
    o = link(bpy.data.objects.new(name, d), None)
    o.location = loc
    if aim:
        toward(o, aim)
    return o


def suns():
    return (light("Key", "SUN", 4.2, (1, .91, .80), angle=math.radians(1.5)),
            light("Rim", "SUN", 2.4, (.50, .70, 1), angle=math.radians(3)),
            light("Fill", "SUN", .5, (.78, .84, 1), angle=math.radians(40)))


def toward(ob, d):
    ob.rotation_euler = V(d).to_track_quat("-Z", "Y").to_euler()


def frame_on(cam, meshes, view, margin=1.07, spin=math.pi / 2):
    """Points the camera along view and backs off until every vertex fits. view None is straight down, bow left."""
    if view:
        toward(cam, view)
    else:
        cam.rotation_euler = (0, 0, spin)
    bpy.context.view_layer.update()
    rot = cam.rotation_euler.to_matrix()
    pts = []
    for ob in meshes:
        co = np.empty(len(ob.data.vertices) * 3)
        ob.data.vertices.foreach_get("co", co)
        mw = np.array(ob.matrix_world)
        pts.append(co.reshape(-1, 3) @ mw[:3, :3].T + mw[:3, 3])
    p = np.concatenate(pts) @ np.array(rot)
    res = []
    for axis, t in ((0, 18 / cam.data.lens / margin), (1, 18 / cam.data.lens / margin * 9 / 16)):
        a, b = (p[:, axis] + t * p[:, 2]).max(), (p[:, axis] - t * p[:, 2]).min()
        res.append(((a - b) / (2 * t), (a + b) / 2))
    cam.location = rot @ V((res[0][1], res[1][1], max(r[0] for r in res)))


def wanted(name):
    """SHOTS=1,4 in the environment renders only those pictures."""
    only = os.environ.get("SHOTS")
    return not only or name.split("_")[0] in only.split(",")


def render(name):
    bpy.context.scene.render.filepath = os.path.join(HERE, "renders", name + ".png")
    bpy.ops.render.render(write_still=True)
