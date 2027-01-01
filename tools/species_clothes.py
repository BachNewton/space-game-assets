"""Sewn clothes for the peoples of species.py. tailor.py, drape.py and sew.py cut, hang and finish them on each body, as for the human officers; here they become what a people wears.

    python tools/species_clothes.py <name> <work folder> <out.glb> [from=fit|hang|build|move]      everything, one step after another

A people's row in species.py says it under "wears": the cut for tailor.py, cloths and colors, and "make", the name of a function below that turns the hung garment into that people's own.
A garment made here follows the same cloth as the one it lies on, so it bends with it: every point takes its bones and its folds from the cloth nearest to it.
"""
import json
import math
import os
import subprocess
import sys

import numpy as np
from scipy.spatial import cKDTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
unit = lambda v: v / (np.linalg.norm(v, axis=-1, keepdims=True) + 1e-12)
smooth = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((np.asarray(x, float) - a) / (b - a), 0, 1))
NEUTRAL = .62                                    # the gray that cloth.py paints


def fit(p, folder):
    """What tailor.py asks about a body: the same file that person.py writes for a human."""
    import species as sp
    b, w = p.base, p.spec["wears"]
    body = b.part == "body"
    used, F = np.unique(b.faces[body], return_inverse=True)
    raw = p.v
    shoe = w.get("shoes", "shoes03")
    SV, SF, SU = sp.fitted(os.path.join(sp.ASSETS, "clothes", shoe, shoe + ".mhclo"), raw)
    near = cKDTree(raw[used]).query(SV, 4)[1]
    J = np.array([p.J[n] for n in p.bones])
    os.makedirs(folder, exist_ok=True)
    np.savez(os.path.join(folder, "fit.npz"), cut=json.dumps(w["cut"]), bones=np.array(p.bones), joint_names=np.array(p.bones), joints=J, tails=J, body=raw[used], body_faces=F.reshape(-1, 4), body_weights=p.W[used],
             shoes=SV, shoes_faces=SF, shoes_uv=SU.reshape(-1, 2), shoes_weights=p.W[used][near].mean(1))
    print("FIT", len(used), "points,", len(p.bones), "bones")


class Cloth:
    """A finished garment of sew.py. Whatever is laid on it gets its bones and folds from `like`."""

    def __init__(self, folder, piece):
        s, c = np.load(os.path.join(folder, piece + "_shape.npz")), np.load(os.path.join(folder, piece + "_cut.npz"), allow_pickle=True)
        self.V, self.F, self.uv, self.W, self.kind = (s[k] for k in ("V", "F", "uv", "W", "kind"))
        self.names, self.moves, self.n = [str(x) for x in s["names"]], s["moves"], int(s["plain"])
        self.cut, self.plain = c, len(c["F"])
        self.idle = s["M_idle"]
        self.N = self.normals()
        self.tree = cKDTree(self.V[:self.n])

    def normals(self):
        N = np.zeros_like(self.V)
        d = np.cross(self.V[self.F[:, 2]] - self.V[self.F[:, 0]], self.V[self.F[:, 3]] - self.V[self.F[:, 1]])
        for k in range(4):
            np.add.at(N, self.F[:, k], d)
        return unit(N)

    def on(self, ids, r, c):
        """The place, its normal and the cloth's numbers at (row, column) of a grid of points, between the points too."""
        r, c = np.clip(r, 0, ids.shape[0] - 1.001), np.clip(c, 0, ids.shape[1] - 1.001)
        i, j = r.astype(int), c.astype(int)
        u, v = (r - i)[..., None], (c - j)[..., None]
        mix = lambda A: (A[ids[i, j]] * (1 - v) + A[ids[i, j + 1]] * v) * (1 - u) + (A[ids[i + 1, j]] * (1 - v) + A[ids[i + 1, j + 1]] * v) * u
        return mix(self.V), unit(mix(self.N))

    def carried(self, ids, r, c):
        """Bones and folds at (row, column) of a grid of points, exactly as the cloth there has them."""
        r, c = np.clip(r, 0, ids.shape[0] - 1.001).ravel(), np.clip(c, 0, ids.shape[1] - 1.001).ravel()
        i, j = r.astype(int), c.astype(int)
        u, v = (r - i)[:, None], (c - j)[:, None]
        mix = lambda A: (A[ids[i, j]] * (1 - v) + A[ids[i, j + 1]] * v) * (1 - u) + (A[ids[i + 1, j]] * (1 - v) + A[ids[i + 1, j + 1]] * v) * u
        return mix(self.W), {n: mix(q) for n, q in zip(self.names, self.moves)}

    def like(self, P, k=8, soft=.006):
        """Bones and folds of points that lie on the cloth."""
        d, i = self.tree.query(P, k)
        w = np.exp(-((d - d[:, :1]) / soft) ** 2)
        w = (w / w.sum(1, keepdims=True))[..., None]
        return (self.W[i] * w).sum(1), {n: (q[i] * w).sum(1) for n, q in zip(self.names, self.moves)}

    def surface(self, P, k=10, soft=.008):
        """The cloth under points near it: nearest place and normal, evened out."""
        d, i = self.tree.query(P, k)
        w = np.exp(-((d - d[:, :1]) / soft) ** 2)
        w = (w / w.sum(1, keepdims=True))[..., None]
        n = unit((self.N[i] * w).sum(1))
        q = (self.V[i] * w).sum(1)
        return P - n * ((P - q) * n).sum(1, keepdims=True), n


