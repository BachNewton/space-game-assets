"""Paints the models that kit.py built: one set of textures for each, worked out at every texel from what the surface is, how near an edge it lies,
how much light reaches it and what is printed there. Runs on the graphics card.

    python bake.py <folder>          paints everything in it that waits for paint, and what arrives meanwhile (make.py does this)

One painter works for all kinds, outside the queue of Blender runs: the first model takes half a minute, because the card's programs are compiled then, and each later one 5 to 15 s.
A second painter ends at once. To end a painter, create an empty file `stop` in <folder>: it ends at the next step of its work and puts the model back in line.
No painter starts until that file is deleted. Never end one by force: it may hang on the graphics card for long, and keeps every other painter out meanwhile. kit.py marks a model that waits with <name>.todo; one that fails gets <name>.failed.

A recipe is a function of the points that gives linear color, roughness, metalness and height in millimeters. Settings that all know: color, rough.
"""
import json
import math
import msvcrt
import os
import struct
import sys
import tempfile
import time

import cv2
import numpy as np
import torch
from PIL import Image, ImageDraw
from scipy.spatial import cKDTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "tools"))
import art  # noqa: E402
import noise  # noqa: E402
from check_set import load, values  # noqa: E402

D = "cuda" if torch.cuda.is_available() else "cpu"
step, fbm, cells, perlin = noise.step, noise.fbm, noise.cells, noise.perlin
OWN = ("glass", "light", "screen", "flame")
ten = lambda a, t=torch.float32: torch.as_tensor(np.asarray(a), dtype=t, device=D)     # noqa: E731
lin = lambda c: torch.where(c <= .04045, c / 12.92, ((c + .055) / 1.055).clamp(min=0) ** 2.4)     # noqa: E731
mix = lambda a, b, t: a + (b - a) * t[..., None]                       # noqa: E731
_marks = {}


def scratches(uv, size, n, length, seed, width=1):
    """Fine scratches from a tiling picture `size` meters wide, 0 to 1."""
    key = (n, length, seed, width)
    if key not in _marks:
        N, r = 2048, np.random.default_rng(seed)
        im = Image.new("L", (N, N))
        d = ImageDraw.Draw(im)
        for _ in range(n):
            x, y, a, l, b, v = *r.uniform(0, N, 2), r.uniform(0, math.pi), r.exponential(length) * N, r.uniform(-.3, .3), int(r.uniform(50, 255))
            p = [(x + math.cos(a + b * t) * l * t, y + math.sin(a + b * t) * l * t) for t in (0, .25, .5, .75, 1)]
            for ox in (-N, 0, N):
                for oy in (-N, 0, N):
                    d.line([(q + ox, s + oy) for q, s in p], fill=v, width=width)
        _marks[key] = ten(np.asarray(im)) / 255
    t = _marks[key]
    N = t.shape[0]
    i = ((uv / size) % 1 * N).long().clamp(0, N - 1)
    return t[i[:, 1], i[:, 0]]


class At:
    """What a recipe may ask about its texels: p point, n normal, e meters to the nearest edge that sticks out, a light that reaches it (0 to 1)."""
    def __init__(s, p, n, e, a, spec, look):
        s.p, s.n, s.e, s.a, s.spec, s.look = p, n, e, a, spec, look
        s.seed, s.wear, s.dirt = look["seed"] * 131 + 7, spec.get("wear", look["wear"]), spec.get("dirt", look["dirt"])
        ax = n.abs().argmax(1)
        s.ax = ax
        u = torch.where(ax == 0, p[:, 1], p[:, 0])
        v = torch.where(ax == 2, p[:, 1], p[:, 2])
        s.uv = torch.stack([u, v], 1)
        s.color = ten(spec["color"])
        s.touched = None
        if look.get("contact"):                                        # where hands, straps, floors and other crates touch: (x, y, z, radius, how much)
            t = torch.zeros(len(p), device=D)
            for x, y, z, r, k in look["contact"]:
                t = torch.maximum(t, k * torch.exp(-((p - ten((x, y, z))) ** 2).sum(1) / (r * r)))
            s.touched = (t * (.50 + .70 * s.wear) + .26 * s.f(.045, 4, 131) - .22).clamp(0, 1) * step(0, .05, s.const(s.wear))

    def worn_edge(s, reach=.010):
        """0 to 1: how much an edge lost. A patch where the thing is touched, widest in its middle, that breaks up and ends; None where nobody said what touches it."""
        if s.touched is None:
            return None
        q = s.touched * torch.exp(-s.e / (reach * (.25 + 1.3 * s.touched)))
        return (q + (.26 * s.f(.013, 4, 133, gain=.55) + .08 * s.f(.0018, 2, 135)) * step(.08, .34, q)).clamp(0, 1)

    def smudge(s):
        """Scuffs and grime low on the sides, and where hands work the locks (look: smudge = height in meters, and points as in contact)."""
        if not s.look.get("smudge") or s.dirt <= 0:
            return s.const(0), s.const(0)
        high, points = s.look["smudge"]
        side = step(.8, .4, s.n[:, 2].abs())
        low = side * step(high, 0, s.p[:, 2] + .5 * high * s.f(.09, 4, 141))
        t = low * (.55 + .6 * s.f(.03, 5, 143))
        for x, y, z, r, k in points:
            t = torch.maximum(t, side * k * torch.exp(-((s.p - ten((x, y, z))) ** 2).sum(1) / (r * r)) * (.8 + .5 * s.f(.02, 4, 145)))
        scuff = (scratches(s.uv, .7, 90, .045, 17, 3) * step(-.1, .5, s.f(.08, 3, 147)) * (.25 + low)).clamp(0, 1)
        return ((.72 + .5 * s.dirt) * t).clamp(0, .85), scuff * (.65 + .4 * s.wear)

    def get(s, k, d=None):
        return s.spec.get(k, d)

    def f(s, size, oct=4, seed=0, **k):
        """Noise with features of `size` meters."""
        return fbm(s.p / size, 1.0, oct, s.seed + seed, **k)

    def flat(s, c=None):
        return (s.color if c is None else ten(c)).expand(len(s.p), 3).clone()

    def const(s, v):
        return torch.full((len(s.p),), float(v), device=D)

    def chips(s, width, seed=0):
        """Where the coat is gone: along edges, more on some than on others, and a few spots elsewhere."""
        if s.wear <= 0:
            return s.const(0)
        worn = s.worn_edge()
        if worn is not None:
            spots = step(.60 - .12 * s.wear, .66 - .12 * s.wear, s.f(.022, 5, seed + 41, gain=.62)) * step(.3, .8, s.wear) * step(.02, .30, s.f(.16, 3, seed + 45))
            return torch.maximum(step(.16, .50, worn), spots)
        big, small = s.f(.09, 3, seed + 31), s.f(.006, 4, seed + 37)
        reach = width * (.10 + 2.6 * s.wear * step(-.35, .75, big)) * (1 + 1.5 * small)
        edge = 1 - step(reach * .8, reach * 1.1 + 1e-5, s.e)
        spots = step(.50 - .16 * s.wear, .56 - .16 * s.wear, s.f(.022, 5, seed + 41, gain=.62)) * step(.15, .5, s.wear)
        return torch.maximum(edge, spots)

    def grime(s, seed=0):
        """Dirt: in corners, and in soft clouds."""
        c = step(.06, .60, 1 - s.a + .30 * s.f(.03, 4, seed + 51))
        return (s.dirt * (.85 * c + .30 * step(-.1, .6, s.f(.15, 5, seed + 57)))).clamp(0, 1)


