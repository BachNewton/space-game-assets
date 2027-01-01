"""Finds holes in lighter versions: places where the full model has a surface, and the lighter one lets you look through it or into it.

    python tools/lod_holes.py <model.glb> <model_LOD1.glb> ...      the full model first, then its versions

Both are drawn as depth maps from 16 sides, as a game draws them: the back of a one-sided surface is invisible. A spot counts as a hole when the lighter
version shows nothing there, or something farther back than all that the full model shows within REACH pixels. So an edge that became coarser doesn't count.
lod.py runs this on every version it makes and writes the result into the file, where publishing reads it.
"""
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from check_set import load, values  # noqa: E402

SIDES = 16
REACH, DEEP = 3, 4                                                     # pixels of the screen: how far an edge may move, and how much farther back something must lie


def surface(path):
    """Every solid triangle that is drawn, standing at rest, and whether it has two sides."""
    from lod import EMPTY, HIDDEN, matrix
    j, blob = load(path)
    nodes, mats = j["nodes"], j.get("materials", []) or [{}]
    parent = {c: i for i, n in enumerate(nodes) for c in n.get("children", [])}
    world = {}

    def place(i):
        if i not in world:
            world[i] = place(parent[i]) @ matrix(nodes[i]) if i in parent else matrix(nodes[i])
        return world[i]
    T, two = [], []
    for i, n in enumerate(nodes):
        if "mesh" not in n or HIDDEN.search(n.get("name", "")):
            continue
        for p in j["meshes"][n["mesh"]]["primitives"]:
            m, at = mats[p.get("material", 0)], p["attributes"]
            if EMPTY.search(m.get("name", "")) or m.get("alphaMode", "OPAQUE") != "OPAQUE" or p.get("mode", 4) != 4:
                continue
            P = values(j, blob, at["POSITION"]).astype(float)
            if "skin" in n:                                            # a skin stands where its bones put it
                s = j["skins"][n["skin"]]
                B = np.array([place(b) for b in s["joints"]]) @ values(j, blob, s["inverseBindMatrices"]).reshape(-1, 4, 4).transpose(0, 2, 1).astype(float)
                w = values(j, blob, at["WEIGHTS_0"]).astype(float)
                M = np.einsum("nk,nkab->nab", w / np.maximum(w.sum(1, keepdims=True), 1e-9), B[values(j, blob, at["JOINTS_0"]).astype(int)])
                P = np.einsum("nab,nb->na", M[:, :3, :3], P) + M[:, :3, 3]
            else:
                P = P @ place(i)[:3, :3].T + place(i)[:3, 3]
            I = values(j, blob, p["indices"])[:, 0].astype(int).reshape(-1, 3) if "indices" in p else np.arange(len(P)).reshape(-1, 3)
            if "skin" not in n and np.linalg.det(place(i)[:3, :3]) < 0:
                I = I[:, ::-1]
            T.append(P[I])
            two.append(np.full(len(I), m.get("doubleSided", False)))
    return (np.concatenate(T), np.concatenate(two)) if T else (np.zeros((0, 3, 3)), np.zeros(0, bool))


