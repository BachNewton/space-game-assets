"""The Long Winter in plain shapes: its hull, the watch room and the warm room, to settle form, size and views before any detail.

    python tools/run_blender.py long-winter/concepts/plain.py <out folder> [model] [ahead side aft far watch_in watch_desk watch_back warm_in warm_hearth warm_back ...]

model writes <out folder>/long_winter.glb, and long_winter_hull.glb without the two rooms; the other words are pictures. Meters, bow -Y, port +X, up +Z; the origin is that of floor-plans/long-winter.json.

Each prism is a house, and its slanted bow is that house's lit window. The prisms are staggered so that none stands in another's view.
A wall is one body: outer skin, lining, and the reveals of its windows. So a window seen from outside is the same opening that somebody inside looks through.
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..")
sys.path[:0] = [os.path.join(HERE, ".."), os.path.join(ROOT, "tools")]
import bmesh  # noqa: E402
import bpy  # noqa: E402
import kit  # noqa: E402
import layers  # noqa: E402
from kit import CORAL, DARK, FROST, GREEN, GREY, MATS, RED, S3, SIGNAL, SLATE, WHITE, Matrix, Vector, animate, block, empty, finish, lathe, material, nozzle_empty, pointing, sweep, tube  # noqa: E402
from mathutils.geometry import tessellate_polygon  # noqa: E402

OUT, PICK = os.path.abspath(kit.ARGS[0]), kit.ARGS[1:]
sc = kit.fresh(7)
layers.begin(20)


def add(*a, **k):
    MATS.append(material(*a, **k))
    return len(MATS) - 1


GLASS = add("Window glass", (.5, .55, .6), 0, .03, alpha=.10)
HOME = add("Lit home", (.50, .30, .17), 0, .7, 1.1, (1, .50, .18))
READY = add("Lit ward", (.42, .33, .26), 0, .7, .13, (1, .62, .32))
LINING = add("Lining", (.40, .385, .37), .05, .6)
FRAME = add("Inner frame", (.13, .135, .145), .6, .45)
WOOD = add("Worn wood", (.235, .165, .11), 0, .6)
FELT = add("Felt", (.33, .27, .235), 0, .95)
BLANKET = add("Blanket", (.40, .11, .085), 0, .95)
CREAM = add("Cream wool", (.66, .59, .48), 0, .95)
STONE = add("Hearth stone", (.17, .165, .16), 0, .85)
METAL = add("Cold floor", (.22, .225, .235), .7, .45)
EMBER = add("Fire", (1, .36, .08), 0, .6, 14, (1, .30, .05))
LAMP = add("Lamp", (1, .78, .50), 0, .5, 9, (1, .62, .30))
PANE = add("Dark screen", (.006, .007, .008), 0, .08)
PAPER = add("Paper", (.72, .68, .58), 0, .9)

T = .45                                               # how thick the hull is, from the outer skin to the lining
SILL = layers.step(6)                                 # how far the threshold of a door lies over the floor
DECK = {"Deck_01": 6.5, "Deck_02": 0, "Deck_03": -3.9, "Deck_04": -6.45, "Deck_05": -13.93, "Deck_06": -18.3}
root = empty("LongWinter", None)
HULL = empty("Hull", root)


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


def plate(bm, put, outer, inner, holes, depth, out, skin, lining, glass=GLASS, reveal=SLATE):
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
        if glass is not None:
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

    def build(self, name, windows=(), holes=(), skin=FROST, lining=LINING, bow=True, stern=True, parent=None, open_bow=()):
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
                clear = [h for h in hs if h in open_bow]
                for group, glass in ((hs, GLASS),):
                    plate(bm, lambda x, z, d: Vector((x, self.bow(x, z) + d, z)), o, i, group, T, Vector((0, -1, 0)), skin, lining, glass if not clear else None)
        if stern:
            for ring, y, mat, way in ((self.o, self.stern, SLATE, 1), (self.i, self.stern - T, lining, -1)):
                bm.faces.new([bm.verts.new((x, y, z)) for x, z in ring[::-way]]).material_index = mat
        return finish(bm, name, parent or HULL)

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


# ---------------------------------------------------------------- the prisms
BREAKS = ((-12, -4), (16, 28))                        # where the houses stop and the coil collars sit


def leaning(ang, dist, f, bow, slope):
    """A bow that reaches farthest ahead on the side toward the ship's axis."""
    c, s, R = math.cos(math.radians(ang)), math.sin(math.radians(ang)), f / S3
    return lambda x, z: bow + slope * (R + (x - dist * c) * c + (z - dist * s) * s)


def centre(ang, dist):
    return dist * math.cos(math.radians(ang)), dist * math.sin(math.radians(ang))


def fitted(name, outline, bow, zs, lining, far=4.5, lamp=(0, 0), beds=0):
    """What one sees behind the window of a room that isn't built yet: floors, a wall behind, and a lamp."""
    bm = bmesh.new()
    inner = shrink(outline, T + .02)
    y0 = max(bow(x, z) for x, z in inner) + T
    for z in zs:
        cut = clip(clip(inner, 0, 1, z + .05), 0, -1, -(z - .25))
        xs = [p[0] for p in cut]
        ends = [(x, max(bow(x, z), bow(x, z - .25)) + T + .06) for x in (min(xs) + .03, max(xs) - .03)]      # the floor ends along the slant of the window
        line = [(ends[0][0], y0 + far - .1), ends[0], ends[1], (ends[1][0], y0 + far - .1)]
        sweep(bm, [[Vector((x, y, h)) for x, y in line] for h in (z - .24, z - .02)], [FRAME], (FRAME, FRAME))
        for i in range(beds):
            for s in (-1, 1):
                rbox(bm, ((min(xs) + max(xs)) / 2 + s * 1.75, y0 + .95 + i * 2.15, z + .02), (.95, 1.95, .42), CREAM)
                rbox(bm, ((min(xs) + max(xs)) / 2 + s * 1.75, y0 + .4 + i * 2.15, z + .45), (.7, .5, .16), BLANKET)
        rbox(bm, ((min(xs) + max(xs)) / 2 + lamp[0], y0 - .1, z + 2.1 + lamp[1]), (.34, .34, .34), LAMP, soft=.1)
    wall = [(x, z) for x, z in shrink(inner, .03)]
    bm.faces.new([bm.verts.new((x, y0 + far, z)) for x, z in wall]).material_index = lining
    return finish(bm, name, HULL)


frames = bmesh.new()

# the watch house: an upright chin with the docking port, and the raked window of the watch room above it
WATCH = Body(hexagon(9.6), lambda x, z: -56 + .8 * max(z + 1, 0), -36, bend=-1)
port_hole = [(.95 * math.cos(math.tau * i / 16), -2.85 + .95 * math.sin(math.tau * i / 16)) for i in range(16)]
watch_sides = [(s, y - .75, y + .75, 1.0, 2.35) for s in (0, 2) for y in (-50.2, -47.7, -45.2, -42.7, -40.2)]
guests = [(s, y - .7, y + .7, -2.95, -1.75) for s in (3, 5) for y in (-51.5, -49.2, -46.9)] + [(5, y - .7, y + .7, -2.95, -1.75) for y in (-43.2, -40.6)]
bow_panes = lights(hexagon(9.6), .75, .95, 3.35, pane=1.1, rib=.32)
WATCH.build("Section_01_Watch_House", watch_sides + guests, bow_panes + [port_hole], open_bow=())
for y in (-38.6, -36.5):
    WATCH.hoop(frames, y)
