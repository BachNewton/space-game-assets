"""What bark.py and leaf.py share: noise that tiles, normals from heights, and saving."""
import os

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter

HERE = os.path.dirname(os.path.abspath(__file__))


def step(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def mix(a, b, t):
    return a + (np.asarray(b, np.float32) - a) * t[..., None]


def perlin(u, v, nu, nv, seed):
    """Gradient noise, about -1 to 1, that repeats after 1 in u and in v. nu, nv: whole numbers of features."""
    r = np.random.default_rng(seed).random((nv, nu)) * 2 * np.pi
    gx, gy = np.cos(r).astype(np.float32), np.sin(r).astype(np.float32)
    x, y = u * nu, v * nv
    i, j = np.floor(x).astype(np.int32), np.floor(y).astype(np.int32)
    f, g = (x - i).astype(np.float32), (y - j).astype(np.float32)
    a, b = f * f * f * (f * (f * 6 - 15) + 10), g * g * g * (g * (g * 6 - 15) + 10)
    i0, i1, j0, j1 = i % nu, (i + 1) % nu, j % nv, (j + 1) % nv
    d = lambda jj, ii, p, q: gx[jj, ii] * p + gy[jj, ii] * q     # noqa: E731
    lo = d(j0, i0, f, g) * (1 - a) + d(j0, i1, f - 1, g) * a
    hi = d(j1, i0, f, g - 1) * (1 - a) + d(j1, i1, f - 1, g - 1) * a
    return (lo * (1 - b) + hi * b) * 1.5


def fbm(u, v, nu, nv, octaves, seed, gain=.5):
    out, amp, full = 0, 1., 0
    for o in range(octaves):
        out = out + amp * perlin(u, v, nu << o, nv << o, seed + 31 * o)
        full, amp = full + amp, amp * gain
    return out / full


def cells(u, v, nu, nv, seed, jitter=.85):
    """Distance to the nearest and second nearest scattered point, in cells, and a random number of the nearest. Repeats like perlin."""
    r = np.random.default_rng(seed).random((3, nv, nu)).astype(np.float32)
    x, y = (u * nu).astype(np.float32), (v * nv).astype(np.float32)
    i, j = np.floor(x).astype(np.int32), np.floor(y).astype(np.int32)
    d1, d2, who = np.full(x.shape, 9., np.float32), np.full(x.shape, 9., np.float32), np.zeros(x.shape, np.float32)
    for a in (-1, 0, 1):
        for b in (-1, 0, 1):
            ii, jj = (i + a) % nu, (j + b) % nv
            d = (i + a + .5 + jitter * (r[0, jj, ii] - .5) - x) ** 2 + (j + b + .5 + jitter * (r[1, jj, ii] - .5) - y) ** 2
            near = d < d1
            d2 = np.where(near, d1, np.minimum(d2, d))
            who, d1 = np.where(near, r[2, jj, ii], who), np.where(near, d, d1)
    return np.sqrt(d1), np.sqrt(d2), who


def normal(h, px, wrap=("wrap", "wrap")):
    """Normal map (green up) of heights h in meters with px meters to a pixel; row 0 is the top."""
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) / (2 * px)
    dy = (np.roll(h, 1, 0) - np.roll(h, -1, 0)) / (2 * px)
    n = np.stack([-dx, -dy, np.ones_like(h)], -1)
    return n / np.linalg.norm(n, axis=-1, keepdims=True)


def hollow(h, px, reach, strength):
    """Light that reaches each point of a relief, 0 to 1, from how far it lies under what is around it."""
    low = sum(np.maximum(0, gaussian_filter(h, reach * s / px, mode="wrap") - h) / (reach * s) for s in (.35, 1)) / 2
    return np.clip(1 - strength * low, .12, 1)


def srgb(c):
    c = np.clip(c, 0, 1)
    return np.where(c <= .0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - .055)


def save(a, name, alpha=None):
    b = (np.clip(a, 0, 1) * 255 + .5).astype(np.uint8)
    if alpha is not None:
        b = np.dstack([b, (np.clip(alpha, 0, 1) * 255 + .5).astype(np.uint8)])
    path = os.path.join(HERE, "textures", name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    im = Image.fromarray(b)
    im.save(path, **(dict(quality=93, subsampling=0) if path.endswith(".jpg") else {}))
    return path


# How many times smaller the pictures in a model are than the painted ones in textures/: color, then normal and orm. A screen shows about 1000 pixels for each meter of leaf at 1 m
SMALLER = dict(aspidistra_leaf=(2, 4), lily_leaf=(2, 4), pothos_leaf=(2, 4), tomato_leaf=(2, 4), elm_leaf=(2, 4), birch_leaf=(2, 4), pots=(1, 2))


def small(path):
    """The picture that a model takes in place of this one; a cut-out covers as much of each cell as before."""
    name = os.path.basename(path)
    what, part = os.path.splitext(name)[0].rsplit("_", 1)
    if what not in SMALLER:
        return path
    to, im = os.path.join(HERE, "textures", "small", name), Image.open(path)
    k = SMALLER[what][part != "color"]
    if k == 1:
        return path
    size = (im.width // k, im.height // k)
    os.makedirs(os.path.dirname(to), exist_ok=True)
    if im.mode != "RGBA":
        im.resize(size, Image.BOX).save(to, **(dict(quality=93, subsampling=0) if to.endswith(".jpg") else {}))
        return to
    full = np.asarray(im.getchannel("A"), np.float32) / 255
    color, a = np.asarray(im.convert("RGB").resize(size, Image.BOX)), np.asarray(im.getchannel("A").resize(size, Image.BOX), np.float32) / 255
    w, h = size[0] // 4, size[1] // 2
    for j in range(2):
        for i in range(4):
            at, was = np.s_[j * h:(j + 1) * h, i * w:(i + 1) * w], (full[j * h * k:(j + 1) * h * k, i * w * k:(i + 1) * w * k] >= .5).mean()
            if 0 < was < 1:
                a[at] = np.clip(a[at] + .5 - np.quantile(a[at], 1 - was), 0, 1)
            now = (a[at] >= .5).mean()
            if abs(now - was) > .01:
                raise SystemExit(f"{name}: cell {j * 4 + i} covers {now:.3f} of its space instead of {was:.3f}; its parts are too thin to make this picture smaller")
    Image.fromarray(np.dstack([color, (a * 255 + .5).astype(np.uint8)])).save(to, optimize=True)
    return to


def thin(kind, solid):
    """Where light comes through a leaf, in the alpha of a small picture: everywhere but in the cells of thick parts."""
    a = np.full((32, 64), 255, np.uint8)
    for c in solid:
        a[c // 4 * 16:(c // 4 + 1) * 16, c % 4 * 16:(c % 4 + 1) * 16] = 0
    path = os.path.join(HERE, "textures", f"{kind}_leaf_thin.png")
    Image.fromarray(np.dstack([a, a, a, a])).save(path, optimize=True)
    return path
