"""Finishes hung clothes: one mesh with real edges, a collar, a button band, cuffs, a pocket, and shapes for the joints.

    python tools/sew.py <folder> tunic|trousers [pattern]

drape.py hung the cloth in several poses. Here the standing pose becomes the shape of the garment, and what differs in the other poses becomes shapes that a
game mixes in when a joint bends. Writes <folder>/<piece>_shape.npz. "pattern" also stores the texture coordinates of this body as the
ones that everybody's clothes use (garment_pattern.npz), which only makes sense for an adult of average build; repaint the cloth afterwards.

    Shape                 Mixed in when
    Fold_Elbow_L, _R      an elbow bends                              Fold_Sit_L, _R     a thigh comes up in front (tunic and trousers)
    Fold_Reach_L, _R      an arm reaches forward                      Fold_Knee_L, _R    a knee bends
    Fold_Raise_L, _R      an arm goes up
"""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tailor as T  # noqa: E402
from tailor import FRONT, LEG, CROTCH, NECK, SIDE, SLEEVE, UP, Body, Skin, ease, normals, poses, quat_path, skin, unit, unskin  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
PATTERN = os.path.join(HERE, "garment_pattern.npz")
CROUCH = (.72, 1.05)                                            # how far a thigh is up, from 0 standing to 1 on a chair, where Fold_Crouch begins and where it is whole
SHEET = {"tunic": 1.44, "trousers": 1.46}                     # meters of cloth across the whole picture
PLACKET = (FRONT // 2 + 4, FRONT // 2 + 12)                     # columns of the button band: its open edge and its seam
CUFF, YOKE_F, YOKE_B = 11, 9, 11                                # rows of a cuff, and rows from the shoulder seam to the yoke's seam
POCKET = (9, 24, 6, 9)                                          # the welt on his right: columns and rows
COLLAR_ROWS = 5


def atlas(piece, uv, name):
    """Puts the flat pieces side by side on one sheet."""
    at = {"tunic": {"front": (.015, .015), "back": (.625, .015), "sleeve_L": (.015, .832), "sleeve_R": (.440, .832)},
          "trousers": {"front_L": (.010, .010), "front_R": (.375, .010), "back_L": (.740, .010), "back_R": (1.100, .010)}}[name]
    out = uv.copy()
    for p, o in at.items():
        out[piece == p] += o
    return out / SHEET[name]


class Mesh:
    """Points that follow other points: every one is a recipe on the plain cloth, so a fold moves collar, cuffs and edges too."""

    def __init__(self, F, uv, W):
        self.F, self.uv, self.W, self.kind = [F], [uv], [W], [np.zeros(len(F), int)]
        self.make, self.n = [lambda V, N: V], len(W)

    def add(self, make, W, F, uv, kind=0):
        """make(V, N) gives the new points from the cloth's points and normals."""
        at = self.n
        self.make.append(make)
        self.W.append(W)
        self.F.append(np.asarray(F) + at)
        self.uv.append(np.asarray(uv, float))
        self.kind.append(np.full(len(F), kind))
        self.n += len(W)
        return at

    def points(self, V, N):
        return np.concatenate([m(V, N) for m in self.make])


def overlay(M, ids, uvof, lift, rise, edges, W, kind=0):
    """A second layer of cloth on a block of points. lift: thickness (rows x columns). edges: for bottom, top, left, right, True where the edge shows and turns down to
    the cloth under it. uvof gives a square's texture coordinates, which are those of the cloth it covers."""
    nr, nc = ids.shape
    lift = np.broadcast_to(lift, ids.shape)
    flat, lf = ids.ravel(), lift.ravel()
    new = np.arange(nr * nc).reshape(nr, nc)
    q = lambda a: np.stack([a[:-1, :-1], a[:-1, 1:], a[1:, 1:], a[1:, :-1]], -1).reshape(-1, 4)
    F = q(new)
    U = uvof(q(ids))
    way = rise                                   # -1 when the block's squares face inward in this order
    rim, src, low = [], [], []
    at = nr * nc
    sides = {"bottom": (new[0], ids[0], ids[1]), "top": (new[-1][::-1], ids[-1][::-1], ids[-2][::-1]), "left": (new[::-1, 0], ids[::-1, 0], ids[::-1, 1]), "right": (new[:, -1], ids[:, -1], ids[:, -2])}
    FF, UU, extra = [F], [U], []
    for e, (a, b, inner) in sides.items():
        if not edges.get(e):
            continue
        m = len(a)
        c = np.arange(at, at + 2 * m).reshape(2, m)
        at += 2 * m
        extra.append((b, inner, lf[a]))
        for x, y in ((a, c[0]), (c[0], c[1])):
            FF.append(np.stack([x[1:], x[:-1], y[:-1], y[1:]], -1))
            g = np.stack([b[1:], b[:-1]], -1)
            inn = np.stack([inner[1:], inner[:-1]], -1)
            uu = uvof(np.concatenate([g, inn[:, ::-1]], 1), loose=True)
            UU.append(np.stack([uu[:, 0], uu[:, 1], uu[:, 1] * .9 + uu[:, 2] * .1, uu[:, 0] * .9 + uu[:, 3] * .1], 1))
    FF, UU = np.concatenate(FF), np.concatenate(UU)
    if way < 0:
        FF, UU = FF[:, ::-1], UU[:, ::-1]

    def make(V, N):
        out = [V[flat] + N[flat] * lf[:, None]]
        for b, inner, l in extra:
            o = unit(V[b] - V[inner])
            out += [V[b] + N[b] * (l * .55)[:, None] + o * (l * .45)[:, None], V[b] + o * (l * .5)[:, None] - N[b] * .0012]
        return np.concatenate(out)
    w = np.concatenate([W[flat]] + [np.concatenate([W[b], W[b]]) for b, _, _ in extra])
    return M.add(make, w, FF, UU, kind)


def hem(M, base, N0, loop, inner, uvof, W, thick, deep, out=0.0, lining=(), kind=0):
    """A turned edge: the cloth rolls in, shows its thickness and runs back inside. lining: rows further in that it follows, for a sleeve one can look into."""
    m = len(loop)
    nx = np.r_[np.arange(1, m), 0]
    ring = lambda k: np.arange(k * m, (k + 1) * m)
    F, U = [], []
    g = uvof(np.stack([loop, loop[nx], inner[nx], inner], 1), loose=True)
    lev = (0., .10, .2, 1.6, 3.5, 6, 9)
    first = M.n

    def make(V, N):
        b = unit(V[inner] - V[loop])
        n = N[loop]
        b = unit(b - n * (b * n).sum(1, keepdims=True))
        p = V[loop] + n * out
        return np.concatenate([p, p - n * thick * .5 - b * thick * .5, p - n * thick, p - n * thick * 1.1 + b * deep] + [V[q] - N[q] * .0022 for q in lining])
    for k in range(3 + len(lining)):
        F.append(np.stack([ring(k), ring(k)[nx], ring(k + 1)[nx], ring(k + 1)], 1))
        mix = lambda t: (g[:, 0] * (1 - t) + g[:, 3] * t, g[:, 1] * (1 - t) + g[:, 2] * t)
        a, b = mix(lev[k]), mix(lev[k + 1])
        U.append(np.stack([a[0], a[1], b[1], b[0]], 1))
    F, U = np.concatenate(F), np.concatenate(U)
    p = make(base, N0)
    q = p[F[:m]]                                 # the turn of the edge faces away from the garment
    if (np.cross(q[:, 2] - q[:, 0], q[:, 3] - q[:, 1]) * unit(base[loop] - base[inner])).sum() < 0:
        F, U = F[:, ::-1], U[:, ::-1]
    return M.add(make, np.concatenate([W[loop]] * 4 + [W[q] for q in lining]), F, U, kind)


def tube(path, r, k=6):
    """A cord along a path of points."""
    go = unit(np.gradient(path, axis=0))
    up = unit(np.cross(go, np.tile([.31, .17, .93], (len(path), 1))))
    si = np.cross(go, up)
    a = np.linspace(0, 2 * np.pi, k, endpoint=False)
    return (path[:, None] + r * (np.cos(a)[None, :, None] * up[:, None] + np.sin(a)[None, :, None] * si[:, None])).reshape(-1, 3)


def tube_faces(n, k=6):
    i, j = np.meshgrid(np.arange(n - 1), np.arange(k), indexing="ij")
    return np.stack([i * k + j, i * k + (j + 1) % k, (i + 1) * k + (j + 1) % k, (i + 1) * k + j], -1).reshape(-1, 4)


def ease_folds(body, d, x, torso, sleeve, left, k):
    """The large soft folds that worn cloth keeps even when somebody only stands there, as heights along the cloth's normal: pulls from the armpit to the chest and to the
    back, cloth that gathers over the belt, and creases in the crook of the elbow. Every one a little different, and none of them even."""
    rng = np.random.default_rng(11)
    J = body.bend(poses(body)["idle"])[1]          # the joints as the arms hang
    out = np.zeros(len(x))

    def ridge(a, b, wide, high, on):
        """A soft ridge between two points, with the hollow beside it that gives it its shape. It fades toward both ends."""
        a, b = np.array(a, float), np.array(b, float)
        ab = b - a
        long = np.linalg.norm(ab)
        t = (x - a) @ ab / long ** 2
        bow = a + np.clip(t, 0, 1)[:, None] * ab
        off = x - bow
        across = off[:, 2] * ab[0] / long - off[:, 0] * ab[2] / long         # signed, as seen from the front
        beside = np.hypot(across, off[:, 1] * .15) * np.sign(across + 1e-9) / (wide * (.65 + .7 * np.clip(t, 0, 1)))
        form = np.exp(-beside ** 2 * 1.6) - .55 * np.exp(-(beside - 1.35) ** 2 * 1.8)
        return high * form * ease(-.08, .18, t) * ease(1.10, .45, t) * on
    front, rear = (x[:, 1] < J["chest"][1] - .02 * k) & torso, (x[:, 1] > J["chest"][1] + .02 * k) & torso
    for s_, t in ((1, "L"), (-1, "R")):
        pit = J["upper_arm_" + t] * [.86, 1, 1] + [0, 0, -.075 * k]
        for n in range(3):
            j = rng.normal(0, 1, 6)
            z0, go = pit[2] + (.030 - .042 * n) * k, (.140 + .020 * j[0]) * k
            out += ridge([pit[0], 0, z0], [pit[0] - s_ * go, 0, z0 + (.030 - .055 * n + .014 * j[1]) * k], (.0200 + .003 * j[2]) * k, (.0165 - .0025 * n + .0020 * j[3]) * k, front)
            out += ridge([pit[0], 0, z0 - .01 * k], [pit[0] - s_ * go * .9, 0, z0 + (.012 - .050 * n + .014 * j[4]) * k], .0190 * k, (.0130 - .0020 * n) * k, rear)
    # over the belt: folds that rise from it, and the cloth a little fuller there
    up = x[:, 2] - d["waist"] - .024 * k
    g = np.arctan2(x[:, 1] - x[torso][:, 1].mean(), x[:, 0])
    near = ease(.0, .016 * k, up) * ease(.15 * k, .035 * k, up) * torso
    belted = body.cut.get("belt", True)
    out += .0045 * k * near * ease(.10 * k, .05 * k, up) * belted
    for n in range(17 if belted else 0):
        a = n / 17 * 2 * np.pi + rng.normal(0, .09)
        lean, tall, wide = rng.normal(0, 1.1), rng.uniform(.07, .19) * k, rng.uniform(.065, .110)
        e = (g - a - lean * up + np.pi) % (2 * np.pi) - np.pi
        quiet = .45 if abs(abs(a % (2 * np.pi) - 1.5 * np.pi)) < .30 else 1          # the button band is stiff
        out += rng.uniform(.0065, .0125) * k * quiet * (np.exp(-(e / wide) ** 2) - .45 * np.exp(-((e - 1.7 * wide) / wide) ** 2)) * ease(-.004, .018 * k, up) * ease(tall, tall * .25, up) * torso
    # the skirt swings out in a few wide waves toward its hem
    fall = (ease(0, -.14 * k, up) if belted else ease(.16 * k, -.10 * k, up)) * torso             # without a belt the waves begin under the chest
    for n in range(8):
        a = n / 8 * 2 * np.pi + rng.normal(0, .18)
        e = (g - a + np.pi) % (2 * np.pi) - np.pi
        out += rng.uniform(.0030, .0060) * k * fall * np.exp(-(e / rng.uniform(.14, .22)) ** 2)
    # sleeves: creases round the crook of the elbow, and long pulls below the shoulder
    for t in "LR":
        ids = d["id_sleeve_" + t]
        el, sh, wr = (J[b + t] for b in ("forearm_", "upper_arm_", "hand_"))
        row = np.linspace(0, 1, len(ids))
        crook = unit((sh + wr) / 2 - el)
        crook = unit(crook - unit(wr - sh) * (crook @ unit(wr - sh)))
        at = float(np.linalg.norm(el - sh) / (np.linalg.norm(el - sh) + np.linalg.norm(wr - el)))
        ring = x[ids]
        mid = ring.mean(1, keepdims=True)
        face = (unit(ring - mid) * crook).sum(2)
        turn = (unit(ring - mid) * np.cross(crook, unit(wr - sh))).sum(2)
        h = np.zeros(ids.shape)
        for n, (off, high, slant) in enumerate(((-.055, .0038, .030), (.0, .0050, -.022), (.050, .0040, .034), (.105, .0026, -.030), (-.125, .0026, .040))):
            e = (row[:, None] - at - off - slant * turn) / .016
            h += 1.35 * high * k * (np.exp(-e ** 2) - .5 * np.exp(-(e - 1.6) ** 2)) * ease(-.35, .75, face + rng.normal(0, .12))
        for n in range(3):                       # from the sleeve head down the outside
            mid_ = -.55 + .55 * n + rng.normal(0, .10)
            e = (turn - mid_ - .9 * (row[:, None] - .18)) / .20
            h += .0085 * k * (np.exp(-e ** 2) - .45 * np.exp(-(e - 1.6) ** 2)) * ease(.05, .14, row)[:, None] * ease(.48, .24, row)[:, None] * ease(.7, -.1, face)
        np.add.at(out, ids.ravel(), h.ravel())
    return out


def leg_folds(d, x, k, edge):
    """What makes trousers hang like cloth and not like pipes, as heights along their normal: they are a little too long, so they break over the shoe and gather above it; cloth stays
    gathered behind the knee; it is pulled from the crotch down the thigh and hangs in an arc under the seat. Two legs are never alike, nor two people. edge: how high the skirt ends."""
    rng = np.random.default_rng(int(k * 1e5))
    out = np.zeros(len(x))
    for s_, t in ((1, "L"), (-1, "R")):
        ids = d["id_leg_" + t]
        p = x[ids]
        c = p.mean(1, keepdims=True)
        g = np.arctan2((p[..., 0] - c[..., 0]) * s_, -(p[..., 1] - c[..., 1]))                # 0 in front, a quarter turn outside, a half behind, minus a quarter inside
        up = (p[..., 2] - c[-1, 0, 2]) / k                                                     # above the hem, for somebody of 1.80 m
        fork = float(up[0].mean())
        knee = .47 * fork + .03
        h = np.zeros(ids.shape)

        def fold(z, at, half, wide, high, slant=0.0, sag=0.0, hollow=.5):
            """A soft ridge round part of the leg, with the hollow under it. slant: how much it climbs toward the outside. sag: how much lower its middle lies."""
            e = (g - at + np.pi) % (2 * np.pi) - np.pi
            z = z + rng.normal(0, .005) + (slant + rng.normal(0, .006)) * np.sin(e) + sag * (1 - np.cos(e)) + .003 * np.sin(3 * e + rng.uniform(0, 6))
            v = (up - z) / (wide * (1 + .25 * np.sin(2 * e + rng.uniform(0, 6))))
            around = ease(half, half * .25, np.abs(e))
            return high * rng.uniform(.85, 1.2) * k * around * (np.exp(-v ** 2) - hollow * np.exp(-(v + 1.65) ** 2))
        turn = rng.normal(0, .18)
        h += fold(.076, turn, 1.75, .0150, .0125, .010, .018)                                  # the break, and what gathers over it
        h += fold(.118, turn - .55, 1.35, .0150, .0080, .024, .010)
        h += fold(.152, turn + .75, 1.20, .0170, .0055, -.026, .006)
        h += fold(.064, np.pi - .5, 1.10, .0140, .0070, -.018, -.010)
        h += fold(.105, -np.pi / 2 - .5, 1.00, .0160, .0060, .020)
        for z, at, high, slant in ((.050, .25, .0062, .030), (.016, -.35, .0085, -.026), (-.022, .30, .0070, .024), (-.060, -.15, .0045, -.030)):
            h += fold(knee + z, np.pi + at, 1.45, .0140, high, slant, -.012)                   # behind the knee
        h += fold(knee - .050, .25, 1.10, .0210, .0052, .020, .016)                            # and the sag under the kneecap
        h += fold(knee - .140, -.9, 1.50, .0260, .0042, .070)
        for n in range(4):                                                                     # from the crotch down and outward over the front of the thigh
            h += fold(fork - .030 - .034 * n, -.75 + .10 * n, 1.25, .0135 + .002 * n, .0072 - .0012 * n, -.060 - .012 * n)
        for n in range(3):                                                                     # under the seat
            h += fold(fork - .020 - .038 * n, np.pi - .25, 1.15, .0165, .0080 - .002 * n, -.022, -.030)
        for n in range(3):                                                                     # no leg is as round as a pipe
            h += .0026 * k * np.sin((n + 2) * g + rng.uniform(0, 6) + up * rng.uniform(5, 11)) * ease(0, .06, up)
        h *= ease(.004, .030, up)                                                              # the hem itself is stiff
        out[ids[1:]] = h[1:]
        out[ids[0]] = np.where(np.abs(out[ids[0]]) > np.abs(h[0]), out[ids[0]], h[0])
    return np.clip(out, -.0075 * k, .018 * k) * ease(edge + .02 * k, edge - .05 * k, x[:, 2])


def spread(F, n):
    """A matrix that gives every point the average of its neighbors."""
    E = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 3]], F[:, [3, 0]]])
    from scipy.sparse import coo_matrix, diags
    A = coo_matrix((np.ones(2 * len(E)), (np.r_[E[:, 0], E[:, 1]], np.r_[E[:, 1], E[:, 0]])), (n, n)).tocsr()
    A.data[:] = 1
    return diags(1 / np.asarray(A.sum(1)).ravel()) @ A


