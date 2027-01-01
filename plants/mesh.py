"""Turns the grown shapes of a kind into one model file.  python mesh.py <kind> [out.glb]

Two draw calls: `Wood` (stem, limbs, twigs, roots, healed cuts) and `Leaves`. README.md says what the vertex colors hold.
Stems are tubes whose points slide out onto one smooth skin around both stems where a branch leaves, so that a fork has a crotch and a collar and no seam.
"""
import json
import math
import os
import struct
import sys

import numpy as np

import grow
import kinds
from bark import COLUMNS, CUTS, GUTTER
from paint import HERE

SIDES = ((.034, 32), (.016, 14), (.0075, 8), (.0036, 5), (.0026, 4), (0, 3))      # radius from which on a tube has this many sides
LOOSE = dict(fine=.0080, coarse=.0060, held=.0016)                                  # how far a tube may stray from what was grown: a thin twig, a limb, and what hangs low enough to hold
THROUGH = .42                                                                       # share of a leaf's light that comes out on the other side
norm = lambda v: v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)     # noqa: E731


def chains(t):
    """Runs of nodes: each goes on into its thickest child. Returns (nodes, parent chain, place in it)."""
    kids = [[] for _ in t["up"]]
    for i, p in enumerate(t["up"]):
        if p >= 0:
            kids[p].append(i)
    out, todo = [], [(0, -1)]
    while todo:
        i, up = todo.pop()
        run = [t["up"][i]] if t["up"][i] >= 0 else []
        me = len(out)
        out.append(None)
        while True:
            run.append(i)
            c = sorted(kids[i], key=lambda j: -t["r"][j])
            todo += [(j, me) for j in c[1:]]
            if not c:
                break
            i = c[0]
        out[me] = (np.array(run), up)
    return out


def simplify(P, R, tol):
    """Fewest points of a line that stay within tol (one number for each point)."""
    keep, todo = {0, len(P) - 1}, [(0, len(P) - 1)]
    while todo:
        a, b = todo.pop()
        if b - a < 2:
            continue
        d, Q = P[b] - P[a], P[a + 1:b] - P[a]
        t = np.clip((Q @ d) / max(d @ d, 1e-12), 0, 1)
        e = (np.linalg.norm(Q - t[:, None] * d, axis=1) + .6 * np.abs(R[a] + (R[b] - R[a]) * t - R[a + 1:b])) / tol[a + 1:b]
        k = int(e.argmax())
        if e[k] > 1:
            keep.add(a + 1 + k)
            todo += [(a, a + 1 + k), (a + 1 + k, b)]
    return sorted(keep)


def smooth(P, R, times):
    """times: for each point, how strongly it is evened out (0 to 1)."""
    for _ in range(4):
        m = (P[:-2] + P[2:]) / 2
        P = P.copy()
        P[1:-1] += (m - P[1:-1]) * times[1:-1, None] * .6
    return P, R


def ease(P, most=.17):
    """Takes out elbows: no bend is tighter than about a circle of `most` meters. Wood that was cut back to a side branch straightens as it thickens."""
    P = P.copy()
    for _ in range(500):
        d = norm(np.diff(P, axis=0))
        step_ = np.linalg.norm(np.diff(P, axis=0), axis=1)
        sharp = np.r_[0, np.arccos(np.clip((d[1:] * d[:-1]).sum(1), -1, 1)) > (step_[1:] + step_[:-1]) / 2 / most, 0]
        if not sharp.any():
            break
        near = np.clip(np.convolve(sharp, (.5, 1, 1, 1, .5), "same"), 0, 1)[:len(P)] if len(P) >= 5 else sharp.astype(float)
        near[0] = near[-1] = 0
        P[1:-1] += .5 * near[1:-1, None] * ((P[:-2] + P[2:]) / 2 - P[1:-1])
    return P


def dense(P, R, gap):
    """Points along a curve through P, about gap(r) meters apart."""
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    out = [0.]
    while out[-1] < s[-1]:
        out.append(out[-1] + gap(out[-1], np.interp(out[-1], s, R)))
    q = np.array(out[:-1] if s[-1] - out[-2] < .4 * (out[-1] - out[-2]) and len(out) > 2 else out)
    q[-1] = s[-1]
    from scipy.interpolate import PchipInterpolator
    return PchipInterpolator(s, P)(q), np.interp(q, s, R)


def frames(P):
    """Direction and two axes for each ring, carried along without twist."""
    T = norm(np.gradient(P, axis=0))
    a = np.cross(T[0], (0, 1, 0) if abs(T[0][1]) < .9 else (1, 0, 0))
    A = np.zeros_like(P)
    A[0] = norm(a)
    for i in range(1, len(P)):
        v = A[i - 1] - T[i] * (T[i] @ A[i - 1])
        A[i] = v / np.linalg.norm(v)
    return T, A, np.cross(T, A)


def capsule(X, P, R):
    """Distance of points X to a stem of changing thickness, and the nearest place along it."""
    best = np.full(len(X), 9.)
    for a, b, ra, rb in zip(P[:-1], P[1:], R[:-1], R[1:]):
        d = b - a
        t = np.clip((X - a) @ d / max(d @ d, 1e-12), 0, 1)
        best = np.minimum(best, np.linalg.norm(X - a - t[:, None] * d, axis=1) - ra - (rb - ra) * t)
    return best


def join(a, b, k):
    h = np.clip(.5 + .5 * (b - a) / k, 0, 1)
    return b + (a - b) * h - k * h * (1 - h)


class Wood:
    def __init__(s):
        s.V, s.N, s.U, s.C, s.W, s.F, s.n = [], [], [], [], [], [], 0

    def add(s, V, N, U, C, W, F):
        for a, b in zip((s.V, s.N, s.U, s.C, s.W), (V, N, U, C, W)):
            a.append(np.asarray(b, np.float32))
        s.F.append(np.asarray(F) + s.n)
        s.n += len(V)

    def all(s):
        return [np.concatenate(a) for a in (s.V, s.N, s.U, s.C, s.W)] + [np.concatenate(s.F)]


