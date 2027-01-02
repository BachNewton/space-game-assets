"""What every part of the Long Winter shares: its measures, its materials, walls with real windows, and the openings where people pass from one prism to the next.

    from form import *          after layers and kit are on the path. It starts an empty scene

Meters, bow -Y, port +X, up +Z; the origin is that of the floor plan. Each prism is a house, and its slanted bow is that house's lit window.
A wall is one body: outer skin, lining, and the reveals of its windows. So a window seen from outside is the same opening that somebody inside looks through.
"""
import json
import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
sys.path[:0] = [HERE, os.path.join(ROOT, "tools")]
import bmesh  # noqa: E402
import bpy  # noqa: E402
import kit  # noqa: E402
import layers  # noqa: E402
import materials as sets  # noqa: E402
from kit import CORAL, DARK, FROST, GREEN, GREY, MATS, RED, S3, SIGNAL, SLATE, WHITE, Matrix, Vector, animate, block, empty, lathe, material, nozzle_empty, pointing, sweep, tube  # noqa: E402,F401
from mathutils.geometry import tessellate_polygon  # noqa: E402

PLAN = json.load(open(os.path.join(HERE, "concepts", "long-winter.json"), encoding="utf8"))
T = .45                                               # how thick the hull is, from the outer skin to the lining
DECK = {d["id"]: d["floor"] for d in PLAN["decks"]}
sc = kit.fresh(7)
layers.begin(20)
SILL = layers.step(6)                                 # how far the threshold of a door lies over the floor

# ---------------------------------------------------------------- materials
TILE = {}                                             # meters that one repeat covers


def toned(m):
    """The tone of each corner darkens or lightens the paint: soot, age, a plate that is newer than its neighbors."""
    nt, b = m.node_tree, m.node_tree.nodes["Principled BSDF"]
    a, x = nt.nodes.new("ShaderNodeVertexColor"), nt.nodes.new("ShaderNodeMix")
    a.layer_name = "Tone"
    x.data_type, x.blend_type = "RGBA", "MULTIPLY"
    x.inputs["Factor"].default_value = 1
    nt.links.new(a.outputs["Color"], x.inputs[7])
    old = b.inputs["Base Color"].links
    if old:
        nt.links.new(old[0].from_socket, x.inputs[6])
    else:
        x.inputs[6].default_value = b.inputs["Base Color"].default_value
    nt.links.new(x.outputs[2], b.inputs["Base Color"])


def dress(i, name, relief=1.0, color=None, rough=None, metallic=None):
    """Gives material i one of the shared sets, in its own color."""
    b = MATS[i].node_tree.nodes["Principled BSDF"]
    color = color or tuple(b.inputs["Base Color"].default_value)[:3]
    sets.dress(MATS[i], name, color, b.inputs["Roughness"].default_value if rough is None else rough, b.inputs["Metallic"].default_value if metallic is None else metallic, relief)
    TILE[i] = sets.tile(name)
    toned(MATS[i])


def add(name, color, metallic=0.0, rough=.5, glow=0.0, emit=None, alpha=1.0, look=None, relief=1.0):
    MATS.append(material(name, color, metallic, rough, glow, emit, alpha))
    if look:
        dress(len(MATS) - 1, look, relief)
    return len(MATS) - 1


def frosted(m, color, rough, kind="frost"):
    """The ship's own paint (hull_pictures.py): rime, scratches of ice along the hull, bare metal."""
    nt, b = m.node_tree, m.node_tree.nodes["Principled BSDF"]
    new, link = nt.nodes.new, nt.links.new

    def picture(name, space, times=1):
        t = new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(os.path.join(HERE, name + ".jpg"), check_existing=True)
        t.image.colorspace_settings.name = space
        if times != 1:
            at, by = new("ShaderNodeUVMap"), new("ShaderNodeMapping")
            at.uv_map = "UVMap"
            by.inputs["Scale"].default_value = (times, times, times)
            link(at.outputs["UV"], by.inputs["Vector"]), link(by.outputs["Vector"], t.inputs["Vector"])
        return t.outputs["Color"]
    x, s, k, n = new("ShaderNodeMix"), new("ShaderNodeSeparateColor"), new("ShaderNodeMath"), new("ShaderNodeNormalMap")
    x.data_type, x.blend_type = "RGBA", "MULTIPLY"
    x.inputs["Factor"].default_value, x.inputs[7].default_value = 1, (*color, 1)
    link(picture(kind + "_color", "sRGB"), x.inputs[6]), link(x.outputs[2], b.inputs["Base Color"])
    k.operation = "MULTIPLY"
    k.inputs[1].default_value = min(1, rough / .6)
    link(picture(kind + "_fine_orm", "Non-Color", 4), s.inputs[0])
    link(s.outputs["Green"], k.inputs[0]), link(k.outputs[0], b.inputs["Roughness"])
    link(s.outputs["Blue"], b.inputs["Metallic"])
    link(picture(kind + "_fine_normal", "Non-Color", 4), n.inputs["Color"]), link(n.outputs["Normal"], b.inputs["Normal"])