DUST = (.070, .058, .045)


# ================================================================ recipes
def metal(s):
    """Bare metal. brush: direction of its grain (x, y or z); hammer: size of the dents; tint: color of its tarnish; heat: bluish bands from fire;
    patina: color of a crust that grew in from the edges."""
    c, r = s.flat(), s.const(s.get("rough", .32))
    q = s.p.clone()
    b = s.get("brush")
    h = .004 * s.f(.004, 3)
    if b:
        q[:, "xyz".index(b)] *= .02
        g = fbm(q / .0006, 1, 3, s.seed)
        h, r, c = h + .006 * g, r + .05 * g, c * (1 + .05 * g)[:, None]
    else:
        r = r + .05 * s.f(.02, 4, 3)
    ham = s.get("hammer")
    if ham:
        d1, d2, w = cells(s.p / ham, s.seed)
        dent = (1 - d1 * 1.25).clamp(min=0) ** 1.5
        h = h - s.get("dent", .5) * dent + .06 * s.f(.01, 3, 5)
        r, c = r + .10 * (w - .5), c * (.92 + .16 * w)[:, None]
    t = (s.get("tarnish", .25) * (.6 * step(-.3, .6, s.f(.05, 5, 9)) + .9 * step(.1, .7, 1 - s.a))).clamp(0, 1)
    t = t * (1 - .8 * (1 - step(0, .003, s.e) if s.touched is None else step(.05, .5, s.worn_edge(.014))))
    c, r = mix(c, s.flat(s.get("tint", [x * .35 for x in s.spec["color"]])), t), r + .22 * t
    m = 1 - .45 * t * s.get("dull", 1)
    if s.get("heat"):
        x = s.f(.12, 3, 17) + .25 * s.f(.02, 3, 19)
        hue = torch.stack([.55 + .45 * torch.cos(6 * x + 0), .50 + .40 * torch.cos(6 * x + 1.4), .55 + .45 * torch.cos(6 * x + 3.0)], 1)
        c = mix(c, c * hue * 1.5, s.const(s.get("heat")) * step(-.2, .5, x))
    if s.get("patina"):
        k = step(-.02, .10, s.f(.05, 5, 71) + .30 * (1 - step(.002, .040, s.e)) - .17) * step(-.6, -.2, s.f(.008, 4, 73))
        crust = s.flat(s.get("patina")) * (1 + .45 * s.f(.012, 4, 75) + .25 * s.f(.002, 2, 77))[:, None]
        c, r, m, h = mix(c, crust, .93 * k), r + (.88 - r) * k, m * (1 - k), h + k * (.10 + .12 * s.f(.002, 3, 79))
    sc = scratches(s.uv, .4, 260, .03, 3) * s.wear
    return c * (1 + .25 * sc)[:, None], r + .10 * sc - .06 * (1 - step(0, .002, s.e) if s.touched is None else s.worn_edge()) * s.wear, m, h - .012 * sc


def paint(s):
    """Sprayed paint over metal. chip: width of the worn edges in millimeters; bare: color of the metal; primer: color of the coat below; gloss by rough; rust: 0 to 1."""
    h = .010 * s.f(.0022, 2) + .03 * s.f(.03, 2, 3)
    c = s.flat() * (1 + .05 * s.f(.25, 4, 5) + .03 * s.f(.01, 4, 7))[:, None]
    r = s.const(s.get("rough", .42)) + .05 * s.f(.04, 5, 9) + .02 * s.f(.003, 2, 11)
    m = s.const(s.get("flake", .0))
    sc = scratches(s.uv, .5, 300, .035, 5) * step(.1, .8, s.wear + .5 * s.f(.1, 3, 13))
    c, r, h = mix(c, s.flat([min(1, x * 1.35 + .03) for x in s.spec["color"]]), .6 * sc), r + .16 * sc, h - .012 * sc
    chip = s.chips(s.get("chip", 1.6) / 1000)
    rub = (1 - step(0, s.get("chip", 1.6) / 1000 * 4, s.e)) * s.wear if s.touched is None else s.worn_edge(.022)
    c, r = mix(c, c * 1.12 + .008, .5 * rub), r + .05 * rub
    edge = step(.02, .5, chip) * (1 - step(.5, .98, chip))
    bare = s.flat(s.get("bare", (.36, .36, .37))) * (1 + .15 * s.f(.004, 3, 21))[:, None]
    primer = s.flat(s.get("primer", [x * .45 + .05 for x in s.spec["color"]]))
    worn = step(.45, .55, chip)
    c = mix(mix(c, primer, step(.2, .5, chip)), bare, worn)
    r = r * (1 - worn) + worn * (.40 + .1 * s.f(.01, 3, 23))
    m = m * (1 - worn) + worn * s.get("bare_metal", .95)
    h = h - .07 * step(.3, .6, chip) + .02 * edge
    if s.get("rust"):
        k = (s.get("rust") * step(.0, .5, .55 * s.f(.03, 5, 25) + .8 * s.f(.17, 3, 31) + .30 * (1 - step(.0, .035, s.e)) - .22 + .7 * worn + .6 * (1 - s.a))).clamp(0, 1)   # creeps in from the edges, in a few places
        c, r, m, h = mix(c, s.flat((.16, .055, .018)) * (1 + .6 * s.f(.006, 4, 27))[:, None], k), r + (.85 - r) * k, m * (1 - k), h + .05 * k * s.f(.002, 3, 29)
    return c, r, m, h


def cast(s):
    """Cast or forged iron and other rough metal: dark scale, bright where it is rubbed. hammer, dent as in metal; rust: 0 to 1."""
    h = .05 * s.f(.0035, 3) + .10 * s.f(.02, 3, 3)
    c = s.flat() * (1 + .25 * s.f(.05, 5, 5) + .12 * s.f(.004, 3, 7))[:, None]
    r, m = s.const(s.get("rough", .58)) + .08 * s.f(.03, 4, 9), s.const(.80)
    if s.get("hammer"):
        d1, d2, w = cells(s.p / s.get("hammer"), s.seed)
        h = h - s.get("dent", .6) * (1 - d1 * 1.2).clamp(min=0) ** 1.4
        r, c = r + .10 * (w - .5), c * (.85 + .3 * w)[:, None]
    rub = (1 - step(.0002, .0045 * (.2 + s.wear) * (1 + 1.3 * s.f(.03, 4, 11)).clamp(min=.1), s.e)) * step(0, .3, s.wear)
    if s.touched is not None:                                          # rubbed bright in patches: the scale thins out, then the iron shows
        rub = step(.06, .75, s.worn_edge(.013))
    c, r = mix(c, s.flat(s.get("bare", (.33, .32, .31) if s.touched is None else (.25, .242, .235))) * (1 + .22 * s.f(.006, 3, 139))[:, None], .85 * rub), r - .22 * rub
    if s.get("rust"):
        k = (s.get("rust") * step(-.1, .45, s.f(.03, 6, 25) + .4 * (1 - s.a)) * (1 - rub)).clamp(0, 1)
        c, r, m, h = mix(c, s.flat((.15, .050, .017)) * (1 + .6 * s.f(.006, 4, 27))[:, None], k), r + (.88 - r) * k, m * (1 - .9 * k), h + .06 * k * s.f(.002, 3, 29)
    return c, r, m, h


