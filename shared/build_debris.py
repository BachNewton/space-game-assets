"""Builds the shared wreckage: torn hull, deck, frame, pipe and machinery pieces that suit any culture's ships.

    python ..\\tools\\run_blender.py build_debris.py [--only name,name] [--draft] [--render]

--render alone only renders from the finished .glb files. Meters, origin at the middle of each piece. Everything
shares three tiling materials. Soot near torn edges is painted as a vertex color that multiplies the base color.
"""
import math
import os
import random
import sys
import tempfile

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector, geometry, noise

HERE = os.path.dirname(os.path.abspath(__file__))
OUT, RENDERS = os.path.join(HERE, "debris"), os.path.join(HERE, "renders")
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
DRAFT = "--draft" in ARGS
TEMP = tempfile.mkdtemp()
PAINT, METAL, LINER, BLACK, COPPER, GLASS = range(6)
METERS = (4.0, 2.0, 2.0, 1.0, 1.0, 1.0)          # how much surface one texture tile covers
smooth = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
rgb = lambda *c: np.array(c, np.float32)
mix = lambda a, b, t: a + (b - a) * t[..., None]
to_srgb = lambda c: np.where(c <= .0031308, c * 12.92, 1.055 * np.clip(c, 1e-6, 1) ** (1 / 2.4) - .055)


# ---------------------------------------------------------------- textures and materials
def flow(h, w, scale, seed, stretch=1.0):
    """Seamless noise, zero mean and unit spread."""
    fy, fx = np.meshgrid(np.fft.fftfreq(h) * h, np.fft.fftfreq(w) * w, indexing="ij")
    f = np.hypot(fy * stretch, fx)
    amp = np.where(f > 0, 1 / (1 + (f / scale) ** 2) ** 1.0, 0)
    n = np.fft.ifft2(amp * np.exp(1j * np.random.default_rng(seed).uniform(0, 2 * np.pi, (h, w)))).real
    return ((n - n.mean()) / n.std()).astype(np.float32)


def save_image(name, px, data):
    h, w = px.shape[:2]
    out = np.ones((h, w, 4), np.float32)
    out[..., :3] = np.clip(px, 0, 1)
    img = bpy.data.images.new(name, w, h)
    img.colorspace_settings.name = "Non-Color" if data else "sRGB"
    img.pixels.foreach_set(out.ravel())
    path = os.path.join(TEMP, name + ".jpg")
    img.filepath_raw, img.file_format = path, "JPEG"
    img.save(quality=92)
    bpy.data.images.remove(img)
    return path


def sheet_images():
    """Three materials, each as color, normal and occlusion/roughness/metal maps, tiling in both directions."""
    w, made = 1024, {}
    y, x = np.meshgrid(np.arange(w) / w, np.arange(w) / w, indexing="ij")
    line = lambda c, at, wide: np.exp(-(((c - at + .5) % 1 - .5) / wide) ** 2)

    def keep(name, height, strength, color, rough, metal, shade):
        n = np.stack([-(np.roll(height, -1, 1) - np.roll(height, 1, 1)) * strength, -(np.roll(height, -1, 0) - np.roll(height, 1, 0)) * strength, np.ones_like(height)], -1)
        n /= np.linalg.norm(n, axis=-1, keepdims=True)
        made[name] = [save_image(f"debris_{name}_color", to_srgb(np.clip(color, 0, 1)), False), save_image(f"debris_{name}_normal", n * .5 + .5, True),
                      save_image(f"debris_{name}_orm", np.stack([shade, np.clip(rough, .1, 1), np.clip(metal, 0, 1)], -1), True)]

    # painted hull: 4 m of plating with seams, fasteners and worn paint
    seams = np.maximum.reduce([line(y, 0, .0022), line(y, .5, .0022), line(x, 0, .0022) * (y < .5), line(x, .62, .0022) * (y >= .5), line(x, .31, .0016) * (y < .5)])
    bolts = np.zeros_like(x)
    for row in (.018, .482, .518, .982):
        for k in range(24):
            bolts = np.maximum(bolts, smooth(.0042, .0028, np.hypot(x - (k + .5) / 24, y - row)))
    wear, scratch = flow(w, w, 9, 1), flow(w, w, 60, 2, .08)
    chip = smooth(1.5, 1.9, wear + .35 * flow(w, w, 70, 3) + 1.1 * seams)
    c = rgb(.50, .51, .52) * (1 + .035 * wear + .02 * scratch)[..., None]
    c *= np.where((y < .5) & (x < .31), .86, 1)[..., None]
    c = mix(c, rgb(.24, .24, .25), chip)
    c *= (1 - .75 * seams)[..., None]
    keep("paint", -1.0 * seams + .5 * bolts - .15 * chip, 2.2, c, .46 + .05 * wear + .06 * scratch - .06 * chip, .28 + .62 * chip, 1 - .6 * seams)
    # bare structure: rolled metal, heat-stained in places
    grain, stain = flow(w, w, 90, 5, .05), flow(w, w, 5, 6)
    c = rgb(.36, .355, .35) * (1 + .08 * grain)[..., None]
    c = mix(c, rgb(.27, .20, .15), .65 * smooth(.6, 1.9, stain))
    c = mix(c, rgb(.18, .21, .30), .55 * smooth(.8, 2.0, -stain))
    keep("metal", .10 * grain + .05 * flow(w, w, 30, 7), 1.5, c, .38 + .05 * grain + .08 * stain, np.full_like(x, .93), np.ones_like(x))
    # insulation blanket: quilted, foil-backed, pinned in rows
    q = np.abs(np.sin(math.pi * 8 * x)) * np.abs(np.sin(math.pi * 8 * y))
    crease = flow(w, w, 22, 8)
    c = mix(rgb(.20, .145, .070), rgb(.46, .355, .19), np.clip(q ** .5 * .8 + .1 * crease, 0, 1))
    keep("liner", 9 * q ** .5 + 1.0 * crease, .55, c, .62 + .08 * crease, np.full_like(x, .45), np.clip(.5 + q ** .4 * .6, 0, 1))
    return made


def occlusion_group():
    g = bpy.data.node_groups.get("glTF Material Output")
    if not g:
        g = bpy.data.node_groups.new("glTF Material Output", "ShaderNodeTree")
        g.interface.new_socket("Occlusion", in_out="INPUT", socket_type="NodeSocketFloat")
    return g


def textured(name, paths):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt, b = m.node_tree, m.node_tree.nodes["Principled BSDF"]
    t = []
    for k, path in enumerate(paths):
        node = nt.nodes.new("ShaderNodeTexImage")
        node.image = bpy.data.images.load(path, check_existing=True)
        node.image.name = os.path.basename(path)[:-4]
        node.image.colorspace_settings.name = "Non-Color" if k else "sRGB"
        if not node.image.packed_file:
            node.image.pack()
        t.append(node)
    soot, mul = nt.nodes.new("ShaderNodeVertexColor"), nt.nodes.new("ShaderNodeMix")
    soot.layer_name = "Soot"
    mul.data_type, mul.blend_type = "RGBA", "MULTIPLY"
    mul.inputs["Factor"].default_value = 1
    nt.links.new(t[0].outputs["Color"], mul.inputs[6])
    nt.links.new(soot.outputs["Color"], mul.inputs[7])
    nt.links.new(mul.outputs[2], b.inputs["Base Color"])
    n = nt.nodes.new("ShaderNodeNormalMap")
    nt.links.new(t[1].outputs["Color"], n.inputs["Color"])
    nt.links.new(n.outputs["Normal"], b.inputs["Normal"])
    split, ao = nt.nodes.new("ShaderNodeSeparateColor"), nt.nodes.new("ShaderNodeGroup")
    ao.node_tree = occlusion_group()
    nt.links.new(t[2].outputs["Color"], split.inputs["Color"])
    nt.links.new(split.outputs["Red"], ao.inputs["Occlusion"])
    nt.links.new(split.outputs["Green"], b.inputs["Roughness"])
    nt.links.new(split.outputs["Blue"], b.inputs["Metallic"])
    return m


