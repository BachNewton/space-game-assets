"""Cuts clothes for any body, before drape.py hangs them as real cloth.

    python tools/tailor.py <folder> trousers|tunic

Reads <folder>/fit.npz, written by person.py. Writes <piece>_cut.npz (the cut) and <piece>_plan.npz (what drape.py needs to hang it). The tunic needs
the trousers hung first.

A garment is cut from a pattern, as a tailor does it: a front, a back, two set-in sleeves and two legs, each a grid of small squares that runs with the thread.
They meet in real seams: shoulder, side, armhole, under the sleeve, inside and outside of the leg, crotch. The pattern is the same for everybody, and only
its size and shape follow the body: so a child, an elder and an officer get the same points, seams and texture coordinates, and share one set of pictures.

"cut" in the person's uniform says what the garment is like. Lengths are for somebody 1.80 m tall and shrink or grow with the body:
    hem       how far the tunic reaches below the belt (.225; up to .30, longer cloth cannot clear the thighs of somebody who sits)            belt     false lets it hang straight (true)
    ease      room between body and cloth, as a factor (1)               collar   its height, 0 for none (.046)
    kind      "sweater", "cardigan", "jacket" or "vest" (a knitted one over a shirt, whose color is "shirt" beside "cloth") for clothes without the uniform's button band, yoke, pocket and cords; "fabric" and "trouser_fabric"
              name a cloth of cloth.py
    sleeve    how far it reaches toward the wrist, 1 is all the way      leg      radius of a trouser leg at the shoe (.058)
"""
import json
import os
import sys

import numpy as np
from scipy.sparse import coo_matrix, diags
from scipy.sparse.linalg import splu
from scipy.spatial import cKDTree

unit = lambda v: v / (np.linalg.norm(v, axis=-1, keepdims=True) + 1e-12)
ease = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
FRONT, SIDE, UP, NECK = 64, 20, 28, 24           # squares across the front (and the back), under one arm, from there to the shoulder, and along half the neckline
LOW, SLEEVE = 76, 92                             # rows from the hem to the armhole, and along the sleeve
LEG, CROTCH, RISE, SHANK = 80, 20, 34, 104       # squares round a leg, of those along the crotch seam, rows above the crotch, rows below it


# ================================================================ the body, and poses
def axis_turn(a, b):
    """The smallest rotation that takes direction a to b."""
    a, b = unit(np.asarray(a, float)), unit(np.asarray(b, float))
    v, c = np.cross(a, b), a @ b
    K = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + K + K @ K / (1 + c)


def about(axis, deg):
    k, a = unit(np.asarray(axis, float)), np.radians(deg)
    K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    return np.eye(3) + np.sin(a) * K + (1 - np.cos(a)) * K @ K


class Body:
    """A person of person.py with their bones. A pose is {bone: rotation against its parent, in the axes of the rest pose}."""

    def __init__(self, folder):
        d = np.load(os.path.join(folder, "fit.npz"), allow_pickle=True)
        self.bones = [str(b) for b in d["bones"]]
        self.V, self.F, self.W = d["body"], d["body_faces"], d["body_weights"]
        self.J = {b: p for b, p in zip(self.bones, d["joints"])}
        self.shoes = (d["shoes"], d["shoes_faces"], d["shoes_weights"], d["shoes_uv"]) if "shoes" in d else None
        self.cut = json.loads(str(d["cut"])) if "cut" in d else {}
        self.parent = {b: self._parent(b) for b in self.bones}
        self.order = []
        while len(self.order) < len(self.bones):
            self.order += [b for b in self.bones if b not in self.order and (self.parent[b] is None or self.parent[b] in self.order)]
        self.tall = float(self.J["head"][2]) / 1.681           # against the captain, who stands 1.85 m

    def _parent(self, n):
        fixed = {"hips": None, "spine": "hips", "chest": "spine", "neck": "chest", "head": "neck"}
        if n in fixed:
            return fixed[n]
        b, s = n[:-2], n[-2:]
        chain = {"shoulder": "chest", "upper_arm": "shoulder" + s, "forearm": "upper_arm" + s, "hand": "forearm" + s, "thigh": "hips", "shin": "thigh" + s, "foot": "shin" + s, "toes": "foot" + s}
        if b in chain:
            return chain[b]
        f, k = b.split("_")
        return f"hand{s}" if k == "01" else f"{f}_{int(k) - 1:02d}{s}"

    def bend(self, pose):
        """Every bone's turn and place: M (bones, 3, 4), which moves a point of the rest pose."""
        D, P = {}, {}
        for b in self.order:
            p, L = self.parent[b], pose.get(b, np.eye(3))
            D[b] = L if p is None else D[p] @ L
            P[b] = self.J[b] if p is None else P[p] + D[p] @ (self.J[b] - self.J[p])
        M = np.stack([np.c_[D[b], P[b] - D[b] @ self.J[b]] for b in self.bones])
        return M, P

    def tailor(self):
        """The pose clothes are cut in: arms hang a little away from the body and bend a little, legs are nearly straight, as when standing at ease."""
        J, pose = self.J, {}
        for s, t in ((1, "L"), (-1, "R")):
            a, f = unit(J["forearm_" + t] - J["upper_arm_" + t]), unit(J["hand_" + t] - J["forearm_" + t])
            pose["upper_arm_" + t] = A = axis_turn(a, [s * .50, -.03, -.865])
            hinge, now = np.cross(a, f), np.degrees(np.arccos(a @ f))
            pose["forearm_" + t] = about(hinge, 24 - now)
            th, sh = unit(J["shin_" + t] - J["thigh_" + t]), unit(J["foot_" + t] - J["shin_" + t])
            pose["thigh_" + t] = B = axis_turn(th, [s * .055, -.11, -1])
            pose["shin_" + t] = B.T @ axis_turn(B @ sh, [s * .030, .045, -1]) @ B
        return pose


def blend(W, M):
    return np.einsum("vb,bij->vij", W, M)


def skin(V, W, M):
    A = blend(W, M)
    return np.einsum("vij,vj->vi", A[:, :, :3], V) + A[:, :, 3]


def unskin(V, W, M):
    A = blend(W, M)
    return np.linalg.solve(A[:, :, :3], (V - A[:, :, 3])[..., None])[..., 0]


def normals(V, F):
    F = np.where(F < 0, F[:, 2:3], F)
    n = np.cross(V[F[:, 2]] - V[F[:, 0]], V[F[:, 3]] - V[F[:, 1]])
    out = np.zeros_like(V)
    for k in range(3):
        out[:, k] = np.bincount(F.ravel(), np.repeat(n[:, k], 4), len(V))
    return unit(out)