def plastic(s):
    """Molded plastic or composite with a fine grain; rubber when rough is high."""
    d1, d2, w = cells(s.p / .0011, s.seed)
    g = step(0, .35, d2 - d1) * s.get("grain", 1)
    h = .022 * g + .02 * s.f(.03, 2, 3)
    c = s.flat() * (1 + .05 * s.f(.12, 4, 5) + .05 * (g - .7))[:, None]
    r = s.const(s.get("rough", .5)) + .05 * s.f(.05, 5, 7) - .03 * g
    rub = (1 - step(0, .0035 * (1 + s.f(.02, 3, 9)).clamp(min=.2), s.e)) * s.wear if s.touched is None else s.worn_edge()
    sc = scratches(s.uv, .5, 260, .03, 7) * s.wear
    k = (.5 * rub + .5 * sc).clamp(0, 1)
    return mix(c, s.flat([min(1, x * 1.5 + .05) for x in s.spec["color"]]), k), r + .08 * sc - .08 * rub, s.const(0), h - .02 * sc


def glaze(s):
    """Porcelain, bone, polished stone or horn: smooth, with light that sinks in. veins: color of fine veins; crackle: 0 to 1."""
    c = s.flat() * (1 + .05 * s.f(.06, 4) + .02 * s.f(.006, 3, 3))[:, None]
    r, h = s.const(s.get("rough", .16)) + .04 * s.f(.02, 4, 5), .012 * s.f(.02, 2, 7)
    if s.get("veins"):
        v = step(.80, .97, fbm(s.p / s.get("size", .04), 1, 5, s.seed, ridged=True))
        c = mix(c, s.flat(s.get("veins")), .7 * v)
    if s.get("crackle"):
        d1, d2, w = cells(s.p / .007 + .2 * s.f(.01, 2, 9)[:, None], s.seed)
        k = (1 - step(0, .06, d2 - d1)) * s.get("crackle")
        c, h = mix(c, c * .45, k), h - .01 * k
    k = s.chips(s.get("chip", .8) / 1000) * step(.2, .5, s.wear)
    return mix(c, s.flat([x * .8 for x in s.spec["color"]]), k), r + .45 * k, s.const(0), h - .2 * k


def crystal(s):
    """A clear crystal, solid in the file: light is followed through each one and what it meets inside is painted on its faces. Cloudy at the root,
    clean at the tip, with the planes of healed cracks across it. crystals: what deposits.py noted of each (planes that bound it, root, direction)."""
    K, quartz = s.get("crystals"), s.get("sort") == "quartz"
    P = ten([(c["planes"] + [[0, 0, 0, 9]] * 13)[:13] for c in K])     # crystals, planes, normal and distance
    who = torch.cat([(torch.einsum("nk,cpk->ncp", q, P[..., :3]) - P[..., 3]).amax(2).abs().argmin(1) for q in s.p.split(20_000)])
    own = ten([[np.random.default_rng(c["seed"]).random() for _ in range(1)] + list(np.random.default_rng(c["seed"] + 999).random(7)) for c in K])[who]
    at, way, L, r, cut = (ten([c[k] for c in K])[who] for k in ("at", "way", "L", "r", "cut"))
    PL = P[who]
    nn = PL[torch.arange(len(who), device=D), (torch.einsum("nk,npk->np", s.p, PL[..., :3]) - PL[..., 3]).argmax(1), :3]     # the flat face, without the rounded edge
    nn = nn + .12 * (s.n - nn) + .02 * torch.stack([fbm(s.p / .02, 1, 3, 200 + k) for k in range(3)], 1)
    nn = nn / nn.norm(dim=1, keepdim=True)
    unit = lambda v: v / v.norm(dim=1, keepdim=True).clamp(min=1e-9)   # noqa: E731
    dot = lambda a, b: (a * b).sum(1)                                  # noqa: E731
    eye = unit(-.75 * nn + ten((.0, .55, -.15)))                       # seen from in front
    c1 = (-dot(eye, nn)).clamp(.15, 1)
    k = 1 / 1.54
    d = unit(k * eye + (k * c1 - (1 - k * k * (1 - c1 ** 2)).clamp(min=0).sqrt())[:, None] * nn)
    x = s.p - nn * 1e-4
    height = lambda q: dot(q - at, way) / L                            # noqa: E731    0 at the root, 1 at the tip
    clear = .45 + .55 * own[:, 1]                                      # some crystals are cleaner than others
    soak = ten((.11, .10, .085) if quartz else (1.5, 2.9, .42)) * (.7 + .6 * own[:, 2])[:, None]      # what its color takes from light, over the length of its radius
    milk = s.flat((.86, .86, .84)) if quartz else s.flat((.50, .40, .78))
    wall = ten((.17, .165, .155) if quartz else (.060, .050, .085))
    sun = unit(ten([[-.45, -.55, .70]]))[0]

    def outside(v):                                                    # light from the open front, dark rock behind
        front = step(-.35, .95, -.75 * v[:, 1] + .60 * v[:, 2])
        return wall * (1 - front)[:, None] + (.92 * front + .55 * step(.86, .97, v @ sun))[:, None]
    flaw = []                                                          # healed cracks: planes across it at a slant, each in patches
    for i in range(4):
        tilt = unit(way * (.5 + own[:, 3:4]) + torch.stack([torch.sin(own[:, 4] * 40 + i * 2.1), torch.cos(own[:, 5] * 40 + i * 1.3), torch.sin(own[:, 6] * 40 + i)], 1))
        flaw.append((tilt, dot(at + way * (L * (.08 + .17 * i + .22 * own[:, (3 + i) % 8]))[:, None], tilt)))
    col, left = torch.zeros_like(s.p), torch.ones_like(s.p)
    for bounce in range(4):
        den = torch.einsum("nk,npk->np", d, PL[..., :3])
        t = torch.where(den > 1e-4, (PL[..., 3] - torch.einsum("nk,npk->np", x, PL[..., :3])) / den.clamp(min=1e-4), torch.full_like(den, 9.)).clamp(min=0)
        t, j = t.min(1)
        t = torch.minimum(t, 12 * r)
        n = 7
        for i in range(n):
            q = x + d * (t * (i + .5) / n)[:, None]
            h = height(q)
            haze = fbm(q / (.9 * r[:, None]), 1, 4, 210) + .5 * fbm(q / (.25 * r[:, None]), 1, 2, 214)
            much = 1.9 * step(.18 + .62 * (1 - clear), -.05, h + .30 * haze) + .10 * (1 - clear) + .55 * step(.35, .8, haze) * (1 - clear)
            fog = 1 - torch.exp(-much * t / n / r)
            lit = .55 + .45 * step(0, .8, h)
            col = col + left * (fog * lit)[:, None] * milk
            left = left * (1 - fog)[:, None] * torch.exp(-soak * (t / n / r)[:, None] * .55)
        for i, (v, o) in enumerate(flaw):
            den = dot(d, v)
            a = (o - dot(x, v)) / torch.where(den.abs() < 1e-3, torch.full_like(den, 1e-3), den)
            q = x + d * a[:, None]
            patch = step(-.02, .22, fbm(q / (.9 * r[:, None]), 1, 4, 220 + i)) * (.55 + .45 * step(-.2, .5, fbm(q / (.10 * r[:, None]), 1, 2, 230 + i)))
            shine = ((a > 0) & (a < t)) * patch * (.20 + .45 * own[:, 7]) * (own[:, (i + 2) % 8] > .25)
            col = col + left * shine[:, None] * (milk * .95)
            left = left * (1 - .75 * shine)[:, None]
        x = x + d * t[:, None]
        N = PL[torch.arange(len(who), device=D), j, :3]
        c1 = dot(d, N).clamp(0, 1)
        s2 = 1.54 ** 2 * (1 - c1 ** 2)
        out = s2 < 1
        c2 = (1 - s2).clamp(min=0).sqrt()
        back = torch.where(out, .04 + .96 * (1 - c2) ** 5, torch.ones_like(c1))
        go = unit(1.54 * d + (c2 - 1.54 * c1)[:, None] * N)
        col = col + left * (1 - back)[:, None] * outside(go)
        left = left * back[:, None]
        d = unit(d - 2 * dot(d, N)[:, None] * N)
        x = x - N * 1e-4
    col = col + left * outside(d) * .8
    h = height(s.p)
    grow = fbm(torch.stack([h * L / .0035, own[:, 0] * 50, own[:, 1] * 50], 1), 1, 3, 240)      # fine steps across the faces of a prism, as quartz has them
    side = 1 - step(.15, .40, dot(nn, way).abs())
    rough = .07 + .05 * s.f(.02, 4, 241) + .03 * grow * side
    H = .05 * grow * side + .03 * s.f(.012, 3, 242)
    edge = 1 - step(0, .0035, s.e)
    col = mix(col, milk * .9, .35 * edge)
    snap = cut * step(.45, .75, dot(nn, way))                          # a broken end: curved steps, white with small cracks
    shell = s.f(.02, 4, 243, ridged=True)
    col = mix(col, milk * (.55 + .5 * shell)[:, None], .75 * snap)
    return col.clamp(.004, .88), (rough + .22 * snap).clamp(.045, 1), s.const(0), H + 1.2 * snap * shell


