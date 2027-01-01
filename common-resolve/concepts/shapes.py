"""Rough shapes for the outside of the Common Resolve, to choose from. Nothing here is a finished model.

    python tools/run_blender.py common-resolve/concepts/shapes.py <out folder> [hand heart train arc] [back]
"""
import math, os, random, sys
import bpy, bmesh
from mathutils import Vector, Matrix
A = sys.argv[sys.argv.index("--") + 1:]
OUT, pick, BACK = os.path.abspath(A[0]), [a for a in A[1:] if a != "back"] or ["hand", "heart", "train", "arc"], "back" in A
rnd = random.Random(7)
T = math.tau


def mat(name, color, metal=.25, rough=.45, glow=0, panels=None):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1); b.inputs["Metallic"].default_value = metal; b.inputs["Roughness"].default_value = rough
    if glow: b.inputs["Emission Color"].default_value = (*color, 1); b.inputs["Emission Strength"].default_value = glow
    if panels:
        uv, k = nt.nodes.new("ShaderNodeUVMap"), nt.nodes.new("ShaderNodeTexBrick"); nt.links.new(uv.outputs[0], k.inputs["Vector"])
        k.offset = 0; k.inputs["Scale"].default_value = 1; k.inputs["Brick Width"].default_value, k.inputs["Row Height"].default_value = panels; k.inputs["Mortar Size"].default_value = .05; k.inputs["Mortar Smooth"].default_value = .3
        k.inputs["Color1"].default_value = (*color, 1); k.inputs["Color2"].default_value = (*[c * .90 for c in color], 1); k.inputs["Mortar"].default_value = (*[c * .50 for c in color], 1)
        nt.links.new(k.outputs["Color"], b.inputs["Base Color"])
        u = nt.nodes.new("ShaderNodeBump"); u.inputs["Strength"].default_value = .5; u.inputs["Distance"].default_value = .25; u.invert = True
        nt.links.new(k.outputs["Fac"], u.inputs["Height"]); nt.links.new(u.outputs[0], b.inputs["Normal"])
    return m


def surf(fn, nu, nv, size, m, closed_u=False, thick=0):
    """A sheet from fn(u, v), u and v from 0 to 1. size: its width and length in meters, for the panels."""
    bm = bmesh.new(); uv = bm.loops.layers.uv.new()
    V = [[bm.verts.new(fn(i / nu, j / nv)) for j in range(nv + 1)] for i in range(nu if closed_u else nu + 1)]
    for i in range(nu):
        for j in range(nv):
            q = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
            try: f = bm.faces.new([V[a % len(V)][b] for a, b in q])
            except ValueError: continue
            f.smooth = True
            for l, (a, b) in zip(f.loops, q): l[uv].uv = (b / nv * size[1], a / nu * size[0])
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=.01); bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return put(bm, m, thick)


def put(bm, m, thick=0, bevel=0):
    me = bpy.data.meshes.new("part"); bm.to_mesh(me); bm.free(); me.materials.append(m); o = bpy.data.objects.new("part", me); bpy.context.collection.objects.link(o)
    if thick: k = o.modifiers.new("s", "SOLIDIFY"); k.thickness = thick; k.offset = 1
    if thick or bevel: k = o.modifiers.new("b", "BEVEL"); k.width = bevel or thick * .3; k.segments = 3; k.limit_method = "ANGLE"; k.harden_normals = True
    return o


def turned(points, m, at=(0, 0, 0), to="Y", seg=96, power=2, twist=0):
    """A shape of revolution from (along, radius) points; power above 2 makes it squarer."""
    P = smooth(points)
    L = sum(math.dist(a, b) for a, b in zip(P, P[1:])); R = max(p[1] for p in P)
    def fn(u, v):
        k = v * (len(P) - 1); i = min(int(k), len(P) - 2); a, r = [P[i][c] + (P[i + 1][c] - P[i][c]) * (k - i) for c in (0, 1)]
        t = u * T; c, s = math.cos(t), math.sin(t); r *= (abs(c) ** power + abs(s) ** power) ** (-1 / power)
        x, z = r * math.cos(t + twist), r * math.sin(t + twist)
        p = (x, a, z) if to == "Y" else (a, x, z) if to == "X" else (x, z, a)
        return Vector(p) + Vector(at)
    return surf(fn, seg, len(P) - 1, (T * R, L), m, True), fn


