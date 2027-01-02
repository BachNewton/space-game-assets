"""Builds the hull of the Long Winter: a village of hexagonal houses, each behind its own lit window, plated against ice.

    python tools/run_blender.py long-winter/build_hull.py <out folder> [bake] [model] [pictures ...]

bake writes window_views.jpg beside this script: what one sees of the life behind the windows, lit by its own lamps. model writes <out folder>/long_winter.glb.
The other words are pictures: ahead ahead_low side three_quarter aft airlock chin plates roof window far. Run hull_pictures.py first; form.py holds the measures and the materials.

The prisms are staggered so that none stands in another's view. Plates lie like shingles, each over the front edge of the one behind it, so that ice slides off toward the stern.
Only the sides that look outward carry plates. Where two houses face each other they stay dark, and the pipes that share their warmth run there.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from form import *  # noqa: E402,F403
from form import bmesh, bpy, kit, math, random  # noqa: E402

OUT, PICK = os.path.abspath(kit.ARGS[0]), kit.ARGS[1:]
root = empty("LongWinter", None)
HULL = empty("Hull", root)
WAYS = ways()
NEAR = {}                                             # bolts, grips and cords of a section, which only somebody near can see
MARKS = {k: [] for k in ("Grab", "Escape", "RCS", "Muzzle", "Launcher")}
layers.begin(130)                                                         # how far layers lie apart on something as large as a ship
COUNT = {"plates": 0, "gouges": 0}
V = Vector


def near(name):
    return NEAR.setdefault(name, bmesh.new())


# ================================================================ plates
def area(p):
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(p, p[1:] + p[:1])) / 2


def narrow(p):
    return min(max(q[i] for q in p) - min(q[i] for q in p) for i in (0, 1))


def minus(cell, gaps):
    """A convex cell without the windows in it: pieces ahead of, behind, above and below each."""
    todo = [cell]
    for y0, y1, u0, u1 in gaps:
        new = []
        for p in todo:
            mid = clip(clip(p, 1, 0, y1), -1, 0, -y0)
            if len(mid) < 3 or max(q[1] for q in mid) <= u0 + .01 or min(q[1] for q in mid) >= u1 - .01:
                new.append(p)
                continue
            new += [q for q in (clip(p, 1, 0, y0), clip(p, -1, 0, -y1), clip(mid, 0, 1, u0), clip(mid, 0, -1, -u1)) if len(q) > 2]
        todo = new
    return [p for p in todo if area(p) > .18 and narrow(p) > .22]


def clean(p):
    """An outline without corners that lie on each other."""
    return [q for q, r in zip(p, p[1:] + p[:1]) if math.dist(q, r) > .03]


def mirrored(put):
    return (put(1, 0, 0) - put(0, 0, 0)).cross(put(0, 1, 0) - put(0, 0, 0)).dot(put(0, 0, 1) - put(0, 0, 0)) < 0


def shingle(bm, put, poly, h, tone, isle, mat=FROST, bevel=.035):
    """One plate. put(y, u, h) is the point h over the skin; h(y) is how high the plate lies there. Its rubbed edges shine through the paint."""
    poly = clean(shrink(clean(poly), .010))                                    # a seam, so that the sides of neighbors don't lie in one plane
    if len(poly) < 3 or area(poly) < .15:
        return False
    rings = [(poly, lambda y: -.02, .45), (poly, lambda y: h(y) - bevel, .55), (shrink(poly, bevel), h, .74)]
    if narrow(poly) > .75:
        rings.append((shrink(poly, .20), h, 1))
    if any(area(r) < .02 or len(r) != len(poly) for r, _, _ in rings):
        return False
    lay, isl = bm.loops.layers.float_color.get("Tone") or bm.loops.layers.float_color.new("Tone"), bm.faces.layers.int.get("isle") or bm.faces.layers.int.new("isle")
    flip = mirrored(put)
    loops = [[bm.verts.new(put(y, u, z(y))) for y, u in r] for r, z, _ in rings]
    shade = {v: t * tone for l, (_, _, t) in zip(loops, rings) for v in l}
    n = len(poly)
    faces = [((a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]), (mat, BARE, mat)[i]) for i, (a, b) in enumerate(zip(loops, loops[1:])) for k in range(n)]
    faces.append((loops[-1], mat))
    for vs, m in faces:
        f = bm.faces.new(vs[::-1] if flip else vs)
        f.material_index, f[isl] = m, isle
        for l in f.loops:
            t = shade[l.vert] if m != BARE else .8
            l[lay] = (t, t, t, 1)
    COUNT["plates"] += 1
    return True


def bolt(bm, at, out, r=.030, h=.028, mat=GREY):
    lathe(bm, pointing(at, out), [(-.01, r), (h, r * .94)], [mat], (None, mat), 6)


def gouge(bm, put, y, u, h, long_, wide, turn):
    """Where ice has torn the paint off: bright metal between two ragged lips."""
    lay = layers.step(2)
    c, s, n, side, flip = math.cos(turn), math.sin(turn), 7, ([], []), mirrored(put)
    for i in range(n + 1):
        t = i / n
        w = wide * math.sin(math.pi * (t ** .7 * .98 + .01)) * random.uniform(.7, 1.1) / 2 + .002
        a = (t - .5) * long_
        for k, e in enumerate((-1, 1)):
            side[k].append((y + a * c - e * w * s, u + a * s + e * w * c))
    P = lambda q, z: bm.verts.new(put(q[0], q[1], h(q[0]) + z))               # noqa: E731
    for i in range(n):
        f = [P(side[0][i], lay), P(side[0][i + 1], lay), P(side[1][i + 1], lay), P(side[1][i], lay)]
        bm.faces.new(f[::-1] if flip else f).material_index = BARE
        for k, e in enumerate((-1, 1)):               # the lips stand up, and catch the light
            a, b = side[k][i], side[k][i + 1]
            o = lambda q: (q[0] - e * s * .022, q[1] + e * c * .022)           # noqa: E731,B023
            for q in ((P(a, lay), P(b, lay), P(b, .016), P(a, .016)), (P(a, .016), P(b, .016), P(o(b), -.002), P(o(a), -.002))):
                bm.faces.new(q if (e > 0) != flip else q[::-1]).material_index = GREY
    COUNT["gouges"] += 1


def frame_at(put, y, u, h):
    """Axes on a plate: x along the hull, z outward."""
    x = (put(y + .5, u, h(y + .5)) - put(y - .5, u, h(y - .5))).normalized()
    z = put(0, 0, 1) - put(0, 0, 0)
    z = (z - x * z.dot(x)).normalized()
    return Matrix.Translation(put(y, u, h(y))) @ Matrix((x, z.cross(x), z)).transposed().to_4x4()


def clad(name, bm, put, region, gaps=(), rows=3, long_=(2.3, 4.6), rise=(.035, .15), seed=0, stripe=None, hurt=.12):
    """Covers a flat side with plates. region and gaps in (y, u); gaps are windows as y0, y1, u0, u1."""
    rnd = random.Random(seed)
    random.seed(seed)
    if area(region) < 0:
        region = region[::-1]
    nb, out = near(name), (put(0, 0, 1) - put(0, 0, 0)).normalized()
    u0, u1 = min(p[1] for p in region) + .02, max(p[1] for p in region) - .02
    y0, y1 = min(p[0] for p in region), max(p[0] for p in region)
    wide = (u1 - u0) / rows
    wider = [(a - .17, b + .17, c - .17, d + .17) for a, b, c, d in gaps]
    for r in range(rows):
        a, b = u0 + r * wide + .014, u0 + (r + 1) * wide - .014
        y, odd = y0 - rnd.uniform(0, long_[0]), 0
        while y < y1 - .05:
            l = rnd.uniform(*long_)
            if y1 - (y + l) < 1.1:
                l = y1 - y
            cell = clip(clip(clip(clip(region, 1, 0, y + l), -1, 0, -y), 0, 1, b - odd * .007), 0, -1, -a - odd * .007)           # every other plate is a little narrower, where it lies under the next
            odd = 1 - odd
            h = lambda q, s=y, z=l: rise[0] + (rise[1] - rise[0]) * min(max((q - s) / z, 0), 1)            # noqa: E731
            new = rnd.random()
            tone = rnd.uniform(.84, .99) if new > .07 else .60
            mat = CORAL if stripe and stripe[0] < y + l / 2 < stripe[1] else FROST if new < .93 else GREY
            for piece in minus(cell, wider) if len(cell) > 2 else []:
                if abs(min(q[0] for q in piece) - y) < .02 and y > y0 + .2:    # tucked under the plate ahead
                    piece = [(q[0] - .15 if abs(q[0] - y) < .02 else q[0], q[1]) for q in piece]
                if not shingle(bm, put, piece, h, tone, rnd.randrange(1, 1 << 30), mat):
                    continue
                (ya, yb), (ua, ub) = ((min(q[i] for q in piece), max(q[i] for q in piece)) for i in (0, 1))
                if yb - ya < 1.2 or len(piece) != 4:
                    continue
                if rnd.random() < .6:                 # bolts along the edge that lies on top
                    k = max(2, round((ub - ua) / .5))
                    for i in range(k):
                        u = ua + .13 + (ub - ua - .26) * i / (k - 1)
                        bolt(nb, put(yb - .11, u, h(yb - .11)), out)
                        bolt(nb, put(yb - .21, u, h(yb - .21)), out, .018, .014)
                what, m = rnd.random(), frame_at(put, (ya + yb) / 2, (ua + ub) / 2, h)
                if what < hurt:
                    for _ in range(rnd.randint(1, 3)):
                        long_g = rnd.uniform(.5, 1.0) if yb - ya < 2.6 else rnd.uniform(.7, 1.8)
                        gouge(bm, put, rnd.uniform(ya + long_g / 2 + .15, yb - long_g / 2 - .05), rnd.uniform(ua + .25, max(ua + .26, ub - .25)), h, long_g, rnd.uniform(.02, .07), rnd.uniform(-.12, .12))
                elif what < hurt + .07 and ub - ua > 1:                        # a patch, bolted over an older wound
                    w, d = rnd.uniform(.6, 1.0), rnd.uniform(.45, .75)
                    rbox(bm, (0, 0, -.03), (w, d, .065), GREY if rnd.random() < .6 else FROST, rnd.uniform(-5, 5), .012, m)
                    for sx in (-1, 0, 1):
                        for sy in (-1, 1):
                            bolt(nb, m @ V((sx * (w / 2 - .09), sy * (d / 2 - .09), .035)), out, .022, .02)
                elif what < hurt + .14:               # a cover over a valve, with a ring to pull
                    rbox(nb, (0, 0, -.03), (.42, .32, .065), FROST, 0, .012, m)
                    pipe_run(nb, [m @ V(q) for q in ((-.07, 0, .02), (-.07, 0, .06), (.07, 0, .06), (.07, 0, .02))], .011, CORAL, 6)
            y += l


def on_side(body, k):
    """put(y, u, h) for side k of a prism: h over the skin."""
    m, t, n = body.side(k)
    return lambda y, u, h: m + t * u + n * h + V((0, y, 0))


def region_of(body, k, start=None, end=None, edge=.02):
    """The outline of side k in (y, u), from the slant of the bow to the stern, or a stretch of it."""
    m, t, _ = body.side(k)
    a, b = body.o[k], body.o[(k + 1) % len(body.o)]
    L = math.dist(a, b) / 2 - edge
    ends = sorted([-L, L] + ([body.at_height(k, body.bend)] if body.bend is not None and min(a[1], b[1]) < body.bend < max(a[1], b[1]) else []))
    at = lambda u: body.bow((m + t * u).x, (m + t * u).z)                      # noqa: E731
    p = [(body.stern - .03, ends[0]), (body.stern - .03, ends[-1]), *((at(u) + .03, u) for u in ends[::-1])]
    p = p if area(p) > 0 else p[::-1]
    if start is not None:
        p = clip(p, -1, 0, -start)
    return clip(p, 1, 0, end) if end is not None else p


def framed(bm, nb, put, gap, high=.24, wide=.15, mat=SLATE, bar=True):
    """The deep slate frame round a window in a side, proud of the plates, with a ledge that keeps the snow off."""
    y0, y1, u0, u1 = gap
    ring = lambda g, h: [put(y, u, h) for y, u in ((y0 - g, u0 - g), (y1 + g, u0 - g), (y1 + g, u1 + g), (y0 - g, u1 + g))]      # noqa: E731
    loft(bm, [ring(wide, -.02), ring(wide, high - .03), ring(wide - .03, high), ring(.03, high), ring(0, high - .03), ring(0, -.02)], [mat, GREY, mat, GREY, mat])
    if bar:
        y = (y0 + y1) / 2
        loft(bm, [[put(y + a, u, h) for a, h in ((-.028, -.20), (.028, -.20), (.028, .10), (-.028, .10))] for u in (u0 - .01, u1 + .01)], [mat], (mat, mat))
    for a, b in ((y0, u0), (y1, u0), (y1, u1), (y0, u1)):
        s, t = math.copysign(wide * .55, a - (y0 + y1) / 2), math.copysign(wide * .55, b - (u0 + u1) / 2)
        bolt(nb, put(a + s, b + t, high), put(0, 0, 1) - put(0, 0, 0), .022, .018)


def hood(bm, body, ahead=.42, wide=.62, high=.27, lip=.46, mark=CORAL):
    """The heavy slate frame of a bow. It stands well ahead of the glass, so the window lies deep in it, out of the ice."""
    ring = lambda d, w: [V((x, body.bow(*p) + w, z)) for p, (x, z) in zip(body.o, shrink(body.o, d))]         # noqa: E731
    loft(bm, [ring(-.02, wide), ring(-high, wide - .06), ring(-high, -ahead + .10), ring(-high + .10, -ahead), ring(lip - .10, -ahead), ring(lip - .05, -ahead + .05), ring(lip, -ahead + .14), ring(lip, .02)],
         [SLATE, SLATE, GREY, SLATE, mark, GREY, SLATE])


def fence(bm, nb, a, b, out, high=.62, every=2.2):
    """A snow fence along an edge: three slats on leaning posts. It breaks the drift, and somebody outside hooks on to it."""
    a, b, out = V(a), V(b), V(out).normalized()
    n, way = max(2, round((b - a).length / every) + 1), (b - a).normalized()
    side = Matrix((way, out.cross(way), out)).transposed().to_4x4()
    for i in range(n):
        m = Matrix.Translation(a.lerp(b, i / (n - 1))) @ side
        rbox(bm, (0, 0, -.05), (.05, .11, high + .07), SLATE, 0, .012, m)
        rbox(nb, (0, 0, .0), (.20, .22, .03), GREY, 0, .008, m)
    for k, h in enumerate((.20, .38, .57)):
        m = Matrix.Translation(a + out * h * high / .62 + out.cross(way) * .065) @ side
        rbox(bm, ((b - a).length / 2, 0, -.045), ((b - a).length + .2, .022, .09), FROST if k < 2 else CORAL, 0, .006, m)
    for i in range(0, n, 4):
        MARKS["Grab"].append((a.lerp(b, i / (n - 1)) + out * high, out))


def grab_line(nb, a, b, out, drop, span=1.5, sag=.26, h=.10):
    """A coral cord that hangs in loops from eye bolts, as on a lifeboat: whoever drifts by can catch it with a mitten."""
    a, b, out, drop = V(a), V(b), V(out).normalized(), V(drop).normalized()
    n, pts = max(1, round((b - a).length / span)), []
    for i in range(n + 1):
        p = a.lerp(b, i / n) + out * h
        tube(nb, p - out * (h + .02), p + out * .02, .016, GREY, 5)
        pts.append(p)
        if i < n:
            q = a.lerp(b, (i + 1) / n) + out * h
            pts += [p.lerp(q, t) + drop * sag * 4 * t * (1 - t) + out * .04 * math.sin(math.pi * t) for t in (.14, .3, .5, .7, .86)]
    pipe_run(nb, pts, .020, CORD, 6)
    for i in range(0, n + 1, 3):
        MARKS["Grab"].append((a.lerp(b, i / n) + out * h, out))


def grip(nb, p, way, out, wide=.34, h=.10, mat=CORAL):
    """A handle, bound with cord where the hand goes."""
    p, way, out = V(p), V(way).normalized(), V(out).normalized()
    pipe_run(nb, [p - way * wide / 2 - out * .02, p - way * wide / 2 + out * (h - .03), p - way * (wide / 2 - .03) + out * h, p + way * (wide / 2 - .03) + out * h, p + way * wide / 2 + out * (h - .03), p + way * wide / 2 - out * .02], .016, mat, 7)
    tube(nb, p - way * wide * .28 + out * h, p + way * wide * .28 + out * h, .021, CORD, 8)


def gaps_of(body, windows, k):
    return [(y0, y1, *sorted((body.at_height(k, z0), body.at_height(k, z1)))) for s, y0, y1, z0, z1 in windows if s == k]


def polar(a, r, y=0):
    return V((r * math.cos(math.radians(a)), y, r * math.sin(math.radians(a))))


def between(a, b):
    """The turn from direction b to direction a, in degrees."""
    return (a - b + 180) % 360 - 180


def outward(out):
    """Axes on a surface that looks toward out: x aft along the hull."""
    return Matrix((V((0, 1, 0)), V(out).normalized().cross(V((0, 1, 0))), V(out).normalized())).transposed().to_4x4()


def cage_lamp(bm, at, out, mat, k=1.0):
    """A running light in a cage."""
    m = pointing(at, out)
    lathe(bm, m, [(-.02, .16 * k), (.06 * k, .15 * k), (.08 * k, .10 * k)], [SLATE, GREY], (None, GREY), 12)
    lathe(bm, m, [(.07 * k, .085 * k), (.22 * k, .085 * k), (.27 * k, .03 * k)], [mat, mat], (None, mat), 12)
    for i in range(4):
        a = math.tau * i / 4 + .4
        d = V((math.cos(a), math.sin(a), 0)) * .12 * k
        pipe_run(bm, [m @ (d + V((0, 0, .04 * k))), m @ (d + V((0, 0, .26 * k))), m @ (d * .2 + V((0, 0, .34 * k)))], .011 * k, GREY, 5)


frames = bmesh.new()

# ================================================================ the watch house: an upright chin with the docking port, and the raked window of the watch room above it
WATCH = Body(hexagon(9.6), lambda x, z: -56 + .8 * max(z + 1, 0), -36, bend=-1)
PORT = V((0, -56.0, -2.85))
port_hole = [(.95 * math.cos(math.tau * i / 24), -2.85 + .95 * math.sin(math.tau * i / 24)) for i in range(24)]
watch_windows = [(s, y - .75, y + .75, 1.0, 2.35) for s in (0, 2) for y in (-50.2, -47.7, -45.2, -42.7, -40.2)]
watch_windows += [(s, y - .7, y + .7, -2.95, -1.75) for s in (3, 5) for y in (-51.5, -49.2, -46.9)] + [(5, y - .7, y + .7, -2.95, -1.75) for y in (-43.2, -40.6)]
bow_panes = lights(hexagon(9.6), .78, .95, 3.35, pane=.98, rib=.13)
bm = WATCH.build(watch_windows, bow_panes + [port_hole], skin=SLATE, open_holes=[port_hole])
carve(bm, WAYS)
for k in range(6):
    put, gaps = on_side(WATCH, k), gaps_of(WATCH, watch_windows, k)
    clad("Section_01", bm, put, clip(region_of(WATCH, k), 1, 0, -36.9), gaps, 3, seed=10 + k)
    for g in gaps:
        framed(bm, near("Section_01"), put, g)
chin = clip(shrink(hexagon(9.6), .50), 0, 1, -1.25)
for i, side in enumerate((clip(chin, 1, 0, -1.9), clip(chin, -1, 0, -1.9))):   # plates left and right of the port
    for j, (z0, z1) in enumerate(((-4.4, -2.72), (-2.69, -1.25))):
        shingle(bm, lambda x, z, h: V((x, -56 - h, z)), clip(clip(side, 0, 1, z1), 0, -1, -z0), lambda q: .09, .93, 77 + i * 2 + j)
finish(bm, "Section_01_Watch_House", HULL)
hood(frames, WATCH)
WATCH.hoop(frames, -38.6, high=.3)
nb = near("Section_01")
corner = [V((x, 0, z)) * 1.02 for x, z in WATCH.o]
for k in (1, 2):                                                               # the two edges of the roof
    fence(frames, nb, corner[k] + V((0, -51.0, 0)), corner[k] + V((0, -39.4, 0)), corner[k])
for k in (0, 3):                                                               # the widest line: grab lines at the height of a drifting hand
    grab_line(nb, corner[k] + V((0, -53.6, .05)), corner[k] + V((0, -39.2, .05)), corner[k], (0, 0, -1))

# ================================================================ the core: briefing room, the walk, the engine room. Its windows are in the lit gap between the houses
CORE = Body(hexagon(9.0), -35, 43)
gap_windows = [(s, y - .6, y + .6, .9, 2.2) for s in (0, 2) for y in (-12.0, -8.0, -4.0)]
bm = CORE.build(gap_windows, skin=SLATE)
for s in (0, 2):
    for g in gaps_of(CORE, gap_windows, s):
        framed(bm, near("Section_02"), on_side(CORE, s), g, .12, .12)
for y in (-10.8, -5.2, 17, 20, 24, 27):                                        # ribs that carry the load past the coils
    CORE.hoop(bm, y, .22, .16, SLATE)
for k in range(6):
    put = on_side(CORE, k)
    for y0, y1 in ((-10.5, -5.5), (17.3, 26.7)):
        for u in (-1.9, 1.9):
            pipe_run(bm, [put(y, u, .16) for y in (y0, y1)], .09, GREY, 8)
loft(bm, [[V((x, y, z)) for x, z in hexagon(8.2)] for y in (-36.05, -34.9)], [DARK])        # the neck between the watch house and the core
carve(bm, WAYS)
finish(bm, "Section_02_Core", HULL)

# ================================================================ the houses
BREAKS = ((-12, -4), (16, 28))                                                 # where the houses stop and the coil collars sit


def leaning(ang, dist, f, bow, slope):
    """A bow that reaches farthest ahead on the side toward the ship's axis."""
    c, s, R = math.cos(math.radians(ang)), math.sin(math.radians(ang)), f / S3
    return lambda x, z: bow + slope * (R + (x - dist * c) * c + (z - dist * s) * s)