def grid_faces(n, m, close=False):
    g = np.arange(n * m).reshape(n, m)
    g = np.c_[g, g[:, :1]] if close else g
    return np.stack([g[:-1, :-1], g[:-1, 1:], g[1:, 1:], g[1:, :-1]], -1).reshape(-1, 4)


def grid_uv(a, b, close=False):
    """Texture coordinates of a grid: a runs along its rows (one value each), b across them."""
    U = np.stack(np.meshgrid(a, b, indexing="ij"), -1)
    return np.stack([U[:-1, :-1], U[:-1, 1:], U[1:, 1:], U[1:, :-1]], -2).reshape(-1, 4, 2)


def outward(V, F, uv, way):
    """The front is where `way` points."""
    n = np.cross(V[F[:, 2]] - V[F[:, 0]], V[F[:, 3]] - V[F[:, 1]])
    return (F[:, ::-1], uv[:, ::-1]) if (n * way[F[:, 0]]).sum() < 0 else (F, uv)


def evened(P, times=6):
    P = P.copy()
    for _ in range(times):
        P[1:-1] = (P[:-2] + 2 * P[1:-1] + P[2:]) / 4
    return P


def resampled(P, step):
    run = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    s = np.linspace(0, run[-1], int(run[-1] / step) + 2)
    return np.stack([np.interp(s, run, P[:, k]) for k in range(3)], 1), s


def band(c, path, inner, width, prof, lift, tile, ends=(1, 1)):
    """A strip of thick cloth along a path on the garment. inner: points on the side that its first edge looks to. width: one number per point of the path. prof: its cross section as (share of the width, height)."""
    go = unit(np.gradient(path, axis=0))
    _, n = c.surface(path)
    n = unit(evened(n, 12))
    side = unit(np.cross(go, n))
    side *= np.sign((side * (path - inner)).sum(1, keepdims=True))
    L = []
    for a, h in prof:
        q, m = c.surface(path + side * (a * width)[:, None], 14, .012)
        L.append(q + m * (h + lift)[:, None])
    L = np.stack(L, 1)
    for _ in range(3):
        L[1:-1] = (L[:-2] + 2 * L[1:-1] + L[2:]) / 4
    for e, on, flat in ((0, ends[0], 1), (-1, ends[1], -2)):       # an open end closes down to the cloth
        if on:
            L[e] = L[flat] * .2 + L[e] * .8 - n[e] * .5 * np.array([h for _, h in prof])[:, None]
    k, m = L.shape[:2]
    V = L.reshape(-1, 3)
    run = np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))] / tile
    across = np.r_[0, np.cumsum(np.linalg.norm(np.diff(L, axis=1), axis=2).mean(0))] / tile
    F, uv = outward(V, grid_faces(k, m), grid_uv(run, across)[..., ::-1], np.repeat(n, m, 0))
    return V, F, uv


