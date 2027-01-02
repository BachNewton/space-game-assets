"""The creeper of the garden that is never lit.  python nightpod.py

It creeps over walls as flat forking cords with shut pods. Where it comes from, a broken moon fills the sky at night with its ring, and days are dry: so it opens in the dark, when dew falls and pale threads can catch it, and shuts in any stronger light.
Growth of the last years does not open yet. So `nightpod_wall`, an even grey crust while a lamp burns, shows a dark rectangle among its pale pods once it is dark: a plate hung there until somebody took it down.
"""
import math
import os

import numpy as np

import kinds
from mesh import Glb, Wood, clean, leaf_material, norm
from paint import HERE, cells, fbm, mix, normal, save, srgb, step
from tallyfan import tube

K = kinds.KINDS["nightpod"]
PX, S = 512, 2
PLATE = (.00, 1.02, .46, .30)                                          # where the plate hung: middle, width and height on the wall
SHAPES = {"nightpod_wall": dict(seed=4, wide=1.8, high=1.8, starts=8, plate=True), "nightpod_patch": dict(seed=12, wide=.72, high=.62, starts=3, plate=False)}
GRID = .034                                                             # how close cords come to each other
STATES = ("fresh", "shut", "thirsty", "dead")


def paint():
    w = PX * S
    y, x = np.mgrid[0:w, 0:w].astype(np.float32)
    u, v = (x + .5) / w, 1 - (y + .5) / w                              # u along the pod, v from its hinge to its lip
    big, mid, fine = (fbm(u, v, n, n, 4, 3100 + n) for n in (3, 11, 60))
    less = lambda z: z.reshape(PX, S, PX, S, *z.shape[2:]).mean((1, 3))     # noqa: E731
    C_, N_, O_, A_ = np.zeros((2 * PX, 4 * PX, 3), np.float32), np.zeros((2 * PX, 4 * PX, 3), np.float32), np.zeros((2 * PX, 4 * PX, 3), np.float32), np.ones((2 * PX, 4 * PX), np.float32)

    def put(cell, C, H, R, across, A=None):
        at = np.s_[cell // 4 * PX:(cell // 4 + 1) * PX, cell % 4 * PX:(cell % 4 + 1) * PX]
        if A is not None:
            from scipy.ndimage import distance_transform_edt
            C = C[tuple(distance_transform_edt(A < .5, return_distances=False, return_indices=True))]
            A_[at] = less(A)
        C_[at], N_[at] = srgb(less(C)), normal(less(H + 0 * u), across / PX) * .5 + .5
        O_[at] = np.dstack([np.ones((PX, PX)), np.clip(less(R + 0 * u), .15, 1), np.zeros((PX, PX))])
    flat = lambda c: np.broadcast_to(np.float32(c), (w, w, 3)).copy()     # noqa: E731
    d1, d2, g = cells(u, v, 16, 9, 3110)
    plate = step(.02, .16, d2 - d1)
    for cell, dry in ((0, 0), (4, 1)):                                 # outside: small hard plates, like bark
        C = flat(K["leaf_color"] if not dry else (.150, .115, .080)) * (1 + .5 * (g - .5) + .35 * big + .2 * fine)[..., None]
        C = mix(mix(C, (.045, .038, .034), .7 * (1 - plate)), (.20, .195, .165), .55 * step(.25, .7, mid + .3 * v))
        C = mix(C, (.110, .050, .045), .6 * step(.86, .99, v + .03 * mid))
        put(cell, C, .00045 * plate * (1 + .4 * g) + .00008 * fine, .70 + .12 * mid, .03)
    for cell, dry in ((1, 0), (5, 1)):                                 # inside: pale flesh with veins that run from the hinge
        lip = .935 + .05 * fbm(u, 0 * v + .5, 7, 1, 3, 3140 + cell) + .018 * fbm(u, 0 * v + .5, 40, 1, 2, 3150 + cell)
        vein = np.abs(fbm((u + .05 * np.sin(v * 2.6 + u * 5) * v) % 1, v * .12, 20, 2, 2, 3120 + cell))
        C = flat((.740, .715, .610) if not dry else (.330, .265, .185)) * (1 + .10 * big + .06 * fine)[..., None]
        C = mix(C, (.330, .300, .330) if not dry else (.16, .12, .09), .34 * step(.10, .0, vein) * step(1., .2, v) + .25 * step(.30, .0, v))
        C = mix(C, (.300, .130, .150) if not dry else (.14, .09, .06), .75 * step(.07, .0, lip - v))
        put(cell, C, .00005 * step(.16, 0, vein) + .00004 * fine, .42 + .25 * dry + .06 * mid, .03)
    for cell, dry in ((2, 0), (6, 1)):                                 # threads that catch dew, each with a drop at its end
        rng, A, C = np.random.default_rng(7), np.zeros_like(u), flat((.640, .600, .420) if not dry else (.24, .18, .11))
        for _ in range(8):
            b, high, lean, curl = rng.uniform(.30, .70), rng.uniform(.55, .95), rng.normal(0, .26), rng.normal(0, .10)
            t = np.clip(v / high, 0, 1)
            c = b + lean * t + curl * np.sin(t * 5)
            on = (np.abs(u - c) < .0062 * (1 - .4 * t)) & (v < high)
            knob = np.hypot(u - (b + lean + curl * math.sin(5)), v - high) < .014 * (1 - .5 * dry)
            A = np.maximum(A, on | knob)
            C[knob] = np.float32((.760, .740, .600)) if not dry else np.float32((.20, .14, .09))
        A[(u < .01) | (u > .99)] = 0
        put(cell, C * (.75 + .25 * v)[..., None], 0 * u, .35 + .3 * dry, .03, A)
    line = fbm(u, v, 30, 4, 3, 3130)
    C = flat(K["stalk_color"]) * (1 + .35 * line + .25 * mid)[..., None]
    put(3, C, .0004 * line, .75 + .1 * mid, .02)
    put(7, mix(C * 1.3, (.13, .10, .075), .75 + 0 * u), .0006 * line, .85 + 0 * u, .02)
    save(C_, "nightpod_leaf_color.png", A_), save(N_, "nightpod_leaf_normal.jpg"), save(O_, "nightpod_leaf_orm.jpg")


def spread(q):
    """Cords that fork and turn away from each other. On a wall: x and z. Returns each as its points with the time at which each was made."""
    rng, made = np.random.default_rng(q["seed"]), []
    h, W, H = .018, q["wide"], q["high"]
    near = np.zeros((int(W / GRID) + 40, int(H / GRID) + 40), int) - 1
    at = lambda p: (int((p[0] + W / 2) / GRID) + 18, int(p[1] / GRID) + 18)     # noqa: E731
    tips = [(np.array((W * (.72 * ((i + .5) / q["starts"] - .5)), .0)), math.pi / 2 + rng.normal() * .5, [], 0, .0) for i in range(q["starts"])] if q["plate"] else \
           [(np.array((0., H / 2)) + rng.normal(size=2) * .02, i / q["starts"] * 6.28, [], 0, 0.) for i in range(q["starts"])]
    serial, again = len(tips), 0
    tips = [[p, a, [(*p, t)], n, i] for i, (p, a, _, n, t) in enumerate(tips)]
    for turn in range(400):
        grown = []
        for p, a, pts, n, me in tips:
            best = None
            for da in (0, .18, -.18, .4, -.4, .8, -.8):
                b = a + da + rng.normal() * .10
                f = p + h * np.array((math.cos(b), math.sin(b)))
                f2 = p + 2.6 * h * np.array((math.cos(b), math.sin(b)))
                edge = (f2[0] / (W / 2)) ** 2 + (((f2[1] - H * .42) / (H * .58)) ** 2 if q["plate"] else ((f2[1] - H / 2) / (H / 2)) ** 2)
                if edge > 1 + .12 * math.sin(f2[0] * 9 + f2[1] * 7) or f2[1] < .0:
                    continue
                c = near[at(f2)]
                if c not in (-1, me):
                    continue
                best = b, f
                break
            if best is None:
                made.append(pts)
                continue
            a, p = best
            near[at(p)] = me
            pts.append((*p, turn))
            n += 1
            if n > 7 and rng.random() < .13:                           # it forks
                serial += 1
                made.append(pts)
                grown += [[p, a + .45, [(*p, turn)], 0, me], [p, a - .45, [(*p, turn)], 0, serial]]
            else:
                grown.append([p, a, pts, n, me])
        tips = grown
        if not tips and again < 260:                                   # where a bare place is left beside a cord, a sleeping bud wakes
            old = [p for c in made for p in c[3::3]]
            for i in rng.permutation(len(old))[:60]:
                again += 1
                p, b = np.array(old[i][:2]), rng.uniform(0, 6.28)
                serial += 1
                if all(near[at(p + m * h * np.array((math.cos(b), math.sin(b))))] in (-1, near[at(p)]) for m in (1, 2, 3, 4, 5)):
                    tips.append([p, b, [(*p, turn)], 0, near[at(p)]])
        if not tips:
            break
    return [np.array(p) for p in made + [t[2] for t in tips] if len(p) > 2]


NET = {}


def net(rows):
    """A surface whose rows have more and more corners, so that its rim is round and its hinge is cheap. Returns corner (u, row) and triangles."""
    if rows not in NET:
        at, F, n = [], [], 0
        for k, m in enumerate(rows):
            at += [(-math.cos(math.pi * i / (m - 1)), k) for i in range(m)]
            if k:
                b = rows[k - 1]
                if m == b:
                    F += [t for i in range(m - 1) for t in ((n - b + i, n + i, n + i + 1), (n - b + i, n + i + 1, n - b + i + 1))]
                else:                                                  # two edges outside for each one inside
                    F += [t for i in range(b - 1) for t in ((n - b + i, n + 2 * i, n + 2 * i + 1), (n - b + i, n + 2 * i + 1, n - b + i + 1), (n - b + i + 1, n + 2 * i + 1, n + 2 * i + 2))]
            n += m
        NET[rows] = np.array([a[0] for a in at]), np.array([a[1] for a in at]), np.array(F)
    return NET[rows]


def half(size, a, seed):
    """One half of a pod as a function of u along the hinge, -1 to 1, and t from the hinge to the lip. a: 0 shut, 1 folded back. Its length from hinge to lip never changes: only its curve does."""
    T = np.linspace(0, 1, 41)
    turn = math.pi * (1 - a) + 1.15 * a
    way = .12 * a + turn * T - 1.5 * a * np.clip((T - .72) / .28, 0, 1) ** 2         # the lip rolls outward
    X, Z = (np.r_[0, np.cumsum((f(way)[1:] + f(way)[:-1]) / 2)] / 40 for f in (np.cos, np.sin))
    X = X - X[-1] * T * (a < .02)

    def at(u, t):
        L = math.pi * .30 * size * (np.clip(1 - u * u, 0, 1) ** .56) * (1 + .10 * u)
        L = L * (1 + a * .05 * np.sin(u * 5 + seed) * t)                # no lip is cut with a compass
        x, z = np.interp(t, T, X) * L, np.interp(t, T, Z) * L
        return np.stack([u * size * .62, x, z + a * .07 * size * u * u + a * .035 * size * np.sin(u * 4 + seed * 2) * t ** 3], -1)
    return at


def pod(w, foot, along, out, size, opened, cells_, tint, wind, far, dry, uneven=0.):
    """Two curved halves on one hinge, which lies on the cord. opened: 0 shut, 1 folded back; uneven: how much further one half goes."""
    side = np.cross(out, along)
    small = size < .0455
    shut, flat = opened < .5, far and opened > .6
    if far:
        skins = (((3, 5, 5), (0, .5, 1)),) * 2
    elif small:
        skins = ((3, 5, 9), (0, .45, 1)) if shut else ((5, 5, 9), (.4, .7, 1)), ((3, 5, 9, 9), (0, .35, .74, 1))
    else:
        skins = ((5, 9, 9), (0, .45, 1)) if shut else ((9, 9, 17), (.4, .7, 1)), (      # the outer skin of an open half starts where it can be seen
           (5, 9, 9, 9, 17), (0, .25, .5, .78, 1))
    for s in (-1, 1):
        a = float(np.clip(opened * (1 + s * uneven), 0, 1.12)) if opened > .02 else 0.
        f = half(size, a, foot[0] * 90 + s)
        M = np.stack([along, s * side, out])
        for cell, d, (rows, ts) in zip(cells_, (-1, 1), skins):        # the outer skin, and the inner one where it can be seen
            if d > 0 and a <= 0 or d < 0 and flat:
                continue
            u, k, F = net(rows)
            t = np.array(ts)[k]
            uc, tc, e = u.clip(-.96, .96), t.clip(.02, .98), .01
            du, dt = f(uc + e, tc) - f(uc - e, tc), f(uc, tc + e) - f(uc, tc - e)
            P, N = f(u, t), norm(np.cross(du, dt) + 1e-15)             # looks into the pod
            fat = .045 * size * (d < 0 and a > 0) * np.sin(math.pi * t) * np.minimum(1, (1 - np.abs(u)) * 4)      # flesh between the skins, none at the lip
            P, N = (P - N * fat[:, None]) @ M + foot, N @ M
            if ((np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])) * N[F[:, 0]]).sum() * d < 0:
                F = F[:, ::-1]
            U = np.stack([(cell % 4 + .04 + .92 * (u + 1) / 2) / 4, (cell // 4 + 1 - .03 - .94 * t) / 2], -1)
            C = np.ones((len(u), 4))
            C[:, :3] = np.clip(tint * (np.interp(t, [0, .5, 1], [.60, .9, 1]) if d > 0 else np.ones(len(t)))[:, None], 0, 1)
            W = np.tile(wind, (len(u), 1))
            W[:, 3] = .25 * t
            w.add(P, d * N, U, C, W, F)
    if opened > .5 and not far:                                        # the threads
        for a in (.2, 1.77, 3.34, 4.91):                               # each leans outward, so that one always looks at its front
            q = along * math.cos(a) + side * math.sin(a)
            lean = norm(np.cross(q, out) * .75 + out)
            h, b = size * (.62 if not dry else .4), size * .38
            V = np.array([foot - q * b, foot + q * b, foot + q * b + lean * h, foot - q * b + lean * h]) + out * .002
            c = cells_[2]
            U = np.array([(.01, .99), (.99, .99), (.99, .02), (.01, .02)]) + (c % 4, c // 4)
            Wd = np.tile(wind, (4, 1))
            Wd[2:, 3] = 1
            F = np.array([(0, 1, 2), (0, 2, 3)])
            F = F if np.dot(np.cross(V[1] - V[0], V[2] - V[0]), out) > 0 else F[:, ::-1]
            w.add(V, np.tile(out, (4, 1)), U / (4, 2), np.ones((4, 4)), Wd, F)


def smooth(P, r, off):
    """A cord through its points as a round curve, with points only where it bends."""
    for _ in range(3):                                                 # cuts each corner
        q = np.empty((2 * len(P), 3))
        q[0], q[-1], q[1:-1:2], q[2:-1:2] = P[0], P[-1], .75 * P[:-1] + .25 * P[1:], .25 * P[:-1] + .75 * P[1:]
        P, r = q, np.interp(np.linspace(0, 1, len(q)), np.linspace(0, 1, len(r)), r)
    keep, todo = {0, len(P) - 1}, [(0, len(P) - 1)]
    while todo:
        a, b = todo.pop()
        if b - a < 2:
            continue
        d = P[b] - P[a]
        t = np.clip(((P[a:b] - P[a]) @ d) / max(d @ d, 1e-12), 0, 1)
        l = np.linalg.norm(P[a:b] - P[a] - t[:, None] * d, axis=1)
        if l.max() > off:
            m = a + int(l.argmax())
            keep.add(m)
            todo += [(a, m), (m, b)]
    i = sorted(keep)
    return P[i], r[i]


def beyond(x, z):
    """How far a place is from the line of the plate: below 0 behind it."""
    return np.maximum(np.abs(x - PLATE[0]) - PLATE[2] / 2, np.abs(z - PLATE[1]) - PLATE[3] / 2)


def press(w, first, foot):
    """What would have grown into the plate lies flat against its edge."""
    for V in w.V[first:]:
        d = np.stack([PLATE[2] / 2 - np.abs(V[:, 0] - PLATE[0]), PLATE[3] / 2 - np.abs(V[:, 2] - PLATE[1])], 1)
        k = (d > 0).all(1)
        out = np.array((abs(foot[0] - PLATE[0]) - PLATE[2] / 2, abs(foot[2] - PLATE[1]) - PLATE[3] / 2))
        j = np.where(out.min() > 0, d.argmin(1), out.argmax())         # toward the side on which the pod stands
        for i, a in ((0, 0), (1, 2)):
            m = k & (j == i)
            V[m, a] = PLATE[i] + np.sign(foot[a] - PLATE[i]) * PLATE[2 + i] / 2


def grow(name, state, far):
    q, w = SHAPES[name], Wood()
    rng, luck = np.random.default_rng(q["seed"] + 5), np.random.default_rng(q["seed"] + 6)
    cords, out, dry = spread(q), np.array((0, -1., 0)), state == "dead"
    last = max(c[-1, 2] for c in cords)
    taken, places, rim = np.zeros((0, 3)), [], []
    if q["plate"]:                                                     # along the plate one pod stands beside another
        x, z, a, b = PLATE
        for cx, cz, dx, dz, l in ((x, z - b / 2, 1, 0, a), (x, z + b / 2, 1, 0, a), (x - a / 2, z, 0, 1, b), (x + a / 2, z, 0, 1, b)):
            n = round(l / .042)
            for i in range(n):
                size = .034 + .034 * luck.random() ** 1.4
                s = ((i + .5) / n - .5) * l + .008 * luck.normal()
                away = np.array((0, np.sign(cz - z)) if dx else (np.sign(cx - x), 0)) * size * (.06 + .50 * luck.random())
                rim.append((cx + dx * s + away[0], cz + dz * s + away[1], size))
        taken = np.array(rim)
    for n, c in enumerate(cords):
        young, L = c[:, 2] / last, len(c)
        P = np.stack([c[:, 0], np.zeros(L), c[:, 1]], 1)
        for _ in range(7):
            P[1:-1] = (P[:-2] + 2 * P[1:-1] + P[2:]) / 4
        r = .0036 - .0022 * young
        P[:, 1] = -.7 * r - .0012 * np.abs(np.sin(np.arange(L) * 1.3 + n))
        wind = np.array((0, .02, rng.random(), 0))
        line, thick = smooth(P, r, .0060 if far else .0011)
        for end in (0, 1):                                             # a cord that does not fork goes on into a growing tip
            q0, q1 = (P[0], P[1]) if end == 0 else (P[-1], P[-2])
            if sum(np.hypot(*(o[m, :2] - c[-end, :2])) < 1e-6 for o in cords for m in (0, -1)) > 1:
                continue
            d = norm(q0 - q1)
            d = norm(np.array((d[0], 0, d[2])))
            turn = norm(np.cross(out, d)) * (1 if (n + end) % 2 else -1)
            k = np.array([.35, .7, 1.])[:, None] * .034
            tip = q0 + d * k + turn * k ** 2 * 9
            rr = r[-end] * np.array([.80, .58, .34])
            line, thick = (np.r_[line, tip], np.r_[thick, rr]) if end else (np.r_[tip[::-1], line], np.r_[rr[::-1], thick])
            if not dry:                                                # a bud, still wrapped
                b = norm(tip[2] - tip[1])
                pod(w, tip[2] + b * .0075, b, out, .016, 0., (0, 1, 2), np.ones(3) * .95, wind, far, dry)
        tube(w, line, thick, dry, np.ones(3) * .95, np.tile(wind, (len(line), 1)), 3 if far else 4)
        for j in range(2, L, 2 if L < 9 else 3):
            e, z = rng.normal(size=4), luck.random(4)
            d = norm(P[min(L - 1, j + 1)] - P[j - 1])
            s = 1 if j % 2 else -1
            y = np.cross(out, d) * s
            along = norm(d * .55 + y * (.9 + .3 * e[0]) + .15 * e[1] * d)
            size = (.052 - .024 * young[j]) * (1 + .22 * np.clip(e[2], -1.6, 1.6)) 
            o = norm(out + .22 * e[3] * d + .16 * e[1] * y)
            foot = P[j] + y * (.0015 + size * .50) + (0, 0, 0)
            hidden = q["plate"] and beyond(foot[0], foot[2]) < 0
            size = min(size, .034) if hidden else size
            if len(taken) and (np.hypot(taken[:, 0] - foot[0], taken[:, 1] - foot[2]) < (.50 if hidden else .61) * (taken[:, 2] + size)).any():
                continue                                               # no pod grows on top of another
            taken = np.r_[taken, [(foot[0], foot[2], size)]]
            foot[1] = -.0085 - .0012 * (j % 4)                         # above the cords; shells that overlap lie at different heights
            places.append((foot, along, o, size, z, young[j], wind[2] + .01 * j))
    if q["plate"]:                                                     # the gaps around it have closed, each pod on a short shoot of its own
        old = np.concatenate([np.c_[c[:, :2], c[:, 2] / last] for c in cords])
        x, z = luck.uniform(-PLATE[2] / 2 - .30, PLATE[2] / 2 + .30, 9000), luck.uniform(PLATE[1] - PLATE[3] / 2 - .30, PLATE[1] + PLATE[3] / 2 + .30, 9000)
        b = beyond(x, z)
        more = [(*p, True) for p in rim] + [(x[i], z[i], (.036 + .014 * luck.random()) if b[i] > 0 else .026 + .008 * luck.random(), False) for i in range(9000) if b[i] < -.016 or .008 < b[i] < .26 * luck.random() ** .6]
        for n, (x, z, size, edge) in enumerate(more):
            d = np.hypot(old[:, 0] - x, old[:, 1] - z)
            k = int(d.argmin())
            if d[k] > .07 or not edge and (np.hypot(taken[:, 0] - x, taken[:, 1] - z) < (.55 if beyond(x, z) > 0 else .50) * (taken[:, 2] + size)).any():
                continue
            if not edge:
                taken = np.r_[taken, [(x, z, size)]]
            e, a = luck.normal(size=3), luck.uniform(0, 6.28)
            foot = np.array((x, -.0092 - .0013 * (n % 5), z))
            along = np.array((math.cos(a), 0, math.sin(a)))
            o = norm(out + np.array((.16 * e[0], 0, .16 * e[1])))
            s = np.array((old[k, 0], -.0015, old[k, 1]))
            if d[k] > .012:
                t = np.linspace(0, 1, 2 if far else 4)[:, None]
                tube(w, s + (foot + (0, .006, 0) - s) * t + np.array((e[0], 0, e[1])) * .004 * np.sin(math.pi * t), .0016 - .0005 * t[:, 0], dry, np.ones(3) * .95, np.tile((0, .02, .5, 0), (len(t), 1)), 3)
            places.append((foot, along, o, size, luck.random(4), old[k, 2] * .9, .01 * n))
    for foot, along, o, size, z, age, phase in places:
            if state == "dead" and z[0] < .40 or state == "thirsty" and z[0] < .12:
                continue
            size *= .75 if dry else 1
            opened = {"fresh": (.74 + .34 * z[1]) * (1 - .75 * (z[2] < .04)) * (.55 if age > .93 else 1), "shut": .0, "thirsty": .22 * (z[1] < .4), "dead": .75 * (z[1] < .6)}[state]
            if q["plate"] and state == "fresh" and beyond(foot[0], foot[2]) < 0:
                opened = 0                                             # grown since the plate was taken down, and too young to open
            tint = np.ones(3) * (.80 + .20 * z[3]) * ((1, .92, .84) if state == "thirsty" else (1, 1, 1))
            first = len(w.V)
            pod(w, foot, along, o, size, max(0., opened), (4, 5, 6) if dry else (0, 1, 2), tint, np.array((0, .03, phase % 1, 0)), far, dry, .30 * (z[3] - .5))
            if q["plate"] and opened > .1 and -.01 < beyond(foot[0], foot[2]) < size:
                press(w, first, foot)
    a = clean(*w.all())
    a[0][:, 1] = np.minimum(a[0][:, 1], -.0006)
    return a


def write():
    os.makedirs(os.path.join(HERE, "nightpod"), exist_ok=True)
    for far in (False, True):
        g = Glb()
        g.j["materials"] = [leaf_material(g, "nightpod")]
        g.j["extensionsUsed"] = ["KHR_materials_specular", "KHR_materials_diffuse_transmission"]
        nodes = g.j["nodes"]
        nodes.append(dict(name="Nightpod", children=[]))
        for i, name in enumerate(SHAPES):
            for y, state in enumerate(STATES):
                a = grow(name, state, far)
                nodes[0]["children"].append(len(nodes))
                nodes.append(dict(name=f"{name}_{state}", translation=[round(i * 2.4, 2), 0, round(y * .8, 2)], children=[len(nodes) + 1], extras=dict(kind="nightpod", state=state)))
                nodes.append(dict(name=f"{name}_{state}_Leaves", mesh=g.mesh(f"{name}_{state}_Leaves", *a, 0)))
                print(f"{name}_{state}: {len(a[5])} triangles, size {np.ptp(a[0], 0).round(3)}")
        g.write(os.path.join(HERE, "nightpod", "nightpod_LOD1.glb" if far else "nightpod.glb"))


if __name__ == "__main__":
    paint()
    write()