def plain(name, color, metallic, rough):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Metallic"].default_value, b.inputs["Roughness"].default_value = metallic, rough
    return m


# ---------------------------------------------------------------- shaping
class Piece:
    """One piece of wreckage under construction. Soot is stored per vertex: 1 clean, 0 burnt black."""
    def __init__(self, seed):
        self.bm, self.r = bmesh.new(), random.Random(seed)
        self.soot = self.bm.verts.layers.float.new("soot")
        self.hulls = []

    def vert(self, p, soot=1.0):
        v = self.bm.verts.new(p)
        v[self.soot] = soot
        return v

    def face(self, verts, mat, soft=False):
        try:
            f = self.bm.faces.new(verts)
        except ValueError:
            return
        f.material_index, f.smooth = mat, soft

    def torn(self, w, h, tear=(1, 1, 1, 1), deep=.5, step=.16):
        """Outline of a w by h plate. Each side (bottom, right, top, left) is torn by 0 (clean cut) to 1."""
        pts, r, seed = [], self.r, self.r.uniform(0, 99)
        corners = [(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)]
        for s in range(4):
            a, b = Vector(corners[s]), Vector(corners[(s + 1) % 4])
            d = b - a
            inward = Vector((-d.y, d.x)).normalized()
            n = max(2, int(d.length / step))
            for k in range(n):
                t = (k + (r.uniform(-.3, .3) if 0 < k else 0)) / n
                at = a + d * t
                ends = min(1, 4 * min(t + tear[s - 1] * .25, 1 - t + tear[(s + 1) % 4] * .25))
                n1 = noise.noise((at.x * .55 + seed, at.y * .55, 3)) * .9 + .45
                n2 = abs(noise.noise((at.x * 2.1, at.y * 2.1 + seed, 7))) * .55
                spike = r.uniform(-.30, .38) if k % 2 else 0
                at = at + inward * max(-.12, (n1 + n2 + spike * .55) * deep * tear[s] * ends)
                pts.append(at)
        return pts

    def plate(self, outline, shape, thick, mats, holes=(), grid=.4, curl=0.0, burn=.7, lift=0.0, clean=()):
        """A torn sheet. shape(u, v) gives a point, and thickness runs along the sheet's normal. mats: outside, inside, edge."""
        r, edge = self.r, np.array([p[:2] for p in outline])
        lo, hi = edge.min(0), edge.max(0)
        inner = []
        loops = [outline, *holes]
        rims = np.concatenate([np.array([p[:2] for p in l]) for l in loops])
        for i in range(int((hi[0] - lo[0]) / grid) + 1):
            for j in range(int((hi[1] - lo[1]) / grid) + 1):
                p = np.array((lo[0] + (i + r.uniform(-.25, .25)) * grid, lo[1] + (j + r.uniform(-.25, .25)) * grid))
                if np.hypot(*(rims - p).T).min() > grid * .45:
                    inner.append(Vector(p))
        verts, edges = [], []
        for l in loops:
            start = len(verts)
            verts += [Vector(p[:2]) for p in l]
            edges += [(start + k, start + (k + 1) % len(l)) for k in range(len(l))]
        res = geometry.delaunay_2d_cdt(verts + inner, edges, [], 0, 1e-5)
        co, tri = np.array([tuple(v) for v in res[0]]), res[2]

        def inside(p, loop):
            q, hit = np.array([v[:2] for v in loop]), False
            for a, b in zip(q, np.roll(q, -1, 0)):
                if (a[1] > p[1]) != (b[1] > p[1]) and p[0] < (b[0] - a[0]) * (p[1] - a[1]) / (b[1] - a[1]) + a[0]:
                    hit = not hit
            return hit

        tri = [t for t in tri if inside(co[list(t)].mean(0), outline) and not any(inside(co[list(t)].mean(0), h) for h in holes)]
        tri = [t if np.cross(co[t[1]] - co[t[0]], co[t[2]] - co[t[0]]) > 0 else t[::-1] for t in tri]
        used = sorted({i for t in tri for i in t})
        rim = np.array([p[:2] for p in outline if not any(f(p) for f in clean)] or [(1e9, 1e9)])
        front, back = {}, {}
        for i in used:
            u, v = co[i]
            p, a, b = Vector(shape(u, v)), Vector(shape(u + .02, v)), Vector(shape(u, v + .02))
            n = (a - p).cross(b - p).normalized()
            far = float(np.hypot(rim[:, 0] - u, rim[:, 1] - v).min())
            bend = curl * math.exp(-far / .45) * (noise.noise((u * .7, v * .7, 2.2)) * 2.2 + .35)
            s = float(np.clip((far + .55 * burn * noise.noise((u * 1.3, v * 1.3, 5))) / max(burn, .01), 0, 1))
            s = .10 + .90 * s * s * (3 - 2 * s)
            p = p + n * (lift + bend)
            front[i], back[i] = self.vert(p, s), self.vert(p - n * thick, s * .9)
        count = {}
        for t in tri:
            self.face([front[i] for i in t], mats[0], True)
            self.face([back[i] for i in reversed(t)], mats[1], True)
            for k in range(3):
                e = (t[k], t[(k + 1) % 3])
                count[e] = count.get(e, 0) + 1
        for a, b in count:
            if (b, a) not in count:
                self.face([front[b], front[a], back[a], back[b]], mats[2])

    def sweep(self, path, section, mat, up=(0, 0, 1), jag=.0, burn=.5, soft=False, cap=True, twist=0.0):
        """Runs a cross-section along a path. jag roughens both ends as if snapped."""
        path, rows, run = [Vector(p) for p in path], [], [0.0]
        for a, b in zip(path, path[1:]):
            run.append(run[-1] + (b - a).length)
        side = None
        for k, p in enumerate(path):
            d = (path[min(k + 1, len(path) - 1)] - path[max(k - 1, 0)]).normalized()
            base = Vector(up) if side is None else side.cross(d)
            side = d.cross(base).normalized() if side is None or soft is False else (side - d * side.dot(d)).normalized()
            t = side.cross(d).normalized()
            a = twist * run[k] / run[-1]
            row = []
            for x, y in section:
                q = p + side * (x * math.cos(a) - y * math.sin(a)) + t * (x * math.sin(a) + y * math.cos(a))
                if k in (0, len(path) - 1) and jag:
                    q += d * self.r.uniform(-jag, jag)
                s = min(1, min(run[k], run[-1] - run[k]) / burn) if jag else 1
                row.append(self.vert(q, .12 + .88 * s))
            rows.append(row)
        n = len(section)
        for a, b in zip(rows, rows[1:]):
            for i in range(n):
                self.face([a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]], mat, soft)
        if cap:
            self.face(rows[0][::-1], mat)
            self.face(rows[-1], mat)

    def pipe(self, path, radius, wall, mat, seg=14, jag=.12, inside=METAL, flare=.0, burn=.5):
        """An open tube with a real wall, ripped at both ends."""
        path, r = [Vector(p) for p in path], self.r
        run = [0.0]
        for a, b in zip(path, path[1:]):
            run.append(run[-1] + (b - a).length)
        side, outer, inner = None, [], []
        tear = [[r.uniform(-jag, jag) + jag * .8 * math.sin(3 * 2 * math.pi * i / seg + e) for i in range(seg)] for e in (0, 2)]
        for k, p in enumerate(path):
            d = (path[min(k + 1, len(path) - 1)] - path[max(k - 1, 0)]).normalized()
            side = d.orthogonal().normalized() if side is None else (side - d * side.dot(d)).normalized()
            t = d.cross(side)
            end = 0 if k == 0 else 1 if k == len(path) - 1 else None
            for rows, rad in ((outer, radius), (inner, radius - wall)):
                row = []
                for i in range(seg):
                    a = 2 * math.pi * i / seg
                    q = side * math.cos(a) + t * math.sin(a)
                    grow = 1 + (flare * (1 + tear[end][i] / max(jag, .01)) if end is not None else 0)
                    at = p + q * rad * grow
                    if end is not None:
                        at += d * tear[end][i] * (1 if end else -1)
                    row.append(self.vert(at, .12 + .88 * min(1, min(run[k], run[-1] - run[k]) / burn)))
                rows.append(row)
        for k in range(len(path) - 1):
            for i in range(seg):
                j = (i + 1) % seg
                self.face([outer[k][i], outer[k][j], outer[k + 1][j], outer[k + 1][i]], mat, True)
                self.face([inner[k][j], inner[k][i], inner[k + 1][i], inner[k + 1][j]], inside, True)
        for k, flip in ((0, True), (-1, False)):
            for i in range(seg):
                j = (i + 1) % seg
                q = [outer[k][i], outer[k][j], inner[k][j], inner[k][i]]
                self.face(q[::-1] if flip else q, METAL)

    def cable(self, start, heading, size, radius, mat=BLACK, steps=16, wild=.55, tip=COPPER):
        """A cable drifting free from where it was cut, with bare wire at its end."""
        p, d, path = Vector(start), Vector(heading).normalized(), [Vector(start)]
        bias = Vector((self.r.gauss(0, 1), self.r.gauss(0, 1), self.r.gauss(0, 1)))
        for _ in range(steps):
            bias = bias * .75 + Vector((self.r.gauss(0, 1), self.r.gauss(0, 1), self.r.gauss(0, 1))) * .5
            d = (d + bias * wild * .35).normalized()
            p = p + d * size / steps
            path.append(p.copy())
        ring = lambda q: [(q * math.cos(2 * math.pi * i / 6), q * math.sin(2 * math.pi * i / 6)) for i in range(6)]
        self.sweep(path, ring(radius), mat, up=d.orthogonal(), soft=True)
        for _ in range(4):
            q = (d + Vector((self.r.gauss(0, .5), self.r.gauss(0, .5), self.r.gauss(0, .5)))).normalized()
            self.sweep([p - d * .02, p + d * radius * 2.5, p + d * radius * 2 + q * radius * 7], ring(radius * .28)[::2], tip, up=q.orthogonal(), soft=True)

    def block(self, m, size, mat, soot=1.0, bevel=.02):
        made = bmesh.ops.create_cube(self.bm, size=1, matrix=m @ Matrix.Diagonal((*size, 1)))["verts"]
        faces = {f for v in made for f in v.link_faces}
        for v in made:
            v[self.soot] = soot
        for f in faces:
            f.material_index = mat
        if bevel:
            edges = {e for v in made for e in v.link_edges}
            bmesh.ops.bevel(self.bm, geom=list(edges), offset=bevel, segments=1, affect="EDGES", material=mat)

    def rod(self, a, b, r, mat, seg=10, soot=1.0, r2=None):
        a, b = Vector(a), Vector(b)
        d = b - a
        m = Matrix.Translation((a + b) / 2) @ d.to_track_quat("Z", "Y").to_matrix().to_4x4()
        made = bmesh.ops.create_cone(self.bm, cap_ends=True, segments=seg, radius1=r, radius2=r if r2 is None else r2, depth=d.length, matrix=m)["verts"]
        for v in made:
            v[self.soot] = soot
            for f in v.link_faces:
                f.material_index, f.smooth = mat, len(f.verts) == 4

    def finish(self, name, mats, hull_parts=1, axis=0):
        """Centers the piece, then adds UVs in meters, soot colors and collision."""
        bm = self.bm
        bmesh.ops.triangulate(bm, faces=bm.faces)
        co = np.array([v.co for v in bm.verts])
        mid = Vector((co.min(0) + co.max(0)) / 2)
        for v in bm.verts:
            v.co -= mid
        bm.normal_update()
        uv, col = bm.loops.layers.uv.new("UVMap"), bm.loops.layers.float_color.new("Soot")
        for f in bm.faces:
            a = max(range(3), key=lambda k: abs(f.normal[k]))
            for loop in f.loops:
                c, s = loop.vert.co, loop.vert[self.soot]
                loop[uv].uv = (c[(a + 1) % 3] / METERS[f.material_index], c[(a + 2) % 3] / METERS[f.material_index])
                loop[col] = (s, s ** 1.08, s ** 1.16, 1)
        bm.verts.layers.float.remove(self.soot)
        me = bpy.data.meshes.new(name)
        bm.to_mesh(me)
        bm.free()
        for m in mats:
            me.materials.append(m)
        me.color_attributes.active_color_name = "Soot"
        me.color_attributes.render_color_index = 0
        root = bpy.data.objects.new(f"Debris_{name}", None)
        ob = bpy.data.objects.new(name, me)
        for o in (root, ob):
            bpy.context.collection.objects.link(o)
        ob.parent = root
        mod = ob.modifiers.new("sharp", "EDGE_SPLIT")    # hard corners stay hard in every engine
        mod.split_angle = math.radians(38)
        co = np.array([v.co for v in me.vertices])
        cuts = np.linspace(co[:, axis].min(), co[:, axis].max(), hull_parts + 1)
        for k in range(hull_parts):
            part = co[(co[:, axis] >= cuts[k] - .05) & (co[:, axis] <= cuts[k + 1] + .05)]
            hull(f"Collision_{name}" + (f"_{k + 1:02d}" if hull_parts > 1 else ""), part, root)
        return ob