def tube(path, r, tile=.02, k=7, ends=True):
    path = np.asarray(path, float)
    go = unit(np.gradient(path, axis=0))
    a = unit(np.cross(go, [.31, .17, .93]))
    b = np.cross(go, a)
    t = np.linspace(0, 2 * np.pi, k, endpoint=False)
    r = np.broadcast_to(r, len(path)).copy()
    if ends:
        r[[0, -1]] *= .25
    way = np.cos(t)[None, :, None] * a[:, None] + np.sin(t)[None, :, None] * b[:, None]
    V = (path[:, None] + way * r[:, None, None]).reshape(-1, 3)
    run = np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]
    F = grid_faces(len(path), k, True)
    uv = grid_uv(run / tile, np.linspace(0, 2 * np.pi * r.mean() / tile, k + 1))
    return (V, *outward(V, F, uv, way.reshape(-1, 3)))


def merged(parts):
    V, F, U, at = [], [], [], 0
    for v, f, u in parts:
        V.append(v), F.append(f + at), U.append(u)
        at += len(v)
    return np.concatenate(V), np.concatenate(F), np.concatenate(U)


def patch(c, ids, mid, half, lift, tile, n=37, turn=0.):
    """A mended place: a rounded piece of other cloth, and the stitches that hold it. mid, half: row and column on the grid `ids`."""
    a, b = np.meshgrid(np.linspace(-1, 1, n), np.linspace(-1, 1, n), indexing="ij")
    r = a * np.sqrt(1 - .30 * b ** 2), b * np.sqrt(1 - .30 * a ** 2)
    rows, cols = mid[0] + half[0] * (r[0] + turn * r[1]), mid[1] + half[1] * (r[1] - turn * r[0])
    P, N = c.on(ids, rows, cols)
    edge = np.maximum(np.abs(a), np.abs(b))
    V = (P + N * (lift + .0034 - .0040 * (edge > .99))[..., None]).reshape(-1, 3)
    ln = np.linalg.norm(np.diff(P, axis=0), axis=-1).sum(0).mean(), np.linalg.norm(np.diff(P, axis=1), axis=-1).sum(1).mean()
    F, uv = outward(V, grid_faces(n, n), grid_uv(np.linspace(0, ln[0], n) / tile, np.linspace(0, ln[1], n) / tile), N.reshape(-1, 3))
    hung = c.carried(ids, rows, cols)
    thread, count = [], 11
    rng = np.random.default_rng(int(mid[0]))
    for s in range(4):
        for t in np.linspace(-.9, .9, count) + rng.normal(0, .02, count):
            q = np.array([[t, -.90], [t + .03, -.99], [t + .05, -1.07]]) + rng.normal(0, .012, (3, 2))
            q = {0: q, 1: q * [1, -1], 2: q[:, ::-1], 3: q[:, ::-1] * [-1, 1]}[s]
            x, y = q[:, 0] * np.sqrt(1 - .30 * np.clip(q[:, 1], -1, 1) ** 2), q[:, 1] * np.sqrt(1 - .30 * np.clip(q[:, 0], -1, 1) ** 2)
            p_, n_ = c.on(ids, mid[0] + half[0] * (x + turn * y), mid[1] + half[1] * (y - turn * x))
            thread.append(tube(p_ + n_ * np.array([lift + .0034, lift + .0042, lift + .0004])[:, None], .00055, k=4))
    return (V, F, uv), merged(thread), hung


# ================================================================ pictures of their own

def striped(out, name, colors, size=1024, across=.12, stitch=(.0050, .0042)):
    """Knitting in stripes, a tile of `across` meters. colors: (linear color, how many rows) from bottom to top, repeated."""
    import torch
    from species import paint
    from species import D, srgb
    cols, rows = round(across / stitch[0]), round(across / stitch[1])
    y, x = torch.meshgrid(torch.arange(size, device=D) / size, torch.arange(size, device=D) / size, indexing="ij")
    g = torch.Generator(device=D).manual_seed(3)
    fuzz = torch.randn(size, size, device=D, generator=g)
    fuzz = paint.blur(fuzz[None, None], 1.2)[0, 0] * 3
    u = x * cols
    half = ((u % 1) - .5) * 2
    t = y * rows + .55 * half.abs()               # the two legs of a stitch make a V
    row = torch.floor(t) % rows
    leg = (half.abs() - .5) / .5
    h = (1 - leg ** 2).clamp(min=0) ** .5 * (1 - (2 * (t % 1) - 1).abs() ** 3).clamp(min=0) ** .5
    want = [c for c, k in colors for _ in range(k)]
    table = torch.tensor([want[i % len(want)] for i in range(rows)], device=D, dtype=torch.float32)
    c = table[row.long()].permute(2, 0, 1) * (.35 + .65 * h) * (1 + .10 * fuzz)
    paint.save(srgb(c.clamp(0, 1))[None], os.path.join(out, name + "_color.jpg"))
    paint.save(paint.normal_of((paint.blur(h[None, None], 1.5) * 5 + fuzz * .5), .5) * .5 + .5, os.path.join(out, name + "_normal.jpg"))


