"""Builds the bridge of the Foregone Conclusion: a bare standing room in the prow, wrapped by armoured windows.

Run:  python ..\\tools\\run_blender.py build_bridge.py   optional: --only 12_bridge_wide (or none)  --out DIR  --draft
Origin on the floor at the middle, forward -Y. The window ring is the ship's own (hull.py), so inside and outside match.
Seat_01 helm, Seat_02 lances, Stand_01 the First, Stand_02 the Second, Stand_03 drive, Stand_04 shields and cases,
Stand_05 boats, assault and returns, Stand_06 the administrator.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from hull import *  # noqa: E402,F403

ONLY, OUT = options(sys.argv)
scene = start()
root = empty("ForegoneConclusionBridge", 2)
GLASS = bay_glass()
MATS[GLASS].node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = .06
LOC = Matrix.Translation(-BRIDGE)
H, YB = 3.08, BRIDGE_BACK - BRIDGE.y                                           # ceiling, rear wall
S_ = STRETCH
ring = lambda z, i=0.0: [LOC @ p for p in head_ring(z, i)]                     # z in ship terms
FL, CE = frame((0, 0, 0), Z, Y), frame((0, 0, H), -Z, Y)
STEP = (1.15, .22)                                                             # rear platform: where it starts, how high


def close(pts, z):
    """A floor-plan ring ended square at the rear wall."""
    q = [p.copy() for p in pts]
    q[0].y = q[-1].y = YB
    for p in q:
        p.z = z
    return q


def slab(bm, plan, z0, z1, mat):
    skin(bm, [[Vector((p.x, p.y, z)) for p in plan] for z in (z0, z1)], mat)


bm = bmesh.new()
lo, hi = BAND[0], BAND[1]
slab(bm, close(ring(FLOOR, .34), 0), -.16, 0, SOOT)
slab(bm, close(ring(FLOOR + H, .34), 0), H, H + .10, GRAPH)
for i in range(5):                                                             # the wall under and over the glass, and the glass itself
    for za, zb, mat in ((FLOOR, lo - .02, GRAPH), (hi + .02, FLOOR + H, SLATE)):
        a, b, c, d = ring(za, .34), ring(zb, .34), ring(za, .60), ring(zb, .60)
        skin(bm, [[a[i], a[i + 1], b[i + 1], b[i]], [c[i], c[i + 1], d[i + 1], d[i]]], mat)
    a, b, c, d = ring(lo - .03, .40), ring(hi + .03, .40), ring(lo - .03, .46), ring(hi + .03, .46)
    skin(bm, [[a[i], a[i + 1], b[i + 1], b[i]], [c[i], c[i + 1], d[i + 1], d[i]]], GLASS)
    fr = LOC @ facet(i)[0]
    L = facet(i)[1]
    for k in range(1, PANES[i]):                                               # mullions line up with the ones outside
        plate(bm, fr, (k / PANES[i] - .5) * L, (lo + hi) / 2 * S_, .20, (hi - lo + .1) * S_, -.36, SLATE, .05, base=-.84)
    for z, mat in ((lo, VIOLET), (hi, SLATE)):                                 # sill and lintel
        m = ring(z, .70)
        c, d = (m[i] + m[i + 1]) / 2, m[i + 1] - m[i]
        n = Vector((d.y, -d.x, 0)).normalized()
        n = n if n.dot(-c) > 0 else -n
        plate(bm, frame(c, n, Z), 0, -.05 if z == lo else .05, d.length + .1, .12, .08, mat, .03, base=-.4)
    m = ring(hi + .10, .82)                                                    # light washing down the lintel
    c, d = (m[i] + m[i + 1]) / 2, m[i + 1] - m[i]
    plate(bm, frame(c, -Z, d), 0, 0, .07, d.length - .5, .04, WINDOW, .01, base=0)
for i in range(1, 5):                                                          # corner posts, bent like ribs and carried across the ceiling
    p0, p1, p2 = ring(FLOOR, .46)[i], ring(hi + .1, .46)[i], ring(FLOOR + H - .02, .5)[i]
    inn = Vector((-p1.x, .6 - p1.y, 0)).normalized()
    t = Vector((-inn.y, inn.x, 0))
    for a, b, w0, w1 in ((p0, p1, .16, .17), (p1, p2, .17, .24)):
        skin(bm, [[q + t * s * .15 + inn * g for s, g in ((-1, -.1), (1, -.1), (1, w), (-1, w))] for q, w in ((a, w0 * 1.6), (b, w1 * 1.6))], SLATE)
    q0, q1 = Vector((p2.x, p2.y, H - .13)), Vector((p2.x * .22, 1.5, H - .13))
    d = (q1 - q0)
    plate(bm, frame((q0 + q1) / 2 + Vector((0, 0, .13)), -Z, d), 0, 0, .26, d.length, .24, SLATE, .05, base=0)
# rear bulkhead with the door, and the flat side walls behind the glass
w = ring(1.4, .60)[0].x
RW = frame((0, YB, 0), -Y, Z)
for a, b in ((-w - .5, -.72), (.72, w + .5)):
    block(bm, (a, b), (YB, YB + .3), (0, H), GRAPH, 0)
block(bm, (-.74, .74), (YB, YB + .3), (2.42, H), GRAPH, 0)
for u in (-.86, .86):
    plate(bm, RW, u, 1.28, .26, 2.56, .16, SLATE, .05, base=0)
plate(bm, RW, 0, 2.60, 1.98, .28, .16, SLATE, .05, base=0)
plate(bm, RW, 0, 2.60, .8, .05, .18, CORE, .01, base=0)
for s in (-1, 1):
    for k, u in enumerate((1.75, 3.0, 4.25)):
        plate(bm, RW, s * u, 1.55, 1.12, 2.0, .06, SLATE if k % 2 else GRAPH, .04, base=0)
    rod(bm, (s * 1.25, YB - .16, 1.05), (s * 4.9, YB - .16, 1.05), .022, PALE, 8)
    for u in (1.3, 3.0, 4.8):
        rod(bm, (s * u, YB, 1.05), (s * u, YB - .16, 1.05), .016, STEEL, 6)
    for i in range(6):                                                         # air grilles
        plate(bm, RW, s * 3.0, 2.72 + i * .05, 2.2, .022, .05, STEEL, .005, base=0)
# floor: plain deck plates, a step, and pale lines from the door to each post
for i in range(9):
    for j in range(7):
        x, y = (i - 4) * 1.42, -3.55 + j * 1.18
        r = close(ring(FLOOR, .62), 0)
        ok = all((Vector((x + a, y + b, 0)) - r[0]).length >= 0 for a, b in ((0, 0),))
        xm = min(ip(-(y - .58), [-r[2].y * -1 * 0 + -r[1].y, -r[2].y], [r[1].x, r[2].x]) if y - .58 < r[1].y else r[1].x, r[1].x)
        if abs(x) + .69 < xm and y + .56 < STEP[0] and y - .56 > r[2].y:
            plate(bm, FL, x, y, 1.38, 1.14, .014, SLATE if (i + j) % 2 else GRAPH, .008, base=-.02)
skin(bm, [[Vector((x, y, z)) for x, y in ((-w + .05, STEP[0]), (w - .05, STEP[0]), (w - .05, YB), (-w + .05, YB))] for z in (0, STEP[1])], GRAPH)
plate(bm, frame((0, STEP[0], STEP[1] / 2), -Y, Z), 0, 0, 2 * w - .4, .05, .02, CORE, .004, base=0)
for i in range(8):
    plate(bm, frame(((i - 3.5) * 1.5, (STEP[0] + YB) / 2, STEP[1]), Z, Y), 0, 0, 1.46, YB - STEP[0] - .12, .014, SLATE if i % 2 else GRAPH, .008, base=-.02)
for x0, y0, x1, y1, z in ((0, YB - .1, 0, STEP[0], STEP[1]), (0, STEP[0], 0, -1.6, 0)):
    plate(bm, frame(((x0 + x1) / 2, (y0 + y1) / 2, z + .012), Z, Y), 0, 0, .06, abs(y1 - y0), .006, PALE, .001, base=0)
for x, y in ((-2.6, 2.4), (2.6, 2.4), (0, 2.4)):                               # ceiling lamps, few and plain
    plate(bm, CE, -x, y, 1.5, .22, .09, SLATE, .03, base=0)
    plate(bm, CE, -x, y, 1.3, .10, .10, WINDOW, .01, base=0)
seal_at = frame((-3.0, YB, 1.75), -Y, Z)
for x, y, a, b in ((-.25, 0, .07, .57), (.25, 0, .07, .57), (0, -.25, .5, .07), (0, .03, .23, .07)):
    plate(bm, seal_at, x, y, a, b, .09, PALE, .005, base=0)
finish(bm, "Room", root)

# ================================================================ posts
POSTS = {"Stand_01": (0, -2.45, 0), "Stand_02": (0, .35, 0), "Stand_03": (-3.9, -.35, 26), "Stand_04": (3.9, -.35, -26), "Stand_05": (-2.7, 2.45, 8), "Stand_06": (2.7, 2.45, -8)}
SEATS = {"Seat_01": (-2.05, -1.65, 6), "Seat_02": (2.05, -1.65, -6)}
lift = lambda y: STEP[1] if y > STEP[0] else 0
bm = bmesh.new()
rng_ = random.Random(3)


def traces(m, u0, u1, v0, v1, n, seed=0):
    """A plain display: bars and one line, no writing."""
    r = random.Random(seed)
    for k in range(n):
        v = v0 + (v1 - v0) * (k + .5) / n
        a = u0 + (u1 - u0) * r.uniform(0, .15)
        b = u0 + (u1 - u0) * r.uniform(.4, 1)
        plate(bm, m, (a + b) / 2, v, b - a, (v1 - v0) / n * .38, .006, CORE if k % 3 else PALE, .001, base=0)


def desk(at, yaw, wide, top, seated=False, seed=1):
    """Console on one leg: a sloped plate with keys, two grips and a small screen that stays below the eye line."""
    m = Matrix.Translation((at[0], at[1], lift(at[1]))) @ Matrix.Rotation(math.radians(yaw), 4, "Z")
    d = -.62 if seated else -.52                                               # distance ahead of the body
    foot = -.86 if seated else -.60
    skin(bm, [[m @ Vector((x, foot + y, z)) for x, y in ((-w_, -.09), (w_, -.09), (w_, .09), (-w_, .09))] for z, w_ in ((0, .24), (.10, .12), (top - .12, .12), (top - .04, .30))], [SLATE, GRAPH, SLATE])
    t = m @ frame((0, d - .06, top), (0, .34, .94), Vector((0, -.94, .34)))
    plate(bm, t, 0, 0, wide, .44, .05, GRAPH, .03, base=-.05)
    plate(bm, t, 0, -.02, wide - .10, .36, .058, SLATE, .02, base=0)
    k = 1 if t.to_3x3().col[0].dot(m.to_3x3().col[0]) > 0 else -1
    plate(bm, t, 0, .09, wide * .46, .15, .064, SOOT, .008, base=0)
    traces(t @ Matrix.Translation((0, 0, .064)), -wide * .20, wide * .20, .035, .145, 5, seed)
    for i in range(6):
        for j in range(2):
            plate(bm, t, (i - 2.5) * .062, -.075 - j * .055, .046, .038, .074, PALE if (i * 3 + j + seed) % 7 == 0 else VIOLET if j else STEEL, .008, base=0)
    for s in (-1, 1):                                                          # grips to hold when the ship moves
        p = [t @ Vector((s * (wide / 2 + .03), v, z)) for v, z in ((-.16, 0), (-.16, .09), (.12, .09), (.12, 0))]
        for a, b in zip(p, p[1:]):
            rod(bm, a, b, .016, PALE, 8)
        turned(bm, t @ Matrix.Translation((s * wide * .36, .09, .055)), [(.034, 0), (.034, .02), (.026, .03)], STEEL, 12)
    return m


for n, (x, y, yaw) in POSTS.items():
    if n == "Stand_01":                                                        # the First has a rail, not a desk: nothing between them and the glass
        for q in (-.62, .62):
            rod(bm, (q, y - .42, 0), (q, y - .42, 1.02), .026, STEEL, 8)
            turned(bm, frame((q, y - .42, 0), Z, Y), [(.075, 0), (.075, .02), (.04, .05)], SLATE, 12)
        rod(bm, (-.74, y - .42, 1.04), (.74, y - .42, 1.04), .028, PALE, 10)
        plate(bm, frame((0, y - .40, 1.0), (0, .5, .86), Vector((0, -.86, .5))), 0, 0, .30, .12, .03, GRAPH, .01, base=-.03)
        plate(bm, frame((0, y - .40, 1.0), (0, .5, .86), Vector((0, -.86, .5))), 0, 0, .22, .05, .035, CORE, .004, base=0)
    elif n == "Stand_06":                                                      # the lectern: one slot, one light, one sealed order
        m = Matrix.Translation((x, y, STEP[1])) @ Matrix.Rotation(math.radians(yaw), 4, "Z")
        skin(bm, [[m @ Vector((sx * a, -.50 + sy * b, z)) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for z, a, b in ((0, .24, .17), (.06, .22, .15), (.86, .15, .10), (.94, .27, .20))], [SLATE, INDIGO, SLATE])
        t = m @ frame((0, -.50, .98), (0, .4, .92), Vector((0, -.92, .4)))
        plate(bm, t, 0, 0, .56, .40, .03, PALE, .02, base=-.04)
        plate(bm, t, 0, .07, .34, .025, .034, SOOT, .002, base=0)
        plate(bm, t, 0, -.06, .26, .12, .045, INDIGO, .008, base=0)
        plate(bm, t, .22, .07, .03, .03, .04, CORE, .004, base=0)
    else:
        desk((x, y), yaw, .92, 1.02, seed=int(n[-1]))
    m = Matrix.Translation((x, y, lift(y))) @ Matrix.Rotation(math.radians(yaw), 4, "Z")      # foot plate that holds a boot
    plate(bm, m, 0, .02, .74, .52, .022, STEEL, .015, base=-.01)
    for q in (-.17, .17):
        plate(bm, m, q, .02, .12, .30, .028, VIOLET, .004, base=0)
SEAT_H = .50
for n, (x, y, yaw) in SEATS.items():
    m = desk((x, y), yaw, 1.10, .74, True, int(n[-1]) + 10)
    skin(bm, [[m @ Vector((sx * a, .06 + sy * b, z)) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for z, a, b in ((0, .26, .26), (.05, .24, .24), (.10, .10, .10), (.40, .10, .10))], [SLATE, SLATE, STEEL])
    plate(bm, m, 0, .0, .52, .50, SEAT_H, VIOLET, .04, base=.38)
    bk = m @ frame((0, .30, .90), (0, -1, .16), Vector((0, .16, 1)))
    plate(bm, bk, 0, 0, .46, .74, .05, VIOLET, .04, base=-.05)
    plate(bm, bk, 0, 0, .54, .80, -.04, GRAPH, .04, base=-.12)
    for s in (-1, 1):                                                          # shoulder restraints and arm rests
        plate(bm, bk, s * .13, .08, .06, .56, .065, PALE, .01, base=0)
        block_m = m @ frame((s * .34, -.02, .72), Z, Y)
        plate(bm, block_m, 0, 0, .09, .42, .03, GRAPH, .02, base=-.05)
        rod(bm, m @ Vector((s * .34, .14, .68)), m @ Vector((s * .26, .16, .44)), .02, STEEL, 8)
        rod(bm, m @ Vector((s * .34, -.18, .74)), m @ Vector((s * .34, -.20, .88)), .018, STEEL, 8)
        turned(bm, m @ frame((s * .34, -.20, .87), (0, -.2, 1), Y), [(.024, 0), (.030, .03), (.026, .09), (.014, .11)], SOOT, 10)
finish(bm, "Posts", root)

# ================================================================ working detail: fastenings, pipes, lockers, sill panels
bm = bmesh.new()


def bolt(m, u, v, z, r=.022):
    turned(bm, m @ Matrix.Translation((u, v, z)), [(r * 1.5, -.01), (r * 1.5, .006), (r, .008), (r, .022)], [SLATE, SLATE, PALE], 6)


for i in range(5):
    m = ring(lo, .70)
    c, d = (m[i] + m[i + 1]) / 2, m[i + 1] - m[i]
    n = Vector((d.y, -d.x, 0)).normalized()
    n = n if n.dot(-c) > 0 else -n
    f = frame(Vector((c.x, c.y, 0)) + n * .08, n, Z)
    L = d.length
    zs = m[0].z
    k = max(2, int(L / .62))
    for q in range(k):                                                         # breaker drawers under the sill, one above another, each with its latch
        u = (q - (k - 1) / 2) * L / k
        plate(bm, f, u, zs - .28, L / k - .05, .24, .05, GRAPH if q % 2 else SLATE, .02, base=-.35)
        plate(bm, f, u, zs - .28, .16, .035, .075, PALE, .008, base=0)
        plate(bm, f, u + L / k * .32, zs - .24, .04, .04, .06, CORE if (q + i) % 3 else PALE, .005, base=0)
        for w_ in (-1, 1):
            bolt(f, u + w_ * (L / k * .5 - .06), zs - .37, .05, .012)
    for z, inset in ((lo, .70), (hi, .70)):                                    # bolts round every frame
        m2 = ring(z, inset)
        c2, d2 = (m2[i] + m2[i + 1]) / 2, m2[i + 1] - m2[i]
        f2 = frame(c2 + n * .08, n, Z)
        for q in range(int(d2.length / .22)):
            bolt(f2, (q + .5) * .22 - d2.length / 2, 0 if z == lo else .05, 0, .013)
for s in (-1, 1):                                                              # pipes and cable trays along the ceiling, from the bulkhead to the front
    for k, (x, r, mt) in enumerate(((3.55, .055, VIOLET), (3.72, .04, STEEL), (3.86, .04, STEEL), (4.0, .028, PALE))):
        rod(bm, (s * x, YB, H - .22), (s * x, -.6, H - .22), r, mt, 10)
        rod(bm, (s * x, -.6, H - .22), (s * (x - .7), -2.3, H - .22), r, mt, 10)
        for y in (3.0, 1.4, -.2):
            turned(bm, frame((s * x, y - .05, H - .22), Y, Z), [(r * 1.5, 0), (r * 1.5, .10)], SLATE, 10)
    for y in (3.0, 1.4, -.2):
        plate(bm, frame((s * 3.78, y, H), -Z, Y), 0, 0, .72, .12, .16, GRAPH, .02, base=0)
    for i in range(6):                                                         # twelve lockers, one each, six either side of the door
        u, v = s * (1.42 + (i % 3) * .56), 0
        x = 1.48 + (i % 3) * .60
        z = 1.80 if i > 2 else .56
        plate(bm, RW, s * (x + .02), z, .54, .92 if i > 2 else .78, .20, INDIGO if (i + (s > 0)) % 2 else SLATE, .03, base=0)
        plate(bm, RW, s * (x + .20), z, .04, .22, .235, PALE, .008, base=.1)
        for q in range(4):
            plate(bm, RW, s * x, z + (.26 if i > 2 else .2) - q * .035, .26, .014, .206, SOOT, .002, base=.1)
        plate(bm, RW, s * (x - .12), z - .12, .10, .10, .21, PALE, .01, base=.1)
        for a in (-.22, .24):
            for b_ in (-.33, .33):
                bolt(RW, s * (x + .02) + a, z + b_, .20, .012)
    for i in range(3):                                                         # breathing sets and an axe, where a hand finds them in the dark
        turned(bm, frame((s * (3.45 + i * .32), YB - .19, 1.35), Z, Y), [(.05, 0), (.12, .05), (.12, .48), (.07, .55), (.05, .62)], [STEEL, VIOLET, STEEL, PALE], 16)
        plate(bm, RW, s * (3.45 + i * .32), 1.45, .28, .05, .32, SLATE, .01, base=0)
        plate(bm, RW, s * (3.45 + i * .32), 1.70, .28, .05, .32, SLATE, .01, base=0)
    for i in range(4):                                                         # hanging straps over the open floor: nobody aboard has a soft chair
        y = -.9 + i * 1.05
        rod(bm, (s * 1.55, y, H), (s * 1.55, y, H - .62), .014, SOOT, 6)
        a = [Vector((s * 1.55 + .09 * math.cos(t), y, H - .72 + .09 * math.sin(t))) for t in [2 * math.pi * q / 10 for q in range(11)]]
        for p, q in zip(a, a[1:]):
            rod(bm, p, q, .014, PALE, 6)
for i in range(40):                                                            # grip strips on the deck by the posts and along the step
    x = (i - 19.5) * .27
    plate(bm, FL, x, STEP[0] - .16, .16, .10, .022, STEEL, .008, base=0)
for n, (x, y, yaw) in {**POSTS, **SEATS}.items():
    m = Matrix.Translation((x, y, lift(y))) @ Matrix.Rotation(math.radians(yaw), 4, "Z")
    for a in range(8):
        for b_ in range(3):
            turned(bm, m @ Matrix.Translation(((a - 3.5) * .09, .40 + b_ * .07, .012)), [(.022, -.01), (.022, .006), (.012, .014)], STEEL, 8)
for x in (-.16, .16):                                                          # the First's own panel: two dials and a talk key on the rail
    turned(bm, frame((x * 3, -2.86, 1.05), (0, .5, .86), X), [(.07, -.04), (.07, .02), (.055, .03), (.055, .022)], [SLATE, PALE, SOOT], 18, caps=(SLATE, CORE))
finish(bm, "Fittings", root)

# ================================================================ moving parts
arms = []
for k, n in enumerate(("Stand_01", "Stand_02")):                               # headsets on folding arms, stowed against the ceiling
    x, y, _ = POSTS[n]
    base = Vector((x + .55, y + .30, H - .16))
    bm = bmesh.new()
    turned(bm, frame(base + Vector((0, 0, .16)), -Z, Y), [(.13, 0), (.13, .05), (.07, .10), (.07, .16)], SLATE, 14)
    rod(bm, base, base + Vector((-.55, -.12, 0)), .03, STEEL, 10)
    c = base + Vector((-.55, -.26, -.02))
    skin(bm, [[c + Vector((a * g, b, d * g)) for a, d in ((-.13, -.055), (.13, -.055), (.13, .055), (-.13, .055))] for b, g in ((-.07, .85), (-.04, 1), (.05, 1), (.07, .9))], [VIOLET, INDIGO, SLATE])
    plate(bm, frame(c + Vector((0, -.07, 0)), -Y, Z), 0, 0, .18, .022, .012, CORE, .003, base=0)
    for s in (-1, 1):
        rod(bm, c + Vector((s * .12, .06, 0)), c + Vector((s * .12, .22, 0)), .012, PALE, 6)
    at = base.copy()
    bmesh.ops.translate(bm, verts=bm.verts, vec=-at)
    o = finish(bm, f"Headset_{k + 1:02d}", root)
    o.location = at
    arms.append(o)
bm = bmesh.new()
df = frame((0, YB + .15, 0), -Y, Z)
plate(bm, df, 0, 1.21, 1.46, 2.44, .06, GRAPH, .04, base=-.06)
plate(bm, df, 0, .72, 1.0, .84, .085, INDIGO, .04, base=0)
plate(bm, df, 0, 1.78, .30, .30, .09, WINDOW, .03, base=0)
plate(bm, df, .56, 1.15, .06, .5, .12, PALE, .01, base=0)
door = finish(bm, "Door", root)
shutters = []
for tag, za, zb in (("Upper", SLIT[1], hi + .12), ("Lower", lo - .12, SLIT[0])):
    for i in range(5):
        bm = bmesh.new()
        fr = LOC @ facet(i)[0]
        L = facet(i, zb + 1.2 if tag == "Upper" else zb)[1] - (.30 if 0 < i < 4 else .1)
        plate(bm, fr, 0, (za + zb) / 2 * S_, L, (zb - za) * S_, .40, GRAPH, .08, base=.24)
        c = fr @ Vector((0, (za + zb) / 2 * S_, .3))
        bmesh.ops.translate(bm, verts=bm.verts, vec=-c)
        o = finish(bm, f"BridgeShutter{tag}_{i + 1:02d}", root)
        o.location = c
        shutters.append((o, fr.to_3x3() @ Y * (1.26 if tag == "Upper" else -1.24)))

# ================================================================ marks and collision
for n, (x, y, yaw) in {**POSTS, **SEATS}.items():
    empty(n, .4, root, (x, y, lift(y) + (SEAT_H if n.startswith("Seat") else .02)), (0, 0, math.radians(yaw)))
empty("Ship_Origin", 2, root, -BRIDGE)
empty("Entry_01", .4, root, (0, YB - .6, STEP[1]))
helper_box("Collision_Floor", (-w, w), (-4.6, YB), (-.3, 0), root)
helper_box("Collision_Step", (-w, w), (STEP[0], YB), (0, STEP[1]), root)
helper_box("Collision_Ceiling", (-w, w), (-4.6, YB), (H, H + .3), root)
helper_box("Collision_BackL", (-w, -.74), (YB, YB + .3), (0, H), root)
helper_box("Collision_BackR", (.74, w), (YB, YB + .3), (0, H), root)
helper_box("Collision_BackTop", (-.74, .74), (YB, YB + .3), (2.42, H), root)
for i in range(5):
    a, b, c, d = ring(FLOOR, .3), ring(FLOOR + H, .3), ring(FLOOR, .75), ring(FLOOR + H, .75)
    helper_hull(f"Collision_Window_{i + 1:02d}", [[a[i], a[i + 1], b[i + 1], b[i]], [c[i], c[i + 1], d[i + 1], d[i]]], root)
for n, (x, y, yaw) in {**POSTS, **SEATS}.items():
    m = Matrix.Translation((x, y, lift(y))) @ Matrix.Rotation(math.radians(yaw), 4, "Z")
    f0, f1, hh, ww = (-.95, -.42, .85, .58) if n.startswith("Seat") else (-.80, -.32, 1.1, .75 if n == "Stand_01" else .5)
    helper_hull(f"Collision_Desk_{n}", [[m @ Vector((sx * ww, yy, z)) for sx, yy in ((-1, f0), (1, f0), (1, f1), (-1, f1))] for z in (0, hh)], root)
    if n.startswith("Seat"):
        helper_hull(f"Collision_Chair_{n}", [[m @ Vector((sx * .36, yy, z)) for sx, yy in ((-1, -.25), (1, -.25), (1, .45), (-1, .45))] for z in (0, .48)], root)
helper_box("Collision_Door", (-.73, .73), (.05, .25), (0, 2.42), door).location = (0, YB, 0)

unwrap([o for o in root.children_recursive if o.type == "MESH"])
bpy.context.view_layer.update()
key(door, "location", [(1, (0, 0, 0)), (24, (1.5, 0, 0))])
door.location = (0, 0, 0)
to_track(door, "Door_Open")
for o in arms:                                                                 # swings down off the ceiling to the eyes
    a = o.location.copy()
    drop = Vector((0, 0, -(a.z - 1.86)))
    key(o, "location", [(1, a), (30, a + drop)])
    to_track(o, "Headset_Lower")
for o, up in shutters:
    a = o.location.copy()
    key(o, "location", [(1, a), (36, a + up)])
    to_track(o, "Shutters_Open")
objs = list(root.children_recursive)
REST = {o: (o.location.copy(), o.rotation_euler.copy(), o.scale.copy()) for o in objs}
solid = trees([o for o in objs if o.type == "MESH" and o.name in ("Room", "Posts", "Fittings")])
for n, (x, y, yaw) in {**POSTS, **SEATS}.items():                              # a person-sized box at each post, and the way there
    m = Matrix.Translation((x, y, lift(y) + .04)) @ Matrix.Rotation(math.radians(yaw), 4, "Z")
    h0, h1 = (.56, 1.45) if n.startswith("Seat") else (0, 2.08)
    t = helper_hull("tmp", [[m @ Vector((sx * .26, yy, z)) for sx, yy in ((-1, -.20), (1, -.20), (1, .20), (-1, .20))] for z in (h0, h1)], None)
    c = clashes(trees([t]), solid)
    bpy.data.objects.remove(t)
    if c:
        print("POST CLASH", n, c)
print("BRIDGE TRIS", tri_count(root), "materials", len({m.name for o in objs if o.type == "MESH" for m in o.data.materials}))
export(root, "foregone_conclusion_bridge.glb")

starfield()
cam = camera_and_look()
scene.eevee.shadow_resolution_scale = .4
suns()
for x, y, e, sz in ((-2.6, 2.4, 110, .8), (2.6, 2.4, 110, .8), (0, 2.4, 90, .8), (0, -1.2, 110, 2.4), (-3.2, -1.6, 80, 1.2), (3.2, -1.6, 80, 1.2)):
    lamp("RoomLamp", "AREA", e, (1, .78, .56), (x, y, H - .16), -Z, size=sz)
for x in (-3, 0, 3):                                                           # soft fill, for the pictures only
    for y in (-1.5, 2):
        lamp("Fill", "POINT", 38, (.86, .86, 1), (x, y, 1.9), shadow_soft_size=1, use_shadow=False)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "foregone_conclusion_bridge.blend"), compress=True)
CLIPS = {"open": ("Shutters_Open",), "war": ("Headset_Lower",)}
for n, l, t, lens, c in (("12_bridge_wide", (4.6, 3.45, 2.35), (-1.2, -2.4, 1.05), 17, "open"), ("x_bridge_war", (-4.6, 3.45, 2.3), (1.2, -2.4, 1.1), 17, "war"),
                         ("14_bridge_view", (0, -1.9, 1.92), (0, -6, 1.55), 18, "open"), ("x_bridge_back", (.6, -1.5, 1.8), (-1.0, 3.4, 1.1), 16, "open"), ("13_bridge_station", (-3.35, -.35, 1.78), (-1.95, -2.55, .95), 26, "open")):
    if (n not in ONLY) if ONLY else (n.startswith("x_") and "--draft" not in sys.argv):
        continue
    solo(objs, REST, CLIPS[c], 100)
    cam.data.lens, cam.data.clip_start = lens, .02
    aim(cam, l, t)
    shoot(OUT, n)