def hull(name, pts, parent, most=40):
    k = np.arange(most) + .5
    z, a = 1 - 2 * k / most, k * math.pi * (1 + 5 ** .5)
    dirs = np.stack([np.sqrt(1 - z * z) * np.cos(a), np.sqrt(1 - z * z) * np.sin(a), z], 1)
    size = np.maximum(np.ptp(pts, axis=0), .05)
    pts = pts[np.unique(((pts - pts.mean(0)) / size @ dirs.T).argmax(0))]
    bm = bmesh.new()
    for p in pts:
        bm.verts.new(p.tolist())
    res = bmesh.ops.convex_hull(bm, input=bm.verts)
    bmesh.ops.delete(bm, geom=list({g for g in res["geom_interior"] + res["geom_unused"] if isinstance(g, bmesh.types.BMVert)}), context="VERTS")
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    o.parent = parent


def i_beam(w, h, t):
    a, b, c = w / 2, h / 2, t / 2
    return [(-a, -b), (a, -b), (a, -b + t), (c, -b + t), (c, b - t), (a, b - t), (a, b), (-a, b), (-a, b - t), (-c, b - t), (-c, -b + t), (-a, -b + t)]


channel = lambda w, h, t: [(-w / 2, 0), (w / 2, 0), (w / 2, h), (w / 2 - t, h), (w / 2 - t, t), (-w / 2 + t, t), (-w / 2 + t, h), (-w / 2, h)]
bow = lambda R: (lambda u, v: (R * math.sin(u / R), v, R * math.cos(u / R) - R))       # a sheet rolled around Y
steps = lambda a, b, n: [Vector(a).lerp(Vector(b), k / n) for k in range(n + 1)]
at = lambda x=0, y=0, z=0, rx=0, ry=0, rz=0: Matrix.Translation((x, y, z)) @ Euler((rx, ry, rz)).to_matrix().to_4x4()


