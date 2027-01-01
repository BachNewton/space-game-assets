"""Where things lie on MakeHuman's head and hands, as maps over their skin pictures. skin.py colors a person by them.

Every MakeHuman body has the same points and the same layout of its skin, so the plain body tells where the nose, the ears or a knuckle is on any face.
"""
import os

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.join(HERE, "makehuman", "blender", "extensions", "user_default", "mpfb", "data", "3dobjs", "base.obj")


def load():
    V, U, faces, group, groups = [], [], [], "", {}
    with open(BASE, encoding="utf-8") as f:
        for line in f:
            w = line.split()
            if not w:
                continue
            if w[0] == "v":
                V.append([float(x) for x in w[1:4]])
            elif w[0] == "vt":
                U.append([float(x) for x in w[1:3]])
            elif w[0] == "g":
                group = w[1]
            elif w[0] == "f":
                q = [[int(x) - 1 for x in p.split("/")[:2]] for p in w[1:]]
                groups.setdefault(group, set()).update(a for a, _ in q)
                if group == "body":
                    faces.append(q)
    V = np.array(V) * .1                         # meters: x his left, y up, z forward
    return V, np.array(U), faces, {g: V[sorted(i)].mean(0) for g, i in groups.items()}


def positions(rect, size, V, U, faces):
    """For each pixel of a rectangle of the skin (left, top, right, bottom as shares), the place on the body: size is (height, width)."""
    from scipy.interpolate import LinearNDInterpolator
    l, t, r, b = rect
    pairs = {(u, v) for f in faces for v, u in f}
    at = np.array([[U[u][0], 1 - U[u][1]] for u, _ in pairs])
    on = (at[:, 0] > l - .01) & (at[:, 0] < r + .01) & (at[:, 1] > t - .01) & (at[:, 1] < b + .01)
    P = np.array([V[v] for _, v in pairs])[on]
    at = at[on]
    y, x = np.meshgrid(t + (np.arange(size[0]) + .5) / size[0] * (b - t), l + (np.arange(size[1]) + .5) / size[1] * (r - l), indexing="ij")
    return np.nan_to_num(LinearNDInterpolator(at, P)(x, y), nan=9.0).astype(np.float32)


def beard(xyz, kind="full"):
    """How thickly a beard grows at places of the plain head, 0 to 1. kind "mustache": the upper lip only. A full one: cheeks below a line from the ear to the corner of the mouth, chin, upper lip and the top of the throat."""
    x, y, z = np.abs(xyz[..., 0]), xyz[..., 1], xyz[..., 2]
    step = lambda a, b, v: np.clip((v - a) / (b - a), 0, 1) ** 2 * (3 - 2 * np.clip((v - a) / (b - a), 0, 1))
    if kind == "mustache":
        low = np.interp(x, (0, .006, .016, .026, .032), (.6762, .6772, .6750, .6690, .6655))
        high = np.interp(x, (0, .010, .020, .032), (.6868, .6868, .6835, .6720))
        return step(low - .0012, low + .0012, y) * step(high + .0012, high - .0012, y) * step(.033, .028, x) * step(.060, .070, z)
    line = np.interp(x, (0, .012, .022, .032, .044, .055, .063, .072), (.6885, .6885, .6865, .677, .674, .686, .706, .732))
    lips = np.hypot(x / .0265, (y - .6675) / .0118)
    bare = np.exp(-(x / .020) ** 2 - ((y - .652) / .0035) ** 2) * .5            # thin on both sides under the lower lip
    thick = .42 + .58 * np.maximum(np.exp(-(x / .036) ** 2 - ((y - .645) / .034) ** 2), np.exp(-((x - .045) / .022) ** 2 - ((y - .640) / .016) ** 2) * .8)          # densest at chin, lip and jaw
    return step(.002, -.018, y - line) * step(1.0, 1.22, lips) * step(.590, .634, y) * step(.045, .062, z) * step(.0735, .066, x) * (1 - bare) * thick
