"""Keeps the legs under the clothes in every clip of a finished person.

    python tools/clear.py <person.glb> [--check]     after folds.py and before sway.py; --check changes nothing and only measures

The fold shapes of sew.py are fitted to the poses that cloth was hung in. Every body moves a little differently, so a thigh can still come through the front of a tunic
or sweater in a crouch or a climb. This looks at each body clip, finds where the skirt lies closer than CLEAR to the trousers, and moves the fold shape that is at work there
outward by what is missing, softly spread over the cloth around it. Pockets and buttons go along. At the belt nothing moves: there, in the bend of the hip, belly and
thigh press against each other and nobody can see it, so those points are only counted.
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True
import folds  # noqa: E402
import movement as mv  # noqa: E402
import sway  # noqa: E402
from movement import C, Glb  # noqa: E402

CLEAR = .0035                                    # meters between trousers and the cloth over them
LOOKS, PASSES = 9, 3                             # moments of each clip that are looked at, and rounds
LEAST = .25                                      # a shape has to be at work at least this much to be changed
MOST, ALL = .020, .050                           # the farthest that one round moves a shape, and all rounds together


class Cloth:
    """One garment, its seams closed: points that lie on each other are one point here."""

    def __init__(self, g, node):
        self.node, self.mesh = node, g.j["meshes"][g.j["nodes"][node]["mesh"]]
        V, J, W, F, moves, at = [], [], [], [], [], 0
        for p in self.mesh["primitives"]:
            q = p["attributes"]
            V.append(g.floats(q["POSITION"]) @ C.T)
            J.append(g.array(q["JOINTS_0"]).astype(int))
            W.append(g.floats(q["WEIGHTS_0"]))
            F.append(g.array(p["indices"]).ravel().astype(int).reshape(-1, 3) + at)
            moves.append([folds.read(g, t["POSITION"]) @ C.T for t in p.get("targets", [])])
            at += len(V[-1])
        self.sizes = [len(v) for v in V]
        V, J, W, F = map(np.concatenate, (V, J, W, F))
        _, first, same = np.unique(np.round(V, 5), axis=0, return_index=True, return_inverse=True)
        self.same = same.ravel()
        F = self.same[F]
        self.F = F[(F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 0] != F[:, 2])]
        self.V, self.J, self.W = V[first], J[first], W[first]
        self.moves = [np.concatenate(q)[first] for q in zip(*moves)]
        self.names = self.mesh.get("extras", {}).get("targetNames", [])
        self.add = [np.zeros_like(self.V) for _ in self.moves]

    def weights(self, g, a, t):
        for c in a["channels"]:
            if c["target"].get("node") == self.node and c["target"]["path"] == "weights":
                s = a["samplers"][c["sampler"]]
                y = g.floats(s["output"]).reshape(-1, len(self.moves))
                return np.stack([np.interp(t, g.floats(s["input"])[:, 0], y[:, j]) for j in range(len(self.moves))], 1)
        return np.zeros((len(t), len(self.moves)))

    def pose(self, rig, D, X, w):
        """Its points in one moment, and how each of them is turned there."""
        q = self.V + sum(((self.moves[j] + self.add[j]) * w[j] for j in range(len(w)) if w[j] > 1e-3), np.zeros_like(self.V))
        turn = np.einsum("vk,vkij->vij", self.W, D[self.J])
        return np.einsum("vij,vj->vi", turn, q) + (self.W[:, :, None] * (X[self.J] - np.einsum("vkij,vkj->vki", D[self.J], rig.P[self.J]))).sum(1), turn

    def store(self, g):
        """Writes the changed shapes back, with new light on them."""
        at = np.r_[0, np.cumsum(self.sizes)]
        for p, a, b in zip(self.mesh["primitives"], at, at[1:]):
            for j, t in enumerate(p.get("targets", [])):
                if np.abs(self.add[j]).max() > 0:
                    t["POSITION"] = folds.sparse(g, ((self.moves[j] + self.add[j])[self.same[a:b]] @ C).astype(np.float32))
                t.pop("NORMAL", None)
        folds.light(g, self.mesh)


def under(P, V, F):
    """The triangle of the cloth that each point lies on, and how much of each of its corners: three points and their shares."""
    from scipy.spatial import cKDTree
    A, B, C_ = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
    _, near = cKDTree((A + B + C_) / 3).query(P, 12)
    a, u, v, p = A[near], (B - A)[near], (C_ - A)[near], P[:, None] - A[near]
    uu, uv, vv, pu, pv = (u * u).sum(2), (u * v).sum(2), (v * v).sum(2), (p * u).sum(2), (p * v).sum(2)
    d = uu * vv - uv * uv + 1e-18
    s, t = ((vv * pu - uv * pv) / d).clip(0, 1), ((uu * pv - uv * pu) / d).clip(0, 1)
    both = np.maximum(s + t, 1)
    s, t = s / both, t / both
    far = np.linalg.norm(p - u * s[..., None] - v * t[..., None], axis=2)
    best, row = far.argmin(1), np.arange(len(P))
    s, t = s[row, best], t[row, best]
    return F[near[row, best]], np.stack([1 - s - t, s, t], 1)[:, :, None]


def main(path, check):
    from scipy.sparse import coo_matrix, diags
    from scipy.spatial import cKDTree
    g = Glb(path)
    rig = mv.Rig(g, dict(mv.DEFAULTS))
    of = {g.j["meshes"][n["mesh"]].get("name"): i for i, n in enumerate(g.j["nodes"]) if "mesh" in n}
    if "Tunic" not in of or "Trousers" not in of:
        print("CLEAR", os.path.basename(path), "has no tunic over trousers")
        return
    top, legs = Cloth(g, of["Tunic"]), Cloth(g, of["Trousers"])
    arms = [k for k, b in enumerate(rig.names) if b.startswith(("upper_arm", "forearm", "hand", "shoulder"))]
    skirt = np.flatnonzero(((np.isin(top.J, arms) * top.W).sum(1) < .05) & (top.V[:, 2] < rig.p("spine")[2] + .02))
    E = np.concatenate([top.F[:, [0, 1]], top.F[:, [1, 2]], top.F[:, [2, 0]]])
    A = coo_matrix((np.ones(2 * len(E)), (np.r_[E[:, 0], E[:, 1]], np.r_[E[:, 1], E[:, 0]])), (len(top.V),) * 2).tocsr()
    A.data[:] = 1
    A = diags(1 / np.maximum(np.asarray(A.sum(1)).ravel(), 1)) @ A
    mid = top.V[skirt][:, :2].mean(0)
    N0 = folds.normals(top.V, top.F)
    face = skirt[((top.V[skirt][:, :2] - mid) * N0[skirt][:, :2]).sum(1) > 0]          # the outside of the cloth; its turned edge follows it
    inner = np.setdiff1d(skirt, face)
    belt = rig.p("spine")[2] - .012              # nothing moves at the belt, and all of it only a hand's breadth below
    fade = np.zeros((len(top.V), 1))
    fade[skirt, 0] = np.clip((belt - .025 - top.V[skirt][:, 2]) / .060, 0, 1)
    fade = fade * fade * (3 - 2 * fade)
    _, lead = cKDTree(top.V[face]).query(top.V[inner])
    hips = rig.ids[rig.at["hips"]]
    low = top.V[face][:, 2] < belt - .045         # below the bend of the hip, where it would be seen
    clips = []
    for a in g.j["animations"]:
        if any(c["target"].get("node") == hips for c in a["channels"]):
            t, D, X = sway.places(g, rig, a)
            f = np.unique(np.linspace(0, len(t) - 1, LOOKS).round().astype(int))
            clips.append((a["name"], D[f], X[f], top.weights(g, a, t)[f], legs.weights(g, a, t)[f]))
    fine = set()
    for lap in range(1 if check else PASSES + 1):
        worst, want = {}, [np.zeros_like(top.V) for _ in top.moves]
        for name, D, X, w, u in clips:
            if name in fine and lap < PASSES:    # what was right at first is looked at again at the end
                continue
            for f in range(len(D)):
                L, _ = legs.pose(rig, D[f], X[f], u[f])
                T, turn = top.pose(rig, D[f], X[f], w[f])
                LN = folds.normals(L, legs.F)
                d, i = cKDTree(L).query(T[face], workers=4)
                out = ((T[face] - L[i]) * LN[i]).sum(1)
                beside = np.sqrt(np.maximum(d * d - out * out, 0))
                TN = folds.normals(T, top.F)[face]
                need = np.where((beside < .008) & (out > -.045) & ((TN * LN[i]).sum(1) > .1), CLEAR - out, 0).clip(0, None)
                bare = (need > CLEAR + .001) & low       # a millimeter and more under the trousers' surface
                old = worst.get(name, (0, 0.0))
                worst[name] = max(old[0], int(bare.sum())), max(old[1], float((need[bare] - CLEAR).max()) * 1000 if bare.any() else 0.0)
                j = int(np.argmax(w[f])) if len(w[f]) else 0
                if need.max() <= 0 or w[f][j] < LEAST:
                    continue
                go, on = np.zeros_like(top.V), np.zeros((len(top.V), 1))
                go[face] = np.einsum("vji,vj->vi", turn[face], LN[i] * need.clip(0, MOST)[:, None]) / max(w[f][j], .5)
                on[face, 0] = need > 0
                for _ in range(14):              # one soft swell: the mean of what is missing nearby, fading out over the cloth around it
                    go, on = (go + A @ go * 2) / 3, (on + A @ on * 2) / 3
                go *= np.minimum(1, 2.2 * on) / np.maximum(on, 1e-6) * fade
                go[inner] = go[face[lead]]
                more = np.linalg.norm(go, axis=1) > np.linalg.norm(want[j], axis=1)
                want[j][more] = go[more]
        bad = sorted(((n, *v) for n, v in worst.items() if v[0]), key=lambda v: -v[1])
        print(f"round {lap}: {sum(b[1] for b in bad)} points of the skirt under the trousers, in {len(bad)} of {len(clips)} clips:", ", ".join(f"{n} {k} ({mm:.0f} mm)" for n, k, mm in bad[:9]), flush=True)
        if lap == 0:
            fine = {c[0] for c in clips if not worst[c[0]][0]}
        if lap < PASSES and not check:
            for j, q in enumerate(want):
                top.add[j] += q
                size = np.linalg.norm(top.add[j], axis=1, keepdims=True)
                top.add[j] *= np.minimum(1, ALL / np.maximum(size, 1e-9))
    if check:
        return
    shown = ((top.V[:, :2] - mid) * N0[:, :2]).sum(1) > 0
    outer = top.F[shown[top.F].all(1)]
    tree = cKDTree(np.where(shown[:, None], top.V, 9.0))
    for name, i in of.items():                   # what is sewn to the cloth goes with it
        if name.startswith(("Pocket", "Buttons")):
            c = Cloth(g, i)
            at, whole = c.V, np.arange(len(c.V))
            if name.startswith("Buttons"):       # each button is one hard thing
                from scipy.sparse.csgraph import connected_components
                e = np.concatenate([c.F[:, [0, 1]], c.F[:, [1, 2]]])
                _, whole = connected_components(coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), (len(c.V),) * 2), directed=False)
                at = np.stack([np.bincount(whole, c.V[:, x]) for x in range(3)], 1) / np.bincount(whole)[:, None]
            k, part = under(at, top.V, outer)
            _, wide = tree.query(at, 9)
            k, part, wide = k[whole], part[whole], wide[whole]
            off, n0 = c.V - (top.V[k] * part).sum(1), N0[wide].mean(1)
            n0 /= np.linalg.norm(n0, axis=1, keepdims=True) + 1e-12
            for j, n in enumerate(c.names):
                if n in top.names:               # it keeps its place over the cloth, and turns as the cloth turns in that fold
                    q = top.names.index(n)
                    P = top.V + top.moves[q] + top.add[q]
                    n1 = folds.normals(P, top.F)[wide].mean(1)
                    n1 /= np.linalg.norm(n1, axis=1, keepdims=True) + 1e-12
                    v, cos = np.cross(n0, n1), (n0 * n1).sum(1, keepdims=True)
                    turned = off * cos + np.cross(v, off) + v * ((v * off).sum(1, keepdims=True) / (1 + np.maximum(cos, -.9)))
                    c.add[j] = (P[k] * part).sum(1) + turned - c.V - c.moves[j]
            c.store(g)
    top.store(g)
    from retarget import tidy
    g.bin = tidy(g.j, g.bin)
    g.save(path)
    print("CLEAR", os.path.basename(path), f"shapes moved by up to {max(np.linalg.norm(a, axis=1).max() for a in top.add) * 1000:.0f} mm")


if __name__ == "__main__":
    files = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not files:
        sys.exit(__doc__)
    for p in files:
        main(p, "--check" in sys.argv)
