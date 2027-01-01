"""Finds surfaces that flicker (z-fighting): two faces of different color that lie in the same place and look the same way.

    python tools/zfight.py <file.glb or folder> [...]     prints one line per model; exit code 1 if any model fails
    python tools/zfight.py --farm ...                     on GitHub's runners (farm.py), as happens by itself above MANY triangles in all; --here never does
    python tools/zfight.py --fix <file or folder> [...]   also lifts the detail off the surface under it, and checks again
    python tools/zfight.py --full ...                     compares everything. Otherwise parts that lie as they did the last time are not compared with each other again
    python tools/zfight.py --published                    every model on the site; publishing and releasing stop if this fails

Reads finished .glb files, without Blender. Two faces fight when they are nearly parallel, face the same way, cover each other and
lie closer together than a graphics card can tell apart: GAP times the model's size, and never less than GAP_MIN meters.
The fix moves flat patches out by three such gaps, a few millimeters to a few centimeters. Lights go on top, then whatever already sits
higher, then the smaller object. Hallways, large halls and landing spots (INSIDE) count as 20 m at most, however large they are: inside a ship the distance is set by what somebody
can see there, like in its rooms, and a player must never find a step that wasn't designed. Their build script itself keeps 2.5 mm under
whatever is large and seen from far along a hallway. What a game shows only within visible_within_m is measured against that distance. Nothing else in the file changes: names, clips, materials and triangle counts stay as they are.
"""
import glob
import hashlib
import json
import os
import re
import struct
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from check_set import KIND, load, values

GAP, GAP_MIN, LIMIT = 2e-5, .0003, 24                                  # LIMIT: no point ever moves further than this many gaps
TURN, MIX = .125, np.array([73856093, 19349663, 83492791, 1000003 * 7919, 15485863 * 101, 32452843 * 911], np.int64) | 1       # MIX makes one number of six; a chance match is sorted out later
FOLDED = 20                                                            # parts that a clip grows this many times over are left alone: a hair here is a long way there
INSIDE, ROOM = re.compile(r"(_hallways|_commons|_promenade|rogue_planet_(crack|dark))\.glb$"), 20        # hallways, large halls and landing spots, seen from up close, and the size they count as at most
HIDE = re.compile(r"^(Collision|Trigger|Icosphere)|_Light_Unsafe|LOD[1-9]")
KIT = re.compile(r"_kit\.glb$")                                      # a wardrobe: parts share a place but are never worn together
GRID = np.array([(a, b, 9 - a - b) for a in range(10) for b in range(10 - a)], float)
GRID = (GRID + 1 / 3) / (GRID + 1 / 3).sum(1, keepdims=True)           # 55 points spread over a triangle, none on its edge


def matrix(n):
    if "matrix" in n:
        return np.array(n["matrix"], float).reshape(4, 4).T
    x, y, z, w = n.get("rotation", (0, 0, 0, 1))
    m = np.eye(4)
    m[:3, :3] = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                          [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]) * n.get("scale", (1, 1, 1))
    m[:3, 3] = n.get("translation", (0, 0, 0))
    return m


