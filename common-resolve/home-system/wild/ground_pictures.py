"""The ground of Verity's wild place as seen at one's feet:  python ground_pictures.py [name ...]

Writes pictures/<name>_color.jpg, _normal.jpg and _height.jpg, 2048 x 2048, seamless. Sizes in meters are in TILE. Nothing is photographed: leaves, needles of grass, pebbles and
cracks are drawn one by one, and lie over each other.
"""
import os
import sys

import numpy as np
from PIL import Image
from scipy import ndimage as ndi
from scipy.spatial import cKDTree

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "pictures")
TILE = {"litter": 2.0, "moss": 1.5, "gravel": 2.0, "path": 2.0, "rock": 4.0}
N = 2048
U, V = np.meshgrid((np.arange(N) + .5) / N, (np.arange(N) + .5) / N)
smooth = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))     # noqa: E731


def noise(rng, size, slope=2.0, stretch=(1, 1)):
    """Seamless clouds: size is the largest wave as a share of the tile; slope says how fast the small ones fade."""
    fx, fy = np.meshgrid(np.fft.fftfreq(N, 1 / N) * stretch[0], np.fft.fftfreq(N, 1 / N) * stretch[1])
    f = np.hypot(fx, fy)
    amp = np.where(f > 0, 1 / (1 + (f * size) ** 2) ** (slope / 2), 0)
    n = np.fft.ifft2(np.fft.fft2(rng.standard_normal((N, N))) * amp).real
    return n / n.std()


def cells(rng, count, squash=.0):
    """Distance to the nearest and second nearest of count points, and which one it is."""
    p = rng.random((count, 2))
    q = np.concatenate([p + [a, b] for a in (-1, 0, 1) for b in (-1, 0, 1)])
    d, i = cKDTree(q).query(np.stack([U, V], -1).reshape(-1, 2), 2, workers=-1)
    return d[:, 0].reshape(N, N), d[:, 1].reshape(N, N), (i[:, 0] % count).reshape(N, N), (i[:, 1] % count).reshape(N, N)


