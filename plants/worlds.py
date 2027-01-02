"""What the plants of other worlds share: a sheet of eight pictures, surfaces, pipes, leaves that grow until they touch, troughs, and the files."""
import math
import os

import numpy as np
from scipy.ndimage import distance_transform_edt

from mesh import Glb, Wood, clean, leaf_material, norm
from paint import HERE, normal, save, srgb

PX, S = 512, 2


class Sheet:
    """Eight square pictures, 4 x 2. In each, u runs to the right and v up, 0 to 1."""
    def __init__(s, kind):
        s.kind = kind
        s.C, s.N, s.O, s.A = np.zeros((2 * PX, 4 * PX, 3), np.float32), np.zeros((2 * PX, 4 * PX, 3), np.float32), np.zeros((2 * PX, 4 * PX, 3), np.float32), np.ones((2 * PX, 4 * PX), np.float32)
        y, x = np.mgrid[0:PX * S, 0:PX * S].astype(np.float32)
        s.u, s.v = (x + .5) / (PX * S), 1 - (y + .5) / (PX * S)

    def put(s, cell, C, H, R, across, A=None):
        """Color, height in meters, roughness, width of the picture in meters, and what is cut out."""
        less = lambda z: z.reshape(PX, S, PX, S, *z.shape[2:]).mean((1, 3))     # noqa: E731
        C = np.broadcast_to(np.float32(C), (*s.u.shape, 3)).copy()
        at = np.s_[cell // 4 * PX:(cell // 4 + 1) * PX, cell % 4 * PX:(cell % 4 + 1) * PX]
        if A is not None:
            C = C[tuple(distance_transform_edt(A < .5, return_distances=False, return_indices=True))]
            s.A[at] = less(A.astype(np.float32))
        s.C[at], s.N[at] = srgb(less(np.clip(C, .002, 1))), normal(less(H + 0 * s.u), across / PX) * .5 + .5
        s.O[at] = np.dstack([np.ones((PX, PX)), np.clip(less(R + 0 * s.u), .12, 1), np.zeros((PX, PX))])

    def save(s):
        save(s.C, f"{s.kind}_leaf_color.png", s.A), save(s.N, f"{s.kind}_leaf_normal.jpg"), save(s.O, f"{s.kind}_leaf_orm.jpg")


def place(cell, u, v):
    """From 0 to 1 in a picture to its place in the sheet, kept off its rim."""
    u, v = np.broadcast_arrays(np.asarray(u, float), np.asarray(v, float))
    return np.stack([(cell % 4 + .012 + .976 * u) / 4, (cell // 4 + 1 - .012 - .976 * v) / 2], -1)


def fold(x):
    """There and back between 0 and 1."""
    return 1 - np.abs((np.asarray(x) % 2) - 1)


def patch(w, V, face, U, tint, wind, sway=0.):
    """A grid of points V (rows, columns, 3). face: about where its front looks, for all or for each point."""
    n, m = V.shape[:2]
    N = norm(np.cross(np.gradient(V, axis=1), np.gradient(V, axis=0)) + 1e-15)
    N = N * np.sign((N * face).sum(-1, keepdims=True) + 1e-12)
    i = (np.arange(n - 1)[:, None] * m + np.arange(m - 1)).reshape(-1)
    F = np.r_[np.stack([i, i + 1, i + m + 1], 1), np.stack([i, i + m + 1, i + m], 1)]
    P, Q = V.reshape(-1, 3), N.reshape(-1, 3)
    bad = (np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]]) * Q[F].sum(1)).sum(1) < 0
    F[bad] = F[bad][:, ::-1]
    C, W = np.ones((n, m, 4)), np.broadcast_to(np.asarray(wind, float), (n, m, 4)).copy()
    C[..., :3] = np.clip(tint, 0, 1)
    W[..., 3] = sway
    w.add(P, Q, U.reshape(-1, 2), C.reshape(-1, 4), W.reshape(-1, 4), F)
    return N


def pipe(w, P, R, cell, tint, wind, sides=6, long=.12):
    """A round stalk along the points P with radii R."""
    P = np.asarray(P, float)
    R = np.broadcast_to(np.asarray(R, float), len(P))
    D = norm(np.gradient(P, axis=0))
    a = np.cross(D[0], (.31, 1, .22))
    A = [a / np.linalg.norm(a)]
    for d in D[1:]:
        b = A[-1] - d * (d @ A[-1])
        A.append(b / np.linalg.norm(b))
    A = np.array(A)
    B, t = np.cross(D, A), np.arange(sides + 1) / sides * 2 * math.pi
    N = np.cos(t)[None, :, None] * A[:, None] + np.sin(t)[None, :, None] * B[:, None]
    V = P[:, None] + N * R[:, None, None]
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    tint = np.asarray(tint, float)
    patch(w, V, N, place(cell, np.arange(sides + 1) / sides, fold(s / long)[:, None]), tint if tint.ndim == 1 else tint[:, None], wind if np.ndim(wind) == 1 else np.asarray(wind)[:, None])


def bow(a, b, lift, n):
    """A curve from a to b that goes toward `lift` on its way."""
    t = np.linspace(0, 1, n)[:, None]
    return (1 - t) ** 2 * np.asarray(a, float) + 2 * t * (1 - t) * np.asarray(lift, float) + t ** 2 * np.asarray(b, float)


def blade(w, P, half, side, cells, tint, wind, sway=.5, cup=0., wave=0., cols=3, skins=2, span=(0., 1.), thick=.0005):
    """A leaf along the points P. half: its half width, side: where its left edge points when its front looks up, cup: how far its edges rise, as a share of the width, at each point. Both faces have their own light."""
    P, n = np.asarray(P, float), len(P)
    half, cup, wave = (np.broadcast_to(np.asarray(z, float), n) for z in (half, cup, wave))
    D = norm(np.gradient(P, axis=0) + 1e-12)
    R = np.broadcast_to(np.asarray(side, float), (n, 3))
    R = norm(R - D * (R * D).sum(1, keepdims=True) + 1e-12)
    up = np.cross(D, R)
    a = np.linspace(-1, 1, cols)
    V = P[:, None] + (a[None] * half[:, None] * np.cos(cup[:, None] * np.abs(a) * .8))[..., None] * R[:, None] + ((np.abs(a)[None] ** 1.5 * cup[:, None] + np.sign(a)[None] * np.abs(a)[None] * wave[:, None]) * half[:, None])[..., None] * up[:, None]
    t = np.linspace(span[0], span[1], n)[:, None]
    tint = np.asarray(tint, float)
    tint = tint if tint.ndim == 1 else tint[:, None]
    wind = np.asarray(wind, float)
    wind = wind if wind.ndim == 1 else wind[:, None]
    for k in range(skins):
        s = 1 - 2 * k
        patch(w, V - up[:, None] * thick * k, up[:, None] * s, place(cells[k], (a[None] + 1) / 2, t), tint, wind, sway * t)


def rooms(P, most, gap, angles, soft=.0):
    """How far a leaf around each point may reach in each direction until it meets its neighbor: (points, angles). soft: how round its corners are, in meters."""
    a = np.arange(angles) / angles * 2 * math.pi
    d = np.c_[np.cos(a), np.sin(a)]
    out = np.zeros((len(P), angles))
    for i, p in enumerate(P):
        q = P - p
        l = np.hypot(*q.T)
        k = (l > 1e-9) & (l < 2.2 * most)
        r = (l[k][:, None] / 2 - gap / 2) / np.maximum((q[k] / l[k][:, None]) @ d.T, 1e-3)
        r = np.r_[r, np.full((1, angles), most)]
        out[i] = -soft * np.log(np.exp(-r / soft).sum(0)) if soft else r.min(0)
    return a, np.maximum(out, .08 * most)


def scatter(rng, n, box, far, near=None):
    """Places in a box, none closer to another than far(x, y)."""
    X = rng.uniform((box[0], box[2]), (box[1], box[3]), (n, 2))
    R = far(X)
    X, R = X[R > 0], R[R > 0]
    keep, r = np.zeros((0, 2)), np.zeros(0)
    for x, d in zip(X, R):
        if not len(keep) or (np.hypot(*(keep - x).T) > (r + d) / 2).all():
            keep, r = np.r_[keep, [x]], np.r_[r, d]
    return keep, r


def trough(w, long, deep, r, prof, cell, scale=.16, n=5):
    """A box with round corners. prof: (outward, height) from its foot up and in again."""
    a = np.linspace(0, math.pi / 2, n)
    ring = np.concatenate([np.stack([sx * (long / 2 - r) + r * np.cos(a + q), sy * (deep / 2 - r) + r * np.sin(a + q)], 1) for sx, sy, q in ((1, 1, 0), (-1, 1, math.pi / 2), (-1, -1, math.pi), (1, -1, 1.5 * math.pi))])
    ring = np.r_[ring, ring[:1]]
    o = np.c_[norm(ring - np.clip(ring, [-long / 2 + r, -deep / 2 + r], [long / 2 - r, deep / 2 - r])), np.zeros(len(ring))]
    far = np.r_[0, np.cumsum(np.hypot(*np.diff(ring, axis=0).T))]
    p = np.array(prof, float)
    for k in range(len(p) - 1):                                        # each band has its own faces, so that edges stay sharp
        V = np.array([np.c_[ring + o[:, :2] * off, np.full(len(ring), z)] for off, z in p[k:k + 2]])
        d = p[k + 1] - p[k]
        up = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]
        patch(w, V, o * d[1] - np.array((0, 0, 1)) * d[0], place(cell, fold(far / scale)[None], fold(up[k:k + 2, None] / scale)), np.ones(3), np.zeros(4))
    return ring


