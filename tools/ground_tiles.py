"""python ground_tiles.py [name ...] : seamless close-up pictures for worlds seen from low orbit, made on the graphics card.
Writes ../shared/ground/<name>.png, 2048 x 2048, RGBA: R,G = normal x,y; B = height; A = brightness (0.5 = leave the color as it is)."""
import os, sys, math, torch, numpy as np
from PIL import Image
D = "cuda" if torch.cuda.is_available() else "cpu"
N = 2048
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "shared", "ground")
os.makedirs(OUT, exist_ok=True)
ax = (torch.arange(N, device=D) + .5) / N
Y, X = torch.meshgrid(ax, ax, indexing="ij")
smooth = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(((x - a) / (b - a)).clamp(0, 1))
unit = lambda h: (h - lo(h)) / (hi(h) - lo(h))
pick = lambda h, q: torch.quantile(h[::4, ::4].reshape(-1), q)
lo, hi = lambda h: pick(h, .004), lambda h: pick(h, .996)


def g(x, y, per, seed):
    """Gradient noise that repeats every `per` cells."""
    r = torch.Generator(device=D).manual_seed(seed)
    a = torch.rand(per, per, generator=r, device=D) * math.tau
    x, y = x * per + (seed * .6180339) % 1 + seed % 7, y * per + (seed * .7548777) % 1 + seed % 5     # octaves never line up
    i, j = x.floor().long(), y.floor().long()
    fx, fy = x - i, y - j
    u, v = (f * f * f * (f * (f * 6 - 15) + 10) for f in (fx, fy))
    c = lambda dx, dy: (lambda t: t.cos() * (fx - dx) + t.sin() * (fy - dy))(a[(j + dy) % per, (i + dx) % per])
    p, q = c(0, 0) * (1 - u) + c(1, 0) * u, c(0, 1) * (1 - u) + c(1, 1) * u
    return 1.5 * (p * (1 - v) + q * v)


def fb(x, y, per, seed, octaves, gain=.5):
    return sum(gain ** o * g(x, y, per * 2 ** o, seed + o) for o in range(octaves) if per * 2 ** o <= N)


def rid(x, y, per, seed, octaves, gain=.5):
    t, w = 0, 1.0
    for o in range(octaves):
        s = (1 - (g(x, y, per * 2 ** o, seed + o).abs() * 1.4).clamp(max=1)) ** 2 * w
        t, w = t + s * gain ** o, (s * 2.2).clamp(0, 1)
    return t


def cells(x, y, per, seed):
    """Distance to the nearest and second nearest of scattered points, and a random number for each cell."""
    r = torch.Generator(device=D).manual_seed(seed)
    P, tag = torch.rand(per, per, 2, generator=r, device=D), torch.rand(per, per, generator=r, device=D)
    x, y = x * per, y * per
    i, j = x.floor().long(), y.floor().long()
    d1, d2, who = torch.full_like(x, 9), torch.full_like(x, 9), torch.zeros_like(x)
    for dj in (-1, 0, 1):
        for di in (-1, 0, 1):
            q = P[(j + dj) % per, (i + di) % per]
            d = torch.hypot(i + di + q[..., 0] - x, j + dj + q[..., 1] - y)
            near = d < d1
            d2 = torch.where(near, d1, torch.minimum(d2, d))
            who, d1 = torch.where(near, tag[(j + dj) % per, (i + di) % per], who), torch.minimum(d, d1)
    return d1, d2, who