def frames(p, R, xs, ys, w, h, depth=.34, seed=0):
    """Ribs (around) and stringers (along) inside a curved plate, their snapped ends sticking out."""
    r, s = random.Random(seed), bow(R)
    for y in ys:
        a, b = -w / 2 - r.uniform(-.8, .5), w / 2 + r.uniform(-.8, .5)
        path = [Vector(s(u, y)) - Vector((math.sin(u / R), 0, math.cos(u / R))) * (.20 + depth / 2) for u in np.linspace(a, b, 14)]
        path[0] += Vector((0, r.uniform(-.2, .2), -r.uniform(0, .5)))
        path[-1] += Vector((0, r.uniform(-.2, .2), -r.uniform(0, .5)))
        p.sweep(path, i_beam(.16, depth, .025), METAL, up=(0, 0, 1), jag=.09, burn=.9)
    for x in xs:
        a, b = -h / 2 - r.uniform(-.9, .3), h / 2 + r.uniform(-.9, .3)
        path = [Vector(s(x, v)) - Vector((math.sin(x / R), 0, math.cos(x / R))) * .20 for v in np.linspace(a, b, 8)]
        p.sweep(path, channel(.10, .12, .018), METAL, up=(0, 0, -1), jag=.06, burn=.7)


# ---------------------------------------------------------------- the pieces
def hull_plate_large(p):
    s = bow(11)
    p.plate(p.torn(9, 6, deep=.95), s, .05, (PAINT, METAL, METAL), curl=.22, burn=1.2)
    p.plate(p.torn(7.4, 4.6, deep=1.0), s, .10, (LINER, LINER, LINER), lift=-.07, curl=-.10, burn=.8)
    frames(p, 11, (-3.2, -1.6, 0, 1.6, 3.2), (-2.1, -.2, 1.7), 8.6, 5.6, seed=4)
    for k in range(4):
        p.cable((-3 + k * 1.9, -.9 + .5 * k, -.62), (.3, -.3 + .2 * k, -1), 1.6, .028)


def hull_plate_window(p):
    s, holes = bow(14), []
    for x in (-1.35, 0, 1.35):                   # three windows on one deck, 0.5 by 0.9 m
        holes.append([(x + .25 * math.copysign(abs(math.cos(a)) ** .5, math.cos(a)), .1 + .45 * math.copysign(abs(math.sin(a)) ** .5, math.sin(a))) for a in np.linspace(0, 2 * math.pi, 21)[:-1]])
    p.plate(p.torn(5.4, 4.0, deep=.7), s, .06, (PAINT, METAL, METAL), holes=holes, grid=.34, curl=.16, burn=.9)
    p.plate(p.torn(4.7, 3.3, (1, 1, .4, 1), deep=.5), s, .05, (METAL, PAINT, METAL), holes=holes, grid=.34, lift=-.26, curl=-.06, burn=.6)
    for k, h in enumerate(holes):
        n = len(h)
        ring = lambda grow, z: [p.vert(Vector(s(h[i][0] + (h[i][0] - sum(q[0] for q in h) / n) * grow, h[i][1] + (h[i][1] - .1) * grow)) + Vector((0, 0, z)), .8) for i in range(n)]
        rows = [ring(.34, .0), ring(.30, .05), ring(.02, .05), ring(-.02, -.33), ring(.24, -.33), ring(.28, -.30)]
        for a, b in zip(rows, rows[1:]):
            for i in range(n):
                p.face([a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]], METAL, True)
        if k != 1:                               # one pane survives, one is broken, one is gone
            keep = range(n) if k == 0 else range(3, 14)
            rim = [p.vert(Vector(s(h[i][0] * 1.0, h[i][1])) + Vector((0, 0, -.12)), 1) for i in keep]
            if k == 0:
                p.face(rim, GLASS)
            else:
                shards = [p.vert(Vector(s(h[i][0] + (1.35 - h[i][0]) * (.55 + .3 * (j % 2)), h[i][1] + (.1 - h[i][1]) * (.45 + .4 * (j % 2)))) + Vector((0, 0, -.12)), 1) for j, i in enumerate(keep)]
                for j in range(len(rim) - 1):
                    p.face([rim[j], rim[j + 1], shards[j + 1], shards[j]], GLASS)
    frames(p, 14, (-2.1, 2.1), (-1.15, 1.35), 5.2, 3.6, .16, 8)


def hull_edge(p):
    """The leading edge of a wing or prow: a tight curve with a buried spar."""
    def s(u, v):
        a = np.clip(u / 1.15, -1.75, 1.75)
        x = 1.15 * math.sin(a) + (u - a * 1.15) * math.cos(1.75) * (1 if u > 0 else 1)
        rest = abs(u) - 1.15 * 1.75
        z = 1.15 * math.cos(a) - (max(rest, 0) * math.sin(1.75))
        taper = 1 - .045 * (v + 3.2)
        return (x * taper, v + .10 * z, z * taper)
    p.plate(p.torn(6.4, 6.6, deep=.9), s, .07, (PAINT, METAL, METAL), grid=.36, curl=.22, burn=1.0)
    for y in (-2.0, -.6, .8, 2.1):               # nose ribs with a lightening hole
        rim = [Vector(s(u, y)) * .985 for u in np.linspace(-2.6, 2.6, 22)]
        rim = [q + Vector((0, y - q.y, 0)) for q in rim]
        inner = [Vector((q.x * .62, y, q.z * .62 - .1)) for q in rim]
        for d in (-.02, .02):
            a, b = [p.vert(q + Vector((0, d, 0)), .55) for q in rim], [p.vert(q + Vector((0, d, 0)), .4) for q in inner]
            for i in range(21):
                q = [a[i], a[i + 1], b[i + 1], b[i]]
                p.face(q if d < 0 else q[::-1], METAL)
    p.sweep(steps((0, -3.4, .1), (.1, 3.2, .15), 8), i_beam(.34, 1.3, .05), METAL, jag=.2, burn=1.2)
    p.pipe([(-.5, -2.9, .3), (-.5, 0, .3), (-.45, 2.7, .25)], .11, .015, COPPER, 10)
    p.cable((.4, -2.6, .2), (0, -1, -.4), 1.8, .035)