def roots(rng, k, r):
    """Main roots: ridges that leave the stem's foot and run out until the soil covers them. (direction, reach, height where it leaves the stem, width, bend)"""
    n = k.get("roots", 7)
    return [((i + rng.uniform(-.32, .32)) / n * 2 * math.pi, r * rng.uniform(.35, 1.0), r * rng.uniform(1.0, 2.6), r * rng.uniform(.26, .44), rng.uniform(-.5, .5)) for i in range(n)]


def foot_radius(an, z, r, foot):
    """How far the skin of the stem's foot lies from its middle, by direction and height: one skin for stem and roots."""
    out = 0
    for a, reach, high, wide, bend in foot:
        e = reach * np.log((high + .022) / (np.clip(z, -.018, high) + .022))         # the lower, the farther out
        d = (an - a - bend * e / (r + e) + math.pi) % (2 * math.pi) - math.pi
        w = wide * (1 + .9 * np.clip(1 - z / high, 0, 1) ** 2)
        out = out + (e * np.exp(-np.abs(d * (r + .75 * e) / w) ** 2.2)) ** 3
    return r * (1 + .22 * np.exp(-np.clip(z, 0, 9) / .10)) + np.cbrt(out)


def build(shape):
    q = kinds.SHAPES[shape]
    k, rng = kinds.of(shape), np.random.default_rng(q["seed"] + 77)
    t = grow.grow(shape)
    top = t["pos"][:, 2].max()
    bark = np.load(os.path.join(HERE, "textures", q["kind"] + "_bark.npz"))["stem"]
    lines, ends_, w = [], [], Wood()
    runs = chains(t)
    phase = rng.random(len(runs))
    limb_of = {}                                                        # which limb of the stem a chain belongs to: it sways as one
    far = np.zeros(len(t["pos"]))                                       # meters of branch between a node and the stem
    trunk = set(runs[0][0].tolist())
    for i in range(1, len(far)):
        p = t["up"][i]
        far[i] = 0 if i in trunk else far[p] + np.linalg.norm(t["pos"][i] - t["pos"][p])
    moved = np.zeros_like(t["pos"])
    for c, (run, up) in enumerate(runs):
        limb_of[c] = c if up <= 0 else limb_of[up]
        P, R = t["pos"][run].copy(), t["r"][run].copy()
        if c:
            R[0] = R[1]                                                 # it starts inside its parent, with its own thickness
        if len(P) == 2:
            P, R = np.array([P[0], (P[0] + P[1]) / 2, P[1]]), np.array([R[0], R[:2].mean(), R[1]])
        P = P + moved[run[0]] if c else P                               # what a limb is bent by, it takes along
        P, R = smooth(P, R, np.clip((R - .002) / .008, .45, 1))
        P = ease(P)
        new = P if len(run) == len(P) else P[[0, 2]]
        moved[run[1 if c else 0:]] = (new - t["pos"][run])[1 if c else 0:]
        if not c:
            P, R = np.vstack([[0, 0, -.06], P]), np.r_[R[0], R]
            P[1:3, :2] *= .5
        ends_.append(R[-1] if R[-1] > .0013 else 0)                     # a shoot runs out to a point, a branch that was cut back ends blunt
        R[-1] = R[-1] if ends_[-1] else .0007
        lines.append([P, R, up, far[run[-1]], far[run[0]]])
    t["pos"] = t["pos"] + moved
    foot = roots(rng, k, lines[0][1][0])
    kids = {}
    for c, l in enumerate(lines):
        if l[2] >= 0:
            kids.setdefault(l[2], []).append(c)
    height = lambda u, v: bark[np.clip(((1 - v % 1) * bark.shape[0]).astype(int), 0, bark.shape[0] - 1), np.clip((u * bark.shape[1]).astype(int), 0, bark.shape[1] - 1)]     # noqa: E731
    count = {}
    drawn, skin = [], {}
    scars = find_cuts(t, lines, runs)
    for c, (P, R, up, tip, start) in enumerate(lines):
        base = R[1] if c else R[2]
        if base > .0075:                                                # limbs: rings as close as their shape asks for
            D, E = dense(P, R, lambda s, r: (.007 if s < .16 else .018 if s < 2.2 else .045) if c == 0 else float(np.clip(r * 2, .020, .06)) * (.6 if s < 4 * base else 1.8))
        else:
            tol = np.interp(R, [.001, .008], [LOOSE["fine"], LOOSE["coarse"]])
            low = P[:, 2] < 2.45
            if low.any():                                              # within reach, a twig bends in curves
                P, R = dense(P, R, lambda s, r: .012)
                tol = np.where(P[:, 2] < 2.5, LOOSE["held"], np.interp(R, [.001, .008], [LOOSE["fine"], LOOSE["coarse"]]))
            i = simplify(P, R, tol)
            D, E = P[i], R[i]
        if ends_[c]:
            D, E = np.vstack([D, D[-1] + norm(D[-1] - D[-2]) * .35 * E[-1]]), np.r_[E, .0004]
        drawn.append((D, E))
        T, A, B = frames(D)
        near = [(a, .85 * lines[a][1][1]) for a in kids.get(c, ()) if lines[a][1][1] > .0032]
        if c and base > .0032:
            near.append((up, .85 * base))
        # parts of one thickness class each, overlapping by one ring
        want = [next(n for r, n in SIDES if e >= r) for e in np.maximum.accumulate(E[::-1])[::-1]]
        V_at = np.zeros(len(D))
        foot_out = lambda p: foot_radius(np.linspace(0, 6.28, 90), p[2], lines[0][1][0], foot).mean()     # noqa: E731
        for j in range(1, len(D)):
            V_at[j] = V_at[j - 1] + (np.linalg.norm(D[j] - D[j - 1]) + .6 * (foot_out(D[j - 1]) - foot_out(D[j]) if c == 0 else 0)) / max(2 * math.pi * (E[j] + E[j - 1]) / 2, .004)      # rounds of the stem
        wide = {x: q_ - p_ for x, (p_, q_) in COLUMNS.items()}
        thick = np.maximum.accumulate(E[::-1])[::-1]
        if c == 0:                                                     # the foot needs more sides than the stem above it
            want = [2 * want[0] if p[2] < .17 else n_ for p, n_ in zip(D, want)]
        kind_, change = [], None                                       # old bark, then the one long change, then young bark, then twig
        for j, e in enumerate(thick):
            if e < .0045:
                kind_.append("twig")
            elif e > .033 and change is None:
                kind_.append("stem")
            elif thick[0] > .016 and (change is None or (V_at[j] - V_at[change]) * wide["turn"] < .999):
                change = j if change is None else change
                kind_.append("turn")
            else:
                kind_.append("limb")
        ends = next((j for j, x in enumerate(kind_) if x == "limb"), None) if change is not None else None
        full = (V_at[ends] - V_at[change]) * wide["turn"] if ends else 1.
        v = {x: rng.random() for x in COLUMNS}
        if change is not None:
            v["stem"] = -V_at[change] * wide["stem"]
            v["limb"] = .5 - V_at[ends] * wide["limb"] if ends else 0
        a, ring = 0, None
        while a < len(D) - 1:
            b = a + 1
            while b < len(D) - 1 and want[b] == want[a] and kind_[b] == kind_[a]:
                b += 1
            n, col = want[a], kind_[a]
            J = np.arange(a, b + 1)
            lo, hi = COLUMNS[col]
            g = GUTTER
            th = np.arange(n + 1) / n * 2 * math.pi + .7 * c
            O = np.cos(th)[None, :, None] * A[J][:, None] + np.sin(th)[None, :, None] * B[J][:, None]
            x = np.arange(n + 1) / n
            if col == "twig":                                          # there and back
                u = np.broadcast_to(1 - np.abs(2 * x - 1), (len(J), n + 1))
                vv = (V_at[J] * (hi - lo) / 2)[:, None] + v["twig"]
            else:
                u = np.broadcast_to(x, (len(J), n + 1))
                vv = ((V_at[J] - V_at[change]) * (hi - lo) / full)[:, None] if col == "turn" else (V_at[J] * (hi - lo))[:, None] + v[col]
            vv = np.broadcast_to(vv, u.shape)
            r = np.broadcast_to(E[J][:, None], u.shape).copy()
            C = np.broadcast_to(D[J][:, None], O.shape).reshape(-1, 3)
            Q = O.reshape(-1, 3)
            r = r.reshape(-1)
            Nq = Q.copy()
            if E[a] > .012:                               # an old stem is never round: shallow flutes that wander, and swellings
                z = C[:, 2]
                an = np.arctan2(Q[:, 1], Q[:, 0])
                wob = .045 * np.sin(3 * an + 1.3 * z + c) + .030 * np.sin(5 * an - 2.1 * z + 2 * c) + .035 * np.sin(2 * an + 7 * z + 3 * c) * np.sin(3.1 * z + c)
                r *= 1 + wob
            if c == 0:
                r += foot_radius(np.arctan2(Q[:, 1], Q[:, 0]), C[:, 2], lines[0][1][0], foot) - lines[0][1][0]
            for s_ in scars.get(c, ()):                                # wood swells around an old cut
                X0 = C + Q * r[:, None]
                d2 = ((X0 - s_["at"]) ** 2).sum(1) / s_["big"] ** 2
                r += s_["big"] * (.36 * np.exp(-d2 / 3) - (.34 * np.exp(-d2 / .22) if c == 0 else 0)) * ((Q @ s_["d"]) > 0)      # on the stem, bark has closed over it and left a dimple
            touched = np.zeros(len(r), bool)
            if near:
                X0 = C + Q * r[:, None]
                use = []
                for o, kk in near:
                    OP, OR = lines[o][0], lines[o][1]
                    if o in kids.get(c, ()):                            # only the first stretch of a branch matters to its parent
                        m = max(2, int(np.searchsorted(np.cumsum(np.linalg.norm(np.diff(OP, axis=0), axis=1)), 6 * OR[1] + 2.5 * base)) + 2)
                        OP, OR = OP[:m], OR[:m]
                    else:
                        d = np.linalg.norm(OP - D[0], axis=1)
                        m = d < 6 * base + .15 + 2 * OR.max()
                        m[max(0, d.argmin() - 1):d.argmin() + 2] = True
                        i = np.flatnonzero(m)
                        OP, OR = OP[i[0]:i[-1] + 1], OR[i[0]:i[-1] + 1]
                    hit = capsule(X0, OP, OR) < kk * 1.2
                    if hit.any():
                        use.append((OP, OR, kk, hit))
                if use:
                    who = np.flatnonzero(np.any([h for *_, h in use], 0))
                    Cw, Qw, rw = C[who], Q[who], r[who]

                    def field(X):
                        f = np.linalg.norm(X - Cw, axis=1) - rw       # its own tube, seen from its own ring
                        out_ = f
                        for OP, OR, kk, _ in use:
                            out_ = join(out_, capsule(X, OP, OR), kk)
                        return out_
                    lo_, hi_ = rw.copy(), rw + np.minimum(1.6 * rw, .9 * max(kk for *_, kk, _ in use) + .2 * rw)
                    for _ in range(9):
                        m_ = (lo_ + hi_) / 2
                        inside = field(Cw + Qw * m_[:, None]) < 0
                        lo_, hi_ = np.where(inside, m_, lo_), np.where(inside, hi_, m_)
                    X = Cw + Qw * lo_[:, None]
                    mine, other = lo_ - rw, np.min([capsule(X, OP, OR) for OP, OR, *_ in use], 0)
                    sink = np.clip((mine - other) / (.35 * max(kk for *_, kk, _ in use)), 0, 1)        # past the middle of a joint the other stem's skin lies on top
                    lo_ = lo_ - sink * min(.009, .3 * base)
                    r[who] = lo_
                    e = .0015
                    own = lambda X: capsule(X, D[max(0, a - 2):b + 3], E[max(0, a - 2):b + 3])     # noqa: E731

                    def whole(X):
                        f = own(X)
                        for OP, OR, kk, _ in use:
                            f = join(f, capsule(X, OP, OR), kk)
                        return f
                    G = np.stack([whole(X + e * np.eye(3)[i]) - whole(X - e * np.eye(3)[i]) for i in range(3)], 1)
                    touched[who] = True
            u_ = u.reshape(-1)
            X = C + Q * r[:, None]
            # normals from the smooth shape; what the bark adds on top is in the normal map
            M = X.reshape(len(J), n + 1, 3)
            du = np.empty_like(M)
            du[:, 1:-1] = M[:, 2:] - M[:, :-2]
            du[:, 0] = du[:, -1] = M[:, 1] - M[:, -2]
            dv = np.gradient(M, axis=0)
            Nq = norm(np.cross(du, dv)).reshape(-1, 3)
            Nq[(Nq * Q).sum(1) < 0] *= -1
            if touched.any():
                Nq[who] = norm(G)
            if col == "stem":                                          # the relief of old bark is real shape
                edge = GUTTER / (hi - lo)
                hh = height(edge + u_ * (1 - 2 * edge), vv.reshape(-1)).reshape(len(J), n + 1)
                hh[:, -1] = hh[:, 0]                                   # or the seam would stand open
                hh = hh.reshape(-1) * np.clip(E[J] / .06, .3, 1).repeat(n + 1) * (np.clip(r / E[J].repeat(n + 1), 1, 2.2) if c == 0 else 1)      # where the foot spreads, its plates are spread and deeper too
                X = X + Nq * (hh - .0026)[:, None]
            if ring is not None:                                       # a part begins on the ring where the last one ended
                old = np.arange(len(ring[0])) / (len(ring[0]) - 1)
                for A_, R_ in ((X, ring[0]), (Nq, ring[1])):
                    A_[:n + 1] = np.stack([np.interp(x, old, R_[:, i]) for i in range(3)], 1)
            if b < len(D) - 1 and n == 2 * want[b]:                     # half as many sides follow: each second point lies between its neighbors
                for A_ in (X, Nq):
                    A_[-n:-1:2] = (A_[-n - 1:-2:2] + A_[-n + 1::2]) / 2
            ring = X[-n - 1:].copy(), norm(Nq[-n - 1:])
            lim = limb_of[c]
            z = np.clip(X[:, 2] / top, 0, 1)
            prog = start + (tip - start) * np.repeat(np.linspace(0, 1, len(D))[J], n + 1)
            W = np.stack([z ** 2, np.clip(prog / 2.5, 0, 1) ** 1.5, np.full(len(X), phase[lim]), 0 * z], 1)
            shade = np.ones((len(X), 3))
            if c == 0:                                         # damp foot, greener away from the lamps
                an = Q @ np.array([-q["light"][0], -q["light"][1], 0]) / math.hypot(*q["light"][:2])
                m = np.clip(1 - X[:, 2] / .55, 0, 1) ** 1.6 * (.55 + .45 * an)
                shade = 1 - m[:, None] * np.array((.40, .34, .43))
                dirt = np.clip(1.1 - X[:, 2] / .045, 0, 1)[:, None]    # soil that watering splashed up
                shade = shade * (1 - dirt * np.array((.56, .62, .67)))
            U = np.stack([lo + g + u_ * (hi - lo - 2 * g), 1 - vv.reshape(-1)], 1)
            i = (np.arange(len(J) - 1)[:, None] * (n + 1) + np.arange(n)).reshape(-1)
            last = b == len(D) - 1
            F = np.concatenate([np.stack([i, i + 1, i + n + 2], 1), np.stack([i, i + n + 2, i + n + 1], 1)])
            if last:                                                   # a tip is a point
                e_ = (len(J) - 1) * (n + 1)
                X[e_:] = D[b]
                F = F[~((F[:, 1] >= e_) & (F[:, 2] >= e_) & (F[:, 0] >= 0) & ((F[:, 0] >= e_) | (F[:, 1] - F[:, 2] != 0) & (F[:, 1] >= e_)))]
            skin.setdefault(c, []).append(X)
            w.add(X, Nq, U, np.c_[shade, np.ones(len(X))], W, F)
            name = "stem" if c == 0 else "limbs" if base > .0075 else "twigs"
            count[name] = count.get(name, 0) + len(F)
            a = b
    count["moss"] = bank(w, rng, foot, lines[0][1][0])
    count["cuts"] = cuts(t, w, scars, skin, rng, top)
    L = leaves(t, k, q, rng, top, far, runs, limb_of, phase, drawn)
    count["leaves"] = len(L[5])
    return t, w.all(), L, count, lines[0]


