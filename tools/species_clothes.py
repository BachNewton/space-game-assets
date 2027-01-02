"""Sewn clothes for the peoples of species.py. tailor.py, drape.py and sew.py cut, hang and finish them on each body, as for the human officers; here they become what a people wears.

    python tools/species_clothes.py <name> <work folder> <out.glb> [from=fit|hang|build|move|clear|light]      everything, one step after another

A people's row in species.py says it under "wears": the cut for tailor.py, cloths and colors, and "make", the name of a function below that turns the hung garment into that people's own.
A garment made here follows the same cloth as the one it lies on, so it bends with it: every point takes its bones and its folds from the cloth nearest to it.
"""
import json
import math
import os
import subprocess
import sys

import numpy as np
from scipy.sparse import csr_matrix, diags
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


def uncreased(V, F, sharp=-.25, rounds=40):
    """The cloth without places where it folds back on itself within a few millimeters: there it would come through itself as soon as it bends. Around each such place it is drawn even, again and again, until the
    fold is round. Returns how far each point moves."""
    _, first, same = np.unique(np.round(V, 6), axis=0, return_index=True, return_inverse=True)
    same = same.ravel()
    T = same[F]
    n = len(first)
    e = np.stack([T, np.roll(T, -1, 1)], -1).reshape(-1, 2)
    f = np.repeat(np.arange(len(T)), 4)
    k = np.sort(e, 1) @ np.array([n, 1])
    o = np.argsort(k, kind="stable")
    hit = k[o[1:]] == k[o[:-1]]
    a, b, ends = f[o[1:][hit]], f[o[:-1][hit]], e[o[1:][hit]]
    both = np.concatenate([e, e[:, ::-1]])
    A = csr_matrix((np.ones(len(both)), (both[:, 0], both[:, 1])), (n, n))
    A.data[:] = 1
    A = diags(1 / np.maximum(np.asarray(A.sum(1)).ravel(), 1)) @ A
    lone = np.ones(n, bool)
    lone[ends.ravel()] = False
    P = V[first].copy()
    for _ in range(rounds):
        N = unit(np.cross(P[T[:, 2]] - P[T[:, 0]], P[T[:, 3]] - P[T[:, 1]]))
        bad = (N[a] * N[b]).sum(1) < sharp
        if not bad.any():
            break
        w = np.zeros(n)
        w[ends[bad].ravel()] = 1
        for _ in range(3):
            w = np.maximum(w, .75 * (A @ w > .01) * np.maximum(w, (A @ w)))
            w = np.maximum(w, np.minimum(1, 1.6 * (A @ w)))
        w[lone] = 0
        P += (A @ P - P) * (.6 * w)[:, None]
    return (P - V[first])[same], int(bad.sum())


class Cloth:
    """A finished garment of sew.py. Whatever is laid on it gets its bones and folds from `like`."""

    def __init__(self, folder, piece):
        s, c = np.load(os.path.join(folder, piece + "_shape.npz")), np.load(os.path.join(folder, piece + "_cut.npz"), allow_pickle=True)
        self.V, self.F, self.uv, self.W, self.kind = (s[k] for k in ("V", "F", "uv", "W", "kind"))
        self.names, self.moves, self.n = [str(x) for x in s["names"]], s["moves"], int(s["plain"])
        self.cut, self.plain, self.folder = c, len(c["F"]), folder
        self.idle = s["M_idle"]
        d, left = uncreased(self.V, self.F)
        full = [self.V + m for m in self.moves]
        self.V = self.V + d
        self.moves = np.array([q + (lambda r: r[0])(uncreased(q, self.F)) - self.V for q in full], dtype=self.moves.dtype)
        print("CREASES", piece, f"{(np.linalg.norm(d, axis=1) > 5e-4).sum()} points eased by up to {1000 * np.linalg.norm(d, axis=1).max():.1f} mm, {left} sharp edges left")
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


