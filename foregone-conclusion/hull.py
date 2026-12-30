"""The shape of the Foregone Conclusion, shared by every script that needs to know where its surfaces are.

Two wing cases of overlapping lacquered plate lie over a graphite keel. They part toward the stern, and the drive burns in
the seam between them. Bow -Y, port +X, metres.
"""
import sys
sys.dont_write_bytecode = True
from kit import *  # noqa: E402,F401,F403

CY0, CYL = -46.0, 100.0                                                        # where the cases start, and their length
HINGE = (20.5, 1.5)                                                            # x, z of the case hinge line
ip = lambda t, xs, ys: float(np.interp(t, xs, ys))


def ease(t, xs, ys):
    """Smooth monotone interpolation: no corners at the knots."""
    i = min(max(int(np.searchsorted(xs, t)) - 1, 0), len(xs) - 2)
    d = [(ys[k + 1] - ys[k]) / (xs[k + 1] - xs[k]) for k in range(len(xs) - 1)]
    m = [d[0]] + [0 if a * b <= 0 else 2 * a * b / (a + b) for a, b in zip(d, d[1:])] + [d[-1]]
    h = xs[i + 1] - xs[i]
    q = min(max((t - xs[i]) / h, 0), 1)
    return ys[i] * (2 * q ** 3 - 3 * q * q + 1) + h * m[i] * (q ** 3 - 2 * q * q + q) + ys[i + 1] * (3 * q * q - 2 * q ** 3) + h * m[i + 1] * (q ** 3 - q * q)


CW = lambda u: ease(u, [0, .10, .27, .60, 1], [10.5, 18.5, 24, 18.5, 7.0])     # case width
CH = lambda u: ease(u, [0, .10, .28, .60, 1], [4.2, 8.6, 12.6, 9.6, 3.6])      # case height
CG = lambda u: ease(u, [0, .30, .50, 1], [.45, .55, 1.7, 7.6])                 # half the seam
bez = lambda a, b, c, t: tuple((1 - t) ** 2 * p + 2 * t * (1 - t) * q + t * t * r for p, q, r in zip(a, b, c))


def case0(u, v):
    """Port case, unlifted: a long convex back, a hard chine at v = .5, then the flank turning under."""
    x, z = bez((0, .93), (.44, 1.07), (.76, .70), v / .5) if v < .5 else bez((.76, .70), (1.03, .14), (.88, -.27), (v - .5) / .5)
    return Vector((CG(u) + CW(u) * x, CY0 + CYL * u, 1 + CH(u) * z))


def case(s, u, v, lift=0.0):
    p = case0(u, v)
    if lift:
        a = case0(min(u + .004, 1.2), v) - case0(u - .004, v)
        b = case0(u, v + (.004 if v < .5 or v > .504 else .008)) - case0(u, v - (.004 if v > .504 or v < .5 else 0))
        p = p + b.cross(a).normalized() * lift
    p.x *= s
    return p


def case_frame(s, u, v, lift=0.0):
    """Frame on a case: local Y runs forward, Z out."""
    p, q, w = case(s, u, v, lift), case(s, u - .01, v, lift), case(s, u, v, lift + 1)
    return frame(p, w - p, q - p)


# strips: v from, v to, u at the front (inner edge, outer edge), u at the back (inner, outer), lift
STRIPS = ((0, .27, (0, .035), (.86, .90), 1.15), (.23, .52, (.055, .10), (.93, .97), .55), (.48, 1.0, (.115, .215), (1.0, 1.045), 0))

# keel sections: y, half width, bottom, top
KEEL = [(-42, 7.6, -6.2, 3.6), (-37, 10.2, -8.2, 5.3), (-24, 13.0, -10.7, 8.0), (-10.5, 13.5, -11.5, 8.4), (10.5, 13.5, -11.5, 8.0),
        (30, 11.8, -9.6, 5.2), (45, 8.8, -7.0, 3.4), (51, 7.8, -6.2, 2.8)]
CUTB, CUTT = 1.2, 3.6


