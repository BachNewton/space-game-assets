"""Makes what the anomalies of shared/sky/anomalies need besides their shaders.

    python build_anomalies.py paths     black_hole_paths.bin: where every star shows up around the black hole
"""
import os
import sys

import numpy as np

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sky", "anomalies")
NEAR, FAR, ROWS, COLS = 2.0, 400.0, 96, 1024       # distance from the hole in horizon radii, rows spaced by equal factors; columns: sqrt(angle / pi)


def turns(r0, psi):
    """How far each line of sight turns on its way out. psi: its angle from the hole, as somebody at rest at r0 sees it. nan = it ends in the hole"""
    f = 1 - 1 / r0
    u, du, a = np.full_like(psi, 1 / r0), np.cos(psi) * np.sqrt(f) / np.sin(psi) / r0, np.zeros_like(psi)
    out, go, d = np.full_like(psi, np.nan), np.ones(len(psi), bool), .004
    g = lambda u: 1.5 * u * u - u
    for _ in range(9000):
        k1, l1 = du, g(u)
        k2, l2 = du + d / 2 * l1, g(u + d / 2 * k1)
        k3, l3 = du + d / 2 * l2, g(u + d / 2 * k2)
        k4, l4 = du + d * l3, g(u + d * k3)
        new = u + d / 6 * (k1 + 2 * k2 + 2 * k3 + k4)
        du, a = du + d / 6 * (l1 + 2 * l2 + 2 * l3 + l4), a + d
        gone = go & (new <= 0)
        out[gone] = (a - d * -new / np.maximum(u - new, 1e-12))[gone]
        go &= ~gone & (new < 1)
        u = np.where(go, new, .5)
        du = np.where(go, du, 0)
        if not go.any():
            break
    return out


def paths():
    rows = []
    for r0 in NEAR * (FAR / NEAR) ** (np.arange(ROWS) / (ROWS - 1)):
        edge = np.arcsin(min(2.598076 * np.sqrt(1 - 1 / r0) / r0, 1))
        psi = edge + (np.pi - edge) * np.concatenate([[1e-9], np.linspace(0, 1, 3000)[1:-1] ** 4])
        a = turns(r0, psi)
        ok = np.isfinite(a)
        psi, beta = psi[ok], np.pi - a[ok]                      # beta: the star's angle from the hole if space were flat. Below 0: seen past the other side
        find = lambda b: np.interp(b, beta, psi, left=0)
        b = np.pi * ((np.arange(COLS) + .5) / COLS) ** 2
        e = np.maximum(b * .01, 2e-5)
        lo = np.maximum(b - e, 1e-7)
        one, two = find(b), find(-b)
        slope = lambda p, q: np.abs(p - q) / (b + e - lo) / np.sin(b)
        rows.append(np.stack([one, two, np.sin(one) * slope(find(b + e), find(lo)), np.sin(two) * slope(find(-lo), find(-b - e)) * (two > 0)], -1))
    t = np.stack(rows).astype("<f4")
    assert np.isfinite(t).all()
    t.tofile(os.path.join(OUT, "black_hole_paths.bin"))
    print("paths", t.shape, round(t.nbytes / 2 ** 20, 2), "MiB; seen outside the ring", t[..., 0].min().round(4), "to", t[..., 0].max().round(3), "brightest", t[..., 2:].max().round(1))


if __name__ == "__main__":
    for job in sys.argv[1:] or ["paths"]:
        {"paths": paths}[job]()