def wood(s):
    """Wood with its grain along `axis`. coat: color of paint that wear has taken off in places; ring: millimeters between rings."""
    a = "xyz".index(s.get("axis", "x"))
    q = s.p.clone()
    q[:, a] *= .06
    w = q + .004 * torch.stack([fbm(q / .05, 1, 3, s.seed + k) for k in range(3)], 1)
    o = [k for k in range(3) if k != a]
    d = torch.sqrt((w[:, o[0]] + .03) ** 2 + (w[:, o[1]] - .045) ** 2)
    ring = .5 + .5 * torch.sin(d * math.tau / (s.get("ring", 4) / 1000))
    late = ring ** 3
    fine = fbm(q / .0007, 1, 3, s.seed + 9)
    pore = step(.35, .6, fbm(q / .0011, 1, 2, s.seed + 11))
    c = s.flat() * (1.12 - .42 * late + .14 * fine - .40 * pore)[:, None]
    c = c * torch.stack([1 + .05 * late, 1 - .02 * late, 1 - .14 * late], 1)
    h, r = .05 * late - .06 * pore + .015 * fine, s.const(s.get("rough", .50)) + .08 * pore + .04 * s.f(.03, 3, 13)
    hand = (1 - step(0, .006, s.e)) * s.wear
    c, r = c * (1 - .25 * s.dirt * step(.1, .8, 1 - s.a))[:, None], r - .10 * hand
    if s.get("coat"):
        k = 1 - s.chips(s.get("chip", 2.5) / 1000)
        k = k * (1 - .8 * step(.25, .6, pore + .4 * s.f(.03, 3, 15) - .6) * s.wear)
        cc = s.flat(s.get("coat")) * (1 + .08 * s.f(.02, 4, 17) + .08 * fine)[:, None]
        c, h, r = mix(c, cc, k), h * (1 - .5 * k) + .05 * k, r * (1 - k) + k * (.42 + .06 * s.f(.02, 3, 19))
    return c, r, s.const(0), h


def cloth(s):
    """Woven cloth. thread: millimeters; pattern: stripes [[start, end, color], ...] in meters along `across` (x, y or z); fuzz: 0 to 1; second: color of the cross threads; shine: 0 to 1."""
    t = s.get("thread", .9) / 1000
    u, v = s.uv[:, 0] / t + .25 * s.f(.02, 2), s.uv[:, 1] / t + .25 * s.f(.02, 2, 5)
    i, j = u.floor(), v.floor()
    a, b = (u - i - .5) * 2, (v - j - .5) * 2
    up = ((i + j) % 2) * 2 - 1
    warp = (1 - a ** 2).clamp(min=0).sqrt() * (.55 + .45 * up * torch.cos(b * math.pi / 2))
    weft = (1 - b ** 2).clamp(min=0).sqrt() * (.55 - .45 * up * torch.cos(a * math.pi / 2))
    top, h = warp > weft, torch.maximum(warp, weft)
    rnd = lambda k, z: (noise.hash3(k.long(), k.long() * 0 + z, k.long() * 0, s.seed) & 1023) / 1023     # noqa: E731
    tone = torch.where(top, rnd(i, 1), rnd(j, 2))
    c = s.flat()
    for lo, hi, col in s.get("pattern", []):
        x = s.p[:, "xyz".index(s.get("across", "x"))]
        c = torch.where(((x > lo) & (x < hi))[:, None], ten(col), c)
    if s.get("second"):
        c = torch.where(top[:, None], c, ten(s.get("second")))
    c = c * (.62 + .42 * h + .22 * (tone - .5) + .10 * s.f(.05, 4, 7))[:, None]
    fuzz = s.get("fuzz", .3)
    rub = (1 - step(0, .006, s.e)) * s.wear
    c = mix(c, c * 1.5 + .03, .4 * rub) * (1 - .30 * s.dirt * step(0, .7, s.f(.06, 5, 9) + .4 * (1 - s.a)))[:, None]
    return c, s.const(.90 - .45 * s.get("shine", 0)) - .06 * h, s.const(0), .32 * t * 1000 * h + .05 * fuzz * s.f(.0012, 2, 11) + .25 * s.f(.02, 3, 13)


def leather(s):
    d1, d2, w = cells(s.p / .0016 + .3 * s.f(.004, 2)[:, None], s.seed)
    g = step(0, .4, d2 - d1)
    crease = step(.86, .99, s.f(.03, 4, 3, ridged=True))
    c = s.flat() * (.80 + .22 * g + .18 * s.f(.05, 4, 5) - .25 * crease)[:, None]
    rub = (1 - step(0, .005 * (1 + s.f(.02, 3, 7)).clamp(min=.2), s.e)) * (.3 + s.wear)
    c = mix(c, c * 1.7 + .02, .6 * rub)
    return c, s.const(s.get("rough", .55)) + .05 * s.f(.03, 3, 9) - .10 * g - .06 * rub, s.const(0), .07 * g - .10 * crease


def paper(s):
    """Paper or card: fibers, creases, edges gone darker with age (0 to 1). leaves: sheets show on the sides, this many millimeters apart, stacked along `axis`."""
    c = s.flat() * (1 + .03 * s.f(.0015, 2) + .04 * s.f(.03, 4, 3))[:, None]
    fib = step(.55, .8, s.f(.003, 2, 5))
    age = s.get("age", .2)
    c = mix(c, c * ten((.72, .55, .36)), (age * (1.2 * (1 - step(0, .010, s.e + .004 * s.f(.01, 3, 7))) + .5 * step(0, .7, s.f(.04, 4, 9)))).clamp(0, 1)) * (1 - .05 * fib)[:, None]
    crease = step(.93, .99, s.f(.05, 3, 11, ridged=True)) * s.wear
    h = .010 * s.f(.0015, 2, 13) - .05 * crease
    if s.get("leaves"):
        x = s.p[:, "xyz".index(s.get("axis", "z"))] / (s.get("leaves") / 1000) + .8 * s.f(.03, 3, 15)
        q = (x - x.floor() - .5).abs() * 2
        side = step(.5, .3, s.n[:, "xyz".index(s.get("axis", "z"))].abs())
        tone = (noise.hash3(x.floor().long(), x.long() * 0, x.long() * 0, 5) & 1023) / 1023
        c = c * (1 - side * (.55 * step(.55, 1, q) + .18 * tone))[:, None]
        h = h - .12 * side * step(.5, 1, q)
    return c * (1 - .25 * crease)[:, None], s.const(s.get("rough", .82)) - .05 * fib, s.const(0), h


