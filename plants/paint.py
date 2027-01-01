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