WATCH.rim(frames)

# the core: briefing room, the walk, the engine room. Its windows are in the lit gap between the houses
CORE = Body(hexagon(9.0), -35, 43)
gap_windows = [(s, y - .6, y + .6, .9, 2.2) for s in (0, 2) for y in (-12.0, -8.0, -4.0)]
CORE.build("Section_02_Core", gap_windows, lining=HOME)

INNER = {"Port": (30, -40, 2.3, 5.5, (1.5, 5.6)), "Top": (90, -42, 8.4, None, (7.6,)), "Starboard": (150, -40, 2.3, 5.5, (1.5, 5.6)),
         "Lower_Starboard": (210, -36, -5.6, None, (-6.45, -3.0)), "Lower_Port": (330, -36, -5.6, None, (-6.45, -3.0))}
houses = {}
for n, (name, (ang, bow, low, beam, floors)) in enumerate(INNER.items()):
    cx, cz = centre(ang, 10)
    o = hexagon(8.6, cx, cz)
    lean = leaning(ang, 10, 8.6, bow, .62)
    top = cz + 3.25 if ang < 200 else -3.3
    flank = []
    if ang in (30, 150):                              # the houses look out between the wards, which begin farther aft
        k = {30: (5, 0), 150: (3, 2)}[ang]
        flank = [(k[0], y - .6, y + .6, 2.35, 3.7) for y in (-32.4, -29.9, -27.4, -20.4, -17.9)]
    elif ang > 200:
        k = 0 if ang == 330 else 2
        flank = [(k, y - .6, y + .6, -4.45, -3.15) for y in (-28.0, -25.6, -21.6)]
    for part, (a, b) in enumerate(((bow, BREAKS[0][0]), (BREAKS[0][1], BREAKS[1][0]), (BREAKS[1][1], 40))):
        body = Body(o, lean if not part else a, b)
        nm = f"Section_{3 + n * 3 + part:02d}_House_{name}_{'abc'[part]}"
        if not part:
            body.build(nm, flank, lights(o, .85, low, top, beam=beam), lining=HOME)
            body.rim(frames)
            fitted(f"Seen_{name}", o, lean, floors, HOME, lamp=(1.2 if cx >= 0 else -1.2, 0))
            houses[name] = body
            ys = [-23.35 if ang != 90 else -26, -13.2]
        else:
            body.build(nm, lining=DARK)
            ys = [a + 1.2, b - 1.2] if part == 1 else [a + 1.2, 38.8]
        for y in ys:
            body.hoop(frames, y)

# the wards: lifeboats on rails. Empty, warm, with the beds made and one lamp at the window
OUT_D = 10 * S3 / 2 + (4.3 + 4.0 + 1.1 - 2.5) / (S3 / 2)
WARDS = (("Port", 0, -15), ("Top_Port", 60, -31), ("Top_Starboard", 120, -21), ("Starboard", 180, -12))
for n, (name, ang, bow) in enumerate(WARDS):
    cx, cz = centre(ang, OUT_D)
    own = empty(f"Shelter_{n + 1:02d}", HULL)
    o = hexagon(8.0, cx, cz)
    lean = leaning(ang, OUT_D, 8.0, bow, 1.0)
    floors = (cz - 2.9, cz + .35)
    body = Body(o, lean, bow + 52)
    out_sides = [k for k in range(6) if body.side(k)[2].dot(Vector((cx, 0, cz)).normalized()) > .4 and abs(body.side(k)[2].z) < .9]
    w = [(k, y - .45, y + .45, *sorted((z, z + 1.0))) for k in out_sides for y in range(bow + 12, bow + 44, 8) for z in ((floors[1] + .9) if body.side(k)[2].z > 0 else (floors[0] + .9),)]
    obs = [body.build(f"Section_{18 + n:02d}_Ward_{name}", w, lights(o, 1.05, floors[0] + .75, cz + 2.6, pane=.8, rib=.45, beam=cz + .25), lining=READY, parent=own)]
    f = fitted(f"Seen_Ward_{name}", o, lean, floors, READY, far=7, beds=3)
    f.parent = own
    bm = bmesh.new()
    body.rim(bm)
    for y in (bow + 10.4, bow + 24, bow + 45.5):
        body.hoop(bm, y, mat=CORAL if y == bow + 10.4 else SLATE)
    finish(bm, f"Ward_Frames_{n + 1:02d}", own)
    for j in range(6):                                # two rails each, on the houses beside it
        for hang, hx in ((v[0], centre(v[0], 10)) for v in INNER.values()):
            d = Vector((cx - hx[0], 0, cz - hx[1]))
            a = math.radians(30 + 60 * j)
            nn, tt = Vector((math.cos(a), 0, math.sin(a))), Vector((-math.sin(a), 0, math.cos(a)))
            clear, off = d.dot(nn) - 8.3, d.dot(tt) / 2
            if .05 < clear < 1.3 and abs(d.dot(tt)) < 6:
                q = Matrix.Translation(Vector((hx[0], 0, hx[1])) + nn * 4.3 + tt * off) @ Matrix((Vector((0, 1, 0)), nn.cross(Vector((0, 1, 0))), nn)).transposed().to_4x4()
                for s in (-1, 1):
                    block(frames, ((bow + 12 + 38) / 2, s * .7, clear * .25 + .0), (38 - bow - 12, .35, clear * .5 + .1), SLATE, q)
                for y in (bow + 20, bow + 44):
                    block(frames, (y, 0, clear * .75), (3, 2.2, clear * .5), GREY, q)

# the keel: the bay at the bow, the warm room between the airlocks, tanks and an engine behind
KZ = -14.3
keel_line = [(10.2, KZ), (7.55, KZ + 4.6), (-7.55, KZ + 4.6), (-10.2, KZ), (-7.55, KZ - 4.6), (7.55, KZ - 4.6)]
KEEL = Body(keel_line, -40, -2)
WARM_FLOOR = DECK["Deck_05"]
warm_windows = [(s, y - .75, y + .75, -12.95, -11.35) for s in (0, 2) for y in (-16.9, -14.7, -12.5, -10.3)]
bay_windows = [(s, y - .6, y + .6, -12.6, -11.5) for s in (0, 2) for y in (-34, -30, -26)]
lock_gaps = [(s, -7.9, -4.1, WARM_FLOOR - .2, -11.05) for s in (0, 2)]
KEEL.build("Section_22_Keel_Bow", warm_windows + bay_windows, [], bow=False, stern=False, lining=LINING)
TAPER = [(-2, 10.2, 7.55, 4.6, KZ), (12, 9.0, 6.5, 4.25, -13.95), (26, 6.3, 4.3, 3.65, -13.35), (39, 4.1, 2.6, 3.0, -12.70)]
bm = bmesh.new()
rings = [[Vector((x, y, z + dz)) for x, dz in ((v, 0), (c, h), (-c, h), (-v, 0), (-c, -h), (c, -h))] for y, v, c, h, z in TAPER]
sweep(bm, rings, [FROST] * 3, (None, SLATE))
finish(bm, "Section_23_Keel_Stern", HULL)
for y in (-39.5, -21, -2.0):
    KEEL.hoop(frames, y, mat=CORAL if y == -39.5 else SLATE, wide=.7 if y == -39.5 else .5)
