"""Paints the leaves of a kind: eight different ones in one picture, two rows of four.  python leaf.py <kind>

Gives textures/<kind>_leaf_color.png (with the outline in alpha), _normal.jpg, _orm.jpg, and <kind>_leaf.json with the polygon around each leaf.
One formula draws outline, teeth and veins, so that every side vein ends in a tooth. A leaf stands upright in its cell, stem down, upper side to the viewer.
"""
import json
import os
import sys

import numpy as np
from scipy.ndimage import distance_transform_edt, gaussian_filter, zoom

import kinds
from paint import HERE, cells, fbm, mix, normal, perlin, save, srgb, step

W, H, S = 512, 1024, 2                                                 # size of a cell, and how much finer it is worked out
STEM, TIP = .085, .985                                                 # where the blade begins and ends in its cell
# what each is: age 0 just opened to 1 late in its life; holes, brown edge, spots: 0 to 1; yellow
LEAVES = [dict(age=.45), dict(age=.55, wide=.92, lean=.09), dict(age=.65, spots=.3, lean=-.10), dict(age=.75, wide=1.03, holes=.18, lean=.03),
          dict(age=.08, wide=.90, lean=.04), dict(age=.60, holes=1, spots=.5), dict(age=.90, edge=1, spots=.8), dict(age=1, yellow=1, spots=.6, edge=.4)]


