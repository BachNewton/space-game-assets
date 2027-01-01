"""Paints the sheet of a kind without wood: seven blades and a strip of stalks.  python blade.py <kind>

Cells, from the upper left: 0 and 1 grown, 2 old with a dry tip, 3 yellowing, then 4 young, 5 dead, 6 what the kind has of its own (`own`), 7 stalks in four upright strips: fresh, old, dead, own.
Each blade fills its cell in width and height, its foot down, its upper side to the viewer. A kind with flowers lists its own cells in `cells`; petal.py paints its petals. Gives textures/<kind>_leaf_color.png, _normal.jpg, _orm.jpg, and <kind>_leaf.json with the width of each blade at 33 heights.
"""
import json
import os
import sys

import numpy as np
from scipy.ndimage import distance_transform_edt, gaussian_filter

import kinds
from paint import HERE, cells, fbm, mix, normal, perlin, save, srgb, step

W, H, S = 512, 1024, 2
EDGE = .012                                                            # empty border of a cell
LIFE = [dict(age=.45), dict(age=.6, torn=1, spots=.15), dict(age=.85, tip=1, spots=.2), dict(age=.9, yellow=1, tip=.5, spots=.3), dict(age=.05), dict(dead=1, torn=3), dict(own=1), None]


def outline(k, c):
    """Half the width of a blade, 0 to 1, at c: 0 at its foot, 1 at its tip."""
    a, b = k["outline"]
    top = (a / (a + b)) ** a * (b / (a + b)) ** b
    w = np.clip(c, 0, 1) ** a * np.clip(1 - c, 0, 1) ** b / top
    return w * (1 - k["point"] * step(.50, .97, c)) + .03 * k["point"] * step(.9, .95, c) * (1 - step(.985, 1, c))