def centre(ang, dist):
    return dist * math.cos(math.radians(ang)), dist * math.sin(math.radians(ang))


OUT_D = 10 * S3 / 2 + (4.3 + 4.0 + 1.1 - 2.5) / (S3 / 2)
WARDS = (("Port", 0, -15), ("Top_Port", 60, -31), ("Top_Starboard", 120, -21), ("Starboard", 180, -12))
HOUSES = {"Port": (30, -40, 2.3, 5.5, (1.5, 5.6)), "Top": (90, -42, 8.4, None, (7.6,)), "Starboard": (150, -40, 2.3, 5.5, (1.5, 5.6)),
          "Lower_Starboard": (210, -36, -5.6, None, (-6.45, -3.0)), "Lower_Port": (330, -36, -5.6, None, (-6.45, -3.0))}
houses, wards, FLANKS = {}, {}, {}
for n, (name, (ang, bow, low, beam, floors)) in enumerate(HOUSES.items()):
    cx, cz = centre(ang, 10)
    o = hexagon(8.6, cx, cz)
    lean = leaning(ang, 10, 8.6, bow, .62)
    top = cz + 3.25 if ang < 200 else -3.3
    flank = []
    if ang in (30, 150):                                                       # the houses look out between the wards, which begin farther aft
        flank = [({30: 5, 150: 3}[ang], y - .6, y + .6, 2.35, 3.7) for y in (-32.4, -29.9, -27.4, -20.4, -17.9)]
    elif ang > 200:
        flank = [(0 if ang == 330 else 2, y - .6, y + .6, -4.45, -3.15) for y in (-28.0, -25.6, -21.6)]
    FLANKS[name] = flank
    for part, (a, b) in enumerate(((bow, BREAKS[0][0]), (BREAKS[0][1], BREAKS[1][0]), (BREAKS[1][1], 40))):
        body = Body(o, lean if not part else a, b)
        sec = f"Section_{3 + n * 3 + part:02d}"
        nb = near(sec)
        bm = body.build(flank, lights(o, .85, low, top, pane=.84, rib=.12, beam=beam), skin=SLATE) if not part else body.build(skin=SLATE, lining=DARK)
        carve(bm, WAYS)
        for k in range(6):
            turn = between(30 + 60 * k, ang)
            if abs(turn) > 61:
                continue
            put = on_side(body, k)
            cover = [w for w in WARDS if turn and abs(between(w[1], ang + math.copysign(30, turn))) < 5]      # a ward covers this side from its bow on
            for s, e in (((None, min(cover[0][2] + 5.5, b)), (max(cover[0][2] + 52, a), None)) if cover else ((None, None),)):
                if (e is not None and e <= (bow if not part else a) + .8) or (s is not None and s >= b - .8):
                    continue
                reg = region_of(body, k, s, e)
                if len(reg) > 2:
                    clad(sec, bm, put, reg, gaps_of(body, flank, k), 3, seed=100 + n * 40 + part * 7 + k, hurt=.20 if not part else .10)
            for g in gaps_of(body, flank, k):
                framed(bm, nb, put, g)
        if not part:
            carve(bm, WAYS)
            carve(nb, WAYS)
        finish(bm, f"{sec}_House_{name}_{'abc'[part]}", HULL)
        if not part:
            hood(frames, body)
            houses[name] = body
            ys = [-25.6 if ang != 90 else -26, -13.2]
        else:
            ys = [a + 1.2, b - 1.2] if part == 1 else [a + 1.2, 38.8]
        for y in ys:
            body.hoop(frames, y, high=.27)
        for k in range(6):
            if abs(between(60 * k, ang)) > 31:
                continue
            e = V((o[k][0], 0, o[k][1]))
            out = (e - V((cx, 0, cz))).normalized()
            p, s, t = e + out * .05, lean(e.x, e.z) + 2.5 if not part else a + 1.9, ys[0] - .6 if not part else b - 1.9
            if ang < 200 and e.z > cz - .5 and t - s > 4:
                fence(frames, nb, p + V((0, s, 0)), p + V((0, t, 0)), out)
                if not part:
                    fence(frames, nb, p + V((0, ys[0] + .6, 0)), p + V((0, ys[1] - .6, 0)), out)
            elif t - s > 3:
                for i in range(int((t - s) / 1.6)):
                    grip(nb, p + V((0, s + .8 + i * 1.6, 0)) + out * .08, (0, 1, 0), out)