def bank(w, rng, foot, r):
    """Soil and moss that lie against the foot, higher between the roots, and run out under the soil of the bed."""
    n, rows = 72, ((-.022, 1.0), (.001, .90), (.012, .62), (.026, .34), (.044, .08), (.064, -.20), (.085, -.60))
    an = np.arange(n + 1) / n * 2 * math.pi
    wave = lambda f, a: sum(a_ * np.sin(k_ * an + p_) for k_, a_, p_ in zip(f, a, rng.uniform(0, 6.28, len(f))))     # noqa: E731
    high = .028 * np.clip(1 + wave((2, 3, 5, 9, 14), (.18, .22, .18, .14, .10)), .35, 1.6)
    wide = 1 + wave((1, 3, 4, 7, 11), (.16, .18, .12, .10, .07))
    V, U = [], []
    lo, hi = COLUMNS["cut"]
    there = 1 - np.abs(2 * ((an / (2 * math.pi) * 2) % 1) - 1)
    there[-1] = there[0]
    for q, (out, z) in enumerate(rows):
        zz = high * z + (.0035 * wave((13, 19, 29), (.6, .6, .5)) if 0 < q < 5 else 0)
        rad = foot_radius(an, np.maximum(zz, 0) if q < 2 else high * .35, r, foot) + np.where(out > 0, out * wide, out) + .0025 * wave((17, 23), (1, 1))
        V.append(np.stack([np.cos(an) * rad, np.sin(an) * rad, zz], 1))
        U.append(np.stack([np.full(n + 1, lo + GUTTER + (hi - lo - 2 * GUTTER) * q / (len(rows) - 1)), .004 + .492 * there], 1))
        V[-1][-1] = V[-1][0]
    V, U = np.concatenate(V), np.concatenate(U)
    i = (np.arange(len(rows) - 1)[:, None] * (n + 1) + np.arange(n)).reshape(-1)
    F = np.concatenate([np.stack([i, i + n + 1, i + n + 2], 1), np.stack([i, i + n + 2, i + 1], 1)])
    fn, N = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]), np.zeros_like(V)
    if fn[:, 2].sum() < 0:
        F, fn = F[:, ::-1], -fn
    for j in range(3):
        np.add.at(N, F[:, j], fn)
    N = N.reshape(len(rows), n + 1, 3)
    N[:, 0] = N[:, -1] = N[:, 0] + N[:, -1]
    w.add(V, norm(N.reshape(-1, 3)), U, np.ones((len(V), 4)), np.zeros((len(V), 4)), F)
    return len(F)