def triangles(j, blob):
    """World corners of every drawn triangle, with its (node, mesh, primitive, number in the primitive, material)."""
    nodes, T, W, tall = j.get("nodes", []), [], [], {}
    for a in j.get("animations", []):
        for c in a["channels"]:
            if c["target"]["path"] == "scale":
                i, s = c["target"]["node"], np.abs(values(j, blob, a["samplers"][c["sampler"]]["output"])).max(0)
                tall[i] = max(tall.get(i, 1), (s / np.maximum(np.abs(nodes[i].get("scale", (1, 1, 1))), 1e-9)).max())
    kids = {c for n in nodes for c in n.get("children", [])}
    stack = [(i, np.eye(4), 1) for i in range(len(nodes)) if i not in kids]
    while stack:
        i, m, grow = stack.pop()
        n = nodes[i]
        grow *= FOLDED + 1 if HIDE.search(n.get("name", "")) else tall.get(i, 1)
        m = m @ matrix(n)
        stack += [(c, m, grow) for c in n.get("children", [])]
        if grow > FOLDED or "mesh" not in n:
            continue
        at = np.eye(4) if "skin" in n else m
        for k, p in enumerate(j["meshes"][n["mesh"]]["primitives"]):
            v = values(j, blob, p["attributes"]["POSITION"]).astype(float) @ at[:3, :3].T + at[:3, 3]
            f = values(j, blob, p["indices"]).reshape(-1, 3).astype(int) if "indices" in p else np.arange(len(v)).reshape(-1, 3)
            if np.linalg.det(at[:3, :3]) < 0:
                f = f[:, ::-1]
            T.append(v[f])
            W.append(np.column_stack([np.full(len(f), x) for x in (i, n["mesh"], k)] + [np.arange(len(f)), np.full(len(f), p.get("material", -1))]))
    return (np.concatenate(T), np.concatenate(W)) if T else (np.zeros((0, 3, 3)), np.zeros((0, 5), int))


def cells(lo, hi, size):
    """Every grid cell each box touches: keys and which box. The first three sides are measured in cells of this size and no box is larger than one. The others
    are the way it faces, in steps of TURN, so that the thousands of small parts on a large ship only meet what faces as they do."""
    step = np.array([size] * 3 + [TURN] * 3)
    a, b = np.floor(lo / step).astype(np.int64), np.floor(hi / step).astype(np.int64)
    of = np.arange(len(a))
    for s in range(6):                                                # a box that reaches over an edge is listed on both sides of it
        over = np.flatnonzero(b[:, s] > a[:, s])
        a, b, of = np.concatenate([a, a[over]]), np.concatenate([b, b[over]]), np.concatenate([of, of[over]])
        a[len(a) - len(over):, s] += 1
    return ((a + 2 ** 20) * MIX).sum(1), of


def candidates(T, N, gap, one):
    """Pairs (small, large) of triangles whose boxes meet and that face the same way, in pieces."""
    lo, hi = T.min(1) - gap, T.max(1) + gap
    lo, hi = lo - T.min((0, 1)), hi - T.min((0, 1))
    level = np.ceil(np.log2(np.maximum((hi - lo).max(1), 1e-4))).astype(int)
    lo6, hi6 = np.column_stack([lo, N - .016]), np.column_stack([hi, N + .016])         # two that face the same way (see below) differ by .0317 at most
    for L in np.unique(level):
        big, small = np.flatnonzero(level == L), np.flatnonzero(level <= L)
        kb, ib = cells(lo6[big], hi6[big], 2.0 ** L)
        ks, i_s = cells(lo6[small], hi6[small], 2.0 ** L)
        o = np.argsort(kb)
        kb, ib = kb[o], big[ib[o]]
        a, b = np.searchsorted(kb, ks), np.searchsorted(kb, ks, "right")
        n = b - a
        ks, i_s, a, n = ks[n > 0], small[i_s[n > 0]], a[n > 0], n[n > 0]
        cut = np.searchsorted(np.cumsum(n), np.arange(0, n.sum() + 1e6, 1e6))
        for s, e in zip(cut[:-1], np.append(cut[1:-1], len(n))):
            c = n[s:e]
            if not c.sum():
                continue
            p = np.repeat(i_s[s:e], c)
            q = ib[np.repeat(a[s:e] - np.append(0, np.cumsum(c)[:-1]), c) + np.arange(c.sum())]
            ok = (p != q) & ((level[p] < L) | (p < q))
            p, q = p[ok], q[ok]
            if one is not None:
                ok = one[p] == one[q]
                p, q = p[ok], q[ok]
            ok = np.einsum("ij,ij->i", N[p], N[q]) > .9995
            p, q = p[ok], q[ok]
            ok = ((lo[p] <= hi[q]) & (lo[q] <= hi[p])).all(1)
            if ok.any():
                yield np.unique(np.column_stack([p[ok], q[ok]]), axis=0)