# the porches: closed bridges from the core to the houses, with the steps and a small lift side by side
bm = bmesh.new()
for ang in (30, 150):
    n, t = polar(ang, 1), polar(ang + 90, 1 if ang == 30 else -1)
    ring = lambda y, d, e=0: [n * a + t * b + V((0, y, 0)) for a, b in ((4.42 - e, -3.45 + d), (5.78 + e, -3.45 + d), (5.78 + e, 2.35 - d), (4.42 - e, 2.35 - d))]     # noqa: E731,B023
    loft(bm, [ring(y, d) for y, d in ((-25.75, .12), (-25.6, 0), (-21.35, 0), (-21.2, .12))], [SLATE] * 3, (SLATE, SLATE))
    for y in (-25.2, -23.5, -21.75):
        loft(bm, [ring(q, -.09, .03) for q in (y - .11, y + .11)], [GREY], (GREY, GREY))
carve(bm, WAYS)
finish(bm, "Porches", HULL)

# the pipes that share the warmth: they run in the dark between the houses
bm = bmesh.new()
for a, lower, upper in ((60, "Port", "Top"), (120, "Top", "Starboard"), (0, "Lower_Port", "Port"), (180, "Starboard", "Lower_Starboard")):
    y0 = max(HOUSES[lower][1], HOUSES[upper][1]) + 3.2
    for r, size, mat in ((11.25, .24, FROST), (10.55, .17, CORAL)):
        for s, e in ((y0, -12.6), (-3.4, 15.4), (28.6, 39.2)):
            s, e = (s, e) if mat == FROST else (s + .8, e - .8)
            pipe_run(bm, [polar(a, r - 1.2, s), polar(a, r - .25, s + .1), polar(a, r, s + .5), polar(a, r, e - .5), polar(a, r - .25, e - .1), polar(a, r - 1.2, e)], size, mat, 14)
            for i in range(int((e - s - 2) / 3) + 1):
                y = s + 1 + i * 3
                lathe(bm, pointing(polar(a, r, y), (0, 1, 0)), [(-.07, size - .01), (-.07, size + .06), (.07, size + .06), (.07, size - .01)], [GREY] * 3, n=14)
                if i % 2 == 0 and mat == FROST:
                    for z in (-1, 1):
                        tube(bm, polar(a, r, y) + polar(a + 90, z * size), polar(a, r, y) + polar(a + 90, z * .78), .05, SLATE, 6)