def find_cuts(t, lines, runs):
    """The healed cuts that can still be seen, by the stem they are on."""
    where = {int(i): (c, j) for c, (run, _) in reversed(list(enumerate(runs))) for j, i in enumerate(run) if j or not c}
    out = {}
    for s in t["scars"]:
        c, j = where[s["node"]]
        P, R = lines[c][0], lines[c][1]
        j += c == 0
        r0 = R[min(j, len(R) - 1)]
        if s["r"] < .0045 or r0 < .010 or P[j][2] < .25:
            continue
        T = norm(P[min(len(P) - 1, j + 1)] - P[max(0, j - 1)])
        d = s["dir"] - T * (s["dir"] @ T)
        if np.linalg.norm(d) < .2:
            continue
        d = norm(d)
        age = t["year"] - s["year"]
        center = P[j] + T * r0 * .35
        q = dict(T=T, d=d, center=center, r0=r0, big=min(s["r"] * 1.75 + .004, r0 * .8), closed=min(1, age * .0035 / s["r"] * .55), at=center + d * r0, seed=s["r"] * 900)
        if all(np.linalg.norm(q["at"] - o["at"]) > 1.6 * (q["big"] + o["big"]) for o in out.get(c, [])):
            out.setdefault(c, []).append(q)
    return out


