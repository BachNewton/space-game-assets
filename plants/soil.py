"""The dark soil of garden beds: a tile of 1 m that repeats in both directions, loose crumbs with a few stones, roots, bark and drifts of dry leaves.  python soil.py

soil/soil.glb holds one node, `soil_bed`, a tile of 1 x 1 m whose origin is its middle at the height of the soil. Lay copies side by side, or put its material on a bed of another shape with 1 m to the tile.
"""
import os

import numpy as np
from scipy.ndimage import gaussian_filter

from mesh import Glb, norm
from paint import HERE, fbm, hollow, normal, perlin, save, srgb, step

N, S = 1024, 2


def crumbs(r, H, C, count, size, tone, sink=.3):
    """Strews lumps of so many meters across; each lies on what is there, and the higher one is seen. They are clods with blunt corners and no balls."""
    w = N * S
    for _ in range(count):
        x, y, a, s = r.random(), r.random(), r.uniform(0, 6.28), size / 2 * r.uniform(.7, 1.35)
        m = int(s * 1.3 * w) + 2
        cx, cy = int(x * w), int(y * w)
        q = np.arange(-m, m + 1) / w / s
        X, Y = np.meshgrid(q, q)
        u, v = X * np.cos(a) + Y * np.sin(a), (-X * np.sin(a) + Y * np.cos(a)) * r.uniform(1., 1.5)
        th = np.arctan2(v, u)
        d = np.hypot(u, v) * (1 + .13 * np.sin(2 * th + r.uniform(0, 6.28)) + .10 * np.sin(3 * th + r.uniform(0, 6.28)) + .06 * np.sin(5 * th + r.uniform(0, 6.28)))
        n = r.normal(size=(4, 2)) * 2.6
        lump = sum(np.sin(n[k, 0] * u + n[k, 1] * v + k) for k in range(4)) / 4      # dents, so that no two catch the light alike
        h = np.sqrt(np.clip(1 - d ** 2.6, 0, 1)) * (1 + .22 * lump) + .25 * (r.normal() * u + r.normal() * v)
        I, J = np.arange(cy - m, cy + m + 1) % w, np.arange(cx - m, cx + m + 1) % w
        at = np.ix_(I, J)
        low = H[at]
        ground = (low[m, m] + low.mean()) / 2
        top = np.where(d < 1, ground + s * (h * .85 - sink), -1)
        on = top > low
        H[at] = np.where(on, top, low)
        t = np.float32(tone(r)) * (1 + .16 * lump[..., None] + .10 * np.clip(h, 0, 1)[..., None])
        C[at] = np.where(on[..., None], t, C[at])


def flakes(u, v, count, size, slim, seed, H, C, colors, high, where=None, curl=0.):
    """Strews flat pieces over the soil, half buried: height H and color C change in place. where: the share of them that may lie at a place."""
    r, w = np.random.default_rng(seed), N * S
    while count:
        x, y = r.random(), r.random()
        if where is not None and r.random() > where[int(y * w), int(x * w)]:
            continue
        count -= 1
        a, s = r.uniform(0, 2 * np.pi), size * r.uniform(.45, 1.3)
        m = int(s * 1.1 * w) + 3
        I, J = np.arange(int(y * w) - m, int(y * w) + m), np.arange(int(x * w) - m, int(x * w) + m)
        X, Y = np.meshgrid((J / w - x) / s, (I / w - y) / s)
        p, q = X * np.cos(a) + Y * np.sin(a), -X * np.sin(a) + Y * np.cos(a)
        q = q + curl * (np.sin(p * 3 + a) + .4 * np.sin(p * 9 + 2 * a))
        at = np.ix_(I % w, J % w)
        ragged = .30 * perlin((p * .3 + .5) % 1, (q * .3 + .5) % 1, 9, 9, seed + int(r.integers(50)))
        d = 1 - np.sqrt(np.abs(p) ** 2 + (q / slim) ** 2) - ragged
        on = np.clip(d * 12, 0, 1)
        top = gaussian_filter(H[at], 9) + high * (.3 + .7 * np.clip(d * 2, 0, 1)) + .0016 * (r.normal() * p + r.normal() * q)
        on = on * step(-.0004, .0006, top - H[at])                     # crumbs stick out of it
        line = 1 + .14 * np.sin(q / slim * (9 if slim < .4 else 2) + 9 * ragged) - .30 * np.exp(-(q / .05) ** 2) * (slim > .4)
        col = np.float32(colors[r.integers(len(colors))]) * r.uniform(.6, 1.15) * line[..., None]
        C[at] *= (1 - .45 * gaussian_filter(on, .0015 * w) * (1 - on))[..., None]
        H[at] = H[at] * (1 - on) + top * on
        C[at] = C[at] * (1 - on[..., None]) + col * on[..., None]


