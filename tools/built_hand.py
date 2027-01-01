"""A hand that was built: for a person file with "built_hand": {"side": "L", "shell": [...], "grip": [...], "metal": [...]} (linear colors, all optional).

It takes the place of the grown hand and is shaped from it, so it has the same size, bones and grip, and works in every clip: a soft dark grip that bends like skin,
and on the back of it hard plates, one for each bone, which never bend. Between the plates the grip shows at every joint, with a metal pin through it.
person.py calls build(); nothing else changes: the same node `Hands`, the same bones, the same markers.
"""
import numpy as np

unit = lambda v: v / (np.linalg.norm(v, axis=-1, keepdims=True) + 1e-12)
COLORS = dict(shell=(.60, .565, .50), grip=(.035, .035, .040), metal=(.46, .30, .15))
GRIP, SHELL, METAL = 0, 1, 2


def triangles(F):
    return np.array([(f[0], f[i], f[i + 1]) for f in F for i in range(1, len(f) - 1)])


def normals(V, T):
    n = np.zeros_like(V)
    c = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
    for k in range(3):
        np.add.at(n, T[:, k], c)
    return unit(n)


def even(V, T, times):
    """Wrinkles and nails go, the size stays. The open edge at the arm is left alone."""
    E = np.unique(np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), 1), axis=0, return_counts=True)
    E, rim = E[0], np.unique(E[0][E[1] == 1])
    deg = np.bincount(E.ravel(), minlength=len(V))[:, None]
    for i in range(times):
        for push in (.55, -.57):
            s = np.zeros_like(V)
            np.add.at(s, E[:, 0], V[E[:, 1]])
            np.add.at(s, E[:, 1], V[E[:, 0]])
            d = (s / np.maximum(deg, 1) - V) * push
            d[rim] = 0
            V = V + d
    return V


def clip(T, data, s):
    """The part of a mesh where s > 0, cut along s = 0. data: arrays with a row for each point, all cut alike."""
    new, rows, out = {}, [list(d) for d in data], []
    s = np.where(np.abs(s) < 1e-7, 1e-7, s)

    def between(a, b):
        k = (min(a, b), max(a, b))
        if k not in new:
            t = s[k[0]] / (s[k[0]] - s[k[1]])
            new[k] = len(rows[0])
            for r in rows:
                r.append(r[k[0]] * (1 - t) + r[k[1]] * t)
        return new[k]
    for f in T:
        ring = []
        for a, b in zip(f, np.roll(f, -1)):
            if s[a] > 0:
                ring.append(int(a))
            if (s[a] > 0) != (s[b] > 0):
                ring.append(between(int(a), int(b)))
        out += [(ring[0], ring[i], ring[i + 1]) for i in range(1, len(ring) - 1)]
    if not out:
        return np.zeros((0, 3), int), [np.array(r)[:0] for r in rows]
    out = np.array(out)
    used, at = np.unique(out, return_inverse=True)
    return at.reshape(-1, 3), [np.array(r)[used] for r in rows]


def weld(T, data, size=.00045):
    """Tiny edges that a cut leaves are closed."""
    V = data[0]
    to = np.arange(len(V))
    for a, b in np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]):
        while to[a] != a:
            a = to[a]
        while to[b] != b:
            b = to[b]
        if a != b and np.linalg.norm(V[a] - V[b]) < size:
            to[max(a, b)] = min(a, b)
    for i in range(len(to)):
        while to[i] != to[to[i]]:
            to[i] = to[to[i]]
    T = to[T]
    T = T[(T[:, 0] != T[:, 1]) & (T[:, 1] != T[:, 2]) & (T[:, 2] != T[:, 0])]
    used, at = np.unique(T, return_inverse=True)
    return at.reshape(-1, 3), [d[used] for d in data]


