"""Rock and ore: where a mineral lies in the ground, how it was dug away, and how it looks. deposits.py and materials.py take the shapes from here (numpy, in Blender)
and trade/bake.py the surface (torch), from the same functions, so that a vein that sticks out is also a vein in the picture.

spec: ore (the material), place (ground or asteroid), state (whole, half, empty), form (deposit, piece, refined), seed.
"""
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "trade"))
import noise  # noqa: E402

fbm, cells, perlin, step = noise.fbm, noise.cells, noise.perlin, noise.step


def lib(p):
    if isinstance(p, np.ndarray):
        return np
    import torch
    return torch


def vec(p, v):
    if isinstance(p, np.ndarray):
        return np.array(v, p.dtype)
    import torch
    return torch.tensor(v, dtype=p.dtype, device=p.device)


def stack(p, a):
    return np.stack(a, 1) if isinstance(p, np.ndarray) else lib(p).stack(a, 1)


length = lambda v: (v ** 2).sum(1) ** .5                               # noqa: E731
warp = lambda p, size, much, seed: p + much * stack(p, [fbm(p / size, 1, 3, seed + 50 + k) for k in range(3)])     # noqa: E731

# rock that holds the mineral: on a world, and in an asteroid. shape: bed (layers), block (joints), lump (rounded), metal, ice, drift (sand)
HOST = {
    "carbon": (("shale", "bed"), ("carbon", "block")), "copper": (("basalt", "block"), ("stony", "block")), "deuterium": (("ice", "ice"), ("ice", "ice")),
    "field_crystal": (("peridotite", "block"), ("metal", "metal")), "gold": (("andesite", "block"), ("stony", "block")), "ice": (("ice", "ice"), ("ice", "ice")),
    "iron": (("rusty", "metal"), ("metal", "metal")), "platinum": (("gabbro", "bed"), ("metal", "metal")), "quartz": (("granite", "block"), ("stony", "block")),
    "rare_earths": (("carbonatite", "block"), ("carbon", "block")), "sulfur": (("basalt", "lump"), None), "titanium": (("basalt", "drift"), ("stony", "block")),
    "uranium": (("sandstone", "bed"), ("stony", "block")), "none": (("basalt", "block"), ("stony", "block")),
}
HOW = dict(carbon="scoop", copper="drill", deuterium="saw", field_crystal="pick", gold="drill", ice="saw", iron="beam", platinum="drill", quartz="pick", rare_earths="drill", sulfur="scoop", titanium="scoop", uranium="drill", none="drill")
CRYSTALS = ("quartz", "field_crystal")
CUT_Z = .22                                                            # height of the floor that digging leaves


def host(spec):
    return HOST[spec["ore"]][0 if spec["place"] == "ground" else 1]


# ================================================================ shapes: signed distance in meters, negative inside
def convex(p, at, size, seed, n=11, sharp=1.0):
    """A block of rock, bounded by joints."""
    r, L = np.random.default_rng(seed), lib(p)
    q = (p - vec(p, at)) / vec(p, size)
    d = None
    axes = [(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)]
    for k in range(n):
        v = np.array(axes[k], float) * 1.6 + r.normal(size=3) * .55 if k < 6 else r.normal(size=3)
        v /= np.linalg.norm(v)
        e = q @ vec(p, v) - r.uniform(.72, 1.0)
        d = e if d is None else L.maximum(d, e)
    return d * min(size) * sharp