def erode(h, steps, rain=.012, carry=.9, scale=140.):
    """Water runs over the land, digs valleys and drops what it carries: flow in pipes between neighbouring cells, wrapping at the edges."""
    h = h * scale
    w, s = torch.zeros_like(h), torch.zeros_like(h)
    f = [torch.zeros_like(h) for _ in range(4)]
    to = ((0, 1), (0, -1), (1, 1), (1, -1))                       # axis, direction
    dt, flow = .12, 0
    for n in range(steps):
        w = w + rain * dt
        top = h + w
        f = [(q + dt * 9 * (top - torch.roll(top, -k, a))).clamp(min=0) for q, (a, k) in zip(f, to)]
        total = sum(f)
        k = (w / (total * dt + 1e-6)).clamp(max=1)
        f = [q * k for q in f]
        come = [torch.roll(q, k_, a) for q, (a, k_) in zip(f, to)]
        w2 = (w + dt * (sum(come) - sum(f))).clamp(min=0)
        vy, vx = (come[0] - f[1] + f[0] - come[1]) / 2, (come[2] - f[3] + f[2] - come[3]) / 2
        speed = torch.hypot(vx, vy) / ((w + w2) / 2 + .02)
        gy, gx = (torch.roll(h, -1, 0) - torch.roll(h, 1, 0)) / 2, (torch.roll(h, -1, 1) - torch.roll(h, 1, 1)) / 2
        slope = torch.hypot(gx, gy)
        slope = slope / torch.sqrt(1 + slope ** 2)
        cap = carry * slope.clamp(min=.03) * speed.clamp(max=6) * (w2 * 8).clamp(max=1)
        move = torch.where(cap > s, .25 * (cap - s), .25 * (cap - s)) * dt
        h, s = h - move, (s + move).clamp(min=0)
        out = sum(f) * dt / (w2 + 1e-4)
        share = s * out.clamp(max=1)
        s = s - share + sum(torch.roll(share * q / (sum(f) + 1e-9), k_, a) for q, (a, k_) in zip(f, to))
        w = w2 * (1 - .018 * dt)
        if n % 6 == 0:                                            # steep sides slump
            for a in (0, 1):
                for d in (1, -1):
                    m = ((h - torch.roll(h, d, a)) - 1.1).clamp(min=0) * .12
                    h = h - m + torch.roll(m, -d, a)
        if n > steps * .7:
            flow = flow + sum(f)
    return h / scale, flow / (steps * .3)


def mountains():
    wx, wy = X + .05 * fb(X, Y, 3, 1, 3), Y + .05 * fb(X, Y, 3, 9, 3)
    h = .62 * rid(wx, wy, 7, 20, 7, .55) + .38 * fb(X, Y, 4, 40, 9, .52)
    h, flow = erode(unit(h), 700, carry=.7)
    h = unit(h)
    river = smooth(.0, 1., torch.log1p(flow * 8) / 3)
    return h, .5 + .34 * (h - .45) - .20 * river + .10 * fb(X, Y, 64, 60, 5, .6), 85


def hills():
    h = unit(fb(X + .03 * fb(X, Y, 4, 2, 3), Y, 4, 80, 9, .52))
    h, flow = erode(h, 1300, scale=60.)
    river = smooth(.02, 1., torch.log1p(flow * 8) / 3)
    fields = fb(X, Y, 24, 90, 6, .65)
    h = unit(h)
    return h, .5 + .16 * fields + .12 * (h - .5) - .26 * river + .06 * smooth(-.1, .1, fb(X, Y, 90, 97, 3)), 40


def forest():
    d1, d2, who = cells(X + .004 * fb(X, Y, 60, 5, 3), Y + .004 * fb(X, Y, 60, 6, 3), 210, 100)
    crowns = (1 - d1).clamp(min=0)
    stand = fb(X, Y, 7, 110, 7, .6)
    clearing = smooth(.42, .62, stand + .25 * fb(X, Y, 60, 118, 4))
    streams = torch.exp(-(fb(X, Y, 5, 125, 5, .5) / .012) ** 2)
    base = fb(X, Y, 5, 130, 8, .55)
    h = .55 * unit(base) + .22 * crowns * (1 - clearing) + .08 * who
    return h - .15 * streams, .44 + .11 * stand + .13 * (crowns - .5) + .06 * (who - .5) + .24 * clearing - .22 * streams, 26


def dunes():
    bend = .035 * fb(X, Y, 3, 140, 4)
    big = X * 1.0 + bend
    phase = (big * 26 + 1.1 * fb(X, Y, 6, 150, 4)) % 1
    crest = torch.where(phase < .72, phase / .72, (1 - phase) / .28) ** 1.3
    size = smooth(-.45, .35, fb(X, Y, 4, 160, 4))
    ripple = (((X + 1.4 * bend) * 150 + 1.2 * fb(X, Y, 14, 170, 3)) % 1 - .5).abs() * 2
    h = crest * size * .8 + .10 * ripple + .25 * fb(X, Y, 3, 176, 7)
    return unit(h), .5 + .20 * (crest - .5) * size + .07 * (ripple - .5) + .08 * fb(X, Y, 12, 180, 6, .6), 34