finish(frames, "Frames", HULL)
bm = bmesh.new()                                      # the trunk between the keel and the core: where the stairs and the lift pass
sweep(bm, [[Vector((x, y, z)) for x, z in shrink(hexagon(5.2, 0, -7.1), d)] for y, d in ((-33.6, .3), (-33, 0), (38.6, 0), (39, .3))], [SLATE] * 3, (SLATE, SLATE))
finish(bm, "Section_24_Trunk", HULL)

# ---------------------------------------------------------------- the bay and its doors
BAY = clip(clip(shrink(keel_line, .62), 0, 1, KZ + 3.95), 0, -1, -(KZ - 4.0))
bay = bmesh.new()
inner = shrink(keel_line, T)
cut = clip(clip(inner, 0, 1, -18.3), 0, -1, 18.6)
block(bay, (0, -30.9, -18.42), (14.6, 17.9, .24), METAL)
bay.faces.new([bay.verts.new((x, -22, z)) for x, z in inner]).material_index = HOME
for x in (-4, 0, 4):
    rbox(bay, (x, -31, KZ + 3.95), (.3, 12, .16), LAMP)
plate(bay, lambda x, z, d: Vector((x, -40 + d, z)), keel_line, shrink(keel_line, T), [shrink(BAY, -.03)], T, Vector((0, -1, 0)), FROST, LINING, None)
finish(bay, "Bay", HULL)
for s, label in ((1, "Upper"), (-1, "Lower")):
    half = clip(BAY, 0, -s, -s * KZ)
    half = [(x, z - (KZ + s * 3.95)) for x, z in half]
    bm = bmesh.new()
    gaps = lights(half, .55, -2.4, -.9, pane=1.5, rib=.5) if s > 0 else []
    plate(bm, lambda x, z, d: Vector((x, d, z)), half, half, gaps, .3, Vector((0, -1, 0)), FROST, GREY)
    for p, q in zip(half, half[1:] + half[:1]):
        bm.faces.new([bm.verts.new(c) for c in ((p[0], 0, p[1]), (p[0], .3, p[1]), (q[0], .3, q[1]), (q[0], 0, q[1]))]).material_index = SLATE
    door = finish(bm, f"BayDoor_01_{label}", HULL, (0, -40.02, KZ + s * 3.95))
    animate(door, "BayDoor_01_Open", "rotation_euler", [(1, (0, 0, 0)), (70, (math.radians(-100 * s), 0, 0))])
for i, x in enumerate((3.7, -3.7)):                   # the craft back in, and lie with the nose out
    rest = Vector((x, -31.0, -18.3 + 2.25))
    empty(f"Dock_{i + 1:02d}_Rest", root, rest)
    empty(f"Dock_{i + 1:02d}_Approach", root, rest + Vector((0, -32, .8)))
    empty(f"Dock_{i + 1:02d}_Hold", root, rest + Vector((0, -62, .8)))

# ---------------------------------------------------------------- airlocks: upright housings at the widest line of the keel, with level floors
LOCK_Y, LOCK_OUT = -6.0, 12.7
for i, s in enumerate((1, -1)):
    n = i + 1
    line = [(LOCK_Y - 2.2, WARM_FLOOR - .35), (LOCK_Y + 2.2, WARM_FLOOR - .35), (LOCK_Y + 2.2, WARM_FLOOR + 2.35), (LOCK_Y + 1.3, WARM_FLOOR + 3.0), (LOCK_Y - 1.3, WARM_FLOOR + 3.0), (LOCK_Y - 2.2, WARM_FLOOR + 2.35)]
    small = shrink(line, .32)
    bm = bmesh.new()

    def ring(poly, x):
        return [bm.verts.new((s * x, y, z)) for y, z in poly]
    a, b, c, d = ring(line, 8.3), ring(line, LOCK_OUT), ring(small, 8.95), ring(small, LOCK_OUT - .3)
    for (p, q, mat, way) in ((a, b, FROST, 1), (c, d, LINING, -1)):
        for k in range(6):
            quad = [p[k], p[(k + 1) % 6], q[(k + 1) % 6], q[k]]
            bm.faces.new(quad if way * s > 0 else quad[::-1]).material_index = mat
    sill = WARM_FLOOR + SILL
    opening = [(LOCK_Y - .65, sill), (LOCK_Y + .65, sill), (LOCK_Y + .65, WARM_FLOOR + 2.35), (LOCK_Y - .65, WARM_FLOOR + 2.35)]
    plate(bm, lambda y, z, e: Vector((s * (LOCK_OUT - e), y, z)), line, small, [opening], .3, Vector((s, 0, 0)), FROST, LINING, None, CORAL)
    plate(bm, lambda y, z, e: Vector((s * (8.95 - e), y, z)), line, line, [opening], .3, Vector((s, 0, 0)), LINING, LINING, None, WOOD)
    block(bm, (s * 10.7, LOCK_Y, WARM_FLOOR - .02 - layers.step()), (3.3, 3.7, .04), METAL)
    rbox(bm, (s * (LOCK_OUT + .25), LOCK_Y, WARM_FLOOR - .2), (.9, 3.4, .12), SLATE)                        # a sill to put a foot on
    for y in (-.95, .95):
        tube(bm, (s * (LOCK_OUT + .16), LOCK_Y + y, WARM_FLOOR + .6), (s * (LOCK_OUT + .16), LOCK_Y + y, WARM_FLOOR + 1.7), .03, CORAL, 8)
    rbox(bm, (s * (LOCK_OUT + .1), LOCK_Y, WARM_FLOOR + 2.55), (.22, 1.3, .16), LAMP)
    rbox(bm, (s * 10.8, LOCK_Y, WARM_FLOOR + 2.5), (1.6, .3, .1), LAMP)
    finish(bm, f"Airlock_Housing_{n:02d}", HULL)
    for nm, x, mat in ((f"AirlockDoor_{n:02d}", LOCK_OUT - .15, FROST), (f"AirlockInnerDoor_{n:02d}", 8.8, WOOD)):
        bm = bmesh.new()
        plate(bm, lambda y, z, e: Vector((s * (.06 - e), y, z)), rect := [(-.72, -.03), (.72, -.03), (.72, 2.40), (-.72, 2.40)], rect, [[(-.3, 1.35), (.3, 1.35), (.3, 1.95), (-.3, 1.95)]], .12, Vector((s, 0, 0)), mat, mat)
        door = finish(bm, nm, HULL, (s * x, LOCK_Y, WARM_FLOOR))
        home = door.location.copy()
        animate(door, f"Airlock_{n:02d}_{'Inner_' if 'Inner' in nm else ''}Open", "location", [(1, home), (40, home + Vector((0, 1.45, 0)))])
    nozzle_empty(f"Airlock_{n:02d}", root, (s * LOCK_OUT, LOCK_Y, WARM_FLOOR), (s, 0, 0))
    for k, (word, mat) in enumerate((("Safe", GREEN), ("Unsafe", RED))):
        bm = bmesh.new()
        rbox(bm, (s * (LOCK_OUT + .05), LOCK_Y + 1.1 + k * .28, WARM_FLOOR + 1.9), (.12, .18, .18), mat)
        ob = finish(bm, f"Airlock_{n:02d}_Light_{word}", HULL)
        ob.hide_render = word == "Unsafe"

