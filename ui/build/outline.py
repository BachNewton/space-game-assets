"""Turns strokes into clean outlines for the fonts: no overlaps, real curves, nothing but numpy.

A shape is a list of contours; a contour is a list of segments (p0, p1) or (p0, control, p1) that closes on itself.
"""
import math

import numpy as np

K = .5523


def path(text):
    """A skeleton from a small path language, as a list of (points, closed). Numbers are font units.
    M x y start, L x y line, C six numbers cubic, Z close. H x y: a quarter curve that leaves sideways. V x y: one that leaves up or down.
    R r: how square the quarter curves are, .5523 for an ellipse, more for squarer ones."""
    out, pts, k, t, i = [], [], .60, text.replace(",", " ").split(), 0

    def flush(closed=False):
        nonlocal pts
        pts = [p for i, p in enumerate(pts) if i == 0 or abs(p[0] - pts[i - 1][0]) + abs(p[1] - pts[i - 1][1]) > 1e-6]
        if len(pts) > 1:
            out.append((np.array(pts, float), closed))
        pts = []

    def cubic(a, b, c, d, n=14):
        u = np.linspace(0, 1, n + 1)[1:, None]
        pts.extend(((1 - u) ** 3 * a + 3 * (1 - u) ** 2 * u * b + 3 * (1 - u) * u * u * c + u ** 3 * d).tolist())

    while i < len(t):
        c = t[i]
        i += 1
        n = dict(M=2, L=2, C=6, Z=0, H=2, V=2, R=1)[c]
        v = [float(x) for x in t[i:i + n]]
        i += n
        if c == "M":
            flush()
            pts = [v]
        elif c == "R":
            k = v[0]
        elif c == "Z":
            if np.hypot(pts[0][0] - pts[-1][0], pts[0][1] - pts[-1][1]) < 1e-6:
                pts.pop()
            flush(True)
        elif c == "L":
            pts.append(v)
        else:
            a = np.array(pts[-1])
            if c == "C":
                cubic(a, np.array(v[:2]), np.array(v[2:4]), np.array(v[4:]))
            else:
                d = np.array(v)
                one, two = (np.array([d[0], a[1]]), np.array([d[0], a[1]])) if c == "H" else (np.array([a[0], d[1]]),) * 2
                cubic(a, a + (one - a) * k, d + (two - d) * k, d)
    flush()
    return out


def stroke(pts, closed, w, h, taper=None, cap="butt"):
    """One stroke with a pen w wide and h high. taper: widths along the stroke, as [(share of the length, factor)]."""
    n = len(pts)
    seg = np.diff(np.vstack([pts, pts[:1]]) if closed else pts, axis=0)
    length = np.hypot(*seg.T)
    d = seg / length[:, None]
    at = np.concatenate([[0], np.cumsum(length)])
    at = at / at[-1]
    size = lambda i: 1 if not taper else float(np.interp(at[i], *zip(*taper)))
    left, right, corner = [], [], []
    for i in range(n):
        if closed or 0 < i < n - 1:
            a, b = d[i - 1], d[i % len(d)]
        else:
            a = b = d[0] if i == 0 else d[-1]
        na, nb = np.array([-a[1], a[0]]), np.array([-b[1], b[0]])
        pen = np.array([w, h]) / 2 * size(i)
        turn = float(np.dot(a, b))
        if turn > .94:                                            # smooth: one point on each side
            m = (na + nb) / np.hypot(*(na + nb))
            left.append((pts[i] + m * pen, False))
            right.append((pts[i] - m * pen, False))
        else:                                                     # a corner: mitered
            for s, side in ((1, left), (-1, right)):
                p, q = pts[i] + s * na * pen, pts[i] + s * nb * pen
                cross = a[0] * b[1] - a[1] * b[0]
                u = ((q - p)[0] * b[1] - (q - p)[1] * b[0]) / cross if abs(cross) > 1e-6 else 0
                x = p + a * u
                if np.hypot(*(x - pts[i])) < 2.6 * max(w, h) / 2:
                    side.append((x, True))
                else:
                    side += [(p, True), (q, True)]
    if cap == "round" and not closed:
        arc = lambda end, way: [(end + (np.array([-way[1], way[0]]) * math.cos(g) + way * math.sin(g)) * np.array([w, h]) / 2, False)
                                for g in (math.pi * k / 8 for k in range(1, 8))]
        left, corner = [(p, False) for p, _ in left] + arc(pts[-1], d[-1]), arc(pts[0], -d[0])
        right = [(p, False) for p, _ in right]
    rings = [left, right[::-1]] if closed else [left + right[::-1] + corner]
    return [ring for r in rings for ring in [smooth(r, closed)]]