def foam(s):
    """Cut packing foam: open cells."""
    d1, d2, w = cells(s.p / .0016, s.seed)
    hole = 1 - step(.15, .55, d1)
    return s.flat() * (1 - .45 * hole + .10 * (w - .5) + .06 * s.f(.05, 3))[:, None], s.const(.95), s.const(0), -.22 * hole


def grainy(s):
    """Loose or pressed matter: bars of food, powder, sand, soil. size: millimeters of a grain; tones: a second color; spark: shiny grains, 0 to 1."""
    z = s.get("size", 1.0) / 1000
    d1, d2, w = cells(s.p / z, s.seed)
    e1, e2, w2 = cells(s.p / z / 2.7, s.seed + 1)
    dome = (1 - d1 ** 2 * 1.3).clamp(min=0)
    c = mix(s.flat(), s.flat(s.get("tones", [x * .6 for x in s.spec["color"]])), step(.35, .75, w + .25 * s.f(.02, 3)))
    c = c * (.62 + .40 * dome + .16 * (w2 - .5))[:, None]
    spark = (w2 > 1 - .12 * s.get("spark", 0)).float() * step(.0, .1, s.const(s.get("spark", 0)))
    return mix(c, c * 2.2 + .05, .8 * spark), s.const(s.get("rough", .88)) - .55 * spark, .3 * spark, (.45 * dome + .15 * (1 - e1)) * s.get("size", 1.0)


def leaves(s):
    """Dried leaf, rolled: fibers along x."""
    q = s.p * ten((.15, 1, 1))
    g = fbm(q / .0005, 1, 3, s.seed)
    c = mix(s.flat(), s.flat(s.get("tones", (.10, .075, .025))), step(-.2, .6, s.f(.006, 3)))
    return c * (1 + .5 * g)[:, None], s.const(.70) + .1 * g, s.const(0), .08 * g


RECIPES = dict(metal=metal, paint=paint, cast=cast, plastic=plastic, glaze=glaze, crystal=crystal, wood=wood, cloth=cloth, leather=leather, paper=paper, foam=foam, grainy=grainy, leaves=leaves)


def dirty(s, c, r, m, h):
    """Soot where there was fire (soot: [[x, y, z, radius, strength], ...]), then dust and grease, the same over everything."""
    for x, y, z, rad, k in s.get("soot", []):
        d = (s.p - ten([x, y, z])).norm(dim=1) / rad * (1 + .45 * s.f(rad * .5, 5, 61))
        g = k * (1 - step(.25, 1.1, d)) * (.75 + .5 * s.f(.02, 4, 63)).clamp(0, 1.2)
        g = g.clamp(0, 1)
        c, r, m = mix(c, s.flat((.012, .011, .011)), g), r + (.92 - r) * g, m * (1 - g)
    if s.dirt <= 0:
        return c, r, m, h
    g = s.grime() * (.5 if s.spec["kind"] in ("cloth", "foam", "paper", "rock") else 1)
    more, scuff = s.smudge()
    more = more * step(.0, .16, c.mean(1))                                # dust from hands hardly shows on a dark crate
    g, c, r = torch.maximum(g, more), c * (1 - .55 * scuff)[:, None], r + .08 * scuff
    return mix(c, mix(c * .45, ten(DUST).expand_as(c), s.const(.5)), g), r + (.80 - r) * g * .7, m * (1 - .7 * g), h + .02 * g * s.f(.003, 2, 77)


# ================================================================ the picture of a model
def world(nodes):
    """Matrix of every node, with everything at rest."""
    from zfight import matrix
    M, kids = [None] * len(nodes), {c for n in nodes for c in n.get("children", [])}
    todo = [(i, np.eye(4)) for i in range(len(nodes)) if i not in kids]
    while todo:
        i, m = todo.pop()
        M[i] = m @ matrix(nodes[i])
        todo += [(c, M[i]) for c in nodes[i].get("children", [])]
    return M


def edges(P, F, big):
    """Points along edges that stick out and are sharp or narrowly rounded."""
    key = np.unique(np.round(P / 2e-5).astype(np.int64), axis=0, return_inverse=True)[1].ravel()
    f = key[F]
    tri = P[F]
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    area = np.linalg.norm(n, axis=1)
    ok = area > 1e-14
    f, tri, n, area, F = f[ok], tri[ok], n[ok] / area[ok][:, None], area[ok], F[ok]
    e = np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]])
    ends = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    who = np.tile(np.arange(len(f)), 3)
    s = np.sort(e, 1)
    o = np.lexsort((s[:, 1], s[:, 0]))
    s, ends, who = s[o], ends[o], who[o]
    k = np.nonzero((s[1:] == s[:-1]).all(1))[0]
    a, b, q = who[k], who[k + 1], ends[k]
    A, B = P[q[:, 0]], P[q[:, 1]]
    L = np.linalg.norm(B - A, axis=1)
    cos = (n[a] * n[b]).sum(1).clip(-1, 1)
    ang = np.arccos(cos)
    out = ((tri[b].mean(1) - A) * n[a]).sum(1) < 0
    wide = np.minimum(area[a], area[b]) / np.maximum(L, 1e-9)
    keep = out & (L > 1e-5) & ((ang > math.radians(55)) | ((ang > math.radians(9)) & (wide / np.maximum(ang, 1e-3) < .007 + .004 * big)))
    A, B, L = A[keep], B[keep], L[keep]
    if not len(A):
        return np.array([[1e3, 1e3, 1e3]])
    each = max(.0012, L.sum() / 60000)
    c = np.ceil(L / each).astype(int) + 1
    i = np.repeat(np.arange(len(A)), c)
    t = (np.arange(c.sum()) - np.repeat(np.cumsum(c) - c, c)) / np.repeat(np.maximum(c - 1, 1), c)
    return A[i] + (B[i] - A[i]) * t[:, None]


def light_reach(P, N, dirs=96, grid=420):
    """How open to light each point is, 0 to 1, from views of the points themselves."""
    k = torch.arange(dirs, device=D) + .5
    th, ph = torch.acos(1 - 2 * k / dirs), math.pi * (1 + 5 ** .5) * k
    V = torch.stack([torch.cos(ph) * torch.sin(th), torch.sin(ph) * torch.sin(th), torch.cos(th)], 1)
    got, full = torch.zeros(len(P), device=D), torch.zeros(len(P), device=D)
    size = (P.max(0).values - P.min(0).values).norm()
    cell = size / grid
    for v in V:
        x = torch.linalg.cross(v, ten((0., 0, 1)) if abs(v[2]) < .9 else ten((1., 0, 0)))
        x = x / x.norm()
        y = torch.linalg.cross(v, x)
        w = (N @ v).clamp(min=0)
        i = ((P @ x - (P @ x).min()) / cell).long() * (grid * 2) + ((P @ y - (P @ y).min()) / cell).long()
        d = P @ v
        top = torch.full((grid * 2 * grid * 2,), -1e9, device=D).scatter_reduce(0, i, d, "amax")
        got += w * (d > top[i] - cell * (2.0 + 2.5 * torch.sqrt((1 - (N @ v) ** 2).clamp(0, 1)) / (N @ v).clamp(min=.25))).float()
        full += w
    return got / full.clamp(min=1e-6)