carve(bm, WAYS)
finish(bm, "Heat_Pipes", HULL)

# ================================================================ the wards: lifeboats on rails. Empty, warm, with the beds made and one lamp at the window
for n, (name, ang, bow) in enumerate(WARDS):
    cx, cz = centre(ang, OUT_D)
    own = empty(f"Shelter_{n + 1:02d}", HULL)
    o = hexagon(8.0, cx, cz)
    lean = leaning(ang, OUT_D, 8.0, bow, 1.0)
    floors = (cz - 2.9, cz + .35)
    body = wards[name] = Body(o, lean, bow + 52)
    sec = f"Section_{18 + n:02d}"
    nb = near(sec)
    outer = [k for k in range(6) if abs(between(30 + 60 * k, ang)) < 91]
    w = [(k, y - .45, y + .45, *sorted((z, z + 1.0))) for k in outer if abs(body.side(k)[2].z) < .9 for y in range(bow + 12, bow + 44, 8) for z in ((floors[1] + .9) if body.side(k)[2].z > 0 else (floors[0] + .9),)]
    bm = body.build(w, lights(o, 1.05, floors[0] + .75, cz + 2.6, pane=.78, rib=.20, beam=cz + .25), skin=SLATE)
    for k in outer:
        put = on_side(body, k)
        clad(sec, bm, put, region_of(body, k), gaps_of(body, w, k), 3, (3.0, 5.6), seed=400 + n * 10 + k, stripe=(bow + 11.2, bow + 13.0), hurt=.05)
        for g in gaps_of(body, w, k):
            framed(bm, nb, put, g, bar=False)
    hood(bm, body)
    for y in (bow + 10.4, bow + 24, bow + 45.5):
        body.hoop(bm, y, high=.27, mat=CORAL if y == bow + 10.4 else SLATE)
    for k in range(6):
        if abs(between(60 * k, ang)) < 61:
            e = V((o[k][0], 0, o[k][1]))
            out = (e - V((cx, 0, cz))).normalized()
            for s, t in ((lean(e.x, e.z) + 1.4, bow + 9.6), (bow + 11.4, bow + 23.2), (bow + 24.8, bow + 44.7)):
                if t - s > 2:
                    grab_line(nb, e + out * .05 + V((0, s, 0)), e + out * .05 + V((0, t, 0)), out, (0, 0, -1) if abs(out.z) < .9 else (1, 0, 0))
    for k in [k for k in outer if abs(between(30 + 60 * k, ang)) < 61][:2]:    # two ways out of each: what makes it a lifeboat
        m = Matrix.Translation(on_side(body, k)(bow + 36.2, 0, .16)) @ outward(body.side(k)[2])
        out = m.to_3x3() @ V((0, 0, 1))
        lathe(bm, m, [(-.14, 1.0), (.03, .98), (.06, .90), (.06, .74), (.0, .70)], [SLATE, GREY, CORAL, SLATE], (None, FROST), 24)
        for i in range(8):
            a = math.tau * (i + .5) / 8
            bolt(nb, m @ V((.94 * math.cos(a), .94 * math.sin(a), .045)), out, .028, .03)
        grip(nb, m @ V((0, 0, 0)), m.to_3x3() @ V((1, 0, 0)), out, .5, .14)
        MARKS["Escape"].append((m @ V((0, 0, .08)), out))
    finish(bm, f"{sec}_Ward_{name}", own)
    for hx in (centre(v[0], 10) for v in HOUSES.values()):                     # two rails each, on the houses beside it
        for j in range(6):
            d = V((cx - hx[0], 0, cz - hx[1]))
            nn, tt = polar(30 + 60 * j, 1), polar(120 + 60 * j, 1)
            clear, off = d.dot(nn) - 8.3, d.dot(tt) / 2
            if .05 < clear < 1.3 and abs(d.dot(tt)) < 6:
                q = Matrix.Translation(V((hx[0], 0, hx[1])) + nn * 4.3 + tt * off) @ outward(nn)
                for s in (-1, 1):
                    block(frames, ((bow + 50) / 2, s * .7, clear * .25), (26 - bow, .35, clear * .5 + .1), SLATE, q)
                for y in (bow + 20, bow + 44):
                    block(frames, (y, 0, clear * .75), (3, 2.2, clear * .5), GREY, q)