def outcrop(p, spec):
    """The rock before anyone dug: what rises from the ground or from an asteroid's dust."""
    L, seed, (kind, form) = lib(p), spec["seed"], host(spec)
    r = np.random.default_rng(seed)
    q = warp(p, .55, .07, seed)
    big = {"bed": [((0, .10, .30), (1.30, .85, .62)), ((-.35, .25, .62), (.80, .62, .52)), ((.62, .0, .22), (.72, .70, .42))],
           "lump": [((0, .12, .22), (1.25, .95, .72)), ((-.3, .2, .5), (.75, .65, .62))],
           "drift": [((-.25, .45, .35), (.95, .52, .72)), ((.55, .5, .2), (.72, .5, .5))],
           "metal": [((0, .08, .42), (1.05, .82, .88))],
           "ice": [((0, .12, .42), (1.0, .72, .95)), ((.62, .0, .25), (.62, .58, .62)), ((-.68, .1, .22), (.55, .62, .52))]}.get(form) or \
        [((0, .12, .38), (1.0, .80, .82)), ((-.62, .05, .25), (.72, .72, .58)), ((.66, .18, .20), (.68, .72, .52)), ((-.1, .5, .62), (.72, .5, .62))]
    d = None
    for k, (at, size) in enumerate(big):
        if form in ("metal", "lump"):
            e = (length((q - vec(p, at)) / vec(p, size)) - 1) * min(size)
            e = L.maximum(e, convex(q, at, [s * 1.04 for s in size], seed + k * 7, 9))
        else:
            e = convex(q, at, size, seed + k * 7)
        d = e if d is None else (L.minimum(d, e) if form != "lump" else _smin(L, d, e, .18))
    if form in ("block", "metal", "ice", "bed"):                       # it spreads out toward the ground
        d = _smin(L, d, (length((q - vec(p, (0, .10, -.30))) / vec(p, (1.45, 1.10, .50))) - 1) * .50, .10)
    if form in ("block", "bed", "drift"):                              # joints divide it into blocks that stand out unevenly
        g = warp(p, .45, .035, seed + 17)
        near, w = joints(g, (.50, .42, .30) if form != "bed" else (.62, .50, .16), seed + 18)
        near2, w2 = joints(g, (.19, .23, .13), seed + 19)
        d = d + .13 * (w - .5) * step(0, .020, near) + .022 * step(.022, .0, near) + .036 * (w2 - .5) * (w2 > .45) * step(0, .018, near2) + .007 * step(.012, 0, near2)
    if spec["ore"] in CRYSTALS and spec["form"] == "deposit":          # the front fell off and laid the hollow open
        d = L.maximum(d, -(p[:, 1] + .60 + .16 * p[:, 0] ** 2 + .05 * fbm(p / .22, 1, 4, seed + 23)) * .95)
    if form == "bed":                                                  # layers weather back unevenly
        t = bed(p, spec)
        d = d - .045 * (hard(t) - .5) - .02 * perlin(stack(p, [t * 23, p[:, 0] * 1.2, p[:, 1] * 1.2]), seed + 3)
    if form == "metal":                                                # thumbprints melted by air, or by old impacts
        c1, c2, w = cells(q / .23, seed + 5)
        d = d + .045 * step(.75, .1, c1)
    if form == "drift":                                                # a bank of sand against the rock
        x = warp(p, .8, .10, seed + 9)
        sand = x[:, 2] - (.50 - .32 * (x[:, 0] * .8) ** 2 - .42 * (x[:, 1] + .18) ** 2 + .012 * L.sin(x[:, 0] * 31 + 3 * x[:, 1]))
        d = _smin(L, d, sand * .8, .03)
    if form == "lump":                                                 # crusts that ran down a vent
        d = d - .05 * fbm(p / .30, 1, 3, seed + 11)
        vent = length((p - vec(p, (-.20, -.05, 1.05))) * vec(p, (1, 1, .55))) - .17
        d = L.maximum(d, -vent)
    rough = {"ice": .022, "metal": .016, "drift": .02}.get(form, .045)
    d = d - rough * fbm(p / .28, 1, 4, seed + 1) - rough * .8 * (fbm(p / .20, 1, 3, seed + 2, ridged=True) - .6)
    if spec["place"] == "asteroid" and form != "ice":                  # small impacts
        c1, c2, w = cells(p / .40, seed + 21)
        d = d + .05 * step(.34, .05, c1) * (w > .45) - .016 * L.exp(-((c1 - .36) / .05) ** 2) * (w > .45)
    return d


def _smin(L, a, b, k):
    return L.minimum(a, b) - L.maximum(k - abs(a - b), a * 0) ** 2 / (4 * k)


def _hash(seed, *u):
    return (noise.hash3(*(noise._i(noise.floor(x)) for x in u), seed) & 1023) / 1023.


def _families(p, size, seed):
    """Three families of cracks that cross nearly at right angles, as rock breaks: for each, how many blocks along it a point lies."""
    r = np.random.default_rng(seed)
    a = np.linalg.qr(np.array([[1, .45, .08], [-.45, 1, -.10], [-.04, .14, 1]]) + r.normal(size=(3, 3)) * .14)[0]
    u = [p @ vec(p, a[:, k] * np.sign(a[k, k])) / size[k] + r.uniform(0, 9) for k in range(3)]
    row = lambda x, k: (noise.hash3(noise._i(noise.floor(x)), noise._i(noise.floor(x * 0)), noise._i(noise.floor(x * 0)) + k, seed) & 1023) / 1023.     # noqa: E731
    u[0] = u[0] + .9 * row(u[2], 1)                                    # a crack ends where it meets another
    u[1] = u[1] + .9 * row(u[2], 2) + .4 * row(u[0], 3)
    return u


def joints(p, size, seed):
    """Meters to the nearest crack, and a number 0 to 1 for each block."""
    L, u, near = lib(p), _families(p, size, seed), None
    for k in range(3):
        f = u[k] - noise.floor(u[k])
        e = L.minimum(f, 1 - f) * size[k]
        near = e if near is None else L.minimum(near, e)
    return near, _hash(seed, *u)


def fill(p, size, seed, share, wide):
    """What grew in the cracks of `joints`: meters inside a vein, negative outside. share: how many cracks hold any, for each family. Each vein
    swells and pinches, and tapers to a point somewhere in the rock."""
    L, u, best = lib(p), _families(p, size, seed), None
    swell = fbm(p / (.9 * min(size)), 1, 3, seed + 7)
    for k in range(3):
        m = noise.floor(u[k] + .5)
        a, b = [u[i] for i in range(3) if i != k]
        lot, lot2 = _hash(seed + 60 + k, m + .5, a * 0 + .5, a * 0 + .5), _hash(seed + 70 + k, m + .5, a, b)
        reach = fbm(p / (1.6 * max(size)) + lot[:, None] * 37, 1, 2, seed + 80 + k) + .55 * share[k] + .25 * (lot2 - .5) - .22
        w = wide * (.45 + .75 * lot) * (1 + .9 * swell) * step(.0, .30, reach) * (lot2 < .35 + .65 * share[k] ** .5)
        e = w - abs(u[k] - m) * size[k]
        best = e if best is None else L.maximum(best, e)
    return best


