"""Brings a finished person of species.py within the limits of triangles and picture memory, with everything still in place.  python tools/species_slim.py <file.glb> [settings.json]

It only takes points away and moves none. So bones, face shapes, folds, paint and clips stay as they are, and every surface keeps the finish of the full one:
what falls away is what the rest already says. Points stay where shape, paint or movement turns: the lids, the lips, the folds.

  tris     {material, or mesh/material: triangles}; cloth that isn't named shares what is left of ALL
  hair     hair and fur that nobody can see from outside goes first, such as under a collar
  sheets   {picture: (width, height)}; the skin is laid out as a sheet of its own for the head, and one for hands and shoulders
"""
import io
import json
import os
import struct
import sys
import time

import numpy as np
from scipy.sparse import csr_matrix
from scipy.spatial import cKDTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import zfight  # noqa: E402

TRIS = {"Head/Skin": 46000, "Hands/Skin": 12000, "Eyes": 900, "Cornea": 700, "Teeth": 2800, "Tongue": 250}
SHEETS = {"skin_color": (3072, 1536), "skin_normal": (4096, 2048), "skin_orm": (1024, 512), "low_color": (1024, 768), "low_normal": (1024, 768), "low_orm": (256, 192), "teeth": (256, 256), "tongue": (256, 256),
          "lashes": (256, 256), "fur": (1152, 512), "fur_normal": (1152, 512), "strands": (768, 1024), "strands_normal": (768, 1024), "tunic_color": (1024, 1024), "tunic_orm": (1024, 1024),
          "trousers_color": (1024, 1024), "trousers_normal": (1024, 1024), "trousers_orm": (512, 512), "leather_color": (512, 512), "leather_normal": (512, 512), "leather_orm": (512, 512)}
REST = 512                                                                 # any other picture of cloth
ALL = 198000                                                               # triangles of a whole person
SAY = False
SOFT = ("Fur", "Hair", "Brows", "Lashes")
CUT = .5385                                                                # on the skin's picture, the head ends above this line; hands and shoulders lie below


def unit(a):
    return a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-12)


def main_parts(M, n, scale):
    """The few directions in which the columns of M vary most, so that 27 face shapes cost no more than a few numbers a point."""
    M = M[:, np.abs(M).max(0) > 1e-7]
    if not M.size:
        return np.zeros((len(M), 0))
    C = M.T @ M
    w, v = np.linalg.eigh(C)
    return M @ v[:, np.argsort(-w)[:n]] * scale