# ---------------------------------------------------------------- the docking port in the chin: three nested sleeves that reach 6.6 m
PORT = Vector((0, -56.0, -2.85))
pipe = Matrix.Rotation(math.radians(90), 4, "X")      # local Z looks ahead
for k in range(3):
    bm = bmesh.new()
    r = 1.16 - k * .1
    prof = [(-2.3, r), (.02 + k * .03, r), (.02 + k * .03, r - .07), (-2.3, r - .07)]
    if k == 2:
        prof = [(-2.3, .92), (.05, .92), (.20, 1.2), (.60, 1.2), (.60, .80), (-2.3, .80)]
    lathe(bm, pipe, prof, [GREY] * 5 if k < 2 else [GREY, SLATE, FROST, SLATE, GREY], n=32)
    if k == 2:
        for q in range(12):
            a = math.tau * (q + .5) / 12
            lathe(bm, pipe @ Matrix.Translation((math.cos(a), math.sin(a), .6)), [(-.02, .055), (.04, .05)], [CORAL if q % 4 == 0 else GREY], (None, GREY), 6)
        lathe(bm, pipe, [(.35, 0.001), (.35, .80)], [GREY], n=32)
    ob = finish(bm, f"PortReach_01_{'abc'[k]}", HULL, PORT)
    animate(ob, "Port_01_Extend", "location", [(1, PORT), (60, PORT - Vector((0, 2.2 * (k + 1), 0)))])
port = empty("Port_01", ob, (0, -.60, 0))
bm = bmesh.new()
lathe(bm, pipe @ Matrix.Translation((0, 0, 0)), [(-.05, 1.75), (.16, 1.65), (.16, 1.24), (-.05, 1.24)], [SLATE, GREY, SLATE], n=32)
finish(bm, "PortSeat_01", HULL, PORT)
for k, (word, mat) in enumerate((("Safe", GREEN), ("Unsafe", RED))):
    bm = bmesh.new()
    rbox(bm, (1.95 + k * .3, -56.05, -2.9), (.18, .12, .18), mat)
    o_ = finish(bm, f"Port_01_Light_{word}", HULL)
    o_.hide_render = word == "Unsafe"

# ---------------------------------------------------------------- drive, engines, watch lamp, tractors, shield coils


def turned(f, y, floor=False):
    a = [Vector((f / S3 * math.cos(math.radians(60 * k + 30)), y, f / S3 * math.sin(math.radians(60 * k + 30)))) for k in range(6)]
    return [Vector((p.x, p.y, max(p.z, -9.45 * f / 22.2))) for p in a] if floor else a


for i, y in enumerate((-10, -6, 18, 22, 26)):
    bm = bmesh.new()
    sweep(bm, [turned(f, d, True) for f, d in ((9.9, -1.2), (20.4, -1.2), (22.2, -.9), (22.2, -.4), (18.8, -.4), (18.8, .4), (22.2, .4), (22.2, .9), (20.4, 1.2), (9.9, 1.2))],
          [SLATE, GREY, FROST, DARK, DARK, DARK, FROST, GREY, SLATE])
    finish(bm, f"FTL_Collar_{i + 1:02d}", HULL, (0, y, 0))
    bm = bmesh.new()
    sweep(bm, [turned(f, d, True) for f, d in ((18.9, -.34), (21.0, -.34), (21.0, .34), (18.9, .34))], [SIGNAL] * 3)
    finish(bm, f"FTLCore_{i + 1:02d}", HULL, (0, y, 0))
bm = bmesh.new()
aft = pointing((0, 0, 0), (0, 1, 0))
lathe(bm, aft, [(-1, 3.4), (.7, 3.4), (.8, 2.6), (13.0, 1.5), (13.5, .7)], [SLATE, SLATE, GREY, CORAL], (None, SIGNAL), 24)
for h, r in ((2.2, 5.6), (5.8, 5.0), (9.4, 4.3)):
    sweep(bm, [turned(f, h + d) for f, d in ((3.6, -.9), (r * 2, -.7), (r * 2, .7), (3.6, .9))], [SLATE, FROST, SLATE])
    sweep(bm, [turned(f, h + d) for f, d in ((r * 1.9, -.26), (r * 2.06, -.22), (r * 2.06, .22), (r * 1.9, .26))], [SIGNAL] * 3)
finish(bm, "FTL_Emitter", HULL, (0, 43.5, 0))
nozzle_empty("FTL_01", root, (0, 57, 0), (0, 1, 0))
engines = [centre(v[0], 10) for v in INNER.values()] + [(0, -12.7)]
for i, (x, z) in enumerate(engines):
    bm = bmesh.new()
    lathe(bm, aft, [(-.4, 2.1), (.35, 2.1), (.4, 1.75), (3.0, 1.75), (3.3, 1.2), (4.4, 1.5), (5.8, 2.15), (7.4, 2.4), (7.4, 2.26), (5.8, 2.0), (4.2, 1.2)], [SLATE, SLATE, GREY, SLATE, SLATE, GREY, SLATE, CORAL, DARK, DARK], (None, DARK), 32)
    y = 40 if i < 5 else 39
    finish(bm, f"Engine_{i + 1:02d}", HULL, (x, y, z))
    bm = bmesh.new()
    lathe(bm, aft, [(4.3, .9), (5.3, 1.4), (6.0, .5)], [SIGNAL, SIGNAL], (None, SIGNAL), 24)
    finish(bm, f"EngineLight_{i + 1:02d}", HULL, (x, y, z))
    nozzle_empty(f"Main_{i + 1:02d}", root, (x, y + 7.4, z), (0, 1, 0))