def overlaps(T, gap, one=None, pairs=None):
    """Rows of (small, large, shared area, distance above the large one, share of the small one that is covered) for faces that lie on each other.
    one: a number per triangle; only triangles with the same number are compared. pairs: look at these only."""
    X = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    A = np.linalg.norm(X, axis=1)
    N = X / np.maximum(A, 1e-30)[:, None]
    real = A > 1e-9
    where = np.flatnonzero(real)
    T, N, A, out, one = T[real], N[real], A[real] / 2, [], None if one is None else one[real]
    if pairs is not None:
        spot = np.cumsum(real) - 1
        pairs = [spot[pairs[real[pairs].all(1)]]]
    for pq in pairs if pairs is not None else candidates(T, N, gap, one) if len(T) else ():
        for part in np.array_split(pq, len(pq) // 60000 + 1):
            p, q = part.T
            swap = A[p] > A[q]
            p, q = np.where(swap, q, p), np.where(swap, p, q)
            near = np.abs(np.einsum("ijk,ik->ij", T[p] - T[q][:, :1], N[q])).min(1) < gap * 4
            p, q = p[near], q[near]
            if not len(p):
                continue
            S = np.einsum("sk,ikd->isd", GRID, T[p]) - T[q][:, :1]
            h = np.einsum("isd,id->is", S, N[q])
            u, v = T[q][:, 1] - T[q][:, 0], T[q][:, 2] - T[q][:, 0]
            uu, uv, vv = (np.einsum("id,id->i", a, b) for a, b in ((u, u), (u, v), (v, v)))
            su, sv, det = np.einsum("isd,id->is", S, u), np.einsum("isd,id->is", S, v), np.maximum(uu * vv - uv * uv, 1e-30)
            a, b = (su * vv[:, None] - sv * uv[:, None]) / det[:, None], (sv * uu[:, None] - su * uv[:, None]) / det[:, None]
            on = (a > .001) & (b > .001) & (a + b < .999) & (np.abs(h) < gap)
            k = on.sum(1)
            H = np.einsum("ijk,ik->ij", T[p] - T[q][:, :1], N[q])
            ok = (k > 0) & ~((H.min(1) < 0) & (H.max(1) > 0) & (np.ptp(H, axis=1) > gap * 1.5))        # crossing at an angle is a clean edge, not flicker
            out.append(np.column_stack([where[p[ok]], where[q[ok]], (A[p] * k / len(GRID))[ok], (h * on).sum(1)[ok] / k[ok], k[ok] / len(GRID)]))
    return np.unique(np.concatenate(out), axis=0) if out else np.zeros((0, 5))


def close_pairs(T, reach, one):
    """Every pair that could ever come to lie on each other while points move less than reach."""
    X = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    A = np.linalg.norm(X, axis=1)
    real = np.flatnonzero(A > 1e-9)
    U, N, out = T[real], (X / np.maximum(A, 1e-30)[:, None])[real], []
    for p, q in (x.T for x in candidates(U, N, reach, None if one is None else one[real])):
        ok = np.abs(np.einsum("ijk,ik->ij", U[p] - U[q][:, :1], N[q])).min(1) < reach * 2
        out.append(np.column_stack([real[p[ok]], real[q[ok]]]))
    return np.unique(np.concatenate(out), axis=0) if out else np.zeros((0, 2), int)


def size_of(T, path=""):
    size = float(np.linalg.norm(T.max((0, 1)) - T.min((0, 1)))) if len(T) else 0
    return min(size, ROOM) if INSIDE.search(path) else size


def memory_of(path):
    """Where the last result for a file is kept."""
    return os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "downloads", "flicker", hashlib.md5(os.path.abspath(path).lower().encode()).hexdigest()[:16] + ".npz")


def parts_of(T, W):
    """Where each part of the model begins in T (a part is one material of one object), and a number for its shape and place."""
    begin = np.append(0, np.flatnonzero((np.diff(W[:, [0, 2]], axis=0) != 0).any(1)) + 1) if len(T) else np.zeros(0, int)
    return begin, np.array([hashlib.md5(T[a:b].tobytes() + W[a:b, 4].tobytes()).hexdigest()[:16] for a, b in zip(begin, np.append(begin[1:], len(T)))], "U16")