def leaf(rng, kind):
    """One fallen leaf, lying flat: where it is, how high, and how bright. Pointed, toothed, with veins, curled at the rim."""
    L = int(rng.uniform(38, 70) * (1.15 if kind == "elm" else .8 if kind == "birch" else 1.0))
    y, x = np.mgrid[-L // 2 - 4:L // 2 + 5, -L // 2 - 4:L // 2 + 5].astype(float)
    a = rng.uniform(0, 2 * np.pi)
    s, t = (x * np.cos(a) + y * np.sin(a)) / L + .5, (-x * np.sin(a) + y * np.cos(a)) / L
    t = t + .10 * rng.normal() * (s - .5) ** 2 * 4
    wide = {"elm": .29, "birch": .33, "hazel": .38}[kind] * np.clip(np.sin(np.pi * np.clip(s, 0, 1) ** {"elm": .8, "birch": .62, "hazel": 1.1}[kind]), 0, 1) ** .8
    wide = wide * (1 + .07 * np.abs(((s * 11) % 1) * 2 - 1))
    mask = (np.abs(t) < wide) & (s > .02) & (s < .98)
    stalk = (np.abs(t) < .012) & (s < .05) & (s > -.12)
    rib = np.exp(-(t / .012) ** 2)
    vein = np.exp(-((((s - np.abs(t) * .9) * 8) % 1 - .5) / .10) ** 2) * (np.abs(t) < wide * .95)
    curl = rng.uniform(-1, 1) * (t / .3) + rng.uniform(.4, 1.8) * (t / .3) ** 2 + rng.uniform(-.6, 1) * (s - .5) ** 2 * 4
    for _ in range(rng.integers(0, 3)):                          # something has eaten of it
        c = rng.uniform(.2, .8), rng.uniform(-.2, .2)
        mask &= np.hypot(s - c[0], t - c[1]) > rng.uniform(.02, .07)
    return mask | stalk, 2.0 + 2.6 * curl + 1.0 * rib + .5 * vein, 1 - .22 * rib - .16 * vein + .10 * (t > 0)


def lay(rng, H, C, count, tones, kinds=("elm", "birch", "hazel"), where=None):
    """Leaves fall, one over another."""
    for _ in range(count):
        m, h, b = leaf(rng, kinds[rng.integers(len(kinds))])
        cy, cx = rng.integers(0, N, 2)
        if where is not None and rng.random() > where[cy, cx]:
            continue
        iy, ix = (np.arange(m.shape[0]) + cy) % N, (np.arange(m.shape[1]) + cx) % N
        g = np.ix_(iy, ix)
        under = H[g]
        lie = np.median(under[m]) * .8 + .2 * under.max()
        top = lie + h
        put = m & (top > under - 1.5)
        tone = np.array(tones[rng.integers(len(tones))]) * rng.uniform(.65, 1.2)
        spots = 1 - .35 * (ndi.gaussian_filter(rng.standard_normal(m.shape), 2.2) > .22)
        H[g] = np.where(put, np.maximum(top, under + .3), under)
        c = C[g]
        shade = under * 0 + 1
        c[put] = (tone * (b * spots * shade)[put][:, None])
        C[g] = c


def strokes(rng, H, C, count, length, width, tones, lift=2.5, bend=.5, where=None):
    """Blades, stems and twigs, each a bent line."""
    for _ in range(count):
        x, y = rng.random(2) * N
        if where is not None and rng.random() > where[int(y) % N, int(x) % N]:
            continue
        a, L, w = rng.uniform(0, 2 * np.pi), rng.uniform(*length), rng.uniform(*width)
        n = int(L * 1.5) + 2
        ang = a + np.cumsum(np.full(n, rng.normal(0, bend) / n))
        px, py = x + np.cumsum(np.cos(ang)) * L / n, y + np.cumsum(np.sin(ang)) * L / n
        r = int(np.ceil(w)) + 1
        o = np.arange(-r, r + 1) / 1.0
        tone, up = np.array(tones[rng.integers(len(tones))]) * rng.uniform(.6, 1.25), lift * np.sin(np.linspace(.15, 3.0, n)) + .5
        for k in o:
            half = w * np.sin(np.linspace(.35, 3.05, n)) ** .5
            ok = np.abs(k) <= half
            X, Y = (px - np.sin(ang) * k).astype(int) % N, (py + np.cos(ang) * k).astype(int) % N
            h = up + 1.2 * w * np.sqrt(np.clip(1 - (k / np.maximum(half, .3)) ** 2, 0, 1))
            base = H[int(y) % N, int(x) % N] * .6
            take = ok & (base + h > H[Y, X])
            H[Y[take], X[take]] = (base + h)[take]
            C[Y[take], X[take]] = tone * (1 - .25 * abs(k) / max(w, 1))


def finish(name, H, C, deep=1.0, mm=1.0):
    """H in millimeters. Hollows are dark, because little light comes into them."""
    px = TILE[name] * 1000 / N
    wrap = lambda s: ndi.gaussian_filter(H, s, mode="wrap")     # noqa: E731
    hollow = np.clip((wrap(5) - H) / (6 * mm), -.5, 1.4) * .5 + np.clip((wrap(18) - H) / (16 * mm), -.5, 1.4) * .5
    C = C * np.clip(1 - .55 * deep * hollow, .25, 1.25)[..., None]
    h = ndi.gaussian_filter(H, .7, mode="wrap")
    gx, gy = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) / (2 * px), (np.roll(h, -1, 0) - np.roll(h, 1, 0)) / (2 * px)
    n = np.stack([-gx, gy, np.ones_like(h)], -1)                 # picture rows run down, a normal map's green runs up
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    os.makedirs(OUT, exist_ok=True)
    save = lambda a, k: Image.fromarray(np.clip(a * 255 + .5, 0, 255).astype(np.uint8)).save(os.path.join(OUT, f"{name}_{k}.jpg"), quality=91)     # noqa: E731
    C = np.clip(C, 0, 1)
    save(np.where(C < .0031308, C * 12.92, 1.055 * C ** (1 / 2.4) - .055), "color")
    save(n * .5 + .5, "normal")
    lo, hi = np.quantile(H, (.002, .998))
    save((H - lo) / (hi - lo), "height")
    print(name, "mean color", C.mean((0, 1)).round(3), "height", round(hi - lo, 1), "mm", flush=True)