def blade(k, q, seed):
    w, h = W * S, H * S
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    un, vn = (x + .5) / w, 1 - (y + .5) / h
    u = (un * 2 - 1) / (1 - 2 * EDGE)
    t = (vn - EDGE) / (1 - 2 * EDGE)
    own = k.get("own", {}) if q.get("own") else {}
    kk = dict(k, **own)
    wide = outline(kk, t) * (1 + .035 * perlin(vn, un * .2 + .4, 6, 3, seed))
    if kk.get("frill"):                                                # an edge in small waves
        wide = wide * (1 - kk["frill"] * (.5 + .5 * np.sin(np.pi * 2 * 13 * t + 3 * np.sin(9 * t + seed)) * np.where(u < 0, 1, -1)) * step(.10, .4, t)) * (1 + .6 * kk["frill"] * perlin(vn, un * .2 + .4, 40, 3, seed + 8))
    if kk.get("lobes"):                                                # lobes that end between the side veins
        g = kk["veins"] * (t * 1.02 - kk["rise"] - kk["sweep"]) + .5 * (u < 0) + .5
        wide = wide * (1 - kk["lobes"] * (1 - np.sin(np.pi * (g - np.floor(g))) ** .55) * step(.04, .15, t) * step(1., .9, t))
    notch = kk.get("notch", 0)                                         # a heart: two lobes reach back beside the stalk
    edge = (wide - np.abs(u)) * (kk["wide"] / 2)                       # in blade lengths, as everything below
    if notch:
        gap = np.abs(u) * kk["wide"] / 2
        edge = np.where(t < notch, np.minimum(edge, gap - .30 * (notch - t) ** .75 * np.clip((notch - t) / .02, 0, 1)), edge)
    e = np.clip(np.abs(u) / np.maximum(wide, 1e-3), 0, 1.2)
    side = np.where(u < 0, 1., 0.)
    n = kk["veins"]
    if kk["run"] == "along":                                           # veins from foot to tip, as in grasses and lilies
        f = e * n + .15 * perlin(un, vn, 3, 4, seed + 2)
        p = f - np.floor(f)
        gap = np.minimum(p, 1 - p) * wide * kk["wide"] / 2 / n
        cross = step(.12, .03, np.abs(perlin(f / 40 % 1, vn, 200, 160, seed + 4))) * .35
        groove = np.sin(np.pi * p)
    else:
        f = n * ((t - notch) / (1 - notch) * 1.02 - kk["rise"] * e - kk["sweep"] * e ** 3) + .5 * side + .12 * perlin(e * .3, vn, 3, 7, seed + 5)
        p = f - np.floor(f)
        gap = np.minimum(p, 1 - p) / n * .8
        d1, d2, _ = cells(((f + side * 20) / 64) % 1, np.clip(e * .9 + .05, 0, 1), 64 * 4, 12, seed + 9)
        cross = (1 - step(.03, .16, d2 - d1))
        groove = np.sin(np.pi * p) ** .7
    thick = .0016 * (1 - .6 * e)
    second = (1 - step(thick * .5, thick * 1.4, gap)) * step(1.03, .9, e) * (.55 if kk["run"] == "along" else 1)
    mid = 1 - step(.5, 1.2, np.abs(u) * kk["wide"] / 2 / kk.get("mid_wide", 1) / (.0058 * (1 - .8 * np.clip(t, 0, 1)) + .0010))
    big, small, grain = fbm(un, vn, 2, 4, 4, seed + 15), fbm(un, vn, 9, 18, 4, seed + 16), fbm(un, vn, 60, 120, 3, seed + 17)
    deep = kk["relief"]
    height = deep * (.9 * groove * step(0, .1, e) - .35 * second - .8 * mid - .12 * cross + .05 * grain) + 1.6 * deep * gaussian_filter(small, 5)
    age = q.get("age", .5)
    col = np.array(kk["young_color"]) * (1 - min(1, age * 2)) + np.array(kk["leaf_color"]) * min(1, age * 2)
    C = np.broadcast_to(np.float32(col), (h, w, 3)) * (1 + .20 * big + .10 * small + .07 * groove + .05 * grain)[..., None]
    pale = np.array(kk["young_color"]) * 1.15 + np.array((.03, .03, .02))
    C = mix(C, pale, np.clip(kk["pale"] * (.5 * second + 1.0 * mid + .15 * cross), 0, 1))
    if kk.get("mid_color"):
        C = mix(C, kk["mid_color"], np.clip(.95 * mid + .75 * second * (1 - .5 * e), 0, 1))
    if kk.get("marble") and q.get("age", 1) < .8 and not q.get("dead"):
        m = step(.10, .30, fbm((f / 24) % 1, e * .5 + .1, 24, 3, 4, seed + 41, .6) + .25 * big)     # paler marks that follow the veins
        C = mix(C, kk["marble"], .8 * m * step(0, .08, e))
    R = kk["rough"] + .08 * small + .05 * grain + .05 * (1 - groove)
    if q.get("yellow"):
        m = np.clip(.55 + .9 * big + .45 * (e - .5) + .5 * (t - .5) - .35 * second, 0, 1)
        C = mix(C, np.float32((.27, .215, .050)) * (1 + .2 * small)[..., None], m)
    if q.get("spots"):
        a, _, g = cells(un, vn, 9, 18, seed + 21)
        a = a + .12 * perlin(un, vn, 30, 60, seed + 23)
        m = step(.26, .14, a) * (g < .16 * q["spots"])
        C, R = mix(C, (.095, .055, .024), .85 * m), R + .25 * m
        C = mix(C, (.24, .21, .06), .5 * step(.40, .28, a) * (g < .16 * q["spots"]) * (1 - m))
    dry = np.zeros_like(u)
    if q.get("tip"):
        dry = step(.045, -.02, (1 - t) * .30 * (1 + 1.5 * (1 - e)) + .07 * fbm(un, vn, 4, 8, 4, seed + 25) - .035 * q["tip"])
        dry = np.maximum(dry, step(.05, -.02, (1 - e) * .35 + .10 * big + .06 * small - .0) * step(.25, .6, t) * q["tip"])
        C = mix(C, (.25, .20, .06), .7 * step(.0, .35, gaussian_filter(dry, 26)))
    if q.get("dead"):
        dry = np.ones_like(u)
    if q.get("tip") or q.get("dead"):
        brown = np.float32(k.get("dry_color", (.155, .096, .046))) * (1 + .45 * big + .35 * small + .30 * grain - .25 * groove)[..., None]
        C, R = mix(C, brown, .96 * dry), R * (1 - dry) + .82 * dry
        height = height + dry * deep * (2.5 * small + .5 * grain + .6 * groove)
    if q.get("dead"):                                                  # dry edges crumble
        edge = edge - .012 * np.clip(.3 + small + grain, 0, 1)
    for a, where in ((1, .46), (0, .70), (1, .30))[:q.get("torn", 0)]:       # a tear runs in from the edge between two veins
        if kk["run"] == "along":
            slit = np.abs(f - (round(n * where) + .5)) * wide * kk["wide"] / 2 / n - .012 * (t - .68) / .32 * (1 + .3 * small)
            there = (side == a) & (t > .68)
        else:
            slit = np.abs(f - .5 * a - (round(n * where) + .5)) / n * .8 - .016 * (e - .38) / .62 * (1 + .4 * small)
            there = (side == a) & (e > .38)
        slit = np.where(there, slit, 1)
        edge = np.minimum(edge, slit)
        C = mix(C, (.15, .105, .04), .85 * step(.006, .0, slit))
    C = C * (1 - .25 * step(.006, .0, edge))[..., None]                # the rim is a little darker and turns down
    height = height - deep * 2 * step(.010, 0, edge)
    alpha = np.clip(edge / (1.2 / h) + .5, 0, 1)
    alpha[(t < 0) | (t > 1)] = 0
    occ = 1 - .30 * second - .25 * mid - .15 * cross
    less = lambda z: z.reshape(H, S, W, S, *z.shape[2:]).mean((1, 3))     # noqa: E731
    return less(C), less(alpha), less(height), less(np.clip(R, .15, 1)), less(occ), kk