def news(T, W, gap, memory):
    """Which triangles belong to parts that are new or changed since the last result, where each part begins, their numbers, and that result."""
    begin, now = parts_of(T, W)
    fresh, d = np.ones(len(now), bool), None
    if memory and os.path.exists(memory):
        with np.load(memory) as f:
            d = dict(f)
        if d["gap"] == gap:
            count = lambda a: dict(zip(*(x.tolist() for x in np.unique(a, return_counts=True))))          # noqa: E731
            old, new = count(d["parts"]), count(now)
            fresh = np.array([new[k] != 1 or old.get(k) != 1 for k in now.tolist()], bool)                 # the same part twice in one place is compared again
    return np.repeat(fresh, np.diff(np.append(begin, len(T)))) if len(T) else np.zeros(0, bool), begin, now, d


def remembered(T, W, gap, memory):
    """The same rows as overlaps(T, gap). Parts that lie as they did when the file was last looked at are not compared with each other again."""
    fresh, begin, now, d = news(T, W, gap, memory)
    if fresh.all():
        R = overlaps(T, gap)
    else:
        near = fresh.copy()
        lo, hi = T.min(1), T.max(1)
        for a, b in zip(begin, np.append(begin[1:], len(T))):
            if fresh[a]:
                near |= (lo <= hi[a:b].max(0) + 2 * gap).all(1) & (hi >= lo[a:b].min(0) - 2 * gap).all(1)
        k = np.flatnonzero(near)
        R = overlaps(T[k], gap) if fresh.any() else np.zeros((0, 5))
        R[:, :2] = k[R[:, :2].astype(int)]
        R = R[fresh[R[:, 0].astype(int)] | fresh[R[:, 1].astype(int)]]
        start = {n: b for n, b, f in zip(now.tolist(), begin.tolist(), fresh[begin]) if not f}             # what was found between parts that are still there
        p, q = (np.array([start.get(d["parts"][i], -1) for i in range(len(d["parts"]))], int)[d["rows"][:, c].astype(int)] for c in (0, 2))
        kept = (p >= 0) & (q >= 0)
        R = np.unique(np.concatenate([R, np.column_stack([p + d["rows"][:, 1], q + d["rows"][:, 3], d["rows"][:, 4:]])[kept]]), axis=0)
    if memory:
        a, b = (np.searchsorted(begin, R[:, c].astype(int), "right") - 1 for c in (0, 1))
        os.makedirs(os.path.dirname(memory) or ".", exist_ok=True)
        np.savez_compressed(memory + ".new.npz", gap=gap, parts=now, rows=np.column_stack([a, R[:, 0] - begin[a], b, R[:, 1] - begin[b], R[:, 2:]]) if len(R) else np.zeros((0, 7)))
        os.replace(memory + ".new.npz", memory)
    return R


def near_only(j, W, R):
    """Without the pairs that a player only sees from near: what a game shows within visible_within_m is measured against that distance, not against the whole model."""
    far = np.array([n.get("extras", {}).get("visible_within_m", 0) for n in j.get("nodes", [])], float)
    if not far.any() or not len(R):
        return R
    d = np.maximum(far[W[R[:, 0].astype(int), 0]], far[W[R[:, 1].astype(int), 0]])
    return R[(d == 0) | (np.abs(R[:, 3]) < np.maximum(GAP * d, GAP_MIN))]


def look(path, gap=None, memory=None):
    j, blob = load(path)
    T, W = triangles(j, blob)
    size = size_of(T, path)
    gap = gap or max(GAP * size, GAP_MIN)
    R = near_only(j, W, overlaps(T, gap, W[:, 0]) if KIT.search(path) else remembered(T, W, gap, memory) if len(T) else overlaps(T, gap))
    p, q = R[:, 0].astype(int), R[:, 1].astype(int)
    seen = W[p, 4] != W[q, 4]
    return j, T, W, R[seen], R[~seen], size, gap


