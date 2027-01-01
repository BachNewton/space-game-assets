"""Checks every docking port marker against docking-standard.md:  python tools/ports.py [file or folder ...]     (default: every published model)

A Port_nn must sit in the middle of a collar's outer face with its -Y pointing straight out, and every ship and station must have a Port_01.
"""
import json
import os
import re
import struct
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from clips import kind_of  # noqa: E402
from interface import ROOT, published  # noqa: E402

PORT = re.compile(r"^Port(Medium|Large)?_\d\d$")
LAMP = re.compile(r"^Port_\d\d_Light_(Safe|Unsafe)(_Lights)?$")       # a port's pressure lamp, and the shining part of it
UNSEEN = re.compile("^(Collision|Trigger|BayField)")
TYPES = {5121: "u1", 5123: "<u2", 5125: "<u4", 5126: "<f4"}


def matrix(n):
    if "matrix" in n:
        return np.array(n["matrix"], float).reshape(4, 4).T
    x, y, z, w = n.get("rotation", (0, 0, 0, 1))
    m = np.eye(4)
    m[:3, :3] = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                          [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]) * n.get("scale", (1, 1, 1))
    m[:3, 3] = n.get("translation", (0, 0, 0))
    return m


def check(f):
    with open(os.path.join(ROOT, f), "rb") as h:
        blob = h.read()
    size = struct.unpack("<I", blob[12:16])[0]
    j = json.loads(blob[20:20 + size])
    nodes, data = j["nodes"], memoryview(blob)[28 + size:]
    names = [n.get("name", "") for n in nodes]
    bad = [f"{n}: a port's name is Port_ and two digits" for n in names if n.startswith("Port_") and not PORT.match(n) and not LAMP.match(n) and not n.endswith("_Mount")]
    if kind_of(os.path.join(ROOT, f)) in ("ship", "station", "small craft") and "Port_01" not in names:
        bad.append("it has no Port_01")
    if not any(PORT.match(n) for n in names):
        return f, bad, 0
    world, order = {}, [(r, np.eye(4)) for r in j["scenes"][j.get("scene", 0)]["nodes"]]
    while order:
        i, above = order.pop()
        world[i] = above @ matrix(nodes[i])
        order += [(c, world[i]) for c in nodes[i].get("children", [])]

    def read(i):
        a = j["accessors"][i]
        v, t, w = j["bufferViews"][a["bufferView"]], np.dtype(TYPES[a["componentType"]]), 3 if a["type"] == "VEC3" else 1
        return np.ndarray((a["count"], w), t, data, v.get("byteOffset", 0) + a.get("byteOffset", 0), (v.get("byteStride") or t.itemsize * w, t.itemsize))

    ports = [(i, n) for i, n in enumerate(names) if PORT.match(n)]
    at = np.array([world[i][:3, 3] for i, _ in ports])
    near = [[] for _ in ports]
    for i, n in enumerate(nodes):
        if "mesh" not in n or "skin" in n or i not in world or UNSEEN.match(names[i]):
            continue
        for p in j["meshes"][n["mesh"]]["primitives"]:
            points = read(p["attributes"]["POSITION"]) @ world[i][:3, :3].T + world[i][:3, 3]
            t = points[read(p["indices"])[:, 0].astype(int)].reshape(-1, 3, 3) if "indices" in p else points.reshape(-1, 3, 3)
            lo, hi = t.min(1), t.max(1)
            for k, c in enumerate(at):
                near[k].append(t[((lo < c + 3) & (hi > c - 3)).all(1)])
    for k, (i, n) in enumerate(ports):
        t, big = np.concatenate(near[k]) if near[k] else np.zeros((0, 3, 3)), 4.2 if "Large" in n else 2.1 if "Medium" in n else 1
        rng = np.random.default_rng(0)
        area = np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1) / 2
        u = rng.random((40000, 2))
        u[u.sum(1) > 1] = 1 - u[u.sum(1) > 1]
        if not area.sum():
            bad.append(f"{n} is not at a collar")
            continue
        pick = t[rng.choice(len(t), 40000, p=area / area.sum())]
        q = (pick[:, 0] + u[:, :1] * (pick[:, 1] - pick[:, 0]) + u[:, 1:] * (pick[:, 2] - pick[:, 0]) - at[k]) / big
        along = q @ (world[i][:3, 2] / np.linalg.norm(world[i][:3, 2]))                 # glTF +Z is Blender's -Y
        off = np.linalg.norm(q - along[:, None] * world[i][:3, 2], axis=1)
        ring, hole = (off > .7) & (off < 1.25), off < .7
        behind, front = (ring & (along < .05) & (along > -.6)).sum(), (hole & (along > .35) & (along < 2)).sum()
        if behind < 20 or front > behind / 4:
            bad.append(f"{n} doesn't point straight out of a collar ({behind} points of collar behind it, {front} in the way)")
    return f, bad, len(ports)


if __name__ == "__main__":
    asked = [os.path.relpath(os.path.abspath(a), ROOT).replace("\\", "/") for a in sys.argv[1:]]
    files = [f for f in published() if os.path.exists(os.path.join(ROOT, f)) and (not asked or any(f == a or f.startswith(a.rstrip("/") + "/") for a in asked))]
    files += [a for a in asked if a.endswith(".glb") and a not in files]
    with ProcessPoolExecutor(6) as pool:
        found = list(pool.map(check, files, chunksize=4))
    for f, bad, _ in found:
        for b in bad:
            print(f"PORT {f}: {b}")
    print(f"PORTS {sum(n for *_, n in found)} docking markers in {len(files)} models, {sum(len(b) for _, b, _ in found)} wrong")
    sys.exit(any(b for _, b, _ in found))