bm = bmesh.new()                                      # the frame that carries the engines
for d0 in (330, 30, 90, 150, 210):
    p = [Vector((r * math.cos(math.radians(d0)), 42.6, r * math.sin(math.radians(d0)))) for r in (3.2, 7.9)]
    tube(bm, *p, .32, SLATE, 10)
    if d0 != 210:
        q = [Vector((12.6 * math.cos(math.radians(a)), 42.6, 12.6 * math.sin(math.radians(a)))) for a in (d0, d0 + 60)]
        tube(bm, *q, .3, SLATE, 10)
    tube(bm, Vector((10.5 * math.cos(math.radians(d0)), 39, 10.5 * math.sin(math.radians(d0)))), Vector((12.6 * math.cos(math.radians(d0)), 42.8, 12.6 * math.sin(math.radians(d0)))), .3, SLATE, 10)
finish(bm, "ThrustFrame", HULL)
bm = bmesh.new()                                      # the watch lamp, on the roof of the watch house
lathe(bm, Matrix.Translation((0, -42.6, 4.75)), [(0, 1.9), (.4, 1.7), (.45, 1.25), (1.0, 1.2), (1.0, .01)], [SLATE, GREY, GREY, GREY], n=32)
lathe(bm, pointing((0, -41.9, 6.7), (0, -1, -.05)), [(0, .5), (.5, .8), (1.7, .9), (1.72, .76), (1.3, .7)], [SLATE, FROST, CORAL, DARK], (SLATE, LAMP), 32)
for x in (-1.0, 1.0):
    rbox(bm, (x, -42.6, 5.7), (.18, .8, 1.15), SLATE)
finish(bm, "WatchLamp", HULL)
bm = bmesh.new()                                      # tractors left and right of the bay, which hold a wreck still
for i, s in enumerate((1, -1)):
    m = pointing((s * 8.6, -40.3, KZ + 2.6 - 5.2), (0, -1, 0))
    lathe(bm, m, [(-1.5, 1.0), (.2, 1.35), (.9, 1.3), (.9, 1.0), (.4, .5)], [SLATE, FROST, CORAL, DARK], (None, SIGNAL), 6)
    nozzle_empty(f"Tractor_{i + 1:02d}", root, m @ Vector((0, 0, 1)), (0, -1, 0))
finish(bm, "Tractors", HULL)

# ---------------------------------------------------------------- the watch room
WR = empty("Room_Bridge", root)
LIGHTS = []


def shine(at, watts, size=.3, color=(1, .70, .42), toward=(0, 0, -1)):
    LIGHTS.append((Vector(at), watts, size, color, Vector(toward)))


def slab(bm, body, z, y0, y1, thick, mat, drop=0):
    """A floor or ceiling that fits between the linings of a hull."""
    half = max(p[0] for p in clip(clip(shrink(body.o, T + .03), 0, 1, z + .01), 0, -1, -(z - thick)))
    block(bm, (0, (y0 + y1) / 2, z - thick / 2 - drop), (half * 2, y1 - y0, thick), mat)


def chair(bm, x, y, face, z=0, mat=FELT, arms=True):
    """Seat at 50 cm for a Hallin, a foot bar at 12 cm for everybody shorter. face: degrees, 0 looks to the bow."""
    m = Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.radians(face), 4, "Z")
    rbox(bm, (0, 0, 0), (.62, .62, .05), FRAME, m=m)
    rbox(bm, (0, 0, .04), (.13, .13, .38), FRAME, m=m)
    rbox(bm, (0, -.02, .40), (.62, .58, .11), mat, m=m, soft=.045)
    lean = m @ Matrix.Translation((0, .29, .50)) @ Matrix.Rotation(math.radians(-9), 4, "X")
    rbox(bm, (0, 0, 0), (.60, .10, .78), mat, m=lean, soft=.04)
    rbox(bm, (0, .075, .05), (.50, .04, .68), WOOD, m=lean, soft=.015)
    if arms:
        for s in (-1, 1):
            rbox(bm, (s * .36, .0, .66), (.085, .42, .045), WOOD, m=m, soft=.018)
            rbox(bm, (s * .36, .17, .44), (.045, .06, .23), FRAME, m=m, soft=.01)
    tube(bm, m @ Vector((-.26, -.36, .12)), m @ Vector((.26, -.36, .12)), .022, GREY, 10)
    for s in (-1, 1):
        tube(bm, m @ Vector((s * .22, -.36, .12)), m @ Vector((s * .22, -.25, .03)), .018, GREY, 8)


def desk(bm, x, y, face, wide, z=0, panes=2, deep=.72, high=.46, tilt=24):
    """A work place: worn wood where the hands lie, panes tilted toward the eyes. Its user sits at +Y, and looks to -Y at face 0."""
    m = Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.radians(face), 4, "Z")
    rbox(bm, (0, 0, .73), (wide, deep, .05), WOOD, m=m, soft=.02)
    for s in (-1, 1):
        rbox(bm, (s * (wide / 2 - .12), -.06, 0), (.10, deep - .2, .73), FRAME, m=m)
    rbox(bm, (0, -deep / 2 + .09, .10), (wide - .34, .06, .60), LINING, m=m)
    t = m @ Matrix.Translation((0, -deep / 2 + .16, .80)) @ Matrix.Rotation(math.radians(-tilt), 4, "X")
    rbox(bm, (0, -.02, 0), (wide - .10, .07, high), FRAME, m=t)
    w = (wide - .20) / panes
    for i in range(panes):
        rbox(bm, ((i - (panes - 1) / 2) * w, .028 + layers.step(), .05), (w - .05, .02, high - .10), PANE, m=t, soft=.004)
    return m


bm = bmesh.new()
slab(bm, WATCH, 0, -54.2, -37.0, .2, METAL)
wall = shrink(WATCH.o, T + .03)
walkway = [(1.15, 0), (2.45, 0), (2.45, 2.35), (1.15, 2.35)]
up = clip(wall, 0, -1, 0)
plate(bm, lambda x, z, d: Vector((x, -37.35 + d, z)), up, up, [[(x, z + (SILL if z == 0 else 0)) for x, z in walkway]], .2, Vector((0, -1, 0)), LINING, LINING, None, FRAME)
plate(bm, lambda x, z, d: Vector((x, -35.9 + d, z)), up, up, [], .1, Vector((0, -1, 0)), LINING, LINING)
finish(bm, "Watch_Shell", WR)
bm = bmesh.new()
for y in (-51.6, -48.95, -46.45, -43.95, -41.45, -38.9):                # frames between the windows, which carry the hull
    for k in range(3):
        q = [WATCH.i[k], WATCH.i[k + 1]]
        p0, p1 = Vector((q[0][0], y, q[0][1])), Vector((q[1][0], y, q[1][1]))
        d = (p1 - p0).normalized()
        nrm = Vector((-d.z, 0, d.x))
        mm = Matrix.Translation((p0 + p1) / 2) @ Matrix((d, Vector((0, 1, 0)), nrm)).transposed().to_4x4()
        block(bm, (0, 0, .05), ((p1 - p0).length + .12, .34, .16), FRAME, mm, .03)
finish(bm, "Watch_Frames", WR)