class Skin:
    """Points spread densely over some faces of the body, to measure how far cloth is from it."""

    def __init__(self, V, F, step=.004, N=None):
        N = normals(V, F) if N is None else N
        F = np.where(F < 0, F[:, 2:3], F)
        P, Q = [], []
        size = np.linalg.norm(V[F[:, 0]] - V[F[:, 2]], axis=1)
        for n in range(1, 9):
            on = (np.clip(np.ceil(size / 1.4 / step), 1, 8) == n)
            if on.any():
                g = (np.arange(n) + .5) / n
                for a in g:
                    for b in g:
                        w = np.array([(1 - a) * (1 - b), a * (1 - b), a * b, (1 - a) * b])
                        P.append(np.einsum("k,fkj->fj", w, V[F[on]]))
                        Q.append(np.einsum("k,fkj->fj", w, N[F[on]]))
        self.P, self.N = np.concatenate(P), unit(np.concatenate(Q))
        self.tree = cKDTree(self.P)

    def off(self, v, beside=False):
        """Signed distance to the skin and its direction, and how far beside the nearest skin it lies."""
        d, i = self.tree.query(v, workers=2)
        up = ((v - self.P[i]) * self.N[i]).sum(1)
        return (up, self.N[i], np.sqrt(np.maximum(d * d - up * up, 0))) if beside else (up, self.N[i])

    def ray(self, o, d, wide=.006, far=.4):
        """How far skin goes out from o toward d: the furthest sample close to the ray."""
        r = self.P - o
        t = r @ d
        near = (np.linalg.norm(r - t[:, None] * d, axis=1) < wide) & (t > 0) & (t < far)
        return t[near].max() if near.any() else np.nan


# ================================================================ small squares
class Grid:
    """Points and squares under construction. Points that two pieces share are one point."""

    def __init__(self):
        self.V, self.F, self.piece = [], [], []

    def add(self, P):
        P = np.asarray(P, float)
        a = np.arange(len(self.V), len(self.V) + P.reshape(-1, 3).shape[0]).reshape(P.shape[:-1])
        self.V += list(P.reshape(-1, 3))
        return a

    def sheet(self, ids, name, turn=False):
        """Squares between rows of point numbers."""
        a, b, c, d = ids[:-1, :-1].ravel(), ids[:-1, 1:].ravel(), ids[1:, 1:].ravel(), ids[1:, :-1].ravel()
        q = np.stack([a, b, c, d] if not turn else [d, c, b, a], 1)
        self.F += list(q)
        self.piece += [name] * len(q)


def even(P, n, closed=False):
    """A line with its points spread evenly."""
    P = np.asarray(P, float)
    if closed:
        P = np.concatenate([P, P[:1]])
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    t = np.linspace(0, s[-1], n + 1)
    Q = np.stack([np.interp(t, s, P[:, k]) for k in range(P.shape[1])], 1)
    return Q[:-1] if closed else Q


def relax(V, F, skins, off, hold, steps=400, pull=.55, groups=None):
    """Draws cloth tight over the body like a well fitted garment: it spans hollows, and nowhere comes closer than `off`.
    skins: [(Skin, which points may touch it)]. hold: 0 moves freely, 1 stays."""
    F = np.asarray(F)
    E = np.unique(np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 3]], F[:, [3, 0]]]), 1), axis=0)
    n = len(V)
    A = coo_matrix((np.ones(2 * len(E)), (np.r_[E[:, 0], E[:, 1]], np.r_[E[:, 1], E[:, 0]])), (n, n)).tocsr()
    A = diags(1 / np.maximum(np.asarray(A.sum(1)).ravel(), 1)) @ A
    V, free = V.copy(), (1 - hold)[:, None]
    for k in range(steps):
        V += (A @ V - V) * pull * free
        if k % 3 and k < steps - 20:             # measuring is slow, and cloth moves little in one step
            continue
        for s, on in skins:
            d, N = s.off(V[on])
            push = np.clip(off[on] - d, 0, .01)
            V[on] += N * push[:, None] * free[on]
    return V


def weights_from(V, body, P, W, rounds=6, F=None):
    """Bone weights for cloth at V from skin at P, evened out along the cloth."""
    d, i = cKDTree(P).query(V, k=8, workers=2)
    w = 1 / (d + .004) ** 2
    out = (W[i] * (w / w.sum(1, keepdims=True))[..., None]).sum(1)
    if F is not None:
        E = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 3]], F[:, [3, 0]]])
        n = len(V)
        A = coo_matrix((np.ones(2 * len(E)), (np.r_[E[:, 0], E[:, 1]], np.r_[E[:, 1], E[:, 0]])), (n, n)).tocsr()
        A = diags(1 / np.asarray(A.sum(1)).ravel()) @ A
        for _ in range(rounds):
            out = .5 * out + .5 * (A @ out)
    return out


def four(W):
    """At most four bones a point."""
    top = np.argsort(-W, 1)[:, :4]
    keep = np.zeros_like(W)
    np.put_along_axis(keep, top, np.take_along_axis(W, top, 1), 1)
    keep[keep < .01] = 0
    return keep / keep.sum(1, keepdims=True)


# ================================================================ lying flat
def flatten(V, F, start):
    """Lays a piece of cloth flat with as little stretch as possible (as rigid as possible, from a first guess)."""
    used, G = np.unique(F, return_inverse=True)
    G, P, uv = G.reshape(F.shape), V[used], start[used].copy()
    T = np.concatenate([G[:, [0, 1, 2]], G[:, [0, 2, 3]], G[:, [0, 1, 3]], G[:, [1, 2, 3]]])
    a, b, c = P[T[:, 0]], P[T[:, 1]], P[T[:, 2]]
    x = unit(b - a)
    nz = unit(np.cross(b - a, c - a))
    y = np.cross(nz, x)
    L = np.stack([np.zeros((len(T), 2)), np.stack([((b - a) * x).sum(1), np.zeros(len(T))], 1), np.stack([((c - a) * x).sum(1), ((c - a) * y).sum(1)], 1)], 1)
    n, rows, cols, vals, rhs_i, rhs_w = len(P), [], [], [], [], []
    for i, j, k in ((0, 1, 2), (1, 2, 0), (2, 0, 1)):
        u, v = L[:, i] - L[:, k], L[:, j] - L[:, k]
        w = np.clip((u * v).sum(1) / (np.abs(u[:, 0] * v[:, 1] - u[:, 1] * v[:, 0]) + 1e-12), .02, 20) * .5
        I, J_ = T[:, i], T[:, j]
        rows += [I, J_, I, J_]
        cols += [I, J_, J_, I]
        vals += [w, w, -w, -w]
        rhs_i.append((I, J_, L[:, i] - L[:, j], w))
    A = coo_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), (n, n)).tocsc()
    A = A + coo_matrix(([1e-6] * n, (range(n), range(n))), (n, n)).tocsc()
    lu = splu(A)
    for _ in range(40):
        S = np.einsum("tki,tkj->tij", L - L.mean(1, keepdims=True), uv[T] - uv[T].mean(1, keepdims=True))
        turn = np.arctan2(S[:, 0, 1] - S[:, 1, 0], S[:, 0, 0] + S[:, 1, 1])           # the turn that fits best
        R = np.stack([np.cos(turn), -np.sin(turn), np.sin(turn), np.cos(turn)], 1).reshape(-1, 2, 2)
        B = uv * 1e-6
        for I, J_, e, w in rhs_i:
            g = np.einsum("tij,tj->ti", R, e) * w[:, None]
            for m in range(2):
                B[:, m] += np.bincount(I, g[:, m], n) - np.bincount(J_, g[:, m], n)
        uv = np.stack([lu.solve(B[:, k]) for k in range(2)], 1)
    err = np.linalg.norm(uv[T[:, 0]] - uv[T[:, 1]], axis=1) / (np.linalg.norm(a - b, axis=1) + 1e-9)
    return used, uv, err


