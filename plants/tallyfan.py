"""The plant that the Oshene keep in rows, on both sides of a wall.  python tallyfan.py

It comes from a world with little weight, still air and evenings that last: a thin jointed stalk on stilts, and upright fans that face the low light.
A fan grows at its rim, one band after another, and never changes a band that it has made. A dry day leaves a narrow dark one, on every fan that was growing then.
So two rows that were raised alike look alike, and `tallyfan_row_b` shows that somebody missed a day.
Without water a fan folds up, pleat by pleat.
"""
import math
import os

import numpy as np

import kinds
from mesh import Glb, Wood, clean, leaf_material, norm
from paint import HERE, fbm, mix, normal, save, srgb, step

K = kinds.KINDS["tallyfan"]
PX, S, OPEN, PLEATS = 512, 2, math.radians(104), 13                     # a cell of the sheet; half of what an open fan spans; folds in a fan
ROWS = {"tallyfan_row_a": None, "tallyfan_row_b": .62}                 # the dry day, as a part of the oldest plant's life
AT = [(-.36, 1.0), (-.18, .80), (0, .61), (.18, .42), (.36, .24)]      # place in the row, and age


def paint():
    w = PX * S
    y, x = np.mgrid[0:w, 0:w].astype(np.float32)
    u, v = (x + .5) / w * 2 - 1, 1 - (y + .5) / w * 2                  # the fan's foot is in the middle
    r, a = np.hypot(u, v) / .94, np.arctan2(u, v)
    an = (a / (2 * math.pi)) % 1
    f1, f2, f3 = fbm(an, r.clip(0, .999), 14, 3, 3, 3000), fbm((x / w) % 1, (y / w) % 1, 9, 9, 4, 3001), fbm((x / w) % 1, (y / w) % 1, 60, 60, 3, 3002)
    k = a / OPEN * PLEATS
    ridge, edge = .5 + .5 * np.cos(k * 2 * math.pi), np.abs(a) / OPEN
    fork = lambda n: .5 + .5 * np.cos(k * 2 * math.pi * n + 2.5 * f1 + 2 * f2)     # noqa: E731     # veins that fork on their way out
    hair = mix(mix(fork(2)[..., None], fork(4)[..., None], step(.28, .40, r + .06 * f2)), fork(8)[..., None], step(.58, .72, r + .06 * f2))[..., 0]
    fine = fbm(0 * r, (r + .030 * f1 + .020 * f2 + .012 * np.cos(k * 2 * math.pi)).clip(0, .999), 1, 46, 3, 3004) * 1.6 * step(.1, .4, r)             # the bands of single days
    sheet = {n: [np.zeros((2 * PX, 4 * PX, 3), np.float32), None][0] for n in ("c", "n", "o")}
    alpha = np.ones((2 * PX, 4 * PX), np.float32)
    less = lambda z: z.reshape(PX, S, PX, S, *z.shape[2:]).mean((1, 3))     # noqa: E731
    rng = np.random.default_rng(5)
    for cell, (old, dry, torn) in {0: (.2, 0, 0), 1: (.5, 0, 2), 2: (1, .25, 5), 4: (.8, 1, 3), 5: (1, 1, 8), 6: (0, 0, 0)}.items():
        rim = .945 + .014 * np.cos(k * 2 * math.pi) + .022 * f1
        gap = np.full_like(r, 9.)
        for _ in range(torn):                                          # tears run along the folds, from the rim inward
            at, deep = (rng.integers(-PLEATS + 1, PLEATS) + .5) / PLEATS * OPEN, rng.uniform(.06, .22) * (1 + dry)
            gap = np.minimum(gap, np.abs(a - at - .03 * f2) / (.055 * np.clip((r - 1 + deep) / deep, 1e-3, 1)))
            rim = np.where(np.abs(a - at - .09) < .11, rim - deep * rng.uniform(.0, .55), rim)
        on = (r < rim) & (edge < .99 - .10 * (1 - np.clip(r, 0, 1)) ** 2 - .30 * np.clip((r - .60) / .40, 0, 1) ** 2.2 + .025 * f1) & (gap > 1) & (r > .03)
        C = mix(np.float32(K["young_color"]) * np.ones((w, w, 3), np.float32), np.float32(K["leaf_color"]), step(.15, .85, r + .12 * f2)[..., None][..., 0])
        C = C * (1 + .13 * fine + .34 * f2 + .14 * f3 - .26 * (step(.72, .98, hair) - .3) + .16 * (ridge - .5))[..., None]
        C = mix(C, np.float32(K["rib_color"]), .55 * step(.80, 1, ridge) * step(1.0, .2, r))
        C = mix(C, np.float32((.30, .255, .185)) * (1 + .3 * f2 + .15 * fine)[..., None], np.clip(.85 * dry + .45 * old * step(.55, 1.0, r + .25 * f2), 0, 1))
        C = mix(C, np.float32((.090, .060, .038)), (.25 + .5 * dry) * step(.35, .75, f2 + .3 * old) + .5 * step(.03, .0, rim - r))
        H = .0016 * ridge * r + .00022 * hair * step(.1, .5, r) + .00010 * fine + .00008 * f3
        at = np.s_[cell // 4 * PX:(cell // 4 + 1) * PX, cell % 4 * PX:(cell % 4 + 1) * PX]
        from scipy.ndimage import distance_transform_edt
        ins = tuple(distance_transform_edt(~on, return_distances=False, return_indices=True))
        sheet["c"][at], alpha[at] = srgb(less(C[ins])), less(on.astype(np.float32))
        sheet["n"][at] = normal(less(H), .15 / PX) * .5 + .5
        sheet["o"][at] = np.dstack([less(.55 + .45 * ridge), np.clip(less(.50 + .25 * dry + .12 * f2), .2, 1), np.zeros((PX, PX))])
    for cell in (3, 7):                                                # stalks: green ones, and dry ones
        dry = cell == 7
        p, q = (x + .5) / w, 1 - (y + .5) / w
        line = fbm(p, q, 40, 3, 3, 3010 + cell)
        C = np.float32((.30, .24, .16) if dry else K["stalk_color"]) * (1 + .28 * line + .2 * f2)[..., None]
        C = mix(C, np.float32((.10, .055, .045)), .6 * step(.45, .7, f3 + .6 * f2))
        at = np.s_[cell // 4 * PX:(cell // 4 + 1) * PX, 3 * PX:]
        sheet["c"][at], sheet["n"][at] = srgb(less(C)), normal(less(.00035 * line), .03 / PX) * .5 + .5
        sheet["o"][at] = np.dstack([np.ones((PX, PX)), np.clip(less(.46 + .1 * line + .2 * dry), .2, 1), np.zeros((PX, PX))])
    save(sheet["c"], "tallyfan_leaf_color.png", alpha), save(sheet["n"], "tallyfan_leaf_normal.jpg"), save(sheet["o"], "tallyfan_leaf_orm.jpg")
    w, h = 1024, 256                                                   # raked sand in a tray of .92 x .23 m: lines along it that part round each plant
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    X, Y = ((x + .5) / w - .5) * LONG, (.5 - (y + .5) / h) * LONG / 4
    n1, n2 = fbm(x / w, y / h, 260, 65, 2, 3020), fbm(x / w, y / h, 8, 2, 3, 3021)
    d = Y + .0006 * n2
    for px, _ in AT:
        D = np.hypot(X - px, Y)
        d = np.where(D < .047, D, d)
    H = .0017 * np.cos(d / .0105 * 2 * math.pi) * step(.008, .016, np.min([np.hypot(X - px, Y) for px, _ in AT], 0)) + .00025 * n1
    C = np.float32((.400, .375, .335)) * (1 + .09 * n1 + .05 * n2 + 90 * H)[..., None]
    save(srgb(C), "tallyfan_sand_color.jpg"), save(normal(H, LONG / w) * .5 + .5, "tallyfan_sand_normal.jpg")


LONG, DEEP, HIGH, SAND = .92, .20, .115, .094


def tube(w, P, R, dry, tint, W, sides=6):
    P, R = np.asarray(P, float), np.asarray(R, float)
    D = norm(np.gradient(P, axis=0))
    a = np.cross(D[0], (.3, 1, .2))
    A = [a / np.linalg.norm(a)]
    for d in D[1:]:
        b = A[-1] - d * (d @ A[-1])
        A.append(b / np.linalg.norm(b))
    A = np.array(A)
    B, n, m = np.cross(D, A), len(P), sides + 1
    t = np.arange(m) / sides * 2 * math.pi
    N = np.cos(t)[None, :, None] * A[:, None] + np.sin(t)[None, :, None] * B[:, None]
    V = P[:, None] + N * R[:, None, None]
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    U = np.stack([np.broadcast_to((3.03 + .94 * np.arange(m) / sides) / 4, (n, m)), np.broadcast_to(((1 if dry else 0) + .98 - .96 * np.abs((s / .12) % 2 - 1))[:, None] / 2, (n, m))], -1)
    i = (np.arange(n - 1)[:, None] * m + np.arange(sides)).reshape(-1)
    w.add(V.reshape(-1, 3), N.reshape(-1, 3), U.reshape(-1, 2), np.broadcast_to(np.r_[np.clip(tint, 0, 1), 1], (n * m, 4)), np.repeat(W, m, 0), np.r_[np.stack([i, i + 1, i + m + 1], 1), np.stack([i, i + m + 1, i + m], 1)])


TURNED = {(True, 60): {(5, 1): (.55, .86), (8, -1): (-.50, 1.12)}, (True, 61): {(4, -1): (.45, 1.14)}}      # plant, joint and side: turned by, and larger by


def fan(w, foot, out, face, size, cell, opened, droop, tint, W, dark, far):
    """A fan: foot, the direction of its middle, where its face looks. opened: 1 flat, less as it folds. dark: where the band of the dry day is, 0 to 1, or None."""
    out = out / np.linalg.norm(out)
    side = np.cross(out, face)
    side /= np.linalg.norm(side)
    face = np.cross(side, out)
    rows = np.array([.03, .35, .68, 1.0] if far else [.03, .18, .36, .54, .72, .87, 1.0])
    tone = np.ones(len(rows))
    if dark is not None and .12 < dark < .97 and not far:
        rows = np.sort(np.r_[rows[np.abs(rows - dark) > .05], dark - .040, dark - .012, dark + .004, dark + .022].clip(.03, 1))
        tone = np.where((rows > dark - .015) & (rows < dark + .006), .34, 1.)
    m = PLEATS * (2 if not far else 1) + 1
    a = np.linspace(-1, 1, m)
    span = OPEN * opened
    rise = .55 * np.sqrt(max(0, 1 - opened)) * math.pi / PLEATS * (1 + .6 * (1 - opened))      # what a fold loses in width it gains in depth
    zig = (np.arange(m) % 2 * 2 - 1) * .5 if not far else np.zeros(m)
    lop = 1 + .10 * np.sin(a * 2.3 + size * 900) + .06 * np.sin(a * 5.1 + size * 2100)      # no fan grew evenly all round
    r = rows[:, None] * size * lop
    x, y = r * np.sin(a * span), r * np.cos(a * span)
    z = zig * r * (.030 + rise) - .30 * r * rows[:, None] * (1 - a ** 2 * .5) * (1 + droop) + .05 * r * a
    V = foot + x[..., None] * side + y[..., None] * out + z[..., None] * face
    V[..., 2] -= droop * .35 * r * rows[:, None]
    du, dv = np.gradient(V, axis=1), np.gradient(V, axis=0)
    N = norm(np.cross(dv, du))
    if (N.reshape(-1, 3) @ face).mean() < 0:
        N = -N
    U = np.stack([(cell % 4 + .5 + .47 * rows[:, None] * np.sin(a * OPEN)) / 4, (cell // 4 + .5 - .47 * rows[:, None] * np.cos(a * OPEN)) / 2], -1)
    C = np.ones((*V.shape[:2], 4))
    C[..., :3] = np.clip(tint * tone[:, None, None], 0, 1)
    Wd = np.broadcast_to(W, (*V.shape[:2], 4)).copy()
    Wd[..., 3] = rows[:, None]
    i = (np.arange(len(rows) - 1)[:, None] * m + np.arange(m - 1)).reshape(-1)
    F = np.r_[np.stack([i, i + 1, i + m + 1], 1), np.stack([i, i + m + 1, i + m], 1)]
    V, N = V.reshape(-1, 3), N.reshape(-1, 3)
    if ((np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])) * N[F[:, 0]]).sum() < 0:
        F = F[:, ::-1]
    w.add(V, N, U.reshape(-1, 2), C.reshape(-1, 4), Wd.reshape(-1, 4), F)


def grow(w, x0, age, seed, state, missed, far):
    """One plant. Time runs from 0, when the oldest was sown, to 1. missed: when it had no water for some days."""
    rng, luck = np.random.default_rng(seed), np.random.default_rng(seed + 50)
    sown, lost = 1 - age, 0. if missed is None else .035 * (missed > 1 - age)
    slack = {"fresh": 0., "thirsty": .55, "dead": 1.}[state]
    dry, phase = state == "dead", rng.random()
    joints = max(2, round(2 + 9.0 * (age - lost)))
    p, lean, P, R, feet = np.array((x0, 0, .030)), rng.normal(size=2) * .05, [], [], []
    face = np.array((0, -1., .34))
    for j in range(joints):
        part = min(1, (age * 11 - j) / 2.2)
        long = (.098 - .0035 * j) * rng.uniform(.88, 1.1) * max(.35, min(1, part))
        zig = .13 * (1 if j % 2 else -1)
        bow = slack * .055 * j * (1 if dry else .5)
        d = np.array((zig + lean[0] + bow * (1 if seed % 2 else -1), lean[1] - bow * .6, 1.))
        d /= np.linalg.norm(d)
        r = (.0036 - .00021 * j) * (.7 + .3 * age) * (1 - .25 * dry)
        for s, q in ((0, 1.55), (.05, 1.25), (.12, 1.0), (.55, .92), (.90, 1.0)):      # each joint ends in a collar
            P.append(p + d * long * s), R.append(r * q)
        feet.append((p.copy(), d, sown + j / 11.))
        p = p + d * long
    P.append(p), R.append(.0011)
    P = np.array(P)
    top = max(.3, .85)
    W = np.zeros((len(P), 4))
    W[:, 0], W[:, 2] = (P[:, 2] / top).clip(0, 1) ** 2, phase
    tube(w, P, R, dry, np.ones(3) * (.9 if not dry else .8), W, 4 if far else 7)
    for a in np.arange(5) / 5 * 2 * math.pi + phase * 6:               # stilts: sand holds nothing by itself
        o, h = np.array((math.cos(a), math.sin(a), 0)), .024 + .022 * luck.random()
        q = np.array([[x0, 0, h + .010], [x0, 0, h + .006], [x0, 0, h * .6], [x0, 0, -.004]]) + o * np.array([0, .007, .017, .024])[:, None] * (.5 + .7 * age)
        tube(w, q, [.0015, .0015, .0012, .0008], dry, np.ones(3) * .8, np.tile((0, 0, phase, 0), (4, 1)), 3 if far else 4)
    for j, (q, d, born) in enumerate(feet):
        old = (1 - born) / 1.0
        if old <= 0:
            continue
        if j == 0 and age > .5:                                        # the first pair has been shed: only its scars are left
            continue
        full = .068 * rng.uniform(.70, 1.10) * min(1, .25 + 2.3 * old) * (.80 + .10 * min(j, 3)) * (1 - .035 * max(0, j - 5)) * rng.uniform(.93, 1.05) * (1 - 1.5 * lost * (j > 2))
        for s in (-1, 1):
            e, r4 = rng.normal(size=3), luck.random(3)
            if dry and r4[0] < .22:
                continue
            up = .50 - .55 * old * (1 - .3 * j / 11) - .55 * slack * (.6 + .6 * r4[1]) + .17 * e[0]
            o = np.array((s * math.cos(up), -.22 + .10 * e[1], math.sin(up)))
            n = face + np.array((.38 * e[2] + .25 * s * slack, 0, .22 * e[1] - .25 * slack))
            opened = min(1, .30 + 4.0 * old) * rng.uniform(.70, 1.0) * (1 - slack * (.50 + .30 * r4[2])) * (1 if state != "fresh" else .97)
            stalk = .018 + .22 * full
            foot = q + np.array((0, -.004, 0)) + o * stalk - np.array((0, 0, .25 * stalk * slack))
            wind = np.array([(q[2] / top) ** 2, .12, (phase + j * .07 + .3 * (s > 0)) % 1, 0])
            tube(w, [q, q + o * stalk * .5 + (0, 0, .002), foot + o * full * .05], [.0017, .0012, .0010], dry, np.ones(3) * .9, np.tile(wind, (3, 1)), 3 if far else 5)
            when = None if missed is None or missed < born else (missed - born) / (1 - born)
            cell = (5 if r4[1] < .5 else 4) if dry else 6 if old < .14 else 2 if old > .80 else 1 if old > .45 and r4[1] < .5 else 0
            if (j, s) in TURNED.get((missed is not None, seed), ()):   # two beds are never quite the same
                roll, more = TURNED[True, seed][j, s]
                full, n = full * more, n + np.array((roll, 0, .3 * roll))
                o = o + np.array((0, 0, .5 * roll))
            tone = np.array((1., 1, 1)) * rng.uniform(.84, 1) * ((1, .88, .76) if state == "thirsty" else (1, 1, 1))
            fan(w, foot, o, n, full, cell, opened, slack * .8 + .12 * old, tone, wind, when if not dry else None, far)


def tray():
    """A plain trough of fired clay, with sand in it."""
    w, r, n = Wood(), .018, 5
    a = np.linspace(0, math.pi / 2, n)
    ring = np.concatenate([np.stack([sx * (LONG / 2 - r) + r * np.cos(a + q), sy * (DEEP / 2 - r) + r * np.sin(a + q)], 1) for sx, sy, q in ((1, 1, 0), (-1, 1, math.pi / 2), (-1, -1, math.pi), (1, -1, 1.5 * math.pi))])
    ring = np.r_[ring, ring[:1]]
    o = norm(np.c_[ring - np.clip(ring, [-LONG / 2 + r, -DEEP / 2 + r], [LONG / 2 - r, DEEP / 2 - r]), np.zeros(len(ring))])
    prof = [(-.012, 0), (-.0105, .0015), (-.0095, .004), (-.001, HIGH - .006), (0, HIGH - .002), (-.0018, HIGH), (-.0070, HIGH), (-.0090, HIGH - .0018), (-.0095, SAND - .004)]
    V = np.array([np.c_[ring + o[:, :2] * off, np.full(len(ring), z)] for off, z in prof])
    D = np.gradient(np.array(prof), axis=0)
    N = norm(np.array([o * d[1] - np.array((0, 0, 1)) * d[0] for d in D]))
    m = len(ring)
    i = (np.arange(len(prof) - 1)[:, None] * m + np.arange(m - 1)).reshape(-1)
    F = np.r_[np.stack([i, i + 1, i + m + 1], 1), np.stack([i, i + m + 1, i + m], 1)]
    q = m * len(prof)
    w.add(V.reshape(-1, 3), N.reshape(-1, 3), np.stack([V[..., 0] + V[..., 1], V[..., 2]], -1).reshape(-1, 2) * 4, np.ones((q, 4)), np.zeros((q, 4)), F)
    s, (nx, ny) = Wood(), (24, 6)
    X, Y = np.meshgrid(np.linspace(-1, 1, nx + 1) * (LONG / 2 - .0092), np.linspace(-1, 1, ny + 1) * (DEEP / 2 - .0092))
    h = .0025 * np.cos(X * 17) * np.cos(Y * 21)
    P = np.stack([X, Y, SAND + h * (1 - (Y / (DEEP / 2)) ** 2)], -1)
    i = (np.arange(ny)[:, None] * (nx + 1) + np.arange(nx)).reshape(-1)
    s.add(P.reshape(-1, 3), np.tile((0, 0, 1.), (P[..., 0].size, 1)), np.stack([X / LONG + .5, .5 - Y / (LONG / 4)], -1).reshape(-1, 2), np.ones((P[..., 0].size, 4)), np.zeros((P[..., 0].size, 4)), np.r_[np.stack([i, i + 1, i + nx + 2], 1), np.stack([i, i + nx + 2, i + nx + 1], 1)])
    return clean(*w.all()), clean(*s.all())


def write():
    for far in (False, True):
        g = Glb()
        tex = lambda n: dict(index=g.image(os.path.join(HERE, "textures", n)))     # noqa: E731, B023
        g.j["materials"] = [leaf_material(g, "tallyfan")]
        g.j["extensionsUsed"] = ["KHR_materials_specular", "KHR_materials_diffuse_transmission"]
        nodes = g.j["nodes"]
        nodes.append(dict(name="Tallyfan", children=[]))
        shapes = {n: [(x, a, 60 + i, m) for i, (x, a) in enumerate(AT)] for n, m in ROWS.items()} | {"tallyfan_single": [(0, .9, 71, None)]}
        for i, (name, row) in enumerate(shapes.items()):
            for y, state in enumerate(kinds.STATES):
                w = Wood()
                for x, a, seed, m in row:
                    grow(w, x, a, seed, state, m, far)
                a = clean(*w.all())
                nodes[0]["children"].append(len(nodes))
                nodes.append(dict(name=f"{name}_{state}", translation=[round(i * 1.2, 2), 0, round(y * .8, 2)], children=[len(nodes) + 1], extras=dict(kind="tallyfan", state=state)))
                nodes.append(dict(name=f"{name}_{state}_Leaves", mesh=g.mesh(f"{name}_{state}_Leaves", *a, 0)))
                print(f"{name}_{state}: {len(a[5])} triangles, size {np.ptp(a[0], 0).round(3)}, up to {a[0][:, 2].max():.2f}")
        if not far:
            g.j["materials"] += [dict(name="Tray", pbrMetallicRoughness=dict(baseColorFactor=[.235, .225, .215, 1], metallicFactor=0, roughnessFactor=.55)),
                                 dict(name="Sand", pbrMetallicRoughness=dict(baseColorTexture=tex("tallyfan_sand_color.jpg"), metallicFactor=0, roughnessFactor=.92), normalTexture=tex("tallyfan_sand_normal.jpg"))]
            nodes[0]["children"].append(len(nodes))
            b, s = tray()
            nodes.append(dict(name="tallyfan_tray", translation=[3.6, 0, 0], children=[len(nodes) + k for k in (1, 2, 3)]))
            nodes.append(dict(name="tallyfan_tray_Body", mesh=g.mesh("tallyfan_tray_Body", *b, 1)))
            nodes.append(dict(name="tallyfan_tray_Sand", mesh=g.mesh("tallyfan_tray_Sand", *s, 2)))
            nodes.append(dict(name="Soil_tallyfan_tray", translation=[0, SAND, 0]))
            print("tray", len(b[5]) + len(s[5]))
        os.makedirs(os.path.join(HERE, "tallyfan"), exist_ok=True)
        g.write(os.path.join(HERE, "tallyfan", "tallyfan_LOD1.glb" if far else "tallyfan.glb"))


if __name__ == "__main__":
    paint()
    write()