def collar_picture(out, source, color, pale, name="shirt_collar"):
    """The shirt's collar with the clean place where a badge was pinned for forty years: brighter, its edge soft, and two holes of the pin. The collar is a strip of .5 by .1 m on cloth.py's sheet."""
    import torch
    import torch.nn.functional as F
    from species import paint
    from sew import SHEET
    from species import D, lin, srgb
    k = SHEET["tunic"]
    size = (2048, 410)
    for part in ("color", "normal"):
        im = paint.load(os.path.join(source, f"tunic_{part}.jpg"))
        n = im.shape[-1]
        x0, x1, y0, y1 = (1.00 / k * n, 1.10 / k * n, (1 - 1.355 / k) * n, (1 - .850 / k) * n)
        q = F.interpolate(im[:, :, int(y0):int(y1), int(x0):int(x1)], size, mode="bicubic").clamp(0, 1)
        if part == "normal":
            paint.save(q, os.path.join(out, name + "_normal.jpg"))
            continue
        c = lin(q) * torch.tensor(color, device=D)[None, :, None, None] / NEUTRAL
        y, x = torch.meshgrid((torch.arange(size[0], device=D) + .5) / size[0] * .505, (torch.arange(size[1], device=D) + .5) / size[1] * .100, indexing="ij")
        a, b = (x - pale["at"][0]) / .0105, (y - pale["at"][1]) / .0125      # a lit window under a low roof, the sign of the watch
        d = torch.maximum(torch.maximum(a.abs(), (b.abs() - .1) / .9), (b.abs() + .8 * (a - .2)) / 1.25)
        on = ((1.04 - d) / .10).clamp(0, 1)[None, None]
        c = c * (1 - on) + on * c.mean((2, 3), keepdim=True) * 1.0 * (c / c.mean((2, 3), keepdim=True)) ** .5 * pale["much"]
        for s in (-1, 1):
            c = c * (1 - .8 * torch.exp(-(((x - pale["at"][0]) / .0005) ** 2 + ((y - pale["at"][1] - s * .006) / .0005) ** 2)))[None, None]
        paint.save(srgb(c.clamp(0, 1)), os.path.join(out, name + "_color.jpg"))


# ================================================================ what each people wears

def rest_of(c, skip, lift):
    """The garment without the faces in `skip`, raised by `lift` off the body."""
    from sew import COLLAR_ROWS  # noqa: F401
    V = c.V + c.N * lift
    return V, np.flatnonzero(~skip)


