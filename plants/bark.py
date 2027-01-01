"""Paints the bark of a kind: everything woody in one picture.  python bark.py <kind> [size]

Columns from left to right (COLUMNS): old bark of the stem, the change from old to young bark, bark of limbs, bark of twigs, and cuts that healed. Stem, limb and twig repeat upward,
the change runs once from bottom to top: it begins as the bottom of the stem's column and ends as the middle of the limb's. All but the twig, which is laid on there and back, also repeat around the stem. Gives textures/<kind>_bark_color.jpg, _normal.jpg, _orm.jpg and the heights in <kind>_bark.npz, which mesh.py puts on the stem as shape.
"""
import os
import sys

import numpy as np
from scipy.ndimage import gaussian_filter

import kinds
from paint import HERE, cells, fbm, hollow, mix, normal, perlin, save, srgb, step

COLUMNS = dict(stem=(0, .5), turn=(.5, .625), limb=(.625, .8125), twig=(.8125, .875), cut=(.875, 1))
GUTTER = .004                                                          # what each column runs on beyond its edges, so that no color leaks in
ROUND = dict(stem=.44, limb=.11)                                       # the distance around the stem that a column stands for, in meters
CUTS = 4                                                               # square cells of the last column: cuts from the bottom up, then moss, one strip in the upper half


def grid(size, a, b, gutter=True):
    w = round(size * (b - a))
    x = (np.arange(w) + .5) / w
    g = GUTTER / (b - a) if gutter else 0
    u = (x - g) / (1 - 2 * g)
    v = (np.arange(size)[::-1] + .5) / size
    return np.meshgrid(u.astype(np.float32), v.astype(np.float32))