def wristlet(c, t, past=.052, back=-.004):
    """A knitted cuff that leads from the end of a wide sleeve in to the skin, and lies close round the wrist. Returns (points, faces, UVs in meters) and its bones and folds."""
    b = np.load(os.path.join(c.folder, "fit.npz"), allow_pickle=True)
    names = [str(x) for x in b["bones"]]
    J = {n: p for n, p in zip(names, b["joints"])}
    w, ax = J["hand_" + t], unit(J["hand_" + t] - J["forearm_" + t])
    mine = b["body_weights"][:, [names.index("hand_" + t), names.index("forearm_" + t)]].sum(1) > .6
    B, BW = b["body"][mine], b["body_weights"][mine]
    g = c.cut["id_sleeve_" + t]
    a1 = unit(np.cross(ax, [0, 1., .2]))
    a2 = np.cross(ax, a1)
    th = np.linspace(0, 2 * np.pi, 72, endpoint=False)
    flat = np.stack([np.cos(th), np.sin(th)], 1)

    def radius(P, at, wide):
        q = P - w
        q = q[np.abs(q @ ax - at) < wide]
        m = np.stack([q @ a1, q @ a2], 1)
        far = np.linalg.norm(m, axis=1)
        r = np.array([(far * ((m @ f) > .955 * far)).max(initial=0) for f in flat])
        r = np.interp(np.arange(72), np.flatnonzero(r > 0), r[r > 0], period=72)
        for _ in range(3):
            r = (np.roll(r, 1) + 2 * r + np.roll(r, -1)) / 4
        return r
    u = np.linspace(0, 1, 22)
    S = c.V[g[-30:]].reshape(-1, 3)
    L = []
    for x in u:
        at = -back + (back + past) * x
        wide = radius(S, min(at, ((S - w) @ ax).max() - .004), .009) - .0030
        tight = radius(B, at, .008) + .0062
        k = float(smooth(.0, .50, x))
        r = np.maximum(wide * (1 - k) + np.minimum(tight, wide) * k, tight * .97) + .0012 * np.sin(np.pi * 9 * x) * k
        L.append(w + ax * at + (flat[:, :1] * a1 + flat[:, 1:] * a2) * r[:, None])
    last, mid = L[-1], w + ax * past
    way = unit(last - mid)
    L += [last + ax * .0012 - way * .0012, last - way * .0034 + ax * .0004, last - way * .0046 - ax * .006]          # its edge is turned in
    V = np.stack(L).reshape(-1, 3)
    s = np.repeat(np.r_[u, 1, 1, 1], 72)[:, None]
    near = cKDTree(B).query(V, 6)[1]
    WW, moves = c.like(V, soft=.008)
    k = smooth(.05, .55, s)
    F, uv = outward(V, grid_faces(len(L), 72, True), grid_uv(np.arange(len(L)) * (.02 + back + past) / 21, np.linspace(0, .19, 73)), V - np.repeat(np.stack([q.mean(0) for q in L]), 72, 0))
    return V, F, uv[..., ::-1], WW * (1 - k) + BW[near].mean(1) * k, {n: m * (1 - k) for n, m in moves.items()}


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
    for t in "LR":
        V_, F_, uv_, W_, moves_ = wristlet(c, t)
        laid("Rib", V_, F_, uv_ / .12, hung=(W_, moves_))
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