def stalks(k, seed):
    """Four upright strips that are laid around stalks: each repeats sideways."""
    out = []
    for i, c in enumerate((k["stalk_color"], np.array(k["stalk_color"]) * (1.1, .85, .7) + np.array((.05, .025, .008)), k.get("dry_color", (.155, .096, .046)), k.get("own_stalk", k["stalk_color"]))):
        y, x = np.mgrid[0:H, 0:W // 4].astype(np.float32)
        u, v = (x + .5) / (W // 4), (y + .5) / H
        line, grain, big = fbm(u, v, 9, 6, 3, seed + 50 * i, .6), fbm(u, v, 20, 160, 3, seed + 50 * i + 1), fbm(u, v, 2, 9, 4, seed + 50 * i + 2)
        bump = np.zeros_like(u)
        if i == 3 and k.get("own_bumps"):                              # a spike of tiny flowers
            a, _, g = cells(u, v, 12, 96, seed + 9)
            bump = step(.5, .1, a)
        C = np.broadcast_to(np.float32(c), u.shape + (3,)) * (1 + .18 * line + .12 * grain + .22 * big + .35 * (bump - .5) * (i == 3 and bool(k.get("own_bumps"))))[..., None]
        h = (.00010 if i != 2 else .0004) * line + .00004 * grain + .0007 * bump
        out.append((C, h, .5 + .3 * (i == 2) + .05 * line, 1 - .4 * (1 - bump) * (bump.any())))
    return out


def sheet(kind):
    import petal
    k = kinds.KINDS[kind]
    global W, H
    W, H = k.get("px", (W, H))
    C, A, N, O = (np.zeros((2 * H, 4 * W) + s, np.float32) for s in ((3,), (), (3,), (3,)))
    wide, seed = [], k.get("paint_seed", 300)
    for i, q in enumerate(k.get("cells", LIFE)[:7]):
        c, a, h, r, o, kk = (getattr(petal, q["paint"]) if "paint" in q else blade)(k, q, seed + 60 * i)
        at = np.s_[(i // 4) * H:(i // 4 + 1) * H, (i % 4) * W:(i % 4 + 1) * W]
        ins = tuple(distance_transform_edt(a < .9, return_distances=False, return_indices=True))
        px = (kk["size"] / H, kk["size"] * kk["wide"] / W)
        C[at], A[at] = srgb(c[ins]), a
        m = normal(gaussian_filter(h[ins], .7), 1.)                    # slopes per pixel, then in meters each way
        m = np.dstack([m[..., 0] / m[..., 2] / px[1], m[..., 1] / m[..., 2] / px[0], np.ones_like(h)])
        N[at] = m / np.linalg.norm(m, axis=-1, keepdims=True) * .5 + .5
        O[at] = np.dstack([o, r[ins], 0 * r])
        rows = []
        for v in np.linspace(0, 1, 33):
            j = np.clip(round((1 - (EDGE + v * (1 - 2 * EDGE))) * H), 6, H - 7)
            on = np.flatnonzero((a[j - 6:j + 7] > .3).any(0))
            rows.append([float(on[0] / W * 2 - 1 - 3 / W), float((on[-1] + 1) / W * 2 - 1 + 3 / W)] if len(on) else [-.02, .02])
        wide.append(rows)
    for i, (c, h, r, o) in enumerate(stalks(k, seed + 900)):
        at = np.s_[H:2 * H, 3 * W + i * W // 4:3 * W + (i + 1) * W // 4]
        C[at], A[at], N[at], O[at] = srgb(c), 1, normal(h, .00012) * .5 + .5, np.dstack([o + 0 * r, r, 0 * r])
    save(C, f"{kind}_leaf_color.png", A), save(N, f"{kind}_leaf_normal.jpg"), save(O, f"{kind}_leaf_orm.jpg")
    json.dump(dict(edge=EDGE, wide=wide), open(os.path.join(HERE, "textures", f"{kind}_leaf.json"), "w"))


if __name__ == "__main__":
    import blade
    blade.sheet(sys.argv[1])                                           # as the module that petal.py knows