def groups(corner, tris):
    """Number of the connected piece each triangle belongs to; corner holds the id of the point at each corner."""
    from scipy.sparse import coo_matrix                                # Blender's own Python, which layers.py runs in, has no scipy
    from scipy.sparse.csgraph import connected_components
    n = len(tris)
    points = corner.max() + 1
    link = coo_matrix((np.ones(n * 3), (np.repeat(np.arange(n), 3), n + corner.ravel())), shape=(n + points, n + points))
    return connected_components(link, directed=False)[1][:n]


def save(path, j, blob):
    text = json.dumps(j, separators=(",", ":"), ensure_ascii=False).encode()
    text += b" " * (-len(text) % 4)
    raw = struct.pack("<III", 0x46546C67, 2, 28 + len(text) + len(blob)) + struct.pack("<II", len(text), 0x4E4F534A) + text + struct.pack("<II", len(blob), 0x004E4942) + bytes(blob)
    with open(path + ".new", "wb") as f:
        f.write(raw)
    os.replace(path + ".new", path)


def fix(path, turns=12):
    j, blob = load(path)
    blob, first = bytearray(blob), None
    T, W = triangles(j, blob)
    if not len(T):
        return
    size = size_of(T, path)
    gap = max(GAP * size, GAP_MIN)
    glow = np.array([max(m.get("emissiveFactor", [0])) > 0 for m in j.get("materials", [])] + [False])
    mats = {}
    for i, n in enumerate(j["nodes"]):
        for c in n.get("children", []):
            mats[c] = i
    def world(i):
        m = matrix(j["nodes"][i])
        while i in mats:
            i = mats[i]
            m = matrix(j["nodes"][i]) @ m
        return m
    copies, start_at, settled = {}, {}, {}
    for i, n in enumerate(j["nodes"]):
        if "mesh" in n:
            copies.setdefault(n["mesh"], []).append(np.eye(3) if "skin" in n else world(i)[:3, :3])
    R = near_only(j, W, overlaps(T, gap * 1.2, W[:, 0] if KIT.search(path) else None))  # most files are clean already, and then there is nothing to prepare
    if (W[R[:, 0].astype(int), 4] == W[R[:, 1].astype(int), 4]).all():
        return
    pairs = close_pairs(T, gap * LIMIT, W[:, 0] if KIT.search(path) else None)
    pairs = pairs[W[pairs[:, 0], 4] != W[pairs[:, 1], 4]]
    for turn in range(turns + 1):
        T, W = triangles(j, blob)
        R = near_only(j, W, overlaps(T, gap * 1.2, pairs=pairs))                    # a little stricter than the check
        R = R[W[R[:, 0].astype(int), 4] != W[R[:, 1].astype(int), 4]]
        if first is None:
            first = len(R)
        if not len(R):
            break
        if turn == turns:                                             # slivers that nothing settles and that are fully covered: gone
            for t in np.unique(R[(R[:, 4] == 1) & (R[:, 2] < (size * 2e-3) ** 2), 0]).astype(int):
                prim = j["meshes"][W[t, 1]]["primitives"][W[t, 2]]
                if "indices" in prim:
                    a = j["accessors"][prim["indices"]]
                    v = j["bufferViews"][a["bufferView"]]
                    I = np.frombuffer(blob, KIND[a["componentType"]], a["count"], v.get("byteOffset", 0) + a.get("byteOffset", 0))
                    I[W[t, 3] * 3:W[t, 3] * 3 + 3] = I[W[t, 3] * 3]
            break
        if turn in (4, 8):                                            # copies of one mesh can need different moves: these get a mesh of their own
            V = None
            for i in np.unique(W[R[:, :2].astype(int).ravel(), 0]):
                m = j["nodes"][i]["mesh"]
                if len(copies[m]) > 1:
                    own = json.loads(json.dumps(j["meshes"][m]))
                    for k, prim in enumerate(own["primitives"]):
                        P = values(j, blob, prim["attributes"]["POSITION"]).astype("<f4")
                        blob += b"\0" * (-len(blob) % 4)
                        j["bufferViews"].append(dict(buffer=0, byteOffset=len(blob), byteLength=P.nbytes))
                        blob += P.tobytes()
                        j["accessors"].append(dict(bufferView=len(j["bufferViews"]) - 1, componentType=5126, count=len(P), type="VEC3", min=P.min(0).tolist(), max=P.max(0).tolist()))
                        prim["attributes"]["POSITION"] = len(j["accessors"]) - 1
                        if (m, k) in start_at:
                            start_at[len(j["meshes"]), k] = start_at[m, k].copy()
                    j["buffers"][0]["byteLength"] = len(blob)
                    j["meshes"].append(own)
                    j["nodes"][i]["mesh"] = len(j["meshes"]) - 1
                    copies[m].pop()
                    copies[len(j["meshes"]) - 1] = [np.eye(3) if "skin" in j["nodes"][i] else world(i)[:3, :3]]
            T, W = triangles(j, blob)
        X = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
        A = np.linalg.norm(X, axis=1)
        N = X / np.maximum(A, 1e-30)[:, None]
        spot = np.unique(np.round(T.reshape(-1, 3) / (size * 1e-7 + 1e-6)).astype(np.int64), axis=0, return_inverse=True)[1].reshape(-1, 3)
        node = np.unique(spot + W[:, :1] * (spot.max() + 1), return_inverse=True)[1].reshape(-1, 3)
        whole = groups(node, T)                                       # objects: joined pieces of one node, whatever their material
        bulk = np.bincount(whole, A)
        part = np.unique(W[:, 0] * 1000 + W[:, 2], return_inverse=True)[1]
        facing = np.unique(np.round(N * 50).astype(int), axis=0, return_inverse=True)[1].ravel()
        flat = np.unique(np.column_stack([part.repeat(3), facing.repeat(3), spot.ravel()]), axis=0, return_inverse=True)[1].reshape(-1, 3)
        patch = groups(flat, T)                                       # flat patches of one material
        area = np.bincount(patch, A)
        p, q, h = R[:, 0].astype(int), R[:, 1].astype(int), R[:, 3]
        gp, gq = glow[W[p, 4]], glow[W[q, 4]]
        up = np.where(gp != gq, gp, np.where(np.abs(h) > gap * .1, h > 0, np.where(whole[p] != whole[q], bulk[whole[p]] < bulk[whole[q]], area[patch[p]] <= area[patch[q]])))
        piece = groups(np.unique(np.column_stack([part.repeat(3), spot.ravel()]), axis=0, return_inverse=True)[1].reshape(-1, 3), T)
        a, b = piece[p], piece[q]                                     # surfaces that cross within a hair: one and the same piece is on top everywhere
        duo, which = np.unique(np.column_stack([np.minimum(a, b), np.maximum(a, b)]), axis=0, return_inverse=True)
        which = which.ravel()
        vote = np.bincount(which, R[:, 2] * np.where(up == (a < b), 1, -1))
        mass = np.bincount(piece, A)
        for k, (x, y) in enumerate(duo.tolist()):                     # what stands on something far larger than itself is on top: a yard on its hill
            settled.setdefault((x, y), vote[k] >= 0 if max(mass[x], mass[y]) < 30 * min(mass[x], mass[y]) else bool(mass[x] < mass[y]))
        choice = np.array([settled[x, y] for x, y in duo.tolist()])[which] == (a < b)
        up = np.where((np.abs(h) > gap * .6) & (turn < 2) | (a == b), up, choice)
        over, under = np.where(up, patch[p], patch[q]), np.where(up, patch[q], patch[p])
        sink = turn % 4 == 3                                          # lifting didn't settle these: push the lower one in
        if sink:
            over, under = under, over
        E = np.unique(np.column_stack([over, under]), axis=0)
        level = np.zeros(patch.max() + 1, int)
        for _ in range(3):
            new = np.zeros_like(level)
            np.maximum.at(new, E[:, 0], level[E[:, 1]] + 1)
            level = np.maximum(level, new)
        order, start = np.argsort(patch, kind="stable"), np.append(0, np.cumsum(np.bincount(patch)))
        done, points = set(), {}
        first_of = {(a, b): c for (a, b), c in zip(*(lambda u: (map(tuple, u[0].tolist()), u[1].tolist()))(np.unique(W[:, [0, 2]], axis=0, return_index=True)))}
        for g in np.flatnonzero(level):
            t = order[start[g]:start[g + 1]]
            i, m, k = W[t[0], :3]
            key = (m, k, W[t, 3].min())
            if key in done:
                continue                                              # another copy of the same mesh
            done.add(key)
            at = np.eye(4) if "skin" in j["nodes"][i] else world(i)
            n = (N[t] * A[t][:, None]).sum(0)
            n /= np.linalg.norm(n)
            step = np.linalg.solve(at[:3, :3], n * gap * (-3 if sink else 3) * level[g] * (1 + .37 * (turn % 3)))
            prim = j["meshes"][m]["primitives"][k]
            a = j["accessors"][prim["attributes"]["POSITION"]]
            v = j["bufferViews"][a["bufferView"]]
            V = np.ndarray((a["count"], 3), "<f4", blob, v.get("byteOffset", 0) + a.get("byteOffset", 0), (v.get("byteStride", 12), 4))
            if (i, k) not in points:
                f = values(j, blob, prim["indices"]).reshape(-1, 3).astype(int) if "indices" in prim else np.arange(len(V)).reshape(-1, 3)
                spots = np.unique(V + 0, axis=0, return_inverse=True)[1].ravel()          # the corner points, whichever vertices sit on them
                facing_ = np.zeros((len(V), 3))
                here = np.arange(first_of[i, k], first_of[i, k] + len(f))
                np.add.at(facing_, f.ravel(), np.repeat(N[here] * A[here][:, None], 3, axis=0))
                facing_ /= np.maximum(np.linalg.norm(facing_, axis=1), 1e-30)[:, None]
                points[i, k] = f, spots, np.argsort(spots, kind="stable"), np.append(0, np.cumsum(np.bincount(spots))), facing_
            f, spots, by, begin, facing_ = points[i, k]
            move = np.concatenate([by[begin[c]:begin[c + 1]] for c in np.unique(spots[f[W[t, 3]]])])
            move = move[facing_[move] @ n > -.5]                      # parts that touch back to back share points: leave the other side alone
            if not len(move):
                continue
            V0 = start_at.setdefault((m, k), V.copy())
            new = V[move] + step.astype("<f4")
            far = max(np.linalg.norm((new - V0[move]) @ c.T, axis=1).max() for c in copies[m])
            if far > gap * LIMIT:
                continue
            V[move] = new
            a["min"], a["max"] = V.min(0).tolist(), V.max(0).tolist()
    if first:
        save(path, j, blob)