# ================================================================ the keel: the bay at the bow, the warm room between the airlocks, tanks and an engine behind
KZ = -14.3
keel_line = [(10.2, KZ), (7.55, KZ + 4.6), (-7.55, KZ + 4.6), (-10.2, KZ), (-7.55, KZ - 4.6), (7.55, KZ - 4.6)]
KEEL = Body(keel_line, -40, -2)
WARM = DECK["Deck_05"]
LOCK_Y, LOCK_IN, LOCK_OUT = -6.0, 8.56, 12.7
keel_windows = [(s, y - .75, y + .75, -12.95, -11.35) for s in (0, 2) for y in (-16.9, -14.7, -12.5, -10.3)] + [(s, y - .6, y + .6, -12.6, -11.5) for s in (0, 2) for y in (-34, -30, -26)]
bm = KEEL.build(keel_windows, skin=SLATE, bow=False, stern=False)
carve(bm, WAYS + [box_planes(*sorted((s * 7.0, s * 14)), LOCK_Y - 2.14, LOCK_Y + 2.14, WARM - .30, WARM + 2.94) for s in (1, -1)])
for k in (0, 2, 3, 4, 5):
    put, gaps = on_side(KEEL, k), gaps_of(KEEL, keel_windows, k)
    for g in gaps:
        framed(bm, near("Section_22"), put, g)
    lock = [(LOCK_Y - 2.1, LOCK_Y + 2.1, *sorted((KEEL.at_height(k, KZ - .1), KEEL.at_height(k, WARM + 2.95))))] if k in (0, 2) else []       # the housing of an airlock stands there
    clad("Section_22", bm, put, region_of(KEEL, k, -38.9, -2.0), gaps + lock, 3 if k != 4 else 7, seed=600 + k, hurt=.24 if k > 2 else .14)
finish(bm, "Section_22_Keel_Bow", HULL)
nb = near("Section_22")
for s in (1, -1):
    for y0, y1 in ((-39, -21.6), (-20.4, LOCK_Y - 2.5)):
        grab_line(nb, (s * 10.28, y0, KZ + .06), (s * 10.28, y1, KZ + .06), (s, 0, 0), (0, 0, -1), sag=.32)
    fence(frames, nb, (s * 7.75, -38.5, KZ + 4.72), (s * 7.75, -22, KZ + 4.72), (s * .5, 0, 1))

TAPER = [(-2, 10.2, 7.55, 4.6, KZ), (12, 9.0, 6.5, 4.25, -13.95), (26, 6.3, 4.3, 3.65, -13.35), (39, 4.1, 2.6, 3.0, -12.70)]
bm = bmesh.new()
rings = [[V((x, y, z + dz)) for x, dz in ((v, 0), (c, h), (-c, h), (-v, 0), (-c, -h), (c, -h))] for y, v, c, h, z in TAPER]
sweep(bm, rings, [SLATE] * 3, (None, SLATE))
for i, (p, q) in enumerate(zip(rings, rings[1:])):
    for k in (0, 2, 3, 4, 5):
        A, B, C, D = p[k], p[(k + 1) % 6], q[(k + 1) % 6], q[k]
        n_ = (B - A).cross(D - A).normalized()
        n_ = n_ if n_.dot((A + B) / 2 - V((0, A.y, TAPER[i][4]))) > 0 else -n_
        W = (B - A).length / 2

        def put(y, u, h, A=A, B=B, C=C, D=D, n_=n_, W=W):
            t, s = (y - A.y) / (C.y - A.y), u / W / 2 + .5
            return A.lerp(D, t).lerp(B.lerp(C, t), s) + n_ * h
        clad("Section_23", bm, put, [(A.y, -W), (C.y, -W), (C.y, W), (A.y, W)], (), 3 if k != 4 else 6, (2.6, 4.6), seed=640 + i * 7 + k)
finish(bm, "Section_23_Keel_Stern", HULL)
for y in (-39.5, -21, -2.0):
    KEEL.hoop(frames, y, mat=CORAL if y == -39.5 else SLATE, wide=.7 if y == -39.5 else .5, high=.27)
bm = bmesh.new()                                                               # the trunk between the keel and the core: where the stairs and the lift pass
sweep(bm, [[V((x, y, z)) for x, z in shrink(hexagon(5.2, 0, -7.1), d)] for y, d in ((-33.6, .3), (-33, 0), (38.6, 0), (39, .3))], [SLATE] * 3, (SLATE, SLATE))
for s in (1, -1):
    for z, r, mat in ((-8.3, .17, GREY), (-7.75, .11, CORAL), (-6.1, .20, FROST)):
        pipe_run(bm, [(s * 2.2, -32, z), (s * 3.1, -31.6, z), (s * 3.1, 37.2, z), (s * 2.2, 37.6, z)], r, mat, 10)
    for y in range(-30, 38, 4):
        rbox(bm, (s * 2.95, y, -8.7), (.55, .16, 3.0), SLATE, soft=.02)
carve(bm, WAYS)
finish(bm, "Section_24_Trunk", HULL)

# ================================================================ the bay and its doors
BAY = clip(clip(shrink(keel_line, .62), 0, 1, KZ + 3.95), 0, -1, -(KZ - 4.0))
bay = bmesh.new()
inner = shrink(keel_line, T)
block(bay, (0, -30.9, -18.42), (14.6, 17.9, .24), METAL)
bay.faces.new([bay.verts.new((x, -22, z)) for x, z in inner]).material_index = LINING
for y in (-38.2, -35.4, -32.0, -28.0, -24.6, -22.3):                           # ribs inside
    for k in (0, 1, 2, 3, 5):
        p0, p1 = (V((KEEL.i[q % 6][0], y, KEEL.i[q % 6][1])) for q in (k, k + 1))
        d = (p1 - p0).normalized()
        block(bay, (0, 0, .07), ((p1 - p0).length, .30, .2), FRAME, Matrix.Translation((p0 + p1) / 2) @ Matrix((d, V((0, 1, 0)), V((-d.z, 0, d.x)))).transposed().to_4x4(), .03)
for x in (-4, 0, 4):
    rbox(bay, (x, -31, KZ + 3.95), (.3, 12, .16), LAMP)
for x in (3.7, -3.7):                                                          # where the feet of a craft stand
    for s in (-1, 1):
        rbox(bay, (x + s * 1.5, -31, -18.32), (.24, 9, .02 + layers.step(2)), CORAL, soft=0)
for s, mat in ((-1, GREY), (1, CORAL)):
    pipe_run(bay, [(s * 6.9, -38.5, KZ + 3.0), (s * 6.9, -22.2, KZ + 3.0)], .14, mat, 12)
plate(bay, lambda x, z, d: V((x, -40 + d, z)), keel_line, shrink(keel_line, T), [shrink(BAY, -.03)], T, V((0, -1, 0)), SLATE, LINING, None)
carve(bay, WAYS)
finish(bay, "Bay", HULL)
for s, label in ((1, "Upper"), (-1, "Lower")):
    half = [(x, z - (KZ + s * 3.95)) for x, z in clip(BAY, 0, -s, -s * KZ)]
    bm = bmesh.new()
    gaps = lights(half, .55, -2.4, -.9, pane=1.2, rib=.22) if s > 0 else []
    plate(bm, lambda x, z, d: V((x, d, z)), half, half, gaps, .3, V((0, -1, 0)), SLATE, GREY)
    for p, q in zip(half, half[1:] + half[:1]):
        bm.faces.new([bm.verts.new(c) for c in ((p[0], 0, p[1]), (p[0], .3, p[1]), (q[0], .3, q[1]), (q[0], 0, q[1]))]).material_index = SLATE
    x0 = min(p[0] for p in half)
    w = -2 * x0 / 5
    for i in range(5):
        for j, (z0, z1) in enumerate([(-3.9, -2.62), (-.68, -.05)] if s > 0 else [(.05, 1.3), (1.33, 2.6), (2.63, 3.9)]):
            cell = clip(clip(clip(clip(half, 1, 0, x0 + (i + 1) * w - .015), -1, 0, -(x0 + i * w + .015)), 0, 1, z1), 0, -1, -z0)
            if len(cell) > 2:
                shingle(bm, lambda a, b, h: V((a, -h, b)), cell, lambda q: .055, .86 + .03 * ((i * 7 + j * 3) % 5), 9000 + i * 10 + j, FROST if (i + j) % 7 else CORAL, .025)
    door = finish(bm, f"BayDoor_01_{label}", HULL, (0, -40.10, KZ + s * 3.95))
    animate(door, "BayDoor_01_Open", "rotation_euler", [(1, (0, 0, 0)), (70, (math.radians(-100 * s), 0, 0))])
    kit.collider(f"Collision_BayDoor_01_{label}", door, [(x, y, z) for x, z in half for y in (-.06, .3)])