class Stopped(Exception):
    pass


def rest(path):
    """Ends the painting of this model when somebody has asked for it."""
    if os.path.exists(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(path))), "stop")):
        raise Stopped


def paint_model(path):
    t0 = time.time()
    info = json.load(open(path))
    j, blob = load(path[:-5] + ".glb")
    px, look, specs = info["px"], info["look"] if "look" in info else dict(wear=info["wear"], dirt=info["dirt"], seed=info["seed"], contact=info.get("contact"), smudge=info.get("smudge")), info["mats"]
    at = {s["name"]: k for k, s in enumerate(specs)}
    kind = [at.get(m["name"].split(".")[0], -1) for m in j.get("materials", [])]
    nodes, M = j["nodes"], world(j["nodes"])
    first = {}
    for i, n in enumerate(nodes):
        if "mesh" in n and not n.get("name", "").startswith("Collision"):
            first.setdefault(n["mesh"], i)
    PV, NV, UV, FV, RV, PART, edge = [], [], [], [], [], [], []
    moving = {c["target"]["node"] for a in j.get("animations", []) for c in a["channels"]}
    parent = {c: i for i, n in enumerate(nodes) for c in n.get("children", [])}
    base = 0
    for me, i in first.items():
        m, top = M[i], i
        while top not in moving and top in parent:
            top = parent[top]
        group = top if top in moving else -1
        allP, allF, allb = [], [], 0
        for p in j["meshes"][me]["primitives"]:
            r = kind[p["material"]] if "material" in p else -1
            P = values(j, blob, p["attributes"]["POSITION"]).astype(float) @ m[:3, :3].T + m[:3, 3]
            f = values(j, blob, p["indices"]).reshape(-1, 3).astype(int)
            allP.append(P)
            allF.append(f + allb)
            allb += len(P)
            if r < 0 or specs[r]["kind"] in OWN:
                continue
            PV.append(P)
            NV.append(values(j, blob, p["attributes"]["NORMAL"]).astype(float) @ m[:3, :3].T)
            UV.append(values(j, blob, p["attributes"]["TEXCOORD_0"]).astype(float))
            FV.append(f + base)
            RV.append(np.full(len(f), r))
            PART.append(np.full(len(f), group * 10000 + i if group >= 0 else -1))
            p["_base"] = 1 if specs[r].get("see", 1) >= 1 else 2
            see = specs[r].get("see", 1)
            info["see"] = see if see < 1 else info.get("see", 1)
            base += len(P)
        edge.append(edges(np.concatenate(allP), np.concatenate(allF), .2))
    PV, NV, UV, FV, RV, PART = (np.concatenate(a) for a in (PV, NV, UV, FV, RV, PART))
    PG = np.array([q // 10000 if q >= 0 else -1 for q in PART])
    edge = np.concatenate(edge)
    # which triangle lies under each texel
    img = np.full((px, px), -1, np.int32)
    pts = np.round(UV[FV] * px * 256 - 128).astype(np.int32)
    for t in range(len(FV)):
        cv2.fillConvexPoly(img, pts[t], t, lineType=cv2.LINE_8, shift=8)
    tri = ten(img, torch.int64)
    del img
    for _ in range(8):                                                 # past the rims, so that smaller mip levels stay clean
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            s = torch.roll(tri, (dy, dx), (0, 1))
            tri = torch.where(tri < 0, s, tri)
    yy, xx = torch.nonzero(tri >= 0, as_tuple=True)
    t = tri[yy, xx]
    F, U, P3, N3 = ten(FV, torch.int64), ten(UV * px), ten(PV), ten(NV)
    a, b, c = (U[F[:, k]] for k in range(3))
    det = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (c[:, 0] - a[:, 0]) * (b[:, 1] - a[:, 1])
    det = torch.where(det.abs() < 1e-6, torch.full_like(det, 1e-6), det)
    qx, qy = xx + .5 - a[t, 0], yy + .5 - a[t, 1]
    w1 = (qx * (c[t, 1] - a[t, 1]) - qy * (c[t, 0] - a[t, 0])) / det[t]
    w2 = (qy * (b[t, 0] - a[t, 0]) - qx * (b[t, 1] - a[t, 1])) / det[t]
    w1, w2 = w1.clamp(-4, 5), w2.clamp(-4, 5)
    W = torch.stack([1 - w1 - w2, w1, w2], 1)
    far = W.abs().max(1).values > 3
    W[far] = 1 / 3
    P = (P3[F[t]] * W[..., None]).sum(1)
    Nn = (N3[F[t]] * W.clamp(0, 1)[..., None]).sum(1)
    Nn = Nn / Nn.norm(dim=1, keepdim=True).clamp(min=1e-9)
    area3 = torch.linalg.cross(P3[F[:, 1]] - P3[F[:, 0]], P3[F[:, 2]] - P3[F[:, 0]]).norm(dim=1)
    size = (area3 / det.abs()).clamp(min=1e-14).sqrt()                 # meters to a texel
    rest(path)
    # edges and light: on every k-th texel, then spread
    k = max(1, px // 1024)
    coarse = torch.nonzero((yy % k == 0) & (xx % k == 0))[:, 0]
    Pc, Nc = P[coarse], Nn[coarse]
    e = ten(cKDTree(edge).query(Pc.cpu().numpy(), workers=4, distance_upper_bound=.08)[0]).clamp(max=.08)
    ao, grp = torch.ones(len(Pc), device=D), ten(PG, torch.int64)[t[coarse]]
    for g in torch.unique(grp):
        s = grp == g
        ao[s] = light_reach(Pc[s], Nc[s])
    n = px // k

    def spread(v):
        g = torch.zeros(2, n + 1, n + 1, device=D)
        g[0, yy[coarse] // k, xx[coarse] // k], g[1, yy[coarse] // k, xx[coarse] // k] = v, 1
        out, wt = 0, 0
        fy, fx = yy / k, xx / k
        y0, x0 = fy.long(), fx.long()
        for dy in (0, 1):
            for dx in (0, 1):
                w = ((fy - y0) if dy else 1 - (fy - y0)) * ((fx - x0) if dx else 1 - (fx - x0)) + 1e-4
                q = g[:, (y0 + dy).clamp(max=n), (x0 + dx).clamp(max=n)]
                out, wt = out + q[0] * w * q[1], wt + w * q[1]
        return torch.where(wt > 0, out / wt.clamp(min=1e-9), torch.ones_like(out) * v.mean())

    e, ao = spread(e), spread(ao)
    del W, w1, w2, qx, qy, far, tri, Pc, Nc, coarse, a, b, c
    torch.cuda.empty_cache()
    C, Rg, Mt, H = torch.zeros(len(t), 3, device=D), torch.zeros(len(t), device=D), torch.zeros(len(t), device=D), torch.zeros(len(t), device=D)
    Z = torch.stack([P[:, 0], -P[:, 2], P[:, 1]], 1)                   # back to Blender's axes, in which recipes and prints are written
    NZ = torch.stack([Nn[:, 0], -Nn[:, 2], Nn[:, 1]], 1)
    rec = ten(RV, torch.int64)[t]
    for r in torch.unique(rec).tolist():
        which = torch.nonzero(rec == r)[:, 0]
        for q in which.split(700_000):
            rest(path)
            s = At(Z[q], NZ[q], e[q], ao[q], specs[r], look)
            s.size = size[t[q]]
            got = (rock if specs[r]["kind"] == "rock" else RECIPES[specs[r]["kind"]])(s)
            C[q], Rg[q], Mt[q], H[q] = dirty(s, *got)
    # prints
    by = {n.get("name"): i for i, n in enumerate(nodes)}
    node_of = ten(np.array([(-1 if q < 0 else q) for q in PART]), torch.int64)
    art.begin(info["name"])
    for d in info["decals"]:
        rest(path)
        m = M[by[d["part"]]]
        flip = np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]], float)     # Blender's axes to glTF's
        turn = lambda v: m[:3, :3] @ (flip @ np.array(v, float))       # noqa: E731
        o, ri, u, ou = m[:3, :3] @ (flip @ np.array(d["at"], float)) + m[:3, 3], turn(d["right"]), turn(d["up"]), turn(d["out"])
        q = P - ten(o)
        x, y, z = q @ ten(ri), q @ ten(u), q @ ten(ou)
        ok = torch.nonzero((x.abs() < d["w"] / 2) & (y.abs() < d["h"] / 2) & (z.abs() < d["depth"]) & (Nn @ ten(ou) > d.get("facing", .5)))[:, 0]
        if d.get("only"):
            ok = ok[torch.isin(rec[ok], ten([i for i, s in enumerate(specs) if s["kind"] in d["only"]], torch.int64))]
        if not len(ok):
            print("  PRINT MISSED", info["name"], d["art"])
            continue
        per = float(size[t[ok]].median())
        iw = min(4096, d["w"] / per)
        pic = ten(np.asarray(art.draw(d["art"], iw, iw * d["h"] / d["w"]))) / 255
        ih, iw = pic.shape[:2]
        gx, gy = (x[ok] / d["w"] + .5) * 2 - 1, (.5 - y[ok] / d["h"]) * 2 - 1
        pic[..., :3] *= pic[..., 3:]
        g = torch.nn.functional.grid_sample(pic.permute(2, 0, 1)[None], torch.stack([gx, gy], 1)[None, None], align_corners=False)[0, :, 0].T
        al = g[:, 3]
        col = lin(g[:, :3] / al.clamp(min=1e-3)[:, None])
        s = At(Z[ok], NZ[ok], e[ok], ao[ok], dict(kind="print", color=[1, 1, 1]), look)
        worn = d.get("worn", look["wear"])
        al = al * d.get("ink", 1.0) * (1 - step(.62 - .55 * worn, .80 - .55 * worn, s.f(.02, 5, 91, gain=.6) + .8 * (1 - step(0, .003, s.e)) * worn) * (worn > 0))
        al = al * (1 - .5 * worn * scratches(s.uv, .3, 500, .03, 9))
        if d.get("foil"):                                              # metal leaf instead of ink
            C[ok], Mt[ok], Rg[ok] = mix(C[ok], ten(d["foil"]).expand(len(ok), 3), al), Mt[ok] * (1 - al) + al, Rg[ok] * (1 - al) + al * d.get("rough", .28)
        elif not d.get("press_only"):
            C[ok] = mix(C[ok], col * (1 - .5 * s.grime()[:, None]), al)
            Mt[ok], Rg[ok] = Mt[ok] * (1 - al), Rg[ok] * (1 - al) + al * d.get("rough", .6)
        H[ok] = H[ok] + d.get("raise_mm", 0) * al + d.get("coat_mm", .0) * al
    rest(path)
    # from height to a normal map
    hi = torch.zeros(px, px, device=D)
    hi[yy, xx] = H
    hit = torch.zeros(px, px, device=D)
    hit[yy, xx] = 1
    sl = torch.ones(px, px, device=D)
    sl[yy, xx] = size[t] * 1000
    gu = (torch.roll(hi, -1, 1) - torch.roll(hi, 1, 1)) / (2 * sl) * hit * torch.roll(hit, 1, 1) * torch.roll(hit, -1, 1)
    gv = (torch.roll(hi, -1, 0) - torch.roll(hi, 1, 0)) / (2 * sl) * hit * torch.roll(hit, 1, 0) * torch.roll(hit, -1, 0)
    lim = 1.1
    gu, gv = lim * torch.tanh(gu / lim), lim * torch.tanh(gv / lim)
    nn = torch.stack([-gu, gv, torch.ones_like(gu)], -1)               # glTF: V runs down the picture, green points up it
    nn = nn / nn.norm(dim=-1, keepdim=True)
    mean = C.mean(0)
    col = mean.expand(px, px, 3).clone()
    col[yy, xx] = C.clamp(.0008, 1) * (1 - .25 * (1 - ao))[:, None]
    srgb = torch.where(col <= .0031308, col * 12.92, 1.055 * col.clamp(min=1e-6) ** (1 / 2.4) - .055)
    orm = torch.ones(px, px, 3, device=D) * ten((1., .6, 0.))
    orm[yy, xx] = torch.stack([.15 + .85 * ao, Rg.clamp(.045, 1), Mt.clamp(0, 1)], 1)
    pics = {}
    rocky = os.path.basename(os.path.dirname(info["out"])) == "deposits"      # many of these stand in a field: only their color keeps its full size
    half = (lambda a: a.view(px // 2, 2, px // 2, 2, 3).mean((1, 3))) if rocky else lambda a: a      # noqa: E731
    bent = half(nn)
    bent = bent / bent.norm(dim=-1, keepdim=True)
    ready = [(name, (a.clamp(0, 1) * 255 + .5).byte().cpu().numpy()[..., ::-1].copy(), sub) for name, a, sub in (("color", srgb, 0x221111), ("normal", bent / 2 + .5, 0x111111), ("orm", half(orm), 0x221111))]
    room = 5.9 * 2 ** 20 - 36 * len(PV) - 12 * len(FV) if rocky else 0
    for q in ((94, 94, 91), (92, 92, 88), (90, 90, 86), (87, 88, 84), (84, 86, 82), (80, 84, 80), (76, 82, 76), (72, 79, 72)) if rocky else ((90, 88, 84),):      # the best that fits
        for (name, a, sub), k in zip(ready, q):
            pics[name] = cv2.imencode(".jpg", a, [cv2.IMWRITE_JPEG_QUALITY, k, cv2.IMWRITE_JPEG_SAMPLING_FACTOR, sub, cv2.IMWRITE_JPEG_OPTIMIZE, 1])[1].tobytes()
        if sum(map(len, pics.values())) < room:
            break
    rest(path)
    write(j, blob, pics, info, os.path.join(os.path.dirname(path), "ready"))
    print(f"PAINTED {info['name']}: {len(FV)} triangles, {px} px, {1000 * float(size[t].median()):.2f} mm a texel, {len(t) / px / px:.0%} used, {os.path.getsize(info['out']) / 2 ** 20:.1f} MB, {time.time() - t0:.0f} s", flush=True)


def write(j, blob, pics, info, spare):
    """The finished file: what was painted becomes one material, and nothing else changes. It is put together in the folder `spare`."""
    out, views, acc = bytearray(), [], []

    def put(data, target=None):
        out.extend(b"\0" * (-len(out) % 4))
        views.append(dict(buffer=0, byteOffset=len(out), byteLength=len(data), **({"target": target} if target else {})))
        out.extend(data)
        return len(views) - 1

    done = {}

    def keep(i):
        if i not in done:
            a = dict(j["accessors"][i])
            a["bufferView"] = put(np.ascontiguousarray(values(j, blob, i)).tobytes())
            a.pop("byteOffset", None)
            acc.append(a)
            done[i] = len(acc) - 1
        return done[i]

    def array(v, kind, target, box=False):
        v = np.ascontiguousarray(v)
        a = dict(bufferView=put(v.tobytes(), target), componentType={"f": 5126, "u": 5125 if v.dtype == np.uint32 else 5123}[v.dtype.kind], count=len(v), type=kind)
        if box:
            a["min"], a["max"] = v.min(0).tolist(), v.max(0).tolist()
        acc.append(a)
        return len(acc) - 1

    mats, old = [dict(name="".join(w[:1].upper() + w[1:] for w in info["name"].split("_")), pbrMetallicRoughness=dict(baseColorTexture=dict(index=0), metallicRoughnessTexture=dict(index=2)),
                      normalTexture=dict(index=1), occlusionTexture=dict(index=2))], {}
    if info.get("see", 1) < 1:                                         # the same textures, seen through
        mats.append(dict(mats[0], name=mats[0]["name"] + "Clear", alphaMode="BLEND", pbrMetallicRoughness=dict(mats[0]["pbrMetallicRoughness"], baseColorFactor=[1, 1, 1, info["see"]])))
    for me in j["meshes"]:
        rest, groups = [], [[p for p in me["primitives"] if p.get("_base") == g] for g in (1, 2)]
        names = [p for p in me["primitives"] if not p.get("_base")]
        for g, mine in enumerate(groups):
            if not mine:
                continue
            A = {k: np.concatenate([values(j, blob, p["attributes"][k]).astype("<f4") for p in mine]) for k in ("POSITION", "NORMAL", "TEXCOORD_0")}
            n, F = 0, []
            for p in mine:
                F.append(values(j, blob, p["indices"]).ravel().astype(np.uint32) + n)
                n += len(values(j, blob, p["attributes"]["POSITION"]))
            F = np.concatenate(F)
            rest.append(dict(attributes=dict(POSITION=array(A["POSITION"], "VEC3", 34962, True), NORMAL=array(A["NORMAL"], "VEC3", 34962), TEXCOORD_0=array(A["TEXCOORD_0"], "VEC2", 34962)),
                             indices=array(F.astype("<u2") if n < 65535 else F.astype("<u4"), "SCALAR", 34963), material=0 if g == 0 else 1))
        for p in names:
            q = dict(attributes={k: keep(v) for k, v in p["attributes"].items() if k in ("POSITION", "NORMAL", "TEXCOORD_0")}, indices=keep(p["indices"]))
            if "material" in p:
                if p["material"] not in old:
                    old[p["material"]] = len(mats)
                    mats.append(j["materials"][p["material"]])
                q["material"] = old[p["material"]]
            rest.append(q)
        me["primitives"] = rest
    for a in j.get("animations", []):
        for s in a["samplers"]:
            s["input"], s["output"] = keep(s["input"]), keep(s["output"])
    images = [dict(name=f"{info['name']}_{k}", mimeType="image/jpeg", bufferView=put(d)) for k, d in pics.items()]
    extra = info.get("screens", {})
    for m in [m for m in mats if m['name'] in extra]:                                                 # pictures on screens
        if m["name"] in extra:
            images.append(dict(name=m["name"].lower(), mimeType="image/png", bufferView=put(open(extra[m["name"]], "rb").read())))
            m["emissiveTexture"] = dict(index=len(images) - 1)
    for m in [m for m in mats if m["name"] in info.get("cards", {})]:                                 # cards that show an example until a game puts its own picture there
        images.append(dict(name=m["name"].lower(), mimeType="image/png", bufferView=put(open(os.path.join(HERE, "tags", "pictures", info["cards"][m["name"]]), "rb").read())))
        m["pbrMetallicRoughness"] = dict({k: v for k, v in m["pbrMetallicRoughness"].items() if k != "baseColorFactor"}, baseColorTexture=dict(index=len(images) - 1))
    for n in j["nodes"]:
        n.pop("extras", None)
    new = dict(asset=dict(version="2.0", generator="space-game-assets"), scene=0, scenes=j["scenes"], nodes=j["nodes"], meshes=j["meshes"], materials=mats, textures=[dict(source=i, sampler=0) for i in range(len(images))],
               samplers=[dict(magFilter=9729, minFilter=9987, wrapS=10497, wrapT=10497)], images=images, accessors=acc, bufferViews=views, buffers=[dict(byteLength=len(out))])
    for k in ("animations", "extensionsUsed", "extensions"):
        if j.get(k):
            new[k] = j[k]
    from zfight import fix, save
    out.extend(b"\0" * (-len(out) % 4))
    new["buffers"][0]["byteLength"] = len(out)
    os.makedirs(os.path.dirname(info["out"]), exist_ok=True)
    ready = os.path.join(spare, os.path.basename(info["out"]))
    os.makedirs(os.path.dirname(ready), exist_ok=True)
    save(ready, new, out)
    fix(ready)                                                         # parts surfaces that would flicker, so that no model ever lies in the repo without it
    os.replace(ready, info["out"])


try:
    from geology import rock                                           # the recipes for rock and ore live with the mining models
except ImportError:
    sys.path.insert(0, os.path.join(os.path.dirname(HERE), "mining"))
    try:
        from geology import rock
    except ImportError:
        rock = None

def main(folder):
    import glob
    import traceback
    import loads
    lock = open(os.path.join(tempfile.gettempdir(), "trade_painter.lock"), "a+")      # two at once overflow the card's memory, and then every program that uses it crawls
    try:
        lock.seek(0)
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
    except OSError:
        return print("a painter is already at work")
    import ctypes
    ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x4000)      # below normal
    for f in glob.glob(os.path.join(folder, "*", "*.painting")):           # left by a painter that was stopped
        os.replace(f, f[:-9] + ".todo")
    held = os.environ.get("TRADE_HOLD", "").split()                    # a raw file whose prints use one of these scripts waits
    free = lambda f: not any(f":{w}" in open(f[:-5] + ".json").read() for w in held)     # noqa: E731
    while not os.path.exists(os.path.join(folder, "stop")) and (todo := sorted(filter(free, glob.glob(os.path.join(folder, "*", "*.todo"))), key=os.path.getmtime)):
        f = todo[0][:-5]
        for end in (".failed", ".painted"):
            if os.path.exists(f + end):
                os.remove(f + end)
        os.replace(f + ".todo", f + ".painting")
        try:
            with torch.no_grad():
                paint_model(f + ".json")
            info = json.load(open(f + ".json"))
            if "plan" in info:
                loads.fill(info["name"], info["plan"], info["good"])
            os.replace(f + ".painting", f + ".painted")
        except Stopped:
            os.replace(f + ".painting", f + ".todo")
            return print("stopped:", os.path.join(folder, "stop"), "exists", flush=True)
        except Exception:
            os.replace(f + ".painting", f + ".failed")
            print("Error in", f, flush=True)
            traceback.print_exc(file=sys.stdout)
        torch.cuda.empty_cache()


if __name__ == "__main__":
    main(sys.argv[1])