def turned(p, a, b):
    """The same points, seen along other axes: cracks that cross the main ones at a slant."""
    ca, sa, cb, sb = math.cos(a), math.sin(a), math.cos(b), math.sin(b)
    return p @ vec(p, [[ca, sa * cb, sa * sb], [-sa, ca * cb, ca * sb], [0, -sb, cb]])


def veins(p, spec, k, wide, layer=None):
    """Ore in the joints that divide the rock, in cracks that branch off at a slant, and in hair-thin ones between them: meters inside, negative outside."""
    L, s, form = lib(p), spec["seed"], host(spec)[1]
    g = warp(p, .45, .035, s + 17) if spec["form"] == "deposit" else p
    g = g + .0035 * k * stack(p, [fbm(p / (.035 * k), 1, 3, s + 170 + i) for i in range(3)])      # walls that broke, not walls that were cut
    d = fill(g, [x * k for x in ((.50, .42, .30) if form != "bed" else (.62, .50, .16))], s + 18, (.85, .75, .55), wide)
    d = L.maximum(d, fill(turned(g, .62, .30), [x * k for x in (.34, .46, .40)], s + 24, (.70, .35, .50), wide * .62))
    return L.maximum(d, fill(turned(g, -.38, .75), [x * k for x in (.15, .21, .17)], s + 29, (.55, .30, .40), wide * .22))


def bed(p, spec):
    """Height through the layers, which lie at a slant and bend a little."""
    return p[:, 2] + .16 * p[:, 0] - .10 * p[:, 1] + .05 * fbm(p / .9, 1, 2, spec["seed"] + 70)


def hard(t):
    """How hard each layer is, 0 to 1."""
    L = lib(t)
    return .5 + .25 * L.sin(t * 41) + .25 * L.sin(t * 97 + 2)


def dug(p, spec):
    """What has been taken out: negative inside."""
    L, state, how = lib(p), spec["state"], HOW[spec["ore"]]
    if state == "whole" or spec["form"] != "deposit":
        return None
    box = lambda at, size: _box(L, p, at, size)                        # noqa: E731
    n = fbm(p / .25, 1, 4, spec["seed"] + 90)
    if how == "scoop":                                                 # bites from a shovel or a bucket
        bites = [((.35, -.62, .45), .42), ((.78, -.45, .42), .40), ((.10, -.75, .28), .36), ((.55, -.25, .70), .36)]
        if state == "empty":
            bites += [((-.35, -.62, .35), .46), ((-.75, -.40, .35), .42), ((.0, -.25, .55), .50), ((.35, .05, .72), .42), ((-.35, -.0, .80), .42), ((.9, 0, .5), .4), ((0, -.3, .12), .40)]
        d = None
        for at, r in bites:
            e = length((p - vec(p, at)) * vec(p, (1, 1, .9))) - r - .04 * n
            d = e if d is None else L.minimum(d, e)
        return L.maximum(d, .05 + .03 * n - p[:, 2])
    if how in ("saw", "beam"):                                         # straight cuts, block by block
        b = [((.60, -.70, .75), (.90, .90, 1.10)), ((.85, -.20, 1.05), (.62, .62, 1.00)), ((.25, -.85, .95), (.5, .62, .95))]
        if state == "empty":
            b += [((-.30, -.60, .80), (1.25, 1.02, 1.16)), ((.05, .02, 1.00), (1.35, .76, 1.28)), ((-.72, .1, 1.1), (.62, .8, .92)), ((.42, .25, 1.12), (.9, .62, .9)), ((.3, -.5, .28), (.9, .6, .5))]
        d = None
        for at, size in b:
            e = box(at, size)
            d = e if d is None else L.minimum(d, e)
        return d + .004 * n
    b = [((.55, -.75, .80), (1.25, 1.05, 1.16)), ((.80, -.15, 1.02), (.80, .62, .90))]      # benches drilled and broken out
    if how == "pick":
        b = [((.34, -.62, .66), (.62, .62, .62))]
    if state == "empty":
        b += [((-.10, -.62, .82), (1.75, 1.15, 1.24)), ((.05, -.05, .95), (1.45, .80, 1.20)), ((.0, -.42, .25), (1.1, .74, .62))] if how == "drill" else [((-.02, -.50, .62), (1.25, .98, .86)), ((.0, -.1, .62), (.9, .62, .66))]
    d = None
    for at, size in b:
        e = box(at, size)
        d = e if d is None else L.minimum(d, e)
    c1, c2, w = cells(p / .19, spec["seed"] + 95)
    return d + .030 * n + (.05 if state == "empty" else .038) * (w - .5) * step(0, .25, c2 - c1)


def _box(L, p, at, size):
    q = abs(p - vec(p, at)) - vec(p, size) / 2
    return L.maximum(L.maximum(q[:, 0], q[:, 1]), q[:, 2])


POCKET = ((.0, -.48, .60), (.60, .46, .42))                            # where crystals grew: a hollow in the front


def pocket(p, spec):
    q = warp(p, .25, .05, spec["seed"] + 31)
    return (length((q - vec(p, POCKET[0])) / vec(p, POCKET[1])) - 1) * .40


