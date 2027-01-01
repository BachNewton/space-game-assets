"""Noise in 3D that gives the same values in numpy (shapes, in Blender) and in torch (textures, on the graphics card)."""
import numpy as np


def _t(p):
    return not isinstance(p, np.ndarray)


def _i(x):
    return x.long() if _t(x) else x.astype(np.int64)


def floor(x):
    return x.floor() if _t(x) else np.floor(x)


def hash3(x, y, z, seed):
    h = (x * 374761393 + y * 668265263 + z * 2147483647 + seed * 1274126177) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    h = ((h ^ (h >> 16)) * 2246822519) & 0xFFFFFFFF
    return h ^ (h >> 15)


def _wrap(v):
    return (v + 2 ** 31) % 2 ** 32 - 2 ** 31


def _fused():
    """perlin and cells for torch, each written out as plain sums so that torch turns it into one or a few programs for the graphics card.
    Step by step, the card would mostly wait for the next of a thousand small orders. 32-bit numbers that overflow give the same hash as hash3."""
    import torch
    mash = lambda h: f"    {h} = ({h} ^ (({h} >> 13) & 0x7FFFF)) * 1274126177\n    {h} = ({h} ^ (({h} >> 16) & 0xFFFF)) * {_wrap(2246822519)}\n    {h} = {h} ^ (({h} >> 15) & 0x1FFFF)\n"     # noqa: E731
    at = lambda i, j, l: _wrap(i * 374761393 + j * 668265263 + l * 2147483647)     # noqa: E731
    src = "def perlin(px, py, pz, seed: int):\n    bx, by, bz = px.floor(), py.floor(), pz.floor()\n    fx, fy, fz = px - bx, py - by, pz - bz\n"
    src += "    b = bx.int() * 374761393 + by.int() * 668265263 + bz.int() * 2147483647 + seed\n"
    src += "".join(f"    u{a} = f{a} * f{a} * f{a} * (f{a} * (f{a} * 6 - 15) + 10)\n" for a in "xyz")
    for k in range(8):
        c = (k & 1, k >> 1 & 1, k >> 2)
        src += f"    h{k} = b + ({at(*c)})\n" + mash(f"h{k}")
        src += f"    o{k} = (" + " + ".join(f"(((h{k} >> {10 * n}) & 1023) / 511.5 - 1) * (f{a} - {c[n]})" for n, a in enumerate("xyz")) + ") * " + " * ".join(f"u{a}" if q else f"(1 - u{a})" for a, q in zip("xyz", c)) + "\n"
    src += "    return (" + " + ".join(f"o{k}" for k in range(8)) + ") * 1.5\n\n"
    src += "def cell(b, fx, fy, fz, d1, d2, who, i: int, j: int, l: int, jitter: float):\n    h = b + i * 374761393 + j * 668265263 + l * 2147483647\n" + mash("h")      # one neighbor: nested, they take minutes to compile
    src += "    d = " + " + ".join(f"({c} + .5 + jitter * (((h >> {10 * n}) & 1023) / 1023. - .5) - f{a}) ** 2" for n, (a, c) in enumerate(zip("xyz", "ijl"))) + "\n"
    src += f"    g = h * 374761393 + ({_wrap(7 * 2147483647 + 3 * 1274126177)})\n" + mash("g")
    src += "    near = d < d1\n    return torch.where(near, d, d1), torch.where(near, d1, torch.minimum(d2, d)), torch.where(near, (g & 1023) / 1023., who)\n"
    return torch.jit.CompilationUnit(src)


_unit = None


def _torch():
    global _unit
    _unit = _unit or _fused()
    return _unit


def perlin(p, seed=0):
    """About -1 to 1, average 0. p: (n, 3) in units of one feature."""
    if _t(p):
        return _torch().perlin(p[:, 0], p[:, 1], p[:, 2], _wrap(int(seed) * 1274126177))
    b = floor(p)
    f = p - b
    b = _i(b)
    u = f * f * f * (f * (f * 6 - 15) + 10)
    out = 0
    for k in range(8):
        i, j, l = k & 1, k >> 1 & 1, k >> 2
        h = hash3(b[:, 0] + i, b[:, 1] + j, b[:, 2] + l, seed)
        g = ((h & 1023) / 511.5 - 1) * (f[:, 0] - i) + ((h >> 10 & 1023) / 511.5 - 1) * (f[:, 1] - j) + ((h >> 20 & 1023) / 511.5 - 1) * (f[:, 2] - l)
        w = (u[:, 0] if i else 1 - u[:, 0]) * (u[:, 1] if j else 1 - u[:, 1]) * (u[:, 2] if l else 1 - u[:, 2])
        out = out + g * w
    return out * 1.5


def fbm(p, freq=1.0, octaves=4, seed=0, gain=.5, ridged=False):
    """Sum of octaves, about -1 to 1. Ridged: 0 to 1, high on thin lines."""
    total, amp, full = 0, 1.0, 0
    for o in range(octaves):
        n = perlin(p * freq + 13.7 * o, seed + o * 101)
        total = total + amp * ((1 - abs(n) * 2) if ridged else n)
        full, freq, amp = full + amp, freq * 2.03, amp * gain
    return total / full


def cells(p, seed=0, jitter=.9):
    """Distance to the nearest and the second nearest scattered point, and a random number 0 to 1 of the nearest."""
    if _t(p):
        import torch
        c = p.floor()
        f, c = p - c, c.int()
        b = c[:, 0] * 374761393 + c[:, 1] * 668265263 + c[:, 2] * 2147483647 + _wrap(int(seed) * 1274126177)
        d1, d2, who = torch.full_like(f[:, 0], 9e9), torch.full_like(f[:, 0], 9), torch.zeros_like(f[:, 0])
        for k in range(27):
            d1, d2, who = _torch().cell(b, f[:, 0], f[:, 1], f[:, 2], d1, d2.clamp(max=9), who, k % 3 - 1, k // 3 % 3 - 1, k // 9 - 1, float(jitter))
        d2 = d2.clamp(max=9)
        return d1 ** .5, d2 ** .5, who
    b = floor(p)
    f = p - b
    b = _i(b)
    d1 = d2 = None
    for k in range(27):
        i, j, l = k % 3 - 1, k // 3 % 3 - 1, k // 9 - 1
        h = hash3(b[:, 0] + i, b[:, 1] + j, b[:, 2] + l, seed)
        d = (i + .5 + jitter * ((h & 1023) / 1023 - .5) - f[:, 0]) ** 2 + (j + .5 + jitter * ((h >> 10 & 1023) / 1023 - .5) - f[:, 1]) ** 2 + (l + .5 + jitter * ((h >> 20 & 1023) / 1023 - .5) - f[:, 2]) ** 2
        w = (hash3(h, b[:, 0] * 0 + k * 0, h * 0 + 7, 3) & 1023) / 1023
        if d1 is None:
            d1, d2, who = d, d * 0 + 9, w
            continue
        near = d < d1
        d2 = np.where(near, d1, np.minimum(d2, d))
        d1, who = np.where(near, d, d1), np.where(near, w, who)
    return d1 ** .5, d2 ** .5, who


def step(a, b, x):
    """Smooth step from 0 at a to 1 at b."""
    t = (x - a) / (b - a)
    t = float(min(max(t, 0), 1)) if isinstance(t, (int, float)) else t.clamp(0, 1) if _t(t) else np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)
