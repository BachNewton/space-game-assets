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