def paint():
    w = N * S
    y, x = np.mgrid[0:w, 0:w].astype(np.float32)
    u, v = (x + .5) / w, (y + .5) / w
    big, grain = fbm(u, v, 3, 3, 4, 2100), fbm(u, v, 220, 220, 2, 2102)
    drift = step(.02, .42, fbm(u, v, 3, 3, 3, 2140) + .15 * fbm(u, v, 14, 14, 2, 2141))
    H = (.0070 * big + .0004 * grain).astype(np.float32)
    C = np.broadcast_to(np.float32((.020, .0135, .0095)), (w, w, 3)).copy()
    r = np.random.default_rng(2110)

    def earth(r):
        t = np.array((.046, .0315, .0215)) * r.uniform(.60, 1.20)
        return t * ((1.08, 1., .88) if r.random() < .3 else (1, 1, 1))
    stone = lambda r: np.array(((.13, .12, .105), (.095, .088, .082), (.16, .135, .105))[r.integers(3)]) * r.uniform(.6, 1.1)     # noqa: E731
    for count, size in ((22000, .0024), (12000, .0036), (160, .017), (5000, .0050), (700, .0115), (2600, .0076), (4500, .0045), (6000, .0028)):
        crumbs(r, H, C, count, size, earth if size > .004 else lambda r: earth(r) * .78)
    crumbs(r, H, C, 26, .0085, stone, .55), crumbs(r, H, C, 160, .0036, stone, .35)
    lie = .04 + .96 * drift
    flakes(u, v, 26, .045, .022, 2121, H, C, ((.105, .078, .052), (.080, .056, .038)), .0012, None, .16)                # fine roots
    flakes(u, v, 190, .0095, .34, 2120, H, C, ((.066, .041, .026), (.048, .031, .021), (.090, .062, .042)), .0022, lie)     # bark
    flakes(u, v, 30, .026, .035, 2125, H, C, ((.060, .042, .030), (.090, .066, .046)), .0020, lie, .03)                 # twigs
    flakes(u, v, 42, .022, .50, 2122, H, C, ((.105, .062, .027), (.080, .047, .025), (.125, .088, .043)), .0016, lie)     # leaves that fell long ago
    crumbs(r, H, C, 1400, .0030, earth)                                # soil that came to lie on all of it
    damp = step(-.25, .35, fbm(u, v, 4, 4, 3, 2150) - 30 * (H - gaussian_filter(H, 40, mode="wrap")))
    C = C * (1.10 - .45 * damp + .18 * grain)[..., None]
    less = lambda z: z.reshape(N, S, N, S, *z.shape[2:]).mean((1, 3))     # noqa: E731
    h = less(H)
    occ = np.minimum(hollow(h, 1 / N, .010, 2.2), hollow(h, 1 / N, .0035, 2.2))
    save(srgb(less(C) * (.35 + .65 * occ)[..., None]), "soil_color.jpg"), save(normal(h, 1 / N) * .5 + .5, "soil_normal.jpg")
    save(np.dstack([occ, .95 - .17 * less(damp), 0 * h]), "soil_orm.jpg")
    return gaussian_filter(h, 14, mode="wrap")


def write(h):
    n = 20
    i = np.arange(n + 1)
    X, Y = np.meshgrid(i / n - .5, i / n - .5)
    at = lambda a, b: h[((1 - b / n) * N).astype(int) % N, ((a / n) * N).astype(int) % N]     # noqa: E731
    a, b = np.meshgrid(i, i)
    Z = at(a, b) - h.mean()
    P = np.pad(Z[:-1, :-1], 1, mode="wrap")                            # slopes that go on over the border, so that no seam shows
    dx, dy = (P[1:-1, 2:] - P[1:-1, :-2]) * n / 2, (P[2:, 1:-1] - P[:-2, 1:-1]) * n / 2
    dx, dy = (np.pad(q, ((0, 1), (0, 1)), mode="wrap") for q in (dx, dy))
    V, M = np.stack([X, Y, Z], -1).reshape(-1, 3), norm(np.stack([-dx, -dy, np.ones_like(dx)], -1)).reshape(-1, 3)
    U = np.stack([a / n, 1 - b / n], -1).reshape(-1, 2)
    k = (np.arange(n)[:, None] * (n + 1) + np.arange(n)).reshape(-1)
    F = np.concatenate([np.stack([k, k + 1, k + n + 2], 1), np.stack([k, k + n + 2, k + n + 1], 1)])
    g = Glb()
    tex = lambda m: dict(index=g.image(os.path.join(HERE, "textures", m)))     # noqa: E731
    o = tex("soil_orm.jpg")
    g.j["materials"] = [dict(name="Bed soil", pbrMetallicRoughness=dict(baseColorTexture=tex("soil_color.jpg"), metallicRoughnessTexture=o), normalTexture=tex("soil_normal.jpg"), occlusionTexture=o)]
    one = np.ones((len(V), 4))
    g.j["nodes"] = [dict(name="Soil", children=[1]), dict(name="soil_bed", mesh=g.mesh("soil_bed", V, M, U, one, 0 * one, F, 0))]
    path = os.path.join(HERE, "soil", "soil.glb")
    g.write(path)
    print(f"{path}: {len(F)} triangles, {os.path.getsize(path) / 1e6:.1f} MB, {Z.max() - Z.min():.3f} m between its lowest and highest point")


if __name__ == "__main__":
    write(paint())