class Bench:
    """A garment on the table: its faces by piece, row and column, and a list of what the finished dress is made of."""

    def __init__(self, c, lift):
        from tailor import FRONT, UP, LOW, SLEEVE
        d = c.cut
        self.c, self.lift, self.out, self.K = c, lift, [], 1.44
        closed = lambda g: np.c_[g, g[:, :1]]
        self.low, self.back = closed(d["id_low"]), d["id_back"]
        self.front = np.concatenate([self.low[::-1][:-1, :FRONT + 1], d["id_front"]])
        self.sleeve = {t: closed(d["id_sleeve_" + t]) for t in "LR"}
        self.top = len(self.front) - 1
        self.belt = float(np.argmin(np.abs(c.V[self.front][:, FRONT // 2, 2] - float(d["waist"]) - .03)))
        self.piece, self.r, self.q = np.full(len(c.F), "", object), np.full(len(c.F), -1.), np.full(len(c.F), -1.)
        key = {tuple(k): i for i, k in enumerate(np.sort(c.F[:c.plain], 1).tolist())}
        grids = {"front": (d["id_front"], LOW), "back": (self.back, LOW), "low": (self.low[::-1], 0), "sleeve_L": (self.sleeve["L"], 0), "sleeve_R": (self.sleeve["R"], 0)}
        self.at = {}                                                          # row and column of every point, for quilting
        for name, (g, r0) in grids.items():
            quad = np.sort(np.stack([g[:-1, :-1], g[:-1, 1:], g[1:, 1:], g[1:, :-1]], -1), -1)
            for i in range(quad.shape[0]):
                for j in range(quad.shape[1]):
                    f = key.get(tuple(quad[i, j].tolist()))
                    if f is not None:
                        self.piece[f], self.r[f], self.q[f] = name, i + r0 + .5, j + .5
            ij = np.stack(np.meshgrid(np.arange(g.shape[0]) + r0, np.arange(g.shape[1]), indexing="ij"), -1)
            self.at[name] = (g, ij[..., 0], ij[..., 1])
        # columns of the front: 0 at his right armhole, 64 at his left; the back counts the same way
        on = self.piece == "low"
        self.side = np.where(on & (self.q > 84) & (self.q < 148), "back", np.where(on & (self.q < 64), "front", np.where(on, "under", self.piece)))
        self.col = np.where(on & (self.side == "back"), 148 - self.q, self.q)
        first, last = c.F.min(1), c.F.max(1)
        self.collar0 = len(c.V) - 12 * (2 * (FRONT - 2 * int(d["sc"])) + 5)
        hem0 = self.collar0 - 4 * d["id_low"].shape[1]
        self.iscollar, self.iscuff = first >= self.collar0, (last >= c.n) & (last < hem0)
        self.ishem = (last >= hem0) & (first < self.collar0) & (last >= c.n)
        self.full = dict(zip(c.names, c.moves))

    def row(self, s):
        """Row of the front at s: 0 at the neck, 1 at the belt, 2 at the hem."""
        s = np.asarray(s, float)
        return np.where(s < 1, self.top - (self.top - self.belt) * s, self.belt * (2 - s))

    def faces(self, name, on, V, N, uv=None, W=None):
        f = np.flatnonzero(on)
        if len(f):
            self.out.append((name, dict(V=V, N=N, F=self.c.F[f], uv=self.c.uv[f] if uv is None else uv[f], W=self.c.W, moves=self.full)))

    def lay(self, name, V, F, uv, soft=.008, keep=None):
        W, moves = self.c.like(V, soft=soft)
        NN = np.zeros_like(V)
        q = np.cross(V[F[:, 2]] - V[F[:, 0]], V[F[:, 3]] - V[F[:, 1]])
        for a in range(4):
            np.add.at(NN, F[:, a], q)
        if keep is not None:
            k = keep(V)[F].all(1)
            F, uv = F[k], uv[k]
        self.out.append((name, dict(V=V, N=unit(NN), F=F, uv=uv, W=W, moves=moves)))

    def line(self, pts, a=0., b=2., n=260):
        """A path on the front through (s, column), from s = a to b."""
        s = np.linspace(a, b, n)
        P, _ = self.c.on(self.front, self.row(s), np.interp(s, *np.array(pts, float).T))
        P = resampled(evened(P, 12), .006)[0]
        return self.c.surface(P)[0]

    def hem_band(self, name, P, inner, wide, high=.0030, more=0., ends=(0, 0), ripples=0):
        """A flat band that goes down to the body at both edges, so that it also covers the edges of cloth that end under it."""
        deep = self.lift + more + .002
        prof = [(-.5, -deep), (-.5, high * .5), (-.44, high), *[(x, high + ripples * .0022 * np.sin(x * ripples * 2 * np.pi)) for x in np.linspace(-.36, .36, 3 if not ripples else 6 * ripples)], (.44, high), (.5, high * .5), (.5, -deep)]
        V, F, uv = band(self.c, P, inner, np.broadcast_to(wide, len(P)).copy(), prof, np.full(len(P), self.lift + more), self.K, ends)
        self.lay(name, V, F, uv, soft=.010)


def thin_out(path):
    """Takes single triangles out of strands where they lie so close to skin or cloth that the two would flicker. Of a hundred thousand a dozen go, and no strand ends by it."""
    import zfight
    for _ in range(4):
        j, T, W, R, *_ = zfight.look(path)
        soft_ = {i for i, m in enumerate(j["materials"]) if m["name"] in ("Fur", "Hair", "Brows", "Lashes")}
        gone = {}
        for a in R[:, :2].astype(int).ravel():
            if W[a, 4] in soft_:
                gone.setdefault((W[a, 1], W[a, 2]), set()).add(int(W[a, 3]))
        if not gone:
            return
        j, blob = zfight.load(path)
        blob = bytearray(blob)
        for (mesh, k), rows in gone.items():
            i = j["meshes"][mesh]["primitives"][k]["indices"]
            a = j["accessors"][i]
            if sum(p.get("indices") == i for m in j["meshes"] for p in m["primitives"]) > 1:
                continue
            f = np.delete(zfight.values(j, blob, i).reshape(-1, 3), sorted(rows), 0)
            data = f.astype({5125: "<u4", 5123: "<u2", 5121: "u1"}[a["componentType"]]).tobytes()
            at = j["bufferViews"][a["bufferView"]].get("byteOffset", 0) + a.get("byteOffset", 0)
            blob[at:at + len(data)] = data
            a["count"] = f.size
        zfight.save(path, j, blob)


def called(path, old, new):
    """Gives a mesh of a finished file another name."""
    import zfight
    j, blob = zfight.load(path)
    for m in j["meshes"]:
        m["name"] = new if m["name"] == old else m["name"]
    zfight.save(path, j, bytearray(blob))


def cut_coat(c, w):
    """A garment put together as the row "plan" says:
    vest     the sleeves are the shirt's                          half      columns of the front and back in another cloth: (name, from, to)
    yoke     (name, rows below the shoulder) in another cloth     sleeves   {"L": name} a sleeve from another garment
    quilt    (rows or columns between seams, height, "rows" | "cols" | "slant")
    open     [(s, left column, right column), ...] a front that crosses over a shirt; close: [(s, column), ...] the edge of a closed one
    trim     (name, width) of the band along the edge            buttons   dict(name, at=[s...], off=columns, kind="disc" | "toggle" | "bar")
    sash     dict(name, wide, knot=column or None, tails=rows)   scarf     dict(name, thick, turns, tail=column or None)
    cuffs    name of the cuffs' cloth                            rings     (name, rows...) bands on the left sleeve
    bound    (name, first row, last row) lower sleeves wound with cloth  piping  name of the cord along joined cloths"""
    from tailor import FRONT, UP, LOW, SLEEVE
    k = w["plan"]
    vest, quilt = k.get("vest"), k.get("quilt")
    L = .0045
    b = Bench(c, L + (.5 * quilt[1] if quilt else 0))
    sl = np.array([str(p).startswith("sleeve") for p in b.piece])
    # the cloth itself, puffed up between the seams of its quilting
    up = np.full(len(c.V), L)
    if quilt:
        every, high, way = quilt
        for name, (g, r, q) in b.at.items():
            if vest and name.startswith("sleeve"):
                continue
            x = {"rows": r, "cols": q if not name.startswith("sleeve") else q * 1.0, "slant": r + .8 * np.abs(q - 32 if name in ("front", "back") else (q % 84) - 32)}[way]
            up[g] = L + high * np.abs(np.sin(np.pi * x / every)) ** .6
    near = c.tree.query(c.V[c.n:])[1]
    up[c.n:] = L
    if quilt and "close" in k:                                                # flat under the band along the edge
        ss, xs = np.array(k["close"], float).T
        order = np.argsort(b.row(ss))
        for g, r_, q in (b.at["front"], b.at["low"]):
            off = np.abs(q - np.interp(r_, b.row(ss)[order], xs[order]))
            up[g] = L + (up[g] - L) * smooth(2.5, 6, off)
    N0 = c.N
    V = c.V + N0 * up[:, None]
    V[c.n:] = c.V[c.n:] + N0[near] * L
    V = V + uncreased(V, c.F)[0]                                              # a thicker cloth closes the folds of the one that was hung
    c.moves = np.array([V + m + uncreased(V + m, c.F)[0] - V for m in c.moves], dtype=c.moves.dtype)
    b.full = dict(zip(c.names, c.moves))
    c.outer = V
    N = np.zeros_like(V)
    d = np.cross(V[c.F[:, 2]] - V[c.F[:, 0]], V[c.F[:, 3]] - V[c.F[:, 1]])
    for a in range(4):
        np.add.at(N, c.F[:, a], d)
    N = unit(N)
    plain = np.arange(len(c.F)) < c.plain
    gone = np.zeros(len(c.F), bool)
    infront = plain & (b.side == "front")
    if "open" in k:
        s, l, r = np.array(k["open"], float).T
        order = np.argsort(b.row(s))
        Lc, Rc = (np.interp(b.r, b.row(s)[order], x[order]) for x in (l, r))
        gone = infront & (b.q < Lc - .5) & (b.q > Rc + .5)
        b.faces("Shirt", infront & (b.q < Lc + 7) & (b.q > Rc - 7) & (b.r > b.belt - 2), c.V, N0)
    shirt = sl & bool(vest)
    b.faces("Shirt", shirt, c.V, N0)
    names = np.full(len(c.F), "Coat", object)
    for name, lo, hi in k.get("half", []):
        names[(b.side == "front") & (b.col > lo) & (b.col < hi) | (b.side == "back") & (b.col > lo) & (b.col < hi) | (b.side == "under") & ((b.q < 84) & (hi > 63) | (b.q > 147) & (lo < 1))] = name
    for name, lo, hi, s0, s1 in k.get("panel", []):
        names[(b.side == "front") & (b.col > lo) & (b.col < hi) & (b.r < b.row(s0)) & (b.r > b.row(s1))] = name
    for t, name in k.get("sleeves", {}).items():
        names[b.piece == "sleeve_" + t] = name
    if "yoke" in k:
        name, deep, cap = k["yoke"]
        names[np.isin(b.side, ("front", "back")) & (b.r > LOW + UP - deep)] = name
        names[sl & (b.r < cap) & (b.q < 2 * UP)] = name
    rest = plain & ~gone & ~shirt
    for name in dict.fromkeys(names[rest]):
        b.faces(name, rest & (names == name), V, N)
    b.faces("Coat", b.ishem, V, N)
    b.faces(k.get("cuffs", "Shirt" if vest else "Coat"), b.iscuff, c.V if vest else V, N0 if vest else N)
    inner = vest or "open" in k
    b.faces(k.get("collar", "Shirt" if inner else "Coat"), b.iscollar, c.V, N0)
    # edges
    trim, wide = k.get("trim", ("Coat", .022))
    center = lambda P, s: np.c_[np.full(len(P), -s * .5), P[:, 1:]]
    if "open" in k:
        sc = int(c.cut["sc"])
        arms = []
        for sgn, x, far in ((1, l, FRONT - sc), (-1, r, sc)):
            nape = np.linspace(FRONT / 2 + sgn * .5, far, 30)
            p0, _ = c.on(b.back, UP - 1.6 + 1.5 * smooth(.4, 1, np.linspace(0, 1, 30)), nape)
            ss = np.linspace(0, 2 if sgn > 0 else 1.04, 240)
            p1, _ = c.on(b.front, b.row(ss), np.interp(ss, s, x))
            arms.append(resampled(evened(np.concatenate([p0, p1[1:]]), 24), .006)[0])
        a, z = arms
        cross = np.interp(a[:, 2], z[::-1, 2], z[::-1, 0])
        b.hem_band(trim, c.surface(z[6:])[0], z[6:] + [0, 0, 0] + np.c_[np.ones(len(z) - 6) * .5, np.zeros((len(z) - 6, 2))], wide)
        both = evened(c.surface(np.concatenate([z[:7][::-1], a[1:]]))[0], 6)
        b.hem_band(trim, both, both + np.array([-.5, 0, 0]), wide, more=.0036)
        edge = [(si, li) for si, li in zip(s, l)]
    elif "close" in k:
        edge = k["close"]
        P = b.line(edge)
        b.hem_band(trim, P, center(P, 1), wide)
    if vest:                                                                   # bound armholes
        for t in "LR":
            g = b.sleeve[t]
            P, _ = c.on(g, np.full(200, .8), np.linspace(0, g.shape[1] - 1.01, 200))
            P = resampled(np.concatenate([P, P[:6]]), .005)[0]
            far = P + np.array([.5 if t == "L" else -.5, 0, 0])
            b.hem_band(trim, P, far, .024, high=.0035, more=.5 * quilt[1] if quilt else 0)
    if "piping" in k:
        lines = []
        if "yoke" in k:
            for g, n_ in ((b.front, FRONT), (b.back, FRONT)):
                r0 = np.full(150, (LOW + UP if g is b.front else UP) - k["yoke"][1])
                lines.append(c.on(g, r0, np.linspace(.3, n_ - .3, 150)))
        for name, lo, hi, *_ in k.get("half", []):
            for x in (lo, hi):
                if 1 < x < FRONT - 1:
                    for s0, s1 in ((0, 2),):
                        lines.append(c.on(b.front, b.row(np.linspace(s0, s1, 200)), np.full(200, x)))
                        lw = b.low[::-1]
                        lines.append(c.on(lw, np.linspace(.2, LOW - .2, 160), np.full(160, 148. - x)))
                        lines.append(c.on(b.back, np.linspace(0, UP - .5, 50), np.full(50, float(x))))
        for name, lo, hi, s0, s1 in k.get("panel", []):
            lines += [c.on(b.front, b.row(np.linspace(s0, s1, 160)), np.full(160, x)) for x in (lo, hi) if 1 < x < FRONT - 1]
            lines += [c.on(b.front, np.full(120, float(b.row(x))), np.linspace(max(lo, .2), min(hi, FRONT - .2), 120)) for x in (s0, s1) if x < 1.97]
        for t in k.get("sleeves", {}):
            g = b.sleeve[t]
            lines.append(c.on(g, np.full(180, .6), np.linspace(0, g.shape[1] - 1.01, 180)))
        thread = []
        for P, n in lines:                                                    # big stitches across the join
            go = unit(np.gradient(P, axis=0))
            run = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
            rng = np.random.default_rng(4)
            for x in np.arange(.004, run[-1] - .004, .0095):
                i = int(np.searchsorted(run, x))
                i = min(i, len(P) - 1)
                a = np.cross(n[i], go[i]) * (.0042 + rng.normal(0, .0005)) + go[i] * rng.normal(.0012, .0006)
                h = b.lift + np.array([-.001, .0012, .0012, -.001])
                thread.append(tube(P[i] + a * np.array([-1, -.7, .7, 1])[:, None] + n[i] * h[:, None], .0008, k=4))
        b.lay(k["piping"], *merged(thread), soft=.003)
    if "buttons" in k:
        q = k["buttons"]
        out = []
        for s_ in q["at"]:
            col = np.interp(s_, *np.array(edge, float).T) + q.get("off", 0)
            P, n = c.on(b.front, np.array([b.row(s_)] * 2, float), np.array([col - 1.2, col + 1.2]))
            m, nn, go = P.mean(0), unit(n.mean(0)), unit(P[1] - P[0])
            base = b.lift + (.0035 if not q.get("off") else 0)
            if q["kind"] == "disc":
                out.append(tube(m + nn * np.array([base - .002, base + .0005, base + .0022, base + .0030, base + .0024])[:, None], np.array([.0085, .0092, .0092, .0075, .0008]) * q.get("size", 1), k=20, ends=False))
            else:
                t = np.linspace(-1, 1, 11)
                out.append(tube(m + go * (t * q.get("size", 1) * .019)[:, None] + nn * (base + .0035), .0040 * np.sqrt(np.clip(1.04 - t ** 6, .05, 1)), k=10))
        b.lay(q["name"], *merged(out), soft=.02)
    if "sash" in k:
        q = k["sash"]
        lw = b.low
        row = LOW - b.belt + q.get("down", 0)
        x0 = q.get("knot", 32) or 32
        cols = (x0 + np.linspace(0, lw.shape[1] - 1, 320)) % (lw.shape[1] - 1)
        P, _ = c.on(lw, np.full(320, row), cols)
        P = evened(np.concatenate([P, P[1:5]]), 4)
        b.hem_band(q["name"], P, P + np.array([0, 0, .5]), q["wide"], high=.0055, more=.0065 + (.5 * quilt[1] if quilt else 0), ripples=q.get("ripples", 3))
        if q.get("knot"):
            m, n = c.on(b.front, np.array([b.belt - q.get("down", 0)]), np.array([float(x0)]))
            m, n = m[0], n[0]
            go = unit(np.cross([0, 0, 1.], n))
            t = np.linspace(-1, 1, 15)[:, None]
            r = q["wide"] * .30
            knot = [tube(m + n * (b.lift + .010) + np.array([0, 0, 1.]) * t * r * 1.5 + go * t * r * .25, r * .62 * np.sqrt(np.clip(1.05 - t[:, 0] ** 4, .04, 1)), b.K, 16)]
            b.lay(q["name"], *merged(knot), soft=.03)
            for e, long in zip((-1, 1), q.get("tails", (24, 30))):
                u = np.linspace(0, 1, 60)
                long = min(long, b.belt - 2)
                P, _ = c.on(b.front, b.belt - q.get("down", 0) - long * u, x0 + e * (1.0 + 3.2 * u))
                b.hem_band(q["name"], P, P + np.array([.5, 0, 0]), q["wide"] * (.42 + .22 * u), high=.0030, more=.0042 + (.0045 if e > 0 else 0), ends=(0, 1), ripples=1)
    if "rings" in k:
        name, *rows_ = k["rings"]
        g = b.sleeve["L"]
        for r_ in rows_:
            P, _ = c.on(g, np.full(160, float(r_)), np.linspace(0, g.shape[1] - 1.01, 160))
            P = np.concatenate([P, P[1:5]])
            b.hem_band(name, P, P + (c.V[g[40]].mean(0) - c.V[g[80]].mean(0)) * 2, .010, high=.0022)
    if "bound" in k:
        name, r0, r1 = k["bound"]
        for t in "LR":
            g = b.sleeve[t]
            m = g.shape[1] - 1
            turns = 6
            x = np.linspace(0, 1, turns * 110)
            P, _ = c.on(g, r0 + (r1 - r0) * x, (x * turns * m) % (m - .01))
            P = evened(P, 3)
            far = np.linalg.norm(c.V[g[int(r1)]].mean(0) - c.V[g[int(r0)]].mean(0))
            b.hem_band(name, P, P + (c.V[g[int(r0)]].mean(0) - c.V[g[int(r1)]].mean(0)) * 3, far / turns * 1.12, high=.0030, ripples=1)
    if "scarf" in k:
        q = k["scarf"]
        ring = c.V[b.collar0:]
        m = len(ring) // 12
        ring = ring.reshape(12, m, 3)
        base = ring[np.argmin(ring[:, :, 2].mean(1))]
        mid = base.mean(0)
        a = np.arctan2(base[:, 0] - mid[0], -(base[:, 1] - mid[1]))
        o = np.argsort(a)
        ang = np.linspace(-np.pi, np.pi, 180, endpoint=False)
        ringp = np.stack([np.interp(ang, a[o], base[o, j], period=2 * np.pi) for j in range(3)], 1)
        rng = np.random.default_rng(6)
        thick = q["thick"]
        for turn in range(q["turns"]):
            x = np.linspace(0, 1, 400)
            i = (x * 180 * 1.02 + 60 * turn) % 180
            P = np.stack([np.interp(i, np.arange(181), np.r_[ringp[:, j], ringp[0, j]]) for j in range(3)], 1)
            way = unit((P - mid) * [1, 1, 0])
            P = P + way * (thick * (.95 + .55 * turn)) + np.array([0, 0, 1.]) * (thick * (.95 - .95 * turn) + .006 * np.sin(x * 2 * np.pi + 2 * turn))[:, None]
            P = evened(P, 10)
            go = unit(np.gradient(P, axis=0))
            upw = unit(np.array([0, 0, 1.]) - go * go[:, 2:])
            outw = np.cross(go, upw)
            t = np.linspace(0, 2 * np.pi, 48, endpoint=False)
            fold = 1 + .13 * np.sin(5 * t[None] + 9 * np.sin(x[:, None] * 2 * np.pi * 1) + turn) + .06 * np.sin(11 * t[None] - 26 * x[:, None])
            fat = thick * (1 + .10 * np.sin(x * 2 * np.pi * 3 + turn))[:, None] * fold
            VV = (P[:, None] + upw[:, None] * (np.cos(t)[None] * fat * 1.18)[..., None] + outw[:, None] * (np.sin(t)[None] * fat * .85)[..., None])
            F = grid_faces(400, 48, True)
            run = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
            tile = q.get("tile", b.K)
            uv = grid_uv(run / tile, np.linspace(0, 2 * np.pi * thick / tile, 49))[..., ::-1]
            VV = VV.reshape(-1, 3)
            b.lay(q["name"], VV, *outward(VV, F, uv, (upw[:, None] * np.cos(t)[None, :, None] + outw[:, None] * np.sin(t)[None, :, None]).reshape(-1, 3)), soft=.05)
        if q.get("tail"):
            u = np.linspace(0, 1, 90)
            P, _ = c.on(b.front, b.top - 1 - (b.top - b.belt) * .78 * u, q["tail"] - 5 * u + 1.2 * np.sin(u * 5))
            b.hem_band(q["name"], evened(P, 8), P + np.array([.5, 0, 0]), thick * (2.6 + .8 * u), high=.0060, more=.0045, ends=(0, 1), ripples=2)
    for m, half, name in k.get("patches", []):
        g = b.sleeve[m[0][-1]] if m[0].startswith("sleeve") else b.front
        p_, st, hung = patch(c, g, m[1:], half, b.lift + (.25 * quilt[1] if quilt else 0), b.K)
        V_, F_, uv_ = p_
        b.lay(name, V_, F_, uv_, soft=.004)
        b.lay(k.get("piping", "Thread"), *st, soft=.003)
    return b.out


MAKE = dict(watch_coat=watch_coat, cut_coat=cut_coat)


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


def plain_cloth(tmp, name, c, folder, kind, side=.06, size=512):
    """Color, relief and roughness of a square of cloth, side meters long, cut from the picture of a garment where nothing is sewn, and mirrored so that it repeats. (species_uniform.py lays it with tile=side.)"""
    from PIL import Image
    f = c.F[:c.plain]
    run = np.linalg.norm(c.V[f[:, 1]] - c.V[f[:, 0]], axis=1) / np.maximum(np.linalg.norm(c.uv[:c.plain, 1] - c.uv[:c.plain, 0], axis=1), 1e-9)
    half = side / 2 / np.median(run)                                          # of the whole picture
    relief = Image.open(os.path.join(folder, "wardrobe", kind + "_normal.jpg")).convert("RGB")
    W, H = relief.size
    low = np.abs(np.asarray(relief.resize((512, 512), Image.BOX), float)[..., :2] - 128).sum(2)
    sheet = np.zeros((512, 512))
    at = np.clip((c.uv[:c.plain].mean(1) * 512).astype(int), 0, 511)
    sheet[at[:, 1], at[:, 0]] = 1
    k = max(2, int(half * 512))
    full = lambda a: np.cumsum(np.cumsum(np.pad(a, ((1, 0), (1, 0))), 0), 1)  # noqa: E731
    box = lambda a: (lambda q: q[k:, k:] - q[:-k, k:] - q[k:, :-k] + q[:-k, :-k])(full(a)) / k ** 2  # noqa: E731
    y, x = np.unravel_index(np.argmin(box(low) + 400 * (box(sheet) < .08)), (513 - k, 513 - k))
    out = []
    for what in ("color", "normal", "orm"):
        im = Image.open(os.path.join(folder, "wardrobe", f"{kind}_{what}.jpg")).convert("RGB")
        W, H = im.size
        a = np.asarray(im.crop((int(x / 512 * W), int(y / 512 * H), int((x + k) / 512 * W), int((y + k) / 512 * H))).resize((size // 2, size // 2), Image.LANCZOS), float)
        if what != "orm":
            a = a - a.mean((0, 1)) + (a.mean((0, 1)) if what == "color" else (127.5, 127.5, 250))
        turn = lambda q, n: q if what != "normal" else np.stack([255 - q[..., 0] if n == 0 else q[..., 0], 255 - q[..., 1] if n == 1 else q[..., 1], q[..., 2]], -1)  # noqa: E731, B023
        a = np.concatenate([a, turn(a[:, ::-1], 0)], 1)
        a = np.concatenate([a, turn(a[::-1], 1)], 0)
        file = os.path.join(tmp, f"{name.lower()}_{what}.jpg")
        Image.fromarray(a.round().clip(0, 255).astype("uint8")).save(file, quality=92)
        out.append(file)
    return out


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
        if "plain" in m:                                                      # the weave alone, without seams: a piece of the same cloth that repeats
            look[name] = g.material(name, *map(g.image, plain_cloth(tmp, name, cloth if m["plain"] == "tunic" else legs, folder, m["plain"])), factor=(*fac(m["color"]), 1), rough=1.0)
        elif "like" in m:
            look[name] = woven(name, m["like"], m["color"])
        elif "stripes" in m:
            striped(tmp, name.lower(), m["stripes"])
            look[name] = g.material(name, g.image(os.path.join(tmp, name.lower() + "_color.jpg")), g.image(os.path.join(tmp, name.lower() + "_normal.jpg")), rough=.93)
        elif "pale" in m:
            collar_picture(tmp, os.path.join(folder, "wardrobe"), m["color"], m["pale"])
            look[name] = g.material(name, g.image(os.path.join(tmp, "shirt_collar_color.jpg")), g.image(os.path.join(tmp, "shirt_collar_normal.jpg")), rough=.90)
        else:
            look[name] = g.material(name, factor=(*m["color"], 1), rough=m.get("rough", .6), metal=m.get("metal", 0))
    if w["make"] == "uniform":
        import species_uniform
        for mesh, parts in species_uniform.uniform(cloth, legs, p.J, p.bones, w).items():
            by = {}
            for name, q in parts:
                by.setdefault(name, []).append(species_uniform.turned_out(q, cloth))
            by = {n: species_uniform.join(qs) for n, qs in by.items()}
            still = all(np.abs(m).max() < 6e-4 for q in by.values() for m in q["moves"].values())
            prims = [g.prim(q["V"], q["N"], q["F"], q["uv"], look[n], q["W"], None if still else q["moves"], 6e-4) for n, q in by.items()]
            g.j["meshes"].append(dict(name=mesh, primitives=prims, **({} if still else dict(extras=dict(targetNames=cloth.names)))))
        parts = []
    else:
        parts = MAKE[w["make"]](cloth, w)
        if w.get("also"):
            import species_uniform as su
            outer = su.over(cloth, cloth.outer)
            belt = su.Waist(outer, [i for i, b in enumerate(p.bones) if b.startswith(("upper_arm", "forearm", "hand"))])
            more = {}
            for name, how in w["also"].items():
                for mesh, qs in getattr(su, name)(outer, legs, p.J, p.bones, belt, **how).items():
                    more.setdefault(mesh, []).extend(qs)
            for mesh, qs in more.items():
                by = {}
                for name, q in qs:
                    by.setdefault(name, []).append(q)
                by = {n: su.join(q) for n, q in by.items()}
                still = all(np.abs(m).max() < 6e-4 for q in by.values() for m in q["moves"].values())
                g.j["meshes"].append(dict(name=mesh, primitives=[g.prim(q["V"], q["N"], q["F"], q["uv"], look[n], q["W"], None if still else q["moves"], 6e-4) for n, q in by.items()],
                                          **({} if still else dict(extras=dict(targetNames=cloth.names)))))
            p.marks = getattr(outer, "marks", {})
    by = {}
    for name, q in parts:
        by.setdefault(name, []).append(q)
    prims = []
    for name, qs in by.items():
        at = np.cumsum([0] + [len(q["V"]) for q in qs])
        cat = lambda k: np.concatenate([q[k] for q in qs])
        moves = {n: np.concatenate([q["moves"][n] for q in qs]) for n in cloth.names}
        prims.append(g.prim(cat("V"), cat("N"), np.concatenate([q["F"] + a for q, a in zip(qs, at)]), cat("uv"), look[name], cat("W"), moves, 6e-4))
    if prims:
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
    w, STEPS = row["wears"], ("fit", "hang", "build", "move", "clear", "light")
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
            run("cloth.py", os.path.join(folder, "wardrobe"), piece, "cut=" + os.path.join(folder, piece + "_cut.npz"), "fabric=" + w["fabric"][piece], *(["plain=1"] if w["make"] != "uniform" else []))
        run("cloth.py", os.path.join(folder, "wardrobe"), "leather", "shoes=" + w.get("shoes", "shoes03"))
    bare = os.path.join(folder, "body.glb")
    if after("build"):
        run("species.py", who, bare, "clothes=" + folder, *(a for a in sys.argv[4:] if a == "fast"))
    import shutil
    moved, full = (os.path.join(folder, n) for n in ("moved.glb", "full.glb"))
    if after("move"):
        shutil.copy(bare, out)
    if after("move") and "still" not in sys.argv:
        settings = os.path.join(folder, "movement_settings.json")
        json.dump(row.get("moves", {}), open(settings, "w"))
        run("retarget.py", out, out, settings, "species=" + row.get("people", who.split("_")[0]), how=None)
        run("folds.py", out, how=None)
    if after("move"):
        shutil.copy(out, moved)
    if after("clear") and "still" not in sys.argv:
        shutil.copy(moved, full)
        called(full, w.get("name", "Coat"), "Tunic")                       # the name by which clear.py and sway.py know what is worn over trousers
        run("clear.py", full, how=None)
        run("sway.py", full, how=None)
        called(full, "Tunic", w.get("name", "Coat"))
    elif after("clear"):
        shutil.copy(moved, full)
    if "fast" not in sys.argv:
        shutil.copy(full, out)
        json.dump(w.get("light", {}), open(os.path.join(folder, "light.json"), "w"))
        run("species_slim.py", out, os.path.join(folder, "light.json"), how=None)
        print(next(q for q in open(os.path.join(folder, "species_slim.py.txt"), encoding="utf-8") if q.startswith("SLIM")).strip())
    thin_out(out)
    print("DRESSED", out)