def craters():
    h = .10 * fb(X, Y, 4, 200, 9, .58)
    tone = .08 * fb(X, Y, 10, 210, 7, .62)
    r = np.random.default_rng(7)
    for n in range(5200):
        s = min(.0022 / r.uniform(.0, 1) ** .62, .085)
        cx, cy, age = r.uniform(), r.uniform(), r.uniform(.25, 1)
        k = int(s * 2.6 * N) + 2
        ys, xs = (torch.arange(int(c * N) - k, int(c * N) + k + 1, device=D) for c in (cy, cx))
        if len(ys) > N:
            continue
        d = torch.hypot((ys[:, None] + .5) / N - cy, (xs[None] + .5) / N - cx) / s
        d = d * (1 + .05 * h[ys % N][:, xs % N] / .1)
        rim, bowl = torch.exp(-((d - 1) / .16) ** 2) + .25 * torch.exp(-((d - 1).clamp(min=0) / .5)) * (d > 1), 1 - smooth(.35, 1., d)
        at = (ys % N)[:, None], (xs % N)[None]
        h[at] = h[at] * (1 - .6 * bowl * age) + age * s * (1.15 * rim - 1.9 * bowl + (.5 * torch.exp(-(d / .16) ** 2) if s > .03 else 0))
        tone[at] = tone[at] + age ** 4 * .16 * (rim + .6 * torch.exp(-d)) * (d < 2.4)
    return unit(h), .5 + tone + .25 * (unit(h) - .5), 60


def ice():
    wx, wy = X + .02 * fb(X, Y, 5, 220, 4), Y + .02 * fb(X, Y, 5, 230, 4)
    h, tone = .35 * fb(X, Y, 4, 240, 8, .55), .07 * fb(X, Y, 8, 250, 7, .6)
    for per, wide, k in ((3, .016, 1.), (6, .02, .7), (13, .035, .45), (30, .06, .25)):
        v = fb(wx, wy, per, 260 + per, 3, .35) / wide
        h = h + k * (.55 * torch.exp(-(v.abs() - 1.6) ** 2) - .8 * torch.exp(-v ** 2))
        tone = tone - .20 * k * torch.exp(-v ** 2) + .06 * k * torch.exp(-(v.abs() - 1.6) ** 2)
    d1, d2, who = cells(wx, wy, 34, 290)
    edge = 1 - smooth(.0, .09, d2 - d1)
    return unit(h - .3 * edge), .52 + tone - .10 * edge + .05 * (who - .5), 38


def snow():
    h = fb(X + .02 * fb(X, Y, 5, 300, 3), Y, 5, 310, 9, .5) + .22 * rid(X + .3 * Y.sin() * 0, Y, 24, 320, 4)
    crack = torch.exp(-(fb(X, Y, 9, 330, 4, .5) / .012) ** 2) * smooth(.0, .4, fb(X, Y, 4, 340, 3))
    return unit(h - .5 * crack), .54 + .09 * fb(X, Y, 14, 350, 6, .6) - .22 * crack, 24


def lava():
    wx, wy = X + .012 * fb(X, Y, 9, 360, 5), Y + .012 * fb(X, Y, 9, 370, 5)
    big, small = cells(wx, wy, 11, 380), cells(wx + .004 * fb(X, Y, 40, 385, 3), wy, 46, 390)
    gap = torch.maximum(1 - smooth(.0, .07, big[1] - big[0]), .7 * (1 - smooth(.0, .06, small[1] - small[0])) * smooth(.3, .6, big[2]))
    rope = rid(X, Y, 30, 400, 5)
    h = .5 + .25 * fb(X, Y, 6, 410, 7) + .12 * rope + .15 * big[2]
    return (unit(h) * .8 + .2) * (1 - gap), .42 + .22 * (rope - .5) + .16 * (big[2] - .5) + .08 * (small[2] - .5), 34


