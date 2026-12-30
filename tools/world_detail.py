"""Paints worlds on the graphics card for star_system.py. The settled layout of continents, seas and big craters stays; everything
smaller is made here: mountain chains, valleys, ragged coasts, forests, dunes, ice cracks, small craters, weather and cloud relief.
Also writes <name>_ground.jpg (R height with the shore at .5, G forest or dark ground, B sand or bright ground), which tells the
close-up layers in shared/ground where to appear."""
import json
import math
import os
import numpy as np
import torch
from PIL import Image

Image.MAX_IMAGE_PIXELS = None
D = "cuda" if torch.cuda.is_available() else "cpu"
ROWS = 192
T = lambda a: torch.as_tensor(np.asarray(a, np.float32), device=D)
stack, exp = lambda l: torch.stack(l, -1), torch.exp


def smooth(a, b, x):
    t = ((x - a) / (b - a)).clamp(0, 1)
    return t * t * (3 - 2 * t)


_values, _grads = {}, {}


def vnoise(p, seed):
    """The same value noise as star_system.noise, so layouts match."""
    if seed not in _values:
        r = np.random.default_rng(seed)
        _values[seed] = T(r.uniform(-1, 1, 4096)), torch.as_tensor(r.permutation(4096), device=D)
    table, perm = _values[seed]
    i = p.floor().long()
    f = p - i
    u = f * f * f * (f * (f * 6 - 15) + 10)
    out = 0
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                k = perm[(perm[(perm[(i[..., 0] + dx) & 4095] + i[..., 1] + dy) & 4095] + i[..., 2] + dz) & 4095]
                out = out + table[k] * (u[..., 0] if dx else 1 - u[..., 0]) * (u[..., 1] if dy else 1 - u[..., 1]) * (u[..., 2] if dz else 1 - u[..., 2])
    return out


def fbm(p, seed, octaves=6, gain=.5):
    return sum(gain ** o * vnoise(p * 2 ** o + 17.3 * o, seed + o) for o in range(octaves))


def gnoise(p, seed):
    """Smooth 3D gradient noise, about -1..1."""
    if seed not in _grads:
        r = np.random.default_rng(seed + 90001)
        g = r.normal(size=(4096, 3))
        _grads[seed] = T(g / np.linalg.norm(g, axis=1)[:, None]), torch.as_tensor(r.permutation(4096), device=D)
    G, perm = _grads[seed]
    i = p.floor().long()
    f = p - i
    u = f * f * f * (f * (f * 6 - 15) + 10)
    out = 0
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                g = G[perm[(perm[(perm[(i[..., 0] + dx) & 4095] + i[..., 1] + dy) & 4095] + i[..., 2] + dz) & 4095]]
                dot = g[..., 0] * (f[..., 0] - dx) + g[..., 1] * (f[..., 1] - dy) + g[..., 2] * (f[..., 2] - dz)
                out = out + dot * (u[..., 0] if dx else 1 - u[..., 0]) * (u[..., 1] if dy else 1 - u[..., 1]) * (u[..., 2] if dz else 1 - u[..., 2])
    return 1.7 * out


def gfbm(p, seed, octaves, gain=.5):
    return sum(gain ** o * gnoise(p * 2.03 ** o + 11.7 * o, seed + o) for o in range(octaves))


def ridged(p, seed, octaves, gain=.5):
    """Branching ridges and valleys, 0..1: each finer ridge grows out of the one above it."""
    total, weight, full = 0, 1.0, 0
    for o in range(octaves):
        s = (1 - (gnoise(p * 2.07 ** o + 7.9 * o, seed + o).abs() * 1.25).clamp(max=1)) ** 2 * weight
        total, full = total + s * gain ** o, full + gain ** o
        weight = (s * 2.2).clamp(0, 1)
    return total / full * 1.35


def ramp(x, stops):
    xs = T([s[0] for s in stops])
    c = torch.stack([s[1].float() if torch.is_tensor(s[1]) else T(s[1]) for s in stops])
    x = x.clamp(xs[0], xs[-1])
    k = (torch.searchsorted(xs, x.contiguous()) - 1).clamp(0, len(stops) - 2)
    t = ((x - xs[k]) / (xs[k + 1] - xs[k])).clamp(0, 1)[..., None]
    return c[k] * (1 - t) + c[k + 1] * t