def smooth(pts):
    """Rounds the corners of a profile."""
    for _ in range(3):
        q = [pts[0]]
        for a, b in zip(pts, pts[1:]): q += [(a[0] * .8 + b[0] * .2, a[1] * .8 + b[1] * .2), (a[0] * .2 + b[0] * .8, a[1] * .2 + b[1] * .8)]
        pts = q + [pts[-1]]
    return pts


def windows(fn, rows, cols, size=(.55, 1.0), part=.72, lift=.10, where=None, across=False):
    """Lit windows lying on a surface: rows along v, cols round u. Left out in groups, as rooms are."""
    bm = bmesh.new(); e = 1e-3
    for v in rows:
        lit = True
        for k in range(cols):
            if k % 5 == 0: lit = rnd.random() < part
            u = (k + .5) / cols
            if not lit or where and not where(u, v) or rnd.random() < .12: continue
            p = Vector(fn(u, v)); a, b = (Vector(fn((u + e) % 1, v)) - p), (Vector(fn(u, min(v + e, 1))) - p)
            if a.length < 1e-6 or b.length < 1e-6: continue
            a, b = a.normalized(), b.normalized(); n = a.cross(b).normalized()
            for s in (1, -1):
                w, h = (size[1], size[0]) if across else size
                q = [bm.verts.new(p + n * s * lift + a * x * w + b * y * h) for x, y in ((-.5, -.5), (.5, -.5), (.5, .5), (-.5, .5))]
                bm.faces.new(q if s > 0 else q[::-1])
    return put(bm, WARM)


def band(fn, a, b, m):
    """A painted stripe round a hull, just clear of it, whatever its outline."""
    def g(u, v):
        p = Vector(fn(u, a + (b - a) * v)); q = Vector((p.x, 0, p.z)); return p + q.normalized() * .15
    return surf(g, 128, 8, (150, 6), m, True)


def box(at, size, m, bevel=.6, turn=None):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1); bmesh.ops.transform(bm, matrix=Matrix.Translation(at) @ (turn or Matrix()) @ Matrix.Diagonal((*size, 1)), verts=bm.verts)
    return put(bm, m, 0, bevel)


def rod(a, b, r, m, seg=20):
    a, b = Vector(a), Vector(b); d = b - a; bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r, depth=d.length)
    bmesh.ops.transform(bm, matrix=Matrix.Translation((a + b) / 2) @ d.to_track_quat("Z", "Y").to_matrix().to_4x4(), verts=bm.verts)
    for f in bm.faces: f.smooth = len(f.verts) == 4
    return put(bm, m, 0, r * .12)


def ring(y, R, r, m, x=0, z=0, flat=1):
    return surf(lambda u, v: Vector((x + (R + r * math.cos(v * T)) * math.cos(u * T), y + r * flat * math.sin(v * T), z + (R + r * math.cos(v * T)) * math.sin(u * T))), 96, 20, (T * R, T * r), m, True)


def coil(y0, y1, r, n):
    """The drive that this ship has always had: a lit column held by bronze hoops."""
    rod((0, y0, 0), (0, y1, 0), r * .62, BLUE_LIGHT, 48)
    for k in range(n): ring(y0 + (y1 - y0) * (k + .5) / n, r * .86, r * .20, BRONZE, flat=1.6)
    for k in range(6): rod((math.cos(k * T / 6) * r, y0, math.sin(k * T / 6) * r), (math.cos(k * T / 6) * r, y1, math.sin(k * T / 6) * r), r * .07, DARK)