def cuts(t, w, scars, skin, rng, top):
    """Healed cuts: a low cap of its own on the swelling in the stem, whose rim lies under the bark around it."""
    total = 0
    for c, s in ((c, s) for c, l in scars.items() for s in l if c):
        T, d, center, r0, big, closed = (s[n] for n in ("T", "d", "center", "r0", "big", "closed"))
        near = np.concatenate(skin[c])
        near = near[np.linalg.norm(near - s["at"], axis=1) < 4 * big + .03]
        side = np.cross(T, d)
        rings, n = (.0, .20, .38, .50, .66, .86, 1.06, 1.25), 16
        rise = np.array((-.14, -.14, -.10, .03, .08, .05, -.02, -.25)) * big + .0008
        rise[:3] -= .16 * big * (1 - closed)
        V, U = [], []
        slot = min(CUTS - 1, int(closed * CUTS))
        lo, hi = COLUMNS["cut"]
        for i, (q, h) in enumerate(zip(rings, rise)):
            for m in range(n if i else 1):
                an = m / n * 2 * math.pi
                lump = 1 + (.13 * math.sin(2 * an + s["seed"]) + .09 * math.sin(3 * an + 2 * s["seed"])) * min(1, q * 1.5)
                x, y = math.cos(an) * q * big * .88 * lump, math.sin(an) * q * big * 1.18 * lump
                x = min(max(x, -r0 * .96), r0 * .96)
                X = center + T * y + side * r0 * math.sin(x / r0) + d * r0 * math.cos(x / r0)
                out = norm(side * math.sin(x / r0) + d * math.cos(x / r0))
                g_ = np.exp(-((near - X) ** 2).sum(1) / .013 ** 2) + 1e-9         # how far the bark stands out here
                h0 = (g_ * ((near - X) @ out)).sum() / g_.sum()
                V.append(X + out * (h0 + h + .0007 * math.sin(3 * an + s["seed"])))
                f = min(q, 1.06) * .47
                U.append((lo + (hi - lo) * (.5 + f * math.cos(an)), 1 - (slot + .5 + f * math.sin(an)) / (2 * CUTS)))
        F = [(0, 1 + m, 1 + (m + 1) % n) for m in range(n)]
        for i in range(len(rings) - 2):
            p, q = 1 + i * n, 1 + (i + 1) * n
            F += [f for m in range(n) for f in ((p + m, q + m, q + (m + 1) % n), (p + m, q + (m + 1) % n, p + (m + 1) % n))]
        V, F = np.array(V), np.array(F)
        N = np.zeros_like(V)
        fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
        if fn.sum(0) @ d < 0:
            F, fn = F[:, ::-1], -fn
        for i in range(3):
            np.add.at(N, F[:, i], fn)
        z = np.full(len(V), (center[2] / top) ** 2)
        w.add(V, norm(N), U, np.ones((len(V), 4)), np.stack([z, 0 * z, 0 * z, 0 * z], 1), F)
        total += len(F)
    return total


def onto(p, P, R):
    a, d = P[:-1], P[1:] - P[:-1]
    s = np.clip(((p - a) * d).sum(1) / np.maximum((d * d).sum(1), 1e-12), 0, .97)
    X = a + s[:, None] * d
    return X[np.linalg.norm(X - p, axis=1).argmin()]