def stem(k, size):
    u, v = grid(size, *COLUMNS["stem"])
    px = ROUND["stem"] / (size * (COLUMNS["stem"][1] - COLUMNS["stem"][0]))
    nu = k["plates"]
    tall = 1 / (COLUMNS["stem"][1] - COLUMNS["stem"][0])               # height of the picture in rounds
    long = lambda n, by: max(2, round(n * tall / (k["plate_long"] * by)))     # noqa: E731
    rag = fbm(u, v, 34, 46, 5, 2, .62)                                 # edges crumble
    bu = (u + .020 * fbm(u, v, 4, 9, 3, 1) + .0050 * rag) % 1
    bv = (v + .012 * fbm(u, v, 24, 30, 3, 3)) % 1
    # furrows: where slow noise, drawn out along the stem, crosses zero. They wander, join, narrow and close, and never fence off cells
    def furrow(n, by, seed, wide, ends):
        a = perlin(bu, bv, n, long(n, by), seed) + .30 * perlin(bu, bv, 2 * n, long(2 * n, by), seed + 1)
        gy, gx = np.gradient(gaussian_filter(a, size / 1500, mode="wrap"), px)
        d = np.abs(a) / (np.hypot(gx, gy) + 22)                         # meters to the middle of the furrow
        w = wide * (.9 + 1.5 * fbm(u, v, max(3, n // 2), max(3, long(n, by)), 3, seed + 2) + .35 * rag - ends)
        return np.clip(1 - d / np.maximum(w, .0002), 0, 1) * step(0, .0006, w)
    big, mid, fine = furrow(nu // 2, 1, 4, .0082, .0), furrow(nu, .8, 104, .0050, .25), furrow(nu * 3, .7, 204, .0017, .45)
    edge = perlin(bu, bv, nu, long(nu, .16), 9) + .5 * rag              # short breaks across a ridge
    cross = step(.10, .0, np.abs(edge)) * step(.0, .45, fbm(u, v, 9, 15, 3, 11)) * (1 - big)
    grain = fbm(u, v, 120, 90, 4, 13, .62)
    line = fbm(bu, bv, 200, 22, 4, 14, .62)                            # cork is striped along the stem
    scale = fbm(bu, bv, 22, 16, 4, 12)                                 # thin layers that lift and flake off
    lev = scale * 7
    flake = np.floor(lev) / 7 + step(0, .16, lev % 1) / 7
    swell = fbm(u, v, 5, 7, 3, 21)
    deep = k["bark_deep"] / 1000
    sink = np.maximum(big ** .70, .66 * mid ** .7)
    lip = np.exp(-((lev % 1 - .07) / .05) ** 2)                        # a layer's edge casts a hairline
    h = deep * (.92 - .85 * sink - .17 * fine ** .7 * (1 - .7 * sink) - .13 * cross + .24 * flake * (1 - .6 * sink) + .10 * line + .09 * grain + .14 * swell)
    up = np.clip(h / deep, 0, 1.2)
    C = mix(np.broadcast_to(np.float32(k["crack"]), u.shape + (3,)), k["ridge"], step(.05, .95, up))
    C = C * (1 - .30 * fine ** .6 - .22 * lip)[..., None]
    C = C * (1 + .30 * fbm(u, v, 4, 7, 5, 15) + .30 * line + .28 * grain + .22 * (flake * 2))[..., None]
    warm = step(.05, .55, fbm(bu, bv, 12, 14, 4, 16))
    C = mix(C, C * np.float32((1.18, 1.0, .82)), .7 * warm)
    C = mix(C, np.float32(k["ridge"]) * (1.22, 1.22, 1.18) * (1 + .5 * line + .4 * grain)[..., None], .55 * step(.0, .5, fbm(u, v, 6, 9, 5, 17)) * step(.7, 1.05, up))      # weathered silver on the ridges
    lichen, _, who3 = cells((u + .012 * fbm(u, v, 24, 40, 4, 18)) % 1, v, 13, 23, 19)
    size_ = .10 + .25 * (who3 * 9 % 1)
    k_ = step(size_, size_ - .06, lichen + .22 * fbm(u, v, 60, 100, 4, 20)) * (who3 > .84) * step(.5, .9, up)
    C = mix(C, np.float32((.235, .255, .195)) * (1 + .6 * grain + .3 * line)[..., None], .55 * k_)
    alga = step(-.05, .5, fbm(u, v, 5, 7, 5, 22))
    C = mix(C, np.float32((.105, .112, .060)) * (1 + .5 * grain + .3 * line)[..., None], .34 * alga)
    R = .86 + .08 * grain - .10 * flake
    return C, h, R, hollow(h, px, .007, 1.5), px


def limb(k, size):
    u, v = grid(size, *COLUMNS["limb"])
    px = ROUND["limb"] / (size * (COLUMNS["limb"][1] - COLUMNS["limb"][0]))
    bu = u + .05 * fbm(u, v, 3, 12, 3, 31)
    bu = (bu + .012 * fbm(u, v, 30, 120, 4, 32)) % 1
    w = .16 * fbm(u, v, 4, 18, 3, 33) - .005
    lens = np.clip(1 - np.abs(perlin(bu, v, 9, 14, 30)) / np.maximum(w, .004), 0, 1) * step(0, .05, w)               # first cracks, here and there
    grain, line = fbm(u, v, 40, 160, 4, 34, .6), fbm(u, v, 90, 40, 3, 35, .6)
    p1, _, w2 = cells(u, v, 16, 90, 36)
    dots = step(.24, .10, p1) * (w2 > .62)                             # pores
    lump = fbm(u, v, 4, 16, 3, 37)
    h = .0011 * (.5 - .75 * lens + .20 * grain + .22 * line + .28 * dots + .35 * lump)
    C = np.float32(k["ridge"]) * (.80, .76, .70) * (1 + .25 * fbm(u, v, 3, 12, 4, 38) + .25 * line + .20 * grain)[..., None]
    C = mix(C, np.float32(k["crack"]) * 1.2, .75 * lens)
    C = mix(C, np.float32(k["ridge"]) * (1.25, 1.1, .92), .6 * dots)
    k_ = step(.1, .5, fbm(u, v, 5, 20, 5, 39))
    C = mix(C, np.float32((.20, .215, .165)) * (1 + .3 * grain)[..., None], .38 * k_)
    return C, h, .80 + .08 * grain, hollow(h, px, .003, 1.2), px


def paper(k, size, column):
    """Birch bark: thin white layers that peel around the stem, short dark lines across it, and black rough scars where branches were. On limbs brown, before it turns white."""
    u, v = grid(size, *COLUMNS[column])
    old = column == "stem"
    px = ROUND[column] / (size * (COLUMNS[column][1] - COLUMNS[column][0]))
    tall = round(size * px / ROUND[column])                            # height of the picture in rounds
    wave = .010 * fbm(u, v, 3, 3 * tall, 3, 401)
    bv = (v + wave) % 1
    big, grain, line = fbm(u, v, 3, 4 * tall, 4, 402), fbm(u, v, 90, 90 * tall, 2, 403), fbm(u, bv, 5, 130 * tall, 4, 404, .6)
    band = fbm(u, bv, 2, 14 * tall, 4, 405, .6)
    # lines across: each a slit of its own length, thicker in its middle
    dark = np.zeros_like(u)
    for n, m, seed, share in ((3, 16, 410, .34), (7, 44, 411, .22), (14, 100, 412, .12)):
        x, y = u * n, bv * m * tall
        i, j = np.floor(x).astype(int), np.floor(y).astype(int)
        r = np.random.default_rng(seed).random((4, m * tall, n)).astype(np.float32)
        for a in (-1, 0, 1):
            q = r[:, j % (m * tall), (i + a) % n]
            c = np.abs(x - (i + a) - .5 - .5 * (q[0] - .5)) / (.18 + .42 * q[1])
            d = np.abs(y - j - .5 - .35 * (q[2] - .5)) * ROUND[column] * tall / (m * tall) / (.0011 if n < 16 else .0007)
            dark = np.maximum(dark, step(1.05, .75, d / np.sqrt(np.clip(1 - c ** 2, 1e-3, 1)) * (1 + .25 * grain)) * (c < 1) * (q[3] < share))
    # layers that came off at a ragged line: below it the younger bark is pink
    lev = (band * 3.2 + .3 * line)
    peel = step(0, .05, lev % 1) * step(.42, .05, lev % 1) * step(.1, .4, fbm(u, v, 4, 6 * tall, 3, 406))
    curl = np.exp(-((lev % 1) / .030) ** 2) * step(.1, .4, fbm(u, v, 4, 6 * tall, 3, 406))
    C = np.broadcast_to(np.float32(k["ridge"] if old else k["limb"]), u.shape + (3,)) * (1 + .14 * big + .22 * line + .06 * grain)[..., None]
    if not old:                                                        # white comes through in flakes
        C = mix(C, np.float32(k["ridge"]) * (.86, .80, .74) * (1 + .2 * line)[..., None], .85 * step(-.05, .25, fbm(u, v, 5, 9 * tall, 5, 407) + .25 * line))
    C = mix(C, k["under"], (.62 if old else .3) * peel * (1 + .3 * line))
    C = mix(C, np.float32((.30, .29, .27)), .45 * step(.10, .5, fbm(u, v, 4, 5 * tall, 5, 408)))
    C = C * (1 - .45 * curl)[..., None]
    h = k["bark_deep"] / 1000 * (.55 + .10 * line + .30 * (np.floor(lev) % 2) * 0 - .22 * peel + .35 * curl + .10 * dark + .25 * big)
    R = .62 + .10 * peel + .06 * grain
    if old:                                                            # rough black scars, wider than high, with a brow over them
        rough = fbm(u, v, 28, 34 * tall, 5, 409, .65)
        d, _, w = cells((u + .02 * fbm(u, v, 9, 12 * tall, 3, 420)) % 1, (v + .012 * fbm(u, v, 12, 12 * tall, 3, 421)) % 1, 3, 7 * tall, 422, .9)
        scar = step(.30, .19, d + .16 * rough + .10 * (w * 7 % 1)) * (w > .66)
        C = mix(C, np.float32(k["crack"]) * (1 + .9 * rough + .5 * grain)[..., None], scar)
        h = h + scar * k["bark_deep"] / 1000 * (.5 + 1.2 * rough)
        R = R * (1 - scar) + .88 * scar
        dark = dark * (1 - scar)
    C = mix(C, np.float32((.085, .060, .046) if old else (.42, .33, .25)), (.90 if old else .6) * dark)
    return C, h, R + .15 * dark, hollow(h, px, .003, 1.2), px


def turn(k, size, old, young):
    """Old bark that gives way to young bark, in patches that begin at the furrows."""
    u, v = grid(size, *COLUMNS["turn"])
    wide = {n: b - a for n, (a, b) in COLUMNS.items()}

    def at(part, name, i):
        a = part[i]
        g = GUTTER / wide[name]
        x = np.clip(((u % 1) * (1 - 2 * g) + g) * a.shape[1], 0, a.shape[1] - 1).astype(int)
        y = ((1 - v * wide[name] / wide["turn"] % 1) * size).astype(int) % size
        f = max(1, round(wide[name] / wide["turn"]))                   # averaged first, or its finest lines would sparkle
        b = gaussian_filter(a, (f * .4, f * .4) + (0,) * (a.ndim - 2), mode="wrap")
        return b[y, x]
    ho, hy = at(old, "stem", 1), at(young, "limb", 1)
    s = step(.34, .66, v + .26 * fbm(u, v, 5, 9, 4, 61) + .22 * (ho / (k["bark_deep"] / 1000) - .6) * step(0, .2, v) * step(1, .8, v))
    s = np.where(v < .5, s * step(0, .15, v), 1 - (1 - s) * step(1, .85, v))
    C = at(old, "stem", 0) * (1 - s[..., None]) + at(young, "limb", 0) * s[..., None]
    h = ho * (1 - s) * (1 - .55 * v) + hy * s
    return C, h, at(old, "stem", 2) * (1 - s) + at(young, "limb", 2) * s, at(old, "stem", 3) * (1 - s) + at(young, "limb", 3) * s, .16 / (size * wide["turn"])


def twig(k, size):
    u, v = grid(size, *COLUMNS["twig"])
    px = .010 / (size * (COLUMNS["twig"][1] - COLUMNS["twig"][0]))     # half way around a twig of 6 mm
    grain, line = fbm(u, v, 12, 500, 3, 51), fbm(u, v, 22, 60, 3, 52, .6)
    p1, _, w = cells(u, v, 5, 130, 53)
    dots = step(.26, .12, p1) * (w > .6)
    h = .00016 * (line + .5 * grain + 1.3 * dots)
    C = np.float32(k["twig"]) * (1 + .28 * line + .25 * fbm(u, v, 2, 40, 4, 54))[..., None]
    C = mix(C, np.float32((.24, .19, .135)), .5 * dots)
    C = mix(C, np.float32((.20, .185, .165)), .45 * step(0, .5, fbm(u, v, 3, 60, 4, 55)))    # the thin gray skin of last year
    return C, h, .66 + .1 * line, hollow(h, px, .0006, .8), px


def cut(k, size, age, seed):
    """Where a branch was taken off. age: 0 a year ago, 1 nearly closed. The wood's edge lies at .5 of the way out, the bark takes over at .85."""
    y, x = np.mgrid[0:size, 0:size].astype(np.float32)
    x, y = (x + .5) / size * 2 - 1, 1 - (y + .5) / size * 2
    un, vn = (x + 1) / 2, (y + 1) / 2
    r, a = np.hypot(x, y), np.arctan2(y, x) / (2 * np.pi) % 1
    r = r + .05 * fbm(un, vn, 3, 3, 3, seed)
    rim = .56 - .30 * age
    wood = step(rim + .02, rim - .02, r)
    roll = np.exp(-((r - rim - .15) / .11) ** 2)
    rings = np.sin(r * 95 + 2.5 * fbm(un, vn, 3, 3, 2, seed + 1))
    split = sum(step(.013 * (1 - .5 * r / rim), 0, np.abs((a - q + .5) % 1 - .5) * r * 3 + .012 * fbm(un, vn, 20, 20, 2, seed + 5)) * (r < rim * (.6 + .5 * (q * 7 % 1))) for q in np.random.default_rng(seed).random(5)) > .3
    grain = fbm(un, vn, 24, 24, 5, seed + 2, .65)
    ray = fbm(a, r * .5, 48, 4, 3, seed + 3, .6)
    h = .004 * (roll * (1 + .35 * ray) - .5 * wood - .10 * wood * rings * .3 - .5 * wood * split + .07 * grain)
    C = np.float32(k["ridge"]) * (.80, .76, .70) * (1 + .25 * grain + .35 * ray * (r < .9))[..., None]
    crease = step(.25, .6, ray) * step(rim, rim + .1, r)                # the roll of new bark is creased from the middle out
    h = h - .0011 * crease
    C = mix(C, np.float32(k["ridge"]) * (.90, .80, .69) * (1 + .3 * ray)[..., None], .5 * roll)
    C = mix(C, k["crack"], .7 * crease)
    gray = np.float32((.125, .098, .074)) * (1 + .22 * rings + .35 * grain)[..., None] * (1 - .35 * age)
    C = mix(mix(C, gray, wood), (.025, .018, .013), .85 * wood * split + .6 * step(.05, 0, np.abs(r - rim)))
    px = .05 / size
    return C, h, .80 + .1 * grain, hollow(h, px, .004, 1.5), px


def moss(w, h):
    """Soil and moss that lie against the foot of the stem: left at the bark, right on the soil. Repeats upward there and back."""
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    u, v = (x + .5) / w, 1 - (y + .5) / h
    far = u + .30 * fbm(u, v, 3, 12, 4, 91)
    clump, tuft, grain = fbm(u, v, 5, 20, 4, 92), fbm(u, v, 28, 112, 3, 93, .7), fbm(u, v, 60, 240, 2, 94)
    green = step(.16, -.10, far - .52 + .55 * clump)
    crumb, _, who = cells(u, v, 22, 88, 95)
    h_ = .0035 * green * (.7 + .8 * clump + .7 * tuft + .3 * grain) + .0020 * (1 - green) * (step(.55, .1, crumb) * (who > .4) + .8 * tuft)
    C = np.float32((.034, .023, .016)) * (1 + .5 * clump + .5 * tuft + .5 * (who - .5))[..., None]
    G = np.float32((.026, .031, .012)) * (1 + .55 * clump + .9 * tuft + .35 * grain)[..., None]
    G = mix(G, np.float32((.050, .043, .018)), .6 * step(.1, .5, fbm(u, v, 4, 16, 3, 96)))
    px = .11 / w
    return mix(C, G, green), h_, .92 + 0 * u, hollow(h_, px, .004, 1.3), px


def sheet(kind, size=2048):
    k = kinds.KINDS[kind]
    old, young = (paper(k, size, "stem"), paper(k, size, "limb")) if k.get("paper") else (stem(k, size), limb(k, size))
    parts = [old, turn(k, size, old, young), young, twig(k, size)]
    n = round(size * (COLUMNS["cut"][1] - COLUMNS["cut"][0]))
    cuts = [cut(k, n, i / (CUTS - 1), 70 + i) for i in range(CUTS)]
    low = moss(n, size // 2)
    C = np.concatenate([p[0] for p in parts], 1)
    last = [[c[0] for c in cuts] + [low[0]], [normal(c[1], c[4]) for c in cuts] + [normal(low[1], low[4])], [np.dstack([c[3], np.clip(c[2], .3, 1), 0 * c[2]]) for c in cuts + [low]]]
    C = np.concatenate([C, np.concatenate(last[0][::-1])], 1)      # the youngest cut at the bottom
    N = np.concatenate([normal(p[1], p[4]) for p in parts] + [np.concatenate(last[1][::-1])], 1)
    O = np.concatenate([np.dstack([p[3], np.clip(p[2], .3, 1), 0 * p[2]]) for p in parts] + [np.concatenate(last[2][::-1])], 1)
    save(srgb(C), f"{kind}_bark_color.jpg"), save(N * .5 + .5, f"{kind}_bark_normal.jpg"), save(O, f"{kind}_bark_orm.jpg")
    h = gaussian_filter(parts[0][1], size / 1024, mode="wrap")[::4, ::4]
    np.savez_compressed(os.path.join(HERE, "textures", f"{kind}_bark.npz"), stem=h.astype(np.float32))


if __name__ == "__main__":
    sheet(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 2048)