def sea():
    swell = 0
    r = np.random.default_rng(3)
    for n in range(110):                                            # many small waves, mostly running one way
        k = int(r.uniform(3.2, 10.5) ** 2)
        a = r.normal(.6, .55)
        kx, ky = round(k * math.cos(a)), round(k * math.sin(a))
        swell = swell + torch.sin(math.tau * (kx * X + ky * Y) + r.uniform(0, 6.3) + 1.5 * g(X, Y, 8, 500 + n)) / (k ** .75)
    wind = fb(X, Y, 5, 420, 7, .58)
    slick = torch.exp(-(fb(X + .03 * wind, Y, 4, 430, 5) / .05) ** 2)
    return unit(swell * (1 + .5 * wind)), .5 + .09 * wind + .05 * slick + .03 * unit(swell), 9


def clouds():
    d1, d2, who = cells(X + .012 * fb(X, Y, 20, 440, 5), Y + .012 * fb(X, Y, 20, 450, 5), 34, 460)
    puff = (1 - d1 * 1.1).clamp(min=0) ** .8
    billow = sum(.55 ** o * (1 - (g(X, Y, 10 * 2 ** o, 470 + o).abs() * 1.6).clamp(max=1)) for o in range(7))
    h = unit(.55 * unit(billow) + .35 * puff + .45 * unit(fb(X, Y, 4, 480, 8, .55)))
    return h, .5 + .20 * (h - .5), 34