def leaves(t, k, q, rng, top, far, runs, limb_of, phase, drawn):
    sheet = json.load(open(os.path.join(HERE, "textures", q["kind"] + "_leaf.json")))
    polys = sheet["cells"]
    I = np.flatnonzero(t["leaf"])
    n = len(I)
    lit = norm(np.array(q["light"], float))
    chain = np.zeros(len(t["pos"]), int)
    for c, (run, up) in enumerate(runs):
        chain[run[1 if c else 0:]] = c
    # place of each leaf on its shoot: 0 at its foot, 1 at its end
    at, size = np.zeros(len(t["pos"])), np.ones(len(t["pos"]))
    for i in I:
        p = t["up"][i]
        at[i] = at[p] + 1 if t["born"][p] == t["year"] and t["dir"][p] @ t["dir"][i] > .8 else 1
    last = at.copy()
    for i in I[::-1]:
        p = t["up"][i]
        if at[p] == at[i] - 1 and at[i] > 1:
            last[p] = max(last[p], last[i])
    f = at[I] / last[I]
    e, pl, h = t["dir"][I], t["plane"][I], t["hand"][I][:, None]
    N0 = np.cross(e, pl)
    N0 *= np.where(N0 @ lit < 0, -1, 1)[:, None]
    a = np.radians(k["leaf_angle"] + 9 * rng.normal(size=n) - 16 * (f > .99))
    Y = np.cos(a)[:, None] * e + np.sin(a)[:, None] * pl * h
    face = norm(N0 + .55 * lit + .30 * rng.normal(size=(n, 3)))         # blades turn their face to the light, none quite alike
    Y = norm(Y - .18 * np.array((0, 0, 1)) * rng.uniform(.2, 1.8, n)[:, None])
    Z = norm(face - Y * (face * Y).sum(1, keepdims=True))
    X = np.cross(Y, Z)
    long = k["leaf_long"] * (.52 + .62 * np.sin(np.pi * np.clip(.12 + .66 * f, 0, 1))) * rng.uniform(.84, 1.14, n) * np.where(last[I] > 9, 1.05, .97)
    young = (f > .93) & (last[I] > 5)
    long = np.where(young, long * .72, long)
    pick = rng.choice(8, n, p=(.255, .245, .185, .175, 0, .085, .050, .005))
    sick = (rng.random(len(runs)) < .012)[chain[I]] & (rng.random(n) < .5)           # a shoot that is failing turns as a whole
    pick = np.where(sick, 7, pick)
    pick = np.where(young & (rng.random(n) < .85), 4, pick)
    scale = long / (sheet["tip"] - sheet["stem"])
    fold = np.radians(rng.normal(17, 7, n))                            # the two halves stand up from the midrib
    curl = rng.normal(.20, .13, n)                                     # and the tip bends down
    wave = rng.normal(0, .05, (n, 2, 2))
    V, UV, C, W = (np.zeros((n, 11, m)) for m in (3, 2, 4, 4))
    px = [[p["foot"], p["left"][0], 0, p["right"][0], sum(p["left"]) / 2, 0, sum(p["right"]) / 2, p["left"][1], 0, p["right"][1], p["tip"]] for p in polys]
    py = [[p["y"][0], *[p["y"][1]] * 3, *[(p["y"][1] + p["y"][2]) / 2] * 3, *[p["y"][2]] * 3, p["y"][3]] for p in polys]
    px, py = np.array(px)[pick], np.array(py)[pick]
    x = px * .5                                                        # cells are half as wide as they are high
    y = py - .012                                                      # the foot of its stem lies at the twig
    lift = np.abs(x) * np.sin(fold)[:, None]
    lift[:, [1, 3]] += wave[:, 0] * .5
    lift[:, [4, 6]] += wave.mean(1) * .5
    lift[:, [7, 9]] += wave[:, 1] * .5
    lift -= curl[:, None] * np.clip(y - .15, 0, 1) ** 2
    yy = y - .35 * curl[:, None] ** 2 * y ** 3
    O = np.array([onto(t["pos"][i], *drawn[chain[i]]) for i in I])         # on the twig as it is drawn
    O += norm(Y - e * (Y * e).sum(1, keepdims=True)) * np.minimum(t["r"][I], .002)[:, None] * .6
    V = O[:, None] + scale[:, None, None] * (x * np.cos(fold)[:, None])[..., None] * X[:, None] + scale[:, None, None] * (yy[..., None] * Y[:, None] + lift[..., None] * Z[:, None])
    UV = np.stack([(pick[:, None] % 4 + .5 + px) / 4, (pick[:, None] // 4 + 1 - py) / 2], -1)
    F = np.array([(0, 2, 1), (0, 3, 2), (1, 2, 5), (1, 5, 4), (2, 3, 6), (2, 6, 5), (4, 5, 8), (4, 8, 7), (5, 6, 9), (5, 9, 8), (7, 8, 10), (8, 9, 10)])
    fn = np.cross(V[:, F[:, 1]] - V[:, F[:, 0]], V[:, F[:, 2]] - V[:, F[:, 0]])
    N = np.zeros_like(V)
    for i in range(3):
        for j, fc in enumerate(F):
            N[:, fc[i]] += fn[:, j]
    N = norm(N)
    if (N[:, 2] * Z).sum() < 0:
        F, N = F[:, ::-1], -N
    # leaves in the light are smaller, paler and yellower; in the shade darker and toward blue. Each shoot has its own tint, and each leaf a little of its own
    lit_ = np.clip((t["lit"][I] - .10) / .55 + .16 * rng.normal(size=n), 0, 1)[:, None]
    shoot = rng.normal(size=(len(runs), 2))[chain[I]]
    tone = (1 + .09 * shoot[:, 0] + .10 * rng.normal(size=n))[:, None]
    hue = (.6 * shoot[:, 1] + .6 * rng.normal(size=n))[:, None]
    col = tone * (np.array((.60, .72, .78)) * (1 - lit_) + np.array((.97, .93, .78)) * lit_) * (1 + hue * np.array((.10, .015, -.13)))
    col = np.clip(col, .35, 1)
    C[..., :3], C[..., 3] = col[:, None], 1
    W[..., 0] = np.clip(V[..., 2] / top, 0, 1) ** 2
    W[..., 1] = (np.clip(far[I] / 2.5, 0, 1) ** 1.5)[:, None]
    W[..., 2] = np.array([phase[limb_of[c]] for c in chain[I]])[:, None]
    W[..., 3] = np.array((0, .45, .3, .45, .65, .5, .65, .85, .7, .85, 1))
    G = np.array([(0, 2, 1), (0, 3, 2), (1, 2, 7), (2, 9, 7), (2, 3, 9), (7, 9, 10)])     # half the triangles for a leaf that nobody can hold
    G = G if F[0][1] == 2 else G[:, ::-1]
    held = O[:, 2] < 2.5
    at_ = np.arange(n)[:, None, None] * 11
    F = np.concatenate([(F[None] + at_[held]).reshape(-1, 3), (G[None] + at_[~held]).reshape(-1, 3)])
    return [V.reshape(-1, 3), N.reshape(-1, 3), UV.reshape(-1, 2), C.reshape(-1, 4), W.reshape(-1, 4), F]


def tangents(V, N, U, F):
    """Tangents for the normal maps, as MikkTSpace weighs them closely enough for smooth stems and single leaves."""
    d1, d2 = V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]
    a, b = U[F[:, 1]] - U[F[:, 0]], U[F[:, 2]] - U[F[:, 0]]
    det = a[:, 0] * b[:, 1] - b[:, 0] * a[:, 1]
    ok = np.abs(det) > 1e-14
    s = np.where(ok, np.sign(det), 0)[:, None]
    T, B = np.zeros_like(V), np.zeros_like(V)
    for i in range(3):
        np.add.at(T, F[:, i], (d1 * b[:, 1:] - d2 * a[:, 1:]) * s)
        np.add.at(B, F[:, i], -(d2 * a[:, :1] - d1 * b[:, :1]) * s)     # v runs down in a picture
    T = T - N * (T * N).sum(1, keepdims=True)
    bad = np.linalg.norm(T, axis=1) < 1e-12
    T[bad] = np.cross(N[bad], (.3, .5, .81))
    T = norm(T)
    return np.c_[T, np.where((np.cross(N, T) * B).sum(1) < 0, -1, 1)]


class Glb:
    def __init__(s):
        s.j = dict(asset=dict(version="2.0", generator="space-game-assets plants"), scene=0, scenes=[dict(nodes=[0])], nodes=[], meshes=[], materials=[], accessors=[], bufferViews=[],
                   images=[], textures=[], samplers=[dict(magFilter=9729, minFilter=9987, wrapS=10497, wrapT=10497)])
        s.b = b""

    def view(s, raw, target=None):
        s.b += b"\0" * (-len(s.b) % 4)
        s.j["bufferViews"].append(dict(buffer=0, byteOffset=len(s.b), byteLength=len(raw), **({"target": target} if target else {})))
        s.b += raw
        return len(s.j["bufferViews"]) - 1

    def array(s, a, kind, target=34962, box=False, norm_=False):
        comp = {"f": 5126, "u": {1: 5121, 2: 5123, 4: 5125}.get(a.dtype.itemsize)}[a.dtype.kind]
        q = dict(bufferView=s.view(a.tobytes(), target), componentType=comp, count=len(a), type=kind)
        if norm_:
            q["normalized"] = True
        if box:
            q.update(min=a.min(0).tolist(), max=a.max(0).tolist())
        s.j["accessors"].append(q)
        return len(s.j["accessors"]) - 1

    def image(s, path):
        s.j["images"].append(dict(bufferView=s.view(open(path, "rb").read()), mimeType="image/png" if path.endswith("png") else "image/jpeg", name=os.path.splitext(os.path.basename(path))[0]))
        s.j["textures"].append(dict(sampler=0, source=len(s.j["images"]) - 1))
        return len(s.j["textures"]) - 1

    def mesh(s, name, V, N, U, C, W, F, material):
        T = tangents(V, N, U, F)
        y = lambda a: np.stack([a[:, 0], a[:, 2], -a[:, 1]], 1).astype(np.float32)     # z up becomes y up     # noqa: E731
        byte = lambda a: (np.clip(a, 0, 1) * 255 + .5).astype(np.uint8)     # noqa: E731
        at = dict(POSITION=s.array(y(V), "VEC3", box=True), NORMAL=s.array(y(N), "VEC3"), TANGENT=s.array(np.c_[y(T), T[:, 3]].astype(np.float32), "VEC4"),
                  TEXCOORD_0=s.array(U.astype(np.float32), "VEC2"), COLOR_0=s.array(byte(C), "VEC4", norm_=True), COLOR_1=s.array(byte(W), "VEC4", norm_=True))
        s.j["meshes"].append(dict(name=name, primitives=[dict(attributes=at, indices=s.array(F.astype(np.uint32).reshape(-1), "SCALAR", 34963), material=material)]))
        return len(s.j["meshes"]) - 1

    def write(s, path):
        s.b += b"\0" * (-len(s.b) % 4)
        s.j["buffers"] = [dict(byteLength=len(s.b))]
        t = json.dumps(s.j, separators=(",", ":")).encode()
        t += b" " * (-len(t) % 4)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(struct.pack("<III", 0x46546C67, 2, 28 + len(t) + len(s.b)) + struct.pack("<II", len(t), 0x4E4F534A) + t + struct.pack("<II", len(s.b), 0x004E4942) + s.b)


def clean(V, N, U, C, W, F):
    """Drops triangles without area."""
    a = np.linalg.norm(np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]), axis=1)
    F = F[a > 1e-11]
    used, F = np.unique(F, return_inverse=True)
    return V[used], N[used], U[used], C[used], W[used], F.reshape(-1, 3)


