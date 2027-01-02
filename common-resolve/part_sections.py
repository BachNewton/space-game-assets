"""Keeps breakaway sections from flickering.

    python part_sections.py <file.glb>      changed in place
    python part_sections.py <folder>        the same for <folder>/common-resolve/damage/common_resolve_sections.glb

Run it after build_ship_sections.py or build_shuttle_sections.py, and before tools/pack_sections.py. tools/zfight.py looks at everything in a file at once, but a section never shows its whole and its hurt
surfaces together. So this parts each of the two looks by itself, in turns, until both pass: whole with all insides showing, as beside a gap, and hurt.
Points move by a few millimeters. Names, clips and triangles stay as they are.
"""
import os
import re
import sys
import tempfile
import time

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
import zfight
from check_set import load

HURT, WHOLE = re.compile(r"_Hurt$"), re.compile(r"^Section_\d+_(Hull|Lights)$")


def without(path, hidden, to):
    """The same file with some nodes, and everything below them, not drawn."""
    j, blob = load(path)
    up = {c: i for i, n in enumerate(j["nodes"]) for c in n.get("children", [])}
    stack = [(i, False) for i in range(len(j["nodes"])) if i not in up]
    while stack:
        i, off = stack.pop()
        n = j["nodes"][i]
        off = off or bool(hidden.search(n.get("name", "")))
        if off:
            n.pop("mesh", None)
        stack += [(c, off) for c in n.get("children", [])]
    zfight.save(to, j, blob)


def split(T, most=1.5):
    """Triangles cut in two across their longest side until none is longer than this, and which one each came from. Searching gets a hundred times faster."""
    of, done = np.arange(len(T)), []
    while len(T):
        E = np.linalg.norm(T[:, [1, 2, 0]] - T, axis=2)
        k = E.argmax(1)
        long = E.max(1) > most
        done.append((T[~long], of[~long]))
        T, k, of = T[long], k[long], of[long]
        i = np.arange(len(T))
        a, b, c = T[i, k], T[i, (k + 1) % 3], T[i, (k + 2) % 3]
        m = (a + b) / 2
        T, of = np.concatenate([np.stack([a, m, c], 1), np.stack([m, b, c], 1)]), np.concatenate([of, of])
    return tuple(np.concatenate(x) for x in zip(*done))


def look(path):
    """What lies on each other in different materials: rows of (one, other, area), and the cut pieces. The same test as zfight.py makes."""
    T, W = zfight.triangles(*load(path))
    size = zfight.size_of(T)
    P, of = split(T)
    gap = max(zfight.GAP * size, zfight.GAP_MIN)
    X = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
    N, found = X / np.maximum(np.linalg.norm(X, axis=1), 1e-30)[:, None], []
    for x in np.ndindex(5, 5, 5):                                              # only what faces the same way can flicker, so each direction is searched by itself
        low = np.array(x) * .4 - 1.0
        here = np.flatnonzero((N > low - .04).all(1) & (N < low + .44).all(1))
        for pq in zfight.candidates(P[here], N[here], gap, None) if len(here) > 1 else ():
            p, q = here[pq].T
            ok = W[of[p], 4] != W[of[q], 4]                                     # only different materials show it, and only where they nearly touch
            p, q = p[ok], q[ok]
            ok = np.minimum(np.abs(np.einsum("ijk,ik->ij", P[p] - P[q][:, :1], N[q])).min(1), np.abs(np.einsum("ijk,ik->ij", P[q] - P[p][:, :1], N[p])).min(1)) < gap * 4
            found.append(np.column_stack([p[ok], q[ok]]))
    R = zfight.overlaps(P, gap, pairs=np.unique(np.concatenate(found), axis=0))
    a, b = of[R[:, 0].astype(int)], of[R[:, 1].astype(int)]
    ok = W[a, 4] != W[b, 4]
    return T, W, np.column_stack([a, b, R[:, 2]])[ok], size, P, of, R[ok]