for i, x in enumerate((3.7, -3.7)):                                            # the craft back in, and lie with the nose out
    rest = V((x, -31.0, -18.3 + 2.25))
    empty(f"Dock_{i + 1:02d}_Rest", root, rest)
    empty(f"Dock_{i + 1:02d}_Approach", root, rest + V((0, -32, .8)))
    empty(f"Dock_{i + 1:02d}_Hold", root, rest + V((0, -62, .8)))

# ================================================================ airlocks: upright housings at the widest line of the keel, with level floors
for i, s in enumerate((1, -1)):
    n, nb, bm = i + 1, near("Section_22"), bmesh.new()
    line = [(LOCK_Y - 2.2, WARM - .35), (LOCK_Y + 2.2, WARM - .35), (LOCK_Y + 2.2, WARM + 2.35), (LOCK_Y + 1.3, WARM + 3.0), (LOCK_Y - 1.3, WARM + 3.0), (LOCK_Y - 2.2, WARM + 2.35)]
    small = shrink(line, .32)
    a, b, c, d = ([bm.verts.new((s * x, y, z)) for y, z in poly] for poly, x in ((line, LOCK_IN), (line, LOCK_OUT), (small, 8.95), (small, LOCK_OUT - .3)))
    for p, q, mat, way in ((a, b, SLATE, 1), (c, d, LINING, -1)):
        for k in range(6):
            quad = [p[k], p[(k + 1) % 6], q[(k + 1) % 6], q[k]]
            bm.faces.new(quad if way * s > 0 else quad[::-1]).material_index = mat
    for k in range(1, 6):                                                      # its own plates, on five sides
        p, q = line[k], line[(k + 1) % 6]
        L = math.dist(p, q)
        t = ((q[0] - p[0]) / L, (q[1] - p[1]) / L)
        put = lambda y, u, h, p=p, t=t, s=s: V((s * y, p[0] + t[0] * u + t[1] * h, p[1] + t[1] * u - t[0] * h))              # noqa: E731
        for x0, x1 in ((9.4, 10.95), (10.98, LOCK_OUT - .12)):
            shingle(bm, put, [(x0, .02), (x1, .02), (x1, L - .02), (x0, L - .02)], lambda y: .05 if y < 10.96 else .09, .9, 7000 + k * 3 + n)
    sill = WARM + SILL
    opening = [(LOCK_Y - .65, sill), (LOCK_Y + .65, sill), (LOCK_Y + .65, WARM + 2.35), (LOCK_Y - .65, WARM + 2.35)]
    plate(bm, lambda y, z, e: V((s * (LOCK_OUT - e), y, z)), line, small, [opening], .3, V((s, 0, 0)), SLATE, LINING, None, CORAL)
    plate(bm, lambda y, z, e: V((s * (8.95 - e), y, z)), line, line, [opening], .3, V((s, 0, 0)), LINING, LINING, None, WOOD)
    block(bm, (s * 10.7, LOCK_Y, WARM - .02 - layers.step()), (3.3, 3.7, .04), METAL)
    edge = lambda g, x: [V((s * x, y, z)) for y, z in ((LOCK_Y - .65 - g, WARM - .02 - g * .4), (LOCK_Y + .65 + g, WARM - .02 - g * .4), (LOCK_Y + .65 + g, WARM + 2.35 + g), (LOCK_Y - .65 - g, WARM + 2.35 + g))]     # noqa: E731
    loft(bm, [edge(.34, LOCK_OUT - .02), edge(.34, LOCK_OUT + .16), edge(.30, LOCK_OUT + .20), edge(.06, LOCK_OUT + .20), edge(.03, LOCK_OUT + .17), edge(.03, LOCK_OUT - .02)], [CORAL, GREY, CORAL, GREY, SLATE])
    rbox(bm, (s * (LOCK_OUT + .42), LOCK_Y, WARM - .24), (.9, 2.5, .10), SLATE)                              # a sill to put a foot on
    for k in range(7):
        rbox(nb, (s * (LOCK_OUT + .42), LOCK_Y - 1.05 + k * .35, WARM - .145), (.8, .05, .02), BARE, soft=.005)
    for y in (LOCK_Y - 1.30, LOCK_Y + 1.30):
        pipe_run(nb, [(s * (LOCK_OUT + x), y, WARM + z) for x, z in ((-.02, .35), (.20, .42), (.24, .55), (.24, 1.85), (.20, 1.98), (-.02, 2.05))], .022, CORAL, 10)
        tube(nb, (s * (LOCK_OUT + .24), y, WARM + .75), (s * (LOCK_OUT + .24), y, WARM + 1.65), .029, CORD, 10)
        MARKS["Grab"].append((V((s * (LOCK_OUT + .24), y, WARM + 1.2)), V((s, 0, 0))))
        y += math.copysign(.43, y - LOCK_Y)
        for k in range(4):                                                     # coils of line, ready to throw
            m = pointing((s * (LOCK_OUT + .05 + k * .035), y, WARM + .78), (s, 0, 0))
            pipe_run(nb, [m @ polar(18 * q, .24 - .01 * k).xzy for q in range(21)], .020, CORD, 6)
        tube(nb, (s * (LOCK_OUT - .02), y, WARM + .99), (s * (LOCK_OUT + .22), y, WARM + 1.02), .02, GREY, 8)
    rbox(bm, (s * (LOCK_OUT + .16), LOCK_Y, WARM + 2.74), (.28, 1.5, .10), LAMP)
    rbox(bm, (s * (LOCK_OUT + .16), LOCK_Y, WARM + 2.845), (.40, 1.66, .08), SLATE)
    rbox(bm, (s * 10.8, LOCK_Y, WARM + 2.5), (1.6, .3, .1), LAMP)
    finish(bm, f"Airlock_Housing_{n:02d}", HULL)
    for nm, x, mat in ((f"AirlockDoor_{n:02d}", LOCK_OUT - .15, FROST), (f"AirlockInnerDoor_{n:02d}", 8.8, WOOD)):
        bm = bmesh.new()
        outer = [(-.72, -.03), (.72, -.03), (.72, 2.40), (-.72, 2.40)]
        plate(bm, lambda y, z, e: V((s * (.06 - e), y, z)), outer, outer, [[(-.24, 1.35), (.24, 1.35), (.24, 1.85), (-.24, 1.85)]], .12, V((s, 0, 0)), mat, mat)
        for side in (s, -s):
            edge = lambda g, h: [V((side * (.06 + h), y, z)) for y, z in ((-.24 - g, 1.35 - g), (.24 + g, 1.35 - g), (.24 + g, 1.85 + g), (-.24 - g, 1.85 + g))]                # noqa: E731
            loft(bm, [edge(.07, -.01), edge(.07, .02), edge(0, .02), edge(0, -.01)], [SLATE] * 3)
            rbox(bm, (side * .07, 0, .28), (.03, 1.1, .5), CORAL if mat == FROST else POLISHED, soft=.01)
            grip(bm, (side * .06, -.5, 1.08), (0, 0, 1), (side, 0, 0), .42, .09)
        door = finish(bm, nm, HULL, (s * x, LOCK_Y, WARM))
        home = door.location.copy()
        animate(door, f"Airlock_{n:02d}_{'Inner_' if 'Inner' in nm else ''}Open", "location", [(1, home), (40, home + V((0, 1.45, 0)))])
        kit.collider("Collision_" + nm, door, kit.box_points((0, 0, 1.18), (.12, 1.44, 2.43)))
    nozzle_empty(f"Airlock_{n:02d}", root, (s * LOCK_OUT, LOCK_Y, WARM), (s, 0, 0))
    kit.collider(f"Trigger_{n:02d}", root, kit.box_points((s * 10.8, LOCK_Y, WARM + 1.15), (3.2, 3.4, 2.3)))
    for k, (word, mat) in enumerate((("Safe", GREEN), ("Unsafe", RED))):
        bm = bmesh.new()
        lathe(bm, pointing((s * (LOCK_OUT - .01), LOCK_Y + 1.62, WARM + 1.5 + k * .26), (s, 0, 0)), [(0, .09), (.05, .08), (.07, .05)], [mat, mat], (None, mat), 16)
        finish(bm, f"Airlock_{n:02d}_Light_{word}", HULL).hide_render = word == "Unsafe"