def stem_hull(line, a, b):
    """Collision for a stretch of the stem: an eight-sided prism between two heights."""
    P, R = line[0], line[1]
    V = []
    for z, grow_ in ((a, 1.25 if a < 0 else 1.06), (b, 1.06)):
        i = np.argmin(np.abs(P[:, 2] - z))
        V += [(P[i, 0] + math.cos(t) * R[i] * grow_, P[i, 1] + math.sin(t) * R[i] * grow_, z) for t in np.arange(8) / 8 * 2 * math.pi]
    F = [(0, i + 1, i) for i in range(1, 7)] + [(8, 8 + i, 9 + i) for i in range(1, 7)] + [f for i in range(8) for f in ((i, (i + 1) % 8, 8 + (i + 1) % 8), (i, 8 + (i + 1) % 8, 8 + i))]
    return np.array(V), np.array(F)


def materials(g, kind):
    """The two materials of a kind and the one of its collision, with every picture once."""
    k = kinds.KINDS[kind]
    tex = lambda n: dict(index=g.image(os.path.join(HERE, "textures", f"{kind}_{n}")))     # noqa: E731
    bark = dict(name=f"{k['name'].title()} bark", pbrMetallicRoughness=dict(baseColorTexture=tex("bark_color.jpg"), metallicFactor=0), normalTexture=tex("bark_normal.jpg"))
    o = tex("bark_orm.jpg")
    bark["pbrMetallicRoughness"]["metallicRoughnessTexture"], bark["occlusionTexture"] = o, o
    g.j["materials"] = [bark, leaf_material(g, kind), dict(name="Invisible helper", alphaMode="BLEND", pbrMetallicRoughness=dict(baseColorFactor=[1, .5, .1, 0], metallicFactor=0))]
    g.j["extensionsUsed"] = ["KHR_materials_specular", "KHR_materials_diffuse_transmission"]