def near(part, T, W, R, P, of, S):
    """Cuts the file down to what lies within a meter of a place that flickers, so that mending takes seconds. Returns which triangles of each index list stayed."""
    bad = np.unique(S[:, :2].astype(int))
    lo, hi = np.floor(P[bad].min(1) - 1).astype(int), np.ceil(P[bad].max(1) + 1).astype(int)
    grid, low = np.zeros(np.ceil(T.max((0, 1)) - T.min((0, 1)) + 6).astype(int), bool), np.floor(T.min((0, 1))).astype(int) - 2
    for a, b in zip(lo - low, hi - low):
        grid[a[0]:b[0], a[1]:b[1], a[2]:b[2]] = True
    at = np.floor(P.reshape(-1, 3)).astype(int) - low
    keep = np.zeros(len(T), bool)
    keep[of[grid[at[:, 0], at[:, 1], at[:, 2]].reshape(-1, 3).any(1)]] = True
    keep[R[:, :2].astype(int)] = True
    j, blob = load(part)
    blob, stayed = bytearray(blob), {}
    _, first = np.unique(W[:, [1, 2]], axis=0, return_index=True)
    for m, k in W[first][:, [1, 2]]:
        t = W[keep & (W[:, 1] == m) & (W[:, 2] == k), 3]
        prim = j["meshes"][m]["primitives"][k]
        I = zfight.values(j, blob, prim["indices"]).reshape(-1, 3)[t].astype("<u4")
        if len(t):
            stayed[int(m), int(k)] = prim["indices"], t, len(j["accessors"])
        blob += b"\0" * (-len(blob) % 4)
        j["bufferViews"].append(dict(buffer=0, byteOffset=len(blob), byteLength=I.nbytes))
        blob += I.tobytes()
        j["accessors"].append(dict(bufferView=len(j["bufferViews"]) - 1, componentType=5125, count=I.size, type="SCALAR"))
        prim["indices"] = len(j["accessors"]) - 1
    j["buffers"][0]["byteLength"] = len(blob)
    for m, mesh in enumerate(j["meshes"]):                                      # index lists with nothing left in them
        mesh["primitives"] = [p for k, p in enumerate(mesh["primitives"]) if (m, k) in stayed]
    used = [n["mesh"] for n in j["nodes"] if "mesh" in n]
    for n in j["nodes"]:                                                        # this script only carries points over, so a mesh that stands in several places stays as it is
        if "mesh" in n and (not j["meshes"][n["mesh"]]["primitives"] or used.count(n["mesh"]) > 1):
            del n["mesh"]
    zfight.save(part, j, blob)
    return stayed


def push(path, T, W, R, by=.012):
    """Two bent surfaces that cross at a flat angle can't be parted by millimeters. This pushes the rear one back a little where they meet."""
    j, blob = load(path)
    blob, used = bytearray(blob), [n["mesh"] for n in j["nodes"] if "mesh" in n]
    X = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    X /= np.maximum(np.linalg.norm(X, axis=1), 1e-30)[:, None]
    done = set()
    for a, b in R[R[:, 2] > 1e-4][:, :2].astype(int):
        i = a if (T[a].mean(0) - T[b].mean(0)) @ X[b] < 0 else b
        if used.count(W[i, 1]) > 1:
            i = a + b - i
        mesh = j["meshes"][W[i, 1]]["primitives"]
        if i in done or used.count(W[i, 1]) > 1:
            continue
        done.add(i)
        at = zfight.values(j, blob, mesh[W[i, 2]]["attributes"]["POSITION"])
        corners = at[zfight.values(j, blob, mesh[W[i, 2]]["indices"]).reshape(-1, 3)[W[i, 3]].astype(int)].copy()
        if np.ptp(T[i] - corners, axis=0).max() > 1e-3:                          # a turned node
            continue
        for k in {q["attributes"]["POSITION"] for q in mesh}:                   # whatever shares these corners goes along, so nothing tears
            A = j["accessors"][k]
            v = j["bufferViews"][A["bufferView"]]
            P = np.ndarray((A["count"], 3), "<f4", blob, v.get("byteOffset", 0) + A.get("byteOffset", 0), (v.get("byteStride", 12), 4))
            P[(np.abs(P[:, None] - corners) < 1e-4).all(2).any(1)] -= (X[i] * by).astype("<f4")
            A["min"], A["max"] = P.min(0).tolist(), P.max(0).tolist()
    print(f"pushed {len(done)} triangles back", flush=True)
    zfight.save(path, j, blob)


def main(path):
    with tempfile.TemporaryDirectory(prefix="part_") as tmp:
        part, good, last = os.path.join(tmp, "part.glb"), set(), {}
        for turn in range(16):
            name, hidden = (("whole", HURT), ("hurt", WHOLE))[turn % 2]
            without(path, hidden, part)
            start = time.time()
            T, W, R, size, *pieces = look(part)
            area = R[:, 2].sum()
            print(f"turn {turn} {name}: {len(R)} pairs, {area:.3g} m2, allowed {(size * 5e-4) ** 2:.2g} [{time.time() - start:.0f} s]", flush=True)
            if area <= (size * 5e-4) ** 2:
                good.add(name)
                if len(good) == 2:
                    return 0
                continue
            good.clear()
            if area > last.get(name, 1e9) / 2:
                push(path, T, W, R)
                continue
            last[name] = area
            stayed = near(part, T, W, R, *pieces)
            zfight.fix(part)
            new, blob = load(part)
            j, old = load(path)
            if len(new["meshes"]) != len(j["meshes"]):
                sys.exit("a mesh was given a copy")
            out = bytearray(blob[:len(old)])                           # what was added for the cut stands behind the old data
            for (m, k), (a, t, cut) in stayed.items():
                I = zfight.values(new, blob, cut).reshape(-1, 3)       # slivers that were closed for good
                flat = t[(I[:, 0] == I[:, 1]) & (I[:, 1] == I[:, 2])]
                A = j["accessors"][a]
                v = j["bufferViews"][A["bufferView"]]
                F = np.ndarray((A["count"] // 3, 3), zfight.KIND[A["componentType"]], out, v.get("byteOffset", 0) + A.get("byteOffset", 0))
                F[flat] = F[flat][:, :1]
            j["accessors"] = new["accessors"][:len(j["accessors"])]
            zfight.save(path, j, out)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if sys.argv[1].endswith(".glb") else os.path.join(sys.argv[1], "common-resolve", "damage", "common_resolve_sections.glb")))