def keel(y):
    ys = [k[0] for k in KEEL]
    return [ip(y, ys, [k[i] for k in KEEL]) for i in (1, 2, 3)]


def keel_loop(y, out=0.0, cb=None, ct=None):
    hw, z0, z1 = keel(y)
    k = min(1, (z1 - z0) / 16)
    cb, ct = cb or CUTB * k, ct or CUTT * k
    hw, z0, z1 = hw + out, z0 - out, z1 + out
    return [Vector((x, y, z)) for x, z in ((-hw + cb, z0), (hw - cb, z0), (hw, z0 + cb), (hw, z1 - ct), (hw - ct, z1), (-hw + ct, z1), (-hw, z1 - ct), (-hw, z0 + cb))]


def side(s, y, z, out=0.0):
    """Frame on the keel's side wall: local Y up, Z outward; X runs aft on the port side and forward on the starboard."""
    a, b = keel(y - .5)[0], keel(y + .5)[0]
    n = Vector((s, -(b - a), 0)).normalized()
    return frame(Vector((s * keel(y)[0], y, z)) + n * out, n, Z)


def belly(y, x=0.0, out=0.0):
    a, b = keel(y - .5)[1], keel(y + .5)[1]
    n = Vector((0, (b - a), -1)).normalized()
    return frame(Vector((x, y, keel(y)[1])) + n * out, n, -Y)


def back(y, x=0.0, out=0.0):
    a, b = keel(y - .5)[2], keel(y + .5)[2]
    n = Vector((0, -(b - a), 1)).normalized()
    return frame(Vector((x, y, keel(y)[2])) + n * out, n, -Y)


def strip(bm, s, k, seams_t, seams_v=(), thick=.9, steps=44, paint=lambda i, j: SHELL, rows=6):
    """One long plate of a case: rounded edges, recessed seams, closed underneath."""
    v0, v1, (a0, a1), (b0, b1), lift = STRIPS[k]
    ts = sorted({i / steps for i in range(steps + 1)} | {q for t in seams_t for q in (t - .0016, t + .0016)} | {.004, .996})
    vs = sorted({j / rows for j in range(rows + 1)} | {q for t in seams_v for q in (t - .008, t + .008)} | {.02, .98} | ({(.5 - v0) / (v1 - v0)} if v0 < .5 < v1 else set()))
    in_t, in_v = (lambda t: any(abs(t - q) < .0017 for q in seams_t)), (lambda q: any(abs(q - w) < .0081 for w in seams_v))

    def at(t, q, dl):
        v = v0 + (v1 - v0) * q
        a, b = a0 + (a1 - a0) * q, b0 + (b1 - b0) * q
        return case(s, a + (b - a) * t, v, lift + dl)
    grids = []
    for under in (0, 1):
        g = []
        for t in ts:
            edge_t = t < .002 or t > .998
            g.append([bm.verts.new(at(t, q, -thick if under else (-.32 if edge_t or q < .01 or q > .99 else -.16 if in_t(t) or in_v(q) else 0))) for q in vs])
        grids.append(g)
    top, low = grids

    def face(vv, m, smooth=True):
        f = bm.faces.new(vv[::-1] if s < 0 else vv)
        f.material_index, f.smooth = m, smooth
    for i in range(len(ts) - 1):
        tm = (ts[i] + ts[i + 1]) / 2
        for j in range(len(vs) - 1):
            qm = (vs[j] + vs[j + 1]) / 2
            pi, pj = sum(q < tm for q in seams_t), sum(q < qm for q in seams_v)
            m = SOOT if in_t(tm) or in_v(qm) else STEEL if tm < .004 else paint(pi, pj)
            face((top[i][j], top[i][j + 1], top[i + 1][j + 1], top[i + 1][j]), m)
            face((low[i][j], low[i + 1][j], low[i + 1][j + 1], low[i][j + 1]), GRAPH)
    for i in range(len(ts) - 1):
        face((top[i][0], top[i + 1][0], low[i + 1][0], low[i][0]), GRAPH, False)
        face((top[i][-1], low[i][-1], low[i + 1][-1], top[i + 1][-1]), GRAPH, False)
    for j in range(len(vs) - 1):
        face((top[0][j], low[0][j], low[0][j + 1], top[0][j + 1]), STEEL, False)
        face((top[-1][j], top[-1][j + 1], low[-1][j + 1], low[-1][j]), GRAPH, False)