def deck_section(p):
    """A slice through two decks: floors, frames, a corridor wall and the outer hull."""
    s = bow(16)
    for z, w, h, k in ((0, 7.6, 5.0, 0), (3.0, 6.6, 4.4, 1)):
        flat = lambda u, v, z=z: (u, v, z + .05 * noise.noise((u * .5, v * .5, z)))
        p.plate(p.torn(w, h, (1, 1, .15, 1), deep=.9), flat, .05, (METAL, METAL, METAL), grid=.45, curl=.16, burn=1.1)
        p.plate(p.torn(w - .7, h - .5, (1, 1, .1, 1), deep=1.0), flat, .04, (PAINT, PAINT, PAINT), grid=.5, lift=-.32, curl=-.12, burn=.9)
        for x in np.linspace(-w / 2 + .7, w / 2 - .7, 6):
            p.sweep(steps((x, -h / 2 + p.r.uniform(.2, .9), z - .19), (x + p.r.uniform(-.1, .1), h / 2 - .1, z - .19), 5), i_beam(.10, .24, .018), METAL, jag=.1, burn=.8)
        for y in (-1.0, .9):
            p.sweep(steps((-w / 2 + p.r.uniform(-.4, .5), y, z - .18), (w / 2 + p.r.uniform(-.6, .3), y, z - .18), 8), i_beam(.12, .22, .02), METAL, jag=.12)
    wall = lambda u, v: (u, 2.35 + .015 * u * u, 1.5 + v)       # outer hull stands along the far side
    p.plate([(-q[0], q[1]) for q in p.torn(7.8, 4.9, (.9, 1, .9, 1), deep=.8)][::-1], lambda u, v: wall(u, v), .06, (METAL, PAINT, METAL), curl=-.2, burn=1.1)
    for x in (-2.6, -.5, 1.6, 3.0):
        p.sweep([(x, 2.18, -.3), (x, 2.2, 1.2), (x + .03, 2.2, 2.6), (x + .15, 2.1, 3.7 + p.r.uniform(-.2, .4))], i_beam(.12, .26, .02), METAL, up=(0, 1, 0), jag=.08)
    p.plate([(q[0], q[1]) for q in p.torn(4.2, 2.6, (.05, 1, .1, .7), deep=.8)], lambda u, v: (u - 1.0, .35, 1.42 + v), .09, (PAINT, PAINT, LINER), grid=.4, curl=.14, burn=.8)
    for y in (1.5, 1.72):
        p.pipe([(-3.3, y, 2.5), (-1, y, 2.5), (1.2, y, 2.5), (2.6, y + .1, 2.42), (3.3, y + .3, 2.1)], .075, .012, METAL if y < 1.6 else COPPER, 10)
    for x in (-3.0, .4, 2.4):
        p.cable((x, -.6, 2.7), (.2, -1, -.6), 1.5, .025)


def beam_bent(p):
    path = [(-3.6 + 7.2 * t, .0 + .5 * math.sin(t * 2.4), .95 * smooth(.45, .75, np.float64(t)) * (t - .4) * 2.4) for t in np.linspace(0, 1, 18)]
    p.sweep(path, i_beam(.42, .60, .045), METAL, jag=.16, burn=1.1, twist=.9)
    q = [Vector(path[6]) + Vector((0, .05, .32)), Vector(path[6]) + Vector((.5, .3, 1.1)), Vector(path[6]) + Vector((.7, .7, 1.7))]
    p.sweep(q, i_beam(.22, .30, .03), METAL, up=(0, 1, 0), jag=.1)
    p.block(at(*path[6]) @ at(0, 0, .30), (.6, .5, .05), METAL)
    for x in (-.2, .2):
        for y in (-.16, .16):
            p.rod(Vector(path[6]) + Vector((x, y, .31)), Vector(path[6]) + Vector((x, y, .38)), .035, METAL, 6)


def truss_broken(p):
    n, w = 9, 1.1
    line = lambda k: Vector((-4.7 + k * 1.05, .10 * max(0, k - 5) ** 2, -.05 * max(0, k - 4) ** 2))
    corner = [Vector((0, math.cos(a) * w * .62, math.sin(a) * w * .62)) for a in (math.pi / 2, math.pi * 7 / 6, math.pi * 11 / 6)]
    ring = lambda q, m=7: [(q * math.cos(2 * math.pi * i / m), q * math.sin(2 * math.pi * i / m)) for i in range(m)]
    for i, c in enumerate(corner):
        last = n - (i * 2 + 1) // 2
        path = [line(k) + c for k in range(last + 1)]
        path[-1] += c * .5 + Vector((-.3, 0, 0))
        p.pipe(path, .085, .014, METAL, 9, jag=.08)
        for k in range(last):
            q = line(k) + c
            p.rod(q - Vector((.12, 0, 0)), q + Vector((.12, 0, 0)), .12, METAL, 9)
            for other in ((i + 1) % 3,):
                a, b = line(k) + corner[other], line(k + 1) + corner[other]
                if p.r.random() > .12 or k < 4:
                    p.sweep(steps(q, a, 2), ring(.045), METAL, up=(1, .1, .2), soft=True)
                if p.r.random() > .15 or k < 4:
                    mid = (q + b) / 2 + Vector((p.r.gauss(0, .04 + .03 * max(0, k - 4)) for _ in range(3)))
                    p.sweep([q, mid, b], ring(.04), METAL, up=(.2, 1, .1), soft=True)
    p.sweep([line(k) + Vector((0, -.05, -.42)) for k in range(7)], ring(.055), BLACK, soft=True)
    p.cable(line(6) + Vector((0, -.05, -.42)), (1, 0, -.6), 2.0, .055)
    p.block(at(*line(2)) @ at(0, 0, -.1), (.9, .6, .5), PAINT, .8, .04)


def pipe_burst(p):
    seg, n, R = 22, 16, .42                      # a pressure main split along its length
    path = [Vector((-2.1 + 4.2 * k / n, .05 * math.sin(k * .4), 0)) for k in range(n + 1)]
    rows = []
    for k, c in enumerate(path):
        open_ = math.exp(-((k - 8.5) / 3.2) ** 2)
        for_row = []
        for i in range(seg + 1):
            a = 2 * math.pi * i / seg + math.pi / 2
            edge = 1 - min(i, seg - i) / (seg / 2)
            spread = open_ * edge ** 3
            r = R * (1 + spread * (1.5 + .5 * p.r.uniform(-.5, .5)))
            a += (spread * .75) * (1 if i < seg / 2 else -1)
            for_row.append([Vector((c.x + p.r.uniform(-.05, .05) * edge ** 4, c.y + math.cos(a) * r_, c.z + math.sin(a) * r_)) for r_ in (r, r - .028)] + [1 - .85 * spread ** .5 * min(1, 2.0 * open_)])
        rows.append(for_row)
    ends = lambda k: .12 if k in (0, n) else 1
    outer = [[p.vert(q[0], q[2] * max(ends(k), .3)) for q in row] for k, row in enumerate(rows)]
    inner = [[p.vert(q[1], q[2] * .6) for q in row] for row in rows]
    for k in range(n):
        for i in range(seg):
            p.face([outer[k][i], outer[k + 1][i], outer[k + 1][i + 1], outer[k][i + 1]], PAINT, True)
            p.face([inner[k][i + 1], inner[k + 1][i + 1], inner[k + 1][i], inner[k][i]], METAL, True)
        for i, f in ((0, 1), (seg, 0)):
            q = [outer[k][i], outer[k + 1][i], inner[k + 1][i], inner[k][i]]
            p.face(q[::-1] if f else q, METAL)
    for k in (0, n):
        for i in range(seg):
            q = [outer[k][i], outer[k][i + 1], inner[k][i + 1], inner[k][i]]
            p.face(q if k == 0 else q[::-1], METAL)
    for x in (-2.1, 2.1):                        # bolted flanges
        p.pipe([(x - .05, .0, 0), (x + .05, .0, 0)], R + .17, .20, METAL, 22, jag=0)
        for i in range(12):
            a = 2 * math.pi * i / 12
            p.rod((x - .09, math.cos(a) * (R + .09), math.sin(a) * (R + .09)), (x + .09, math.cos(a) * (R + .09), math.sin(a) * (R + .09)), .032, METAL, 6)
    p.pipe([(-1.4, 0, -.38), (-1.4, 0, -.9), (-1.2, .1, -1.25), (-.7, .3, -1.35)], .10, .014, METAL, 10)