frosted(MATS[FROST], (.86, .875, .885), .55)
TILE[FROST] = 4.8
toned(MATS[FROST])
dress(GREY, "cast", 1.5)
dress(SLATE, "cast", 1.5, rough=.48)
dress(DARK, "cast")
dress(CORAL, "painted", 1.5)
GLASS = add("Window glass", (.5, .55, .6), 0, .03, alpha=.10)
LINING = add("Lining", (.40, .385, .37), .05, .6, look="painted")
FRAME = add("Inner frame", (.13, .135, .145), .6, .45, look="cast")
WOOD = add("Worn wood", (.27, .185, .12), 0, .55, look="wood")
POLISHED = add("Wood worn by hands", (.40, .27, .165), 0, .30, look="wood", relief=.5)
FELT = add("Felt", (.30, .27, .245), 0, .95, look="carpet", relief=.6)
WOOL = add("Coral wool", (.34, .105, .085), 0, .95, look="knit")
CREAM = add("Cream wool", (.60, .55, .46), 0, .95, look="knit")
LINEN = add("Linen", (.58, .57, .54), 0, .9, look="canvas")
LEATHER = add("Leather", (.15, .085, .05), 0, .5, look="composite", relief=.6)
STONE = add("Hearth stone", (.19, .185, .18), 0, .85, look="cast", relief=3)
METAL = add("Cold floor", (.22, .225, .235), .7, .45, look="cast")
BARE = add("Bare metal", (.50, .50, .50), .55, .40, look="brushed")
CORD = add("Coral cord", (.50, .09, .07), 0, .8, look="knit")
SAFETY = add("Rescue yellow", (.55, .36, .05), 0, .6, look="painted")
EMBER = add("Fire", (1, .36, .08), 0, .6, 14, (1, .30, .05))
LAMP = add("Lamp", (1, .78, .50), 0, .5, 9, (1, .62, .30))
WORK = add("Work light", (1, .93, .84), 0, .5, 9, (1, .90, .78))
PANE = add("Dark screen", (.006, .007, .008), 0, .08)
PAPER = add("Paper", (.70, .67, .58), 0, .9)


# ---------------------------------------------------------------- walls with openings
def hexagon(f, cx=0, cz=0):
    return [(cx + f / S3 * math.cos(math.radians(60 * k)), cz + f / S3 * math.sin(math.radians(60 * k))) for k in range(6)]


def shrink(poly, d):
    """A convex outline, counter-clockwise, with each side moved in by d."""
    lines = []
    for a, b in zip(poly, poly[1:] + poly[:1]):
        x, z = b[0] - a[0], b[1] - a[1]
        n = math.hypot(x, z)
        lines.append((z / n, -x / n, (z * a[0] - x * a[1]) / n - d))
    out = []
    for (a, b, c), (d_, e, f) in zip(lines[-1:] + lines[:-1], lines):
        k = a * e - b * d_
        out.append(((c * e - b * f) / k, (a * f - c * d_) / k))
    return out


def clip(poly, a, b, c):
    """What lies where a*x + b*z <= c."""
    out = []
    for p, q in zip(poly, poly[1:] + poly[:1]):
        u, v = a * p[0] + b * p[1] - c, a * q[0] + b * q[1] - c
        if u <= 0:
            out.append(p)
        if u * v < 0:
            k = u / (u - v)
            out.append((p[0] + (q[0] - p[0]) * k, p[1] + (q[1] - p[1]) * k))
    return out