def strips(w, work):
    """Runs work(lat, lon, p, rows) for each strip and joins the arrays it returns."""
    h = w // 2
    lon1, lat1 = T((np.arange(w) + .5) / w * 2 * np.pi - np.pi), T((np.arange(h) + .5) / h * np.pi - np.pi / 2)
    out = {}
    for a in range(0, h, ROWS):
        rows = slice(a, min(a + ROWS, h))
        lat, lon = torch.meshgrid(lat1[rows], lon1, indexing="ij")
        p = stack([lat.cos() * lon.cos(), lat.cos() * lon.sin(), lat.sin()])
        for k, v in work(lat, lon, p, rows).items():
            if k not in out:
                out[k] = np.zeros((h, w) + tuple(v.shape[2:]), np.float32)
            out[k][rows] = v.cpu().numpy()
    return out


def nsmooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def small_craters(w, seed, count, smallest, largest, rays):
    """Heights and brightness of the many small craters, each drawn only where it is."""
    h = w // 2
    lift, shine = np.zeros((h, w), np.float32), np.zeros((h, w), np.float32)
    r = np.random.default_rng(seed + 555)
    for n in range(count):
        c = r.normal(size=3)
        c /= np.linalg.norm(c)
        fresh = n < rays
        size = r.uniform(.012, .03) if fresh else min(smallest / r.uniform(.0, 1) ** .55, largest)
        reach = 9 if fresh else 1.9
        la, lo = np.arcsin(c[2]), np.arctan2(c[1], c[0])
        y, x = (la + np.pi / 2) / np.pi * h, (lo + np.pi) / (2 * np.pi) * w
        ry = int(size * reach / np.pi * h) + 2
        far = min(abs(la) + size * reach, 1.55)
        rx = min(int(size * reach / np.cos(far) / (2 * np.pi) * w) + 2, w // 2 - 1)
        ys, xs = np.arange(max(0, int(y) - ry), min(h, int(y) + ry + 1)), np.arange(int(x) - rx, int(x) + rx + 1) % w
        lat, lon = (ys[:, None] + .5) / h * np.pi - np.pi / 2, (xs[None] + .5) / w * 2 * np.pi - np.pi
        dot = np.sin(lat) * c[2] + np.cos(lat) * np.cos(lon - lo) * np.cos(la)
        d = np.sqrt(np.maximum(2 - 2 * dot, 0)) / size
        at = np.ix_(ys, xs)
        lift[at] += np.where(d < 2, size * 2.4 * (np.exp(-((d - 1) / .17) ** 2) * .5 - .8 * (1 - nsmooth(.5, 1.0, d))), 0)
        shine[at] += (.12 if not fresh else .5) * np.exp(-((d - 1) / .3) ** 2)
        if fresh:                                    # bright streaks thrown out by a young impact
            ang = np.arctan2(lat - la, np.angle(np.exp(1j * (lon - lo))) * np.cos(la))
            a = r.uniform(0, 1, 97)
            a[-1] = a[0]
            streak = np.interp(ang, np.linspace(-np.pi, np.pi, 97), a ** 3)
            shine[at] += .75 * streak * np.exp(-d / 3.2) * (d > .9) * nsmooth(reach, reach * .6, d)
    return lift, shine


def relief(e, strength=.016):
    """Normal map from heights, with slopes measured on the ball so nothing stretches toward the poles."""
    h, w = e.shape
    n = np.empty((h, w, 3), np.float32)
    lat = (np.arange(h) + .5) / h * np.pi - np.pi / 2
    n[..., 0] = (np.roll(e, 1, 1) - np.roll(e, -1, 1)) * (strength * w / (4 * np.pi)) / np.maximum(np.cos(lat), .03)[:, None].astype(np.float32)
    n[..., 1] = -np.gradient(e, axis=0) * (strength * h / np.pi)
    n[..., 2] = 1
    for i in (0, 1):
        n[..., i] = 2.2 * np.tanh(n[..., i] / 2.2)
    n /= np.sqrt((n ** 2).sum(-1, keepdims=True))
    return n


def weather(w, seed, cover):
    """Cloud thickness 0..1: broad weather, spiral storms, fronts, thin high streaks and fields of small puffs."""
    r = np.random.default_rng(seed + 31)
    storms = []
    for i in range(13):
        la = r.choice([-1, 1]) * (r.uniform(.55, 1.05) if i < 9 else r.uniform(.2, .4))
        lo = r.uniform(-np.pi, np.pi)
        storms.append((T([np.cos(la) * np.cos(lo), np.cos(la) * np.sin(lo), np.sin(la)]), r.uniform(.13, .26) if i < 9 else r.uniform(.05, .08),
                       np.sign(la) * r.uniform(2.4, 4.2) * (1 if i < 9 else 1.8)))

    def work(lat, lon, p, rows):
        q, eye = p, 0
        for c, s, turn in storms:
            d2 = 2 - 2 * (p @ c)
            a = turn * exp(-d2 / (s * s))
            near = a[..., None]
            ca, sa = near.cos(), near.sin()
            q = q * ca + torch.linalg.cross(c.expand_as(q), q) * sa + c * (q @ c)[..., None] * (1 - ca)
            eye = eye + exp(-d2 / (.8 * s * s)) * .42 - .9 * exp(-d2 / (.0035 * s * s))
        s = q * T([1, 1, 1.8]) * 2.1
        warp = stack([gfbm(s * 1.2 + 7 * i, seed + 10 * i, 2) for i in range(3)])
        warp2 = stack([gnoise(s * 5 + 2 * warp + 3 * i, seed + 50 + i) for i in range(3)])
        t = s + .75 * warp + .21 * warp2 + .05 * stack([gfbm(s * 14 + 4 * i, seed + 55 + i, 2) for i in range(3)])
        c = gfbm(t, seed + 70, 4, .55) + .52 * gfbm(t * 9, seed + 80, 5 if w > 4096 else 4, .60)
        c = c + eye + .16 * (lat * 6).cos() + .30 * gnoise(p * 1.7, seed + 44) - .10
        puffs = (gfbm(q * w / 75, seed + 95, 2, .6) - .05).clamp(min=0) * smooth(-.6, .1, c)
        c = c + .5 * puffs
        streak = (gfbm(t * T([3, 3, 16]) + 1.5 * warp, seed + 120, 5, .6).clamp(min=0)) * smooth(-.2, .5, warp[..., 0])
        return {"c": c, "streak": streak}

    o = strips(w, work)
    c = o["c"]
    sample = np.concatenate([c[y, ::max(1, int(8 / max(np.cos((y + .5) / (w / 2) * np.pi - np.pi / 2), .05)))] for y in range(0, w // 2, 8)])
    lo, hi = np.quantile(sample, [1 - min(cover, .95), 1 - min(cover, .95) * .16])
    t = np.clip((c - lo) / (hi - lo), 0, 1.25)
    return np.clip(t ** 1.15 * .96 + .22 * o["streak"], 0, .985), t


def refine(w, kind, look, seed, plan, tools, pal):
    """Colour, height, water, roughness and glow at full size. plan holds the settled sea level and height range; tools are star_system's own functions."""
    layout_height, temperature = tools
    sea, top, low = plan["sea"], plan["top"], plan["low"]
    pal = [T(c) for c in pal]
    wetworld = kind in ("living", "ocean")
    airless = kind in ("rock", "ice")
    lift, shine = small_craters(w, seed, *{"rock": (3800, .0022, .02, 7), "ice": (900, .002, .012, 4), "lava": (160, .003, .012, 0), "desert": (260, .003, .014, 1)}.get(kind, (0, 0, 0, 0)))

    def work(lat, lon, p, rows):
        h, q, bend = layout_height(p)
        e0 = torch.where(h > sea, (h - sea) / top, (h - sea) / max(sea - low, 1e-3))
        high = smooth(.05, .5, e0)
        crag = ridged(p * 15 + .5 * bend, seed + 200, 8, .52)
        frag = gfbm(p * 34, seed + 220, 7, .58)
        inland = smooth(-.01, .07, e0) if wetworld or kind == "lava" else 1
        h = h + top * inland * (.05 + .42 * high) * (crag - .42) * (.55 if airless else 1)
        h = h + top * frag * (.030 * smooth(-.16, .0, e0) if wetworld else .028)
        h = h + T(lift[rows])
        e = torch.where(h > sea, (h - sea) / top, (h - sea) / max(sea - low, 1e-3))
        land = e > 0
        if wetworld:
            stops = ((-1, pal[0] * .8), (-.45, pal[0]), (-.10, pal[0] * .8 + pal[1] * .2), (-.022, pal[0] * .3 + pal[1] * .7), (-.0005, pal[1] * 1.35), (0, pal[2] * .7 + T((.30, .26, .17)) * .3),
                     (.012, pal[2]), (.25, pal[3]), (.6, pal[4]), (1, pal[4] * 1.1))
        else:
            stops = ((-1, pal[0]), (-.25, pal[0] * .6 + pal[1] * .4), (-.001, pal[1]), (.0, pal[2]), (.25, pal[3]), (.6, pal[4]), (1, pal[4]))
        col = ramp((e + .05 * frag * land).clamp(-1, 1) if not wetworld else torch.where(land, (e + .06 * frag).clamp(min=.001), e), stops)
        grain = fbm(p * 14, seed + 40, 5)
        fine = gfbm(p * 150, seed + 260, 5, .6)
        col = col * (1 + ((.13 if kind != "lava" else .25) * grain + .16 * fine)[..., None] * land[..., None])
        shape = (.70 + .62 * crag)[..., None]                       # dark valleys, pale crests
        col = torch.where(land[..., None], col * (shape * high[..., None] + (1 - .45 * high[..., None]) * (.86 + .28 * crag[..., None]) * (1 - high[..., None])), col)
        temp = temperature(p, lat, e, grain) + 5 * (crag - .42) * high + 2.2 * frag
        river = torch.zeros_like(e)
        rough = torch.full_like(e, .88)
        glow = torch.zeros_like(e)
        if wetworld:
            dry = smooth(-.25, .45, fbm(q * 1.4 + 3, seed + 80, 5) + .5 * exp(-((lat.abs() - .45) / .16) ** 2) - .38 + .22 * frag)
            sand = T(look.get("desert_color", (.42, .31, .17))) * (1 + .22 * gfbm(p * T([70, 70, 26]), seed + 300, 4))[..., None]
            ground = land & (e < .7)
            col = torch.where(ground[..., None], col * (1 - .85 * dry[..., None]) + sand * (.72 + .5 * crag[..., None]) * .85 * dry[..., None], col)
            woods = (1 - dry) * smooth(1, 9, temp) * smooth(.62, .30, e) * land
            patch = smooth(-.22, .22, gfbm(p * 48, seed + 320, 6, .62) + 1.5 * (woods - .5)) * woods
            col = col * (1 - .8 * patch[..., None]) + pal[2] * T((.36, .52, .42)) * (1 + .35 * fine[..., None]) * .8 * patch[..., None]
            main = exp(-(fbm(q * 3.1 + .3 * bend, seed + 90, 4) / .009) ** 2)
            feeders = exp(-(gfbm(p * 17 + .6 * bend, seed + 340, 3) / .016) ** 2) * .55
            river = torch.maximum(main, feeders) * (e > .003) * (e < .33) * (1 - .75 * dry)
            col = col * (1 - .75 * river[..., None]) + pal[1] * .75 * river[..., None]
            frost = smooth(1.5, -7, temp)[..., None]
            ice = torch.where(land[..., None], pal[5] * (.84 + .22 * crag[..., None]), pal[5] * (1 - .55 * smooth(.62, .95, ridged(p * 40, seed + 360, 4))[..., None]))
            col = col * (1 - frost) + ice * frost
            swell = gfbm(q * T([3, 3, 7]) + 2 * bend, seed + 380, 4)
            col = torch.where(land[..., None], col, col * (1 + .10 * swell[..., None]))
            rough = torch.where(land, .86, torch.where(temp > -2, .36 + .07 * swell, .75))
        elif kind == "ice":
            for f, wide, k in ((2.6, .012, .62), (6.1, .014, .45), (15, .02, .30)):         # long cracks, the older ones crossed by the younger
                g = gfbm(p * f + .35 * bend, seed + int(f * 40), 4, .45) / wide
                line = exp(-g ** 2)
                col = col * (1 - k * line[..., None]) + (pal[0] * .7 + pal[1] * .3) * k * line[..., None]
                e = e + .035 * (exp(-(g.abs() - 1.8) ** 2) - .8 * line)
            rough = .55 + .25 * crag.clamp(0, 1)
        elif kind == "desert":
            dunes = ridged(p * T([95, 60, 150]) + 3 * bend, seed + 400, 3)
            flat = smooth(.35, .05, e) * smooth(-.1, .3, vnoise(q * 1.7, seed + 410))
            e = e + .012 * dunes * flat
            col = col * (1 + .28 * (dunes - .45) * flat)[..., None]
            gorge = exp(-(gfbm(q * 2.4 + .5 * bend, seed + 420, 5) / .014) ** 2) * smooth(.0, .12, e)
            e = e - .10 * gorge
            col = col * (1 - .45 * gorge[..., None]) * (1 + .16 * torch.sin(e * 90 + 3 * grain) * smooth(.1, .4, e))[..., None]
        elif kind == "lava":
            g = torch.minimum(gfbm(p * 7 + .5 * bend, seed + 430, 6, .55).abs() / .022, gfbm(p * 19, seed + 440, 5, .55).abs() / .03)
            seam = exp(-g ** 2) * smooth(.34, .02, e)
            crust = smooth(.25, .75, ridged(p * 26, seed + 450, 5))
            pool = smooth(.02, -.05, e) * (.35 + .9 * crust)
            glow = (pool + .9 * seam).clamp(0, 1.2)
            col = col * (1 - .8 * seam[..., None]) + pal[0] * .8 * seam[..., None]
        if not wetworld and kind != "lava":
            cap = smooth(.62, .95, e + .1 * frag)[..., None] * (.8 if kind != "rock" else .35)
            col = col * (1 - cap) + pal[5] * cap
        if kind == "rock":
            col = col * (1 - .34 * smooth(-.05, .35, vnoise(q * .9, seed + 460) + .12 * frag))[..., None]
        if shine.any():
            col = col * (1 + T(shine[rows]))[..., None]
        if wetworld:
            green, bright = patch, dry * ground
        elif kind == "desert":
            green, bright = 0 * e, flat
        else:
            green, bright = 0 * e, cap[..., 0] if kind != "lava" else 0 * e
        shore = .5 + .5 * torch.sign(e) * e.abs().clamp(max=1) ** .5
        wet = (e <= 0) & wetworld & (temp > -2)
        return {"col": col.clamp(0, 1), "e": e, "wet": wet, "rough": rough, "glow": glow, "ground": stack([shore, green, bright]).clamp(0, 1)}

    return strips(w, work)


def bands(w, look, kind, seed):
    """A giant's cloud tops: belts sheared into streamers, eddies along every edge, and storms that wind the belts up."""
    colors = [np.array(c) for c in look.get("bands", ((.52, .40, .28), (.68, .58, .44), (.42, .27, .17), (.74, .67, .55)) if kind == "gas"
                                            else ((.16, .34, .48), (.22, .44, .56), (.18, .38, .54), (.28, .50, .60)))]
    sharp = 1.0 if kind == "gas" else .3
    r = np.random.default_rng(seed)
    storms = [(r.uniform(-.9, .9), r.uniform(-np.pi, np.pi), r.uniform(.04, .13)) for _ in range(int(look.get("storms", 5)))]
    knots3 = [(x, (v, 0, 0)) for x, v in zip(range(-20, 21), r.uniform(0, len(colors) - 1, 41))]
    small = np.random.default_rng(seed + 8)
    storms += [(small.choice([-1, 1]) * small.uniform(.35, .75), small.uniform(-np.pi, np.pi), small.uniform(.010, .022)) for _ in range(int(26 * sharp))]

    def work(lat, lon, p, rows):
        s = p * T([1, 1, 3.5])
        turn = stack([gfbm(s * 2.6 + 9 * i, seed + 3 * i, 2) for i in range(3)])
        s1 = s * 2.2 + .6 * turn
        curl = stack([gfbm(s1 * 4 + 5 * i, seed + 20 + 3 * i, 3, .55) for i in range(3)])
        swirl = gfbm(s1 + .16 * curl, seed + 5, 9, .52)
        y = lat * look.get("band_count", 7) / 1.6 + .20 * sharp * swirl
        tint = 0
        for a, o, size in storms:
            dx, dy = (torch.remainder(lon - o + math.pi, math.tau) - math.pi) * math.cos(a) / 1.9, lat - a
            d = torch.hypot(dx, dy) / size
            g = exp(-d ** 2)
            y = y + (1.1 if size > .03 else .5) * g * torch.cos(3 * d + torch.atan2(dy, dx) + 1.5 * curl[..., 0] * g)
            tint = tint + (.0 if size > .03 else .30) * exp(-(d * 1.6) ** 2)
        t = ramp(y + 1.2 * vnoise(stack([y * 2.5, y * 0, y * 0]), seed + 30), knots3)[..., 0]
        thread = ridged(s1 * T([5, 5, 13]) + 1.6 * curl, seed + 60, 5, .55)
        t = t + sharp * .55 * (thread - .45)
        col = ramp(t, list(enumerate(colors))) * (1 + sharp * (.12 * swirl + .30 * (thread - .45)) + tint)[..., None]
        return {"col": col.clamp(0, 1), "e": .5 * swirl + .4 * thread}

    return strips(w, work)


def layout(kind, look, seed, fine):
    """star_system.layout on the graphics card."""
    pits = []
    if kind in ("rock", "ice", "lava") or look.get("craters"):
        r = np.random.default_rng(seed)
        for _ in range(int(look.get("craters", 260 if kind == "rock" else 60 if kind == "ice" else 20))):
            c = r.normal(size=3)
            c /= np.linalg.norm(c)
            pits.append((T(c), min(.012 / r.uniform(.03, 1) ** .7, .17)))

    def height(p):
        q = p * look.get("continent_scale", 1.6) + 9.1
        bend = stack([vnoise(q * 1.3 + 5 * i, seed + 60 + i) for i in range(3)])
        h = fbm(q + .55 * bend, seed, fine)
        ridge = (1 - fbm(q * 2.3 + .3 * bend, seed + 20, 6).abs()) ** 3
        h = h + .35 * ridge * smooth(-.1, .5, h)
        for c, size in pits:
            dot = p @ c
            if dot.max() < math.cos(min(2 * size, 3)):
                continue
            d = torch.arccos(dot.clamp(-1, 1)) / size
            h = h + torch.where(d < 2, size * 2.6 * (exp(-((d - 1) / .16) ** 2) * .5 - .8 * (1 - smooth(.55, 1.0, d))), 0 * d)
        return h, q, bend

    return height


def web(at, seed):
    """How bright the streets are at these points of the ball."""
    return np.concatenate([ridged(T(at[i:i + 1000000]) * 210, seed, 4, .7).cpu().numpy() for i in range(0, len(at), 1000000)]) if len(at) else np.zeros(0)


def to_srgb(c):
    return np.where(c <= .0031308, c * 12.92, 1.055 * np.maximum(c, 1e-6) ** (1 / 2.4) - .055)


def save(path, a, quality=90):
    """a: rows from south to north, 0..1; one, three or four channels."""
    a = (np.clip(a[::-1], 0, 1) * 255 + .5).astype(np.uint8)
    im = Image.fromarray(a)
    im.save(path, quality=quality, subsampling=0) if path.endswith("jpg") else im.save(path, compress_level=4)


def star(w, temperature, seed):
    """Convection, bright arcs and spots. Richer than the true pale tints, so an orange star reads as orange."""
    c = T([np.interp(temperature, (2800, 3600, 4400, 5200, 5800, 6600, 7600, 10000), row) for row in
           ((1, 1, 1, 1, 1, 1, .80, .45), (.10, .17, .27, .42, .58, .80, .86, .65), (.01, .02, .035, .07, .16, .50, 1, 1))])

    def work(lat, lon, p, rows):
        arcs = ridged(p * 5 + .5 * stack([gfbm(p * 4 + 5 * i, seed + 70 + i, 3) for i in range(3)]), seed + 9, 7, .6)
        g = (.42 + .30 * gfbm(p * 26, seed, 6, .62) + .45 * arcs).clamp(0, 1)
        s = gfbm(p * 3.1, seed + 30, 6, .5) * exp(-((lat.abs() - .35) / .22) ** 2)
        spots = smooth(.40, .50, s) * .55 + smooth(.50, .56, s) * .4
        return {"col": (c ** (1.35 - .5 * g[..., None]) * (.50 + .70 * g[..., None]) * (1 - spots[..., None])).clamp(0, 1)}

    return strips(w, work)["col"]


def paint(b, facts, G, out, bodies):
    """Every picture for one body, written into the folder out; returns what the model builder needs to know."""
    key, kind, look = G["slug"](facts["name"]), b["kind"], b.get("look", {})
    seed = G["SEED"] * 1000 + sum(map(ord, b["name"]))
    home = facts["name"] == G["spec"]["home"]
    w = 8192 if home or facts["radius_km"] > 4000 else 4096
    at = lambda n: os.path.join(out, f"{key}_{n}")
    info = {"kind": kind, "radius_km": round(float(facts["radius_km"]), 1)}
    if kind == "star":
        save(at("color.jpg"), to_srgb(star(4096, facts["temperature_k"], G["SEED"])))
    elif kind in ("gas", "icegiant"):
        o = bands(w, look, kind, seed)
        save(at("color.jpg"), to_srgb(o["col"]))
        save(at("normal.jpg"), relief(o["e"], .004)[::2, ::2] * .5 + .5)
    else:
        plan_w = 2048 if home else 1024
        maps = G["surface"](b, facts, plan_w)
        pal = look.get("palette", G["PALETTES"][kind])
        still = facts["tidally_locked"] and facts["orbits"] == G["star"]["name"]
        mean, swing = facts["mean_temperature_c"], look.get("temperature_swing", 26)
        warm = lambda p, lat, e, grain: (mean + 62 * (p[..., 0] - .25) if still else mean + swing * (1.35 * lat.cos().clamp(min=0) ** 1.2 - .95)) - 38 * e.clamp(0, 1) + 4 * grain
        d = refine(w, kind, look, seed, maps[8], (layout(kind, look, seed, 9 if home else 8), warm), pal)
        save(at("color.jpg"), to_srgb(d["col"]))
        save(at("normal.jpg"), relief(np.maximum(d["e"], 0) if kind in ("living", "ocean", "lava") else d["e"]) * .5 + .5, 92)
        save(at("rough.jpg"), np.stack([0 * d["rough"], d["rough"], 0 * d["rough"]], -1)[::2, ::2])          # packed as glTF expects
        save(os.path.join(bodies, f"{key}_ground.jpg"), d["ground"][::2, ::2], 92)
        info["ground"] = f"{key}_ground.jpg"
        if kind in ("living", "ocean"):
            info["shallow"], info["shore"] = [round(float(c) * 1.2, 4) for c in pal[1]], [round(float(c), 4) for c in pal[2]]
        if kind == "lava":
            save(at("glow.jpg"), to_srgb((np.array(pal[0]) * d["glow"][..., None]).clip(0, 1)))
        if home:
            save(at("lights.png"), np.dstack([np.broadcast_to(to_srgb(np.array(G["spec"].get("settlement", {}).get("light_color", (1.0, .68, .34)))), (w // 2, w, 3)),
                                              G["settle"](facts, b, maps, d["wet"] < .5, w)]))
        del d
        cover = look.get("clouds", {"living": .5, "ocean": .55}.get(kind, 0))
        if cover:
            a, thick = weather(w, G["SEED"] + 300 + len(key), cover)
            save(at("clouds.png"), np.dstack([np.broadcast_to(to_srgb(np.array(look.get("cloud_color", (.86, .88, .90)))), (w // 2, w, 3)), np.round(a * 60) / 60]))
            save(at("cloud_relief.jpg"), relief(thick, .0022)[::2, ::2] * .5 + .5)
    json.dump(info, open(at("info.json"), "w"))
    print("PAINTED", facts["name"], kind, w, flush=True)