def plate(T, V, N, high=.0011, deep=.0016, edge=.0006):
    """A hard plate on a patch of the hand: its rim is rounded and goes down into the grip."""
    E = np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]])
    seen = {(a, b) for a, b in E}
    rim = [(a, b) for a, b in E if (b, a) not in seen]
    out_ = np.zeros_like(V)                      # away from the patch, along the skin
    for a, b in rim:
        o = np.cross(V[b] - V[a], N[a] + N[b])
        out_[a] += o
        out_[b] += o
    on = np.unique(np.array(rim))
    out_[on] = unit(out_[on] - N[on] * (out_[on] * N[on]).sum(1, keepdims=True))
    top = V + N * high
    top[on] -= out_[on] * edge
    P, F, at = [top], [tuple(t) for t in T], {i: len(V) + k for k, i in enumerate(on)}
    P.append(V[on] + N[on] * (high - edge * .9))
    P.append(V[on] - N[on] * deep)
    n = len(on)
    for a, b in rim:
        F += [(b, a, at[a], at[b]), (at[b], at[a], at[a] + n, at[b] + n)]
    return np.concatenate(P), F


def pin(c, axis, radius, half, sides=14):
    """A short round pin through a joint, with a small bevel at both ends."""
    e1 = unit(np.cross(axis, [0, 0, 1.0]) if abs(axis[2]) < .9 else np.cross(axis, [1.0, 0, 0]))
    e2 = np.cross(axis, e1)
    a = np.linspace(0, 2 * np.pi, sides, endpoint=False)
    ring = lambda r, h: c + axis * h + (np.cos(a)[:, None] * e1 + np.sin(a)[:, None] * e2) * r
    V = np.concatenate([ring(radius * .78, -half), ring(radius, -half + .0005), ring(radius, half - .0005), ring(radius * .78, half)])
    F = [(k * sides + i, k * sides + (i + 1) % sides, (k + 1) * sides + (i + 1) % sides, (k + 1) * sides + i) for k in range(3) for i in range(sides)]
    F += [tuple(range(sides))[::-1], tuple(3 * sides + i for i in range(sides))]
    return V, F