def lap(way, d, under, k):
    """The front of the skirt over the thighs, however they are raised. Each thread of it falls straight down from the belt until it meets a thigh, goes on along it, and falls
    again past its edge; between two thighs it sags. under: points of the trousers. Gives the cloth's way with the front changed, and how much each point belongs to it."""
    import cv2
    low, V = d["id_low"], d["V"]
    c = np.arange(3, FRONT - 2)
    r0 = int(np.argmin(np.abs(V[low][:, :, 2].mean(1) - d["waist"]))) + 2
    front = way[low[r0, c]]
    step, wide = .01, 61
    y0, x0 = front[:, 1].max() + .02, .30
    grid = np.full((90, wide), np.nan)           # how high the thighs are, seen from above
    i, j = np.round((y0 - under[:, 1]) / step).astype(int), np.round((under[:, 0] + x0) / step).astype(int)
    for a, b, z in zip(i, j, under[:, 2]):
        if 0 <= a < len(grid) and 0 <= b < wide and not grid[a, b] > z:
            grid[a, b] = z
    top = np.full_like(grid, -9.0)
    for a in range(len(grid)):
        on = np.flatnonzero(np.isfinite(grid[a]))
        if len(on) < 2:
            continue
        hull = []
        for b in on:
            while len(hull) > 1 and (grid[a, hull[-1]] - grid[a, hull[-2]]) * (b - hull[-2]) <= (grid[a, b] - grid[a, hull[-2]]) * (hull[-1] - hull[-2]):
                hull.pop()
            hull.append(b)
        x = np.arange(on[0], on[-1] + 1)
        flat = np.interp(x, hull, grid[a, hull])
        gap = np.clip(flat - np.where(np.isfinite(grid[a, x]), grid[a, x], -9), 0, .07)
        top[a, x] = flat - cv2.GaussianBlur(gap[None], (0, 0), 1.6)[0] * .5
    hit = lambda x, y: top[np.clip(np.round((y0 - y) / step).astype(int), 0, len(top) - 1), np.clip(np.round((x + x0) / step).astype(int), 0, wide - 1)] + .007
    size = np.r_[np.zeros((1, len(c))), np.linalg.norm(np.diff(V[low[r0:][:, c]], axis=0), axis=2)]
    turns = np.radians(np.arange(0, 151, 3))
    at, path = front[:, 1:].copy(), []
    for n in range(len(size)):
        y = at[None, :, 0] - np.sin(turns)[:, None] * size[n]
        z = at[None, :, 1] - np.cos(turns)[:, None] * size[n]
        free = z >= hit(np.broadcast_to(front[:, 0], y.shape), y)
        pick = np.where(free.any(0), free.argmax(0), len(turns) // 2)
        at = np.stack([y[pick, np.arange(len(c))], z[pick, np.arange(len(c))]], 1)
        path.append(at)
    path = np.array(path)
    soft = ease(0, 5, np.arange(len(path)))[:, None, None]
    near = np.stack([cv2.GaussianBlur(path[:, :, q].astype(np.float64), (0, 0), sigmaX=3.0, sigmaY=1.2, borderType=cv2.BORDER_REPLICATE) for q in (0, 1)], 2)
    path += (near - path) * soft
    new, share = way.copy(), np.zeros(len(way))
    for n, row in enumerate(low[r0:]):
        new[row[c]] = np.c_[front[:, 0] * (1 + .25 * np.maximum(0, front[:, 1] - path[n, :, 0])), path[n]]
        share[row[c]] = ease(0, 4, n) * ease(3, 13, c) * ease(3, 13, FRONT - c)
    return way + (new - way) * share[:, None], share


def over(v, s_, A, free, least, deep=.10):
    """Lifts cloth out of what it covers, and its neighbors a little with it. free: 1 where it may move."""
    u = np.zeros_like(v)
    on = np.flatnonzero(free > .02)
    for i in range(90):
        d, N, beside = s_.off((v + u)[on], True)
        u[on] += N * (np.clip(least - d, 0, .012) * ease(.030, .012, beside) * (d > -(deep if np.isscalar(deep) else deep[on])))[:, None]
        u += (A @ u - u) * ((.45 if i < 70 else .12) * free)[:, None]
        u *= np.minimum(1, free * 3)[:, None]
    return u


def steps(body, d, W, base, delta, folder, A, left, k):
    """What the skirt needs when the legs are not as in a chair: half raised, one without the other, or higher than that. The simulated shapes, mixed for such a pose, are
    lifted off the thighs; folds.py says when each of these shapes is mixed in."""
    P, t_ = poses(body), np.load(os.path.join(folder, "trousers_shape.npz"))
    faces = t_["F"][t_["kind"] == 0]
    moves = dict(zip([str(n) for n in t_["names"]], t_["moves"]))
    free = ease(d["waist"] - .020 * k, d["waist"] - .050 * k, base[:, 2])
    hemline = base[d["id_low"][-1], 2].max()
    free[np.concatenate([d["id_sleeve_" + t].ravel() for t in "LR"])] = 0

    def at(l, r):
        pose = dict(P["idle"])
        for t, s in (("L", l), ("R", r)):
            for b in ("thigh_", "shin_", "foot_"):
                pose[b + t] = quat_path(*(P[m].get(b + t, np.eye(3)) for m in ("idle", "sit")), s)
        M = body.bend(pose)[0]
        mix = {t: min(s, 1.15) for t, s in (("L", l), ("R", r))}
        under = t_["V"] + sum(moves[f"Fold_{n}_{t}"] * mix[t] for n in ("Sit", "Knee") for t in "LR")
        return M, Skin(skin(under, t_["W"], M), faces), mix
    out = {}
    for name, l, r in (("Half", .5, .5), ("Deep", 1.5, 1.5), ("Step_L", 1, 0), ("Step_R", 0, 1)):
        M, s_, mix = at(l, r)
        v = base + sum(delta["Fold_Sit_" + t] * mix[t] for t in "LR") * (name != "Half")
        p = skin(v, W, M)
        p, share = lap(p, d, s_.P, k)
        for i in range(25):                      # from the front to the sides without a step
            p += (A @ p - p) * (.5 * np.minimum(1, 4 * share * (1 - share)) * free)[:, None]
        u = over(p, s_, A, free, .006 * (.4 + .6 * k), .10 - .085 * ease(.3, .8, share))        # the lap already lies right: where it bridges the gap between the thighs, nothing pulls at it
        q = (unskin(p + u, W, M) - v) * np.minimum(1, free * 3)[:, None]
        for i in range(16):
            q += (A @ q - q) * (.5 * np.minimum(1, free * 3))[:, None]
        q *= np.minimum(1, (.05 if name == "Deep" else .14) * k / np.maximum(np.linalg.norm(q, axis=1, keepdims=True), 1e-9))
        for t, side in ((("L", left), ("R", 1 - left)) if "_" not in name else ((name[-1], 1),)):
            out["Fold_" + name.split("_")[0] + "_" + t] = q * (np.ones(len(q)) * side)[:, None]
        print(f"Fold_{name}: {100 * np.linalg.norm(q, axis=1).max():.1f} cm at most")
    out.update(fit(body, d, W, base, {n: delta["Fold_" + n[5:]] for n in ("Fold_Sit_L", "Fold_Sit_R")} | out, t_, moves, faces, A, left, free, k))
    return out


def fit(body, cut, W, base, shapes, t_, moves, faces, A, left, free, k):
    """Corrects the skirt's shapes, in place, until they also clear the thighs in leg poses taken from the clips, mixed as folds.py mixes them.
    Gives one more shape for each side, Fold_Crouch: one knee high and the other low."""
    from scipy.spatial.transform import Rotation as Ro
    P = poses(body)
    with open(os.path.join(HERE, "garment_steps.json"), encoding="utf-8") as f:
        clips = json.load(f)
    down = {t: unit(body.J["shin_" + t] - body.J["thigh_" + t]) for t in "LR"}
    calf = {t: unit(body.J["foot_" + t] - body.J["shin_" + t]) for t in "LR"}

    def bent(pose, t):
        """How far a thigh points forward, and how far its knee is bent."""
        q = pose["thigh_" + t] @ down[t]
        return np.degrees(np.arctan2(-q[1], -q[2])), np.degrees(np.arccos(np.clip(q @ (pose["thigh_" + t] @ pose["shin_" + t] @ calf[t]), -1, 1)))
    ends = {t: (bent(P["idle"], t), bent(P["sit"], t)) for t in "LR"}
    mask = {n: np.ones(len(W)) if "Step" in n else left if n[-1] == "L" else 1 - left for n in shapes}
    known = []
    for L in clips.values():
        pose = {**P["idle"], **{b: Ro.from_quat(q).as_matrix() for b, q in L.items()}}
        s, knee = ({t: (bent(pose, t)[i] - ends[t][0][i]) / (ends[t][1][i] - ends[t][0][i]) for t in "LR"} for i in (0, 1))
        s = {t: max(0, x) for t, x in s.items()}
        under = t_["V"] + sum(moves["Fold_Sit_" + t] * min(s[t], 1.15) + moves["Fold_Knee_" + t] * np.clip(knee[t], 0, 1.15) for t in "LR")
        M = body.bend(pose)[0]
        w = {}
        for t, o in ("LR", "RL"):
            w["Fold_Half_" + t], w["Fold_Sit_" + t] = max(0, 1 - abs(2 * s[t] - 1)), np.clip(2 * s[t] - 1, 0, 1.15)
            w["Fold_Step_" + t], w["Fold_Deep_" + t] = np.clip(s[t] - s[o], 0, 1.1), np.clip((s[t] - 1.05) / .45, 0, 1.1)
        crouch = {t: np.clip((s[t] - CROUCH[0]) / (CROUCH[1] - CROUCH[0]), 0, 1.1) * np.clip((s[t] - s[o]) / .5, 0, 1) for t, o in ("LR", "RL")}
        known.append((M, Skin(skin(under, t_["W"], M), faces), w, crouch))
    on = np.flatnonzero(free > .02)              # only the skirt is worked on: the rest of the tunic is far from the legs
    near, w_, free_ = A[on][:, on], W[on], free[on]
    own, flat = {n: shapes[n][on] for n in shapes}, base[on]
    mask = {n: m[on] for n, m in mask.items()}
    front = cut["id_low"][:, :FRONT + 1]
    apron = np.zeros(len(W))
    c = np.linspace(-1, 1, front.shape[1])
    apron[front] = (ease(1, .55, np.abs(c)))[None, :]
    apron = (apron * free)[on]
    middle = np.zeros(len(W))
    middle[front] = ease(.62, .25, np.abs(c))[None, :]
    middle = (middle * free)[on]
    belted = body.cut.get("belt", True)
    edge = np.maximum(cut["waist"] - .034 * k, flat[:, 2] + .002)

    def sink(p, d, beside):
        """What lies on no thigh hangs: it never stands up in front of the belt."""
        return np.clip(p[:, 2] - edge, 0, .006) * np.maximum(ease(.006, .020, d), ease(.006, .020, beside)) * belted
    for turn in range(6):
        bad, deep = 0, 0
        for M, s_, w, _ in known:
            v = flat + sum(own[n] * w[n] for n in own)
            p = skin(v, w_, M)
            d, _, beside = s_.off(p, True)
            out = (beside < .012) & (d < .001) & (d > -.07) & (free_ > .3)
            bad, deep = bad + out.sum(), max(deep, -d[out].min() if out.any() else 0)
            if not out.any():
                continue
            u, close = np.zeros_like(p), np.flatnonzero(np.abs(d) < .08)
            for i in range(40):
                d, N, beside = s_.off((p + u)[close], True)
                u[close] += N * (np.clip(.008 * (.4 + .6 * k) - d, 0, .012) * ease(.030, .012, beside) * (d > -.07))[:, None]
                u += (near @ u - u) * ((.45 if i < 32 else .12) * free_)[:, None]
                u *= np.minimum(1, free_ * 3)[:, None]
            r = unskin(p + u, w_, M) - v
            share = sum((w[n] * mask[n]) ** 2 for n in own)
            for n in own:
                own[n] += r * (w[n] * mask[n] / np.maximum(share, .30))[:, None] * .8
        print(f"skirt in {len(known)} poses of the clips, round {turn}: {bad} points under the cloth, at most {1000 * deep:.0f} mm")
        for n in own:                            # what one pose asked for is shared with the neighbors
            for i in range(3):
                own[n] += (near @ own[n] - own[n]) * (.35 * np.minimum(1, free_ * 3))[:, None]
            for i in range(12):                  # between the thighs both sides push against each other: no knot forms there
                own[n] += (near @ own[n] - own[n]) * (.5 * np.minimum(1, middle * 3))[:, None]
    # a crouch: between the thighs the front sags round instead of ending in a stiff point. Shapes of their own learn this, so nothing changes for who sits or walks
    limit = lambda v, most: v * np.minimum(1, most / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-9))
    learned = {t: np.zeros_like(flat) for t in "LR"}
    for turn in range(4):
        add, much = {t: np.zeros_like(flat) for t in "LR"}, {t: .2 for t in "LR"}
        for M, s_, w, crouch in known:
            if max(crouch.values()) < .1:
                continue
            v = flat + sum(own[n] * w[n] for n in own) + sum(learned[t] * crouch[t] for t in "LR")
            p = skin(v, w_, M)
            soft = p.copy()
            for i in range(50):
                soft += (near @ soft - soft) * (.5 * apron)[:, None]
                if belted:
                    d, N, beside = s_.off(soft, True)
                    soft[:, 2] -= sink(soft, d, beside) * apron
                if i % 10 == 9:
                    d, N, beside = s_.off(soft, True)
                    soft += N * (np.clip(.006 * k - d, 0, .01) * ease(.03, .012, beside) * (d > -.05) * apron)[:, None]
            r = limit(unskin(soft, w_, M) - v, .08 * k) * apron[:, None]
            for t in "LR":
                add[t] += r * crouch[t]
                much[t] += crouch[t] ** 2
        for t in "LR":
            learned[t] = limit(learned[t] + add[t] / much[t], .13 * k)
            for i in range(14):                  # what the middle learns, its neighbors learn too: no thread hangs alone
                learned[t] += (near @ learned[t] - learned[t]) * (.5 * np.minimum(1, free_ * 3))[:, None]
    for n in shapes:
        shapes[n][on] = own[n]
    extra = {"Fold_Crouch_" + t: np.zeros((len(W), 3)) for t in "LR"}
    for t in "LR":
        extra["Fold_Crouch_" + t][on] = learned[t]
    return extra