# ================================================================ the tunic
def parts(body, V, arm):
    """Torso and arms of the posed body as surfaces of their own."""
    W = body.W
    col = lambda *names: W[:, [i for i, b in enumerate(body.bones) if b.startswith(names)]].sum(1)
    a, hand, leg, head = col("upper_arm", "forearm", "hand", "thumb", "index", "middle", "ring", "little"), col("hand", "thumb", "index", "middle", "ring", "little"), col("shin", "foot", "toes"), col("head")
    F = np.where(body.F < 0, body.F[:, 2:3], body.F)
    f = lambda m: m[F].mean(1)
    return f(a), f(hand), f(leg), f(head), F


def tunic(body):
    cut, k = body.cut, body.tall
    M, P = body.bend(body.tailor())
    V = skin(body.V, body.W, M)
    N = normals(V, body.F)
    arm, hand, leg, head, F = parts(body, V, None)
    trunk, limb = Skin(V, F[(arm < .55) & (head < .5)], N=N), {t: Skin(V, F[(arm > .25) & (hand < .8) & ((V[F][:, :, 0].mean(1) > 0) == (t == "L"))], N=N) for t in "LR"}
    whole = Skin(V, F[(hand < .5) & (head < .5)], N=N)
    room = cut.get("ease", 1.0) * (.35 + .65 * k)
    waist = float(P["spine"][2]) - .012 * k
    hem = waist - cut.get("hem", .225) * k
    g = Grid()
    # ---- armholes: a loop round each shoulder joint, in a plane that leans in toward the armpit
    loops, rows = {}, 2 * UP + SIDE
    for s, t in ((1, "L"), (-1, "R")):
        sh = P["upper_arm_" + t]
        c = sh + np.array([-s * .004, 0, -.012]) * k
        nrm = unit(np.array([s * .93, 0, -.37]))
        e1, e2 = np.array([0, -1., 0]), None
        e2 = np.cross(nrm, e1) * s                # up, in the plane
        e2 = e2 if e2[2] > 0 else -e2
        a = np.linspace(0, 2 * np.pi, 120, endpoint=False) - np.pi / 2       # from the bottom by the front to the top and down the back
        d = np.cos(a)[:, None] * e1 + np.sin(a)[:, None] * e2
        r = np.array([whole.ray(c, q, .007 * k, .2 * k) for q in d])
        ok = np.isfinite(r)
        r = np.interp(np.arange(120), np.flatnonzero(ok), r[ok], period=120)
        low = np.exp(-((a + np.pi / 2 + np.pi) % (2 * np.pi) - np.pi) ** 2 / .6 ** 2)
        r = np.minimum(r, .098 * k + .03 * k * low) + (.007 + .014 * low) * k
        for _ in range(8):
            r = (np.roll(r, 1) + 2 * r + np.roll(r, -1)) / 4
        ring = even(c + d * r[:, None], rows, True)
        loops[t] = np.roll(ring, -(rows - SIDE // 2), 0)         # point 0: where the front edge leaves the underarm; the underarm ends the loop
        loops[t] = np.roll(ring, -(SIDE // 2), 0)
    # ---- neckline: a ring round the base of the neck, lower in front
    nk = P["neck"] + np.array([0, .002, -.026]) * k
    a = np.linspace(0, 2 * np.pi, 4 * NECK, endpoint=False)
    tilt = np.array([0, np.cos(.40), np.sin(.40)])               # from front to back
    d = np.sin(a)[:, None] * np.array([1., 0, 0]) - np.cos(a)[:, None] * tilt
    r = np.array([whole.ray(nk, q, .006 * k, .125 * k) for q in d])
    r = np.interp(np.arange(len(a)), np.flatnonzero(np.isfinite(r)), r[np.isfinite(r)], period=len(a))
    for _ in range(14):
        r = (np.roll(r, 1) + 2 * r + np.roll(r, -1)) / 4
    slim = min(r[:6].min(), r[-5:].min(), r[2 * NECK - 5:2 * NECK + 6].min())       # the neck itself, in front and behind: at the sides the shoulders begin
    r = np.clip(r, .050 * k, max(slim * 1.10, .056 * k)) + .0075 * k
    neck = nk + d * r[:, None]                                   # starts in front and runs to his left
    for _ in range(25):                                          # it lies on the shoulders, not in them
        far, up = whole.off(neck)
        neck += up * np.clip(.0070 * k - far, 0, .004)[:, None]
        neck = (np.roll(neck, 1, 0) + 4 * neck + np.roll(neck, -1, 0)) / 6
    nf = even(neck[np.r_[-NECK:NECK + 1]], NECK * 2 // 2 * 1 + 0)        # front half, right to left
    nb = even(neck[np.r_[NECK:3 * NECK + 1]], NECK)[::-1]                # back half, right to left
    sc = (FRONT - NECK) // 2                                     # columns of one shoulder
    top_l, top_r = loops["L"][UP], loops["R"][UP]
    shoulder = lambda end, n0: n0 + (end - n0) * np.linspace(0, 1, sc + 1)[:, None] + np.array([0, 0, .002 * k]) * np.sin(np.linspace(0, np.pi, sc + 1))[:, None]
    topf = np.concatenate([shoulder(top_r, nf[0])[::-1], nf[1:-1], shoulder(top_l, nf[-1])])
    topb = np.concatenate([topf[:sc + 1], nb[1:-1], topf[-sc - 1:]])

    def panel(edge_r, edge_l, top, y):
        """Between the armholes: from the underarm up to shoulder and neck."""
        u, v = np.linspace(0, 1, FRONT + 1)[None, :, None], np.linspace(0, 1, UP + 1)[:, None, None]
        bow = np.sin(np.linspace(0, np.pi, FRONT + 1))[:, None] * np.array([0, y, 0])
        base = edge_r[0] + (edge_l[0] - edge_r[0]) * np.linspace(0, 1, FRONT + 1)[:, None] + bow
        C = (1 - u) * edge_r[:, None] + u * edge_l[:, None] + (1 - v) * base[None] + v * top[None] \
            - ((1 - u) * (1 - v) * edge_r[0] + u * (1 - v) * edge_l[0] + (1 - u) * v * edge_r[-1] + u * v * edge_l[-1])
        return C
    L, R = loops["L"], loops["R"]
    fr = panel(R[:UP + 1], L[:UP + 1], topf, -.07 * k)
    bk = panel(np.r_[R[UP:2 * UP + 1]][::-1], np.r_[L[UP:2 * UP + 1]][::-1], topb, .05 * k)
    front = g.add(fr)
    back = np.zeros((UP + 1, FRONT + 1), int)
    back[:UP] = g.add(bk[:UP])
    back[UP] = np.r_[front[UP, :sc + 1], g.add(bk[UP, sc + 1:-sc - 1]), front[UP, -sc - 1:]]
    under = {t: np.r_[back[0, -1 if t == "L" else 0], g.add(loops[t][2 * UP + 1:]), front[0, -1 if t == "L" else 0]] for t in "LR"}      # from back to front
    g.sheet(front, "front")
    g.sheet(back[:, ::-1], "back")
    # the ring under the arms, from the middle of his right side over the front to the left, and round the back
    ring = np.r_[front[0], under["L"][::-1][1:], back[0][::-1][1:], under["R"][1:-1]]
    n = len(ring)
    top = np.array([g.V[i] for i in ring])
    slab = V[np.unique(F[(arm < .3) & (head < .5)])]
    body_rows = []
    for i in range(1, LOW + 1):
        t = i / LOW
        z = top[:, 2] + (hem - top[:, 2]) * t
        q = slab[np.abs(slab[:, 2] - z.mean()) < .02 * k]
        c = np.array([0, (q[:, 1].max() + q[:, 1].min()) / 2])
        q = q[np.abs(q[:, 0]) < .24 * k]
        rx, ry = np.abs(q[:, 0]).max() + .03 * k, (q[:, 1].max() - q[:, 1].min()) / 2 + .03 * k
        aim = np.arctan2((top[:, 1] - top[:, 1].mean()) / np.ptp(top[:, 1]), top[:, 0] / np.ptp(top[:, 0]))
        e = np.stack([rx * np.cos(aim), c[1] + ry * np.sin(aim)], 1)
        body_rows.append(np.c_[top[:, :2] * (1 - ease(0, .25, t)) + e * ease(0, .25, t), z])
    low = np.concatenate([ring[None], g.add(np.array(body_rows))])
    low_closed = np.c_[low, low[:, :1]]
    g.sheet(low_closed[::-1], "low")
    # ---- sleeves
    sleeves = {}
    for s, t in ((1, "L"), (-1, "R")):
        sh, el, wr, ha = P["upper_arm_" + t], P["forearm_" + t], P["hand_" + t], P["middle_01_" + t]
        ids = np.r_[front[:, -1 if t == "L" else 0], back[:UP, -1 if t == "L" else 0][::-1], under[t][1:-1]]
        loop = np.array([g.V[i] for i in ids])
        end = wr + (wr - el) * (.016 * k / np.linalg.norm(wr - el)) * 1.0 + (wr - el) * (cut.get("sleeve", 1.0) - 1)
        line = even(np.array([sh, sh + (el - sh) * .5, el, el + (end - el) * .5, end]), 200)
        for _ in range(900):
            line[1:-1] = (line[:-2] + 2 * line[1:-1] + line[2:]) / 4
        line = even(line, SLEEVE)
        go = unit(np.gradient(line, axis=0))
        c0 = loop.mean(0)
        d0 = loop - c0
        rows_ = []
        for i in range(1, SLEEVE + 1):
            u = i / SLEEVE
            d = d0 - go[i] * (d0 @ go[i])[:, None]
            # directions spread evenly round the sleeve
            a1 = unit(np.cross(go[i], [0, -1., 0]))
            a2 = np.cross(go[i], a1)
            w = np.unwrap(np.arctan2(d @ a2, d @ a1))
            flat = w[0] + np.sign(w[-1] - w[0]) * np.arange(len(w)) * 2 * np.pi / len(w)
            flat += (w - flat).mean()
            w = w + (flat - w) * ease(0, .5, u)
            rad = (.085 - .030 * u) * k
            full = line[i] + (np.cos(w)[:, None] * a1 + np.sin(w)[:, None] * a2) * rad
            lean = loop + (line[i] - line[0])
            rows_.append(lean + (full - lean) * ease(0, .40, u))
        sl = np.concatenate([ids[None], g.add(np.array(rows_))])
        sleeves[t] = sl
        g.sheet(np.c_[sl, sl[:, :1]], "sleeve_" + t, turn=t == "L")
    V0, G = np.array(g.V), np.array(g.F)
    piece = np.array(g.piece)
    # faces look outward
    for name in np.unique(piece):
        on = piece == name
        q = V0[G[on]]
        nn = np.cross(q[:, 2] - q[:, 0], q[:, 3] - q[:, 1])
        mid = q.mean(1)
        core = mid * 0 + mid.mean(0) if not name.startswith("sleeve") else None
        if core is None:
            t = name[-1]
            ax = np.stack([P["upper_arm_" + t], P["forearm_" + t], P["hand_" + t]])
            line = np.concatenate([ax[0] + (ax[1] - ax[0]) * np.linspace(0, 1, 30)[:, None], ax[1] + (ax[2] - ax[1]) * np.linspace(0, 1, 30)[:, None]])
            core = line[cKDTree(line).query(mid)[1]]
        elif name in ("front", "back"):
            core = mid * [1, 0, 1]
        if ((mid - core) * nn).sum() < 0:
            G[on] = G[on][:, ::-1]
    # ---- drawn to fit
    nv = len(V0)
    isarm = {t: np.zeros(nv, bool) for t in "LR"}
    for t in "LR":
        isarm[t][sleeves[t][1:].ravel()] = True
    armed = isarm["L"] | isarm["R"]
    hold = np.zeros(nv)
    for t in "LR":
        hold[sleeves[t][0]] = 1
    hold[front[UP, sc:-sc]] = hold[back[UP, sc:-sc]] = 1
    z = V0[:, 2]
    hold[low[-1]] = 1
    along = np.zeros(nv)
    for t in "LR":
        along[sleeves[t]] = np.linspace(0, 1, SLEEVE + 1)[:, None]
    off = np.where(armed, .0080 + .0015 * ease(.5, 1, along), np.interp(z, [hem, waist, waist + .16 * k, P["upper_arm_L"][2] - .06 * k, P["upper_arm_L"][2] + .02 * k], [.017, .016, .015, .012, .0065])) * room
    # the hem ring: the body's own outline there, spanned and a little wider
    q = V[np.unique(F[(arm < .3)])]
    q = q[np.abs(q[:, 2] - hem) < .012 * k]
    c = np.array([0, (q[:, 1].max() + q[:, 1].min()) / 2])
    ang = np.linspace(-np.pi, np.pi, 181)
    sup = np.array([(q[:, :2] - c) @ [np.cos(b), np.sin(b)] for b in ang]).max(1)           # how far the outline reaches each way
    hull = np.array([min(h / max(np.cos(b - b2), 1e-3) for b2, h in zip(ang, sup) if np.cos(b - b2) > .2) for b in ang])
    hull = hull + (.020 if "belt" not in cut or cut["belt"] else .010) * room
    hv = V0[low[-1], :2] - c
    V0[low[-1], :2] = c + unit(hv) * np.interp(np.arctan2(hv[:, 1], hv[:, 0]), ang, hull)[:, None]
    for t in "LR":                               # the cuff ring is round
        r = sleeves[t][-1]
        c = V0[r].mean(0)
        V0[r] = c + unit(V0[r] - c) * (.0395 * k * (.6 + .4 * room))
        hold[r] = 1
    skins = [(trunk, np.flatnonzero(~armed))] + [(limb[t], np.flatnonzero(isarm[t])) for t in "LR"]
    fit = relax(V0, G, skins, off, hold, 500)
    # it hangs straight from chest to belt and from the shoulder blades down, instead of following the body into every hollow
    full = np.concatenate([low[::-1][:-1], ring[None]])
    columns = [np.r_[full[:, c], front[1:UP // 2, c]] for c in range(FRONT + 1)] + [np.r_[full[:, FRONT + SIDE + FRONT - c], back[1:UP // 2 + 4, c]] for c in range(FRONT + 1)]
    columns += [full[:, c] for c in range(FRONT + 1, FRONT + SIDE)] + [full[:, c] for c in range(2 * FRONT + SIDE + 1, n)]
    mid_y = float(np.mean(fit[low[LOW // 2]][:, 1]))
    for ids in columns:
        p = fit[ids]
        out = unit((p[len(p) // 2] - [0, mid_y, 0]) * [1, 1, 0])
        z_, far = p[:, 2], (p - [0, mid_y, 0]) @ out
        on = np.flatnonzero(z_ > waist - .01 * k)
        hull = [on[0]]
        for i in on[1:]:
            while len(hull) > 1 and (far[hull[-1]] - far[hull[-2]]) * (z_[i] - z_[hull[-2]]) <= (far[i] - far[hull[-2]]) * (z_[hull[-1]] - z_[hull[-2]]):
                hull.pop()
            hull.append(i)
        want = np.interp(z_[on], z_[hull], far[hull])
        fit[ids[on]] += out * ((want - far[on]) * .95)[:, None]
        down = np.flatnonzero(z_ <= waist)[::-1]                 # and the skirt falls straight from where the hips are widest
        fit[ids[down]] += out * ((np.maximum.accumulate(far[down]) - far[down]) * .9)[:, None]
    fit = relax(fit, G, skins, off, hold, 20, .5)
    for t in "LR":                               # a soft edge between held and free
        hold[sleeves[t][0]] = .0
    fit = relax(fit, G, skins, off, hold, 12, .3)
    # ---- flat pieces: front and back with half of each side, and the sleeves
    col = np.zeros(nv, int) - 1
    front_cols = np.zeros(len(G), bool)
    q = fit[G].mean(1)
    nlow = piece == "low"
    lowcol = {int(v): c for row in low for c, v in enumerate(row)}
    half = SIDE // 2
    cols = np.array([[lowcol.get(int(v), 0) for v in f] for f in G[nlow]])
    cc = np.where(np.ptp(cols, axis=1) > n / 2, n - 1, cols.min(1))       # the column a square lies in
    isfront = (cc < FRONT + half) | (cc >= n - half)
    name = piece.copy().astype(object)
    name[np.flatnonzero(nlow)[isfront]] = "front"
    name[np.flatnonzero(nlow)[~isfront]] = "back"
    uv = np.zeros((len(G), 4, 2))
    stretch = {}
    sizes = {}
    for p in ("front", "back", "sleeve_L", "sleeve_R"):
        on = np.flatnonzero(name == p)
        f = G[on].copy()
        guess = np.zeros((nv * 2, 2))
        v2 = np.concatenate([fit, fit])
        if p in ("front", "back"):
            s = 1 if p == "front" else -1
            guess[:nv] = np.c_[fit[:, 0] * s * 1.15, fit[:, 2]]
        else:                                    # cut open under the arm: points on the cut get a twin
            sl = sleeves[p[-1]]
            w = sl.shape[1]
            cutc = w - SIDE // 2                 # the middle of the underarm
            pos = {int(v): (r_, (c - cutc) % w) for r_, row in enumerate(sl) for c, v in enumerate(row)}
            rc = np.array([[pos[int(v)] for v in q_] for q_ in f])
            wrap = np.ptp(rc[:, :, 1], axis=1) > w / 2
            twin = wrap[:, None] & (rc[:, :, 1] == 0)
            f = np.where(twin, f + nv, f)
            way = -1 if p[-1] == "L" else 1
            for v, (r_, c) in pos.items():
                guess[v] = (way * c * .0055, -r_ * .0065)
                guess[v + nv] = (way * w * .0055, -r_ * .0065)
        used, flat, err = flatten(v2, f, guess)
        q = flat[np.searchsorted(used, f)]
        d1, d2 = q[:, 2] - q[:, 0], q[:, 3] - q[:, 1]
        area = (d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]).sum()
        if area < 0:
            flat = flat * [-1, 1]
        full = np.zeros((nv * 2, 2))
        full[used] = flat - flat.min(0)
        uv[on] = full[f]
        sizes[p] = np.ptp(flat, axis=0)
        stretch[p] = (np.percentile(err, 2).round(3), np.percentile(err, 98).round(3))
    print("pieces (m)", {a: b.round(3).tolist() for a, b in sizes.items()}, "stretch", stretch)
    # ---- bones, pins and where the cloth is a little too long
    bV, bW = V, body.W
    W = np.zeros((nv, len(body.bones)))
    fm = lambda m: np.unique(F[m])
    tr = fm((arm < .5) & (head < .5))
    W[~armed] = weights_from(fit[~armed], body, bV[tr], bW[tr])
    for t in "LR":
        on = fm((arm > .25) & (hand < .6) & ((V[F][:, :, 0].mean(1) > 0) == (t == "L")))
        W[isarm[t]] = weights_from(fit[isarm[t]], body, bV[on], bW[on])
    fingers = [i for i, b in enumerate(body.bones) if b.startswith(("hand", "thumb", "index", "middle", "ring", "little"))]
    for t in "LR":                               # a cuff goes with the forearm, not with the hand
        fo = body.bones.index("forearm_" + t)
        on = isarm[t]
        W[on, fo] += W[np.ix_(on, fingers)].sum(1)
    W[:, fingers] = 0
    W = W / W.sum(1, keepdims=True)
    ed = np.concatenate([G[:, [0, 1]], G[:, [1, 2]], G[:, [2, 3]], G[:, [3, 0]]])
    A = coo_matrix((np.ones(2 * len(ed)), (np.r_[ed[:, 0], ed[:, 1]], np.r_[ed[:, 1], ed[:, 0]])), (nv, nv)).tocsr()
    A = diags(1 / np.asarray(A.sum(1)).ravel()) @ A
    for _ in range(10):
        W = .5 * W + .5 * (A @ W)
    # below the belt the cloth goes with the thighs
    hip = float(P["thigh_L"][2])
    front_ = .03 * k * ease(.03 * k, -.05 * k, fit[:, 1] - P["thigh_L"][1])           # in front it bends where the lap begins
    lg = np.where(armed, 0, .92 * ease(hip + .06 * k, hip - .10 * k, fit[:, 2] - front_))[:, None]
    left = ease(-.07 * k, .07 * k, fit[:, 0])
    sk = np.zeros_like(W)
    ih, il, ir = (body.bones.index(b) for b in ("hips", "thigh_L", "thigh_R"))
    sk[:, il], sk[:, ir] = left, 1 - left
    belly = np.where(armed, 0, ease(waist + .03 * k, hip + .05 * k, fit[:, 2]))[:, None]
    hp = np.zeros_like(W)
    hp[:, ih] = 1
    W = W * (1 - belly) + hp * belly
    W = W * (1 - lg) + sk * lg
    W = four(W)
    ids = dict(front=front, back=back, low=low, sleeve_L=sleeves["L"], sleeve_R=sleeves["R"])
    return dict(V=fit, F=G, W=W, uv=uv, piece=np.array([str(x) for x in name]), waist=waist, hem=hem, along=along, sc=sc, **{"id_" + a: b for a, b in ids.items()})


# ================================================================ trousers
def trousers(body):
    cut, k = body.cut, body.tall
    M, P = body.bend(body.tailor())
    V = skin(body.V, body.W, M)
    N = normals(V, body.F)
    arm, hand, leg, head, F = parts(body, V, None)
    low = V[F][:, :, 2].mean(1) < P["spine"][2] + .05 * k
    side = V[F][:, :, 0].mean(1)
    trunk = Skin(V, F[(arm < .1) & low], N=N)
    foot = body.W[:, [i for i, b in enumerate(body.bones) if b.startswith(("foot", "toes"))]].sum(1)[F].mean(1)
    limb = {t: Skin(V, F[(arm < .1) & (foot < .4) & (V[F][:, :, 2].mean(1) < P["thigh_L"][2]) & (side * s > -.005)], N=N) for s, t in ((1, "L"), (-1, "R"))}
    room = cut.get("trouser_ease", 1.0) * (.35 + .65 * k)
    waist = float(P["spine"][2]) - .012 * k
    mid = V[(np.abs(V[:, 0]) < .012 * k) & (V[:, 2] < waist) & (V[:, 2] > P["shin_L"][2])]
    fork = float(mid[:, 2].min()) - .012 * k                     # the crotch of the cloth, a little below the body's
    g = Grid()
    q = V[np.abs(V[:, 2] - fork - .05 * k) < .02 * k]
    q = q[np.abs(q[:, 0]) < .25 * k]
    cy, half = (q[:, 1].max() + q[:, 1].min()) / 2, np.ptp(q[:, 1]) / 2 + .02 * k
    # the seam from the front through the crotch to the back, 0 in front
    a = np.linspace(0, np.pi, CROTCH + 1)
    seam = np.c_[0 * a, cy - half * np.cos(a), fork + .075 * k * (1 - np.sin(a) ** .8)]
    outer = LEG - CROTCH
    b = np.linspace(-np.pi / 2, np.pi / 2, outer + 1)
    wide = np.abs(q[:, 0]).max() + .03 * k
    arcs = {s: np.c_[s * wide * np.cos(b), cy + half * np.sin(b), np.full(outer + 1, fork + .075 * k)] for s in (1, -1)}
    ids = g.add(seam)
    al = np.r_[ids[0], g.add(arcs[1][1:-1]), ids[-1]]
    ar = np.r_[ids[0], g.add(arcs[-1][1:-1]), ids[-1]]
    ring = np.r_[al, ar[::-1][1:-1]]                             # front, left, back, right
    top = np.array([g.V[i] for i in ring])
    rows = []
    sl = V[np.abs(V[:, 2] - waist) < .015 * k]
    sl = sl[np.abs(sl[:, 0]) < .25 * k]
    for i in range(1, RISE + 1):
        t = i / RISE
        e = top * [1, 1, 0] * (1 - t) + np.c_[(np.abs(sl[:, 0]).max() + .02) * top[:, 0] / wide, sl[:, 1].mean() + (np.ptp(sl[:, 1]) / 2 + .02) * (top[:, 1] - cy) / half, 0 * top[:, 0]] * t
        rows.append(e + [0, 0, 1] * (top[:, 2:] + (waist + .01 * k - top[:, 2:]) * t))
    hipid = np.concatenate([ring[None], g.add(np.array(rows))])
    g.sheet(np.c_[hipid, hipid[:, :1]], "hips")
    legs = {}
    sole = float(V[:, 2].min())
    for s, t, arc in ((1, "L", al), (-1, "R", ar)):
        loop = np.r_[arc, ids[1:-1][::-1]]                       # front, outside, back, then through the crotch to the front
        L0 = np.array([g.V[i] for i in loop])
        hp, kn, fo = P["thigh_" + t], P["shin_" + t], P["foot_" + t]
        low_z = sole + .025 * k
        end = np.array([fo[0], fo[1] + .002 * k, low_z])
        line = even(np.array([[kn[0], cy, L0[:, 2].mean()], kn + [0, .006 * k, 0], end]), 200)
        for _ in range(500):
            line[1:-1] = (line[:-2] + 2 * line[1:-1] + line[2:]) / 4
        line = even(line, SHANK)
        c0 = L0.mean(0)
        w = np.unwrap(np.arctan2(L0[:, 1] - c0[1], (L0[:, 0] - c0[0]) * s))
        flat = w[0] + np.sign(w[-1] - w[0]) * np.arange(LEG) * 2 * np.pi / LEG
        flat += (w - flat).mean()
        rows = []
        for i in range(1, SHANK + 1):
            u = i / SHANK
            a_ = w + (flat - w) * ease(0, .25, u)
            r = cut.get("leg", .058) * k * (1.70 - .70 * ease(0, .95, u))
            full = line[i] + np.c_[s * np.cos(a_) * r * .96, np.sin(a_) * r * 1.06, 0 * a_]
            full[:, 2] += .050 * k * (1 - np.sin(a_)) / 2 * ease(.70, 1, u)            # the hem is cut higher in front, where it meets the shoe
            lean = np.c_[L0[:, :2] + (line[i] - line[0])[:2] * .6, L0[:, 2] + (line[i] - line[0])[2]]
            full[:, 2] += (L0[:, 2] - L0[:, 2].mean()) * (1 - ease(0, .35, u))
            rows.append(lean + (full - lean) * ease(0, .18, u))
        lg = np.concatenate([loop[None], g.add(np.array(rows))])
        legs[t] = lg
        g.sheet(np.c_[lg, lg[:, :1]], "leg_" + t, turn=t == "L")
    V0, G, piece = np.array(g.V), np.array(g.F), np.array(g.piece)
    for name in np.unique(piece):
        on = piece == name
        q = V0[G[on]]
        nn, mid = np.cross(q[:, 2] - q[:, 0], q[:, 3] - q[:, 1]), q.mean(1)
        core = mid * [0, 0, 1] + [0, cy, 0]
        if name != "hips":
            lg = V0[legs[name[-1]]].mean(1)
            core = lg[cKDTree(lg[:, 2:]).query(mid[:, 2:])[1]]
        if ((mid - core) * nn).sum() < 0:
            G[on] = G[on][:, ::-1]
    nv = len(V0)
    isleg = {t: np.zeros(nv, bool) for t in "LR"}
    down = np.zeros(nv)
    for t in "LR":
        isleg[t][legs[t][1:].ravel()] = True
        down[legs[t]] = np.linspace(0, 1, SHANK + 1)[:, None]
    anyleg = isleg["L"] | isleg["R"]
    hold = np.zeros(nv)
    hold[hipid[-1]] = hold[legs["L"][-1]] = hold[legs["R"][-1]] = 1
    z = V0[:, 2]
    off = np.where(anyleg, .0115, np.interp(z, [fork, waist], [.010, .003])) * room
    skins = [(trunk, np.flatnonzero(~anyleg))] + [(limb[t], np.flatnonzero(isleg[t])) for t in "LR"]
    V0[:, 0] = np.where(isleg["L"], np.maximum(V0[:, 0], .002), np.where(isleg["R"], np.minimum(V0[:, 0], -.002), V0[:, 0]))
    r = hipid[-1]
    inward = unit((V0[r] - V0[r].mean(0)) * [1, 1, 0])
    V0[r] = V0[r].mean(0) + inward * np.array([trunk.ray(V0[r].mean(0), d, .008 * k, .3 * k) for d in inward])[:, None] + inward * .004 * k
    fit = relax(V0, G, skins, off, hold, 420)
    straight = cut.get("leg", .066) * k
    for t in "LR":                               # below the seat a leg is a straight tube: it doesn't follow the knee and the calf
        lg = legs[t]
        hp, kn, fo = P["thigh_" + t], P["shin_" + t], P["foot_" + t]
        for i, row in enumerate(lg):
            u = i / SHANK
            c = fit[row].mean(0)
            d = (fit[row] - c) * [1, 1, 0]
            r = np.linalg.norm(d, axis=1)
            want = np.maximum(r, straight * (1.24 - .24 * ease(.05, .55, u)))
            fit[row] += d / np.maximum(r, 1e-6)[:, None] * ((want - r) * ease(.06, .30, u))[:, None]
    fit = relax(fit, G, skins, off, np.maximum(hold, 0), 25, .5)
    for s, t in ((1, "L"), (-1, "R")):           # the last stretch is a plain tube that opens a little over the instep of the shoe
        lg, a = legs[t], int(SHANK * .80)
        c0, c1 = fit[lg[a]].mean(0), V0[lg[-1]].mean(0)
        R_ = (fit[lg[a]] - c0) * [1, 1, 0]
        shoe = None
        if body.shoes is not None:
            sv, sf = skin(body.shoes[0], body.shoes[2], M), np.where(body.shoes[1] < 0, body.shoes[1][:, 2:3], body.shoes[1])
            shoe = Skin(sv, sf[sv[sf][:, :, 0].mean(1) * s > 0], N=normals(sv, sf))
        d = unit(R_)
        for i in range(a + 1, SHANK + 1):
            u = (i - a) / (SHANK - a)
            c = c0 + (c1 - c0) * u
            p = c + R_
            p[:, 2] = fit[lg[a]][:, 2] * (1 - u) + V0[lg[-1]][:, 2] * u
            if shoe is not None:
                more = np.nan_to_num(np.array([shoe.ray(np.array([c[0], c[1], q[2]]), e, .009 * k, .16 * k) for q, e in zip(p, d)])) + .005 - np.linalg.norm(R_, axis=1)
                more = np.clip(more, 0, .034 * k) * ease(0, .5, u)
                for _ in range(6):
                    more = np.maximum(more, (np.roll(more, 1) + np.roll(more, -1)) / 2 * .97)
                p += d * more[:, None]
            fit[lg[i]] = p
        ahead = np.clip(-d[:, 1], 0, 1) ** 2     # the break: in front the leg is a little too long and folds once over the shoe
        for i in range(a + 1, SHANK):
            up = np.linalg.norm(fit[lg[i]].mean(0) - fit[lg[-1]].mean(0))
            fit[lg[i]] += d * (ahead * k * (.0045 * np.exp(-((up - .030 * k) / (.011 * k)) ** 2) - .0045 * np.exp(-((up - .056 * k) / (.012 * k)) ** 2)))[:, None]
        for _ in range(2):
            fit[lg[a + 1:-1]] = (fit[lg[a:-2]] + 2 * fit[lg[a + 1:-1]] + fit[lg[a + 2:]]) / 4
    # ---- flat pieces: each leg has a front and a back, from the waist to the shoe
    name = np.empty(len(G), object)
    place = {}
    for t, s in (("L", 0), ("R", 1)):
        for r_, row in enumerate(legs[t]):
            for c, v in enumerate(row):
                place[(t, int(v))] = (r_, c)
    hipc = {int(v): (r_, c) for r_, row in enumerate(hipid) for c, v in enumerate(row)}
    nh, hf = len(ring), outer // 2
    inner_ = outer + CROTCH // 2                                 # column of the seam inside the leg
    for i, f in enumerate(G):
        p = piece[i]
        if p == "hips":
            c = [hipc[int(v)][1] for v in f]
            c = nh - 1 if np.ptp(c) > nh / 2 else min(c)
            name[i] = "front_L" if c < hf else "back_L" if c < outer else "back_R" if c < outer + hf else "front_R"
        else:
            t = p[-1]
            c = [place[(t, int(v))][1] for v in f]
            c = LEG - 1 if np.ptp(c) > LEG / 2 else min(c)
            name[i] = ("front_" if c < hf or c >= inner_ else "back_") + t
    uv, sizes, stretch = np.zeros((len(G), 4, 2)), {}, {}
    for p in ("front_L", "front_R", "back_L", "back_R"):
        on = name == p
        f = G[on]
        guess = np.c_[fit[:, 0] * (1 if p[0] == "f" else -1), fit[:, 2]]
        used, flat, err = flatten(fit, f, guess)
        q = flat[np.searchsorted(used, f)]
        d1, d2 = q[:, 2] - q[:, 0], q[:, 3] - q[:, 1]
        if (d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]).sum() < 0:
            flat = flat * [-1, 1]
        full = np.zeros((nv, 2))
        full[used] = flat - flat.min(0)
        uv[on], sizes[p] = full[f], np.ptp(flat, axis=0)
        stretch[p] = (np.percentile(err, 2).round(3), np.percentile(err, 98).round(3))
    print("trousers (m)", {a: b.round(3).tolist() for a, b in sizes.items()}, "stretch", stretch)
    W = np.zeros((nv, len(body.bones)))
    fm = lambda m: np.unique(F[m])
    tr = fm((arm < .1) & low)
    W[~anyleg] = weights_from(fit[~anyleg], body, V[tr], body.W[tr])
    for s, t in ((1, "L"), (-1, "R")):
        on = fm((arm < .1) & low & (side * s > -.005))
        W[isleg[t]] = weights_from(fit[isleg[t]], body, V[on], body.W[on])
        sh = body.bones.index("shin_" + t)                       # below the calf the cloth hangs from the leg, not from the foot
        other = [i for i, b in enumerate(body.bones) if b.startswith(("foot", "toes"))]
        W[isleg[t], sh] += W[np.ix_(isleg[t], other)].sum(1)
        W[np.ix_(isleg[t], other)] = 0
    W = W / W.sum(1, keepdims=True)
    ed = np.concatenate([G[:, [0, 1]], G[:, [1, 2]], G[:, [2, 3]], G[:, [3, 0]]])
    A = coo_matrix((np.ones(2 * len(ed)), (np.r_[ed[:, 0], ed[:, 1]], np.r_[ed[:, 1], ed[:, 0]])), (nv, nv)).tocsr()
    A = diags(1 / np.asarray(A.sum(1)).ravel()) @ A
    for _ in range(8):
        W = .5 * W + .5 * (A @ W)
    return dict(V=fit, F=G, W=four(W), uv=uv, piece=np.array([str(x) for x in name]), waist=waist, fork=fork, down=down, id_hips=hipid, id_leg_L=legs["L"], id_leg_R=legs["R"])


# ================================================================ the way to each pose
def quat_path(a, b, t):
    """Between two rotations."""
    from scipy.spatial.transform import Rotation as Ro
    d = Ro.from_matrix(a.T @ b).as_rotvec()
    return a @ Ro.from_rotvec(d * t).as_matrix()


def poses(body):
    from scipy.spatial.transform import Rotation as Ro
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "garment_poses.json"), encoding="utf-8") as f:
        return {n: {b: Ro.from_quat(q).as_matrix() for b, q in P.items() if b in body.bones} for n, P in json.load(f).items()}


SETTLE = 26                                      # frames the cloth gets to come to rest


def plan(body, folder, piece):
    """Everything drape.py needs: where body and cloth go, frame by frame, which points are held, and where the cloth is a little too long."""
    d = np.load(os.path.join(folder, piece + "_cut.npz"), allow_pickle=True)
    k, P = body.tall, {**poses(body), "cut": body.tailor()}
    way = [("cut", 1, None), ("idle", 30, "idle")] + ([("reach", 30, "reach"), ("raised", 30, "raised"), ("idle", 30, None)] if piece == "tunic" else []) + [("sit", 34, "sit")]
    F_, marks, at = [], {}, 0
    before = None
    for name, n, mark in way:
        for i in range(1, n + 1):
            t = i / n
            t = t * t * (3 - 2 * t)
            F_.append((before or name, name, t))
        for i in range(SETTLE if mark else 4 if before else 0):
            F_.append((name, name, 1.0))
        if mark:
            marks[mark] = len(F_)
        before = name
    n = len(F_)
    Ms = []
    for a, b, t in F_:
        Ms.append(body.bend({q: quat_path(P[a].get(q, np.eye(3)), P[b].get(q, np.eye(3)), t) for q in body.bones})[0])
    M0 = Ms[0]
    bone = lambda *names: body.W[:, [i for i, b in enumerate(body.bones) if b.startswith(names)]].sum(1)
    arm, hand, head, low = bone("upper_arm", "forearm"), bone("hand", "thumb", "index", "middle", "ring", "little"), bone("head"), bone("shin", "foot", "toes")
    F = np.where(body.F < 0, body.F[:, 2:3], body.F)
    f = lambda m: m[F].mean(1)
    keep = (f(hand) < .7) & (f(head) < .5) & (f(low) < .6) if piece == "tunic" else (f(arm) + f(hand) < .05) & (body.V[F][:, :, 2].mean(1) < body.J["chest"][2])
    solids = {}

    def solid(name, V, W, F):
        used, G = np.unique(F, return_inverse=True)
        solids[name] = [np.stack([skin(V[used], W[used], M) for M in Ms]).astype(np.float32), G.reshape(-1, 4)]
        return used
    used = solid("body", body.V, body.W, F[keep])
    a_, h_ = arm[used], hand[used]
    if piece == "tunic":                         # an arm pressed against the chest leaves room for two layers of cloth
        frames, G = solids["body"]
        trunk = np.flatnonzero((a_ < .25) & (h_ < .1))
        tf = np.isin(G, trunk).all(1)
        on = np.flatnonzero(a_ + h_ > .9)
        rv = body.V[used][on]                    # not at the shoulder itself, where arm and chest are one
        clear = np.min([np.linalg.norm(rv - body.J["upper_arm_" + t], axis=1) for t in "LR"], axis=0)
        clear = ease(.085 * k, .15 * k, clear)
        for i, v in enumerate(frames):
            N = normals(v, G[tf])
            gone, j = cKDTree(v[trunk]).query(v[on], workers=2)
            s_ = ((v[on] - v[trunk][j]) * N[trunk][j]).sum(1)
            v[on] += N[trunk][j] * (np.clip(.011 * k - s_, 0, .03 * k) * ease(.07 * k, .05 * k, gone) * clear)[:, None]
        q = np.load(os.path.join(folder, "trousers_cut.npz"), allow_pickle=True)
        h = np.load(os.path.join(folder, "trousers_hung.npz"))
        rest = {m: unskin(h[m], q["W"], Ms[marks[m] - 1]) for m in ("idle", "sit")}
        high = q["V"][q["F"]][:, :, 2].mean(1) > d["hem"] - .30 * k
        used, G = np.unique(q["F"][high], return_inverse=True)
        share = np.array([(0 if a != "sit" else 1 - t if a != b else 1) if b != "sit" else (t if a != b else 1) for a, b, t in F_])
        solids["trousers"] = [np.stack([skin((rest["idle"] * (1 - w) + rest["sit"] * w)[used], q["W"][used], M) for w, M in zip(share, Ms)]).astype(np.float32), G.reshape(-1, 4)]
    # ---- the cloth's own way: where it would go without weight, and where it is held
    V, W, z = d["V"], d["W"], d["V"][:, 2]
    tight = V.copy()
    nv, waist = len(V), float(d["waist"])
    pin, loose = np.zeros(nv), np.zeros(nv)
    B = skin(body.V, body.W, M0)
    surface = Skin(B, F[(f(arm) < .05) & (f(hand) < .05)], N=normals(B, body.F))
    if piece == "tunic":
        low_ = d["id_low"]
        for row in low_:
            zr = z[row].mean()
            w = np.exp(-((zr - waist) / (.020 * k)) ** 2)
            shape = np.exp(-((zr - waist) / ((.105 if zr > waist else .050) * k)) ** 2)          # shaped to the waist, not tied
            if shape > .02 and body.cut.get("belt", True):           # without a belt it falls past the waist
                off, N = surface.off(V[row])
                c = V[row].mean(0)
                out = unit((V[row] - c) * [1, 1, 0])
                gone = (off - .0085 - .004 * (1 - shape)) * shape
                for _ in range(12):
                    gone = (np.roll(gone, 1) + 2 * gone + np.roll(gone, -1)) / 4
                tight[row] -= out * gone[:, None]
                pin[row] = np.maximum(pin[row], min(1, w * 1.3) if w > .25 else 0)
        sc = int(d["sc"])
        for name in ("front", "back"):
            ids = d["id_" + name]
            for r in range(5):
                pin[ids[-1 - r, sc - r // 2:-sc + r // 2]] = np.maximum(pin[ids[-1 - r, sc - r // 2:-sc + r // 2]], [1, .9, .5, .25, .1][r])
        for t in "LR":
            sl = d["id_sleeve_" + t]
            for r in range(6):
                pin[sl[-1 - r]] = .8 - .05 * r
            loose[sl] = (ease(.02, .25, np.linspace(0, 1, len(sl))) * .9)[:, None]
        arms = loose > 0
        loose = np.where(arms, loose, .05)            # a uniform is cut to the waist: nothing to gather
        # Blender raises these to the fourth power. Everything is drawn a little to its own way, or sleeves slip off raised arms; the skirt more, above all in front, where the tilt of the hips would crumple it
        pin = np.maximum(pin, np.where(arms, .50, .35 + .40 * ease(body.J["upper_arm_L"][2] - .05 * k, body.J["upper_arm_L"][2] + .01 * k, z) + (.35 + .25 * ease(.02 * k, -.06 * k, V[:, 1] - V[z < waist, 1].mean())) * ease(waist, waist - .05 * k, z)))
    else:
        # as above; the tunic hides the hips, so they just follow the body, and the hem stays on the shoe
        pin = np.where(d["down"] > 0, np.maximum(.35 + .65 * ease(.10, 0, d["down"]), .35 + .40 * ease(.86, 1, d["down"])), 1)
        loose = np.where(d["down"] > 0, .25 + .75 * ease(.45, .8, d["down"]), .1)
    rest0, rest1 = unskin(V, W, M0), unskin(tight, W, M0)
    frames = np.stack([skin(rest0 + (rest1 - rest0) * ease(0, 22, i), W, M) for i, M in enumerate(Ms)]).astype(np.float32)
    np.savez(os.path.join(folder, piece + "_plan.npz"), cloth=frames, pin=pin, loose=loose, mark_names=np.array(list(marks)), mark_frames=np.array(list(marks.values())),
             **{"solid_" + n: v for n, (v, _) in solids.items()}, **{"faces_" + n: g for n, (_, g) in solids.items()}, **{"M_" + m: Ms[i - 1] for m, i in marks.items()})
    print("plan", piece, n, "frames", marks)


if __name__ == "__main__":
    folder, *words = sys.argv[1:]
    b = Body(folder)
    for piece, make in (("trousers", trousers), ("tunic", tunic)):
        if not words or piece in words:
            np.savez(os.path.join(folder, piece + "_cut.npz"), **make(b))
            plan(b, folder, piece)