def lights(outline, rim, low, high, pane=.95, rib=.30, beam=None):
    """The panes of one large window: an outline drawn in by rim, cut by ribs, and by a beam at the height beam."""
    shape = clip(clip(shrink(outline, rim), 0, 1, high), 0, -1, -low)
    xs = [p[0] for p in shape]
    n = max(1, int((max(xs) - min(xs) + rib) / (pane + rib)))
    w, mid, out = (max(xs) - min(xs) + rib) / n - rib, (max(xs) + min(xs)) / 2, []
    for i in range(n):
        x = mid + (i - (n - 1) / 2) * (w + rib)
        strip = clip(clip(shape, 1, 0, x + w / 2), -1, 0, -(x - w / 2))
        for part in ([clip(strip, 0, 1, beam - rib / 2), clip(strip, 0, -1, -beam - rib / 2)] if beam is not None else [strip]):
            area = sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(part, part[1:] + part[:1])) / 2
            if area > .25:
                out.append(part)
    return out


def plate(bm, put, outer, inner, holes, depth, out, skin, lining, glass=GLASS, reveal=SLATE, bare=()):
    """One side of a hull: put(u, v, d) is the point d below the outer skin. holes are outlines in u, v that go right through."""
    for poly, d, mat, way in ((outer, 0, skin, 1), (inner, depth, lining, -1)):
        loops = [poly] + [h for h in holes]
        pts = [p for loop in loops for p in loop]
        vs = [bm.verts.new(put(*p, d)) for p in pts]
        for t in tessellate_polygon([[Vector((*p, 0)) for p in loop] for loop in loops]):
            tri = [vs[i] for i in t]
            n = (tri[1].co - tri[0].co).cross(tri[2].co - tri[0].co)
            if n.length < 1e-6:
                continue
            bm.faces.new(tri if n.dot(out) * way > 0 else tri[::-1]).material_index = mat
    for h in holes:
        mid = sum((put(*p, depth / 2) for p in h), Vector()) / len(h)
        for p, q in zip(h, h[1:] + h[:1]):
            quad = [put(*p, 0), put(*q, 0), put(*q, depth), put(*p, depth)]
            n = (quad[1] - quad[0]).cross(quad[2] - quad[0])
            if n.dot(mid - quad[0]) < 0:
                quad.reverse()
            bm.faces.new([bm.verts.new(c) for c in quad]).material_index = reveal
        if glass is not None and h not in bare:
            pane = [put(*p, depth * .5) for p in h]
            n = (pane[1] - pane[0]).cross(pane[2] - pane[1])
            bm.faces.new([bm.verts.new(c) for c in (pane if n.dot(out) > 0 else pane[::-1])]).material_index = glass