bm = bmesh.new()                                      # the desk of the watch: two chairs side by side, in the middle of the room
rbox(bm, (0, -46.0, 0), (4.4, 3.3, .12), WOOD, soft=.03)
DZ = .12
m = desk(bm, 0, -46.9, 0, 3.3, DZ, panes=4, deep=.95, high=.34, tilt=48)
for x in (-.78, .78):
    chair(bm, x, -45.95, 0, DZ)
rbox(bm, (0, -46.62, DZ + .78), (.46, .30, .11), FRAME, soft=.03)        # the recorder, with its one large key, between the two
rbox(bm, (0, -46.56, DZ + .89), (.13, .085, .03), CORAL, soft=.012)
rbox(bm, (-.78, -46.60, DZ + .78), (.44, .31, .035), PAPER, soft=.008)   # the log
tube(bm, (-.48, -46.72, DZ + .80), (-.50, -46.52, DZ + .80), .008, DARK, 8)
finish(bm, "Watch_Desk", WR)
bm = bmesh.new()
desk(bm, 0, -51.7, 0, 1.9, panes=3, high=.34, tilt=45)
chair(bm, 0, -50.95, 0)
for x, y, f in ((3.25, -48.6, 90), (3.25, -42.6, 90), (-3.25, -49.2, -90), (-3.25, -42.6, -90)):
    desk(bm, x, y, f, 1.7)
    chair(bm, x - math.copysign(.78, x), y, f)
finish(bm, "Watch_Stations", WR)
bm = bmesh.new()                                      # the lamp in the window beside the desk, which has no switch
rbox(bm, (-3.86, -45.2, .88), (.34, 1.3, .05), WOOD, soft=.015)
lathe(bm, Matrix.Translation((-3.86, -45.2, .93)), [(0, .085), (.03, .085), (.035, .065), (.06, .065)], [FRAME] * 3, (FRAME, FRAME), 20)
lathe(bm, Matrix.Translation((-3.86, -45.2, .99)), [(0, .05), (.06, .062), (.15, .05), (.18, .02)], [LAMP] * 3, (LAMP, LAMP), 20)
for k in range(4):
    a = math.tau * k / 4 + .4
    tube(bm, (-3.86 + .075 * math.cos(a), -45.2 + .075 * math.sin(a), .98), (-3.86 + .07 * math.cos(a), -45.2 + .07 * math.sin(a), 1.20), .006, FRAME, 6)
lathe(bm, Matrix.Translation((-3.86, -45.2, 1.19)), [(0, .09), (.05, .03)], [FRAME], (FRAME, FRAME), 20)
finish(bm, "Window_Lamp", WR)
shine((-3.80, -45.2, 1.08), 6, .05)
bm = bmesh.new()                                      # a stove by the door, with a bench for whoever comes off watch
lathe(bm, Matrix.Translation((-2.1, -38.7, 0)), [(0, .46), (.12, .46), (.14, .40), (1.0, .40), (1.05, .46), (1.12, .46), (1.14, .12), (3.6, .12)], [STONE, STONE, FRAME, STONE, STONE, FRAME, FRAME], n=6)
rbox(bm, (-2.1 + .0, -39.06, .38), (.34, .05, .34), EMBER, soft=.01)
rbox(bm, (-3.35, -40.35, 0), (.55, 1.9, .42), WOOD)
rbox(bm, (-3.35, -40.35, .42), (.55, 1.9, .08), FELT, soft=.035)
rbox(bm, (-3.35, -39.65, .50), (.42, .38, .12), BLANKET, soft=.04)
finish(bm, "Watch_Stove", WR)
shine((-2.1, -39.35, .6), 22, .3, (1, .42, .14), (0, -1, 0))
bm = bmesh.new()
for x, y, w, l in ((0, -46.2, 2.6, .22), (0, -50.6, 1.5, .18), (3.0, -48.6, .14, 1.5), (3.0, -42.6, .14, 1.5), (-3.0, -49.2, .14, 1.5), (-3.0, -42.6, .14, 1.5)):
    rbox(bm, (x, y, 3.26 if abs(x) < 1 else 3.02), (w, l, .07), LAMP, soft=.02)
    rbox(bm, (x, y, 3.33 if abs(x) < 1 else 3.09), (w + .1, l + .1, .10), FRAME, soft=.02)
    shine((x, y, 3.2 if abs(x) < 1 else 2.97), 34 if abs(x) < 1 else 20, max(w, l) * .7)
for x in (-.9, .9):
    tube(bm, (x, -46.2, 3.4), (x, -46.2, 4.4), .02, FRAME, 8)
tube(bm, (1.9, -51.4, 3.75), (1.9, -37.3, 3.75), .11, GREY, 16)
tube(bm, (-1.9, -51.4, 3.75), (-1.9, -37.3, 3.75), .11, CORAL, 16)
rbox(bm, (1.8, -36.6, 2.7), (.3, .3, .08), LAMP, soft=.02)
shine((1.8, -36.6, 2.65), 12, .3)
finish(bm, "Watch_Lamps", WR)

# ---------------------------------------------------------------- the warm room
WM = empty("Room_Warm", root)
F = WARM_FLOOR
bm = bmesh.new()
block(bm, (0, -11, F - .1), (13.2, 15.2, .2), WOOD)
for s in (-1, 1):
    block(bm, (s * 7.85, -11, F - .1), (2.5, 15.2, .2), METAL)
ends = clip(shrink(keel_line, T + .03), 0, -1, -F)
plate(bm, lambda x, z, d: Vector((x, -18.6 + .2 - d, z)), ends, ends, [[(-.9, F + SILL), (.9, F + SILL), (.9, F + 2.35), (-.9, F + 2.35)]], .2, Vector((0, 1, 0)), LINING, LINING, None, WOOD)
plate(bm, lambda x, z, d: Vector((x, -21.0 - d, z)), ends, ends, [], .1, Vector((0, 1, 0)), LINING, LINING)
plate(bm, lambda x, z, d: Vector((x, -3.4 + d, z)), ends, ends, [], .2, Vector((0, -1, 0)), LINING, LINING)
finish(bm, "Warm_Shell", WM)
bm = bmesh.new()
for y in (-17.95, -15.8, -13.6, -11.4, -9.2, -3.7):
    for k in (0, 1, 2):
        p0, p1 = (Vector((KEEL.i[k + e][0], y, KEEL.i[k + e][1])) for e in (0, 1))
        if k != 1:
            lowp = p0 if p0.z < p1.z else p1
            lowp += ((p1 if lowp is p0 else p0) - lowp) * ((F - lowp.z) / abs(p1.z - p0.z))
        d = (p1 - p0).normalized()
        mm = Matrix.Translation((p0 + p1) / 2) @ Matrix((d, Vector((0, 1, 0)), Vector((-d.z, 0, d.x)))).transposed().to_4x4()
        block(bm, (0, 0, .06), ((p1 - p0).length, .34, .2), FRAME, mm, .03)