def report(path, mend=False, memory=None):
    start = time.time()
    try:
        if mend:
            fix(path)
        j, T, W, R, same, size, gap = look(path, memory=memory)
    except Exception as e:
        return path, f"FAILED {type(e).__name__}: {e}", True, 0, time.time() - start
    names = {}
    for a, b, area, *_ in R:
        k = tuple(sorted((j["nodes"][W[int(a), 0]].get("name", "?"), j["nodes"][W[int(b), 0]].get("name", "?"))))
        names[k] = names.get(k, 0) + area
    worst = ", ".join(" on ".join(dict.fromkeys(k)) + f" {v:.3g} m2" for k, v in sorted(names.items(), key=lambda x: -x[1])[:3])
    # what is left may add up to a speck nobody can see: a 2000th of the model across, or 5 mm
    return path, f"{len(R)} pairs, {R[:, 2].sum():.3g} m2, same color {len(same)}, exact {int((np.abs(R[:, 3]) < gap * .05).sum())} (size {size:.4g} m, {len(T)} triangles) {worst}", R[:, 2].sum() > max((size * 5e-4) ** 2, 2.5e-5), len(R), time.time() - start


MANY = 200000                                                         # triangles that are quick enough to check here


def published():
    """Every model on the site, by the list tools/showcase/models.py makes. Planets and nebulae are built from shells and cards on purpose."""
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    found = json.load(open(os.path.join(root, "downloads", "models", "models.json"), encoding="utf-8"))
    return {os.path.join(root, m["file"]): m["sum"] for m in found if m["kind"] not in ("world", "nebula")}