def pipe_cluster(p):
    for k, (y, z, r, m) in enumerate(((-.42, 0, .20, PAINT), (.02, .06, .13, COPPER), (.36, -.02, .13, METAL), (-.1, .33, .09, METAL), (.22, .34, .06, BLACK))):
        a, b = -2.6 - p.r.uniform(-.5, .4), 2.4 + p.r.uniform(-.7, .5)
        end = Vector((b, y + p.r.uniform(-.5, .5), z + p.r.uniform(-.4, .5)))
        p.pipe([(a, y, z), (-1.5, y, z), (0, y, z), (1.2, y, z), (1.8, y + (end.y - y) * .3, z + (end.z - z) * .3), end], r, .012 + r * .06, m, 14, jag=.07, flare=.06)
    for x in (-1.7, -.2, 1.1):
        p.block(at(x, 0, -.27), (.16, 1.3, .10), METAL)
        p.block(at(x, 0, .52), (.12, 1.1, .05), METAL, .8, .01)
        for y in (-.66, .62):
            p.rod((x, y * .9, -.3), (x, y * .9, .56), .028, METAL, 6)
    p.sweep(steps((-2.3, 0, -.40), (1.9, 0, -.40), 4), i_beam(.3, .16, .02), METAL, jag=.1)


def panel_buckled(p):
    s = lambda u, v: (u, v, .16 * math.sin(u * 2.3 + v) + .22 * smooth(.3, 1.4, np.float64(u + .5 * v)) * (u + .3))
    p.plate(p.torn(2.6, 1.8, (.05, 1, .05, .05), deep=.5, step=.12), s, .025, (PAINT, METAL, METAL), grid=.16, curl=.08, burn=.6)
    for v in (-.6, 0, .6):
        p.sweep([Vector(s(u, v)) - Vector((0, 0, .055)) for u in np.linspace(-1.2, .9, 9)], channel(.09, .05, .01), METAL, up=(0, 0, -1), jag=.03)
    for u in (-1.18, -.4):
        for v in (-.78, .78):
            q = Vector(s(u, v))
            p.rod(q + Vector((0, 0, .0)), q + Vector((0, 0, .03)), .04, METAL, 8)


def radiator_fragment(p):
    s = lambda u, v: (u, v, .25 * smooth(.8, 3.2, np.float64(u)) * (u - .8) + .03 * math.sin(v * 3))
    p.plate(p.torn(6.4, 3.2, (.05, 1, .5, .7), deep=.9), s, .02, (METAL, METAL, METAL), grid=.3, curl=.18, burn=.9)
    for v in np.linspace(-1.45, 1.35, 9):        # coolant channels
        b = 2.7 - p.r.uniform(0, 1.2)
        p.pipe([Vector(s(u, v)) + Vector((0, 0, .045)) for u in np.linspace(-3.0, b, 11)], .045, .008, COPPER, 8, jag=.05)
    p.pipe([(-3.0, -1.9, .05), (-3.0, 0, .05), (-3.0, 1.7, .05)], .17, .02, PAINT, 16, jag=.09)
    for u in (-1.7, .4):
        p.sweep([Vector(s(u, v)) - Vector((0, 0, .11)) for v in np.linspace(-1.6, 1.2, 6)], i_beam(.12, .18, .018), METAL, jag=.07)
    p.block(at(-3.0, -1.0, .05), (.5, .34, .5), METAL, .9, .04)


def cable_tangle(p):
    p.block(at(0, 0, 0, .2, .1, .3), (.9, .62, .34), PAINT, .7, .04)
    p.block(at(.02, .0, .19, .2, .1, .3), (.7, .44, .05), METAL, .7, .01)
    for k in range(13):
        a = 2 * math.pi * k / 13
        d = Vector((math.cos(a), math.sin(a) * .8, p.r.uniform(-.5, .5)))
        p.rod(d * .30, d * .52, .05, METAL, 8, .8)
        p.cable(d * .5, d, p.r.uniform(1.2, 2.6), p.r.choice((.018, .026, .038)), p.r.choice((BLACK, BLACK, COPPER)), 20, .8)


def engine_bell(p):
    seg, n = 40, 12                              # a cracked nozzle with a third of its skirt gone
    prof = lambda t: (.42 + 1.55 * (1 - (1 - t) ** 1.9), -2.6 * t)
    reach = [1 if not 6 < i < 19 else .52 + .22 * abs(noise.noise((i * .9, 3, 1))) + .12 * (i % 2) for i in range(seg)]
    reach = [q - (.03 * p.r.random() if q == 1 else 0) for q in reach]
    for off, m, flip in ((0, METAL, False), (-.05, BLACK, True)):
        rows = []
        for k in range(n + 1):
            row = []
            for i in range(seg):
                r, z = prof(k / n * reach[i])
                a = 2 * math.pi * i / seg
                far = (1 - k / n) * reach[i] * 2.6
                row.append(p.vert(((r + off) * math.cos(a), (r + off) * math.sin(a), z), .15 + .85 * min(1, far / .6) if reach[i] < .95 else .75 + .25 * min(1, far)))
            rows.append(row)
        for a, b in zip(rows, rows[1:]):
            for i in range(seg):
                q = [a[i], b[i], b[(i + 1) % seg], a[(i + 1) % seg]]
                p.face(q[::-1] if flip else q, m, True)
        keep = rows[-1] if not flip else keep_outer
        if not flip:
            keep_outer = rows[-1]
        else:
            for i in range(seg):
                p.face([keep_outer[i], rows[-1][i], rows[-1][(i + 1) % seg], keep_outer[(i + 1) % seg]], METAL)
    for t in (.12, .34, .58):                    # cooling hoops, broken where the skirt is
        r, z = prof(t)
        arc = [i for i in range(20, seg + 7)] if t > .5 else range(seg + 1)
        p.sweep([((r + .05) * math.cos(2 * math.pi * i / seg), (r + .05) * math.sin(2 * math.pi * i / seg), z) for i in arc], [(.05 * math.cos(q), .05 * math.sin(q)) for q in np.linspace(0, 5.24, 6)], METAL, soft=True)
    p.rod((0, 0, -.02), (0, 0, .75), .58, METAL, 24, .9, .50)
    p.rod((0, 0, .75), (0, 0, 1.05), .36, PAINT, 20, .9)
    for k in range(3):                           # sheared gimbal struts and feed lines
        a = 2 * math.pi * k / 3 + .4
        c = Vector((math.cos(a), math.sin(a), 0))
        p.sweep([c * .5 + Vector((0, 0, .5)), c * 1.0 + Vector((0, 0, .95)), c * 1.15 + Vector((0, 0, 1.4 + .3 * k))], i_beam(.13, .16, .025), METAL, up=(0, .3, 1), jag=.08)
        q = Matrix.Rotation(1.0, 3, "Z") @ c
        p.pipe([q * .4 + Vector((0, 0, .5)), q * .75 + Vector((0, 0, .62)), q * .85 + Vector((0, 0, 1.0)), q * .8 + Vector((.1, 0, 1.4))], .075, .012, COPPER, 10)