def build(V, F, W, bones, J, side):
    """V, F, W: the fine hand of one side as it was grown. Gives points, faces, weights and a material for each face."""
    T = triangles(F)
    V = even(V, T, 24)
    N = normals(V, T)
    at = {b: i for i, b in enumerate(bones)}
    P, FF, WW, M = [V - N * .0008], [tuple(int(i) for i in f) for f in F], [W], [GRIP] * len(F)
    count = len(V)
    s_ = side
    hand, mid = J["hand_" + s_], J["middle_01_" + s_]
    ahead = unit(mid - hand)
    across = J["index_01_" + s_] - J["little_01_" + s_]
    across = unit(across - ahead * (across @ ahead))                     # towards the thumb
    back = np.cross(ahead, across)
    curl = J["middle_03_" + s_] - mid
    back = back if back @ unit(curl - ahead * (curl @ ahead)) < 0 else -back        # fingers curl towards the palm

    def add(p, f, bone, mat):
        nonlocal count
        w = np.zeros((len(p), len(bones)))
        w[:, at[bone]] = 1
        P.append(p), WW.append(w)
        FF.extend(tuple(int(i) + count for i in q) for q in f)
        M.extend([mat] * len(f))
        count += len(p)

    def cover(fields, bone, **k):
        t, d = T, [V, N, *[x[:, None] for x in fields]]
        for i in range(len(fields)):
            t, d = clip(t, d, d[2 + i][:, 0])
            if not len(t):
                return
        t, d = weld(t, d)
        p, f = plate(t, d[0], unit(d[1]), **k)
        add(p, f, bone, SHELL)
    # ---- fingers: a plate over the back of each bone
    for name in ("thumb", "index", "middle", "ring", "little"):
        j = [J[f"{name}_0{k}_{s_}"] for k in (1, 2, 3)]
        mine = W[:, [at[f"{name}_0{k}_{s_}"] for k in (1, 2, 3)]].sum(1)
        far = V[mine > .9]
        end = j[2] + unit(j[2] - j[1]) * ((far - j[2]) @ unit(j[2] - j[1])).max()
        j.append(end)
        up = back if name != "thumb" else None
        bend = np.cross(j[1] - j[0], j[3] - j[2])
        bend = unit(bend) if np.linalg.norm(bend) > 1e-7 else across
        if name == "thumb":                      # its back looks to the side, away from the palm
            x = unit(j[3] - j[0])
            up = across * .55 + back * .85
            up = unit(up - x * (up @ x))
            bend = unit(np.cross(x, up))
        for k in (0, 1, 2):
            a, b = j[k], j[k + 1]
            x, L = unit(b - a), np.linalg.norm(b - a)
            u = unit(up - x * (up @ x))
            q = V - a
            s = q @ x
            away = q - s[:, None] * x
            r = np.linalg.norm(away, axis=1)
            level = (away @ u) / np.maximum(r, 1e-5)
            girth = np.median(r[(mine > .9) & (s > L * .3) & (s < L * .7)])
            lo = .0042 if k or name == "thumb" else .30 * L          # the first plate begins where the finger leaves the hand
            hi = L - .0030 if k < 2 else L * 2
            reach = girth * 1.9 - r              # not its neighbor
            near = (mine - .55) * .01
            cover([near, reach, (s - lo) + (level - 1) * .0010, hi - s + (level - 1) * .0010, (level + (.16 if k < 2 else .02)) * girth], f"{name}_0{k + 1}_{s_}")
            if k and (name, k) != ("thumb", 1):
                wide = V[(mine > .9) & (np.abs(s) < .003)]          # through the middle of the joint, and it shows only at the two ends
                mid_ = (wide.max(0) + wide.min(0)) / 2
                h = np.abs((wide - mid_) @ bend)
                add(*pin(mid_ + u * girth * .10, bend, min(.0027, girth * .34), float(h.max()) + .0002), f"{name}_0{k}_{s_}", METAL)
    # ---- the back of the hand: one plate, with a slot between the long bones of the fingers
    q = V - hand
    x, y, z = q @ ahead, q @ across, q @ back
    span = np.linalg.norm(mid - hand)
    knuckles = [J[f"{n}_01_{s_}"] - hand for n in ("little", "ring", "middle", "index")]
    ky, kx = np.array([k @ across for k in knuckles]), np.array([k @ ahead for k in knuckles])
    front = np.interp(y, ky, kx) - .0095
    side_ = N @ back
    thumb = W[:, at["thumb_01_" + s_]] + W[:, at["thumb_02_" + s_]] + W[:, at["thumb_03_" + s_]]
    top = [(.34 - thumb) * .02, (x - .012), front - x, (side_ - .10) * .02]
    edges = [-1, *[(ky[i] + ky[i + 1]) / 2 for i in range(3)], 1]
    for i in range(4):                           # four long plates, a hair apart
        cover([*top, y - edges[i] - .0006, edges[i + 1] - .0006 - y], "hand_" + s_)
    # ---- a metal band at the wrist, like that of a watch
    fore = unit(hand - J["forearm_" + s_])
    q = V - hand
    along = q @ fore
    ring = q - along[:, None] * fore
    c = ring[np.abs(along) < .004].mean(0) + hand
    ang = np.linspace(0, 2 * np.pi, 48, endpoint=False)
    e1 = unit(across - fore * (across @ fore))
    e2 = np.cross(fore, e1)
    rel = V - c
    pa, pr = np.arctan2(rel @ e2, rel @ e1), np.hypot(rel @ e1, rel @ e2)
    near = np.abs(along) < .006
    R = np.array([pr[near & (np.abs((pa - t + np.pi) % (2 * np.pi) - np.pi) < .22)].max() for t in ang])
    for _ in range(4):
        R = np.maximum(R, (np.roll(R, 1) + np.roll(R, -1)) / 2)
    prof = [(-.0010, -.0050), (.0012, -.0050), (.0018, -.0042), (.0018, .0042), (.0012, .0050), (-.0010, .0050)]
    bv = np.array([c + fore * h + (math_c * e1 + math_s * e2) * (rr + o) for math_c, math_s, rr in zip(np.cos(ang), np.sin(ang), R) for o, h in prof])
    m, n = len(ang), len(prof)
    bf = [(i * n + k, (i + 1) % m * n + k, (i + 1) % m * n + k + 1, i * n + k + 1) for i in range(m) for k in range(n - 1)]
    cen = bv.mean(0)
    f0 = bf[2]
    if np.cross(bv[f0[1]] - bv[f0[0]], bv[f0[2]] - bv[f0[0]]) @ (bv[f0[0]] - cen) < 0:
        bf = [f[::-1] for f in bf]
    add(bv, bf, "hand_" + s_, METAL)
    return np.concatenate(P), FF, np.concatenate(WW), M