def lid(w, ring, z, cell, scale=.16, grow=0., up=1):
    """A flat face that closes a ring of points."""
    c = norm(ring - ring.mean(0))
    V = np.stack([np.c_[ring * k + c * grow * (k > 0), np.full(len(ring), z)] for k in (0., 1.)])
    patch(w, V, np.array((0, 0, up)), place(cell, fold(V[..., 0] / scale + .5), fold(V[..., 1] / scale + .5)), np.ones(3), np.zeros(4))


GLASS = [dict(name="Clear glass", alphaMode="BLEND", pbrMetallicRoughness=dict(baseColorFactor=[.02, .026, .026, .05], metallicFactor=0, roughnessFactor=.03), extras=dict(edge=.75, edge_power=4)),
         dict(name="Water", alphaMode="BLEND", pbrMetallicRoughness=dict(baseColorFactor=[.010, .015, .016, .42], metallicFactor=0, roughnessFactor=.02), extras=dict(edge=.85, edge_power=5))]


def write(kind, shapes, states, grow, things=None, step=(.8, .6), stems=None):
    """<kind>.glb and its lighter version. grow(shape, state, far) gives a Wood. things(far) gives {node: [(part, Wood, material, parent part or None)], markers {name: height or place}}. stems: for a shape the (x, y, radius, from, to) of what nobody can walk through."""
    for far in (False, True):
        g = Glb()
        g.j["materials"] = [leaf_material(g, kind)] + (GLASS if things else [])
        g.j["extensionsUsed"] = ["KHR_materials_specular", "KHR_materials_diffuse_transmission"]
        nodes = g.j["nodes"]
        nodes.append(dict(name=kind.title(), children=[]))
        for i, name in enumerate(shapes):
            for y, state in enumerate(states[name] if isinstance(states, dict) else states):
                a = clean(*grow(name, state, far).all())
                nodes[0]["children"].append(len(nodes))
                nodes.append(dict(name=f"{name}_{state}", translation=[round(i * step[0], 2), 0, round(y * step[1], 2)], children=[len(nodes) + 1], extras=dict(kind=kind, state=state)))
                nodes.append(dict(name=f"{name}_{state}_Leaves", mesh=g.mesh(f"{name}_{state}_Leaves", *a, 0)))
                print(f"{name}_{state}{' far' if far else ''}: {len(a[5])} triangles, {np.ptp(a[0], 0).round(3)}, z {a[0][:, 2].min():.3f} to {a[0][:, 2].max():.3f}")
        if stems and not far:
            g.j["materials"].append(dict(name="Invisible helper", alphaMode="BLEND", pbrMetallicRoughness=dict(baseColorFactor=[1, .5, .1, 0], metallicFactor=0)))
            for c in list(nodes[0]["children"]):
                for m, (x, y, rad, lo, hi) in enumerate(stems.get(nodes[c]["name"].rsplit("_", 1)[0], ())):
                    w, a = Wood(), np.arange(9) / 8 * 2 * math.pi
                    ring = np.stack([x + rad * np.cos(a), y + rad * np.sin(a)], 1)
                    V = np.array([np.c_[ring * k + (1 - k) * np.array((x, y)), np.full(9, z)] for k, z in ((0, lo), (1, lo), (1, hi), (0, hi))])
                    patch(w, V, V - np.array((x, y, (lo + hi) / 2)), np.zeros((4, 9, 2)), np.ones(3), np.zeros(4))
                    nodes[c]["children"].append(len(nodes))
                    label = f"Collision_{nodes[c]['name']}_{m:02d}"
                    nodes.append(dict(name=label, mesh=g.mesh(label, *clean(*w.all()), len(g.j["materials"]) - 1)))
        for i, (name, (parts, marks)) in enumerate((things(far) if things else {}).items()):
            top = dict(name=name, translation=[round((len(shapes) + i) * step[0], 2), 0, 0], children=[])
            nodes[0]["children"].append(len(nodes)), nodes.append(top)
            at = {}
            for part, wood, m, parent in parts:
                a = clean(*wood.all())
                at[part] = len(nodes)
                (nodes[at[parent]].setdefault("children", []) if parent else top["children"]).append(len(nodes))
                nodes.append(dict(name=f"{name}_{part}", mesh=g.mesh(f"{name}_{part}", *a, m)))
                print(f"{name}_{part}{' far' if far else ''}: {len(a[5])} triangles")
            for mark, z in marks.items():
                top["children"].append(len(nodes)), nodes.append(dict(name=mark, translation=[0, z, 0] if np.ndim(z) == 0 else [z[0], z[2], -z[1]]))
        g.write(os.path.join(HERE, kind, f"{kind}_LOD1.glb" if far else f"{kind}.glb"))