DEAD = [(.22, .125, .055), (.16, .085, .04), (.105, .062, .034), (.27, .17, .075), (.19, .14, .09), (.13, .095, .065), (.30, .21, .07)]


def litter():
    rng = np.random.default_rng(1)
    H = 5 * noise(rng, 5, 2.4) + 1.2 * noise(rng, 60, 1.6)
    C = np.array([.050, .034, .022]) * (1 + .25 * noise(rng, 90, 1.2))[..., None]
    strokes(rng, H, C, 2600, (14, 60), (.6, 1.3), [(.10, .07, .045), (.16, .11, .07), (.06, .045, .03)], 1.5)
    lay(rng, H, C, 3300, [np.array(c) * .62 for c in DEAD])
    strokes(rng, H, C, 170, (60, 260), (1.4, 3.4), [(.10, .075, .055), (.15, .125, .10), (.07, .05, .038)], 5, .7)
    lay(rng, H, C, 2100, DEAD)
    strokes(rng, H, C, 60, (90, 320), (1.5, 4.0), [(.13, .105, .08), (.19, .17, .14)], 8, .6)
    finish("litter", H, C)


def moss():
    rng = np.random.default_rng(2)
    H = 9 * noise(rng, 7, 2.6)
    big = noise(rng, 4, 2.2)
    C = np.array([.055, .050, .020]) * np.ones((N, N, 1))
    tones = [(.085, .125, .022), (.115, .155, .030), (.060, .095, .020), (.15, .175, .045), (.10, .105, .030)]
    strokes(rng, H, C, 90000, (5, 15), (.6, 1.3), tones, 3.2, .8)
    C *= (1 + .16 * big)[..., None]
    strokes(rng, H, C, 2600, (35, 120), (.6, 1.5), [(.16, .19, .05), (.22, .20, .09), (.10, .15, .03), (.28, .24, .13)], 9, .9, smooth(-.4, 1.2, big))
    lay(rng, H, C, 260, DEAD)
    finish("moss", H, C, 1.2)


def stones(rng, count, high, tones, H=None, C=None, grow=1.0):
    d, e, i, _ = cells(rng, count)
    r = np.sqrt(1 / count) * .5
    size, tone = rng.uniform(.55, 1.0, count) * grow, np.array(tones)[rng.integers(len(tones), size=count)] * rng.uniform(.6, 1.35, (count, 1))
    edge = np.minimum((e - d) / (2 * r), 1) * 1.3
    dome = np.sqrt(np.clip(1 - (1 - np.clip(edge / .9, 0, 1)) ** 2, 0, 1)) * (edge > .10)
    up = high * size[i] * dome * (1 + .10 * noise(rng, 40, 2))
    grain = 1 + .16 * noise(rng, 300, 1.0) + .12 * noise(rng, 25, 2)
    c = tone[i] * grain[..., None]
    return up, c, edge > .12


GRAY = [(.23, .22, .20), (.17, .165, .16), (.30, .285, .26), (.25, .215, .17), (.13, .13, .135), (.34, .33, .31), (.20, .155, .12)]