def leaf_material(g, kind):
    k = kinds.KINDS[kind]
    tex = lambda n: dict(index=g.image(os.path.join(HERE, "textures", f"{kind}_{n}")))     # noqa: E731
    sheet = dict(name=f"{k['name'].title()} leaves", doubleSided=True, alphaMode="MASK", alphaCutoff=.5, pbrMetallicRoughness=dict(baseColorTexture=tex("leaf_color.png"), metallicFactor=0), normalTexture=tex("leaf_normal.jpg"))
    o = tex("leaf_orm.jpg")
    sheet["pbrMetallicRoughness"]["metallicRoughnessTexture"], sheet["occlusionTexture"] = o, o
    sheet["extensions"] = dict(KHR_materials_specular=dict(specularFactor=.6), KHR_materials_diffuse_transmission=dict(diffuseTransmissionFactor=THROUGH, diffuseTransmissionColorFactor=(np.array(k["leaf_color"]) * k["through"]).round(3).tolist()))
    back = (np.array(k["back_color"]) / np.array(k["leaf_color"])).round(3).tolist()
    sheet["extras"] = dict(through=THROUGH, through_color=list(k["through"]), back_color_factor=back, back_roughness=.78)
    return sheet


def write(kind, path):
    """One file for a kind: its shapes stand side by side, each a node of its own with its origin at its foot."""
    g, x = Glb(), 0.
    materials(g, kind)
    nodes = g.j["nodes"]
    nodes.append(dict(name=kind.title(), children=[]))
    for shape in (s for s, q in kinds.SHAPES.items() if q["kind"] == kind):
        t, wood, leaf, count, stem = build(shape)
        wood, leaf = clean(*wood), clean(*leaf)
        nodes[0]["children"].append(len(nodes))
        nodes.append(dict(name=shape, translation=[round(x, 2), 0, 0], children=[], extras=dict(kind=kind, age=t["year"], wind="COLOR_1: r stem, g branch, b time offset, a leaf")))
        me = nodes[-1]["children"]
        for part, a, mat in (("Wood", wood, 0), ("Leaves", leaf, 1)):
            me.append(len(nodes))
            nodes.append(dict(name=f"{shape}_{part}", mesh=g.mesh(f"{shape}_{part}", *a, mat)))
        for i, (a, b) in enumerate(((-.05, .9), (.9, 1.8)), 1):
            V, F = stem_hull(stem, a, b)
            y = np.stack([V[:, 0], V[:, 2], -V[:, 1]], 1).astype(np.float32)
            n = norm(y - y.mean(0)).astype(np.float32)
            name = f"Collision_{shape}_{i:02d}"
            g.j["meshes"].append(dict(name=name, primitives=[dict(attributes=dict(POSITION=g.array(y, "VEC3", box=True), NORMAL=g.array(n, "VEC3")), indices=g.array(F.astype(np.uint16).reshape(-1), "SCALAR", 34963), material=2)]))
            me.append(len(nodes))
            nodes.append(dict(name=name, mesh=len(g.j["meshes"]) - 1))
        V = np.r_[wood[0], leaf[0]]
        x += 6
        print(f"{shape}: {len(wood[5]) + len(leaf[5])} triangles; {len(V)} points; {int(t['leaf'].sum())} leaves; size {(V.max(0) - V.min(0)).round(2)} up to {V[:, 2].max():.2f}; stem at 1.3 m {2000 * float(np.interp(1.3, stem[0][:, 2], stem[1])):.0f} mm; "
              f"lowest leaf {leaf[0][:, 2].min():.2f}; {count}", flush=True)
    g.write(path)
    print(f"{path}: {os.path.getsize(path) / 1e6:.1f} MB")


if __name__ == "__main__":
    write(sys.argv[1], os.path.abspath(sys.argv[2]) if len(sys.argv) > 2 else os.path.join(HERE, sys.argv[1], sys.argv[1] + ".glb"))