def lie(hung, way, F, A, skins, k, calm, head, snug=None):
    """The cloth in one pose: its smooth way round the bent body, plus the folds of the hung cloth that are wider than a few squares.
    way: where the cloth goes when it only follows the bones, which creases and overlaps inside a bent joint. skins: [(Skin, points, least distance)].
    calm: 1 on the chest and back, which only hang, 0 where joints bend. head: 1 round the sleeve head, which stays one round shape however the arm turns. snug: points that lie on what is under them (points, most distance)."""
    def clear(v, amount=1.0):
        for s, on, least in skins:
            d, N, beside = s.off(v[on], True)
            push = np.zeros(len(v))
            push[on] = np.clip(least - d, 0, .02) * ease(.016, .008, beside)          # not past the edge of that part of the body
            if calm.any():                       # chest, back and shoulder lift the cloth round them as well
                for _ in range(10):
                    push = np.maximum(push, (A @ push) * .985 * np.maximum(calm, head))
            push *= 1 - .85 * head               # nothing is under the sleeve head that could show
            v[on] += N * push[on][:, None] * amount
        return v
    w = way.copy()
    for i in range(40):                          # drawn smooth over knee, elbow and hip, and out of the body
        w += (A @ w - w) * .5 * (1 - .75 * calm)[:, None]
        if i % 2:
            clear(w)
        if snug is not None and i % 3 == 0 and i < 34:
            for s, on, most in snug:
                d, N = s.off(w[on])
                w[on] -= N * np.clip(d - most, 0, .01)[:, None]
    for i in range(50 if head.any() else 0):
        w += (A @ w - w) * .5 * head[:, None]
        if i % 4 == 3:
            clear(w, .6)
    fold = hung - way
    long = np.linalg.norm(fold, axis=1, keepdims=True)
    fold *= np.minimum(1, .022 * k / np.maximum(long, 1e-9)) * ease(.075 * k, .035 * k, long)        # cloth that slipped or tangled gives no fold
    for _ in range(5):                           # a fold is at least a few squares wide: what is finer is noise of the simulation
        fold = (fold + A @ fold) / 2
    for _ in range(14):
        fold += (A @ fold - fold) * .5 * calm[:, None]
    v = w + fold
    for _ in range(6):
        clear(v, .7)
        v += (A @ v - v) * .25
    return clear(v)


