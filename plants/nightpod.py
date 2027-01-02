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
        vein = np.abs(fbm(u, v * .25, 34, 3, 3, 3120 + cell))
        C = flat((.600, .585, .500) if not dry else (.330, .265, .185)) * (1 + .10 * big + .06 * fine)[..., None]
        C = mix(C, (.330, .300, .330) if not dry else (.16, .12, .09), .55 * step(.09, .0, vein) * step(1., .3, v) + .25 * step(.30, .0, v))
        C = mix(C, (.300, .130, .150) if not dry else (.14, .09, .06), .75 * step(.07, .0, lip - v))
        put(cell, C, .00012 * step(.12, 0, vein) + .00004 * fine, .42 + .25 * dry + .06 * mid, .03, (v < lip).astype(np.float32))
    for cell, dry in ((2, 0), (6, 1)):                                 # threads that catch dew, each with a drop at its end
        rng, A, C = np.random.default_rng(7), np.zeros_like(u), flat((.640, .600, .420) if not dry else (.24, .18, .11))
        for _ in range(7):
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


def pod(w, foot, along, out, size, opened, cells_, tint, wind, far, dry):
    """Two shells on one hinge, which lies on the cord. opened: how far each shell turns outward, in radians."""
    side = np.cross(out, along)
    nu, nv = (4, 2 if opened > .6 else 3) if far else (9, 3) if opened > .6 else (8, 4)
    u, t = np.sin(np.linspace(-1, 1, nu) * math.pi / 2), np.linspace(0, 1, nv)
    R = .34 * size * (1 - np.abs(u) ** 2.1) ** .62 * (1 + .14 * u) * (1 + .07 * np.sin(u * 9 + size * 3000)) + .0002
    for s in (-1, 1):
        th = t[:, None] * math.pi * (.985 - .30 * min(1, opened))
        x, z = R * np.sin(th) * .92, R * (1 - np.cos(th)) * .86
        c, d = math.cos(opened), math.sin(opened)
        x, z = x * c + z * d, z * c - x * d * .35
        z = np.maximum(z, .0006 + .0016 * t[:, None])
        V = foot + np.broadcast_to(u * size * .62, x.shape)[..., None] * along + (s * x)[..., None] * side + (z + .0016)[..., None] * out
        du, dv = np.gradient(V, axis=1), np.gradient(V, axis=0)
        N = norm(np.cross(dv, du) + 1e-12)
        mid = foot + out * R.max() * (.9 if opened < .3 else 2.2)      # the inside looks here
        if ((mid - V) * N).sum() > 0:
            N = -N
        i = (np.arange(nv - 1)[:, None] * nu + np.arange(nu - 1)).reshape(-1)
        F = np.r_[np.stack([i, i + 1, i + nu + 1], 1), np.stack([i, i + nu + 1, i + nu], 1)]
        P = V.reshape(-1, 3)
        if (np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]]) * N.reshape(-1, 3)[F[:, 0]]).sum() < 0:
            F = F[:, ::-1]
        sides = ((cells_[0], 1, 0.), (cells_[1], -1, .0007)) if .15 < opened < .6 else ((cells_[1], -1, 0.),) if opened > .15 else ((cells_[0], 1, 0.),)
        for cell, k, inside in sides:
            U = np.stack(np.broadcast_arrays((cell % 4 + .04 + .92 * (u + 1) / 2) / 4, (cell // 4 + 1 - .03 - .94 * t[:, None]) / 2), -1)
            col = np.ones((nu * nv, 4))
            col[:, :3] = np.clip(tint * (1 if k > 0 else 1.) * np.broadcast_to((.55 + .45 * t[:, None]) if k < 0 else 1., x.shape).reshape(-1)[:, None], 0, 1)
            Wd = np.tile(wind, (nu * nv, 1))
            Wd[:, 3] = np.broadcast_to(.25 * t[:, None], x.shape).reshape(-1)
            w.add(P - N.reshape(-1, 3) * inside, k * N.reshape(-1, 3), U.reshape(-1, 2), col, Wd, F if k > 0 else F[:, ::-1])
    if opened > .5 and not far:                                        # the threads
        for a in (.2, 1.77, 3.34, 4.91):                               # each leans outward, so that one always looks at its front
            q = along * math.cos(a) + side * math.sin(a)
            lean = norm(np.cross(q, out) * .75 + out)
            h, b = size * (.80 if not dry else .5), size * .50
            V = np.array([foot - q * b, foot + q * b, foot + q * b + lean * h, foot - q * b + lean * h]) + out * .002
            c = cells_[2]
            U = np.array([(.01, .99), (.99, .99), (.99, .02), (.01, .02)]) + (c % 4, c // 4)
            Wd = np.tile(wind, (4, 1))
            Wd[2:, 3] = 1
            F = np.array([(0, 1, 2), (0, 2, 3)])
            F = F if np.dot(np.cross(V[1] - V[0], V[2] - V[0]), out) > 0 else F[:, ::-1]
            w.add(V, np.tile(out, (4, 1)), U / (4, 2), np.ones((4, 4)), Wd, F)


def grow(name, state, far):
    q, w = SHAPES[name], Wood()
    rng, luck = np.random.default_rng(q["seed"] + 5), np.random.default_rng(q["seed"] + 6)
    cords, out, dry = spread(q), np.array((0, -1., 0)), state == "dead"
    last = max(c[-1, 2] for c in cords)
    taken = np.zeros((0, 3))
    for n, c in enumerate(cords):
        young, L = c[:, 2] / last, len(c)
        P = np.stack([c[:, 0], np.zeros(L), c[:, 1]], 1)
        for _ in range(4):
            P[1:-1] = (P[:-2] + 2 * P[1:-1] + P[2:]) / 4
        r = .0036 - .0022 * young
        P[:, 1] = -.7 * r - .0012 * np.abs(np.sin(np.arange(L) * 1.3 + n))
        i = np.unique(np.r_[np.arange(0, L, 5 if far else 2), L - 1])
        wind = np.array((0, .02, rng.random(), 0))
        tube(w, P[i], r[i], dry, np.ones(3) * .95, np.tile(wind, (len(i), 1)), 3 if far else 5)
        for j in range(2, L, 2 if L < 9 else 3):
            e, z = rng.normal(size=4), luck.random(4)
            d = norm(P[min(L - 1, j + 1)] - P[j - 1])
            s = 1 if j % 2 else -1
            y = np.cross(out, d) * s
            along = norm(d * .55 + y * (.9 + .3 * e[0]) + .15 * e[1] * d)
            size = (.052 - .024 * young[j]) * (1 + .22 * np.clip(e[2], -1.6, 1.6)) 
            o = norm(out + .22 * e[3] * d + .16 * e[1] * y)
            foot = P[j] + y * (.0015 + size * .50) + (0, 0, 0)
            if len(taken) and (np.hypot(taken[:, 0] - foot[0], taken[:, 1] - foot[2]) < .36 * (taken[:, 2] + size)).any():
                continue                                               # no pod grows on top of another
            taken = np.r_[taken, [(foot[0], foot[2], size)]]
            foot[1] = -.0085 - .0012 * (j % 4)                         # above the cords; shells that overlap lie at different heights
            if state == "dead" and z[0] < .40 or state == "thirsty" and z[0] < .12:
                continue
            size *= .75 if dry else 1
            opened = {"fresh": 1.02 + .45 * (z[1] - .5) - .95 * (z[2] < .07) - .5 * (young[j] > .93), "shut": .0, "thirsty": .28 * (z[1] < .4), "dead": .9 * (z[1] < .6)}[state]
            if q["plate"] and state == "fresh" and abs(foot[0] - PLATE[0]) < PLATE[2] / 2 and abs(foot[2] - PLATE[1]) < PLATE[3] / 2:
                opened = 0                                             # grown since the plate was taken down, and too young to open
            tint = np.ones(3) * (.80 + .20 * z[3]) * ((1, .92, .84) if state == "thirsty" else (1, 1, 1))
            pod(w, foot, along, o, size, max(0., opened), (4, 5, 6) if dry else (0, 1, 2), tint, np.array((0, .03, (wind[2] + .01 * j) % 1, 0)), far, dry)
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