def gravel():
    rng = np.random.default_rng(3)
    H = 5 * noise(rng, 5, 2.4)
    C = np.array([.13, .115, .09]) * (1 + .22 * noise(rng, 250, .8))[..., None]
    for count, high, share in ((26000, 5, .9), (6500, 11, .62), (1300, 26, .42), (220, 55, .30)):
        up, c, on = stones(rng, count, high, GRAY)
        keep = on & (np.take(rng.random(count) < share, cells(np.random.default_rng(0), 4)[2] * 0) if False else (noise(rng, 9, 1.6) > np.quantile(noise(np.random.default_rng(5), 9, 1.6), 1 - share)))
        top = ndi.gaussian_filter(H, 6, mode="wrap") * .7 + up
        put = keep & (top > H)
        H, C = np.where(put, top, H), np.where(put[..., None], c, C)
    lay(rng, H, C, 60, DEAD)
    finish("gravel", H, C, 1.1, 2.0)


def path():
    rng = np.random.default_rng(4)
    H = 5 * noise(rng, 6, 2.6) + .7 * noise(rng, 120, 1.4)
    C = np.array([.105, .074, .048]) * (1 + .14 * noise(rng, 8, 2) + .15 * noise(rng, 300, .8))[..., None]
    up, c, on = stones(rng, 5200, 5, GRAY)
    put = on & (noise(rng, 14, 1.5) > 1.0)
    top = ndi.gaussian_filter(H, 8, mode="wrap") + up
    H, C = np.where(put, top, H), np.where(put[..., None], c * .8, C)
    crumbs, c, on = stones(rng, 60000, 2.2, [(.12, .085, .055), (.085, .06, .04), (.15, .11, .075)])
    put = on & (noise(rng, 30, 1.5) > .5) & ~put
    H, C = np.where(put, H + crumbs, H), np.where(put[..., None], c, C)
    strokes(rng, H, C, 1300, (12, 70), (.5, 1.2), [(.14, .10, .065), (.22, .17, .11)], 1.6)
    strokes(rng, H, C, 7, (500, 1100), (5, 11), [(.15, .115, .08)], 7, 1.1)     # roots that feet have polished
    lay(rng, H, C, 190, [np.array(c) * .8 for c in DEAD])
    finish("path", H, C)


def rock():
    rng = np.random.default_rng(6)
    H = 30 * noise(rng, 4, 2.6) + 9 * noise(rng, 18, 2.0, (1, 2.2)) + 1.6 * noise(rng, 120, 1.3)
    d, e, i, _ = cells(rng, 34)
    crack = np.exp(-((e - d + .006 * noise(rng, 20, 1.8)) / .0045) ** 2)
    step = rng.uniform(-14, 14, 34)[i]
    H += ndi.gaussian_filter(step, 2, mode="wrap") - 26 * crack
    C = np.array([.215, .205, .190]) * (1 + .13 * noise(rng, 6, 2) + .13 * noise(rng, 500, .7) + .09 * noise(rng, 60, 1.3))[..., None]
    C = C * (1 + .12 * smooth(.6, 1.6, noise(rng, 7, 1.8)) [..., None] * np.array([1.0, .45, -.1]))     # iron
    for tone, q, s in (((.30, .32, .25), 1.15, 11), ((.055, .055, .05), 1.35, 16), ((.34, .26, .08), 1.95, 14)):      # lichens: pale, black, yellow
        n = noise(rng, s, 1.7) + .35 * noise(rng, 120, 1.2)
        k = smooth(q, q + .18, n)[..., None]
        C, H = C * (1 - k) + np.array(tone) * (1 + .22 * noise(rng, 200, 1))[..., None] * k, H + .9 * k[..., 0]
    k = (smooth(.5, 1.6, crack * 2 + .5 * noise(rng, 20, 1.8)) * .8)[..., None]
    C = C * (1 - k) + np.array([.05, .065, .02]) * k              # moss in the cracks
    finish("rock", H, C, .8, 4.0)


if __name__ == "__main__":
    for name in sys.argv[1:] or TILE:
        globals()[name]()