def main(folder, piece, pattern=False):
    body = Body(folder)
    k = body.tall
    d = dict(np.load(os.path.join(folder, piece + "_cut.npz"), allow_pickle=True))
    h, pl = np.load(os.path.join(folder, piece + "_hung.npz")), np.load(os.path.join(folder, piece + "_plan.npz"))
    F, W, cloth_piece = d["F"], d["W"], d["piece"]
    if pattern or not os.path.exists(PATTERN):
        old = dict(np.load(PATTERN)) if os.path.exists(PATTERN) else {}
        old[piece] = np.round(atlas(cloth_piece, d["uv"], piece) * 65535).astype(np.uint16)
        np.savez_compressed(PATTERN, **old)
    if piece not in np.load(PATTERN):
        raise SystemExit("run once with the word pattern")
    uv = np.load(PATTERN)[piece] / 65535.0
    # ---- each pose, brought back to the pose of the skeleton
    rest = {}
    faces = np.where(body.F < 0, body.F[:, 2:3], body.F)
    arm = body.W[:, [i for i, b in enumerate(body.bones) if b.startswith(("upper_arm", "forearm"))]].sum(1)[faces].mean(1)
    hand = body.W[:, [i for i, b in enumerate(body.bones) if b.startswith(("hand", "thumb", "index", "middle", "ring", "little", "foot", "toes", "head"))]].sum(1)[faces].mean(1)
    of_arm = d["W"][:, [i for i, b in enumerate(body.bones) if b.startswith(("upper_arm", "forearm", "hand"))]].sum(1) > .5
    N4 = spread(F, len(W))
    under = np.load(os.path.join(folder, "trousers_rest.npz")) if piece == "tunic" else None
    for m in h.files:
        B = skin(body.V, body.W, pl["M_" + m])
        way = pl["cloth"][list(pl["mark_frames"])[list(pl["mark_names"]).index(m)] - 1].astype(float)
        skins, snug = [], None
        for who, on, least in ((of_arm, arm > .3, .0055), (~of_arm, arm < .6, .0065)):
            if who.any():
                skins.append((Skin(B, faces[on & (hand < .3)], N=normals(B, body.F)), np.flatnonzero(who), least * (.4 + .6 * k)))
        if under is not None:                    # the skirt lies over the trousers, and one sits on it
            T_ = skin(under[m if m in under else "idle"], under["W"], pl["M_" + m])
            s_ = Skin(T_, under["F"])
            skirt = np.flatnonzero((~of_arm) & (d["V"][:, 2] < d["waist"] - .01 * k))
            skins.append((s_, skirt, .0050))
            if m == "sit":
                way, share = lap(way, d, T_, k)
                snug = [(s_, skirt[share[skirt] < .4], .013)]
        calm = ease(d["waist"] + .02 * k, d["waist"] + .10 * k, d["V"][:, 2]) * (~of_arm) if piece == "tunic" else np.zeros(len(W))
        for _ in range(8):
            calm = (calm + N4 @ calm) / 2
        head = np.zeros(len(W))
        if piece == "tunic" and m in ("raised", "reach"):
            for t in "LR":
                head[d["id_sleeve_" + t]] = (1 - ease(.06, .22, np.linspace(0, 1, SLEEVE + 1)))[:, None]
            for _ in range(7):
                head = np.maximum(head, (N4 @ head) * .93)
            head = (head + N4 @ head) / 2
        hung = h[m].astype(float)
        if piece == "tunic" and m == "sit":      # the skirt is held between body, lap and seat: hardly a fold
            held = ease(d["waist"] + .03 * k, d["waist"] - .03 * k, d["V"][:, 2]) * (~of_arm)
            hung += (way - hung) * (.9 * held)[:, None]
        v = lie(hung, way, F, N4, skins, k, calm, head, snug)
        if snug is not None:
            v += over(v, s_, N4, ease(d["waist"] - .020 * k, d["waist"] - .050 * k, d["V"][:, 2]) * (~of_arm), .0055)
        rest[m] = unskin(v, W, pl["M_" + m])
    if piece == "trousers":
        np.savez(os.path.join(folder, "trousers_rest.npz"), W=W, F=F, **rest)
    base = rest["idle"]
    nv = len(base)
    shapes = {}
    x = skin(base, W, pl["M_idle"])
    left = ease(-.045 * k, .045 * k, x[:, 0]) if piece == "trousers" else ease(-.10 * k, .10 * k, x[:, 0])          # a skirt is one piece: its halves blend into each other widely
    if piece == "tunic":
        sleeve = {t: np.zeros(nv) - 1 for t in "LR"}
        for t in "LR":
            sleeve[t][d["id_sleeve_" + t]] = np.linspace(0, 1, SLEEVE + 1)[:, None]
        anysleeve = (sleeve["L"] >= 0) | (sleeve["R"] >= 0)
        torso = ~anysleeve
        lowpart = ease(d["waist"] + .22 * k, d["waist"] + .02 * k, x[:, 2]) * torso
        if body.cut.get("belt", True):
            lowpart *= 1 - np.exp(-(np.maximum(0, np.abs(x[:, 2] - d["waist"]) - .022 * k) / (.022 * k)) ** 2)          # under the belt the cloth stays put
        for t, side in (("L", left), ("R", 1 - left)):
            s = sleeve[t]
            shapes["Fold_Elbow_" + t] = ("sit", ease(.14, .32, s) * (s >= 0))
            shapes["Fold_Sit_" + t] = ("sit", lowpart * side)
            near = np.where(s >= 0, ease(.66, .34, s), torso * side * ease(d["waist"] + .03 * k, d["waist"] + .22 * k, x[:, 2]))
            shapes["Fold_Reach_" + t] = ("reach", near)
            shapes["Fold_Raise_" + t] = ("raised", near)
    else:
        for t, side in (("L", left), ("R", 1 - left)):
            on = np.zeros(nv, bool)
            on[d["id_leg_" + t]] = True
            other = np.zeros(nv, bool)
            other[d["id_leg_" + ("R" if t == "L" else "L")][1:]] = True
            s_ = np.where(on, np.where(d["down"] > .06, 1, side), np.where(other, 0, side))
            shapes["Fold_Sit_" + t] = ("sit", s_ * ease(.40, .22, d["down"]))
            shapes["Fold_Knee_" + t] = ("sit", s_ * ease(.22, .40, d["down"]))
        # a pressed crease down the front and the back of each leg
    delta = {}
    for n, (m, mask) in shapes.items():
        q = (rest[m] - base) * mask[:, None]
        long = np.linalg.norm(q, axis=1, keepdims=True)
        delta[n] = q * np.minimum(1, (.18 if n.startswith("Fold_Sit") and piece == "tunic" else .09) * k / np.maximum(long, 1e-9))
        print(f"{n}: {100 * long.max():.1f} cm at most, {100 * long[mask > .5].mean():.2f} on average")
    if piece == "tunic":
        delta.update(steps(body, d, W, base, delta, folder, N4, left, k))
    if piece == "tunic":                         # after the shapes, so that these folds stay in every pose
        soft = ease_folds(body, d, x, torso, sleeve, left, k) * (1 if "kind" not in body.cut else 1.15)
        for _ in range(2):
            soft = (soft + N4 @ soft) / 2
        base = base + normals(base, F) * soft[:, None]
    else:
        over_ = os.path.join(folder, "tunic_cut.npz")
        soft = leg_folds(d, x, k, float(np.load(over_, allow_pickle=True)["hem"]) if os.path.exists(over_) else 9.0)
        for _ in range(2):
            soft = (soft + N4 @ soft) / 2
        base = base + normals(base, F) * soft[:, None]
    # ---- texture coordinates of any square of the plain cloth
    look = {}
    for f, u in zip(F, uv):
        for a in range(4):
            look.setdefault(int(f[a]), []).append((frozenset(int(i) for i in f), u[a]))
    whole = {frozenset(int(i) for i in f): {int(i): u[a] for a, i in enumerate(f)} for f, u in zip(F, uv)}

    def uvof(Q, loose=False):
        out = np.zeros((len(Q), 4, 2))
        for i, q in enumerate(Q):
            m = whole.get(frozenset(int(v) for v in q))
            if m is None:
                raise SystemExit("no such square")
            out[i] = [m[int(v)] for v in q]
        return out
    mesh = Mesh(F, uv, W)
    way = lambda ids: 1 if frozenset(int(i) for i in ids[:2, :2].ravel()) in whole and turned(ids) else -1

    def turned(ids):
        """Does a block of point numbers, read row by row, face outward?"""
        q = [int(ids[0, 0]), int(ids[0, 1]), int(ids[1, 1])]
        for f in F[np.isin(F, q).sum(1) == 3][:1]:
            f = [int(i) for i in f]
            i = f.index(q[0])
            return f[(i + 1) % 4] == q[1]
        return True
    Nb = normals(base, F)
    B = Skin(body.V, np.where(body.F < 0, body.F[:, 2:3], body.F)[(body.V[body.F[:, 0]][:, 2] > body.J["chest"][2] + .1 * k)])
    extra = {}
    if piece == "tunic":
        fr, bk, low = d["id_front"], d["id_back"], d["id_low"]
        sc = int(d["sc"])
        front_all = np.concatenate([low[::-1][:-1, :FRONT + 1], fr])          # the whole front, from the hem up
        uniform = "kind" not in body.cut         # sweaters, cardigans and jackets have no button band, welt or cords
        # button band: an open edge with the thickness of cloth, fading into its seam
        c0, c1 = PLACKET
        ids = front_all[:, c0:c1 + 1]
        lift = np.interp(np.arange(c1 - c0 + 1), [0, 1, c1 - c0 - 1, c1 - c0], [.0030, .0032, .0018, .0003])[None, :]
        if uniform:
            overlay(mesh, ids, uvof, lift, 1 if turned(ids) else -1, {"left": True, "bottom": True}, W)
        # a welt pocket on his right
        a, b, r0, r1 = POCKET
        ids = fr[r0:r1 + 1, a:b + 1]
        if uniform:
            overlay(mesh, ids, uvof, .0026, 1 if turned(ids) else -1, {"left": True, "right": True, "top": True, "bottom": True}, W)
        vest = body.cut.get("kind") == "vest"    # its sleeves are a shirt's: faces of kind 2
        for t in "LR":                           # turned-back cuffs
            sl = d["id_sleeve_" + t]
            if vest:
                mesh.kind[0][np.isin(mesh.F[0], sl[1:]).any(1)] = 2
                ring = np.c_[sl[:4], sl[:4, :1]]
                overlay(mesh, ring[::-1], uvof, np.array([.0042, .0046, .0036, .0010])[:, None], 1 if turned(ring[::-1]) else -1, {"bottom": True}, W)          # the ribbed edge of the armhole
            ids = np.c_[sl[-CUFF - 1:], sl[-CUFF - 1:, :1]]
            up = ids[::-1]
            w = 1 if turned(up) else -1
            overlay(mesh, up, uvof, .0030, w, {"top": True}, W, 2 if vest else 0)
            hem(mesh, base, Nb, sl[-1], sl[-2], uvof, W, .0046, .008, out=.0030, lining=(sl[-5], sl[-9]), kind=2 if vest else 0)
        hem(mesh, base, Nb, low[-1], low[-2], uvof, W, .0034, .010)
        collar(mesh, body, d, W, base, B, k)
        # cords: along the band's open edge and round the top of the cuffs
        line = front_all[:, c0]
        cords = "LR" if uniform else ""
        inner = front_all[:, c0 + 1]
        cord = lambda f: (lambda V, N: tube(f(V, N), .0011))
        kind = 1
        P = lambda V, N: V[line] + N[line] * .0026 + unit(V[line] - V[inner]) * .0016
        if uniform:
            mesh.add(cord(P), np.repeat(W[line], 6, 0), tube_faces(len(line)), np.zeros((len(line) * 6 - 6, 4, 2)), kind)
        for t in cords:
            sl = d["id_sleeve_" + t]
            r, q = np.r_[sl[-CUFF - 1], sl[-CUFF - 1, :1]], np.r_[sl[-CUFF - 2], sl[-CUFF - 2, :1]]
            P = lambda V, N, r=r, q=q: V[r] + N[r] * .0022 + unit(V[q] - V[r]) * .0018
            mesh.add(cord(P), np.repeat(W[r], 6, 0), tube_faces(len(r)), np.zeros((len(r) * 6 - 6, 4, 2)), kind)
        extra = dict(waist=d["waist"], waist_row=low[int(np.argmin(np.abs(base[low][:, :, 2].mean(1) - d["waist"])))])
    else:
        for t in "LR":
            lg = d["id_leg_" + t]
            hem(mesh, base, Nb, lg[-1], lg[-2], uvof, W, .0032, .012)
        hf, inn = (LEG - CROTCH) // 2, LEG - CROTCH // 2
        ridge = np.zeros(nv)
        for t in "LR":
            lg = d["id_leg_" + t]
            for c in ((hf + inn - LEG) // 2, (hf + inn) // 2):
                ridge[lg[:, c]] = .0024 * ease(.05, .22, np.linspace(0, 1, len(lg))) * ease(1, .84, np.linspace(0, 1, len(lg))) * k
        cut = os.path.join(folder, "tunic_cut.npz")
        if os.path.exists(cut):                  # slimmer where the skirt covers them, so that it has room to move
            edge = np.load(cut, allow_pickle=True)["hem"]
            ridge -= .011 * k * ease(edge - .015 * k, edge + .035 * k, x[:, 2])
        base = base + Nb * ridge[:, None]
    # ---- everything once for the plain shape and once for each fold
    P0 = mesh.points(base, normals(base, F))
    names, moves = [], []
    for n, q in delta.items():
        v = base + q
        names.append(n)
        moves.append((mesh.points(v, normals(v, F)) - P0).astype(np.float32))
    F_, U_, W_, K_ = np.concatenate(mesh.F), np.concatenate(mesh.uv), np.concatenate(mesh.W), np.concatenate(mesh.kind)
    if piece == "trousers":                      # nothing of them shows above the edge of the tunic, in any clip
        top = np.load(os.path.join(folder, "tunic_cut.npz"), allow_pickle=True)["hem"] + .075 * k if os.path.exists(os.path.join(folder, "tunic_cut.npz")) else 9
        keep = skin(P0, W_, pl["M_idle"])[F_][:, :, 2].min(1) < top
        F_, U_, K_ = F_[keep], U_[keep], K_[keep]
    np.savez(os.path.join(folder, piece + "_shape.npz"), V=P0, F=F_, uv=U_, W=T.four(W_), kind=K_, names=np.array(names), moves=np.array(moves), plain=nv, M_idle=pl["M_idle"], **extra)
    print("SEWN", piece, len(P0), "points", 2 * len(F_), "triangles")


def collar(mesh, body, d, W, base, B, k):
    """A stand-up collar of two layers with a rounded edge. It closes where the button band does: one end lies over the other."""
    tall = body.cut.get("collar", .046) * k
    if tall <= 0:
        return
    sc, fr, bk = int(d["sc"]), d["id_front"], d["id_back"]
    ring = np.r_[fr[UP, sc:FRONT - sc + 1], bk[UP, sc + 1:FRONT - sc][::-1]]                    # from his right over the front to the left and round the back
    at = PLACKET[0] - sc
    loop = np.roll(ring, -at)
    n = len(loop)
    over = 5
    loop = np.r_[loop, loop[:over]]                              # the end that lies on top
    m = len(loop)
    nk = body.J["neck"]
    axis = unit(body.J["head"] - nk)
    N0 = normals(base, d["F"])
    prof = [(-.006, .0000), (.10, .0012), (.30, .0016), (.55, .0016), (.80, .0016), (.96, .0014), (1.0, .0002), (1.0, -.0018), (.96, -.0030), (.70, -.0032), (.35, -.0032), (-.12, -.0032)]
    lay = np.zeros(m)
    lay[:over + 1] = np.linspace(-.0026, 0, over + 1)            # below the other end, and out again
    s = np.arange(m)
    c0 = base[loop].mean(0)
    rel = base[loop] - c0
    frontness = ease(.0, 1.0, -unit(rel * [1, 1, 0])[:, 1])
    up = unit(np.array([0, 0, 1.0]) * .75 + axis * .25)
    Hh = tall * (1 - .16 * frontness)
    # how far in the collar leans at each height: never closer to the neck than 5 mm
    lean = np.zeros((m, 7))
    inward = -unit(rel - np.outer(rel @ up, up))
    for j, t in enumerate(np.linspace(0, 1, 7)):
        p = base[loop] + up * (Hh * t)[:, None]
        want = (.10 + .10 * (1 - frontness)) * Hh * t
        for _ in range(12):
            gap, _ = B.off(p + inward * want[:, None])
            want = np.where(gap < .0062, want - .0012, want)
        for _ in range(8):
            want[1:-1] = (want[:-2] + 2 * want[1:-1] + want[2:]) / 4
        lean[:, j] = want

    def make(V, N):
        p = V[loop]
        r = p - p.mean(0)
        inn = -unit(r - np.outer(r @ up, up))
        rows = []
        for a, o in prof:
            t = np.clip(a, 0, 1)
            l = np.array([np.interp(t, np.linspace(0, 1, 7), lean[i]) for i in range(m)])
            rows.append(p + up * (Hh * a if a >= 0 else np.full(m, a if a > -.05 else a * tall))[:, None] + inn * (l - o - lay)[:, None])
        return np.concatenate(rows)
    nr = len(prof)
    ids = np.arange(nr * m).reshape(nr, m)
    F = np.stack([ids[:-1, :-1], ids[:-1, 1:], ids[1:, 1:], ids[1:, :-1]], -1).reshape(-1, 4)
    run = np.r_[0, np.cumsum(np.linalg.norm(np.diff(np.array([(a * tall, o) for a, o in prof]), axis=0), axis=1))]
    long = np.r_[0, np.cumsum(np.linalg.norm(np.diff(base[loop], axis=0), axis=1))]
    long = long / long[-1] * .50
    U = np.stack(np.meshgrid(run, long, indexing="ij"), -1)
    U = np.stack([U[..., 0] + 1.00, U[..., 1] + .850], -1) / SHEET["tunic"]                   # the free strip beside the sleeves
    Uq = np.stack([U[:-1, :-1], U[:-1, 1:], U[1:, 1:], U[1:, :-1]], -2).reshape(-1, 4, 2)
    V = make(base, N0)
    q = V[F]
    out = np.cross(q[:, 2] - q[:, 0], q[:, 3] - q[:, 1])
    outer = np.arange(len(F)) < 4 * (m - 1)
    if (out[outer] * (q[outer].mean(1) - c0)).sum() < 0:
        F, Uq = F[:, ::-1], Uq[:, ::-1]
    u_ = Uq[:, :, :]
    d1, d2 = u_[:, 2] - u_[:, 0], u_[:, 3] - u_[:, 1]
    if (d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]).sum() < 0:    # the picture must not lie mirrored on it
        Uq = Uq.copy()
        lo, hi = Uq[:, :, 1].min(), Uq[:, :, 1].max()
        Uq[:, :, 1] = lo + hi - Uq[:, :, 1]
    w = W[loop].copy()
    nb, hb = body.bones.index("neck"), body.bones.index("chest")
    ww = []
    for a, _ in prof:
        t = .5 * np.clip(a, 0, 1)
        q_ = w * (1 - t)
        q_[:, nb] += t
        ww.append(q_)
    # the two ends, closed
    FF, UU = [F], [Uq]
    for e, flip in ((0, 1), (m - 1, -1)):
        for r in range(nr // 2 - 1):
            f = np.array([[ids[r, e], ids[r + 1, e], ids[nr - 2 - r, e], ids[nr - 1 - r, e]]])
            u = np.array([[U[r, e], U[r + 1, e], U[r + 1, e] + .001, U[r, e] + .001]])
            p = V[f[0]]
            nn = np.cross(p[2] - p[0], p[3] - p[1])
            go = V[ids[3, e]] - V[ids[3, e + flip]]
            FF.append(f if nn @ go > 0 else f[:, ::-1])
            UU.append(u if nn @ go > 0 else u[:, ::-1])
    mesh.add(make, np.concatenate(ww), np.concatenate(FF), np.concatenate(UU))


# farm below: *.npz *.json
if __name__ == "__main__":
    if {"--farm", "--there"} & set(sys.argv):
        import farm
        sys.exit(farm.command("tools/sew.py", [a for a in sys.argv[1:] if a != "--farm"], False))
    main(sys.argv[1], sys.argv[2], "pattern" in sys.argv[3:])