def nozzle(x, y, z, r):
    turned([(0, r * .7), (r * .5, r * .72), (r * 1.5, r), (r * 1.45, r * .9), (r * .5, r * .6)], DARK, (x, y, z), seg=48)
    rod((x, y + r * .3, z), (x, y + r * .5, z), r * .6, BLUE_LIGHT, 40)


def bay(at, size, turn):
    """A hangar mouth: bronze frame, lit inside."""
    M = Matrix.Translation(at) @ turn
    w, h = size
    for x, z, a, b in ((0, h / 2 + .6, w + 2.4, 1.2), (0, -h / 2 - .6, w + 2.4, 1.2), (w / 2 + .6, 0, 1.2, h), (-w / 2 - .6, 0, 1.2, h)): box(M @ Vector((x, 0, z)), (a, 2.4, b), BRONZE, .3, turn)
    box(M @ Vector((0, .5, 0)), (w, .4, h), BAY, .05, turn)


def hand():
    """One thick body that opens into four arms round the drive. The same from every side."""
    o, f = turned([(-118, 0), (-118, 15), (-112, 23), (-84, 31), (-30, 33), (-8, 29), (-2, 12)], PEARL, power=3.2, seg=128, twist=T / 8)
    windows(f, [.33 + .034 * k for k in range(15)], 190, where=lambda u, v: (u * 8 % 2) > .35)
    band(f, .30, .315, DEEP)
    rod((0, -119.2, 0), (0, -117.6, 0), 12.5, BRONZE, 64); rod((0, -119.6, 0), (0, -118.8, 0), 10.5, DARK, 64); rod((0, -119.9, 0), (0, -119.3, 0), 3.4, BLUE_LIGHT, 40)
    for k in range(4):
        t = T / 4 * k; c, s = math.cos(t), math.sin(t)
        def arm(u, v, t=t):
            y = -34 + 146 * v; grow = math.sin(min(1, v / .10) * math.pi / 2) * (1 if v < .93 else math.cos((v - .93) / .07 * math.pi / 2) * .5 + .5)
            R = 23 + 7 * math.sin(min(v * 1.15, 1) * math.pi); a = u * T; w, h = 11.5 * grow, 6.6 * grow
            e = lambda q: math.copysign(abs(q) ** .6, q)
            x, r = w * e(math.cos(a)), R + h * e(math.sin(a)); b = t + x / 34
            return Vector((r * math.cos(b), y, r * math.sin(b)))
        surf(arm, 64, 72, (44, 146), PEARL, True)
        surf(lambda u, v, arm=arm, t=t: arm(.19 + .12 * u, .22 + .62 * v) + Vector((math.cos(t), 0, math.sin(t))) * .18, 12, 60, (6, 90), DEEP)
        windows(arm, [.24 + .0125 * j for j in range(48)], 4, where=lambda u, v: u < .5, part=.8, across=True)
        q = 29.5; nozzle(q * c, 110, q * s, 4.6)
        for y in (30, 72): rod((10 * c, y, 10 * s), (24 * c, y, 24 * s), 1.5, BRONZE)
        bay((33.2 * c, -46, 33.2 * s) if k % 2 else (33.2 * c, -46, 33.2 * s), (16, 9), Matrix.Rotation(-t, 4, "Y") @ Matrix.Rotation(math.pi / 2, 4, "Z") if k in (0, 2) else Matrix.Rotation(-t, 4, "Y") @ Matrix.Rotation(math.pi / 2, 4, "Z")) if k in (0, 2) else None
    coil(-2, 104, 9.5, 11)