# ---------------------------------------------------------------- bow head: the bridge stands behind this band of windows
HEAD = [(7.5, -41.4), (7.5, -45.0), (3.6, -50.8), (-3.6, -50.8), (-7.5, -45.0), (-7.5, -41.4)]      # plan, port to starboard
CHIN = [(6.3, -41.4), (6.3, -42.4), (3.2, -44.6), (-3.2, -44.6), (-6.3, -42.4), (-6.3, -41.4)]
ROOF = [(5.4, -41.4), (5.4, -42.6), (2.2, -45.4), (-2.2, -45.4), (-5.4, -42.6), (-5.4, -41.4)]
HEAD_Z = (-1.45, 4.15)
BAND = (.20, 2.75)                                                             # window sill and head, metres above the ship's centre line
SLIT = (1.28, 1.62)                                                            # what stays open between the closed shutters
FLOOR = -.08                                                                   # bridge floor
PANES = (1, 3, 3, 3, 1)                                                        # windows in each facet


LEAN = .36                                                                     # the head slopes back this much per metre of height
STRETCH = math.hypot(1, LEAN)                                                  # metres along the slope per metre of height


def head_ring(z, inset=0.0, pts=HEAD):
    """Plan of the bow head at a height, optionally moved in from the armour face."""
    g = (z - HEAD_Z[0]) * LEAN + inset
    lines = []
    for a, b in zip(pts, pts[1:]):
        a, b = Vector(a), Vector(b)
        d = (b - a).normalized()
        n = Vector((d.y, -d.x))                                                # towards the middle of the ship
        if n.dot(Vector((0, -43)) - a) < 0:
            n = -n
        lines.append((a + n * g, d))
    out = [Vector((lines[0][0].x, pts[0][1], z))]
    for (p, d), (q, e) in zip(lines, lines[1:]):
        t = ((q.x - p.x) * e.y - (q.y - p.y) * e.x) / (d.x * e.y - d.y * e.x)
        out.append(Vector((p.x + d.x * t, p.y + d.y * t, z)))
    return out + [Vector((lines[-1][0].x, pts[-1][1], z))]


def facet(i, z=1.45):
    """Frame on facet i of the head: X along it, Y up the slope measured from centre-line height, Z out. Returns frame, length at z."""
    a0, b0 = [head_ring(0)[k] for k in (i, i + 1)]
    a, b = [head_ring(z)[k] for k in (i, i + 1)]
    up = (a + b) / 2 - (a0 + b0) / 2 if 0 < i < 4 else Vector((-LEAN if a.x > 0 else LEAN, 0, 1))
    d = b - a
    up = up - d * up.dot(d) / d.length_squared
    return frame((a0 + b0) / 2, up.cross(d) if up.cross(d).dot((a0 + b0) / 2 - Vector((0, -43, 0))) > 0 else d.cross(up), up), d.length


# where things sit on the outside
LANCE = (15.0, -5.2)
AIRLOCK_Y, AIRLOCK_Z = 37.0, -4.6
PORT_Y, PORT_Z = 13.4, -5.6
PODS = [(s, y, -5.4) for s in (1, -1) for y in (18.6, 22.4, 26.2, 30.0)] + [(-1, y, -5.4) for y in (-6.4, -2.2, 2.0, 6.2)]
BAY = dict(x0=-6.0, x1=13.5, y=7.6, z0=-10.0, z1=-2.75)
BRIDGE = Vector((0, -46, FLOOR))                                               # where the bridge's own origin lies in the ship
BRIDGE_BACK = -42.25                                                           # its rear wall