def one(k, q, seed):
    w, h = W * S, H * S
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    v, u = 1 - (y + .5) / h, ((x + .5) / w - .5) * W / H               # both in cell heights
    bend = q.get("lean", 0) * np.sin(np.clip((v - .05) / .95, 0, 1) * 2.2) * .35
    u = u - bend + .004 * perlin(x / w, y / h, 3, 5, seed)
    t = (v - STEM) / (TIP - STEM)
    side = np.where(u < 0, -1., 1.)
    tb = np.where(side > 0, t, (t - .045) / .955)                      # one half starts higher on the stem: the mark of an elm
    c = np.clip(tb, 0, 1)
    shape = c ** .58 * (1 - c) ** .80
    top = .42 ** .58 * .58 ** .80
    half = shape / top * k["leaf_wide"] / 2 * (TIP - STEM) * q.get("wide", 1) * np.where(side > 0, 1.03, .97)
    half = half * (1 - .42 * step(.72, .95, c)) + .007 * step(.9, .95, c) * (1 - step(.985, 1, c))      # drawn out to a point
    half = half * (1 + .05 * perlin(v, side * .3 + .5, 5, 2, seed + 3))
    e = np.abs(u) / np.maximum(half, 1e-4)                             # 0 on the midrib, 1 at the edge
    n = k["veins"]
    r = np.random.default_rng(seed)
    shift = np.where(side > 0, .0, .45)
    f = n * (1.05 * c ** .92 - .165 * e * (1 - .35 * c) - .07 * e * e) + shift + .10 * perlin(e * .3, v, 3, 7, seed + 5)
    i, p = np.floor(f), f - np.floor(f)
    bite = k["tooth"] * (1 - .6 * step(.8, 1, c)) * step(.03, .14, c)
    f1 = n * (1.05 * c ** .92 - .165 * (1 - .35 * c) - .07) + shift
    p1 = f1 - np.floor(f1)
    p3 = 3 * f1 - np.floor(3 * f1)
    saw = lambda s: np.where(s < .22, s / .22, (1 - s) / .78)         # a tooth points forward
    far = half * (1 - 1.3 * bite + 1.5 * bite * saw(1 - p1) + .6 * bite * saw(1 - p3))
    blade = np.where((tb > 0) & (tb < 1), far - np.abs(u), -1.)
    width = .0058 * (1 - .78 * np.clip(t, 0, 1)) + .0008
    stem = np.where((v > .012) & (v < STEM + .05), .0068 - np.abs(u), -1.)
    sd = np.maximum(blade, stem)
    # --- veins
    gap = np.minimum(p, 1 - p) / n * .80
    thick = .0021 * (1 - .72 * e)
    second = (1 - step(thick * .55, thick * 1.25, gap)) * step(1.04, .9, e) * (t > .01)
    mid = (1 - step(width * .6, width * 1.15, np.abs(u))) * (v > STEM * .4)
    d1, d2, who = cells(((f + side * 20) / 64) % 1, e * .9 + .05, 64 * 4, 15, seed + 9)
    third = (1 - step(.04, .17, d2 - d1))
    d1, d2, _ = cells(((f + side * 20) / 64) % 1, e * .9 + .05, 64 * 13, 46, seed + 11)
    fourth = (1 - step(.05, .25, d2 - d1))
    dome = np.sin(np.pi * np.clip(p, 0, 1)) ** .8 * step(0, .10, e) * (1 - .5 * step(.7, 1, e))
    height = .00042 * dome + .00010 * (1 - third) - .00016 * second - .00030 * mid + .00003 * (1 - fourth) + .00060 * gaussian_filter(perlin(x / w, y / h, 4, 8, seed + 13), 4)
    # --- color
    age = q["age"]
    col = np.array(k["young_color"]) * (1 - min(1, age * 2)) + np.array(k["leaf_color"]) * min(1, age * 2)
    if age > .7:
        col = col * (1 - .25 * (age - .7) / .3)
    C = np.broadcast_to(col, (h, w, 3)).astype(np.float32).copy()
    C *= (1 + .22 * fbm(x / w, y / h, 3, 6, 4, seed + 15) + .10 * (who - .5) + .10 * dome)[..., None]
    if q.get("yellow"):
        k_ = np.clip(.75 + .9 * fbm(x / w, y / h, 2, 4, 4, seed + 17) + .35 * e - .3 * second - .2 * mid, 0, 1)
        C = mix(C, (.215, .172, .048), k_)
    pale = np.array(k["young_color"]) * 1.25 + .03
    C = mix(C, pale, np.clip(.55 * second * (1 - .5 * e) + .80 * mid + .13 * third + .06 * fourth, 0, 1))
    stalk = stem > blade
    C[stalk] = np.array((.16, .15, .05)) * (1 + .2 * perlin(x / w, y / h, 30, 9, seed)[stalk][:, None])
    R = .57 + .10 * (1 - dome) + .07 * fbm(x / w, y / h, 6, 12, 3, seed + 19) - .06 * mid + .05 * third
    # --- a life: spots, a dry edge, holes that something ate
    if q.get("spots"):
        a, _, g = cells(x / w, y / h, 11, 22, seed + 21)
        s = step(.30, .16, a + .15 * perlin(x / w, y / h, 30, 60, seed + 23)) * (g < .22 * q["spots"])
        C, R = mix(C, (.085, .045, .018), .85 * s), R + .2 * s
        ring = step(.42, .30, a) * (g < .22 * q["spots"]) * (1 - s)
        C = mix(C, (.22, .20, .05), .5 * ring)
    if q.get("edge"):
        s = step(.05, -.05, (1 - e) * .5 + .10 * fbm(x / w, y / h, 4, 8, 4, seed + 25) * 1.6 - .07 * q["edge"] - .12 * step(.7, 1, t)) * (t > .05)
        C, R = mix(C, (.145, .078, .032), .92 * s), R + .22 * s
        height = height + .0004 * s * perlin(x / w, y / h, 16, 32, seed + 27)
    if q.get("holes"):
        a, _, g = cells(x / w, y / h, 6, 12, seed + 29)
        a = a + .28 * fbm(x / w, y / h, 12, 24, 3, seed + 31)
        size = .17 + .23 * g / (.30 * q["holes"])
        chosen = (g < .30 * q["holes"]) & (mid < .1)
        hole = np.where(chosen, (a - size) * .5 * H / H / 6, 1.)
        C = mix(C, (.13, .075, .03), .9 * step(.012, .003, hole))
        sd = np.minimum(sd, hole)
    alpha = np.clip(sd / (1.2 / h) + .5, 0, 1)
    occ = 1 - .30 * second * (1 - e * .5) - .22 * third * .6 - .30 * mid
    small = lambda z: z.reshape(H, S, W, S, *z.shape[2:]).mean((1, 3))     # noqa: E731
    return small(C), small(alpha), small(height), small(np.clip(R, .2, 1)), small(occ)