finish(bm, "Warm_Frames", WM)
HX, HY = 0, -11.2
bm = bmesh.new()                                      # the hearth: six sides, open all round, and a hood that takes the heat to the whole ship
lathe(bm, Matrix.Translation((HX, HY, F)), [(0, 1.45), (.40, 1.45), (.46, 1.38), (.46, .86), (.30, .78)], [STONE] * 4, (None, DARK), 6)
for k in range(5):
    a = math.tau * k / 5
    rbox(bm, (HX + .32 * math.cos(a), HY + .32 * math.sin(a), F + .31), (.5, .16, .15), EMBER, turn=math.degrees(a) + 65, soft=.05)
lathe(bm, Matrix.Translation((HX, HY, F)), [(2.05, 1.15), (2.18, 1.22), (2.24, 1.22), (2.9, .36), (3.78, .36)], [FRAME] * 4, n=6)
lathe(bm, Matrix.Translation((HX, HY, F)), [(2.05, 1.13), (2.55, .55)], [DARK], (None, DARK), 6)
for k in range(3):
    a = math.radians(30 + 120 * k)
    tube(bm, (HX + 1.18 * math.cos(a), HY + 1.18 * math.sin(a), F + .45), (HX + 1.12 * math.cos(a), HY + 1.12 * math.sin(a), F + 2.1), .03, FRAME, 10)
finish(bm, "Hearth", WM)
for k in range(6):
    a = math.radians(60 * k)
    shine((HX + .95 * math.cos(a), HY + .95 * math.sin(a), F + .75), 26, .5, (1, .40, .13), (math.cos(a), math.sin(a), .1))
bm = bmesh.new()
for k in range(6):                                    # benches round it at 42 cm. The two aft corners stay open, toward the airlocks
    a = math.radians(60 * k + 30)
    if k in (0, 2):
        continue
    c = Vector((HX + 2.75 * math.cos(a), HY + 2.75 * math.sin(a), F))
    for e in (-1, 1):
        rbox(bm, c + Vector((-math.sin(a), math.cos(a), 0)) * e * 1.0, (.42, .10, .33), FRAME, turn=math.degrees(a))
    rbox(bm, c + Vector((0, 0, .33)), (.62, 2.6, .05), WOOD, turn=math.degrees(a), soft=.02)
    rbox(bm, c + Vector((0, 0, .38)), (.58, 2.5, .05), FELT, turn=math.degrees(a), soft=.022)
    rbox(bm, c + Vector((-math.sin(a), math.cos(a), 0)) * .85 + Vector((0, 0, .43)), (.46, .52, .13), BLANKET if k % 2 else CREAM, turn=math.degrees(a), soft=.045)
finish(bm, "Warm_Benches", WM)
bm = bmesh.new()
for s in (-1, 1):
    rbox(bm, (s * 7.55, -13.6, F), (.62, 8.2, .36), WOOD)               # seats below the windows
    rbox(bm, (s * 7.55, -13.6, F + .36), (.62, 8.2, .06), FELT, soft=.025)
    for y in (-17.0, -14.6, -12.2, -10.0):
        rbox(bm, (s * 7.6, y, F + .42), (.42, .48, .14), CREAM if y < -13 else BLANKET, soft=.045)
    rbox(bm, (s * 5.4, -6.0, F), (.5, 1.5, .30), FRAME)                 # a litter stands ready inside each lock, at the height of a helper's hands
    rbox(bm, (s * 5.4, -6.0, F + .30), (.10, 1.3, .36), FRAME)
    rbox(bm, (s * 5.4, -6.0, F + .66), (.80, 2.05, .05), WOOD, soft=.02)
    rbox(bm, (s * 5.4, -6.0, F + .71), (.76, 2.0, .10), CREAM, soft=.04)
    rbox(bm, (s * 5.4, -6.55, F + .81), (.78, .55, .06), BLANKET, soft=.025)     # the blanket is turned down already
    for k in range(3):                                # bunks beside the door, two high
        for lvl in (.42, 1.62):
            x = s * (2.15 + k * 1.72 + .0)
            if abs(x) > 6.2 and lvl > 1:
                continue
            rbox(bm, (x, -17.55, F + lvl - .08), (1.62, 1.05, .08), WOOD)
            rbox(bm, (x, -17.55, F + lvl), (1.55, 1.0, .14), CREAM, soft=.05)
            rbox(bm, (x + .5, -17.6, F + lvl + .14), (.46, .74, .12), BLANKET, soft=.045)
        rbox(bm, (s * (1.28 + k * 1.72), -17.55, F), (.07, 1.1, 2.6), FRAME)
    rbox(bm, (s * (1.28 + 3 * 1.72), -17.55, F), (.07, 1.1, 2.3), FRAME)
    rbox(bm, (s * 3.6, -3.72, F), (2.6, .46, 2.15), FRAME)              # the warmer: blankets in rows, kept hot by the pipe behind them
    for r in range(4):
        for c in range(4):
            rbox(bm, (s * 3.6 + (c - 1.5) * .6, -3.97, F + .22 + r * .48), (.50, .16, .30), (CREAM, BLANKET, FELT)[(r + c * 2) % 3], soft=.06)
        rbox(bm, (s * 3.6, -3.965, F + .17 + r * .48), (2.5, .05, .025), LAMP, soft=.005)
rbox(bm, (0, -3.85, F), (3.4, .62, .88), FRAME)                          # hot water, and something to hold
rbox(bm, (0, -3.87, F + .88), (3.5, .70, .05), WOOD, soft=.02)
lathe(bm, Matrix.Translation((-.9, -3.8, F + .93)), [(0, .20), (.5, .20), (.56, .12)], [GREY, GREY], (None, GREY), 24)
for k in range(7):
    lathe(bm, Matrix.Translation((.1 + k * .17, -3.85 - .07 * (k % 2), F + .93)), [(0, .038), (.10, .045)], [CREAM if k % 3 else STONE], (None, DARK), 16)
finish(bm, "Warm_Furniture", WM)
bm = bmesh.new()                                      # the wide pipe that warms every cabin aboard comes through here first
for x in (-1.35, 1.35):
    tube(bm, (x, -18.4, F + 3.42), (x, -3.4, F + 3.42), .24, GREY, 20)
    for y in (-16, -11.2, -6.4):
        tube(bm, (x, y - .1, F + 3.42), (x, y + .1, F + 3.42), .275, CORAL, 20)
for s in (-1, 1):
    for y in (-15.8, -11.4, -9.2, -3.9):
        rbox(bm, (s * 7.72, y, F + 1.55), (.12, .16, .30), LAMP, soft=.03)
        shine((s * 7.5, y, F + 1.65), 17, .25, (1, .72, .45), (-s, 0, 0))
    rbox(bm, (s * 5.4, -6.0, F + 3.42), (.5, .5, .07), LAMP, soft=.02)       # work light over the litters only
    shine((s * 5.4, -6.0, F + 3.38), 38, .5, (1, .80, .60))
    shine((s * 3.6, -4.4, F + 1.3), 8, 1.2, (1, .6, .3), (0, -1, 0))
