"""The dark soil of garden beds: a tile of 1 m that repeats in both directions, with crumbs, bark, twigs, dry leaves and a film of moss.  python soil.py

soil/soil.glb holds one node, `soil_bed`, a tile of 1 x 1 m whose origin is its middle at the height of the soil. Lay copies side by side, or put its material on a bed of another shape with 1 m to the tile.
"""
import os

import numpy as np
from scipy.ndimage import gaussian_filter

from mesh import Glb, norm
from paint import HERE, cells, fbm, hollow, mix, normal, perlin, save, srgb, step

N, S = 1024, 2


def flakes(u, v, count, size, slim, seed, H, C, colors, high, curl=0.):
    """Strews flat pieces over the soil, each on top of what is there: height H and color C change in place."""
    r, w = np.random.default_rng(seed), N * S
    for i in range(count):
        x, y, a, s = r.random(), r.random(), r.uniform(0, 2 * np.pi), size * r.uniform(.55, 1.25)
        m = int(s * w) + 3
        I, J = np.arange(int(y * w) - m, int(y * w) + m), np.arange(int(x * w) - m, int(x * w) + m)
        X, Y = np.meshgrid((J / w - x) / s, (I / w - y) / s)
        p, q = X * np.cos(a) + Y * np.sin(a), -X * np.sin(a) + Y * np.cos(a)
        q = q + curl * np.sin(p * 3 + a)
        at = np.ix_(I % w, J % w)
        ragged = .12 * perlin((p * .3 + .5) % 1, (q * .3 + .5) % 1, 9, 9, seed + i % 50)
        d = 1 - np.sqrt(p ** 2 + (q / slim) ** 2) - ragged * (slim > .1) if slim > .4 or slim < .1 else np.minimum(1 - np.abs(p), slim - np.abs(q)) / slim - ragged
        on = np.clip(d * 12, 0, 1)
        ground = gaussian_filter(H[at], 6)
        top = ground + high * (.7 + .5 * np.clip(d, 0, 1)) + .0006 * r.normal() * p
        on = on * (top > H[at] - high * .5)
        line = 1 + .16 * np.sin(q / slim * (9 if slim < .4 else 2) + 2 * ragged) - .35 * np.exp(-(q / .05) ** 2) * (slim > .4)
        col = np.float32(colors[r.integers(len(colors))]) * r.uniform(.6, 1.2) * line[..., None]
        H[at] = H[at] * (1 - on) + np.maximum(top, H[at]) * on
        C[at] = C[at] * (1 - on[..., None]) + col * on[..., None]


def paint():
    w = N * S
    y, x = np.mgrid[0:w, 0:w].astype(np.float32)
    u, v = (x + .5) / w, (y + .5) / w
    big, mid, grain = fbm(u, v, 3, 3, 4, 2100), fbm(u, v, 12, 12, 4, 2101), fbm(u, v, 160, 160, 2, 2102)
    H, C = .0060 * big, np.zeros((w, w, 3), np.float32)
    tone = np.zeros((w, w), np.float32)
    for n, h, seed in ((40, .0075, 2110), (95, .0038, 2111), (210, .0017, 2112)):
        d, _, k = cells(u + .01 * mid, v, n, n, seed)
        b = np.sqrt(np.clip(1 - (d * 1.45) ** 2, 0, 1)) * (k > (.45 if n == 40 else .1))
        H, tone = H + h * b, tone + (k - .5) * b
    C[:] = np.float32((.034, .0235, .0165))
    C *= (1 + .35 * tone + .25 * grain + .15 * mid)[..., None]
    H, C = H.astype(np.float32), C.astype(np.float32)
    flakes(u, v, 420, .011, .30, 2120, H, C, ((.066, .041, .026), (.048, .031, .021), (.090, .062, .042)), .0022)      # bark
    flakes(u, v, 70, .030, .035, 2121, H, C, ((.075, .050, .034), (.110, .080, .055)), .0020, .02)                     # twigs
    flakes(u, v, 46, .024, .50, 2122, H, C, ((.135, .078, .032), (.100, .058, .030), (.160, .110, .050)), .0018)       # leaves that fell long ago
    moss = step(.10, .45, fbm(u, v, 5, 5, 4, 2130) + .35 * mid) * step(.35, .0, np.abs(grain))
    C = mix(C, np.float32((.030, .046, .014)) * (1 + .5 * grain)[..., None], .75 * moss)
    H = H + .0012 * moss * (1 + grain)
    less = lambda z: z.reshape(N, S, N, S, *z.shape[2:]).mean((1, 3))     # noqa: E731
    h = less(H)
    occ = hollow(h, 1 / N, .010, 3.0)
    save(srgb(less(C) * (.35 + .65 * occ)[..., None]), "soil_color.jpg"), save(normal(h, 1 / N) * .5 + .5, "soil_normal.jpg")
    save(np.dstack([occ, .93 - .06 * less(moss), 0 * h]), "soil_orm.jpg")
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