class Body:
    """A length of hull with the same outline (x, z) from its bow, which may slant, to its flat stern."""

    def __init__(self, outline, bow, stern, bend=None):
        self.o, self.i, self.stern, self.bend = outline, shrink(outline, T), stern, bend
        self.bow = bow if callable(bow) else lambda x, z: bow

    def side(self, k):
        a, b = Vector((self.o[k][0], 0, self.o[k][1])), Vector((self.o[(k + 1) % len(self.o)][0], 0, self.o[(k + 1) % len(self.o)][1]))
        t = (b - a).normalized()
        return (a + b) / 2, t, Vector((t.z, 0, -t.x))

    def at_height(self, k, z):
        """How far along side k the height z lies."""
        m, t, _ = self.side(k)
        return (z - m.z) / t.z

    def build(self, windows=(), holes=(), skin=FROST, lining=LINING, bow=True, stern=True, open_holes=()):
        """windows: (side, from y, to y, low z, high z). holes: outlines in the bow, as x, z."""
        bm = bmesh.new()
        for k in range(len(self.o)):
            m, t, n = self.side(k)

            def put(y, u, d, m=m, t=t, n=n):
                return m + t * u - n * d + Vector((0, y, 0))
            polys = []
            for ring, d in ((self.o, 0), (self.i, T)):
                a, b = (Vector((ring[q][0], 0, ring[q][1])) for q in (k, (k + 1) % len(ring)))
                ends = [(a - m).dot(t), (b - m).dot(t)]
                if self.bend is not None and min(a.z, b.z) < self.bend < max(a.z, b.z):
                    ends.insert(1, ends[0] + (self.bend - a.z) / (b.z - a.z) * (ends[1] - ends[0]))
                line = []
                for u in ends:
                    p = put(0, u, d)
                    line.append((self.bow(p.x, p.z) + (d if bow else 0), u))
                polys.append([(self.stern - (d if stern else 0), ends[0]), (self.stern - (d if stern else 0), ends[-1]), *line[::-1]])
            gaps = []
            for s, y0, y1, z0, z1 in windows:
                if s == k:
                    u0, u1 = sorted((self.at_height(k, z0), self.at_height(k, z1)))
                    gaps.append([(y0, u0), (y1, u0), (y1, u1), (y0, u1)])
            plate(bm, put, *polys, gaps, T, n, skin, lining)
        if bow:
            parts = [(self.o, self.i, list(holes))]
            if self.bend is not None:
                parts = [(clip(self.o, 0, s, s * self.bend), clip(self.i, 0, s, s * self.bend), [h for h in holes if s * (sum(p[1] for p in h) / len(h) - self.bend) < 0]) for s in (1, -1)]
            for o, i, hs in parts:
                plate(bm, lambda x, z, d: Vector((x, self.bow(x, z) + d, z)), o, i, hs, T, Vector((0, -1, 0)), skin, lining, GLASS, bare=open_holes)
        if stern:
            for ring, y, mat, way in ((self.o, self.stern, SLATE, 1), (self.i, self.stern - T, lining, -1)):
                bm.faces.new([bm.verts.new((x, y, z)) for x, z in ring[::-way]]).material_index = mat
        return bm

    def hoop(self, bm, y, wide=.5, high=.22, mat=SLATE, gap=0):
        """A frame round the outside."""
        rings = []
        for d, w in ((-.06, wide / 2), (high * .8, wide / 2), (high, wide / 2 - .06)):
            rings.append([(x, z, w) for x, z in shrink(self.o, -d)])
        prof = [[Vector((x, y - w, z)) for x, z, w in r] for r in rings] + [[Vector((x, y + w, z)) for x, z, w in r] for r in rings[::-1]]
        sweep(bm, prof, [mat] * 5)

    def rim(self, bm, wide=.55, high=.22, mat=SLATE):
        """The heavy frame of a bow window: it follows the slant."""
        prof = []
        for d, w in ((-.06, 0), (high, .05), (high, wide), (-.06, wide + .05)):
            prof.append([Vector((x, self.bow(*p) + w, z)) for p, (x, z) in zip(self.o, shrink(self.o, -d))])
        sweep(bm, prof, [mat] * 3)


def rbox(bm, at, size, mat, turn=0, soft=.03, m=None):
    """A solid block with soft edges. at is the middle of its foot."""
    b = bmesh.new()
    bmesh.ops.create_cube(b, size=1)
    bmesh.ops.scale(b, vec=size, verts=b.verts)
    bmesh.ops.translate(b, vec=(0, 0, size[2] / 2), verts=b.verts)
    if soft:
        bmesh.ops.bevel(b, geom=b.edges[:], offset=min(soft, min(size) * .4), segments=2, affect="EDGES", profile=.7)
    b.transform((m or Matrix()) @ Matrix.Translation(at) @ Matrix.Rotation(math.radians(turn), 4, "Z"))
    for f in b.faces:
        f.material_index = mat
    me = bpy.data.meshes.new("part")
    b.to_mesh(me)
    b.free()
    bm.from_mesh(me)
    bpy.data.meshes.remove(me)



def merge(bm, other):
    me = bpy.data.meshes.new("part")
    other.to_mesh(me)
    other.free()
    bm.from_mesh(me)
    bpy.data.meshes.remove(me)


def loft(bm, rings, mats, caps=(None, None)):
    """Joins rings of points into a body whose faces all look outward."""
    b = bmesh.new()
    loops = [[b.verts.new(p) for p in r] for r in rings]
    n = len(rings[0])
    for p, q, mat in zip(loops, loops[1:], mats):
        for k in range(n):
            b.faces.new((p[k], q[k], q[(k + 1) % n], p[(k + 1) % n])).material_index = mat
    for k, c in ((0, caps[0]), (-1, caps[1])):
        if c is not None:
            b.faces.new(loops[k]).material_index = c
    bmesh.ops.recalc_face_normals(b, faces=b.faces)
    merge(bm, b)