def heart():
    """Homes in a great sphere, where the most room has the least wall. Armor stands off around it, and the drive is kept far away."""
    C = Vector((0, -66, 0))
    def ball(R): return lambda u, v: C + Vector((R * math.sin(v * math.pi) * math.cos(u * T), -R * math.cos(v * math.pi), R * math.sin(v * math.pi) * math.sin(u * T)))
    surf(ball(37), 128, 64, (230, 116), PEARL, True)
    windows(ball(37), [.14 + .0265 * k for k in range(28)], 210, part=.66)
    for k in range(6):
        t = T / 6 * k
        def petal(u, v, t=t):
            a = t + (u - .5) * (.80 - .22 * v); p = .17 + .52 * v; R = 46
            return C + Vector((R * math.sin(p * math.pi) * math.cos(a), -R * math.cos(p * math.pi), R * math.sin(p * math.pi) * math.sin(a)))
        surf(petal, 20, 40, (34, 75), DEEP if k % 2 else PEARL, thick=2.2)
        for v in (.25, .75): p = petal(.5, v); rod(C + (p - C) * .78, p, 1.3, BRONZE)
    rod(C + Vector((0, -39.5, 0)), C + Vector((0, -35, 0)), 11, BRONZE, 64); rod(C + Vector((0, -40, 0)), C + Vector((0, -38, 0)), 9, DARK, 64); rod(C + Vector((0, -40.3, 0)), C + Vector((0, -39, 0)), 2.6, BLUE_LIGHT, 40)
    for k in range(6):
        t = T / 6 * (k + .5); x, z = math.cos(t), math.sin(t)
        rod((7 * x, -34, 7 * z), (7 * x, 62, 7 * z), .9, BRONZE)
        turned([(-11, 0), (-11, 4), (-8, 8), (0, 10), (8, 8), (11, 4), (11, 0)], WHITE, (18.5 * x, 2 if k % 2 else 2, 18.5 * z), seg=48)
        ring(2, 9.9, .5, BRONZE, 18.5 * x, 18.5 * z)
        for y in (-8, 12): rod((7 * x, y, 7 * z), (11 * x, 2, 11 * z), .7, DARK)
    for y in range(-28, 62, 9): ring(y, 7, .55, DARK)
    rod((0, -32, 0), (0, 30, 0), 3.2, PEARL)
    o, f = turned([(28, 6), (30, 15), (38, 20), (56, 20), (62, 14), (63, 8)], PEARL, power=4, seg=96)
    windows(f, [.45, .55, .65], 70); band(f, .34, .40, DEEP)
    coil(62, 112, 12, 6)
    for k in range(3): t = T / 3 * k; nozzle(16 * math.cos(t), 60, 16 * math.sin(t), 5)
    bay((0, 47, 20.3), (16, 9), Matrix.Rotation(math.pi / 2, 4, "X"))