def watch_coat(c, w):
    """Hallin: a heavy wrapped coat, closed over the left with horn toggles, whose knitted lining is turned out as a broad shawl collar and cuffs; under it the collar and front of an old watch shirt."""
    from tailor import FRONT, NECK, SIDE, UP, LOW, SLEEVE
    d, lift = c.cut, .0050
    fr, bk, low, sc = d["id_front"], d["id_back"], d["id_low"], int(d["sc"])
    front = np.concatenate([low[::-1][:-1, :FRONT + 1], fr])
    top, z = len(front) - 1, c.V[front][:, FRONT // 2, 2]
    belt = float(np.argmin(np.abs(z - float(d["waist"]) - .03)))
    rows = np.linspace(top, 0, 220)
    s = np.clip((top - rows) / (top - belt), 0, 1)
    run = lambda a, b: a + (b - a) * (s + .16 * np.sin(np.pi * s))             # a slight belly, as a coat over a chest has
    left, right = run(FRONT - sc + .5, 22), run(sc - .5, FRONT - 20)
    at = np.full(len(c.V), -1.)
    row_of = np.full((len(c.V), 2), -1.)
    row_of[front.ravel()] = np.stack(np.meshgrid(np.arange(top + 1), np.arange(FRONT + 1), indexing="ij"), -1).reshape(-1, 2)
    mid = row_of[c.F].mean(1)
    plainf = np.arange(len(c.F)) < c.plain
    infront = plainf & (row_of[c.F][:, :, 0] >= 0).all(1)
    Lc, Rc = np.interp(mid[:, 0], rows[::-1], left[::-1]), np.interp(mid[:, 0], rows[::-1], right[::-1])
    open_ = infront & (mid[:, 1] < Lc - .5) & (mid[:, 1] > Rc + .5)            # between the two edges
    shirt = infront & (mid[:, 1] < Lc + 6) & (mid[:, 1] > Rc - 6) & (mid[:, 0] > belt - 2)
    collar0 = len(c.V) - 12 * (2 * (FRONT - 2 * sc) + 5)
    hem0 = collar0 - 4 * low.shape[1]
    first = c.F.min(1)
    iscollar, iscuff = first >= collar0, (c.F.max(1) >= c.n) & (c.F.max(1) < hem0)
    V = c.V + c.N * lift
    near = c.tree.query(c.V[c.n:])[1]
    V[c.n:] = c.V[c.n:] + c.N[near] * lift
    V[collar0:] = c.V[collar0:]
    full = {n: q for n, q in zip(c.names, c.moves)}
    N = c.N

    def piece(faces, V=V, uv=None):
        return dict(V=V, N=N, F=c.F[faces], uv=c.uv[faces] if uv is None else uv, W=c.W, moves=full)
    out = [("Coat", piece(~open_ & ~iscollar & ~iscuff)), ("Shirt", piece(shirt, c.V))]
    K = 1.44
    u = c.uv[iscollar] * K
    u = np.stack([(u[..., 0] - 1.0) / .10, (u[..., 1] - .850) / .505], -1)
    out.append(("ShirtCollar", piece(iscollar, c.V, u)))
    out.append(("Lining", piece(iscuff, uv=c.uv[iscuff] * K / .12)))

    def laid(name, V, F, uv, soft=.006, keep=None, hung=None):
        W, moves = hung or c.like(V, soft=soft)
        NN = np.zeros_like(V)
        q = np.cross(V[F[:, 2]] - V[F[:, 0]], V[F[:, 3]] - V[F[:, 1]])
        for a in range(4):
            np.add.at(NN, F[:, a], q)
        if keep is not None:
            k = keep(V)[F].any(1)
            F, uv = F[k], uv[k]
        out.append((name, dict(V=V, N=unit(NN), F=F, uv=uv, W=W, moves=moves)))
    # the shawl collar: one strip from the closing edge round the nape and down inside the other side, where the closing front hides its end
    strip = []
    prof = [(-.16, -.0015), (-.17, .0035), (-.10, .0075), (.10, .0095), (.40, .0090), (.70, .0080), (.80, .0060), (.83, .0030), (.82, -.0015)]
    for s, line, far in ((1, left, FRONT - sc), (-1, right, sc)):
        nape = np.linspace(FRONT / 2 + s * .5, far, 30)
        p0, n0 = c.on(bk, UP - 2.2 + 2.0 * smooth(.4, 1, np.linspace(0, 1, 30)), nape)
        use = rows > (0 if s > 0 else belt - 6)
        p1, n1 = c.on(front, rows[use], line[use])
        P = np.concatenate([p0, p1[1:]]) + np.concatenate([n0, n1[1:]]) * lift
        P, run_ = resampled(evened(P, 30), .006)
        zz = P[:, 2]
        low_ = smooth(float(d["waist"]) + .18, float(d["waist"]) + .02, zz) * smooth(.15, .25, run_)
        wide = .074 + .016 * np.sin(np.pi * np.clip(run_ / .55, 0, 1)) - .050 * low_
        mid_ = np.array([0, P[:, 1].min() - .05, 0]) * np.ones((len(P), 1))
        mid_[:, 2] = P[:, 2] + .2 * (1 - smooth(.10, .22, run_))                # at the nape the inner side is the neck's
        mid_[:, 0] = np.where(run_ > .2, -s * .30, 0)
        over = (.0005 if s < 0 else .0005 + .0095 * smooth(float(d["waist"]) + .36, float(d["waist"]) + .20, zz)) * np.ones(len(P))
        if s > 0:
            over = over * 1 - .006 * smooth(float(d["waist"]) - .01, float(d["waist"]) - .10, zz)
        strip.append((P, mid_, wide, over))
    P, mid_, wide, over = (np.concatenate([b[::-1], a]) for a, b in zip(*strip))
    P = evened(c.surface(P)[0], 6)

    def seen(V):                                 # what lies behind the closing front is left out
        r, k = row_of[c.tree.query(V)[1]].T
        return (r < 0) | (k < np.interp(r, rows[::-1], left[::-1]) + .3)
    n_ = len(strip[1][0])
    V, F, uv = band(c, P, mid_, wide, prof, lift + over, .12)
    inner = np.repeat(np.arange(len(P)) < n_, len(prof))
    laid("Lining", V, F, uv, soft=.010, keep=lambda V: ~inner | seen(V))
    # horn toggles on the closing edge, each with its loop of cord
    horn, cord = [], []
    for k in (0, 1, 2):
        r = belt - 3 - k * (belt - 9) / 2.4
        col = np.interp(r, rows[::-1], left[::-1])
        q, n = c.on(front, np.array([r, r]), np.array([col - 2.5, col + 9.]))
        a, b = q + n * (lift + np.array([.014, .006]))[:, None]
        go, nn = unit(b - a), n[0]
        t = np.linspace(-1, 1, 9)
        up = unit(np.cross(nn, go))
        horn.append(tube(a + up * (t * .021)[:, None] + nn * (.002 * (1 - t ** 2))[:, None], .0052 * np.sqrt(np.clip(1.04 - t ** 2, .05, 1)), .05, 10))
        x = np.linspace(0, 1, 14)[:, None]
        for e in (-1, 1):
            line_ = a + (b - a) * x + up * e * .0052 * np.sin(np.pi * np.clip(x, 0, 1) ** .6)
            base_, m_ = c.surface(line_)
            cord.append(tube(base_ + m_ * (lift + .0120 * (1 - x) + .0030), .0015, k=6))
        cord.append(tube(a + go * np.linspace(-.006, .006, 5)[:, None] + nn * .0052, .0017, k=6))
    laid("Horn", *merged(horn), soft=.02)
    laid("Cord", *merged(cord), soft=.02)
    # what forty winters have worn through
    sl = np.c_[d["id_sleeve_L"], d["id_sleeve_L"][:, :1]]
    for ids, mid_, half in ((sl, (.47 * SLEEVE, 1.55 * UP), (9, 7.5)), (front, (.40 * belt, 46), (7, 8))):
        a, b, hung = patch(c, ids, mid_, half, lift, K)
        laid("Patch", *a, hung=hung), laid("Cord", *b, soft=.003)
    return out


MAKE = dict(watch_coat=watch_coat)


def cord_grip(p, q, side="L", wood=(.20, .125, .065), cord=(.27, .22, .15)):
    """In place of a lost ring and little finger: a curved bar of wood against the stumps, wound with cord and tied round the palm. Yields (points, faces, UVs, bones, (name, color, roughness))."""
    J, u, s = p.J, p.scale, 1 if side == "L" else -1
    w, mid, ring, little, index = (J[n + side] for n in ("hand_", "middle_01_", "ring_01_", "little_01_", "index_01_"))
    ax = unit(mid - w)
    across = unit((little - index) - ax * ((little - index) @ ax))
    palm = np.cross(ax, across)
    palm *= np.sign(palm @ (J["thumb_02_" + side] - w)) or 1
    bone = np.zeros(len(p.bones))
    bone[p.bones.index("hand_" + side)] = 1
    thumb = [i for i, b in enumerate(p.bones) if b.startswith("thumb") and b.endswith(side)]
    mine = (q.P[:, 0] * s > 0) & (q.W[:, thumb].sum(1) < .25)
    H = q.P[mine]
    size = np.linalg.norm(mid - w)
    loops, t = [], np.linspace(0, 2 * np.pi, 49)
    for k, at in enumerate(np.linspace(.70, .86, 6)):
        c = w + ax * size * at
        near = H[np.abs((H - c) @ ax) < .004 * u]
        x, y = (near - c) @ across, (near - c) @ palm
        cx, cy = (x.max() + x.min()) / 2, (y.max() + y.min()) / 2
        way = np.stack([np.cos(t), np.sin(t)], 1)
        reach = (np.stack([x - cx, y - cy], 1) @ way.T).max(0)                  # the cord is drawn tight: it spans hollows
        r = np.array([min(reach[j] / (way[i] @ way[j]) for j in range(len(t)) if way[i] @ way[j] > .25) for i in range(len(t))])
        way_ = np.stack([x - cx, y - cy], 1)                                    # and sinks into the fur between
        far = np.linalg.norm(way_, axis=1)
        true = np.array([far[(way_ @ w_) > .94 * far].max(initial=0) for w_ in way])
        true = np.where(true > 0, true, r)
        r = .35 * r + .65 * np.minimum(r, (np.roll(true, 1) + true + np.roll(true, -1)) / 3)
        P = c + across * (cx + r * np.cos(t))[:, None] + palm * (cy + r * np.sin(t))[:, None]
        P += unit(P - c - across * cx - palm * cy) * .0011 + ax * (.0008 * np.sin(t * 2 + k))[:, None]
        loops.append(tube(P, .0014 * u, k=7, ends=False))
    a = (ring * .55 + little * .45) + ax * .012 * u + palm * .014 * u
    bend = np.linspace(0, 1, 30)
    turn = np.radians(118) * bend ** 1.3
    go = ax * np.cos(turn)[:, None] + palm * np.sin(turn)[:, None]
    path = a - ax * .030 * u + np.cumsum(go, 0) * .092 * u / 30
    path += across * (.004 * np.sin(np.pi * bend))[:, None]
    R = .0080 * u
    core = tube(path, R * np.sqrt(np.clip(1.02 - (2 * bend - 1) ** 10, .1, 1)), .04, 14)
    lo, hi, many = .30, .86, 20
    h = np.linspace(0, 1, many * 14 + 1)
    at = np.stack([np.interp(lo + (hi - lo) * h, bend, path[:, i]) for i in range(3)], 1)
    gg = unit(np.gradient(at, axis=0))
    nn = unit(np.cross(gg, across))
    ang = h * many * 2 * np.pi
    helix = at + (across * np.cos(ang)[:, None] + nn * np.sin(ang)[:, None]) * (R + .0007)
    wound = tube(helix, .0012 * u, k=5)
    for name, part, color, rough in (("Wood", core, wood, .38), ("Cord", merged([*loops, wound]), cord, .62)):
        V, F, uv = part
        yield V, F, uv, np.tile(bone, (len(V), 1)), (name, color, rough)


def shoes(p, folder, trousers):
    """MakeHuman's shoes on these feet, their tops inside the trouser legs."""
    d = np.load(os.path.join(folder, "fit.npz"), allow_pickle=True)
    P, F, W = d["shoes"].copy(), d["shoes_faces"], d["shoes_weights"]
    T = trousers.V[np.unique(trousers.F)]
    top = .088 * p.J["head"][2] / 1.681
    for s, t in ((1, "L"), (-1, "R")):
        a, b = p.J["foot_" + t], p.J["shin_" + t]
        mine = T[T[:, 0] * s > 0]
        for i in np.flatnonzero((P[:, 0] * s > 0) & (P[:, 2] > top)):
            c = a + (b - a) * (P[i, 2] - a[2]) / (b[2] - a[2])
            q = mine[np.abs(mine[:, 2] - P[i, 2] - .01) < .014]
            o = (P[i] - c) * [1, 1, 0]
            far = np.linalg.norm(o)
            if len(q) < 4 or far < 1e-5:
                continue
            r = q - c
            way = r[:, :2] @ (o[:2] / far) / (np.linalg.norm(r[:, :2], axis=1) + 1e-9)
            room = np.linalg.norm(r[way > .93][:, :2], axis=1).min(initial=9) - .007
            P[i] = c + o * (1 - (1 - min(1, max(.02, room / far))) * smooth(top, top + .016, P[i, 2]))
    keep = P[F][:, :, 2].min(1) < top + .05
    uv = d["shoes_uv"].reshape(-1, 4, 2)
    return P, F[keep], uv[keep], W


def dress(p, g, tmp, folder):
    """All clothes as meshes of the file g: coat or tunic, trousers and shoes."""
    import species as sp
    w = p.spec["wears"]
    cloth, legs = Cloth(folder, "tunic"), Cloth(folder, "trousers")
    here = lambda n: g.image(os.path.join(folder, "wardrobe", n))
    fac = lambda c: [min(1., q / NEUTRAL) for q in c]
    kit = {k: [here(f"{k}_{x}.jpg") for x in ("color", "normal", "orm")] for k in ("tunic", "trousers", "leather")}
    woven = lambda name, k, color, **more: g.material(name, *kit[k], factor=(*fac(color), 1), rough=1.0, **more)
    look = {}
    for name, m in w["cloths"].items():
        if "like" in m:
            look[name] = woven(name, m["like"], m["color"])
        elif "stripes" in m:
            striped(tmp, name.lower(), m["stripes"])
            look[name] = g.material(name, g.image(os.path.join(tmp, name.lower() + "_color.jpg")), g.image(os.path.join(tmp, name.lower() + "_normal.jpg")), rough=.93)
        elif "pale" in m:
            collar_picture(tmp, os.path.join(folder, "wardrobe"), m["color"], m["pale"])
            look[name] = g.material(name, g.image(os.path.join(tmp, "shirt_collar_color.jpg")), g.image(os.path.join(tmp, "shirt_collar_normal.jpg")), rough=.90)
        else:
            look[name] = g.material(name, factor=(*m["color"], 1), rough=m.get("rough", .6), metal=m.get("metal", 0))
    parts = MAKE[w["make"]](cloth, w)
    by = {}
    for name, q in parts:
        by.setdefault(name, []).append(q)
    prims = []
    for name, qs in by.items():
        at = np.cumsum([0] + [len(q["V"]) for q in qs])
        cat = lambda k: np.concatenate([q[k] for q in qs])
        moves = {n: np.concatenate([q["moves"][n] for q in qs]) for n in cloth.names}
        prims.append(g.prim(cat("V"), cat("N"), np.concatenate([q["F"] + a for q, a in zip(qs, at)]), cat("uv"), look[name], cat("W"), moves, 6e-4))
    g.j["meshes"].append(dict(name=w.get("name", "Coat"), primitives=prims, extras=dict(targetNames=cloth.names)))
    g.j["meshes"].append(dict(name="Trousers", primitives=[g.prim(legs.V, legs.N, legs.F, legs.uv, woven("Trousers", "trousers", w["trousers"]), legs.W, dict(zip(legs.names, legs.moves)))], extras=dict(targetNames=legs.names)))
    V, F, uv, W = shoes(p, folder, legs)
    g.j["meshes"].append(dict(name="Shoes", primitives=[g.prim(V, sp.normals_of(V, F), F, uv, woven("Leather", "leather", w["leather"]), W)]))


if __name__ == "__main__":
    if len(sys.argv) < 4:
        sys.exit(__doc__)
    who, folder, out = sys.argv[1], *(os.path.abspath(a) for a in sys.argv[2:4])
    start = next((a[5:] for a in sys.argv[4:] if a.startswith("from=")), "fit")
    import species as sp
    row = sp.PEOPLE[who]
    w, STEPS = row["wears"], ("fit", "hang", "build", "move")
    os.makedirs(folder, exist_ok=True)

    def run(name, *a, how="--python"):
        cmd = [sys.executable, *([os.path.join(HERE, "run_blender.py"), how] if how else []), os.path.join(HERE, name), *a]
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", env={**os.environ, "PYTHONUTF8": "1"})
        open(os.path.join(folder, name + ".txt"), "w", encoding="utf-8").write(r.stdout + r.stderr)
        if r.returncode:
            sys.exit(f"{name} {a[1:]} failed\n" + (r.stdout + r.stderr)[-2500:])
        print("done:", name, *[x for x in a if os.sep not in x and "/" not in x], flush=True)
    after = lambda step: STEPS.index(start) <= STEPS.index(step)
    if after("fit"):
        run("species.py", who, out, "fit=" + folder)
    if after("hang"):
        for piece in ("trousers", "tunic"):
            run("tailor.py", folder, piece, how=None)
            run("drape.py", folder, piece, how="--shape")
        for piece in ("trousers", "tunic"):
            run("sew.py", folder, piece, how=None)
            run("cloth.py", os.path.join(folder, "wardrobe"), piece, "cut=" + os.path.join(folder, piece + "_cut.npz"), "fabric=" + w["fabric"][piece], "plain=1")
        run("cloth.py", os.path.join(folder, "wardrobe"), "leather", "shoes=" + w.get("shoes", "shoes03"))
    bare = os.path.join(folder, "body.glb")
    if after("build"):
        run("species.py", who, bare, "clothes=" + folder, *(a for a in sys.argv[4:] if a == "fast"))
    import shutil
    shutil.copy(bare, out)
    if "still" not in sys.argv:
        settings = os.path.join(folder, "movement_settings.json")
        json.dump(row.get("moves", {}), open(settings, "w"))
        run("retarget.py", out, out, settings, "species=" + who.split("_")[0], how=None)
        run("folds.py", out, how=None)
    print("DRESSED", out)