# ================================================================ the docking port in the chin: three nested sleeves that reach 6.6 m
pipe = Matrix.Rotation(math.radians(90), 4, "X")                               # local Z looks ahead
for k in range(3):
    bm = bmesh.new()
    r = 1.16 - k * .1
    prof = [(-2.3, r), (.02 + k * .03, r), (.02 + k * .03, r - .07), (-2.3, r - .07)]
    if k == 2:
        prof = [(-2.3, .92), (.05, .92), (.20, 1.2), (.60, 1.2), (.60, .80), (-2.3, .80)]
    lathe(bm, pipe, prof, [GREY, SLATE, GREY] if k < 2 else [GREY, SLATE, FROST, SLATE, GREY], n=40)
    if k == 2:
        for q in range(12):
            a = math.tau * (q + .5) / 12
            lathe(bm, pipe @ Matrix.Translation((math.cos(a), math.sin(a), .6)), [(-.02, .055), (.04, .05)], [CORAL if q % 4 == 0 else GREY], (None, GREY), 6)
        lathe(bm, pipe, [(.33, 0.001), (.35, .30), (.35, .80)], [CORAL, GREY], n=32)
        for q in range(3):
            a = math.tau * q / 3
            tube(bm, pipe @ V((.18 * math.cos(a), .18 * math.sin(a), .36)), pipe @ V((.66 * math.cos(a), .66 * math.sin(a), .36)), .035, SLATE, 8)
    ob = finish(bm, f"PortReach_01_{'abc'[k]}", HULL, PORT)
    animate(ob, "Port_01_Extend", "location", [(1, PORT), (60, PORT - V((0, 2.2 * (k + 1), 0)))])
empty("Port_01", ob, (0, -.60, 0))
bm = bmesh.new()
lathe(bm, pipe, [(-.05, 1.80), (.16, 1.70), (.20, 1.58), (.20, 1.30), (.16, 1.24), (-.05, 1.24)], [SLATE, GREY, CORAL, GREY, SLATE], n=40)
for q in range(12):
    a = math.tau * q / 12
    bolt(bm, pipe @ V((1.44 * math.cos(a), 1.44 * math.sin(a), .2)), (0, -1, 0), .05, .05)
finish(bm, "PortSeat_01", HULL, PORT)
for s in (-1, 1):
    for k in range(3):
        grip(near("Section_01"), (s * 2.05, -56.09, -3.7 + k * .85), (0, 0, 1), (0, -1, 0))
for k, (word, mat) in enumerate((("Safe", GREEN), ("Unsafe", RED))):
    bm = bmesh.new()
    lathe(bm, pointing((2.45 + k * .3, -56.085, -2.0), (0, -1, 0)), [(0, .09), (.05, .08), (.07, .05)], [mat, mat], (None, mat), 16)
    finish(bm, f"Port_01_Light_{word}", HULL).hide_render = word == "Unsafe"


# ================================================================ drive, engines, watch lamp, tractors
def turned(f, y, floor=False):
    a = [polar(60 * k + 30, f / S3, y) for k in range(6)]
    return [V((p.x, p.y, max(p.z, -9.45 * f / 22.2))) for p in a] if floor else a


for i, y in enumerate((-10, -6, 18, 22, 26)):
    bm = bmesh.new()
    loft(bm, [turned(f, d, True) for f, d in ((9.9, -1.1), (20.4, -1.1), (20.6, -1.2), (21.9, -1.0), (22.2, -.85), (22.2, -.42), (22.0, -.36), (18.8, -.36), (18.8, .36), (22.0, .36), (22.2, .42), (22.2, .85), (21.9, 1.0), (20.6, 1.2), (20.4, 1.1), (9.9, 1.1))],
         [SLATE, SLATE, FROST, GREY, FROST, GREY, DARK, DARK, DARK, GREY, FROST, GREY, FROST, SLATE, SLATE])
    ends = turned(22.2, 0, True)
    for q, r in zip(ends, ends[1:] + ends[:1]):
        mid, t = (q + r) / 2, (r - q).normalized()
        out = V((t.z, 0, -t.x)) if V((t.z, 0, -t.x)).dot(mid) > 0 else V((-t.z, 0, t.x))
        turn = Matrix((t, out.cross(t), out)).transposed().to_4x4()
        for u in (-.30, 0, .30):                                               # yokes that hold the coil in its collar
            m = Matrix.Translation(mid + t * u * (r - q).length) @ turn
            rbox(bm, (0, 0, -.05), (.34, 1.5, .17), SLATE, 0, .03, m)
            for e in (-.64, .64):
                rbox(bm, (0, e, -.04), (.9, .34, .13), SLATE, 0, .03, m)
                for x in (-.3, .3):
                    bolt(bm, m @ V((x, e, .09)), out, .05, .05)
    finish(bm, f"FTL_Collar_{i + 1:02d}", HULL, (0, y, 0))
    bm = bmesh.new()
    loft(bm, [turned(f, d, True) for f, d in ((18.9, -.30), (21.0, -.30), (21.3, -.18), (21.3, .18), (21.0, .30), (18.9, .30))], [SIGNAL] * 5)
    finish(bm, f"FTLCore_{i + 1:02d}", HULL, (0, y, 0))
aft = pointing((0, 0, 0), (0, 1, 0))
bm, glow = bmesh.new(), bmesh.new()
lathe(bm, aft, [(-1, 3.4), (.7, 3.4), (.8, 2.6), (1.3, 2.55), (1.35, 2.7), (1.6, 2.68), (1.65, 2.5), (7.4, 2.02), (7.45, 2.2), (7.8, 2.15), (7.85, 1.97), (13.0, 1.5), (13.5, .7)],
      [SLATE, SLATE, GREY, SLATE, CORAL, SLATE, GREY, SLATE, CORAL, SLATE, GREY, CORAL], (None, SIGNAL), 32)
for h, r in ((2.2, 5.6), (5.8, 5.0), (9.4, 4.3)):
    loft(bm, [turned(f, h + d) for f, d in ((3.6, -.9), (r * 2 - .2, -.74), (r * 2, -.6), (r * 2, .6), (r * 2 - .2, .74), (3.6, .9))], [SLATE, GREY, FROST, GREY, SLATE])
    loft(glow, [turned(f, h + d) for f, d in ((r * 1.9, -.26), (r * 2.06, -.22), (r * 2.06, .22), (r * 1.9, .26))], [SIGNAL] * 3)
    for k in range(6):
        rbox(bm, polar(60 * k + 30, r * 2 / S3, h) - V((0, 0, .25)), (.5, 1.5, .5), SLATE, soft=.06)
finish(bm, "FTL_Emitter", HULL, (0, 43.5, 0))
finish(glow, "FTLCore_06", HULL, (0, 43.5, 0))
nozzle_empty("FTL_01", root, (0, 57, 0), (0, 1, 0))
engines = [centre(v[0], 10) for v in HOUSES.values()] + [(0, -12.7)]
for i, (x, z) in enumerate(engines):
    bm, y = bmesh.new(), 40 if i < 5 else 39
    lathe(bm, aft, [(-.4, 2.3), (.22, 2.3), (.30, 2.2), (.35, 1.75), (1.0, 1.72), (1.05, 1.95), (1.35, 1.95), (1.4, 1.70), (3.0, 1.62), (3.3, 1.2), (4.4, 1.5), (5.8, 2.15), (7.1, 2.38), (7.15, 2.46), (7.4, 2.44), (7.4, 2.26), (5.8, 2.0), (4.2, 1.2)],
          [SLATE, GREY, SLATE, SLATE, GREY, CORAL, GREY, SLATE, SLATE, SLATE, GREY, SLATE, GREY, CORAL, SLATE, DARK, DARK], (None, DARK), 40)
    for k in range(12):                                                        # the heat that the nozzle gives off goes back into the ship
        bolt(bm, polar(30 * k, 2.05, .26), (0, 1, 0), .07, .07)
        pipe_run(bm, [polar(30 * k, r, h) for h, r in ((2.2, 1.66), (2.9, 1.80), (3.9, 1.50), (4.7, 1.72), (5.9, 2.24), (6.9, 2.40))], .055, GREY if k % 3 else CORAL, 6)
    for k in range(3):
        rbox(bm, (0, 0, -.2), (.55, .9, .5), SLATE, soft=.06, m=pointing(polar(120 * k + 29, 1.9, 1.9), polar(120 * k + 29, 1)))
    finish(bm, f"Engine_{i + 1:02d}", HULL, (x, y, z))
    bm = bmesh.new()
    lathe(bm, aft, [(4.3, .9), (5.3, 1.4), (6.0, .5)], [SIGNAL, SIGNAL], (None, SIGNAL), 24)
    finish(bm, f"EngineLight_{i + 1:02d}", HULL, (x, y, z))
    nozzle_empty(f"Main_{i + 1:02d}", root, (x, y + 7.4, z), (0, 1, 0))