def bulkhead_hatch(p):
    hole = [(-.55, -1.0), (.55, -1.0)] + [(.55 - .25 + .25 * math.cos(a), .75 + .25 * math.sin(a)) for a in np.linspace(0, math.pi / 2, 5)] + [(-.55 + .25 + .25 * math.cos(a), .75 + .25 * math.sin(a)) for a in np.linspace(math.pi / 2, math.pi, 5)]
    stand = lambda u, v: (u, .05 * noise.noise((u * .6, v * .6, 1)), v)
    p.plate(p.torn(4.6, 3.4, (.5, 1, .8, 1), deep=.75), stand, .10, (PAINT, PAINT, METAL), holes=[hole], grid=.34, curl=.16, burn=.9)
    loop = [Vector((x, -.05, z)) for x, z in hole]
    n = len(loop)
    rows = [[p.vert(Vector((q.x * a, y, q.z * b)), .9) for q in loop] for a, b, y in ((1.24, 1.14, .02), (1.20, 1.11, -.10), (.97, .98, -.10), (.97, .98, .20), (1.20, 1.11, .20), (1.24, 1.14, .10))]
    for a, b in zip(rows, rows[1:] + rows[:1]):
        for i in range(n):
            p.face([a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]], METAL, False)
    turn = at(-.60, -.12, 0) @ at(0, 0, 0, 0, .10, -1.15) @ at(.60, 0, 0)     # the 2 m door hangs from one hinge
    for grow, y0, y1, m in ((1.04, -.07, .0, PAINT), (.78, -.11, -.07, METAL)):
        a, b = [p.vert(turn @ Vector((q.x * grow, y0, q.z * grow)), .85) for q in loop], [p.vert(turn @ Vector((q.x * grow, y1, q.z * grow)), .85) for q in loop]
        p.face(a, m)
        p.face(b[::-1], m)
        for i in range(n):
            p.face([a[(i + 1) % n], a[i], b[i], b[(i + 1) % n]], m)
    p.pipe([turn @ Vector((.0 + .0, -.16, .0)), turn @ Vector((0, -.19, 0))], .20, .03, METAL, 16, jag=0)
    for z in (-.7, .6):
        p.rod((-.62, -.12, z - .1), (-.62, -.12, z + .1), .06, METAL, 10)
    for x in (-1.3, 1.35):
        p.sweep(steps((x, .17, -1.8 - p.r.uniform(-.2, .3)), (x + .06, .17, 1.6 + p.r.uniform(-.3, .3)), 5), i_beam(.16, .26, .022), METAL, up=(0, 1, 0), jag=.1)
    p.cable((1.6, .1, .9), (.3, 1, -.3), 1.6, .03)
    p.block(at(.95, -.10, .1), (.22, .10, .32), BLACK, 1, .02)


def tank_ruptured(p):
    seg, n, R = 30, 18, .95
    def spot(i, k, r):
        t, a = k / n, 2 * math.pi * i / seg
        z = -1.75 + 3.5 * t
        e = min(1, max(0, (abs(z) - .85) / .9))
        rad = r * math.sqrt(max(0, 1 - e * e)) if abs(z) > .85 else r
        away = math.hypot((a - 1.2) * R, (z - .25))
        peel = max(0, 1 - abs(away - .75) / .55)
        return Vector((rad * math.cos(a), rad * math.sin(a), z)), away + .30 * noise.noise((i * .7, k * .7, 4)) + (.10 if (i + k) % 2 else 0), peel
    grid = {}
    for tag, r in (("o", R), ("i", R - .05)):
        for k in range(n + 1):
            for i in range(seg):
                q, away, peel = spot(i, k, r)
                out = Vector((q.x, q.y, 0)).normalized() * peel ** 2 * .42 if away > .62 else Vector()
                grid[tag, i, k] = (p.vert(q + out, .12 + .88 * float(smooth(.65, 1.5, np.float64(away)))), away)
    gone = lambda i, k: min(grid["o", i, k][1], grid["o", (i + 1) % seg, k][1], grid["o", i, k + 1][1], grid["o", (i + 1) % seg, k + 1][1]) < .62
    solid = {(i, k) for k in range(n) for i in range(seg) if not gone(i, k)}
    for i, k in solid:
        j = (i + 1) % seg
        g = lambda t, a, b: grid[t, a, b][0]
        p.face([g("o", i, k), g("o", j, k), g("o", j, k + 1), g("o", i, k + 1)], PAINT, True)
        p.face([g("i", i, k + 1), g("i", j, k + 1), g("i", j, k), g("i", i, k)], METAL, True)
        for (a, b), side in ((((i - 1) % seg, k), ((i, k + 1), (i, k))), ((j, k), ((j, k), (j, k + 1))), ((i, k - 1), ((i, k), (j, k))), ((i, k + 1), ((j, k + 1), (i, k + 1)))):
            if 0 <= b < n and (a, b) not in solid:
                p.face([g("o", *side[1]), g("o", *side[0]), g("i", *side[0]), g("i", *side[1])], METAL)
    bmesh.ops.delete(p.bm, geom=[v for v in p.bm.verts if not v.link_faces], context="VERTS")
    bmesh.ops.remove_doubles(p.bm, verts=p.bm.verts, dist=.0005)
    for z in (-.72, 1.02):
        p.sweep([(1.0 * math.cos(a), 1.0 * math.sin(a), z) for a in np.linspace(2.0, 6.7, 26)], [(-.02, -.07), (.03, -.07), (.03, .07), (-.02, .07)], METAL, up=(0, 0, 1), jag=.05)
    p.rod((0, 0, 1.70), (0, 0, 1.95), .22, METAL, 16)
    p.pipe([(0, 0, 1.9), (0, 0, 2.2), (.12, .1, 2.45), (.45, .3, 2.6)], .09, .012, COPPER, 10)
    for a in (3.4, 5.4):
        c = Vector((math.cos(a), math.sin(a), 0))
        p.sweep([c * .95 + Vector((0, 0, -.72)), c * 1.3 + Vector((0, 0, -.9)), c * 1.55 + Vector((0, 0, -1.3))], i_beam(.12, .18, .02), METAL, up=(0, .2, 1), jag=.07)


def frame_segment(p):
    R, turn = 9.0, np.linspace(-.62, .62, 22)    # part of a ship's main hoop frame
    path = [(R * math.sin(a), .04 * math.sin(a * 5), R * math.cos(a) - R) for a in turn]
    p.sweep(path, i_beam(.36, .9, .05), METAL, jag=.22, burn=1.2)
    for k in range(2, 20, 3):
        d = Vector((math.sin(turn[k]), 0, math.cos(turn[k])))
        for y in (-.13, .13):
            p.block(Matrix.Translation(Vector(path[k])) @ d.to_track_quat("Z", "Y").to_matrix().to_4x4() @ at(0, y, 0), (.05, .20, .78), METAL, .75, 0)
        if k % 2:
            q = Vector(path[k]) + d * .3
            p.sweep(steps(q + Vector((0, -.9 - p.r.uniform(0, .8), 0)), q + Vector((0, .9 + p.r.uniform(0, .8), 0)), 4), channel(.16, .14, .02), METAL, up=d, jag=.07)
    s = lambda u, v: (R * 1.055 * math.sin(u / R / 1.055), v, R * 1.055 * math.cos(u / R / 1.055) - R)
    p.plate([(q[0] - 2.2, q[1]) for q in p.torn(4.2, 2.6, deep=.8)], s, .05, (PAINT, METAL, METAL), curl=.2, burn=.9)