def smooth(ring, closed):
    """Points to segments: runs of smooth points become quadratic curves that share their tangents."""
    p = np.array([q for q, _ in ring])
    hard = [c for _, c in ring]
    n = len(p)
    tang = np.zeros_like(p)
    for i in range(n):
        a, b = p[i] - p[i - 1], p[(i + 1) % n] - p[i]
        la, lb = np.hypot(*a), np.hypot(*b)
        if la < 1e-9 or lb < 1e-9:
            hard[i] = True
            continue
        if np.dot(a, b) / la / lb < .9:
            hard[i] = True
        t = a / la * lb + b / lb * la if max(la, lb) < 5 * min(la, lb) else (a if la > lb else b)      # the circle through three points, or the long straight side
        tang[i] = t / np.hypot(*t)
    out = []
    for i in range(n):
        a, b = p[i], p[(i + 1) % n]
        if np.hypot(*(b - a)) < 1e-6:
            continue
        ta, tb = tang[i] if not hard[i] else None, tang[(i + 1) % n] if not hard[(i + 1) % n] else None
        c = (b - a) / np.hypot(*(b - a))
        flip = lambda t: 2 * np.dot(t, c) * c - t
        if ta is None and tb is None:
            out.append((a, b))
            continue
        ta = flip(tb) if ta is None else ta
        tb = flip(ta) if tb is None else tb
        cross = ta[0] * tb[1] - ta[1] * tb[0]
        u = ((b - a)[0] * tb[1] - (b - a)[1] * tb[0]) / cross if abs(cross) > 1e-3 else -1
        q = a + ta * u
        ok = 0 < u < np.hypot(*(b - a)) * 1.2 and np.dot(b - q, tb) > 0
        out.append((a, q, b) if ok else (a, b))
    return out


def polygon(*pts):
    p = [np.array(q, float) for q in pts]
    return [(p[i], p[(i + 1) % len(p)]) for i in range(len(p))]


def ellipse(x, y, rx, ry=None, n=8):
    ry = ry or rx
    k = 1 / math.cos(math.pi / n)
    at = lambda g, m=1: np.array([x + rx * m * math.cos(g), y + ry * m * math.sin(g)])
    return [(at(2 * math.pi * i / n), at(2 * math.pi * (i + .5) / n, k), at(2 * math.pi * (i + 1) / n)) for i in range(n)]


def area(c):
    x, y = np.vstack([flat(s, 4)[:-1] for s in c]).T
    return float((x * np.roll(y, -1) - np.roll(x, -1) * y).sum() / 2)


def reverse(contour):
    return [tuple(reversed(s)) for s in reversed(contour)]


def flat(seg, n):
    if len(seg) == 2:
        return np.array(seg)
    u = np.linspace(0, 1, n + 1)[:, None]
    a, c, b = seg
    return (1 - u) ** 2 * a + 2 * (1 - u) * u * c + u * u * b