def body(p, spec):
    """How much ore there is around a point, 0 to 1: rich at the front of the rock and gone toward its rims."""
    if spec["form"] != "deposit":
        return p[:, 0] * 0 + 1
    q = warp(p, .6, .12, spec["seed"] + 41)
    at, size = {"sulfur": ((0, .0, .55), (1.1, .9, .8)), "ice": ((0, 0, .5), (3, 3, 3)), "iron": ((0, 0, .5), (3, 3, 3)), "deuterium": ((.05, -.3, .55), (1.1, .9, .8)),
                "platinum": ((.25, -.15, .5), (1.75, 1.35, .9) if spec["place"] == "ground" else (1.1, .9, .8))}.get(spec["ore"], ((.05, -.42, .56), (.95, .72, .62)))
    return step(1.05, .62, length((q - vec(p, at)) / vec(p, size)))


def vein(p, spec):
    """The ore itself: 1 in a vein, 0 in bare rock, soft only at its rim."""
    L, o, s, f = lib(p), spec["ore"], spec["seed"], spec["form"]
    if o == "none":
        return p[:, 0] * 0
    k = 1.0 if f == "deposit" else .42                                 # pieces show the same veins closer together
    q = warp(p, .22 * k, .05 * k, s + 33)
    if o in ("copper", "gold"):
        v = step(-.0008, .0022, veins(p, spec, k, (.021 if o == "copper" else .020) * (1 if f == "deposit" else .55)))
    elif o == "platinum":
        t = bed(p, spec) if f == "deposit" else q[:, 2] + 10 * 0
        v = (step(.13, .10, abs(t - .50)) if f == "deposit" else step(-.25, .0, fbm(q / .05, 1, 2, s + 36)))
    elif o == "uranium":
        t = bed(p, spec)
        v = step(-.0008, .0022, veins(p, spec, k, .019 * (1 if f == "deposit" else .55)))
        if f == "deposit":                                             # and along one layer, thick here and gone there
            v = L.maximum(v, step(-.001, .003, .034 * step(-.25, .35, fbm(p / .30, 1, 3, s + 35)) - abs(t - .52)))
    elif o == "rare_earths":
        c1, c2, w = cells(q / (.17 * k), s + 34)
        v = step(.02, .10, c2 - c1) * (w > .42)
    elif o == "titanium":
        v = step(.0, .12, fbm(q / (.16 * k), 1, 3, s + 35)) if f != "deposit" or spec["place"] == "asteroid" else p[:, 0] * 0 + 1
    elif o == "carbon":
        v = (step(.45, .6, hard(bed(p, spec) * 1.0 + .3)) if spec["place"] == "ground" and f == "deposit" else p[:, 0] * 0 + 1)
    elif o == "deuterium":
        t = bed(p, spec) if f == "deposit" else q[:, 2]
        v = step(.05, .75, lib(p).sin(t * (26 if f == "deposit" else 90) + 2 * fbm(q / .2, 1, 2, s + 39)) + .9 * fbm(q / .07, 1, 4, s + 38))
    elif o == "sulfur":
        v = step(-.28, -.05, fbm(q / .34, 1, 3, s + 35) + .25 * (p[:, 2] - .4))
    elif o in CRYSTALS:
        v = step(.045, .01, abs(pocket(p, spec))) if f == "deposit" else p[:, 0] * 0
    else:
        v = p[:, 0] * 0 + 1
    return v * body(p, spec)


def ground(p, spec):
    """The finished shape: rock, ore that stands out of it, and what was dug away."""
    L, o = lib(p), spec["ore"]
    d = outcrop(p, spec)
    if o not in ("ice", "iron", "carbon", "titanium"):
        v = vein(p, spec)
        d = d - {"copper": .022, "gold": .006, "sulfur": .035, "uranium": .016, "rare_earths": .014, "platinum": .035 if spec["place"] == "ground" else .006, "deuterium": .012}.get(o, 0) * v
    if o in CRYSTALS:
        d = L.maximum(d, -pocket(p, spec))
    e = dug(p, spec)
    if e is not None:
        d = L.maximum(d, -e)
        if spec["state"] == "empty":                                   # a floor of broken rock inside the pit
            rim = length((p - vec(p, (0, -.3, .0))) * vec(p, (.8, 1, 1))) - 1.0
            d = L.minimum(d, L.maximum(p[:, 2] - .03 - .05 * fbm(p / .22, 1, 3, 91), rim))
    return d