def fewer(V, N, U, more, F, most, care=None):
    """Triangles of F that are left when points go one after another into a neighbor, the least missed first. V, N, U: points, normals, UVs. more: whatever else has to stay smooth, in meters.
    care: how much more a mistake counts at each point; those above 100 stay."""
    _, same = np.unique(np.round(V * 1e6).astype(np.int64), axis=0, return_inverse=True)
    same = same.ravel()
    n = same.max() + 1
    first = np.zeros(n, int)
    first[same[::-1]] = np.arange(len(same))[::-1]
    F = F[(same[F[:, 0]] != same[F[:, 1]]) & (same[F[:, 1]] != same[F[:, 2]]) & (same[F[:, 2]] != same[F[:, 0]])]
    T = same[F]
    held = np.bincount(same, minlength=n) > 1                              # seams stay
    e = np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), 1)
    key, count = np.unique(e[:, 0].astype(np.int64) * n + e[:, 1], return_counts=True)
    for k in (key // n, key % n):
        held[k[count != 2]] = True                                         # and so do open edges
    if care is not None:
        held[same[care > 100]] = True
    P = V[first]
    size = np.median(np.linalg.norm(P[T[:, 0]] - P[T[:, 1]], axis=1))
    A = np.concatenate([V, N * size * .55, more], 1)[first]
    duv = U[F[:, 1]] - U[F[:, 0]]
    d3 = np.linalg.norm(V[F[:, 1]] - V[F[:, 0]], axis=1)
    A = np.concatenate([A, U[first] * np.median(d3 / np.maximum(np.linalg.norm(duv, axis=1), 1e-9)) * .35], 1)
    A = (A - A.mean(0)).astype(np.float64)
    m = A.shape[1]
    p, q, r = A[T[:, 0]], A[T[:, 1]], A[T[:, 2]]
    area = .5 * np.linalg.norm(np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]]), axis=1)
    if care is not None:
        area = area * care[F].max(1)
    e1 = unit(q - p)
    e2 = unit(r - p - ((r - p) * e1).sum(1)[:, None] * e1)
    a1, a2 = (p * e1).sum(1), (p * e2).sum(1)
    Q, B, C = np.zeros((n, m * (m + 1) // 2), np.float32), np.zeros((n, m)), np.zeros(n)
    i, j = np.triu_indices(m)
    for s in range(0, len(T), 20000):
        g = slice(s, s + 20000)
        k_ = len(T[g])
        to = csr_matrix((np.ones(3 * k_, np.float32), (T[g].T.ravel(), np.tile(np.arange(k_), 3))), (n, k_))
        K = ((i == j) - e1[g][:, i] * e1[g][:, j] - e2[g][:, i] * e2[g][:, j]) * area[g][:, None]
        b = (a1[g][:, None] * e1[g] + a2[g][:, None] * e2[g] - p[g]) * area[g][:, None]
        c = ((p[g] ** 2).sum(1) - a1[g] ** 2 - a2[g] ** 2) * area[g]
        Q += to @ K.astype(np.float32)
        B += to @ b
        C += to @ c
    two = np.where(i == j, 1, 2).astype(np.float32)
    alive, rng = F, np.random.default_rng(1)
    while len(alive) > most:
        if SAY:
            print(time.strftime('%X'), len(alive), flush=True)
        T = same[alive]
        e = np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]])
        e = np.unique(np.concatenate([e, e[:, ::-1]]), axis=0)             # every way along every edge
        e = e[~held[e[:, 0]]]
        if not len(e):
            break
        x = A[e[:, 1]]
        cost = np.empty(len(e))
        for s in range(0, len(e), 60000):
            g = slice(s, s + 60000)
            v, y = e[g, 0], x[g]
            cost[g] = np.einsum("ab,ab->a", Q[v], (y[:, i] * y[:, j] * two).astype(np.float32)) + 2 * (B[v] * y).sum(1) + C[v]
        cost = np.maximum(cost, 0) + 1e-14 * np.linalg.norm(P[e[:, 0]] - P[e[:, 1]], axis=1) + 1e-22 * np.arange(len(e))
        # the ring of triangles around each point
        ring = np.argsort(T.ravel(), kind="stable")
        owner = T.ravel()[ring]
        start, stop = np.searchsorted(owner, e[:, 0]), np.searchsorted(owner, e[:, 0], side="right")
        # of each point only its cheapest three ways are tried
        o = np.lexsort((cost, e[:, 0]))
        rank = np.arange(len(o)) - np.searchsorted(e[o, 0], e[o, 0])
        o = o[rank < 3]
        o = o[cost[o] <= np.quantile(cost[o], .15)]
        cnt = stop[o] - start[o]
        who = np.repeat(np.arange(len(o)), cnt)
        tri = ring[np.repeat(start[o], cnt) + np.arange(cnt.sum()) - np.repeat(np.cumsum(cnt) - cnt, cnt)] // 3
        t, v, w = T[tri], e[o[who], 0], e[o[who], 1]
        gone = (t == w[:, None]).any(1)
        new = np.where(t == v[:, None], w[:, None], t)
        n0, n1 = (np.cross(P[a[:, 1]] - P[a[:, 0]], P[a[:, 2]] - P[a[:, 0]]) for a in (t, new))
        l0, l1 = np.linalg.norm(n0, axis=1), np.linalg.norm(n1, axis=1)
        long = np.maximum.reduce([((P[new[:, a]] - P[new[:, b]]) ** 2).sum(1) for a, b in ((0, 1), (1, 2), (2, 0))])
        bad = ~gone & (((n0 * n1).sum(1) < .5 * l0 * l1) | (l1 < .10 * long))
        # a surface stays a surface: the two ends share exactly two neighbors
        links = np.stack([who.repeat(3), t.ravel()], 1)
        links = np.unique(links[links[:, 1] != v.repeat(3)], axis=0)
        ekey = np.unique(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]], T[:, [1, 0]], T[:, [2, 1]], T[:, [0, 2]]]).astype(np.int64) @ np.array([n, 1]))
        ask = links[:, 1].astype(np.int64) * n + e[o[links[:, 0]], 1]
        hit = ekey[np.minimum(np.searchsorted(ekey, ask), len(ekey) - 1)] == ask
        common = np.bincount(links[:, 0], weights=hit, minlength=len(o))
        ok = (np.bincount(who, weights=bad, minlength=len(o)) == 0) & (np.bincount(who, weights=gone, minlength=len(o)) == 2) & (common == 2)
        o = o[ok]
        if not len(o):
            break
        o = o[np.argsort(cost[o])]
        o = o[np.unique(e[o, 0], return_index=True)[1]]                    # one way each
        # of the cheap ones, those that are far enough apart go at once
        best = np.full(n, np.inf)
        turn = np.empty(n)
        turn[e[o, 0]] = rng.random(len(o))
        best[e[o, 0]] = turn[e[o, 0]]
        wide = best
        for _ in range(2):
            lo = wide[T].min(1)
            wide = wide.copy()
            for k in range(3):
                np.minimum.at(wide, T[:, k], lo)
        o = o[turn[e[o, 0]] <= wide[e[o, 0]]]
        o = o[np.argsort(cost[o])][:max(1, (len(alive) - most + 1) // 2)]
        into = np.arange(n)
        into[e[o, 0]] = e[o, 1]
        to = csr_matrix((np.ones(len(o), np.float32), (e[o, 1], np.arange(len(o)))), (n, len(o)))
        Q += to @ Q[e[o, 0]]
        B += to @ B[e[o, 0]]
        C += to @ C[e[o, 0]]
        moved = into[T] != T
        # a point that moves onto a seam takes the copy of it that the triangle beside already uses
        pick = alive.copy()
        pick[moved] = first[into[T][moved]]
        seams = held[into[T]] & moved
        if seams.any():
            copies = np.bincount(same, minlength=n) > 1
            for r_, k in zip(*np.nonzero(seams & copies[into[T]])):
                goal, v = into[T[r_, k]], T[r_, k]
                lo_, hi_ = np.searchsorted(owner, v), np.searchsorted(owner, v, side="right")
                around = ring[lo_:hi_] // 3
                c = alive[around][T[around] == goal]
                pick[r_, k] = c[0]
                if len(set(c)) > 1:                                        # two different looks meet here: this one stays as it is
                    into[v] = v
        undone = into[T] == T
        pick[undone] = alive[undone]
        t = same[pick]
        keep = (t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 2] != t[:, 0])
        if keep.all():
            break
        alive = pick[keep]
    return alive


class Model:
    """A .glb that is taken apart and written anew."""

    def __init__(self, path):
        self.j, self.blob = zfight.load(path)
        self.blob = bytes(self.blob)
        self.name = [m["name"] for m in self.j["materials"]]
        self.new = {}                                                      # accessor: its new values
        self.pic = {}                                                      # picture: its new bytes

    def at(self, i):
        if i in self.new:
            return self.new[i]
        q = self.j["accessors"][i]
        a = zfight.values(self.j, self.blob, i) if "bufferView" in q else np.zeros((q["count"], 3), np.float32)
        if "sparse" in q:
            s, a = q["sparse"], np.array(a)
            k, v = ({"bufferView": s[n]["bufferView"], "byteOffset": s[n].get("byteOffset", 0), "count": s["count"], "componentType": s[n].get("componentType", q["componentType"]), "type": t}
                    for n, t in (("indices", "SCALAR"), ("values", q["type"])))
            own = {**self.j, "accessors": [k, v]}
            a[zfight.values(own, self.blob, 0).ravel().astype(int)] = zfight.values(own, self.blob, 1)
        return a

    def prims(self):
        for m in self.j["meshes"]:
            for p in m["primitives"]:
                if "material" in p:
                    yield m["name"].split("_")[-1], self.name[p["material"]], p

    def own(self, p):
        """Gives this part its points for itself, and only those that it uses."""
        F = self.at(p["indices"]).reshape(-1, 3).astype(int)
        use, F = np.unique(F, return_inverse=True)
        lists = [p["attributes"]] + p.get("targets", [])
        for d in lists:
            for k, i in d.items():
                d[k] = self.copy(i, self.at(i)[use])
        p["indices"] = self.copy(p["indices"], F.reshape(-1))

    def copy(self, i, a):
        q = {k: v for k, v in self.j["accessors"][i].items() if k not in ("sparse", "bufferView", "byteOffset")}
        q["count"] = len(a)
        if "min" in q:
            q["min"], q["max"] = np.atleast_1d(a.min(0)).tolist(), np.atleast_1d(a.max(0)).tolist()
        self.j["accessors"].append(q)
        self.new[len(self.j["accessors"]) - 1] = a
        return len(self.j["accessors"]) - 1

    def save(self, path):
        j, old, views, out = self.j, self.j["bufferViews"], [], bytearray()

        def put(raw, like=None):
            out.extend(b"\0" * (-len(out) % 4))
            views.append({**{k: v for k, v in (like or {}).items() if k in ("target", "byteStride")}, "buffer": 0, "byteOffset": len(out), "byteLength": len(raw)})
            out.extend(raw)
            return len(views) - 1
        used = {}
        names = ("accessors", "images", "textures", "materials")

        def raw_of(k):
            v = old[k]
            return self.blob[v.get("byteOffset", 0):][:v["byteLength"]]

        def take(i):
            if i in used:
                return used[i]
            q = j["accessors"][i]
            if i in self.new:
                a = np.ascontiguousarray(self.new[i], {5126: "<f4", 5125: "<u4", 5123: "<u2", 5121: "u1"}[q["componentType"]])
                q = {k: v for k, v in q.items() if k not in ("sparse", "bufferView", "byteOffset")}
                on = np.flatnonzero(np.abs(a).max(1) > 0) if a.ndim == 2 and "target" not in q and q.get("_moves") else None
                q.pop("_moves", None)
                if on is not None and len(on) * 16 < len(a) * 12:
                    if len(on):
                        small = len(a) < 65536
                        q["sparse"] = dict(count=len(on), indices=dict(bufferView=put(on.astype("<u2" if small else "<u4").tobytes()), componentType=5123 if small else 5125), values=dict(bufferView=put(a[on].tobytes())))
                else:
                    q["bufferView"] = put(a.tobytes(), {"target": 34963 if a.ndim == 1 and q["componentType"] != 5126 else 34962} if on is None else None)
            else:
                q = json.loads(json.dumps(q))
                if "bufferView" in q:
                    q["bufferView"] = shared(q["bufferView"])
                for k in ("indices", "values"):
                    if "sparse" in q:
                        q["sparse"][k]["bufferView"] = shared(q["sparse"][k]["bufferView"])
            acc.append(q)
            used[i] = len(acc) - 1
            return used[i]
        seen, acc = {}, []

        def shared(k):
            if k not in seen:
                seen[k] = put(raw_of(k), old[k])
            return seen[k]
        for m in j["meshes"]:
            for p in m["primitives"]:
                p["indices"] = take(p["indices"])
                p["attributes"] = {k: take(i) for k, i in p["attributes"].items()}
                if "targets" in p:
                    p["targets"] = [{k: take(i) for k, i in t.items()} for t in p["targets"]]
        for s in j.get("skins", []):
            if "inverseBindMatrices" in s:
                s["inverseBindMatrices"] = take(s["inverseBindMatrices"])
        for a in j.get("animations", []):
            for s in a["samplers"]:
                s["input"], s["output"] = take(s["input"]), take(s["output"])
        for i, im in enumerate(j["images"]):
            im["bufferView"] = put(self.pic[i]) if i in self.pic else shared(im["bufferView"])
        j["accessors"], j["bufferViews"] = acc, views
        out.extend(b"\0" * (-len(out) % 4))
        j["buffers"] = [dict(byteLength=len(out))]
        t = json.dumps(j, separators=(",", ":")).encode()
        t += b" " * (-len(t) % 4)
        with open(path, "wb") as f:
            f.write(struct.pack("<4sII", b"glTF", 2, 28 + len(t) + len(out)) + struct.pack("<I4s", len(t), b"JSON") + t + struct.pack("<I4s", len(out), b"BIN\0") + bytes(out))

    def picture(self, i):
        from PIL import Image
        if i in self.pic:
            raw = self.pic[i]
        else:
            v = self.j["bufferViews"][self.j["images"][i]["bufferView"]]
            raw = self.blob[v.get("byteOffset", 0):][:v["byteLength"]]
        return Image.open(io.BytesIO(raw))


def unseen(m, near=.012, px=1100, views=90):
    """Hair that no eye can reach from outside: looked at from all around, in the pose the body stands in. What lies close to something visible stays, for the head turns."""
    import torch
    from species import D, raster
    P, F, soft, n, where = [], [], [], 0, []
    for _, name, p in m.prims():
        v, f = m.at(p["attributes"]["POSITION"]), m.at(p["indices"]).reshape(-1, 3).astype(int)
        if name in ("Cornea",):
            continue
        where.append((p, sum(len(q) for q in F), len(f), name))
        P.append(v), F.append(f + n), soft.append(np.full(len(f), name in SOFT))
        n += len(v)
    P, F, soft = np.concatenate(P), np.concatenate(F), np.concatenate(soft)
    V, T = torch.tensor(P, device=D, dtype=torch.float32), torch.tensor(F, device=D)
    seen = torch.zeros(len(F), dtype=torch.bool, device=D)
    box = P[np.unique(F[soft])]
    for group in ([box[box[:, 1] > box[:, 1].max() - .5]] + [box[(box[:, 1] <= box[:, 1].max() - .5) & (s * box[:, 0] > 0)] for s in (1, -1)]):
        if not len(group):
            continue
        c, r = (group.max(0) + group.min(0)) / 2, np.linalg.norm(group.max(0) - group.min(0)) / 2 + .01
        for k in range(views):
            y = 1 - 2 * (k + .5) / views
            a = k * 2.399963
            z_ = np.array([np.sqrt(1 - y * y) * np.cos(a), y, np.sqrt(1 - y * y) * np.sin(a)])
            x_ = unit(np.cross([0, 1, .001], z_))
            y_ = np.cross(z_, x_)
            R = torch.tensor(np.stack([x_, -y_, -z_], 1) * px / 2 / r, device=D, dtype=torch.float32)
            t, _b = raster((V - torch.tensor(c, device=D, dtype=torch.float32)) @ R + torch.tensor([px / 2, px / 2, 4000.], device=D), T, px, px)
            seen[t[t >= 0].unique()] = True
    seen = seen.cpu().numpy()
    mid = P[F].mean(1)
    far = cKDTree(mid[seen & soft]).query(mid)[0]
    out = {}
    for p, a, k, name in where:
        if name in SOFT:
            out[id(p)] = far[a:a + k] < near
    return out


def slim(path, tris=None, sheets=None):
    from PIL import Image
    tris, sheets = {**TRIS, **(tris or {})}, {**SHEETS, **(sheets or {})}
    m = Model(path)
    j = m.j
    say = {}
    count = lambda p: j["accessors"][p["indices"]]["count"] // 3
    before = sum(count(p) for *_, p in m.prims())
    # hair under the clothes
    for p_id, keep in unseen(m).items():
        p = next(p for *_, p in m.prims() if id(p) == p_id)
        F = m.at(p["indices"]).reshape(-1, 3)
        say["hidden hair"] = say.get("hidden hair", 0) + int((~keep).sum())
        p["indices"] = m.copy(p["indices"], F[keep].reshape(-1))
        m.own(p)
    # the cloth shares what head and hands leave; trousers say less than a coat, and small pieces keep all
    goal = lambda mesh, name, p: min(count(p), tris.get(mesh + "/" + name, tris.get(name, 1 << 30)))      # noqa: E731
    cloth = {name: count(p) * (.75 if mesh == "Trousers" else 1) for mesh, name, p in m.prims() if mesh not in ("Head", "Hands") and name not in tris and count(p) > 10000}
    free = ALL - sum(goal(*q) for q in m.prims() if q[1] not in cloth)
    for name, k in cloth.items():
        tris[name] = int(k * free / sum(cloth.values()))
    # fewer points
    for mesh, name, p in m.prims():
        most = tris.get(mesh + "/" + name, tris.get(name))
        if most is None or count(p) <= most * 1.02 or (mesh == "Head" and name == "Cornea" and count(p) < 600):
            continue
        a = p["attributes"]
        V, N, U = (m.at(a[k]).astype(float) for k in ("POSITION", "NORMAL", "TEXCOORD_0"))
        J, W = m.at(a["JOINTS_0"]).astype(int), m.at(a["WEIGHTS_0"]).astype(float)
        full = np.zeros((len(V), J.max() + 1))
        np.add.at(full, (np.arange(len(V))[:, None], J), W)
        more = [main_parts(full, 5, .05)]
        if p.get("targets"):
            more.append(main_parts(np.concatenate([m.at(t["POSITION"]) for t in p["targets"]], 1).astype(float), *((8, 1.5) if mesh == "Head" else (14, 2.5))))
        F0 = m.at(p["indices"]).reshape(-1, 3).astype(int)
        care = np.ones(len(V))
        others = [m.at(q["attributes"]["POSITION"]) for o, n_, q in m.prims() if o == mesh and q is not p and mesh not in ("Head", "Hands") and "Lining" not in (name, n_)]
        if others:                                                         # one cloth must not come through another that lies on it
            under = count(p) == max(count(q) for o, _, q in m.prims() if o == mesh)
            care += (400 if under else 90) * (cKDTree(np.concatenate(others)).query(V)[0] < .016)
        for t in p.get("targets", []):                                     # where a movement folds the surface it needs its points
            d = m.at(t["POSITION"])
            for a_, b_ in ((0, 1), (1, 2), (2, 0)):
                i_, k_ = F0[:, a_], F0[:, b_]
                bend = (30 if mesh == "Head" else 130) * np.clip(np.linalg.norm(d[i_] - d[k_], axis=1) / np.maximum(np.linalg.norm(V[i_] - V[k_], axis=1), 1e-5) - .5, 0, 1)
                np.maximum.at(care, i_, bend)
                np.maximum.at(care, k_, bend)
        F = fewer(V, N, U, np.concatenate(more, 1), F0, most, care)
        say[mesh + "/" + name] = (count(p), len(F))
        print(mesh, name, count(p), "->", len(F), flush=True)
        p["indices"] = m.copy(p["indices"], F.reshape(-1))
        m.own(p)
    # the skin on two sheets
    skin = m.name.index("Skin")
    look = j["materials"][skin]
    pbr = look["pbrMetallicRoughness"]
    source = lambda t: j["textures"][t["index"]]["source"]
    part = {"color": source(pbr["baseColorTexture"]), "normal": source(look["normalTexture"]), "orm": source(pbr["metallicRoughnessTexture"])}
    low = json.loads(json.dumps(look))
    low["name"] = "Skin_Hands"
    j["materials"].append(low)
    m.name.append(low["name"])
    width, top = .60, .535
    tex = {}
    for k, i in part.items():
        im = m.picture(i).convert("RGB")
        a, b = im.size
        for n, area in (("skin_" + k, (0, 0, a, int(b * CUT))), ("low_" + k, (0, int(b * top), int(a * width), b))):
            q = im.crop(area).resize(sheets[n], Image.LANCZOS)
            if k == "normal":
                x = np.asarray(q, float) / 127.5 - 1
                q = Image.fromarray(((unit(x) + 1) * 127.5).round().clip(0, 255).astype("uint8"))
            o = io.BytesIO()
            q.save(o, "JPEG", quality=93, subsampling=0)
            if n.startswith("skin"):
                m.pic[i] = o.getvalue()
                j["images"][i]["name"] = n
            else:
                j["images"].append(dict(name=n, mimeType="image/jpeg"))
                m.pic[len(j["images"]) - 1] = o.getvalue()
                j["textures"].append(dict(sampler=0, source=len(j["images"]) - 1))
                tex[k] = len(j["textures"]) - 1
    low["pbrMetallicRoughness"]["baseColorTexture"]["index"], low["normalTexture"]["index"] = tex["color"], tex["normal"]
    low["pbrMetallicRoughness"]["metallicRoughnessTexture"]["index"] = tex["orm"]
    if "occlusionTexture" in low:
        low["occlusionTexture"]["index"] = tex["orm"]
    for mesh in j["meshes"]:
        for p in list(mesh["primitives"]):
            if p.get("material") != skin:
                continue
            U = m.at(p["attributes"]["TEXCOORD_0"])
            F = m.at(p["indices"]).reshape(-1, 3).astype(int)
            down = U[F][:, :, 1].mean(1) > CUT
            for on, mat in ((down, len(j["materials"]) - 1), (~down, skin)):
                if not on.any():
                    continue
                q = json.loads(json.dumps(p))
                q["indices"], q["material"] = m.copy(p["indices"], F[on].reshape(-1)), mat
                m.own(q)
                u = m.at(q["attributes"]["TEXCOORD_0"]).astype(float)
                u = np.stack([u[:, 0] / width, (u[:, 1] - top) / (1 - top)], 1) if mat != skin else np.stack([u[:, 0], u[:, 1] / (int(4096 * CUT) / 4096)], 1)
                q["attributes"]["TEXCOORD_0"] = m.copy(q["attributes"]["TEXCOORD_0"], u)
                mesh["primitives"].insert(mesh["primitives"].index(p), q)
            mesh["primitives"].remove(p)
        first = [p for p in mesh["primitives"] if p.get("material") == skin]   # the face is the first part of the head
        if first and mesh["name"].endswith("_Head"):
            mesh["primitives"].remove(first[0])
            mesh["primitives"].insert(0, first[0])
    # smaller pictures
    for i, im in enumerate(j["images"]):
        if i in m.pic:
            continue
        q = m.picture(i)
        goal = sheets.get(im["name"])
        if goal is None:
            f = min(1, REST / min(max(q.size), 2 * min(q.size))) if im["name"] not in ("eye", "tunic_normal") else 1
            goal = tuple(max(4, round(a * f)) for a in q.size)
        if goal[0] >= q.width and goal[1] >= q.height:
            continue
        kind = im["mimeType"][6:].upper()
        if q.mode == "RGBA":                                               # clear pixels don't tint the edge, and strands stay as thick as they were
            a = np.asarray(q, float) / 255
            fa = q.width // goal[0]
            a = a[:goal[1] * fa, :goal[0] * fa].reshape(goal[1], fa, goal[0], fa, 4)
            al = a[..., 3].mean((1, 3))
            c = (a[..., :3] * (a[..., 3:] + 1e-4)).sum((1, 3)) / (a[..., 3:] + 1e-4).sum((1, 3))
            q = Image.fromarray((np.concatenate([c, al[..., None]], -1) * 255).round().astype("uint8"), "RGBA")
        else:
            q = q.resize(goal, Image.LANCZOS)
        o = io.BytesIO()
        q.save(o, kind, **(dict(quality=92, subsampling=0) if kind == "JPEG" else {}))
        m.pic[i] = o.getvalue()
    for *_, p in m.prims():
        for t in p.get("targets", []):
            for i in t.values():
                j["accessors"][i]["_moves"] = i in m.new or None
                if i not in m.new:
                    del j["accessors"][i]["_moves"]
    after, mem = sum(count(p) for *_, p in m.prims()), 0
    hair = sum(count(p) for _, name, p in m.prims() if name in SOFT)
    for i in range(len(j["images"])):
        a, b = m.picture(i).size
        mem += a * b * 4 * 4 / 3 / 2 ** 20
    m.save(path)
    print(f"SLIM {os.path.basename(path)} {before} -> {after} triangles, hair {hair}, pictures {mem:.0f} MB on the card, file {os.path.getsize(path) / 2 ** 20:.1f} MB |", say, flush=True)


if __name__ == "__main__":
    s = json.load(open(sys.argv[2], encoding="utf-8")) if len(sys.argv) > 2 else {}
    slim(sys.argv[1], s.get("tris"), {k: tuple(v) for k, v in s.get("sheets", {}).items()})