bm = bmesh.new()                                                               # the frame that carries the engines
for d0 in (330, 30, 90, 150, 210):
    tube(bm, polar(d0, 3.2, 42.6), polar(d0, 7.9, 42.6), .32, SLATE, 12)
    if d0 != 210:
        tube(bm, polar(d0, 12.6, 42.6), polar(d0 + 60, 12.6, 42.6), .3, SLATE, 12)
        tube(bm, polar(d0 + 30, 10.8, 42.6), polar(d0 + 30, 10.4, 38), .2, SLATE, 10)
    tube(bm, polar(d0, 10.5, 39), polar(d0, 12.6, 42.8), .3, SLATE, 12)
    lathe(bm, pointing(polar(d0, 12.6, 42.0), (0, 1, 0)), [(0, .5), (.1, .55), (1.1, .55), (1.2, .5)], [GREY, SLATE, GREY], (GREY, GREY), 16)
finish(bm, "ThrustFrame", HULL)
bm = bmesh.new()                                                               # the watch lamp, on the roof of the watch house
lathe(bm, Matrix.Translation((0, -42.6, 4.75)), [(0, 1.9), (.4, 1.7), (.45, 1.25), (.9, 1.2), (1.0, 1.1), (1.0, .01)], [SLATE, GREY, GREY, GREY, GREY], n=40)
beam = pointing((0, -41.9, 6.7), (0, -1, -.05))
lathe(bm, beam, [(-.1, .3), (0, .5), (.5, .8), (.55, .86), (.65, .86), (.7, .82), (1.62, .90), (1.70, .96), (1.78, .94), (1.72, .80), (1.3, .70)], [SLATE, SLATE, GREY, SLATE, GREY, FROST, CORAL, CORAL, SLATE, DARK], (SLATE, LAMP), 40)
for x in (-1.0, 1.0):
    rbox(bm, (x, -42.6, 5.7), (.18, .8, 1.15), SLATE)
    lathe(bm, pointing((x * 1.08, -42.6, 6.62), (x, 0, 0)), [(0, .2), (.1, .18)], [GREY], (None, GREY), 16)
for r in (.3, .6, .9):                                                         # bars against flying ice
    pipe_run(bm, [beam @ V((r * math.cos(math.tau * q / 24), r * math.sin(math.tau * q / 24), 1.96)) for q in range(25)], .022, SLATE, 6)
for k in range(8):
    c_, s_ = math.cos(math.tau * k / 8), math.sin(math.tau * k / 8)
    tube(bm, beam @ V((.9 * c_, .9 * s_, 1.74)), beam @ V((.9 * c_, .9 * s_, 1.98)), .03, SLATE, 6)
    if k < 4:
        tube(bm, beam @ V((.9 * c_, .9 * s_, 1.97)), beam @ V((-.9 * c_, -.9 * s_, 1.97)), .018, SLATE, 6)
finish(bm, "WatchLamp", HULL)
bm = bmesh.new()                                                               # tractors left and right of the bay, which hold a wreck still
for i, s in enumerate((1, -1)):
    for p, d in kit.tractor(bm, pointing((s * 8.45, -39.9, KZ - 2.3), (0, -1, 0)), .8):
        nozzle_empty(f"Tractor_{i + 1:02d}", root, p, d)
finish(bm, "Tractors", HULL)

# ================================================================ jets, guns, tubes, running lights
jets = bmesh.new()
for a, r, y in ((90, 14.36, -35.0), (90, 14.36, 36.5), (30, 14.36, 36.2), (150, 14.36, 36.2), (330, 14.36, -28.5), (210, 14.36, -28.5), (330, 14.36, 36.2), (210, 14.36, 36.2)):
    MARKS["RCS"] += kit.thrusters(jets, Matrix.Translation(polar(a, r, y)) @ outward(polar(a, 1)), [(1 if y > 0 else -1, 0, .3), (0, 1, .3), (0, -1, .3), (0, 0, 1)], .8)
for s in (1, -1):
    for x, y, z in ((9.0, -19, KZ - 2.25), (8.15, 9, -16.0)):
        MARKS["RCS"] += kit.thrusters(jets, Matrix.Translation((s * x, y, z)) @ outward((s * .866, 0, -.5)), [(1 if y > 0 else -1, 0, .3), (0, 0, 1)], .8)
finish(jets, "Jets", HULL)
for i, (x, y, z, up) in enumerate(((0, -18.5, 14.42, 1), (0, 33.0, 14.42, 1), (5.2, -24, KZ - 4.72, -1), (-5.2, -24, KZ - 4.72, -1))):       # they lie flat along the hull until they are needed
    base, gun = bmesh.new(), bmesh.new()
    lathe(base, Matrix(), [(0, 1.5), (.24, 1.4), (.28, 1.12), (.50, 1.08)], [SLATE, GREY, DARK], (None, GREY), 32)
    for q in range(10):
        bolt(base, V((1.27 * math.cos(math.tau * q / 10), 1.27 * math.sin(math.tau * q / 10), .25)), (0, 0, 1), .05, .05)
    lathe(gun, Matrix(), [(0, 1.02), (.45, .92), (.52, .84), (.80, .50)], [FROST, GREY, FROST], (None, CORAL), 6)
    d = V((-1, 0, .10)).normalized()
    for t in (-.42, .42):
        q = pointing(V((-.5, t, .36)), d)
        lathe(gun, q, [(0, .20), (1.0, .20), (1.05, .12), (2.5, .10), (2.52, .17), (2.85, .17), (2.85, .09), (2.6, .08)], [SLATE, GREY, SLATE, SLATE, CORAL, SLATE, DARK], (None, SIGNAL), 16)
        pipe_run(gun, [q @ V((0, .15, .2)), q @ V((0, .24, .6)), q @ V((0, .16, 1.3))], .03, CORAL, 6)
    tb = finish(base, f"Turret_{i + 1:02d}", HULL)
    tb.matrix_basis = Matrix.Translation((x, y, z)) @ outward((0, 0, up))
    tg = finish(gun, f"Turret_{i + 1:02d}_Gun", tb, (0, 0, .24))
    nozzle_empty(f"Muzzle_{i + 1:02d}", tg, V((-.5, 0, .36)) + d * 2.95, d)
    animate(tg, "Weapons_Deploy", "location", [(1, V((0, 0, .24))), (40, V((0, 0, .50)))])
bm = bmesh.new()                                                               # tubes for guided ice breakers, in the shoulders of the keel
for s in (1, -1):
    for x, z in ((8.6, KZ + 1.35), (7.75, KZ + 2.75)):
        m = pointing((s * x, -39.9, z), (0, -1, 0))
        lathe(bm, m, [(-.5, .52), (.34, .52), (.40, .46), (.40, .36), (-.4, .34)], [SLATE, GREY, CORAL, DARK], (None, DARK), 20)
        MARKS["Launcher"].append((m @ V((0, 0, .5)), V((0, -1, 0))))
finish(bm, "Launchers", HULL)
bm = bmesh.new()
for i, (p, d, mat) in enumerate(((polar(30, 14.42, -20), (.87, 0, .5), RED), (polar(150, 14.42, -20), (-.87, 0, .5), GREEN), ((0, 38.0, 14.45), (0, 0, 1), WHITE), ((0, 37.5, -15.75), (0, 0, -1), WHITE),
                                 ((4.28, -37.7, 2.47), (.87, 0, .5), RED), ((-4.28, -37.7, 2.47), (-.87, 0, .5), GREEN))):
    cage_lamp(bm, p, d, mat, 1.6)
    e = nozzle_empty(f"RunningLight_{i + 1:02d}", root, V(p) + V(d).normalized() * .35, d)
    e["color"], e["candela"] = {RED: [1.0, .03, .02], GREEN: [.05, 1.0, .15], WHITE: [1.0, 1.0, 1.0]}[mat], 1000
finish(bm, "Lights", HULL)

carve(frames, WAYS)
finish(frames, "Frames", HULL)
for sec, b in NEAR.items():
    if len(b.faces):
        finish(b, "Near_" + sec, HULL, smooth=55)["visible_within_m"] = 100
for k, pts in MARKS.items():
    for j, (p, d) in enumerate(pts if k != "Muzzle" else ()):
        nozzle_empty(f"{k}_{j + 1:02d}", root, p, d)
print("COUNT", COUNT, {k: len(v) for k, v in MARKS.items()}, flush=True)

import hull_rest  # noqa: E402

hull_rest.make(globals())