def train():
    """An expedition on a spine: a shield in front, and whole villages hung on in pairs, each pair turned a quarter."""
    def dish(u, v): r = 37 * v; return Vector((r * math.cos(u * T), -112 + 13 * v ** 2.2, r * math.sin(u * T)))
    surf(dish, 120, 30, (232, 40), PEARL, True, thick=-3.2); ring(-98.5, 37, 1.5, DEEP)
    surf(lambda u, v: dish(u, .30 + .10 * v) + Vector((0, -.15, 0)), 96, 4, (70, 4), DEEP, True); rod((0, -114, 0), (0, -110, 0), 7, BRONZE, 60); rod((0, -114.5, 0), (0, -113, 0), 2.4, BLUE_LIGHT, 40)
    for k in range(8): t = T / 8 * k; rod((30 * math.cos(t), -99, 30 * math.sin(t)), (6 * math.cos(t), -80, 6 * math.sin(t)), .9, BRONZE)
    o, f = turned([(-104, 4), (-100, 6.4), (70, 6.4), (74, 4)], PEARL, seg=64); windows(f, [.08 + .02 * k for k in range(44)], 14, part=.5)
    for j, y in enumerate((-70, -34, 2, 38)):
        t0 = (j % 2) * T / 4; ring(y, 7.4, 1.5, BRONZE, flat=3)
        for k in (0, 1):
            t = t0 + math.pi * k; x, z = math.cos(t), math.sin(t); c = Vector((23.5 * x, y, 23.5 * z)); M = Matrix.Rotation(-t, 4, "Y")
            P = smooth([(-14, 0), (-14, 9), (-11, 13.5), (11, 13.5), (14, 9), (14, 0)])
            def drum(u, v, M=M, c=c, P=P):
                q = v * (len(P) - 1); i = min(int(q), len(P) - 2); a, r = [P[i][n] + (P[i + 1][n] - P[i][n]) * (q - i) for n in (0, 1)]
                return c + M @ Vector((a, r * math.cos(u * T), r * math.sin(u * T)))
            surf(drum, 96, len(P) - 1, (85, 46), DEEP if (j, k) in ((1, 0), (3, 1)) else PEARL, True)
            windows(drum, [.30, .36, .42, .48, .54, .60, .66], 84, part=.72)
            for a in (-9.5, 9.5): surf(lambda u, v, a=a, M=M, c=c: c + M @ Vector((a + .9 * math.sin(v * T), (13.6 + .6 * math.cos(v * T)) * math.cos(u * T), (13.6 + .6 * math.cos(v * T)) * math.sin(u * T))), 96, 10, (85, 4), BRONZE, True)
            rod((5 * x, y, 5 * z), (11 * x, y, 11 * z), 4.2, DARK, 40)
    o, f = turned([(58, 6), (60, 15), (66, 18), (78, 18), (82, 13), (83, 6)], PEARL, power=4, seg=96); band(f, .36, .42, DEEP); windows(f, [.5, .6], 60)
    coil(82, 118, 15, 4)
    for k in range(4): t = T / 4 * (k + .5); nozzle(17 * math.cos(t), 80, 17 * math.sin(t), 4.6)
    bay((0, 71, 18.3), (16, 8), Matrix.Rotation(math.pi / 2, 4, "X"))


def arc():
    """A long curved wall of homes that flies broadside, so that everyone aboard looks ahead. It shelters the drive behind it."""
    R, C, half = 104, Vector((0, 62, 0)), 1.06
    def wall(u, v):
        a = (v - .5) * 2 * half; end = min(1, (1 - abs(v - .5) * 2) / .10); g = math.sin(end * math.pi / 2) ** .6 if end > 0 else 0
        e = lambda q, p: math.copysign(abs(q) ** p, q); t = u * T
        r = R + 10.5 * g * e(math.cos(t), .55); z = (25 - 5 * abs(v - .5) * 2) * g * e(math.sin(t), .62)
        return C + Vector((r * math.sin(a), -r * math.cos(a), z))
    surf(wall, 96, 150, (128, 220), PEARL, True)
    bm = [.13 + .0072 * k for k in range(104)]
    windows(wall, bm, 84, part=.62, across=True, where=lambda u, v: u < .17 or u > .83 or .36 < u < .64)
    for z in (-1, 1):
        def stripe(u, v, z=z): p = wall((.165 + .05 * u) if z > 0 else (.785 + .05 * u), .10 + .80 * v); d = (p - C); d.z = 0; return p + d.normalized() * .25 + Vector((0, 0, z * .25))
        surf(stripe, 8, 120, (7, 170), DEEP)
    o, f = turned([(-36, 8), (-34, 17), (-24, 21), (16, 19), (26, 13), (28, 7)], PEARL, power=3.4, seg=96, twist=T / 8); windows(f, [.40 + .035 * k for k in range(8)], 90, part=.6); band(f, .37, .385, BRONZE)
    rod((0, -54.5, 0), (0, -50, 0), 13, BRONZE, 64); rod((0, -55, 0), (0, -53, 0), 11, DARK, 64); rod((0, -55.4, 0), (0, -54, 0), 3, BLUE_LIGHT, 40)
    coil(27, 104, 10.5, 8)
    for s in (-1, 1):
        for z in (-9, 9): rod((s * 12, 8, z), (s * 62, -14, z), 2, BRONZE); rod((s * 9, 84, z * .5), (s * 76, 2, z), 1.3, DARK)
        for z in (-9, 9): nozzle(s * 14.5, 23, z, 4.4)
    bay((0, -4, 20.8), (16, 9), Matrix.Rotation(math.pi / 2, 4, "X"))