def report_there(files, mend, full):
    """The same as report() for all files, on GitHub's runners."""
    import farm
    said = {}
    jobs = [dict(script="tools/zfight.py", args=["--fix"] * mend + ["--here", "--memory", "last.npz" if len(files) == 1 else f"last/{i}.npz", farm.place(f)], files={farm.place(f): f},
                 out={**({farm.place(f): f} if mend else {}), **({} if full else {"last.npz" if len(files) == 1 else f"last/{i}.npz": memory_of(f)})}, fine=[0, 1], threads=1, cost=how_many(f)) for i, f in enumerate(files)]
    bad = farm.run("flicker", jobs, said=said)
    for i, f in enumerate(files):
        line = next((x for x in said.get(i, "").splitlines() if x.startswith(("FIX ", "OK  "))), "")
        if i in bad or not line:
            yield f, f"FAILED on the other computer: {bad.get(i, 'no answer')}", True, 0, 0
        else:
            yield f, line.split(".glb ", 1)[1].rsplit(" [", 1)[0], line.startswith("FIX"), 0, 0


def how_many(path, memory=None):
    """The triangles of a model, or only those that have to be compared again."""
    j, blob = load(path)
    if memory and os.path.exists(memory) and not KIT.search(path):
        T, W = triangles(j, blob)
        return int(news(T, W, max(GAP * size_of(T, path), GAP_MIN), memory)[0].sum())
    return sum(j["accessors"][p["indices"] if "indices" in p else p["attributes"]["POSITION"]]["count"] // 3 for m in j.get("meshes", []) for p in m["primitives"])


def main(args):
    mend, full, sums, old = "--fix" in args, "--full" in args or "--published" in args, {}, {}
    mine = args.pop(args.index("--memory") + 1) if "--memory" in args else None
    memory = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "downloads", "zfight.json")
    if "--published" in args:                                          # models that passed before and haven't changed are skipped
        sums = published()
        rule = hashlib.md5(open(os.path.abspath(__file__), "rb").read().split(b"def published")[0]).hexdigest()[:8]
        old = set(json.load(open(memory))) if os.path.exists(memory) else set()
        files = [f for f, s in sums.items() if f"{rule} {s}" not in old]
    else:
        files = [f for a in args if not a.startswith("--") for f in ([f for f in sorted(glob.glob(os.path.join(a, "**", "*.glb"), recursive=True)) if not re.search(r"_LOD\d\.glb$", f)] if os.path.isdir(a) else [a])]
    failed = 0
    files.sort(key=os.path.getsize, reverse=True)                      # the slow ones first
    away = "--here" not in args and ({"--farm", "--there"} & set(args) or sum(how_many(f, None if full or mend else memory_of(f)) for f in files) > MANY)
    with ProcessPoolExecutor(min(6, len(files) or 1)) as ex:
        for path, text, bad, count, took in report_there(files, mend, full) if away else (x.result() for x in as_completed([ex.submit(report, f, mend, mine or (None if full else memory_of(f))) for f in files])):
            failed += bad
            if bad or not sums:
                print("FIX " if bad else "OK  ", path.replace("\\", "/"), text, f"[{took:.0f} s]", flush=True)
            elif not mend:
                old.add(f"{rule} {sums[path]}")
    if sums and not mend:
        json.dump(sorted(old), open(memory, "w"))
    print(f"FLICKER {failed} of {len(files)} models checked have surfaces that flicker" + (f", {len(sums) - len(files)} unchanged ones passed before" if sums else ""), flush=True)
    return failed


if __name__ == "__main__":
    sys.exit(1 if main(sys.argv[1:]) else 0)