# ================================================================ how it looks (torch only)
def rock(s):
    """Recipe for bake.py."""
    import torch
    spec, p = s.spec, s.p
    ten = lambda c: torch.tensor(c, dtype=p.dtype, device=p.device)    # noqa: E731
    mix = lambda a, b, t: a + (b - a) * t[..., None]                   # noqa: E731
    full = lambda c: ten(c).expand(len(p), 3).clone()                  # noqa: E731
    one = torch.ones(len(p), device=p.device)
    kind, form = host(spec) if not spec.get("host") else (spec["host"], "block")
    seed, asteroid, piece = spec["seed"], spec["place"] == "asteroid", spec["form"] != "deposit"
    f = lambda size, o=4, k=0, **a: fbm(p / size, 1, o, seed + k, **a)     # noqa: E731
    big, mid, fine = f(.45, 4, 101), f(.06, 5, 102), f(.005, 3, 103)
    e = dug(p, spec)
    cut = one * (float(spec.get("fresh") or (.75 if piece else 0))) if e is None else step(.035, .012, abs(e)) * step(.05, .09, p[:, 2] + .03 * mid)
    if e is not None and spec["state"] == "empty":
        cut = cut * .8
    speck1, speck2, w = cells(warp(p, .02, .002, seed) / .0045, seed + 104)
    grain = step(0, .25, speck2 - speck1)
    crack = step(.90, .985, f(.16, 4, 105, ridged=True)) + .6 * step(.92, .99, f(.05, 3, 106, ridged=True))
    H = 5.5 * mid + 3.0 * f(.05, 5, 109, ridged=True) + .75 * f(.012, 4, 107) + .16 * f(.0025, 2, 108)
    R, M = one * .88 + .05 * mid, one * 0

    def grains(colors, shares):
        """Minerals side by side, as in real rock."""
        c, at = full(colors[-1]), 0
        for col, sh in zip(colors, shares):
            c = torch.where(((w >= at) & (w < at + sh))[:, None], ten(col), c)
            at += sh
        return c * (.80 + .25 * grain + .12 * fine)[:, None]

    if kind == "basalt":
        C = grains([(.050, .050, .052), (.075, .072, .068), (.034, .036, .034), (.10, .095, .085)], [.5, .3, .15, .05])
        hole1, hole2, hw = cells(p / .016, seed + 110)
        ves = step(.30, .18, hole1) * (hw > .55) * step(-.3, .2, f(.2, 2, 111))
        C, H = C * (1 - .6 * ves)[:, None], H - 3.0 * ves
    elif kind == "andesite":
        C = grains([(.095, .078, .070), (.12, .105, .095), (.055, .048, .045), (.22, .21, .19)], [.45, .33, .14, .08])
    elif kind == "peridotite":
        C = grains([(.040, .046, .030), (.065, .078, .038), (.022, .022, .022), (.10, .12, .055)], [.4, .3, .22, .08])
        R = R - .15 * (w > .9)
    elif kind == "gabbro":
        t = bed(p, spec) if not piece else p[:, 2]
        C = grains([(.060, .058, .055), (.20, .19, .175), (.028, .028, .029), (.12, .115, .10)], [.42, .26, .22, .10]) * (.72 + .55 * step(-.2, .6, torch.sin(t * 60) + .5 * mid))[:, None]
    elif kind == "granite":
        C = grains([(.33, .30, .27), (.25, .175, .145), (.42, .41, .39), (.035, .033, .033)], [.38, .24, .24, .14])
    elif kind == "carbonatite":
        C = grains([(.40, .29, .18), (.30, .20, .12), (.48, .40, .30), (.10, .055, .035)], [.4, .28, .22, .10])
    elif kind == "sandstone":
        t = bed(p, spec) if not piece else p[:, 2] + .04 * big
        C = mix(full((.33, .195, .105)), full((.44, .31, .19)), step(-.5, .7, torch.sin(t * 74) + .6 * torch.sin(t * 190 + 1) + .4 * mid)) * (.82 + .22 * grain + .15 * fine)[:, None]
        H = H + .9 * torch.sin(t * 310) + .25 * grain
    elif kind == "shale":
        t = bed(p, spec) if not piece else p[:, 2]
        C = mix(full((.155, .145, .13)), full((.25, .235, .20)), step(-.5, .7, torch.sin(t * 88) + .5 * mid)) * (.88 + .15 * fine)[:, None]
        H = H + 2.2 * step(.0, .9, torch.sin(t * 260 + 2 * mid))
    elif kind == "stony":                                              # a chondrite: round grains that are older than any planet
        r1, r2, rw = cells(warp(p, .02, .0015, seed) / .0075, seed + 112)
        ball = step(.42, .34, r1) * (rw > .35)
        C = mix(grains([(.120, .105, .088), (.085, .075, .064), (.16, .14, .115)], [.5, .3, .2]), full((.20, .175, .145)) * (.55 + .9 * rw)[:, None], .7 * ball)
        H = H + .35 * ball
        fleck = (w > .985) * 1.0
        C, M, R = mix(C, full((.30, .285, .26)), fleck), fleck * .9, R - .35 * fleck
    elif kind == "carbon":
        C = grains([(.016, .0155, .015), (.024, .023, .021), (.010, .010, .010), (.060, .056, .050)], [.5, .3, .15, .05])
    elif kind in ("metal", "rusty"):
        C, M, R = full((.255, .240, .222)) * (1 + .22 * big + .16 * mid)[:, None], one * .92, one * .50 + .14 * mid + .05 * fine
        H = 2.0 * f(.05, 4, 113) + .25 * f(.006, 3, 114)
        scale = step(-.25, .35, f(.10, 5, 115)) * (1 - cut)            # dark skin from heat or from space
        C, M, R = mix(C, full((.048, .043, .040)), .80 * scale), M - .45 * scale, R + .18 * scale
        if kind == "rusty":
            rust = step(-.30, .40, f(.14, 6, 116) + .25 * (1 - s.a)) * (1 - .93 * cut)
            C = mix(C, mix(full((.155, .054, .018)), full((.26, .115, .035)), step(-.2, .5, f(.02, 4, 117))) * (1 + .4 * fine)[:, None], .94 * rust)
            M, R, H = M * (1 - .92 * rust), R + (.90 - R) * rust, H + .7 * rust * f(.004, 3, 118)
        lines = crystal_lines(p, s.n, seed)                            # long straight crystals, seen only where it was cut
        cc = full((.40, .39, .375)) * (.90 + .13 * lines + .10 * mid)[:, None]
        C, R, M, H = mix(C, cc, cut), R * (1 - cut) + cut * (.40 + .07 * lines + .10 * f(.03, 4, 142)), M + (1 - M) * cut, H * (1 - .92 * cut) + .02 * cut * lines
    elif kind == "ice":
        cloud = step(-.35, .45, f(.16, 5, 119))
        C = mix(full((.30, .46, .55)), full((.64, .73, .77)), cloud) * (1 + .06 * fine)[:, None]
        b1, b2, bw = cells(warp(p, .05, .008, seed) / .020, seed + 120)     # bubbles and flaws
        C = mix(C, full((.80, .87, .90)), .6 * step(.20, .08, b1) * (bw > .6))
        plane = step(.03, .0, abs(fbm(p / .30, 1, 2, seed + 121))) + step(.025, .0, abs(fbm(p / .17, 1, 2, seed + 122)))
        C = mix(C, full((.86, .92, .94)), (.55 * plane).clamp(0, 1))
        shell = f(.035, 4, 129, ridged=True)                           # where it broke: curved steps, and white bruises
        C = mix(C, full((.84, .89, .91)), .55 * cut * step(.80, .97, shell))
        R, H = .20 + .30 * cloud + .05 * fine, 1.6 * mid + .30 * f(.012, 3, 107) + 2.0 * cut * shell
        frost = step(.1, .7, f(.05, 5, 123) + .9 * (s.n[:, 2] - .35)) * (1 - .9 * cut)
        C, R, H = mix(C, full((.80, .85, .88)), .85 * frost), R + (.82 - R) * frost, H + .6 * frost * f(.0016, 2, 124)
        grit = step(.34, .62, f(.20, 6, 125) + .15 * (1 - s.a)) * (1 - cut)
        C, R = mix(C, full((.075, .062, .050)), .75 * grit), R + (.9 - R) * .7 * grit
        crack = crack * .35
    if kind != "ice":
        C = C * (1 - .45 * crack.clamp(0, 1))[:, None]
    H = H - 2.5 * crack * (1 - .8 * cut)
    if kind not in ("metal", "rusty", "ice"):                          # weathered skin outside, clean rock where it broke
        skin = (1 - cut) * step(-.6, .3, f(.12, 5, 126))
        tint = (.165, .155, .145) if asteroid else {"basalt": (.085, .070, .058), "granite": (.24, .205, .165), "sandstone": (.24, .135, .075), "shale": (.17, .155, .13)}.get(kind, (.13, .105, .080))
        if kind == "carbon":
            tint = (.030, .028, .026)
        C = mix(C, full(tint) * (.9 + .35 * mid + .2 * fine)[:, None], .55 * skin)
        C = C * (1 + .28 * cut)[:, None]
        H = H * (1 - .35 * cut) + cut * 2.2 * f(.05, 4, 127, ridged=True)
    how = HOW[spec["ore"]]
    if e is not None and how == "drill":                               # halves of drill holes in the broken face
        side = step(.55, .8, abs(s.n[:, 1])) + step(.55, .8, abs(s.n[:, 0]))
        x = torch.where(abs(s.n[:, 1]) > abs(s.n[:, 0]), p[:, 0], p[:, 1])
        q = (x / .135 + .5) - (x / .135 + .5).floor() - .5
        half = (1 - (q * .135 / .017) ** 2).clamp(min=0) ** .5 * cut * side.clamp(0, 1) * step(-.45, -.2, f(.5, 2, 128))
        H, C = H - 13 * half, mix(C, full((.30, .285, .265)) * (.7 + .3 * C.mean(1, keepdim=True) / .2).clamp(0, 1.3), .35 * step(.2, .6, half))
    if e is not None and how in ("saw",):                              # strokes of the saw
        x = p[:, 2] + .35 * p[:, 0] + .006 * mid
        H = H * (1 - .8 * cut) + cut * .8 * (torch.sin(x * 520) * .5 + torch.sin(x * 131 + 1))
        R = R + (.34 - R) * cut * .7
    if e is not None and how == "beam":                                # a beam leaves the metal drawn down in uneven runs, and a heat tint at the rim
        x = torch.where(abs(s.n[:, 0]) > abs(s.n[:, 1]), p[:, 1], p[:, 0]) + .10 * (p[:, 2] - .5) ** 2
        run = fbm(torch.stack([x / .016, p[:, 2] / .30, x * 0], 1), 1, 4, seed + 143)
        H = H + cut * (1.1 * run * (abs(s.n[:, 2]) < .7) + .5 * f(.03, 4, 144))
        C = C * (1 - .16 * cut * step(.0, .5, -run) * (abs(s.n[:, 2]) < .7))[:, None]
        deep = abs(outcrop(p, spec)) + .012 * mid + .010 * big          # at the rim blue, then straw, then bare metal
        C = mix(C, C * full((1.04, .86, .62)), .65 * cut * step(.085, .045, deep))
        C = mix(C, C * full((.66, .78, 1.02)), .60 * cut * step(.040, .012, deep))

    # ---------------------------------------------------------------- the ore
    o, v = spec["ore"], vein(p, spec)
    near = step(0, .9, v + .5 * body(p, spec) * step(.1, .7, f(.05, 5, 130))) if o in ("copper", "uranium", "sulfur", "rare_earths") else v
    if o == "copper":
        green = near * step(-.30, .25, f(.03, 5, 131) + .2) * (1 - .30 * cut)
        gc = mix(full((.045, .22, .145)), full((.12, .40, .30)), step(-.4, .5, f(.008, 4, 132)))
        blue = step(.25, .45, f(.06, 4, 133))
        gc = mix(gc, full((.025, .085, .30)), .8 * blue)
        C, R, M, H = mix(C, gc * (1 + .25 * fine)[:, None], .92 * green), R + (.80 - R) * green, M * (1 - green), H + 1.3 * green * (.6 + f(.004, 3, 134))
        red = v * step(-.02, .22, f(.022, 5, 135) + .12 * cut)
        cc = mix(full((.56, .215, .105)), full((.20, .075, .050)), step(-.45, .25, f(.02, 4, 136)) * (1 - .45 * cut)) * (1 + .15 * fine)[:, None]
        C, R, M, H = mix(C, cc, red), R + (.44 + .15 * mid - R) * red, M + (.97 - M) * red, H + red * (2.2 + 1.5 * f(.009, 4, 137))
    elif o == "gold":
        q = full((.62, .595, .55)) * (.85 + .10 * f(.02, 4, 138) + .12 * fine)[:, None]     # veins of milky quartz
        iron = step(.25, .6, f(.035, 5, 139))
        q = mix(q, full((.33, .15, .050)), .7 * iron)
        C, R, M, H = mix(C, q, v), R + (.42 - R) * v, M * (1 - v), H + v * (1.0 + 1.4 * f(.010, 3, 140))
        leaf = step(.50, .80, v) * step(.04, .09, f(.020, 5, 141, gain=.55) + .30 * f(.07, 2, 142))
        C, R, M, H = mix(C, full((1.0, .66, .20)) * (1 + .06 * fine)[:, None], leaf), R + (.26 - R) * leaf, M + (1 - M) * leaf, H + leaf * (1.1 + 1.0 * f(.004, 3, 143))
    elif o == "platinum":
        g1, g2, gw = cells(warp(p, .02, .004, seed) / .0085, seed + 144)
        bleb = v * step(.46, .36, g1) * (gw > .45)
        dark = v * (1 - bleb)
        C = mix(C, full((.018, .018, .020)) * (1 + .5 * grain)[:, None], .8 * dark)
        R = R - .35 * dark
        col = torch.where((gw > .80)[:, None], ten((.46, .36, .20)), ten((.60, .59, .57)))
        C, R, M, H = mix(C, col * (1 + .1 * fine)[:, None], bleb), R + (.27 - R) * bleb, M + (1 - M) * bleb, H + .9 * bleb
    elif o == "uranium":
        b1, b2, bw = cells(warp(p, .03, .006, seed) / .020, seed + 145)     # black ore in rounded, grape-like crusts
        C, R, H = mix(C, full((.014, .0135, .014)) * (1 + .5 * b1)[:, None], v), R + (.30 + .2 * b1 - R) * v, H + v * 5 * (1 - b1 ** 2).clamp(min=0)
        y = near * (1 - .9 * v * step(-.2, .2, f(.03, 4, 146))) * step(-.12, .30, f(.045, 6, 147) + .10)
        yc = mix(full((.60, .47, .035)), full((.42, .50, .055)), step(-.1, .5, f(.05, 3, 148))) * (1 + .3 * fine)[:, None]
        C, R, H = mix(C, yc, .93 * y), R + (.90 - R) * y, H + .7 * y * f(.003, 3, 149)
    elif o == "rare_earths":
        g1, g2, gw = cells(warp(p, .05, .01, seed) / .030, seed + 150)
        col = torch.where((gw > .62)[:, None], ten((.22, .30, .15)), torch.where((gw > .25)[:, None], ten((.52, .255, .19)), ten((.40, .17, .11)))) * (.82 + .25 * f(.006, 3, 151) + .25 * grain)[:, None]
        C, R, H = mix(C, col, .95 * v), R + (.40 - R) * v, H + v * 3.0 * step(.0, .2, g2 - g1)
    elif o == "titanium":
        if spec["place"] == "ground" and form == "drift" or spec.get("sand"):
            sand = one if spec.get("sand") else step(-.02, .03, .62 - .32 * (p[:, 0] * .8) ** 2 - .42 * (p[:, 1] + .18) ** 2 - p[:, 2] + .03 * mid) * step(.16, .06, p[:, 1] - .15 + .2 * mid)
            t1, t2, tw = cells(p / .0016, seed + 152)
            sc = mix(full((.022, .020, .024)), full((.065, .052, .075)), step(.3, 1, tw))
            glint = (tw > .90) * step(.5, .2, t1)
            stain = step(.2, .6, torch.sin(p[:, 2] * 55 + 4 * big) + .5 * mid)
            sc = mix(sc, full((.115, .095, .078)) * (.7 + .5 * tw)[:, None], .28 * stain * (1 - cut))
            sc = mix(sc, full((.34, .28, .42)), .9 * glint)
            C, R, M, H = mix(C, sc, sand), R + (.62 - .40 * glint - R) * sand, M + .75 * glint * sand, H * (1 - sand) + sand * (.9 * torch.sin(p[:, 0] * 120 + 9 * f(.3, 2, 153) + 30 * p[:, 1]) * (1 - cut) + .7 * (1 - t1))
        if spec["place"] == "asteroid" or piece and not spec.get("sand"):
            pl = step(.35, .75, abs(torch.sin((p @ ten((.6, .5, .62))) * 900 + 9 * mid + 5 * big)))
            C, R, M, H = mix(C, full((.055, .046, .064)) * (1 + .4 * fine)[:, None], v), R + (.30 + .15 * pl - R) * v, M + .8 * v, H + v * (.25 * pl + .5)
    elif o == "carbon":
        c1, c2, cw = cells(warp(p, .03, .006, seed) / .016, seed + 154)
        soft = full((.0085, .0082, .0080)) * (1 + 1.2 * cw * (1 - c1))[:, None]
        shine = (cw > .82) * step(.1, .3, c2 - c1)
        C, R, H = mix(C, soft, .96 * v), R + (.93 - .58 * shine - R) * v, H + v * 5.0 * (1 - c1)
    elif o == "deuterium":
        band = full((.17, .32, .43)) * (1 + .35 * mid + .2 * big)[:, None]
        C, R, H = mix(C, band, .72 * v), R + (.12 - R) * v * .85, H - 1.0 * v
        bub1, bub2, bw2 = cells(p / .008, seed + 155)
        C = mix(C, full((.60, .74, .82)), .7 * v * step(.26, .16, bub1) * (bw2 > .7))
    elif o == "sulfur":
        g1, g2, gw = cells(warp(p, .03, .006, seed) / .011, seed + 156)
        col = mix(full((.72, .56, .035)), full((.80, .70, .22)), step(-.4, .5, f(.05, 4, 157)))
        col = mix(col, full((.50, .17, .020)), .75 * step(.30, .62, f(.16, 4, 158) + .35 * step(.35, .1, lib(p).sqrt((p[:, 0] + .2) ** 2 + (p[:, 1] + .05) ** 2))))
        col = col * (.72 + .34 * step(0, .3, g2 - g1) + .15 * fine)[:, None]
        cover = near * step(-.55, -.2, f(.09, 5, 159))
        C, R, H = mix(C, col, .97 * cover), R + (.58 - .25 * (gw > .7) - R) * cover, H + cover * 3.2 * (1 - g1)
    elif o in CRYSTALS:
        wall = v if o == "quartz" else v * .8
        d1, d2, dw = cells(p / .009, seed + 160)                       # the pocket is lined with small crystals
        lin_ = full((.60, .58, .55)) if o == "quartz" else full((.050, .036, .072))
        C, R, H = mix(C, lin_ * (.7 + .5 * dw)[:, None], .9 * wall), R + (.22 + .25 * dw - R) * wall, H + wall * 4.5 * (1 - d1)
        if o == "field_crystal" and kind != "metal":                   # metal drawn into the rock around it
            th = step(.90, .97, f(.05, 3, 161, ridged=True)) * body(p, spec)
            C, M, R = mix(C, full((.34, .33, .35)), th), M + th * .9, R - .4 * th

    # ---------------------------------------------------------------- dust lies where nothing washes it off
    if not piece:
        up = s.n[:, 2]
        d = step(.45, .95, up + .25 * mid) * step(-.35, .35, f(.16, 5, 162) + (.25 if asteroid else 0)) + step(.16, -.02, p[:, 2] + .05 * mid) * .9
        d = (d * (.75 if kind not in ("ice",) else .30)).clamp(0, .96) * (1 - .55 * cut * step(.2, .4, p[:, 2]))
        dc = {"carbon": (.030, .028, .026), "ice": (.30, .31, .32), "metal": (.085, .078, .072)}.get(kind, (.125, .115, .105)) if asteroid else \
            {"ice": (.66, .72, .76), "sandstone": (.36, .21, .115), "basalt": (.075, .066, .058), "rusty": (.17, .095, .052), "carbonatite": (.36, .25, .155), "granite": (.27, .22, .165), "shale": (.20, .18, .15)}.get(kind, (.14, .115, .088))
        g1, g2, gw = cells(p / .006, seed + 163)
        C = mix(C, full(dc) * (.80 + .30 * gw + .2 * fine)[:, None], d)
        R, M, H = R + (.94 - R) * d, M * (1 - d), H * (1 - .6 * d) + d * 1.1 * (1 - g1)
    return C.clamp(.002, .95), R.clamp(.06, 1), M.clamp(0, 1), H


def crystal_lines(p, n, seed):
    """Bands in three directions, as in iron that cooled one degree in a thousand years."""
    import torch
    out = torch.zeros(len(p), device=p.device)
    for k, v in enumerate(((.82, .57, 0.0), (-.55, .60, .58), (.10, -.72, .69))):
        t = p @ torch.tensor(v, dtype=p.dtype, device=p.device)
        u = p @ torch.tensor((v[1], -v[2], v[0]), dtype=p.dtype, device=p.device)
        i = t / .0042
        b = i - i.floor()
        h = noise.hash3(i.floor().long(), (u / .16 + .37 * i.floor()).floor().long(), i.long() * 0 + k, seed)
        on = (h & 255) / 255
        out = torch.where((b > .18) & (on > .58), .35 + .65 * ((h >> 8 & 255) / 255), out)
    return out