def union(shapes, cut=()):
    """Joins shapes (each a list of contours) into one outline. `cut` shapes are taken away."""
    src, A, B, S, T0, T1, G = [], [], [], [], [], [], []
    for g, shape in enumerate(list(shapes) + list(cut)):
        if not shape:
            continue
        big = max(shape, key=lambda c: abs(area(c)))
        if area(big) < 0:
            shape = [reverse(c) for c in shape]
        shift = np.array([.05, .04]) * g                           # keeps edges of two strokes from lying exactly on each other
        for c in shape:
            for s in c:
                s = tuple(p + shift for p in s)
                f = flat(s, 6)
                k = len(src)
                src.append(s)
                for i in range(len(f) - 1):
                    A.append(f[i]), B.append(f[i + 1]), S.append(k), T0.append(i / (len(f) - 1)), T1.append((i + 1) / (len(f) - 1)), G.append(g)
    if not src:
        return []
    A, B, G = np.array(A), np.array(B), np.array(G)
    first_cut = len(list(shapes))
    D = B - A
    n = len(A)
    cuts = [[] for _ in range(n)]
    for i in range(n):
        r = A - A[i]
        den = D[i, 0] * D[:, 1] - D[i, 1] * D[:, 0]
        with np.errstate(all="ignore"):
            u = (r[:, 0] * D[:, 1] - r[:, 1] * D[:, 0]) / den
            v = (r[:, 0] * D[i, 1] - r[:, 1] * D[i, 0]) / den
        for j in np.nonzero((np.abs(den) > 1e-9) & (u > 1e-7) & (u < 1 - 1e-7) & (v > -1e-7) & (v < 1 + 1e-7))[0]:
            cuts[i].append(float(u[j]))
    e = []
    for i in range(n):
        u = [0] + sorted(cuts[i]) + [1]
        for a, b in zip(u, u[1:]):
            if (b - a) * np.hypot(*D[i]) > 1e-4:
                e.append((A[i] + D[i] * a, A[i] + D[i] * b, S[i], T0[i] + (T1[i] - T0[i]) * a, T0[i] + (T1[i] - T0[i]) * b))
    mid = np.array([(a + b) / 2 for a, b, *_ in e])
    way = np.array([b - a for a, b, *_ in e])
    way /= np.hypot(*way.T)[:, None]
    nrm = np.stack([-way[:, 1], way[:, 0]], 1)

    def inside(p):
        """Winding of the joined shapes, with the cut ones taken off."""
        keep = np.zeros(len(p), bool)
        drop = np.zeros(len(p), bool)
        for g in np.unique(G):
            a, b = A[G == g], B[G == g]
            up = (a[None, :, 1] <= p[:, None, 1]) & (b[None, :, 1] > p[:, None, 1])
            dn = (a[None, :, 1] > p[:, None, 1]) & (b[None, :, 1] <= p[:, None, 1])
            left = (b[None, :, 0] - a[None, :, 0]) * (p[:, None, 1] - a[None, :, 1]) - (p[:, None, 0] - a[None, :, 0]) * (b[None, :, 1] - a[None, :, 1])
            w = (up & (left > 0)).sum(1) - (dn & (left < 0)).sum(1)
            if g < first_cut:
                keep |= w > 0
            else:
                drop |= w > 0
        return keep & ~drop
    L, R = inside(mid + nrm * .002), inside(mid - nrm * .002)
    edges = [x if l else (x[1], x[0], x[2], x[4], x[3]) for x, l, r in zip(e, L, R) if l != r]
    starts = np.array([x[0] for x in edges])
    used = np.zeros(len(edges), bool)
    out = []
    for i in range(len(edges)):
        if used[i]:
            continue
        ring, j = [], i
        while not used[j]:
            used[j] = True
            ring.append(edges[j])
            gap = np.hypot(*(starts - edges[j][1]).T) + used * 1e6
            if np.hypot(*(starts[i] - edges[j][1])) < 1e-3:
                break
            j = int(gap.argmin())
            if gap[j] > .6:
                break
        runs = []
        for a, b, s, t0, t1 in ring:
            if runs and runs[-1][2] == s and abs(runs[-1][4] - t0) < 1e-6:
                runs[-1][1], runs[-1][4] = b, t1
            else:
                runs.append([a, b, s, t0, t1])
        if len(runs) > 1 and runs[0][2] == runs[-1][2] and abs(runs[-1][4] - runs[0][3]) < 1e-6:
            last = runs.pop()
            runs[0][0], runs[0][3] = last[0], last[3]
        c = []
        for a, b, s, t0, t1 in runs:
            if len(src[s]) == 2:
                c.append((a, b))
            else:
                p0, p1, p2 = src[s]
                ctrl = (1 - t0) * (1 - t1) * p0 + ((1 - t0) * t1 + t0 * (1 - t1)) * p1 + t0 * t1 * p2
                c.append((a, ctrl, b))
        c = tidy(c)
        if len(c) > 1 and abs(area(c)) > 25:
            out.append(c)
    return out


def tidy(c):
    """Drops slivers and joins lines that run straight on."""
    c = [s for s in c if np.hypot(*(s[-1] - s[0])) > .8]
    out = []
    for s in c:
        s = ((out[-1][-1] if out else s[0]),) + tuple(s[1:])
        if out and len(s) == 2 and len(out[-1]) == 2:
            a, b = out[-1][1] - out[-1][0], s[1] - s[0]
            if abs(a[0] * b[1] - a[1] * b[0]) < .006 * np.hypot(*a) * np.hypot(*b) and np.dot(a, b) > 0:
                out[-1] = (out[-1][0], s[1])
                continue
        out.append(s)
    if out:
        out[0] = (out[-1][-1],) + tuple(out[0][1:])
    return out


def svg(contours, sx=1, sy=-1, dx=0, dy=0, nd=1):
    """An SVG path of outlines; fonts have y up, SVG has y down."""
    f = lambda p: f"{round(p[0] * sx + dx, nd):g} {round(p[1] * sy + dy, nd):g}"
    return "".join("M" + f(c[0][0]) + "".join(("L" + f(s[1])) if len(s) == 2 else "Q" + f(s[1]) + " " + f(s[2]) for s in c) + "Z" for c in contours)
