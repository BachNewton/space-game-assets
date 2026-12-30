"""Softens the coat's folds at the hips and makes the lit seam follow the cloth exactly.   python seam_follow.py joined_human_crew.glb [...]     (no Blender needed)

movement.py changes how the hem follows the thighs, so run this after it: the weights of the garment below the waist are spread
over their neighbors, so it bends rather than creases, and the shading of the hem is evened out. Then every seam point takes the
skin weights of the very spot of the garment it lies on. Shapes and clips stay as they are.
"""
import json
import struct
import sys
import numpy as np

KIND = {5121: "u1", 5123: "<u2", 5125: "<u4", 5126: "<f4"}
WIDE = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}


def view(j, blob, i):
    a = j["accessors"][i]
    v = j["bufferViews"][a["bufferView"]]
    d, w = np.dtype(KIND[a["componentType"]]), WIDE[a["type"]]
    return np.ndarray((a["count"], w), d, blob, v.get("byteOffset", 0) + a.get("byteOffset", 0), (v.get("byteStride", d.itemsize * w), d.itemsize))


def bary(p, a, b, c):
    """Nearest points of many triangles to p, as weights of the corners, and the distances."""
    ab, ac, ap = b - a, c - a, p - a
    d = lambda x, y: np.einsum("ij,ij->i", x, y)
    d00, d01, d11, d20, d21 = d(ab, ab), d(ab, ac), d(ac, ac), d(ap, ab), d(ap, ac)
    den = np.maximum(d00 * d11 - d01 * d01, 1e-18)
    v, w = (d11 * d20 - d01 * d21) / den, (d00 * d21 - d01 * d20) / den
    q = np.clip(np.stack([1 - v - w, v, w], 1), 0, None)
    q /= q.sum(1, keepdims=True)
    near = q[:, :1] * a + q[:, 1:2] * b + q[:, 2:] * c
    return q, np.linalg.norm(near - p, axis=1)


def soften(j, blob, cloth, P, J, W, F, rounds=16):
    A = cloth["primitives"][0]["attributes"]
    N = view(j, blob, A["NORMAL"])
    _, one = np.unique(np.round(P, 5), axis=0, return_inverse=True)                # points split for texture edges count as one
    one = one.ravel()
    n = one.max() + 1
    full = np.zeros((len(P), J.max() + 1))
    for k in range(4):
        np.add.at(full, (np.arange(len(P)), J[:, k]), W[:, k])
    names = [j["nodes"][i]["name"] for i in j["skins"][0]["joints"]]
    arm = full[:, [i for i, q in enumerate(names) if i < full.shape[1] and ("arm" in q or "hand" in q or "finger" in q)]].sum(1)
    E = np.unique(np.sort(one[np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])], 1), axis=0)
    a, b = np.concatenate([E, E[:, ::-1]]).T
    first = np.zeros(n, int)
    first[one] = np.arange(len(P))
    X, count = full[first], np.maximum(np.bincount(a, minlength=n), 1)[:, None]
    high = P[first][:, 1]
    share = np.clip((1.10 - high) / .12, 0, 1)[:, None] * .6 * (arm[first] < .25)[:, None]
    for _ in range(rounds):
        m = np.zeros_like(X)
        np.add.at(m, a, X[b])
        X = X * (1 - share) + m / count * share
    X = X[one]
    top = np.argsort(-X, 1)[:, :4]
    J[:] = top
    W[:] = np.take_along_axis(X, top, 1)
    W /= W.sum(1, keepdims=True)
    J[W == 0] = 0
    view(j, blob, A["JOINTS_0"])[:] = J
    view(j, blob, A["WEIGHTS_0"])[:] = W
    M, low = N[first].astype(float), high < .76
    for _ in range(8):                                                             # even shading on the outside of the hem
        ok = np.einsum("ij,ij->i", M[a], M[b]) > .5
        m = M.copy()
        np.add.at(m, a[ok], M[b][ok])
        m /= np.linalg.norm(m, axis=1, keepdims=True)
        M[low] = m[low]
    pick = (high[one] < .76) & (np.einsum("ij,ij->i", N, M[one]) > .5)
    N[pick] = M[one][pick]


for path in sys.argv[1:]:
    raw = bytearray(open(path, "rb").read())
    n = struct.unpack("<I", raw[12:16])[0]
    j = json.loads(raw[20:20 + n])
    blob = memoryview(raw)[28 + n:]
    mesh = {m["name"].split(".")[0]: m for m in j["meshes"]}
    cloth = mesh.get("Garment") or mesh["Sealed_Form"]
    P, J, W, F, at = [], [], [], [], 0
    for p in cloth["primitives"]:
        A = p["attributes"]
        P.append(view(j, blob, A["POSITION"]).astype(float))
        J.append(view(j, blob, A["JOINTS_0"]).astype(int))
        W.append(view(j, blob, A["WEIGHTS_0"]).astype(float))
        F.append(view(j, blob, p["indices"]).reshape(-1, 3).astype(int) + at)
        at += len(P[-1])
    P, J, W, F = map(np.concatenate, (P, J, W, F))
    if "Garment" in mesh:
        soften(j, blob, cloth, P, J, W, F)
    far = 0
    for p in mesh["Seam"]["primitives"]:
        A = p["attributes"]
        spot, joints, weights = (view(j, blob, A[k]) for k in ("POSITION", "JOINTS_0", "WEIGHTS_0"))
        for i, x in enumerate(np.array(spot, float)):
            q, d = bary(x, P[F[:, 0]], P[F[:, 1]], P[F[:, 2]])
            t = d.argmin()
            far = max(far, d[t])
            sums = {}
            for corner, k in zip(F[t], q[t]):
                for a, b in zip(J[corner], W[corner]):
                    sums[a] = sums.get(a, 0) + b * k
            top = sorted(sums.items(), key=lambda s: -s[1])[:4]
            top += [(0, 0.0)] * (4 - len(top))
            total = sum(b for _, b in top)
            joints[i], weights[i] = [a for a, _ in top], [b / total for _, b in top]
    del blob
    open(path, "wb").write(raw)
    print("SEAM", path, f"lies at most {far * 1000:.1f} mm off the cloth")