def pipe_run(bm, pts, r, mat, n=10):
    """A pipe, rod or cord through points, turned a little at each."""
    pts, rings, x = [Vector(p) for p in pts], [], None
    for i, p in enumerate(pts):
        z = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        x = z.orthogonal() if x is None else x - z * x.dot(z)                  # carried along, so that it never twists
        x.normalize()
        y = z.cross(x)
        rings.append([p + (x * math.cos(math.tau * k / n) + y * math.sin(math.tau * k / n)) * r for k in range(n)])
    loft(bm, rings, [mat] * (len(pts) - 1), (mat, mat))


# ---------------------------------------------------------------- parts with places for the pictures, and their own tone
def tint(faces, tone, bm):
    """Sets the tone of faces: 1 is the paint as it is."""
    lay = bm.loops.layers.float_color.get("Tone") or bm.loops.layers.float_color.new("Tone")
    for f in faces:
        for l in f.loops:
            l[lay] = (tone, tone, tone, 1)


def places(bm):
    """Picture places in true size. Long sets run along the length of a part; each island starts somewhere else, so that no two plates match."""
    uv, isle = bm.loops.layers.uv.get("UVMap") or bm.loops.layers.uv.new("UVMap"), bm.faces.layers.int.get("isle")
    given = bm.faces.layers.int.get("placed")
    for f in bm.faces:
        if given and f[given]:
            continue
        f.normal_update()
        n, size = f.normal, TILE.get(f.material_index, 1.0)
        a = Vector((0, 1, 0)) if abs(n.y) < .9 else Vector((1, 0, 0))
        a = (a - n * a.dot(n)).normalized()
        b = n.cross(a)
        r = random.Random(f[isle]) if isle and f[isle] else None
        o = (r.random(), r.random()) if r else (0, 0)
        for l in f.loops:
            l[uv].uv = (l.vert.co.dot(a) / size + o[0], l.vert.co.dot(b) / size + o[1])


def finish(bm, name, parent, location=(0, 0, 0), smooth=38, check=False):
    places(bm)
    lay = bm.loops.layers.float_color.get("Tone")
    if not lay:
        tint(bm.faces, 1, bm)
    else:
        for f in bm.faces:
            for l in f.loops:
                if l[lay][3] == 0:
                    l[lay] = (1, 1, 1, 1)
    for k in ("isle", "placed"):
        if bm.faces.layers.int.get(k):
            bm.faces.layers.int.remove(bm.faces.layers.int[k])
    for f in bm.faces:
        f.smooth = True
    ob = kit.finish(bm, name, parent, location)
    ob.data.set_sharp_from_angle(angle=math.radians(smooth))
    ob.data.color_attributes.active_color_index = ob.data.color_attributes.render_color_index = 0
    if check:
        layers.placed(ob)
    return ob


# ---------------------------------------------------------------- where people pass from one prism to the next
def tiles(c):
    """A passage in rectangles, each with the height of its floor at both ends along y or x: x0, x1, y0, y1, floor(x, y)."""
    out, ys = [], sorted({p[1] for p in c["outline"]} | ({s[1] for s in c["slope"]} if "slope" in c and c["slope"][0][1] != c["slope"][1][1] else set()))
    base = DECK[c["deck"]]

    def floor(x, y):
        if "slope" not in c:
            return c.get("floor", base)
        (ax, ay, az), (bx, by, bz) = c["slope"]
        t = ((x - ax) * (bx - ax) + (y - ay) * (by - ay)) / ((bx - ax) ** 2 + (by - ay) ** 2)
        return az + min(max(t, 0), 1) * (bz - az)
    O = c["outline"]
    for y0, y1 in zip(ys, ys[1:]):
        m = (y0 + y1) / 2
        xs = sorted(a[0] + (b[0] - a[0]) * (m - a[1]) / (b[1] - a[1]) for a, b in zip(O, O[1:] + O[:1]) if (a[1] > m) != (b[1] > m))
        if "slope" in c and c["slope"][0][0] != c["slope"][1][0]:
            xs = sorted({xs[0], c["slope"][0][0], c["slope"][1][0], xs[-1]})
            xs = [v for p in zip(xs, xs[1:]) for v in p]
        out += [(x0, x1, y0, y1, floor) for x0, x1 in zip(xs[::2], xs[1::2])]
    return out