def shard_plate(p):
    p.plate(p.torn(1.5, .95, deep=.35, step=.10), lambda u, v: (u, v, .16 * u * u + .06 * math.sin(v * 5)), .045, (PAINT, METAL, METAL), grid=.17, curl=.10, burn=.4)
    p.sweep([(u, .1, .16 * u * u - .10) for u in np.linspace(-.72, .5, 7)], channel(.09, .07, .012), METAL, up=(0, 0, -1), jag=.05, burn=.3)


def shard_strut(p):
    p.sweep([(-.7, 0, 0), (-.3, 0, .01), (.05, .02, .03), (.35, .10, .12), (.65, .26, .30)], i_beam(.16, .22, .022), METAL, jag=.07, burn=.35, twist=.5)
    p.block(at(-.32, 0, .13), (.26, .22, .03), METAL, .7, .005)


def shard_pipe(p):
    p.pipe([(-.5, 0, 0), (-.2, 0, 0), (.08, .02, .02), (.28, .12, .1), (.4, .30, .2)], .12, .016, COPPER, 14, jag=.07, flare=.12, burn=.35)
    p.pipe([(-.24, 0, 0), (-.16, 0, 0)], .18, .07, METAL, 14, jag=0)
    p.cable((-.45, .1, 0), (-1, .5, .2), .6, .014, steps=9)


PIECES = [(hull_plate_large, 1), (hull_plate_window, 1), (hull_edge, 1), (deck_section, 1), (beam_bent, 2), (truss_broken, 2), (pipe_burst, 1), (pipe_cluster, 1),
          (panel_buckled, 1), (radiator_fragment, 1), (cable_tangle, 1), (engine_bell, 1), (bulkhead_hatch, 1), (tank_ruptured, 1), (frame_segment, 3), (shard_plate, 1), (shard_strut, 1), (shard_pipe, 1)]


def materials(paths):
    return [textured("Debris hull paint", paths["paint"]), textured("Debris bare metal", paths["metal"]), textured("Debris insulation", paths["liner"]),
            plain("Debris black", (.025, .025, .028), .1, .7), plain("Debris copper", (.52, .27, .13), .9, .38), plain("Debris glass", (.05, .08, .10), .0, .08)]


def build(only):
    paths = None
    for k, (make, parts) in enumerate(PIECES):
        name = make.__name__
        if only and name not in only:
            continue
        bpy.ops.wm.read_factory_settings(use_empty=True)
        paths = paths or sheet_images()
        p = Piece(100 + k)
        make(p)
        ob = p.finish(name, materials(paths), parts)
        used = {f.material_index for f in ob.data.polygons}
        for i in reversed(range(6)):
            if i not in used:
                ob.data.materials.pop(index=i)
        bpy.ops.object.select_all(action="SELECT")
        path = os.path.join(OUT, name + ".glb")
        bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_apply=True, export_animations=False)
        print("BUILT", name, [round(v, 1) for v in ob.dimensions], "tris", len(ob.data.polygons), f"{os.path.getsize(path) / 1e6:.1f} MB", flush=True)


def pictures():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE_NEXT"
    sc.eevee.taa_render_samples = 16 if DRAFT else 48
    sc.eevee.use_raytracing = True
    sc.render.resolution_x, sc.render.resolution_y = (800, 450) if DRAFT else (1600, 900)
    sc.view_settings.view_transform, sc.view_settings.look = "AgX", "AgX - Medium High Contrast"
    sc.world = bpy.data.worlds.new("Space")
    sc.world.use_nodes = True
    sc.world.node_tree.nodes["Background"].inputs["Color"].default_value = (.011, .015, .025, 1)
    for frm, power, col, wide in (((-.7, -.65, .75), 5.5, (1, .94, .85), .02), ((.7, .8, .25), 3.6, (.45, .62, 1), .1), ((.6, -.9, -.2), 1.3, (.6, .75, 1), .5)):
        sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
        sun.data.energy, sun.data.angle, sun.data.color = power, wide, col
        sun.rotation_euler = Vector(frm).to_track_quat("Z", "Y").to_euler()
        sc.collection.objects.link(sun)
    cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    pose = dict(hull_plate_large=(.95, .15, -.3), hull_plate_window=(1.1, 0, .35), hull_edge=(.3, .4, 1.0), deck_section=(.18, 0, .45), beam_bent=(.3, .1, .2), truss_broken=(.3, 0, .25), pipe_burst=(.35, 0, .3),
                pipe_cluster=(.5, 0, .3), panel_buckled=(.9, 0, .3), radiator_fragment=(.85, 0, .3), cable_tangle=(.6, 0, 0), engine_bell=(-.55, .35, .3), bulkhead_hatch=(.1, 0, -.35), tank_ruptured=(.35, .3, -2.6),
                frame_segment=(.5, 0, .3), shard_plate=(.8, 0, .4), shard_strut=(.4, 0, .4), shard_pipe=(.4, 0, .3))
    for i, (make, _) in enumerate(PIECES):
        name, old = make.__name__, set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=os.path.join(OUT, name + ".glb"))
        for o in set(bpy.data.objects) - old:
            o.hide_render = o.name.startswith("Collision_")
            if o.name.startswith("Debris_"):
                size = max(next(c for c in o.children if c.name.split(".")[0] == name).dimensions)
                o.rotation_mode = "XYZ"
                o.matrix_world = Matrix.Translation((i % 6 * 2.5 - 6.25, 0, 2.45 - i // 6 * 2.4)) @ Euler(pose[name]).to_matrix().to_4x4() @ Matrix.Scale(2.35 / size, 4)
    cam.location, cam.data.lens = (0, -30, .05), 70
    cam.rotation_euler = (math.pi / 2, 0, 0)
    sc.render.filepath = os.path.join(RENDERS, "debris.png")
    bpy.ops.render.render(write_still=True)

    back = lambda n: next(o for o in bpy.data.objects if o.name == "Debris_" + n)       # a drifting cluster at true scale
    r = random.Random(3)
    spots = dict(deck_section=(0, 0, 0), hull_plate_large=(-8.5, 3, 2.6), hull_edge=(8.6, 4, 2.4), engine_bell=(6.2, -4, -3.0), truss_broken=(-6.5, -3, -3.6), frame_segment=(2, 12, 6.4), hull_plate_window=(-3.8, -6, 3.2),
                 tank_ruptured=(4.4, -7, 2.4), radiator_fragment=(13, 9, -2.6), bulkhead_hatch=(-13, 9, -1.8), beam_bent=(-1.5, -5, -4.3), pipe_burst=(10.4, -4, .6), pipe_cluster=(-10, -5, .6), cable_tangle=(1.7, -9, -1.8), panel_buckled=(-2.2, -9.5, .2),
                 shard_plate=(3.2, -12, .6), shard_strut=(-4.4, -12, -1.6), shard_pipe=(1.0, -12.5, 1.5))
    for n, loc in spots.items():
        back(n).matrix_world = Matrix.Translation(loc) @ Euler([pose[n][k] + r.uniform(-.35, .35) for k in range(3)]).to_matrix().to_4x4()
    cam.location, cam.data.lens = (-2.5, -27, 2.5), 36
    cam.rotation_euler = (Vector((0, 0, .3)) - cam.location).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = os.path.join(RENDERS, "debris_cluster.png")
    bpy.ops.render.render(write_still=True)


os.makedirs(OUT, exist_ok=True)
os.makedirs(RENDERS, exist_ok=True)
chosen = ARGS[ARGS.index("--only") + 1].split(",") if "--only" in ARGS else []
if chosen or "--render" not in ARGS:
    build(chosen)
if "--render" in ARGS or not chosen:
    pictures()
print("DEBRIS OK")