def depth(T, two, w, middle, size, n, who=False):
    """What an eye far away in direction w sees on n x n dots: how near the surface is (-inf: nothing), and whether it is an outside. With who, also which
    triangle it is."""
    x = np.cross((0, 1, 0) if abs(w[1]) < .9 else (1, 0, 0), w)
    x = x / np.linalg.norm(x)
    Q = T - middle
    q = np.stack([Q @ x, Q @ np.cross(w, x)], 2) / size * n * .9 + n / 2 - .5
    z = Q @ w / size * n * .9
    a, b, c = q[:, 0], q[:, 1], q[:, 2]
    area = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (c[:, 0] - a[:, 0]) * (b[:, 1] - a[:, 1])
    k = np.nonzero((np.abs(area) > 1e-9) & ((area > 0) | two))[0]
    q, z, area = q[k], z[k], area[k]
    lo = np.clip(np.ceil(q.min(1) - 1e-6), 0, n - 1).astype(int)
    hi = np.clip(np.floor(q.max(1) + 1e-6), -1, n - 1).astype(int)
    spot, near, out, tri = [], [], [], []
    mine = np.nonzero((hi >= lo).all(1))[0]
    rows = hi[mine, 1] - lo[mine, 1] + 1
    for s in np.split(mine, np.nonzero(np.diff(np.cumsum(rows) // 400_000))[0] + 1):       # row by row: each triangle covers one stretch of dots in each
        if not len(s):
            continue
        many = hi[s, 1] - lo[s, 1] + 1
        t = np.repeat(s, many)
        py = lo[t, 1] + np.arange(len(t)) - np.repeat(np.cumsum(many) - many, many)
        first, last, z0, dz = lo[t, 0].astype(float), hi[t, 0].astype(float), np.zeros(len(t)), np.zeros(len(t))
        for c, (i, j) in enumerate(((1, 2), (2, 0), (0, 1))):          # how much of corner c there is at x: start + turn * x
            turn = (q[t, i, 1] - q[t, j, 1]) / area[t]
            start = (q[t, i, 0] * (q[t, j, 1] - py) - q[t, j, 0] * (q[t, i, 1] - py)) / area[t]
            z0, dz = z0 + start * z[t, c], dz + turn * z[t, c]
            with np.errstate(divide="ignore", invalid="ignore"):
                x = (-1e-6 - start) / turn
            first = np.where(turn > 0, np.maximum(first, np.ceil(x)), first)
            last = np.where(turn < 0, np.minimum(last, np.floor(x)), last)
            last = np.where((turn == 0) & (start < -1e-6), -1, last)
        wide = np.maximum(last - first + 1, 0).astype(int)
        u = np.repeat(np.arange(len(t)), wide)
        px = first[u].astype(int) + np.arange(len(u)) - np.repeat(np.cumsum(wide) - wide, wide)
        spot.append(py[u] * n + px)
        near.append(z0[u] + dz[u] * px)
        out.append(area[t[u]] > 0)
        if who:
            tri.append(k[t[u]])
    Z, O, K = np.full(n * n, -np.inf), np.zeros(n * n, bool), np.full(n * n, -1)
    if spot:
        spot, near, out = (np.concatenate(v) for v in (spot, near, out))
        order = np.argsort(near + out * 1e-3, kind="stable")          # of two at the same depth, the outside counts
        Z[spot[order]], O[spot[order]] = near[order], out[order]
        if who:
            K[spot[order]] = np.concatenate(tri)[order]
    return (Z.reshape(n, n), O.reshape(n, n), *([K.reshape(n, n)] if who else []))


def farthest(z, r):
    """The farthest depth within r dots of each."""
    for axis in (0, 1):
        p = np.pad(z, [(r, r) if k == axis else (0, 0) for k in (0, 1)], constant_values=-np.inf)
        z = np.minimum.reduce([np.take(p, np.arange(z.shape[axis]) + k, axis) for k in range(2 * r + 1)])
    return z


def blocks(a, r):
    """A mask without everything narrower than r dots."""
    p = np.pad(a, r)
    core = np.logical_and.reduce([np.roll(p, (-i, -k), (0, 1)) for i in range(r) for k in range(r)])
    return np.logical_or.reduce([np.roll(core, (i, k), (0, 1)) for i in range(r) for k in range(r)])[r:-r, r:-r]


def gaps(full, light, pixels, stands=False, sides=SIDES):
    """From each side: where the holes are, which triangle of the full model shows there, and the dots for each pixel of the screen. What the arguments are: holes()."""
    P = full[0].reshape(-1, 3)
    lo, hi = P.min(0), P.max(0)
    size, middle = float(np.linalg.norm(hi - lo)), (lo + hi) / 2
    dots = 1 if pixels > 300 else 2
    n = int(pixels * size / (hi - lo).max() / .9 * dots)
    i = np.arange(sides) + .5
    up, a = 1 - (1 if stands else 2) * i / sides, i * math.pi * (1 + 5 ** .5)
    for w in np.stack([np.sqrt(1 - up ** 2) * np.cos(a), up, np.sqrt(1 - up ** 2) * np.sin(a)], 1):
        zf, of, who = depth(*full, w, middle, size, n, True)
        zl = depth(*light, w, middle, size, n)[0]
        back = farthest(zf, REACH * dots)
        yield blocks(of & np.isfinite(back) & (zl < back - DEEP * dots), 2), who, dots


def holes(full, light, pixels, stands=False, sides=SIDES):
    """The size of the holes in a version from its worst side, in pixels of a screen on which the model is `pixels` large, and that side. Both as surface() gives them.
    What stands in the ground or on a rock, like a deposit, is open below: with stands, only sides above that plane count."""
    worst, side = 0.0, 0
    for k, (bad, _, dots) in enumerate(gaps(full, light, pixels, stands, sides)):
        found = bad.sum() / dots ** 2
        if found > worst:
            worst, side = float(found), k
    return worst, side


if __name__ == "__main__":
    from lod import HEIGHT, SCREEN, kind_of
    full = surface(sys.argv[1])
    for f in sys.argv[2:]:
        found, side = holes(full, surface(f), SCREEN[int(f[-5])] * HEIGHT, kind_of(sys.argv[1]) == "deposit")
        print(f"{os.path.basename(f)}: {found:.1f} pixels of holes at most, from side {side}")