def ways(side=.17, below=.24, above=.14):
    """The space that the hull leaves to passages, stairs and lift, as convex bodies: planes (point, normal outward)."""
    out = []
    for c in PLAN["connectors"]:
        if "stops" in c:
            x, y = zip(*c["outline"])
            z = [DECK[s] for s in c["stops"]]
            out.append(box_planes(min(x) - .12, max(x) + .12, min(y) - .12, max(y) + .12, min(z) - .5, max(z) + c["height"] + .4))
            continue
        for x0, x1, y0, y1, f in tiles(c):
            z = [f(x, y) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
            p = [Vector((x, y, h)) for (x, y), h in zip(((x0, y0), (x1, y0), (x1, y1), (x0, y1)), z)]
            n = (p[1] - p[0]).cross(p[2] - p[0]).normalized()
            out.append(box_planes(x0 - side, x1 + side, y0 - side, y1 + side)[:4] + [(p[0] - Vector((0, 0, below)), -n), (p[0] + Vector((0, 0, c["height"] + above)), n)])
    for d in PLAN["doors"]:                           # and through the wall at each door
        w, z = d.get("width", 1.2) / 2 + .12, d.get("floor", DECK[d["deck"]])
        ax = across(d)
        x, y = d["at"]
        r = (.45, w) if ax == 0 else (w, .45)
        out.append(box_planes(x - r[0], x + r[0], y - r[1], y + r[1], z - .2, z + d["height"] + .1))
    return out


def across(d):
    """Which axis leads through a door: 0 is x, 1 is y. It goes through the edge of the passage that lies nearest."""
    best = None
    for c in PLAN["connectors"] + PLAN["rooms"]:
        if c["id"] in d["between"]:
            O = c["outline"]
            for a, b in zip(O, O[1:] + O[:1]):
                for k in (0, 1):
                    if a[k] == b[k] and min(a[1 - k], b[1 - k]) <= d["at"][1 - k] <= max(a[1 - k], b[1 - k]):
                        far = abs(a[k] - d["at"][k])
                        if best is None or far < best[0]:
                            best = far, k
    return best[1]


def box_planes(x0, x1, y0, y1, z0=0, z1=0):
    V = Vector
    return [(V((x0, 0, 0)), V((-1, 0, 0))), (V((x1, 0, 0)), V((1, 0, 0))), (V((0, y0, 0)), V((0, -1, 0))), (V((0, y1, 0)), V((0, 1, 0))), (V((0, 0, z0)), V((0, 0, -1))), (V((0, 0, z1)), V((0, 0, 1)))]


def carve(bm, bodies):
    """Takes away what lies inside convex bodies. Neighboring faces stay joined."""
    for planes in bodies:
        def close(f):
            return all(min((v.co - p).dot(n) for v in f.verts) < -1e-5 for p, n in planes)
        todo = [f for f in bm.faces if close(f)]
        if not todo:
            continue
        todo = [f for f in bmesh.ops.triangulate(bm, faces=todo)["faces"] if close(f)]        # a bent face is not cut reliably
        for p, n in planes:
            todo = [f for f in todo if f.is_valid]
            geom = list({v for f in todo for v in f.verts}) + list({e for f in todo for e in f.edges}) + todo
            todo = [g for g in bmesh.ops.bisect_plane(bm, geom=geom, plane_co=p, plane_no=n, dist=1e-5)["geom"] if isinstance(g, bmesh.types.BMFace)]
        dead = [f for f in todo if all((f.calc_center_median() - p).dot(n) < -1e-6 for p, n in planes)]
        bmesh.ops.delete(bm, geom=dead, context="FACES")


def export(path, root):
    """Writes a model with its clips, what its nodes tell a game, and the tone of its paint."""
    sc.frame_set(1)
    for ob in sc.objects:
        for tr in ob.animation_data.nla_tracks if ob.animation_data else ():
            tr.mute = False
    bpy.ops.object.select_all(action="DESELECT")
    for ob in [root, *root.children_recursive]:
        ob.select_set(True)
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_apply=True, export_animations=True, export_animation_mode="NLA_TRACKS", export_extras=True,
                              export_vertex_color="MATERIAL", export_all_vertex_colors=False, export_image_format="AUTO")
    kit.only()
    print("WROTE", os.path.basename(path), f"{os.path.getsize(path) / 1e6:.1f} MB", flush=True)