def stir(seed, steps, size=512, keep=(.16, .42)):
    """Two-dimensional turbulence that wraps at the edges. Returns where each point of the finished flow came from (at the ends of
    the last parts of the run, longest first) and the flow's spin."""
    k = torch.fft.fftfreq(size, 1 / size, device=D)
    kx, ky = k[None, :size // 2 + 1].abs(), k[:, None]
    k2 = kx ** 2 + ky ** 2
    r = torch.Generator(device=D).manual_seed(seed)
    ring = torch.exp(-((k2.sqrt() - 9) / 4) ** 2)
    wh = torch.fft.rfft2(torch.randn(size, size, generator=r, device=D)) * ring
    calm, cut = torch.exp(-(k2 / (size * .36) ** 2) ** 4 * .8), (k2.sqrt() < size / 3)
    back = lambda f: torch.fft.irfft2(f, s=(size, size))
    wh = wh / back(wh).std()
    p = (torch.arange(size, device=D) + .5) / size
    y0, x0 = torch.meshgrid(p, p, indexing="ij")

    def look(f, x, y):                                       # bicubic, wrapping
        u, v = x * size - .5, y * size - .5
        i, j = u.floor(), v.floor()
        u, v, i, j = u - i, v - j, i.long(), j.long()
        w = lambda t: (((-.5 * t + 1.) * t - .5) * t, (1.5 * t - 2.5) * t * t + 1, ((-1.5 * t + 2.) * t + .5) * t, (.5 * t - .5) * t * t)
        wx, wy = w(u), w(v)
        return sum(wy[m] * sum(wx[n] * f[..., (j + m - 1) % size, (i + n - 1) % size] for n in range(4)) for m in range(4))

    starts, maps = [int(steps * (1 - q)) for q in sorted(keep, reverse=True)], {}
    for n in range(steps):
        psi = wh / k2.clamp(min=1)
        vx, vy = back(1j * ky * psi) / math.tau, back(-1j * kx * psi) / math.tau
        dt = .9 / size / torch.hypot(vx, vy).max()
        for q in starts:
            if n == q:
                maps[q] = torch.zeros(2, size, size, device=D)
        mx, my = x0 - vx * dt / 2, y0 - vy * dt / 2
        dx, dy = look(vx, mx, my) * dt, look(vy, mx, my) * dt
        for q in maps:
            maps[q] = look(maps[q], x0 - dx, y0 - dy) - torch.stack([dx, dy])
        wh = torch.fft.rfft2(look(back(wh * calm), x0 - dx, y0 - dy)) * cut
    up = lambda f: torch.nn.functional.interpolate(torch.nn.functional.pad(f[None], (2, 2, 2, 2), mode="circular"), scale_factor=N // size, mode="bicubic")[0][:, 2 * N // size:-2 * N // size, 2 * N // size:-2 * N // size]
    return [up(maps[q]) for q in starts], up(back(wh)[None])[0]


def streamers():
    (far, late), spin = stir(530, 650)
    old = unit(fb(X + far[0], Y + far[1], 7, 540, 6, .55))              # long-stirred: fine threads
    new = unit(fb(X + late[0], Y + late[1], 14, 550, 6, .6))            # newly stirred: billows
    eye = (spin / (3 * spin.std())).clamp(-1, 1)
    pops = smooth(.30, .62, fb(X + late[0], Y + late[1], 90, 560, 4, .6)) * smooth(.45, .75, new)     # small storm towers in rows
    f = torch.fft.fftfreq(N, 1 / N, device=D)
    soft = lambda q, px: torch.fft.ifft2(torch.fft.fft2(q) * torch.exp(-2 * (math.pi * px / N) ** 2 * (f[None] ** 2 + f[:, None] ** 2))).real
    puff = fb(X + late[0] * .6, Y + late[1] * .6, 38, 570, 5, .55)
    h = unit(soft(.45 * old + .55 * new + .12 * eye, 5) + .10 * soft(puff, 1.5) + .10 * soft(pops, 1.5))       # billows; the threads are only color
    return h, soft(.5 + .52 * (old - .5) + .30 * (new - .5) + .07 * puff + .12 * pops, .7), 24


def granules():
    d1, d2, who = cells(X + .004 * fb(X, Y, 40, 560, 4), Y + .004 * fb(X, Y, 40, 570, 4), 70, 580)
    lane = 1 - smooth(.0, .28, d2 - d1)
    h = unit((1 - lane) * (.7 + .3 * who) + .25 * fb(X, Y, 9, 590, 6))
    return h, .30 + .34 * h + .10 * fb(X, Y, 5, 600, 6), 14


def city():
    h = torch.zeros_like(X)
    for per, wide, k in ((5, .035, 1.), (14, .05, .7), (40, .09, .45)):
        d1, d2, who = cells(X + .01 * fb(X, Y, 8, 610, 3), Y + .01 * fb(X, Y, 8, 620, 3), per, 630 + per)
        h = torch.maximum(h, k * (1 - smooth(.0, wide, d2 - d1)))
    blocks = cells(X, Y, 190, 640)
    lamps = (1 - smooth(.05, .32, blocks[0])) * (blocks[2] > .35) * (.3 + .7 * blocks[2])
    quarter = smooth(-.25, .3, fb(X, Y, 7, 650, 5, .6))
    v = (h * .9 + .8 * lamps * quarter).clamp(0, 1)
    return v, v, 4


ALL = [mountains, hills, forest, dunes, craters, ice, snow, lava, sea, clouds, streamers, granules, city]
if __name__ == "__main__":
    want = sys.argv[1:]
    sheet = []
    for f in ALL:
        if want and f.__name__ not in want:
            continue
        h, tone, steep = f()
        h = h.clamp(0, 1)
        if f is not city:
            tone = tone - tone.mean() + .5
        nx, ny = (torch.roll(h, 1, 1) - torch.roll(h, -1, 1)) * steep / 2, (torch.roll(h, 1, 0) - torch.roll(h, -1, 0)) * steep / 2
        z = torch.sqrt(1 + nx ** 2 + ny ** 2)
        px = torch.stack([nx / z * .5 + .5, ny / z * .5 + .5, h, tone.clamp(0, 1)], -1)
        a = (px.flip(0) * 255 + .5).clamp(0, 255).byte().cpu().numpy()
        Image.fromarray(a, "RGBA").save(os.path.join(OUT, f.__name__ + ".png"))
        lit = ((nx * -.5 + ny * .5 + .75) / z).clamp(0, 1) * (tone.clamp(0, 1) * 1.6)
        sheet.append(Image.fromarray((lit.flip(0).clamp(0, 1) * 255).byte().cpu().numpy()).resize((640, 640)))
        print("TILE", f.__name__, f"tone {tone.mean():.2f} height {h.mean():.2f}", flush=True)
    c = 5
    im = Image.new("L", (640 * c, 640 * -(-len(sheet) // c)))
    for i, s in enumerate(sheet):
        im.paste(s, (i % c * 640, i // c * 640))
    if not want:
        im.save(os.path.join(OUT, "preview.jpg"))
