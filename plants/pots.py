"""Pots and vases for the plants, in one file that shares one sheet of pictures.  python pots.py

Each is held for times without weight: a foot that clamps to its shelf, a net or a collar over the soil, a mouth of soft rubber that closes round the stems, or a closed glass.
Each has its origin under its foot. An empty node Soil_<name> says where the plant goes (for vases: the same place as the vase).
"""
import math
import os

import numpy as np

from mesh import Glb, Wood, clean, norm
from paint import HERE, cells, fbm, mix, normal, save, srgb, step

SIZE, S = 512, 2                                                       # a tile of the sheet; 4 x 2 tiles
TILES = ("glaze", "dark", "clay", "rubber", "metal", "soil", "net", "gel")
AT = {n: (i % 4, i // 4) for i, n in enumerate(TILES)}
# Each pot: its outline from the foot up, as radius, height and what it is made of from there on
PROFILES = {
    "pot_small": [(0, .0, "rubber"), (.066, .0, "rubber"), (.0675, .0015, "rubber"), (.0675, .009, "rubber"), (.0650, .0092, "glaze"), (.0670, .012, "glaze"), (.0830, .098, "glaze"), (.0895, .102, "glaze"), (.0915, .106, "glaze"), (.0915, .117, "glaze"), (.0895, .120, "glaze"), (.0865, .1195, "glaze"), (.0855, .116, "glaze"), (.0848, .108, "glaze")],
    "pot_violet": [(0, .0, "rubber"), (.040, .0, "rubber"), (.0415, .0015, "rubber"), (.0415, .007, "rubber"), (.0395, .0072, "clay"), (.0410, .010, "clay"), (.0500, .060, "clay"), (.0560, .062, "clay"), (.0572, .065, "clay"), (.0575, .078, "clay"), (.0560, .0805, "clay"), (.0535, .0800, "clay"), (.0525, .076, "clay"), (.0520, .070, "clay")],
    "pot_large": [(0, .0, "rubber"), (.118, .0, "rubber"), (.1205, .002, "rubber"), (.1205, .016, "rubber"), (.1160, .0165, "dark"), (.1200, .022, "dark"), (.1500, .190, "dark"), (.1580, .205, "dark"), (.1620, .215, "dark"), (.1620, .240, "dark"), (.1595, .2445, "dark"), (.1550, .2440, "dark"), (.1525, .238, "dark"), (.1515, .220, "dark")],
    "vase_tulip": [(0, .0, "rubber"), (.046, .0, "rubber"), (.0475, .0015, "rubber"), (.0475, .008, "rubber"), (.0450, .0082, "glaze"), (.0472, .012, "glaze"), (.0520, .024, "glaze"), (.0553, .038, "glaze"), (.0574, .053, "glaze"), (.0581, .069, "glaze"), (.0574, .085, "glaze"), (.0554, .101, "glaze"), (.0521, .117, "glaze"), (.0481, .133, "glaze"), (.0441, .149, "glaze"), (.0408, .164, "glaze"), (.0388, .176, "glaze"), (.0381, .186, "glaze"), (.0405, .190, "metal"), (.0415, .192, "metal"), (.0415, .201, "metal"), (.0400, .203, "metal"), (.0370, .2032, "rubber"), (.0330, .2020, "rubber"), (.0290, .1990, "rubber"), (.0265, .1950, "rubber"), (.0250, .180, "rubber"), (.0, .172, "rubber")],
    "glass_daisy": [(0, .0, "rubber"), (.040, .0, "rubber"), (.0415, .0015, "rubber"), (.0415, .010, "rubber"), (.0400, .0115, "metal"), (.0400, .022, "metal"), (.0385, .0235, "metal"), (.0358, .0240, "metal"), (.0352, .0300, "metal"), (.0345, .0312, "metal"), (.0338, .0300, "metal")],
    "bowl_dark": [(0, .0, "rubber"), (.070, .0, "rubber"), (.0715, .0015, "rubber"), (.0715, .007, "rubber"), (.0690, .0072, "dark"), (.0780, .010, "dark"), (.1050, .020, "dark"), (.1290, .034, "dark"), (.1480, .051, "dark"), (.1610, .069, "dark"), (.1660, .080, "dark"), (.1672, .0835, "dark"), (.1664, .0865, "dark"), (.1640, .0875, "dark"), (.1615, .0862, "dark"), (.1590, .0820, "dark"), (.1530, .070, "dark"), (.1400, .054, "dark"), (.1210, .038, "dark"), (.0980, .026, "dark"), (.0700, .018, "dark"), (.0350, .0145, "dark"), (.0300, .0145, "metal"), (.0290, .0155, "metal"), (.0290, .0240, "metal"), (.0280, .0250, "metal"), (.0060, .0250, "metal"), (.0050, .0240, "metal"), (0, .0230, "metal")],
    "ration_tin": [(0, .0015, "metal"), (.0330, .0015, "metal"), (.0345, .0, "metal"), (.0362, .0, "metal"), (.0368, .0012, "metal"), (.0364, .0030, "metal"), (.0352, .0036, "metal"), (.0352, .0150, "metal"), (.0345, .0165, "metal"), (.0352, .0180, "metal"), (.0345, .0195, "metal"), (.0352, .0210, "metal"), (.0345, .0225, "metal"), (.0352, .0240, "metal"), (.0345, .0255, "metal"), (.0352, .0270, "metal"), (.0352, .0480, "metal"), (.0362, .0486, "metal"), (.0366, .0498, "metal"), (.0360, .0508, "metal"), (.0348, .0506, "metal"), (.0344, .0490, "metal"), (.0344, .0380, "metal")],
}
WATER = {"bowl_dark": (.0700, .1525)}                                  # how high it stands, and how wide it is there
STAND = {"bowl_dark": .0230}                                           # a heavy foot of metal under the water, with a hole that holds a branch
SOIL = {"pot_small": (.0850, .112), "pot_violet": (.0522, .074), "pot_large": (.1518, .232), "ration_tin": (.0346, .0435)}
NO_NET = ("ration_tin",)                                               # nobody was meant to see it, so nothing holds its soil


def paint():
    w = SIZE * S
    y, x = np.mgrid[0:w, 0:w].astype(np.float32)
    u, v = (x + .5) / w, 1 - (y + .5) / w
    out = {}
    big, mid, fine, grain = (fbm(u, v, n, n, 4, 1100 + n) for n in (2, 9, 40, 130))
    ring = fbm(u, v, 1, 34, 3, 1150) + .4 * fbm(u, v, 2, 90, 2, 1151)      # turned on a wheel
    d1, d2, g = cells(u, v, 26, 26, 1160)
    flat = lambda c: np.broadcast_to(np.float32(c), (w, w, 3)).copy()     # noqa: E731
    # glaze: pale, pooled darker in the grooves, with iron specks and a net of hairlines
    crack = step(.05, .0, d2 - d1) * step(.0, .3, big + .25)
    a, _, k = cells(u, v, 60, 60, 1161)
    speck = step(.22, .12, a + .1 * fine) * (k < .07)
    C = flat((.40, .425, .405)) * (1 + .10 * big + .05 * mid + .05 * ring)[..., None]
    C = mix(C, (.34, .385, .375), .40 * step(.1, -.7, ring))
    C = mix(mix(C, (.16, .12, .08), .7 * speck), (.28, .26, .21), .35 * crack)
    out["glaze"] = C, .00008 * ring + .00005 * mid - .00005 * crack, .24 + .07 * np.abs(mid) + .2 * crack, 0
    scratch = step(.06, .0, np.abs(fbm((u + .25 * v) % 1, v, 5, 60, 2, 1170))) * step(.15, .45, big + .2 * mid)
    C = flat((.050, .064, .078)) * (1 + .22 * big + .10 * mid)[..., None]
    out["dark"] = mix(C, (.15, .16, .17), .35 * scratch), .00010 * mid + .00003 * grain - .00006 * scratch, .46 + .08 * mid + .1 * scratch, 0
    # fired clay: lime that water left, above all low down
    lime = step(.22, .75, mid * .7 + big * .6 + .35 * (1 - v) + .1 * fine)
    C = mix(flat((.335, .150, .082)) * (1 + .18 * big + .12 * mid + .10 * grain)[..., None], (.52, .44, .37), .55 * lime)
    out["clay"] = C, .00016 * ring + .00012 * fine + .00005 * grain, .86 + .05 * mid, 0
    out["rubber"] = flat((.030, .032, .034)) * (1 + .25 * mid + .2 * grain)[..., None], .00004 * grain + .00005 * fine, .74 + .08 * mid, 0
    line = fbm(u, v, 2, 220, 2, 1180)
    out["metal"] = flat((.46, .47, .48)) * (1 + .08 * big + .10 * line)[..., None], .00002 * line, .36 + .08 * big + .05 * line, 1
    # soil: crumbs of three sizes, bark and white grains of pumice
    c1, c2, c3 = cells(u, v, 22, 22, 1190), cells(u, v, 52, 52, 1191), cells(u, v, 110, 110, 1192)
    H = .0034 * np.sqrt(np.clip(1 - (c1[0] * 1.5) ** 2, 0, 1)) * (c1[2] > .45) + .0018 * np.sqrt(np.clip(1 - (c2[0] * 1.5) ** 2, 0, 1)) + .0007 * (1 - c3[0]) + .0012 * big
    C = flat((.040, .026, .017)) * (1 + .5 * (c2[2] - .5) + .4 * (c1[2] - .5) + .3 * grain)[..., None]
    white = step(.42, .34, c2[0]) * (c2[2] > .93)
    C = mix(C, (.42, .40, .36), white)
    C *= (.45 + .55 * step(.0, .0042, H))[..., None]
    out["soil"] = C, H, .93 - .1 * white, 0
    # net: a knotted cord, 24 meshes to the tile, over nothing
    p, q = (u + v) * 12, (u - v) * 12
    e1, e2 = np.abs(p - np.round(p)), np.abs(q - np.round(q))
    cord = np.minimum(e1, e2) - .03 * step(.25, .0, np.hypot(e1, e2))
    twist = np.sin((u * 12 * 2 * math.pi) * 8 + np.where(e1 < e2, v, -v) * 300)
    out["net"] = flat((.155, .150, .125)) * (1 + .25 * twist + .2 * mid)[..., None], .0008 * step(.075, .0, cord) + .00008 * twist, .85 + 0 * u, 0
    alpha = np.clip((.062 - cord) / .012 + .5, 0, 1)
    out["gel"] = flat((.085, .100, .090)) * (1 + .15 * big)[..., None], .0006 * big, .42 + .05 * mid, 0
    less = lambda z: z.reshape(SIZE, S, SIZE, S, *z.shape[2:]).mean((1, 3))     # noqa: E731
    C_, N_, O_, A_ = np.zeros((2 * SIZE, 4 * SIZE, 3), np.float32), np.zeros((2 * SIZE, 4 * SIZE, 3), np.float32), np.zeros((2 * SIZE, 4 * SIZE, 3), np.float32), np.ones((2 * SIZE, 4 * SIZE), np.float32)
    for n, (i, j) in AT.items():
        c, h, r, m = out[n]
        at = np.s_[j * SIZE:(j + 1) * SIZE, i * SIZE:(i + 1) * SIZE]
        h = less(h)
        C_[at], N_[at] = srgb(less(c)), normal(h, .2 / SIZE) * .5 + .5
        low = step(.0, .003, h) if n == "soil" else np.ones_like(h)
        O_[at] = np.dstack([.5 + .5 * low, np.clip(less(r + 0 * u), .05, 1), np.full_like(h, m)])
        if n == "net":
            A_[at] = less(alpha)
    save(C_, "pots_color.png", A_), save(N_, "pots_normal.jpg"), save(O_, "pots_orm.jpg")


def uv(mat, u, v):
    """Places in a tile, kept off its rim so that tiles don't mix in the distance."""
    i, j = AT[mat]
    return np.stack([(i + .02 + .96 * u) / 4, (j + 1 - (.02 + .96 * v)) / 2], -1)


def turned(w, prof, n):
    """A body that was turned on a wheel; each part of one material has its own faces, and corners sharper than 50 degrees stay sharp."""
    P = np.array([(r, z) for r, z, _ in prof])
    D = np.diff(P, axis=0)
    D /= np.linalg.norm(D, axis=1)[:, None]
    far = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    i = 0
    while i < len(D):
        j = i + 1
        while j < len(D) and prof[j][2] == prof[i][2] and D[j] @ D[j - 1] > .64:
            j += 1
        m = prof[i][2]
        a = np.arange(n + 1) / n * 2 * math.pi
        rows = np.arange(i, j + 1)
        T = np.array([D[i] if k == i else D[j - 1] if k == j else (D[k - 1] + D[k]) for k in rows])
        nr, nz = T[:, 1], -T[:, 0]
        V = np.stack([P[rows, 0][:, None] * np.cos(a), P[rows, 0][:, None] * np.sin(a), np.broadcast_to(P[rows, 1][:, None], (len(rows), n + 1))], -1)
        N = norm(np.stack([nr[:, None] * np.cos(a), nr[:, None] * np.sin(a), np.broadcast_to(nz[:, None], (len(rows), n + 1))], -1))
        wide = max(1, round(math.pi * P[rows, 0].max() / .25))
        tile = max(.06, math.pi * P[rows, 0].max() / wide)              # every second tile is mirrored, so no seam shows
        U = uv(m, np.broadcast_to(np.abs((a / math.pi * wide) % 2 - 1), V.shape[:2]), np.broadcast_to(1 - np.abs((far[rows] / tile) % 2 - 1)[:, None], V.shape[:2]))
        k = (np.arange(len(rows) - 1)[:, None] * (n + 1) + np.arange(n)).reshape(-1)
        F = np.concatenate([np.stack([k, k + 1, k + n + 2], 1), np.stack([k, k + n + 2, k + n + 1], 1)])
        q = V.shape[0] * V.shape[1]
        w.add(V.reshape(-1, 3), N.reshape(-1, 3), U.reshape(-1, 2), np.ones((q, 4)), np.zeros((q, 4)), F)
        i = j


def sheet(w, r, z, mat, n, rings, bump, hole=0., scale=.25, seed=3):
    """Soil, or the net over it: a round, slightly domed sheet, with a hole for the stems."""
    a = np.arange(n + 1) / n * 2 * math.pi
    R = np.linspace(hole, r, rings + 1)[:, None]
    scale = max(scale, 2 * r)                                          # the tile reaches from rim to rim
    X, Y = R * np.cos(a), R * np.sin(a)
    rough = fbm((X / .3) % 1, (Y / .3) % 1, 6, 6, 3, seed) * bump * (1 - (R / r) ** 6)
    V = np.stack([X, Y, z + .004 * (1 - (R / r) ** 2) + rough], -1)
    N = norm(np.cross(np.gradient(V, axis=0), np.gradient(V, axis=1)))
    N[0] = (0, 0, 1) if hole == 0 else N[0]
    N *= np.sign(N[..., 2:])
    k = (np.arange(rings)[:, None] * (n + 1) + np.arange(n)).reshape(-1)
    F = np.concatenate([np.stack([k, k + n + 2, k + 1], 1), np.stack([k, k + n + 1, k + n + 2], 1)])
    w.add(V.reshape(-1, 3), N.reshape(-1, 3), uv(mat, np.clip(X / scale + .5, 0, 1), np.clip(Y / scale + .5, 0, 1)).reshape(-1, 2), np.ones((V[..., 0].size, 4)), np.zeros((V[..., 0].size, 4)), F)


def dent(V):
    """A tin that was opened by hand and pushed behind a pipe: two dents, and not quite round."""
    for an, z, deep, wide, high in ((.7, .030, .0042, .30, .012), (3.6, .040, .0030, .42, .010)):
        d = (np.arctan2(V[:, 1], V[:, 0]) - an + math.pi) % (2 * math.pi) - math.pi
        f = deep * np.exp(-(d / wide) ** 2 - ((V[:, 2] - z) / high) ** 2) * step(.020, .034, np.hypot(V[:, 0], V[:, 1]))
        V[:, :2] *= (1 - f / np.maximum(.01, np.hypot(V[:, 0], V[:, 1])))[:, None]
    V[:, 0] *= 1.025


def write():
    g = Glb()
    nodes = g.j["nodes"]
    tex = lambda n: dict(index=g.image(os.path.join(HERE, "textures", n)))     # noqa: E731
    o = tex("pots_orm.jpg")
    g.j["materials"] = [dict(name="Pots", alphaMode="MASK", alphaCutoff=.5, pbrMetallicRoughness=dict(baseColorTexture=tex("pots_color.png"), metallicRoughnessTexture=o), normalTexture=tex("pots_normal.jpg"), occlusionTexture=o),
                        dict(name="Clear glass", alphaMode="BLEND", pbrMetallicRoughness=dict(baseColorFactor=[.02, .026, .026, .05], metallicFactor=0, roughnessFactor=.03), extras=dict(edge=.75, edge_power=4)),
                        dict(name="Water", alphaMode="BLEND", pbrMetallicRoughness=dict(baseColorFactor=[.006, .009, .009, .30], metallicFactor=0, roughnessFactor=.02), extras=dict(edge=.65, edge_power=5))]
    nodes.append(dict(name="Pots", children=[]))
    for i, (name, prof) in enumerate(PROFILES.items()):
        w, n = Wood(), 72 if name == "glass_daisy" else 48 if name == "pot_large" else 64 if name in WATER else 40
        turned(w, prof, n)
        if name in SOIL:
            r, z = SOIL[name]
            sheet(w, r, z - .004, "soil", 32, 6, .007)
            if name not in NO_NET:
                sheet(w, r - .0005, z + .0045, "net", 32, 3, 0., hole=r * .30, scale=.15 if r > .1 else .11)
        if name == "glass_daisy":
            sheet(w, .0342, .0296, "gel", 72, 2, 0.)
        a = clean(*w.all())
        if name == "ration_tin":
            dent(a[0])
            an, z = np.arctan2(a[0][:, 1], a[0][:, 0]) / 2 / math.pi % 1, a[0][:, 2] / .05
            dull = step(-.25, .5, fbm(an, z.clip(0, .999), 5, 3, 3, 1200)) * (1 - step(.034, .030, np.hypot(a[0][:, 0], a[0][:, 1])) * (z > .7))
            a[3][:, :3] = mix(np.ones((len(z), 3)) * .80, (.42, .35, .28), .75 * dull)
        nodes[0]["children"].append(len(nodes))
        nodes.append(dict(name=name, translation=[round(i * .5, 2), 0, 0], children=[]))
        kids = nodes[-1]["children"]
        kids.append(len(nodes)), nodes.append(dict(name=name + "_Body", mesh=g.mesh(name + "_Body", *a, 0)))
        count = len(a[5])
        if name == "glass_daisy":                                      # thin glass, drawn once: a dome that is closed from below by its foot
            w, r = Wood(), .0372
            turned(w, [(r, .0238, "glaze"), (r, .100, "glaze")] + [(max(0, r * math.cos(x)), .1758 + r * math.sin(x), "glaze") for x in np.linspace(0, math.pi / 2, 17)], 72)
            b = clean(*w.all())
            kids.append(len(nodes)), nodes.append(dict(name=name + "_Glass", mesh=g.mesh(name + "_Glass", *b, 1)))
            count += len(b[5])
        if name in WATER:                                              # still water, and the clear lid that a crew puts on before the weight goes
            z, r = WATER[name]
            w, t = Wood(), np.arange(n + 1) / n * 2 * math.pi
            R = np.array([0, r * .5, r - .004, r + .0006])
            V = np.stack([R[:, None] * np.cos(t), R[:, None] * np.sin(t), np.broadcast_to(np.array([z, z, z, z + .0016])[:, None], (4, n + 1))], -1)     # it climbs a little where it meets the bowl
            slope = np.array([0, 0, .25, .9])[:, None]
            N = norm(np.stack([-slope * np.cos(t), -slope * np.sin(t), np.ones((4, n + 1))], -1))
            k = (np.arange(3)[:, None] * (n + 1) + np.arange(n)).reshape(-1)
            w.add(V.reshape(-1, 3), N.reshape(-1, 3), np.stack([V[..., 0], V[..., 1]], -1).reshape(-1, 2) * 2 + .5, np.ones((4 * (n + 1), 4)), np.zeros((4 * (n + 1), 4)), np.concatenate([np.stack([k, k + n + 1, k + n + 2], 1), np.stack([k, k + n + 2, k + 1], 1)]))
            b = clean(*w.all())
            kids.append(len(nodes)), nodes.append(dict(name=name + "_Water", mesh=g.mesh(name + "_Water", *b, 2)))
            count += len(b[5])
            w, top = Wood(), prof[13][1]
            turned(w, [(.1690, top - .010, "rubber"), (.1712, top - .009, "rubber"), (.1716, top + .001, "rubber"), (.1700, top + .0035, "rubber"), (.1630, top + .0042, "rubber"), (.1610, top + .0030, "rubber")], n)
            b = clean(*w.all())
            lid = len(nodes)
            kids.append(lid), nodes.append(dict(name=name + "_Lid", mesh=g.mesh(name + "_Lid", *b, 0), children=[lid + 1]))
            count += len(b[5])
            w = Wood()
            turned(w, [(.1612, top + .0034, "glaze"), (.1200, top + .0100, "glaze"), (.0600, top + .0145, "glaze"), (0, top + .0160, "glaze")], n)
            b = clean(*w.all())
            nodes.append(dict(name=name + "_Lid_Glass", mesh=g.mesh(name + "_Lid_Glass", *b, 1)))
            count += len(b[5])
        kids.append(len(nodes)), nodes.append(dict(name="Soil_" + name, translation=[0, SOIL[name][1] - .004 if name in SOIL else WATER[name][0] if name in WATER else 0, 0]))
        if name in STAND:
            kids.append(len(nodes)), nodes.append(dict(name="Stand_" + name, translation=[0, STAND[name], 0]))
        print(f"{name}: {count} triangles, {max(r for r, _, _ in prof) * 2:.3f} m wide, soil at {SOIL.get(name, (0, 0))[1]} m")
    path = os.path.join(HERE, "pots", "pots.glb")
    g.write(path)
    print(f"{path}: {os.path.getsize(path) / 1e6:.1f} MB")


if __name__ == "__main__":
    paint()
    write()