SHIPS = dict(hand=hand, heart=heart, train=train, arc=arc)
for name in pick:
    bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene
    PEARL = mat("Pearl", (.62, .64, .66), .3, .42, panels=(11, 6)); WHITE = mat("White", (.74, .74, .72), .2, .5, panels=(9, 6)); DEEP = mat("Deep blue", (.02, .075, .20), .3, .4, panels=(11, 6)); BRONZE = mat("Bronze", (.48, .27, .12), .95, .34); DARK = mat("Dark", (.045, .05, .06), .7, .45)
    WARM = mat("Cabin light", (1, .72, .42), 0, .5, 3.2); BLUE_LIGHT = mat("Drive", (.10, .30, 1), 0, .5, 7); BAY = mat("Bay", (.35, .58, 1), 0, .5, 2.2)
    SHIPS[name]()
    w = bpy.data.worlds.new("W"); sc.world = w; w.use_nodes = True; nt = w.node_tree; bg = nt.nodes["Background"]
    co, vo, ra = nt.nodes.new("ShaderNodeTexCoord"), nt.nodes.new("ShaderNodeTexVoronoi"), nt.nodes.new("ShaderNodeValToRGB"); vo.inputs["Scale"].default_value = 210; ra.color_ramp.elements[0].color = (1, 1, 1, 1); ra.color_ramp.elements[1].position = .06; ra.color_ramp.elements[1].color = (.0035, .005, .010, 1)
    nt.links.new(co.outputs["Generated"], vo.inputs["Vector"]); nt.links.new(vo.outputs["Distance"], ra.inputs[0]); nt.links.new(ra.outputs[0], bg.inputs[0]); bg.inputs[1].default_value = 1
    def sun(d, e, c, a=.02):
        l = bpy.data.lights.new("S", "SUN"); l.energy, l.color, l.angle = e, c, a; o = bpy.data.objects.new("S", l); o.rotation_euler = (-Vector(d)).to_track_quat("-Z", "Y").to_euler(); bpy.context.collection.objects.link(o)
    sun((1.0, -1.1, 1.15), 4.2, (1, .95, .88)); sun((-.9, .8, .2), 1.5, (.45, .6, 1)); sun((-.3, -.9, -.8), .22, (.6, .7, 1))
    cam = bpy.data.objects.new("C", bpy.data.cameras.new("C")); bpy.context.collection.objects.link(cam); sc.camera = cam; cam.data.clip_end = 5000; cam.data.lens = 50
    d = Vector((.86, .78, .34) if BACK else (.80, -.95, .46)).normalized(); pts = [o.matrix_world @ Vector(c) for o in sc.objects if o.type == "MESH" for c in o.bound_box]; cam.location = d * 300; cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    sc.render.resolution_x, sc.render.resolution_y = 1600, 900; bpy.context.view_layer.update()
    at, _ = cam.camera_fit_coords(bpy.context.evaluated_depsgraph_get(), [x for p in pts for x in p]); cam.location = at + d * 22
    sc.render.engine = "CYCLES"; sc.cycles.device = "GPU"; p = bpy.context.preferences.addons["cycles"].preferences; p.compute_device_type = "OPTIX"; p.get_devices()
    for q in p.devices: q.use = q.type == "OPTIX"
    sc.cycles.samples = 96; sc.cycles.use_denoising = True; sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Medium High Contrast"
    sc.render.filepath = f"{OUT}/{name}{'_back' if BACK else ''}.png"; bpy.ops.render.render(write_still=True); print("SHAPE", name)