rbox(bm, (0, -19.8, F + 2.6), (.3, .3, .08), LAMP, soft=.02)
shine((0, -19.8, F + 2.55), 16, .3, (1, .72, .45))
finish(bm, "Warm_Lamps", WM)
for i, (s, n) in enumerate(((0, "Room_Bridge"), (1, "Room_Warm"))):
    empty(f"Entry_{i + 1:02d}", root, (1.8, -37.6, 0) if not i else (0, -18.2, F), 0 if not i else 180)


# ---------------------------------------------------------------- pictures
def sky():
    w = bpy.data.worlds.new("W")
    sc.world = w
    w.use_nodes = True
    nt = w.node_tree
    bg = nt.nodes["Background"]
    co, vo, ra = nt.nodes.new("ShaderNodeTexCoord"), nt.nodes.new("ShaderNodeTexVoronoi"), nt.nodes.new("ShaderNodeValToRGB")
    vo.inputs["Scale"].default_value = 210
    ra.color_ramp.elements[0].color, ra.color_ramp.elements[1].position, ra.color_ramp.elements[1].color = (1, 1, 1, 1), .06, (.0035, .005, .010, 1)
    nt.links.new(co.outputs["Generated"], vo.inputs["Vector"])
    nt.links.new(vo.outputs["Distance"], ra.inputs[0])
    nt.links.new(ra.outputs[0], bg.inputs[0])

    def sun(d, e, c):
        lamp = bpy.data.lights.new("S", "SUN")
        lamp.energy, lamp.color, lamp.angle = e, c, .02
        o = bpy.data.objects.new("S", lamp)
        o.rotation_euler = (-Vector(d)).to_track_quat("-Z", "Y").to_euler()
        sc.collection.objects.link(o)
    sun((1.0, -.75, 1.0), 2.6, (1, .95, .88))
    sun((-.9, .6, .1), .7, (.45, .6, 1))
    sun((-.3, -.9, -.8), .45, (.6, .7, 1))


VIEWS = {                                             # eye, what it looks at, lens in mm
    "ahead": ((15, -190, -42), (0, -30, -2.5), 92), "ahead_low": ((-6, -130, -62), (0, -30, -2), 44), "side": ((150, -18, 4), (0, 0, -1), 46), "three_quarter": ((92, -122, 34), (0, -3, -3), 48),
    "aft": ((-80, 125, 40), (0, 2, -3), 48), "airlock": ((27, -18, -10), (11, -6.5, -13), 40), "chin": ((9, -74, -7), (0, -50, -1.5), 40),
    "watch_in": ((1.8, -37.9, 1.6), (-.5, -47, .9), 17), "watch_desk": ((.78, -45.7, 1.28), (-.5, -52, 1.15), 18), "watch_pair": ((2.3, -43.6, 1.6), (-1.6, -46.9, .8), 20),
    "watch_back": ((.9, -52.6, 1.6), (-.4, -42, .9), 17), "watch_lamp": ((-1.4, -44.1, 1.55), (-4.0, -45.5, 1.1), 24),
    "warm_in": ((8.2, -6.0, F + 1.6), (0, -10.3, F + .9), 17), "warm_hearth": ((4.9, -7.0, F + 1.6), (-2.5, -13.5, F + .8), 18), "warm_bench": ((2.3, -12.9, F + 1.15), (-3.5, -7.5, F + .9), 18),
    "warm_back": ((-.6, -17.9, F + 1.6), (1.2, -6, F + .8), 17), "warm_window": ((4.2, -12.0, F + 1.6), (8.6, -14.2, F + 1.5), 20)}


def far(name):
    """The ship beside the Common Resolve, 2 and 20 km away, on a screen of 1920 pixels that shows 85 degrees: the cut-out as it is, and enlarged."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(ROOT, "common-resolve", "common_resolve.glb"))
    other = [o for o in bpy.data.objects if o not in before]
    for o in other:
        if kit.is_helper(o) or o.name.startswith(("Icosphere", "Collision")) or o.type == "LIGHT":
            o.hide_render = True
        if not o.parent:
            o.location.x += -230
    way = Vector((.35, -1, -.16)).normalized()
    for km in (2, 20):
        cam.location = Vector((-105, 0, 0)) + way * km * 1000
        cam.rotation_euler = (-way).to_track_quat("-Z", "Y").to_euler()
        cam.data.angle, cam.data.clip_end, cam.data.clip_start = math.radians(85), 50000, 10
        sc.render.resolution_x, sc.render.resolution_y = 1920, 1080
        half = .13 if km == 2 else .0135
        sc.render.use_border = sc.render.use_crop_to_border = True
        sc.render.border_min_x, sc.render.border_max_x = .5 - half, .5 + half
        sc.render.border_min_y, sc.render.border_max_y = .5 - half, .5 + half
        sc.render.filepath = os.path.join(OUT, f"far_{km}km.png")
        bpy.ops.render.render(write_still=True)


if "model" in PICK:
    kit.HERE = OUT
    kit.export("long_winter.glb", root)
    WR.parent = WM.parent = None                      # the hull alone, to compare with the floor plan
    kit.export("long_winter_hull.glb", root)
    WR.parent = WM.parent = root
    print("TRIANGLES", kit.triangles(root))
pics = [p for p in PICK if p != "model"]
if pics:
    sky()
    for at, watts, size, color, toward in LIGHTS:
        d = bpy.data.lights.new("L", "AREA")
        d.energy, d.size, d.color = watts, size, color
        o = bpy.data.objects.new("L", d)
        o["watts"] = watts
        o.location, o.rotation_euler = at, toward.to_track_quat("-Z", "Y").to_euler()
        sc.collection.objects.link(o)
    cam = bpy.data.objects.new("C", bpy.data.cameras.new("C"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.data.clip_start, cam.data.clip_end = .05, 5000
    sc.render.resolution_x, sc.render.resolution_y = 1600, 900
    sc.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "OPTIX"
    prefs.get_devices()
    for q in prefs.devices:
        q.use = q.type == "OPTIX"
    sc.cycles.device = "GPU" if any(q.use for q in prefs.devices) else "CPU"
    sc.cycles.samples, sc.cycles.use_denoising = 128, True
    sc.view_settings.view_transform, sc.view_settings.look = "AgX", "AgX - Medium High Contrast"
    for p in pics:
        if p == "far":
            continue
        eye, at, lens = VIEWS[p]
        cam.location, cam.data.lens = eye, lens
        cam.rotation_euler = (Vector(at) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()
        inside = p.startswith(("watch", "warm"))
        sc.view_settings.exposure = .6 if inside else 0
        for o in sc.objects:                          # an eye in a room is used to its light; from space the same lamps are seen at the exposure of the sunlit hull
            if o.type == "LIGHT" and o.data.type == "AREA":
                o.data.energy = o.get("watts", o.data.energy) * (1 if inside else 4)
        sc.render.filepath = os.path.join(OUT, p + ".png")
        bpy.ops.render.render(write_still=True)
        print("PICTURE", p, flush=True)
    if "far" in pics:
        sc.view_settings.exposure = 0
        far("far")
