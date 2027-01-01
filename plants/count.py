"""What a plant costs to draw, counted and not timed.  python count.py <model.glb> <shape>

Overdraw: how many times each pixel that the plant touches is shaded at 1920x1080, in the worst case, when nothing in front is drawn first. `cut` is the share of
those that the leaf picture throws away again.
"""
import io
import math
import os
import sys

import numpy as np
from PIL import Image

from paint import HERE
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "tools"))
from check_set import load, values  # noqa: E402

VIEWS = {"20 m": ((-4.5, -19.5, 1.2), (.3, 0, 2.25), 48), "3 m": ((-.9, -2.9, 1.2), (.15, 0, 2.1), 74), "1 m, looking up": ((-.55, -.85, 1.2), (.12, .05, 2.85), 80)}
W, H = 1920, 1080


def draw(V, U, F, alpha, at, to, fov):
    f = np.array(to, float) - at
    f /= np.linalg.norm(f)
    r = np.cross(f, (0, 0, 1))
    r /= np.linalg.norm(r)
    X = (V - at) @ np.stack([r, np.cross(r, f), f], 1)
    s = W / 2 / math.tan(math.radians(fov) / 2)
    z = X[:, 2]
    P = np.stack([W / 2 + X[:, 0] / np.maximum(z, 1e-3) * s, H / 2 - X[:, 1] / np.maximum(z, 1e-3) * s], 1)
    all_, kept = np.zeros((H, W), np.int32), np.zeros((H, W), np.int32)
    T = F[(z[F] > .05).all(1)]
    lo, hi = P[T].min(1), P[T].max(1)
    T = T[(hi[:, 0] > 0) & (lo[:, 0] < W) & (hi[:, 1] > 0) & (lo[:, 1] < H)]
    for t in T:
        a, b, c = P[t]
        x0, x1 = max(0, math.floor(min(a[0], b[0], c[0]))), min(W, math.ceil(max(a[0], b[0], c[0])))
        y0, y1 = max(0, math.floor(min(a[1], b[1], c[1]))), min(H, math.ceil(max(a[1], b[1], c[1])))
        d = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])
        if x1 <= x0 or y1 <= y0 or abs(d) < 1e-9:
            continue
        x, y = np.arange(x0, x1)[None] + .5, np.arange(y0, y1)[:, None] + .5
        v = ((x - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (y - a[1])) / d
        w = ((b[0] - a[0]) * (y - a[1]) - (x - a[0]) * (b[1] - a[1])) / d
        m = (v >= 0) & (w >= 0) & (v + w <= 1)
        if not m.any():
            continue
        all_[y0:y1, x0:x1] += m
        if alpha is not None:
            uv = U[t[0]] + v[..., None] * (U[t[1]] - U[t[0]]) + w[..., None] * (U[t[2]] - U[t[0]])
            h_, w_ = alpha.shape
            m = m & (alpha[(uv[..., 1] * h_).astype(int) % h_, (uv[..., 0] * w_).astype(int) % w_] > 127)
        kept[y0:y1, x0:x1] += m
    return all_, kept


if __name__ == "__main__":
    j, blob = load(sys.argv[1])
    parts, total = [], 0
    for n in j["nodes"]:
        if "mesh" not in n or n["name"] not in (sys.argv[2] + "_Wood", sys.argv[2] + "_Leaves"):
            continue
        for p in j["meshes"][n["mesh"]]["primitives"]:
            g = lambda k: values(j, blob, p["attributes"][k]).astype(float)     # noqa: E731, B023
            F = values(j, blob, p["indices"]).reshape(-1, 3).astype(int)
            V = g("POSITION")
            mat = j["materials"][p["material"]]
            alpha = None
            if mat.get("alphaMode") == "MASK":
                im = j["images"][j["textures"][mat["pbrMetallicRoughness"]["baseColorTexture"]["index"]]["source"]]
                v = j["bufferViews"][im["bufferView"]]
                alpha = np.asarray(Image.open(io.BytesIO(blob[v.get("byteOffset", 0):v.get("byteOffset", 0) + v["byteLength"]])))[..., 3]
            parts.append((n["name"], np.stack([V[:, 0], -V[:, 2], V[:, 1]], 1), g("TEXCOORD_0"), F, alpha))
            total += len(F)
            print(f"{n['name']}: {len(F)} triangles, {len(V)} points")
    memory = 0
    for im in j["images"]:
        v = j["bufferViews"][im["bufferView"]]
        w, h = Image.open(io.BytesIO(blob[v.get("byteOffset", 0):v.get("byteOffset", 0) + v["byteLength"]])).size
        memory += w * h * 4 / 3
        print(f"picture {im['name']}: {w} x {h}, {v['byteLength'] / 1e6:.1f} MB in the file")
    print(f"{total} triangles, {len(parts)} draw calls; pictures take {memory / 2 ** 20:.0f} MB on the card with BC7 and mipmaps, {memory * 4 / 2 ** 20:.0f} MB without compression")
    high = max(float(p[1][:, 2].max()) for p in parts)
    if high < 2:                                                       # a plant on a table or ledge
        VIEWS = {"3 m": ((0, -3, .5), (0, 0, high / 2), 60), "arm's length": ((.1, -.55, high * .8), (0, 0, high * .6), 60)}
    for name, view in VIEWS.items():
        got = {p[0]: draw(*p[1:], np.array(view[0]), *view[1:]) for p in parts}
        every = sum(a for a, _ in got.values())
        on = every > 0
        leaf = got[sys.argv[2] + "_Leaves"]
        print(f"{name}: touches {on.sum()} pixels ({100 * on.mean():.0f}% of the screen), shades {every.sum()} = {every.sum() / on.sum():.1f} for each (99 of 100 pixels at most {np.percentile(every[on], 99):.0f}, highest {every.max()}); "
              f"leaves alone {leaf[0].sum() / max(1, (leaf[0] > 0).sum()):.1f}, cut {100 * (1 - leaf[1].sum() / leaf[0].sum()):.0f}% of them")