def polygon(a):
    """The smallest polygon of stem, two on each side and tip that holds the whole outline. In cell units: x -0.5 to 0.5, y 0 to 1."""
    ys = [y for y in range(H) if (a[y] > .3).any()]
    v = np.array([1 - (y + .5) / H for y in ys])
    left = np.array([np.argmax(a[y] > .3) / W - .5 for y in ys]) - 1.5 / W
    right = np.array([.5 - np.argmax(a[y][::-1] > .3) / W for y in ys]) + 1.5 / W
    lo, hi, best = v.min() - .05, v.max() + .014, None
    tip, foot = (left[0] + right[0]) / 2, (left[-1] + right[-1]) / 2
    for y1 in np.arange(.08, .40, .02):
        for y2 in np.arange(.50, .90, .02):
            area, got = 0, []
            m, n = v <= y1, v >= y2
            o = ~m & ~n
            for edge, s in ((-left, -1), (right, 1)):
                f, g = s * foot, s * tip
                # what each of the two widths must be at least for its own end, then the pair for the middle
                a1 = (f + (edge[m] - f) / ((v[m] - lo) / (y1 - lo))).max()
                a2 = (g + (edge[n] - g) / ((hi - v[n]) / (hi - y2))).max()
                t = (v[o] - y1) / (y2 - y1)
                found = None
                for w1 in np.arange(a1, a1 + .3, .01):
                    w2 = max(a2, ((edge[o] - w1 * (1 - t)) / np.maximum(t, 1e-3)).max())
                    size = (f + w1) * (y1 - lo) + (w1 + w2) * (y2 - y1) + (w2 + g) * (hi - y2)
                    if max(w1, w2) < .5 and (found is None or size < found[0]):
                        found = size, w1, w2
                if found is None:
                    break
                area += found[0]
                got += [s * found[1], s * found[2]]
            else:
                if best is None or area < best[0]:
                    best = area, dict(y=[float(z) for z in (lo, y1, y2, hi)], foot=float(foot), tip=float(tip), left=[float(got[0]), float(got[1])], right=[float(got[2]), float(got[3])], area=float(area / 2))
    return best[1]


def sheet(kind):
    k = kinds.KINDS[kind]
    C, A, N, O = (np.zeros((2 * H, 4 * W) + s, np.float32) for s in ((3,), (), (3,), (3,)))
    cells_ = []
    for i, q in enumerate(LEAVES):
        c, a, h, r, o = one(k, q, 100 + 50 * i)
        at = np.s_[(i // 4) * H:(i // 4 + 1) * H, (i % 4) * W:(i % 4 + 1) * W]
        ins = distance_transform_edt(a < .9, return_distances=False, return_indices=True)     # color runs on past the outline
        c, r = c[tuple(ins)], r[tuple(ins)]
        h = h * k["leaf_long"] / .082
        C[at], A[at], N[at] = srgb(c), a, normal(gaussian_filter(h[tuple(ins)], .6), k["leaf_long"] / H / (TIP - STEM)) * .5 + .5
        O[at] = np.dstack([o, r, 0 * r])
        cells_.append(dict(polygon(a), share=float((a > .5).mean()), **{n: q[n] for n in q if n in ("age", "holes", "edge", "yellow")}))
    save(C, f"{kind}_leaf_color.png", A), save(N, f"{kind}_leaf_normal.jpg"), save(O, f"{kind}_leaf_orm.jpg")
    json.dump(dict(stem=STEM, tip=TIP, cells=cells_), open(os.path.join(HERE, "textures", f"{kind}_leaf.json"), "w"), indent=1)


if __name__ == "__main__":
    sheet(sys.argv[1])
